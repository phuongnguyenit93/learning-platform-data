# Phân biệt số kết nối mở với số request đang xử lý

Trong Apache Tomcat, số kết nối mạng đang mở, số request HTTP chưa hoàn tất và số worker thread đang bận là ba đại lượng khác nhau. Một server có thể giữ hàng nghìn TCP connection ở trạng thái `ESTABLISHED` nhưng chỉ có vài chục request đang chạy; ngược lại, một kết nối HTTP/2 có thể mang nhiều request đồng thời. Nếu nhìn số socket rồi suy ra ngay số request hoặc số thread cần thiết, việc capacity planning và xử lý sự cố rất dễ sai.

Để vận hành đúng, cần tách ba câu hỏi: **có bao nhiêu socket đang tồn tại**, **có bao nhiêu HTTP exchange chưa hoàn tất**, và **có bao nhiêu worker thread đang thực thi công việc**. Với Servlet asynchronous processing, còn cần phân biệt request vẫn đang tồn tại với worker thread đã được giải phóng trong lúc chờ I/O.

## 1. Ba đại lượng cần phân biệt

| Đại lượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Kết nối mở (open connection) | TCP socket đã được thiết lập và đang được server quản lý | Client giữ HTTP keep-alive nhưng chưa gửi request tiếp theo |
| Request đang diễn ra (in-flight request) | HTTP request đã được nhận và response tương ứng chưa hoàn tất | Servlet đang truy vấn DB hoặc response đang stream dữ liệu |
| Worker thread đang bận (busy worker) | Thread trong pool của Tomcat đang thực thi hoặc bị block trong quá trình xử lý | `http-nio-8080-exec-37` đang chạy mã Servlet và chờ DB |

Ba đại lượng có quan hệ nhưng không bằng nhau:

- Một TCP connection có thể mở trong thời gian dài mà không có request nào đang diễn ra.
- Một HTTP/1.1 keep-alive connection thường xử lý các request tuần tự; giữa hai request, socket vẫn mở nhưng không có request in-flight.
- Một HTTP/2 connection có thể mang nhiều stream, mỗi stream tương ứng một HTTP exchange; một socket vì vậy có thể phục vụ nhiều request đồng thời.
- Một request bất đồng bộ có thể vẫn in-flight trong khi worker thread ban đầu đã được trả về pool.
- Một WebSocket connection có thể mở lâu sau HTTP Upgrade; các WebSocket frame trao đổi trên connection đó không phải các HTTP request mới.

Khi đọc dashboard hoặc log, luôn kiểm tra tên và định nghĩa metric. `connectionCount`, `currentThreadsBusy` và `requestCount` đo các thứ khác nhau; không thể thay thế lẫn nhau.

## 2. Vòng đời của một TCP connection và HTTP request

Với HTTP/1.1 trên TCP, luồng đơn giản có thể hình dung như sau:

```mermaid
sequenceDiagram
    participant C as Client
    participant K as TCP / Tomcat Connector
    participant P as Poller / Endpoint
    participant T as Tomcat worker
    participant A as Servlet application
    C->>K: TCP connect
    K-->>C: Connection established
    Note over K,P: Socket được giữ mở
    C->>P: Gửi HTTP request
    P->>T: Dispatch request
    T->>A: Filter và Servlet xử lý
    A-->>T: Hoàn tất response
    T-->>C: Gửi HTTP response
    Note over C,P: Keep-alive: socket vẫn mở, không có request in-flight
    C->>P: Request kế tiếp trên cùng socket
    P->>T: Dispatch request mới
```

Các giai đoạn chính:

1. Client thiết lập TCP connection tới địa chỉ và port của Connector.
2. Tomcat nhận socket và theo dõi dữ liệu đến qua Endpoint, Acceptor và Poller tùy implementation.
3. Khi request đến, Connector phân tích HTTP và đưa request vào luồng xử lý của Catalina.
4. Tomcat dispatch request đến worker thread hoặc Executor; Filter và Servlet chạy.
5. Ứng dụng tạo response. Khi response hoàn tất, HTTP exchange kết thúc.
6. Nếu keep-alive được duy trì, socket có thể tiếp tục mở để nhận request tiếp theo; nếu không, một bên đóng kết nối.

Với NIO/NIO2, một socket đang idle thường được theo dõi bằng I/O non-blocking, nên không cần giữ một worker thread riêng chỉ để chờ dữ liệu trên socket. Socket vẫn tiêu thụ file descriptor/handle, bộ nhớ và trạng thái TLS nếu có, nhưng không đồng nghĩa với một thread đang bận.

## 3. Vì sao số connection thường lớn hơn số request đang chạy?

### 3.1. HTTP keep-alive

HTTP/1.1 thường dùng persistent connection. Sau khi nhận response, client có thể giữ socket mở để tái sử dụng thay vì thực hiện TCP handshake và TLS handshake cho mỗi request.

Ví dụ, một trình duyệt mở 6 connection tới một host để tải trang. Tại một thời điểm, 6 socket có thể ở trạng thái `ESTABLISHED`, nhưng tất cả đang chờ; số request in-flight lúc đó là 0. Khi người dùng tải trang khác, một số socket được tái sử dụng để gửi request.

Các tham số liên quan trong Tomcat gồm:

- `maxConnections`: giới hạn số connection mà Connector quản lý.
- `keepAliveTimeout`: thời gian chờ request tiếp theo trên connection persistent.
- `maxKeepAliveRequests`: giới hạn số request được phục vụ trên một connection trước khi đóng, tùy phiên bản và cấu hình.
- `connectionTimeout`: kiểm soát thời gian chờ dữ liệu request ban đầu theo ngữ nghĩa Connector.

Nếu `keepAliveTimeout` quá dài, nhiều socket idle có thể chiếm phần lớn `maxConnections`. Nếu quá ngắn, client và reverse proxy phải tạo connection mới thường xuyên, làm tăng chi phí handshake và CPU TLS. Cần cân bằng thời gian giữ socket với tỷ lệ tái sử dụng kết nối thực tế.

### 3.2. Request đến theo từng đợt

Một client có thể giữ connection mở trong vài phút nhưng chỉ gửi request khi người dùng thao tác. Server có thể có nhiều socket từ browser, mobile app hoặc reverse proxy, trong khi lượng request đến thay đổi theo thời điểm.

Vì vậy, số connection là chỉ số về tài nguyên mạng đang được giữ; nó không phải tốc độ request, không phải số request đồng thời và cũng không phải số người dùng chính xác. Một người dùng có thể mở nhiều connection; nhiều người dùng có thể đi qua một connection từ proxy tới Tomcat.

### 3.3. Kết nối đang chờ dữ liệu

Một socket có thể đã được accept nhưng client gửi request chậm, hoặc chưa gửi request tiếp theo. Connector có thể giữ socket và chờ dữ liệu trong giới hạn timeout. Đây vẫn là connection mở; chưa chắc đã có một request hoàn chỉnh được dispatch đến Servlet.

Các tình huống slow client, mạng di động không ổn định hoặc proxy giữ connection lâu có thể làm tăng socket count. Cần xem timeout, connection state và access log để phân biệt socket idle với request thực sự đang xử lý.

## 4. HTTP/1.1 và HTTP/2 có quan hệ connection/request khác nhau

### 4.1. HTTP/1.1: một exchange hoạt động trên connection theo cách thông thường

Với HTTP/1.1 persistent connection, client thường gửi một request, chờ response rồi mới gửi request tiếp theo trên cùng connection. HTTP/1.1 có cơ chế pipelining nhưng ít được sử dụng trong trình duyệt và không tạo ra mô hình multiplexing hai chiều như HTTP/2; thứ tự response cũng bị ràng buộc.

