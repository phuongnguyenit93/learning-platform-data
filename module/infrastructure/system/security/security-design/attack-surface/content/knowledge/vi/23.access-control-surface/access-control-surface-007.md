# Role assignment

Role assignment là quá trình liên kết một danh tính (user, group, workload, service account hoặc ứng dụng) với một role trong một phạm vi tài nguyên cụ thể để cấp tập quyền cần thiết. Role mô tả những hành động được phép; assignment xác định ai hoặc thành phần nào nhận các quyền đó, ở đâu, trong thời gian bao lâu và theo điều kiện nào. Một role được thiết kế tốt vẫn có thể tạo rủi ro nghiêm trọng nếu được gán cho sai principal, sai scope hoặc tồn tại lâu hơn nhu cầu.

Trong access-control attack surface, role assignment là điểm nối giữa identity, permission và resource. Một thay đổi nhỏ như thêm user vào group, gán role ở cấp subscription thay vì resource, bật kế thừa hoặc cấp role cho service account có thể mở rộng đáng kể blast radius. Kẻ tấn công thường tìm cách chiếm principal có role mạnh, lạm dụng quyền gán role, tạo assignment bền vững hoặc đi qua chuỗi quyền kế thừa để đạt privilege escalation.

Mục tiêu là xác định role có ý nghĩa rõ ràng, gán cho đúng principal và đúng scope, áp dụng least privilege, tách nhiệm vụ, giới hạn thời gian, kiểm soát phê duyệt và theo dõi thay đổi. Inventory cần liên kết principal, role, permission set, resource scope, assignment source, conditions, owner, approver, start/end time, justification và bằng chứng review.

## 1. Role assignment là gì?

Role assignment là một bản ghi hoặc quan hệ cấp quyền giữa principal và role trong một phạm vi. Một assignment thường trả lời:

- **Who:** principal nào nhận quyền?
- **What:** role nào được gán?
- **Where:** role có hiệu lực trên resource, project, namespace, account hay tenant nào?
- **When:** assignment bắt đầu và hết hạn khi nào?
- **Under what conditions:** có điều kiện như MFA, thiết bị, network, tag, approval hoặc session context không?
- **Why:** lý do nghiệp vụ và owner chịu trách nhiệm là ai?

Ví dụ, một kỹ sư có thể được gán role `DatabaseReadOnly` trên database staging trong thời gian dự án. Một deployment workload có thể nhận role `ArtifactPublisher` trên một registry cụ thể. Một operator có thể kích hoạt role quản trị trong thời gian xử lý incident qua quy trình just-in-time (JIT).

Role assignment không đồng nghĩa với đăng nhập hoặc authentication. Authentication xác minh principal; assignment và authorization quyết định principal đó được làm gì với resource.

## 2. Các thành phần của một role assignment

Một mô hình phổ biến gồm:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Principal/subject | Danh tính nhận quyền | User, group, workload identity |
| Role | Tên vai trò được gán | `Reader`, `Operator`, `BillingApprover` |
| Permission set | Các action mà role cho phép | Read, update, approve, deploy |
| Resource/scope | Nơi quyền có hiệu lực | Project, account, database, namespace |
| Condition | Điều kiện bổ sung | MFA, device posture, resource tag |
| Assignment source | Nơi tạo quan hệ | Direct, group, inherited, automation |
| Time boundary | Thời hạn | Permanent, start/end, JIT session |
| Governance | Lý do và kiểm soát | Ticket, approver, owner, review date |

Không phải nền tảng nào cũng lưu các trường này trong một object. Có hệ thống lưu role binding riêng, có hệ thống kế thừa từ group hoặc policy, có hệ thống dùng entitlement package. Inventory cần chuẩn hóa chúng thành một mô hình thống nhất mà vẫn giữ nguồn gốc assignment.

## 3. Role, permission và principal khác nhau thế nào?

Permission là hành động cụ thể trên resource, ví dụ đọc bản ghi, tạo user, đổi cấu hình hoặc xóa artifact. Role gom các permission có mục đích nghiệp vụ thành một đơn vị dễ quản lý. Principal là identity được xác thực và có thể nhận role.

Ví dụ:

- Permission: `orders.read`.
- Permission: `orders.refund`.
- Role: `OrderSupportReader` gồm `orders.read`.
- Role: `RefundOperator` gồm `orders.read` và `orders.refund` trong scope được phép.
- Principal: group `customer-support-tier-2`.

Không gán quyền trực tiếp theo tên chức danh nếu role thực tế không khớp nhiệm vụ. Chức danh “Engineer” hoặc “Admin” thường quá rộng để làm đơn vị authorization. Hãy mô tả role theo nhiệm vụ, dữ liệu, resource và rủi ro.

## 4. Role assignment trong mô hình RBAC

Role-Based Access Control (RBAC) gán permission vào role, sau đó gán role cho user hoặc group. Mô hình này giảm số lượng quan hệ permission trực tiếp và giúp access review theo chức năng.

Một mô hình đơn giản:

```mermaid
flowchart TD
    U[User / Workload] --> A[Role assignment]
    A --> R[Role]
    R --> P[Permissions]
    P --> S[Resource scope]
    G[Group membership] --> U
```

RBAC phù hợp khi nhiệm vụ tương đối ổn định và có thể mô tả bằng role. Tuy nhiên, role không tự giới hạn mọi ngữ cảnh. Một role `Editor` có thể cần chỉ áp dụng cho một project hoặc một loại dữ liệu; scope và condition vẫn rất quan trọng.

