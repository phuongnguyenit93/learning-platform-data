# Lỗi tạm thời, lỗi vĩnh viễn và cách xử lý tài liệu không thể lưu

Khi Jaeger ghi trace vào storage, không phải lỗi nào cũng cần xử lý giống nhau. Một cụm Elasticsearch hoặc OpenSearch đang quá tải có thể từ chối tạm thời một bulk request rồi chấp nhận lại sau khi tải giảm. Ngược lại, một span có attribute xung đột với mapping có thể bị từ chối ở mọi lần retry. Retry lỗi thứ nhất giúp bảo toàn dữ liệu; retry vô hạn lỗi thứ hai có thể làm kẹt cả batch hoặc partition Kafka.

Jaeger v2 cần phân biệt lỗi ở cấp kết nối/request với lỗi ở cấp từng document. Với Elasticsearch và OpenSearch, chế độ ghi đồng bộ đọc kết quả từng item trong phản hồi _bulk để nhận diện lỗi tạm thời và tài liệu bị từ chối vĩnh viễn. Sau khi phân loại, operator quyết định giữ lỗi để retry, bỏ tài liệu lỗi có chủ đích hoặc chuyển span bị từ chối sang dead-letter pipeline.

## 1. Phân loại lỗi trước khi chọn hành động

Một lỗi storage có thể xảy ra ở nhiều tầng:

- Kết nối tới backend: DNS, TLS, timeout hoặc node không sẵn sàng.
- Toàn bộ request: backend quá tải, từ chối request hoặc payload vượt giới hạn.
- Từng document trong bulk: mapping conflict, dữ liệu sai kiểu hoặc vi phạm validation.
- Pipeline: queue đầy, retry hết thời gian, processor trả thành công quá sớm hoặc receiver đánh dấu offset không đúng thời điểm.

Không nên chỉ nhìn mã HTTP rồi quyết định drop. Cần xác định lỗi thuộc toàn bộ request hay chỉ một document, lỗi có thể hết khi retry hay phải sửa dữ liệu/cấu hình, và kết quả storage đã được truyền ngược tới receiver chưa.

| Nhóm lỗi | Ví dụ | Đặc điểm | Hành động ban đầu |
| --- | --- | --- | --- |
| Tạm thời ở transport/backend | Timeout, connection reset, node unavailable | Có thể thành công khi backend phục hồi | Retry với backoff |
| Tạm thời do tải | HTTP 429, một số lỗi 5xx như 502/503/504 | Backend đang quá tải hoặc tạm không phục vụ | Giữ batch, retry và tạo backpressure |
| Lỗi xác thực/quyền | HTTP 401 hoặc 403 | Thường không tự hết khi retry | Sửa credentials, role hoặc policy |
| Từ chối document vĩnh viễn | Mapping conflict, parse/validation error trong bulk item | Cùng document sẽ tiếp tục bị từ chối | Sửa dữ liệu/schema hoặc dùng drop/DLQ |
| Từ chối toàn request | HTTP 413 do payload vượt giới hạn | Không có kết quả item để xử lý riêng | Điều chỉnh kích thước batch/giới hạn hoặc sửa document quá lớn |

HTTP 401/403 không nên bị coi là poison span. Đây thường là lỗi cấu hình hoặc quyền truy cập ảnh hưởng toàn backend; drop span sẽ che giấu sự cố vận hành. Tương tự, HTTP 413 ở cấp request không đồng nghĩa một item đã được phân loại là lỗi vĩnh viễn. Hãy kiểm tra kích thước request, giới hạn http.max_content_length và cấu hình bulk trước khi quyết định.

## 2. Lỗi tạm thời: giữ batch và thử lại

Lỗi tạm thời là lỗi có khả năng biến mất khi điều kiện bên ngoài thay đổi. Các ví dụ thường gặp:

- Elasticsearch/OpenSearch trả HTTP 429 vì indexing pressure hoặc thread pool quá tải.
- Một node tạm thời không sẵn sàng hoặc load balancer chuyển request tới node đang khởi động lại.
- Mạng bị gián đoạn, kết nối bị reset hoặc DNS tạm thời không phân giải được.
- Request timeout trong lúc backend vẫn đang xử lý.
- Backend trả lỗi 5xx do sự cố hoặc quá tải tạm thời.

