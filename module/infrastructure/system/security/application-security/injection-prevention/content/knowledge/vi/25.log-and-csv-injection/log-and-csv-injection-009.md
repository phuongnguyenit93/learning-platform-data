# SMTP command injection: ngăn dữ liệu trở thành lệnh trong phiên gửi email

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Trình bày cách **SMTP** trao đổi các lệnh `EHLO`, `MAIL FROM`, `RCPT TO`, `DATA` và vì sao **CRLF** là ranh giới cú pháp của command line.
2. Phân biệt **SMTP command injection**, **email header injection**, **MIME/body injection**, **SMTP smuggling**, **log forging** và **CSV formula injection**; xác định sink thực sự thay vì gộp tất cả thành “email injection”.
3. Nhận diện anti-pattern khi ứng dụng nối dữ liệu không tin cậy thành các dòng lệnh SMTP, header email hoặc toàn bộ thông điệp thô.
4. Sử dụng **thư viện SMTP/MIME chuyên dụng**, dữ liệu trường có kiểu, envelope recipients được kiểm soát và **không tự dựng SMTP wire format bằng chuỗi**.
5. Giải thích sự khác nhau giữa **envelope sender/recipient** và các trường **From, To, Cc, Bcc, Reply-To, Subject** trong nội dung email.
6. Thiết kế **recipient authorization**, sender identity, danh sách đích, template, attachment và chính sách gửi email cho ứng dụng nhiều tenant.
7. Áp dụng kiểm tra CR/LF/control characters đúng nơi, xử lý Unicode/SMTPUTF8, canonicalization, độ dài, giới hạn số người nhận và lỗi nhà cung cấp.
8. Hiểu vai trò và giới hạn của **STARTTLS, SMTP AUTH, SPF, DKIM, DMARC, anti-relay policy**: chúng không thay thế code/data separation.
9. Viết unit/integration tests với **SMTP server giả được cấp phép** để chứng minh input không tạo thêm lệnh, thêm người nhận hay thay đổi header ngoài ý định.
10. Lập checklist kiểm tra dữ liệu từ API → queue → template/MIME → SMTP library → relay → log/CSV export, bao gồm nguồn gián tiếp và resource limits.

## 1. SMTP command injection là gì?

**SMTP** (*Simple Mail Transfer Protocol*) là giao thức dùng để chuyển thư giữa các hệ thống email và để client nộp thư tới mail submission service. Giao thức này dựa trên **các lệnh và phản hồi có cú pháp cụ thể**. Trong một phiên SMTP thông thường, client giới thiệu bản thân, xác định địa chỉ người gửi ở tầng envelope, chỉ định người nhận, rồi truyền nội dung thông điệp.

**SMTP command injection** xảy ra khi **dữ liệu không tin cậy** — ví dụ chuỗi địa chỉ người nhận, tên người gửi, tham số cấu hình, nội dung import — được ghép trực tiếp vào **SMTP command source**. Dấu phân cách hoặc cú pháp trong dữ liệu có thể bị diễn giải thành **lệnh SMTP mới hoặc tham số mới**, vượt ý định ứng dụng.

Ví dụ về ý định hợp lệ:

```text
Gửi một email xác nhận tới contact đã được xác minh:
  recipient = alice@example.test
  sender = notice@app.example.test
  subject = "Đơn hàng của bạn"
  body = "Đơn hàng đã được tạo."
```

Ý định **không phải** cho HTTP client quyền tự tạo:

```text
MAIL FROM:<...>
RCPT TO:<...>
DATA
...
```

Nội dung của một request HTTP, bản ghi database hoặc webhook chỉ nên là **giá trị nghiệp vụ**. Nó không được tự quyết định thứ tự, số lượng hay nội dung của các **SMTP commands** được gửi trên kết nối.

> Nguyên tắc của bài: **Không biến input thành SMTP command text.** Sử dụng mail API có cấu trúc, kiểm soát envelope ở server và để thư viện chuẩn xử lý framing, escaping, MIME và giao thức.

## 2. Phiên SMTP: những lệnh nào có cấu trúc?

Đoạn dưới đây là **phiên trao đổi minh họa** với địa chỉ thuộc miền `example.test`, không phải hướng dẫn kết nối tới một hệ thống thật:

```text
S: 220 mail.example.test ESMTP
C: EHLO app.example.test
S: 250-mail.example.test
S: 250 SIZE 10485760
C: MAIL FROM:<notice@app.example.test>
S: 250 Sender OK
C: RCPT TO:<alice@example.test>
S: 250 Recipient OK
C: DATA
S: 354 End data with <CRLF>.<CRLF>
C: From: Notice <notice@app.example.test>
C: To: alice@example.test
C: Subject: Thông báo
C:
C: Nội dung thông điệp.
C: .
S: 250 Queued
C: QUIT
S: 221 Bye
```

Các tiền tố `C:` và `S:` chỉ để giải thích vai trò client/server; chúng **không phải một phần của các dòng trên wire**. Trong SMTP truyền thống, command và response lines được kết thúc bằng **CRLF**. Dữ liệu sau `DATA` có framing riêng và kết thúc bằng một dòng chứa dấu chấm duy nhất theo quy tắc giao thức.

Các phần chính:

| Thành phần | Vai trò | Có nên cho HTTP user viết trực tiếp? |
| --- | --- | --- |
| `EHLO` | Client giới thiệu và thương lượng ESMTP extensions | Không; do SMTP library/config quyết định |
| `MAIL FROM:<address>` | **Envelope sender** cho vận chuyển và phản hồi lỗi | Không; chọn theo sender identity đã cấp quyền |
| `RCPT TO:<address>` | **Envelope recipient** nhận thư | Không; chỉ định từ danh sách đích đã xác minh/quyền |
| `DATA` | Bắt đầu truyền nội dung message | Không; do thư viện quản lý |
| SMTP message headers | `From`, `To`, `Subject`, `Date`… | Dùng MIME/header API có kiểu |
| Message body | Nội dung text/HTML/attachment | Dữ liệu, không phải command source |
| `QUIT` | Đóng phiên bình thường | Do thư viện quản lý |

**Hai lớp phải tách biệt:** SMTP **envelope** để vận chuyển không giống với phần **email message headers** mà người dùng thường thấy. Một kẻ tấn công thay được `Subject` không tự động thay được `RCPT TO`; điều đó chỉ xảy ra nếu ứng dụng mắc lỗi ở ranh giới khác, hoặc bản thân mail service cố ý ánh xạ trường này không an toàn.

## 3. CRLF tạo ranh giới dòng lệnh trong SMTP

Trong các trao đổi SMTP dạng text:

- **CR** là byte `0x0D`, thường biểu diễn trong chuỗi lập trình bằng `\r`.
- **LF** là byte `0x0A`, thường biểu diễn bằng `\n`.
- **CRLF** là cặp `\r\n`, được dùng để kết thúc một dòng lệnh hoặc một dòng dữ liệu theo quy tắc của SMTP.

Một dòng command hợp lệ về hình thức:

```text
RCPT TO:<alice@example.test>\r\n
```

Trong ví dụ này, `\r\n` là ký hiệu để giải thích **các byte phân cách**, không phải hai ký tự `\` và `r` trên wire.

Rủi ro xuất hiện khi ứng dụng làm:

```python
# KHÔNG AN TOÀN: tự tạo wire command bằng raw string.
recipient = request_json["recipient"]
smtp_socket.sendall(
    ("RCPT TO:<" + recipient + ">\r\n").encode("utf-8")
)
```

Nếu `recipient` có thể chứa CRLF hoặc nội dung sau CRLF, server có thể hiểu **nhiều dòng lệnh** thay vì một địa chỉ. Đây là lỗi **đưa dữ liệu vào vị trí cú pháp command**.

Với HTTP response headers, CRLF có thể dẫn tới **HTTP response splitting**. Với SMTP, sink là **giao thức SMTP**. Dù cùng ký tự xuống dòng, cơ chế, quyền và biện pháp kiểm soát cần được xem theo từng protocol.

## 4. Anti-pattern: một trường recipient bị dùng để viết raw commands

Giả sử chức năng hỗ trợ chỉ gửi một người nhận, nhưng backend tự dựng lệnh:

```python
# Ví dụ SAI, chỉ phục vụ nhận diện injection sink.
def unsafe_rcpt_command(email_from_client: str) -> bytes:
    return ("RCPT TO:<" + email_from_client + ">\r\n").encode("utf-8")
