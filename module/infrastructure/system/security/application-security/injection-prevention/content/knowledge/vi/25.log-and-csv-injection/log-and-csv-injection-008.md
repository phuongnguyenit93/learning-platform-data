# Email header injection: kiểm soát CRLF, người nhận và cấu trúc thư điện tử

> **Chương:** Log và CSV injection  
> **Bài học:** Email header injection  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Phạm vi liên hệ SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **email header injection** xảy ra khi dữ liệu ít tin cậy được xử lý như **cú pháp header** thay vì giá trị của một trường email.
2. Phân biệt **Internet Message Format (RFC 5322)**, **MIME**, **SMTP envelope**, message body và cách chúng được trình bày trong ứng dụng.
3. Hiểu vai trò CR (`\r`), LF (`\n`), **CRLF**, header folding và lý do không được tự nối một "header line" từ dữ liệu request.
4. Xác định những trường thường có nguy cơ: `Subject`, `From`, `To`, `Cc`, `Bcc`, `Reply-To`, `Content-Type`, `Content-Disposition` và custom headers.
5. Thiết kế phòng vệ **typed mail APIs + validation theo field + kiểm soát người nhận + quyền gửi thư**, thay vì một hàm `escapeEmailHeader` dùng chung.
6. Hiểu khi nào dùng MIME/header encodings như RFC 2047, RFC 2231 và những giới hạn liên quan SMTPUTF8/RFC 6532.
7. Triển khai, kiểm tra và mở rộng các ví dụ bằng Python `email`, Node.js/Nodemailer và Java/Jakarta Mail.
8. Viết unit/integration/negative tests trên **thư được tạo trong bộ nhớ hoặc SMTP giả**, không gửi thư thử nghiệm tới địa chỉ thật.
9. Kết nối lỗi này với log injection, CSV formula injection, HTML email injection, open redirect, email spoofing và kiểm soát lạm dụng.

## 1. Email header injection là gì?

Một email có những trường metadata như người gửi, người nhận hiển thị, tiêu đề, ngày giờ và nội dung. **Email header injection** là lỗi khi ứng dụng cho một chuỗi không tin cậy tác động tới **ranh giới hoặc ngữ pháp các header fields**, làm phát sinh hoặc thay đổi trường không nằm trong ý định của người lập trình.

Ví dụ trong form liên hệ:

```text
Tên người gửi: An
Email trả lời: an@example.test
Chủ đề: Hỏi về đơn hàng
Nội dung: ...
```

Ứng dụng có thể muốn tạo:

```text
From: Support <support@example.test>
To: helpdesk@example.test
Reply-To: an@example.test
Subject: Hỏi về đơn hàng
```

Nhưng nếu hệ thống tự tạo raw header string bằng cách ghép dữ liệu vào `Subject` hoặc `Reply-To`, một giá trị có **ký tự phân tách dòng thực** có thể bị chương trình/lớp trung gian không an toàn hiểu như phần mở đầu của trường khác.

Những hậu quả có thể có, tùy stack:

- Tạo thêm `Cc`/`Bcc` hoặc các trường khác ngoài ý định.
- Thay đổi `Reply-To` hoặc một số thông tin hiển thị của thư.
- Làm thư bị từ chối, lỗi parsing hoặc sai ranh giới body.
- Hỗ trợ lạm dụng chức năng gửi mail như một công cụ gửi thư không mong muốn.
- Phát tán nội dung nhạy cảm nếu ứng dụng thực sự **thay đổi tập người nhận trong SMTP envelope** hoặc mail provider xử lý dữ liệu tương ứng.

**Điều quan trọng:** việc xuất hiện một dòng `Bcc:` trong chuỗi text **chưa chứng minh thư đã được gửi tới người nhận đó**. Phải kiểm tra cả cấu trúc message đã parse và tập người nhận mà transport/SMTP envelope thực sự nhận.

## 2. Cấu trúc email: headers, dòng trống và body

Ở dạng Internet Message Format điển hình, một email được biểu diễn:

```text
From: Support <support@example.test>\r\n
To: helpdesk@example.test\r\n
Subject: Thông báo\r\n
Date: Mon, 30 Nov 2026 08:00:00 +0000\r\n
MIME-Version: 1.0\r\n
Content-Type: text/plain; charset=utf-8\r\n
\r\n
Xin chào,\r\n
Đây là nội dung thư.\r\n
```

Trong sơ đồ, ký hiệu `\r\n` mô tả **hai ký tự điều khiển CR và LF** tạo kết thúc dòng theo giao thức; nó không có nghĩa ký tự backslash và chữ `r` xuất hiện thật trên wire.

Ranh giới:

1. **Header section:** các trường metadata trên đầu message.
2. **Empty line:** dấu phân tách header section khỏi body.
3. **Body:** nội dung văn bản hoặc các MIME parts, có thể chứa ký tự xuống dòng hợp lệ.
4. **MIME structure:** body có thể gồm phần plain text, HTML, attachments và boundaries.

Nếu một chương trình tự tạo:

```python
raw_message = "Subject: " + subject + "\r\n" + ...
```

mà không kiểm tra `subject`, nó đang trao cho dữ liệu quyền ảnh hưởng **cú pháp message**. Với message builder chuyên dụng, ứng dụng nên cung cấp **giá trị field**, để thư viện đảm nhận parsing, folding, encoding và serialization.

**Không cấm mọi newline trong email body.** Body là nơi người dùng có thể viết nhiều dòng; vấn đề là để **newlines trong input** trở thành **ràng buộc cấu trúc ngoài ý định tại header sink**.

## 3. CRLF: khi dữ liệu có thể trở thành cú pháp

Hai ký tự điều khiển quan trọng:

| Ký tự | Mã | Vai trò cơ bản |
|---|---|---|
| CR | `\r`, U+000D, byte 0x0D trong ASCII | Một phần của CRLF |
| LF | `\n`, U+000A, byte 0x0A trong ASCII | Một phần của CRLF |
| CRLF | `\r\n` | Kết thúc dòng theo Internet Message Format truyền thống |
| Space/TAB | ` ` / `\t` | Có thể tham gia folding whitespace trong header grammar |

Ví dụ minh họa **dữ liệu cần bị từ chối khi dùng làm subject**:

```text
Tình trạng đơn hàng\r\n
X-Test-Marker: unexpected\r\n
```

Trong một bộ tạo raw message không an toàn, những ký tự phân tách có thể tạo hình dạng giống một header khác. `X-Test-Marker` là marker vô hại cho test, **không phải yêu cầu gửi email, thêm Bcc hay thay credential**.

Một số thư viện email hiện đại **chặn header values chứa CR/LF** hoặc tự serialize các fields đúng cách. Tuy nhiên:

- Không được suy rằng mọi phiên bản/provider đều chặn giống nhau.
- Một số SDK cho phép đưa **raw MIME message bytes** hoặc custom headers, cần chính sách ứng dụng.
- Có thể có lỗi **semantic injection** khi dữ liệu hợp lệ về CRLF nhưng sai grammar trường địa chỉ.
- **Envelope recipients** có thể bị kiểm soát bởi một argument hoàn toàn khác, ngay cả khi message header an toàn.

Do đó chỉ thử `"\r\n"` rồi thấy exception không đủ để kết luận toàn bộ hệ thống email an toàn.

## 4. Header folding không phải lỗ hổng mặc định

Email headers có thể dài và theo format truyền thống, một header được **fold** qua nhiều dòng vật lý. Dòng tiếp theo bắt đầu bằng **WSP** (space hoặc horizontal tab), nên vẫn được hiểu là phần tiếp diễn của header trước, theo các quy tắc tương ứng.

Ví dụ biểu diễn dễ đọc:

```text
Subject: Một tiêu đề dài được trình bày
 trên dòng tiếp theo
```

**Header folding do thư viện đáng tin tạo ra là hợp lệ trong những ngữ cảnh được hỗ trợ.** Không nên viết test yêu cầu toàn bộ raw MIME message phải **không có CRLF**, vì bản thân email hợp lệ cần CRLF để phân tách các trường và phần body.

Phân biệt:

- **Input không tin cậy:** không được tự cung cấp CR/LF để định nghĩa field boundaries.
- **Serializer của thư viện:** có thể chủ động thêm CRLF + WSP vào header đã được mã hóa và kiểm soát.
- **Parser nhận mail:** phải hiểu unfolding theo chuẩn và policy tương ứng.

**Một input chứa `"\n X"` vẫn không nên được chấp nhận làm subject người dùng** chỉ vì nó giống folded continuation. Việc fold là trách nhiệm của thư viện, không phải của caller.

## 5. Mô hình source → mail header sink → transport

```text
Nguồn không tin cậy
HTTP form / JSON / webhook / database
       |
       v
Validation + authorization
       |
       +-----------------------+
       |                       |
       v                       v
Subject / display name      Recipient candidate
text input                  email address
       |                       |
       v                       v
Header-specific APIs         Address validation +
setSubject / EmailMessage    recipient permission
       |                       |
       +-----------+-----------+
                   |
                   v
             Message builder
        header encoding / MIME parts
                   |
                   v
           Mail transport/provider
           SMTP MAIL FROM / RCPT TO
                   |
                   v
             Mail infrastructure
                   |
                   v
             Mail client / inbox
```

Có **hai ranh giới riêng**:

1. **Message construction:** dữ liệu có bị hiểu thành field syntax hoặc MIME structure không?
2. **Delivery authorization:** hệ thống thực sự gửi tới ai, bằng danh tính nào, qua sender/provider nào và được phép gửi nội dung gì?

Một cấu hình đúng có thể là:

- `From`: hộp thư dịch vụ cố định, đã được xác minh quyền sử dụng.
- `To`: địa chỉ helpdesk trong cấu hình trusted.
- `Reply-To`: email người gửi form, đã được validate như **một mailbox duy nhất**.
- `Subject`: text một dòng đã giới hạn.
- `Body`: nội dung form, đưa vào MIME text part.

Không nên chuyển `fromEmail` của người dùng thành `From` đại diện cho domain của người đó trong khi service không được ủy quyền gửi thay họ.

## 6. Ví dụ anti-pattern: tự ghép raw RFC 5322 message

