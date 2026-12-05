# Thu hồi theo thứ tự ngược với thứ tự cấp phát phụ thuộc

Một ứng dụng runtime thường tạo nhiều tài nguyên có quan hệ phụ thuộc. Một `ResultSet` cần `Statement` còn hiệu lực; `Statement` cần `Connection`; một luồng đọc có thể cần socket hoặc file đang mở; worker đang chạy có thể cần database client và connection pool. Nếu đóng tài nguyên nền trước khi thành phần đang sử dụng nó kết thúc, ứng dụng có thể gặp lỗi I/O, request thất bại, dữ liệu chưa được ghi hết hoặc tác vụ nền truy cập vào đối tượng đã đóng.

Quy tắc an toàn là **cấp phát tài nguyên nền trước, tạo tài nguyên phụ thuộc sau; khi kết thúc, thu hồi tài nguyên phụ thuộc trước rồi mới thu hồi tài nguyên nền**. Với chuỗi cấp phát tuyến tính, đó là thứ tự LIFO (Last In, First Out). Với hệ thống có nhiều nhánh phụ thuộc, hãy kết thúc các thành phần sử dụng trước khi đóng những tài nguyên mà chúng cần. Đây là một phần cốt lõi của ownership và quản lý vòng đời tài nguyên runtime: mỗi tài nguyên có chủ sở hữu rõ ràng, thời điểm bắt đầu/kết thúc rõ ràng và quy tắc giải phóng phù hợp.

## 1. Vì sao thứ tự thu hồi quan trọng?

Tài nguyên runtime không tồn tại độc lập. Thành phần cấp cao thường giữ tham chiếu hoặc sử dụng dịch vụ của thành phần cấp thấp hơn. Ví dụ:

```mermaid
flowchart TD
    A[Connection pool] --> B[Connection]
    B --> C[Statement]
    C --> D[ResultSet]
```

Mũi tên ở sơ đồ thể hiện quan hệ sử dụng: `ResultSet` cần `Statement`, `Statement` cần `Connection`, và `Connection` được lấy từ `Connection pool`. Chuỗi cấp phát thường đi từ nền lên ngọn:

1. Lấy connection từ pool.
2. Tạo statement trên connection.
3. Thực thi query và nhận result set.
4. Đọc dữ liệu từ result set.

Khi hoàn tất, thứ tự thu hồi đi theo chiều ngược lại:

1. Đóng result set.
2. Đóng statement.
3. Đóng connection để trả nó về pool.
4. Chỉ đóng connection pool khi mọi thành phần dùng pool đã dừng.

Nếu đóng connection trước khi đọc xong result set, thao tác đọc tiếp theo có thể thất bại. Nếu đóng pool khi worker vẫn đang lấy connection, các request đang chạy có thể lỗi hoặc không thể hoàn tất.

Nguyên tắc này áp dụng cho file, socket, stream, buffer, transaction, lock, thread pool, scheduler và các client kết nối tới dịch vụ ngoài.

## 2. Mô hình phụ thuộc và thứ tự cấp phát

### 2.1. Tài nguyên nền và tài nguyên phụ thuộc

Giả sử tài nguyên A cần B còn hoạt động trong suốt vòng đời của A. Ta nói A **phụ thuộc vào** B. Khi đó:

- B phải được cấp phát hoặc khởi tạo trước A.
- A phải kết thúc trước khi B bị thu hồi.
- B chỉ được đóng khi không còn A nào đang sử dụng nó.

Ví dụ, một `BufferedInputStream` sử dụng một `FileInputStream`. File phải được mở trước khi tạo stream bọc bên ngoài; khi kết thúc, buffer/stream bọc cần flush hoặc giải phóng trạng thái trước khi file nền đóng.

### 2.2. Thứ tự ngược trong chuỗi phụ thuộc

Với chuỗi:

\[
B \rightarrow A \rightarrow C
\]

trong đó A phụ thuộc B và C phụ thuộc A, thứ tự cấp phát là B, A, C; thứ tự thu hồi là C, A, B.

