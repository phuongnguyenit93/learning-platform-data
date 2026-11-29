# Phân biệt timeout của Connector với timeout nghiệp vụ

Tomcat có nhiều timeout ở các giai đoạn khác nhau của một kết nối HTTP. Một số timeout giới hạn thời gian chờ request line, dữ liệu upload hoặc request tiếp theo trên keep-alive connection. Một số khác giới hạn vòng đời của request bất đồng bộ. Trong khi đó, thời gian chờ lấy connection database, chạy câu SQL, gọi API bên ngoài hoặc hoàn tất một nghiệp vụ thuộc về ứng dụng và các dependency.

Các loại timeout này không thay thế cho nhau. Ví dụ, `connectionTimeout` của HTTP Connector không phải giới hạn tổng thời gian chạy `doGet()`; `AsyncContext` timeout không tự động hủy một câu SQL đang chạy; còn timeout của reverse proxy có thể đóng kết nối phía client trong khi Tomcat vẫn tiếp tục xử lý. Muốn tránh request treo và tài nguyên bị giữ quá lâu, cần gắn từng timeout với đúng giai đoạn, sau đó phối hợp chúng bằng một deadline nghiệp vụ có giới hạn.

## 1. Timeout là giới hạn cho một loại chờ cụ thể

### 1.1. Một request đi qua nhiều giai đoạn

Một request HTTP thường trải qua các giai đoạn sau:

1. Client mở kết nối TCP tới load balancer, reverse proxy hoặc Tomcat.
2. Tomcat chấp nhận kết nối và chờ request line cùng dữ liệu HTTP ban đầu.
3. Client gửi request headers và request body.
4. Tomcat dispatch request vào Filter/Servlet.
5. Ứng dụng thực hiện nghiệp vụ, có thể chờ queue, database, HTTP API hoặc hệ thống khác.
6. Ứng dụng tạo response; Tomcat gửi dữ liệu về client.
7. Nếu kết nối được giữ lại, Tomcat chờ request tiếp theo trên keep-alive connection.

Mỗi giai đoạn có thể cần một giới hạn riêng. Một kết nối TCP mở lâu không nhất thiết có nghĩa Servlet đang chạy lâu; một Servlet chạy lâu cũng không nhất thiết là Connector đang chờ dữ liệu mạng.

```mermaid
flowchart TD
    A[Client connect] --> B[Tomcat accept socket]
    B --> C[Chờ request line / HTTP input<br/>Connector connectionTimeout]
    C --> D[Đọc request body<br/>connectionTimeout hoặc connectionUploadTimeout]
    D --> E[Filter và Servlet]
    E --> F[Deadline nghiệp vụ]
    F --> G[Database / HTTP downstream<br/>pool, query, connect, response timeout]
    G --> H[Tạo và ghi response]
    H --> I{Giữ kết nối?}
    I -->|Có| J[Chờ request kế tiếp<br/>keepAliveTimeout]
    I -->|Không| K[Đóng kết nối]
    J --> C
```

Sơ đồ mô tả HTTP/1.1 theo cách khái quát. HTTP/2 có stream và frame trên một connection, nên một số khái niệm keep-alive/idle timeout được áp dụng ở cấp connection hoặc stream theo tài liệu protocol tương ứng.

### 1.2. Phân biệt timeout kỹ thuật và timeout nghiệp vụ

**Timeout kỹ thuật** giới hạn một thao tác hạ tầng cụ thể, ví dụ chờ socket, chờ connection pool hoặc chờ một HTTP response. **Timeout nghiệp vụ** giới hạn thời gian một use case được phép tiêu tốn để trả kết quả theo yêu cầu sản phẩm.

Ví dụ, chức năng tạo đơn hàng có deadline 8 giây. Trong 8 giây đó, ứng dụng có thể cần tối đa 1 giây để lấy connection, 3 giây cho SQL, 2 giây gọi dịch vụ thanh toán và phần thời gian còn lại để xử lý/ghi response. Mỗi thao tác cần timeout riêng nhỏ hơn hoặc bằng phần ngân sách còn lại. Nếu chỉ đặt timeout 30 giây cho Connector, chức năng vẫn có thể chạy vượt quá 8 giây.

### 1.3. Timeout không đồng nghĩa với hủy công việc

Timeout có thể chỉ làm một trong các việc sau:

- Ngừng chờ một thao tác và trả lỗi cho caller.
- Đóng socket hoặc connection.
- Gọi callback báo timeout.
- Đánh dấu request async đã hết thời gian.
- Yêu cầu driver/client hủy công việc nếu API hỗ trợ.

Việc timeout của một tầng không đảm bảo các tầng dưới tự dừng. Ví dụ, reverse proxy có thể trả 504 cho client trong khi query database vẫn chạy; `AsyncContext` có thể gọi `onTimeout()` nhưng worker thread riêng vẫn tiếp tục thực thi. Cần thiết kế cancellation, deadline propagation và cleanup cho từng dependency.

