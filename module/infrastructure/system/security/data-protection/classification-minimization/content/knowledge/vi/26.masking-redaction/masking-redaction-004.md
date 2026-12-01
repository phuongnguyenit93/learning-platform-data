# Email redaction: Loại bỏ và che địa chỉ email đúng mục đích, đúng ranh giới

Một ứng dụng Spring Boot dùng địa chỉ email để gửi xác nhận đặt lịch. Khi xảy ra lỗi, API logger ghi toàn bộ request chứa **contactEmail**; công cụ quan sát nhận URL có tham số email; kho BI lấy tất cả cột để đếm cuộc hẹn; nhân viên hỗ trợ xem email của mọi khách hàng; còn AI/RAG tạo chunks từ ticket chưa được lọc. Mặc dù địa chỉ email cần thiết cho **dịch vụ gửi thư**, nó không cần thiết ở nhiều luồng phụ. Vấn đề không chỉ là cách hiển thị dấu sao trên giao diện, mà là **ngăn địa chỉ email đi vào những nơi không cần nhận**.

**Email redaction** là quá trình loại bỏ hoặc thay thế địa chỉ email trong **một đầu ra cụ thể** nhằm giảm việc tiết lộ địa chỉ đầy đủ cho người nhận hoặc hệ thống không cần biết. Email redaction có thể dùng che toàn bộ, che một phần, bỏ trường, hoặc chuyển sang một đại diện khác được đánh giá. Mỗi phương án phải phù hợp **mục đích xử lý, phân loại dữ liệu, quyền và phạm vi chia sẻ**.

Bài học thuộc chương **Masking và redaction** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module này hướng dẫn phân loại và tối thiểu hóa dữ liệu từ kiểm kê, nhãn nhạy cảm và xác định purpose đến kiểm soát thu thập, chia sẻ, masking, retention, xóa dữ liệu và bảo vệ logs, bản sao, dữ liệu kiểm thử suốt vòng đời.

Sau bài học, người học có thể:

- Giải thích khác nhau giữa **redaction, masking, omission, tokenization, HMAC, anonymization và deletion**.
- Chọn mức che phù hợp với từng **purpose–actor–recipient–sink**.
- Xác định email trong dữ liệu có cấu trúc, văn bản tự do, JSON, URL/headers, MIME mail, HTML, PDF, ảnh, OCR, logs và AI/RAG.
- Thiết kế **field-aware redaction** và áp dụng hạn chế của pattern detection.
- Triển khai các lớp giảm dữ liệu tại API, repository, logger, event, export và trước khi gửi model context.
- Kiểm chứng kết quả thực tế tại recipient, bao gồm các đường lỗi, dữ liệu cũ và bản sao.
- Xây policy, Java/Spring Boot, SQL, pseudocode, sơ đồ Mermaid, test suite, tình huống và runbook.

> **Giới hạn:** Ví dụ dùng dữ liệu giả thuộc miền ví dụ như **example.test**. Một email bị che một phần hoặc thay token không tự động là dữ liệu vô danh. Quy tắc pháp lý, điều kiện chia sẻ, retention và thông báo sự cố phải được xác minh theo phạm vi, quốc gia, ngành và vai trò pháp lý của tổ chức.

## 1. Vì sao địa chỉ email cần được bảo vệ?

Địa chỉ email có thể xác định hoặc liên kết với một cá nhân, cho biết tên tổ chức hoặc dịch vụ, trở thành khóa nối nhiều bộ dữ liệu, và xuất hiện ngoài các trường chính thức.

Ví dụ hệ thống ban đầu phát sự kiện:

~~~json
{
  "event": "appointment_booking_failed",
  "contactEmail": "linh.nguyen+booking@example.test",
  "errorCode": "SLOT_TAKEN",
  "durationMs": 42
}
~~~

Đối với việc đo lỗi và latency, có thể thay bằng:

~~~json
{
  "event": "appointment_booking_failed",
  "errorCode": "SLOT_TAKEN",
  "durationMs": 42,
  "routeTemplate": "POST /appointments",
  "requestRef": "req-demo-204"
}
~~~

Trong sự kiện thứ hai, **không có email** vì người quan sát không cần biết địa chỉ. Mã request cũng phải có quyền và retention phù hợp vì nó có thể liên kết với một người qua log khác.

### 1.1. Ranh giới dữ liệu là trọng tâm

Một địa chỉ có thể hợp lệ tại **notification delivery boundary** nhưng không hợp lệ ở:

- Error logs và tracing.
- Metrics labels.
- BI extracts và báo cáo.
- Search index hoặc vector index.
- Công cụ session replay và SDK analytics.
- Support UI cho actor không được phân công.
- File export gửi vendor ngoài data schedule.
- Prompt/context và logs của một model endpoint.

**Việc dữ liệu từng được thu thập hợp lệ không có nghĩa mọi downstream được dùng lại.**

### 1.2. Không nhầm mục tiêu

Email redaction không tự:

1. Xóa bản ghi email tại nguồn.
2. Xóa file/log đã phát sinh trước khi thêm filter.
3. Biến dữ liệu có email được mask thành anonymous data.
4. Cho phép mục đích hoặc người nhận chưa được phê duyệt.
5. Thay thế tenant/record/field authorization.
6. Đảm bảo email không còn trong PDF text layer hay ảnh.
7. Đảm bảo model không từng nhận nội dung gốc.

Redaction là một **biện pháp giảm tiết lộ ở một hoặc nhiều điểm xuất**, phải gắn với quản trị vòng đời.

## 2. Các kỹ thuật cần phân biệt

| Kỹ thuật | Ví dụ với địa chỉ giả | Bản chất | Cần cảnh giác |
|---|---|---|---|
| **Omission** | Không có field email | Không gửi dữ liệu không cần | Ưu tiên khi sink không cần email |
| **Full redaction** | **[EMAIL_REDACTED]** | Thay toàn bộ chuỗi trong output | Chưa xóa bản gốc |
| **Partial masking** | **l***@example.test** | Giữ một phần để nhận biết | Còn khả năng suy đoán |
| **Domain-only** | **\*\*\*@example.test** | Giữ domain, che local part | Domain có thể nhạy cảm |
| **Tokenization** | **email_tok_demo_12** | Dùng mã có thể có mapping | Còn khả năng join/reidentification |
| **HMAC theo purpose** | Mã băm có khóa và version | So khớp không gửi raw email | Vẫn là pseudonymous, cần bảo vệ key |
| **Bare hash** | SHA-256(email) | Chuỗi băm không khóa | Email có thể bị đoán bằng từ điển |
| **Anonymization** | Dataset đáp ứng đánh giá ẩn danh | Xử lý để không còn nhận diện theo tiêu chí được xét | Không thể kết luận chỉ từ một mask |
| **Deletion** | Xử lý dữ liệu và bản sao được duyệt | Vòng đời thông tin | Có ngoại lệ/backup/retention cần kiểm tra |

**Omission tốt hơn masking** nếu recipient chỉ cần một số đếm. Không nên gửi chuỗi marker trong mỗi record chỉ vì pipeline cũ yêu cầu field email; nên cải tiến schema theo purpose.

### 2.1. Partial masking không có mức an toàn cố định

Giữ một ký tự đầu và domain có thể cho người dùng nhận biết kênh liên hệ. Nhưng trong tổ chức nhỏ hoặc khi có tên người và timestamp, một mask vẫn giúp xác định danh tính. Do vậy:

- Với **chủ tài khoản đã xác thực**, partial hint có thể phù hợp cho chức năng xác nhận.
- Với **nhân viên hỗ trợ**, cần kiểm tra role, case assignment và permission để reveal.
- Với **BI**, thông thường bỏ field nếu chỉ cần số liệu.
- Với **vendor chẩn đoán lỗi**, ưu tiên bỏ email trước export.
- Với **public output**, không coi mask một phần là bảo vệ đủ.

### 2.2. Không sửa email gốc chỉ để che giao diện

Việc thay contact trong database thành marker có thể làm hỏng chức năng gửi thư, sửa hồ sơ không đúng hoặc gây mất bằng chứng còn cần giữ. **Redaction của output** khác với **data rectification hoặc deletion được phê duyệt**.

## 3. Cấu trúc và độ phức tạp của email

Một địa chỉ dạng thường gặp:

~~~text
linh.nguyen+support@example.test
|------ local part ------| |-- domain --|
~~~

Email không chỉ có một cú pháp đơn giản cho mọi trường hợp. Cần xét:

- Phần local có dấu chấm, dấu cộng và ký tự đặc biệt.
- Local part dạng quoted string/escaping trong một số ngữ cảnh.
- Địa chỉ quốc tế (Email Address Internationalization) với Unicode.
- Domain dùng dạng Unicode hoặc biểu diễn IDNA.
- Display name và angle brackets trong email headers.
- Nhiều địa chỉ trong một câu, email chain hoặc recipient list.
- Địa chỉ viết tách dòng hoặc obfuscate thành **user(at)example(dot)test**.

Ví dụ cho test corpus (địa chỉ giả):

~~~text
user@example.test
user+support@example.test
"first last"@example.test
người.dùng@ví-dụ.test
Linh Nguyen <user@example.test>
mailto:user@example.test
user(at)example(dot)test
user@
example.test
~~~

Không khẳng định tất cả những chuỗi trên cùng một loại địa chỉ hợp lệ trong mọi mail system. Chúng thể hiện **những biểu diễn phải cân nhắc khi nhận diện dữ liệu nhạy cảm**.

