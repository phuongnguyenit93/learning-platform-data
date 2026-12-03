# Audit event và actor

Một hệ thống có thể từ chối yêu cầu trái phép và vẫn thất bại về mặt **accountability** nếu không trả lời được: *Ai đã yêu cầu? Danh tính nào thực thi? Tài nguyên nào bị tác động? Chính sách nào cho phép hoặc từ chối? Kết quả cuối cùng là gì? Có bằng chứng đáng tin cậy hay không?*

**Audit event** là bản ghi có cấu trúc về một hành động hoặc quyết định cần truy cứu trách nhiệm. **Actor** là chủ thể gắn với hành động đó; trong hệ thống phân tán, actor có thể gồm người khởi tạo, danh tính thực sự được xác thực, dịch vụ thực thi và quan hệ ủy quyền. Thiết kế audit đúng giúp điều tra sự cố, phát hiện lạm dụng đặc quyền, chứng minh thay đổi và tái dựng dòng sự kiện mà không phải dựa hoàn toàn vào log debug.

Trong module **Security Design – Secure Design Principles**, audit là một cơ chế của **phòng vệ chiều sâu**: nó bổ trợ cho đặc quyền tối thiểu, mặc định an toàn, ranh giới tin cậy và xử lý lỗi bảo vệ hệ thống. Audit **không thay thế** xác thực hay phân quyền và bản thân nó cũng phải được bảo vệ như một thành phần nhạy cảm.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt actor, authenticated principal, initiator, executor, subject, resource, action, outcome và audit event.
2. Xác định những sự kiện cần audit theo ảnh hưởng bảo mật và nghiệp vụ, thay vì ghi tất cả log vô điều kiện.
3. Thiết kế schema audit có khả năng liên kết sự kiện, thể hiện chuỗi ủy quyền và phân biệt ý định với kết quả thực tế.
4. Gắn actor vào sự kiện từ **ngữ cảnh danh tính đã xác minh**, tránh tin dữ liệu actor do client tự khai.
5. Xây dựng đường ghi audit bền vững qua transaction, outbox, queue, collector và kho lưu trữ có kiểm soát toàn vẹn.
6. Cân bằng bảo mật với quyền riêng tư, tính sẵn sàng, độ trễ, khả năng tìm kiếm và chi phí lưu giữ.
7. Kiểm thử các tình huống giả mạo actor, mất sự kiện, sai thứ tự, log injection, lạm dụng quyền và truy cập audit trái phép.

**Ví dụ xuyên suốt:** một nền tảng quản trị nhiều tenant cho phép quản trị viên cấp vai trò cho thành viên, nhân viên hỗ trợ thực hiện tác vụ được ủy quyền, service account chạy tự động và hệ thống phát sự kiện sang những dịch vụ khác. Những tên ID và cấu hình dưới đây chỉ minh họa; khi triển khai phải chọn tiêu chuẩn định danh, SLO, phạm vi dữ liệu và thời hạn lưu phù hợp với hệ thống thực tế.

## 2. Audit event khác gì application log và security alert?

Ba loại dữ liệu có thể liên kết nhưng phục vụ mục đích khác nhau:

| Loại dữ liệu | Câu hỏi chính | Ví dụ | Yêu cầu thiết kế nổi bật |
|---|---|---|---|
| Application/diagnostic log | Chương trình hoạt động hoặc lỗi như thế nào? | Lỗi parse, thời gian gọi DB, stack trace | Hỗ trợ debug, có thể sampling |
| Audit event | Ai làm gì, trên đối tượng nào, với kết quả và quyền nào? | Admin A cấp role cho user B tại tenant T | Cấu trúc ổn định, chống sửa đổi, đủ ngữ cảnh |
| Security alert | Điều gì đáng nghi hoặc vượt ngưỡng cần xử lý? | Nhiều lần grant quyền bất thường trong 1 phút | Phân tích rủi ro, tương quan, quy trình phản ứng |

Một audit event có thể làm đầu vào cho alert. Một alert có thể dẫn tới nhiều audit event. Không nên đồng nhất chúng hoặc chỉ dựa vào log văn bản tự do để xác định trách nhiệm.

### 2.1. Audit phục vụ bằng chứng, không phải kết luận tuyệt đối

Audit tốt có thể cung cấp **bằng chứng kỹ thuật về danh tính đã được hệ thống xác minh và hành động được hệ thống ghi nhận**. Điều đó không mặc nhiên chứng minh ai đang cầm thiết bị, người đó có tự nguyện hay không, hoặc tài khoản có bị chiếm đoạt hay không. Khi báo cáo, phân biệt rõ:

- **Hệ thống xác thực principal X** bằng cơ chế đã khai báo.
- **Hệ thống chấp nhận hoặc từ chối yêu cầu Y** theo policy version P.
- **Tài nguyên Z thay đổi trạng thái** sau một giao dịch xác định.
- **Người thật ngoài đời thực** là ai, động cơ gì: cần chứng cứ bổ sung, không suy từ một ID.

Vì vậy từ ngữ “non-repudiation” không nên được hứa hẹn tuyệt đối chỉ vì hệ thống có nhật ký.

## 3. Actor và các khái niệm bắt buộc phân biệt

Một request đơn giản có thể chỉ có một user. Nhưng một lệnh cấp quyền có thể do user gửi từ giao diện, API gateway xác thực, service quản trị kiểm tra quyền, worker thực thi sau vài phút và database thực sự lưu thay đổi. Nếu chỉ có một trường actor = service-account, người điều tra sẽ mất dấu người khởi tạo. Ngược lại, nếu chỉ có actor = user do client gửi, kẻ tấn công có thể giả danh.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Actor** | Chủ thể được quy trách nhiệm cho hành động trong một sự kiện, theo cách định nghĩa rõ | Admin user_17 yêu cầu cấp vai trò |
| **Authenticated principal** | Danh tính đã được thành phần tin cậy xác thực trong ngữ cảnh hiện hành | Principal từ session hoặc access token đã xác minh |
| **Initiator** | Chủ thể bắt đầu chuỗi thao tác | Người bấm “Grant access” |
| **Executor** | Workload hoặc thành phần thật sự thực thi thao tác | admin-api, role-worker |
| **Delegated actor / on-behalf-of** | Chủ thể thay mặt ai đó theo ủy quyền có thể xác minh | Support agent được cấp quyền tạm thời |
| **Subject** | Chủ thể hoặc đối tượng chịu tác động; có thể là user khác với actor | User được cấp vai trò |
| **Resource / target** | Tài nguyên bị đọc, sửa, xóa, xuất hoặc cấu hình | Role binding RB-42 |
| **Action** | Loại thao tác mang ý nghĩa nghiệp vụ hoặc bảo mật | role.grant |
| **Outcome** | Kết quả của từng bước có ngữ nghĩa rõ | requested, denied, committed, failed |
| **Authority / policy** | Cơ sở ủy quyền cho thao tác | policy role-admin/v7 |
| **Correlation context** | Dữ liệu nối chuỗi sự kiện qua dịch vụ | request_id, trace_id, command_id |

Trong thiết kế schema, không nhất thiết dùng đúng tên cột ở bảng; nhưng cần giữ **ngữ nghĩa tách biệt** giữa các danh tính này.

### 3.1. Các trường hợp actor thường gặp

**Người dùng trực tiếp:** actor là user đã được xác thực; executor có thể là một hoặc nhiều service. User ID phải lấy từ token/session đã xác minh, không lấy từ body request.

**Dịch vụ tự động:** actor là workload identity hoặc service principal. Nếu cron job định kỳ thu hồi quyền, đừng gán một người quản trị cố định làm actor chỉ vì người đó tạo cron job từ nhiều tháng trước.

