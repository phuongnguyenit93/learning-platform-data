# Nghẽn tài nguyên, rò rỉ, cạn kiệt và suy giảm dây chuyền

## 1. Vì sao cần phân biệt bốn hiện tượng?

Một ứng dụng có thể chậm, treo hoặc ngừng phục vụ vì nhiều nguyên nhân khác nhau. CPU có thể đã dùng hết công suất; bộ nhớ có thể tăng dần vì đối tượng không được giải phóng; connection pool có thể không còn kết nối rảnh; hoặc một dịch vụ phụ thuộc chậm khiến hàng đợi và số luồng chờ tăng lên. Những biểu hiện này đôi khi xuất hiện cùng lúc, nhưng cơ chế và cách xử lý không giống nhau.

Trong quản lý tài nguyên runtime, cần phân biệt:

- **Nghẽn tài nguyên (resource bottleneck):** một tài nguyên trở thành giới hạn tốc độ xử lý. Nhu cầu sử dụng tiến sát hoặc vượt khả năng phục vụ trong một khoảng thời gian.
- **Rò rỉ tài nguyên (resource leak):** tài nguyên được cấp phát hoặc mượn nhưng không được trả lại, đóng hoặc loại bỏ đúng lúc sau khi công việc kết thúc.
- **Cạn kiệt tài nguyên (resource exhaustion):** ứng dụng không còn đủ tài nguyên khả dụng để tiếp nhận hoặc hoàn tất công việc mới, thường do tải cao, giới hạn cấu hình, rò rỉ hoặc công việc bị giữ quá lâu.
- **Suy giảm dây chuyền (cascading degradation):** sự cố hoặc chậm trễ ở một thành phần lan sang các thành phần khác qua hàng đợi, luồng chờ, timeout và retry, làm toàn hệ thống suy giảm.

Một bottleneck có thể gây exhaustion nếu hàng đợi hoặc số yêu cầu đồng thời tăng không giới hạn. Một leak có thể dẫn đến exhaustion ngay cả khi lưu lượng bình thường. Exhaustion ở một pool có thể khởi đầu một chuỗi timeout và retry. Vì vậy, chẩn đoán cần tìm cơ chế gây ra hiện tượng, thay vì chỉ xử lý triệu chứng cuối cùng.

## 2. Tài nguyên runtime và vòng đời của chúng

Tài nguyên runtime gồm tài nguyên do hệ điều hành quản lý và tài nguyên do ứng dụng hoặc runtime quản lý. Một số tài nguyên thường gặp:

| Tài nguyên | Ví dụ | Giới hạn hoặc rủi ro thường gặp |
|---|---|---|
| CPU | Thời gian xử lý của tiến trình hoặc container | Công suất CPU, quota và throttling |
| Heap | Đối tượng Java được quản lý bởi garbage collector | Heap tối đa, áp lực cấp phát, thời gian GC |
| Off-heap và native memory | Direct `ByteBuffer`, thư viện native, vùng nhớ JNI | Giới hạn bộ nhớ tiến trình hoặc container; vùng nhớ có thể không nằm trong heap |
| Thread | Worker thread, request thread, scheduler thread | Số luồng, stack memory, khả năng lập lịch và số luồng chờ |
| File descriptor | File đang mở, socket, pipe | Giới hạn descriptor của tiến trình hoặc hệ điều hành |
| Socket và kết nối mạng | TCP socket, kết nối tới dịch vụ khác | Số kết nối, timeout, trạng thái TCP và tài nguyên phía đối tác |
| Connection pool | Kết nối JDBC tới cơ sở dữ liệu | Kích thước pool, thời gian mượn và thời gian giữ kết nối |
| Buffer và queue | Buffer I/O, hàng đợi tác vụ, message buffer | Dung lượng, thời gian lưu giữ và tốc độ tiêu thụ |

Mỗi tài nguyên nên có một vòng đời rõ ràng:

1. **Cấp phát hoặc mượn:** tạo tài nguyên mới hoặc lấy một tài nguyên từ pool.
2. **Sử dụng:** thực hiện công việc trong thời gian cần thiết.
3. **Trả lại hoặc giải phóng:** đóng tài nguyên, trả về pool hoặc bỏ tham chiếu để runtime có thể thu hồi.
4. **Xử lý khi thất bại:** bảo đảm bước giải phóng vẫn chạy khi có exception, timeout, cancellation hoặc đường đi sớm khỏi hàm.

Vòng đời này cần có một chủ sở hữu xác định. Nếu nhiều lớp cùng chịu trách nhiệm đóng một tài nguyên, có thể xảy ra đóng quá sớm hoặc đóng lặp. Nếu không lớp nào nhận trách nhiệm, tài nguyên có thể bị giữ mãi. Với tài nguyên dùng chung, cần xác định rõ ai tạo, ai mượn, ai trả lại và ai chịu trách nhiệm khi ứng dụng dừng.

## 3. Nghẽn tài nguyên: khi nhu cầu vượt khả năng phục vụ

Một tài nguyên trở thành bottleneck khi tốc độ yêu cầu sử dụng tài nguyên lớn hơn hoặc gần bằng tốc độ tài nguyên có thể phục vụ trong thời gian đủ dài. Khi đó, công việc phải chờ. Hàng đợi tăng làm thời gian phản hồi tăng, kể cả khi bản thân thao tác xử lý không thay đổi.

Ví dụ:

- Một tác vụ tính toán nặng chiếm gần hết CPU, khiến các request khác phải chờ được lập lịch.
- Tốc độ tạo đối tượng trên heap cao hơn tốc độ thu hồi, làm garbage collector hoạt động thường xuyên và kéo dài pause.
- Cơ sở dữ liệu chỉ xử lý được một số lượng truy vấn đồng thời nhất định, trong khi ứng dụng gửi nhiều truy vấn hơn khả năng đó.
- Một thread pool có quá ít worker cho loại công việc đang chạy, hoặc worker bị giữ lâu khi chờ I/O.
- Một dịch vụ từ xa phản hồi chậm khiến socket, kết nối pool và request thread bị giữ lâu hơn dự kiến.

### 3.1. Tác động của hàng đợi

Hàng đợi giúp hấp thụ dao động ngắn hạn giữa tốc độ yêu cầu đến và tốc độ xử lý. Hàng đợi không tạo thêm năng lực xử lý. Nếu tải đến liên tục cao hơn khả năng phục vụ, hàng đợi sẽ tăng cho đến khi chạm giới hạn bộ nhớ, giới hạn số tác vụ hoặc deadline của request.

Định luật Little mô tả mối liên hệ giữa số công việc trung bình trong hệ thống, thông lượng và thời gian lưu lại:

\[
L = \lambda W
\]

Trong đó:

- \(L\) là số công việc trung bình đang ở trong hệ thống, gồm cả công việc đang chờ và đang xử lý.
- \(\lambda\) là thông lượng trung bình, tức số công việc hoàn tất trong một đơn vị thời gian khi hệ thống ở trạng thái ổn định.
- \(W\) là thời gian trung bình một công việc lưu lại trong hệ thống.

Nếu thông lượng gần như không đổi nhưng thời gian chờ tăng, số công việc đang chiếm chỗ trong hệ thống cũng tăng. Điều này giải thích vì sao một dịch vụ chậm có thể làm tăng số request đang giữ thread, buffer và connection ở những tầng khác.

### 3.2. Nghẽn không nhất thiết có nghĩa CPU đạt 100%

Một ứng dụng có thể nghẽn dù CPU còn thấp. Chẳng hạn, worker thread đang chờ database, pool đã hết kết nối rảnh, hoặc tiến trình bị giới hạn bởi I/O. Ngược lại, CPU cao có thể do tải hợp lệ tăng, vòng lặp tốn CPU, serialization quá nhiều, garbage collection hoặc một lỗi làm công việc lặp lại.

