# Xác định ranh giới mạng, bí mật và quyền truy cập cần chuyển giao

## Vì sao phải xác định ranh giới trước khi chuyển ứng dụng?

Chuyển một ứng dụng sang Kubernetes hoặc một nền tảng container khác không chỉ là đưa image lên môi trường mới. Ứng dụng còn cần giao tiếp với người dùng, dịch vụ nội bộ, database, message broker, hệ thống xác thực, kho lưu trữ và các API bên ngoài. Nó cũng cần danh tính để truy cập những tài nguyên đó, cùng các bí mật như mật khẩu, token, khóa ký và chứng chỉ.

Ở môi trường cũ, các quyền và luồng mạng có thể được cấp theo IP máy chủ, subnet, tài khoản dùng chung hoặc quy tắc firewall tích lũy qua nhiều năm. Khi workload chuyển sang Pod hoặc task có địa chỉ thay đổi, các giả định cũ có thể không còn đúng. Nếu chỉ sao chép firewall rule và credential sang môi trường mới, ứng dụng có thể chạy nhưng quyền truy cập quá rộng, thiếu khả năng truy vết hoặc vẫn phụ thuộc vào hệ thống cũ.

Cần xác định rõ ba ranh giới được chuyển giao:

- **Ranh giới mạng:** nguồn nào được kết nối đến đích nào, qua giao thức/cổng nào, theo hướng nào và qua lớp kiểm soát nào.
- **Ranh giới bí mật:** ứng dụng cần credential hoặc khóa nào, ai sở hữu, nơi lưu trữ có thẩm quyền, cách cấp phát, xoay vòng và thu hồi.
- **Ranh giới quyền truy cập:** người vận hành, pipeline, controller và workload được phép làm gì trên Kubernetes API, cloud API và các hệ thống phụ thuộc.

Ba ranh giới này liên kết với nhau. Một Pod có thể được phép kết nối đến database ở cấp NetworkPolicy nhưng vẫn bị database từ chối vì thiếu danh tính hoặc credential. Ngược lại, một credential hợp lệ không nên cho phép workload truy cập database nếu luồng mạng không nằm trong phạm vi được duyệt.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần lập bản đồ các luồng mạng, bí mật và danh tính của ứng dụng; thiết kế chính sách tương ứng ở nền tảng đích; kiểm chứng trước khi chuyển traffic; rồi thu hồi quyền và credential cũ sau khi cutover ổn định.

## Xác định phạm vi và chủ sở hữu của từng kết nối

Trước khi sửa manifest hoặc firewall, hãy lập inventory từ ứng dụng đang chạy. Nguồn dữ liệu có thể gồm cấu hình triển khai, log kết nối, service registry, firewall/security group, DNS records, secret manager, IAM policy và trao đổi với owner của từng dependency.

Không nên chỉ dựa vào danh sách cổng trong tài liệu cũ. Một số luồng có thể phát sinh động, chỉ xuất hiện trong batch window hoặc chỉ được gọi khi có sự cố. Hãy đối chiếu cấu hình với telemetry và kiểm thử thực tế.

Một inventory tối thiểu cần trả lời:

- workload nào khởi tạo kết nối;
- đích là service, database, API hay endpoint bên ngoài nào;
- hướng kết nối và giao thức/cổng;
- môi trường và namespace liên quan;
- nguồn IP hoặc danh tính mạng mà đích nhìn thấy;
- cơ chế xác thực và loại credential;
- owner chịu trách nhiệm cho cả nguồn và đích;
- mức độ quan trọng, thời gian kết nối và yêu cầu availability;
- điều gì thay đổi khi workload chuyển sang nền tảng mới.

Ví dụ bảng luồng:

| Nguồn | Đích | Hướng/giao thức | Mục đích | Danh tính/xác thực | Owner |
| --- | --- | --- | --- | --- | --- |
| order-api trong commerce-prod | postgres.data.svc | TCP 5432 | Đọc/ghi đơn hàng | DB role riêng, TLS | Commerce + Data |
| order-api | identity.internal.example | HTTPS 443 | Xác minh token | OAuth client/mTLS | Identity |
| order-worker | broker.internal.example | TLS 5671 | Nhận và xác nhận message | Workload identity hoặc client certificate | Commerce + Messaging |
| ingress gateway | order-api Service | HTTP 8080 trong cluster | Chuyển request nội bộ | mTLS hoặc trust boundary đã định nghĩa | Platform |
| log agent | telemetry backend | OTLP/gRPC 4317 | Gửi telemetry | Agent credential và TLS | Platform |
| CI/CD runner | Kubernetes API | HTTPS 443 | Triển khai workload | OIDC identity và RBAC | Platform + Delivery |

