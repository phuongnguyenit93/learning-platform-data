# Giới hạn size, depth và retry poison message

Message queue và event stream giúp tách producer khỏi consumer, hấp thụ tải đột biến và xử lý công việc bất đồng bộ. Tuy nhiên, message không tin cậy vẫn có thể làm parser cạn bộ nhớ, tạo cấu trúc lồng quá sâu, kích hoạt xử lý quá tốn kém hoặc khiến consumer liên tục thất bại. Một message lỗi được giao lại vô hạn có thể chiếm worker, làm chậm cả partition và tạo vòng lặp retry không có điểm dừng.

Trong phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, bài học thuộc chương **Output cho message** và tập trung vào ba lớp kiểm soát liên quan: giới hạn kích thước message, giới hạn độ sâu/độ phức tạp cấu trúc, và retry có giới hạn cho poison message. Producer cần phát message theo contract có ngân sách rõ; consumer phải kiểm tra trước khi thực hiện side effect; retry phải phân biệt lỗi tạm thời với lỗi vĩnh viễn; message không thể xử lý cần được cách ly và điều tra có kiểm soát.

## 1. Message hợp lệ về cú pháp vẫn có thể gây cạn tài nguyên

Message có thể là JSON, Avro, Protobuf, XML, CloudEvents hoặc một envelope riêng. Parser chấp nhận được định dạng không đồng nghĩa payload an toàn. Các rủi ro thường gặp:

- Message có kích thước lớn làm tăng network I/O, memory allocation, serialization/deserialization time và chi phí lưu trữ.
- Một object lồng rất sâu có thể làm parser đệ quy vượt stack hoặc khiến bước validation tốn CPU.
- Một array chứa quá nhiều item có thể kích hoạt hàng nghìn truy vấn hoặc tác vụ downstream.
- Một field string rất dài có thể làm tăng chi phí decode, copy, log, index và xử lý nghiệp vụ.
- Payload nén nhỏ nhưng giải nén thành dữ liệu rất lớn có thể gây memory/disk exhaustion.
- Một batch chứa nhiều record nhỏ có thể vượt ngân sách tổng dù từng record riêng lẻ hợp lệ.
- Một message sai schema hoặc thiếu dữ liệu bắt buộc có thể thất bại lặp lại ở mọi lần delivery.
- Một message kích hoạt lỗi deterministic trong consumer có thể liên tục crash worker hoặc làm nghẽn partition.

Message broker thường có giới hạn riêng về message size, batch size, header/property size, retention và thời gian xử lý. Giới hạn của broker là lớp bảo vệ quan trọng, nhưng không thay thế validation ở producer và consumer. Một message nằm dưới broker limit vẫn có thể vượt ngân sách nghiệp vụ hoặc làm downstream cạn tài nguyên.

## 2. Đặt ngân sách cho toàn bộ message envelope

Không chỉ đếm payload body. Một message có thể chứa headers, attributes, key, metadata, schema identifier, trace context và phần framing của broker. Hãy định nghĩa rõ ngân sách:

| Giới hạn | Đo lường | Mục đích |
|---|---|---|
| Wire/message bytes | Tổng byte message theo cách broker tính | Giới hạn dữ liệu truyền và lưu trữ. |
| Payload bytes | Byte của payload trước hoặc sau serialization theo contract | Giới hạn nội dung ứng dụng. |
| Decoded bytes | Kích thước sau giải nén/giải mã | Ngăn payload nén nhỏ nhưng bung ra lớn. |
| Header/property count | Số metadata field | Ngăn quá nhiều thuộc tính nhỏ. |
| Header/property bytes | Tổng byte key/value metadata và giới hạn từng giá trị | Ngăn metadata quá lớn hoặc log amplification. |
| Nesting depth | Số tầng object/array hoặc cấu trúc lồng | Ngăn parser và validator xử lý cấu trúc quá sâu. |
| Token/node count | Tổng token hoặc node sau parse | Giới hạn độ phức tạp cú pháp. |
| Array/collection count | Số phần tử mỗi collection và tổng phần tử | Giới hạn fan-out và xử lý downstream. |
| String length | Độ dài mỗi key/value string | Ngăn một field riêng lẻ quá lớn. |
| Total string bytes | Tổng byte của mọi key/value string | Giới hạn bộ nhớ văn bản và chi phí xử lý. |
| Processing time | Thời gian parse và xử lý một message | Ngăn một message chiếm worker quá lâu. |
| Fan-out budget | Số job, query hoặc message con được tạo | Giới hạn tác động lan truyền. |

