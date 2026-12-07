# Apache Flink: đồ thị toán tử, trạng thái và xử lý luồng

## 1. Apache Flink trong Dataflow Programming

**Apache Flink** là engine phân tán dùng để xử lý dữ liệu có trạng thái trên các luồng hữu hạn hoặc vô hạn. Chương trình Flink mô tả dữ liệu đi qua source, transformation và sink. Runtime phân phối các toán tử thành task chạy song song, quản lý trao đổi dữ liệu, state, checkpoint và phục hồi khi có lỗi.

Flink phù hợp với các bài toán:

- Xử lý event từ message broker liên tục.
- Tính tổng hợp theo key hoặc theo cửa sổ thời gian.
- Phát hiện bất thường và xử lý sự kiện gần thời gian thực.
- Enrich stream bằng dữ liệu tham chiếu hoặc dịch vụ ngoài.
- Xây dựng pipeline CDC, ETL và streaming analytics.
- Kết hợp batch/bounded input với cùng mô hình API xử lý.

Trong Dataflow Programming, Flink thể hiện rõ ba lớp:

1. **Graph definition:** khai báo source, operator, edge, key, window và sink.
2. **Execution plan:** quyết định parallelism, partition, operator chaining và vị trí chạy task.
3. **Runtime:** thực thi task, truyền record, quản lý state, checkpoint, backpressure và recovery.

```mermaid
flowchart LR
    S["Source<br/>Kafka / file / API"] --> O1["Parse / Validate"]
    O1 --> O2["KeyBy / Partition"]
    O2 --> O3["Stateful operator<br/>Window / Aggregate"]
    O3 --> O4["Enrich / Transform"]
    O4 --> K["Sink<br/>Database / Lake / Topic"]
```

Flink không chỉ là thư viện callback để nối các hàm. Nó là một runtime phân tán có khả năng lập lịch, truyền dữ liệu giữa task, lưu trạng thái nhất quán và phục hồi job.

## 2. Kiến trúc tổng thể của Flink

Một ứng dụng Flink thường có hai nhóm thành phần chính:

| Thành phần | Trách nhiệm |
| --- | --- |
| JobManager | Điều phối job, lập lịch task, quản lý checkpoint và trạng thái thực thi. |
| TaskManager | Cấp tài nguyên và thực thi các task của job. |
| Task slot | Đơn vị tài nguyên logic để chạy task trên TaskManager. |
| Job graph/Execution graph | Biểu diễn topology và các task cần thực thi. |
| State backend | Quản lý cách lưu và truy cập state của operator. |
| Checkpoint storage | Lưu snapshot checkpoint để phục hồi. |

### 2.1. JobManager

JobManager tiếp nhận job, tạo execution plan, phân phối task tới TaskManager và điều phối vòng đời job. Các thành phần nội bộ của JobManager có thể được chia nhỏ theo vai trò như job coordination, resource scheduling và checkpoint coordination.

Trong triển khai có high availability, metadata điều phối có thể được phục hồi sau khi một JobManager gặp sự cố. HA không thay thế checkpoint của job; hai cơ chế giải quyết các lớp failure khác nhau.

### 2.2. TaskManager

TaskManager chạy operator subtasks, trao đổi record với task khác và quản lý tài nguyên thực thi như network buffer, memory và slot. Một TaskManager có thể chạy nhiều task slot theo cấu hình.

### 2.3. Task slot và slot sharing

Task slot là đơn vị phân bổ tài nguyên logic. Flink có thể cho phép các operator thuộc cùng job chia sẻ slot theo slot sharing group. Điều này giúp một pipeline không cần một slot riêng cho mọi operator.

Slot không đồng nghĩa với một CPU core hoặc một process riêng. Số slot, memory, CPU và số task cần được cấu hình dựa trên workload thực tế.

## 3. Từ DataStream API tới đồ thị thực thi

Khi viết chương trình bằng DataStream API, developer khai báo các thao tác trên DataStream. Các lệnh này xây dựng mô tả pipeline; dữ liệu không nhất thiết được xử lý ngay tại thời điểm gọi từng transformation.

Một cách nhìn khái quát về quá trình chuyển đổi:

```mermaid
flowchart TB
    API["DataStream / Table API / SQL"] --> SG["StreamGraph"]
    SG --> JG["JobGraph"]
    JG --> EG["ExecutionGraph"]
    EG --> T["Parallel task instances"]
    T --> R["Distributed runtime"]
```

- **API graph:** mô tả logic do chương trình khai báo.
- **StreamGraph:** biểu diễn các stream transformation, operator và edge.
- **JobGraph:** biểu diễn các job vertex sau các bước tối ưu/chaining phù hợp.
- **ExecutionGraph:** mô tả các execution vertex/subtask cụ thể theo parallelism.

Tên gọi và chi tiết nội bộ có thể thay đổi theo phiên bản, nhưng ý tưởng quan trọng là graph logic được biên dịch thành topology vật lý trước khi chạy.

### 3.1. Source, transformation và sink

| Nhóm | Vai trò | Ví dụ |
| --- | --- | --- |
| Source | Đọc dữ liệu đầu vào. | Kafka source, file source, bounded source. |
| Transformation | Biến đổi hoặc định tuyến dữ liệu. | map, flatMap, filter, keyBy, window, process. |
| Sink | Ghi kết quả. | Kafka sink, filesystem, JDBC, lakehouse table. |