Với lỗi tạm thời, Jaeger nên trả lỗi ghi về pipeline để batch được retry. Không đánh dấu Kafka offset thành công và không drop span chỉ vì backend đang bận. Retry nên có exponential backoff hoặc khoảng chờ tăng dần, có giới hạn tối đa để tránh tạo thêm tải trong lúc backend phục hồi.

Một ví dụ tình huống:

~~~text
Ingester gửi bulk batch
        |
        v
Elasticsearch trả 429
        |
        v
Storage trả lỗi cho pipeline
        |
        v
Exporter retry sau backoff
        |
        +---- Backend phục hồi? ---- Không ----> Retry tiếp
        |
       Có
        |
        v
Bulk ghi thành công
        |
        v
Receiver mới mark/commit offset
~~~

Retry cần giữ nguyên dữ liệu của batch. Với Elasticsearch của Jaeger, span document có _id xác định từ nội dung span. Nếu backend đã ghi một phần batch nhưng acknowledgement bị mất, lần ghi lại cùng span trong cùng index sẽ ghi đè document trước đó thay vì tạo thêm document trùng. Cơ chế idempotent này giúp retry an toàn hơn, nhưng không biến cả pipeline thành giao dịch exactly-once.

## 3. Lỗi vĩnh viễn và poison document

**Poison document** là tài liệu mà backend từ chối lặp lại vì nội dung hoặc schema không hợp lệ. Retry cùng payload mà không sửa nguyên nhân sẽ không làm kết quả thay đổi.

Ví dụ:

- Một span gửi http.response.status_code lúc là số nguyên, lúc lại là object hoặc chuỗi không tương thích với mapping đã tạo.
- Attribute cùng tên được ghi với các kiểu dữ liệu xung đột.
- Giá trị field vi phạm mapping hoặc validation của backend.
- Document chứa cấu trúc mà backend không thể parse.

Trong Elasticsearch/OpenSearch, writer đồng bộ đọc trạng thái từng item trong phản hồi _bulk. Nó có thể tách các item lỗi tạm thời, như 429 hoặc node không sẵn sàng, khỏi các item bị từ chối vĩnh viễn, như lỗi mapping hoặc validation. Lỗi tạm thời làm cả batch trả lỗi để pipeline retry; poison document được xử lý theo chính sách poison_pill_handling.

Không nên gọi mọi HTTP 4xx là poison document. Ví dụ HTTP 413 có thể là lỗi toàn request vì payload vượt http.max_content_length; khi đó backend không trả kết quả riêng cho từng document. Hãy phân biệt lỗi item-level trong một bulk response với lỗi request-level trước khi cấu hình drop.

## 4. Vì sao write_mode: sync cần thiết để phân loại?

Elasticsearch và OpenSearch có hai chế độ ghi span:

| Chế độ | Hành vi | Hệ quả khi backend từ chối |
| --- | --- | --- |
| async (mặc định) | Span được đưa vào buffer phía client và ghi bởi worker nền | Pipeline có thể đã nhận thành công trước khi bulk thất bại; lỗi chỉ được log/đếm |
| sync | Mỗi batch được ghi bằng request _bulk đồng bộ | Storage đợi phản hồi, phân tích từng item và trả lỗi nếu có span không được lưu |

Thuộc tính poison_pill_handling chỉ có tác dụng ở chế độ sync. Trong async, tài liệu bị backend từ chối được ghi log bởi bulk buffer nhưng không được retry hay chuyển thành lỗi ngược về receiver.

Ví dụ cấu hình backend:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls:
            - https://elasticsearch:9200
          write_mode: sync
          poison_pill_handling: fail
          bulk_processing:
            max_bytes: 5000000
~~~

Đối với OpenSearch, dùng component opensearch và cấu hình tương ứng của phiên bản Jaeger đang chạy. Cấu hình sync chỉ bảo đảm storage trả kết quả thật nếu index giữ index.translog.durability: request. Nếu index đặt durability async, backend có thể xác nhận trước khi translog được đồng bộ xuống đĩa.

