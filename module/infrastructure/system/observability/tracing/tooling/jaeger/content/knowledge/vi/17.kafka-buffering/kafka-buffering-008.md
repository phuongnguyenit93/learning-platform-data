# Chính sách thử lại khi lưu trữ lỗi và ngăn span lỗi chặn toàn partition

Trong module **OBSERVABILITY_TRACING_TOOLING_JAEGER**, bài học này trình bày cách xử lý lỗi ghi trace vào storage khi Kafka được dùng làm lớp đệm giữa pipeline nhận telemetry và thành phần lưu trữ. Jaeger v2 tiếp nhận trace qua OpenTelemetry/OTLP và xử lý dữ liệu trong pipeline Collector. Ở kiến trúc có Kafka, dữ liệu có thể được chuyển thành message, lưu tạm trong topic rồi được consumer đọc để ghi vào backend. Kafka giúp hấp thụ biến động tải và tách producer khỏi storage, nhưng lỗi xử lý một message có thể làm consumer dừng tiến độ của partition nếu chính sách retry không phù hợp.

Mục tiêu là phân loại lỗi storage, thiết kế retry có giới hạn, chỉ commit offset sau khi dữ liệu đã được xử lý bền vững và ngăn một span hoặc message không thể xử lý làm các message phía sau bị kẹt. Cần phân biệt lỗi tạm thời như timeout hoặc backend quá tải với lỗi dữ liệu cố định như payload sai định dạng hoặc mapping không hợp lệ. Lỗi tạm thời có thể phục hồi bằng backoff; lỗi cố định cần được cô lập, sửa hoặc chuyển vào dead-letter queue (DLQ).

## 1. Kafka buffer nằm ở đâu trong đường đi của trace

Trong một kiến trúc có Kafka, producer ghi message vào topic; consumer thuộc nhóm xử lý storage đọc message và chuyển span tới backend. Jaeger v2 có thể được triển khai cùng các receiver, exporter hoặc thành phần Kafka của OpenTelemetry Collector tùy distribution và cấu hình. Không giả định mọi bản Jaeger v2 đều có sẵn cùng một Kafka storage adapter hoặc cùng schema message.

Luồng logic:

~~~text
Ứng dụng
   |
   | OTLP
   v
Jaeger v2 / Collector pipeline
   |
   | Kafka producer
   v
Kafka topic: traces
   |
   | Consumer group
   v
Storage writer
   |
   v
Trace backend
   |
   v
Jaeger Query / UI
~~~

Kafka giữ message cho tới khi hết retention hoặc bị xóa theo chính sách topic. Consumer group theo dõi tiến độ bằng offset riêng cho từng partition. Offset cho biết vị trí tiếp theo mà consumer sẽ đọc; nó không tự chứng minh dữ liệu đã được lưu thành công vào storage.

Một nguyên tắc quan trọng là chỉ xác nhận offset sau khi thao tác ghi đã đạt điều kiện bền vững mà hệ thống yêu cầu. Nếu commit offset trước khi storage xác nhận, lỗi hoặc process restart có thể làm mất dữ liệu. Nếu ghi storage thành công nhưng commit offset thất bại, message có thể được đọc lại và ghi trùng. Đây là trade-off thường gặp của xử lý at-least-once.

## 2. Phân biệt lỗi tạm thời và lỗi cố định

Không phải lỗi nào cũng nên retry. Retry vô hạn một message có payload không hợp lệ chỉ làm tiêu tốn tài nguyên và giữ partition đứng yên.

| Nhóm lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Tạm thời do mạng | Timeout, connection reset, DNS lỗi ngắn hạn | Retry có backoff |
| Backend quá tải | HTTP 429, write queue đầy, throttling | Giảm tốc độ, backoff và thử lại |
| Backend gián đoạn | HTTP 5xx, node restart, failover | Retry có giới hạn, theo dõi thời gian phục hồi |
| Xác thực/cấu hình | 401, 403, sai endpoint hoặc chứng thư | Dừng retry nhanh, cảnh báo và sửa cấu hình |
| Dữ liệu không hợp lệ | JSON/protobuf sai, thiếu trường bắt buộc | Cô lập message, không retry nguyên trạng |
| Mapping/schema | Kiểu field không tương thích, index template sai | Sửa mapping hoặc chuyển DLQ để xử lý |
| Vượt giới hạn | Document hoặc request quá lớn | Chia batch nếu có thể; cô lập document không thể xử lý |
| Lỗi lập trình | Bug chuyển đổi hoặc giả định schema sai | Giới hạn retry, DLQ và sửa phiên bản writer |

