# Mâu thuẫn giữa hợp nhất, backpressure và khả năng khôi phục

## 1. Vì sao ba mục tiêu này thường xung đột?

Khi tối ưu một graph Dataflow, ta thường muốn ba điều cùng lúc:

- **Hợp nhất operator (operator fusion):** chạy nhiều operator gần nhau trong cùng task hoặc cùng execution chain để giảm chi phí gọi hàm, serialize, truyền message và scheduling.
- **Backpressure có kiểm soát:** khi downstream xử lý chậm, upstream giảm tốc theo demand hoặc capacity, không làm queue và bộ nhớ tăng vô hạn.
- **Khả năng khôi phục (recoverability):** khi worker, node hoặc dependency lỗi, hệ thống có thể khôi phục state, replay input và tiếp tục đúng hợp đồng trong thời gian chấp nhận được.

Ba mục tiêu liên quan trực tiếp đến cách chia graph thành task, thread, queue, network edge và checkpoint boundary. Hợp nhất nhiều operator thường giảm overhead và latency, nhưng làm chúng chia sẻ tài nguyên, lịch chạy và failure domain. Tách operator tạo thêm buffer và ranh giới điều phối, có thể cô lập tải và lỗi, nhưng tăng chi phí truyền dữ liệu, lưu state đang chờ và phục hồi các stage liên quan.

Không có một mức fusion tối ưu cho mọi graph. Một pipeline CPU-bound, stateless có thể hưởng lợi lớn từ fusion. Một pipeline có API chậm, state lớn, nhiều key skew hoặc yêu cầu phục hồi từng stage có thể cần các boundary rõ ràng. Nếu fusion quá mạnh, một operator chậm có thể giữ cả chain. Nếu tách quá nhiều, hệ thống có thể trả giá bằng network, serialization, queue và checkpoint lớn.

Bài này thuộc chương **Tối ưu đồ thị** của module **DATAFLOW_PROGRAMMING**. Ta sẽ xem fusion thay đổi execution graph như thế nào, backpressure đi qua các boundary ra sao, checkpoint/recovery bị ảnh hưởng thế nào, và cách chọn ranh giới dựa trên số đo thay vì chỉ dựa vào throughput trung bình.

Sau bài học, bạn có thể:

1. Phân biệt logical graph, physical graph, operator chaining và task boundary.
2. Giải thích lợi ích và rủi ro của fusion với operator stateless và stateful.
3. Mô tả cách queue hữu hạn truyền backpressure và cách queue lớn làm tăng recovery cost.
4. Phân tích ảnh hưởng của fusion đến checkpoint barrier, in-flight data và restart scope.
5. Chọn điểm tách graph để cô lập I/O chậm, state lớn, shuffle hoặc failure domain.
6. Đánh giá trade-off giữa latency, throughput, memory, checkpoint size và RTO.
7. Thiết kế thử nghiệm A/B cho fused và unfused execution plan.
8. Đưa ra quyết định tối ưu có căn cứ từ metric, failure drill và workload thực.

## 2. Logical graph và physical execution graph

Logical graph biểu diễn phép tính nghiệp vụ: source, map, filter, join, aggregate và sink. Physical execution graph mô tả runtime thực thi phép tính đó bằng task, worker, thread, network channel, queue và state backend.

Ví dụ logical graph:

```mermaid
flowchart LR
    S[Source] --> P[Parse]
    P --> V[Validate]
    V --> E[Enrich]
    E --> A[Aggregate]
    A --> K[Sink]
```

Runtime có thể hợp nhất một số node thành chain:

```mermaid
flowchart LR
    S[Source] --> C["Task chain<br/>Parse → Validate"]
    C --> E["Enrichment task"]
    E --> A["Aggregate task"]
    A --> K[Sink]
```

Trong sơ đồ này, Parse và Validate có thể chạy trong cùng task. Enrich và Aggregate có thể ở task riêng do khác đặc tính I/O, state hoặc parallelism. Đây chỉ là một physical plan minh họa; cách engine tạo task và network edge khác nhau.

### 2.1. Operator fusion là gì?

Fusion kết hợp nhiều operator liên tiếp thành một đơn vị thực thi. Trong operator chaining, output của operator trước có thể được chuyển trực tiếp sang operator kế tiếp bằng lời gọi nội bộ hoặc cơ chế runtime nhẹ, thay vì serialize và gửi qua network channel.

Fusion thường giảm:

- Chi phí serialize/deserialize giữa operator.
- Network hop và context switch.
- Queue/buffer trung gian.
- Scheduling và bookkeeping cho từng operator riêng.
- Độ trễ do chờ dispatch ở boundary.

Fusion không nhất thiết có nghĩa mọi operator chạy trên một thread duy nhất trong mọi runtime. Một số hệ thống dùng pipeline execution, vectorized operator hoặc code generation; cần hiểu semantics của engine đang sử dụng.

### 2.2. Những boundary thường tồn tại

Một physical graph có thể có nhiều loại boundary:

| Boundary | Chức năng | Chi phí/đánh đổi |
|---|---|---|
| Function/operator boundary trong cùng task | Tổ chức logic và state | Có thể rất thấp nếu fused |
| Thread/async boundary | Tách lịch chạy và chờ I/O | Queue, synchronization và context switch |
| Task boundary | Tách scheduling, parallelism hoặc failure scope | Serialization, buffer và task management |
| Network/shuffle boundary | Trao đổi giữa worker/partition | Network, serialization, retry và buffering |
| Checkpoint boundary | Tạo recovery point nhất quán | Barrier, snapshot, storage và commit |
| Durable queue/log boundary | Lưu message để replay độc lập | Storage I/O, retention và delivery semantics |

