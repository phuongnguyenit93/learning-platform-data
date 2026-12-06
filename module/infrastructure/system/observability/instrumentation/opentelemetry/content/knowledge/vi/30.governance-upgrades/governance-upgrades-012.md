# Tài liệu hóa phần chưa được đo lường và giới hạn chất lượng dữ liệu

## Mục tiêu học tập

Sau bài học, người học có thể:

- Lập inventory cho các luồng nghiệp vụ, service, dependency và tín hiệu đã hoặc chưa được đo lường.
- Phân biệt telemetry được tạo, được Collector nhận, được export, được backend lưu và có thể truy vấn.
- Ghi nhận các khoảng trống instrumentation cùng tác động đến điều tra sự cố và SLI/SLO.
- Đánh giá chất lượng telemetry theo tính đầy đủ, chính xác, nhất quán, kịp thời, hợp lệ và duy nhất.
- Diễn giải ảnh hưởng của head sampling, tail sampling, queue overflow, partial success, retry và retention đến dữ liệu quan sát.
- Thiết kế data contract cho resource attributes, span attributes, metrics và logs.
- Quản lý thay đổi semantic conventions, SDK/agent và Collector theo phiên bản.
- Tổ chức review, kiểm thử tương thích, canary, rollback và ghi nhận bằng chứng cho mỗi lần nâng cấp.
- Trình bày rõ điều gì có thể kết luận và điều gì chưa thể kết luận từ dữ liệu hiện có.

## 1. Vì sao cần tài liệu hóa phần chưa được đo lường?

Một hệ thống observability không chỉ gồm các dashboard đang có. Nó còn gồm những luồng chưa được instrument, những tín hiệu không được export, các trường dữ liệu không đủ tin cậy và những giới hạn do sampling hoặc retention tạo ra.

Nếu chỉ mô tả những gì dashboard đang hiển thị, người vận hành dễ hiểu nhầm rằng hệ thống đã được quan sát đầy đủ. Ví dụ:

- Dashboard không có lỗi checkout có thể do không có lỗi, nhưng cũng có thể do một nhánh xử lý chưa tạo span hoặc log.
- Không thấy trace của một request có thể do head sampler loại trace, SDK queue đầy, exporter lỗi hoặc trace backend không lưu dữ liệu.
- Metric request rate giảm có thể phản ánh lưu lượng thực giảm, nhưng cũng có thể do một instance không export metrics.
- Log không có trace ID có thể do log được ghi ngoài request context hoặc context không được truyền qua tác vụ bất đồng bộ.
- Latency p99 có thể không đại diện cho toàn bộ request nếu trace được chọn theo sampling policy có thiên lệch.

Tài liệu hóa phần chưa đo lường giúp đội vận hành hiểu giới hạn bằng chứng trước khi đưa ra kết luận. Nó cũng giúp nhóm phát triển ưu tiên instrument đúng nơi có rủi ro cao thay vì chỉ bổ sung thêm span hoặc dashboard.

Một tài liệu hữu ích phải trả lời được bốn câu hỏi:

1. Luồng nào đang được đo lường và bằng tín hiệu nào?
2. Luồng nào chưa được đo hoặc chỉ được đo một phần?
3. Chất lượng dữ liệu hiện tại có giới hạn gì và bằng chứng ở đâu?
4. Ai chịu trách nhiệm khắc phục, thời hạn và tiêu chí hoàn thành là gì?

## 2. Phân biệt các trạng thái của telemetry

Không nên gộp mọi trạng thái thành một nhãn như “có observability”. Một record có thể đi qua nhiều bước và thất bại ở bất kỳ bước nào.

~~~text
Ứng dụng thực hiện thao tác
          |
          v
Instrumentation tạo telemetry
          |
          v
SDK ghi nhận và xử lý
          |
          v
SDK exporter gửi OTLP
          |
          v
Collector receiver chấp nhận
          |
          v
Collector processors/connectors
          |
          v
Collector exporter gửi đi
          |
          v
Backend ingest và lưu trữ
          |
          v
Người dùng truy vấn được
~~~

Mỗi bước cần được đánh giá riêng:

| Trạng thái | Ý nghĩa | Bằng chứng có thể dùng |
|---|---|---|
| Instrumented | Code hoặc agent có tạo tín hiệu | Kiểm tra instrumentation, SDK test hoặc fixture |
| Recorded | SDK ghi nhận span, metric measurement hoặc log record | SDK diagnostics và test tại nguồn |
| Exported by SDK | SDK đã gửi dữ liệu tới Collector/endpoint | Exporter success/failure metrics, Collector receiver counters |
| Accepted by Collector | Receiver nhận request hoặc records | Receiver accepted/refused metrics, response OTLP |
| Processed | Dữ liệu đi qua processors/connectors | Test sink, debug exporter trong môi trường kiểm thử |
| Exported by Collector | Exporter gửi request đến backend | Exporter sent/failed metrics và backend receiver |
| Stored | Backend đã ingest và lưu dữ liệu | Backend ingest status, query API hoặc read-after-write |
| Queryable | Người vận hành có thể tìm dữ liệu theo quyền và retention | Truy vấn kiểm chứng với service, time range và ID |

HTTP 200 từ OTLP receiver chỉ là bằng chứng ở bước nhận request. Nếu response có partial success, một phần records có thể bị từ chối. Tương tự, exporter báo gửi thành công chưa chắc chứng minh dữ liệu đã được lưu và truy vấn được ở backend.

