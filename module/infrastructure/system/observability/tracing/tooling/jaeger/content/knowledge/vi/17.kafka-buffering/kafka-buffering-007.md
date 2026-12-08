# Consumer lag và phân biệt chậm tiêu thụ với partition bị dừng

## Mục tiêu và bối cảnh

Kafka cho phép producer ghi message vào topic trong khi consumer xử lý dữ liệu độc lập. Khi tốc độ ghi cao hơn tốc độ xử lý, message chưa được đọc sẽ tích lũy và consumer group xuất hiện **lag**. Lag tăng có thể là dấu hiệu hệ thống đang quá tải, nhưng cũng có thể do một partition không còn tiến triển, consumer liên tục rebalance, message xử lý bị kẹt hoặc partition không có dữ liệu mới.

Trong hệ thống dùng Jaeger v2, trace có thể nối hoạt động producer và consumer để giải thích một message đi qua ứng dụng như thế nào. Tuy nhiên, Jaeger không thay thế metric offset của Kafka: trace cho biết thời gian và quan hệ giữa các thao tác đã được instrument; consumer lag cho biết khoảng cách giữa vị trí consumer và dữ liệu đã có trong partition. Muốn chẩn đoán chính xác phải kết hợp cả hai với trạng thái consumer group và broker.

Bài học này thuộc chương **Bộ đệm Kafka** của module `OBSERVABILITY_TRACING_TOOLING_JAEGER`. Mục tiêu là đọc lag theo từng partition, nhận biết consumer chậm nhưng vẫn tiến triển, phân biệt partition không được tiêu thụ, tìm nguyên nhân từ assignment/rebalance/broker và dùng trace để điều tra thời gian chờ cùng thời gian xử lý.

## Consumer lag là gì?

Kafka lưu message trong từng partition theo thứ tự offset tăng dần. Consumer group đọc mỗi partition theo vị trí của consumer và lưu offset đã commit để có thể tiếp tục sau khi restart hoặc rebalance.

Một cách biểu diễn phổ biến của lag theo partition là:

\[
Lag = LogEndOffset - CommittedOffset
\]

Trong đó:

- `LogEndOffset` là offset kế tiếp ở cuối log mà broker báo cho partition tại thời điểm đo.
- `CommittedOffset` là offset consumer group đã commit, tức vị trí sẽ được dùng để khôi phục tiến độ theo cơ chế commit của client.
- `Lag` là khoảng cách offset chưa được group commit; nó thường được diễn giải gần đúng là số record còn phải xử lý.

Đây là phép đo theo offset, không phải thời gian chờ. Lag 10.000 record có thể chỉ tương đương vài giây ở topic có throughput rất cao, nhưng có thể là nhiều giờ ở topic ít message. Muốn ước lượng tuổi của dữ liệu đang chờ, cần thêm timestamp của message hoặc metric age/processing delay.

### Committed offset khác current position

Consumer client có một vị trí đọc hiện tại (position) và một vị trí đã commit. Position có thể đã tiến xa hơn committed offset vì consumer đã poll và xử lý một số record nhưng chưa commit. Do đó:

- Lag dựa trên committed offset có thể lớn hơn số record thực sự còn trong buffer xử lý của ứng dụng.
- Commit quá thưa có thể làm lag hiển thị cao dù consumer vẫn xử lý đều.
- Commit trước khi xử lý hoàn tất có thể làm lag trông thấp nhưng gây mất xử lý khi consumer lỗi.
- Với xử lý bất đồng bộ, cần bảo đảm commit không vượt qua record chưa hoàn tất theo semantics của ứng dụng.

Không dùng committed lag một mình để kết luận consumer có đang làm việc hay không. Hãy quan sát offset/records consumed, commit rate, processing rate và age của message cùng lúc.

## Đọc lag theo từng partition

Lag của một consumer group là tổng hợp từ nhiều partition, nhưng tổng số có thể che khuất một partition bị kẹt. Ví dụ:

| Partition | Log end offset | Committed offset | Lag |
|---|---:|---:|---:|
| `orders-0` | 120.000 | 119.700 | 300 |
| `orders-1` | 95.000 | 95.000 | 0 |
| `orders-2` | 110.000 | 82.000 | 28.000 |
| `orders-3` | 80.000 | 79.900 | 100 |
| **Tổng** | | | **28.400** |

Partition `orders-2` chiếm gần như toàn bộ lag. Nếu chỉ xem tổng lag, người vận hành có thể tăng số consumer hoặc tài nguyên cho cả group, trong khi nguyên nhân chỉ nằm ở một partition, một key nóng, một message lỗi hoặc một worker được gán partition đó.

Hãy xem tối thiểu các trường sau cho từng partition:

- Topic và partition ID.
- Log end offset và committed/current offset.
- Lag hiện tại và xu hướng lag qua nhiều lần đo.
- Consumer/member đang được gán partition, nếu có.
- Tốc độ record đến và tốc độ record được xử lý.
- Timestamp message cũ nhất chưa xử lý hoặc tuổi message nếu hệ thống có metric này.
- Trạng thái leader/replica và lỗi fetch nếu nghi vấn nằm ở broker.

Một partition có lag bằng 0 không nhất thiết đang được tiêu thụ tốt; có thể đơn giản là partition không có message mới. Một partition có lag cao cũng chưa chắc bị dừng; nó có thể đang xử lý đều nhưng tốc độ thấp hơn producer.

## Phân biệt consumer chậm với partition bị dừng

Điểm phân biệt quan trọng nhất là **tiến triển theo thời gian**. Chụp một ảnh lag tại một thời điểm không đủ. Cần quan sát offset và throughput qua nhiều khoảng đo.

| Dấu hiệu | Consumer chậm nhưng vẫn tiến triển | Partition không tiến triển |
|---|---|---|
| Committed/current offset | Vẫn tăng theo thời gian | Đứng yên hoặc chỉ tăng rất ít trong khi có dữ liệu mới |
| Lag | Thường tăng dần nếu arrival rate lớn hơn processing rate; có thể giảm khi consumer bắt kịp | Tăng liên tục nếu producer vẫn ghi, hoặc giữ nguyên ở mức cao nếu không có tiến triển |
| Records consumed rate | Có giá trị, thấp hơn tốc độ đến | Bằng 0 hoặc đột ngột giảm về 0 |
| Consumer assignment | Partition thường vẫn được gán cho member đang hoạt động | Có thể không được gán, member chết, rebalance lặp lại hoặc worker bị kẹt |
| Fetch activity | Vẫn có fetch request và record được nhận | Không fetch, fetch lỗi, hoặc fetch có dữ liệu nhưng ứng dụng không hoàn tất xử lý |
| Processing duration | Cao nhưng có thể đo được và tiếp tục hoàn tất | Có thể bị treo, chờ vô hạn hoặc lặp lại cùng một record |
| Phạm vi | Có thể ảnh hưởng nhiều partition hoặc toàn group | Thường tập trung ở một vài partition, member hoặc key |

### Ví dụ: consumer chậm nhưng vẫn chạy

Producer ghi trung bình 2.000 record/giây vào một nhóm partition. Consumer xử lý được 1.500 record/giây. Lag tăng khoảng 500 record/giây, nhưng committed offset vẫn tiến lên và records-consumed rate vẫn khác 0.

Đây là tình trạng thiếu throughput, không phải partition bị dừng. Cần tìm bottleneck như xử lý CPU, I/O, database, batch size, số partition, số consumer hoặc downstream rate limit. Nếu tốc độ xử lý có thể tăng lên trên tốc độ đến, lag sẽ giảm dần.

### Ví dụ: một partition bị dừng

Producer tiếp tục ghi vào `orders-2`, log end offset tăng từ 82.000 lên 90.000, nhưng committed offset giữ nguyên ở 81.500 trong nhiều phút. Các partition khác vẫn tiến triển bình thường.

