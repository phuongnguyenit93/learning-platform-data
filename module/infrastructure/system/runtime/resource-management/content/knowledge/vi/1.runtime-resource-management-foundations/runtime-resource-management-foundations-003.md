# CPU-bound, memory-bound và I/O-bound trong luồng xử lý

Một ứng dụng có thể phản hồi chậm vì nhiều lý do khác nhau. Có lúc CPU phải tính toán quá nhiều; có lúc ứng dụng cấp phát và giữ quá nhiều dữ liệu; cũng có lúc các luồng xử lý chủ yếu chờ cơ sở dữ liệu, ổ đĩa hoặc dịch vụ bên ngoài. Ba tình huống này thường được gọi là **CPU-bound**, **memory-bound** và **I/O-bound**.

Phân biệt đúng loại giới hạn giúp chọn cách xử lý phù hợp. Tăng số thread có thể giúp tận dụng thời gian chờ I/O, nhưng thường không làm một tác vụ tính toán nặng chạy nhanh hơn. Tăng heap có thể giảm áp lực cấp phát trong một số trường hợp, nhưng không sửa được memory leak và còn có thể khiến container vượt giới hạn bộ nhớ. Tăng số kết nối tới cơ sở dữ liệu có thể làm tình trạng quá tải phía database nghiêm trọng hơn.

Trong quản lý tài nguyên runtime, cần nhìn cả CPU, heap và off-heap, thread, file, socket, connection pool và buffer. Người vận hành cần kiểm soát vòng đời cấp phát và thu hồi, đặt timeout, giới hạn tải, theo dõi chỉ số JVM/container, rồi xác định nơi phát sinh nghẽn hoặc rò rỉ. Việc phân loại CPU-bound, memory-bound và I/O-bound là bước đầu để thực hiện những công việc đó có căn cứ.

## 1. Một luồng xử lý sử dụng nhiều loại tài nguyên

Một request đi qua nhiều công đoạn. Ví dụ, API nhận JSON, kiểm tra dữ liệu, truy vấn database, biến đổi kết quả rồi gửi response:

```mermaid
flowchart LR
    A[Nhận request] --> B[Parse và validate]
    B --> C[Truy vấn database]
    C --> D[Biến đổi dữ liệu]
    D --> E[Tuần tự hóa response]
    E --> F[Gửi response]
```

Các công đoạn có thể sử dụng tài nguyên như sau:

| Công đoạn | Tài nguyên thường chi phối | Ví dụ |
|---|---|---|
| Parse, validate, tính toán | CPU và memory | Parse JSON lớn, kiểm tra biểu thức, tính tổng |
| Đọc hoặc ghi database | I/O, socket, connection pool | Chờ truy vấn hoặc chờ lấy connection |
| Biến đổi kết quả | CPU và memory | Sắp xếp, lọc, ánh xạ hàng nghìn bản ghi |
| Tuần tự hóa response | CPU và memory | Chuyển object thành JSON, nén dữ liệu |
| Gửi response | I/O và buffer | Chờ socket hoặc client đọc dữ liệu |

Một request vì thế có thể chịu nhiều loại giới hạn cùng lúc. Khi database trả kết quả nhanh hơn, thời gian biến đổi dữ liệu có thể trở thành phần chi phối. Khi tải tăng, lượng object tạm thời tăng lên và GC có thể làm CPU bận hơn. Phân loại bound mô tả **tài nguyên đang giới hạn hiệu năng trong một điều kiện tải cụ thể**, chứ không phải nhãn cố định của toàn bộ ứng dụng.

## 2. Hiểu đúng khái niệm “bound”

Một workload được gọi là *bound* bởi một tài nguyên khi năng lực hoặc thời gian chờ liên quan đến tài nguyên đó đang giới hạn thông lượng hay độ trễ của workload.

