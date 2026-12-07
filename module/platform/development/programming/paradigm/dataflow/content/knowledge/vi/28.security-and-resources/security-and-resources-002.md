# Kiểm tra schema, kích thước bản ghi và dữ liệu bất thường

Trong pipeline dataflow, dữ liệu đi qua nhiều ranh giới: source đọc từ file hoặc broker, parser chuyển byte thành record, operator biến đổi schema, stateful operator lưu giá trị, rồi sink ghi sang hệ thống khác. Một record không hợp lệ hoặc lớn bất thường có thể làm hỏng phép tính, khiến một partition chậm, chiếm hết memory, tạo queue backlog hoặc làm worker bị dừng. Vì vậy, kiểm tra schema, kích thước và tính hợp lý của dữ liệu là một phần của thiết kế pipeline.

Kiểm tra phải diễn ra trước khi dữ liệu đi sâu vào các operator tốn tài nguyên. Source cần giới hạn kích thước payload trước khi parse; parser cần giới hạn độ sâu và số phần tử; validator cần kiểm tra schema và quy tắc nghiệp vụ; các operator cần theo dõi cardinality, state growth và phân phối dữ liệu; sink cần kiểm tra contract đầu ra. Khi record không đạt yêu cầu, pipeline phải có chính sách rõ ràng: reject, quarantine, dead-letter queue (DLQ), retry có giới hạn hoặc dừng job nếu lỗi làm mất tính đúng đắn.

Bài học thuộc chương **Bảo mật và tài nguyên** của module DATAFLOW_PROGRAMMING. Trọng tâm là thiết kế validation theo từng ranh giới, phát hiện record quá lớn hoặc bất thường, bảo vệ tài nguyên, và xử lý record lỗi mà vẫn giữ được khả năng truy vết.

## 1. Vì sao validation là một phần của dataflow?

Một dataflow graph giả định các node nhận dữ liệu theo contract. Nếu source gửi record sai schema, operator có thể đọc nhầm field, bỏ sót dữ liệu hoặc phát sinh exception. Nếu record lớn bất thường, một lần deserialize có thể tạo nhiều object và gây memory pressure. Nếu giá trị hợp lệ về kiểu nhưng bất thường về nghiệp vụ, aggregate downstream có thể tạo kết quả sai.

Validation bảo vệ ba điều:
- **Correctness:** record có cấu trúc và giá trị phù hợp với contract.
- **Resource safety:** record không vượt giới hạn CPU, memory, queue, state hoặc I/O.
- **Operational safety:** record lỗi được phân loại, truy vết và xử lý theo policy có thể kiểm soát.

Validation không chỉ là một hàm kiểm tra ở đầu source. Mỗi node tạo ra một schema hoặc invariant mới, vì vậy cần kiểm tra tại các boundary quan trọng: ingress, sau transform quan trọng, trước stateful operator và trước sink.

## 2. Định nghĩa contract của record

Một record contract nên mô tả:
- Tên và version của schema.
- Field bắt buộc, tùy chọn và nullable.
- Kiểu dữ liệu, precision, đơn vị và miền giá trị.
- Quy tắc timestamp, timezone và event-time semantics.
- Giới hạn độ dài chuỗi, số phần tử và kích thước payload.
- Quy tắc key, uniqueness và idempotency.
- Quy tắc tương thích khi schema thay đổi.
- Hành vi khi thiếu field, field lạ hoặc giá trị không hợp lệ.

Ví dụ contract cho OrderEvent:

| Field | Kiểu | Quy tắc |
|---|---|---|
| eventId | string | Bắt buộc, tối đa 64 ký tự, dùng truy vết/idempotency |
| schemaVersion | integer | Bắt buộc, version được hỗ trợ |
| orderId | string | Bắt buộc, tối đa 64 ký tự |
| customerId | string | Bắt buộc, tối đa 64 ký tự |
| amount | decimal | Không âm, precision/scale theo nghiệp vụ |
| currency | string | Mã tiền tệ được hỗ trợ |
| eventTime | timestamp | Bắt buộc, có timezone/UTC semantics rõ ràng |
| items | array | Có giới hạn số phần tử và kích thước từng item |

Contract phải đủ cụ thể để hai bên producer/consumer triển khai độc lập. Câu mô tả như 'amount là số hợp lệ' chưa đủ; cần định nghĩa precision, scale, đơn vị tiền tệ, miền giá trị và cách xử lý overflow.

## 3. Validation theo từng ranh giới

