# Lập ngân sách thời gian và bộ nhớ cho từng giai đoạn

Một pipeline dataflow có thể đúng về logic nhưng vẫn không đáp ứng SLA nếu một giai đoạn giữ dữ liệu quá lâu, tạo queue tăng không giới hạn hoặc chiếm quá nhiều bộ nhớ. Để thiết kế và vận hành pipeline ổn định, cần lập ngân sách thời gian và bộ nhớ cho từng giai đoạn thay vì chỉ đặt một giới hạn chung cho toàn job.

Ngân sách thời gian cho biết mỗi stage được phép tiêu tốn bao nhiêu latency, queue wait, I/O và thời gian xử lý. Ngân sách bộ nhớ cho biết stage có thể giữ bao nhiêu record đang chờ, record đang xử lý, state dài hạn, buffer và dữ liệu tạm. Hai ngân sách liên quan chặt chẽ: tăng concurrency hoặc buffer có thể tăng throughput trong một khoảng, nhưng cũng làm tăng memory footprint và thời gian GC; giảm buffer quá mức có thể gây backpressure và giảm utilization.

Bài học thuộc chương **Hiệu năng** của module DATAFLOW_PROGRAMMING. Trọng tâm là phân rã SLA theo graph, xác định critical path và bottleneck, ước lượng queue/state/buffer, đặt giới hạn concurrency, và kiểm chứng ngân sách bằng metrics thực tế.

## 1. Ngân sách stage là gì?

Ngân sách stage là phần tài nguyên và thời gian tối đa được phân bổ cho một giai đoạn xử lý. Một stage có thể là source reader, filter/map, remote enrichment, aggregate, window, shuffle hoặc sink writer.

Một budget thực tế thường có:
- **Latency budget:** thời gian tối đa cho queue wait, xử lý, I/O và commit.
- **Throughput target:** số record hoặc byte cần xử lý mỗi giây.
- **Concurrency limit:** số task, request hoặc operation được phép chạy đồng thời.
- **Buffer budget:** số record/byte được phép chờ ở input/output queue.
- **State budget:** bộ nhớ cho aggregate, cache, window hoặc keyed state.
- **Transient memory budget:** bộ nhớ tạm cho serialization, batch, sort, compression và checkpoint.
- **Headroom:** phần dự phòng cho biến động tải, skew, GC và runtime overhead.

Budget cần gắn với một đơn vị rõ ràng: mỗi task, mỗi worker, mỗi stage, mỗi job hay toàn cluster. Con số 128 MB không có ý nghĩa nếu không biết đó là 128 MB cho một task hay cho toàn bộ job.

## 2. Bắt đầu từ SLA end-to-end

Trước khi phân bổ ngân sách, xác định mục tiêu của pipeline:
- Latency p50/p95/p99 hoặc deadline xử lý batch.
- Throughput trung bình và peak records/second.
- Thời gian backlog được phép tồn tại.
- Mức tăng trưởng dữ liệu dự kiến.
- Mục tiêu availability và recovery.
- Giới hạn CPU, heap, direct memory, disk và network.

Ví dụ, một dịch vụ xử lý order event đặt mục tiêu p95 từ lúc nhận event tới khi ghi kết quả dưới 450 ms. Mục tiêu này phải được đo tại cùng một điểm bắt đầu/kết thúc và cùng một population request. Nếu một nhánh xử lý song song, latency end-to-end không phải tổng thời gian của mọi nhánh; nó thường bị chi phối bởi nhánh chậm nhất cộng thời gian join.

Không lấy SLA trung bình để thay thế percentile. Một pipeline có average 100 ms vẫn có thể có p99 vài giây do queueing, hot key hoặc retry.

## 3. Phân rã latency theo stage

Latency của một stage nên được phân tách ít nhất thành:

| Thành phần | Ý nghĩa | Câu hỏi cần đo |
|---|---|---|
| Queue wait | Thời gian record chờ được xử lý | Queue có tăng và consumer có bị chậm không? |
| Scheduling wait | Thời gian chờ worker/thread/slot | Executor hoặc worker pool có bão hòa không? |
| Processing time | Thời gian CPU thực hiện operator | Hàm xử lý có nặng hoặc tạo object nhiều không? |
| I/O wait | Thời gian chờ network, disk hoặc service | Dependency bên ngoài có chậm không? |
| Exchange/serialization | Thời gian encode, truyền và decode | Có shuffle hoặc payload quá lớn không? |
| Commit/flush | Thời gian sink xác nhận ghi | Sink có throttling hoặc batch quá nhỏ không? |

Với một stage tuần tự, có thể lập ngân sách gần đúng:

~~~text
stage latency = queue wait
              + scheduling wait
              + processing time
              + I/O/exchange time
              + commit/flush time
~~~

Không phải stage nào cũng có đủ mọi thành phần. Một Map thuần CPU có thể gần như không có I/O; một sink chủ yếu chờ commit. Hãy đo các thành phần phù hợp với operator.

## 4. Latency của graph có nhánh song song

Với các nhánh chạy độc lập, thời gian chờ điểm hợp nhất thường phụ thuộc nhánh hoàn tất cuối cùng. Nếu hai nhánh A và B được khởi chạy cùng lúc:

~~~text
fan-in latency ~= max(latency(A), latency(B)) + combine latency
~~~

Với các stage tuần tự nối tiếp, latency gần bằng tổng thời gian các stage trên đường đi đó. Với graph phức tạp, critical path là đường có tổng latency lớn nhất qua graph. Không cộng latency của mọi node trong graph nếu có các nhánh song song.

~~~mermaid
flowchart TD
    S["Source: 40 ms"] --> V["Validate: 30 ms"]
    V --> C["Customer lookup: 100 ms"]
    V --> P["Product lookup: 140 ms"]
    C --> J["Join: 15 ms"]
    P --> J
    J --> A["Aggregate: 70 ms"]
    A --> K["Sink: 60 ms"]
~~~

Trong ví dụ, hai lookup chạy song song. Đường qua Product lookup dài hơn Customer lookup, vì vậy lookup sản phẩm quyết định thời gian chờ tại Join. Cộng hai lookup lại sẽ ước lượng sai latency của graph.

Percentile của tổng hoặc maximum cũng không luôn bằng phép cộng percentile của từng stage. Tổng p95 của các stage là một cách lập kế hoạch bảo thủ trong một số trường hợp, nhưng không bảo đảm end-to-end p95 nếu phân phối và tương quan latency khác nhau. Cuối cùng phải đo trực tiếp latency end-to-end.

## 5. Phân bổ latency budget

Để phân bổ SLA, hãy:
1. Xác định critical path của graph.
2. Đặt ngân sách cho từng stage trên critical path.
3. Đặt ngân sách riêng cho queueing, I/O và runtime overhead.
4. Dành headroom cho tail latency và biến động tải.
5. Đặt timeout/deadline cho dependency bên ngoài.
6. Kiểm tra các nhánh song song và thời gian chờ fan-in.
7. Đo lại end-to-end dưới tải đại diện.

Ví dụ phân bổ mục tiêu p95 450 ms:

| Thành phần trên critical path | Budget tham khảo |
|---|---:|
| Source poll/ingest | 40 ms |
| Validate + normalize | 30 ms |
| Fan-out lookup (nhánh chậm hơn) | 140 ms |
| Join/combine | 15 ms |
| Aggregate | 70 ms |
| Sink write/commit | 60 ms |
| Runtime/network overhead | 40 ms |
| Tổng kế hoạch | 395 ms |
| Headroom còn lại | 55 ms |

Đây là ví dụ lập kế hoạch, không phải cam kết percentile toán học. Nếu source poll thường xuyên vượt 40 ms hoặc lookup p95 vượt 140 ms, stage đó đã dùng hết budget và cần điều tra trước khi tối ưu các stage khác.

## 6. Deadline và timeout cần truyền xuyên pipeline

