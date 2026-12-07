# Ngôn ngữ dataflow và công cụ lập trình trực quan

## Mục tiêu bài học

Trong **Dataflow Programming**, chương trình được mô tả bằng các phép tính và quan hệ phụ thuộc dữ liệu. Một operator chỉ có thể thực thi khi dữ liệu đầu vào cần thiết đã sẵn sàng; kết quả của nó được truyền tới operator phụ thuộc. Cách biểu diễn này có thể xuất hiện dưới dạng ngôn ngữ lập trình chuyên biệt, sơ đồ trực quan, workflow analytics hoặc API xây dựng graph.

Hệ sinh thái dataflow khá rộng. Có ngôn ngữ đồng bộ như Lustre, môi trường lập trình đồ họa như LabVIEW, công cụ flow-based như Node-RED và Apache NiFi, workflow phân tích như KNIME và Orange, cùng các API/runtime phân tán như Apache Beam và Apache Flink. Chúng cùng sử dụng ý tưởng về graph và luồng dữ liệu, nhưng khác nhau về semantics, cách lập lịch, state, độ tin cậy và môi trường triển khai.

Sau bài học, người học có thể:

- Phân biệt ngôn ngữ dataflow, mô hình flow-based, công cụ lập trình trực quan và runtime thực thi.
- Giải thích cách node, port, wire/edge và dependency biểu diễn chương trình.
- Nhận diện các semantics như push/pull, synchronous/asynchronous, batch/stream và event-time.
- So sánh các hệ sinh thái tiêu biểu: Lustre/Signal, LabVIEW, Node-RED, Apache NiFi, KNIME, Orange, Beam và Flink.
- Chọn công cụ theo loại dữ liệu, latency, throughput, state, backpressure và deployment.
- Thiết kế graph có kiểu dữ liệu, nhánh lỗi, state và quan sát vận hành rõ ràng.
- Quản lý version, test, cấu hình, credential và triển khai flow an toàn.
- Tránh nhầm lẫn giữa visual editor, execution engine và giao thức truyền dữ liệu.

## 1. Dataflow language và visual programming là gì?

Một chương trình dataflow có thể được biểu diễn bằng graph:

\[
G = (V, E)
\]

Trong đó V là các node thực hiện phép tính, còn E là các cạnh truyền dữ liệu hoặc biểu diễn dependency. Node có thể là hàm, operator, actor, processor, widget hoặc một khối tính toán chuyên biệt. Cạnh có thể truyền record, batch, tensor, event hoặc giá trị trung gian.

~~~mermaid
flowchart LR
    S["Source"] --> V["Validate"]
    V --> T["Transform"]
    T --> A["Aggregate"]
    A --> O["Output"]
~~~

Thay vì mô tả từng lệnh theo thứ tự tuần tự, người thiết kế mô tả dữ liệu cần đi qua những phép tính nào và quan hệ phụ thuộc giữa chúng. Runtime quyết định khi nào node đủ điều kiện chạy, node nào có thể chạy song song và dữ liệu được buffer hoặc chuyển tiếp ra sao.

### Ngôn ngữ dataflow

Ngôn ngữ dataflow cung cấp cú pháp hoặc quy tắc chính thức để mô tả graph, dependency và semantics thực thi. Ngôn ngữ có thể:

- Dùng biểu thức và khai báo kết nối thay vì vòng lặp điều khiển tường minh.
- Mô tả stream có clock, event hoặc token.
- Khai báo node, port, channel và kiểu dữ liệu.
- Cho phép compiler phân tích dependency và sinh lịch thực thi.
- Ràng buộc thời gian, đồng bộ hoặc tính xác định.

Lustre và Signal là các ví dụ về ngôn ngữ dataflow đồng bộ được dùng để mô tả hệ thống reactive theo thời gian. Chúng không phải công cụ kéo-thả tổng quát cho mọi loại workflow.

### Visual dataflow programming

Visual programming biểu diễn chương trình bằng node và kết nối trên canvas. Người dùng kéo node vào sơ đồ, cấu hình thuộc tính và nối output port với input port. Sơ đồ trở thành một cách trực quan để tạo hoặc chỉnh sửa chương trình.

Ví dụ:

~~~mermaid
flowchart TD
    I["Input event"] --> F["Filter valid"]
    F --> M["Map fields"]
    M --> B{"Branch"}
    B --> D["Database"]
    B --> N["Notification"]
~~~

