# Thử nghiệm kho dữ liệu gián đoạn và đối chiếu trace đã gửi, đã lưu

Một bài kiểm tra độ bền dữ liệu chỉ có giá trị khi biết chính xác trace nào đã được tạo, đã gửi, được hệ thống tiếp nhận, được backend xác nhận ghi và cuối cùng có thể tìm thấy trong Jaeger. Khi storage gián đoạn, các mốc này có thể tách rời nhau: Collector vẫn nhận OTLP, Kafka vẫn giữ message, nhưng Ingester không ghi được database; hoặc Jaeger trả success sớm trong khi thao tác flush xuống storage thất bại sau đó.

Bài thực hành này tạo một tập trace có định danh kiểm soát, ghi nhận số lượng và trạng thái ở từng lớp, chủ động làm storage không thể truy cập trong môi trường thử nghiệm, sau đó khôi phục và đối chiếu dữ liệu. Bạn sẽ thực hiện hai đường đi phổ biến: Collector ghi trực tiếp vào storage và Collector → Kafka → Ingester → storage. Mục tiêu là xác định trace nào được lưu, trace nào đang chờ retry, trace nào chỉ chưa searchable do refresh, và trace nào thực sự bị mất hoặc bị từ chối.

Không dùng bài thử này để chủ động làm gián đoạn production. Hãy chạy trên cluster lab riêng, với topic, index, service name và dữ liệu thử nghiệm tách biệt. Một kết quả “OTLP success” hoặc “Kafka produce success” không đủ để kết luận trace đã được lưu trong backend mà Jaeger Query đọc.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Thiết kế một tập trace có Trace ID, Span ID và run ID biết trước.
- Lập manifest để đối chiếu số trace và span đã phát với dữ liệu đã lưu.
- Phân biệt client export, receiver acceptance, Kafka acknowledgement, storage acknowledgement và search visibility.
- Thử nghiệm storage outage theo cách có kiểm soát và có rollback.
- Quan sát khác biệt giữa Jaeger storage writer sync và async.
- Kiểm tra queue, retry, Kafka consumer lag và offset trong thời gian storage unavailable.
- Khôi phục storage và xác nhận pipeline đã catch up.
- Phân loại trace thiếu, trace đến muộn, span bị từ chối, trace trùng và trace đã hết retention.
- Đánh giá at-least-once delivery mà không giả định exactly-once.
- Viết báo cáo có bằng chứng từ Trace ID, log, metric và truy vấn backend.

## 1. Các trạng thái cần đối chiếu

Một trace đi qua nhiều thành phần. Mỗi thành phần có thể xác nhận một việc khác nhau:

| Trạng thái | Bằng chứng | Điều trạng thái đó xác nhận |
|---|---|---|
| Generated | Manifest hoặc test generator log | Test đã tạo Trace ID và Span ID dự kiến |
| Client exported | OTLP exporter response/log | Client đã gửi batch và nhận response |
| Collector accepted | Receiver/pipeline telemetry | Collector đã tiếp nhận request/span |
| Kafka acknowledged | Producer result và topic offset | Broker đã nhận record theo cấu hình producer |
| Ingester consumed | Consumer group offset/lag | Ingester đã đọc record đến một vị trí |
| Storage acknowledged | Storage writer result, bulk item response | Backend đã chấp nhận thao tác ghi theo durability policy |
| Searchable | Jaeger Query tìm thấy Trace ID | Trace hiện có thể được truy vấn |
| Retained | Truy vấn lại trong thời gian retention | Dữ liệu vẫn còn trong phạm vi lưu trữ |

Các trạng thái không thay thế nhau. Kafka producer success không có nghĩa Ingester đã ghi span vào storage. Storage acknowledgement không có nghĩa document đã searchable ngay lập tức. Search rỗng ngay sau write cũng chưa đủ chứng minh dữ liệu mất vì Elasticsearch/OpenSearch có thể chưa refresh.

```mermaid
flowchart LR
    A["Generated"] --> B["Client export"]
    B --> C["Collector accepted"]
    C --> D["Kafka acknowledged"]
    D --> E["Ingester consumed"]
    E --> F["Storage acknowledged"]
    F --> G["Searchable in Jaeger"]
    G --> H["Retained until expiry"]
```

Trong đường direct-to-storage, các bước Kafka acknowledged và Ingester consumed không có; Collector ghi qua storage exporter. Trong đường Kafka, cả hai bước này là các điểm kiểm tra riêng.

### Không dùng một con số duy nhất

Giả sử generator tạo 100 trace, mỗi trace có 4 span. Kết quả mong đợi là 100 Trace ID duy nhất và 400 Span ID duy nhất. Nếu Jaeger Search trả về 100 trace, điều đó chưa đủ để biết mọi trace có đủ 4 span; cần kiểm tra cả số span trong từng trace.

Ngược lại, nếu backend lưu 400 span documents nhưng UI chỉ trả về 95 trace, cần kiểm tra Query filters, index alias, refresh, retention và cách backend dựng trace. Hãy so sánh theo định danh, không chỉ so sánh tổng số record.

## 2. Chuẩn bị môi trường thử nghiệm

Tạo một môi trường tách biệt gồm:

- Một ứng dụng test hoặc OTLP generator.
- Jaeger v2 Collector.
- Jaeger Query và UI.
- Elasticsearch hoặc OpenSearch làm trace storage.
- Kafka và Jaeger Ingester nếu kiểm tra kiến trúc có buffer.
- Prometheus hoặc hệ thống thu thập telemetry của Collector/Jaeger.
- Công cụ đọc log, kiểm tra topic/consumer group và truy vấn Trace ID.

Dùng namespace, database/index và Kafka topic riêng. Ví dụ tên nhận diện:

| Thành phần | Tên lab |
|---|---|
| Service name | `durability-lab` |
| Run ID | `outage-2026-12-08-a` |
| Kafka topic | `jaeger-durability-lab` |
| Kafka consumer group | `jaeger-durability-lab-ingester` |
| Index prefix | `jaeger-durability-lab` |

Tên trên chỉ là ví dụ; cấu hình thực tế của Jaeger và storage có thể dùng index template/prefix khác. Không thay đổi index production để chạy bài lab.

### Kiểm tra trước khi bắt đầu

- Đồng hồ của generator, Collector, Kafka, Ingester và storage đồng bộ NTP.
- Storage đang healthy và Query trỏ đúng backend.
- Kafka topic đã tồn tại nếu broker tắt auto topic creation.
- Kafka retention dài hơn thời gian outage và catch-up dự kiến.
- Trace storage retention đủ dài để bài kiểm tra hoàn tất.
- Không có cleanup job hoặc index rollover bất ngờ trong cửa sổ thử nghiệm.
- Có thể khôi phục network/storage theo quy trình đã chuẩn bị.
- Có log và metric để quan sát toàn bộ pipeline.

Ghi lại phiên bản Jaeger, OpenTelemetry Collector, Kafka và Elasticsearch/OpenSearch. Khác biệt phiên bản có thể ảnh hưởng schema, component, exporter queue và metric name.

## 3. Tạo manifest trace có thể đối chiếu

Mỗi trace thử nghiệm cần có định danh rõ ràng. Nên dùng một run ID chung và các Trace ID khác nhau. Mỗi trace có một hoặc nhiều span với Span ID riêng, parent-child relationship hợp lệ và service name cố định.

Ví dụ metadata của một trace:

```yaml
run_id: outage-2026-12-08-a
service_name: durability-lab
trace_id: 4bf92f3577b34da6a3ce929d0e0e4736
spans:
  - span_id: 00f067aa0ba902b7
    operation: POST /checkout
    kind: SERVER
  - span_id: b7ad6b7169203331
    parent_span_id: 00f067aa0ba902b7
    operation: payment.authorize
    kind: CLIENT
expected_span_count: 2
```

Trace ID trong ví dụ chỉ minh họa định dạng W3C Trace ID 32 ký tự hex; Span ID có 16 ký tự hex. Khi dùng generator, có thể để SDK tạo ID ngẫu nhiên rồi ghi chúng vào manifest từ log hoặc output của generator. Không cần ép ID thủ công nếu công cụ test không hỗ trợ.

Thêm attribute đánh dấu run vào resource hoặc span:

```text
service.name = durability-lab
lab.run_id = outage-2026-12-08-a
deployment.environment.name = lab
```

Trong bài thực hành, `lab.run_id` giúp lọc đúng dữ liệu test. Không thêm run ID hoặc request ID có cardinality cao vào metrics production nếu không có kế hoạch quản lý cardinality.

### Manifest cần lưu những gì?

| Trường | Mục đích |
|---|---|
| run_id | Nhóm các trace thuộc cùng lần thử |
| trace_id | Đối chiếu một trace cụ thể |
| span_id | Xác nhận span nào đã được lưu |
| parent_span_id | Kiểm tra cấu trúc trace |
| service.name | Xác nhận service identity |
| operation | Đối chiếu operation |
| expected_span_count | Số span dự kiến trong trace |
| generated_at | Thời điểm generator tạo trace theo UTC |
| sent_at | Thời điểm client gửi batch |
| export_result | Kết quả response từ client |

Không ghi manifest chỉ bằng tổng số trace. Khi có lỗi, danh sách ID cụ thể cho phép tìm đúng trace bị thiếu và xác định nó mất ở lớp nào.

## 4. Thiết lập baseline khi storage đang healthy

Trước khi gây outage, chạy một vòng baseline với storage hoạt động bình thường.

Quy trình:

1. Tạo run ID riêng cho baseline.
2. Sinh một tập trace cố định, ví dụ 100 trace × 4 span.
3. Ghi Trace ID và Span ID vào manifest.
4. Gửi toàn bộ trace qua cùng đường ingest sẽ dùng trong thử nghiệm.
5. Ghi nhận số batch gửi thành công, batch lỗi và thời gian export.
6. Chờ storage ghi và index refresh.
7. Tìm từng Trace ID trong Jaeger Query.
8. Đếm số trace duy nhất và span trong từng trace.
9. Lưu thời gian từ client send đến khi trace searchable.

Bảng baseline:

| Chỉ số | Giá trị kỳ vọng | Giá trị thực tế |
|---|---:|---:|
| Trace IDs generated | 100 | Ghi từ manifest |
| Spans generated | 400 | Ghi từ manifest |
| Client export success | 100 trace tương đương | Ghi response |
| Trace IDs searchable | 100 | Đếm bằng Query |
| Spans searchable | 400 | Đối chiếu từng Trace ID |
| Missing Trace IDs | 0 | Tính từ manifest |
| Duplicate span IDs | 0 | Kiểm tra trong trace |

Nếu baseline đã thiếu trace, không tiếp tục fault injection. Hãy sửa vấn đề của lab trước để có một mốc so sánh đáng tin cậy.

### Xác nhận Query và storage cùng backend

Kiểm tra cấu hình `jaeger_query.storage.traces` và backend được Ingester/Collector ghi. Nếu writer ghi vào một cluster nhưng Query đọc cluster khác, bài thử sẽ cho kết quả sai dù backend write thành công.

Với Elasticsearch/OpenSearch, xác nhận index/alias mà Jaeger Query sử dụng. Không truy vấn một index test khác rồi kết luận Jaeger đã lưu trace.

## 5. Ghi nhận telemetry trước khi gây gián đoạn

Chụp lại trạng thái ban đầu của các thành phần:

**Collector**

- Accepted/refused spans.
- Exporter sent/failed spans.
- Queue size và capacity.
- Retry count và exporter errors.
- OTLP request count và response code.

**Kafka (nếu có)**

- Topic partition count.
- Producer success/error.
- Consumer group committed offsets.
- Consumer lag theo từng partition.
- Broker disk usage và under-replicated partitions.

**Ingester**

- Kafka receiver accepted/refused records.
- Storage exporter success/failure.
- Retry và queue saturation.
- Partition assignment/rebalance.
- Log có topic, partition, offset và Trace ID nếu có.

**Storage**

- Cluster health.
- Bulk request latency.
- Item-level rejection.
- Indexing pressure và disk watermarks.
- Translog durability và refresh interval.
- Shard allocation và replica status.

**Query**

- Query errors.
- Search latency.
- Kết quả Trace ID baseline.
- Thời gian từ write acknowledgement đến search visibility.

Ghi snapshot theo cùng một mốc UTC. Khi so sánh sau outage, cần biết metric đã tăng từ trước hay chỉ tăng trong lúc thử nghiệm.

## 6. Thiết kế kịch bản outage có kiểm soát

Chỉ làm gián đoạn storage trong môi trường lab. Ưu tiên chặn đường kết nối từ Jaeger writer đến storage hoặc dừng service test bằng cơ chế có thể rollback. Không xóa index, xóa volume hay thay đổi schema để mô phỏng outage; các hành động đó kiểm tra tình huống phá hủy dữ liệu chứ không phải mất kết nối tạm thời.

Các kịch bản có thể chọn:

| Kịch bản | Cách mô phỏng trong lab | Điều cần quan sát |
|---|---|---|
| Storage unreachable | Chặn network từ Collector/Ingester đến storage | Timeout, retry, queue và lỗi write |
| Storage restart | Restart node/service test | Thời gian unavailable và recovery |
| Storage overload | Giới hạn tài nguyên hoặc tạo tải có kiểm soát | 429, timeout, queue growth và back-pressure |
| Kafka unavailable | Chặn Collector đến broker | Producer failure và Collector queue |
| Ingester stopped | Dừng Ingester, giữ Kafka hoạt động | Consumer lag tăng, record vẫn nằm trong topic |
| Partial item rejection | Dùng fixture mapping lỗi trong index lab | Bulk HTTP status và từng item response |

Mỗi lần chỉ thay đổi một yếu tố. Nếu đồng thời dừng Kafka, Ingester và storage, rất khó xác định thành phần nào gây mất trace.

### Chuẩn bị rollback

Trước khi bắt đầu, ghi lại:

- Policy/network rule hiện tại.
- Replica count hoặc trạng thái service.
- Kafka topic và consumer group.
- Storage endpoint và health.
- Lệnh hoặc thao tác khôi phục.
- Người chịu trách nhiệm theo dõi lab.

Chọn thời gian outage ngắn hơn Kafka retention và thời gian chịu đựng của queue. Nếu consumer lag vượt giới hạn retention, record có thể hết hạn trước khi Ingester xử lý.

## 7. Kịch bản A: Collector ghi trực tiếp vào storage

Trong đường direct, Collector nhận OTLP rồi gửi span đến Jaeger Storage exporter. Không có Kafka để giữ record sau khi Collector publish.

```mermaid
flowchart LR
    A["OTLP generator"] --> B["Jaeger Collector"]
    B --> C["Storage exporter"]
    C --> D[("Elasticsearch / OpenSearch")]
    D --> E["Jaeger Query"]
```

### Thử với sync writer

Nếu dùng Elasticsearch/OpenSearch, cấu hình `write_mode: sync` để writer chờ Bulk API và trả lỗi khi backend không ghi được. Để acknowledgement truyền về receiver, traces pipeline không được có thành phần xác nhận sớm; nếu exporter queue được dùng, cần `wait_for_result: true`.

Khi storage bị chặn:

1. Gửi một batch có Trace ID mới.
2. Ghi response của OTLP client.
3. Quan sát storage exporter errors và retry.
4. Kiểm tra queue size và back-pressure.
5. Khôi phục storage.
6. Chờ retry hoàn tất.
7. Tìm toàn bộ Trace ID trong manifest.

Kết quả mong đợi với đường sync được cấu hình đúng: lỗi storage có thể truyền ngược về client hoặc giữ request chưa hoàn tất; sau khi storage phục hồi, retry có thể hoàn tất. Không kết luận mất trace chỉ vì request trong lúc outage trả lỗi; client có thể cần retry batch theo policy.

### Thử với async writer

Chỉ trong lab, chuyển `write_mode: async` và lặp lại cùng kịch bản. Writer có thể nhận span vào buffer rồi trả success trước khi bulk flush hoàn tất. Nếu flush thất bại, log/metric của Jaeger có thể ghi lỗi sau khi client đã nhận success.

So sánh hai lần chạy:

| Quan sát | Sync writer | Async writer |
|---|---|---|
| Storage unavailable | Lỗi có thể truyền về pipeline | Client có thể đã nhận success trước flush |
| Back-pressure | Có thể lan về receiver/client | Buffer có thể hấp thụ tạm thời |
| Retry ở client | Có thể dựa vào lỗi trả về | Không retry được batch đã báo success |
| Bằng chứng cần xem | Bulk response, receiver error, retry | Async flush errors, buffer/worker metrics |
| Rủi ro chính | Latency và queue pressure | Acknowledgement sớm và mất span khi flush lỗi |

Không dùng một lần chạy async để kết luận mọi span đều mất. Kết quả phụ thuộc thời điểm buffer flush, dung lượng buffer và outage. Hãy đối chiếu từng Trace ID trong manifest.

## 8. Kịch bản B: Kafka giữ record trong khi storage gián đoạn

Trong kiến trúc Kafka, Collector publish span vào topic. Ingester đọc topic và ghi span vào storage. Khi storage không truy cập được nhưng Kafka vẫn hoạt động, Collector có thể tiếp tục publish và Kafka giữ record trong retention.

```mermaid
flowchart LR
    A["OTLP generator"] --> C["Collector"]
    C --> K[("Kafka topic")]
    K --> I["Ingester"]
    I -. storage unavailable .-> S[("Trace storage")]
    S --> Q["Jaeger Query"]
```

Trong lúc outage:

- Producer có thể tiếp tục nhận acknowledgement từ Kafka.
- Consumer lag tăng vì Ingester không hoàn tất storage write.
- Nếu offset chỉ được commit sau khi pipeline xử lý thành công, record vẫn được Kafka giữ để retry.
- Jaeger Query chưa tìm thấy trace chưa được ghi vào backend.

### Điều kiện at-least-once

Để kiểm tra at-least-once, cần cấu hình cả đường Kafka receiver đến storage:

- Kafka receiver dùng `message_marking.after: true`.
- `message_marking.on_error: false` để record lỗi không bị skip.
- Không dùng batch processor xác nhận trước khi storage write hoàn tất.
- Exporter queue bật `wait_for_result: true`.
- Queue bật `block_on_overflow: true` nếu cần giữ record đã giao trong lúc storage chậm.
- Retry không bỏ batch ngoài ý muốn.
- Elasticsearch/OpenSearch dùng `write_mode: sync`.
- Poison pill có chính sách xử lý rõ ràng.

Ví dụ các phần cấu hình trọng tâm:

```yaml
receivers:
  kafka:
    brokers: [kafka-1:9092, kafka-2:9092]
    traces:
      topics: [jaeger-durability-lab]
      encoding: otlp_proto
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
      sizer: bytes
      num_consumers: 1
      queue_size: 104857600
```

Đây là phần cấu hình trọng tâm, không phải file Ingester hoàn chỉnh. Bổ sung brokers, Jaeger Storage extension, backend settings, service pipeline và bảo mật theo môi trường. Không đặt queue size theo ví dụ mà chưa tính memory limit.

### Quan sát trong outage

1. Gửi một batch mới với run ID riêng.
2. Xác nhận Collector publish record vào topic.
3. Ghi committed offset và consumer lag ban đầu.
4. Làm storage unavailable trong thời gian đã định.
5. Xác nhận Ingester nhận lỗi write và retry.
6. Kiểm tra offset không tiến qua record chưa được xử lý thành công.
7. Kiểm tra Kafka disk/retention và queue của Ingester.
8. Tìm Trace ID trong Jaeger Query; các trace chưa được ghi storage sẽ chưa xuất hiện.

Nếu offset vẫn tăng trong khi storage không ghi được, hãy kiểm tra message marking, batch processor, exporter queue và write mode. Offset commit sớm có thể khiến Kafka xóa record theo retention trước khi trace được lưu.

## 9. Khôi phục storage và chờ pipeline catch up

Sau khi hoàn tất thời gian outage:

1. Khôi phục network hoặc storage service.
2. Chờ cluster health trở lại trạng thái có thể nhận write.
3. Xác nhận Ingester kết nối lại và retry batch.
4. Theo dõi storage exporter errors giảm.
5. Theo dõi consumer lag giảm theo từng partition.
6. Đợi committed offsets tiến đến cuối log theo tốc độ bình thường.
7. Kiểm tra queue không còn backlog bất thường.
8. Chờ refresh/indexing để trace có thể tìm kiếm.
9. Tìm lại từng Trace ID trong manifest.
10. Đối chiếu số span và parent-child relationship.

