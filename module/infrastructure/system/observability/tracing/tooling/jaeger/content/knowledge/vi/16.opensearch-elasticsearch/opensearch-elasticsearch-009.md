# Chế độ write_mode sync, async và ý nghĩa của phản hồi thành công

Khi Jaeger v2 ghi trace vào OpenSearch hoặc Elasticsearch, phản hồi thành công cần được hiểu theo đúng thời điểm mà thành phần ghi dữ liệu xác nhận. Với chế độ ghi đồng bộ (sync), luồng ghi thường chờ backend phản hồi trước khi trả kết quả cho caller. Với chế độ bất đồng bộ (async), caller có thể nhận kết quả ngay sau khi dữ liệu được tiếp nhận vào queue hoặc chuyển sang worker nền, trong khi thao tác ghi thực tế còn chưa hoàn tất.

Sự khác biệt này ảnh hưởng trực tiếp đến độ trễ, throughput và khả năng phát hiện mất dữ liệu. Một response thành công không phải lúc nào cũng có nghĩa trace đã có thể truy vấn trong Jaeger UI. Cần xác định response được trả ở tầng nào: ứng dụng, OTLP receiver, processor, exporter, queue hay OpenSearch/Elasticsearch. Bài viết này giải thích cách đọc semantics của write_mode, cách xác minh kết quả ghi và các tình huống vận hành thường gặp trong module Jaeger v2.

## 1. Đường đi của một trace đến OpenSearch/Elasticsearch

Một trace thường gồm nhiều span. Ứng dụng tạo span bằng OpenTelemetry SDK hoặc agent, sau đó exporter gửi dữ liệu qua OTLP. Jaeger v2 tiếp nhận trace, chạy processors và chuyển dữ liệu qua storage exporter đến backend đã cấu hình.

Luồng khái quát:

~~~text
Ứng dụng / OpenTelemetry SDK
          |
          | OTLP
          v
Jaeger v2 receiver
          |
       processors
          |
    storage exporter
          |
    write_mode / queue
          |
          v
OpenSearch / Elasticsearch
          |
       refresh/index
          |
          v
Jaeger Query / UI
~~~

Trong đường đi này có nhiều ranh giới xác nhận khác nhau:

- SDK xác nhận request export đã được gửi hoặc nhận phản hồi từ endpoint OTLP.
- Receiver xác nhận request đã được tiếp nhận ở tầng Collector.
- Processor có thể chuyển tiếp, từ chối hoặc loại dữ liệu.
- Exporter có thể chờ backend ghi xong hoặc đưa dữ liệu vào hàng đợi.
- OpenSearch/Elasticsearch phản hồi kết quả index hoặc bulk operation.
- Search API chỉ nhìn thấy document sau khi cơ chế refresh làm document có thể tìm kiếm.

Vì vậy, cần đọc response cùng với tầng phát ra response. Nếu exporter trả success sau khi enqueue, response đó có ý nghĩa khác với response sau khi OpenSearch xác nhận bulk write.

## 2. write_mode sync và async khác nhau ở đâu?

Tên write_mode biểu thị chính sách chờ khi ghi dữ liệu, nhưng semantics chính xác phụ thuộc storage adapter và phiên bản Jaeger v2 distribution đang chạy. Trước khi triển khai, cần kiểm tra schema/configuration reference của đúng binary để biết sync và async được hỗ trợ ở component nào, queue nằm ở đâu và response được trả tại thời điểm nào.

Mô hình tổng quát:

| Khía cạnh | Sync | Async |
|---|---|---|
| Thời điểm caller nhận kết quả | Sau khi thao tác ghi backend hoàn tất hoặc trả lỗi | Có thể sau khi enqueue/chuyển việc cho worker |
| Latency của request ghi | Phụ thuộc latency backend | Thường thấp hơn ở caller |
| Throughput | Bị ảnh hưởng bởi thời gian phản hồi backend và concurrency | Có thể hấp thụ burst nhờ queue/worker |
| Lỗi backend | Có thể trả về trực tiếp trong luồng ghi | Có thể xuất hiện sau response ban đầu |
| Backpressure | Thường truyền rõ hơn về caller khi backend chậm | Phụ thuộc queue capacity và chính sách đầy queue |
| Rủi ro khi process dừng | Dữ liệu đang xử lý có thể thất bại; caller thường thấy lỗi nếu chưa ack | Dữ liệu chỉ nằm trong memory queue có thể mất |
| Quan sát lỗi | Response path và backend logs | Cần theo dõi cả worker, queue, retry và backend |