Do đó, trong workload HTTP/1.1 thông thường, một connection đang hoạt động thường gắn với tối đa một request exchange tại một thời điểm. Tuy nhiên, một connection idle vẫn được tính là open connection dù không có request đang chạy.

### 4.2. HTTP/2: nhiều stream trên một connection

HTTP/2 multiplex nhiều stream độc lập trên cùng một TCP connection. Mỗi stream mang một request/response exchange; nhiều stream có thể đồng thời ở trạng thái mở hoặc đang truyền dữ liệu.

```mermaid
flowchart TB
    C[Client] --> TCP[TCP connection 1]
    TCP --> S1[HTTP/2 stream 1: GET /catalog]
    TCP --> S2[HTTP/2 stream 3: GET /orders]
    TCP --> S3[HTTP/2 stream 5: POST /checkout]
    S1 --> R1[Response 1]
    S2 --> R2[Response 2]
    S3 --> R3[Response 3]
```

Ví dụ, một client chỉ mở một TCP connection tới Tomcat nhưng đang có 20 HTTP/2 stream. Khi đó:

- Số TCP connection: 1.
- Số HTTP/2 stream đang hoạt động: có thể lên đến 20.
- Số request đang xử lý trên worker: phụ thuộc trạng thái dispatch và ứng dụng; có thể thấp hơn 20 nếu một số stream đang chờ dữ liệu hoặc xử lý bất đồng bộ.

Giới hạn stream đồng thời được điều khiển bởi cơ chế HTTP/2, bao gồm SETTINGS `MAX_CONCURRENT_STREAMS` và cấu hình phía server. Trong Tomcat, thuộc tính liên quan có thể là `maxConcurrentStreams` tùy phiên bản HTTP/2 implementation. Cần xem tài liệu của đúng phiên bản thay vì coi `maxConnections` là giới hạn số request HTTP/2.

### 4.3. Proxy có thể thay đổi tỷ lệ connection/request

Nếu client dùng HTTP/2 tới load balancer nhưng load balancer kết nối tới Tomcat bằng HTTP/1.1, Tomcat không nhìn thấy các connection của từng client. Proxy có thể gom nhiều client request lên một pool backend khác. Ngược lại, proxy có thể mở nhiều backend connection để phân phối tải.

Vì vậy, metric connection ở browser, load balancer và Tomcat có thể khác nhau mà không có lỗi. Khi phân tích, cần xác định đang đo connection ở hop nào: client → proxy hay proxy → Tomcat.

## 5. Request in-flight không đồng nghĩa với worker thread đang bận

### 5.1. Servlet xử lý đồng bộ

Trong xử lý đồng bộ thông thường, Tomcat lấy worker thread để chạy Filter và Servlet. Worker thread thường được giữ đến khi xử lý xong và response được hoàn tất hoặc trả về container. Nếu request chờ DB, HTTP client hoặc lock, worker vẫn bận trong thời gian chờ đó.

Ví dụ, nếu `maxThreads=200`, tối đa khoảng 200 worker trong pool có thể cùng bận. Nếu 200 request đều đang chờ database, request khác có thể phải chờ worker rảnh dù CPU còn thấp.

### 5.2. Servlet asynchronous processing

Servlet API hỗ trợ asynchronous processing qua `request.startAsync()`. Ứng dụng có thể bắt đầu xử lý bất đồng bộ, kết thúc lượt xử lý ban đầu và trả worker thread về pool trong khi chờ một sự kiện I/O hoặc kết quả từ dịch vụ khác. Khi cần tiếp tục, ứng dụng có thể ghi response hoặc gọi `AsyncContext.dispatch()` để container dispatch lại.

Trong giai đoạn chờ:

- TCP connection vẫn có thể mở.
- HTTP request vẫn chưa hoàn tất; response chưa kết thúc.
- AsyncContext và trạng thái ứng dụng vẫn tồn tại.
- Worker thread ban đầu có thể đã rảnh để phục vụ request khác.