Tên miền và workload trong bảng là ví dụ. Cần thay bằng endpoint, owner và cơ chế xác thực thực tế của tổ chức.

### Phân biệt luồng ingress, egress và east-west

- **Ingress:** lưu lượng từ người dùng, load balancer, gateway hoặc hệ thống ngoài đi vào ứng dụng.
- **Egress:** lưu lượng ứng dụng khởi tạo đi đến database, API, object storage, message broker hoặc internet.
- **East-west:** lưu lượng giữa các service bên trong cluster hoặc giữa các mạng nội bộ.

Mỗi luồng cần được xác định ở cả hai phía. Một quy tắc ingress cho phép database nhận kết nối không đủ nếu Pod nguồn bị egress policy chặn. Tương tự, mở egress từ namespace ứng dụng không có nghĩa firewall, security group hoặc database ACL ở đích đã cho phép kết nối.

Cần xem cả đường đi qua load balancer, ingress controller, service mesh, NAT gateway, firewall, private endpoint và DNS. Một ứng dụng có thể gọi cùng một hostname trước và sau migration nhưng nguồn IP, route hoặc TLS identity đã thay đổi.

### Phân biệt địa chỉ mạng với danh tính ứng dụng

IP Pod thường thay đổi khi Pod được tạo lại hoặc di chuyển node. Không nên cấp quyền dài hạn cho từng Pod IP. Ưu tiên danh tính ổn định theo workload, namespace, service account, certificate hoặc identity provider.

Một số hệ thống đích chỉ hỗ trợ allowlist IP. Khi đó, cần xác định nguồn IP egress ổn định như NAT gateway hoặc egress gateway, đồng thời giới hạn phạm vi outbound. Không nên mở toàn bộ dải mạng cluster chỉ vì Pod IP động.

Nếu ứng dụng gọi dịch vụ trong cluster, nên dùng DNS Service ổn định thay cho Pod IP. Nếu gọi hệ thống ngoài cluster, xác định DNS, private connectivity, source NAT và certificate trust cần có ở môi trường đích.

## Thiết kế network flow ở nền tảng đích

### DNS và service discovery

Lập danh sách hostname mà ứng dụng cần phân giải, bao gồm:
- Kubernetes Service DNS nội bộ;
- database endpoint;
- API nội bộ;
- message broker;
- object storage;
- identity provider;
- telemetry backend;
- registry và endpoint phục vụ image pull.

Kiểm tra search domain, cluster DNS, private DNS zone, split-horizon DNS và TTL. Nếu cùng một hostname cần trỏ đến endpoint khác nhau theo môi trường, phải xác minh resolver và vùng DNS được cấu hình đúng.

Không dùng việc phân giải DNS thành công làm bằng chứng rằng service đã sẵn sàng. DNS chỉ xác nhận tên được ánh xạ; kết nối TCP, TLS, xác thực và truy vấn nghiệp vụ vẫn cần kiểm thử riêng.

### Ingress và egress

Ở phía ingress, xác định:
- load balancer public hay private;
- hostname, certificate và TLS termination ở đâu;
- gateway nào được phép gọi Service;
- health check của load balancer có khớp readiness của ứng dụng;
- giới hạn request size, timeout và connection draining;
- IP nguồn mà ứng dụng thực sự nhìn thấy sau proxy.

Ở phía egress, xác định:
- các hostname/IP và port đích;
- NAT gateway hoặc egress gateway;
- private endpoint hoặc kết nối VPN/direct connect;
- proxy bắt buộc nếu có;
- quy tắc firewall và security group;
- DNS và TLS trust;
- rate limit và giới hạn kết nối của dependency.

Nếu đích chỉ allowlist IP, hãy kiểm tra IP egress thực tế từ nền tảng đích. Không suy ra IP đó từ địa chỉ node hoặc Pod vì NAT và routing có thể làm thay đổi địa chỉ nguồn.

### NetworkPolicy trong Kubernetes

NetworkPolicy kiểm soát ingress/egress ở cấp Pod theo selector và rule. Tác dụng thực tế phụ thuộc CNI có hỗ trợ thực thi NetworkPolicy hay không. API server chấp nhận manifest không chứng minh traffic đã bị chặn.

Ví dụ mặc định từ chối ingress và egress cho Pod trong namespace ứng dụng:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: commerce-prod
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

