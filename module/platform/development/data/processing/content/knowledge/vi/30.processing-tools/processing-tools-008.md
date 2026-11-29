# So sánh phạm vi Apache Flink và Apache Spark ở mức kiến trúc

Một pipeline xử lý dữ liệu có thể phải chuẩn hóa bản ghi từ tệp CSV vào cuối ngày, tổng hợp dữ liệu bán hàng theo giờ hoặc phát hiện bất thường vài giây sau khi sự kiện xuất hiện. Cả **Apache Flink** và **Apache Spark** đều có thể chạy xử lý dữ liệu trên nhiều máy, cung cấp API biến đổi, lọc, kết hợp và tổng hợp dữ liệu. Tuy nhiên, hai hệ thống khác nhau về **mô hình thực thi chủ đạo, cách vận hành trạng thái, cách điều phối công việc và các đánh đổi khi xử lý dòng dữ liệu liên tục**.

Trong mô-đun **DATA_PROCESSING**, người học đã gặp Java Collections, Stream API, batch, streaming, phép join, gom nhóm, điều tiết tải và kiểm chứng kết quả. Bài này thuộc chương **Công cụ xử lý**, tập trung vào câu hỏi kiến trúc: *khi nào nên dùng Flink, khi nào nên dùng Spark và cần kiểm tra điều gì trước khi chọn một trong hai?*

> **Nguyên tắc:** Flink không chỉ dùng cho streaming, còn Spark không chỉ dùng cho batch. Flink xử lý cả dữ liệu hữu hạn (*bounded*) và không giới hạn (*unbounded*). Spark cung cấp cả batch qua Spark SQL/DataFrame và streaming qua **Structured Streaming**. Không có lựa chọn tốt nhất cho mọi tải.

## 1. Phạm vi cốt lõi của hai hệ thống

| Khía cạnh | Apache Flink | Apache Spark |
| --- | --- | --- |
| Định hướng xử lý | Engine xử lý luồng có trạng thái; hỗ trợ dữ liệu bounded và unbounded trong một mô hình. | Engine tính toán phân tán đa mục đích; mạnh về batch/SQL, đồng thời có Structured Streaming. |
| Mô hình vận hành thường gặp | Chạy pipeline liên tục, xử lý sự kiện đến và cập nhật state trong thời gian dài. | Thực thi job batch theo DAG/stage; Structured Streaming thường xử lý các **micro-batch** liên tiếp. |
| API nổi bật | DataStream API, Table API và Flink SQL. | DataFrame/Dataset, Spark SQL, Structured Streaming, RDD API ở cấp thấp. |
| Trạng thái streaming | Keyed/operator state, timer, checkpoint/savepoint, watermark; state là thành phần trung tâm. | Stateful aggregation/join trong Structured Streaming; state store, watermark và checkpoint query. |
| Thời gian sự kiện | Event time và watermark là mô hình quan trọng cho xử lý liên tục. | Event time và watermark có trong Structured Streaming, với ngữ nghĩa theo toán tử và chế độ đầu ra. |
| Lịch trình công việc | Subtask xử lý luồng dữ liệu qua các operator; hỗ trợ batch execution cho nguồn hữu hạn. | Driver lập kế hoạch job, stage và task; micro-batch kích hoạt các lượt xử lý mới trong streaming mặc định. |
| Tối ưu dữ liệu có cấu trúc | Flink Table/SQL có optimizer và runtime phù hợp dữ liệu bảng hoặc luồng. | Spark SQL có Catalyst optimizer, hỗ trợ các tối ưu thực thi và Adaptive Query Execution cho nhiều truy vấn batch. |
| Độ trễ | Thường phù hợp với yêu cầu cập nhật liên tục và phản hồi nhanh theo sự kiện. | Batch chú trọng throughput; Structured Streaming có độ trễ tùy trigger, số liệu, state và sink. |
| Hệ sinh thái phổ biến | Streaming event-time, stateful computation, CDC, enrichment liên tục. | ETL batch lớn, SQL, data lake/lakehouse, phân tích dữ liệu và các thư viện của Spark. |
| Bảo đảm đầu ra | Phụ thuộc checkpoint, khả năng replay của source và khả năng commit/idempotency của sink. | Phụ thuộc checkpoint, source và sink, output mode cùng ngữ nghĩa ghi; không mặc định exactly-once cho mọi đích. |

Bảng nêu **định hướng kiến trúc**, không khẳng định hệ thống nào luôn nhanh hơn. Thời gian hoàn thành thực tế phụ thuộc số lượng máy, kích thước bản ghi, skew theo key, phép join, thời gian trễ mạng, cấu hình checkpoint, nguồn/đích và phiên bản thư viện.

## 2. Bounded, unbounded, batch và streaming là các trục khác nhau

**Bounded data** là tập dữ liệu có điểm kết thúc được xác định: một tệp CSV, một snapshot bảng hoặc phân vùng dữ liệu của ngày hôm qua.

**Unbounded data** là nguồn sự kiện tiếp tục xuất hiện: topic Kafka, luồng thay đổi từ CDC hoặc sự kiện tương tác người dùng. Nguồn không có điểm kết thúc tự nhiên, dù ứng dụng vẫn có thể dừng xử lý.