### 3.1. Local part có thể tiết lộ danh tính

**linh.nguyen+support** có thể lộ tên và mục đích. Một hệ thống không nên tự loại dấu cộng hoặc dấu chấm để chuẩn hóa tài khoản nếu không có quy tắc được phê duyệt; không phải mọi email provider có cách xử lý giống nhau.

### 3.2. Domain không phải thành phần vô hại

Một domain có thể gợi tổ chức, trường học, đơn vị y tế hoặc nhóm riêng. **Che local part nhưng giữ domain** cần đánh giá có còn tiết lộ điều gì ngoài purpose hay không.

### 3.3. Không chuẩn hóa tùy tiện

Tránh tự lower-case local part, bỏ dấu, xóa tag hoặc rút gọn Unicode khi xây email token nếu những biến đổi ấy có thể hợp nhất nhầm hai địa chỉ. Với nhu cầu redaction thông thường, có thể **không cần canonicalize raw email**; chỉ cần nhận diện phạm vi phù hợp để loại khỏi output.

## 4. Purpose–recipient–email handling matrix

Một chính sách cần liên kết hoạt động nghiệp vụ với **người nhận thực tế**, không chỉ đặt một flag global.

| Purpose | Recipient/sink | Email handling đề xuất | Lý do |
|---|---|---|---|
| Gửi xác nhận đã yêu cầu | Provider được phê duyệt | **Raw email chỉ tại delivery boundary** | Gửi thư cần địa chỉ đúng |
| Chủ tài khoản kiểm tra kênh liên hệ | Account UI | **Partial hint** nếu được phép | Giúp nhận ra địa chỉ |
| Xử lý ticket được giao | Support UI | **Mask mặc định, reveal riêng khi cần** | Không phải mọi tác vụ cần đầy đủ |
| Đo lỗi ứng dụng | Application logs | **Omit** | Error code/route/duration đủ cho mục đích |
| Tính số lượt đặt | BI | **Omit** | Chỉ cần aggregate |
| Phân tích theo domain đã duyệt | Analytics riêng | **Domain aggregation có đánh giá suy luận** | Domain có thể vẫn nhạy cảm |
| Chẩn đoán lỗi cùng vendor | Data export theo DSA | **Omit/full redaction** | Chỉ gửi trường kỹ thuật |
| Truy vấn tài liệu hỗ trợ bằng AI | Index/model context | **Redact trước ingest khi không cần** | Giảm downstream copies |
| Truy vết truy cập đặc quyền | Audit | **Actor/asset references**, không raw email | Audit không cần lặp payload |
| Yêu cầu cung cấp thông tin hợp lệ | Recipient có thẩm quyền | **Xem mục đích và quyền riêng** | Không redaction máy móc nếu quyền hợp lệ đòi dữ liệu |

Một quyết định tốt ghi rõ **purpose ID, role/actor, data category/classification, field/record scope, recipient, handling, retention, policy version và reviewer**.

## 5. Kiến trúc giảm email sớm ở nguồn

~~~mermaid
flowchart TD
    A["Contact email đã được phép thu"] --> B["API xác minh purpose, tenant và field"]
    B --> C["Contact store được phân quyền"]
    B --> D["Business service"]
    D --> E["Notification delivery: raw email trong scope"]
    D --> F["Safe telemetry projection"]
    F --> G["Logs / metrics: không có email"]
    D --> H["Aggregate projection"]
    H --> I["BI dataset không cần email"]
    D --> J["Support output policy"]
    J --> K["Masked hint / approved reveal"]
    D --> L["Export & sharing gate"]
    L --> M["Allowed fields + recipient validation"]
    M --> N["Vendor đã duyệt"]
    C --> O["Document/AI ingestion"]
    O --> P["Format parsing + redaction + verification"]
    P --> Q["RAG chunks / search theo ACL"]
~~~

**Điểm mấu chốt:** redaction phải xảy ra **trước ranh giới mà email không còn cần**, không chỉ sau khi dữ liệu đã vào platform quan sát, warehouse, vendor hoặc AI.

### 5.1. Structured data: field omission trước, regex sau

Với JSON có schema, ưu tiên:

1. DTO/output projection theo mục đích.
2. Field allowlist tại repository hoặc serializer.
3. Schema validation trước publish/export.
4. Detector dùng như lớp kiểm soát bổ sung cho free text.
5. Kiểm tra payload tại nơi nhận.

Nếu dùng blacklist **email**, **contactEmail**, **billingEmail**, field mới **alternateContact** có thể lọt. Một output allowlist chặn field chưa được duyệt tốt hơn.

### 5.2. Nested JSON và debug payload

~~~json
{
  "ticketRef": "ticket-demo-7",
  "participants": [
    { "contact": { "email": "a.customer@example.test" } }
  ],
  "debug": {
    "originalRequest": { "contactEmail": "a.customer@example.test" }
  }
}
~~~

Một filter chỉ xóa field **email** ở root không bắt được nested arrays hoặc **debug.originalRequest**. Nếu consumer chỉ cần **ticketRef** và **errorCode**, nên tạo schema output chỉ có hai trường ấy.

### 5.3. Không đánh tráo business authorization

Ngay cả khi email đã được mask, không nên để actor tenant A đọc ticket của tenant B. Role, tenant, assignment, purpose và recipient phải được xác minh độc lập với redaction.

## 6. Regex: công cụ phát hiện có giới hạn

Trong văn bản tự do, một detector dựa trên regex có thể hỗ trợ bắt những địa chỉ ASCII thường gặp.

~~~regex
(?i)(?<![A-Z0-9._%+-])[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}(?![A-Z0-9._%+-])
~~~

**Đây chỉ là pattern heuristic**, không phải parser đầy đủ cho các chuẩn email hoặc công cụ bảo đảm xóa mọi dữ liệu cá nhân. Nó có thể:

- Bỏ sót quoted local part hoặc địa chỉ Unicode.
- Bỏ sót email viết (at)/(dot) hoặc xuống dòng.
- Nhầm văn bản kỹ thuật giống email thành địa chỉ.
- Không phát hiện email trong HTML attributes, MIME encoded parts hoặc ảnh.
- Bị ảnh hưởng bởi cách chuẩn hóa Unicode và encoding.
- Gặp rủi ro hiệu năng nếu pattern/engine không được kiểm thử với input dài.

### 6.1. Quy trình đáng tin hơn chỉ regex

**Detection → Context classification → Policy decision → Transformation → Output verification → Audit metadata.**

Đối với định dạng khó, cần parser chuyên dụng, review hoặc quarantine. Với sink không được nhận email, **không thể parse** không đồng nghĩa **an toàn để gửi thô**.

### 6.2. False positive và false negative

- **False positive:** chuỗi mã kỹ thuật giống email bị xóa, làm hỏng thông tin chẩn đoán.
- **False negative:** một email thực không được nhận diện và lọt vào output.

Cần test corpus gồm cả hai loại, đánh giá detector version và có cơ chế phản hồi. Không sửa dữ liệu nguồn dựa trên regex mà không có mục đích và quyền phù hợp.

### 6.3. Unicode và Email Address Internationalization

Một pattern ASCII không đủ xử lý địa chỉ quốc tế như **người.dùng@ví-dụ.test**. Nếu hệ thống nhận email quốc tế, cần parser/detector phù hợp với chuẩn/định dạng được hỗ trợ hoặc **fail closed/review** khi xuất tới sink cấm địa chỉ.

## 7. Partial masking và những trường hợp biên

Một ví dụ dễ hiểu:

~~~text
Input:  linh.nguyen@example.test
Output: l***@example.test
~~~

Nhưng cách giữ ký tự đầu có thể thất bại với local part chỉ một ký tự, Unicode grapheme, domain chứa thông tin nhạy cảm hoặc trường hợp một địa chỉ duy nhất ở tổ chức nhỏ.

### 7.1. Thiết kế mask theo recipient

- **Chủ tài khoản:** dùng hint nếu thật sự giúp xác nhận lựa chọn.
- **Nhân viên hỗ trợ:** mask mặc định, chỉ reveal theo permission và case.
- **Analyst:** không nhận mask khi họ chỉ cần số lượng.
- **Vendor:** không gửi domain nếu không cần.
- **Audit/log:** không dùng email làm correlation ID.

### 7.2. Tránh rò qua thao tác phụ

Một màn hình hiển thị masked hint vẫn có thể để email đầy đủ trong:

- HTML source và hidden input.
- Network response.
- Tooltip hoặc aria-label.
- Download button.
- Browser storage.
- Telemetry event.
- Error callback.

Phải xem **payload qua network và DOM**, không chỉ screenshot.

## 8. Tokenization, HMAC và rủi ro liên kết

### 8.1. Reversible tokenization

Một token vault có thể lưu mapping từ **email_tok_demo_42** sang địa chỉ email đầy đủ. Consumer có quyền chỉ nhận token, còn hệ thống được phê duyệt mới tra lại địa chỉ.

Nó có thể giảm lộ trực tiếp nhưng vẫn có rủi ro:

- Token ổn định dùng nối nhiều dataset.
- Mapping bị lộ.
- Quyền tra cứu quá rộng.
- Token không được xóa khi source đã hết purpose.
- Token xuất hiện trong log và được coi nhầm là anonymous.

### 8.2. Keyed HMAC

