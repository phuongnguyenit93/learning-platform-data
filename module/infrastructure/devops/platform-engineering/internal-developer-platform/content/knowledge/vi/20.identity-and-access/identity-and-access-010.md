# Kiểm toán quyết định cấp quyền và thao tác đặc quyền

## Quyền truy cập cần giải thích được từ lúc yêu cầu tới khi thực thi

Internal Developer Platform (IDP) cho phép lập trình viên tạo service, cấp tài nguyên, triển khai ứng dụng, truy cập môi trường và thực hiện nhiều thao tác vận hành. Những khả năng tự phục vụ này cần cơ chế xác thực và phân quyền để bảo đảm đúng người, đúng workload và đúng phạm vi được phép hành động. Khi một quyết định cấp quyền hoặc một thao tác đặc quyền xảy ra, tổ chức cần có bằng chứng đủ để trả lời ai đã yêu cầu, hệ thống dựa vào quy tắc nào, ai đã phê duyệt, quyền nào được cấp, thao tác nào thực sự được thực hiện và kết quả ra sao.

Kiểm toán danh tính và quyền truy cập (identity and access audit) ghi lại các quyết định xác thực, phân quyền, cấp hoặc thu hồi entitlement và những hành động có mức đặc quyền cao. Mục tiêu là hỗ trợ điều tra sự cố, phát hiện lạm dụng quyền, chứng minh việc tuân thủ chính sách và cải thiện mô hình kiểm soát truy cập.

Một bản ghi audit chỉ ghi “user được phép” hoặc “deployment thành công” thường chưa đủ. Cần biết request được đánh giá trong ngữ cảnh nào, policy version nào có hiệu lực, tài nguyên nào nằm trong phạm vi, quyền có thời hạn hay không và actor thực thi là con người hay workload identity. Với thao tác đặc quyền, cần liên kết quyết định cấp quyền với phiên làm việc và các hành động thực tế trong phiên đó.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, khả năng này kết nối service catalog, identity provider, policy engine, approval workflow, secret manager, deployment system và audit store. Nền tảng cung cấp một luồng tự phục vụ có thể quan sát và kiểm toán, đồng thời giúp đội sở hữu dịch vụ kiểm soát quyền của người dùng và workload.

## Phân biệt xác thực, phân quyền và kiểm toán

Ba khái niệm liên quan nhưng trả lời các câu hỏi khác nhau:

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Authentication | Chủ thể là ai và được xác thực bằng cách nào? | Người dùng đăng nhập qua OIDC; worker dùng workload identity |
| Authorization | Chủ thể có được phép thực hiện hành động trên tài nguyên trong ngữ cảnh này không? | Developer được tạo preview trong namespace của team |
| Audit | Quyết định và hành động đã diễn ra như thế nào, dựa trên bằng chứng nào? | Policy cho phép request; approval được ghi nhận; worker tạo resource |

Authentication thành công không có nghĩa mọi hành động đều được phép. Một developer có thể đăng nhập hợp lệ nhưng không có quyền đọc secret production. Tương tự, một request được policy cho phép không chứng minh thao tác đã thực sự thành công; cần kiểm tra sự kiện thực thi từ hệ thống đích.

Audit cũng không thay thế authorization. Việc ghi lại một hành động trái phép sau khi nó xảy ra không ngăn được thiệt hại. Hệ thống cần kiểm tra quyền trước hành động, thực thi giới hạn và ghi lại bằng chứng sau đó.

### Các chủ thể cần phân biệt

Một quyết định cấp quyền có thể liên quan tới nhiều vai trò:

- **Requester**: người hoặc workload khởi tạo yêu cầu.
- **Subject**: danh tính mà policy đánh giá quyền.
- **Beneficiary**: người, nhóm hoặc service nhận quyền hoặc lợi ích từ thao tác.
- **Approver**: người có thẩm quyền phê duyệt nếu quy trình yêu cầu.
- **Policy decision point (PDP)**: thành phần đánh giá policy và đưa ra quyết định.
- **Policy enforcement point (PEP)**: thành phần thực thi quyết định, cho phép hoặc từ chối hành động.
- **Executor**: danh tính thực sự gọi API hoặc thay đổi tài nguyên.
- **Resource owner**: nhóm chịu trách nhiệm về tài nguyên mục tiêu.

Trong trường hợp developer tự cấp quyền cho một workspace, requester và beneficiary có thể là cùng một người, còn executor là service account của Platform. Trong một workflow production, requester, approver và executor thường là các chủ thể khác nhau. Audit cần ghi đúng vai trò tại từng sự kiện, không gộp tất cả vào một trường actor.

