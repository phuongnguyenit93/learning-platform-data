# Dùng metric, log, debug exporter và dữ liệu sinh thử để tìm chặng hỏng

Khi trace không xuất hiện trong Jaeger, nguyên nhân có thể nằm ở ứng dụng, OTLP receiver, processor, exporter queue, storage backend hoặc Query service. Chỉ nhìn Jaeger UI không đủ để xác định trace đã mất ở đâu. Cách chẩn đoán đáng tin cậy là theo dõi cùng một dữ liệu qua từng ranh giới của pipeline, kết hợp metric nội bộ, log có ngữ cảnh, debug exporter và một trace sinh thử có định danh đã biết.

Jaeger v2 dựa trên kiến trúc OpenTelemetry Collector. Vì vậy, cần điều tra cả trạng thái của tiến trình Collector và hành vi của các component receiver, processor, exporter cùng storage/query. Một synthetic trace giúp kiểm tra đường đi có kiểm soát; metric cho biết xu hướng và số lượng; log giải thích lỗi cụ thể; debug exporter cho thấy dữ liệu thực tế tại một điểm trong pipeline.

## 1. Vẽ đường đi của trace trước khi điều tra

Bắt đầu bằng sơ đồ pipeline đang chạy, không dựa vào cấu hình của môi trường khác. Một luồng điển hình:

~~~text
Ứng dụng / OpenTelemetry SDK
          |
          | OTLP gRPC hoặc HTTP
          v
       Receiver
          |
          v
       Processor
          |
          v
    Exporter queue
          |
          v
    Storage exporter
          |
          v
 Trace storage backend
          |
          v
      Query service
          |
          v
       Jaeger UI
~~~

Một deployment có thể có nhiều receiver, processor, exporter hoặc pipeline. Có thể có Collector trung gian, Kafka, tail sampling, batch processor, authentication gateway hoặc storage proxy. Vẽ đúng các hop thực tế và ghi endpoint, protocol, port, workload cùng chủ sở hữu của từng chặng.

Ở mỗi ranh giới, đặt câu hỏi:

- Dữ liệu có đến component không?
- Component có chấp nhận dữ liệu không?
- Có processor nào lọc hoặc biến đổi dữ liệu không?
- Exporter có đưa dữ liệu vào queue và gửi đi không?
- Backend có xác nhận ghi không?
- Query service có đọc được dữ liệu đã ghi không?

Không nên bắt đầu bằng việc tăng log level toàn hệ thống. Xác định ranh giới nghi vấn trước sẽ giảm lượng dữ liệu debug và giúp khoanh vùng nhanh hơn.

## 2. Dùng metric để tìm chặng đầu tiên có bất thường

Metric nội bộ của Collector/Jaeger cho biết số lượng và trạng thái xử lý ở các component. Tùy phiên bản và distribution, tên metric có thể khác; các tên thường gặp trong OpenTelemetry Collector gồm:

| Nhóm | Metric thường gặp | Ý nghĩa |
|---|---|---|
| Receiver | otelcol_receiver_accepted_spans | Số span receiver chấp nhận |
| Receiver | otelcol_receiver_refused_spans | Số span receiver từ chối |
| Processor | otelcol_processor_accepted_spans | Số span được processor chấp nhận |
| Processor | otelcol_processor_refused_spans | Số span processor từ chối |
| Exporter | otelcol_exporter_sent_spans | Số span exporter gửi thành công |
| Exporter | otelcol_exporter_send_failed_spans | Số span gửi thất bại |
| Queue | otelcol_exporter_queue_size | Số phần tử đang chờ trong queue |
| Queue | otelcol_exporter_queue_capacity | Capacity của queue nếu được expose |

Đây là tên tham khảo, không phải cam kết mọi Jaeger v2 binary đều expose tất cả metric. Một số component không phát metric riêng; metric có thể thay đổi tên, đơn vị hoặc label theo phiên bản. Kiểm tra endpoint metrics thực tế và tài liệu của đúng Collector distribution trước khi viết dashboard hoặc alert.

So sánh tốc độ tăng của counters trong cùng một khoảng thời gian. Ví dụ receiver accepted tăng đều nhưng exporter sent không tăng, đồng thời exporter send failures tăng, là dấu hiệu vấn đề nằm sau receiver. Nếu receiver refused tăng, kiểm tra protocol, authentication, payload, rate limit hoặc trạng thái downstream khiến backpressure truyền ngược.