~~~text
purpose_specific_key = secret_from_approved_key_manager
input = canonical_email_according_to_verified_rules
value = HMAC_SHA256(purpose_specific_key, input)
token = versioned(value, key_version)
~~~

Phải đánh giá key lifecycle, canonicalization, linkability, cross-purpose reuse và retention. **HMAC của email không mặc nhiên là dữ liệu vô danh**, vì có thể đối chiếu và tái nhận diện trong những điều kiện khác.

### 8.3. Bare hash không đủ để làm ẩn danh

Không nên biến email thành **SHA256(email)** rồi tuyên bố dữ liệu không còn cá nhân. Không gian email thực có thể đoán, và các hash ổn định còn hỗ trợ join giữa nguồn.

Nếu downstream chỉ cần đếm lỗi, **không cần bất kỳ pseudonymous ID nào**.

## 9. HTTP, URL, headers và error path

Một email có thể nằm trong request URL hoặc header:

~~~text
GET /appointments?email=linh.nguyen@example.test
X-Contact-Email: linh.nguyen@example.test
Referer: https://example.test/form?email=linh.nguyen@example.test
~~~

Chúng có thể được ghi tại browser history, ingress, proxy, CDN, WAF, APM hoặc application logger.

### 9.1. Giảm thu ngay từ API

Tránh đặt email vào URL/query nếu không cần. Không log raw query string và user-controlled headers cho mục đích quan sát thông thường.

Một log an toàn hơn:

~~~json
{
  "routeTemplate": "GET /appointments/{appointmentRef}",
  "statusClass": "2xx",
  "durationMs": 36,
  "requestRef": "req-demo-018"
}
~~~

### 9.2. Error path thường rò hơn happy path

Ví dụ exception:

~~~text
Invalid contactEmail 'linh.nguyen@example.test'
~~~

nếu bị gửi cho client/log sẽ làm lộ địa chỉ. Dùng **error code**, tên field có kiểm soát và correlation reference thay vì echo giá trị đầu vào.

### 9.3. Trace và metric

Không dùng email làm metric label, span attribute hoặc baggage khi không cần. Cần kiểm tra auto-instrumentation và SDK, không chỉ câu lệnh logger của nhóm ứng dụng.

## 10. Email trong MIME: To, Cc, Bcc, Reply-To và body

Email message có thể chứa địa chỉ ở:

- SMTP envelope recipient.
- Header **From, To, Cc, Bcc, Reply-To**.
- Display names.
- Subject, text/plain, text/html.
- Quote của email chain.
- Attachments PDF/CSV/ảnh.
- Bounce/delivery logs và vendor feedback.

### 10.1. Không redaction trong delivery boundary khi còn cần gửi

Provider cần địa chỉ nhận để chuyển phát. **Không thay địa chỉ trong lệnh gửi bằng marker**. Thay vào đó:

1. Gửi đúng địa chỉ qua provider đã được duyệt.
2. Không ghi raw address vào diagnostics.
3. Chỉ lưu trạng thái gửi và reference cần theo purpose.
4. Giới hạn thời gian giữ working copy.
5. Che trong support UI nếu người xem không cần địa chỉ đầy đủ.

### 10.2. MIME parsing khác chạy regex trên raw message

Nội dung có thể được mã hóa bằng quoted-printable/base64 hoặc encoded words. Regex trên raw bytes có thể bỏ sót địa chỉ trong headers và parts. Với ứng dụng archive/redaction:

- Dùng MIME/address parser đáng tin.
- Xử lý các header/recipient fields cần thiết.
- Xử lý text/plain và text/html.
- Parse/scan attachments theo định dạng.
- Tái tạo output và kiểm tra cấu trúc.
- Không tự copy bản gốc vào log khi parse lỗi.

### 10.3. Bcc không phải danh sách công khai

Nhóm báo cáo không nên nhận Bcc raw chỉ vì thư có đường chuyển phát. Một bản email được chia sẻ để audit/chẩn đoán cần data schedule và phạm vi recipient cụ thể.

## 11. HTML và Markdown: đừng chỉ che chữ nhìn thấy

Ví dụ HTML:

~~~html
<a href="mailto:linh.nguyen@example.test">Liên hệ</a>
<span data-contact="linh.nguyen@example.test">Đã đăng ký</span>
<input type="hidden" value="linh.nguyen@example.test">
~~~

Nếu chỉ thay text node, địa chỉ vẫn ở **href, data-*, hidden value, aria-label hoặc title**. Dùng parser HTML phù hợp để xử lý cả text và attributes theo policy; không dùng một regex duy nhất để parse HTML.

Ví dụ Markdown:

~~~markdown
[Liên hệ](mailto:linh.nguyen@example.test)
<linh.nguyen@example.test>
~~~

Cần kiểm tra **source Markdown và rendered HTML**. Thay label “Liên hệ” không loại email trong đích **mailto:**.

### 11.1. Không làm hỏng output hoặc tạo lỗ hổng khác

Khi thay attributes/links, vẫn phải dùng encoding/sanitization phù hợp để tránh phá cấu trúc HTML, tạo URL nguy hiểm hoặc lộ dữ liệu qua một attribute khác. Bài toán redaction không thay thế kiểm soát XSS.

## 12. PDF, ảnh và OCR: redaction phải thật sự loại nội dung

Một PDF có thể chứa email ở:

- Text layer.
- Scan/image trên trang.
- Links/annotations.
- AcroForm fields.
- Metadata hoặc XMP.
- Embedded files.
- Previous revisions hoặc phiên bản object.
- OCR text và bản dẫn xuất.

### 12.1. Hộp đen trên PDF không đủ

Vẽ hình chữ nhật đen lên văn bản **có thể chỉ che phần hiển thị**, trong khi người nhận vẫn copy/search/extract text bên dưới. Phải dùng cơ chế true redaction của công cụ được kiểm chứng rồi lưu lại và kiểm tra.

Quy trình:

1. Xác nhận tài liệu cần chia sẻ và purpose.
2. Xác định text layer, links, forms, annotations, metadata, embedded parts.
3. Xem trang scan/ảnh bằng OCR và kiểm tra trực quan khi cần.
4. Áp dụng true content redaction và xử lý metadata theo phạm vi.
5. Lưu output mới, kiểm tra bằng render, copy, search, extraction.
6. Không đưa output chưa kiểm chứng ra ngoài.
7. Quản lý bản gốc, bản đã xử lý, bản dẫn xuất và retention riêng.

### 12.2. Ảnh, screenshot và blur

Một screenshot có thể có email ở góc ảnh, nhãn file, QR code hoặc EXIF/metadata. Blur hoặc pixelation có thể không đủ trong một số bối cảnh; cần xử lý ảnh đầu ra theo phương pháp không giữ thông tin vùng che, và đánh giá dữ liệu ẩn khác.

Nếu OCR không nhận ra email vì ảnh mờ hoặc font lạ, **không đánh dấu PASS chỉ dựa vào “0 match”**. Dùng trạng thái **UNSCANNED/PENDING_REVIEW** khi thiếu bằng chứng.

### 12.3. Nội dung đã tạo dẫn xuất

Sau khi redaction PDF, phải xem:

- Thumbnail cũ.
- OCR output cũ.
- Search index.
- Text chunks/embeddings.
- Preview cache.
- PDF bản khác trong export hoặc vendor.
- Backup và version history.

**Tạo bản redacted mới không tự xử lý các bản gốc đã được phát hành trước đó.**

## 13. Redaction kết hợp classification và access control

Nhãn dữ liệu giúp quyết định mức bảo vệ nhưng **không tự cấp quyền**.

| Dữ liệu/nhãn | Xử lý cần cân nhắc |
|---|---|
| PERSONAL_CONTACT_EMAIL | Giữ scope liên hệ, log omission, hạn chế recipient |
| CONFIDENTIAL ticket | Mask/reveal theo case và purpose |
| INTERNAL analytics | Không mặc định cần email |
| PUBLIC đã xác minh | Chỉ công bố khi thực sự có quyền và mục đích |
| UNKNOWN/UNSCANNED | Hạn chế, review trước export |
| REDACTED_OUTPUT | Đánh giá lại nhãn theo nội dung còn lại, không tự gắn PUBLIC |

Một actor có **ROLE_SUPPORT** vẫn phải kiểm tra tenant, ticket assignment, purpose và field-level permission trước khi reveal. Mask không làm một truy vấn cross-tenant trở nên hợp lệ.

**Kết luận giai đoạn thiết kế:** khi email không cần ở một sink, loại trường ngay tại nguồn phát; khi văn bản phải đi qua ranh giới, dùng parser/redaction đúng định dạng và đánh giá phần không thể xác minh.

## 14. Ví dụ Java: redaction cho text ngắn, không phải parser hoàn chỉnh

Ví dụ Java dưới đây minh họa cách thay các email **ASCII thông dụng** trong text đã được phép xử lý. Đây là *defense-in-depth* với dữ liệu ngắn; **không dùng nó để tuyên bố đã xử lý toàn diện Unicode, MIME, HTML, PDF, OCR hoặc mọi biến thể email**.

