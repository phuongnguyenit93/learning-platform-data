# Kubernetes API

Kubernetes API là giao diện điều khiển trung tâm để người dùng, automation, controller và các thành phần của cluster đọc hoặc thay đổi trạng thái tài nguyên. Kubernetes API server nhận request, xác thực danh tính, kiểm tra quyền, áp dụng admission policy, xác thực object theo schema rồi lưu trạng thái vào backing store như etcd. Các thành phần khác như scheduler, controller manager, kubelet và công cụ triển khai tương tác với API theo vai trò riêng.

Trong container và Kubernetes attack surface, API server là một tài sản đặc quyền cao. Người có quyền truy cập phù hợp có thể tạo workload, đọc Secret, thay đổi cấu hình mạng, cấp quyền cho service account hoặc điều khiển tài nguyên trên phạm vi namespace hay toàn cluster. Một workload bị xâm nhập cũng có thể dùng service account token để gọi API nếu token được mount và RBAC cho phép.

Bảo vệ Kubernetes API cần quản lý cả endpoint mạng, danh tính, RBAC, admission, service account, Secret, kubeconfig, audit, etcd và các đường truy cập gián tiếp như API aggregation, admission webhook, kubelet hoặc proxy. Mục tiêu là giới hạn ai có thể gọi API, tài nguyên nào họ được thao tác, object nào được phép tạo và cách phát hiện thay đổi bất thường.

## 1. Vai trò của Kubernetes API server

Kubernetes API server cung cấp API REST cho các đối tượng như Pod, Deployment, Service, ConfigMap, Secret, Role, RoleBinding, Node, Namespace và Custom Resource. API server là điểm vào chính của control plane; client thường truy cập qua HTTPS bằng kubectl, client library, CI/CD hoặc controller.

Một request điển hình trải qua các bước:

1. Client kết nối tới endpoint API server qua TLS.
2. API server xác thực danh tính hoặc xử lý request anonymous theo cấu hình.
3. Authorization quyết định danh tính có được phép thực hiện verb trên resource hay không.
4. Admission controller kiểm tra hoặc biến đổi object nếu request thuộc luồng cần admission.
5. API server xác thực schema, validation và các quy tắc của resource.
6. Trạng thái được lưu vào etcd.
7. Watch hoặc response thông báo trạng thái để controller và client tiếp tục xử lý.

API server là nơi thực thi nhiều kiểm soát, nhưng không phải toàn bộ control plane. Scheduler, controller manager, kubelet, cloud controller và extension API server có các kết nối và danh tính riêng. Threat model cần ghi nhận cả request trực tiếp lẫn đường điều khiển gián tiếp.

## 2. Kiểm kê endpoint và đường truy cập

Một cluster có thể có nhiều endpoint và đường vào API:

- Endpoint control plane public hoặc private.
- Internal load balancer và endpoint dành cho node.
- DNS name của cluster và địa chỉ IP của API server.
- Kết nối qua VPN, bastion hoặc mạng quản trị.
- CI runner, GitOps controller và hệ thống automation.
- API aggregation server và extension API.
- Admission webhook được API server gọi.
- Kubelet API và các endpoint quản trị node có liên quan.

Với mỗi endpoint, inventory nên ghi:

| Thuộc tính | Nội dung cần ghi |
|---|---|
| Cluster ID | Định danh cluster và môi trường |
| API endpoint | DNS, IP hoặc load balancer |
| Exposure | Public, private, VPN-only hoặc restricted network |
| Port/protocol | Thường là HTTPS; xác nhận cấu hình thực tế |
| Network path | Source zone, route, firewall và proxy |
| Authentication | OIDC, client certificate, token hoặc webhook |
| Authorization | RBAC và các mode đang bật |
| Owner | Nhóm platform và người chịu trách nhiệm |
| Version | Phiên bản Kubernetes và lịch vá |
| Audit | Chính sách, nơi lưu và thời gian giữ log |
| Dependencies | etcd, identity provider, webhook và extension API |

Không chỉ kiểm tra endpoint của control plane trong cloud console. Cần xác minh DNS, load balancer, firewall, VPN, private endpoint và đường truy cập từ từng mạng nguồn. Một API server private vẫn có thể bị truy cập từ nhiều VPC/VNet, peering, node hoặc workload nếu route và policy cho phép.

## 3. Giới hạn exposure của API server

API server nên chỉ được truy cập từ những nguồn có nhu cầu quản trị hoặc vận hành. Public endpoint có thể cần thiết cho một số mô hình, nhưng phải có kiểm soát mạng và danh tính tương xứng.