Ghi rõ đơn vị đếm và thời điểm đo: byte trên wire, byte sau giải nén, số code point hay số byte UTF-8, depth tính root là 0 hay 1, token count có tính key và delimiter không. Producer, broker adapter, parser và consumer cần hiểu cùng một contract để không có tầng nào kiểm tra một biểu diễn khác với tầng sử dụng.

### 2.1. Giới hạn theo use case

Không có một ngưỡng phù hợp cho mọi message. Event cập nhật trạng thái có thể chỉ cần vài kilobyte; một message import batch có thể lớn hơn nhưng cần streaming, quota và xử lý theo chunk. Hãy xác định ngân sách theo:

- Schema và trường dữ liệu cần thiết.
- Số record hoặc item tối đa trong một message.
- Chi phí xử lý và fan-out downstream.
- Giới hạn của broker, client library và service nhận.
- Kích thước p95/p99 của traffic hợp lệ.
- Dung lượng memory/CPU dành cho mỗi consumer concurrency.

Chọn ngưỡng thấp nhất đáp ứng use case với khoảng dự phòng có căn cứ. Không tăng broker maximum message size chỉ để một producer gửi payload bất thường; xem xét phân trang, chunking, object storage hoặc event tham chiếu đến dữ liệu lớn.

## 3. Giới hạn kích thước ở producer, broker và consumer

### 3.1. Producer

Producer nên kiểm tra schema và ngân sách trước khi publish:

1. Tạo payload từ DTO hoặc event model có allowlist field.
2. Kiểm tra type, range, string length, collection count và quan hệ giữa field.
3. Serialize theo schema version đã công bố.
4. Đo kích thước byte của serialized payload và metadata.
5. Nếu có compression, kiểm tra cả kích thước trước và sau nén theo hợp đồng.
6. Từ chối hoặc chia nhỏ payload vượt ngân sách; không âm thầm cắt dữ liệu.
7. Ghi metric về kích thước và kết quả publish, không log toàn bộ payload.

Không chỉ kiểm tra số ký tự trước serialization. UTF-8 có số byte khác số code point; escaping JSON có thể làm payload lớn hơn; envelope và metadata cũng chiếm dung lượng. Hãy đo byte trên representation mà producer thực sự gửi.

### 3.2. Broker và transport

Cấu hình broker limit để chặn message quá lớn trước khi chúng chiếm tài nguyên sâu hơn. Xem xét:

- Maximum message size hoặc record batch size.
- Maximum request size của producer và fetch size của consumer.
- Maximum header/property size nếu broker hỗ trợ.
- Quota theo producer, tenant, topic hoặc account.
- Retention và dung lượng lưu trữ của queue/topic.
- Giới hạn batch để một lần fetch không lấy quá nhiều dữ liệu vào memory.

Tên cấu hình và semantics khác nhau giữa các broker. Một giới hạn có thể áp dụng cho từng message, batch hoặc request chứa nhiều message. Đọc tài liệu đúng phiên bản broker/client đang chạy và kiểm thử trường hợp sát ngưỡng. Không giả định setting tên max message size luôn đo cùng một đơn vị ở mọi nền tảng.

### 3.3. Consumer

Consumer cần kiểm tra lại message nhận được vì:

- Message có thể đến từ producer cũ, producer khác hoặc integration ngoài quyền kiểm soát.
- Broker limit có thể cao hơn ngân sách của một consumer cụ thể.
- Message có thể được replay từ topic cũ hoặc DLQ.
- Schema và policy có thể đã thay đổi sau khi message được tạo.
- Message nén có thể lớn lên sau giải nén.

