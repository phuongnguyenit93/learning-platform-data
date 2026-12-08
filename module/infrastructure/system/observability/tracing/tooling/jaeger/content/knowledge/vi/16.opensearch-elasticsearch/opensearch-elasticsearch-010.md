# Độ bền dữ liệu khác với thời điểm dữ liệu có thể được tìm kiếm

Khi Jaeger nhận một span và Elasticsearch hoặc OpenSearch trả lời thành công cho thao tác ghi, người vận hành có thể vẫn chưa tìm thấy span đó ngay trong Jaeger UI. Đây không nhất thiết là mất dữ liệu. Backend tìm kiếm phân tách hai mốc: dữ liệu được xác nhận ghi bền vững và dữ liệu được công bố để truy vấn search. Translog đảm bảo khả năng phục hồi sau sự cố; refresh làm cho thay đổi mới có thể được tìm kiếm. Hai cơ chế có mục đích khác nhau.

Với Jaeger, còn có một lớp quan trọng trước backend: storage writer và Collector pipeline phải truyền kết quả ghi ngược về receiver. Elasticsearch/OpenSearch có thể đã lưu dữ liệu bền vững nhưng Jaeger vẫn báo nhận thành công quá sớm nếu writer dùng chế độ async hoặc pipeline có thành phần xác nhận trước khi storage hoàn tất. Vì vậy, độ bền end-to-end phụ thuộc đồng thời vào cấu hình backend, write mode của Jaeger và cách pipeline xử lý acknowledgement.

Bài học này phân biệt durability với search visibility, giải thích translog, refresh và flush, so sánh Jaeger `write_mode: async` với `sync`, chỉ ra ảnh hưởng của batch processor và exporter queue, và hướng dẫn kiểm chứng một span từ lúc ingest đến lúc tìm thấy trong Search. Bạn cũng sẽ thực hành chẩn đoán tình huống backend đã acknowledge nhưng UI chưa thấy trace, cũng như tình huống receiver đã trả thành công nhưng dữ liệu thực sự chưa được ghi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt storage acknowledgement, durability và search visibility.
- Giải thích vai trò của translog trong Elasticsearch/OpenSearch.
- Phân biệt refresh với flush và hiểu vì sao refresh không phải durability commit.
- Mô tả ảnh hưởng của `index.translog.durability=request` và `async`.
- Hiểu vì sao Jaeger mặc định dùng Elasticsearch/OpenSearch `write_mode: async`.
- Chọn `write_mode: sync` khi cần lỗi ghi được trả về pipeline.
- Nhận diện batch processor và exporter queue có thể che lỗi storage như thế nào.
- Cấu hình queue `wait_for_result: true` và batch ở exporter mà vẫn giữ acknowledgement.
- Phân biệt lỗi tạm thời với document bị từ chối vĩnh viễn (poison pill).
- Kiểm tra write, refresh, search, retry và retention theo từng lớp.
- Xây dựng quy trình kiểm chứng trace bằng Trace ID và thời điểm UTC.

## 1. Ba mốc khác nhau trong vòng đời một span

Khi một ứng dụng gửi span đến Jaeger, có ít nhất ba mốc cần phân biệt:

1. **Được tiếp nhận:** OTLP receiver đã nhận request và pipeline bắt đầu xử lý.
2. **Được lưu bền vững:** Elasticsearch/OpenSearch đã xác nhận ghi theo chính sách translog durability đang cấu hình.
3. **Có thể tìm kiếm:** index đã refresh và document được công bố cho các truy vấn search.

```mermaid
sequenceDiagram
    participant A as OpenTelemetry SDK
    participant J as Jaeger Collector
    participant W as Jaeger Storage Writer
    participant E as Elasticsearch / OpenSearch
    participant Q as Jaeger Query
    A->>J: OTLP export batch
    J->>W: WriteTraces
    W->>E: Bulk indexing request
    E-->>W: Bulk acknowledgement
    Note over E: Translog durable theo cấu hình
    W-->>J: Kết quả ghi
    J-->>A: OTLP success
    Note over E: Refresh công bố document cho search
    Q->>E: Search theo service / tag / time
    E-->>Q: Document đã searchable
    Q-->>A: Trace xuất hiện trong UI
```

Đường thời gian trên mô tả trường hợp writer và pipeline chờ kết quả ghi. Nếu Jaeger dùng async writer hoặc pipeline xác nhận sớm, OTLP success có thể xảy ra trước khi backend trả lời. Khi đó mốc tiếp nhận không đồng nghĩa với mốc lưu bền vững.

### Durability là gì?

Durability là khả năng giữ lại dữ liệu đã được xác nhận ghi khi tiến trình hoặc node gặp sự cố theo phạm vi bảo đảm của backend. Với Elasticsearch/OpenSearch, translog lưu các thao tác chưa được hợp nhất hoàn toàn vào Lucene segments. Khi translog được fsync và commit, backend có thể phát lại các thao tác trong quá trình recovery.

### Search visibility là gì?