```

Một dữ liệu thử nghiệm với địa chỉ giả có thể mang cấu trúc sau:

```text
alice@example.test>\r\nNOOP\r\nRCPT TO:<bob@example.test
```

Khi chuỗi được nối vào command ở trên, nội dung có thể bị phân tách thành:

```text
RCPT TO:<alice@example.test>
NOOP
RCPT TO:<bob@example.test>
```

Trong ví dụ, `NOOP` là một lệnh SMTP vô hại để quan sát **việc xuất hiện dòng lệnh ngoài dự kiến**; phần cuối minh họa nguy cơ thêm recipient khác. Việc server thực sự chấp nhận recipient hay không còn phụ thuộc trạng thái phiên, kiểm tra địa chỉ, relay policy và quyền người gửi. Không kết luận cứ thấy chuỗi này là đã gửi được thư cho người nhận khác.

**Bài học bảo mật không nằm ở một “payload thần kỳ”:** nếu client có thể khiến raw SMTP serializer gửi **lệnh mà business logic không cấp quyền**, ranh giới dữ liệu/cú pháp đã bị phá.

Điểm sửa đúng là **bỏ cơ chế nối raw command string** và dùng client SMTP/MIME API hỗ trợ danh sách recipient riêng biệt. Chỉ strip `\r` hoặc `\n` từ chuỗi rồi vẫn tự tạo SMTP session là giải pháp yếu: nó không xử lý các vấn đề về cú pháp địa chỉ, command parameters, trạng thái protocol và kiểm soát recipient.

## 5. SMTP command injection khác email header injection

Hai lỗi thường cùng được gọi là “email injection”, nhưng xảy ra ở **hai lớp khác nhau**.

### SMTP command injection

Dữ liệu không tin cậy đi vào **lệnh của phiên SMTP** như `MAIL FROM`, `RCPT TO` hoặc custom SMTP command/parameter. Một lỗi có thể ảnh hưởng số lệnh, thứ tự command, envelope sender/recipient hoặc transaction.

### Email header injection

Dữ liệu không tin cậy đi vào **phần header của nội dung email** như `Subject`, `From`, `Reply-To` hoặc `To`. Nếu app tự nối string thành message, xuống dòng có thể kết thúc header hiện tại và tạo header mới.

Ví dụ anti-pattern:

```python
# KHÔNG AN TOÀN: tự build raw RFC 5322 message headers.
message = (
    "From: notice@app.example.test\r\n"
    "To: alice@example.test\r\n"
    "Subject: " + user_subject + "\r\n"
    "\r\n"
    + user_body
)
```

Nếu `user_subject` có CRLF, header parser downstream có thể nhận nhiều header thay vì một Subject. Đó là **header injection** trong **message content**, không nhất thiết là SMTP command injection trong `RCPT TO`.

### Message body/content injection

Nội dung text hoặc HTML có thể chứa dữ liệu gây **phishing, HTML injection ở email client, link độc hại**, hoặc rủi ro parser khác. Nhưng newline bình thường trong body email **không phải injection**; thư viện phải giữ nội dung là dữ liệu trong `DATA` và xử lý MIME/dot-stuffing đúng.

| Nguồn | Sink sai | Loại lỗi | Biện pháp chủ đạo |
| --- | --- | --- | --- |
| `recipient` | Raw `RCPT TO:<...>` string | SMTP command injection | SMTP library + envelope recipients được kiểm soát |
| `sender` | Raw `MAIL FROM:<...>` string | SMTP command injection / sender misuse | Sender identity registry, library |
| `subject` | Raw `Subject: ...\r\n` string | Email header injection | Typed header/MIME API, reject control chars |
| `replyTo` | Raw `Reply-To: ...` string | Header injection | Address parser + authorized sender policy |
| `body` | Raw SMTP `DATA` assembly | DATA termination/framing nếu làm sai | MIME API + dot-stuffing do library |
| `html` | Raw HTML fragment trong mail | HTML/content injection, phishing | Template/HTML sanitizer/URL policy theo use case |
| SMTP transaction log | String log nối CRLF | Log forging | Structured logging, control-char handling |
| CSV export của sự kiện | CSV cell từ user trở thành formula | CSV formula injection | Spreadsheet-aware cell handling |

**Các công cụ phòng vệ không hoán đổi cho nhau.** HTML escaping không ngăn lệnh SMTP; SMTP AUTH không ngăn mail header injection; CSV quoting không làm recipient có quyền hơn.

## 6. Dataflow: từ HTTP API tới mail server

Một workflow gửi thông báo thường có nhiều lớp:

```mermaid
flowchart TD
    A["HTTP / webhook / queue / database"] --> B["Auth + schema + idempotency"]
    B --> C["Chọn recipient, sender theo quyền"]
    C --> D["Render trusted template + typed data"]
    D --> E["MIME/EmailMessage API"]
    E --> F["SMTP client library"]
    F --> G["Submission server / mail relay"]
    G --> H["Recipient mail server"]
    C --> I["Structured audit event"]
    I --> J["Log / dashboard / CSV export"]
```

Điểm cần kiểm tra ở **mỗi chặng**:

1. **HTTP:** Caller được phép gửi loại thông báo nào, cho ai?
2. **Message queue:** Payload có bị chỉnh sửa, retry hoặc replay không? Có giữ recipient ID đã được xác minh?
3. **Database:** Email address/sender alias là dữ liệu do ai cập nhật? Đã verify quyền không?
4. **Template:** Nội dung do ứng dụng kiểm soát hay user có thể sửa raw header/MIME?
5. **MIME construction:** Các field được set bằng API hay tự nối `Subject:` và `To:`?
6. **SMTP client:** Library có tự tạo `MAIL FROM`/`RCPT TO`/`DATA` không?
7. **Relay:** Có xác thực, hạn chế recipient domains, STARTTLS và relay policy phù hợp không?
8. **Logging/export:** Dữ liệu người gửi/tên khách hàng có thể forge log hoặc trở thành spreadsheet formula không?
9. **Authorization:** Một tenant có thể khiến service gửi thư thay danh tính tenant khác không?

Đây là một bài phòng chống **injection theo ngữ cảnh**: tại mỗi sink, loại ngôn ngữ và API an toàn khác nhau.

## 7. Nguyên tắc ưu tiên: không tự tạo SMTP wire format

Các anti-pattern cần loại:

```python
# Các ví dụ dưới đây đều không nên dùng với input không tin cậy.
sock.sendall(("MAIL FROM:<" + sender + ">\r\n").encode())
sock.sendall(("RCPT TO:<" + recipient + ">\r\n").encode())
sock.sendall(("Subject: " + subject + "\r\n").encode())
sock.sendall((body + "\r\n.\r\n").encode())
```

Việc tự thao tác socket buộc ứng dụng tự giải quyết:

- SMTP session state và thứ tự command/response.
- CRLF line framing, giới hạn dòng và encoding.
- Envelope address parsing, ESMTP extensions và SMTPUTF8.
- `DATA` termination, dot transparency và line ending normalization.
- MIME header folding/encoding, multipart boundaries, attachments.
- TLS, AUTH, connection pooling, timeouts, retry.
- Lỗi tạm thời/vĩnh viễn theo SMTP status codes.
- Khác biệt giữa client và mail transfer agents.
- Header, body và envelope recipients tách riêng.
- Behavior trong pipelining và qua SMTP relay.

**Hãy dùng thư viện giao thức/MIME đã được duy trì.** Tách phần business quyết định **ai/nhận gì** khỏi phần SMTP implementation quyết định **wire bytes phải thế nào**.

Nhưng cũng cần nhớ: một mail library có thể bảo vệ command formatting tốt mà **không biết recipient có thuộc tenant được phép hay không**. Đó là trách nhiệm của ứng dụng.

## 8. Envelope sender/recipient khác với các header người đọc thấy

Trong một email, có thể xuất hiện:

```text
SMTP envelope:
  MAIL FROM:<bounce@app.example.test>
  RCPT TO:<alice@example.test>

Message headers:
  From: Support <support@app.example.test>
  To: Alice <alice@example.test>
  Reply-To: help@app.example.test
  Subject: Hướng dẫn đơn hàng
```

**Envelope** quyết định nơi mail server gửi message và nơi xử lý một số loại delivery status. **Headers** nằm trong message, phục vụ hiển thị và một số quy tắc mail.

Một số điểm quan trọng:

- `RCPT TO` là danh sách recipient ở tầng SMTP. Nó **không mặc nhiên bằng** chuỗi hiển thị trong `To` hoặc `Cc`.
- `Bcc` có thể ảnh hưởng envelope recipients trong một mail API, nhưng header `Bcc` thường không được để lộ trong thư gửi tới recipients. Behavior tùy library và flow; cần test.
- `MAIL FROM` (envelope sender) có thể khác `From` header, chẳng hạn dành cho bounce handling.
- `Reply-To` chỉ định nơi người đọc có thể gửi thư trả lời; nó **không tự điều khiển SMTP RCPT TO** khi thư gốc được gửi.
- Một client library có thể tự suy envelope recipients từ `To/Cc/Bcc` nếu caller không chỉ định; vì vậy input ở các header này vẫn có thể gián tiếp ảnh hưởng **người nhận thực tế** qua API.
- Chỉ phân quyền trên header hiển thị là sai. Kiểm tra **danh sách địa chỉ mà SMTP library thực sự gửi**.

**Nguyên tắc:** business service chỉ tạo **một danh sách recipient có quyền và được xác minh**, rồi truyền rõ ràng tới mail API, thay vì nhận chuỗi `toRaw`, `ccRaw`, `bccRaw` từ client.

## 9. Recipient authorization: từ contact ID tới địa chỉ đã xác minh

Một API thông báo thường **không cần nhận email address tự do**. Thay vì:

```json
{
  "recipientEmail": "somebody@anywhere.example",
  "subject": "Đã cập nhật",
  "body": "..."
}
```

hãy nhận định danh recipient đã thuộc phạm vi tài khoản:

```json
{
  "recipientContactId": "contact_107",
  "templateId": "order-status",
  "orderId": "ord_204"
}
```

Service làm việc:

1. Authenticate caller và xác định tenant từ trusted authentication context.
2. Authorize caller có quyền **gửi thông báo** cho order/contact tương ứng.
3. Đọc `contact_107` bằng truy vấn **tenant-scoped**; không tự tin ID có trong database là hợp quyền.
4. Sử dụng email đã được kiểm tra cú pháp, xác minh sở hữu/consent theo nghiệp vụ và trạng thái liên hệ.
5. Chọn sender identity từ registry mà tenant được phép sử dụng.
6. Chỉ render template được phê duyệt, với DTO đã phân quyền.
7. Dựng **envelope recipients** bằng danh sách có cấu trúc; kiểm tra không có recipient ngoài danh sách.
8. Áp recipient count, message size và rate quota.
9. Gửi qua thư viện SMTP đã cập nhật và audit kết quả.

Nếu sản phẩm có tính năng **“mời bằng email mới”**, có thể cần nhập địa chỉ tự do, nhưng phải có policy riêng cho loại lời mời, verification, abuse controls, giới hạn người nhận và quyền sử dụng tính năng. Không dùng một service gửi email quyền cao làm open relay ứng dụng.

## 10. Python: EmailMessage và smtplib thay raw SMTP strings

Python cung cấp `email.message.EmailMessage` để dựng MIME message và `smtplib` để giao tiếp với SMTP server. Code minh họa:

```python
import re
import ssl
import smtplib
from email.message import EmailMessage

