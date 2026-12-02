# Message input

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Xác định message input trong ứng dụng web, API, mobile, hệ thống hỗ trợ và nền tảng tích hợp.
- Lập bản đồ luồng dữ liệu từ nơi người dùng gửi thông điệp tới parser, bộ xử lý, nơi lưu trữ và nơi hiển thị.
- Phân biệt validation, normalization, sanitization và output encoding.
- Nhận diện rủi ro từ nội dung văn bản, rich text, file đính kèm, metadata và thông điệp tự động.
- Thiết kế kiểm soát đầu vào theo schema, ngữ cảnh, quyền, giới hạn tài nguyên và ranh giới tin cậy.
- Kiểm thử message input trong môi trường được phê duyệt mà không gây tác động ngoài dự kiến.
- Theo dõi, điều tra và xử lý thông điệp độc hại hoặc bất thường trong suốt vòng đời dữ liệu.

## 1. Message input là gì?

**Message input (đầu vào thông điệp)** là dữ liệu do người dùng, ứng dụng hoặc hệ thống bên ngoài gửi vào để tạo nội dung, trao đổi thông tin hoặc kích hoạt một quy trình xử lý. Dữ liệu có thể là văn bản thuần, rich text, biểu mẫu, bình luận, nội dung hỗ trợ, tin nhắn chat, email, webhook event hoặc thông điệp trong hàng đợi.

Ví dụ thường gặp:

- Nội dung người dùng nhập vào ô chat hoặc hộp thoại hỗ trợ.
- Bình luận, đánh giá, mô tả sản phẩm và nội dung bài đăng.
- Subject và body của email được hệ thống tiếp nhận.
- Tin nhắn trong hệ thống cộng tác hoặc ứng dụng nội bộ.
- Nội dung form liên hệ, phản hồi và yêu cầu dịch vụ.
- JSON body của API gửi thông điệp tới một dịch vụ khác.
- Event được gửi qua webhook, message broker hoặc queue.
- Văn bản nhận dạng từ ảnh, tài liệu hoặc bản ghi âm sau khi OCR hay speech-to-text.

Message input thường được xử lý qua nhiều thành phần: client, gateway, parser, validation, bộ lọc nội dung, service nghiệp vụ, database, queue, công cụ tìm kiếm, notification và giao diện hiển thị. Mỗi bước có thể thay đổi định dạng hoặc chuyển dữ liệu qua một ranh giới tin cậy khác.

Vì vậy, bảo vệ message input không chỉ là kiểm tra một ô nhập liệu. Cần hiểu dữ liệu đến từ đâu, ai gửi, định dạng gì, được xử lý ở đâu, có thể kích hoạt hành động nào và cuối cùng được hiển thị cho ai.

## 2. Message input thuộc attack surface như thế nào?

Một điểm nhập liệu trở thành một phần của attack surface khi dữ liệu từ đó có thể tác động tới hành vi của ứng dụng, dữ liệu, người dùng khác hoặc hệ thống phía sau.

Một thông điệp tưởng như chỉ là văn bản có thể:

- Được lưu và hiển thị cho người dùng khác.
- Được đưa vào truy vấn tìm kiếm hoặc hệ thống phân tích.
- Được gửi tới email, notification hoặc công cụ cộng tác.
- Được xử lý bởi template engine, Markdown renderer hoặc HTML sanitizer.
- Được chuyển tới mô hình AI, hệ thống phân loại hoặc công cụ tự động.
- Kích hoạt workflow, webhook, ticket hoặc tác vụ nền.
- Được đưa vào log, audit trail hoặc báo cáo.

Các đường xử lý này tạo ra những rủi ro khác nhau. Nội dung an toàn khi hiển thị dạng text có thể trở nên nguy hiểm nếu được diễn giải thành HTML, truy vấn, lệnh, template hoặc cấu trúc điều khiển.

### 2.1. Sơ đồ luồng dữ liệu

~~~mermaid
flowchart TD
    A[Người dùng hoặc hệ thống gửi message] --> B[Client và API gateway]
    B --> C[Parse và kiểm tra schema]
    C --> D[Validation và policy]
    D --> E[Service nghiệp vụ]
    E --> F[(Database)]
    E --> G[Message queue]
    G --> H[Worker và integration]
    F --> I[Search / analytics]
    F --> J[Web hoặc mobile renderer]
    H --> K[Email / notification / webhook]
    I --> J
~~~

Sơ đồ là mô hình khái niệm. Hệ thống thực tế có thể có nhiều đường xử lý song song hoặc dịch vụ bên thứ ba. Cần xác minh từng đường bằng kiến trúc, cấu hình và log được phép truy cập.

### 2.2. Câu hỏi cần trả lời

Với mỗi message input, hãy xác định:

1. Ai có thể gửi thông điệp?
2. Có cơ chế xác thực và giới hạn quyền nào?
3. Nội dung được gửi ở định dạng nào?
4. Parser và validation nằm ở thành phần nào?
5. Dữ liệu được lưu, chuyển tiếp hoặc biến đổi ra sao?
6. Nội dung được hiển thị trong ngữ cảnh nào?
7. Thông điệp có kích hoạt tác vụ hoặc tích hợp bên ngoài không?
8. Có giới hạn kích thước, tần suất và số lượng file không?
9. Ai có thể xem, sửa, xóa hoặc xuất nội dung?
10. Có thể truy vết nguồn gửi và các bước xử lý không?

