# Kết nối mạng, HTTP request và tác vụ xử lý khác nhau như thế nào

Trong một ứng dụng Java chạy trên Apache Tomcat, ba khái niệm **kết nối mạng**, **HTTP request** và **tác vụ xử lý** thường xuất hiện cùng lúc nhưng đại diện cho ba lớp khác nhau:

- Kết nối mạng tạo ra đường truyền để hai đầu trao đổi dữ liệu.
- HTTP request là một thông điệp ở tầng ứng dụng được gửi qua đường truyền đó.
- Tác vụ xử lý là phần công việc mà máy chủ thực hiện để tạo ra phản hồi hoặc hoàn thành một hoạt động khác.

Nếu xem ba khái niệm này là một, ta dễ cấu hình Tomcat sai, đọc nhầm số liệu giám sát và khó tìm nguyên nhân khi hệ thống chậm.

## 1. Kết nối mạng: đường truyền giữa client và Tomcat

Một kết nối mạng là trạng thái giao tiếp giữa hai đầu. Với ứng dụng web thông thường, trình duyệt hoặc client mở một kết nối TCP tới địa chỉ và cổng mà Tomcat đang lắng nghe, chẳng hạn cổng `8080`. Nếu dùng HTTPS, quá trình TLS được thiết lập trên kết nối TCP đó để mã hóa dữ liệu.

Kết nối TCP cung cấp một luồng byte có thứ tự. Nó không hiểu các khái niệm như URL, phương thức `GET`, servlet hay nội dung JSON. Những ý nghĩa đó thuộc các giao thức ở tầng cao hơn.

Trong Tomcat, **Connector** chịu trách nhiệm tiếp nhận kết nối và trao đổi dữ liệu qua socket. Connector có thể dùng các cơ chế I/O khác nhau. Với cấu hình NIO phổ biến, Tomcat dùng một Acceptor để nhận socket mới và một Poller để theo dõi trạng thái sẵn sàng đọc/ghi của các socket. Cách tổ chức chi tiết có thể khác giữa các loại connector và phiên bản Tomcat.

Một kết nối có thể tồn tại lâu hơn thời gian xử lý một request. Ví dụ, HTTP/1.1 hỗ trợ kết nối duy trì (*persistent connection* hoặc *keep-alive*). Sau khi Tomcat gửi xong phản hồi, socket có thể tiếp tục mở để client gửi request tiếp theo. Trong khoảng chờ đó, kết nối vẫn tồn tại dù không có servlet nào đang xử lý request trên nó.

Vì vậy:

- Một kết nối không đồng nghĩa với một request.
- Một kết nối đang mở không có nghĩa là một thread đang bận xử lý nó.
- Một kết nối có thể bị đóng do client đóng, timeout, lỗi mạng hoặc chính sách keep-alive của máy chủ.

## 2. HTTP request: một thông điệp ở tầng ứng dụng

HTTP request là thông điệp mà client gửi để yêu cầu máy chủ thực hiện một thao tác. Một request HTTP/1.1 thường có:

1. Dòng yêu cầu gồm phương thức, đường dẫn và phiên bản HTTP.
2. Các header mô tả nội dung và ngữ cảnh của request.
3. Body tùy chọn, chẳng hạn dữ liệu JSON trong một request `POST`.

Ví dụ:

```http
POST /api/orders HTTP/1.1
Host: shop.example.com
Content-Type: application/json
Accept: application/json

{"productId": 42, "quantity": 2}
```

Tomcat nhận các byte từ socket, phân tích chúng theo giao thức HTTP và tạo cấu trúc request/response để chuyển vào servlet container. Catalina định tuyến request qua các thành phần của ứng dụng web như Engine, Host, Context, Wrapper, Filter và Servlet. Servlet xử lý dữ liệu, có thể gọi database hoặc dịch vụ khác, rồi tạo HTTP response.

Một response là kết quả của một lần trao đổi HTTP. Nó có status code, header và có thể có body. Ví dụ, request tạo đơn hàng có thể nhận response `201 Created`.

### Một kết nối có thể mang nhiều request

Với HTTP/1.1, client thường gửi request tiếp theo trên kết nối keep-alive sau khi nhận response trước đó. Nhờ vậy, client không phải thiết lập lại TCP và TLS cho mọi request. HTTP/1.1 có cơ chế pipelining trong đặc tả, nhưng mô hình request-response tuần tự vẫn là cách hoạt động phổ biến trong nhiều client.

