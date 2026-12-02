# Điều tra consumer chậm, backlog và độ trễ lan truyền

Một consumer có thể còn heartbeat, không báo lỗi và vẫn làm người dùng chờ nhiều phút. Một consumer khác có thể đọc rất nhanh nhưng đẩy công việc vào buffer nội bộ chưa xử lý. Vì vậy “consumer đang chạy”, “lag thấp” và “công việc đã hoàn tất” là ba nhận định cần bằng chứng riêng.

Trong Datadog, Data Streams Monitoring (DSM) giúp định vị chặng producer–queue–consumer có độ trễ hoặc throughput thay đổi. Kết hợp góc nhìn đó với broker metrics, traces, logs và tài nguyên giúp phân biệt thiếu capacity, hot partition, dependency chậm, rebalance và khoảng trống instrumentation. Bài này dùng Kafka consumer group thông thường làm ví dụ chính; các con số sự cố và kết quả lab bên dưới là dữ liệu minh họa.

## 1. Đặt câu hỏi theo kết quả người dùng đang chờ

Giả sử luồng xử lý đơn hàng:

```mermaid
flowchart LR
    P[orders-api] --> Q1[orders-topic]
    Q1 --> W[fulfillment-worker]
    W --> Q2[results-topic]
    Q2 --> N[notification-worker]
    W --> DB[(Inventory DB)]
    N --> M[Mail API]
```

Người dùng báo nhận thông báo chậm. Có ít nhất bốn khả năng:

- Event chờ lâu trong `orders-topic` trước khi worker nhận.
- Worker đã nhận nhưng chờ Inventory DB hoặc xử lý nội bộ lâu.
- Event kết quả chờ trong `results-topic`.
- Notification worker đã nhận nhưng Mail API trả lời chậm.

Không mặc định service cuối cùng là nguyên nhân chỉ vì nó giao kết quả cho người dùng. Trước khi thay đổi capacity, xác định mốc nào đã chậm và phạm vi nào bị ảnh hưởng.

Một mô tả sự cố có ích:

```text
Kết quả bị chậm: thông báo xác nhận sau đặt hàng
Bắt đầu quan sát bất thường: 09:12 UTC
Môi trường / cluster / topic / group:
Mốc nguồn: hệ thống chấp nhận yêu cầu tạo đơn
Mốc đích: trạng thái thông báo đã hoàn tất
Nhánh ảnh hưởng: toàn bộ hay chỉ một nhóm đơn hàng
Baseline và mục tiêu thời gian:
Thay đổi release/configuration/tải gần thời điểm đó:
```

Dùng một múi giờ nhất quán khi nối deployment events, logs và metric windows. Giữ cả thời điểm phát hiện và thời điểm bất thường bắt đầu; hai thời điểm này thường khác nhau.

## 2. Phân biệt những loại “tồn đọng”

### Tồn ở broker, tồn trong ứng dụng và tồn về nghiệp vụ

| Nơi công việc có thể nằm | Ví dụ bằng chứng | Điều chưa được chứng minh |
|---|---|---|
| Chưa được consumer đọc | Offset lag hoặc queue depth phù hợp | Bao lâu tới khi nghiệp vụ hoàn tất |
| Đã nhận vào process nhưng chưa xử lý | Buffer depth, in-flight tasks, worker queue | Broker lag có phản ánh toàn bộ số này không |
| Đang chờ dependency | Trace HTTP/DB, connection-pool wait | Thêm consumer có giúp được không |
| Đã xử lý nhưng chưa commit/ack | Completed logs cùng commit errors | Có bị xử lý lại sau restart không |
| Đã rời đường chính vì lỗi | Retry queue, DLQ, trạng thái thất bại | Công việc đã thành công chưa |

