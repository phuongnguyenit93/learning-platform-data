# Ngân sách CPU, heap, native memory và số thread

Một ứng dụng runtime chỉ hoạt động ổn định khi lượng tài nguyên nó sử dụng nằm trong giới hạn mà môi trường có thể cung cấp. Nếu đặt heap quá lớn, JVM có thể đẩy tổng bộ nhớ process vượt memory limit của container. Nếu tạo quá nhiều thread, bộ nhớ stack và chi phí lập lịch tăng lên. Nếu cấp CPU thấp hơn nhu cầu xử lý, hàng đợi và độ trễ tăng; nếu cấp quá nhiều CPU hoặc connection mà dependency không đáp ứng được, tài nguyên vẫn bị lãng phí.

**Ngân sách tài nguyên** là cách chia năng lực CPU và bộ nhớ thành các phần có mục đích, giới hạn và khoảng dự phòng rõ ràng. Với ứng dụng Java, cần lập ngân sách riêng cho CPU, Java heap, native memory và thread, sau đó kiểm tra tổng thể ở cấp process và container. Các con số phải xuất phát từ tải đo được, giới hạn triển khai và mục tiêu dịch vụ; không nên lấy một cấu hình mẫu rồi áp dụng cho mọi ứng dụng.

Trong phạm vi quản lý tài nguyên runtime, ngân sách cần gắn với vòng đời cấp phát và thu hồi, timeout, giới hạn tải, chỉ số JVM/container và khả năng phát hiện nghẽn hoặc rò rỉ. Mục tiêu là giúp ứng dụng xử lý tải dự kiến, chịu được biến động hợp lý và suy giảm có kiểm soát khi chạm giới hạn.

## 1. Ngân sách tài nguyên gồm những gì?

Một request có thể tiêu thụ CPU để tính toán, heap để giữ object, native memory cho buffer hoặc thư viện hệ thống, và thread để thực thi hoặc chờ I/O. Những phần này liên quan với nhau:

```mermaid
flowchart TD
    A[Giới hạn tài nguyên container] --> B[Ngân sách CPU]
    A --> C[Ngân sách bộ nhớ]
    C --> D[Java heap]
    C --> E[Native memory]
    E --> F[Thread stack]
    E --> G[Direct buffer, metaspace, JVM và thư viện native]
    B --> H[Thread và worker pool]
    D --> I[Object, cache, dữ liệu request]
    H --> J[Concurrency và hàng đợi]
    I --> J
    G --> J
```

| Thành phần | Ý nghĩa ngân sách | Rủi ro khi không kiểm soát |
|---|---|---|
| CPU | Năng lực tính toán được cấp và phần dự phòng cho tải tăng | CPU throttling, hàng đợi runnable, độ trễ tăng |
| Java heap | Dung lượng cho object và collection trên heap | GC quá thường xuyên, pause dài, `OutOfMemoryError` |
| Native memory | Bộ nhớ ngoài heap cho JVM, stack, direct buffer và thư viện native | RSS vượt giới hạn dù heap còn thấp, container bị OOM kill |
| Thread | Số luồng được phép tồn tại và chạy đồng thời | Stack tiêu thụ bộ nhớ, context switching, cạn PID hoặc file descriptor |
| Queue và concurrency | Số công việc được nhận, chờ và xử lý cùng lúc | Hàng đợi phình to, giữ object lâu, tăng latency và memory pressure |

Ngân sách phải nhất quán. Ví dụ, tăng số request đồng thời thường làm tăng số object đang sống, số buffer đang giữ và nhu cầu connection. Vì vậy, giới hạn CPU, heap, native memory, thread và queue không thể được thiết kế độc lập.

## 2. Bắt đầu từ giới hạn triển khai và mục tiêu dịch vụ

Trước khi tính ngân sách, xác định rõ phạm vi:

- Ứng dụng chạy trên máy ảo, máy vật lý hay container; nếu là container thì CPU và memory request/limit là bao nhiêu?
- Một instance xử lý endpoint, consumer hoặc job nào? Tốc độ tải bình thường, tải đỉnh và kích thước dữ liệu ra sao?
- Mục tiêu throughput, latency p95/p99, tỷ lệ lỗi và thời gian phục hồi là gì?
- Có sidecar, agent hoặc tiến trình phụ dùng chung giới hạn container/pod không?
- JVM, framework, thư viện native và mô hình thread đang dùng là gì?

