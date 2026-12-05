# Bản đồ phụ thuộc giữa thread, bộ nhớ, file, socket và pool

## 1. Vì sao cần nhìn tài nguyên như một đồ thị phụ thuộc?

Một ứng dụng runtime sử dụng nhiều loại tài nguyên cùng lúc. Một request có thể được nhận bởi một thread, tạo các object trên heap, đọc file cấu hình, lấy một connection từ pool, gửi dữ liệu qua socket và giữ một buffer trong suốt quá trình xử lý. Mỗi tài nguyên có giới hạn, cách cấp phát và thời điểm thu hồi riêng.

Vì vậy, sự cố thường xuất hiện ở mối quan hệ giữa các tài nguyên. Ví dụ:

- Thread chờ connection từ pool vẫn chiếm một thread và có thể giữ tham chiếu tới nhiều object trên heap.
- Connection được mượn từ pool thường gắn với một socket và các buffer I/O; nếu không trả connection, pool cạn dù database vẫn hoạt động.
- Socket hoặc file chưa đóng có thể giữ handle của hệ điều hành, bộ đệm kernel và bộ nhớ native.
- Buffer direct giảm áp lực lên heap trong một số đường I/O, nhưng vẫn tiêu thụ bộ nhớ ngoài heap và cần được quản lý.
- Một pool quá lớn có thể tạo nhiều kết nối và buffer hơn khả năng chịu tải của database, hệ điều hành hoặc container.

Quản lý tài nguyên runtime vì thế cần trả lời đồng thời ba câu hỏi: tài nguyên nào được tạo, tài nguyên đó phụ thuộc vào tài nguyên nào, và ai chịu trách nhiệm giải phóng nó?

Bài này xây dựng bản đồ quan hệ giữa thread, bộ nhớ, file, socket và pool trong ứng dụng Java chạy trên JVM/container. Mục tiêu là giúp lần theo một request từ lúc nhận đến lúc hoàn tất, nhận diện nơi tài nguyên bị giữ lại, và thiết kế giới hạn để một nút nghẽn không lan thành sự cố toàn hệ thống.

## 2. Bản đồ tổng thể

Một luồng xử lý điển hình có thể được mô tả như sau:

    Request
      |
      v
    Hàng đợi công việc
      |
      v
    Thread của executor ----------------------+
      |                                       |
      | tạo và giữ tham chiếu                  | có thể chờ
      v                                       v
    Object trên heap                    Connection pool
      |                                  (acquire / lease)
      |                                       |
      v                                       v
    Buffer heap hoặc direct              Connection
      |                                       |
      +-------------------+-------------------+
                          |
                          v
                    Socket / File
                          |
                          v
                Handle và bộ đệm của OS
                          |
                          v
                  Dịch vụ bên ngoài

Đây là bản đồ khái niệm, không phải chuỗi bắt buộc cho mọi request. Một request có thể không truy cập file, không dùng database hoặc không cần direct buffer. Một thread cũng có thể xử lý nhiều tác vụ theo thời gian. Điều cần quan sát là những tài nguyên nào cùng tồn tại trong một khoảng thời gian và tài nguyên nào phải chờ tài nguyên khác.

Có thể đọc bản đồ theo hai hướng:

- **Theo luồng công việc:** request được đưa vào hàng đợi, thread nhận việc, tạo hoặc truy cập object, mượn tài nguyên từ pool, thực hiện I/O rồi giải phóng tài nguyên.
- **Theo vòng đời tài nguyên:** một tài nguyên được cấp phát bởi thành phần nào, được giữ bởi ai, giới hạn ở đâu, và điều kiện nào khiến nó được thu hồi.

| Tài nguyên | Quan hệ chính | Điều xảy ra khi bị giữ quá lâu |
|---|---|---|
| Thread | Thực thi công việc, giữ stack và tham chiếu tới object; có thể chờ pool hoặc I/O | Cạn worker, tăng hàng đợi, tăng bộ nhớ stack và giảm khả năng xử lý request |
| Heap | Chứa object được thread tạo hoặc tham chiếu | Tăng live set, tăng áp lực GC, có thể gây OutOfMemoryError |
| Off-heap/direct memory | Chứa buffer hoặc dữ liệu native phục vụ I/O và thư viện | Bộ nhớ container tăng dù heap chưa đầy; có thể cấp phát direct buffer thất bại |
| File | Gắn với handle/descriptor và trạng thái I/O của hệ điều hành | Cạn giới hạn handle, không mở được file mới, rò rỉ file hoặc lock |
| Socket | Gắn với kết nối mạng, trạng thái giao thức và buffer kernel | Cạn handle/port, tăng kết nối tồn đọng, timeout và lỗi mạng |
| Pool | Quản lý một số lượng hữu hạn tài nguyên có thể tái sử dụng | Hết slot, request phải chờ, timeout hoặc từ chối công việc |

