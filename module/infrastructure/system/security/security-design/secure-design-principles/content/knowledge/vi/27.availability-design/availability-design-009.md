# Bảo vệ control plane

**Control plane** là tập hợp các thành phần dùng để **quyết định, cấu hình và điều phối** hoạt động của hệ thống: cấp quyền, triển khai workload, thay đổi cấu hình, quản lý hạ tầng, định tuyến, phát hành chính sách và khôi phục sự cố. **Data plane** là nơi xử lý lưu lượng hoặc nghiệp vụ thực tế, chẳng hạn API phục vụ khách hàng, proxy chuyển tiếp request và tiến trình xử lý đơn hàng.

Nếu một API nghiệp vụ bị quá tải, tác động có thể giới hạn ở một chức năng. Nếu control plane bị chiếm quyền hoặc mất khả năng hoạt động, kẻ tấn công có thể đổi quyền, xóa tài nguyên, phát tán cấu hình sai hoặc khiến cả đội vận hành không thể sửa lỗi. Vì vậy, **bảo vệ control plane là yêu cầu về cả bảo mật và tính sẵn sàng**, không chỉ là bảo vệ trang quản trị bằng mật khẩu.

Trong chương **Availability design** của module **Secure Design Principles**, thiết kế này áp dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, kiểm soát ranh giới tin cậy, giảm bề mặt tấn công và xử lý lỗi theo hướng bảo vệ hệ thống**. Mục tiêu là giữ được khả năng điều khiển và phục hồi hệ thống ngay cả khi có tấn công, lỗi cấu hình hoặc phụ thuộc hạ tầng gặp sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt control plane, data plane và management interface; xác định thành phần nào là tài sản điều khiển quan trọng.
2. Lập sơ đồ các ranh giới tin cậy, danh tính và quyền thay đổi tài nguyên trên đường quản trị.
3. Thiết kế xác thực, ủy quyền và quản lý bí mật theo đặc quyền tối thiểu cho người vận hành, pipeline và service account.
4. Bảo vệ API quản trị, hệ thống cấu hình, điều phối workload và cơ chế áp chính sách khỏi thao tác trái phép, quá tải, sai cấu hình và tác động dây chuyền.
5. Thiết kế phương án duy trì năng lực điều khiển, khôi phục quyền quản trị, cấu hình và trạng thái khi control plane suy giảm hoặc không khả dụng.
6. Xây dựng kiểm thử, giám sát, diễn tập và checklist trước khi đưa kiến trúc vào production.

## 1. Control plane gồm những gì?

Không phải sản phẩm nào cũng có một control plane riêng biệt. Ranh giới là **trách nhiệm và quyền điều khiển**, không phải tên dịch vụ.

| Thành phần | Ví dụ chức năng control plane | Hậu quả nếu bị chiếm quyền hoặc không khả dụng |
|---|---|---|
| API quản trị cloud/hạ tầng | Tạo/xóa VM, mạng, bucket, khóa, tài khoản | Mất hạ tầng, lộ dữ liệu hoặc không thể mở rộng/khôi phục |
| IAM và hệ thống danh tính quản trị | Cấp role, đổi policy, xoay credential | Leo thang quyền, khóa người quản trị hợp lệ |
| Orchestrator | Kubernetes API server, scheduler, controller manager, cluster management | Tạo workload độc hại, xóa/sửa triển khai, mất năng lực điều phối |
| Service discovery và cấu hình | Registry, feature flag, config distribution | Chuyển lưu lượng sai, kích hoạt cấu hình gây lỗi diện rộng |
| Control plane mạng | DNS quản trị, route policy, load balancer configuration, service mesh control | Gián đoạn định tuyến hoặc áp chính sách sai |
| CI/CD và GitOps | Pipeline triển khai, controller đồng bộ cấu hình | Triển khai mã/cấu hình không được phê duyệt trên diện rộng |
| Quản lý khóa/bí mật | KMS, secret manager, vault policy/rotation | Mất khả năng giải mã hoặc lạm dụng bí mật |
| Monitoring/incident tooling | Quyền sửa alert, automation, rollback | Che giấu sự cố, vô hiệu hóa phòng vệ hoặc cản trở khôi phục |

Một thành phần có thể vừa là **data plane** của dịch vụ này vừa là **control plane** của dịch vụ khác. Ví dụ, API phát hành cấu hình xử lý request HTTP như một dịch vụ thông thường, nhưng phản hồi của nó quyết định hành vi của nhiều workload. Cần bảo vệ nó theo **quyền tác động thực tế**.

### 1.1. Phân biệt đường dữ liệu và đường điều khiển

```mermaid
flowchart TD
    O["Quản trị viên / CI-CD / Automation"] --> I["Identity, MFA, quyền quản trị"]
    I --> M["Management API / Policy / Config"]
    M --> C["Control plane: scheduler, controller, registry"]
    C -. "cấu hình / trạng thái mong muốn" .-> D["Data plane: API, proxy, workers"]
    U["Người dùng / Internet"] --> D
    D --> B[("Cơ sở dữ liệu nghiệp vụ")]
    M --> A[("Audit, config history")]

    classDef control fill:#eef4ff,stroke:#315f9c,color:#162945;
    class I,M,C control;
```

Đường nét đứt chỉ truyền cấu hình hoặc trạng thái điều phối. **Lưu lượng người dùng không nên mặc định phải gọi control plane cho từng request** nếu kiến trúc có thể tách đường thực thi ra khỏi đường quản trị. Việc tách này giúp data plane tiếp tục hoạt động trong một số sự cố control plane; tuy nhiên, khả năng tạo workload mới, thay đổi cấu hình, failover hoặc phục hồi có thể vẫn phụ thuộc control plane.

