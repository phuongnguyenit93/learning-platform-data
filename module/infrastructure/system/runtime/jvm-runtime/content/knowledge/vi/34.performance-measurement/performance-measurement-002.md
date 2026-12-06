# Xác định tải đại diện, dữ liệu đầu vào và trạng thái chạy ổn định

Một bài đo hiệu năng chỉ có giá trị khi workload đủ gần với cách dịch vụ được sử dụng thật. Một API được thử bằng vài request nhỏ, một dataset chỉ có vài trăm dòng và một cache luôn nóng có thể cho kết quả rất đẹp, nhưng kết quả đó không dự báo đúng hành vi khi production có payload lớn, key phân bố lệch, cache miss, burst traffic và dependency chậm.

Muốn kết quả có thể dùng để ra quyết định, cần mô tả ba thứ cùng lúc: **tải nào được phát**, **dữ liệu nào được xử lý**, và **hệ thống đang ở trạng thái nào khi đo**. Tải đại diện mô tả request mix, arrival rate, concurrency và chu kỳ burst. Dữ liệu đại diện mô tả kích thước, phân bố, cardinality, locality và trạng thái dữ liệu. Trạng thái chạy ổn định mô tả thời điểm JVM, cache, connection pool, queue và các dependency đã đi qua giai đoạn khởi động, đang vận hành trong một vùng hành vi đủ ổn định để so sánh.

Bài học thuộc chương **Đo hiệu năng** của module **RUNTIME_JVM_RUNTIME**. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên; đồng thời thực hành đọc GC log, thread dump, heap dump và Java Flight Recorder để giải thích lỗi và tối ưu runtime.

Sau bài học, bạn có thể:

- Mô tả workload bằng request mix, arrival rate, concurrency, payload và dependency behavior.
- Chọn dữ liệu thử có kích thước, phân bố, cardinality và locality gần production.
- Phân biệt dữ liệu tổng hợp, dữ liệu đã ẩn danh và dữ liệu được tạo từ production pattern.
- Thiết kế tải constant, ramp, step, burst, spike và soak.
- Phân biệt cold start, warm-up và steady state.
- Nhận biết JIT compilation, class loading, cache warming và connection pool initialization ảnh hưởng phép đo.
- Xác định steady state bằng chuỗi metric thay vì chỉ dùng thời gian warm-up cố định.
- Phát hiện queue buildup, coordinated omission và load generator bottleneck.
- Tạo benchmark/load test có thể lặp lại bằng seed, dataset version và test manifest.
- Diễn giải kết quả khi workload hoặc dữ liệu không đại diện.

## 1. Vì sao workload đại diện quyết định chất lượng phép đo?

Một kết quả benchmark luôn trả lời một câu hỏi có điều kiện: ứng dụng xử lý workload cụ thể này, với dữ liệu cụ thể này, trên môi trường cụ thể này, trong trạng thái cụ thể này thì có hành vi ra sao.

Nếu điều kiện thử khác xa production, kết quả vẫn có thể chính xác về phép đo nhưng không đúng với câu hỏi vận hành.

Ví dụ:

- API production nhận 70% request đọc, 20% ghi và 10% truy vấn tổng hợp; benchmark chỉ gọi một endpoint đọc.
- Production có key skew mạnh, một số tenant chiếm phần lớn traffic; test phân phối key đều.
- Dataset production lớn hơn heap nhiều lần; test chỉ dùng dataset vừa trong cache.
- Production có cache hit 85%; test luôn cold hoặc luôn warm.
- Production nhận burst sau mỗi đợt đồng bộ; test chỉ phát constant rate.
- JVM production chạy lâu và đã JIT compile hot path; benchmark đo ngay sau startup.
- Database production có latency dao động; test dùng mock trả kết quả tức thì.

Trong mỗi trường hợp, phép đo có thể tạo ra latency, throughput, allocation và GC behavior rất khác.

### Đại diện không có nghĩa sao chép mọi thứ

Không cần sao chép toàn bộ production traffic hoặc dữ liệu thật. Cần giữ lại những đặc điểm có ảnh hưởng đến đường chạy, chi phí xử lý và trạng thái tài nguyên. Một workload nhỏ hơn vẫn có thể đại diện nếu giữ đúng phân bố và working set; ngược lại, một dataset lớn nhưng phân bố sai vẫn có thể không đại diện.

### Viết rõ phạm vi kết luận

Một benchmark có thể chỉ đại diện cho một endpoint, một tenant class hoặc một loại payload. Ghi rõ phạm vi để không áp dụng kết quả vượt quá điều kiện đã thử.

## 2. Mô tả workload bằng nhiều chiều

Một workload không chỉ là số request mỗi giây. Hãy mô tả tối thiểu các chiều sau:

| Chiều | Câu hỏi cần trả lời |
|---|---|
| Operation mix | Tỷ lệ read/write/search/update/batch là bao nhiêu? |
| Arrival pattern | Request đến đều, theo burst hay theo chu kỳ? |
| Concurrency | Có bao nhiêu request/user/task đang hoạt động đồng thời? |
| Payload | Kích thước và cấu trúc input phân bố thế nào? |
| Data distribution | Key, tenant, record và kết quả truy vấn phân bố ra sao? |
| Locality | Request lặp lại key gần đây hay truy cập ngẫu nhiên? |
| Cache state | Cache cold, warm hay có hit ratio mục tiêu? |
| Dependency | Database, broker và downstream có latency/capacity thế nào? |
| Failure behavior | Retry, timeout, partial failure có xuất hiện không? |
| Duration | Tải kéo dài bao lâu và có bao gồm warm-up/soak không? |