Visual editor giúp nhìn thấy luồng dữ liệu và cấu trúc phụ thuộc. Tuy nhiên, sơ đồ đẹp không tự bảo đảm graph có semantics đúng, có backpressure hoặc phục hồi được sau lỗi.

### Flow-based programming

Flow-based programming (FBP) xem chương trình là mạng các process độc lập giao tiếp bằng message qua các connection có buffer. Process thường có input port và output port; network definition nối các port thành hệ thống.

Một số công cụ hiện đại dùng cách tiếp cận gần với FBP nhưng có thể bổ sung event handling, workflow orchestration hoặc data integration. Không phải mọi visual workflow đều là FBP theo nghĩa học thuật chặt chẽ.

### Bốn khái niệm cần phân biệt

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Dataflow language/model | Định nghĩa cách mô tả dependency và semantics | Lustre, Signal |
| Visual editor | Giao diện tạo và sửa graph | LabVIEW, Node-RED editor, KNIME |
| Workflow/flow runtime | Thực thi node, queue, schedule và state | Node-RED runtime, NiFi runtime |
| Distributed processing API/runtime | Mô tả và thực thi graph trên nhiều máy | Apache Beam SDK/runners, Apache Flink |

Một sản phẩm có thể bao gồm nhiều lớp. Ví dụ một công cụ vừa có editor trực quan vừa có runtime. Khi đánh giá, hãy hỏi rõ phần nào định nghĩa graph, phần nào thực thi graph và phần nào lưu trữ trạng thái.

## 2. Cách một visual dataflow graph hoạt động

### Node và operator

Node đại diện cho một phép tính hoặc hành động:

- Đọc dữ liệu từ source.
- Kiểm tra schema hoặc điều kiện.
- Chuyển đổi field.
- Gọi API hoặc truy vấn database.
- Nhóm và tổng hợp dữ liệu.
- Ghi kết quả hoặc phát event.

Node nên có một trách nhiệm dễ hiểu. Một node thực hiện quá nhiều việc làm graph khó kiểm thử, quan sát và tái sử dụng.

### Port và type

Port xác định dữ liệu đi vào hoặc đi ra node. Port có thể có kiểu tĩnh, schema hoặc chỉ có contract được kiểm tra lúc chạy.

Ví dụ một node Normalize có:

~~~text
Input:
  RawOrder

Output:
  NormalizedOrder
  ValidationError
~~~

Nếu output của node A không tương thích với input node B, graph cần một adapter hoặc transformation rõ ràng. Không nên dựa vào ép kiểu ngầm hoặc giả định về field.

### Edge, connection và channel

Edge biểu diễn quan hệ truyền dữ liệu giữa hai port. Tùy runtime, edge có thể là:

- Lời gọi trực tiếp hoặc dependency trong cùng process.
- Queue trong memory.
- Message channel.
- Network connection.
- Partitioned stream hoặc durable log.

Edge cần contract về type, ordering, capacity, delivery, timeout và error propagation. Cùng một sơ đồ node nhưng thay edge từ synchronous call sang buffered queue có thể thay đổi concurrency và failure behavior.

### Dependency và scheduling

Trong graph phụ thuộc dữ liệu, node có thể chạy khi input cần thiết đã sẵn sàng. Hai node không có dependency với nhau có thể chạy đồng thời nếu runtime và tài nguyên cho phép.

~~~mermaid
flowchart TD
    A["Read A"] --> C["Join"]
    B["Read B"] --> C
    C --> D["Calculate"]
~~~

Node Calculate phải đợi cả A và B theo semantics của Join. Nhưng Read A và Read B có thể bắt đầu đồng thời.

### State trong graph

Một số node không chỉ biến đổi từng record độc lập mà còn giữ state:

- Counter hoặc accumulator.
- Window aggregation.
- Cache hoặc lookup state.
- Join state giữa hai stream.
- Model hoặc session state.

State cần owner, key, lifecycle, checkpoint và quy tắc phục hồi. Visual editor có thể chỉ hiển thị một node Aggregate, nhưng runtime phải quản lý state bên dưới.

## 3. Các semantics cần đọc trước khi chọn công cụ

Tên sản phẩm hoặc hình thức canvas không nói đủ cách chương trình chạy. Cần xem các semantics sau.

### Push và pull

