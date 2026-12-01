# Áp dụng thời hạn truy cập tạm và ghi nhận bằng chứng thao tác

Lập trình viên và người vận hành thường cần quyền truy cập để điều tra lỗi, kiểm tra dữ liệu, triển khai thay đổi hoặc xử lý sự cố. Nếu quyền được cấp vĩnh viễn, tổ chức dễ tích lũy tài khoản đặc quyền, token dài hạn và các grant không còn owner. Nếu mọi yêu cầu đều phải chờ xử lý thủ công, thời gian khắc phục và phát triển lại tăng lên.

Internal Developer Platform (IDP) có thể cân bằng hai nhu cầu bằng cách cấp quyền tạm theo mục đích, tài nguyên và thời hạn. Người dùng yêu cầu quyền qua portal, CLI hoặc API; hệ thống xác minh danh tính, đánh giá policy và phê duyệt nếu cần; sau đó cấp session hoặc credential có giới hạn. Trong lúc quyền được sử dụng, nền tảng ghi nhận bằng chứng về quyết định và hành động. Khi công việc kết thúc hoặc thời hạn hết, quyền phải được thu hồi và kết quả được xác minh.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, thời hạn truy cập và bằng chứng thao tác là hai phần của cùng một quy trình vận hành. TTL giới hạn khoảng thời gian quyền có hiệu lực; audit evidence cho phép xác định ai đã yêu cầu, ai đã quyết định, hệ thống đã cấp gì, hành động nào đã diễn ra và quyền đã kết thúc ra sao. Bài học này trình bày cách thiết kế quy trình đó để vừa hỗ trợ tự phục vụ vừa giữ khả năng kiểm soát và điều tra.

## 1. Vì sao quyền truy cập cần thời hạn?

Quyền truy cập dài hạn thường được cấp vì tiện lợi: một nhóm dùng chung tài khoản database, pipeline giữ access key không hết hạn hoặc nhân viên có quyền quản trị dù chỉ thỉnh thoảng cần sử dụng. Theo thời gian, quyền có thể tồn tại lâu hơn nhu cầu ban đầu.

Các rủi ro chính:

- **Quyền dư thừa:** người dùng giữ quyền sau khi nhiệm vụ, incident hoặc vai trò đã kết thúc.
- **Credential bị lộ:** token hoặc key bị sao chép có thể tiếp tục được sử dụng trong thời gian dài.
- **Khó quy trách nhiệm:** tài khoản dùng chung không chỉ ra được người thực hiện hành động.
- **Thu hồi chậm:** operator phải tìm tất cả nơi lưu credential và cập nhật thủ công.
- **Scope không còn phù hợp:** quyền được cấp cho một tài nguyên hoặc môi trường cũ nhưng vẫn tồn tại sau khi kiến trúc thay đổi.
- **Khó kiểm toán:** không có thời điểm rõ ràng về lý do cấp quyền, thời hạn và việc thu hồi.

Quyền tạm giảm khoảng thời gian một credential có thể bị lạm dụng và buộc hệ thống xem xét nhu cầu theo từng nhiệm vụ. Nó cũng tạo cơ hội để rà soát owner, scope và policy mỗi lần gia hạn.

TTL không tự giải quyết mọi vấn đề. Một token ngắn hạn vẫn có thể gây thiệt hại lớn trong thời gian còn hiệu lực nếu nó có quyền quá rộng. Vì vậy, thời hạn phải đi cùng least privilege, xác thực mạnh, kiểm soát session, audit và khả năng revoke sớm.

## 2. Phân biệt TTL, session lifetime, lease và grant lifetime

Các khái niệm thời hạn thường bị dùng thay thế cho nhau, nhưng chúng có thể áp dụng ở các lớp khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Grant lifetime | Khoảng thời gian quyền được gán cho một subject trên resource | Role production được cấp trong 60 phút |
| Credential TTL | Thời gian token, certificate hoặc key tạm còn hiệu lực | Access token hết hạn sau 15 phút |
| Session lifetime | Thời gian phiên truy cập được duy trì | Database session tối đa 30 phút |
| Idle timeout | Thời gian không hoạt động trước khi phiên bị đóng | Phiên quản trị đóng sau 10 phút không thao tác |
| Lease | Quyền hoặc tài nguyên được cấp có thời hạn và được theo dõi bởi hệ thống quản lý lease | Dynamic database user có lease 20 phút |
| Approval validity | Khoảng thời gian quyết định phê duyệt còn áp dụng cho yêu cầu | Approval chỉ dùng trong 2 giờ sau khi chấp thuận |

Một người có thể nhận grant 60 phút nhưng mỗi access token chỉ sống 10 phút và được làm mới khi policy cho phép. Session database có thể cần đóng trước khi grant hết hạn. Nếu chỉ chờ token hết hạn mà không đóng session đã thiết lập, người dùng có thể tiếp tục thao tác qua kết nối cũ.