## 3. Các kênh message input thường gặp

| Kênh | Dữ liệu điển hình | Điểm cần kiểm soát |
|---|---|---|
| Web form | Văn bản, email, lựa chọn, file | Schema, quyền, CSRF, giới hạn và output encoding |
| Chat hoặc support | Tin nhắn, tệp, liên kết, metadata | XSS, spam, quyền truy cập hội thoại và lưu giữ |
| Bình luận và review | Văn bản, đánh giá, hình ảnh | Nội dung công khai, moderation và danh tính người gửi |
| API | JSON, XML, form data, multipart | Content-Type, parser, schema và authorization |
| Email ingestion | Header, subject, body, attachment | Sender validation, MIME parsing, file scanning |
| Webhook | Event payload, signature, timestamp | Xác thực nguồn, replay protection và schema |
| Message queue | Event hoặc command | Producer identity, schema version và quyền consumer |
| Mobile app | Text, voice transcript, media | Token, local storage, upload và đồng bộ |
| Import dữ liệu | CSV, JSON, XML, tài liệu | Kích thước, parser, encoding và xử lý hàng loạt |
| Tích hợp AI | Prompt, tài liệu, nội dung người dùng | Ranh giới chỉ thị, dữ liệu không tin cậy và công cụ được phép |

Một ứng dụng có thể nhận cùng một nội dung qua nhiều kênh. Ví dụ, một tin nhắn có thể được gửi qua web, mobile hoặc webhook. Các kênh cần áp dụng chính sách tương đương hoặc có lý do rõ ràng cho khác biệt.

## 4. Phân loại dữ liệu đầu vào

Trước khi xác định biện pháp bảo vệ, cần phân loại nội dung theo cấu trúc và cách sử dụng.

### 4.1. Văn bản thuần

Văn bản thuần là chuỗi ký tự được lưu và hiển thị như nội dung, không có markup được diễn giải. Dù vậy, văn bản vẫn có thể chứa dữ liệu quá dài, ký tự điều khiển, nội dung gây nhầm lẫn hoặc chuỗi được một hệ thống phía sau diễn giải theo ngữ cảnh khác.

### 4.2. Rich text và Markdown

Rich text có thể chứa định dạng, liên kết, hình ảnh, trích dẫn hoặc nội dung nhúng. Markdown cũng có thể được chuyển thành HTML. Cần xác định cú pháp được hỗ trợ và giới hạn những phần tử, thuộc tính hoặc URL scheme được phép.

### 4.3. Structured data

JSON, XML, CSV và form field có cấu trúc cần được kiểm tra theo schema. Một trường có kiểu đúng vẫn có thể chứa giá trị không hợp lệ về nghiệp vụ hoặc không được caller có quyền thay đổi.

### 4.4. Metadata

Metadata có thể gồm sender ID, tenant ID, channel, timestamp, locale, thread ID hoặc trạng thái xử lý. Một số giá trị phải được xác định từ phiên hoặc hệ thống tin cậy thay vì chấp nhận từ client.

### 4.5. File và media

File đính kèm có thể chứa văn bản, hình ảnh, macro, metadata, nội dung nhúng hoặc cấu trúc phức tạp. Cần kiểm soát cả file gốc, nội dung sau giải nén, bản preview, OCR output và file được chuyển tiếp.

### 4.6. Nội dung được tạo tự động

Thông điệp có thể do bot, worker, webhook, hệ thống AI hoặc tác vụ đồng bộ tạo ra. Không nên mặc định dữ liệu tự động là đáng tin cậy. Cần xác thực producer, schema, quyền và nguồn gốc.

## 5. Ranh giới tin cậy và nguồn gốc thông điệp

Message input thường đi qua nhiều nguồn có mức tin cậy khác nhau. Việc xác định nguồn giúp áp dụng đúng validation và authorization.

### 5.1. Người dùng đã xác thực

Người dùng đã đăng nhập vẫn có thể gửi nội dung độc hại hoặc không phù hợp. Xác thực chỉ xác định danh tính; nó không chứng minh nội dung an toàn hoặc người gửi có quyền tác động tới mọi tài nguyên.

### 5.2. Người dùng ẩn danh

Form công khai hoặc hộp thư góp ý có thể nhận nội dung không gắn với tài khoản. Cần giới hạn tần suất, chống spam, bảo vệ tài nguyên và kiểm soát dữ liệu cá nhân.

### 5.3. Hệ thống bên ngoài

Webhook, email gateway và API đối tác cần xác minh nguồn gửi bằng chữ ký, credential, mutual TLS hoặc cơ chế phù hợp. Không tin một trường sender trong payload chỉ vì nó tự khai báo tên hệ thống.

### 5.4. Nội dung được chuyển tiếp

Một thông điệp có thể được tạo bởi người dùng A nhưng được worker B hoặc đối tác C chuyển tiếp. Cần giữ thông tin nguồn gốc và phân biệt actor ban đầu với service thực hiện thao tác chuyển tiếp.