Phải phân biệt giới hạn của process, container, pod và node. Nếu một pod có nhiều container, tổng nhu cầu của chúng phải nằm trong năng lực node và chính sách cấp phát. Nếu container có memory limit riêng, JVM và mọi phần native của process phải cùng nằm trong giới hạn đó. Không thể chỉ cộng heap rồi coi đó là tổng bộ nhớ cần thiết.

Ngân sách thường được biểu diễn theo ba lớp:

1. **Giới hạn cứng:** CPU quota, memory limit, giới hạn PID hoặc giới hạn do nền tảng đặt.
2. **Ngân sách vận hành:** phần tài nguyên dự kiến dùng cho ứng dụng ở tải mục tiêu.
3. **Khoảng dự phòng:** phần còn lại dành cho burst, GC, biến động dữ liệu, hoạt động nền và sai số đo.

Khoảng dự phòng không phải tài nguyên để mặc định sử dụng hết. Nếu ứng dụng liên tục chạm vào phần này, cần đánh giá lại tải, cấu hình hoặc năng lực cấp phát.

## 3. Lập ngân sách CPU

### 3.1. Hiểu năng lực CPU thực tế

CPU budget thường được biểu diễn bằng số core hoặc vCPU mà process có thể sử dụng. Trong container, cần xem CPU limit/quota và số CPU JVM nhận diện được. CPU của node còn trống không có nghĩa container được quyền sử dụng toàn bộ năng lực đó.

CPU của ứng dụng được dùng cho nhiều hoạt động:

- Xử lý nghiệp vụ trên request hoặc message.
- Parse, validate, serialize, nén, mã hóa và giải mã.
- Garbage collection, JIT compilation và hoạt động nội bộ của JVM.
- Scheduler, framework, logging, metrics và các tác vụ nền.
- Thư viện native hoặc agent chạy trong cùng process.

Khi tính CPU budget, cần đo CPU của toàn process/container và dùng profiler để tìm phần tiêu thụ bên trong. Chỉ đo thời gian của hàm nghiệp vụ có thể bỏ sót GC, JIT hoặc thư viện native.

### 3.2. Ước lượng nhu cầu CPU từ tải

Một cách ước lượng đơn giản là nhân tốc độ xử lý với CPU time trung bình cho mỗi đơn vị công việc:

\[
\text{CPU cores cần dùng} \approx \lambda \times S_{CPU}
\]

Trong đó:

- \(\lambda\) là throughput, tính bằng request hoặc job mỗi giây.
- \(S_{CPU}\) là CPU time tiêu thụ cho một request hoặc job, tính bằng giây.

Kết quả có đơn vị core. Đây là mức CPU trung bình cần để xử lý tải đó, chưa tính khoảng dự phòng và các biến động theo thời gian. Nếu muốn giữ mức sử dụng mục tiêu \(U\), có thể ước lượng năng lực cần cấp:

\[
\text{CPU capacity} \approx \frac{\lambda \times S_{CPU}}{U}
\]

\(U\) là tỷ lệ sử dụng mục tiêu nhỏ hơn 1, được chọn dựa trên đặc tính workload và mục tiêu latency. Đây là công cụ lập kế hoạch ban đầu; cần kiểm chứng bằng load test vì CPU time và hiệu năng không luôn tăng tuyến tính theo tải.

**Ví dụ:** một instance dự kiến nhận 80 request/giây. Mỗi request tiêu thụ trung bình 12 ms CPU, tức 0,012 giây:

\[
80 \times 0.012 = 0.96\ \text{core}
\]

Nếu chọn mức sử dụng mục tiêu minh họa là 65%, năng lực CPU ước lượng là:

\[
0.96 / 0.65 \approx 1.48\ \text{vCPU}
\]

Một giới hạn 2 vCPU có thể là điểm bắt đầu để thử tải trong ví dụ này. Kết quả cuối cùng còn phụ thuộc burst, GC, tác vụ nền, throttling, thời gian xử lý song song và latency mục tiêu. Con số 65% không phải ngưỡng bắt buộc cho mọi hệ thống.

### 3.3. Chỉ số dùng để xác nhận