Vì vậy, cần quan sát đồng thời mức sử dụng, độ bão hòa và thời gian chờ. CPU utilization cho biết mức bận; CPU throttling cho biết container bị giới hạn quota; run queue hoặc thời gian chờ lập lịch giúp nhận diện tranh chấp CPU. Với pool, số tài nguyên đang hoạt động phải được đọc cùng số tài nguyên chờ mượn và thời gian chờ mượn.

## 4. Rò rỉ tài nguyên: tài nguyên không được trả lại

Rò rỉ xảy ra khi thời gian sống của tài nguyên dài hơn thời gian công việc cần nó, do thiếu thao tác giải phóng hoặc do một tham chiếu vẫn giữ tài nguyên sống. Rò rỉ không chỉ liên quan đến bộ nhớ.

### 4.1. Những dạng rò rỉ phổ biến

- **Heap leak:** đối tượng không còn cần thiết nhưng vẫn được tham chiếu từ collection, cache, static field, listener, callback hoặc `ThreadLocal`.
- **Off-heap/native leak:** direct buffer, vùng nhớ JNI hoặc tài nguyên do thư viện native cấp phát không được giải phóng theo vòng đời dự kiến.
- **Connection leak:** lấy kết nối từ pool nhưng không trả lại, ví dụ một nhánh exception bỏ qua thao tác đóng.
- **File descriptor leak:** mở file hoặc socket nhưng không đóng, khiến số descriptor tăng dần.
- **Thread leak:** tạo thread theo từng request hoặc từng tác vụ nhưng không dừng khi công việc kết thúc; thread cũng có thể giữ tham chiếu tới đối tượng lớn.
- **Buffer hoặc queue retention:** buffer, message hoặc tác vụ được giữ trong cấu trúc dữ liệu lâu hơn cần thiết, làm bộ nhớ khả dụng giảm.

### 4.2. Phân biệt leak với tăng trưởng bình thường

Không phải mọi đường biểu diễn tăng đều là leak. Heap có thể tăng khi ứng dụng khởi động, cache được làm nóng hoặc tải tăng. Pool có thể giữ kết nối nhàn rỗi để tái sử dụng. Buffer có thể được giữ trong một cache có giới hạn.

Một dấu hiệu đáng tin cậy hơn là mức sử dụng sau khi tải đã trở về bình thường vẫn tiếp tục tăng qua nhiều chu kỳ, hoặc mức nền sau GC tăng dần dù lưu lượng và loại công việc tương đương. Cần kiểm tra đối tượng còn được tham chiếu bởi ai, tài nguyên nào không quay về trạng thái rảnh và liệu cache hoặc pool có giới hạn rõ ràng hay không.

### 4.3. Quản lý vòng đời trong Java

