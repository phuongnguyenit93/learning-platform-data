# Quản lý chứng chỉ, thời hạn hiệu lực và luân chuyển thông tin xác thực

Control plane Kubernetes phụ thuộc vào nhiều kết nối được xác thực: `kubectl` gọi API server, API server nói chuyện với etcd và kubelet, các controller truy cập API, còn node phải tự chứng minh danh tính với cluster. Nếu chứng chỉ X.509 hết hạn, thông tin xác thực bị lộ hoặc một khóa ký không còn đáng tin, workload đang chạy có thể vẫn phục vụ trong thời gian ngắn nhưng **khả năng điều phối, cấp phát Pod, cập nhật trạng thái và xử lý sự cố** bị ảnh hưởng nghiêm trọng. Việc gia hạn sai thứ tự còn có thể khiến các thành phần control plane mất khả năng giao tiếp với nhau.

Bài thuộc chương **Vận hành control plane** của học phần `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Trong phạm vi từ Pod, Deployment và Service tới networking, lưu trữ, scheduling, RBAC và autoscaling, mục tiêu ở đây là quản lý **vòng đời danh tính** để các bộ điều khiển tiếp tục đưa trạng thái thực tế về trạng thái mong muốn. Người học sẽ xác định loại chứng chỉ hoặc credential đang sử dụng, kiểm tra hạn, lập kế hoạch gia hạn/luân chuyển, xác minh sau thay đổi và phục hồi an toàn khi xảy ra sự cố.

## 1. Phân biệt chứng chỉ, khóa và thông tin xác thực

Các từ “certificate renewal” và “credential rotation” thường bị dùng lẫn nhau. Chúng có thể liên quan nhưng không cùng nghĩa:

| Thành phần | Bản chất | Khi nào cần xử lý? |
| --- | --- | --- |
| **Chứng chỉ TLS/X.509** | Tài liệu số có public key, danh tính, issuer, `NotBefore`, `NotAfter`, SAN và chữ ký của CA | Sắp hết hạn, danh tính/SAN thay đổi, khóa riêng bị lộ hoặc CA không còn được tin cậy |
| **Private key** | Khóa bí mật chứng minh quyền sở hữu chứng chỉ hoặc ký token/chứng chỉ | Bị lộ, yếu, bị thu hồi, hoặc theo chính sách xoay khóa định kỳ |
| **Certificate Authority (CA)** | Gốc/trung gian tin cậy dùng ký chứng chỉ khác | CA hết hạn, khóa CA bị lộ hoặc phải thay đổi chuỗi tin cậy |
| **Kubeconfig client credential** | Chứng chỉ client, token hoặc cơ chế đăng nhập qua plugin trong cấu hình truy cập API | Chứng chỉ/token hết hạn, tài khoản đổi quyền, lộ kubeconfig, thay đổi IdP |
| **ServiceAccount token** | Bearer token dùng workload truy cập Kubernetes API, thường có thời hạn và audience | Token hết hạn, Pod thay đổi, quyền ServiceAccount đổi, khóa ký bị luân chuyển |
| **Bootstrap token** | Token tạm để node gia nhập cluster theo quy trình bootstrap | Token hết hạn, đã sử dụng xong, cần vô hiệu hóa hoặc tạo đợt join mới |
| **Khóa ký ServiceAccount** | Khóa ký/kiểm tra JWT, **không phải** chứng chỉ TLS thông thường | Khóa lộ, yêu cầu thay đổi khóa hoặc trust của token |

**Gia hạn** (*renewal*) tạo chứng chỉ mới để thay chứng chỉ sắp hết hạn, có thể vẫn dùng CA và private key theo cơ chế công cụ. **Luân chuyển khóa** (*key rotation*) thay đổi khóa ký/khóa riêng và cập nhật những thành phần kiểm tra chữ ký. **Thay CA** (*CA rotation*) rộng hơn nhiều: toàn bộ bên tin cậy CA cũ và chứng chỉ do CA ký có thể cần cập nhật theo nhiều giai đoạn. Gia hạn một chứng chỉ lá không tự động vô hiệu hóa mọi bản sao chứng chỉ cũ còn hiệu lực.

### Đường đi xác thực trong control plane

```mermaid
flowchart TD
    U[kubectl, automation hoặc client] -->|TLS và client credential| A[kube-apiserver]
    K[kubelet trên node] -->|client TLS certificate| A
    A -->|TLS client certificate| E[etcd]
    A -->|client certificate| K
    C[kube-controller-manager] -->|kubeconfig hoặc client credential| A
    S[kube-scheduler] -->|kubeconfig hoặc client credential| A
    A -->|requestheader và front-proxy trust| X[Aggregated API server]
    T[Pod dùng ServiceAccount token] -->|Bearer token| A
    P[CA và trust bundle] -.xác thực chứng chỉ.-> A
    P -.xác thực chứng chỉ.-> E
    P -.xác thực chứng chỉ.-> K
