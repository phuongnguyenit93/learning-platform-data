# Giới hạn cardinality, sampling và chi phí telemetry

Telemetry giúp quan sát CPU, heap, off-heap, thread, file descriptor, socket, connection pool và queue, nhưng bản thân hệ thống quan sát cũng tiêu thụ CPU, memory, network, storage và chi phí vận hành. Nếu mỗi request tạo metric label theo request ID, user ID hoặc URL chứa ID động, số time series có thể tăng rất nhanh. Nếu scrape quá dày, giữ mọi log và trace, dữ liệu có thể vượt ngân sách ingest và retention trước khi đội vận hành kịp sử dụng.

Thiết kế telemetry cần kiểm soát ba yếu tố: cardinality của metric và thuộc tính được index, sampling/aggregation để chọn dữ liệu cần giữ, và ngân sách chi phí từ ứng dụng đến backend. Mục tiêu là giữ đủ tín hiệu cho SLO, cảnh báo và điều tra sự cố, đồng thời giới hạn dữ liệu trùng lặp, giá trị không hữu hạn và nội dung ít giá trị. Không áp dụng một tỷ lệ sampling chung cho mọi loại dữ liệu: metric SLO thường cần thống kê đầy đủ, trace có thể sampling theo policy, còn audit/security event phải tuân thủ yêu cầu lưu giữ riêng.

## 1. Ba nguồn chi phí telemetry

Một pipeline quan sát thường có ba loại dữ liệu chính:

| Loại | Dữ liệu | Chi phí nổi bật |
| --- | --- | --- |
| Metrics | Gauge, counter, histogram, summary | Time series, samples ingest, label index, query |
| Logs | Sự kiện có timestamp và fields | Event volume, bytes ingest, parsing, indexing, retention |
| Traces | Trace/span và attributes | Span volume, buffering, indexing/search, storage và export |

Ngoài backend, agent/exporter/collector cũng tiêu thụ tài nguyên:
- CPU để instrument, serialize, batch, compress và export.
- Heap/native memory để buffer telemetry.
- Network để gửi dữ liệu.
- File descriptor và disk buffer khi backend không khả dụng.
- Thread hoặc worker để xử lý export.
- CPU/memory của backend để ingest, index, compact và query.

Telemetry cần được thiết kế như một workload có quota và backpressure. Nếu exporter bị chậm, queue telemetry không được phép chiếm hết heap hoặc block request thread.

## 2. Cardinality là gì?

Với metrics có label, một time series được xác định bởi metric name và một tập label/value cụ thể. Thay đổi bất kỳ label value nào có thể tạo một series mới.

Ví dụ:
- resource_pool_active{pool="primary-db", instance="api-1"}
- resource_pool_active{pool="primary-db", instance="api-2"}

Đây là hai time series khác nhau. Nếu thêm label user_id với hàng triệu giá trị, số series có thể tăng theo số user xuất hiện.

### 2.1. Cardinality của một metric family

Cardinality là số tổ hợp label/value thực tế được quan sát cho một metric family. Ước lượng thô:

~~~text
series count
    ≈ product(cardinality of each label dimension)
~~~

Nếu metric có:
- 20 instance.
- 30 route template.
- 4 HTTP method.
- 6 status code group.

Số tổ hợp tối đa theo lý thuyết là:

~~~text
20 × 30 × 4 × 6 = 14,400 label sets
~~~

Nếu đây là classic histogram có 12 bucket hữu hạn, còn có bucket +Inf, sum và count. Một label set có thể tạo khoảng 15 series:

~~~text
14,400 × 15 = 216,000 time series
~~~

Đây là ví dụ cho một histogram family. Nhiều metric family khác có thể nhân thêm chi phí. Cardinality thực tế thường thấp hơn tích tối đa nếu không phải mọi tổ hợp đều xuất hiện, nhưng không nên dựa vào điều đó để thiết kế.

### 2.2. Cardinality cộng dồn qua service và replica

Nếu mỗi replica xuất metric riêng, số series thường tăng theo số replica. Autoscaling, rolling deployment và pod churn có thể tạo thêm series mới theo thời gian, đặc biệt khi label chứa pod UID hoặc instance ID thay đổi.

Một metric có 10.000 series ở 5 replica có thể tăng đáng kể khi scale lên 20 replica. Backend còn phải xử lý series cũ trong lookback/retention window dù instance đã biến mất.

### 2.3. Cardinality không đồng nghĩa sample volume

Hai hệ thống có cùng số active series vẫn có thể có sample volume khác nhau nếu scrape interval khác nhau.

~~~text
samples per second
    ≈ active time series / scrape interval in seconds
~~~

Ví dụ 100.000 series scrape mỗi 15 giây:

~~~text
100,000 / 15 ≈ 6,667 samples/second
~~~

Nếu scrape mỗi 5 giây, volume tăng lên khoảng 20.000 samples/second dù cardinality không đổi.