## 2. Threat model: tài sản và mục tiêu bảo vệ

Đánh giá ít nhất ba thuộc tính:

- **Confidentiality:** ai có thể đọc cấu hình, topology, khóa, log quản trị và dữ liệu truy cập đặc quyền?
- **Integrity:** ai có thể thay policy, routing, cluster state, image hoặc tài nguyên?
- **Availability:** ai có thể làm control plane cạn CPU/connection/storage, khóa quản trị viên hoặc phá cơ chế khôi phục?

Năm tình huống tiêu biểu:

| Tình huống | Đường tấn công/lỗi | Hệ quả | Mục tiêu kiểm soát |
|---|---|---|---|
| Tài khoản quản trị bị chiếm | Phishing, credential lộ, quyền quá rộng | Xóa deployment, đổi IAM, tắt audit | Xác thực mạnh, least privilege, xác nhận thay đổi nhạy cảm |
| API quản trị phơi ra Internet | Endpoint mở rộng, không giới hạn request, policy lỗi | Dò quyền, khai thác lỗ hổng, cạn API server | Thu hẹp nguồn truy cập, bảo vệ mạng và API |
| Pipeline bị chèn mã | Workflow hoặc dependency không tin cậy | Phát hành manifest/image độc hại | Tách quyền CI/CD, provenance và review |
| Control plane mất quorum/kho trạng thái | Lỗi vùng, disk, certificate, phân vùng mạng | Không thể thay cấu hình, scale hoặc tạo workload | HA đúng mô hình, backup/restore và diễn tập |
| Cấu hình xấu lan toàn hệ thống | Đổi routing, policy hay admission rule sai | Lưu lượng lỗi hàng loạt, khó rollback | Validation, rollout theo giai đoạn, rollback có kiểm chứng |

**Không đồng nhất “dịch vụ vẫn đang trả 200” với “hệ thống còn khả năng phục hồi”.** Một cụm có thể vẫn phục vụ request từ pod hiện tại trong khi control plane đã hỏng; chỉ khi cần tạo pod mới hoặc thay đổi tuyến đường mới phát hiện mất năng lực điều khiển.

## 3. Lập bản đồ ranh giới tin cậy

Các đường điều khiển cần được nhận diện riêng:

1. **Thiết bị người quản trị → hệ thống xác thực:** danh tính có bị giả mạo không, có yêu cầu MFA chống phishing, tài khoản có đang hợp lệ không?
2. **Quản trị viên → management API:** chỉ nhóm người/thiết bị/mạng nào được phép gọi? Quyền có giới hạn theo môi trường, tenant và loại hành động không?
3. **CI/CD → cloud/Kubernetes:** pipeline có workload identity riêng, quyền ngắn hạn, môi trường triển khai cụ thể không?
4. **Controller → API server và kho trạng thái:** service account có quyền hẹp và chứng thực peer không? Có thể tạo hoặc sửa tài nguyên nguy hiểm không?
5. **Control plane → data plane:** cấu hình có nguồn được xác thực, có version và kiểm tra tính hợp lệ trước khi áp không?
6. **Control plane → backup và hệ thống giám sát:** tài khoản bị chiếm có thể sửa/xóa luôn bản sao và lịch sử điều tra không?
7. **Đường khẩn cấp → quyền phục hồi:** đội on-call có cách truy cập an toàn khi SSO, DNS, proxy hoặc mạng thông thường bị lỗi không?

Việc đặt API server trên private subnet là **một lớp phòng vệ**, nhưng không thay xác thực và phân quyền. Một workload bị xâm nhập trong mạng nội bộ cũng có thể thử gọi management endpoint nếu network policy hoặc danh tính service cho phép.

### 3.1. Phân tầng quyền điều khiển

| Nhóm thao tác | Ví dụ | Yêu cầu thiết kế |
|---|---|---|
| Quan sát | Xem trạng thái workload, cảnh báo, lịch sử deploy | Quyền read-only, lọc thông tin nhạy cảm |
| Vận hành hạn chế | Restart một deployment trong namespace được giao | Giới hạn namespace/resource/action và audit |
| Thay đổi sản phẩm | Deploy image, cập nhật replica/feature flag | Review, pipeline được xác thực, rollout và rollback |
| Quản trị nền tảng | Đổi network policy, cluster RBAC, cấu hình DNS | Quyền riêng, xác nhận/kiểm tra tác động, phê duyệt khi cần |
| Quản trị đặc quyền tối cao | Đổi IAM root, KMS policy, khôi phục control plane | Just-in-time, break-glass được kiểm soát, giám sát và bảo vệ bí mật |

Một tài khoản có quyền “xem log” có thể vẫn tiếp cận secret nếu log chứa thông tin nhạy cảm. Do đó, phạm vi quyền cần xét **dữ liệu thực sự có thể đọc và tác động thực sự có thể gây ra**, không chỉ tên role.

## 4. Bảo vệ danh tính và quyền quản trị

### 4.1. Người quản trị

