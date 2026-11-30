# Ngăn chia sẻ ngoài mục đích

> **Chương:** Chia sẻ và tiết lộ dữ liệu  
> **Phạm vi:** Phòng ngừa, phát hiện và xử lý việc **chia sẻ hoặc sử dụng tiếp dữ liệu cá nhân ngoài mục đích đã xác định, được đánh giá và được thông tin phù hợp**. Bài học liên kết giới hạn mục đích với Privacy by Design/Default, tối thiểu hóa, phân quyền, minh bạch, lựa chọn/đồng ý khi cần, quản trị bên nhận, lưu giữ/xóa, quyền chủ thể và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích thế nào là **chia sẻ ngoài mục đích** và vì sao “dữ liệu đã được thu”, “nội bộ công ty”, “đã ký NDA” hoặc “API gọi thành công” không tự chứng minh một luồng chia sẻ được phép.
2. Phân biệt **mục đích thu ban đầu**, **mục đích của bên gửi**, **mục đích bên nhận**, **mục đích dùng tiếp** và một mục đích mới đang chờ đánh giá.
3. Lập quyết định chia sẻ theo **actor, purpose, subject, data fields, resource/tenant scope, recipient, operation, thời điểm, điều kiện và retention**.
4. Thiết kế cơ chế **ngăn chặn trước khi gửi**: registry tin cậy, recipient allowlist, DTO/projection, object authorization, lựa chọn hiệu lực khi cần, giới hạn export và egress policy.
5. Kiểm soát các luồng thường bị bỏ qua: SDK/browser, webhook, queue/retry, ETL, BI/export, log/APM, AI prompt/training, cloud, subprocessor, file/link công khai.
6. Phối hợp **Data Owner, Privacy Owner, Processing Owner, Engineering, Security, Legal, Vendor Owner** để xử lý mục đích mới và thay đổi bên nhận.
7. Viết ví dụ YAML, SQL PostgreSQL, Java 17/Spring Boot và JUnit minh họa việc **không gửi khi policy chưa đủ điều kiện**.
8. Thiết kế bài kiểm tra kỹ thuật và bằng chứng để đánh giá việc gửi đúng người, đúng trường, đúng scope và đúng mục đích ở thời điểm thực tế.
9. Xử lý khi đã chia sẻ sai: dừng luồng, xác định nơi nhận và tác động, kiểm tra nghĩa vụ, phối hợp xóa/hạn chế và ngăn tái diễn.
10. Hiểu rằng **chính sách nội bộ không thay nghĩa vụ pháp lý**, và việc chấp thuận rủi ro không hợp thức hóa mục đích vốn không được phép.

## 1. Tình huống mở đầu: email đăng ký học bị sử dụng cho mục đích khác

Một nền tảng học tập thu email để tạo tài khoản và gửi thông tin về khóa học người dùng đã đăng ký. Dịch vụ có một hệ thống gửi email giao dịch, một công cụ báo cáo và một đối tác quảng cáo.

Đến một ngày, nhóm phát triển thêm tác vụ:

```text
nightly-export
  -> SELECT learner_id, email, learning_progress FROM learners
  -> POST /partner/upload
  -> đối tác dùng để tạo tệp khách hàng quảng cáo
```

Lập luận được đưa ra:

- “Thông tin đã có trong cơ sở dữ liệu.”
- “Đây là dự án của cùng công ty.”
- “Đối tác đã ký hợp đồng bảo mật.”
- “Người dùng đã nhìn thấy chính sách quyền riêng tư.”
- “Dữ liệu được truyền qua HTTPS.”

Không luận điểm nào **tự chứng minh** việc xuất tiến độ học tập sang đối tác quảng cáo nằm trong mục đích và điều kiện xử lý đã được đánh giá.

Cần đặt ra những câu hỏi khác:

- Có **mục đích tiếp thị cụ thể**, căn cứ/điều kiện xử lý và phạm vi đã được duyệt chưa?
- Người dùng được thông tin đúng về loại dữ liệu, bên nhận và hoạt động này thế nào?
- Đối tác có xử lý theo chỉ dẫn hay dùng dữ liệu cho mục đích riêng?
- Có thực sự cần `learning_progress`, hay chỉ cần kênh liên lạc theo điều kiện phù hợp?
- Lựa chọn hoặc quyền phản đối/rút đồng ý có tác động đến luồng này không?
- Có quy tắc giới hạn nơi nhận, thời hạn lưu, onward transfer và xóa không?
- Ai sẽ chịu trách nhiệm phát hiện nếu đối tác sử dụng dữ liệu ngoài phạm vi?

**Ngăn chia sẻ ngoài mục đích** nghĩa là câu trả lời được chuyển thành **điều kiện có thể kiểm chứng và biện pháp thi hành**, thay vì dừng ở lời hứa.

### 1.1. Khái niệm thực hành

Trong bài học này, **chia sẻ ngoài mục đích** là việc làm cho dữ liệu cá nhân đến được người hoặc hệ thống khác, hoặc cho phép họ sử dụng tiếp, **vượt phạm vi mục đích và điều kiện xử lý đã được xác định, đánh giá và áp dụng**.

Đây là khái niệm quản trị thực hành. Việc xác định một hành vi cụ thể có vi phạm pháp luật không phải căn cứ vào nhãn “ngoài mục đích” do kỹ sư đặt, mà cần **đối chiếu luật áp dụng, vai trò các bên và thực tế xử lý**.

### 1.2. Chia sẻ không nhất thiết là gửi dữ liệu ra khỏi tổ chức

Rủi ro có thể phát sinh khi:

- Support chuyển dữ liệu học viên cho Marketing trong cùng pháp nhân.
- Data Scientist đọc một dataset có quyền rồi dùng để huấn luyện mô hình cho nhiệm vụ khác.
- Hệ thống phân tích nội bộ xuất danh sách người học cho một nhóm không có nhiệm vụ.
- Nhà cung cấp được cấp quyền hỗ trợ từ xa mà không giới hạn dữ liệu hoặc thời gian.
- SDK trên trình duyệt gửi sự kiện cho bên thứ ba trước khi backend kiểm tra điều kiện.

Nơi phát sinh không quyết định đúng/sai. **Mục đích, vai trò, dữ liệu, người nhận và điều kiện** mới là trọng tâm.

## 2. Phân biệt năm lớp mục đích trong một luồng chia sẻ

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Mục đích thu ban đầu** | Vì sao tổ chức thu/nhận dữ liệu? | Tạo tài khoản và hỗ trợ học tập |
| **Mục đích bên gửi** | Vì sao service/bộ phận chuyển dữ liệu? | Gửi thông báo về khóa đã đăng ký |
| **Mục đích bên nhận** | Bên nhận xử lý để thực hiện việc gì? | Gửi email giao dịch theo phạm vi dịch vụ |
| **Mục đích sử dụng tiếp** | Sau khi nhận, dữ liệu có được dùng cho việc khác? | Vendor phân tích hiệu suất thư bằng log; cần kiểm tra phạm vi |
| **Mục đích mới được đề xuất** | Một hoạt động chưa nằm trong phạm vi hiện hành? | Dùng dữ liệu học tập để chạy chiến dịch quảng cáo |

Không nên dùng `purpose=service_improvement` làm nhãn chung cho cả năm lớp. Một bên có thể là **processor cho mục đích gửi email**, nhưng có thể có vai trò/điều kiện khác nếu thực hiện **mục đích riêng**. Vai trò pháp lý phải đánh giá **theo hoạt động thực tế**, không theo nhãn “vendor”.

### 2.1. Mục đích đã công bố không tự tạo quyền

**Privacy notice** là phương tiện minh bạch theo nghĩa vụ áp dụng. Nó không tự thay:

- Căn cứ và điều kiện xử lý;
- Tính cần thiết của từng trường;
- Giới hạn người nhận và sử dụng tiếp;
- Quyền của chủ thể;
- Điều kiện về chuyển dữ liệu, bảo mật hoặc đánh giá tác động.

Việc thêm một câu rộng “có thể chia sẻ với đối tác để cải thiện dịch vụ” không tự biến mọi luồng quảng cáo, AI và profiling thành hoạt động được phép.

### 2.2. Không đồng nhất mục đích với consent

Có hoạt động dựa trên consent, có hoạt động có căn cứ khác theo luật áp dụng. Vì vậy:

- Nếu một hoạt động **thực sự cần consent**, phải kiểm tra phạm vi, hiệu lực và trạng thái của **đúng chủ thể, đúng purpose**.
- Nếu hoạt động được đánh giá theo **căn cứ độc lập**, không tự phụ thuộc vào checkbox consent tiếp thị.
- Việc người dùng chấp nhận điều khoản dịch vụ không tự là bằng chứng đồng ý với mọi hoạt động tiếp thị hoặc chia sẻ khác mục đích.

Phải tránh cả hai thái cực: **tự chia sẻ bất kỳ thứ gì khi có dữ liệu** và **tự coi mọi hoạt động là bất hợp lệ khi thiếu consent**.

## 3. Ba hình thức chia sẻ ngoài mục đích phổ biến

### 3.1. Purpose creep – mục đích bị mở rộng dần

Một tập dữ liệu ban đầu chỉ phục vụ hỗ trợ kỹ thuật, sau đó lần lượt được dùng cho báo cáo marketing, chấm điểm khách hàng, đào tạo AI và kết hợp với dữ liệu bên ngoài. Mỗi thay đổi được coi là “nhỏ”, nên không ai thực hiện đánh giá toàn tuyến.

**Cách ngăn:** purpose registry với owner, phiên bản, field mapping, trigger review; mỗi mục đích mới phải được so sánh với phạm vi hiện hành và điều kiện áp dụng **trước khi bật**.

### 3.2. Recipient drift – người nhận thay đổi

Một SDK được nâng cấp và gửi thêm `hashedEmail`, `deviceId`; một vendor thêm subprocessor; một đối tác chuyển dữ liệu sang vùng xử lý khác; quyền remote support mở rộng.

**Cách ngăn:** recipient inventory và egress kiểm chứng thực tế; review khi thay vendor, endpoint, SDK, subprocessor, vị trí hoặc quyền dùng tiếp.

### 3.3. Field drift – dữ liệu gửi ngày càng nhiều

Lúc đầu sender chỉ gửi `email` và `ticketRef`. Một kỹ sư đổi payload sang nguyên `CustomerEntity`, và sau đó entity được bổ sung `healthNote`, `riskScore`, `birthDate`.

**Cách ngăn:** DTO allowlist theo recipient, query/projection chọn trường cần, contract test so sánh **tập field chính xác**, không chỉ kiểm tra HTTP 200.

### 3.4. Scope drift – từ một hồ sơ sang cả kho dữ liệu

Nhân viên có quyền xem một ticket được cấp chức năng `export-all`, hoặc worker báo cáo theo một khóa học chuyển thành job quét mọi tenant.