## Những quyết định truy cập cần được ghi nhận

### Quyết định cho phép và từ chối

Mỗi lần policy engine đánh giá một hành động quan trọng, nên ghi nhận ít nhất:

- Subject đã được xác thực và issuer của danh tính.
- Action được yêu cầu.
- Resource hoặc phạm vi tài nguyên mục tiêu.
- Context có ảnh hưởng tới quyết định, chẳng hạn environment, tenant, thời gian hoặc mức độ xác thực.
- Policy ID và version được đánh giá.
- Decision: allow, deny hoặc indeterminate nếu không thể kết luận.
- Reason code hoặc rule liên quan.
- Request ID, correlation ID và thời điểm.
- PEP hoặc dịch vụ đã thực thi quyết định.

Ví dụ, cùng một developer có thể được phép restart workload trong development nhưng bị từ chối khi yêu cầu restart production. Quyết định phụ thuộc vào environment, role, service ownership, approval và policy version. Chỉ lưu subject cùng kết quả allow/deny sẽ không đủ để giải thích sự khác biệt.

### Quyết định cấp, thay đổi và thu hồi entitlement

Entitlement là quyền hoặc tập quyền được gán cho một chủ thể trong một phạm vi và thời hạn nhất định. Ví dụ:

- Thành viên team được quyền xem log của service thuộc nhóm.
- Maintainer được quyền triển khai lên staging.
- On-call engineer được quyền restart workload production trong thời gian trực.
- Pipeline identity được quyền publish artifact vào registry của một service.
- Một operator được cấp quyền break-glass trong thời gian xử lý incident.

Các sự kiện entitlement cần được ghi riêng:

- Request access.
- Approval hoặc rejection.
- Grant hoặc assignment.
- Change scope hoặc role.
- Renewal hoặc extension.
- Expiration.
- Revoke hoặc disable.
- Access review và certification result.

Không nên chỉ lưu trạng thái quyền hiện tại. Để điều tra một thao tác cũ, cần biết chủ thể đã có quyền nào tại thời điểm đó, ai cấp, căn cứ nào và khi nào quyền hết hiệu lực.

### Thao tác đặc quyền

Thao tác đặc quyền là hành động có thể ảnh hưởng lớn tới bảo mật, dữ liệu, tính sẵn sàng hoặc cấu hình dùng chung. Trong IDP, ví dụ có thể gồm:

- Thay đổi IAM policy, RBAC hoặc nhóm quyền.
- Đọc hoặc xoay secret production.
- Truy cập database production với quyền quản trị.
- Thay đổi network policy, firewall hoặc ingress.
- Xóa resource, namespace, database hoặc storage.
- Thực hiện production deployment, rollback hoặc thay đổi traffic.
- Sửa policy engine, audit configuration hoặc identity mapping.
- Dùng quyền quản trị cluster hoặc cloud account.

Danh sách thao tác đặc quyền cần được định nghĩa theo hệ thống và mức ảnh hưởng. Không phải mọi thao tác của administrator đều giống nhau; đọc trạng thái cluster và thay đổi cluster-wide role có mức rủi ro khác biệt.

## Mô hình dữ liệu cho access decision audit

### Một decision event cần có ngữ cảnh

Ví dụ cấu trúc một quyết định authorization:

~~~json
{
  "eventId": "evt-authz-7192",
  "eventType": "authorization.decision",
  "occurredAt": "2026-12-01T04:15:22Z",
  "requestId": "req-8821",
  "correlationId": "corr-1a91",
  "subject": {
    "type": "human",
    "issuer": "https://identity.example.com",
    "id": "user-1842"
  },
  "action": "deployment.restart",
  "resource": {
    "type": "workload",
    "id": "orders-api",
    "serviceId": "svc-commerce-orders-api",
    "environment": "production"
  },
  "decision": "DENY",
  "policy": {
    "id": "production-operations",
    "version": "12",
    "ruleId": "require-active-oncall"
  },
  "reasonCode": "SUBJECT_NOT_ONCALL",
  "enforcementPoint": "platform-operations-api"
}
~~~

Đây là ví dụ minh họa. Schema thực tế cần thống nhất tên trường và bảo vệ dữ liệu nhạy cảm. Không ghi access token, password hoặc toàn bộ request payload nếu chỉ cần một số thuộc tính để giải thích quyết định.

### Lưu policy version và dữ liệu quyết định