## 3. Thread là nơi công việc giữ các tài nguyên khác

Thread là đơn vị thực thi. Khi một thread xử lý request, nó có stack riêng và thường có tham chiếu tới các object đang dùng. Trong lúc chạy, thread có thể:

1. Đọc dữ liệu request và tạo object trung gian.
2. Giữ buffer để chuyển dữ liệu giữa các lớp xử lý.
3. Mượn connection từ pool.
4. Đọc hoặc ghi file, gửi hoặc nhận dữ liệu qua socket.
5. Chờ I/O, chờ lock hoặc chờ một tài nguyên trong pool.
6. Hoàn tất công việc và bỏ các tham chiếu, đóng tài nguyên đã mượn.

Một thread bị block vẫn là một thread đang tồn tại. Nó không nhất thiết dùng CPU trong toàn bộ thời gian chờ, nhưng vẫn chiếm slot trong executor, vẫn có stack, và có thể giữ request context, object, lock hoặc connection. Do đó, tăng số thread không phải cách giải quyết mặc định khi request chậm.

### 3.1. Thread pool và hàng đợi

Executor thường giới hạn số worker để kiểm soát concurrency. Khi toàn bộ worker đang bận, công việc mới được đưa vào hàng đợi hoặc bị từ chối, tùy cấu hình.

Nếu hàng đợi không có giới hạn, hệ thống có thể tiếp tục nhận công việc trong khi tốc độ xử lý đã thấp hơn tốc độ đến. Mỗi phần tử hàng đợi có thể giữ request, payload và object liên quan trên heap. Hàng đợi tăng vì thế vừa kéo dài latency vừa làm tăng bộ nhớ sống.

Một cấu hình minh họa dùng số worker và hàng đợi hữu hạn:

    ExecutorService executor = new ThreadPoolExecutor(
        8,
        16,
        60,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy()
    );

Trong ví dụ này, số worker tối đa là 16 và hàng đợi chứa tối đa 200 tác vụ. Khi cả worker lẫn hàng đợi đều đạt giới hạn, chính sách từ chối được kích hoạt. Giá trị thực tế phải dựa trên thời gian xử lý, CPU, bộ nhớ mỗi tác vụ và năng lực của các dịch vụ phía sau. Cần đóng executor khi thành phần sở hữu nó kết thúc vòng đời, đồng thời chờ các tác vụ đang chạy hoàn tất theo chính sách shutdown của ứng dụng.

### 3.2. Thread chờ tài nguyên vẫn có chi phí

Giả sử 100 worker cùng xử lý request nhưng chỉ có 20 connection trong database pool. Nếu mỗi request cần một connection ngay từ đầu, nhiều worker sẽ chờ pool. Các worker đó không tạo thêm throughput; chúng chỉ giữ chỗ thực thi và có thể giữ object của request.

Trong tình huống này, tăng worker từ 100 lên 300 thường làm số tác vụ chờ và lượng bộ nhớ bị giữ tăng lên. Cách xử lý cần xem xét gồm giảm concurrency ở đầu vào, điều chỉnh pool theo năng lực database, rút ngắn thời gian giữ connection, hoặc loại bỏ các đoạn chờ không cần thiết.

### 3.3. Thread-local và tham chiếu kéo dài

Dữ liệu đặt trong ThreadLocal có vòng đời gắn với thread. Với thread pool, worker thường được tái sử dụng qua nhiều request; vì thế dữ liệu request đặt trong ThreadLocal phải được xóa ở cuối tác vụ. Nếu không, object có thể được giữ lâu hơn dự kiến hoặc dữ liệu của request trước còn tồn tại khi worker xử lý request sau.

Quy tắc thực hành là đặt dữ liệu theo phạm vi tác vụ, rồi xóa trong khối finally hoặc cơ chế tương đương, kể cả khi xử lý phát sinh exception.

## 4. Bộ nhớ: heap, stack, off-heap và bộ nhớ của hệ điều hành

Không phải toàn bộ bộ nhớ ứng dụng đều nằm trong Java heap. Khi đánh giá giới hạn bộ nhớ của JVM trong container, cần nhìn cả các vùng ngoài heap.

