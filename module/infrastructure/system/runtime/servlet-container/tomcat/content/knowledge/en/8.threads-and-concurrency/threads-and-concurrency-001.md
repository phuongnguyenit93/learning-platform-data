# Mô hình luồng từ tiếp nhận kết nối đến thực thi Servlet

Khi một trình duyệt gửi request tới Apache Tomcat, request đi qua nhiều bước: hệ điều hành nhận kết nối TCP, Connector tiếp nhận socket, cơ chế I/O theo dõi dữ liệu, Tomcat phân tích HTTP, rồi một luồng thực thi chạy qua pipeline của Catalina để gọi Filter và Servlet. Sau khi ứng dụng tạo response, Tomcat ghi dữ liệu trở lại socket.

Để vận hành đúng, cần phân biệt **kết nối**, **request**, **tác vụ xử lý** và **thread**. Một kết nối có thể mang nhiều request; một request có thể phát sinh nhiều tác vụ; thread chỉ là tài nguyên thực thi được dùng để chạy các tác vụ đó. Nhầm lẫn các khái niệm này thường dẫn tới việc tăng `maxThreads` sai cách, đánh giá sai số lượng request đồng thời hoặc tạo ra lỗi tranh chấp dữ liệu trong Servlet.

## 1. Bốn khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ trong Tomcat |
|---|---|---|
| Connection | Kênh giao tiếp giữa client và server, thường là TCP socket | Trình duyệt giữ một kết nối HTTP keep-alive tới cổng 8080 |
| HTTP request | Một thông điệp yêu cầu server thực hiện thao tác | `GET /products` hoặc `POST /orders` |
| Task | Một đơn vị công việc cần được thực thi | Phân tích socket, gọi Servlet, gửi email nền |
| Thread | Luồng thực thi chạy task | Một worker thread xử lý request trong Tomcat Executor |

Một kết nối TCP có thể tồn tại lâu hơn một request. Với HTTP/1.1 keep-alive, client gửi request, nhận response rồi giữ socket mở để gửi request tiếp theo. Khi socket đang chờ dữ liệu, không nhất thiết có worker thread bị giữ riêng cho nó.

Một request cũng không nhất thiết tương ứng với một thread cố định trong suốt vòng đời. Trong xử lý đồng bộ, thread phục vụ request thường chạy qua các bước xử lý ứng dụng cho tới khi response hoàn tất. Trong xử lý bất đồng bộ, thread ban đầu có thể được trả về pool trước khi công việc nghiệp vụ hoàn tất.

## 2. Bức tranh tổng thể: từ socket đến Servlet

Với HTTP Connector dùng NIO, có thể mô hình hóa luồng xử lý như sau:

```mermaid
sequenceDiagram
    participant Client
    participant OS as TCP / OS
    participant Acceptor
    participant Poller
    participant Executor as Worker Executor
    participant Coyote
    participant Catalina
    participant App as Filter / Servlet

    Client->>OS: Mở kết nối TCP
    OS->>Acceptor: Kết nối đến cổng lắng nghe
    Acceptor->>Poller: Đăng ký socket/channel
    Poller->>Poller: Theo dõi sự kiện đọc/ghi
    Client->>OS: Gửi HTTP request
    Poller->>Executor: Giao tác vụ xử lý socket
    Executor->>Coyote: Đọc và phân tích HTTP
    Coyote->>Catalina: Chuyển request qua Adapter
    Catalina->>App: Chạy pipeline, Filter và Servlet
    App-->>Catalina: Tạo kết quả response
    Catalina-->>Coyote: Hoàn tất xử lý request
    Coyote-->>Executor: Ghi response ra socket
    Executor-->>Client: Response được gửi
    Note over Client,OS: Socket có thể tiếp tục mở cho request kế tiếp
```

