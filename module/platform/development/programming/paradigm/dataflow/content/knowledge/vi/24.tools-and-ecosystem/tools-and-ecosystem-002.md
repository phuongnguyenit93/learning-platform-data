# Flow-based programming và xử lý bằng các thành phần nối cổng

Một chương trình xử lý dữ liệu thường gồm nhiều bước độc lập: nhận dữ liệu, kiểm tra, chuyển đổi, làm giàu, phân loại, ghép kết quả và gửi tới nơi nhận. Nếu viết toàn bộ các bước trong một hàm lớn, logic xử lý, thứ tự thực thi và cách truyền dữ liệu dễ bị trộn lẫn. Flow-based programming (FBP) giải quyết bài toán này bằng cách mô hình hóa chương trình thành một **network gồm các component nối với nhau qua port và connection**.

Mỗi component thực hiện một trách nhiệm, nhận information packet qua input port, xử lý rồi phát packet qua output port. Connection truyền packet giữa các component và thường có buffer hữu hạn. Network mô tả cách ghép component; component có thể được tái sử dụng trong nhiều network khác nhau.

Bài thuộc chương **Công cụ và hệ sinh thái** của module **DATAFLOW_PROGRAMMING**. Nội dung giải thích mô hình FBP, network/component/port/packet, buffered connection, thực thi đồng thời, fan-in/fan-out, flow control, lỗi và vòng đời. Phần hệ sinh thái đặt Node-RED, Apache NiFi, NoFlo, Spring Integration, Apache Camel và Akka/Pekko Streams vào đúng nhóm sử dụng. Cuối bài có ví dụ Java 17 dùng queue hữu hạn để nối source, filter và sink thành một network chạy đồng thời.

## 1. Flow-based programming là gì?

Flow-based programming là cách thiết kế chương trình bằng các thành phần xử lý độc lập và các kết nối truyền dữ liệu giữa chúng. Thay vì mô tả chương trình như một chuỗi lời gọi hàm, ta mô tả:
- **Component:** đơn vị xử lý có trách nhiệm cụ thể.
- **Port:** điểm nhận hoặc phát dữ liệu của component.
- **Information packet (IP):** đơn vị dữ liệu di chuyển qua network.
- **Connection:** đường truyền packet giữa output port và input port, thường có buffer.
- **Network:** cấu hình các component instance và connection để tạo ứng dụng.

Ví dụ pipeline đơn hàng:

~~~mermaid
flowchart LR
    S["Order source"] --> V["Validate"]
    V --> N["Normalize"]
    N --> E["Enrich customer"]
    E --> R["Risk check"]
    R --> D["Route"]
    D --> A["Approved sink"]
    D --> X["Rejected sink"]
~~~

Mỗi khối có thể được phát triển và kiểm thử độc lập. Network quyết định component nào nối với component nào, dữ liệu đi qua port nào và buffer có dung lượng bao nhiêu.

### 1.1. Vì sao gọi là flow-based?

Trọng tâm của chương trình là luồng packet giữa các component. Component không cần biết component kế tiếp là ai; nó chỉ biết input port và output port mà network cung cấp.

Ví dụ:
- Component `ValidateOrder` nhận `Order` và phát `ValidOrder` hoặc `ValidationError`.
- Component `EnrichCustomer` nhận `ValidOrder` và tra cứu thông tin khách hàng.
- Component `RouteByRisk` chọn output port phù hợp.
- Component `PersistOrder` ghi dữ liệu vào storage.

Network có thể thay `PersistOrder` bằng một sink khác mà không phải viết lại logic validate hoặc enrich, miễn là contract giữa các port còn tương thích.

### 1.2. Network mô tả cấu trúc, component mô tả hành vi

Tách hai phần này giúp giảm coupling:
- Component định nghĩa hành vi xử lý packet.
- Network định nghĩa topology, wiring, cấu hình và cách triển khai.
- Runtime quản lý việc khởi chạy, kết nối, scheduling và dừng component.

Một component không nên tự tìm hoặc gọi trực tiếp component khác. Nếu component A gọi thẳng component B, network mất vai trò điều phối và component khó tái sử dụng.

## 2. Bốn khái niệm cốt lõi

### 2.1. Component

Component là một đơn vị xử lý độc lập. Một component tốt thường:
- Có một trách nhiệm dễ gọi tên.
- Nhận dữ liệu qua input port.
- Phát kết quả qua output port.
- Không phụ thuộc vào tên hoặc vị trí của component khác.
- Có cấu hình và lifecycle rõ.
- Có thể kiểm thử bằng packet đầu vào và packet đầu ra.

Ví dụ component `FilterByStatus` chỉ quyết định packet có thỏa điều kiện hay không. Nó không nên đồng thời mở database connection, gửi email và ghi audit nếu các hành vi đó có vòng đời và lỗi riêng.

Component có thể stateless hoặc giữ state. Nếu có state, cần quy định state thuộc một instance, một key hay toàn network; cách checkpoint và khôi phục state cũng phải rõ.

### 2.2. Port

Port là giao diện dữ liệu của component.