SENDER = "notice@app.example.test"
CONTROL = re.compile(r"[\x00-\x1f\x7f]")

def require_subject(value: str) -> str:
    if not isinstance(value, str) or not (1 <= len(value) <= 180):
        raise ValueError("Subject sai kiểu/độ dài")
    if CONTROL.search(value):
        raise ValueError("Subject chứa control characters")
    return value

def require_text_body(value: str) -> str:
    if not isinstance(value, str) or len(value.encode("utf-8")) > 100_000:
        raise ValueError("Body không hợp lệ hoặc quá lớn")
    return value

def build_notice(recipient_email: str, subject: str, body: str):
    # recipient_email phải đến từ directory đã xác minh và phân quyền.
    msg = EmailMessage()
    msg["From"] = SENDER
    msg["To"] = recipient_email
    msg["Subject"] = require_subject(subject)
    msg.set_content(require_text_body(body), charset="utf-8")
    return msg

def submit_notice(message: EmailMessage, recipient_email: str):
    # SMTP_HOST/SMTP_USER/SMTP_PASSWORD là cấu hình/secret đáng tin.
    # Không lấy SMTP host, credentials hoặc recipient từ raw request.
    with smtplib.SMTP(SMTP_HOST, 587, timeout=10) as smtp:
        smtp.ehlo()
        smtp.starttls(context=ssl.create_default_context())
        smtp.ehlo()
        smtp.login(SMTP_USER, SMTP_PASSWORD)
        smtp.send_message(
            message,
            from_addr=SENDER,
            to_addrs=[recipient_email],
        )
```

Đây là ví dụ **thiết kế lớp mail adapter**, không phải module chạy ngay: các biến `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD` được cấp từ hệ thống cấu hình/secret đáng tin; caller phải thực hiện **recipient authorization và address validation** trước khi gọi `build_notice`/`submit_notice`.

**Điểm bảo vệ của API:**

- `EmailMessage` quản lý trường header/MIME thay cho nối raw `Subject: ...\r\n`.
- `set_content` xác định **body là dữ liệu**, và thư viện xử lý encoding/MIME.
- `send_message` sử dụng SMTP protocol implementation của `smtplib`, không cần caller viết `MAIL FROM`, `RCPT TO` hoặc `DATA`.
- `from_addr` và `to_addrs` làm rõ envelope sender/recipients; business không chỉ dựa vào header `To`.
- `require_subject` chủ động từ chối control characters ở **header-value contract**; newline bình thường trong body lại được phép.
- Kênh STARTTLS và SMTP AUTH là một lớp vận chuyển/xác thực **độc lập** với injection.

**Giới hạn:** Không tự suy luận rằng đưa một chuỗi email bất kỳ vào `EmailMessage["To"]` là đủ để kiểm tra cú pháp, quyền, verification và policy. Sử dụng email address parser và kiểm tra nguồn dữ liệu tương ứng, hoặc tốt nhất lấy email từ verified contact registry.

### Vì sao không chỉ gọi smtplib.sendmail() với message tự ghép?

Một số phiên bản code:

```python
# CHƯA ĐỦ: thư vẫn được tự ghép header và body bằng input raw.
raw_message = "Subject: " + subject + "\r\n\r\n" + body
smtp.sendmail(sender, recipient, raw_message)
```

Việc dùng `sendmail` có thể giúp quản lý một phần SMTP envelope, nhưng **không tự sửa lỗi email header injection** nếu `raw_message` đã được dựng sai từ dữ liệu. Cần kết hợp **MIME construction API** và SMTP library.

## 11. Node.js: Nodemailer với envelope từ dữ liệu có quyền

Với Node.js, một adapter nên dùng mail library có kiểu thay vì `net.Socket.write` và các dòng SMTP tự nối:

```javascript
import nodemailer from "nodemailer";

const transport = nodemailer.createTransport({
  host: process.env.SMTP_HOST,   // Config của deployment, không từ request.
  port: 587,
  secure: false,
  requireTLS: true,
  auth: {
    user: process.env.SMTP_USER,
    pass: process.env.SMTP_PASSWORD,
  },
});

const SENDER = "notice@app.example.test";

function requireSubject(input) {
  if (typeof input !== "string" ||
      input.length < 1 || input.length > 180 ||
      /[\x00-\x1F\x7F]/.test(input)) {
    throw new TypeError("Subject không hợp lệ");
  }
  return input;
}

async function sendAuthorizedNotice(principal, contactId, subject, body) {
  const contact = await findAuthorizedVerifiedContact(principal, contactId);
  if (!contact) throw new Error("Contact không có quyền hoặc chưa xác minh");

  await transport.sendMail({
    from: { name: "Thông báo", address: SENDER },
    to: [{ address: contact.email }],
    subject: requireSubject(subject),
    text: validateTextBody(body),
    envelope: {
      from: SENDER,
      to: [contact.email],
    },
  });
}
```

Ở đây `findAuthorizedVerifiedContact` và `validateTextBody` là **hàm nghiệp vụ cần triển khai**, không phải hàm built-in của Nodemailer. Ví dụ chủ ý tập trung vào ranh giới: recipient được lấy từ nguồn đã phân quyền, sender cố định, subject/body đi vào trường của mail library và envelope được chỉ định rõ.

**Đừng để dữ liệu của client điều khiển cấu hình transport** như `host`, `port`, `auth`, `tls` hay arbitrary plugin/options. Nếu API nhận recipient email tự do cho một use case hợp lệ, cần thêm validation, verification và rate limiting tương ứng.

Đối với thư viện bất kỳ, phải xem **phiên bản đang dùng** xử lý Unicode, header folding, CRLF và envelope như thế nào; không có thư viện nào thay được **recipient authorization**.

## 12. Java: Jakarta Mail dùng MimeMessage thay text protocol

Trong Java, nguyên tắc tương tự: giữ dữ liệu trong **MIME field APIs** và để library vận hành phiên SMTP.

```java
import jakarta.mail.Message;
import jakarta.mail.Session;
import jakarta.mail.Transport;
import jakarta.mail.internet.InternetAddress;
import jakarta.mail.internet.MimeMessage;
import java.nio.charset.StandardCharsets;

public final class MailAdapter {
    private static final String SENDER = "notice@app.example.test";

    public static void submit(
        Session session,
        String verifiedRecipient,
        String validatedSubject,
        String validatedBody
    ) throws Exception {
        // verifiedRecipient phải được xác minh/authorize trước khi gọi.
        MimeMessage msg = new MimeMessage(session);
        msg.setFrom(new InternetAddress(SENDER));
        msg.setRecipients(
            Message.RecipientType.TO,
            new InternetAddress[] { new InternetAddress(verifiedRecipient, true) }
        );
        msg.setSubject(validatedSubject, StandardCharsets.UTF_8.name());
        msg.setText(validatedBody, StandardCharsets.UTF_8.name());

        // Transport là adapter SMTP; không tự nối RCPT/MAIL/DATA strings.
        Transport.send(msg);
    }
}
```

**Đoạn mã minh họa** dựa vào phiên bản Jakarta Mail/SMTP provider thích hợp; `Session` được tạo từ config server đáng tin với TLS/Auth/timeout policy. Không truyền arbitrary recipients, raw headers hoặc arbitrary SMTP properties từ HTTP request.

Những điều code vẫn cần ở lớp trên:

- Kiểm tra subject là một dòng có độ dài cho phép, không có CR/LF/control characters.
- Body có giới hạn kích thước và không dùng làm nguồn script/template raw khi render.
- Recipient ID/verified email được xác minh đúng tenant và quyền.
- Sender identity được phép sử dụng trong hệ thống mail và domain.
- Errors được phân loại để retry phù hợp; không gửi lặp vô hạn.
- Nếu cần explicit envelope khác header recipients, dùng API/provider configuration đã được review, không cố thêm header giả để đổi `RCPT TO`.

Việc `InternetAddress(..., true)` kiểm tra một phần cú pháp địa chỉ **không thay kiểm tra quyền sở hữu, consent hoặc chuẩn hóa email theo chính sách**.

## 13. Subject và các header text: từ chối control characters ở đầu vào

Các trường header như `Subject`, `From` display name, `Reply-To` hoặc custom headers không phải là nơi để nhận **raw line breaks** từ client.

Một validation nhỏ:

```python
import re