Áp dụng giới hạn trước khi materialize toàn bộ payload nếu parser hỗ trợ streaming. Nếu client library đã buffer message, đặt fetch/batch limit và concurrency phù hợp để tổng memory vẫn nằm trong ngân sách. Không dựa vào producer validation như lớp bảo vệ duy nhất.

## 4. Giới hạn depth, token và số phần tử

### 4.1. Nesting depth

JSON/XML hoặc một schema có cấu trúc lồng có thể tạo ra nhiều tầng object, array hoặc element. Đặt max depth theo contract. Từ chối message vượt giới hạn trước khi gọi các hàm đệ quy hoặc chuyển dữ liệu vào business logic.

Depth cần được định nghĩa nhất quán: root object/array tính là tầng 1 hay 0; element XML và object member có tăng depth không; map/list lồng được đếm như thế nào. Nếu parser và validator dùng quy ước khác nhau, một payload có thể vượt limit ở tầng sau dù đã qua tầng trước.

### 4.2. Token và node count

Một message có thể nông nhưng chứa rất nhiều token. Ví dụ một array gồm hàng nghìn object nhỏ tạo số lượng key/value và node rất lớn. Giới hạn token count, total node và total property để kiểm soát tổng độ phức tạp.

Với parser streaming, tăng bộ đếm khi đọc token và dừng ngay khi vượt ngưỡng. Với parser tạo toàn bộ cây object, kiểm tra sau parse chỉ bảo vệ business layer; parser có thể đã tiêu tốn memory trước đó. Kết hợp byte limit với parser có max depth/token nếu cần bảo vệ parse phase.

### 4.3. Array, map và collection

Giới hạn số phần tử trong từng array/map và tổng số phần tử của toàn message. Giới hạn tổng giúp ngăn payload chia thành nhiều collection nhỏ để vượt qua limit cục bộ. Kiểm tra cả số key trong object, số record trong batch và số phần tử lồng.

Không chỉ dựa vào số phần tử: một array 100 item với mỗi item có hàng nghìn field vẫn có thể quá lớn. Kết hợp item count với node count, property count, string bytes và payload bytes.

### 4.4. String và number

Giới hạn độ dài mỗi key/value string và tổng string bytes. Định nghĩa độ dài theo byte UTF-8 hoặc code point phù hợp với contract; vẫn cần byte limit để kiểm soát memory. Với number, giới hạn range, số chữ số và precision. Không parse ID lớn hoặc số tiền qua kiểu floating point có thể mất chính xác; dùng representation phù hợp với contract.

## 5. Compression và payload expansion

Compression giảm byte truyền nhưng không nhất thiết giảm chi phí sau giải nén. Một message nén nhỏ có thể tạo ra payload lớn, nhiều record hoặc cấu trúc sâu. Nếu broker/client hỗ trợ compression:

- Đặt giới hạn compressed bytes và decoded bytes.
- Dừng giải nén khi decoded size vượt ngân sách.
- Đặt giới hạn tỷ lệ nén hoặc số output bytes theo khả năng thư viện.
- Đặt timeout và concurrency limit cho decompression.
- Không giải nén toàn bộ vào memory nếu có thể xử lý streaming.
- Kiểm tra schema và cấu trúc sau giải nén trước khi side effect.

Nếu payload chứa base64 hoặc archive bên trong message, giới hạn cả encoded và decoded size. Không giả định một message dưới broker limit thì file/archive bên trong cũng an toàn. Với dữ liệu lớn, cân nhắc lưu object ở object storage và gửi message chứa object ID, checksum, content type đã xác minh và metadata tối thiểu.

## 6. Batch và chunking không được bỏ qua ngân sách tổng

Chia một payload lớn thành nhiều message có thể giúp streaming và retry theo phần, nhưng tạo thêm vấn đề về thứ tự, tính đầy đủ và tổng tài nguyên:

- Giới hạn số chunk trên một job và tổng bytes của cả job.
- Có chunk ID, sequence number và total count hoặc manifest được xác thực.
- Giới hạn thời gian chờ đủ chunk; dọn dữ liệu tạm hết hạn.
- Kiểm tra duplicate, missing chunk và chunk đến sai thứ tự theo contract.
- Không commit kết quả cuối trước khi xác minh đủ dữ liệu nếu use case yêu cầu all-or-nothing.
- Áp quota theo tenant để một job không chiếm toàn bộ storage hoặc worker.