Rà soát:

- Role có tên và mục đích rõ ràng không?
- Permission trong role có đúng nhiệm vụ không?
- Có role trùng lặp hoặc gần như giống nhau không?
- Principal được gán trực tiếp hay thông qua group?
- Scope có nhỏ nhất có thể không?
- Có role chứa permission nhạy cảm ngoài dự kiến không?

## 5. ABAC và điều kiện trong role assignment

Attribute-Based Access Control (ABAC) dùng thuộc tính của principal, resource, action và environment để quyết định quyền. Role assignment có thể kết hợp ABAC condition, ví dụ chỉ cho phép role có hiệu lực khi principal thuộc team phù hợp, thiết bị đạt posture, resource mang tag đúng hoặc request đến từ network được phép.

Các thuộc tính có thể gồm:

- Principal: department, team, employment status, workload identity.
- Resource: owner, classification, environment, project tag.
- Action: read, write, approve, delete, administer.
- Environment: thời gian, location, network, device state, MFA context.

Condition phải được kiểm tra ở authorization point đáng tin cậy. Không dựa vào attribute do client tự gửi mà server không xác minh. Cần kiểm tra cách xử lý khi attribute thiếu, stale hoặc không thể tải; với quyền nhạy cảm, fail-closed thường phù hợp hơn.

## 6. Thiết kế role theo nhiệm vụ

Role nên phản ánh một nhóm nhiệm vụ có ranh giới rõ, thay vì gom nhiều quyền vì thuận tiện vận hành.

Nguyên tắc:

- Một role có mục đích và owner cụ thể.
- Tên role thể hiện chức năng và mức quyền.
- Permission được thêm dựa trên use case đã xác minh.
- Tách role đọc, vận hành, phê duyệt và quản trị.
- Không đưa quyền hiếm dùng vào role cơ bản.
- Role nhạy cảm cần owner, approval và review cadence.
- Có role riêng cho workload thay vì tái sử dụng role của con người.
- Loại bỏ role không còn consumer hoặc owner.

Ví dụ, `ReportViewer` chỉ đọc báo cáo; `ReportPublisher` phát hành báo cáo; `ReportAdmin` thay đổi nguồn dữ liệu và quyền truy cập. Không nên tạo một role `ReportManager` chứa cả ba nhóm quyền nếu người dùng thường chỉ cần một phần.

## 7. Role granularity và role explosion

Role quá rộng tạo overprivilege; role quá nhỏ khiến số lượng role tăng nhanh và assignment khó quản lý. Đây là bài toán cân bằng giữa least privilege và khả năng vận hành.

Đánh giá granularity theo:

- Khác biệt về nhiệm vụ và trách nhiệm.
- Mức độ nhạy cảm của permission.
- Phạm vi resource và blast radius.
- Số lượng consumer và tần suất thay đổi.
- Yêu cầu audit hoặc segregation of duties.
- Khả năng tái sử dụng role giữa các môi trường.

Nếu hai nhóm user có quyền gần giống nhưng khác một action nhạy cảm, cân nhắc tách role hoặc dùng condition. Nếu role chỉ khác tên nhưng có cùng permission/scope, hợp nhất có thể giảm độ phức tạp. Không tạo role mới chỉ để né một quy trình approval.

## 8. Scope và role inheritance

Nhiều hệ thống cho phép role được gán ở cấp cha và kế thừa xuống resource con. Ví dụ, quyền ở organization có thể ảnh hưởng project, folder, account hoặc resource bên dưới.

Rủi ro thường gặp:

- Gán role ở scope cao hơn nhu cầu.
- Không nhận ra assignment kế thừa từ group hoặc parent resource.
- Resource mới tự động nhận quyền rộng.
- Deny/exception ở scope con không hoạt động như người quản trị kỳ vọng.
- Di chuyển resource làm thay đổi effective access.

Mọi assignment cần ghi rõ scope chính xác. Khi review, tính effective permissions sau khi áp dụng inheritance, group membership, nested group, condition và deny policy. Không chỉ đọc danh sách direct assignment.

## 9. Direct assignment và group-based assignment

Direct assignment gán role thẳng cho một principal. Group-based assignment gán role cho group, sau đó user hoặc workload nhận quyền thông qua membership.

Group-based thường dễ quản trị và review theo team; direct assignment có thể cần cho trường hợp ngoại lệ hoặc workload riêng. Cả hai đều có rủi ro:

- Group có nested membership không được nhìn thấy đầy đủ.
- User rời team nhưng membership không bị thu hồi.
- Group owner có thể thêm thành viên để cấp quyền gián tiếp.
- Direct assignment bị bỏ quên sau khi dự án kết thúc.
- Một principal nhận cùng role qua nhiều đường khác nhau.

Inventory phải giữ assignment path: direct, group, nested group, inherited hay dynamic. Khi gỡ quyền, cần xác định mọi đường cấp role để tránh quyền vẫn tồn tại qua nguồn khác.

## 10. Role assignment cho human identity

Người dùng thường cần quyền theo team, nhiệm vụ, dự án và thời gian. Assignment phải theo lifecycle của nhân sự và thay đổi trách nhiệm.

Kiểm soát:

- Dùng identity cá nhân, không chia sẻ account quản trị.
- Đồng bộ lifecycle từ hệ thống nhân sự hoặc identity governance.
- Gán role theo group được quản lý và owner rõ ràng.
- Thu hồi hoặc điều chỉnh quyền khi chuyển team, nghỉ việc hoặc hết hợp đồng.
- Yêu cầu MFA/strong authentication cho role nhạy cảm.
- Hạn chế permanent privileged assignment.
- Tổ chức access review theo mức độ rủi ro.
- Giữ bằng chứng approval và business justification.