### Request mix

Một service có nhiều endpoint cần một mix gần production. Nếu endpoint A rẻ và endpoint B đắt, thay đổi tỷ lệ của chúng sẽ thay throughput tổng và latency distribution.

Ghi tỷ lệ theo số request và, nếu cần, theo cost contribution. Một endpoint chỉ chiếm 5% request nhưng tiêu thụ 50% CPU có thể cần được thể hiện rõ.

### User mix và tenant mix

Multi-tenant service có thể có tenant nhỏ, tenant lớn, tenant có key skew và tenant có quyền truy cập khác nhau. Chỉ test một tenant trung bình có thể bỏ sót hotspot hoặc memory retention do tenant lớn.

### Read/write mix

Write thường có chi phí khác read: validation, transaction, index maintenance, serialization, replication và event publication. Một workload chỉ đọc không dự báo đúng service có tỷ lệ ghi đáng kể.

## 3. Chọn request mix từ dữ liệu quan sát

Request mix nên xuất phát từ telemetry hoặc thống kê production đã được phép sử dụng.

### Nguồn dữ liệu

- Request count theo route/operation.
- Payload size histogram.
- Tenant/customer class.
- Read/write ratio.
- Status code và retry rate.
- Query type và rows returned.
- Cache hit/miss.
- Request duration và dependency span.
- Time-of-day, day-of-week và seasonal pattern.

### Dùng cửa sổ đủ dài

Một giờ có thể không đại diện cho chu kỳ ngày/tuần. Một đợt traffic khuyến mãi hoặc batch import có thể khác ngày thường. Chọn cửa sổ bao gồm peak, trough và các workflow định kỳ quan trọng.

### Tránh dùng average mix duy nhất

Nếu traffic có hai chế độ khác nhau, ví dụ giờ bình thường và giờ đồng bộ dữ liệu, hãy tạo hai profile. Một mix trung bình có thể không giống bất kỳ thời điểm thực tế nào.

### Ví dụ request mix

| Operation | Tỷ lệ request | Ghi chú |
|---|---:|---|
| Get by ID | 45% | Key skew theo nhóm phổ biến |
| Search | 25% | Phân bố kết quả nhỏ/lớn |
| Update | 15% | Có validation và transaction |
| Create | 10% | Có event publication |
| Aggregate report | 5% | Query nặng, payload response lớn |

Các tỷ lệ chỉ minh họa. Hãy thay bằng phân bố của dịch vụ đang đo.

## 4. Kích thước và cấu trúc payload

Payload ảnh hưởng parsing, allocation, serialization, network, buffer và object graph.

### Không chỉ lấy một kích thước trung bình

Một payload distribution nên thể hiện:

- Minimum và maximum hợp lệ.
- Median và percentile như p50/p90/p99.
- Phân bố theo endpoint.
- Số field, độ sâu lồng nhau và số phần tử collection.
- Chuỗi ASCII, Unicode và dữ liệu nhị phân.
- Field optional, missing, null và default.
- Kích thước response và số record trả về.

### Vì sao payload lớn thay đổi JVM behavior?

Payload lớn có thể:

- Tạo nhiều object tạm trong parser.
- Tăng allocation rate và young GC.
- Tạo object graph sống lâu nếu request bị queue.
- Tăng direct buffer hoặc network buffer.
- Tăng thời gian serialization và CPU.
- Tăng retained heap nếu response/cache giữ object.
- Tạo tail latency do một số request chiếm worker lâu.

### Payload nhỏ cũng cần đại diện

Payload nhỏ nhưng rất nhiều request có thể tạo allocation churn và contention. Không nên chỉ thử payload lớn vì payload nhỏ thường chiếm đa số traffic.

### Phân phối payload theo bucket

Tạo bucket kích thước như small/medium/large theo percentile thực tế, sau đó giữ tỷ lệ gần production. Không dùng một ngưỡng tùy tiện rồi gọi là representative nếu chưa có dữ liệu hỗ trợ.

## 5. Dataset size, cardinality và working set

Dataset size không chỉ là tổng số record. Cần biết ứng dụng truy cập phần nào của dataset và dữ liệu đó có vừa trong cache/heap hay không.

### Dataset size

Ghi tổng record/row/document, tổng dung lượng byte, kích thước index, kích thước object/cache, số partition/shard và tốc độ tăng dữ liệu theo thời gian.

### Cardinality

Cardinality là số giá trị phân biệt của một thuộc tính hoặc key. Cardinality thấp có thể làm cache hit cao và index behavior khác. Cardinality cao có thể tăng memory cho hash map, index, dictionary và cache metadata.

Ví dụ, test chỉ dùng 100 user ID trong khi production có hàng triệu user sẽ tạo locality và cache hit không thực tế.

### Working set

Working set là tập dữ liệu được truy cập thường xuyên trong một khoảng thời gian. Nó có thể nhỏ hơn tổng dataset nhiều lần.

Cần biết working set có vừa trong heap/cache không, có thay đổi theo thời gian không, nhóm key nóng chiếm bao nhiêu traffic, có scan toàn bộ dataset hay chỉ truy cập theo key, và cache eviction có xảy ra trong cửa sổ đo không.

### Dataset phải đủ lớn cho câu hỏi đang kiểm tra