Vì vậy, thiết kế phải xác định rõ TTL áp dụng ở lớp nào và hệ thống nào chịu trách nhiệm thực thi. Portal hiển thị “quyền hết hạn sau 60 phút” nhưng backend chỉ để token sống vô thời hạn sẽ không đáp ứng mục tiêu.

## 3. Nguyên tắc cấp quyền tạm

Một mô hình JIT (just-in-time) access nên tuân thủ các nguyên tắc:

1. **Danh tính cá nhân:** người dùng xác thực bằng tài khoản riêng; workload dùng workload identity riêng.
2. **Scope tối thiểu:** giới hạn theo resource, action, environment và dữ liệu cần thiết.
3. **Mục đích rõ:** yêu cầu nêu lý do, incident hoặc nhiệm vụ cần thực hiện.
4. **Thời hạn cụ thể:** có thời điểm bắt đầu, thời điểm hết hạn và giới hạn tối đa theo policy.
5. **Phê duyệt tương xứng:** quyền rủi ro cao cần người có thẩm quyền; tác vụ chuẩn có thể được tự động sau policy checks.
6. **Credential ngắn hạn:** ưu tiên token, certificate hoặc lease có TTL thay cho key dài hạn.
7. **Thu hồi sớm:** đóng quyền khi công việc kết thúc hoặc có dấu hiệu rủi ro.
8. **Bằng chứng đầy đủ:** lưu quyết định và kết quả nhưng không ghi giá trị secret.
9. **Xác minh sau thu hồi:** kiểm tra quyền thực tế ở hệ thống đích đã mất hiệu lực.
10. **Gia hạn có kiểm soát:** yêu cầu renew phải được đánh giá lại, không tự động kéo dài vô hạn.

## 4. Xác định thời hạn theo rủi ro và công việc

Không nên áp dụng một TTL duy nhất cho mọi loại quyền. Thời hạn cần dựa trên mức nhạy cảm, tác động, thao tác, môi trường và khả năng kết thúc session.

| Loại truy cập | Ví dụ thời hạn minh họa | Điều kiện bổ sung có thể áp dụng |
|---|---:|---|
| Đọc log development | 1-4 giờ | Thành viên nhóm sở hữu dịch vụ |
| Đọc database staging | 30-60 phút | Read-only role, giới hạn schema |
| Thay đổi cấu hình staging | 30-90 phút | Owner hoặc pipeline approval tùy policy |
| Truy cập production để điều tra | 15-60 phút | MFA, incident ID, approval hoặc on-call role |
| Quyền quản trị production | Cửa sổ rất ngắn theo policy | Approval độc lập, command/session recording nếu phù hợp |
| Credential của CI job | Chỉ trong thời gian job cần | Workload identity, audience và repository claim |
| Dynamic database credential | Theo transaction/job hoặc lease ngắn | Role hẹp, revoke và cleanup được xác minh |

Các thời hạn trên chỉ là ví dụ để minh họa cách phân loại, không phải giá trị chuẩn cho mọi tổ chức. Policy thực tế cần căn cứ vào yêu cầu vận hành, thời gian công việc, hệ thống đích và nghĩa vụ kiểm soát.

### 4.1. Absolute lifetime và idle timeout

Absolute lifetime giới hạn tổng thời gian phiên tồn tại kể từ lúc cấp. Idle timeout đóng phiên nếu không có hoạt động trong khoảng thời gian quy định. Hai cơ chế có thể kết hợp: một phiên tối đa 60 phút và tự đóng sau 10 phút không hoạt động.

Idle timeout giúp tránh session bị bỏ quên, nhưng không thay thế absolute lifetime. Một phiên có hoạt động liên tục vẫn cần kết thúc ở giới hạn tối đa.

### 4.2. Thời hạn theo môi trường

Quyền development có thể linh hoạt hơn quyền production. Production thường cần TTL ngắn hơn, MFA, approval và audit tăng cường. Không nên để một grant staging tự động áp dụng sang production chỉ vì service ID giống nhau.

### 4.3. Thời hạn theo hành động

Quyền đọc log có tác động khác quyền xóa dữ liệu hoặc thay đổi IAM. Có thể đặt TTL và approval khác nhau cho từng action. Ví dụ, quyền `database.read` có thể được tự động cấp trong một giờ; quyền `database.schema_admin` cần approval và cửa sổ thực thi ngắn hơn.

### 4.4. Thời hạn theo trạng thái công việc

Quyền có thể gắn với trạng thái incident, change request hoặc job. Khi incident được đóng hoặc deployment kết thúc, workflow gửi yêu cầu revoke ngay cả khi TTL chưa hết. TTL là giới hạn cuối; trạng thái công việc có thể làm quyền kết thúc sớm hơn.

## 5. Quy trình JIT access từ yêu cầu đến thu hồi

Một workflow truy cập tạm thường gồm các bước sau:

```mermaid
flowchart TD
    A[Người dùng xác thực SSO] --> B[Chọn resource, action và environment]
    B --> C[Nhập lý do và thời hạn]
    C --> D[Kiểm tra danh tính, owner và policy]
    D -->|Không hợp lệ| E[Từ chối và ghi lý do]
    D -->|Cần phê duyệt| F[Chuyển approver]
    F -->|Từ chối| E
    F -->|Chấp thuận| G[Kiểm tra lại yêu cầu]
    D -->|Tự động được phép| H[Cấp grant và credential có TTL]
    G --> H
    H --> I[Thực hiện thao tác]
    I --> J[Kết thúc công việc hoặc hết hạn]
    J --> K[Revoke grant, token và session]
    K --> L[Xác minh quyền đã mất hiệu lực]
    L --> M[Đóng yêu cầu và lưu bằng chứng]
```

### 5.1. Dữ liệu yêu cầu

Yêu cầu nên chứa:

- Request ID và người yêu cầu.
- Subject ID, nhóm và trạng thái xác thực.
- Resource ID, service ID và environment.
- Action hoặc role cần cấp.
- Lý do nghiệp vụ, incident ID hoặc change ID.
- Thời gian bắt đầu và TTL mong muốn.
- Owner và approver role theo policy.
- Kết quả kiểm tra policy và điều kiện bổ sung.

Không yêu cầu người dùng dán mật khẩu hoặc token vào form. Hệ thống chỉ cần metadata để quyết định; credential được tạo và phân phối sau khi yêu cầu được chấp thuận.

### 5.2. Xác thực và đánh giá policy

Hệ thống xác minh danh tính, issuer, audience, MFA hoặc điều kiện thiết bị nếu cần. Sau đó kiểm tra subject có quyền yêu cầu truy cập resource đó không, owner có hợp lệ không, scope có vượt giới hạn không và TTL có nằm trong mức cho phép không.

Nếu yêu cầu không hợp lệ, từ chối với lý do có thể hành động. Nếu cần approval, gửi thông tin đã chuẩn hóa tới người có thẩm quyền. Nếu policy cho phép tự động, ghi lại quyết định policy và chuyển sang bước cấp quyền.

### 5.3. Phê duyệt gắn với yêu cầu cụ thể

Approval cần gắn với resource, action, scope, environment và thời hạn cụ thể. Nếu người dùng thay đổi các trường này sau khi được duyệt, quyết định cũ không tự động áp dụng cho yêu cầu mới. Workflow cần đánh giá lại hoặc yêu cầu approval mới.

### 5.4. Cấp grant và credential

Sau khi được phép, hệ thống tạo role binding, session hoặc dynamic credential ở hệ thống đích. Ghi lại grant ID, lease ID, credential version hoặc session ID; không ghi giá trị token hoặc mật khẩu vào audit.

### 5.5. Kết thúc và xác minh

Khi hết TTL hoặc người dùng kết thúc công việc, workflow revoke quyền, đóng session và xử lý credential theo khả năng của backend. Sau đó kiểm tra trạng thái thực tế. Chỉ đánh dấu hoàn tất khi hệ thống xác nhận grant đã mất hiệu lực hoặc đã chuyển sang trạng thái xử lý cần thiết.

## 6. Thực thi TTL ở nhiều lớp

Một quy trình an toàn không nên chỉ dựa vào một bộ đếm thời gian ở portal. Thời hạn cần được thực thi ở các lớp liên quan.

### 6.1. Identity provider

Identity provider có thể giới hạn thời gian token, refresh token và phiên đăng nhập. Cần phân biệt thời gian SSO session với thời gian grant tới một resource. Người dùng vẫn có thể đăng nhập SSO nhưng không còn quyền vào database production.

### 6.2. Authorization service hoặc IAM

Role binding hoặc grant cần có expiration nếu backend hỗ trợ. Nếu không hỗ trợ TTL trực tiếp, IDP cần quản lý grant và thực hiện revoke qua workflow có retry, giám sát và xác minh.

### 6.3. Credential broker và secrets manager

Token hoặc dynamic secret nên có lease/TTL, giới hạn scope và cơ chế revoke. Broker cần lưu quan hệ giữa lease với request và subject để có thể thu hồi đúng credential.

### 6.4. Database, proxy và session

Database user có thể hết hạn nhưng connection pool hoặc session đã mở có thể tiếp tục hoạt động. Cần cấu hình session timeout, đóng connection hoặc revoke session theo khả năng của database/proxy.

### 6.5. Network và service mesh

Network rule tạm hoặc certificate mTLS cần có thời hạn và quy trình cleanup. Gỡ grant ứng dụng không tự động đóng một network path đã được mở ở firewall. Workflow phải thu hồi mọi lớp được tạo bởi yêu cầu.

### 6.6. Runtime và CI/CD

CI token nên chỉ sống trong job cần dùng. Khi job kết thúc, runner phải làm sạch workspace và credential tạm. Workload identity cần được giới hạn theo environment và có cơ chế ngừng cấp token khi workload bị retire.

