# Dựng tầng Kafka và xác minh xử lý lại khi ingester dừng

Kafka có thể đứng giữa Jaeger Collector và trace storage để giữ tạm các batch span trong lúc Ingester dừng hoặc backend chậm. Khi Ingester hoạt động trở lại, consumer group tiếp tục đọc các record chưa được xử lý từ offset đã commit và ghi span vào storage. Đây là cơ chế giúp hệ thống hấp thụ gián đoạn ngắn, nhưng chỉ hoạt động đúng nếu topic còn giữ record, consumer group được giữ nguyên và pipeline xác nhận offset sau khi storage ghi thành công.

Bài thực hành này dựng một pipeline Collector → Kafka → Ingester → trace storage → Jaeger Query, sau đó dừng Ingester trong khi vẫn gửi trace. Bạn sẽ quan sát record tích lũy trong topic, consumer lag tăng, rồi giảm sau khi Ingester khởi động lại. Tiếp theo, bạn sẽ mô phỏng process crash khi một record đang chờ storage, xác minh offset chưa commit và record được giao lại sau restart. Hai tình huống này khác nhau: dừng Ingester trước khi nó đọc record chỉ tạo backlog; crash trước khi commit mới kiểm tra redelivery của một record đang xử lý.

Điều kiện quan trọng là dùng cùng consumer group sau restart và cấu hình acknowledgement phù hợp. Nếu offset được commit trước khi storage write hoàn tất, Kafka có thể bỏ qua record dù trace chưa được lưu. Nếu offset chưa commit nhưng storage đã ghi xong trước khi process crash, record có thể được xử lý lại và tạo lần ghi lặp. Vì vậy, kết quả mong đợi là at-least-once delivery, không phải exactly-once.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Dựng topic Kafka cho trace telemetry và cấu hình partition/retention.
- Kết nối Jaeger Collector với Kafka bằng Kafka exporter.
- Kết nối Jaeger Ingester với Kafka bằng Kafka receiver.
- Ghi span vào storage mà Jaeger Query đang sử dụng.
- Phân biệt Kafka backlog với trace đã searchable.
- Dừng Ingester, tiếp tục gửi trace và đo consumer lag.
- Khởi động lại Ingester với cùng consumer group để xử lý backlog.
- Mô phỏng crash khi storage write chưa được xác nhận.
- Đối chiếu committed offset trước và sau crash để chứng minh redelivery.
- Hiểu tác dụng của message marking, exporter queue và retry.
- Nhận diện duplicate do at-least-once và tránh reset offset ngoài ý muốn.
- Viết báo cáo thực hành dựa trên Trace ID, Span ID, partition và offset.

## 1. Kiến trúc của bài thực hành

Pipeline gồm bốn lớp dữ liệu và xử lý:

1. Collector nhận OTLP từ ứng dụng và publish record vào Kafka.
2. Kafka giữ record trong topic theo partition, offset và retention.
3. Ingester consume record rồi ghi span vào trace storage.
4. Jaeger Query đọc trace storage để phục vụ Search và Trace details.

~~~mermaid
flowchart LR
    A["Ứng dụng / OTLP generator"] -->|OTLP gRPC/HTTP| C["Jaeger Collector"]
    C -->|Kafka exporter| K[("Kafka topic: jaeger-spans")]
    K -->|Kafka receiver| I["Jaeger Ingester"]
    I -->|Storage exporter| S[("Trace storage")]
    S --> Q["Jaeger Query"]
    Q --> U["Jaeger UI"]
~~~

Kafka là buffer trung gian. Jaeger Query không tìm trace trực tiếp trong Kafka topic. Nếu Collector publish thành công nhưng Ingester đang dừng, record có thể nằm trong Kafka trong khi Jaeger UI chưa tìm thấy Trace ID.

### Các trạng thái cần quan sát

| Trạng thái | Bằng chứng | Ý nghĩa |
|---|---|---|
| Collector accepted | Receiver metrics/log | Collector đã nhận span |
| Kafka produced | Producer success, topic offset | Broker đã nhận record theo acknowledgement policy |
| Ingester assigned | Consumer group assignment | Partition đã được giao cho consumer |
| Ingester consumed | Consumer progress/log | Ingester đã đọc record |
| Storage acknowledged | Storage exporter result | Backend đã xác nhận write theo cấu hình |
| Offset committed | Consumer group offset | Record trước offset đã được xác nhận xử lý |
| Searchable | Jaeger Query tìm thấy Trace ID | Trace đã có thể truy vấn |

Không dùng Kafka produce success làm bằng chứng trace đã lưu. Cũng không dùng consumer lag bằng 0 thay cho kiểm tra storage và Query.

## 2. Phân biệt backlog và redelivery

Có hai tình huống thường bị gọi chung là “replay”, nhưng chúng kiểm tra các hành vi khác nhau.

### Tình huống A — Ingester dừng trước khi nhận record

- Ingester không có consumer đang chạy.
- Collector tiếp tục publish vào Kafka.
- Log-end offset tăng.
- Consumer group committed offset không tiến.
- Consumer lag tăng.
- Khi Ingester chạy lại với cùng group ID, nó đọc các record đang chờ.

Đây là xử lý backlog. Các record chưa được consumer đọc trước đó, nên không nhất thiết là redelivery của một record đã xử lý.

### Tình huống B — Ingester crash trước khi commit offset