**Batch processing** thường xử lý một tập đầu vào hữu hạn và kết thúc sau khi tạo kết quả.

**Streaming processing** xử lý dữ liệu khi dữ liệu đến, thường duy trì trạng thái và tính toán liên tục theo sự kiện hoặc cửa sổ.

Hai trục này liên quan nhưng không đồng nhất. Một engine streaming có thể đọc nguồn bounded và kết thúc, trong khi một engine có mô hình micro-batch có thể xử lý nguồn unbounded bằng từng lát dữ liệu nhỏ.

| Đầu vào / mục đích | Flink | Spark |
| --- | --- | --- |
| CSV nhiều GB cần xử lý một lần | Có thể dùng batch execution trên nguồn bounded hoặc Table/SQL. | Có thể dùng Spark SQL/DataFrame batch, cấu hình job kết thúc. |
| Kafka liên tục, cần tổng hợp theo event time | DataStream/Table/SQL với watermark, state, checkpoint. | Structured Streaming với watermark, state store và checkpoint. |
| Dữ liệu trong bộ nhớ của một tiến trình Java | Thường không cần cluster engine. | Thường không cần cluster engine. |
| Join dữ liệu nguồn streaming với bảng tra cứu | Cần xác định temporal/lookup/broadcast/join và chiến lược quản lý state. | Có thể dùng stream-static join hoặc các phép join hỗ trợ trong Structured Streaming; kiểm tra giới hạn theo loại join. |
| Truy vấn tương tác trên dữ liệu lakehouse | Có thể dùng SQL trong phạm vi phù hợp. | Spark SQL thường là lựa chọn phổ biến cho batch SQL/ETL trong hệ sinh thái data lake. |

**Java Stream API** là cơ chế biến đổi dữ liệu trong ứng dụng Java; gọi `collection.stream()` không tự biến một phép tính thành job phân tán. Với Spark/Flink, code Java thường định nghĩa phép biến đổi; engine mới đảm nhiệm phân phối dữ liệu, lập lịch, trao đổi dữ liệu qua mạng và phục hồi.

## 3. Kiến trúc thực thi Flink: operator, subtask và pipeline liên tục

Một ứng dụng Flink thường được biểu diễn bằng đồ thị toán tử: source → map/filter → keyBy → window/aggregate → sink. Flink biến đồ thị thành các đơn vị thực thi song song (*subtask*) và truyền bản ghi qua các kết nối dữ liệu.

```mermaid
flowchart LR
    SRC[(Kafka / File / CDC)] --> S[Source operator]
    S --> F[Map / Filter]
    F --> K[Partition by key]
    K --> W[Window / Aggregate]
    W --> OUT[(Sink)]
    JM[JobManager<br/>Điều phối và checkpoint] -. quản lý .-> S
    JM -. quản lý .-> W
    TM1[TaskManager A<br/>Task slots / subtasks] -. thực thi .-> F
    TM2[TaskManager B<br/>Task slots / subtasks] -. thực thi .-> W
    JM -. ghi checkpoint .-> CP[(Checkpoint storage)]
```

Các thành phần chính:

- **JobManager** phụ trách điều phối job, lịch thực thi, khôi phục và phối hợp checkpoint; cấu trúc chi tiết tùy chế độ triển khai.
- **TaskManager** thực thi các subtask. **Task slot** là cơ chế quản lý tài nguyên để phân bố công việc trên TaskManager; không đồng nghĩa mỗi slot luôn tương ứng với một core CPU hay một thread.
- **Parallelism** quy định mức song song của một operator/job trong giới hạn tài nguyên. Khi dùng `keyBy`, các sự kiện cùng key được đưa tới cùng phân vùng logic để quản lý state theo key.
- **Operator chaining** có thể nối một số operator trong cùng task để giảm chi phí trao đổi, trong khi các ranh giới phân vùng/shuffle cần chuyển dữ liệu giữa các subtask.
- **Checkpoint** định kỳ chụp trạng thái nhất quán để phục hồi; **savepoint** là bản chụp state được quản lý cho các hoạt động như dừng, cập nhật hoặc chuyển đổi job theo quy trình phù hợp.

### Hệ quả đối với pipeline streaming

Khi dữ liệu tiếp tục đến, job Flink có thể duy trì các operator đang hoạt động lâu dài. Một bản ghi có thể đi qua các bước xử lý ngay khi được nhận, thay vì phải đợi toàn bộ một tập đầu vào được gom thành đợt.

Với tổng hợp theo khóa hoặc cửa sổ, Flink lưu **keyed state** và sử dụng watermark/timer để quyết định khi nào một kết quả event-time có thể được phát ra. Khả năng duy trì state liên tục giúp triển khai nhiều bài toán phức tạp, nhưng làm tăng trách nhiệm quản lý dung lượng state, checkpoint, TTL và xử lý sự kiện đến muộn.

**Backpressure** xuất hiện khi toán tử phía sau xử lý chậm hơn tốc độ dữ liệu đi vào. Áp lực này có thể lan ngược lên upstream; cần quan sát độ bận của task, throughput, độ trễ checkpoint và backlog phía nguồn. Backpressure giúp hạn chế dòng chảy tại thời điểm xử lý, nhưng không thay thế thiết kế dung lượng hàng đợi/broker và chính sách giữ dữ liệu.

