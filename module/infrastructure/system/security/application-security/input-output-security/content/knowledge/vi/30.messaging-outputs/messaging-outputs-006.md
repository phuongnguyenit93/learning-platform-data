# Dead-letter queue không được làm lộ dữ liệu

Dead-letter queue (DLQ) là nơi hệ thống chuyển những message không thể xử lý thành công sau một số lần thử lại hoặc sau khi hết thời hạn xử lý. DLQ giúp đội vận hành điều tra lỗi và đưa message trở lại luồng xử lý khi nguyên nhân đã được khắc phục. Tuy nhiên, message bị lỗi vẫn có thể chứa dữ liệu khách hàng, thông tin xác thực hoặc dữ liệu nghiệp vụ nhạy cảm. Việc chuyển message sang DLQ không làm dữ liệu đó trở nên an toàn hơn.

Một DLQ thường có thời gian lưu lâu hơn queue chính, có thêm người vận hành hoặc công cụ giám sát truy cập, và hỗ trợ xem, tải xuống hoặc phát lại message. Vì vậy, DLQ là một điểm lưu trữ và xuất dữ liệu cần được bảo vệ như các hệ thống xử lý dữ liệu khác. Mục tiêu là giữ đủ thông tin để chẩn đoán và xử lý lại message, đồng thời giới hạn dữ liệu được lưu, người có thể đọc và nơi dữ liệu có thể xuất hiện.

## 1. Vì sao DLQ có thể trở thành điểm rò rỉ dữ liệu

Một luồng xử lý phổ biến có dạng:

```mermaid
flowchart LR
    P[Producer] --> Q[Queue chính]
    Q --> C[Consumer]
    C -->|Thử lại có giới hạn| Q
    C -->|Hết lần thử hoặc lỗi không thể phục hồi| D[Dead-letter queue]
    D --> O[Công cụ vận hành]
    D --> R[Quy trình phát lại]
```

Message đi vào DLQ có thể mang theo toàn bộ body, headers, attributes và thông tin lỗi. Các trường này có thể chứa:

- Dữ liệu cá nhân, địa chỉ, số điện thoại, thông tin đơn hàng hoặc nội dung người dùng gửi.
- Access token, API key, cookie, mật khẩu tạm thời, chữ ký hoặc header xác thực được producer đính kèm nhầm.
- Dữ liệu nội bộ như câu truy vấn, tên bảng, đường dẫn tệp, cấu trúc hệ thống hoặc thông tin định tuyến.
- Nội dung do người dùng kiểm soát có thể chứa HTML, JavaScript, ký tự điều khiển hoặc chuỗi được tạo để gây lỗi khi hiển thị.
- Stack trace và thông báo exception có thể lặp lại một phần payload hoặc tiết lộ chi tiết triển khai.

Rủi ro thường xuất hiện ở nhiều chặng: quyền đọc DLQ quá rộng, bảng điều khiển hiển thị nguyên body, log ghi lại message khi xử lý thất bại, bản export được gửi sang hệ thống hỗ trợ, hoặc công cụ replay lưu bản sao không có thời hạn. Một bản sao message trong DLQ vẫn chịu cùng yêu cầu bảo mật và thời hạn lưu như dữ liệu gốc.

## 2. Xác định dữ liệu nào thực sự cần giữ

Trước khi thiết kế DLQ, hãy xác định mục đích của từng trường dữ liệu. Để chẩn đoán, thường chỉ cần mã lỗi ổn định, số lần thử, thời điểm thất bại và một mã tham chiếu có thể tra cứu. Để phát lại, hệ thống có thể cần payload gốc và một phần metadata định tuyến. Hai mục đích này không nhất thiết phải dùng cùng một bản ghi hiển thị cho mọi người.

Phân loại tối thiểu các thành phần sau:

| Thành phần | Câu hỏi cần đặt ra | Cách xử lý phù hợp |
|---|---|---|
| Body của message | Có dữ liệu cá nhân, bí mật hoặc dữ liệu nghiệp vụ nhạy cảm không? | Chỉ giữ khi cần cho replay; mã hóa và giới hạn quyền đọc. |
| Headers và attributes | Có token, cookie, chữ ký hoặc thông tin định danh không? | Dùng allowlist; loại bỏ thông tin xác thực và trường không cần thiết. |
| Metadata định tuyến | Có cần topic, partition, offset, schema version hoặc tenant không? | Chỉ giữ các trường cần cho vận hành; bảo vệ metadata có thể tiết lộ cấu trúc nội bộ. |
| Chi tiết lỗi | Exception có thể chứa payload, câu truy vấn hoặc bí mật không? | Ghi mã lỗi và loại lỗi đã chuẩn hóa; không đưa nguyên văn exception vào bản ghi phổ thông. |
| Trace và correlation ID | Có thể liên kết dữ liệu qua nhiều hệ thống không? | Dùng mã tham chiếu phù hợp và giới hạn quyền tra cứu. |

Không giả định rằng dữ liệu trong queue nội bộ luôn đáng tin cậy. Message có thể đến từ producer bị xâm nhập, client lỗi hoặc dữ liệu đầu vào được tạo có chủ đích để gây lỗi. Consumer DLQ, công cụ quản trị và màn hình xem message đều phải xử lý nội dung này như dữ liệu không tin cậy.

## 3. Tách bản ghi vận hành khỏi payload cần phát lại

Một thiết kế an toàn thường tách phần metadata phục vụ vận hành khỏi payload gốc. Bản ghi DLQ có thể chỉ chứa mã tham chiếu đến payload được lưu trong vùng lưu trữ riêng, có mã hóa và kiểm soát truy cập. Ví dụ:

```json
{
  "dlqVersion": 1,
  "eventId": "evt_01JEXAMPLE",
  "source": {
    "destination": "orders.v2",
    "partition": 3,
    "offset": 1842
  },
  "schemaVersion": "2",
  "failedAt": "2026-12-12T10:30:00Z",
  "attemptCount": 5,
  "failure": {
    "code": "SCHEMA_VALIDATION_FAILED",
    "retryable": false
  },
  "payloadHandle": "ph_7f3a9c"
}
```

`payloadHandle` ở ví dụ trên là mã tham chiếu nội bộ, không phải URL công khai hay quyền truy cập. Dịch vụ lấy payload phải xác thực người gọi, kiểm tra quyền trên đúng message hoặc tenant, ghi audit và chỉ trả dữ liệu khi được phép. Không tạo URL tải xuống công khai hoặc signed URL có thời hạn quá dài chỉ để tiện cho bảng điều khiển.

Nếu yêu cầu replay buộc phải giữ nguyên payload, có thể lưu payload trong DLQ với các biện pháp bảo vệ tương đương vùng lưu trữ nhạy cảm. Nếu dùng kho lưu trữ riêng, cần bảo đảm tham chiếu và payload có cùng vòng đời: khi hết hạn hoặc bị xóa, cả metadata lẫn payload đều phải được xử lý nhất quán. Không để lại object mồ côi chỉ vì message trong queue đã hết TTL.

Một số nguyên tắc khi tạo envelope DLQ:

- Chỉ sao chép các header được cho phép rõ ràng. Loại bỏ `Authorization`, `Cookie`, `Set-Cookie`, API key và các trường chứa chữ ký hoặc credential.
- Ưu tiên mã lỗi cố định như `SCHEMA_VALIDATION_FAILED` thay cho nội dung exception tùy ý.
- Không đưa body, token hoặc dữ liệu cá nhân vào tên queue, object key, tên tệp export hay nhãn metric.
- Chỉ thêm tenant ID, user ID, trace ID hoặc correlation ID khi quy trình thực sự cần; xem chúng là metadata có thể nhạy cảm và áp dụng quyền truy cập tương ứng.
- Không dùng hash không có khóa để che dữ liệu có miền giá trị nhỏ, chẳng hạn số điện thoại hoặc mã định danh dễ đoán. Nếu cần đối chiếu, cân nhắc HMAC với khóa được quản lý riêng.