Nếu muốn đo GC và heap pressure, dataset cần tạo live set tương tự production. Nếu muốn đo cache behavior, dataset và key distribution phải làm hit ratio gần mục tiêu. Nếu muốn đo database query plan, cần quy mô và phân bố dữ liệu đủ gần để optimizer chọn plan tương tự.

## 6. Data distribution, skew và hot keys

Dữ liệu thực thường không phân phối đều. Một số key có thể được truy cập thường xuyên hơn nhiều key khác. Đây là skew. Hot key có thể tạo contention trong cache, lock, partition hoặc database row.

### Các dạng phân bố cần xem

- Uniform: các key có xác suất gần bằng nhau.
- Zipf-like: một số ít key rất nóng, phần lớn key ít được truy cập.
- Long-tail: nhiều giá trị hiếm và một số giá trị phổ biến.
- Clustered: request tập trung theo tenant, region hoặc thời gian.
- Sequential: key tăng dần hoặc truy cập theo thứ tự.
- Random: key truy cập ngẫu nhiên.

### Tác động tới runtime

Skew có thể làm một cache segment hoặc lock nóng, một partition/broker consumer quá tải, một database shard thành bottleneck, một số object/tenant được giữ lâu hơn, CPU utilization không đều giữa worker và tail latency tăng dù average throughput tốt.

### Không tự giả định Zipf

Dùng histogram/key frequency hoặc thống kê đã ẩn danh để chọn phân bố. Nếu chưa biết, tạo nhiều profile sensitivity: uniform, moderate skew và heavy skew; ghi rõ đó là giả định.

## 7. Temporal locality và cache state

Temporal locality mô tả khả năng một dữ liệu vừa được truy cập sẽ được truy cập lại trong thời gian gần. Spatial locality mô tả truy cập tới dữ liệu gần nhau hoặc liên quan trong không gian dữ liệu.

### Cache hit ratio

Cache hit ratio là tỷ lệ truy cập được phục vụ từ cache theo định nghĩa của cache. Hit ratio phụ thuộc key distribution, working set, TTL, eviction, cache capacity và warm-up.

### Ba trạng thái cache cần phân biệt

- **Cold cache:** cache rỗng hoặc chưa có working set.
- **Warm cache:** cache đã được nạp một phần theo workload.
- **Steady cache:** hit ratio, eviction và occupancy đã ổn định trong một khoảng quan sát.

Không gọi cache là warm chỉ vì đã gửi một số request. Cần quan sát hit/miss và occupancy.

### Local cache và remote cache

Local cache tiêu thụ heap hoặc native memory của process và có thể tạo GC pressure. Remote cache thêm network latency, serialization và connection pool. Hai loại có profile khác nhau.

### Cache invalidation

Nếu production có update/invalidation, workload test chỉ đọc có thể giữ cache hit ratio cao không thực tế. Bao gồm write và invalidation path khi chúng ảnh hưởng đến cache.

## 8. Dữ liệu tổng hợp, ẩn danh và dữ liệu production

Có nhiều cách chuẩn bị dữ liệu test. Mỗi cách có ưu điểm và rủi ro.

| Cách tạo dữ liệu | Ưu điểm | Hạn chế |
|---|---|---|
| Synthetic data | Kiểm soát kích thước, seed và edge case | Có thể không giống phân bố thật |
| Anonymized production-derived data | Giữ được một phần phân bố và cấu trúc | Cần kiểm soát privacy và khả năng tái nhận dạng |
| Sampled data | Chuẩn bị nhanh, gần cấu trúc nguồn | Có thể bỏ sót tail và rare cases |
| Generated workload model | Dễ lặp lại, tạo profile khác nhau | Chất lượng phụ thuộc giả định |
| Full production clone | Giữ nhiều đặc tính dữ liệu | Chi phí, privacy, access và vận hành cao |

### Nguyên tắc an toàn dữ liệu

Không đưa secret, credential, token, dữ liệu cá nhân hoặc nội dung nhạy cảm vào benchmark artifact nếu không có phê duyệt và kiểm soát phù hợp. Dữ liệu đã mask vẫn có thể nhận dạng lại nếu giữ tổ hợp thuộc tính hiếm.

### Giữ cấu trúc, thay giá trị

Có thể giữ độ dài chuỗi, phân bố số, quan hệ khóa ngoại, cardinality và skew trong khi thay nội dung nhạy cảm. Với dữ liệu ngày giờ, cần giữ pattern thời gian nếu query phụ thuộc time range.

### Ghi rõ nguồn và biến đổi

Dataset manifest cần ghi nguồn, thời điểm snapshot, cách sampling, cách masking, generator version và seed. Không ghi thông tin nhạy cảm trong manifest.
## 9. Tạo dữ liệu tổng hợp có tính tái lập

Synthetic data hữu ích khi cần kiểm soát quy mô và tạo edge cases.

### Seed cố định

Dùng seed để tái tạo cùng dataset hoặc request sequence. Nếu seed thay đổi, kết quả có thể khác do key distribution, payload hoặc cache locality.

### Tách data generation khỏi timed section

Không tính thời gian tạo dataset vào benchmark nếu mục tiêu là đo operation xử lý dataset. Dùng setup phase hoặc fixture preparation. Tuy nhiên, nếu production thực sự tạo dữ liệu trong request, phải đo chi phí đó riêng.

### Sinh theo phân bố

Generator có thể tạo key theo uniform hoặc skew, payload theo size buckets, tenant theo size tiers, timestamp theo recent/historical windows, read/write theo operation mix và null/missing/optional field theo tỷ lệ.

### Kiểm tra generator