Các biện pháp:

- Ưu tiên private endpoint khi kiến trúc cho phép.
- Giới hạn source CIDR hoặc network identity ở firewall/load balancer.
- Dùng VPN, bastion hoặc access proxy có xác thực mạnh cho truy cập quản trị.
- Tách quyền truy cập control plane khỏi quyền truy cập ứng dụng.
- Không để endpoint quản trị mở rộng ra Internet nếu không có nhu cầu rõ ràng.
- Kiểm tra IPv4 và IPv6, DNS record và các endpoint cũ.
- Giới hạn egress tới API server từ workload không cần quản trị cluster.
- Theo dõi thay đổi firewall, endpoint và allowlist.
- Rà soát đường truy cập từ mạng đối tác hoặc account cloud khác.

Giới hạn mạng là lớp giảm bề mặt tiếp cận, không thay thế authentication và authorization. Nếu một nguồn được phép kết nối, API server vẫn phải xác minh client và quyền trên từng request.

## 4. TLS và bảo vệ kênh điều khiển

Kubernetes API server cần dùng TLS để bảo vệ dữ liệu, credential và tính toàn vẹn request. Client phải xác minh certificate chain và hostname của endpoint. Không tắt xác minh certificate hoặc dùng chế độ insecure trong môi trường production để né lỗi cấu hình.

Cần quản lý:

- Certificate serving của API server.
- CA và trust bundle mà client dùng để xác minh.
- Client certificate nếu dùng authentication bằng certificate.
- Certificate giữa API server và etcd.
- Certificate cho kubelet và các thành phần control plane.
- Certificate của admission webhook và aggregated API server.
- Rotation, expiry, revocation và quy trình xử lý khi key bị lộ.

Kubernetes cluster thường có nhiều certificate phục vụ các luồng khác nhau. Không nên dùng chung private key rộng rãi hoặc sao chép credential quản trị vào mọi node và pipeline. Theo dõi ngày hết hạn và kiểm tra tự động trước khi certificate hết hạn.

TLS bảo vệ kênh truyền nhưng không chứng minh client có quyền thao tác. Sau khi TLS thành công, authentication và authorization vẫn phải được thực thi.

## 5. Authentication: xác minh danh tính caller

Authentication xác định ai đang gửi request tới API server. Kubernetes hỗ trợ nhiều cơ chế tùy cấu hình và môi trường, thường gồm:

- **X.509 client certificate:** API server xác minh certificate và ánh xạ subject thành user/group.
- **OIDC:** tích hợp identity provider để xác minh token và claim.
- **Bearer token:** token do hệ thống tin cậy phát hành.
- **Webhook authentication:** API server hỏi dịch vụ xác thực bên ngoài.
- **Service account token:** danh tính workload trong cluster.
- **Anonymous authentication:** request không cung cấp credential có thể được ánh xạ thành danh tính anonymous nếu cơ chế này được bật; credential không hợp lệ thường phải bị từ chối theo cơ chế xác thực tương ứng.

Cần xác định cơ chế nào được bật, issuer hoặc CA nào được tin cậy, claim nào được ánh xạ thành group, audience và thời hạn token. Không nên để nhiều cơ chế chồng lấn mà không hiểu thứ tự hoặc kết quả ánh xạ danh tính.

Authentication thành công không đồng nghĩa request được phép. Một user đã đăng nhập vẫn có thể không có quyền đọc Secret hoặc tạo Pod. Authorization phải được cấu hình độc lập và kiểm thử theo từng danh tính.

## 6. OIDC, token và ánh xạ group

OIDC thường được dùng để tích hợp Kubernetes với identity provider của tổ chức. API server xác minh token theo cấu hình issuer, audience, chữ ký và claim; các claim có thể được ánh xạ thành username và group.

Các điểm cần kiểm soát:

- Issuer URL phải trỏ tới identity provider được phê duyệt.
- Audience phải khớp client hoặc API server dự kiến.
- Token phải có thời hạn hợp lý và được xác minh chữ ký.
- Claim username và group phải có namespace rõ ràng.
- Group mapping không được tạo quyền rộng ngoài dự kiến.
- Quy trình offboarding phải loại bỏ quyền group và thu hồi phiên theo khả năng của IdP.
- Kubeconfig không lưu token dài hạn hoặc refresh credential không cần thiết.
- MFA và conditional access được áp dụng cho tài khoản quản trị theo chính sách tổ chức.

Nếu IdP thay đổi group claim hoặc tên group, RBAC có thể vô tình cấp hoặc mất quyền. Cần test mapping và review mọi thay đổi identity provider có ảnh hưởng tới cluster.

