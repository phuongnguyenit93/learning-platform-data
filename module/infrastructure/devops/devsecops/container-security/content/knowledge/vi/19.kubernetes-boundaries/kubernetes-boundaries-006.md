# Truy cập kubelet, endpoint quản trị và thông tin xác thực node

## 1. Vì sao kubelet và node là ranh giới bảo mật đặc biệt?

Một Pod chạy trong Kubernetes không đồng nghĩa với việc Pod đó có quyền quản trị node. Ngược lại, kubelet là tiến trình trên node có nhiệm vụ nhận PodSpec, phối hợp với container runtime, gắn volume, quản lý vòng đời container và báo trạng thái cho control plane. Kubelet vì vậy tiếp xúc với những thông tin và thao tác nhạy cảm hơn một ứng dụng thông thường. Nếu kẻ tấn công tiếp cận được **kubelet API**, **socket runtime**, **chứng thư của node**, hoặc **endpoint quản trị host**, phạm vi ảnh hưởng có thể vượt khỏi một Pod hay namespace.

Ví dụ, một Pod web bị lỗ hổng SSRF có thể thử kết nối tới IP của node. Việc API trả mã lỗi không tự khẳng định có lỗ hổng; tuy nhiên nếu node đang mở cổng quản trị không xác thực, hoặc Pod có quyền truy cập qua Kubernetes API đến endpoint nhạy cảm, sự cố ở ứng dụng có thể trở thành sự cố ở hạ tầng. Một sai sót khác là mount **/var/lib/kubelet** hoặc socket container runtime vào container monitoring để “tiện debug”; điều đó đưa vật liệu xác thực và giao diện điều khiển node vào vùng có thể bị khai thác.

Bài **Truy cập kubelet, endpoint quản trị và thông tin xác thực node** thuộc chương **Ranh giới Kubernetes** trong module **DEVSECOPS_CONTAINER_SECURITY**. Nội dung liên kết với việc kiểm soát image, SBOM, registry, secrets, Linux capabilities, Pod Security, NetworkPolicy, quan sát runtime và ứng phó sự cố.

**Mục tiêu học tập:**

1. Vẽ được đường giao tiếp giữa Pod, Kubernetes API server, kubelet, container runtime và node management plane.
2. Phân biệt kubelet HTTPS API, cổng chỉ đọc cũ, kubelet client credential, certificate phục vụ HTTPS và ServiceAccount token của Pod.
3. Giải thích xác thực/ủy quyền của kubelet, **Node authorizer**, **NodeRestriction** và nguy cơ cấp quyền rộng như **nodes/proxy**.
4. Xây dựng nguyên tắc bảo vệ file kubelet kubeconfig/certificate, socket CRI, SSH, metadata endpoint và cổng quản trị.
5. Biết giới hạn của NetworkPolicy đối với node/hostNetwork, cần kết hợp host firewall và cấu hình endpoint.
6. Thực hiện lab RBAC bằng phép thử âm/dương và lab mô phỏng endpoint quản trị bằng NetworkPolicy, không tác động kubelet thật.
7. Kiểm tra trạng thái cấu hình, log và quyền theo quy trình read-only; đề xuất hardening và xử lý sự cố phù hợp.

**Giới hạn an toàn:** Lệnh kiểm tra node ở bài này chỉ dành cho máy test hoặc node được quản trị và cho phép audit. Không quét cổng kubelet hàng loạt, không sử dụng credential node để thử quyền ngoài phạm vi, không truy cập **/var/lib/kubelet/pods** hay trích xuất token/khóa thực để làm lab.

## 2. Kiến trúc: control plane, node và workload nói chuyện với nhau thế nào?

~~~mermaid
flowchart TD
    ADM["Admin / automation được cấp quyền"] -->|TLS + IAM / RBAC| API["Kubernetes API server"]
    POD["Ứng dụng trong Pod"] -->|ServiceAccount token nếu cần| API
    API -->|Điều phối/luồng đã xác thực| K["Kubelet API trên node"]
    K -->|CRI qua Unix socket| CRI["containerd/CRI-O hoặc runtime"]
    CRI --> C["Các container / sandbox"]
    K --> VOL["Volume, Secret projection và lifecycle Pod"]
    K -->|Kubelet client identity| API
    MET["Metrics / monitoring được phê duyệt"] -->|TLS + quyền cần thiết| K
    HOST["Host firewall / node access / LSM"] --> K
    BAD["Pod không tin cậy"] -. "Phải hạn chế" .-> K
    BAD -. "Không được mount" .-> CRI
    BAD -. "Không được đọc" .-> CERT["Kubelet kubeconfig / private key"]
~~~

**Các ranh giới khác nhau:**

| Ranh giới | Điều đi qua | Cơ chế cần bảo vệ |
| --- | --- | --- |
| Người dùng/CI → API server | Kubernetes API request, auth token/cert | Authentication, RBAC/admission, audit và TLS |
| Kubelet → API server | Node status, nhận Pod, CSR/client certificate | Kubelet identity, Node authorizer, NodeRestriction, certificate rotation |
| API server/monitoring → kubelet | HTTPS management/metrics/logs | Kubelet authentication, authorization, TLS, firewall |
| Kubelet → container runtime | CRI qua Unix domain socket trên host | File permissions, node isolation, không mount socket vào Pod |
| Pod → Service nội bộ | Traffic ứng dụng | NetworkPolicy, TLS/mTLS và app authorization |
| Pod → node/metadata/admin port | Traffic đi vào host/node hoặc link-local | Host firewall, CNI host policy, cloud metadata hardening, Pod admission |

**Điểm cốt lõi:** Kubernetes API server là mặt phẳng điều khiển chung, nhưng kubelet vẫn có API/credential riêng trên node. Bảo vệ một đường không có nghĩa các đường còn lại đã an toàn.

## 3. Bề mặt kubelet: cổng, API và các loại thông tin

### 3.1. HTTPS kubelet API

Kubelet có cổng HTTPS được gọi là **secure port**, thường là **TCP 10250** trong nhiều cluster. Kubelet có các endpoint phục vụ điều hành và quan sát như thông tin Pod, metrics, log hoặc các thao tác liên quan container, với quyền cần thiết tùy phiên bản và chế độ authentication/authorization.

Một số nhóm đường dẫn thường được nhắc tới gồm:

- **/metrics**, **/metrics/cadvisor**, **/metrics/resource**: nhóm số liệu, tùy phiên bản và thành phần thu thập.
- **/stats/summary**: dữ liệu thống kê được nhiều công cụ/phiên bản từng sử dụng.
- Các API phục vụ log, trạng thái Pod hoặc thao tác có đặc quyền theo giao diện kubelet.

Không nên coi tên endpoint là giao diện ổn định cho ứng dụng bên thứ ba: đường dẫn, quyền chi tiết và cách kubelet kiểm soát từng nhóm request thay đổi theo phiên bản. **Không gửi yêu cầu vào các endpoint quản trị thật để thử tấn công.** Dùng hệ thống quan sát được phê duyệt hoặc audit quyền với người quản trị.

### 3.2. Cổng chỉ đọc lịch sử

Trong các hệ thống Kubernetes cũ, kubelet từng có **read-only port 10255**. Cổng này không cung cấp lớp bảo vệ tương đương secure port và thường bị tắt ở cấu hình hiện đại. Trong baseline bảo mật, **readOnlyPort: 0** để vô hiệu hóa cổng read-only; cần xác minh bằng cấu hình node và trạng thái lắng nghe thực tế.

**Không bật 10255 để sửa lỗi monitoring.** Nếu một công cụ cần số liệu kubelet, hãy dùng đường secure API với authentication/authorization và chứng thư TLS đúng, hoặc hạ tầng metrics đã được cấu hình hợp lệ.

### 3.3. Xác thực và ủy quyền là hai bước riêng