Policy có thể thay đổi theo thời gian. Nếu chỉ lưu policy ID, sau này không thể biết nội dung quy tắc nào đã được áp dụng. Nên lưu policy version, rule ID hoặc hash của policy bundle, cùng các input quan trọng đã được đánh giá.

Không nhất thiết sao chép toàn bộ policy vào mọi event. Có thể lưu một reference bất biến tới policy bundle và snapshot context có giới hạn. Reference phải còn truy xuất được trong thời hạn audit.

Với policy dựa trên thuộc tính, nên ghi các thuộc tính thực sự ảnh hưởng tới quyết định, chẳng hạn:

- Nhóm hoặc role hiệu lực.
- Service owner và resource classification.
- Environment và tenant.
- Mức độ xác thực hoặc trạng thái MFA nếu policy dùng điều kiện này.
- Approval reference và trạng thái còn hiệu lực.
- Thời hạn entitlement.

Không nên ghi quá nhiều thông tin cá nhân không cần thiết. Nếu dữ liệu thuộc tính nhạy cảm, có thể lưu reference tới nguồn dữ liệu lịch sử hoặc giá trị đã được giảm thiểu.

### Allow, deny và indeterminate

Một policy evaluation có thể có ba kết quả khái niệm:

- **Allow**: điều kiện cho phép đã đạt.
- **Deny**: có quy tắc từ chối hoặc điều kiện bắt buộc không đạt.
- **Indeterminate**: không thể đưa ra quyết định đáng tin cậy, ví dụ policy service không khả dụng hoặc dữ liệu bắt buộc không thể xác minh.

Với thao tác nhạy cảm, fail-closed thường có nghĩa không tiếp tục khi không thể xác minh quyền. Không nên biến indeterminate thành allow chỉ để tăng tính sẵn sàng. Hệ thống có thể cung cấp quy trình khẩn cấp riêng, có giới hạn và audit chặt chẽ.

### Ghi cả quyết định lẫn kết quả thực thi

Authorization decision và execution result là hai event khác nhau:

1. Policy cho phép một subject thực hiện action.
2. PEP chấp nhận request và chuyển tới executor.
3. Executor gọi API hệ thống đích.
4. Hệ thống đích trả kết quả.
5. Platform xác minh trạng thái thực tế.

Một quyết định allow có thể được theo sau bởi lỗi mạng, timeout hoặc lỗi hệ thống đích. Ngược lại, nếu một thao tác thành công mà không có decision event hợp lệ, đây có thể là dấu hiệu bypass hoặc audit gap cần điều tra.

## Quy trình cấp quyền có thể kiểm toán

### Request access theo resource và action

Không nên yêu cầu quyền theo tên role chung mà không nêu mục đích. Một request tốt xác định:

- Subject hoặc beneficiary.
- Service, resource và environment.
- Action hoặc tập quyền cần thiết.
- Lý do nghiệp vụ và thời hạn.
- Ticket hoặc incident reference nếu phù hợp.
- Owner và approver theo policy.

Ví dụ, request “cho tôi quyền admin” quá rộng và khó review. Request “cho phép operator restart workload orders-api trong production trong 60 phút để xử lý incident INC-482” có phạm vi và thời hạn rõ hơn.

### Approval gắn với scope cụ thể

Approval cần liên kết với nội dung đã được xem xét. Nếu request thay đổi resource, action, environment hoặc thời hạn sau khi được duyệt, workflow cần đánh giá lại. Không nên tái sử dụng một approval chung cho một hành động khác.

Với quyền production, có thể yêu cầu:

- Approver khác requester.
- Resource owner hoặc on-call lead xác nhận.
- Một hoặc nhiều approver theo mức độ rủi ro.
- Lý do và ticket reference bắt buộc.
- Thời hạn ngắn và tự động hết hạn.
- Revalidation ngay trước khi thực thi.

### Cấp quyền tạm thời (Just-in-Time)

Just-in-Time (JIT) access cấp quyền gần thời điểm cần sử dụng và tự động hết hạn sau khoảng thời gian đã định. Cách này giảm quyền thường trực và giới hạn thời gian mà một credential có thể bị lạm dụng.

Một workflow JIT có thể gồm:

1. Người dùng xác thực và gửi access request.
2. Platform kiểm tra role hiện tại, resource owner và policy.
3. Approver xác nhận scope và thời hạn nếu cần.
4. Policy engine đánh giá điều kiện và ghi decision.
5. Entitlement tạm thời được tạo hoặc token có scope giới hạn được cấp.
6. Người dùng thực hiện thao tác qua PEP được kiểm soát.
7. Session kết thúc hoặc TTL hết hạn.
8. Quyền được thu hồi và audit record được hoàn thiện.