Trong thực tế, quan hệ phụ thuộc có thể là một đồ thị thay vì một chuỗi. Khi đó cần đóng theo **thứ tự tô-pô ngược**: một thành phần chỉ được thu hồi sau khi mọi thành phần phụ thuộc vào nó đã kết thúc. Các tài nguyên độc lập không nhất thiết phải đóng theo một thứ tự duy nhất; dùng LIFO theo thứ tự cấp phát là quy ước đơn giản và an toàn khi các tài nguyên được tạo trong cùng một scope lồng nhau.

```mermaid
flowchart TD
    subgraph Acquire[Thứ tự cấp phát]
      direction TB
      A1[1. Mở file] --> A2[2. Tạo stream đọc]
      A2 --> A3[3. Tạo parser]
    end
    subgraph Release[Thứ tự thu hồi]
      direction TB
      R1[1. Đóng parser] --> R2[2. Đóng stream]
      R2 --> R3[3. Đóng file]
    end
```

### 2.3. Không phải mọi tài nguyên đều có quan hệ sở hữu giống nhau

Một tài nguyên có thể được **sở hữu** bởi thành phần tạo ra nó, hoặc chỉ được **mượn** từ thành phần khác. Thành phần mượn được quyền sử dụng trong một khoảng thời gian nhưng không tự ý đóng tài nguyên của chủ sở hữu.

Ví dụ:

- Hàm nhận một `InputStream` từ caller thường chỉ đọc stream; caller chịu trách nhiệm đóng stream.
- Hàm tự mở file để xử lý thường sở hữu stream và phải đóng nó trước khi trả về.
- Một service nhận `DataSource` dùng chung thường không đóng `DataSource` sau mỗi request; thành phần bootstrap hoặc application container quản lý vòng đời của pool.
- Request lấy `Connection` từ pool sở hữu handle connection trong scope request và phải đóng handle để trả về pool.

Trước khi thiết kế cleanup, cần xác định ai sở hữu tài nguyên, ai chỉ mượn, và khi nào quyền sở hữu được chuyển giao. Nếu nhiều thành phần cùng nghĩ mình là chủ sở hữu, có thể xảy ra double-close. Nếu không thành phần nào nhận trách nhiệm đóng, tài nguyên có thể bị rò rỉ.

## 3. Quy tắc thực hành

### 3.1. Cấp phát nền trước, phụ thuộc sau

Tạo tài nguyên theo đúng quan hệ sử dụng. Không tạo thành phần cấp cao rồi mới khởi tạo một dependency mà nó cần để hoạt động, trừ khi API hỗ trợ khởi tạo trì hoãn và có quy tắc trạng thái rõ ràng.

Ví dụ với JDBC:

| Thứ tự | Hành động | Tài nguyên được tạo |
|---:|---|---|
| 1 | `dataSource.getConnection()` | Connection handle |
| 2 | `connection.prepareStatement(...)` | PreparedStatement |
| 3 | `statement.executeQuery()` | ResultSet |
| 4 | Đọc kết quả | Sử dụng ResultSet |

### 3.2. Thu hồi phụ thuộc trước, nền sau

Khi công việc kết thúc, giải phóng tài nguyên theo thứ tự ngược. Việc đóng thành phần cấp cao trước giúp nó có cơ hội flush dữ liệu, kết thúc thao tác và giải phóng tham chiếu tới thành phần nền.

| Tài nguyên phụ thuộc | Tài nguyên nền | Thứ tự kết thúc |
|---|---|---|
| ResultSet | Statement | Đóng ResultSet trước |
| Statement | Connection | Đóng Statement trước |
| Connection handle | Connection pool | Trả handle trước; pool đóng sau khi ứng dụng dừng |
| Buffered stream/writer | File stream | Flush/đóng wrapper trước khi đóng file nền |
| Reader/Writer trên socket | Socket | Đóng luồng sử dụng socket trước khi đóng socket, theo hợp đồng API |
| Worker task | Executor và client mà task sử dụng | Kết thúc task trước; sau đó dừng executor và đóng client |
| Service phụ thuộc database client | Database client/pool | Dừng service trước; đóng client sau |

Một số wrapper sở hữu luôn tài nguyên nền và tự đóng nó. Trong trường hợp đó, chỉ đăng ký một chủ sở hữu chịu trách nhiệm đóng wrapper; tránh đóng lặp cùng một tài nguyên ở nhiều scope nếu API không cam kết close idempotent.

### 3.3. Thu hồi đúng scope

Tài nguyên nên được đóng ở scope nhỏ nhất có thể xác định chính xác vòng đời của nó:

- Tài nguyên chỉ dùng trong một hàm: đóng trước khi hàm trả về.
- Tài nguyên gắn với một request: đóng khi request hoàn tất hoặc bị hủy.
- Tài nguyên dùng chung cho một service: đóng khi service dừng.
- Tài nguyên dùng chung toàn ứng dụng: đóng trong giai đoạn shutdown của application context.

Không giữ file, socket, connection hoặc buffer lâu hơn thời gian cần thiết. Ngược lại, không đóng tài nguyên dùng chung chỉ vì một request riêng lẻ đã hoàn tất.

## 4. Dùng try-with-resources trong Java

Java cung cấp `try-with-resources` để tự động đóng tài nguyên triển khai `AutoCloseable`. Các tài nguyên được khởi tạo theo thứ tự khai báo và được đóng theo thứ tự ngược khi rời khỏi khối `try`, kể cả khi có exception.

```java
try (Connection connection = dataSource.getConnection()) {
    try (PreparedStatement statement =
             connection.prepareStatement("SELECT id, name FROM customer WHERE active = ?")) {
        statement.setBoolean(1, true);

        try (ResultSet resultSet = statement.executeQuery()) {
            while (resultSet.next()) {
                long id = resultSet.getLong("id");
                String name = resultSet.getString("name");
                processCustomer(id, name);
            }
        }
    }
}
```

Khi thoát khỏi các scope lồng nhau, Java đóng `ResultSet`, rồi `PreparedStatement`, cuối cùng là `Connection`. Với connection lấy từ pool, `close()` thường trả handle về pool theo hợp đồng của driver/pool; nó không nhất thiết đóng kết nối vật lý tới database.

Có thể khai báo nhiều resource trong cùng một `try` nếu resource sau không cần scope lồng nhau:

```java
try (BufferedReader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    parse(reader);
}
```

`Files.newBufferedReader` tạo chuỗi stream cần thiết và trả về reader ngoài cùng. Scope quản lý reader này; khi đóng, wrapper giải phóng các delegate theo hợp đồng thư viện. Wrapper như `BufferedInputStream` và `InputStreamReader` thường đóng delegate bên dưới, vì vậy không nên đăng ký cùng một chuỗi wrapper/delegate thành nhiều chủ sở hữu độc lập nếu điều đó dẫn tới đóng lặp không cần thiết.

### 4.1. Exception khi xử lý và khi đóng

Nếu thân `try` ném exception, `try-with-resources` vẫn cố gắng đóng các resource đã khởi tạo. Nếu nhiều thao tác đóng cũng lỗi, Java giữ exception chính và ghi các lỗi đóng bổ sung dưới dạng *suppressed exceptions*. Điều này giúp lỗi ban đầu không bị che khuất bởi lỗi cleanup.

Đây là lý do nên ưu tiên cơ chế quản lý vòng đời có cấu trúc thay vì tự gọi `close()` rải rác ở nhiều nhánh. Với API không hỗ trợ `AutoCloseable`, cần tổ chức `try/finally` sao cho cleanup luôn chạy và không làm mất exception chính.

### 4.2. Resource khởi tạo dở dang

Giả sử mở file thành công, tạo decoder thành công nhưng tạo parser thất bại. Chỉ những resource đã khởi tạo thành công mới cần cleanup. `try-with-resources` xử lý việc này tự động: nếu khởi tạo một resource tiếp theo thất bại, các resource đã tạo trước đó vẫn được đóng theo thứ tự ngược.

Nếu tự quản lý thủ công, phải ghi nhận rõ resource nào đã được cấp phát. Không gọi `close()` trên biến chưa được khởi tạo hoặc giả định mọi bước đều thành công.

## 5. Ví dụ với file, stream và buffer

Một luồng đọc file có thể gồm file descriptor, byte stream, buffer và parser. Parser sử dụng buffer; buffer sử dụng stream; stream sử dụng file descriptor.

```mermaid
flowchart TD
    A[File descriptor] --> B[FileInputStream]
    B --> C[BufferedInputStream]
    C --> D[Parser]
```

Khi kết thúc:

1. Parser dừng đọc và giải phóng trạng thái nội bộ.
2. Buffer được đóng hoặc flush nếu là luồng ghi.
3. Stream nền được đóng để giải phóng file descriptor.