Sau đó chỉ mở DNS và các dependency cần thiết. Ví dụ cho phép API truy cập PostgreSQL trong namespace data:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-order-api-to-postgres
  namespace: commerce-prod
spec:
  podSelector:
    matchLabels:
      app: order-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: postgres
      ports:
        - protocol: TCP
          port: 5432
~~~

Ở namespace data, cần có luật ingress tương ứng để cho phép đúng nguồn. Nếu mục tiêu là chỉ cho phép các nguồn được liệt kê, namespace data cũng cần một chính sách default-deny ingress áp dụng cho Pod database:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: data
spec:
  podSelector: {}
  policyTypes:
    - Ingress
~~~

Sau đó thêm luật allow cụ thể:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-commerce-order-api
  namespace: data
spec:
  podSelector:
    matchLabels:
      app: postgres
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: commerce-prod
          podSelector:
            matchLabels:
              app: order-api
      ports:
        - protocol: TCP
          port: 5432
~~~

Trong một peer, namespaceSelector và podSelector cùng xuất hiện sẽ được kết hợp theo phép AND. Pod nguồn phải nằm trong namespace commerce-prod và có nhãn app=order-api. Nếu hai selector được đặt thành hai phần tử peer riêng trong cùng danh sách, ý nghĩa sẽ là OR; cần kiểm tra cấu trúc YAML cẩn thận.

Nếu namespace commerce-prod bật default deny egress, cũng cần luật egress cho DNS đến đúng DNS service hoặc NodeLocal DNSCache của cluster. Label của Pod DNS thay đổi theo bản phân phối; kiểm tra nhãn thực tế trước khi dùng selector. NetworkPolicy có tính cộng dồn, nên phải đánh giá toàn bộ policy chọn Pod thay vì chỉ một file.

### Tránh chồng lấn CIDR khi chuyển mạng

Nếu mạng nguồn và mạng đích dùng dải IP chồng lấn, kết nối giữa hai môi trường có thể định tuyến sai hoặc không thể thiết lập. Điều này thường xuất hiện khi di chuyển từ data center sang VPC/VNet, kết nối hai cluster hoặc duy trì giai đoạn chạy song song.

Trước cutover, kiểm tra:
- Pod CIDR và Service CIDR của cluster;
- VPC/VNet CIDR và subnet;
- dải IP của data center;
- dải mạng VPN, peering và private endpoint;
- route table, NAT và firewall;
- địa chỉ được quảng bá qua BGP nếu có.

Không nên xử lý chồng lấn bằng cách thêm route tạm mà không xác định chiều đi/về. Nếu không thể đổi CIDR, cần thiết kế NAT hoặc proxy ở ranh giới mạng và xác minh cả route return path.

## Kiểm kê và chuyển giao bí mật

### Tạo secret inventory trước khi di chuyển

Bí mật không chỉ là password. Inventory nên bao gồm:

| Loại bí mật | Ví dụ | Nơi tiêu thụ | Cần xác minh khi chuyển |
| --- | --- | --- | --- |
| Database credential | Username/password, client certificate | API, worker, migration Job | DB role, scope, TLS, rotation |
| API token | Token gọi payment hoặc identity provider | Service backend | Audience, scope, expiry, source allowlist |
| TLS certificate/key | Ingress, mTLS, client certificate | Gateway, service, dependency | SAN, CA chain, expiry, private key handling |
| Cloud credential | Access key, service principal | Workload truy cập object storage | Thay bằng workload identity nếu hỗ trợ |
| Registry credential | Image pull secret | Kubelet/container runtime | Quyền pull đúng repository, rotation |
| Signing/encryption key | JWT signing, data encryption | Auth service, application | Key version, rotation, backward compatibility |
| Webhook secret | Chữ ký callback | API endpoint | Secret rotation và thời gian chấp nhận song song |

Với mỗi secret, ghi rõ owner, hệ thống nguồn có thẩm quyền, consumer, namespace, thời hạn, quyền, cơ chế rotation, mức độ nhạy cảm và kế hoạch thu hồi. Không đưa giá trị secret vào inventory; chỉ lưu định danh tham chiếu hoặc metadata an toàn.

### Không sao chép credential cũ một cách máy móc

Chuyển workload sang nền tảng mới là thời điểm tốt để cấp danh tính và credential riêng. Nếu nhiều ứng dụng đang dùng chung một database password hoặc cloud access key, hãy tách theo workload và giới hạn quyền.