~~~mermaid
flowchart LR
    S["Raw source bytes"] --> L["Byte-size / framing limit"]
    L --> P["Bounded parser"]
    P --> V["Schema + field validation"]
    V --> B["Business invariants"]
    B --> T["Transform / stateful operators"]
    T --> O["Output contract validation"]
    O --> K["Sink"]
    V --> Q["Quarantine / DLQ"]
    B --> Q
    O --> Q
~~~

Thứ tự này giúp từ chối payload quá lớn trước khi parse, từ chối cấu trúc sai trước khi chạy business logic, và xác nhận output sau transform. Tùy workload, một số check có thể được gộp trong parser hoặc operator, nhưng boundary và policy phải rõ ràng.

Không phải lỗi nào cũng cần dừng toàn job. Một record sai format có thể được quarantine; schema version chưa hỗ trợ có thể đưa vào DLQ; invariant quan trọng bị vi phạm trên toàn bộ batch có thể cần fail fast. Hãy phân biệt lỗi dữ liệu cục bộ với lỗi cấu hình hoặc lỗi code.

## 4. Kiểm tra schema: cấu trúc, kiểu và field

Các lớp kiểm tra cơ bản:
1. **Field presence:** field bắt buộc có tồn tại không?
2. **Nullability:** field có được phép null không?
3. **Type:** giá trị có đúng kiểu không, có ép kiểu mất dữ liệu không?
4. **Range/precision:** số có nằm trong miền và precision/scale cho phép không?
5. **Format:** UUID, email, currency code, timestamp hoặc enum có đúng format không?
6. **Unknown fields:** field lạ bị từ chối, bỏ qua hay giữ lại?
7. **Cross-field constraints:** hai hoặc nhiều field có nhất quán không?

Ép kiểu tự động cần cẩn thận. Chuyển số thực sang integer có thể cắt phần thập phân; chuyển số lớn sang kiểu nhỏ hơn có thể overflow; parse timestamp không có timezone có thể tạo thời điểm khác nhau giữa môi trường. Với dữ liệu tiền tệ, ưu tiên decimal có precision rõ ràng thay vì binary floating point.

## 5. Schema evolution và compatibility

Schema thay đổi theo thời gian. Một consumer mới có thể đọc dữ liệu cũ; consumer cũ có thể tiếp tục nhận dữ liệu mới trong giai đoạn rolling deployment. Cần chọn compatibility policy phù hợp.

| Policy | Ý nghĩa khái quát | Ví dụ thay đổi thường tương thích |
|---|---|---|
| Backward | Consumer mới đọc được dữ liệu do producer cũ ghi | Thêm field optional có default theo format hỗ trợ |
| Forward | Consumer cũ đọc được dữ liệu do producer mới ghi | Thêm field mà consumer cũ có thể bỏ qua |
| Full | Cả producer/consumer cũ và mới tương thích trong phạm vi policy | Kết hợp điều kiện backward và forward |

Compatibility thực tế phụ thuộc schema format và registry. Với Avro, Protobuf, JSON Schema hoặc format nội bộ, quy tắc default, optional, enum và unknown field có thể khác nhau. Không nên chỉ đổi `schemaVersion` rồi giả định mọi consumer đều tương thích.

Quy trình an toàn:
- Thêm field mới theo hướng tương thích trước.
- Deploy consumer có thể đọc cả schema cũ và mới.
- Sau đó mới phát dữ liệu theo schema mới.
- Chỉ loại bỏ field cũ sau khi consumer đã chuyển đổi.
- Kiểm thử fixture của nhiều version trước khi phát hành.

## 6. Missing, null, empty và default không giống nhau

Trong nhiều schema, các trạng thái sau có semantics khác nhau:
- Field không xuất hiện trong record.
- Field xuất hiện với giá trị null.
- Field là chuỗi rỗng hoặc array rỗng.
- Field có giá trị mặc định do producer gửi.
- Field được consumer điền default trong lúc parse.

Ví dụ, `discount` không có mặt có thể có nghĩa là chưa tính chiết khấu; `discount: null` có thể biểu thị chưa biết; `discount: 0` có thể khẳng định không có chiết khấu. Nếu consumer tự đổi cả ba trường hợp thành 0, logic nghiệp vụ có thể mất thông tin.

Contract phải nêu rõ default do producer hay consumer áp dụng, và default có được xem như giá trị thật hay chỉ là fallback.

## 7. Giới hạn kích thước record trước khi parse

Giới hạn byte phải được kiểm tra càng sớm càng tốt, ngay tại source/framing layer. Nếu đợi deserialize xong mới đo kích thước object, hệ thống đã phải tiêu tốn memory để tạo object graph.