Mỗi stage không nên tự đặt timeout độc lập mà bỏ qua deadline của request tổng thể. Nếu request còn 80 ms trước deadline, gọi dependency mới với timeout 500 ms sẽ khiến pipeline không thể đáp ứng SLA.

Một cách làm là truyền deadline hoặc remaining budget xuống các stage:
- Tạo deadline ở ingress.
- Trước mỗi lời gọi I/O, tính thời gian còn lại.
- Đặt timeout không vượt quá remaining budget.
- Dành thời gian cho bước combine và sink commit.
- Khi deadline hết, hủy công việc có thể hủy và ghi nhận trạng thái timeout.

Timeout ở client và timeout ở orchestration có vai trò khác nhau. Orchestration timeout giúp request kết thúc đúng hạn; client timeout giúp resource I/O thực sự dừng hoặc được giải phóng. Không giả định timeout một CompletableFuture sẽ tự ngắt socket hoặc query bên dưới.

## 7. Throughput budget và bottleneck stage

Latency budget không đủ để bảo đảm pipeline theo kịp input. Mỗi stage cần một throughput capacity lớn hơn hoặc bằng tốc độ dữ liệu mà stage phải xử lý.

Với pipeline tuần tự không thay đổi cardinality, throughput tối đa bị giới hạn bởi stage có capacity thấp nhất. Nếu operator nhân bản hoặc lọc record, cần tính cả amplification/selectivity:

~~~text
stage input rate = source rate x product of upstream amplification factors
stage utilization = arrival rate / service capacity
~~~

Nếu utilization tiến sát 100%, queueing delay thường tăng mạnh khi tải dao động. Nên giữ headroom để xử lý burst và thời gian service không ổn định. Capacity cần được đo bằng benchmark dưới workload tương tự production, không chỉ suy ra từ một phép tính CPU lý tưởng.

Với một stage có c worker và thời gian xử lý trung bình s giây mỗi record, capacity lý tưởng xấp xỉ c/s records/second. Công thức này bỏ qua I/O, contention, batching, retry, serialization và skew; dùng nó làm ước lượng ban đầu, sau đó xác minh bằng metrics.

## 8. Queueing và định luật Little

Định luật Little liên hệ số phần tử trong hệ thống, tốc độ đến và thời gian lưu lại:

\[L = \lambda W\]

Trong đó:
- L là số phần tử trung bình đang ở trong hệ thống hoặc queue theo phạm vi đo.
- λ là arrival rate trung bình (record/second).
- W là thời gian trung bình một phần tử ở trong phạm vi đó (second).

Ví dụ, một queue nhận 20.000 record/second và record chờ trung bình 0,05 giây. Backlog trung bình xấp xỉ 1.000 record. Nếu mỗi record chiếm 2 KB retained memory, payload của queue khoảng 2 MB, chưa tính overhead của queue và object.

Little's Law mô tả quan hệ trung bình trong hệ thống ổn định. Nó không dự đoán trực tiếp peak backlog trong burst hoặc hệ thống đang mất ổn định. Nếu arrival rate liên tục cao hơn service capacity, queue sẽ tiếp tục tăng và không có kích thước buffer hữu hạn nào giải quyết được vấn đề lâu dài.

## 9. Buffer budget theo stage

Buffer hấp thụ chênh lệch tốc độ ngắn hạn giữa producer và consumer. Buffer quá nhỏ có thể làm producer bị chặn thường xuyên; buffer quá lớn có thể giữ nhiều object, tăng GC và làm latency tăng vì record nằm chờ lâu.

Ước lượng payload memory của một buffer:

~~~text
buffer bytes ~= capacity (records) x average retained bytes per record
~~~

Với nhiều partition/task:

~~~text
stage buffer bytes ~= tasks x buffers per task
                  x capacity per buffer
                  x average retained bytes per record
~~~

Phải phân biệt serialized size với retained size. Một JSON record 1 KB khi parse thành nhiều Java object có thể chiếm nhiều KB heap do object header, reference, collection và alignment. Dùng heap profiler hoặc đo retained size để ước lượng.