HEADER_CTL = re.compile(r"[\x00-\x1f\x7f]")

def single_line_header_text(value: str, max_length: int = 180) -> str:
    if not isinstance(value, str):
        raise TypeError("Header text phải là string")
    if not (1 <= len(value) <= max_length):
        raise ValueError("Header text ngoài giới hạn")
    if HEADER_CTL.search(value):
        raise ValueError("Header text có control character")
    return value
```

**Lưu ý:** Regex trên là **validator cho một trường text rất hẹp**, không phải sanitizer mọi email address, header, MIME hoặc SMTP command. Nó có chủ đích từ chối cả tab và các control characters trong Subject do ứng dụng tạo, dù một số định dạng header/protocol có quy định riêng cho folding whitespace.

Khi một subject chứa tiếng Việt hoặc ngôn ngữ khác, thư viện MIME có thể cần encode/fold theo tiêu chuẩn phù hợp. **Không tự “chuyển Unicode thành ASCII” bằng cắt bỏ ký tự** hoặc tự nối encoded-word headers; hãy sử dụng API chuyên dụng.

### Tại sao không chỉ replace ký tự xuống dòng?

```python
# KHÔNG NÊN coi đây là cách chữa toàn bộ email injection.
cleaned = raw_subject.replace("\r", "").replace("\n", "")
```

Thay vì lặng lẽ sửa chuỗi rồi gửi, **từ chối** dữ liệu sai hợp đồng giúp phát hiện lỗi client, không che đậy ý đồ hoặc hành vi của những tầng decode/normalize sau đó. Và dù đã bỏ CR/LF trong `Subject`, ứng dụng vẫn có thể mắc lỗi nếu tự dựng `RCPT TO` từ một field khác.

Đối với rich-text editor, cho phép body nhiều dòng; **không áp `single_line_header_text` lên toàn bộ email body**.

## 14. Email address có cú pháp riêng, không phải string thay thế tùy ý

Một email address có thể chứa **local part**, **domain**, một số dạng quoted form theo chuẩn và các khác biệt hỗ trợ SMTPUTF8/IDN. Tên hiển thị trong `To` header còn có quy tắc khác với **SMTP envelope address**.

Vì vậy:

- Không tự nhận `"Name <email>"` rồi đưa nguyên chuỗi vào `RCPT TO:<...>`.
- Không coi việc tìm thấy dấu `@` là đủ xác minh địa chỉ.
- Không dùng một regex email đơn giản làm “parser SMTP command”.
- Không giải mã percent-encoding nhiều lần rồi ghép lại command.
- Không tự nối display name, comment hoặc encoded-word vào envelope.
- Không dùng `from` lấy từ request làm sender identity quyền cao nếu tenant không sở hữu sender domain.
- Không dựa vào kiểm tra ký tự để chứng minh người nhận đã consent hoặc có quan hệ với caller.

Ưu tiên **contact ID → verified email record → parser/serializer của library**. Nếu sản phẩm cần hỗ trợ địa chỉ Unicode, xác định chính xác SMTPUTF8 capability của mail submission server và các MTA liên quan, và đặt fallback/reject behavior rõ ràng.

### Hai khái niệm chuẩn hóa cần tách

**Normalization ở biên ứng dụng** có thể bao gồm Unicode normalization, IDNA cho domain hoặc canonical representation do thư viện quản lý. Nhưng email local part có thể phân biệt chữ hoa/thường theo đặc tính hệ thống đích; không được tự áp mọi chuẩn hóa URL/domain lên local part.

**Validation** đảm bảo địa chỉ phù hợp hợp đồng hiện tại. **Verification** xác định địa chỉ đã được người nhận sở hữu/cho phép dùng trong nghiệp vụ. **Authorization** xác định caller được phép gửi loại thư này tới recipient đó. Ba lớp này **khác nhau**.

## 15. MIME body, newlines và dot-stuffing

Sau `DATA`, SMTP dùng framing để xác định kết thúc nội dung message. Trong mô hình truyền thống, dòng chỉ chứa dấu chấm `.` là **end-of-data marker**. Để truyền một dòng dữ liệu **bắt đầu bằng dấu chấm**, client thực hiện **dot-stuffing**: thêm dấu chấm ở đầu dòng tương ứng; server xử lý theo quy tắc transparency.

Ví dụ nội dung người dùng muốn gửi:

```text
Xin chào.
.Đây là dòng bắt đầu bằng dấu chấm.
Kết thúc.
```

Đó là **body data hợp lệ**. Ứng dụng không nên “cấm ký tự chấm” chỉ vì SMTP có một dấu chấm đặc biệt trong framing.

Thay vào đó, để **SMTP/MIME library**:

- Chuẩn hóa line endings theo giao thức khi cần.
- Thực hiện dot transparency khi sử dụng `DATA`.
- Tạo boundary cho multipart messages.
- Encode nội dung `text/plain` hoặc `text/html` đúng loại.
- Gửi attachments theo MIME transfer encoding thích hợp.
- Xử lý protocol responses và continuation nếu server hỗ trợ extensions.

Nếu tự viết:

```python
# RỦI RO: tự ghép DATA framing từ body của user.
socket.sendall((body + "\r\n.\r\n").encode("utf-8"))
```

thì không chỉ có nguy cơ kết thúc message không như dự kiến; ứng dụng còn chưa xử lý đúng dot-stuffing, line encoding, chuyển đổi Unicode, MIME và giới hạn dòng. Không dùng cách này làm mail sender.

### Newline trong body khác newline trong header

Một trường `Subject` có newline là đầu vào không hợp lệ theo contract của ứng dụng. Một trường `body` có nhiều newline là **nhu cầu bình thường**; nó chỉ phải được **đặt đúng trong MIME body** với framing do thư viện quản lý.

**Không sử dụng “remove all CRLF” như giải pháp chung** cho cả message: bạn sẽ phá nội dung hợp lệ mà vẫn có thể bỏ sót nguồn injection trong recipient hoặc header.

## 16. SMTP smuggling và sự khác biệt giữa các tầng relay

**SMTP smuggling** là một nhóm vấn đề liên quan đến **cách các SMTP client, relay và server diễn giải khác nhau ranh giới thông điệp hoặc kết thúc DATA**, thường gắn với cách xử lý line endings/terminators không nhất quán. Đây là vấn đề **liên quan nhưng không đồng nhất** với anti-pattern ứng dụng ghép raw `RCPT TO`.

Một mô hình đơn giản:

```mermaid
flowchart LR
    A["Application SMTP client"] --> B["Submission MTA"]
    B --> C["Relay / gateway"]
    C --> D["Recipient MTA"]
    E["Đường phân tích DATA/CRLF khác nhau"] --> B
    E --> C