Đây là dấu hiệu mạnh của partition không tiến triển. Cần kiểm tra partition có được assign không, consumer nào sở hữu nó, worker có bị block, message đầu tiên có lỗi lặp lại hay fetch request có thất bại. Nếu partition không có leader hoặc replica không sẵn sàng, kiểm tra broker metadata và trạng thái partition.

## Phân biệt các nguyên nhân khiến partition không tiến triển

“Partition bị dừng” thường là cách gọi trạng thái tiêu thụ không tiến triển. Bản thân partition là log trên broker; consumer mới là thành phần đọc và xử lý. Hãy phân loại theo các nhóm nguyên nhân:

### Không có consumer được gán partition

Partition có thể chưa được gán cho member nào do:

- Consumer group không có member hoạt động.
- Group đang ở trạng thái `PreparingRebalance` hoặc `CompletingRebalance` kéo dài.
- Consumer bị crash hoặc mất heartbeat.
- Lỗi subscription/metadata khiến assignment không hoàn tất.
- Số lượng consumer hoặc chiến lược assignor thay đổi liên tục.

Khi partition không có owner đang hoạt động, offset không tiến triển dù broker vẫn nhận message. Kiểm tra group state, members, assignment và log coordinator.

### Partition được gán nhưng worker không xử lý

Consumer có thể giữ assignment nhưng không hoàn tất record vì:

- Code xử lý block trên HTTP/database call.
- Thread pool nội bộ hết worker hoặc queue đầy.
- Một record gây exception và ứng dụng retry vô hạn.
- Consumer gọi `pause()` nhưng không `resume()` đúng lúc.
- Consumer không gọi `poll()` đủ thường xuyên.
- Xử lý async hoàn tất sai thứ tự hoặc callback không trả kết quả.
- Deadlock, lock contention hoặc cạn connection pool.

Trong trường hợp này, broker có thể vẫn thấy consumer heartbeat, nhưng offset không tiến. Cần kiểm tra log ứng dụng, thread dump/profiling, processing duration và metric pause/queue.

### Rebalance lặp lại

Consumer group có thể liên tục chuyển partition giữa các member. Nguyên nhân gồm consumer restart, network instability, heartbeat timeout, session timeout, xử lý lâu vượt `max.poll.interval.ms` hoặc thay đổi thành viên/assignment thường xuyên.

Rebalance làm gián đoạn việc đọc và có thể khiến lag tăng. Nếu một consumer xử lý batch quá lâu trước khi gọi `poll()` tiếp, coordinator có thể xem consumer là không tiến triển và thu hồi partition. Tăng `max.poll.interval.ms` có thể phù hợp khi thời gian xử lý batch thực sự dài và đã được đo, nhưng không nên dùng để che deadlock hoặc downstream call bị treo.

### Broker hoặc partition leader gặp sự cố

Nếu partition không có leader, consumer không thể fetch bình thường. Kiểm tra topic metadata, leader, replicas, ISR và broker logs. Nếu leader đang chuyển hoặc replica không đồng bộ, fetch có thể bị gián đoạn hoặc partition availability suy giảm.

Không nhầm tình trạng consumer không được assign với partition không có leader. Đây là hai lớp khác nhau: assignment thuộc consumer group; leader/replica thuộc Kafka cluster.

## Quy trình kiểm tra bằng Kafka CLI

### Xem lag của group

```bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-bootstrap:9092 \
  --group orders-processor \
  --describe
```

Trên Windows có thể dùng `kafka-consumer-groups.bat` thay cho script `.sh`. Kết quả thường có các cột như `TOPIC`, `PARTITION`, `CURRENT-OFFSET`, `LOG-END-OFFSET`, `LAG` và `CONSUMER-ID`/`HOST`/`CLIENT-ID` tùy phiên bản.