JIT không chỉ là thêm thời hạn vào role. Cần có cơ chế thực thi expiry, thu hồi token/session, giới hạn action và xác minh không còn credential cũ có hiệu lực.

### Quyền theo vai trò và thuộc tính

Role-Based Access Control (RBAC) gán quyền qua role như developer, maintainer, operator hoặc platform-admin. Attribute-Based Access Control (ABAC) đánh giá thuộc tính subject, resource và context, ví dụ owner, environment, service tier hoặc thời điểm.

Trong IDP, có thể kết hợp:

- RBAC để xác định nhóm hành động cơ bản.
- ABAC để giới hạn theo service, team, environment và resource classification.
- Policy gate để yêu cầu approval, MFA hoặc ticket đối với thao tác rủi ro.

Ví dụ, role operator cho phép restart workload nhưng policy chỉ cho phép restart production khi subject thuộc on-call team của service, incident đang mở và entitlement còn hiệu lực.

## Kiểm toán phiên làm việc đặc quyền

### Ghi nhận phiên và phạm vi quyền

Với quyền quản trị hoặc truy cập production, nên tạo một privileged session record liên kết:

- Session ID.
- Subject và issuer.
- Executor hoặc broker identity nếu có.
- Request và approval reference.
- Resource scope và action scope.
- Thời điểm bắt đầu, hết hạn và kết thúc.
- Authentication strength hoặc MFA result nếu policy yêu cầu.
- Client, source context và thiết bị theo mức cần thiết.
- Kết quả thu hồi và lý do kết thúc.

Session record giúp gom các thao tác phát sinh trong một lần elevation. Mỗi thao tác vẫn cần event riêng với action, resource, timestamp và kết quả.

### Ghi lại thao tác thực tế

Đối với thao tác đặc quyền, audit nên thu thập bằng chứng từ hệ thống thực thi, không chỉ dựa trên mô tả do người dùng nhập. Ví dụ:

- Kubernetes audit log cho API request và verb/resource.
- Cloud audit log cho IAM, network, storage hoặc database API.
- Database audit log cho DDL, privilege change và truy cập nhạy cảm.
- Secret manager audit cho read, rotate, revoke hoặc policy change.
- CI/CD deployment event cho promote, rollback và thay đổi pipeline.
- Platform event cho access grant, session start và session revoke.

Các nguồn cần được liên kết bằng request ID, session ID, principal, resource ID và timestamp. Nếu hệ thống đích không hỗ trợ truyền correlation ID, có thể dùng principal và cửa sổ thời gian cùng request reference để đối chiếu, nhưng cần ghi rõ mức độ chắc chắn của phép liên kết.

### Không lưu dữ liệu bí mật trong audit

Audit cần ghi rằng secret nào đã được đọc hoặc xoay, bởi principal nào, theo request nào và kết quả ra sao. Không ghi giá trị secret, private key, access token hoặc nội dung credential vào event.

Với command hoặc query đặc quyền, cần cân nhắc dữ liệu có thể chứa password, customer data hoặc nội dung nhạy cảm. Có thể lưu loại thao tác, object, statement fingerprint hoặc metadata đã được lọc thay vì lưu toàn bộ nội dung. Quy tắc cần phù hợp với khả năng điều tra và yêu cầu quyền riêng tư.

### Ghi nhận thao tác thất bại và bị từ chối

Các lần deny, failed elevation và thao tác bị hệ thống đích từ chối cũng có giá trị bảo mật. Chúng có thể chỉ ra:

- Người dùng đang thử truy cập ngoài phạm vi.
- Role hoặc policy được cấu hình sai.
- Credential hết hạn hoặc bị thu hồi.
- Một workload đang dùng identity không đúng.
- Có hành vi dò tìm quyền hoặc lạm dụng API.

Không nên chỉ audit hành động thành công. Tuy nhiên, cần phân biệt lỗi người dùng, lỗi hệ thống và hành vi đáng ngờ để tránh tạo cảnh báo quá mức.

## Break-glass access cho tình huống khẩn cấp

### Khi nào cần break-glass?

Break-glass là cơ chế truy cập khẩn cấp khi quy trình thông thường không thể đáp ứng tình huống có tác động lớn, ví dụ identity provider hoặc approval service đang gặp sự cố trong khi production cần được phục hồi.

Break-glass không nên trở thành lối tắt thường ngày để tránh approval. Nó cần có điều kiện kích hoạt, quyền giới hạn, thời hạn ngắn và review sau sự kiện.