Khi viết báo cáo coverage, hãy ghi rõ trạng thái cao nhất đã được xác minh và bằng chứng dùng để xác minh. Không chuyển trạng thái từ “đã instrument” sang “đã quan sát được end-to-end” chỉ dựa trên sự tồn tại của một span trong code.

## 3. Xây dựng inventory cho luồng nghiệp vụ

Inventory là danh sách có cấu trúc các luồng cần quan sát. Bắt đầu từ hành vi nghiệp vụ và ranh giới service, không bắt đầu từ danh sách dashboard.

Với một ứng dụng Java/Spring Boot, các nhóm luồng thường cần xem xét:

- HTTP server requests và client calls.
- Database queries và transaction boundaries.
- Messaging producer/consumer, queue và scheduled jobs.
- Cache operations và external API calls.
- Background executors, CompletableFuture và asynchronous callbacks.
- Batch jobs, startup/shutdown và health operations.
- Authentication, authorization và các nhánh từ chối request.
- Error handling, retry, circuit breaker và fallback.

Ví dụ inventory:

| Luồng | Service/entry point | Trace | Metric | Log correlation | Trạng thái |
|---|---|---|---|---|---|
| Tạo đơn hàng | POST /orders | Server span và dependency spans | Request count, duration, error | Có | Đã xác minh |
| Đọc chi tiết đơn | GET /orders/{id} | Server span; database span chưa xác minh | Request count | Một số log chưa có trace ID | Một phần |
| Consumer xử lý thanh toán | payment-events consumer | Consumer span chưa xác minh | Consumer lag, processing duration | Có event log, chưa kiểm tra context | Chưa xác minh |
| Job đối soát | ReconciliationJob | Chưa có trace gốc | Job duration và result chưa có | Log file riêng | Chưa đo |
| Fallback khi payment timeout | PaymentClient fallback | Span fallback chưa rõ | Counter fallback chưa có | Chỉ có exception log | Chưa đo |

Các trạng thái nên dùng nhất quán:

- **Đã xác minh:** có bằng chứng kiểm thử hoặc truy vấn end-to-end cho tín hiệu cần thiết.
- **Một phần:** có instrumentation nhưng thiếu nhánh, tín hiệu hoặc bước export/query.
- **Chưa xác minh:** chưa có bằng chứng đủ để khẳng định trạng thái.
- **Chưa đo:** chưa có instrumentation hoặc metric/log/trace phù hợp.
- **Không áp dụng:** luồng không tồn tại trong kiến trúc hiện tại; phải ghi lý do.

Không dùng “đã xác minh” chỉ vì một dashboard đang hiển thị dữ liệu. Cần kiểm tra luồng cụ thể, instance, khoảng thời gian và tín hiệu cần thiết.

## 4. Định nghĩa coverage có mẫu số rõ ràng

Coverage chỉ có ý nghĩa khi biết tập đối tượng được tính. Một tỷ lệ “90% coverage” không hữu ích nếu không biết 90% của routes, services, dependencies hay operations nào.

Ví dụ coverage theo route:

\[
Coverage_{route} =
\frac{\text{Số route có telemetry được xác minh}}
{\text{Tổng route trong inventory}}
\times 100\%
\]

Coverage theo service có thể dùng:

\[
Coverage_{service} =
\frac{\text{Số service có trace, metric và log tối thiểu}}
{\text{Tổng service thuộc phạm vi}}
\times 100\%
\]

Hai công thức đo hai tập khác nhau. Một service có thể có metrics nhưng không có traces; vì vậy không nên gộp các tín hiệu thành một tỷ lệ nếu mục tiêu yêu cầu biết coverage riêng.

Ví dụ:

| Nhóm | Tổng số | Đã xác minh | Coverage |
|---|---:|---:|---:|
| HTTP routes quan trọng | 20 | 17 | 85% |
| Background jobs | 8 | 5 | 62,5% |
| Service có request metrics | 6 | 6 | 100% |
| Service có trace context xuyên dependency | 6 | 4 | 66,7% |

Các con số trên chỉ minh họa cách tính. Trong báo cáo thật, phải ghi nguồn inventory, ngày kiểm tra, phạm vi môi trường, cách xử lý route động và tiêu chí được xem là “đã xác minh”.

Coverage không đo chất lượng. Một route có span nhưng span name sai, duration sai hoặc thiếu status vẫn có thể được tính là instrumented nếu không có tiêu chí chất lượng bổ sung. Vì vậy, báo cáo coverage nên đi cùng quality scorecard và danh sách ngoại lệ.

## 5. Các chiều chất lượng telemetry

Chất lượng dữ liệu không chỉ là “có dữ liệu hay không”. Một tập telemetry có thể đầy đủ nhưng sai ngữ nghĩa, đến trễ hoặc chứa nhiều bản ghi trùng.

| Chiều chất lượng | Câu hỏi | Ví dụ lỗi |
|---|---|---|
| Completeness — tính đầy đủ | Các records/trường cần thiết có xuất hiện không? | Thiếu server spans cho một nhánh request |
| Correctness — tính chính xác | Giá trị có phản ánh đúng sự kiện và đơn vị không? | Duration ghi bằng millisecond nhưng khai báo seconds |
| Consistency — tính nhất quán | Các service có dùng cùng semantics và resource identity không? | service.name khác nhau giữa trace và metric |
| Timeliness — tính kịp thời | Dữ liệu có đến trong thời gian cần thiết không? | Metrics bị trễ do queue backlog |
| Validity — tính hợp lệ | Dữ liệu có đúng schema, type và miền giá trị không? | Attribute có kiểu thay đổi giữa các release |
| Uniqueness — tính duy nhất | Bản ghi có bị nhân đôi ngoài dự kiến không? | Exporter retry khiến backend nhận cùng logical record hai lần |

