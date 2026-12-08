# Chạy kiểm thử tương đương, quan sát dữ liệu thiếu và chuẩn bị quay lui

Chuyển từ Jaeger v1 sang Jaeger v2 không nên được đánh giá chỉ bằng việc tiến trình mới khởi động hoặc giao diện Query mở được. Một migration chỉ đáng tin cậy khi hệ thống mới tiếp nhận trace, lưu dữ liệu, truy vấn và biểu diễn quan hệ span đáp ứng các tiêu chí vận hành đã thống nhất. Đồng thời, đội vận hành phải phát hiện được dữ liệu bị thiếu ở từng chặng và có thể quay lại đường xử lý cũ khi canary hoặc production cutover không đạt yêu cầu.

Jaeger v2 thay đổi cách đóng gói và cấu hình pipeline theo kiến trúc dựa trên OpenTelemetry Collector. Vì vậy, kiểm thử tương đương cần so sánh hành vi quan sát được qua các ranh giới ingest, processing, storage và query; không nên yêu cầu hai phiên bản có cấu hình nội bộ hoặc response byte-for-byte giống nhau. Mục tiêu là bảo toàn những đặc tính mà người dùng và hệ thống phụ thuộc: trace được nhận, span quan trọng còn nguyên, truy vấn trả kết quả đúng, độ trễ nằm trong ngân sách và lỗi dữ liệu có thể được phát hiện.

## 1. Xác định tiêu chí tương đương trước khi chạy thử

Trước khi triển khai Jaeger v2 song song, hãy ghi rõ những gì cần được giữ nguyên và những gì được phép thay đổi. Nếu không có tiêu chí, nhóm vận hành dễ kết luận migration thành công chỉ từ một vài trace mở được trong UI.

Các nhóm tiêu chí nên gồm:

| Nhóm | Điều cần xác minh | Bằng chứng |
|---|---|---|
| Ingest | Trace được nhận ở tốc độ và tỷ lệ lỗi chấp nhận được | Receiver counters, exporter result, trace fixture |
| Data fidelity | Trace ID, span ID, quan hệ cha/con, thời gian và metadata được bảo toàn | So sánh golden traces |
| Processing | Sampling, filtering, enrichment và batching có hành vi dự kiến | Pipeline metrics và test cases |
| Storage | Dữ liệu được ghi, giữ đúng retention và có thể đọc lại | Backend health, get-by-ID, search |
| Query | Search, trace detail, service/operation metadata hoạt động | API/UI test |
| Performance | Throughput, latency, queue và tài nguyên trong ngân sách | Load test và dashboard |
| Reliability | Restart, backend slowdown và retry không gây mất dữ liệu ngoài dự kiến | Failure injection có kiểm soát |
| Operations | Alert, runbook, access control và rollback đã sẵn sàng | Checklist và diễn tập |

Đặt ngưỡng định lượng trước khi thử nghiệm, ví dụ tỷ lệ trace fixture đọc lại thành công, mức chênh lệch span count được phép, p95 query latency, exporter failure rate và thời gian phát hiện mất dữ liệu. Giá trị cụ thể phải dựa trên SLO, tải hiện tại và yêu cầu lưu trữ của tổ chức; không dùng một ngưỡng chung cho mọi môi trường.

## 2. Lập baseline từ Jaeger v1

Baseline là dữ liệu tham chiếu để so sánh với Jaeger v2. Thu thập baseline trong một khoảng thời gian đại diện, bao gồm giờ bình thường, giờ cao điểm và một số tình huống lỗi đã biết.

Nên ghi lại:

- Phiên bản Jaeger v1 và cấu hình Agent/Collector/Query đang chạy.
- Các protocol ingest được sử dụng và tỷ lệ traffic theo từng protocol.
- Số span nhận, gửi thành công, retry, drop và lỗi theo từng chặng nếu có metric.
- Throughput theo spans/s và bytes/s.
- Export latency, query latency và storage write latency.
- Queue size, consumer lag và mức sử dụng CPU/memory.
- Sampling rules và tỷ lệ trace được giữ.
- Retention, index pattern, template và storage capacity.
- Các truy vấn thường dùng: service, operation, time range, tags và trace ID.
- Những loại trace có ý nghĩa nghiệp vụ hoặc phục vụ điều tra incident.

Không chỉ lấy số liệu trung bình. Phân vị p50/p95/p99, burst traffic và thời gian backend chậm thường cho thấy giới hạn mà số trung bình che khuất.

## 3. Tạo bộ golden traces có thể lặp lại

Golden traces là tập trace mẫu có cấu trúc và kết quả mong đợi đã biết. Chúng giúp kiểm tra data fidelity sau mỗi lần thay đổi cấu hình hoặc phiên bản.

Một bộ mẫu nên có:

- Trace một service với một server span.
- Trace nhiều service có parent-child rõ ràng.
- Trace có client span và server span cho cùng một lời gọi.
- Trace có error status và exception event.
- Trace có attributes ở Resource, Instrumentation Scope và Span.
- Trace có links hoặc messaging spans.
- Trace có thời lượng dài và span lồng nhau.
- Trace có nhiều service/resource trong cùng một trace.
- Trace gần ranh giới sampling hoặc filtering.
- Trace có timestamp ở các thời điểm khác nhau để kiểm tra time range.

Với mỗi fixture, lưu trace ID, tập span ID, parent span ID, tên operation, span kind, start/end time, status và các attributes quan trọng. Giữ fixture ở định dạng được công cụ test hỗ trợ và không đưa dữ liệu cá nhân hoặc bí mật vào corpus.

Nếu gửi cùng một trace ID đến hai hệ thống, hãy giữ hai storage backend tách biệt. Tránh ghi cả v1 và v2 vào chung một storage index nếu không có thiết kế chống ghi đè và duplicate rõ ràng.

## 4. So sánh dữ liệu theo ngữ nghĩa, không chỉ theo số lượng

Tổng số span bằng nhau chưa đủ chứng minh hai hệ thống tương đương. Một hệ thống có thể nhận đủ span nhưng làm mất parent relationship, status hoặc resource attributes.

Đối với từng golden trace, so sánh:

| Trường | Cách xác minh |
|---|---|
| trace_id | Cùng định danh trace trong hệ thống thử nghiệm |
| span_id | Tập span ID phải khớp theo fixture |
| parent_span_id | Quan hệ cha/con được dựng đúng |
| name và kind | Operation và loại span phù hợp |
| start/end time | Timestamp và duration nằm trong sai số đã chấp nhận |
| status | Lỗi/thành công được biểu diễn đúng |
| attributes | Các key/value quan trọng còn nguyên |
| events | Exception và sự kiện cần điều tra còn hiện diện |
| links | Quan hệ bất đồng bộ không bị mất |
| Resource/Scope | Service identity và instrumentation context được bảo toàn |

Có thể chuẩn hóa các trường không có cùng biểu diễn giữa hai API trước khi so sánh. Ví dụ, Jaeger v1 và v2 có thể biểu diễn một số metadata theo cấu trúc khác nhau; điều cần so là ý nghĩa, không phải JSON serialization giống từng ký tự.

Đặt rõ trường nào bắt buộc khớp, trường nào có thể biến đổi hợp lệ, chẳng hạn resource attribute được chuẩn hóa hoặc tên operation do instrumentation mới phát ra. Mọi ngoại lệ phải được ghi nhận và được chủ sở hữu dữ liệu chấp thuận.

## 5. Kiểm thử ingest bằng workload replay

Workload replay gửi lại một tập telemetry có kiểm soát vào pipeline mới để đo hành vi trong điều kiện có thể lặp lại. Có thể dùng fixture, traffic capture đã được làm sạch hoặc workload generator tạo trace theo phân phối gần thực tế.