Search visibility là thời điểm document có thể được tìm thấy bằng truy vấn search. Elasticsearch/OpenSearch là near-real-time search engine: một document có thể đã được ghi và bền vững nhưng chưa xuất hiện trong kết quả search cho đến lần refresh tiếp theo.

### Vì sao cần tách hai khái niệm?

Nếu trace chưa xuất hiện trong UI ngay sau OTLP success, có thể chỉ là độ trễ refresh. Nhưng nếu backend chưa bao giờ nhận write hoặc Jaeger đã báo success trước khi flush thất bại, đó là vấn đề durability/acknowledgement. Cần xác định mốc nào đã xảy ra thay vì kết luận dựa trên một lần search.

## 2. Translog: nền tảng durability của Elasticsearch/OpenSearch

Elasticsearch và OpenSearch dùng Lucene để lập chỉ mục và thực hiện tìm kiếm. Khi document được index, thao tác được ghi vào translog và các cấu trúc bộ nhớ của shard. Translog cho phép khôi phục thao tác đã xác nhận nếu node gặp sự cố trước khi Lucene commit mới hoàn tất.

Thiết lập quan trọng:

```text
index.translog.durability
```

Hai giá trị thường dùng:

| Giá trị | Hành vi | Hệ quả |
|---|---|---|
| `request` (mặc định) | Fsync và commit translog sau mỗi index, delete, update hoặc bulk request | Backend chỉ acknowledge sau khi thao tác được ghi bền vững trên primary và các replica đang được phân bổ |
| `async` | Fsync/commit translog theo chu kỳ `index.translog.sync_interval` | Request có thể được acknowledge trước lần fsync tiếp theo; sự cố có thể làm mất các write đã acknowledge kể từ lần commit gần nhất |

Với `request`, một bulk acknowledgement thành công là bằng chứng backend đã hoàn tất bước translog durability theo cấu hình. Điều này vẫn phụ thuộc cluster và replication hoạt động đúng, các replica cần thiết được phân bổ và hạ tầng lưu trữ thực hiện đúng cam kết fsync.

Với `async`, backend ưu tiên giảm chi phí fsync. Giá trị đã được acknowledge vẫn có thể mất nếu node gặp sự cố trước lần sync kế tiếp. Vì vậy, nếu yêu cầu là không mất các write đã xác nhận, không được tùy tiện đặt translog durability thành `async`.

### Replica và phạm vi acknowledgement

Trong chế độ `request`, Elasticsearch/OpenSearch chờ translog được fsync trên primary và các replica được phân bổ trước khi acknowledge. Nếu index không có replica hoặc replica đang không được phân bổ, phạm vi bảo vệ thực tế khác với cluster đã có đầy đủ replica. Hãy kiểm tra số replica, shard allocation, cluster health và chính sách recovery.

Replication không thay thế backup. Replica giúp chịu lỗi node/shard trong phạm vi cluster; snapshot/backup phục vụ khôi phục khỏi lỗi vận hành, xóa nhầm, hỏng cluster hoặc sự cố vượt phạm vi replication.

### Kiểm tra translog settings

Có thể xem cấu hình index:

```http
GET jaeger-span-*/_settings?filter_path=*.settings.index.translog.*
```

Tên index thực tế phụ thuộc cấu hình Jaeger, time-based indices, alias hoặc data stream. Không giả định mọi triển khai đều dùng đúng pattern `jaeger-span-*`.

Kết quả cần xem:

- `index.translog.durability`: `request` hay `async`.
- `index.translog.sync_interval`: chu kỳ sync khi dùng async.
- Replica count và trạng thái shard: kiểm tra qua cluster health và index settings.

Đừng đổi translog durability chỉ để làm biểu đồ benchmark đẹp hơn nếu chưa lượng hóa rủi ro mất dữ liệu.

## 3. Refresh: thời điểm document trở nên searchable

Refresh công bố các thay đổi mới của index để search có thể nhìn thấy. Trong Elasticsearch/OpenSearch, refresh chuyển dữ liệu đang nằm trong buffer thành Lucene segments có thể tìm kiếm. Đây là cơ chế near-real-time search.

Thiết lập:

```text
index.refresh_interval
```

Giá trị mặc định thường là khoảng một giây đối với index đang được tìm kiếm. Khi document vừa được index, search có thể chưa thấy document đó cho đến lần refresh kế tiếp.

```mermaid
flowchart TD
    A["Bulk request nhận document"] --> B["Ghi translog"]
    B --> C["Acknowledge khi durability policy hoàn tất"]
    C --> D["Document đã durable"]
    D --> E["Chờ refresh"]
    E --> F["Lucene searchable segment"]
    F --> G["Search trả document"]
```

Điểm quan trọng: refresh không phải là thao tác làm cho write bền vững. Một document có thể searchable sau refresh trong khi translog durability vẫn phụ thuộc thiết lập riêng. Ngược lại, document có thể đã durable trong translog nhưng chưa searchable.

### Các tùy chọn refresh của API