## 2. Các timeout quan trọng của Tomcat HTTP Connector

### 2.1. `connectionTimeout`

Thuộc tính `connectionTimeout` quy định số mili giây Connector chờ sau khi chấp nhận một kết nối để nhận request URI line. Trong Tomcat 11, giá trị mặc định trong Configuration Reference là 60.000 ms (60 giây), nhưng file `server.xml` chuẩn đi kèm Tomcat đặt giá trị 20.000 ms (20 giây). Giá trị cấu hình thực tế của instance mới là giá trị cần kiểm tra.

Ví dụ:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000" />
```

Điều cần hiểu:

- Đây là thời gian chờ ở giai đoạn HTTP input sau khi socket đã được accept.
- Nó không phải TCP connect timeout của client. TCP connect timeout được cấu hình ở phía client hoặc network stack.
- Nó không phải giới hạn tổng thời gian chạy Servlet/service method.
- Đặt `-1` có nghĩa không giới hạn timeout theo thuộc tính này; điều đó có thể khiến kết nối chờ quá lâu nếu client không gửi dữ liệu.

Không nên gọi `connectionTimeout` là “thời gian tối đa cho một request”. Nó chỉ kiểm soát một giai đoạn đọc kết nối do Connector quy định.

### 2.2. `keepAliveTimeout`

Với HTTP/1.1 keep-alive, sau khi một request hoàn tất, Tomcat có thể giữ TCP connection để client gửi request tiếp theo. `keepAliveTimeout` là thời gian Connector chờ request HTTP tiếp theo trước khi đóng kết nối. Nếu không cấu hình, giá trị mặc định lấy từ `connectionTimeout`.

Ví dụ:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="10000"
    maxKeepAliveRequests="100" />
```

`keepAliveTimeout` giới hạn khoảng idle giữa các request trên kết nối được giữ lại. Nó không giới hạn thời gian xử lý một request đang chạy. Nếu đặt quá thấp, client có thể phải mở TCP/TLS connection thường xuyên hơn; nếu đặt quá cao, nhiều connection idle có thể chiếm tài nguyên và slot kết nối.

Với HTTP/2, `keepAliveTimeout` có ngữ nghĩa ở tầng HTTP/2 connection/frame và stream. Không sao chép cách diễn giải HTTP/1.1 sang HTTP/2 mà không đọc phần HTTP/2 Upgrade Protocol Configuration của đúng phiên bản Tomcat.

### 2.3. `connectionUploadTimeout` và `disableUploadTimeout`

Tomcat hỗ trợ một timeout riêng, thường dài hơn, cho giai đoạn upload dữ liệu. Hai thuộc tính cần được hiểu cùng nhau:

- `connectionUploadTimeout`: timeout tính bằng mili giây khi data upload đang diễn ra; giá trị mặc định được tài liệu Tomcat 11 nêu là 300.000 ms (300 giây).
- `disableUploadTimeout`: nếu `true` (mặc định), timeout riêng cho upload bị vô hiệu hóa và `connectionTimeout` tiếp tục được dùng. Nếu đặt `false`, `connectionUploadTimeout` mới có hiệu lực trong giai đoạn upload.

Ví dụ:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    disableUploadTimeout="false"
    connectionUploadTimeout="120000" />
```

Trong ví dụ này, Tomcat dùng timeout 20 giây cho giai đoạn chờ request line và dùng timeout upload 120 giây khi cơ chế upload timeout được áp dụng. Đây là ví dụ cấu hình, không phải khuyến nghị dùng chung cho mọi endpoint.

Upload timeout không phải giới hạn tổng thời gian nghiệp vụ xử lý file. Sau khi body được đọc, việc scan file, ghi object storage, cập nhật database hoặc gọi dịch vụ xử lý vẫn cần timeout nghiệp vụ riêng. Với upload rất lớn, cần thêm giới hạn kích thước, tốc độ tối thiểu, thời gian upload tổng thể ở edge/proxy và chính sách hủy upload.

### 2.4. `asyncTimeout`

`asyncTimeout` là timeout mặc định cho các request Servlet xử lý bất đồng bộ. Tomcat 11 ghi nhận mặc định là 30.000 ms (30 giây), phù hợp với mặc định của Servlet specification.

Ví dụ:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    asyncTimeout="30000" />
```

Ứng dụng có thể đặt timeout riêng trên `AsyncContext` bằng `setTimeout()`:

```java
AsyncContext async = request.startAsync();
async.setTimeout(15_000); // 15 giây cho chu kỳ async này
```