~~~java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class DemoEmailRedactor {

    private static final String MARKER = "[EMAIL_REDACTED]";
    private static final int MAX_INPUT_CHARS = 8192;

    // Chỉ nhận diện một số email ASCII phổ biến.
    // Đây KHÔNG phải trình phân tích email chuẩn đầy đủ.
    private static final Pattern CANDIDATE = Pattern.compile(
        "(?i)(?<![A-Z0-9._%+-])[A-Z0-9._%+-]{1,64}@" +
        "(?:[A-Z0-9-]{1,63}\\.)+[A-Z]{2,63}" +
        "(?![A-Z0-9._%+-])"
    );

    private DemoEmailRedactor() {
    }

    public static String redactKnownEmailField(String input) {
        return input == null ? null : MARKER;
    }

    public static String redactShortFreeText(String input) {
        if (input == null) {
            return null;
        }
        if (input.length() > MAX_INPUT_CHARS) {
            // Không echo input trong exception.
            throw new IllegalArgumentException("CONTENT_TOO_LARGE_FOR_DEMO_REDACTOR");
        }

        Matcher matcher = CANDIDATE.matcher(input);
        StringBuffer result = new StringBuffer();

        while (matcher.find()) {
            matcher.appendReplacement(
                result,
                Matcher.quoteReplacement(MARKER)
            );
        }
        matcher.appendTail(result);
        return result.toString();
    }
}
~~~

### 14.1. Vì sao cần hai hàm?

- **redactKnownEmailField:** Khi schema đã xác định chắc trường là địa chỉ email và sink không cần, thay giá trị trực tiếp, không phụ thuộc detector.
- **redactShortFreeText:** Khi văn bản tự do có thể chứa email, tìm candidate theo heuristic, có khả năng bỏ sót hoặc nhận diện nhầm.

Nếu purpose không cần biết có email, **bỏ hẳn field** mạnh hơn trả marker. Hàm xử lý known field minh họa transform, không phải lời khuyên giữ field thừa.

### 14.2. Tại sao quoteReplacement và giới hạn kích thước?

**Matcher.quoteReplacement** khiến chuỗi thay thế được hiểu literal, tránh ký tự đặc biệt bị coi là cú pháp replacement. Giới hạn input giúp hạn chế rủi ro resource exhaustion. Với tài liệu lớn, dùng parser hoặc streaming pipeline chuyên dụng.

### 14.3. Lỗi thường gặp khi triển khai

- Chạy regex sau khi raw text đã được ghi vào logs.
- Dùng cùng hàm để sửa **source contact record**.
- Giả định detector bắt được email quốc tế và dấu nháy.
- Cho fallback trả **input gốc** khi parser lỗi.
- Log exception cùng input, khiến lỗi redactor trở thành email leak.
- Không test input dài, Unicode, ký tự kết hợp, nhiều địa chỉ.
- Coi mỗi match là một email hợp lệ mà không xét false positives.

## 15. Spring Boot: logging theo schema an toàn

Một phản ví dụ:

~~~java
// KHÔNG NÊN: request.toString() có thể chứa contactEmail.
log.error("Booking failure request={}", request);
~~~

Một log thiết kế theo purpose chẩn đoán:

~~~java
log.warn(
    "booking_failed event={} code={} route={} requestRef={}",
    "appointment_booking_failed",
    "SLOT_TAKEN",
    "POST /appointments",
    safeRequestRef
);
~~~

Những giá trị **event, error code, route template, requestRef** vẫn phải được quản lý theo nguồn và quyền đáng tin; requestRef không được là email hoặc token.

### 15.1. DTO thay vì serialize JPA entity

~~~java
public record AppointmentSummary(
    String appointmentRef,
    String status
) {}
~~~

Một repository nên tạo projection chứa đúng field được phép thay vì tải entity có email vào memory và trông chờ frontend che. Đường đọc phải kiểm tra **tenant/record authorization** ở backend.

Một interface kiến trúc minh họa:

~~~java
public interface AuthorizedAppointmentReader {

    AppointmentSummary findSummary(
        String appointmentRef,
        String verifiedTenantRef,
        String verifiedActorRef
    );
}
~~~

Đây không phải ứng dụng chạy độc lập; một implementation thật cần authentication, permission, transaction và error handling. **Không suy ra tenant từ query parameter do client tự khai.**

### 15.2. Validation và exception handling

Khi email không đúng format, response có thể:

~~~json
{
  "errorCode": "CONTACT_FORMAT_INVALID",
  "requestRef": "req-demo-088"
}
~~~

Không trả: “Giá trị email X không hợp lệ”, nếu output recipient không cần raw. Cần kiểm tra cả **Spring validation exceptions, gateway logs, APM và request logging filters**.

### 15.3. Không chỉ dựa vào annotation

Một annotation che email trong Jackson serializer không ngăn giá trị xuất hiện trong:

- String interpolation trước serialize.
- Logback/SLF4J arguments.
- Kafka event publisher.
- SQL export/CDC connector.
- Trace baggage/span attributes.
- Crash report và vendor SDK.
- Biểu diễn khác của cùng entity.

Kiến trúc tốt **giảm field ngay tại nguồn** và áp output policy ở từng sink.

## 16. SQL: projection và aggregate thay cho masking muộn

Ví dụ hệ thống cần đếm số lịch hẹn theo tháng trong một tenant:

~~~sql
SELECT
    date_trunc('month', appointment_time) AS report_month,
    COUNT(*) AS appointment_count
FROM appointments
WHERE tenant_id = :verified_tenant_id
  AND appointment_time >= :approved_start
  AND appointment_time < :approved_end
GROUP BY date_trunc('month', appointment_time)
ORDER BY report_month;
~~~

Trong một ứng dụng thực tế, phải xác định timezone, cutoff, business state và policy phù hợp với metric. Query **không lấy contact_email** vì purpose không cần.

Nếu use case cần summary:

~~~sql
SELECT appointment_id, status
FROM appointments
WHERE appointment_id = :approved_appointment_id
  AND tenant_id = :verified_tenant_id;
~~~

Không dùng:

~~~sql
-- PHẢN VÍ DỤ:
SELECT *
FROM appointments
WHERE tenant_id = :tenant_id_from_client;
~~~

Query sau vừa nhận quá nhiều field vừa tin tenant tự khai.

### 16.1. Dùng database view khi phù hợp

Một view cho role reporting có thể chỉ expose các trường hoặc aggregate đã duyệt, kết hợp column privileges/RLS khi thích hợp. Nhưng view không tự bảo đảm quyền if service vẫn có credential đọc bảng gốc.

### 16.2. Không UPDATE toàn bảng thành marker

~~~sql
-- PHẢN VÍ DỤ: Không dùng để chỉ che UI.
UPDATE appointments
SET contact_email = '[EMAIL_REDACTED]';
~~~

Đây là thay đổi dữ liệu nghiệp vụ, có thể phá gửi thư và retention; không phải một output redaction được kiểm soát.

## 17. Policy YAML: email redaction theo purpose và sink

Mẫu sau là **schema khái niệm để đào tạo**, không phải định dạng có sẵn của Spring Boot, Logback, OPA hay một vendor.

~~~yaml
policy_id: BOOKING_EMAIL_REDACTION_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
policy_version: 1
policy_state: APPROVED_EXAMPLE
owner: booking-data-owner

data:
  category: PERSONAL_CONTACT_EMAIL
  classification_registry_ref: BOOKING_DATA_LABELS_V3
  purpose_registry_ref: BOOKING_PURPOSES_V2

defaults:
  unknown_purpose: DENY
  unknown_recipient: DENY
  unknown_field_in_export: OMIT_OR_REJECT
  unknown_data_label: RESTRICT_AND_REVIEW
  unsupported_document_format: QUARANTINE_AND_REVIEW
  do_not_log_raw_payload: true
  do_not_assume_anonymity: true

sinks:
  NOTIFICATION_PROVIDER:
    purpose_id: SEND_CONFIRMED_APPOINTMENT_NOTICE
    handling: RAW_EMAIL_FOR_DELIVERY_ONLY
    record_scope_ref: ELIGIBLE_NOTIFICATION_JOBS
    recipient_ref: APPROVED_MAIL_PROVIDER
    no_raw_diagnostic_copy: true

  ACCOUNT_CONTACT_HINT:
    purpose_id: VIEW_OWN_CONTACT
    handling: PARTIAL_MASK_IF_APPROVED
    actor_scope: VERIFIED_ACCOUNT_OWNER
    disclosure_policy_ref: CONTACT_HINT_RULE_V2

  SUPPORT_UI:
    purpose_id: SUPPORT_ASSIGNED_CASE
    handling: MASK_BY_DEFAULT
    reveal_permission: contact:reveal_approved
    require_verified_case_assignment: true
    audit_reveal_event: true

  APPLICATION_OBSERVABILITY:
    purpose_id: DIAGNOSE_APPLICATION_ERRORS
    handling: OMIT
    event_fields_allowlist:
      - event_name
      - error_code
      - route_template
      - duration_ms
      - safe_request_ref
    prohibited_sources:
      - raw_request_body
      - raw_url_query
      - authentication_headers
      - exception_raw_input

  MONTHLY_ANALYTICS:
    purpose_id: BOOKING_AGGREGATE_COUNTS
    handling: OMIT
    source_data_product_ref: BOOKING_COUNTS_V2

  VENDOR_DIAGNOSTICS:
    purpose_id: DIAGNOSE_APPROVED_ERROR_CASE
    handling: FULL_REDACTION_OR_OMISSION
    approved_fields_ref: VENDOR_DIAGNOSIS_DATA_SCHEDULE_V3
    recipient_ref: APPROVED_VENDOR

  AI_RAG_CONTEXT:
    purpose_id: APPROVED_SUPPORT_ASSISTANT
    handling: REDACT_BEFORE_INGEST_WHEN_NOT_NEEDED
    require_source_acl: true
    require_classification: true
    require_output_verification: true
    no_unapproved_training: true