### 4.1. Heap

Heap chứa các object Java. Thread thường tạo object trên heap và giữ chúng thông qua biến cục bộ, field, collection, queue, cache hoặc future. Garbage Collector có thể thu hồi object khi object không còn reachable từ GC root.

Một object không được thu hồi thường vì vẫn còn đường tham chiếu tới nó, chẳng hạn:

- Tác vụ còn nằm trong hàng đợi executor.
- Collection hoặc cache giữ dữ liệu lâu hơn dự kiến.
- Thread đang block vẫn giữ request context.
- Một field tĩnh hoặc ThreadLocal giữ object.
- Callback hoặc future chưa hoàn tất vẫn giữ dữ liệu đầu vào.

GC không thể giải phóng object còn reachable chỉ vì request đã hết thời gian chờ ở phía client. Ứng dụng cần hủy hoặc hoàn tất công việc, loại bỏ tham chiếu và đóng các tài nguyên liên quan theo đúng vòng đời.

### 4.2. Stack của thread

Mỗi platform thread có stack riêng để lưu frame gọi hàm, biến cục bộ và thông tin thực thi. Số lượng thread tăng làm tổng phần bộ nhớ stack có thể tăng theo. Kích thước stack được JVM cấu hình và còn phụ thuộc nền tảng.

Do đó, đặt số thread quá cao có thể gây áp lực bộ nhớ native hoặc giới hạn tài nguyên của container ngay cả khi heap còn dư. Khi phân tích memory footprint, cần tính đến số thread và cấu hình stack cùng với heap.

### 4.3. Off-heap và direct buffer

Direct buffer thường được dùng trong I/O để trao đổi dữ liệu với native code hoặc hệ điều hành mà không phải luôn sao chép qua một vùng byte array trên heap. Nó có thể giảm một số lần sao chép, nhưng không miễn phí:

- Dữ liệu chiếm bộ nhớ ngoài heap.
- Cấp phát và thu hồi có chi phí riêng.
- Buffer được giữ bởi object Java vẫn có thể tồn tại lâu nếu object đó còn reachable.
- Giới hạn direct memory có thể khác giới hạn heap.
- Bộ nhớ native khác, chẳng hạn thư viện JNI, cũng góp phần vào RSS của tiến trình.

Khi heap ổn định nhưng bộ nhớ container tăng, cần kiểm tra direct buffer, native allocation, thread stack, metaspace, thư viện native và bộ nhớ được ánh xạ, thay vì chỉ nhìn biểu đồ heap.

### 4.4. Bộ nhớ kernel

File và socket còn sử dụng tài nguyên bộ nhớ do hệ điều hành quản lý, ví dụ buffer gửi/nhận mạng và metadata của handle. Các vùng này không được tính như object Java trong heap. Một ứng dụng mở nhiều socket có thể làm tăng bộ nhớ kernel và số handle ngay cả khi heap không tăng tương ứng.

Một mô hình ngân sách đơn giản cho tiến trình JVM là:

    Bộ nhớ tiến trình/container
      ≈ Java heap
      + metaspace và code cache
      + thread stacks
      + direct/native memory
      + thư viện và vùng ánh xạ
      + phần bộ nhớ kernel được quy cho workload
      + overhead của runtime và hệ điều hành

Đây là cách phân rã để điều tra, không phải công thức cộng chính xác cho mọi nền tảng. Cách tính RSS, cgroup và bộ nhớ chia sẻ phụ thuộc hệ điều hành và môi trường chạy. Hãy đối chiếu số liệu JVM với số liệu container hoặc process để tránh kết luận từ một chỉ số riêng lẻ.

## 5. File và socket là tài nguyên của hệ điều hành

File và socket thường được ứng dụng sử dụng thông qua API Java, nhưng vòng đời của chúng gắn với tài nguyên hệ điều hành. Mở file hoặc socket thường tạo một handle/descriptor và duy trì trạng thái cho đến khi đóng hoặc kết nối kết thúc.

### 5.1. File

Một luồng xử lý file có thể gồm mở file, đọc/ghi, flush nếu cần, rồi đóng. Nếu bỏ qua bước đóng, handle có thể bị giữ lâu hơn vòng đời nghiệp vụ. Hậu quả thường thấy là số file đang mở tăng dần, thao tác mở file mới thất bại, file bị giữ lock hoặc dữ liệu chưa được flush như mong muốn.