Cần quản lý cả active series, samples/second và số series mới tạo mỗi ngày.

## 3. Thiết kế label có cardinality hữu hạn

Label nên mô tả một chiều phân tích có tập giá trị nhỏ và ổn định:
- service.
- environment.
- region/cluster.
- resource type.
- pool/executor name lấy từ cấu hình.
- dependency name trong danh sách kiểm soát.
- operation class.
- HTTP method.
- status code group.
- result/reason enum hữu hạn.

### 3.1. Những label cần tránh

Không đưa các giá trị có thể gần như duy nhất cho mỗi request hoặc user vào metric labels:
- Request ID, trace ID hoặc span ID.
- User ID, email, account ID hoặc session ID.
- Raw URL/path có resource ID.
- SQL query text hoặc parameter.
- Exception message.
- File path tùy ý.
- Socket address/ephemeral port.
- Arbitrary tenant ID khi tenant có số lượng lớn và thay đổi liên tục.
- Payload hash hoặc resource handle.

Những giá trị này làm series count tăng nhanh và có thể chứa dữ liệu nhạy cảm.

### 3.2. Chuẩn hóa route

Dùng route template thay vì URL thực:

~~~text
/api/orders/{orderId}
~~~

Không dùng:

~~~text
/api/orders/8f32a9c1-...
~~~

Route template tạo một giá trị hữu hạn cho mọi request thuộc cùng endpoint. Nếu framework không expose template, chuẩn hóa path trước khi ghi metric và có fallback như unknown_route; không cố tạo label từ raw path.

### 3.3. Chuẩn hóa exception và error reason

Không dùng exception message làm label vì message có thể chứa ID, SQL, path hoặc nội dung biến động. Dùng class hoặc enum đã giới hạn:

~~~text
error_type="timeout"
error_type="connection_refused"
error_type="rejected"
error_type="validation"
error_type="unknown"
~~~

Exception stack trace và message chi tiết nên ở log có kiểm soát, không ở metric label.

### 3.4. Giới hạn số giá trị cấu hình

Pool name, executor name và dependency name cũng có thể tạo cardinality nếu ứng dụng cho phép đặt tùy ý. Dùng tên cấu hình đã đăng ký, giới hạn số pool/executor và không lấy tên do caller gửi lên làm label.

### 3.5. Label có giá trị nhưng không nên đưa mọi chiều vào mọi metric

Không phải metric nào cũng cần route, tenant, region, dependency và result cùng lúc. Chọn chiều cần thiết cho quyết định vận hành. Một metric heap process thường không cần route; connection acquire latency cần pool/dependency, có thể cần operation class nhưng không cần user ID.

## 4. Histogram và chi phí bucket

Histogram hữu ích cho latency, queue wait, acquire duration và payload size vì có thể tổng hợp phân phối qua nhiều instance. Nhưng classic histogram tạo nhiều series cho mỗi label set.

### 4.1. Classic histogram

Một histogram với N bucket boundary hữu hạn thường expose:
- N bucket series hữu hạn.
- Một bucket +Inf.
- Một sum series.
- Một count series.

Tổng số series cho mỗi label set xấp xỉ N + 3.

Nếu có 20 bucket boundary hữu hạn, mỗi label set tạo khoảng 23 series. Nếu metric có 50.000 label sets, một histogram family có thể tạo khoảng 1,15 triệu series.

### 4.2. Chọn bucket theo SLO

Không cần bucket dày đồng đều trên toàn miền. Chọn boundary quanh các ngưỡng có ý nghĩa:
- Pool acquire timeout budget.
- HTTP latency SLO.
- Queue wait deadline.
- GC pause threshold.
- Cleanup duration.
- Payload size bands.

Ví dụ latency SLO là 200 ms, có thể cần bucket dày quanh 50, 100, 150, 200 và 300 ms hơn là hàng chục bucket ở các khoảng rất dài ít được quan tâm.

Bucket boundaries cần nhất quán giữa instance để aggregation có ý nghĩa. Thay đổi bucket schema cần xem xét tác động đến series count và continuity của query.

### 4.3. Histogram hay summary?

| Loại | Ưu điểm | Hạn chế |
| --- | --- | --- |
| Histogram | Aggregate được qua replicas; backend tính quantile | Classic buckets tăng series count |
| Summary | Có thể tính quantile ở client | Quantile thường không aggregate chính xác giữa replicas |
| Native histogram | Có thể biểu diễn phân phối với số series thấp hơn classic histogram | Phụ thuộc backend, exporter và query compatibility |

Chọn loại được backend hỗ trợ và có thể dùng cho SLO. Không bật percentile histogram cho mọi Timer nếu không có nhu cầu truy vấn rõ.

### 4.4. Chỉ histogram các metric cần phân phối

Nên ưu tiên:
- Request duration.
- Queue wait.
- Connection acquire.
- Connection lease.
- Dependency latency.
- GC pause.
- Cleanup duration.