### Guardrail cho tài khoản hoặc session khẩn cấp

Một cơ chế break-glass có thể yêu cầu:

- Danh tính được bảo vệ và xác thực mạnh.
- Credential được lưu trong vault có kiểm soát.
- Lý do, incident ID và phạm vi hành động bắt buộc.
- Alert ngay khi quyền khẩn cấp được kích hoạt.
- Quyền chỉ cấp cho resource và action cần thiết.
- TTL ngắn, tự động thu hồi hoặc yêu cầu gia hạn có kiểm soát.
- Ghi log đầy đủ từ identity provider, broker và hệ thống đích.
- Review độc lập sau khi kết thúc.
- Kiểm tra định kỳ tài khoản và quy trình khẩn cấp.

Nếu hệ thống cấp quyền trung tâm không khả dụng, cơ chế khẩn cấp cần được thiết kế trước và kiểm thử. Không nên dựa vào một mật khẩu admin dùng chung được lưu trong tài liệu.

### Post-incident review

Sau break-glass, người dùng cần ghi lại:

- Vì sao quy trình bình thường không khả dụng.
- Ai kích hoạt và ai thực hiện.
- Những resource và action đã được sử dụng.
- Thay đổi nào đã xảy ra.
- Quyền hoặc credential đã được thu hồi ra sao.
- Có cần xoay vòng secret hoặc kiểm tra dấu hiệu lạm dụng không.
- Hành động follow-up để giảm nhu cầu break-glass trong tương lai.

Review cần độc lập với người thực hiện khi mức rủi ro yêu cầu. Nếu không có thao tác nào được thực hiện, vẫn cần ghi nhận phiên đã mở và được đóng.

## Lưu trữ audit an toàn và chống sửa đổi

### Tách quyền ghi, đọc và quản trị

Audit store là một tài sản bảo mật. Nếu cùng một principal có thể tạo, sửa và xóa event, bằng chứng có thể bị thay đổi sau khi sự cố xảy ra.

Nên phân tách:

- Quyền tạo event từ collector hoặc service identity.
- Quyền truy vấn của security, audit và service owner.
- Quyền quản trị retention và archive.
- Quyền quản trị hạ tầng lưu trữ.
- Quyền quản lý khóa ký hoặc cơ chế integrity.

Ứng dụng nghiệp vụ không nên có quyền sửa event đã ghi. Người quản trị storage cũng không nên có thể âm thầm xóa audit mà không tạo một dấu vết độc lập.

### Append-only và tamper evidence

Có thể dùng storage append-only, object lock, retention lock, hash chain, chữ ký hoặc checkpoint được lưu tách biệt tùy yêu cầu. Mỗi event có thể mang event ID duy nhất, sequence hoặc hash liên kết tới event trước.

Hash chain giúp phát hiện việc sửa đổi hoặc bỏ event khi chuỗi được đối chiếu với checkpoint đáng tin cậy. Tuy nhiên, nó không tự chứng minh event ban đầu là đúng. Nguồn danh tính, collector, quyền ghi và quy trình tạo event vẫn cần được bảo vệ.

Không nên tuyên bố audit “bất biến tuyệt đối” chỉ vì ứng dụng không có API delete. Cần xác định threat model, quyền quản trị, cơ chế backup, key protection và quy trình kiểm tra integrity.

### Thời gian và thứ tự sự kiện

Các hệ thống identity, policy, cloud và Kubernetes có thể ghi event ở nhiều nơi. Cần:

- Đồng bộ thời gian và lưu timestamp UTC.
- Phân biệt thời điểm sự kiện xảy ra với thời điểm ingest.
- Dùng event ID, request ID và session ID duy nhất.
- Ghi sequence hoặc causal reference khi cần xác định thứ tự.
- Theo dõi độ trễ và khoảng trống ingest.
- Phát hiện collector bị dừng hoặc nguồn audit không gửi dữ liệu.

Không nên chỉ dựa vào thứ tự dòng log khi các nguồn có đồng hồ lệch hoặc event đến muộn. Với thao tác quan trọng, nên đối chiếu event của Platform với audit log tại hệ thống đích.

### Retention và quyền riêng tư

Audit có thể chứa subject identifier, IP, thiết bị, resource name và metadata truy cập. Cần xác định mục đích thu thập, thời hạn lưu, quyền truy cập và quy trình xử lý yêu cầu xóa hoặc legal hold theo chính sách tổ chức.