Đây là ví dụ **không an toàn để nhận diện lỗi**:

```python
def build_raw_mail_unsafe(subject, reply_to, body):
    return (
        "From: support@example.test\r\n"
        "To: helpdesk@example.test\r\n"
        "Reply-To: " + reply_to + "\r\n"
        "Subject: " + subject + "\r\n"
        "\r\n"
        + body
    )
```

Vấn đề:

1. `subject` và `reply_to` có thể mang syntax của header fields.
2. Không có **address parser/validator** xác minh `Reply-To` là một mailbox.
3. Không có MIME encoding cho Unicode/hình thức hiển thị.
4. Không có giới hạn kích thước/kiểu dữ liệu.
5. Không tách **message serialization** khỏi **SMTP envelope**.
6. Không phân quyền ai được tạo mail và gửi tới người nhận nào.

**Không chạy ví dụ này với mail transport thật.** Nó chỉ để giải thích vì sao raw string concatenation không phải thiết kế gửi thư.

Hướng đúng là dùng **message object** và **recipient list** có cấu trúc, với validations trước khi giao cho transport.

## 7. Email header injection khác HTTP header injection thế nào?

Điểm giống: dữ liệu không tin cậy có thể đi vào vùng field metadata có **grammar và line boundaries**.

Khác biệt:

| Thuộc tính | Email message headers | HTTP headers |
|---|---|---|
| Chuẩn định dạng tiêu biểu | RFC 5322 + MIME và mở rộng liên quan | HTTP semantics + message framing theo version |
| Ví dụ field | `Subject`, `To`, `Reply-To`, `Content-Type` | `Location`, `Set-Cookie`, `Cache-Control` |
| Folding/mã hóa text | Email-specific folding, encoded-words, UTF-8 theo chuẩn phù hợp | HTTP field rules và field-specific parameters |
| Envelope | SMTP `MAIL FROM` / `RCPT TO` tách với message headers | HTTP request/response routing khác mô hình SMTP |
| Hậu quả thường gặp | Người nhận/metadata bị thay, lạm dụng gửi thư | Response splitting, cache/redirect/cookie semantics |
| Cách phòng vệ | Mail APIs + address objects + authorization | HTTP header APIs + field-specific construction |

Không lấy một hàm `escapeHttpHeader` hoặc HTML escape rồi áp vào tiêu đề email. MIME encoded-word cũng **không phải** công cụ encoding mọi HTTP header.

Đối với cả hai, **không tự tạo raw field lines bằng nối string** là nguyên tắc tốt, nhưng thư viện chuyên biệt vẫn phải được dùng đúng input contract.

## 8. Các nguồn đầu vào dễ bị bỏ sót

Những trường đi vào email có thể đến từ:

- Form `contact us`, support ticket, yêu cầu báo giá.
- Account display name, organization name, email subject và profile metadata.
- Tên sản phẩm, đơn hàng, file hoặc workspace.
- Webhook payload, partner metadata, CRM đồng bộ.
- CSV import dùng để gửi mail theo lô.
- Nội dung đã lưu trong database, cache hoặc queue.
- System log/error text được chuyển vào email cảnh báo.
- Tool output hoặc nội dung do AI sinh ra.
- Các template/email preview mà người ít quyền có thể chỉnh sửa.

Một chuỗi đã nằm trong database **không tự trở thành trusted header value**. Ví dụ đội hỗ trợ lưu tên doanh nghiệp chứa newline, rồi job gửi email sử dụng tên đó làm `Subject` nhiều ngày sau; đây là **second-order header injection** nếu job dùng raw concatenation.

Hãy theo dõi **provenance + transformations + sink**, không chỉ các request parameters có tên `subject`.

## 9. Subject: trường văn bản một dòng nhưng phải serialize đúng

Một `Subject` hợp lệ có thể chứa khoảng trắng, dấu câu và Unicode, nhưng nguồn text do người dùng cung cấp phải tuân **chính sách ứng dụng**.

Một hợp đồng hợp lý:

- Đúng kiểu string.
- Không rỗng hoặc có default do server quyết định.
- Giới hạn độ dài theo **code points** hoặc giới hạn byte output đã serialize.
- Từ chối `\r`, `\n`, NUL và những control chars không cần thiết.
- Unicode normalization nếu có quy định; không sửa nội dung mù quáng.
- Không chấp nhận raw RFC 5322 syntax để caller tự tạo fields.
- Cho thư viện tạo header encoding/folding khi cần.

Ví dụ:

```text
"Báo giá tháng 11"          -> text hợp lệ
"Thông báo & xác nhận"      -> text hợp lệ
"Dòng một\nDòng hai"        -> reject theo contract một dòng
"Kiểm tra\r\nX-Marker: x"   -> reject
```

Không cần cấm mọi dấu hai chấm `:` hoặc ký tự `@` trong subject; chúng có thể là văn bản bình thường. Nguy cơ là **dấu phân tách được diễn giải ở cấp field syntax**, không phải mọi dấu câu.

## 10. Địa chỉ email: đừng coi một string tùy ý là một mailbox

Một trường `To` hoặc `Reply-To` có thể chứa syntax mailbox, display name và trong một số ngữ cảnh là **danh sách addresses**.

Nếu form chỉ yêu cầu **một email trả lời**, hợp đồng nên là **một mailbox**, không phải raw `Reply-To` header value do user tự xây.

Cần phân biệt:

- `address`: định danh mailbox, ví dụ `person@example.test`.
- `display name`: tên hiển thị, ví dụ `Nguyễn An`.
- `mailbox`: có thể bao gồm display name + address khi serialize.
- `address list`: nhiều mailboxes theo grammar.
- `SMTP envelope recipient`: địa chỉ dùng cho giao thư, có thể khác hiển thị trong header.

**Không xác thực một mailbox bằng cách chỉ kiểm tra có ký tự `@`**. Một regex đơn giản có thể phù hợp với tập con email addresses mà sản phẩm hỗ trợ, nhưng không đại diện toàn bộ cú pháp quốc tế hóa và phải khai báo giới hạn rõ.

Ưu tiên thư viện validate địa chỉ có uy tín, với policy cho **đúng một mailbox**, kết hợp quyền gửi email do server kiểm soát.

## 11. To, Cc, Bcc: ba trường hiển thị nhưng không phải toàn bộ cơ chế phân phối

Ý nghĩa thường gặp:

- `To`: người nhận chính hiển thị.
- `Cc`: người nhận bản sao hiển thị.
- `Bcc`: người nhận bản sao ẩn trong UI hoặc cấu hình gửi; thông tin Bcc **không được phát tán** tới các người nhận không có quyền.
- **SMTP RCPT TO / provider recipients:** danh sách đích mà transport thực sự phân phối.

Điểm rủi ro:

1. Một raw text chứa `Bcc:` không đủ chứng minh người đó được thêm vào envelope.
2. Nếu mailer xây recipients từ parsed headers hoặc ghép raw values, header injection **có thể** ảnh hưởng phân phối tùy library.
3. Nếu ứng dụng cho user tùy ý thêm `Cc`/`Bcc` qua API mà không giới hạn quyền, đó có thể là **abuse/authorization bug**, ngay cả khi không có CRLF.
4. Một provider SDK có thể tách `to`, `cc`, `bcc` thành properties; đưa cả object do client gửi trực tiếp vào `sendMail` vẫn có thể cho caller kiểm soát quá nhiều thuộc tính.
5. Không log hoặc hiển thị danh sách Bcc cho người không được phép.

**Sử dụng recipient list mà server xây dựng rõ**, và kiểm tra danh sách thực sự được truyền tới transport.

## 12. SMTP envelope khác message headers

SMTP giao thư theo một tập lệnh/protocol state, trong đó:

- `MAIL FROM` xác định envelope sender/bounce address.
- `RCPT TO` xác định envelope recipients.
- `DATA` truyền message content (bao gồm headers + body) khi phiên SMTP đã vào trạng thái tương ứng.

Message headers như `From`/`To` là **nội dung bên trong DATA**, không đơn giản là thay thế cho SMTP commands. Mail library/provider thường có thể tự suy envelope từ message fields, hoặc cho cấu hình envelope rõ.

Ví dụ mô hình:

```text
Message headers:
  From: support@example.test
  To: helpdesk@example.test
  Reply-To: visitor@example.test

SMTP envelope:
  MAIL FROM: bounce@example.test
  RCPT TO: helpdesk@example.test
```

Nếu một test chỉ assert nội dung raw `To: helpdesk`, nó **chưa chứng minh** transport không còn recipients khác. Với các API hỗ trợ, hãy kiểm tra **envelope recipients** hoặc danh sách recipients trong fake transport/provider request.

**Đừng tự xây SMTP command strings từ input người dùng.** Cần dùng mail transport API chuyên dụng, giống cách code nên dùng SQL parameter binding thay vì ghép query.

## 13. From và Reply-To: quyền gửi không đến từ input

Một form liên hệ thường có nhu cầu: khi nhân viên nhấn Reply, thư đi tới email khách hàng.

Thiết kế hợp lý:

```text
From: "Helpdesk" <support@example.test>
To: helpdesk@example.test
Reply-To: validated-visitor@example.test
```

Không nên:

```text
From: <raw address typed by visitor>
To: helpdesk@example.test
```

nếu hệ thống gửi mail qua domain của tổ chức và chưa được ủy quyền gửi thay `raw address`. Điều này có thể gây lỗi deliverability, thất bại các chính sách xác thực email hoặc hỗ trợ giả mạo danh tính.

Kiểm soát:

1. `From` và SMTP sender thuộc danh sách domain/identity đã được **server/provider xác minh**.
2. `Reply-To` là một địa chỉ được validate theo nghiệp vụ; không phải raw header line.
3. `displayName` cần được encode bằng mail library, không tự thêm quote hoặc angle brackets.
4. Người gửi form không tự được quyết định recipients/copies.
5. Không coi sự tồn tại của SPF/DKIM/DMARC là bằng chứng input không thể injection.

**SPF/DKIM/DMARC** hỗ trợ xác thực nguồn và chính sách domain email; chúng không thay validation hoặc mail header construction ở ứng dụng.

## 14. MIME: body nhiều phần và headers của từng part