Không để quyền cũ tồn tại chỉ vì user vẫn còn trong directory. Role phải phản ánh nhiệm vụ hiện tại và resource còn cần truy cập.

## 11. Role assignment cho service account và workload

Service account, managed identity, Kubernetes service account và workload federation là principal không phải con người. Chúng thường chạy tự động và có thể hoạt động liên tục, vì vậy role quá rộng có thể tạo đường tấn công bền vững.

Nguyên tắc:

- Mỗi workload hoặc trust boundary có identity riêng.
- Không dùng personal user account cho automation.
- Không chia sẻ một service account giữa ứng dụng không liên quan.
- Gán role theo action/resource cụ thể mà workload cần.
- Ưu tiên short-lived credential và federation.
- Hạn chế quyền tạo role assignment cho workload.
- Có owner, purpose, deployment source và rotation/expiry.
- Thu hồi identity và assignment khi workload ngừng hoạt động.

Một workload cần đọc object storage không nên có quyền quản trị IAM, tạo credential hoặc gán role cho principal khác. Tách runtime role khỏi deployment/provisioning role.

## 12. Privileged role và administrative assignment

Privileged role có thể thay đổi identity, policy, network, key, audit hoặc resource quan trọng. Quyền này có blast radius cao và cần quy trình riêng.

Kiểm soát:

- Tách role quản trị identity, security, network, data và platform.
- Hạn chế số principal có quyền permanent.
- Yêu cầu MFA mạnh và device posture cho activation.
- Dùng JIT/PIM với thời hạn ngắn khi nền tảng hỗ trợ.
- Yêu cầu justification và approval độc lập.
- Ghi audit assignment, activation và thao tác thực tế.
- Alert khi role admin được gán hoặc kích hoạt ngoài quy trình.
- Có break-glass account được kiểm soát riêng.

Không dùng `Owner`, `Global Admin`, `Administrator` hoặc role tương đương làm role mặc định cho kỹ sư. Dùng role tác vụ hẹp và elevation chỉ khi thực sự cần.

## 13. Just-in-time (JIT) và Privileged Identity Management

JIT cấp quyền trong một khoảng thời gian ngắn theo nhu cầu đã phê duyệt. PIM hoặc cơ chế tương đương có thể cho phép user eligible kích hoạt role, thay vì giữ quyền active liên tục.

Một activation flow thường gồm:

1. User yêu cầu kích hoạt role và nêu lý do.
2. Hệ thống kiểm tra eligibility, MFA, device và condition.
3. Approver độc lập phê duyệt nếu policy yêu cầu.
4. Role được kích hoạt trong thời hạn đã định.
5. Hệ thống ghi audit và có thể giám sát session.
6. Quyền tự hết hạn và được xác nhận đã thu hồi.

Rà soát:

- Eligibility và active assignment có được phân biệt không?
- Thời lượng activation có giới hạn?
- Có thể gia hạn liên tục mà không review không?
- Approver có độc lập với requester không?
- Role activation có yêu cầu MFA lại không?
- Quyền có tự thu hồi khi session hết hạn không?

JIT giảm thời gian phơi nhiễm nhưng không làm role an toàn nếu permission quá rộng hoặc approval chỉ mang tính hình thức.

## 14. Segregation of duties (SoD)

Segregation of duties tách các nhiệm vụ có thể tạo xung đột lợi ích hoặc cho phép một người thực hiện toàn bộ chuỗi hành động nhạy cảm.

Ví dụ:

- Người tạo payment không đồng thời tự phê duyệt payment đó.
- Người phát hành artifact không tự thay đổi policy kiểm tra và ký.
- Người yêu cầu quyền admin không tự phê duyệt quyền của mình.
- Người quản trị IAM không tự xóa audit evidence.
- Người triển khai production không tự thay đổi approval gate.

SoD có thể được triển khai bằng role separation, workflow approval, dual control hoặc policy cấm combination. Xác định cả quyền trực tiếp lẫn quyền kết hợp qua nhiều role/group. Một user có thể không có role `PaymentApprover` trực tiếp nhưng vẫn có quyền đó qua nested group.

## 15. Role assignment request và approval workflow

Quy trình yêu cầu quyền nên thu thập đủ thông tin để người phê duyệt đánh giá nhu cầu và rủi ro.

Một request tốt có:

- Principal và manager/owner.
- Role, permission purpose và resource scope.
- Environment, data classification và business impact.
- Thời hạn hoặc điều kiện hết hạn.
- Ticket/project/incident liên quan.
- Justification và nhiệm vụ cụ thể.
- Approver có thẩm quyền và không xung đột SoD.
- Bằng chứng hoàn tất, ngày review tiếp theo.

Không chấp nhận request kiểu “cần quyền admin để làm việc”. Yêu cầu phải mô tả action, resource và thời gian. Với quyền nhạy cảm, approval cần độc lập và có thể kiểm tra lại.

## 16. Temporary, permanent và eligible assignment

Các trạng thái assignment khác nhau:

- **Permanent active:** quyền luôn có hiệu lực cho đến khi bị thu hồi.
- **Time-bound active:** quyền tự hết hạn vào thời điểm cụ thể.
- **Eligible:** principal có thể yêu cầu kích hoạt nhưng hiện chưa có quyền active.
- **JIT activation:** quyền được bật trong một session/thời gian ngắn.
- **Emergency/break-glass:** quyền khẩn cấp theo quy trình ngoại lệ.

