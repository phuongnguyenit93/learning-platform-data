# Đánh giá tài nguyên và điều kiện vận hành trước khi triển khai

## 1. Vì sao phải đánh giá trước khi triển khai?

Trong **DATAFLOW_PROGRAMMING**, một chương trình thường được tổ chức thành đồ thị gồm source, operator, luồng dữ liệu và sink. Mỗi operator có thể tiêu thụ CPU, bộ nhớ, network, storage và state theo cách khác nhau. Một pipeline chạy tốt với vài nghìn event trong môi trường phát triển chưa chắc hoạt động ổn định khi nhận hàng triệu event mỗi giờ, payload lớn, dữ liệu đến theo burst hoặc một dịch vụ phụ thuộc bị chậm.

Đánh giá trước triển khai giúp trả lời các câu hỏi:

- Pipeline phải xử lý bao nhiêu dữ liệu ở tải bình thường, giờ cao điểm và tình huống burst?
- Mục tiêu latency, throughput, availability và thời gian phục hồi là gì?
- Operator nào cần nhiều CPU, memory, network hoặc state storage nhất?
- Số worker, parallelism, queue capacity và concurrency nên bắt đầu ở mức nào?
- Nếu source, worker, network hoặc sink gặp lỗi, dữ liệu được giữ và xử lý lại ra sao?
- Ai theo dõi hệ thống, nhận cảnh báo, xử lý sự cố và quyết định rollback?

Không có một con số CPU hoặc RAM phù hợp cho mọi pipeline. Quyết định phải dựa trên workload thực tế, semantics dữ liệu, giới hạn của dependency và mục tiêu vận hành.

```mermaid
flowchart TD
    R["Yêu cầu nghiệp vụ và SLO"] --> W["Đặc trưng workload"]
    W --> C["Mô hình năng lực và tài nguyên"]
    C --> D["Thiết kế topology, state và recovery"]
    D --> T["Load / stress / fault testing"]
    T --> G{"Đạt tiêu chí go/no-go?"}
    G -->|Có| P["Triển khai có kiểm soát"]
    G -->|Chưa| C
    P --> O["Quan sát và vận hành"]
```

Bài học thuộc chương **Thiết kế chương trình** của module **DATAFLOW_PROGRAMMING**. Module học mô hình lập trình dataflow, nơi quan hệ phụ thuộc được biểu diễn bằng đồ thị, cùng thiết kế pipeline, ghép luồng, lập lịch, backpressure, xử lý phân tán và hiện thực bằng CompletableFuture hoặc Reactive Streams. Bài này tập trung vào việc biến yêu cầu thành một kế hoạch tài nguyên và vận hành có thể kiểm chứng trước khi đưa pipeline vào môi trường thật.

Sau bài học, bạn có thể:

- Xác định workload, SLO và các giới hạn dữ liệu trước khi chọn tài nguyên.
- Ước lượng năng lực worker, parallelism, memory, network, state và checkpoint.
- Phát hiện bottleneck, data skew và giới hạn từ dịch vụ bên ngoài.
- Chọn topology triển khai, chiến lược scale và phương án phục hồi.
- Xác định metric, alert, runbook, quyền truy cập và kế hoạch rollback.
- Thiết kế load test, stress test và fault injection với tiêu chí go/no-go rõ ràng.

## 2. Bắt đầu từ yêu cầu nghiệp vụ và SLO

Trước khi chọn worker hoặc framework, hãy xác định kết quả nghiệp vụ mà pipeline phải bảo đảm. Ví dụ một pipeline xử lý giao dịch có thể cần cập nhật báo cáo trong vòng 10 giây, không làm mất giao dịch đã xác nhận và phục hồi sau lỗi trong vòng 5 phút.

Các mục tiêu cần được định nghĩa bằng số đo và phạm vi rõ ràng:

| Mục tiêu | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Throughput | Bao nhiêu record mỗi giây/giờ? | 8.000 event/giây ở giờ cao điểm |
| Latency | Đo từ thời điểm nào tới thời điểm nào? | p95 dưới 3 giây từ ingest tới sink |
| Availability | Trong khoảng thời gian nào và tính theo tiêu chí gì? | 99,9% theo tháng |
| Data correctness | Có cho phép mất, trùng hoặc cập nhật muộn không? | Không mất giao dịch đã commit; duplicate phải được khử |
| Recovery time | Sau lỗi cần bao lâu để xử lý trở lại? | RTO 5 phút |
| Recovery point | Có thể mất tối đa bao nhiêu dữ liệu đã xác nhận? | RPO bằng 0 cho dữ liệu đã commit theo giao thức |
| Freshness | Dữ liệu đầu ra được phép cũ tối đa bao lâu? | Dashboard chậm không quá 15 giây |
| Retention | Giữ event, state và log trong bao lâu? | Event 30 ngày, audit 1 năm |