Trước khi benchmark, tính histogram, cardinality, size distribution và tỷ lệ operation từ dataset được sinh. Không giả định generator đúng chỉ vì code đã chạy.

### Tránh data generator thành bottleneck

Nếu generator CPU-bound và chạy trên cùng host, nó cạnh tranh CPU với JVM đang đo. Có thể tạo dataset trước, chạy generator trên máy riêng hoặc ghi nhận tài nguyên load generator.

## 10. Chọn trạng thái dữ liệu cho từng mục tiêu

Cùng một dataset có thể có nhiều trạng thái:

| Trạng thái | Dùng để đo |
|---|---|
| Empty | Initialization, first insert, schema setup |
| Cold | First access, cache miss, disk/index loading |
| Warm | Sau một giai đoạn preload hoặc request đại diện |
| Steady | Working set và hit ratio ổn định |
| Near capacity | Eviction, memory pressure, index growth |
| Churn | Update/delete/invalidation liên tục |
| Recovery | Restart, cache rebuild, replay hoặc catch-up |

### Cold data và cold process là hai khái niệm khác

Cold process có thể chưa JIT compile và chưa khởi tạo dependency. Cold data có thể xảy ra trong một process đã warm. Tương tự, process mới có thể dùng dataset/cache đã được preload từ external store.

Ghi rõ đang kiểm tra cold process, cold cache, cold database buffer pool hay một tổ hợp.

## 11. Arrival pattern và hình dạng tải

Arrival pattern quyết định queue và resource pressure.

| Pattern | Mô tả | Câu hỏi cần trả lời |
|---|---|---|
| Constant | Arrival rate gần như cố định | Steady throughput và latency ra sao? |
| Ramp | Tăng dần tải | Điểm saturation xuất hiện ở đâu? |
| Step | Nhảy lên một mức rồi giữ | Hệ thống thích nghi và queue ổn định không? |
| Spike | Burst ngắn, cao | Có hấp thụ được burst và phục hồi không? |
| Soak | Tải kéo dài | Có leak, drift hoặc degradation theo thời gian không? |
| Periodic | Tải tăng/giảm theo chu kỳ | Cache, GC và autoscaling phản ứng ra sao? |
| Mixed | Nhiều operation và pattern đồng thời | Tương tác giữa các workload có gây contention không? |

### Constant load

Hữu ích để đo steady throughput, nhưng không đủ để dự báo burst behavior.

### Ramp load

Tăng offered load theo bước hoặc đường dốc. Quan sát latency, throughput, CPU, queue, GC và memory để tìm saturation.

### Spike load

Tạo burst vượt mức bình thường trong thời gian ngắn. Đo peak memory, queue growth, rejection, recovery time và backlog drain.

### Soak test

Giữ tải trong thời gian dài để phát hiện memory leak, classloader leak, thread leak, queue drift, cache growth và resource exhaustion.

### Mixed workload

Chạy các operation cùng lúc theo tỷ lệ gần production. Đây thường là bài test phù hợp để đánh giá service-level behavior sau khi đã hiểu từng operation riêng.

## 12. Concurrency, arrival rate và queue depth

Concurrency và arrival rate là hai chiều khác nhau.

- Arrival rate: số operation đến trong một đơn vị thời gian.
- Concurrency: số operation đang tồn tại hoặc đang xử lý cùng lúc.
- Queue depth: số operation đang chờ.
- Service rate: tốc độ hệ thống hoàn tất công việc trong điều kiện hiện tại.

Nếu arrival rate lớn hơn service rate, queue có xu hướng tăng. Khi queue tăng, request giữ object, payload, context và buffer lâu hơn, có thể làm heap và memory footprint tăng.

### Không dùng concurrency thay cho arrival rate

Một test 100 concurrent clients không bảo đảm tạo cùng requests/second ở hai phiên bản. Nếu latency thay đổi, closed-loop clients tự thay đổi offered load.

### Đo cả queue wait

Latency cần được phân rã thành queue wait và service time. Nếu service time không đổi nhưng queue wait tăng, vấn đề có thể là saturation hoặc concurrency control.

### Bounded queue

Queue không giới hạn có thể biến overload thành memory exhaustion. Test cần kiểm tra queue capacity, rejection, timeout và backpressure.

## 13. Open-loop, closed-loop và coordinated omission

### Closed-loop workload

Client gửi request tiếp theo sau khi request trước hoàn thành. Phù hợp mô hình số user/task cố định nhưng có thể giảm offered load khi service chậm.

### Open-loop workload

Generator gửi request theo lịch arrival độc lập với response. Phù hợp để mô phỏng traffic liên tục và quan sát overload/queue buildup.

### Coordinated omission

Khi generator ngừng gửi request trong lúc đang chờ response chậm, nó không ghi nhận những request lẽ ra đã đến trong khoảng đó. Latency tail có thể bị đánh giá thấp.

### Kiểm soát phép đo

- Ghi scheduled arrival time và actual send time.
- Dùng tool có khả năng hiệu chỉnh coordinated omission khi phù hợp.
- Theo dõi generator CPU/network và queue.
- Không để generator trở thành bottleneck.
- Ghi offered, accepted, completed và successful rates riêng.

## 14. Warm-up, cold start và JIT compilation

JVM có các hoạt động thay đổi behavior sau startup:

- Class loading và verification.
- Static initialization và framework bootstrap.
- Connection pool và client initialization.
- Cache population.
- Interpreter execution và profile collection.
- Tiered compilation và JIT optimization.
- GC adaptation và heap resizing.
- Lazy initialization trong ứng dụng/dependency.