| Chỉ số | Cách diễn giải |
|---|---|
| Process/container CPU usage | Mức CPU thực tế đang tiêu thụ |
| CPU quota và throttling | Process có bị giới hạn bởi quota dù node còn CPU không |
| CPU time theo request hoặc job | Chi phí tính toán của từng loại workload |
| Runnable thread và run queue | Có nhiều thread sẵn sàng chạy nhưng phải chờ CPU không |
| JFR/profiler | Hàm, call path hoặc hoạt động JVM nào tiêu tốn CPU |
| Throughput và latency p95/p99 | Hiệu năng có suy giảm khi CPU tăng hay không |

CPU usage cao kéo dài kèm throttling và latency tăng là tín hiệu cần xem lại CPU budget. CPU usage thấp nhưng latency cao có thể do I/O, lock hoặc queue; không nên tự động tăng CPU.

### 3.4. Đặt giới hạn và khoảng dự phòng

- Đặt CPU request/limit phù hợp với năng lực thực tế và chính sách triển khai.
- Đo cả tải nền lẫn tải đỉnh; tránh chỉ dựa trên mức trung bình.
- Theo dõi throttling và latency cùng nhau để thấy ảnh hưởng của quota.
- Giới hạn worker CPU-bound. Số worker chạy tính toán đồng thời cần được kiểm chứng theo số core hiệu dụng và đặc điểm tác vụ.
- Dành năng lực cho GC, JIT và hoạt động nền; không lập ngân sách bằng cách giả định toàn bộ CPU đều dành cho nghiệp vụ.

Tăng thread không làm tăng CPU quota. Khi core đã bận, thêm thread CPU-bound có thể tăng context switching và độ trễ mà không tăng thông lượng.

## 4. Lập ngân sách Java heap

### 4.1. Heap phục vụ điều gì?

Java heap là vùng JVM dùng để cấp phát phần lớn object Java. Heap cần đủ chỗ cho working set đang sống, object tạm thời trong quá trình xử lý và biến động do tốc độ cấp phát/thu hồi. Ngân sách heap phải dựa trên hành vi sau GC và tải thực tế, không chỉ dựa trên kích thước dữ liệu đầu vào.

Các nguồn sử dụng heap phổ biến:

- Object và collection gắn với request đang xử lý.
- Kết quả truy vấn, message đang tiêu thụ và batch đang xử lý.
- Cache, session, metadata ở cấp ứng dụng và dữ liệu dùng chung.
- Object tạm thời do parse, mapping, serialize và logging tạo ra.
- Hàng đợi công việc đang chờ thực thi.

### 4.2. Xác định heap budget

Theo dõi ít nhất các số liệu sau:

- Heap used và heap committed.
- Heap sau các chu kỳ GC phù hợp với collector đang dùng.
- Allocation rate và tốc độ promotion sang vùng sống lâu.
- Tần suất GC, thời gian pause và CPU dành cho GC.
- Số object đang sống, kích thước cache và dữ liệu được giữ bởi queue.

Heap sau GC cho biết lượng dữ liệu còn được giữ lại ở thời điểm đo. Nếu đường nền này tăng liên tục qua nhiều chu kỳ tải tương đương, cần điều tra object retention, cache hoặc leak. Nếu heap tăng nhanh rồi giảm mạnh sau GC, vấn đề có thể là allocation pressure hoặc batch quá lớn.

Một cách lập kế hoạch là bắt đầu từ live set ở tải mục tiêu, cộng khoảng tăng trưởng và vùng cho allocation burst/GC. Sau đó chạy thử dưới tải bình thường, tải đỉnh và tình huống phục hồi để kiểm tra. Không có một tỷ lệ dự phòng cố định phù hợp cho mọi garbage collector và workload.

### 4.3. Chọn Xms và Xmx

`-Xmx` đặt giới hạn heap tối đa. `-Xms` đặt kích thước heap ban đầu. Hai giá trị ảnh hưởng tới cách JVM sử dụng bộ nhớ và hành vi mở rộng heap.

```bash
java -Xms512m -Xmx1024m -jar app.jar
```

Ví dụ trên chỉ minh họa cú pháp; các giá trị không phải cấu hình khuyến nghị. Khi chọn chúng:

- Đảm bảo `Xmx` nằm trong ngân sách tổng bộ nhớ của process/container.
- Không đặt `Xmx` bằng toàn bộ memory limit vì JVM còn cần native memory và vùng dự phòng.
- Chọn `Xms` theo đặc điểm khởi động, tính ổn định tải và chính sách bộ nhớ của môi trường.
- Đo lại RSS và heap sau GC khi chạy lâu; heap max không thể đại diện cho tổng bộ nhớ process.
- Xem xét giới hạn heap khi chạy nhiều instance trên cùng node để tránh cộng dồn vượt năng lực máy.