### 2.1. Phân biệt latency, freshness và processing time

Latency thường đo thời gian một record đi qua pipeline. Freshness đo độ mới của kết quả hoặc dữ liệu hiển thị. Processing time là thời điểm operator thực thi; event time là thời điểm sự kiện xảy ra theo nguồn. Một pipeline có processing latency thấp vẫn có thể có freshness kém nếu source bị lag nhiều phút.

Định nghĩa rõ điểm bắt đầu và kết thúc của phép đo. Ví dụ:

\\[
L_{end-to-end}=t_{sink\\_commit}-t_{source\\_ingest}
\\]

Nếu nghiệp vụ yêu cầu tính từ lúc event thực sự xảy ra, cần dùng event time đáng tin cậy và xử lý clock skew/late event theo chính sách riêng.

### 2.2. Dùng percentile thay vì chỉ dùng trung bình

Latency trung bình có thể che giấu một nhóm record bị chậm. Hãy theo dõi p50, p95, p99 và maximum có ngữ cảnh. SLO nên xác định percentile, cửa sổ đo và tỷ lệ request/record được phép vượt ngưỡng.

Ví dụ p99 dưới 5 giây trong mỗi cửa sổ 5 phút cụ thể hơn “pipeline phải nhanh”. Nếu chỉ ghi “trung bình dưới 1 giây”, một số record có thể chậm hàng phút mà chỉ số vẫn đạt.

## 3. Đặc trưng workload trước khi sizing

Workload không chỉ là số record trung bình. Cần mô tả cả kích thước, phân phối, nhịp đến, độ lệch và trạng thái của dữ liệu.

| Thuộc tính | Cần đo hoặc ước lượng | Vì sao quan trọng |
|---|---|---|
| Arrival rate | Trung bình, peak, burst, mùa vụ | Quyết định năng lực ingest |
| Payload size | Trung bình, p95, maximum | Ảnh hưởng network, memory và serialization |
| Record complexity | Số trường, nested data, schema evolution | Ảnh hưởng parse/validate |
| Key distribution | Cardinality, hot key, skew | Quyết định partition và parallelism |
| Event-time disorder | Độ trễ, out-of-order, clock skew | Ảnh hưởng watermark và window state |
| State growth | Số key, window, TTL, kích thước state | Quyết định RAM và storage |
| Fan-out | Số output hoặc join match trên một input | Có thể khuếch đại tải |
| External calls | QPS, latency, quota, timeout | Giới hạn concurrency và throughput |
| Retention/replay | Thời gian lưu và khả năng replay | Ảnh hưởng storage, recovery và dedup |

### 3.1. Tải trung bình và tải đỉnh

Nếu nguồn phát 2.000 event/giây trong phần lớn thời gian nhưng tăng lên 12.000 event/giây trong 3 phút mỗi giờ, sizing theo 2.000 có thể làm backlog tăng mạnh trong giờ cao điểm.

Hãy lưu lại time series đủ dài để nhận diện peak theo giây/phút/giờ, burst ngắn, chu kỳ theo ngày, batch replay sau outage, traffic tăng khi nhiều client reconnect và sự kiện bất thường như campaign hoặc chốt sổ.

Nếu không thể xử lý peak tức thời, cần xác định queue có thể hấp thụ bao lâu và thời gian drain backlog sau peak.

### 3.2. Payload và fan-out

Một event 2 KB và một event 200 KB có chi phí hoàn toàn khác nhau dù record rate bằng nhau. Join một event với 50 bản ghi có thể tạo 50 output; một phép map một-một không tạo fan-out tương tự.

Ước lượng tải theo byte:

\\[
InputBytesPerSecond=\\lambda\\times S_{avg}
\\]

Trong đó \\(\\lambda\\) là record/giây và \\(S_{avg}\\) là kích thước record trung bình theo byte. Khi sizing network và memory, nên dùng thêm p95/p99 payload và overhead serialization.

### 3.3. Cardinality và hot key

Cardinality cao làm tăng số entry state, index và metadata. Hot key làm một số partition nhận nhiều dữ liệu hơn phần còn lại. Trung bình 1.000 event/giây trên 100 partition không có nghĩa mỗi partition nhận đúng 10 event/giây.

Hãy đo phân phối theo key và top-N key, không chỉ đo tổng throughput. Nếu một key chiếm phần lớn tải, tăng parallelism có thể không giúp vì mọi event của key đó vẫn đi tới cùng owner.

## 4. Mô hình năng lực và số worker

Đầu tiên, đo năng lực xử lý bền vững của một worker cho đúng workload, cùng phiên bản code, cấu hình serialization, state backend và loại máy dự kiến.

Gọi:

- \\(\\lambda\\): tốc độ input cần xử lý, record/giây;
- \\(\\mu\\): năng lực bền vững của một worker tương đương;
- \\(u\\): mức sử dụng mục tiêu, nhỏ hơn 1 để giữ headroom;
- \\(n\\): số worker tương đương cần có.

Ước lượng ban đầu:

\\[
n\\ge\\left\\lceil\\frac{\\lambda}{u\\mu}\\right\\rceil
\\]

Ví dụ peak là 8.000 record/giây, mỗi worker xử lý ổn định 2.500 record/giây và mục tiêu utilization 70%:

\\[
n\\ge\\left\\lceil\\frac{8.000}{0,7\\times2.500}\\right\\rceil=5
\\]

Kết quả là ít nhất 5 worker tương đương theo mô hình đơn giản. Đây chưa phải cấu hình cuối cùng: phải cộng thêm nhu cầu HA, state restore, sink capacity, network overhead, data skew và worker failure.

### 4.1. Tính năng lực theo bottleneck của graph

Nếu graph có các stage nối tiếp, throughput tối đa của pipeline bị giới hạn bởi stage có năng lực thấp nhất sau khi tính parallelism:

\\[
C_{pipeline}\\le\\min(C_1,C_2,\\ldots,C_k)
\\]

Ví dụ source có thể đọc 20.000 record/giây, parse xử lý 18.000, enrich xử lý 7.000 và sink ghi 6.000. Tăng source hoặc parse không làm throughput cuối vượt năng lực sink nếu các stage sau không thay đổi.

Với fan-out, một input có thể tạo nhiều output; với filter, chỉ một phần record đi tiếp. Vì vậy, cần đo input/output rate từng operator và tính năng lực theo số record thực sự đi qua từng stage.

### 4.2. Headroom và khả năng chịu lỗi

Không nên thiết kế để tất cả worker chạy gần 100% liên tục. Cần headroom cho burst, GC, checkpoint, rebalance, retry và một worker bị mất.

Nếu cần duy trì throughput khi mất một worker, sizing phải kiểm tra:

\\[
(n-1)\\times u\\mu\\ge\\lambda_{required}
\\]

Đây là mô hình đơn giản cho các worker đồng đều. Nếu state partition không thể di chuyển ngay hoặc một key nóng nằm trên worker lỗi, thời gian phục hồi còn phụ thuộc checkpoint và reassignment.

## 5. Sizing CPU và parallelism

CPU phụ thuộc vào số phép tính trên mỗi record, serialization, compression, hashing, encryption, garbage collection và callback scheduling.

Một quy trình thực tế:

1. Đo CPU per record ở từng operator.
2. Xác định operator CPU-bound bằng busy time và profiling.
3. Chọn parallelism đủ để chia tải, nhưng không vượt quá số partition/key group hữu ích.
4. Chạy thử ở mức tải peak và quan sát throughput khi tăng parallelism.
5. Dừng tăng khi throughput không cải thiện hoặc overhead coordination bắt đầu lớn hơn lợi ích.

### 5.1. Parallelism không bằng số CPU một cách máy móc

Operator CPU-bound có thể cần parallelism gần số core khả dụng, nhưng operator I/O-bound có thể cần nhiều task hơn để che thời gian chờ. Ngược lại, quá nhiều task làm tăng context switch, queue, memory và checkpoint metadata.

Parallelism còn bị giới hạn bởi số partition nguồn, số key group hoặc shard, khả năng chia state, giới hạn concurrency của dịch vụ ngoài, số connection database cho phép và topology của runtime.

### 5.2. Không scale source riêng lẻ

Nếu source tăng parallelism nhưng downstream không tăng năng lực, backlog sẽ dịch chuyển tới queue tiếp theo. Hãy xem toàn graph và xác định nơi backpressure bắt đầu, rồi scale operator bottleneck cùng dependency liên quan.

## 6. Sizing memory và state

Memory không chỉ chứa object đang xử lý. Một pipeline có thể dùng RAM cho operator state và keyed state, window/timer/join buffer, network buffers và bounded queues, in-flight async requests, cache/index, serialization buffers, runtime metadata và thread stack.

Một ước lượng tổng quát:

\\[
M_{required}\\approx
M_{state}+M_{buffers}+M_{inflight}+M_{cache}+M_{runtime}+M_{headroom}
\\]

Đây là mô hình phân rã để lập ngân sách; mỗi thành phần cần đo hoặc benchmark. Không cộng các số liệu đã bao gồm lẫn nhau, ví dụ state backend off-heap và heap cache có thể được thống kê ở các vùng khác nhau.

### 6.1. Ước lượng state

Với \\(N\\) key, kích thước state trung bình \\(S_k\\), overhead/index \\(O\\):

\\[
M_{state}\\approx N\\times(S_k+O)
\\]

Ví dụ có 2 triệu customer key, state trung bình 400 byte và overhead/index 250 byte:

\\[
M_{state}\\approx2.000.000\\times650=1,3\\text{ GB}
\\]

Con số này chưa tính bản sao, checkpoint buffer, cache và phân mảnh. Cần dùng kích thước đo từ state backend thực tế thay vì chỉ kích thước object Java trên lý thuyết.

### 6.2. Window và allowed lateness

Window dài hơn, allowed lateness lớn hơn hoặc nhiều key hơn có thể giữ state lâu hơn. Một ước lượng state theo cửa sổ cần xét số window đồng thời mở, số key hoạt động trong mỗi window, số accumulator/record cần giữ, thời gian giữ sau watermark và session window có thể kéo dài.

TTL chỉ an toàn khi phù hợp với semantics nghiệp vụ. Xóa state quá sớm có thể làm mất khả năng cập nhật late event hoặc ghép dữ liệu.

### 6.3. Buffer và in-flight request

Nếu async operator cho phép tối đa \\(I\\) request đồng thời và mỗi request giữ trung bình \\(S_i\\) byte state/payload, phần memory tương ứng có thể ước lượng:

\\[
M_{inflight}\\approx I\\times S_i
\\]

Ngoài payload còn có callback, future, timer và connection metadata. Giới hạn in-flight là một phần của resource planning, không chỉ là tham số hiệu năng.

## 7. Sizing network, storage và checkpoint

### 7.1. Network

Network mang input, output, shuffle, broadcast, replication và state migration. Ước lượng cơ bản:

\\[
B_{network}\\ge B_{input}+B_{shuffle}+B_{output}+B_{replication}
\\]

Thêm overhead protocol, compression, encryption và burst. Với shuffle, một record có thể đi qua network nhiều lần giữa các stage. Cần đo bytes/s theo từng link hoặc worker và kiểm tra NIC/throughput thực tế.

### 7.2. Storage và retention

Storage có thể chứa source log, checkpoint, savepoint, state backend, DLQ, audit và output staging. Dung lượng cần tính theo tốc độ ghi byte/giây, retention period, replication factor, checkpoint interval và snapshot size, số bản snapshot cần giữ, tốc độ compaction/cleanup và khả năng tăng đột biến khi replay/backfill.

Một hệ thống có đủ dung lượng nhưng IOPS hoặc throughput storage thấp vẫn có thể bị checkpoint chậm.

### 7.3. Checkpoint bandwidth

Nếu checkpoint có kích thước \\(S_c\\) và cần hoàn tất trong thời gian \\(T_c\\), băng thông ghi tối thiểu trung bình:

\\[
B_{checkpoint}\\ge\\frac{S_c}{T_c}
\\]

Ví dụ snapshot 30 GB cần hoàn tất trong 60 giây, cần ít nhất khoảng 500 MB/giây băng thông ghi hữu hiệu, chưa tính overhead và cạnh tranh với workload khác.

Checkpoint interval, state size và storage bandwidth phải được thiết kế cùng nhau. Checkpoint quá thường xuyên tăng overhead; quá thưa làm tăng lượng dữ liệu phải replay sau lỗi.

## 8. Queue, backpressure và khả năng bắt kịp backlog

Queue hữu hạn có thể hấp thụ burst ngắn. Nếu producer liên tục nhanh hơn consumer, backlog vẫn tăng:

\\[
\\frac{dQ}{dt}=\\lambda-\\mu
\\]

Khi \\(\\lambda>\\mu\\), thời gian queue đầy với capacity \\(K\\) và queue ban đầu rỗng:

\\[
t_{full}\\approx\\frac{K}{\\lambda-\\mu}
\\]

Ví dụ producer phát 9.000 record/giây, consumer xử lý 7.000 record/giây và queue capacity 40.000 record. Queue đầy sau khoảng 20 giây nếu tốc độ giữ nguyên.

### 8.1. Thời gian drain backlog

Sau burst, nếu input giảm còn \\(\\lambda_{normal}\\) và năng lực consumer là \\(C\\), thời gian drain backlog \\(B\\) gần đúng:

\\[
t_{drain}\\approx\\frac{B}{C-\\lambda_{normal}}
\\]

Điều kiện là \\(C>\\lambda_{normal}\\). Nếu năng lực chỉ bằng input bình thường, backlog không giảm.

### 8.2. Chọn chính sách khi queue đầy

- truyền backpressure về source;
- pause/resume partition nếu connector hỗ trợ;
- giảm concurrency hoặc tốc độ nhận;
- batch/combine để giảm số message;
- spill sang storage nếu semantics cho phép;
- từ chối hoặc chuyển dữ liệu sang DLQ theo hợp đồng;
- scale consumer nếu bottleneck có thể chia song song.

Không dùng unbounded queue để che giấu thiếu năng lực. Cần giới hạn theo item và byte, đồng thời cảnh báo trước khi queue đạt ngưỡng nguy hiểm.