## 4. Kiến trúc thực thi Spark: driver, executor, DAG, stage và task

Spark chia công việc thành những tính toán phân tán. Với batch SQL/DataFrame, một hành động như ghi dữ liệu kích hoạt kế hoạch tính toán; Spark chia công việc thành **job**, các **stage** tách bởi những ranh giới trao đổi dữ liệu (*shuffle*) và nhiều **task** xử lý các phân vùng dữ liệu.

```mermaid
flowchart TD
    APP[Spark application] --> D[Driver<br/>SparkSession / query plan]
    D --> C[Cluster manager<br/>Standalone / YARN / Kubernetes]
    C --> E1[Executor A<br/>Tasks / cache]
    C --> E2[Executor B<br/>Tasks / cache]
    IN[(Files / Table / Kafka)] --> E1
    IN --> E2
    E1 <-->|Shuffle data| E2
    E1 --> OUT[(Files / Tables / Sink)]
    E2 --> OUT
    D -. giám sát tiến độ .-> E1
    D -. giám sát tiến độ .-> E2
```

Các khái niệm:

- **Driver** giữ logic ứng dụng, xây dựng/điều phối việc thực thi và nhận thông tin từ executors.
- **Cluster manager** cấp phát tài nguyên; Spark hỗ trợ các phương án triển khai như Standalone, YARN và Kubernetes.
- **Executor** là tiến trình thực thi task và có thể giữ dữ liệu cache/shuffle phục vụ tính toán.
- **Partition** là phần dữ liệu được xử lý bởi một task tại một stage; lượng phân vùng ảnh hưởng mức song song và độ lớn công việc mỗi task.
- **Shuffle** tái phân phối dữ liệu giữa các node cho các phép như `groupBy` hoặc join theo khóa; thường là phần tốn CPU, mạng, bộ nhớ và I/O.

Ở **Structured Streaming** mặc định, Spark chạy một truy vấn kéo dài nhưng xử lý dữ liệu mới thông qua **các micro-batch liên tiếp**. Kế hoạch tương tự xử lý bảng được áp dụng cho mỗi lượt dữ liệu mới, kết hợp state và checkpoint khi truy vấn có state.

Một số phiên bản Spark có những chế độ xử lý streaming khác với phạm vi tính năng riêng; không nên giả định mọi toán tử, connector và bảo đảm đều hoạt động giống micro-batch. Khi xây dựng hệ thống thực tế, phải kiểm tra chính xác phiên bản Spark và chế độ chạy được hỗ trợ.

### Vì sao Spark thường phù hợp với ETL và SQL lớn?

Spark SQL/DataFrame cho phép biểu diễn đọc, lọc, chuẩn hóa, join, aggregate và ghi dữ liệu dưới dạng kế hoạch tối ưu được. Với nhiều phép SQL trên tập dữ liệu hữu hạn, hệ thống có thể tận dụng thống kê, tối ưu truy vấn, quản lý partition, AQE khi áp dụng và các định dạng cột như Parquet.

Điều này không có nghĩa Flink không chạy batch. Flink cũng có batch execution và Table/SQL, nhưng cần so sánh theo workload, connector, khả năng tối ưu của phiên bản, vận hành hạ tầng và kỹ năng đội ngũ.

## 5. Một bài toán, hai cách tổ chức pipeline

Giả sử hệ thống nhận:

- Sự kiện đơn hàng từ Kafka với `orderId`, `customerId`, `eventTime` và `amount`.
- Bảng dữ liệu khách hàng để làm giàu thông tin.
- Yêu cầu tổng hợp tổng số tiền theo khách hàng trong cửa sổ 5 phút.
- Đồng thời cần một công việc cuối ngày đối soát dữ liệu đã ghi.

### Phương án với Flink

```mermaid
flowchart LR
    K[(Kafka orders)] --> R[Đọc luồng]
    R --> V[Chuẩn hóa / validation]
    V --> T[Timestamp / Watermark]
    T --> J[Join / Enrichment]
    J --> G[Keyed window / aggregate]
    G --> S[(Sink kết quả)]
    CP[(Checkpoint state + offsets)] -. phục hồi .-> G
```

Job Flink có thể chạy liên tục, áp dụng event-time và quản lý keyed state qua các cửa sổ. Nếu source/sink đáp ứng các điều kiện cần thiết, checkpoint giúp phục hồi tiến độ và trạng thái sau lỗi. Job cuối ngày có thể là một batch độc lập, hoặc hệ thống khác đọc kết quả để đối soát.

### Phương án với Spark

```mermaid
flowchart LR
    K[(Kafka orders)] --> SS[Structured Streaming]
    SS --> MB[Micro-batch / State store]
    MB --> OUT[(Lakehouse / DB)]
    OUT --> B[Spark SQL batch cuối ngày]
    B --> A[Join / Aggregate / Reconcile]
    A --> REP[(Báo cáo đối soát)]
    C[(Checkpoint query)] -. khôi phục .-> MB
```

