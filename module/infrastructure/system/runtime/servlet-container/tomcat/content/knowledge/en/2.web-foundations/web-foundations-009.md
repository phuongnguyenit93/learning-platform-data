# Blocking I/O, non-blocking I/O và xử lý Servlet

Khi một ứng dụng web chạy trên Apache Tomcat, một HTTP request có thể phải chờ dữ liệu từ client, chờ database, chờ dịch vụ bên ngoài hoặc chờ socket có thể ghi response. Cách chương trình chờ những hoạt động này ảnh hưởng trực tiếp đến số thread cần dùng, số kết nối có thể phục vụ và khả năng chịu tải khi client phản hồi chậm.

Blocking I/O và non-blocking I/O mô tả cách một thao tác đọc/ghi tương tác với luồng thực thi. Servlet synchronous và Servlet asynchronous mô tả cách container quản lý vòng đời xử lý request. Đây là hai khía cạnh liên quan nhưng không đồng nhất: Tomcat có thể dùng NIO ở tầng Connector trong khi mã Servlet vẫn đọc request hoặc gọi database theo cách blocking.

## 1. Blocking I/O và non-blocking I/O là gì?

### Blocking I/O

Với blocking I/O, lời gọi đọc hoặc ghi có thể giữ thread hiện tại cho đến khi thao tác hoàn thành, có dữ liệu để đọc, có chỗ để ghi hoặc xảy ra lỗi/timeout.

Ví dụ Java:

```java
InputStream input = socket.getInputStream();
byte[] buffer = new byte[8192];

int count = input.read(buffer); // Có thể chờ dữ liệu
```

Nếu client gửi dữ liệu chậm, thread thực hiện `read()` có thể phải chờ. Khi ghi response, `OutputStream.write()` cũng có thể bị chặn nếu phía nhận đọc chậm và bộ đệm mạng không còn chỗ trống.

Mô hình đơn giản thường được hình dung là một request được xử lý bởi một worker thread trong khoảng thời gian xử lý đồng bộ. Mô hình này dễ lập trình vì luồng điều khiển tuyến tính: đọc dữ liệu, xử lý, ghi kết quả. Tuy nhiên, thread vẫn bị chiếm dụng trong lúc chờ I/O.

### Non-blocking I/O

Với non-blocking I/O, thao tác đọc/ghi không giữ thread để chờ dữ liệu sẵn sàng. Một lần đọc có thể trả về ngay số byte hiện có, kể cả không có byte nào; một lần ghi có thể chỉ ghi được một phần dữ liệu. Chương trình tiếp tục khi nhận được thông báo rằng socket có thể đọc hoặc ghi.

Trong Java NIO, `SocketChannel` có thể được cấu hình non-blocking và đăng ký với `Selector`. Một thread có thể theo dõi sự kiện của nhiều channel thay vì dành một thread riêng để chờ từng socket.

```java
SocketChannel channel = SocketChannel.open();
channel.configureBlocking(false);

Selector selector = Selector.open();
channel.register(selector, SelectionKey.OP_READ);

while (true) {
    selector.select(); // Chờ sự kiện trên tập channel đã đăng ký

    Iterator<SelectionKey> keys = selector.selectedKeys().iterator();
    while (keys.hasNext()) {
        SelectionKey key = keys.next();
        keys.remove();

        if (key.isReadable()) {
            // Đọc phần dữ liệu hiện có; có thể phải đọc ở nhiều lượt.
        }
    }
}
```

Đoạn mã minh họa cơ chế Selector, không phải mã hoàn chỉnh để chạy một server. Một ứng dụng thực tế còn phải quản lý vòng đời channel, xử lý lỗi, hủy key, ghi dữ liệu từng phần và đóng tài nguyên.

### Phân biệt blocking, non-blocking và asynchronous I/O

Ba khái niệm thường được dùng gần nhau:

| Cách I/O | Hành vi của lời gọi | Cách tiếp tục |
|---|---|---|
| Blocking | Thread có thể chờ thao tác đọc/ghi | Cùng thread tiếp tục sau khi thao tác trả về |
| Non-blocking | Trả về ngay với số byte hiện có hoặc trạng thái chưa sẵn sàng | Kiểm tra readiness qua Selector hoặc API tương ứng |
| Asynchronous completion | Khởi tạo thao tác rồi trả quyền điều khiển; thao tác hoàn tất sau đó | Completion handler, callback hoặc Future được thông báo khi hoàn tất |