**Tác vụ do người khởi tạo và worker thực thi:** lưu initiator là user thật đã xác minh **tại thời điểm tạo lệnh**, lưu executor là worker khi thực hiện; liên kết bằng command/job ID. Ngữ cảnh người dùng mang sang worker phải có nguồn gốc đáng tin và phạm vi hiệu lực rõ.

**Hành động thay mặt người khác:** lưu cả người tác nghiệp và đối tượng được đại diện; xác minh delegation grant trước khi ghi nhận “on behalf of”. Impersonation có kiểm soát cần sự kiện riêng thể hiện bắt đầu, kết thúc, lý do và sự chấp thuận.

**Yêu cầu chưa xác thực:** không có user ID đáng tin. Có thể ghi actor.kind = anonymous/unknown cùng dấu hiệu kỹ thuật như session reference, nguồn mạng và phương pháp truy cập trong giới hạn chính sách dữ liệu. Không suy user ID từ username mà người gửi tự nhập trong login form.

**Hệ thống nội bộ:** internal actor vẫn cần identity và scope cụ thể; “system” là nhãn quá mơ hồ nếu nhiều pipeline hoặc agent có quyền khác nhau.

### 3.2. Quy tắc định danh

- Dùng **ID ổn định, nội bộ, không tái sử dụng**; không dùng tên hiển thị/email làm khóa định danh chính.
- Gắn **tenant ID** đã xác minh theo context cấp quyền; tenant ID từ URL chỉ là yêu cầu lựa chọn tenant và phải được kiểm tra.
- Khi cần hiển thị tên tài khoản, truy vấn thông qua lớp có kiểm soát quyền hoặc lưu snapshot hiển thị theo chính sách tối thiểu hóa.
- User đã bị xóa vẫn có thể cần bằng chứng audit trong thời hạn áp dụng; dùng cơ chế pseudonymization và chính sách lưu giữ phù hợp.
- Actor identity và session identifier khác nhau: session reference dùng liên kết phiên, tránh ghi session secret hoặc token.
- Mọi chuỗi định danh đầu vào cần giới hạn kích thước, chuẩn hóa và encode khi hiển thị để ngăn log injection, truy vấn nhầm và gây nhiễu điều tra.

## 4. Ranh giới tin cậy và mô hình đe dọa

Đường đi của một audit event đi qua nhiều thành phần. Mỗi điểm nhận dữ liệu phải biết **nguồn nào được phép khẳng định điều gì**.

~~~mermaid
flowchart LR
    U[Người dùng hoặc client] --> G[Gateway xác thực]
    G --> A[Authorization và API]
    A --> B[Transaction DB]
    B --> O[Transactional outbox]
    O --> C[Audit collector]
    C --> S[Kho audit giới hạn quyền sửa]
    S --> Q[Truy vấn và phân tích]
    W[Worker với workload identity] --> A
    P[Policy và schema registry] --> A
    C --> M[Giám sát thiếu sự kiện]
    S --> M
~~~

**Ranh giới 1 — Client → gateway:** client có thể tùy ý gửi các trường như actor_id, source_ip, tenant_id hoặc x-user. Các trường này chỉ là input cho nghiệp vụ, không được coi là bằng chứng danh tính. Gateway phải xác thực session/token và chuẩn hóa ngữ cảnh được kiểm chứng.

**Ranh giới 2 — Gateway → service:** service chỉ tin danh tính do gateway truyền nếu đường truyền được xác thực, có chính sách chặn spoofed header và service xác minh đúng issuer/audience/scope hoặc mối quan hệ tin cậy tương đương. Không để request từ Internet đi trực tiếp tới service với header nội bộ giả mạo.

**Ranh giới 3 — Service → outbox/collector:** service bị chiếm quyền có thể tạo event giả, bỏ ghi event hoặc thay đổi nội dung trước khi gửi. Dùng identity cho producer, ACL theo event type, so khớp DB và audit, theo dõi heartbeat/sequence, kiểm tra bất thường và kiểm soát thay đổi schema.

**Ranh giới 4 — Collector → storage:** kẻ có quyền quản trị database ứng dụng không nên có quyền sửa/xóa lịch sử audit. Dùng phân quyền riêng, mã hóa, cơ chế lưu trữ bất biến theo khả năng nền tảng, phân tách quyền quản lý key và quyền xóa.

**Ranh giới 5 — Storage → analyst:** audit có thể chứa thông tin nhạy cảm về tài khoản, thao tác và cấu trúc hạ tầng. Truy vấn cần được kiểm soát theo vai trò, tenant, mục đích; chính truy cập hoặc xuất audit cũng phải được ghi lại.

### 4.1. Những đường tấn công cần xem xét

1. **Actor spoofing:** client tự thêm actor_id của admin vào request.
2. **Header spoofing:** attacker gửi x-verified-user qua đường không qua gateway.
3. **Confused deputy:** service có quyền rộng thực hiện yêu cầu vượt quyền của user và audit nhầm rằng service được phép tự động.
4. **Impersonation không truy vết:** nhân viên hỗ trợ dùng danh tính khách hàng nhưng audit chỉ thấy user khách hàng.
5. **Log injection:** một trường user-controlled chứa newline/JSON giả tạo sự kiện trông hợp lệ.
6. **Log tampering/deletion:** người có đặc quyền xóa, sửa hoặc ghi đè sự kiện sau khi thao tác sai.
7. **Silent drop:** queue đầy, network partition hoặc collector bị lỗi làm mất bằng chứng mà không báo.
8. **Replay và duplicate:** một sự kiện được gửi lặp khiến dashboard đếm hai lần, hoặc làm sai timeline.
9. **Cross-tenant disclosure:** người điều tra tenant A truy cập event tenant B.
10. **Audit-as-exfiltration:** payload audit vô tình chứa password, access token, secret hay dữ liệu cá nhân vượt nhu cầu.

Mỗi rủi ro cần một hoặc nhiều kiểm soát chủ động, cơ chế phát hiện và bằng chứng kiểm thử; audit đơn thuần không tự ngăn được các hành động đó.

## 5. Quyết định sự kiện nào bắt buộc audit

Không ghi toàn bộ request body rồi gọi đó là audit. Hãy chọn sự kiện từ **hành động có tác động đến an ninh, quyền, dữ liệu hoặc trách nhiệm nghiệp vụ**, xác định ngữ nghĩa và trạng thái rõ ràng.

| Nhóm | Event type gợi ý | Cần biết điều gì? |
|---|---|---|
| Vòng đời danh tính | identity.user.created, identity.user.disabled | Ai tạo hoặc vô hiệu hóa tài khoản; đối tượng nào |
| Xác thực | auth.login.succeeded, auth.login.failed, auth.mfa.changed | Cơ chế, kết quả, nguồn đáng tin; không ghi secret |
| Phiên và token | session.revoked, api_key.created, api_key.revoked | Ai ra lệnh, credential reference nào |
| Phân quyền | access.role.granted, access.role.revoked | Ai cấp/thu quyền, role, scope, policy và kết quả |
| Quyền đặc biệt | privilege.elevation.started, privilege.elevation.ended | Grant thời hạn, mục đích, phê duyệt, trạng thái |
| Dữ liệu nhạy cảm | sensitive_record.read, data.exported | Actor, loại dữ liệu, số lượng, phạm vi, mục đích |
| Thay đổi bảo mật | security.policy.changed, audit.config.changed | Before/after đã lọc, bản policy, actor thực thi |
| Secrets/keys | secret.accessed, key.rotated, key.revoked | Key reference, hoạt động, kết quả; không ghi giá trị |
| Triển khai và cấu hình | release.promoted, release.rolled_back | Artifact digest, môi trường, approver, controller |
| Nghiệp vụ rủi ro cao | payment.refunded, transfer.approved | Lệnh và giao dịch, actor, kết quả đã commit |
| Audit access | audit.records.viewed, audit.records.exported | Ai truy vấn/xuất dữ liệu audit, phạm vi và mục đích |
| Job và tự động hóa | job.config.changed, job.executed | Ai cấu hình, workload identity chạy, tác động |

