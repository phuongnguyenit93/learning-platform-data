# Thời điểm đánh dấu, commit offset và bảo đảm giao ít nhất một lần

Kafka thường được đặt giữa Jaeger Collector và storage để hấp thụ đột biến lưu lượng, tách tốc độ ingest khỏi tốc độ ghi trace và cho phép mở rộng các tiến trình ingester độc lập. Tuy nhiên, việc dùng Kafka làm bộ đệm chỉ bảo vệ dữ liệu nếu consumer chỉ tiến offset sau khi span đã được ghi bền vững.

Trong Jaeger v2, collector xuất span vào Kafka topic; ingester dùng Kafka receiver đọc record rồi chuyển span qua pipeline tới storage backend. Thời điểm receiver đánh dấu record đã xử lý, thời điểm broker lưu offset và thời điểm storage xác nhận ghi dữ liệu là ba mốc khác nhau. Nếu chúng không được nối đúng thứ tự, Kafka có thể coi record đã hoàn tất trong khi trace chưa được lưu.

## 1. Luồng Collector → Kafka → Ingester → Storage

Jaeger v2 có thể chạy collector và ingester ở các tiến trình hoặc workload riêng:

~~~text
OpenTelemetry SDK
       |
       | OTLP
       v
Jaeger Collector
       |
       | Kafka exporter
       v
Kafka topic: jaeger-spans
       |
       | Kafka receiver / consumer group
       v
Jaeger Ingester
       |
       | jaeger_storage_exporter
       v
Storage backend
       |
       v
Jaeger Query / UI
~~~

Collector chịu trách nhiệm nhận span và ghi record vào topic. Ingester đọc các record thuộc những partition được gán cho consumer group của nó, giải mã payload OTLP rồi ghi span vào storage. Kafka giữ record trong log theo chính sách retention, vì vậy ingester có thể đọc lại từ offset đã commit sau khi khởi động lại hoặc sau khi partition được chuyển cho consumer khác.

Kafka là bộ đệm bền vững ở giữa hai tầng, nhưng không tự bảo đảm dữ liệu cuối cùng đã vào Elasticsearch, OpenSearch, Cassandra hoặc ClickHouse. Điều đó phụ thuộc vào cách consumer đánh dấu offset và cách storage exporter báo kết quả ghi.

## 2. Offset là vị trí đọc của từng partition

Mỗi record trong Kafka có một offset trong partition. Offset chỉ có ý nghĩa trong partition đó; offset 120 của partition 0 không có quan hệ thứ tự với offset 120 của partition 1.

Consumer có hai vị trí cần phân biệt:

- **Consumer position:** vị trí tiếp theo mà consumer sẽ đọc. Nó tiến lên khi consumer nhận record từ broker.
- **Committed offset:** vị trí đã được lưu cho consumer group trong Kafka. Khi consumer khởi động lại hoặc partition được gán cho consumer khác, việc đọc tiếp tục từ vị trí đã commit.

Committed offset biểu thị **offset của record kế tiếp cần đọc**, không phải offset của record vừa xử lý. Nếu record cuối cùng đã hoàn tất có offset 41, vị trí commit thông thường là 42. Offset trong log có thể có khoảng trống, vì vậy không nên giả định các số offset luôn liên tiếp.

~~~text
Partition 0:

offset:       40       41       42       43       44
record:      spanA    spanB    spanC    spanD    spanE
                         |
                         +-- record cuối đã ghi bền vững

committed offset = 42
record tiếp theo khi khởi động lại = offset 42
~~~

Kafka lưu committed offset theo consumer group và partition. Các replica ingester dùng cùng một group ID sẽ chia nhau các partition; mỗi partition tại một thời điểm chỉ được giao cho một consumer trong group. Nếu đổi group ID, consumer mới có một vị trí commit độc lập và có thể đọc lại hoặc bỏ qua dữ liệu tùy initial offset.

## 3. Mark offset và commit offset là hai thao tác khác nhau

Trong Kafka receiver của OpenTelemetry Collector, xử lý record thường gồm các bước:

1. Fetch record từ partition.
2. Decode payload thành telemetry.
3. Gọi pipeline phía sau bằng Consume.
4. Đánh dấu record đã được xử lý nếu kết quả phù hợp với chính sách message marking.
5. Consumer commit các offset đã đánh dấu về broker theo cơ chế autocommit hoặc offset commit của client.

**Marking** là ghi nhận nội bộ rằng record đã đủ điều kiện tiến vị trí đọc. **Commit** là lưu vị trí đó trong Kafka để lần khởi động hoặc lần phân công tiếp theo biết phải tiếp tục từ đâu. Kafka receiver có cơ chế autocommit theo chu kỳ; do đó record đã được mark có thể chưa được commit ngay tại thời điểm pipeline trả về. Khoảng trễ này thường tạo replay khi tiến trình dừng, chứ không làm mất record chưa commit.

Vì vậy, cụm từ “commit sau khi ghi” cần được hiểu là: chỉ đánh dấu offset sau khi pipeline đã trả về thành công từ thao tác ghi bền vững; sau đó cơ chế commit lưu vị trí đã đánh dấu. Nếu tiến trình dừng giữa hai mốc mark và commit, record có thể được đọc lại. Đây là một trường hợp tạo duplicate, nhưng không làm mất record đã ghi.

## 4. At-most-once, at-least-once và exactly-once

Thời điểm commit quyết định hệ thống nghiêng về kiểu giao nhận nào:

| Cách xử lý | Thứ tự | Hệ quả khi tiến trình lỗi |
| --- | --- | --- |
| Commit trước khi ghi storage | Commit offset → ghi span | Nếu lỗi sau commit nhưng trước khi ghi, record không được đọc lại và span bị mất |
| Commit sau khi ghi storage | Ghi span → mark/commit offset | Nếu lỗi sau khi ghi nhưng trước commit, record được đọc lại và có thể ghi trùng |
| Exactly-once end-to-end | Ghi storage và commit offset trong một giao dịch nguyên tử chung | Không được bảo đảm chỉ bằng Kafka consumer offset và một storage bên ngoài |

**At-most-once** ưu tiên tránh xử lý trùng, nhưng có thể mất span khi storage lỗi sau lúc offset đã tiến lên. **At-least-once** ưu tiên không bỏ qua record chưa được ghi; đổi lại một record có thể được xử lý nhiều lần khi có lỗi hoặc crash.

At-least-once không có nghĩa mọi span chắc chắn xuất hiện đúng một bản trong mọi storage. Nó có nghĩa hệ thống không đánh dấu record đã hoàn tất trước khi pipeline báo ghi thành công, đồng thời cho phép đọc lại khi chưa có commit. Nếu storage hỗ trợ ghi idempotent, việc đọc lại có thể không tạo thêm bản sao. Elasticsearch của Jaeger dùng ID tài liệu xác định từ span để lần ghi lại trong cùng index ghi đè tài liệu trước đó; điều này giảm duplicate trong tình huống retry, nhưng không biến toàn bộ pipeline thành exactly-once.

Không nên tuyên bố exactly-once chỉ vì bật Kafka producer idempotence hoặc bật consumer offset commit. Producer idempotence xử lý retry khi ghi record vào Kafka; consumer commit và ghi trace vào storage là một giao dịch khác. Nếu cần xử lý trùng ở storage, thiết kế khóa idempotency hoặc cơ chế deduplication phù hợp với backend.

## 5. Vì sao cấu hình mặc định có thể làm mất span?

Kafka receiver mặc định có:

- **message_marking.after: false**: receiver đánh dấu record trước khi pipeline hoàn tất.
- **message_marking.on_error: false**: record có lỗi xử lý không được đánh dấu trong các lỗi không vĩnh viễn.

Khi **after** là false, receiver có thể đánh dấu record trước khi gọi pipeline. Nếu storage exporter hoặc storage backend lỗi sau đó, offset đã có thể được commit và record sẽ không được đọc lại. Đặt **on_error: false** không khắc phục được lỗi này vì record đã được mark trước khi kết quả pipeline xuất hiện.

Một lỗi khác đến từ pipeline. Ngay cả khi receiver chờ kết quả, pipeline có thể trả thành công quá sớm:

- **batch processor** chuyển batch sang goroutine nền rồi trả thành công ngay. Lỗi export về sau không còn quay lại receiver.
- Exporter queue không có **wait_for_result: true** có thể báo thành công ngay khi enqueue, trước khi storage ghi xong.
- Elasticsearch/OpenSearch mặc định dùng chế độ ghi **async**, buffer span ở client và trả thành công trước khi bulk request được xác nhận.

Chỉ đổi receiver sang marking after là chưa đủ. Storage phải báo lỗi thật, và mọi thành phần giữa receiver với storage phải chờ kết quả đó trước khi trả thành công.

## 6. Cấu hình receiver để chỉ mark sau khi xử lý thành công

Với Jaeger v2, Kafka receiver có thể cấu hình:

~~~yaml
receivers:
  kafka:
    brokers:
      - kafka-1:9092
      - kafka-2:9092
    group_id: jaeger-ingesters
    traces:
      topics:
        - jaeger-spans
      encoding: otlp_proto
    initial_offset: earliest
    message_marking:
      after: true
      on_error: false
~~~

Ý nghĩa:

- **after: true**: chỉ mark record sau khi pipeline trả về.
- **on_error: false**: record lỗi không bị đánh dấu là đã xử lý; consumer giữ vị trí để retry hoặc đọc lại.
- **initial_offset: earliest**: khi group chưa có committed offset, bắt đầu từ record sớm nhất còn trong topic.
- **group_id**: phải ổn định giữa các replica thuộc cùng một ingester group.

initial_offset chỉ có tác dụng khi group chưa có offset đã commit. Nó không tự đưa consumer về đầu topic mỗi lần restart. Nếu group đã có committed offset, consumer tiếp tục từ vị trí đó. Muốn replay có chủ đích, operator phải thực hiện reset offset theo quy trình kiểm soát.

Với Kafka receiver, lỗi xử lý có thể khiến partition bị pause cho tới khi consumer group rebalance. Receiver cũng có tùy chọn **error_backoff** để thử lại record lỗi tại chỗ và rewind về record đó khi cần. Không nên bật chính sách đánh dấu lỗi thành công nếu mục tiêu là at-least-once, vì như vậy poison record có thể bị bỏ qua.

## 7. Làm cho storage trả kết quả ghi thật

Storage exporter phải chỉ trả thành công khi backend đã xác nhận ghi dữ liệu bền vững.

| Storage | Hành vi ghi | Yêu cầu |
| --- | --- | --- |
| Cassandra | Ghi đồng bộ và trả lỗi khi ghi thất bại | Đảm bảo exporter truyền lỗi về receiver |
| ClickHouse | Ghi đồng bộ và trả lỗi khi ghi thất bại | Đảm bảo exporter truyền lỗi về receiver |
| Elasticsearch | Mặc định async, có thể trả thành công trước bulk flush | Đặt **write_mode: sync** |
| OpenSearch | Cần dùng chế độ ghi đồng bộ tương ứng của backend | Xác minh cấu hình và phiên bản đang chạy |

Với Elasticsearch, cấu hình **write_mode: sync** khiến mỗi batch được gửi bằng một bulk request đồng bộ. Storage chỉ trả thành công sau khi backend xác nhận; nếu một span không được lưu, thao tác ghi trả lỗi cho pipeline.

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200
          write_mode: sync
          poison_pill_handling: drop
          bulk_processing:
            max_bytes: 10000000
~~~

Ví dụ trên chỉ minh họa phần backend. Trong production, bổ sung TLS, authentication, index settings và endpoint thực tế. Với OpenSearch, dùng component OpenSearch và cấu hình tương thích của phiên bản Jaeger đang triển khai.

Đối với Elasticsearch, xác nhận index giữ mặc định **index.translog.durability: request** nếu dựa vào phản hồi bulk để coi document đã bền vững. Nếu index đặt durability async, backend có thể xác nhận trước khi translog được đồng bộ xuống đĩa.

## 8. Pipeline phải chờ kết quả storage

Để giữ lỗi ghi storage truyền ngược về Kafka receiver:

- Không dùng **batch processor** trong traces pipeline của ingester.
- Nếu exporter có queue, bật **wait_for_result: true**.
- Bật **block_on_overflow: true** để queue đầy thì chờ có chỗ, không trả lỗi enqueue ngay cho receiver.
- Bật **retry_on_failure** và đặt **max_elapsed_time: 0** để retry không tự hết hạn khi storage tạm thời lỗi.
- Dùng batching bên trong exporter queue nếu cần gộp nhiều record thành một bulk request.

Ví dụ cấu hình exporter:

~~~yaml
exporters:
  jaeger_storage_exporter:
    trace_storage: primary
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 0
    queue:
      wait_for_result: true
      block_on_overflow: true
      sizer: bytes
      num_consumers: 1
      queue_size: 104857600
      batch:
        sizer: bytes
        flush_timeout: 200ms
        min_size: 1048576
        max_size: 4194304
~~~

Trong cấu hình đầy đủ, traces pipeline của ingester dùng **processors: []**:

~~~yaml
service:
  pipelines:
    traces:
      receivers: [kafka]
      processors: []
      exporters: [jaeger_storage_exporter]
~~~

Không thêm batch processor vào pipeline này. Batching đã được thực hiện bên trong exporter queue, nơi mỗi request chỉ được xác nhận sau khi batch chứa nó được ghi thành công. Nếu queue đầy, **block_on_overflow** giữ lời gọi chờ thay vì trả lỗi enqueue trước khi retry logic có cơ hội xử lý.

## 9. Xử lý poison record và dead-letter

Một **poison record** là record mà storage từ chối vĩnh viễn, ví dụ span có attribute sai kiểu gây mapping conflict. Retry vô hạn một record như vậy không làm backend khỏe lại; nó có thể giữ offset của partition và chặn mọi record phía sau.

Có hai chính sách chính:

| Chính sách | Hành vi | Đánh đổi |
| --- | --- | --- |
| **poison_pill_handling: drop** | Bỏ span bị backend từ chối vĩnh viễn, ghi log/metric và cho batch tiếp tục | Partition không bị kẹt, nhưng span lỗi bị mất có chủ đích |
| **Dead-letter pipeline** | Chuyển span bị từ chối sang topic hoặc sink riêng để kiểm tra/sửa lại | Giữ được dữ liệu lỗi, nhưng cần vận hành thêm pipeline và retention cho DLQ |

Nếu yêu cầu bảo toàn cả span không hợp lệ, hãy dùng dead-letter pipeline thay vì drop. Với Elasticsearch/OpenSearch ở chế độ sync, Jaeger storage exporter có thể phân biệt lỗi tạm thời như HTTP 429 hoặc node unavailable với lỗi document vĩnh viễn. Pipeline retry lỗi tạm thời; span bị từ chối vĩnh viễn được chuyển sang DLQ theo cấu hình.

Nếu chọn **poison_pill_handling: fail** và retry vô hạn, một span không thể ghi có thể chặn partition mãi mãi. Đây là chính sách giữ nguyên dữ liệu nhưng cần cảnh báo, quy trình sửa mapping hoặc quy trình xử lý DLQ; không nên để partition bị chặn mà không có giám sát.

Lưu ý: khi drop poison span, cam kết at-least-once chỉ áp dụng cho record có thể xử lý thành công và các lỗi tạm thời. Span bị từ chối vĩnh viễn đã được loại theo chính sách vận hành. Khi dùng DLQ, sink của DLQ cũng phải xác nhận đồng bộ; một queue fire-and-forget ở cuối DLQ có thể tái tạo lỗi mất dữ liệu.

## 10. Sơ đồ thứ tự xử lý đúng

~~~text
Kafka receiver fetch record
          |
          v
Decode OTLP record
          |
          v
Consume traces pipeline
          |
          v
Exporter queue nhận batch
          |
          +---- Queue đầy? ---- Có ----> Chờ chỗ trống
          |                                  |
          +----------------------------------+
          |
          v
Storage exporter gửi bulk đồng bộ
          |
          +---- Storage lỗi tạm thời? ---- Có
          |                                  |
          |                           Retry không hết hạn
          |                                  |
          +<---------------------------------+
          |
          +---- Storage từ chối vĩnh viễn?
          |             |
          |             +--> Drop có log hoặc ghi DLQ
          |
          v