- Ingester đã nhận record từ Kafka.
- Storage write chưa được xác nhận thành công.
- Với acknowledgement sau xử lý, offset của record chưa được commit.
- Process crash.
- Consumer group khởi động lại từ committed offset trước đó.
- Kafka giao lại record chưa commit cho consumer.

Đây là redelivery. Nếu storage đã ghi thành công nhưng process crash trước commit, record cũng có thể được giao lại và tạo lần ghi lặp.

| Đặc điểm | Backlog sau khi dừng Ingester | Redelivery sau crash |
|---|---|---|
| Record đã được consumer đọc? | Chưa | Có thể đã |
| Offset đã commit? | Chưa tới record đó | Chưa commit record đang xử lý |
| Điều gì xảy ra khi restart? | Consumer đọc phần backlog | Consumer đọc lại từ committed offset |
| Có thể ghi lặp? | Thường không do lần đọc đầu | Có, nếu storage write thành công trước crash |
| Mục tiêu kiểm tra | Khả năng catch up | Delivery guarantee và offset acknowledgement |

Bài thực hành sẽ chạy cả hai kịch bản để tránh kết luận sai về cơ chế Kafka.

## 3. Chuẩn bị môi trường lab

Dùng một môi trường riêng, có thể gồm:

- Kafka cluster hoặc một broker lab.
- Jaeger v2 Collector.
- Jaeger v2 Ingester.
- Jaeger v2 Query.
- Elasticsearch hoặc OpenSearch làm trace storage.
- OTLP generator hoặc ứng dụng test.
- Kafka command-line tools.
- Công cụ xem logs và metrics.

Đặt tên tài nguyên riêng:

| Thành phần | Tên ví dụ |
|---|---|
| Kafka topic | `jaeger-spans-lab` |
| Consumer group | `jaeger-ingester-lab` |
| Service name | `kafka-replay-lab` |
| Run A | `ingester-paused-a` |
| Run B | `ingester-crash-b` |
| Storage index prefix | `jaeger-lab` |

Tên trên là ví dụ cho lab. Hãy thay theo môi trường và xác nhận Jaeger Query đọc đúng backend mà Ingester ghi.

### Điều kiện trước khi bắt đầu

- Kafka broker healthy và có đủ disk.
- Topic có partition count phù hợp.
- Topic retention dài hơn thời gian dừng và catch-up dự kiến.
- Collector publish được record vào topic.
- Ingester có quyền consume topic và group.
- Storage có thể nhận write và Jaeger Query đọc được dữ liệu.
- Các thành phần dùng cùng encoding.
- Có thể dừng và khởi động Ingester mà không ảnh hưởng workload khác.
- Có manifest Trace ID/Span ID để đối chiếu.

Với lab một broker, replication factor phải là 1 vì broker không thể tạo nhiều replica hơn số broker khả dụng. Trong production, thường dùng replication factor lớn hơn và cấu hình min in-sync replicas theo yêu cầu durability. Không dùng cấu hình một broker để suy ra mức chịu lỗi của production.

## 4. Tạo Kafka topic

Tạo topic trước khi khởi động Collector nếu broker tắt auto topic creation. Ví dụ:

~~~bash
kafka-topics.sh --bootstrap-server kafka:9092 \
  --create \
  --topic jaeger-spans-lab \
  --partitions 3 \
  --replication-factor 1
~~~

Kiểm tra topic:

~~~bash
kafka-topics.sh --bootstrap-server kafka:9092 \
  --describe \
  --topic jaeger-spans-lab
~~~

Ghi lại:

- Partition count.
- Replication factor.
- Leader và ISR của từng partition.
- Retention time/bytes.
- Cleanup policy.
- ACL của producer và consumer.

### Partition count

Partition cho phép consumer group xử lý song song. Trong một consumer group, mỗi partition chỉ được gán cho tối đa một consumer tại một thời điểm. Vì vậy, số partition giới hạn số Ingester consumer có thể xử lý song song.

Ba partition trong lab giúp quan sát việc phân phối record và consumer assignment. Không tăng partition chỉ để tăng số replica nếu storage backend không đủ khả năng nhận thêm write.

### Retention

Kafka giữ record theo retention policy, không phải cho đến khi Ingester đọc xong. Nếu Ingester dừng lâu hơn retention, record cũ có thể bị xóa dù consumer group chưa xử lý chúng.

Chọn retention lớn hơn:

~~~text
outage duration + restart time + catch-up time + safety margin
~~~

Cũng phải dự trù disk theo incoming rate, kích thước record, compression và replication factor.

## 5. Kiểm tra consumer group trước khi chạy

Consumer group là định danh trạng thái tiến độ đọc Kafka. Trong bài lab, dùng một group ID ổn định, ví dụ `jaeger-ingester-lab`.

Kiểm tra group:

~~~bash
kafka-consumer-groups.sh --bootstrap-server kafka:9092 \
  --group jaeger-ingester-lab \
  --describe
~~~

Nếu group chưa tồn tại, Kafka có thể chưa hiển thị offset cho đến khi consumer khởi động và commit lần đầu.

Các cột thường cần đọc:

- CURRENT-OFFSET: offset consumer group đã commit, tức vị trí tiếp theo cần đọc.
- LOG-END-OFFSET: offset cuối hiện có của partition.
- LAG: số record còn cách phía cuối log theo cách tính của Kafka.
- CONSUMER-ID/HOST/CLIENT-ID: consumer đang giữ partition nếu có.

Ghi snapshot offset trước mỗi kịch bản. So sánh theo từng partition thay vì chỉ nhìn tổng lag.