Với đối tượng triển khai `AutoCloseable`, `try-with-resources` giúp đóng tài nguyên cả khi khối lệnh kết thúc bình thường lẫn khi có exception:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
         "SELECT id, name FROM customer WHERE id = ?")) {

    statement.setLong(1, customerId);

    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            return new Customer(
                resultSet.getLong("id"),
                resultSet.getString("name")
            );
        }
    }
}
```

Khi dùng connection pool, `connection.close()` thường trả kết nối về pool để tái sử dụng, thay vì đóng socket vật lý ngay lập tức. Hợp đồng của thư viện đang dùng quyết định hành vi cụ thể. Không nên giữ connection trong lúc xử lý công việc không liên quan đến database hoặc trong khi chờ một dịch vụ khác.

Với tài nguyên không hỗ trợ `AutoCloseable`, đặt thao tác giải phóng trong `finally` hoặc dùng một abstraction quản lý vòng đời tương đương. Khi xử lý bất đồng bộ, cần xác định thời điểm hoàn tất hoặc cancellation để trả tài nguyên đúng một lần. Không giả định rằng hủy request tự động dừng mọi tác vụ nền hoặc tự giải phóng tài nguyên.

## 5. Cạn kiệt tài nguyên: không còn chỗ cho công việc mới

Cạn kiệt là trạng thái tài nguyên khả dụng chạm giới hạn hoặc xuống dưới mức cần thiết. Một số ví dụ:

- Heap hoặc bộ nhớ container chạm giới hạn, dẫn đến allocation failure hoặc tiến trình bị hệ điều hành/container runtime kết thúc.
- Connection pool không còn kết nối rảnh; request mới phải chờ hoặc nhận lỗi lấy kết nối.
- Thread pool hết worker và hàng đợi đầy; tác vụ mới bị từ chối hoặc phải chờ ở nơi gửi.
- Tiến trình hết file descriptor nên không thể mở thêm file hoặc socket.
- Số socket hoặc kết nối tới dịch vụ phụ thuộc vượt giới hạn của ứng dụng, hệ điều hành hoặc phía đối tác.
- Buffer hoặc queue đầy, khiến producer phải chờ, bị từ chối hoặc làm mất dữ liệu nếu chính sách xử lý không phù hợp.

Cạn kiệt có thể là kết quả của nhiều nguyên nhân. Một pool quá nhỏ có thể cạn kiệt khi tải tăng đột biến. Một pool đủ lớn vẫn có thể cạn nếu mỗi request giữ tài nguyên quá lâu. Một leak tạo ra xu hướng cạn dần theo thời gian. Một downstream chậm làm tăng thời gian mượn tài nguyên, khiến số lượng tài nguyên đồng thời cần thiết tăng lên.

### 5.1. Giới hạn hữu hạn và dung lượng dự phòng

Mọi tài nguyên thực tế đều có giới hạn: số core CPU, memory limit của container, heap max, số thread, số descriptor, kích thước pool và dung lượng queue. Cấu hình cần tính đến tổng mức tiêu thụ của toàn tiến trình và các thành phần chạy cùng container.

Đặc biệt, `-Xmx` chỉ giới hạn heap Java. Bộ nhớ tiến trình còn có thể gồm metaspace, code cache, thread stack, direct buffer, JNI/native allocation, thư viện được ánh xạ và các vùng nhớ khác. Do đó, đặt heap bằng toàn bộ memory limit của container có thể khiến tiến trình thiếu chỗ cho phần native hoặc bị OOM kill trước khi heap chạm `-Xmx`.

Tương tự, tăng kích thước pool không tự động tăng năng lực của tài nguyên phía sau. Tăng số connection có thể làm database chịu nhiều truy vấn đồng thời hơn; tăng số worker có thể làm CPU tranh chấp hoặc tạo thêm kết nối đang chờ. Kích thước pool phải dựa trên năng lực thực của downstream, thời gian giữ tài nguyên và ngân sách tài nguyên toàn hệ thống.

## 6. Suy giảm dây chuyền: một chậm trễ lan qua nhiều tầng

Một request thường đi qua nhiều thành phần: cổng vào, thread pool, cache, connection pool, database và dịch vụ bên ngoài. Khi một thành phần chậm, các thành phần trước nó có thể tiếp tục giữ tài nguyên trong lúc chờ. Nếu không giới hạn hàng đợi, thời gian chờ và số lần thử lại, tải chờ sẽ tích tụ và lan rộng.

Ví dụ về một chuỗi suy giảm:

```mermaid
flowchart TD
    A[Database phản hồi chậm] --> B[Connection bị giữ lâu]
    B --> C[Connection pool hết kết nối rảnh]
    C --> D[Request chờ lấy connection]
    D --> E[Request thread và bộ nhớ bị giữ]
    E --> F[Độ trễ tăng, deadline hết hạn]
    F --> G[Client hoặc service retry]
    G --> H[Lượng request tăng thêm]
    H --> A