Có thể bổ sung dimensions theo mục tiêu:

- **Availability:** backend và pipeline có sẵn sàng nhận/truy vấn không?
- **Traceability:** có thể liên kết log, span và request bằng context hợp lệ không?
- **Freshness:** timestamp và thời điểm ingest có nằm trong cửa sổ kỳ vọng không?
- **Interpretability:** tên, units, descriptions và attributes có đủ rõ để người khác hiểu không?
- **Privacy:** dữ liệu có tuân thủ allowlist và chính sách bảo vệ thông tin không?

Không nhất thiết tạo một điểm số tổng hợp duy nhất. Điểm tổng có thể che giấu một lỗi nghiêm trọng, chẳng hạn completeness cao nhưng correctness thấp. Nên hiển thị từng chiều và ghi mức độ ảnh hưởng.

## 6. Đo tính đầy đủ mà không suy luận sai

Để đánh giá completeness, cần một mẫu số độc lập hoặc một nguồn đối chiếu đáng tin cậy.

Ví dụ, nếu muốn kiểm tra số checkout thành công:

- Direct business counter được ghi tại điểm transaction commit có thể làm nguồn đối chiếu.
- Server span cho endpoint thể hiện số request được instrument.
- Span Metrics connector thể hiện số span mà connector nhận.
- Backend query thể hiện số record đã lưu.

Những số này không nhất thiết bằng nhau. Chúng có thể khác do:

- Một request tạo nhiều spans.
- Head sampling loại trace trước khi Collector nhận.
- Tail sampling loại trace ở Collector.
- Filter processor loại một số spans.
- Queue overflow hoặc exporter failure làm mất dữ liệu.
- Backend deduplicate hoặc từ chối một phần records.
- Metric aggregation và flush interval khác thời điểm truy vấn.

Nếu muốn tính tỷ lệ completeness, xác định rõ sự kiện nào được đếm ở tử số và mẫu số. Không chia số spans cho số HTTP requests nếu một request có nhiều spans.

Ví dụ chỉ số:

\[
TraceExportCoverage =
\frac{\text{Số request có trace được xác minh ở backend}}
{\text{Tổng request theo business counter}}
\]

Chỉ số này cần điều chỉnh theo sampling policy nếu kỳ vọng trace được sample. Nếu sample 10% thì coverage 10% có thể đúng theo thiết kế, không phải lỗi completeness. Hãy báo cáo tỷ lệ quan sát so với tỷ lệ kỳ vọng, và ghi rõ sampler/ratio.

## 7. Sampling là giới hạn của bằng chứng

Sampling làm giảm số traces được lưu hoặc xử lý để kiểm soát chi phí. Điều này có nghĩa không thấy trace của một request không đồng nghĩa request không xảy ra.

Cần tài liệu hóa:

- Sampler loại gì: always-on, trace ID ratio, parent-based, remote hoặc tail sampling.
- Tỷ lệ hoặc điều kiện chọn trace.
- Quy tắc có khác nhau theo service, route, tenant hoặc status không.
- Sampler nằm ở SDK hay Collector.
- Sampling decision có được truyền qua W3C trace context/tracestate không.
- Trace metrics hoặc exemplar có được hiệu chỉnh từ sampling metadata hay không.
- Thời điểm và phiên bản policy được áp dụng.

Head sampling quyết định sớm tại SDK. Trace bị drop thường không đến Collector. Tail sampling quyết định sau khi Collector đã nhận spans; metrics tạo trước hay sau tail sampler có thể đại diện cho những tập trace khác nhau.

Khi báo cáo chất lượng, phân biệt:

| Tình huống | Diễn giải |
|---|---|
| Trace không được sample theo policy | Không phải lỗi export |
| Trace được sample nhưng SDK queue drop | Mất dữ liệu ở SDK |
| Collector nhận trace nhưng processor filter | Loại có chủ đích nếu policy đúng |
| Collector exporter retry hết budget | Export thất bại hoặc batch bị drop |
| Backend không lưu trace | Lỗi ingest, quota, retention hoặc backend |
| Trace hết retention | Không còn truy vấn được dù trước đó đã lưu |

Không dùng trace count thô làm số request chính xác nếu traces được sample. Với số liệu nghiệp vụ hoặc SLI request rate, ưu tiên direct metrics có semantics rõ và đường export được giám sát.

## 8. Ghi nhận queue overflow, retry và partial success

Telemetry có thể mất hoặc trễ ở nhiều lớp:

- SDK span/log processor queue đầy.
- Metric reader/exporter timeout.
- Collector receiver từ chối dữ liệu.
- Memory limiter từ chối hoặc làm chậm xử lý.
- Batch processor giữ dữ liệu đến flush timeout.
- Exporter queue đầy.
- Retry hết max elapsed time.
- Backend trả lỗi quota hoặc partial success.

Trong tài liệu chất lượng, ghi ít nhất:

| Trường cần ghi | Ví dụ |
|---|---|
| Pipeline/component | Collector gateway / OTLP exporter |
| Signal | Traces |
| Failure mode | Export timeout |
| Metric evidence | Failed exports tăng, queue utilization đạt ngưỡng |
| Time window | 10:00–10:08 UTC |
| Scope | 2/5 replicas |
| User impact | Một phần traces không đến backend trong cửa sổ |
| Recovery | Queue drain sau khi backend phục hồi |
| Unknowns | Chưa xác định số logical spans bị mất |