| Mô hình | Cách hoạt động | Ví dụ |
|---|---|---|
| Push | Producer phát dữ liệu khi có event hoặc khi sẵn sàng | Event callback, message delivery |
| Pull | Consumer yêu cầu dữ liệu tiếp theo | Iterator, demand request |
| Hybrid | Runtime phối hợp push nội bộ và pull/demand ở ranh giới | Nhiều stream runtime |

Push dễ phản ứng nhanh với event nhưng cần kiểm soát khi producer nhanh hơn consumer. Pull cho consumer quyền điều tiết tốc độ, nhưng có thể cần polling hoặc protocol demand.

### Synchronous và asynchronous

Synchronous node thường hoàn tất lời gọi trước khi caller tiếp tục. Asynchronous node có thể trả về trước khi operation hoàn tất và thông báo kết quả sau.

Async không tự động có nghĩa là parallel. Cần biết executor, scheduler và resource pool nào thực thi node.

### Batch và stream

- Batch xử lý tập dữ liệu hữu hạn, thường có điểm bắt đầu/kết thúc rõ.
- Stream xử lý dữ liệu liên tục hoặc không xác định trước thời điểm kết thúc.
- Một số hệ thống hỗ trợ cả hai, nhưng semantics về window, state, replay và completion vẫn cần được khai báo.

### Event time và processing time

Event time là thời điểm sự kiện xảy ra theo timestamp của dữ liệu. Processing time là thời điểm runtime xử lý event. Với dữ liệu đến muộn hoặc nhiều timezone, hai loại thời gian có thể khác nhau.

### Backpressure và buffering

Hãy xác định:

- Buffer nằm ở node hay edge?
- Capacity được giới hạn theo record, byte hay cả hai?
- Khi đầy thì producer block, pause, reject, spill hay drop?
- Consumer demand có được truyền ngược upstream không?
- Retry queue có bounded không?

Một visual graph có nhiều connection không có nghĩa mỗi connection có backpressure đúng. Phải đọc semantics runtime.

### Delivery và failure

Kiểm tra runtime có hỗ trợ hoặc yêu cầu ứng dụng tự xây dựng:

- At-most-once, at-least-once hoặc transaction semantics.
- Retry, dead-letter và replay.
- Checkpoint và state recovery.
- Idempotent sink.
- Cancellation và graceful shutdown.
- Error route theo record hay fail toàn graph.

## 4. Ngôn ngữ dataflow đồng bộ: Lustre và Signal

### Lustre

Lustre là ngôn ngữ dataflow đồng bộ dùng để mô tả hệ thống reactive. Chương trình được mô hình hóa bằng các dòng giá trị theo logical clock; các phép tính xác định quan hệ giữa giá trị ở các bước thời gian.

Đặc điểm:

- Dữ liệu được mô tả như các stream đồng bộ.
- Node/operation định nghĩa quan hệ giữa các stream.
- Clock và sampling là thành phần quan trọng của semantics.
- Compiler có thể phân tích tính xác định và dependency.
- Phù hợp với hệ thống điều khiển/reactive có yêu cầu thời gian và độ tin cậy cao.

Lustre thường được nhắc đến trong hệ sinh thái phát triển hệ thống nhúng và safety-critical. Đây là ngôn ngữ có semantics chuyên biệt; không nên coi nó tương đương một workflow editor kéo-thả thông thường.

### Signal

Signal là một ngôn ngữ dataflow đồng bộ/polychronous, cho phép mô tả các stream có clock và quan hệ đồng bộ khác nhau. Nó hữu ích khi hệ thống có nhiều hoạt động theo nhịp hoặc điều kiện thời gian khác nhau.

Các khái niệm quan trọng gồm:

- Stream giá trị.
- Clock và điều kiện hiện diện của dữ liệu.
- Quan hệ đồng bộ giữa stream.
- Phép biến đổi và kết hợp stream.

### Khi nào cần synchronous dataflow language?

- Hệ thống điều khiển có chu kỳ rõ ràng.
- Cần phân tích timing và tính xác định.
- Muốn compiler hỗ trợ kiểm tra dependency.
- Lỗi thời gian hoặc thứ tự có thể gây hậu quả nghiêm trọng.

Nếu bài toán là orchestration API hoặc data integration linh hoạt, một workflow runtime thường phù hợp hơn ngôn ngữ đồng bộ chuyên biệt.

## 5. LabVIEW: lập trình đồ họa theo dataflow

**LabVIEW** của National Instruments là môi trường lập trình đồ họa, trong đó chương trình thường được xây dựng bằng block diagram và wire.