Không dừng bài thử chỉ vì consumer lag đã giảm về 0. Cần xác nhận storage write thành công và Query đọc được dữ liệu. Ngược lại, nếu trace đã searchable nhưng lag còn cao, có thể một số record khác vẫn chưa được xử lý.

### Catch-up time

Nếu tốc độ Ingester sau recovery chỉ bằng tốc độ producer hiện tại, consumer lag có thể không giảm. Để catch up, năng lực xử lý phải lớn hơn tốc độ incoming để lag giảm:

```text
net_drain_rate = ingester_processing_rate - incoming_rate

catch_up_time ≈ backlog_records / net_drain_rate
```

Nếu `net_drain_rate` bằng 0 hoặc âm, hệ thống không thể catch up khi traffic tiếp tục. Cần tăng năng lực xử lý, giảm traffic hoặc tăng partition/Ingester phù hợp.

Không tăng Ingester vượt số partition hữu ích. Một consumer group không thể xử lý một partition bằng nhiều consumer đồng thời; partition count đặt trần cho mức song song.

## 10. Đối chiếu trace đã gửi với trace đã lưu

Sau khi pipeline ổn định, so sánh manifest với kết quả Query và backend.

### Đối chiếu theo Trace ID

Với mỗi Trace ID trong manifest, ghi một trong các trạng thái:

- **Found complete:** trace tồn tại và có đủ số span dự kiến.
- **Found partial:** trace tồn tại nhưng thiếu một hoặc nhiều Span ID.
- **Not found:** Query không trả trace.
- **Duplicate/overlap:** span hoặc trace xuất hiện lặp do retry/replay.
- **Rejected:** có bằng chứng backend từ chối item.
- **Pending:** record còn trong Kafka hoặc retry queue, chưa kết luận mất.

Bảng ví dụ:

| Trace ID | Expected spans | Found spans | Trạng thái | Bằng chứng |
|---|---:|---:|---|---|
| T1 | 4 | 4 | Found complete | Query trace details |
| T2 | 4 | 3 | Found partial | Thiếu Span ID trong manifest |
| T3 | 4 | 0 | Pending | Kafka lag còn record |
| T4 | 4 | 0 | Not found | Không còn trong topic, storage không có document |
| T5 | 4 | 4 | Found complete | Retry/replay đã hoàn tất |

Các Trace ID ở bảng chỉ là nhãn minh họa. Trong báo cáo thật, dùng ID từ manifest.

### Đối chiếu theo Span ID

Trace ID cho biết trace có xuất hiện hay không. Span ID cho biết trace có đủ thành phần hay không. Đối chiếu theo cặp `(trace_id, span_id)` để phát hiện partial trace và retry lặp.

Cần kiểm tra thêm:

- Parent span ID có tồn tại không.
- Span kind có đúng client/server không.
- Service name có nhất quán không.
- Timestamp có nằm trong time range đang tìm kiếm không.
- Attribute run ID có còn sau processor không.

Một trace có đủ số span nhưng thiếu parent span vẫn có thể hiển thị cấu trúc không đầy đủ. Không chỉ đếm span; hãy kiểm tra quan hệ của chúng.

### Công thức đối chiếu

Có thể tính:

```text
trace_coverage = unique_trace_ids_found / trace_ids_generated

span_coverage = unique_span_ids_found / span_ids_generated

missing_trace_count = generated_trace_ids - found_trace_ids

missing_span_count = generated_span_ids - found_span_ids
```

Đối chiếu trên cùng run ID và cửa sổ thời gian. Nếu Query giới hạn số kết quả, không dùng số lượng kết quả hiển thị làm tổng count; truy vấn theo từng Trace ID hoặc dùng API có phân trang phù hợp.

## 11. Phân biệt mất dữ liệu với chưa searchable

Một trace không xuất hiện trong UI có thể thuộc nhiều trường hợp:

| Quan sát | Diễn giải có thể | Bước tiếp theo |
|---|---|---|
| Record còn trong Kafka, lag tăng | Chưa được Ingester xử lý | Chờ recovery/catch-up |
| Ingester đọc record nhưng storage write retry | Chưa được lưu thành công | Kiểm tra storage error và retry |
| Storage acknowledge, Query chưa thấy | Có thể đang chờ refresh hoặc Query đọc sai alias | Chờ refresh, kiểm tra index/alias |
| Backend có document nhưng Trace ID query rỗng | Query trỏ sai backend/index hoặc filter/time range sai | Kiểm tra Query storage reference |
| Bulk item bị mapping rejection | Span bị từ chối | Kiểm tra item-level response, poison pill/DLQ |
| Offset commit rồi record hết retention, storage không có span | Có thể mất record do commit sớm | Kiểm tra message marking và acknowledgement path |
| Trace từng tồn tại nhưng sau đó biến mất | Retention/ILM/cleanup đã xóa dữ liệu | Kiểm tra index lifecycle và TTL |
| Trace có một phần span | Một số batch/span bị lỗi hoặc bị lọc | Đối chiếu Span ID, processor và retry logs |