### Không dùng consumer group chính để kiểm tra bằng console consumer

Nếu muốn đọc thử record bằng `kafka-console-consumer.sh`, hãy dùng group ID riêng cho công cụ kiểm tra. Không dùng `jaeger-ingester-lab` vì console consumer sẽ tham gia cùng group và có thể lấy partition khỏi Ingester, làm thay đổi kết quả bài lab.

## 6. Cấu hình Jaeger Collector publish Kafka

Collector nhận OTLP và xuất trace vào topic. Ví dụ cấu hình tối giản:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

exporters:
  kafka:
    brokers:
      - kafka:9092
    traces:
      topic: jaeger-spans-lab
      encoding: otlp_proto

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: []
      exporters: [kafka]
~~~

Đây là cấu hình minh họa cho Jaeger v2/Collector distribution có Kafka exporter. Kiểm tra component list và schema của đúng Jaeger image; không phải mọi Jaeger build đều chứa mọi Contrib component.

### Các trường quan trọng

- `brokers`: địa chỉ broker mà Collector có thể kết nối.
- `traces.topic`: topic chứa trace records.
- `encoding`: định dạng payload, ví dụ OTLP Protobuf.
- `receivers.otlp`: endpoint nhận dữ liệu từ SDK/agent.

Ingester phải dùng cùng topic và encoding. Tên topic sai hoặc encoding không khớp có thể khiến hai tiến trình đều healthy nhưng không xử lý được dữ liệu của nhau.

### Producer acknowledgement

Trong production, kiểm tra producer acknowledgement, retry, compression và TLS/SASL. Producer success chỉ xác nhận Kafka theo acknowledgement policy được cấu hình. Nó không xác nhận Ingester đã đọc hoặc storage đã ghi span.

Topic replication factor, min in-sync replicas và producer acks phải được thiết kế cùng nhau. `acks=all` không tạo durability nếu topic chỉ có một replica.

## 7. Cấu hình Ingester đọc Kafka và ghi storage

Ingester dùng Kafka receiver và Jaeger storage exporter. Ví dụ:

~~~yaml
receivers:
  kafka:
    brokers:
      - kafka:9092
    traces:
      topics:
        - jaeger-spans-lab
      encoding: otlp_proto
      initial_offset: earliest

exporters:
  jaeger_storage_exporter:
    trace_storage: primary_store

extensions:
  jaeger_storage:
    backends:
      primary_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200

service:
  extensions: [jaeger_storage]
  pipelines:
    traces:
      receivers: [kafka]
      processors: []
      exporters: [jaeger_storage_exporter]
~~~

Ví dụ này mô tả cấu trúc pipeline. Bổ sung authentication, TLS, index settings, resource limits và backend options theo môi trường. Nếu dùng OpenSearch, Cassandra hoặc backend khác, cấu hình đúng storage extension được hỗ trợ.

### Ý nghĩa initial_offset

`initial_offset: earliest` chỉ quyết định vị trí bắt đầu khi consumer group chưa có committed offset. Khi group đã có offset, Kafka tiếp tục từ offset đã commit. Đây là lý do cần giữ nguyên group ID sau khi Ingester dừng.

Nếu tạo group mới hoặc xóa group cũ, consumer có thể bắt đầu lại từ earliest và đọc lại mọi record còn trong retention; với latest, consumer có thể bỏ qua backlog cũ và bắt đầu từ cuối log. Không thay group ID để “sửa lag” nếu chưa hiểu hậu quả.

## 8. Cấu hình acknowledgement sau storage write

Để xác minh redelivery khi Ingester crash, cần đảm bảo Kafka offset chỉ được mark sau khi pipeline hoàn tất thành công.

Các điểm cấu hình quan trọng:

- Kafka receiver dùng `message_marking.after: true`.
- `message_marking.on_error: false` để không mark record khi pipeline lỗi.
- Không đặt batch processor trả success trước khi storage write hoàn tất.
- Exporter queue dùng `wait_for_result: true` để caller chờ kết quả storage.
- Queue dùng `block_on_overflow: true` để không từ chối sớm khi queue đầy.
- Retry được cấu hình để không bỏ batch ngoài ý muốn.
- Với Elasticsearch/OpenSearch, dùng storage `write_mode: sync` khi cần lỗi write truyền về pipeline.
- Có chính sách poison pill/dead-letter cho record không thể ghi vĩnh viễn.

Ví dụ các phần trọng tâm:

~~~yaml
receivers:
  kafka:
    brokers: [kafka:9092]
    traces:
      topics: [jaeger-spans-lab]
      encoding: otlp_proto
      initial_offset: earliest
    message_marking:
      after: true
      on_error: false

processors: []

exporters:
  jaeger_storage_exporter:
    trace_storage: primary_store
    retry_on_failure:
      enabled: true
      max_elapsed_time: 0
    queue:
      wait_for_result: true
      block_on_overflow: true
~~~

Đây là cấu hình minh họa cho at-least-once path, không phải file Ingester hoàn chỉnh. Các option phải được xác minh với Jaeger và Collector version đang triển khai. Nếu dùng batch processor trong traces pipeline, receiver có thể được xác nhận trước khi storage write hoàn tất, làm hỏng giả định offset acknowledgement sau storage.

### Storage sync mode

Với Elasticsearch/OpenSearch, async writer có thể trả success khi span mới được đưa vào buffer, trước khi bulk request hoàn tất. Nếu bulk write thất bại sau đó, Kafka receiver có thể đã mark offset. Sync mode chờ backend response và truyền lỗi về pipeline.