Ưu tiên:
- workload identity/OIDC hoặc cơ chế identity ngắn hạn thay cho access key dài hạn;
- database role riêng cho từng service;
- token có audience và scope tối thiểu;
- client certificate riêng cho workload cần mTLS;
- secret manager làm nguồn có thẩm quyền;
- rotation có kế hoạch và khả năng thu hồi.

Nếu phải giữ credential cũ trong giai đoạn migration, xác định rõ thời điểm hết hiệu lực và quy trình rotate sau cutover. Không để secret cũ tồn tại vô thời hạn vì rollback có thể đã kết thúc nhưng quyền cũ vẫn còn.

### Kubernetes Secret không tự mã hóa nội dung bằng base64

Kubernetes Secret được biểu diễn trong API dưới dạng chuỗi base64 ở trường data; base64 chỉ là cách biểu diễn dữ liệu, không phải mã hóa bảo mật. Cần cấu hình encryption at rest cho dữ liệu Secret trong datastore của cluster và giới hạn RBAC đọc Secret. Người có quyền tạo Pod trong namespace cũng có thể có cách gián tiếp sử dụng Secret mà Pod được phép mount, nên quyền tạo workload cần được xem xét cùng quyền đọc Secret.

Không đưa secret vào:
- ConfigMap;
- values.yaml hoặc values production trong Git;
- Chart package;
- image layer hoặc Dockerfile;
- command-line argument dễ lộ qua process list;
- log, event hoặc output pipeline;
- annotation/label.

Dùng secret manager hoặc cơ chế secret injection được tổ chức phê duyệt. Có thể dùng External Secrets Operator, Secrets Store CSI Driver hoặc tích hợp workload identity tùy nền tảng. Các giải pháp này có semantics đồng bộ, cache, refresh và mount khác nhau; cần kiểm thử cách ứng dụng nhận phiên bản secret mới.

### Chọn cách đưa secret vào container

Hai cách phổ biến là environment variable và mounted file.

| Cách cấp | Ưu điểm | Điểm cần cân nhắc |
| --- | --- | --- |
| Environment variable | Dễ tích hợp với ứng dụng và thư viện hiện có | Giá trị có thể lộ qua dump môi trường, crash report hoặc diagnostic; thay đổi thường cần restart container để ứng dụng đọc lại |
| Mounted file | Hạn chế một số đường lộ qua environment; hỗ trợ file certificate/key | Ứng dụng phải đọc file và xử lý cập nhật; cần kiểm soát quyền file và symlink/rotation semantics |
| Workload identity | Tránh lưu credential dài hạn trong Pod | Cần cấu hình trust giữa cluster và cloud/identity provider, audience và IAM policy |

Nếu dùng Kubernetes Secret làm volume, kubelet cập nhật nội dung volume theo cơ chế eventual consistency. Ứng dụng cần đọc lại file hoặc reload an toàn; mount bằng subPath không nhận cập nhật tự động theo cách volume thông thường. Với environment variable, Pod cần được tạo lại để nhận giá trị mới. Thiết kế rotation phải tính đến hành vi này.

## Chuyển giao quyền truy cập và danh tính

### Tách danh tính con người, pipeline và workload

Không dùng một tài khoản chung cho mọi hoạt động. Có ít nhất ba nhóm danh tính:

1. **Con người:** developer, operator, security reviewer và người xử lý sự cố. Xác thực qua identity provider, ánh xạ group vào Kubernetes RBAC và cloud IAM.
2. **Pipeline/automation:** CI/CD runner hoặc GitOps controller. Dùng identity riêng, quyền chỉ triển khai vào namespace và resource cần thiết.
3. **Workload:** ứng dụng, Job, operator hoặc agent. Mỗi workload dùng ServiceAccount hoặc workload identity riêng nếu cần truy cập Kubernetes/cloud API.

Danh tính workload không nên kế thừa quyền của người triển khai. Một pipeline có quyền cập nhật Deployment không có nghĩa container của ứng dụng cần quyền cập nhật Deployment.

### Quyền con người bằng RBAC

Role giới hạn quyền trong namespace; RoleBinding gắn quyền cho user, group hoặc ServiceAccount ở namespace đó. ClusterRole và ClusterRoleBinding có phạm vi rộng hơn và chỉ nên dùng khi có lý do rõ ràng.

Ví dụ Role cho nhóm triển khai trong namespace commerce-prod:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: commerce-release-operator
  namespace: commerce-prod