Không lưu nhiều dữ liệu hơn mức cần thiết. Có thể dùng pseudonymous identifier cho một số báo cáo, nhưng phải giữ khả năng đối chiếu có kiểm soát khi điều tra hợp lệ. Audit log cũng cần được mã hóa khi truyền và khi lưu.

## Phát hiện dấu hiệu bất thường và rà soát quyền

### Các tín hiệu cần quan sát

Audit event có thể dùng để phát hiện:

- Một subject liên tục bị deny khi truy cập resource nhạy cảm.
- Quyền production được cấp ngoài giờ hoặc ngoài change window.
- Một entitlement tồn tại quá thời hạn.
- Một principal có quyền rộng hơn vai trò hoặc owner yêu cầu.
- Một workload identity gọi API ngoài service scope.
- Break-glass được kích hoạt thường xuyên hoặc không có incident reference.
- Một approver phê duyệt request do chính mình khởi tạo.
- Một service account không còn workload nhưng vẫn có quyền.
- Thao tác xóa hoặc thay đổi policy bởi principal bất thường.
- Audit source ngừng gửi event hoặc xuất hiện khoảng trống dữ liệu.

Một tín hiệu riêng lẻ không nhất thiết là hành vi độc hại. Alert cần kết hợp tần suất, mức nhạy cảm, context và baseline. Ví dụ, nhiều deny có thể do cấu hình Portal sai; nhưng nhiều deny tới secret production từ một workload lạ cần điều tra.

### Access review định kỳ

Access review kiểm tra quyền hiện có còn cần thiết và phù hợp với trách nhiệm hay không. Có thể rà soát:

- Thành viên nhóm và role.
- Entitlement production và quyền quản trị.
- Service account, workload identity và client credential.
- Quyền truy cập database, secret manager và registry.
- Quyền của contractor hoặc người đã chuyển nhóm.
- Quyền tạm thời chưa được thu hồi.
- Quyền break-glass và tài khoản khẩn cấp.

Kết quả review cần lưu reviewer, phạm vi, quyết định retain/revoke/change, lý do và thời điểm. Quyền không được xác nhận theo policy có thể bị thu hồi hoặc chuyển sang trạng thái cần review; không nên tự động giữ vô thời hạn vì không có phản hồi.

### Đo lường chất lượng kiểm soát

Một số chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| Privileged entitlement count | Số quyền đặc quyền đang hoạt động |
| Standing privilege ratio | Tỷ lệ quyền đặc quyền thường trực so với quyền JIT |
| JIT expiry compliance | Tỷ lệ entitlement JIT được thu hồi đúng hạn |
| Access review completion | Tỷ lệ quyền được review trong chu kỳ |
| Orphaned identity count | Số identity không còn owner hoặc workload hợp lệ |
| Authorization audit coverage | Tỷ lệ quyết định truy cập quan trọng có audit event |
| Privileged action traceability | Tỷ lệ thao tác đặc quyền liên kết được với request/session/actor |
| Break-glass frequency | Tần suất sử dụng quyền khẩn cấp |
| Revocation latency | Thời gian từ quyết định thu hồi tới khi quyền mất hiệu lực |
| Audit ingestion freshness | Độ trễ và độ đầy đủ của event audit |

Không nên tối ưu số lượng quyền đặc quyền bằng cách thu hồi quyền cần thiết cho vận hành khẩn cấp. Cần xem xét cả mức độ rủi ro, thời gian phục hồi, tỷ lệ false positive và khả năng hoàn thành công việc hợp lệ.

## Tích hợp audit vào Internal Developer Platform

### Service catalog làm nguồn ngữ cảnh

Service catalog cung cấp service ID, owner, system, tier, environment và dependency. Khi audit event có resource reference tới service, Portal có thể hiển thị đúng owner và mức criticality. Điều này giúp reviewer hiểu tại sao một thao tác trên service tier cao cần approval bổ sung.

Catalog không nên là nơi lưu credential hoặc bản sao không kiểm soát của quyền hiện tại. Nó mô tả ownership và metadata; identity provider, policy engine và entitlement store mới là nguồn có thẩm quyền cho danh tính và quyền.

### Policy engine và enforcement point

Policy engine đánh giá request, nhưng enforcement point phải bảo đảm quyết định được áp dụng trước khi gọi hệ thống đích. PEP cần ghi nhận policy decision reference, action, resource và kết quả thực thi.

Nếu request bị thay đổi sau khi policy evaluation, PEP cần đánh giá lại hoặc xác minh decision vẫn áp dụng cho payload hiện tại. Không nên dùng một allow decision cũ cho resource hoặc action khác.