## 9. Dependency và giới hạn bên ngoài

Một pipeline có thể có đủ CPU nhưng vẫn không đạt throughput vì dependency ngoài bị giới hạn.

| Dependency | Giới hạn cần xác định |
|---|---|
| Database | QPS, connection limit, transaction latency, lock contention, IOPS |
| HTTP API | Rate limit, quota theo tenant, timeout, concurrency và Retry-After |
| Message broker | Partition count, consumer group, retention, throughput, max message size |
| Object storage | Request rate, throughput, consistency và chi phí request |
| Schema registry | Lookup latency, cache và compatibility policy |
| Secrets/config service | Availability, rotation và rate limit |
| Sink analytics | Batch size, commit latency, dedup/upsert semantics |

### 9.1. Giới hạn concurrency

Nếu API ngoài cho phép tối đa 500 request đồng thời hoặc 2.000 request/giây, tăng worker có thể làm toàn hệ thống vượt quota. Hãy đặt semaphore/bulkhead hoặc concurrency limit dùng chung theo dependency, tenant hoặc API key.

### 9.2. Timeout và retry

Timeout cần nhỏ hơn deadline nghiệp vụ và phù hợp latency của dependency. Retry cần exponential backoff, jitter, retry budget và idempotency key cho side effect. Nếu không, dependency chậm có thể bị retry storm làm quá tải hơn.

### 9.3. Bulkhead và circuit breaker

Bulkhead tách pool/queue để một dependency chậm không chiếm hết tài nguyên của pipeline. Circuit breaker tạm dừng gọi dependency khi tỷ lệ lỗi vượt ngưỡng. Hai cơ chế này bổ sung cho backpressure và retry; chúng không thay thế việc giới hạn tổng tải.

## 10. Thiết kế topology triển khai

Topology phải phản ánh failure domain và đường đi dữ liệu: số worker và placement, zone/rack/host distribution, source partition và consumer ownership, operator parallelism và chaining, network shuffle và locality, state backend và storage location, checkpoint coordinator và metadata store, sink transaction/commit boundary.

### 10.1. High availability

Nếu yêu cầu chịu lỗi node hoặc zone, không đặt toàn bộ replica, checkpoint hoặc dependency quan trọng trong cùng failure domain. Kiểm tra khả năng khôi phục khi mất một worker, một rack hoặc một zone theo đúng mức dự phòng đã thiết kế.

### 10.2. Placement và locality

Đặt operator gần dữ liệu hoặc state backend có thể giảm network latency. Nhưng locality không được làm mất khả năng failover. Cần cân bằng giữa data locality, phân tán tải, vùng lỗi và chi phí cross-zone.

### 10.3. Nguồn và sink

Kiểm tra số partition nguồn có đủ parallelism hay không, nguồn có replay được không, sink có upsert/idempotency hoặc transaction không, và hệ thống xử lý thế nào khi sink tạm ngừng. Source offset và sink commit phải phối hợp với checkpoint nếu cần bảo đảm không mất/nhân đôi kết quả.

## 11. State, checkpoint và kế hoạch phục hồi

Trước khi triển khai, hãy xác định state nào là keyed, operator hoặc broadcast state; state được lưu ở đâu và dung lượng dự kiến; checkpoint interval, timeout và retention; source offset/split được snapshot ra sao; timer, watermark, window và dedup state có được phục hồi không; sink có transaction hoặc idempotent write không; restore từ checkpoint mất bao lâu; replay backlog sau restore cần bao lâu để bắt kịp.

### 11.1. Recovery time

Thời gian phục hồi gần đúng:

\\[
T_{recovery}=T_{detect}+T_{restart}+T_{restore}+T_{replay}+T_{warmup}
\\]

Hãy đo từng thành phần bằng fault injection. Chỉ đo thời gian process khởi động lại sẽ bỏ qua restore state và replay dữ liệu, vốn có thể chiếm phần lớn thời gian.

### 11.2. RPO và checkpoint

Checkpoint gần nhất xác định trạng thái có thể khôi phục, nhưng RPO thực tế còn phụ thuộc source retention, checkpoint completion, sink commit protocol và semantics của external side effect. Không được tuyên bố “không mất dữ liệu” chỉ vì đã bật checkpoint.

### 11.3. Kiểm thử restore định kỳ

Một checkpoint chưa từng được restore thử không phải bằng chứng đủ về khả năng phục hồi. Hãy diễn tập restore trong môi trường tương đương production, kiểm tra serializer compatibility, state completeness, source offsets và output consistency.

## 12. Bảo mật và quản trị dữ liệu

Điều kiện triển khai còn gồm quyền truy cập và cách bảo vệ dữ liệu:

- xác thực và phân quyền source, broker, state backend và sink;
- dùng secret manager thay vì ghi credential vào source/config công khai;
- mã hóa dữ liệu khi truyền và khi lưu nếu yêu cầu;
- giới hạn quyền theo least privilege;
- quản lý rotation credential và certificate;
- phân loại dữ liệu nhạy cảm và chính sách masking;
- xác định retention, deletion và audit;
- kiểm soát truy cập dashboard, log và checkpoint chứa payload.

Checkpoint có thể chứa dữ liệu nghiệp vụ đầy đủ. Hãy xem nó như dữ liệu production: bảo vệ quyền đọc, retention, encryption và quy trình xóa theo chính sách.

## 13. Observability và khả năng vận hành

Một pipeline sẵn sàng triển khai phải có đủ tín hiệu để người vận hành phát hiện và định vị vấn đề.

| Nhóm | Metric/log cần có |
|---|---|
| Throughput | Input/output records và bytes per second |
| Latency | p50/p95/p99 end-to-end và per operator |
| Queue | Depth, capacity, oldest item age, buffer occupancy |
| Backpressure | Busy/idle/backpressured time |
| Resources | CPU, heap, off-heap, GC, disk, network |
| State | State bytes, key count, state growth, hot-key skew |
| Checkpoint | Duration, size, alignment, failure, restore time |
| Reliability | Restart count, retry count, failed records, DLQ depth |
| Dependency | Error rate, latency, quota, connection pool |
| Correctness | Duplicate, late event, rejected schema, reconciliation mismatch |

### 13.1. Alert phải gắn với hành động

Một alert hữu ích nên nêu điều kiện, mức độ ảnh hưởng, owner và runbook. Ví dụ:

- consumer lag tăng liên tục 10 phút: kiểm tra throughput operator bottleneck và dependency;
- checkpoint thất bại nhiều lần: kiểm tra storage, alignment và state size;
- DLQ oldest age vượt SLA: dừng replay tự động và điều tra loại lỗi;
- sink error rate tăng: kiểm tra quota, connection pool và idempotency;
- state growth vượt dự báo: kiểm tra TTL, key cardinality và window retention.

Tránh cảnh báo chỉ dựa trên CPU cao nếu chưa có mối liên hệ với SLO hoặc hành động cụ thể.

### 13.2. Runbook

Runbook cần ghi:

1. Triệu chứng và dashboard cần mở.
2. Cách xác định operator/source/sink gây lỗi.
3. Các thao tác an toàn như pause source, giảm concurrency hoặc rollback.
4. Cách kiểm tra checkpoint và offset trước khi replay.
5. Điều kiện escalation tới owner dependency.
6. Cách xác nhận dữ liệu đúng sau phục hồi.

Các thao tác có thể gây mất hoặc phát lại dữ liệu cần ghi rõ điều kiện và người có quyền thực hiện.

## 14. Kiểm thử trước khi go-live

Không chỉ chạy happy path. Bộ kiểm thử cần mô phỏng workload và điều kiện vận hành gần production.

| Loại kiểm thử | Mục tiêu |
|---|---|
| Functional | Kết quả nghiệp vụ và schema đúng |
| Load | Đạt throughput/SLO ở tải mục tiêu |
| Stress | Xác định điểm quá tải và hành vi khi vượt capacity |
| Burst | Đánh giá queue và backpressure khi tải tăng đột ngột |
| Soak | Phát hiện memory leak, state growth và degradation theo thời gian |
| Skew/hot key | Kiểm tra partition mất cân bằng |
| Dependency degradation | Timeout, rate limit, sink chậm và mất kết nối |
| Failure injection | Worker/node/network crash và restart |
| Checkpoint/restore | Đo thời gian và xác minh state/offset |
| Replay/reconciliation | Đảm bảo duplicate không tạo sai lệch |
| Security | Xác minh quyền, secret, encryption và audit |

### 14.1. Kiểm thử ở tải cao hơn dự kiến

Nếu mục tiêu peak là 8.000 record/giây, hãy kiểm tra thêm một mức cao hơn theo chính sách capacity, ví dụ 10.000 hoặc 12.000 record/giây. Mục tiêu là biết pipeline degrade thế nào, queue tăng ra sao và khi nào backpressure hoặc admission control kích hoạt.

### 14.2. Soak test

Một pipeline có thể chạy tốt trong 10 phút nhưng tăng state hoặc memory liên tục trong 24 giờ. Soak test giúp phát hiện state không được cleanup, queue tích lũy, connection leak, checkpoint size tăng, GC pause tăng, log/audit storage đầy và timer hoặc dedup state giữ lâu hơn dự kiến.

### 14.3. Fault injection

Thử dừng worker, làm chậm sink, ngắt network, làm checkpoint timeout hoặc khiến dependency trả 429/503. Xác minh pipeline phục hồi theo RTO, không mất dữ liệu đã commit và không tạo side effect trùng ngoài chính sách.