rules:
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch", "create", "update", "patch"]
  - apiGroups: [""]
    resources: ["services", "configmaps", "pods", "events"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: commerce-release-team
  namespace: commerce-prod
subjects:
  - kind: Group
    name: team-commerce-release
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: commerce-release-operator
  apiGroup: rbac.authorization.k8s.io
~~~

Đây là ví dụ minh họa. Nếu pipeline cần tạo Job, cập nhật HPA hoặc quản lý ingress, cấp đúng resource và verbs tương ứng. Không cấp quyền đọc Secret hoặc sửa RoleBinding nếu nhiệm vụ không yêu cầu.

Quyền hiệu lực là tổng các quyền được cấp từ mọi binding. Một RoleBinding hẹp không thể thu hồi quyền rộng đã được cấp qua ClusterRoleBinding khác. Kiểm tra cả group membership, RoleBinding và ClusterRoleBinding trước khi bàn giao.

### ServiceAccount riêng cho workload

Ví dụ ServiceAccount cho order-api:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-api
  namespace: commerce-prod
automountServiceAccountToken: false
~~~

Nếu ứng dụng không gọi Kubernetes API, tắt tự động mount token giúp giảm credential không cần thiết trong Pod. Nếu ứng dụng cần gọi API hoặc dùng workload identity dựa trên projected token, bật/cấu hình token có audience, thời hạn và quyền phù hợp theo hướng dẫn của nền tảng.

Khi dùng cloud workload identity, ánh xạ ServiceAccount đến cloud identity theo cơ chế provider. Không gắn một cloud role rộng cho mọi Pod trong namespace. Mỗi service nên có quyền truy cập tài nguyên riêng, ví dụ chỉ đọc một bucket hoặc publish vào một queue cụ thể.

### Danh tính của pipeline và GitOps

Pipeline triển khai cần:
- xác thực qua OIDC hoặc token ngắn hạn nếu có thể;
- chỉ truy cập cluster/environment được giao;
- chỉ cập nhật resource cần thiết;
- không đọc toàn bộ Secret của namespace nếu không cần;
- không dùng cluster-admin làm credential mặc định;
- có audit trail và cơ chế thu hồi khi runner hoặc repository bị xâm phạm.

Nếu dùng GitOps, controller thường cần quyền reconcile các resource được khai báo. Hãy phân tách project/repository và namespace scope, kiểm soát ai được sửa source of truth, và tránh cấp quyền tạo ClusterRoleBinding hoặc Namespace cho team ứng dụng.

### Quyền break-glass

Một số sự cố cần quyền cao hơn quyền vận hành thường ngày. Break-glass access phải có:
- danh tính cá nhân, không dùng tài khoản chia sẻ;
- MFA hoặc bước xác thực mạnh;
- thời hạn cấp quyền ngắn;
- lý do và ticket/incident;
- audit log đầy đủ;
- quy trình thu hồi và review sau sự cố.

Không để quyền khẩn cấp trở thành đường triển khai thường xuyên. Kiểm thử trước cách kích hoạt quyền và xác nhận người trực có thể truy cập khi hệ thống identity chính gặp sự cố.

## Ma trận chuyển giao ranh giới

Bảng dưới đây có thể dùng trong buổi review migration. Mỗi hàng cần có owner nguồn, owner đích và bằng chứng kiểm thử.

| Hạng mục | Nguồn hiện tại | Đích mới | Owner cần xác nhận | Bằng chứng |
| --- | --- | --- | --- | --- |
| Ingress hostname/certificate | DNS, load balancer, TLS termination | Ingress/Gateway mới | Network + Platform | TLS handshake và health check |
| Egress đến database | Firewall source IP, DB ACL | Egress/NAT, NetworkPolicy, DB ACL | Network + Data | Kết nối và truy vấn thử |
| East-west service calls | IP/subnet hoặc service registry | Kubernetes Service/DNS, NetworkPolicy | App teams + Platform | Test từ Pod nguồn |
| Private API access | VPN/peering/private route | Route, endpoint, DNS và firewall mới | Network + API owner | TLS/authenticated request |
| Database secret | Vault/secret store cũ | Secret manager/identity mới | Data + Security | Authentication và rotation test |
| TLS/mTLS key | PKI/certificate store cũ | PKI/cert manager mới | Security + Platform | Chain, SAN, expiry, mutual auth |
| Cloud permissions | VM role/service principal | Workload identity/ServiceAccount mapping | Cloud IAM + App owner | Policy simulation và API call |
| CI/CD access | Runner credential cũ | OIDC identity và RBAC mới | Delivery + Platform | Deploy vào đúng namespace |
| Registry access | Node credential cũ | Image pull identity/secret mới | Platform + Registry owner | Pull image trên node đích |
| Observability access | Agent/backend credential cũ | Agent identity và backend policy mới | Observability + Security | Log/metric/trace được nhận và phân quyền đúng |

Ma trận cần bao gồm cả owner chịu trách nhiệm thay đổi và owner chịu trách nhiệm xác nhận. Không đánh dấu một luồng là hoàn tất chỉ vì firewall rule đã được tạo; cần kiểm tra từ workload thật với danh tính và credential thật ở môi trường đích.

## Quy trình chuyển giao theo từng giai đoạn

### Giai đoạn 1: khám phá và phân loại

1. Lập danh sách workload, namespace, service account và dependency.
2. Thu thập network flow từ cấu hình, firewall, DNS, telemetry và log.
3. Lập secret inventory chỉ gồm metadata, không sao chép giá trị bí mật vào tài liệu.
4. Lập access matrix cho người dùng, pipeline, controller và workload.
5. Gán owner, criticality, environment và thời hạn cho từng luồng/quyền/secret.
6. Phân loại luồng bắt buộc, tùy chọn, quản trị và quan sát.

### Giai đoạn 2: chuẩn bị nền tảng đích

1. Tạo namespace, RBAC, ServiceAccount và workload identity.
2. Tạo NetworkPolicy, firewall, route, DNS và private endpoint.
3. Cấu hình secret manager, encryption at rest và cơ chế cấp credential.
4. Cấp certificate mới hoặc trust chain phù hợp.
5. Cấu hình image registry access và pipeline identity.
6. Cài logging, metrics, tracing và audit trước khi đưa workload vào.

Tạo policy theo nguyên tắc deny-by-default khi kiến trúc cho phép, rồi mở đúng luồng đã được duyệt. Kiểm tra policy bằng môi trường staging và workload thử nghiệm trước khi áp dụng rộng.

### Giai đoạn 3: triển khai thử và kiểm tra kết nối

1. Deploy một replica hoặc workload canary ở nền tảng đích.
2. Kiểm tra DNS, route, TCP, TLS và xác thực theo từng dependency.
3. Thử đọc/ghi dữ liệu theo quyền tối thiểu đã cấp.
4. Kiểm tra secret mount/refresh và certificate rotation.
5. Xác nhận pipeline chỉ triển khai được vào phạm vi được phép.
6. Xác nhận workload không thể truy cập các dependency ngoài allowlist.
7. Kiểm tra log, event và audit trail có metadata đủ để điều tra.

Kiểm thử negative path quan trọng không kém positive path. Ví dụ, order-api phải kết nối được PostgreSQL đúng, nhưng không được truy cập database của team khác hoặc endpoint quản trị không liên quan.

### Giai đoạn 4: cutover có kiểm soát

Trước cutover:
- xác nhận DNS TTL và kế hoạch đổi record;
- xác nhận load balancer, ingress và certificate;
- xác nhận credential mới đã hoạt động;
- xác nhận DB schema và dữ liệu đã đồng bộ;
- xác nhận network flow và quyền truy cập ở đích;
- xác định cửa sổ rollback và người ra quyết định.

Có thể chuyển một phần traffic bằng canary hoặc weighted routing. Theo dõi error rate, latency, authentication failure, connection count, queue backlog và business success rate. Không chuyển toàn bộ traffic chỉ dựa trên việc Pod đạt Ready.

Nếu ứng dụng cần kết nối đến cùng database từ cả nguồn và đích trong giai đoạn chuyển tiếp, xác định rõ mô hình write ownership. Tránh hai môi trường cùng ghi một dữ liệu mà không có cơ chế consistency và fencing phù hợp.

### Giai đoạn 5: thu hồi quyền cũ

Sau khi cutover ổn định và hết cửa sổ rollback:
1. Thu hồi credential không còn dùng ở môi trường nguồn.
2. Xoay vòng password, token, certificate hoặc signing key có nguy cơ đã được sao chép.
3. Xóa firewall rule, allowlist IP và route cũ không còn cần.
4. Thu hồi IAM role, service principal, runner credential và user access cũ.
5. Xóa secret cũ theo quy trình retention và audit.
6. Kiểm tra log truy cập để phát hiện workload vẫn gọi endpoint cũ.
7. Cập nhật inventory, owner, runbook và sơ đồ mạng.

Không thu hồi credential cũ trước khi xác nhận ứng dụng đích đã hoạt động và rollback không còn phụ thuộc vào chúng. Ngược lại, không để quyền cũ tồn tại sau migration chỉ vì chưa có người chịu trách nhiệm dọn dẹp.

## Kiểm thử và tiêu chí chấp nhận

Một migration boundary chỉ được chấp nhận khi cả đường đi hợp lệ và đường đi bị cấm đều được kiểm tra.

| Nhóm | Kiểm thử cho phép | Kiểm thử từ chối | Điều kiện đạt |
| --- | --- | --- | --- |
| DNS/network | Workload gọi đúng Service và dependency | Workload gọi endpoint không thuộc allowlist | Kết nối đúng hoạt động; kết nối trái phép bị chặn |
| TLS | Certificate hợp lệ, hostname/SAN đúng | Certificate hết hạn hoặc CA không tin cậy | Handshake và xác minh danh tính đúng |
| Database | Credential mới truy vấn đúng schema | Credential không đúng role hoặc DB khác | Quyền tối thiểu đáp ứng chức năng |
| Secret | Workload đọc được secret cần thiết | Workload khác không đọc được secret | Không lộ giá trị qua log, env dump hoặc manifest |
| Kubernetes RBAC | Pipeline deploy vào namespace được giao | Pipeline không sửa namespace hoặc resource khác | auth can-i và thử thao tác thực tế đúng |
| Cloud IAM | Workload truy cập đúng bucket/queue | Workload truy cập tài nguyên ngoài scope | Policy giới hạn đúng principal và resource |
| Rotation | Ứng dụng nhận credential/certificate mới | Credential cũ bị từ chối sau thời điểm thu hồi | Không gián đoạn vượt ngưỡng chấp nhận |
| Audit | Có log thay đổi và truy cập | Không có quyền truy cập ẩn danh | Có thể truy vết actor, thời gian và resource |

Lệnh kiểm tra quyền Kubernetes:

~~~bash
kubectl auth can-i create deployments -n commerce-prod
kubectl auth can-i get secrets -n commerce-prod
kubectl auth can-i create namespaces
kubectl get rolebindings -n commerce-prod
kubectl get clusterrolebindings
~~~

Lệnh auth can-i kiểm tra danh tính hiện tại. Khi kiểm tra pipeline hoặc group khác, cần dùng context/impersonation được cấp phép và xác minh quyền hiệu lực từ tất cả RoleBinding cùng ClusterRoleBinding liên quan.

Một số lệnh kiểm tra kết nối từ Pod:

~~~bash
kubectl exec -n commerce-prod <pod-name> -- nslookup postgres.data.svc.cluster.local
kubectl exec -n commerce-prod <pod-name> -- nc -vz postgres.data.svc.cluster.local 5432
~~~

Image production có thể không chứa nslookup hoặc nc. Có thể dùng Pod debug được phê duyệt trong cùng network policy scope; kết quả chỉ có giá trị khi test từ đúng namespace, labels, service account và đường egress của workload thực tế.

## Chẩn đoán lỗi sau khi chuyển giao

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| DNS resolve thất bại | Cluster DNS, private zone, search domain hoặc egress DNS | Kiểm tra resolver từ Pod, CoreDNS và NetworkPolicy |
| Connection timeout | Route, firewall, NetworkPolicy, NAT hoặc return path | Trace đường mạng hai chiều, kiểm tra flow logs |
| Connection refused | Service chưa có endpoint, sai port hoặc process chưa listen | Kiểm tra Service, EndpointSlice, targetPort và container port |
| TLS handshake failure | CA, SAN, hostname, expiry hoặc mTLS identity | Kiểm tra certificate chain, trust bundle và đồng hồ hệ thống |
| 401/403 từ dependency | Token hết hạn, audience/scope sai hoặc IAM mapping thiếu | Kiểm tra principal, token claims và policy |
| Database login failed | Secret sai, role chưa tạo hoặc rotation chưa đồng bộ | Kiểm tra secret version, DB role và thời điểm rotate |
| ImagePullBackOff | Registry credential hoặc network đến registry sai | Kiểm tra imagePullSecret, workload identity và node egress |
| Pipeline Forbidden | OIDC mapping, Group hoặc RBAC thiếu | Kiểm tra subject claims, RoleBinding và ClusterRoleBinding |
| Pod truy cập được dịch vụ ngoài dự kiến | NetworkPolicy chưa được CNI thực thi hoặc policy selector sai | Kiểm tra CNI, policy selection và flow logs |
| Sau cutover vẫn có request đến endpoint cũ | DNS cache, config cũ hoặc workload chưa rollout hết | Kiểm tra TTL, process config, Pod version và egress logs |

Khi điều tra, giữ cùng một timestamp và định danh service/version/Pod để nối log ứng dụng, Kubernetes Events, network flow logs, identity audit và backend dependency. Tránh sửa đồng thời DNS, firewall, credential và RBAC vì sẽ khó xác định thay đổi nào thực sự khắc phục lỗi.

## Thực hành: chuyển một API và worker sang namespace mới

Giả sử order-api và order-worker đang chạy trên nền tảng cũ. Cả hai phụ thuộc PostgreSQL, message broker, identity provider và telemetry backend. Mục tiêu là triển khai trên Kubernetes trong namespace commerce-prod.

Thực hành theo trình tự:

1. Lập network flow matrix cho ingress, egress và east-west traffic của hai workload.
2. Xác định DNS, source IP, NAT, firewall, private route và certificate mà mỗi dependency yêu cầu.
3. Lập secret inventory cho DB credential, broker credential, OAuth client, TLS certificate và telemetry token.
4. Lập access matrix cho developer, pipeline, ServiceAccount và workload identity.
5. Tạo namespace, labels, RoleBinding và ServiceAccount riêng.
6. Tạo NetworkPolicy default deny, rồi thêm luật cho DNS, ingress gateway, PostgreSQL, broker và telemetry backend.
7. Cấp secret mới qua secret manager hoặc cơ chế được phê duyệt; không commit giá trị vào Git.
8. Deploy canary và kiểm tra DNS, TCP, TLS, authentication, authorization cùng truy vấn nghiệp vụ.
9. Thử negative path: kết nối đến database ngoài scope và đọc Secret không được cấp phải thất bại.
10. Chuyển một phần traffic, theo dõi lỗi, latency, queue và audit logs.
11. Khi ổn định, chuyển toàn bộ traffic và xác nhận không còn request hợp lệ đi đến endpoint cũ.
12. Xoay vòng hoặc thu hồi credential, firewall rule và IAM access cũ sau cửa sổ rollback.

Tiêu chí hoàn tất:

- Mọi luồng mạng cần thiết có source, destination, protocol, port và owner.
- Luồng ngoài allowlist bị chặn ở lớp kiểm soát tương ứng.
- DNS, TLS và service discovery hoạt động ở nền tảng đích.
- Mỗi workload có danh tính và credential riêng theo nguyên tắc tối thiểu.
- Secret được cấp từ nguồn có thẩm quyền, có rotation và không xuất hiện trong Git/log.
- Pipeline và con người chỉ có quyền trong phạm vi được giao.
- Có thể truy vết truy cập và thay đổi qua audit log.
- Cutover và rollback có điều kiện rõ ràng.
- Credential, route và policy cũ được thu hồi sau khi hoàn tất.

## Nguyên tắc vận hành

- Lập inventory mạng, bí mật và quyền truy cập trước khi thay đổi nền tảng.
- Xác định owner cho cả nguồn, đích và từng dependency.
- Phân biệt ingress, egress và east-west; kiểm tra cả đường đi lẫn đường về.
- Dùng DNS/service identity thay cho phụ thuộc vào Pod IP động.
- Xác minh CIDR, route, NAT, firewall, CNI và NetworkPolicy ở môi trường đích.
- Không coi base64 là mã hóa; bật encryption at rest và giới hạn quyền đọc Secret.
- Dùng secret manager, workload identity và credential ngắn hạn khi có thể.
- Tách danh tính con người, pipeline, controller và workload.
- Cấp RBAC/IAM theo nguyên tắc tối thiểu; tránh cluster-admin dùng chung.
- Kiểm thử cả luồng được phép và luồng phải bị từ chối.
- Cutover theo từng bước, giữ kế hoạch rollback và tránh hai môi trường cùng ghi dữ liệu không có kiểm soát.
- Thu hồi credential, firewall rule, route và quyền cũ sau khi cửa sổ rollback kết thúc.
- Cập nhật inventory, runbook và audit evidence sau chuyển giao.

Chuyển ứng dụng an toàn đòi hỏi ranh giới mạng, bí mật và quyền truy cập ở nền tảng đích phải được thiết kế theo danh tính và dependency thực tế. Network policy xác định đường giao tiếp; secret management cấp credential đúng vòng đời; RBAC và workload identity giới hạn hành động của người dùng cùng tiến trình. Khi inventory có owner, kiểm thử cả allow và deny path, cutover có quan sát và quyền cũ được thu hồi đúng thời điểm, ứng dụng có thể chuyển nền tảng mà không mang theo các quyền rộng và phụ thuộc không còn cần thiết.