### 5.5. Metadata do server tạo

Các giá trị như tenant, role, owner, moderation status và processing state thường phải được gán hoặc xác minh phía server. Client không được tự nâng quyền bằng cách gửi các trường này trong message body.

## 6. Validation, normalization, sanitization và output encoding

Bốn khái niệm này có mục tiêu khác nhau. Không nên dùng một thao tác thay thế cho tất cả.

| Biện pháp | Mục tiêu | Ví dụ |
|---|---|---|
| Validation | Kiểm tra dữ liệu có đáp ứng hợp đồng và quy tắc nghiệp vụ không | Body phải là object, message không vượt giới hạn |
| Normalization | Đưa dữ liệu về dạng biểu diễn nhất quán | Chuẩn hóa Unicode hoặc định dạng ngày |
| Sanitization | Loại bỏ hoặc chuyển đổi cấu trúc không được phép trong một định dạng cụ thể | Lọc HTML theo allowlist |
| Output encoding | Biểu diễn dữ liệu an toàn cho ngữ cảnh hiển thị hoặc thực thi | Encode text khi đưa vào HTML |

### 6.1. Validation

Validation kiểm tra kiểu, định dạng, độ dài, miền giá trị, trường bắt buộc và quan hệ giữa các trường. Hãy ưu tiên allowlist và schema rõ ràng.

Ví dụ, một message có thể yêu cầu:

- Body là chuỗi UTF-8 hợp lệ.
- Nội dung không rỗng sau khi xử lý khoảng trắng theo quy tắc.
- Độ dài nằm trong giới hạn.
- Thread ID thuộc hội thoại mà người gửi được phép truy cập.
- Loại nội dung thuộc tập được hỗ trợ.
- Attachment count không vượt giới hạn.

### 6.2. Normalization

Normalization giúp so sánh và lưu trữ nhất quán. Unicode có thể biểu diễn ký tự giống nhau bằng nhiều chuỗi code point. Nếu hệ thống kiểm tra trước khi chuẩn hóa nhưng lưu hoặc so sánh sau khi chuẩn hóa, có thể xuất hiện sai lệch.

Chọn quy tắc normalization phù hợp với nghiệp vụ và áp dụng nhất quán ở ranh giới xử lý. Không thay đổi nội dung tùy tiện nếu việc giữ nguyên văn bản có ý nghĩa pháp lý hoặc nghiệp vụ.

### 6.3. Sanitization

Sanitization phụ thuộc định dạng. HTML sanitizer cần hiểu cấu trúc HTML và chỉ giữ phần tử, thuộc tính, URL scheme được cho phép. Xóa một vài chuỗi ký tự bằng regex không phải biện pháp đáng tin cậy để làm sạch HTML.

### 6.4. Output encoding

Dữ liệu được lưu hợp lệ vẫn phải được encode theo ngữ cảnh khi hiển thị. HTML text, HTML attribute, URL, JavaScript, CSS và nội dung email có quy tắc khác nhau.

Không nên encode một lần khi lưu rồi giả định dữ liệu an toàn trong mọi ngữ cảnh. Cách tiếp cận phổ biến là lưu dữ liệu theo dạng chuẩn đã xác định và encode ở điểm xuất ra đúng context.

## 7. Kiểm soát schema và cấu trúc message

Một message contract rõ ràng giúp parser, producer và consumer hiểu cùng một cấu trúc.

Ví dụ JSON minh họa:

~~~json
{
  "messageId": "msg-2048",
  "threadId": "thread-73",
  "contentType": "text/plain",
  "body": "Tôi cần hỗ trợ về đơn hàng.",
  "attachments": [],
  "clientTimestamp": "2026-11-20T09:30:00Z"
}
~~~

Các trường như sender ID, tenant ID, role, moderation state và processing status nên được xác định từ hệ thống tin cậy khi có thể. Nếu client cần gửi một định danh tham chiếu, server vẫn phải xác minh quyền truy cập.

### 7.1. Schema versioning

Khi thay đổi cấu trúc message, cần quản lý version và tương thích giữa producer với consumer. Không để worker cũ diễn giải sai trường mới hoặc trường bị đổi ý nghĩa.

### 7.2. Từ chối trường không hỗ trợ

Với API nhạy cảm, cân nhắc từ chối trường lạ để phát hiện client sai contract. Nếu hệ thống chọn bỏ qua trường lạ, hành vi phải nhất quán và được ghi nhận phù hợp.

### 7.3. Kiểm tra kiểu dữ liệu

Không chỉ kiểm tra trường có tồn tại. Cần kiểm tra kiểu, miền giá trị, số phần tử, độ sâu object và kích thước chuỗi. Tránh parser nhận cấu trúc lồng nhau quá sâu hoặc số lượng trường không giới hạn.

### 7.4. Phân quyền trên từng tài nguyên

Thread ID, conversation ID hoặc recipient ID không phải bằng chứng quyền. Server phải xác minh người gửi có quyền gửi message vào đúng hội thoại và người nhận có quyền xem nội dung.

## 8. Rủi ro injection từ message input