Khi replay:

1. Dùng môi trường riêng và storage riêng.
2. Ghi lại tốc độ gửi theo spans/s và bytes/s.
3. Gửi lần lượt workload cơ bản, workload burst và workload có lỗi.
4. Theo dõi receiver accepted/refused, processor errors và exporter failures.
5. Đợi pipeline flush theo thời gian đã xác định.
6. Query lại trace ID fixture và so sánh span-level fields.
7. Lặp lại với tải tăng dần đến ngưỡng mục tiêu.

Nếu replay cùng trace ID nhiều lần, backend có thể ghi đè hoặc tạo duplicate tùy storage adapter và document identity. Dùng namespace fixture hoặc trace ID mới theo từng lượt nếu cần đo throughput mà không làm kết quả bị nhiễu.

Không dùng dữ liệu production có thông tin nhạy cảm làm replay corpus nếu chưa được xử lý theo chính sách dữ liệu. Không chạy workload gây quá tải trên production chỉ để tìm giới hạn bằng cách làm đầy storage.

## 6. So sánh ingest và pipeline processing

Jaeger v1 và Jaeger v2 có thể khác cách tổ chức receiver, processor và exporter. Vì vậy, lập bảng ánh xạ chức năng thay vì cố gắng chuyển nguyên cấu hình cũ sang cấu hình mới.

Kiểm tra các câu hỏi:

- Mọi protocol client đang dùng có được hỗ trợ ở đường ingest mới không?
- Receiver có cùng semantics đối với batch, metadata và lỗi không?
- Processor có thay đổi thứ tự hoặc cách xử lý attributes không?
- Sampling và filtering được đặt ở vị trí nào?
- Batch timeout và batch size có làm thay đổi latency không?
- Exporter retry và queue overflow có hành vi phù hợp không?
- Partial failure có được phản ánh trong metrics/logs không?

Với Jaeger v2, component khả dụng phụ thuộc distribution và cách build Collector. Không giả định mọi receiver/exporter của Collector đều được đóng gói trong binary. Xác minh component và schema theo đúng phiên bản trước khi coi một pipeline là tương đương.

## 7. Kiểm tra sampling và filtering

Sampling là một nguyên nhân phổ biến khiến số trace ở hai phiên bản khác nhau. So sánh số span mà không tính đến sampling policy có thể dẫn đến kết luận sai.

Tạo các trường hợp thử riêng:

- Trace chắc chắn được giữ theo rule.
- Trace dự kiến bị loại.
- Trace có lỗi được ưu tiên giữ nếu policy thiết kế như vậy.
- Trace chậm vượt ngưỡng tail sampling nếu có.
- Trace có nhiều service để kiểm tra quyết định nhất quán.
- Trace đến không đầy đủ hoặc thiếu root span.

Ghi lại sampling decision ở SDK/Collector và vị trí processor áp dụng sampling. Head sampling ở SDK loại trace trước khi Jaeger nhận; tail sampling trong Collector có thể chờ đủ dữ liệu để đưa ra quyết định. Thay đổi vị trí sampling giữa v1 và v2 có thể làm khác số trace được giữ, dù ứng dụng gửi cùng workload.

Không kết luận mất dữ liệu chỉ từ tỷ lệ trace giảm nếu sampling policy đã thay đổi. Ngược lại, không dùng sampling để giải thích mọi trace thiếu nếu golden trace thuộc nhóm bắt buộc được giữ.

## 8. Quan sát dữ liệu thiếu theo từng ranh giới

Để phát hiện mất trace, cần đo dữ liệu ở nhiều điểm thay vì chỉ nhìn kết quả Query UI.

Một mô hình đối chiếu:

~~~text
Application / SDK
      |
      | spans created / sampled
      v
OTLP receiver
      |
      | accepted / refused
      v
Processors
      |
      | filtered / transformed
      v