Không gửi hàng nghìn message con cho một request mà không giới hạn fan-out. Chunking chỉ phân chia chi phí; nó không xóa bỏ tổng ngân sách xử lý.

## 7. Poison message là gì?

Poison message là message khiến consumer liên tục không thể xử lý thành công. Nó có thể gây lỗi deterministic hoặc kích hoạt lỗi ở một dependency. Các nguyên nhân thường gặp:

- Payload sai schema, thiếu field bắt buộc hoặc chứa type không hợp lệ.
- Payload vượt size/depth/item limit.
- Giá trị nghiệp vụ không thể chấp nhận hoặc tham chiếu đến resource không tồn tại.
- Nội dung làm parser hoặc thư viện xử lý file ném exception.
- Một bug deterministic trong consumer luôn thất bại với một input cụ thể.
- Message không tương thích với version consumer đang chạy.
- Message chứa identifier hoặc trạng thái khiến downstream trả lỗi vĩnh viễn.

Không phải mọi lần xử lý thất bại đều là poison message. Database timeout, broker outage hoặc dịch vụ ngoài tạm thời không sẵn sàng thường là lỗi transient và có thể retry. Phân loại nguyên nhân trước khi quyết định retry hoặc cách ly.

## 8. Phân loại lỗi: retry hay không retry?

Retry chỉ hữu ích khi lần thử tiếp theo có cơ hội thành công. Retry một lỗi deterministic mà không thay đổi input hoặc code chỉ lặp lại cùng thất bại.

| Nhóm lỗi | Ví dụ | Hành động thường phù hợp |
|---|---|---|
| Transient infrastructure | Network timeout, connection reset, broker/database tạm unavailable | Retry có backoff và jitter, trong ngân sách thời gian. |
| Throttling | HTTP 429 hoặc broker/service báo quá tải | Tôn trọng Retry-After nếu có; backoff và giảm concurrency. |
| Conflict tạm thời | Optimistic concurrency conflict có thể thay đổi sau lần đọc mới | Retry có giới hạn nếu operation được thiết kế idempotent. |
| Invalid schema/data | JSON malformed, thiếu field bắt buộc, sai type | Không retry cùng message; cách ly/DLQ hoặc reject theo policy. |
| Resource limit | Message quá lớn, depth/item count vượt ngưỡng | Không retry cùng payload; DLQ hoặc quarantine để điều tra/producer sửa. |
| Authorization/policy | Actor/tenant không có quyền hoặc event vi phạm policy | Không retry để chờ quyền thay đổi; reject hoặc quarantine theo yêu cầu audit. |
| Deterministic application bug | Một input luôn làm parser hoặc business handler crash | Retry rất hạn chế nếu cần xác nhận; sau đó cách ly và cảnh báo. |
| Unknown error | Chưa phân loại được exception | Dùng retry budget bảo thủ, ghi telemetry và chuyển DLQ khi hết budget. |

Không phân loại chỉ dựa vào HTTP status hoặc exception name chung chung. Cần map lỗi theo client library, database driver và downstream contract. Nếu không chắc lỗi transient hay permanent, đặt retry budget nhỏ và quan sát; không để unknown error tạo vòng lặp vô hạn.

## 9. Retry có giới hạn với exponential backoff và jitter

Retry policy cần có:

- Maximum attempts hoặc maximum delivery count.
- Maximum elapsed retry time.
- Initial delay và maximum delay.
- Exponential backoff hoặc lịch delay phù hợp với broker.
- Jitter để nhiều consumer không retry đồng thời.
- Phân loại lỗi retryable/permanent.
- Cơ chế dừng khi dependency đang outage hoặc circuit breaker mở.
- Metric và log cho từng lần retry, không ghi payload nhạy cảm.

Một công thức backoff có thể dùng:

\[
d_n = \min(d_{\max}, d_0 \times 2^{n-1})
\]

Trong đó d0 là delay ban đầu, n là số lần retry tiếp theo và dmax là giới hạn delay. Có thể thêm full jitter bằng cách chọn delay thực tế ngẫu nhiên trong khoảng từ 0 đến d_n. Jitter tránh nhiều message cùng retry vào một thời điểm sau outage.