Một số mã HTTP có thể được proxy hoặc storage adapter ánh xạ khác nhau. Hãy đọc response body, error type và log backend thay vì chỉ dựa vào status code. Ví dụ, 429 thường là dấu hiệu throttling; 400 có thể là mapping hoặc dữ liệu sai; 401/403 thường cần can thiệp cấu hình thay vì chờ retry.

Cũng cần phân biệt lỗi của cả Kafka record với lỗi của từng span bên trong record. Một record có thể chứa một batch gồm nhiều span. Nếu backend chỉ từ chối một span do thuộc tính sai kiểu, retry toàn bộ record có thể lặp lại các span đã ghi thành công và tiếp tục thất bại tại cùng span lỗi.

## 3. Offset và điều kiện xác nhận dữ liệu

Kafka bảo đảm thứ tự đọc trong từng partition, nhưng consumer phải quản lý offset và việc xác nhận xử lý. Với xử lý tuần tự đơn giản, consumer có thể ghi storage thành công rồi commit offset của record tương ứng.

~~~text
poll record at offset N
        |
        v
write record to storage
        |
   +----+----+
   |         |
success    failure
   |         |
   v         v
commit N   do not commit N
   |         |
read next   retry / pause / route to DLQ
~~~

Nếu consumer commit offset N trước khi storage ghi thành công, một lần restart có thể khiến record N bị bỏ qua. Nếu storage đã ghi thành công nhưng consumer chết trước khi commit, Kafka sẽ phát lại record N. Vì vậy, consumer thường phải chấp nhận at-least-once và thiết kế thao tác ghi idempotent hoặc có khả năng phát hiện trùng.

Với xử lý bất đồng bộ hoặc nhiều record đồng thời trong một partition, không thể commit offset cao nhất vừa hoàn tất nếu vẫn còn offset thấp hơn chưa xử lý. Ví dụ offset 102 hoàn tất trước 101; commit 102 có thể khiến 101 bị bỏ qua sau restart. Consumer cần một cơ chế theo dõi offset hoàn tất liên tục (contiguous completion) và chỉ commit tới vị trí cao nhất mà mọi record trước đó đã xử lý thành công hoặc được chuyển giao bền vững theo chính sách.

Kafka consumer API, framework và connector có các cơ chế commit khác nhau. Hãy kiểm tra semantics của component đang dùng; không suy ra rằng bật auto-commit là an toàn cho pipeline ghi storage.

## 4. Retry có giới hạn với exponential backoff

Với lỗi tạm thời, retry giúp vượt qua gián đoạn ngắn mà không cần can thiệp thủ công. Tuy nhiên, retry liên tục không có khoảng nghỉ có thể làm backend quá tải nặng hơn và khiến hàng đợi tăng nhanh.

Exponential backoff tăng thời gian chờ sau mỗi lần thất bại:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Trong đó \(d_0\) là thời gian chờ ban đầu, \(n\) là số lần retry đã thực hiện và \(d_{\max}\) là giới hạn tối đa. Thêm jitter ngẫu nhiên để nhiều consumer không cùng retry một lúc sau khi backend phục hồi.

Ví dụ minh họa:

~~~text
attempt 1: wait about 250 ms + jitter
attempt 2: wait about 500 ms + jitter
attempt 3: wait about 1 s + jitter
attempt 4: wait about 2 s + jitter
stop after retry budget is exhausted
~~~

Các giá trị chỉ để minh họa. Hãy đặt retry budget theo latency mục tiêu, thời gian storage có thể gián đoạn và retention Kafka. Cần giới hạn cả số lần thử lẫn tổng thời gian retry. Nếu backend dự kiến bảo trì trong 30 phút, retry budget vài giây có thể quá ngắn; ngược lại, giữ một record lỗi trong nhiều giờ có thể làm chậm toàn partition.