Theo Servlet API, timeout bằng 0 hoặc số âm có nghĩa không đặt timeout cho AsyncContext. Nếu không gọi `setTimeout()`, container dùng timeout mặc định có thể đọc bằng `getTimeout()`.

`asyncTimeout` chỉ liên quan đến vòng đời asynchronous processing. Nó không đặt giới hạn tổng quát cho Servlet đồng bộ đang chạy trong `doGet()` hoặc `doPost()`, và cũng không tự đặt query timeout cho JDBC.

### 2.5. Bảng tóm tắt Connector timeout

| Thuộc tính | Giai đoạn | Giá trị mặc định theo tài liệu Tomcat 11 | Không giới hạn điều gì? |
|---|---|---:|---|
| `connectionTimeout` | Chờ request URI line sau khi accept; cũng áp dụng cho body nếu upload timeout bị disable | 60.000 ms trong API reference; `server.xml` mẫu đặt 20.000 ms | Không giới hạn tổng thời gian chạy Servlet/nghiệp vụ |
| `keepAliveTimeout` | Chờ request tiếp theo trên HTTP/1.1 keep-alive connection | Theo `connectionTimeout` nếu không đặt | Không giới hạn thời gian của request hiện tại |
| `connectionUploadTimeout` | Đọc dữ liệu upload khi `disableUploadTimeout=false` | 300.000 ms | Không giới hạn xử lý file sau upload hoặc deadline nghiệp vụ |
| `disableUploadTimeout` | Chọn có dùng timeout upload riêng không | `true` | `true` nghĩa là không dùng `connectionUploadTimeout` |
| `asyncTimeout` | Request Servlet async | 30.000 ms | Không tự hủy JDBC/HTTP call đang chạy trong worker |

Các mặc định có thể thay đổi theo phiên bản hoặc file cấu hình phân phối. Khi vận hành, hãy kiểm tra `server.xml`, cấu hình được áp dụng và Configuration Reference đúng phiên bản Tomcat.

## 3. Timeout nghiệp vụ thuộc về ứng dụng

### 3.1. Định nghĩa deadline cho use case

Deadline nghiệp vụ là thời điểm muộn nhất mà một thao tác được phép hoàn tất. Ví dụ:

- Tìm kiếm sản phẩm: tối đa 2 giây.
- Tạo đơn hàng: tối đa 8 giây.
- Xác nhận thanh toán đồng bộ: tối đa 12 giây.
- Xuất báo cáo lớn: chuyển sang job bất đồng bộ, không giữ request HTTP mở nhiều phút.

Giá trị phải dựa trên SLA/SLO sản phẩm, hành vi client, thời gian xử lý bình thường và khả năng của dependency. Không lấy timeout mặc định của Tomcat làm SLA nghiệp vụ.

### 3.2. Dùng deadline tuyệt đối thay vì cộng timeout lại ở từng tầng

Nếu mỗi tầng tự đặt timeout 10 giây, một request đi qua ba tầng có thể kéo dài gần 30 giây. Điều đó làm deadline tổng thể bị vượt quá.

Thay vào đó, tạo một deadline tổng và truyền thời gian còn lại xuống các thao tác tiếp theo:

```java
long deadlineNanos = System.nanoTime()
        + TimeUnit.SECONDS.toNanos(8);

long remainingNanos = deadlineNanos - System.nanoTime();
if (remainingNanos <= 0) {
    throw new TimeoutException("Business deadline exceeded");
}

long remainingMillis = Math.max(
        1,
        TimeUnit.NANOSECONDS.toMillis(remainingNanos));

// Truyền remainingMillis tới HTTP client, queue hoặc service kế tiếp.
```

Dùng `System.nanoTime()` để đo thời gian trôi qua vì nó không bị thay đổi bởi chỉnh đồng hồ hệ thống. Không dùng `System.currentTimeMillis()` làm đồng hồ đo elapsed time cho timeout nội bộ. Với deadline được truyền qua nhiều service, có thể cần truyền deadline epoch hoặc ngân sách còn lại theo giao thức; mỗi service nên chuyển thành monotonic deadline cục bộ khi bắt đầu xử lý.

### 3.3. Phân biệt các timeout database

Khi ứng dụng dùng JDBC/DataSource, ít nhất cần phân biệt:

- **Connection acquisition timeout:** thời gian chờ lấy connection từ pool. Thường cấu hình ở connection pool, ví dụ `maxWaitMillis`/`maxWait` tùy pool và phiên bản.
- **Connection/login timeout:** thời gian driver chờ thiết lập kết nối tới database. JDBC có `DriverManager.setLoginTimeout()`; pool/driver có thể có cấu hình riêng.
- **Query timeout:** thời gian tối đa cho một câu lệnh SQL. JDBC cung cấp `Statement.setQueryTimeout(int)` tính bằng giây.
- **Transaction timeout:** giới hạn thời gian transaction theo transaction manager/framework/database.
- **Socket/network timeout:** giới hạn chờ dữ liệu trên kết nối database theo driver hoặc cấu hình mạng.