```

Sơ đồ mô tả các kết nối phổ biến, không khẳng định mọi cluster dùng cùng một CA, cách phân phối khóa hoặc kiểu xác thực. Cluster tự quản lý bằng **kubeadm**, cluster managed trên cloud và môi trường có **external CA** có quyền vận hành khác nhau. Hãy xác định kiến trúc thật trước khi áp dụng bất kỳ lệnh gia hạn nào.

## 2. Lập danh mục chứng chỉ và bên sở hữu

Trong cluster do kubeadm quản lý, nhiều chứng chỉ control plane và kubeconfig thường nằm dưới `/etc/kubernetes` trên node control plane. Danh mục minh họa:

| Chứng chỉ hoặc credential | Vai trò | Ví dụ đường dẫn trong kubeadm |
| --- | --- | --- |
| API server serving certificate | Chứng minh danh tính endpoint Kubernetes API cho client | `/etc/kubernetes/pki/apiserver.crt` và `.key` |
| API server → kubelet client | Cho API server xác thực khi truy cập API kubelet trên node | `/etc/kubernetes/pki/apiserver-kubelet-client.crt` và `.key` |
| API server → etcd client | Cho API server kết nối etcd qua mTLS | `/etc/kubernetes/pki/apiserver-etcd-client.crt` và `.key` |
| etcd server/peer | Bảo vệ kết nối tới etcd và giữa các thành viên etcd | `/etc/kubernetes/pki/etcd/server.crt`, `peer.crt` và các khóa tương ứng |
| etcd healthcheck client | Xác thực cho kiểm tra sức khỏe etcd cục bộ | `/etc/kubernetes/pki/etcd/healthcheck-client.crt` và `.key` |
| Front proxy client và CA | Xác thực cơ chế aggregation/requestheader với API mở rộng | `/etc/kubernetes/pki/front-proxy-client.crt`, `front-proxy-ca.crt` |
| Kubeconfig của control plane/admin | Danh tính client để gọi API | `/etc/kubernetes/admin.conf`, `controller-manager.conf`, `scheduler.conf`; một số phiên bản có thêm kubeconfig khác |
| Kubelet client certificate | Danh tính node `system:node:<node-name>` khi gọi API; thường do kubelet tự xoay | `/var/lib/kubelet/pki/kubelet-client-current.pem` trên node dùng kubeadm thông thường |
| ServiceAccount signing keys | Ký/xác minh token ServiceAccount, không được kiểm tra như TLS certificate | `/etc/kubernetes/pki/sa.key`, `/etc/kubernetes/pki/sa.pub` trong cách cài kubeadm thường gặp |

**Đường dẫn là ví dụ cho kubeadm**, không phải tiêu chuẩn áp dụng cho mọi bản phân phối. Managed Kubernetes có thể không cho truy cập filesystem control plane; cluster dùng external etcd có vị trí CA và chứng chỉ khác. Một file kubeconfig có thể chứa chứng chỉ đã nhúng dưới dạng `client-certificate-data`, hoặc chỉ chứa đường dẫn file, token, `exec` authentication. Việc quản lý hết hạn phụ thuộc loại credential thực sự được client dùng.

### Cần kiểm tra những thuộc tính nào?

Đối với mỗi chứng chỉ, ghi nhận ít nhất: thành phần chủ sở hữu, file hoặc endpoint đang được dùng, issuer/CA, `NotBefore`, `NotAfter`, Subject, SAN, nơi giữ private key, cơ chế gia hạn, người phê duyệt và cách đưa chứng chỉ mới vào tiến trình. Đối với credential không phải X.509, ghi nhận thời hạn token, audience, phạm vi RBAC, cơ chế thu hồi và nơi nó được phân phối.

| Điều kiện quan sát | Ý nghĩa chẩn đoán |
| --- | --- |
| `NotAfter` gần thời gian hiện tại | Chứng chỉ sắp hết hạn; cần lên kế hoạch trước ngưỡng cảnh báo |
| `NotBefore` ở tương lai theo đồng hồ máy | Có thể gặp lỗi “not yet valid”; kiểm tra NTP/đồng hồ |
| SAN không chứa DNS/IP client đang gọi | TLS hostname/IP verification có thể thất bại dù chứng chỉ chưa hết hạn |
| Issuer khác CA mà client tin cậy | Lỗi trust chain hoặc phân phối trust bundle chưa đồng bộ |
| File trên disk mới nhưng endpoint vẫn phát chứng chỉ cũ | Tiến trình chưa nạp lại certificate, endpoint khác phía load balancer hoặc cập nhật chưa tới đúng node |
| X.509 hợp lệ nhưng API trả `Unauthorized` | Có thể là token, quyền hoặc danh tính client không hợp lệ; không kết luận do hết hạn TLS |

## 3. Kiểm tra hạn chứng chỉ khi control plane còn hoạt động

Trên một **node control plane do kubeadm quản lý** và khi được cấp quyền quản trị, `kubeadm certs check-expiration` là điểm bắt đầu thuận tiện. Đây là lệnh quan sát, không gia hạn:

```bash
# Chạy trên control-plane node theo đúng phiên bản kubeadm của cluster.
sudo kubeadm certs check-expiration

# Kiểm tra chứng chỉ X.509 lá (public certificate) cụ thể.
sudo openssl x509 -in /etc/kubernetes/pki/apiserver.crt \
  -noout -subject -issuer -dates -ext subjectAltName

# Một ví dụ khác: chứng chỉ peer của local etcd nếu cluster dùng local etcd.
sudo openssl x509 -in /etc/kubernetes/pki/etcd/peer.crt \
  -noout -subject -issuer -dates