- **Authentication:** Kubelet xác định người gửi request. Tùy cấu hình có thể chấp nhận client certificate theo CA được tin, bearer token được xác minh qua TokenReview webhook, hoặc anonymous nếu vô tình bật.
- **Authorization:** Kubelet quyết định danh tính đã được xác thực có quyền thực hiện thao tác được yêu cầu không. Với **authorization.mode: Webhook**, kubelet có thể hỏi Kubernetes API server qua SubjectAccessReview.
- **TLS:** Bảo vệ đường truyền và xác minh danh tính endpoint. Chấp nhận một certificate không đáng tin bằng cách tắt TLS verification làm yếu ranh giới dù auth token còn được dùng.

**Không nhầm lẫn:** Một kết nối TLS tới port 10250 thành công chỉ chứng minh có endpoint TLS; nó không chứng minh request được phép. Ngược lại, HTTP **401** thường biểu thị chưa xác thực; **403** thường biểu thị đã được đánh giá nhưng không đủ quyền (chi tiết phụ thuộc endpoint). Với node bị chặn bởi firewall, có thể chỉ thấy timeout.

### 3.4. Bảng phân biệt các đường có tác động

| Đường | Mục đích hợp lệ | Rủi ro nếu mở rộng quyền |
| --- | --- | --- |
| **Kubelet HTTPS 10250** | API server và metrics/ops đã được ủy quyền | Lộ dữ liệu node/Pod, thao tác quản trị nếu quyền quá lớn |
| **Read-only 10255 (cũ)** | Không nên bật để vận hành bình thường | Lộ thông tin không qua auth tương xứng |
| **Kubernetes API server 6443/LB** | Điều khiển cluster theo RBAC | Truy cập tài nguyên, proxy/exec/secret khi token hoặc RBAC rộng |
| **CRI socket trên host** | Kubelet nói chuyện runtime | Quản lý container/đọc mount qua quyền runtime |
| **SSH/remote management** | Quản trị node từ mạng riêng | Đăng nhập hoặc chạy lệnh quản trị host |
| **Node-level monitoring/debug port** | Thu thập metric và chẩn đoán | Lộ topology, credentials, thay đổi trạng thái nếu bật tính năng mạnh |
| **Cloud metadata** | Cấp metadata/identity theo cloud | Credential hoặc metadata của node bị truy cập từ workload sai quyền |

Cổng và đường dẫn thay đổi tùy bản phân phối. Kiểm kê thực tế từ node image, manifest, kubelet configuration, API endpoint và firewall; không suy luận mọi cluster đều dùng cùng một IP hoặc sơ đồ mạng.

## 4. Hai loại chứng thư kubelet: client và serving

### 4.1. Kubelet client identity

Kubelet thường dùng **client certificate/kubeconfig** để tự xác thực với Kubernetes API server. Ở các cluster cấu hình theo mô hình Node authorizer, danh tính node thường có dạng:

~~~text
Username: system:node:<node-name>
Groups:   system:nodes
~~~

Dấu **<node-name>** trong ví dụ là placeholder, không phải chuỗi nhập nguyên xi. Kubelet được phép truy cập một phần tài nguyên cần để chạy các Pod được lập lịch trên node của nó. **Node authorizer** và **NodeRestriction admission** giúp giới hạn những gì danh tính node có thể đọc/sửa trong API server. Chúng **không** biến một node đã bị root compromise thành nơi đáng tin tuyệt đối.

Ví dụ đường dẫn thường gặp trên node được cài đặt bằng kubeadm:

- **/etc/kubernetes/kubelet.conf**: kubeconfig dùng để kubelet kết nối API server; có thể tham chiếu tới file chứng thư và private key.
- **/var/lib/kubelet/pki/kubelet-client-current.pem**: có thể là symlink tới client certificate/key hiện hành tùy quá trình bootstrap và xoay vòng.
- **/etc/kubernetes/bootstrap-kubelet.conf**: có thể xuất hiện ở giai đoạn bootstrap tùy môi trường, và chứa thông tin xác thực bootstrap nhạy cảm.

**Các đường dẫn chỉ mang tính tham khảo, không phải chuẩn bất biến cho mọi distro.** Không mở, chụp ảnh, sao chép hoặc gửi nội dung private key/kubeconfig thực vào log, ticket, chat hoặc kho mã. Chỉ kiểm tra quyền sở hữu, tồn tại và chính sách xoay vòng bằng quy trình vận hành được phép.

### 4.2. Kubelet serving certificate

Đây là certificate dùng để trình bày danh tính kubelet khi client (API server/monitoring được phép) kết nối tới secure port. Cần kiểm tra chain tin cậy, SAN phù hợp IP/DNS của node, thời hạn certificate và quy trình phát hành/rotation.

**Client credential và serving certificate có mục đích khác nhau.** Xoay client certificate giúp bảo vệ danh tính kubelet khi gọi API server; xoay serving certificate giúp các client xác minh đúng endpoint kubelet. Không thay thế một loại bằng loại kia, không tùy tiện dùng một CA cho tất cả mục đích.

Ở một số môi trường, **serverTLSBootstrap** có thể được dùng để xin serving certificate qua Kubernetes CSR API. Quy trình approve và chính sách signer cần được thiết kế riêng; không nên phê duyệt mọi CSR tự động chỉ vì có chữ “kubelet” trong tên.

### 4.3. Chu kỳ credential

~~~mermaid
sequenceDiagram
    participant N as Node mới
    participant CP as Kubernetes API/CSR
    participant A as Approver theo policy
    participant K as Kubelet
    N->>CP: Bootstrap identity và CSR theo cơ chế cluster
    CP->>A: Chờ xác thực & chính sách cấp certificate
    A-->>CP: Approve chỉ khi identity/CSR đúng
    CP-->>K: Client certificate/kubeconfig được quản lý
    K->>CP: Kubelet xác thực bằng node identity
    K->>CP: CSR rotation trước khi certificate hết hạn
    CP->>A: Kiểm tra lại theo signer và policy
    A-->>K: Certificate mới nếu đủ điều kiện
~~~

**Mục tiêu:** Hạn chế lifetime credential, chỉ cấp identity đúng node, phát hiện certificate sắp hết hạn hoặc CSR bất thường. Nếu kubelet credential đã bị lộ, không chỉ xoay certificate: cần đánh giá **node compromised**, phạm vi Pod secrets có thể bị đọc và các hành động API đã được thực hiện.

## 5. Node authorizer, NodeRestriction và RBAC: mỗi cơ chế chặn gì?

### 5.1. Node authorizer

**Node authorizer** được cấu hình trên API server để kiểm tra quyền của node identities. Nó giới hạn kubelet truy cập thông tin cần để quản lý Pod đã gán cho node và các đối tượng liên quan theo chính sách Kubernetes. Kubelet không nên có **cluster-admin** chỉ để chạy workload.

Để mô hình này hoạt động đúng, node identity phải có tên/group theo quy ước mà authorizer nhận diện; không gán tùy ý certificate client của node vào nhóm quản trị. Trên một số cluster managed, nhà cung cấp vận hành phần này và người dùng chỉ có quyền kiểm tra tài liệu/thiết lập được expose.

### 5.2. NodeRestriction admission

**NodeRestriction** là admission plugin giới hạn các thao tác sửa một số đối tượng như Node/Pod đối với kubelet identities, phối hợp với Node authorizer. Nó giúp tránh một kubelet được phép tự sửa mọi tài nguyên hoặc giả dạng node khác theo các đường API bình thường.

**Giới hạn:** Nếu một attacker có quyền root trên node, họ có thể can thiệp vào workload cục bộ, network và các tài nguyên host mà node đang nắm giữ; NodeRestriction không phải một lớp sandbox phần cứng. Với workload không tin cậy hoặc tenant nhạy cảm, xem xét node pool chuyên biệt, sandboxed runtime hoặc ranh giới mạnh hơn theo threat model.

### 5.3. RBAC với nodes/proxy và các subresource

Quyền Kubernetes **nodes/proxy** đặc biệt nhạy cảm vì API server có khả năng proxy request tới node/kubelet; quyền rộng có thể mở lối tới chức năng kubelet thông qua đường API đã được xác thực. Trong các phiên bản Kubernetes khác nhau, còn có các subresource phân quyền chi tiết cho logs, metrics, stats hoặc Pods của node.