Không nên hiểu async là “ghi chắc chắn thành công ở nền”. Async chỉ mô tả cách tách thời điểm tiếp nhận công việc khỏi thời điểm hoàn tất ghi. Độ bền dữ liệu phụ thuộc queue có persistent hay không, retry có hoạt động hay không và worker có xác nhận kết quả cuối cùng hay không.

## 3. Ý nghĩa của phản hồi thành công ở chế độ sync

Trong mô hình sync, luồng ghi chờ backend phản hồi. Khi caller nhận success, điều đó thường có nghĩa thao tác ghi đã hoàn tất theo semantics mà storage adapter sử dụng. Đây là tín hiệu mạnh hơn enqueue success, nhưng vẫn cần hiểu backend đã xác nhận điều gì.

Với OpenSearch/Elasticsearch, một thao tác index hoặc bulk có thể có nhiều lớp kết quả:

1. Request HTTP/gRPC đến được endpoint.
2. Backend xử lý request và trả status.
3. Với bulk request, từng item được index/update/delete riêng.
4. Backend có thể báo một phần item thành công và một phần item thất bại.
5. Document được xác nhận ghi nhưng có thể chưa xuất hiện ngay trong search vì refresh chưa diễn ra.

Đối với Bulk API, HTTP 200 không tự động có nghĩa mọi item đều thành công. Cần kiểm tra trường báo lỗi tổng thể và status/error của từng item. Nếu adapter chỉ kiểm tra HTTP status mà bỏ qua item-level errors, caller có thể nhận success dù một phần span không được ghi.

Một response sync thành công nên được diễn giải là “storage adapter đã nhận xác nhận thành công theo contract của thao tác ghi”. Để kết luận trace có thể tìm kiếm, vẫn cần xác minh search visibility và truy vấn bằng trace ID.

## 4. Ý nghĩa của phản hồi thành công ở chế độ async

Trong mô hình async, caller có thể nhận success khi dữ liệu đã được đưa vào queue hoặc được worker tiếp nhận. Tại thời điểm đó, OpenSearch/Elasticsearch có thể chưa nhận request ghi.

Có thể chia các mốc:

- **Accepted:** thành phần async nhận dữ liệu và chấp nhận xử lý.
- **Queued:** dữ liệu đã nằm trong queue chờ worker.
- **Dispatched:** worker đã gửi request đến backend.
- **Indexed:** backend xác nhận document hoặc bulk item đã được ghi.
- **Searchable:** document đã có thể được tìm thấy qua search sau refresh.

Không phải mọi implementation đều expose đủ các trạng thái này cho caller. Một số implementation chỉ trả success/failure cho thao tác enqueue; trạng thái indexed được theo dõi qua logs, metrics hoặc worker result. Hãy đọc contract thực tế của adapter.

Nếu response success chỉ xác nhận enqueue, nó không chứng minh dữ liệu đã được ghi bền vững. Nếu queue là in-memory và tiến trình bị restart trước khi worker ghi xong, dữ liệu đang chờ có thể mất. Nếu queue persistent, durability tốt hơn nhưng vẫn phụ thuộc filesystem, checkpoint, flush, retry và khả năng phục hồi của queue implementation.

## 5. Vì sao response success chưa đồng nghĩa với search visibility?

OpenSearch/Elasticsearch tách thao tác ghi/index khỏi khả năng tìm kiếm tức thời. Document có thể đã được index thành công nhưng chưa xuất hiện trong kết quả search cho đến khi shard được refresh.

Các khái niệm cần phân biệt:

| Khái niệm | Ý nghĩa |
|---|---|
| Write accepted | Backend đã nhận request ghi |
| Item indexed | Item cụ thể đã được xử lý thành công |
| Refresh | Segment mới được mở để search có thể nhìn thấy document |
| Searchable | Document xuất hiện trong truy vấn search |
| Replicated | Bản sao shard được cập nhật theo chính sách replication |

Refresh là cơ chế làm dữ liệu mới có thể tìm kiếm. Nó khác với durability và khác với response của exporter. Tùy cấu hình backend, một write đã được xác nhận có thể cần chờ refresh interval trước khi xuất hiện trong Jaeger Query.

Một số API hỗ trợ yêu cầu refresh hoặc chờ refresh, nhưng ép refresh thường xuyên có thể làm giảm hiệu năng. Không nên thêm refresh sau từng trace chỉ để UI cập nhật tức thời nếu không có yêu cầu rõ ràng. Hãy cân bằng độ trễ hiển thị với throughput và chi phí indexing.

## 6. Bulk API và lỗi từng item