Sơ đồ thể hiện các vai trò chính, không phải cam kết rằng mọi phiên bản Tomcat luôn tạo đúng một task hoặc một lần chuyển thread ở từng mũi tên. Chi tiết dispatch phụ thuộc Connector, giao thức, trạng thái socket, Executor và phiên bản Tomcat.

## 3. Acceptor: nhận kết nối mới

Acceptor là thành phần chờ kết nối mới trên server socket. Khi client thực hiện TCP handshake và kết nối tới port của Connector, Acceptor nhận socket mới rồi chuyển socket vào cơ chế xử lý tiếp theo.

Một số điểm cần hiểu:

- Acceptor làm việc ở tầng kết nối mạng, chưa thực hiện logic nghiệp vụ của Servlet.
- Một Connector có thể dùng một hoặc nhiều Acceptor tùy cấu hình và implementation.
- Khi giới hạn kết nối đạt ngưỡng, khả năng tiếp nhận kết nối mới có thể bị điều tiết.
- Acceptor không phải worker thread chuyên xử lý request nghiệp vụ.

Nếu Acceptor không thể nhận kết nối hoặc backlog đầy, client có thể gặp lỗi kết nối, timeout hoặc bị từ chối trước khi request đến được Servlet. Khi đó, tăng số thread xử lý Servlet chưa chắc giải quyết được vấn đề.

## 4. Poller và cơ chế theo dõi socket của NIO

Với NIO Connector, Tomcat dùng Java NIO để theo dõi trạng thái sẵn sàng đọc/ghi của nhiều socket. Poller quản lý các channel đã đăng ký với Selector. Khi socket có dữ liệu hoặc có thể ghi, Poller phát hiện sự kiện và lên lịch công việc xử lý tương ứng.

Điểm quan trọng là nhiều kết nối có thể được theo dõi mà không cần giữ một thread blocking riêng cho từng kết nối đang chờ. Đây là một lý do NIO phù hợp với workload có nhiều kết nối đồng thời, đặc biệt khi phần lớn kết nối đang chờ client gửi dữ liệu.

Poller không chạy Servlet. Nó theo dõi sự kiện I/O và phối hợp với endpoint để đưa socket vào bước xử lý. Worker thread mới thực hiện phần công việc cần chạy trên luồng thực thi.

NIO2 sử dụng API Asynchronous I/O của Java và có cách tổ chức callback/sự kiện khác. Dù dùng NIO hay NIO2, ứng dụng Servlet blocking vẫn có thể chiếm worker thread trong thời gian xử lý. Chọn NIO2 không tự biến mã ứng dụng thành non-blocking.

## 5. Executor và worker thread

Sau khi có sự kiện cần xử lý, Tomcat tạo hoặc phân phối task tới nhóm thread thực thi. Nếu Connector sử dụng thread pool nội bộ, các thuộc tính như `maxThreads` và `minSpareThreads` có vai trò điều khiển pool. Nếu Connector được gắn với một Executor dùng chung, cần xem cấu hình pool ở Executor đó.

Một worker thread có thể xử lý nhiều request ở các thời điểm khác nhau. Sau khi hoàn thành công việc, thread thường quay lại pool để được tái sử dụng, thay vì tạo một thread mới cho mỗi request.

Ví dụ cấu hình Connector dùng pool nội bộ:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    minSpareThreads="10"
    maxConnections="10000"
    acceptCount="100" />
```

Các giá trị trên chỉ minh họa. Không nên sao chép nguyên vào production mà chưa đo tải và kiểm tra giới hạn CPU, RAM, database, downstream service và file descriptor.

### Dùng Executor chung

Có thể khai báo một Executor trong Service rồi gắn Connector vào Executor đó:

```xml
<Service name="Catalina">
    <Executor
        name="tomcatWorkerPool"
        namePrefix="tomcat-worker-"
        maxThreads="200"
        minSpareThreads="20" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="tomcatWorkerPool"
        maxConnections="10000"
        acceptCount="100" />

    <Engine name="Catalina" defaultHost="localhost">
        <!-- Host và ứng dụng -->
    </Engine>