```

Các điểm cần hiểu:

1. Ứng dụng dùng thư viện SMTP có thể ngăn **raw command injection tại tầng application**, nhưng relay trung gian vẫn cần **parser và implementation an toàn**.
2. Nếu hai MTA không thống nhất đâu là **message boundary**, một luồng byte có thể bị hiểu khác nhau sau relay.
3. **Dot-stuffing** và strict handling of `CRLF.<CRLF>` theo giao thức là quan trọng. Tuy nhiên, một sender ứng dụng không nên tự sửa bằng cách thay thế tùy ý các byte trong message.
4. Patching mail software và cấu hình **strict SMTP protocol parsing/normalization** là phần việc của mail infrastructure.
5. Security test nên dùng **SMTP server giả và test MTA lab**, không gửi chuỗi thử nghiệm đến mail server bên ngoài không được phép.
6. Đánh giá riêng các relay hop, SMTP extensions và behavior thực tế; không tuyên bố mọi hệ thống SMTP đều có cùng lỗ hổng.

**Phạm vi bài:** ranh giới data → SMTP commands ở application và các kiểm soát liên quan đến transport. Chi tiết kiểm tra smuggling giữa MTA là chuyên đề khác và không thay giải pháp **không tự ghép raw protocol commands**.

## 17. ESMTP extensions và PIPELINING: thư viện phải kiểm soát trạng thái

ESMTP mở rộng SMTP với các capabilities được server quảng bá sau `EHLO`, chẳng hạn:

- `SIZE`: giới hạn kích thước message theo server.
- `PIPELINING`: cho phép client gửi một số command theo chuỗi mà không chờ từng response, theo quy định extension.
- `STARTTLS`: nâng cấp kết nối lên TLS khi được hỗ trợ và policy yêu cầu.
- `AUTH`: xác thực client với submission server.
- `SMTPUTF8`: hỗ trợ các trường hợp địa chỉ và nội dung liên quan non-ASCII theo extension.
- `8BITMIME`: hỗ trợ truyền một số dạng nội dung 8-bit theo quy tắc.
- `CHUNKING/BDAT`: cơ chế chuyển message content khác `DATA` khi được hỗ trợ.

**Injection boundary không biến mất khi có PIPELINING.** Command separator và trạng thái phiên vẫn là **ngữ pháp protocol**. Việc cho input tự quyết định command text càng khó kiểm soát khi client phải ghép nhiều command và xử lý responses theo thứ tự.

Với `BDAT`, framing phụ thuộc chunk sizes chứ không giống DATA dot termination; đừng áp dụng một bộ nối chuỗi hoặc “escape SMTP” chung cho cả hai chế độ. Hãy dùng client library tuân thủ extension thực tế.

Với SMTPUTF8, không giả định mọi relay đều hỗ trợ hoặc raw Unicode có thể được chèn tùy ý vào command line. Mail library cần quyết định cách encode/header address và cách xử lý khi server không quảng bá extension.

## 18. STARTTLS, AUTH và anti-relay policy không chữa injection

Một hệ thống gửi thư an toàn còn cần:

- **TLS/STARTTLS hoặc implicit TLS** theo deployment policy, xác minh certificate và hostname.
- **SMTP AUTH** hoặc một cơ chế xác thực service-to-relay phù hợp.
- Secret được lưu trong **secret manager**, không hardcode hoặc log.
- Relay chỉ cho các identity được phép gửi, hạn chế sender/recipient domains và lượng thư.
- Outbound network từ service chỉ đến SMTP submission host đã cấu hình.
- Logging và giám sát từ chối lạm dụng, bounce/spam và reputation.
- SPF/DKIM/DMARC và sender domain alignment cho email authentication/reputation theo nhu cầu.

Nhưng các lớp này **không thay thế code/data separation**.

| Cơ chế | Nó bảo vệ chủ yếu | Điều nó không tự ngăn |
| --- | --- | --- |
| STARTTLS/TLS | Bảo mật kênh truyền tới SMTP peer | Application dựng command từ input độc hại |
| SMTP AUTH | Xác thực mail sender/client với relay | Caller trong app gửi tới recipient ngoài quyền |
| Relay policy | Giới hạn hành vi gửi của mail account | Header injection trong message được phép gửi |
| SPF/DKIM/DMARC | Xác thực/đánh giá danh tính domain ở luồng mail | Nội dung nguy hiểm do app tự gửi |
| MIME API | Cấu trúc message/header/body | Authorization, consent, business abuse |
| SMTP library | Protocol command framing và trạng thái | Recipient/sender được chọn sai |
| Rate limits | Giới hạn số thư và tần suất | Một thư đơn lẻ gửi nhầm dữ liệu mật |

**TLS bảo vệ đường truyền, không chứng minh ý định nghiệp vụ của các lệnh được gửi.**

## 19. Sender identity, Reply-To và domain alignment

Ứng dụng multi-tenant có thể gửi thư bằng nhiều brand/domain. Nếu tenant A được phép tùy chỉnh “From name” hoặc “Reply-To”, không có nghĩa tenant A được quyền:

- Dùng địa chỉ `admin@tenant-b.example.test` làm `From`.
- Chọn envelope sender thuộc domain của tổ chức khác.
- Bỏ qua domain verification hoặc sender policy.
- Đặt custom headers ảnh hưởng bounce/reply routing trái ý định.
- Cấu hình SMTP credential hoặc relay host toàn hệ thống.
- Điều khiển `Bcc` hoặc recipient list ngoài những người nhận được cấp quyền.

Thiết kế nên có **sender registry**:

```text
senderIdentityId -> verified domain/account
                 -> allowed tenant(s)
                 -> approved From display/address
                 -> envelope bounce address policy
                 -> allowed Reply-To pattern
```

Khi gửi thư, service chọn sender theo `senderIdentityId` đã phân quyền. Không nhận nguyên raw string `MAIL FROM` hoặc `From:` từ request.

Đối với Reply-To, nếu nghiệp vụ cần một địa chỉ ngoài hệ thống, có thể thiết kế quy trình verify/allowlist riêng. **Tính hợp lệ của email address không chứng minh người dùng có quyền sử dụng địa chỉ đó**.

## 20. Email HTML và template: lớp diễn giải khác ngoài SMTP

Một email thông báo có thể được dựng từ template HTML. Ví dụ:

```html
<p>Xin chào {{ customer_name }}</p>
<p>Đơn hàng của bạn đã được tạo.</p>
```

Ở đây:

- Template source phải do app quản lý hoặc được phê duyệt.
- `customer_name` là **dữ liệu**; truyền qua context, không ghép thành template source.
- HTML output encoding/sanitization xử lý **HTML/URL context**, không phải SMTP commands.
- MIME library dùng `text/html` part cho nội dung HTML; không tự gắn raw HTML vào các trường `Subject` hoặc `RCPT TO`.
- Link trong email cần URL policy/asset ownership, đặc biệt với các hành động nhạy cảm.
- Mail client có thể render HTML/CSS khác browser. Không giả định một nội dung an toàn ở browser tự an toàn trong email/PDF/report.

**Nguy cơ tầng sau:** Nếu `customer_name` được đưa vào HTML bằng raw string, có thể sinh HTML injection trong email; nếu được đưa vào Subject bằng raw header assembly, có thể sinh header injection; nếu được đưa vào SMTP command, có thể sinh command injection. Cùng một dữ liệu, ba sink khác nhau cần ba cơ chế bảo vệ khác nhau.

## 21. Attachments, filename và MIME boundaries

Ứng dụng có thể gửi PDF hóa đơn, CSV export hoặc tệp đính kèm khác. Đối với SMTP command injection, attachments thường chỉ là **message data**, nhưng nếu code tự dựng MIME bằng chuỗi thì filename, content type hoặc boundary có thể ảnh hưởng cấu trúc message.

Tránh:

```python
# KHÔNG AN TOÀN: tự nối header và MIME boundary từ input.
raw_part = (
    "Content-Disposition: attachment; filename=\"" +
    untrusted_filename + "\"\r\n\r\n" + attachment_body
)
```

Ưu tiên:

- Dùng MIME API chuyên dụng cho `add_attachment` hoặc tương đương.
- Filename là **metadata đã giới hạn độ dài/ký tự** theo policy của ứng dụng.
- Không dùng tên file từ client làm path filesystem ngoài thư mục cho phép.
- Giới hạn file size, số attachments, loại nội dung và tổng kích thước message.
- Kiểm tra quyền đọc attachment trước khi gửi, đặc biệt với invoice/document thuộc tenant.
- Không tin chỉ `Content-Type` hay extension do client khai báo.
- Không gửi raw stack trace, token hoặc log vào attachment khi không có yêu cầu/quyền.
- Nếu xuất CSV, áp **CSV formula injection defense** ở quá trình tạo spreadsheet-facing content.

Một attachment được encode đúng MIME vẫn có thể chứa dữ liệu ngoài quyền; injection prevention và data authorization là hai lớp độc lập.

## 22. Vì sao log và CSV injection liên quan tới luồng gửi mail?

Chương này thuộc nhóm **Log và CSV injection** vì hệ thống gửi mail thường ghi lại các sự kiện rồi xuất chúng thành báo cáo. Dữ liệu từ request có thể chảy qua **nhiều sink nối tiếp**:

```mermaid
flowchart TD
    A["User display name / subject / recipient metadata"] --> B["Mail API"]
    A --> C["Audit logger"]
    C --> D["Log aggregation"]
    D --> E["CSV export"]
    E --> F["Spreadsheet app"]
    B --> G["SMTP relay"]
```

### Log forging

Nếu ứng dụng tự tạo log bằng nối chuỗi:

```python
# KHÔNG NÊN:
logger.info("mail sent: recipient=" + untrusted_recipient)
```

và log backend viết text lines, CR/LF trong input có thể làm người đọc hoặc log parser hiểu thành nhiều sự kiện. Dùng **structured logging**, escape/serialize control characters và không log raw message content. Tùy logging backend, structured API vẫn cần kiểm tra output encoder và log viewer.

Ví dụ:

```python
logger.info(
    "mail_submission",
    extra={
        "event": "mail.submit",
        "recipient_count": len(authorized_recipients),
        "template_id": template_id,
        "outcome": "accepted_for_delivery",
    },
)
```

Không in secret, full recipient list, message body hoặc token nếu không cần. Một số thông tin có thể được lưu trong audit storage riêng có ACL/retention phù hợp.

### CSV formula injection

Khi xuất audit events sang CSV để mở trong spreadsheet, một **cell** bắt đầu bằng ký tự mang nghĩa công thức như `=`, `+`, `-`, `@` (cùng các biến thể sau whitespace/normalization tùy spreadsheet) có thể được ứng dụng bảng tính **diễn giải như formula**.

CSV quoting chỉ đảm bảo phân tách cột/dòng; nó **không tự biến mọi cell thành text an toàn trong Excel/LibreOffice/Sheets**. Cần chính sách encoding/escaping theo loại spreadsheet và workflow, dùng cell types thật nếu xuất XLSX và test với chương trình đích.

**Điểm liên hệ:** Input đã được chấp nhận là body email **không tự được xem là dữ liệu log/CSV an toàn**. Mỗi chặng có **ngữ pháp và sink riêng**.

## 23. Sender, recipient và subject có thể qua nhiều tầng chuẩn hóa

Một request đi qua reverse proxy, framework, database và SMTP adapter có thể bị decode/normalize nhiều lần.

Ví dụ một input chứa percent-encoded newline:

```text
Raw HTTP query:           %0d%0a
Sau khi framework decode: CRLF
Nếu code encode lại:      %0d%0a (dạng string URL)
Sau một tầng khác decode: CRLF
```

Rủi ro xảy ra nếu ứng dụng validate **biểu diễn chưa phải giá trị thực** rồi đưa dữ liệu vào sink sau một bước decode khác.

Quy tắc:

1. Xác định **contract canonical** của API; tránh decode nhiều lần tùy ý.
2. Validate **giá trị thực dùng tại mail adapter**, không chỉ raw query text.
3. Không chấp nhận input dạng command fragment hoặc MIME fragment trong một field tên `recipient`, `subject`.
4. Đừng gọi HTML escaping là SMTP escaping.
5. Không tự chuyển newline của header thành whitespace rồi gửi nếu contract yêu cầu một dòng — ưu tiên reject.
6. Với text body, newline là data được thư viện quản lý; không cấm vô lý.
7. Nếu recipient lấy từ DB, phải truy dấu nguồn và kiểm tra/verify tại thời điểm sử dụng.
8. Pin/cập nhật SMTP library và test phiên bản hiện tại để tránh parser mismatches.

**Không có “escapeInjection()” duy nhất bảo vệ HTTP, SMTP, MIME, log và CSV.**

## 24. SMTP command injection qua queue hoặc database: second-order

Một trường dữ liệu có thể đi qua bước lưu hoàn toàn bình thường:

```text
Bước 1:
  User nhập recipient hoặc email alias.
  Backend dùng parameterized SQL để lưu.
  -> Không có SQL injection khi INSERT.