Không dùng email hoặc display name dễ thay đổi làm định danh duy nhất nếu có subject ID ổn định. Cần hiểu cách API server ánh xạ claim để audit log ghi đúng principal.

## 7. Authorization và RBAC

Authorization quyết định danh tính đã xác thực được phép thực hiện hành động nào trên resource nào. Kubernetes hỗ trợ nhiều authorization mode; RBAC là mô hình phổ biến để cấp quyền thông qua Role, ClusterRole, RoleBinding và ClusterRoleBinding.

Các thành phần:

- **Role:** tập quyền trong một namespace.
- **ClusterRole:** tập quyền có phạm vi cluster hoặc có thể được bind vào namespace.
- **RoleBinding:** gắn Role hoặc ClusterRole với user, group hoặc service account trong một namespace.
- **ClusterRoleBinding:** gắn ClusterRole với subject trên phạm vi cluster.

RBAC chủ yếu là mô hình allow: quyền được cấp qua các rule áp dụng; không có deny rule để ghi đè một quyền allow khác. Do đó, cần tránh cấp quyền rộng rồi kỳ vọng một rule khác sẽ từ chối một phần.

Thiết kế nên bắt đầu từ chức năng cụ thể. Một controller cần đọc và cập nhật Deployment không mặc nhiên cần quyền quản trị Node, Secret hoặc Role. Tách role theo service, namespace và nhiệm vụ để giảm blast radius.

## 8. Least privilege cho verbs và resources

Một RBAC rule thường kết hợp apiGroups, resources, verbs và đôi khi resourceNames. Các verb phổ biến gồm get, list, watch, create, update, patch và delete. Một số subresource như pods/exec, pods/attach, pods/portforward, deployments/scale và certificatesigningrequests/approval có tác động riêng.

Các nguyên tắc:

- Chỉ cấp verb cần thiết; tránh dùng * nếu không có lý do rõ ràng.
- Giới hạn apiGroups và resources theo chức năng.
- Phân biệt đọc một object với list/watch toàn bộ resource.
- Rà soát subresource có khả năng mở shell, chuyển tiếp port hoặc thay đổi quyền.
- Hạn chế quyền trên cluster-scoped resource như Node, Namespace và PersistentVolume.
- Dùng Role và RoleBinding theo namespace khi có thể.
- Rà soát quyền impersonate, bind và escalate vì có thể dẫn tới leo thang đặc quyền.
- Định kỳ kiểm tra quyền thực tế của user, group và service account.

Quyền create Pod có thể có tác động rộng hơn vẻ ngoài của nó. Người có quyền tạo workload trong namespace có thể chọn image, mount Secret mà Pod được phép đọc, dùng service account có quyền cao hoặc yêu cầu host-level access nếu admission policy không chặn. Vì vậy, cần đánh giá quyền tạo workload cùng Pod Security, namespace policy và quyền truy cập Secret.

## 9. RBAC nguy hiểm và đường leo thang đặc quyền

Một số quyền có thể cho phép caller mở rộng quyền của chính mình hoặc tác động tới toàn cluster:

- Tạo hoặc sửa Role và ClusterRole.
- Tạo RoleBinding hoặc ClusterRoleBinding.
- Dùng verb bind để gắn role có quyền cao.
- Dùng verb escalate để tạo role vượt quyền hiện có trong các điều kiện được kiểm tra.
- Dùng impersonate để giả lập user, group hoặc service account khác.
- Đọc Secret chứa credential hoặc token.
- Tạo Pod dùng service account đặc quyền.
- Truy cập pods/exec, nodes/proxy hoặc các subresource nhạy cảm.
- Phê duyệt CSR hoặc thay đổi certificate theo policy không phù hợp.
- Sửa admission policy, webhook hoặc resource bảo vệ khác.

Cần dùng công cụ rà soát RBAC và kiểm tra đường leo thang theo graph quyền. Không chỉ tìm ClusterRoleBinding có cluster-admin; một chuỗi quyền nhỏ qua Role, Secret, Pod và service account cũng có thể tạo đường tới quyền cao.

Tài khoản break-glass hoặc cluster-admin phải được quản lý riêng, MFA, audit, thời hạn và quy trình sử dụng khẩn cấp. Không gắn cluster-admin vào service account của ứng dụng thông thường.

## 10. Service account và workload identity

Service account cung cấp danh tính cho workload gọi Kubernetes API. Mỗi Pod có thể dùng service account được khai báo trong Pod spec; nếu không chỉ định, Pod thường sử dụng service account mặc định của namespace.

Các biện pháp:

- Tạo service account riêng cho từng ứng dụng hoặc controller cần danh tính API.
- Không dùng default service account cho workload cần quyền đặc biệt.
- Cấp RoleBinding tối thiểu theo namespace và chức năng.
- Tắt automountServiceAccountToken cho Pod không cần gọi API.
- Dùng projected service account token có thời hạn và audience phù hợp.
- Tránh lưu token dài hạn trong Secret nếu nền tảng hỗ trợ token projection.
- Kiểm tra quyền của service account trước khi cấp cho workload.
- Không cho Pod tùy ý chọn service account có quyền cao.
- Gắn owner và mục đích cho service account.

Ví dụ Pod không cần gọi Kubernetes API có thể tắt tự động mount token:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: frontend
  namespace: app
spec:
  automountServiceAccountToken: false
  containers:
    - name: frontend
      image: registry.example.test/app/frontend@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

Ví dụ minh họa cần điều chỉnh image reference và namespace theo môi trường. Nếu container cần gọi API, hãy cấp service account riêng với quyền tối thiểu thay vì bật token mặc định cho mọi workload.

## 11. Secret và dữ liệu nhạy cảm qua Kubernetes API

Kubernetes Secret là resource API chứa dữ liệu nhạy cảm như password, token, certificate hoặc key. Mặc định, dữ liệu trong Secret được biểu diễn bằng base64 trong manifest/API; base64 không phải mã hóa.

Cần bảo vệ:

- RBAC quyền get, list và watch Secret.
- Quyền tạo Pod hoặc workload có thể mount Secret.
- Quyền đọc Secret qua controller, backup hoặc GitOps.
- Encryption at rest trong etcd.
- KMS provider hoặc envelope encryption nếu được sử dụng.
- Quyền truy cập etcd trực tiếp.
- Backup và snapshot của etcd.
- Log, event, manifest và CI artifact có thể chứa Secret.
- Quy trình rotation và thu hồi credential.

Quyền list/watch Secret trong namespace có thể làm lộ nhiều credential cùng lúc. Chỉ cấp quyền get theo resourceName khi phù hợp, đồng thời đánh giá các đường gián tiếp như tạo Pod để mount Secret hoặc đọc dữ liệu qua controller có quyền cao.

Không đưa Secret thật vào source repository, ticket, log hoặc command line dễ bị lưu lại. Dùng external secret manager hoặc cơ chế đồng bộ được quản lý khi phù hợp.

## 12. Admission control: kiểm tra object trước khi lưu

Admission control cho phép API server kiểm tra hoặc biến đổi request sau bước authentication và authorization, trước khi lưu object. Đây là điểm kiểm soát quan trọng để ngăn cấu hình nguy hiểm được tạo qua API.

Các cơ chế gồm:

- **Built-in admission controllers:** kiểm soát tích hợp của Kubernetes.
- **Pod Security Admission:** áp dụng Pod Security Standards theo namespace.
- **ValidatingAdmissionPolicy:** policy validation dùng CEL trong các phiên bản hỗ trợ.
- **Mutating admission webhook:** biến đổi object theo policy.
- **Validating admission webhook:** chấp nhận hoặc từ chối object theo logic bên ngoài.

Có thể dùng admission để yêu cầu:

- Image từ registry được phê duyệt và pin theo digest.
- Không chạy privileged container nếu không có ngoại lệ.
- Không dùng hostPath hoặc hostNetwork ngoài nhu cầu.
- Bắt buộc runAsNonRoot, seccomp và capability phù hợp.
- Hạn chế service account được chọn.
- Bắt buộc label owner, environment và data classification.
- Chặn hostPort, unsafe sysctl hoặc cấu hình nguy hiểm.
- Yêu cầu signature/provenance nếu có hệ thống xác minh tương ứng.

Admission policy cần được kiểm thử ở audit hoặc warn mode trước khi enforce. Ngoại lệ phải có owner, lý do, thời hạn và phạm vi cụ thể. Policy quá rộng hoặc webhook lỗi có thể chặn deploy toàn cluster.

## 13. Admission webhook và API aggregation

Admission webhook và aggregated API server mở rộng bề mặt tin cậy của API server. API server gọi webhook hoặc extension để xử lý request; nếu thành phần này bị xâm nhập hoặc cấu hình sai, nó có thể ảnh hưởng việc tạo object hoặc mở thêm API.

Cần kiểm soát:

- Service endpoint và network path mà API server dùng để gọi webhook.
- TLS certificate, CA bundle và hostname verification.
- Timeout, retry và behavior khi webhook không khả dụng.
- failurePolicy: Fail hoặc Ignore phù hợp với mức rủi ro.
- matchPolicy, namespaceSelector, objectSelector và rule scope.
- Quyền RBAC của extension service account.
- Audit và logging của webhook.
- Phiên bản, image provenance và network policy của webhook.
- Quy trình cập nhật và rollback cấu hình.

Webhook dùng failurePolicy Ignore có thể cho phép object đi qua khi webhook lỗi; Fail có thể làm gián đoạn API write nếu webhook không sẵn sàng. Lựa chọn cần dựa trên loại kiểm soát và khả năng vận hành. Không nên cấu hình webhook cho mọi resource nếu chỉ cần kiểm tra một phạm vi nhỏ.

Aggregated API server cần được xác thực, giới hạn network path và cấp quyền riêng. Không tin extension chỉ vì nó đăng ký trong APIService object.

## 14. Kubeconfig và credential của người vận hành

Kubeconfig chứa thông tin cluster, user, context và cách client xác thực. File này có thể chứa client certificate, token, exec plugin hoặc đường dẫn tới credential bên ngoài.

Cần bảo vệ:

- Lưu kubeconfig trong vị trí có quyền filesystem phù hợp.
- Không commit kubeconfig hoặc certificate private key vào Git.
- Không gửi file qua chat hoặc email không được bảo vệ.
- Dùng context và cluster name rõ ràng để tránh thao tác nhầm môi trường.
- Tách kubeconfig theo vai trò hoặc cluster khi cần.
- Dùng exec plugin/SSO và token ngắn hạn khi nền tảng hỗ trợ.
- Xóa hoặc thu hồi credential khi nhân sự rời nhóm.
- Hạn chế quyền đọc file và kiểm tra backup/sync.
- Không dùng một kubeconfig admin chung cho nhiều người.

Kubeconfig không tự quyết định quyền; quyền thực tế phụ thuộc credential được xác thực và RBAC của cluster. Tuy vậy, mất kubeconfig có thể đồng nghĩa mất credential truy cập API, nên cần xử lý như tài liệu nhạy cảm.

## 15. etcd và dữ liệu control plane

etcd lưu trạng thái cluster, bao gồm cấu hình workload, Secret và metadata nhạy cảm. Nếu attacker truy cập trực tiếp etcd hoặc backup của nó, họ có thể đọc hoặc thay đổi trạng thái cluster ngoài các kiểm soát API.

Các biện pháp:

- Chỉ cho API server và thành phần được phê duyệt truy cập etcd.
- Dùng TLS và xác thực client giữa API server và etcd.
- Mã hóa dữ liệu nhạy cảm at rest bằng encryption provider phù hợp.
- Quản lý key encryption trong KMS hoặc hệ thống bảo vệ khóa.
- Hạn chế quyền truy cập node, process và filesystem của etcd.
- Bảo vệ snapshot, backup và bản sao lưu ngoài cluster.
- Kiểm tra restore và quy trình xoay vòng khóa.
- Audit truy cập và thay đổi cấu hình etcd.
- Không expose etcd endpoint ra mạng người dùng hoặc workload.

Encryption at rest không thay thế access control. Nếu key và backup cùng bị lộ, dữ liệu vẫn có thể bị giải mã. Cần tách quyền quản lý dữ liệu, quyền quản lý khóa và quyền vận hành cluster.

## 16. Audit logging cho Kubernetes API

Kubernetes audit log ghi nhận request tới API server, giúp điều tra ai đã thực hiện hành động nào, trên resource nào và kết quả ra sao. Audit policy có thể điều chỉnh mức ghi theo user/group, namespace, resource và verb.

Nên ghi đủ metadata cho các hoạt động quan trọng:

- Authentication và authorization failure.
- Đọc Secret và ConfigMap nhạy cảm.
- Tạo, sửa, xóa Pod, Deployment, Job và DaemonSet.
- Thay đổi Role, ClusterRole, RoleBinding và ClusterRoleBinding.
- Thay đổi service account và token-related resource.
- Thay đổi admission policy, webhook và APIService.
- Thao tác với Node, Namespace, CSR và resource cluster-scoped.
- Sử dụng pods/exec, attach, portforward và proxy subresource.
- Thay đổi cấu hình control plane hoặc network-related resource.

Không phải mọi request đều cần log full request body. RequestResponse logging có thể ghi lộ Secret và dữ liệu nhạy cảm. Chọn level phù hợp, redact nếu hệ thống hỗ trợ, giới hạn quyền đọc log và áp dụng retention. Audit log cần được gửi tới nơi lưu trữ độc lập với cluster để giảm nguy cơ bị xóa cùng control plane.