## 4. Redaction, sanitization và output encoding có vai trò khác nhau

Khi người vận hành cần xem message, hãy tạo một bản xem an toàn thay vì mặc định hiển thị payload gốc. Có thể dùng allowlist để chỉ hiển thị mã sự kiện, loại nghiệp vụ, mã lỗi và một số trường đã được phê duyệt. Các trường nhạy cảm nên được ẩn hoặc thay bằng dấu che; dữ liệu đầu vào có ký tự điều khiển cần được làm sạch để tránh giả mạo dòng log hoặc phá vỡ giao diện.

Ba thao tác sau giải quyết ba vấn đề khác nhau:

1. **Redaction hoặc masking** loại bỏ hay che giá trị nhạy cảm khỏi bản xem, log và bản export. Đây là cách giảm dữ liệu được tiết lộ; nó không làm payload gốc trở nên an toàn và không thay thế kiểm soát truy cập.
2. **Sanitization** tạo ra biểu diễn phù hợp cho một mục đích cụ thể, chẳng hạn bỏ ký tự điều khiển khỏi trường thông báo lỗi hoặc chỉ cho phép một tập trường được hiển thị. Không nên sửa payload gốc theo cách làm hỏng dữ liệu cần replay.
3. **Output encoding** biến dữ liệu thành dạng an toàn với đúng ngữ cảnh đầu ra. Một chuỗi an toàn trong JSON chưa chắc an toàn khi được chèn vào HTML hoặc JavaScript.

Áp dụng encoding theo nơi dữ liệu DLQ được xuất:

| Ngữ cảnh đầu ra | Cách xử lý |
|---|---|
| HTML dashboard | Dùng template có auto-escape hoặc API DOM an toàn; không gắn message vào `innerHTML`. |
| JavaScript | Tránh nội suy trực tiếp message vào mã script; truyền dữ liệu qua cơ chế serialize an toàn và API dữ liệu phù hợp. |
| JSON API | Dùng JSON serializer của framework; không tự nối chuỗi để tạo JSON. Serialization chỉ bảo vệ cấu trúc JSON, không che dữ liệu nhạy cảm. |
| URL | Không đặt payload hoặc bí mật trong query string. Dùng mã tham chiếu và encode từng thành phần URL khi cần. |
| Shell hoặc lệnh vận hành | Không ghép nội dung message vào chuỗi lệnh. Dùng API truyền tham số tách biệt và danh sách lệnh được cho phép. |
| Log | Dùng structured logging với trường đã allowlist; loại bỏ CR/LF và ký tự điều khiển khỏi dữ liệu hiển thị. Không ghi nguyên body hoặc exception có thể chứa body. |

Ví dụ, log nên ghi nhận sự kiện và mã lỗi thay vì payload:

```python
logger.warning(
    "message_moved_to_dlq",
    extra={
        "event_id": event_id,
        "source_destination": source_destination,
        "failure_code": failure_code,
        "attempt_count": attempt_count,
    },
)
```

Tránh các dạng như `logger.error("failed message: %s", message)` hoặc ghi `str(exception)` một cách mặc định. Exception có thể chứa dữ liệu đầu vào, câu truy vấn hoặc credential. Nếu cần chẩn đoán sâu, hãy gửi chi tiết đã được lọc tới hệ thống log có quyền truy cập và thời hạn lưu phù hợp.

## 5. Giới hạn quyền đọc, ghi, xóa và replay