Một email có thể dùng MIME multipart:

```text
MIME-Version: 1.0
Content-Type: multipart/alternative; boundary="..."

--...
Content-Type: text/plain; charset=utf-8

Nội dung text.

--...
Content-Type: text/html; charset=utf-8

<p>Nội dung HTML.</p>
--...--
```

Ở đây còn có **MIME part headers** như `Content-Type` và `Content-Disposition`. Nếu ứng dụng tự ghép filename/content type vào các headers đó, vẫn có bề mặt injection/serialization bug.

Không chỉ xem phần header cấp message. Cần review:

- Multipart boundary generation.
- Attachment filename serialization.
- MIME type được server quyết định/kiểm tra.
- Content-Transfer-Encoding theo thư viện.
- Inline attachments/content IDs.
- Raw MIME APIs của provider.
- Cách mail client hiển thị HTML và resources bên ngoài.

**Không dùng raw string concatenation để tạo MIME parts** nếu có API `add_attachment`/`setContent`/`addPart` được thư viện hỗ trợ.

## 15. RFC 2047, RFC 2231 và UTF-8 trong email headers

Email có lịch sử hỗ trợ ASCII; tên người và tiêu đề Unicode cần encoding đúng chuẩn tùy loại field và môi trường.

Ba nhóm khái niệm:

- **RFC 2047 encoded-word:** dùng cho một số vùng text của header hỗ trợ cú pháp encoded-word, thường hiển thị dưới dạng `=?UTF-8?...?=` trong raw message.
- **RFC 2231 MIME parameter encoding:** các extended parameters như tên file dài/Unicode trong một số MIME headers.
- **RFC 6532 và SMTPUTF8 (RFC 6531):** email quốc tế hóa cho phép biểu diễn UTF-8 trong message headers ở môi trường được hỗ trợ; nếu địa chỉ hoặc dữ liệu gửi yêu cầu SMTPUTF8, mail transport phải hỗ trợ và thương lượng extension tương ứng theo protocol.

Không phải mọi field đều có thể dùng cùng cơ chế. Một email address có non-ASCII local part, một `Subject` tiếng Việt và một attachment filename Unicode là ba tình huống khác nhau.

**Đừng tự chèn chuỗi RFC 2047 encoded-word vào mọi field.** Hãy truyền text Unicode và các đối tượng address/attachment cho mail library tương thích để nó chọn serialization đúng với policy và transport.

RFC 2231 của MIME cũng **không đồng nhất** với cú pháp `filename*` trong HTTP `Content-Disposition` (RFC 8187). Cùng có extended parameters nhưng ngữ cảnh, tiêu chuẩn và interoperability không nên bị đánh đồng.

## 16. Header encoding khác email body encoding

Ví dụ:

```text
Subject: Báo cáo tháng 11
Body:
Xin chào,
Tôi muốn thêm một dòng nữa.
```

User có thể đưa nhiều dòng hợp lệ vào **body**:

```python
body = "Dòng 1\nDòng 2\nDòng 3"
message.set_content(body)
```

Mail library sẽ xử lý MIME text content và line endings cần thiết theo policy. Không cần và không nên reject newline của body nếu đó là tính năng.

Nhưng nếu đem nguyên `body` đi vào `message["Subject"]` hoặc dùng nó để xây raw `Content-Type`, thì cùng dữ liệu ấy đang ở **header sink**, nơi grammar và quyền khác.

**Source không quyết định dữ liệu có an toàn; sink mới là yếu tố quyết định cách dữ liệu được diễn giải.**

## 17. Input validation: kiểm tra theo field và theo quyền

Một ma trận hợp đồng thực dụng:

| Field dữ liệu | Ai quyết định? | Validation/serialization |
|---|---|---|
| `From` | Server/provider trusted | Verified identity, address object |
| `To` | Server cho form liên hệ; service policy cho workflow khác | Allowlist/ownership, mailbox objects |
| `Cc`/`Bcc` | Chức năng được phân quyền | Recipient list với chính sách chống abuse |
| `Reply-To` | Visitor có thể đề xuất 1 mailbox | Kiểm tra một address, không CRLF, address object |
| `Subject` | Text visitor/ứng dụng | Single-line, length/control chars, header API |
| `Body` | Visitor/content system | Text/MIME API; có thể nhiều dòng |
| `Attachment filename` | Server + metadata hợp lệ | Filename policy, MIME parameter serializer |
| `Content-Type` | Server | Approved MIME type, library API |
| Custom header | Server | Constant header name, typed/ASCII value |
| SMTP envelope | Mail service | Explicit sender/recipient policy, không từ raw input |

**Không tạo một hàm `sanitizeEmail()` chung** rồi áp cho mọi field. Email addresses, display names, filenames và body có grammar khác nhau.

Validation phải xảy ra trên **giá trị thực trước khi dùng ở sink**, sau các bước parse/Unicode normalization đã được định nghĩa; không chỉ nhìn raw HTTP query bytes.

## 18. Control characters: không chỉ CRLF

Với **header text do người dùng cung cấp**, hợp đồng một dòng thường nên từ chối:

- CR `\r` và LF `\n`, kể cả đơn lẻ.
- NUL `\0`.
- Các C0 control ngoài nội dung text được phép.
- DEL `U+007F`.
- Có thể cả C1 controls nếu policy sản phẩm không cần.
- Dữ liệu quá dài hoặc sai kiểu.
- Ký tự Unicode có thể làm rối hiển thị hoặc spoofing theo threat model; không coi chúng tự động là CRLF bytes.

**Không tự "sửa" newline bằng cách remove rồi dùng chuỗi mới** nếu người dùng cần được báo lỗi chính xác; thao tác replace có thể khiến giá trị khác ý định, đặc biệt khi nhập address.

Một policy có thể cho phép tab trong text thông thường, nhưng không nên cho tab từ user điều khiển **header folding**. Đối với subject từ form đơn giản, từ chối cả tab là lựa chọn dễ giải thích.

## 19. JavaScript: validator cho subject một dòng

Đây là một **pure function**, không gửi email:

```javascript
function validateSubject(raw) {
  if (typeof raw !== "string") {
    throw new TypeError("Subject must be a string");
  }

  const value = raw.normalize("NFC");

  if (Array.from(value).length < 1 ||
      Array.from(value).length > 160) {
    throw new Error("Invalid subject length");
  }

  // Dùng negative character class, không dựa vào $ anchor
  // có thể khớp trước newline ở cuối input.
  if (/[\u0000-\u001F\u007F-\u009F]/u.test(value)) {
    throw new Error("Control character in subject");
  }

  return value;
}
```

Vì sao code này không tự được gọi là "email header encoder"?

- Nó chỉ đảm bảo **subject input contract**, không tự tạo RFC 5322 message bytes.
- Unicode/long line folding do **mail library** xử lý.
- Độ dài 160 code points là **giới hạn ví dụ**; deployment cần xem byte size sau encode và mail provider limits.
- Chưa xử lý nội dung có chính sách đặc biệt như phishing/phát tán liên kết; đó là lớp khác.
- Không dùng validator này để kiểm tra email address hoặc attachment filename.

**Không dùng regex `/^[...]+$/` như phòng vệ duy nhất cho newline cuối chuỗi trong JavaScript**, vì dấu `$` có thể khớp ngay trước dòng kết thúc ở một số ngữ cảnh. Test cả `"A\n"` và `"A\r"`.

## 20. Python: validator một dòng không thay email library

Một helper Python:

```python
import unicodedata

def validate_subject(raw: str) -> str:
    if not isinstance(raw, str):
        raise ValueError("Subject must be text")

    value = unicodedata.normalize("NFC", raw)

    if not (1 <= len(value) <= 160):
        raise ValueError("Subject length is out of range")

    if any(
        ord(ch) < 0x20 or 0x7F <= ord(ch) <= 0x9F
        for ch in value
    ):
        raise ValueError("Control character in subject")

    return value
```

Với chuỗi tiếng Việt, helper vẫn cho phép dấu tiếng Việt thường, ký tự `&`, dấu hai chấm và punctuation thông thường.

Tuy nhiên:

- Unicode normalization không thay validation địa chỉ/đích.
- `len()` của Python đếm Unicode code points, không phải số bytes khi encoded.
- Email library có thể áp line lengths/encoding/folding khác với giới hạn ứng dụng.
- Nếu business cho phép multiline subject gốc (hiếm), phải định nghĩa tính năng rõ, không tự trao quyền folding cho caller.
- Đừng gọi `subject.replace("\\n","")` rồi coi output luôn đúng.

Helper chỉ giúp tạo **giá trị một dòng**. Thành phần tạo email vẫn phải dùng **API chuyên message headers**.

## 21. Python EmailMessage: tạo thư bằng object có cấu trúc

Ví dụ với Python standard library, tạo **message trong bộ nhớ**, không gửi:

```python
from email.message import EmailMessage
from email.headerregistry import Address
from email import policy

SENDER = "support@example.test"
HELPDESK = "helpdesk@example.test"

def build_contact_message(subject, reply_address, body):
    safe_subject = validate_subject(subject)

    if not isinstance(body, str) or len(body) > 10_000:
        raise ValueError("Invalid body")

    # Ví dụ dưới đây giả định reply_address là một mailbox
    # đã được validate bởi một email-address library theo
    # chính sách sản phẩm. Không dùng raw address-list input.
    validated_reply = validate_one_mailbox(reply_address)

    message = EmailMessage(policy=policy.SMTP)
    message["From"] = SENDER
    message["To"] = HELPDESK
    message["Reply-To"] = validated_reply
    message["Subject"] = safe_subject

    message.set_content(body)
    return message
```

Để chạy snippet cần định nghĩa `validate_one_mailbox` (ví dụ ở phần sau) và cung cấp dependency tương ứng.

Các lớp quan trọng:

1. `EmailMessage` quản lý **header fields và MIME body**, không ghép raw lines.
2. `policy.SMTP` hướng tới serialization theo CRLF phù hợp khi dùng email package.
3. `From` và `To` là constants do service chọn.
4. `Reply-To` chỉ chứa một mailbox đã validate, không nhận raw header-list tùy ý.
5. `Subject` dùng text một dòng.
6. `set_content` dùng cho body text, bao gồm newline hợp lệ.
7. Hàm **không gửi**; transport là một bước có quyền và cần test riêng.