Tên event type chỉ là convention gợi ý. Nên có **catalog được version hóa** với owner, định nghĩa hành động, producer, resource, outcome, mức rủi ro, trường bắt buộc, retention class và quy tắc phát sinh.

### 5.1. Sự kiện từ chối cũng quan trọng

Một request thay đổi quyền bị từ chối có thể là bằng chứng của hành vi dò quyền. Audit event nên chỉ ra **action attempted** và **authorization decision = deny**, nhưng không diễn đạt rằng tài nguyên đã thay đổi. Không lưu nội dung token hoặc thông tin giúp vượt kiểm soát.

Nếu hệ thống phát hiện truy vấn trái phép lặp lại, có thể xây security alert từ nhiều event bị từ chối. Audit event của từng yêu cầu rủi ro cao thường cần giữ nguyên, trong khi lưu lượng truy vấn thông thường có thể áp dụng chính sách sampling/trích xuất khác, được xác định theo rủi ro và nghĩa vụ của hệ thống.

### 5.2. Giai đoạn khác nhau tạo sự kiện khác nhau

Đối với một lệnh bất đồng bộ, các trạng thái có ý nghĩa riêng:

- **requested:** đã nhận ý định và tạo command có ID.
- **authorized / denied:** chính sách cho phép hay từ chối tại thời điểm quyết định.
- **accepted / queued:** hệ thống chấp nhận xử lý, chưa bảo đảm hiệu ứng đã xảy ra.
- **committed / completed:** trạng thái có hiệu lực đã được ghi bền vững hoặc đối tác xác nhận.
- **failed / cancelled / compensated:** thao tác không thành, bị hủy hoặc có tác dụng bù trừ.

Không đánh dấu event type dạng .completed từ middleware ngay khi trả HTTP 202; việc đó chỉ chứng minh yêu cầu đã được chấp nhận. Event kết quả phải phát sinh từ nơi biết trạng thái thực tế.

## 6. Thiết kế schema audit có thể điều tra được

Một schema tốt trả lời được **who, what, where, when, why, how và outcome**, đồng thời có version để không làm hỏng consumer khi hệ thống tiến hóa.

### 6.1. Nhóm trường cốt lõi

| Trường | Ý nghĩa và quy tắc |
|---|---|
| event_id | ID duy nhất ổn định, hỗ trợ dedup khi retry; không lấy client cung cấp vô kiểm chứng |
| event_type, schema_version | Định nghĩa sự kiện và phiên bản contract |
| occurred_at, recorded_at | Thời điểm xảy ra theo producer đáng tin và thời điểm collector ghi nhận |
| producer / environment | Service và workload identity phát sinh sự kiện, phiên bản release |
| tenant_id | Phạm vi tenant đã được xác minh |
| actor | Chủ thể khởi tạo hoặc chịu trách nhiệm theo semantics cố định |
| authenticated_principal | Danh tính được xác thực ở trust boundary |
| executor | Workload thực hiện thao tác |
| delegation | Chuỗi ủy quyền/impersonation nếu tồn tại và đã được xác minh |
| action, resource | Lệnh và tài nguyên mục tiêu, ID và loại tài nguyên |
| authorization | Policy ID/version, quyết định, phạm vi quyền liên quan |
| outcome | requested/denied/committed/failed... với meaning rõ |
| change_summary | Các field thay đổi đã lọc, từ giá trị nào sang giá trị nào nếu an toàn |
| request_id, trace_id, command_id | Nối request, dịch vụ và job; không dùng thay actor ID |
| reason_code, approval_ref | Lý do được chọn và chứng cứ phê duyệt, nếu cần |
| integrity / ingestion | Dấu hiệu xác thực producer, sequence, timestamp nhận, trạng thái kiểm tra |

### 6.2. Ví dụ một event cấp vai trò

~~~json
{
  "event_id": "evt_01JEXAMPLE7H5",
  "event_type": "access.role.granted",
  "schema_version": 2,
  "occurred_at": "2026-12-03T03:10:35.123Z",
  "producer": {
    "service": "identity-admin-api",
    "instance_ref": "workload_identity_ref",
    "release_id": "identity-admin-v24"
  },
  "tenant_id": "tenant_0042",
  "actor": {
    "kind": "human_user",
    "id": "user_017",
    "authenticated_principal_id": "user_017",
    "session_ref": "sref_8c1"
  },
  "executor": {
    "kind": "workload",
    "id": "service_identity_admin_api"
  },
  "action": "grant_role",
  "resource": {
    "kind": "role_binding",
    "id": "binding_081",
    "subject_id": "user_052",
    "role_id": "role_finance_approver"
  },
  "authorization": {
    "decision": "allow",
    "policy_id": "tenant-role-administration",
    "policy_version": "v7",
    "effective_scope": "tenant_0042"
  },
  "outcome": "committed",
  "change_summary": {
    "before": "role_absent",
    "after": "role_present"
  },
  "correlation": {
    "request_id": "req_72c",
    "trace_id": "trace_93a",
    "command_id": "cmd_450"
  },
  "reason_code": "approved_access_request",
  "approval_ref": "approval_1108"
}
~~~

Đây là payload **minh họa**, không chứa khóa thật, token, email hay tên người. Trường ID không chứng minh tính thật nếu producer không được xác thực; việc chứng minh phụ thuộc vào trust boundary, quyền của producer và cơ chế bảo vệ đường ghi.

**Phân biệt actor và subject:** user_017 là người thực hiện hành động; user_052 là người nhận role. Nếu chỉ lưu subject_id mà gán cho actor, kết luận điều tra sẽ sai hoàn toàn.

**Phân biệt quyết định và kết quả:** authorization.decision = allow diễn tả policy chấp nhận; outcome = committed diễn tả thay đổi đã có hiệu lực. Cả hai phải được chứng minh ở những điểm xử lý tương ứng.

### 6.3. Schema cho hành động thất bại

Một hành động bị từ chối có thể thiếu resource ID nếu đối tượng không tồn tại hoặc không được phép tiết lộ. Khi đó dùng opaque reference/phân loại resource theo quy định thay vì ghi rằng resource đã thay đổi. Event này có thể gồm decision = deny, outcome = denied, reason_code = insufficient_scope và actor đã được xác thực. Không đưa thông báo chi tiết nhạy cảm dành cho hệ thống nội bộ ra response cho client.

Đối với lỗi trước khi xác thực thành công, không gán actor.id theo username được gửi vào form. Có thể ghi actor.kind = anonymous, attempted_identifier_hmac bằng khóa kiểm soát riêng nếu thực sự cần correlation và chính sách cho phép; tránh hashing trần với dữ liệu từ điển dễ suy ra.

### 6.4. Versioning và tính tương thích

- Producer gắn schema_version vào từng event; consumer phải biết cách parse các version còn được hỗ trợ.
- Không đổi ngữ nghĩa của field đã dùng trong điều tra mà giữ nguyên version.
- Field bắt buộc như actor.kind, event_type, resource.kind, outcome phải được validate bằng schema.
- Khi chuyển enum hoặc cách biểu diễn actor, hỗ trợ cửa sổ migration và phép ánh xạ rõ ràng.
- Một service không được gắn actor = unknown rồi vẫn tuyên bố đầy đủ accountability cho hành động yêu cầu actor xác minh.
- Event payload giới hạn kích thước; dữ liệu lỗi bất thường chuyển vào luồng cách ly an toàn và phát cảnh báo, không tự động loại bỏ bằng chứng.

## 7. Lấy actor từ ngữ cảnh danh tính đã xác minh

### 7.1. Quy trình xử lý ở API boundary