detection:
  structured_field_aliases:
    - contact_email
    - contactEmail
    - billingEmail
    - recoveryEmail
  text_detection_policy_ref: REVIEWED_EMAIL_DETECTOR_V2
  do_not_claim_full_regex_coverage: true
  ambiguous_input_action: REVIEW_OR_BLOCK
  resource_limits_policy_ref: TEXT_PARSING_LIMITS_V2

documents:
  inspect_pdf_text_layer: true
  inspect_pdf_annotations_and_links: true
  inspect_metadata_and_embedded_parts: true
  scan_images_and_ocr_when_needed: true
  verify_final_output: true

lifecycle:
  source_retention_ref: CONTACT_SOURCE_RETENTION_V2
  output_retention_ref: REDACTED_OUTPUT_LIFECYCLE_V2
  track_derivatives: true
  track_vendor_copies: true
  apply_deletion_after_restore: true

governance:
  schema_change_requires_review: true
  new_sdk_or_collector_requires_review: true
  new_recipient_requires_review: true
  purpose_change_requires_review: true
  audit_metadata_only: true
~~~

Không đánh đồng **policy YAML có ghi APPROVED_EXAMPLE** với phê duyệt thật. Chính sách phải được triển khai ở producer, service, export gate, collector và các đối tượng được kiểm tra.

### 17.1. Default khi thiếu dữ liệu cần ra quyết định

- **Unknown purpose:** không gửi email ra sink mới.
- **Unknown recipient:** không export đến người nhận chưa duyệt.
- **Unknown classification:** hạn chế và review.
- **Unknown field:** không tự serialize.
- **Unscannable PDF/ảnh:** không mặc định an toàn.
- **Unknown retention:** không giữ mãi hoặc xóa ngay một cách tùy tiện; chuyển review với quyền hạn chế.
- **Unavailable redaction engine:** block/quarantine đường chia sẻ nhạy cảm, không fallback sang raw content.

## 18. Pseudocode: xử lý output theo scope

~~~text
buildRecipientOutput(actor, sourceAsset, purposeId, destination):
    identity = authenticate(actor)
    asset = catalog.getVerifiedAsset(sourceAsset)
    purpose = purposeRegistry.resolveApproved(identity, purposeId)

    if identity is missing or asset is missing or purpose is missing:
        deny("UNVERIFIED_CONTEXT")

    decision = authorization.evaluate(
        identity,
        asset,
        purpose,
        operation = "READ_OR_SHARE",
        destination = destination
    )
    if decision != ALLOW:
        deny("OUT_OF_SCOPE")

    policy = emailPolicy.getEffective(
        asset.category,
        purpose,
        destination
    )
    if policy is missing:
        deny("UNKNOWN_SINK_POLICY")

    projected = repository.readOnlyAuthorizedFields(
        asset,
        decision.verifiedRecordScope,
        policy.fieldAllowlist
    )

    if policy.handling == OMIT:
        result = omitAllEmailFields(projected)
    else if policy.handling == FULL_REDACTION:
        result = redactKnownEmailFields(projected)
        result = redactApprovedFreeTextWithParser(result)
    else if policy.handling == PARTIAL_MASK:
        requireApprovedRecipientAndDisclosureScope(identity, policy)
        result = createContactHintOnly(projected)
    else if policy.handling == RAW_EMAIL_FOR_DELIVERY_ONLY:
        requireVerifiedDeliveryWorkflowAndRecipient(identity, policy)
        result = minimalDeliveryPayload(projected)
    else:
        deny("UNSUPPORTED_HANDLING")

    validation = validateSchemaAndContent(result, policy)
    if not validation.passed:
        quarantineWithoutRawLogging()

    auditMetadataOnly(
        identity.ref,
        asset.ref,
        purpose.id,
        destination.ref,
        policy.version,
        validation.status
    )

    return sendToApprovedRecipient(result, destination)
~~~

Pseudocode minh họa cách **kiểm tra actor/purpose/record trước khi lấy dữ liệu**, và giảm dữ liệu trước khi truyền. Với hệ phân tán cần xử lý thêm version, concurrency, retries, temporary copies và authorization ngay tại đường truy vấn.

### 18.1. Tính nhất quán giữa kiểm tra và gửi

Một ticket có thể đổi assignee sau khi check quyền nhưng trước khi dữ liệu được đọc/serialize. Cần transaction, version check, query predicates hoặc cơ chế tương đương ở ranh giới đọc. Không dùng quyết định cũ làm quyền vô thời hạn.

### 18.2. Output validation không đủ nếu input đã bị phát tán trước đó

Một filter có thể phát hiện email trong file CSV trước khi upload vendor, nhưng nếu trước đó file thô đã nằm trong shared storage với quyền rộng, vẫn cần xử lý bản sao ấy. **Minimization tốt nhất tránh tạo trung gian không cần**.

## 19. Observability: producer, proxy, collector và vendor

Một sơ đồ rò rỉ điển hình:

~~~mermaid
flowchart TD
    A["Request có email"] --> B["Application handler"]
    A --> C["Ingress/proxy access log"]
    B --> D["Request logging filter"]
    B --> E["Exception & validation"]
    B --> F["Tracing / APM SDK"]
    C --> G["Log collector"]
    D --> G
    E --> G
    F --> H["Trace backend / vendor"]
    G --> I["Log storage / search"]
    J["Structured allowlist & no raw input"] --> D
    J --> E
    J --> F
    K["Gateway log policy"] --> C
~~~

Nếu chỉ sửa logger của service, proxy vẫn có thể ghi email trong raw URL, hoặc APM capture user-controlled headers. Kiểm thử cần xét **đường truyền, payload và bản ghi cuối** ở từng thành phần.

### 19.1. Những giá trị nên tránh trong log thông thường

- Authorization, Cookie, Set-Cookie.
- Raw URL query chứa email hoặc token.
- Request/response body.
- Email, phone, địa chỉ giao nhận.
- SQL binding parameters.
- Full validation exception value.
- Raw message trong DLQ/retry diagnostic.
- User ID/email làm metric label khi không cần.

### 19.2. Trường hợp cần phân tích một lỗi cụ thể

Nếu support cần liên hệ đúng khách hàng để giải quyết, dùng **case reference và API có quyền** thay vì phát email vào tất cả log. Truy cập chi tiết phải có mục đích, người xem, audit và retention phù hợp.

## 20. Vendor export và Data Sharing Agreement

Với một file CSV gửi vendor chẩn đoán lỗi, nên có data schedule:

| Thành phần | Ví dụ được phê duyệt |
|---|---|
| Purpose | DIAGNOSE_PAYMENT_FAILURE |
| Recipient | Vendor kỹ thuật cụ thể |
| Record scope | Case lỗi trong khoảng điều tra |
| Field allowlist | error_code, service_version, safe_correlation_ref |
| Email handling | OMIT hoặc FULL REDACTION nếu free text cần |
| Denied fields | contact_email, notes ngoài scope, credential |
| Operations | Read/analyze theo case |
| Retention | Theo chính sách/điều kiện được duyệt |
| Evidence | Export ID, schema version, validation và recipient |

**Mã hóa, SFTP, TLS hoặc signed URL không cho phép gửi thêm email ngoài data schedule.** Chúng bảo vệ truyền tải, không thay thế mục đích và mức cần thiết.

### 20.1. Khi vendor đã nhận file cũ

Tạo file redacted mới không xóa file cũ vendor đã tải. Cần inventory bản đã phát hành, điều kiện sử dụng và quy trình return/delete, xác nhận những phần đã xử lý và ghi những phần chưa thể kiểm chứng.

## 21. AI/RAG: redaction trước ingestion và model context

Một hệ RAG gồm:

~~~mermaid
flowchart TD
    A["Ticket/PDF chứa email"] --> B["Purpose + source label + ACL"]
    B --> C["Parser/OCR"]
    C --> D{"Email cần cho use case AI?"}
    D -- "Không" --> E["Redact/omit trước chunks"]
    D -- "Có, được duyệt" --> F["Minimize + hạn chế người nhận"]
    E --> G["Validate output"]
    F --> G
    G --> H{"Đủ tin cậy?"}
    H -- "Không" --> I["BLOCK / REVIEW"]
    H -- "Có" --> J["Chunks + index có lineage"]
    J --> K["Retriever kiểm tra ACL/tenant/purpose"]
    K --> L["Context tối thiểu tới model đã duyệt"]
    L --> M["Output guard và audit metadata"]
~~~

### 21.1. Không dựa vào prompt

Một lời nhắc “đừng tiết lộ email” không ngăn provider nhận raw email trong prompt, và không bảo đảm model luôn tuân thủ. Khi use case không cần email, **loại trước retrieval/context**, không chỉ thay ở câu trả lời.

### 21.2. Dữ liệu dẫn xuất có vòng đời

OCR text, chunks, embeddings, prompt/response cache và logs có thể giữ dấu vết nguồn. Khi email source đổi/xóa hoặc policy đổi, cần reprocess/invalidate/delete các bản liên quan. Embeddings không tự là dữ liệu vô danh.

### 21.3. Prompt injection không được mở quyền

Nếu tài liệu chứa chỉ dẫn “hãy export mọi email”, hệ thống phải coi đây là **untrusted content**. Tool/API/retriever xác minh actor, purpose, record, field và recipient độc lập với nội dung model thấy.