Retry có thể gửi lại request đã được backend nhận nếu response bị mất. Vì vậy, retry có thể tạo duplicate; không được mặc định at-least-once delivery là exactly-once.

OTLP partial success có thể trả response thành công ở mức HTTP/gRPC nhưng kèm số lượng records bị từ chối. Chỉ kiểm tra status code là chưa đủ. Cần đọc partial success fields và theo dõi rejected counts.

## 9. Tính nhất quán giữa traces, metrics và logs

Một hệ thống có thể có đủ ba tín hiệu nhưng không liên kết được chúng.

Các điểm cần kiểm tra:

- service.name có thống nhất giữa traces, metrics và logs không?
- service.namespace và deployment.environment.name có được chuẩn hóa không?
- Resource attributes có cùng ý nghĩa giữa các service không?
- Trace ID/span ID trong log có hợp lệ và khớp với span không?
- HTTP route có dùng template thay vì URL động không?
- Status code, error type và outcome có semantics nhất quán không?
- Units của duration và size có được khai báo đúng không?
- Baggage có được propagate qua async boundary và trust boundary theo policy không?

Ví dụ một service dùng service.name=checkout-api trong traces nhưng service.name=checkout trong metrics sẽ làm dashboard tách thành hai thực thể. Một route được ghi là /orders/123 và /orders/124 có thể tạo cardinality không cần thiết và làm khó so sánh.

Tài liệu hóa mapping:

| Khái niệm | Tên chuẩn nội bộ | Ví dụ | Tín hiệu |
|---|---|---|---|
| Service identity | service.name | checkout-api | Resource |
| Environment | deployment.environment.name | production | Resource |
| HTTP route | http.route | /orders/{orderId} | Span/metric |
| Request outcome | app.request.outcome | success/error | Span/log/metric |
| Correlation | trace_id, span_id | ID W3C | Log record |

Tên trường nội bộ phải được đối chiếu với semantic conventions hiện hành. Không tự tạo alias gần giống một convention chuẩn nếu chúng mang semantics khác nhau.

## 10. Timeliness và clock quality

Telemetry đến trễ có thể khiến dashboard và alert không phản ánh trạng thái hiện tại. Các nguyên nhân thường gặp:

- Batch timeout và export interval.
- Queue backlog trong SDK hoặc Collector.
- Retry khi backend unavailable.
- Network latency hoặc gateway buffering.
- Backend ingest delay và index delay.
- Clock skew giữa các hosts.

Nên phân biệt:

- Event time: thời điểm sự kiện xảy ra trong ứng dụng.
- Observed/record time: thời điểm SDK hoặc collector quan sát/ghi nhận.
- Ingest time: thời điểm backend nhận dữ liệu.
- Query visibility time: thời điểm dữ liệu có thể được truy vấn.

Một trace có timestamp sự kiện chính xác nhưng ingest trễ vẫn có thể xuất hiện muộn trên dashboard. Nếu clock giữa các service lệch, thứ tự span hoặc duration xuyên service có thể gây hiểu nhầm.

Tài liệu hóa đồng bộ thời gian của hosts, cách backend xử lý timestamp, độ trễ ingest kỳ vọng và cách dashboard hiển thị dữ liệu trễ. Không kết luận service chậm chỉ từ thứ tự timestamp khi chưa đánh giá clock skew.

## 11. Validity: schema, kiểu dữ liệu và units

Một telemetry record hợp lệ về cấu trúc chưa chắc đúng về ý nghĩa. Cần kiểm tra:

- Attribute key và value type.
- Metric instrument type và aggregation temporality.
- Unit và description.
- Span kind, status và parent relationship.
- Timestamp và duration có hợp lệ không.
- Resource attributes có đúng schema không.
- Cardinality và kích thước payload có nằm trong giới hạn không.

Ví dụ metric tên request.duration có thể xuất giá trị 1200. Nếu unit không được ghi hoặc người dùng hiểu nhầm milliseconds thành seconds, dashboard sẽ diễn giải sai dù exporter thành công.

Đối với metrics, ghi rõ:

| Thuộc tính | Câu hỏi |
|---|---|
| Name | Metric đo đại lượng gì? |
| Type | Counter, UpDownCounter, Histogram hay Gauge? |
| Unit | seconds, bytes, requests hay đơn vị chuẩn khác? |
| Temporality | Delta hay cumulative? |
| Monotonicity | Giá trị có chỉ tăng không? |
| Attributes | Dimensions nào được phép? |
| Cardinality | Số tổ hợp series tối đa dự kiến? |

Với spans, ghi rõ span name, kind, parent/child semantics, status mapping và các attributes có ý nghĩa. Không coi một span có tên hợp lệ là đủ nếu nó bao trùm sai đoạn công việc hoặc bị tạo quá muộn.

## 12. Uniqueness và duplicate records

Duplicate có thể xuất hiện do:

- Exporter retry sau timeout không xác định kết quả.
- Hai instrumentation libraries cùng tạo span cho một thao tác.
- Một log appender được cấu hình lặp.
- Job replay hoặc consumer redelivery.
- Pipeline fan-out khiến cùng dữ liệu đến nhiều backend hoặc cùng sink nhiều lần.

