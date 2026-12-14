# Chính sách mạng mặc định chặn và các ngoại lệ DNS

## 1. Vì sao Pod cần mặc định chặn mạng?

Một ứng dụng chạy trong Kubernetes có thể chỉ cần nhận request từ một API gateway và gọi một service nội bộ; tuy nhiên nếu không có biện pháp phân đoạn mạng, Pod đó thường có thể mở kết nối tới nhiều Pod, Service và địa chỉ ngoài cluster mà hạ tầng định tuyến cho phép. Khi container bị khai thác, đường mạng rộng làm tăng khả năng **di chuyển ngang**, truy cập database trái phép, dò tìm endpoint quản trị, gọi metadata service hoặc gửi dữ liệu ra ngoài.

**NetworkPolicy** của Kubernetes cho phép mô tả các luồng được phép tại lớp mạng (chủ yếu L3/L4), theo Pod/namespace và giao thức/cổng. Chiến lược **default-deny** bắt đầu bằng việc cô lập Pod, sau đó khai báo những đường cần thiết dưới dạng **allowlist**. DNS là một ngoại lệ quan trọng: nếu chặn mọi egress mà không cho DNS hợp lệ, ứng dụng thường không phân giải được tên Service dù cổng nghiệp vụ đã được phép. Nhưng nếu mở DNS quá rộng, ta lại trao đường phân giải tên và đôi khi cả kênh rò dữ liệu ngoài ý muốn.

Bài **“Chính sách mạng mặc định chặn và các ngoại lệ DNS”** thuộc chương **Bảo vệ Pod** trong module **DEVSECOPS_CONTAINER_SECURITY**. Kiểm soát mạng ở đây kết hợp với bảo vệ image/SBOM/registry, Linux privileges, Secrets, ServiceAccount/RBAC, Pod Security Standards, giám sát runtime và ứng phó sự cố. NetworkPolicy **không thay thế** xác thực ứng dụng, TLS/mTLS, quyền database, node firewall hay chính sách DNS resolver.

### Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích khác nhau giữa **default-deny ingress**, **default-deny egress** và **default-deny cả hai hướng**.
2. Viết NetworkPolicy chọn đúng Pod, namespace, protocol và port; hiểu các policy **cộng quyền** chứ không chạy theo thứ tự.
3. Phân biệt kết nối **Pod → Service DNS → CoreDNS** với cơ chế **NodeLocal DNSCache** và resolver ngoài cluster.
4. Thiết kế ngoại lệ **UDP 53 và TCP 53** tới DNS resolver thật, thay vì mở toàn bộ Internet hoặc mọi Pod ở kube-system.
5. Phân biệt DNS resolution thành công với việc workload được phép kết nối tới IP đích; hiểu giới hạn DNS-over-HTTPS (DoH), DNS-over-TLS (DoT).
6. Thực hành áp default-deny trên namespace thử nghiệm, cấu hình ngoại lệ DNS và luồng nghiệp vụ, làm **positive/negative tests** có thể lặp lại.
7. Phát hiện lỗi do CNI không thực thi NetworkPolicy, Service NAT, host-networking, DNS node-local, readiness hay selector sai.
8. Chuẩn bị checklist rollout, monitoring, rollback và runbook khi default-deny gây gián đoạn hoặc khi phát hiện egress bất thường.

**Ranh giới an toàn:** Bài thực hành chỉ dùng namespace lab và dữ liệu giả. Không áp default-deny vào kube-system hoặc namespace production, không thay CoreDNS/NodeLocal daemonset, node firewall hay CNI plugin khi chưa có phê duyệt và phương án khôi phục. Chỉ coi một rule có hiệu lực khi **đã kiểm thử trên CNI thực tế**.

## 2. Ba luồng cần mô hình hóa

### 2.1. Ingress, egress và DNS

~~~mermaid
flowchart LR
    GW["Ingress controller"] -->|"TCP 8080 được phép"| FE["Frontend Pod"]
    FE -->|"TCP 8080 được phép"| API["API Pod"]
    API -->|"TCP 5432 được phép"| DB["Database Pod"]
    FE -. "Bị chặn" .-> DB
    FE -->|"UDP/TCP 53"| DNS["CoreDNS / DNS resolver hợp lệ"]
    API -->|"UDP/TCP 53"| DNS
    FE -. "Egress ngoài allowlist" .-> EXT["Internet / host admin"]
    POLICY["NetworkPolicy + CNI dataplane"] --> FE
    POLICY --> API
~~~

- **Ingress:** Lưu lượng **đi vào** các Pod được policy chọn; ví dụ gateway gọi frontend hoặc frontend gọi API.
- **Egress:** Lưu lượng **đi ra** từ các Pod được policy chọn; ví dụ frontend gọi API, API gọi DNS resolver.
- **DNS:** Một kết nối egress riêng tới resolver; nó thường diễn ra **trước** kết nối nghiệp vụ tới IP mà tên được phân giải. Cho phép DNS không đồng nghĩa cho phép kết nối tới mọi địa chỉ được trả về.

### 2.2. Ma trận kết nối trước khi viết policy

| Nguồn | Đích | Protocol/port | Lý do | Chính sách |
| --- | --- | --- | --- | --- |
| Gateway được duyệt | frontend | TCP 8080 | Nhận traffic vào | Allow ingress frontend |
| frontend | api | TCP 8080 | API nghiệp vụ | Allow egress frontend **và** ingress API |
| api | database | TCP 5432 | Truy vấn dữ liệu | Allow egress API **và** ingress DB |
| frontend/api | DNS resolver của cluster | UDP **53**, TCP **53** | Service discovery | Allow theo DNS path thực tế |
| frontend | database | TCP 5432 | Không có nhu cầu | Deny |
| frontend | kubelet/host metadata | Tùy cổng/địa chỉ | Không có nhu cầu | Bảo vệ cả NetworkPolicy **và** host/cloud |
| frontend | Internet tùy ý | TCP 443 hoặc cổng khác | Không có nhu cầu đã duyệt | Deny; nếu cần thì proxy/allowlist |
| Operator được duyệt | Kubernetes API | HTTPS 443/6443 tùy endpoint | Điều hành theo RBAC | Phạm vi riêng, không mở cho mọi app |

Một **IP private**, **ClusterIP** hoặc hostname có đuôi **.svc** không tự là ACL. NetworkPolicy phải được chọn đúng, thực thi bởi CNI và kiểm chứng ở dataplane. Đồng thời, nếu frontend được phép gọi API, **API vẫn phải xác thực và ủy quyền** nội dung request.

### 2.3. Mô hình chống di chuyển ngang

Khi một Pod bị khai thác, attacker thường có những khả năng mà ứng dụng bình thường cũng có: đọc env/mount được phép, dùng process identity, gọi các network endpoint và DNS resolvers mà Pod được phép gọi. Default-deny thu hẹp phần **kết nối mạng**, nhưng không sửa lỗ hổng ứng dụng, không vô hiệu Kubernetes token đã bị cấp và không bảo vệ dữ liệu mà Pod vốn có quyền truy cập.

Áp dụng **defense-in-depth**:

- Image pin digest, scan CVE, SBOM và signature/provenance.
- Không chạy privileged/hostNetwork không cần; dùng runAsNonRoot, capability drop, seccomp.
- ServiceAccount/RBAC tối thiểu và không mount token khi không cần API.
- NetworkPolicy default-deny cả ingress và egress, allowlist sát ma trận nghiệp vụ.
- DNS resolver được quản lý, logging, egress proxy khi cần kiểm soát FQDN/HTTP.
- Host firewall, cloud metadata hardening, node endpoint policy.
- Monitoring flow logs, network-policy drift và diễn tập ứng phó.

## 3. Điều kiện để NetworkPolicy thật sự có hiệu lực

### 3.1. Kubernetes API nhận YAML không chứng minh policy được enforce

NetworkPolicy là đối tượng chuẩn **networking.k8s.io/v1**, nhưng việc kiểm tra lưu lượng do **network plugin/CNI** hoặc dataplane tích hợp đảm nhận. Có cluster chấp nhận tạo policy hợp lệ nhưng plugin mạng **không thực thi** quy tắc đó. Khi ấy **kubectl get networkpolicy** vẫn hiển thị resource dù traffic tiếp tục đi qua.

Trước khi triển khai:

1. Xác định CNI được cluster sử dụng và phiên bản triển khai.
2. Xác minh CNI hỗ trợ ingress/egress NetworkPolicy trong cấu hình thực tế.
3. Kiểm tra **hostNetwork, node-local DNS, Service NAT, ipBlock, IPv6/dual-stack** theo tài liệu và phép thử trên staging.
4. Có quyền xem flow logs hoặc cơ chế quan sát tương đương.
5. Dựng phép thử **bị chặn**; nếu traffic vẫn thành công sau default-deny, **không** ghi nhận policy là an toàn.

Một số CNI có cơ chế mở rộng như FQDN-aware egress, host endpoint policy hoặc GlobalNetworkPolicy. Những chức năng này **không phải khả năng phổ quát của Kubernetes NetworkPolicy chuẩn**; chỉ sử dụng khi nền tảng thật hỗ trợ.

### 3.2. Cơ chế isolate theo từng hướng

Một Pod được xem là isolated theo **ingress** khi có ít nhất một NetworkPolicy chọn Pod đó và có **Ingress** trong **policyTypes**. Tương tự với **egress** và **Egress**.

- Nếu không policy nào chọn Pod cho **egress**, theo mô hình NetworkPolicy chuẩn, outbound của Pod **không bị hạn bởi NetworkPolicy** ở hướng đó.
- Nếu Pod bị isolate egress, chỉ những egress được cho phép bởi **hợp** các rule egress của các policy chọn Pod đó mới được phép, trong phạm vi CNI thực thi.
- Nếu Pod bị isolate ingress, chỉ các ingress được cho phép bởi **hợp** các rule ingress của các policy chọn Pod đó mới được phép.
- Đối với kết nối Pod→Pod, khi cả hai hướng bị isolate, **egress của nguồn và ingress của đích đều phải cho phép** luồng đó.
- NetworkPolicy chuẩn không có rule **deny có thứ tự ưu tiên**. Một allow rule trong policy khác có thể làm rộng quyền so với policy bạn đang xem.