Vì vậy, số request in-flight có thể lớn hơn `currentThreadsBusy`. Đây là lý do quan trọng khiến không thể lấy số thread bận làm số request đang tồn tại.

Ví dụ Servlet asynchronous đơn giản:

```java
@WebServlet(value = "/reports", asyncSupported = true)
public class ReportServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) {
        AsyncContext async = request.startAsync();
        async.setTimeout(30_000);

        reportService.fetchAsync(result -> {
            try {
                HttpServletResponse asyncResponse =
                        (HttpServletResponse) async.getResponse();
                asyncResponse.setContentType("application/json");
                asyncResponse.setCharacterEncoding("UTF-8");
                asyncResponse.getWriter().write(toJson(result));
            } catch (IOException e) {
                // Ghi log và xử lý lỗi theo chính sách ứng dụng.
            } finally {
                async.complete();
            }
        });
    }
}
```

Đây là ví dụ minh họa luồng API; `reportService.fetchAsync` phải thực sự bất đồng bộ và dùng Executor có giới hạn. Nếu callback lại chạy trên một thread pool không giới hạn, việc giải phóng Tomcat worker chỉ chuyển điểm nghẽn sang pool khác. Cần xử lý timeout, client disconnect, exception và đảm bảo `complete()` được gọi đúng một lần.

### 5.3. Streaming, Server-Sent Events và long polling

Streaming response và Server-Sent Events (SSE) có thể giữ một HTTP response mở trong thời gian dài. Nếu triển khai đồng bộ và giữ worker trong suốt thời gian stream, một số lượng lớn client có thể chiếm hết `maxThreads`. Dùng Servlet async cho phép giữ request/connection mở mà không chiếm worker thread liên tục.

Long polling cũng có đặc điểm tương tự: server giữ request đến khi có dữ liệu hoặc timeout. Nếu xử lý đồng bộ, mỗi long-poll có thể giữ worker; nếu dùng async, worker được giải phóng trong lúc chờ. Dù vậy, mỗi request/connection vẫn tiêu thụ bộ nhớ, trạng thái callback, timer và các tài nguyên ứng dụng khác.

### 5.4. WebSocket sau HTTP Upgrade

WebSocket bắt đầu bằng một HTTP handshake, sau đó kết nối được nâng cấp bằng response `101 Switching Protocols`. Sau khi upgrade, client và server trao đổi WebSocket frame trên connection hai chiều. Socket có thể mở nhiều giờ, nhưng các frame không phải các HTTP request mới và không được tính như những request HTTP độc lập.

Ứng dụng WebSocket cần quản lý số session, buffer, heartbeat, timeout và tài nguyên theo từng connection. Nếu một WebSocket giữ state trong bộ nhớ, số lượng connection đồng thời có thể trở thành giới hạn bộ nhớ dù số worker thread bận rất thấp.

## 6. Quan hệ giữa các giới hạn của Tomcat

| Cấu hình | Giới hạn gì? | Không giới hạn điều gì? |
|---|---|---|
| `maxConnections` | Số connection mà Connector quản lý | Không phải số HTTP/2 stream hay số request in-flight |
| `maxThreads` | Worker thread trong pool nội bộ của Connector | Không phải số socket tối đa; cũng không nhất thiết bằng số async request |
| `<Executor maxThreads="...">` | Worker thread khi Connector dùng Executor riêng | Không phải TCP listen backlog |
| `acceptCount` | Backlog kết nối TCP đang chờ accept ở tầng OS | Không phải queue HTTP request trong Servlet |
| HTTP/2 concurrent stream limit | Số stream đồng thời trên một HTTP/2 connection | Không phải số TCP connection |
| Database/HTTP client pool | Kết nối đến dependency | Không phải số request mà Tomcat nhận |