Bước 2:
  Background worker đọc email alias từ DB.
  Worker tạo raw "RCPT TO:<" + alias + ">\r\n".
  -> Giá trị trở thành SMTP command syntax ở bước gửi.
```

Đây là **second-order SMTP command injection**: input lúc đầu là data nhưng ở lần sử dụng sau được biến thành **cú pháp của một ngôn ngữ giao thức**.

Nguồn gián tiếp:

- Email address trong contact profile do tenant admin chỉnh.
- File CSV import danh sách khách hàng.
- Kết quả lookup từ CRM hoặc SaaS đối tác.
- Queue message được dịch vụ khác phát hành.
- Template metadata chứa `from`, `replyTo`, `bcc`, custom header.
- Campaign config trong database, lưu ở lần tạo trước.
- Mail job được retry từ dead-letter queue.
- Nội dung do automation/LLM tạo mà app chèn vào header hoặc recipient.

Không tin một giá trị chỉ vì nó **đến từ hệ thống nội bộ**. Quan trọng là **nguồn gốc quyền chỉnh sửa** và **vai trò của trường ở sink cuối**.

## 25. Gửi thư hàng loạt: tránh biến mail service thành open relay

Một mail service có thể được thiết kế đủ an toàn về SMTP framing nhưng bị lạm dụng để gửi spam/phishing nếu caller được chỉ định người nhận tùy ý.

Ví dụ API rủi ro:

```json
{
  "to": ["anyone1@example.test", "anyone2@example.test"],
  "from": "anyone@example.test",
  "subject": "Tùy ý",
  "body": "Tùy ý",
  "count": 100000
}
```

Nếu endpoint chỉ cần gửi biên nhận đơn hàng, request này không nên tồn tại. Với bulk mail được cho phép, cần hệ thống campaign/consent/deliverability riêng.

Các lớp kiểm soát:

- Xác thực service/user gọi API.
- Quyền `notifications.send` hoặc `campaigns.send` theo tenant.
- Recipient lookup/consent/verification và unsubscribe policy nếu có.
- Giới hạn recipients/message, messages/minute, size/day theo principal và tenant.
- Sender identity đã verify và domain alignment.
- Quota, billing và kiểm soát abuse.
- Idempotency key cho job và retry để tránh gửi trùng.
- Queue có phân quyền, TTL, dead-letter handling và audit.
- Blacklist/bounce suppression list chỉ là dữ liệu vận hành, không phải thay recipient authorization.
- Secret isolation, không cho user chọn relay host/credentials.
- Đánh giá content links/attachments theo policy.

**Ngăn SMTP command injection không tự ngăn business logic lạm dụng một thư viện gửi mail hợp lệ.**

## 26. Retry, timeout và kết quả gửi: không tự suy từ một SMTP status

SMTP response có các nhóm mã trạng thái. Trong vận hành, cần phân biệt mail relay **đã nhận thông điệp để xử lý tiếp** và người nhận **đã thực sự đọc/nhận thư**.

Ví dụ:

```text
250 Queued/Accepted
```

thường có nghĩa mail server đã **chấp nhận trách nhiệm xử lý/chuyển tiếp** ở giai đoạn đó; nó không đảm bảo thư đã tới inbox của recipient cuối.

Các tình huống:

| Tình huống | Nguy cơ nếu xử lý sai | Nguyên tắc |
| --- | --- | --- |
| Temporary SMTP error | Retry quá nhiều gây duplicate hoặc DoS | Backoff, bounded retries, idempotency |
| Permanent rejection | Retry vô hạn hoặc thử địa chỉ khác ngoài quyền | Fail closed, audit |
| Timeout sau gửi DATA | Không biết relay đã accept hay chưa | Thiết kế duplicate-safe, message ID/idempotency |
| Partial recipient acceptance | Một số RCPT được chấp nhận, số khác bị từ chối | Theo dõi kết quả theo recipient, không mở rộng quyền |
| TLS handshake failure | Tự động hạ cấp kênh ngoài policy | Không gửi không mã hóa nếu policy yêu cầu TLS |
| Library header validation error | Retry bằng raw SMTP string | **Không** bypass parser/library |
| Queue redelivery | Một job gửi nhiều lần | Stable job ID, deduplication |
| Relay changes | Command/response semantics đổi ở proxy | Integration test với provider/relay |

Không nên báo “email delivered” chỉ vì API `sendMail` hoặc SMTP relay trả thành công. Ghi đúng outcome như **accepted for delivery**, **rejected** hoặc **retry scheduled**.

## 27. Logging, telemetry và bảo vệ thông tin người nhận

Mail pipeline có thể chứa dữ liệu cá nhân và bí mật nghiệp vụ. Không mặc định ghi:

- Toàn bộ Subject, body HTML/text và attachments.
- Địa chỉ người nhận đầy đủ vào log công khai.
- Session token, reset-password link, one-time code.
- SMTP credentials, AUTH exchange, TLS keys.
- Raw SMTP transcripts có địa chỉ/secret.
- Stack traces chứa internal DNS/host và provider credentials.
- Payload queue trong hệ thống metrics không có ACL.

Một event audit tối thiểu:

```json
{
  "event": "mail.submit",
  "messageType": "order-receipt",
  "tenantId": "tenant-a",
  "recipientCount": 1,
  "senderIdentityId": "sender-01",
  "outcome": "accepted_for_delivery",
  "correlationId": "mail-job-104"
}
```

Các trường này cần được **server xác định**, không tin `tenantId`/`outcome` do client tự khai. Tài liệu audit phải có retention và quyền đọc phù hợp; khi cần tra cứu người nhận cụ thể, lưu metadata có kiểm soát trong storage chuyên dụng thay vì đưa email/raw body vào log chung.

Về vận hành, đo lường:

- Số rejected recipient/subject vì sai format/CTL.
- Tỷ lệ mail jobs thất bại theo provider/tenant.
- Invalid SMTP response hoặc protocol parse errors.
- Rate of retries, bounced messages, spam/abuse reports.
- Unexpected recipient counts hoặc sender identities.
- P95/P99 latency và message size.
- Bất thường trong version SMTP library/relay configuration.

Không coi mọi validation error là “injection đã thành công”; nó là **tín hiệu bị chặn** cần được phân loại và điều tra theo bối cảnh.

## 28. Ma trận kiểm thử SMTP command injection và các ranh giới liên quan

Chạy trong môi trường **được cấp phép** với SMTP fake server/mail sink. Dùng miền `example.test` và địa chỉ giả; tuyệt đối không dùng danh sách email thật hoặc relay production để thử command injection.

| Ca thử | Input hoặc điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Recipient đã verify | `alice@example.test` từ contact registry | Chỉ một `RCPT TO` được tạo bởi library |
| Recipient không có quyền | Contact thuộc tenant khác | Service từ chối trước khi gửi |
| Recipient sai kiểu | Object/list/null thay contact ID | Schema từ chối |
| Recipient chứa CR | Chuỗi có `\r` nếu flow cho nhập address | Reject, không thêm SMTP command |
| Recipient chứa LF | Chuỗi có `\n` | Reject |
| Recipient chứa CRLF | Một giá trị có nhiều dòng | Không phát sinh lệnh phụ |
| Encoded CRLF | `%0d%0a` qua HTTP layer | Không decode thành command syntax ở sink |
| Double encoded | `%250d%250a` | Không bị reinterpret sai qua các tầng |
| Recipient giống command | Chuỗi có text `NOOP`/`RCPT TO` | Được coi là invalid address, không phải lệnh |
| Nhiều recipients ngoài quyền | Client xin gửi 100 địa chỉ | Bị giới hạn bởi recipient authorization/quota |
| Envelope và To khác nhau | Chủ ý dùng test fixtures | Envelope đúng allowlist, không dựa vào header hiển thị |
| Bcc | Có Bcc trong business flow | Không lộ Bcc trong header ngoài ý định, envelope đúng |
| Subject bình thường | Text có dấu tiếng Việt | Header MIME encode đúng |
| Subject chứa newline | `"Hello\r\n..."` | Reject hoặc typed API báo lỗi, không tạo header mới |
| From display name | Có ký tự đặc biệt/quote | Header API encode đúng; sender domain không đổi |
| Reply-To ngoài policy | Địa chỉ tenant khác | Từ chối dù cú pháp hợp lệ |
| Body nhiều dòng | Text chứa CRLF hợp lệ | Truyền thành body, không tạo SMTP command |
| Body có dòng bắt đầu `.` | Dot transparency fixture | Nội dung không bị kết thúc sớm |
| Body có marker kết thúc DATA | Test trên fake SMTP server | Library đóng gói đúng, không gửi command ngoài transaction |
| MIME attachment filename | Tên có quote/newline | MIME API/validation xử lý, không tạo header lạ |
| HTML body | Markup từ template + dữ liệu user | HTML escaping/sanitization theo context |
| Sender giả mạo | User A chọn sender B | Authorization từ chối |
| SMTP transport config | Client gửi host/port tùy ý | Không thay config deployment |
| TLS bắt buộc | Relay không hỗ trợ STARTTLS theo policy | Không tự gửi cleartext |
| SMTPUTF8 | Address cần extension nhưng server không hỗ trợ | Library báo lỗi hoặc xử lý theo contract |
| PIPELINING | Server quảng bá extension | Commands/responses được library xử lý đúng |
| CHUNKING | Provider có BDAT mode | Không tự tạo raw DATA marker |
| SMTP relay parsing | Lax line endings trong lab | Test/patch MTA và đồng nhất framing |
| Queue replay | Cùng mail job được nạp lại | Idempotency ngăn gửi trùng theo policy |
| Large body/attachments | Dung lượng vượt ngưỡng | Từ chối trước/ở mail adapter |
| SMTP response error | Fake relay trả 4xx/5xx | Phân loại retry không fail open |
| Log forging | Display name có control chars | Audit log giữ cấu trúc một event |
| CSV formula | Cell từ user giống spreadsheet formula | Export bảo vệ theo spreadsheet policy |
| Multi-tenant cache | A/B dùng cùng contact ID local | Không gửi sai người nhận do cache |
| Regression upgrade | Thay mail library/MTA version | Test envelope/header/CRLF vẫn PASS |

### Test nên quan sát gì?

Một unit test chỉ xác minh hàm validator ném exception là **chưa đủ**. Với mail pipeline, nên kiểm tra:

1. **Envelope sender** thực tế của mail library.
2. **Tập recipient** ở SMTP `RCPT TO` (không chỉ header `To`).
3. Không có **SMTP command** ngoài những lệnh cần cho transaction được phê duyệt.
4. Nội dung **Subject/From/Reply-To** sau MIME serialization.
5. Body được giữ nguyên ý nghĩa, newline và dòng dấu chấm không gây message framing sai.
6. Không có người nhận Bcc/người nhận từ tenant khác bị thêm gián tiếp.
7. Không gửi email khi authorization hoặc validation thất bại.
8. Error/retry/queue behavior không lặp gửi trái policy.

## 29. Unit test ví dụ: header control characters và quyền gửi

Đoạn test Python giả định `require_subject` từ mục 10 tồn tại:

```python
import pytest