## 7. Gia hạn quyền (renewal)

Người dùng có thể cần thêm thời gian nếu nhiệm vụ chưa hoàn tất. Gia hạn không nên chỉ là cập nhật `expires_at` mà không kiểm tra lại điều kiện.

Một quy trình renew cần:

1. Xác định grant hoặc lease hiện tại.
2. Xác thực người yêu cầu và kiểm tra họ còn owner hoặc được ủy quyền.
3. Thu thập lý do gia hạn và thời gian bổ sung.
4. Kiểm tra incident/change vẫn còn mở hoặc công việc vẫn hợp lệ.
5. Đánh giá lại policy, scope và TTL tối đa.
6. Yêu cầu approval mới nếu quy tắc yêu cầu.
7. Gia hạn grant/lease hoặc cấp credential mới.
8. Ghi audit liên kết lần cấp ban đầu và lần gia hạn.

### 7.1. Không gia hạn vô hạn

Policy có thể giới hạn số lần renew hoặc tổng thời gian grant. Khi đạt giới hạn, người dùng cần gửi yêu cầu mới hoặc được owner xem xét lại. Điều này tránh việc một quyền tạm biến thành quyền thường trực qua nhiều lần gia hạn tự động.

### 7.2. Gia hạn trước khi hết hạn

Nếu backend hỗ trợ, có thể renew trước thời điểm hết hạn để tránh gián đoạn. Tuy nhiên, hệ thống cần ngăn hai request renew đồng thời tạo ra nhiều lease hoặc credential không được quản lý.

### 7.3. Gia hạn sau khi đã hết hạn

Nếu grant đã hết hạn, không nên hồi sinh credential cũ. Tạo yêu cầu mới hoặc cấp lease mới sau khi đánh giá policy. Điều này tạo ranh giới rõ giữa các phiên và bằng chứng riêng cho mỗi lần cấp.

## 8. Thu hồi sớm và xử lý lỗi revoke

Quyền có thể cần bị thu hồi trước TTL khi:

- Người dùng kết thúc nhiệm vụ hoặc incident.
- Người dùng rời nhóm hoặc thay đổi vai trò.
- Service hoặc workload bị retire.
- Credential có dấu hiệu bị lộ.
- Hành vi truy cập bất thường được phát hiện.
- Owner hoặc security yêu cầu thu hồi.
- Policy hoặc trạng thái môi trường thay đổi.

Revoke có thể gồm nhiều hành động: disable grant, revoke token/lease, đóng session, xóa role binding, thu hồi certificate và gỡ network rule. Cần xác định backend nào có khả năng revoke tức thời và backend nào chỉ chặn lần xác thực tiếp theo.

### 8.1. Idempotency

Revoke nên an toàn khi được gọi nhiều lần. Nếu grant đã bị thu hồi, lần gọi tiếp theo nên xác minh trạng thái và trả kết quả nhất quán thay vì tạo lỗi khó xử lý.

### 8.2. Retry và hàng đợi cleanup

Nếu hệ thống đích tạm thời không khả dụng, lưu revoke task với trạng thái pending, retry có backoff và cảnh báo khi vượt ngưỡng. Không đánh dấu quyền đã thu hồi chỉ vì workflow đã gửi API request.

### 8.3. Xác minh ở hệ thống đích

Kiểm tra role binding, lease, session hoặc credential status tại nguồn có thẩm quyền. Portal status và audit event của chính IDP không đủ nếu backend vẫn chấp nhận credential.

### 8.4. Quy trình khẩn cấp

Khi nghi ngờ credential bị lộ, có thể cần revoke ngay và điều tra sau. Cần có đường khẩn cấp được kiểm soát, danh tính người thực hiện, phạm vi ảnh hưởng, thông báo owner và review sau sự cố. Không dùng cơ chế khẩn cấp như cách bỏ qua workflow thường ngày.

## 9. Ghi nhận bằng chứng thao tác là gì?

Bằng chứng thao tác (operational evidence) là tập dữ liệu đủ để tái dựng một quyết định và hành động đã diễn ra trong hệ thống. Nó giúp trả lời:

- Ai hoặc workload nào đã yêu cầu?
- Ai hoặc policy nào đã cho phép?
- Tài nguyên, môi trường và hành động nào được yêu cầu?
- Quyền nào đã được cấp và trong thời gian nào?
- Hệ thống nào đã thực thi thao tác?
- Kết quả thành công, thất bại hay một phần?
- Khi nào quyền hoặc session được thu hồi?
- Bằng chứng nào cho thấy thao tác đã hoàn tất?

Audit log là một nguồn bằng chứng, nhưng không phải lúc nào cũng đủ. Có thể cần kết hợp approval record, policy decision, IAM event, database audit, deployment event, workflow state và kết quả xác minh. Những nguồn này cần được liên kết bằng request ID, correlation ID, grant ID hoặc session ID.

## 10. Mô hình dữ liệu cho audit evidence