Một DataStream là handle đại diện cho một luồng logic trong graph. Nó không phải collection đã materialize trong memory như List.

### 3.2. Job chỉ được thực thi khi submit

Trong ứng dụng DataStream truyền thống, gọi execute trên StreamExecutionEnvironment sẽ submit job để runtime thực thi. Một chương trình có thể xây nhiều nhánh graph rồi submit theo mô hình được API hỗ trợ.

Điều này giúp tách việc khai báo topology khỏi thời điểm job chạy. Nó cũng có nghĩa một lỗi trong graph có thể được phát hiện ở bước plan/submit hoặc lúc runtime, tùy loại validation.

## 4. Operator graph và edge

Operator là đơn vị xử lý logic như map, filter, process, window hoặc sink. Edge nối output của operator này tới input của operator khác.

Ví dụ:

```text
Source
  -> map(parse)
  -> filter(valid)
  -> keyBy(customerId)
  -> process(updateState)
  -> sink(write)
```

Graph cần mô tả:

- Kiểu record qua mỗi node.
- Quan hệ phụ thuộc giữa node.
- Partitioning strategy của edge.
- Parallelism của operator.
- Ordering hoặc key affinity nếu có.
- State và time semantics của operator.

### 4.1. Operator không nhất thiết bằng một task

Một operator có parallelism 4 được triển khai thành bốn subtasks. Mỗi subtask xử lý một phần dữ liệu. Nếu operator upstream và downstream có parallelism khác nhau, runtime cần topology trao đổi dữ liệu phù hợp.

### 4.2. Operator chaining

Flink có thể chain các operator tương thích thành một task để giảm chi phí chuyển record và scheduling. Ví dụ map -> filter -> flatMap có thể được chain nếu các điều kiện chaining phù hợp.

Chaining giảm serialization/network overhead giữa các operator trong cùng task, nhưng cũng ảnh hưởng cách quan sát, profiling và phân bổ tài nguyên. Không nên tắt chaining toàn cục nếu chưa đo được lợi ích.

### 4.3. Chaining không giống partitioning

Chaining gộp operator thành task execution unit. Partitioning quyết định record được chuyển tới subtask nào. Một keyBy thường tạo network/shuffle boundary nếu các subtask cần trao đổi dữ liệu.

## 5. Partitioning và parallelism

Flink phân phối dữ liệu bằng các partitioner. Lựa chọn partitioning ảnh hưởng correctness, load balance và network traffic.

| Cơ chế | Hành vi |
| --- | --- |
| forward | Chuyển record tương ứng giữa các subtask, thường dùng khi topology cho phép. |
| rebalance | Phân phối vòng tròn để cân bằng record. |
| rescale | Phân phối theo nhóm subtask với phạm vi trao đổi hẹp hơn trong topology phù hợp. |
| shuffle | Phân phối ngẫu nhiên. |
| broadcast | Gửi bản sao tới mọi downstream subtask. |
| global | Gửi tất cả record tới một subtask. |
| keyBy | Hash partition theo key để cùng key về cùng logical keyed partition. |

### 5.1. keyBy

keyBy là bước quan trọng trước keyed state, keyed process function hoặc keyed window. Nó đảm bảo các record có cùng key được định tuyến tới cùng key group/subtask theo partitioning hiện hành.

Ví dụ:

```java
DataStream<OrderEvent> events = ...;

KeyedStream<OrderEvent, String> byCustomer =
        events.keyBy(event -> event.customerId);
```

Sau keyBy, stateful operator có thể duy trì state riêng cho từng customerId.

### 5.2. Parallelism

Parallelism quyết định số subtask cho operator hoặc job. Tăng parallelism có thể tăng throughput nếu nguồn dữ liệu và downstream đủ khả năng, nhưng cũng tăng:

- Số task và scheduling overhead.
- Network connections và buffer.
- State partitions và checkpoint metadata.
- Áp lực lên external system.

Parallelism không phải lúc nào cũng bằng số CPU core. Cần đo CPU, busy time, backpressure, throughput và latency.

### 5.3. Max parallelism và key groups

Keyed state được chia thành key groups để hỗ trợ phân phối và rescale. Max parallelism ảnh hưởng số key groups tối đa và tính tương thích khi thay đổi parallelism. Cần chọn max parallelism có kế hoạch từ đầu vì thay đổi sau này có thể ảnh hưởng khả năng restore/rescale state.

### 5.4. Data skew

Nếu một key chiếm phần lớn dữ liệu, một subtask có thể quá tải trong khi các subtask khác nhàn rỗi. Với phép aggregate có thể merge, local pre-aggregation hoặc salting có thể giảm skew. Với state cần tuần tự theo key, không được chia một key tùy tiện nếu không bảo toàn invariant nghiệp vụ.

## 6. Event time, processing time và ingestion time

Flink hỗ trợ các khái niệm thời gian khác nhau:

| Time semantics | Ý nghĩa | Trường hợp sử dụng |
| --- | --- | --- |
| Event time | Thời điểm sự kiện thực sự xảy ra theo timestamp trong record. | Analytics chính xác theo thời gian nghiệp vụ. |
| Processing time | Thời điểm operator xử lý record. | Tác vụ cần latency thấp và chấp nhận phụ thuộc thời gian xử lý. |
| Ingestion time | Thời điểm record đi vào Flink source/operator theo semantics tương ứng. | Phân tích thời gian tiếp nhận. |

Event time thường quan trọng trong hệ thống phân tán vì event có thể tới trễ, đảo thứ tự hoặc được replay.

### 6.1. Timestamp assigner

Source hoặc transformation có thể gán timestamp cho record dựa trên field eventTime. Timestamp phải dùng đơn vị và quy ước nhất quán, thường là epoch milliseconds trong các API timestamp phổ biến.

### 6.2. Watermark

Watermark là tín hiệu tiến triển của event time. Nó biểu thị runtime tin rằng các event có timestamp nhỏ hơn hoặc bằng một mốc nhất định đã tới đủ theo giả định của source/generator.

Watermark không phải bằng chứng tuyệt đối rằng sẽ không còn event trễ. Nó là một giả định vận hành dựa trên giới hạn out-of-order mà ứng dụng lựa chọn.

### 6.3. Watermark qua nhiều input

Với operator có nhiều input, tiến độ event time thường bị chi phối bởi input chậm nhất. Nếu một partition ngừng phát, watermark tổng có thể đứng lại. Source có thể cần đánh dấu partition idle để watermark của các partition còn hoạt động tiếp tục tiến lên.

### 6.4. Watermark alignment

Trong một số pipeline có nhiều source partition, watermark alignment giúp tránh một input chạy quá xa so với input khác, làm tăng lượng state/buffer cần giữ. Cấu hình cụ thể phụ thuộc source connector và phiên bản Flink.

## 7. Window và xử lý theo thời gian

Window gom record thành nhóm để tính toán theo khoảng thời gian hoặc điều kiện.

| Loại window | Mô tả | Ví dụ |
| --- | --- | --- |
| Tumbling | Các cửa sổ cố định, không chồng lấp. | Mỗi phút một báo cáo. |
| Sliding | Cửa sổ trượt, có thể chồng lấp. | Tổng 5 phút cập nhật mỗi 1 phút. |
| Session | Nhóm theo khoảng không hoạt động giữa các event. | Phiên truy cập người dùng. |
| Global | Một window logic không có ranh giới thời gian tự nhiên. | Cần trigger riêng để phát kết quả. |

### 7.1. Keyed window

keyBy trước window tạo window riêng theo key. Ví dụ doanh thu theo customer mỗi phút:

```java
events
    .keyBy(event -> event.customerId)
    .window(TumblingEventTimeWindows.of(Time.minutes(1)))
    .aggregate(new RevenueAggregate());
```

Đây là ví dụ cấu trúc API; RevenueAggregate cần implement AggregateFunction phù hợp với kiểu input, accumulator và output.

### 7.2. Trigger và allowed lateness

Trigger quyết định khi nào window phát kết quả. Allowed lateness cho phép event tới sau watermark vẫn được xử lý trong một khoảng thời gian bổ sung, tùy window policy.

Nếu event tới quá trễ, có thể route sang side output để xử lý riêng. Cần xác định sink có nhận correction/update hay chỉ append kết quả.

### 7.3. Window không tự giải quyết state retention

Window có state riêng và cần cleanup khi window hoàn tất theo policy. Nếu dùng GlobalWindow hoặc custom trigger không bao giờ fire/cleanup, state có thể tăng liên tục.

## 8. Stateful stream processing

Một điểm mạnh của Flink là stateful operator. Operator có thể giữ thông tin giữa các event thay vì chỉ biến đổi record độc lập.

Các loại state thường gặp:

| State type | Mục đích |
| --- | --- |
| ValueState | Lưu một giá trị cho mỗi key. |
| ListState | Lưu danh sách giá trị cho mỗi key. |
| MapState | Lưu map theo key ngoài và key state. |
| ReducingState | Gộp giá trị theo ReduceFunction. |
| AggregatingState | Gộp giá trị bằng AggregateFunction. |
| BroadcastState | Phân phối state/configuration tới các subtask. |
| Operator state | State thuộc operator subtask, không nhất thiết keyed. |

### 8.1. Keyed state

Keyed state chỉ dùng sau khi stream được partition theo key. Flink quản lý state theo key group và cung cấp state API trong keyed operator.

Ví dụ ValueState có thể giữ tổng doanh thu hiện tại của từng customer. Khi event mới tới, operator đọc state, cập nhật rồi phát kết quả.

### 8.2. Operator state

Operator state gắn với subtask thay vì business key. Nó hữu ích cho source reader, split enumerator hoặc operator cần lưu danh sách partition/offset riêng.

### 8.3. Broadcast state

Broadcast state phù hợp để phân phối rule/configuration stream tới tất cả subtask xử lý dữ liệu chính. Ví dụ một luồng cập nhật blacklist được broadcast để mọi task kiểm tra event.

### 8.4. State TTL