Với Elasticsearch/OpenSearch, bulk request có HTTP status thành công vẫn có thể chứa item-level rejection. Cần kiểm tra từng item trong response; chỉ nhìn HTTP 200 là chưa đủ.

Nếu storage đã acknowledge write theo translog durability nhưng Search chưa thấy document, chờ refresh trước khi retry. Retry không cần thiết có thể tạo dữ liệu lặp và làm tăng tải.

## 12. Đánh giá duplicate và at-least-once

At-least-once có nghĩa record sẽ được xử lý lại nếu hệ thống chưa xác nhận thành công; do đó duplicate là khả năng cần tính đến.

Ví dụ:

1. Ingester ghi trace thành công vào storage.
2. Process dừng trước khi Kafka offset commit.
3. Consumer group khởi động lại từ offset cũ.
4. Cùng record được đọc và ghi lần nữa.

Không gọi đây là exactly-once. Tính idempotent của storage, cách Jaeger ghi span và key document quyết định việc replay tạo duplicate vật lý hay ghi đè/cập nhật cùng định danh. Hãy kiểm tra backend cụ thể thay vì giả định.

Khi đối chiếu:

- So sánh Trace ID duy nhất.
- So sánh Span ID duy nhất trong mỗi Trace ID.
- Kiểm tra số document vật lý nếu backend cho phép.
- Kiểm tra timestamp/attributes có bị ghi lại khác nhau không.
- Ghi số lần retry/replay và offset reset.

Một trace hiển thị một lần trong UI không chứng minh backend chỉ có một document. Query có thể gộp hoặc dựng trace từ nhiều span records. Khi cần xác định duplicate vật lý, kiểm tra backend index theo schema Jaeger và Trace ID/Span ID.

## 13. Các metric và log cần theo dõi

Tên metric chính xác phụ thuộc phiên bản Collector/Jaeger và exporter. Hãy kiểm tra danh sách metric thực tế từ endpoint telemetry thay vì giả định mọi distribution có cùng tên.

| Lớp | Dữ liệu cần quan sát | Câu hỏi |
|---|---|---|
| OTLP client | Export requests, success/failure, retry | Generator đã gửi đủ batch chưa? |
| Collector receiver | Accepted/refused spans | Collector đã tiếp nhận bao nhiêu? |
| Kafka producer | Produce requests/errors, ack latency | Broker đã nhận record chưa? |
| Kafka broker | Partition health, disk, ISR, retention | Record còn tồn tại không? |
| Kafka consumer | Lag, committed offset, rebalance | Ingester đã đọc đến đâu? |
| Ingester exporter | Storage write errors, retry, queue | Span đã được ghi chưa? |
| Elasticsearch/OpenSearch | Bulk latency, item failures, refresh, shard health | Backend có nhận và công bố document không? |
| Jaeger Query | Search errors, latency, storage target | Query đọc đúng backend không? |

Một số metric Collector thường dùng để theo dõi queue và exporter có prefix `otelcol_`; Kafka receiver có thể công bố offset lag metric. Tên metric và label phải được xác minh trên phiên bản thực tế.

### Correlate log bằng định danh

Trong lab, bật mức log đủ để ghi nhận:

- Run ID.
- Trace ID nếu component có log trường này.
- Kafka topic, partition và offset.
- Consumer group.
- Storage index/backend.
- Error type và retry attempt.
- Timestamp UTC.

Không bật debug logging kéo dài trên production nếu log có thể chứa attribute nhạy cảm hoặc tạo lượng dữ liệu quá lớn. Trong lab, giới hạn thời gian và chỉ ghi dữ liệu giả.

## 14. Thiết kế outage duration và capacity

Outage phải đủ dài để quan sát queue/lag tăng, nhưng không vượt retention hoặc dung lượng đã dự trù.

### Ước tính backlog

Một ước tính sơ bộ:

```text
backlog_records = incoming_records_per_second × outage_seconds
```

Dung lượng backlog gần đúng:

```text
backlog_bytes = backlog_records × average_record_size
```

Ví dụ, 2.000 record/giây trong 5 phút tạo khoảng 600.000 record. Nếu kích thước trung bình sau serialization là 2 KB, dữ liệu payload xấp xỉ 1,2 GB, chưa tính replication, index overhead, segment và metadata.

Đây chỉ là ước lượng ban đầu. Dùng kích thước record thực tế, compression ratio, replication factor và overhead của broker để tính disk.

### Catch-up capacity

Nếu producer tiếp tục gửi trong khi Ingester xử lý backlog, năng lực Ingester phải lớn hơn tốc độ incoming để lag giảm:

```text
net_drain_rate = ingester_processing_rate - incoming_rate

catch_up_time ≈ backlog_records / net_drain_rate
```

Nếu `net_drain_rate` bằng 0 hoặc âm, hệ thống không thể catch up khi traffic tiếp tục. Cần tăng năng lực xử lý, giảm traffic hoặc tăng partition/Ingester phù hợp.

### Queue và back-pressure