Một mail library an toàn giúp giảm lỗi cú pháp, nhưng nếu app cố tình gán `message["To"]` từ raw input không kiểm soát, **không có guarantee quyền gửi**.

## 22. Python: validate đúng một mailbox

Một cách là dùng thư viện `email-validator` có API chuyên kiểm tra địa chỉ. Ví dụ:

```python
from email_validator import (
    EmailNotValidError,
    validate_email,
)

def validate_one_mailbox(raw):
    if not isinstance(raw, str):
        raise ValueError("Expected one email address")

    if any(ch in raw for ch in ("\r", "\n", "\x00")):
        raise ValueError("Unexpected control character")

    if len(raw) > 320:
        raise ValueError("Email address is too long")

    try:
        result = validate_email(
            raw,
            check_deliverability=False
        )
    except EmailNotValidError as exc:
        raise ValueError("Invalid email address") from exc

    return result.normalized
```

**Điều cần hiểu:**

- `check_deliverability=False` chỉ kiểm tra **cú pháp và một số ràng buộc địa chỉ**, không chứng minh mailbox tồn tại hay người nhập sở hữu nó.
- Thư viện có hỗ trợ/giới hạn quốc tế hóa riêng; cần pin version và xem support SMTPUTF8 của transport.
- Không cho phép user truyền **address-list** như giá trị `"a@example.test,b@example.test"` khi contract là một mailbox.
- Nếu sản phẩm cần display name, nhận nó ở **field riêng** và tạo một `Address` object bằng mail library; không để user nhập raw `"Name <addr>"` nếu API yêu cầu mailbox thuần.
- Email validation không thay chính sách **ai được gửi thư cho ai** và chống lạm dụng.

Địa chỉ như `visitor@example.test` là ví dụ dùng trong kiểm thử, không phải địa chỉ gửi thử thực tế.

## 23. Python: hiển thị tên người gửi bằng Address object

Tên hiển thị có thể có dấu phẩy, dấu ngoặc kép, Unicode hoặc khoảng trắng; không nên tự xây:

```python
# Anti-pattern: tự lắp display name vào một header string.
display = '"' + raw_name + '" <support@example.test>'
```

Ví dụ tạo cấu trúc mailbox từ thông tin server-owned:

```python
from email.headerregistry import Address

sender = Address(
    display_name="Bộ phận hỗ trợ",
    username="support",
    domain="example.test"
)

message["From"] = sender
```

Với tên từ người dùng, vẫn validate kiểu/độ dài/control chars; còn việc quote/encode đúng cú pháp thuộc trách nhiệm của email library.

**Không cho người dùng quyết định `username`/`domain` của From** trừ khi nghiệp vụ có quyền gửi thay hợp lệ và được provider xác minh. Tên hiển thị và quyền sử dụng mailbox là hai vấn đề khác nhau.

Nếu service cần ghi tên visitor, đưa nó vào body hoặc dùng một trường hiển thị có policy riêng; không biến tên đó thành authority ở envelope.

## 24. Python: serialization trong bộ nhớ và kiểm tra header structure

Một test an toàn không cần gửi thư:

```python
from email import policy
from email.parser import BytesParser

message = build_contact_message(
    subject="Hỏi về đơn hàng",
    reply_address="visitor@example.test",
    body="Xin chào.\nTôi cần hỗ trợ."
)

raw_bytes = message.as_bytes(policy=policy.SMTP)
parsed = BytesParser(policy=policy.default).parsebytes(raw_bytes)

assert len(parsed.get_all("Subject", [])) == 1
assert len(parsed.get_all("To", [])) == 1
assert len(parsed.get_all("Reply-To", [])) == 1

assert str(parsed["To"]) == "helpdesk@example.test"
assert "Xin chào." in parsed.get_body(
    preferencelist=("plain",)
).get_content()
```

Cần định nghĩa `validate_subject` và `validate_one_mailbox` như phần trước; thư viện parser/charset sẽ xử lý subject Unicode theo policy.

**Điều test này chưa chứng minh:** ai là **SMTP envelope recipients**. Tập người nhận thực tế cần kiểm tra ở transport/provider integration test bằng fake transport.

Một giá trị raw chứa chuỗi `X-Marker` trong body không có nghĩa nó đã trở thành một header. Test phải kiểm tra **field count/value** và MIME part structure.

## 25. Node.js/Nodemailer: tạo mail từ các trường có cấu trúc

Ví dụ với Nodemailer và transport **do ứng dụng tạo**:

```javascript
const nodemailer = require("nodemailer");

const SENDER = {
  name: "Bộ phận hỗ trợ",
  address: "support@example.test"
};

const HELPDESK = {
  name: "Helpdesk",
  address: "helpdesk@example.test"
};

async function sendContactMail(transporter, input) {
  const subject = validateSubject(input.subject);

  if (typeof input.body !== "string" ||
      input.body.length > 10_000) {
    throw new Error("Invalid body");
  }

  // Phải có validator one-mailbox đáng tin trong ứng dụng.
  const replyAddress = validateOneMailbox(input.email);

  return transporter.sendMail({
    from: SENDER,
    to: [HELPDESK],
    replyTo: [{ address: replyAddress }],
    subject,
    text: input.body
  });
}
```

Các điểm:

- `from`/`to` không lấy trực tiếp từ object `input`.
- `replyTo` được xây từ **một mailbox đã validate**.
- `subject` là text, không phải raw MIME header line.
- `text` là nội dung plain text, có thể nhiều dòng.
- `transporter` phải do service cấu hình, không được caller tự quyết định SMTP server/credentials.
- Phải giới hạn rate, auth và chống spam theo use case.
- API thực tế và hỗ trợ quốc tế hóa cần kiểm tra theo version Nodemailer/dependency.

**Không làm `transporter.sendMail(req.body)`.** Cách đó có thể trao cho request quyền quyết định recipients, attachments, HTML body, custom headers, raw message hoặc transport options ngoài ý định.

## 26. Node.js: validator một mailbox theo tập con được định nghĩa rõ

Với ứng dụng chỉ hỗ trợ **ASCII mailbox đơn giản** có thể dùng một chính sách hạn chế, không tự nhận đây là parser đầy đủ cho mọi địa chỉ hợp lệ theo RFC.

Ví dụ **tập con**:

```javascript
function validateOneMailbox(raw) {
  if (typeof raw !== "string" ||
      raw.length < 3 || raw.length > 254) {
    throw new Error("Invalid address");
  }

  // Chỉ hỗ trợ một tập con ASCII:
  // local-part dot-atom giản lược + hostname có labels.
  // Không hỗ trợ quoted local-part hay SMTPUTF8.
  const re = /^(?!.*\.\.)[A-Za-z0-9!#$%&'*+/=?^_\x60{|}~-]+(?:\.[A-Za-z0-9!#$%&'*+/=?^_\x60{|}~-]+)*@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$/;

  if (!re.test(raw) || /[\r\n\0]/.test(raw)) {
    throw new Error("Unsupported email address");
  }

  return raw;
}
```

**Cảnh báo giới hạn quan trọng:**

- Regex này chỉ minh họa cách giới hạn **một tập con**; nó **không đầy đủ** cho mọi email hợp lệ và không kiểm tra đầy đủ ràng buộc DNS/IDN/label length.
- `A-Za-z0-9-` ở hostname có thể cho phép labels có dấu `-` ở đầu/cuối; muốn dùng production cần kiểm tra chi tiết qua thư viện chuyên dụng.
- Với địa chỉ quốc tế, dùng thư viện address validator có hỗ trợ Unicode/IDNA và xác minh transport SMTPUTF8.
- Không ép `trim()` rồi silently chấp nhận một địa chỉ vốn chứa control hoặc separator ngoài contract.
- Không dùng `split(",")` để diễn giải addresses từ input form một mailbox.
- **Authorization/recipient restrictions** vẫn tách biệt khỏi syntax validation.

Đối với sản phẩm thật, **ưu tiên email address parser/validator chuyên dụng** với chính sách rõ, thay vì tự mở rộng regex này cho nhiều edge cases.

## 27. Nodemailer: kiểm thử qua stream transport, không gửi thật

Nodemailer có chế độ transport tạo message **trong bộ nhớ** cho mục đích test, ví dụ `streamTransport`.

```javascript
const nodemailer = require("nodemailer");
const assert = require("node:assert/strict");

async function buildForTest(input) {
  const transporter = nodemailer.createTransport({
    streamTransport: true,
    buffer: true,
    newline: "windows"
  });

  const result = await sendContactMail(transporter, input);

  return {
    raw: result.message.toString("utf8"),
    envelope: result.envelope
  };
}

async function testMail() {
  const result = await buildForTest({
    subject: "Hỏi về đơn hàng",
    email: "visitor@example.test",
    body: "Xin chào.\nDòng 2."
  });

  assert.ok(result.raw.includes("Subject:"));
  assert.ok(result.raw.includes("Reply-To:"));
  assert.deepEqual(result.envelope.to, ["helpdesk@example.test"]);
}

testMail();
```

Những điểm cần lưu ý:

- `streamTransport` **không kết nối SMTP thật**; phù hợp cho smoke test serialization.
- `result.envelope` thể hiện recipients theo mô hình transport này; với provider khác phải kiểm tra request/SMTP capture riêng.
- Toàn bộ raw MIME có CRLF là **đúng**; test cần parse fields chứ không cấm CRLF toàn message.
- Đừng assert Unicode subject luôn xuất hiện nguyên dạng trong bytes; có thể được RFC 2047 encode.
- Đoạn snippet dùng `validateOneMailbox` với tập con đã mô tả và `validateSubject` của phần 19.
- Trong project, đưa promise vào test runner thích hợp thay vì gọi function rồi bỏ qua unhandled rejection.

**Một test trên stream transport không chứng minh mail provider production có cùng policy**, vì tầng API, custom headers, recipients và SMTPUTF8 support có thể khác.

## 28. Java/Jakarta Mail: MimeMessage và InternetAddress

Jakarta Mail cung cấp API tạo message với địa chỉ và subject tách khỏi raw header lines.