```

Vòng lặp này có thể tự khuếch đại. Khi request timeout ở phía gọi nhưng công việc phía dưới vẫn tiếp tục chạy, hệ thống có thể xử lý cả request cũ lẫn request retry. Khi đó, retry tạo thêm tải đúng vào lúc hệ thống ít khả năng phục vụ nhất.

Các cơ chế thường làm suy giảm lan rộng gồm:

- **Hàng đợi không giới hạn:** tác vụ chờ tiếp tục chiếm bộ nhớ dù worker không thể xử lý kịp.
- **Giữ thread khi chờ I/O:** thread phục vụ request bị chiếm dụng trong lúc chờ database hoặc HTTP response.
- **Timeout không nhất quán:** tầng ngoài chờ lâu hơn deadline của tầng trong, hoặc timeout không hủy công việc đã gửi.
- **Retry dồn dập:** nhiều client thử lại đồng thời, làm tăng tải lên dependency đang lỗi.
- **Pool dùng chung:** một nhóm request chậm chiếm hết connection hoặc worker mà các request quan trọng khác cần.
- **GC pressure:** lượng đối tượng tạm thời tăng do backlog, làm GC hoạt động nhiều hơn và giảm thời gian CPU dành cho xử lý hữu ích.

Một deadlock hoặc chu trình chờ khóa cũng có thể làm tài nguyên bị giữ vô thời hạn. Đây là vấn đề đồng bộ hóa và thứ tự lấy tài nguyên; cần phân tích thread dump và lock ownership, không thể giải quyết chỉ bằng cách tăng pool.

## 7. Quan sát để nhận diện đúng nguyên nhân

Không có một chỉ số đơn lẻ đủ để kết luận. Cần ghép chỉ số tài nguyên với thông lượng, độ trễ, lỗi và trạng thái hàng đợi theo cùng một khoảng thời gian.

| Nhóm | Chỉ số nên theo dõi | Câu hỏi chẩn đoán |
|---|---|---|
| CPU | Process/container CPU, throttled time, run queue, CPU theo thread | CPU đang xử lý công việc hữu ích hay bị tranh chấp/lặp lại? |
| Heap và GC | Heap used/committed/max, allocation rate, live set sau GC, GC count và pause time | Bộ nhớ tăng do tải, allocation cao hay đối tượng sống sót bất thường? |
| Off-heap/native | Direct buffer pool, RSS, native memory, container working set | Bộ nhớ ngoài heap có tăng hoặc chiếm hết headroom không? |
| Thread | Tổng thread, trạng thái RUNNABLE/BLOCKED/WAITING, thread pool active/queue/rejected | Worker đang chạy, chờ khóa hay chờ I/O? |
| File descriptor/socket | Descriptor đang mở, số socket, trạng thái TCP, lỗi mở file/kết nối | Có tài nguyên không được đóng hoặc kết nối bị giữ quá lâu không? |
| Connection pool | Active, idle, pending, acquire latency, timeout, thời gian giữ connection | Pool thiếu dung lượng hay connection bị giữ lâu/leak? |
| Queue/buffer | Queue depth, tuổi tác vụ lâu nhất, enqueue/dequeue rate, số lần từ chối | Producer có nhanh hơn consumer trong thời gian dài không? |
| Ứng dụng | Throughput, p50/p95/p99 latency, error rate, timeout, retry | Sự cố tài nguyên bắt đầu trước hay sau khi độ trễ và lỗi tăng? |
| Container | Memory limit, working set/RSS, CPU quota/throttling, OOM event | Giới hạn container có chặt hơn cấu hình JVM hoặc ứng dụng không? |

Với JVM, cần đọc heap cùng GC và bộ nhớ tiến trình. Heap còn dư không chứng minh tiến trình còn đủ bộ nhớ. Số thread cao không tự động là leak; cần xem tốc độ tạo thread, trạng thái và stack trace. Connection pool đạt 100% active cũng chưa đủ kết luận leak; cần xem thời gian giữ connection, số request đang chờ và trạng thái database.

### 7.1. Dấu hiệu phân biệt theo thời gian

| Hiện tượng | Mẫu hình thường gặp | Bằng chứng cần tìm |
|---|---|---|
| Bottleneck do tải | Mức sử dụng hoặc queue tăng cùng lưu lượng; giảm khi tải giảm | Throughput, saturation, queue và latency đồng biến |
| Leak | Mức nền sau khi tải giảm không quay về; tăng qua nhiều chu kỳ | Heap histogram/dump, đối tượng giữ tham chiếu, descriptor hoặc connection không được trả |
| Exhaustion đột ngột | Chỉ số chạm giới hạn rồi lỗi cấp phát, từ chối hoặc timeout tăng | Giới hạn cấu hình, số tài nguyên đang dùng, sự kiện OOM/rejection |
| Downstream chậm | Thời gian chờ ở một dependency tăng trước khi pool/thread phía gọi bão hòa | Latency theo dependency, thời gian giữ tài nguyên và trace theo từng span |
| Deadlock hoặc khóa nghẽn | Thread ở trạng thái chờ khóa kéo dài, thông lượng giảm dù CPU có thể thấp | Thread dump lặp lại, chu trình khóa và stack trace |

### 7.2. Quy trình điều tra có kiểm soát

1. **Xác định phạm vi và thời điểm:** ghi nhận thời điểm bắt đầu, nhóm request bị ảnh hưởng, phiên bản triển khai, thay đổi cấu hình và dependency liên quan.
2. **Xem triệu chứng người dùng:** đối chiếu throughput, latency theo percentile, error rate và timeout. Xác định thành phần nào suy giảm đầu tiên.
3. **Tìm tài nguyên bão hòa:** kiểm tra CPU, bộ nhớ, thread, descriptor, socket, pool và queue. Đọc mức sử dụng cùng thời gian chờ và giới hạn.
4. **Kiểm tra xu hướng:** so sánh trước, trong và sau đợt tải. Mức sử dụng có trở về nền không? Queue có tiếp tục tăng khi tải đã giảm không?
5. **Thu thập bằng chứng phù hợp:** dùng thread dump để tìm thread chờ; heap dump hoặc histogram để tìm đối tượng giữ nhiều bộ nhớ; Java Flight Recorder để quan sát allocation, lock và I/O; Native Memory Tracking khi cần phân tích bộ nhớ native; log và distributed trace để tìm dependency chậm.
6. **Kiểm chứng giả thuyết:** thay đổi một yếu tố trong môi trường kiểm soát, chẳng hạn giảm thời gian giữ connection hoặc giới hạn concurrency, rồi quan sát tác động đến queue, latency và lỗi.
7. **Theo dõi sau khắc phục:** xác nhận tài nguyên được trả lại, xu hướng trở về bình thường và hệ thống chịu được tải đại diện trong thời gian đủ dài.

Không nên tạo heap dump hoặc bật công cụ profiling nặng một cách tùy tiện trên hệ thống đang quá tải. Những thao tác này có thể tiêu tốn thêm CPU, bộ nhớ hoặc I/O. Chọn cách thu thập phù hợp với mức độ sự cố và quy trình vận hành của môi trường.

## 8. Ngăn ngừa bằng giới hạn và chính sách sử dụng

Mục tiêu là giữ cho lượng công việc đang chờ và tài nguyên đang được giữ luôn nằm trong ngân sách có thể kiểm soát.

### 8.1. Đặt giới hạn cho concurrency và queue

- Dùng thread pool có số worker và queue capacity được cấu hình rõ ràng.
- Đặt giới hạn số request đồng thời, số kết nối và số tác vụ nền.
- Khi queue đầy, áp dụng chính sách từ chối, phản hồi quá tải hoặc backpressure phù hợp với loại công việc.
- Tránh queue không giới hạn ở đường đi giữ request, buffer hoặc đối tượng lớn.
- Phân tách pool cho các loại công việc có đặc tính khác nhau để một nhóm request chậm không chiếm hết tài nguyên của nhóm khác.

Ví dụ tạo executor với queue có giới hạn:

```java
int workerCount = 16;
int queueCapacity = 200;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
    workerCount,
    workerCount,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(queueCapacity),
    new ThreadPoolExecutor.AbortPolicy()
);