Một _bulk response thành công cũng không có nghĩa trace xuất hiện ngay trong search. Elasticsearch/OpenSearch có refresh interval; mặc định thường khoảng một giây. Durability và search visibility là hai khái niệm khác nhau.

## 5. Ba cách xử lý poison document

Với Elasticsearch/OpenSearch ở chế độ sync, có ba cách đưa ra quyết định vận hành:

| Cách xử lý | Cấu hình/cách chọn | Kết quả |
| --- | --- | --- |
| Giữ lỗi (fail) | poison_pill_handling: fail | Batch trả lỗi và được retry; partition có thể bị chặn cho tới khi sửa document hoặc mapping |
| Bỏ có chủ đích (drop) | poison_pill_handling: drop | Document bị từ chối được log/đếm và loại khỏi batch; batch có thể hoàn tất |
| Dead-letter | Đặt jaeger_storage_exporter dưới connectors và nối output sang pipeline riêng | Span bị storage từ chối được chuyển tới sink để điều tra hoặc xử lý lại |

fail là mặc định và phù hợp khi không được phép bỏ bất kỳ span nào, đồng thời có người theo dõi partition bị kẹt và xử lý poison document kịp thời. drop phù hợp khi một số ít span malformed có thể bị loại theo chính sách được chấp nhận và hệ thống cần tiếp tục ingest. Dead-letter phù hợp khi cần giữ lại span bị từ chối mà vẫn cho luồng chính tiếp tục.

Không có một lựa chọn tốt cho mọi hệ thống. Hãy dựa trên yêu cầu lưu giữ, mức độ nhạy cảm của dữ liệu trace, khả năng sửa lỗi và thời gian có thể chấp nhận cho một partition bị chặn.

## 6. Giữ lại bằng fail và xử lý nguyên nhân

Khi dùng poison_pill_handling: fail, storage trả lỗi cho batch nếu có document bị từ chối vĩnh viễn. Với Kafka ingester, record chứa document đó chưa được mark/commit nên partition giữ nguyên vị trí và có thể bị pause. Các record phía sau trên cùng partition không thể vượt qua poison record.

Chính sách này tránh tự động bỏ dữ liệu, nhưng cần quy trình vận hành:

1. Ghi nhận topic, partition, offset và trace/span ID của document lỗi.
2. Đọc reason từ log hoặc lỗi bulk item.
3. Xác định lỗi nằm ở dữ liệu span hay mapping/template.
4. Sửa instrumentation hoặc schema/mapping theo kế hoạch có kiểm soát.
5. Xác nhận document có thể ghi được sau khi sửa.
6. Cho consumer retry lại record và theo dõi lag giảm.

Nếu lỗi do mapping, không xóa index production để “thử lại”. Xác định field và kiểu dữ liệu xung đột, kiểm tra template, sau đó lập kế hoạch reindex hoặc migration khi cần. Nếu lỗi nằm trong một span, cần tìm nguồn instrumentation tạo attribute sai và quyết định cách xử lý record đã bị kẹt.

fail có thể làm kẹt partition vô thời hạn nếu không có người hoặc automation xử lý poison document. Không dùng chính sách này trong môi trường unattended mà không có cảnh báo và runbook.

## 7. Bỏ document lỗi với drop

Khi poison_pill_handling: drop, writer đồng bộ loại các document bị backend từ chối vĩnh viễn, ghi log/metric và cho batch hoàn tất nếu không còn lỗi tạm thời. Nếu cùng batch có cả poison document và lỗi tạm thời, lỗi tạm thời vẫn làm batch thất bại để retry; document poison có thể được nhận diện lại ở lần retry sau.

Ví dụ:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls:
            - https://elasticsearch:9200
          write_mode: sync
          poison_pill_handling: drop
~~~

Trong cấu hình này, một lỗi mapping item-level được drop theo chính sách; HTTP 429 hoặc node unavailable vẫn làm batch trả lỗi để retry. drop không phải là cách xử lý lỗi backend đang down và không nên dùng để che giấu 401/403, 5xx hoặc lỗi kết nối.