Index, Update, Delete và Bulk APIs hỗ trợ tham số `refresh`:

| Giá trị | Hành vi | Khi nào dùng |
|---|---|---|
| `false` (mặc định) | Không yêu cầu refresh; chờ chu kỳ tự động | Ingest thông thường, throughput cao |
| `wait_for` | Chờ lần refresh tiếp theo làm thay đổi có thể search | Test hoặc workflow cần xác nhận search visibility mà không ép refresh ngay |
| `true` | Ép refresh shard liên quan trước khi trả kết quả | Chỉ dùng khi thật sự cần visibility tức thì và chấp nhận chi phí |

Jaeger không yêu cầu refresh sau mỗi lần ghi span. Forced refresh làm tăng số segment nhỏ, chi phí merge và tài nguyên indexing mà không tăng durability. Với tracing ingest liên tục, refresh mặc định thường là lựa chọn cân bằng.

### Refresh interval không phải SLA tuyệt đối

Giá trị khoảng một giây là mặc định phổ biến, không phải cam kết mọi document luôn searchable đúng sau một giây. Index có thể có refresh interval tùy chỉnh; shard ít được tìm kiếm có thể thay đổi hành vi refresh theo cơ chế search-idle của backend; cluster quá tải cũng có thể làm thời gian quan sát tăng.

Nếu cần xác nhận chính xác trong kiểm thử, dùng `refresh=wait_for` hoặc chờ refresh theo chính sách index. Không ép refresh mỗi batch trong production chỉ để làm Jaeger UI cập nhật nhanh hơn.

## 4. Flush khác refresh như thế nào?

Hai từ này thường bị nhầm:

| Cơ chế | Mục đích | Ảnh hưởng chính |
|---|---|---|
| Refresh | Làm thay đổi mới có thể được search | Tạo searchable segments; không phải fsync durability commit |
| Flush | Tạo Lucene commit mới và bắt đầu translog generation mới | Giảm lượng translog cần replay khi recovery |
| Translog fsync | Đảm bảo thao tác translog được ghi xuống đĩa | Quyết định durability acknowledgement theo policy |

Refresh phục vụ khả năng tìm kiếm. Flush phục vụ vòng đời commit/recovery của index. Translog fsync là phần cốt lõi để backend xác nhận write bền vững khi `index.translog.durability=request`.

OpenSearch/Elasticsearch tự quản lý refresh, flush và segment merge trong nền. Người vận hành thường không cần gọi flush thủ công sau mỗi batch. Nếu đang điều tra search visibility, kiểm tra refresh; nếu đang điều tra durability, kiểm tra translog policy và acknowledgement. Gọi flush không phải cách thay thế đúng cho refresh và cũng không sửa được Jaeger async writer.

## 5. Jaeger write_mode: async và sync

Ngay cả khi backend có durability tốt, Jaeger vẫn phải chờ backend trả lời thì mới có thể truyền kết quả đó về pipeline. Elasticsearch/OpenSearch storage trong Jaeger có hai chế độ ghi, cấu hình bằng `write_mode`.

```yaml
extensions:
  jaeger_storage:
    backends:
      es_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200
          write_mode: sync
```

OpenSearch dùng cấu trúc tương tự dưới loại backend `opensearch`.

### Async mode

```yaml
write_mode: async
```

Đây là mặc định của Jaeger v2.23. Writer đưa span vào client-side bulk buffer; worker nền sẽ flush buffer đến Elasticsearch/OpenSearch sau. Lệnh ghi có thể trả thành công trước khi bulk request được gửi hoặc trước khi backend xác nhận.

Ưu điểm:

- Giảm latency trên đường ingest.
- Gom span thành bulk request hiệu quả.
- Tăng throughput trong một số workload.

Rủi ro:

- Nếu lần flush thất bại, pipeline phía trên đã nhận success.
- Receiver không biết backend từ chối hoặc không lưu span.
- Client không có lý do để retry batch đã được báo thành công.
- Lỗi flush được ghi log/metric nhưng có thể dẫn đến mất span.

Async writer là batching phía client của Jaeger; nó không phải chế độ async translog của Elasticsearch/OpenSearch. Đây là hai thiết lập khác nhau:

| Thiết lập | Nằm ở đâu | Điều khiển |
|---|---|---|
| Jaeger `write_mode: async` | Jaeger storage writer | Khi nào Jaeger trả kết quả cho pipeline so với lúc bulk flush |
| `index.translog.durability: async` | Elasticsearch/OpenSearch index | Khi nào backend fsync translog xuống đĩa |

Có thể vô tình bật cả hai lớp async, làm khoảng cách giữa “đã nhận” và “đã bền vững” lớn hơn. Cần kiểm tra riêng cả hai.

### Sync mode

```yaml
write_mode: sync
```

Trong sync mode, mỗi batch được gửi bằng một request `_bulk` blocking. Jaeger chỉ trả kết quả ghi sau khi backend acknowledge; nếu có span không được lưu, writer trả lỗi về pipeline.