Đặt giới hạn buffer bằng cả record count và byte size khi record có kích thước biến động lớn. Giới hạn chỉ theo số lượng có thể không bảo vệ được memory nếu một vài record rất lớn.

## 10. Phân biệt các loại memory trong pipeline

Không nên gộp mọi memory thành một con số heap duy nhất. Một pipeline thường dùng:

| Loại memory | Ví dụ | Vòng đời |
|---|---|---|
| Input/output buffer | Queue giữa source và operator | Tồn tại khi record đang chờ downstream |
| In-flight data | Record đang được xử lý, request đang chờ | Tồn tại trong thời gian task/request chưa hoàn tất |
| Operator state | Aggregate map, window state, dedup state | Có thể tồn tại lâu qua nhiều record |
| Cache | Lookup table, metadata cache | Theo TTL/eviction hoặc vòng đời job |
| Transient allocation | Object tạm, serialization, sort buffer | Ngắn hạn nhưng có thể tạo allocation rate cao |
| Checkpoint/snapshot | Bản sao state hoặc buffer đang snapshot | Tăng đột biến trong lúc checkpoint |
| Runtime overhead | Queue node, task metadata, framework object | Theo số task, partition và operator |

Heap memory chỉ là một phần. Direct buffer, native memory, thread stack, memory của client library và container overhead cũng cần nằm trong capacity plan. Một job có heap thấp vẫn có thể bị container OOM do direct/native memory.

## 11. Ngân sách state cho operator stateful

Aggregate, join, deduplication, window và cache thường giữ state lâu hơn vòng đời một record. Ước lượng state cần dựa trên số key/window đang active và retained size trung bình của mỗi entry.

~~~text
state bytes ~= active keys x retained bytes per key
~~~

Với windowed aggregation:

~~~text
active state ~= active keys x active windows per key
              x retained bytes per key-window
~~~

Ví dụ 50.000 customer key đang hoạt động, trung bình mỗi key giữ 3 window và mỗi key-window giữ 256 byte state: payload state ước lượng khoảng 38,4 MB, chưa tính map/table overhead, object headers và checkpoint copy.

Cần đặt policy cho state:
- TTL hoặc expiration khi nghiệp vụ cho phép.
- Window retention và allowed lateness.
- Deduplication retention theo idempotency horizon.
- Cache size/eviction policy.
- Maximum keys hoặc maximum state bytes.
- Snapshot/checkpoint overhead.

Không đặt TTL tùy tiện chỉ để giảm memory. Nếu TTL ngắn hơn thời gian dữ liệu có thể đến trễ hoặc thời gian retry, pipeline có thể cho kết quả sai. State budget phải đi cùng semantics dữ liệu.

## 12. Memory amplification do object và serialization

Payload size không bằng heap retained size. Khi record được parse, enrich và copy qua nhiều operator, một giá trị logic có thể tồn tại đồng thời dưới nhiều representation:
- Byte array gốc từ network.
- Object đã deserialize.
- Map/list chứa field.
- Object được enrich thêm metadata.
- Buffer giữ reference tới object.
- Serialized output batch.

Điều này tạo memory amplification. Nếu cùng một record được giữ bởi nhiều queue hoặc operator state, memory có thể tăng theo số bản sao và số reference giữ lại.

Để giảm amplification:
- Tránh copy toàn bộ payload khi chỉ cần thêm vài field.
- Dùng schema/record representation gọn.
- Chỉ giữ cột cần thiết qua projection.
- Giải phóng reference sau khi xử lý xong.
- Giới hạn queue và batch size.
- Đo retained heap, allocation rate và object count bằng profiler.
- Kiểm tra direct/off-heap buffer có được release đúng lifecycle không.

Không tối ưu bằng cách tái sử dụng mutable object nếu các stage chạy đồng thời hoặc object còn được downstream giữ. Reuse sai cách có thể tạo data race và corruption khó chẩn đoán.

## 13. Concurrency cũng là một biến số memory