Một boundary có thể đồng thời là network edge, queue và checkpoint channel, nhưng không phải runtime nào cũng dùng cùng một cấu trúc. Không nên giả định cứ tách operator là có durable recovery point.

## 3. Lợi ích và chi phí của fusion

Fusion phù hợp khi các operator liên tiếp có workload tương thích và việc tách chúng không tạo thêm giá trị đáng kể.

### 3.1. Lợi ích

**Giảm latency:** record có thể đi qua nhiều phép biến đổi mà không cần chờ network hoặc queue trung gian.

**Tăng throughput:** giảm overhead trên mỗi record giúp CPU dành nhiều thời gian hơn cho phép tính thực tế.

**Giảm memory footprint:** ít queue và bản sao record hơn; giảm buffer trung gian.

**Giảm serialization:** object hoặc vector dữ liệu có thể được dùng trực tiếp trong cùng execution context.

**Đơn giản hóa đường dữ liệu:** ít channel và ít thành phần runtime phải quản lý.

### 3.2. Chi phí và rủi ro

**Tài nguyên bị chia sẻ:** các operator trong chain tranh CPU, heap, thread và thời gian scheduling.

**Backpressure lan trong chain:** operator phía sau chậm có thể khiến operator phía trước dừng ngay trong cùng task.

**Khó cô lập lỗi:** exception, memory pressure hoặc blocking call có thể ảnh hưởng cả chain tùy runtime.

**Khó scale độc lập:** một operator cần nhiều CPU nhưng operator khác cần nhiều I/O có thể bị buộc chạy cùng parallelism.

**Khó quan sát bottleneck:** metric chỉ ở cấp task/chain có thể che mất operator cụ thể đang chậm.

**Restart scope có thể lớn hơn:** khi task chứa nhiều operator lỗi, runtime có thể phải khởi động lại cả chain và restore state của nhiều operator trong cùng task.

### 3.3. Fusion không tự làm giảm chi phí state

Nếu chain chứa nhiều operator stateful, tổng state vẫn phải được snapshot và restore. Fusion có thể giảm channel state giữa các operator, nhưng không xóa keyed state, timer, window state hay metadata của chúng.

Một chain có ít network edge nhưng state lớn vẫn có thể mất nhiều thời gian khôi phục. Cần đo state theo operator và key group, không chỉ nhìn số task.

## 4. Backpressure qua fused và unfused graph

Backpressure là cơ chế truyền tín hiệu rằng downstream không đủ capacity để nhận thêm dữ liệu. Nó giúp giới hạn lượng công việc đang chờ và bảo vệ bộ nhớ.

Giả sử upstream phát với tốc độ \(\lambda\) record/giây, downstream xử lý với tốc độ \(\mu\). Nếu \(\lambda>\mu\), backlog tăng gần theo:

\[
\Delta Q \approx (\lambda-\mu)\times \Delta t
\]

Nếu queue có capacity \(C\) và đang chứa \(Q_0\) record, thời gian gần đúng đến khi đầy là:

\[
T_{full}\approx\frac{C-Q_0}{\lambda-\mu}
\]

Công thức giả định tốc độ ổn định, không tính burst, batching, retry hoặc biến động service time. Nó giúp ước lượng thời gian buffer hấp thụ được một đợt lệch capacity.

### 4.1. Backpressure trong fused chain

```mermaid
flowchart LR
    S[Source] --> P["Fused task<br/>Parse → Validate → Enrich"]
    P --> K[Sink]
    K -. "Demand giảm" .-> P
    P -. "Đọc chậm lại" .-> S
```

Nếu các operator chạy nối tiếp trong cùng task, downstream chậm có thể khiến lời gọi xử lý bị block hoặc task không lấy thêm record từ source. Fusion giảm queue trung gian nên backlog ít tích tụ bên trong chain, nhưng một stage chậm có thể giữ cả chain và giảm khả năng tận dụng CPU của stage trước.

### 4.2. Backpressure qua boundary có buffer

```mermaid
flowchart LR
    S[Source] --> P[Parse]
    P --> Q["Bounded queue"]
    Q --> E[Enrich]
    E --> K[Sink]
    K -. "Backpressure" .-> E
    E -. "Queue fills" .-> Q
    Q -. "Producer blocks / demand falls" .-> P
```

Boundary cho phép producer và consumer tiến độc lập trong giới hạn buffer. Một đợt burst ngắn có thể được hấp thụ mà không block producer ngay. Khi queue đầy, backpressure phải truyền ngược về upstream theo cơ chế runtime.

Nếu queue không có giới hạn, hệ thống có thể tiếp tục nhận dữ liệu trong khi downstream không xử lý kịp, dẫn đến heap tăng, GC kéo dài, spill hoặc OOM. Queue lớn không loại bỏ backpressure; nó chỉ trì hoãn thời điểm áp lực xuất hiện và có thể làm RTO xấu hơn.

### 4.3. Buffer là bộ đệm thời gian, không phải capacity mới

Buffer hữu ích khi tải biến động ngắn hạn. Nó không giải quyết tình trạng \(\lambda>\mu\) kéo dài. Khi đó, queue sẽ đầy bất kể capacity ban đầu lớn đến đâu.

Cần phân biệt:

- Burst ngắn: buffer hấp thụ, downstream xử lý dần.
- Bottleneck kéo dài: giảm input rate, tăng capacity hoặc thay đổi thuật toán.
- Downstream treo: queue tăng đến giới hạn, sau đó phải block, reject, spill hoặc fail theo policy.
- Source không thể pause: cần durable queue, quota hoặc load shedding có hợp đồng rõ.

## 5. Boundary giúp cô lập tải và lỗi như thế nào?

Tách operator tạo một ranh giới nơi runtime có thể điều phối, quan sát hoặc phục hồi các stage độc lập hơn. Giá trị của boundary phụ thuộc runtime có hỗ trợ restart region, independent scaling, durable buffering và state ownership hay không.

### 5.1. Cô lập I/O chậm

Giả sử Parse là CPU-bound nhưng Enrich gọi API bên ngoài. Nếu fusion hai stage, thread xử lý có thể bị giữ khi chờ API. Tách Enrich thành async task hoặc worker riêng cho phép Parse tiếp tục đến khi buffer đầy, đồng thời Enrich có thể điều chỉnh concurrency theo giới hạn API.

Boundary phù hợp cần có:
- Queue hữu hạn.
- Giới hạn request in-flight.
- Timeout và retry budget.
- Metric queue age và dependency latency.
- Chính sách khi queue đầy.

### 5.2. Cô lập stage có resource profile khác nhau

Parse có thể cần CPU, Enrich cần network/I/O, Aggregate cần memory/state và Sink cần throughput commit. Một parallelism chung có thể gây overprovision stage này và underprovision stage khác.

Tách stage cho phép scale theo capacity riêng, nhưng làm tăng serialization và network cost. Chỉ tách khi bottleneck hoặc SLA thực sự khác nhau.

### 5.3. Cô lập failure domain

Nếu một stage thường gọi dịch vụ không ổn định, boundary có thể cho phép circuit breaker, retry hoặc dead-letter riêng. Nếu runtime hỗ trợ restart region, lỗi có thể chỉ restart một vùng của graph.

Tuy nhiên, boundary trong sơ đồ không tự đảm bảo fault isolation. Nếu stage dùng chung process, heap, state backend hoặc coordinator, lỗi nghiêm trọng vẫn có thể ảnh hưởng rộng. Phải xác minh restart semantics và failure domain thực tế của engine.

## 6. Fusion ảnh hưởng checkpoint và recovery ra sao?

Checkpoint lưu một trạng thái nhất quán của input position, operator state và output progress. Khi task lỗi, runtime khôi phục từ recovery point rồi replay input cần thiết.

Fusion thay đổi số channel và cách state được bố trí, nhưng không loại bỏ yêu cầu checkpoint nhất quán.

### 6.1. Fused chain

Với chain gồm Parse, Validate và Enrich:
- Runtime có thể snapshot state của các operator thuộc chain tại cùng task/checkpoint.
- Ít channel trung gian hơn có thể làm giảm in-flight data cần lưu.
- Nếu task lỗi, restart có thể bao gồm toàn chain.
- State của từng operator vẫn phải được nhận diện và restore đúng operator ID.
- Một stage chậm có thể làm checkpoint của chain hoàn tất muộn.

### 6.2. Unfused graph

Khi operator ở các task riêng:
- Barrier/checkpoint marker đi qua các channel theo protocol của runtime.
- Mỗi task snapshot state của operator thuộc task.
- Network edge có thể chứa in-flight data.
- Aligned checkpoint có thể chờ barrier từ input chậm.
- Unaligned checkpoint có thể lưu channel data để giảm thời gian alignment, đổi lại checkpoint lớn hơn.
- Runtime có thể hỗ trợ restart region, nhưng recovery scope tùy cách quản lý checkpoint và dependency.

Tách operator có thể giúp cô lập resource và restart region, nhưng nhiều channel và queue làm tăng metadata, snapshot hoặc replay bookkeeping.

### 6.3. Boundary không đồng nghĩa với independent checkpoint

Một queue trong memory giữa hai operator không phải recovery boundary bền vững. Khi process crash, queue đó có thể mất. Muốn replay độc lập qua boundary, cần durable log/queue hoặc checkpoint protocol ghi nhận cả channel state và vị trí đọc/ghi nhất quán.

Không nên tuyên bố một stage có thể phục hồi độc lập chỉ vì nó chạy ở task khác.

## 7. Aligned và unaligned checkpoint trong graph có backpressure

Checkpoint barrier cần đi qua graph để tạo consistent cut.

### 7.1. Aligned checkpoint

Trong mô hình aligned checkpoint, operator nhiều input thường đợi barrier đến từ các input liên quan trước khi hoàn tất snapshot. Nếu một input bị backpressure hoặc chậm, barrier có thể đến lệch thời điểm và operator phải chờ.

Hệ quả có thể gồm:
- Checkpoint duration tăng.
- Channel buffer phải giữ dữ liệu trong thời gian alignment.
- Một input chậm ảnh hưởng checkpoint của operator downstream.
- Checkpoint liên tục thất bại nếu alignment vượt timeout.

Fusion có thể giảm số network channel, nhưng không loại bỏ mọi điểm phải đồng bộ. Chain vẫn có thể bị ảnh hưởng bởi input chậm hoặc operator block.

### 7.2. Unaligned checkpoint

Unaligned checkpoint có thể đưa in-flight channel data vào snapshot thay vì chờ tất cả barrier căn chỉnh. Cách này hữu ích trong một số workload bị backpressure nặng, nhưng checkpoint size có thể tăng đáng kể.