- Input port nhận packet.
- Output port phát packet.
- Port có tên, kiểu dữ liệu và contract.
- Một component có thể có nhiều input/output port.

~~~mermaid
flowchart LR
    I1(("orders")) --> C["Order validator"]
    I2(("policy")) --> C
    C --> O1(("accepted"))
    C --> O2(("rejected"))
~~~

Port names nên thể hiện ý nghĩa nghiệp vụ như `orders`, `policy`, `accepted`, `rejected`. Tên `input1` hoặc `output2` chỉ hữu ích trong code sinh tự động hoặc ví dụ rất nhỏ.

### 2.3. Information packet

Packet là đơn vị dữ liệu được chuyển qua connection. Nó có thể là:
- Một record.
- Một event.
- Một message.
- Một batch.
- Một control message như end-of-stream hoặc checkpoint marker.

Không nên nhầm packet với connection. Packet là dữ liệu di chuyển; connection là cơ chế truyền và lưu tạm packet.

Packet nên có contract về:
- Payload schema và version.
- Event ID/correlation ID.
- Key/partition.
- Timestamp và time domain.
- Metadata/headers.
- Kích thước tối đa.
- Error hoặc control type.

Nếu một component thay đổi payload, cần xác định metadata nào được giữ, đổi hoặc bổ sung.

### 2.4. Connection và buffer

Connection nối output port của component nguồn tới input port của component đích. Trong mô hình FBP cổ điển, connection thường có buffer FIFO hữu hạn để component gửi và nhận độc lập về thời gian.

~~~mermaid
flowchart LR
    P["Producer component"] --> OP(("output port"))
    OP --> Q[["Bounded FIFO buffer"]]
    Q --> IP(("input port"))
    IP --> C["Consumer component"]
~~~

Buffer tách tốc độ xử lý tức thời của producer và consumer:
- Nếu producer nhanh hơn, packet có thể chờ trong buffer.
- Nếu consumer nhanh hơn, consumer chờ packet tiếp theo.
- Khi buffer đầy, producer phải chờ hoặc áp dụng policy đã định nghĩa.
- Khi buffer rỗng, consumer chờ dữ liệu.

Buffer giúp component không cần gọi đồng bộ component kế tiếp. Nó cũng tạo ra giới hạn rõ ràng cho lượng dữ liệu đang chờ trong memory.

## 3. Cách network được thực thi

Một FBP runtime thường tạo component instance, nối port, rồi khởi chạy các process xử lý. Tùy runtime, mỗi component có thể chạy trên thread riêng, worker pool hoặc scheduler chung.

~~~mermaid
sequenceDiagram
    participant S as Source
    participant Q as Connection buffer
    participant F as Filter
    participant Q2 as Output buffer
    participant K as Sink

    S->>Q: put(packet)
    Q->>F: take(packet)
    F->>Q2: put(packet nếu hợp lệ)
    Q2->>K: take(packet)
    K->>K: xử lý và ghi kết quả
~~~

Điểm quan trọng là network biểu diễn dependency qua dữ liệu. Producer không cần biết consumer đã chạy trên thread nào. Consumer không cần biết packet được tạo từ API, file hay một component khác.

### 3.1. Độc lập về thời gian

Hai component nối với nhau qua buffer không cần chạy cùng lúc:
- Producer có thể phát packet trước.
- Consumer có thể nhận packet sau.
- Buffer giữ packet trong khoảng chênh lệch đó.

Đây là một dạng temporal decoupling. Nó giúp hấp thụ burst ngắn, nhưng không làm tăng throughput dài hạn nếu consumer luôn chậm hơn producer.

### 3.2. Scheduling và concurrency

Runtime cần quyết định:
- Component nào được chạy.
- Có bao nhiêu component chạy đồng thời.
- Component chờ input có chiếm worker không.
- Khi output buffer đầy, producer được block hay suspend.
- Khi component lỗi, network tiếp tục, restart hay dừng.

Một runtime có thể dùng blocking thread cho mỗi component; runtime khác dùng event loop hoặc cooperative scheduling. Mô hình network không buộc mọi implementation phải có cùng chiến lược scheduling.

### 3.3. Tránh phụ thuộc thứ tự không được bảo đảm

Nếu hai nhánh chạy đồng thời, thứ tự hoàn tất của chúng có thể thay đổi theo tải và scheduler. Nếu nghiệp vụ yêu cầu ordering:
- Ghi rõ ordering scope: global, per-partition hay per-key.
- Gắn sequence/version nếu cần.
- Dùng merge/join có quy tắc rõ.
- Không dựa vào timing tình cờ của thread.

## 4. Fan-out, fan-in và các kiểu ghép luồng

### 4.1. Fan-out: một nguồn, nhiều nhánh

Một output có thể phát packet sang nhiều nhánh:
- Gửi bản sao sang audit và analytics.
- Route dữ liệu theo loại.
- Tách một record thành nhiều record.
- Gửi thông báo tới nhiều hệ thống.

~~~mermaid
flowchart LR
    S["Source"] --> R["Router"]
    R --> A["Audit"]
    R --> B["Analytics"]
    R --> C["Notification"]
~~~