@pytest.mark.parametrize("value", [
    "Xin chào\r\nBcc: someone@example.test",
    "Xin chào\nDòng thứ hai",
    "Xin chào\rDòng thứ hai",
    "Xin chào\x00Kiểm thử",
])
def test_subject_rejects_control_chars(value):
    with pytest.raises(ValueError):
        require_subject(value)

def test_subject_accepts_unicode_text():
    assert require_subject("Biên nhận đơn hàng tháng 11") == (
        "Biên nhận đơn hàng tháng 11"
    )
```

Đây là test **cho một input contract**, không phải bằng chứng toàn bộ SMTP service không có command injection. Cần test integration trên thư viện/cấu hình thực tế.

Ví dụ test **recipient authorization** ở service layer (pseudocode):

```text
Given:
  principal tenant=A
  contact_A có email alice@example.test
  contact_B thuộc tenant=B

When:
  sendReceipt(principal A, contact_B, order_B)

Then:
  authorization rejected
  mail adapter NOT invoked
  fake SMTP server observed ZERO RCPT TO
```

Nếu kiểm tra chỉ thấy HTTP 403 nhưng job vẫn được đưa vào queue, test đã bỏ sót một side effect. Hãy xác minh không tồn tại mail job hoặc SMTP envelope ngoài quyền.

## 30. Integration test: fake SMTP server và quan sát protocol

Để kiểm thử injection, sử dụng một SMTP sink/fake server trong môi trường cô lập. Test không gửi thư thật, nhưng ghi lại **structured SMTP envelope, message headers và body** mà client định gửi.

```mermaid
flowchart LR
    A["Unit/API test"] --> B["Mail service / queue"]
    B --> C["SMTP library adapter"]
    C --> D["Fake SMTP server in test"]
    D --> E["Assert commands, recipients, data"]
```

Quy trình:

1. Khởi tạo test SMTP server, bind vào loopback/test network, không có outbound mail relay.
2. Chuẩn bị tenant A/B, verified contact, sender identity và email template giả.
3. Gửi API request hợp lệ, xác minh chỉ một recipient được phép và expected headers.
4. Gửi input có CR/LF ở các trường có thể bị client điều khiển; expect validation failure, **không có transaction ngoài ý định**.
5. Gửi body nhiều dòng và dòng bắt đầu bằng dấu chấm; confirm fake server nhận **body data đầy đủ**.
6. Kiểm tra callback/libraries không tự diễn giải body thành raw SMTP commands.
7. Thử queue redelivery/timeout để xác minh idempotency.
8. Kiểm tra từ chối người nhận cross-tenant trước khi gọi SMTP.
9. Kiểm tra TLS/AUTH behavior bằng fixture server phù hợp nếu đó là yêu cầu bảo mật.
10. Sau khi thay phiên bản thư viện, chạy lại test này với cùng contract.

**Không dùng test SMTP relay đang kết nối Internet như một “fuzzer” giao thức**; việc kiểm thử phải dừng ở test sink và tài nguyên giả.

### Điều gì sẽ là PASS?

Không chỉ là “API trả 200” hay “EmailMessage khởi tạo không lỗi”. Một PASS mạnh là:

```text
Authorized request:
  exactly 1 intended envelope recipient
  expected sender identity
  expected headers/body
  no additional commands or recipients

Untrusted/invalid request:
  rejected before mail adapter
  0 SMTP transactions
  0 unintended recipients

Transport/body edge cases:
  body framed correctly
  no message truncation or command confusion
  bounded retries and resource usage
```

## 31. Tình huống thực hành: dịch vụ gửi hóa đơn SaaS nhiều tenant

Một dịch vụ SaaS cho tenant gửi email xác nhận đến khách. API cũ:

```json
{
  "tenantId": "tenant-b",
  "to": "alice@example.test",
  "from": "billing@tenant-b.example.test",
  "subject": "Thông báo",
  "body": "Đơn hàng đã hoàn tất.",
  "cc": "finance@example.test"
}
```

Backend tự viết SMTP socket và log:

```python
# KHÔNG AN TOÀN: minh họa nhiều trust boundaries cùng sai.
def send_invoice(request_json, smtp_socket, logger):
    sender = request_json["from"]
    to = request_json["to"]
    cc = request_json.get("cc", "")
    subject = request_json["subject"]
    body = request_json["body"]

    smtp_socket.sendall(("MAIL FROM:<" + sender + ">\r\n").encode())
    smtp_socket.sendall(("RCPT TO:<" + to + ">\r\n").encode())
    if cc:
        smtp_socket.sendall(("RCPT TO:<" + cc + ">\r\n").encode())

    smtp_socket.sendall(b"DATA\r\n")
    smtp_socket.sendall(
        ("From: " + sender + "\r\n"
         "To: " + to + "\r\n"
         "Subject: " + subject + "\r\n\r\n"
         + body + "\r\n.\r\n").encode()
    )
    logger.info("mail sent to " + to)
```

Trong hệ thống, principal hiện tại chỉ thuộc **tenant A**, nhưng `tenantId`, `to`, `cc`, `from` đều lấy trực tiếp từ JSON. Dữ liệu subject/body còn được lưu vào database rồi background job gửi lại.

### 31.1. Xác định lỗi

1. **SMTP command injection:** `sender`, `to`, `cc` được nối vào raw `MAIL FROM`/`RCPT TO`.
2. **Header injection:** `sender`, `to`, `subject` được nối vào raw message headers.
3. **DATA framing:** body raw được ghép với `\r\n.\r\n` mà không có MIME/dot-stuffing đúng chuẩn.
4. **Sender spoofing/authorization:** caller A có thể chọn sender identity của B.
5. **Recipient authorization:** caller tự gửi tới bất kỳ recipient/CC mà không kiểm tra consent, contact, quyền trên hóa đơn.
6. **Tenant boundary:** `tenantId` từ JSON không thể là bằng chứng principal thuộc tenant B.
7. **MIME/Unicode:** không có header encoding, multipart, attachment, charset policy.
8. **Transport:** code raw socket chưa thể hiện TLS, AUTH, timeout, SMTP replies hoặc relay rules.
9. **Log forging:** logger nối `to` raw; control characters có thể làm sai log khi output formatter là line-oriented.
10. **Second-order:** Subject/body lưu DB an toàn không trở thành trusted header/body source khi job đọc lại.
11. **Mail abuse:** không có rate quota, idempotency, retry policy và monitoring.
12. **Data confidentiality:** có thể gửi hóa đơn của tenant B cho người ngoài nếu không kiểm tra owner/recipient.

### 31.2. Contract sửa

Thay raw SMTP/recipient fields bằng dữ liệu nghiệp vụ:

```json
{
  "invoiceId": "inv_204",
  "recipientContactId": "contact_107",
  "templateId": "invoice-receipt",
  "idempotencyKey": "mail_inv_204_v1"
}
```

Server lấy tenant từ **principal đã xác thực**, rồi xác minh:

- Caller có quyền `invoices.read` và `notifications.send` trên invoice.
- Invoice thuộc tenant đã xác thực.
- Contact được gắn với invoice/tenant và có email đã verify/được phép nhận.
- Sender identity được chọn từ registry của tenant.
- Template ID thuộc danh sách đã duyệt; recipient không chỉnh raw headers.
- Giá trị động (số tiền, tên, mã đơn) là **data** truyền qua template context.
- Content/attachment được tạo từ document đã phân quyền.
- Một idempotency key không dẫn tới gửi lặp ngoài chính sách.

### 31.3. Luồng an toàn được đề xuất

```text
POST /invoices/{id}/send-receipt
  -> authenticate principal
  -> authorize invoice + contact + mail action
  -> validate request schema + idempotency
  -> choose approved sender + template
  -> build DTO data (không truyền raw DB/HTTP object)
  -> render approved text/HTML template
  -> EmailMessage / Nodemailer / Jakarta Mail
       headers = structured
       envelope from = approved sender
       envelope to = [authorized contact email]
  -> SMTP library + authenticated TLS relay
  -> audit result, no sensitive raw content in logs
  -> bounded retry / bounce handling