Nếu boundary có queue lớn, lượng in-flight data được lưu có thể lớn. Vì vậy, queue capacity và checkpoint mode phải được thiết kế cùng nhau.

### 7.3. Chọn theo nguyên nhân bottleneck

| Dấu hiệu | Cần kiểm tra |
|---|---|
| Barrier alignment cao, channel buffer tăng | Input skew hoặc backpressure |
| Unaligned checkpoint rất lớn | In-flight queue/channel data lớn |
| Checkpoint duration cao nhưng state nhỏ | Barrier, network hoặc storage latency |
| Checkpoint size cao dù ít state | Channel data hoặc snapshot metadata |
| Chain checkpoint chậm | Operator trong chain block hoặc snapshot state tốn thời gian |

Unaligned checkpoint không chữa được sink treo, state backend quá chậm hoặc source không replay được. Nó chỉ thay đổi cách snapshot xử lý dữ liệu đang truyền.

## 8. Recovery scope và restart region

Khi lỗi xảy ra, runtime phải quyết định phần nào của graph cần restart.

### 8.1. Restart cả graph

Ưu điểm:
- Semantics đơn giản hơn.
- Dễ khôi phục consistent state từ một checkpoint chung.
- Giảm nguy cơ stage sống và stage chết dùng hai phiên bản state không tương thích.

Chi phí:
- Nhiều operator không bị lỗi cũng phải restart.
- Restore nhiều state và replay nhiều input.
- RTO tăng khi graph lớn.

### 8.2. Restart một region hoặc task

Ưu điểm:
- Giảm số operator phải restart nếu runtime hỗ trợ recovery cục bộ.
- Có thể giữ các stage độc lập đang khỏe.
- Giảm compute restore khi state được phân vùng rõ.

Chi phí và yêu cầu:
- Cần checkpoint/state ownership phù hợp.
- Boundary phải có semantics replay/ack chính xác.
- Upstream/downstream phải đồng bộ lại offset và output.
- Có thể cần buffer hoặc durable log trong lúc stage restart.
- Phải tránh duplicate/lost output khi stage chạy lại.

### 8.3. Fusion có thể mở rộng restart unit

Nếu nhiều operator bị chain vào cùng task, lỗi task có thể làm tất cả operator trong chain restart cùng nhau. Đây có thể là lựa chọn tốt nếu chúng stateless, rẻ và luôn cần cùng nhau. Nó kém hấp dẫn nếu một operator có state lớn hoặc dependency chậm, còn các operator khác cần tiếp tục phục vụ.

Đánh giá recovery scope theo **state bytes phải restore**, **input records phải replay**, **số operator bị restart** và **thời gian catch up**, không chỉ số process được khởi động lại.

## 9. State placement và operator identity

Stateful operator cần một identity ổn định để runtime ánh xạ state khi restore hoặc thay đổi physical plan.

### 9.1. State ownership

State có thể được phân phối theo key group, partition, shard hoặc task. Fusion không nên làm mất ranh giới logic của state owner. Nếu đổi parallelism hoặc topology, runtime cần biết state cũ được chia/gộp và chuyển đến owner mới ra sao.

### 9.2. Operator ID và topology evolution

Khi thay đổi fusion plan, thêm hoặc xóa operator, đổi chain hoặc thay parallelism:
- Giữ operator identity ổn định nếu semantics state vẫn tương thích.
- Dùng migration khi schema/state layout thay đổi.
- Xác định operator nào có thể restore từ checkpoint cũ.
- Kiểm tra rescale/repartition với key group.
- Kiểm tra timer và pending async operation.
- Không tái sử dụng ID cho operator có ý nghĩa state khác.

Một physical plan mới có thể tương thích với checkpoint cũ nếu runtime hỗ trợ và state mapping vẫn đúng. Không thể giả định mọi engine tự động chuyển state chỉ vì logical graph không đổi.

### 9.3. State lớn là lý do để cân nhắc boundary

Nếu Aggregate giữ state nhiều GB nhưng Parse/Filter stateless, fusion tất cả có thể khiến lỗi ở Parse làm task chứa state lớn phải restart. Tách stateful stage có thể giảm recovery scope nếu runtime hỗ trợ independent restore. Ngược lại, thêm network boundary và queue có thể làm checkpoint channel lớn hơn. Cần so sánh tổng chi phí.

## 10. Shuffle, repartition và giới hạn fusion

Một số phép toán buộc dữ liệu phải đổi partition, chẳng hạn group-by key, join phân tán hoặc sort toàn cục. Đây thường là ranh giới vật lý tự nhiên.

### 10.1. Vì sao shuffle là boundary đắt?

Shuffle có thể yêu cầu:
- Serialize record.
- Hash/partition theo key.
- Gửi qua network.
- Buffer ở producer và consumer.
- Spill xuống disk khi memory không đủ.
- Retry/replay khi worker hoặc network lỗi.

Fusion trước shuffle có thể giảm overhead của các phép map/filter. Fusion xuyên qua shuffle thường không thể thực hiện như một lời gọi nội bộ vì dữ liệu phải di chuyển giữa partition/worker.

### 10.2. Đặt fusion ở hai phía boundary

Một pattern phổ biến:

```mermaid
flowchart LR
    S[Source] --> C["Fused CPU chain<br/>Parse → Filter → Normalize"]
    C --> H["Shuffle / repartition<br/>key = accountId"]
    H --> A["Stateful chain<br/>Aggregate → Format"]
    A --> K[Sink]
```