State TTL cho phép cấu hình thời gian tồn tại của state entry để kiểm soát memory và dữ liệu cũ. TTL semantics phụ thuộc cách cập nhật, visibility và backend. Không nên xem TTL là chính sách retention chính xác tuyệt đối cho mọi loại nghiệp vụ; cần hiểu thời điểm cleanup và ảnh hưởng tới query state.

### 8.5. State backend và checkpoint storage

State backend quyết định cách state được quản lý/truy cập trong quá trình xử lý và snapshot. Checkpoint storage lưu dữ liệu checkpoint bền vững. Hai khái niệm có liên quan nhưng không đồng nghĩa.

## 9. Checkpoint và phục hồi nhất quán

Checkpoint là snapshot nhất quán của state và vị trí tiến độ nguồn tại một thời điểm logic. Khi job lỗi, Flink có thể khôi phục từ checkpoint gần nhất rồi tiếp tục.

```mermaid
flowchart LR
    S["Source position"] --> B["Checkpoint barrier"]
    B --> O1["Operator state A"]
    O1 --> O2["Operator state B"]
    O2 --> K["Sink state / commit"]
    K --> C["Completed checkpoint"]
```

### 9.1. Checkpoint barrier

Barrier được đưa vào stream và đi qua các operator. Khi barrier tới, operator snapshot state sao cho state và source position tạo thành một trạng thái nhất quán.

### 9.2. Aligned checkpoint

Với operator nhiều input, aligned checkpoint chờ barrier từ các input cần thiết trước khi snapshot. Điều này giúp snapshot nhất quán nhưng có thể chờ lâu khi input bị lệch hoặc backpressure nặng.

### 9.3. Unaligned checkpoint

Unaligned checkpoint có thể snapshot cả dữ liệu in-flight trong network buffer để giảm thời gian chờ alignment trong một số tình huống backpressure. Đổi lại, checkpoint có thể lớn hơn và tăng chi phí storage/restore.

### 9.4. Checkpoint interval và timeout

Interval nhỏ giảm lượng dữ liệu phải replay khi lỗi nhưng tăng overhead snapshot. Timeout quá ngắn có thể khiến checkpoint liên tục fail; timeout quá dài có thể làm recovery point cũ và kéo dài thời gian phục hồi.

### 9.5. Exactly-once cần end-to-end support

Flink có thể bảo đảm state consistency exactly-once thông qua checkpoint/replay. Để kết quả đầu ra exactly-once end-to-end, source phải hỗ trợ replay/offset coordination và sink cần transactional hoặc idempotent semantics phù hợp.

Exactly-once không có nghĩa mỗi event chỉ được thực thi vật lý đúng một lần. Khi recovery, event có thể được xử lý lại; cơ chế checkpoint/commit bảo đảm kết quả quan sát được theo contract không bị nhân đôi.

## 10. Checkpoint và Savepoint

Hai cơ chế thường được dùng cho mục đích khác nhau:

| Tiêu chí | Checkpoint | Savepoint |
| --- | --- | --- |
| Mục đích | Recovery tự động khi job lỗi. | Quản trị vòng đời: upgrade, migrate, stop/resume. |
| Trigger | Thường tự động theo interval hoặc policy. | Thường do người vận hành/application trigger. |
| Tính chất | Tối ưu cho phục hồi định kỳ. | Snapshot có chủ đích để quản lý thay đổi. |
| Lifecycle | Runtime quản lý theo retention policy. | Người vận hành quản lý vòng đời và compatibility. |

### 10.1. Upgrade từ savepoint

Quy trình điển hình:

1. Trigger savepoint.
2. Dừng job theo cơ chế phù hợp.
3. Deploy phiên bản ứng dụng mới.
4. Restore từ savepoint.
5. Kiểm tra operator state mapping và source offsets.
6. Xác minh sink không tạo duplicate hoặc gap.

### 10.2. Operator UID và state compatibility

Đặt UID ổn định cho operator stateful giúp runtime ánh xạ state cũ sang operator mới. Đổi topology, serializer, state schema hoặc max parallelism có thể ảnh hưởng khả năng restore. Cần kiểm thử upgrade trên bản sao savepoint trước production.

## 11. Failure recovery và restart strategy

Khi task fail, Flink có thể restart job hoặc vùng task theo restart strategy và topology. Sau restart, state được khôi phục từ checkpoint/savepoint và source tiếp tục từ vị trí đã snapshot.

Các chiến lược thường gặp:

- Fixed-delay restart.
- Failure-rate restart.
- No-restart/fail-fast.

### 11.1. Restart không sửa lỗi logic

Nếu một record luôn làm operator ném exception, restart có thể khiến job đọc lại cùng record và fail lặp. Cần phân biệt transient infrastructure failure với poison record. Poison record có thể cần side output/DLQ hoặc policy skip có kiểm soát.

### 11.2. External side effect

Nếu operator gọi API ngoài rồi fail trước checkpoint, retry có thể gọi API lần nữa. Cần idempotency key, transactional sink hoặc outbox/inbox pattern tùy hệ thống.

### 11.3. High availability

HA giúp phục hồi control plane/JobManager coordination. Checkpoint giúp phục hồi state của data processing. Một hệ thống production thường cần cả hai cùng storage bền vững và giám sát.

## 12. Source và Sink connector