Đọc kết quả theo từng partition. Đừng chỉ nhìn dòng tổng hoặc một metric aggregate. Ghi lại offset hai hoặc nhiều lần cách nhau một khoảng thời gian để xác định current offset có tăng hay không và log end offset có tiếp tục tăng hay không.

### Xem member và assignment

```bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-bootstrap:9092 \
  --group orders-processor \
  --describe --members --verbose
```

Lệnh này giúp xác định member nào đang hoạt động và partition được gán cho member nào. Cú pháp và mức chi tiết phụ thuộc phiên bản Kafka. Nếu phiên bản hỗ trợ, có thể kiểm tra group state:

```bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-bootstrap:9092 \
  --group orders-processor \
  --state
```

Các trạng thái group như `Stable`, `PreparingRebalance` hoặc `CompletingRebalance` giúp xác định group có đang ở chu kỳ rebalance hay không. Nếu CLI không hỗ trợ tùy chọn này, dùng công cụ quản trị hoặc API phù hợp với phiên bản cluster.

### Kiểm tra topic và partition leader

```bash
kafka-topics.sh \
  --bootstrap-server kafka-bootstrap:9092 \
  --describe --topic orders
```

Kiểm tra leader, replicas và ISR cho partition đang có lag. Nếu leader là `-1` hoặc partition không có leader hợp lệ, đây là vấn đề availability của broker/partition. Nếu leader bình thường nhưng group không có consumer assignment, tập trung vào consumer group.

## Metrics cần theo dõi

Không có một metric lag duy nhất đủ để phân biệt mọi tình huống. Nên kết hợp metrics từ consumer client, consumer group exporter, broker và ứng dụng.

| Metric/tín hiệu | Nguồn | Ý nghĩa |
|---|---|---|
| Consumer group lag theo topic/partition | Kafka exporter hoặc group monitoring | Khoảng cách offset của từng partition. |
| `records-consumed-rate` | Kafka consumer client metrics | Tốc độ record consumer nhận/xử lý từ fetch path; không nhất thiết bằng tốc độ business processing hoàn tất. |
| `records-lag-max` | Kafka consumer client metrics | Lag lớn nhất quan sát từ phía consumer cho partition được quản lý, tùy client version. |
| `fetch-rate`, `fetch-latency-avg`, `fetch-size-avg` | Kafka consumer client metrics | Hoạt động và hiệu quả fetch. |
| `commit-rate`, commit latency | Kafka consumer client hoặc ứng dụng | Tần suất và thời gian commit offset. |
| Assigned partitions | Consumer client/group exporter | Số partition đang được member sở hữu. |
| Rebalance rate/duration | Consumer group metrics và log | Tần suất và chi phí gián đoạn do rebalance. |
| Processing rate | Metric ứng dụng | Số record xử lý thành công mỗi giây. |
| Processing duration/error/retry | Metric ứng dụng | Thời gian xử lý, lỗi và số lần thử lại. |
| Oldest message age | Ứng dụng hoặc pipeline metric | Tuổi của dữ liệu chưa xử lý, nếu được đo. |

Tên JMX metric và label có thể khác giữa Kafka client version, exporter và framework. Hãy kiểm tra metric thực tế được expose trước khi tạo alert. Đặc biệt, `records-consumed-rate` có thể tăng dù xử lý business chưa hoàn tất nếu ứng dụng poll batch rồi đưa vào queue nội bộ; cần thêm metric processing-completed.

### So sánh tốc độ đến và tốc độ xử lý

Gọi:

- `ingress_rate`: số record mới được producer ghi vào partition mỗi giây.
- `processing_rate`: số record consumer xử lý thành công mỗi giây.
- `lag`: số offset đang chờ theo phép đo group.

Trong một khoảng ổn định, nếu `ingress_rate > processing_rate`, lag có xu hướng tăng. Nếu `processing_rate > ingress_rate`, lag có thể giảm. Nếu cả hai bằng 0, lag có thể đứng yên vì partition không có dữ liệu mới hoặc consumer không hoạt động; cần xem offset và timestamp để phân biệt.