Với luồng ghi, bước flush có ý nghĩa quan trọng: dữ liệu còn trong buffer phải được đẩy xuống stream nền trước khi file đóng. `close()` của các wrapper chuẩn thường thực hiện flush cần thiết theo hợp đồng API. Không nên chỉ gọi `flush()` rồi quên `close()`, vì file descriptor vẫn có thể bị giữ.

Ví dụ:

```java
try (BufferedWriter writer = Files.newBufferedWriter(
        outputPath, StandardCharsets.UTF_8)) {
    writer.write("runtime resource report");
    writer.newLine();
    writer.write("completed");
}
```

`Files.newBufferedWriter` trả về wrapper quản lý chuỗi tài nguyên cần thiết. Đóng writer khi rời scope giúp flush và đóng stream theo hợp đồng thư viện.

Không phải mọi buffer đều có cùng vòng đời. `ByteBuffer.allocate()` tạo buffer trên heap và được quản lý theo cơ chế bộ nhớ Java; direct buffer sử dụng bộ nhớ ngoài heap và có quy tắc quản lý khác. Khi thư viện cung cấp API `close`, `release` hoặc reference-count, phải tuân thủ đúng hợp đồng của thư viện. Không tự giả định rằng mọi direct buffer có thể được giải phóng ngay bằng cách bỏ tham chiếu.

## 6. Ví dụ với socket và connection pool

### 6.1. Socket và stream

Một socket cung cấp kênh truyền dữ liệu; input/output stream được tạo dựa trên socket đó. Các stream đang hoạt động phụ thuộc socket còn mở. Khi kết thúc phiên:

- Ngừng gửi/nhận dữ liệu mới.
- Hoàn tất hoặc hủy thao tác đang chờ theo chính sách timeout.
- Đóng stream/wrapper theo hợp đồng API.
- Đóng socket để giải phóng tài nguyên hệ điều hành.

Nếu đóng socket khi một thread khác còn đang đọc hoặc ghi, thao tác đó có thể thất bại. Vì vậy, trước khi đóng socket dùng chung, cần phối hợp trạng thái các worker và bảo đảm không còn công việc hợp lệ cần socket.

### 6.2. Connection pool

Connection pool là tài nguyên sống lâu ở cấp ứng dụng. Request chỉ mượn một connection handle trong thời gian thực hiện công việc. Khi request kết thúc, đóng handle để trả connection về pool; không đóng pool sau mỗi request.

Vòng đời thường có dạng:

```mermaid
flowchart TD
    A[Khởi tạo ứng dụng] --> B[Tạo connection pool]
    B --> C[Service nhận request]
    C --> D[Lấy connection]
    D --> E[Thực thi query]
    E --> F[Đóng ResultSet và Statement]
    F --> G[Đóng handle Connection, trả về pool]
    G --> C
    C --> H[Shutdown service]
    H --> I[Đóng connection pool]
```

Đóng pool quá sớm có thể làm request đang chạy không lấy được connection hoặc không hoàn thành. Đóng handle quá muộn khiến connection bị giữ, pool cạn và request khác phải chờ. Do đó, scope request phải quản lý handle; scope ứng dụng quản lý pool.

## 7. Tài nguyên phụ thuộc trong tác vụ nền và shutdown ứng dụng

Một trường hợp dễ bỏ sót là thứ tự dừng service có worker bất đồng bộ. Giả sử worker đọc message, truy vấn database và ghi kết quả ra file. Worker phụ thuộc vào message consumer, database client, file service và executor. Nếu đóng database pool trước khi worker hoàn tất, worker đang chạy có thể lỗi giữa chừng.

Thứ tự shutdown nên đi từ thành phần sử dụng tới dependency nền:

1. Ngừng nhận công việc mới hoặc ngừng nhận message mới.
2. Đánh dấu service đang dừng để không tạo thêm task.
3. Chờ task đang chạy hoàn tất trong một khoảng thời gian có giới hạn.
4. Hủy task còn lại nếu hết deadline và xử lý trạng thái dang dở theo chính sách nghiệp vụ.
5. Dừng executor/scheduler và xác nhận worker không còn sử dụng dependency.
6. Đóng client, connection pool, file service hoặc tài nguyên nền dùng chung.
7. Kết thúc application context.