### Mô hình thực thi

- Function hoặc subVI là node.
- Wire truyền dữ liệu và thể hiện dependency.
- Node có thể thực thi khi dữ liệu đầu vào cần thiết đã sẵn sàng.
- Các node độc lập có thể được runtime thực thi song song khi điều kiện cho phép.
- Shift register và loop hỗ trợ state qua các vòng lặp.

### Điểm mạnh

- Trực quan với đo lường, điều khiển thiết bị và instrumentation.
- Tích hợp phần cứng, acquisition và visualization trong cùng môi trường.
- Dễ quan sát luồng tín hiệu và dependency.
- Phù hợp với kỹ sư cần nối phần mềm với thiết bị vật lý.

### Điểm cần lưu ý

- Graph lớn có thể khó đọc nếu bố cục và subVI không được tổ chức.
- State, race condition và timing vẫn cần thiết kế cẩn thận.
- Phụ thuộc driver, thiết bị, runtime và phiên bản môi trường.
- Cần xác minh khả năng deterministic real-time theo đúng target và cấu hình; một block diagram thông thường không tự bảo đảm deadline cứng.

### Ví dụ sử dụng

Một hệ thống đo nhiệt độ có thể gồm:

~~~mermaid
flowchart LR
    D["DAQ device"] --> C["Convert voltage to temperature"]
    C --> F["Filter noise"]
    F --> T["Threshold check"]
    T --> V["Display / log"]
    T --> A["Alarm output"]
~~~

Các phép tính độc lập có thể được bố trí song song, nhưng alarm và logging cần quy định rõ thứ tự, buffer và xử lý lỗi thiết bị.

## 6. Node-RED: flow-based programming cho event và integration

**Node-RED** là công cụ flow-based programming với editor trên trình duyệt và runtime dựa trên Node.js. Người dùng nối các node thành flow để xử lý message và tích hợp hệ thống.

### Thành phần cơ bản

- Node nhận, xử lý hoặc phát message.
- Wire nối output của node này tới input của node khác.
- Message thường là object JavaScript, phổ biến có field payload cùng metadata.
- Context có thể lưu state theo node, flow hoặc phạm vi rộng hơn.
- Runtime điều phối node và message.

### Ví dụ flow

~~~mermaid
flowchart LR
    M["MQTT input"] --> P["Parse sensor payload"]
    P --> V["Validate"]
    V -->|valid| C["Convert units"]
    V -->|invalid| E["Error output"]
    C --> R["Route by device"]
    R --> D["Database"]
    R --> A["Alert"]
~~~

### Điểm mạnh

- Nhanh dựng prototype và tích hợp API, MQTT, HTTP, database hoặc thiết bị.
- Có thể tạo flow bằng cách nối node thay vì viết toàn bộ plumbing.
- Dễ quan sát message đi qua các node khi debug.
- Hệ sinh thái node mở rộng cho nhiều integration.

### Điểm cần lưu ý

- Node cộng đồng có chất lượng, bảo trì và security khác nhau.
- Context hoặc state trong memory cần policy persistence nếu cần qua restart.
- Flow phức tạp cần version control, test và review như code.
- Không nên đưa credential trực tiếp vào flow export hoặc log.
- Phải xác định hành vi khi node chậm, lỗi hoặc message bị phát lại.

Node-RED phù hợp với integration và event-driven automation ở mức nhẹ đến trung bình. Nếu cần xử lý phân tán quy mô lớn, stateful event-time processing hoặc checkpoint mạnh, cần đánh giá runtime chuyên dụng.

## 7. Apache NiFi: dataflow automation và data provenance

**Apache NiFi** là nền tảng tự động hóa luồng dữ liệu. Người dùng thiết kế flow bằng processor và connection; runtime điều phối FlowFile qua các bước xử lý.

### Thành phần

- **Processor:** thực hiện ingest, route, transform, enrich hoặc deliver dữ liệu.
- **FlowFile:** đơn vị dữ liệu được chuyển qua flow, gồm content và attributes.
- **Connection:** queue giữa các processor.
- **Controller Service:** dịch vụ dùng chung như connection/configuration cho nhiều processor.
- **Process Group:** nhóm flow để tổ chức, tái sử dụng và quản lý.
- **Provenance:** lịch sử sự kiện xử lý của FlowFile để hỗ trợ truy vết.

### Backpressure