**Cách ngăn:** phân biệt quyền `READ_ONE`, `LIST`, `BULK_EXPORT`; giới hạn tenant, bản ghi, số lượng và thời điểm. **Read permission không tự bao gồm bulk disclosure.**

## 4. Quy tắc quyết định: chia sẻ đúng mục đích cần những điều kiện nào?

Có thể mô tả một yêu cầu:

```text
ShareRequest(
  actor, sender_activity, sender_purpose,
  subject_scope, resource_scope, data_fields,
  operation, recipient, recipient_purpose,
  current_conditions, time
)
```

Một kết quả `PERMIT` chỉ được hiểu là **được thực hiện đúng phạm vi đã đánh giá**, không phải cấp giấy phép mở rộng dữ liệu tùy ý.

| Chiều | Kiểm tra | Dấu hiệu cần chặn/review |
| --- | --- | --- |
| Principal/actor | Service/người gọi có danh tính đáng tin cậy? | Client tự chọn role/service ID |
| Mục đích bên gửi | Activity đã duyệt còn hiệu lực? | Purpose chưa có hoặc quá chung |
| Mục đích bên nhận | Vendor thực sự dùng để làm gì? | Có quảng cáo/training riêng chưa xem xét |
| Nhóm chủ thể | Ai bị ảnh hưởng? | Xuất cả người chưa tham gia hoạt động |
| Resource/tenant | Chỉ những record có quyền? | Chéo tenant, mọi account |
| Field | Chỉ trường cần cho recipient? | `SELECT *`, entity serialization |
| Operation | Gửi một bản ghi hay export hàng loạt? | Bulk quyền rộng từ role đọc |
| Điều kiện | Notice, căn cứ, choice, hợp đồng, rủi ro phù hợp? | Pending review bị coi là approved |
| Nơi nhận | Endpoint, service identity, region, onward? | URL động hoặc subprocessor mới |
| Thời gian | Policy, nhiệm vụ, trạng thái còn hiệu lực? | Queue retry dùng quyết định cũ |
| Vòng đời | Lưu, xóa, quyền, incident handling? | Vendor giữ mãi hoặc dùng tiếp không giới hạn |

### 4.1. Bốn trạng thái quyết định hữu ích

| Trạng thái | Ý nghĩa | Hành vi được khuyến nghị |
| --- | --- | --- |
| `PERMIT_SCOPED` | Đủ điều kiện cho trường, record, recipient và purpose cụ thể | Thực hiện qua adapter đúng scope; audit tối thiểu |
| `CONDITIONAL` | Có điều kiện bổ sung chưa được chứng minh tại thời điểm gọi | Không gửi trước khi kiểm tra và đáp ứng |
| `REVIEW_REQUIRED` | Chưa rõ mục đích, căn cứ, nơi nhận hoặc quyền dùng tiếp | Không gửi trong luồng mới; chuyển review |
| `DENY` | Ngoài phạm vi đã xác định hoặc không được cho phép | Chặn và cung cấp quy trình đề xuất thay đổi |

`REVIEW_REQUIRED` không tự đồng nghĩa đã xảy ra vi phạm. Nó cũng **không phải `PERMIT`**.

### 4.2. Fail-closed có phạm vi

Với **luồng chia sẻ tùy chọn mới**, thiếu policy thì không gửi. Nhưng một hệ thống không nên để lỗi của preference marketing **tự chặn giao dịch có căn cứ độc lập** nếu nó có policy riêng. Cần xây **các gate tách biệt theo từng mục đích**, không phải một biến `allowAllDataUse`.

## 5. Quy trình sáu bước ngăn chia sẻ ngoài mục đích

### Bước 1 – Xác định data flow và mục đích

Viết một câu rõ ràng về hoạt động bên gửi và bên nhận, ví dụ:

> “Ticket Service gửi email và mã vé của đúng đăng ký tới nhà cung cấp gửi thư được duyệt để gửi vé điện tử cho người đăng ký.”

Không dùng “để tối ưu trải nghiệm” nếu không thể liên kết tới trường, đối tượng và đầu ra cụ thể.

### Bước 2 – Chứng minh từng field và từng recipient cần thiết

- Nếu không gửi `birthDate`, việc giao vé có thất bại không?
- Có thể dùng mã vé thay hồ sơ đầy đủ?
- Có thể tính aggregate nội bộ rồi chia sẻ số lượng?
- Có cần gửi liên tục hay chỉ một event?
- Có thể thực hiện xử lý tại nguồn thay chuyển dữ liệu thô?
- Bên nhận có cần dữ liệu định danh hay chỉ dấu hiệu yes/no?

Đây là **data minimization trước khi chia sẻ**. Một trường cần cho nội bộ không tự cần cho bên nhận.

### Bước 3 – Kiểm tra điều kiện pháp lý và quyền của cá nhân

Tùy luật áp dụng cần xem cơ sở, thông báo, quyền, sự đồng ý/lựa chọn nếu cần, dữ liệu nhạy cảm, nhóm dễ bị tổn thương, vai trò của bên nhận, chuyển dữ liệu và đánh giá tác động.

**Không suy rằng hợp đồng, HTTPS hoặc privacy notice thay thế việc đáp ứng điều kiện luật.** Cũng không giả định tất cả các trường hợp phải dựa vào consent.

### Bước 4 – Chốt data contract và trách nhiệm

Quy định field allowlist, operation, record/tenant scope, recipient endpoint, purpose, điều kiện dùng tiếp, retention, subprocessor, quyền, incident response và owner.

### Bước 5 – Thực thi ở code và hạ tầng

- Identity, authorization và purpose gate.
- Typed payload, scoped query, field allowlist.
- Endpoint/recipient allowlist và egress controls.
- Cơ chế kiểm tra choice tại thời điểm gửi khi phải áp dụng.
- Không cho SDK hoặc worker vượt policy.
- Audit metadata, test hợp đồng, network và rights.

### Bước 6 – Đối soát và rà soát theo thay đổi

So sánh **policy ↔ data flow ↔ outbound events ↔ vendor contract ↔ rights outcomes**. Khi field, mục đích, vendor, region, SDK hoặc luật thay đổi, mở lại quy trình đánh giá. Không giữ trạng thái `APPROVED` vĩnh viễn.

## 6. Ma trận mục đích gửi và nhận trong nền tảng học tập

| Activity | Mục đích bên gửi | Recipient | Mục đích nhận được xem xét | Dữ liệu tối thiểu dự kiến | Điểm chặn |
| --- | --- | --- | --- | --- | --- |
| Gửi email đăng ký | Xác nhận khóa đã chọn | Transactional Email Sender | Gửi thư theo nhiệm vụ | Email, mã sự kiện/đăng ký | Purpose/recipient/DTO |
| Gửi bản tin tùy chọn | Thông tin khóa mới | Marketing Sender | Gửi marketing theo điều kiện | Email và scope lựa chọn | Choice/basis gate, send-time |
| Thống kê hoàn thành | Đếm tỷ lệ hoàn thành | Internal BI | Hiển thị aggregate | Course, tuần, số lượng | Query/aggregation, access |
| Phát hiện gian lận | Bảo vệ tài khoản | Security Service | Điều tra metadata bất thường | Event và thông tin cần | Retention, role, purpose |
| Hỗ trợ ticket | Giải quyết yêu cầu | Assigned Support | Xem dữ liệu liên quan ticket | Trạng thái, dữ liệu chẩn đoán | Ticket/resource/field scope |
| Tích hợp AI mới | Gợi ý bài học | AI Vendor | Chưa xác minh inference/training | Chưa xác định | `REVIEW_REQUIRED`, chưa gửi |
| Web analytics | Thống kê event cần thiết | SDK Provider | Theo hợp đồng và cấu hình | Event được duyệt | SDK/network gate |
| Xuất hồ sơ cho đối tác | Mục đích kinh doanh mới | Partner | Có thể dùng mục đích riêng | Chưa chứng minh | Review role, basis, rights |
| Công khai bảng xếp hạng | Công bố thành tích | Người xem công khai | Xem nội dung công khai | Chỉ trường và chủ thể phù hợp | Public disclosure review |

Đây là **mô hình giảng dạy**, không kết luận mọi nhà cung cấp hoặc chức năng đều có cùng căn cứ pháp lý. Một use case chỉ được mở sau khi các điều kiện liên quan được xác minh.

## 7. Để purpose gate thực thi đúng, dữ liệu đầu vào phải đáng tin

Một kiểm tra sau đây không bảo vệ được mục đích:

```json
{
  "purpose": "security_investigation",
  "recipientUrl": "https://arbitrary.example.test/upload",
  "includeAllFields": true
}
```

Nếu client được tự chọn `purpose` hoặc endpoint, kẻ gọi có thể gắn một nhãn quyền cao hơn và chuyển dữ liệu tới đích bất kỳ.

### 7.1. Ràng buộc purpose phía server

- Route/worker identity có những purpose đã được review trong policy registry.
- Service lấy actor, tenant, subject/resource context từ nguồn tin cậy.
- Recipient ID được tra từ danh mục đã được phê duyệt, không chuyển URL thô từ client vào HTTP client.
- `PERMIT` cần kiểm tra đúng **operation và field**, không chỉ purpose string.
- Phân quyền đọc bản ghi riêng với quyền chia sẻ ra ngoài.
- Nếu policy hết hạn hoặc recipient suspended, worker không tự dùng allow cache cũ.

Đừng coi một JWT có `scope=data:read` là bằng chứng mọi mục đích chia sẻ đều hợp lệ. JWT chỉ có thể là một phần của phân quyền, không thay hồ sơ mục đích/điều kiện xử lý.

## 8. Kiểm soát người nhận: allowlist phải có danh tính và phạm vi

Một recipient allowlist nên xác định:

```text
recipient_id
legal_entity / service identity
approved purpose(s)
endpoint / audience / authentication profile
allowed operations
allowed fields / categories
resource and subject scope
onward-use policy
approval state / version / expiry
processing locations / vendor review
retention / rights workflow
```

### 8.1. Không chỉ allowlist hostname

Hostname có thể đổi, dùng chung hạ tầng hoặc dẫn tới một dịch vụ có quyền xử lý khác. Cần kết hợp, tùy kiến trúc:

- Recipient ID và endpoint cấu hình từ phía server.
- Kiểm tra DNS/redirect/network phù hợp để giảm SSRF và đích ngoài ý muốn.
- Authentication, certificate, service audience/credential.
- Egress proxy/network policy, DNS allowlist khi hợp lý.
- Cơ chế kiểm tra field và scope **trước khi gửi**.
- Kiểm tra vendor/subprocessor/region khi có thay đổi.
- Test bất kỳ redirects hoặc retry không làm chuyển sang đích chưa duyệt.