Thứ tự cụ thể phụ thuộc kiến trúc. Nếu executor là thành phần được service sở hữu, service cần dừng và chờ executor trước khi đóng client mà task sử dụng. Nếu framework quản lý vòng đời, phải khai báo quan hệ phụ thuộc hoặc thứ tự destroy để framework thực hiện đúng.

Ví dụ pseudocode:

```java
public void shutdown() throws InterruptedException {
    stopAcceptingNewWork();

    executor.shutdown();
    boolean workersStopped = executor.awaitTermination(20, TimeUnit.SECONDS);
    if (!workersStopped) {
        executor.shutdownNow();
        workersStopped = executor.awaitTermination(5, TimeUnit.SECONDS);
    }

    if (!workersStopped) {
        // Báo cho lifecycle manager xử lý deadline/escalation.
        // Không đóng dependency mà task còn chạy vẫn đang sử dụng.
        throw new IllegalStateException("Workers are still using application dependencies");
    }

    databaseClient.close();
}
```

Đoạn code minh họa cần được điều chỉnh theo cơ chế hủy của task và API thực tế. `shutdownNow()` chủ yếu gửi yêu cầu interrupt; nó không bảo đảm mọi task dừng ngay. Task phải phản hồi interruption hoặc có timeout cho I/O. Nếu task vẫn còn chạy, không thể coi dependency đã an toàn để đóng; lifecycle manager cần áp dụng chính sách escalation hoặc kết thúc process theo deadline đã định. Không nên tiếp tục đóng dependency đang được task sử dụng.

### 7.1. Deadline cho shutdown

Shutdown cũng cần ngân sách thời gian. Nếu chờ vô hạn, tiến trình có thể không dừng trước thời hạn của container/orchestrator. Nếu đóng dependency quá sớm, công việc đang chạy có thể thất bại. Hãy đặt một deadline tổng, chia thời gian cho ngừng nhận việc, drain task, hủy task và đóng dependency; ghi log số task còn lại và nguyên nhân không hoàn tất.

## 8. Lock và tài nguyên cần giải phóng theo scope

Lock cũng có vòng đời: thread lấy lock để bảo vệ vùng dữ liệu rồi phải nhả lock trên mọi đường thoát. Khi giữ nhiều lock lồng nhau, nhả theo thứ tự ngược với thứ tự lấy thường giúp cấu trúc scope dễ đọc và giảm nguy cơ bỏ sót.

```java
lockA.lock();
try {
    lockB.lock();
    try {
        updateSharedState();
    } finally {
        lockB.unlock();
    }
} finally {
    lockA.unlock();
}
```

Thứ tự lấy lock giữa nhiều thread vẫn phải được thiết kế nhất quán để tránh deadlock. Quy tắc nhả lock ngược thứ tự không thay thế chiến lược thứ tự lấy lock toàn hệ thống.

Với semaphore, permit, transaction hoặc tracing span, cần dùng cấu trúc `try/finally` hoặc API scope tương ứng để bảo đảm hoàn trả/đóng khi có exception, return sớm hoặc cancellation.

## 9. Xử lý lỗi trong quá trình thu hồi

Cleanup cũng có thể thất bại. Ví dụ, flush file ném `IOException`, socket close lỗi hoặc rollback transaction thất bại. Một lỗi cleanup không nên khiến các resource còn lại bị bỏ quên.

Khi tự quản lý thủ công, cần:

- Cố gắng đóng từng resource đã cấp phát, kể cả khi một lần đóng trước đó lỗi.
- Giữ lại exception chính từ công việc; ghi nhận lỗi cleanup như suppressed exception hoặc log có liên kết.
- Không che mất lỗi gốc bằng exception phát sinh trong `finally`.
- Không giả định `close()` luôn thành công hoặc luôn idempotent.
- Thiết kế cleanup có thể gọi an toàn nhiều lần chỉ khi hợp đồng API cho phép; nếu không, theo dõi trạng thái sở hữu rõ ràng.

Với tài nguyên Java triển khai `AutoCloseable`, `try-with-resources` là lựa chọn mặc định vì ngôn ngữ đã định nghĩa cách đóng ngược thứ tự và cách lưu suppressed exception.

### 9.1. Tài nguyên cấp phát một phần