Một event audit nên có schema nhất quán để có thể tìm kiếm, đối chiếu và lưu giữ.

| Trường | Mục đích |
|---|---|
| `event_id` | Định danh duy nhất cho event |
| `event_type` | Loại sự kiện: requested, approved, granted, used, renewed, revoked, verified |
| `occurred_at` | Thời điểm sự kiện xảy ra theo chuẩn thời gian thống nhất |
| `recorded_at` | Thời điểm hệ thống ghi nhận event |
| `request_id` | Liên kết các bước của một yêu cầu |
| `correlation_id` | Liên kết sự kiện qua nhiều dịch vụ |
| `subject_id` | Danh tính người dùng hoặc workload |
| `actor_type` | Human, workload, policy engine hoặc operator |
| `resource_id` | Tài nguyên được truy cập hoặc thay đổi |
| `service_id` / `environment_id` | Dịch vụ và môi trường liên quan |
| `action` / `scope` | Hành động và phạm vi quyền |
| `grant_id` / `lease_id` / `session_id` | Định danh grant hoặc phiên truy cập |
| `expires_at` | Thời điểm quyền hết hạn nếu có |
| `decision` | Allow, deny, approve hoặc reject |
| `policy_version` | Phiên bản policy đã được áp dụng |
| `approver_id` | Người duyệt nếu có |
| `result` | Success, failure, partial hoặc pending |
| `reason_code` | Mã lý do hoặc loại lỗi |
| `evidence_ref` | Tham chiếu tới log, trace, approval hoặc backend event |

Đây là schema minh họa. Tổ chức cần thống nhất tên trường, kiểu dữ liệu, timezone, mã lỗi và quy tắc versioning. Event nên bổ sung trường theo cách tương thích để consumer cũ không bị hỏng khi schema được mở rộng.

### 10.1. Ai là actor?

Không phải mọi thao tác đều do người dùng trực tiếp thực hiện. Một policy engine có thể tự động cho phép; workflow service có thể tạo grant; IAM backend có thể revoke credential. Cần phân biệt requester, approver, executor và resource owner để không gộp mọi vai trò vào một trường `user`.

### 10.2. Thời gian và đồng bộ clock

Event có thể phát sinh ở nhiều hệ thống. Dùng timestamp chuẩn như UTC và đồng bộ clock để giảm sai lệch khi điều tra. Giữ cả thời điểm sự kiện xảy ra và thời điểm hệ thống nhận được sự kiện để nhận biết độ trễ truyền.

### 10.3. Không ghi secret vào evidence

Audit cần định danh credential hoặc secret version, không cần giá trị token, password hay private key. Tránh lưu Authorization header, connection string đầy đủ hoặc nội dung secret trong reason field. Nếu cần tham chiếu, dùng secret ID, lease ID hoặc fingerprint không thể dùng để xác thực.

## 11. Bằng chứng về quyết định và bằng chứng về thực thi

Một yêu cầu được duyệt không chứng minh quyền đã được cấp; quyền đã được cấp không chứng minh nó đã được sử dụng; lệnh revoke được gửi không chứng minh quyền đã mất hiệu lực.

Nên phân biệt các lớp bằng chứng:

| Lớp bằng chứng | Chứng minh điều gì? | Nguồn ví dụ |
|---|---|---|
| Request evidence | Ai yêu cầu gì và vì sao | Portal/API request record |
| Decision evidence | Policy hoặc người có thẩm quyền quyết định thế nào | Policy decision log, approval record |
| Grant evidence | Quyền hoặc credential nào đã được cấp | IAM event, lease record, token issuance metadata |
| Usage evidence | Quyền đã được sử dụng để truy cập hoặc thực hiện action nào | Database audit, API access log, cloud audit event |
| Revocation evidence | Hệ thống đã vô hiệu hóa quyền hoặc credential ra sao | Revoke event, session termination, backend state |
| Verification evidence | Điều kiện cuối đã được xác minh chưa | Read-back state, test kết nối bị từ chối, workflow result |

Với quyền đọc dữ liệu, usage evidence có thể cần ghi nhận resource và action mà không sao chép dữ liệu đã đọc vào audit. Với quyền thay đổi, có thể ghi resource version trước/sau, change ID hoặc digest cấu hình thay vì lưu toàn bộ nội dung nhạy cảm.

## 12. Tính toàn vẹn và lưu giữ bằng chứng

Audit evidence chỉ hữu ích khi có thể tin rằng bản ghi không bị sửa hoặc xóa trái phép.

Các biện pháp có thể áp dụng:

- Ghi log vào hệ thống tập trung với quyền ghi và đọc tách biệt.
- Hạn chế actor có thể xóa hoặc thay đổi audit record.
- Dùng storage có retention lock hoặc immutable retention nếu yêu cầu phù hợp.
- Ký event hoặc dùng hash chain để phát hiện thay đổi nếu mức rủi ro yêu cầu.
- Đồng bộ bản sao sang vùng hoặc tài khoản quản trị độc lập.
- Ghi nhận sequence, timestamp và nguồn phát hành để phát hiện event bị thiếu.
- Theo dõi pipeline ingest và cảnh báo khi audit source ngừng gửi dữ liệu.
- Kiểm thử khả năng truy xuất và phục hồi audit.