Dùng try-with-resources giúp đóng resource khi rời khỏi phạm vi, kể cả khi có exception:

    try (InputStream input = Files.newInputStream(path)) {
        byte[] buffer = new byte[8192];
        int count;
        while ((count = input.read(buffer)) >= 0) {
            process(buffer, count);
        }
    }

Nếu một tác vụ mở nhiều file cùng lúc, giới hạn số file đồng thời cũng cần được tính vào concurrency. Một worker có thể chỉ mở một file, nhưng hàng trăm worker chạy đồng thời có thể tạo hàng trăm handle.

### 5.2. Socket

Socket đại diện cho một endpoint giao tiếp mạng. Một kết nối có thể giữ:

- Handle/descriptor trong tiến trình.
- Trạng thái TCP hoặc giao thức tương ứng ở kernel.
- Buffer gửi và nhận.
- Bộ đệm ở tầng ứng dụng, ví dụ byte array hoặc direct buffer.
- Thread hoặc tác vụ đang chờ dữ liệu, tùy mô hình I/O.

Socket cần được đóng khi không còn sử dụng. Với kết nối lâu dài, cần có timeout phù hợp cho connect, read và tổng thời gian xử lý. Không có timeout, một peer im lặng hoặc mạng bị phân đoạn có thể khiến thread và connection bị giữ lâu hơn dự kiến.

Khi dùng HTTP client hoặc thư viện mạng, cần hiểu rõ client quản lý connection, keep-alive, idle connection và pool như thế nào. Đóng response body hoặc stream là một phần của việc trả connection về trạng thái có thể tái sử dụng. Bỏ qua thao tác này có thể làm pool cạn dù request đã xử lý xong về mặt logic.

### 5.3. Handle và số lượng kết nối

Giới hạn file handle, socket, port và kết nối đồng thời phụ thuộc hệ điều hành, cấu hình process/container và kiến trúc mạng. Không nên dùng một con số mặc định cho mọi môi trường. Cần đo số handle đang mở, số socket theo trạng thái, tốc độ tạo kết nối mới và tốc độ đóng.

Một số biểu hiện thường gặp:

- Số handle tăng liên tục: nghi ngờ thiếu đóng file/socket hoặc connection không được trả.
- Nhiều socket ở trạng thái chờ đóng: xem xét thời gian timeout, keep-alive, tải kết nối và hành vi peer.
- Lỗi mở socket mới trong khi heap bình thường: kiểm tra giới hạn handle, port và tài nguyên kernel.
- Kết nối tồn tại lâu hơn request: kiểm tra pool, response body, stream và đường xử lý exception.

## 6. Pool: giới hạn, tái sử dụng và quyền sở hữu

Pool quản lý một tập hợp tài nguyên có chi phí tạo mới cao hoặc cần giới hạn số lượng. Các ví dụ phổ biến gồm database connection pool, HTTP connection pool, worker thread pool và buffer pool.

Một pool thường có ba nhóm trạng thái:

- **Idle:** tài nguyên sẵn sàng được mượn.
- **Leased/active:** tài nguyên đang được một tác vụ sử dụng.
- **Creating/closing:** tài nguyên đang được tạo mới hoặc thu hồi.

Khi tác vụ yêu cầu tài nguyên, pool cấp một tài nguyên idle hoặc tạo thêm nếu còn trong giới hạn. Nếu đã đạt giới hạn, tác vụ phải chờ hoặc nhận lỗi khi hết thời gian chờ. Khi dùng xong, tác vụ trả tài nguyên về pool để tái sử dụng.

Pool không làm tài nguyên biến mất. Nó giữ tài nguyên sống lâu hơn giữa các request để giảm chi phí khởi tạo. Vì vậy, pool cũng tiêu thụ tài nguyên nền: connection có socket, buffer có bộ nhớ, worker có stack, và tài nguyên idle vẫn có thể chiếm chỗ trong hệ điều hành hoặc dịch vụ phía sau.

### 6.1. Connection pool là một chuỗi phụ thuộc

Với database connection pool, quan hệ điển hình là:

    Request thread
        |
        v
    Lấy connection từ pool
        |
        v
    Connection đang được lease
        |
        v
    Socket tới database
        |
        v
    Database session và tài nguyên phía database

Một connection được lease quá lâu làm giảm số connection còn lại cho request khác. Nếu tác vụ giữ connection trong lúc gọi API bên ngoài hoặc chờ một lock, thời gian giữ connection sẽ tăng mà database không nhất thiết đang làm việc. Nên giới hạn phạm vi lease quanh phần truy cập database và tránh giữ connection qua các thao tác chờ không liên quan.