**Hệ quả:** Không đủ để đọc riêng một file default-deny. Phải xét **tất cả policy chọn Pod**, kể cả policy do Helm chart, controller hoặc nhóm khác tạo.

### 3.3. Scope và selector

- NetworkPolicy luôn nằm trong **một namespace**.
- **spec.podSelector** chọn các Pod **trong namespace của policy**.
- **podSelector: {}** chọn mọi Pod trong namespace hiện tại.
- **from/to.podSelector** riêng lẻ, không có namespaceSelector, tham chiếu Pod **cùng namespace** với policy.
- **namespaceSelector** chọn namespace theo label.
- Khi **namespaceSelector** và **podSelector** nằm **trong cùng một mục** của danh sách **from/to**, hai điều kiện là **AND**.
- Khi tách thành **hai mục** khác nhau trong danh sách **from/to**, các mục là **OR**, có thể mở quyền ngoài ý muốn.

Label không tự là danh tính mật mã. Nếu người dùng có thể tự tạo Pod/đổi label trong namespace được phép, họ có thể giả label **app=trusted**. Production cần RBAC/admission quản lý quyền tạo Pod và chỉnh label; với API nhạy cảm, dùng app authentication/mTLS identity bổ sung.

## 4. Ba mẫu default-deny chuẩn

### 4.1. Chặn mọi ingress vào Pod trong namespace

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: orders
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
~~~

Khi không có policy khác cho phép ingress tới các Pod trong namespace **orders**, mẫu này chặn những ingress thuộc phạm vi NetworkPolicy. **Nó không cô lập egress**; các Pod vẫn có thể gọi Internet hoặc service ngoài namespace nếu hướng egress chưa bị hạn bởi policy khác hoặc firewall.

### 4.2. Chặn mọi egress từ Pod trong namespace

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: orders
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
~~~

Đây là trường hợp thường gây lỗi DNS: Pod có thể không gửi UDP/TCP 53 tới resolver, nên **nslookup** và truy cập Service theo tên thất bại. Cũng có thể ảnh hưởng database, API server, external auth, telemetry, webhooks hoặc các dịch vụ cloud.

**Không kết luận DNS bị chặn chỉ từ việc nslookup timeout.** Có thể lỗi resolver, đường route, CoreDNS hoặc NetworkPolicy. Và ngược lại, **nslookup vẫn thành công** không tự chứng minh egress policy sai: DNS traffic tới host/node-local đôi khi có ngoại lệ CNI đặc thù.

### 4.3. Chặn đồng thời ingress và egress

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: orders
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

Đây là điểm xuất phát của **zero-trust-style segmentation** ở mức Pod traffic. Namespace **orders** chỉ là ví dụ; **không áp dụng vào production** nếu chưa có ma trận kết nối, allow rules, xác minh CNI và rollback.

**Phân biệt syntax:** Một policy chứa **policyTypes: [Ingress, Egress]** và **ingress: []**, **egress: []** có ý định rõ ràng là deny hai hướng. Trong NetworkPolicy, thiếu **policyTypes** có thể dẫn tới giá trị mặc định dựa trên sự hiện diện của ingress/egress; nên khai báo tường minh để tránh hiểu nhầm khi sửa YAML.

### 4.4. Không có chính sách “deny cho một IP cụ thể” bằng NetworkPolicy chuẩn

Trong Kubernetes NetworkPolicy API chuẩn, các rule dưới **ingress** và **egress** là **allow rules**. Không có thuộc tính chuẩn:

~~~yaml
# Ví dụ SAI; chỉ giải thích ý tưởng, KHÔNG áp dụng:
spec:
  deny:
    - to: "169.254.169.254/32"
~~~

Muốn cấm metadata endpoint, thiết kế **default-deny egress + chỉ mở đích cần thiết**, rồi dùng node/host/cloud metadata controls cho các đường traffic mà CNI không bao phủ. Nếu cần deny có ưu tiên hoặc FQDN policy, phải dùng khả năng riêng của CNI/firewall được quản trị.

## 5. DNS trong Kubernetes thực sự đi qua đâu?

### 5.1. Đường đi phổ biến với CoreDNS

Một Pod thường có **dnsPolicy: ClusterFirst** và file **/etc/resolv.conf** được kubelet cung cấp dựa trên cluster DNS setting. Ví dụ:

~~~text
nameserver 10.96.0.10
search orders.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
~~~

**10.96.0.10** là IP minh họa, **không phải IP DNS cố định** của mọi cluster. Domain **cluster.local** cũng có thể được thay bằng cluster domain khác. Kiểm tra trên Pod thực tế thay vì chép IP.

Đường đi phổ biến:

~~~mermaid
sequenceDiagram
    participant W as Pod ứng dụng
    participant S as DNS Service / ClusterIP
    participant C as CoreDNS Pods
    participant UP as Upstream DNS
    W->>S: UDP/TCP 53: query service namespace
    S->>C: Chuyển đến endpoint CoreDNS theo kube-proxy/CNI
    C-->>W: A/AAAA/SRV trong cluster
    W->>S: Query domain ngoài (nếu cần)
    S->>C: Chuyển tới CoreDNS
    C->>UP: Forward theo CoreDNS config
    UP-->>C: DNS answer
    C-->>W: DNS answer
~~~

**NetworkPolicy được áp trước hay sau Service DNAT/SNAT** phụ thuộc cách CNI/kube-proxy triển khai đường gói tin. Rule chọn **Pod CoreDNS theo label** thường dễ quản lý hơn IP Pod, nhưng không tự bảo đảm khớp mọi đường Service VIP trong mọi dataplane. **Kiểm tra bằng packet/flow logs và thử DNS thực tế**.

### 5.2. Phân biệt resolver và địa chỉ được phân giải

DNS query tới resolver/53 tạo ra câu trả lời, ví dụ **api.orders.svc... → Pod/Service IP**. Sau đó ứng dụng mở TCP 8080 tới IP đích. Đây là **hai kết nối khác nhau**:

1. **DNS egress:** Pod → DNS resolver, UDP/TCP 53.
2. **Application egress:** Pod → API/database/HTTP endpoint, TCP/UDP theo nhu cầu thật.

Do đó một Pod có thể **nslookup PASS nhưng curl/wget FAIL** vì thiếu egress cho API, thiếu ingress ở đích, lỗi TLS/app hoặc Service không có endpoint. Ngược lại, một ứng dụng có thể kết nối trực tiếp bằng IP khi DNS bị chặn. **Chặn DNS không phải biện pháp chặn truy cập IP.**

### 5.3. Vì sao phải mở cả UDP và TCP 53?

UDP là transport DNS phổ biến cho các truy vấn thông thường. Tuy nhiên TCP 53 được dùng trong nhiều tình huống, chẳng hạn response bị truncation, DNSSEC hoặc cơ chế client/resolver cụ thể. Chỉ mở UDP có thể làm ứng dụng “thỉnh thoảng phân giải được, thỉnh thoảng timeout”, nhất là response nhiều record.

Trong allowlist DNS dành cho workload thông thường, nếu resolver dùng DNS chuẩn, nên xem xét **cả UDP 53 và TCP 53** tới **đúng resolver**. Không mở **mọi IP:53**, không cho phép cổng 53 ra toàn Internet chỉ vì chưa biết DNS server hiện tại.

### 5.4. Những cách DNS có thể khác mô hình thông thường

- **NodeLocal DNSCache:** Pod gửi DNS tới một địa chỉ node-local (thường link-local, nhưng không cố định); agent cache nằm trên node, còn CoreDNS là upstream. Rule chỉ chọn CoreDNS Pod có thể **không khớp đường Pod→NodeLocal**.
- **hostNetwork Pods:** Có chính sách DNS và đường mạng khác; khi hostNetwork dùng ClusterFirst cần đánh giá **ClusterFirstWithHostNet** nếu ứng dụng cần DNS cluster. NetworkPolicy Pod chuẩn thường không bảo vệ hostNetwork theo cùng cách.
- **dnsPolicy: Default:** Pod thừa hưởng DNS configuration từ node; nameserver có thể là resolver bên ngoài cluster.
- **dnsPolicy: None** cùng **dnsConfig:** Pod có resolver tùy chỉnh; cần allowlist riêng và kiểm soát xem resolver có được phê duyệt không.
- **Service mesh/transparent proxy:** DNS hoặc outbound traffic có thể đi qua sidecar/agent với đường xử lý bổ sung; xác định process/namespace xử lý gói tin.
- **Dual-stack IPv4/IPv6:** Resolver, Pod CIDR, DNS Service và policy cần được kiểm chứng cho cả hai họ địa chỉ nếu cluster thực sự dùng chúng.

## 6. Ngoại lệ DNS tối thiểu khi CoreDNS chạy như Pod

### 6.1. Kiểm kê trước khi viết selector

Các lệnh read-only trên cluster test hoặc namespace được phép audit:

~~~bash
# Kiểm tra resolver thực từ một Pod đã hoạt động:
kubectl -n YOUR_NAMESPACE exec YOUR_POD -- cat /etc/resolv.conf

# Xác định Service DNS và endpoints.
kubectl -n kube-system get svc kube-dns -o wide
kubectl -n kube-system get endpointslice \
  -l kubernetes.io/service-name=kube-dns

# Xem label thực tế trên Pod cung cấp CoreDNS.
kubectl -n kube-system get pods --show-labels

# Xem namespace label phục vụ namespaceSelector.
kubectl get namespace kube-system --show-labels
~~~

**YOUR_NAMESPACE** và **YOUR_POD** là placeholder cần thay bằng Pod test thật. Tên Service **kube-dns** và Pod label **k8s-app=kube-dns** phổ biến nhưng không phải chuẩn bắt buộc của mọi cluster. Khi tên hoặc label khác, **không chép nguyên rule bên dưới**. Nếu không có quyền xem kube-system, xin thông tin đã được phê duyệt từ platform team; không nâng quyền chỉ để chạy lab.

### 6.2. Mẫu allow DNS tới Pod CoreDNS cụ thể