Cần xác định fan-out semantics:
- Mỗi packet được broadcast tới mọi nhánh hay chỉ một nhánh?
- Mỗi nhánh có buffer riêng không?
- Nếu một nhánh chậm, các nhánh khác có bị chặn không?
- Nếu một nhánh lỗi, có retry riêng hay fail toàn network?
- Có chấp nhận packet bị drop ở nhánh optional không?

Broadcast tới nhiều nhánh có thể làm tăng số packet và memory theo số nhánh. Nếu một nhánh bắt buộc nhưng chậm, network có thể bị backpressure theo nhánh đó.

### 4.2. Fan-in: nhiều nguồn, một nhánh

Fan-in ghép nhiều input stream vào một component:
- Merge các event từ nhiều partition.
- Kết hợp dữ liệu chính và reference data.
- Join order với customer profile.
- Aggregate kết quả từ nhiều worker.

Cần phân biệt:
- **Merge:** chuyển packet từ nhiều input theo một policy, không nhất thiết ghép payload.
- **Join:** kết hợp các packet có quan hệ theo key/time.
- **Aggregate:** tích lũy nhiều packet thành kết quả tổng hợp.

Một input nhanh có thể lấn át input chậm nếu không có fairness policy. Join có thể giữ state chờ packet tương ứng; phải giới hạn state và xác định timeout/late data.

### 4.3. Split, route và filter

| Phép ghép | Hành vi | Ví dụ |
| --- | --- | --- |
| Filter | Bỏ packet không thỏa điều kiện | Chỉ nhận order hợp lệ |
| Split | Một packet tạo nhiều packet | Tách order thành order lines |
| Route | Chọn một output theo điều kiện | Chuyển high-risk sang review |
| Broadcast | Gửi packet tới nhiều output | Audit và analytics |
| Merge | Hợp nhất nhiều luồng | Gom event từ nhiều source |
| Join | Ghép record theo key/time | Order + customer |
| Aggregate | Tích lũy theo key/window | Tổng doanh thu theo ngày |

Tên operator có thể khác nhau giữa công cụ, nhưng semantics cần được định nghĩa ở port/network contract.

## 5. Cycle và feedback loop

FBP network không nhất thiết chỉ là DAG. Một connection có buffer có thể tạo vòng lặp feedback:

~~~mermaid
flowchart LR
    I["Input"] --> P["Process"]
    P --> D["Decision"]
    D -->|retry| Q["Delay / retry queue"]
    Q --> P
    D -->|success| O["Output"]
~~~

Feedback hữu ích cho retry, điều khiển và xử lý lặp. Tuy nhiên, cycle cần quy tắc dừng:
- Số lần retry tối đa.
- Deadline hoặc TTL.
- Điều kiện kết thúc.
- Backoff.
- Duplicate handling.
- Policy khi queue đầy.

Nếu cycle chỉ phát packet mà không có điều kiện dừng, network có thể chạy vô hạn. Nếu component trong cycle chờ packet từ một port khác mà không packet nào có thể được tạo, graph có thể deadlock.

### 5.1. Deadlock trong network

Deadlock có thể xảy ra khi:
- Component A giữ tài nguyên trong lúc chờ packet từ B.
- Component B giữ tài nguyên trong lúc chờ packet từ A.
- Buffer đầy ở một cạnh khiến producer không thể phát packet giải phóng cạnh khác.
- Một join chờ đủ input nhưng upstream bị chặn do buffer cycle.

Cách giảm rủi ro:
- Không giữ lock/transaction khi chờ input không giới hạn.
- Giới hạn cycle và xác định initial/control packet nếu runtime yêu cầu.
- Kiểm thử graph với buffer nhỏ.
- Có timeout và cancellation cho operation bên ngoài.
- Quan sát queue occupancy và thời gian chờ theo port.

## 6. Flow control và backpressure

Buffer hữu hạn tạo một điểm điều tiết. Khi consumer chậm và buffer đầy, producer không thể tiếp tục ghi mà không áp dụng một policy.

| Policy | Hành vi khi buffer đầy | Khi phù hợp |
| --- | --- | --- |
| Block producer | Producer chờ tới khi có chỗ | Cần giữ packet và chấp nhận blocking |
| Suspend/yield | Runtime tạm dừng producer | Runtime hỗ trợ scheduling cooperative |
| Reject | Từ chối packet mới | Caller có thể retry hoặc báo overload |
| Drop newest | Bỏ packet mới | Dữ liệu mới ít quan trọng hơn |
| Drop oldest | Bỏ packet cũ | Ưu tiên trạng thái gần hiện tại |
| Spill to disk | Chuyển buffer sang storage | Cần hấp thụ burst dài và chấp nhận I/O |
| Throttle | Giảm tốc độ producer | Có thể điều khiển tốc độ source |

Không policy nào phù hợp với mọi dữ liệu. Drop chỉ an toàn khi contract cho phép mất packet. Với order/payment/ledger, thường phải giữ dữ liệu, reject có kiểm soát hoặc lưu bền vững.

### 6.1. Bounded buffer không đồng nghĩa với end-to-end backpressure