Non-blocking thường gắn với readiness: “channel đã có thể đọc/ghi”. Asynchronous completion thường gắn với completion: “thao tác đọc/ghi đã hoàn tất”. Cả hai đều cho phép tránh giữ một thread chỉ để chờ socket, nhưng mô hình API và cách tổ chức trạng thái khác nhau.

## 2. Tomcat sử dụng I/O ở tầng Connector như thế nào?

Tomcat chia việc nhận HTTP request và gọi Servlet thành các thành phần. Ở mức khái niệm, Connector quản lý kết nối mạng và phân tích giao thức HTTP; Container định tuyến request đến ứng dụng, Filter và Servlet.

Với NIO Connector, Tomcat sử dụng cơ chế non-blocking ở tầng socket. Acceptor nhận kết nối mới; Poller theo dõi sự kiện trên các socket; khi cần xử lý request, Tomcat phân phối công việc đến executor hoặc thread pool. Chi tiết nội bộ thay đổi theo phiên bản và loại Connector, nhưng mục tiêu là quản lý nhiều kết nối mạng mà không cần một thread chờ riêng cho mỗi kết nối trong toàn bộ thời gian sống của nó.

```mermaid
flowchart TB
    CLIENT["Client"]
    OS["OS kernel<br/>TCP socket"]
    ACCEPTOR["Tomcat Acceptor<br/>Nhận kết nối"]
    POLLER["NIO Poller / Selector<br/>Theo dõi sự kiện I/O"]
    EXECUTOR["Executor / Request threads"]
    HTTP["Coyote<br/>Phân tích HTTP"]
    CONTAINER["Catalina Container<br/>Engine → Host → Context → Wrapper"]
    FILTER["Filter chain"]
    SERVLET["Servlet"]
    CLIENT --> OS
    OS --> ACCEPTOR
    ACCEPTOR --> POLLER
    POLLER --> EXECUTOR
    EXECUTOR --> HTTP
    HTTP --> CONTAINER
    CONTAINER --> FILTER
    FILTER --> SERVLET
    SERVLET --> FILTER
    FILTER --> CONTAINER
    CONTAINER --> HTTP
    HTTP --> EXECUTOR
    EXECUTOR --> POLLER
    POLLER --> OS
    OS --> CLIENT
```

Tomcat có các lựa chọn Connector phổ biến như NIO và NIO2. NIO dựa trên cơ chế selector/readiness; NIO2 dựa trên API asynchronous channel của Java NIO2. Ví dụ khai báo Connector HTTP/1.1:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    maxConnections="10000"
    acceptCount="100"
    connectionTimeout="20000" />