Exporter queue
      |
      | enqueued / retry / dropped
      v
Storage backend
      |
      | write success / rejection
      v
Query service
      |
      | get-by-ID / search result
      v
Operator verification
~~~

Mỗi ranh giới có thể làm thay đổi số lượng:

- SDK sampling có thể không export trace.
- Context propagation lỗi có thể tạo trace rời rạc.
- Receiver có thể từ chối request hoặc batch.
- Processor có thể filter hoặc drop span.
- Queue có thể đầy hoặc mất dữ liệu khi restart nếu chỉ ở memory.
- Exporter có thể retry hết hạn hoặc gặp partial write.
- Storage có thể từ chối document hoặc chưa index để search.
- Query có thể lọc sai time range, tenant hoặc index pattern.
- Retention có thể xóa dữ liệu cũ.

Để khoanh vùng, ghi nhận số liệu trước và sau mỗi chặng nếu component expose. Nếu chỉ có receiver accepted và Query result count, không thể xác định chính xác dữ liệu mất ở bước nào; cần bổ sung instrumentation hoặc trace fixture có định danh.

## 9. Phân biệt mất dữ liệu với chưa thể truy vấn

Một trace không xuất hiện trong UI chưa chắc đã bị mất. Có thể trace đã được ghi nhưng chưa searchable, query đang dùng sai filter hoặc dữ liệu nằm ngoài retention/index scope.

Phân biệt các trạng thái:

| Trạng thái | Dấu hiệu | Kiểm tra tiếp |
|---|---|---|
| Chưa được export | SDK/Collector không gửi trace | Sampling, SDK exporter và network |
| Receiver từ chối | Refused/error counter tăng | Protocol, payload, auth, rate limit |
| Đang chờ trong queue | Queue occupancy/lag tăng | Worker throughput và backend health |
| Export thất bại | Retry/error/drop tăng | Storage response, TLS, mapping và permissions |
| Đã ghi nhưng chưa searchable | Get-by-ID hoặc backend document tồn tại nhưng search chưa thấy | Refresh/indexing delay và alias |
| Bị query filter loại | Trace tồn tại nhưng điều kiện search không khớp | Timezone, service, tags và tenant |
| Hết retention | Dữ liệu cũ không còn trong index/archive | Lifecycle và archive retrieval |
| Thực sự bị mất | Không có ở các ranh giới downstream sau thời gian flush, không thể phục hồi | Đối chiếu counters, logs và fixture |

Dùng get-by-trace-ID và search theo service/time như hai kiểm tra riêng. Nếu get-by-ID thành công nhưng search không thấy, điều tra metadata index, mapping và query filters thay vì kết luận trace đã mất.

## 10. Thiết kế canary hoặc shadow traffic

Canary đưa một phần workload thật qua Jaeger v2 trước khi chuyển toàn bộ. Shadow traffic gửi bản sao telemetry đến hệ thống mới để quan sát hành vi mà không thay đổi đường truy vấn chính.

Một chiến lược có thể gồm:

1. Bắt đầu bằng golden fixtures trong môi trường test.
2. Chuyển một nhóm service ít rủi ro sang v2.
3. Hoặc mirror một tỷ lệ telemetry đã kiểm soát đến v2.
4. Giữ v1 làm hệ thống phục vụ chính trong giai đoạn so sánh.
5. So sánh ingest rate, exporter errors, span completeness và query latency.
6. Tăng tỷ lệ canary theo các mốc đã phê duyệt.
7. Chỉ cutover khi đủ thời gian quan sát giờ cao điểm và failure cases.

Shadow copy có thể nhân đôi lượng telemetry, tăng chi phí network và storage. Nếu gửi cùng trace đến cả hai backend, dùng hai storage độc lập và đảm bảo không có đường ghi chéo. Nếu có PII hoặc dữ liệu nhạy cảm, bản sao vẫn phải tuân thủ chính sách truy cập và retention.