## 15. Kế hoạch triển khai và rollback

Một lần triển khai có kiểm soát thường gồm:

1. Xác nhận artifact, cấu hình, schema và secret đúng môi trường.
2. Kiểm tra quota, network route, storage, broker partition và quyền truy cập.
3. Tạo checkpoint/savepoint hoặc xác định cách bootstrap state.
4. Triển khai canary với một phần traffic hoặc một nhóm partition nếu kiến trúc cho phép.
5. So sánh output, latency, lag, error rate và resource với baseline.
6. Mở rộng traffic theo từng bước khi tiêu chí đạt.
7. Giữ phiên bản và checkpoint trước đó trong thời gian xác nhận.
8. Rollback nếu correctness, SLO hoặc recovery criteria không đạt.

### 15.1. Go/no-go criteria

Quyết định triển khai cần dựa trên tiêu chí đã thống nhất trước:

- throughput đạt peak dự kiến với headroom;
- p95/p99 latency đạt SLO;
- queue/backpressure ổn định, không tăng vô hạn;
- memory/state/checkpoint nằm trong ngân sách;
- restore test đạt RTO/RPO đã cam kết;
- dependency quota và sink throughput đủ;
- duplicate, late event và DLQ có chính sách;
- alert, dashboard và runbook sẵn sàng;
- security/access review hoàn tất;
- rollback đã được diễn tập hoặc có quy trình đã xác minh.

Nếu một tiêu chí quan trọng chưa đạt, cần ghi rõ rủi ro, owner và điều kiện chấp nhận trước khi go-live.

## 16. Ví dụ đánh giá một pipeline trước triển khai

Xét pipeline nhận event giao dịch:

```text
Broker
  -> Parse / Validate
  -> Enrich account profile (HTTP)
  -> Keyed aggregate by accountId
  -> Database sink
```

Giả định đầu vào đã đo:

| Thuộc tính | Giá trị giả định |
|---|---:|
| Average input | 3.000 event/giây |
| Peak input | 8.000 event/giây |
| Average payload | 1,5 KB |
| p99 payload | 8 KB |
| Worker capacity đã benchmark | 2.500 event/giây |
| Target utilization | 70% |
| HTTP dependency quota | 4.000 request/giây |
| End-to-end p95 SLO | 3 giây |
| Recovery time objective | 5 phút |

### 16.1. Tính worker ban đầu

Năng lực mục tiêu mỗi worker:

\\[
2.500\\times0,7=1.750\\text{ event/s}
\\]

Số worker cho peak:

\\[
n=\\left\\lceil\\frac{8.000}{1.750}\\right\\rceil=5
\\]

Nếu yêu cầu chịu lỗi một worker mà vẫn xử lý peak, cần kiểm tra:

\\[
(n-1)\\times1.750\\ge8.000
\\]

Với 5 worker, năng lực sau khi mất một worker là 7.000 event/giây, chưa đủ peak. Theo mô hình đơn giản, cần ít nhất 6 worker để còn 5 worker hoạt động sau một lỗi. Đây vẫn là sizing ban đầu; phải xác minh phân vùng state và bottleneck sink.

### 16.2. Kiểm tra HTTP dependency

Nếu mỗi event gọi một request, peak 8.000 event/giây vượt quota 4.000 request/giây. Tăng worker không giải quyết được. Cần cache profile, batch lookup, giảm số lần enrich, giới hạn concurrency hoặc thương lượng quota. Nếu cache có TTL, cần xác định độ mới dữ liệu nghiệp vụ chấp nhận được.

### 16.3. Kiểm tra network input

Ở average payload 1,5 KB:

\\[
8.000\\times1,5\\text{ KB}=12.000\\text{ KB/s}\\approx12\\text{ MB/s}
\\]

Đây là ước lượng payload đầu vào ở peak, chưa gồm protocol, replication, shuffle, output và state transfer. Dùng p99 payload để kiểm tra burst memory và network buffer.

### 16.4. Xác định rủi ro state và recovery

Keyed aggregate cần giữ state theo accountId. Phải đo số account hoạt động, kích thước state/key, TTL và tốc độ tăng state. Checkpoint phải gắn với broker offset và sink commit semantics. Kiểm thử restore cần chứng minh job bắt đầu từ đúng offset, state tổng không thiếu/trùng và thời gian restore + replay nằm trong RTO 5 phút.

### 16.5. Kết luận go/no-go của ví dụ

Với các giả định trên, worker sizing ban đầu có thể là 6 worker tương đương để có khả năng chịu lỗi một worker ở peak. Tuy nhiên, pipeline chưa sẵn sàng triển khai cho tới khi giải quyết giới hạn HTTP 4.000 request/giây, xác minh sink throughput, đo state/checkpoint và chạy restore/fault test. Một con số worker đúng không thể bù cho dependency không đủ năng lực.