Một gauge count hoặc counter event không cần histogram. Với payload size, có thể dùng histogram nếu cần phân phối; nếu chỉ cần biết tổng pending bytes thì gauge byte budget đơn giản hơn.

## 5. Lập cardinality budget

Cardinality budget đặt giới hạn dự kiến cho mỗi service hoặc nhóm metric. Budget phải được tính trước khi thêm label hoặc metric family.

### 5.1. Bảng dự toán

| Thành phần | Câu hỏi |
| --- | --- |
| Metric families | Có bao nhiêu metric name được export? |
| Label dimensions | Mỗi metric cần những label nào? |
| Values per label | Tập giá trị lớn nhất của mỗi chiều là bao nhiêu? |
| Histogram buckets | Bao nhiêu bucket +Inf/sum/count? |
| Replicas/instances | Có bao nhiêu target đồng thời? |
| Churn | Pod/instance thay đổi bao nhiêu lần trong ngày? |
| Scrape interval | Mỗi series tạo bao nhiêu sample mỗi giây? |
| Retention | Sample được lưu bao lâu? |

### 5.2. Ước lượng samples trong ngày

~~~text
daily samples
    ≈ active series × 86,400 / scrape interval seconds
~~~

Với 100.000 series scrape mỗi 15 giây:

~~~text
100,000 × 86,400 / 15
= 576,000,000 samples/day
~~~

Đây là số sample thô trước khi tính compression, downsampling hoặc filtering. Backend có thể tính phí theo active series, samples ingest, bytes hoặc combination.

### 5.3. Ngân sách không chỉ là một con số toàn service

Tạo budget theo:
- Service.
- Environment.
- Metric family.
- Team/owner.
- Criticality.
- Backend/tenant.
- Cost center nếu có.

Một service có thể được cấp ngân sách lớn hơn cho metric SLO và nhỏ hơn cho debug metrics. Debug metric có cardinality cao nên bật có thời hạn hoặc chỉ ở canary.

### 5.4. Kiểm tra budget trong CI và review

Khi thêm metric:
1. Liệt kê label và cardinality dự kiến.
2. Tính series count, gồm histogram buckets.
3. Xác định scrape interval và retention.
4. Kiểm tra có label động hoặc dữ liệu nhạy cảm không.
5. Chỉ rõ dashboard/alert/query sẽ dùng metric đó.
6. Đặt owner và ngày review cho metric debug/temporary.
7. Kiểm tra trên canary trước khi rollout toàn fleet.

## 6. Scrape interval và target count

Scrape interval ảnh hưởng trực tiếp sample volume, độ phân giải và độ trễ phát hiện sự cố.

### 6.1. Scrape quá dày

Scrape mỗi giây có thể hữu ích cho một số tín hiệu rất nhanh, nhưng làm tăng:
- Samples ingest.
- Network traffic.
- Exporter/agent CPU.
- Backend ingest và compaction.
- Query load và storage.

Không giảm scrape interval cho toàn bộ metric chỉ vì muốn dashboard mượt hơn.

### 6.2. Scrape quá thưa

Scrape mỗi 5 phút có thể bỏ lỡ:
- Burst queue ngắn.
- Pool saturation thoáng qua.
- CPU throttling theo chu kỳ.
- OOM precursor.
- Retry storm ngắn.

Chọn interval theo tốc độ biến động của resource và yêu cầu alert. Một số event nên được ghi bằng counter/event hoặc push/OTel pipeline thay vì dựa hoàn toàn vào scrape gauge.

### 6.3. Tách scrape profile

Có thể chia:
- Critical runtime metrics: interval ngắn hơn.
- General service metrics: interval trung bình.
- Debug/diagnostic metrics: interval dài hơn hoặc chỉ bật tạm thời.
- Host/container metrics: theo nhu cầu và khả năng exporter.

Không tạo quá nhiều scrape job chỉ để điều chỉnh một metric; ưu tiên quản lý nhóm target và metric relabeling rõ.

### 6.4. Target churn

Autoscaling, rolling deployment và ephemeral container tạo target mới. Nếu labels chứa pod UID, container ID hoặc dynamic endpoint, series cũ có thể tồn tại trong lookback và retention sau khi target biến mất.

Dùng labels cần thiết để drill-down, nhưng tránh biến mọi identity ngắn hạn thành dimension của mọi metric. Dùng service/cluster/namespace và instance khi cần, còn ID chi tiết chuyển sang log/trace.

## 7. Sampling cho metrics

Metrics thường là thống kê tổng hợp. Sampling ngẫu nhiên từng request để đếm request hoặc lỗi có thể làm sai tỷ lệ, đặc biệt với traffic thấp hoặc sự kiện hiếm.

### 7.1. Không sample metric SLO một cách tùy tiện