Ví dụ Java (snippet cần Session/transport cấu hình riêng):

```java
import java.nio.charset.StandardCharsets;
import jakarta.mail.Message;
import jakarta.mail.Session;
import jakarta.mail.internet.InternetAddress;
import jakarta.mail.internet.MimeMessage;

public final class ContactMail {
    public static MimeMessage build(
            Session session,
            String safeSubject,
            String safeReplyMailbox,
            String body) throws Exception {

        // Các giá trị input phải qua validation và
        // quy tắc phân quyền riêng trước khi gọi builder.

        MimeMessage message = new MimeMessage(session);

        message.setFrom(
            new InternetAddress("support@example.test")
        );

        message.setRecipient(
            Message.RecipientType.TO,
            new InternetAddress("helpdesk@example.test")
        );

        InternetAddress reply = new InternetAddress(
            safeReplyMailbox, true
        );
        reply.validate();
        message.setReplyTo(new InternetAddress[] { reply });

        message.setSubject(
            safeSubject,
            StandardCharsets.UTF_8.name()
        );

        message.setText(
            body,
            StandardCharsets.UTF_8.name()
        );

        message.saveChanges();
        return message;
    }
}
```

**Lưu ý:**

- `InternetAddress(..., true)` và `validate()` giúp kiểm tra cú pháp theo thư viện nhưng **không chứng minh mailbox thuộc về người dùng**.
- `safeSubject` phải được kiểm tra một dòng/độ dài/control chars trước đó.
- `From`/`To` là constants thuộc service; không đưa raw user input vào `setRecipients` khi chỉ có một đích helpdesk.
- Không dùng `addHeader("Bcc", raw)` hoặc set toàn bộ message headers từ một map bên ngoài.
- Dùng mail Session và `Transport` với credentials/policy thuộc backend; không cấu hình từ request.
- Package `jakarta.mail` và runtime behavior phụ thuộc phiên bản; một số dự án cũ dùng `javax.mail`.

Phần transport cần test riêng bằng SMTP giả hoặc provider test mode; ví dụ này **chỉ xây message**.

## 29. Provider email APIs: JSON cũng phải theo schema

Một số dịch vụ gửi thư thông qua HTTP JSON API:

```json
{
  "from": "support@example.test",
  "to": ["helpdesk@example.test"],
  "reply_to": "visitor@example.test",
  "subject": "Hỏi về đơn hàng",
  "text": "Xin chào."
}
```

Điều đó giảm rủi ro phải tự tạo raw RFC 5322 string, nhưng chưa tự bảo đảm an toàn:

- Đừng forward `req.body` nguyên vẹn cho provider.
- Server phải quyết định `from`, recipients, templates và custom headers được phép.
- Provider có thể cho `raw`, `headers`, `bcc`, `attachments` và advanced options; không trao chúng cho client nếu tính năng không cần.
- Validate one-mailbox `reply_to` và subject theo contract.
- Provider/API có thể serialize/normalize khác với local mail library.
- Cần rate limits, API key protection, billing/quota controls, webhooks verified.
- Test **exact provider payload** và recipients bằng mock HTTP client, không gửi thư tới người ngoài.

**Typed API là cơ sở để kiểm soát grammar; policy của ứng dụng quyết định capability nào caller được dùng.**

## 30. Custom headers: không nhận tên/value tùy ý từ người gửi form

Đôi khi hệ thống muốn thêm `X-Request-Id`, campaign ID hoặc trace metadata.

Một mẫu không tốt:

```javascript
// Anti-pattern nếu req.body.headers do client tự đưa vào.
transporter.sendMail({
  ...trustedMessage,
  headers: req.body.headers
});
```

Client có thể chọn trường metadata và giá trị ngoài dự kiến. Thay bằng:

```javascript
const mailOptions = {
  from: SENDER,
  to: [HELPDESK],
  subject: validateSubject(input.subject),
  text: input.body,
  headers: {
    "X-Request-Id": validatedServerRequestId
  }
};
```

Trong ví dụ `validatedServerRequestId` đến từ hệ thống tracing/server, có schema hạn chế như UUID/token ASCII. Nếu client có quyền chọn một số metadata, hãy dùng **mapping tên field được duyệt** và validate từng value; không cho caller viết raw `Content-Type`, `MIME-Version`, `From` hoặc `Bcc` dưới dạng custom headers.

**Header names do server chọn** và **header values có kiểu** là hai bước phòng vệ khác nhau.

## 31. Email templates và HTML body không phải header grammar

Một email có HTML body:

```html
<p>Xin chào, <strong>Nguyễn An</strong>.</p>
```

Nếu người dùng kiểm soát text đưa vào HTML body, cần **HTML output encoding hoặc sanitizer** tùy rich content policy. Nhưng đó là một **sink khác** so với `Subject` hoặc `Reply-To`.

Ví dụ an toàn hơn:

```python
from html import escape

name = "Nguyễn An"
html_body = "<p>Xin chào, " + escape(name) + ".</p>"
message.add_alternative(html_body, subtype="html")
```

Nếu dùng template engine, dữ liệu nên là context variables, không phải template source ghép từ request. Một email HTML có thể có link/ảnh/URL; chúng cũng cần URL scheme/host policy và resource loading considerations.

**HTML escape không chống header injection**, và **mail header encoding không chống HTML injection** khi dữ liệu được đặt vào email body HTML.

## 32. Subject/From spoofing và deliverability

Kẻ lạm dụng form có thể muốn email trông như đến từ một người hoặc bộ phận khác. Có hai rủi ro:

1. **Header injection/structural manipulation:** thay hoặc thêm trường do raw input vượt ranh giới header.
2. **Identity spoofing/application policy:** ứng dụng chủ động cho caller đặt `From`/display name hoặc nội dung lừa đảo ngoài quyền, dù mail được serialize hợp lệ.

Các biện pháp bổ sung:

- Dùng verified sender domain.
- SPF, DKIM và DMARC theo chính sách domain và nhà cung cấp mail.
- Không cho người dùng tự chọn `From` arbitrary.
- Nếu hiển thị visitor name, gắn nhãn rõ và không giả làm hệ thống nội bộ.
- Audit địa chỉ người nhận thực tế, templates, sending identity và request origin.
- Hạn chế spam/phishing abuse qua quotas, CAPTCHA/rate limiting khi phù hợp.
- Dùng email provider reputation controls, unsubscribe/compliance cho campaign phù hợp.

**DKIM xác thực nội dung message đã được ký theo cơ chế của nó; một message chứa field sai vì app dựng không đúng vẫn có thể được gửi và ký.** Đừng dùng việc mail đã pass DKIM để kết luận không có header injection.

## 33. SMTP command/data injection khác header injection

Một số API cấp thấp có thể cho caller tạo SMTP commands hoặc raw DATA. Đây là một bề mặt **khác** với message header construction.

Ranh giới:

```text
User-supplied email address
        |
        v
Application recipient validation
        |
        v
Mail API with recipient objects
        |
        v
SMTP transport manages:
  MAIL FROM
  RCPT TO
  DATA
  dot-stuffing / line termination
```

Không tự tạo:

```text
RCPT TO:<raw user string>\r\n
```

bằng string concatenation, vì đó là **SMTP protocol injection** nếu transport không kiểm soát ký tự và trạng thái. Dùng thư viện để gửi mailbox addresses đã validate.

**SMTP dot-stuffing** là cơ chế riêng khi DATA chứa dòng có dấu chấm đầu, không phải cùng lỗi với `Subject` chứa CRLF. Mail library nên quản lý dot-stuffing/line endings và SMTP state; application không tự làm từ raw input.

Đối với bài này, trọng tâm vẫn là **email message headers**, nhưng tránh bỏ qua transport khi xác minh recipients thực tế.

## 34. From/To/Reply-To duplicate fields: tránh ambiguous messages

Một message có nhiều trường cùng tên ở những vị trí mà format yêu cầu singleton có thể tạo ambiguity hoặc bị từ chối, tùy library và mail client.

Ví dụ test cần kiểm tra:

- Chính xác một `From` theo hợp đồng.
- Chính xác một `Subject`.
- `To` chứa tập địa chỉ server cho phép.
- `Reply-To` chứa một mailbox nếu tính năng yêu cầu.
- Không xuất hiện `Cc`/`Bcc` ngoài workflow.
- Không có custom headers bất ngờ.
- Cấu trúc MIME hợp lệ, attachment filenames được serialize đúng.

**Không chỉ kiểm tra raw string có chứa `"Subject:"` một lần**; substring có thể xuất hiện ở body hoặc trong nội dung quoted. Hãy dùng **email parser** để kiểm tra field instances và values.

Một số message builder sẽ chặn duplicate singleton headers; kiểm thử cần phản ánh behavior/version cụ thể. Nếu API cho add raw headers, policy vẫn phải ngăn những trường ngoài contract.

## 35. Email header injection qua giá trị đã lưu

Một tình huống second-order:

```text
Visitor nhập tên tổ chức hoặc ticket subject
              |
              v
Web app lưu qua prepared SQL statement
              |
              v
Queue đưa ticket ID vào job
              |
              v
Worker đọc subject đã lưu
              |
              v
Worker tự ghép raw "Subject: " + dbValue
              |
              v
Mail provider/SMTP
```

Dữ liệu từ database **không tự trở thành trusted header value**. Validation ở thời điểm upload có thể không bao phủ bản ghi legacy, dữ liệu import hoặc đường update khác.

Phòng vệ:

1. Dùng **mail builder** tại tất cả điểm tạo email.
2. Validate field tại nơi **dữ liệu đi vào header sink**, kể cả DB/queue.
3. Nếu legacy data sai hợp đồng, reject hoặc dùng subject fallback constant, ghi log an toàn.
4. Không để background worker có quyền tự chọn recipients vượt vai trò.
5. Test upload → DB → queue → mail builder end-to-end bằng fake transport.
6. Đảm bảo retry không gây gửi mail lặp; dùng idempotency/sending quotas.

Nguyên tắc tương tự stored XSS, second-order SQLi hoặc log injection: **nguồn dữ liệu ít tin cậy vẫn giữ mức rủi ro khi đi qua bộ nhớ hoặc cơ sở dữ liệu**.