Pipeline trả kết quả thành công
          |
          v
Kafka receiver mark offset
          |
          v
Kafka commit vị trí đã mark
~~~

Nếu tiến trình dừng sau khi storage ghi thành công nhưng trước khi Kafka commit offset, record sẽ được đọc lại. Đây là cửa sổ tạo duplicate có chủ đích của at-least-once. Nếu tiến trình dừng trước khi storage xác nhận ghi, offset chưa được mark và record được đọc lại để thử lần nữa.

## 11. Vì sao retry có thể tạo duplicate?

Xét một record ở offset 105:

1. Ingester đọc record 105.
2. Storage ghi span thành công.
3. Ingester dừng trước khi offset 106 được commit.
4. Consumer khác nhận partition và bắt đầu từ committed offset 105.
5. Record 105 được xử lý lại.

Storage có thể nhận cùng một span lần thứ hai. Nếu backend ghi idempotent theo span ID, thao tác retry có thể ghi đè bản trước. Nếu backend hoặc pipeline không hỗ trợ idempotency, cần chấp nhận duplicate hoặc triển khai deduplication ở tầng phù hợp.

Với Elasticsearch của Jaeger, mỗi span document có ID xác định từ nội dung span. Ghi lại cùng span trong cùng index sẽ ghi đè document cũ. Khi index rollover giữa hai lần ghi, cùng span có thể xuất hiện trong hai index khác nhau; vì vậy không nên gọi cơ chế này là exactly-once toàn hệ thống.

Không được khắc phục duplicate bằng cách commit offset sớm hơn thời điểm storage xác nhận. Cách đó biến nguy cơ duplicate thành nguy cơ mất span.

## 12. Partition, consumer group và khả năng mở rộng

Kafka phân phối partition cho các thành viên trong cùng consumer group. Mỗi partition chỉ được xử lý bởi một consumer trong group tại một thời điểm; các partition khác nhau có thể được xử lý song song.

Điều này có ba hệ quả:

- Số partition là giới hạn song song tối đa hữu ích cho một consumer group.
- Tăng số replica ingester chỉ tăng năng lực đến tối đa một consumer hoạt động cho mỗi partition.
- Nếu một record lỗi giữ offset của partition, các record sau trong partition đó bị chặn; partition khác vẫn có thể tiếp tục.

Ví dụ topic có 6 partition và 2 ingester replica trong cùng group: mỗi replica thường nhận khoảng 3 partition. Tăng lên 6 replica có thể phân phối mỗi partition cho một replica. Tăng lên 10 replica không tạo thêm 4 luồng xử lý hữu ích cho topic 6 partition.

Trong cấu hình at-least-once có queue wait_for_result, receiver xử lý tuần tự từng partition và xử lý các partition song song. Vì vậy, batch gửi storage được hình thành từ số partition đang được ingester tiêu thụ; tăng batch.max_size một mình không làm batch lớn hơn nếu topic có quá ít partition.

Chọn số partition theo throughput, kích thước record, thứ tự cần giữ và số consumer dự kiến. Không tăng partition tùy tiện nếu ứng dụng phụ thuộc thứ tự theo key hoặc cần kế hoạch mở rộng group ổn định.

## 13. Initial offset, retention và replay

Kafka receiver có thể bắt đầu từ:

- **earliest**: đọc từ record sớm nhất còn trong topic nếu consumer group chưa có committed offset.
- **latest**: bắt đầu từ record mới được ghi sau khi consumer group khởi tạo, bỏ qua dữ liệu cũ còn tồn tại trong topic.

Sau khi group đã có committed offset, giá trị initial offset không thay thế vị trí đó. Muốn replay một khoảng dữ liệu, operator cần reset offset cho đúng topic, partition và group ID.

Retention của topic phải dài hơn thời gian outage dự kiến cộng thời gian cần để consumer xử lý hết backlog. Nếu storage dừng trong nhiều giờ, Kafka có thể tích lũy record; nếu retention hết hạn trước khi ingester phục hồi, record cũ bị xóa dù offset chưa tiến tới chúng. Khi đó, at-least-once không thể cứu dữ liệu đã hết retention.