```

Đây là cấu hình minh họa. Các giá trị cần được kiểm tra theo phiên bản Tomcat, giới hạn hệ điều hành và tải thực tế. Khi Connector dùng một Executor được khai báo riêng, cấu hình thread của Executor là nơi cần xem để hiểu giới hạn worker; không nên giả định mọi thuộc tính thread trên Connector vẫn có hiệu lực như khi dùng pool nội bộ.

Điểm quan trọng: NIO Connector không tự biến mã ứng dụng thành non-blocking. Sau khi Tomcat phân phối request cho Servlet, lời gọi blocking trong ứng dụng vẫn có thể giữ worker thread. Ví dụ, `request.getInputStream().read()` hoặc truy vấn JDBC đồng bộ có thể chờ dù socket ở tầng Connector được quản lý bằng NIO.

## 3. Xử lý Servlet đồng bộ và chi phí của blocking

Trong xử lý Servlet đồng bộ, Tomcat gọi phương thức như `doGet()` hoặc `doPost()` trên thread xử lý request. Thread tiếp tục giữ trách nhiệm cho request trong khi Servlet chạy Filter, gọi business service, đọc dữ liệu, chờ database và tạo response.

Ví dụ đọc request body theo cách đồng bộ:

```java
protected void doPost(
        HttpServletRequest request,
        HttpServletResponse response) throws IOException {

    ServletInputStream input = request.getInputStream();
    byte[] buffer = new byte[8192];

    int count;
    while ((count = input.read(buffer)) != -1) {
        // Xử lý phần dữ liệu vừa đọc.
    }

    response.setStatus(HttpServletResponse.SC_OK);
}
```

`read()` có thể chờ thêm dữ liệu từ client. Nếu client gửi body chậm hoặc giữ kết nối mở, request thread có thể bị giữ lâu hơn thời gian CPU thực sự cần để xử lý dữ liệu. Ghi response cho client chậm cũng có thể tạo ra thời gian chờ tương tự.

Một request synchronous có thể dành phần lớn thời gian ở trạng thái chờ:

- Chờ client gửi đủ request body.
- Chờ database trả kết quả.
- Chờ gọi HTTP đến dịch vụ khác.
- Chờ ghi response vì client đọc chậm.
- Chờ lock hoặc tài nguyên dùng chung trong ứng dụng.

Vì vậy, số thread đang bận không chỉ phản ánh công việc CPU. Một pool có thể cạn trong khi CPU còn thấp, bởi các worker đang chờ database, socket hoặc lock.

Mô hình đồng bộ vẫn phù hợp với nhiều ứng dụng: code dễ hiểu, thư viện JDBC và API truyền thống thường được thiết kế theo kiểu blocking, chi phí điều phối thấp khi tải vừa phải. Điều cần quan tâm là giới hạn thread, timeout và thời gian chờ của các dependency.

## 4. Servlet asynchronous với AsyncContext

Servlet asynchronous cho phép container kết thúc việc xử lý ban đầu trên request thread trong khi request vẫn còn hiệu lực. Ứng dụng có thể tiếp tục công việc ở một thread khác, hoặc chờ một sự kiện rồi hoàn tất response. API này được chuẩn hóa từ Servlet 3.0.

Để sử dụng, Servlet và các Filter liên quan phải cho phép async. Ví dụ:

```java
@WebServlet(urlPatterns = "/report", asyncSupported = true)
public class ReportServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        AsyncContext async = request.startAsync();
        async.setTimeout(30_000);

        applicationExecutor.execute(() -> {
            try {
                Report report = reportService.load();

                HttpServletResponse asyncResponse =
                    (HttpServletResponse) async.getResponse();

                asyncResponse.setContentType("text/plain;charset=UTF-8");
                asyncResponse.getWriter().write(report.toText());
            } catch (Exception error) {
                // Ghi log và thiết lập phản hồi lỗi nếu response còn có thể sửa.
            } finally {
                async.complete();
            }
        });
    }
}
```

`applicationExecutor` và `reportService` là thành phần do ứng dụng cấu hình. Ví dụ trên minh họa vòng đời, không phải một lớp hoàn chỉnh để đưa thẳng vào production: cần thiết kế xử lý lỗi, hủy tác vụ, client disconnect, trạng thái response và executor có giới hạn.

Các bước chính:

1. Servlet gọi `request.startAsync()` để bắt đầu chế độ asynchronous.
2. Ứng dụng lưu `AsyncContext` và đăng ký công việc hoặc callback cần thiết.
3. Phương thức Servlet kết thúc; container có thể trả request thread về pool trong khi request vẫn đang chờ hoàn tất.
4. Khi có kết quả, ứng dụng ghi response, gọi `complete()` hoặc dùng `dispatch()` để chuyển tiếp xử lý đến một đường dẫn khác.
5. Container hoàn tất response và kết thúc vòng đời asynchronous.

`AsyncContext` cũng hỗ trợ `addListener()` để theo dõi các sự kiện như hoàn tất, timeout, lỗi hoặc bắt đầu chu kỳ async mới. Cần đặt timeout phù hợp và bảo đảm mọi nhánh xử lý đều có chiến lược hoàn tất hoặc dispatch.

### Async Servlet không tự động biến công việc thành non-blocking

Nếu Servlet chuyển truy vấn JDBC blocking sang một worker thread riêng, request thread ban đầu được giải phóng, nhưng worker thread vẫn chờ database. Async Servlet có thể cải thiện khả năng giữ request thread của Tomcat, song tổng tài nguyên của ứng dụng vẫn bị tiêu thụ.

Ví dụ: nếu có 1.000 request cùng chờ database, việc chuyển cả 1.000 tác vụ sang một executor không giới hạn có thể tạo ra quá nhiều thread và làm database quá tải. Executor cần có số worker và hàng đợi hữu hạn; khi quá tải, ứng dụng phải có chính sách từ chối, trả lỗi có kiểm soát hoặc điều tiết request.

## 5. Non-blocking I/O trong Servlet API

Servlet 3.1 bổ sung API non-blocking I/O cho request và response body thông qua `ServletInputStream` và `ServletOutputStream`. API này cho phép ứng dụng đọc hoặc ghi dữ liệu khi container thông báo stream đã sẵn sàng.

Để dùng non-blocking I/O, request phải ở chế độ asynchronous. Ứng dụng gọi `startAsync()` trước khi đăng ký listener. Các phương thức `setReadListener()` và `setWriteListener()` đăng ký callback được container gọi khi có thể đọc hoặc ghi.

### Đọc request body bằng ReadListener

Một luồng xử lý điển hình:

```java
AsyncContext async = request.startAsync();
ServletInputStream input = request.getInputStream();