Các giới hạn thường cần:
- Maximum message/frame bytes.
- Maximum decompressed bytes sau giải nén.
- Maximum string/field bytes.
- Maximum array/list/map entries.
- Maximum nesting depth.
- Maximum number of fields hoặc token count.
- Maximum batch bytes và records.

Với payload nén, phải giới hạn cả compressed size và decompressed size. Một payload nhỏ trên network có thể giải nén thành dữ liệu rất lớn. Chỉ giới hạn kích thước file nén không đủ bảo vệ parser.

Với JSON/XML, parser streaming có thể kiểm tra token count, nesting depth và string length trong lúc đọc. Tránh parse toàn bộ payload vào cây object không giới hạn rồi mới kiểm tra.

## 8. Kích thước serialized khác retained memory

Record 10 KB trên wire không có nghĩa record chỉ chiếm 10 KB trong heap. Sau deserialize, một record có thể giữ byte array, String, collection, object header, reference và metadata. Một batch còn có buffer và wrapper riêng.

Để sizing, đo ít nhất:
- Serialized bytes per record: kích thước trên wire hoặc trong file.
- Retained heap bytes per record: kích thước object graph còn được giữ.
- Peak bytes per batch: payload và overhead trong lúc build/serialize.
- Decompressed bytes: kích thước sau giải nén.
- State bytes per key/window: phần state được giữ lâu dài.

Ưu tiên đo p50, p95, p99 và maximum thay vì chỉ dùng average. Một vài record lớn có thể quyết định peak memory dù phần lớn record rất nhỏ.

## 9. Dữ liệu bất thường: lỗi cấu trúc và lỗi nghiệp vụ

Không phải mọi record bất thường đều sai schema. Một record có thể đúng kiểu nhưng vi phạm invariant hoặc khác xa phân phối thông thường.

| Nhóm bất thường | Ví dụ | Rủi ro |
|---|---|---|
| Structural | Thiếu field bắt buộc, sai kiểu, schema version lạ | Parser/operator lỗi hoặc bỏ dữ liệu |
| Range | amount âm, quantity quá lớn, timestamp ngoài miền | Kết quả nghiệp vụ sai |
| Cross-field | currency không khớp country, endTime trước startTime | Mâu thuẫn dữ liệu |
| Size/cardinality | Chuỗi quá dài, array quá lớn, quá nhiều tag | Memory/CPU tăng, state phình |
| Temporal | Event quá cũ, timestamp tương lai, out-of-order | Window/state sai hoặc giữ lâu |
| Duplicate | eventId lặp, retry gửi lại | Aggregate/side effect bị nhân đôi |
| Distributional | Giá trị đột ngột tăng 100 lần, một key chiếm phần lớn traffic | Skew, overload hoặc upstream lỗi |
| Security-related | Payload có nội dung không mong đợi, field injection | Rủi ro downstream nếu xử lý thiếu an toàn |

Phân loại giúp chọn policy. Schema lỗi có thể reject; duplicate có thể deduplicate; late event có thể xử lý theo watermark/allowed lateness; giá trị bất thường có thể cảnh báo hoặc quarantine tùy mức độ ảnh hưởng.

## 10. Kiểm tra invariant nghiệp vụ

Invariant mô tả điều phải luôn đúng trong phạm vi nghiệp vụ. Ví dụ:
- Quantity phải lớn hơn 0 và nhỏ hơn giới hạn đặt hàng.
- Amount phải không âm và có currency hợp lệ.
- eventTime không được vượt quá giới hạn tương lai đã định nghĩa.
- endTime phải lớn hơn hoặc bằng startTime.
- Một eventId không được áp dụng side effect nhiều hơn một lần trong idempotency window.
- Tổng các phần phân bổ phải khớp tổng nguồn trong tolerance đã thống nhất.

Kiểm tra cross-field thường quan trọng hơn kiểm tra từng field riêng lẻ. Ví dụ amount = 100 và currency = USD đều hợp lệ, nhưng nếu account chỉ hỗ trợ VND thì record vẫn không hợp lệ theo contract của account đó.

Không nhúng mọi quy tắc nghiệp vụ vào parser. Parser chịu trách nhiệm biến byte thành dữ liệu có kiểu; validator chịu trách nhiệm schema/invariant; domain operator chịu trách nhiệm quy tắc phụ thuộc ngữ cảnh. Cách phân lớp này giúp lỗi có nguyên nhân rõ ràng và dễ kiểm thử.

## 11. Phát hiện bất thường theo phân phối

Một giá trị có thể nằm trong range nhưng vẫn bất thường so với lịch sử. Ví dụ một customer bình thường phát 10 event/phút nhưng đột ngột phát 50.000 event/phút; một region bình thường chiếm 5% traffic nhưng tăng lên 90%.