Các metric cần cho:
- Request count.
- Error count.
- Latency histogram.
- Saturation/queue.
- Resource exhaustion.
- Billing hoặc quota nếu có.

Nên được instrument đầy đủ hoặc dùng cơ chế aggregation có semantics rõ. Nếu sampling, phải hiệu chỉnh trọng số và hiểu sai số thống kê; với error hiếm, sample có thể bỏ qua sự cố.

### 7.2. Giảm chi phí metrics bằng aggregation

Thay vì export metric cho từng request:
- Aggregate count/rate tại process.
- Dùng histogram để gom latency.
- Dùng bounded label set.
- Gộp status thành class nếu chi tiết từng code không cần thiết.
- Dùng route template.
- Dùng recording rules cho query lặp lại.
- Giảm metric debug không còn sử dụng.

Recording rule giảm chi phí query lặp lại nhưng không tự giảm raw samples đã ingest hoặc lưu nếu backend vẫn giữ dữ liệu gốc.

### 7.3. Không tạo metric cho từng object

Không tạo gauge riêng cho từng cache key, file path, connection ID hoặc task ID. Đo:
- Tổng số entry.
- Tổng bytes.
- Hit/miss count.
- Eviction count.
- Oldest age.
- Error count theo cause enum.

Chi tiết từng object thuộc log/trace có sampling hoặc diagnostic snapshot giới hạn.

## 8. Sampling cho distributed traces

Trace có thể tạo nhiều span cho một logical request, nhất là khi request fan-out qua nhiều service. Sampling chọn trace nào được giữ lại.

### 8.1. Head-based sampling

Head sampling quyết định ở đầu trace, thường dựa trên tỷ lệ hoặc rule có thể biết sớm:
- Sample 1% mọi trace.
- Sample 10% route quan trọng.
- Parent-based sampling để child theo quyết định của parent.

Ưu điểm:
- Quyết định nhanh.
- Giảm số span được ghi nhận và export ở upstream, từ đó giảm traffic tới collector.
- Dễ dự toán volume.
- Ít cần buffering ở collector.

Hạn chế:
- Không biết trace sau này có lỗi hoặc latency cao không.
- Trace lỗi hiếm có thể không được giữ.
- Nếu các service không propagate sampling decision đúng, trace có thể bị đứt.

### 8.2. Tail-based sampling

Tail sampling đợi trace có đủ thông tin rồi quyết định giữ hay bỏ:
- Giữ trace có error.
- Giữ trace vượt latency threshold.
- Giữ một tỷ lệ trace bình thường.
- Giữ trace có attribute resource hoặc dependency quan trọng.

Ưu điểm là có thể ưu tiên trace lỗi/chậm mà không biết trước ở đầu request. Hạn chế:
- Collector phải buffer trace trong một khoảng thời gian.
- Cần memory/CPU và routing theo trace ID.
- Trace đến trễ hoặc mất span có thể ảnh hưởng quyết định.
- Tail sampling tạo thêm latency trước khi export.
- Cần capacity cho peak và policy khi collector overload.

### 8.3. So sánh head và tail

| Tiêu chí | Head sampling | Tail sampling |
| --- | --- | --- |
| Thời điểm quyết định | Khi trace bắt đầu | Sau khi thu thập span trong trace |
| Biết kết quả cuối | Không | Có thể biết error/latency |
| Chi phí collector | Thấp hơn | Cao hơn do buffering và state |
| Giữ lỗi hiếm | Có thể bỏ lỡ | Có thể giữ theo policy |
| Dự toán volume | Dễ hơn | Phụ thuộc trace mix và policy |
| Phù hợp | Traffic lớn, policy đơn giản | Cần ưu tiên error/slow trace |

Có thể kết hợp: head sampling giảm lượng trace vào collector, tail sampling quyết định trong tập trace đã nhận. Nhưng nếu head sampler bỏ trace trước, tail sampler không thể khôi phục trace đó.

### 8.4. Parent-based và propagation

Trong distributed system, sampling decision cần được truyền qua W3C Trace Context hoặc protocol tương đương. Parent-based sampler giúp các service trong cùng trace nhất quán với quyết định parent.

Nếu service tự quyết định sampling độc lập, trace có thể thiếu span ở một số đoạn hoặc tạo volume không dự đoán được. Kiểm tra trace flags, baggage và exporter behavior theo SDK/version.

### 8.5. Giữ trace lỗi và trace chậm

Tail sampling policy có thể:
- Giữ 100% trace có status error.
- Giữ trace có latency vượt SLO.
- Giữ trace có exception hoặc retry count cao.
- Sample tỷ lệ nhỏ trace thành công bình thường.
- Giữ một quota riêng cho dependency quan trọng.

Không đặt rule giữ mọi trace có attribute high-cardinality; decision policy nên dùng attribute đã chuẩn hóa.

## 9. Log sampling và kiểm soát log volume