Tăng `Xmx` có thể giảm GC trong trường hợp heap thực sự thiếu, nhưng cũng làm tăng lượng bộ nhớ JVM có thể sử dụng. Nếu nguyên nhân là cache không giới hạn, queue quá dài hoặc leak, tăng heap chỉ trì hoãn thời điểm chạm giới hạn.

## 5. Lập ngân sách native memory

### 5.1. Vì sao heap không phải toàn bộ bộ nhớ?

JVM process sử dụng bộ nhớ ngoài Java heap. Những phần quan trọng gồm:

| Thành phần native | Ví dụ |
|---|---|
| Metaspace | Metadata của class được nạp |
| Code cache | Mã máy được JIT biên dịch |
| Thread stack | Stack của platform thread |
| Direct buffer | Buffer ngoài heap dùng cho I/O hoặc thư viện |
| JVM và thư viện native | Cấu trúc nội bộ JVM, JNI, TLS, compression hoặc thư viện hệ thống |
| Bộ cấp phát và ánh xạ bộ nhớ | Native allocator, memory mapping và vùng nhớ phục vụ runtime |

Do đó, một process có heap còn thấp vẫn có thể dùng nhiều RSS. Ngược lại, `Xmx` là giới hạn heap tối đa, không có nghĩa toàn bộ dung lượng đó luôn resident trong RAM. Cần theo dõi heap, native memory, RSS và container memory cùng lúc.

### 5.2. Công thức ngân sách tổng bộ nhớ

Có thể bắt đầu bằng mô hình:

\[
M_{container} \geq M_{heap} + M_{native} + M_{headroom}
\]

Trong đó:

- \(M_{container}\) là memory limit khả dụng cho container.
- \(M_{heap}\) là ngân sách heap tối đa dự kiến.
- \(M_{native}\) là ngân sách cho metaspace, code cache, thread stack, direct buffer, JVM và thư viện native.
- \(M_{headroom}\) là phần dự phòng cho biến động, sai số đo và hoạt động chưa được phân loại đầy đủ.

Đây là mô hình ngân sách để tránh cấp phát vượt giới hạn; khi đối chiếu metric cần chú ý cách nền tảng tính memory usage, page cache và các vùng được reserve/commit. Không cộng máy móc mọi giá trị virtual memory vì chúng có thể chồng lấp hoặc chưa được resident.

### 5.3. Đo và kiểm soát native memory

- Theo dõi container memory/RSS cùng heap để phát hiện chênh lệch tăng bất thường.
- Theo dõi metaspace, code cache, direct buffer và số thread bằng metric JVM phù hợp.
- Có thể bật Native Memory Tracking (NMT) trong môi trường hỗ trợ để phân tích nhóm cấp phát native của JVM; cần cân nhắc overhead và cách cấu hình của phiên bản JVM.
- Kiểm tra thư viện JNI, driver, client network và thành phần native khi RSS tăng nhưng heap dump không giải thích được.
- Đặt giới hạn cho direct memory nếu ứng dụng sử dụng direct buffer và API/JVM cho phép cấu hình phù hợp.
- Đóng file, socket, stream và connection đúng vòng đời; giải phóng buffer theo quy tắc sở hữu của thư viện.

Native memory tăng đều có thể do leak, cache native không giới hạn, thread tăng hoặc workload tạo nhiều direct buffer. Cần phân tích theo nhóm thay vì kết luận từ một lần chụp RSS.

## 6. Lập ngân sách số thread

### 6.1. Thread có chi phí gì?

Một platform thread thường có stack riêng cùng chi phí cấu trúc quản lý và lập lịch. Nhiều thread hơn có thể làm tăng:

- Native memory dành cho stack và cấu trúc thread.
- Số thread cần scheduler quản lý và context switching.
- Số file descriptor, socket hoặc connection có thể được mở đồng thời.
- Số request giữ object, buffer và kết quả truy vấn cùng lúc.
- Mức tranh chấp lock và áp lực lên dependency.

Vì vậy, thread budget cần được đặt cùng memory budget, concurrency limit, connection pool và queue limit.

### 6.2. Ước lượng phần bộ nhớ cho stack

Với platform thread, có thể ước lượng sơ bộ phần stack theo:

\[
M_{stack,reserve} \approx N_{platform} \times S_{stack}
\]

Trong đó \(N_{platform}\) là số platform thread và \(S_{stack}\) là kích thước stack được cấu hình hoặc mặc định theo môi trường. Đây là ước lượng phần stack được reserve; lượng commit/resident thực tế có thể thấp hơn và cách tính phụ thuộc hệ điều hành/JVM.

Ví dụ minh họa: nếu cấu hình stack là 1 MiB và process có 200 platform thread, phần stack reserve theo phép nhân đơn giản là khoảng 200 MiB. Đây chưa phải tổng chi phí native của 200 thread và cũng không khẳng định toàn bộ 200 MiB đang resident. Cần đo trong môi trường chạy thực tế.

### 6.3. Phân biệt thread CPU-bound và I/O-bound

- **Worker CPU-bound:** các thread thường xuyên thực thi tính toán. Số worker đồng thời nên được giới hạn theo CPU capacity hiệu dụng và kết quả benchmark. Tạo quá nhiều worker làm tăng tranh chấp CPU.
- **Worker I/O-bound kiểu blocking:** thread có thể dành nhiều thời gian chờ database hoặc network. Có thể cần concurrency lớn hơn số core, nhưng phải giới hạn theo năng lực dependency, connection pool, bộ nhớ và latency.
- **Async/non-blocking:** giảm nhu cầu giữ một platform thread trong suốt thời gian chờ I/O, nhưng vẫn có số tác vụ in-flight, callback, buffer và queue cần quản lý.
- **Virtual thread:** giảm chi phí tạo nhiều luồng xử lý blocking ở cấp Java trong các workload phù hợp, nhưng không loại bỏ giới hạn CPU, native memory, socket, connection pool hoặc số request đang chờ. Không nên suy ra rằng có thể nhận concurrency vô hạn.

### 6.4. Ước lượng concurrency

Định luật Little cung cấp một cách ước lượng số công việc đang ở trong hệ thống:

\[
L = \lambda \times W
\]

Trong đó \(L\) là số request trung bình đang in-flight, \(\lambda\) là throughput và \(W\) là thời gian trung bình một request ở trong hệ thống. Nếu một dịch vụ nhận 100 request/giây và mỗi request có thời gian phản hồi trung bình 0,2 giây, số request in-flight trung bình xấp xỉ 20.

Con số này giúp ước lượng concurrency cần phục vụ, không phải chỉ định trực tiếp số thread. Với blocking I/O, số worker có thể liên quan đến concurrency nhưng còn phụ thuộc thời gian CPU, thời gian chờ, queue và giới hạn dependency. Với async hoặc virtual thread, số tác vụ in-flight có thể lớn hơn số thread thực thi tại cùng thời điểm.

### 6.5. Đặt giới hạn thread và pool

- Phân tách pool theo loại công việc khi cần cô lập CPU-bound và I/O-bound.
- Đặt giới hạn tối đa cho worker và queue; xác định hành vi khi queue đầy như reject, trả lỗi có kiểm soát hoặc backpressure.
- Theo dõi active, idle, queued, rejected và thời gian chờ lấy worker.
- Đặt timeout cho thao tác blocking và hủy công việc khi deadline đã hết.
- Không tăng thread pool để bù cho database chậm hoặc connection pool thiếu cấu hình.
- Theo dõi số thread toàn process, stack, file descriptor, socket và PID limit của container/node.

## 7. Kết hợp bốn ngân sách

CPU, heap, native memory và thread phải được cân đối trong cùng một mô hình. Một số quan hệ thường gặp:

| Thay đổi | Tác động có thể xảy ra | Cần kiểm tra cùng |
|---|---|---|
| Tăng thread | Tăng stack/native memory, concurrency và CPU contention | RSS, số thread, CPU throttling, queue, dependency latency |
| Tăng heap | Tăng giới hạn bộ nhớ JVM có thể dùng; có thể thay đổi GC behavior | RSS/container memory, native headroom, heap sau GC, GC pause |
| Tăng concurrency | Tăng object sống, buffer, connection và công việc đang chờ | Heap, direct memory, thread, connection pool, queue |
| Tăng CPU quota | Có thể tăng năng lực xử lý nếu CPU là bottleneck | Throughput, CPU time/request, throttling, dependency capacity |
| Tăng connection pool | Tăng số kết nối đồng thời tới dependency | Database capacity, active/pending, latency, socket và memory |