- Queue nhỏ dễ đầy khi storage outage kéo dài.
- Queue lớn cần RAM và có thể che giấu bottleneck trong thời gian dài hơn.
- `block_on_overflow: true` giữ caller chờ khi queue đầy nhưng có thể làm Kafka partition ngừng tiến.
- Kafka retention phải đủ dài để record chờ được xử lý sau khi storage phục hồi.
- Không dùng queue size lớn thay cho capacity planning.

## 15. Kiểm tra retention sau outage

Kafka retention và trace storage retention là hai policy riêng:

- Kafka giữ record cho đến khi policy topic xóa log segment, bất kể consumer đã đọc hay chưa (trong phạm vi cleanup policy).
- Trace storage giữ span theo TTL, index lifecycle, rollover hoặc cleanup.
- Dead-letter storage có retention riêng cho span bị từ chối.

Trước khi thử outage, xác nhận:

1. Kafka retention lớn hơn outage + recovery + catch-up time.
2. Topic còn đủ disk với replication factor hiện tại.
3. Storage trace retention không xóa dữ liệu lab trước khi đối chiếu.
4. Index rollover/ILM không làm Query mất alias tới index đang chứa trace.
5. Dead-letter retention đủ dài để điều tra lỗi mapping.

Sau khi phục hồi, tìm trace theo ID và kiểm tra timestamp. Nếu record vẫn còn trong Kafka nhưng đã hết trace storage retention ngay sau khi ingest, trace có thể được ghi thành công rồi bị cleanup trước khi người học tìm thấy.

## 16. Bài thực hành tổng hợp: một lần outage có đối chiếu đầy đủ

Mục tiêu: tạo báo cáo cho một lần storage outage có kiểm soát và xác định mọi trace trong tập thử nghiệm đã được xử lý ra sao.

### Giai đoạn A — Baseline

1. Chọn run ID `outage-lab-a`.
2. Tạo 100 trace, mỗi trace có 4 span.
3. Lưu manifest gồm Trace ID, Span ID và thời điểm tạo.
4. Gửi qua đường direct hoặc Kafka đã chọn.
5. Chờ trace searchable.
6. Xác nhận 100/100 Trace ID và 400/400 Span ID.
7. Lưu snapshot metric, consumer offset/lag và storage health.

### Giai đoạn B — Outage

1. Xác nhận rollback đã sẵn sàng.
2. Làm storage test unavailable bằng network block hoặc dừng service lab.
3. Tạo 50 trace mới với run ID `outage-lab-b`.
4. Gửi trace trong thời gian outage.
5. Ghi client/Collector response.
6. Nếu dùng Kafka, ghi producer result, topic offsets và consumer lag.
7. Quan sát Ingester retries, storage errors và queue pressure.
8. Không xóa topic, offset hoặc index trong quá trình thử.

### Giai đoạn C — Recovery

1. Khôi phục storage.
2. Xác nhận cluster nhận write trở lại.
3. Đợi Ingester retry và consumer lag giảm.
4. Kiểm tra storage exporter errors và queue.
5. Chờ refresh/search visibility.
6. Tìm toàn bộ Trace ID của hai run.
7. Đếm span và kiểm tra parent-child relationship.
8. Đối chiếu duplicate/replay và record bị từ chối.

### Giai đoạn D — Phân loại

Mỗi Trace ID thuộc một trạng thái cuối:

- Complete: đủ span và searchable.
- Partial: thiếu span.
- Replayed: đã được đọc/ghi lại sau retry.
- Rejected: có bằng chứng backend từ chối.
- Pending: còn trong Kafka/queue/retry.
- Missing: không có trong Kafka, queue hoặc storage sau khi pipeline đã ổn định và retention chưa hết.

Chỉ đánh dấu Missing sau khi đã xác nhận không còn backlog, retry hoặc refresh delay. Nếu chưa thể chứng minh record không còn ở bất kỳ lớp nào, dùng trạng thái Unknown/Pending thay vì khẳng định mất dữ liệu.

## 17. Mẫu báo cáo kết quả

Ghi kết quả theo từng run ID để so sánh các cấu hình:

```text
Run ID: outage-lab-b
Topology: Collector -> Kafka -> Ingester -> OpenSearch
Jaeger version:
Kafka version:
Storage version:
Outage start UTC:
Outage end UTC:

Generated traces:
Generated spans:
Client export success:
Collector accepted:
Kafka records produced:
Ingester records consumed:
Storage write success:
Storage write failures:
Trace IDs searchable:
Span IDs searchable:
Complete traces:
Partial traces:
Duplicates/replays:
Rejected spans:
Pending records:
Missing traces:

Peak consumer lag:
Peak exporter queue:
Storage recovery time:
Catch-up time:
Search visibility delay:
Kafka retention remaining:
Trace storage retention:

Conclusion:
Evidence:
Follow-up:
```

Mẫu trên phân biệt số lượng ở từng lớp. Nếu dùng đường direct, các trường Kafka/Ingester để N/A và ghi rõ lý do. Nếu có retry, báo cáo số lần thử và số định danh duy nhất; không cộng mọi lần retry thành số trace đã gửi duy nhất.

### Chỉ số coverage