- Dùng danh tính cá nhân, tránh tài khoản quản trị chia sẻ; liên kết thay đổi với người chịu trách nhiệm.
- Yêu cầu MFA mạnh, ưu tiên phương thức chống phishing cho chức năng đặc quyền cao; hạn chế phiên quản trị và quản lý thiết bị theo mức rủi ro.
- Phân tách quyền production/staging, tenant và nhóm tài nguyên. Người xem log không cần quyền sửa IAM hoặc xóa cluster.
- Cấp quyền đặc biệt có thời hạn theo *just-in-time access* khi khả thi; thu hồi tự động khi hết phiên hoặc hoàn thành tác vụ.
- Thao tác nguy hiểm như xóa cluster, thay KMS policy hoặc cấp quyền tối cao cần thêm bước kiểm tra, phê duyệt hoặc phân tách nhiệm vụ phù hợp.
- Ghi lại danh tính đã xác thực, hành động, tài nguyên, nguồn gọi và kết quả; bảo vệ audit khỏi người có quyền thay đổi hệ thống thường ngày.

### 4.2. Service account, controller và CI/CD

Một pipeline build **không nhất thiết cần quyền deploy production**. Controller theo dõi deployment trong namespace A không cần quyền đọc mọi secret của cluster.

Các thực hành:

1. Gán **workload identity riêng** cho từng thành phần, môi trường và nhiệm vụ; tránh một key tĩnh dùng chung cho mọi runner.
2. Chỉ cấp đúng action, resource, namespace/project và thời hạn cần thiết; kiểm tra quyền tạo/đọc/patch/delete riêng.
3. Ưu tiên credential ngắn hạn, federation hoặc cơ chế workload identity có xác thực nguồn; giảm việc lưu cloud key lâu dài trong CI.
4. Không tự động gắn token service account cho workload không cần truy cập API quản trị; bảo vệ secret và quyền đọc token.
5. Kiểm soát khả năng impersonation, token exchange, role assumption và việc service account có thể tự cấp quyền cao hơn.
6. Giới hạn controller hoặc automation thay đổi chính sách bảo mật, webhook admission, node, namespace hoặc secret nếu không thực sự cần.

**Nguyên tắc phòng leo thang đặc quyền:** đánh giá không chỉ quyền trực tiếp mà cả quyền **tạo hoặc sửa tài nguyên cho phép giành quyền cao hơn**, chẳng hạn tạo workload chạy với service account đặc quyền hoặc sửa role binding.

### 4.3. Ví dụ phân quyền Kubernetes hạn chế

Ví dụ dưới đây **chỉ cấp quyền xem Pod** cho một service account trong namespace `team-a`. Nó không cho quyền đọc secret hoặc sửa workload:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: pod-observer
  namespace: team-a
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-observer
  namespace: team-a
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-observer
  namespace: team-a
subjects:
  - kind: ServiceAccount
    name: pod-observer
    namespace: team-a
roleRef:
  kind: Role
  name: pod-observer
  apiGroup: rbac.authorization.k8s.io