Có thể theo dõi:
- Count/rate theo source, tenant, key hoặc loại event.
- Mean, median, percentile và variance.
- Tỷ lệ null, invalid, duplicate và unknown enum.
- Record size distribution.
- Cardinality của key và số key mới.
- Event-time lag và độ trễ giữa event time với processing time.

Đừng áp dụng một ngưỡng toàn cục cho mọi tenant hoặc key nếu phân phối tự nhiên khác nhau. Có thể dùng baseline theo nhóm, rolling window hoặc robust statistics như median và median absolute deviation (MAD). Với hệ thống nhạy cảm, ngưỡng bất thường nên tạo signal để điều tra; không tự động loại bỏ dữ liệu chỉ vì một điểm nằm ngoài phân phối nếu chưa có policy.

## 12. Duplicate, ordering và timestamp bất thường

Distributed dataflow thường có retry, redelivery và nhiều partition. Vì vậy record có thể đến trùng hoặc không theo thứ tự event time.

Xử lý duplicate:
- Dùng eventId hoặc idempotency key ổn định.
- Xác định phạm vi deduplication: toàn job, theo key, theo window hay trong một khoảng thời gian.
- Giữ state dedup đủ lâu so với retry/redelivery horizon.
- Làm sink idempotent hoặc dùng transactional write khi cần.
- Đo duplicate rate và số record bị loại.

Xử lý ordering/time:
- Phân biệt event time, ingestion time và processing time.
- Xác định watermark và allowed lateness.
- Quy định record quá cũ được drop, cập nhật state, side output hay quarantine.
- Kiểm tra timestamp thiếu timezone, sai đơn vị (seconds/milliseconds) hoặc lệch clock.
- Không dùng eventTime làm duy nhất khóa dedup nếu nhiều event hợp lệ có thể cùng timestamp.

## 13. Poison record và giới hạn retry

Poison record là record luôn gây lỗi ở một operator, khiến cùng một partition hoặc batch lặp đi lặp lại. Ví dụ một chuỗi vượt parser limit, một enum không hỗ trợ hoặc một giá trị gây overflow.

Nếu retry không giới hạn, một record có thể giữ task bận, tăng lag và làm các record hợp lệ phía sau bị chặn. Cần phân biệt:
- **Transient failure:** timeout, network reset hoặc service tạm thời unavailable; retry có backoff và giới hạn.
- **Permanent data failure:** schema sai, field bắt buộc thiếu hoặc giá trị không hợp lệ; thường không retry cùng payload.
- **Code/configuration failure:** lỗi logic hoặc cấu hình; retry hàng loạt có thể làm tăng tải mà không sửa được nguyên nhân.

Đặt max attempts, exponential backoff, jitter và retry budget. Sau ngưỡng, chuyển record sang quarantine/DLQ hoặc dừng pipeline nếu tiếp tục có thể làm sai dữ liệu. Tránh retry đồng bộ trong cùng thread nếu điều đó giữ worker và làm cạn executor.

## 14. Quarantine và dead-letter queue

Quarantine/DLQ giữ record bị từ chối để điều tra hoặc xử lý lại. Một envelope DLQ nên có:
- Source/topic/file và partition/offset hoặc vị trí record.
- Event ID/correlation ID nếu có thể đọc an toàn.
- Schema version và parser/validator version.
- Error code và field path bị lỗi.
- Thời điểm nhận và số lần thử.
- Payload gốc hoặc bản đã mã hóa/được kiểm soát truy cập theo policy.
- Run ID và operator nơi record bị reject.

DLQ cũng cần giới hạn tài nguyên. Đặt retention, quota, maximum payload bytes, encryption, access control và cảnh báo khi backlog tăng. Nếu DLQ đầy, phải có policy: pause source, fail closed, spill sang durable storage hoặc áp dụng load shedding được phê duyệt. Không âm thầm bỏ record lỗi.

Replay từ DLQ cần đi qua validator hiện tại và có idempotency. Nếu schema hoặc business rule đã sửa, ghi lại validator version và replay run để biết record nào được chấp nhận sau thay đổi.

## 15. Log an toàn khi validation thất bại

Log nên giúp tìm record và nguyên nhân nhưng không phát tán dữ liệu nhạy cảm. Không ghi toàn bộ payload, token, password, access key, payment data hoặc thông tin cá nhân vào log mặc định.

Nên ghi metadata có kiểm soát:
- eventId đã mask/hash hoặc correlation ID.
- source, partition, offset và schema version.
- operator/validator name và version.
- error code, field path và rule name.
- payload size và parser depth/count nếu liên quan.
- action: rejected, quarantined, retried hoặc dropped theo policy.