1. Gateway hoặc API xác thực token, session hoặc mTLS identity; kiểm tra issuer, audience, thời hạn, trạng thái thu hồi và điều kiện phù hợp.
2. Thành phần authorization xác định principal thực, quyền, tenant được phép và phạm vi action/resource.
3. Ứng dụng xây ngữ cảnh audit từ **kết quả xác thực và authorization**, gắn request_id/trace_id và actor.
4. Code nghiệp vụ phát sự kiện theo trạng thái đã xảy ra, đi kèm context đã kiểm chứng.
5. Audit pipeline gắn producer identity, validate schema và giới hạn quyền của từng producer.

Ví dụ pseudocode minh họa:

~~~text
function buildAuditContext(verifiedIdentity, authorizationDecision, request):
    require(verifiedIdentity.wasValidatedByTrustedVerifier)
    require(authorizationDecision.wasEvaluatedByPolicyEngine)

    return immutableAuditContext(
        actorKind = verifiedIdentity.principalKind,
        actorId = verifiedIdentity.principalId,
        tenantId = authorizationDecision.verifiedTenantId,
        sessionRef = verifiedIdentity.opaqueSessionReference,
        authMethodClass = verifiedIdentity.methodClass,
        policyId = authorizationDecision.policyId,
        policyVersion = authorizationDecision.policyVersion,
        requestId = trustedRequestId(request),
        traceId = trustedTraceContext(request)
    )
~~~

Các thao tác trustedRequestId và trustedTraceContext cần tạo mới hoặc lọc theo chính sách ở ranh giới; traceparent từ client có thể phục vụ tracing nhưng không phải bằng chứng xác thực. Không đọc actor trực tiếp từ JSON body hoặc header không đáng tin.

### 7.2. Service-to-service và workload identity

Khi API gọi worker, có ít nhất hai thông tin:

- **Executor identity:** worker được xác thực qua workload identity (mTLS, token hoặc cơ chế tương đương), có quyền thực thi giới hạn.
- **Initiator context:** ai đã ra lệnh ban đầu, request/command nào, scope và thời điểm phê duyệt.

Worker không nên mặc định tin các trường initiated_by trong message queue. Producer của message phải được xác thực; payload có provenance, audience, scope, expiry/replay protection phù hợp; worker kiểm tra quyền tác vụ tại nơi thực thi theo kiến trúc. Chữ ký hoặc chữ ký của broker không tự thay thế policy cho tài nguyên đích.

Nếu không chứng minh được human initiator của một job di sản, actor đáng tin duy nhất có thể là workload identity. Ghi rõ provenance_unknown, sau đó cải thiện đường truyền identity; không điền tên người bằng suy đoán.

### 7.3. Delegation, impersonation và break-glass

Mô hình khi nhân viên hỗ trợ được quyền tạm thời truy cập tài khoản của khách hàng:

~~~yaml
actor:
  kind: human_user
  id: support_009
authenticated_principal:
  kind: human_user
  id: support_009
delegation:
  mode: support_access
  on_behalf_of_subject: customer_301
  grant_ref: delegated_grant_821
  approved_by_ref: approval_471
  expires_at: "2026-12-03T04:00:00Z"
executor:
  kind: workload
  id: support_portal_api
resource:
  kind: customer_account
  id: customer_301
action: customer_account.read_sensitive
~~~

Không coi customer_301 là người **thực hiện** hành động. Chuỗi ủy quyền phải bao gồm ai cấp quyền, phạm vi, lý do, thời hạn và điều kiện thu hồi. Hành động bắt đầu/thoát impersonation, sử dụng break-glass và truy cập dữ liệu nhạy cảm cần event riêng.

Với quyền break-glass, cơ chế cấp quyền có thể khác luồng bình thường nhưng phải hạn chế tối đa, ghi rõ lý do, kiểm toán độc lập và thu hồi theo thời hạn. Không cho người dùng tự chỉnh sửa event sau khi hết quyền.

## 8. Kết nối audit với transaction nghiệp vụ

Bài toán khó là tính nguyên tử: **dữ liệu thay đổi nhưng không có audit**, hoặc **audit nói thành công nhưng dữ liệu không thay đổi**. Chỉ gọi hai API độc lập theo thứ tự không bảo đảm tránh được hai tình huống này khi có crash hay network partition.

### 8.1. Transactional outbox cho sự kiện commit

Khi dữ liệu nghiệp vụ và outbox cùng nằm trong database hỗ trợ transaction, ghi cả hai trong cùng transaction:

~~~sql
-- Ví dụ giản lược trên RDBMS hỗ trợ transaction.
BEGIN;

-- Chỉ cho phép update sau khi authorization đã được đánh giá ở tầng ứng dụng
-- và điều kiện hiện tại khớp version mong đợi.
UPDATE role_bindings
SET role_id = :new_role_id,
    version = version + 1
WHERE id = :binding_id
  AND tenant_id = :verified_tenant_id
  AND version = :expected_version;

-- Chỉ ghi event committed khi update thành công với row count hợp lệ.
INSERT INTO audit_outbox
    (event_id, event_type, schema_version, payload, created_at)
VALUES
    (:stable_event_id, 'access.role.granted', 2, :validated_payload, CURRENT_TIMESTAMP);

COMMIT;
~~~

Đoạn SQL thể hiện **mẫu thiết kế**, chưa phải mã sản xuất hoàn chỉnh. Ứng dụng phải xác minh đúng số dòng bị thay, ràng buộc uniqueness và kiểm tra quyền trước transaction; khi update không thành công phải rollback transaction, ghi sự kiện failed hoặc denied theo đường audit riêng thích hợp. Các placeholder cần tham số hóa; mọi race, quy tắc khóa và isolation phải được xử lý theo database cụ thể.

**Điểm mạnh:** nếu transaction commit thì bản ghi outbox đi cùng dữ liệu nghiệp vụ. Worker gửi audit có thể retry sau khi crash. **Giới hạn:** outbox không tự chứng minh audit đã tới kho cuối cùng; cần theo dõi lag, độ bền, quyền sửa/xóa outbox và xác nhận ingest.

### 8.2. Event bị từ chối và lỗi trước commit

Một request bị authorization từ chối không tạo transaction nghiệp vụ. Hãy ghi event theo đường audit an toàn dành cho quyết định bị từ chối, với policy được xác minh; không ngụy tạo bản ghi committed.

Với thao tác có rủi ro đặc biệt cao, tổ chức có thể yêu cầu bằng chứng audit bền vững trước khi cho phép tiếp tục. Nếu không bảo đảm ghi nhận, hệ thống có thể áp dụng **fail-closed** cho thao tác đó. Với yêu cầu đọc thông thường hoặc hoạt động cần tính sẵn sàng, có thể dùng buffer bền vững và cơ chế suy giảm theo policy. Không có một quy tắc áp dụng cho mọi loại event: phải phân loại rủi ro và xác định rõ hành vi khi đường audit gặp lỗi.

### 8.3. Retry và deduplication

Consumer outbox thường hoạt động theo at-least-once: event có thể được gửi lại. Event ID phải ổn định theo **cùng một lần phát sinh**; collector dùng ràng buộc uniqueness hoặc idempotent ingestion để loại bản sao, trong khi vẫn cho phép hai hành động nghiệp vụ khác nhau có nội dung giống nhau xuất hiện riêng.

Không tạo event_id mới mỗi lần retry. Đừng cố khắc phục sự trùng bằng xóa tất cả event giống payload: hai admin cấp rồi thu quyền có thể tạo payload gần giống mà ý nghĩa hoàn toàn khác.

### 8.4. Trạng thái bất đồng bộ

Ví dụ API nhận lệnh xuất báo cáo nhạy cảm và trả HTTP 202. Lúc đó event là report.export.requested/accepted; sau khi worker hoàn tất upload, mới phát report.export.completed, có executor và nơi chứa output reference phù hợp. Nếu job bị hủy hoặc lỗi, phát các event tương ứng. Mọi event liên kết qua command_id và có thời điểm xảy ra riêng.