Flink connector kết nối engine với hệ thống bên ngoài. Connector cần có semantics về split, offset, checkpoint, serialization và commit.

| Hệ thống | Vai trò thường gặp |
| --- | --- |
| Apache Kafka | Source/sink stream, offset và transactional delivery. |
| Filesystem/Object storage | Đọc file bounded hoặc ghi dữ liệu theo part file/commit protocol. |
| JDBC/database | Đọc bảng hoặc ghi bản ghi; cần xem batching và idempotency. |
| Iceberg/Hudi/Paimon | Ghi lakehouse table và quản lý snapshot/commit. |
| CDC connector | Đưa change events từ database vào pipeline. |
| Search/index store | Sink phục vụ truy vấn hoặc analytics. |

Không phải connector nào cũng có cùng delivery guarantee. Cần đọc connector/version cụ thể và kiểm tra checkpoint integration, transaction support, retry và sink commit protocol.

### 12.1. Source split và reader

Source có thể chia input thành nhiều split, ví dụ topic partition hoặc file split. Enumerator phân phối split cho source reader. Parallelism và split assignment ảnh hưởng throughput và khả năng phục hồi.

### 12.2. Sink commit

Một sink transactional thường cần chuẩn bị output theo checkpoint rồi commit khi checkpoint hoàn tất. Nếu sink chỉ append trực tiếp mà không hỗ trợ transaction/idempotency, không thể suy ra exactly-once chỉ từ checkpoint của Flink.

## 13. DataStream API, Table API và SQL

Flink có nhiều lớp API:

| API | Phù hợp khi |
| --- | --- |
| DataStream API | Cần kiểm soát operator, state, event time và custom processing. |
| Table API | Muốn biểu diễn dữ liệu dạng bảng bằng API có schema. |
| Flink SQL | Muốn khai báo query, join, aggregation và sink bằng SQL. |
| PyFlink | Muốn dùng Python cho một số workload/API được hỗ trợ. |

Table API/SQL có thể được planner chuyển thành execution plan tối ưu. DataStream API phù hợp khi cần logic imperative hoặc custom ProcessFunction. Có thể kết hợp các API trong cùng hệ sinh thái theo khả năng tương thích của phiên bản.

### 13.1. Khi nào dùng ProcessFunction?

ProcessFunction/KeyedProcessFunction cho phép:

- Truy cập timestamp và timer.
- Đọc/cập nhật keyed state.
- Phát side output.
- Viết logic event-driven tùy chỉnh.

Không nên dùng custom process function cho mọi phép map/filter đơn giản nếu API declarative có sẵn đã đủ rõ và dễ tối ưu hơn.

## 14. Async I/O và enrichment

Một pipeline có thể cần gọi dịch vụ ngoài để enrich record. Gọi blocking API tuần tự trong operator có thể làm giảm throughput và tăng backpressure.

Flink có async I/O pattern cho phép nhiều request in-flight:

```text
Input record
  -> issue async request
  -> hold correlation/context
  -> collect response
  -> emit enriched record
```

Các quyết định cần xác định:

- Ordered hay unordered wait.
- Timeout cho mỗi request.
- Capacity tối đa của request in-flight.
- Retry/backoff.
- Error route.
- Cancellation khi task shutdown.
- Cách bảo toàn event ordering nếu cần.

Async I/O không có nghĩa tạo số request không giới hạn. Capacity phải được đặt theo giới hạn downstream và memory.

## 15. Backpressure trong Flink

Flink runtime truyền dữ liệu giữa task qua network stack và buffer. Khi downstream xử lý chậm, buffer có thể đầy và upstream bị chặn hoặc giảm tốc độ phát. Áp lực có thể lan ngược dọc pipeline.

Backpressure trong Flink là hành vi runtime/network flow control; nó không đồng nghĩa mọi DataStream operator trực tiếp gọi Flow.Subscription.request(n).

### 15.1. Dấu hiệu backpressure

- Source throughput giảm dù source có dữ liệu.
- Busy time cao ở một operator downstream.
- Backpressured time tăng ở upstream.
- Network buffer hoặc output buffer bị sử dụng cao.
- Checkpoint alignment kéo dài.
- End-to-end latency tăng.

### 15.2. Tìm bottleneck

Xác định operator có throughput thấp nhất hoặc backpressure đầu tiên trong topology. Kiểm tra:

- CPU-bound transformation.
- Blocking I/O.
- Hot key/skew.
- Sink commit chậm.
- Network shuffle lớn.
- Serialization tốn CPU.
- State backend latency.

Không chỉ tăng parallelism ở source khi bottleneck nằm ở sink hoặc một key nóng.

## 16. Deployment và vận hành

Flink có thể chạy trong các môi trường như standalone cluster, Kubernetes hoặc cluster manager tích hợp. Cách đóng gói và submit job phụ thuộc deployment mode và phiên bản.

Các lựa chọn vận hành cần làm rõ:

- Application cluster hay session cluster.
- JobManager/TaskManager replicas và resource.
- Task slots, CPU, memory và network memory.
- Checkpoint/savepoint storage.
- HA metadata storage.
- Connector dependencies và classpath.
- Secret/configuration injection.
- Logging, metrics và alerting.

### 16.1. Application mode và session mode