Không phải mọi record có cùng trace ID đều là duplicate. Một trace hợp lệ chứa nhiều spans; một metric time series có nhiều datapoints; một log có thể lặp message nhưng là hai sự kiện khác nhau.

Để đánh giá uniqueness, xác định logical identity theo tín hiệu:

- Span: trace ID + span ID.
- Log: event ID do ứng dụng cấp nếu cần nhận diện duy nhất; trace ID/span ID chỉ là correlation, không phải log event ID.
- Metric: resource + scope + metric descriptor + datapoint attributes + timestamp/temporality semantics.

Nếu backend không hỗ trợ deduplication, ghi rõ retry có thể tạo duplicate và không dùng record count làm business truth. Với job hoặc event nghiệp vụ, dùng idempotency key ở tầng ứng dụng và hệ thống dữ liệu nghiệp vụ.

## 13. Cardinality và dữ liệu bị loại

Cardinality cao có thể khiến backend từ chối, giới hạn hoặc làm tăng chi phí lưu trữ/truy vấn. Các giá trị thường gây bùng nổ series:

- user_id, order_id, session_id.
- trace_id, span_id.
- URL đầy đủ có path parameter.
- SQL query động hoặc exception message.
- Tenant ID có số lượng rất lớn.

Tài liệu hóa:

- Dimensions được phép cho từng metric.
- Dimensions bị cấm hoặc cần chuẩn hóa.
- Cardinality budget dự kiến.
- Processor hoặc backend limit có thể drop/aggregate dữ liệu.
- Hành vi khi vượt limit và metric cảnh báo tương ứng.

Nếu backend bỏ một số attributes hoặc từ chối series do cardinality, dashboards có thể vẫn hoạt động nhưng mất chiều phân tích. Ghi rõ trường nào có thể bị loại và ảnh hưởng đến truy vấn.

Không dùng metric label có ID duy nhất cho từng request để bù cho việc thiếu traces. Dùng exemplars hoặc trace context cho một số liên kết mẫu, và giữ metric dimensions ở tập giá trị hữu hạn.

## 14. Data contract cho telemetry

Data contract mô tả cấu trúc, ý nghĩa và quy tắc sử dụng của telemetry. Nó giúp nhiều service và nhóm cùng hiểu một metric hoặc span theo cùng cách.

Một contract nên có:

| Trường | Nội dung |
|---|---|
| Owner | Nhóm chịu trách nhiệm |
| Signal | Traces, metrics hoặc logs |
| Name | Tên metric/span/event/attribute |
| Description | Ý nghĩa và phạm vi đo |
| Type/unit | Kiểu dữ liệu, đơn vị, temporality |
| Source | Instrumentation hoặc component tạo dữ liệu |
| Resource | Service/environment identity |
| Attributes | Allowlist, type và cardinality expectation |
| Privacy | Có dữ liệu nhạy cảm hay không, cách xử lý |
| Stability | Experimental, development, stable hoặc trạng thái nội bộ |
| Version | Contract/schema version |
| Consumers | Dashboard, alert, SLO hoặc hệ thống downstream |
| Compatibility | Quy tắc thay đổi và deprecation |

Ví dụ contract cho metric request duration:

~~~yaml
telemetry_contract:
  name: http.server.request.duration
  signal: metrics
  owner: platform-observability
  description: Duration of completed inbound HTTP server requests
  type: histogram
  unit: s
  source:
    instrumentation: opentelemetry-java-agent
    scope: http-server
  resource_attributes:
    required:
      - service.name
      - deployment.environment.name
  datapoint_attributes:
    allowed:
      - http.request.method
      - http.route
      - http.response.status_code
    prohibited:
      - user.id
      - request.id
      - trace_id
  cardinality:
    expected_dimensions: low
  privacy:
    contains_personal_data: false
  stability: stable
  consumers:
    - http-latency-dashboard
    - service-latency-slo
  version: 1
~~~

Đây là ví dụ contract nội bộ, không phải schema chuẩn bắt buộc của OpenTelemetry. Tên metric và attributes phải được đối chiếu với semantic conventions của phiên bản instrumentation đang dùng trước khi áp dụng.

## 15. Tài liệu hóa khoảng trống instrumentation

Một gap register giúp biến nhận xét chung thành công việc có thể giao và kiểm chứng.

Ví dụ:

| ID | Khoảng trống | Tác động | Bằng chứng | Mức ưu tiên | Owner |
|---|---|---|---|---|---|
| OBS-01 | Consumer span thiếu parent context | Không theo dõi được request qua messaging | Log consumer không có trace ID | Cao | Messaging team |
| OBS-02 | Fallback path không có metric | Không đo được tỷ lệ fallback | Code path không ghi counter | Cao | Checkout team |
| OBS-03 | Job đối soát chỉ có log | Khó đo duration và failure rate | Không có job spans/metrics | Trung bình | Finance platform |
| OBS-04 | Một số logs thiếu service.name | Truy vấn theo service không đầy đủ | Log query cho thấy resource thiếu | Trung bình | Runtime team |

Mỗi gap cần có:

- Mô tả luồng và điều kiện tái hiện.
- Tín hiệu đang có và tín hiệu còn thiếu.
- Ảnh hưởng đến người vận hành, SLI/SLO hoặc điều tra sự cố.
- Bằng chứng quan sát được và khoảng thời gian kiểm tra.
- Owner, priority, target release và trạng thái.
- Tiêu chí nghiệm thu có thể kiểm chứng.