Giới hạn độ dài error message và field value trong log. Sanitize newline/control characters để tránh log injection. Đặt access control và retention cho DLQ/log; áp dụng encryption khi payload gốc cần được giữ để điều tra.

Metrics không nên dùng eventId, customerId hoặc raw field làm label vì cardinality có thể tăng không giới hạn. Dùng label có tập giá trị nhỏ như source, validator, error_code, schema_version và action; định danh từng record nên nằm trong log/trace có kiểm soát.

## 16. Schema registry và kiểm soát contract

Với nhiều producer và consumer, schema registry hoặc kho contract version hóa giúp quản lý schema tập trung. Registry có thể lưu schema, version, compatibility policy và metadata; producer/consumer lấy schema theo ID hoặc subject.

Quy trình nên có:
1. Producer đăng ký schema mới trong CI hoặc release workflow.
2. Kiểm tra compatibility với version đang dùng.
3. Chạy contract test giữa producer và consumer.
4. Phát hành consumer có thể xử lý version mới.
5. Chuyển producer sang schema mới theo rollout plan.
6. Theo dõi unknown version, parse error và rejected rate.

Registry không tự bảo đảm dữ liệu thực tế tuân thủ schema. Producer có thể serialize sai, source có thể chứa record cũ hoặc dữ liệu bị hỏng. Consumer vẫn cần validate theo boundary và có policy cho unknown schema ID/version.

## 17. Kiểm thử validation và anomaly detection

Validation cần test cả trường hợp hợp lệ, biên và lỗi. Một bộ test hữu ích gồm:
- Schema hợp lệ của mọi version đang hỗ trợ.
- Thiếu từng field bắt buộc.
- Null, empty và default value.
- Type mismatch và numeric overflow.
- Chuỗi, array, map và payload ngay dưới/trên giới hạn.
- Nesting depth và token count vượt giới hạn.
- Malformed UTF-8 hoặc frame length sai.
- Timestamp tương lai, quá cũ và out-of-order.
- Duplicate eventId và replay sau retry.
- Unknown enum/field và schema version mới.
- Cross-field invariant bị vi phạm.
- DLQ full hoặc DLQ write timeout.

Fuzz testing có thể tạo input ngẫu nhiên để tìm parser crash, stack overflow hoặc trường hợp validation bỏ sót. Property-based testing giúp kiểm tra invariant như: payload vượt MAX_PAYLOAD_BYTES luôn bị từ chối trước parse; mọi record được chấp nhận phải có eventId hợp lệ; số item không vượt MAX_ITEMS.

Đối với anomaly detector, dùng fixture theo thời gian để kiểm tra false positive và false negative. Kiểm tra cả traffic bình thường theo mùa, giờ cao điểm, tenant mới và thay đổi hợp lệ sau rollout.

## 18. Metrics và alert cho validation

Đo validation để biết chất lượng dữ liệu và phát hiện regression:
- Records received và records accepted.
- Rejected count/rate theo error code.
- Quarantine/DLQ write count và backlog bytes.
- Payload size histogram trước và sau giải nén.
- Parser latency và validation latency.
- Unknown schema version count.
- Duplicate rate và late-event rate.
- Unknown field/enum count.
- Rate theo source/tenant với label có cardinality giới hạn.
- Số lần rate limit, admission reject và circuit breaker open.

Alert nên dựa trên rate và xu hướng, không chỉ count tuyệt đối. Ví dụ rejected rate tăng từ 0,01% lên 8% sau deployment có thể cho thấy producer/consumer schema mismatch. DLQ backlog tăng liên tục có thể cho thấy lỗi dữ liệu chưa được xử lý hoặc hệ thống điều tra không theo kịp.

Không dùng raw payload, eventId hoặc customerId làm metric label. Các label có cardinality không giới hạn làm metrics backend tốn bộ nhớ và có thể gây sự cố observability.

## 19. Quy trình xử lý một record lỗi

1. Nhận frame và kiểm tra byte-size trước parse.
2. Parse bằng parser có giới hạn depth/token/string.
3. Validate schema version, field presence, type và range.
4. Kiểm tra invariant nghiệp vụ và key/time semantics.
5. Nếu hợp lệ, chuyển record vào graph.
6. Nếu lỗi, tạo error envelope chỉ chứa metadata cần thiết.
7. Ghi DLQ/quarantine bền vững trước khi commit source offset nếu contract yêu cầu.
8. Emit metric và structured log có correlation ID, không log raw secret/payload.
9. Theo dõi retry, DLQ backlog và rejected rate.
10. Khi sửa producer/validator, replay có kiểm soát và idempotency.