**Không cấp quyền nodes/proxy theo kiểu wildcard** cho app ServiceAccount, CI job, dashboard hoặc người dùng chỉ cần đọc metrics. Một role như **resources: ["nodes/*"]**, **resources: ["*"]** trong nhóm tài nguyên liên quan có thể bao gồm nhiều quyền hơn dự tính và thay đổi tác dụng theo phiên bản.

Bảng đánh giá trước khi cấp quyền:

| Nhu cầu | Kiểm soát đề xuất | Không nên làm |
| --- | --- | --- |
| App gọi Kubernetes API | ServiceAccount riêng, Role/RoleBinding phạm vi namespace | ClusterRoleBinding cluster-admin cho app |
| Monitoring lấy node metrics | Identity metrics riêng, subresource nhỏ nhất và đường TLS hợp lệ | Gán nodes/proxy cho mọi công cụ “để chắc chạy được” |
| Operator điều tra node | Quyền có thời hạn, approval/audit, workstation quản trị | Dùng token của Pod ứng dụng để query kubelet |
| CI triển khai ứng dụng | Quyền cập nhật Deployment/Service ở namespace được cấp | Được create privileged Pod hoặc đọc node credential |
| Node join/rotation | CSR signer/approver đúng policy, kiểm tra identity node | Auto approve mọi CSR hoặc lưu bootstrap token dài hạn |

**Chứng cứ:** Đọc Role/ClusterRole/Binding và dùng **kubectl auth can-i** để kiểm tra quyền thực tế của identity mà không cần gọi API kubelet.

## 6. Những tài sản node cần tuyệt đối không đưa vào Pod ứng dụng

| Tài sản | Vì sao nhạy cảm? | Phòng vệ |
| --- | --- | --- |
| **/etc/kubernetes/kubelet.conf** | Tham chiếu tới node identity/credential | Quyền file host, không hostPath, node image hardening |
| **/var/lib/kubelet/pki** | Certificate/private key node tùy môi trường | Chỉ kubelet/host admin, rotation, file permissions |
| **/var/lib/kubelet/pods** | Volume mounts và dữ liệu Pod, có thể gồm Secret projection | Không mount vào app; bảo vệ host OS |
| **/run/containerd/containerd.sock** hoặc CRI socket khác | Điều khiển runtime theo quyền socket | Không mount vào app; giới hạn group/root trên host |
| **/var/run/docker.sock** nơi Docker được dùng | Điều khiển Docker daemon | Không dùng làm cơ chế monitoring/build thông thường |
| **/etc/kubernetes/manifests** nơi có static Pod | Cấu hình critical node/control-plane workload | Chỉ quản trị host, integrity monitoring |
| Node credentials/IAM cache của cloud agent | Có thể trao quyền qua API cloud | Workload identity, giới hạn IAM, bảo vệ metadata endpoint |
| **/proc**, **/sys**, **/dev** của host | Có thể mở ra quan sát/hành động kernel/thiết bị | Cấm host mount rộng, không privileged |

**Read-only hostPath vẫn có thể lộ private key và Secret.** Chỉ đổi **readOnly: true** không làm một thư mục chứa credential trở nên an toàn để đưa vào container.

Không khuyến khích thao tác “kiểm tra” bằng cách đọc khóa private; kiểm tra file mode, owner và cấu hình runtime bằng công cụ của nhóm quản trị. Trong log kiểm toán, che đường dẫn hoặc metadata nếu có thông tin tổ chức nhạy cảm.

## 7. Mô hình tấn công và các điểm có thể bị lợi dụng

| Đầu vào bị khai thác | Đường di chuyển | Hậu quả có thể | Phòng vệ chính |
| --- | --- | --- | --- |
| SSRF trong web Pod | Pod → node IP:10250/metadata | Truy cập host management hoặc rò identity nếu endpoint sai cấu hình | Egress controls, host firewall, metadata hardening, URL validation |
| Pod bị cấp **nodes/proxy** | Pod → API server → kubelet | Tiếp cận chức năng node qua proxy | RBAC tối thiểu, audit quyền Node subresources |
| Container có runtime socket | Unix socket → daemon/runtime | Tạo/sửa container, mount host hoặc thao tác node | Cấm socket mount, Pod Security/admission |
| HostPath tới kubelet pki | Đọc certificate/private key node | Mạo danh node khi credential bị lộ | Cấm hostPath nhạy cảm, file ACL, incident rotation |
| Anonymous kubelet API | Không xác thực → endpoint quản trị | Lộ dữ liệu hoặc thao tác nếu authorization còn lỏng | Anonymous disabled, Webhook authz, firewall |
| Kubelet serving certificate không được kiểm chứng | Client giám sát chấp nhận endpoint giả | MITM, lộ thông tin/credential tùy luồng | CA/SAN validation, không dùng insecure TLS |
| Node bootstrap/CSR approval quá rộng | Identity node giả hoặc sai tên | API request với quyền node không hợp lệ | Approver policy, audit CSR, Node authorizer/NodeRestriction |
| hostNetwork + privileged | Pod gần với mạng/quyền node | Vượt cách ly thông thường | Pod Security Restricted/Baseline, ngoại lệ có review |
| Compromised node | Attacker nắm hệ thống host | Tác động nhiều Pod trên node và danh tính cục bộ | Node pool isolation, reprovision, rotate credential |

**Quan trọng:** Chữ “có thể” trong các kịch bản không có nghĩa cổng 10250 luôn cho phép thực hiện hành động nguy hiểm. Thành công thực tế phụ thuộc authentication, authorization, TLS, đường mạng, quyền Kubernetes và phiên bản kubelet. Bài thực hành phòng thủ dùng mô phỏng và kiểm tra quyền, không khai thác endpoint thật.

## 8. Baseline bảo vệ kubelet trên node

Một cấu hình kubelet có xu hướng an toàn gồm:

- Chỉ chạy HTTPS management trên secure port cần thiết; **readOnlyPort: 0**.
- **authentication.anonymous.enabled: false**.
- **authentication.webhook.enabled: true** khi dùng xác thực bearer token qua API server.
- **authorization.mode: Webhook** để hỏi quyền theo SubjectAccessReview; xác minh behavior cụ thể phiên bản.
- Certificate client/serving phù hợp CA, SAN, vòng đời rotation và approval có quản trị.
- Chỉ cho control plane, metrics và công cụ vận hành được duyệt tới cổng kubelet.
- Không xuất credentials kubelet hoặc socket runtime qua hostPath/privileged container.
- Có audit và theo dõi thay đổi cấu hình, quá hạn credential và kết nối trái phép.

### 8.1. Fragment KubeletConfiguration để học

~~~yaml
# Minh họa các trường liên quan bảo mật, KHÔNG phải cấu hình đầy đủ
# và KHÔNG được ghi đè file kubelet trên node production.
apiVersion: kubelet.config.k8s.io/v1beta1
kind: KubeletConfiguration
readOnlyPort: 0
authentication:
  anonymous:
    enabled: false
  webhook:
    enabled: true
authorization:
  mode: Webhook
rotateCertificates: true
~~~

Các trường còn lại như **authentication.x509.clientCAFile**, clusterDNS, cgroup driver, feature gates, eviction, kubelet serving TLS và đường certificate có thể do kubeadm/distribution/provider quản lý. **Không tự dán fragment vào file đang chạy**: cần giữ cấu hình hiện hành, change management và đánh giá tương thích. **rotateCertificates** liên quan kubelet client certificate; serving certificate có quy trình và policy cấp riêng.

Trong hệ thống quản lý qua kubeadm hoặc managed Kubernetes, cấu hình có thể được sinh qua tài nguyên khác, startup flags hoặc node image. Hãy xác định **source of truth** trước khi can thiệp.

### 8.2. Chứng thư TLS đúng thay vì bỏ kiểm tra

Nếu metrics collector báo lỗi xác minh kubelet TLS, hãy điều tra:

1. Nó kết nối đúng node IP/DNS hay không?
2. Serving certificate có SAN tương ứng không?
3. CA chain và thời hạn đúng không?
4. Kubelet serving CSR đã được phê duyệt theo policy chưa?
5. Firewall có cho phép nguồn metrics hợp lệ không?

