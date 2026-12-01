# Xác minh quyền tối thiểu cho người dùng, dịch vụ và công cụ vận hành

Một dịch vụ có thể đáp ứng SLO, có dashboard, backup và runbook đầy đủ nhưng vẫn chưa sẵn sàng production nếu quyền truy cập quá rộng hoặc không có người chịu trách nhiệm. Tài khoản quản trị dùng chung, service account có quyền owner, token không hết hạn và quyền truy cập production được cấp trực tiếp cho nhiều người đều làm tăng nguy cơ thao tác nhầm, lạm dụng hoặc xâm nhập lan rộng.

Trong phạm vi **DevOps Reliability Operations – Operational Readiness**, nhóm cần xác minh quyền tối thiểu cho ba nhóm danh tính: người dùng, workload/service và công cụ vận hành. Mỗi danh tính chỉ được phép thực hiện những hành động cần thiết cho nhiệm vụ được giao, trong phạm vi tài nguyên và thời gian phù hợp. Quyền phải có owner, nguồn phê duyệt, thời hạn hoặc chu kỳ rà soát, dấu vết audit và quy trình thu hồi đã được kiểm chứng.

## Nguyên tắc least privilege

Least privilege là nguyên tắc cấp cho một danh tính tập quyền nhỏ nhất đủ để hoàn thành nhiệm vụ hợp lệ. Quyền được giới hạn theo hành động, tài nguyên, môi trường, phạm vi dữ liệu và thời gian.

Ví dụ:

- Một kỹ sư trực có thể xem dashboard và log production nhưng không cần quyền sửa cấu hình database.
- Một service chỉ cần đọc một nhóm secret cụ thể, không cần quyền liệt kê hoặc tải toàn bộ secret trong project.
- Một pipeline triển khai chỉ cần cập nhật workload của một namespace, không cần cluster-admin.
- Một công cụ backup cần đọc dữ liệu và ghi backup vào storage đích, không cần quyền xóa bản backup cũ hoặc quản lý tài khoản người dùng.
- Một tài khoản hỗ trợ chỉ cần xem trạng thái đơn hàng, không cần truy cập thông tin thanh toán đầy đủ.

Least privilege không có nghĩa là mọi người đều không được cấp quyền cao. Một số nhiệm vụ khẩn cấp cần quyền đặc biệt. Tuy nhiên, quyền đó phải được cấp theo quy trình có kiểm soát, có lý do, có thời hạn và có thể truy vết.

### Các chiều cần giới hạn

Khi xem xét một quyền, đừng chỉ hỏi “ai có quyền?”. Hãy kiểm tra:

| Chiều | Câu hỏi xác minh | Ví dụ giới hạn |
|---|---|---|
| Danh tính | Chủ thể thực hiện là ai hoặc workload nào? | Tài khoản cá nhân, service identity riêng |
| Hành động | Được phép làm gì? | Read, list, create, update, delete, approve |
| Tài nguyên | Được thao tác trên đối tượng nào? | Một database, bucket hoặc namespace |
| Môi trường | Quyền áp dụng ở đâu? | Dev, staging, production |
| Phạm vi dữ liệu | Được xem hoặc thay đổi phần dữ liệu nào? | Một tenant, schema hoặc loại trường |
| Thời gian | Quyền tồn tại trong bao lâu? | Một phiên JIT 60 phút |
| Điều kiện | Khi nào quyền có hiệu lực? | MFA, thiết bị tin cậy, ticket đã duyệt |
| Ngữ cảnh | Từ đâu và qua công cụ nào? | VPN, bastion, workload identity |

Một quyền có thể có phạm vi nhỏ theo hành động nhưng vẫn quá rộng về tài nguyên. Ví dụ quyền read-only trên toàn bộ production có thể làm lộ dữ liệu nhạy cảm. Tương tự, quyền chỉ trên một bucket nhưng bao gồm delete và change policy có thể gây hậu quả lớn.

## Phân loại danh tính cần quản lý

### Danh tính con người

Danh tính con người gồm nhân viên, nhà thầu, nhân sự hỗ trợ, auditor và người dùng có quyền truy cập giao diện quản trị. Mỗi người nên dùng tài khoản riêng gắn với danh tính đã xác minh. Không dùng tài khoản dùng chung để nhiều người cùng thao tác, vì audit log sẽ không thể xác định ai đã thực hiện hành động.