Tăng số task hoặc request đồng thời có thể tăng throughput, nhưng mỗi operation đang chạy thường giữ input, context, callback, buffer và state tạm. Vì vậy concurrency làm tăng memory gần tuyến tính trong nhiều workload, đôi khi tăng nhanh hơn nếu mỗi task tạo batch hoặc fan-out.

~~~text
in-flight memory ~= concurrent operations x average retained bytes per operation
~~~

Ví dụ 200 request enrichment đồng thời, mỗi request giữ trung bình 96 KB giữa lúc chờ phản hồi, tạo khoảng 18,75 MB in-flight memory. Con số này chưa tính connection pool, TLS buffer, response object và retry state.

Đặt concurrency limit ở nhiều tầng:
- Số task/partition active mỗi worker.
- Số request đồng thời tới từng dependency.
- Số batch đang được build hoặc flush.
- Số record đang xử lý trong mỗi operator.
- Số checkpoint/snapshot operation đồng thời.

Concurrency limit nên phản ánh capacity của downstream. Nếu tăng số request lên 10 lần trong khi service đích không tăng capacity, hệ thống có thể chỉ chuyển queue từ pipeline sang service đích và làm tăng timeout.

## 14. Lập ngân sách bộ nhớ từ task lên worker và job

Phân bổ theo cấp độ giúp phát hiện overcommit:
1. Per operation: memory giữ cho một request/record đang xử lý.
2. Per task: input/output buffers, state và transient memory của task.
3. Per worker: tổng memory của các task đồng thời cộng runtime, thread stack và client pools.
4. Per job: tổng worker memory, coordinator/job manager và shared resources.
5. Per container/host: heap, direct/native memory, process overhead và các tiến trình khác.

~~~mermaid
flowchart TD
    O["Per-operation memory"] --> T["Per-task buffers + state + transient"]
    T --> W["Worker: concurrent tasks + runtime"]
    W --> J["Job: all workers + coordinator"]
    J --> H["Container/host capacity + headroom"]
~~~

Nếu mỗi worker được phép dùng 2 GB cho job, không thể phân bổ toàn bộ 2 GB cho operator state. Cần trừ runtime overhead, thread stacks, network buffers, client pools, checkpoint memory và headroom trước khi xác định budget cho các stage.

Đối với container, tổng memory limit phải tính cả heap và memory ngoài heap. JVM heap tối đa bằng container limit có thể dẫn tới OOM kill trước khi JVM báo Java heap space.

## 15. Ví dụ ước lượng memory cho một worker

Giả sử worker chạy 8 task của pipeline order. Kích thước record retained đã đo qua profiler là trung bình 1,5 KB. Ước lượng bảo thủ:

| Thành phần | Giả định | Memory ước lượng |
|---|---|---:|
Giả sử worker chạy 8 task của pipeline order. Kích thước record retained đã đo qua profiler là trung bình 1,5 KiB. Ước lượng bảo thủ, dùng đơn vị nhị phân MiB:

| Thành phần | Giả định | Memory ước lượng |
|---|---|---:|
| Source buffer | 8 task × 256 record × 1,5 KiB | 3,00 MiB |
| Transform buffers | 8 task × 2 buffer × 128 record × 1,5 KiB | 3,00 MiB |
| Enrichment in-flight | 64 request × 48 KiB | 3,00 MiB |
| Aggregate state | 30.000 key × 256 B | 7,32 MiB |
| Sink batch | 8 task × 128 record × 1,5 KiB | 1,50 MiB |
| Serialization/checkpoint transient | Ước lượng đo ban đầu | 4,00 MiB |
| Subtotal |  | 21,82 MiB |
| Headroom 30% |  | 6,55 MiB |
| Budget kế hoạch |  | khoảng 28,4 MiB |

Đây chỉ là ví dụ cho phần memory do pipeline giữ trực tiếp, không phải sizing đầy đủ cho JVM/container. Trong thực tế, aggregate state có overhead của hash table; object size có thể thay đổi theo JVM; checkpoint có thể tạo peak lớn hơn; và nhiều task có thể đạt peak cùng lúc. Hãy đo peak retained heap, direct memory và container RSS dưới tải đại diện rồi điều chỉnh.