### Cold start

Cold start đo thời gian từ process launch tới readiness hoặc first useful response. Phải định nghĩa mốc bắt đầu/kết thúc và dependency readiness.

### Warm-up

Warm-up đưa process qua các đường chạy đại diện để runtime và cache đi vào trạng thái gần steady state. Warm-up không chỉ là gửi request bất kỳ.

### JIT warm-up

Nếu chỉ warm-up một endpoint hoặc payload, JIT profile có thể không đại diện cho các đường chạy khác. Dùng request mix và payload distribution gần production.

### Không loại bỏ warm-up một cách mù quáng

Nếu process sống lâu, steady-state có thể là mục tiêu chính. Nếu workload là job ngắn hoặc scale-to-zero, cold-start/first-request behavior có thể là mục tiêu quan trọng. Chọn cửa sổ đo theo vòng đời thực tế.

## 15. Steady state là gì?

Steady state là khoảng thời gian hệ thống có hành vi tương đối ổn định dưới một workload được giữ ổn định. Nó không có nghĩa mọi metric đứng yên tuyệt đối.

Một hệ thống ở steady state có thể vẫn có GC, request latency dao động, thread scheduling và cache eviction. Điều cần quan sát là các metric chính dao động quanh một vùng ổn định, không có xu hướng tăng/giảm liên tục hoặc chuyển chế độ.

### Dấu hiệu của steady state

- Throughput gần với offered load hoặc ổn định ở mức capacity.
- Latency distribution không còn drift đáng kể.
- Queue depth không tăng liên tục.
- CPU utilization và throttling ổn định.
- Heap occupancy và live set lặp lại theo chu kỳ GC.
- Allocation rate tương đối ổn định.
- Cache hit ratio/occupancy ổn định.
- Connection pool và thread pool không tiếp tục tăng.
- Dependency latency và error rate không có trend bất thường.

### Không có một metric duy nhất

CPU utilization ổn định không đủ chứng minh steady state nếu queue vẫn tăng. Heap used ổn định không đủ nếu cache miss ratio vẫn đang giảm. Hãy xem nhóm metric liên quan workload.

## 16. Xác định steady state bằng cửa sổ quan sát

Không chọn “warm-up 30 giây” chỉ vì một benchmark khác dùng con số đó. Thời gian ổn định phụ thuộc JDK, application startup, dataset, cache, traffic và dependency.

### Cách làm thực tế

1. Chia timeline thành các cửa sổ bằng nhau.
2. Ghi throughput, latency percentiles, queue depth, CPU, memory, GC và cache metrics.
3. So sánh các cửa sổ liên tiếp.
4. Kiểm tra slope/trend và độ dao động.
5. Xác nhận không còn thay đổi có hệ thống do warm-up hoặc cache fill.
6. Chỉ bắt đầu measurement window khi các tiêu chí đã đạt.

### Rolling window

Dùng rolling average/percentile hoặc histogram theo cửa sổ để quan sát trend. Cửa sổ quá ngắn phản ứng với noise; quá dài có thể che sự thay đổi. Chọn theo tốc độ biến động của workload.

### Tiêu chí ví dụ

Có thể định nghĩa steady-state gate như sau:

- Offered load nằm trong khoảng mục tiêu.
- Queue depth không có slope dương kéo dài.
- Throughput giữa các cửa sổ nằm trong tolerance đã đặt.
- p95/p99 không drift có hệ thống.
- Heap live set sau GC ổn định qua nhiều chu kỳ.
- Cache hit ratio thay đổi dưới ngưỡng.
- Không có startup, class-loading hoặc connection-pool initialization lớn còn diễn ra.

Các tolerance phải do nhóm thử nghiệm xác định từ noise và SLO, không lấy một ngưỡng chung cho mọi service.

## 17. Những trường hợp không có steady state

Một số workload vốn không đạt steady state trong khoảng đo.

Ví dụ:

- Batch job có dataset hữu hạn và tiến dần tới completion.
- Cache tiếp tục nạp dữ liệu mới theo key không lặp.
- Dataset tăng liên tục.
- Arrival rate cao hơn service capacity khiến queue tăng mãi.
- Autoscaler liên tục thêm/bớt replica.
- Dependency đang degrade.
- Soak test đang phát hiện memory leak hoặc resource drift.

Trong các trường hợp này, không nên loại bỏ đoạn dữ liệu “không ổn định” rồi gọi phần còn lại là steady state. Hãy định nghĩa mục tiêu khác như time-to-capacity, time-to-drain, throughput theo phase, recovery time hoặc tốc độ tăng resource.

## 18. Tách các giai đoạn của một lần thử

Một protocol có thể chia thành các giai đoạn:

~~~text
Prepare data and environment
          |
          v
Start process / reset state
          |
          v
Readiness and dependency checks
          |
          v
Warm-up with representative traffic
          |
          v
Check steady-state criteria
          |
          v
Measurement window
          |
          v
Optional spike / recovery / soak phase
          |
          v
Drain, cleanup and archive evidence
~~~

### Prepare

Tạo dataset, kiểm tra seed, reset database/cache theo mục tiêu, xác minh JDK/flags/resource limits và load generator.

### Start

Khởi động process theo cách production sử dụng. Ghi startup time, readiness và restart behavior.

### Warm-up

Phát workload đại diện đủ để JIT, cache và connection pool đạt trạng thái cần thiết.

### Measurement