HTTP/2 có cách ghép luồng khác: nhiều stream có thể cùng tồn tại trên một kết nối TCP. Mỗi stream mang một trao đổi request/response riêng, và các frame của những stream khác nhau có thể được xen kẽ. Do đó, một kết nối HTTP/2 có thể phục vụ nhiều request đồng thời ở tầng giao thức.

Ví dụ minh họa:

| Trường hợp | Kết nối | HTTP request |
|---|---:|---:|
| HTTP/1.1 keep-alive gửi lần lượt ba request | 1 | 3 |
| HTTP/2 dùng ba stream trên một kết nối | 1 | 3 |
| Ba kết nối độc lập, mỗi kết nối gửi một request | 3 | 3 |

Số lượng kết nối vì thế không cho biết chính xác số request mà ứng dụng đã xử lý.

## 3. Tác vụ xử lý: phần công việc được thực thi

Tác vụ xử lý (*task* hoặc *work item*) là một đơn vị công việc mà chương trình cần thực hiện. Tác vụ có thể là xử lý một HTTP request, gửi email, tạo báo cáo, đọc dữ liệu từ database hoặc xử lý một thông điệp từ hàng đợi.

Cần phân biệt **tác vụ** với **thread**:

- Tác vụ mô tả việc cần làm.
- Thread là luồng thực thi dùng để chạy tác vụ.
- Executor quản lý một nhóm thread và phân phối tác vụ cho các thread đó.

Trong xử lý HTTP đồng bộ thông thường, Tomcat giao việc xử lý socket/request cho một thread trong nhóm thread của connector hoặc Executor được cấu hình. Thread đó có thể chạy qua các Filter và gọi phương thức `service`/`doGet`/`doPost` của servlet. Sau khi hoàn tất, thread được trả về pool để xử lý công việc khác.

Thread không thuộc sở hữu vĩnh viễn của một kết nối hay một người dùng. Một thread có thể xử lý nhiều request ở những thời điểm khác nhau; một kết nối keep-alive có thể chờ request tiếp theo trong khi thread trước đó đã được trả về pool.

Một request cũng không nhất thiết chỉ tạo ra đúng một tác vụ. Servlet có thể gọi nhiều dịch vụ, gửi công việc sang một Executor khác hoặc khởi chạy xử lý bất đồng bộ. Ngược lại, một tác vụ nền có thể chạy mà không bắt nguồn từ HTTP request nào, chẳng hạn tác vụ định kỳ dọn dữ liệu cũ.

### Xử lý đồng bộ và bất đồng bộ trong Servlet

Trong xử lý đồng bộ, thread phục vụ request thường tiếp tục bị chiếm dụng trong lúc servlet chờ thao tác I/O như truy vấn database hoặc gọi dịch vụ bên ngoài. Nếu thao tác đó kéo dài, số thread sẵn sàng nhận request mới sẽ giảm.

Servlet API hỗ trợ xử lý bất đồng bộ thông qua `AsyncContext`. Servlet có thể gọi `request.startAsync()`, hoàn tất phần xử lý ban đầu và trả thread phục vụ request về container trong khi công việc I/O vẫn đang chờ. Khi có kết quả, ứng dụng có thể hoàn tất hoặc dispatch lại request để container tiếp tục xử lý và gửi response.

Ví dụ khái niệm:

```java
@WebServlet(urlPatterns = "/reports", asyncSupported = true)
public class ReportServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) {
        AsyncContext async = request.startAsync();

        reportService.loadAsync(result -> {
            try {
                HttpServletResponse asyncResponse =
                    (HttpServletResponse) async.getResponse();
                asyncResponse.setContentType("application/json");
                asyncResponse.getWriter().write(result.toJson());
            } catch (IOException ex) {
                // Ghi log và xử lý lỗi phù hợp với ứng dụng.
            } finally {
                async.complete();
            }
        });
    }
}
```

Đây là ví dụ minh họa luồng bất đồng bộ; trong ứng dụng thực tế, cần quản lý timeout, lỗi, quyền truy cập và cách ghi response an toàn. Việc dùng `AsyncContext` không tự động biến mọi đoạn code thành non-blocking. Nếu callback vẫn chờ một thao tác blocking, thread chạy callback vẫn có thể bị chiếm dụng.