Giả sử:

- Namespace **kube-system** có label hệ thống **kubernetes.io/metadata.name: kube-system**.
- Các Pod resolver hợp lệ có label **k8s-app: kube-dns**.
- CNI thực thi NetworkPolicy với path tới CoreDNS sau xử lý Service.
- Workload cần DNS nằm ở namespace **orders**, có label **app=frontend**.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-egress-to-coredns
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
~~~

**Điểm cần chú ý:**

1. **namespaceSelector + podSelector nằm cùng một mục - to**, nên logic là **AND**: chỉ Pod CoreDNS có label yêu cầu trong namespace được chọn.
2. **ports** giới hạn DNS ở UDP/TCP 53, **không** cho mọi cổng của kube-system.
3. **podSelector** ở spec chỉ chọn frontend; API/worker khác muốn DNS cần allow riêng hoặc một policy nhóm phù hợp.
4. Policy chỉ **cho phép** DNS egress; nó không tự isolate egress nếu chưa có policy chọn Pod với Egress? Chính policy này **cũng** chọn Pod cho Egress và khiến Pod bị isolate theo egress, sau đó chỉ cho những rule được phép.
5. Nguồn/đích còn phụ thuộc dataplane: nếu đường thực tế đi qua NodeLocal DNSCache, rule này có thể không đủ.
6. **Không** cho phép frontend gọi database/Internet chỉ vì DNS query thành công. Các luồng nghiệp vụ phải có egress riêng.

### 6.3. Lỗi AND thành OR thường làm rộng quyền

Đúng: một phần tử gồm **cả hai** selector.

~~~yaml
to:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: kube-system
    podSelector:
      matchLabels:
        k8s-app: kube-dns
~~~

Sai về ý định cho DNS: hai phần tử độc lập.

~~~yaml
# Ví dụ NGUY HIỂM nếu ý định chỉ mở CoreDNS trong kube-system.
to:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: kube-system
  - podSelector:
      matchLabels:
        k8s-app: kube-dns
~~~

Mẫu thứ hai có thể cho phép kết nối cổng 53 tới **mọi Pod của kube-system** hoặc tới những Pod cùng namespace có label **k8s-app=kube-dns**. Nếu Pod không đáng tin có thể thay label hoặc kube-system chứa endpoint DNS ngoài dự kiến, blast radius tăng.

**Thêm một lỗi YAML:** Một mục **to** bỏ trống hoặc một egress rule thiếu **to** có thể đồng nghĩa mở đích rộng theo semantics của NetworkPolicy. Khi review, luôn đọc YAML hiệu lực thay vì chỉ xem tên policy.

### 6.4. Cần phân biệt Service VIP và CoreDNS endpoint

DNS Service thường có **ClusterIP** ảo, không phải địa chỉ IP cố định của Pod CoreDNS. Nếu chỉ cho egress tới IP Service bằng **ipBlock**, behavior có thể khác nhau giữa CNI và cách áp NAT. Với CNI phù hợp, Pod selector thường thích hợp hơn và tự theo dõi scaling/rollout CoreDNS.

Tuy nhiên có những nền tảng mà rule to Pod selector không khớp đường DNS Service theo cách mong muốn. **Không khắc phục bằng rule 0.0.0.0/0:53 trước khi xác minh**; xem CNI flow logs, endpoint IP, NAT path và hướng dẫn của nền tảng. Có thể cần một ngoại lệ cụ thể cho Service CIDR, DNS ClusterIP hoặc dataplane chuyên biệt — chỉ áp dụng khi đã đo được đường đi và hiểu ảnh hưởng.

## 7. NodeLocal DNSCache: ngoại lệ DNS không thể sao chép máy móc

### 7.1. NodeLocal DNSCache thay đổi đường đích

Khi có **NodeLocal DNSCache**, Pod có thể gửi query tới địa chỉ resolver ở node (ví dụ địa chỉ link-local **169.254.20.10** trong một số cấu hình). NodeLocal DNSCache thường gửi truy vấn tiếp tới CoreDNS và cache kết quả.

~~~mermaid
flowchart LR
    APP["Ứng dụng trong Pod"] -->|"UDP/TCP 53"| NL["NodeLocal DNSCache trên node"]
    NL -->|"DNS upstream theo cấu hình"| CD["CoreDNS"]
    CD -->|"Truy vấn external khi cần"| EXT["Upstream resolver"]
    CD --> NL
    NL --> APP
~~~

**169.254.20.10 chỉ là ví dụ**, không tự xem đó là IP có ở cluster của bạn. Có triển khai NodeLocal nghe ở cả ClusterIP DNS và node-local IP, có triển khai khác. Kiểm tra file resolv.conf, ConfigMap/DaemonSet được quản trị cung cấp và tài liệu CNI trước khi chọn rule.

### 7.2. Vì sao policy chỉ tới CoreDNS có thể thất bại?

Vì gói tin từ Pod **không đi thẳng tới Pod CoreDNS** ở bước đầu; nó đến một địa chỉ node-local hoặc Service VIP được NodeLocal bắt. Điều này có thể làm rule chọn Pod CoreDNS không khớp, khiến DNS timeout. Ngược lại, một số CNI có ngoại lệ traffic tới node làm DNS node-local **vẫn chạy dù Pod default-deny**. Cả hai khả năng đòi kiểm thử thật.

Điểm quan trọng: **NetworkPolicy chuẩn không bảo đảm kiểm soát mọi lưu lượng Pod↔node/hostNetwork một cách nhất quán trên mọi CNI.** Host-networked resolver, kubelet, metadata endpoint và node-local services có thể thuộc phạm vi chính sách riêng của CNI/host firewall.

### 7.3. Mẫu ngoại lệ chỉ để tham khảo sau khi xác minh

Nếu DNS thực sự dùng một IP node-local đã được xác minh và CNI hỗ trợ egress IP policy cho đường đó, một rule **ipBlock** có thể có dạng:

~~~yaml
# KHÔNG áp dụng nếu địa chỉ/CNI path chưa được xác minh.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: dns-to-verified-nodelocal
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes: [Egress]
  egress:
    - to:
        - ipBlock:
            cidr: 169.254.20.10/32
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
~~~

**Giới hạn nghiêm trọng:** Đây **không phải giải pháp phổ quát**. Đường NodeLocal/host có thể bỏ qua hoặc được xử lý ngoài phạm vi policy chuẩn, IP node-local có thể khác, và backend CNI không nhất thiết thực thi quy tắc này như với Pod-to-Pod. Nếu tổ chức cần bảo đảm chặn DNS tới mọi node-local endpoint không hợp lệ, cần chính sách host endpoint/VPC/firewall hoặc dataplane mở rộng có bằng chứng.

### 7.4. Checklist xác nhận NodeLocal

- [ ] Nameserver hiện tại trong **/etc/resolv.conf** đã được ghi nhận.
- [ ] DNS Service IP và các endpoint resolver được kiểm tra.
- [ ] Có biết Pod được mount **dnsPolicy** nào và cluster domain thật.
- [ ] Có biết NodeLocal DNSCache được triển khai hay không, cách nó bind IP và cổng.
- [ ] Có flow logs cho Pod→resolver và resolver→CoreDNS.
- [ ] Đã thử cả UDP và TCP 53 khi backend hỗ trợ.
- [ ] Đã kiểm tra policy sau rollout/restart CoreDNS và khi Pod chuyển node.
- [ ] Không dùng kết quả một node làm bằng chứng cho tất cả node pool nếu topology khác nhau.

## 8. DNS egress không phải danh sách cho phép tên miền

### 8.1. NetworkPolicy chuẩn không lọc FQDN

Một Kubernetes NetworkPolicy chuẩn cho phép mô tả **IP block, Pod/namespace selector, cổng và giao thức**, nhưng **không** có điều kiện chuẩn kiểu “chỉ cho *.company.example”. Phân giải tên domain là một hoạt động riêng với luồng TCP/UDP tới IP trả về.

~~~yaml
# CÚ PHÁP KHÔNG PHẢI API NetworkPolicy chuẩn:
egress:
  - toFQDNs:
      - matchName: api.example.test
~~~

Một số CNI có extension tương tự **toFQDNs** hoặc cơ chế egress proxy/L7 filtering. Chỉ sử dụng khi CNI được vận hành hỗ trợ và đã tính đến caching, DNS TTL, resolver path, IP reuse và CDN/shared IP.

### 8.2. Vì sao mở DNS không có nghĩa đã cho HTTPS?

Sau khi DNS trả lời, ứng dụng muốn gọi **https://service.example.test** vẫn cần outbound TCP 443 tới địa chỉ IP đích và phải vượt qua mọi egress policy/firewall liên quan. Vì vậy:

- **DNS PASS + TCP FAIL** có thể là trạng thái đúng khi tên được phân giải nhưng endpoint chưa nằm trong allowlist.
- **DNS FAIL + TCP PASS qua IP** cho thấy chặn DNS không bảo vệ được kết nối bằng IP.
- **TCP PASS + HTTP 403** thường nghĩa mạng đã thông, authorization ở ứng dụng từ chối.
- **TLS certificate error** là lỗi identity/CA/SAN; không nên tắt xác minh TLS chỉ để test một rule NetworkPolicy.

### 8.3. DNS có thể bị lạm dụng làm kênh rò dữ liệu

Một workload bị chiếm quyền có thể tạo tên truy vấn dài chứa dữ liệu mã hóa trong nhãn DNS và gửi tới resolver được phép; resolver có thể forward truy vấn ra domain ngoài. Một allow rule DNS tới CoreDNS **chỉ cho phép một kênh cần thiết**, không tự kiểm soát nội dung truy vấn.

Các biện pháp bổ sung:

1. Dùng resolver quản lý được và DNS query logging với cơ chế che dữ liệu nhạy cảm.
2. Giám sát nhãn domain dài bất thường, entropy cao, nhiều NXDOMAIN hoặc nhiều query/giây.
3. Xem xét chính sách resolver allowlist/denylist domain và chặn recursion không cần thiết.
4. Giới hạn direct egress tới resolver ngoài (UDP/TCP 53) bằng network policy/firewall.
5. Giới hạn HTTP outbound qua proxy hoặc egress gateway để kiểm soát **DoH (HTTPS/443)**; kiểm soát **DoT (TCP/853)** nếu threat model có.
6. Áp dụng application-level URL validation để chống SSRF/redirect/DNS rebinding.
7. Không in toàn bộ DNS query chứa dữ liệu cá nhân/token ra dashboard công khai.

### 8.4. DNS wildcard và search domains

Với cấu hình **options ndots:5**, client có thể thử các search suffix trước khi dùng tên đầy đủ. Điều này làm số lượng DNS query tăng và có thể tiết lộ các tên nội bộ nếu cấu hình resolver forward/search không đúng. Khi troubleshooting, kiểm tra **ndots**, search domains, FQDN có dấu chấm cuối, cấu hình cache và CoreDNS rewrite/forwarding.

Chính sách network egress không thay thế việc cấu hình resolver an toàn; cũng không đảm bảo DNSSEC verification (nếu yêu cầu) hoặc bảo vệ riêng cho DNS query tới upstream.

## 9. Allowlist nghiệp vụ sau default-deny

### 9.1. Chỉ frontend được gọi API/8080 trong cùng namespace

**Ingress API** chọn đích bằng label **app=api**, chỉ cho nguồn **app=frontend** vào cổng 8080:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-from-frontend
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

**Egress frontend** chọn nguồn **app=frontend**, chỉ cho gọi API Pod/8080:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-egress-to-api
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes: [Egress]
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 8080
~~~

Hai policy này **không tự mở DNS**; nếu frontend cần resolve tên API thì phải có thêm DNS egress policy thích hợp. Khi API cũng gọi database, API cần policy egress riêng và database cần ingress. Cách chia policy theo trách nhiệm giúp review/rollback dễ hơn một file allow-all lớn.

### 9.2. Allow từ gateway khác namespace

Ví dụ chỉ cho Pod **app=ingress-gateway** thuộc namespace có label **purpose=edge** vào frontend/8080:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-from-approved-gateway
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              purpose: edge
          podSelector:
            matchLabels:
              app: ingress-gateway
      ports:
        - protocol: TCP
          port: 8080
~~~

**Label namespace phải được bảo vệ.** Nếu actor không tin cậy có quyền gắn **purpose=edge** cho namespace của mình, họ có thể làm rộng nguồn được phép. Tương tự, Pod có thể giả label **app=ingress-gateway** nếu không có admission/RBAC quản lý.

### 9.3. Không mở quá rộng “cho hệ thống chạy”

Những cách sửa lỗi cần tránh:

~~~yaml
# NGUY HIỂM: egress rule thiếu to -> tất cả đích trên cổng 53.
egress:
  - ports:
      - protocol: UDP
        port: 53
~~~

~~~yaml
# NGUY HIỂM hơn: mở rộng egress tới mọi IPv4 đích/cổng.
egress:
  - to:
      - ipBlock:
          cidr: 0.0.0.0/0
~~~

Đặc biệt tránh tạo policy **egress: - {}** khi mục tiêu là default-deny; mục rỗng cho phép traffic rộng theo semantics của allow rule. Nếu cần Internet egress cho một ứng dụng, hãy ghi rõ owner, destination, cổng, egress proxy/gateway và thời hạn ngoại lệ, tránh trộn vào policy DNS tối thiểu.

## 10. Lab A — Kubernetes: default-deny, DNS exception và kiểm chứng ingress

### 10.1. Mục tiêu và điều kiện

Lab này dùng một namespace riêng gồm:

- **mock-api**: một HTTP endpoint giả ở cổng TCP 8080.
- **approved-client**: client hợp lệ.
- **other-client**: client không được phép gọi API.
- **mock-api** Service loại ClusterIP.
- Default-deny cả ingress/egress; policy cho DNS đúng resolver; policy cho hai client **được phép egress tới API**; policy cho **chỉ approved-client** ingress vào API.

**Vì cả hai client cùng được egress tới API**, kết quả **other-client bị chặn** sau khi DNS đã PASS minh họa **ingress allowlist của API** chứ không chỉ là do egress nguồn thiếu quyền.

Điều kiện bắt buộc:

1. Kubernetes cluster test/staging với CNI **thực thi NetworkPolicy ingress và egress**.
2. Có quyền tạo/xóa **namespace riêng** và tạo Pod, ConfigMap, Service, NetworkPolicy trong namespace đó.
3. Có DNS cluster hoạt động trước lab, đã biết CoreDNS Pod selector hoặc NodeLocal DNSCache.
4. Image **busybox:1.36** được cho phép hoặc có sẵn (production dùng digest đã kiểm tra, không chép tag lab).
5. Không chạy trong **kube-system** hoặc namespace chung. Tên lab: **netpol-dns-lab-011**. Nếu đã tồn tại và thuộc người khác, chọn tên khác và sửa mọi manifest/lệnh nhất quán.
6. Nếu namespace bị giới hạn Pod Security, các container mẫu chạy non-root, không privilege escalation, drop capabilities và dùng seccomp RuntimeDefault; nếu CNI/cluster còn yêu cầu khác, sửa trên namespace lab mà không nới bảo mật toàn cluster.

**Ghi chú:** BusyBox image thường có applet **httpd**; nếu bản build cụ thể không có, Pod mock-api có thể lỗi. Kiểm tra log rồi thay bằng HTTP test image được tổ chức phê duyệt. Không dùng privileged hoặc hostNetwork để làm lab chạy.

### 10.2. Kiểm tra resolver và CNI trước khi tạo namespace

~~~bash
# Cần quyền đọc cấu hình CNI do platform team phê duyệt.
# Không áp dụng policy nếu CNI chỉ nhận API mà không enforce.
kubectl get namespace kube-system --show-labels

kubectl -n kube-system get svc kube-dns -o wide

kubectl -n kube-system get pods --show-labels

kubectl -n kube-system get endpointslice \
  -l kubernetes.io/service-name=kube-dns
~~~

**Không có một lệnh kubectl phổ quát nào chứng minh CNI enforce NetworkPolicy.** Cần dựa vào tài liệu nền tảng và negative test ở các bước sau.

Nếu NodeLocal DNSCache hoặc DNS do provider quản lý được dùng, **đừng áp rule CoreDNS demo một cách máy móc**: cần điều chỉnh ở bước 10.7. Có thể làm phần default-deny và thử nghiệm bằng IP trước khi hoàn thiện DNS exception, nhưng không đánh dấu toàn lab PASS khi DNS chưa được kiểm chứng.

### 10.3. Tạo namespace và workload test

~~~bash
kubectl create namespace netpol-dns-lab-011
~~~

Lưu thành **netpol-dns-workloads-011.yaml** ở thư mục lab riêng, **không tạo file trong repository học liệu**:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: mock-api-page
  namespace: netpol-dns-lab-011
data:
  index.html: "NETPOL_DNS_LAB_011_OK\n"
---
apiVersion: v1
kind: Pod
metadata:
  name: mock-api
  namespace: netpol-dns-lab-011
  labels:
    app: mock-api
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: http
      image: busybox:1.36
      command: ["httpd", "-f", "-p", "8080", "-h", "/www"]
      ports:
        - name: http
          containerPort: 8080
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: www
          mountPath: /www
          readOnly: true
  volumes:
    - name: www
      configMap:
        name: mock-api-page
---
apiVersion: v1
kind: Service
metadata:
  name: mock-api
  namespace: netpol-dns-lab-011
spec:
  type: ClusterIP
  selector:
    app: mock-api
  ports:
    - name: http
      port: 8080
      targetPort: 8080
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: approved-client
  namespace: netpol-dns-lab-011
  labels:
    role: client
    access: approved
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: other-client
  namespace: netpol-dns-lab-011
  labels:
    role: client
    access: unapproved
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

**ConfigMap chỉ chứa chữ thử nghiệm.** **mock-api** không lưu dữ liệu sản xuất, không sử dụng ServiceAccount token và không publish NodePort/LoadBalancer. BusyBox httpd phục vụ file tĩnh tại **/www**, một volume ConfigMap chỉ đọc; không cần viết vào root filesystem.

~~~bash
kubectl apply -f netpol-dns-workloads-011.yaml

kubectl -n netpol-dns-lab-011 wait \
  --for=condition=Ready pod/mock-api --timeout=120s

kubectl -n netpol-dns-lab-011 wait \
  --for=condition=Ready pod/approved-client --timeout=120s

kubectl -n netpol-dns-lab-011 wait \
  --for=condition=Ready pod/other-client --timeout=120s

kubectl -n netpol-dns-lab-011 get pod,svc,endpointslice -o wide
~~~

Nếu **mock-api** không Ready, kiểm tra:

~~~bash
kubectl -n netpol-dns-lab-011 logs pod/mock-api
kubectl -n netpol-dns-lab-011 describe pod/mock-api
~~~

Nếu BusyBox applet **httpd** không có trong image được kéo, dùng một HTTP server non-root thay thế đã duyệt; không mở đặc quyền để sửa. Cần sửa readiness/backend **trước** khi đánh giá policy.

### 10.4. Baseline: khi chưa có NetworkPolicy

~~~bash
kubectl -n netpol-dns-lab-011 exec approved-client -- \
  nslookup mock-api

kubectl -n netpol-dns-lab-011 exec approved-client -- \
  wget -q -T 3 -O - http://mock-api:8080/

kubectl -n netpol-dns-lab-011 exec other-client -- \
  wget -q -T 3 -O - http://mock-api:8080/
~~~

**Kỳ vọng:** DNS phân giải được tên Service, cả hai client đọc được **NETPOL_DNS_LAB_011_OK**. Nếu ngay từ baseline DNS/HTTP FAIL, kiểm tra CoreDNS, Pod readiness, Service/EndpointSlice, image/app và CNI. Không coi lỗi nền là bằng chứng default-deny.

### 10.5. Áp default-deny cả ingress/egress

Lưu thành **default-deny-011.yaml**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: netpol-dns-lab-011
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

~~~bash
kubectl apply -f default-deny-011.yaml