Ví dụ JDBC:

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement =
             connection.prepareStatement(
                 "select status from orders where id = ?")) {
        statement.setLong(1, orderId);
        try (ResultSet result = statement.executeQuery()) {
            if (result.next()) {
                return result.getString("status");
            }
        }
    }

Khi dùng try-with-resources, ResultSet, PreparedStatement và Connection được đóng theo thứ tự ngược lúc tạo. Với connection do pool quản lý, close() thường trả connection về pool; nó không nhất thiết đóng socket vật lý ngay lập tức. Hãy kiểm tra hợp đồng của thư viện pool đang dùng.

### 6.2. Chọn kích thước pool theo năng lực phía sau

Pool lớn hơn không luôn tốt hơn. Với database, số connection đồng thời cần nằm trong ngân sách mà database có thể phục vụ sau khi trừ phần dành cho quản trị, migration và các ứng dụng khác.

Nếu mỗi replica có pool tối đa 30 connection và hệ thống chạy 10 replica, tổng khả năng mở connection từ ứng dụng có thể đạt 300. Khi autoscaling tăng số replica, tổng connection tiềm năng cũng tăng. Vì vậy, phải tính trên toàn hệ thống:

    Tổng connection tối đa
      = số replica × giới hạn connection mỗi replica
        + các nguồn kết nối khác

Cần đặt giới hạn theo năng lực database và kiểm tra cả lúc scale out. Nếu pool được cấu hình quá lớn, database có thể chịu nhiều session nhưng throughput không tăng, trong khi context switching, lock contention và memory overhead tăng lên.

### 6.3. Timeout và công bằng khi chờ pool

Một pool cần có timeout chờ acquire. Nếu không có timeout, request có thể chờ vô hạn và giữ thread cùng object liên quan. Timeout phải phù hợp với deadline tổng của request: thời gian chờ pool cộng thời gian truy vấn và các bước tiếp theo không nên vượt quá ngân sách latency đã đặt.

Khi hết timeout, ứng dụng cần xử lý lỗi rõ ràng, ghi nhận metric và trả phản hồi phù hợp. Không nên tự động retry dồn dập ngay lập tức, vì retry có thể làm tăng tải đúng lúc pool hoặc database đang quá tải.

## 7. Chu kỳ sống và điểm bàn giao quyền sở hữu

Một tài nguyên có thể được quản lý ở nhiều tầng. Điều quan trọng là xác định rõ ai sở hữu nó và khi nào quyền sở hữu được bàn giao.

| Giai đoạn | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Cấp phát | Thành phần nào tạo tài nguyên? | Executor tạo worker; pool mở connection; API mở file |
| Nhận quyền sử dụng | Ai đang giữ tài nguyên? | Request thread nhận connection lease |
| Sử dụng | Tài nguyên được giữ trong bao lâu? | Truy vấn database, đọc stream, xử lý buffer |
| Bàn giao | Có thể chuyển cho thành phần khác không? | Đưa tác vụ vào executor; trả buffer về pool |
| Thu hồi | Ai đóng, trả hoặc hủy tài nguyên? | close(), release(), shutdown() |
| Xác minh | Có metric chứng minh tài nguyên đã được thu hồi? | Active connection giảm; open file ổn định |

Một quy tắc dễ áp dụng là: **thành phần tạo tài nguyên hoặc nhận quyền sở hữu rõ ràng phải xác định trách nhiệm giải phóng**. Nếu một API trả về stream, connection hoặc buffer, tài liệu và code cần nói rõ bên gọi có phải đóng hay trả tài nguyên hay không.

Không nên giữ một tài nguyên khan hiếm trong khi chờ một tài nguyên khác nếu có thể sắp xếp lại thứ tự. Ví dụ, tránh giữ database connection trong lúc gọi dịch vụ thanh toán bên ngoài. Nếu bắt buộc phải giữ nhiều tài nguyên, thống nhất thứ tự acquire và release để giảm nguy cơ deadlock.

## 8. Khi các giới hạn tạo thành nút nghẽn dây chuyền

Các tài nguyên phụ thuộc lẫn nhau nên một giới hạn có thể truyền áp lực sang các giới hạn khác.

### Tình huống A: Pool cạn kéo theo thread bị giữ