Canary theo service hoặc namespace thường dễ kiểm soát hơn canary theo tỷ lệ ngẫu nhiên khi cần đối chiếu kết quả nghiệp vụ. Chọn cách phân luồng phù hợp khả năng routing hiện tại.

## 11. So sánh Query API và trải nghiệm điều tra

Sau khi xác nhận ingest, kiểm tra các luồng đọc mà người dùng thực sự sử dụng:

- Lấy trace theo ID.
- Search theo service và operation.
- Search theo time range.
- Filter theo duration, status và attributes được index.
- Service/operation listing.
- Dependency information nếu deployment sử dụng.
- Mở trace detail và dựng timeline.
- Xem events, links, resource và instrumentation scope.

Jaeger v1 và v2 có thể khác API, response model hoặc UI behavior. Kiểm tra client tích hợp, dashboard link và automation đang gọi API cũ. Không giả định endpoint hoặc protobuf contract giữ nguyên chỉ vì cả hai hệ thống đều được gọi là Jaeger.

So sánh kết quả theo mục tiêu điều tra: người vận hành có tìm được cùng trace, thấy cùng span quan trọng và xác định đúng service chậm hay không. Nếu UI thay đổi hợp lệ, ghi lại khác biệt thay vì ép giao diện phải giống hệt.

## 12. Đo hiệu năng trong điều kiện tương đương

So sánh performance cần dùng workload, thời lượng và tài nguyên gần tương đương. Ghi lại cấu hình CPU/memory, replica count, backend capacity, index settings, network và sampling.

Các chỉ số nên theo dõi:

- Ingest spans/s và bytes/s.
- Receiver refused requests và processing errors.
- Export success/failure, retry và queue occupancy.
- Storage write latency và rejection.
- Query p50/p95/p99 theo loại request.
- CPU, memory, GC/runtime và restart count.
- Backend heap, disk, shard health và rejected searches.
- Consumer lag nếu Kafka buffering được dùng.

Không so sánh một v1 chạy trên cluster lớn với v2 chạy trên resource nhỏ rồi kết luận chênh lệch là do phiên bản. Cần ghi rõ khác biệt hạ tầng và normalize kết quả theo resource/traffic khi phù hợp.

## 13. Xác định điều kiện dừng canary

Trước khi tăng tỷ lệ traffic, định nghĩa ngưỡng dừng rõ ràng. Ví dụ:

- Trace fixture bắt buộc bị thiếu span.
- Exporter drop hoặc permanent failure vượt ngưỡng.
- Queue tăng liên tục và không catch up.
- p95 query latency vượt ngân sách trong thời gian xác định.
- Storage backend xuất hiện rejection hoặc shard health không đạt.
- Error rate của ingest tăng so với baseline.
- Có dấu hiệu truy cập chéo tenant hoặc dữ liệu nhạy cảm.
- Alert/metrics không đủ để phát hiện mất dữ liệu.

Một ngưỡng cần có cửa sổ đánh giá và điều kiện loại trừ để tránh rollback vì một spike ngắn không đáng kể. Nhưng lỗi integrity hoặc security nghiêm trọng nên có thể kích hoạt dừng ngay, không chờ cửa sổ thống kê.

Ghi rõ ai có quyền dừng canary, ai quyết định rollback và kênh liên lạc trong change window. Không để quyết định quay lui phụ thuộc vào một người không có quyền vận hành hệ thống.

## 14. Chuẩn bị rollback trước khi cutover

Rollback chỉ khả thi nếu hệ thống cũ còn đủ điều kiện phục vụ. Trước khi chuyển chính thức:

- Giữ cấu hình Jaeger v1 và image/version đã biết hoạt động.
- Giữ storage nguồn hoặc snapshot có thể restore.
- Giữ credential, certificate và network path của hệ thống cũ.
- Xác nhận client/SDK có thể chuyển lại endpoint.
- Ghi lại DNS, routing, config revision và thời điểm cutover.
- Giữ dashboard và alert của v1 trong rollback window.
- Có bản sao cấu hình v2 trước và sau thay đổi.
- Xác định cách xử lý trace chỉ được ghi ở v2 sau cutover.