**Không dùng tùy chọn kiểu --kubelet-insecure-tls cho production chỉ để làm hệ thống giám sát hoạt động**, vì nó bỏ xác minh danh tính HTTPS endpoint và tăng nguy cơ MITM.

### 8.3. Kubelet authn/authz cần được kiểm tra độc lập

Một cấu hình authentication tốt nhưng authorization quá rộng vẫn có nguy cơ, và ngược lại. Thực hiện review bằng hai danh sách riêng:

- **Ai có thể tự xác thực?** Node/client certificate CA, bearer token via webhook, anonymous disabled.
- **Danh tính đó được làm gì?** nodes/proxy, metrics/stats/log/pod subresources, Node authorizer, RBAC và request authorization behavior cụ thể phiên bản.

Đây là **kiểm tra chính sách**, không phải việc thử các API nhạy cảm từ mạng của Pod trái phép.

## 9. Giới hạn đường mạng tới kubelet và host management

### 9.1. NetworkPolicy Pod-to-Pod không bao phủ mọi đường tới host

Kubernetes NetworkPolicy chuẩn chủ yếu mô tả ingress/egress của Pod theo L3/L4. Hành vi đối với kết nối Pod ↔ node, hostNetwork, node-local DNS, service DNAT và đường đi từ host có thể phụ thuộc CNI và topology.

**Không khẳng định rằng default-deny egress đã chặn kubelet** nếu chưa kiểm tra trên CNI/node thực tế. Một số traffic từ Pod tới node chứa Pod hoặc các host endpoint có ngoại lệ hoặc áp dụng policy khác. NetworkPolicy cũng **không** chặn Unix socket đã được mount vào Pod.

### 9.2. Mô hình bảo vệ nhiều tầng

~~~mermaid
flowchart LR
    WORK["Pod ứng dụng"] --> NP["CNI Pod egress policy"]
    NP --> FW["Node firewall / VPC security group / host endpoint policy"]
    FW --> K["Kubelet secure API"]
    K --> AUTH["TLS + authentication + authorization"]
    API["Kubernetes API server"] -->|đường được phép| FW
    MON["Metrics được ủy quyền"] -->|đường được phép| FW
    RUNTIME["CRI socket"] --> FS["Host filesystem permissions + no hostPath"]
~~~

Phân tách các quyền:

- **Network:** Chỉ API server/metrics collector quản lý được phép kết nối tới kubelet HTTPS theo nguồn, cổng, interface.
- **Identity:** Người gọi được xác thực đúng, certificate chain hợp lệ, token được kiểm tra.
- **Authorization:** Chỉ endpoint/subresource cần thiết được cấp quyền.
- **Host:** File ACL, LSM, node lifecycle, socket permissions; không đưa các đường dẫn này vào ứng dụng.
- **Workload:** Pod Security/admission không cho workload thông thường dùng hostNetwork, hostPID, privileged, hostPath và Linux capabilities nhạy cảm.
- **Cloud:** IMDS/metadata hardening và workload identity; giới hạn token/node role.

### 9.3. Node management network

Một thiết kế thường dùng là tách dải mạng/SG cho Kubernetes control plane, node, monitoring và workload egress. Không expose kubelet HTTPS ra Internet, cổng metrics hoặc admin dashboard không có auth. Nếu dùng self-managed node, cập nhật host firewall theo bộ điều khiển phù hợp; với managed cluster, quản lý qua API/setting của cloud thay vì sửa file node thủ công ngoài quy trình.

**Không dùng rule 0.0.0.0/0:10250** hoặc mở kubelet từ toàn bộ Pod CIDR như mặc định. Nếu metrics collector cần truy cập, allowlist các nguồn theo danh tính mạng và kiểm tra quyền API tương ứng.

### 9.4. Metadata endpoint không phải kubelet API

Nhiều cloud có instance metadata endpoint (thường có thể liên quan địa chỉ **169.254.169.254**). Nó có thể chứa dữ liệu định danh hoặc credential của node tùy cấu hình cloud. Dù không phải kubelet, đây là một điểm quản trị/danh tính cần bảo vệ khỏi Pod không tin cậy.

- Ưu tiên workload identity/Pod identity được ràng buộc đúng ServiceAccount.
- Giới hạn IAM role của node; không cấp quyền mọi bucket/secret cho instance profile.
- Dùng cơ chế hardening metadata mà cloud hỗ trợ như token request/IMDS settings và hop-limit khi thích hợp.
- Kiểm tra đường Pod → metadata trên CNI/node test; không tin một NetworkPolicy ipBlock đơn lẻ chặn được mọi đường host-local.
- Kiểm soát SSRF ở ứng dụng: URL allowlist, redirect/IP validation, không lấy nội dung tùy ý từ IP link-local/private.

## 10. Pod Security và node credential isolation

### 10.1. Cấu hình Pod bình thường không cần quyền node

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: app-no-node-access-example
spec:
  hostNetwork: false
  hostPID: false
  hostIPC: false
  automountServiceAccountToken: false
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
~~~

Đây là mẫu Pod học tập, không phải cấu hình hoàn chỉnh cho mọi ứng dụng. Với production hãy pin image digest đã scan/ký, cấu hình NetworkPolicy, resource/cgroup và không tự cấp ServiceAccount token nếu ứng dụng không cần API.

**Lưu ý:** **automountServiceAccountToken: false** làm giảm token được tự động mount, nhưng không phải biện pháp duy nhất chặn việc Pod gọi API/metadata; cần egress controls và RBAC. Nếu người có quyền tạo Pod có thể tự bật token mount hoặc hostPath, cần admission policy và kiểm soát quyền tạo Pod.

### 10.2. Pod Security Standards

Các profile **Baseline** và **Restricted** giúp giới hạn nhiều cách phá ranh giới node như privileged container, host namespace/hostPath và capabilities không được phép. Profile **Restricted** áp đặt các yêu cầu mạnh hơn như chạy không phải root, hạn chế privilege escalation và seccomp phù hợp.

Tuy nhiên, Pod Security Admission không tự bảo đảm mọi cổng kubelet được firewall chặn hoặc mọi token node không bị lộ. Cần kết hợp:

1. Pod Security Admission labels/namespace policy.
2. Admission engine bổ sung cho các path host nhạy cảm, service account, image và hostPorts.
3. RBAC hạn quyền tạo/update Pod, exec/port-forward, đọc Secret, sửa policy.
4. Node hardening và network segmentation theo CNI/cloud.

Với DaemonSet giám sát/hạ tầng thực sự cần hostPath hoặc hostNetwork, tạo namespace/node pool có owner, audit, policy ngoại lệ chặt chẽ. Đừng chuyển toàn cluster sang privileged để giải quyết một nhu cầu monitoring.

### 10.3. Điểm tin cậy của node

Một node chạy cùng nhiều Pod ở mức thông thường không tạo ranh giới bảo mật mạnh như giữa những máy độc lập hoàn toàn. Node root có khả năng tiếp cận nhiều dữ liệu và thao tác cục bộ; vì vậy với các workload đa tenant đặc biệt nhạy cảm, thiết kế thêm node pool riêng, sandbox runtime, VM-based isolation và secret/identity policy phù hợp.

## 11. Lab A — Kiểm tra quyền RBAC mà không gọi kubelet API

**Mục tiêu:** Tạo một ServiceAccount thử nghiệm chỉ có quyền đọc Pod trong namespace của nó. Xác minh yêu cầu đọc Pod được phép nhưng truy cập Secret, exec và **nodes/proxy** bị từ chối. Đây là **authorization check trên API server**, không phải thử khai thác kubelet thật.

**Điều kiện:** Cluster test, quyền tạo namespace/ServiceAccount/Role/RoleBinding, và quyền **impersonate** một ServiceAccount để dùng tham số **--as**. Nếu không có quyền impersonation, nhờ admin chạy phép kiểm tra theo quy trình; không xin đặc quyền rộng hoặc in ServiceAccount token làm đường vòng.

**Phạm vi:** Namespace **kubelet-boundary-lab-006** chỉ dùng khi chưa thuộc người khác. Lệnh cleanup xóa cả namespace, không chạy nếu namespace có tài nguyên không thuộc bài lab.