Một queue hữu hạn có thể block producer cục bộ. Nhưng nếu source bên ngoài vẫn tiếp tục gửi vào một queue không giới hạn ở trước network, memory vẫn tăng.

Backpressure end-to-end cần lan ngược tới nơi tạo dữ liệu hoặc tới boundary có thể kiểm soát:
- Pause/resume source.
- Propagate demand.
- Throttle poll rate.
- Giới hạn request in-flight.
- Reject sớm khi quá tải.

Reactive Streams định nghĩa protocol demand qua subscription/request để publisher biết subscriber có thể nhận bao nhiêu phần tử. Một BlockingQueue chỉ tạo backpressure bằng blocking tại điểm put; đó là cơ chế đơn giản hơn và có thể chiếm thread.

### 6.2. Chọn kích thước buffer

Buffer quá nhỏ:
- Producer thường xuyên bị block.
- Burst ngắn tạo latency.
- Throughput có thể giảm do context switching.

Buffer quá lớn:
- Giữ nhiều packet trong memory.
- Queueing latency tăng.
- Quá tải bị che giấu lâu hơn.
- Khi restart có thể mất nhiều công sức drain/replay.

Một cách ước lượng ban đầu là:

\[
bufferCapacity \approx arrivalRate \times burstDuration
\]

Ví dụ source có thể phát 500 packet/giây và cần hấp thụ burst 2 giây thì buffer ban đầu có thể thử ở mức 1.000 packet. Đây chỉ là điểm khởi đầu; cần load test, giới hạn byte và đo latency.

### 6.3. Đếm packet chưa đủ

Packet có kích thước khác nhau. Buffer 1.000 packet có thể dùng vài MB nếu mỗi packet nhỏ, nhưng có thể chiếm nhiều GB nếu packet chứa payload lớn. Cần giới hạn cả:
- Số packet.
- Tổng byte.
- Kích thước tối đa mỗi packet.
- Số packet đang xử lý ngoài queue.

## 7. Data contract giữa các port

Port là interface công khai của component. Contract nên mô tả:
- Tên và direction.
- Schema/type và version.
- Required/optional/null semantics.
- Units/precision.
- Event ID, business key và partition.
- Timestamp/time domain.
- Ordering guarantee.
- Cardinality/fan-out.
- Error channel.
- Delivery/retry semantics.
- Buffer capacity và flow-control behavior.

Ví dụ input port `orders` nhận `OrderEvent v2`, yêu cầu `eventId`, `orderId`, `eventTime`; output port `accepted` phát `AcceptedOrder v1`. Nếu output đổi amount từ minor currency unit sang decimal major unit, đó là thay đổi semantics cần migration/versioning dù tên field có thể giữ nguyên.

### 7.1. Port compatibility

Khi nối output port vào input port, graph builder nên kiểm tra:
1. Kiểu/schema có tương thích không?
2. Required field có được cung cấp không?
3. Units, precision và null semantics có khớp không?
4. Key/partition và timestamp có được giữ không?
5. Ordering/delivery có đáp ứng consumer không?
6. Cardinality và fan-out có phù hợp không?
7. Error output có được nối hoặc xử lý không?
8. Buffer/flow-control policy có đáp ứng tải không?

Nếu chưa tương thích, cần adapter tường minh như schema mapping, repartition, timestamp assignment hoặc deduplication. Không âm thầm cast hoặc bỏ metadata.

## 8. Error handling và recovery

Cần phân biệt lỗi dữ liệu và lỗi thực thi.

**Data error** là packet vi phạm contract hoặc rule nghiệp vụ:
- Thiếu field bắt buộc.
- Sai định dạng.
- Giá trị ngoài miền.
- Schema version không hỗ trợ.

Có thể phát packet sang error port, quarantine hoặc DLQ để xử lý sau.

**Execution error** là component hoặc dependency không thể tiếp tục:
- Database unavailable.
- Corrupted state.
- Out of memory.
- Executor bị shutdown.
- Network resource không thể khôi phục.

Tùy yêu cầu, runtime có thể retry component, restart một phần network hoặc dừng toàn graph.

### 8.1. Error port

Một error packet nên giữ đủ thông tin chẩn đoán:
- Original event ID hoặc reference.
- Component/port phát sinh lỗi.
- Error code/category.
- Attempt count.
- Timestamp.
- Correlation ID.
- Payload đã được lọc dữ liệu nhạy cảm.

Không gửi secret, token hoặc toàn bộ payload nhạy cảm vào log/DLQ.

### 8.2. Retry và idempotency

Retry có thể phát lại packet. Nếu component ghi database hoặc gọi payment API, side effect phải idempotent hoặc có dedupe key ổn định. Retry policy cần:
- Số lần thử tối đa.
- Backoff và jitter.
- Deadline.
- Phân loại transient/permanent error.
- Giữ event identity.
- Chống retry storm.

Không retry vô hạn một packet sai schema; packet đó cần quarantine hoặc dead-letter.

### 8.3. Durability và replay

FBP mô tả cách component nối và trao đổi packet; durability/checkpoint không tự xuất hiện chỉ vì network có buffer. Muốn phục hồi sau process crash, cần source replay, durable queue, checkpoint state và sink idempotency/transaction theo yêu cầu.