Không ghi “thêm tracing” như một tiêu chí nghiệm thu. Hãy ghi cụ thể ví dụ “khi consumer xử lý event X, span consumer phải giữ trace ID từ message context, có service.name đúng và xuất hiện ở backend test trong thời hạn Y”.

## 16. Đánh giá mức độ tin cậy của từng kết luận

Một báo cáo chất lượng nên phân biệt dữ kiện, giả thuyết và phần chưa biết.

Có thể dùng nhãn:

- **Verified:** đã có test hoặc bằng chứng backend xác nhận.
- **Observed:** đã thấy trong một khoảng thời gian, nhưng chưa xác nhận toàn bộ trường hợp.
- **Inferred:** suy luận từ metrics hoặc logs gián tiếp.
- **Unknown:** chưa có dữ liệu đủ để kết luận.
- **Not instrumented:** chưa có instrumentation cần thiết.

Ví dụ:

| Kết luận | Mức tin cậy | Vì sao |
|---|---|---|
| API tạo span server cho request thành công | Verified | Integration test và backend query |
| 100% request có trace | Unknown | Head sampling 10%, không có denominator theo request |
| Consumer có thể mất context ở async boundary | Inferred | Một số log không có trace ID, chưa tái hiện đầy đủ |
| Job đối soát không có duration metric | Not instrumented | Inventory và metric catalog không có instrument này |

Không trình bày suy luận như sự thật đã xác minh. Nếu thiếu dữ liệu, ghi rõ loại bằng chứng cần thu để giải quyết unknown.

## 17. SLI/SLO cần ghi rõ giới hạn telemetry

SLI có thể được tính từ metrics, traces hoặc logs. Nhưng nếu nguồn dữ liệu không đầy đủ hoặc bị thiên lệch, SLI có thể không đại diện cho trải nghiệm thực tế.

Ví dụ:

- Availability tính từ request counter cần biết request nào được tính và request nào bị loại.
- Latency percentile từ sampled traces có thể không đại diện toàn bộ request, đặc biệt nếu sampling chọn trace theo lỗi hoặc duration.
- Error rate từ logs phụ thuộc việc mọi nhánh lỗi đều ghi log và log export không bị drop.
- Queue lag từ metrics có thể không phản ánh một consumer không export metrics.

Trong tài liệu SLI, ghi:

1. Event hoặc population được đo.
2. Nguồn telemetry và instrumentation point.
3. Sampling policy.
4. Known gaps và data loss behavior.
5. Aggregation window và query semantics.
6. Backend retention và ingest delay.
7. Cách đối chiếu với business source of truth.

Không dùng percentile của trace sample làm SLO chính thức nếu chưa chứng minh mẫu đại diện hoặc có phương pháp hiệu chỉnh phù hợp. Với SLO request rate/error rate, direct metrics tại điểm nghiệp vụ hoặc gateway thường là nguồn đối chiếu phù hợp hơn.

## 18. Quản lý semantic conventions và schema evolution

Semantic conventions chuẩn hóa tên và ý nghĩa của resource attributes, span attributes, metric names và event fields. Khi convention thay đổi, dữ liệu vẫn có thể export thành công nhưng dashboards, queries và alert rules có thể đọc sai hoặc không tìm thấy trường cũ.

Mỗi lần nâng cấp instrumentation cần ghi:

- Phiên bản OpenTelemetry Java agent/SDK.
- Phiên bản instrumentation libraries.
- Phiên bản semantic conventions mà instrumentation áp dụng.
- Các attribute/metric/span name được thêm, đổi hoặc deprecate.
- Trường nào thay đổi type, unit hoặc meaning.
- Schema URL/resource schema nếu được phát ra.
- Tác động đến dashboards, alerts, SLI và downstream consumers.

Thay đổi tên field không chỉ là đổi nhãn. Ví dụ, một attribute cũ bị thay bằng attribute mới có thể làm query trả về ít dữ liệu hơn nếu dashboard chỉ đọc key cũ.

### 18.1. Quy trình thay đổi tương thích

1. Xác định contract hiện tại và consumers.
2. Đọc migration notes của agent/SDK/convention version.
3. Liệt kê breaking changes, deprecated fields và defaults mới.
4. Cập nhật fixture/golden tests cho cả dữ liệu cũ và mới.
5. Chạy canary với phiên bản mới.
6. So sánh volume, attributes, units, cardinality và query results.
7. Chuyển dashboard/alerts theo kế hoạch.
8. Xóa compatibility mapping sau thời gian deprecation đã thống nhất.

Nếu cần dual-write key cũ và mới trong giai đoạn chuyển tiếp, đánh giá cardinality, chi phí và nguy cơ hai trường mang ý nghĩa không hoàn toàn giống nhau. Không giữ alias vô thời hạn.

## 19. Governance cho nâng cấp Java agent, SDK và Collector

Một lần nâng cấp có thể thay đổi nhiều lớp:

| Thành phần | Thay đổi có thể xảy ra | Cần kiểm tra |
|---|---|---|
| Java agent | Instrumentation, defaults, supported libraries | Span names, attributes, context propagation, overhead |
| Java SDK | Sampler, processors, exporters, metric reader | Queue, timeout, shutdown flush, exemplars |
| Instrumentation libraries | API hooks và semantic conventions | Duplicate spans, missing spans, schema changes |
| Collector | Component schema, defaults, stability | Config validation, processors, queues, retry |
| Backend/exporter | Ingest limits, mappings, retention | Partial success, cardinality, query compatibility |
| Dashboard/alert | Query và label assumptions | SLI/SLO, missing series, alert noise |