Ưu điểm:

- Storage failure có thể được truyền ngược về receiver.
- Pipeline có thể retry hoặc tạo back-pressure.
- Dễ xây dựng delivery guarantee rõ ràng hơn.

Trade-off:

- Mỗi batch cần một round trip đến backend.
- Latency ghi cao hơn async buffer.
- Khi backend chậm hoặc unavailable, request ingest có thể bị giữ lại hoặc trả lỗi.
- Cần cấu hình retry, queue và xử lý document lỗi đúng cách.

Trong sync mode, `bulk_processing.max_bytes` vẫn có thể giới hạn kích thước batch/chunk. Các thiết lập async như `flush_interval` và `workers` không điều khiển đường ghi sync theo cùng cách.

## 6. Sync writer chưa đủ: pipeline phải chờ kết quả

Một lỗi cấu hình phổ biến là bật `write_mode: sync` nhưng vẫn để pipeline xác nhận span trước khi storage exporter hoàn tất. Hai thành phần có thể làm mất ý nghĩa của sync writer:

- `batch` processor: gom batch bằng xử lý nền và trả success cho pipeline trước khi export batch hoàn tất.
- Exporter queue không bật `wait_for_result`: exporter trả success khi batch được enqueue, trước khi storage ghi xong.

Khi cần acknowledgement end-to-end, storage phải báo lỗi trung thực và mọi thành phần giữa receiver với storage phải chờ kết quả đó.

### Batch processor

Ví dụ không phù hợp với đường ingest cần acknowledgement bền vững:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Batch processor có thể nhận span, chuyển batch sang goroutine nền rồi trả success. Nếu storage write thất bại sau đó, lỗi không quay lại OTLP receiver. Vì vậy, với cấu hình loss-aware được mô tả trong Jaeger v2.23 Data Durability, không đặt batch processor trong traces pipeline này.

### Exporter queue

Nếu exporter có queue, cần đặt:

```yaml
queue:
  wait_for_result: true
```

Khi bật `wait_for_result: true`, caller chờ batch được ghi xong và nhận kết quả storage. Nếu bỏ thuộc tính này, queue có thể acknowledge ngay khi enqueue.

Nếu không cần queue, có thể bỏ hẳn queue để exporter gọi storage đồng bộ trực tiếp. Khi cần gom batch từ nhiều client, exporter queue có batcher và `wait_for_result: true` là cách được Jaeger khuyến nghị; cần đặt `batch.min_size` lớn hơn 0 để các request thực sự được gom trước khi flush.

## 7. Ví dụ cấu hình ingest có acknowledgement

Ví dụ dưới đây minh họa direct OTLP ingest, Elasticsearch storage, sync writer và exporter queue chờ kết quả. Tên host, kích thước queue và batch cần điều chỉnh theo tải thực tế.

```yaml
extensions:
  jaeger_storage:
    backends:
      es_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200
          write_mode: sync
          poison_pill_handling: drop

  jaeger_query:
    storage:
      traces: es_store
    http:
      endpoint: 0.0.0.0:16686

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

exporters:
  jaeger_storage_exporter:
    trace_storage: es_store
    queue:
      wait_for_result: true
      sizer: bytes
      num_consumers: 4
      queue_size: 104857600
      batch:
        sizer: bytes
        flush_timeout: 200ms
        min_size: 1048576
        max_size: 4194304

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: []
      exporters: [jaeger_storage_exporter]
```

Những điểm cần chú ý:

- `write_mode: sync` làm storage writer chờ Bulk response.
- `wait_for_result: true` làm exporter queue chờ kết quả write.
- Không có `batch` processor trong traces pipeline.
- Batcher nằm bên trong exporter queue và có `min_size` dương.
- Prometheus/internal telemetry, TLS, authentication và resource limits cần được cấu hình theo môi trường thực tế.

Ví dụ đặt `poison_pill_handling: drop` để batch không bị kẹt vô hạn bởi một document bị từ chối vĩnh viễn. Điều đó đồng nghĩa span lỗi mapping bị loại có chủ đích. Nếu không được phép mất span lỗi, dùng `fail` kết hợp dead-letter pipeline hoặc quy trình sửa mapping và retry. Không chọn `drop` nếu chưa có chính sách chấp nhận việc loại document.

Nếu index dùng translog durability mặc định `request`, backend acknowledge sau khi translog được fsync theo policy. Nếu index đã bị đổi sang `async`, cấu hình Jaeger sync vẫn không khôi phục được mức durability mặc định của backend.

## 8. Poison pill: lỗi tạm thời và lỗi vĩnh viễn

Bulk API có thể trả response HTTP thành công ở cấp request nhưng một hoặc nhiều item trong response bị từ chối. Ví dụ span có attribute cùng tên nhưng khác kiểu dữ liệu so với mapping đã tạo. Khi đó, cần xem kết quả từng item chứ không chỉ status của toàn bộ request.