kubectl -n netpol-dns-lab-011 describe \
  networkpolicy default-deny-all
~~~

Thử một kết nối:

~~~bash
kubectl -n netpol-dns-lab-011 exec approved-client -- \
  wget -q -T 3 -O - http://mock-api:8080/
~~~

**Kỳ vọng:** Kết nối không thành công khi policy được CNI thực thi và không có allow policy khác. Nhưng kết quả này **chưa phân biệt** thất bại vì DNS, egress hay ingress. Nếu hostname vẫn resolve, đó có thể là cache hoặc NodeLocal DNS path được CNI xử lý khác; không khẳng định toàn bộ policy lỗi chỉ vì DNS còn hoạt động.

**Chỉ áp default-deny riêng lẻ trong lab để quan sát.** Production thường cần chuẩn bị trước allow rules và triển khai có kiểm soát để tránh cắt kết nối hệ thống đang chạy.

### 10.6. Mở DNS egress cho đúng resolver CoreDNS

Bước này **chỉ áp dụng nếu điều kiện CoreDNS selector được xác minh ở 10.2**: namespace label **kubernetes.io/metadata.name=kube-system**, DNS Pod label **k8s-app=kube-dns**, DNS path được CNI thực thi phù hợp.

Lưu thành **dns-egress-011.yaml**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: clients-egress-coredns
  namespace: netpol-dns-lab-011
spec:
  podSelector:
    matchLabels:
      role: client
  policyTypes: [Egress]
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
~~~

~~~bash
kubectl apply -f dns-egress-011.yaml

kubectl -n netpol-dns-lab-011 exec approved-client -- \
  nslookup mock-api

kubectl -n netpol-dns-lab-011 exec other-client -- \
  nslookup mock-api
~~~

**Kỳ vọng trong cluster có CoreDNS path phù hợp:** Hai client đều có thể resolve Service. **Không** mong kết nối HTTP thành công ngay lúc này: default-deny vẫn chặn ingress ở mock-api và chưa có egress nghiệp vụ tới Pod đó.

Nếu DNS FAIL, kiểm tra nameserver, CNI flow logs và Service NAT trước; không sửa bằng **allow all egress**.

### 10.7. Nếu cluster dùng NodeLocal hoặc DNS khác

Không chạy mẫu trên một cluster có đường DNS khác rồi báo PASS. Thay vào đó:

1. Đọc **/etc/resolv.conf** bên trong **approved-client**.
2. Xác nhận nameserver thuộc CoreDNS Service IP hay địa chỉ node-local.
3. Kiểm tra cấu hình NodeLocal DNSCache do platform quản trị và tài liệu CNI.
4. Viết ngoại lệ phù hợp **với địa chỉ và dataplane đã xác minh**, chỉ UDP/TCP 53 tới resolver thật.
5. Nếu Pod→node-local DNS không thuộc phạm vi NetworkPolicy chuẩn, kết hợp **host endpoint policy/node firewall** hoặc kiểm soát DNS của nền tảng.
6. Chạy lại **nslookup** từ cả client và đối chiếu flow logs.
7. Chỉ tiếp tục bài lab khi DNS resolution PASS hoặc có đường thay thế được kiểm soát và ghi rõ giới hạn.

Một policy **ipBlock /32** tới node-local IP chỉ mang tính điều kiện; không xem đó là một ngoại lệ universal cho mọi CNI. Nếu không có quyền xem resolver path hoặc cluster không có cách thực thi cần thiết, ghi **BLOCKED_BY_DNS_PATH_PREREQUISITE**, không tự mở UDP 53 ra mọi nơi.

### 10.8. Thêm egress nghiệp vụ cho cả hai client và ingress chỉ cho approved-client

Lưu thành **api-access-011.yaml**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: clients-egress-to-api
  namespace: netpol-dns-lab-011
spec:
  podSelector:
    matchLabels:
      role: client
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: mock-api
      ports:
        - protocol: TCP
          port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-approved-only
  namespace: netpol-dns-lab-011
spec:
  podSelector:
    matchLabels:
      app: mock-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: client
              access: approved
      ports:
        - protocol: TCP
          port: 8080
~~~

~~~bash
kubectl apply -f api-access-011.yaml

kubectl -n netpol-dns-lab-011 get networkpolicy -o yaml
~~~

**Ý nghĩa:** Cả approved-client và other-client đều có **role=client**, do đó egress của cả hai được phép tới mock-api/8080. Chỉ approved-client thỏa **đồng thời role=client và access=approved**, nên API ingress chỉ nhận client này. Nếu các policy khác cùng namespace mở rộng API ingress thì kết quả có thể khác; bài lab giả định namespace riêng không có rule ngoài manifest.

### 10.9. Positive và negative tests sau allow rules

**DNS positive**:

~~~bash
kubectl -n netpol-dns-lab-011 exec approved-client -- \
  nslookup mock-api

kubectl -n netpol-dns-lab-011 exec other-client -- \
  nslookup mock-api
~~~

**HTTP positive — approved-client**:

~~~bash
kubectl -n netpol-dns-lab-011 exec approved-client -- \
  sh -ec '
    result="$(wget -q -T 3 -O - http://mock-api:8080/)"
    test "$result" = "NETPOL_DNS_LAB_011_OK"
    echo "PASS: approved-client -> mock-api:8080"
  '
~~~

**HTTP negative — other-client**:

~~~bash
kubectl -n netpol-dns-lab-011 exec other-client -- \
  sh -ec '
    if wget -q -T 3 -O /dev/null http://mock-api:8080/; then
      echo "FAIL: unapproved client reached mock API"
      exit 1
    fi
    echo "PASS: unapproved client denied by API ingress policy"
  '
~~~

**Kỳ vọng:** DNS cả hai PASS; HTTP của approved-client PASS; HTTP của other-client FAIL. Thời gian chặn tùy dataplane (timeout/drop/reject), không yêu cầu một mã lỗi HTTP cụ thể. Một 403 trả từ HTTP ứng dụng là bằng chứng mạng có thể đã đi qua, **không tự là bằng chứng NetworkPolicy chặn**.

### 10.10. Tách lỗi DNS khỏi lỗi NetworkPolicy bằng địa chỉ IP

Nếu HTTP theo hostname FAIL, xác nhận trước:

~~~bash
kubectl -n netpol-dns-lab-011 get svc mock-api -o wide
kubectl -n netpol-dns-lab-011 get pod mock-api -o wide
kubectl -n netpol-dns-lab-011 get endpointslice \
  -l kubernetes.io/service-name=mock-api
~~~

Từ nguồn được phép, kiểm thử **địa chỉ Pod IP** của mock-api (thay **REPLACE_WITH_MOCK_API_POD_IP** bằng giá trị chính xác vừa đọc):

~~~bash
kubectl -n netpol-dns-lab-011 exec approved-client -- \
  wget -q -T 3 -O - \
  http://REPLACE_WITH_MOCK_API_POD_IP:8080/
~~~

Nếu Pod-IP PASS nhưng Service-name FAIL, ưu tiên điều tra DNS/service routing/NAT. Nếu cả Pod-IP và Service-name FAIL dù endpoint Ready, xem egress nguồn, ingress đích và CNI flow logs. **Không hardcode Pod IP vào policy production** vì Pod thường được thay thế, IP thay đổi.

### 10.11. Xác minh phần DNS exception không mở Internet tùy ý

Lệnh kiểm tra quan sát policy:

~~~bash
kubectl -n netpol-dns-lab-011 describe networkpolicy \
  clients-egress-coredns

kubectl -n netpol-dns-lab-011 describe networkpolicy \
  clients-egress-to-api

kubectl -n netpol-dns-lab-011 describe networkpolicy \
  api-ingress-approved-only
~~~

Với CNI cung cấp flow logs, kiểm tra denied egress từ approved-client tới địa chỉ ngoài **allowlist**. Không dùng một truy vấn Internet tới endpoint không thuộc quyền quản lý làm bằng chứng bắt buộc; nó có thể fail do mất mạng ngoài ngay cả khi policy không enforce. Nếu cần negative test mạng ngoài, dùng một endpoint thử nghiệm thuộc quyền quản lý, có baseline được phép và đối chiếu flow evidence.

**Tự đánh giá lab theo bằng chứng:**

| Phép thử | Kỳ vọng | Bằng chứng cần |
| --- | --- | --- |
| Trước policy: cả hai gọi mock-api | PASS | Response marker đúng |
| Sau default-deny trước allow | HTTP FAIL | Policy hiện diện và flow được CNI xử lý |
| Sau DNS allow: nslookup | PASS | DNS response + resolver path phù hợp |
| Sau API allow: approved-client HTTP | PASS | Response marker |
| Sau API allow: other-client HTTP | FAIL | DNS vẫn PASS; ingress policy/flow logs |
| DNS exception chỉ UDP/TCP 53 đúng resolver | PASS khi đọc YAML và path | Không có allow rộng ngoài ý định |
| Không có policy mở toàn bộ egress | PASS khi review full policy set | Đã xem toàn bộ policy trong namespace |

### 10.12. Cleanup chỉ tài nguyên lab

~~~bash
# Dừng và xác nhận namespace chỉ chứa tài nguyên do bạn tạo.
kubectl -n netpol-dns-lab-011 get all
kubectl -n netpol-dns-lab-011 get networkpolicy,configmap

# Chỉ chạy nếu namespace thuộc riêng lab này.
kubectl delete namespace netpol-dns-lab-011
~~~

Xóa namespace sẽ xóa mọi resource trong đó; đừng dùng với namespace chung hoặc có dữ liệu người khác. Không chạy script dọn theo label rộng trên cả cluster.

## 11. Lab B — Docker user-defined bridge và DNS nội bộ: bài đối chiếu

Kubernetes NetworkPolicy và Docker bridge networking **không đồng nhất**. Lab bổ sung giúp thấy rằng một Docker user-defined network có DNS nhúng riêng, nhưng đó **không** phải NetworkPolicy per-Pod và không thể tự áp selector như Kubernetes.

### 11.1. Điều kiện và tạo mạng

Trên Docker Engine test, với quyền tạo/xóa network/container của chính bạn:

~~~bash
docker network create --internal lab011-dns-internal

docker run -d \
  --name lab011-http \
  --network lab011-dns-internal \
  nginx:1.27-alpine

docker network inspect lab011-dns-internal
~~~

**--internal** hạn chế kết nối bên ngoài cho network này theo cơ chế Docker, nhưng **không** chặn các container **trong cùng network** gọi nhau. Nó không thay thế firewall/IAM/app auth và không bảo vệ mọi đường tới host trong mọi chế độ mạng.

### 11.2. Kiểm chứng DNS nhúng và kết nối nội bộ

~~~bash
docker run --rm \
  --network lab011-dns-internal \
  busybox:1.36 sh -ec '
    nslookup lab011-http
    wget -q -T 3 -O /dev/null http://lab011-http:80
    echo "PASS: DNS + HTTP bên trong Docker network"
  '
~~~

**Kỳ vọng:** Tên container được resolve trong user-defined bridge và client gọi HTTP được. Trên các mạng user-defined bridge phổ biến, Docker embedded DNS thường hiện dưới **127.0.0.11** trong container; không giả định IP ấy cố định trên mọi driver/runtime. Kiểm tra file **/etc/resolv.conf** từ container test khi cần.

~~~bash
docker run --rm \
  --network lab011-dns-internal \
  busybox:1.36 cat /etc/resolv.conf
~~~

**Bài học:** DNS resolution **cùng network** không nghĩa mọi kết nối ra Internet đã mở. Ngược lại, **--internal** không phải chính sách egress tới từng Pod/port, và container đồng mạng vẫn thường truy cập được nhau.

### 11.3. Cleanup có phạm vi

~~~bash
docker rm -f lab011-http
docker network rm lab011-dns-internal
~~~

Chỉ xóa container/network do lab tạo. Không dùng **docker system prune**, không xóa các mạng ứng dụng khác.

## 12. Rollout default-deny an toàn: thứ tự áp dụng trong production

### 12.1. Lab cố ý chặn trước để quan sát; production cần kế hoạch khác

Trong lab, ta áp default-deny trước rồi lần lượt mở DNS và API để nhìn từng lỗi. Với production, thao tác đó có thể gây downtime vì probe, API traffic, DNS, webhook, telemetry hoặc database bị chặn.

Một trình tự vận hành thận trọng hơn:

1. Lập **inventory** Pod labels, namespace, ingress gateway, dependencies và DNS path hiện tại.
2. Xác định CNI thực thi và flow telemetry có sẵn; thu baseline traffic trước khi hạn quyền.
3. Phân loại tất cả egress: DNS, API nội bộ, database, registry (khi liên quan runtime), monitoring, service mesh, Kubernetes API, external auth, time sync hoặc dịch vụ cloud.
4. Viết allowlist cho DNS và các đường nghiệp vụ trước khi áp default-deny, review selector và port.
5. Tạo namespace staging/canary có topology và DNS mode đại diện production; chạy negative/positive tests.
6. Rollout theo nhóm workload/namespace nhỏ; theo dõi readiness, error budget, latency, packet drops.
7. Nếu chặn nhầm, rollback đúng policy/selector liên quan và giữ nguyên trạng thái an toàn của namespace khác.
8. Ghi owner, ngày review, thời hạn cho exception và phương thức thu hồi.

**Nếu một allow policy Egress được thêm trước default-deny**, policy đó cũng có thể cô lập các Pod mà nó chọn theo hướng Egress ngay lập tức. Vì vậy không có một thứ tự tạo resource chung bảo đảm “không bao giờ gián đoạn”; cần thử nghiệm và thay đổi atomically/canary theo nền tảng.

### 12.2. Chiến lược theo namespace, workload hoặc label canary

Một NetworkPolicy mặc định chặn với **podSelector: {}** tác động tới mọi Pod trong namespace. Trước khi áp toàn namespace:

- Dùng một namespace test gần production để xác minh.
- Chọn một tập Pod canary qua label khi cần, rồi mở rộng từng bước.
- Cẩn thận: Pod có thể thay labels sau rollout; cần admission bảo vệ label có ý nghĩa chính sách.
- Kiểm tra Pod khác dùng chung namespace nhưng không thuộc team, nhất là job batch/sidecar/controller.
- Có runbook rollback và backup manifest trước khi thay đổi.
- Không áp một policy default-deny toàn **kube-system** hoặc control plane khi chưa có chuyên gia nền tảng và runbook riêng.

### 12.3. Phạm vi DNS exception phải có owner

Một exception tốt cần ghi:

~~~text
Workload: orders/frontend
Source selector: app=frontend, namespace=orders
Destination: CoreDNS Pods có label đã xác minh ở kube-system
Ports: UDP/53, TCP/53
Reason: Kubernetes Service discovery
DNS mode: ClusterFirst, không NodeLocal (đã kiểm tra)
CNI behavior: policy enforce sau Service translation theo test
Owner: team orders + platform DNS
Evidence: nslookup positive; egress to unrelated resolver negative
Review: sau thay CNI/CoreDNS/NodeLocal hoặc policy release
~~~

Đây là permission contract mang tính ví dụ, không chứa IP/tên thật của hệ thống. Nếu cluster dùng NodeLocal, phải sửa **DNS mode/path/destination** và phép thử, không giữ nguyên hợp đồng.

## 13. DNS, NetworkPolicy và các đường vượt ranh giới

### 13.1. HostNetwork và NodeLocal không được bảo vệ giống Pod traffic

Một Pod dùng **hostNetwork: true** sử dụng network namespace host, ảnh hưởng DNS, port bindings và khả năng áp dụng network policy. Một số CNI không enforce NetworkPolicy thông thường cho hostNetwork endpoints theo cách giống Pod networking.

Để bảo vệ kubelet/SSH/CRI socket, node-local DNS và metadata:

- Hạn chế tạo Pod hostNetwork/privileged/hostPath bằng Pod Security/Admission.
- Dùng host firewall, CNI host endpoint policies hoặc node security groups theo nền tảng.
- Không mount Docker/containerd socket cho ứng dụng bình thường.
- Bảo vệ kubelet HTTPS bằng TLS, authentication và authorization riêng.
- Dùng cloud workload identity, giới hạn metadata endpoint và node IAM.
- Kiểm thử trên node pool/staging đúng topology; không suy từ một YAML Pod NetworkPolicy.

### 13.2. DNS tunnel và DNS-over-HTTPS

Nếu một workload được egress TCP 443 rộng, nó có thể thử dùng DNS-over-HTTPS để phân giải tên ngoài đường UDP/TCP 53 đã được quản lý. Một số client sử dụng DoT/TCP 853 hoặc phương thức riêng khác. NetworkPolicy chuẩn không nhìn được HTTP path hay query nội dung để phân biệt HTTPS ứng dụng với DoH tới cùng IP/port.

Đối với môi trường yêu cầu kiểm soát tên miền/egress nghiêm ngặt:

- Hạn outbound HTTPS tới đích hoặc egress proxy được phê duyệt.
- Cho DNS tới resolver quản lý, ngăn direct DNS egress ngoài allowlist.
- Kiểm tra chính sách proxy/service mesh và tính tương thích TLS.
- Giám sát DNS logs, flow logs, HTTP CONNECT, endpoint identity và hoạt động của process.
- Không dựa vào việc chặn domain text để chống DNS rebinding/SSRF; cần kiểm tra IP thực sau resolve/redirect.

### 13.3. ServiceAccount và Kubernetes API

Một ứng dụng có quyền **get pods** qua ServiceAccount không tự bị NetworkPolicy ngăn gọi Kubernetes API nếu network được phép. Ngược lại, một NetworkPolicy chặn egress tới API server có thể làm controller không hoạt động ngay cả khi RBAC vẫn cấp đủ quyền. Cả hai là **lớp độc lập**.

Với controller/operator hợp lệ cần Kubernetes API, xác định endpoint thật (ClusterIP Service, external control-plane IP, node proxy, private endpoint), kiểm tra CNI NAT, và viết ngoại lệ **cụ thể** có owner. Không thêm **0.0.0.0/0:443** chỉ để hết lỗi Forbidden/timeout.

### 13.4. Ingress source IP sau proxy/NAT

Với một số Ingress controller, LoadBalancer, NodePort, proxy hoặc mesh, Pod đích có thể thấy IP nguồn khác so với client ban đầu. NetworkPolicy có thể đánh giá source theo điểm gói tin được quan sát sau/before NAT, tùy dataplane. **Không** xây policy theo CIDR bên ngoài rồi giả định nó luôn khớp Pod source; dùng Pod/namespace selectors khi có thể và kiểm thử lưu lượng qua entry point thực.

## 14. Troubleshooting: DNS, HTTP, CNI và thứ tự chẩn đoán

### 14.1. Bảng nguyên nhân và cách kiểm chứng

| Triệu chứng | Nguyên nhân có thể | Kiểm chứng đúng |
| --- | --- | --- |
| **nslookup timeout** ngay sau default-deny | Thiếu UDP/TCP 53, DNS Service route hoặc CoreDNS lỗi | Resolver IP, Pod/endpoint, flow logs, egress policy |
| **nslookup PASS nhưng wget FAIL** | Egress tới API chưa mở, ingress API chặn, Pod chưa Ready hoặc app lỗi | Test Pod IP, Service EndpointSlice, ingress+egress |
| **TCP 53 hoạt động nhưng UDP 53 timeout** | Chỉ mở TCP hoặc UDP xử lý khác | Kiểm tra cả UDP/TCP 53 và CNI flow |
| Một số tên dài/DNSSEC query FAIL | TCP fallback bị chặn hoặc resolver giới hạn | Kiểm tra TCP 53, response truncation, CoreDNS logs |
| DNS hoạt động dù default-deny | NodeLocal/host exception, policy chưa enforce hoặc cache | Phân biệt dataplane/flow, thử traffic không DNS |
| Policy tồn tại mà API trái phép vẫn truy cập được | CNI không enforce, policy khác cho phép hoặc selector sai | Tất cả policies, labels, CNI logs, negative test |
| Gateway không vào được frontend | Chưa allow ingress gateway hoặc source NAT khác | Tìm nguồn thực theo packet path, kiểm tra gateway namespace/labels |
| Pod mới không Ready | DNS, image pull, sidecar, dependency DB hoặc health probe | Pod Events, logs, image pull, readiness |
| API trả HTTP 403 | Authorization tại app, không phải chắc chắn network deny | App auth logs, network flow, TLS |
| Kubelet/metadata vẫn truy cập được | HostNetwork/host endpoint path ngoài NetworkPolicy chuẩn | Host firewall/CNI node policy, cloud metadata config |
| DNS tới upstream ngoài thất bại | CoreDNS forwarding/egress của chính DNS Pods | CoreDNS logs/ConfigMap theo quyền platform, network ACL |
| CNI mới làm DNS lỗi | Service NAT, NodeLocal mode, label/endpoint hoặc policy implementation thay đổi | So sánh baseline và flow trước/sau rollout |
| **NXDOMAIN** sau đổi namespace | Search suffix/Service name/cluster domain sai | resolv.conf, Service list, FQDN và DNS zone |
| Workload bị chặn gọi API server | Default deny egress thiếu Kubernetes API exception | Phân biệt 403 RBAC với timeout, kiểm tra endpoint |