## 17. Rate limiting, availability và API abuse

API server là tài nguyên dùng chung của control plane. Request quá nhiều hoặc quá nặng có thể làm tăng CPU, memory, etcd latency và ảnh hưởng khả năng điều khiển cluster.

Các nguồn tải bất thường:

- Client polling quá thường xuyên thay vì watch.
- Controller có vòng lặp lỗi và liên tục cập nhật object.
- List resource lớn trên toàn cluster.
- Nhiều request create/update đồng thời.
- User hoặc workload lạm dụng API discovery hoặc watch.
- Admission webhook chậm hoặc không phản hồi.
- API request có payload lớn hoặc tạo nhiều object.
- Credential bị đánh cắp và dùng để thực hiện thao tác hàng loạt.

Cần dùng API Priority and Fairness (APF) và cấu hình request concurrency theo phiên bản/nền tảng phù hợp. Giới hạn quyền list/watch theo scope, tối ưu controller, dùng pagination/efficient watch và giám sát latency, throttling, inflight request cùng etcd performance.

Không tăng giới hạn API server chỉ để xử lý một controller lỗi. Xác định nguồn request, user-agent, principal và resource bị tác động trước khi điều chỉnh capacity.

## 18. Kubelet và các đường quản trị gián tiếp

Kubelet API không phải Kubernetes API server, nhưng có thể cung cấp đường truy cập tới node và container. Một số quyền qua API server cũng có thể dẫn tới hành động trên kubelet hoặc workload.

Cần rà soát:

- Kubelet authentication và authorization.
- Read-only port nếu có trong phiên bản/cấu hình.
- TLS và certificate của kubelet.
- Network path từ control plane và các nguồn khác tới kubelet.
- Quyền nodes/proxy và các subresource liên quan.
- Quyền pods/exec, attach và portforward.
- NodeRestriction admission plugin và quyền của node identity.
- SSH hoặc management endpoint trên node.

Không expose kubelet endpoint rộng ra mạng. Chỉ cho control plane và thành phần được phê duyệt truy cập; bật authentication/authorization; tắt cổng không cần thiết; và theo dõi request nhạy cảm. Quyền truy cập node thường có tác động lớn hơn quyền quản lý một workload riêng lẻ.

## 19. Custom Resource Definition và controller

CRD mở rộng Kubernetes API bằng loại resource mới. Controller hoặc operator theo dõi các object đó rồi thực hiện hành động trên cluster hoặc hệ thống bên ngoài.

CRD và controller tạo thêm bề mặt:

- Schema validation có thể thiếu giới hạn hoặc cho phép cấu trúc không mong muốn.
- Controller có quyền RBAC rộng hơn người tạo custom resource.
- Một custom resource có thể kích hoạt thay đổi cloud resource hoặc secret.
- Conversion webhook và admission webhook xử lý dữ liệu do caller gửi.
- Controller có thể gọi API ngoài cluster bằng credential riêng.
- Upgrade CRD có thể thay đổi semantics hoặc làm mất dữ liệu.

Cần review schema, validation, defaulting, conversion, webhook và quyền service account của controller. Hạn chế quyền controller theo resource và namespace; kiểm tra quyền tạo custom resource như một hành động có thể kích hoạt automation đặc quyền.

Không giả định custom resource vô hại vì nó không phải built-in object. Hãy đánh giá side effect mà controller thực hiện khi object được tạo hoặc sửa.

## 20. Phiên bản, API lifecycle và cấu hình an toàn

Kubernetes API và control plane thay đổi theo phiên bản. API deprecated hoặc beta có thể bị loại bỏ; security fix và behavior admission/RBAC có thể thay đổi theo release.

Cần quản lý:

- Phiên bản control plane và node.
- Security patch và lịch nâng cấp.
- API deprecated hoặc beta đang sử dụng.
- Feature gate và API server flag.
- Authentication/authorization mode.
- Admission controller được bật.
- Audit policy và encryption provider.
- Cấu hình anonymous authentication.
- API endpoint access control.
- Extension API và webhook compatibility.

Không sao chép cấu hình flag từ cluster khác mà không hiểu phiên bản và provider. Managed Kubernetes có thể quản lý một phần control plane, nhưng tổ chức vẫn chịu trách nhiệm cho endpoint exposure, RBAC, workload identity, admission, kubeconfig và policy triển khai.

## 21. Kiểm thử bảo mật Kubernetes API

Kiểm thử cần xác minh cả endpoint, danh tính, quyền và admission behavior. Thực hiện trong cluster và phạm vi được phê duyệt; tránh thao tác destructive trên production.