```

`kubeadm certs check-expiration` liệt kê các chứng chỉ/kubeconfig nằm trong phạm vi kubeadm quản lý và trạng thái CA liên quan; nó **không** thay thế kiểm kê toàn bộ certificate do external CA, Ingress controller, cert-manager, webhook, kubelet hoặc service mesh quản lý. Các chứng chỉ có thể được kubeadm đánh dấu là externally managed, và quy trình gia hạn không thể tự áp dụng khi CA private key không thuộc phạm vi kubeadm.

Khi API còn hoạt động, xem thành phần kubeadm static Pod, trạng thái endpoint và các tín hiệu vận hành:

```bash
kubectl config current-context
kubectl -n kube-system get pods -o wide
kubectl get nodes -o wide
kubectl get --raw='/readyz?verbose'
kubectl get events -A --sort-by=.lastTimestamp
```

`/readyz` cho biết mức sẵn sàng của API server tại endpoint được gọi; nếu client đi qua load balancer, một backend còn khỏe có thể **che giấu** backend khác đang lỗi. Cần kiểm tra từng control plane node qua phương thức giám sát/runbook phù hợp, đặc biệt trong cluster HA.

### Kiểm tra chứng chỉ thật mà client nhìn thấy

Chứng chỉ trên disk chỉ là một phía; kiểm tra endpoint TLS thực tế giúp xác định chứng chỉ đã được tiến trình nạp hay chưa:

```bash
# Thay api.example.internal và cổng bằng endpoint API thật.
# Lệnh dưới chỉ trích thông tin leaf certificate, không kiểm chứng đầy đủ chuỗi tin cậy.
echo | openssl s_client \
  -connect api.example.internal:6443 \
  -servername api.example.internal \
  -showcerts 2>/dev/null | \
  openssl x509 -noout -subject -issuer -dates -ext subjectAltName
```

Kết quả này có thể đi qua proxy/load balancer hoặc gặp TLS termination ở tầng khác tùy kiến trúc. Để **xác nhận trust thực sự**, kiểm tra cả chain với CA mà client tin cậy và hostname/IP được dùng, chẳng hạn dùng cơ chế TLS verify của chính `kubectl` hoặc kiểm tra OpenSSL với CA bundle phù hợp. Đừng coi việc thấy một ngày hết hạn mới là đủ để kết luận mọi client đã kết nối được.

### Kiểm tra kubeconfig mà `kubectl` đang sử dụng

```bash
# Đọc endpoint và kiểu credential bằng lệnh chỉ trả metadata đã chọn.
kubectl config current-context
kubectl config view --minify \
  -o jsonpath='{.clusters[0].cluster.server}{"\n"}'

# Nếu kubeconfig có client-certificate-data, có thể xem HẠN chứng chỉ nhúng.
# --raw truy cập dữ liệu credential, nên chỉ in trường certificate-data.
kubectl config view --minify --raw \
  -o jsonpath='{.users[0].user.client-certificate-data}' | \
  base64 -d | openssl x509 -noout -subject -issuer -dates
```

Ví dụ cuối chỉ phù hợp **khi kubeconfig thực sự có chứng chỉ client nhúng**, trên máy có `base64` và `openssl`; token/`exec` plugin hoặc `client-certificate` trỏ đường dẫn cần quy trình kiểm tra khác. Không đưa nguyên đầu ra `kubectl config view --raw`, `admin.conf`, file `.key` hoặc kubeconfig lên ticket/log: chúng có thể chứa **private key, bearer token và credential cấp cao**. Bản copy kubeconfig cũ ở laptop/CI có thể vẫn chứa client certificate đã hết hạn ngay cả khi `/etc/kubernetes/admin.conf` trên node đã được gia hạn.

## 4. Lên lịch cảnh báo trước khi chứng chỉ hết hạn

Không nên đợi tới ngày `NotAfter` để phát hiện vấn đề. Với mỗi nhóm certificate, đặt ngưỡng cảnh báo theo thời gian chuẩn bị thay đổi thực tế (ví dụ 30 ngày cảnh báo, 14 ngày ưu tiên cao, 7 ngày xử lý khẩn; đây là **ví dụ vận hành**, không phải ngưỡng mặc định của Kubernetes). Theo dõi cả certificate thực tế ở endpoint và file đang được thành phần sử dụng.

Một quy trình kiểm kê định kỳ nên lưu:

1. Danh tính cluster và control plane node, nơi quản lý certificate và CA.
2. `NotAfter`, issuer, subject/SAN, owner, phương án gia hạn, thời gian bảo trì có thể chấp nhận.
3. Trạng thái time sync/NTP, dung lượng disk, sức khỏe etcd và khả năng truy cập node ngoài API.
4. Ngày kiểm tra, kết quả sau gia hạn, hạn chứng chỉ mới và người xác nhận.
5. Credential phân phối tới hệ thống phụ thuộc: `kubectl` người dùng, CI/CD, webhook, aggregator, monitoring hoặc thành phần ngoài cluster.

**Đồng hồ hệ thống là điều kiện tiên quyết.** Lỗi `x509: certificate has expired or is not yet valid` có thể xuất hiện do lệch đồng hồ dù certificate đúng. Kiểm tra thời gian UTC, NTP và thời gian của API server/etcd/node/host chạy client trước khi quyết định xoay certificate.

## 5. Gia hạn chứng chỉ kubeadm quản lý an toàn

`kubeadm certs renew` dùng để gia hạn một hoặc nhiều **chứng chỉ lá và kubeconfig trong phạm vi kubeadm**, dựa trên CA còn phù hợp. Nó **không phải** công cụ tự động luân chuyển toàn bộ các CA gốc và mọi credential khác trong cluster. Hãy xem tài liệu tương ứng phiên bản Kubernetes và kiến trúc cụ thể trước khi chạy.

### Preflight trước thay đổi

| Cần xác nhận | Tại sao quan trọng |
| --- | --- |
| Đây là cluster kubeadm tự quản lý hay managed/external CA | Quyền sở hữu certificate và khả năng dùng `kubeadm` hoàn toàn khác nhau |
| Control plane một node hay HA, local etcd hay external etcd | Chiến lược restart và tính sẵn sàng/quorum khác nhau |
| Etcd khỏe và có snapshot/backup khôi phục đã kiểm chứng | Lỗi etcd hoặc trust của peer có thể khiến cluster không còn control plane khả dụng |
| CA còn hiệu lực, CA private key có sẵn và được bảo vệ nếu công cụ yêu cầu | Không thể ký chứng chỉ mới từ một CA không có private key trong quy trình kubeadm thông thường |
| Có quyền truy cập ngoài Kubernetes API tới từng node | Khi API lỗi, `kubectl` có thể không dùng được để phục hồi |
| Có kế hoạch khởi động lại thành phần để nạp certificate mới | File được gia hạn không có nghĩa tiến trình đang chạy đã sử dụng file mới |
| Có danh sách kubeconfig/credential ngoài cluster dùng certificate cũ | Gia hạn trên node chưa cập nhật bản copy ở người dùng/automation |

Thu thập bằng chứng **trước** khi đổi certificate:

```bash
sudo kubeadm certs check-expiration