Trước shuffle, hợp nhất các phép biến đổi stateless để giảm bytes gửi qua network. Sau shuffle, hợp nhất các phép nhỏ có cùng lifecycle nếu không làm state/recovery scope quá lớn.

### 10.3. Skew không được giải quyết bằng fusion

Nếu một key nhận phần lớn event, một partition vẫn có thể trở thành bottleneck dù operator đã fused. Cần kiểm tra key distribution, partition size và state bytes. Tách operator có thể giúp quan sát hoặc scale, nhưng phải giải quyết partitioning/hot key đúng cách.

## 11. Queue capacity và memory budget

Mỗi boundary có buffer cần một budget. Nếu queue có capacity theo record, payload có kích thước biến động thì giới hạn record chưa chắc bảo vệ được memory.

Một ước lượng:

\[
Memory_{queue}\approx Capacity_{records}\times AverageRecordBytes
\]

Cần cộng object overhead, index, serialization buffer, network buffer, retry copy và batch container. Nếu payload có kích thước lệch mạnh, nên giới hạn theo byte hoặc dùng cả record count lẫn byte budget.

### 11.1. Queue nhỏ

Ưu điểm:
- Backpressure truyền sớm.
- Ít memory và ít in-flight data phải snapshot.
- Queue age thấp hơn khi downstream chậm.

Đánh đổi:
- Burst ngắn dễ block producer.
- Throughput có thể giảm nếu queue quá nhỏ so với batching/network latency.
- Có thể tăng context switching và dao động tốc độ.

### 11.2. Queue lớn

Ưu điểm:
- Hấp thụ burst dài hơn.
- Giảm block tức thời giữa producer và consumer.
- Có thể cải thiện throughput khi downstream chỉ chậm ngắn hạn.

Đánh đổi:
- Memory footprint lớn.
- Queueing latency tăng.
- In-flight checkpoint có thể lớn.
- Recovery phải replay hoặc restore nhiều dữ liệu hơn.
- Khi process chết, queue in-memory có thể mất nếu không được snapshot/durable.

### 11.3. Queue theo byte và tuổi dữ liệu

Nên theo dõi:
- Queue depth theo record và byte.
- Oldest message age.
- Queue fill ratio.
- Producer blocked time.
- Consumer utilization.
- Spill bytes.
- Drop/reject count.

Queue age thường giúp nhận biết người dùng phải chờ bao lâu; queue depth một mình không phản ánh kích thước payload hay thời gian chờ.

## 12. Lựa chọn boundary theo đặc tính operator

| Đặc tính | Xu hướng lựa chọn | Lý do |
|---|---|---|
| Stateless, CPU-bound, record nhỏ | Ưu tiên fusion | Giảm overhead mỗi record |
| Stateless, cần khác parallelism | Cân nhắc tách | Scale độc lập |
| I/O-bound hoặc gọi API chậm | Tách async/buffer boundary | Không giữ CPU chain khi chờ |
| Stateful, state nhỏ, cùng lifecycle | Có thể fusion | Giảm channel overhead |
| Stateful, state lớn hoặc restore đắt | Cân nhắc tách | Giới hạn recovery scope nếu runtime hỗ trợ |
| Shuffle/repartition | Boundary thường cần thiết | Dữ liệu phải chuyển partition |
| Sink chậm/không ổn định | Tách có queue hữu hạn hoặc durable log | Kiểm soát pressure và retry |
| Side effect không idempotent | Boundary/transaction rõ | Kiểm soát replay và duplicate |
| Latency cực thấp | Fusion có lợi | Ít hop và queue |
| RTO rất chặt | Ưu tiên recovery boundary có thể kiểm chứng | Giảm state/replay scope |

Đây là xu hướng, không phải quy tắc tuyệt đối. Ví dụ một API call có thể được tích hợp bằng async operator trong cùng task mà không cần network task boundary; ngược lại, một phép map CPU-bound có thể cần tách nếu nó là bottleneck cần scale riêng.

## 13. Mô hình định lượng để cân nhắc fusion

Không nên chọn fusion chỉ vì số operator ít hơn. Hãy ước lượng chi phí end-to-end.

### 13.1. Latency

Một mô hình đơn giản:

\[
L_{total}\approx
L_{compute}
+L_{queue}
+L_{network}
+L_{serialization}
+L_{scheduling}
\]

Fusion thường giảm network, serialization, queue và scheduling latency. Nhưng nếu fusion làm một operator chậm giữ cả chain, thời gian chờ và contention có thể tăng.

### 13.2. Throughput

Throughput end-to-end bị giới hạn bởi stage có capacity thấp nhất:

\[
Throughput_{graph}\leq
\min(C_1,C_2,\ldots,C_n)
\]

Fusion không làm một stage chậm tự nhiên có capacity cao hơn. Nó có thể giảm overhead để tăng effective capacity, nhưng cũng có thể làm mất khả năng scale riêng stage bottleneck.

### 13.3. Backpressure và queue growth

Nếu arrival rate \(\lambda\) lớn hơn service rate \(\mu\), queue tăng. Khi queue đầy, producer phải block, giảm demand, spill hoặc reject. Một buffer lớn chỉ kéo dài thời gian trước khi backpressure chạm source.

### 13.4. Recovery time

Có thể ước lượng:

\[
T_{recovery}\approx
T_{detect}
+T_{restart}
+T_{restore}
+T_{replay}
+T_{catchup}
+T_{verify}
\]

Fusion có thể giảm channel data cần restore nhưng mở rộng restart unit. Tách stage có thể giảm scope restart nhưng thêm channel state và queue. Kết quả phụ thuộc state placement, checkpoint mode và runtime recovery semantics.