Đo trong cửa sổ đã định, không thay đổi request mix hoặc environment giữa chừng. Nếu có thay đổi, đánh dấu segment riêng.

### Recovery/cleanup

Đo khả năng drain queue, giải phóng resource và phục hồi sau spike nếu đó là mục tiêu. Không để trạng thái còn sót ảnh hưởng lần chạy sau.

## 19. Kiểm soát trạng thái giữa các lần chạy

Một lần chạy có thể làm nóng cache, tăng heap committed, tạo JIT profile hoặc thay đổi database buffer pool. Nếu lần tiếp theo bắt đầu từ trạng thái khác, so sánh sẽ thiếu công bằng.

### Các chiến lược

- Fresh process cho mỗi run.
- Reuse process nhưng reset application/cache state theo protocol.
- Snapshot/restore dataset và database state.
- Warm-up giống nhau trước mỗi measurement.
- Randomize thứ tự candidate/baseline để giảm bias theo thời gian.
- Có khoảng cooldown khi cần giảm ảnh hưởng từ run trước.

### Fresh process không phải lúc nào cũng đủ

Database buffer pool, remote cache, DNS, OS page cache và downstream state có thể tồn tại ngoài JVM. Ghi rõ reset nào được thực hiện và reset nào không thể thực hiện.

### Paired runs

Chạy baseline và candidate gần nhau trong cùng môi trường, xen kẽ thứ tự nếu có thể. Cách này giảm ảnh hưởng của drift theo thời gian nhưng không thay thế việc kiểm soát workload.

## 20. Kiểm soát dữ liệu và workload để đo GC/memory

Khi đo JVM, dữ liệu đầu vào ảnh hưởng trực tiếp tới allocation và object lifetime.

### Allocation behavior

- Payload nhỏ có thể tạo nhiều object nhỏ.
- Payload lớn có thể tạo object graph lớn và buffer.
- Collection size thay đổi có thể làm resizing và copying.
- String length/encoding ảnh hưởng allocation.
- Serialization/deserialization tạo object tạm.
- Cache key cardinality ảnh hưởng retained memory.

### Object lifetime

Một workload có nhiều object ngắn hạn tạo allocation churn. Một workload có cache/queue giữ object lâu làm live set tăng. Hai profile có cùng allocation rate vẫn có thể có GC behavior khác do lifetime khác nhau.

### Dataset và heap ratio

Ghi tỷ lệ working set so với heap và cache capacity. Nếu dataset test vừa trong heap nhưng production working set lớn hơn nhiều, kết quả GC/latency không đại diện.

### Quan sát bằng công cụ

- GC log: allocation/collection pattern, pause, heap before/after.
- JFR: allocation sampling, object allocation, GC và thread events.
- Heap dump: retained objects, dominator và GC roots.
- NMT/BufferPoolMXBean: native/direct memory.
- OS metrics: RSS/PSS, mappings và cgroup usage.

Không cần thu mọi dump cho mọi run. Chọn công cụ theo giả thuyết và lưu ý overhead.

## 21. Load generator và môi trường đo

Load generator là một phần của thí nghiệm. Nếu nó thiếu CPU, network hoặc connection capacity, số liệu service sẽ sai.

### Dấu hiệu generator bottleneck

- CPU generator gần bão hòa.
- Offered rate không đạt target.
- Generator network/interface bão hòa.
- Client-side queue tăng.
- Connection pool phía generator cạn.
- Latency đo từ generator tăng dù server-side trace không tương ứng.
- Generator có GC pause hoặc thread contention.

### Tách generator và system under test

Nếu có thể, chạy generator trên host riêng hoặc tài nguyên được cô lập. Ghi CPU/memory/network của generator và kiểm tra nó có thể tạo offered load lớn hơn mức cần đo.

### Đồng hồ và timestamp

Nếu đo end-to-end giữa nhiều host, đồng hồ cần đồng bộ đủ tốt. Với latency nội bộ trong cùng process, dùng monotonic clock phù hợp. Không dùng wall-clock có thể nhảy để đo duration.

### Nhiễu môi trường

Ghi CPU steal/noisy neighbor, thermal throttling, disk contention, network congestion, background jobs và autoscaling events. Nếu baseline và candidate chạy trong điều kiện khác, đánh dấu giới hạn kết luận.

## 22. Tạo test manifest có thể tái lập

Mỗi lần thử nên có manifest để biết chính xác điều kiện nào tạo ra kết quả.

~~~yaml
test:
  name: api-mixed-workload
  version: 3
  seed: 481516
  duration:
    warmup: criteria-based
    measurement: 15m
  load:
    model: open-loop
    profile: ramp-then-steady
    target_rate: 800
    units: requests_per_second
  request_mix:
    get: 0.60
    search: 0.25
    update: 0.10
    create: 0.05
  data:
    dataset_id: catalog-v7
    records: 2000000
    key_distribution: skewed
    cache_state: warm
  runtime:
    jdk: recorded-at-run-time
    flags: recorded-at-run-time
    cpu_limit: recorded-at-run-time
    memory_limit: recorded-at-run-time
~~~

Đây là cấu trúc minh họa, không phải schema chuẩn bắt buộc. Không ghi secret hoặc dữ liệu nhạy cảm vào manifest.

### Những gì cần lưu cùng manifest

- Artifact commit và image digest.
- JDK vendor/version/build.
- JVM flags và collector.
- Dataset ID, generator version và seed.
- Load tool version/configuration.
- CPU/memory limit và host class.
- Reset/warm-up/steady-state criteria.
- Raw metrics, logs và recording reference.
- Run start/end và operator/automation identity.