Ví dụ query timeout:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
             "select status from orders where id = ?")) {

    statement.setString(1, orderId);
    statement.setQueryTimeout(5); // giây

    try (ResultSet resultSet = statement.executeQuery()) {
        // Đọc kết quả
    }
}
```

`setQueryTimeout(5)` không giới hạn thời gian chờ `dataSource.getConnection()`. Connection pool cần timeout riêng. Khả năng hủy câu lệnh và độ chính xác timeout còn phụ thuộc JDBC driver/database; cần kiểm thử với driver thực tế và kiểm tra query có thực sự dừng sau timeout không.

### 3.4. Phân biệt timeout của HTTP client

Khi Servlet gọi một API khác, có thể cần:

- Connect timeout: giới hạn thời gian thiết lập kết nối TCP/TLS tới upstream.
- Request/response timeout: giới hạn thời gian chờ phản hồi cho một request.
- Read timeout: giới hạn thời gian chờ dữ liệu tiếp theo trong một số client API.
- Overall business deadline: giới hạn toàn bộ chuỗi thao tác, kể cả retry.

Ví dụ với Java `HttpClient`:

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://inventory.example.internal/items/42"))
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString());
```

Ví dụ đặt connect timeout 2 giây và request timeout 5 giây. Nếu dùng `send()` đồng bộ, thread gọi vẫn chờ cho tới khi có kết quả hoặc timeout; timeout không tự chuyển code sang async. Với `sendAsync()`, caller có thể xử lý bằng `CompletableFuture`, nhưng cần áp dụng deadline, cancellation và giới hạn số request đang chờ.

### 3.5. Timeout của queue và executor

Một request có thể chờ được nhận vào executor hoặc queue trước khi bắt đầu xử lý. Nếu queue không giới hạn hoặc task không có deadline, request có thể hết hạn ở proxy nhưng vẫn nằm trong queue và chạy sau đó.

Nên:

- Dùng bounded queue.
- Ghi nhận thời điểm request được enqueue.
- Tính thời gian còn lại trước khi bắt đầu task.
- Bỏ task đã hết deadline nếu nghiệp vụ không còn giá trị.
- Dùng rejection policy để phản hồi overload có kiểm soát.
- Hủy task khi client đã ngắt hoặc request async đã timeout, nếu task hỗ trợ cancellation.

Không dùng `Thread.sleep()` hoặc vòng lặp chờ để triển khai timeout. Dùng API timeout, scheduler hoặc cancellation phù hợp với thư viện.

## 4. `AsyncContext` timeout không phải business cancellation

### 4.1. Khi nào AsyncContext bắt đầu tính timeout?

`AsyncContext` được tạo khi ứng dụng gọi `request.startAsync()`. Timeout áp dụng sau khi container-initiated dispatch đã trả lại quyền điều khiển cho container. Nếu không gọi `complete()` hoặc một trong các phương thức `dispatch()` trước khi hết thời gian, container phát sự kiện timeout.

Mặc định Servlet API là 30.000 ms. Có thể đọc timeout bằng `getTimeout()` và đặt lại bằng `setTimeout(long)`.

### 4.2. Điều gì xảy ra khi AsyncContext timeout?

Theo Jakarta Servlet API, khi async operation timeout:

1. Container gọi `onTimeout()` trên các `AsyncListener` đã đăng ký.
2. Nếu không listener nào gọi `complete()` hoặc `dispatch()`, container thực hiện error dispatch với status `500 Internal Server Error`.

Ứng dụng có thể chọn response phù hợp hơn bằng cách xử lý `onTimeout()`. Tuy nhiên, việc thông báo timeout không có nghĩa container đã hủy một JDBC query hoặc task trong executor do ứng dụng tạo.

### 4.3. Ví dụ đăng ký AsyncListener

```java
AsyncContext async = request.startAsync();
async.setTimeout(10_000);

async.addListener(new AsyncListener() {
    @Override
    public void onTimeout(AsyncEvent event) throws IOException {
        HttpServletResponse response =
                (HttpServletResponse) async.getResponse();

        if (!response.isCommitted()) {
            response.setStatus(HttpServletResponse.SC_GATEWAY_TIMEOUT);
        }

        event.getAsyncContext().complete();
    }

    @Override
    public void onComplete(AsyncEvent event) { }

    @Override
    public void onError(AsyncEvent event) { }

    @Override
    public void onStartAsync(AsyncEvent event) { }
});
```

Đây là ví dụ minh họa callback timeout. Trong ứng dụng thật, cần phối hợp listener với task đang chạy bằng trạng thái thread-safe: yêu cầu hủy task, ngăn worker ghi response sau khi request đã hoàn tất và bảo đảm chỉ một đường gọi `complete()`. Không nên để worker tiếp tục truy cập response sau khi listener đã đóng chu kỳ async.