Một Connector NIO có thể giữ nhiều socket idle hơn số worker thread. Khi một request đến, Tomcat dispatch nó đến worker; nếu worker pool bận, request có thể chờ. Nếu Servlet chuyển sang async, worker có thể được giải phóng trong khi request vẫn in-flight. Các giới hạn này bảo vệ những tài nguyên khác nhau và cần được cấu hình theo tải tương ứng.

## 7. Ví dụ số liệu: 3.000 connection nhưng chỉ 80 worker bận

Giả sử một Tomcat nhận traffic qua reverse proxy. Dashboard cho thấy:

| Metric | Giá trị quan sát |
|---|---:|
| TCP connection backend đang mở | 3.000 |
| Connection idle/keep-alive ước lượng | 2.700 |
| Request HTTP đang in-flight | 120 |
| Worker thread đang bận | 80 |
| `maxThreads` | 200 |

Các con số có thể đồng thời đúng:

- 2.700 socket đang mở nhưng không có request đang chạy.
- 120 request chưa hoàn tất, trong đó một phần có thể là async request đang chờ dịch vụ bên ngoài.
- 80 worker đang thực thi hoặc block trong mã xử lý.
- 40 request in-flight còn lại có thể đang ở giai đoạn async wait, chờ dispatch hoặc đang chờ worker tùy cách đo và thời điểm snapshot.

Nếu chỉ nhìn 3.000 connection và kết luận cần 3.000 thread, cấu hình sẽ lãng phí bộ nhớ và làm tăng context switching. Nếu chỉ nhìn 80 worker bận và kết luận toàn hệ thống đang xử lý đúng 80 request, ta có thể bỏ sót các request async hoặc các stream HTTP/2 đang hoạt động.

## 8. Ước lượng concurrency bằng định luật Little

Định luật Little mô tả quan hệ giữa throughput, thời gian lưu lại trong hệ thống và số công việc trung bình đang tồn tại:

\[
L = \lambda \times W
\]

Trong đó:

- \(L\): số request trung bình đang in-flight.
- \(\lambda\): tốc độ request hoàn tất/đến ổn định, tính bằng request/giây.
- \(W\): thời gian trung bình một request tồn tại từ lúc bắt đầu đến khi hoàn tất, tính bằng giây.

Ví dụ hệ thống xử lý trung bình 500 request/giây, thời gian từ lúc nhận request đến khi response hoàn tất là 0,2 giây:

\[
L = 500 \times 0.2 = 100
\]

Trung bình có khoảng 100 request in-flight. Con số này không cho biết số socket mở vì socket keep-alive có thể tồn tại khi không có request. Nó cũng không cho biết số worker bận nếu ứng dụng dùng async.

Để ước lượng worker occupancy, dùng thời gian worker thực sự bị giữ. Nếu cùng 500 request/giây nhưng mỗi request chỉ giữ worker trung bình 0,06 giây do phần lớn thời gian chờ được xử lý bất đồng bộ:

\[
L_{worker} = 500 \times 0.06 = 30
\]

Mức trung bình tương ứng khoảng 30 worker bận. Đây là ước lượng, không phải giá trị cấu hình trực tiếp; giờ cao điểm, phân phối latency, burst và giới hạn dependency vẫn cần được đo bằng load test.

Không dùng p95 latency thay cho thời gian trung bình trong công thức Little. p95 hữu ích để đánh giá trải nghiệm và tail latency; Little's Law yêu cầu throughput và thời gian trung bình trên cùng một phạm vi đo.

## 9. Đo lường: metric nào trả lời câu hỏi nào?

### 9.1. Số connection mở

Trên Linux, có thể xem TCP connection theo port:

```bash
ss -tan state established '( sport = :8080 )'
```

Để đếm nhanh:

```bash
ss -tan state established '( sport = :8080 )' | tail -n +2 | wc -l
```