### 11.1. Chuẩn bị namespace và account tối thiểu

~~~bash
kubectl create namespace kubelet-boundary-lab-006

kubectl -n kubelet-boundary-lab-006 create serviceaccount pod-reader-006

kubectl -n kubelet-boundary-lab-006 create role pod-read-local \
  --verb=get,list \
  --resource=pods

kubectl -n kubelet-boundary-lab-006 create rolebinding pod-read-local-binding \
  --role=pod-read-local \
  --serviceaccount=kubelet-boundary-lab-006:pod-reader-006
~~~

Các lệnh tạo **Role** trong namespace chỉ cấp get/list đối với Pods tại namespace này; không cấp Secret, nodes hoặc subresource admin. **RoleBinding** tham chiếu ServiceAccount qua namespace/name cụ thể.

Kiểm tra các đối tượng được tạo:

~~~bash
kubectl -n kubelet-boundary-lab-006 get serviceaccount pod-reader-006
kubectl -n kubelet-boundary-lab-006 get role pod-read-local -o yaml
kubectl -n kubelet-boundary-lab-006 get rolebinding pod-read-local-binding -o yaml
~~~

### 11.2. Positive test: quyền đúng phạm vi

~~~bash
kubectl auth can-i get pods \
  --namespace=kubelet-boundary-lab-006 \
  --as=system:serviceaccount:kubelet-boundary-lab-006:pod-reader-006

kubectl auth can-i list pods \
  --namespace=kubelet-boundary-lab-006 \
  --as=system:serviceaccount:kubelet-boundary-lab-006:pod-reader-006
~~~

**Kỳ vọng:** Cả hai lệnh trả **yes**. Đây là bằng chứng được cấp đúng quyền đọc Pod; chưa chứng minh app đã chạy hay kết nối API thành công ở bên trong Pod.

### 11.3. Negative tests: không được phép đọc bí mật hoặc quyền node

~~~bash
# Không được đọc Secret trong namespace lab.
kubectl auth can-i get secrets \
  --namespace=kubelet-boundary-lab-006 \
  --as=system:serviceaccount:kubelet-boundary-lab-006:pod-reader-006

# Không được tạo exec session trong Pod khác.
kubectl auth can-i create pods/exec \
  --namespace=kubelet-boundary-lab-006 \
  --as=system:serviceaccount:kubelet-boundary-lab-006:pod-reader-006

# Không được proxy qua Kubernetes API tới node/kubelet.
kubectl auth can-i get nodes/proxy \
  --as=system:serviceaccount:kubelet-boundary-lab-006:pod-reader-006

# Không được đọc Pod ở namespace khác.
kubectl auth can-i get pods \
  --namespace=default \
  --as=system:serviceaccount:kubelet-boundary-lab-006:pod-reader-006
~~~

**Kỳ vọng:** Tất cả trả **no** theo Role/RoleBinding vừa tạo trong cluster test bình thường. Nếu có **yes**, kiểm tra ClusterRoleBinding hoặc policy khác đã cấp thêm quyền cho account hoặc nhóm rộng.

**Điểm quan trọng:** Nếu kubectl báo **Forbidden: cannot impersonate** hoặc một lỗi công cụ khác, **không** coi đó là kết quả “no”. Lỗi này cho biết identity đang chạy lab không có quyền impersonation, cần admin được ủy quyền kiểm tra. Không tự cấp cluster-admin hoặc tạo bearer token để né điều kiện.

### 11.4. Mô hình kết quả

| Kiểm tra | Kỳ vọng | Nếu sai |
| --- | --- | --- |
| get/list pods trong namespace lab | **yes** | Xem RoleBinding, namespace, identity |
| get secrets trong namespace lab | **no** | Audit role bổ sung/clusterrolebinding |
| create pods/exec trong namespace lab | **no** | Audit quyền exec/attach và admission |
| get nodes/proxy | **no** | Ưu tiên điều tra ngay: quyền node/proxy rất nhạy cảm |
| get pods ở namespace default | **no** | Kiểm tra quyền cluster-scope ngoài Role lab |

Khi làm trên môi trường thực, chạy các kiểm tra này bằng một principal audit có quyền impersonation được ghi nhận. Không thay quyền ServiceAccount production chỉ để test.

### 11.5. Cleanup có phạm vi

~~~bash
# CHỈ khi namespace thực sự do lab này tạo và không chứa tài nguyên người khác.
kubectl delete namespace kubelet-boundary-lab-006
~~~

Bước này hủy toàn bộ ServiceAccount/Role/RoleBinding trong namespace lab, **không** thay đổi kubelet, node, ClusterRoleBinding hoặc certificate của cluster.

## 12. Lab B — Mô phỏng điểm quản trị để kiểm thử NetworkPolicy

**Mục đích:** Kiểm chứng rằng một Pod **giả lập admin endpoint** có thể bị giới hạn ingress chỉ từ Pod được phê duyệt. Lab **không mở hay gọi cổng 10250 thật của kubelet**. Đây là phép đo CNI Pod-to-Pod; không thể dùng kết quả này để kết luận host/node management traffic đã bị chặn.

**Điều kiện:** Cluster test hỗ trợ và **thực thi NetworkPolicy ingress**. Cần quyền tạo namespace, Pod, Service, NetworkPolicy. Ở một số cluster, một CNI không hỗ trợ policy có thể nhận YAML nhưng không chặn traffic; negative test sẽ phát hiện điều đó.

### 12.1. Chuẩn bị ba Pod test

Dùng namespace **node-access-netlab-006** riêng, kiểm tra chưa có tài nguyên thuộc người khác:

~~~bash
kubectl create namespace node-access-netlab-006
~~~

Lưu YAML dưới đây thành **mock-endpoint-006.yaml** trong thư mục lab ngoài repository học liệu:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: fake-admin
  namespace: node-access-netlab-006
  labels:
    app: fake-admin
spec:
  automountServiceAccountToken: false
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: http
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          mkdir -p /tmp/www
          printf 'mock-management-only\n' > /tmp/www/index.html
          exec httpd -f -p 8080 -h /tmp/www
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      ports:
        - name: http
          containerPort: 8080
      volumeMounts:
        - name: scratch
          mountPath: /tmp
  volumes:
    - name: scratch
      emptyDir:
        medium: Memory
        sizeLimit: 16Mi
---
apiVersion: v1
kind: Service
metadata:
  name: fake-admin
  namespace: node-access-netlab-006
spec:
  type: ClusterIP
  selector:
    app: fake-admin
  ports:
    - name: http
      port: 8080
      targetPort: 8080
---
apiVersion: v1
kind: Pod
metadata:
  name: ops-client
  namespace: node-access-netlab-006
  labels:
    role: ops
spec:
  automountServiceAccountToken: false
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: app-client
  namespace: node-access-netlab-006
  labels:
    role: application
spec:
  automountServiceAccountToken: false
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

**Lưu ý thực tế:** Ví dụ dùng BusyBox **httpd** applet có trong nhiều bản build BusyBox. Nếu image cụ thể không có **httpd**, Pod fake-admin có thể CrashLoop; phải kiểm tra log rồi thay bằng HTTP test image được phê duyệt, không bật privileged để sửa. Với production, dùng image theo digest đã scan/ký và có resource limits, liveness/readiness phù hợp.

~~~bash
kubectl apply -f mock-endpoint-006.yaml

kubectl -n node-access-netlab-006 wait --for=condition=Ready \
  pod/fake-admin --timeout=90s

kubectl -n node-access-netlab-006 wait --for=condition=Ready \
  pod/ops-client --timeout=90s

kubectl -n node-access-netlab-006 wait --for=condition=Ready \
  pod/app-client --timeout=90s

kubectl -n node-access-netlab-006 get pod,service -o wide
~~~

Nếu baseline thiếu Pod ready hoặc Service chưa có endpoint, phải sửa vấn đề đó trước khi đánh giá NetworkPolicy.

### 12.2. Baseline: chưa áp policy thì hai client đều vào được

~~~bash
kubectl -n node-access-netlab-006 exec ops-client -- \
  wget -q -T 3 -O - http://fake-admin:8080/