Injection xảy ra khi dữ liệu đầu vào được diễn giải như cú pháp hoặc chỉ thị trong một thành phần phía sau thay vì được xử lý như dữ liệu thuần.

### 8.1. Cross-site scripting (XSS)

Nếu nội dung message được hiển thị dưới dạng HTML mà không encode hoặc sanitize phù hợp, nội dung có thể tác động tới trình duyệt của người xem. Rủi ro tăng khi message được chia sẻ giữa nhiều người dùng hoặc xuất hiện trong trang quản trị.

Biện pháp:

- Mặc định hiển thị văn bản dưới dạng text.
- Dùng output encoding theo context.
- Nếu hỗ trợ rich text, dùng sanitizer đã được duy trì và allowlist rõ ràng.
- Áp dụng Content Security Policy phù hợp.
- Tránh đưa message trực tiếp vào DOM qua API diễn giải HTML.
- Kiểm thử cả trang người gửi, người nhận, trang quản trị và notification preview.

### 8.2. SQL và truy vấn dữ liệu

Nếu message được ghép trực tiếp vào câu truy vấn, dữ liệu có thể làm thay đổi ý nghĩa truy vấn. Dùng parameterized query hoặc ORM binding an toàn; không ghép chuỗi đầu vào thành cú pháp SQL.

Với tìm kiếm, filter hoặc sort do message kích hoạt, chỉ cho phép trường và toán tử đã định nghĩa.

### 8.3. Command và template injection

Không truyền nội dung message trực tiếp vào shell command, template expression hoặc engine thực thi. Nếu nghiệp vụ cần gọi công cụ, chuyển dữ liệu qua API có cấu trúc, allowlist thao tác và quyền tối thiểu.

### 8.4. Header và log injection

Ký tự xuống dòng hoặc ký tự điều khiển trong nội dung có thể làm sai cấu trúc log hoặc header nếu được ghép không an toàn. Dùng logging API có cấu trúc, chuẩn hóa trường và loại bỏ hoặc encode ký tự điều khiển theo format.

### 8.5. XML và parser injection

Nếu hệ thống nhận XML, cấu hình parser an toàn, tắt external entity khi không cần, giới hạn entity expansion và kích thước. Chỉ nhận XML khi có nhu cầu rõ ràng; không bật các tính năng parser không cần thiết.

### 8.6. NoSQL và filter injection

Không chuyển object do client gửi thẳng thành query filter. Xác định schema cho từng filter, giới hạn toán tử và kiểm tra quyền trên từng trường.

## 9. Rich text, Markdown và nội dung liên kết

### 9.1. Rich text allowlist

Nếu cho phép định dạng, định nghĩa rõ phần tử được hỗ trợ như đoạn văn, danh sách, tiêu đề, trích dẫn hoặc liên kết. Loại bỏ thuộc tính, phần tử nhúng và URL scheme không cần thiết.

### 9.2. Markdown renderer

Markdown có thể hỗ trợ liên kết, ảnh, HTML nội tuyến hoặc extension. Cần cấu hình renderer theo tập tính năng cần thiết và kiểm tra HTML sau chuyển đổi bằng sanitizer phù hợp.

### 9.3. Liên kết ngoài

Kiểm tra URL scheme và chính sách liên kết. Có thể hiển thị hostname rõ ràng, mở liên kết ngoài trong ngữ cảnh an toàn và áp dụng thuộc tính phù hợp cho tab mới.

Không tự động truy cập URL do người dùng gửi từ server. Việc preview link hoặc tải metadata cần kiểm soát riêng để tránh SSRF.

### 9.4. Mention và reference

Mention người dùng, nhóm hoặc tài nguyên cần được phân giải từ định danh hợp lệ và kiểm tra quyền. Không tin display name hoặc ID tự khai báo trong nội dung để cấp quyền thông báo hoặc truy cập.

## 10. File đính kèm và media trong message

File làm mở rộng attack surface vì parser và processor có thể phức tạp hơn so với văn bản.

### 10.1. Kiểm tra file

- Giới hạn kích thước và số lượng file.
- Kiểm tra loại file bằng nội dung thực tế kết hợp metadata.
- Không chỉ tin phần mở rộng hoặc Content-Type do client gửi.
- Đổi tên lưu trữ bằng định danh do server tạo.
- Lưu ngoài web root hoặc trong vùng cách ly phù hợp.
- Quét malware khi phù hợp với loại file và quy trình.
- Kiểm soát quyền tải lên, xem, tải xuống và chia sẻ.

### 10.2. Archive và giải nén

Archive có thể chứa nhiều file, đường dẫn bất thường hoặc dữ liệu giải nén lớn hơn nhiều so với file gốc. Cần giới hạn số entry, tổng kích thước sau giải nén, độ sâu thư mục và thời gian xử lý.

Không giải nén trực tiếp vào đường dẫn do người dùng kiểm soát. Dùng vùng lưu trữ tạm và kiểm tra đường dẫn sau chuẩn hóa.

### 10.3. Hình ảnh và media

Ảnh có thể chứa metadata, nội dung nhúng hoặc dữ liệu vượt giới hạn. Video và audio có thể tiêu tốn CPU, bộ nhớ và thời gian xử lý. Dùng decoder được cập nhật, giới hạn kích thước, thời lượng và thời gian xử lý.