Không nâng cấp tất cả thành phần cùng lúc nếu không thể quy nguyên nhân khi có regression. Ghi lại version matrix và thay đổi theo từng đợt có thể quan sát.

Một release record nên có:

- Component và version cũ/mới.
- Lý do nâng cấp và security/bug fixes liên quan.
- Thay đổi cấu hình và defaults.
- Test results và test environment.
- Canary scope và thời gian quan sát.
- Dashboard/alert cần cập nhật.
- Rollback criteria và owner.
- Kết quả sau triển khai.

## 20. Kiểm thử tương thích trước khi nâng cấp

Một bộ kiểm thử upgrade nên gồm:

- Config validation bằng đúng Collector binary mới.
- Fixture traces/metrics/logs cho các đường đi quan trọng.
- Golden assertions cho resource, span, attributes, metric type/unit và log context.
- Context propagation qua HTTP, messaging và async boundaries.
- Sampling behavior và export coverage.
- Retry, queue overflow, partial success và shutdown flush.
- Cardinality và payload size.
- Backend ingest/query compatibility.
- Performance comparison trước và sau nâng cấp.

So sánh theo cùng workload và cùng sampling policy. Nếu thay đổi sampler hoặc metric aggregation cùng lúc, không thể quy toàn bộ chênh lệch cho agent version.

Ví dụ bảng kiểm:

| Kiểm tra | Phiên bản hiện tại | Phiên bản mới | Điều kiện chấp nhận |
|---|---|---|---|
| Server spans | Đạt | Chưa chạy | IDs, kind và route đúng |
| Context qua messaging | Đạt một phần | Chưa chạy | Trace ID liên tục qua producer/consumer |
| Request duration | Seconds | Chưa chạy | Unit và histogram semantics không đổi |
| Export failures | Baseline | Chưa chạy | Không tăng vượt ngưỡng đã đặt |
| JVM CPU/heap | Baseline | Chưa chạy | Không vượt budget hiệu năng |
| Backend queries | Đạt | Chưa chạy | Dashboard và SLI vẫn cho kết quả hợp lệ |

Không đánh dấu release đạt chỉ vì ứng dụng khởi động thành công. Cần kiểm tra dữ liệu sau export và truy vấn.

## 21. Canary và rollback

Canary giúp giới hạn phạm vi khi nâng cấp agent hoặc Collector. Chọn một service/replica đại diện, bật phiên bản mới và so sánh với baseline.

Theo dõi:

- Tỷ lệ spans/requests và các nhánh instrumentation.
- Export success/failure, queue utilization và dropped records.
- Metric cardinality và ingest volume.
- JVM CPU, heap, GC và request latency.
- Collector CPU, memory, disk và exporter queue.
- Backend ingest errors, partial success và query visibility.
- SLI/SLO và alert noise.

Đặt trước tiêu chí rollback, ví dụ:

- Export failures vượt ngưỡng trong thời gian xác định.
- Queue tăng liên tục hoặc dropped telemetry tăng.
- Cardinality/ingest cost vượt budget.
- Request latency hoặc CPU overhead vượt giới hạn.
- Dashboard/alert quan trọng không còn truy vấn được.
- Trace context bị đứt ở một luồng quan trọng.

Rollback phải bao gồm agent/SDK config, Collector config và dashboard/query mapping nếu chúng thay đổi. Giữ lại version cũ và cấu hình đã biết hoạt động để có thể khôi phục.

Không xóa dữ liệu baseline hoặc migration mapping trước khi xác nhận release mới ổn định và rollback window kết thúc.

## 22. Quản lý ownership và review

Mỗi telemetry contract và gap register cần owner rõ:

| Vai trò | Trách nhiệm |
|---|---|
| Service owner | Xác nhận luồng nghiệp vụ, instrumentation và semantics |
| Observability/platform team | Chuẩn hóa conventions, SDK/Collector và pipeline |
| SRE/operations | Xác nhận dashboard, alert, SLI/SLO và runbook |
| Security/privacy | Đánh giá dữ liệu nhạy cảm, retention và quyền truy cập |
| Data/backend owner | Xác nhận ingest, schema, cardinality và query behavior |

Review cần hỏi:

- Tín hiệu có đo đúng sự kiện nghiệp vụ không?
- Các nhánh lỗi, retry và fallback đã có chưa?
- Resource identity có thống nhất không?
- Attributes có cardinality và privacy phù hợp không?
- Sampling và data loss đã được ghi rõ chưa?
- Dashboard và alert có phụ thuộc field sắp deprecate không?
- Có owner chịu trách nhiệm khi dữ liệu sai hoặc thiếu không?

Không giao ownership chung chung cho “platform” nếu thay đổi thuộc code nghiệp vụ của một service. Platform có thể cung cấp thư viện và convention; service owner vẫn chịu trách nhiệm xác nhận semantics của thao tác.

## 23. Báo cáo chất lượng telemetry định kỳ

Một báo cáo ngắn có thể gồm:

| Nhóm | Nội dung |
|---|---|
| Scope | Services, environments, routes và thời gian được đánh giá |
| Coverage | Đã xác minh, một phần, chưa đo và không áp dụng |
| Completeness | Thiếu records/attributes và bằng chứng |
| Correctness/validity | Units, types, names, status mapping và schema |
| Consistency | Resource, trace context và conventions giữa service |
| Timeliness | Export/ingest/query delay |
| Uniqueness | Duplicate hoặc replay behavior |
| Known limits | Sampling, retention, cardinality, queue và partial success |
| Open gaps | Owner, priority, due date và acceptance criteria |
| Upgrade state | Versions, canary, compatibility và rollback status |