`504 Gateway Timeout` phù hợp khi ứng dụng đang đóng vai trò gateway và timeout khi chờ upstream. Với API nghiệp vụ thông thường, hãy chọn mã lỗi theo hợp đồng API; không mặc định mọi timeout đều phải trả 504.

### 4.4. Hủy task khi async request timeout

Nếu ứng dụng dùng `ExecutorService`, có thể lưu `Future<?>` của task và gọi `cancel(true)` khi async timeout. Tuy nhiên:

- `cancel(true)` chỉ gửi interrupt; task phải hợp tác với interrupt.
- JDBC driver hoặc HTTP client có thể không dừng ngay khi thread bị interrupt.
- Nếu task đã gửi lệnh tới hệ thống ngoài, hủy phía caller không bảo đảm hệ thống ngoài rollback.
- Cần dùng query timeout, request timeout và cancellation API của dependency.

Với tác vụ không thể hủy an toàn, cân nhắc chuyển thành job bền vững có trạng thái, idempotency và cơ chế kiểm tra kết quả thay vì giữ một HTTP request mở.

## 5. Reverse proxy và client timeout

### 5.1. Timeout ở mỗi hop

Một request production thường đi qua nhiều tầng:

```text
Browser / API client
       |
       v
CDN / WAF / Load balancer
       |
       v
Reverse proxy
       |
       v
Tomcat Connector
       |
       v
Servlet / Business service
       |
       +----> Database
       |
       +----> Internal HTTP service
```

Mỗi tầng có timeout riêng. Client có thể timeout trước proxy; proxy có thể timeout trước Tomcat; Tomcat có thể vẫn đang xử lý sau khi proxy đóng upstream connection. Database có thể tiếp tục query cho tới khi query timeout hoặc server cancel.

Vì vậy, phải kiểm tra log và metric ở nhiều tầng để xác định timeout xảy ra ở đâu. Một mã lỗi 504 ở client không tự chứng minh Tomcat Connector đã timeout.

### 5.2. Proxy read timeout không nhất thiết là tổng response deadline

Một số reverse proxy định nghĩa read timeout là thời gian tối đa giữa hai lần đọc dữ liệu từ upstream, thay vì thời gian tổng từ lúc gửi request tới lúc nhận byte cuối cùng. Ví dụ, với Nginx `proxy_read_timeout`, timeout được tính giữa hai lần đọc liên tiếp từ upstream.

Điều này có nghĩa một response streaming gửi dữ liệu định kỳ có thể chạy lâu hơn giá trị read timeout, miễn là không có khoảng im lặng vượt ngưỡng. Nếu cần giới hạn tổng thời gian nghiệp vụ, phải có deadline riêng ở ứng dụng hoặc tầng gateway hỗ trợ total request deadline.

Luôn đọc tài liệu của proxy/load balancer cụ thể. Các tên như `read_timeout`, `response_timeout`, `idle_timeout` hoặc `request_timeout` có thể mang ý nghĩa khác nhau giữa nhà cung cấp.

### 5.3. Chọn thứ tự timeout hợp lý

Với một request đồng bộ thông thường, có thể dùng quy tắc:

- Deadline nghiệp vụ nhỏ hơn timeout chờ response của proxy.
- Timeout proxy nhỏ hơn hoặc bằng timeout chờ tổng thể của client, để server có cơ hội trả lỗi có kiểm soát trước khi client tự bỏ cuộc.
- Timeout từng dependency phải nhỏ hơn phần ngân sách nghiệp vụ còn lại tại thời điểm gọi.
- AsyncContext timeout nên lớn hơn deadline nghiệp vụ một khoảng nhỏ để ứng dụng có thời gian xử lý timeout nghiệp vụ và tạo response; hoặc được đặt theo chính sách async tương đương nếu listener xử lý có kiểm soát.

Đây không phải thứ tự cố định cho mọi hệ thống. Timeout Connector như `connectionTimeout`, `keepAliveTimeout` và upload timeout áp dụng ở các giai đoạn trước/ngoài thời gian xử lý nghiệp vụ, nên không thể đặt chúng vào cùng một chuỗi so sánh đơn giản.

## 6. Thiết kế timeout theo ngân sách end-to-end

### 6.1. Ví dụ ngân sách cho API tạo đơn hàng

Giả sử sản phẩm yêu cầu API tạo đơn hàng trả kết quả trong tối đa 8 giây. Có thể phân bổ ngân sách như sau:

| Giai đoạn | Timeout/ngân sách ví dụ | Ghi chú |
|---|---:|---|
| Client chờ response | 12 giây | Client cho phép thêm thời gian mạng và hiển thị lỗi |
| Reverse proxy upstream | 10 giây | Lớn hơn deadline nghiệp vụ để nhận response timeout có kiểm soát |
| Business deadline | 8 giây | Giới hạn tổng use case ở ứng dụng |
| AsyncContext timeout | 8,5 giây | Chỉ dùng nếu endpoint thực sự async; cho listener thời gian phản ứng |
| Chờ connection pool | 1 giây | Không để request xếp hàng quá lâu |
| SQL query | Tối đa 3 giây | Truyền ngân sách còn lại, không cộng thêm 3 giây vô điều kiện |
| Payment API connect | 1 giây | Giới hạn bắt tay tới upstream |
| Payment API request | Tối đa 2 giây hoặc phần ngân sách còn lại | Có retry thì phải trừ thời gian retry vào cùng deadline |

Các giá trị là ví dụ để minh họa quan hệ timeout. Tổng thời gian thực tế còn phụ thuộc thời gian xử lý CPU, serialization, queue, network và response write. Không cộng đơn giản các timeout nếu các thao tác chạy song song; hãy tính deadline của toàn use case.

### 6.2. Retry phải nằm trong cùng deadline

Retry có thể cải thiện khả năng phục hồi lỗi tạm thời, nhưng nếu mỗi lần retry được cấp timeout đầy đủ thì tổng thời gian sẽ vượt deadline.

Ví dụ không tốt:

```text
Business timeout: 8 giây
Attempt 1: 5 giây
Attempt 2: 5 giây
Attempt 3: 5 giây
Tổng thời gian có thể: 15 giây + backoff
```

Ví dụ tốt hơn:

```text
Deadline tuyệt đối: T0 + 8 giây
Attempt 1: dùng ngân sách còn lại
Backoff: chỉ thực hiện nếu còn đủ thời gian
Attempt 2: dùng phần ngân sách còn lại
Hết deadline: dừng retry và trả lỗi
```

Chỉ retry thao tác idempotent hoặc có idempotency key/cơ chế chống tạo giao dịch trùng. Không retry mù quáng một lệnh thanh toán hoặc tạo đơn hàng khi không biết hệ thống phía sau đã commit hay chưa.

### 6.3. Timeout và mã HTTP

Chọn mã HTTP theo ngữ cảnh:

| Mã | Trường hợp điển hình |
|---|---|
| `408 Request Timeout` | Server không nhận được request đầy đủ trong thời gian cho phép từ client |
| `504 Gateway Timeout` | Thành phần gateway/proxy không nhận được phản hồi kịp thời từ upstream |
| `503 Service Unavailable` | Service quá tải, không thể nhận thêm công việc hoặc dependency tạm thời không sẵn sàng |
| `500 Internal Server Error` | Lỗi không được phân loại cụ thể; không nên dùng thay thế cho mọi timeout đã biết |

Không phải mọi timeout trong Tomcat đều tự động trả một mã HTTP cố định. Kết quả phụ thuộc giai đoạn timeout, container, ứng dụng, proxy và việc response đã commit hay chưa.

## 7. Cấu hình Connector timeout có kiểm soát

### 7.1. Ví dụ cấu hình HTTP/1.1

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100"
    disableUploadTimeout="false"
    connectionUploadTimeout="120000"
    asyncTimeout="30000"
    maxThreads="200"
    maxConnections="8192"
    acceptCount="100" />