### 14.2. Một quy trình phân tầng

1. **Xác nhận Pod đang chạy:** **kubectl get pod -o wide**, **describe**, logs và readiness.
2. **Xác nhận Service/endpoints:** **kubectl get service/endpointslice**, targetPort và selector.
3. **Xác nhận DNS path:** **/etc/resolv.conf**, DNS Service, CoreDNS/NodeLocal mode và **nslookup**.
4. **Xác nhận L4 bằng Pod IP:** So sánh kết nối trực tiếp tới Pod IP và qua Service name; nếu khác nhau, xem DNS/NAT.
5. **Xác nhận cả hai hướng policy:** Egress nguồn, ingress đích, toàn bộ policy cộng quyền, selector và port.
6. **Xác nhận enforcement:** CNI flow logs, rule hit hoặc packet drop trên node test được phép.
7. **Xác nhận app/TLS/auth:** Nếu có HTTP response, không vội nới network rule.
8. **Sửa phạm vi nhỏ nhất:** Thêm đích/port thật cần; không mở toàn bộ egress.
9. **Kiểm tra lại dương và âm:** Không chỉ làm cho happy path chạy mà còn phải chứng minh kết nối trái phép vẫn bị chặn.

### 14.3. Một số lệnh quan sát không sửa cluster

~~~bash
kubectl -n YOUR_NAMESPACE get networkpolicy -o yaml

kubectl -n YOUR_NAMESPACE get pod --show-labels

kubectl -n YOUR_NAMESPACE get svc,endpointslice -o wide

kubectl -n YOUR_NAMESPACE describe pod YOUR_POD

kubectl -n YOUR_NAMESPACE exec YOUR_POD -- cat /etc/resolv.conf

kubectl -n YOUR_NAMESPACE exec YOUR_POD -- \
  nslookup kubernetes.default.svc
~~~

Chỉ dùng **YOUR_NAMESPACE/YOUR_POD** với tài nguyên được quyền quan sát. Nếu image distroless không có shell/nslookup, dùng debug Pod được phê duyệt có cùng network policy context, hoặc CNI observability. Không thêm privileged/debug hostNetwork chỉ để làm lệnh chẩn đoán hoạt động.

## 15. Monitoring và audit chính sách mạng

### 15.1. Tín hiệu nên thu

| Nguồn | Dữ liệu hữu ích | Rủi ro nếu thiếu |
| --- | --- | --- |
| Kubernetes audit | Ai tạo/sửa/xóa NetworkPolicy, namespace/Pod labels | Không biết policy bị nới bởi ai |
| CNI flow logs | Nguồn/đích Pod, port, protocol, allow/deny | Không phân biệt network drop với app lỗi |
| CoreDNS logs/metrics | Query, response code, latency, upstream failures | Khó nhận diện lỗi/tunnel DNS |
| NodeLocal DNSCache metrics | Cache hit/miss, errors, upstream reachability | Lỗi node-local bị nhầm là policy DNS |
| Application logs | DNS lookup errors, connect timeout, TLS errors | Không biết phụ thuộc nào bị cắt |
| Service mesh/egress proxy | HTTP/TLS destination, identity và policy decision | Không thấy đường egress ngoài Kubernetes NetworkPolicy |
| Runtime security | Tiến trình mới gọi resolver lạ/metadata/port bất thường | Không phát hiện thay đổi hành vi workload |

**Lưu ý riêng tư:** DNS query có thể chứa hostname nội bộ hoặc dữ liệu nhạy cảm; flow logs có IP, account, namespace identity. Phân quyền quyền xem, retention, che dữ liệu và cảnh báo theo chính sách tổ chức.

### 15.2. Những alert ưu tiên

- Có policy mới mở **egress không chỉ định to**, hoặc dùng **0.0.0.0/0** ngoài danh sách ngoại lệ.
- Namespace default-deny bị xóa hoặc selector bị sửa khiến workload không còn isolated.
- Một namespace được gắn label giả mạo để khớp **namespaceSelector** được tin cậy.
- Pod ứng dụng gửi nhiều DNS query bất thường, NXDOMAIN tăng đột biến hoặc có dấu hiệu DNS tunneling.
- Workload tự gửi DNS tới resolver ngoài thay vì resolver đã duyệt.
- Sau rollout CNI/NodeLocal, DNS timeout tăng trên một node pool hoặc namespace.
- Ứng dụng gọi API server/kubelet/metadata endpoint trái nhu cầu nghiệp vụ.
- Một ingress allow rule vô tình cho nguồn từ mọi namespace/Pod.
- Sidecar/mesh/proxy làm thay đổi đường kết nối so với policy đã review.

Tránh false positive: batch jobs, service discovery, autoscaling và node migration có thể làm query/connection tăng hợp lệ. Đánh giá theo baseline workload và change record.

## 16. Runbook sự cố: default-deny làm gián đoạn dịch vụ

**Tình huống:** Một team áp **default-deny-all** vào namespace production; frontend không gọi được API, dashboard thấy nhiều DNS timeout và Pod readiness giảm.

### 16.1. Các bước xử lý

1. **Ghi nhận phạm vi:** Namespace, workload, Pod UID/IP, thời điểm deploy policy, CNI version/node, thay đổi gần nhất và người phê duyệt.
2. **Phân loại lỗi:** DNS timeout, TCP connect timeout, TLS error, HTTP 403 hay crashloop? Không gộp mọi triệu chứng thành “NetworkPolicy lỗi”.
3. **Đọc policy hiện có:** Default-deny + toàn bộ allow rules chọn Pod, selector đúng namespace, ports và protocol.
4. **Kiểm tra DNS:** Nameserver Pod thật, CoreDNS/NodeLocal path, UDP/TCP 53 và CNI flow; xác nhận không phải CoreDNS bị lỗi độc lập.
5. **Kiểm tra service traffic:** Ingress đích và egress nguồn, EndpointSlice, Pod readiness, source IP sau NAT/proxy.
6. **Khôi phục phạm vi nhỏ:** Nếu dependency cần thiết bị chặn, thêm allow rule đúng đích/cổng hoặc rollback policy theo change plan. Không vô hiệu bảo vệ cho toàn cluster.
7. **Giữ bằng chứng:** Audit policy changes, flow drops, metrics và manifest trước/sau sửa; không xóa ngay toàn bộ logs.
8. **Chạy lại tests:** DNS PASS, workload→service PASS, workload trái phép→service FAIL, không có egress rộng ngoài yêu cầu.
9. **Hậu kiểm:** Cập nhật permission matrix, template policy, canary/rollout plan, alert và owner ngoại lệ.

**Thao tác rollback** phải cân nhắc rằng xóa một default-deny có thể mở lại nhiều đường lateral movement. Nếu cần khôi phục khẩn cấp, áp policy giảm tác động có phạm vi và thời hạn, có owner và audit; không bỏ tất cả NetworkPolicy để che triệu chứng.

### 16.2. Nếu default-deny đã bị bypass

Nếu kiểm thử cho thấy một Pod vẫn gọi được đích trái phép dù policy được cho là cô lập:

1. Xác minh Pod thực sự được **spec.podSelector** chọn hay chưa.
2. Kiểm tra policy khác có allow rộng không (NetworkPolicy additive).
3. Xác minh đích là Pod bình thường hay hostNetwork/node-local/metadata.
4. Đánh giá đường Service NAT/mesh/proxy và CNI support.
5. Kiểm tra CNI agent health, flow logs, node pool và version drift.
6. Cô lập node/workload nghi ngờ theo IR runbook, đặc biệt khi có dấu hiệu container compromise.
7. Dùng node firewall/host endpoint policy khi vấn đề nằm ngoài phạm vi policy chuẩn.
8. Ghi bằng chứng và mở vấn đề với platform team, không tuyên bố PASS khi chưa có negative test lặp lại.

### 16.3. Nếu DNS bị lạm dụng để rò dữ liệu

- Ghi thời gian, workload identity, query pattern, domain, upstream resolver và policy hiện hành.
- Kiểm tra process/container tạo query, lỗ hổng SSRF, token/Secret có thể bị đọc.
- Giảm egress tới resolver ngoài, củng cố DNS resolver policy/logging và egress proxy.
- Rotate/revoke credential có khả năng đã bị lộ theo đánh giá IR.
- Kiểm tra CNI/DNS logs với dữ liệu riêng tư được bảo vệ; không đẩy nguyên chuỗi truy vấn chứa bí mật lên ticket chung.
- Kiểm tra malware/backdoor và rebuild/rollout image từ nguồn đã xác minh nếu cần.

## 17. Checklist triển khai default-deny và ngoại lệ DNS

### Khảo sát trước policy