Ví dụ cấu hình minh họa: retry tối đa 5 lần, delay tăng từ vài giây đến vài phút, tổng thời gian retry không vượt một cửa sổ vận hành đã định. Đây không phải con số mặc định cho mọi hệ thống; chọn theo latency SLO, retention, business deadline và đặc tính dependency.

Không retry ngay lập tức trong vòng lặp nóng. Retry nhanh có thể làm outage nặng hơn, chiếm worker và tạo retry storm. Với broker có delayed delivery hoặc retry topic, dùng cơ chế native thay vì giữ worker ngủ trong thời gian dài.

## 10. Dead-letter queue và quarantine

Khi message đã vượt retry budget hoặc được phân loại là permanent failure, chuyển nó sang dead-letter queue (DLQ) hoặc quarantine stream theo policy. DLQ giữ bằng chứng và cho phép điều tra mà không chặn luồng message chính.

DLQ cần có:

- Reference đến message gốc hoặc payload được lưu an toàn.
- Original topic/queue, partition, offset hoặc message ID nếu broker cung cấp.
- Schema/event version và producer identity đã xác thực.
- Failure category, error code ổn định, attempt count và timestamp.
- Consumer/service version đã xử lý.
- Correlation/trace ID và processing stage.
- Retention, access control, encryption và audit cho thao tác đọc/replay.

Không ghi toàn bộ payload vào log thông thường. Payload trong DLQ vẫn là dữ liệu không tin cậy và có thể chứa token, thông tin cá nhân hoặc nội dung độc hại. Áp giới hạn kích thước, mã hóa khi lưu, quyền truy cập tối thiểu và chính sách retention. Nếu payload quá lớn, có thể lưu trong quarantine object storage với key ngẫu nhiên và chỉ để reference trong DLQ.

DLQ không phải thùng rác vô thời hạn. Cần owner, SLA điều tra, retention, quy trình xóa dữ liệu và tiêu chí đóng incident. Theo dõi độ tuổi message cũ nhất và số lượng tăng bất thường.

## 11. Quy trình xử lý poison message

Một quy trình thực tế:

1. Consumer nhận message và kiểm tra envelope, size và schema version.
2. Parse/validate cấu trúc với depth, token, collection và string limits.
3. Phân loại lỗi trước khi thực hiện side effect.
4. Nếu lỗi transient, retry theo policy và budget.
5. Nếu lỗi permanent hoặc đã hết budget, chuyển sang DLQ/quarantine.
6. Ack/commit message gốc chỉ sau khi việc xử lý hoặc chuyển DLQ đã được xác nhận bền vững theo semantics của broker.
7. Ghi metric, alert và metadata điều tra đã redact.
8. Người vận hành xác định nguyên nhân: producer bug, schema drift, consumer bug, dependency outage hay dữ liệu độc hại.
9. Sửa producer/consumer/schema hoặc dữ liệu theo quy trình có review.
10. Replay có chọn lọc sau khi xác minh; giữ khả năng idempotency và giới hạn tốc độ.

Không ack message gốc trước khi bản ghi DLQ hoặc trạng thái quarantine được ghi bền vững. Nếu hệ thống không có transaction atomic giữa broker và DLQ, cần thiết kế retry/duplicate-safe cho thao tác chuyển tiếp; nếu crash giữa publish DLQ và ack source, message có thể xuất hiện nhiều lần ở DLQ. Điều này chấp nhận được nếu DLQ có deduplication hoặc quy trình điều tra xử lý duplicate.

## 12. Ack, visibility timeout và redelivery

Broker có các mô hình delivery khác nhau:

- Với queue có visibility timeout/lease, message chưa ack có thể được giao lại khi lease hết hạn.
- Với stream/partition consumer, offset commit xác định tiến độ đã xử lý.
- Với subscription có ack deadline, consumer phải ack hoặc gia hạn lease trong giới hạn.