Ghi rõ:
- Packet nào đã được ACK.
- Offset/sequence đã commit.
- Buffer có được persist không.
- Component state có checkpoint không.
- Replay bắt đầu từ vị trí nào.
- Side effect có thể lặp hay không.

## 9. Lifecycle của component và network

Một component thường có lifecycle:
1. **Configure:** nhận config và port binding.
2. **Initialize:** tạo resource cục bộ.
3. **Start:** bắt đầu nhận packet.
4. **Process:** xử lý packet liên tục.
5. **Stop:** ngừng nhận packet mới và drain/cancel theo policy.
6. **Close:** giải phóng resource do component sở hữu.

Network lifecycle cần điều phối:
- Khởi tạo dependency theo thứ tự.
- Start source và consumer phù hợp để tránh producer ghi vào buffer mà không có consumer.
- Theo dõi component health.
- Propagate cancellation/shutdown.
- Chờ các component kết thúc.
- Đóng executor, client và connection theo ownership.

Một component dùng shared HTTP client chỉ mượn client; application/container sở hữu và đóng client. Component phải đóng response body của từng request sau khi đọc xong.

### 9.1. Graceful shutdown

Khi dừng network:
- Ngừng nhận input mới.
- Ngừng tạo retry/fan-out mới.
- Cho packet đang chờ được xử lý trong grace period.
- Ghi checkpoint/offset nếu runtime hỗ trợ.
- Hủy operation còn lại khi hết deadline.
- Đóng resource do network/component sở hữu.
- Shutdown executor thuộc runtime.

Nếu process bị kill đột ngột, callback cleanup không được bảo đảm chạy. Durable queue, lease/TTL và startup recovery cần xử lý resource mồ côi.

## 10. Quan sát và vận hành network

Một network cần quan sát cả flow và component.

Metric hữu ích:
- Packet in/out mỗi port.
- Queue depth và queue bytes.
- Queue wait time.
- Component processing latency.
- Input/output rate.
- Rejected/dropped packet.
- Retry/DLQ count.
- Active component/worker.
- Resource usage và connection pool.
- Checkpoint age/restore duration nếu có.

~~~mermaid
flowchart TD
    N["Network metrics"] --> P["Per-port throughput"]
    N --> Q["Queue depth / bytes"]
    N --> L["Processing latency"]
    N --> E["Error / retry / DLQ"]
    N --> R["Resource usage"]
    P --> A["Capacity and bottleneck analysis"]
    Q --> A
    L --> A
    E --> A
    R --> A
~~~

Dùng correlation ID hoặc event ID trong log/trace để truy vết một packet qua nhiều component. Tránh dùng ID duy nhất của từng packet làm metric label có cardinality cao.

## 11. Hệ sinh thái công cụ và framework

Các công cụ có thể cùng biểu diễn luồng xử lý nhưng khác nhau về mục tiêu, runtime và semantics. Không nên coi tất cả là cùng một FBP engine.

### 11.1. Node-RED

Node-RED là môi trường lập trình flow trực quan dựa trên node và wire, thường dùng để kết nối API, thiết bị, sự kiện và dịch vụ. Người dùng ghép node qua editor, cấu hình message flow và triển khai runtime Node.js.

Phù hợp khi:
- Tích hợp API/IoT hoặc automation theo event.
- Muốn quan sát và chỉnh flow bằng giao diện trực quan.
- Logic cần thay đổi nhanh bởi nhóm tích hợp.

Cần lưu ý:
- Quản lý credential và quyền truy cập editor.
- Kiểm soát version/export flow.
- Xác định cách xử lý message khi node chậm hoặc lỗi.
- Theo dõi context/state và persistence.

### 11.2. Apache NiFi

Apache NiFi tập trung vào dataflow automation: nhận, route, transform, buffer và chuyển dữ liệu giữa các hệ thống. Flow được xây từ processor, connection, relationship và process group.

Phù hợp khi:
- Ingest dữ liệu từ nhiều source.
- Route và transform file/message.
- Cần quản lý flow, queue, provenance và vận hành pipeline.
- Muốn cấu hình backpressure threshold và prioritization trên connection.

Cần lưu ý:
- Queue có thể tích lũy dữ liệu; phải cấu hình threshold và retention.
- Processor cần được chọn theo throughput và resource profile.
- Cluster, security policy và provenance storage cần được vận hành đúng.

### 11.3. NoFlo

NoFlo là runtime JavaScript theo triết lý flow-based programming. Network được mô tả bằng các component có port, sau đó wiring thành graph. Nó gần với mô hình FBP cổ điển và hữu ích để học cách tách component khỏi network.

Phù hợp khi:
- Xây network JavaScript theo component/port.
- Muốn biểu diễn logic bằng graph.
- Cần thử nghiệm kiến trúc FBP và component reuse.

Cần kiểm tra khả năng tương thích với runtime/dependency và yêu cầu vận hành của dự án trước khi chọn cho hệ thống production.

### 11.4. Spring Integration

Spring Integration cung cấp mô hình integration flow cho ứng dụng Java/Spring thông qua message, channel, endpoint, transformer, router, filter và aggregator.