- [ ] Có ma trận nguồn→đích→protocol/port, owner và lý do cho từng allow.
- [ ] CNI đang chạy thực thi ingress **và** egress NetworkPolicy, có negative test chứng minh.
- [ ] Đã kiểm kê tất cả NetworkPolicy đang chọn Pod, kể cả rule cộng quyền ngoài file mới.
- [ ] Đã ghi lại DNS mode **ClusterFirst/Default/None**, nameserver, domain và search suffix.
- [ ] Đã xác minh CoreDNS Pod label/namespace label hoặc đường NodeLocal thực tế.
- [ ] Đã xác định Pod/namespace labels có thể bị sửa bởi ai và có admission bảo vệ.
- [ ] Đã phân loại controller cần Kubernetes API, mesh proxy, monitoring và external dependency.

### Thiết kế rule

- [ ] Có default-deny ingress/egress phù hợp, không bỏ sót hướng bảo vệ.
- [ ] DNS egress chỉ tới resolver được phê duyệt với UDP/TCP 53 cần thiết.
- [ ] **namespaceSelector + podSelector** dùng đúng logic AND trong cùng mục.
- [ ] Không dùng egress rule **- {}**, thiếu **to** hoặc IP **0.0.0.0/0** ngoài ngoại lệ có owner.
- [ ] Allowlist workload→service quy định đúng source/destination Pod labels và port.
- [ ] Ingress ở đích và egress ở nguồn đều được xem xét khi cả hai hướng isolated.
- [ ] Không dùng Pod IP cố định thay selector nếu workload có thể reschedule.
- [ ] NetworkPolicy không bị nhầm là DNS-domain allowlist/HTTP authorization.
- [ ] Đã đánh giá NodeLocal, hostNetwork, metadata, kubelet và node firewall độc lập.

### Kiểm thử

- [ ] Baseline DNS/Service PASS **trước** khi áp hạn chế.
- [ ] Default-deny chặn luồng trái phép trên CNI test.
- [ ] DNS UDP/TCP 53 hoạt động theo đường resolver thật; có flow evidence khi cần.
- [ ] App hợp lệ còn gọi API/database đúng cổng sau allow.
- [ ] App không được phép vẫn bị chặn, dù DNS có thể resolve tên.
- [ ] Đã phân biệt DNS failure với L4 policy drop, app 401/403 và TLS error.
- [ ] Đã thử trường hợp Pod đổi node, Service scale và CoreDNS/NodeLocal rolling update nếu môi trường yêu cầu.
- [ ] Nếu cluster dual-stack, đã xác minh các đường IPv4/IPv6 liên quan.
- [ ] Không tự đánh dấu PASS khi thiếu quyền xem CNI, thiếu DNS path hoặc test âm không làm được.

### Vận hành và phục hồi

- [ ] Rollout theo canary/staging, có plan rollback và change approval.
- [ ] Ngoại lệ DNS/egress có owner, thời hạn, review và bằng chứng test.
- [ ] CNI flow logs, DNS metrics và NetworkPolicy audit được giám sát.
- [ ] Có alert khi default-deny bị xóa hoặc policy mở egress quá rộng.
- [ ] Có runbook DNS outage, policy misconfiguration và DNS exfiltration.
- [ ] Không nới Pod Security/RBAC/privileged để sửa lỗi mạng.
- [ ] Đã ghi rõ phần nào được bảo vệ bởi Kubernetes NetworkPolicy, phần nào cần node/cloud policy.

## 18. Bài tập tình huống nâng cao

**Bối cảnh:** Một ứng dụng thanh toán trong namespace **payments** gồm **frontend**, **payment-api** và **ledger-db**. Cả ba cần resolve tên Service. Hạ tầng có một Ingress controller trong namespace **edge**, CoreDNS được triển khai ở **kube-system** và một số node pool bật **NodeLocal DNSCache**. Đội vận hành muốn dùng default-deny hai hướng, nhưng frontend vẫn phải gọi payment-api, payment-api gọi ledger-db, và chỉ gateway từ edge mới được phép truy cập frontend.

**Nhiệm vụ:**

1. Lập ma trận mạng chi tiết: nguồn, đích, port, direction, owner và nguyên nhân.
2. Viết default-deny ingress/egress cho namespace payments và giải thích vì sao chỉ dùng ingress-deny chưa đủ.
3. Tìm đường DNS thật cho từng node pool; không giả định mọi Pod đều gọi CoreDNS Service IP.
4. Viết ngoại lệ UDP/TCP 53 theo CoreDNS Pod selectors cho nhóm Pod chạy path đó; thiết kế riêng cách bảo vệ NodeLocal DNSCache.
5. Viết API ingress/egress giữa frontend→payment-api, payment-api→ledger-db, và gateway→frontend đúng selector.
6. Chỉ ra lỗi khi namespaceSelector và podSelector bị tách thành hai mục **from** độc lập.
7. Đề xuất cách ngăn actor tự tạo Pod có label **app=ingress-gateway** hoặc sửa label namespace **purpose=edge**.
8. Thiết kế test để phân biệt lỗi DNS, Service NAT, CNI enforcement và HTTP application authorization.
9. Giải thích vì sao mở DNS không cho phép frontend gọi arbitrary HTTPS domain và vì sao DoH vẫn là mối lo riêng.
10. Đề xuất log/alert khi NodeLocal lỗi, CoreDNS latency tăng hoặc default-deny bị gỡ bỏ.
11. Đưa ra thứ tự rollout an toàn trên production và phương án rollback giới hạn.
12. Giải thích vì sao NetworkPolicy không đủ bảo vệ kubelet, node-local metadata và container runtime socket.

### Rubric nghiệm thu

| Tiêu chí | Bằng chứng |
| --- | --- |
| Đúng phạm vi | Tất cả policy nằm namespace thích hợp, selector đúng workload |
| Có default-deny | Cả ingress và egress được cô lập và kiểm chứng |
| DNS đúng path | Resolv.conf, CoreDNS/NodeLocal và UDP/TCP 53 đã được xác minh |
| Allow nghiệp vụ | Gateway→frontend, frontend→API, API→DB PASS |
| Chặn lateral movement | Frontend→DB và workload ngoài allowlist FAIL |
| Không mở quá rộng | Không có allow 0.0.0.0/0:53 hay to rỗng vô cớ |
| Hiểu limits | Node/hostNetwork/DoH/Service NAT được giải thích đúng |
| Có thực thi CNI | Negative test và flow evidence, không chỉ kubectl apply |
| Vận hành | Canary, owner exception, rollback và monitoring rõ |

### Câu hỏi tự kiểm tra

1. Default-deny ingress có tự chặn Pod gửi egress đi Internet không?
2. Default-deny egress có tự chặn Pod khác kết nối tới server Pod không?
3. Vì sao Pod→Pod đôi khi phải có cả ingress allow ở đích và egress allow ở nguồn?
4. Trong NetworkPolicy chuẩn, một policy allow hẹp có ghi đè một policy allow rộng khác không?
5. Sự khác nhau giữa **podSelector: {}** ở spec và **podSelector** ở một mục **to/from** là gì?
6. Vì sao phải mở cả UDP lẫn TCP 53 với DNS chuẩn?
7. Cho DNS tới CoreDNS có tự cho phép frontend gọi mọi HTTP service mà DNS phân giải không?
8. Vì sao DNS Service **ClusterIP** và IP Pod CoreDNS không nên bị coi là một địa chỉ?
9. Với NodeLocal DNSCache, điều gì khiến một rule tới CoreDNS Pod không khớp đường DNS của ứng dụng?
10. Khi tách **namespaceSelector** và **podSelector** thành hai mục riêng, quyền trở nên rộng hơn thế nào?
11. NetworkPolicy chuẩn có hỗ trợ lọc domain/FQDN theo tên trực tiếp không?
12. Vì sao chặn UDP/TCP 53 tới Internet chưa chắc chặn DoH qua HTTPS/443?
13. Vì sao **nslookup PASS nhưng wget FAIL** không tự chứng minh DNS policy sai?
14. Nếu kubelet/node traffic vẫn đi qua default-deny, phải điều tra lớp bảo vệ nào?
15. Vì sao không nên khắc phục lỗi DNS bằng **egress: - {}**?
16. Lệnh **kubectl get networkpolicy** có đủ chứng minh CNI đang enforce không?

## 19. Tài liệu đối chiếu và ghi nhớ

**Nguồn tham khảo chính thức để kiểm tra cú pháp và behavior theo phiên bản/nền tảng:**

- Kubernetes — Network Policies: https://kubernetes.io/docs/concepts/services-networking/network-policies/
- Kubernetes — DNS for Services and Pods: https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/
- Kubernetes — Customizing DNS Service: https://kubernetes.io/docs/tasks/administer-cluster/dns-custom-nameservers/
- Kubernetes — Using NodeLocal DNSCache: https://kubernetes.io/docs/tasks/administer-cluster/nodelocaldns/
- Kubernetes — Service virtual IPs and proxies: https://kubernetes.io/docs/reference/networking/virtual-ips/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — NetworkPolicy API: https://kubernetes.io/docs/reference/kubernetes-api/policy-resources/network-policy-v1/

**Ghi nhớ:**

- **Default-deny cần xét riêng ingress và egress**; NetworkPolicy chuẩn là các phép **allow cộng quyền**, không phải firewall rule có thứ tự deny/allow.
- **DNS là một egress exception có chủ đích**, thường cần UDP/TCP 53 tới **đúng resolver**, không phải mở cổng 53 ra toàn mạng.
- **CoreDNS Pod selectors và NodeLocal DNSCache có đường gói tin khác nhau**; xác minh DNS thực tế và CNI enforcement trước khi áp policy.
- **DNS resolution không tương đương quyền truy cập ứng dụng**. Sau DNS còn cần egress nghiệp vụ, ingress đích, TLS và authorization.
- **Không dùng NetworkPolicy chuẩn để hứa lọc FQDN/DoH hay mọi host/node traffic**; các yêu cầu đó cần resolver policy, egress proxy, CNI extension hoặc host/cloud firewall.
- **Bằng chứng bảo mật phải có cả positive và negative tests**; manifest tồn tại không chứng minh luồng không được phép đã bị chặn.
- **Rollout production cần ma trận dependency, canary, telemetry và rollback**, không thử default-deny toàn cluster chỉ để xem điều gì hỏng.