# Nếu dùng local etcd và được phép kiểm tra từ control-plane node:
sudo ETCDCTL_API=3 etcdctl \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=/etc/kubernetes/pki/etcd/ca.crt \
  --cert=/etc/kubernetes/pki/etcd/healthcheck-client.crt \
  --key=/etc/kubernetes/pki/etcd/healthcheck-client.key \
  endpoint health
```

Đường dẫn etcd trong lệnh chỉ đúng với một số bố trí **kubeadm local etcd**, và `etcdctl` có thể chưa được cài trên host. Với external etcd, lấy endpoint, certificate và quy trình snapshot từ runbook của hệ thống. Đừng chạy lệnh kiểm tra bằng credential lấy từ một môi trường khác hoặc bỏ xác minh TLS để “cho lệnh chạy được”. Sao lưu etcd và các file cấu hình/PKI cần thiết vào kho được mã hóa, kiểm soát truy cập; không xuất private key hoặc snapshot lên chat/log công khai.

### Gia hạn chứng chỉ lá

Ví dụ hình thức lệnh kubeadm để người vận hành đưa vào **runbook đã được duyệt**:

```bash
# Quan sát trước khi thay đổi.
sudo kubeadm certs check-expiration

# Lệnh có thay đổi trạng thái: chỉ thực hiện sau khi đã backup và duyệt kế hoạch.
# Gia hạn riêng một certificate lá khi đã xác định đúng thành phần.
sudo kubeadm certs renew apiserver

# Hoặc gia hạn mọi certificate/kubeconfig thuộc phạm vi lệnh kubeadm hiện tại.
# Không đồng nghĩa xoay CA và không phù hợp mọi kiến trúc cluster.
sudo kubeadm certs renew all
```

`kubeadm certs renew` thường dựa trên thông tin danh tính/cấu hình từ certificate đang tồn tại; **đừng mặc định nó sẽ thêm SAN mới** chỉ vì đã thay cấu hình endpoint. Nếu hostname/IP API thay đổi, cần kế hoạch cấp lại certificate đúng SAN theo quy trình hỗ trợ của phiên bản và phân phối lại trust/kubeconfig phù hợp. Không chạy cả `renew apiserver` và `renew all` một cách tùy tiện: đây là **hai lựa chọn** tùy phạm vi công việc.

### Đưa certificate mới vào tiến trình đang chạy

Control plane triển khai bằng kubeadm thường sử dụng **static Pod** được kubelet đọc từ `/etc/kubernetes/manifests`. Sau khi renew certificate trên disk, các thành phần như kube-apiserver, kube-controller-manager, kube-scheduler hoặc etcd có thể cần được **khởi động lại có kiểm soát** để nạp credential mới. Chỉ thay file certificate rồi kiểm tra ngày mới trên disk là chưa đủ.

Trong cluster HA, tiến hành theo **từng control plane node** với health gate giữa các node, tránh khiến nhiều API server hoặc thành viên etcd mất sẵn sàng cùng lúc. Với control plane một node, có thể phải chấp nhận khoảng gián đoạn API trong cửa sổ bảo trì; workload đã chạy có thể vẫn phục vụ, nhưng hoạt động quản lý cluster bị hạn chế.

Không tự di chuyển/xóa hàng loạt manifest static Pod để “restart cho nhanh”: kubelet sẽ xóa/tạo lại Pod tương ứng và có thể làm mất quorum etcd. Cách restart, thứ tự áp dụng, đồng bộ CA và cập nhật các bản copy credential phải lấy từ runbook tương ứng phiên bản/cách cài cluster. Cần xác minh lại từng endpoint và component sau mỗi bước trước khi sang node tiếp theo.

**Kubeconfig admin:** file `/etc/kubernetes/admin.conf` sau khi được gia hạn có thể khác bản `$HOME/.kube/config` đã sao chép từ trước. Nếu dùng kubeconfig client cert, cập nhật bản copy một cách bảo mật, không ghi đè tùy tiện cấu hình nhiều context của người vận hành. Kubeconfig quản trị có quyền rất cao; nên ưu tiên cơ chế cấp quyền danh tính ngắn hạn và RBAC tối thiểu cho hoạt động thường ngày.

## 6. Kubelet client certificate và CSR rotation

Kubelet phải xác thực với API server để cập nhật trạng thái node, nhận Pod và báo kết quả vận hành. Trong nhiều cluster, **kubelet client certificate** được cấp qua Kubernetes CertificateSigningRequest (CSR) và **tự xoay** khi gần hết hạn, nếu cơ chế bootstrap, signer và phê duyệt CSR được cấu hình phù hợp. Đây là luồng **khác** với `kubeadm certs renew all` của control plane.

```bash
# Đọc tình trạng node từ control plane khi API còn hoạt động.
kubectl get nodes -o wide
kubectl get csr