Không so sánh trực tiếp tổng counter từ các pod khác nhau nếu chưa tính restart và replica. Dùng rate/increase theo từng instance, rồi tổng hợp theo pipeline/component phù hợp.

## 3. Đọc metric theo từng chặng

Một số mẫu diễn giải:

| Quan sát | Chặng cần nghi ngờ | Bước tiếp theo |
|---|---|---|
| Không có receiver accepted | Ứng dụng, routing hoặc receiver | Kiểm tra endpoint, protocol, TLS/auth và client export |
| Receiver refused tăng | Receiver hoặc backpressure từ downstream | Đọc receiver logs, request errors và downstream health |
| Receiver accepted tăng, processor refused tăng | Processor/filter | Kiểm tra sampling, filter, transform và memory limiter |
| Processor accepted tăng, exporter sent đứng yên | Queue/exporter | Kiểm tra queue, consumer, retry và backend |
| Exporter send failures tăng | Storage/network/auth | Đọc exporter error logs và kiểm tra backend |
| Queue size tăng liên tục | Worker không theo kịp ingest | Kiểm tra backend latency, consumer throughput và capacity |
| Exporter sent tăng, Query không tìm thấy | Storage visibility hoặc Query | Get-by-ID, search filters, index/alias, tenant và retention |
| Synthetic trace qua được nhưng trace ứng dụng thiếu | SDK/instrumentation/propagation/sampling | Kiểm tra app exporter, context propagation và sampling |

Metric chỉ cho thấy vị trí cần điều tra, không tự giải thích nguyên nhân. Ví dụ exporter send failures có thể do timeout, TLS, HTTP 401/403, mapping conflict hoặc backend quá tải. Cần ghép metric với log cùng thời điểm.

## 4. Dùng log có cấu trúc để hiểu lỗi cụ thể

Log nên giúp xác định component, thao tác, endpoint và loại lỗi. Khi điều tra, lọc theo:

- Timestamp và pod/instance.
- Tên component: receiver, processor, exporter hoặc extension.
- Pipeline và exporter name.
- Trace ID hoặc request ID nếu log có ghi.
- Error type, status code và retry attempt.
- Endpoint/hostname backend, nhưng không ghi credential.
- Thông tin restart, shutdown và queue recovery.

Ví dụ các nhóm lỗi cần nhận diện:

| Log hoặc lỗi | Ý nghĩa có thể | Kiểm tra |
|---|---|---|
| Connection refused | Đích không lắng nghe hoặc sai port | Service endpoints, listener và targetPort |
| Deadline exceeded/timeout | Backend hoặc network chậm | Latency, firewall, deadline và capacity |
| Unauthenticated/401 | Credential hoặc token không hợp lệ | Secret, token expiry, audience và auth config |
| Permission denied/403 | Principal thiếu quyền | Backend role, index permission hoặc ACL |
| TLS handshake/x509 | CA, SAN, hostname hoặc certificate sai | Trust bundle và certificate chain |
| Queue full | Exporter không nhận thêm dữ liệu | Worker throughput, backend và queue capacity |
| Mapping/parsing error | Document hoặc field không tương thích | Backend mapping và span attributes |
| Component not found/unknown type | Distribution thiếu component hoặc sai type | Build manifest và component registry |

Không coi mọi lỗi export là lỗi mạng. Một HTTP 403 cho thấy request đã đến được backend nhưng authorization không cho phép thao tác. Một lỗi mapping thường cần sửa schema hoặc dữ liệu; retry vô hạn không giải quyết được.

## 5. Bật debug exporter tại đúng điểm cần quan sát

Debug exporter có thể in dữ liệu telemetry mà pipeline nhận được tại vị trí nó được nối vào. Đây là cách kiểm tra trực tiếp span đã qua receiver/processor hay chưa và các trường có còn nguyên không.

Trong Collector configuration, debug exporter thường được khai báo trong exporters rồi nối vào traces pipeline như một nhánh bổ sung. Ví dụ khái niệm:

~~~yaml
exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [trace_storage, debug]
~~~