## 36. Liên hệ log injection: thư và log đều có line structure

Một hệ thống có thể gửi email cảnh báo từ log:

```text
HTTP request header / exception text
            |
            v
Log aggregator
            |
            v
Alert builder
            |
            v
Subject / body / custom email headers
```

Nếu lấy raw log line làm `Subject`, dữ liệu có thể chứa xuống dòng hoặc ký tự điều khiển. Phòng vệ:

- Log có cấu trúc theo fields, không ghép raw lines từ input.
- Subject do server chọn hoặc kết hợp **small safe tokens**.
- Thông tin lỗi dài/multiline nằm trong **body**, có giới hạn và redaction.
- Không ghi secrets vào alerts hoặc email ngoài quyền.
- Mail header builder nhận **typed values**, không nhận log string làm raw MIME.
- Nếu log được xuất CSV, kiểm tra thêm **CSV formula injection**.

**Log escaping không nhất thiết là mail header encoding**. Một representation phù hợp cho lưu log có thể gồm các ký tự như `\n` dạng literal; khi chuyển sang subject phải qua một policy một dòng riêng.

## 37. CSV injection liên quan ở đâu?

Trong cùng chương, **CSV formula injection** xuất hiện khi một giá trị từ dữ liệu được spreadsheet application diễn giải như công thức lúc mở file CSV. Nó **khác** với email header injection.

Ví dụ chuỗi do người dùng nhập được gửi vào:

```text
CSV export -> spreadsheet parser
Email Subject -> RFC 5322 header parser
HTML email -> HTML parser
SMTP recipient -> mail transport/address grammar
```

Mỗi sink khác nhau:

- Với CSV, phải xem spreadsheet interpretation, field quoting và chống formula execution theo policy.
- Với email subject, dùng **header API/encoding một dòng**.
- Với email HTML body, dùng **HTML encoding/sanitization**.
- Với email recipients, dùng **address validation + authorization**.

**CSV quoting** là cách giữ cell boundaries trong CSV, nhưng không tự chặn formula interpretation ở spreadsheet. Tương tự, chỉ encode CRLF không tự bảo vệ recipient authorization hoặc phishing logic trong email.

Không có một **`escapeAllInjection`** đúng cho mọi parser.

## 38. Liên hệ với links, open redirect và URL trong email

Một email có nút/link:

```html
<a href="https://app.example.test/orders/123">Xem đơn hàng</a>
```

Nếu người dùng được quyền cung cấp arbitrary URL và ứng dụng dùng nó làm link trong email, có thể xuất hiện **phishing/open redirect/link policy** vấn đề — ngay cả khi headers đều được serialize đúng.

Thiết kế tốt:

- Dùng route ID hoặc server-built URL cho các chức năng nội bộ.
- Dùng public base URL từ config trusted, không từ raw `Host`/`X-Forwarded-Host`.
- Không đưa access tokens/mật khẩu vào external URLs.
- Link reset/magic-login phải có token, expiry/audience/state phù hợp và không cho client chọn arbitrary redirect origin.
- HTML attribute encoding cần thực hiện ở URL/HTML sink.
- Nếu dùng tracking redirect, kiểm soát destination và redirect chain.

**Header injection không đồng nghĩa open redirect**; chúng có thể xuất hiện trong cùng email workflow nhưng cần test/phòng vệ tách biệt.

## 39. Kiểm soát lạm dụng: tránh biến form liên hệ thành mail relay

Ngay cả khi không có header injection, một endpoint gửi email vẫn có thể bị lạm dụng nếu cho bất kỳ client nào:

- Chọn `to`/`cc`/`bcc`.
- Chọn `from`/sending domain.
- Tạo số lượng thư không giới hạn.
- Gửi HTML/attachments tùy ý.
- Gửi tới người không đồng ý nhận thư.
- Gửi với các URLs hoặc nội dung lừa đảo theo mục tiêu của họ.

Các lớp cần thiết tùy use case:

1. Recipient allowlist / verified opt-in / ownership checks.
2. Authentication/authorization hoặc anti-abuse gates theo loại form.
3. Rate limit theo account/IP/tenant; quotas theo ngày.
4. Idempotency keys để tránh retry tạo nhiều thư.
5. Input size, attachment type/size và template allowlists.
6. Audit log có redaction, request ID và recipient count.
7. Provider reputation, bounce/complaint handling.
8. Secret/API key management và least-privileged send scopes.
9. Approval workflow nếu người dùng có thể gửi broadcast emails.

**Chặn CRLF không biến một open mail relay thành hệ thống an toàn.** Đó chỉ là một phần của phòng vệ cú pháp.

## 40. Lỗi email parser và error response

Khi một mail library từ chối header value, ứng dụng không nên trả stack trace hoặc phản chiếu raw input sang một sink khác:

```javascript
// Anti-pattern: nếu err.message/raw input được ghép vào HTML.
res.status(400).send("<p>" + err.message + "</p>");
```

Hoặc:

```javascript
// Anti-pattern: invalid subject lại được set vào response header.
res.setHeader("X-Invalid-Subject", input.subject);
```

Mẫu tốt:

```json
{
  "error": {
    "code": "INVALID_MAIL_FIELD",
    "message": "Thông tin email không hợp lệ.",
    "requestId": "opaque-request-id"
  }
}
```

Log server nên ghi mã lỗi, field name, request ID, giới hạn kích thước và provider outcome. Tránh ghi raw message, email body và tokens, đặc biệt nếu có dữ liệu cá nhân.

**Lỗi xử lý một injection sink không được tạo ra injection sink mới** ở HTTP headers, HTML error page, logs hoặc CSV export.

## 41. Unit test JavaScript: header text contract

Giả sử dùng `validateSubject` ở phần 19:

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");

test("accepts ordinary Vietnamese subject", () => {
  assert.equal(
    validateSubject("Báo cáo tháng 11"),
    "Báo cáo tháng 11"
  );
});

test("rejects control characters", () => {
  const badValues = [
    "A\r\nX-Marker: demo",
    "A\n",
    "A\r",
    "\nA",
    "A\tB",
    "A\0B",
    "",
    "x".repeat(161),
    null,
    { subject: "Hello" }
  ];

  for (const value of badValues) {
    assert.throws(() => validateSubject(value));
  }
});

test("punctuation does not imply an extra header", () => {
  assert.equal(
    validateSubject("Đơn hàng: A&B"),
    "Đơn hàng: A&B"
  );
});
```

Các test này xác minh **một hợp đồng đầu vào**. Để chứng minh không có header injection trên đường gửi thật, cần **parse serialized MIME** và kiểm tra envelope recipients với fake transport.

Không cần gửi email thật hoặc thử tạo `Bcc`/địa chỉ ngoài vào hệ thống không được phép.

## 42. Unit test Python: builder từ chối CRLF

Với `validate_subject`, `validate_one_mailbox` và `build_contact_message` từ các phần trước:

```python
import pytest

@pytest.mark.parametrize("subject", [
    "A\r\nX-Test-Marker: injected",
    "A\n",
    "A\r",
    "\nA",
    "A\x00B",
    "A\tB",
    "",
    "A" * 161,
])
def test_subject_rejects_controls(subject):
    with pytest.raises(ValueError):
        build_contact_message(
            subject=subject,
            reply_address="visitor@example.test",
            body="Plain text"
        )

@pytest.mark.parametrize("reply_address", [
    "a@example.test\nBcc: unexpected@example.test",
    "a@example.test\r",
    "a@example.test,b@example.test",
    "",
    None,
])
def test_reply_to_one_mailbox(reply_address):
    with pytest.raises(ValueError):
        build_contact_message(
            subject="Hello",
            reply_address=reply_address,
            body="Plain text"
        )
```

**Ghi chú:** một validator email chuyên dụng có thể có behavior khác nhau với local/test-only domains hoặc Unicode theo phiên bản. Với tests không gửi thật, hãy chọn addresses/fixtures mà thư viện hỗ trợ cú pháp; chỉ bật deliverability checks khi workflow yêu cầu và test harness có DNS controls.

Test cần phân biệt **lỗi do validation mong đợi** với lỗi dependency/setup. Đừng dùng assert "bất kỳ exception nào cũng là PASS" nếu có thể viết exception type hợp đồng rõ.

## 43. Test message structure: parser là oracle chính

Một serialized email message có thể chứa:

- Encoded subject Unicode.
- Folded header lines hợp lệ.
- MIME boundaries.
- `Content-Transfer-Encoding`.
- Multiple MIME parts.
- Encoded attachment filenames.

Vì vậy oracle tốt không phải "raw bytes không có ký tự xuống dòng", mà là:

```text
For each accepted input:
  parsed message contains exactly the approved fields
  Subject decodes to approved subject text
  Reply-To resolves to one approved mailbox
  To resolves only to server-approved mailbox(es)
  no unexpected Cc/Bcc/custom fields exist
  body content remains in body, not in headers
  transport envelope recipients match policy
```

Với input không hợp lệ:

```text
For each rejected input:
  no transport send occurs
  no partial message is enqueued for delivery
  no raw header fallback is used
  error does not leak data or create a new injection sink