```

Không có bước nào nhận một raw `MAIL FROM`, `RCPT TO` hoặc `Subject:...` từ client.

### 31.4. Những test quyết định

Ít nhất:

- Principal A không thể gửi invoice của tenant B.
- Client không chọn sender identity của tenant B.
- Contact ID không thuộc invoice/tenant bị từ chối.
- Subject newline bị từ chối hoặc chỉ có thể đến từ template trusted và được MIME API xử lý.
- Recipient có text giống SMTP command không tạo thêm `RCPT TO`/`NOOP`.
- Body chứa newline và dòng bắt đầu dấu chấm vẫn được truyền chính xác.
- SMTP fake server quan sát đúng **một envelope recipient**.
- CC/Bcc không thể được client tự thêm ngoài policy.
- Queue retry/idempotency không phát tán email trùng lặp.
- Attachment không chứa thông tin invoice ngoài quyền.
- Event log/CSV export không bị diễn giải sai bởi control characters/formulas.
- TLS/auth failure không dẫn tới fallback raw SMTP hoặc relay khác chưa phê duyệt.

## 32. Checklist code review và phòng vệ theo ngữ cảnh

Khi review một chức năng gửi mail, trả lời:

1. Có đoạn code nào dùng `socket.write`, `sendall`, raw `MAIL FROM`, `RCPT TO`, `DATA`, `QUIT` hoặc nối `\r\n` để tạo SMTP commands không?
2. Người dùng có điều khiển sender/recipient/SMTP command parameters, transport config hoặc relay URL không?
3. Envelope sender/recipients có được xây từ **registry có quyền** thay vì raw email string không?
4. `To/Cc/Bcc` message headers và SMTP envelope recipients có được kiểm tra **như hai bộ dữ liệu riêng** không?
5. Các MIME headers như `Subject`, `From`, `Reply-To` có dùng API chuyên dụng, không ghép raw header lines không?
6. Có reject CR/LF/control characters trong **header text fields** theo hợp đồng không?
7. Body multiline được xử lý như data bằng MIME API, không bị cắt newline hoặc tự đóng DATA bằng string chứ?
8. Dot-stuffing/DATA termination/BDAT và ESMTP extensions do library hiện tại xử lý đúng chứ?
9. Email address parsing có phân biệt mailbox, display name, Unicode/SMTPUTF8 và validity/verification/authorization không?
10. Caller có quyền gửi email loại này, tới **recipient cụ thể**, cho **object/tenant cụ thể** không?
11. Sender identity/domain/Reply-To có được phê duyệt và giới hạn theo tenant không?
12. Service có ngăn user dùng nó như arbitrary open relay không?
13. API có idempotency, rate limits, recipient quotas, message size limits, attachment restrictions không?
14. Transport có TLS/Auth/host verification theo policy, secret management và hạn chế network không?
15. Có code fallback tự tạo raw SMTP command khi library gặp header validation error không?
16. Có nguồn second-order từ DB, CSV import, queue, third-party/LLM hoặc template được dùng như source không?
17. Có HTML/template/URL encoding đúng context trước khi đặt vào email message không?
18. Có bảo vệ attachment path, filename, MIME metadata và quyền đọc data không?
19. Log có structured format, redaction và bảo vệ CRLF/log forging không?
20. CSV export có spreadsheet-aware formula handling, không chỉ CSV quoting không?
21. Có phân biệt SMTP accepted/queued với mail delivered, và retry không gửi trùng ngoài ý muốn không?
22. Đã kiểm thử trên **SMTP fake server** để đếm actual envelope recipients và quan sát message contents chưa?
23. Có test cross-tenant, encoded/decoded CRLF, Unicode, dot-leading lines, no-STARTTLS, bad sender và post-upgrade regression không?
24. Có rà soát SMTP relay/MTA version và strict line parsing để giảm parser mismatch/smuggling ở infrastructure không?

## 33. Những ngộ nhận cần tránh

| Ngộ nhận | Vì sao sai? | Cách tiếp cận đúng |
| --- | --- | --- |
| “Tôi đã escape HTML nên an toàn khi gửi email” | SMTP/MIME có grammar khác HTML | SMTP/MIME library và policy riêng |
| “Chỉ cần xóa CRLF khỏi recipient” | Còn syntax, address parsing, quyền và library framing | Typed recipient identity + authorized envelope |
| “Bật SMTP AUTH ngăn user gửi nhầm người” | AUTH xác thực service với relay, không xác thực business intent | Object/recipient authorization |
| “TLS ngăn injection” | TLS mã hóa kênh chứa dữ liệu đã dựng | Không nối raw command strings |
| “To header và RCPT TO là một” | Envelope và message headers có vai trò khác | Kiểm tra actual SMTP recipients |
| “Bcc chỉ là một header thông thường” | Library có thể dùng Bcc để lập envelope, không hiển thị nó | Recipient list có quyền, test envelope |
| “Body có newline là nguy hiểm nên phải bỏ hết” | Newline là nội dung bình thường | MIME API, dot-stuffing do library |
| “Một thư viện SMTP là đủ bảo mật” | Library không biết quyền tenant/consent | Authz + quotas + audit |
| “Đã dùng prepared SQL thì stored email text trusted” | Sink gửi mail có thể diễn giải dữ liệu như header/command | Validate tại điểm dùng |
| “Dấu chấm ở đầu dòng phải bị cấm” | SMTP có cơ chế dot transparency | Để library xử lý DATA đúng |
| “SMTPUTF8 nghĩa là chấp nhận mọi byte Unicode” | Extension có điều kiện/capability và cú pháp riêng | Hỗ trợ theo protocol và version |
| “Email accepted tức là delivered” | Relay có thể chỉ chấp nhận để xử lý tiếp | Theo dõi queue, bounce, delivery events |
| “CSV đã được quote thì không còn formula injection” | CSV quoting khác spreadsheet cell interpretation | Export encoding/type theo sink |
| “Một regex email là đủ” | Không kiểm tra quyền, consent, syntax phiên bản/các địa chỉ đặc biệt | Address parser + verification + authorization |
| “CSP có thể bảo vệ SMTP server” | CSP là chính sách browser, không áp cho SMTP protocol | Transport/relay controls |
| “Test HTTP 200 là xong” | Side effect SMTP có thể gửi người ngoài quyền | Fake SMTP assertions |

## 34. Ghi nhớ

**SMTP command injection là lỗi đặt dữ liệu không tin cậy vào đúng vị trí mà SMTP parser kỳ vọng cú pháp lệnh.** Điểm then chốt là **ranh giới command framing (CRLF)** và **quyền chỉ định envelope sender/recipients**. Đừng dựng `MAIL FROM`, `RCPT TO`, `DATA` hoặc MIME headers bằng nối chuỗi; hãy dùng **SMTP/MIME libraries có kiểu**, sender registry và recipient list được kiểm tra quyền.

Phân biệt bốn bề mặt: **SMTP commands**, **message headers**, **message body/MIME** và **downstream log/CSV**. Mỗi nơi có parser, tác động và phòng vệ riêng. Newline trong Subject nên bị từ chối theo contract; newline trong body là dữ liệu hợp lệ và phải được thư viện đóng gói đúng. TLS/AUTH và SPF/DKIM/DMARC giúp vận chuyển/xác thực danh tính mail nhưng không thay kiểm soát code/data boundary hoặc tenant authorization.

Một mail service an toàn phải xác minh **ai được gửi, dưới danh tính nào, đến ai, với nội dung/tệp nào và bao nhiêu lần**. Kiểm thử bằng fake SMTP server để chứng minh actual envelope recipients và protocol structure không bị user input điều khiển, đồng thời quản lý log/CSV export, second-order data, quotas, retries và phiên bản mail relay. Mục tiêu cuối cùng là giữ dữ liệu ở đúng vai trò **giá trị**, không trở thành lệnh SMTP hoặc ngôn ngữ thực thi ở bước xử lý tiếp theo.