try {
    executor.execute(this::processTask);
} catch (RejectedExecutionException overloaded) {
    // Chuyển thành phản hồi quá tải hoặc cơ chế xử lý phù hợp với nghiệp vụ.
}
```

Giá trị trong ví dụ chỉ minh họa cách đặt giới hạn, không phải cấu hình dùng chung cho mọi ứng dụng. Chính sách từ chối phải được xử lý ở nơi gửi tác vụ; nếu bỏ qua rejection, lỗi có thể chỉ xuất hiện muộn hơn ở một tầng khác. Khi ứng dụng dừng, executor cũng cần được shutdown và chờ kết thúc theo deadline vận hành.

### 8.2. Dùng timeout, deadline và cancellation nhất quán

Mỗi lần chờ một tài nguyên hoặc gọi dependency cần có timeout hữu hạn. Timeout của các tầng nên phù hợp với deadline tổng của request. Ví dụ, nếu request có deadline 2 giây, không nên để mỗi tầng độc lập chờ 2 giây rồi cộng dồn thành thời gian dài hơn.

Deadline cần được truyền qua các tầng để công việc không tiếp tục tiêu tốn tài nguyên sau khi kết quả không còn hữu ích. Khi timeout hoặc client ngắt kết nối, ứng dụng nên hủy tác vụ có thể hủy, dừng truy vấn nếu driver hỗ trợ và giải phóng tài nguyên theo hợp đồng của thư viện. Timeout chỉ kết thúc việc chờ ở một tầng nếu tầng đó không thực sự hủy công việc phía dưới.

### 8.3. Bảo vệ dependency và kiểm soát retry

- Giới hạn thời gian giữ connection và thời gian thực thi truy vấn.
- Dùng connection pool có giới hạn, theo dõi active/idle/pending và cấu hình kiểm tra kết nối phù hợp.
- Dùng circuit breaker để tạm ngừng gọi dependency đang lỗi khi chính sách nghiệp vụ cho phép.
- Retry có giới hạn số lần, exponential backoff và jitter để tránh nhiều client thử lại cùng lúc.
- Chỉ retry thao tác có thể retry an toàn; thao tác ghi cần idempotency key hoặc cơ chế chống thực hiện lặp nếu nghiệp vụ yêu cầu.
- Không retry đồng thời ở mọi tầng mà không có ngân sách chung, vì số lần gọi thực tế có thể nhân lên theo từng lớp.

### 8.4. Giữ vòng đời ngắn và có chủ sở hữu

- Đóng file, socket, stream, statement và result set trong mọi đường đi.
- Trả connection về pool ngay sau khi hoàn tất phần công việc cần database.
- Giới hạn kích thước và thời gian lưu của cache; có chính sách eviction rõ ràng.
- Gỡ listener, callback và tham chiếu trong `ThreadLocal` khi không còn cần.
- Tránh tạo thread, executor hoặc client mới theo từng request nếu có thể dùng thành phần được quản lý theo vòng đời ứng dụng.
- Giới hạn kích thước buffer và payload; tránh sao chép dữ liệu lớn không cần thiết.

### 8.5. Thiết kế để quá tải có thể được kiểm soát

Khi hệ thống gần giới hạn, phản hồi quá tải sớm thường tốt hơn nhận thêm công việc rồi để mọi request hết hạn. Có thể áp dụng rate limiting, admission control, load shedding hoặc ưu tiên công việc quan trọng. Backpressure giúp producer giảm tốc độ khi consumer không theo kịp. Những chính sách này cần phản ánh yêu cầu nghiệp vụ: tác vụ nào có thể từ chối, trì hoãn, gộp hoặc xử lý bất đồng bộ.

## 9. Ví dụ tổng hợp: connection pool cạn kiệt

Giả sử một API đọc thông tin khách hàng. Mỗi request lấy một connection từ pool, truy vấn database rồi gọi một dịch vụ khác trong khi vẫn giữ connection. Dịch vụ bên ngoài bắt đầu phản hồi chậm. Connection bị giữ lâu hơn, số connection active tăng và số request chờ mượn connection tăng. Sau đó request timeout, client retry và lượng request đến database tiếp tục tăng.

Có thể nhận diện chuỗi này bằng các dấu hiệu:

1. Latency của dịch vụ bên ngoài tăng trước.
2. Thời gian giữ connection tăng theo, dù thời gian truy vấn database không tăng tương ứng.
3. Connection pool có nhiều connection active, ít idle và số pending tăng.
4. Request thread chuyển sang trạng thái chờ lấy connection; p95/p99 latency và timeout tăng.
5. Retry tăng thêm tải và khiến pool khó phục hồi.

Hướng khắc phục gồm giới hạn timeout và deadline cho lời gọi bên ngoài, trả connection ngay sau truy vấn, giới hạn concurrency, đặt chính sách retry có backoff và bảo vệ dependency bằng circuit breaker nếu phù hợp. Sau thay đổi, cần xác nhận thời gian giữ connection giảm, pending queue được giải phóng, retry trở về mức bình thường và database vẫn hoạt động trong giới hạn an toàn.

Nếu connection active vẫn tăng dần ngay cả khi lưu lượng ổn định và không có dependency chậm, cần kiểm tra thêm connection leak: các nhánh exception, callback bất đồng bộ hoặc đường đi sớm có bỏ qua việc đóng connection hay không. Hai giả thuyết có thể cùng tồn tại, nên phải dựa vào thời gian giữ connection và bằng chứng từ code hoặc telemetry.

## 10. Nguyên tắc vận hành cần ghi nhớ

- Mỗi tài nguyên cần có giới hạn, chủ sở hữu và quy tắc giải phóng rõ ràng.
- Đo cả mức sử dụng lẫn độ bão hòa: queue depth, thời gian chờ, thời gian giữ và số lần từ chối thường giải thích sự cố tốt hơn một tỷ lệ utilization đơn lẻ.
- Phân biệt tải tăng, leak, cấu hình thiếu dung lượng và dependency chậm bằng xu hướng theo thời gian cùng bằng chứng trực tiếp.
- Đặt timeout và deadline theo ngân sách tổng; bảo đảm timeout có thể dừng hoặc thu hồi công việc khi phù hợp.
- Giới hạn concurrency và queue để quá tải không biến thành tích tụ vô hạn.
- Retry phải có ngân sách và khoảng chờ; tránh khuếch đại tải khi dependency đang suy giảm.
- Đánh giá bộ nhớ ở cấp tiến trình/container, không chỉ nhìn heap.
- Sau khắc phục, kiểm tra cả khả năng phục hồi và xu hướng tài nguyên sau khi tải giảm.

Quản lý tốt nghẽn, rò rỉ, cạn kiệt và suy giảm dây chuyền giúp ứng dụng giữ được khả năng phục vụ khi tải biến động hoặc dependency gặp sự cố. Trọng tâm là hiểu vòng đời từng tài nguyên, giới hạn lượng công việc đang chờ và quan sát đủ tín hiệu để phát hiện vấn đề trước khi nó lan rộng.