### 10.4. OCR và speech-to-text

Nội dung trích xuất từ ảnh hoặc âm thanh vẫn là dữ liệu không tin cậy. Sau OCR hoặc speech-to-text, cần áp dụng validation và policy như với văn bản người dùng nhập trực tiếp.

## 11. Giới hạn kích thước, tần suất và tài nguyên

Một message có thể hợp lệ về cú pháp nhưng gây tốn tài nguyên khi xử lý. Kiểm soát cần áp dụng tại nhiều lớp.

| Giới hạn | Mục đích |
|---|---|
| Request body size | Ngăn request quá lớn |
| Message length | Giới hạn số ký tự hoặc byte |
| Attachment count | Giới hạn số file trên mỗi message |
| Attachment size | Giới hạn kích thước từng file |
| Decompressed size | Kiểm soát archive sau giải nén |
| Nesting depth | Giới hạn cấu trúc JSON/XML lồng nhau |
| Request rate | Giảm spam và lạm dụng |
| Concurrent requests | Giới hạn xử lý đồng thời |
| Processing timeout | Ngăn tác vụ kéo dài bất thường |
| Queue depth | Ngăn backlog không kiểm soát |
| Recipient count | Giới hạn broadcast hoặc gửi hàng loạt |

### 11.1. Kích thước byte và số ký tự

Một ký tự Unicode có thể chiếm nhiều byte trong UTF-8. Cần xác định rõ giới hạn tính theo byte, code point hay đơn vị hiển thị. Giới hạn ở gateway và ứng dụng phải nhất quán để tránh một lớp chấp nhận request mà lớp sau không xử lý được.

### 11.2. Rate limit theo danh tính và ngữ cảnh

Rate limit có thể dựa trên tài khoản, client, tenant, IP hoặc endpoint. Không chỉ dùng IP vì nhiều người dùng hợp lệ có thể chia sẻ một địa chỉ mạng. Với endpoint công khai, kết hợp chống bot, quota và cơ chế xử lý spam phù hợp.

### 11.3. Xử lý quá tải

Khi đạt giới hạn, trả lỗi rõ ràng và không xử lý một phần theo cách gây trạng thái không nhất quán. Queue và worker cần có backpressure, retry policy và dead-letter handling.

## 12. Lưu trữ, hiển thị và chia sẻ message

### 12.1. Lưu trữ có kiểm soát

Lưu nội dung cùng metadata cần thiết như sender, recipient, thời điểm, channel, tenant và trạng thái. Không lưu thêm dữ liệu cá nhân hoặc thông tin nhạy cảm nếu không có mục đích.

### 12.2. Phân quyền khi đọc

Quyền gửi message không tự động đồng nghĩa quyền đọc mọi message trong thread. Kiểm tra quyền trên hội thoại, tenant, file và bản export mỗi lần truy cập.

### 12.3. Hiển thị ở nhiều ngữ cảnh

Một message có thể xuất hiện trong trang chat, email notification, push notification, dashboard quản trị, search index và báo cáo. Mỗi nơi cần output handling phù hợp.

### 12.4. Chỉnh sửa và xóa

Nếu cho phép sửa hoặc xóa message, cần kiểm tra quyền, lưu lịch sử khi cần và xác định cách xử lý bản sao trong search index, cache, notification và archive.

### 12.5. Retention và privacy

Xác định thời hạn lưu giữ, quyền truy cập, quy trình xuất/xóa dữ liệu và xử lý yêu cầu riêng tư. Log và bản sao không nên giữ nội dung lâu hơn nhu cầu hoặc chính sách.

## 13. Message queue, webhook và xử lý bất đồng bộ

Thông điệp có thể tiếp tục được xử lý sau khi request ban đầu kết thúc. Khi đó, các kiểm soát cần được thực hiện ở cả producer và consumer.

### 13.1. Xác thực producer

Consumer cần biết thông điệp đến từ service hoặc integration nào. Dùng credential, workload identity, chữ ký hoặc cơ chế broker phù hợp; không chỉ dựa vào tên producer trong payload.

### 13.2. Schema và version

Định nghĩa schema event, version và quy tắc tương thích. Consumer phải xử lý trường lạ, trường thiếu và dữ liệu không hợp lệ theo chính sách rõ ràng.

### 13.3. Chống replay và duplicate

Webhook hoặc message có thể được gửi lại do retry. Dùng event ID, timestamp, chữ ký và cơ chế idempotency phù hợp để ngăn xử lý trùng hoặc replay ngoài thời hạn.

### 13.4. Retry và dead-letter queue

Không retry vô hạn một message lỗi. Đặt giới hạn retry, backoff và dead-letter queue. Nội dung ở dead-letter queue vẫn có thể chứa dữ liệu nhạy cảm nên cần quyền truy cập và thời hạn lưu giữ.

### 13.5. Giới hạn side effect

Một message có thể tạo ticket, gửi email, cập nhật dữ liệu hoặc kích hoạt workflow. Kiểm tra quyền và điều kiện nghiệp vụ trước khi thực hiện side effect, kể cả khi message đã qua gateway.

## 14. Nội dung gửi tới AI và hệ thống tự động