Không dùng cùng một chính sách cho mọi lỗi. Timeout và 429 có thể retry; lỗi xác thực cần cảnh báo ngay; lỗi mapping cố định nên chuyển sang luồng cô lập. Nếu lỗi do backend quá tải, giảm concurrency và tốc độ gửi quan trọng không kém tăng thời gian backoff.

## 5. Vì sao một record lỗi có thể chặn cả partition

Kafka giữ thứ tự record trong một partition. Consumer thường đọc tuần tự theo offset. Nếu record ở offset N liên tục thất bại và consumer không thể tiến qua nó, các record N+1, N+2 và phía sau trong cùng partition có thể không được xử lý dù chúng hoàn toàn hợp lệ.

~~~text
Partition 3:

offset 40   span batch A   --> stored
offset 41   poison record  --> fails repeatedly
offset 42   span batch C   --> waits
offset 43   span batch D   --> waits
offset 44   span batch E   --> waits
~~~

Đây là hiện tượng head-of-line blocking. Một record có lỗi cố định có thể khiến backlog tăng, consumer lag lớn và dữ liệu hợp lệ phía sau bị trì hoãn. Các partition khác trong cùng topic có thể vẫn tiến triển, nhưng tải phân bố không đều hoặc một số partition chứa nhiều record lỗi sẽ làm năng lực tổng thể giảm.

Cần xác định thứ tự có ý nghĩa tới đâu. Với trace telemetry, các span thường được ghép bằng Trace ID, Span ID và Parent Span ID; chúng không nhất thiết phải được ghi theo đúng thứ tự xuất hiện trong Kafka. Tuy nhiên, nếu hệ thống có yêu cầu thứ tự theo key hoặc có stateful processor, chuyển record sang luồng retry khác có thể làm thay đổi thứ tự quan sát. Hãy ghi rõ yêu cầu trước khi chọn cách cô lập lỗi.

## 6. Không giữ partition mãi để retry một poison message

Một poison message là record luôn thất bại vì nội dung hoặc điều kiện cố định, ví dụ payload không parse được, document vượt giới hạn, mapping sai hoặc một thuộc tính có kiểu không hợp lệ. Retry cùng một payload mà không thay đổi nguyên nhân sẽ không làm nó thành công.

Các dấu hiệu:

- Cùng offset thất bại qua nhiều lần xử lý.
- Cùng error type và cùng message xuất hiện lặp lại.
- Backend vẫn xử lý các record khác bình thường.
- Retry không làm thay đổi payload hoặc điều kiện ghi.
- Consumer lag của partition tăng trong khi các partition khác vẫn tiến triển.

Đối với lỗi cố định, hãy đặt ngưỡng retry nhỏ hoặc phân loại ngay là non-retryable. Sau khi hết retry budget, chuyển record cùng metadata lỗi vào DLQ rồi mới xác nhận offset gốc theo quy trình an toàn. Không được bỏ record bằng cách commit offset trước khi bản DLQ đã được ghi thành công.

DLQ nên lưu thông tin đủ để điều tra và phát lại có kiểm soát:

- Topic, partition và offset gốc.
- Key và headers cần thiết.
- Payload gốc hoặc bản đã mã hóa theo chính sách dữ liệu.
- Thời điểm nhận, thời điểm thất bại và số lần thử.
- Error class, error message đã làm sạch và phiên bản writer.
- Trace ID hoặc định danh tương quan nếu có và được phép lưu.

Không đưa credential, token hoặc dữ liệu cá nhân không cần thiết vào DLQ. DLQ cũng cần retention, quyền truy cập, cảnh báo và quy trình xử lý; nó không phải nơi chứa lỗi vô thời hạn mà không có người sở hữu.

## 7. Retry topic và DLQ: tách lỗi khỏi luồng chính

Một mô hình phổ biến là dùng các retry topic theo mức thời gian chờ, sau đó chuyển message không thể xử lý sang DLQ:

~~~text
traces
  |
  v
storage consumer
  |
  +---- success ----------------------> commit source offset
  |
  +---- transient failure
  |         |
  |         v
  |     retry-short
  |         |
  |         v
  |     retry-medium
  |         |
  |         v
  |     retry-long
  |         |
  |         +---- success -----------> complete
  |         |
  |         +---- exhausted --------> dead-letter topic
  |
  +---- permanent failure -----------> dead-letter topic
                                      |
                                      v
                               inspect / repair / replay