Nếu xử lý lâu hơn visibility timeout, message có thể được giao cho consumer khác trong khi lần xử lý đầu vẫn chạy. Điều này tạo duplicate side effect. Cấu hình timeout/lease dựa trên p99 processing time và gia hạn có kiểm soát; vẫn phải thiết kế idempotent vì redelivery có thể xảy ra do crash hoặc network ambiguity.

Ack chỉ sau khi side effect cần thiết đã commit hoặc được ghi vào transactional outbox/inbox. Không ack ngay khi bắt đầu xử lý. Với batch, xác định rõ ack từng message hay commit offset theo batch; một message lỗi không được làm mất những message chưa xử lý thành công.

## 13. Idempotency và chống xử lý lặp

Hầu hết message systems cung cấp at-least-once delivery hoặc có thể redeliver khi consumer không xác nhận. Vì vậy, consumer nên giả định một message có thể được xử lý nhiều lần.

Biện pháp:

- Dùng message ID hoặc idempotency key ổn định do producer tạo theo contract.
- Lưu processed marker trong cùng transaction với business side effect khi có thể.
- Đặt unique constraint để ngăn áp dụng cùng một event hai lần.
- Dùng inbox table hoặc deduplication store có TTL/retention phù hợp.
- Với external API, truyền idempotency key nếu provider hỗ trợ.
- Không dùng timestamp hiện tại hoặc random ID mới ở mỗi retry làm khóa dedup.
- Xác định semantics khi cùng ID nhưng payload khác nhau; thường cần coi là conflict và cảnh báo.

Ví dụ luồng database:

~~~text
BEGIN
  INSERT message_id vào inbox với unique constraint
  nếu đã tồn tại:
      bỏ qua side effect trùng
  nếu chưa tồn tại:
      cập nhật business data
      ghi outbox event nếu cần phát event tiếp
COMMIT
ACK message
~~~

Pseudocode này cần được triển khai trong một transaction phù hợp với database và broker. Nếu side effect nằm ngoài database, cần cơ chế idempotency riêng hoặc workflow/saga có trạng thái bền vững. Không tuyên bố exactly-once chỉ vì broker có tính năng giao nhận đặc biệt; semantics end-to-end còn phụ thuộc transaction và downstream.

## 14. Retry topic, ordering và partition

Retry có thể làm thay đổi thứ tự xử lý. Nếu event B phụ thuộc event A nhưng A bị retry sang queue khác, B có thể được xử lý trước. Với partitioned stream, một message lỗi có thể chặn partition nếu consumer không thể tiến offset; chuyển message sang retry topic có thể giải phóng partition nhưng cần bảo đảm ordering semantics.

Trước khi chọn retry topic:

- Xác định thứ tự có quan trọng theo key, aggregate hoặc partition không.
- Chọn retry delay tiers và maximum attempts rõ ràng.
- Giữ original message key và correlation metadata nếu cần.
- Không để retry topic tạo vòng lặp giữa các topic.
- Có maximum age/deadline; message hết hạn không nên replay như thể còn mới.
- Định nghĩa cách xử lý event đến sau khi event trước vào DLQ.

Nếu ordering là invariant nghiệp vụ, có thể cần pause partition, giữ các event sau trong buffer có giới hạn hoặc chuyển cả nhóm liên quan sang quy trình recovery. Không đánh đổi tính đúng dữ liệu chỉ để consumer tiếp tục chạy.

## 15. Replay DLQ an toàn

Replay là một thao tác vận hành có thể tạo side effect lần nữa. Chỉ replay sau khi:

1. Xác định nguyên nhân gốc và xác nhận đã sửa producer, consumer hoặc dữ liệu.
2. Kiểm tra message vẫn còn hợp lệ theo schema và security policy hiện tại.
3. Xác minh quyền của người yêu cầu replay và phạm vi topic/tenant.
4. Chọn tập message cụ thể, không replay toàn bộ DLQ theo mặc định.
5. Giữ message ID/idempotency key gốc hoặc có mapping rõ để tránh duplicate side effect.
6. Chạy dry-run/validation nếu hệ thống hỗ trợ.
7. Giới hạn tốc độ, batch size và concurrency.
8. Theo dõi kết quả và có thể dừng replay khi lỗi tăng.
9. Ghi audit ai replay, lúc nào, bao nhiêu message và theo ticket/incident nào.