kubectl -n node-access-netlab-006 exec app-client -- \
  wget -q -T 3 -O - http://fake-admin:8080/
~~~

**Kỳ vọng:** Hai lần đều in **mock-management-only**. Không dùng bất kỳ cổng kubelet thật, node IP hay node credential.

### 12.3. Chỉ cho role=ops kết nối

Lưu thành **allow-ops-only-006.yaml**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: only-ops-can-access-mock
  namespace: node-access-netlab-006
spec:
  podSelector:
    matchLabels:
      app: fake-admin
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: ops
      ports:
        - protocol: TCP
          port: 8080
~~~

~~~bash
kubectl apply -f allow-ops-only-006.yaml
kubectl -n node-access-netlab-006 describe \
  networkpolicy only-ops-can-access-mock

# Positive test.
kubectl -n node-access-netlab-006 exec ops-client -- \
  wget -q -T 3 -O - http://fake-admin:8080/

# Negative test: request từ app-client phải bị chặn.
kubectl -n node-access-netlab-006 exec app-client -- \
  sh -ec '
    if wget -q -T 3 -O /dev/null http://fake-admin:8080/; then
      echo "FAIL: unapproved client can reach mock management endpoint"
      exit 1
    else
      echo "PASS: unapproved client denied"
    fi
  '
~~~

**Kỳ vọng:** **ops-client PASS**, **app-client bị từ chối**. Nếu cả hai thất bại, kiểm tra DNS/Service/HTTP process. Nếu cả hai thành công, kiểm tra CNI enforcement, Pod labels, namespace policies và network dataplane; **kubectl apply thành công không chứng minh policy đã có tác dụng**.

### 12.4. Giới hạn của phép thử

Đây là policy ingress của **một Pod giả lập** ở port **8080**, không phải kubelet trên node, không phải hostNetwork và không phải metadata endpoint. Để bảo vệ kubelet thật, phải kết hợp host firewall, identity, kubelet authn/authz và các phép kiểm chứng trên node test theo quy trình quản trị. Không viết báo cáo “đã chặn kubelet” chỉ dựa vào lab B.

Một Pod có thể được tạo với label **role=ops** nếu người dùng được quyền tự chọn label trong namespace. Production cần hạn quyền tạo/sửa Pod hoặc dùng admission/identity đáng tin cậy; với API thực sự nhạy cảm phải thêm authentication và authorization tại endpoint.

### 12.5. Cleanup

~~~bash
# Chỉ dọn namespace lab do bạn tạo, không dọn namespace của người khác.
kubectl delete namespace node-access-netlab-006
~~~

Không sửa kubelet configuration, không cấp **nodes/proxy** và không thay host firewall trong lab này.

## 13. Read-only audit checklist trên node được phép quản trị

Phần này dành cho platform/infra admin kiểm kê trên **node test hoặc node họ được giao quản lý**, không phải lệnh chạy từ một Pod không tin cậy. Tùy distro và systemd, đường dẫn kubelet có thể khác.

### 13.1. Kiểm kê cổng và tiến trình

~~~bash
# Chỉ trên node được phép audit, không quét node khác.
sudo ss -lntp | grep -E ':(10250|10255)[[:space:]]' || true

# Quan sát trạng thái dịch vụ nếu node dùng systemd.
sudo systemctl status kubelet --no-pager
~~~

Nếu **10255** lắng nghe, cần đánh giá vì sao read-only port cũ đang bật. Không tự tắt trực tiếp trên production trước khi xác định thành phần đang phụ thuộc và runbook rollback. Cổng 10250 mở không tự là lỗi nếu chỉ nguồn hợp lệ đi tới và kubelet TLS/authn/authz đúng.

### 13.2. Kiểm tra file mode/owner mà không in credential

~~~bash
# Chỉ xem metadata file; KHÔNG cat file kubeconfig/private key.
sudo stat -c '%a %U:%G %n' /etc/kubernetes/kubelet.conf

sudo stat -c '%a %U:%G %n' /var/lib/kubelet/pki

# Đường dẫn có thể không tồn tại ở một số distribution.
# Nếu không có, kiểm tra source of truth của nền tảng.
~~~

Không sử dụng **cat**, **grep** hay **base64** trên file chứa private key để gửi kết quả lên ticket. Audit nên ghi trạng thái **quyền có giới hạn/không**, loại đường dẫn và owner đã được phê duyệt; không ghi giá trị credential. Thư mục Pki thường chỉ nên được đọc bởi root/kubelet hoặc nhóm quản trị được cấp quyền.

### 13.3. Đối chiếu cấu hình kubelet

Trên node tự quản lý dùng kubelet config file, nhóm platform có thể kiểm tra đường cấu hình được tham chiếu trong service manager và đối chiếu các trường:

| Điều kiện | Kỳ vọng bảo mật |
| --- | --- |
| readOnlyPort | **0** |
| authentication.anonymous.enabled | **false** |
| authentication.webhook.enabled | **true** nếu triển khai dùng token webhook |
| authorization.mode | **Webhook** theo baseline cluster |
| TLS serving cert | Root CA tin cậy, SAN phù hợp, không quá hạn |
| Kubelet client cert | Rotation hoạt động, Node identity đúng node |
| Network access 10250 | Chỉ control plane/metrics được phê duyệt |
| Secret/socket mounts từ host | Không mount vào workload thông thường |
| Node OS / kubelet patch | Trong policy cập nhật, có audit khi sửa |

Nếu bản phân phối đặt kubelet configuration trong ConfigMap, node image hoặc API provider, đọc cấu hình được quản trị công bố và tránh ghi đè file trực tiếp. Không xem một cấu hình mẫu là bằng chứng trạng thái thực tế.

### 13.4. Kiểm tra sự kiện CSR và RBAC từ API server

~~~bash
# Lệnh quan sát, cần quyền cluster-scope tương ứng.
kubectl get csr

# Chỉ mô tả CSR cụ thể do admin đã xác định.
kubectl describe csr CSR_NAME

# Đánh giá quyền principal audit hoặc ServiceAccount đã biết.
kubectl auth can-i get nodes/proxy

# Xem Node status, không lấy secret node.
kubectl get nodes -o wide
~~~

**CSR_NAME** là placeholder. Với CSR chưa được phê duyệt, cần kiểm tra signerName, requester, usages, node identity và chứng cứ hợp lệ trước khi quyết định. Không approve toàn bộ CSR bằng wildcard. Khi đọc CSR, công cụ có thể hiển thị dữ liệu certificate request; hạn quyền log và không đưa output nhạy cảm lên kênh công khai.

## 14. Giám sát và phát hiện vượt ranh giới node

### 14.1. Các nguồn dữ liệu quan trọng

| Nguồn | Tín hiệu cần quan sát | Khi nào đáng điều tra |
| --- | --- | --- |
| Kubernetes API audit | nodes/proxy, pods/exec, CSR create/approve, RBAC changes | Principal không thuộc danh sách được phép dùng quyền node |
| Kubelet logs | Lỗi authn/authz, client cert/serving TLS, restart, bất thường request | Nhiều lỗi 401/403, thay đổi nguồn kết nối |
| Node firewall/CNI flow logs | Nguồn Pod/IP tới node 10250, SSH, admin ports | App workload cố kết nối quản trị node |
| Kubelet certificate monitoring | Gần hết hạn, xoay vòng fail, CSR bất thường | Một node không nhận cert mới hoặc identity sai |
| Container runtime logs | Thao tác không do kubelet/platform thực hiện | Socket bị mount/abuse, container lạ |
| Pod admission logs | privileged/hostNetwork/hostPath bị từ chối | Workload cố vượt ranh giới |
| Cloud audit/metadata logs nếu có | Identity bất thường, request qua node role | Pod/runner dùng metadata credential sai phạm vi |
| Node integrity signals | File kubelet.conf/pki thay đổi ngoài change window | Credential bị sửa hoặc node compromise |

**Chú ý riêng tư:** Log có thể chứa URL, hostname, ServiceAccount identity và metadata nhạy cảm. Không bật debug log làm lộ raw bearer token, private key hoặc nội dung Secret. Hạn quyền truy cập và retention.