Inventory và access review phải phân biệt các trạng thái này. Eligible assignment vẫn là một khả năng cấp quyền và cần kiểm soát; nó không tương đương với việc không có quyền.

Đối với assignment tạm thời, cần xác minh expiry thực sự được enforce bởi nền tảng hoặc automation đáng tin cậy. Tránh chỉ ghi ngày hết hạn trong ticket rồi trông chờ người quản trị nhớ thu hồi.

## 17. Role hierarchy và nested roles

Một số ứng dụng hoặc nền tảng cho phép role kế thừa role khác. Hierarchy giảm lặp permission nhưng có thể tạo quyền hiệu dụng khó thấy.

Rà soát:

- Role cha chứa những role con nào?
- Có vòng lặp hoặc chain kế thừa quá sâu không?
- Thêm permission vào role cha ảnh hưởng bao nhiêu principal?
- Role con có thể bị gán trực tiếp ngoài hierarchy không?
- Deny policy có ưu tiên hơn allow như mong đợi không?
- Có thể tính effective permission tự động không?

Thay đổi một role cha có thể mở rộng quyền cho hàng trăm user. Cần impact analysis và approval tương xứng trước khi sửa hierarchy. Tránh hierarchy phức tạp khiến reviewer không thể hiểu quyền cuối cùng.

## 18. Cloud IAM role assignment

Cloud IAM thường hỗ trợ role ở nhiều cấp như organization, folder, account/subscription, project, resource group và resource. Assignment ở scope cao có thể ảnh hưởng nhiều tài nguyên con.

Kiểm soát:

- Chọn scope nhỏ nhất đáp ứng nhu cầu.
- Ưu tiên predefined role được duy trì nếu phù hợp.
- Review custom role permission và wildcard action.
- Tách role quản lý resource khỏi role quản lý IAM.
- Hạn chế quyền `PassRole`, `AssumeRole`, impersonation hoặc tương đương.
- Kiểm tra policy inheritance và deny control.
- Theo dõi cross-account/cross-project trust.
- Dùng condition/resource tag khi policy engine hỗ trợ đáng tin cậy.

Không gán role ở cấp toàn organization để giải quyết một tác vụ trên một bucket hoặc một database. Cần hiểu semantics của từng cloud provider và cách scope inheritance được thực thi.

## 19. Kubernetes RBAC role assignment

Kubernetes dùng Role/ClusterRole để định nghĩa quyền và RoleBinding/ClusterRoleBinding để liên kết subject với role. Role thường có scope namespace; ClusterRole có thể áp dụng ở cấp cluster hoặc được bind trong namespace.

Ví dụ minh họa:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: reports-reader-binding
  namespace: reports