Với workflow xuyên nhiều service, không có transaction DB chung: sử dụng idempotency, event version, correlation, outbox/inbox và đối soát; đừng khẳng định exactly-once xuyên hệ thống khi chưa chứng minh được.

## 9. Thứ tự sự kiện, thời gian và truy xuất chuỗi hành động

### 9.1. Không lấy timestamp làm thứ tự tuyệt đối

Đồng hồ các host có thể lệch nhau; event có thể đến kho theo thứ tự khác với thời điểm phát sinh. Dùng UTC theo định dạng có timezone (ví dụ ISO 8601), đồng bộ thời gian hệ thống và ghi cả occurred_at lẫn ingested_at.

Để xác định thứ tự trong một đối tượng, ưu tiên **transaction sequence/version**, event offset hoặc causal link được cấp bởi hệ thống đáng tin. Trace ID cho biết cùng luồng công việc, không đủ chứng minh thứ tự commit toàn cục.

### 9.2. Liên kết nhân quả

Một chuỗi thay đổi quyền có thể gồm:

~~~text
request_id=req_01
  authorization.checked           decision=allow   policy=v7
  access.role.change.requested    command=cmd_88
  access.role.granted             command=cmd_88  binding_version=12
  cache.permission.invalidated   command=cmd_88
  notification.sent              command=cmd_88
~~~

Nếu notification.sent thất bại, sự kiện access.role.granted vẫn có thể đã commit. Điều tra cần biết **sự kiện nào là sự thật nghiệp vụ**, sự kiện nào chỉ là tác vụ phụ. Sử dụng parent_event_id hoặc causation_id nếu có nhiều nhánh và cần phân biệt kết quả độc lập.

### 9.3. Chiến lược truy vấn theo actor

Các truy vấn thường gặp:

- “Mọi hành động tăng quyền do principal P khởi tạo trong tenant T.”
- “Ai đã thay policy bảo mật trước thời điểm các access.denied tăng?”
- “Tất cả tác vụ worker được tạo từ command C, bao gồm kết quả thất bại.”
- “Những lần break-glass nào truy cập tập tài nguyên nhạy cảm?”
- “Có bản ghi thay đổi DB nào thiếu audit event tương ứng?”

Để hỗ trợ, index theo tenant_id, occurred_at, actor.id, resource.id, event_type, command_id; cân nhắc phân vùng theo thời gian và loại dữ liệu. Không tạo index tùy tiện trên payload chứa dữ liệu nhạy cảm.

## 10. Bảo vệ tính toàn vẹn và nguồn gốc audit

### 10.1. Phân quyền ghi và đọc

Mỗi producer chỉ được tạo những event type phù hợp dịch vụ và phạm vi của nó. Collector có quyền ghi tiếp vào storage, nhưng quyền sửa/xóa lịch sử phải bị hạn chế nghiêm ngặt và được quản lý tách biệt. Người vận hành app không đương nhiên có quyền quản trị audit store.

Một cách phân vai:

| Vai trò | Quyền cần thiết | Quyền nên tránh |
|---|---|---|
| Application producer | Gửi event schema hợp lệ được phép | Sửa/xóa event đã ingest; đọc toàn kho audit |
| Audit collector | Validate, ingest, append, ghi metadata | Tùy ý đọc dữ liệu nhạy cảm ngoài phạm vi |
| Investigator | Truy vấn event thuộc phạm vi được duyệt | Sửa event gốc hoặc thay retention |
| Audit security admin | Quản lý policy access và integrity checks | Một mình vừa thay retention vừa xóa vết |
| Retention service | Áp dụng lịch xóa có kiểm soát khi đủ điều kiện | Xóa ngoài chính sách hoặc khi đang legal hold |
| Break-glass operator | Quyền tạm thời được phê duyệt và audit | Quyền thường trực không giới hạn |

### 10.2. Bất biến, chống sửa và kiểm chứng

Một lớp bảo vệ có thể gồm:

1. **Append-only contract:** API ghi chỉ hỗ trợ append, không cung cấp update/delete cho producer thông thường.
2. **Kho tách biệt:** quyền của ứng dụng không cho phép sửa dữ liệu audit; hạn chế đặc quyền của admin hạ tầng.
3. **Immutable storage/WORM khi phù hợp:** giữ phiên bản hoặc đối tượng không bị sửa trong thời hạn được cấu hình, với retention và legal hold đúng chính sách.
4. **Mã hóa khi truyền và lưu trữ:** quản lý khóa độc lập, rotation, giám sát truy cập và thao tác giải mã.
5. **Xác thực nguồn gửi:** workload identity, kênh tin cậy, chữ ký hoặc xác thực theo chính sách; kiểm tra schema và quyền event type.
6. **Kiểm tra tính đầy đủ:** đối soát số mutation/transaction với outbox và audit store; cảnh báo khi producer im lặng bất thường.

**Hash chaining** hoặc **Merkle proof** có thể giúp phát hiện thay đổi dữ liệu đã ghi khi root/anchor được bảo vệ độc lập. Tuy nhiên, chuỗi hash đơn thuần **không chứng minh** event bị bỏ ngay từ trước khi đưa vào chuỗi; cũng không ngăn người có quyền thay cả dữ liệu lẫn anchor. Vì vậy cần thêm đối soát completeness, phân tách nhiệm vụ và kiểm soát integrity của pipeline.

### 10.3. Ghi audit cho chính hệ thống audit

Đăng nhập vào console audit, tạo truy vấn nhạy cảm, tải xuống hoặc chia sẻ kết quả, đổi retention, thay role truy cập, tắt collector hay thực hiện legal hold đều có thể cần audit. Để tránh vòng lặp vô hạn, định nghĩa rõ event type và tầng meta-audit độc lập; không tự ghi sự kiện cho từng thao tác nội bộ của collector theo cách gây bùng nổ vô tận.

## 11. Bảo mật dữ liệu nhạy cảm trong event

Audit có thời hạn sống dài, được sao chép cho phân tích và cần truy cập qua nhiều nhóm. Do đó, một sự kiện ghi quá nhiều dữ liệu có thể biến kho audit thành điểm rò rỉ nghiêm trọng.

**Không ghi trực tiếp** password, OTP, private key, access/refresh token, session cookie, secret, connection string có credential, payload thẻ thanh toán, bản ghi y tế chi tiết hoặc nội dung riêng tư không cần thiết. Khi cần chứng minh một giá trị thay đổi, ưu tiên nhãn trạng thái, opaque reference, loại dữ liệu, mã lý do hoặc dấu vân tay được thiết kế có kiểm soát.

### 11.1. Field-level minimization

| Dữ liệu | Cách biểu diễn phù hợp hơn |
|---|---|
| Mật khẩu mới | action=password.changed, subject_id, result; không lưu mật khẩu hay hash mật khẩu |
| API key vừa tạo | credential_ref, loại key, scope, created_at; không lưu key |
| Truy cập tài liệu nhạy cảm | document_id hoặc opaque ref, actor, decision, sensitivity label |
| Thay quyền | role ID, resource scope, before/after role ID; không dump toàn bộ profile |
| Export tập dữ liệu | export_id, số bản ghi, classification, nơi lưu ref và expiry |
| IP hoặc device fingerprint | Thu thập có mục đích, hạn chế truy cập/thời hạn; không mặc định công khai |
| User-provided reason | Text đã validate/sanitize hoặc reason_code, có giới hạn độ dài |
| Nội dung yêu cầu lỗi | Error code, parser class, trace ref; không ghi raw request body |

**Pseudonymization** có thể giảm độ nhạy cảm nhưng vẫn cần coi là dữ liệu có thể liên kết tới cá nhân khi còn khóa ánh xạ hoặc thông tin phụ. Hash một email thông thường không bảo đảm ẩn danh vì có thể đoán theo từ điển.

### 11.2. Retention, xóa và legal hold