Ví dụ chỉ minh họa vị trí nối exporter. Cú pháp, verbosity options và component type phải được xác minh theo phiên bản OpenTelemetry Collector được đóng gói trong Jaeger v2 distribution. Không giả định mọi binary đều có debug exporter hoặc cùng schema cấu hình.

Khi debug exporter được nối sau batch processor, dữ liệu được in ra phản ánh dữ liệu ở sau processor đó. Nếu cần kiểm tra trước filter hoặc transform, đặt một nhánh quan sát ở vị trí phù hợp trong pipeline thử nghiệm. Một pipeline fan-out có thể gửi cùng span đến cả storage exporter và debug exporter; điều này giúp quan sát nhưng cũng tăng chi phí xử lý.

Debug exporter không thay thế storage exporter. Nó không chứng minh dữ liệu đã được lưu bền vững hoặc Query service có thể đọc lại.

## 6. Đặt debug exporter đúng vị trí

Vị trí nối quyết định bạn đang quan sát dữ liệu ở chặng nào:

~~~text
OTLP receiver
     |
     +----> Debug exporter A (nếu pipeline hỗ trợ nhánh tại đây)
     |
     v
Processor / sampling / transform
     |
     +----> Debug exporter B
     |
     v
Storage exporter
~~~

Nếu debug output có trace nhưng storage không có trace, receiver và phần pipeline trước debug point có thể đang hoạt động; tập trung vào storage exporter, queue, backend và query.

Nếu debug output không có trace nhưng receiver accepted tăng, kiểm tra processor sau receiver, pipeline routing, sampling/filter và vị trí debug exporter. Đừng kết luận receiver làm mất trace chỉ từ một debug exporter đặt ở phía sau processor loại dữ liệu.

Nếu debug exporter chỉ in một phần span, xác định verbosity, batching và giới hạn log output. Không dùng output bị cắt để kết luận span đã mất.

## 7. Bảo vệ dữ liệu khi bật debug

Span có thể chứa URL, user identifier, SQL statement, exception message, request metadata hoặc dữ liệu nghiệp vụ. Debug exporter ở verbosity chi tiết có thể ghi những trường này vào log.

Trước khi bật:

- Dùng staging hoặc một workload canary có dữ liệu tổng hợp.
- Giới hạn thời gian bật debug.
- Chỉ bật ở đúng pipeline/component cần kiểm tra.
- Giới hạn số trace và tốc độ gửi.
- Kiểm tra quyền đọc log và retention của log backend.
- Tránh gửi payload nhạy cảm vào debug logs.
- Tắt debug exporter và thu hồi quyền truy cập tạm sau khi điều tra.

Không bật detailed debug toàn bộ production trong thời gian dài. Log volume có thể tăng mạnh, làm đầy disk hoặc làm chậm pipeline; dữ liệu nhạy cảm cũng có thể bị sao chép sang nơi có quyền truy cập rộng hơn.

## 8. Tạo synthetic trace có định danh đã biết

Synthetic trace là trace thử do người vận hành chủ động tạo ra với trace ID, span ID, service name và attributes đã biết. Nó giúp kiểm tra đường đi mà không phụ thuộc vào traffic ứng dụng thật.

Một fixture hữu ích nên có:

- Một root/server span.
- Một child/client hoặc internal span.
- Trace ID và span ID đã ghi lại.
- Parent span ID rõ ràng.
- Service/resource attributes như service.name.
- Timestamp nằm trong cửa sổ query sẽ dùng.
- Một attribute marker duy nhất, ví dụ test.run_id.
- Status và event nếu cần kiểm tra.
- Một trace ID mới cho mỗi lần chạy để tránh ghi đè hoặc nhầm kết quả.

Không dùng trace ID cố định lặp lại trên storage backend nếu adapter có thể upsert hoặc ghi đè theo ID. Tạo ID mới cho mỗi run, đồng thời ghi fixture manifest ở nơi phù hợp để có thể truy vấn lại.

## 9. Gửi synthetic data qua cùng đường ingest

Synthetic trace chỉ có giá trị nếu đi qua cùng endpoint, protocol, authentication và pipeline với workload cần kiểm tra. Nếu gửi trực tiếp đến storage hoặc một Collector khác, nó không kiểm chứng được Jaeger receiver và routing thực tế.