Hash chain hoặc chữ ký không tự bảo đảm hệ thống đầu nguồn đã ghi nhận mọi hành động. Cần bảo vệ cả nguồn phát event, pipeline truyền, kho lưu và quy trình truy cập bằng chứng.

### 12.1. Retention theo mục đích

Thời gian lưu giữ cần dựa trên nghĩa vụ pháp lý, kiểm toán, điều tra sự cố và nhu cầu vận hành. Không nên lưu vô hạn mọi dữ liệu chỉ vì có thể. Audit metadata có thể được giữ lâu hơn payload log; dữ liệu nhạy cảm cần thời hạn và quyền truy cập chặt hơn.

### 12.2. Truy cập bằng chứng

Chỉ vai trò được phép mới xem audit chi tiết. Người dùng có thể xem lịch sử yêu cầu của mình; owner có thể xem thao tác trên dịch vụ; security/audit có thể xem phạm vi rộng hơn theo policy. Việc đọc audit nhạy cảm cũng cần được ghi nhận.

### 12.3. Privacy và data minimization

Không đưa dữ liệu cá nhân, payload nghiệp vụ hoặc secret vào audit nếu không cần. Dùng subject ID ổn định hoặc mã hóa/ẩn danh theo chính sách. Khi cần điều tra, có thể liên kết tới nguồn có kiểm soát thay vì sao chép toàn bộ dữ liệu sang audit store.

## 13. Bằng chứng gắn với vòng đời yêu cầu

Một yêu cầu truy cập tạm nên có các sự kiện rõ ràng:

1. `access.requested`: người dùng gửi yêu cầu.
2. `access.validated`: danh tính, owner, scope và policy đã được kiểm tra.
3. `access.approved` hoặc `access.denied`: quyết định được ghi nhận.
4. `access.granted`: grant hoặc credential được cấp ở backend.
5. `access.used`: có hành động truy cập được hệ thống nguồn ghi nhận nếu backend hỗ trợ.
6. `access.renewed`: thời hạn được gia hạn sau khi đánh giá lại.
7. `access.revoke_requested`: workflow bắt đầu thu hồi.
8. `access.revoked`: backend xác nhận quyền/credential đã bị vô hiệu hóa.
9. `access.verified`: kiểm tra sau thu hồi hoặc kết thúc đã đạt.

Không phải mọi hệ thống đều phát được đủ event. Nếu không có usage event, phải ghi rõ giới hạn bằng chứng; không suy luận rằng quyền không được dùng chỉ vì không có log. Cần đánh giá mức độ đầy đủ của audit source trước khi sử dụng dữ liệu cho kết luận kiểm toán.

## 14. Ví dụ: truy cập tạm database production để xử lý incident

Giả sử on-call của `team-finance` cần đọc một số bảng trong database production để điều tra lỗi `invoice-api`.

**Yêu cầu.** On-call đăng nhập SSO với MFA, chọn database và schema cần đọc, nhập incident ID, lý do và thời hạn 30 phút. Người dùng chỉ yêu cầu role read-only.

**Đánh giá.** IDP xác minh danh tính, trạng thái on-call, owner, incident còn mở, môi trường production và policy. Do dữ liệu nhạy cảm, workflow yêu cầu approval của vai trò được chỉ định.

**Cấp quyền.** Sau khi được duyệt, access broker tạo database session hoặc dynamic credential chỉ đọc schema cần thiết. Audit ghi request ID, subject ID, approver, resource ID, scope, lease ID và `expires_at`. Giá trị password/token không được ghi.

**Sử dụng.** Database audit ghi nhận các thao tác đọc theo session ID hoặc database principal. Nếu người dùng thực hiện truy vấn ngoài scope, database từ chối và ghi sự kiện phù hợp.

**Kết thúc.** Khi incident được giải quyết, on-call kết thúc phiên sớm. Broker đóng session; secrets manager revoke lease; IAM grant được thu hồi. Workflow truy vấn backend để xác minh quyền đã mất hiệu lực, rồi ghi `access.revoked` và `access.verified`.

Nếu revoke thất bại vì database tạm thời không khả dụng, yêu cầu không được đánh dấu hoàn tất. Nó chuyển sang trạng thái cleanup pending, có retry và cảnh báo cho owner/security. Quyền còn tồn tại được coi là rủi ro đang xử lý.

## 15. Trạng thái và xử lý yêu cầu

Giao diện và API nên phân biệt quyết định cấp quyền với trạng thái thực thi và thu hồi.