- **CPU-bound:** thời gian thực thi lệnh trên CPU là phần chi phối. Công việc cần nhiều phép tính và không thể hoàn tất nhanh hơn nếu không có thêm năng lực tính toán hoặc thuật toán hiệu quả hơn.
- **Memory-bound:** khả năng lưu giữ, cấp phát, truy cập hoặc băng thông bộ nhớ đang giới hạn xử lý. Trong ứng dụng runtime, cần phân biệt thiếu dung lượng bộ nhớ với giới hạn do tốc độ truy cập bộ nhớ.
- **I/O-bound:** thời gian chờ đọc hoặc ghi dữ liệu chiếm phần lớn. CPU có thể còn năng lực nhưng luồng xử lý phải đợi database, network, filesystem hoặc một dịch vụ khác.

Không nên kết luận chỉ từ một chỉ số đơn lẻ. CPU usage thấp không tự động chứng minh ứng dụng bị I/O-bound; thread có thể đang chờ lock. Heap đã dùng nhiều không tự động chứng minh có memory leak; đó có thể là cache có giới hạn hoặc tập dữ liệu hợp lệ. Cần đối chiếu chỉ số tài nguyên với thời gian từng công đoạn, hàng đợi và hành vi khi tải thay đổi.

## 3. CPU-bound: công việc bị giới hạn bởi năng lực tính toán

### 3.1. Cơ chế

Trong workload CPU-bound, các thread thường có nhiều công việc sẵn sàng chạy. Chúng dành phần lớn thời gian để thực thi lệnh thay vì chờ I/O. Khi năng lực CPU được cấp cho tiến trình đã sử dụng gần hết, request mới phải chờ được lập lịch hoặc chia sẻ CPU với các request đang chạy.

Ví dụ thường gặp:

- Mã hóa, giải mã, nén hoặc giải nén dữ liệu.
- Xử lý ảnh, âm thanh, video hoặc tài liệu.
- Tính toán thống kê, tổng hợp dữ liệu, sắp xếp và tìm kiếm trên tập dữ liệu lớn.
- Parse dữ liệu phức tạp, chạy biểu thức chính quy tốn kém hoặc thực hiện nhiều phép biến đổi object.
- Một vòng lặp có thuật toán chưa hiệu quả, lặp lại cùng phép tính hoặc xử lý quá nhiều dữ liệu không cần thiết.

### 3.2. Dấu hiệu nhận biết

Các dấu hiệu thường xuất hiện cùng nhau:

- CPU của process hoặc container duy trì ở mức cao trong thời gian tải ổn định.
- Số thread ở trạng thái runnable hoặc hàng đợi CPU tăng; thời gian chờ được cấp CPU tăng.
- Thông lượng không tăng tương ứng khi tăng tải, trong khi độ trễ tăng rõ rệt.
- Profiling cho thấy một số hàm hoặc call path chiếm phần lớn CPU time.
- Nếu chạy trong container có CPU quota, có thể xuất hiện throttling dù CPU tổng thể của máy host chưa cao.

CPU usage thấp không loại trừ hoàn toàn giới hạn CPU. Ví dụ, container chỉ được cấp một phần CPU nhỏ nên có thể bị giới hạn theo quota trước khi máy host bận. Cần xem CPU usage cùng quota, throttling và số CPU thực tế được cấp cho container.

### 3.3. Cách xử lý

Ưu tiên tìm phần công việc tiêu tốn CPU và giảm lượng tính toán cần thiết:

1. **Đo trước khi tối ưu.** Dùng profiler hoặc Java Flight Recorder (JFR) để xác định call path tiêu tốn CPU. Flame graph hữu ích để nhìn nhanh các hàm chiếm nhiều thời gian.
2. **Cải thiện thuật toán và cấu trúc dữ liệu.** Giảm vòng lặp thừa, tránh tính lại kết quả có thể tái sử dụng, chọn cấu trúc dữ liệu phù hợp và giới hạn kích thước đầu vào.
3. **Giảm chi phí xử lý trên mỗi request.** Chỉ parse hoặc serialize dữ liệu cần thiết; cân nhắc xử lý theo luồng thay vì tạo nhiều bản sao dữ liệu.
4. **Song song hóa có giới hạn.** Chia nhỏ công việc độc lập có thể tăng thông lượng nếu còn CPU. Tuy nhiên, tạo quá nhiều thread làm tăng context switching, tranh chấp lock và bộ nhớ stack.
5. **Đặt giới hạn tải phù hợp.** Giới hạn concurrency và độ dài hàng đợi để tránh nhận nhiều công việc hơn khả năng xử lý. Trong container, xác nhận CPU request/limit phù hợp với mục tiêu vận hành.