Một số cách tạo dữ liệu:

- Dùng OpenTelemetry SDK nhỏ để tạo spans và export qua OTLP.
- Dùng telemetry generator tương thích với Collector/OTLP.
- Dùng test application đã instrument và gắn marker attribute.
- Gửi fixture OTLP từ công cụ kiểm thử có hỗ trợ đúng protocol.

Với công cụ generator, chạy lệnh trợ giúp của đúng phiên bản để xác nhận tên flag, endpoint, protocol và TLS options. Không sao chép một câu lệnh từ phiên bản khác rồi coi lỗi CLI là lỗi Jaeger.

Đảm bảo test dùng đúng OTLP gRPC hoặc HTTP endpoint như ứng dụng thật, đúng TLS/auth và đúng namespace/network path. Ghi lại thời điểm gửi, trace ID, số span và response của client.

## 10. Dùng synthetic trace để kiểm tra từng ranh giới

Sau khi gửi fixture, xác minh lần lượt:

1. Client export trả kết quả phù hợp.
2. Receiver accepted counter tăng tương ứng.
3. Receiver logs không có refused/error.
4. Debug exporter ở điểm sau receiver hiển thị trace ID.
5. Debug exporter sau processor vẫn hiển thị các span mong đợi.
6. Exporter queue nhận phần tử và worker xử lý.
7. Exporter sent tăng, send failures không tăng bất thường.
8. Storage backend xác nhận ghi.
9. Query service lấy được trace theo ID.
10. Search theo service/time/marker attribute tìm thấy trace nếu attribute được index.

Mỗi bước kiểm tra một ranh giới. Nếu bước 4 có trace nhưng bước 5 không có, vấn đề nằm ở processor hoặc routing giữa hai điểm. Nếu bước 7 thành công nhưng bước 9 thất bại, kiểm tra storage visibility và Query service thay vì sửa SDK.

Các counters không nhất thiết tăng đúng bằng số span gửi vì batching, retries, sampling và metric unit có thể khác. So sánh theo cùng khoảng thời gian và semantics của metric.

## 11. Phân biệt lỗi ingest với lỗi query

Một ứng dụng có thể export thành công nhưng người vận hành không tìm thấy trace trong UI. Cần tách hai câu hỏi:

- Ingest path: receiver đã nhận, pipeline đã xử lý và storage exporter đã ghi chưa?
- Query path: Query service đang đọc đúng backend, tenant, index pattern và time range chưa?

Dùng trace ID fixture để gọi thao tác get-by-ID trước. Nếu get-by-ID thành công nhưng search không tìm thấy, điều tra time range, service metadata, index mapping, alias và attribute indexability.

Nếu get-by-ID cũng không thành công, kiểm tra storage write logs, exporter result, refresh/indexing delay, retention và tenant context. Trace mới có thể cần một khoảng thời gian trước khi searchable; hãy phân biệt write acknowledgment với search visibility.

## 12. Đọc log và metric của storage backend

Khi exporter đã gửi request nhưng trace không được lưu, backend có thể từ chối ở cấp request hoặc từng item trong bulk request.

Đối với OpenSearch/Elasticsearch, kiểm tra:

- Authentication và authorization response.
- Bulk request errors theo từng item.
- Mapping conflict hoặc field type mismatch.
- Index/alias không tồn tại hoặc không có quyền.
- Cluster health, shard allocation và disk watermark.
- Rejected requests, thread pool queue và heap pressure.
- Refresh interval và search visibility.
- Lifecycle policy có xóa index quá sớm không.

Với backend khác, tìm metric/log tương đương về write rejection, transaction failure, quota, throttling và read visibility. Một response bulk HTTP thành công không nhất thiết có nghĩa mọi item đều được ghi thành công; cần xem item-level results nếu adapter/backend expose.

## 13. Kiểm tra queue, retry và backpressure

Queue tăng dần thường cho thấy tốc độ ingest vượt tốc độ exporter worker gửi đến backend. Khi điều tra:

- Queue size và capacity.
- Số consumer/worker hoạt động.
- Export duration và backend latency.
- Retry count và retry exhaustion.
- Enqueue failure hoặc queue-full events.
- Process memory/disk nếu queue persistent.
- Kafka consumer lag nếu Kafka nằm trong pipeline.