```

**Thư viện parsing trong test phải độc lập đủ để kiểm tra output**, không chỉ lặp lại cùng một chuỗi kỳ vọng từ chính builder đang được test. Có thể dùng parser chuẩn ngôn ngữ hoặc công cụ mail capture chuyên dụng trong môi trường test.

## 44. Integration test với SMTP giả

Một test gửi mail end-to-end trong local/staging có thể sử dụng:

- Fake SMTP server chỉ nhận thư trong môi trường cô lập.
- Test mode của provider có xác nhận **không phát thư thật**.
- Stream/in-memory transport kết hợp kiểm tra provider payload.
- Network policy không cho SMTP/HTTPS egress tới hệ thống ngoài.

Các assertion:

1. `MAIL FROM`/envelope sender là tài khoản hệ thống được duyệt.
2. `RCPT TO` chỉ gồm recipients hợp lệ theo policy.
3. Không có recipients phát sinh từ text `Subject`/`Reply-To`.
4. Parsed headers có đúng số lượng và giá trị.
5. Header Unicode được decode đúng với các client/parser mục tiêu.
6. MIME body chứa nội dung multiline hợp lệ, không lẫn vào header section.
7. Email HTML được sanitize/encode riêng nếu chức năng cần.
8. Số thư được tạo, retries và idempotency đúng.
9. Provider errors được log an toàn và không có fallback raw MIME.
10. Runtime/proxy/service configuration không bỏ qua validation của ứng dụng.

**Tuyệt đối không dùng địa chỉ người thật để kiểm thử lỗi injection**. Dùng example/test domains và mail transport local không relay ra ngoài.

## 45. Ma trận kiểm thử Email header injection

| Test case | Sink | Kỳ vọng |
|---|---|---|
| Subject bình thường | `Subject` | Một trường, text đúng |
| Subject tiếng Việt có dấu | `Subject` | Unicode serialize/decode đúng |
| Subject `"A\r\nX-Test: x"` | `Subject` | Reject trước transport |
| Subject có CR/LF đơn lẻ | `Subject` | Reject |
| Subject có TAB/NUL | `Subject` | Reject theo policy |
| Subject dài quá limit | `Subject` | Reject |
| Subject có dấu `:` hoặc `@` | `Subject` | Vẫn là data hợp lệ nếu contract cho phép |
| Reply-To một mailbox hợp lệ | `Reply-To` | Đúng một mailbox |
| Reply-To address-list có dấu phẩy | `Reply-To` | Reject khi contract một mailbox |
| Reply-To có newline | `Reply-To` | Reject |
| Tên hiển thị tiếng Việt | `From`/display name | Library quote/encode đúng |
| Người dùng đề xuất `From` khác | `From` | Không được thay verified sender |
| Request có `to/cc/bcc` ngoài contract | Provider payload | Bị bỏ qua/từ chối, không thêm recipients |
| Body multiline | MIME text body | Nội dung nhiều dòng hợp lệ |
| Body chứa literal `"Bcc:"` | MIME text body | Không tạo header mới |
| Attachment filename Unicode | MIME part | Parameter encoding đúng chuẩn |
| Custom header từ client | Header map | Không được thêm ngoài allowlist |
| DB subject cũ chứa controls | Background worker | Reject/fallback theo contract |
| Provider/API retry | Delivery | Không gửi lặp do retry sai |
| HTML body chứa markup ngoài | HTML email | Encode/sanitize theo policy riêng |
| Request có link ngoài policy | HTML email/link | Bị chặn hoặc dùng URL server-built |
| Log message chứa newline | Alert subject | Không gây header/line forging |
| Fake transport envelope | SMTP/provider | Chỉ approved recipients |
| Email library upgrade | Serialized output | Regression tests giữ đúng behavior |

Nếu kiểm thử bất kỳ trường hợp nào yêu cầu **actual send**, chỉ dùng fake transport hoặc test mode đã xác nhận không phát thư ra bên ngoài.

## 46. Property-based testing: kiểm soát mọi biến thể đầu vào

Thay vì phụ thuộc một vài chuỗi marker, có thể dùng property-based tests cho:

- Unicode bình thường: tiếng Việt, emoji, dấu câu, combining marks.
- CR, LF, CRLF ở đầu/giữa/cuối.
- NUL, TAB, DEL, C0/C1 controls.
- Chuỗi rất dài, empty, sai kiểu.
- Address strings với commas, comments, angle brackets, quotes và Unicode.
- MIME parameter-like text: `;`, `=`, dấu ngoặc.
- Percent-encoded sequences từ HTTP query và giá trị sau decode.
- Values qua DB/queue và từ webhook/CSV import.
- Multipart/attachment filenames và message headers nhiều dòng sau serialization.

Property quan trọng:

```text
For all accepted subject strings:
  validation returns a one-line string under size limits
  message builder creates one Subject field
  decoded Subject equals the validated value
  no extra message recipient/header is introduced

For all recipient inputs accepted by the business API:
  recipient set equals server-approved destination(s)
  sender identity remains server-owned
  envelope recipients remain within policy
```

**Không fuzz bằng cách tự động gửi hàng nghìn thư** hoặc sử dụng domain thật. Dùng pure helpers và in-memory mail builders; nếu cần HTTP integration test, mock provider và giới hạn số cases.

## 47. Lớp mail relay, anti-spam gateway và normalization

Một message có thể đi qua:

```text
Application
     |
     v
Mail library / provider SDK
     |
     v
SMTP relay / email API gateway
     |
     v
MTA / security gateway / DKIM signer
     |
     v
Mailbox provider
     |
     v
Recipient email client
```

Từng lớp có thể:

- Re-encode subject.
- Fold/unfold header lines.
- Thêm `Received`/`Authentication-Results`.
- Thêm hoặc thay đổi một số MIME headers.
- Chèn unsubscribe/list metadata theo chính sách.
- Reject message malformed.
- Áp DKIM signatures hoặc xử lý Bcc/envelope.
- Quét attachments/links và thay đổi HTML body.

Do đó cần kiểm thử theo tầng:

- Unit: chính sách nguồn/field.
- Message builder: serialized MIME structure.
- Test transport: envelope recipients.
- Provider staging/test mode: exact API payload và headers.
- Sample mail client: Unicode/filename presentation khi cần.

**Không suy rằng raw MIME bytes do app tạo sẽ giống từng byte message người nhận cuối nhận**, vì relay có thể thêm/fold/re-encode fields. Điều cần giữ là **cấu trúc, quyền và ngữ nghĩa bất biến theo contract**.

## 48. Least privilege và vận hành an toàn

Một ứng dụng web chỉ cần gửi thư hỗ trợ không cần quyền gửi campaign số lượng lớn hay truy cập mọi contacts.

Các lớp phòng vệ:

- API key/SMTP credential với **send scope** tối thiểu.
- Verified sender domain và mailbox cố định.
- Recipient policy theo loại tác vụ.
- Quotas/rate limits và audit theo tenant/account.
- Không expose raw MIME option qua client API nếu không cần.
- Không cấp quyền đọc PII ngoài scope cho template renderer/mail worker.
- Network egress chỉ tới mail provider được duyệt.
- Retry/backoff và dead-letter queue có kiểm soát.
- Không log raw emails/credentials một cách mặc định.
- Alert khi provider ghi nhận recipients/volume bất thường.
- Kiểm tra webhooks của provider với xác thực nguồn/chữ ký phù hợp.

Những điều này **giảm blast radius**, nhưng không thay việc sửa input-to-header boundary. Một worker ít quyền vẫn có thể gây phiền nhiễu/spam hoặc leak dữ liệu nếu recipients bị kiểm soát sai.

## 49. Case study: form liên hệ gửi thư tới bộ phận hỗ trợ

### 49.1. Bối cảnh

Một trang `/contact` nhận:

```json
{
  "name": "Nguyễn An",
  "email": "visitor@example.test",
  "subject": "Hỏi về đơn hàng",
  "message": "Xin chào,\nTôi cần trợ giúp."
}
```

Yêu cầu nghiệp vụ:

- Thư **luôn** gửi tới `helpdesk@example.test`.
- `From` **luôn** là `support@example.test`.
- `Reply-To` là **một địa chỉ visitor hợp lệ**.
- Subject là text một dòng.
- Body có thể nhiều dòng.
- Không có Cc/Bcc do người gửi form điều khiển.

### 49.2. Thiết kế cũ

```python
raw = (
    "From: support@example.test\r\n"
    "To: helpdesk@example.test\r\n"
    "Reply-To: " + form["email"] + "\r\n"
    "Subject: " + form["subject"] + "\r\n"
    "\r\n"
    + form["message"]
)
send_raw_message(raw)
```

Những lỗi chính:

1. Raw string concatenation ở header sink.
2. Không validate one-mailbox.
3. Không bảo vệ sender/recipient envelope như một quyền riêng.
4. Không có Unicode MIME serializer cho subject.
5. Không có anti-abuse/rate limit.
6. Dữ liệu có thể xuất phát từ record đã lưu hoặc API khác.
7. Response lỗi có thể phản chiếu raw input vào HTML/log.

### 49.3. Thiết kế mới

```text
Contact form request
        |
        v
Schema validation + rate limit
        |
        v
Subject: validate single-line
Reply-To: validate one mailbox
Body: text size limit, multiline allowed
        |
        v
Server selects:
  From = support@example.test
  To = helpdesk@example.test
  No caller-controlled Cc/Bcc
        |
        v
EmailMessage / Nodemailer / Jakarta Mail
        |
        v
Fake SMTP for tests / production trusted provider
        |
        v