Retention phải dựa trên yêu cầu pháp lý/hợp đồng áp dụng, giá trị điều tra, phân loại dữ liệu, chi phí và quyền riêng tư. Không có số ngày mặc định phù hợp cho mọi hệ thống. Cần quy định:

- Thời hạn cho từng event type và sensitivity class.
- Ai có thể điều chỉnh chính sách, ai phê duyệt ngoại lệ và cách audit sự thay đổi.
- Quy trình legal hold hoặc điều tra đang mở, gồm lý do, chủ sở hữu và điều kiện giải tỏa.
- Cơ chế xóa hoặc khử nhận dạng đúng hạn, bao gồm bản sao, chỉ mục và dữ liệu phân tích.
- Cách xử lý yêu cầu liên quan dữ liệu cá nhân theo quy định áp dụng mà vẫn bảo toàn các bằng chứng bắt buộc.

Tính bất biến của audit storage và nghĩa vụ xóa dữ liệu cần được thiết kế cùng nhau ngay từ đầu; có thể phân tách event metadata khỏi dữ liệu nhạy cảm có vòng đời ngắn hơn.

## 12. Khi hệ thống ghi audit gặp lỗi: chọn trạng thái an toàn

Không thể mặc định audit luôn khả dụng. Collector có thể ngừng hoạt động, queue đầy, storage lỗi, network partition hoặc policy schema từ chối event. Cần xác định hậu quả theo **mức rủi ro của thao tác**.

| Hoạt động | Khi audit pipeline lỗi | Nguyên tắc |
|---|---|---|
| Thay quyền quản trị cấp cao | Từ chối hoặc giữ chờ khi không thể bảo đảm ghi bền vững theo policy | Hành động đặc quyền cao cần accountability |
| Thay cấu hình bảo mật | Giữ nguyên cấu hình, cảnh báo người vận hành | Mặc định an toàn |
| Giao dịch nghiệp vụ có outbox trong cùng DB | Commit đồng thời business+outbox hoặc rollback cả transaction | Tránh mutation không có bằng chứng |
| Login thất bại lưu lượng rất cao | Buffer và bảo vệ theo giới hạn; cảnh báo mất event | Tránh làm cạn tài nguyên vì spam |
| Truy vấn đọc thông thường | Áp dụng chính sách rủi ro đã công bố | Cân bằng availability và privacy |
| Công việc async đã queue | Giữ lại command/event, retry có idempotency và backoff | Không tuyên bố completed sớm |

**Fail-closed** là lựa chọn phù hợp cho một số thao tác nhạy cảm nhưng có thể gây từ chối dịch vụ nếu áp dụng bừa bãi. **Fail-open** không được dùng như mặc định vô điều kiện vì có thể tạo khoảng trống bằng chứng. Thiết kế cần có **degraded mode** công bố rõ: thao tác nào bị dừng, thao tác nào chấp nhận buffer và ngưỡng chuyển sang incident.

### 12.1. Quan sát sức khỏe pipeline

Đo ít nhất:

- Độ trễ từ occurred_at đến ingested_at theo percentiles; tách clock skew và queue lag.
- Số lượng event được tạo, nhận, chấp nhận, duplicate, từ chối schema, quarantine và chưa đối soát.
- Outbox backlog theo service, tuổi event lâu nhất, số lần retry, dead-letter queue.
- Khoảng trống sequence/heartbeat, chênh lệch mutation và audit event.
- Lỗi xác thực producer, lỗi integrity verification, thay đổi retention hoặc quyền truy cập.
- Tài nguyên buffer còn lại, dung lượng, chi phí và trạng thái mã hóa/khóa.

Alert khi mất hoàn toàn event từ producer quan trọng, không chỉ khi collector báo lỗi. Một service bị chiếm quyền có thể **im lặng**; sự im lặng bất thường cũng là tín hiệu.

## 13. Hệ thống nhiều tenant và ngữ cảnh tổ chức

Tenant là ranh giới bảo mật quan trọng. Nếu người của tenant A yêu cầu tải audit của tenant B, hệ thống phải từ chối ở authorization layer. Lọc WHERE tenant_id ở UI mà không có kiểm soát tại API/database là chưa đủ khi truy vấn được thực thi dưới quyền rộng.

### 13.1. Tenant_id phải được xác minh

Nếu API nhận /tenants/T/resources/R, T là input chưa đáng tin. Policy engine phải kiểm tra principal có quyền với T và R thực sự thuộc T. Event lưu tenant_id từ **quyết định đã xác minh**, không chỉ từ URL.

Các hành động cross-tenant có thể hợp lệ đối với operator chuyên trách, nhưng phải có scope, approval, time bound, purpose và audit riêng. Truy vấn toàn nền tảng nên có lý do cụ thể, không thể mặc định là quyền của mọi analyst.

### 13.2. Phân vùng dữ liệu

Có thể phân vùng/định tuyến audit theo tenant hoặc sensitivity, nhưng phải thiết kế thêm truy vấn liên tenant có kiểm soát để điều tra sự cố toàn hệ thống. Tenant deletion, migration và retention phải tính đến audit trail cùng các dữ liệu liên quan.

### 13.3. Quyền xem audit

Một admin tenant có thể cần xem lịch sử thành viên của chính tenant đó, nhưng không có nghĩa được xem toàn bộ thông tin xác thực, địa chỉ mạng hoặc chi tiết điều tra nội bộ. Cần xác định field-level redaction và query policy theo vai trò người xem, mục đích và điều kiện truy cập.

## 14. Ví dụ đầy đủ: cấp quyền và điều tra sự cố

Giả sử quản trị viên Mai (user_017) yêu cầu cấp role finance_approver cho nhân viên Linh (user_052) trong tenant_0042. Lệnh đi qua gateway, admin-api, role-worker và DB.

### 14.1. Luồng hợp lệ

1. Gateway xác thực Mai bằng session hợp lệ, ghi nhận principal và tenant scope.
2. Authorization kiểm tra Mai có quyền quản lý role finance_approver trong tenant_0042 theo policy v7.
3. API tạo command_id và event access.role.grant.requested với actor Mai, resource là role binding của Linh.
4. Worker nhận command, xác thực producer của message, xác định executor identity của chính worker.
5. Worker kiểm tra lại điều kiện cần thiết, commit role binding cùng audit outbox event access.role.granted.
6. Collector ingest event; hệ thống indexing và cảnh báo có thể truy vấn theo actor, subject, command_id.
7. Audit viewer cho phép investigator được ủy quyền xem chuỗi hành động, còn operator không có quyền không thể sửa/xóa chúng.

### 14.2. Nếu actor bị giả mạo

Attacker gửi body:

~~~json
{
  "target_user_id": "user_052",
  "role_id": "role_finance_approver",
  "actor_id": "user_017",
  "tenant_id": "tenant_0042"
}
~~~

Nếu request thực được xác thực là user_099 và user_099 không đủ quyền, service phải từ chối. Audit event ghi actor = user_099, outcome = denied, action = grant_role, policy version và target đã lọc; trường actor_id do client gửi không được dùng để tạo actor. Có thể log thêm tín hiệu đầu vào giả mạo trong security telemetry đã sanitize, nhưng không nhầm lẫn với danh tính đã xác thực.

### 14.3. Nếu grant đã commit nhưng collector offline

Do role binding và outbox cùng transaction, thay đổi quyền đã được ghi nhận cùng audit intent. Relay retry khi collector hồi phục; event_id vẫn giữ nguyên, collector dedup. Monitoring cảnh báo outbox lag, và policy có thể tạm dừng những grant tiếp theo nếu vượt ngưỡng rủi ro.

Cần thận trọng: outbox không phải bằng chứng cuối cùng cho đến khi được xác minh, ingest và lưu theo retention yêu cầu. Nếu người quản trị DB có thể tùy ý xóa outbox trước ingest thì phải có lớp kiểm soát và đối soát bổ sung.