input.setReadListener(new ReadListener() {
    @Override
    public void onDataAvailable() throws IOException {
        byte[] buffer = new byte[8192];

        while (input.isReady() && !input.isFinished()) {
            int count = input.read(buffer);
            if (count < 0) {
                break;
            }

            // Chuyển phần dữ liệu vừa đọc sang parser/consumer.
            // Consumer phải có giới hạn bộ nhớ và xử lý phù hợp.
        }
    }

    @Override
    public void onAllDataRead() throws IOException {
        // Hoàn tất việc xử lý request body.
        async.complete();
    }

    @Override
    public void onError(Throwable error) {
        // Ghi nhận lỗi, giải phóng tài nguyên và kết thúc async.
        async.complete();
    }
});
```

Ý nghĩa các API:

- `isReady()` cho biết thao tác đọc hiện có thể tiếp tục mà không phải chờ dữ liệu.
- `isFinished()` cho biết toàn bộ request body đã được đọc.
- `onDataAvailable()` được gọi khi dữ liệu có thể đọc.
- `onAllDataRead()` được gọi khi dữ liệu của request body đã được đọc hết.
- `onError()` thông báo lỗi trong quá trình xử lý non-blocking.

Trong callback, chỉ đọc khi `isReady()` trả về `true`; tiếp tục đọc cho đến khi stream không còn sẵn sàng hoặc đã kết thúc. Không gọi vòng lặp chờ chủ động để đợi dữ liệu, vì cách đó biến callback thành một vòng busy-wait và làm lãng phí CPU.

### Ghi response bằng WriteListener

Khi ghi response non-blocking, ứng dụng phải kiểm tra khả năng ghi trước mỗi lần ghi. Socket có thể chỉ nhận được một phần dữ liệu tại một thời điểm.

```java
AsyncContext async = request.startAsync();
ServletOutputStream output = response.getOutputStream();