Một alert hữu ích thường kết hợp:

- Lag vượt ngưỡng theo partition.
- Lag tăng liên tục trong nhiều cửa sổ.
- Oldest message age vượt SLO.
- Processing rate bằng 0 trong khi ingress rate lớn hơn 0.
- Consumer assignment/rebalance hoặc fetch error bất thường.

Không đặt alert chỉ theo tổng lag cho mọi topic. Topic có throughput, retention và mức quan trọng khác nhau; ngưỡng cần theo đặc tính từng consumer group.

## Dùng Jaeger để phân tích producer và consumer

Consumer lag là metric offset; Jaeger bổ sung góc nhìn thời gian và đường đi của message. Để thấy quan hệ producer-consumer, instrumentation cần tạo span phù hợp và truyền trace context qua Kafka message headers.

### Producer span

Producer instrumentation thường tạo span cho thao tác gửi message. Span có thể chứa thông tin về messaging system, destination/topic, operation và partition hoặc message metadata theo semantic conventions/version đang dùng.

Producer span giúp trả lời:

- Ứng dụng bắt đầu gửi message khi nào?
- Gửi đến topic nào?
- Thao tác gửi hoàn tất nhanh hay chậm?
- Có lỗi khi gửi hoặc chờ broker acknowledgement không?

Producer span thường không thể cho biết consumer đã xử lý xong message hay chưa. Send thành công chỉ có nghĩa thao tác gửi đã được xác nhận theo cấu hình producer/broker, không phải business processing hoàn tất.

### Consumer span

Consumer instrumentation có thể tạo span cho thao tác nhận hoặc xử lý message. Span này giúp đo thời gian code xử lý, các lời gọi database/downstream và exception xảy ra trong consumer.

Consumer span giúp trả lời:

- Worker bắt đầu xử lý message khi nào?
- Xử lý mất bao lâu?
- Dependency nào nằm trên critical path?
- Có retry hoặc lỗi trong quá trình xử lý không?
- Message được xử lý theo batch hay từng record?

Với batch consumer, một consumer operation có thể liên quan nhiều message thuộc các trace khác nhau. Instrumentation có thể dùng span links thay vì ép tất cả message thành một parent duy nhất. Vì vậy, không giả định mọi producer và consumer span luôn tạo thành một cây parent-child đơn giản.

### Khoảng thời gian giữa producer và consumer

Nếu trace context được truyền qua headers và timestamp đồng bộ, khoảng từ producer send đến consumer process có thể giúp ước lượng thời gian message chờ trong hệ thống. Tuy nhiên, khoảng này không phải lúc nào cũng bằng chính xác Kafka queue delay vì có thể gồm:

- Producer batching và linger trước khi gửi.
- Broker acknowledgement và replication.
- Thời gian message nằm trong partition trước khi consumer đọc.
- Consumer poll batch nhưng chỉ xử lý message sau đó.
- Queue nội bộ trong ứng dụng.
- Clock skew giữa máy producer và consumer.
- Sampling, instrumentation thiếu hoặc context propagation không thành công.

Để đo queue age đáng tin cậy, nên ghi message timestamp hoặc enqueue timestamp và thời điểm consumer bắt đầu xử lý, đồng thời đối chiếu với Kafka lag/offset metrics. Trace giúp tìm đường đi và nguyên nhân xử lý; metric offset vẫn là nguồn chính cho tiến độ consumer group.

## Đọc trace để phân biệt chậm xử lý và chậm tiêu thụ

### Trường hợp A: consumer nhận record đều nhưng xử lý chậm

Trace cho thấy consumer span xuất hiện liên tục, mỗi span mất nhiều thời gian ở database hoặc dịch vụ downstream. Consumer offset vẫn tăng, records consumed/processing rate khác 0 nhưng thấp hơn ingress rate.

Hướng điều tra:

1. Mở trace consumer có duration cao.
2. Xác định span con dài nhất, ví dụ database query hoặc HTTP call.
3. So sánh thời gian xử lý với tốc độ record đến.
4. Kiểm tra connection pool, downstream latency, batch size và concurrency.
5. Tối ưu dependency hoặc tăng năng lực xử lý có kiểm soát.

Đây là tình trạng consumer chậm nhưng vẫn tiến triển. Tăng consumer count chỉ có ích nếu có partition đủ để phân phối và downstream có khả năng chịu thêm tải.

### Trường hợp B: một partition không tiến triển

Trace consumer cho partition đó ngừng xuất hiện, offset đứng yên, trong khi log end offset vẫn tăng. Các partition khác của group vẫn hoạt động.

Hướng điều tra:

1. Xác định member được gán partition qua `--describe --members --verbose`.
2. Kiểm tra log consumer member đó và group rebalance.
3. Kiểm tra thread/worker đang xử lý partition có bị block không.
4. Kiểm tra record lỗi đầu tiên, retry loop, pause state và callback async.
5. Kiểm tra broker leader/fetch errors nếu consumer không nhận được record.
6. Mở trace gần nhất của partition đó, đối chiếu message offset và processing timestamp nếu instrumentation ghi các trường này.

Nếu không có consumer span, chưa thể kết luận broker không phát message. Consumer có thể chưa tạo span, sampling loại trace, context bị mất hoặc instrumentation không bao phủ callback xử lý.

## Phân tích rebalance và `max.poll.interval.ms`

Kafka consumer cần tiếp tục poll theo cơ chế group management. Nếu thời gian giữa các lần `poll()` vượt `max.poll.interval.ms`, consumer có thể bị xem là không đáp ứng tiến độ và partition bị thu hồi để gán cho member khác. Điều này thường xảy ra khi ứng dụng xử lý batch quá lâu trong cùng thread poll.

Các dấu hiệu:

- Group state thường xuyên chuyển khỏi `Stable`.
- Log xuất hiện rebalance, revoke/assign partition hoặc max poll interval exceeded.
- Consumer member ID thay đổi liên tục.
- Lag tăng đột ngột quanh thời điểm rebalance.
- Processing span dài hơn thời gian poll budget.

Hướng xử lý:

- Đo thời gian xử lý batch P95/P99.
- Giảm `max.poll.records` để giới hạn số record mỗi poll nếu batch hiện quá lớn.
- Tối ưu xử lý hoặc chuyển việc nặng sang worker pool với cơ chế commit an toàn.
- Điều chỉnh `max.poll.interval.ms` dựa trên thời gian xử lý đo được và yêu cầu liveness.
- Kiểm tra `session.timeout.ms`, heartbeat và network stability theo cấu hình client/protocol.

Không tăng timeout vô hạn. Thời gian poll quá dài có thể làm phát hiện consumer chết chậm hơn và kéo dài thời gian phục hồi.

## Xử lý poison message và retry loop

Một record có payload lỗi hoặc vi phạm giả định nghiệp vụ có thể khiến consumer liên tục thất bại tại cùng offset. Nếu ứng dụng không có chính sách xử lý lỗi, partition có thể không tiến triển dù consumer vẫn heartbeat và fetch.

Các dấu hiệu:

- Current/committed offset lặp lại ở cùng vị trí.
- Log ghi cùng exception hoặc message key nhiều lần.
- Consumer span lặp lại cùng operation/offset với status Error.
- Retry count tăng nhưng processing-completed không tăng.
- Các partition khác vẫn tiến triển.

Quy trình xử lý:

1. Xác định topic, partition và offset bị kẹt.
2. Lấy log/trace liên quan, bảo vệ payload nhạy cảm.
3. Xác định lỗi do dữ liệu, schema, downstream hay bug code.
4. Chọn retry có giới hạn và backoff cho lỗi tạm thời.
5. Với lỗi không thể phục hồi, áp dụng dead-letter topic (DLT/DLQ) hoặc quy trình quarantine theo chính sách nghiệp vụ.
6. Chỉ commit/skip record sau khi có quyết định rõ ràng về semantics và khả năng mất dữ liệu.
7. Theo dõi offset tiến trở lại và xác nhận message được xử lý hoặc cách ly đúng.