Cassandra hoặc ClickHouse có semantics riêng; kiểm tra tài liệu storage của phiên bản đích thay vì áp dụng tùy chọn Elasticsearch cho mọi backend.

### Retry vô hạn không phải không có giới hạn tài nguyên

`max_elapsed_time: 0` có thể biểu thị retry không giới hạn theo exporter helper version. Khi storage outage kéo dài, queue và consumer partition có thể bị giữ lâu. Cần capacity planning, cảnh báo và retention đủ dài; không xem retry vô hạn là thay thế cho availability.

## 9. Cấu hình Jaeger Query đọc cùng storage

Query phải trỏ tới backend mà Ingester ghi. Ví dụ:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200

  jaeger_query:
    storage:
      traces: primary_store
    http:
      endpoint: 0.0.0.0:16686

service:
  extensions: [jaeger_storage, jaeger_query]
~~~

Trong triển khai thật, có thể tách storage config thành file/Secret hoặc dùng backend khác. Điều quan trọng là tên backend reference phải nhất quán giữa Ingester exporter và Query extension.

Jaeger Query không đọc Kafka topic. Nếu Ingester đã consume record nhưng ghi vào backend khác với Query, trace vẫn không xuất hiện trong UI.

## 10. Tạo trace test và manifest

Để chứng minh backlog được xử lý lại, cần biết chính xác những trace đã gửi trong lúc Ingester dừng.

Tạo một manifest gồm:

| Trường | Mục đích |
|---|---|
| run_id | Nhóm trace của một kịch bản |
| trace_id | Định danh trace |
| span_id | Định danh span |
| parent_span_id | Kiểm tra cấu trúc |
| service.name | Nhận diện service test |
| operation | Tên operation |
| expected_span_count | Số span mong đợi |
| sent_at_utc | Thời điểm gửi |
| collector_result | Kết quả export |
| kafka_partition/offset | Nếu có thể lấy từ producer logs |

Dùng service name riêng như `kafka-replay-lab` và attribute `lab.run_id`. Không dùng request IDs hoặc dữ liệu khách hàng thật.

Ví dụ Trace ID minh họa:

~~~text
4bf92f3577b34da6a3ce929d0e0e4736
~~~

Có thể dùng OTLP generator hoặc ứng dụng test. Nếu generator không cho đặt Trace ID, ghi lại ID do SDK tạo vào manifest trước khi gửi hoặc lấy từ test emitter logs.

### Số lượng test

Một bài lab nhỏ có thể tạo:

- 30 trace cho baseline.
- 50 trace trong lúc Ingester dừng.
- 10 trace trong cửa sổ crash/retry.
- Mỗi trace có 2–4 span qua ít nhất hai service.

Số lượng chỉ phục vụ lab. Khi cần kiểm tra throughput, tăng dần theo khả năng Kafka, Ingester và storage.

## 11. Baseline khi pipeline đang healthy

Trước khi dừng Ingester:

1. Khởi động Kafka.
2. Xác nhận topic và consumer group.
3. Khởi động storage backend.
4. Khởi động Query và xác nhận UI truy cập được.
5. Khởi động Ingester và Collector.
6. Gửi 30 trace baseline.
7. Đợi consumer lag về 0.
8. Tìm Trace ID trong Jaeger Query.
9. Đối chiếu Span ID và parent-child relationship.
10. Lưu offset và metrics snapshot.

Baseline cần chứng minh đường đi bình thường hoạt động trước khi fault injection. Nếu trace baseline không xuất hiện, dừng lab và sửa cấu hình topic, encoding, storage hoặc Query reference trước.

### Ghi offset baseline

~~~bash
kafka-consumer-groups.sh --bootstrap-server kafka:9092 \
  --group jaeger-ingester-lab \
  --describe
~~~

Lưu CURRENT-OFFSET và LOG-END-OFFSET của từng partition. Sau khi baseline hoàn tất, lag nên về 0 hoặc mức ổn định có thể giải thích.

## 12. Kịch bản A: dừng Ingester và tiếp tục gửi trace

Mục tiêu là xác minh Kafka giữ backlog trong khi Ingester không chạy và Ingester có thể xử lý backlog sau khi khởi động lại.

### Bước 1 — Dừng Ingester

Với Kubernetes Deployment trong lab:

~~~bash
kubectl -n observability scale deployment/jaeger-ingester --replicas=0
~~~

Đợi pod kết thúc. Không dừng Collector hoặc Kafka. Nếu chạy local, dừng riêng process Ingester và giữ broker hoạt động.

### Bước 2 — Gửi trace mới

Gửi 50 trace với run ID `ingester-paused-a`. Ghi toàn bộ Trace ID và Span ID vào manifest.

Collector vẫn hoạt động và publish record vào Kafka. Jaeger UI có thể chưa tìm thấy các Trace ID này vì Ingester không ghi storage.

### Bước 3 — Kiểm tra topic

Kiểm tra partition log-end offset:

~~~bash
kafka-topics.sh --bootstrap-server kafka:9092 \
  --describe \
  --topic jaeger-spans-lab
~~~

Kiểm tra consumer group:

~~~bash
kafka-consumer-groups.sh --bootstrap-server kafka:9092 \
  --group jaeger-ingester-lab \
  --describe
~~~

Kỳ vọng:

- LOG-END-OFFSET tăng khi Collector publish.
- CURRENT-OFFSET không tiến khi không có Ingester.
- LAG tăng.
- Trace ID chưa xuất hiện trong Jaeger Query.

Nếu offset không tăng và lag bằng 0, kiểm tra Collector có thực sự publish vào đúng topic hay không.

### Bước 4 — Khởi động lại Ingester

~~~bash
kubectl -n observability scale deployment/jaeger-ingester --replicas=1
~~~

Dùng cùng cấu hình và group ID `jaeger-ingester-lab`. Không tạo consumer group mới.

### Bước 5 — Theo dõi catch-up

Lặp lại consumer group describe. Kỳ vọng:

- Ingester được gán các partition.
- CURRENT-OFFSET tiến dần.
- LAG giảm.
- Storage exporter ghi thành công.
- Queue giảm về trạng thái bình thường.

### Bước 6 — Đối chiếu trace

Tìm từng Trace ID thuộc run A. Xác nhận số span thực tế bằng expected span count và kiểm tra parent-child links.

Kết quả mong đợi: tất cả trace còn trong retention được Ingester xử lý và xuất hiện trong Jaeger Query sau khi backend refresh.

## 13. Kịch bản B: crash khi record chưa được xác nhận

Kịch bản này kiểm tra redelivery khi process dừng giữa lúc xử lý record. Chỉ chạy trong lab vì cần mô phỏng process crash.

### Chuẩn bị

- Xác nhận cấu hình at-least-once ở phần 8.
- Ghi consumer group offsets hiện tại.
- Dùng run ID `ingester-crash-b`.
- Bảo đảm Kafka và Collector vẫn hoạt động.
- Chuẩn bị cách làm storage unavailable có thể rollback.

### Bước 1 — Làm storage unavailable

Tạm thời chặn kết nối Ingester đến storage lab hoặc dừng storage service test. Không dừng Kafka.

### Bước 2 — Gửi trace mới

Gửi 10 trace có Trace ID đã ghi vào manifest. Collector publish record vào Kafka. Ingester nhận record nhưng không thể hoàn tất storage write.

### Bước 3 — Quan sát retry và offset

Kiểm tra Ingester log:

- Storage write error.
- Retry attempts/backoff.
- Queue wait.
- Topic, partition và offset nếu log có cung cấp.

Kiểm tra consumer group offsets. Với message marking after và wait-for-result, record chưa được storage xác nhận không nên được mark thành công. Offset của partition chứa record đó cần giữ ở vị trí trước record chưa hoàn tất.

Không chỉ nhìn tổng lag. Một partition có thể bị kẹt trong khi các partition khác tiếp tục.

### Bước 4 — Crash process trong lúc đang chờ

Dừng đột ngột process Ingester trong lab, ví dụ terminate process bằng SIGKILL hoặc cơ chế crash test của môi trường. Không dùng thao tác này trên production.

Mục đích là tạo tình huống process không kịp hoàn tất pipeline hoặc commit offset. Nếu chỉ scale Deployment về 0 một cách graceful, Ingester có thể hoàn tất request đang xử lý và commit offset; đó không phải phép thử crash giữa chừng.

### Bước 5 — Khôi phục storage

Khôi phục network hoặc storage service. Xác nhận backend healthy và có thể nhận write.

### Bước 6 — Khởi động Ingester với cùng group ID

Khởi động lại Ingester, giữ nguyên:

- Consumer group ID.
- Topic.
- Encoding.
- Storage backend reference.
- Message marking/retry config.

Kafka sẽ giao lại record bắt đầu từ committed offset của group. Nếu record trước crash chưa được commit, nó có thể xuất hiện lại trong lần consume sau.

### Bước 7 — Xác minh redelivery

Dùng log topic/partition/offset, consumer group offsets và manifest để xác nhận:

- Ingester đã đọc lại record chưa commit.
- Storage write hoàn tất.
- Offset tiến sau khi pipeline thành công.
- Trace ID xuất hiện trong Jaeger Query.
- Số span đúng với manifest.

Nếu record được storage ghi thành công trước crash nhưng offset chưa commit, lần consume lại có thể ghi cùng span lần nữa. Đây là hành vi có thể xảy ra của at-least-once.

## 14. Cách đọc offset để chứng minh xử lý lại

Kafka consumer group lưu offset đã commit cho từng partition. Offset này biểu thị vị trí tiếp theo consumer sẽ đọc.

Ví dụ:

| Partition | Offset trước crash | Record đang xử lý | Offset sau restart |
|---|---:|---:|---:|
| 0 | 120 | 120 | Bắt đầu lại từ 120 |
| 1 | 87 | 87 | Bắt đầu lại từ 87 |
| 2 | 205 | 205 | Bắt đầu lại từ 205 |

Đây là ví dụ minh họa, không phải giá trị thực. Nếu offset 120 chưa commit, consumer sẽ đọc lại record ở vị trí đó sau restart.

Khi pipeline thành công, consumer commit offset mới. Hãy ghi snapshot trước crash và sau recovery để đối chiếu.

### Offset có thể đã tiến ở partition khác

Một Ingester xử lý nhiều partition. Nếu partition 0 bị storage error nhưng partition 1 vẫn xử lý thành công, offset partition 1 có thể tiếp tục tiến. Không kết luận toàn bộ consumer group đã mất hoặc giữ tất cả record chỉ từ một tổng lag.

### Đừng reset offset để tạo replay