Nếu message được đưa tới mô hình AI, bộ phân loại hoặc agent có công cụ, nội dung người dùng cần được coi là dữ liệu không tin cậy.

Một thông điệp có thể chứa yêu cầu giả làm chỉ thị hệ thống, yêu cầu tiết lộ dữ liệu hoặc nội dung nhằm khiến công cụ thực hiện hành động ngoài mục đích. Đây là vấn đề ranh giới chỉ thị và dữ liệu.

Biện pháp:

- Tách chỉ thị hệ thống, chỉ thị nhà phát triển và nội dung người dùng.
- Đánh dấu rõ nội dung trích dẫn, tài liệu và kết quả retrieval là dữ liệu không tin cậy.
- Không cho nội dung message tự cấp quyền hoặc thay đổi policy công cụ.
- Chỉ cấp công cụ và quyền tối thiểu cần thiết.
- Yêu cầu xác nhận phù hợp trước hành động có tác động bên ngoài.
- Kiểm tra output của mô hình trước khi lưu, gửi hoặc thực thi.
- Ghi nguồn gốc dữ liệu và quyết định của hệ thống.

Nếu hệ thống tự động dùng message để tạo SQL, truy vấn, lệnh hoặc URL, cần chuyển qua API và schema có cấu trúc, allowlist thao tác và kiểm soát quyền. Không nối trực tiếp nội dung tự do vào thành phần thực thi.

## 15. Chống spam, abuse và nội dung độc hại

Message input có thể bị lạm dụng để gửi spam, quấy rối, lừa đảo hoặc làm quá tải dịch vụ.

Các biện pháp thường dùng:

- Rate limit theo tài khoản, client và ngữ cảnh.
- Quota gửi message và attachment.
- Phát hiện burst, duplicate và mẫu gửi hàng loạt.
- CAPTCHA hoặc biện pháp chống bot khi phù hợp.
- Block, mute, report và moderation workflow.
- Giới hạn recipient và quyền broadcast.
- Phát hiện link hoặc file có rủi ro.
- Quy trình xử lý khiếu nại và kháng nghị.

Không nên chỉ dựa vào bộ lọc từ khóa. Nội dung có thể thay đổi ngôn ngữ, cách viết hoặc ngữ cảnh. Cần kết hợp tín hiệu hành vi, báo cáo người dùng, kiểm tra tự động và đánh giá có thẩm quyền.

## 16. Logging, audit và bảo vệ dữ liệu đầu vào

Log giúp điều tra nhưng có thể trở thành nguồn rò rỉ nếu ghi toàn bộ message hoặc file.

### 16.1. Metadata nên ghi

- Request ID hoặc message ID.
- Sender/service identity đã xác minh.
- Channel và endpoint.
- Thời điểm nhận và xử lý.
- Schema version và kết quả validation.
- Kích thước, loại nội dung và số attachment.
- Trạng thái moderation hoặc xử lý.
- Consumer, worker và kết quả side effect.

### 16.2. Hạn chế nội dung nhạy cảm

Không ghi mật khẩu, token, thông tin thanh toán hoặc dữ liệu cá nhân đầy đủ nếu không cần thiết. Nếu phải lưu nội dung để phục vụ điều tra, dùng kho có kiểm soát, masking, phân quyền và retention phù hợp.

### 16.3. Correlation và provenance

Dùng message ID, event ID và trace ID để liên kết các bước mà không cần sao chép toàn bộ nội dung vào mọi log. Lưu nguồn gốc và các bước biến đổi để có thể xác định dữ liệu đến từ đâu.

### 16.4. Truy cập audit log

Giới hạn người có thể đọc nội dung message và log. Ghi nhận việc truy cập dữ liệu nhạy cảm, xuất dữ liệu và thay đổi moderation state.

## 17. Quy trình kiểm thử message input có kiểm soát

Kiểm thử cần xác định validation, authorization và xử lý nội dung có nhất quán trên các kênh hay không.

### Bước 1: Xác nhận phạm vi

Ghi rõ ứng dụng, endpoint, tenant, môi trường, vai trò thử nghiệm, loại message và hành động được phép. Không suy rộng từ một form sang mọi API hoặc integration.

### Bước 2: Thu thập contract

Lấy schema, content type, giới hạn kích thước, danh sách trường, quy tắc nghiệp vụ và chính sách file được owner cung cấp.

### Bước 3: Chuẩn bị dữ liệu giả

Dùng tài khoản, hội thoại, recipient và file thử nghiệm. Không dùng thông tin cá nhân thật hoặc nội dung của người dùng khác.

### Bước 4: Kiểm tra trường hợp hợp lệ

Gửi message hợp lệ theo schema và xác nhận được lưu, phân quyền và hiển thị đúng.

### Bước 5: Kiểm tra trường hợp không hợp lệ

Dùng dữ liệu vô hại để kiểm tra trường thiếu, sai kiểu, ngoài giới hạn, content type không hỗ trợ, encoding bất thường và trường lạ. Không dùng payload phá hoại trên production.

### Bước 6: Kiểm tra quyền và ngữ cảnh