Không xóa backend v1 hoặc index lịch sử ngay sau khi v2 bắt đầu nhận traffic. Cần duy trì trong thời gian rollback được phê duyệt, đồng thời kiểm soát retention và chi phí.

## 15. Những giới hạn của dual-write và rollback dữ liệu

Ghi đồng thời vào v1 và v2 giúp so sánh nhưng không tự bảo đảm nhất quán. Hai pipeline có thể có sampling, retry, queue và storage mapping khác nhau. Một bên ghi thành công trong khi bên kia thất bại là tình huống partial success bình thường cần theo dõi.

Nếu v2 đã nhận trace mới rồi phải quay lại v1, các trace phát sinh trong thời gian v2 hoạt động có thể không tồn tại ở storage v1. Đổi endpoint trở lại không tự chuyển dữ liệu đó. Phải quyết định trước:

- Chấp nhận khoảng thiếu dữ liệu và ghi rõ thời gian bị ảnh hưởng.
- Export/replay phần trace còn thiếu vào hệ thống cũ bằng công cụ đã kiểm thử.
- Duy trì read-only access tới v2 trong thời gian chuyển tiếp.
- Hoặc dùng một chiến lược lưu song song có reconciliation đã thiết kế.

Replay có thể tạo duplicate hoặc làm thay đổi timestamp/metadata tùy công cụ. Chỉ thực hiện khi có cách xác định dữ liệu đã ghi và semantics idempotency rõ ràng.

## 16. Runbook rollback

Một runbook ngắn nên mô tả hành động cụ thể theo thứ tự:

1. Kích hoạt rollback theo ngưỡng hoặc quyết định của incident commander.
2. Dừng tăng tỷ lệ traffic vào Jaeger v2.
3. Chuyển ingest endpoint/routing về v1 theo cấu hình đã chuẩn bị.
4. Xác nhận receiver v1 nhận lại trace và exporter/storage hoạt động.
5. Kiểm tra Query v1 bằng golden trace ID và trace mới.
6. Giữ v2 ở chế độ cần thiết để điều tra hoặc đọc dữ liệu phát sinh trong giai đoạn canary.
7. Ghi nhận timestamp bắt đầu/kết thúc rollback và khoảng dữ liệu có thể thiếu.
8. Đối chiếu queue, retry, offsets và exporter failures ở cả hai phía.
9. Không xóa dữ liệu v2 cho đến khi quyết định reconciliation và retention được phê duyệt.
10. Ghi lại nguyên nhân, bằng chứng và điều kiện cần khắc phục trước lần thử tiếp theo.

Thứ tự chuyển routing có thể khác tùy client, gateway, DNS và deployment. Kiểm thử runbook trong staging trước production để biết thời gian propagation và các bước cần quyền quản trị.

## 17. Các lỗi thường gặp khi so sánh v1 và v2

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| V2 nhận ít span hơn v1 | Sampling/filtering hoặc receiver mapping khác | So sánh policy và counters từng chặng |
| Trace có đủ span nhưng cây bị đứt | Parent context hoặc span ID bị thay đổi/mất | So sánh parent_span_id và propagation |
| V2 ghi thành công nhưng UI không thấy | Query index pattern, refresh hoặc filter sai | Get-by-ID, kiểm tra alias và query config |
| Trace ID có nhưng thiếu events/attributes | Serialization, processor hoặc mapping khác | So sánh golden trace ở cấp field |
| Số trace khác nhau khi dual-write | Retry, sampling hoặc duplicate semantics | Đối chiếu fixture IDs và delivery behavior |
| Queue v2 tăng liên tục | Backend throughput thấp hơn ingest | Kiểm tra worker, storage capacity và retry |
| Query v2 chậm hơn | Index/shard/resource hoặc query behavior khác | Dùng cùng workload và phân tích backend metrics |
| Không phát hiện được trace bị drop | Thiếu metrics tại ranh giới pipeline | Bổ sung counters/logs và golden fixtures |
| Rollback xong thiếu trace mới | Trace chỉ được ghi ở v2 sau cutover | Reconcile/replay hoặc giữ read-only v2 |
| Dashboard alert sai sau migration | Metric name/labels/semantics thay đổi | Cập nhật query và xác minh alert với fixture |