1. Database phản hồi chậm, connection lease kéo dài.
2. Connection idle giảm về 0.
3. Request mới phải chờ acquire connection.
4. Worker thread bị chiếm bởi các request đang chờ.
5. Hàng đợi executor tăng; mỗi tác vụ tiếp tục giữ object trên heap.
6. Latency tăng và bộ nhớ sống tăng; cuối cùng request bị timeout hoặc hệ thống từ chối tải.

Nếu chỉ nhìn thread dump, có thể thấy nhiều thread đang chờ pool. Nếu chỉ nhìn heap, có thể thấy nhiều request object. Nguyên nhân gốc có thể là truy vấn chậm hoặc database quá tải. Cần ghép các chỉ số theo cùng một khoảng thời gian.

### Tình huống B: Thiếu đóng socket làm pool mất khả năng phục vụ

1. Request nhận response từ dịch vụ bên ngoài.
2. Đường exception không đóng response body hoặc stream.
3. Connection không được trả về trạng thái idle.
4. Số connection active hoặc pending tăng, pool hết slot.
5. Thread chờ pool và request timeout.
6. Retry tạo thêm tải và làm tình trạng kéo dài.

Cần kiểm tra đường thành công lẫn đường lỗi, đặc biệt các nhánh timeout, cancel và client disconnect.

### Tình huống C: Tăng worker làm tăng áp lực bộ nhớ và dịch vụ sau

1. Độ trễ tăng khiến nhóm vận hành tăng số worker.
2. Nhiều request được thực thi đồng thời và giữ object, stack, buffer.
3. Các request cùng tranh connection hoặc socket tới một dịch vụ có capacity cố định.
4. Số tác vụ chờ tăng, bộ nhớ tăng, context switching tăng.
5. Throughput không cải thiện vì giới hạn thực nằm ở dịch vụ phía sau.

Giới hạn concurrency ở đầu vào và từng dependency thường giúp hệ thống ổn định hơn việc chỉ tăng worker.

## 9. Ngân sách tài nguyên cần được tính cùng nhau

Mỗi loại tài nguyên cần một giới hạn riêng, nhưng các giới hạn phải tương thích với nhau.

### 9.1. Ngân sách thread và concurrency

Đặt số worker dựa trên loại công việc và năng lực CPU/I/O. Công việc CPU-bound thường không hưởng lợi từ số worker lớn hơn nhiều lần số CPU khả dụng. Công việc I/O-bound có thể cần concurrency cao hơn, nhưng số worker vẫn phải phù hợp với giới hạn connection, socket, memory và dịch vụ bên ngoài.

Hãy đo:

- Số worker đang chạy, số worker idle và số worker bị block.
- Kích thước hàng đợi, tuổi của tác vụ cũ nhất và số tác vụ bị từ chối.
- Thời gian xử lý thực tế so với thời gian chờ pool, lock và I/O.
- CPU utilization, throttling và context switching nếu môi trường cung cấp.

### 9.2. Ngân sách bộ nhớ

Tính heap cùng direct/native memory, stack, metaspace và phần overhead của tiến trình. Cần có khoảng dự phòng cho GC, tải đột biến và hoạt động của runtime. Giới hạn container phải đủ lớn so với tổng footprint dự kiến; đồng thời heap không nên chiếm toàn bộ giới hạn container.

Theo dõi song song heap used/committed, GC pause, số thread, direct buffer usage, process RSS và memory usage của container. Khi heap không tăng nhưng RSS tăng, điều tra ngoài heap.

### 9.3. Ngân sách file và socket

Đếm các handle đang mở theo loại và theo thời gian. Xem tốc độ mở/đóng, số kết nối active/idle, trạng thái socket và giới hạn process/container. Đặt timeout cho kết nối và I/O; giới hạn số request đồng thời tới từng dependency.

### 9.4. Ngân sách pool

Với từng pool, ghi rõ:

- Kích thước tối thiểu và tối đa.
- Số tài nguyên idle, active/leased và đang chờ.
- Timeout acquire và thời gian sử dụng tài nguyên.
- Chính sách tạo mới, kiểm tra sức khỏe, idle eviction và đóng khi shutdown.
- Tổng capacity khi nhân với số replica và các ứng dụng cùng dùng dịch vụ.

Các pool cần được thiết kế như một hệ thống. Ví dụ, nếu mỗi request cần một database connection và một HTTP connection, việc đặt cả hai pool ở mức cao có thể tạo concurrency lớn hơn khả năng của database hoặc dịch vụ HTTP. Hãy giới hạn concurrency ở tầng gọi và xác định rõ thứ tự lấy tài nguyên.

## 10. Quan sát và chẩn đoán theo dấu hiệu