Log thường có kích thước lớn hơn metric sample và có nội dung biến động. Chi phí phụ thuộc event rate, bytes/event, index fields và retention.

### 9.1. Structured logging

Dùng fields có cấu trúc và giới hạn:
- service, environment, severity.
- event_name.
- dependency.
- operation class.
- error_type enum.
- trace_id/span_id trong log context khi cần liên kết.
- duration và resource values.

Không index toàn bộ message hoặc payload nếu backend tính phí theo index. Không ghi secret, credential, token hoặc dữ liệu cá nhân không cần thiết.

### 9.2. Sampling theo severity và event class

Một policy có thể:
- Giữ 100% ERROR và audit/security event bắt buộc.
- Giữ một tỷ lệ INFO thành công.
- Giữ một mẫu DEBUG trong thời gian điều tra.
- Rate limit log lặp cùng nguyên nhân.
- Gộp log duplicate thành summary có count.

Không sample audit, billing hoặc security event nếu yêu cầu pháp lý/nghiệp vụ cần đầy đủ. Log sampling phải theo policy được owner phê duyệt.

### 9.3. Rate limiting và deduplication

Một lỗi lặp lại hàng triệu lần có thể tạo log storm. Có thể:
- Rate limit theo error class và component.
- Log lần đầu, sau đó summary mỗi khoảng.
- Gộp cùng fingerprint và đếm occurrence.
- Giữ trace ID mẫu.
- Có counter riêng cho tổng số event đã suppressed.

Không được im lặng bỏ log mà không có metric suppressed count; nếu không, operator sẽ không biết log pipeline đã giảm dữ liệu.

### 9.4. Log body và index field

Một dòng log chứa stack trace hoặc payload lớn có thể tốn storage nhiều hơn nhiều dòng metadata. Phân biệt:
- Ingest bytes.
- Indexed bytes.
- Retained bytes.
- Query/index cost.
- Compression ratio.

Chỉ index field dùng cho filter/aggregation thường xuyên. Trường có giá trị biến động cao có thể giữ trong raw event nhưng không index nếu backend hỗ trợ.

## 10. Exemplars thay cho label trace ID

Không thêm trace_id vào metric label. Mỗi trace ID gần như duy nhất và sẽ tạo cardinality rất cao.

Exemplar cho phép gắn một trace reference mẫu với observation của histogram mà không biến trace ID thành label của mọi time series. Khi xem latency bucket, operator có thể mở một trace đại diện.

Exemplar:
- Có thể được sample.
- Không thay thế trace storage.
- Phụ thuộc backend/SDK support.
- Cần đảm bảo trace reference còn tồn tại trong retention.
- Không nên chứa thông tin nhạy cảm.

Đây là cách liên kết metric và trace mà không tạo một series mới cho mỗi request.

## 11. Ước lượng chi phí telemetry

Chi phí tổng có thể gồm:
- Active metric series.
- Samples ingested mỗi giây/ngày.
- Bytes ingest và compression.
- Metric retention và query compute.
- Log GB/ngày, index ratio và retention.
- Spans/second, trace bytes và retention.
- Collector CPU/memory/network.
- Agent/exporter overhead.
- Egress và cross-region transfer.
- Alert evaluation và dashboard query.

### 11.1. Ước lượng log volume

~~~text
log bytes per day
    ≈ events per second
      × average bytes per event
      × 86,400
~~~

Ví dụ 500 event/giây, trung bình 1.2 KiB/event:

~~~text
500 × 1.2 KiB × 86,400
≈ 49.4 GiB/day before compression
~~~

Nếu giữ 30 ngày, raw volume trước compression/index overhead có thể vượt 1.4 TiB. Đây là ước lượng dung lượng payload, không phải báo giá backend.

### 11.2. Ước lượng trace volume

~~~text
spans per day
    = sampled traces per second
      × average spans per trace
      × 86,400
~~~

Ví dụ 100 trace/giây được giữ, trung bình 25 span/trace:

~~~text
100 × 25 × 86,400
= 216,000,000 spans/day
~~~

Cần thêm kích thước attribute/event/link và index strategy để ước lượng bytes.

### 11.3. So sánh trước/sau sampling

Nếu traffic có 2.000 trace/giây, trung bình 30 span/trace:
- Không sampling: 60.000 spans/giây.
- Head sample 5%: khoảng 3.000 spans/giây.
- Tail policy giữ 100% error traces và 2% success traces: volume phụ thuộc tỷ lệ lỗi và slow trace.

Tail sampling có thể tạo volume cao hơn dự kiến khi sự cố xảy ra vì nhiều trace cùng trở thành error/slow. Phải dự trù burst và có policy overflow.

### 11.4. Không chỉ tính storage

Sampling và retention còn ảnh hưởng:
- Query latency.
- Index size.
- Collector memory.
- Network egress.
- Alert detection fidelity.
- Khả năng điều tra sự cố hiếm.