Trước khi reset offset:

1. Xác định consumer group chính xác của ingester.
2. Dừng hoặc phối hợp tất cả ingester trong group để tránh commit đồng thời.
3. Ghi lại offset hiện tại và phạm vi record cần replay.
4. Kiểm tra retention để chắc chắn record còn tồn tại.
5. Chọn partition và offset đích có kiểm soát.
6. Khởi động lại ingester và theo dõi consumer lag cùng kết quả ghi storage.

Reset offset về quá khứ có thể tạo duplicate; reset về phía trước có thể bỏ qua span. Không dùng reset-offset như cách chữa lỗi storage hoặc mapping khi chưa hiểu record đang bị chặn.

## 14. Quan sát lag và partition bị pause

Khi at-least-once được bật, một partition có thể dừng tiến lên trong lúc storage lỗi. Theo dõi:

- Consumer group lag theo topic và partition ở phía Kafka broker.
- Số record được đọc, số record xử lý thành công và số lần retry.
- Queue occupancy, queue overflow và thời gian chờ trong exporter.
- Lỗi bulk write, HTTP 429, lỗi mapping và lỗi xác thực storage.
- Log của ingester có topic, partition và offset bị lỗi.
- Số span bị drop hoặc chuyển sang dead-letter.

Jaeger Kafka receiver có metric offset lag như **otelcol_kafka_receiver_offset_lag**. Khi partition bị pause, receiver có thể ngừng báo metric cho partition đó; vì vậy không được hiểu việc series biến mất là lag đã về 0. Hãy đối chiếu consumer-group lag trực tiếp trên Kafka và log ingester.

Một partition bị pause do lỗi có thể không tự phục hồi chỉ bằng cách restart ingester, vì consumer sẽ tiếp tục từ committed offset và gặp lại record gây lỗi. Cần sửa nguyên nhân storage, cấu hình retry/backoff hoặc xử lý poison record theo chính sách DLQ/drop. Jaeger log ghi topic, partition và offset để operator xác định record cần điều tra.

## 15. Producer và độ bền của Kafka topic

At-least-once ở phía ingester chỉ có ý nghĩa nếu record đã được lưu đủ bền trong Kafka trước khi ingester đọc. Cấu hình producer và broker là một lớp bảo vệ riêng:

- Dùng replication factor phù hợp, thường là 3 cho topic production.
- Kết hợp producer acknowledgement **acks=all** với **min.insync.replicas** phù hợp, ví dụ 2 khi replication factor là 3.
- Bật idempotent producer nếu exporter/client hỗ trợ để hạn chế duplicate do retry ở phía ghi Kafka.
- Đặt retention theo thời gian outage và backlog cần hấp thụ.
- Giám sát ISR, under-replicated partitions và broker disk.

Với acks=all, leader đợi các in-sync replicas xác nhận. Nếu số ISR thấp hơn min.insync.replicas, broker từ chối ghi thay vì xác nhận một record với mức replication thấp hơn chính sách. Idempotent producer giúp chống duplicate do retry ở phía producer; nó không thay thế commit-after-storage ở phía ingester.

Jaeger Kafka exporter dùng Kafka exporter của OpenTelemetry Collector Contrib. Kiểm tra cấu hình producer mà phiên bản component đang dùng hỗ trợ; không sao chép tên tham số Java Kafka producer vào cấu hình Collector nếu schema exporter sử dụng tên khác.

## 16. Bài thực hành: mô phỏng crash và lỗi storage

Tạo môi trường thử nghiệm gồm Jaeger v2 collector, Kafka, Jaeger v2 ingester và storage backend. Gửi các trace có trace ID dễ nhận diện, sau đó quan sát offset, consumer lag và dữ liệu trong Jaeger.

Thực hiện:

1. Tạo topic jaeger-spans có ít nhất 3 partition và cấu hình replication/retention phù hợp cho lab.
2. Cấu hình collector dùng Kafka exporter để ghi OTLP protobuf vào topic.
3. Cấu hình ingester dùng group ID cố định và initial offset earliest.
4. Bật message_marking.after true và on_error false.
5. Bỏ batch processor khỏi traces pipeline; cấu hình exporter queue với wait_for_result và block_on_overflow.
6. Với Elasticsearch, bật write_mode sync và cấu hình retry không hết hạn; chọn drop hoặc DLQ cho poison span.
7. Gửi 100 trace, đợi storage ghi xong và kiểm tra consumer lag giảm.
8. Tạm dừng storage trong khi tiếp tục gửi trace. Xác nhận exporter retry, partition lag tăng và offset không tiến qua record chưa ghi.
9. Khôi phục storage. Xác nhận ingester tiếp tục xử lý và lag giảm về mức bình thường.
10. Dừng ingester sau khi storage ghi một record nhưng trước lần commit offset tiếp theo. Khởi động lại và quan sát record được đọc lại.
11. Tạo một span có attribute không tương thích mapping trong môi trường lab. Thử chính sách drop và DLQ; xác nhận partition không bị chặn vô thời hạn.
12. So sánh kết quả với cấu hình không có message_marking.after hoặc dùng storage async để thấy cửa sổ mất dữ liệu.

Người học hoàn thành khi giải thích được consumer position khác committed offset, phân biệt mark với commit, chỉ ra được vì sao commit trước storage có thể mất span, cấu hình được at-least-once cho Jaeger Kafka ingester và nhận diện được duplicate sau crash.

## 17. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Trace mất khi storage tạm thời dừng | Offset đã được mark/commit trước khi storage ghi | Bật message_marking.after và pipeline chờ kết quả |
| Offset vẫn tiến dù bulk write lỗi | Elasticsearch/OpenSearch đang dùng async write | Dùng write_mode sync |
| Pipeline báo thành công quá sớm | Có batch processor hoặc exporter queue không wait_for_result | Bỏ batch processor, bật wait_for_result |
| Partition pause sau lỗi ghi | Exporter hết retry hoặc receiver không có error_backoff | Bật retry vô hạn ở exporter hoặc cấu hình error_backoff |
| Queue đầy và partition dừng | Queue trả lỗi overflow trước khi retry | Bật block_on_overflow |
| Partition không tiến vì một span lỗi | Poison pill bị fail và retry vô hạn | Sửa mapping, drop có chủ đích hoặc chuyển DLQ |
| Restart ingester nhưng partition vẫn dừng | Record gây lỗi vẫn ở committed offset hiện tại | Khắc phục lỗi record/storage, không chỉ restart |
| Trace xuất hiện nhiều lần sau restart | Storage ghi thành công nhưng offset chưa commit | Chấp nhận at-least-once, dùng idempotent write hoặc dedup |
| Lag không hiển thị cho partition bị pause | Receiver ngừng báo metric lag khi partition paused | Kiểm tra consumer-group lag từ Kafka broker |
| Một số record cũ biến mất sau outage dài | Kafka retention đã xóa record trước khi ingester phục hồi | Tăng retention và theo dõi backlog/outage budget |

## 18. Tài liệu tham khảo

- [Jaeger v2.23 – Kafka](https://www.jaegertracing.io/docs/2.23/storage/kafka/): collector, Kafka topic, ingester, message marking, retry, queue và sizing.
- [Jaeger v2.23 – Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/): điều kiện để storage và pipeline bảo đảm kết quả ghi được truyền ngược về receiver.
- [Jaeger v2.23 – Elasticsearch Write Modes](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/): khác biệt giữa async và sync, idempotent writes và poison pills.
- [Jaeger v2.23 – Kafka Ingester Sync Configuration](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-kafka-ingester-sync.yaml): cấu hình tham chiếu cho at-least-once với Elasticsearch sync writes.
- [Apache Kafka – Consumer Offsets](https://kafka.apache.org/documentation/#consumerconfigs): consumer position, committed position, manual commit và consumer group.
- [Apache Kafka 3.8 – Producer Configs](https://kafka.apache.org/38/configuration/producer-configs/): acks, retries và idempotent producer.
- [Apache Kafka 3.8 – Topic-Level Configs](https://kafka.apache.org/38/configuration/topic-level-configs/): replication factor và min.insync.replicas.
- [OpenTelemetry Collector Contrib – Kafka Receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/kafkareceiver): message marking, autocommit, error backoff và partition processing.