## 4. Ba khái niệm liên hệ với nhau trong Tomcat

Với NIO connector, có thể hình dung một lượt xử lý đi qua các bước sau:

```mermaid
sequenceDiagram
    participant Client
    participant Socket as TCP/TLS socket
    participant Connector as Tomcat Connector
    participant Pool as Executor / worker threads
    participant Container as Catalina
    participant App as Filter và Servlet

    Client->>Socket: Thiết lập kết nối
    Socket->>Connector: Socket mới được chấp nhận
    Connector->>Connector: Theo dõi socket và dữ liệu đến
    Client->>Socket: Gửi HTTP request
    Connector->>Pool: Giao tác vụ xử lý socket/request
    Pool->>Container: Phân tích và định tuyến request
    Container->>App: Gọi Filter và Servlet
    App-->>Container: Kết quả xử lý
    Container-->>Pool: Tạo HTTP response
    Pool-->>Socket: Ghi response
    Socket-->>Client: Trả response
    Note over Client,Socket: Kết nối có thể tiếp tục mở để nhận request tiếp theo
```

Sơ đồ mô tả luồng khái quát của connector NIO. Các bước nội bộ và thời điểm phân phối tác vụ có thể khác khi dùng connector hoặc giao thức khác, nhưng ba lớp vẫn cần được phân biệt:

1. **Connection layer:** quản lý socket và trạng thái kết nối.
2. **HTTP layer:** đọc, phân tích và tạo request/response.
3. **Execution layer:** phân phối và chạy công việc của container hoặc ứng dụng.

Một kết nối có thể tồn tại xuyên qua nhiều lượt HTTP. Mỗi request tạo ra một chu kỳ xử lý HTTP riêng. Các tác vụ có thể chạy trên thread của Tomcat, thread của Executor ứng dụng hoặc một cơ chế thực thi khác.

## 5. Cấu hình Tomcat: mỗi tham số tác động đến đâu?

Các thuộc tính connector thường gặp có mục đích khác nhau:

| Thuộc tính | Tác động chính | Không nên hiểu là |
|---|---|---|
| `maxConnections` | Giới hạn số kết nối đồng thời mà endpoint quản lý | Số request tối đa mỗi giây |
| `maxThreads` | Giới hạn số thread xử lý request của connector khi connector dùng pool nội bộ | Số kết nối được phép mở |
| `acceptCount` | Giới hạn hàng đợi kết nối đến khi máy chủ không thể nhận thêm ngay | Số request đang chạy |
| `keepAliveTimeout` | Thời gian chờ request tiếp theo trên kết nối keep-alive | Thời gian tối đa xử lý servlet |
| `maxKeepAliveRequests` | Giới hạn số request được phục vụ trên một kết nối keep-alive | Giới hạn tổng request của máy chủ |

Ví dụ cấu hình HTTP/1.1 NIO:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxConnections="10000"
    maxThreads="200"
    acceptCount="100"
    keepAliveTimeout="20000"
    maxKeepAliveRequests="100" />