### Kết nối với hệ thống đích

Platform nên thu thập audit từ những hệ thống thực sự thực thi thay đổi:

- Identity provider: login, MFA, token issuance và session revocation.
- Cloud provider: IAM, network, storage và resource operations.
- Kubernetes: API audit, RBAC và workload changes.
- Secret manager: secret read, rotate, policy update và revoke.
- Database: privilege changes và truy cập nhạy cảm.
- CI/CD: deploy, rollback, publish và pipeline permission changes.

Mỗi nguồn có schema và mức độ chi tiết khác nhau. Collector cần chuẩn hóa actor, action, target, timestamp và correlation reference mà vẫn giữ raw event gốc theo chính sách điều tra.

### Trang Access Audit trong Portal

Portal có thể cung cấp các góc nhìn:

- Access request: ai yêu cầu, phạm vi, trạng thái và approver.
- Entitlement: quyền nào đang hoạt động, owner, thời hạn và nguồn cấp.
- Authorization decisions: allow/deny, policy version và reason code.
- Privileged sessions: ai elevation, scope, thời lượng và thao tác trong session.
- Resource activity: thay đổi nào đã xảy ra trên service hoặc environment.
- Review queue: quyền sắp hết hạn, orphaned identity và access review cần xử lý.

Các trang cần phân quyền. Service owner có thể xem hoạt động liên quan service của mình; security/audit role có thể truy vấn phạm vi rộng hơn; người dùng không được tự sửa hoặc xóa audit event.

## Ví dụ xuyên suốt: cấp quyền restart workload production

Một kỹ sư on-call cần restart workload orders-api trong production để xử lý incident.

**1. Yêu cầu:** Kỹ sư đăng nhập qua identity provider và gửi request JIT cho action restart trên service orders-api, environment production, thời hạn 30 phút. Request liên kết incident INC-482.

**2. Đánh giá:** Platform xác thực subject, kiểm tra membership trong on-call rotation, service owner, incident reference và policy version. Policy yêu cầu approver độc lập vì đây là thao tác production.

**3. Phê duyệt:** On-call lead xem phạm vi và chấp thuận. Approval record lưu subject của approver, thời điểm, lý do, request ID và scope đã duyệt.

**4. Cấp entitlement:** Platform cấp quyền tạm thời cho action restart trên workload cụ thể. Entitlement gắn session ID và expiration time. Không cấp quyền admin toàn cluster.

**5. Thực thi:** Kỹ sư gọi Operations API. PEP xác minh entitlement còn hiệu lực, resource khớp scope và policy decision chưa bị thu hồi. Worker dùng workload identity có quyền hẹp gọi Kubernetes API.

**6. Ghi bằng chứng:** Platform ghi authorization decision, session start, operation request và kết quả. Kubernetes audit log xác nhận principal thực thi đã restart workload. Các event liên kết qua request ID, session ID và deployment/resource reference.

**7. Thu hồi:** Sau 30 phút hoặc khi session kết thúc, entitlement bị thu hồi. Platform xác minh token/session không còn quyền thực hiện action. Nếu kỹ sư cần tiếp tục, phải gửi request mới hoặc gia hạn theo policy.

**8. Review:** Audit view cho thấy ai yêu cầu, ai phê duyệt, policy nào cho phép, workload identity nào thực thi và kết quả ra sao. Incident review có thể đối chiếu thời điểm restart với health metrics.

Nếu policy service không khả dụng, request production không được tự động cho phép. Kỹ sư có thể dùng break-glass nếu điều kiện khẩn cấp được đáp ứng; phiên khẩn cấp sẽ tạo alert và yêu cầu post-incident review.

~~~mermaid
sequenceDiagram
    actor Eng as On-call engineer
    participant IDP as Identity Provider
    participant API as Platform Access API
    participant Policy as Policy Engine
    actor Lead as Approver
    participant PEP as Enforcement Point
    participant Worker as Operations Worker
    participant K8s as Kubernetes API
    participant Audit as Audit Store
    Eng->>IDP: Authenticate and MFA
    IDP-->>API: Verified subject
    Eng->>API: Request JIT restart access
    API->>Policy: Evaluate subject, action, resource and context
    Policy-->>API: Require approval
    API->>Lead: Approval request
    Lead-->>API: Approve scoped request
    API->>Policy: Revalidate approved request
    Policy-->>API: Allow for limited scope
    API->>Audit: Record decision and entitlement grant
    Eng->>PEP: Request restart
    PEP->>Policy: Verify active entitlement
    PEP->>Worker: Authorized operation
    Worker->>K8s: Restart workload using workload identity
    K8s-->>Worker: Operation result
    Worker->>Audit: Record execution evidence
    API->>Audit: Record session expiry and revocation