Phù hợp khi:
- Ứng dụng đã dùng Spring.
- Cần kết nối message broker, file, HTTP và service.
- Muốn định nghĩa integration flow trong Java/configuration.
- Cần kết hợp message channel với enterprise integration patterns.

Nó có nhiều ý tưởng gần FBP, nhưng runtime semantics phụ thuộc channel, executor, endpoint và configuration cụ thể.

### 11.5. Apache Camel

Apache Camel là framework tích hợp hệ thống dựa trên route và enterprise integration patterns. Route mô tả message đi qua endpoint, processor, filter, splitter, aggregator và error handler.

Phù hợp khi:
- Kết nối nhiều protocol/system.
- Dùng route DSL để mô tả message flow.
- Cần enterprise integration patterns và component ecosystem phong phú.

Camel là framework routing/integration theo route; không nên mặc định mọi route có cùng semantics với FBP component network hoặc Reactive Streams demand.

### 11.6. Akka Streams và Apache Pekko Streams

Akka Streams và Apache Pekko Streams xây dựng stream graph với source, flow và sink. Chúng dựa trên Reactive Streams semantics, có materialization và backpressure giữa các stage.

Phù hợp khi:
- Xử lý stream liên tục.
- Cần điều tiết demand end-to-end.
- Ghép graph bất đồng bộ với buffer, throttle, map, merge và broadcast.
- Muốn kiểm soát materialized resource và lifecycle của stream.

Đây là hệ sinh thái stream processing theo graph, gần FBP ở cách nối stage nhưng có protocol demand/backpressure rõ ràng. Khi chọn implementation, cần cân nhắc runtime, phiên bản, license và hệ sinh thái deployment hiện tại.

### 11.7. So sánh nhanh

| Công cụ/framework | Mô hình chính | Trường hợp sử dụng nổi bật |
| --- | --- | --- |
| Node-RED | Visual node/wire flows | IoT, API integration, automation |
| Apache NiFi | Processor/connection dataflow | Ingestion, routing, data movement |
| NoFlo | JavaScript FBP components/networks | FBP architecture và component reuse |
| Spring Integration | Message channels/endpoints/flows | Java/Spring integration |
| Apache Camel | Routes và integration patterns | Protocol/system integration |
| Akka/Pekko Streams | Reactive stream graphs | Async stream processing, backpressure |

### 11.8. Chọn công cụ theo yêu cầu

Hãy bắt đầu từ yêu cầu hệ thống:
- Cần giao diện trực quan để vận hành flow? Xem Node-RED hoặc NiFi.
- Cần ingestion, routing và provenance? Xem NiFi.
- Cần FBP component/network rõ ràng trong JavaScript? Xem NoFlo.
- Đang xây ứng dụng Spring? Xem Spring Integration.
- Cần kết nối nhiều protocol bằng route patterns? Xem Camel.
- Cần stream graph với demand/backpressure? Xem Akka/Pekko Streams.

Ngoài feature, cần đánh giá:
- Kỹ năng của team.
- Tích hợp với hệ thống hiện có.
- Throughput, latency và memory.
- Failure/retry semantics.
- Security và secret management.
- Observability và debugging.
- Deployment, scaling và upgrade.
- License, support và cộng đồng.

## 12. Java 17: xây network nhỏ bằng bounded BlockingQueue

Ví dụ này mô phỏng FBP bằng ba component chạy đồng thời:
- `Source` phát số nguyên.
- `EvenFilter` chỉ chuyển số chẵn.
- `Sink` nhận và in kết quả.

Mỗi connection là một `ArrayBlockingQueue` hữu hạn. Packet `END` báo kết thúc luồng. Khi queue đầy, `put()` block producer; khi queue rỗng, `take()` block consumer. Đây là flow control bằng blocking queue ở mức đơn giản.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CompletionService;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.function.Consumer;
import java.util.function.Predicate;

public final class FlowBasedNetwork {
    enum Kind {
        DATA,
        END
    }

    record Packet<T>(Kind kind, T value) {
        Packet {
            Objects.requireNonNull(kind);
            if (kind == Kind.DATA) {
                Objects.requireNonNull(value);
            } else if (value != null) {
                throw new IllegalArgumentException(
                    "END packet cannot carry a value"
                );
            }
        }

        static <T> Packet<T> data(T value) {
            return new Packet<>(Kind.DATA, value);
        }

        static <T> Packet<T> end() {
            return new Packet<>(Kind.END, null);
        }
    }

    interface Component {
        void run() throws InterruptedException;
    }

    static final class Source implements Component {
        private final BlockingQueue<Packet<Integer>> output;
        private final int count;

        Source(BlockingQueue<Packet<Integer>> output, int count) {
            this.output = Objects.requireNonNull(output);
            this.count = count;
        }

        @Override
        public void run() throws InterruptedException {
            for (int value = 1; value <= count; value++) {
                output.put(Packet.data(value));
            }
            output.put(Packet.end());
        }
    }

    static final class EvenFilter implements Component {
        private final BlockingQueue<Packet<Integer>> input;
        private final BlockingQueue<Packet<Integer>> output;
        private final Predicate<Integer> predicate;