Nếu bước cấp phát thứ ba thất bại, hai tài nguyên đã tạo trước đó vẫn phải được thu hồi. Mẫu an toàn là mỗi lần tạo thành công phải lập tức nằm trong một scope cleanup. Tránh viết một chuỗi cấp phát dài rồi chỉ bắt đầu `try/finally` sau khi tất cả bước đã xong, vì lỗi giữa chuỗi có thể làm rò rỉ tài nguyên đã mở.

### 9.2. Timeout và cancellation

Khi request hết deadline hoặc người dùng hủy thao tác, cleanup phải bắt đầu ngay cả khi đường xử lý bình thường chưa hoàn tất. Hủy task không đồng nghĩa tài nguyên đã được giải phóng; task cần kết thúc thao tác I/O, đóng stream, trả connection và nhả lock trong `finally` hoặc cơ chế tương đương.

## 10. Các lỗi thiết kế thường gặp

- **Đóng dependency nền quá sớm.** Ví dụ đóng connection pool trong khi worker còn query database.
- **Đóng theo thứ tự tạo thay vì thứ tự ngược.** Tài nguyên phụ thuộc bị đóng sau khi nền của nó đã mất hiệu lực.
- **Không xác định owner.** Nhiều thành phần cùng đóng một resource hoặc không ai chịu trách nhiệm đóng.
- **Đóng borrowed resource.** Hàm tiện ích đóng stream/connection do caller truyền vào dù caller vẫn cần dùng.
- **Double-close wrapper và delegate.** Cả wrapper lẫn code gọi đều đóng tài nguyên nền mà wrapper đã sở hữu.
- **Cleanup chỉ chạy trên đường thành công.** Exception, return sớm, timeout hoặc cancellation làm bỏ sót close.
- **Dùng shutdownNow rồi đóng dependency ngay.** Task có thể chưa phản hồi interrupt và vẫn còn sử dụng dependency.
- **Chờ shutdown vô hạn.** Một worker bị treo có thể giữ process không dừng được.
- **Đóng handle pool quá muộn.** Connection không được trả về pool làm các request khác chờ hoặc timeout.
- **Bỏ qua lỗi khi close.** Exception cleanup che mất lỗi gốc hoặc khiến các resource còn lại không được giải phóng.

## 11. Checklist thiết kế vòng đời

Trước khi đưa một thành phần vào vận hành, hãy kiểm tra:

- [ ] Mỗi resource có owner rõ ràng và có quy tắc borrowed/owned hoặc chuyển giao ownership.
- [ ] Tài nguyên nền được tạo trước tài nguyên phụ thuộc.
- [ ] Tài nguyên phụ thuộc kết thúc trước tài nguyên nền.
- [ ] Với chuỗi cấp phát lồng nhau, cleanup theo LIFO.
- [ ] Với đồ thị phụ thuộc, mọi consumer đã dừng trước khi dependency bị đóng.
- [ ] Resource được đóng trong scope phù hợp và trên cả đường exception/cancellation.
- [ ] Resource khởi tạo một phần được cleanup khi bước sau thất bại.
- [ ] Wrapper và delegate có một quy tắc sở hữu thống nhất, tránh double-close.
- [ ] Worker được drain hoặc dừng trước khi client/pool mà worker sử dụng bị đóng.
- [ ] Shutdown có deadline, timeout và log cho task không dừng đúng hạn.
- [ ] Lỗi cleanup được ghi nhận mà không che mất exception chính.
- [ ] Connection, file, socket, buffer, lock và permit được trả/đóng theo hợp đồng API.

Khi thiết kế vòng đời, hãy bắt đầu bằng câu hỏi thành phần nào đang sử dụng tài nguyên nào và ai chịu trách nhiệm giải phóng từng tài nguyên. Từ quan hệ đó, xác định thứ tự cấp phát từ nền lên phụ thuộc, rồi xác định thứ tự thu hồi theo chiều ngược lại. LIFO là quy tắc dễ áp dụng cho scope lồng nhau; với service và worker dùng chung dependency, cần dừng consumer trước khi đóng dependency. Kết hợp ownership rõ ràng, cleanup có cấu trúc, timeout và xử lý exception sẽ giúp ứng dụng tránh rò rỉ, lỗi đóng sớm và sự cố trong quá trình shutdown.