Các lệnh này cho biết socket TCP established có local source port 8080 tại thời điểm lấy mẫu. Nếu Tomcat đứng sau proxy, đây là connection giữa proxy và Tomcat, không phải connection từ mọi browser.

Trên Windows:

```powershell
Get-NetTCPConnection -State Established -LocalPort 8080 |
    Measure-Object | Select-Object -ExpandProperty Count
```

Nên phân biệt trạng thái `ESTABLISHED`, `TIME_WAIT`, `CLOSE_WAIT`, `SYN_RECV` và listener. Chúng phản ánh các giai đoạn TCP khác nhau; không cộng tất cả trạng thái thành số connection đang được Tomcat phục vụ.

### 9.2. Worker thread đang bận

Tomcat JMX có thể cung cấp các thuộc tính của ThreadPool như:

| Thuộc tính | Ý nghĩa |
|---|---|
| `currentThreadCount` | Số thread hiện có trong pool |
| `currentThreadsBusy` | Số thread đang bận |
| `maxThreads` | Giới hạn thread của pool |
| `connectionCount` | Số connection mà endpoint đang quản lý, nếu MBean của phiên bản/implementation cung cấp |

Tên MBean thường có dạng `Catalina:type=ThreadPool,name="http-nio-8080"`, nhưng cần xem MBean thực tế trên Tomcat đang chạy. Nếu `currentThreadsBusy` thường xuyên chạm `maxThreads`, hãy xem thread dump để xác định worker đang chạy CPU, chờ DB, chờ HTTP client hay bị block bởi lock.

### 9.3. Số request đã xử lý và request đang xử lý

GlobalRequestProcessor MBean thường cung cấp các bộ đếm tích lũy như `requestCount`, `errorCount`, `bytesReceived`, `bytesSent` và `processingTime`. `requestCount` là số request đã được xử lý trong khoảng đời MBean; nó không phải số request đang active tại thời điểm hiện tại.

Để đo request in-flight, thường cần instrumentation ở tầng ứng dụng hoặc metrics/tracing middleware:

- Tăng gauge khi request bắt đầu vào Filter/interceptor.
- Giảm gauge khi response hoàn tất hoặc request kết thúc, kể cả nhánh exception và async completion.
- Với async Servlet, giữ trạng thái đo cho đến `AsyncListener.onComplete`, đồng thời xử lý timeout và error.
- Với HTTP/2, đo HTTP exchange/stream ở tầng protocol hoặc instrumentation ứng dụng, không suy từ TCP socket count.
- Với WebSocket, đo số session mở riêng thay vì cộng vào active HTTP request.

Access log Tomcat thường ghi một dòng khi request hoàn tất, vì vậy nó hữu ích để phân tích request count, status và thời gian xử lý đã kết thúc. Nó không tự cung cấp một gauge chính xác về request chưa hoàn tất. Cần kết hợp access log, JMX, metrics ứng dụng và tracing.

## 10. Chẩn đoán các tình huống dễ nhầm

| Triệu chứng | Diễn giải có thể | Cách kiểm tra |
|---|---|---|
| Connection count cao, thread busy thấp | Nhiều keep-alive idle, WebSocket hoặc client giữ socket | Phân nhóm TCP state, xem keep-alive timeout và số WebSocket session |
| Thread busy cao, connection count vừa phải | Nhiều request trên HTTP/2, request đồng bộ chậm hoặc worker bị block | Xem HTTP/2 stream, thread dump và thời gian chờ dependency |
| Request latency cao nhưng thread busy thấp | Request async đang chờ, proxy queue hoặc chậm trước khi dispatch | Kiểm tra async metrics, proxy timing và tracing theo request ID |
| `maxConnections` đạt giới hạn nhưng CPU thấp | Nhiều socket idle hoặc connection lâu sống | Kiểm tra keep-alive, WebSocket, slow clients và connection pool của proxy |
| `maxThreads` đạt giới hạn, DB pool cũng cạn | Worker bị giữ khi chờ DB | Xem DB pool wait, query latency, thread dump và tổng pool trên toàn cụm |
| Số request active lớn hơn số worker busy | Async request, HTTP/2 stream hoặc request đang ở queue | Kiểm tra instrumentation request và async lifecycle |
| TCP connection thấp nhưng request rate cao | HTTP/2 multiplexing hoặc proxy connection reuse | Kiểm tra protocol thực tế ở hop proxy → Tomcat và stream count |
| WebSocket count cao nhưng HTTP request active thấp | Handshake đã hoàn tất, frame đang trao đổi trên socket | Đo WebSocket sessions và message rate riêng |