Trong Kafka, consumer position là vị trí đọc tiếp theo, còn committed position là điểm phục hồi đã lưu. Chúng có thể khác nhau. Client hoặc application buffering làm “đã đọc” khác với “đã hoàn tất xử lý”. [KafkaConsumer: offsets and position](https://kafka.apache.org/38/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html).

Một offset commit sớm có thể làm metric dựa trên committed offsets nhìn rất thấp trong khi công việc còn trong bộ nhớ. Commit muộn theo batch có thể làm lag theo commit cao hơn phần thực sự chưa xử lý. Đọc chính sách commit cùng metric, không đổi chính sách chỉ để giảm số trên dashboard.

### Các nguồn lag không có cùng mốc đo

| Nguồn | Ý nghĩa cần kiểm tra |
|---|---|
| DSM `data_streams.kafka.lag_messages` | Độ lệch theo offsets giữa produce và consume được theo dõi |
| DSM `data_streams.kafka.lag_seconds` | Độ lệch theo thời gian giữa produce và consume được theo dõi |
| Kafka Consumer integration `kafka.consumer_lag` | Chênh lệch broker offsets với consumer offsets được check thu thập |
| Client JMX `records-lag-max` | Giá trị lag lớn nhất theo current offset của client trong cửa sổ |
| Custom pending/completion metrics | Phụ thuộc định nghĩa công việc và thời điểm ứng dụng ghi nhận |

Các metric DSM có chiều topic, partition, consumer group và environment; chọn đúng scope khi so sánh. [DSM metrics and tags](https://docs.datadoghq.com/data_streams/metrics_and_tags/).

Kafka Consumer integration thu offsets rồi tính lag; chu kỳ và thứ tự thu cũng ảnh hưởng sai lệch tức thời. [Datadog Kafka Consumer integration](https://docs.datadoghq.com/integrations/kafka-consumer/).

Kafka ghi rõ `records-lag-max` dựa trên current offset, không phải committed offset. Không lấy nó so trực tiếp với một metric theo commit rồi coi khác biệt là mất dữ liệu. [Kafka consumer monitoring](https://kafka.apache.org/41/operations/monitoring/).

Offset distance cũng không phải lúc nào bằng số business events còn tồn, ví dụ khi có record đã bị compact hoặc những đơn vị trong log không tương ứng một công việc. Để ước tính capacity theo records, dùng đơn vị đếm và đường xử lý đã kiểm chứng.

## 3. Xác định latency đang kết thúc ở đâu

DSM phân biệt latency giữa các loại pathway:

| Loại | Mốc đo khái quát |
|---|---|
| `edge` | Produce ở upstream tới consume ở downstream |
| `internal` | Consume tới produce tiếp theo trong service |
| `full` | Nguồn của pathway tới điểm phía sau được theo dõi |
| `partial_edge` | Chỉ một phần quan hệ khi thiếu đầu được instrument |

Đọc `start`, `end`, `pathway_type` và đường đi cùng nhau. Một consumer chỉ nhận rồi gọi Mail API chưa được đo tới lúc gửi thư xong nếu mốc đích hiện tại là consume. [DSM pathway latency definitions](https://docs.datadoghq.com/data_streams/metrics_and_tags/).

Ví dụ timeline của một event:

```text
09:12:00.000  producer phát order.created
09:12:08.000  fulfillment-worker nhận event
09:12:08.700  worker phát result event
09:12:08.900  notification-worker nhận result
09:12:09.500  ứng dụng ghi nhận thông báo hoàn tất
```

Trong timeline minh họa, phần trước fulfillment consume chiếm khoảng tám giây. Kết luận hữu ích là điều tra vì sao event tới được checkpoint đó muộn. Chỉ nhìn Mail API khoảng 0,6 giây sẽ không giải thích được toàn bộ chậm trễ.

Không cộng p95 của từng chặng để tạo p95 toàn luồng: các percentile có thể thuộc những events khác nhau. Dùng pathway hoặc phép đo end-to-end phù hợp và giữ cùng population/cửa sổ.

Khi consumer dừng, những events đang chờ chưa tạo mẫu consume mới. Chart latency có thể không có điểm hoặc chỉ còn các mẫu cũ. Missing data phải được đọc cùng input, backlog và tiến độ xử lý, không được diễn giải thành latency bằng 0.

## 4. Khoanh vùng trong DSM trước khi đi vào một process

Bắt đầu với cùng environment, cluster, khoảng thời gian và consumer group của sự cố. Trong DSM, xem topology để xác định các nhánh có liên quan, rồi so sánh pathway latency và throughput trước/sau thời điểm bất thường. DSM hỗ trợ chuyển sang Infra, Logs và Traces để điều tra thành phần liên quan. [Data Streams Monitoring investigation views](https://docs.datadoghq.com/data_streams/).

Một bộ màn hình điều tra nên trả lời được:

1. Input của chặng tăng, giảm hay giữ nguyên?
2. Tốc độ tiến triển của consumer giảm từ khi nào?
3. Lag/backlog tăng ở toàn nhóm hay vài partitions?
4. Phần chậm nằm trước consume hay trong xử lý tiếp theo?
5. Có thay đổi release, lỗi hoặc dependency cùng thời điểm không?
6. Dữ liệu hiện có bao phủ đủ đường đó không?

Giữ filter scope trong bản ghi điều tra. Một topic trùng tên trên hai cluster, hai consumer groups cùng đọc topic, hoặc môi trường lab trộn với production có thể tạo chart tổng hợp gây hiểu nhầm.

Xem cả tổng backlog của nhóm lẫn partition có lag cao nhất. Tổng cho biết quy mô công việc, còn giá trị lớn nhất giúp phát hiện nhánh bị kẹt. Không cộng lag của các groups độc lập để gọi đó là số events duy nhất của hệ thống; mỗi group có tiến độ riêng.

Nếu các Agents hoặc clients cùng báo một series logic, kiểm tra cách metric được thu và tags trước khi cộng. Tránh biến dữ liệu trùng nguồn thành backlog tăng giả.

### Loại bỏ khoảng trống telemetry trước khi kết luận

Đối chiếu runtime/client với ma trận DSM khi metric vắng. Ví dụ tài liệu Kafka DSM ghi giới hạn tạo lag với Java `kafka-clients` 3.7.x; đây là giới hạn telemetry cần phân biệt với consumer đang theo kịp. [Kafka DSM support](https://docs.datadoghq.com/data_streams/setup/technologies/kafka/).

Một event lab hoặc traffic đã biết đi qua producer và consumer là positive control tốt. Nếu business logs còn tiến triển nhưng DSM mất dữ liệu, kiểm tra instrumentation, context và đường gửi telemetry. Nếu cả delivery hoặc consume cũng ngừng, điều tra đường ứng dụng/broker trước.

## 5. Dùng tốc độ thay đổi backlog để đánh giá phục hồi

Gọi:

- `B`: lượng công việc còn tồn trong phạm vi đang xét.
- `λ`: tốc độ công việc mới đi vào phạm vi đó.
- `μ`: tốc độ hoàn tất bền vững trong cùng đơn vị.

Với mô hình đơn giản, không có filtering, fan-out, retry hoặc mất dữ liệu:

```text
Mức tăng backlog mỗi giây ≈ λ - μ

Nếu μ > λ:
  Thời gian xả backlog ≈ B / (μ - λ)

Nếu μ ≤ λ:
  Chưa có thời gian xả hữu hạn khi các điều kiện giữ nguyên
```

Ví dụ consumer nhận tải 120 events/s nhưng hoàn tất 100 events/s trong 180 giây. Backlog thêm khoảng `20 × 180 = 3.600` events. Sau khắc phục, consumer hoàn tất 150 events/s trong khi input vẫn 120 events/s. Phần capacity dùng để xả tồn chỉ là 30 events/s, nên cần khoảng 120 giây để xả 3.600 events.

Lấy `3.600 / 150 = 24 giây` sẽ bỏ qua lượng công việc mới vẫn đang đến. Một hệ thống khôi phục đúng throughput đầu vào có thể ngừng tăng backlog nhưng chưa bao giờ xả được phần tồn cũ.

Đoạn JavaScript sau chỉ tính mô hình từ số nhập tay, không kết nối hoặc thay đổi hệ thống:

```javascript
function estimateDrain(backlog, incomingPerSecond, completedPerSecond) {
  const values = [backlog, incomingPerSecond, completedPerSecond];
  if (values.some(v => !Number.isFinite(v) || v < 0)) {
    throw new Error("Use non-negative finite values with matching units");
  }
  const net = completedPerSecond - incomingPerSecond;
  return {
    netDrainPerSecond: net,
    estimatedSeconds: backlog === 0 ? 0 : net > 0 ? backlog / net : null
  };
}

console.log(estimateDrain(3600, 120, 150));
// { netDrainPerSecond: 30, estimatedSeconds: 120 }
```

Đây là ước tính, không phải cam kết phục hồi. Kiểm tra các giả định trước khi sử dụng:

| Giả định | Vì sao có thể sai |
|---|---|
| Một input tương ứng một completion | Fan-out, filtering, batching hoặc retry làm đổi tỷ lệ |
| Đơn vị cùng nhau | Offset distance, records, bytes và business jobs khác nhau |
| Tốc độ ổn định trong thời gian tới | Input theo đợt, autoscaling hoặc downstream limits |
| Phân bố công việc không đổi | Messages cũ lớn hơn hoặc tốn xử lý hơn messages mới |
| Capacity ở mọi partition đều dùng được | Hot partition không tận dụng được tổng capacity |
| Metric đo tới đúng mốc | Poll rate có thể cao hơn completion rate |

Với retries, phân biệt attempts/s với công việc duy nhất hoàn tất/s. Một worker bận làm lại cùng poison message có thể tạo activity cao nhưng tiến độ hữu ích gần bằng 0.

## 6. Đi từ consumer group xuống partition và process

### Đọc offsets và assignment mà không sửa chúng

Khi cần đối chiếu broker-side, dùng công cụ Kafka đúng phiên bản và quyền describe phù hợp. Ví dụ lệnh chỉ đọc trên môi trường được phép:

```sh
bin/kafka-consumer-groups.sh \
  --bootstrap-server '<BOOTSTRAP_SERVERS>' \
  --command-config '<PATH_TO_CLIENT_PROPERTIES>' \
  --describe --group '<CONSUMER_GROUP>'
```

Thay các placeholder bằng cấu hình môi trường. File client properties giữ TLS/SASL cần thiết theo cơ chế cấp credentials; không đưa secret trực tiếp vào ví dụ hoặc in toàn bộ cấu hình.

`--describe` cho thông tin offsets/lag theo partition. Với cùng lệnh và group, các tùy chọn `--members --verbose` hoặc `--state` giúp xem assignment và trạng thái nhóm nếu bản CLI đang dùng hỗ trợ. [Kafka consumer-group operations](https://kafka.apache.org/44/operations/basic-kafka-operations/).

Lưu hai hoặc nhiều snapshot cùng timestamps để nhận ra tiến độ; một giá trị lag không cho biết đang tăng hay giảm. Một lỗi ACL, timeout hoặc group chưa có offset hợp lệ phải được ghi là thiếu bằng chứng, không đổi thành lag bằng 0.

Dữ liệu minh họa:

| Partition | Input events/s | Completion events/s | Backlog cùng đơn vị | Nhận xét |
|---|---:|---:|---:|---|
| 0 | 70 | 40 | 900 | Tồn tăng, tập trung tải |
| 1 | 10 | 10 | 0 | Theo kịp |
| 2 | 10 | 10 | 0 | Theo kịp |
| 3 | 10 | 10 | 0 | Theo kịp |

Tổng input là 100 events/s, completion là 70 events/s, nhưng điểm nghẽn tập trung ở partition 0. Nếu mỗi partition đã có một consumer riêng trong group thông thường, thêm một consumer khác không làm hai consumer cùng sở hữu partition 0. Nếu partition đó đang chia sẻ process với nhiều partitions khác, thay assignment/capacity có thể có tác dụng; cần xem tình trạng thật trước khi quyết định.

Điều tra phân bố key, kích thước record và chi phí xử lý theo loại event. Thay partitioning hoặc tăng partitions là thay đổi kiến trúc có ảnh hưởng ordering và phân bố key; không coi đây là thao tác tức thời luôn chia lại dữ liệu tồn cũ.

### Kiểm tra poll loop và rebalances

Một process còn heartbeat chưa chắc đang xử lý tiến triển. Theo dõi thời gian giữa các lần poll, lỗi commit, assignment changes và thời gian mất vào rebalances. Với consumer Java, batch xử lý quá lâu có thể vượt giới hạn poll; `max.poll.records` ảnh hưởng số record trả về mỗi poll, còn cơ chế group và timeout cần đọc theo client/protocol đang chạy. [Kafka consumer configuration](https://kafka.apache.org/44/configuration/consumer-configs/).

Không tăng mọi timeout cùng lúc. Nếu mỗi batch chờ dependency hàng phút, tăng timeout chỉ làm triệu chứng rebalance khác đi, chưa tạo thêm throughput. Nếu tách poll khỏi worker pool, phải quản lý buffer, ordering và commit theo phần thực sự xử lý xong.

Một vòng lặp xấu có thể là:

```text
dependency chậm
  -> xử lý batch quá lâu
  -> mất assignment hoặc commit thất bại
  -> đọc/xử lý lại công việc
  -> thêm tải dependency
  -> xử lý còn chậm hơn
```

Logs cần cho biết record/partition nào không tiến triển và trạng thái retry; tránh ghi payload khách hàng chỉ để chứng minh một offset đứng yên.

## 7. Nối chặng chậm với traces, logs và tài nguyên

Chọn service/instance hoặc partition liên quan trong đúng cửa sổ sự cố. Từ DSM đi sang traces/logs/infra, rồi kiểm tra từng giả thuyết bằng tín hiệu độc lập.

| Giả thuyết | Bằng chứng ủng hộ | Bằng chứng cần thêm trước hành động |
|---|---|---|
| Thiếu CPU | CPU/throttling tăng, processing time tăng | Profile hoặc chặng xử lý tiêu CPU; capacity limits |
| GC hoặc thiếu memory | Pauses, heap pressure, buffer tăng | Allocation/heap behavior và kích thước batch |
| DB chậm hoặc chờ pool | DB spans/pool wait tăng cùng completion giảm | Query/lock/connection limits của DB |
| HTTP dependency bị giới hạn | Timeout, 429/5xx, retry và duration tăng | Rate limit, concurrency và retry budget |
| Broker/network chậm | Fetch/produce requests chậm ở nhiều clients | Broker health, network, quotas và partitions |
| Hot key/partition | Lag tập trung trong khi phần khác rảnh | Phân bố key và chi phí xử lý của nhánh nóng |
| Poison message | Cùng record được thử lặp, progress đứng | Lỗi deserialize/validation và chính sách failure |
| Consumer không được cấp việc | Replica có nhưng assignment rỗng | Group, subscriptions và số partitions |

Một trace chậm là mẫu để hiểu đường thực thi. Trước khi gọi nó là nguyên nhân chính của toàn backlog, kiểm tra tỷ lệ traffic bị ảnh hưởng, thời điểm thay đổi và độ bao phủ sampling. Một trace lỗi hiếm có thể không giải thích được việc throughput giảm ở toàn nhóm.

Với logs có cấu trúc, các trường điều tra hữu ích gồm:

```json
{
  "service": "fulfillment-worker",
  "stage": "processing_completed",
  "event_id": "synthetic-lab-event-17",
  "attempt": 1,
  "topic": "orders-lab",
  "partition": 0,
  "offset": 417,
  "processing_ms": 280
}
```

Schema trên là ví dụ thiết kế ứng dụng. Query theo `stage` chỉ hoạt động sau khi log pipeline đã parse trường tương ứng. Event ID giúp đối soát, còn group/partition/offset giúp xác định vị trí record; chúng không tự thay trạng thái nghiệp vụ đáng tin cậy.

So sánh trước/sau theo cùng loại event. Nếu traffic chuyển từ payload nhỏ sang payload lớn, latency tăng có thể liên quan chi phí serialize, network hoặc processing. Đọc cả kích thước/phân bố và bytes rate; số messages/s không thể hiện đầy đủ tải.

## 8. Nhận ra độ trễ đang lan truyền giữa các chặng

Độ trễ lan truyền không yêu cầu mọi queue đều có backlog cao cùng lúc. Xét mô hình minh họa:

```text
producer 120 events/s
  -> orders-topic
  -> worker chỉ hoàn tất 80 events/s
  -> results-topic
  -> notifier có thể hoàn tất 100 events/s
```

`orders-topic` tồn thêm khoảng 40 events/s. `results-topic` chỉ nhận khoảng 80 events/s nên notifier vẫn theo kịp phần được đưa tới. Tuy nhiên những kết quả tới notifier đã già đi do chờ ở chặng trước.

Dấu hiệu có thể thấy:

| Tín hiệu | Dạng quan sát trong mô hình |
|---|---|
| Lag ở group của worker | Tăng |
| Edge từ producer tới worker | Tăng theo thời gian chờ của events đã được nhận |
| Lag ở group của notifier | Thấp hoặc không tăng đáng kể |
| Edge worker → notifier | Gần baseline |
| Full pathway từ nguồn tới notifier | Cao hơn baseline |
| Thời gian giao kết quả nghiệp vụ | Tăng dù notifier không quá tải |

Đây là suy luận từ mô hình và các mốc đo, không phải quy tắc mọi chart phải có đúng hình dạng đó. Coverage, aggregation và loại traffic có thể làm hình quan sát khác đi.

### Phục hồi upstream có thể làm downstream nghẽn

Sau sửa lỗi, worker có thể xử lý backlog với tốc độ 180 events/s trong khi traffic mới vẫn 120 events/s. Nếu notifier chỉ chịu được 140 events/s, `orders-topic` giảm tồn nhưng `results-topic` bắt đầu tăng khoảng 40 events/s trong giai đoạn worker xả nhanh.

Cần theo dõi cả đường phục hồi:

```text
worker tăng output để xả backlog
  -> notifier nhận traffic cao hơn bình thường
  -> Mail API hoặc connection pool đạt giới hạn
  -> retry tăng
  -> throughput hữu ích giảm
```

Đánh giá budget downstream trước khi mở mạnh concurrency hoặc replay. Có thể cần rate control, giới hạn in-flight và cơ chế backpressure để xả bền vững. Tốc độ xả lớn nhất tại một chặng chưa chắc là tốc độ phục hồi tốt nhất cho toàn luồng.

### Full latency còn cao sau khi capacity đã tốt

Khi đang nhận và xử lý các events cũ, tuổi của chúng vẫn cao. Vì vậy full latency có thể tiếp tục xấu trong lúc backlog đã giảm đều. Phân biệt “hệ thống còn xử lý dữ liệu cũ” với “capacity chưa phục hồi” bằng slope backlog, input/output và thời gian của event cohorts.

Ngược lại, chỉ xem events mới đi qua nhanh có thể che nhóm cũ còn kẹt. Nếu ứng dụng cho phép xử lý không theo thứ tự, kiểm tra cả công việc lâu nhất chưa hoàn tất hoặc trạng thái của cohort chịu sự cố.

## 9. Chọn hành động theo bằng chứng và kiểm tra tác dụng phụ

| Nguyên nhân có bằng chứng | Hướng xử lý cần đánh giá | Chỉ số xác nhận |
|---|---|---|
| Thiếu capacity nhưng có parallelism và downstream headroom | Tăng consumer capacity trong giới hạn thực tế | Completion tăng, backlog giảm, lỗi không tăng |
| Hot partition/key | Tối ưu xử lý nhánh nóng hoặc thiết kế lại phân bố key | Tồn ở partition nóng giảm và ordering vẫn đúng |
| DB/API chậm | Sửa dependency, query/pool hoặc giới hạn concurrency phù hợp | Dependency duration và completion phục hồi |
| Retry khuếch đại tải | Giới hạn retry, backoff và phân loại lỗi | Attempts giảm, unique completions tăng |
| Poison event chặn tiến độ | Xử lý lỗi hoặc tuyến failure đã thiết kế | Có outcome rõ cho record lỗi, phần còn lại tiến triển |
| Rebalance lặp do xử lý/poll không hợp lý | Điều chỉnh batch và mô hình xử lý theo semantics | Group ổn định, commit/progress đều |
| Broker/network/quota bất thường | Khắc phục lớp nền tảng tương ứng | Nhiều clients phục hồi cùng broker indicators |

Restart hàng loạt có thể thêm rebalances, làm mất cache và lặp lại công việc chưa commit. Nếu cần restart hoặc rollback release, gắn nó với giả thuyết và một phạm vi quan sát được. Ghi thời điểm thay đổi để đánh giá tác dụng thay vì thay nhiều cấu hình rồi chỉ nhìn chart cuối cùng.

Chuyển message sang DLQ có thể giảm tồn trên đường chính nhưng outcome vẫn là thất bại hoặc chờ xử lý lại. Đối soát DLQ/retry queue và trạng thái nghiệp vụ. Replay cần giới hạn tốc độ, idempotency và khả năng downstream chịu được lưu lượng bổ sung.

Không dùng việc bỏ qua offsets để gọi sự cố là đã phục hồi. Lag giảm do nhảy qua công việc không đồng nghĩa dữ liệu được xử lý. Nếu quy trình nghiệp vụ quyết định bỏ qua hoặc tái tạo một tập dữ liệu, phải ghi rõ outcome và cách đối soát của quyết định đó.

### Đánh giá rủi ro retention khi sự cố kéo dài

Tồn quá lâu có thể chạm điều kiện xóa dữ liệu của topic. Xem retention thực tế theo thời gian lẫn bytes, tuổi dữ liệu và disk headroom; lag theo offsets đơn thuần không đủ để suy ra thời gian còn lại.

Datadog cung cấp monitor templates cho lag cao, input rate giảm, offline partitions và lag tiến gần retention. Dùng chúng theo metric và integration thực có trong môi trường. [Kafka DSM monitors](https://docs.datadoghq.com/data_streams/kafka/monitors_and_automation/).

Nếu cần kéo dài retention để giữ dữ liệu, tính cả dung lượng lưu trữ và ảnh hưởng broker. Nếu cần giảm input, xác định công việc sẽ chờ ở đâu và mục tiêu người dùng bị ảnh hưởng thế nào. Chọn biện pháp theo thời gian còn lại của dữ liệu và capacity bền vững, không chỉ theo ngưỡng lag cố định.

## 10. Thực hành tạo backlog và đọc quá trình xả

Lab chỉ dùng dữ liệu tổng hợp trên topic và group riêng. Chuẩn bị producer/consumer đã được DSM instrument bằng tổ hợp hỗ trợ, broker integration/lag collection phù hợp, cùng logs completed có event ID. Xác nhận positive control trước khi tạo chậm.

Một kế hoạch tải có giới hạn:

| Giai đoạn | Thời lượng minh họa | Input mục tiêu | Capacity consumer mục tiêu | Kỳ vọng mô hình |
|---|---:|---:|---:|---|
| Baseline | 30 giây | 10 events/s | 20 events/s | Theo kịp, backlog gần 0 |
| Xử lý chậm | 60 giây | 10 events/s | 5 events/s | Tồn tăng khoảng 300 events |
| Phục hồi | Tối đa 30 giây tiếp theo | 10 events/s | 20 events/s | Xả khoảng 10 events/s |

Giới hạn producer ở tối đa 1.200 events và 120 giây; thêm deadline cho toàn bài lab. Consumer tiếp tục xử lý trong khoảng thời gian thu bằng chứng được giới hạn sau khi producer kết thúc. Các mức trên là mục tiêu của mô hình; dùng tốc độ đo được để tính kết quả thực tế.

Với xử lý tuần tự, một delay tổng hợp khoảng 200 ms mỗi event có thể tạo capacity quanh 5 events/s trước khi tính overhead. Chỉ thêm delay vào workload lab; không gọi dịch vụ bên ngoài hoặc tạo thanh toán/email thật.

Trình tự:

1. Xác nhận topic ban đầu rỗng, group riêng và không có worker khác chia sẻ group ngoài kế hoạch.
2. Ghi lại environment, cluster, topic/group, runtime/client/tracer cùng cửa sổ lab.
3. Chạy baseline và đối soát delivery với completed events.
4. Bật cơ chế chậm có kiểm soát trong worker lab, giữ input trong giới hạn.
5. Chụp backlog theo partition, input, completion và các pathway latency đúng mốc.
6. Gỡ delay, ghi thời điểm thay đổi và quan sát slope backlog cùng downstream.
7. Sau producer dừng, xác nhận mọi event có outcome; ghi riêng retries hoặc failures.

Nếu đổi delay bằng cách khởi động lại consumer, ghi thêm rebalance/startup time vào timeline. Nó là một biến của thử nghiệm và có thể làm khác kỳ vọng capacity đơn giản.

Pseudocode của phần xử lý tổng hợp:

```text
khi nhận record lab:
  ghi mốc processing_started và định danh đối soát
  chờ delay có giới hạn do lab cấu hình
  ghi mốc processing_completed
  commit/ack theo cơ chế delivery đã thiết kế
```

Checkpoint DSM tự động có thể nằm ở receive/poll trước delay. Đừng mặc định thời gian sleep của record hiện tại sẽ xuất hiện trong edge latency của chính nó. Xem thời gian chờ của các record đến sau cùng logs processing để giải thích biểu đồ.

Kết quả lab cần ghi số thực tế, không điền kỳ vọng thay cho số đo:

```text
Input đo được:
Completion đo được:
Backlog ban đầu / đỉnh / cuối:
Partition có lag cao nhất:
Mốc đầu/cuối của latency:
Ước tính thời gian xả từ net drain:
Thời gian xả đã quan sát:
Lý do chênh lệch hoặc dữ liệu chưa đủ:
Số event giao thành công / completed / lỗi / chưa rõ outcome:
```

Nếu vài chục giây chưa tạo đủ mẫu cho chart tổng hợp, ghi giới hạn đó và đối chiếu logs/offset snapshots. Không tăng tải vô hạn chỉ để đạt hình dạng mong muốn. Dừng lab khi chạm giới hạn tải, backlog hoặc tài nguyên đã đặt trước.

## 11. Xác nhận phục hồi và thiết kế cảnh báo có hành động

Một consumer đã “bắt kịp” cần được kiểm chứng trên nhiều mặt:

- Backlog của đúng group/partitions giảm về mức mục tiêu và tiếp tục ổn định dưới input bình thường.
- Completion hữu ích theo kịp input; không chỉ tăng số poll hoặc số retries.
- Các event chịu sự cố có outcome rõ, kể cả retry/DLQ và nhóm dữ liệu cũ.
- Latency tới mốc người dùng quan tâm phục hồi sau khi xả dữ liệu cũ.
- Downstream, broker và tài nguyên không bị chuyển điểm nghẽn sang chỗ khác.
- Telemetry vẫn có dữ liệu; chart yên không phải do producer/consumer đều dừng.

Một bộ cảnh báo có thể chia theo câu hỏi vận hành:

| Câu hỏi | Tín hiệu nên kết hợp |
|---|---|
| Người dùng đang chờ lâu hơn mục tiêu? | Pathway latency đúng mốc hoặc business completion latency |
| Tồn đang tăng bền vững? | Backlog/lag, slope và input/completion |
| Consumer không tiến triển khi còn việc? | Input hoặc tồn dương, thiếu completions, liveness |
| Một partition bị bỏ lại? | Max partition lag cùng tổng group |
| Dữ liệu sắp ra khỏi khả năng phục hồi? | Retention, tuổi/estimated lag, dung lượng |
| Phần lỗi đang tích tụ ngoài đường chính? | Retry/DLQ và failures cuối cùng |

Đặt scope theo cluster/topic/group và owner có thể hành động. Chọn evaluation window đủ lọc burst hợp lệ nhưng còn thời gian khắc phục trước deadline nghiệp vụ. Với thiếu dữ liệu, xác định khi nào có traffic được kỳ vọng và nguồn telemetry có còn khỏe không.

Alert cần kèm mốc đo, filter, dashboard/runbook và probe đầu tiên. Một con số lag không có group, partition, baseline hoặc thời gian tăng sẽ khó chuyển thành hành động đúng.

Giữ tag dimensions hữu hạn. Để event ID và chi tiết payload trong dữ liệu điều tra phù hợp; không dùng chúng làm metric tags của mọi event. Khi tăng debug logging hoặc thu thêm traces để điều tra, đặt thời hạn khôi phục để kiểm soát volume và chi phí thu thập.

## 12. Viết kết luận theo bằng chứng

Một báo cáo sự cố gọn nhưng kiểm chứng được có thể theo mẫu:

```text
Ảnh hưởng và thời gian:
Pathway/topic/group/partitions liên quan:
Mốc latency và nguồn lag đang dùng:
Baseline -> thời điểm bất thường:
Input / completion / backlog slope:
Giả thuyết được bằng chứng ủng hộ:
Tín hiệu loại bỏ các giả thuyết khác:
Thay đổi khắc phục và thời điểm:
Net drain dự kiến / quan sát:
Đối soát events cũ, retry và DLQ:
Kết quả downstream và nghiệp vụ:
Khoảng trống dữ liệu còn lại:
Cảnh báo hoặc capacity work cần bổ sung:
```

Ví dụ kết luận có ích: “Worker giảm completion từ khoảng 120 xuống 80 events/s cùng lúc thời gian chờ DB pool tăng. Lag tập trung ở hai partitions có nhiều tác vụ ghi. Sau khắc phục giới hạn pool và kiểm soát concurrency, completion bền vững đạt 150 events/s với input 120; tồn giảm khoảng 30 events/s, các event cũ đã có outcome và notifier không tăng lỗi.” Đây là dữ liệu minh họa, không phải một kết quả đã đo trong môi trường của bạn.

Cách điều tra này nối được triệu chứng người dùng với chặng chờ, điểm nghẽn và quá trình xả backlog. Nhờ phân biệt mốc consume, commit và completion, bạn có thể xác nhận hệ thống tiếp tục giao công việc đúng hạn, đồng thời phát hiện khi độ trễ chỉ được chuyển từ chặng này sang chặng khác.