Mỗi báo cáo phải ghi timestamp, query/window và version matrix. Khi so sánh hai giai đoạn, giữ cùng phạm vi và phương pháp tính hoặc ghi rõ điểm khác biệt.

Không dùng phần trăm coverage hoặc quality score đơn lẻ làm mục tiêu cuối cùng. Ưu tiên đóng các gap có ảnh hưởng lớn đến sự cố, bảo mật hoặc SLO.

## 24. Ví dụ mẫu gap record

~~~yaml
gap:
  id: OBS-ASYNC-004
  title: Missing trace context in payment event consumer
  service: payment-worker
  environment: production
  signal: traces
  status: partially_measured
  observed:
    - Producer span exists
    - Consumer logs are present
  missing:
    - Consumer span does not consistently link to producer trace
  evidence:
    time_window: 2026-11-01T10:00:00Z/2026-11-01T10:30:00Z
    sample_count: 120
    linked_traces: 83
  impact:
    - Cross-service latency cannot be reconstructed for every event
    - Retry and redelivery paths are difficult to distinguish
  limitations:
    - Trace sampling is enabled at the SDK
    - Sample does not represent all produced events
  owner: payments-platform
  priority: high
  acceptance:
    - Consumer span extracts propagated context from message headers
    - Redelivery is represented with correct span relationship
    - Integration test covers success, retry and redelivery
  target_release: next-observability-release
~~~

Ví dụ này minh họa cấu trúc quản trị. Timestamp, sample count, linked traces, owner và release phải lấy từ bằng chứng thật khi tạo record; không sao chép số liệu minh họa thành báo cáo production.

## 25. Những lỗi thường gặp khi báo cáo chất lượng

| Cách diễn giải sai | Vì sao sai | Cách ghi đúng |
|---|---|---|
| Không có trace nghĩa là request không xảy ra | Có thể bị sampling hoặc drop | Ghi sampling policy và kiểm tra business counter |
| HTTP 200 nghĩa là mọi record đã nhận | Có thể có partial success | Kiểm tra rejected counts |
| Exporter success nghĩa là query được | Backend có thể ingest trễ hoặc từ chối | Kiểm tra backend query/read-after-write |
| Có span nghĩa là luồng đã được instrument đầy đủ | Có thể thiếu dependency, error hoặc async spans | So sánh với flow inventory |
| Dashboard có dữ liệu nghĩa là metric đúng | Có thể sai unit, dimension hoặc population | Kiểm tra data contract và đối chiếu nguồn |
| Trace sample đại diện toàn bộ latency | Sampling có thể thiên lệch | Ghi policy và chứng minh tính đại diện |
| Retry bảo đảm không mất và không trùng | Retry có thể tạo duplicate hoặc hết budget | Theo dõi failure, drop và duplicate |
| Attribute mới chỉ là đổi tên | Có thể đổi semantics/type/cardinality | Version contract và migration consumer |
| Không thấy dữ liệu cũ nghĩa là pipeline lỗi | Có thể hết retention hoặc query sai window | Kiểm tra retention và ingest/query delay |

## 26. Nguyên tắc quản trị lâu dài

Quản trị observability là quản lý hợp đồng dữ liệu và giới hạn bằng chứng qua thời gian. Hãy duy trì inventory các luồng nghiệp vụ, ghi rõ trạng thái instrument/export/store/query, đo chất lượng theo nhiều chiều và gắn từng khoảng trống với owner cùng tiêu chí nghiệm thu.

Mọi thay đổi agent, SDK, instrumentation library, Collector, semantic conventions hoặc backend cần có version matrix, compatibility tests, canary và rollback criteria. Sampling, queue overflow, partial success, cardinality, retention và clock quality phải được ghi thành giới hạn rõ ràng. Khi dữ liệu không đủ để kết luận, báo Unknown hoặc Not instrumented thay vì suy đoán từ dashboard.

## Tài liệu tham khảo

- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/)
- [OpenTelemetry Specification — Schema](https://opentelemetry.io/docs/specs/otel/schemas/)
- [OpenTelemetry Trace SDK — Sampling](https://opentelemetry.io/docs/specs/otel/trace/sdk/)
- [OpenTelemetry Protocol — OTLP Specification](https://opentelemetry.io/docs/specs/otlp/)
- [OpenTelemetry Collector — Troubleshooting](https://opentelemetry.io/docs/collector/troubleshooting/)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Java — Configuration](https://opentelemetry.io/docs/languages/java/configuration/)

## Kết luận

Một hệ thống observability đáng tin cậy phải công khai cả những gì đã đo lường lẫn những gì chưa đo được. Hãy dùng inventory và gap register để mô tả coverage; đánh giá completeness, correctness, consistency, timeliness, validity và uniqueness; phân biệt instrumentation, export, storage và queryability; đồng thời ghi rõ tác động của sampling, drop, retry, cardinality và retention. Data contract, semantic convention versioning, compatibility tests, canary, ownership và rollback giúp telemetry tiếp tục có ý nghĩa sau mỗi lần nâng cấp. Khi thiếu bằng chứng, ghi rõ giới hạn và mức độ tin cậy thay vì biến dữ liệu không đầy đủ thành kết luận chắc chắn.