Không replay message poison chưa được sửa. Nếu schema cũ không còn được hỗ trợ, cần migration có kiểm soát sang schema hiện tại; không chỉnh payload trực tiếp trong DLQ mà không lưu audit trail và bản gốc theo chính sách lưu trữ.

## 16. Backpressure, circuit breaker và retry storm

Khi downstream outage, retry đồng loạt có thể làm tải tăng mạnh ngay lúc dependency phục hồi. Kết hợp retry với:

- Backpressure để giảm tốc độ nhận message khi worker hoặc downstream quá tải.
- Giới hạn concurrency và connection pool.
- Circuit breaker để tạm ngừng gọi dependency đang lỗi liên tục.
- Queue capacity và quota để không tích lũy vô hạn.
- Jitter và delay tiers để phân tán retry.
- Rate limit cho từng tenant hoặc loại event.
- Autoscaling có giới hạn để tránh mở rộng worker vô hạn theo backlog.

Backlog lớn không đồng nghĩa cần tăng concurrency ngay. Nếu downstream đang bị quá tải, thêm worker có thể làm tình hình xấu hơn. Theo dõi consumer lag, processing latency, retry rate và downstream saturation cùng nhau.

## 17. Quan sát và cảnh báo

Các metric hữu ích:

| Metric | Ý nghĩa |
|---|---|
| Message size histogram | Phân bố kích thước payload/envelope. |
| Decoded size và compression ratio | Phát hiện payload expansion bất thường. |
| Parse depth/token/node count | Theo dõi độ phức tạp cấu trúc. |
| Validation failure count | Phân biệt lỗi schema và resource limit. |
| Retry attempts và retry delay | Nhận diện lỗi transient và retry storm. |
| DLQ ingress rate | Số message bị cách ly theo thời gian. |
| Oldest DLQ age | Thời gian message chưa được điều tra. |
| Consumer lag/backlog | Khả năng xử lý và áp lực queue. |
| Processing duration | Phát hiện message chậm hoặc parser bất thường. |
| Redelivery/duplicate count | Đo mức độ lặp delivery và hiệu quả idempotency. |
| Replay success/failure | Theo dõi kết quả recovery. |

Log nên ghi message ID, topic, schema version, producer/consumer identity đã xác minh, failure category, attempt count, size và correlation ID. Không log raw payload hoặc secret. Với lỗi parse, có thể ghi offset/byte position và field path đã giới hạn để hỗ trợ điều tra mà không tiết lộ nội dung.

Đặt alert cho DLQ tăng đột biến, oldest DLQ age vượt SLA, retry rate tăng, consumer lag tăng kéo dài, message size gần ngưỡng và parser/resource limit bị vượt thường xuyên. Alert cần có owner và runbook xử lý.

## 18. Ví dụ pseudocode consumer có retry budget

Ví dụ khái niệm sau minh họa phân loại lỗi, retry có giới hạn và cách ly message:

~~~python
def handle_delivery(delivery):
    message = delivery.message

    try:
        enforce_wire_and_payload_limits(message)
        event = parse_with_depth_and_token_limits(message)
        validate_schema_and_business_contract(event)
        process_idempotently(event, message.id)
        delivery.ack()

    except PermanentMessageError as error:
        persist_to_quarantine(
            message=message,
            category="permanent",
            error_code=stable_error_code(error),
        )
        delivery.ack_after_quarantine_commit()

    except TransientDependencyError as error:
        if delivery.attempt >= MAX_ATTEMPTS:
            persist_to_quarantine(
                message=message,
                category="retry_exhausted",
                error_code=stable_error_code(error),
            )
            delivery.ack_after_quarantine_commit()
        else:
            delivery.retry_after(backoff_with_jitter(delivery.attempt))

    except Exception as error:
        record_redacted_failure(message.id, error)
        if delivery.attempt >= UNKNOWN_ERROR_BUDGET:
            persist_to_quarantine(
                message=message,
                category="unknown_retry_exhausted",
                error_code="UNCLASSIFIED_FAILURE",
            )
            delivery.ack_after_quarantine_commit()
        else:
            delivery.retry_after(backoff_with_jitter(delivery.attempt))