Ví dụ, tăng thread pool từ 100 lên 300 có thể khiến thêm request cùng lúc giữ kết quả truy vấn và buffer. Heap tăng do nhiều object còn sống, direct memory tăng do nhiều request đang truyền dữ liệu, trong khi database có thể nhận nhiều truy vấn đồng thời hơn khả năng phục vụ. Nếu chỉ nhìn số thread hoặc CPU, nguyên nhân dây chuyền có thể bị bỏ sót.

## 8. Ví dụ lập ngân sách cho một container

Giả sử một service Java chạy trong container có memory limit 2 GiB và CPU limit 2 vCPU. Đây là ví dụ tính toán minh họa để giải thích cách phân bổ, không phải cấu hình dùng chung.

### 8.1. Phân bổ bộ nhớ

| Khoản mục | Ngân sách minh họa |
|---|---:|
| Java heap tối đa (`Xmx`) | 1.280 MiB |
| Native memory | 512 MiB |
| Headroom | 256 MiB |
| **Tổng** | **2.048 MiB (2 GiB)** |

Trong 512 MiB native memory, nhóm vận hành có thể lập bảng con để theo dõi metaspace/code cache, direct buffer, thread stack và JVM/thư viện native. Ví dụ, nếu 160 platform thread được cấu hình stack 1 MiB, phần stack reserve ước lượng là 160 MiB; phần còn lại dành cho các nhóm native khác. Cần đo lại vì stack reserve không đồng nghĩa toàn bộ lượng đó đang resident và native usage thay đổi theo thư viện.

Headroom 256 MiB là phần dự phòng trong ví dụ. Nếu load test cho thấy native memory hoặc RSS vượt ngân sách, phải giảm heap, concurrency hoặc native usage, hoặc điều chỉnh giới hạn triển khai sau khi xác nhận năng lực node. Không được coi headroom là vùng có thể dùng tùy ý mà không theo dõi.

### 8.2. Phân bổ CPU

Với 2 vCPU, đo CPU time/request trong tải đại diện. Nếu throughput mục tiêu là 80 request/giây và mỗi request cần 12 ms CPU thì nhu cầu trung bình khoảng 0,96 core. Cần kiểm tra thêm GC, JIT, logging và tác vụ nền; sau đó chạy tải đỉnh để xem CPU throttling, p95/p99 và throughput.

### 8.3. Phân bổ thread và concurrency

Đặt worker CPU-bound theo năng lực CPU đã đo. Đặt concurrency cho I/O theo thời gian chờ và giới hạn của database/HTTP client. Nếu request in-flight tăng, kiểm tra số object, direct buffer và connection đang được giữ. Queue phải có giới hạn để tải vượt khả năng không biến thành tăng bộ nhớ vô hạn.

### 8.4. Kiểm chứng ngân sách

Chạy thử ít nhất các tình huống:

1. Tải bình thường trong thời gian đủ dài để quan sát heap sau GC và RSS ổn định.
2. Tải đỉnh hoặc burst để quan sát CPU throttling, queue, thread và memory headroom.
3. Dependency chậm để kiểm tra timeout, backpressure, số request đang chờ và khả năng giải phóng tài nguyên.
4. Tăng kích thước dữ liệu để phát hiện allocation pressure, cache tăng hoặc native buffer tăng.
5. Khởi động lại hoặc scale nhiều instance để kiểm tra tổng nhu cầu CPU/memory ở cấp node.

Chỉ chấp nhận ngân sách khi các chỉ số nằm trong giới hạn và mục tiêu latency/throughput đạt được trong các kịch bản đại diện.

## 9. Quy trình thiết lập và điều chỉnh ngân sách

### Bước 1: Ghi rõ giới hạn và mục tiêu

Lập bảng CPU limit, memory limit, PID limit, throughput, latency mục tiêu, kích thước dữ liệu và concurrency dự kiến. Ghi rõ số liệu đến từ cấu hình triển khai hay phép đo.

### Bước 2: Đo baseline

Thu thập CPU process/container, throttling, heap sau GC, allocation rate, GC pause, RSS, direct memory, metaspace, số thread, queue, connection pool và latency của dependency. Đo ở điều kiện tải có thể lặp lại.

### Bước 3: Phân bổ ngân sách ban đầu

Ước lượng CPU từ CPU time và throughput; heap từ live set và allocation; native memory từ các nhóm cấp phát; thread từ mô hình xử lý, concurrency và stack. Chừa headroom phù hợp với biến động thực tế.