Lệnh `kafka-consumer-groups.sh --reset-offsets` có thể đưa group về earliest hoặc một offset cũ, khiến nhiều record được xử lý lại. Điều đó có thể tạo duplicate và làm sai kết quả bài lab.

Chỉ dùng reset offsets trong một kịch bản riêng có chủ đích, với group test mới và manifest riêng. Kịch bản crash tự nhiên phải giữ nguyên group và offset để chứng minh hành vi thật.

## 15. Graceful shutdown và crash khác nhau

Khi dừng Ingester bằng SIGTERM hoặc scale Deployment về 0, process có thể nhận tín hiệu shutdown, ngừng nhận record mới, hoàn tất pipeline đang xử lý và commit offset. Khi đó record không nhất thiết được redeliver.

Khi process crash đột ngột:

- In-flight record có thể chưa hoàn tất.
- Offset chưa commit sẽ được đọc lại.
- Record đã commit sẽ không tự động đọc lại.
- Storage write đã hoàn tất nhưng offset chưa commit có thể bị lặp.

Vì vậy, hai phép thử cần được đặt tên riêng:

- **Pause/resume test:** dừng Ingester trước khi gửi trace, tạo backlog rồi khởi động lại.
- **Crash/replay test:** làm record đang chờ xử lý, crash process trước khi offset commit rồi xác minh redelivery.

Không dùng kết quả pause/resume để tuyên bố đã chứng minh crash recovery.

## 16. Tại sao phải giữ cùng consumer group ID?

Consumer group ID liên kết offset với một nhóm consumer. Nếu restart Ingester với group ID khác, Kafka xem đây là một consumer group mới.

Khi group mới không có committed offset:

- `initial_offset: earliest` có thể khiến nó đọc mọi record còn trong retention.
- `initial_offset: latest` có thể khiến nó bắt đầu từ cuối log và bỏ qua backlog cũ.

Điều này có thể tạo hai lỗi đối lập:

- Replay toàn bộ record còn lại và tạo nhiều lần ghi.
- Bỏ qua record đang chờ vì group mới bắt đầu ở cuối topic.

Trong bài lab, luôn dùng group ID cố định. Không xóa group hoặc thay tên group để xử lý lag.

## 17. At-least-once không phải exactly-once

At-least-once đảm bảo record chưa được xác nhận thành công có thể được giao lại. Nó không bảo đảm mỗi record chỉ được xử lý đúng một lần.

Ví dụ:

1. Ingester đọc record.
2. Storage ghi span thành công.
3. Process crash trước khi commit offset.
4. Kafka giao record lại.
5. Ingester ghi lại span.

Tùy storage adapter và document key, lần ghi lại có thể ghi đè cùng document hoặc tạo trạng thái lặp. Không giả định backend luôn deduplicate theo cách giống nhau.

Khi xác minh:

- So sánh Trace ID duy nhất.
- So sánh Span ID duy nhất trong từng trace.
- Kiểm tra document count ở backend nếu cần.
- Ghi nhận retry/replay count.
- Kiểm tra timestamps và attributes có bị thay đổi.
- Phân biệt duplicate processing với duplicate trace do ứng dụng retry request.

Jaeger UI có thể chỉ hiển thị một trace dù pipeline đã xử lý record nhiều lần. Nếu cần kiểm tra duplicate vật lý, phải xem backend schema và document IDs.

## 18. Consumer lag, partition và năng lực catch-up

Khi Ingester dừng, lag tăng theo tốc độ producer. Khi Ingester chạy lại, lag chỉ giảm nếu tổng tốc độ xử lý lớn hơn tốc độ record mới đến.

Ước tính:

~~~text
backlog_records = incoming_records_per_second × outage_seconds

net_drain_rate = ingester_processing_rate - incoming_rate

catch_up_time ≈ backlog_records / net_drain_rate
~~~

Nếu net_drain_rate bằng 0 hoặc âm, consumer không thể bắt kịp khi traffic mới tiếp tục đến.

### Số Ingester và partition

Trong cùng group:

- Mỗi partition chỉ được một consumer xử lý tại một thời điểm.
- Một Ingester có thể nhận nhiều partition.
- Tăng replica không có ích nếu replica vượt quá partition count.
- Rebalance có thể tạo khoảng dừng ngắn khi replica thay đổi.
- Một partition bị kẹt do poison pill có thể giữ lag riêng trong khi partition khác bình thường.

Để tăng năng lực catch-up, có thể tăng số Ingester đến giới hạn partition, tăng partition trong kế hoạch riêng hoặc cải thiện storage throughput. Không thay đổi partition count trong lúc bài lab đang chạy vì sẽ làm kết quả khó đối chiếu.

## 19. Quan sát metrics và logs

Cần theo dõi cả broker, Collector, Ingester và storage.

### Kafka

- Consumer group lag theo partition.
- Current offset và log-end offset.
- Partition assignment/rebalance.
- Under-replicated/offline partitions.
- Broker disk usage.
- Produce/fetch latency và errors.
- Retention cleanup.

### Collector

- OTLP accepted/refused spans.
- Kafka exporter sent/failed spans.
- Producer retry và acknowledgement errors.
- Exporter queue size/capacity.
- Process restart và memory.

### Ingester

- Kafka receiver records consumed.
- Consumer group lag.
- Storage exporter errors.
- Retry count/backoff.
- Queue size và queue saturation.
- Partition assignment.
- Log có topic, partition, offset và error.

### Storage và Query