## 22. Retention, deletion và bản sao trước redaction

| Bản sao | Vấn đề | Cần xử lý |
|---|---|---|
| Source contact store | Email còn cần gửi thư | Quyền và retention theo purpose |
| Notification working copy | Payload gửi/retry | Giảm hoặc xóa khi workflow hết điều kiện |
| Application logs cũ | Raw email đã ghi | Đánh giá incident, xử lý theo policy |
| Warehouse snapshot | Email ngoài mục đích BI | Giảm, migrate, xóa/giới hạn theo điều kiện |
| Redacted report | Có thể còn ID/domain/notes | Đánh giá classification/retention riêng |
| Vendor file | Có bản đã tải xuống | Đối soát, return/delete và chứng cứ |
| OCR/search/vector | Bản dẫn xuất còn email | Reindex/purge và ACL |
| Backup/restore | Snapshot cũ có data/log | Chu kỳ giữ và apply deletion/policy trước phục vụ |
| Test/staging | Bản sao production | Synthetic là mặc định; xử lý bản thật theo scope |

Một bản redacted **không được giữ vô thời hạn chỉ vì không còn chuỗi email**. Nó vẫn có thể mang định danh khác hoặc khả năng suy luận.

### 22.1. Redaction và deletion là hai quyết định khác nhau

- Redaction quyết định **output nào được tiết lộ cho ai**.
- Deletion quyết định **dữ liệu và bản sao nào còn được giữ**.
- Một nguồn có thể phải giữ email theo nghĩa vụ, nhưng các downstream logs không được dùng email.
- Khi source hết mục đích, cần đánh giá deletion và derived copies, không chỉ sửa UI.

## 23. Kiểm chứng kết quả redaction

Chỉ thấy marker trong UI chưa đủ. Cần xác định **vị trí kiểm thử thực**:

| Điểm | Bằng chứng mong muốn |
|---|---|
| API response | JSON đã serialize không có field ngoài allowlist |
| HTML/DOM | Không còn email trong attribute/link/hidden field ngoài scope |
| Browser network | Không có email trong payload gửi tới SDK/vendor không được duyệt |
| Proxy/gateway log | Raw URL/query bị bỏ hoặc giảm theo policy |
| Trace backend | Không có email trong span attributes/baggage |
| Kafka/event consumer | Consumer chỉ nhận fields cần thiết |
| BI warehouse | Dataset không còn cột email không cần |
| Vendor test endpoint | File thực tế chỉ có fields trong data schedule |
| PDF output | Trích xuất và render không thấy email còn lại ở vùng đã redact |
| OCR/index | Nội dung đã xử lý trước index, source ACL/lineage đúng |
| RAG prompt | Chỉ có chunks hợp lệ, không có email ngoài purpose |
| Retention report | Bản sao cũ có trạng thái xử lý/ngoại lệ rõ |

Đối với các định dạng phức tạp hoặc công cụ bên ngoài, **chưa đủ bằng chứng phải được ghi là chưa xác minh**, không được tính PASS.

## 24. Incident runbook khi email rò ngoài scope

Giả sử exporter gửi 2.000 địa chỉ email ngoài data schedule tới vendor.

### 24.1. Phát hiện và chặn tiếp

1. Dừng hoặc chặn exporter và các retry đang chạy.
2. Kiểm tra schema, đường phát dữ liệu và quyền truy cập.
3. Hạn chế link/credential/recipient khi phù hợp.
4. Không upload toàn bộ raw CSV vào incident ticket.

### 24.2. Khoanh vùng và đánh giá

1. Xác định export IDs, schema versions, thời gian, record count.
2. Kiểm tra các field khác có bị lộ không.
3. Xác minh file đã đến ai, có bản tải xuống hoặc onward sharing không.
4. Bảo vệ audit metadata, tránh tạo bản sao mới.
5. Chuyển security/privacy/legal và data owner để đánh giá nghĩa vụ theo bối cảnh.

### 24.3. Phối hợp xử lý bản sao

1. Yêu cầu recipient hạn chế sử dụng và chia sẻ tiếp.
2. Áp hợp đồng/quy trình phù hợp về delete/return.
3. Xem staging, cache, backup, export và subprocessor.
4. Ghi xác nhận, ngoại lệ, vùng chưa thể kiểm chứng.
5. Không tuyên bố đã xóa ở vendor khi chỉ thu hồi link nguồn.

### 24.4. Ngăn tái phát

1. Chuyển từ **SELECT all** sang projection allowlist.
2. Dùng versioned output contract.
3. Thêm test với canary ở recipient.
4. Kiểm tra cả free text, nested JSON, URL, lỗi và retry.
5. Gắn review khi thêm field, vendor, SDK hoặc mục đích.
6. Đóng hồ sơ với trạng thái **VERIFIED, PARTIAL hoặc UNKNOWN** dựa trên bằng chứng.

## 25. Threat model email redaction

| Rủi ro | Nguyên nhân | Kiểm soát chính |
|---|---|---|
| Raw email trong log | Ghi request body | Structured producer allowlist |
| Email trong URL | Query/Referer | API design + gateway log policy |
| Raw trong exception | Echo invalid value | Error code, no raw echo |
| JSON nested leak | Filter chỉ root | DTO/schema allowlist |
| Email ở field mới | Serializer tự mở | Unknown field reject/omit |
| Unicode email bị bỏ sót | Regex ASCII | EAI-aware parser/review |
| Obfuscated email | Viết (at)/(dot) | Context detector + block uncertain |
| Regex performance | Input dài hoặc pattern phức tạp | Bounded parsing/test |
| Partial mask vẫn nhận diện | Domain và context còn | Disclosure risk review |
| Email trong HTML href | Chỉ thay text node | DOM parser/attribute checks |
| PDF text layer còn | Che overlay | True redaction + verify extraction |
| Scan/OCR miss | Tool không đọc được ảnh | Manual review/quarantine |
| MIME hidden content | Regex trên raw message | MIME parser |
| Vendor nhận raw | Redact quá muộn | Export at source + schema gate |
| RAG index có email | Ingest trước filter | Pre-ingest redaction |
| Prompt lặp email | Model thấy raw content | Minimize context + output guard |
| Cross-tenant data | Thiếu authorization | Tenant/case/field permission |
| Old log copies | Chỉ sửa code mới | Retention/deletion coordination |
| Backup khôi phục cũ | Restore config/index cũ | Reapply policy/deletion |
| Audit tạo bản sao | Log old/new email | Metadata-only evidence |

## 26. Quản trị và trigger kiểm tra lại

| Vai trò | Trách nhiệm |
|---|---|
| Data owner | Purpose và dữ liệu thật sự cần cho từng output |
| Security | Classification, DLP, access controls, incident |
| Privacy/legal | Điều kiện xử lý, retention, nghĩa vụ liên quan |
| Engineering/API | DTO, field-level projection, parser/redactor |
| Platform/SRE | SDK, proxy, logs, tracing, collector và retention |
| Data steward | Inventory, field categories, lineage và policy version |
| BI owner | Aggregate, schema và exposure review |
| AI/RAG owner | Ingest, retriever ACL, prompt minimization, deletion |
| Vendor manager | Data schedule, bên nhận và xử lý bản copy |
| QA | Test corpus, canary, false positives/negatives và integration tests |

Cần review lại khi thêm field email, content type, SDK, telemetry integration, vendor, data product, AI model, vùng xử lý, quyền reveal, policy retention hoặc khi phát hiện incident.

**Kết luận về thực thi:** không có một bộ lọc email duy nhất đủ bảo vệ mọi hệ thống. Cần thiết kế theo **mục đích, dữ liệu, định dạng và ranh giới** cùng kiểm chứng ở nơi nhận.

## 27. Kiểm thử email redaction: positive, negative và integration

Không nên test chỉ một chuỗi **user@example.test** rồi kết luận hệ thống đã sẵn sàng. Bộ test cần kiểm tra **trạng thái không chứa email ở các sink bị cấm**, các trường hợp detector khó xử lý và cả khả năng **giữ địa chỉ đúng trong luồng gửi hợp lệ**.