## 16. Bounded queue và backpressure

Queue hữu hạn biến overload thành tín hiệu có thể kiểm soát. Khi queue đầy, producer có thể bị block, giảm demand, trả lỗi, drop theo policy hoặc ghi ra storage tạm. Mỗi lựa chọn có semantics khác nhau.

Không nên dùng unbounded queue cho một pipeline có arrival rate có thể vượt service rate. Nếu producer nhanh hơn consumer trong thời gian dài, backlog và memory sẽ tăng không giới hạn.

Với Flow/Reactive Streams, downstream dùng request(n) để thể hiện demand. Một implementation có thể chuyển demand ngược upstream và hạn chế số record đang được phát. Với queue-based runtime, cần giới hạn capacity và xác định hành vi khi đầy.

Backpressure không làm biến mất workload. Nó điều tiết tốc độ hoặc đẩy áp lực về source. Nếu source không thể giảm tốc, cần durable buffer, admission control, load shedding hoặc tăng capacity theo kế hoạch.

## 17. Batching: cân bằng throughput, latency và memory

Batch lớn thường giảm chi phí gọi I/O, serialization và commit trên mỗi record. Nhưng batch lớn giữ nhiều dữ liệu hơn, tăng latency chờ đủ batch và làm peak memory tăng.

| Batch size | Tác động thường gặp | Rủi ro |
|---|---|---|
| Nhỏ | Latency thấp, flush thường xuyên | Overhead I/O/commit cao |
| Vừa | Cân bằng throughput và latency | Cần tune theo record size |
| Lớn | Throughput tốt trong workload phù hợp | Memory peak, timeout và retry cost cao |

Nên giới hạn batch theo cả số record, tổng byte và thời gian chờ. Flush khi đạt một trong các ngưỡng, chẳng hạn maxRecords, maxBytes hoặc maxWait. Điều này tránh batch nhỏ mãi không đủ count khi traffic thấp và tránh batch quá lớn khi record size tăng.

## 18. Spill-to-disk và giới hạn của nó

Spill cho phép một số operator chuyển dữ liệu tạm từ memory xuống disk khi vượt ngưỡng. Nó hữu ích với sort, hash aggregation hoặc shuffle lớn, nhưng không phải tài nguyên miễn phí.

Spill có thể gây:
- Tăng disk I/O và latency.
- Tăng serialization/deserialization.
- Cạnh tranh disk bandwidth với checkpoint hoặc sink.
- Tạo file tạm cần cleanup sau success/failure.
- Làm tail latency tăng mạnh khi disk chậm.

Đặt memory threshold, disk quota và cleanup policy rõ ràng. Nếu spill thường xuyên, hãy kiểm tra partition size, skew, cardinality, batch size và memory allocation. Tăng disk quota chỉ trì hoãn vấn đề nếu workload vượt capacity lâu dài.

## 19. Garbage collection và allocation rate

Pipeline tạo nhiều object ngắn hạn có thể tốn thời gian GC dù live set không lớn. Theo dõi:
- Allocation bytes/second.
- GC pause count và duration.
- Old-generation occupancy sau GC.
- Promotion rate và humongous allocation nếu JVM collector cung cấp.
- Heap retained theo stage/task.
- Direct buffer pool và native memory.

Nếu GC pause chiếm phần đáng kể latency, kiểm tra object churn, batch copies, boxing, collection growth và payload parsing. Nếu old-gen tăng liên tục, có thể state/cache/queue giữ reference lâu hoặc có memory leak.

Không đổi collector hoặc tăng heap trước khi đo. Heap lớn hơn có thể giảm tần suất GC nhưng tăng thời gian pause và làm che giấu leak. Tối ưu allocation và giới hạn state thường giải quyết nguyên nhân gốc tốt hơn.

## 20. Checkpoint và peak memory

Checkpoint có thể tạo peak memory khi runtime snapshot state, copy buffer hoặc serialize state trong lúc pipeline vẫn xử lý dữ liệu. Peak không nhất thiết xuất hiện cùng thời điểm với steady-state memory.