Audit request ID + recipient count (redacted)
```

### 49.4. Bộ test hồi quy

| Ca | Kết quả mong đợi |
|---|---|
| Form bình thường | Một thư đến helpdesk |
| Subject tiếng Việt | Hiển thị đúng sau MIME decoding |
| Subject chứa `\r\n` | API reject, không gửi |
| Email chứa comma/address-list | Reject, không thêm người nhận |
| Email chứa CR/LF | Reject, không gửi |
| Request có field `bcc` ẩn | Không cấp quyền, không thêm recipient |
| Body chứa `"Bcc:"` literal | Vẫn nằm trong body |
| Form gửi quá nhanh | Rate limit/quota hoạt động |
| Provider lỗi tạm | Retry có idempotency, không phát thư lặp |
| Email/subject trong DB cũ | Validation lại trước mail sink |
| Log/HTML error response | Không lộ raw data hoặc tạo injection mới |
| Mailer upgrade | Header/envelope regression tests còn đạt |

### 49.5. Bài học

**Không được để người gửi form tự định nghĩa message fields hoặc SMTP recipients.** Một email có subject Unicode đúng, body nhiều dòng hợp lệ và gửi bằng API chuyên dụng vẫn cần **authorization và anti-abuse**. Việc chặn CRLF trong header values là điều kiện cần, không đủ để kiểm soát quyền gửi thư.

## 50. Những hiểu nhầm thường gặp

### "Đã chặn CRLF thì email chắc chắn an toàn"

Không. Một client vẫn có thể tự chọn `to/cc/bcc` qua API, thay sender identity hoặc gửi vô hạn email nếu policy lỏng.

### "Chỉ cần escape HTML cho Subject"

Không. HTML entities dành cho HTML parser, không thay RFC 5322/MIME header serialization.

### "Header folding có CRLF tức là có injection"

Không. Folding do thư viện tạo ra theo grammar hợp lệ khác với CRLF do caller tự chèn vào input.

### "Có chữ Bcc trong email body nghĩa là đã gửi thêm người"

Không. Phải kiểm tra parsed message header và **SMTP envelope recipient list**.

### "Email parser đã accept thì người dùng có quyền gửi"

Không. Syntax validation không xác thực mailbox ownership, recipient consent hoặc quyền sử dụng sender domain.

### "Dùng DKIM là chống header injection"

Không. DKIM giải quyết khía cạnh xác thực/tính toàn vẹn của email đã ký, không sửa lỗi ứng dụng tự xây header từ input.

### "Email body không được phép có newline"

Sai. Text body nhiều dòng hoàn toàn bình thường; điều cần chặn là control characters trong **header input** theo contract.

### "MIME encoded-word dùng được cho mọi field"

Không. Encoding thuộc ngữ pháp và vị trí cụ thể của header; address, filename parameter, Subject và SMTP envelope có yêu cầu khác nhau.

### "Nodemailer hoặc EmailMessage làm mọi input tự động trusted"

Không. Mail library có thể serialize đúng nhưng ứng dụng vẫn có thể truyền vào **địa chỉ/field/attachment ngoài quyền**.

### "Lưu dữ liệu bằng prepared statement rồi là an toàn"

Không. Dữ liệu DB vẫn có thể thành header syntax ở một background worker nếu xây raw MIME.

### "Một unit test đã thấy exception khi có CRLF là đủ"

Không. Cần test toàn bộ route, mail builder, provider payload và recipients thực tế, gồm cả các trường hợp không cần CRLF.

### "HTML email và header injection là một"

Không. HTML body/links là browser/email-client rendering sink; header fields thuộc RFC 5322/MIME; phòng vệ khác nhau.

## 51. Quy trình review codebase cho Email header injection

1. **Inventory sources:** HTTP form/query/body, webhook, DB, queue, CSV import, log alerts, CRM và AI-generated text.
2. **Inventory sinks:** raw MIME builders, `EmailMessage` headers, Nodemailer `sendMail`, Jakarta Mail `setHeader`/`setRecipients`, provider JSON APIs, SMTP clients.
3. **Tách quyền:** ai có thể quyết định From/To/Cc/Bcc/Reply-To, attachments, template, subject và body?
4. **Loại bỏ raw header concatenation** nếu có thư viện chuyên dụng.
5. **Subject một dòng:** type, length, control chars, Unicode policy.
6. **One-mailbox Reply-To:** parse/validate đúng syntax; không nhận raw address list.
7. **From/To server-owned** cho các form cần đích cố định.
8. **Envelope:** test recipient set và sender, không chỉ parsed To header.
9. **Custom headers:** chỉ allowlist field names/values được phép.
10. **MIME:** dùng API cho plain/HTML/attachments; kiểm tra filename/charset/boundary.
11. **HTML/URL:** encode/sanitize theo sink, không cho arbitrary links ngoài policy.
12. **Anti-abuse:** auth, quotas, rate limits, provider scopes, idempotency.
13. **Errors/logs:** không phản chiếu raw values sang HTTP/email headers, HTML hoặc log viewer.
14. **Second-order flows:** dữ liệu từ DB/queue và legacy records phải validate khi tạo thư.
15. **Test suite:** validators, serialized headers, fake transport envelope, negative cases và provider staging.
16. **Deployment:** kiểm tra relays, Unicode/SMTPUTF8 support, bounce handling và audit.
17. **Review khi nâng phiên bản** mail library/provider/framework để phát hiện thay đổi folding/serialization.

**Một search codebase tìm `"Subject:"` hoặc `sendMail` là khởi đầu, không phải kết luận**. Cần theo dõi dữ liệu thực sự đi từ user-controlled source vào field hoặc recipient policy nào.

## 52. Checklist triển khai và kiểm thử

- [ ] Không tự nối raw `"Subject: " + input + "\r\n"` hoặc các header lines khác.
- [ ] Header names được server chọn và giới hạn; caller không được thêm fields ngoài nghiệp vụ.
- [ ] Subject được kiểm tra kiểu, một dòng, độ dài và control chars.
- [ ] CR, LF, CRLF, NUL, TAB và C0/C1 controls được kiểm tra theo contract field.
- [ ] Không dùng HTML escaping/URL encoding/CSV quoting làm "email header sanitizer" chung.
- [ ] Mail library chịu trách nhiệm RFC 5322/MIME folding/encoding.
- [ ] Subject Unicode và display name Unicode được test trên mail parser/client mục tiêu.
- [ ] Phân biệt RFC 2047, RFC 2231, SMTPUTF8/RFC 6532 và HTTP filename*.
- [ ] Email addresses được validate bằng parser/library phù hợp, không chỉ có dấu `@`.
- [ ] Khi yêu cầu một mailbox, từ chối address lists và raw header syntax.
- [ ] From identity đến từ cấu hình/provider được ủy quyền.
- [ ] To/Cc/Bcc recipients được quyết định bởi policy và role, không tự lấy từ arbitrary request.
- [ ] Reply-To có quyền hạn riêng, không đồng nghĩa cho phép đổi From.
- [ ] Envelope sender/recipients được kiểm tra trong integration tests.
- [ ] Body multiline hợp lệ, không bị đưa nhầm vào header.
- [ ] HTML body có output encoding/sanitization và URL policy riêng.
- [ ] Attachment filenames và MIME types được serialize theo field-specific API.
- [ ] Không đưa raw `headers`/`raw`/`envelope` options từ request vào mail provider.
- [ ] Provider API key, SMTP credentials và sender domain được bảo vệ/giới hạn.
- [ ] Rate limits, quotas, recipient restrictions và idempotency được triển khai theo use case.
- [ ] Log/alert/CSV/DB/queue values vẫn bị coi là dữ liệu ít tin cậy ở mail sink.
- [ ] Errors không tạo thêm HTTP header injection, log forging hoặc XSS.
- [ ] Test malformed input không tạo email/queue task/side effects.
- [ ] Unit tests kiểm tra header values; parser tests kiểm tra field counts và MIME structure.
- [ ] Integration tests dùng fake transport, không gửi thư thật ra Internet.
- [ ] Test exact envelope recipients và provider payload theo chính sách.
- [ ] Test email header folding/Unicode mà không nhầm CRLF hợp lệ do thư viện tạo với injected CRLF.
- [ ] Test các luồng tạo mail nền và dữ liệu legacy (second-order injection).
- [ ] Có regression tests khi thay mailer/provider, relay hoặc workflow gửi thư.

## 53. Liên hệ với các nhóm injection khác

Cùng một input có thể đi qua nhiều interpreter. Kỹ thuật chống injection phải theo **đích sử dụng**:

| Nhóm injection | Interpreter/sink | Phòng vệ chính |
|---|---|---|
| **Email header injection** | RFC 5322/MIME header parser/serializer | Typed mail APIs, one-line/field validation, recipient authorization |
| **SMTP protocol injection** | SMTP command/state parser | Transport library, không dựng raw SMTP commands |
| **HTTP header/CRLF injection** | HTTP field grammar/framing | Framework header API, field-specific validation |
| **Log injection** | Log line/structured viewer | Structured logging, escape controls, redact |
| **CSV formula injection** | Spreadsheet formula parser | CSV cell policy + formula-safe export |
| **HTML email / XSS** | HTML rendering | HTML escaping/sanitization, URL policy |
| **Open redirect** | URL navigation | Route ID, parsed URL allowlist |
| **SQL injection** | SQL parser | Prepared statement, bind parameters |
| **NoSQL injection** | Query operator DSL | Schema/DSL allowlist |
| **OS command injection** | Shell interpreter | Không ghép shell strings, fixed executable/argv |
| **Argument injection** | CLI option parser | Allowlist options/operand grammar |
| **LDAP injection** | LDAP filter/DN parser | Filter binding/escaping theo grammar |
| **XPath/XQuery injection** | XML query evaluator | Variable binding, fixed query source |
| **Template injection/SSTI** | Template engine | Template source tin cậy, bind context data |
| **Prompt injection** | LLM/agent/tool orchestration | Tách chỉ thị khỏi content, server tool authorization |

Ví dụ một contact form có thể lưu subject bằng SQL prepared statement (an toàn SQL) rồi dùng raw message string (email header injection); thêm HTML link chưa validate trong body (URL abuse); cuối cùng ghi log raw có newline (log forging). **Mỗi parser mới cần một lớp bảo vệ riêng.**

## 54. Tổng kết

**Email header injection** xuất hiện khi dữ liệu chưa tin cậy được ứng dụng hoặc một lớp gửi thư diễn giải như **cú pháp message header** thay vì nội dung của một field đã được giới hạn. CRLF, header folding và MIME encoding là những thành phần cần hiểu để xác định đúng ranh giới, nhưng một ứng dụng an toàn không thể chỉ dựa vào việc thay vài ký tự.

Phòng vệ ưu tiên:

1. **Không tự dựng raw email headers** bằng string concatenation; dùng `EmailMessage`, Nodemailer, Jakarta Mail hoặc provider APIs có cấu trúc.
2. **Validate đúng từng field**: subject một dòng; Reply-To là một mailbox; From/To/Cc/Bcc theo quyền; filenames/HTML body theo grammar tương ứng.
3. **Kiểm soát SMTP envelope và gửi thư thực tế**, tách khỏi những trường hiển thị bên trong message.
4. **Áp các lớp chống lạm dụng** như rate limit, quotas, sender identity và authorization.
5. **Kiểm thử an toàn trong bộ nhớ/fake transport**, xác minh parsed headers, envelope recipients và error paths, bao gồm dữ liệu đã lưu trước đó.

Tiêu chí cuối cùng không phải "chuỗi CRLF bị xóa" hay "email gửi thành công", mà là **dữ liệu chỉ được hiểu theo field đã định, thư chỉ đến đúng những người nhận được phép, cấu trúc MIME nhất quán và không có side effect ngoài contract**. Đó là cách kiểm soát Email header injection như một phần của phòng ngừa injection theo ngữ cảnh.