```

Giải thích:

- `connectionTimeout=20000`: giới hạn chờ request URI line ở mức 20 giây.
- `keepAliveTimeout=15000`: chờ tối đa 15 giây cho request kế tiếp trên HTTP/1.1 keep-alive.
- `disableUploadTimeout=false`: bật việc dùng upload timeout riêng.
- `connectionUploadTimeout=120000`: dùng 120 giây cho giai đoạn upload.
- `asyncTimeout=30000`: mặc định 30 giây cho AsyncContext nếu ứng dụng không đặt riêng.
- `maxThreads`, `maxConnections`, `acceptCount`: giới hạn concurrency/queue, không phải timeout nghiệp vụ.

Không sao chép nguyên cấu hình này vào production mà chưa đánh giá tải, giới hạn upload, proxy timeout, khả năng của dependency và phiên bản Tomcat. Với hệ thống không nhận upload lớn, có thể không cần bật upload timeout riêng.

### 7.2. Xác minh cấu hình đang chạy

Không chỉ đọc file `server.xml`; hãy xác định instance Tomcat thực tế dùng `CATALINA_BASE` nào, Connector nào đang nhận traffic và cấu hình có được nạp thành công không.

Các cách xác minh:

- Đọc log startup để phát hiện thuộc tính không hợp lệ hoặc lỗi cấu hình.
- Dùng JMX/management interface được bảo vệ để xem trạng thái Connector và thread pool.
- Kiểm tra effective configuration trong deployment automation/config management.
- Thử nghiệm với client có thể kiểm soát thời gian gửi request line/body và khoảng idle keep-alive.
- Đo thời gian request tại proxy, access log, APM và dependency để xác định nơi timeout.

Không mở JMX hoặc Tomcat Manager ra mạng công cộng chỉ để kiểm tra timeout. Bảo vệ giao diện quản trị bằng network policy và xác thực phù hợp.

## 8. Kiểm thử và chẩn đoán timeout

### 8.1. Phân loại triệu chứng

| Triệu chứng | Nơi cần kiểm tra trước |
|---|---|
| Client mở TCP nhưng không gửi request line | Connector `connectionTimeout`, network và client behavior |
| Upload bị ngắt giữa chừng | `disableUploadTimeout`, `connectionUploadTimeout`, proxy upload/read timeout và kích thước request |
| Kết nối idle bị đóng khi không gửi request tiếp | `keepAliveTimeout`, proxy/client keep-alive policy |
| Servlet đồng bộ chạy lâu, thread bận tăng | Business logic, JDBC/HTTP client, lock và timeout dependency |
| Async request kết thúc quanh 30 giây | `asyncTimeout`, `AsyncContext.setTimeout()` và listener |
| Proxy trả 504 nhưng Tomcat vẫn có thread xử lý | Proxy timeout, cancellation propagation, async worker và downstream query |
| Query database kéo dài sau khi client đã timeout | JDBC query/transaction timeout và cơ chế cancel ở driver/database |
| Request xếp hàng lâu trước khi chạy | Executor queue, thread pool, connection pool và overload policy |

### 8.2. Dùng timestamp và correlation ID

Khi điều tra, cần ghép sự kiện cùng một request qua các tầng:

1. Timestamp client gửi request.
2. Timestamp proxy nhận request và chuyển upstream.
3. Access log Tomcat ghi request/status/duration.
4. Log ứng dụng tại thời điểm bắt đầu nghiệp vụ và gọi dependency.
5. Log database/API downstream nếu có correlation ID.
6. Timestamp client nhận timeout hoặc response.

Không ghi token, password, cookie hoặc payload nhạy cảm vào log. Correlation ID phải được truyền qua các tầng theo quy tắc thống nhất và không dùng làm dữ liệu xác thực.

### 8.3. Kiểm thử từng timeout riêng

Nên xây dựng các bài test có thể tái hiện:

- Client kết nối nhưng trì hoãn request line.
- Client gửi headers nhưng upload body rất chậm.
- Client giữ HTTP/1.1 keep-alive idle.
- Servlet đồng bộ chờ một dependency giả lập.
- AsyncContext không complete cho tới khi timeout.
- Database query cố ý chậm hoặc pool hết connection.
- HTTP downstream chậm connect hoặc chậm response.
- Proxy timeout trước khi ứng dụng hoàn tất.

Với mỗi bài test, ghi nhận tầng nào phát timeout, mã lỗi phía client, log Tomcat, trạng thái worker và liệu công việc downstream đã thực sự dừng hay chưa.

### 8.4. Công cụ thực hành

Một số công cụ có thể giúp tạo và quan sát tình huống:

```bash
# Gửi request với giới hạn tổng thời gian phía client
curl --max-time 12 -v http://localhost:8080/orders

# Giới hạn thời gian chờ kết nối TCP phía client
curl --connect-timeout 2 --max-time 12 -v http://localhost:8080/orders

# Gửi request body từ file lớn hoặc stream để kiểm tra upload
curl --max-time 120 -v \
  -H "Content-Type: application/octet-stream" \
  --data-binary @large-test.bin \
  http://localhost:8080/upload