Quyền với DLQ nên được chia theo nhiệm vụ. Producer chỉ cần quyền gửi vào luồng của nó; consumer chỉ cần đọc queue liên quan; dịch vụ quản trị cần các quyền cụ thể để xem metadata, lấy payload, xóa hoặc replay. Không cấp quyền quản trị broker rộng cho mọi người có nhiệm vụ hỗ trợ.

Các kiểm soát cần có:

- Dùng service identity riêng cho từng ứng dụng và môi trường. Tránh dùng chung một credential giữa producer, consumer và công cụ vận hành.
- Áp dụng ACL hoặc IAM ở mức queue/topic và kho payload. Quyền đọc metadata không tự động đồng nghĩa với quyền tải payload gốc.
- Tách quyền `read`, `inspect`, `export`, `delete` và `replay` nếu nền tảng hỗ trợ. Chỉ cấp quyền cần thiết cho vai trò cụ thể.
- Giữ ranh giới tenant khi đọc, tìm kiếm, export và replay. Không để một operator hoặc consumer có thể truy cập payload của tenant khác chỉ bằng cách thay một mã tham chiếu.
- Bảo vệ bảng điều khiển bằng xác thực mạnh, phiên làm việc có thời hạn và audit. Hạn chế export hàng loạt; ghi nhận ai đã xem hoặc tải payload nhạy cảm.
- Mã hóa dữ liệu khi truyền và khi lưu. Quản lý khóa riêng cho vùng dữ liệu nhạy cảm, giới hạn quyền dùng khóa và có quy trình xoay vòng, thu hồi khóa.

Nếu cần quyền khẩn cấp để xử lý sự cố, hãy dùng quy trình cấp quyền tạm thời có lý do, thời hạn và audit. Quyền khẩn cấp không nên trở thành quyền thường trực.

## 6. Đặt thời hạn lưu và xử lý xóa dữ liệu

DLQ không nên giữ message vô thời hạn chỉ vì chưa có người xử lý. Xác định thời hạn dựa trên nhu cầu điều tra, thời gian khắc phục, yêu cầu nghiệp vụ và nghĩa vụ lưu trữ. Đặt TTL cho queue và lifecycle policy cho kho payload; theo dõi cả bản sao trong backup, export và hệ thống log.

Khi hết thời hạn, xóa payload gốc và metadata liên quan theo chính sách. Khi có yêu cầu xóa dữ liệu cá nhân, quy trình phải tính đến bản sao đang nằm trong DLQ và các kho payload phụ trợ. Nếu cần giữ lại bằng chứng sự cố hoặc dữ liệu theo yêu cầu pháp lý, ghi rõ lý do, phạm vi, người phê duyệt và thời điểm xem xét lại.

Không kéo dài thời hạn lưu chỉ vì replay chưa được thực hiện. Nếu cần giữ một message lâu hơn, phải có lý do cụ thể và quyền truy cập vẫn bị giới hạn trong toàn bộ thời gian đó.

## 7. Phát lại message một cách có kiểm soát

Replay là thao tác đưa message lỗi trở lại một luồng xử lý. Nó có thể tạo đơn hàng trùng, gửi lại thông báo, kích hoạt thanh toán hoặc thực hiện một tác động nghiệp vụ khác. Công cụ replay cần áp dụng các kiểm soát sau:

1. Xác thực người hoặc service yêu cầu replay và kiểm tra quyền trên đúng message, tenant và đích nhận.
2. Hiển thị bản xem đã redaction; chỉ lấy payload gốc khi bước xử lý được phép và có audit.
3. Kiểm tra schema version, định dạng và quy tắc validation hiện hành. Không coi message đã từng được hệ thống chấp nhận là dữ liệu đáng tin cậy.
4. Dùng idempotency key hoặc cơ chế chống xử lý trùng phù hợp với nghiệp vụ; giới hạn số lượng và tốc độ replay.
5. Chỉ cho phép destination đã cấu hình. Không để người dùng nhập tùy ý tên topic, URL, shell command hoặc tham số định tuyến.
6. Ghi lại người yêu cầu, người phê duyệt nếu có, message ID, destination, thời điểm và kết quả. Không ghi payload nhạy cảm vào audit log.