### 13.5. Recovery work

Một cách so sánh hữu ích là tổng lượng phải phục hồi:

\[
RecoveryWork =
StateBytesToRestore
+InFlightBytesToRestore
+InputBytesToReplay
\]

Đây là chỉ số khái niệm, không phải một đơn vị vật lý duy nhất. Hãy đo riêng từng thành phần, không cộng byte state với byte input rồi coi chúng có cùng chi phí xử lý.

## 14. Ví dụ Java 17: fusion trực tiếp và boundary có queue hữu hạn

Ví dụ sau mô phỏng hai cách nối Parse và Enrich:

- **Fused:** producer gọi Parse rồi Enrich trực tiếp trong cùng luồng xử lý.
- **Buffered:** producer gửi record qua `ArrayBlockingQueue`; consumer xử lý Enrich ở thread riêng. Khi queue đầy, `put` block, minh họa backpressure.

Ví dụ chỉ dùng queue trong memory. Queue này không phải durable recovery boundary và sẽ mất khi process crash. Muốn phục hồi qua crash cần broker/log bền vững hoặc checkpoint protocol ghi nhận channel state và source position nhất quán.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

public class FusionBackpressureDemo {
    private static final int RECORDS = 20;
    private static final String STOP = "__STOP__";

    static String parse(int id) {
        return "record-" + id;
    }

    static String enrich(String record) {
        // Simulate a slower downstream operation.
        try {
            Thread.sleep(40);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(interrupted);
        }
        return record + "-enriched";
    }

    static void runFused() {
        long started = System.nanoTime();

        for (int id = 0; id < RECORDS; id++) {
            String parsed = parse(id);
            String enriched = enrich(parsed);
            consume(enriched);
        }

        printElapsed("Fused", started);
    }

    static void runBuffered() throws InterruptedException {
        BlockingQueue<String> queue = new ArrayBlockingQueue<>(3);
        long started = System.nanoTime();

        Thread consumer = new Thread(() -> {
            try {
                while (true) {
                    String item = queue.take();
                    if (STOP.equals(item)) {
                        break;
                    }
                    consume(enrich(item));
                }
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            }
        }, "enrichment-consumer");

        consumer.start();

        for (int id = 0; id < RECORDS; id++) {
            String parsed = parse(id);
            long beforePut = System.nanoTime();
            queue.put(parsed);
            long blockedNanos = System.nanoTime() - beforePut;

            if (blockedNanos > TimeUnit.MILLISECONDS.toNanos(1)) {
                System.out.printf(
                    "Producer waited %.2f ms for queue capacity%n",
                    blockedNanos / 1_000_000.0
                );
            }
        }

        queue.put(STOP);
        consumer.join();
        printElapsed("Buffered", started);
    }

    static void consume(String value) {
        // Replace with a real downstream operation.
        if (value.isEmpty()) {
            throw new IllegalArgumentException("empty record");
        }
    }

    static void printElapsed(String label, long started) {
        double millis = (System.nanoTime() - started) / 1_000_000.0;
        System.out.printf("%s elapsed: %.2f ms%n", label, millis);
    }