Nếu queue chỉ nằm trong memory, restart có thể làm mất phần tử chưa được xử lý. Persistent queue có thể khôi phục backlog nếu storage extension và volume hoạt động đúng, nhưng vẫn cần kiểm tra disk, checkpoint và recovery logs.

Không tăng queue capacity vô hạn. Nếu backend không đủ throughput, queue lớn chỉ trì hoãn sự cố và có thể làm cạn RAM/disk. Hãy xác định bottleneck backend hoặc giảm ingest có kiểm soát.

## 14. Kiểm tra sampling và processor

Processor có thể drop hoặc biến đổi dữ liệu theo cấu hình. Khi synthetic trace không xuất hiện sau một processor:

- Kiểm tra filter conditions và attribute keys.
- Xác nhận resource attributes có đúng tên và kiểu.
- Kiểm tra sampling decision và thứ tự processor.
- Xác nhận batch processor không giữ dữ liệu chờ flush.
- Kiểm tra memory limiter và refused telemetry.
- Xác nhận pipeline connector/receiver/exporter được nối đúng.
- So sánh debug output trước và sau processor nếu có thể.

Tail sampling có thể cần thời gian chờ đủ span của trace trước khi quyết định giữ hoặc loại. Nếu kiểm tra ngay sau khi gửi root span, trace có thể chưa được export. Chờ decision wait/flush window phù hợp trước khi kết luận dữ liệu mất.

Nếu filter dựa trên service.name nhưng Resource attribute thiếu hoặc sai scope, trace có thể bị loại ngoài dự kiến. Dùng synthetic fixture có resource và span attributes rõ ràng để tách lỗi cấu hình khỏi lỗi instrumentation.

## 15. Kiểm tra ứng dụng và context propagation

Nếu synthetic trace đi hết pipeline nhưng trace thật bị thiếu hoặc tách thành nhiều trace, nguyên nhân có thể ở ứng dụng:

- SDK exporter chưa được cấu hình hoặc không flush khi shutdown.
- Sampling ở SDK loại trace trước khi gửi.
- Parent context không được inject/extract qua HTTP, gRPC hoặc messaging.
- Service dùng tracer provider khác hoặc instrumentation không tạo span.
- Batch processor của SDK chưa flush khi process thoát.
- OTLP endpoint hoặc TLS/auth của một số service sai.
- Resource attributes hoặc service.name không nhất quán.

So sánh cùng một request trong log ứng dụng và trace. Nếu log có trace ID nhưng Jaeger không tìm thấy, dùng ID đó kiểm tra get-by-ID và đối chiếu SDK exporter metrics. Nếu trace ID thay đổi giữa các service, kiểm tra propagation headers và context extraction.

## 16. Một cây quyết định chẩn đoán ngắn

~~~text
Synthetic trace có được gửi?
          |
       Không
          |
   Kiểm tra client/SDK,
   endpoint và auth

Có gửi được
          |
Receiver accepted tăng?
      /         \
    Không       Có
     |           |
Receiver logs   Debug output sau processor?
protocol/auth      /          \
                 Không        Có
                  |            |
             Processor/      Exporter sent?
             routing         /        \
                            Không      Có
                             |          |
                         Queue/export  Query get-by-ID?
                         logs           /       \
                                      Không      Có
                                       |          |
                                    Storage    Search filter,
                                    write      visibility và UI
                                    backend
~~~

Cây này là cách khoanh vùng, không thay thế kiểm tra từng component. Một pipeline có nhiều nhánh hoặc queue có thể khiến ranh giới không hoàn toàn tuyến tính; dùng sơ đồ thực tế của deployment để điều chỉnh.

## 17. Runbook điều tra với một trace ID

Một runbook thống nhất giúp nhiều người điều tra cùng một cách:

1. Ghi incident ID, timestamp UTC và service bị ảnh hưởng.
2. Lấy trace ID từ log hoặc tạo synthetic trace mới.
3. Xác định endpoint/protocol và pipeline mà trace đi qua.
4. Kiểm tra receiver accepted/refused trong cửa sổ gửi.
5. Đọc receiver logs theo pod và component.
6. Kiểm tra debug output ở điểm sau receiver và processor nếu cần.
7. Đối chiếu exporter queue, retry, sent và failed counters.
8. Kiểm tra backend write result và item-level failures.
9. Gọi Query get-by-ID.
10. Nếu get-by-ID thành công, kiểm tra search filters và UI.
11. Ghi rõ chặng đầu tiên có bằng chứng bất thường.
12. Tắt debug exporter hoặc giảm log level sau khi có đủ bằng chứng.

Ghi trace ID, thời gian, pod, component, metric query và error code vào incident record. Không sao chép toàn bộ span payload hoặc credential vào ticket nếu không cần thiết.

## 18. Các lỗi thường gặp và hướng xử lý

| Triệu chứng | Chặng nghi ngờ | Hành động |
|---|---|---|
| Không có receiver metric | Client/routing/receiver | Kiểm tra endpoint, protocol, DNS, TLS và auth |
| Receiver refused tăng | Receiver/backpressure | Đọc error log, rate limit và downstream status |
| Debug sau receiver có trace nhưng sau processor không có | Processor | Kiểm tra filter, sampling, transform và memory limiter |
| Queue tăng, exporter sent không tăng | Queue/worker/backend | Kiểm tra worker, retry và storage latency |
| Exporter send failures tăng | Exporter/backend | Phân loại timeout, 401/403, TLS, mapping |
| Exporter sent tăng nhưng get-by-ID không thấy | Storage/query path | Kiểm tra backend write, index, tenant và visibility |
| Get-by-ID có trace nhưng search rỗng | Query filters/index | Kiểm tra service, time range, mapping và searchable attributes |
| Synthetic trace chạy nhưng app trace thiếu | SDK/propagation | Kiểm tra sampling, flush và context propagation |
| Restart làm mất trace đang chờ | In-memory queue | Xác minh persistent queue và recovery |
| Debug logs quá nhiều hoặc lộ dữ liệu | Debug configuration | Tắt exporter, giảm verbosity, rà soát log retention/access |

## 19. Thực hành tốt

- Vẽ pipeline thực tế và xác định từng ranh giới trước khi thay đổi cấu hình.
- Dùng metric để tìm component đầu tiên có bất thường; dùng log để xác định lỗi cụ thể.
- Kiểm tra tên metric và schema theo đúng Jaeger v2/Collector distribution.
- Tạo synthetic trace với ID mới, service name và marker attribute đã biết.
- Gửi synthetic data qua đúng OTLP endpoint, TLS/auth và network path như ứng dụng.
- Đặt debug exporter tạm thời tại đúng điểm cần quan sát; xác minh component có trong binary.
- Dùng debug verbosity chi tiết trong thời gian ngắn và bảo vệ log khỏi dữ liệu nhạy cảm.
- So sánh counters theo cùng thời gian, instance và đơn vị; tính đến batch, retry và sampling.
- Kiểm tra storage write và Query read độc lập.
- Phân biệt write success, search visibility và retention.
- Khi có queue, theo dõi occupancy, capacity, retry và backend throughput.
- Tắt debug exporter và khôi phục cấu hình sau điều tra.
- Lưu trace ID, metric query và log evidence để có thể lặp lại chẩn đoán.

## 20. Tóm tắt

Để tìm chặng hỏng trong Jaeger v2, hãy kết hợp ba nguồn bằng chứng. Metric cho biết dữ liệu và lỗi thay đổi ở đâu; log cho biết component gặp lỗi gì; debug exporter cho thấy span thực tế tại một điểm trong pipeline. Synthetic trace có định danh đã biết giúp kiểm tra đường ingest và query mà không phụ thuộc traffic ứng dụng.

Đi từ receiver đến processor, queue/exporter, storage rồi Query service. Tìm ranh giới đầu tiên mà dữ liệu không còn xuất hiện hoặc lỗi bắt đầu tăng. Nếu trace đã được ghi nhưng chưa searchable, kiểm tra index, refresh, filter, tenant và retention. Nếu synthetic trace thành công nhưng trace ứng dụng thiếu, chuyển điều tra về SDK, sampling và context propagation. Chỉ bật debug ở phạm vi nhỏ, trong thời gian cần thiết, rồi tắt sau khi thu đủ bằng chứng.