Không phát lại hàng loạt chỉ dựa trên một thông báo lỗi chung. Trước tiên cần xác định nguyên nhân, sửa consumer hoặc dữ liệu, thử với phạm vi nhỏ và quan sát kết quả. Với thao tác có tác động lớn, quy trình có thể yêu cầu phê duyệt bổ sung theo chính sách vận hành.

## 8. Giám sát mà không thu thập payload

Giám sát DLQ nên tập trung vào tín hiệu vận hành: số message, tốc độ tăng, tuổi của message lâu nhất, nhóm mã lỗi, số lần thử và thời gian xử lý. Những chỉ số này thường đủ để phát hiện consumer ngừng hoạt động, lỗi schema hoặc một đợt poison message.

Không dùng body, email, số điện thoại, token hoặc mã định danh cá nhân làm metric label. Không đính kèm toàn bộ message vào trace span. Dùng event ID hoặc correlation ID đã được kiểm soát để liên kết tới bản ghi có quyền truy cập. Đặt cảnh báo khi DLQ tăng bất thường, message sắp hết hạn hoặc payload tham chiếu không còn tồn tại.

## 9. Khi phát hiện DLQ đã làm lộ dữ liệu

Nếu phát hiện người không có quyền đã đọc, tải xuống hoặc export message, hãy xử lý như một sự cố rò rỉ dữ liệu:

- Giới hạn ngay quyền truy cập, tắt export hoặc replay có nguy cơ tiếp tục phát tán và bảo toàn audit log cần cho điều tra.
- Xác định queue, tenant, khoảng thời gian, loại trường dữ liệu và các bản sao có thể đã được tạo trong log, dashboard, export hoặc backup.
- Thu hồi hoặc xoay vòng credential, token và khóa có khả năng đã bị lộ; đánh giá việc xóa hoặc mã hóa lại các bản sao còn tồn tại.
- Thực hiện quy trình thông báo và xử lý sự cố của tổ chức dựa trên loại dữ liệu, phạm vi ảnh hưởng và nghĩa vụ áp dụng.
- Khắc phục nguyên nhân gốc, kiểm tra lại quyền, chính sách lưu trữ và cách hiển thị trước khi mở lại chức năng vận hành.

## 10. Checklist trước khi đưa DLQ vào vận hành

- [ ] Đã xác định trường nào cần cho chẩn đoán và trường nào cần cho replay.
- [ ] Header xác thực, cookie, token và bí mật không bị sao chép vào bản ghi DLQ phổ thông.
- [ ] Payload nhạy cảm được mã hóa, có quyền đọc riêng và thời hạn lưu rõ ràng.
- [ ] Bản xem, log, trace, metric và export không chứa nguyên payload hoặc exception chưa lọc.
- [ ] Dashboard áp dụng sanitization và output encoding theo đúng ngữ cảnh HTML, JavaScript, URL hoặc JSON.
- [ ] Quyền đọc, tải payload, export, xóa và replay được giới hạn, có audit và ranh giới tenant.
- [ ] Replay kiểm tra schema, validation, destination, idempotency và giới hạn tốc độ.
- [ ] TTL, backup, object lifecycle và quy trình xóa dữ liệu được đồng bộ.
- [ ] Có cảnh báo khi DLQ tăng bất thường, message tồn đọng lâu hoặc payload tham chiếu bị mất.

DLQ chỉ hỗ trợ vận hành an toàn khi dữ liệu trong đó được quản lý như dữ liệu đang hoạt động của ứng dụng. Hãy giữ metadata tối thiểu để tìm và phân loại lỗi, bảo vệ payload gốc theo đúng mức nhạy cảm, và kiểm soát mọi nơi message có thể được xem, ghi log, export hoặc phát lại.