```

`automountServiceAccountToken: false` chủ ý **không tự gắn token** vào Pod dùng service account này. Nếu một ứng dụng thực sự cần gọi Kubernetes API, phải thiết kế đường nhận token được ràng buộc, audience và thời hạn phù hợp, chỉ cấp token cho Pod đó; không xóa kiểm soát chỉ vì ứng dụng thiếu quyền. Đây là ví dụ riêng lẻ để minh họa RBAC; cần rà soát role binding và quyền đến từ **mọi role khác** đang gán cho danh tính trong triển khai thực.

## 5. Giảm bề mặt tấn công của management API

API quản trị thường có quyền thay đổi lớn. Một đường truy cập thừa làm tăng phạm vi bị khai thác và khả năng gây DoS.

| Lớp | Biện pháp thiết kế | Điều cần tránh |
|---|---|---|
| Mạng | Private endpoint, network segmentation, firewall/allowlist nguồn đã quản lý, kênh truy cập quản trị an toàn | Mở rộng API quản trị ra Internet chỉ vì tiện vận hành |
| TLS và danh tính | TLS được kiểm tra, xác thực admin/workload, chứng thực bên nhận, token đúng audience | Tắt xác thực chứng chỉ hoặc dùng token chung không giới hạn |
| Authorization | Role/attribute/resource-scope, mặc định từ chối, kiểm tra từng hành động | Tin rằng “đã vào mạng nội bộ” nghĩa là được quyền sửa |
| API input | Schema, allowlist trường, giới hạn body, validation, idempotency | Chấp nhận payload tùy ý hoặc mass assignment trường quyền |
| Rate/resource | Quota và concurrency theo principal/action, request deadline, max inflight, request size | Chỉ giới hạn lượt gọi mà không giới hạn thao tác đắt tiền |
| Vận hành | Inventory endpoint, tắt chức năng thử nghiệm không cần thiết, cập nhật bản vá | Giữ endpoint debug/admin cũ mở và không giám sát |

Đường quản trị cần có **nguồn truy cập hợp lệ được xác định trước**; trong môi trường hybrid, nơi đi qua VPN, bastion, private connectivity hoặc proxy quản trị, cần kiểm tra cả quyền từ các đường thay thế, cơ chế break-glass và kết nối của automation.

### 5.1. Giới hạn thao tác có chi phí cao

Các thao tác như liệt kê toàn bộ object, xem lịch sử sự kiện lớn, thay đổi hàng nghìn tài nguyên, áp cấu hình cluster-wide hoặc tạo số lượng lớn workload có chi phí cao. Nên giới hạn:

- Kích thước manifest, số object trong batch và số thao tác đồng thời.
- Thời gian đánh giá policy/admission, số webhook gọi, số lần retry.
- Số request từ một principal và tổng request toàn control plane.
- Khối lượng sự kiện/watch và tài nguyên lưu trạng thái.
- Số lượng thao tác ảnh hưởng nhiều vùng/tenant; có thể cần workflow phê duyệt và rollout theo giai đoạn.

**Rate limiting không thay phân quyền**. Một tài khoản có thể gọi ít request nhưng mỗi request có quyền thay đổi lớn; phân quyền ở cấp hành động và tài nguyên vẫn là kiểm soát thiết yếu.

## 6. Quản lý cấu hình và thay đổi an toàn

Rất nhiều sự cố availability đến từ **thay đổi hợp lệ nhưng sai nội dung**: nhầm namespace, sửa routing toàn vùng, đổi policy khiến service không lấy được secret hoặc tạo vòng lặp restart.

Một quy trình thay đổi an toàn thường có:

1. **Nguồn cấu hình có thẩm quyền:** manifest hoặc desired state được quản lý bằng version; xác định ai được sửa và cách đồng bộ.
2. **Validation:** kiểm tra cú pháp, schema, quyền, dependency, khả năng tương thích và tác động đến tài nguyên.
3. **Review và approval theo rủi ro:** những thay đổi IAM, network, KMS, admission và điều phối diện rộng cần đánh giá nghiêm hơn thay đổi không nhạy cảm.
4. **Rollout theo từng phần:** canary hoặc giới hạn phạm vi khi có thể; xác nhận metric và error budget trước khi mở rộng.
5. **Rollback hoặc roll forward:** lưu phiên bản cấu hình tốt đã biết, thao tác khôi phục có giới hạn quyền và được diễn tập.
6. **Audit:** ai thay đổi gì, tại phiên bản nào, triển khai ở đâu, từ pipeline nào và kết quả ra sao.

### 6.1. GitOps và CI/CD không tự an toàn

GitOps có thể giúp tái lập trạng thái mong muốn và truy vết thay đổi, nhưng nếu ai cũng có quyền sửa repository hoặc cấu hình controller, kẻ tấn công vẫn có đường điều khiển rộng. Thiết kế cần bảo vệ đồng thời:

- Branch/review rules, danh tính committer, token truy cập source và quyền sửa file policy.
- Workflow chạy trên pull request từ nguồn không tin cậy; không cấp production secret hoặc cloud role cho bước build không đáng tin.
- Image/artifact provenance, registry quyền ghi và cách chọn image digest/tag.
- Danh tính GitOps controller, namespace được phép đồng bộ và đường tạo tài nguyên đặc quyền.
- Thông tin nhạy cảm trong manifest, log pipeline và artifact; không đưa secret thuần vào commit.

**Một PR được merge hợp lệ không phải bằng chứng rằng mọi thay đổi đều có thể an toàn khi áp ngay**. Validation độc lập và rollout có kiểm soát vẫn cần thiết.

### 6.2. Admission control: điểm chặn mạnh nhưng cũng có thể gây gián đoạn

Trong hệ thống điều phối, admission webhook/policy có thể chặn workload không tuân thủ cấu hình bảo mật. Nhưng webhook chậm hoặc lỗi có thể làm tắc toàn bộ thao tác tạo/sửa tài nguyên nếu mọi request phụ thuộc nó.

Khi thiết kế:

- Giới hạn **phạm vi áp dụng** theo resource, operation, namespace và loại yêu cầu; tránh chặn chính workload dùng để khôi phục admission khi không cần.
- Đặt timeout hữu hạn, scale và theo dõi latency của webhook, bảo vệ tài nguyên backend.
- Chọn **fail closed** cho các thay đổi nhạy cảm cần bắt buộc kiểm tra; chỉ cho phép fail open trong phạm vi rủi ro thấp nếu được policy phê duyệt và có kiểm soát bổ sung.
- Có cách sửa/rollback policy được phân quyền và kiểm chứng khi webhook không khả dụng; log rõ trường hợp policy không đánh giá được.
- Kiểm thử thứ tự áp webhook, cập nhật/rollback version, compatibility và tình huống bootstrap/khôi phục.

Không có một giá trị `failurePolicy` hoặc timeout phù hợp cho mọi webhook. Quyết định phải cân nhắc **tác động bảo mật khi bỏ qua** và **tác động availability khi chặn**, đồng thời giữ được đường khôi phục được quản trị an toàn.

## 7. Phòng vệ chiều sâu cho Kubernetes và hạ tầng điều phối

Các biện pháp cần được áp dụng theo đúng kiến trúc và quyền sở hữu giữa cloud provider với đội vận hành. Không giả định một môi trường managed Kubernetes cho phép can thiệp trực tiếp mọi thành phần control plane.

| Khu vực | Biện pháp cần đánh giá | Tác động đến availability |
|---|---|---|
| API server access | Private endpoint, danh tính và RBAC, TLS, audit, giới hạn request và nguồn gọi | Giảm khả năng bị dò/DoS, bảo vệ quyền thay đổi |
| etcd hoặc state store | TLS/mTLS, quyền truy cập tối thiểu, encryption at rest khi hỗ trợ, quorum, backup | Bảo vệ trạng thái mong muốn và khả năng phục hồi |
| Scheduler/controllers | Quyền workload riêng, health, resource reservation, HA | Ngăn một tiến trình lỗi làm mất khả năng điều phối |
| Admission/webhook | Timeout, availability, scope, phiên bản policy, đường rollback | Ngăn policy sai gây kẹt update/scale |
| Nodes/kubelet | Xác thực, authorization, network policy, cập nhật bản vá, hạn chế privilege | Giảm con đường từ workload xâm nhập tới điều khiển |
| CRD/controllers bên thứ ba | Review quyền cluster-wide, compatibility, resource quota, lifecycle | Giảm tác động của controller lỗi hoặc mã độc |
| Observability | Audit API, event, saturation, certificate expiry, lỗi quorum | Phát hiện sớm và hỗ trợ khôi phục |

Trong managed control plane, cần xác định **shared responsibility**: nhà cung cấp vận hành những thành phần nào, khách hàng vẫn chịu trách nhiệm về IAM, endpoint exposure, Kubernetes RBAC, admission, cấu hình mạng, backup dữ liệu và ứng dụng nào. Đừng mặc định “managed” nghĩa là đã đáp ứng mọi yêu cầu.

### 7.1. Bảo vệ kho trạng thái và khả năng khôi phục

Kho trạng thái control plane chứa thông tin về workload và cấu hình; trong một số hệ thống còn chứa secret hoặc tham chiếu đến secret. Cần:

- Xác thực và mã hóa kết nối giữa thành phần được phép; giới hạn quyền đọc/ghi trực tiếp vào state store.
- Phân tán thành phần có quorum phù hợp với miền lỗi; tránh đặt toàn bộ node quyết định vào một host hoặc một failure domain.
- Theo dõi latency và dung lượng state store, tốc độ ghi sự kiện, lỗi đồng bộ, tình trạng ổ đĩa và certificate.
- Có backup nhất quán, kiểm soát truy cập backup, mã hóa và cơ chế kiểm chứng khả năng restore.
- Tránh “sửa trực tiếp kho trạng thái” qua đường không được sản phẩm hỗ trợ; cập nhật qua API và quy trình được kiểm soát.

**Quorum không đơn giản là nhiều replica**: một cụm có ba node cùng nằm trong một vùng lỗi có thể vẫn mất toàn bộ khả năng bầu chọn khi vùng đó gặp sự cố. Ngược lại, phân tán quá xa với độ trễ mạng cao có thể làm giảm khả năng ghi ổn định. Kiến trúc phải dựa vào mô hình nhất quán và failure domain của sản phẩm cụ thể.

## 8. Thiết kế tính sẵn sàng: control plane hỏng thì data plane ra sao?

Đặt câu hỏi thực tế: **Nếu hệ thống điều khiển không thể truy cập trong 20 phút, những gì vẫn chạy và những gì dừng?**

| Hoạt động | Có thể tiếp tục nếu control plane hỏng? | Phụ thuộc cần đánh giá |
|---|---|---|
| Phục vụ request từ workload đang chạy | Thường có thể trong kiến trúc tách biệt | Không phụ thuộc API điều khiển ở mỗi request, route/certificate còn hợp lệ |
| Tạo Pod/VM mới, auto-scale | Thường bị ảnh hưởng | Scheduler, controller, cloud management API |
| Đổi cấu hình hoặc routing | Có thể bị gián đoạn | Config push, service discovery, mesh control |
| Khôi phục sau node chết | Có thể bị gián đoạn nghiêm trọng | Controller cần phát hiện và tái tạo workload |
| Đăng nhập hoặc kiểm tra quyền | Tùy mô hình | Nếu gọi IAM/PDP tập trung ở mọi request, data plane cũng có thể lỗi |
| Rollback bản triển khai xấu | Có thể bị cản trở | Quyền truy cập management API, registry, config store |
| Điều tra và ứng cứu | Có thể suy giảm | Audit/monitoring/incident tooling và đường quản trị dự phòng |

Một kiến trúc ổn định cần xác định **các phụ thuộc runtime thật** thay vì suy đoán rằng mất control plane thì data plane luôn còn hoạt động. Ví dụ, proxy dùng cấu hình đã cache có thể tiếp tục chuyển tiếp lưu lượng, nhưng proxy mới khởi động cần được cấp cấu hình lại; token hoặc certificate hết hạn cũng có thể làm đường dữ liệu ngừng hoạt động.

### 8.1. Tách đường điều khiển khỏi đường phục vụ

- Tránh cho request nghiệp vụ bình thường phải gọi API quản lý cluster để xác định mỗi lần xử lý nếu không thực sự cần.
- Dùng cấu hình đã xác thực và cache có kiểm soát, có phiên bản và thời hạn phù hợp với từng loại dữ liệu; không áp dụng cấu hình cũ vô thời hạn nếu ảnh hưởng bảo mật.
- Tách network, resource pool và quota cho lưu lượng người dùng và thao tác điều khiển. Không để request từ Internet chiếm hết connection/thread dành cho hệ thống quản trị.
- Dành năng lực tối thiểu cho health, rollback, cập nhật chính sách và phục hồi khi gần bão hòa; ngoại lệ phải có quyền và giám sát.
- Định nghĩa policy khi mất đường cập nhật cấu hình: điều kiện nào được tiếp tục chạy với trạng thái tốt đã biết, điều kiện nào phải dừng vì không thể xác minh quyền hoặc dữ liệu quan trọng.

### 8.2. Cân bằng fail closed và khả năng phục hồi

**Fail closed** nghĩa là không thực thi một thay đổi **chưa được cấp quyền hợp lệ** khi không thể xác minh. Nhưng “dừng toàn bộ data plane” mỗi khi control plane không hoạt động có thể tạo gián đoạn không cần thiết. Chia quyết định:

1. **Thay đổi control plane nhạy cảm** (IAM, khóa, policy, quyền cluster): từ chối khi không xác minh được quyền hoặc tính hợp lệ.
2. **Workload đã có cấu hình hợp lệ**: có thể tiếp tục xử lý theo trạng thái tốt đã biết và thời hạn được policy xác định nếu không cần kiểm tra điều kiện mới.
3. **Thao tác có rủi ro cao hoặc đòi quyết định mới**: không dựa vào cache quá hạn hoặc bypass kiểm tra chỉ để hoàn thành.
4. **Khôi phục khẩn cấp**: có đường cấp quyền đặc biệt được bảo vệ, audit và giới hạn thời gian, thay vì mở toàn quyền cho mọi user khi hệ thống identity lỗi.

Phải mô tả rõ **cơ sở quyết định, thời gian tối đa được dùng trạng thái cũ và cách quay lại đồng bộ** sau khi control plane phục hồi.

## 9. High availability và loại bỏ điểm lỗi đơn

Một control plane không thể đạt HA chỉ bằng việc nhân bản API frontend. Phải kiểm tra toàn bộ chuỗi phụ thuộc:

```mermaid
flowchart LR
    A["Admin / CI-CD"] --> B["Đường xác thực / IAM"]
    B --> C["Management entry point"]
    C --> D["API server replicas"]
    D --> E["State store / quorum"]
    D --> F["Admission / policy"]
    D --> G["Cloud APIs / provider"]
    D --> H["Audit / telemetry"]