Jaeger storage adapter có thể gom nhiều span thành bulk request để tăng hiệu năng. Bulk request giúp giảm overhead mạng và tận dụng khả năng ghi theo lô của OpenSearch/Elasticsearch.

Tuy nhiên, một bulk response có thể chứa item thành công và item thất bại. Các nguyên nhân thường gặp:

- Mapping conflict do attribute có kiểu dữ liệu không nhất quán.
- Document quá lớn hoặc vượt giới hạn cấu hình.
- Rejected execution khi thread pool hoặc shard quá tải.
- Index read-only do disk watermark.
- Authentication/authorization lỗi với index hoặc alias.
- Index không tồn tại hoặc template/mapping chưa được áp dụng.
- Version conflict tùy operation và document ID strategy.

Ví dụ response minh họa:

~~~json
{
  "errors": true,
  "items": [
    { "index": { "status": 201 } },
    { "index": { "status": 400, "error": { "type": "mapper_parsing_exception" } } }
  ]
}
~~~

Trong ví dụ, HTTP response tổng thể có thể là 200 nhưng một item thất bại. Adapter phải đọc kết quả từng item và xác định retry được hay không. Lỗi mapping thường không tự hết khi retry; lỗi overload có thể retry sau backoff. Retry vô hạn với lỗi permanent sẽ làm queue tăng và gây áp lực lên backend.

## 7. Retry, backoff và nguy cơ ghi trùng

Khi backend tạm thời không khả dụng hoặc từ chối request vì quá tải, retry có thể giúp dữ liệu được ghi sau khi backend phục hồi. Một chính sách retry nên có:

- Phân loại lỗi retryable và non-retryable.
- Exponential backoff và jitter để tránh nhiều worker retry cùng lúc.
- Giới hạn số lần retry hoặc thời gian retry.
- Giới hạn queue và hành vi khi queue đầy.
- Metric cho số lần retry, retry exhausted và item bị drop.
- Cơ chế idempotency hoặc document ID ổn định nếu adapter hỗ trợ.

Retry có thể gửi lại một bulk request mà một phần item đã được ghi. Nếu thao tác không idempotent hoặc backend sinh document ID mới cho mỗi lần ghi, retry có thể tạo bản ghi trùng. Cách tránh phụ thuộc vào cách Jaeger storage adapter định danh span/document; không nên giả định mọi backend dùng cùng chiến lược ID.

Với lỗi từng item, retry nên nhắm đến item thất bại nếu implementation hỗ trợ. Gửi lại toàn bộ batch có thể đơn giản hơn nhưng phải hiểu hành vi duplicate và chi phí ghi lại các item đã thành công.

## 8. Queue và backpressure trong chế độ async

Queue giúp tách tốc độ tiếp nhận khỏi tốc độ ghi backend. Nếu ứng dụng gửi 20.000 span/giây trong khi OpenSearch chỉ xử lý 12.000 span/giây, queue có thể hấp thụ chênh lệch tạm thời. Nhưng nếu tốc độ đầu vào duy trì cao hơn đầu ra, queue sẽ tăng cho đến khi đầy.

Một mô hình đơn giản:

~~~text
OTLP receiver
     |
     v
Async queue -----> worker(s) -----> OpenSearch
     |                  |
     |                  +---- retry/backoff
     |
     +---- queue full -> reject/drop theo policy
~~~

Các chỉ số cần theo dõi:

- Queue size và queue utilization.
- Số item được enqueue và dequeue.
- Queue wait time.
- Worker throughput và số worker hoạt động.
- Backend request latency.
- Retry count, retry exhaustion và failed item count.
- Số span bị từ chối hoặc drop.
- Memory/disk được queue sử dụng.

Nếu queue tăng liên tục, tăng queue size chỉ trì hoãn thời điểm đầy; không giải quyết throughput deficit. Cần tìm bottleneck: backend indexing, shard distribution, bulk size, network, CPU, disk hoặc số worker. Tăng worker quá mức cũng có thể làm OpenSearch quá tải thêm.

## 9. Chọn sync hay async theo yêu cầu

Không có một mode tốt nhất cho mọi workload. Lựa chọn phụ thuộc mức độ cần xác nhận ghi ngay, tải ingest, khả năng chịu mất dữ liệu và độ trễ cho phép.