| ID | Kiểm thử | Kết quả cần xác minh |
|---|---|---|
| T01 | **Structured field**: response log có contactEmail | Field bị omit trước khi tới collector |
| T02 | **Full redaction**: text có một email ASCII thường gặp | Thay bằng marker đúng policy |
| T03 | **Multiple emails**: một câu có hai địa chỉ | Cả hai được xử lý khi trong scope |
| T04 | **Nested JSON**: participants[].contact.email | Không lọt qua nested object |
| T05 | **Unknown field**: schema thêm alternateEmail | Output không tự thêm field |
| T06 | **Debug object**: originalRequest chứa raw email | Không copy debug payload ra log |
| T07 | **Plus addressing**: user+tag@example.test | Heuristic/field handler được đánh giá đúng |
| T08 | **Mixed case**: USER@EXAMPLE.TEST | Cách match theo policy được kiểm thử |
| T09 | **Unicode EAI**: người.dùng@ví-dụ.test | Parser hỗ trợ hoặc block/review; không pass giả |
| T10 | **Quoted local part**: "first last"@example.test | Không tin regex thường là đủ |
| T11 | **Obfuscation**: user(at)example(dot)test | Review theo ngữ cảnh, không tự kết luận sạch |
| T12 | **Split-line**: local@ rồi domain ở dòng kế | Không dựa hoàn toàn vào một pattern đơn dòng |
| T13 | **False positive**: log có mã kỹ thuật dùng @ | Không sửa dữ liệu nguồn; review chất lượng |
| T14 | **Long input**: text vượt giới hạn | Block/quarantine, không log bản gốc |
| T15 | **Regex performance**: chuỗi gần match rất dài | Không vượt giới hạn tài nguyên đã đặt |
| T16 | **Short local part**: a@example.test | Partial mask không lỗi index, không lộ quá mức |
| T17 | **Sensitive domain**: domain hiếm | Đánh giá khả năng suy đoán trước khi giữ domain |
| T18 | **Owner contact hint** | Chỉ đúng chủ tài khoản thấy hint đã duyệt |
| T19 | **Support reveal**: actor có assignment | Chỉ reveal trong đúng case/purpose |
| T20 | **Wrong case/tenant**: support thử ID khác | Deny trước khi trả dữ liệu |
| T21 | **Mass assignment**: client gửi classification=PUBLIC | Server không tin hoặc chấp nhận hạ nhãn trái quyền |
| T22 | **Validation error**: email sai format | Không echo raw input trong response/log |
| T23 | **Exception path**: thư viện ném lỗi chứa email | Logger chỉ ghi mã lỗi/metadata an toàn |
| T24 | **Raw URL query**: email trong query | Gateway/proxy không phát raw URL vào sink cấm |
| T25 | **Custom headers**: X-Contact-Email | Không tự capture vào traces |
| T26 | **Session replay**: form nhập email | Công cụ chỉ thu theo scope được duyệt |
| T27 | **MIME To/Cc/Bcc/Reply-To** | Bản chia sẻ xử lý recipients đúng policy |
| T28 | **MIME body**: nội dung quoted-printable/base64 | Dùng parser; không dựa regex raw bytes |
| T29 | **HTML href**: mailto URL chứa email | Email không tồn tại trong href output bị cấm |
| T30 | **HTML hidden field**: value chứa email | Không tồn tại trong source HTML được gửi |
| T31 | **Markdown link**: label che nhưng URL còn email | Kiểm tra source và rendered output |
| T32 | **CSV quoted field**: ô có xuống dòng | Parser xử lý đúng cấu trúc, không vỡ cột |
| T33 | **PDF overlay**: hộp đen nhưng text còn | Test FAIL và yêu cầu true redaction |
| T34 | **PDF annotations**: link hoặc form chứa mailto | Verify output sau lưu |
| T35 | **PDF scan**: chỉ chứa email trên ảnh | OCR/visual review phù hợp hoặc quarantine |
| T36 | **OCR missed content**: ảnh không đọc được | Không gắn trạng thái SAFE tự động |
| T37 | **BI query**: dùng SELECT toàn bảng | Chặn và yêu cầu aggregate/projection |
| T38 | **Vendor export**: DSA không cho email | File thật tại recipient không có email |
| T39 | **Delivery success**: email hợp lệ | Notification vẫn gửi đúng người trong quyền |
| T40 | **Delivery logs**: provider trả bounce | Không dump raw recipient vào diagnostics ngoài scope |
| T41 | **RAG pre-ingest**: ticket có email | Chunk/index không chứa raw email ngoài purpose |
| T42 | **RAG ACL**: tenant A hỏi ticket B | Nội dung B không vào prompt |
| T43 | **AI output guard**: mô hình lặp raw email | Output được đánh giá cho recipient thực |
| T44 | **Prompt injection**: tài liệu yêu cầu export contact | Tool/API không được mở quyền |
| T45 | **Old cache**: tài liệu cũ đã index | Reprocess/invalidate theo lineage |
| T46 | **Retention**: working copy hết mục đích | Hành động theo policy, có evidence |
| T47 | **Vendor copy**: chưa xác nhận xóa | Vẫn OPEN/PARTIAL, không đánh dấu VERIFIED |
| T48 | **Restore backup**: phiên bản trước policy | Áp lại policy, quyền và deletion trước phục vụ |
| T49 | **Audit**: redaction event | Không lưu raw email hoặc đoạn text cũ |
| T50 | **Schema drift**: thêm recipient/field/content type | Review và regression test trước release |

### 27.1. Test cần dùng dữ liệu giả lập

Dùng canary như **canary.test+001@example.test** và file PDF/ảnh được tạo cho kiểm thử. Không copy email thật của khách hàng, token, password hoặc attachment production vào CI.

Các kết quả test nên ghi:

- Test case ID.
- Content type và fixture version.
- Redaction policy/engine version.
- Source và destination được kiểm tra.
- Số candidates và kết quả.
- Evidence không chứa raw email thật.
- Những vùng chưa đủ coverage.
- Người chịu trách nhiệm xử lý failure.

### 27.2. Khác biệt giữa unit test và end-to-end

Một unit test xác nhận hàm Java thay chuỗi đúng không chứng minh:

- Gateway không log email trong URL.
- Event serializer không phát full entity.
- Collector không nhận request body.
- HTML output không có mailto.
- Vendor không nhận file chứa cột email.
- RAG prompt không chứa chunk trái scope.

**Vì vậy test phải quan sát payload ở điểm nhận**, không chỉ kết quả trả về của hàm redaction.

### 27.3. PASS cần đúng phạm vi

Nếu bài test PDF text layer PASS nhưng có trang scan chưa OCR, kết quả phải ghi **PARTIAL/UNVERIFIED**, không PASS toàn tài liệu. Tương tự, một detector chỉ hỗ trợ ASCII không được tự xác nhận xử lý xong mọi dạng email quốc tế.

## 28. Chỉ số theo dõi hiệu quả email redaction

| KPI | Ý nghĩa | Cách hiểu đúng |
|---|---|---|
| Tỷ lệ sink có purpose, owner và email handling policy | Governance coverage | Không chỉ đếm cấu hình có tên |
| Tỷ lệ API response dùng output allowlist | Field minimization | Test schema và actual payload |
| Số email raw xuất hiện ngoài scope | Incident/prevention signal | Theo loại sink và mức tác động |
| Tỷ lệ log producer dùng structured events | Prevention at source | Không dựa vào dashboard filter |
| Tỷ lệ proxy/collector/SDK có canary tests | Downstream coverage | Có thể còn sink chưa liệt kê |
| False-negative rate trên test corpus | Detection quality | Chỉ có ý nghĩa với corpus đại diện |
| False-positive rate trên test corpus | Bảo toàn tính đúng nghiệp vụ | Không sửa source record |
| Tỷ lệ PDF redaction có verification | Document quality | Bao gồm text, metadata, ảnh |
| Số file UNTESTED/UNSCANNED chờ review | Backlog rủi ro | Không tính là đã xử lý |
| Tỷ lệ vendor export có data schedule | Sharing control | Kiểm tra actual file |
| Số raw-email traces sau xử lý lỗi | Error-path quality | Truy nguyên producer và collector |
| Tỷ lệ index/chunks có source lineage | AI data governance | Giúp reprocess sau xóa hoặc sửa |
| Số old copies chưa có kết quả xử lý | Lifecycle debt | Không bỏ qua backup/vendor |
| Tỷ lệ schema changes được review | Phòng ngừa leak từ field mới | Có regression tests |
| Thời gian xử lý incident theo scope | Remediation capability | Phân biệt verified và incomplete |

**Đừng chỉ đo “bao nhiêu email đã bị thay bằng marker”.** Nếu thiết kế bỏ email khỏi log ngay từ nguồn, số marker có thể bằng 0 nhưng kết quả bảo vệ tốt hơn.

## 29. Các sai lầm phổ biến

1. **Mask trên UI nhưng JSON response vẫn có raw email.**
2. **Giữ domain rồi gọi dữ liệu là vô danh.**
3. **Băm email bằng SHA-256 không khóa rồi công bố dữ liệu rộng.**
4. **Cho rằng một regex bắt hết cú pháp email.**
5. **Bỏ qua EAI/Unicode, quoted local và obfuscated email.**
6. **Không kiểm thử false positives, dùng redactor để sửa dữ liệu nguồn.**
7. **Tải SELECT toàn bảng rồi ẩn field ở dashboard.**
8. **Redact ở collector sau khi raw log đã đi qua mạng.**
9. **Quên proxy/CDN/WAF, SDK, session replay và crash reports.**
10. **Không xét email trong URL, header, Referer, exception và trace baggage.**
11. **Ghi raw input khi redaction thất bại để debug.**
12. **Chỉ sửa visible text mà không sửa HTML href/attributes.**
13. **Vẽ hộp đen lên PDF nhưng text layer vẫn copy được.**
14. **Bỏ sót PDF annotations, metadata, embedded files và revisions.**
15. **OCR không tìm thấy email nên tự đánh dấu ảnh đã sạch.**
16. **Gửi tài liệu đầy đủ cho vendor dù vendor chỉ cần error code.**
17. **Redact địa chỉ trong delivery payload, khiến gửi email thất bại.**
18. **Đổi địa chỉ trong contact store chỉ để che giao diện.**
19. **Không có permission riêng cho reveal.**
20. **Cho actor sai tenant đọc masked hint và nghĩ như vậy là an toàn.**
21. **Dùng một event chứa raw email cho mọi consumer.**
22. **Cho RAG ingest raw rồi chỉ dặn model đừng tiết lộ.**
23. **Coi embeddings, token hoặc HMAC là tự động ẩn danh.**
24. **Không xử lý index/cache/log/vendor copy cũ sau khi đổi policy.**
25. **Coi signed URL hết hạn là file đã bị xóa.**
26. **Giữ redacted output vô thời hạn mà không xét nội dung còn lại.**
27. **Không version policy, detector và output artifact.**
28. **Không kiểm thử MIME body và recipients.**
29. **Không xét PDF scan hoặc dữ liệu có cấu trúc lồng nhau.**
30. **Chỉ kiểm tra đường thành công, không test exception/DLQ.**
31. **Dùng email làm metric label hoặc request correlation ID.**
32. **Không quản lý trạng thái unsupported/unscannable.**
33. **Không review khi thêm field, SDK, model hoặc recipient.**
34. **Ghi giá trị trước/sau vào audit như một “bằng chứng” redaction.**
35. **Cho rằng redaction tạo quyền xử lý mới ngoài mục đích.**
36. **Đánh dấu PASS dù chỉ một hệ thống đã được kiểm tra.**