Structured Streaming có thể xử lý sự kiện theo micro-batch và ghi vào bảng đích; batch Spark SQL sau đó đọc dữ liệu đã lưu để thực hiện join, aggregate và đối soát. Nếu nhu cầu streaming cần state, Spark dùng state store và watermark theo phép toán hỗ trợ.

**Hai sơ đồ là các phương án minh họa**, không phải ràng buộc phải kết nối theo cách đó. Trong thực tế, cả Flink lẫn Spark đều có thể kết hợp xử lý batch và streaming. Quyết định chủ yếu nằm ở SLA, chi phí state, cách sử dụng dữ liệu, connector và hạ tầng đã có.

## 6. Event time, watermark và cửa sổ dữ liệu

Hệ thống phân tán nhận sự kiện không nhất thiết theo đúng thứ tự thời gian chúng xảy ra. Sự kiện phát sinh lúc 10:01 có thể đến sau sự kiện 10:04 vì mạng hoặc nguồn phát chậm.

- **Event time:** thời điểm sự kiện xảy ra theo trường timestamp trong dữ liệu.
- **Processing time:** thời điểm hệ thống thực thi xử lý sự kiện.
- **Watermark:** tín hiệu về tiến triển thời gian sự kiện, cho phép engine ước lượng thời điểm có thể chốt/giải phóng trạng thái của kết quả theo cửa sổ.

Ví dụ cửa sổ tổng tiền 10:00–10:05:

```text
Sự kiện A: eventTime=10:01, nhận lúc 10:01
Sự kiện B: eventTime=10:04, nhận lúc 10:04
Sự kiện C: eventTime=10:02, nhận lúc 10:07 (đến muộn)

Cửa sổ theo event time: [10:00, 10:05)
Khi có đủ tín hiệu watermark, hệ thống có thể phát kết quả.
Xử lý C phụ thuộc chính sách chấp nhận sự kiện muộn.
```

### Flink xử lý thế nào?

Với DataStream, developer thường gán timestamp/watermark, phân vùng theo key và sử dụng các window/operator có state. Flink hỗ trợ timer, keyed state và các cơ chế xử lý sự kiện muộn; chi tiết như allowed lateness và side output phụ thuộc API/window cụ thể.

Ở mức kiến trúc, cần xem xét **key cardinality**, chiến lược watermark cho partition nhàn rỗi, giới hạn state và thời điểm cleanup. Nếu không có watermark tiến triển, cửa sổ event-time có thể không phát kết quả đúng lúc hoặc state tồn đọng lâu.

### Spark xử lý thế nào?

Structured Streaming cung cấp `withWatermark` kết hợp với các phép aggregate/join phù hợp, cho phép engine xác định giới hạn cho dữ liệu trễ và quản lý state. Các output mode như append/update/complete có ngữ nghĩa khác nhau và phạm vi hỗ trợ tùy toán tử.

**Watermark không phải lịch hẹn bảo đảm mọi sự kiện muộn dưới ngưỡng sẽ luôn được nhận hay mọi sự kiện quá ngưỡng luôn bị bỏ theo một thời điểm tuyệt đối.** Cách cập nhật watermark, có nhiều luồng đầu vào, output mode và thời điểm trigger ảnh hưởng kết quả. Cần kiểm chứng bằng dữ liệu đến lệch thứ tự trong môi trường thực.

## 7. State, checkpoint và khôi phục sau lỗi

Một pipeline không lưu trạng thái có thể chỉ map/filter từng bản ghi. Nhưng gom nhóm theo user, window, deduplication hoặc stream-stream join đều có khả năng cần **state** để ghi nhớ những gì đã xảy ra trước đó.

| Chủ đề | Flink | Spark Structured Streaming |
| --- | --- | --- |
| State | Managed keyed/operator state; có thể dùng các loại state chuyên biệt và timer theo API. | State store cho các toán tử streaming có state; cơ chế và định dạng lưu trữ phụ thuộc phiên bản/cấu hình. |
| Lưu tiến độ | Checkpoint nhất quán các state của job; có thể liên kết vị trí source và tiến độ sink. | Checkpoint query chứa thông tin cần phục hồi như offset, metadata, commit và state của toán tử. |
| Phục hồi | Khôi phục state từ checkpoint/savepoint thích hợp và tiếp tục nguồn có thể replay. | Khởi chạy lại query từ checkpoint tương thích và nguồn dữ liệu phù hợp. |
| Nâng cấp/chuyển đổi | Savepoint và tính tương thích state/operator ID/schema cần được quản lý. | Thay đổi schema state, query plan, output mode hoặc source/sink có thể làm checkpoint không tương thích. |
| State quá lớn | Áp lực checkpoint, bộ nhớ/đĩa, backend state và thời gian phục hồi. | Áp lực state store, shuffle, thời gian micro-batch và kích thước checkpoint. |

### Checkpoint khác commit nghiệp vụ

Một checkpoint thành công nói rằng engine đã ghi nhận một trạng thái nhất quán **theo hợp đồng của mình**. Điều đó không tự biến một lời gọi API ngoài hoặc một file tùy ý thành giao dịch nguyên tử.

Ví dụ, pipeline ghi bản ghi vào hệ thống thanh toán:

1. Gửi yêu cầu ghi, hệ thống đích đã nhận và commit.
2. Mạng lỗi trước khi engine xác nhận thành công.
3. Engine phục hồi và có thể gửi lại cùng bản ghi.