Khi lập budget, đo riêng:
- Steady-state heap/direct memory.
- Peak trong checkpoint/snapshot.
- Memory khi restore/recovery.
- Memory khi scale up/down hoặc rebalance partition.
- Buffer tạm trong shuffle và sink flush.

Checkpoint quá thường xuyên có thể tăng CPU, I/O và transient memory. Checkpoint quá thưa làm tăng recovery time và lượng dữ liệu phải replay. Chọn interval theo recovery objective, state size và khả năng của storage.

Với state backend ngoài heap hoặc remote, đừng bỏ qua network buffer, native memory và client-side cache. Số byte state logic không bằng footprint thật trên worker.

## 21. Mẫu ngân sách cho từng stage

Với mỗi stage, ghi một dòng budget có cả giới hạn và cách đo. Ví dụ:

| Stage | Input rate | Latency budget | Concurrency | Buffer/state budget | Metric kiểm chứng |
|---|---:|---:|---:|---:|---|
| Source | 40.000 rec/s | 40 ms | 8 reader task | 256 record/task | source lag, read latency |
| Validate/normalize | 40.000 rec/s | 30 ms | 8 task | 128 input + 128 output/task | processing p95, allocation rate |
| Enrichment | 40.000 req/s tối đa | 140 ms critical branch | 64 request/worker | 48 KB/request | in-flight count, remote latency, timeout |
| Aggregate | theo key sau enrichment | 70 ms | 8 task | 30.000 key/worker theo ví dụ | state bytes, update latency, skew |
| Sink | theo output rate | 60 ms | 8 writer task | 128 record/batch | commit p95, retry, buffer bytes |

Đây là budget minh họa cho một workload cụ thể, không phải cấu hình mặc định. Nếu enrichment fan-out hai request cho mỗi record, request rate thực tế có thể cao gấp đôi source rate. Nếu Filter loại bỏ 90% record, downstream rate có thể thấp hơn. Hãy tính amplification/selectivity qua từng edge.

Mỗi budget nên ghi thêm owner, alert threshold và hành động khi vượt ngưỡng. Ví dụ, nếu sink commit p95 vượt 60 ms trong 5 phút, giảm admission rate hoặc điều tra quota trước khi tăng buffer.

## 22. Ví dụ Java: ước lượng buffer và state theo task

Đoạn Java 17 sau tính upper-bound đơn giản cho input/output buffer, state và in-flight memory của một stage. Kích thước record phải là retained bytes đã đo, không phải kích thước JSON trên wire.

~~~java
public record StageMemoryBudget(
        int tasks,
        int inputBufferRecords,
        int outputBufferRecords,
        long retainedBytesPerRecord,
        long stateBytesPerTask,
        long inFlightBytesPerTask
) {
    public long estimateBytes() {
        long bufferedRecords = Math.addExact(
                inputBufferRecords, outputBufferRecords);
        long bufferBytesPerTask = Math.multiplyExact(
                bufferedRecords, retainedBytesPerRecord);
        long perTaskBytes = Math.addExact(
                bufferBytesPerTask,
                Math.addExact(stateBytesPerTask, inFlightBytesPerTask));
        return Math.multiplyExact(tasks, perTaskBytes);
    }

    public static void main(String[] args) {
        StageMemoryBudget budget = new StageMemoryBudget(
                8, 128, 128, 1536, 256 * 1024, 96 * 1024);

        long bytes = budget.estimateBytes();
        double mebibytes = bytes / (1024.0 * 1024.0);
        System.out.printf("Estimated stage memory: %.2f MiB%n", mebibytes);
    }
}
~~~

Lưu thành **StageMemoryBudget.java**, biên dịch bằng **javac StageMemoryBudget.java** và chạy bằng **java StageMemoryBudget** với Java 17 trở lên. Công thức coi tất cả buffer đã đầy đồng thời nên có tính bảo thủ; nó chưa cộng framework overhead, hash table overhead, checkpoint copy, thread stack, direct/native memory và headroom.