        EvenFilter(
                BlockingQueue<Packet<Integer>> input,
                BlockingQueue<Packet<Integer>> output,
                Predicate<Integer> predicate) {
            this.input = Objects.requireNonNull(input);
            this.output = Objects.requireNonNull(output);
            this.predicate = Objects.requireNonNull(predicate);
        }

        @Override
        public void run() throws InterruptedException {
            while (true) {
                Packet<Integer> packet = input.take();

                if (packet.kind() == Kind.END) {
                    output.put(Packet.end());
                    return;
                }

                if (predicate.test(packet.value())) {
                    output.put(packet);
                }
            }
        }
    }

    static final class Sink implements Component {
        private final BlockingQueue<Packet<Integer>> input;
        private final Consumer<Integer> consumer;

        Sink(
                BlockingQueue<Packet<Integer>> input,
                Consumer<Integer> consumer) {
            this.input = Objects.requireNonNull(input);
            this.consumer = Objects.requireNonNull(consumer);
        }

        @Override
        public void run() throws InterruptedException {
            while (true) {
                Packet<Integer> packet = input.take();

                if (packet.kind() == Kind.END) {
                    return;
                }

                consumer.accept(packet.value());
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Packet<Integer>> sourceToFilter =
            new ArrayBlockingQueue<>(4);

        BlockingQueue<Packet<Integer>> filterToSink =
            new ArrayBlockingQueue<>(4);

        List<Component> network = List.of(
            new Source(sourceToFilter, 20),
            new EvenFilter(sourceToFilter, filterToSink, value -> value % 2 == 0),
            new Sink(filterToSink, value -> System.out.println("received=" + value))
        );

        ExecutorService workers = Executors.newFixedThreadPool(network.size());
        CompletionService<Void> completion =
            new ExecutorCompletionService<>(workers);
        List<Future<Void>> tasks = new ArrayList<>();

        try {
            for (Component component : network) {
                tasks.add(completion.submit(() -> {
                    component.run();
                    return null;
                }));
            }

            for (int i = 0; i < network.size(); i++) {
                completion.take().get();
            }
        } catch (ExecutionException error) {
            tasks.forEach(task -> task.cancel(true));
            workers.shutdownNow();
            throw new IllegalStateException(
                "A network component failed",
                error.getCause()
            );
        } catch (InterruptedException error) {
            tasks.forEach(task -> task.cancel(true));
            workers.shutdownNow();
            Thread.currentThread().interrupt();
            throw error;
        } finally {
            workers.shutdown();
            try {
                if (!workers.awaitTermination(5, TimeUnit.SECONDS)) {
                    workers.shutdownNow();
                }
            } catch (InterruptedException error) {
                workers.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }
}
~~~

### 12.1. Đọc network

`Source`, `EvenFilter` và `Sink` chỉ biết các queue tương ứng với port của chúng. Chúng không gọi trực tiếp nhau. Network tạo hai connection và khởi chạy ba component.

`Source` phát packet vào queue thứ nhất. `EvenFilter` đọc packet, kiểm tra predicate rồi phát packet hợp lệ sang queue thứ hai. `Sink` nhận packet và xử lý. Packet `END` đi qua filter để báo sink dừng.

### 12.2. Vì sao queue có capacity 4?

Capacity nhỏ làm flow control dễ quan sát:
- Nếu filter xử lý chậm, queue đầu có thể đầy.
- Khi queue đầy, `Source.put()` phải chờ.
- Khi sink chậm, queue thứ hai có thể đầy và filter phải chờ.
- Khi consumer đọc packet, producer mới tiếp tục.

Trong hệ thống thật, capacity phải được chọn theo packet size, burst, throughput và latency. Ví dụ này đếm packet, chưa giới hạn byte.

### 12.3. Ví dụ chưa phải runtime production

Đoạn code minh họa cấu trúc network và blocking buffer. Một runtime production còn cần:
- Typed port registry và kiểm tra kết nối.
- Component configuration/schema validation.
- Error port, retry và dead-letter.
- Cancellation token và deadline.
- Metrics queue depth, byte size và processing latency.
- Durable source/queue/checkpoint nếu cần replay.
- Quản lý resource ownership và graceful shutdown.
- Chính sách fan-out/fan-in và fairness.

`END` là control packet cho một connection đơn. Với nhiều producer hoặc nhiều partition, cần xác định số control packet, cách merge và điều kiện kết thúc toàn network; không dùng một sentinel đơn lẻ nếu có thể làm consumer kết thúc trước khi các producer khác phát xong.

## 13. Kiểm thử network và component

Kiểm thử component riêng:
- Packet hợp lệ cho output mong đợi.
- Packet không hợp lệ đi đúng error path.
- Component không sửa payload immutable ngoài contract.
- Component kết thúc đúng khi nhận control packet.
- Resource được đóng khi success/failure.

Kiểm thử network:
- Wiring đúng port.
- Schema/type compatibility.
- Producer nhanh hơn consumer.
- Buffer đầy và rỗng.
- Fan-out một nhánh lỗi.
- Fan-in với input đến lệch tốc độ.
- Cycle có điều kiện dừng.
- Cancellation khi một component bị treo.
- Retry không tạo duplicate side effect.
- Restart/replay từ checkpoint nếu runtime hỗ trợ.

Không chỉ kiểm tra output cuối. Cần kiểm tra queue occupancy, packet bị reject/drop và trạng thái component khi lỗi.

## 14. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Component gọi trực tiếp component khác | Coupling và khó tái sử dụng | Giao tiếp qua port/connection |
| Port không có schema contract | Nối nhầm kiểu hoặc units | Khai báo type, version và semantics |
| Dùng queue không giới hạn | Heap tăng khi consumer chậm | Bounded buffer và admission control |
| Cho rằng bounded queue là backpressure end-to-end | Source bên ngoài vẫn có thể tích lũy dữ liệu | Propagate demand/pause/throttle tới source |
| Không xác định fan-out semantics | Packet bị mất hoặc nhân đôi ngoài dự kiến | Chọn broadcast, route hay split rõ ràng |
| Join không giới hạn state | Memory tăng theo input lệch nhịp | Key/window/timeout và state retention |
| Cycle không có điều kiện dừng | Network chạy vô hạn | Retry limit, TTL và termination rule |
| Retry packet không idempotent | Side effect lặp | Event ID và dedupe/transaction |
| Dùng một sentinel cho nhiều producer | Consumer kết thúc quá sớm | End marker theo producer/partition hoặc completion barrier |
| Đóng shared client trong component borrower | Component khác bị lỗi | Application/container giữ ownership |
| Không quan sát queue | Không thấy bottleneck cho tới khi quá tải | Queue depth, bytes, wait và latency metrics |
| Coi FBP buffer là durable log | Mất packet khi process crash | Durable queue/checkpoint/replay riêng |

## 15. Bài tập tự luyện

**Bài 1 — Phân biệt component và network.**

Một component chuẩn hóa địa chỉ được dùng trong hai ứng dụng có topology khác nhau. Phần nào cần tái sử dụng?

*Gợi ý:* Tái sử dụng component và port contract; mỗi network tự định nghĩa connection và topology.

**Bài 2 — Thiết kế port.**

Component `RiskCheck` cần nhận order và policy, phát approved hoặc rejected. Hãy định nghĩa input/output port và schema tối thiểu.

*Gợi ý:* Hai input `orders`, `policy`; hai output `approved`, `rejected`; giữ event ID, order ID, timestamp và error code.

**Bài 3 — Buffer sizing.**

Producer phát 200 packet/giây và cần hấp thụ burst 3 giây. Buffer ban đầu nên thử ở mức bao nhiêu packet?

*Gợi ý:* 200 × 3 = 600 packet, sau đó load test và kiểm tra byte budget.

**Bài 4 — Backpressure.**

Queue của một nhánh đầy nhưng source vẫn tiếp tục nhận message. Vì sao bounded queue chưa đủ?

*Gợi ý:* Cần lan flow control về source hoặc boundary nhận dữ liệu; nếu upstream queue không giới hạn, memory vẫn tăng.

**Bài 5 — Fan-out.**

Một packet phải được gửi tới audit và analytics. Analytics bị chậm. Cần quyết định những policy nào?

*Gợi ý:* Buffer riêng, nhánh bắt buộc/optional, block/reject/drop/spill và cách xử lý lỗi từng nhánh.

**Bài 6 — Cycle.**

Một network retry packet khi API lỗi. Điều kiện nào ngăn retry vô hạn?

*Gợi ý:* Attempt limit, deadline, exponential backoff, phân loại transient error và DLQ.

**Bài 7 — Tool selection.**

Team cần ingest file, route, transform và theo dõi provenance qua giao diện vận hành. Công cụ nào đáng đánh giá đầu tiên?

*Gợi ý:* Apache NiFi phù hợp với dataflow automation và provenance; vẫn cần kiểm tra throughput, security và deployment.

**Bài 8 — FBP và Reactive Streams.**

Một pipeline cần xử lý stream liên tục và demand được truyền ngược qua các stage. Điểm nào cần xem xét khi chọn Akka/Pekko Streams thay một network dùng BlockingQueue?

*Gợi ý:* Reactive Streams có protocol demand/backpressure; BlockingQueue block thread tại cạnh và không tự truyền demand xuyên suốt mọi source.

## Kết luận

Flow-based programming mô hình hóa ứng dụng thành network của các component nối với nhau qua port và connection. Packet di chuyển qua buffer giúp các component độc lập về thời gian và có thể chạy đồng thời. Network định nghĩa topology; component tập trung vào một trách nhiệm và có thể được tái sử dụng.

Để network ổn định, cần có contract rõ cho port/packet, buffer hữu hạn, policy fan-in/fan-out, flow control, error/retry, lifecycle và observability. Queue hữu hạn chỉ tạo blocking flow control cục bộ; backpressure end-to-end cần được truyền tới source hoặc dùng protocol demand như Reactive Streams. Khi chọn công cụ, hãy căn cứ vào kiểu tích hợp, yêu cầu vận hành, durability, throughput và semantics thực tế thay vì chỉ dựa vào giao diện graph trực quan.