Nếu sink không bảo đảm giao dịch tương thích hoặc thao tác idempotent, có khả năng **ghi trùng**. Vì vậy, bảo đảm end-to-end phụ thuộc đồng thời vào:

- Nguồn có thể replay và lưu/khôi phục vị trí chính xác.
- State và checkpoint của engine.
- Sink có semantics tương thích như transactional write, deduplication hoặc idempotency key.
- Hành vi của side effect bên ngoài, retry và yêu cầu đối soát.

Cả Flink và Spark đều có những cơ chế hỗ trợ độ tin cậy, nhưng không nên tuyên bố **exactly-once cho mọi hệ thống đích** mà chưa xem connector và điều kiện triển khai.

## 8. Bài toán join và chi phí giữ trạng thái

Các dạng join phổ biến trong xử lý dữ liệu:

| Kiểu join | Ví dụ | Điều cần kiểm soát |
| --- | --- | --- |
| Batch–batch | Join hai bảng dữ liệu bán hàng và khách hàng của ngày hôm qua. | Shuffle, skew key, partition, kích thước bảng, chiến lược join. |
| Stream–static | Sự kiện đặt hàng join bảng danh mục sản phẩm. | Bảng lookup cập nhật ra sao, cache và tính nhất quán phiên bản. |
| Stream–stream | Ghép sự kiện đặt hàng với thanh toán đến sau. | Khoảng thời gian join, watermark, sự kiện muộn, dung lượng state và TTL. |
| Temporal / versioned lookup | Join sự kiện với trạng thái khách hàng đúng tại thời điểm nghiệp vụ. | Khả năng truy cập lịch sử phiên bản và semantics của connector/API. |

Với batch–batch, Spark SQL và Flink Table/SQL đều có thể chạy join phân tán. Cần đo I/O, shuffle và memory thay vì dựa vào tên framework.

Với stream–stream, cả hai đều phải giải bài toán giữ những bản ghi có thể còn được ghép trong tương lai. Nếu không có điều kiện thời gian hoặc chính sách dọn state, lượng dữ liệu cần ghi nhớ có thể tăng mãi. Flink cung cấp các kỹ thuật state/timer phong phú; Structured Streaming cung cấp các phép join có state với những giới hạn và yêu cầu watermark tương ứng. **Không mặc định một cú pháp SQL join sẽ có cùng ngữ nghĩa, trạng thái và khả năng phục hồi trên cả hai hệ thống.**

### Skew và phân vùng khóa

Nếu 90% sự kiện thuộc cùng `customerId`, một phân vùng logic có thể thành nút cổ chai, bất kể dùng Flink hay Spark. Tăng số executor/task không nhất thiết chia nhỏ được tất cả công việc liên quan tới một key nóng. Cần thiết kế pre-aggregation, salting khi hợp lý, thay đổi key phân vùng hoặc kiến trúc state.

## 9. Ví dụ Java: minh họa sự khác nhau về cách lập trình

Để thấy sự khác biệt ở mức lập trình, xét yêu cầu đọc danh sách giao dịch, lọc giá trị âm rồi chuẩn hóa tên khách hàng. Hai ví dụ dưới đây nhấn mạnh phạm vi **batch bounded**, không phải benchmark.

### 9.1. Flink DataStream trên tập dữ liệu hữu hạn

Ví dụ dùng DataStream API, chọn chế độ batch cho một nguồn hữu hạn. Mã tối giản, cần dependency Flink phù hợp với phiên bản đang sử dụng:

```java
import java.util.Locale;

import org.apache.flink.api.common.RuntimeExecutionMode;
import org.apache.flink.streaming.api.datastream.DataStream;
import org.apache.flink.streaming.api.environment.StreamExecutionEnvironment;

public class FlinkBoundedExample {
    public static void main(String[] args) throws Exception {
        StreamExecutionEnvironment env =
                StreamExecutionEnvironment.getExecutionEnvironment();

        env.setRuntimeMode(RuntimeExecutionMode.BATCH);

        DataStream<String> rows = env.fromElements(
                "  Ha Noi  ", "  Hue  ", "  Da Nang  ");

        rows.map(value -> value.trim().toUpperCase(Locale.ROOT))
                .filter(value -> !value.isBlank())
                .print();

        env.execute("flink-bounded-normalization");
    }
}
```

Ví dụ này dùng `fromElements`, không phải connector file/Kafka và không thiết lập keyed state. Mục tiêu là thấy **Flink cũng chạy được nguồn bounded và Job có thể kết thúc**. Khi chuyển sang dữ liệu lớn, phải chọn source/sink và cấu hình parallelism, checkpoint, lưu trữ state thích hợp.

### 9.2. Spark DataFrame batch

Spark Java API biểu diễn các phép biến đổi dữ liệu có cấu trúc thành kế hoạch:

```java
import static org.apache.spark.sql.functions.col;
import static org.apache.spark.sql.functions.sum;

import org.apache.spark.sql.Dataset;
import org.apache.spark.sql.Row;
import org.apache.spark.sql.SparkSession;

public class SparkBatchExample {
    public static void main(String[] args) {
        SparkSession spark = SparkSession.builder()
                .appName("spark-batch-sales")
                .getOrCreate();

        try {
            Dataset<Row> sales = spark.read()
                    .option("header", "true")
                    .option("inferSchema", "true")
                    .csv("/data/sales.csv");

            Dataset<Row> totals = sales
                    .filter(col("amount").geq(0))
                    .groupBy("region")
                    .agg(sum("amount").alias("total_amount"));

            totals.write()
                    .mode("overwrite")
                    .parquet("/data/output/sales-by-region");
        } finally {
            spark.stop();
        }
    }
}
```

Dữ liệu giả định có cột `amount` và `region`; với pipeline thật, nên khai báo schema rõ ràng thay vì dựa lâu dài vào `inferSchema`, đồng thời quy định cách xử lý dòng lỗi và kiểm chứng output. Spark tạo kế hoạch SQL/DataFrame, phân tán các tác vụ và thực thi phép gom nhóm khi cần; tác giả không phải tự tạo `ExecutorService` để phân bổ mỗi bản ghi.

### 9.3. Phác thảo truy vấn Structured Streaming

Với sự kiện Kafka đã được giải mã thành DataFrame có `eventTime` kiểu timestamp, `customerId` và `amount`, một truy vấn Java có thể tổ chức như sau:

```java
// Giả định "events" là Dataset<Row> streaming đã có schema phù hợp.
Dataset<Row> totals = events
        .withWatermark("eventTime", "10 minutes")
        .groupBy(
                org.apache.spark.sql.functions.window(
                        col("eventTime"), "5 minutes"),
                col("customerId"))
        .agg(sum("amount").alias("total_amount"));

StreamingQuery query = totals.writeStream()
        .outputMode("append")
        .format("parquet")
        .option("path", "/data/window-totals")
        .option("checkpointLocation", "/checkpoints/window-totals")
        .start();

query.awaitTermination();
```

Đây là **đoạn mã minh họa** nằm trong ứng dụng Spark Structured Streaming đã có `events`, import thích hợp và cơ chế dừng query, không phải chương trình chạy độc lập. `append` cho tổng hợp có watermark phát kết quả khi cửa sổ được coi đã hoàn thành theo ngữ nghĩa của query; độ trễ thực tế phụ thuộc watermark, trigger, tốc độ dữ liệu và tình trạng state. Cần dùng checkpoint storage bền vững và không tái sử dụng bừa bãi đường dẫn checkpoint cho truy vấn có cấu trúc không tương thích.

Trong Flink, bài toán tương tự có thể tổ chức qua timestamp/watermark, `keyBy`, window và state; khác biệt kiến trúc là cách các operator duy trì và truyền state trong job liên tục. Hai cách đều cần thiết kế xử lý sự kiện muộn và ghi đầu ra đúng.

## 10. Hiệu năng, độ trễ, tài nguyên và khả năng mở rộng

Không có bảng thông số cố định kiểu “Flink nhanh hơn Spark N lần”. So sánh cần thiết lập **cùng một workload** và phép đo phù hợp.

| Tiêu chí đo | Cách đo | Vì sao cần |
| --- | --- | --- |
| End-to-end latency | Timestamp nguồn → kết quả đã có thể đọc ở sink, thống kê p50/p95/p99. | Phân biệt xử lý gần thời gian thực với batch định kỳ. |
| Throughput | Số bản ghi/giây hoặc byte/giây tại input và output. | Xác định khả năng bắt kịp nguồn. |
| Backlog / input lag | Độ trễ đọc Kafka hoặc dữ liệu tồn đọng. | Nhận biết downstream không theo kịp. |
| Thời gian checkpoint | Khoảng thời gian chụp state/ghi checkpoint và tần suất thất bại. | Đánh giá chi phí phục hồi và sức khỏe pipeline stateful. |
| Kích thước state | Byte, số key đang hoạt động, tốc độ tăng state. | Dự đoán tài nguyên và thời gian restart. |
| CPU / memory / disk / network | Tải tài nguyên, spill, shuffle, GC. | Tìm nút thắt và tối ưu chi phí. |
| Correctness | Số bản ghi được nhận, lọc, ghi, trễ, trùng và kết quả đối soát. | Tránh tối ưu throughput làm sai dữ liệu. |
| Recovery time | Thời gian từ khi một worker lỗi tới khi kết quả tiếp tục ổn định. | Đánh giá khả năng vận hành sau sự cố. |

Khi benchmark, nên giữ cùng schema, kích thước dữ liệu, phân bố key, định nghĩa phép join, chính sách watermark/late data, tài nguyên cluster và loại sink. Nếu một pipeline có checkpoint và kiểm chứng nghiêm ngặt còn pipeline kia bỏ các bước đó, kết quả latency không còn so sánh công bằng.

### Điều tiết tải và chi phí vận hành

- **Flink:** quan sát operator backpressure, nguồn ghi/đọc, mức song song, checkpoint và state backend. Khi sink chậm, pipeline liên tục có thể bị áp lực ngược.
- **Spark:** quan sát thời gian micro-batch, số input row, scheduling delay, state operator, shuffle và storage. Nếu mỗi micro-batch xử lý chậm hơn lượng dữ liệu mới đến, backlog tăng.
- **Cả hai:** giới hạn kết nối DB/API, số file nhỏ, kích thước bản ghi, độ lệch phân vùng và khả năng scale của sink mới thường là giới hạn thực tế.