Tăng thread pool không tạo thêm năng lực CPU. Nếu tất cả core đã bận, tăng số thread thường chỉ làm nhiều tác vụ tranh nhau cùng một năng lực tính toán. Chỉ tăng số CPU được cấp khi hệ thống còn có thể mở rộng tài nguyên và phép đo xác nhận CPU là giới hạn thực sự.

## 4. Memory-bound: xử lý bị giới hạn bởi bộ nhớ

### 4.1. Hai dạng giới hạn cần phân biệt

Thuật ngữ *memory-bound* được dùng theo nhiều nghĩa. Khi phân tích ứng dụng, nên tách ít nhất hai dạng:

- **Giới hạn dung lượng:** tiến trình cần giữ nhiều dữ liệu hơn lượng bộ nhớ được cấp. Heap tăng cao, off-heap hoặc native memory chiếm nhiều RAM, container tiến gần memory limit, hoặc hệ thống phải thu hồi bộ nhớ thường xuyên.
- **Giới hạn tốc độ truy cập:** CPU thường xuyên phải chờ dữ liệu từ RAM do working set lớn, cache miss nhiều hoặc băng thông bộ nhớ bị bão hòa. Trường hợp này có thể xảy ra ngay cả khi còn dung lượng RAM.

Trong hệ thống Java, memory-bound ở cấp ứng dụng thường được quan sát trước tiên qua áp lực dung lượng, tốc độ cấp phát và hoạt động garbage collection (GC). Không nên dùng heap usage để đại diện cho toàn bộ bộ nhớ của process.

### 4.2. Những vùng bộ nhớ của một ứng dụng runtime

Khi điều tra bộ nhớ, cần nhìn các vùng chính:

| Vùng bộ nhớ | Nội dung ví dụ | Điều cần theo dõi |
|---|---|---|
| Java heap | Object, collection, cache | Heap sau GC, allocation rate, GC pause |
| Metaspace | Metadata của class | Mức sử dụng, class loading và unloading |
| Thread stack | Stack riêng của từng thread | Số thread và tổng dung lượng stack |
| Direct/off-heap buffer | Buffer ngoài heap, thư viện native | Direct memory, native memory và vòng đời buffer |
| Native memory khác | JVM, thư viện native, cấu trúc runtime | RSS, native memory tracking nếu được bật |

Một process có thể có heap còn thấp nhưng RSS của container đã cao do direct buffer, thread stack hoặc native memory. Ngược lại, heap có thể thường xuyên tăng rồi giảm sau GC mà chưa chắc là leak.

### 4.3. Dấu hiệu nhận biết

- Allocation rate cao: ứng dụng tạo object tạm thời với tốc độ lớn.
- GC chạy thường xuyên, tốn nhiều CPU hoặc có pause dài; sau GC, lượng heap được giữ lại vẫn cao.
- Heap hoặc RSS tăng dần qua thời gian và không giảm theo vòng đời workload dự kiến.
- Container tiến sát memory limit, bị OOM kill hoặc JVM báo `OutOfMemoryError`.
- Direct buffer, native memory, số thread hoặc cache tăng mà heap dump không giải thích được.
- Khi tập dữ liệu lớn hơn, hiệu năng giảm mạnh do cache miss, paging hoặc băng thông bộ nhớ bị giới hạn.

Phân biệt các tình huống sau rất quan trọng:

- **Memory leak:** đối tượng hoặc vùng nhớ không còn cần thiết nhưng vẫn được giữ tham chiếu hoặc không được giải phóng. Mức sử dụng có xu hướng tăng theo thời gian và không trở về mức nền.
- **Allocation pressure:** ứng dụng tạo nhiều object ngắn hạn. GC hoạt động nhiều nhưng object thường được thu hồi; giảm allocation có thể cải thiện hiệu năng.
- **Working set lớn hợp lệ:** ứng dụng cần giữ nhiều dữ liệu để phục vụ chức năng, chẳng hạn cache hoặc dữ liệu đang xử lý. Cần giới hạn kích thước và chính sách lưu giữ.
- **Thiếu giới hạn tài nguyên:** lượng dữ liệu đầu vào, số request đồng thời hoặc số buffer không được chặn, khiến nhu cầu bộ nhớ tăng theo tải.