Khi chẩn đoán, nên đối chiếu cùng một khoảng thời gian và cùng một hop mạng. Snapshot socket lúc 10:00:00 không thể so trực tiếp với request count tích lũy từ lúc JVM khởi động hoặc access log trong một giờ.

## 11. Quy trình capacity planning và tuning

1. **Định nghĩa metric:** xác định dashboard đang đếm TCP connection, HTTP exchange, HTTP/2 stream, WebSocket session hay worker thread.
2. **Xác định hop:** client → load balancer, load balancer → Tomcat hay Tomcat → dependency.
3. **Đo baseline:** connection active/idle, request rate, in-flight request, worker busy, p50/p95/p99, error rate, CPU, heap và pool phía sau.
4. **Phân loại workload:** request ngắn, request chờ DB, streaming, long polling, async hoặc WebSocket.
5. **Chọn giới hạn đúng lớp:** `maxConnections` cho socket; `maxThreads`/Executor cho worker; HTTP/2 stream limit cho multiplexing; pool riêng cho dependency.
6. **Load test:** mô phỏng keep-alive, HTTP/2, slow client và request có thời gian xử lý gần production; không chỉ tạo nhiều TCP socket rỗng.
7. **Đánh giá:** tăng throughput có đi kèm p95/p99 và error rate chấp nhận được không; số socket và thread có nằm trong giới hạn OS không?
8. **Triển khai có thể rollback:** thay đổi theo từng node, drain traffic, kiểm tra health và theo dõi sau restart.

Không nên đặt `maxThreads` bằng `maxConnections` theo thói quen. Một ứng dụng nhiều keep-alive idle có thể cần nhiều connection slot hơn worker; một ứng dụng HTTP/2 hoặc async có thể có nhiều request/stream hơn số worker đang bận. Giới hạn cần xuất phát từ loại traffic và điểm nghẽn thật.

## 12. Checklist khi đọc dashboard Tomcat

- [ ] Metric connection có đo đúng TCP hop tới Tomcat không?
- [ ] Có tách socket idle keep-alive khỏi connection đang truyền dữ liệu không?
- [ ] Có đang dùng HTTP/2 multiplexing hoặc WebSocket không?
- [ ] Request active có bao gồm async request đang chờ không?
- [ ] `currentThreadsBusy` có được phân biệt với số request in-flight không?
- [ ] Request count là counter tích lũy hay gauge hiện tại?
- [ ] Đã theo dõi DB pool, HTTP client pool và thời gian chờ dependency chưa?
- [ ] Các metric được lấy cùng thời điểm, cùng node và cùng khoảng thời gian chưa?

## Kết luận

Số connection mở đo socket mà Tomcat đang duy trì; số request in-flight đo các HTTP exchange chưa hoàn tất; số worker busy đo thread đang thực thi hoặc block công việc. Keep-alive tạo socket idle, HTTP/2 cho phép nhiều stream trên một socket, còn Servlet async giữ request tồn tại sau khi worker được giải phóng. Khi vận hành Tomcat, hãy đo riêng từng đại lượng và xác định đúng hop mạng trước khi điều chỉnh `maxConnections`, `maxThreads` hoặc giới hạn stream. Điều đó giúp capacity planning sát thực tế và tránh tăng tài nguyên ở sai tầng.