### 14.2. Một số alert minh họa

- Principal ứng dụng bình thường bất ngờ được cấp **nodes/proxy**, **nodes/log** hoặc quyền node subresource rộng.
- Có CSR mới từ identity/node name không nằm trong danh sách node provisioning.
- Kubelet read-only port được bật lại sau rollout.
- Công cụ metrics chuyển sang chế độ bỏ xác minh TLS.
- Pod application mount **/etc/kubernetes**, **/var/lib/kubelet**, **/run/containerd** hoặc Docker socket.
- Node workload bình thường bắt đầu kết nối tới nhiều IP node hoặc metadata endpoint.
- Certificate node bị thay đổi ngoài lịch rotation hoặc Node authorizer/NodeRestriction bị tắt trong thay đổi control plane.

Cần so sánh với baseline của DaemonSet hệ thống, autoscaler, CNI, CSI và metrics agents để tránh false positive.

## 15. Troubleshooting: không bật privileged hay tắt TLS để chữa lỗi

| Triệu chứng | Khả năng thường gặp | Cách điều tra an toàn |
| --- | --- | --- |
| Metrics-server không lấy được metric kubelet | Serving CA/SAN không khớp, network/firewall, quyền hoặc phiên bản | Kiểm tra log, TLS chain, node IP, RBAC, allowlist 10250 |
| Kubelet API trả 401 | Thiếu/không hợp lệ credential hoặc authn mode | Xem authn config, TokenReview/webhook, certificate |
| Kubelet API trả 403 | Đã đi qua authn nhưng không đủ quyền | Xem SAR/RBAC/Node subresources, không cấp wildcard |
| Kết nối node 10250 timeout | Firewall, route, CNI, host endpoint policy hoặc kubelet không lắng nghe | Kiểm tra từ phía admin/flow logs, không mở 0.0.0.0/0 |
| Node NotReady sau sửa kubelet config | Kubelet không khởi động, lỗi file/flag, mất liên lạc API | systemctl/journal trên node được quản lý, rollback có kế hoạch |
| CSR rotation bị Pending | Approver policy, signer, identity, SAN sai | kubectl get/describe csr, chứng cứ của node provisioning |
| Pod không chạy vì Pod Security từ chối hostPath | Workload yêu cầu đặc quyền không phù hợp namespace | Thiết kế lại app, dùng API chính thức, ngoại lệ có review |
| Lab B policy tồn tại nhưng unapproved Pod vẫn gọi được | CNI không enforce, labels sai, policy khác | Packet path, CNI logs, test lại |
| SA trong Lab A đọc được nodes/proxy | Có role/clusterrolebinding khác cấp quyền | Audit effective RBAC, gỡ quyền dư theo change process |
| Đã tắt hostNetwork nhưng Pod vẫn tới metadata | Đường node-local/cloud metadata hoặc egress khác | Host firewall/IMDS policy và test theo nền tảng |
| Port 10255 không lắng nghe nhưng logs vẫn lộ | Đường API hoặc quyền nodes/log/proxy quá rộng | RBAC, kubelet HTTPS authn/authz, audit đường truy cập |

**Không lấy trạng thái “monitoring hiển thị lại” làm lý do chấp nhận** tắt TLS verify, bật anonymous auth, cấp cluster-admin hay mount CRI socket vào agent.

## 16. Runbook ứng phó khi nghi kubelet credential hoặc host management bị lộ

**Tình huống:** Cảnh báo cho biết một Pod ứng dụng đã cố truy cập node admin endpoint; sau đó xuất hiện request dùng danh tính node hoặc một file kubelet credential bị lộ do hostPath.

1. **Xác nhận nguồn báo động:** Ghi Pod UID, namespace, node, ServiceAccount, image digest, source/destination IP, port, thời gian và log liên quan. Phân biệt request chỉ bị chặn với request đã được xử lý.
2. **Cô lập hợp lý:** Hạn traffic của workload nghi ngờ, tạm dừng rollout; nếu có dấu hiệu node compromise, phối hợp nhóm platform cô lập hoặc cordon/drain node theo IR runbook. Không làm mất chứng cứ bằng cách xóa ngay toàn bộ Pod/volume.
3. **Xác định đường đi:** Kubelet HTTPS, Kubernetes API proxy, CRI socket, hostPath, kubeconfig, cloud metadata hay SSH? Mỗi đường có cơ chế thu hồi khác.
4. **Đánh giá credential:** Xác định certificate/token/role nào có thể bị lộ, thời hạn, phạm vi Node authorizer/RBAC và các lần sử dụng bất thường. Không đăng tải private key/token để nhờ phân tích.
5. **Cắt quyền:** Chặn endpoint ở firewall, gỡ RBAC dư (đặc biệt nodes/proxy), ngăn mount hostPath/socket và revoke token/certificate hoặc reprovision node theo khả năng nền tảng.
6. **Điều tra node:** Với dấu hiệu host root compromise, coi Pod/Secret tại node và container runtime là có thể bị ảnh hưởng; kiểm tra integrity và tránh tái sử dụng nguyên trạng node chưa sạch.
7. **Phục hồi:** Cấp lại node qua cơ chế provisioning đáng tin, rotate node/client/serving credentials và Secrets có khả năng lộ, kiểm tra Node authorizer/NodeRestriction, triển khai lại workload từ image đã xác minh.
8. **Kiểm chứng:** Chạy lại RBAC negative tests, kiểm tra firewall 10250 và cổng quản trị, xác nhận không có socket mounts bất thường, metrics-server dùng TLS hợp lệ, node Ready/Pod health PASS.
9. **Hậu kiểm:** Giữ audit evidence, xác định nguyên nhân root cause, bổ sung detection và owner cho từng ngoại lệ.

**Không chỉ xoay certificate rồi kết luận đã sạch nếu node OS bị chiếm quyền.** Attacker còn ở node có thể lấy credential mới và tiếp tục ảnh hưởng các Pod cùng host. Quy trình an toàn thường cần đánh giá hoặc thay node, rồi mới tin credentials mới.

## 17. Chính sách ngoại lệ dành cho agent hệ thống

Một số DaemonSet (CSI/CNI, monitoring, security agent) thật sự cần hostNetwork, hostPath, hostPID hoặc quyền cao. Điều đó không làm các ngoại lệ trở nên an toàn mặc định.

Mỗi ngoại lệ phải có:

1. **Chủ sở hữu:** Team chịu trách nhiệm bảo trì, on-call và audit.
2. **Lý do kỹ thuật:** Tại sao API thông thường, metrics endpoint chuẩn hoặc node agent tách biệt không đáp ứng được.
3. **Phạm vi rõ:** Namespace/ServiceAccount, node pool, hostPath cụ thể, path read-only khi có thể, capabilities nhỏ nhất.
4. **Danh tính mạnh:** Image digest đã scan/ký, registry cho phép, workload identity, RBAC và admission controls.
5. **Tách biệt:** Dedicated nodes hoặc network policy, tránh chung môi trường với Pod không tin cậy.
6. **Thời hạn và review:** Ticket, ngày hết hạn, điều kiện rollback.
7. **Bằng chứng:** Test trên staging, log, monitoring và phương án IR nếu agent bị chiếm quyền.

Ví dụ một công cụ chỉ cần **node metrics** không nên được cấp **CRI socket**, toàn bộ **/var/lib/kubelet** hoặc **nodes/proxy** nếu endpoint/role metrics nhỏ hơn đủ đáp ứng. Kiểm tra chính xác quyền tối thiểu của phiên bản Kubernetes và metrics collector cụ thể.

## 18. Checklist kiểm soát kubelet và danh tính node

### Kubelet endpoint

- [ ] Cổng read-only **10255** đã tắt (**readOnlyPort: 0**) và xác minh trên node.
- [ ] Kubelet HTTPS chỉ mở tới control plane/metrics/ops cần thiết, không công khai Internet.
- [ ] Kubelet anonymous authentication tắt, token webhook/chứng thư được kiểm soát.
- [ ] Authorization Webhook hoặc mô hình được nền tảng hỗ trợ đã bật và kiểm chứng.
- [ ] Client xác minh serving certificate CA/SAN/expiry, không tắt TLS verify.
- [ ] Cấu hình kubelet có source of truth, review và rollback.