~~~

## Những sai lầm thường gặp

- **Chỉ audit login**: không biết người dùng đã làm gì sau khi đăng nhập. Hãy ghi cả authorization decision và execution event.
- **Chỉ lưu allow/deny**: thiếu context để giải thích quyết định. Hãy lưu subject, action, resource, policy version và reason code.
- **Không phân biệt requester với executor**: không xác định được ai yêu cầu và workload nào thực thi. Hãy lưu riêng từng vai trò.
- **Dùng role admin thường trực cho công việc định kỳ**: tăng thời gian và phạm vi rủi ro. Hãy ưu tiên JIT và least privilege.
- **Approval không gắn với scope**: một quyết định có thể bị tái sử dụng cho hành động khác. Hãy ràng buộc action, resource, environment và request version.
- **Không revalidate trước khi thực thi**: quyền hoặc context có thể đã thay đổi. Hãy kiểm tra entitlement và policy ngay tại enforcement point.
- **Chỉ ghi thao tác thành công**: bỏ sót deny và failed elevation có giá trị bảo mật. Hãy ghi cả kết quả thất bại.
- **Lưu token hoặc secret trong audit**: tạo thêm nơi rò rỉ credential. Hãy lưu identity reference và action metadata, không lưu giá trị bí mật.
- **Coi append-only là bất biến tuyệt đối**: tài khoản quản trị storage vẫn có thể tác động dữ liệu. Hãy tách quyền và bổ sung tamper evidence.
- **Không audit hệ thống đích**: Platform có thể ghi request nhưng không chứng minh API đích đã thực hiện. Hãy đối chiếu cloud/Kubernetes/database audit.
- **Không thu hồi JIT entitlement đúng hạn**: quyền tạm thời trở thành quyền thường trực. Hãy kiểm tra expiry và revocation latency.
- **Dùng break-glass như đường tắt**: làm mất ý nghĩa của approval thông thường. Hãy giới hạn, cảnh báo và review sau sự kiện.
- **Không rà soát orphaned identity**: service account cũ vẫn có thể truy cập tài nguyên. Hãy đối chiếu identity với service catalog và workload inventory.
- **Gán owner mặc định cho audit event không rõ nguồn**: che giấu lỗi mapping. Hãy đưa event vào hàng đợi cần điều tra.

## Checklist kiểm toán quyết định cấp quyền và thao tác đặc quyền

- [ ] Authentication, authorization và audit được phân biệt rõ.
- [ ] Subject có issuer và định danh ổn định.
- [ ] Requester, beneficiary, approver, PDP, PEP và executor được ghi riêng khi cần.
- [ ] Decision event có action, resource, context, policy version, result và reason code.
- [ ] Entitlement grant, change, renewal, expiry và revoke có audit riêng.
- [ ] Approval gắn với request version và scope cụ thể.
- [ ] Quyền đặc quyền được giới hạn theo resource, action và thời hạn.
- [ ] JIT access có expiry, revoke và kiểm tra hiệu lực thực tế.
- [ ] Privileged session liên kết với từng execution event.
- [ ] Deny, failed elevation và thao tác thất bại được ghi nhận.
- [ ] Audit từ hệ thống đích được đối chiếu với event của Platform.
- [ ] Secret, token và dữ liệu nhạy cảm không bị ghi vào audit payload.
- [ ] Audit store có phân tách quyền, retention và tamper evidence.
- [ ] Timestamp, event ID và correlation reference đủ để dựng lại trình tự.
- [ ] Break-glass có điều kiện kích hoạt, alert, TTL và post-incident review.
- [ ] Access review phát hiện quyền quá hạn, orphaned identity và standing privilege.
- [ ] Portal cung cấp truy vấn theo subject, service, environment, action và session.
- [ ] Có metric về audit coverage, JIT expiry, revocation và privileged action traceability.

Kiểm toán quyết định cấp quyền và thao tác đặc quyền giúp IDP chứng minh quyền được cấp đúng phạm vi và hành động thực tế được thực hiện bởi đúng danh tính. Khi policy decision, approval, entitlement, privileged session và audit từ hệ thống đích được liên kết, tổ chức có thể điều tra chính xác, giảm quyền thường trực và vận hành self-service với trách nhiệm rõ ràng.