## 23. Ví dụ: workload API có cache và key skew

Giả sử một catalog API có 60% get, 25% search, 10% update và 5% create. Production có 2 triệu sản phẩm và key distribution skew: nhóm sản phẩm phổ biến nhận phần lớn request.

### Test không đại diện

- Dataset chỉ có 10.000 sản phẩm.
- Key phân phối uniform.
- Cache luôn được preload đầy đủ.
- Chỉ gọi get endpoint.
- Payload search luôn nhỏ.
- Tải constant ở mức thấp.

Kết quả có thể cho cache hit cao, ít contention và latency thấp hơn production.

### Test đại diện hơn

- Dùng dataset đủ cardinality và index size gần production.
- Giữ key skew theo histogram đã thống kê.
- Phân phối payload search theo percentile.
- Trộn get/search/update/create theo tỷ lệ mục tiêu.
- Bao gồm cache cold, warm và invalidation phase.
- Chạy ramp tới peak và soak sau khi đạt steady-state gate.
- Theo dõi hit ratio, eviction, queue, p99, allocation, GC và RSS.

### Câu hỏi quyết định

Nếu p99 tăng khi key skew được bật nhưng CPU trung bình không tăng nhiều, kiểm tra lock/cache segment contention và shard hotspot trước khi đổi collector.

## 24. Ví dụ: batch worker xử lý file lớn

Một worker đọc file, parse record, validate và ghi database. Một bài test chỉ dùng file nhỏ có thể kết thúc trước khi heap, GC hoặc database đạt trạng thái đại diện.

### Thiết kế dữ liệu

- File nhỏ, trung bình và lớn theo percentile production.
- Tỷ lệ record hợp lệ/không hợp lệ.
- Field optional và record thiếu dữ liệu.
- Cardinality và duplicate key.
- Kích thước batch.
- Read/write ratio và index behavior.
- Số record trên mỗi partition.

### Thiết kế tải

- Một worker và nhiều worker.
- Batch size theo các mức có kiểm soát.
- Dataset lớn hơn working memory nếu production cần streaming.
- Soak qua nhiều batch.
- Spike hoặc restart giữa batch để đo checkpoint/recovery.

### Metric

- Records/second và completion time.
- CPU-seconds/record.
- Allocation bytes/record.
- Heap live set và GC overhead.
- Direct/native memory.
- Database throughput, lock và commit latency.
- Backlog, retry và checkpoint recovery time.

## 25. Ví dụ: xác định steady state cho JVM service

Giả sử service khởi động với cache rỗng và JIT chưa compile hot path.

| Phase | Dấu hiệu | Hành động |
|---|---|---|
| Startup | Class loading, framework init, dependency connect | Ghi time-to-ready |
| Early traffic | JIT compile, cache fill, pool warm-up | Chưa dùng làm steady-state sample |
| Stabilizing | Throughput tăng dần, hit ratio tăng, queue dao động | Tiếp tục quan sát |
| Candidate steady state | Throughput/latency/cache/heap lặp lại trong tolerance | Bắt đầu measurement window |
| Drift | Queue, heap live set hoặc RSS tăng liên tục | Không coi là steady state; điều tra |
| Recovery | Sau spike, queue drain và cache ổn định lại | Đo recovery time |

### Quy tắc

Không loại bỏ mọi metric xấu trong warm-up. Nếu startup/warm-up là mục tiêu dịch vụ, chính giai đoạn đó là đối tượng cần đo. Chỉ loại khỏi steady-state measurement khi câu hỏi đang đặt ra là steady-state performance.

## 26. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng một payload cố định | Bỏ qua size distribution và tail | Dùng histogram/buckets |
| Dataset quá nhỏ | Cache và working set không giống production | Giữ scale/cardinality phù hợp |
| Key phân phối đều trong khi production skew | Bỏ sót hot key/partition contention | Tạo phân bố theo thống kê |
| Chỉ test cache warm | Không thấy cold start/invalidation | Tách cold, warm và steady cache |
| Chỉ test một endpoint | Request mix sai | Dùng mixed workload |
| Chỉ dùng constant load | Bỏ qua burst và recovery | Thêm ramp, spike, soak |
| Warm-up theo số giây cố định | Có thể đo trước/sau steady state | Dùng steady-state criteria |
| Gọi startup là warm-up | Nhầm class loading/JIT/cache behavior | Tách startup, warm-up và measurement |
| Generator không đủ tải | Đánh giá thấp capacity | Monitor generator và tách tài nguyên |
| Closed-loop che overload | Offered load giảm khi service chậm | Dùng open-loop khi cần |
| Không reset state giữa runs | Candidate hưởng cache/JIT state khác | Dùng protocol reset/warm-up nhất quán |
| Dùng dữ liệu nhạy cảm không kiểm soát | Rủi ro privacy/security | Synthetic/masked data và access control |
| Chỉ lấy average | Che tail và drift | Percentile, histogram và time series |
| Gọi mọi trạng thái là steady state | Che leak, queue buildup hoặc autoscaling | Kiểm tra trend và stationary behavior |

## 27. Checklist thiết kế workload và steady-state test

### Trước khi chạy