Không có một metric đơn lẻ đủ để kết luận rò rỉ hoặc nghẽn. Hãy ghép thời điểm tăng tải, độ trễ request và số liệu của từng tài nguyên.

| Dấu hiệu | Kiểm tra trước | Hướng điều tra |
|---|---|---|
| Request chậm, nhiều worker chờ | Thread dump, queue depth, pool pending | Xác định thread đang chờ pool, lock hay I/O |
| Active connection luôn sát max | Acquire wait, lease duration, query latency | Tìm truy vấn chậm, đường code không trả connection, hoặc pool quá nhỏ so với capacity |
| Heap tăng theo tải rồi không giảm | Heap dump, dominator tree, GC logs | Tìm queue/cache/ThreadLocal giữ object hoặc tác vụ chưa kết thúc |
| RSS tăng nhưng heap ổn định | Direct memory, thread count, native allocation, container metrics | Tách áp lực off-heap, stack, native library và kernel |
| Số file/socket mở tăng liên tục | Handle count, socket state, open/close rate | Kiểm tra thiếu close, response body, stream và timeout |
| CPU thấp nhưng latency cao | Thread state, I/O wait, pool wait | Tìm điểm chờ và dependency chậm |
| CPU cao, queue tăng | CPU profile, throttling, task duration | Tìm công việc CPU-bound, retry hoặc concurrency quá cao |
| Lỗi xuất hiện khi scale out | Tổng pool capacity, số replica, giới hạn database/OS | Tính lại ngân sách toàn hệ thống |

Một quy trình điều tra có thể thực hiện theo thứ tự sau:

1. Chọn một khoảng thời gian có sự cố và xác định request hoặc dependency bị chậm đầu tiên.
2. So sánh request rate, latency và error rate với queue depth và số worker.
3. Kiểm tra thread dump để xác định tỷ lệ thread chạy, block, wait và park; đọc stack trace để tìm điểm chờ.
4. Đối chiếu pool active/idle/pending, acquire timeout và thời gian giữ lease.
5. Kiểm tra heap, GC, direct/native memory và số thread để phân biệt áp lực heap với áp lực ngoài heap.
6. Kiểm tra handle file/socket, kết nối tồn đọng và timeout ở tầng I/O.
7. Xác định tài nguyên gốc bị giữ hoặc cạn, rồi điều chỉnh vòng đời, concurrency, timeout hay capacity ở đúng tầng.
8. Theo dõi lại cùng nhóm metric sau thay đổi để xác nhận nút nghẽn đã giảm và không chuyển sang dependency khác.

Khi dùng thread dump, nên lấy nhiều snapshot cách nhau một khoảng ngắn. Một snapshot chỉ cho biết trạng thái tại một thời điểm; nhiều snapshot giúp phân biệt thread đang chờ bình thường với thread bị kẹt lâu. Khi dùng heap dump, cần bảo vệ dữ liệu vì dump có thể chứa payload hoặc thông tin nhạy cảm của request.

## 11. Nguyên tắc thiết kế để tránh phụ thuộc nguy hiểm

1. **Giới hạn mọi hàng đợi và pool.** Hàng đợi không giới hạn biến overload thành bộ nhớ tăng và latency kéo dài. Pool không giới hạn có thể chuyển overload sang database hoặc hệ điều hành.
2. **Đặt timeout theo deadline tổng.** Timeout connect, read, acquire và xử lý cần phối hợp để request không chờ lâu hơn ngân sách cho phép.
3. **Giữ thời gian lease ngắn.** Chỉ giữ connection, lock, file hoặc socket trong phần công việc cần dùng chúng.
4. **Đóng tài nguyên ở mọi nhánh.** Bao gồm success, exception, timeout, cancellation và client disconnect. Dùng try-with-resources khi API hỗ trợ AutoCloseable.
5. **Trả tài nguyên về đúng pool.** Phân biệt đóng wrapper, trả lease và đóng kết nối vật lý theo hợp đồng của thư viện.
6. **Không giữ tài nguyên khi chờ không liên quan.** Tránh giữ database connection trong lúc gọi API bên ngoài hoặc chờ một thao tác lâu.
7. **Tránh chu trình acquire.** Nếu một tác vụ phải lấy nhiều loại tài nguyên, thống nhất thứ tự lấy và trả; cân nhắc tách giai đoạn để không giữ đồng thời.
8. **Áp dụng backpressure.** Khi capacity đã đạt giới hạn, giảm nhận việc, từ chối sớm hoặc làm chậm producer thay vì tích lũy vô hạn.
9. **Tính capacity theo toàn hệ thống.** Nhân giới hạn mỗi instance với số replica tối đa và cộng tải từ các client khác.
10. **Đo thời gian chờ lẫn thời gian sử dụng.** Pool active cao có thể do tài nguyên ít, nhưng cũng có thể do lease kéo dài; hai nguyên nhân cần cách xử lý khác nhau.
11. **Thiết kế shutdown có trật tự.** Ngừng nhận công việc mới, chờ tác vụ đang chạy theo deadline, đóng pool/client/executor do ứng dụng sở hữu và xác minh handle được giải phóng.
12. **Kiểm thử khi quá tải và khi dependency lỗi.** Kiểm tra pool cạn, database chậm, socket timeout, worker bị block và shutdown khi còn tác vụ.