Các kiểm soát cơ bản:

- Tài khoản cá nhân liên kết với identity provider của tổ chức.
- MFA cho quyền truy cập nhạy cảm và môi trường production.
- RBAC/ABAC theo vai trò, nhóm, nhiệm vụ và điều kiện.
- Quyền quản trị tách khỏi tài khoản dùng hằng ngày.
- Quyền production được cấp theo yêu cầu và có thời hạn khi phù hợp.
- Tài khoản nhân viên nghỉ việc hoặc chuyển vai trò được thu hồi/cập nhật kịp thời.
- Quyền của nhà thầu có owner nội bộ, phạm vi và ngày hết hạn.

Không nên cấp quyền production lâu dài chỉ vì một người thuộc team phát triển. Hãy xác định nhiệm vụ thực tế: xem log, thực hiện deploy, chạy migration, thay đổi network hay xử lý incident. Mỗi nhiệm vụ có thể cần một tập quyền khác nhau.

### Danh tính dịch vụ và workload

Service identity đại diện cho ứng dụng, worker, job, agent hoặc workload cần gọi API và truy cập tài nguyên. Mỗi workload nên có danh tính riêng hoặc danh tính được phân tách theo mức độ tin cậy, môi trường và nhiệm vụ.

Ví dụ, worker xử lý hóa đơn không nên dùng chung credential với API phục vụ người dùng nếu hai thành phần có quyền và rủi ro khác nhau. Nếu một workload bị xâm nhập, phạm vi quyền riêng giúp giới hạn khả năng di chuyển ngang.

Ưu tiên workload identity hoặc cơ chế cấp credential ngắn hạn do nền tảng quản lý thay cho key tĩnh lưu trong image, source code hoặc file cấu hình. Khi cần secret, chỉ cấp secret cụ thể mà workload cần và ghi nhận việc truy cập.

### Danh tính của công cụ vận hành

Công cụ vận hành có thể gồm:

- CI/CD runner và deployment controller.
- Infrastructure-as-code runner.
- Monitoring agent, log collector và tracing collector.
- Backup/restore agent.
- Database migration tool.
- Configuration management và remote execution agent.
- Secret manager, key management service và certificate automation.
- Incident automation hoặc chatbot có quyền thực thi hành động.

Các công cụ này thường có quyền rộng vì có thể thay đổi hạ tầng hoặc nhiều service. Cần tách danh tính theo chức năng và môi trường, giới hạn runner được phép nhận job production, kiểm soát ai có thể sửa pipeline và ghi audit cho từng lần thực thi.

Một công cụ có giao diện người dùng không tự động có nghĩa nó chỉ mang quyền của người đang đăng nhập. Kiểm tra cả quyền của integration, bot token, API key và service account nền mà công cụ sử dụng.

## Xây dựng ma trận quyền theo nhiệm vụ

Role-based access control (RBAC) gán quyền thông qua vai trò. Attribute-based access control (ABAC) quyết định quyền dựa trên thuộc tính như team, environment, resource tag, mức độ nhạy cảm, thời gian hoặc trạng thái phê duyệt.

RBAC giúp chuẩn hóa các nhiệm vụ phổ biến; ABAC bổ sung điều kiện và phạm vi chi tiết. Có thể kết hợp cả hai.

Ví dụ ma trận quyền:

| Vai trò/danh tính | Xem trạng thái | Xem log | Deploy | Sửa cấu hình | Xóa dữ liệu |
|---|---:|---:|---:|---:|---:|
| Product support | Có, theo tenant | Có giới hạn | Không | Không | Không |
| Developer | Có | Có theo service | Qua pipeline được duyệt | Không trực tiếp | Không |
| Release operator | Có | Có | Có theo release approval | Theo change được duyệt | Không |
| SRE on-call | Có | Có | Theo runbook/incident | JIT khi cần | Chỉ qua quy trình đặc biệt |
| Auditor | Có, read-only | Audit log theo phạm vi | Không | Không | Không |
| Backup workload | Đọc nguồn được chỉ định | Ghi log job | Không | Không | Không xóa retention |

Ma trận là ví dụ khởi đầu, không phải chính sách mặc định. Mỗi tổ chức cần xác định action cụ thể theo hệ thống, dữ liệu và phân tách nhiệm vụ. Không cấp quyền chỉ dựa trên chức danh nếu nhiệm vụ không yêu cầu.