    public static void main(String[] args) throws InterruptedException {
        runFused();
        runBuffered();
    }
}
```

Lưu thành **FusionBackpressureDemo.java**, biên dịch bằng **javac FusionBackpressureDemo.java** và chạy **java FusionBackpressureDemo** với JDK 17 trở lên.

### 14.1. Quan sát điều gì?

- Ở chế độ fused, producer chỉ tiếp tục sau khi Enrich xử lý xong record hiện tại.
- Ở chế độ buffered, producer có thể chạy trước consumer cho đến khi queue capacity 3 đầy.
- Khi queue đầy, `put` block; thời gian chờ thể hiện backpressure truyền về producer.
- Queue tạo khả năng hấp thụ burst ngắn nhưng không làm Enrich nhanh hơn.
- Tổng thời gian không được đảm bảo chế độ buffered luôn tốt hơn; nó phụ thuộc workload, thread scheduling và chi phí thực tế.

### 14.2. Giới hạn của ví dụ

- `Thread.sleep` chỉ mô phỏng I/O chậm, không đại diện benchmark.
- Queue không durable; process crash làm mất record đang chờ.
- Không mô phỏng checkpoint barrier, state backend, retry hay exactly-once sink.
- Ví dụ dùng một producer và một consumer, không mô phỏng partitioning hoặc key skew.
- Trong runtime thật, async boundary có thể dùng mailbox, network buffer hoặc broker thay vì `BlockingQueue`.

## 15. Quan sát graph trước khi thay đổi fusion

Hãy thu thập baseline trong cùng workload và cùng thời gian chạy.

| Metric | Câu hỏi |
|---|---|
| Operator busy/idle time | Operator nào thực sự dùng CPU? |
| Task/chain busy time | Chain bị block hay đang tính toán? |
| Backpressure time | Pressure bắt đầu ở stage nào và truyền đến đâu? |
| Queue depth/bytes/age | Buffer có hấp thụ burst hay đang tích lũy backlog? |
| Serialization bytes/time | Boundary nào tốn CPU và network? |
| Network throughput/latency | Shuffle hoặc remote edge có bottleneck không? |
| State bytes per operator | Operator nào làm checkpoint/restore nặng? |
| Checkpoint duration | Alignment, snapshot hay upload chiếm thời gian? |
| Checkpoint size | State hay in-flight channel data chiếm phần lớn? |
| Restart scope | Khi một task lỗi, bao nhiêu operator bị restart? |
| Restore/replay duration | Recovery mất thời gian ở bước nào? |
| Time-to-catch-up | Sau restart bao lâu mới về lag mục tiêu? |

### 15.1. Dấu hiệu nên fusion

- Operator nhỏ, stateless và liên tiếp.
- Serialization/network cost cao so với compute.
- Không cần scale hoặc schedule độc lập.
- Queue trung gian nhỏ nhưng tạo nhiều overhead.
- Restart cả chain không làm tăng đáng kể state/replay cost.

### 15.2. Dấu hiệu nên tách

- Một stage I/O-bound giữ thread hoặc chain.
- Một stage có capacity/SLA khác rõ rệt.
- Queue cần hấp thụ burst có giới hạn.
- Stateful operator có state lớn cần recovery scope riêng.
- Shuffle hoặc repartition bắt buộc.
- Cần retry, circuit breaker hoặc isolation cho dependency lỗi.
- Metric cho thấy operator bottleneck bị che trong chain.

## 16. Quy trình tối ưu có kiểm soát

### Bước 1 — Chụp logical và physical plan

Ghi lại operator chain, task, thread, network edge, queue, state owner và checkpoint boundary. Xác định boundary nào là do engine bắt buộc và boundary nào có thể cấu hình.

### Bước 2 — Phân loại operator

Đánh dấu từng operator:
- Stateless hay stateful.
- CPU-bound hay I/O-bound.
- Processing time và variance.
- State size và mutation rate.
- Parallelism cần thiết.
- Có side effect hay không.

### Bước 3 — Xác định bottleneck

Dùng busy time, backpressure, queue age, serialization, state size và checkpoint duration để tìm stage gây giới hạn. Không tối ưu operator chỉ vì nó nằm trên đường dữ liệu.

### Bước 4 — Đưa ra giả thuyết fusion

Ví dụ: hợp nhất Parse + Validate sẽ giảm serialization và queue overhead vì hai operator stateless, cùng parallelism và có service time nhỏ.

### Bước 5 — Thay đổi một boundary mỗi lần

Giữ nguyên workload, input rate, parallelism, checkpoint interval và sink semantics nếu có thể. Thay đổi fusion plan rồi đo lại. Nếu thay nhiều yếu tố đồng thời, khó biết yếu tố nào tạo cải thiện.

### Bước 6 — Đo cả steady state và failure path

Đo latency/throughput khi bình thường; sau đó inject lỗi worker, checkpoint failure, downstream slowdown và source replay. Một plan nhanh hơn nhưng RTO tăng quá budget chưa chắc là plan tốt.

### Bước 7 — Kiểm tra correctness

So sánh output theo event ID/key, count, aggregate, revision và sink commit. Xác minh không mất hoặc nhân đôi dữ liệu khi retry/recovery.

### Bước 8 — Giữ hoặc rollback theo ngưỡng

Chấp nhận thay đổi khi cải thiện metric mục tiêu và không vi phạm memory, checkpoint, RTO, RPO hoặc correctness budget. Ghi lại physical plan và số đo để có thể tái hiện.

## 17. Ma trận quyết định theo mục tiêu

| Mục tiêu chính | Fusion | Boundary/buffer | Recovery |
|---|---|---|---|
| Latency thấp cho CPU pipeline | Cao hơn giữa stage nhỏ | Chỉ giữ boundary cần thiết | Checkpoint chain cùng lifecycle |
| Hấp thụ burst ngắn | Vừa phải | Queue hữu hạn ở điểm lệch capacity | Snapshot/queue semantics rõ |
| API downstream chậm | Tách async stage | Giới hạn in-flight và queue | Retry/timeout, replay hoặc durable queue |
| State lớn, restore đắt | Fusion có chọn lọc | Cân nhắc boundary quanh stateful stage | Checkpoint và state mapping riêng nếu engine hỗ trợ |
| Shuffle lớn | Fusion trước/sau shuffle | Giữ network boundary | Checkpoint channel và partition mapping |
| RTO rất chặt | Tránh chain quá rộng | Boundary phục hồi có thể kiểm chứng | Warm capacity, checkpoint gần và replay nhanh |
| Chi phí hạ tầng thấp | Fusion stateless phù hợp | Ít buffer và network hop | Chấp nhận replay dài hơn nếu nghiệp vụ cho phép |
| Failure isolation cao | Giới hạn chain ở failure domain nhỏ | Tách dependency không ổn định | Restart region và durable handoff |

Không chọn “fusion tối đa” hoặc “tách tối đa” làm mục tiêu độc lập. Chọn topology đáp ứng SLA với tổng chi phí hợp lý.

## 18. Các lỗi thiết kế thường gặp

**Fusion mọi operator để tăng throughput.** Một stage I/O chậm có thể giữ toàn chain và giảm khả năng scale.

**Tách mọi operator thành task riêng.** Serialization, network và scheduling overhead có thể vượt lợi ích cô lập.

**Coi queue lớn là cách chữa backpressure.** Queue chỉ trì hoãn thời điểm đầy và làm tăng memory, latency, checkpoint hoặc replay cost.

**Coi queue trong memory là durable boundary.** Process crash có thể làm mất dữ liệu đang chờ.

**Giả định boundary luôn cô lập lỗi.** Nhiều task có thể cùng process, heap, state backend hoặc restart region.

**Giả định fusion xóa checkpoint cost.** State operator vẫn phải snapshot và restore.

**Bỏ qua channel state của unaligned checkpoint.** In-flight data lớn có thể làm checkpoint phình to.

**Đổi chain nhưng không giữ operator identity.** Restore từ checkpoint cũ có thể thất bại hoặc ánh xạ state sai.

**Scale stage nhưng không xem key skew.** Một partition nóng vẫn giới hạn throughput.

**Đo throughput nhưng bỏ latency và queue age.** Hệ thống có thể đạt throughput cao bằng cách tích lũy backlog lớn.

**Không thử recovery sau tối ưu.** Plan có thể nhanh trong steady state nhưng restart scope và replay distance tăng.

**Dùng retry vô hạn sau khi tách stage.** Queue và pending work có thể tăng mãi khi dependency lỗi.

**Không có giới hạn byte/in-flight.** Record lớn có thể làm queue đạt memory limit trước khi chạm record capacity.

## 19. Bài thực hành: tối ưu pipeline đơn hàng có API enrichment chậm

### Bối cảnh

Một pipeline nhận 30.000 order event/giây. Graph gồm:
- Parse JSON.
- Validate schema.
- Enrich bằng API khách hàng.
- Aggregate theo account.
- Ghi sink.

Parse và Validate là CPU-bound, stateless. Enrich gọi API bên ngoài, latency p95 là 250 ms và có giới hạn concurrency. Aggregate giữ keyed state 80 GB. Sink commit theo batch.

Hiện tại Parse, Validate và Enrich nằm trong cùng chain; Aggregate và Sink ở task riêng. Khi API chậm, source bị backpressure và checkpoint duration tăng.

### Yêu cầu

Thiết kế một physical plan mới cân bằng latency, backpressure và recovery.

### Các bước triển khai

1. Đo CPU time của Parse/Validate và API latency/concurrency của Enrich.
2. Xác minh Parse + Validate có thể fused mà không đổi semantics.
3. Đánh giá tách Enrich thành async/buffer boundary.
4. Đặt queue capacity theo byte và giới hạn request in-flight theo API quota.
5. Định nghĩa timeout, retry budget, circuit breaker và dead-letter policy cho Enrich.
6. Kiểm tra dữ liệu enrichment có thể cache hoặc gắn version để replay deterministic không.
7. Giữ Aggregate state 80 GB ở boundary phù hợp với checkpoint/restart semantics.
8. Đo aligned checkpoint trước/sau khi tách Enrich; thử unaligned nếu runtime hỗ trợ và có backpressure nặng.
9. So sánh channel state size, state restore time và replay distance.
10. Inject API timeout, worker crash, checkpoint failure và sink slowdown.
11. Xác minh event ID, aggregate và sink revision không bị duplicate/lost.
12. So sánh chi phí network, queue memory, worker và RTO giữa hai physical plan.

### Tiêu chí nghiệm thu

- Parse/Validate giảm overhead mà không thay đổi kết quả.
- Enrich không giữ thread CPU chain trong lúc chờ API.
- Queue có giới hạn và backpressure truyền về source khi đầy.
- API concurrency không vượt quota.
- Retry không làm tăng pending request vô hạn.
- Checkpoint vẫn tạo consistent state và source position.
- Recovery không mất hoặc nhân đôi order.
- Aggregate state restore nằm trong RTO mục tiêu.
- Time-to-catch-up sau lỗi được đo.
- Tổng chi phí compute, network, storage và vận hành nằm trong budget.

## 20. Checklist trước khi quyết định fusion boundary

1. **Physical plan:** operator nào đang chain, task nào riêng, boundary nào là network/shuffle?
2. **Operator profile:** stateless/stateful, CPU/I/O, service time và variance?
3. **Capacity:** stage nào là bottleneck và parallelism có cần khác nhau?
4. **Backpressure:** pressure bắt đầu ở đâu, queue nào đầy, source có pause được không?
5. **Buffer:** capacity theo record/byte, oldest age và overflow policy?
6. **Memory:** queue, state, network buffer và in-flight data dùng bao nhiêu?
7. **Checkpoint:** barrier alignment, channel state, snapshot size và commit duration?
8. **Recovery scope:** task/region nào restart khi một operator lỗi?
9. **State mapping:** operator ID, key group và schema có tương thích checkpoint không?
10. **Replay:** input nào phải đọc lại và sink có idempotent/transactional không?
11. **Durability:** boundary là memory queue, durable log hay checkpointed channel?
12. **Observability:** có operator-level metric trong chain và queue age ở boundary không?
13. **Failure isolation:** dependency chậm/lỗi có ảnh hưởng process hoặc state backend chung không?
14. **SLA:** latency, throughput, RPO, RTO và time-to-catch-up có đạt không?
15. **Cost:** compute, network, storage, memory và vận hành có cân đối không?
16. **Validation:** đã benchmark steady state và diễn tập worker/node failure chưa?

Fusion giúp giảm overhead bằng cách đưa các operator gần nhau vào cùng execution unit. Boundary giúp điều tiết demand, cô lập resource và có thể giới hạn recovery scope khi runtime hỗ trợ. Nhưng boundary cũng tạo queue, network, serialization và in-flight state; fusion cũng có thể mở rộng restart unit và làm một stage chậm giữ cả chain. Hãy đặt boundary ở nơi có khác biệt thật về capacity, I/O, state, shuffle hoặc failure domain; giữ fusion cho các phép nhỏ có cùng lifecycle. Quyết định cuối cùng phải dựa trên latency, queue age, checkpoint size, restore/replay time và correctness trong failure drill, không chỉ throughput lúc hệ thống khỏe.