Connection có thể được cấu hình ngưỡng backpressure theo số FlowFile và/hoặc kích thước dữ liệu. Khi đạt ngưỡng, processor upstream bị hạn chế phát thêm vào connection đó. Điều này giúp ngăn backlog tăng vô hạn trong flow.

### Điểm mạnh

- Thiết kế data ingestion và routing bằng canvas.
- Queue giữa processor làm rõ ranh giới buffering.
- Provenance giúp truy vết dữ liệu qua các bước.
- Có thể quản lý flow, parameter và controller service theo nhóm.
- Hỗ trợ nhiều kiểu source/sink và integration.

### Điểm cần lưu ý

- Queue/backpressure threshold cần được sizing theo throughput và storage.
- FlowFile provenance và content repository cần dung lượng, retention và vận hành phù hợp.
- Clustered deployment cần hiểu partitioning, load balancing và node failure.
- Credential và parameter nhạy cảm cần quản lý an toàn.
- Flow lớn cần chuẩn hóa naming, versioning và quy trình promotion.

NiFi phù hợp khi bài toán trọng tâm là ingest, route, transform và quản trị luồng dữ liệu giữa nhiều hệ thống.

## 8. KNIME và Orange: workflow trực quan cho phân tích dữ liệu

### KNIME Analytics Platform

**KNIME** cung cấp môi trường workflow dạng node để chuẩn bị dữ liệu, phân tích, machine learning và báo cáo.

Đặc điểm thường gặp:

- Node đọc, làm sạch, join, aggregate và biến đổi bảng dữ liệu.
- Port truyền data table, model hoặc flow variable.
- Component đóng gói workflow con để tái sử dụng.
- Loop và flow variable hỗ trợ điều khiển một số dạng workflow.
- Có thể kết hợp code node hoặc extension với workflow trực quan.

KNIME phù hợp với data preparation, analytics và quy trình khoa học dữ liệu có thể giải thích bằng workflow.

### Orange

**Orange** là môi trường trực quan cho data mining và machine learning. Người dùng kết nối widget để nạp dữ liệu, trực quan hóa, huấn luyện model và đánh giá.

Các nhóm widget có thể gồm:

- Data: đọc, lọc, chọn và tiền xử lý dữ liệu.
- Visualize: biểu đồ, phân phối và quan sát dữ liệu.
- Model: learner và thuật toán.
- Evaluate: kiểm thử và so sánh mô hình.

Orange hữu ích cho học tập, khám phá dữ liệu và thử nghiệm mô hình. Với pipeline production, cần xem thêm khả năng tự động hóa, versioning, deployment và quản trị dữ liệu của môi trường triển khai.

### So sánh KNIME và Orange

| Tiêu chí | KNIME | Orange |
|---|---|---|
| Trọng tâm | Data analytics và workflow xử lý dữ liệu | Data mining, visualization và ML exploration |
| Đơn vị graph | Node và port với nhiều loại dữ liệu | Widget và signal/data connections |
| Đối tượng | Analyst, data scientist, data engineer | Người học, analyst và data scientist |
| Tái sử dụng | Workflow/component và extension | Widget/workflow tùy môi trường |
| Production | Cần đánh giá nền tảng triển khai đi kèm | Thường cần bổ sung pipeline/deployment cho production |

## 9. API và runtime dataflow phân tán: Beam và Flink

Không phải công cụ dataflow nào cũng có visual editor. Nhiều hệ thống cho phép lập trình graph bằng API hoặc DSL, sau đó runtime phân phối công việc trên cluster.

### Apache Beam

Apache Beam cung cấp mô hình lập trình thống nhất cho batch và streaming. Pipeline được xây dựng từ các PCollection và transform; runner thực thi graph trên một execution engine cụ thể.

Các khái niệm:

- Pipeline: graph xử lý.
- PCollection: tập dữ liệu hữu hạn hoặc không giới hạn.
- PTransform: phép biến đổi dữ liệu.
- Window và trigger: xác định cách nhóm và phát kết quả theo thời gian.
- Runner: backend thực thi pipeline.

Beam tách mô hình lập trình khỏi runner cụ thể. Khi chọn runner, cần kiểm tra capability, semantics, state/timer support và giới hạn triển khai của runner đó.

### Apache Flink

Apache Flink cung cấp runtime xử lý stream phân tán, có stateful processing, event-time, window, checkpoint và cơ chế phục hồi. DataStream API mô tả graph operator; runtime lập lịch và thực thi graph trên cluster.

Các khái niệm:

- Source và Sink.
- Transformation như map, keyBy, process và window.
- Keyed state và operator state.
- Event time, watermark và timer.
- Checkpoint và state recovery.
- Parallelism, partition và network shuffle.

Flink phù hợp với workload stream stateful cần xử lý phân tán và phục hồi. Đổi lại, người vận hành cần hiểu state backend, checkpoint storage, deployment, network và monitoring.

### Beam và Flink không cùng một lớp

Beam chủ yếu định nghĩa mô hình/API pipeline và có thể chạy qua nhiều runner. Flink là một execution engine/runtime và có API riêng; Flink cũng có thể đóng vai trò runner cho Beam. So sánh hai tên này như hai visual editor ngang hàng sẽ gây nhầm lẫn về kiến trúc.

## 10. Bảng so sánh hệ sinh thái

| Công cụ/ngôn ngữ | Cách mô tả graph | Workload tiêu biểu | Điểm cần đánh giá |
|---|---|---|---|
| Lustre | Ngôn ngữ dataflow đồng bộ | Reactive/embedded, control | Clock, timing, determinism, compiler |
| Signal | Ngôn ngữ dataflow đa clock | Hệ thống reactive đồng bộ | Clock relation và synchronization |
| LabVIEW | Block diagram và wire | Instrumentation, test, control | Hardware, driver, timing và target |
| Node-RED | Node và message wires | Event integration, IoT, automation | Node quality, context, security, scale |
| Apache NiFi | Processor, FlowFile, connection | Ingestion và data routing | Queue, provenance, cluster, storage |
| KNIME | Workflow node/port | Analytics, ETL, ML workflow | Reproducibility, extensions, deployment |
| Orange | Widget và signal/data connection | Data mining và ML exploration | Workflow automation và production path |
| Apache Beam | SDK transforms và PCollection | Batch/stream processing | Runner capabilities và portability |
| Apache Flink | DataStream/Table API graph | Distributed stateful stream | State, checkpoint, event-time và operations |

Không có một công cụ tốt nhất cho mọi bài toán. Công cụ phù hợp phụ thuộc semantics, quy mô, kỹ năng đội ngũ, hạ tầng và mức độ quan trọng của dữ liệu.

## 11. Ví dụ thiết kế một flow telemetry

Yêu cầu: nhận nhiệt độ từ thiết bị, loại record sai, chuẩn hóa đơn vị, tính trung bình theo thiết bị trong cửa sổ 5 phút và phát cảnh báo nếu vượt ngưỡng.

~~~mermaid
flowchart TD
    S["MQTT / device source"] --> D["Decode payload"]
    D --> V{"Validate"}
    V -->|"invalid"| E["Error / quarantine"]
    V -->|"valid"| N["Normalize temperature"]
    N --> K["Key by deviceId"]
    K --> W["5-minute event-time window"]
    W --> A["Average temperature"]
    A --> T{"Above threshold?"}
    T -->|"yes"| L["Alert sink"]
    T -->|"no"| H["Historical store"]
    L --> H
~~~

### Chọn công cụ theo mục đích

- LabVIEW có thể phù hợp nếu dữ liệu đến từ thiết bị đo và cần tích hợp phần cứng trực tiếp.
- Node-RED có thể phù hợp để nhận MQTT, chuyển đổi message và gọi dịch vụ cảnh báo.
- NiFi có thể phù hợp để ingest, route và lưu trữ luồng telemetry từ nhiều nguồn.
- KNIME/Orange phù hợp để khám phá dữ liệu lịch sử, trực quan hóa và thử nghiệm mô hình.
- Flink phù hợp khi cần window event-time, keyed state, scale-out và checkpoint cho stream liên tục.
- Beam phù hợp khi muốn mô tả pipeline độc lập runner và chọn backend đáp ứng capability cần thiết.

Một hệ thống có thể kết hợp nhiều công cụ ở các lớp khác nhau. Ví dụ Node-RED nhận event thiết bị, broker chuyển event vào Flink, rồi kết quả được lưu để phân tích bằng KNIME. Cần định nghĩa rõ schema, event ID, timestamp, delivery và ownership giữa các lớp.

### Contract của graph

| Thành phần | Contract cần ghi |
|---|---|
| Source | Device ID, event ID, event timestamp, schema version |
| Validate | Miền giá trị hợp lệ và error classification |
| Normalize | Đơn vị đầu ra, precision và rounding |
| KeyBy | Device ID và partition ownership |
| Window | Event-time, kích thước 5 phút, allowed lateness |
| Aggregate | Average, sample count và cách xử lý sample thiếu |
| Alert | Threshold, hysteresis, deduplication và notification policy |
| Sink | Upsert/append, retention, replay và idempotency |