Trong application deployment, ứng dụng/job thường được đóng gói và triển khai cùng cluster/job lifecycle riêng. Session deployment cho phép nhiều job chia sẻ một cluster đang chạy. Hai mô hình có trade-off về isolation, resource utilization, startup và vận hành.

### 16.2. Resource sizing

Không chọn số slot chỉ dựa vào số operator. Cần tính parallelism, chain, state size, network buffer, managed memory, heap/off-heap và external dependency. Theo dõi actual utilization sau khi chạy.

## 17. Observability và debugging

Flink Web UI và metrics giúp theo dõi job topology, task state, checkpoint, backpressure và throughput.

Các chỉ số cần quan sát:

| Nhóm | Metric/quan sát |
| --- | --- |
| Throughput | Records in/out, bytes in/out, source lag. |
| Latency | End-to-end latency, operator latency, watermark lag. |
| Backpressure | Busy/backpressured/idle time, buffer usage. |
| State | State size, access latency, TTL cleanup. |
| Checkpoint | Duration, alignment time, size, failure count. |
| Recovery | Restart count, recovery duration, failed task. |
| Sink | Commit latency, retry, rejected records. |

### 17.1. Checkpoint chậm

Checkpoint chậm có thể do state lớn, backend/storage chậm, alignment chờ input lệch, network congestion hoặc sink commit. Cần xem checkpoint breakdown thay vì chỉ tăng interval.

### 17.2. Watermark bị đứng

Watermark có thể bị giữ bởi source partition idle, event timestamp sai, out-of-order bound quá lớn hoặc một input chậm. Kiểm tra watermark theo source/operator và policy idle detection.

### 17.3. Job restart liên tục

Xem exception gốc, restart history, poison record, resource exhaustion, checkpoint restore failure và connector timeout. Restart count cao là dấu hiệu cần tìm nguyên nhân gốc.

## 18. Tối ưu hiệu năng

Tối ưu Flink nên bắt đầu từ topology và số liệu runtime:

1. Chọn partition key có phân bố hợp lý.
2. Dùng local aggregation trước shuffle khi phép toán có thể combine.
3. Giảm record/byte không cần thiết bằng filter/projection sớm.
4. Dùng operator chaining khi phù hợp.
5. Tránh blocking I/O trong operator chính.
6. Giới hạn async request in-flight.
7. Chọn state representation và backend theo access pattern.
8. Điều chỉnh checkpoint interval/timeout theo state size và recovery objective.
9. Kiểm soát serialization và object allocation.
10. Đo sink throughput và commit latency.

### 18.1. State size

State tăng có thể làm checkpoint lớn và recovery chậm. Hãy đặt TTL, window cleanup, compaction hoặc retention phù hợp. Không xóa state chỉ để giảm memory nếu nghiệp vụ cần dữ liệu đó.

### 18.2. Key skew

Đo record count và processing time theo subtask/key. Với phép cộng/count có thể pre-aggregate hoặc salt key. Với stateful sequence cần ordering, salting có thể thay đổi semantics và cần thiết kế merge rõ.

### 18.3. Checkpoint trade-off

Checkpoint quá thường xuyên làm tăng overhead; quá thưa làm tăng replay sau lỗi. Chọn interval dựa trên latency, state size, source throughput và recovery time objective.

## 19. Ví dụ Java: keyed state và event-time source

Ví dụ sau đọc các OrderEvent, gán event timestamp, phân vùng theo customerId và giữ tổng amountCents bằng ValueState. Đây là skeleton DataStream API; dependency và method signature cụ thể cần đối chiếu với release Flink đang triển khai.

Mã Java 17+, lưu thành CustomerTotalsJob.java:

```java
import java.time.Duration;
import org.apache.flink.api.common.eventtime.WatermarkStrategy;
import org.apache.flink.api.common.state.ValueState;
import org.apache.flink.api.common.state.ValueStateDescriptor;
import org.apache.flink.configuration.Configuration;
import org.apache.flink.streaming.api.CheckpointingMode;
import org.apache.flink.streaming.api.datastream.DataStream;
import org.apache.flink.streaming.api.environment.StreamExecutionEnvironment;
import org.apache.flink.streaming.api.functions.KeyedProcessFunction;
import org.apache.flink.util.Collector;

public final class CustomerTotalsJob {
    public static class OrderEvent {
        public String customerId;
        public long amountCents;
        public long eventTimeMillis;

        public OrderEvent() {}

        public OrderEvent(
                String customerId,
                long amountCents,
                long eventTimeMillis) {
            this.customerId = customerId;
            this.amountCents = amountCents;
            this.eventTimeMillis = eventTimeMillis;
        }
    }

    public static class CustomerTotal {
        public String customerId;
        public long totalCents;

        public CustomerTotal() {}

        public CustomerTotal(String customerId, long totalCents) {
            this.customerId = customerId;
            this.totalCents = totalCents;
        }

        @Override
        public String toString() {
            return customerId + " -> " + totalCents;
        }
    }

    public static void main(String[] args) throws Exception {
        StreamExecutionEnvironment env =
                StreamExecutionEnvironment.getExecutionEnvironment();

        env.enableCheckpointing(10_000);
        env.getCheckpointConfig().setCheckpointingMode(
                CheckpointingMode.EXACTLY_ONCE);
        env.getCheckpointConfig().setCheckpointTimeout(60_000);

        DataStream<OrderEvent> source = env.fromElements(
                new OrderEvent("c-1", 1_000, 1_000L),
                new OrderEvent("c-2", 2_500, 2_000L),
                new OrderEvent("c-1", 3_000, 3_000L)
        );

        DataStream<OrderEvent> timed = source
                .assignTimestampsAndWatermarks(
                        WatermarkStrategy
                                .<OrderEvent>forBoundedOutOfOrderness(
                                        Duration.ofSeconds(5))
                                .withTimestampAssigner(
                                        (event, previous) ->
                                                event.eventTimeMillis)
                );

        DataStream<CustomerTotal> totals = timed
                .keyBy(event -> event.customerId)
                .process(new KeyedProcessFunction<
                        String, OrderEvent, CustomerTotal>() {
                    private transient ValueState<Long> totalState;

                    @Override
                    public void open(Configuration parameters)
                            throws Exception {
                        ValueStateDescriptor<Long> descriptor =
                                new ValueStateDescriptor<>(
                                        "customer-total-cents",
                                        Long.class);
                        totalState =
                                getRuntimeContext().getState(descriptor);
                    }

                    @Override
                    public void processElement(
                            OrderEvent event,
                            Context context,
                            Collector<CustomerTotal> out)
                            throws Exception {
                        Long current = totalState.value();
                        long updated =
                                (current == null ? 0L : current)
                                        + event.amountCents;
                        totalState.update(updated);
                        out.collect(new CustomerTotal(
                                context.getCurrentKey(), updated));
                    }
                });

        totals.print();
        env.execute("customer-totals");
    }
}
```

Luồng xử lý:

1. Tạo StreamExecutionEnvironment.
2. Bật checkpoint và chọn checkpoint mode.
3. Đọc OrderEvent từ source minh họa.
4. Gán timestamp và watermark theo eventTimeMillis.
5. keyBy customerId để các event cùng khách hàng vào cùng keyed partition.
6. KeyedProcessFunction đọc/cập nhật ValueState cho từng key.
7. Phát tổng hiện tại và ghi ra print sink.

### 19.1. Lưu ý về phiên bản và production

- API DataStream, checkpoint và lifecycle method có thể thay đổi giữa các release; đối chiếu dependency/version đang dùng trước khi compile.
- Ví dụ dùng bounded fromElements để minh họa graph; checkpoint hữu ích rõ hơn với job chạy dài và source có khả năng replay.
- Ví dụ gán event time và watermark để minh họa metadata thời gian; phép cộng ValueState được cập nhật khi record đến, chưa phải aggregate theo window/event-time timer.
- State cộng dồn không có TTL/window nên sẽ tồn tại theo vòng đời state của key; production cần retention policy nếu cardinality tăng.
- Exactly-once state checkpoint không tự làm mọi sink exactly-once. Sink cần connector/transaction semantics phù hợp.
- Mã không cấu hình checkpoint storage, restart strategy, connector credentials hoặc deployment resource.

## 20. Kiểm thử Flink job

Nên kiểm thử theo nhiều lớp:

| Lớp | Mục tiêu |
| --- | --- |
| Unit test operator | Kiểm tra map/filter/process và state transition. |
| Harness/operator test | Kiểm tra timer, watermark, keyed state và side output. |
| Topology test | Kiểm tra source -> transformation -> sink và partitioning. |
| Connector integration test | Kiểm tra Kafka/database/lakehouse với semantics thực. |
| Recovery test | Kill task/job và xác minh restore từ checkpoint. |
| Rescale/upgrade test | Thay parallelism hoặc code version rồi restore savepoint. |
| Load/soak test | Đo throughput, latency, state growth và backpressure lâu dài. |

### 20.1. Test event time

Tạo event đến sai thứ tự, phát watermark và xác minh window output/late event theo policy. Không chỉ test record đến theo timestamp tăng dần.

### 20.2. Test checkpoint recovery

Ghi nhận kết quả đầu ra, gây failure có kiểm soát, khởi động lại từ checkpoint và xác minh không mất/nhân kết quả theo delivery guarantee đã chọn.

### 20.3. Test state migration

Thay đổi serializer, state descriptor hoặc operator topology rồi thử restore từ savepoint trên môi trường test. Không đợi tới production mới phát hiện state incompatibility.