```

Các tùy chọn `curl` ở trên là timeout phía client. Chúng không cấu hình timeout bên trong Tomcat. Khi client timeout, phải kiểm tra xem server có dừng công việc hay vẫn tiếp tục xử lý.

## 9. Quy trình thiết kế timeout cho một endpoint production

Giả sử endpoint `/orders/checkout` gọi database và payment service.

**Bước 1 — Xác định SLA nghiệp vụ.** Sản phẩm yêu cầu checkout hoàn tất trong tối đa 8 giây. Đây là business deadline cần được kiểm soát trong ứng dụng.

**Bước 2 — Xác định các hop.** Ghi rõ client, CDN/WAF, load balancer, reverse proxy, Tomcat, database và payment service; lấy timeout hiện hành của từng tầng.

**Bước 3 — Kiểm tra Connector.** Xác định `connectionTimeout`, `keepAliveTimeout`, upload timeout và `asyncTimeout`. Không dùng các thuộc tính này để đại diện cho deadline checkout.

**Bước 4 — Chia ngân sách.** Đặt timeout lấy connection, query, connect/payment request và queue theo phần thời gian còn lại. Retry phải trừ vào cùng deadline.

**Bước 5 — Chọn xử lý đồng bộ hay async.** Nếu request có thể hoàn tất nhanh và ổn định, xử lý đồng bộ với downstream timeout phù hợp. Nếu dùng AsyncContext, đặt timeout và listener; đồng thời có cơ chế hủy task.

**Bước 6 — Chọn timeout proxy/client.** Để proxy và client có thời gian chờ lớn hơn business deadline đủ để nhận response lỗi có kiểm soát. Kiểm tra semantics của timeout proxy là idle/read hay total duration.

**Bước 7 — Kiểm thử lỗi.** Giả lập database chậm, payment service chậm, pool hết connection và client disconnect. Xác minh worker, connection và task được giải phóng.

**Bước 8 — Quan sát production.** Theo dõi latency percentile, timeout count theo từng tầng, thread busy, connection pool, retry, 4xx/5xx và các task vẫn chạy sau khi request kết thúc.

## 10. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Xem `connectionTimeout` là thời gian tối đa cho Servlet | Business code vẫn có thể chạy rất lâu | Đặt deadline nghiệp vụ và timeout dependency |
| Cho rằng `connectionUploadTimeout` có hiệu lực mặc định | Upload vẫn dùng `connectionTimeout` khi `disableUploadTimeout=true` | Cấu hình hai thuộc tính cùng nhau và xác minh phiên bản |
| Nhầm `keepAliveTimeout` với request timeout | Đóng nhầm kết nối hoặc giữ connection idle quá lâu | Chỉ dùng cho khoảng chờ request tiếp theo |
| Dùng `asyncTimeout` để hủy JDBC | Query có thể tiếp tục chạy sau callback timeout | Đặt query timeout và cơ chế cancel riêng |
| Chỉ cấu hình proxy timeout | Backend có thể tiếp tục xử lý sau khi proxy đóng kết nối | Propagate cancellation/deadline xuống ứng dụng và dependency |
| Cộng timeout riêng cho mỗi lần retry | Tổng thời gian vượt SLA | Dùng một deadline chung cho toàn bộ retry |
| Đặt timeout vô hạn (`-1` hoặc `0`) không có lý do | Kết nối/request có thể giữ tài nguyên vô thời hạn | Đặt giới hạn và theo dõi timeout |
| Chỉ nhìn mã 504 để kết luận Tomcat timeout | Timeout có thể xảy ra ở proxy hoặc dependency | Ghép log, timestamp và correlation ID nhiều tầng |
| Tăng timeout để “sửa” mọi request chậm | Thread và connection bị giữ lâu hơn, tăng nguy cơ cạn tài nguyên | Tìm bottleneck và đặt timeout theo SLA |
| Cho rằng timeout tự động rollback nghiệp vụ | Hệ thống ngoài có thể đã commit tác vụ | Dùng transaction, idempotency và reconciliation |

## 11. Những điểm cần nhớ

- Mỗi timeout chỉ giới hạn một giai đoạn hoặc một thao tác; không có một Connector timeout bao phủ toàn bộ nghiệp vụ.
- `connectionTimeout` chờ request URI line sau khi accept; nó không phải TCP connect timeout và không phải thời gian tối đa chạy Servlet.
- `keepAliveTimeout` giới hạn thời gian idle chờ request kế tiếp trên HTTP/1.1 keep-alive connection.
- `connectionUploadTimeout` chỉ có hiệu lực khi `disableUploadTimeout=false`; mặc định `disableUploadTimeout` là `true`.
- `asyncTimeout` là timeout mặc định cho Servlet async, mặc định 30 giây trong Tomcat 11; `AsyncContext.setTimeout(0)` hoặc giá trị âm có nghĩa không timeout.
- Business deadline phải được thực thi trong ứng dụng và truyền phần ngân sách còn lại tới queue, JDBC, HTTP client và các dependency.
- AsyncContext timeout không tự hủy task, query hoặc lời gọi dịch vụ đang chạy.
- Proxy timeout có thể xảy ra trước khi Tomcat dừng xử lý; cần cancellation và correlation ID để theo dõi công việc còn sót.
- Retry phải nằm trong cùng deadline và chỉ thực hiện an toàn với thao tác idempotent hoặc có idempotency key.
- Khi điều tra, xác định tầng phát timeout trước khi thay đổi cấu hình.

## Tài liệu tham chiếu chính thức

- [Apache Tomcat 11 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — HTTP/2 Upgrade Protocol Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http2.html)
- [Jakarta Servlet 6.1 API — AsyncContext](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/asynccontext)
- [Jakarta Servlet 6.1 Specification](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1)
- [Java SE — Statement.setQueryTimeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Statement.html#setQueryTimeout(int))
- [Java SE — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [NGINX — proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)