```

Điểm lỗi đơn có thể nằm ở IAM, DNS, chứng chỉ, proxy quản trị, state store, webhook, dịch vụ KMS hoặc một pipeline dùng để khôi phục. Thiết kế cần:

- Phân phối replica/control components qua failure domain phù hợp với sản phẩm.
- Bảo vệ hoặc dự phòng đường vào quản trị; bảo đảm hệ thống khôi phục không phụ thuộc hoàn toàn thành phần đang lỗi.
- Kiểm tra dung lượng và độ ổn định của backend trạng thái, admission và IAM; không scale frontend nhanh hơn backend.
- Hạn chế phụ thuộc vòng: service A cần DNS B để khởi động, B lại cần một secret mà chỉ A cấp.
- Quản lý vòng đời chứng chỉ/khóa và cảnh báo hết hạn trước khi control plane mất kết nối.
- Có cơ chế nâng cấp/rollback được kiểm chứng theo compatibility giữa API, controller, state schema và các webhook.

### 9.1. RTO, RPO và phạm vi phục hồi

- **RTO (Recovery Time Objective):** mục tiêu thời gian khôi phục năng lực điều khiển.
- **RPO (Recovery Point Objective):** mức mất trạng thái/cấu hình có thể chấp nhận nếu phải khôi phục từ bản sao.

Hai mục tiêu phải gắn với **khả năng vận hành cụ thể**: “tạo workload mới”, “sửa routing”, “thu hồi credential bị lộ”, “khôi phục toàn cụm” có thể có mức ưu tiên khác nhau. Một hệ thống báo cáo RTO 30 phút nhưng không có cách đăng nhập admin khi IAM lỗi là chưa có kế hoạch phục hồi đáng tin.

## 10. Backup, restore và break-glass

### 10.1. Backup control plane phải dùng được

Backup hữu ích khi đáp ứng cả bốn yêu cầu:

1. **Đầy đủ:** lưu trạng thái cấu hình cần thiết, policy, định danh, khóa/phương án khôi phục khóa và thông tin phụ thuộc theo mô hình hệ thống. Không nhầm snapshot config với backup dữ liệu nghiệp vụ.
2. **Nhất quán:** bản sao được tạo bằng cơ chế phù hợp sản phẩm, có khả năng đọc và phục hồi đúng phiên bản.
3. **Bảo vệ độc lập:** quyền xóa/sửa backup không được trao tràn lan cho tài khoản dùng hằng ngày; bản sao cần mã hóa, quyền hạn hẹp và chính sách bất biến/tách miền quản trị khi phù hợp.
4. **Thử restore:** có runbook, môi trường thử, người chịu trách nhiệm, thời gian đo thực tế và kiểm chứng hệ thống sau phục hồi.

Một backup tồn tại nhưng không khôi phục được certificate, khóa hoặc identity liên quan vẫn có thể khiến control plane không thể khởi động. Không thử khôi phục trực tiếp trên production chỉ để kiểm tra backup; dùng môi trường diễn tập được kiểm soát khi có thể.

### 10.2. Quyền khẩn cấp (*break-glass*)

Khi IAM/SSO, mạng quản trị hoặc hệ thống cấp quyền JIT lỗi, đội ứng cứu cần đường khôi phục đã được phê duyệt. Tài khoản break-glass là rủi ro đặc quyền cao, phải:

- Dùng đúng mục đích khẩn cấp, quản lý credential ngoài đường hạ tầng có thể đang hỏng, bảo vệ bằng cơ chế mạnh phù hợp.
- Giới hạn số người có thể kích hoạt, cơ chế xác nhận/danh sách người giữ, quyền và phạm vi khi áp dụng.
- Có audit hoặc biện pháp ghi nhận bổ sung trong trường hợp logging thông thường không sẵn sàng; đối soát sau sự cố.
- Thử định kỳ trong điều kiện kiểm soát; xoay/thu hồi credential sau sử dụng theo quy trình.
- Không dùng như tài khoản vận hành hằng ngày hoặc đường tránh approval thông thường.

Không tạo đường break-glass chỉ trên giấy: phải kiểm tra liệu quyền đó có thực sự hoạt động khi DNS, IdP hoặc API thông thường không sẵn sàng.

## 11. Giám sát hành vi điều khiển và khả năng phát hiện sự cố

Những tín hiệu quan trọng cần theo dõi:

| Nhóm | Tín hiệu | Ý nghĩa |
|---|---|---|
| API quản lý | Request rate, `401/403/429/5xx`, p95/p99 latency, inflight, request size | Dò quyền, quá tải, client lỗi hoặc suy giảm năng lực điều khiển |
| Xác thực/quyền | Login thất bại, MFA, role binding thay đổi, cấp quyền mới, impersonation | Leo thang đặc quyền hoặc truy cập bất thường |
| Config/deploy | Số lần thay policy, thay route, deploy thất bại, rollback, drift | Thay đổi nguy hiểm hoặc cấu hình sai |
| State store | Quorum, disk usage, write latency, leader changes, replication health | Nguy cơ mất nhất quán hoặc khả năng ghi trạng thái |
| Scheduler/controller | Queue depth, reconcile delay/error, restart, backlog | Không thể áp desired state và phục hồi workload |
| Admission/IAM phụ thuộc | Timeout, latency, error rate, certificate expiry | Một webhook hoặc IdP có thể làm gián đoạn thay đổi toàn hệ thống |
| Backup/khôi phục | Tuổi bản backup, job thất bại, thử restore, RTO/RPO thực đo | Khả năng phục hồi chưa được chứng minh |

**Audit nên tách tương đối khỏi quyền sửa thông thường**: người có quyền deploy không tự nhiên được tắt mọi log hay xóa bằng chứng về hành động của chính mình. Log nên ghi chủ thể, hành động, resource, kết quả, thời điểm, source, trace/correlation ID và policy version khi có; không ghi access token, private key, secret hoặc payload nhạy cảm không cần thiết.

### 11.1. Một số cảnh báo cần ưu tiên

- Cấp hoặc sử dụng quyền admin rộng bất thường, nhất là ngoài thời gian hoạt động hoặc từ nguồn truy cập lạ.
- Tạo/sửa role binding cho quyền cao, đổi KMS/secret policy, tắt logging, thay network policy phạm vi rộng.
- Tăng đột biến thao tác delete/patch hoặc chuỗi thao tác cấu hình lặp lại.
- API control plane chậm/lỗi tăng cùng lúc controller queue backlog tăng.
- Admission webhook liên tục timeout; certificate controller hoặc endpoint quản trị sắp hết hạn.
- Backup không thành công hoặc quá hạn so với mục tiêu phục hồi.

Tín hiệu phải được liên kết với lịch deploy và thay đổi có chủ đích để giảm cảnh báo giả, nhưng những thao tác đặc quyền cao vẫn cần audit dù có thay đổi đã lên kế hoạch.

## 12. Tình huống thực hành: một policy xấu làm kẹt cả cluster

**Bối cảnh:** đội nền tảng có một cụm Kubernetes phục vụ ba nhóm sản phẩm. Một admission webhook mới được triển khai để buộc mọi Pod có resource limit. Webhook chạy một replica, dùng chứng chỉ sắp hết hạn và được cấu hình chặn mọi tạo/sửa Pod nếu không trả lời. Cùng lúc, webhook cũng được chạy trên chính cluster đó.

Khi webhook chết:

1. Tạo Pod mới không thành công vì API server không nhận được phán quyết.
2. Workload đang chạy có thể tiếp tục xử lý request, nhưng Pod bị lỗi không tái tạo được.
3. Đội vận hành cố triển khai bản sửa webhook, nhưng chính thao tác tạo Pod phục hồi cũng bị webhook chặn.
4. Nếu API server/quota còn chịu thêm nhiều retry đồng loạt, sự cố bị khuếch đại.

**Vấn đề thiết kế** không nằm ở mục tiêu “bắt buộc resource limit”, mà ở **phạm vi chặn và phụ thuộc vòng phục hồi**.

### 12.1. Phương án thiết kế an toàn hơn

| Thành phần | Cải tiến |
|---|---|
| Phạm vi áp dụng | Chỉ match loại Pod/namespace/operation cần xét; cân nhắc miễn trừ có kiểm soát cho thành phần bootstrap/phục hồi |
| Availability webhook | Nhiều replica, phân tán qua failure domain thích hợp, resource reservation, PDB hoặc cơ chế HA tương ứng |
| Timeout và load | Deadline hữu hạn, benchmark latency, giới hạn requests và theo dõi saturation |
| Failure handling | Fail closed cho thay đổi nhạy cảm; phân tích riêng trường hợp rủi ro thấp để có phương án suy giảm đã phê duyệt |
| Quản trị policy | Version, kiểm tra trước triển khai, canary theo phạm vi, rollback độc lập |
| Identity/certificate | Theo dõi, tự động gia hạn có kiểm chứng, quyền truy cập tối thiểu |
| Recovery | Có runbook dùng danh tính khẩn cấp được kiểm soát, khôi phục webhook/policy mà không cần chính webhook đang lỗi |

Các biện pháp miễn trừ không được cho phép bất kỳ workload tùy ý nào tự gắn nhãn “recovery” để vượt policy. Quyền dùng đường khôi phục phải dựa trên principal/namespace hoặc cơ chế kiểm soát đáng tin và có audit.

### 12.2. Câu hỏi review kiến trúc

1. Ai có quyền thay admission webhook và policy? Một service account trong CI có thể vô hiệu hóa toàn bộ chính sách không?
2. Những thao tác nào tiếp tục hoạt động nếu webhook hoặc API server lỗi? Các thao tác phục hồi quan trọng có bị chặn không?
3. Dung lượng webhook và state store có đủ khi hàng trăm Pod cùng khởi động lại?
4. Certificate/webhook CA được quản lý, cảnh báo và khôi phục thế nào?
5. Có thể rollback khi GitOps controller hoặc IdP thông thường không khả dụng không?
6. Audit ghi nhận việc thay policy, dùng break-glass, thao tác khôi phục và kiểm tra trạng thái sau sự cố thế nào?

## 13. Bộ kiểm thử và diễn tập

| Ca kiểm thử | Kịch bản | Kết quả cần đạt |
|---|---|---|
| Quyền tối thiểu | Service account chỉ xem Pod thử tạo Deployment/đọc Secret | Bị từ chối; không có quyền gián tiếp dẫn tới leo thang |
| Truy cập từ ngoài | Client Internet gọi management API không qua đường quản trị được phép | Không truy cập được hoặc bị chặn bởi xác thực và network policy |
| Credential lộ | Token CI bị thử dùng để sửa cluster production ngoài phạm vi | Bị từ chối; có khả năng thu hồi và audit |
| Role binding rộng | Thay đổi yêu cầu quyền admin toàn cụm | Bị kiểm soát bởi review/policy và theo dõi rõ |
| Flood API | Nhiều lời gọi list/watch hoặc tạo object cùng lúc | Rate/quota/resource limit bảo vệ latency và state store |
| Rollout xấu | Triển khai manifest/policy sai gây lỗi Pod | Phát hiện sớm, giới hạn phạm vi, rollback được |
| Admission down | Webhook timeout/không hoạt động | Thao tác được phân loại theo policy, không chặn vĩnh viễn đường khôi phục đã thiết kế |
| Control plane down | API server không sẵn sàng trong thời gian giả lập | Workload đã có được xử lý theo chính sách; biết những chức năng điều khiển nào suy giảm |
| State store quorum | Mất một failure domain phù hợp mô hình HA | Không mất trạng thái ngoài RPO, khôi phục theo kế hoạch |
| Backup lỗi | Backup quá hạn hoặc không đọc được | Cảnh báo và không coi RPO đã đạt |
| Restore thử | Khôi phục môi trường cô lập từ bản sao | Control plane và credential liên quan vận hành được, RTO/RPO đo thực tế |
| IAM/SSO down | Đường xác thực thông thường không hoạt động | Break-glass được kích hoạt theo quy trình được bảo vệ |
| Audit bị can thiệp | Người có quyền deploy cố tắt/xóa lịch sử thao tác | Không thể bỏ dấu vết tùy ý; có tín hiệu cảnh báo |
| Certificate hết hạn | Chứng chỉ thành phần điều khiển hết hạn trong diễn tập | Cảnh báo sớm, có quy trình thay và phục hồi được |
| Multi-tenant | Tenant A tạo workload/quota quá lớn | Tenant B và khả năng quản trị nền tảng giữ năng lực theo thiết kế |

**Mục đích thử nghiệm:** chứng minh kiến trúc có thể **ngăn thay đổi trái phép, chịu tải điều khiển và phục hồi có kiểm soát**. Không kết luận đạt HA chỉ từ việc thấy một replica đã khởi động lại.

## 14. Checklist trước khi triển khai

- [ ] Đã liệt kê mọi hệ thống có khả năng điều khiển IAM, hạ tầng, cấu hình, routing, workload, khóa và backup.
- [ ] Có sơ đồ ranh giới tin cậy và đường quản trị của con người, pipeline, controller, service nội bộ.
- [ ] Management API không phơi rộng, có xác thực mạnh, TLS, giới hạn nguồn gọi và quyền theo tài nguyên.
- [ ] Danh tính cá nhân/workload tách biệt, quyền ít nhất, giới hạn theo môi trường/tenant/hành động; kiểm tra đường leo thang gián tiếp.
- [ ] Quyền thay đổi nhạy cảm có review, audit, JIT hoặc phân tách nhiệm vụ theo rủi ro.
- [ ] CI/CD, GitOps, artifact registry, secret và policy được bảo vệ khỏi nguồn thay đổi không đáng tin.
- [ ] Cấu hình được version, kiểm tra trước áp dụng, rollout theo giai đoạn, có rollback.
- [ ] Admission và policy engine có scope, timeout, HA và đường phục hồi phù hợp; không có phụ thuộc vòng không thể tháo gỡ.
- [ ] Control plane có resource reservation, rate limit, queue/concurrency cap và metric saturation.
- [ ] Đã phân tích điều gì tiếp tục chạy khi control plane, IAM, state store hoặc KMS không khả dụng.
- [ ] Có kiến trúc HA theo failure domain thực tế, bảo vệ quorum/state store, backup và thử restore.
- [ ] Có RTO/RPO cụ thể cho các thao tác điều khiển quan trọng và kết quả diễn tập đo được.
- [ ] Có break-glass giới hạn, lưu giữ an toàn, audit và diễn tập.
- [ ] Có giám sát thao tác đặc quyền, thay policy/routing, lỗi điều phối, certificate expiry và thất bại backup.
- [ ] Có kiểm thử quyền, quá tải, rollout xấu, dependency lỗi, khôi phục và hành vi data plane khi mất control plane.

## Ghi nhớ

**Control plane có quyền định hình toàn bộ hệ thống**, nên cả việc bị chiếm quyền lẫn bị mất khả năng hoạt động đều có thể dẫn đến gián đoạn lớn. Bảo vệ control plane cần đồng thời **thu hẹp đường quản trị, xác thực mạnh, hạn chế quyền, kiểm soát thay đổi, chống cạn kiệt tài nguyên và chuẩn bị khả năng khôi phục**. Thiết kế tốt giúp data plane tiếp tục phục vụ trong phạm vi an toàn khi đường điều khiển suy giảm, trong khi các thao tác thay đổi quan trọng vẫn được xác minh và kiểm toán. Đó là cách biến đặc quyền tối thiểu, mặc định an toàn và phòng vệ chiều sâu thành một hệ thống có thể chịu lỗi và phục hồi trước khi triển khai.