~~~mermaid
flowchart TD
    A["Receive frame"] --> B["Check bytes and framing"]
    B --> C["Bounded parse"]
    C --> D["Schema validation"]
    D --> E["Business invariants"]
    E --> F["Accept into graph"]
    B --> Q["Reject / quarantine"]
    C --> Q
    D --> Q
    E --> Q
    Q --> L["Durable DLQ + safe metadata"]
~~~

## 20. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ validate sau deserialize | Payload lớn đã chiếm memory | Giới hạn byte và decompressed size trước parse |
| Chỉ kiểm tra wire size | Object graph có thể lớn hơn nhiều | Đo retained size và allocation |
| Cho phép unbounded array/depth | CPU/stack/memory exhaustion | Giới hạn token, depth, field và entry count |
| Ép kiểu im lặng | Mất precision hoặc overflow | Kiểm tra type, range và precision rõ ràng |
| Gộp missing, null và zero | Mất semantics | Định nghĩa từng trạng thái trong contract |
| Retry poison record vô hạn | Partition bị kẹt, lag tăng | Retry có giới hạn, quarantine permanent failure |
| Drop record lỗi không lưu dấu | Mất dữ liệu và khó audit | DLQ hoặc reject theo durability policy |
| Commit offset trước DLQ write | Record có thể mất | Phối hợp commit và quarantine bền vững |
| Log toàn bộ payload | Lộ dữ liệu và log injection | Log metadata an toàn, sanitize và mask |
| Metric label theo event/customer ID | Cardinality tăng không giới hạn | Dùng label có tập giá trị nhỏ |
| Ngưỡng anomaly quá cứng | False positive khi traffic thay đổi | Baseline theo nhóm và review policy |

## 21. Bài tập vận dụng

Một pipeline nhận OrderEvent từ broker. Payload JSON có eventId, schemaVersion, customerId, amount, currency, eventTime và items. Source hiện cho phép message tới 10 MB; parser tạo object tree hoàn chỉnh; validator chỉ kiểm tra amount không âm; record lỗi bị retry vô hạn.

**Câu hỏi:**

1. Những giới hạn nào cần áp dụng trước khi parse?
2. Vì sao giới hạn 10 MB trên wire chưa đủ bảo vệ memory?
3. Những field và invariant nào cần có trong OrderEvent contract?
4. Làm sao phân biệt missing, null, empty và default?
5. Khi schemaVersion chưa hỗ trợ, nên xử lý ra sao?
6. Làm thế nào để nhận biết duplicate và late event?
7. Record sai schema có nên retry vô hạn không?
8. DLQ cần lưu metadata nào và cần bảo vệ ra sao?
9. Khi nào nên quarantine, alert hoặc fail cả job?
10. Metrics nào giúp phát hiện producer bắt đầu gửi payload lớn hoặc schema sai hàng loạt?

**Đáp án gợi ý:**

1. Giới hạn frame bytes, decompressed bytes, nesting depth, token count, string length, array/map entries và parsing time.
2. Deserialize có thể tạo object graph, collection và string lớn hơn wire payload; payload nén còn có thể nở nhiều lần.
3. Xác định field bắt buộc/nullable, type, ID length, amount precision/scale/range, currency enum, timestamp timezone/future bound và max item count.
4. Quy định semantics riêng trong schema và không tự đổi mọi trạng thái thành zero hoặc empty.
5. Reject hoặc route sang DLQ/quarantine; pause source nếu version lạ xuất hiện trên diện rộng và có nguy cơ diễn giải sai dữ liệu.
6. Dùng eventId/idempotency key với retention phù hợp; phân biệt event time, ingestion time và processing time; định nghĩa watermark/allowed lateness.
7. Không. Schema lỗi thường là permanent failure; retry chỉ dành cho lỗi transient và phải có giới hạn.
8. Source, partition/offset, event ID an toàn, schema version, validator version, error code/field path, timestamp, attempts và payload được mã hóa/kiểm soát nếu cần giữ.
9. Quarantine cho lỗi cục bộ; alert cho tỷ lệ lỗi tăng; fail/pause khi schema regression diện rộng hoặc không thể ghi DLQ bền vững.
10. Payload size histogram, decompressed size, rejected rate theo error code/schema version/source, parser latency và DLQ backlog.


## 22. Ví dụ Java 17: kiểm tra kích thước và schema của OrderEvent

Ví dụ sau minh họa hai bước riêng: kiểm tra byte trước khi parse, sau đó kiểm tra record đã có kiểu. Parser thực tế cần có giới hạn token/depth/string riêng; byte-size gate không thay thế các giới hạn đó.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Set;