| Loại lỗi | Ví dụ | Cách xử lý |
|---|---|---|
| Transient failure | HTTP 429, node unavailable, timeout, 5xx | Retry batch với backoff; điều tra tải và tình trạng cluster |
| Terminal rejection / poison pill | Mapping conflict, malformed field, lỗi 4xx lặp lại | Sửa mapping/dữ liệu, drop theo chính sách hoặc chuyển dead-letter |
| Search visibility delay | Write được acknowledge nhưng chưa refresh | Chờ refresh hoặc dùng kiểm thử `wait_for`; không retry write chỉ vì Search chưa thấy |

Trong sync mode, Jaeger phân loại lỗi item và áp dụng `poison_pill_handling`:

- `fail` (mặc định): batch trả lỗi khi có document bị từ chối vĩnh viễn; pipeline retry có thể tiếp tục gặp cùng lỗi và bị head-of-line blocking.
- `drop`: loại document bị từ chối, ghi log/metric và cho batch tiếp tục; span đó không được lưu.
- Dead-letter pipeline: cấu hình `jaeger_storage_exporter` như connector để chuyển các span bị từ chối sang sink riêng.

Lỗi tạm thời vẫn phải retry dù chọn drop; drop chỉ áp dụng document bị backend từ chối terminally. Dead-letter pipeline phù hợp khi cần giữ span lỗi để điều tra mà không chặn toàn bộ batch. Hãy bảo đảm dead-letter sink cũng nhận dữ liệu đồng bộ và có durability phù hợp.

## 9. Kafka ingester và acknowledgement theo offset

Khi Kafka làm buffer giữa collector và storage, durability còn phụ thuộc thời điểm commit offset. Nếu Kafka receiver commit offset ngay khi pipeline nhận record, trong khi storage chưa ghi xong, backend outage có thể khiến Kafka coi message đã được xử lý dù span chưa được lưu.

Để tạo at-least-once delivery, cấu hình phải phối hợp:

- Kafka receiver chỉ đánh dấu offset sau khi pipeline xử lý thành công.
- Khi xử lý lỗi, không bỏ qua record.
- Exporter chờ kết quả storage.
- Jaeger storage writer dùng sync mode cho Elasticsearch/OpenSearch.
- Retry không được tự hết hạn nếu yêu cầu là tiếp tục giữ record cho đến khi xử lý được.
- Queue overflow không được làm mất record đã nhận từ Kafka.

Ví dụ các phần cấu hình quan trọng:

```yaml
receivers:
  kafka:
    brokers: [kafka:9092]
    topic: jaeger-spans
    message_marking:
      after: true
      on_error: false

exporters:
  jaeger_storage_exporter:
    trace_storage: es_store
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

Đây là các phần cấu hình minh họa, không phải toàn bộ Kafka ingester. Cần kiểm tra consumer group, partition count, error backoff, queue sizing và storage write mode. At-least-once có thể tạo lần gửi lặp; storage writer cần có khả năng xử lý retry idempotently để tránh nhân đôi dữ liệu.

Không nhầm Kafka retention với trace storage retention. Kafka giữ message để consumer đọc lại; sau khi ingester ghi trace vào Elasticsearch/OpenSearch, Jaeger Query đọc trace từ backend đó chứ không trực tiếp search Kafka topic.

## 10. Durability và search visibility trong thực tế

Các tình huống sau cho thấy vì sao không nên dùng một dấu hiệu duy nhất để kết luận:

| Tình huống | Đã durable? | Đã searchable? | Diễn giải |
|---|---|---|---|
| Backend chưa nhận bulk request | Chưa | Chưa | Chưa có bằng chứng storage ghi |
| Jaeger async buffer đã nhận span, chưa flush | Chưa xác định | Chưa | Pipeline có thể đã báo success quá sớm |
| Bulk success, translog durability=request, chưa refresh | Có theo policy backend | Chưa | Trạng thái bình thường giữa write và refresh |
| Bulk success nhưng translog durability=async, chưa fsync | Chưa được bảo đảm qua crash | Có thể chưa | Search có thể nhìn thấy dữ liệu trước khi translog sync |
| Bulk success, refresh hoàn tất | Có theo translog policy | Có | Trace có thể được tìm kiếm |
| Bulk item bị mapping rejection | Không cho item đó | Không | Xem poison-pill handling/dead-letter |
| Document bị xóa bởi retention/cleanup | Đã từng durable | Không còn | Trace không còn trong phạm vi lưu trữ |

### Ví dụ tình huống bình thường

Ứng dụng gửi span lúc 10:00:00.000. Jaeger sync writer gửi bulk; Elasticsearch acknowledge lúc 10:00:00.050 sau translog fsync. Query lúc 10:00:00.100 chưa thấy trace vì refresh chưa chạy. Sau lần refresh tiếp theo, Query tìm thấy trace.

Đây là độ trễ search visibility, không phải mất dữ liệu. Không nên gửi lại cùng span chỉ vì lần search đầu tiên không thấy; việc retry không cần thiết có thể làm tăng tải và gây khó khăn khi phân tích.

### Ví dụ tình huống mất dữ liệu

Ứng dụng gửi span. Jaeger async writer đưa span vào buffer và trả success. Sau đó bulk flush thất bại do backend quá tải. Ứng dụng đã nhận success nên không retry; span không bao giờ được ghi. Đây là khoảng trống durability do acknowledgement sớm.

Chuyển sang sync writer giúp lỗi bulk quay lại pipeline, nhưng vẫn cần loại bỏ batch processor hoặc cấu hình exporter queue chờ kết quả. Nếu translog backend cũng được đặt async, acknowledgement của backend vẫn chưa đảm bảo fsync trước crash.

## 11. Kiểm chứng bằng Trace ID

Cách thực hành rõ ràng nhất là gửi một trace thử nghiệm có Trace ID đã biết và ghi lại thời điểm UTC.

### Bước 1 — Tạo trace thử nghiệm

Dùng một ứng dụng test hoặc OTLP generator tạo trace với:

- Service name dễ nhận diện, ví dụ `storage-durability-lab`.
- Một operation cố định.
- Một attribute đánh dấu test, ví dụ `lab.run_id=durability-001`.
- Trace ID được ghi lại từ generator hoặc SDK.
- Thời điểm gửi được ghi theo UTC.

Không dùng dữ liệu nhạy cảm hoặc Trace ID trùng với dữ liệu production.

### Bước 2 — Ghi nhận acknowledgement

Ghi lại:

- OTLP response code và thời điểm.
- Jaeger receiver/exporter log.
- Storage writer mode.
- Bulk response hoặc lỗi nếu có.
- Backend cluster/index health.

Với direct OTLP ingest, sync path nên trả lỗi retryable cho client khi storage write thất bại. Client cần có retry budget phù hợp để vượt qua outage trong giới hạn cho phép.

### Bước 3 — Tìm ngay theo Trace ID

Ngay sau acknowledgement, truy vấn Jaeger bằng Trace ID. Nếu chưa thấy:

1. Chờ khoảng refresh interval hiện tại.
2. Thử lại cùng Trace ID.
3. Kiểm tra index refresh settings.
4. Kiểm tra backend có document theo Trace ID hay không.
5. Nếu document tồn tại nhưng Query không thấy, kiểm tra read alias, index pattern và Query storage reference.

Không mở rộng time range hoặc thay đổi Trace ID khi chưa xác nhận truy vấn đang kiểm tra đúng dữ liệu.

### Bước 4 — Đối chiếu backend

Với Elasticsearch/OpenSearch, kiểm tra index và document theo Trace ID bằng API hoặc công cụ quản trị phù hợp. Cần xác định Jaeger lưu một trace thành nhiều span documents; một Trace ID có thể tương ứng nhiều document.

Ví dụ kiểm tra index settings:

```http
GET jaeger-span-*/_settings?filter_path=*.settings.index.refresh_interval,*.settings.index.translog.durability
```

Ví dụ kiểm tra cluster health:

```http
GET _cluster/health
```

Pattern index ở ví dụ phải thay bằng index/alias thực tế. Tránh gửi truy vấn rộng trên production nếu chưa đánh giá tải.

### Bước 5 — Kiểm tra sau restart/failure trong môi trường thử nghiệm

Nếu cần chứng minh durability, dùng môi trường thử nghiệm có thể kiểm soát:

- Ghi trace và chờ acknowledgement.
- Xác nhận translog durability mode.
- Thực hiện kịch bản restart/failure theo quy trình an toàn của lab.
- Kiểm tra trace sau recovery.
- So sánh `request` với `async` trong môi trường cô lập nếu cần hiểu khác biệt.

Không chủ động kill node production để kiểm tra durability. Dùng fault injection hoặc test cluster riêng.

## 12. Chẩn đoán khi backend đã acknowledge nhưng Search chưa thấy

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Sync bulk success nhưng Trace ID chưa thấy ngay | Chưa đến lần refresh | Kiểm tra `index.refresh_interval`, đợi refresh rồi tìm lại |
| Trace xuất hiện sau một khoảng trễ ổn định | Near-real-time refresh | Đo thời gian từ bulk ack đến search visibility |
| Trace không xuất hiện sau nhiều chu kỳ refresh | Sai index/alias, write failure khác, mapping rejection hoặc Query đọc backend khác | Kiểm tra bulk item response, index alias và Query storage |
| OTLP trả success nhưng không có document | Jaeger async writer hoặc pipeline ack sớm | Kiểm tra `write_mode`, batch processor và exporter queue |
| Jaeger log bulk flush error nhưng client không báo lỗi | Async write mode | Chuyển sync và bảo đảm pipeline chờ kết quả |
| Backend trả success nhưng mất dữ liệu sau crash | Translog durability=async hoặc lỗi hạ tầng vượt giả định | Kiểm tra translog settings, replica, disk và recovery |
| Bulk HTTP 200 nhưng một span bị từ chối | Item-level error trong bulk response | Kiểm tra per-item result và poison-pill handling |
| Trace có lúc thấy, lúc không | Replica/refresh/alias hoặc cluster health bất thường | Kiểm tra shard allocation, index state và Query target |
| Trace cũ biến mất | Retention, ILM, rollover hoặc index cleaner | Kiểm tra index lifecycle và thời gian lưu |
| Kafka offset đã commit nhưng trace thiếu | Offset commit trước storage durability | Kiểm tra `message_marking.after`, sync writer và wait_for_result |

### Quy trình khoanh vùng

1. **Kiểm tra receiver:** request đã đến Jaeger chưa và response code là gì?
2. **Kiểm tra writer:** Jaeger đang dùng async hay sync?
3. **Kiểm tra pipeline:** có batch processor hoặc exporter queue acknowledge sớm không?
4. **Kiểm tra bulk:** request có thành công và từng item có được chấp nhận không?
5. **Kiểm tra translog:** backend đang dùng request hay async durability?
6. **Kiểm tra refresh:** document đã searchable chưa?
7. **Kiểm tra Query:** Query đọc đúng cluster, index và alias không?
8. **Kiểm tra retention:** document có bị xóa hoặc nằm ngoài cửa sổ tìm kiếm không?

Mỗi bước nên có một bằng chứng cụ thể: response, log, metric, setting hoặc kết quả truy vấn. Không kết luận “storage mất dữ liệu” chỉ từ một lần UI search rỗng.

## 13. Đo độ trễ giữa write acknowledgement và search visibility

Có thể đo hai mốc bằng trace test có Trace ID biết trước:

- `t_ack`: thời điểm Jaeger/OTLP báo write thành công trong sync path.
- `t_visible`: thời điểm Query lần đầu tìm thấy trace.

Độ trễ visibility:

```text
search_visibility_delay = t_visible - t_ack
```

Đo nhiều lần trong điều kiện tải khác nhau. Ghi thêm refresh interval, index đang active hay idle, cluster health và search load. Không coi một lần đo đơn lẻ là đặc tính cố định của backend.

Các metric nên theo dõi:

- Jaeger storage exporter write errors.
- Bulk request latency và item-level failures.
- Queue size, queue utilization và retry count.
- Elasticsearch/OpenSearch indexing latency, refresh time và rejected writes.
- Cluster health, shard allocation, disk watermarks và thread pool rejections.
- Thời gian từ receiver acknowledgement đến lần Query đầu tiên tìm thấy trace.

Nếu search visibility delay tăng nhưng write errors không tăng, kiểm tra refresh và indexing pressure. Nếu write errors tăng hoặc exporter queue bị dồn, điều tra storage capacity và pipeline back-pressure.

## 14. Tuning mà không đánh đổi durability một cách vô ý

### Refresh interval

Tăng `index.refresh_interval` có thể cải thiện indexing throughput vì giảm tần suất refresh, nhưng làm tăng độ trễ trước khi document searchable. Đây là trade-off về visibility và tài nguyên, không phải cách sửa lỗi durability.

Giảm refresh interval có thể làm Search cập nhật nhanh hơn nhưng tăng chi phí segment creation/merge. Không đặt `refresh=true` cho từng bulk write trong hệ thống tracing có throughput cao nếu chưa benchmark.

### Translog durability

Đặt `index.translog.durability: async` có thể giảm fsync overhead, nhưng làm giảm bảo đảm đối với acknowledged writes khi node crash. Chỉ cân nhắc nếu tổ chức chấp nhận rõ rủi ro và có thể phục hồi từ nguồn khác. Với dữ liệu tracing dùng để điều tra incident, hãy đánh giá giá trị của trace bị mất trước khi thay đổi.

### Jaeger write mode

Async Jaeger writer có thể tăng throughput nhưng không truyền bulk flush failure ngược lên pipeline. Sync writer làm rõ kết quả ghi; cần thiết kế queue/retry để xử lý latency và outage.

### Queue và batch

Exporter queue với `wait_for_result: true` cho phép gom nhiều request thành batch mà vẫn giữ caller chờ kết quả. Tuning `min_size`, `max_size`, `flush_timeout`, queue size và số consumer sẽ ảnh hưởng throughput, latency và memory. Queue lớn không tự tạo durability; nó chỉ có ý nghĩa khi acknowledgement và retry được cấu hình đúng.

### Back-pressure

Khi storage chậm, hệ thống nên truyền tín hiệu back-pressure về client hoặc giữ Kafka offset để retry. Nếu mọi lớp đều xác nhận sớm, queue có thể tăng hoặc span bị mất mà ứng dụng không biết. Theo dõi queue saturation và retry để phát hiện sớm.

## 15. Bài thực hành: phân biệt durable và searchable

Mục tiêu: xác nhận hai thời điểm bằng một trace thử nghiệm.

**Bước 1 — Chuẩn bị lab.** Chạy Jaeger v2 với Elasticsearch hoặc OpenSearch riêng, không dùng production. Ghi lại phiên bản backend và Jaeger.

**Bước 2 — Kiểm tra settings.** Xác nhận `index.translog.durability=request` và ghi lại `index.refresh_interval`.

**Bước 3 — Cấu hình Jaeger sync.** Đặt `write_mode: sync`; loại `batch` processor khỏi traces pipeline; nếu dùng exporter queue, đặt `wait_for_result: true`.

**Bước 4 — Gửi trace.** Gửi một trace với service name riêng, attribute test và Trace ID biết trước. Ghi thời điểm OTLP acknowledgement.

**Bước 5 — Search ngay.** Tìm theo Trace ID ngay sau acknowledgement. Nếu chưa thấy, ghi thời điểm và chờ refresh.

**Bước 6 — Search lại.** Lặp truy vấn sau refresh. Ghi thời điểm đầu tiên tìm thấy trace và tính visibility delay.

**Bước 7 — Thử lỗi storage trong lab.** Làm backend từ chối hoặc tạm unavailable theo cách có kiểm soát. Xác nhận sync writer truyền lỗi về pipeline và client nhận response retryable.

**Bước 8 — So sánh async writer.** Chỉ trong lab, chuyển `write_mode` sang `async`, mô phỏng bulk flush failure và quan sát log/metric. Xác nhận vì sao pipeline có thể đã báo success trước khi flush thất bại.

**Bước 9 — Ghi kết quả.** Phân biệt write acknowledgement, translog durability, refresh và search visibility. Không gộp chúng thành một trạng thái “trace đã lưu”.

Kết quả mong đợi: bạn chứng minh được một document có thể durable trước khi searchable, đồng thời nhận diện được trường hợp Jaeger đã acknowledge trước khi storage thực sự lưu dữ liệu.

## 16. Checklist trước khi đưa vào production

- [ ] Đã phân biệt receiver acceptance, backend durability và search visibility.
- [ ] Elasticsearch/OpenSearch dùng `index.translog.durability=request` nếu cần durability theo acknowledgement.
- [ ] Đã kiểm tra primary/replica allocation và cluster health.
- [ ] Jaeger `write_mode` được chọn có chủ đích.
- [ ] Hiểu rủi ro của Jaeger `write_mode: async`.
- [ ] Nếu cần loss-aware ingest, dùng `write_mode: sync`.
- [ ] Không có `batch` processor acknowledge sớm trong pipeline yêu cầu durability.
- [ ] Exporter queue không được bật hoặc có `wait_for_result: true`.
- [ ] Nếu dùng exporter queue batching, `batch.min_size` lớn hơn 0 và giới hạn batch phù hợp.
- [ ] Poison-pill handling có chính sách rõ: fail, drop hoặc dead-letter.
- [ ] Kafka receiver commit offset sau khi pipeline xử lý thành công nếu cần at-least-once.
- [ ] Đã phân biệt Jaeger async writer với backend translog async.
- [ ] Refresh interval phù hợp với yêu cầu search freshness.
- [ ] Không ép refresh mỗi batch trong production khi chưa đánh giá hiệu năng.
- [ ] Có kiểm tra bulk item-level failures và mapping conflicts.
- [ ] Có metric/log cho exporter errors, queue, retries, refresh và cluster health.
- [ ] Đã đo search visibility delay bằng Trace ID thử nghiệm.
- [ ] Retention, rollover, ILM và index cleaner được cấu hình rõ.
- [ ] Có backup/snapshot và quy trình recovery phù hợp.

## Kết luận

Durability và search visibility là hai thuộc tính khác nhau. Với Elasticsearch/OpenSearch, translog durability quyết định khi nào backend có thể acknowledge một write bền vững; refresh quyết định khi nào document xuất hiện trong search. Một bulk request có thể đã durable nhưng chưa searchable trong khoảng thời gian chờ refresh. Ở phía Jaeger, `write_mode: sync` giúp truyền lỗi storage về pipeline, nhưng chỉ có ý nghĩa nếu batch processor và exporter queue không xác nhận sớm. Hãy kiểm tra toàn bộ chuỗi từ OTLP receiver, writer, pipeline, translog đến refresh và Query trước khi kết luận trace bị mất.

## Tài liệu tham khảo

- [Jaeger v2.23 — Data Durability and Delivery Guarantees](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/)
- [Jaeger v2.23 — Elasticsearch Storage and Write Modes](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/)
- [Jaeger v2.23 — OpenSearch Storage](https://www.jaegertracing.io/docs/2.23/storage/opensearch/)
- [Jaeger v2.23 — Configuration: Jaeger Storage Exporter](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Elasticsearch — Translog Settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/translog)
- [OpenSearch — Index Settings: Translog and Refresh](https://docs.opensearch.org/latest/install-and-configure/configuring-opensearch/index-settings/)
- [OpenSearch — Refresh Index API](https://docs.opensearch.org/latest/api-reference/index-apis/refresh/)
- [OpenSearch — Document APIs and Refresh Behavior](https://docs.opensearch.org/latest/api-reference/document-apis/index/)