### Phân tách nhiệm vụ

Một số hành động cần nhiều vai trò tham gia để giảm nguy cơ sai sót hoặc lạm dụng:

- Người tạo release không đồng thời tự phê duyệt production release trong mọi trường hợp.
- Người đề xuất thay đổi quyền không tự cấp quyền quản trị cho chính mình.
- Người thực hiện restore không tự xác nhận tính đúng đắn của dữ liệu nếu quy trình yêu cầu data owner độc lập.
- Người thay đổi retention hoặc xóa backup không nên đồng thời kiểm soát audit log của hành động đó.
- Người quản lý secret không nhất thiết được đọc nội dung secret nếu chỉ cần quản lý metadata và policy.

Separation of duties không nên tạo nút thắt khiến incident không thể xử lý. Với nhiệm vụ khẩn cấp, cần quy trình break-glass có audit và hậu kiểm độc lập.

## Kiểm soát quyền truy cập production

Production thường chứa dữ liệu thật và hỗ trợ hoạt động kinh doanh, vì vậy quyền truy cập cần được giới hạn chặt hơn các môi trường thấp.

Một mô hình phổ biến:

- Dev/staging cho phép nhóm phát triển thử nghiệm trong phạm vi đã định.
- Production read-only được cấp cho người cần điều tra, có kiểm soát dữ liệu nhạy cảm.
- Thay đổi production đi qua pipeline hoặc change process có audit.
- Quyền ghi trực tiếp chỉ cấp cho nhóm và nhiệm vụ được phê duyệt.
- Quyền quản trị đặc biệt dùng JIT hoặc break-glass.
- Truy cập từ xa đi qua identity-aware proxy, VPN hoặc bastion theo chính sách.

### Just-in-time access

JIT access cấp quyền trong khoảng thời gian ngắn cho một nhiệm vụ cụ thể. Quy trình thường gồm:

1. Người yêu cầu nêu lý do, tài nguyên, hành động và thời lượng cần thiết.
2. Hệ thống xác minh danh tính, MFA và điều kiện thiết bị/network.
3. Owner hoặc approver phù hợp phê duyệt.
4. Policy cấp role hoặc credential có thời hạn.
5. Hành động được ghi audit và gắn với ticket/incident.
6. Quyền tự hết hạn hoặc được thu hồi khi nhiệm vụ hoàn tất.
7. Người quản lý rà soát log và xác nhận kết quả.

JIT giúp giảm số tài khoản có quyền production thường trực. Thời lượng cấp cần đủ để hoàn thành nhiệm vụ nhưng không nên mặc định cả ngày hoặc vô thời hạn. Với thao tác kéo dài, người dùng cần gia hạn theo cùng quy trình thay vì giữ quyền không giới hạn.

### Break-glass access

Break-glass là quyền khẩn cấp dùng khi quy trình thông thường không đáp ứng được yêu cầu xử lý sự cố. Ví dụ, identity provider chính gặp lỗi khiến không thể dùng luồng JIT thông thường, hoặc cần khôi phục quyền truy cập để xử lý sự cố nghiêm trọng.

Một quy trình break-glass cần:

- Xác định tình huống được phép sử dụng và người có thẩm quyền.
- Tách credential khẩn cấp khỏi tài khoản dùng hằng ngày.
- Bảo vệ credential bằng vault, MFA hoặc cơ chế kiểm soát tương đương.
- Ghi nhận người sử dụng, lý do, thời điểm, tài nguyên và hành động.
- Phát cảnh báo ngay khi credential được dùng.
- Giới hạn thời gian và thu hồi/rotate credential sau sự kiện.
- Hậu kiểm độc lập và liên kết với incident record.

Không dùng break-glass như đường tắt thường xuyên để bỏ qua phê duyệt. Nếu phải dùng nhiều lần, đó là tín hiệu cho thấy quy trình truy cập bình thường hoặc khả năng phục hồi của identity platform cần được cải thiện.

## Quản lý service account và workload identity

Service account là một danh tính kỹ thuật; không nên coi nó như một tài khoản người dùng dùng chung. Mỗi account cần owner, mục đích, môi trường, tài nguyên được truy cập và cách thu hồi.

Thông tin tối thiểu cần quản lý:

- Tên và định danh duy nhất.
- Workload hoặc pipeline sở hữu.
- Team/service owner.
- Tài nguyên và API được phép truy cập.
- Quyền và điều kiện áp dụng.
- Credential type, thời hạn và rotation policy.
- Môi trường và phạm vi network.
- Ngày tạo, ngày rà soát và ngày hết hạn nếu phù hợp.
- Trạng thái đang dùng, deprecated hoặc revoked.

### Ưu tiên credential ngắn hạn

Credential ngắn hạn giảm khoảng thời gian một secret bị đánh cắp có thể được sử dụng. Tùy nền tảng, có thể dùng:

- Cloud workload identity hoặc instance role.
- Kubernetes service account token có audience và expiration phù hợp.
- OAuth client credentials với token TTL ngắn.
- Certificate được cấp tự động và có vòng đời giới hạn.
- Federated identity từ CI/CD đến cloud provider.

Không nên mount một cloud admin key vào mọi pod hoặc lưu token production trong repository. Nếu workload có thể lấy identity từ metadata service hoặc federation, hãy giới hạn trust relationship theo repository, branch, environment, namespace hoặc workload identity cụ thể.

### Nếu vẫn cần secret tĩnh

Một số hệ thống cũ hoặc dependency bên ngoài vẫn yêu cầu API key/password tĩnh. Khi đó:

- Lưu trong secret manager, không lưu trong source hoặc image.
- Cấp quyền đọc secret riêng cho workload.
- Không dùng chung secret giữa nhiều service nếu có thể tách.
- Đặt owner và ngày rotate.
- Theo dõi lần truy cập, export và thay đổi policy.
- Có quy trình rotate khi nghi ngờ lộ hoặc khi nhân sự/workload thay đổi.
- Xác minh secret cũ đã bị thu hồi sau khi chuyển đổi.

Rotation chỉ thành công khi credential cũ thực sự không còn được chấp nhận. Việc tạo key mới mà vẫn để key cũ hoạt động vô thời hạn không làm giảm rủi ro.

## Quyền của pipeline và công cụ triển khai

CI/CD có thể là một trong những danh tính có quyền mạnh nhất. Nếu pipeline bị sửa hoặc runner bị chiếm quyền, attacker có thể triển khai code, đọc secret hoặc thay đổi hạ tầng.

Các kiểm soát cần xem xét:

- Tách pipeline build, test, approval và deploy theo vai trò phù hợp.
- Dùng federated identity hoặc credential ngắn hạn cho cloud access.
- Chỉ runner tin cậy được chạy job có quyền production.
- Giới hạn repository, branch, tag và environment được phép yêu cầu credential.
- Bảo vệ pipeline definition, reusable workflow và action dependency.
- Yêu cầu approval cho environment nhạy cảm.
- Giới hạn quyền deployment theo namespace, project hoặc service.
- Không cấp cluster-admin hoặc subscription owner nếu nhiệm vụ chỉ cần deploy workload.
- Ghi log người khởi tạo, commit, artifact digest, approval và deployment target.

Với Infrastructure as Code, quyền của runner thường cần tạo hoặc cập nhật tài nguyên. Tách state theo môi trường và phạm vi quản lý giúp tránh một pipeline có thể sửa toàn bộ tổ chức. Cần kiểm soát quyền đọc state file vì state có thể chứa secret hoặc metadata nhạy cảm.

## Quyền truy cập trong Kubernetes và cloud

### Kubernetes RBAC

Kubernetes Role và RoleBinding có phạm vi namespace; ClusterRole và ClusterRoleBinding có thể cấp quyền trên toàn cluster. Dùng phạm vi nhỏ nhất phù hợp.

Ví dụ một Role chỉ cho phép đọc pod và xem log trong namespace:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: workload-observer
  namespace: orders
rules:
  - apiGroups: [""]
    resources: ["pods", "pods/log"]
    verbs: ["get", "list", "watch"]
~~~

Role này không cho phép tạo, sửa hoặc xóa workload. Nếu người dùng cần deploy, hãy dùng role riêng với các resource và verb cần thiết. Tránh cấp quyền wildcard cho apiGroups, resources hoặc verbs khi chưa có lý do rõ ràng.

Các điểm cần xác minh:

- Service account nào được gắn vào pod và workload nào sử dụng nó?
- Có token automount không cần thiết không?
- RoleBinding/ClusterRoleBinding nào cấp quyền qua group hoặc service account?
- Có binding đến system:masters, cluster-admin hoặc role tùy chỉnh quá rộng không?
- Namespace boundary có thực sự bảo vệ tài nguyên theo mô hình triển khai không?
- Admission policy có chặn workload dùng service account nhạy cảm không?

### Cloud IAM

Cloud IAM thường có role ở nhiều cấp: organization/account, folder/project/subscription, resource group và resource cụ thể. Quyền ở cấp cha có thể kế thừa xuống nhiều tài nguyên.

Khi rà soát, kiểm tra:

- Role binding trực tiếp và qua group.
- Policy inheritance và quyền từ organization-level.
- Wildcard action/resource.
- Quyền impersonation, pass-role, service account key creation hoặc role assignment.
- Quyền quản lý audit, logging, key và backup.
- Quyền cross-account/cross-project.
- Conditional access, MFA và session duration.

Các quyền cho phép tạo hoặc gán danh tính có thể nguy hiểm hơn một quyền đọc dữ liệu thông thường, vì chúng có thể giúp mở rộng quyền về sau. Cần đánh giá cả quyền trực tiếp và khả năng tự cấp quyền.

### Database và dữ liệu

Database role cần tách quyền đọc, ghi, schema migration, quản trị và backup. Một ứng dụng chỉ cần đọc một số bảng không nên dùng database superuser. Một migration job có thể cần quyền DDL trong cửa sổ triển khai nhưng không cần credential đó trong runtime của API.

Với dữ liệu nhạy cảm, xem xét row-level security, column masking, tenant scope và audit access. Read-only không đồng nghĩa rủi ro thấp nếu dữ liệu chứa thông tin cá nhân, bí mật kinh doanh hoặc dữ liệu xác thực.

## Vòng đời cấp, thay đổi và thu hồi quyền

Quyền cần được quản lý xuyên suốt vòng đời danh tính:

~~~text
Request
   |
   v
Owner and business justification
   |
   v
Approval and policy evaluation
   |
   v
Grant least-privilege access
   |
   v
Monitor and audit usage
   |
   v
Periodic recertification
   |
   +----> Still required? ---- Yes ---> Keep with scope review
   |                         |
   |                         No
   |                         v
   +---------------------- Revoke
                              |
                              v
                      Verify access removed
~~~

### Cấp quyền

Yêu cầu cấp quyền nên nêu người hoặc workload nhận quyền, nhiệm vụ, tài nguyên, hành động, môi trường, thời hạn và owner phê duyệt. Hệ thống nên cấp role có sẵn thay vì tạo policy tùy biến mới cho từng yêu cầu nếu role chuẩn đã đáp ứng.

### Thay đổi quyền

Khi nhân viên chuyển team, workload đổi nhiệm vụ hoặc service được tách, quyền cũ cần được đánh giá lại. Không chỉ thêm quyền mới rồi giữ toàn bộ quyền cũ. Cần kiểm tra quyền kế thừa qua group, role binding, pipeline và secret access.

### Thu hồi quyền

Khi nhân sự nghỉ việc, nhà thầu kết thúc hợp đồng, token bị lộ hoặc workload ngừng sử dụng:

- Disable hoặc revoke danh tính và session.
- Thu hồi token, key, certificate và refresh token.
- Xóa role binding, group membership và policy grant.
- Rotate secret dùng chung nếu không thể xác định phạm vi sử dụng.
- Thu hồi quyền của runner, webhook, integration và automation.
- Xác minh quyền đã mất bằng cách thử truy cập có kiểm soát hoặc kiểm tra policy evaluation.
- Lưu audit record và owner xác nhận.

Không nên chỉ xóa user khỏi một group nếu quyền còn được cấp trực tiếp hoặc qua một group khác. Cần kiểm tra effective permissions sau khi thu hồi.

## Rà soát quyền định kỳ và phát hiện quyền dư thừa

Access review hay recertification là quá trình owner xác nhận quyền đang tồn tại vẫn cần thiết. Chu kỳ review nên dựa trên mức độ nhạy cảm và rủi ro:

- Quyền quản trị production và security control: rà soát thường xuyên hơn.
- Quyền truy cập dữ liệu nhạy cảm: theo chu kỳ phù hợp với chính sách dữ liệu.
- Quyền nhà thầu và temporary access: kiểm tra ngày hết hạn và trạng thái hợp đồng.
- Service account và pipeline identity: rà soát khi thay đổi workload, team hoặc pipeline.
- Quyền ít sử dụng hoặc chưa từng sử dụng: điều tra và thu hồi nếu không có nhu cầu được xác nhận.

Các dấu hiệu quyền dư thừa:

- Tài khoản có role quản trị nhưng chỉ thực hiện đọc log.
- Service account được cấp quyền trên toàn project trong khi chỉ truy cập một bucket.
- Token không có expiration hoặc không có rotation owner.
- User thuộc nhiều group có quyền chồng lấn.
- Quyền trực tiếp tồn tại sau khi role qua group đã được thay thế.
- Tài khoản mồ côi không có owner hoặc workload đã bị xóa.
- Quyền production không được sử dụng trong thời gian dài nhưng vẫn tồn tại.
- Pipeline có thể sửa chính policy kiểm soát quyền của nó.

Không tự động xóa quyền chỉ vì không thấy sử dụng trong một khoảng thời gian ngắn. Một quyền break-glass hoặc restore có thể ít dùng nhưng cần thiết khi khẩn cấp. Hãy xác minh với owner và kiểm tra runbook trước khi thu hồi.

## Theo dõi và audit hành động có đặc quyền

Audit log cần ghi lại tối thiểu:

- Ai hoặc workload nào thực hiện hành động.
- Thời điểm và nguồn truy cập.
- Hành động, tài nguyên và môi trường.
- Kết quả thành công/thất bại.
- Role, policy hoặc credential context liên quan khi có thể.
- Ticket, change hoặc incident reference.

Đối với thao tác nhạy cảm như tạo credential, gán role quản trị, thay đổi audit policy, xóa backup hoặc sửa network access, cần có alert hoặc review phù hợp. Audit log nên được gửi đến nơi lưu trữ tách biệt với tài khoản có quyền thực hiện hành động, có retention và quyền xóa được kiểm soát.

Không ghi secret, private key, access token hoặc payload nhạy cảm vào audit log. Log cần đủ để điều tra nhưng không tạo thêm nguồn rò rỉ dữ liệu.

## Kiểm tra effective permission thay vì chỉ đọc policy

Một policy riêng lẻ có thể trông hẹp nhưng quyền thực tế được tổng hợp từ nhiều nguồn: group, inherited role, resource policy, organization policy, service account binding, token scope và quyền impersonation.

Để xác minh:

1. Xác định principal cụ thể.
2. Liệt kê các group, role và policy binding trực tiếp.
3. Kiểm tra quyền kế thừa từ project, folder, account hoặc organization.
4. Kiểm tra quyền thông qua service account impersonation hoặc role assumption.
5. Tính effective permission trên tài nguyên mục tiêu.
6. Thử hành động được phép và hành động phải bị từ chối trong môi trường kiểm thử.
7. Lưu kết quả policy evaluation hoặc access review.

Ví dụ, một user có thể không có quyền delete trực tiếp nhưng thuộc group được gán role Editor; hoặc pipeline chỉ có quyền deploy nhưng có thể impersonate một service account quản trị. Rà soát từng binding riêng sẽ bỏ sót quyền hiệu lực.

### Negative testing

Kiểm thử quyền cần chứng minh cả hành động được phép lẫn hành động bị từ chối. Ví dụ:

- Người xem log có thể đọc log service được giao nhưng không thể đọc secret.
- Pipeline orders có thể cập nhật workload namespace orders nhưng không thể thay đổi namespace payments.
- Backup workload có thể đọc nguồn và ghi vào backup destination nhưng không thể xóa retention lock.
- Support user có thể xem trạng thái đơn của tenant được phép nhưng không thể truy cập tenant khác.
- Developer không thể tự gán role production admin.

Negative test cần chạy bằng principal thực tế hoặc môi trường kiểm thử tương đương. Không dùng tài khoản admin để kiểm tra quyền của role thấp hơn vì kết quả sẽ không phản ánh policy thật.

## Ví dụ: xác minh quyền cho dịch vụ xử lý đơn hàng

Một hệ thống gồm orders-api, worker xử lý thanh toán, pipeline triển khai và nhóm SRE trực production. Nhóm xây dựng ma trận:

| Danh tính | Nhiệm vụ | Quyền tối thiểu | Giới hạn |
|---|---|---|---|
| Support agent | Tra cứu trạng thái đơn | Read order status | Chỉ tenant được phân công; ẩn dữ liệu thanh toán |
| Developer | Điều tra lỗi ứng dụng | Read logs/traces | Chỉ service orders; không đọc secret |
| Orders deploy pipeline | Triển khai API/worker | Update deployment và rollout status | Namespace orders; chỉ artifact digest đã duyệt |
| Payment worker | Gọi payment provider và cập nhật trạng thái | Đọc secret payment; ghi các bảng cần thiết | Chỉ workload identity của worker |
| SRE on-call | Ứng phó sự cố | Read production; JIT cho hành động ghi | Ticket/incident, MFA, thời hạn ngắn |
| Backup agent | Sao lưu dữ liệu | Read database backup interface; write backup object | Không có quyền xóa hoặc sửa retention |

Nhóm thực hiện các kiểm tra:

1. Support agent không thể xem đơn thuộc tenant khác.
2. Developer không thể đọc secret payment hoặc sửa deployment production trực tiếp.
3. Pipeline chỉ deploy image digest trong release catalog và không thể tạo IAM role.
4. Payment worker không thể truy cập database hoặc bucket của service khác.
5. SRE chỉ có quyền ghi trong phiên JIT đã phê duyệt; quyền tự hết hạn.
6. Backup agent ghi được backup nhưng không thể xóa object hoặc thay đổi retention policy.
7. Khi worker bị thu hồi identity, token cũ không còn gọi được payment provider.

Kết quả được lưu cùng role definition, policy evaluation, audit log và bằng chứng negative test. Nếu phát hiện pipeline có quyền quản trị toàn cluster, nhóm tạo action item để giới hạn role theo namespace trước khi ORR chấp nhận.

## Runbook khi phát hiện quyền quá rộng hoặc credential bị lộ

### Bước 1: Xác định danh tính và phạm vi

- Xác định user, service account, workload, token hoặc công cụ liên quan.
- Xác định quyền hiệu lực, tài nguyên có thể truy cập và môi trường.
- Kiểm tra thời điểm cấp quyền, owner, nguồn phê duyệt và lần sử dụng gần nhất.
- Tìm các hoạt động bất thường trong audit log.

### Bước 2: Giảm nguy cơ

Theo mức độ sự cố, có thể disable identity, revoke token, tạm dừng runner, thu hồi role binding hoặc giới hạn network. Cần cân nhắc tác động vận hành: thu hồi nhầm identity của backup hoặc control plane có thể làm gián đoạn phục hồi. Với credential nghi bị lộ, ưu tiên ngăn sử dụng tiếp và thực hiện rotation theo runbook.

### Bước 3: Xác minh phạm vi ảnh hưởng

- Xem các hành động đã thực hiện bằng identity đó.
- Kiểm tra secret, dữ liệu hoặc tài nguyên có thể đã bị đọc/sửa/xóa.
- Kiểm tra khả năng tạo identity mới, nâng quyền hoặc thay đổi audit.
- Xác định credential dùng chung và các workload phụ thuộc.
- Bảo toàn log và bằng chứng phục vụ điều tra.

### Bước 4: Khôi phục quyền an toàn

Tạo identity hoặc credential mới với phạm vi hẹp, cập nhật workload, xác minh hoạt động và thu hồi credential cũ. Không bật lại role rộng chỉ để khôi phục dịch vụ nhanh nếu chưa hiểu nguyên nhân. Nếu cần quyền khẩn cấp, sử dụng break-glass theo policy và ghi incident reference.

### Bước 5: Hậu kiểm và ngăn tái diễn

Ghi nhận thời gian phát hiện, thời gian thu hồi, phạm vi quyền, hành động đã xảy ra và kết quả đối soát. Cập nhật access review, pipeline policy, secret rotation, alert và runbook. Gán owner và thời hạn cho mọi quyền dư thừa còn lại.

## Bằng chứng cần có trong Operational Readiness Review

Người rà soát nên xác minh:

- Inventory danh tính con người, service/workload và công cụ vận hành có owner.
- Ma trận quyền theo nhiệm vụ, tài nguyên, môi trường và hành động.
- RBAC/ABAC policy và effective permission đã được đánh giá.
- Tài khoản dùng chung, role quản trị rộng và quyền wildcard đã được xử lý hoặc có ngoại lệ được phê duyệt.
- MFA và điều kiện truy cập production được bật theo chính sách.
- JIT/break-glass có approval, expiry, audit, alert và hậu kiểm.
- Service identity riêng, workload identity hoặc credential ngắn hạn được dùng khi phù hợp.
- Secret được lưu trong secret manager, có owner, rotation và revoke test.
- CI/CD runner và công cụ vận hành có quyền giới hạn theo project/namespace/service.
- Quyền backup, restore, key management và audit log được phân tách hợp lý.
- Access review có chu kỳ, owner, bằng chứng xác nhận và quy trình thu hồi.
- Offboarding và thay đổi vai trò được kiểm thử.
- Negative test chứng minh hành động ngoài phạm vi bị từ chối.
- Audit log được lưu tách biệt, có retention và không chứa secret.
- Runbook xử lý credential lộ hoặc quyền quá rộng có thể thực hiện được.
- Ngoại lệ còn lại có lý do, owner, thời hạn và người chấp nhận rủi ro.

Nếu không xác định được owner của một service account, không chứng minh được quyền hiệu lực hoặc không thể thu hồi credential cũ, đây là khoảng trống đáng kể về vận hành an toàn. ORR cần ghi rõ tác động và điều kiện phải hoàn tất trước khi bàn giao production.

## Những sai lầm thường gặp

- **Dùng tài khoản chung:** không xác định được người thực hiện hành động.
- **Cấp quyền theo chức danh:** quyền không phản ánh nhiệm vụ thực tế.
- **Dùng quyền admin cho workload:** một lỗ hổng ứng dụng có thể mở rộng thành kiểm soát toàn môi trường.
- **Dùng credential tĩnh lâu dài:** tăng thời gian khai thác khi secret bị lộ.
- **Không tách môi trường:** credential staging có thể truy cập production.
- **Chỉ kiểm tra policy trực tiếp:** bỏ sót quyền kế thừa, group hoặc impersonation.
- **Coi read-only là an toàn tuyệt đối:** dữ liệu nhạy cảm vẫn có thể bị trích xuất.
- **JIT không tự hết hạn:** quyền tạm thời trở thành quyền thường trực.
- **Break-glass không audit:** hành động khẩn cấp không thể hậu kiểm.
- **Pipeline tự cấp quyền cho mình:** một thay đổi pipeline có thể vượt qua kiểm soát.
- **Xóa user nhưng giữ token:** session hoặc credential cũ vẫn hoạt động.
- **Không thử negative permission:** chỉ chứng minh thao tác được phép, không chứng minh thao tác ngoài phạm vi bị chặn.
- **Không kiểm tra quyền xóa audit/backup:** bằng chứng hoặc dữ liệu phục hồi có thể bị phá hủy.

## Duy trì kiểm soát sau khi triển khai

Service owner chịu trách nhiệm về danh tính và quyền của ứng dụng; team lead xác nhận quyền của thành viên; IAM/security team duy trì identity provider, role catalog, MFA và access review; platform team quản lý workload identity, Kubernetes/cloud IAM và runner; SRE/operations duy trì JIT, break-glass, audit và runbook.

Rà soát quyền khi nhân sự thay đổi, workload được tách/gộp, pipeline đổi nguồn, service thêm dependency, dữ liệu chuyển mức nhạy cảm hoặc môi trường được mở rộng. Định kỳ kiểm tra account mồ côi, token lâu không rotate, role không sử dụng và quyền kế thừa. Sau mỗi incident về credential hoặc truy cập trái phép, rà soát lại effective permissions và kiểm tra xem cùng một mẫu quyền có tồn tại ở service khác không.

Xác minh quyền tối thiểu cho người dùng, dịch vụ và công cụ vận hành giúp giới hạn phạm vi sự cố và bảo đảm mỗi hành động production có danh tính, lý do và dấu vết rõ ràng. Khi quyền được cấp theo nhiệm vụ, có thời hạn phù hợp, được kiểm tra ở mức hiệu lực và có thể thu hồi, tổ chức có bằng chứng cụ thể để đánh giá mức sẵn sàng bảo mật trong Operational Readiness Review.