# Đọc CSR cụ thể để xem signerName, usages, subject và conditions.
kubectl get csr <csr-name> -o yaml

# Tại node dùng cấu hình kubelet tiêu chuẩn của kubeadm:
sudo grep -nE 'rotateCertificates|serverTLSBootstrap' \
  /var/lib/kubelet/config.yaml

# Khi có certificate hiện hành ở đường dẫn chuẩn kubeadm:
sudo openssl x509 \
  -in /var/lib/kubelet/pki/kubelet-client-current.pem \
  -noout -subject -issuer -dates
```

`<csr-name>` là placeholder, thay bằng tên được trả từ `kubectl get csr`. Đường dẫn và cách lưu certificate có thể khác theo bản phân phối; kubelet client certificate đôi khi là symlink tới file được thay theo phiên bản. `rotateCertificates: true` liên quan tự xoay **client certificate**; `serverTLSBootstrap` cho cơ chế cấp **kubelet serving certificate** và có thể cần bước approval riêng tùy cluster.

CSR `Pending` không có nghĩa nên tự động approve tất cả. Cần kiểm tra `signerName`, `spec.request` (danh tính subject), `usages`, node đang yêu cầu, loại signer, lịch sử bootstrap và chính sách phê duyệt. Phê duyệt CSR sai có thể cấp danh tính node/client không hợp lệ. Nếu xoay client cert thất bại, node có thể dần rơi vào `NotReady` hoặc kubelet không thể cập nhật API, dù kubeadm control plane cert vẫn còn hạn.

### Khi có sự cố xoay kubelet

| Triệu chứng | Giả thuyết cần xác minh | Hướng xử lý |
| --- | --- | --- |
| Node `NotReady`, kubelet log có lỗi x509 | Kubelet client cert hết hạn, CA/API trust thay đổi, lệch đồng hồ | Kiểm tra certificate hiện hành, time sync, signer và đường API |
| CSR nhiều và vẫn `Pending` | Approval workflow hoặc controller/signer bị gián đoạn | Xác minh signer, quyền duyệt, trạng thái kube-controller-manager; không duyệt bừa |
| CSR `Approved` nhưng node vẫn lỗi | Certificate chưa phát/không nạp, kubelet không đọc credential mới, route/API lỗi | Kiểm tra trạng thái CSR, file/symlink thực tế và kubelet logs |
| Kubelet serving certificate hết hạn | Đường xác thực API → kubelet hoặc công cụ truy cập kubelet có thể lỗi | Kiểm tra riêng serving cert và quy trình `serverTLSBootstrap`/approval |

Khôi phục node khi kubelet client certificate hết hạn có thể cần **bootstrap lại danh tính** theo quy trình chuẩn của bản phân phối. Tránh chép certificate/key từ một node khỏe sang node lỗi: danh tính node là riêng biệt, hành động đó có thể phá Node authorizer và tăng rủi ro bảo mật.

## 7. Xoay credential của người dùng, automation và workload

Không phải mọi lỗi xác thực Kubernetes đều do X.509. Khi thay đổi thông tin xác thực, cần hỏi **credential nào được phát hành, lưu ở đâu, ai sử dụng, khi nào hết hạn, ai có quyền thu hồi và phạm vi RBAC ra sao**.

### Kubeconfig client certificate và token của CI/CD

- Nếu kubeconfig chứa client certificate, kiểm tra hạn và issuer; cấp lại credential từ CA/IdP đúng quyền rồi phân phối an toàn tới client.
- Nếu kubeconfig dùng token hoặc `exec` auth plugin, cơ chế làm mới phụ thuộc nhà cung cấp danh tính; gia hạn `apiserver.crt` không gia hạn token đó.
- Cập nhật secret store/runner theo thứ tự tránh downtime; xác minh token mới hoạt động với **quyền tối thiểu** trước khi ngưng credential cũ.
- Khi credential bị lộ, chỉ “renew cert” **không thu hồi** bản cũ còn hiệu lực. Phải xác định biện pháp vô hiệu hóa ở CA/identity provider/trust/RBAC. Đặc biệt, certificate quản trị quyền cao có thể yêu cầu xử lý trust/CA nghiêm ngặt hơn việc gỡ một binding RBAC.

### ServiceAccount token trong Pod

Với workload hiện đại, nên dùng **projected ServiceAccount token** ngắn hạn do TokenRequest cấp và được kubelet làm mới khi cần. Token có `audience` và thời điểm hết hạn; đây là bearer credential, **không phải chứng chỉ TLS**. Việc thay ServiceAccount signing key cần kế hoạch trust overlap để các token chưa hết hạn không bị từ chối đột ngột.

```bash
# Kiểm tra ServiceAccount và RBAC theo namespace.
kubectl -n shop get serviceaccount
kubectl -n shop get rolebindings
kubectl get clusterrolebindings