### 4.4. Cách xử lý

1. **Đo đúng phạm vi.** Theo dõi heap sau GC, allocation rate, GC pause, RSS/container working set, direct memory, số thread và memory limit. Dùng GC log, heap dump hoặc native memory tracking khi phù hợp.
2. **Tìm nơi giữ hoặc tạo dữ liệu.** Allocation profiling giúp tìm object được tạo nhiều; heap dump giúp lần theo đường tham chiếu giữ object lâu; số liệu native giúp điều tra phần ngoài heap.
3. **Giới hạn dữ liệu và vòng đời.** Đặt kích thước tối đa cho request/body, collection, cache và buffer. Thu hồi tài nguyên đúng lúc, đóng stream/socket/file và giải phóng buffer theo API sở hữu nó.
4. **Tránh giữ toàn bộ dữ liệu nếu không cần.** Dùng streaming, pagination hoặc xử lý theo batch thay vì đọc toàn bộ tập dữ liệu lớn vào heap.
5. **Kiểm soát concurrency.** Mỗi request đồng thời có thể giữ object, buffer và kết quả truy vấn. Giới hạn số request đang xử lý và áp dụng backpressure để bộ nhớ không tăng theo hàng đợi.
6. **Điều chỉnh heap và GC sau khi hiểu nguyên nhân.** Tăng heap chỉ hữu ích khi ứng dụng thực sự cần working set lớn hơn và container còn đủ RAM. Heap quá lớn có thể làm GC tốn kém hơn hoặc khiến tổng memory vượt giới hạn container.

Object pooling không phải lúc nào cũng tốt. Pool giữ object sống lâu hơn, làm tăng bộ nhớ nền và có thể tạo tranh chấp khi nhiều thread dùng chung. Chỉ dùng pool khi chi phí tạo/hủy đã được đo là đáng kể và pool có giới hạn kích thước, thời gian giữ cùng quy tắc thu hồi rõ ràng.

## 5. I/O-bound: phần lớn thời gian dành để chờ dữ liệu

### 5.1. Cơ chế

Trong workload I/O-bound, một công đoạn cần dữ liệu từ bên ngoài hoặc từ thiết bị lưu trữ. CPU có thể còn rảnh trong khi thread chờ database trả kết quả, chờ network, chờ filesystem hoặc chờ một dịch vụ từ xa.

Các nguồn I/O thường gặp:

- Database, message broker, cache server và dịch vụ HTTP bên ngoài.
- Đọc/ghi file, object storage hoặc hệ thống lưu trữ mạng.
- Socket, DNS, TLS handshake và truyền dữ liệu qua network.
- Chờ lấy connection từ connection pool hoặc chờ một tài nguyên I/O có giới hạn.

Ví dụ, một API cần 4 ms CPU để xác thực và biến đổi dữ liệu, nhưng mất 70 ms chờ database. Tổng thời gian xử lý gần 74 ms; thời gian chờ I/O chi phối độ trễ. Thêm CPU thường không cải thiện đáng kể nếu database vẫn mất 70 ms.

### 5.2. Dấu hiệu nhận biết

- CPU usage thấp hoặc trung bình trong khi độ trễ request cao.
- Distributed trace cho thấy thời gian ở một lời gọi database, HTTP hoặc filesystem chiếm phần lớn request.
- Nhiều thread chờ I/O; số request đang chờ tăng lên.
- Connection pool có nhiều connection đang sử dụng, hàng đợi chờ lấy connection dài hoặc thời gian acquire tăng.
- Latency, timeout hoặc error của dịch vụ phụ thuộc tăng cùng lúc với latency của ứng dụng.
- Thông lượng không tăng khi tăng số thread vì hệ thống phụ thuộc bên ngoài đã bão hòa.