## 11. Triển khai, vận hành và nâng cấp

Flink và Spark đều có thể chạy trong hạ tầng quản lý cluster như Kubernetes hoặc môi trường phù hợp khác, nhưng **mô hình vòng đời job** cần thiết kế theo tính chất công việc:

| Vận hành | Flink job streaming lâu dài | Spark batch / Structured Streaming |
| --- | --- | --- |
| Bắt đầu | Deploy pipeline cùng cấu hình source, sink, checkpoint và state. | Submit batch job hoặc khởi chạy streaming query từ application. |
| Kết thúc | Bounded job kết thúc; streaming job thường chạy cho đến khi được dừng. | Batch kết thúc; Structured Streaming query thường chạy liên tục đến khi dừng. |
| Theo dõi | Job status, operator metrics, backpressure, checkpoint/savepoint. | Driver/executor metrics, stage/task, StreamingQueryProgress, checkpoint query. |
| Cập nhật code | Xem xét state schema, operator ID/UID, restore từ savepoint khi phù hợp. | Xem xét tương thích checkpoint và state schema của Structured Streaming; batch thường dễ triển khai lại hơn vì job hữu hạn. |
| Phục hồi | Restart strategy và checkpoint phù hợp, source/sink hỗ trợ replay. | Task retry, app retry; Structured Streaming phục hồi từ checkpoint phù hợp. |
| Quản lý tài nguyên | Parallelism, slots, memory/state backend, checkpoint storage. | Số executor/cores/memory, partition, shuffle, state store và storage. |

Cần tách riêng **khả năng job khởi động lại** với **tính đúng của dữ liệu sau khi khởi động lại**. Ví dụ, một job đã hồi phục về trạng thái RUNNING nhưng sink đã ghi trùng dữ liệu ngoài giao dịch vẫn cần đối soát.

Nâng cấp phiên bản lớn cần xem release notes của framework, connector, serializer, state và checkpoint. Không có bảo đảm rằng có thể lấy bất kỳ checkpoint/savepoint cũ nào và mở bằng phiên bản mới.

## 12. Cách chọn Flink hay Spark cho một yêu cầu cụ thể

Trước khi chọn công cụ, hãy ghi rõ các câu hỏi nghiệp vụ:

1. **Nguồn dữ liệu hữu hạn hay liên tục?** Tệp cuối ngày, bảng snapshot hay sự kiện không có điểm kết thúc?
2. **Yêu cầu độ trễ nào?** Kết quả cần sau vài giây, vài phút, hay hoàn tất vào sáng hôm sau?
3. **Có state theo key và event time phức tạp không?** Có join hai luồng, timer, deduplication, sự kiện đến muộn, watermark hoặc cửa sổ dài?
4. **Đội ngũ đã có hạ tầng gì?** Lakehouse, Spark SQL, Flink, Kafka, connector, orchestration, hệ thống observability?
5. **Nguồn/đích bảo đảm điều gì?** Replay, checkpoint, transaction, idempotency, retry và giới hạn tốc độ?
6. **Dữ liệu có phân bố lệch không?** Một số key nóng có chiếm phần lớn lưu lượng không?
7. **Cần vận hành và kiểm chứng ra sao?** SLA, cảnh báo, kiểm thử khôi phục và báo cáo độ đúng của kết quả?

### Bảng quyết định gợi ý

| Tình huống | Hướng ưu tiên thử nghiệm | Lý do |
| --- | --- | --- |
| ETL/SQL cuối ngày trên tập dữ liệu lớn, hạ tầng data lake đã dùng Spark | **Spark batch** | Tận dụng Spark SQL, hệ sinh thái data lake và quy trình batch hiện có. |
| Luồng sự kiện liên tục với state phức tạp, event-time và yêu cầu độ trễ thấp | **Flink streaming** | Mô hình stateful stream và operator liên tục thường phù hợp để thiết kế/kiểm soát chi tiết. |
| Truy vấn tổng hợp streaming vừa phải; tổ chức đã vận hành Spark tốt | **Spark Structured Streaming** | Tận dụng DataFrame/SQL và công cụ giám sát Spark; kiểm thử latency/state theo SLA. |
| Job bounded cần dùng chung biểu thức Table/SQL với hệ thống Flink streaming | **Flink bounded/batch** | Tái sử dụng engine và kỹ năng Flink nếu connector/tính năng đáp ứng. |
| Xử lý dữ liệu nhỏ trong một ứng dụng Java | **Java Collections/Stream API** | Dễ bảo trì hơn khi chưa có nhu cầu tính toán phân tán. |
| Bài toán có cả streaming thời gian thực và ETL batch nặng | **Có thể kết hợp Flink + Spark** | Một engine xử lý sự kiện, engine còn lại làm batch/analytics; cần quản lý schema, lineage và chi phí tích hợp. |

Các đề xuất là **điểm xuất phát để làm proof of concept**, không phải quy tắc tuyệt đối. Nếu yêu cầu thực tế khác giả định, lựa chọn có thể đảo ngược.