Không reset offset hoặc nhảy qua record chỉ để làm lag về 0. Hành động đó có thể bỏ qua dữ liệu chưa xử lý hoặc khiến message được xử lý lặp. Cần phê duyệt theo runbook và ghi lại offset, lý do, người thực hiện và tác động nghiệp vụ.

## Phân biệt consumer bottleneck với broker/partition bottleneck

| Quan sát | Nghiêng về consumer | Nghiêng về broker/partition |
|---|---|---|
| Group assignment | Không ổn định hoặc partition không có owner | Assignment ổn định nhưng fetch lỗi từ broker |
| Consumer processing rate | Thấp, span xử lý dài hoặc worker block | Có thể bằng 0 do fetch không thành công |
| Broker leader/ISR | Bình thường | Leader thiếu, offline partition hoặc ISR suy giảm |
| Fetch latency/errors | Có thể bình thường nếu consumer không gọi fetch | Tăng lỗi, timeout hoặc latency bất thường |
| Các group khác đọc cùng topic | Có thể bình thường | Có thể cùng bị ảnh hưởng nếu lỗi ở partition/broker |
| Phạm vi | Một group/member hoặc một partition do key skew | Nhiều consumer group cùng partition/broker có thể bị ảnh hưởng |

Kiểm tra broker metrics và logs, bao gồm request latency, network, disk I/O, under-replicated/offline partitions và leader changes. Tên metric phụ thuộc exporter và phiên bản Kafka. Nếu nhiều consumer group cùng không đọc được một partition, khả năng lỗi broker/partition cao hơn so với lỗi logic riêng của một consumer.

## Thiết kế dashboard và cảnh báo

Dashboard consumer lag nên hiển thị đồng thời:

- Tổng lag theo consumer group.
- Lag theo topic và partition.
- Lag growth rate qua các cửa sổ 1, 5 và 15 phút.
- Log end offset và committed offset.
- Ingress rate và processing-completed rate.
- Oldest message age hoặc processing delay.
- Consumer member count, assigned partitions và rebalance rate.
- Processing duration/error/retry.
- Broker leader/ISR, offline partitions và fetch errors.

Một số quy tắc cảnh báo tham khảo:

| Điều kiện | Ý nghĩa | Hành động |
|---|---|---|
| Lag tăng liên tục và processing rate thấp hơn ingress rate | Consumer thiếu throughput | Xác định bottleneck xử lý/downstream và capacity. |
| Lag cao, offset không tăng, ingress rate lớn hơn 0 | Partition có thể bị kẹt | Kiểm tra assignment, worker, poison message và fetch. |
| Lag cao, không có member hoạt động | Consumer group không có worker | Kiểm tra deployment, crash loop và group coordinator. |
| Rebalance liên tục | Consumer không ổn định hoặc xử lý quá lâu | Kiểm tra poll interval, heartbeat, restart và network. |
| Oldest message age vượt SLO | Dữ liệu chờ quá lâu | Ưu tiên theo mức quan trọng nghiệp vụ. |
| Offline partition hoặc leader unavailable | Lỗi broker/partition availability | Điều tra Kafka cluster trước khi tăng consumer. |

Ngưỡng lag nên dựa trên tốc độ đến, SLO xử lý, retention và độ quan trọng của topic. Với topic ít traffic, lag vài chục record có thể đã là bất thường nếu message phải được xử lý trong vài giây; với topic telemetry lớn, lag hàng nghìn record có thể vẫn nằm trong SLA.

## Runbook chẩn đoán partition không tiến triển