output.setWriteListener(new WriteListener() {
    @Override
    public void onWritePossible() throws IOException {
        while (output.isReady() && hasRemaining()) {
            byte[] chunk = nextChunk();
            output.write(chunk);
        }

        if (!hasRemaining()) {
            async.complete();
        }
    }

    @Override
    public void onError(Throwable error) {
        // Ghi log, giải phóng buffer và kết thúc async.
        async.complete();
    }
});
```

`hasRemaining()` và `nextChunk()` là logic quản lý dữ liệu của ứng dụng. Khi `isReady()` trả về `false`, callback kết thúc và container sẽ gọi lại `onWritePossible()` khi có thể ghi tiếp. Không giữ một thread trong vòng lặp để chờ socket trống.

Với response lớn, hãy tạo và gửi từng chunk có kích thước giới hạn. Không cần giữ toàn bộ response trong heap nếu dữ liệu có thể được sinh dần hoặc đọc từ nguồn theo từng phần.

## 6. Phân biệt ba cơ chế thường bị nhầm lẫn

Các khái niệm sau giải quyết những vấn đề khác nhau:

| Cơ chế | Phạm vi | Mục tiêu | Ví dụ |
|---|---|---|---|
| NIO/NIO2 Connector | Tầng mạng của Tomcat | Quản lý nhiều kết nối socket hiệu quả | Poller, Selector, asynchronous channel |
| Servlet Async (`AsyncContext`) | Vòng đời request | Không giữ request thread trong suốt thời gian chờ công việc | Chờ dịch vụ ngoài rồi hoàn tất response |
| Servlet non-blocking I/O | Đọc/ghi body của request và response | Xử lý stream theo sự kiện readiness | `ReadListener`, `WriteListener` |

Có thể dùng AsyncContext mà vẫn gọi API blocking trên worker thread. Có thể dùng NIO Connector nhưng Servlet vẫn xử lý đồng bộ. Có thể kết hợp AsyncContext với ReadListener/WriteListener để xử lý luồng dữ liệu lớn mà không giữ request thread chỉ để chờ socket.

Không nên dùng từ “async” để kết luận toàn bộ đường đi đã non-blocking. Hãy xác định chính xác phần nào đang chờ: socket, Servlet body, database, HTTP client, lock hay CPU.

## 7. Vòng đời, thread safety và xử lý lỗi

Asynchronous processing kéo dài vòng đời request qua nhiều callback và có thể chạy trên các thread khác nhau. Ứng dụng phải quản lý trạng thái và tài nguyên cẩn thận.

### Các điều kiện cần kiểm tra

- Servlet và các Filter trong chuỗi phải hỗ trợ async. Nếu một thành phần không hỗ trợ, `startAsync()` có thể thất bại.
- Bắt đầu async trước khi response đã commit và trước khi kết thúc vòng đời request đồng bộ.
- Chỉ đăng ký listener theo đúng hợp đồng API; không đăng ký lại cùng listener cho một stream.
- Thiết lập timeout và xử lý timeout rõ ràng.
- Theo dõi `onComplete`, `onTimeout`, `onError` và `onStartAsync` bằng `AsyncListener` khi cần quản lý tài nguyên.
- Không sử dụng request/response sau khi async đã hoàn tất.
- Đóng stream, giải phóng buffer, hủy tác vụ còn chạy và giải phóng tài nguyên khi client ngắt kết nối.
- Bảo vệ dữ liệu chia sẻ giữa callback và worker thread bằng thiết kế thread-safe.

`AsyncContext.complete()` kết thúc xử lý asynchronous. `dispatch()` chuyển việc xử lý trở lại cơ chế dispatch của container. Cần chọn đúng một đường kết thúc theo trạng thái request và thiết kế để tránh hai nhánh callback cùng ghi response hoặc cùng hoàn tất một request.

### Timeout ở các lớp khác nhau

Một request có thể chịu nhiều timeout độc lập:

| Timeout | Kiểm soát điều gì |
|---|---|
| Connector / socket timeout | Thời gian chờ ở tầng kết nối hoặc đọc dữ liệu mạng theo cấu hình |
| AsyncContext timeout | Thời gian cho phép vòng đời Servlet async tiếp tục |
| Database query timeout | Thời gian chờ truy vấn database |
| HTTP client timeout | Thời gian chờ khi gọi dịch vụ bên ngoài |
| Reverse proxy timeout | Thời gian proxy chờ upstream response |

Nếu chỉ đặt AsyncContext timeout mà không hủy truy vấn database hoặc HTTP call đang chạy, công việc nền có thể tiếp tục tiêu thụ tài nguyên sau khi client đã nhận timeout. Nên truyền tín hiệu hủy khi có thể và đặt timeout cho từng dependency.

## 8. Backpressure và quản lý bộ nhớ

Non-blocking I/O không có nghĩa là dữ liệu luôn được xử lý nhanh hơn tốc độ dữ liệu đến. Client có thể gửi dữ liệu nhanh hơn khả năng parser xử lý; server có thể tạo response nhanh hơn tốc độ client nhận. Nếu ứng dụng tiếp tục tích lũy dữ liệu vào hàng đợi không giới hạn, heap sẽ tăng và cuối cùng có thể xảy ra OutOfMemoryError.

Backpressure là cách hệ thống điều tiết tốc độ producer theo khả năng tiêu thụ của consumer.

Ví dụ khi ghi response:

1. Ứng dụng lấy chunk kế tiếp từ nguồn dữ liệu.
2. Nếu `output.isReady()` là `true`, ghi phần dữ liệu có thể ghi.
3. Nếu stream không còn sẵn sàng, dừng callback và chờ container gọi lại.
4. Khi ghi hết dữ liệu, hoàn tất async và giải phóng buffer.

Với request body, ứng dụng chỉ đọc khi stream sẵn sàng và chuyển dữ liệu sang parser có giới hạn. Không nên gom toàn bộ body không giới hạn vào `byte[]`, `ByteArrayOutputStream` hoặc hàng đợi trong bộ nhớ.

Các nguyên tắc quan trọng:

- Giới hạn kích thước request body và response buffer.
- Dùng executor có số worker và queue hữu hạn.
- Định nghĩa chính sách khi queue đầy: từ chối có kiểm soát, trả mã lỗi phù hợp hoặc điều tiết đầu vào.
- Không giữ tham chiếu tới buffer lớn lâu hơn cần thiết.
- Giới hạn số request async đồng thời và số tác vụ phụ thuộc.
- Theo dõi tốc độ dữ liệu đến, tốc độ xử lý và độ dài queue.

## 9. Đo lường và chẩn đoán hiệu năng

Khi so sánh blocking và non-blocking, cần đo cả tầng mạng lẫn tầng ứng dụng. Chỉ đo số kết nối tối đa hoặc CPU không đủ để kết luận kiến trúc nào phù hợp.

Những chỉ số nên theo dõi:

| Nhóm | Chỉ số |
|---|---|
| Connector | Số kết nối hiện tại, connection limit, lỗi accept, trạng thái socket |
| Thread pool | Thread đang bận/nhàn rỗi, queue size, task bị từ chối |
| Servlet | Request count, latency p50/p95/p99, error rate, thời gian xử lý |
| Async | Số request async đang hoạt động, timeout, lỗi và thời gian hoàn tất |
| I/O | Byte đọc/ghi, client chậm, thời gian chờ socket, số lần callback |
| JVM | Heap, GC pause, allocation rate, thread count, CPU |
| Dependency | Database pool, query latency, HTTP client pool và timeout |
| OS | CPU, RSS, file descriptor, socket, network throughput và I/O |

Một số cách khoanh vùng:

- Nếu số kết nối cao nhưng số worker thread thấp, hãy kiểm tra Connector và số request thực sự đang được xử lý.
- Nếu worker thread bận nhiều nhưng CPU thấp, lấy thread dump để tìm thread đang chờ database, socket hoặc lock.
- Nếu queue của executor tăng liên tục, kiểm tra tốc độ tạo tác vụ, thời gian xử lý và giới hạn dependency.
- Nếu response chậm với client có băng thông thấp, kiểm tra thời gian ghi socket và cách ứng dụng xử lý backpressure.
- Nếu heap tăng khi bật non-blocking, kiểm tra buffer, queue và callback có giữ dữ liệu sau khi request kết thúc không.

Thực hiện load test với các nhóm tình huống khác nhau: client gửi request body nhanh/chậm, client nhận response nhanh/chậm, dependency phản hồi nhanh/chậm và tải đồng thời tăng dần. So sánh cùng một workload, cùng giới hạn CPU/RAM, cùng dữ liệu và cùng timeout. Theo dõi cả throughput, latency, error rate và mức tiêu thụ tài nguyên.

## 10. Chọn mô hình phù hợp cho ứng dụng Tomcat

Blocking I/O và xử lý Servlet đồng bộ có lợi thế là dễ đọc, dễ debug và tương thích với nhiều thư viện Java truyền thống. Đây là lựa chọn hợp lý khi thời gian xử lý ngắn, tải nằm trong giới hạn thread pool và các dependency có timeout rõ ràng.

Servlet Async phù hợp khi request cần chờ một sự kiện hoặc công việc bên ngoài trong thời gian dài và muốn giải phóng request thread của Tomcat. Cần có executor được giới hạn, quản lý timeout và cơ chế hủy tác vụ.

Servlet non-blocking I/O phù hợp với trường hợp cần đọc/ghi stream lớn, client có tốc độ khác nhau hoặc có nhiều kết nối cần duy trì trong lúc chờ dữ liệu. Mô hình này yêu cầu code theo callback/state machine, xử lý partial read/write và backpressure cẩn thận.

| Tình huống | Hướng tiếp cận thường phù hợp |
|---|---|
| API CRUD thông thường, thời gian xử lý ngắn | Servlet synchronous với blocking API và timeout hợp lý |
| Request chờ tác vụ ngoài lâu | AsyncContext kết hợp executor có giới hạn |
| Upload/download stream lớn | Servlet non-blocking I/O hoặc streaming phù hợp với API |
| Nhiều client chậm giữ kết nối | NIO Connector, timeout và giới hạn kết nối; cân nhắc non-blocking Servlet I/O |
| Tác vụ CPU nặng | Worker pool được giới hạn và kiểm soát tải; non-blocking socket không làm giảm chi phí CPU |
| Database là nút thắt | Tối ưu query, connection pool và timeout trước khi tăng thread |

Trước khi thay đổi cấu hình hoặc chuyển Servlet sang asynchronous, hãy xác định nút thắt thực tế bằng metrics và thread dump. NIO Connector giúp Tomcat quản lý kết nối mạng hiệu quả; AsyncContext giúp quản lý vòng đời request; ReadListener và WriteListener giúp xử lý body theo readiness. Chọn đúng cơ chế cho đúng tầng sẽ giúp ứng dụng sử dụng thread, bộ nhớ và kết nối ổn định hơn khi tải tăng.