Xác nhận người gửi chỉ có thể tạo message trong hội thoại được phép, recipient chỉ đọc được nội dung thuộc quyền và metadata nhạy cảm không thể bị client ghi đè.

### Bước 7: Kiểm tra các điểm xuất

Xem message được render ở web, mobile, email, dashboard, search và log. Xác nhận output encoding, sanitizer và masking phù hợp từng ngữ cảnh.

### Bước 8: Kiểm tra bất đồng bộ

Nếu message đi qua queue hoặc webhook, xác nhận chữ ký, replay protection, idempotency, retry, dead-letter và quyền consumer.

### Bước 9: Ghi bằng chứng và khắc phục

Ghi request ID, thời điểm, phiên bản, kết quả và owner. Không đưa token hoặc nội dung nhạy cảm vào báo cáo.

## 18. Ví dụ thực tế: message hỗ trợ được hiển thị trong dashboard

Một ứng dụng cho phép khách hàng gửi message tới đội hỗ trợ. Nhân viên xem nội dung trong dashboard; message cũng được gửi qua email notification và lập chỉ mục để tìm kiếm.

Quy trình đánh giá:

1. **Lập bản đồ:** xác định web form, API, database, queue, dashboard, email provider và search index.
2. **Xác định nguồn:** ghi nhận sender, tenant, thread và quyền tạo message.
3. **Kiểm tra schema:** xác định content type, độ dài, attachment count và metadata do server gán.
4. **Kiểm tra lưu trữ:** bảo đảm nội dung được lưu như dữ liệu, không được diễn giải thành cú pháp truy vấn.
5. **Kiểm tra hiển thị:** xác nhận dashboard encode text; rich text nếu có được sanitize bằng allowlist.
6. **Kiểm tra notification:** xác nhận email template encode nội dung và không đưa URL/token nhạy cảm vào subject hoặc link.
7. **Kiểm tra search:** xác nhận query được parameterize và quyền đọc được áp dụng theo tenant.
8. **Kiểm tra log:** chỉ ghi message ID và metadata cần thiết, không ghi nội dung nhạy cảm đầy đủ.
9. **Kiểm tra abuse:** giới hạn tốc độ, file size và số recipient.
10. **Khắc phục:** sửa validation hoặc output handling ở đúng thành phần, sau đó kiểm tra lại toàn bộ đường hiển thị.

Ví dụ này cho thấy một message được lưu an toàn vẫn có thể gây rủi ro nếu một trong các điểm hiển thị hoặc tích hợp diễn giải nội dung không đúng cách.

## 19. Mẫu inventory cho message input

Một bản ghi inventory giúp theo dõi nguồn, schema, quyền, giới hạn và các điểm xử lý.

| Trường | Nội dung |
|---|---|
| Input ID | Mã định danh điểm nhập |
| Channel | Web, API, chat, email, webhook hoặc queue |
| Endpoint/source | URL, route, producer hoặc form |
| Content type | text/plain, text/markdown, application/json, multipart |
| Schema/version | Cấu trúc và phiên bản |
| Sender identity | Người dùng, client hoặc service |
| Authorization | Quyền gửi và quyền đọc |
| Validation | Quy tắc kiểu, độ dài và nghiệp vụ |
| Normalization | Quy tắc chuẩn hóa |
| Rendering destinations | Web, email, mobile, search hoặc dashboard |
| Attachments | Loại file, số lượng và giới hạn |
| Side effects | Notification, workflow hoặc tác vụ nền |
| Rate/size limits | Giới hạn tần suất và tài nguyên |
| Logging | Metadata được ghi và masking |
| Owner | Nhóm chịu trách nhiệm |
| Evidence/review | Bằng chứng và ngày rà soát |

Ví dụ dữ liệu minh họa:

~~~yaml
input_id: MSG-SUPPORT-001
channel: web_form
content_type: text/plain
schema_version: "2"
sender:
  identity: authenticated_customer
  authorization: conversation_member
validation:
  body_required: true
  max_bytes: 12000
  attachment_count: 3
  unknown_fields: reject
processing:
  storage: support_message_store
  async_consumer: notification-worker
  render_targets:
    - support_dashboard
    - email_notification
security:
  output_encoding: context_specific
  rate_limit: per_account
  log_content: false
owner: customer-support-platform
review_date: "2027-05-01"
~~~

Các giá trị chỉ mang tính minh họa. Cấu hình thực tế cần theo schema, chính sách và giới hạn đã được owner phê duyệt.

## 20. Những sai lầm thường gặp

**Chỉ kiểm tra ở frontend:** request có thể được gửi trực tiếp tới API. Backend phải validation và authorization độc lập.

**Dùng regex để làm sạch mọi nội dung:** HTML, URL, JSON và văn bản có quy tắc khác nhau. Dùng parser, sanitizer hoặc encoder phù hợp định dạng.

**Tin nội dung đến từ người dùng đã đăng nhập:** tài khoản hợp lệ vẫn có thể gửi nội dung độc hại hoặc spam.

**Tin metadata do client gửi:** sender, tenant, role và moderation state phải được xác minh hoặc gán từ nguồn tin cậy.

**Lưu nội dung đã encode rồi dùng ở mọi nơi:** mỗi điểm xuất có ngữ cảnh riêng. Cần encode khi render theo đúng context.