# Yêu cầu token tạm thời để dùng theo đúng luồng kiểm thử được cấp quyền.
# Lệnh trả SECRET trực tiếp ra stdout; không chạy vào log hoặc chia sẻ output.
kubectl -n shop create token deploy-bot --duration=10m
```

Ví dụ cuối là **lệnh tạo credential**, không phải lệnh kiểm tra vô hại; chỉ dùng trong môi trường đã được phép và tránh để token xuất hiện trong lịch sử CI/log. Giá trị `--duration` là thời hạn được đề nghị; API server có thể áp đặt giới hạn. Token Secret tồn tại lâu theo cách cũ không có bảo đảm tự xoay giống projected token. Khi phát hiện token bị lộ, xác định nguồn phát hành, giới hạn audience/RBAC, thời hạn và cơ chế thu hồi thực tế thay vì chỉ restart Pod một cách mù quáng.

### TLS Secret cho ứng dụng và Ingress

TLS certificate trong `Secret` cho Ingress, admission webhook, service mesh hoặc kết nối nội bộ ứng dụng có vòng đời **riêng** với chứng chỉ control plane. `cert-manager` hoặc controller chuyên dụng có thể tự gia hạn các TLS Secret đã được cấu hình; việc một Secret đã được cập nhật có được nạp ngay hay cần reload còn tùy Ingress controller/ứng dụng. Gia hạn `kubeadm` không tự gia hạn TLS endpoint của Ingress và ngược lại.

## 8. Luân chuyển CA và khóa ký: thay đổi chuỗi tin cậy theo giai đoạn

**Đổi CA** khó hơn gia hạn chứng chỉ lá vì mọi client hoặc server còn tin CA cũ cần chuyển sang CA mới mà không mất kết nối. Kubernetes có thể dùng nhiều nhóm CA khác nhau: Kubernetes API CA, etcd CA và front-proxy CA trong bố trí kubeadm thường gặp; chúng phục vụ các kênh xác thực khác nhau.

Khi một CA sắp hết hạn, thông thường phải chuẩn bị phương án **trust overlap**: cho bên xác minh tin cả chứng chỉ/khóa phù hợp trong giai đoạn chuyển tiếp, cấp lại chứng chỉ lá, cập nhật bên sử dụng rồi mới rút trust cũ. Thứ tự và khả năng hỗ trợ **phụ thuộc từng thành phần và bản phân phối**, đặc biệt với etcd peer mTLS, API aggregation và kubelet. Không coi đây là một lệnh `kubeadm certs renew all`.

```mermaid
flowchart LR
    A[Kiểm kê chứng chỉ và nơi tin CA cũ] --> B[Sao lưu và kiểm tra khả năng phục hồi]
    B --> C[Chuẩn bị CA mới, phạm vi trust overlap]
    C --> D[Phân phối trust mới tới bên xác minh]
    D --> E[Cấp lại và luân chuyển chứng chỉ lá/khóa]
    E --> F[Đổi tiến trình và client dùng credential mới]
    F --> G[Thử TLS/mTLS trên mọi đường kết nối]
    G --> H[Sau thời gian chuyển tiếp, rút trust cũ]
```

Các bước này là **mô hình tư duy**, không phải script thực thi. Có thành phần không hỗ trợ đồng thời hai CA bằng cách chỉ ghép file; phải dùng hướng dẫn CA rotation của bản Kubernetes và cơ chế quản lý PKI đã chọn. Trong HA etcd, thay CA/trust của peer sai thứ tự có thể làm các thành viên từ chối nhau và mất quorum. Không chép private key CA qua chat, repository hoặc giữa các node trừ khi kiến trúc yêu cầu và có phương án truyền/bảo vệ khóa được phê duyệt.

### ServiceAccount signing key cũng có vòng đời riêng

API server có thể cần kiểm chứng token đã phát hành bằng khóa cũ trong khi controller bắt đầu **ký token mới bằng khóa mới**. Để tránh token còn hiệu lực bị vô hiệu hóa hàng loạt, lập kế hoạch phân phối verification key, đổi signing key, quan sát token mới, chờ thời gian sống token cũ và mới loại khóa cũ khỏi trust. Cách cấu hình cờ và thứ tự phụ thuộc cơ chế signing/validation của bản phân phối. **Xoay `sa.key`/`sa.pub` thủ công không có kế hoạch** có thể phá xác thực ServiceAccount trên diện rộng.

## 9. Tình huống lỗi thường gặp và thứ tự chẩn đoán

| Thông báo/triệu chứng | Đừng vội kết luận | Kiểm tra tiếp theo |
| --- | --- | --- |
| `x509: certificate has expired or is not yet valid` | Chỉ certificate đã hết hạn | Đối chiếu `NotBefore`/`NotAfter`, UTC và NTP ở cả client/server; chứng chỉ nào thực sự được dùng |
| `x509: certificate signed by unknown authority` | API server phải được renew | Kiểm tra CA/trust bundle, issuer, client kubeconfig, proxy/LB và quy trình CA rotation |
| `x509: certificate is valid for ..., not ...` | Hạn certificate hết | Kiểm tra SAN của serving certificate và DNS/IP endpoint mà client sử dụng |
| `Unauthorized`/HTTP 401 | TLS server certificate hết hạn | Kiểm tra bearer token, audience, kubeconfig client identity, OIDC/IdP và thời điểm token |
| `Forbidden`/HTTP 403 | Chứng chỉ hỏng | TLS/auth có thể đã thành công; kiểm tra RBAC, Node authorizer và admission theo hoạt động cụ thể |
| `kubectl` lỗi nhưng Pod đang phục vụ | Cluster hoàn toàn khỏe | API/control plane có thể suy giảm; kiểm tra từ đường quản trị node khi API không truy cập được |
| API server không kết nối được etcd | Chỉ etcd đã chết | Kiểm tra etcd health, log, CA/peer/client certificate, network, hostname/SAN và quorum |
| Một control plane node lỗi, các node khác vẫn sẵn sàng | Không cần xử lý | Load balancer có thể loại backend lỗi; kiểm tra từng node và sự đồng nhất của certificate/trust |
| `kubeadm certs check-expiration` báo còn hạn | Mọi credential đều an toàn | Công cụ không bao quát kubelet, external CA, workload TLS, token và credential ngoài node |

### Quy trình chẩn đoán

```mermaid
flowchart TD
    A[Control plane hoặc client báo lỗi xác thực] --> B{API server truy cập được?}
    B -->|Có| C[Kiểm tra context, client identity, readyz, lỗi chi tiết]
    B -->|Không| D[Truy cập node control plane qua kênh quản trị]
    C --> E{Lỗi TLS trust, thời gian hoặc SAN?}
    D --> F[Kiểm tra kubeadm cert expiry, đồng hồ, etcd, static Pods]
    E -->|Có| G[So sánh certificate endpoint, issuer, trust và SAN]
    E -->|Không| H[Kiểm tra token, RBAC, IdP và client kubeconfig]
    F --> I{Certificate thực sự quá hạn?}
    I -->|Có| J[Backup, kiểm tra CA và runbook renew/restart]
    I -->|Không| K[Điều tra health, network, storage và log]
    G --> L[Chỉ sửa thành phần và trust liên quan]
    H --> L
    J --> L
    K --> L
    L --> M[Xác minh từng control plane và từ client]