**Security của kênh truyền không thay privacy của hoạt động**. TLS có thể mã hóa đúng một payload sai người nhận.

### 8.2. Cảnh báo về use case công khai

Một public link không có “recipient ID” cụ thể. Nếu xuất bản thông tin người học cho bất kỳ ai có URL, nguy cơ bao gồm search cache, screenshot và sao chép. Cần quy trình riêng cho **công khai**, không lấy approval gửi cho giảng viên rồi suy được công khai.

## 9. Payload tối thiểu: ưu tiên DTO/projection thay entity

Một entity có thể chứa những trường phục vụ nhiều mục đích:

```text
RegistrationEntity:
  id
  eventId
  attendeeEmail
  phone
  birthDate
  ticketReference
  address
  internalNotes
  learningProgress
  fraudRiskFlag
```

Vendor giao vé điện tử có thể chỉ cần:

```java
import java.util.UUID;

public record TicketEmailPayload(
    String attendeeEmail,
    UUID ticketReference,
    String eventTitle
) {}
```

**Không serialize `RegistrationEntity`** chỉ vì framework hỗ trợ chuyển nó sang JSON rất dễ. Trường mới được thêm vào entity không được tự động trở thành trường mới của vendor.

### 9.1. Lọc theo hàng trước khi serialize

Nếu sender có nhiệm vụ gửi một vé của một chủ thể, repository không nên đọc tất cả người đăng ký.

```sql
-- Truy vấn minh họa: tenant/registration lấy từ server-side context.
SELECT attendee_email, ticket_reference, event_title
FROM authorized_ticket_delivery_view
WHERE tenant_id = :trusted_tenant_id
  AND registration_id = :authorized_registration_id;
```

`authorized_ticket_delivery_view` là view giả định đã được thiết kế theo scope thực tế. Trong production phải kiểm tra chủ thể, quyền gọi, quan hệ đơn hàng và purpose; biến `:trusted_tenant_id` không lấy tùy ý từ request.

### 9.2. Một tập ID pseudonym không tự là ẩn danh

Nếu đối tác nhận UUID bền vững hoặc `SHA256(email)` và có thể liên kết với người thật, dữ liệu vẫn có thể mang tính cá nhân. Phải đánh giá khả năng liên kết và mục đích thực, không chỉ việc đã xóa trường tên.

## 10. Kiến trúc end-to-end ngăn chia sẻ ngoài mục đích

```mermaid
flowchart TD
    REQUEST[App / Worker yêu cầu chia sẻ] --> AUTH[Authenticated actor + scoped task]
    AUTH --> PEP[Sharing Enforcement Gateway]
    PEP --> PDP[Policy Decision Point]
    REG[Approved purpose + recipient registry] -.-> PDP
    IAM[Identity / Resource / Tenant Scope] -.-> PDP
    CHOICE[Choice + Rights State khi cần] -.-> PDP
    PDP -->|DENY / REVIEW_REQUIRED| STOP[Không phát dữ liệu]
    PDP -->|PERMIT có điều kiện| DATA[Scoped Query + Projection]
    DATA --> DTO[Typed DTO + exact field allowlist]
    DTO --> OUT[Approved recipient adapter + egress]
    OUT --> VENDOR[Recipient / Vendor]
    VENDOR --> SUB[Subprocessor theo phạm vi đã review]
    PEP --> AUDIT[Minimal decision audit]
    OUT --> AUDIT
    VENDOR --> RIGHTS[Rights / Retention / Incident Workflow]
    AUDIT --> MON[QA, Policy Recertification, Drift Detection]
    MON --> REG
```

### 10.1. Policy Decision Point (PDP) và Enforcement Point (PEP)

- **PDP:** đánh giá liệu yêu cầu chia sẻ có phù hợp với policy đã được xác minh không.
- **PEP:** chặn hoặc thực hiện quyết định tại nơi dữ liệu rời phạm vi, đi qua API, SDK, queue hoặc export.
- **Data contract:** xác định những trường, bản ghi và operation thực tế được phép.
- **Audit/monitoring:** theo dõi việc chấp hành và bất thường.

Một PDP xuất `PERMIT` không có giá trị nếu PEP tiếp tục gửi nguyên entity hoặc cho phép recipient URL động. **Quyết định và thực thi phải cùng scope**.

### 10.2. Nhiều PEP thay vì một lớp ở gateway

Chỉ đặt gate ở API gateway không đủ nếu:

- Web SDK gửi dữ liệu trực tiếp.
- Notebook truy cập warehouse từ service account khác.
- Worker gửi event từ queue mà không gọi API gateway.
- Database export hoặc BI tool dùng kết nối riêng.
- Nhân viên tải CSV rồi gửi qua email.
- Admin tạo public bucket hoặc file link.

Cần chặn tại **điểm có khả năng tiết lộ dữ liệu**, kết hợp IAM, data-layer policies, network, DLP khi phù hợp, vendor và quy trình người dùng.

## 11. YAML: mô tả policy chia sẻ có phạm vi, chưa phê duyệt

Mẫu sau dành cho **học tập**, không phải dữ liệu đầu vào đủ để chạy trong production. Các giá trị `PENDING` cho thấy những việc còn phải hoàn tất.

```yaml
sharing_policy_id: ticket-email-disclosure-v1
processing_activity_id: deliver_registered_ticket
sender_purpose_id: deliver_electronic_ticket
recipient_purpose_id: send_transactional_ticket_email
owner:
  processing_owner: event-product-owner
  data_owner: registration-data-owner
  privacy_owner: privacy-program-owner
  technical_custodian: ticket-service-team
approval:
  state: DRAFT
  approved_by: null
  approved_at: null
  effective_from: null
  effective_until: null
actor:
  service_id: ticket-sender-service
  allowed_operation: SEND_ONE
recipient:
  id: reviewed-ticket-email-provider
  legal_role_review_ref: PENDING_ROLE_REVIEW
  endpoint_registry_ref: PENDING_TRUSTED_ENDPOINT
  independent_use_allowed: false
  onward_recipients_ref: PENDING_VENDOR_REVIEW
data:
  subject_groups:
    - event_attendees
  allowed_fields:
    - attendee_email
    - ticket_reference
    - event_title
  record_scope: one_authorized_registration
  prohibited_fields:
    - birth_date
    - learning_progress
    - health_note
conditions:
  lawful_processing_review_ref: PENDING_LEGAL_REVIEW
  notice_ref: PENDING_NOTICE_REVIEW
  subject_choice_rule: evaluate_if_applicable
  rights_state_check: scope_specific
  risk_screening_ref: PENDING_SCREENING
  retention_policy_ref: PENDING_RETENTION
  vendor_agreement_ref: PENDING_AGREEMENT
  transfer_location_review_ref: PENDING_LOCATION_REVIEW
audit:
  emit_decision_metadata: true
  include_payload: false
review_triggers:
  - new_recipient
  - new_data_field
  - new_purpose
  - changed_subprocessor
  - changed_location
  - changed_retention
  - new_ai_or_sdk_use
```

### 11.1. Chính sách chỉ có hiệu lực khi được duyệt đúng quyền

Không để service account tự thêm `APPROVED` hoặc tự chỉnh `allowed_fields` rồi gửi dữ liệu. Cần có:

- Người/cấp có thẩm quyền chốt scope.
- Review Privacy/Legal và nghiệp vụ khi cần.
- Đường xác thực nguồn policy, kiểm soát sửa và lịch sử phiên bản.
- Thời điểm hiệu lực, hết hạn, suspend và revoke.
- Cơ chế đồng bộ tới runtime, test và kiểm tra cache.
- Quy tắc xử lý khi registry lỗi hoặc dữ liệu review chưa hoàn tất.

`DRAFT` hoặc `PENDING` **không phải** quyết định chia sẻ được phép.

## 12. PostgreSQL: lưu policy và truy xuất những hoạt động cần rà soát

Ví dụ schema quản trị chỉ lưu **metadata**, không lưu bản sao thông tin học viên:

```sql
CREATE TABLE disclosure_recipient (
    recipient_id TEXT PRIMARY KEY,
    legal_entity_ref TEXT,
    approved_endpoint_ref TEXT,
    active BOOLEAN NOT NULL DEFAULT FALSE,
    last_reviewed_at TIMESTAMPTZ
);

CREATE TABLE disclosure_activity (
    activity_id TEXT PRIMARY KEY,
    sender_purpose_id TEXT NOT NULL,
    recipient_purpose_id TEXT NOT NULL,
    recipient_id TEXT NOT NULL REFERENCES disclosure_recipient(recipient_id),
    data_owner TEXT NOT NULL,
    privacy_owner TEXT NOT NULL,
    approval_state TEXT NOT NULL CHECK (
        approval_state IN ('DRAFT', 'UNDER_REVIEW',
                           'APPROVED', 'SUSPENDED', 'RETIRED')
    ),
    legal_review_ref TEXT,
    notice_review_ref TEXT,
    agreement_ref TEXT,
    retention_ref TEXT,
    approved_at TIMESTAMPTZ,
    effective_from TIMESTAMPTZ,
    effective_until TIMESTAMPTZ
);

CREATE TABLE disclosure_allowed_field (
    activity_id TEXT NOT NULL
        REFERENCES disclosure_activity(activity_id),
    field_key TEXT NOT NULL,
    PRIMARY KEY (activity_id, field_key)
);

CREATE TABLE disclosure_decision_audit (
    decision_id UUID PRIMARY KEY,
    activity_id TEXT NOT NULL,
    actor_reference TEXT NOT NULL,
    recipient_reference TEXT NOT NULL,
    operation_name TEXT NOT NULL,
    policy_version TEXT,
    outcome TEXT NOT NULL CHECK (
        outcome IN ('PERMIT', 'DENY', 'REVIEW_REQUIRED')
    ),
    reason_code TEXT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL
);
```

Đây **chưa phải** schema đầy đủ cho production: phải bổ sung versioning/approval immutable history, quyền sửa, tenant scope, subject groups, recipient/field conditions, onward transfers, jurisdictions, choice state, retention và audit controls theo thiết kế thực.

### 12.1. Tìm sharing activity đã duyệt nhưng recipient bị vô hiệu hóa

```sql
SELECT a.activity_id, a.recipient_id,
       a.sender_purpose_id, a.recipient_purpose_id
FROM disclosure_activity a
JOIN disclosure_recipient r
  ON r.recipient_id = a.recipient_id
WHERE a.approval_state = 'APPROVED'
  AND r.active = FALSE;
```

Kết quả là **cảnh báo metadata**. Nó không tự xác nhận data đang được truyền. Phải so sánh với egress/network, token vendor, jobs và logs.

### 12.2. Tìm rule đã quá hạn nhưng chưa retired