Giảm storage bằng cách bỏ hết trace lỗi có thể làm chi phí điều tra sự cố tăng cao hơn khoản tiết kiệm.

## 12. Retention và downsampling

Retention nên dựa trên giá trị dữ liệu:
- High-resolution metrics giữ ngắn hơn.
- Aggregated/downsampled metrics giữ lâu hơn.
- Debug logs giữ ngắn.
- Audit/security logs theo chính sách riêng.
- Traces thường giữ ngắn hơn metric SLO nhưng cần đủ thời gian điều tra.

### 12.1. Downsampling metrics

Có thể giữ:
- Raw samples cho khoảng thời gian gần hiện tại.
- 1-minute rollups.
- 5-minute/hourly aggregates dài hạn.

Rollup có thể giữ count, sum, min/max và histogram bucket counts. Không chỉ giữ average nếu cần p95/p99 hoặc phát hiện burst.

### 12.2. Recording rules không tự giảm ingest

Recording rule tính series dẫn xuất để query nhanh. Nếu raw series vẫn được ingest và lưu, recording rule không giảm chi phí ingest/storage gốc. Muốn giảm raw cost cần thay đổi instrumentation, scrape/filter policy hoặc retention.

### 12.3. Không downsample counter trước khi xử lý reset sai cách

Counter có thể reset khi process restart. Tính rate/increase trước khi aggregate qua series, hoặc dùng query semantics phù hợp. Nếu aggregate raw counter rồi lấy rate có thể tạo sai số khi series reset/replica churn.

## 13. Collector và exporter cần bounded

OpenTelemetry Collector, Prometheus agent hoặc log shipper có thể buffer dữ liệu khi backend chậm.

Cần cấu hình:
- Batch size.
- Queue capacity.
- Retry/backoff.
- Export timeout.
- Memory limiter.
- Disk queue nếu cần durability.
- Drop policy khi queue đầy.
- Max attribute/event size.
- Shutdown flush timeout.

Không dùng queue vô hạn. Khi backend unavailable, telemetry pipeline phải giảm tải hoặc drop theo policy thay vì làm cạn memory của ứng dụng.

### 13.1. Memory limiter và exporter queue

Collector memory limiter có thể từ chối/đẩy backpressure khi memory gần ngưỡng. Exporter queue cần giới hạn số request hoặc bytes. Retry không giới hạn có thể tạo backlog và memory pressure.

Theo dõi:
- Collector process memory.
- Queue size/capacity.
- Export failure.
- Dropped data.
- Retry count.
- Batch size.
- Export latency.
- Receiver accepted/refused count.

### 13.2. Không block application hot path

Export telemetry nên batch và gửi bất đồng bộ. Không gọi remote backend đồng bộ trong request path. Nếu exporter queue đầy, policy phải rõ và không block event loop.

### 13.3. Shutdown flush có giới hạn

Khi service shutdown, cho telemetry exporter một khoảng thời gian flush hữu hạn. Không chờ vô hạn và không giữ application resource lâu chỉ để gửi debug data. Audit event có yêu cầu durability cần một pipeline riêng có acknowledgement phù hợp.

## 14. Cardinality control trong Prometheus và OpenTelemetry

### 14.1. Prometheus

Có thể dùng relabeling để drop/keep target hoặc metric series, và các giới hạn scrape như sample/label limits tùy version. Cần hiểu metric relabeling được áp dụng sau khi scrape target; nó có thể giảm ingestion vào TSDB nhưng không nhất thiết giảm chi phí tạo metric trong ứng dụng hoặc truyền qua network scrape.

Đặt guardrail:
- Giới hạn số samples mỗi scrape.
- Giới hạn label count/value length nếu version hỗ trợ.
- Drop metric debug không dùng.
- Giữ metric SLO/resource critical.
- Theo dõi dropped samples và scrape failures.

Không dùng relabeling như cách duy nhất xử lý cardinality. Ngăn label động ngay tại instrumentation thường hiệu quả hơn.

### 14.2. OpenTelemetry SDK

Kiểm soát:
- Attribute allowlist/denylist.
- Attribute count và value length.
- Span event/link count.
- Metric cardinality limit nếu SDK/reader hỗ trợ.
- Sampler policy.
- Resource attributes hữu hạn.
- Processor để remove hoặc transform attribute.

Tên option và semantics phụ thuộc SDK/version. Xác minh cấu hình thật thay vì giả định mọi SDK có cùng giới hạn.

### 14.3. Transform trước khi export

Có thể chuẩn hóa:
- URL thành route template.
- Error message thành error type.
- Tenant thành tier/group có số lượng nhỏ.
- Payload size thành bucket.
- Database statement thành operation name không chứa literal.
- Resource name thành danh mục đã đăng ký.

Nếu bỏ attribute, bảo đảm vẫn còn thông tin cần thiết cho troubleshooting.