~~~

Kafka không cung cấp cơ chế delay riêng cho từng record trong topic thông thường. Một retry topic chỉ có tên “retry-5m” không tự làm record chờ 5 phút. Cần một cơ chế thực hiện delay, chẳng hạn consumer chuyên dụng giữ lịch phát lại, retry scheduler hoặc các tầng retry topic có cách kiểm soát thời gian đủ tin cậy.

Tránh dùng một consumer giữ thread rồi sleep lâu cho từng record. Cách đó làm giảm throughput và có thể vượt max poll interval, gây rebalance. Cũng không dùng vòng lặp poll lại ngay lập tức vì sẽ tạo retry storm.

Khi publish record sang retry topic hoặc DLQ, cần bảo đảm record mới đã được broker xác nhận bền vững trước khi commit offset nguồn. Nếu consumer chết sau khi publish nhưng trước khi commit, record nguồn có thể được đọc lại và publish bản retry trùng. Vì vậy, thiết kế cần chấp nhận duplicate và có metadata/idempotency để nhận diện lần thử.

## 8. Bảo toàn metadata và quyết định về thứ tự

Khi chuyển record qua retry topic, giữ lại metadata cần để chẩn đoán và phát lại:

| Metadata | Mục đích |
|---|---|
| Original topic | Biết luồng nguồn |
| Original partition/offset | Đối chiếu vị trí record ban đầu |
| Original key | Giữ quy tắc phân vùng hoặc tương quan |
| Attempt count | Giới hạn retry và phân tích lỗi |
| First-seen / last-failed time | Biết message đã chờ bao lâu |
| Error category | Phân biệt transient và permanent |
| Trace ID / batch identifier | Liên hệ với trace nếu payload có thông tin |
| Schema/writer version | Tái hiện lỗi chuyển đổi hoặc mapping |

Giữ nguyên Kafka key có thể đưa các record cùng key về cùng partition của retry topic nếu partitioning tương thích. Tuy nhiên, số partition, partitioner và cách producer chọn partition có thể khác. Không giả định giữ nguyên key sẽ bảo toàn tuyệt đối thứ tự so với topic gốc.

Đưa một record lỗi sang retry topic cho phép partition nguồn tiếp tục, nhưng các record phía sau có thể được ghi storage trước record đang retry. Đây là đánh đổi giữa tiến độ và thứ tự. Với telemetry trace, việc lưu span trễ thường có thể chấp nhận nếu query backend ghép span theo ID; với workflow yêu cầu thứ tự nghiệp vụ, cần thiết kế partitioning và retry phù hợp hơn.

Nếu cần thứ tự nghiêm ngặt theo một key, có thể phải tạm dừng xử lý các record sau cùng key hoặc dùng một cơ chế sequencer/stateful. Điều đó có thể làm giảm song song và tái tạo head-of-line blocking trong phạm vi key đó. Không có chiến lược nào vừa bỏ qua record lỗi, vừa bảo toàn thứ tự tuyệt đối, vừa giữ throughput không giới hạn.

## 9. Xử lý partial failure trong một record chứa nhiều span

Một Kafka record có thể mang một span hoặc một batch gồm nhiều span tùy producer và serialization. Khi storage từ chối một phần batch, cần xác định adapter trả kết quả theo record hay theo từng span/document.

Ví dụ một record chứa ba span:

~~~text
Kafka record offset 71
  span A --> storage success
  span B --> mapping error
  span C --> storage success
~~~

Nếu writer ghi A và C thành công nhưng B thất bại, retry toàn bộ record có thể ghi lại A và C. Nếu document ID không ổn định hoặc thao tác ghi không idempotent, việc phát lại có thể tạo bản ghi trùng. Nếu commit offset, span B bị mất. Vì vậy, writer cần một chiến lược rõ ràng:

1. Nếu có thể, tách batch thành các item độc lập và nhận kết quả từng item.
2. Giữ lại danh sách item thành công và item thất bại.
3. Retry item có lỗi tạm thời; chuyển item lỗi cố định sang DLQ.
4. Chỉ xác nhận Kafka record sau khi mọi item đã được ghi hoặc được bàn giao bền vững theo chính sách.
5. Nếu integration chỉ hỗ trợ xử lý nguyên record, xác minh semantics retry và tính idempotent của storage trước khi bật retry.