### 14.4. Nếu grant được cấp qua impersonation

Nhân viên hỗ trợ support_009 có thể được ủy quyền xử lý thay customer admin trong thời gian ngắn. Audit phải ghi actor = support_009, authenticated principal = support_009, executor = workload, delegation grant, reason và customer subject. Nếu chỉ ghi customer admin làm actor, điều tra có thể quy trách nhiệm sai cho khách hàng.

### 14.5. Tái dựng sự cố

Khi phát hiện nhiều quyền finance_approver được cấp bất thường, investigator truy vấn theo event_type, khoảng thời gian, tenant, actor và command_id; xác định policy version/approval_ref, so sánh với role binding thực tế và phát cảnh báo. Các lần truy vấn, xuất kết quả điều tra hoặc dùng break-glass cũng phải có event audit tương ứng.

## 15. Mẫu code ở ranh giới ứng dụng

Một API audit dễ bị lạm dụng nếu cho developer tự điền actor_id tùy ý. Giao diện tốt nên nhận **verified context** được tạo ở authentication/authorization boundary và một event data object giới hạn trường được phép.

~~~typescript
// Pseudocode TypeScript: type names/implementations là minh họa.
type VerifiedAuditContext = Readonly<{
  principalId: string;
  principalKind: "user" | "workload" | "anonymous";
  verifiedTenantId: string;
  policyId: string;
  policyVersion: string;
  decision: "allow" | "deny";
  requestId: string;
  traceId?: string;
  commandId: string;
}>;

type RoleGranted = Readonly<{
  resourceId: string;
  subjectId: string;
  roleId: string;
  beforeVersion: number;
  afterVersion: number;
}>;

// Hàm tạo VerifiedAuditContext chỉ xuất hiện trong trusted boundary;
// API handler không tự cast từ request.body thành VerifiedAuditContext.
function buildRoleGrantEvent(
  context: VerifiedAuditContext,
  change: RoleGranted,
  executorIdentity: string,
) {
  if (context.decision !== "allow") {
    throw new Error("Cannot emit committed event for denied action");
  }

  return {
    eventId: stableEventId(context.commandId, "role-granted"),
    eventType: "access.role.granted",
    schemaVersion: 2,
    actor: {
      kind: context.principalKind,
      principalId: context.principalId,
    },
    tenantId: context.verifiedTenantId,
    executor: {kind: "workload", id: executorIdentity},
    resource: {
      kind: "role_binding",
      id: change.resourceId,
      subjectId: change.subjectId,
      roleId: change.roleId,
    },
    outcome: "committed",
    authorization: {
      decision: "allow",
      policyId: context.policyId,
      version: context.policyVersion,
    },
    correlation: {
      requestId: context.requestId,
      traceId: context.traceId,
      commandId: context.commandId,
    },
    change: {
      beforeVersion: change.beforeVersion,
      afterVersion: change.afterVersion,
    },
  };
}
~~~

**Giới hạn của ví dụ:** ngôn ngữ TypeScript không tự bảo đảm một giá trị được tạo ở trusted boundary nếu code có thể ép kiểu/call trực tiếp. Production cần encapsulation ở module/service, chữ ký hoặc token xác thực khi truyền qua process, runtime validation, RBAC và tests cho các đường bypass. stableEventId phải bảo đảm không collision giữa các lần thực thi khác nhau và không tạo hai event chỉ vì một retry.

### 15.1. Sự kiện không phụ thuộc vào HTTP handler

Đặt audit ở **điểm quyết định hoặc commit có thẩm quyền**, ví dụ domain service hoặc transaction boundary, để mọi đường API, CLI, cron job hoặc message handler cùng tuân thủ. Middleware hữu ích để audit request attempt/authn/authz, nhưng một middleware HTTP đơn lẻ không biết chắc transaction cuối cùng đã commit.

### 15.2. Schema registry và review

Thêm event type mới vào catalog cùng owner, data classification, retention policy, authorization context bắt buộc và mẫu payload đã lọc. Lint/test có thể từ chối build khi event thiếu field thiết yếu hoặc developer cố phát event đặc quyền cao mà không có verified actor.

## 16. Kiểm thử kiến trúc audit

### 16.1. Kiểm thử danh tính và phân quyền

| Test | Kích hoạt | Kết quả kỳ vọng |
|---|---|---|
| Spoof actor | User không đủ quyền gửi actor_id của admin | Denied; event gắn user thực đã xác thực |
| Spoof tenant | User tenant A gửi tenant B | Denied; không tiết lộ dữ liệu tenant B |
| Spoof internal header | Client gửi header user nội bộ | Gateway loại/ghi đè; service không tin đầu vào đó |
| Expired delegation | Worker nhận grant đã hết hạn | Từ chối hoặc đánh giá lại; event nêu căn cứ |
| Support impersonation | Agent truy cập account khách hàng | Actor = agent; subject = khách hàng; có grant |
| Unauthenticated attempt | Client gửi username của người khác | Actor = anonymous/unknown, không gán người kia |
| Audit viewer privilege | Analyst tenant A yêu cầu tenant B | Truy vấn bị từ chối, truy cập audit được ghi lại |

### 16.2. Kiểm thử transaction và resilience

- Giết tiến trình sau khi commit DB nhưng trước khi relay outbox; event vẫn được gửi sau khi hồi phục.
- Ngắt kết nối collector, khiến retry nhiều lần; event chỉ được tính một lần theo event_id.
- Gây lỗi ghi outbox cùng transaction; mutation nghiệp vụ phải rollback theo thiết kế.
- Khi authorization deny, không có event committed giả; vẫn có event denied theo chính sách.
- Tạo concurrent grant với version conflict; chỉ những mutation commit thật mới có event committed tương ứng.
- Kiểm tra backpressure, hết dung lượng buffer, dead-letter và cảnh báo thiếu event.
- Thử clock drift và out-of-order delivery; query vẫn phân biệt occurred_at, ingested_at và causal sequence.

### 16.3. Kiểm thử chống sửa và quyền riêng tư

- Producer thử update/delete audit đã ingest; hệ thống từ chối.
- Operator ứng dụng thử thay retention hoặc đọc audit ngoài scope; hệ thống từ chối.
- Một giá trị input chứa xuống dòng, JSON giả, Unicode đặc biệt, chuỗi rất dài; query/renderer vẫn giữ đúng ranh giới một event.
- Payload có password hoặc token test; kiểm tra redaction và chặn ingestion nếu cần.
- Thử thay byte trong vùng lưu hoặc root chứng cứ; integrity verification phát hiện sai lệch.
- Kiểm tra xóa/khử nhận dạng đúng hạn và legal hold theo chính sách; không mất audit ngoài phạm vi quy định.

### 16.4. Chỉ số nghiệm thu

Từng hệ thống cần tự đặt mục tiêu định lượng cho:

- **Audit coverage:** tỷ lệ hành động thuộc catalog bắt buộc có event hợp lệ.
- **Integrity:** mức phát hiện sửa đổi, nguồn gốc không xác minh, missing sequence và mismatch giữa mutation với audit.
- **Latency:** thời gian từ commit đến truy vấn được event với phần trăm phân vị mục tiêu.
- **Availability:** hành vi bảo vệ khi collector/queue lỗi và thời gian recovery của pipeline.
- **Privacy:** không có secret trong event, quyền truy vấn theo tenant/field được thực thi.
- **Traceability:** khả năng nối actor → decision → command → mutation → async effect trong drill.

Không nên tự tuyên bố “100% đầy đủ” chỉ bằng việc đếm số message collector đã nhận; cần đối chiếu với **nguồn thao tác có thẩm quyền** và thử failure injection.