subjects:
  - kind: ServiceAccount
    name: reports-api
    namespace: reports
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: reports-reader
```

Rà soát:

- Subject có đúng user/group/service account không?
- Binding là namespace-scoped hay cluster-wide?
- Role có wildcard `*` cho verbs/resources không?
- Có quyền đọc Secret, tạo Pod, exec, impersonate hoặc bind/escalate role không?
- Service account token có được mount khi không cần không?
- Ai có quyền tạo RoleBinding/ClusterRoleBinding?
- Có role binding cũ sau khi workload bị xóa không?

Các quyền như `bind`, `escalate`, `impersonate`, tạo Pod trong namespace nhạy cảm hoặc đọc Secret có thể dẫn đến privilege escalation. Cần kiểm tra đường đi kết hợp, không chỉ từng verb riêng lẻ.

## 20. Application role assignment

Ứng dụng có thể lưu role trong database, group claim trong token hoặc policy service. Cần bảo đảm role claim đến từ issuer tin cậy và được kiểm tra ở server.

Kiểm soát:

- Không tin role do client tự gửi trong request body/header.
- Xác minh issuer, audience, signature và thời hạn của token.
- Kiểm tra assignment và scope ở server-side.
- Không chỉ ẩn nút UI để enforce authorization.
- Xử lý token cũ sau khi role bị thu hồi.
- Có cache invalidation hoặc short token lifetime phù hợp.
- Tách application admin khỏi platform admin.
- Ghi audit khi role được gán, thay đổi hoặc thu hồi.

Nếu ứng dụng dùng JWT role claim, thay đổi role trong database không nhất thiết có hiệu lực ngay cho token đã phát hành. Cần có cơ chế revocation, short TTL hoặc authorization lookup theo yêu cầu rủi ro.

## 21. Group membership và nested group

Group là cách phổ biến để phân phối role cho nhiều principal. Tuy nhiên, nested group và dynamic group có thể làm quyền hiệu dụng khó truy vết.

Rà soát:

- Ai có quyền thêm/xóa thành viên?
- Group có owner và purpose không?
- Có nested group nhiều tầng không?
- Dynamic membership dựa trên attribute nào?
- Attribute có được xác minh và cập nhật kịp thời không?
- Group membership có được đồng bộ từ HR/IdP đúng lifecycle không?
- Một user nhận role qua bao nhiêu group?
- Có group dùng cho nhiều môi trường hoặc tenant không?

Hạn chế nested group sâu và group không có owner. Khi review role, expand membership theo trạng thái thực tế và giữ đường dẫn cấp quyền để có thể thu hồi chính xác.

## 22. Cross-account, cross-tenant và federation assignment

Role assignment có thể cho phép principal từ account, organization hoặc tenant khác truy cập resource. Đây là trust relationship có rủi ro cao nếu subject hoặc condition quá rộng.

Kiểm soát:

- Chỉ định chính xác external tenant/account và principal.
- Giới hạn audience, subject, issuer và claims trong federation.
- Yêu cầu approval của resource owner.
- Không dùng wildcard principal hoặc wildcard subject khi không cần.
- Áp dụng condition theo repository, branch, workload, environment hoặc source identity.
- Review external trust định kỳ và khi đối tác thay đổi.
- Ghi rõ data boundary và trách nhiệm giữa hai tổ chức.
- Thu hồi trust khi hợp đồng hoặc integration kết thúc.

Federation giúp tránh credential dài hạn nhưng không tự động làm trust an toàn. Một trust policy chấp nhận mọi repository của một organization có thể cấp quyền cho workload không liên quan.

## 23. Role assignment cho CI/CD và automation

CI/CD pipeline thường cần quyền đọc source, publish artifact, deploy hoặc thay đổi hạ tầng. Nếu tất cả stage dùng một role mạnh, code chạy ở stage ít tin cậy có thể lạm dụng quyền production.

Thiết kế:

- Tách role cho build, test, publish, sign và deploy.
- Dùng identity federation và token ngắn hạn.
- Ràng buộc trust với repository, protected branch, workflow và environment.
- Hạn chế quyền ghi và quyền IAM của pull request job.
- Yêu cầu approval cho production deployment.
- Không để build identity tự cấp role mới cho chính nó.
- Audit role assumption, session duration và resource action.
- Thu hồi role khi pipeline/repository bị decommission.

Role assignment của pipeline phải dựa trên workflow identity đã xác minh, không chỉ tên service account hoặc tên job do contributor có thể sửa.

## 24. Role assignment change và privilege escalation

Một principal có thể đạt quyền cao hơn bằng cách gán role cho chính mình, thêm mình vào group, tạo credential cho identity khác hoặc sửa policy để mở rộng quyền.

Các quyền cần chú ý:

- Tạo/xóa role assignment.
- Sửa role definition hoặc permission set.
- Quản lý group membership.
- Impersonate/assume identity khác.
- Tạo service account hoặc credential.
- Sửa trust/federation policy.
- Thay đổi scope, condition hoặc inheritance.
- Tắt audit hoặc xóa bằng chứng.

Đánh giá attack path theo chuỗi quyền. Ví dụ, quyền tạo service account kết hợp với quyền gán role và quyền tạo key có thể tạo principal mới có quyền rộng. Không chỉ kiểm tra ai đang là admin; cần xác định ai có thể trở thành admin qua các quyền quản trị trung gian.

## 25. Deny policy, conflict và effective access

Một số hệ thống hỗ trợ explicit deny, permission boundary, session policy hoặc condition để giới hạn quyền được cấp từ role. Thứ tự ưu tiên giữa allow, deny và inheritance khác nhau theo nền tảng.

Rà soát:

- Deny có áp dụng ở scope cha/con như mong đợi không?
- Permission boundary có giới hạn role session không?
- Group/role inheritance có vượt qua condition không?
- Có policy conflict khiến quyền bị mở ngoài dự kiến?
- Default allow hoặc fallback có tồn tại không?
- Policy evaluation có được kiểm thử bằng test case?

Không giả định mọi hệ thống đều dùng quy tắc “deny overrides allow” giống nhau. Đọc semantics của authorization engine và xác minh effective permission qua công cụ mô phỏng hoặc test có phạm vi.

## 26. Access review và recertification

Access review xác nhận principal vẫn cần role và scope hiện tại. Tần suất review nên dựa trên mức độ nhạy cảm, privilege và thay đổi của tổ chức.

Review nên kiểm tra:

- Principal còn tồn tại và còn thuộc team/organization?
- Role có phù hợp nhiệm vụ hiện tại không?
- Scope có rộng hơn nhu cầu không?
- Assignment có direct, group, inherited hay eligible?
- Có role trùng hoặc quyền nhận qua nhiều đường không?
- Có justification và owner còn hiệu lực không?
- Assignment tạm thời đã hết hạn chưa?
- Có xung đột SoD hoặc external trust không?

Với role admin, signing, finance, production data và IAM, review nên thường xuyên hơn role đọc tài liệu thông thường. Kết quả phải có quyết định giữ, giảm, thu hồi hoặc yêu cầu giải trình và lưu evidence.

## 27. Joiner, mover, leaver và lifecycle automation

Role assignment phải thay đổi cùng lifecycle nhân sự và workload. Quy trình joiner/mover/leaver (JML) giúp gán quyền ban đầu, cập nhật khi chuyển nhiệm vụ và thu hồi khi rời tổ chức.

Thiết kế:

- Joiner: cấp role cơ bản theo team và vị trí đã xác minh.
- Mover: tính lại role theo nhiệm vụ mới, loại bỏ quyền cũ trước hoặc đồng thời cấp quyền mới theo policy.
- Leaver: disable identity, revoke session/token và gỡ assignment/group membership.
- Contractor: gắn sponsor, end date và review cadence.
- Workload decommission: xóa identity, federation trust, role và credential.

Không chỉ disable user mà để service token hoặc access key còn hiệu lực. Lifecycle phải bao phủ principal, group, role assignment, credential và session.

## 28. Break-glass và emergency access

Break-glass access là quyền khẩn cấp để khôi phục dịch vụ hoặc xử lý sự cố khi quy trình bình thường không khả dụng. Đây là ngoại lệ có rủi ro cao và cần kiểm soát riêng.

Yêu cầu:

- Số lượng emergency principal tối thiểu.
- Credential/identity được bảo vệ mạnh và lưu trữ theo quy trình an toàn.
- Activation có justification và thông báo tức thời.
- Có thời hạn, auto-expiry và kiểm tra sau sử dụng.
- Audit không thể bị chính principal đó xóa.
- Test định kỳ để bảo đảm hoạt động khi cần.
- Rotate credential sau khi dùng nếu có nguy cơ exposure.
- Review mọi action thực hiện trong emergency session.

Không dùng break-glass làm tài khoản admin thường ngày. Nếu được sử dụng, phải có post-incident review và xác nhận quyền đã trở về trạng thái bình thường.

## 29. Role assignment qua API và automation

Role assignment thường được tạo bằng console, API, CLI, IaC hoặc workflow. Automation giúp nhất quán nhưng có thể khuếch đại lỗi nếu template hoặc service identity quá quyền.

Kiểm soát:

- Chỉ cho phép API caller có quyền assignment cần thiết.
- Validate principal, role và scope trước khi ghi.
- Idempotency để tránh duplicate assignment.
- Có approval gate cho role nhạy cảm.
- Ghi actor, source, change ID và before/after.
- Hạn chế quyền delete/update assignment.
- Kiểm tra drift giữa desired state và runtime state.
- Có rollback và reconciliation khi API lỗi giữa chừng.

Không dùng một automation identity có quyền gán mọi role ở mọi scope nếu pipeline chỉ quản lý một ứng dụng. Tách quyền provisioning theo domain và resource boundary.

## 30. Policy-as-code và role assignment governance

Policy-as-code có thể chặn assignment vi phạm baseline trước khi triển khai hoặc phát hiện drift sau đó.

Ví dụ policy:

- Không gán role admin permanent cho user thông thường.
- Không cho workload nhận quyền quản trị IAM nếu không có exception.
- Không cho role nhạy cảm ở scope organization nếu nhu cầu chỉ là một resource.
- Mọi external principal phải có owner, expiry và approval.
- Assignment production phải có ticket/change reference.
- Role mới phải có permission review và owner.
- Không cho untrusted CI job assume production deploy role.
- Mọi assignment tạm thời phải có expiration được enforce.

Exception cần owner, lý do, phạm vi, compensating control, expiry và reviewer. Không biến policy thành danh sách allowlist vô thời hạn.

## 31. Logging, monitoring và alerting

Theo dõi cả thay đổi assignment và hành vi sử dụng quyền để phát hiện lạm dụng.

Sự kiện nên ghi:

- Principal, role, scope và action.
- Actor tạo, sửa hoặc xóa assignment.
- Assignment source: direct, group, inherited, federation hoặc automation.
- Approval/ticket và justification reference.
- Start/end time, activation và session ID.
- Thay đổi group membership hoặc role definition.
- Role assumption, impersonation và token issuance.
- Denied action, privilege escalation attempt và policy failure.
- Break-glass activation và post-use review.

Alert khi role admin được gán ngoài change window, assignment mở rộng scope, external principal được thêm, service account nhận quyền IAM, user tự nâng quyền hoặc audit logging bị thay đổi. Log cần bảo vệ integrity và retention; không để principal đang được giám sát tự xóa dấu vết.

## 32. Inventory cho role assignment

Inventory phải thể hiện quyền hiệu dụng và nguồn cấp quyền, không chỉ danh sách role trực tiếp.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Principal | ID, type, issuer, status | Xác định danh tính |
| Role | Role ID/name, version, owner | Xác định vai trò |
| Permission | Action/resource type, sensitive flag | Hiểu quyền |
| Scope | Tenant/account/project/namespace/resource | Xác định phạm vi |
| Assignment path | Direct/group/nested/inherited/federated | Truy nguồn cấp |
| Condition | Attribute, MFA, device, network, tag | Hiểu điều kiện |
| Time | Created, activated, expires, last used | Quản lý thời hạn |
| Governance | Request, justification, approver, ticket | Kiểm soát phê duyệt |
| Ownership | Principal owner, resource owner, role owner | Giao trách nhiệm |
| Lifecycle | Permanent/eligible/JIT/emergency | Xác định trạng thái |
| Effective access | Calculated permissions and conflicts | Đánh giá quyền thực tế |
| Evidence | Last review, audit reference, observed_at | Xác minh |

Ví dụ bản ghi:

```yaml
assignment_id: orders-report-reader-prod
principal:
  type: group
  id: grp-orders-analysts
  owner: orders-data-owner