public class OrderEventValidator {
    private static final int MAX_PAYLOAD_BYTES = 256 * 1024;
    private static final int MAX_ID_LENGTH = 64;
    private static final int MAX_ITEMS = 100;
    private static final Set<String> CURRENCIES = Set.of("VND", "USD", "EUR");

    public record OrderEvent(
            String eventId,
            int schemaVersion,
            String orderId,
            String customerId,
            BigDecimal amount,
            String currency,
            Instant eventTime,
            List<String> items) {}

    public record ValidationResult(boolean accepted, String errorCode) {
        static ValidationResult ok() {
            return new ValidationResult(true, "OK");
        }

        static ValidationResult reject(String code) {
            return new ValidationResult(false, code);
        }
    }

    public static ValidationResult checkPayloadSize(byte[] payload) {
        if (payload == null) return ValidationResult.reject("NULL_PAYLOAD");
        if (payload.length > MAX_PAYLOAD_BYTES) {
            return ValidationResult.reject("PAYLOAD_TOO_LARGE");
        }
        return ValidationResult.ok();
    }

    public static ValidationResult validate(OrderEvent event, Instant now) {
        if (event == null) return ValidationResult.reject("NULL_RECORD");
        if (now == null) return ValidationResult.reject("MISSING_VALIDATION_TIME");
        if (!validId(event.eventId())) return ValidationResult.reject("INVALID_EVENT_ID");
        if (!validId(event.orderId())) return ValidationResult.reject("INVALID_ORDER_ID");
        if (!validId(event.customerId())) return ValidationResult.reject("INVALID_CUSTOMER_ID");
        if (event.schemaVersion() != 1 && event.schemaVersion() != 2) {
            return ValidationResult.reject("UNSUPPORTED_SCHEMA_VERSION");
        }
        if (event.amount() == null || event.amount().signum() < 0
                || event.amount().precision() > 14 || event.amount().scale() > 2) {
            return ValidationResult.reject("INVALID_AMOUNT");
        }
        if (event.currency() == null || !CURRENCIES.contains(event.currency())) {
            return ValidationResult.reject("UNSUPPORTED_CURRENCY");
        }
        if (event.eventTime() == null
                || event.eventTime().isAfter(now.plusSeconds(300))) {
            return ValidationResult.reject("INVALID_EVENT_TIME");
        }
        if (event.items() == null || event.items().size() > MAX_ITEMS) {
            return ValidationResult.reject("INVALID_ITEM_COUNT");
        }
        for (String item : event.items()) {
            if (item == null || item.isBlank() || item.length() > 128) {
                return ValidationResult.reject("INVALID_ITEM");
            }
        }
        return ValidationResult.ok();
    }

    private static boolean validId(String value) {
        return value != null && !value.isBlank() && value.length() <= MAX_ID_LENGTH;
    }
}
~~~

Ví dụ dùng BigDecimal để kiểm tra precision/scale cho amount và nhận now từ caller để test có thể cố định thời gian. Trong production, giới hạn currency, precision, timestamp và schema version phải lấy từ contract thực tế; các hằng số trong ví dụ chỉ là minh họa.

Luồng xử lý nên gọi checkPayloadSize trước parser. Chỉ khi payload đạt giới hạn mới parse thành OrderEvent, sau đó gọi validate. Nếu parse lỗi, trả error code có cấu trúc thay vì đưa raw exception hoặc payload vào log.

Trong ví dụ, byte array đã được tạo bởi tầng đọc frame. Với payload không đáng tin cậy, transport/framing layer phải kiểm tra length prefix và đếm số byte thực nhận trước khi cấp phát toàn bộ mảng; checkPayloadSize là lớp bảo vệ bổ sung trước parser, không thay thế giới hạn allocation ở tầng đọc.

## 23. Parser phải có giới hạn tài nguyên

Parser là code xử lý dữ liệu không đáng tin cậy. Cần cấu hình hoặc tự kiểm soát:
- Maximum bytes trước giải nén và maximum decompressed bytes.
- Maximum nesting depth.
- Maximum token count và object field count.
- Maximum string length và numeric token length.
- Maximum array/map entries.
- Maximum parsing time hoặc cancellation deadline nếu parser hỗ trợ.
- Charset hợp lệ và hành vi với malformed UTF-8.

Tránh parser cho phép entity expansion không giới hạn hoặc external entity resolution nếu không cần. Với XML, tắt external entities/DTD theo nhu cầu và giới hạn expansion. Với JSON, giới hạn nesting và token count. Với binary format, kiểm tra length prefix trước khi cấp phát buffer.