Không chỉ vẽ node. Các semantics của timestamp, key, window và output quyết định kết quả nghiệp vụ.

## 12. Tiêu chí lựa chọn công cụ

### 1. Loại workload

- Control/embedded theo chu kỳ: xem ngôn ngữ synchronous dataflow.
- Tích hợp event/API/IoT: xem flow-based integration tools.
- Data ingestion và routing: xem NiFi hoặc nền tảng tương đương.
- Analytics và ML exploration: xem KNIME hoặc Orange.
- Distributed stream processing: xem Flink hoặc Beam runner phù hợp.

### 2. Semantics thực thi

Hỏi rõ graph dùng push hay pull, synchronous hay asynchronous, batch hay stream, event time hay processing time. Kiểm tra ordering, delivery, error và cancellation.

### 3. State và recovery

Nếu graph có aggregate, join hoặc window, cần biết state được lưu ở đâu, checkpoint ra sao, restore thế nào và schema/state migration có được hỗ trợ không.

### 4. Backpressure và overload

Kiểm tra bounded buffer, demand propagation, pause/resume, spill, retry queue và overflow policy. Một công cụ có canvas trực quan nhưng không kiểm soát backlog có thể không phù hợp với stream tải cao.

### 5. Scale và deployment

Đánh giá single process hay cluster, partitioning, parallelism, network shuffle, deployment model, upgrade và rollback.

### 6. Observability và governance

Kiểm tra metrics, tracing, provenance/lineage, audit, alerting, access control, secrets, data retention và khả năng kiểm tra thay đổi.

### 7. Developer experience

Đánh giá type system, testability, version control, code review, reuse, documentation, extension ecosystem và kỹ năng đội ngũ.

### Ma trận quyết định

| Nhu cầu ưu tiên | Nhóm công cụ nên khảo sát |
|---|---|
| Timing và reactive behavior có tính xác định | Lustre/Signal và toolchain liên quan |
| Thiết bị đo, hardware I/O và điều khiển | LabVIEW |
| IoT, webhook và integration nhanh | Node-RED |
| Ingestion, routing và provenance | Apache NiFi |
| Workflow analytics/ETL | KNIME |
| Khám phá dữ liệu và ML trực quan | Orange |
| Pipeline batch/stream portable | Apache Beam |
| Stateful distributed stream processing | Apache Flink |

Đây là danh sách khảo sát ban đầu. Trước khi quyết định, hãy dựng proof of concept với workload, dữ liệu, failure và deployment gần production.

## 13. Từ visual graph tới software engineering workflow

Visual programming vẫn cần quy trình phát triển phần mềm có kỷ luật.

### Version control

- Lưu flow definition cùng source code và tài liệu.
- Review thay đổi node, connection, parameter và schema.
- Không export credential hoặc secret dạng plaintext.
- Gắn version cho graph và các custom node/processor.

### Testing

- Unit test logic transformation.
- Contract test giữa producer và consumer.
- Integration test với source/sink thực tế hoặc test container.
- Test backpressure, queue full, timeout và retry.
- Test restart, checkpoint restore và replay nếu runtime hỗ trợ.
- Regression test output khi thay đổi graph.

### Promotion và deployment

Tách development, test/staging và production. Parameter môi trường, endpoint và credential nên được inject từ secret/config management. Không chỉnh trực tiếp production flow mà không lưu lại version có thể rollback.

### Observability

Theo dõi:

- Record count vào/ra từng node.
- Processing latency và end-to-end latency.
- Queue depth, buffer utilization và backpressure time.
- Retry, failure, DLQ và duplicate rate.
- State size, checkpoint duration và recovery time.
- Data lineage/provenance và schema version.

### Security

- Dùng least privilege cho source/sink.
- Quản lý secret ngoài graph export.
- Mask dữ liệu nhạy cảm trong log và provenance.
- Kiểm tra plugin/node bên thứ ba và cập nhật dependency.
- Kiểm soát quyền chỉnh sửa, deploy và đọc dữ liệu.