</Service>
```

Executor dùng chung có thể phục vụ nhiều Connector trong cùng Service. Khi đó, các Connector chia sẻ năng lực thực thi của pool. Nếu một Connector nhận nhiều tác vụ chậm, nó có thể làm giảm số worker còn lại cho Connector khác.

Cần quản lý tổng tải của tất cả Connector cùng dùng pool. Đừng giả định mỗi Connector có riêng số thread bằng `maxThreads` khi chúng đang dùng chung Executor.

## 6. Coyote và Catalina: phân tích HTTP rồi định tuyến request

Tomcat có thể được nhìn qua hai lớp chính:

- **Coyote** xử lý giao thức kết nối, bao gồm HTTP parsing, request/response và trao đổi dữ liệu với Connector.
- **Catalina** là servlet container, quản lý Engine, Host, Context, Wrapper và pipeline xử lý request.

Sau khi Coyote phân tích HTTP request, `CoyoteAdapter` chuyển thông tin vào mô hình request/response của Catalina. Catalina chạy các Valve trong pipeline, chọn Host và Context, sau đó gọi Filter chain và Servlet tương ứng.

Một request thường đi qua các bước:

1. Connector nhận dữ liệu và tạo cấu trúc HTTP request.
2. Coyote phân tích request line, header và body theo giao thức.
3. Adapter chuyển request vào Catalina.
4. Engine/Mapper xác định Host và Context.
5. Pipeline của Engine, Host và Context chạy các Valve liên quan.
6. Application filter chain chạy các Filter đã mapping.
7. Wrapper chọn Servlet phù hợp và gọi phương thức xử lý như `service`, `doGet` hoặc `doPost`.
8. Ứng dụng tạo response; container ghi response về client.

Các bước này có thể bao gồm dispatch bổ sung khi dùng async, forward, include hoặc error handling. Một số thao tác không nhất thiết chạy trên cùng một thread ban đầu.

## 7. Servlet được gọi đồng thời như thế nào?

Trong cách triển khai Servlet thông thường, container quản lý một instance Servlet theo khai báo và có thể gọi Servlet đó từ nhiều request đồng thời. Vì vậy, không được giả định mỗi request có một object Servlet riêng.

Ví dụ không an toàn:

```java
public class SearchServlet extends HttpServlet {
    private String currentKeyword;

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        currentKeyword = request.getParameter("q");
        response.getWriter().write(search(currentKeyword));
    }
}
```

Hai request đồng thời có thể ghi đè `currentKeyword`, làm request này trả kết quả của request khác.

Cách an toàn hơn là giữ dữ liệu riêng của request trong biến cục bộ:

```java
public class SearchServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        String keyword = request.getParameter("q");
        String result = search(keyword);
        response.getWriter().write(result);
    }
}
```

Biến cục bộ nằm trong stack frame của lần gọi phương thức và không bị request khác ghi đè. Tuy nhiên, object mà biến đó tham chiếu tới vẫn có thể là object dùng chung. Nếu nhiều request cùng sửa một cache, collection hoặc service singleton, vẫn cần cơ chế đồng bộ hoặc thiết kế dữ liệu an toàn luồng.

Một số nguyên tắc:

- Tránh lưu dữ liệu request/user vào field mutable của Servlet.
- Dùng biến cục bộ cho dữ liệu chỉ thuộc một lần gọi.
- Thiết kế service singleton và cache có thread safety.
- Dùng transaction và cơ chế khóa phù hợp khi cập nhật dữ liệu chung.
- Không giữ lock trong khi chờ I/O mạng hoặc database nếu có thể tránh.
- Nếu dùng `ThreadLocal`, luôn dọn dữ liệu trong `finally` để tránh rò rỉ trạng thái khi thread được tái sử dụng.

## 8. Xử lý đồng bộ: worker thread chờ đến khi request hoàn tất

Trong xử lý đồng bộ, worker thread thực hiện logic Servlet và thường bị giữ trong suốt thời gian xử lý request. Nếu Servlet gọi database hoặc dịch vụ HTTP bên ngoài theo kiểu blocking, thread đó tiếp tục bị chiếm dụng trong khi chờ kết quả.

Ví dụ:

```java
protected void doGet(HttpServletRequest request,
                     HttpServletResponse response)
        throws IOException {
    Order order = orderService.loadOrder(
        request.getParameter("id")); // Có thể blocking

    response.setContentType("application/json");
    response.getWriter().write(toJson(order));
}
```

Nếu database mất 2 giây để trả kết quả, worker thread vẫn bị chiếm trong khoảng chờ đó. Khi có nhiều request cùng chờ database, số worker bận có thể tăng nhanh dù CPU chưa sử dụng hết.

Đây là lý do cần quan sát cả thread pool lẫn database pool và thời gian phản hồi của dịch vụ phụ thuộc. Tăng thread chỉ làm tăng số request có thể chờ đồng thời; nó không tự làm database xử lý nhanh hơn.

## 9. Xử lý bất đồng bộ với AsyncContext

Servlet API hỗ trợ async processing để giải phóng thread phục vụ request ban đầu trong lúc một công việc khác đang chờ hoàn tất. Servlet có thể gọi `request.startAsync()`, trả quyền điều khiển về container và hoàn tất response sau đó thông qua `AsyncContext`.

Ví dụ khái niệm:

```java
@WebServlet(urlPatterns = "/reports", asyncSupported = true)
public class ReportServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) {
        AsyncContext async = request.startAsync();
        async.setTimeout(30000);