## 21. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi DataStream là collection trong memory | Hiểu sai execution và lifecycle. | Xem DataStream là handle của graph logic. |
| Dùng keyBy tùy tiện | Shuffle lớn hoặc skew. | Chọn key theo semantics và đo distribution. |
| Tăng parallelism mà không đo | Tăng overhead, state/network và áp lực sink. | Profile bottleneck trước khi scale. |
| Dùng processing time khi cần event time | Window phụ thuộc tốc độ xử lý thay vì thời điểm sự kiện. | Gán timestamp và watermark đúng. |
| Watermark generator quá lạc quan | Event trễ bị xem là late. | Đặt out-of-order bound và late policy phù hợp. |
| State không có retention | State tăng theo thời gian. | TTL/window cleanup và theo dõi state size. |
| Nghĩ checkpoint bảo đảm sink exactly-once | Output có thể duplicate khi replay. | Dùng transactional/idempotent sink. |
| Bỏ qua operator UID/state compatibility | Savepoint không restore được sau upgrade. | Giữ UID và kiểm thử migration. |
| Blocking I/O trong operator | Backpressure lan rộng và throughput giảm. | Dùng async I/O có giới hạn hoặc connector phù hợp. |
| Chỉ nhìn source throughput | Bỏ qua bottleneck downstream. | Theo dõi toàn graph và tìm operator backpressure đầu tiên. |
| Dùng unbounded queue để che chậm | Memory và latency tăng không giới hạn. | Bounded buffer và flow control. |
| Không test failure/recovery | Job có thể mất/nhân output khi restart. | Failure injection và recovery test. |

## 22. Quy trình thiết kế và vận hành một Flink pipeline

### Bước 1 — Xác định workload

Làm rõ bounded/unbounded, tốc độ dữ liệu, schema, key, ordering, event time, latency và delivery requirement.

### Bước 2 — Chọn API và connector

Chọn DataStream cho custom operator/state, Table/SQL cho query declarative, và connector có semantics phù hợp với source/sink.

### Bước 3 — Vẽ logical operator graph

Liệt kê source, transformations, keyBy, windows/process functions và sink. Ghi schema/cardinality của mỗi edge.

### Bước 4 — Thiết kế partition và parallelism

Chọn key, partitioner, parallelism, max parallelism và slot sharing. Kiểm tra key skew và downstream capacity.

### Bước 5 — Định nghĩa time semantics

Chọn event time/processing time, timestamp assigner, watermark, idleness, window và late event policy.

### Bước 6 — Thiết kế state

Chọn keyed/operator/broadcast state, serializer, TTL, state backend và migration strategy.

### Bước 7 — Thiết kế reliability

Chọn checkpoint interval, storage, timeout, restart strategy, source replay và sink transaction/idempotency.

### Bước 8 — Tối ưu topology

Xem operator chaining, shuffle, local aggregation, async I/O, serialization và resource profile.

### Bước 9 — Triển khai và quan sát

Deploy theo application/session model phù hợp; theo dõi throughput, latency, watermark, backpressure, state, checkpoint và restart.

### Bước 10 — Kiểm thử vận hành

Test late events, skew, slow sink, checkpoint failure, restart, rescale, savepoint restore và upgrade.

## 23. Bài tập tự đánh giá

**Bài A — Graph.** DataStream trong Flink có phải List chứa toàn bộ record không?

**Gợi ý:** Không. Nó là handle đại diện cho một luồng logic trong graph; dữ liệu được runtime xử lý khi job chạy.

**Bài B — keyBy.** Vì sao phải keyBy trước khi dùng keyed state?

**Gợi ý:** keyBy phân vùng record theo key để cùng key được xử lý bởi cùng keyed partition/subtask.

**Bài C — Chaining.** Operator chaining giúp giảm chi phí nào? Nó có thay thế partitioning không?

**Gợi ý:** Giảm scheduling/serialization overhead giữa operator tương thích; không thay thế shuffle/key partitioning.

**Bài D — Event time.** Watermark 12:00 có khẳng định không thể có event timestamp 11:59 tới sau không?

**Gợi ý:** Không tuyệt đối. Watermark là tiến độ theo giả định; late event vẫn có thể tới và được xử lý theo allowed lateness/side output policy.

**Bài E — State.** ValueState theo customer khác operator state như thế nào?

**Gợi ý:** ValueState là keyed state riêng theo từng key; operator state gắn với subtask/operator instance.

**Bài F — Exactly-once.** Checkpoint exactly-once có đủ để bảo đảm database sink không duplicate không?

**Gợi ý:** Không. Sink phải hỗ trợ transaction hoặc idempotency và phối hợp checkpoint/commit.

**Bài G — Backpressure.** Source throughput giảm nhưng source vẫn có dữ liệu. Nên kiểm tra gì trước?

**Gợi ý:** Tìm operator downstream bị backpressure đầu tiên, kiểm tra busy time, sink latency, skew, network và state backend.

**Bài H — Upgrade.** Vì sao cần giữ operator UID và thử restore savepoint trước khi nâng phiên bản?

**Gợi ý:** Runtime cần ánh xạ state cũ tới operator mới; thay đổi topology/schema có thể làm state không tương thích.

## 24. Ghi nhớ

**Apache Flink biến chương trình dataflow thành đồ thị operator phân tán, rồi thực thi đồ thị đó với partitioning, state, time semantics và recovery.** DataStream/Table/SQL mô tả logic; planner tạo topology vật lý; JobManager và TaskManager điều phối, thực thi task.

Muốn pipeline đúng và vận hành ổn định, cần thiết kế key/parallelism, watermark/window, state/TTL, checkpoint/savepoint và sink delivery semantics cùng nhau. Checkpoint không tự làm sink exactly-once; request/backpressure không thay thế partitioning; operator chaining không thay thế keyBy. Hãy đo toàn graph, kiểm thử failure/rescale/upgrade và chọn connector theo đúng guarantee mà ứng dụng cần.