```text
trace_coverage_percent =
  unique_trace_ids_found / trace_ids_generated × 100

span_coverage_percent =
  unique_span_ids_found / span_ids_generated × 100

partial_trace_count =
  count(trace_id where found_span_count < expected_span_count)
```

Coverage phải tính sau khi pipeline ổn định và trong cùng cửa sổ retention. Với sampling, manifest chỉ gồm trace mà generator chủ động gửi; không so sánh với tổng request của ứng dụng nếu sampling đã loại một phần request trước khi export.

## 18. Những kết luận không nên đưa ra quá sớm

- **OTLP success không luôn có nghĩa storage đã durable.** Phải biết writer mode và pipeline acknowledgement.
- **Kafka producer success không có nghĩa Jaeger Query đã thấy trace.** Ingester còn phải consume và ghi backend.
- **Consumer offset tiến không luôn chứng minh storage write thành công.** Kiểm tra message marking và exporter wait-for-result.
- **Search rỗng ngay sau write không chứng minh mất dữ liệu.** Kiểm tra refresh và Query target.
- **Consumer lag bằng 0 không chứng minh mọi trace đều đầy đủ.** Cần đối chiếu Trace ID và Span ID.
- **At-least-once không phải exactly-once.** Retry/replay có thể tạo lần ghi lặp.
- **Trace ID xuất hiện không chứng minh mọi span đã được lưu.** Kiểm tra span count và parent references.
- **Backend recovery không tự phục hồi record đã hết Kafka retention hoặc bị commit sớm.** Kiểm tra offset, retention và storage.
- **Một bài lab thành công không chứng minh production có cùng durability.** Topology, load, replication, disk và network khác nhau.

## 19. Checklist trước và sau thử nghiệm

### Trước thử nghiệm

- [ ] Chỉ chạy trong lab riêng, không dùng production storage/topic.
- [ ] Có manifest Trace ID và Span ID.
- [ ] Baseline đầy đủ trước khi gây outage.
- [ ] Đồng hồ các thành phần đồng bộ UTC.
- [ ] Storage backend và Query reference đã được xác minh.
- [ ] Kafka topic, partition, replication và retention đã được ghi lại.
- [ ] Có snapshot metrics/logs/offsets trước outage.
- [ ] Có phương án rollback và thời gian outage giới hạn.
- [ ] Queue/disk đủ cho backlog dự kiến.
- [ ] Trace storage retention đủ cho thời gian thử nghiệm.

### Trong outage

- [ ] Chỉ thay đổi một yếu tố tại một thời điểm.
- [ ] Ghi lại thời điểm bắt đầu/kết thúc outage.
- [ ] Ghi client response và Collector accepted/refused.
- [ ] Theo dõi producer acknowledgement nếu có Kafka.
- [ ] Theo dõi consumer lag và offset theo partition.
- [ ] Theo dõi storage write errors, retry và queue.
- [ ] Không reset offset hoặc xóa record để làm sạch kết quả.
- [ ] Không đánh dấu trace là Missing khi còn Pending.

### Sau recovery

- [ ] Storage cluster healthy và nhận write.
- [ ] Ingester retry đã hoàn tất hoặc backlog được giải thích.
- [ ] Consumer lag và exporter queue đã ổn định.
- [ ] Đã chờ refresh/search visibility.
- [ ] Đã đối chiếu từng Trace ID và Span ID.
- [ ] Đã phân loại complete, partial, rejected, replayed, pending và missing.
- [ ] Đã kiểm tra Kafka retention và trace storage retention.
- [ ] Đã lưu báo cáo, log, metric và bằng chứng truy vấn.
- [ ] Đã rollback network rule hoặc cấu hình fault injection.
- [ ] Đã xác nhận lab trở lại trạng thái healthy.

## Kết luận

Thử nghiệm storage outage phải theo dõi toàn bộ vòng đời của trace: generated, exported, accepted, buffered, consumed, storage-acknowledged và searchable. Đường direct phụ thuộc vào Jaeger writer và pipeline acknowledgement; đường Kafka có thêm producer, partition, consumer offset và retention. Sau khi storage phục hồi, cần chờ retry/catch-up và refresh rồi đối chiếu từng Trace ID cùng Span ID trong manifest. Chỉ kết luận mất dữ liệu khi đã loại trừ record còn trong queue/Kafka, retry chưa xong, search visibility delay và retention. Cách kiểm tra theo định danh giúp phân biệt dữ liệu đến muộn, partial trace, replay và mất dữ liệu thực sự.

## Tài liệu tham khảo

- [Jaeger v2.23 — Data Durability and Delivery Guarantees](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/)
- [Jaeger v2.23 — Kafka Buffer](https://www.jaegertracing.io/docs/2.23/storage/kafka/)
- [Jaeger v2.23 — Elasticsearch Storage](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/)
- [Jaeger v2.23 — OpenSearch Storage](https://www.jaegertracing.io/docs/2.23/storage/opensearch/)
- [Jaeger v2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Collector — Troubleshooting](https://opentelemetry.io/docs/collector/troubleshooting/)
- [Elasticsearch — Translog Settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/translog)
- [OpenSearch — Index Refresh API](https://docs.opensearch.org/latest/api-reference/index-apis/refresh/)