1. Chạy `kafka-consumer-groups --describe` và ghi lại lag, current offset, log end offset cho từng partition.
2. Lặp lại phép đo sau một khoảng thời gian đủ để quan sát tiến triển.
3. Xác nhận producer vẫn ghi vào partition qua log end offset hoặc ingress metrics.
4. Kiểm tra consumer group state và danh sách members/assignment.
5. Nếu không có assignment, kiểm tra deployment, crash/restart, coordinator và rebalance logs.
6. Nếu có assignment nhưng offset đứng yên, kiểm tra worker thread, pause/resume, processing errors và poison message.
7. Nếu fetch không hoạt động, kiểm tra leader, ISR, broker health và network.
8. Dùng Jaeger để mở producer/consumer traces nếu có context propagation; xác định message nào mất thời gian ở đâu.
9. Đối chiếu processing rate, queue age, retry và downstream latency.
10. Khôi phục tiến triển, xác nhận offset tăng và lag giảm; ghi lại mọi thao tác thay đổi offset hoặc cách ly message.

## Checklist phân biệt chậm và dừng

- [ ] Đã xem lag theo từng partition, không chỉ tổng group.
- [ ] Đã so sánh log end offset và committed offset qua nhiều thời điểm.
- [ ] Đã kiểm tra ingress rate và processing-completed rate.
- [ ] Đã phân biệt committed offset với consumer current position.
- [ ] Đã xác định member được gán partition và group state.
- [ ] Đã kiểm tra rebalance, heartbeat và `max.poll.interval.ms`.
- [ ] Đã kiểm tra consumer pause state, worker pool, processing errors và retry.
- [ ] Đã kiểm tra leader, replicas, ISR và broker fetch errors.
- [ ] Đã xem oldest message age, không chỉ record-count lag.
- [ ] Đã dùng trace producer/consumer để tìm khoảng chờ và downstream bottleneck khi có instrumentation.
- [ ] Đã cân nhắc sampling/context propagation trước khi kết luận trace bị thiếu.
- [ ] Không reset/skip offset khi chưa đánh giá tác động dữ liệu và có phê duyệt.

## Ghi nhớ

Consumer lag là khoảng cách offset, không phải thời gian chờ. Hãy theo dõi từng partition và quan sát xu hướng: consumer chậm vẫn có offset và processing rate tiến lên; partition không tiến triển có offset đứng yên trong khi producer vẫn ghi. Xác định partition có được assign không, group có rebalance liên tục không, worker có bị block hoặc kẹt ở poison message không, và broker có leader/fetch bình thường không.

Jaeger giúp giải thích thời gian của producer và consumer, các dependency trong xử lý và lỗi từng message khi trace context được truyền qua Kafka headers. Khoảng giữa producer và consumer chỉ là ước lượng queue delay nếu timestamp, instrumentation và clock đáng tin cậy. Kết hợp trace với offset lag, processing rate, oldest message age và broker metrics để phân biệt consumer thiếu throughput với partition thực sự không tiến triển.

## Tài liệu tham khảo

- [Apache Kafka – Consumer Configs](https://kafka.apache.org/documentation/#consumerconfigs): `max.poll.interval.ms`, `max.poll.records`, heartbeat và các cấu hình consumer.
- [Apache Kafka – Consumer Groups](https://kafka.apache.org/documentation/#basic_ops_consumer_group): kiểm tra consumer group, offset và lag bằng Kafka CLI.
- [Apache Kafka – Monitoring](https://kafka.apache.org/documentation/#monitoring): metric broker và consumer cần theo dõi.
- [Apache Kafka – Design](https://kafka.apache.org/documentation/#design): partition log, offset và cơ chế consumer.
- [OpenTelemetry – Messaging semantic conventions](https://opentelemetry.io/docs/specs/semconv/messaging/): producer/consumer spans, messaging attributes và span links.
- [OpenTelemetry – Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/): truyền trace context qua message headers.
- [Jaeger v2.23 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): truy vấn trace và phân tích span trong Jaeger UI.