Trong production, có thể mở rộng model bằng queue count, batch bytes, retained size theo percentile và state peak. Nếu record size có phân phối lệch, dùng p95/p99 retained size hoặc phân nhóm theo schema thay vì chỉ dùng average.

## 23. Benchmark để hiệu chỉnh budget

Budget ban đầu là giả thuyết. Cần đo dưới workload đại diện:
1. Dùng input snapshot hoặc generator có phân phối key và record size gần production.
2. Đo baseline khi tải thấp để biết service time và allocation nền.
3. Tăng arrival rate theo từng bước để xác định điểm queue bắt đầu tăng liên tục.
4. Thử burst ngắn để đo peak buffer và khả năng hồi phục.
5. Thử skew/hot key để đo task max và state distribution.
6. Thử dependency chậm hoặc sink throttling để quan sát backpressure.
7. Thử checkpoint, restart và restore để đo peak memory/recovery time.
8. Đo end-to-end p50/p95/p99 cùng metrics từng stage.

Không chỉ benchmark throughput tối đa. Một pipeline đạt throughput cao trong 30 giây nhưng backlog tăng không ngừng không phải là cấu hình ổn định. Cần chạy đủ lâu để state, cache, GC và queue đạt trạng thái đại diện.

## 24. Alert khi vượt budget

Alert nên phản ánh một giới hạn có ý nghĩa vận hành, không chỉ báo mọi metric tăng.

| Budget | Điều kiện cảnh báo gợi ý | Hành động ban đầu |
|---|---|---|
| Stage latency | p95 vượt budget liên tục | Xác định queue, processing, I/O hay commit là thành phần tăng |
| Queue capacity | Occupancy cao và tiếp tục tăng | Kiểm tra consumer rate, downstream bottleneck và admission control |
| Memory | Retained/working set tiến sát limit | Giảm concurrency/buffer, tìm state growth hoặc leak |
| State | Key count/bytes tăng ngoài dự báo | Kiểm tra TTL, cardinality, hot key và window retention |
| GC | Pause hoặc allocation vượt SLO | Profile allocation và retained references |
| Spill | Spill bytes hoặc spill time tăng mạnh | Kiểm tra partition size, skew và memory allocation |
| Sink | Commit p95 hoặc retry tăng | Kiểm tra quota, batch size và idempotency |

Ngưỡng alert cần hiệu chỉnh theo workload. Một queue occupancy 80% trong vài giây có thể là burst bình thường; occupancy cao kéo dài cùng queue growth và latency tăng mới cho thấy capacity issue.

## 25. Checklist lập ngân sách

- SLA end-to-end có p50/p95/p99 và điểm đo rõ ràng chưa?
- Critical path và nhánh song song đã được xác định chưa?
- Latency từng stage đã tách queue, scheduling, processing, I/O và commit chưa?
- Throughput target đã tính amplification/selectivity chưa?
- Bottleneck stage còn đủ headroom khi peak load không?
- Queue có giới hạn theo record count và byte size không?
- Retained record size đã được đo thay vì dùng wire size chưa?
- Buffer, in-flight work, state, cache và transient allocation đã được tính chưa?
- Concurrency có giới hạn theo capacity của dependency và sink không?
- State có TTL/window retention phù hợp semantics không?
- Direct/native memory, thread stack và checkpoint peak đã được tính chưa?
- Có headroom cho skew, burst, GC và recovery không?
- Benchmark có đo steady-state, peak, tail latency và queue stability không?
- Alert có gắn với budget và hành động cụ thể không?

### Ghi nhớ

**Lập ngân sách thời gian và bộ nhớ là cách biến SLA thành giới hạn cụ thể cho từng stage.** Latency cần được phân rã theo critical path; throughput bị giới hạn bởi stage có capacity thấp; queue và in-flight memory tăng theo arrival rate, thời gian chờ, concurrency và retained size; state/checkpoint tạo thêm footprint dài hạn và peak. Dùng buffer hữu hạn, concurrency limit, backpressure và headroom để giữ pipeline ổn định, rồi hiệu chỉnh bằng benchmark và metrics thực tế.