Đổi lại, span bị drop không thể tìm trong Jaeger. Cần ghi nhận số lượng và reason, cảnh báo khi tỷ lệ tăng bất thường, đồng thời giữ đủ thông tin để tìm nguồn phát sinh dữ liệu lỗi. Một đợt tăng đột biến có thể báo hiệu deployment vừa thay đổi schema hoặc một instrumentation library bắt đầu phát kiểu attribute khác.

## 8. Dead-letter pipeline để giữ span bị từ chối

Dead-letter pipeline (DLQ) đưa các span bị storage từ chối vĩnh viễn sang một luồng riêng. Sink có thể là Kafka topic riêng, file hoặc OTLP endpoint khác. Operator có thể lưu payload, phân tích reason, sửa dữ liệu hoặc phát lại sau khi mapping đã được điều chỉnh.

Trong Jaeger v2.23, jaeger_storage_exporter có thể hoạt động như một traces-to-traces connector nếu được khai báo dưới connectors thay vì exporters. Connector ghi batch vào storage như exporter bình thường, đồng thời phát lại những span bị backend từ chối terminally sang output pipeline.

Ví dụ rút gọn với Kafka làm dead-letter sink:

~~~yaml
service:
  pipelines:
    traces:
      receivers: [kafka]
      processors: []
      exporters: [jaeger_storage_exporter]

    traces/dead_letter:
      receivers: [jaeger_storage_exporter]
      exporters: [kafka/dead_letter]

connectors:
  jaeger_storage_exporter:
    trace_storage: primary
    retry_on_failure:
      enabled: true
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

exporters:
  kafka/dead_letter:
    brokers: [kafka:9092]
    traces:
      topic: jaeger-spans-dead-letter
    sending_queue:
      enabled: false
    producer:
      max_message_bytes: 8388608