## 15. Telemetry budget và governance

Một budget nên được sở hữu như budget CPU/memory khác.

### 15.1. Định nghĩa ngân sách

Ví dụ một service có thể đặt:
- Maximum active metric series.
- Maximum new series/day.
- Samples/second.
- Log GB/day.
- Span/second.
- Collector memory.
- Export queue capacity.
- Retention theo data class.

Các con số cần dựa trên backend contract và giá thực tế; không dùng một con số chung cho mọi service.

### 15.2. Ownership

Mỗi metric family, log stream và trace policy nên có:
- Owner/team.
- Mục đích vận hành.
- Dashboard/alert đang sử dụng.
- Cardinality/volume estimate.
- Retention class.
- Data sensitivity.
- Ngày review hoặc expiry cho debug telemetry.

Xóa metric cũ cần kiểm tra dashboard, alert, SLO và runbook phụ thuộc trước.

### 15.3. Review thay đổi instrumentation

Trong code review, hỏi:
1. Metric/log/span này trả lời câu hỏi vận hành nào?
2. Có label/attribute nào thay đổi theo từng request/user không?
3. Cardinality và volume tối đa ước lượng là bao nhiêu?
4. Có metric hiện hữu cung cấp cùng thông tin không?
5. Có thể aggregate hoặc dùng exemplar thay vì label không?
6. Có chứa dữ liệu nhạy cảm không?
7. Có policy sampling/retention và owner chưa?

### 15.4. Cost attribution

Gắn usage theo service, environment, team và data class để biết nguồn tạo chi phí. Không cần index user ID để phân bổ chi phí; có thể aggregate theo service/tenant tier hoặc billing class có cardinality kiểm soát.

## 16. Sampling policy thực tế

Một policy minh họa:

| Dữ liệu | Policy | Lý do |
| --- | --- | --- |
| Request/error counters | Giữ đầy đủ và aggregate tại source | Cần cho SLO và error ratio |
| Resource gauges | Scrape theo interval phù hợp | Quan sát saturation |
| Latency histograms | Chọn bucket theo SLO, giới hạn label | Cần percentile |
| Successful traces | Head sample tỷ lệ thấp | Giảm volume nền |
| Error/slow traces | Tail sample ưu tiên | Giữ bằng chứng sự cố |
| INFO success logs | Sample hoặc rate limit | Giảm log storm |
| ERROR logs | Giữ theo policy, deduplicate lặp | Giữ nguyên nhân |
| Audit/security events | Không sample nếu cần đầy đủ | Yêu cầu compliance/nghiệp vụ |
| Debug logs/spans | Bật tạm thời, có expiry | Điều tra có mục tiêu |

Đây là khung, không phải tỷ lệ cố định. Tỷ lệ phải phù hợp traffic, SLO, backend capacity và yêu cầu lưu giữ.

### 16.1. Sampling phải có metric tự giám sát

Theo dõi:
- Traces sampled/dropped.
- Logs sampled/suppressed.
- Collector queue overflow.
- Export failures.
- Metric samples dropped.
- Cardinality limit exceeded.
- Tail sampling decision counts.
- Bytes ingested theo data class.

Nếu không đo dữ liệu đã bị loại, hệ thống có thể trông rẻ và khỏe trong khi đã mất khả năng quan sát.

### 16.2. Sampling không được che lỗi hiếm

Với traffic thấp, sampling 1% có thể không giữ trace nào của một lỗi hiếm. Dùng error-aware tail policy, forced sampling có giới hạn cho request debug được xác thực, hoặc lưu structured event riêng.

Không cho caller tự đặt sampling priority vô hạn; nếu không, client có thể ép hệ thống lưu mọi trace.

## 17. Bảo vệ dữ liệu và quyền riêng tư

Telemetry có thể chứa dữ liệu nhạy cảm trong label, span attributes, baggage, log fields và exception messages.

Không thu thập:
- Password, access token, API key.
- Authorization header.
- Full payment/card data.
- Payload cá nhân không cần thiết.
- SQL literal chứa dữ liệu.
- Raw session cookie.
- PII không có mục đích và cơ sở lưu giữ rõ.

Dùng allowlist fields, redaction trước export, giới hạn retention và kiểm soát access. Trace baggage từ caller là input không tin cậy; validate key/value và không đưa trực tiếp mọi baggage thành metric label.

Cardinality control và privacy thường cùng hướng: giảm dữ liệu biến động và chỉ giữ thuộc tính cần thiết.

## 18. Quy trình xử lý cardinality explosion

1. Xác định metric family hoặc resource attribute tạo series mới.
2. Xem label names và top label values/cardinality.
3. Kiểm tra URL, exception, user/tenant, pod UID hoặc identifier động.
4. Ước lượng tích cardinality theo từng chiều.
5. Kiểm tra histogram bucket multiplier.
6. Xác định source instrumentation hay relabel/collector.
7. Chuẩn hóa label ở source hoặc drop dimension không cần.
8. Giữ lại metric SLO/resource critical.
9. Canary thay đổi và theo dõi active series, samples/sec, dropped samples.
10. Kiểm tra dashboard, alert và recording rule sau thay đổi.