| Tình huống | Hướng cân nhắc | Lý do |
|---|---|---|
| Lưu lượng vừa phải, cần lỗi ghi phản hồi ngay | Sync | Caller có thể nhận lỗi backend trực tiếp hơn |
| Burst ngắn, backend có throughput ổn định sau burst | Async có queue | Queue hấp thụ chênh lệch tạm thời |
| Cần giảm latency của luồng ingest | Async | Tách caller khỏi thời gian backend ghi |
| Không chấp nhận mất dữ liệu đang chờ | Async chỉ khi queue persistent và recovery được xác minh; hoặc sync phù hợp | In-memory queue không đủ đảm bảo durability |
| Backend thường xuyên overload | Không đổi mode đơn thuần | Cần sửa capacity, shard, batch hoặc ingest rate |
| Cần debug lỗi mapping/item-level | Sync có thể dễ quan sát hơn | Lỗi có thể được trả gần với thao tác ghi, tùy adapter |

Khi so sánh, hãy đo cùng workload và cùng điều kiện backend. Ghi nhận p50/p95/p99 của ingest, span throughput, queue delay, backend latency, error rate và tỷ lệ trace truy vấn được sau một khoảng refresh phù hợp.

## 10. Cấu hình và xác minh write_mode

Tên field, vị trí cấu hình và semantics của write_mode phụ thuộc Jaeger v2 storage component được đóng gói. Không nên sao chép một YAML từ phiên bản hoặc plugin khác nếu schema hiện tại không hỗ trợ field đó.

Một cấu hình minh họa về mặt ý nghĩa:

~~~yaml
storage:
  backend: opensearch
  write_mode: sync  # hoặc async, nếu adapter hiện tại hỗ trợ
  queue:
    enabled: true
    capacity: 10000
~~~

Đây là pseudo-configuration để minh họa lựa chọn, không phải schema Jaeger v2 có thể chạy nguyên trạng. Cần kiểm tra tài liệu và schema của storage extension/exporter trong đúng binary. Một số adapter có thể dùng queue riêng hoặc không expose write_mode như một field trực tiếp; không tự thêm field không được hỗ trợ.

Quy trình xác minh cấu hình:

1. Xác định phiên bản Jaeger v2 và distribution đang chạy.
2. Kiểm tra component OpenSearch/Elasticsearch storage được đóng gói.
3. Xác nhận write_mode được hỗ trợ ở đúng component và có giá trị hợp lệ.
4. Kiểm tra queue có bật hay không, queue là memory hay persistent và capacity.
5. Xác định điều kiện trả success trong từng mode.
6. Kiểm tra retry, timeout và xử lý partial bulk failures.
7. Chạy thử với một trace ID biết trước và xác nhận dữ liệu trong backend.

## 11. Thử nghiệm semantics của response

Có thể kiểm chứng write_mode trong môi trường staging bằng các thử nghiệm có kiểm soát:

**Thử nghiệm A – backend khỏe**

- Gửi một tập trace có trace ID và span ID đã biết.
- Ghi thời điểm gửi, thời điểm nhận response và response status.
- Kiểm tra log/backend bulk result.
- Truy vấn theo trace ID sau refresh.
- So sánh span count và attributes.

**Thử nghiệm B – backend chậm**

- Tạo độ trễ có kiểm soát ở môi trường thử nghiệm.
- Đo caller latency trong sync và async.
- Theo dõi queue size và queue wait time ở async.
- Xác nhận response success xuất hiện trước hay sau backend indexing.
- Kiểm tra liệu backpressure có truyền về receiver hay queue tiếp tục tăng.

**Thử nghiệm C – backend từ chối ghi**

- Dùng index thử nghiệm có mapping không tương thích hoặc giới hạn tài nguyên được kiểm soát.
- Kiểm tra HTTP status và item-level bulk errors.
- Xác nhận sync trả lỗi theo contract.
- Xác nhận async ghi nhận lỗi ở worker, retry hoặc chuyển sang trạng thái thất bại.
- Kiểm tra số span thực tế có thể truy vấn.

**Thử nghiệm D – restart khi queue còn dữ liệu**

- Chỉ thực hiện trên môi trường thử nghiệm.
- Tạo backlog trong queue rồi restart Collector/Jaeger process.
- Kiểm tra dữ liệu còn lại sau restart.
- So sánh kết quả với queue in-memory và persistent queue nếu cả hai mode có hỗ trợ.
- Ghi nhận số span mất, retry hoặc được ghi sau phục hồi.

Không thực hiện các thử nghiệm gây lỗi trên production. Dùng index riêng, trace ID riêng và giới hạn tải để tránh ảnh hưởng dữ liệu thật.

## 12. Quan sát và cảnh báo

Một dashboard cho write path nên có tối thiểu các nhóm tín hiệu:

| Nhóm | Metric/log cần quan sát | Dấu hiệu bất thường |
|---|---|---|
| Ingest | Accepted/refused spans, OTLP request errors | Receiver không theo kịp hoặc upstream lỗi |
| Queue | Queue size, utilization, enqueue/dequeue, wait time | Queue tăng liên tục hoặc chạm capacity |
| Worker | Active workers, throughput, processing errors | Worker nghẽn hoặc dừng |
| Backend | Bulk latency, rejected requests, item failures | OpenSearch overload hoặc mapping lỗi |
| Retry | Retry count, backoff, exhausted retries | Backend lỗi kéo dài hoặc retry storm |
| Search | Query latency, refresh lag, trace lookup result | Write đã ack nhưng trace chưa searchable |
| Runtime | Memory, CPU, disk, restarts | Queue hoặc indexing gây cạn tài nguyên |

Tên metric cụ thể phụ thuộc component và phiên bản. Hãy dùng telemetry thực tế của Jaeger/Collector và OpenSearch exporter thay vì giả định tên metric giống nhau giữa các distribution.

Cảnh báo nên phân biệt:
- Queue utilization cao trong thời gian ngắn.
- Queue tăng liên tục dù traffic đã ổn định.
- Bulk item failures hoặc rejected requests tăng.
- Retry exhausted hoặc dropped spans khác 0.
- Backend write latency vượt ngưỡng.
- Trace được báo đã gửi nhưng không thể truy vấn sau thời gian refresh dự kiến.

## 13. Các lỗi thường gặp khi diễn giải response

| Hiện tượng | Diễn giải sai | Cách hiểu đúng |
|---|---|---|
| Async trả success | Trace đã được ghi bền vững | Có thể chỉ mới được enqueue; cần xác minh backend write |
| Sync trả success | Trace xuất hiện ngay trong search | Có thể cần refresh trước khi query thấy document |
| Bulk HTTP 200 | Tất cả span đều được ghi | Kiểm tra errors và từng item status |
| Queue đã nhận dữ liệu | Queue bảo đảm không mất dữ liệu | In-memory queue có thể mất khi process restart |
| Retry bật | Mọi lỗi đều sẽ tự phục hồi | Mapping/auth errors thường không retry thành công |
| Trace không tìm thấy ngay | Write thất bại | Kiểm tra refresh visibility và đúng index/alias |
| Queue lớn hơn thì an toàn hơn | Queue lớn giải quyết overload | Chỉ tăng thời gian hấp thụ; backlog vẫn tăng nếu throughput thiếu |
| Async nhanh hơn | Hệ thống end-to-end xử lý nhanh hơn | Caller latency có thể thấp hơn trong khi queue delay tăng |

## 14. Thực hành tốt

- Xác định rõ response success được trả ở tầng nào và điều kiện nào tạo ra response đó.
- Kiểm tra schema write_mode của đúng Jaeger v2 storage adapter; không dùng pseudo-config như cấu hình production.
- Với sync, kiểm tra cả backend status và partial bulk item failures.
- Với async, đo queue, worker, retry và backend write completion; không coi enqueue success là durable write.
- Chỉ dựa vào persistent queue khi đã xác minh khả năng phục hồi qua restart và giới hạn dung lượng.
- Phân loại lỗi retryable và permanent; dùng backoff, jitter và giới hạn retry.
- Theo dõi queue full, dropped spans, bulk errors, rejected requests và storage latency.
- Phân biệt write acknowledgment với refresh/search visibility.
- Dùng trace ID và span count đã biết để kiểm chứng dữ liệu sau ghi.
- Đo p95/p99, throughput và error rate với cùng workload trước khi chọn mode.
- Kiểm tra duplicate/retry semantics và document ID strategy của adapter.
- Thử backend outage, partial bulk failure và process restart trong staging trước khi triển khai rộng.

## 15. Tóm tắt

Sync thường chờ thao tác ghi backend trả kết quả trước khi phản hồi caller; async có thể phản hồi ngay sau khi queue hoặc worker tiếp nhận công việc, trong khi việc ghi OpenSearch/Elasticsearch diễn ra sau đó. Vì vậy, success ở sync và success ở async có thể mang ý nghĩa khác nhau. Cần xác định response được phát ra tại tầng nào, queue có persistent không và lỗi ghi nền được theo dõi ra sao.

Ngay cả khi backend xác nhận write thành công, document vẫn có thể chưa xuất hiện ngay trong search do refresh. Bulk API cũng có thể trả HTTP 200 nhưng một số item thất bại. Khi vận hành Jaeger v2, hãy xác minh item-level results, queue/retry, backend metrics và khả năng truy vấn trace theo ID. Chọn sync hay async dựa trên yêu cầu latency, throughput, backpressure và durability đã được kiểm thử trong đúng storage adapter/version.