role:
  name: ReportViewer
  version: 3
  permissions:
    - reports.read
scope:
  resource: orders-production-reports
  level: resource
assignment:
  source: group
  state: active
  start: approved-start-time
  expires: review-or-expiry-date
governance:
  request: access-request-reference
  approver: data-owner
  justification: read-operational-reports
review:
  last_review: recorded-in-evidence
  next_review: scheduled-date
```

Các giá trị chỉ minh họa. Không đưa credential hoặc token vào inventory. Với assignment qua group, lưu membership path hoặc reference để có thể tính principal thực tế nhận quyền.

## 33. Kiểm thử role assignment có phạm vi

Kiểm thử phải xác định identity, role, scope, resource và loại thao tác được phép. Dùng tenant/project thử nghiệm hoặc principal canary; không thử tự nâng quyền trên production ngoài phạm vi phê duyệt.

Kế hoạch nên ghi:

- Identity/principal và role nằm trong scope.
- Resource, tenant, account, project hoặc namespace liên quan.
- Assignment source: direct, group, inheritance, federation hay automation.
- Expected allow/deny action và scope boundary.
- Thao tác read-only hay assignment change trong môi trường thử nghiệm.
- Không gán role admin production hoặc truy cập dữ liệu ngoài scope.
- Giới hạn số lần request và thời gian.
- Điều kiện dừng, owner, rollback và contact.
- Audit reference và evidence cần lưu.

Các bước xác minh an toàn:

1. Đối chiếu role definition, owner và permission với inventory.
2. Tính effective access từ direct, group, nested group và inheritance.
3. Kiểm tra assignment có đúng principal, role, scope và condition không.
4. Xác minh user không thể tự gán role hoặc sửa membership ngoài quyền.
5. Kiểm tra deny policy, permission boundary và scope inheritance.
6. Thử access vào resource ngoài scope bằng principal canary để xác nhận bị từ chối.
7. Xác minh temporary/JIT assignment tự hết hạn và session bị thu hồi theo policy.
8. Kiểm tra SoD combination và approval independence.
9. Kiểm tra service account/CI identity không có quyền IAM thừa.
10. Xác minh audit ghi actor, assignment path, role, scope và result.
11. Sau khắc phục, lặp lại test và cập nhật inventory.

Không dùng quyền production thật để thử privilege escalation hoặc tự gán admin. Dùng môi trường sandbox, identity thử nghiệm và policy test có thể rollback.

## 34. Ứng phó khi role assignment bị lạm dụng

Khi phát hiện assignment bất thường, quyền tăng đột ngột hoặc principal bị compromise, cần xác định quyền hiệu dụng và mọi đường cấp quyền.

Quy trình:

1. Xác định principal, role, scope, assignment source và thời điểm thay đổi.
2. Bảo toàn identity audit, group membership history, API event và approval record.
3. Xác định actor tạo assignment và principal nào đã sử dụng quyền.
4. Disable/revoke assignment hoặc session theo runbook, cân nhắc tác động dịch vụ.
5. Thu hồi token, credential, federation trust hoặc session liên quan.
6. Kiểm tra role definition, group, nested membership, inheritance và policy change.
7. Xác định resource/data/action đã bị truy cập hoặc thay đổi.
8. Khôi phục role/scope đã được phê duyệt và kiểm tra effective access.
9. Kiểm tra persistence như service account mới, key, token hoặc automation job.
10. Rotate credential và xử lý resource nếu có dấu hiệu compromise.
11. Cập nhật inventory, alert, policy và access review.

Không chỉ xóa assignment bất thường nếu attacker vẫn có quyền tạo lại nó qua group management, role administration hoặc automation identity. Phải xử lý cả đường cấp quyền và session đã được phát hành.

## 35. Ưu tiên rủi ro và chỉ số quản lý

Ưu tiên dựa trên độ nhạy permission, scope, principal type, khả năng nâng quyền và thời gian assignment tồn tại.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Privilege | Role có thể quản trị IAM, key, network, data hoặc audit không? |
| Scope | Assignment ở resource hay organization/cluster level? |
| Principal | Human, workload, external identity hay shared account? |
| Path | Direct, nested group, inherited hay federation? |
| Duration | Permanent, eligible, JIT hay emergency? |
| Change control | Có owner, justification, approval và expiry không? |
| SoD | Có combination cho phép một principal kiểm soát toàn chuỗi không? |
| Escalation | Principal có thể tự gán role hoặc sửa trust policy không? |
| Effective access | Có quyền rộng do inheritance hoặc duplicate path không? |
| Evidence | Có audit và access review gần nhất không? |

Các trường hợp thường cần ưu tiên cao:

- Role admin permanent gán cho user hoặc group rộng.
- Assignment ở tenant/organization/cluster scope khi chỉ cần resource scope.
- Workload có quyền tạo role assignment hoặc impersonate identity.
- External federation trust chấp nhận subject quá rộng.
- Group owner có thể thêm thành viên vào group đặc quyền mà không approval.
- Temporary assignment không tự hết hạn.
- User có thể vừa tạo vừa phê duyệt quyền nhạy cảm.
- Role definition chứa wildcard action hoặc quyền đọc secret.
- Không thể tính effective access do nested group/inheritance phức tạp.

Chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Số principal có privileged role active | Theo dõi privileged footprint |
| Tỷ lệ privileged access dùng JIT/PIM | Đo giảm quyền thường trực |
| Tỷ lệ assignment có owner/justification/expiry | Đo governance coverage |
| Số assignment ở scope rộng hơn nhu cầu | Theo dõi over-scoping |
| Tỷ lệ access review hoàn tất đúng hạn | Đo recertification |
| Số orphan role/group và principal không owner | Phát hiện quyền mồ côi |
| Số external trust/assignment chưa review | Theo dõi external exposure |
| Số SoD conflict chưa xử lý | Đo xung đột nhiệm vụ |
| Thời gian revoke sau leaver hoặc incident | Đo lifecycle/containment |
| Số thay đổi assignment ngoài workflow | Phát hiện bypass |

Mỗi chỉ số cần định nghĩa phạm vi, mẫu số, nguồn dữ liệu và chu kỳ. Không dùng tổng số role làm thước đo an toàn; cần xem effective permission, scope, principal và assignment path.

## 36. Ví dụ thực hành: cấp quyền vận hành production có thời hạn

Một kỹ sư on-call cần khởi động lại một workload production và xem log của namespace `orders`. Nhóm hiện cấp role `ClusterAdmin` permanent cho toàn bộ nhóm vận hành để xử lý nhanh. Điều này cho phép mỗi thành viên đọc Secret, tạo RoleBinding và thay đổi workload ở mọi namespace.

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| `ClusterAdmin` permanent | Blast radius toàn cluster | Tách role theo nhiệm vụ |
| Cả nhóm nhận quyền như nhau | Không gắn với incident cụ thể | Gán role theo principal và ca trực |
| Có quyền đọc Secret và sửa RBAC | Có thể lấy credential và tự nâng quyền | Loại bỏ permission không cần |
| Không có expiry | Quyền tồn tại sau khi hết ca | JIT activation với thời hạn |
| Không có access review | Thành viên cũ vẫn giữ quyền | Đồng bộ lifecycle và recertification |

Nhóm tạo role `OrdersWorkloadOperator` chỉ cho phép thao tác cần thiết trong namespace `orders`, cùng role `OrdersLogReader` để đọc log. Kỹ sư đủ điều kiện yêu cầu kích hoạt qua PIM/JIT, cung cấp incident reference, thực hiện MFA và được approver độc lập phê duyệt. Assignment tự hết hạn, audit ghi lại activation và thao tác; quyền ClusterAdmin chỉ giữ cho break-glass có quy trình riêng. Kiểm thử sandbox xác nhận principal không thể đọc Secret, tạo RoleBinding hoặc thao tác trên namespace khác.

Ví dụ cho thấy role assignment cần gắn nhiệm vụ, scope và thời gian. Một role vận hành production không cần mặc định trở thành quyền quản trị toàn cluster.

## 37. Sai lầm thường gặp

- **Gán role theo chức danh chung:** quyền không phản ánh nhiệm vụ thực tế.
- **Dùng role admin làm role mặc định:** tạo overprivilege và blast radius lớn.
- **Chỉ kiểm tra direct assignment:** bỏ sót group, nested group và inheritance.
- **Không ghi scope:** role có thể áp dụng rộng hơn dự kiến.
- **Chia sẻ service account:** khó quy trách nhiệm và thu hồi chính xác.
- **Cấp role cho workload quá rộng:** code compromise có thể trở thành IAM compromise.
- **Không tách quyền tạo assignment và phê duyệt:** một người có thể tự nâng quyền.
- **Để assignment tạm thời không có expiry enforce:** quyền tồn tại vô thời hạn.
- **Tin rằng JIT tự động an toàn:** role permission và approval vẫn có thể quá rộng.
- **Không review role hierarchy:** thay đổi role cha mở rộng quyền ngoài dự kiến.
- **Không tính SoD qua nhiều group:** xung đột quyền bị che khuất.
- **Không xử lý token/session sau revoke:** quyền có thể tiếp tục được dùng trong thời gian còn hiệu lực.
- **Chỉ xóa assignment mà không sửa đường cấp quyền:** attacker có thể gán lại qua group/API.
- **Không audit role definition change:** quyền có thể tăng mà assignment không đổi.
- **Không inventory external federation:** principal bên ngoài có thể giữ quyền sau khi integration kết thúc.

## 38. Checklist quản lý role assignment

- [ ] Mỗi role có mục đích, owner và permission được review.
- [ ] Role được thiết kế theo nhiệm vụ, không chỉ theo chức danh.
- [ ] Principal, role, scope, condition và thời hạn được xác định rõ.
- [ ] Scope nhỏ nhất đáp ứng nhu cầu; inheritance được tính vào effective access.
- [ ] Direct, group, nested group, dynamic và federated assignment được inventory.
- [ ] Human identity gắn với lifecycle joiner/mover/leaver.
- [ ] Workload/service account có identity riêng và quyền tối thiểu.
- [ ] Privileged role được tách, hạn chế permanent và bảo vệ bằng MFA.
- [ ] JIT/PIM có justification, approval, thời hạn và auto-expiry.
- [ ] SoD conflict được xác định qua quyền kết hợp và group membership.
- [ ] Temporary/eligible/emergency assignment có trạng thái và quy trình riêng.
- [ ] Cloud IAM, Kubernetes RBAC và application role binding được kiểm tra theo semantics nền tảng.
- [ ] Cross-account/tenant federation có subject, audience, owner và expiry rõ.
- [ ] CI/CD role được tách theo build, publish, sign và deploy.
- [ ] Quyền tạo role assignment, sửa role và quản lý group được giới hạn.
- [ ] Deny policy, permission boundary và role hierarchy được kiểm thử.
- [ ] Access review hoàn tất theo mức rủi ro.
- [ ] Break-glass được bảo vệ, audit và review sau sử dụng.
- [ ] API/automation assignment có validation, approval, idempotency và audit.
- [ ] Policy-as-code chặn assignment vượt baseline và quản lý exception.
- [ ] Logging bao phủ assignment change, activation, role use và denied action.
- [ ] Incident response bao gồm revoke assignment, session, token và đường cấp quyền.
- [ ] Kiểm thử dùng sandbox/canary, không tự nâng quyền production ngoài scope.
- [ ] Inventory có owner, justification, review date, expiry và evidence.

Role assignment là cơ chế biến role và permission thành quyền thực tế của từng principal trên tài nguyên. Khi tổ chức kiểm soát principal, role definition, scope, inheritance, group membership, thời hạn, approval và effective access, quyền được cấp đúng nhiệm vụ và có thể truy vết, thu hồi trước khi trở thành đường leo thang đặc quyền.