Thread dump có thể cho thấy thread đang chờ, nhưng một trạng thái `WAITING` hoặc `BLOCKED` riêng lẻ chưa đủ để kết luận I/O-bound. Thread có thể đang chờ lock, condition hoặc queue nội bộ. Hãy kết hợp thread dump với trace, metric của connection pool và metric của dependency.

### 5.3. Cách xử lý

- **Giảm thời gian chờ từ nguồn.** Tối ưu query, index, số lần gọi dịch vụ, payload và vị trí lưu trữ. Gom các lần gọi độc lập khi điều đó giảm round trip mà không làm tăng tải ngoài ý muốn.
- **Đặt timeout và deadline.** Mỗi lời gọi cần timeout phù hợp; tổng deadline của request phải giới hạn thời gian cộng dồn. Hủy công việc không còn hữu ích khi request đã hết hạn.
- **Giới hạn connection và concurrency.** Cấu hình connection pool theo năng lực database hoặc dịch vụ đích. Theo dõi active, idle, pending và thời gian chờ acquire; tăng pool chỉ khi dependency có thể phục vụ thêm kết nối.
- **Dùng mô hình xử lý phù hợp.** Với I/O blocking, thread pool có thể giúp thread khác tiếp tục làm việc trong lúc một thread chờ, nhưng pool phải có giới hạn. Với workload phù hợp, non-blocking I/O hoặc async có thể giảm số thread phải giữ trong thời gian chờ.
- **Áp dụng backpressure và bulkhead.** Giới hạn số request đang chờ hoặc đang gọi tới từng dependency; tách pool theo loại công việc để một dependency chậm không chiếm hết tài nguyên của các luồng khác.
- **Retry có kiểm soát.** Chỉ retry khi thao tác an toàn hoặc có tính idempotent, giới hạn số lần, dùng backoff và jitter. Retry dồn dập có thể khuếch đại sự cố của dependency.
- **Cache có chủ đích.** Cache dữ liệu đọc nhiều có thể giảm round trip, nhưng cần giới hạn dung lượng, thời gian sống và cách làm mới để tránh biến vấn đề I/O thành memory pressure hoặc dữ liệu cũ.

Async không làm database hay network phản hồi nhanh hơn. Nó chỉ thay đổi cách ứng dụng sử dụng thread trong thời gian chờ. Nếu không giới hạn số tác vụ async đang chờ, hàng đợi và số request in-flight vẫn có thể tăng đến mức cạn bộ nhớ hoặc connection.

## 6. So sánh ba loại giới hạn

| Tiêu chí | CPU-bound | Memory-bound | I/O-bound |
|---|---|---|---|
| Tài nguyên chi phối | Năng lực tính toán | Dung lượng hoặc tốc độ truy cập bộ nhớ | Thiết bị hoặc dịch vụ cung cấp dữ liệu |
| Hành vi phổ biến | Thread runnable, CPU bận | Allocation/GC hoặc working set lớn | Thread chờ I/O, dependency phản hồi chậm |
| Chỉ số cần xem | CPU usage, throttling, CPU time, run queue | Heap sau GC, allocation rate, GC, RSS, direct/native memory | Dependency latency, pool pending, timeout, network/disk latency |
| Hướng tối ưu đầu tiên | Giảm phép tính, cải thiện thuật toán | Giảm dữ liệu cần giữ/cấp phát, kiểm soát vòng đời | Giảm round trip và thời gian chờ, giới hạn concurrency |
| Rủi ro khi tăng tài nguyên sai cách | Thêm thread làm tranh chấp CPU | Tăng heap làm vượt memory limit | Tăng thread/connection làm dependency quá tải |

Các loại giới hạn có thể nối tiếp hoặc khuếch đại lẫn nhau. Ví dụ, một query trả về quá nhiều bản ghi vừa làm tăng thời gian I/O, vừa tăng allocation và thời gian serialize. GC có thể tiêu tốn CPU khiến hệ thống trông giống CPU-bound. Một connection pool quá nhỏ tạo hàng đợi nội bộ dù database còn khả năng xử lý; một pool quá lớn lại có thể làm database bão hòa.

## 7. Quy trình xác định bottleneck trong thực tế