        reportService.loadAsync(result -> {
            try {
                HttpServletResponse asyncResponse =
                    (HttpServletResponse) async.getResponse();
                asyncResponse.setContentType("application/json");
                asyncResponse.getWriter().write(result.toJson());
            } catch (IOException ex) {
                // Ghi log và xử lý lỗi theo chính sách ứng dụng.
            } finally {
                async.complete();
            }
        });
    }
}
```

Ví dụ này minh họa vòng đời async; callback cần được chạy bởi executor phù hợp và ứng dụng phải quản lý lỗi, timeout, hủy tác vụ và việc hoàn tất response an toàn. Trong ứng dụng thực tế, cần bảo đảm response chỉ được ghi theo một luồng điều khiển tại một thời điểm và không gọi `complete()` nhiều lần.

Các điểm cần lưu ý:

- Các Filter trong chuỗi phải hỗ trợ async nếu request cần đi qua async processing.
- Timeout của AsyncContext cần được xử lý; không để request treo vô hạn.
- Nếu dùng Executor riêng của ứng dụng, cần giới hạn queue và thread, xử lý từ chối task và dừng pool đúng vòng đời.
- AsyncContext không tự làm một API blocking trở thành non-blocking.
- Nếu callback chờ database hoặc HTTP client blocking, thread của executor chạy callback vẫn bị chiếm dụng.
- Khi dùng async dispatch, container có thể đưa request quay lại pipeline để tiếp tục xử lý.

## 10. Non-blocking I/O trong Servlet

Servlet 3.1 bổ sung API non-blocking I/O cho request và response thông qua `ReadListener` và `WriteListener`. Cơ chế này hữu ích khi xử lý body lớn hoặc streaming mà không muốn giữ một thread blocking trong suốt thời gian chờ socket.

Đối với response, ứng dụng có thể đăng ký `WriteListener` và chỉ ghi khi `ServletOutputStream.isReady()` trả về true. Khi buffer có thể nhận thêm dữ liệu, container gọi callback `onWritePossible()`.

Ví dụ khái niệm:

```java
ServletOutputStream output = response.getOutputStream();