| Trạng thái | Ý nghĩa |
|---|---|
| `submitted` | Yêu cầu đã được gửi |
| `validating` | Đang xác minh danh tính, owner và policy |
| `pending_approval` | Đang chờ người có thẩm quyền |
| `denied` | Yêu cầu bị từ chối |
| `granting` | Đang tạo grant hoặc credential |
| `active` | Quyền đã được cấp và có hiệu lực |
| `renewal_pending` | Đang đánh giá yêu cầu gia hạn |
| `revoke_requested` | Đã nhận yêu cầu thu hồi |
| `revoking` | Backend đang vô hiệu hóa quyền/session |
| `cleanup_pending` | Thu hồi hoặc cleanup chưa hoàn tất, cần retry |
| `revoked` | Backend xác nhận quyền đã bị thu hồi |
| `expired` | TTL đã hết; cần xác minh backend đã ngừng chấp nhận |
| `verified_closed` | Quyền đã kết thúc và bằng chứng xác minh đã được lưu |
| `failed` | Workflow thất bại và cần xử lý tiếp |

Không nên hiển thị `expired` như một trạng thái tương đương `verified_closed` nếu backend chưa được kiểm tra. Credential có thể hết hạn nhưng session đã mở vẫn hoạt động; grant có thể hết TTL ở portal nhưng role binding chưa được xóa.

## 16. API và hợp đồng vận hành

API cấp quyền nên có request ID, thời hạn rõ và trạng thái có thể truy vấn. Ví dụ minh họa:

```http
POST /access-requests
Content-Type: application/json
```

```json
{
  "service_id": "svc-invoice-api",
  "environment": "production",
  "resource_id": "db-invoice-prod",
  "actions": ["database.read"],
  "reason": "Investigate incident INC-2048",
  "requested_ttl_minutes": 30
}
```

Phản hồi có thể trả request ID và trạng thái ban đầu:

```json
{
  "request_id": "ar-7f12",
  "status": "pending_approval",
  "status_url": "/access-requests/ar-7f12"
}
```

Đây là ví dụ minh họa, không phải API schema bắt buộc. API thực tế cần xác thực caller, validate resource/action, giới hạn TTL ở server, chống gửi lặp và ghi audit.

### 16.1. Idempotency

Client có thể retry khi timeout. Dùng idempotency key để một yêu cầu lặp không tạo nhiều grant hoặc approval. Các thao tác grant, renew và revoke cũng cần idempotent.

### 16.2. Không tin TTL từ client

Client có thể gửi thời hạn mong muốn nhưng server phải áp dụng mức tối đa theo policy. Người dùng không được tự tăng TTL bằng cách sửa request hoặc gọi trực tiếp backend.

### 16.3. Đồng hồ và thời gian hết hạn

Dùng thời gian chuẩn UTC và đồng bộ clock giữa các hệ thống. Cần xác định cách xử lý clock skew, token được phát sát thời điểm hết hạn và event đến trễ. Backend nên kiểm tra thời gian hiệu lực theo clock có thẩm quyền của chính nó.

## 17. Đo lường hiệu quả của truy cập tạm và audit

Các chỉ số cần phản ánh tốc độ cấp quyền, khả năng kết thúc quyền và chất lượng bằng chứng.

| Chỉ số | Ý nghĩa |
|---|---|
| JIT fulfillment time | Thời gian từ yêu cầu hợp lệ tới khi grant sẵn sàng |
| Temporary grant coverage | Tỷ lệ quyền nhạy cảm được cấp theo thời hạn thay vì vĩnh viễn |
| Expired grant cleanup rate | Tỷ lệ grant được thu hồi/xác minh đúng hạn |
| Revocation latency | Thời gian từ yêu cầu revoke tới khi backend mất hiệu lực quyền |
| Renewal rate | Tỷ lệ grant cần gia hạn và phân bố theo loại quyền |
| Overdue active grant count | Số grant còn hoạt động sau thời điểm hết hạn dự kiến |
| Audit event completeness | Tỷ lệ yêu cầu có đủ event request, decision, grant và revoke |
| Evidence correlation coverage | Tỷ lệ event liên kết được với request, subject, resource và session |
| Revoke failure rate | Tỷ lệ thu hồi thất bại hoặc cần xử lý thủ công |
| Privileged access duration | Tổng thời gian quyền đặc quyền có hiệu lực |
| Shared credential reduction | Mức giảm credential dùng chung hoặc dài hạn |
| Audit retrieval time | Thời gian cần để truy xuất bằng chứng cho một yêu cầu |

Phân tích theo môi trường, team, resource type và mức rủi ro. Revocation latency cần đo từ lúc quyền mất hiệu lực ở hệ thống đích, không phải lúc portal cập nhật trạng thái. Audit completeness cần phân biệt event không được phát bởi backend với event bị mất trong pipeline ingest.

Không nên tối ưu tỷ lệ tự động cấp quyền mà bỏ qua tỷ lệ revoke lỗi hoặc grant quá hạn. Mục tiêu là quyền được cấp đúng lúc, đúng phạm vi, có thể kết thúc và có bằng chứng đáng tin cậy.