```

Các con số trên chỉ minh họa cách khai báo, không phải khuyến nghị cho mọi hệ thống. Cần chọn giá trị theo tải thực tế, giới hạn tài nguyên và phiên bản Tomcat đang chạy.

Nếu connector được gắn với một Executor dùng chung, cấu hình số thread cần được xem xét ở Executor đó; các thuộc tính thread pool nội bộ như `maxThreads` của connector có thể không còn là nơi quyết định giới hạn thực tế. Khi dùng HTTP/2, cần xem thêm giới hạn stream đồng thời và cấu hình HTTP/2 tương ứng.

Không nên tăng `maxThreads` một cách độc lập khi database pool hoặc dịch vụ phụ thuộc đã chạm giới hạn. Nhiều thread hơn có thể chỉ làm tăng số thao tác chờ database, bộ nhớ tiêu thụ và mức tranh chấp tài nguyên.

## 6. Đọc số liệu giám sát đúng lớp

Khi điều tra sự cố, hãy quan sát số liệu ở cả ba lớp:

| Lớp | Số liệu nên theo dõi | Câu hỏi cần trả lời |
|---|---|---|
| Kết nối | Số connection đang mở, số connection mới, timeout, lỗi TLS | Có quá nhiều kết nối hoặc kết nối tồn tại quá lâu không? |
| HTTP request | Request/giây, thời gian phản hồi, status code, kích thước dữ liệu | Request nào chậm hoặc lỗi? |
| Tác vụ và thread | Thread đang bận, tổng thread, độ dài hàng đợi, tác vụ bị từ chối, thời gian chạy tác vụ | Máy chủ thiếu thread hay tác vụ bị nghẽn ở đâu? |

Một số tình huống thường gặp:

- **Số kết nối cao nhưng số thread bận thấp:** có thể nhiều client đang giữ keep-alive hoặc có kết nối chờ dữ liệu. Cần kiểm tra thời gian sống của kết nối và lưu lượng thực tế trước khi kết luận thread pool thiếu.
- **Thread bận gần mức tối đa và request chậm:** kiểm tra servlet có chờ database, gọi HTTP service bên ngoài, khóa đồng bộ hoặc thao tác I/O blocking quá lâu không.
- **Hàng đợi Executor tăng liên tục:** tác vụ đến nhanh hơn tốc độ pool xử lý. Cần tìm tác vụ chậm, giới hạn tài nguyên downstream và chính sách backpressure.
- **HTTP response đã hoàn tất nhưng hàng đợi tác vụ nền vẫn tăng:** vấn đề có thể nằm ở Executor riêng của ứng dụng hoặc hệ thống xử lý nền, không nhất thiết ở connector HTTP.

Access log thường ghi từng HTTP request. Vì một kết nối có thể mang nhiều request, số dòng access log không phải số kết nối. Tương tự, số thread bận không phải số request đã nhận trong một khoảng thời gian. Khi dùng JMX, có thể đối chiếu số liệu của `GlobalRequestProcessor` (ví dụ số request, lỗi và thời gian xử lý) với số liệu `ThreadPool` (ví dụ số thread hiện tại và số thread bận), đồng thời quan sát pool database và các dịch vụ phụ thuộc.

## 7. Ví dụ tổng hợp: một kết nối, nhiều request và một tác vụ nền

Giả sử người dùng mở trang danh sách sản phẩm rồi đặt hàng:

1. Trình duyệt mở một kết nối HTTPS tới Tomcat.
2. Trên kết nối HTTP/1.1 keep-alive đó, trình duyệt lần lượt gửi `GET /products`, `GET /cart` và `POST /orders`.
3. Tomcat xử lý từng request và gửi response tương ứng. Các lượt xử lý có thể dùng những thread khác nhau trong pool; không có cam kết một thread gắn với kết nối đó.
4. Khi `POST /orders` hoàn tất việc tạo đơn, ứng dụng có thể đưa việc gửi email xác nhận vào một Executor hoặc hàng đợi công việc.
5. Response tạo đơn có thể được gửi về trình duyệt trước khi tác vụ gửi email hoàn tất, nếu nghiệp vụ cho phép thiết kế như vậy.

Trong ví dụ này có một kết nối TCP, ba HTTP request và ít nhất một tác vụ nền. Nếu trang web dùng HTTP/2, ba request có thể được truyền trên các stream của cùng một kết nối và có thể được xử lý chồng lấn.

Tác vụ gửi email có thể tiếp tục sau khi response HTTP đã được gửi. Nếu đây là tác vụ quan trọng về nghiệp vụ, ứng dụng nên cân nhắc hàng đợi bền vững và cơ chế retry; chỉ đưa một `Runnable` vào thread pool trong bộ nhớ không bảo đảm tác vụ sẽ sống sót khi tiến trình Tomcat dừng đột ngột.

## 8. Cách ghi nhớ khi thiết kế và vận hành

Hãy đặt câu hỏi theo đúng lớp:

- Khi cần biết có bao nhiêu client đang giữ socket, hãy xem **kết nối**.
- Khi cần biết endpoint nào được gọi, trả status gì và mất bao lâu, hãy xem **HTTP request**.
- Khi cần biết thread nào đang bận, hàng đợi nào bị nghẽn và công việc nào chạy lâu, hãy xem **tác vụ xử lý**.

Trong Apache Tomcat, Connector quản lý giao tiếp mạng và giao thức HTTP, Catalina quản lý vòng đời và định tuyến request tới thành phần web, còn thread pool/Executor cung cấp luồng thực thi cho công việc. Hiểu ranh giới này giúp chọn đúng chỉ số, điều chỉnh đúng giới hạn và khoanh vùng sự cố nhanh hơn.