~~~

Đây là pseudocode, không phải API của một broker cụ thể. Trong triển khai, ack_after_quarantine_commit phải có semantics bền vững; retry_after cần dùng delayed delivery/retry topic hoặc cơ chế broker phù hợp. Exception handler cuối không được che giấu lỗi lập trình nghiêm trọng hoặc lỗi process-level; phân loại unknown error phải có budget nhỏ, telemetry và khả năng fail fast theo chính sách vận hành.

## 19. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ dựa vào broker max message size | Payload dưới broker limit vẫn có thể quá lớn với consumer. | Có ngân sách producer, broker và consumer. |
| Chỉ giới hạn compressed bytes | Payload bung ra rất lớn sau giải nén. | Giới hạn decoded bytes và compression resource. |
| Parse toàn bộ rồi mới kiểm tra depth/count | Parser có thể đã cạn memory hoặc stack. | Dùng streaming/parser limits và byte budget sớm. |
| Chỉ giới hạn từng array | Nhiều collection nhỏ cộng lại vượt tổng ngân sách. | Thêm total node/property/item/string budget. |
| Retry mọi exception vô hạn | Poison message chiếm worker và tạo retry storm. | Phân loại lỗi, retry budget và DLQ. |
| Retry ngay lập tức | Tăng tải khi dependency đang outage. | Exponential backoff, jitter và circuit breaker. |
| Ack trước khi side effect bền vững | Message có thể mất khi process crash. | Ack sau commit hoặc durable handoff. |
| Không idempotent | Redelivery tạo side effect trùng. | Inbox/deduplication key và transaction phù hợp. |
| Chuyển DLQ rồi ack không nguyên tử | Crash có thể tạo duplicate hoặc mất message nếu thứ tự sai. | Durable handoff, dedup và kiểm thử failure window. |
| Replay toàn bộ DLQ không kiểm soát | Tạo side effect lặp hoặc làm quá tải hệ thống. | Replay chọn lọc, authorization, rate limit và audit. |
| Log toàn bộ poison payload | Rò rỉ dữ liệu và log amplification. | Log metadata đã redact; lưu payload ở quarantine có kiểm soát. |

## 20. Checklist thiết kế và review

1. Producer có kiểm tra schema và serialized byte size trước publish không?
2. Broker có giới hạn message/batch/header phù hợp và được kiểm tra theo đúng semantics không?
3. Consumer có giới hạn decoded bytes, depth, token, node, array, property và string không?
4. Có giới hạn compressed và uncompressed size để ngăn payload expansion không?
5. Batch/chunk có tổng quota, sequence, timeout và cleanup không?
6. Lỗi được phân loại thành transient, permanent và unknown theo quy tắc rõ ràng không?
7. Retry có maximum attempts, maximum elapsed time, backoff, jitter và concurrency budget không?
8. Poison message có được cách ly vào DLQ/quarantine với metadata và retention phù hợp không?
9. Message gốc chỉ được ack sau khi side effect hoặc DLQ handoff đã bền vững không?
10. Consumer có idempotency/deduplication để chịu được redelivery không?
11. Ordering và partition semantics có được giữ khi dùng retry topic không?
12. Replay có authorization, dry-run, rate limit, audit và validation lại không?
13. Metric/alert có theo dõi message size, retry rate, DLQ age, consumer lag và parser failures không?
14. Log có tránh raw payload, secret và dữ liệu cá nhân không?
15. Failure-injection test có bao phủ crash trước/sau commit, duplicate delivery và broker outage không?

Giới hạn size và depth ngăn một message tiêu tốn tài nguyên vượt ngân sách; retry budget và DLQ ngăn một message lỗi chiếm consumer vô hạn. Hãy kiểm tra message ở producer, broker và consumer, phân biệt lỗi transient với lỗi permanent, retry bằng backoff có jitter, và chỉ ack sau khi xử lý hoặc cách ly đã được ghi bền vững. Kết hợp idempotency, replay có kiểm soát và telemetry giúp hệ thống phục hồi mà vẫn giữ tính đúng đắn của dữ liệu.