Không tin length do producer khai báo. So sánh length với bytes thực nhận và giới hạn trước khi cấp phát. Khi đọc stream, cần xử lý trường hợp frame bị chia qua nhiều network chunk và không cấp phát theo length chưa được kiểm tra.

## 24. Validation trong pipeline streaming và batch

Trong streaming, validation chạy liên tục trên từng record hoặc batch nhỏ. Cần tránh một record lỗi làm hỏng cả batch nếu policy cho phép cách ly record riêng.

Trong batch, có thể chọn:
- **All-or-nothing:** cả batch thất bại nếu một record không hợp lệ; phù hợp khi tính nguyên tử là yêu cầu.
- **Partial acceptance:** record hợp lệ tiếp tục, record lỗi được quarantine; cần báo cáo accepted/rejected count.
- **Threshold-based failure:** tiếp tục nếu tỷ lệ lỗi dưới ngưỡng, fail job nếu vượt ngưỡng.

Với partial acceptance, sink và checkpoint phải nhất quán. Không commit source offset cho batch nếu record bị reject mà chưa được ghi bền vững vào DLQ/quarantine theo contract. Nếu commit trước rồi DLQ write thất bại, record có thể mất.

## 25. Đặt validation trước stateful operator

Validation càng muộn càng tốn chi phí đã đầu tư và có thể làm state bị nhiễm dữ liệu sai. Các kiểm tra rẻ nên chạy sớm:
1. Byte/frame size trước parse.
2. Schema, field type và field count sau parse.
3. Range và cross-field invariant trước transform nặng.
4. Key/time validation trước partitioning, window hoặc keyed state.
5. Output schema validation trước sink.

Một số rule phụ thuộc dữ liệu tham chiếu hoặc state nên không thể kiểm tra ở ingress. Ví dụ customerId có tồn tại hay không cần lookup; duplicate theo eventId cần dedup state. Hãy phân biệt static validation với contextual validation và đặt chúng ở vị trí có đủ thông tin.

## 26. Resource protection và admission control

Validation không đủ nếu hệ thống vẫn nhận nhiều record hợp lệ hơn capacity. Bảo vệ tài nguyên cần kết hợp:
- Maximum payload bytes và decompressed bytes.
- Bounded queue theo record và byte.
- Per-tenant rate limit và concurrency limit.
- Batch size và in-flight request cap.
- State size/TTL/cardinality limit.
- Timeout, retry budget và circuit breaker cho dependency.
- Disk quota cho spill và DLQ.
- Admission control khi downstream quá tải.

Rate limit theo tenant giúp một producer không chiếm hết tài nguyên dùng chung. Tuy nhiên, quota cần có fairness và policy rõ ràng; không dùng field do client tự khai báo làm identity nếu chưa xác thực.

## 27. Anomaly response: cảnh báo, quarantine hay fail job?

Chọn action theo mức độ:

| Tình huống | Hành động gợi ý | Lý do |
|---|---|---|
| Field optional thiếu nhưng có default hợp lệ | Chấp nhận và ghi metric | Không vi phạm contract |
| Unknown field trong schema forward-compatible | Bỏ qua/giữ lại theo policy | Hỗ trợ rollout |
| Payload vượt hard byte limit | Reject trước parse, quarantine metadata | Bảo vệ memory/CPU |
| Schema version chưa hỗ trợ | DLQ hoặc pause source theo policy | Tránh diễn giải sai cấu trúc |
| Một record sai business invariant | Quarantine hoặc reject | Cô lập lỗi dữ liệu |
| Error rate tăng đột biến trên nhiều record | Alert và có thể fail fast | Có thể là producer/schema regression |
| Một key tạo traffic/state bất thường | Rate limit hoặc isolate key/tenant | Bảo vệ các partition khác |
| DLQ write thất bại | Pause/fail theo durability policy | Không làm mất record lỗi |

Không nên tự động drop dữ liệu chỉ vì detector đánh dấu anomaly. Với dữ liệu tài chính hoặc vận hành, quarantine và human review có thể an toàn hơn; với telemetry không quan trọng, load shedding có thể được chấp nhận nếu policy cho phép.

### Ghi nhớ

**Kiểm tra schema, kích thước và dữ liệu bất thường phải xảy ra trước khi record tiêu thụ quá nhiều tài nguyên hoặc làm sai state downstream.** Đặt giới hạn byte trước parse, giới hạn cấu trúc trong parser, xác thực schema và invariant ở boundary, theo dõi duplicate/time/distribution, và xử lý permanent failure bằng quarantine/DLQ có kiểm soát. Kết hợp validation với bounded queue, rate limit, concurrency limit, retry budget và metrics để bảo vệ cả correctness lẫn tài nguyên của pipeline.