- [ ] Xác định câu hỏi benchmark và phạm vi kết luận.
- [ ] Ghi request/operation mix.
- [ ] Chọn payload size distribution.
- [ ] Chọn dataset scale, cardinality và key skew.
- [ ] Xác định working set và cache state.
- [ ] Ghi read/write ratio và dependency behavior.
- [ ] Chọn arrival pattern, concurrency và burst.
- [ ] Chọn open-loop/closed-loop và xử lý coordinated omission.
- [ ] Chuẩn bị seed, dataset version và test manifest.
- [ ] Kiểm tra privacy và quyền truy cập dữ liệu.

### Trong khi chạy

- [ ] Theo dõi offered/accepted/completed/successful rate.
- [ ] Theo dõi latency percentiles và sample count.
- [ ] Theo dõi queue depth và backlog.
- [ ] Theo dõi CPU, throttling và generator saturation.
- [ ] Theo dõi heap/live set/allocation/GC.
- [ ] Theo dõi RSS/PSS/direct/native/cgroup memory.
- [ ] Theo dõi cache hit/miss/eviction và connection pool.
- [ ] Đánh dấu startup, warm-up, steady-state và recovery phases.
- [ ] Không bắt đầu measurement trước khi steady-state criteria đạt.

### Sau khi chạy

- [ ] Lưu raw results, logs, JFR và test manifest.
- [ ] Ghi mọi sai khác môi trường.
- [ ] Xác nhận dataset/generator seed và artifact identity.
- [ ] So sánh nhiều lần chạy và kiểm tra noise.
- [ ] Ghi giới hạn đại diện của workload.
- [ ] Không kết luận steady state nếu queue hoặc resource còn drift.

## 28. Bài tập tự kiểm tra

### Bài 1: Dataset nhỏ hơn production

Một search service được benchmark với 50.000 record, trong khi production có 20 triệu record và index lớn hơn nhiều.

**Câu hỏi:** Những metric nào có thể bị sai lệch? Bạn sẽ tăng dataset và giữ phân bố nào?

**Gợi ý:** Cardinality, index size, working set, cache hit, query plan và memory footprint.

### Bài 2: Key skew

Production có 10% key nhận 80% request, nhưng test dùng uniform distribution.

**Câu hỏi:** Những bottleneck nào có thể bị bỏ sót? Hãy đề xuất một test profile có skew.

**Gợi ý:** Hot cache key, lock contention, partition hotspot và database row contention.

### Bài 3: Warm-up quá ngắn

Benchmark bắt đầu đo ngay sau khi service đạt readiness. p99 giảm dần trong 5 phút tiếp theo.

**Câu hỏi:** Vì sao readiness chưa chứng minh steady state? Cần quan sát metric nào?

**Gợi ý:** JIT compilation, cache hit ratio, connection pool, throughput/latency trend và heap/GC cycles.

### Bài 4: Queue tăng trong steady load

Offered load giữ ở 1.000 request/second nhưng queue depth tăng liên tục và completed throughput chỉ đạt 900.

**Câu hỏi:** Hệ thống có steady state không? Điều gì sẽ xảy ra với memory và latency?

**Gợi ý:** Arrival rate vượt service rate; queue không ổn định, request giữ object và memory tăng.

### Bài 5: Closed-loop không tái hiện overload

Production bị p99 spike khi traffic burst, nhưng closed-loop benchmark không tạo spike tương tự.

**Câu hỏi:** Load model có thể đang che điều gì? Hãy chọn mô hình thay thế.

**Gợi ý:** Open-loop arrival rate, burst profile và coordinated omission.

### Bài 6: Soak test phát hiện RSS tăng

Heap live set ổn định nhưng RSS tăng từ từ trong 4 giờ.

**Câu hỏi:** Những dữ liệu nào cần thu để phân biệt native leak, allocator retention, mapped files và cache growth?

**Gợi ý:** NMT diff, BufferPoolMXBean, thread count, smaps/PSS, cgroup memory.stat và trend.

### Bài 7: Thiết kế test manifest

Thiết kế manifest cho một API multi-tenant có read/write mix, payload phân bố lệch, cache và traffic theo giờ.

**Câu hỏi:** Bạn sẽ lưu seed, dataset, request mix, arrival pattern, cache state, warm-up gate và measurement window như thế nào?

**Gợi ý:** Ghi version hóa mọi input và tiêu chí steady state; không chỉ ghi tổng request count.

## 29. Ghi nhớ khi xác định tải đại diện và trạng thái ổn định

Một phép đo có thể dùng để ra quyết định khi bạn trả lời được năm câu hỏi:

1. **Tải nào đang được phát?** Request mix, arrival rate, concurrency, burst, retry và dependency behavior.
2. **Dữ liệu nào đang được xử lý?** Payload distribution, dataset scale, cardinality, skew, locality và working set.
3. **Process đang ở phase nào?** Cold start, warm-up, steady state, saturation, soak hay recovery.
4. **Điều gì chứng minh trạng thái đo hợp lệ?** Throughput, latency, queue, CPU, heap, GC, cache và dependency không còn drift ngoài tolerance đã định.
5. **Có thể tái lập phép đo không?** Artifact, JDK, flags, dataset version, seed, load profile, environment và test manifest được lưu đầy đủ.

Workload đại diện không nhất thiết sao chép mọi chi tiết production; nó phải giữ những đặc điểm làm thay đổi chi phí xử lý và trạng thái tài nguyên. Steady state cũng không phải một khoảng thời gian cố định sau startup; nó là trạng thái được xác nhận bằng dữ liệu. Khi kiểm soát được tải, dữ liệu và phase của runtime, bạn mới có thể so sánh baseline với candidate một cách công bằng và biết kết quả có áp dụng được cho dịch vụ đang vận hành hay không.