### Proof of concept nên chứng minh gì?

Thử với **cùng một mẫu dữ liệu và cùng quy tắc nghiệp vụ**:

- Lọc bản ghi không hợp lệ, chuẩn hóa trường, join dữ liệu bổ sung và tính tổng theo cửa sổ.
- Đưa sự kiện sai thứ tự, trễ, trùng, mất kết nối nguồn và sink chậm.
- Tạo lỗi worker giữa chừng, khởi động lại và đo số bản ghi bị trùng/mất.
- Theo dõi latency, throughput, kích thước state, backlog và chi phí hạ tầng.
- Đối soát đầu ra với kết quả tham chiếu từ một batch nhỏ có thể kiểm chứng.

Sau thử nghiệm, ghi lại độ trễ p95/p99, throughput, thời gian khôi phục, điều kiện connector và chất lượng dữ liệu. Đây là bằng chứng đáng tin cậy hơn các khẳng định hiệu năng chung chung.

## 13. Những nhầm lẫn phổ biến

| Nhận định | Đánh giá | Giải thích |
| --- | --- | --- |
| “Spark chỉ làm batch.” | **Sai.** | Spark Structured Streaming xử lý nguồn dữ liệu liên tục; mặc định dựa trên micro-batch. |
| “Flink chỉ dùng cho streaming.” | **Sai.** | Flink hỗ trợ xử lý bounded/batch và Table/SQL. |
| “Micro-batch thì không phải streaming.” | **Không chính xác.** | Đó là một mô hình thực thi của streaming, có đánh đổi riêng về latency và scheduling. |
| “Có watermark thì không thể mất hoặc trễ sự kiện.” | **Sai.** | Watermark là cơ chế tiến triển event-time; ngữ nghĩa sự kiện muộn phụ thuộc operator và chính sách. |
| “Checkpoint bảo đảm exactly-once trên mọi sink.” | **Sai.** | Nguồn, connector, khả năng replay, commit và idempotency mới quyết định bảo đảm end-to-end. |
| “Thêm executor/task là mọi join nhanh hơn.” | **Sai.** | Skew, shuffle, source/sink bottleneck, state và tài nguyên giới hạn khả năng mở rộng. |
| “Một câu SQL cho kết quả như nhau trên mọi engine streaming.” | **Không thể mặc định.** | Khả năng hỗ trợ join, window, state, sự kiện muộn và output mode khác nhau. |
| “Chọn framework xong là có kiểm chứng kết quả.” | **Sai.** | Cần quy tắc nghiệp vụ, quality checks, đối soát và xử lý lỗi riêng. |

## 14. Câu hỏi vận dụng

**Tình huống A.** Một doanh nghiệp nhập dữ liệu hóa đơn một lần mỗi đêm, join với danh mục sản phẩm và viết Parquet ra data lake. Đội ngũ đã vận hành Spark SQL. Công cụ nào có thể là lựa chọn khởi đầu?

**Gợi ý:** Spark batch hợp lý để thử trước nhờ sự phù hợp với SQL/ETL hữu hạn và hạ tầng sẵn có. Không phải vì Flink không thể xử lý batch.

**Tình huống B.** Hệ thống nhận sự kiện click liên tục, muốn phát hiện chuỗi bất thường theo người dùng trong vài giây và khôi phục state sau restart. Nên xem kỹ khả năng nào?

**Gợi ý:** So sánh stateful processing, event-time/timer, latency, checkpoint và vận hành dài hạn. Flink là ứng viên đáng thử; Structured Streaming cũng cần đánh giá theo API và SLA thực tế.

**Tình huống C.** Cả Flink và Spark đều đã đọc cùng sự kiện Kafka. Hệ thống thanh toán bên ngoài nhận hai yêu cầu cập nhật khi job restart. Đây có chắc là lỗi checkpoint của engine?

**Gợi ý:** Chưa đủ căn cứ. Cần kiểm tra connector, thao tác commit của sink và idempotency. Một side effect ngoài giao dịch có thể bị lặp dù engine phục hồi đúng state của chính nó.

**Tình huống D.** Một stream-stream join giữ state tăng liên tục vì không có quy định thời gian chờ tối đa. Tăng RAM có phải giải pháp căn bản?

**Gợi ý:** Không. Cần đặt điều kiện join/event-time, watermark hoặc TTL theo nghiệp vụ, giới hạn thời gian giữ state và đối soát bản ghi trễ. Tăng RAM chỉ hoãn lúc cạn tài nguyên.

**Ghi nhớ:** Flink và Spark đều là công cụ xử lý dữ liệu phân tán, nhưng **Flink đặt xử lý luồng có trạng thái vào trung tâm kiến trúc**, còn **Spark nổi bật với tính toán batch/SQL phân tán và mở rộng sang Structured Streaming**. Quyết định công cụ phải dựa vào tính bounded/unbounded, SLA độ trễ, state, connector, khả năng phục hồi, chi phí vận hành và tính đúng của kết quả. Đối với DATA_PROCESSING, Java Collections/Stream API vẫn là nền tảng để hiểu các phép biến đổi; Flink hoặc Spark cung cấp cơ chế chạy chúng trên kiến trúc phân tán và quản lý vòng đời thực thi.