```sql
SELECT activity_id, recipient_id, effective_until
FROM disclosure_activity
WHERE approval_state = 'APPROVED'
  AND effective_until IS NOT NULL
  AND effective_until <= CURRENT_TIMESTAMP;
```

Nếu policy hết hiệu lực, runtime phải chặn **luồng mới theo policy đó**. Không chỉ đổi status trong dashboard rồi để worker dùng một allow cache nhiều ngày.

### 12.3. Phát hiện approved activity thiếu tham chiếu bắt buộc theo policy nội bộ

```sql
SELECT activity_id, data_owner, privacy_owner
FROM disclosure_activity
WHERE approval_state = 'APPROVED'
  AND (
    legal_review_ref IS NULL
    OR retention_ref IS NULL
    OR approved_at IS NULL
    OR effective_from IS NULL
  );
```

Truy vấn chỉ tìm những hồ sơ có **metadata chưa hoàn chỉnh theo mô hình mẫu**. Không thể từ đó kết luận vi phạm luật; trong production có thể phải hỗ trợ `NOT_APPLICABLE_WITH_REASON` theo điều kiện và thẩm quyền, thay vì ép mọi hoạt động có một kiểu văn bản như nhau.

## 13. Java/Spring Boot: không phát dữ liệu nếu policy không cho phép

Những đoạn code dưới đây minh họa một **lát cắt kiến trúc Java 17/Spring Boot**, không phải dự án biên dịch độc lập. Các interface, bean, policy object, identity và transport phải được triển khai theo ứng dụng thật. Ví dụ đặc biệt phân biệt **actor** (service đang xử lý) với **subject** (người có dữ liệu).

### 13.1. Mô hình request và kết quả quyết định

```java
import java.util.Set;

public enum ShareDecision {
    PERMIT, DENY, REVIEW_REQUIRED
}

public record ShareContext(
    String sharingActivityId,
    String actorServiceId,
    String purposeId,
    String subjectReference,
    String tenantReference,
    String resourceReference,
    String recipientId,
    String operation,
    Set<String> requestedFields
) {}

public record ShareDecisionResult(
    ShareDecision decision,
    String reasonCode,
    String approvedPolicyVersion
) {}
```

Trong production các reference cần được bảo vệ theo mức nhạy cảm; không log toàn bộ request hoặc copy các field cá nhân khi chỉ cần metadata để ra quyết định.

### 13.2. Những interface kiểm tra từng giới hạn

```java
import java.util.Optional;
import java.util.Set;

public interface SharingPolicyCatalog {
    Optional<ApprovedSharePolicy> findCurrentlyApproved(
        String sharingActivityId);
}

public interface ApprovedSharePolicy {
    String version();
    boolean actorAllowed(String actorServiceId);
    boolean purposeAllowed(String senderPurposeId);
    boolean recipientAllowed(String recipientId);
    boolean operationAllowed(String operation);
    Set<String> allowedFields();
    boolean requiresSubjectChoice();
}

public interface ShareResourceAuthorization {
    boolean canShare(String actorServiceId,
                     String tenantReference,
                     String resourceReference,
                     String subjectReference);
}

public interface SubjectChoicePolicy {
    boolean satisfiesCurrentRequirements(
        String subjectReference,
        String purposeId,
        String recipientId);
}
```

Trong hệ thống thực, kiểm tra choice cần xem **đúng chủ thể và phạm vi của quyết định**, không chỉ `actorServiceId` của worker. Ngoài consent, có thể cần kiểm tra trạng thái hạn chế/phản đối/retention theo loại mục đích; các interface là **mẫu để thêm đúng điều kiện**, không tự tuyên bố đáp ứng pháp luật.

### 13.3. Policy Decision Point với kiểm tra trường và tài nguyên

```java
import java.util.Set;
import org.springframework.stereotype.Service;

@Service
public class SharePolicyService {
    private final SharingPolicyCatalog catalog;
    private final ShareResourceAuthorization resources;
    private final SubjectChoicePolicy choices;

    public SharePolicyService(
            SharingPolicyCatalog catalog,
            ShareResourceAuthorization resources,
            SubjectChoicePolicy choices) {
        this.catalog = catalog;
        this.resources = resources;
        this.choices = choices;
    }

    public ShareDecisionResult evaluate(ShareContext c) {
        if (c == null
                || c.sharingActivityId() == null
                || c.actorServiceId() == null
                || c.purposeId() == null
                || c.subjectReference() == null
                || c.tenantReference() == null
                || c.resourceReference() == null
                || c.recipientId() == null
                || c.operation() == null
                || c.requestedFields() == null) {
            return deny("INVALID_CONTEXT");
        }

        var p = catalog.findCurrentlyApproved(
            c.sharingActivityId()).orElse(null);
        if (p == null) {
            return new ShareDecisionResult(
                ShareDecision.REVIEW_REQUIRED,
                "NO_ACTIVE_APPROVED_POLICY", "none");
        }

        if (!p.actorAllowed(c.actorServiceId())
                || !p.purposeAllowed(c.purposeId())
                || !p.recipientAllowed(c.recipientId())
                || !p.operationAllowed(c.operation())) {
            return deny("PURPOSE_ACTOR_RECIPIENT_OR_OPERATION");
        }

        if (!p.allowedFields().containsAll(
                c.requestedFields())) {
            return deny("FIELD_OUT_OF_SCOPE");
        }

        if (!resources.canShare(
                c.actorServiceId(),
                c.tenantReference(),
                c.resourceReference(),
                c.subjectReference())) {
            return deny("RESOURCE_OUT_OF_SCOPE");
        }

        if (p.requiresSubjectChoice()
                && !choices.satisfiesCurrentRequirements(
                    c.subjectReference(),
                    c.purposeId(),
                    c.recipientId())) {
            return deny("SUBJECT_CHOICE_NOT_SATISFIED");
        }

        return new ShareDecisionResult(
            ShareDecision.PERMIT,
            "SCOPED_RULES_PASSED", p.version());
    }

    private static ShareDecisionResult deny(String code) {
        return new ShareDecisionResult(
            ShareDecision.DENY, code, "none");
    }
}
```

**Không hiểu ví dụ trên là một legal compliance engine.** Nó thiếu những chính sách cần bổ sung ở ứng dụng thật, ví dụ:

- `findCurrentlyApproved` phải xác minh approval authority, policy version, hiệu lực và integrity.
- Service ID lấy từ service identity đã xác thực, không tin JSON từ client.
- Resource checker phải biết quan hệ tenant, subject, row scope và quyền của nhiệm vụ.
- Choice checker chỉ chạy khi mục đích và luật thực sự đặt ra điều kiện lựa chọn; không áp dụng consent gate cho mọi hoạt động.
- Policy cần kiểm tra trạng thái quyền khác (restriction/objection), recipient contract, địa bàn và onward use khi phù hợp.
- `PERMIT` chỉ cho **trường được xét**; data layer phải trả đúng trường, không full entity.
- Với số lượng lớn bản ghi, cần kiểm soát bulk operation, giới hạn batch và kiểm tra quyền cho từng subject/resource theo mô hình đã duyệt.
- Policy và choice có thể thay đổi; cần giải quyết TOCTOU, cache, retry và tính mới tại send-time theo rủi ro.
- Audit metadata có giới hạn, không ghi full payload PII.

### 13.4. Adapter gửi không nhận URL tùy ý

```java
import java.util.UUID;
import org.springframework.stereotype.Service;
import java.util.Set;

@Service
public class TicketDispatchService {
    private final SharePolicyService sharePolicy;
    private final TicketDeliveryReader deliveryReader;
    private final ApprovedTicketEmailSender approvedSender;

    public TicketDispatchService(
            SharePolicyService sharePolicy,
            TicketDeliveryReader deliveryReader,
            ApprovedTicketEmailSender approvedSender) {
        this.sharePolicy = sharePolicy;
        this.deliveryReader = deliveryReader;
        this.approvedSender = approvedSender;
    }

    public void sendTicket(
            AuthenticatedServiceIdentity actor,
            UUID tenantId,
            UUID registrationId,
            String verifiedSubjectRef) {

        var context = new ShareContext(
            "ticket-email-disclosure-v1",
            actor.serviceId(),
            "deliver_electronic_ticket",
            verifiedSubjectRef,
            tenantId.toString(),
            registrationId.toString(),
            "reviewed-ticket-email-provider",
            "SEND_ONE",
            Set.of("attendee_email",
                   "ticket_reference",
                   "event_title")
        );

        var decision = sharePolicy.evaluate(context);
        if (decision.decision() != ShareDecision.PERMIT) {
            throw new ShareOutsideApprovedScopeException();
        }

        TicketEmailPayload payload =
            deliveryReader.readAuthorizedProjection(
                actor, tenantId, registrationId,
                verifiedSubjectRef);

        // Endpoint và credential được cấu hình server-side,
        // ràng buộc với recipient đã được duyệt.
        approvedSender.send(payload);
    }
}
```

`TicketDeliveryReader`, `ApprovedTicketEmailSender`, `AuthenticatedServiceIdentity` và exception là thành phần ứng dụng **giả định**. Trong sản xuất, nguồn `verifiedSubjectRef` phải từ mapping server-side đã xác minh; không chấp nhận một mã người dùng khác do client tự điền.

Khi policy cần điều kiện consent, phải đánh giá **ở thời điểm gửi**. Nếu sender chạy từ queue, áp dụng gate cho từng task/batch đúng scope và xử lý trạng thái thay đổi một cách nhất quán. Không lưu `PERMIT=true` trong event rồi coi hợp lệ mãi mãi.

## 14. Unit test và contract test: chứng minh rằng không có luồng gửi sai

### 14.1. Test không cho mục đích chưa được duyệt

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import java.util.Optional;
import java.util.Set;
import org.junit.jupiter.api.Test;

class SharePolicyServiceTest {
    @Test
    void unknownSharingActivityCannotSend() {
        var catalog = mock(SharingPolicyCatalog.class);
        var resourceAuth = mock(ShareResourceAuthorization.class);
        var choice = mock(SubjectChoicePolicy.class);

        when(catalog.findCurrentlyApproved("new-ai-export"))
            .thenReturn(Optional.empty());

        var service = new SharePolicyService(
            catalog, resourceAuth, choice);

        var result = service.evaluate(new ShareContext(
            "new-ai-export",
            "analytics-worker",
            "train-partner-model",
            "subject-ref",
            "tenant-ref",
            "dataset-ref",
            "unreviewed-ai-vendor",
            "BULK_EXPORT",
            Set.of("email", "learningHistory")
        ));

        assertNotEquals(ShareDecision.PERMIT, result.decision());
        assertEquals(
            "NO_ACTIVE_APPROVED_POLICY", result.reasonCode());
        verifyNoInteractions(resourceAuth, choice);
    }
}
```

Unit test chỉ kiểm tra phản ứng khi không có policy. Cần test khi policy tồn tại nhưng recipient sai, purpose sai, field dư, tenant sai, choice hết hiệu lực và trạng thái đã `SUSPENDED`.

### 14.2. Exact-field test cho payload vendor

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class TicketEmailPayloadTest {
    @Test
    void sendsOnlyApprovedFields() throws Exception {
        var payload = new TicketEmailPayload(
            "learner@example.test",
            UUID.fromString(
              "11111111-1111-4111-8111-111111111111"),
            "Event A"
        );

        var mapper = new ObjectMapper();
        var fieldsNode = mapper.readTree(
            mapper.writeValueAsString(payload));

        Set<String> names = new HashSet<>();
        fieldsNode.fieldNames().forEachRemaining(names::add);

        assertEquals(
            Set.of("attendeeEmail", "ticketReference", "eventTitle"),
            names);
    }
}
```