```

Một biểu hiện tương tự có thể do nguyên nhân không liên quan certificate: etcd hết disk, API server quá tải, firewall chặn cổng, cấu hình load balancer sai hoặc node chưa đồng bộ thời gian. Gắn thay đổi PKI với bằng chứng từ log và endpoint, tránh “renew all” trong mọi incident mà không xác định loại lỗi.

## 10. Tình huống thực hành

### Ca A — Kubeconfig của automation hết hạn dù API server vẫn khỏe

**Bối cảnh:** Trên node control plane, kiểm tra API server và `kubeadm certs check-expiration` cho thấy serving certificate còn hạn. Job CI/CD gọi `kubectl` báo `x509: certificate has expired or is not yet valid` liên quan **client certificate** trong kubeconfig của runner.

**Phân tích:** Runner dùng bản kubeconfig cũ chứa certificate client đã nhúng. Gia hạn certificate trên control plane **không tự cập nhật bản copy** ở secret store/runner. Cần xác định certificate mà runner đang gửi và kiểm tra thời hạn, issuer, context.

**Xử lý:** Cấp/đưa credential mới với danh tính và RBAC phù hợp tới secret store, thử từ runner với quyền tối thiểu, rồi thu hồi hoặc ngừng cấp phát credential cũ theo khả năng thực tế của cơ chế auth. Với kubeconfig admin dựa trên certificate đặc quyền, hạn chế dùng cho pipeline và xem xét thay bằng ServiceAccount/IdP giới hạn quyền.

### Ca B — API server không truy cập được sau ngày certificate hết hạn

**Bối cảnh:** `kubectl` từ nhiều máy đều thất bại, nhưng một số Pod đang chạy vẫn trả kết quả qua Service. Host control plane cho thấy `apiserver.crt` hết hạn; cũng có thể kube-apiserver không còn kết nối được etcd do certificate khác hết hạn.

**Phân tích:** Workload data plane không đòi hỏi mỗi request phải đi qua API server, trong khi controller/scheduler cần control plane khỏe để tạo, xóa hoặc tái lập Pod. Không thể coi ứng dụng vẫn trả HTTP là control plane bình thường.

**Xử lý:** Dùng kênh quản trị node khi API không hoạt động, kiểm tra UTC/NTP, `kubeadm certs check-expiration`, status/log thành phần và etcd. Sau khi backup/đánh giá CA, gia hạn **đúng các certificate bị ảnh hưởng** theo runbook kubeadm, restart có kiểm soát và xác minh endpoint TLS, API `/readyz`, etcd, scheduler/controller-manager, kubelet/nodes. Trong HA, xử lý từng node để bảo toàn quorum; nếu CA hết hạn hoặc external CA, áp dụng quy trình trust/CA tương ứng thay vì lặp renew leaf.

### Ca C — Kubelet không tự xoay client certificate

**Bối cảnh:** Một node dần chuyển sang `NotReady`; kubelet log có lỗi TLS, trong khi API server vẫn sẵn sàng. `kubectl get csr` cho thấy nhiều CSR `Pending` hoặc không có certificate mới được cấp.

**Phân tích:** Vấn đề nằm ở quy trình kubelet CSR, approval/signer, bootstrap identity hoặc khả năng tiếp cận API. Nó độc lập tương đối với certificate của scheduler/controller-manager. Việc gia hạn mọi cert ở control plane không sửa logic approval cho kubelet.

**Xử lý:** Đọc signer/usages/danh tính CSR, trạng thái certificate trên node, cấu hình `rotateCertificates` và log kubelet/controller-manager. Khôi phục pipeline ký/duyệt đúng chính sách; nếu certificate đã hết hạn đến mức node không xác thực được, thực hiện quy trình re-bootstrap an toàn theo bản phân phối. Không cấp quyền hoặc approve toàn bộ CSR chỉ để node quay lại nhanh.

### Ca D — Thay khóa CA nhưng thành viên etcd không còn bắt tay nhau

**Bối cảnh:** Sau một đợt luân chuyển CA không có kế hoạch trust overlap, API server trả lỗi backend hoặc `etcdctl endpoint health` thất bại; log etcd peer có lỗi `unknown authority`.

**Phân tích:** Một số peer/client đã chuyển sang CA mới nhưng bên kia còn chỉ tin CA cũ. Đối với etcd cluster nhiều thành viên, lỗi mTLS giữa peer có thể làm mất quorum, khiến Kubernetes API không thể ghi hoặc đọc trạng thái ổn định.

**Xử lý:** Dừng thay đổi tiếp trên các node chưa bị ảnh hưởng, dùng bản backup/trust đã kiểm chứng và quy trình khôi phục etcd/PKI phù hợp. Đưa kết nối peer trở lại tin cậy trong lúc giữ quorum, sau đó lập lại kế hoạch CA rotation nhiều giai đoạn. Không tự copy CA key tùy tiện hoặc xóa dữ liệu etcd nhằm “làm sạch” certificate.

## 11. Checklist nghiệm thu sau gia hạn hoặc luân chuyển

Kiểm chứng phải bao phủ **credential**, **tiến trình đang chạy** và **khả năng phục vụ thực tế**. Với cluster HA, lặp lại trên từng backend thay vì chỉ gọi qua load balancer:

1. Certificate/credential mục tiêu đã có issuer, hạn, subject/SAN và trust chain như thiết kế; thời gian hệ thống đồng bộ.
2. Endpoint đang sử dụng **certificate mới**, không còn chỉ file trên disk đổi; các client hợp lệ kết nối TLS/mTLS thành công.
3. API server `/readyz`, thành phần controller/scheduler và etcd ở trạng thái khỏe; quorum etcd nguyên vẹn và không có lỗi certificate mới trong log.
4. Mọi node/kubelet có thể cập nhật trạng thái; các CSR luân chuyển hợp lệ được ký theo đúng chính sách, không xuất hiện node `NotReady` bất thường.
5. `kubectl` từ kênh quản trị, tài khoản người dùng và automation cần thiết đăng nhập thành công với **đúng RBAC**; không còn dùng bản kubeconfig stale.
6. Workload cần ServiceAccount có token hợp lệ và API call thiết yếu thành công; Ingress/webhook/aggregated API và dịch vụ phụ thuộc không lỗi trust.
7. Deployment/Service tiếp tục được reconcile; thử thao tác an toàn trong môi trường được phép, kiểm tra logs/events/metrics và độ sẵn sàng của workload.
8. Backup, cấu hình, tài liệu vận hành, chủ sở hữu và ngày hết hạn mới được cập nhật; các bản credential cũ được xử lý theo chính sách thu hồi và lưu trữ bảo mật.

### Nguyên tắc thao tác an toàn

- **Phân biệt “cert sắp hết hạn” với “khóa bị lộ”.** Gia hạn leaf certificate có thể xử lý hạn, nhưng không tự thu hồi credential bị đánh cắp.
- **Không mở rộng phạm vi thay đổi vì một lỗi x509 chung chung.** Xác định client/server, issuer, SAN, trust và đồng hồ trước.
- **Không gia hạn CA chỉ vì leaf sắp hết hạn.** CA rotation có tác động lên nhiều client, etcd peer, kubelet và trust bundle.
- **Không xem static Pod restart như thao tác vô hại.** Với HA phải giữ quorum và xử lý tuần tự; với single control plane dự liệu khả năng mất API tạm thời.
- **Không công khai file `.key`, kubeconfig raw, token hoặc etcd snapshot.** Chúng là credential hoặc dữ liệu nhạy cảm, cần backup và truyền qua kênh được kiểm soát.
- **Không duyệt CSR vô điều kiện.** CSR là một yêu cầu cấp danh tính và quyền truy cập, có thể bị giả mạo.
- **Luôn có đường phục hồi khi `kubectl` không dùng được.** Kênh quản trị control-plane node và bản backup đã xác minh là thành phần của kế hoạch.

### Câu hỏi tự kiểm tra

1. Vì sao `kubeadm certs check-expiration` báo mọi certificate còn hạn mà CI/CD vẫn có thể lỗi chứng chỉ client đã hết hạn?
2. Gia hạn `apiserver.crt` khác gì với xoay Kubernetes CA? Vì sao đổi CA phải triển khai trust theo nhiều giai đoạn?
3. File certificate trên control plane đã có `NotAfter` mới, nhưng endpoint qua load balancer vẫn trả certificate cũ. Bạn kiểm tra gì tiếp theo?
4. Kubelet client certificate được xoay bởi thành phần nào, liên quan đến CSR, signer và approval ra sao?
5. Khác biệt giữa `x509: unknown authority`, lỗi SAN và HTTP 403 là gì?
6. Vì sao không thể dùng `kubeadm certs renew all` để xoay ServiceAccount signing key hoặc khắc phục mọi kubeconfig OIDC hết hạn?
7. Trong cluster HA có local etcd, tại sao cần kiểm tra quorum/health từng node khi renew hoặc restart thành phần control plane?
8. Với một kubeconfig quản trị bị lộ, tại sao phát hành chứng chỉ mới chưa đủ để vô hiệu hóa bản bị lộ?

### Tài liệu tham khảo chính thức

- [Kubernetes — Certificate Management with kubeadm](https://kubernetes.io/docs/tasks/administer-cluster/kubeadm/kubeadm-certs/): kiểm tra và gia hạn chứng chỉ, sự khác biệt với external CA.
- [Kubernetes — PKI Certificates and Requirements](https://kubernetes.io/docs/setup/best-practices/certificates/): các luồng chứng chỉ và yêu cầu PKI cơ bản của cluster.
- [Kubernetes — Manual Rotation of CA Certificates](https://kubernetes.io/docs/tasks/tls/manual-rotation-of-ca-certificates/): lập kế hoạch CA rotation và trust overlap.
- [Kubernetes — Kubelet Certificate Rotation](https://kubernetes.io/docs/tasks/tls/certificate-rotation/): CSR và tự gia hạn certificate cho kubelet.
- [Kubernetes — Certificate Signing Requests](https://kubernetes.io/docs/reference/access-authn-authz/certificate-signing-requests/): signer, usages và quy trình phê duyệt CSR.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): ServiceAccount, token và quyền truy cập API.
- [Kubernetes — Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/): client certificate, bearer token và các phương thức xác thực.