## 17. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Hướng sửa |
|---|---|---|
| Actor lấy từ request body | Giả mạo người thao tác | Lấy từ verified security context |
| Chỉ ghi service account | Mất dấu người khởi tạo | Lưu initiator + executor + delegation |
| Gắn subject thành actor | Quy trách nhiệm cho người bị tác động | Tách actor và resource.subject |
| Gộp allow với committed | Audit báo thay đổi chưa xảy ra | Phát event theo từng giai đoạn chính xác |
| Dùng log text tự do | Khó truy vấn, injection, không ổn định | Event schema versioned, validation, encoding |
| Ghi DB rồi gửi event không nguyên tử | Mutation thiếu audit khi crash | Transactional outbox / chiến lược bền vững |
| Retry tạo event_id mới | Double count, cảnh báo giả | Event ID ổn định, dedup ở ingest |
| Đọc timestamp như total order | Timeline sai khi clock skew | Sequence/version/correlation và ingested_at |
| Audit chung quyền DB ứng dụng | Admin có thể xóa dấu vết | Storage và key/role riêng, phân tách nhiệm vụ |
| Hash event nhưng không kiểm tra completeness | Bỏ sót sự kiện vẫn không phát hiện | Reconciliation, heartbeat, independent anchor |
| Ghi request body đầy đủ | Rò rỉ token, PII, secret | Allowlist field, redaction, metadata tối thiểu |
| Audit pipeline lỗi nhưng im lặng | Không có bằng chứng hành động đặc quyền | Backpressure policy, alert, fail-safe |
| Analyst có quyền đọc toàn tenant | Vi phạm ranh giới dữ liệu | Tenant/field-level authorization |
| Chỉ audit thay đổi thành công | Không phát hiện dò quyền, thất bại | Audit denied/failed với ngữ nghĩa riêng |
| Không audit truy cập kho audit | Không biết ai đã xem/xuất bằng chứng | Meta-audit và kiểm soát xuất dữ liệu |

## 18. Checklist review thiết kế

### 18.1. Định nghĩa sự kiện và danh tính

- [ ] Có catalog audit event với owner, risk, schema version và trạng thái chính xác.
- [ ] Actor, authenticated principal, initiator, executor, subject và delegation được phân biệt khi cần.
- [ ] Actor ID và tenant ID lấy từ ngữ cảnh đã xác minh ở ranh giới tin cậy.
- [ ] Không thể gán người dùng bằng ID do client tự khai.
- [ ] Có event cho thao tác bị từ chối, thay đổi quyền, break-glass và truy vấn audit nhạy cảm.
- [ ] Có cơ chế liên kết request_id, command_id, causation và entity version.

### 18.2. Bảo đảm độ tin cậy và toàn vẹn

- [ ] Mutation quan trọng và audit outbox được commit atomically hoặc có cơ chế tương đương đã chứng minh.
- [ ] Pipeline xử lý retry, duplicate, out-of-order và poison message có thể quan sát.
- [ ] Producer identity, schema validation và quyền tạo event type được kiểm soát.
- [ ] Kho audit giới hạn sửa/xóa; retention, access và thao tác admin có audit độc lập.
- [ ] Có reconciliation/heartbeat để phát hiện event bị bỏ trước khi ingest.
- [ ] Có chính sách fail-safe khi audit pipeline lỗi cho mỗi nhóm thao tác.
- [ ] Có diễn tập kiểm tra actor spoofing, missing event, tamper và quyền xem dữ liệu.

### 18.3. Giảm dữ liệu và phục vụ điều tra

- [ ] Không ghi secret, token, password hoặc raw request body nhạy cảm.
- [ ] Schema có owner, classification, retention class và giới hạn kích thước.
- [ ] Truy vấn audit phân quyền theo tenant, vai trò và trường dữ liệu.
- [ ] Tìm được chuỗi hành động từ actor đến kết quả nghiệp vụ thực tế.
- [ ] Chính sách legal hold, xóa/khử nhận dạng và bằng chứng integrity được xác định.
- [ ] Có dashboard cho lag, missing sequence, schema rejects, drop và unauthorized audit access.

## 19. Bài tập tình huống

### Tình huống A — Actor là người hay dịch vụ?

Hệ thống nhận lệnh từ nhân viên A, đưa vào queue. Hai giờ sau worker B chạy và thay quyền của C. Event chỉ ghi actor = worker B.

**Yêu cầu:** thiết kế lại trường actor, executor và correlation để phục vụ điều tra; chỉ rõ dữ liệu phải xác thực ở đâu.

**Gợi ý:** lưu initiator là principal A đã được xác minh khi tạo command, executor là workload B, subject C, command_id và delegation/approval nếu cần. Message chứa initiator context phải có nguồn gốc đáng tin; worker kiểm tra phạm vi thực thi và không tin trực tiếp field do producer không được xác thực gửi.

### Tình huống B — Có sự kiện nhưng sai kết luận

API phát access.role.granted ngay sau khi policy trả allow. Transaction sau đó rollback do conflict. Dashboard vẫn báo role được cấp.

**Yêu cầu:** chỉ ra nguyên nhân và cách bố trí event phát ra đúng thời điểm.

**Gợi ý:** audit allow là authorization decision, chưa phải committed outcome. Phát event committed từ transaction thành công kèm outbox, với mutation version và event_id ổn định; ghi failed/conflict riêng nếu cần.

### Tình huống C — Kho audit vẫn hoạt động nhưng sự kiện biến mất

Collector và storage không báo lỗi, nhưng một producer bị chiếm quyền cố ý không gửi event cho các lần sửa quyền.

**Yêu cầu:** làm sao phát hiện được khi hash chain của những event đã lưu vẫn nguyên vẹn?

**Gợi ý:** so khớp thay đổi trong dữ liệu nguồn với audit/outbox, theo dõi heartbeat/sequence và bất thường theo producer; giới hạn quyền producer; có independent anchor và monitoring cho các khoảng im lặng.

### Tình huống D — Truy vấn audit gây rò rỉ

Nhân viên hỗ trợ chỉ được xem sự kiện của tenant A, nhưng API truy vấn dùng tài khoản DB toàn quyền và cho phép truyền bộ lọc tenant_id tùy ý.

**Yêu cầu:** thiết kế lại ranh giới phân quyền của truy vấn.

**Gợi ý:** áp dụng authorization trên principal và tenant trước khi truy vấn, có thể kết hợp row-level/field-level security phù hợp, giới hạn scope của service account, kiểm thử cross-tenant và audit các lần xem/xuất.

### Tình huống E — Ghi lý do bằng văn bản tự do

Trường reason do user nhập chứa token bị paste nhầm và chuỗi newline tạo ra một “event giả” trên dashboard.

**Yêu cầu:** đề xuất giới hạn dữ liệu và cơ chế hiển thị an toàn.

**Gợi ý:** ưu tiên reason_code, validate độ dài/định dạng, kiểm tra secret patterns, encode khi render, phân tách record theo cấu trúc bất biến và cho phép xóa/khử nhận dạng nội dung nhạy cảm theo quy trình mà vẫn giữ metadata audit cần thiết.

## 20. Kết luận

Audit event có giá trị khi thể hiện **sự thật có thể kiểm chứng của từng hành động**: danh tính nào đã được xác thực, ai khởi tạo, workload nào thực thi, quyền và policy nào được áp dụng, đối tượng nào chịu tác động, và kết quả nào đã thực sự xảy ra. Thiết kế này phải bắt đầu từ ranh giới tin cậy và mô hình đe dọa, sau đó gắn với transaction nghiệp vụ, pipeline chống mất/sửa sự kiện, và quyền truy vấn có giới hạn.

Nguyên tắc quan trọng nhất là **không tin một trường actor chỉ vì nó xuất hiện trong log**. Actor phải đến từ bằng chứng danh tính đáng tin; audit phải chịu được sự cố, không làm lộ dữ liệu nhạy cảm và cung cấp đủ ngữ cảnh để xác định trách nhiệm một cách chính xác, công bằng.