Không tự ý tách payload nhị phân hoặc sửa message đã serialize bằng thao tác chuỗi. Dùng decoder/encoder và schema đúng phiên bản. Khi tách batch, cần bảo toàn Trace ID, Span ID, resource attributes và quan hệ giữa span.

## 10. Idempotency và nguy cơ ghi trùng

Kafka consumer thường vận hành theo at-least-once khi offset chỉ được commit sau khi storage xác nhận. Điều này bảo vệ khỏi mất dữ liệu trong một số lỗi process, nhưng có thể phát lại record. Storage writer cần xem xét khả năng ghi trùng.

Các cách giảm rủi ro:

- Dùng định danh ổn định cho span, dựa trên Trace ID và Span ID nếu schema/backend hỗ trợ.
- Dùng thao tác index/upsert có semantics xác định thay vì append một document mới mỗi lần retry.
- Kiểm tra writer có tạo ID mới khi serialize lại cùng span hay không.
- Bảo đảm retry không thay đổi nội dung hoặc timestamp ngoài ý muốn.
- Theo dõi số lần duplicate và số record phát lại.

Không mặc định ghép Trace ID và Span ID thành document ID là đúng cho mọi schema; hãy dùng cách mà storage integration quy định. Một trace có thể được ghi qua nhiều luồng hoặc phiên bản, và một số backend có cơ chế lưu trữ riêng.

Kafka transaction có thể cung cấp exactly-once cho các thao tác đọc và ghi Kafka trong một transaction được cấu hình phù hợp. Nhưng transaction Kafka không tự bao trùm thao tác ghi vào OpenSearch, Elasticsearch hoặc một storage bên ngoài. Muốn tránh mất và trùng ở ranh giới Kafka-to-storage, cần idempotent sink, deduplication hoặc một giao thức phối hợp riêng. Không tuyên bố end-to-end exactly-once chỉ vì bật transactional producer.

## 11. Giới hạn retry, queue và consumer concurrency

Retry cần ngân sách hữu hạn để bảo vệ partition và storage. Các tham số cần quản lý:

- Max attempts: số lần thử tối đa cho một record hoặc item.
- Max retry age: tổng thời gian một record được phép nằm trong luồng retry.
- Backoff base/max: thời gian chờ ban đầu và giới hạn trên.
- Max in-flight records: số record đang xử lý đồng thời.
- Queue capacity: giới hạn bộ nhớ cho record đang chờ.
- Consumer concurrency: số worker và số partition có thể xử lý song song.
- DLQ publish timeout: thời gian chờ xác nhận bàn giao record lỗi.

Tăng concurrency quá mức có thể làm storage quá tải và tạo thêm 429; giảm quá thấp có thể làm consumer lag tăng. Cần điều chỉnh dựa trên throughput thực tế, p95/p99 write latency và khả năng chịu tải của storage.

Nếu xử lý song song trong một partition, phải theo dõi offset hoàn tất liên tục như đã nêu. Không commit vượt qua một record đang chờ retry. Nếu dùng retry topic để giải phóng partition nguồn, commit offset nguồn chỉ sau khi publish retry/DLQ được xác nhận.

Khi queue đầy, cần có backpressure: tạm dừng partition hoặc giảm poll/dispatch thay vì tiếp tục nhận dữ liệu vào bộ nhớ không giới hạn. Theo dõi rebalance và max poll interval; consumer bị block quá lâu có thể mất quyền sở hữu partition và làm phát sinh xử lý lặp.

## 12. Quan sát retry và DLQ

Một chính sách retry chỉ vận hành được khi có metrics và cảnh báo. Các tín hiệu cần theo dõi:

| Tín hiệu | Ý nghĩa |
|---|---|
| Consumer lag theo partition | Mức chậm so với producer |
| Oldest message age | Record cũ nhất đang chờ bao lâu |
| Storage write latency | Backend phản hồi nhanh hay chậm |
| Retry attempts/rate | Tần suất record phải thử lại |
| Retry topic depth | Số record đang chờ phát lại |
| DLQ rate/depth | Số record lỗi cố định hoặc hết retry |
| Offset commit failures | Nguy cơ đọc lại hoặc mất tiến độ |
| Rebalance count | Consumer group không ổn định |
| Storage 429/5xx/timeout | Tín hiệu quá tải hoặc gián đoạn |
| Dropped spans | Dữ liệu bị loại sau khi hết chính sách xử lý |