Test này chứng minh **shape payload**, không chứng minh email đúng người, hoạt động có căn cứ hay recipient là provider được duyệt. Cần integration tests ở data reader, sender adapter, IAM và network.

### 14.3. Những tình huống tiêu cực tối thiểu

| Tình huống | Kỳ vọng |
| --- | --- |
| Sharing policy không tồn tại | `REVIEW_REQUIRED`; không phát request |
| Policy `DRAFT` hoặc hết hạn | Không permit |
| Recipient ID mới chưa review | Không gửi |
| Recipient đúng nhưng purpose mới | Không gửi theo approval cũ |
| Thêm `healthNote` vào entity | Payload vendor không tự mở rộng |
| Subject ID của người khác | Không đọc hoặc gửi bản ghi |
| Tenant A yêu cầu dữ liệu tenant B | Không có outbound disclosure |
| Client nhập arbitrary URL | Không thay endpoint của sender |
| Marketing choice bị rút trước send-time | Không gửi marketing cần choice |
| Email giao dịch có căn cứ khác | Không tự bị chặn do preference marketing không liên quan |
| SDK gọi network trước điều kiện áp dụng | Request bị ngăn theo thiết kế |
| Một event bị retry sau khi policy suspended | Không dùng `PERMIT` cũ |
| Vendor hết hợp đồng | Token/egress/job bị thu hồi |
| File export/public link không có quyền | Không có dữ liệu công khai |
| Kết quả báo cáo nhóm rất nhỏ | Có review rủi ro tái nhận diện |
| Rights request đã gửi vendor | Không báo hoàn tất nếu mới ACK |
| Restore backup | Không hồi sinh luồng chia sẻ đã ngừng |
| Log/trace của lỗi gửi | Không chứa toàn bộ PII của payload |

## 15. Worker, webhook và queue: chặn tại thời điểm xử lý

Một luồng bất đồng bộ có thể tạo task lúc 09:00 nhưng gửi lúc 11:00. Trong khoảng đó:

- Người dùng rút lựa chọn hoặc thay đổi quyền.
- Hợp đồng vendor bị suspended.
- Purpose bị ngừng.
- Dữ liệu bị xóa/hạn chế theo quyền.
- Recipient đổi endpoint hoặc subprocessor.

Nếu worker giữ **quyết định permit cũ** trong queue, nó có thể gửi ngoài điều kiện hiện hành.

### 15.1. Event nên chứa dữ liệu tối thiểu

Thay vì:

```json
{
  "eventType": "SEND_MARKETING",
  "fullProfile": {
    "email": "example@example.test",
    "birthDate": "2000-01-01",
    "healthNote": "sensitive text",
    "learningHistory": ["..."]
  },
  "recipientUrl": "https://unreviewed.example.test"
}
```

Nên cân nhắc:

```json
{
  "eventType": "SEND_APPROVED_NOTIFICATION",
  "taskReference": "task-ref-123",
  "recipientPolicyReference": "approved-sender-policy-v7",
  "registrationReference": "registration-ref-456"
}
```

Payload thứ hai vẫn có reference có thể là dữ liệu cá nhân; cần quyền, retention và khả năng truy vết. Nhưng nó giúp worker **đọc trường hiện hành qua nguồn đã được kiểm soát** và kiểm tra điều kiện tại send-time.

### 15.2. Hành vi an toàn với retry và DLQ

- Re-check purpose/recipient/choice khi điều kiện có thể thay đổi.
- Không retry vô hạn một luồng `DENY`; tách lỗi tạm thời và lỗi policy.
- Queue/DLQ có TTL, dữ liệu tối thiểu và quyền xem hạn chế.
- Dùng idempotency để không gửi trùng khi lỗi mạng gây retry.
- Không dùng fallback recipient không được duyệt khi vendor chính lỗi.
- Audit quyết định và kết quả outbound theo metadata đủ kiểm chứng.
- Khi có sự cố, có cách tạm dừng một purpose/recipient **mà không làm tắt mọi giao dịch hợp lệ khác**.

## 16. SDK, pixels, cookies: dữ liệu có thể rời client trước backend

Ứng dụng web có thể bật SDK ngay khi load trang:

```text
Trang khởi tạo
 -> SDK thu deviceId + URL chứa learnerRef
 -> SDK gửi POST tới domain đối tác
 -> sau đó mới hiển thị dialog lựa chọn
```

Nếu hoạt động yêu cầu điều kiện mà SDK đã gửi trước khi đáp ứng, việc hiển thị dialog **sau khi gửi** không đảo ngược tiết lộ đã diễn ra.

### 16.1. Biện pháp ngăn

1. Inventory tất cả SDK, pixel, network domain và payload.
2. Gắn từng SDK/event với **purpose cụ thể** và recipient thực tế.
3. Giảm field; tránh URL/query chứa dữ liệu định danh.
4. Phân nhóm chức năng thiết yếu và tùy chọn theo **đánh giá thực tế**, không theo tên SDK tự khai.
5. Cấu hình gate theo điều kiện áp dụng trước khi bật SDK hoặc gửi event.
6. Kiểm tra trạng thái lựa chọn/withdrawal và xử lý ngừng tương ứng.
7. Dùng network tests trong browser/mobile, không chỉ xem file cấu hình.
8. Kiểm tra SDK update có bổ sung endpoint hoặc thuộc tính không.
9. Đánh giá vùng xử lý, subprocessor, retention và dùng tiếp của bên nhận.
10. Điều tra dữ liệu đã gửi nếu phát hiện luồng ngoài phạm vi.

**Không dùng “hashed email” hoặc UUID để tự kết luận không có dữ liệu cá nhân**. Cần đánh giá khả năng liên kết và tái nhận diện.

### 16.2. Client-side gate không thay backend

Nếu frontend chặn nút Send nhưng backend cho phép một request tương đương qua API, kiểm soát chưa đầy đủ. Ngược lại, backend kiểm soát tốt nhưng SDK gửi trực tiếp tới vendor thì backend cũng **không thấy** toàn bộ luồng.

Cần cả **client, service, data, egress, vendor**.

## 17. BI, báo cáo, data warehouse và export nội bộ

Một dataset dùng cho thống kê có thể chứa email, IP, điểm học và hồ sơ nhạy cảm vì ETL sao chép nguyên bảng nguồn.

### 17.1. Thiết kế báo cáo theo mục đích

Nếu purpose là “đếm số lượt hoàn thành theo khóa học và tuần”, có thể dùng:

```sql
SELECT course_id,
       DATE_TRUNC('week', completed_at) AS completion_week,
       COUNT(*) AS completed_lessons
FROM learning_completion
WHERE completed_at IS NOT NULL
GROUP BY course_id, DATE_TRUNC('week', completed_at);
```

Truy vấn không cần xuất email. Tuy nhiên nhóm chỉ có một học viên có thể dễ bị suy ra danh tính; phải xem người nhận báo cáo và khả năng kết hợp dữ liệu.

### 17.2. Hạn chế export theo operation

Quyền xem một dashboard không tự bao gồm quyền:

- Tải CSV chi tiết.
- Truy vấn bảng gốc.
- Gửi báo cáo qua email đối tác.
- Công khai URL.
- Đồng bộ danh sách sang công cụ quảng cáo.
- Dùng dữ liệu trong notebook riêng.
- Huấn luyện mô hình ngoài nền tảng.

Nên có `VIEW_AGGREGATE`, `VIEW_SCOPED_RECORD`, `EXPORT_APPROVED_FIELDS`, `BULK_EXPORT` với các điều kiện và audit khác nhau. Không biến một role `ANALYST` thành quyền chia sẻ mọi thứ.

## 18. AI và mục đích của bên nhận: tách inference, vận hành và training

Một nhóm muốn gửi ticket hỗ trợ vào công cụ AI để tóm tắt. Ticket chứa email, đơn hàng, ghi chú sức khỏe hoặc thông tin của người thứ ba.

Ít nhất cần tách:

| Mục đích liên quan | Nội dung | Điểm kiểm soát |
| --- | --- | --- |
| **Inference** | Tạo tóm tắt cho ticket cụ thể | Chỉ input cần thiết, xử lý theo scope |
| **Vận hành/giám sát dịch vụ** | Bảo vệ dịch vụ, logs, chống lạm dụng | Field/retention/quyền riêng, review điều kiện |
| **Cải tiến/huấn luyện mô hình của vendor** | Sử dụng input/output cho sản phẩm riêng | Mục đích độc lập, không suy từ inference |
| **Analytics của tổ chức** | Đánh giá hiệu quả hỗ trợ | Có thể dùng aggregate, tránh toàn bộ PII |
| **Downstream profiling** | Chấm điểm khách hoặc nhân viên | Mục đích mới, tác động và quyền riêng |

### 18.1. Điều nên làm trước khi đưa dữ liệu tới AI

- Viết use case đủ cụ thể; không chấp nhận “AI để tối ưu”.
- Xem có thể tóm tắt **bằng dữ liệu giả lập, redaction hoặc nội bộ** không.
- Loại dữ liệu không liên quan, đặc biệt dữ liệu nhạy cảm và của người thứ ba.
- Xác minh role của provider, purpose sử dụng tiếp, cấu hình tài khoản và hợp đồng.
- Xem prompt log, output, embedding, training artifacts và subprocessor.
- Đánh giá tác động nếu output dùng để đưa quyết định về cá nhân.
- Kiểm tra lưu giữ, xóa, quyền và điều kiện pháp luật.
- Thực hiện privacy risk screening hoặc PIA/DPIA khi cần.
- Kiểm thử dữ liệu thật sự được truyền, không chỉ dựa vào “no training” marketing claim.

**Không cấm tất cả AI theo mặc định**, nhưng một adapter AI mới phải có purpose/recipient/field scope được kiểm chứng trước khi nhận dữ liệu cá nhân.

## 19. Bên nhận sử dụng tiếp và chuyển tiếp dữ liệu

Dữ liệu có thể đi theo chuỗi:

```text
Learning Platform
  -> Email Sender
      -> Delivery Subprocessor
      -> Monitoring Provider
  -> Analytics Provider
      -> Cloud Storage/Processing Subprocessor
```

Những nhánh trên là ví dụ **không khẳng định vendor thật có đúng subprocessor này**. Phải kiểm chứng danh sách, vai trò và dòng dữ liệu thực.

### 19.1. Contract và technical controls phải tương thích

Khi một bên xử lý theo chỉ dẫn, tài liệu phù hợp có thể cần hạn chế họ dùng dữ liệu cho mục đích ngoài nhiệm vụ; kiểm soát onward transfer, nhân viên, retention, sự cố và quyền. Nhưng một điều khoản hợp đồng **không tự ngăn hệ thống gửi payload thừa**, và kỹ thuật không tự thay nghĩa vụ hợp đồng.

Kết hợp:

1. **Thẩm định:** role, mục đích nhận, loại dữ liệu, bên xử lý tiếp, vị trí.
2. **Thỏa thuận:** nhiệm vụ và giới hạn sử dụng tiếp theo luật/hoạt động.
3. **Thiết kế kỹ thuật:** field allowlist, egress, auth, tenant/subject scope.
4. **Kiểm chứng:** vendor reporting, payload tests, audit và quyền.
5. **Thay đổi:** review khi vendor bổ sung mục đích, nhà thầu phụ hoặc vùng xử lý.
6. **Kết thúc:** khóa truy cập, xóa/trả/hạn chế và xác minh theo nghĩa vụ.

### 19.2. “Cùng tập đoàn” không tự làm các mục đích tương thích

Hai pháp nhân cùng thương hiệu có thể có vai trò và nghĩa vụ khác nhau. Chia sẻ nội bộ cũng phải hạn chế actor, purpose và dataset. Không dùng câu “chuyển trong group” thay phân tích phạm vi.

### 19.3. Chuyển dữ liệu qua biên giới

Với một luồng qua vùng/quốc gia khác, cần đánh giá **nơi lưu, xử lý, truy cập từ xa, subprocessor, vai trò và các điều kiện pháp lý** theo phạm vi áp dụng tại thời điểm thực hiện.

Không suy rằng đặt `region=local` trong config bảo đảm dữ liệu không đi nơi khác nếu SDK, hỗ trợ từ xa, backups hoặc network thực tế có tuyến khác. Cũng không áp một yêu cầu GDPR lên mọi hoạt động ở Việt Nam; chuyên gia Legal/Privacy cần xác định luật, thời điểm và trường hợp cụ thể.

## 20. Chia sẻ dữ liệu công khai: không có recipient cố định

Một URL dashboard được đặt `public` có thể khiến dữ liệu đến bất kỳ người xem nào, bị crawler thu thập hoặc lưu screenshot.

Rủi ro đặc biệt lớn với:

- Điểm học và danh tính trẻ em.
- Danh sách tham dự lớp hoặc sự kiện nhạy cảm.
- Hồ sơ vị trí, sức khỏe hoặc tài chính.
- Dữ liệu bị ghép với các nguồn công khai khác.

### 20.1. Mặc định riêng tư, công khai có kiểm soát

- Mặc định tài khoản/profile không công khai khi không có nhu cầu được đánh giá.
- Chỉ hiển thị field tối thiểu cho audience phù hợp.
- Dùng authentication/authorization nếu không thật sự cần công khai.
- Xác định mục đích, notice, lựa chọn và hậu quả khi người dùng chia sẻ.
- Tránh dùng URL khó đoán thay quyền truy cập.
- Có quy trình ngừng công khai, xóa khỏi hệ thống sở hữu và đánh giá các bản sao ngoài kiểm soát.
- Với dữ liệu trẻ em hoặc nhóm dễ bị tổn thương, xem điều kiện bảo vệ bổ sung.

Đừng gọi việc tạo public link là “chia sẻ trong nhóm” nếu không có kiểm soát audience thực.

## 21. Dữ liệu nhạy cảm, dữ liệu suy luận và tái nhận diện

Bên nhận có thể không cần biết tên mà vẫn liên kết dữ liệu về một người qua:

- UUID ổn định;
- Email băm;
- Lịch sử vị trí/timestamp;
- Hành trình clickstream;
- Dữ liệu nhóm quá nhỏ;
- Điểm dự đoán về hành vi;
- Embedding/vector;
- Những kết hợp đặc trưng hiếm.

Một purpose báo cáo số liệu tổng hợp có thể phát sinh **new privacy harm** nếu bên nhận ghép dữ liệu với danh mục người học hoặc công khai kết quả chi tiết.

### 21.1. Các câu hỏi trước khi chuyển dữ liệu có rủi ro cao

1. Dữ liệu có thể nhận diện trực tiếp hoặc gián tiếp ai?
2. Có thông tin nhạy cảm hoặc thuộc nhóm đặc biệt theo luật áp dụng không?
3. Có trẻ em hoặc nhóm dễ bị tổn thương?
4. Bên nhận có dữ liệu phụ để liên kết/tái nhận diện không?
5. Một trường có thể suy ra thuộc tính đặc biệt hoặc tạo quyết định bất lợi?
6. Có thể thay bằng kết quả yes/no, aggregate, giảm độ chính xác hoặc xử lý tại nguồn?
7. Có thể giới hạn thời gian và quyền người nhận?
8. Cần điều kiện pháp lý, thông báo hoặc PIA/DPIA nào?
9. Người có dữ liệu có thể truy cập/sửa/phản đối/hạn chế khi luật quy định?
10. Nếu gửi sai, có thể kiểm soát sự lan truyền tới đâu?

Một giải pháp ít dữ liệu hơn vẫn phải **phục vụ mục đích và không tạo thiệt hại khác một cách bất hợp lý**; không tối thiểu hóa bằng cách khiến dịch vụ bắt buộc không hoạt động.

## 22. Consent, lựa chọn và quyền chủ thể có thể dừng việc chia sẻ

### 22.1. Phân biệt quyền theo từng mục đích

Ví dụ:

- Người dùng rút đồng ý bản tin tùy chọn: sender bản tin phải ngừng trong phạm vi dựa vào consent đã rút.
- Người dùng vẫn đăng ký khóa học: thông báo giao dịch thuộc purpose/điều kiện độc lập được đánh giá riêng.
- Người dùng phản đối một loại xử lý: phải xác định quyền áp dụng tới activity nào, thay vì tự xóa/giữ mọi thứ.
- Yêu cầu xóa dữ liệu: xem mục đích, nghĩa vụ và ngoại lệ cụ thể, đồng thời điều phối bên nhận có liên quan.

### 22.2. Không coi trạng thái “không có record” là GRANTED

Một anti-pattern:

```java
// Sai với hoạt động thật sự đòi consent:
boolean allowed = consent == null || consent.isGranted();
```

Tư duy phù hợp hơn:

```java
// Chỉ là lát cắt cho mục đích cần consent:
boolean allowed = consent != null
        && consent.isCurrentlyValidFor(subjectRef, purposeId);
```

Cần thêm scope/version/evidence/withdrawal và những điều kiện phù hợp theo luật. **Không sử dụng test boolean này để áp cho mọi hoạt động**, vì không phải mọi xử lý đều dựa vào consent.

### 22.3. Gửi DSAR tới recipient không phải xử lý xong

Một trạng thái hữu ích:

```text
RECEIVED
  -> SCOPED_AND_VERIFIED
  -> RECIPIENT_NOTIFIED
  -> RECIPIENT_ACKNOWLEDGED
  -> ACTION_IN_PROGRESS
  -> ACTION_VERIFIED / PARTIAL_OR_EXCEPTION
  -> USER_RESPONSE_FINALIZED
```

`ACKNOWLEDGED` chỉ chứng minh bên nhận đã nhận thông báo, không chứng minh đã xóa/sửa/hạn chế. Trả lời người dùng phải trung thực theo kết quả thực tế và nghĩa vụ/ngoại lệ được xác minh.

## 23. Retention, xóa và backup của bên nhận

Không thể kiểm soát mục đích chỉ bằng lúc gửi. Cần biết **bên nhận giữ bao lâu và kết thúc thế nào**.

| Vị trí | Nguy cơ sử dụng tiếp | Kiểm soát cần xem |
| --- | --- | --- |
| Database của vendor | Dùng lại ngoài nhiệm vụ | Contract, hạn lưu, quyền, xóa/trả |
| Log/vendor APM | Sao chép request body | Masking, field limit, TTL |
| Queue/DLQ | Retry sau khi purpose kết thúc | TTL, purge, send-time gate |
| Backup/archive | Dữ liệu quay lại khi restore | Vòng đời và reconciliation |
| Training data/embedding | Bản sao tồn tại ngoài giao dịch | Purpose review, retention, rights |
| File export nội bộ | Người khác chuyển tiếp tiếp | Access control, expiry, inventory |
| Cache/search index | Dữ liệu đã xóa vẫn được trả | Invalidate, index reconciliation |
| Subprocessor | Mất dấu nơi giữ dữ liệu | Onward register, deletion evidence |

### 23.1. Legal hold không cho phép sử dụng vô hạn

Nếu một hồ sơ cần bảo toàn theo nghĩa vụ pháp luật đã được xác minh, phạm vi giữ phải tương ứng. **Giữ để tuân thủ một nghĩa vụ không có nghĩa được dùng nó cho quảng cáo hoặc mô hình AI**.

Khi kết thúc, xem retention của từng hoạt động, không cố xóa toàn bộ trái nghĩa vụ, cũng không giữ mọi bản sao vô hạn “để dự phòng”.

### 23.2. Restore có thể hồi sinh hành vi chia sẻ cũ

Sau khi khôi phục backup, dữ liệu về consent, policy hoặc quyết định xóa có thể quay về trạng thái cũ. Thiết kế nên có **replay/reconciliation** các quyết định sau snapshot, kiểm tra token/jobs và ngăn worker gửi tiếp ngoài điều kiện hiện hành trước khi mở traffic.

## 24. Access control và least privilege trong chia sẻ

Một nhân viên được quyền xem một hồ sơ **không tự có quyền export**, và một service có quyền đọc database **không tự có quyền gửi sang vendor**.

Phải kết hợp:

- **RBAC:** chức năng theo role.
- **ABAC/ReBAC:** nhiệm vụ, lớp, ticket, chủ thể, tenant và quan hệ hiện hành.
- **Object-level authorization:** đúng record, không IDOR/BOLA.
- **Field-level restriction:** đúng thuộc tính, không `SELECT *` khi không cần.
- **Purpose gate:** đúng activity và điều kiện.
- **Recipient gate:** đúng đích, vai trò và thỏa thuận.
- **Operation scope:** `READ_ONE` khác `BULK_EXPORT` hoặc `PUBLIC_SHARE`.
- **Time-bound access:** quyền vendor/support hết hạn khi nhiệm vụ kết thúc.