**Chỉ kiểm tra phần mở rộng file:** Content-Type và filename có thể không phản ánh nội dung thực. Cần kiểm tra file theo chính sách.

**Bỏ qua queue và worker:** dữ liệu có thể được xử lý lại sau request ban đầu. Consumer cần validation, authorization và chống replay.

**Không giới hạn tài nguyên:** message dài, file lớn, archive hoặc số recipient cao có thể gây quá tải.

**Ghi toàn bộ message vào log:** tạo thêm bản sao dữ liệu nhạy cảm và mở rộng phạm vi rò rỉ.

**Không kiểm tra email và notification:** nội dung an toàn trên web vẫn có thể được render sai trong email hoặc preview.

**Không giữ provenance:** khi message được chuyển tiếp hoặc biến đổi, thiếu nguồn gốc sẽ làm khó điều tra.

## 21. Checklist rà soát message input

- [ ] Đã liệt kê mọi kênh nhận message và endpoint liên quan.
- [ ] Đã xác định sender, producer và ranh giới tin cậy.
- [ ] Schema, content type và version được định nghĩa.
- [ ] Validation thực hiện ở server side.
- [ ] Trường nhạy cảm và metadata do server quản lý không bị client ghi đè.
- [ ] Quyền gửi và đọc được kiểm tra theo hội thoại, tenant và tài nguyên.
- [ ] Unicode, encoding và normalization có quy tắc nhất quán.
- [ ] Rich text/Markdown có allowlist và sanitizer phù hợp.
- [ ] Output được encode theo từng ngữ cảnh hiển thị.
- [ ] Truy vấn dữ liệu dùng parameter binding hoặc API an toàn.
- [ ] Nội dung không được nối trực tiếp vào command hoặc template engine.
- [ ] URL preview và tích hợp ngoài có kiểm soát SSRF.
- [ ] File được kiểm tra loại, kích thước, số lượng và nội dung.
- [ ] Archive và media có giới hạn giải nén, thời gian và tài nguyên.
- [ ] Rate limit, quota và backpressure được cấu hình.
- [ ] Queue/webhook có xác thực nguồn, schema và chống replay.
- [ ] Retry, idempotency và dead-letter được quản lý.
- [ ] AI hoặc automation coi message là dữ liệu không tin cậy.
- [ ] Log lưu metadata cần thiết và che dữ liệu nhạy cảm.
- [ ] Các điểm hiển thị web, mobile, email, search và dashboard đã được rà soát.
- [ ] Có owner, evidence và lịch review.
- [ ] Kiểm thử dùng dữ liệu giả và nằm trong phạm vi được phê duyệt.

## 22. Kết luận

Message input là một phần quan trọng của input attack surface vì nội dung có thể đi qua nhiều parser, service, worker và điểm hiển thị trước khi kết thúc vòng đời. Rủi ro không chỉ nằm ở nơi người dùng nhập dữ liệu mà còn ở mọi thành phần lưu, biến đổi, tìm kiếm, gửi lại hoặc diễn giải thông điệp.

Quản lý hiệu quả cần xác định nguồn gốc và ranh giới tin cậy, định nghĩa schema, validation ở server side, phân quyền theo tài nguyên, giới hạn kích thước và tần suất, bảo vệ file, xử lý rich text đúng cách và encode tại điểm xuất. Cần kiểm tra cả đường đồng bộ lẫn bất đồng bộ, giữ provenance, giảm dữ liệu nhạy cảm trong log và theo dõi các side effect. Khi các kiểm soát này được áp dụng nhất quán, message input có thể phục vụ nghiệp vụ mà vẫn giữ được khả năng truy vết và kiểm soát rủi ro.

## Thuật ngữ cần nhớ

- **Message input:** dữ liệu thông điệp được gửi vào ứng dụng hoặc hệ thống xử lý.
- **Attack surface:** tập hợp điểm vào và đường tương tác có thể bị tác động.
- **Trust boundary:** ranh giới giữa các thành phần hoặc nguồn có mức tin cậy khác nhau.
- **Validation:** kiểm tra dữ liệu có đáp ứng schema và quy tắc nghiệp vụ.
- **Normalization:** chuẩn hóa cách biểu diễn dữ liệu.
- **Sanitization:** loại bỏ hoặc chuyển đổi cấu trúc không được phép trong định dạng cụ thể.
- **Output encoding:** mã hóa dữ liệu theo ngữ cảnh trước khi hiển thị.
- **XSS:** lỗi cho phép nội dung không tin cậy tác động tới trình duyệt khi được render không an toàn.
- **Injection:** tình huống dữ liệu bị diễn giải thành cú pháp hoặc chỉ thị.
- **Idempotency:** khả năng xử lý một yêu cầu lặp lại mà không tạo thêm side effect ngoài dự kiến.
- **Dead-letter queue:** hàng đợi chứa message không thể xử lý sau các lần thử theo chính sách.
- **Provenance:** thông tin nguồn gốc và lịch sử biến đổi của dữ liệu.
- **Backpressure:** cơ chế điều tiết đầu vào khi hệ thống xử lý gần hoặc vượt khả năng.