Không drop toàn bộ metric family chỉ vì một label dimension xấu nếu có thể sửa hoặc aggregate dimension đó.

## 19. Quy trình xử lý telemetry cost tăng

1. So sánh active series, samples/sec và new series/day.
2. So sánh log GB/day, event rate và average bytes/event.
3. So sánh spans/sec, spans/trace và sampling ratio.
4. Xem target count, scrape interval và pod churn.
5. Kiểm tra histogram bucket count và label combinations.
6. Kiểm tra collector queue, retries và export bytes.
7. Xem retention, indexing và query workload.
8. Xác định service/team/data class tạo phần tăng lớn nhất.
9. Giảm label động, bucket thừa hoặc debug telemetry.
10. Điều chỉnh sampling/retention theo data class.
11. Load test collector và xác minh không mất tín hiệu SLO/audit.
12. Theo dõi cost và observability coverage sau thay đổi.

## 20. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng request ID làm metric label | Series gần như duy nhất mỗi request | Đưa ID vào trace/log |
| Dùng raw URL | Cardinality tăng theo resource ID | Dùng route template |
| Dùng exception message làm label | Giá trị vô hạn và có thể chứa PII | Dùng error type enum |
| Thêm mọi label vào mọi metric | Tích cardinality lớn | Chỉ thêm chiều cần thiết |
| Bật histogram bucket dày cho mọi Timer | Series count tăng mạnh | Chọn bucket theo SLO |
| Scrape mọi metric mỗi giây | Samples và backend cost tăng | Scrape profile theo criticality |
| Sample request counter tùy tiện | Sai SLO/error ratio | Aggregate đầy đủ tại source |
| Head sample thấp mà không có error policy | Bỏ lỡ trace lỗi hiếm | Tail sampling hoặc forced sample bounded |
| Tail sampling không giới hạn buffer | Collector memory pressure | Bound trace buffer và decision wait |
| Log mọi retry/timeout lặp | Log storm | Rate limit/deduplicate và counter suppressed |
| Drop telemetry không có metric | Mất khả năng quan sát | Theo dõi dropped/suppressed counts |
| Dùng recording rule để kỳ vọng giảm ingest | Raw series vẫn được lưu | Điều chỉnh source/filter/retention |
| Dùng trace ID làm metric label | Cardinality bùng nổ | Dùng exemplar |
| Giữ debug telemetry vô thời hạn | Storage/index cost tăng | TTL/expiry và owner |
| Sample audit/security event | Mất bằng chứng bắt buộc | Policy lưu giữ riêng, không sample tùy tiện |

## 21. Checklist thiết kế telemetry có ngân sách

- [ ] Mỗi metric family có owner và mục đích.
- [ ] Label values có cardinality hữu hạn và được ước lượng.
- [ ] Không có request/user/trace ID hoặc raw path trong metric labels.
- [ ] Route và error được chuẩn hóa.
- [ ] Histogram bucket count phù hợp SLO.
- [ ] Tính active series, new series/day và samples/second.
- [ ] Scrape interval được chọn theo criticality và tốc độ biến động.
- [ ] Metrics SLO/resource critical không bị sample tùy tiện.
- [ ] Head/tail sampling có policy và quota.
- [ ] Error/slow traces được ưu tiên trong khả năng backend.
- [ ] Log volume có rate limit/dedup và suppressed counter.
- [ ] Audit/security data tuân thủ retention riêng.
- [ ] Exemplars được dùng thay trace ID labels khi phù hợp.
- [ ] Collector/exporter có bounded queue, memory limiter và timeout.
- [ ] Có metric cho dropped data và export failure.
- [ ] Retention/downsampling phù hợp data class.
- [ ] Không đưa secret/PII vào labels, logs hoặc span attributes.
- [ ] Có telemetry budget theo service/team/environment.
- [ ] Instrumentation change được review và canary.
- [ ] Dashboard/alert/SLO vẫn hoạt động sau khi giảm dữ liệu.

Telemetry tốt không phải là thu thập mọi thứ; đó là giữ đúng tín hiệu với chi phí có thể dự đoán. Giới hạn cardinality bằng label hữu hạn, chuẩn hóa route/error và chọn histogram theo SLO; giảm volume bằng aggregation, scrape interval, log rate limit, trace sampling và retention theo data class. Đồng thời đo chính pipeline telemetry, đặt queue/memory budget cho collector và theo dõi dữ liệu bị drop. Như vậy, observability vẫn đủ tin cậy để phát hiện resource saturation và điều tra sự cố mà không trở thành một nguồn tiêu thụ tài nguyên mất kiểm soát.