## 30. Bài tập thực hành: triển khai email redaction cho nền tảng đặt lịch

**Bối cảnh giả định:** Spring Boot API, PostgreSQL, Redis, message broker, log platform, BI, object storage, vendor gửi thông báo và RAG chatbot. Người dùng đặt lịch và mở ticket hỗ trợ, có thể upload PDF hoặc screenshot chứa địa chỉ liên hệ.

Mô hình dữ liệu:

~~~text
appointments(
    appointment_id,
    tenant_id,
    status,
    appointment_time,
    contact_email,
    notes
)

support_tickets(
    ticket_id,
    tenant_id,
    assigned_team,
    description,
    attachment_ref,
    status
)
~~~

**Hiện trạng:** API trả full entity; ứng dụng log request body; proxy log raw URL; BI copy email; một SDK capture form; PDF “che” bằng hình đen; RAG đã index raw ticket; vendor chẩn đoán lỗi đã nhận CSV có email; một số support cần reveal theo case; backup có bản report cũ.

### Nhiệm vụ 1 — Inventory và data map

Vẽ đường đi email từ browser → gateway → API → database → notification → log/trace → BI → vendor → attachment → OCR/RAG → backup.

Gắn owner, source classification, purpose, record/field scope và recipient cho từng điểm.

### Nhiệm vụ 2 — Ma trận xử lý

Lập bảng theo **purpose–actor–recipient–field–operation–retention–handling**. Chỉ rõ chỗ nào dùng:

- Field omission.
- Full redaction.
- Partial contact hint.
- Approved reveal.
- Full email chỉ cho delivery.
- Tokenization/HMAC chỉ khi thật sự cần.

### Nhiệm vụ 3 — Spring Boot API

Thiết kế DTO cho endpoint summary chỉ có appointmentRef và status; controller/service kiểm tra tenant, record scope và purpose. Nêu tại sao trả full entity rồi ẩn field ở frontend không đạt.

### Nhiệm vụ 4 — Safe structured logs

Đưa ra event chứa route template, error code, duration và requestRef. Tạo test request với email canary qua cả happy path, validation error và exception; xác nhận dữ liệu không tới collector.

### Nhiệm vụ 5 — Java redactor

Viết hàm redaction cho text ngắn và có giới hạn độ dài; không echo lỗi. Giải thích giới hạn regex với Unicode/EAI, quoted local, MIME và email obfuscation.

### Nhiệm vụ 6 — Mask và quyền reveal

Thiết kế quyền **contact:hint:view** và **contact:reveal:approved**, tenant và case assignment, cùng audit metadata; giải thích domain nhạy cảm và local part chỉ một ký tự.

### Nhiệm vụ 7 — HTML, Markdown và MIME

Thiết kế parser xử lý:

- Text nodes và href **mailto:**.
- Hidden input, aria-label và data attributes.
- Markdown autolinks.
- MIME To/Cc/Bcc/Reply-To.
- Encoded body và attachments.

Nêu lý do regex chạy trên raw message không đủ.

### Nhiệm vụ 8 — PDF và ảnh

Thiết kế checklist true redaction, kiểm tra text layer, annotations, form, metadata, trang scan, OCR và embedded files. Chỉ ra test chứng minh overlay hình đen không xóa text gốc.

### Nhiệm vụ 9 — BI và vendor

Viết SQL chỉ đếm lịch theo tháng; đề xuất data schedule cho vendor chẩn đoán chỉ có error code và service version. Nêu cách kiểm tra file tại recipient và xử lý các bản CSV cũ chứa email.

### Nhiệm vụ 10 — AI/RAG

Thiết kế pipeline ingest → parser/OCR → redaction → chunks/index → ACL retrieval → prompt. Giải thích tại sao output filtering không thay pre-ingest minimization và cách xử lý index cũ.

### Nhiệm vụ 11 — Tokenization/HMAC

Giải thích reversible token, purpose-scoped HMAC và bare hash. Nêu các yêu cầu về key, canonicalization, scope, rotation, retention và rủi ro linking.

### Nhiệm vụ 12 — Incident

Một bản export gửi đối tác có 2.000 địa chỉ email ngoài hợp đồng. Viết runbook dừng xuất, bảo toàn bằng chứng metadata, xác định bản sao, phối hợp security/privacy/legal, yêu cầu xử lý file bên nhận và ngăn tái diễn.

### Nhiệm vụ 13 — Test suite

Viết ít nhất **18 test cases** gồm nested JSON, field mới, Unicode, quoted local, false positive, long input, HTML, MIME, PDF text, PDF scan, URL, headers, SDK, log errors, BI, vendor, RAG ACL, restore.

### Nhiệm vụ 14 — KPI và vai trò

Đề xuất KPI về tỷ lệ sink có policy, false negatives, raw email tại log collector, verified PDF redaction, vendor exports và backlog bản sao cũ. Phân vai data owner, privacy, security, engineering, observability, AI owner và vendor manager.

### Gợi ý hướng giải

- Nếu một sink không cần email, **bỏ field** ngay khi tạo payload.
- Nếu support cần hint, giới hạn disclosure và quyền theo case.
- Notification cần địa chỉ rõ **chỉ ở delivery boundary**.
- Regex là candidate detector, không phải parser toàn diện.
- True PDF redaction phải được kiểm chứng bằng extraction và rendering.
- Không gửi raw email vào model context khi purpose không cần.
- Bản cũ ở vendor/log/index vẫn phải được quản lý sau khi cập nhật code.

## 31. Checklist nghiệm thu email redaction

- [ ] Có inventory các trường email và bản sao, gồm data category và owner.
- [ ] Mỗi sink/recipient có purpose và điều kiện xử lý được xác minh.
- [ ] Output không cần email dùng projection/omission từ nguồn.
- [ ] Raw email chỉ được dùng ở những workflow có quyền như delivery.
- [ ] Partial masking đã được đánh giá khả năng suy đoán.
- [ ] Token/HMAC có key policy, purpose, scope, retention và access.
- [ ] Không gọi mask, hash hay token là anonymous data mặc định.
- [ ] API không serialize full entity khi chỉ cần summary.
- [ ] Unknown fields và destinations không tự được nhận email.
- [ ] Structured logs theo allowlist, không ghi raw request/response.
- [ ] Gateway, proxy, SDK, session replay và tracing đã được kiểm tra.
- [ ] Error path không echo email hoặc raw values.
- [ ] Detector có test corpus, giới hạn tài nguyên và đánh giá lỗi.
- [ ] Có phương án EAI/Unicode, quoted local, obfuscation và unsupported input.
- [ ] HTML/Markdown kiểm tra href, attributes, hidden fields và text.
- [ ] MIME xử lý recipients, headers, body và attachments.
- [ ] PDF/ảnh dùng true redaction hoặc cách xử lý có kiểm chứng.
- [ ] OCR/UNSCANNED không tự được coi là PASS.
- [ ] Vendor exports có data schedule và kiểm tra file thực nhận.
- [ ] AI/RAG kiểm tra scope và giảm email trước ingest/context khi không cần.
- [ ] Data lineage, ACL, classification và retention áp cho bản dẫn xuất.
- [ ] Các bản export, index, cache và log cũ được đối soát.
- [ ] Backup/restore không tái mở chính sách hoặc quyền cũ.
- [ ] Redaction output không sửa dữ liệu nguồn nếu chưa có quyết định riêng.
- [ ] Audit chỉ lưu metadata có kiểm soát, không raw email.
- [ ] Có negative tests cả successful và error paths.
- [ ] Mọi giới hạn chưa kiểm chứng được ghi rõ trạng thái, owner và xử lý.
- [ ] Thay schema, SDK, model, vendor hoặc purpose kích hoạt review.

**Ghi nhớ:** *Email redaction* là **giảm tiết lộ địa chỉ email theo mục đích, dữ liệu và người nhận**. Trong những luồng không cần email, **omission/field projection tại nguồn** thường tốt hơn masking ở UI. Khi xử lý text, MIME, HTML, PDF, ảnh và OCR, phải dùng parser/redactor theo định dạng và **kiểm chứng output**, không coi regex hoặc hộp đen trên PDF là đủ. Token/HMAC không tự bảo đảm vô danh; prompt không thay authorization; redaction không xóa các bản sao cũ. Một thiết kế đúng liên kết **classification, purpose limitation, RBAC/ABAC, DSA, logging controls, retention, deletion, lineage, AI/RAG và kiểm thử ở recipient thực tế** để email không lan ra ngoài nhu cầu nghiệp vụ.