### 24.1. Tránh lối tắt support/break-glass

Quyền khẩn cấp phục vụ incident hoặc hỗ trợ đặc biệt có thể cần tồn tại, nhưng **không tạo ngoại lệ pháp lý chung**. Cần lý do, thẩm quyền, scope, expiry, audit và hậu kiểm.

Một token `ROLE_SUPERADMIN` vĩnh viễn cho vendor hỗ trợ từ xa khiến rủi ro chia sẻ ngoài mục đích khó kiểm soát, ngay cả khi không có sự cố đã biết.

## 25. Khi mục đích hoặc recipient thay đổi, phải review trước khi bật

Những trigger thường gặp:

- Thêm mục đích marketing, profiling, AI training hoặc nghiên cứu.
- Thêm trường, đặc biệt dữ liệu nhạy cảm hoặc dữ liệu suy luận.
- Đổi email vendor, analytics SDK, cloud provider hoặc subprocessor.
- Thêm endpoint, webhook, file export hoặc region.
- Chuyển private report thành dashboard chia sẻ công khai.
- Tăng retention, mở quyền truy cập hoặc bulk export.
- Thêm nhóm chủ thể trẻ em/người dùng mới.
- Nhà cung cấp thông báo thay đổi điều khoản dùng dữ liệu.
- Hợp đồng hết hạn, quyền bị rút hoặc có sự cố.
- Thay đổi pháp luật/nghĩa vụ đã được xác minh.

### 25.1. Mẫu phê duyệt thay đổi mục đích

```yaml
change_id: new-learning-ai-disclosure
sender_activity: show_learner_progress
proposed_recipient: candidate-ai-vendor
current_purpose: allow_learner_to_continue_course
new_sender_purpose: recommend_next_learning_content
recipient_purpose: PENDING_AI_VENDOR_USE_REVIEW
proposed_fields:
  - course_completion_events
  - lesson_timing
data_minimization_alternatives:
  - aggregate_course_patterns
  - local_recommendation
  - synthetic_training_dataset
legal_conditions_review: PENDING
privacy_risk_review: PENDING
notice_and_rights_review: PENDING
vendor_and_subprocessor_review: PENDING
approval_state: DRAFT
outbound_enabled: false
```

Không bật `outbound_enabled=true` vì đã điền tên vendor. Cần quyết định có thẩm quyền, điều kiện pháp luật, giới hạn và test. Thay đổi contract hoặc SDK phải kích hoạt review thích hợp, không chỉ phát hành code.

## 26. RACI: trách nhiệm ngăn chia sẻ ngoài mục đích

| Hoạt động | Processing/Product Owner | Data Owner | Privacy Owner | Legal/DPO theo vai trò | Vendor Owner | Engineering/Security |
| --- | --- | --- | --- | --- | --- | --- |
| Đề xuất mục đích chia sẻ | **A/R** nghiệp vụ | C | C | C | C | C |
| Chốt tập trường và bản ghi | C | **A/R** | C | C khi cần | C | R mapping |
| Rà soát điều kiện pháp lý/vai trò bên nhận | C | C | R điều phối | **C/chuyên môn** theo thẩm quyền | C | I |
| Đánh giá notice, rights, privacy impact | C | R mô tả dữ liệu | **A/R** quy trình | C | C | R evidence |
| Rà soát subprocessor/contract/region | C | C | C | C | **A/R** | R security |
| Thiết kế policy/DTO/egress/worker | C | C | C | I | C | **A/R** kỹ thuật |
| Kiểm tra data flow và contract tests | I | R đối chiếu field | C | I | C | **A/R** test/monitor |
| Thu hồi chia sẻ khi kết thúc | **A** theo thẩm quyền | R scope | C | C | **R** vendor | **R** keys/jobs/egress |
| Xử lý sai mục đích/sự cố | I | R dữ liệu | R privacy impact | C nghĩa vụ | R vendor | **A/R** containment |
| Điều phối sửa/xóa tại recipient | C | **A** phạm vi dữ liệu | R rights | C ngoại lệ | R liên hệ | R evidence |

RACI là **mô hình nội bộ tham khảo**, không tự phân định controller/processor hay thẩm quyền DPO theo luật. Người có quyền quyết định doanh nghiệp **không thể ký bỏ qua một nghĩa vụ pháp lý bắt buộc**. Nên bố trí vai trò tư vấn/giám sát độc lập phù hợp khi pháp luật yêu cầu.

### 26.1. Bất đồng giữa nhu cầu phát triển và privacy

Ví dụ Product muốn gửi full profile để tăng hiệu quả AI, trong khi Data Owner chỉ xác định cần lịch sử hoàn thành theo khóa, Privacy đề nghị tính tại nguồn.

Quy trình có trách nhiệm:

1. Viết purpose bên gửi và bên nhận **tách biệt**.
2. Đánh giá hiệu quả và nhu cầu của từng field.
3. Xem phương án ít dữ liệu hoặc không chia sẻ.
4. Xác minh luật, notice, rights, vendor và rủi ro.
5. Xác định control và bằng chứng còn thiếu.
6. Có quyết định theo đúng thẩm quyền và scope nếu được phép.
7. Không phát dữ liệu trước khi điều kiện bắt buộc được đáp ứng.
8. Đặt review trigger và tiêu chí dừng.

**Risk acceptance không biến một hoạt động không đủ điều kiện thành hợp lệ.**

## 27. Phát hiện chia sẻ ngoài mục đích bằng dữ liệu quan sát

Để chứng minh quy tắc hoạt động, cần kết hợp **quyết định được phê duyệt** với **luồng đã xảy ra**.

| Bằng chứng/chỉ số | Cần phát hiện | Giới hạn |
| --- | --- | --- |
| Outbound endpoints đối chiếu recipient register | Endpoint/SDK ngoài danh sách | Không biết payload nếu thiếu quan sát phù hợp |
| Exact-field schema contract tests | Field drift | Có thể bỏ sót dynamic event |
| Số purpose mới chưa được review | Nhu cầu đang chờ governance | Không tự đồng nghĩa hành vi đã vi phạm |
| Sharing attempts bị chặn theo policy | Thử gửi sai scope | Số nhiều có thể do test hoặc lỗi cấu hình |
| Runtime policy version vs approved version | Cache/rollout sai | Phải kiểm tra hiệu lực và điều kiện |
| Access/export logs theo operation | Bulk disclosure bất thường | Audit phải tối thiểu và bảo vệ |
| Consent withdrawal to send-time enforcement | Sender có tôn trọng điều kiện? | Chỉ áp cho purpose cần choice |
| Subprocessor và region change reviews | Onward drift | Vendor report cần đối soát |
| Vendor deletion completion evidence | Quyền có được thực hiện không? | ACK khác hoàn tất |
| Retention jobs, queue TTL, restore test | Dữ liệu có còn dùng sau khi purpose kết thúc? | Job success không chứng minh mọi bản sao |
| PIA/DPIA review triggered by new AI/public sharing | Rủi ro mới có được xem xét? | Không thay kết luận pháp lý |
| Incident root-cause & follow-up test | Lỗ hổng đã được sửa thực sự? | Đóng ticket không chứng minh hết rủi ro |

### 27.1. Audit cũng phải có mục đích và retention

Không log mọi request/response chứa thông tin cá nhân chỉ để chứng minh “đã chặn”. Có thể ghi **actor reference, activity/purpose ID, recipient ID, operation, decision/reason, policy version, time và correlation ID**, đủ để điều tra mà không sao chép full payload.

Bản ghi audit vẫn có thể là dữ liệu cá nhân, đặc biệt khi phản ánh hành vi nhân viên hoặc chủ thể. Cần quyền xem, retention và mục đích riêng.

## 28. Xử lý khi đã chia sẻ dữ liệu ngoài mục đích

Không phải mọi chia sẻ sai đều là “hacker tấn công”. Một SDK bị cấu hình sai, export nhầm tenant hoặc nhân viên gửi file cho sai đối tác có thể làm dữ liệu tới **recipient ngoài phạm vi**.

### 28.1. Quy trình thực hành

```mermaid
flowchart TD
    ALERT[Phát hiện chia sẻ có khả năng sai purpose] --> CONTAIN[Dừng luồng, thu hồi token/link hoặc giới hạn truy cập]
    CONTAIN --> FACTS[Xác minh dữ liệu, người nhận thật, thời gian và bản sao]
    FACTS --> IMPACT[Đánh giá ảnh hưởng tới chủ thể, quyền và nghĩa vụ]
    IMPACT --> LEGAL[Privacy/Legal/Security xác định thông báo và ứng phó theo luật]
    LEGAL --> VENDOR[Làm việc với recipient: hạn chế, xóa, bằng chứng]
    VENDOR --> FIX[Sửa policy, DTO, endpoint, SDK, quyền và quy trình]
    FIX --> TEST[Kiểm thử lại end-to-end và đối soát]
    TEST --> MONITOR[Theo dõi hậu quả, rights request và closure evidence]
```

1. **Contain:** dừng gửi mới, vô hiệu hóa export/SDK hoặc thu hồi link khi phù hợp.
2. **Preserve minimal evidence:** chỉ giữ thông tin cần để điều tra, tránh tạo thêm bản sao không được kiểm soát.
3. **Identify:** xác định người nhận thật, dataset, loại dữ liệu, số chủ thể, timestamp, onward recipients.
4. **Assess:** rủi ro với cá nhân, dữ liệu đặc biệt, trẻ em, khả năng sao chép và tác động thực.
5. **Legal/privacy response:** kiểm tra nghĩa vụ xử lý và thông báo vi phạm/sự cố theo luật, hợp đồng và vai trò thực tế; không tự chọn deadline chung.
6. **Recipient action:** yêu cầu ngừng sử dụng, xóa/hạn chế hoặc thu hồi nếu có thể, theo dõi bằng chứng.
7. **Remediate:** sửa chỗ lọt: DTO, query, recipient allowlist, permissions, SDK gate, queue, contract.
8. **Verify:** test âm tính, network, subprocessor, token và rights.
9. **Communicate:** không tuyên bố “đã xóa ở mọi nơi” khi mới gửi email yêu cầu vendor.
10. **Prevent recurrence:** cập nhật governance/PIA/đào tạo và trigger review tương ứng.

### 28.2. Thông báo thường lệ không thay thông báo sự cố

Một privacy notice nói “chúng tôi chia sẻ với nhà cung cấp dịch vụ” không thay thế nghĩa vụ **xử lý hoặc thông báo một sự cố** nếu điều kiện pháp luật yêu cầu. Tương tự, một NDA không tự xóa hậu quả dữ liệu đã được gửi nhầm.

## 29. Bài tập thực hành

### Bài tập 1 – Email dịch vụ bị dùng để quảng cáo