- Bulk/CQL/insert errors.
- Item-level rejection.
- Storage cluster health.
- Index refresh delay.
- Query latency/errors.
- Trace ID search result.

Tên metric chính xác phụ thuộc Jaeger và OpenTelemetry Collector version. Kiểm tra metrics endpoint của bản đang chạy trước khi tạo alert; consumer group lag từ Kafka tooling/broker là nguồn đối chiếu độc lập.

### Snapshot theo thời điểm

Lưu bốn snapshot:

1. Baseline trước khi dừng Ingester.
2. Sau khi gửi trace trong lúc Ingester dừng.
3. Ngay trước crash và sau crash.
4. Sau khi Ingester catch up và Query tìm thấy trace.

Mỗi snapshot cần timestamp UTC, run ID và group ID để có thể so sánh.

## 20. Bảo mật và vận hành topic

Collector principal cần quyền produce vào topic span. Ingester principal cần quyền consume topic và dùng consumer group tương ứng. Không cấp quyền quản trị broker cho hai thành phần này nếu không cần.

- Bật TLS giữa Collector/Ingester và Kafka.
- Dùng SASL hoặc cơ chế authentication được tổ chức hỗ trợ.
- Giới hạn ACL theo topic và consumer group.
- Không cho ứng dụng không tin cậy publish trực tiếp vào topic.
- Bảo vệ Kafka UI/admin endpoints.
- Lưu credential trong Secret hoặc secret provider.
- Giới hạn retention và disk quota theo capacity plan.
- Theo dõi producer/consumer authorization errors.

Trong Kubernetes, NetworkPolicy nên chỉ cho Collector và Ingester truy cập broker ports. Jaeger Query không cần truy cập Kafka trong kiến trúc này; Query đọc trace storage.

## 21. Triển khai và dừng Ingester trong Kubernetes

Một deployment có thể chạy nhiều Ingester replicas trong cùng consumer group. Khi thử backlog, scale deployment về 0 rồi tăng lại:

~~~bash
kubectl -n observability scale deployment/jaeger-ingester --replicas=0
kubectl -n observability get pods -l app=jaeger-ingester
~~~

Sau khi gửi trace và xác nhận lag tăng:

~~~bash
kubectl -n observability scale deployment/jaeger-ingester --replicas=1
kubectl -n observability rollout status deployment/jaeger-ingester
~~~

Đây là phép thử pause/resume graceful. Với crash/replay, dùng một pod lab riêng và cơ chế terminate process đột ngột trong khi record đang chờ storage. Không dùng force delete pod của workload production.

### Khi chạy nhiều replicas

- Giữ cùng group ID cho các replicas của một Ingester deployment.
- Đảm bảo partition count đủ cho concurrency dự kiến.
- Theo dõi rebalance khi scale.
- Không chạy hai deployment độc lập cùng group nếu mục tiêu là mỗi deployment nhận toàn bộ dữ liệu.
- Nếu cần hai pipeline độc lập, dùng group ID riêng và hiểu rằng cả hai sẽ đọc cùng topic.

## 22. Bảng troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Collector không ghi record | Broker unavailable, topic sai hoặc ACL | Kafka exporter logs và topic metadata |
| Topic có record nhưng lag không tăng | Sai group ID hoặc consumer đang đọc topic khác | Ingester config và group describe |
| Lag tăng nhưng Ingester healthy | Storage chậm, partition kẹt hoặc consumer không được assign | Assignment, storage latency và logs |
| Restart Ingester nhưng backlog không được xử lý | Group ID mới, initial offset latest hoặc topic sai | Group ID và committed offsets |
| Trace vẫn không có trong UI sau lag về 0 | Storage write lỗi, Query trỏ backend khác hoặc refresh delay | Storage exporter logs, backend và Query config |
| Offset tiến trong lúc storage unavailable | Commit sớm hoặc exporter trả success trước write | message_marking, batch processor, queue wait_for_result và write mode |
| Offset không tiến mãi | Storage outage, poison pill hoặc retry vô hạn | Partition/offset log và storage error |
| Duplicate sau crash | Write thành công trước commit hoặc replay | Trace/Span IDs và storage document IDs |
| Một partition lag cao hơn | Hot partition hoặc record lỗi | Lag theo partition, key distribution và logs |
| Consumer group mất offset | Group bị xóa hoặc retention của offsets hết hạn | Kafka group metadata và broker logs |
| Record hết hạn trước recovery | Topic retention ngắn hơn outage + catch-up | Retention config và log segment cleanup |
| Ingester replica mới không nhận partition | Replica count lớn hơn partition hữu ích hoặc group assignment | Consumer group describe |

## 23. Mẫu báo cáo kết quả thực hành

Ghi kết quả của hai kịch bản riêng:

~~~text
Lab ID:
Jaeger version:
Kafka version:
Storage backend/version:
Topic:
Partitions:
Replication factor:
Consumer group:
Encoding:
Ingester replicas:

Scenario A - pause/resume:
Run ID:
Ingester stop time UTC:
Records produced:
Offset before stop:
Offset while stopped:
Peak lag:
Ingester restart time UTC:
Offset after catch-up:
Trace IDs generated:
Trace IDs searchable:
Expected spans:
Found spans:
Missing IDs:

Scenario B - crash/replay:
Run ID:
Storage outage start/end UTC:
Record partition/offset under test:
Committed offset before crash:
Committed offset after restart:
Redelivery observed:
Storage write result:
Trace ID searchable:
Span IDs found:
Duplicate/replay evidence:

Conclusion:
- Backlog recovery:
- Uncommitted record redelivery:
- Offset acknowledgement behavior:
- Duplicate risk:
- Retention headroom:
Evidence/log references:
~~~

Không điền “redelivery confirmed” chỉ vì lag giảm. Cần đối chiếu record/offset cụ thể đã được đọc lại hoặc bằng chứng tương đương từ logs và committed offset.

## 24. Bài thực hành tổng hợp

### Giai đoạn A — Dựng pipeline

1. Tạo Kafka topic `jaeger-spans-lab`.
2. Cấu hình Collector Kafka exporter.
3. Cấu hình Ingester Kafka receiver.
4. Cấu hình Jaeger storage exporter và Query cùng backend.
5. Đặt consumer group ID cố định.
6. Bật acknowledgement-after-storage nếu cần kiểm tra at-least-once.
7. Xác nhận baseline Trace ID searchable.

### Giai đoạn B — Pause/resume

1. Scale Ingester về 0.
2. Gửi 50 trace có manifest.
3. Kiểm tra topic end offsets.
4. Kiểm tra consumer group lag.
5. Xác nhận trace chưa xuất hiện trong Query.
6. Scale Ingester lên 1.
7. Theo dõi lag giảm.
8. Đối chiếu tất cả Trace ID và Span ID.

### Giai đoạn C — Crash/replay

1. Làm storage lab unavailable.
2. Gửi một nhóm trace mới.
3. Đợi Ingester nhận record và bắt đầu retry.
4. Ghi committed offset của partition.
5. Crash process trước storage acknowledgement/offset commit.
6. Khôi phục storage.
7. Restart Ingester với cùng group ID.
8. Quan sát record chưa commit được giao lại.
9. Xác nhận storage write và Query result.
10. Kiểm tra duplicate/replay theo Span ID.

### Giai đoạn D — Hoàn tất

1. Đợi consumer lag về mức bình thường.
2. Xác nhận queue không còn backlog.
3. Kiểm tra Kafka retention còn đủ.
4. Xác nhận trace completeness.
5. Ghi báo cáo theo mẫu.
6. Khôi phục cấu hình và service lab.
7. Chỉ xóa topic/index lab sau khi đã lưu bằng chứng và xác nhận không còn cần replay.

Kết quả mong đợi: chứng minh được backlog được giữ trong Kafka khi Ingester dừng, được xử lý khi Ingester chạy lại, và record chưa commit có thể được giao lại sau crash khi acknowledgement được cấu hình đúng.

## 25. Checklist hoàn thành

- [ ] Kafka topic tồn tại với partition và retention đã ghi nhận.
- [ ] Collector publish đúng topic và encoding.
- [ ] Ingester consume đúng topic và group ID.
- [ ] Jaeger Query đọc cùng storage mà Ingester ghi.
- [ ] Baseline Trace ID và Span ID searchable.
- [ ] Pause/resume tạo backlog và lag tăng.
- [ ] Restart cùng group ID xử lý backlog.
- [ ] Crash/replay test được chạy riêng trong lab.
- [ ] Committed offset trước và sau crash được lưu.
- [ ] message_marking.after và on_error được cấu hình theo mục tiêu.
- [ ] Pipeline không xác nhận sớm trước storage write.
- [ ] Storage writer trả lỗi đúng khi backend write thất bại.
- [ ] Retry/queue có capacity và policy rõ ràng.
- [ ] Kafka retention dài hơn outage và catch-up.
- [ ] Duplicate risk được giải thích theo at-least-once.
- [ ] Trace IDs và Span IDs được đối chiếu với manifest.
- [ ] Consumer lag được kiểm tra theo từng partition.
- [ ] Không reset offset hoặc đổi group ID ngoài kế hoạch.
- [ ] Lab đã được khôi phục và bằng chứng được lưu.

## Kết luận

Kafka giúp Jaeger tách tốc độ ingest khỏi tốc độ ghi storage. Khi Ingester dừng, Collector vẫn có thể publish và Kafka giữ record trong retention; khi Ingester khởi động lại với cùng consumer group, nó tiếp tục từ committed offset và xử lý backlog. Để chứng minh redelivery sau crash, cần cấu hình offset marking sau khi pipeline và storage hoàn tất, không dùng batch processor xác nhận sớm, chờ exporter queue trả kết quả và dùng storage writer truyền lỗi đúng. At-least-once cho phép record chưa commit được giao lại nhưng cũng có thể tạo duplicate nếu storage write đã thành công trước crash. Hãy kết hợp offset, consumer lag, log và đối chiếu Trace ID/Span ID để xác nhận kết quả.

## Tài liệu tham khảo

- [Jaeger v2.23 — Kafka Buffer](https://www.jaegertracing.io/docs/2.23/storage/kafka/)
- [Jaeger v2.23 — Data Durability and Delivery Guarantees](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/)
- [Jaeger v2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2.23 — Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/)
- [Jaeger v2.23 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Apache Kafka — Consumer Groups](https://kafka.apache.org/documentation/#consumerconfigs)
- [Apache Kafka — Topic Configuration](https://kafka.apache.org/documentation/#topicconfigs)
- [Apache Kafka — Operations and Monitoring](https://kafka.apache.org/documentation/#operations)
- [OpenTelemetry Collector — Kafka Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/kafkaexporter)
- [OpenTelemetry Collector — Kafka Receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/kafkareceiver)