## 14. Những lỗi lựa chọn và sử dụng thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Nghĩ mọi node-wire editor đều cùng semantics | Dự đoán sai scheduling và failure | Đọc execution model của runtime |
| Nhầm visual editor với engine | Đánh giá sai khả năng scale/recovery | Tách editor, model và runtime |
| Chọn theo số lượng node/plugin | Graph khó vận hành, thiếu capability cốt lõi | Bắt đầu từ workload và contract |
| Không kiểm tra backpressure | Buffer tăng và memory pressure | Xác minh capacity/overflow behavior |
| Không định nghĩa event time | Window và late event sai | Timestamp contract và watermark |
| Dùng shared state không rõ owner | Race condition và kết quả không xác định | Keyed state hoặc single owner |
| Không version flow | Không thể review hoặc rollback | Git/versioned deployment |
| Dùng plugin cộng đồng không kiểm tra | Rủi ro bảo mật và tương thích | Review, pin version và kiểm thử |
| Để secret trong flow export | Rò rỉ credential | Secret manager và parameterization |
| Không test lỗi và restart | Graph chỉ chạy đúng ở happy path | Fault injection và recovery tests |
| Chọn runtime phân tán cho workload nhỏ | Chi phí vận hành không cần thiết | Proof of concept và sizing |

## 15. Bài tập vận dụng

### Bài 1 — Phân loại hệ sinh thái

Phân loại Lustre, LabVIEW, Node-RED, Apache NiFi, KNIME, Orange, Beam và Flink theo các lớp: language/model, visual editor, workflow tool, API hoặc execution runtime. Một sản phẩm có thể thuộc nhiều lớp.

### Bài 2 — Đọc semantics

Một flow editor có node source, map và sink. Hãy liệt kê câu hỏi cần trả lời về push/pull, buffer, ordering, error, cancellation và completion trước khi đưa vào production.

### Bài 3 — Chọn công cụ cho IoT

Thiết bị phát MQTT event với throughput cao, cần window event-time 5 phút, keyed state và checkpoint. So sánh Node-RED, NiFi và Flink cho từng phần của kiến trúc.

### Bài 4 — Chọn công cụ cho analytics

Một nhóm analyst cần đọc CSV, làm sạch dữ liệu, join nhiều bảng, huấn luyện model và so sánh kết quả. Đánh giá KNIME và Orange theo workflow, khả năng tái lập và deployment.

### Bài 5 — Visual graph review

Vẽ graph telemetry từ source tới alert. Gắn type/schema cho mỗi port, key cho partition và error path cho record invalid.

### Bài 6 — Backpressure

Source phát 20.000 event/giây, sink xử lý 12.000 event/giây. Tính backlog tăng trong 30 giây nếu không có flow control. Đề xuất bounded buffer, pause/spill hoặc scale consumer.

### Bài 7 — State và recovery

Graph có window aggregate và keyed state. Hãy xác định checkpoint, retention, late-event policy và cách restore sau restart.

### Bài 8 — Proof of concept

Viết kế hoạch POC để so sánh hai công cụ cho cùng workload: dữ liệu đầu vào, acceptance criteria, throughput, p95 latency, memory, failure recovery, deployment và vận hành.

### Checklist lựa chọn công cụ dataflow

- Công cụ là ngôn ngữ, visual editor, workflow runtime, API hay execution engine?
- Graph semantics về dependency, scheduling và concurrency đã rõ chưa?
- Kiểu dữ liệu, schema, port và edge contract có được kiểm tra không?
- Workload là batch, stream, event-driven hay synchronous control?
- Backpressure, buffer capacity và overflow policy có phù hợp không?
- Ordering, key, event time và state ownership có được hỗ trợ không?
- Error, retry, DLQ, checkpoint và replay có đáp ứng contract không?
- Có metrics, tracing, lineage/provenance và audit không?
- Flow có thể version, test, review, promote và rollback không?
- Plugin, credential, access control và data retention có được quản trị không?
- POC có dùng workload và failure gần production không?

Ngôn ngữ dataflow và công cụ lập trình trực quan cùng biểu diễn chương trình bằng node và quan hệ dữ liệu, nhưng chúng không có cùng vai trò hoặc semantics. Hãy phân biệt ngôn ngữ mô tả graph, editor dùng để tạo graph, runtime thực thi graph và nền tảng phân tán quản lý state/recovery. Lựa chọn tốt bắt đầu từ yêu cầu về dữ liệu, thời gian, throughput, backpressure, state và độ tin cậy; sau đó mới chọn công cụ có semantics và mô hình vận hành phù hợp.