Các nhóm kiểm tra:

1. **Endpoint exposure:** xác minh chỉ mạng nguồn được phép có thể kết nối API server.
2. **TLS:** kiểm tra certificate, hostname và client validation.
3. **Authentication:** token sai, hết hạn, issuer sai hoặc danh tính bị thu hồi phải bị từ chối.
4. **Anonymous access:** xác minh request không credential không nhận quyền ngoài policy.
5. **RBAC:** kiểm tra allow và deny kỳ vọng cho từng user/group/service account.
6. **Privilege escalation:** rà soát bind, escalate, impersonate, create Pod và quyền đọc Secret.
7. **Service account:** xác minh token projection, audience, expiry và automount policy.
8. **Admission:** thử object vi phạm Pod Security, image allowlist và policy bắt buộc.
9. **Webhook:** kiểm tra TLS, timeout, failure behavior và quyền service account.
10. **Audit:** xác minh request nhạy cảm xuất hiện trong log mà không làm lộ Secret.
11. **etcd:** kiểm tra network isolation, encryption và backup access.
12. **Kubelet:** xác minh endpoint không được truy cập từ nguồn ngoài thiết kế.
13. **CRD/controller:** kiểm tra quyền và side effect của custom resource.
14. **Availability:** kiểm tra throttling, APF và behavior khi webhook chậm.
15. **Version/configuration:** kiểm tra API deprecated, flag và bản vá.

Có thể dùng công cụ audit RBAC, benchmark bảo mật Kubernetes hoặc policy scanner làm nguồn hỗ trợ. Kết quả tự động cần được xác minh theo kiến trúc và phiên bản cluster; không coi một báo cáo pass là bằng chứng đầy đủ.

## 22. Xử lý khi credential hoặc API bị compromise

Khi phát hiện credential quản trị, service account token hoặc endpoint API bị lạm dụng, cần xác định principal, resource và hành động bị ảnh hưởng.

Quy trình tham khảo:

1. Xác định cluster, endpoint, principal, source IP, user-agent và thời điểm.
2. Bảo toàn audit log, identity provider log, control plane log và network flow.
3. Thu hồi hoặc vô hiệu hóa credential, certificate, token hoặc kubeconfig bị lộ theo cơ chế tương ứng.
4. Tạm thời giới hạn endpoint hoặc quyền bị lạm dụng.
5. Rà soát RoleBinding, ClusterRoleBinding, service account và admission policy bị thay đổi.
6. Tìm workload, Pod, Job, DaemonSet, Secret hoặc CRD được tạo bất thường.
7. Kiểm tra node, kubelet, etcd và các extension liên quan.
8. Xác định image digest và runtime behavior của workload nghi ngờ.
9. Khôi phục cấu hình từ nguồn kiểm soát đáng tin cậy và rotate secret liên quan.
10. Kiểm tra lại RBAC, admission, endpoint access và audit trước khi mở lại vận hành.

Không chỉ xóa Pod hoặc xóa RoleBinding đáng ngờ rồi kết luận sự cố đã kết thúc. Attacker có thể đã tạo credential mới, thay webhook, sửa workload hoặc truy cập dữ liệu trước đó. Cần đánh giá phạm vi ảnh hưởng và xử lý theo incident response process.

## 23. Chỉ số quản lý Kubernetes API

Các chỉ số có thể theo dõi:

- **Tỷ lệ cluster có API endpoint được giới hạn:** theo public/private exposure và nguồn được phép.
- **Tỷ lệ danh tính quản trị dùng SSO/MFA:** đo chất lượng authentication.
- **Số binding cluster-admin:** phân loại theo người dùng, group và service account.
- **Tỷ lệ service account có quyền tối thiểu:** bao gồm việc tắt automount khi không cần.
- **Số quyền nhạy cảm:** bind, escalate, impersonate, secrets list/watch, pods/exec và nodes/proxy.
- **Tỷ lệ namespace có Pod Security/admission policy:** đo kiểm soát object trước khi lưu.
- **Tỷ lệ workload dùng image digest và registry được phê duyệt:** liên kết với chuỗi cung ứng.
- **Tỷ lệ audit event quan trọng được thu thập:** kiểm tra coverage và retention.
- **Tỷ lệ Secret được bảo vệ bằng encryption at rest:** theo cluster và key provider.
- **Số webhook hoặc extension không có owner:** theo dõi thành phần mở rộng.
- **Thời gian thu hồi credential bị lộ:** đo khả năng phản ứng.
- **API server latency và throttling:** phát hiện abuse hoặc controller lỗi.