### Bước 4: Đặt giới hạn bảo vệ

Đặt `Xmx`, giới hạn direct memory nếu phù hợp, giới hạn worker/queue, timeout, connection pool, kích thước request/batch và cache. Đảm bảo mọi tài nguyên có quy tắc thu hồi hoặc vòng đời rõ ràng.

### Bước 5: Load test và điều chỉnh có kiểm soát

Tăng tải theo từng mức, ghi lại throughput, p95/p99, lỗi, CPU, GC, RSS và queue. Thay một nhóm tham số mỗi lần để có thể xác định tác động. Khi thay đổi heap, thread hoặc pool, kiểm tra các ngân sách liên quan thay vì chỉ quan sát chỉ số vừa chỉnh.

### Bước 6: Đưa ngân sách vào vận hành

Đặt cảnh báo trước khi chạm giới hạn cứng. Theo dõi xu hướng qua nhiều phiên bản và chu kỳ tải. Cập nhật ngân sách khi thay đổi JVM, thư viện, cache, kích thước dữ liệu, số instance hoặc giới hạn container.

## 10. Những sai lầm thường gặp

- **Đặt `Xmx` bằng memory limit.** JVM còn cần native memory, thread stack, direct buffer và headroom.
- **Dùng heap usage để đại diện cho toàn bộ RAM.** RSS/container memory có thể tăng vì native memory dù heap không đổi.
- **Chọn CPU theo số core của máy host.** Container có thể chỉ được cấp quota nhỏ hơn; cần dùng năng lực CPU thực tế mà process được phép sử dụng.
- **Tăng thread khi CPU đã bão hòa.** Việc này thường tăng tranh chấp và chi phí stack.
- **Tăng thread hoặc connection để xử lý dependency chậm.** Dependency có thể quá tải hơn và hàng đợi tăng.
- **Coi virtual thread là concurrency không giới hạn.** Socket, heap, native memory, CPU và dependency vẫn có giới hạn.
- **Chỉ đo ở tải trung bình.** Burst, batch lớn và dependency chậm có thể làm ngân sách mất cân đối.
- **Không có giới hạn queue.** Queue không giới hạn giữ request và object lâu hơn, khiến memory pressure tăng theo thời gian.
- **Coi headroom là phần tài nguyên thừa.** Khoảng dự phòng bảo vệ ứng dụng trước biến động và sai số đo.
- **Điều chỉnh nhiều tham số cùng lúc.** Khó xác định thay đổi nào tạo ra kết quả hoặc gây ra sự cố.

## 11. Checklist vận hành

Trước khi phát hành hoặc tăng tải, xác nhận các điểm sau:

- [ ] CPU limit/quota đã được đối chiếu với CPU time và throughput mục tiêu.
- [ ] CPU throttling, runnable thread và latency được theo dõi.
- [ ] `Xmx` nằm trong ngân sách tổng bộ nhớ, có tính đến native memory và headroom.
- [ ] Heap sau GC, allocation rate và GC pause có baseline.
- [ ] RSS/container memory được theo dõi song song với heap.
- [ ] Metaspace, direct buffer, thread stack và native usage có cách quan sát phù hợp.
- [ ] Thread pool và queue có giới hạn; hành vi khi đầy đã được xác định.
- [ ] Connection pool phù hợp với năng lực database/dịch vụ đích.
- [ ] Timeout, deadline, backpressure và quy tắc thu hồi tài nguyên đã được thiết lập.
- [ ] Load test bao gồm tải đỉnh, burst, dữ liệu lớn và dependency chậm.
- [ ] Headroom được giữ lại và có cảnh báo trước khi chạm giới hạn cứng.

Ngân sách CPU, heap, native memory và thread là một mô hình thống nhất về cách ứng dụng sử dụng tài nguyên. Hãy bắt đầu từ giới hạn triển khai và tải đo được, ước lượng từng phần, đặt giới hạn cùng khoảng dự phòng, rồi kiểm chứng bằng load test và metric vận hành. Khi một chỉ số tiến gần giới hạn, cần lần theo nguyên nhân ở request, queue, JVM, container và dependency để điều chỉnh đúng thành phần. Cách làm này giúp runtime duy trì hiệu năng ổn định và tránh tình trạng một nhóm tài nguyên tăng lên làm cạn các nhóm còn lại.