## 12. Ví dụ tổng hợp: lần theo một request

Giả sử endpoint tải thông tin đơn hàng, đọc một file đính kèm và gọi database:

1. HTTP server nhận request và đưa tác vụ vào executor.
2. Một worker lấy tác vụ khỏi queue. Worker có stack riêng và giữ object request.
3. Ứng dụng tạo các object mô tả đơn hàng và buffer đọc file.
4. Ứng dụng mở file trong phạm vi try-with-resources, đọc dữ liệu rồi đóng file.
5. Ứng dụng mượn connection từ database pool. Trong lúc lease, connection đại diện cho một session và socket tới database.
6. Ứng dụng chạy truy vấn, đọc kết quả, đóng statement/result set và trả connection về pool.
7. Ứng dụng tạo response, hoàn tất tác vụ và bỏ các tham chiếu không cần thiết.
8. Container và JVM tiếp tục quản lý bộ nhớ; GC thu hồi các object không còn reachable khi phù hợp.

Ở mỗi bước có một giới hạn riêng: queue và worker giới hạn công việc đang xử lý; heap và direct memory giới hạn dữ liệu trong tiến trình; file handle giới hạn file đang mở; pool giới hạn connection đang được lease; socket và database giới hạn kết nối thực tế. Một request chỉ hoàn tất nhanh và an toàn khi các giới hạn đó được phối hợp.

Nếu bước 5 chờ pool quá lâu, worker vẫn bị chiếm và giữ request object. Nếu bước 4 không đóng file, handle có thể tồn tại sau khi request kết thúc. Nếu bước 6 giữ connection trong lúc làm thêm việc không liên quan, pool giảm capacity cho request khác. Nếu response buffer quá lớn, heap hoặc direct memory tăng. Bản đồ phụ thuộc giúp liên kết những biểu hiện này với đúng bước trong vòng đời.

## 13. Checklist rà soát một đường xử lý

Khi review một endpoint, job nền hoặc consumer, hãy lần theo các câu hỏi sau:

- Tác vụ được đưa vào executor nào? Worker tối đa và queue tối đa là bao nhiêu? Khi đầy thì hành vi là gì?
- Mỗi request tạo hoặc giữ những object và buffer nào? Có dữ liệu nào được giữ trong cache, queue, future hoặc ThreadLocal?
- Có mở file, stream, socket hoặc response body không? Thành phần nào chịu trách nhiệm đóng?
- Có mượn connection hoặc tài nguyên từ pool không? Lease bắt đầu và kết thúc ở đâu?
- Có giữ một tài nguyên trong lúc chờ tài nguyên khác, gọi dịch vụ bên ngoài hoặc chờ lock không?
- Mỗi thao tác chờ có timeout phù hợp với deadline tổng không?
- Khi exception, timeout hoặc cancellation xảy ra, mọi tài nguyên có được trả hoặc đóng không?
- Các pool và giới hạn theo instance có còn an toàn khi chạy số replica tối đa không?
- Metric nào cho biết queue, pool, handle, heap, direct memory và thread đang tiến gần giới hạn?
- Shutdown có ngừng nhận việc, hoàn tất hoặc hủy tác vụ, rồi đóng các tài nguyên do ứng dụng sở hữu không?

Một bản đồ tốt phải chỉ ra được đường đi của request, chủ sở hữu của từng tài nguyên, giới hạn áp dụng và tín hiệu cho biết tài nguyên đã được trả. Khi các quan hệ này rõ ràng, nhóm vận hành có thể phân biệt nhanh giữa thiếu capacity, thời gian giữ tài nguyên quá dài, rò rỉ vòng đời và sự cố ở dependency bên ngoài.