**Bối cảnh:** Email được thu để gửi thông tin lớp đã đăng ký. Marketing muốn xuất toàn bộ email và tiến độ sang nền tảng quảng cáo.

**Yêu cầu:** Viết mục đích gốc, bên gửi, mục đích bên nhận; thiết kế các bước review, lựa chọn dữ liệu tối thiểu và điều kiện chặn trong worker.

*Gợi ý:* Không lấy quyền gửi thông báo học tập làm quyền quảng cáo; tách purpose và căn cứ.

### Bài tập 2 – Vendor thêm mục đích training

**Bối cảnh:** Nhà cung cấp AI đang giúp tóm tắt ticket, nay thông báo sẽ dùng prompt để cải thiện mô hình chung.

**Yêu cầu:** Phân biệt inference và training, xem vai trò vendor, trường nào thực sự cần, quyền và retention; đề xuất phương án không truyền dữ liệu thô.

*Gợi ý:* Không suy mục đích độc lập được phép từ hợp đồng inference cũ.

### Bài tập 3 – Field drift trong entity Java

**Bối cảnh:** Sender xuất `CustomerEntity`; entity vừa được thêm `medicalNote` và `fraudRiskScore`.

**Yêu cầu:** Thiết kế DTO, query/projection và exact-field JUnit test; nêu các test network cần bổ sung.

*Gợi ý:* Không chỉ ẩn field ở frontend.

### Bài tập 4 – SDK gửi trước lựa chọn

**Bối cảnh:** SDK analytics gửi `deviceId`, `learnerId` và URL bài học trước khi có điều kiện áp dụng.

**Yêu cầu:** Vẽ lại điểm phát sinh chia sẻ, danh mục recipient, gate client/server, test browser network và kế hoạch xử lý dữ liệu đã gửi.

*Gợi ý:* Dialog hiển thị sau khi network request không đủ.

### Bài tập 5 – Worker gửi sau khi người dùng rút

**Bối cảnh:** Tác vụ tiếp thị được xếp hàng từ hôm qua. Người dùng rút lựa chọn trước lúc sender chạy.

**Yêu cầu:** Xác định cách kiểm tra choice mới nhất đúng chủ thể/purpose, retry và đối soát vendor.

*Gợi ý:* Không dùng `approved=true` snapshot trong queue để gửi về sau.

### Bài tập 6 – Dùng chung warehouse nhiều mục đích

**Bối cảnh:** BI analyst chỉ cần số hoàn thành theo khóa, nhưng warehouse grant cho phép export cả email, điểm và IP của mọi tenant.

**Yêu cầu:** Viết SQL aggregate, quyền export tách biệt, tenant scope và đánh giá nhóm quá nhỏ.

*Gợi ý:* Warehouse tập trung không đồng nghĩa các purpose được gộp.

### Bài tập 7 – Public link vô tình xuất hiện

**Bối cảnh:** Dashboard tiến độ của lớp có tên và điểm cá nhân được chuyển thành public link.

**Yêu cầu:** Xác định recipient không giới hạn, biện pháp ngăn, tác động với trẻ em, phản hồi sự cố và khả năng thu hồi.

*Gợi ý:* URL khó đoán không thay authentication/authorization.

### Bài tập 8 – Subprocessor và region mới

**Bối cảnh:** Vendor email mở support từ vùng khác và thay đơn vị xử lý tiếp.

**Yêu cầu:** Lập change-review checklist cho recipient, địa bàn, hợp đồng, quyền và technical tests.

*Gợi ý:* Không chỉ xem region của database, cần quyền remote và luồng thực.

### Bài tập 9 – Gửi nhầm CSV

**Bối cảnh:** Nhân viên có quyền xem 20 ticket gửi file CSV của 2.000 học viên tới email ngoài tổ chức.

**Yêu cầu:** Phân biệt lỗi purpose/scope/recipient, cách containment, xác định thực tế bên nhận, nghĩa vụ, evidence và biện pháp giảm bulk export.

*Gợi ý:* Có quyền xem không đồng nghĩa được xuất hàng loạt.

### Bài tập 10 – Thiết kế policy gate

**Bối cảnh:** Một API nhận `purpose`, `recipientUrl` và `payload` từ client rồi chuyển tiếp nếu JWT có `ROLE_ADMIN`.

**Yêu cầu:** Vẽ lại trust boundary, đặt recipient allowlist, per-purpose/field/row gate, server-side identity và các test âm tính.

*Gợi ý:* Role admin không tạo quyền chia sẻ mọi dữ liệu cho URL động.

### Bài tập 11 – Quyền xóa tại vendor

**Bối cảnh:** Người dùng yêu cầu xóa dữ liệu không còn cần. App đã xóa DB, vendor chỉ xác nhận nhận yêu cầu và backup có thể phục hồi task cũ.

**Yêu cầu:** Thiết kế recipient rights tracking, retention exception, proof of deletion và replay sau restore.

*Gợi ý:* `ACKNOWLEDGED` khác `ACTION_VERIFIED`.

### Bài tập 12 – Chấm điểm một hệ thống đã có

**Bối cảnh:** Một nhóm khẳng định “100% API gửi HTTPS, vendor có NDA”, nhưng không có field mapping, không kiểm tra SDK và không theo dõi subprocessor.

**Yêu cầu:** Chọn 5 control quan trọng nhất cần triển khai trước, xác định owner và bằng chứng để chứng minh chúng hoạt động.

*Gợi ý:* Đo **nơi và nội dung dữ liệu thực sự rời hệ thống**, không chỉ số hợp đồng.

## 30. Checklist trước khi phát dữ liệu cá nhân cho bên nhận

- [ ] Có **sender purpose** cụ thể, processing activity và owner.
- [ ] Có **recipient purpose** cụ thể, phân biệt hoạt động thay mặt và mục đích độc lập.
- [ ] Role của bên nhận đã được review theo hoạt động và luật áp dụng.
- [ ] Không sử dụng tên vendor, NDA hoặc HTTPS như căn cứ hợp lệ duy nhất.
- [ ] Đã xác định chủ thể, loại dữ liệu, trường, bản ghi và độ chính xác cần.
- [ ] Có phương án giảm dữ liệu hoặc tính tại nguồn; không tự gửi nguyên entity.
- [ ] Recipient ID và endpoint đến từ registry/adapter tin cậy, không do client chọn tùy ý.
- [ ] Actor/service identity đã xác thực và có scope đúng nhiệm vụ.
- [ ] Kiểm tra tenant, resource, subject và operation theo quyền thực.
- [ ] `BULK_EXPORT`, `PUBLIC_SHARE` và `SEND_ONE` có quyền khác nhau khi cần.
- [ ] Căn cứ và điều kiện pháp lý liên quan được kiểm tra; không dùng policy nội bộ thay luật.
- [ ] Privacy notice phản ánh luồng thực tế và bên nhận/nhóm nhận theo nghĩa vụ.
- [ ] Consent/choice khi cần được kiểm tra **đúng chủ thể, đúng mục đích, trạng thái có hiệu lực**.
- [ ] Không tắt sai hoạt động có căn cứ độc lập vì preference của mục đích khác.
- [ ] Có recipient contract, phạm vi dùng tiếp, onward transfer và nhà thầu phụ phù hợp.
- [ ] Vùng xử lý, backup, remote support và điều kiện chuyển dữ liệu được review nếu liên quan.
- [ ] Dữ liệu nhạy cảm, dữ liệu suy luận, trẻ em hoặc nguy cơ tái nhận diện được xem xét.
- [ ] SDK/browser/mobile, pixels và cookies được kiểm tra network trước release.
- [ ] Webhook, queue, retry và DLQ chỉ chứa payload cần, có send-time checks.
- [ ] BI, warehouse, export và notebook có purpose/field/tenant controls.
- [ ] AI prompt, inference, training và usage logs được phân tách mục đích.
- [ ] Policy có version, approval authority, trạng thái hiệu lực, expiry và trigger review.
- [ ] `DRAFT`, `REVIEW_REQUIRED`, `PENDING` không được coi là `PERMIT`.
- [ ] DTO/projection có exact-field tests, không serialize JPA entity tự do.
- [ ] Có integration test chéo tenant, recipient sai, purpose mới, field thừa và policy expired.
- [ ] Network egress và recipient drift được giám sát ở cả client và backend.
- [ ] Retention, quyền chủ thể, xóa/trả dữ liệu và backup/restore có workflow liên thông với vendor.
- [ ] Token, service account, webhook và export jobs được thu hồi khi chia sẻ kết thúc.
- [ ] Có người chịu trách nhiệm xử lý sai mục đích, containment và incident obligations.
- [ ] Audit đủ giải trình nhưng không giữ full payload PII hoặc secret không cần.
- [ ] Privacy risk screening/PIA/DPIA được thực hiện khi luật hoặc mức rủi ro yêu cầu.
- [ ] Đã định nghĩa bằng chứng kiểm chứng thực tế, không chỉ dấu `APPROVED`.

## 31. Tổng kết

1. **Ngăn chia sẻ ngoài mục đích là kiểm soát hành vi thực tế**, không chỉ ghi “không được chia sẻ sai” trong chính sách.
2. **Mục đích bên gửi khác mục đích bên nhận và mục đích dùng tiếp**; phải hiểu cả ba trước khi cho dữ liệu rời hệ thống.
3. **Dữ liệu có sẵn, quyền đọc, NDA, HTTPS hoặc privacy notice không tự tạo quyền chia sẻ cho hoạt động mới.**
4. **Quyết định `PERMIT` phải có scope:** actor, subject, resource/tenant, purpose, operation, fields, recipient và điều kiện/timing.
5. **Ngăn từ sớm và chặn tại điểm gửi:** purpose/recipient registry, DTO, authz, choice gate khi cần, egress policy và contract tests.
6. **Không bỏ qua luồng phụ:** SDK, queue, retry, BI/export, AI, cloud, remote support, public links và subprocessor.
7. **Chia sẻ không kết thúc khi HTTP 200:** vendor retention, onward use, quyền chủ thể, xóa và restore đều là phần của giới hạn mục đích.
8. **Khi thay đổi hoặc phát hiện sai, phải review và hành động thật:** dừng luồng, kiểm tra bên nhận, đánh giá tác động, khắc phục và kiểm chứng trước khi bật lại.

> **Câu hỏi review cuối bài:** “Dữ liệu này rời khỏi hệ thống **để phục vụ mục đích cụ thể nào**, đến **bên nhận nào và mục đích nhận nào**, chỉ gồm **những trường và chủ thể nào**, với **điều kiện đang còn hiệu lực nào** — và chúng ta có thể chứng minh bằng code, logs tối thiểu, network tests, contract và rights workflow rằng **không có luồng nào đang âm thầm dùng tiếp dữ liệu ngoài phạm vi ấy** hay không?”