Đặt cảnh báo theo cả số lượng và tuổi message. DLQ tăng đột ngột có thể chỉ ra một release writer mới tạo schema không tương thích. Consumer lag tăng ở một partition trong khi các partition khác bình thường có thể là dấu hiệu poison message hoặc key skew.

Log nên ghi original topic/partition/offset, attempt count, error category và định danh trace khi được phép. Không log toàn bộ payload chứa dữ liệu nhạy cảm. Tạo dashboard để người trực vận hành có thể thấy một record đang ở main topic, retry tier hay DLQ.

## 13. Quy trình điều tra partition bị kẹt

Khi consumer lag tăng hoặc một partition không tiến offset, thực hiện theo thứ tự:

1. Xác định consumer group, topic và partition bị ảnh hưởng.
2. Ghi lại committed offset, log end offset và tuổi record cũ nhất chưa xử lý.
3. Xác định offset đang thất bại và số lần retry.
4. Đọc error category và response storage; phân loại transient hay permanent.
5. Kiểm tra các offset phía sau có đang chờ cùng partition hay không.
6. Kiểm tra storage health, write queue, network, authentication và mapping.
7. Nếu transient, giảm tốc độ và retry theo backoff trong retry budget.
8. Nếu permanent, chuyển record hoặc item lỗi vào DLQ sau khi lưu metadata cần thiết.
9. Chỉ commit offset nguồn sau khi storage thành công hoặc DLQ/retry handoff được xác nhận bền vững.
10. Theo dõi consumer lag, oldest message age và DLQ để xác nhận partition tiếp tục tiến.

Không tự reset offset về phía trước để làm lag biến mất nếu chưa xác định record nào sẽ bị bỏ qua. Reset offset có thể làm mất trace chưa được ghi. Nếu cần replay, hãy ghi lại phạm vi offset, bảo đảm storage xử lý idempotent và đánh giá tác động tải trước khi thực hiện.

## 14. Checklist chính sách retry và chống poison message

- [ ] Đã xác định Kafka nằm ở đâu trong pipeline Jaeger v2 và component nào sở hữu consumer.
- [ ] Lỗi storage được phân loại transient hay permanent.
- [ ] Retry có giới hạn số lần và tổng thời gian.
- [ ] Exponential backoff có jitter, tránh retry storm.
- [ ] 429 và 5xx được xử lý như lỗi tạm thời theo chính sách phù hợp.
- [ ] Lỗi authentication, mapping và payload cố định không bị retry vô hạn.
- [ ] Offset chỉ được commit sau khi storage thành công hoặc DLQ/retry handoff bền vững.
- [ ] Xử lý song song không commit vượt qua offset thấp hơn chưa hoàn tất.
- [ ] Poison message được cô lập để không chặn cả partition.
- [ ] Retry topic có cơ chế delay thực sự; không giả định Kafka tự trì hoãn record.
- [ ] Metadata gốc và attempt count được giữ qua retry/DLQ.
- [ ] Partial failure trong batch được xử lý ở cấp item nếu integration hỗ trợ.
- [ ] Storage write có chiến lược idempotency hoặc deduplication cho record phát lại.
- [ ] Queue, concurrency, poll interval và backpressure được giới hạn.
- [ ] Consumer lag, oldest message age, retry rate, DLQ và dropped spans có metrics/alerts.
- [ ] Quy trình replay và reset offset được ghi rõ, có kiểm soát.

Retry giúp vượt qua lỗi tạm thời; DLQ và cơ chế cô lập giúp xử lý lỗi cố định mà không giữ partition đứng yên. Hãy commit offset sau khi dữ liệu đã được ghi hoặc bàn giao bền vững, chấp nhận và kiểm soát duplicate theo mô hình at-least-once, đồng thời theo dõi lag và tuổi message. Với pipeline Jaeger v2 có Kafka, chính sách này giúp storage phục hồi có kiểm soát và ngăn một span lỗi làm trì hoãn toàn bộ trace phía sau trong cùng partition.