output.setWriteListener(new WriteListener() {
    @Override
    public void onWritePossible() throws IOException {
        while (output.isReady() && hasMoreData()) {
            output.write(nextChunk());
        }
    }

    @Override
    public void onError(Throwable error) {
        // Ghi log và kết thúc luồng dữ liệu phù hợp.
    }
});
```

Đoạn code trên chỉ mô tả nguyên tắc. Một implementation thực tế cần quản lý trạng thái stream, nguồn dữ liệu, đóng tài nguyên, lỗi và việc hoàn tất async lifecycle. Không gọi write khi stream chưa sẵn sàng; không dùng callback như nơi thực hiện công việc blocking kéo dài.

Non-blocking I/O cần thiết kế theo trạng thái và callback. Nếu ứng dụng chỉ có một vài endpoint đơn giản, async/non-blocking có thể làm tăng độ phức tạp mà không đem lại lợi ích rõ ràng.

## 11. HTTP/2 và quan hệ giữa connection, stream, request

HTTP/2 cho phép nhiều stream cùng tồn tại trên một kết nối TCP. Mỗi stream mang một trao đổi request/response riêng. Frame của nhiều stream có thể được xen kẽ trên cùng kết nối.

Do đó:

- Một TCP connection HTTP/2 có thể mang nhiều request đang hoạt động.
- Không thể suy ra số request đồng thời chỉ từ số socket đang mở.
- Các stream có thể được xử lý độc lập ở tầng giao thức, nhưng vẫn chia sẻ tài nguyên như connection, CPU, thread pool và downstream.
- Giới hạn stream đồng thời của HTTP/2 khác với giới hạn connection của Connector.

HTTP/2 không có nghĩa một thread duy nhất xử lý tất cả stream. Tomcat phân phối công việc theo cơ chế Connector và Executor của phiên bản đang dùng. Hãy quan sát số request, stream, thread và latency ở đúng lớp thay vì chỉ đếm kết nối TCP.

## 12. Các giới hạn và hàng đợi không có cùng ý nghĩa

Một số thuộc tính dễ bị nhầm lẫn:

| Thuộc tính | Giới hạn điều gì? | Không có nghĩa là |
|---|---|---|
| `maxConnections` | Số kết nối đồng thời endpoint quản lý | Số request mỗi giây |
| `maxThreads` | Số worker thread tối đa trong pool nội bộ của Connector | Số socket tối đa |
| Executor `maxThreads` | Số thread tối đa của pool dùng chung | Mỗi Connector có pool riêng |
| `acceptCount` | Hàng đợi kết nối đến khi endpoint chưa thể nhận thêm | Hàng đợi business task trong ứng dụng |
| HTTP/2 max concurrent streams | Số stream đồng thời trên một kết nối theo giới hạn cấu hình | Số worker thread |
| Database pool max active | Số kết nối database hoạt động tối đa | Số request Tomcat có thể nhận |

Khi thread pool bận hết, task mới có thể phải chờ hoặc bị từ chối tùy endpoint, Executor, queue và cấu hình. Khi hàng đợi tăng liên tục, latency tăng và hệ thống có thể rơi vào tình trạng quá tải dây chuyền.

Cần phân biệt hàng đợi kết nối ở tầng endpoint với hàng đợi tác vụ của Executor và hàng đợi riêng do ứng dụng tạo ra. Mỗi hàng đợi có giới hạn, timeout và chính sách từ chối khác nhau.

## 13. Sizing thread pool theo workload

Không có một giá trị `maxThreads` tối ưu cho mọi ứng dụng. Việc sizing cần dựa vào thời gian CPU, thời gian chờ I/O, database pool, downstream concurrency và giới hạn tài nguyên máy chủ.

Một cách ước lượng sơ bộ số request trung bình trong hệ thống là định luật Little: L = λ × W.



Trong đó:

- `L`: số request trung bình đang ở trong hệ thống.
- `λ`: tốc độ request hoàn tất trung bình (request/giây).
- `W`: thời gian trung bình từ lúc request đi vào hệ thống đến khi hoàn tất, tính bằng giây.

Ví dụ, hệ thống xử lý 120 request/giây với thời gian trung bình trong hệ thống là 0,25 giây thì số request trung bình đang trong hệ thống xấp xỉ: L = 120 × 0,25 = 30.



Đây chỉ là ước lượng theo trạng thái trung bình. Peak load, latency tail, request mix, thời gian chờ database và burst traffic có thể làm số lượng đồng thời cao hơn nhiều.

Khi sizing:

- Với workload CPU-bound, quá nhiều worker có thể gây context switching và tranh chấp CPU.
- Với workload blocking I/O, số worker cần tính đến thời gian chờ, nhưng không thể tăng vô hạn.
- Với workload database-bound, giới hạn pool database và năng lực database thường quyết định concurrency hữu ích.
- Với nhiều Tomcat instance, cần tính tổng thread và tổng kết nối database trên toàn cụm.
- Cần đặt timeout và giới hạn queue để hệ thống có thể từ chối sớm thay vì giữ request chờ quá lâu.

## 14. Theo dõi thread pool và tình trạng nghẽn

Khi điều tra chậm hoặc timeout, cần theo dõi các chỉ số:

| Chỉ số | Ý nghĩa | Dấu hiệu cần chú ý |
|---|---|---|
| Current thread count | Số thread hiện có trong pool | Tăng liên tục hoặc gần max |
| Current threads busy | Số thread đang bận | Gần bằng max trong thời gian dài |
| Max threads | Giới hạn thread pool | Pool chạm trần thường xuyên |
| Connection count | Số kết nối đang mở | Cao nhưng ít request hoặc socket tồn tại lâu |
| Request count | Tổng số request đã xử lý | Tăng chậm trong khi traffic đầu vào cao |
| Processing time | Thời gian xử lý tích lũy/trung bình tùy metric | Tăng nhanh, cần phân rã theo endpoint |
| Queue depth | Số tác vụ đang chờ | Tăng liên tục |
| Rejected tasks | Tác vụ bị từ chối | Có dấu hiệu quá tải hoặc queue/pool cạn |
| Database active/wait | Số kết nối đang dùng và thời gian chờ | Pool database bão hòa |

Tomcat có thể cung cấp số liệu qua JMX, ví dụ MBean của `ThreadPool` và `GlobalRequestProcessor`. Tên ObjectName và thuộc tính cụ thể phụ thuộc connector, phiên bản và cấu hình. Hãy xác minh qua JConsole, VisualVM hoặc hệ thống metrics/JMX exporter thay vì giả định mọi bản Tomcat có cùng schema.

Khi thread busy cao, lấy thread dump để xem thread đang làm gì. Các dấu hiệu thường gặp:

- Nhiều thread cùng chờ JDBC connection.
- Nhiều thread chờ HTTP client hoặc socket đọc dữ liệu.
- Nhiều thread bị block trên cùng monitor/lock.
- Nhiều thread thực hiện tính toán CPU-bound.
- Thread pool ứng dụng nền sử dụng hết thread và queue tăng.

Một thread dump tại một thời điểm chỉ là ảnh chụp. Nên lấy nhiều dump cách nhau một khoảng ngắn để xem thread có tiến triển hay bị kẹt lâu. Khi phân tích, đối chiếu stack trace với request log, database metrics và downstream latency.

## 15. Các lỗi concurrency phổ biến trong ứng dụng Servlet

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| Request đọc nhầm dữ liệu của nhau | Dùng field mutable trong Servlet hoặc singleton | Dùng biến cục bộ, immutable object hoặc đồng bộ dữ liệu dùng chung |
| Thread pool cạn | Request blocking lâu, downstream chậm hoặc thread leak | Tìm stack trace, đặt timeout và tối ưu I/O |
| Database pool cạn | Request giữ connection lâu hoặc pool quá nhỏ | Rút ngắn transaction, đóng connection đúng cách, sizing pool |
| Deadlock | Các thread giữ lock theo thứ tự khác nhau | Giảm vùng khóa, thống nhất thứ tự lock, phân tích thread dump |
| Queue tăng vô hạn | Tác vụ đến nhanh hơn tốc độ xử lý | Giới hạn queue, backpressure và chính sách từ chối |
| Rò rỉ ThreadLocal | Không xóa dữ liệu khi thread được tái sử dụng | Dùng try/finally và gọi remove |
| Async request không hoàn tất | Quên complete, timeout không xử lý hoặc callback lỗi | Quản lý lifecycle và AsyncListener |
| Response bị ghi đồng thời | Nhiều callback cùng thao tác response | Chỉ định một luồng điều khiển response và đồng bộ trạng thái |

Không dùng `synchronized` quanh toàn bộ phương thức Servlet chỉ để tránh race condition. Cách này có thể tuần tự hóa mọi request trên cùng instance và làm giảm thông lượng nghiêm trọng. Hãy xác định dữ liệu nào thật sự dùng chung rồi áp dụng cơ chế đồng bộ đúng phạm vi.

## 16. Quy trình chẩn đoán từ request đến thread

Khi request chậm hoặc bị timeout, có thể điều tra theo thứ tự:

1. **Kết nối:** client có kết nối được tới đúng IP/port không? Có lỗi reset, timeout hoặc TLS handshake không?
2. **Connector:** số connection có chạm `maxConnections` không? Acceptor/Poller có hoạt động không?
3. **Executor:** thread busy có gần max không? Có task queue tăng hoặc bị từ chối không?
4. **HTTP parsing:** request có header/body quá lớn, client gửi chậm hoặc giữ kết nối lâu không?
5. **Catalina pipeline:** Valve, Filter hoặc authentication có làm request chậm không?
6. **Servlet:** endpoint nào chiếm thời gian? Có lock, vòng lặp CPU hoặc xử lý đồng bộ dài không?
7. **Dependency:** database, HTTP service, message broker hay filesystem có chậm không?
8. **Response:** response có bị backpressure do client đọc chậm hoặc payload lớn không?

Kết hợp access log có thời gian xử lý, application tracing, JMX metrics, thread dump và metrics của dependency để khoanh vùng. Một request có thể mất thời gian ở nhiều lớp; chỉ nhìn tổng latency không cho biết thread bị giữ ở đâu.

## 17. Checklist vận hành thread và concurrency

Trước khi đưa ứng dụng vào production, hãy kiểm tra:

- [ ] Đã xác định Connector dùng NIO hay NIO2 và phiên bản Tomcat tương ứng.
- [ ] Đã xác định Connector dùng pool nội bộ hay Executor chung.
- [ ] Đã sizing thread pool theo workload và giới hạn downstream.
- [ ] Đã đặt giới hạn connection, queue và timeout.
- [ ] Servlet không lưu trạng thái request vào field mutable dùng chung.
- [ ] Các service singleton, cache và collection dùng chung có thread safety.
- [ ] Database connection được đóng đúng cách và transaction không kéo dài.
- [ ] AsyncContext có timeout, xử lý lỗi và hoàn tất lifecycle.
- [ ] Executor của ứng dụng có queue giới hạn, chính sách từ chối và shutdown.
- [ ] Có metrics thread busy, connection count, queue, request latency và database pool.
- [ ] Có quy trình lấy và phân tích thread dump khi xảy ra nghẽn.
- [ ] Đã thử tải đồng thời, burst traffic và soak test trong staging.

Tomcat tiếp nhận kết nối, theo dõi socket và phân phối tác vụ qua Connector/Executor trước khi request đi vào pipeline của Catalina và Servlet. Hiểu đúng từng lớp giúp chọn giới hạn phù hợp, viết Servlet an toàn khi có nhiều request đồng thời và tìm đúng nơi gây nghẽn khi hệ thống chậm.