extensions:
  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls: [https://elasticsearch:9200]
          write_mode: sync
          poison_pill_handling: fail
~~~

Đây là các phần cấu hình chính để minh họa topology, không phải file production hoàn chỉnh. Cần ghép receiver Kafka, broker auth/TLS, storage credentials và endpoint thật vào cấu hình triển khai. jaeger_storage_exporter được khai báo trong connectors để có output pipeline cho các span bị từ chối; storage giữ poison_pill_handling: fail để connector nhận được rejection reason.

Có một số điều kiện quan trọng:

- DLQ exporter phải ghi đồng bộ. sending_queue của sink cần tắt; nếu chỉ enqueue rồi trả thành công, connector có thể xác nhận batch trước khi DLQ thực sự giữ span.
- Nếu dùng Kafka, producer.max_message_bytes và broker message.max.bytes phải đủ chứa các span lỗi của cả batch được gửi thành một record.
- Sink cần từ chối toàn bộ request nếu không lưu được. Một OTLP HTTP endpoint trả partial success nhưng vẫn báo request thành công có thể làm span bị mất âm thầm.
- Retry của sink phải bao phủ outage ngắn. Khi sink không thể nhận span, connector cần trả lỗi để batch được thử lại.

Dead-letter connector cho các rejection dạng per-item hiện áp dụng với Elasticsearch và OpenSearch ở chế độ sync. Với backend khác, connector vẫn ghi storage như exporter nhưng không có rejected-span payload để phát ra DLQ theo cơ chế này.

## 9. Reason của span trong dead-letter

Span được chuyển vào DLQ là bản sao của span gốc và có thêm attribute:

jaeger.storage.rejection_reason

Attribute này chứa lý do backend từ chối tài liệu, ví dụ mapping hoặc validation error. Có thể dùng nó để nhóm lỗi theo loại, xác định field cần sửa và ưu tiên xử lý.

Không nên coi DLQ là nơi lưu vĩnh viễn không giới hạn. Cần đặt retention, giới hạn kích thước, phân quyền truy cập và cảnh báo theo số span bị chuyển vào. Trace có thể chứa thông tin nhạy cảm; DLQ cần áp dụng chính sách bảo vệ tương đương trace storage.

Một quy trình replay an toàn:

1. Lấy một mẫu span từ DLQ và đọc jaeger.storage.rejection_reason.
2. Xác định field gây lỗi và nguồn instrumentation.
3. Sửa dữ liệu hoặc mapping trong môi trường thử nghiệm.
4. Xác nhận span đã sửa có thể ghi vào storage.
5. Chọn một tập nhỏ từ DLQ để phát lại.
6. Kiểm tra trace ID/span ID, tránh phát lại hàng loạt trước khi xác minh.
7. Ghi nhận span đã xử lý và chính sách xóa/giữ bản DLQ gốc.

Nếu replay nguyên payload cũ mà không sửa nguyên nhân, backend sẽ từ chối lại. Nếu mapping được sửa, cần cân nhắc tác động tới dữ liệu lịch sử và khả năng tương thích của query.

## 10. Lỗi toàn request: oversized bulk và giới hạn kích thước

Không phải mọi lỗi permanent đều xuất hiện dưới dạng một bulk item. Ví dụ, nếu một document hoặc toàn batch vượt http.max_content_length, Elasticsearch có thể trả HTTP 413 cho toàn request. Khi request bị từ chối ở cấp này, writer không nhận được kết quả từng item để áp dụng poison_pill_handling.

Trong trường hợp đó:

- Kiểm tra kích thước batch và kích thước document lớn nhất.
- Giảm bulk_processing.max_bytes để chia batch thành các request nhỏ hơn.
- Nếu một document riêng lẻ vượt giới hạn, sửa hoặc loại document đó theo chính sách dữ liệu.
- Chỉ tăng http.max_content_length khi có lý do và đã đánh giá bộ nhớ, mạng, proxy và giới hạn của toàn cụm.

bulk_processing.max_bytes là giới hạn kích thước request bulk của Jaeger. Trong sync mode, batch lớn hơn giới hạn này được chia thành nhiều _bulk request. Tăng giới hạn không sửa được một document malformed hoặc field xung đột mapping.

## 11. Dữ liệu không thể serialize trước khi gửi storage

Một trường hợp khác với backend rejection là document không thể JSON-encode. Ví dụ span attribute chứa giá trị số không hữu hạn như NaN hoặc infinity. Elasticsearch writer có thể log và bỏ qua span này trước khi gửi request; khi đó backend không trả lỗi bulk item, nên poison_pill_handling và DLQ không nhận được span theo luồng rejection thông thường.

Đây là lỗi chất lượng telemetry ở phía nguồn. Hãy:

- Kiểm tra instrumentation và kiểu dữ liệu của attribute.
- Chỉ phát giá trị tuân thủ kiểu dữ liệu mà OTLP và JSON có thể biểu diễn.
- Chuẩn hóa hoặc loại giá trị không hợp lệ trước khi export.
- Theo dõi log/metric của writer để nhận diện trường hợp bị skip.

Không dùng drop để xử lý lỗi serialize; document chưa tới backend để writer phân loại. Nếu cần lưu payload thô cho điều tra, hãy xây dựng kiểm tra/validation trước storage exporter hoặc một pipeline kiểm soát riêng.

## 12. Direct OTLP ingest và Kafka ingester xử lý retry khác nhau

Lỗi storage chỉ có thể được retry nếu nó được truyền về nơi có khả năng giữ lại dữ liệu.

| Đường ingest | Ai giữ dữ liệu khi storage lỗi? | Cách retry |
| --- | --- | --- |
| Ứng dụng → OTLP → Jaeger | SDK/agent phía client giữ batch trong buffer | Jaeger trả gRPC Unavailable hoặc HTTP 503; client retry theo retry budget của nó |
| Collector → Kafka → Ingester → Storage | Kafka giữ record cho tới khi offset tiến | Ingester giữ offset, retry exporter hoặc đọc lại record sau rebalance |

Với direct OTLP ingest, Jaeger v2.23 khuyến nghị exporter không tự retry dài hạn thay client. Storage trả lỗi đồng bộ, pipeline chờ kết quả, rồi receiver phản hồi lỗi retryable để SDK/agent tự backoff và gửi lại. Nếu backend Elasticsearch/OpenSearch có poison document, cần drop hoặc dead-letter để client không bị buộc retry một span không thể lưu.

Với Kafka ingester, cần:

- Kafka receiver dùng message_marking.after: true để chỉ mark offset sau khi pipeline hoàn tất.
- on_error: false để không bỏ qua record có lỗi.
- Exporter retry lỗi tạm thời với max_elapsed_time: 0 nếu muốn retry không hết hạn.
- Exporter queue dùng wait_for_result: true và block_on_overflow: true.
- Không dùng batch processor fire-and-forget trong traces pipeline.
- Storage dùng chế độ sync nếu cần lỗi bulk được truyền về pipeline.

Nếu thiếu một trong các điều kiện này, storage có thể báo lỗi nhưng receiver vẫn đã xác nhận record, hoặc pipeline có thể trả thành công trước khi storage ghi xong.

## 13. Cấu hình retry theo loại lỗi

Một retry policy tốt cần cân bằng giữa độ bền và khả năng phục hồi:

| Tình huống | Retry? | Ghi chú |
| --- | --- | --- |
| HTTP 429 | Có | Giảm tốc độ, backoff và để backend phục hồi |
| HTTP 502/503/504 | Có | Lỗi tạm thời ở gateway/backend |
| Connection reset/timeout | Có | Có thể backend đã ghi nhưng acknowledgement bị mất; cần idempotent write |
| HTTP 401/403 | Không retry vô hạn như lỗi dữ liệu | Sửa credentials/role; cảnh báo operator |
| Mapping conflict ở bulk item | Không lặp cùng payload vô hạn | Sửa schema, fail có giám sát, drop hoặc DLQ |
| HTTP 413 toàn request | Không lặp cùng kích thước request | Chia batch hoặc điều chỉnh giới hạn |
| Lỗi JSON serialization | Không retry cùng giá trị | Sửa instrumentation/attribute trước export |

Jaeger storage exporter không tự bật retry cho mọi topology. Với Kafka ingester, cấu hình retry không hết hạn giúp partition không bỏ record khi backend tạm thời lỗi. Với direct OTLP, retry chủ yếu thuộc SDK/agent; một retry dài ở Collector có thể giữ request mở trong lúc client đã có cơ chế retry.

## 14. Quan sát và cảnh báo

Để phân biệt backend quá tải với poison document, cần quan sát cả log lẫn metric:

- Tỷ lệ HTTP 429, 5xx, timeout và connection errors từ storage.
- Số lần retry và thời gian batch nằm trong retry.
- Bulk item rejection theo status/reason.
- Queue occupancy, queue overflow và thời gian chờ.
- Kafka consumer lag theo partition.
- Số span bị drop do poison handling.
- Số span được chuyển vào dead-letter pipeline.

Jaeger dead-letter connector xuất metric jaeger_storage_exporter_dead_letter_spans. Metric tăng đều có thể chỉ ra một lượng nhỏ span malformed; tăng đột biến có thể cho thấy mapping/template vừa thay đổi và từ chối cả một nhóm dữ liệu.

Với Kafka, theo dõi consumer group lag trực tiếp từ broker. Một partition bị pause do record lỗi có thể không còn phát metric lag của receiver; series biến mất không có nghĩa lag đã bằng zero.

Đặt cảnh báo cho:

1. Storage 429/5xx tăng kéo dài.
2. Exporter retry vượt ngưỡng thời gian bình thường.
3. Kafka lag tăng liên tục hoặc partition không tiến offset.
4. Dead-letter span tăng đột ngột.
5. Poison drop xuất hiện ngoài ngưỡng chấp nhận.
6. Queue exporter gần đầy hoặc thường xuyên block.

Log nên có đủ backend, index, HTTP status, trace ID/span ID khi có thể và rejection reason. Không ghi toàn bộ attribute nhạy cảm của span vào log; chỉ giữ thông tin cần để điều tra.

## 15. Quy trình chẩn đoán một span không xuất hiện trong Jaeger

Đi từ nguồn tới storage thay vì bắt đầu bằng việc reset Kafka offset:

1. Xác nhận ứng dụng đã tạo span và exporter gửi OTLP thành công.
2. Xác nhận Collector/Jaeger receiver nhận span.
3. Kiểm tra sampling và processor có loại span không.
4. Xác nhận storage exporter đang dùng write_mode: sync nếu cần nhận lỗi backend.
5. Kiểm tra pipeline có batch processor hoặc exporter queue không chờ kết quả.
6. Đọc log bulk để phân biệt request-level failure và per-item rejection.
7. Nếu là transient, kiểm tra retry/backoff, queue và backend health.
8. Nếu là terminal rejection, kiểm tra poison_pill_handling, DLQ và mapping.
9. Nếu là HTTP 413, kiểm tra batch size và giới hạn payload.
10. Nếu document bị serialize lỗi, sửa nguồn attribute và xác minh lại.
11. Với Kafka, kiểm tra topic, partition, offset, consumer group lag và thời điểm mark/commit.
12. Sau khi sửa, phát lại một mẫu nhỏ và xác nhận tìm được trace theo trace ID.

Tránh xóa index, reset offset về phía trước hoặc bật drop toàn bộ khi chưa biết lỗi nằm ở đâu. Những thao tác này có thể biến một lỗi tạm thời thành mất dữ liệu không thể khôi phục.

## 16. Bài thực hành

Triển khai Jaeger v2 với Kafka ingester và Elasticsearch ở môi trường lab. Chuẩn bị các tình huống có thể tái tạo:

1. Tạm dừng Elasticsearch hoặc chặn kết nối từ ingester để tạo timeout.
2. Tạo tải ghi đủ cao để backend trả HTTP 429.
3. Gửi span có attribute gây mapping conflict.
4. Gửi document/batch vượt giới hạn request để quan sát HTTP 413.
5. Tạo attribute có giá trị NaN để quan sát lỗi serialization trước storage.

Với từng tình huống:

- Ghi lại status code và xác định lỗi ở cấp request hay item.
- Xác nhận pipeline có nhận lỗi storage hay đã trả thành công sớm.
- Quan sát Kafka offset, consumer lag và số lần retry.
- Thử poison_pill_handling: fail để thấy partition giữ record bị lỗi.
- Thử drop trong môi trường lab và xác nhận batch tiếp tục sau khi span lỗi bị ghi log.
- Cấu hình dead-letter connector, xác nhận span bị từ chối xuất hiện trong topic riêng cùng jaeger.storage.rejection_reason.
- Khôi phục backend, xác nhận lỗi tạm thời được retry và trace hợp lệ xuất hiện trong Jaeger.

Người học hoàn thành khi phân biệt được lỗi tạm thời, lỗi xác thực, poison document, lỗi toàn request và lỗi serialization; giải thích được giới hạn của fail/drop; cấu hình được DLQ; và chứng minh được retry chỉ tiến offset sau khi dữ liệu hợp lệ đã được lưu hoặc span lỗi đã được chuyển sang nơi giữ riêng.

## 17. Tài liệu tham khảo

- [Jaeger v2.23 – Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/): storage acknowledgement, pipeline blocking, direct OTLP, Kafka ingester và dead-letter pipeline.
- [Jaeger v2.23 – Elasticsearch](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/): sync/async write, phân loại transient failure, poison pills, idempotent writes và HTTP 413.
- [Jaeger v2.23 – OpenSearch](https://www.jaegertracing.io/docs/2.23/storage/opensearch/): cấu hình backend OpenSearch và chế độ ghi đồng bộ.
- [Jaeger v2.23 – Kafka](https://www.jaegertracing.io/docs/2.23/storage/kafka/): Kafka receiver, consumer group, offset, retry và sizing.
- [Jaeger v2.23 – Sync Kafka Ingester Example](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-kafka-ingester-sync.yaml): cấu hình tham chiếu cho storage sync và at-least-once.
- [Jaeger v2.23 – Dead-letter Kafka Ingester Example](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-kafka-ingester-dead-letter.yaml): cấu hình connector và dead-letter pipeline.