### Bước 1: Chốt workload và điều kiện đo

Ghi lại endpoint hoặc job cần điều tra, kích thước dữ liệu, tốc độ request, concurrency, tỷ lệ lỗi và thời gian đo. So sánh các lần đo dưới điều kiện gần tương đương. Dùng latency p50, p95, p99 cùng throughput để thấy cả trải nghiệm trung bình và phần request chậm.

### Bước 2: Chia thời gian theo công đoạn

Dùng distributed tracing hoặc instrumentation để đo thời gian parse, truy vấn, xử lý, serialize và gửi dữ liệu. Tách **CPU time** khỏi **wall-clock time** nếu công cụ hỗ trợ: CPU time thể hiện thời gian thực thi trên CPU, còn wall-clock time bao gồm cả thời gian chờ.

Ví dụ một request có số liệu:

| Công đoạn | Wall-clock time |
|---|---:|
| Parse và validate | 3 ms |
| Chờ database | 35 ms |
| Biến đổi dữ liệu | 4 ms |
| Serialize và gửi response | 8 ms |
| **Tổng** | **50 ms** |

Trong ví dụ này, database chiếm phần lớn thời gian. Bước tiếp theo là kiểm tra query, connection pool và database latency. Tối ưu vòng lặp trong phần biến đổi 4 ms khó tạo ra thay đổi lớn cho tổng 50 ms.

### Bước 3: Đối chiếu với metric của runtime và container

| Nhóm | Metric nên xem | Câu hỏi cần trả lời |
|---|---|---|
| CPU | Process/container CPU, CPU quota, throttling, thread runnable, profiler | CPU có bão hòa hoặc bị quota giới hạn không? Hàm nào tiêu tốn CPU? |
| Memory | Heap sau GC, allocation rate, GC pause, RSS, direct/native memory, container limit | Bộ nhớ tăng do giữ object, tạo object tạm hay dùng native/off-heap? |
| Thread | Số thread, trạng thái thread, pool active/queue/rejected | Thread đang tính toán, chờ I/O hay chờ lock? Hàng đợi có tăng không? |
| I/O | Database/query latency, connection pool, HTTP client pool, socket, disk/network latency | Dependency nào chậm? Có đang chờ lấy connection hoặc chờ dữ liệu không? |
| File/socket/buffer | Số file descriptor, socket, buffer đang mở hoặc đang giữ | Có tài nguyên không được đóng hoặc buffer không được thu hồi không? |

Tên metric và cách thu thập phụ thuộc framework, JVM, container runtime và hệ thống quan sát đang dùng. Cần kiểm tra đơn vị, phạm vi đo và cách lấy mẫu trước khi so sánh.

### Bước 4: Tạo giả thuyết và kiểm chứng từng yếu tố

Chọn một giả thuyết có thể kiểm tra, chẳng hạn query chậm, allocation rate cao hoặc CPU throttling. Thay đổi một yếu tố trong môi trường kiểm thử hoặc một đợt tải có kiểm soát, rồi đo lại cùng tập metric. Tránh thay đồng thời heap, thread pool, connection pool và timeout vì khi kết quả thay đổi sẽ khó xác định nguyên nhân.

### Bước 5: Đặt giới hạn để hệ thống suy giảm có kiểm soát

Sau khi xử lý bottleneck, thiết lập các giới hạn bảo vệ runtime:

- Giới hạn concurrency và kích thước queue cho từng nhóm công việc.
- Đặt timeout/deadline cho database, HTTP, socket và thao tác file có thể chờ.
- Giới hạn kích thước request, batch, cache và buffer.
- Đóng file, socket, stream và connection đúng vòng đời; trả tài nguyên về pool sau khi dùng.
- Theo dõi rejected task, timeout, pool pending, GC và memory limit để phát hiện sớm dấu hiệu quá tải.

## 8. Ví dụ: phân tích một API tổng hợp dữ liệu

Giả sử API đọc dữ liệu từ database, tính điểm cho từng bản ghi rồi trả về JSON. Có ba tình huống khác nhau:

**Tình huống A — CPU-bound:** database trả kết quả nhanh, nhưng tính điểm và sắp xếp trên hàng trăm nghìn bản ghi chiếm phần lớn CPU time. Profiler chỉ ra hàm tính điểm được gọi lặp lại nhiều lần. Hướng xử lý là giảm số lần tính, tối ưu thuật toán, giới hạn kích thước kết quả và chỉ song song hóa trong ngân sách CPU cho phép.

**Tình huống B — Memory-bound:** API tải toàn bộ bản ghi vào một collection, tạo thêm nhiều object trung gian rồi serialize. Heap tăng nhanh, allocation rate cao và GC hoạt động liên tục. Hướng xử lý là phân trang hoặc streaming, bỏ các bản sao không cần thiết, giới hạn batch và concurrency, sau đó mới đánh giá lại heap/GC.

**Tình huống C — I/O-bound:** phần tính điểm chỉ mất vài mili giây nhưng query mất hàng trăm mili giây. Trace cho thấy thời gian chờ database chiếm phần lớn request; connection pool có nhiều request pending. Hướng xử lý là kiểm tra query/index, tải database và cấu hình pool. Tăng số thread ứng dụng mà không kiểm tra năng lực database có thể chỉ làm số request chờ tăng lên.

Ba tình huống có thể cùng xuất hiện trong một API. Vì vậy, quyết định tối ưu cần dựa trên công đoạn đang chi phối trong phép đo hiện tại và phải được xác nhận lại sau mỗi thay đổi.

## 9. Những nhầm lẫn thường gặp

- **“CPU thấp nghĩa là ứng dụng còn khỏe.”** Ứng dụng vẫn có thể chậm do database, network, lock hoặc connection pool. Cần xem thời gian chờ và hàng đợi.
- **“Heap cao nghĩa là memory leak.”** Heap có thể chứa cache hoặc dữ liệu hợp lệ. Quan sát xu hướng sau GC và đường tham chiếu giữ object trước khi kết luận.
- **“Tăng thread sẽ tăng throughput.”** Điều này có thể đúng với một số workload I/O blocking khi còn capacity ở dependency. Với CPU-bound hoặc dependency đã bão hòa, thêm thread có thể làm tình hình xấu hơn.
- **“Async luôn nhanh hơn.”** Async giúp sử dụng thread hiệu quả trong lúc chờ, nhưng không rút ngắn thời gian của dependency và vẫn cần giới hạn số tác vụ đang chờ.
- **“Tăng connection pool sẽ giảm thời gian chờ.”** Chỉ đúng nếu pool là giới hạn và hệ thống đích còn sức phục vụ. Nếu database đã bão hòa, tăng kết nối làm tranh chấp và latency tăng.
- **“Tăng heap giải quyết được OOM.”** OOM có thể đến từ heap, direct memory, native memory, thread stack hoặc container limit. Phải xác định vùng bộ nhớ và giới hạn thực tế trước khi điều chỉnh.
- **“Một ứng dụng chỉ thuộc một loại bound.”** Loại giới hạn thay đổi theo endpoint, kích thước dữ liệu, concurrency và trạng thái dependency.

## 10. Ghi nhớ khi vận hành

Khi một luồng xử lý chậm, hãy lần theo request từ đầu đến cuối và xác định thời gian được dùng ở đâu. Nếu thread chủ yếu thực thi phép tính và CPU bị bão hòa, điều tra CPU-bound. Nếu ứng dụng bị giới hạn bởi dung lượng, allocation, GC hoặc tốc độ truy cập bộ nhớ, điều tra memory-bound. Nếu phần lớn thời gian nằm ở việc chờ database, network, filesystem hoặc connection pool, điều tra I/O-bound.

Sau khi tìm được nguyên nhân, chọn biện pháp tác động đúng tài nguyên: giảm phép tính; kiểm soát dữ liệu và vòng đời bộ nhớ; hoặc giảm thời gian chờ và giới hạn tải lên dependency. Cuối cùng, xác nhận bằng cùng bộ metric về latency, throughput, lỗi, CPU, memory, thread và pool. Cách làm này giúp quản lý tài nguyên runtime dựa trên bằng chứng, tránh điều chỉnh thread, heap hay connection pool theo cảm tính.