## 17. Bài tập tự thực hành

**Bài 1 — Sizing worker.** Peak input là 12.000 record/giây. Một worker xử lý bền vững 3.000 record/giây, target utilization 75%. Cần tối thiểu bao nhiêu worker theo mô hình đơn giản? Nếu cần chịu lỗi một worker mà vẫn giữ peak thì cần bao nhiêu?

**Bài 2 — Queue.** Producer phát 10.000 record/giây, consumer xử lý 7.500 record/giây, queue capacity 50.000 record và ban đầu rỗng. Ước lượng thời gian queue đầy nếu tốc độ không đổi.

**Bài 3 — Drain backlog.** Backlog là 900.000 record. Input bình thường 2.000 record/giây, consumer có năng lực 5.000 record/giây. Ước lượng thời gian drain nếu năng lực giữ ổn định.

**Bài 4 — State sizing.** Pipeline có 1,5 triệu key, mỗi key cần 500 byte state và 300 byte overhead/index. Ước lượng dung lượng state thô. Nêu các phần memory chưa được tính.

**Bài 5 — Checkpoint bandwidth.** Snapshot 24 GB cần ghi trong 40 giây. Tính băng thông ghi tối thiểu trung bình theo GB thập phân mỗi giây. Vì sao nên chừa headroom?

**Bài 6 — Dependency bottleneck.** Pipeline nhận 6.000 event/giây và mỗi event gọi HTTP API có quota 3.000 request/giây. Nêu ba hướng xử lý và rủi ro cần kiểm tra.

**Bài 7 — SLO.** Pipeline có p50 latency 200 ms nhưng p99 latency 12 giây, trong khi SLO p99 là 5 giây. Vì sao không thể kết luận hệ thống đạt yêu cầu từ p50? Nêu các metric cần xem thêm.

**Bài 8 — Go/no-go.** Load test đạt throughput, nhưng restore test mất 12 phút trong khi RTO là 5 phút. Có nên go-live không? Nêu các hướng cải thiện và kiểm tra lại.

### Gợi ý đáp án

- **Bài 1:** Năng lực mục tiêu mỗi worker là 3.000 × 0,75 = 2.250 record/s. Cần ceil(12.000 / 2.250) = 6 worker. Để chịu lỗi một worker, cần 7 worker theo giả định đồng đều.
- **Bài 2:** Chênh lệch là 2.500 record/s. Queue đầy sau 50.000 / 2.500 = 20 giây.
- **Bài 3:** Năng lực dư là 5.000 - 2.000 = 3.000 record/s. Drain mất 900.000 / 3.000 = 300 giây, tức 5 phút.
- **Bài 4:** State thô là 1.500.000 × 800 = 1,2 GB. Chưa tính object/runtime overhead khác, buffers, cache, timer, checkpoint staging, replication và headroom.
- **Bài 5:** 24 / 40 = 0,6 GB/s. Cần headroom cho storage contention, metadata, checkpoint đồng thời và biến động kích thước snapshot.
- **Bài 6:** Có thể cache/batch lookup; giảm hoặc gộp số lần gọi; hoặc thương lượng quota/tách luồng theo giới hạn. Cần kiểm tra độ mới cache, batch semantics, rate limit, timeout, retry và concurrency.
- **Bài 7:** p50 chỉ mô tả median; p99 vượt SLO nên hệ thống chưa đạt. Xem latency theo operator, queue depth, backpressure, hot key, dependency latency, payload size và retry.
- **Bài 8:** Chưa nên go-live nếu RTO 5 phút là yêu cầu bắt buộc. Tối ưu state size/backend, checkpoint/restore parallelism, storage/network và replay throughput; sau đó diễn tập restore lại với tải và state đại diện production.

## 18. Tổng kết

Đánh giá tài nguyên trước triển khai bắt đầu từ yêu cầu nghiệp vụ và SLO, sau đó đo workload theo arrival rate, burst, payload, key distribution, fan-out, state growth và dependency quota. Dùng các mô hình sizing để ước lượng worker, parallelism, memory, network, storage và checkpoint; coi các con số đó là giả thuyết cần xác minh bằng benchmark.

Trong **DATAFLOW_PROGRAMMING**, throughput của toàn graph bị giới hạn bởi operator hoặc dependency yếu nhất. Queue hữu hạn và backpressure bảo vệ hệ thống khi tải vượt năng lực; checkpoint, source offset, sink semantics và state restore quyết định khả năng phục hồi. Một pipeline chỉ sẵn sàng go-live khi load, stress, soak, dependency degradation và restore test đều đáp ứng tiêu chí đã thống nhất, đồng thời dashboard, alert, runbook, quyền truy cập và rollback đã sẵn sàng.