### Node credential và quyền API

- [ ] kubelet.conf, client private key, serving key và bootstrap config có ACL/owner chặt, không lộ vào Pod.
- [ ] Client credential rotation, serving certificate lifecycle và CSR approval có chủ sở hữu.
- [ ] Node authorizer/NodeRestriction được cấu hình đúng theo distribution.
- [ ] Role/ClusterRole/Binding không cấp **nodes/proxy** hoặc quyền wildcard dư cho app/CI.
- [ ] ServiceAccount application chỉ có quyền thực sự cần; không tự mount token khi không dùng API.
- [ ] API audit theo dõi CSR, nodes/proxy, exec/portforward và thay đổi cluster RBAC.

### Host, network và runtime

- [ ] Không mount Docker/containerd/CRI socket hay kubelet pki vào app.
- [ ] Admission/Pod Security hạn privileged, hostNetwork, hostPath, hostPID/hostIPC.
- [ ] Host firewall/VPC/CNI host endpoint controls bảo vệ node admin/SSH/metrics.
- [ ] Metadata endpoint được harden, node IAM role tối thiểu; app dùng workload identity.
- [ ] Đã kiểm chứng giới hạn NetworkPolicy cho Pod-to-node theo CNI thật; không giả định default-deny là đủ.
- [ ] Workload nhạy cảm được cân nhắc node pool/sandbox riêng.

### Diễn tập và vận hành

- [ ] Positive test quyền hợp lệ và negative test nodes/proxy/Secret/exec được ghi nhận.
- [ ] Policy ingress của Pod giả lập đã được CNI thực thi, có flow evidence.
- [ ] Có cảnh báo cho port cũ, wildcard RBAC, socket hostPath, cert gần hết hạn và kết nối node lạ.
- [ ] Có runbook cô lập node, rotate/revoke credential, rà soát Secret, reprovision và rollout.
- [ ] Khi chưa xác minh được một điều kiện, ghi rõ trạng thái **UNKNOWN/BLOCKED**, không tự đánh dấu PASS.

## 19. Bài tập tổng hợp: ứng dụng bị SSRF và rủi ro node

**Bối cảnh:** Một cluster có API xử lý URL do người dùng cung cấp. Audit phát hiện API Pod cố kết nối tới node management port, ServiceAccount ứng dụng đang có ClusterRoleBinding cấp quyền **nodes/proxy**, metrics-server dùng chế độ bỏ xác minh TLS vì certificate của kubelet sai SAN, và một DaemonSet có hostPath mount toàn bộ **/var/lib/kubelet** để đọc log. Nhóm yêu cầu giữ hoạt động của hệ thống nhưng phải thu hẹp các ranh giới có nguy cơ leo thang.

**Yêu cầu:**

1. Vẽ đường truy cập Pod → node IP, Pod → API server → nodes/proxy → kubelet, và Pod/DaemonSet → hostPath; nêu lớp kiểm soát cho từng đường.
2. Phân biệt lỗi kết nối TCP bị chặn, phản hồi 401 và phản hồi 403; không khẳng định truy cập được nếu không có chứng cứ.
3. Kiểm kê RBAC và gỡ quyền nodes/proxy khỏi ServiceAccount ứng dụng bằng kế hoạch thay đổi có review; đo lại quyền bằng **kubectl auth can-i**.
4. Đề xuất sửa serving certificate và CA/SAN cho metrics-server, không sử dụng insecure TLS.
5. Thiết kế giải pháp thu thập log/metric không đòi mount toàn bộ kubelet pki/pods hoặc runtime socket; nếu vẫn cần hostPath, áp dụng ngoại lệ có kiểm soát.
6. Đề xuất host firewall và metadata hardening phù hợp, kèm negative test trên node staging được phép.
7. Thiết kế xử lý sự cố nếu kubelet client credential đã thực sự bị sao chép: cô lập, rotate, reprovision, xét lại Pod secrets và audit API.
8. Chuẩn bị checklist nghiệm thu để chủ dịch vụ, platform và security cùng ký duyệt.

### Rubric nghiệm thu

| Tiêu chí | Bằng chứng cần có |
| --- | --- |
| Bản đồ ranh giới | Nêu riêng API server, kubelet, socket runtime, node và metadata |
| Least privilege | App không còn nodes/proxy, không được đọc Secret/exec nếu không cần |
| TLS đúng | Kubelet serving cert hợp lệ, không tắt verification |
| Mạng | Có host/VPC firewall, CNI behavior được xác minh, không mở admin port rộng |
| Node credentials | File ACL/rotation/CSR/Node authorizer, không hostPath nhạy cảm |
| Positive test | Ứng dụng/monitoring hợp lệ vẫn hoạt động |
| Negative test | App không thể dùng quyền node hoặc truy cập endpoint mock trái phép |
| Khả năng ứng phó | Runbook IR, audit evidence, rollback và thay node khi cần |

### Câu hỏi tự kiểm tra

1. Kubelet HTTPS port 10250 và read-only port 10255 khác nhau ở mục đích, cơ chế bảo vệ ra sao?
2. Vì sao **authentication** và **authorization** của kubelet không thể thay thế cho nhau?
3. **nodes/proxy** có rủi ro gì khi cấp cho một ứng dụng chỉ cần đọc ConfigMap?
4. **Node authorizer** và **NodeRestriction** có bảo vệ hoàn toàn một node bị root compromise không?
5. Một read-only hostPath mount tới **/var/lib/kubelet/pki** có an toàn vì nó chỉ đọc không? Vì sao?
6. Tại sao cần phân biệt kubelet client certificate với kubelet serving certificate?
7. Tại sao NetworkPolicy default-deny Pod egress không tự chứng minh kubelet/metadata bị chặn?
8. Vì sao không nên dùng **--kubelet-insecure-tls** chỉ để metrics-server hết báo lỗi?
9. Nếu trong Lab A xuất hiện lỗi **cannot impersonate**, đó có phải bằng chứng ServiceAccount không có quyền nodes/proxy không?
10. Sau khi phát hiện node credential bị lộ, tại sao có thể cần thay node chứ không chỉ xoay certificate?

## 20. Nguồn tham khảo và ghi nhớ

**Tài liệu chính thức để đối chiếu phiên bản và cấu hình:**

- Kubernetes — Kubelet authentication/authorization: https://kubernetes.io/docs/reference/access-authn-authz/kubelet-authn-authz/
- Kubernetes — Kubelet Configuration API: https://kubernetes.io/docs/reference/config-api/kubelet-config.v1beta1/
- Kubernetes — Node authorization: https://kubernetes.io/docs/reference/access-authn-authz/node/
- Kubernetes — NodeRestriction admission: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/#noderestriction
- Kubernetes — RBAC authorization: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes — Network Policies: https://kubernetes.io/docs/concepts/services-networking/network-policies/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/

**Ghi nhớ:**

- **Kubelet là thành phần quản trị node, không phải API ứng dụng.** Cổng HTTPS, quyền node và socket runtime phải được bảo vệ bằng nhiều lớp.
- **Node credential có thể trao quyền vượt khỏi một Pod.** Không mount kubelet kubeconfig/certificate, /var/lib/kubelet hay CRI socket vào workload thông thường.
- **nodes/proxy là quyền nhạy cảm.** Chỉ cấp subresource quyền nhỏ nhất cần thiết, audit các ServiceAccount và ClusterRoleBinding.
- **Kubelet cần TLS, authentication và authorization đúng**; tắt read-only port, anonymous access và không dùng insecure TLS để vượt lỗi chứng thư.
- **Pod NetworkPolicy không thay thế host firewall và node hardening.** Endpoint node, hostNetwork, metadata và Unix socket đòi lớp bảo vệ riêng.
- **Kiểm chứng bằng test có thể lặp lại:** RBAC positive/negative, Pod mock endpoint có policy, read-only audit và runbook xử lý credential lộ; không thử khai thác kubelet thật.