## 18. Những sai lầm thường gặp

**Chỉ đặt TTL ở giao diện.** Backend vẫn có thể chấp nhận token hoặc session sau thời hạn. Hãy thực thi TTL ở IAM, broker, database hoặc hệ thống đích.

**Dùng một TTL cho mọi quyền.** Quyền đọc log và quyền quản trị production có mức rủi ro khác nhau. Hãy phân loại theo resource, action và environment.

**Không đóng session đang hoạt động.** Credential hết hạn không bảo đảm connection cũ bị ngắt. Hãy kiểm tra session và connection pool.

**Tự động gia hạn vô hạn.** Quyền tạm biến thành quyền dài hạn. Hãy giới hạn số lần renew và tổng thời gian.

**Coi lệnh revoke là bằng chứng đã thu hồi.** API có thể timeout hoặc backend chưa áp dụng. Hãy đọc lại trạng thái và xác minh.

**Ghi token vào audit.** Bằng chứng vô tình trở thành kho credential. Chỉ lưu ID, fingerprint hoặc lease reference an toàn.

**Chỉ lưu approval, không lưu kết quả thực thi.** Không biết quyền đã được cấp hay thao tác đã xảy ra. Hãy liên kết decision với grant, usage và revoke events.

**Không đồng bộ thời gian.** Event từ nhiều hệ thống khó sắp xếp chính xác. Hãy dùng UTC, đồng bộ clock và lưu cả occurred_at/recorded_at.

**Lưu audit nhưng không bảo vệ tính toàn vẹn.** Người có quyền quản trị hệ thống có thể xóa dấu vết. Hãy tách quyền, retention và giám sát pipeline.

**Lưu quá nhiều dữ liệu nhạy cảm.** Audit có thể làm lộ payload hoặc thông tin cá nhân. Hãy áp dụng data minimization và phân quyền truy cập evidence.

## 19. Danh sách kiểm tra thiết kế

- [ ] Yêu cầu gắn với subject, resource, action, environment và mục đích.
- [ ] TTL được giới hạn theo policy phía server.
- [ ] Phân biệt grant lifetime, credential TTL, session lifetime và approval validity.
- [ ] Có absolute lifetime và idle timeout khi phù hợp.
- [ ] Scope được giới hạn theo least privilege.
- [ ] Quyền production và thao tác đặc quyền có kiểm soát phù hợp.
- [ ] Approval gắn với nội dung yêu cầu cụ thể.
- [ ] Grant/credential/session được thực thi TTL ở backend liên quan.
- [ ] Renewal được đánh giá lại và không kéo dài vô hạn.
- [ ] Có revoke sớm, retry và cleanup pending khi backend lỗi.
- [ ] Trạng thái expired khác verified_closed.
- [ ] Có kiểm tra session còn hoạt động sau khi credential hết hạn.
- [ ] Audit phân biệt requester, approver, executor và subject.
- [ ] Evidence liên kết request, policy, grant, usage, revoke và verification.
- [ ] Audit không chứa secret hoặc payload nhạy cảm không cần thiết.
- [ ] Có bảo vệ tính toàn vẹn, retention và quyền truy cập evidence.
- [ ] Có đồng bộ thời gian và xử lý event đến trễ.
- [ ] Có metrics về grant quá hạn, revoke latency và audit completeness.

## 20. Bài tập áp dụng

Thiết kế quy trình cấp quyền đọc database staging trong 45 phút và quyền quản trị production trong 20 phút. Với mỗi trường hợp, xác định subject, resource, action, lý do, điều kiện MFA, approval, TTL, session timeout và cách thu hồi sớm.

Tiếp theo, thiết kế event schema để ghi nhận request, decision, grant, usage, renewal, revoke và verification. Chỉ ra trường nào liên kết được các hệ thống và trường nào tuyệt đối không được chứa secret. Mô phỏng trường hợp token đã hết hạn nhưng database session vẫn mở, và trường hợp revoke API timeout. Xác định trạng thái workflow, bằng chứng cần thu thập và cách chứng minh quyền đã thực sự mất hiệu lực.

## Kết luận

Thời hạn truy cập tạm giúp quyền chỉ tồn tại trong khoảng thời gian cần thiết, còn bằng chứng thao tác giúp tổ chức kiểm tra được quyết định và kết quả thực tế. IDP cần áp dụng TTL ở đúng lớp, kết hợp least privilege, JIT approval, session management, renewal có kiểm soát và revoke được xác minh. Audit nên liên kết yêu cầu, quyết định, grant, usage và thu hồi bằng định danh nhất quán, đồng thời bảo vệ tính toàn vẹn và không lưu giá trị secret. Khi hai năng lực được thiết kế cùng nhau, nhóm phát triển có thể tự phục vụ quyền truy cập nhanh hơn mà vẫn duy trì trách nhiệm, khả năng điều tra và kiểm soát vòng đời quyền.