## 18. Checklist nghiệm thu migration

Trước khi đóng migration, xác nhận:

- [ ] Golden trace corpus đã được chạy trên v1 và v2.
- [ ] Các trường bắt buộc của span được so sánh và đạt tiêu chí.
- [ ] Ingest, processor, exporter và storage errors có thể quan sát.
- [ ] Sampling/filtering behavior đã được kiểm tra.
- [ ] Search và get-by-ID hoạt động với trace lịch sử.
- [ ] Service/operation metadata và query filters hoạt động.
- [ ] Performance đạt ngân sách ở tải đại diện và burst.
- [ ] Canary đã chạy qua khoảng thời gian quan sát được phê duyệt.
- [ ] Ngưỡng dừng và người có quyền rollback đã được xác định.
- [ ] Cấu hình, storage và credential v1 vẫn có thể phục hồi.
- [ ] Dữ liệu phát sinh sau cutover có phương án giữ hoặc reconcile.
- [ ] Dashboard, alert, runbook và quyền truy cập đã được cập nhật.
- [ ] Chủ sở hữu nghiệp vụ và vận hành chấp thuận kết quả.

## 19. Thực hành tốt

- Định nghĩa tiêu chí tương đương trước khi triển khai v2.
- Duy trì baseline từ v1 gồm throughput, latency, errors, queue và query behavior.
- Tạo golden traces có trace ID và span-level expectations rõ ràng.
- So sánh ngữ nghĩa dữ liệu thay vì so sánh serialization byte-for-byte.
- Replay workload trong môi trường tách biệt và kiểm soát duplicate.
- Đo ở nhiều ranh giới để xác định dữ liệu mất tại SDK, receiver, processor, queue, exporter hay storage.
- Phân biệt trace chưa searchable với trace thực sự bị mất.
- Kiểm tra sampling/filtering và component availability theo Jaeger v2 distribution.
- Dùng canary/shadow traffic với storage độc lập và quyền truy cập tương ứng.
- Định nghĩa ngưỡng dừng, rollback owner và thời gian rollback trước cutover.
- Giữ v1 và dữ liệu nguồn trong rollback window.
- Chuẩn bị reconciliation cho trace chỉ được ghi ở v2.
- Diễn tập rollback và xác minh cả ingest lẫn query sau khi quay lại.

## 20. Tóm tắt

Migration Jaeger v1 sang v2 cần được kiểm chứng bằng dữ liệu và hành vi quan sát được, không chỉ bằng trạng thái Ready của tiến trình. Golden traces và workload replay giúp so sánh ingest, processing, span relationships, attributes, query và performance. Metrics tại từng ranh giới giúp phân biệt sampling, filtering, queue backlog, exporter failure, storage rejection và search visibility delay.

Canary hoặc shadow traffic cho phép tăng dần phạm vi sử dụng trong khi giữ hệ thống cũ làm điểm phục hồi. Trước cutover, phải xác định ngưỡng dừng, người quyết định rollback, cấu hình và storage v1 cần giữ, cùng cách xử lý trace chỉ xuất hiện ở v2. Chỉ đóng migration khi trace lịch sử và trace mới đều đọc được, dữ liệu quan trọng không bị thiếu ngoài dự kiến, hiệu năng đạt ngân sách và runbook quay lui đã được kiểm chứng.