Không nên chỉ tối ưu theo số lượng quyền hoặc số lượng alert. Cần đánh giá quyền thực tế, đường leo thang, coverage audit, tính sẵn sàng và khả năng phục hồi.

## 24. Sai lầm thường gặp

- **Coi API server private là đủ an toàn:** bỏ qua route, peering, VPN và workload access.
- **Đồng nhất authentication với authorization:** user đã xác thực vẫn có thể có quyền quá rộng.
- **Dùng cluster-admin cho automation:** tăng blast radius của pipeline hoặc controller.
- **Cấp wildcard verbs/resources:** tạo quyền ngoài nhu cầu và khó audit.
- **Bỏ qua quyền tạo Pod:** có thể dẫn tới mount Secret hoặc dùng service account đặc quyền.
- **Để mọi Pod mount service account token:** tăng số credential có thể bị đánh cắp.
- **Coi base64 là mã hóa Secret:** dữ liệu vẫn có thể đọc được nếu lấy được object.
- **Không bảo vệ kubeconfig:** credential quản trị có thể bị lộ qua file hoặc backup.
- **Không mã hóa etcd hoặc backup:** lộ dữ liệu control plane.
- **Webhook fail-open không đánh giá rủi ro:** object không được kiểm tra vẫn có thể được lưu.
- **Chỉ bật admission mà không kiểm thử:** policy có thể bị bypass hoặc gây outage.
- **Không audit read Secret:** bỏ sót hành vi thu thập dữ liệu.
- **Bỏ qua kubelet và aggregated API:** còn đường quản trị ngoài API server chính.
- **Không review CRD/controller:** custom resource có thể kích hoạt hành động đặc quyền.
- **Không vá control plane:** giữ lại lỗi đã được khắc phục trong phiên bản mới.

## 25. Checklist thực hành

Khi thiết kế hoặc rà soát Kubernetes API, hãy kiểm tra:

- [ ] API endpoint, DNS, port, load balancer và network path đã được kiểm kê chưa?
- [ ] Endpoint chỉ mở cho nguồn quản trị và workload cần thiết chưa?
- [ ] TLS certificate, CA, hostname validation và rotation được quản lý không?
- [ ] Authentication mode, OIDC issuer/audience và group mapping có được kiểm soát không?
- [ ] Anonymous authentication được cấu hình có chủ đích và kiểm thử không?
- [ ] RBAC dùng Role/RoleBinding theo namespace khi có thể không?
- [ ] Có rà soát quyền wildcard, cluster-admin, bind, escalate và impersonate không?
- [ ] Quyền create Pod, pods/exec, nodes/proxy và đọc/list/watch Secret được đánh giá không?
- [ ] Service account riêng được dùng cho workload cần gọi API không?
- [ ] automountServiceAccountToken được tắt khi workload không cần token không?
- [ ] Projected token có audience và thời hạn phù hợp không?
- [ ] Secret được bảo vệ bằng RBAC, encryption at rest và quy trình rotation không?
- [ ] Admission policy kiểm soát privileged, hostPath, image, service account và cấu hình nguy hiểm không?
- [ ] Admission webhook và aggregated API có TLS, timeout, owner và failure policy phù hợp không?
- [ ] Kubeconfig và credential operator được lưu trữ, cấp phát và thu hồi an toàn không?
- [ ] etcd, backup và encryption key chỉ được truy cập bởi thành phần được phép không?
- [ ] Audit policy ghi các hoạt động nhạy cảm và log được lưu ngoài cluster không?
- [ ] API Priority and Fairness, latency và throttling được theo dõi không?
- [ ] Kubelet, CRD, controller và extension API được kiểm kê cùng đường truy cập không?
- [ ] Phiên bản Kubernetes, API deprecated và security patch được quản lý không?
- [ ] Có kiểm thử authentication, authorization, admission, endpoint và privilege escalation không?
- [ ] Có quy trình thu hồi credential, điều tra audit và phục hồi khi API bị compromise không?

Kubernetes API là trung tâm điều khiển của cluster, vì vậy một credential hoặc quyền RBAC bị cấp quá rộng có thể ảnh hưởng nhiều workload và dữ liệu. Khi endpoint được giới hạn, danh tính được xác minh, quyền được cấp theo least privilege, admission kiểm tra object, service account và Secret được bảo vệ, etcd cùng audit log được kiểm soát và các đường truy cập gián tiếp được kiểm kê, tổ chức có thể giảm nguy cơ chiếm quyền control plane và giới hạn tác động khi một thành phần bị xâm nhập.
