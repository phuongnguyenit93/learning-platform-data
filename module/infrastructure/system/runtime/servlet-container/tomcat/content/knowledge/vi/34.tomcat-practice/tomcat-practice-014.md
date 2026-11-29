# Thực hành graceful shutdown và chuyển lưu lượng

## 1. Mục tiêu và bối cảnh

Một Tomcat node thường không thể dừng ngay khi có lệnh restart. Tại thời điểm đó, node có thể đang xử lý giao dịch thanh toán, upload file, request tạo báo cáo, tác vụ Servlet asynchronous, kết nối WebSocket, luồng Server-Sent Events (SSE) hoặc session đăng nhập đang được load balancer gắn cố định vào node. Nếu dừng process quá sớm, client có thể nhận lỗi 502/503, request bị ngắt giữa chừng, giao dịch phải retry hoặc người dùng mất trạng thái làm việc.

**Graceful shutdown** là quá trình đưa một node ra khỏi luồng nhận công việc mới, cho phép công việc đang chạy kết thúc trong một khoảng thời gian có giới hạn, sau đó dừng Tomcat theo lifecycle bình thường. **Traffic shifting** là chuyển dần request hoặc kết nối từ node cũ sang node khác hoặc sang pool phiên bản mới, có kiểm soát về sức chứa và chất lượng dịch vụ.

Bài học thuộc chương **Thực hành Tomcat** của module RUNTIME_SERVLET_CONTAINER_TOMCAT. Các ví dụ tập trung vào Tomcat 10.1, nhưng nguyên tắc drain, readiness, timeout và rolling deployment cũng áp dụng cho những phiên bản khác sau khi kiểm tra tài liệu tương ứng.

Sau bài học, người học có thể:

- Phân biệt graceful shutdown, immediate shutdown, connector pause, application stop và load balancer drain.
- Chuẩn bị capacity, readiness, health checks và thời hạn chờ trước khi rút một node khỏi pool.
- Chuyển traffic khỏi một Tomcat node mà không làm node khác quá tải.
- Theo dõi request đang chạy, connection, thread, session, WebSocket và tác vụ bất đồng bộ.
- Cấu hình và hiểu giới hạn của gracefulStopAwaitMillis trong Tomcat 10.1.
- Sử dụng lifecycle/service manager đúng cách trên Linux và Windows.
- Thiết kế rolling restart, blue-green cutover, rollback và xử lý tình huống drain bị treo.
- Kiểm chứng rằng node cũ thực sự không còn nhận request mới trước khi dừng process.

## 2. Hiểu các khái niệm trước khi thao tác

Các thao tác dưới đây có liên quan nhưng không thay thế cho nhau.

| Khái niệm | Tác động chính | Có tự chờ request hoàn tất không? |
|---|---|---|
| Readiness false | Báo node không nên nhận traffic mới | Không; phụ thuộc load balancer/orchestrator |
| Load balancer drain | Ngừng chọn node cho request/kết nối mới theo chính sách LB | Có thể chờ kết nối cũ, tùy LB và giao thức |
| Connector pause | Yêu cầu Tomcat pause một Connector | Không nên coi đây là toàn bộ quy trình drain |
| Stop một Context | Dừng một web application trong Tomcat | Không thay thế drain ở load balancer |
| Tomcat Service/Server stop | Dừng lifecycle của container | Có thể có thời gian chờ cấu hình được |
| SIGKILL / force kill | Kết thúc process ngay | Không |

### 2.1. Readiness khác liveness

Readiness trả lời câu hỏi: node có đủ điều kiện nhận traffic mới không? Liveness trả lời câu hỏi: process/container còn sống và có cần được khởi động lại không?

Khi chuẩn bị drain, readiness thường chuyển sang false trong khi liveness vẫn true. Nếu biến liveness thành false chỉ để loại node khỏi traffic, Kubernetes hoặc supervisor có thể restart process ngay giữa lúc drain.

### 2.2. Drain không đồng nghĩa đóng mọi TCP socket ngay lập tức

Một HTTP client có thể giữ keep-alive connection và gửi nhiều request trên cùng socket. Một WebSocket hoặc SSE có thể giữ kết nối hàng giờ. LB có thể ngừng chọn node cho connection mới nhưng vẫn cho các kết nối cũ hoàn thành. Một số LB có chính sách connection draining hoặc deregistration delay; một số khác chỉ đổi trạng thái backend.

Do đó phải biết chính sách của LB, proxy, ingress hoặc service mesh đang dùng. Không suy ra rằng trạng thái backend “disabled” tự động đã kết thúc mọi request trên node.

### 2.3. Graceful không có nghĩa là chờ vô hạn

Một request bị treo hoặc một WebSocket client không bao giờ đóng có thể giữ node mãi mãi nếu không có deadline. Graceful shutdown cần:

- Một thời hạn drain được xác định trước.
- Metrics để biết còn công việc nào.
- Cách yêu cầu client hoặc ứng dụng kết thúc kết nối dài hạn.
- Một chính sách xử lý request còn dang dở khi hết deadline.
- Một cách rollback hoặc tiếp tục phục vụ nếu không thể dừng an toàn.

## 3. Mô hình traffic khi có nhiều Tomcat nodes

Giả sử một ứng dụng chạy trên ba node sau load balancer:

~~~mermaid
flowchart TD
    C["Clients"]
    LB["Load balancer / reverse proxy"]
    A["Tomcat A"]
    B["Tomcat B"]
    D["Tomcat C"]
    C --> LB
    LB --> A
    LB --> B
    LB --> D
~~~

Khi cần nâng cấp Tomcat A, mục tiêu là đưa A ra khỏi pool trước, để B và C tiếp tục phục vụ. Sau khi A đã được nâng cấp và kiểm tra, A có thể được đưa lại vào pool. Quy trình tương tự được lặp cho từng node.

~~~mermaid
flowchart LR
    S["A đang nhận traffic"] --> R["Đánh dấu A không Ready"]
    R --> G["LB drain A"]
    G --> W["Chờ request và connection cũ"]
    W --> X["Stop Tomcat A"]
    X --> U["Upgrade / deploy / start"]
    U --> H["Kiểm tra health và readiness"]
    H --> T["Đưa A lại vào pool"]
~~~

### 3.1. Capacity trước khi rút node

Nếu ba node đang chia tải tương đối đều, rút một node làm tải trên hai node còn lại tăng. Trước khi drain, kiểm tra:

- CPU, heap, GC pause và memory headroom.
- Request rate, concurrent requests, p95/p99 latency.
- Connection pool tới database và giới hạn downstream.
- Thread pool và queue của Tomcat.
- WebSocket/SSE sessions và số kết nối dài hạn.
- Các node còn lại có cùng version/configuration và đang healthy không.

Không bắt đầu rolling restart nếu các node còn lại đã gần giới hạn. Có thể cần scale thêm capacity hoặc chuyển traffic theo từng bước nhỏ.

### 3.2. Không drain đồng thời tất cả nodes

Với một cụm nhỏ, drain hai trong ba nodes có thể làm phần còn lại quá tải. Thực hiện từng node, xác minh node trước đã trở lại Ready và pool ổn định rồi mới tiếp tục.

### 3.3. Phân biệt node drain và chuyển phiên bản

Drain một node để restart cùng phiên bản chủ yếu thay đổi trạng thái phục vụ. Blue-green hoặc canary còn thay đổi phiên bản ứng dụng, cấu hình hoặc schema. Khi traffic chuyển sang version mới, phải kiểm tra tương thích dữ liệu và giao thức giữa hai version trong thời gian chúng cùng chạy.

## 4. Chuẩn bị ứng dụng trước khi drain

Tomcat không thể tự hiểu mọi công việc nghiệp vụ của ứng dụng. Một số việc phải được thiết kế trong application.

### 4.1. Có readiness endpoint rõ ràng

Ví dụ ứng dụng cung cấp:

~~~text
GET /internal/ready
200  -> node có thể nhận traffic mới
503  -> node đang drain hoặc dependency chưa sẵn sàng

GET /internal/live
200  -> process còn sống
5xx  -> process không còn hoạt động đúng
~~~

Đường dẫn chỉ là ví dụ. Endpoint readiness nên kiểm tra trạng thái ứng dụng đủ để phục vụ traffic, nhưng không thực hiện query nặng hoặc phụ thuộc vào một thao tác có thể gây quá tải.

Readiness endpoint phải đọc được trạng thái drain do application/service manager quản lý. Ví dụ một cờ trạng thái trong bộ nhớ hoặc một control endpoint được bảo vệ. Không cho client Internet tùy ý gọi endpoint để đưa node vào hoặc ra khỏi pool.

### 4.2. Ngừng nhận công việc nền mới

Nếu ứng dụng có scheduler, message consumer, batch worker hoặc background executor, drain HTTP traffic chưa đủ. Trước khi dừng:

1. Ngừng poll hoặc nhận message mới.
2. Không bắt đầu batch mới.
3. Để job đang chạy hoàn tất trong deadline.
4. Commit/ack message sau khi xử lý thành công.
5. Nếu hết deadline, để message được retry theo semantics của broker.

Không ack message trước khi công việc đã được lưu bền vững. Nếu process bị dừng sau ack nhưng trước khi commit dữ liệu, công việc có thể bị mất.

### 4.3. Idempotency và retry

Client có thể không biết request đã hoàn tất hay chưa khi socket bị đóng. Với POST tạo đơn hàng, thanh toán hoặc tác vụ có side effect, hãy dùng idempotency key, transaction boundary và retry policy. Không khuyến khích client retry mù mọi POST sau 502.

### 4.4. Lưu trạng thái cần thiết ngoài heap node

Session hoặc công việc nghiệp vụ quan trọng không nên chỉ tồn tại trong bộ nhớ của một node nếu hệ thống cần chuyển traffic. Có thể dùng shared database, distributed cache hoặc session replication theo kiến trúc. Việc chuyển session phải được kiểm thử thực tế; không giả định mọi object trong HttpSession đều có thể serialize hoặc tương thích giữa các phiên bản WAR.

## 5. Kiểm tra session affinity và sticky sessions

Sticky session khiến LB tiếp tục gửi một client về node đã tạo session. Điều này hữu ích khi session state nằm trong bộ nhớ node, nhưng làm drain lâu hơn.

### 5.1. Điều gì xảy ra khi node bị disabled?

Một số LB ngừng tạo session mới trên node nhưng vẫn giữ các client có cookie/JSESSIONID gắn với node đó. Client có session hợp lệ có thể tiếp tục được gửi về node cũ. Điều này giúp session không mất ngay, nhưng có thể khiến drain kéo dài.

### 5.2. Lựa chọn chiến lược session

| Chiến lược | Ưu điểm | Rủi ro/cần kiểm tra |
|---|---|---|
| Sticky session, không replication | Đơn giản, ít network calls | Client phải chờ session hết hạn hoặc reconnect; node mất đột ngột có thể mất state |
| Session replication | Có thể failover session | Serialization, replication lag, version compatibility |
| External session store | Tách state khỏi node | Latency, availability và schema compatibility của store |
| Stateless application | Dễ chuyển traffic | Token/claims vẫn cần expiry/revocation và bảo vệ |

### 5.3. Không xóa toàn bộ sessions chỉ để drain nhanh

Invalidating tất cả sessions có thể làm người dùng bị logout, mất giỏ hàng hoặc mất tiến trình đang làm. Chỉ expire/invalidate session theo chính sách đã được thiết kế và thông báo; không dùng Manager expire sessions như một cách drain mặc định.

### 5.4. JSESSIONID và route suffix

Trong một số cấu hình cluster, session ID có thể có route suffix, ví dụ node route. LB sử dụng route để chọn backend. Khi chuyển node, phải hiểu cách route được cập nhật và cách client nhận cookie mới. Đừng tự sửa JSESSIONID hoặc strip route bằng proxy nếu chưa hiểu session manager/cluster behavior.

### 5.5. LoadBalancerDrainingValve có phạm vi hẹp

Tomcat có LoadBalancerDrainingValve dành cho một tình huống cụ thể của AJP-based load balancers như mod_jk hoặc mod_proxy_ajp: node đã ở trạng thái disabled/draining nhưng LB vẫn gửi request có session ID cũ không còn hợp lệ. Valve có thể loại bỏ session cookie/URL parameter rồi redirect để LB chọn node khác.

Valve này không phải một cơ chế drain tổng quát cho mọi HTTP reverse proxy hoặc mọi LB. Chỉ cấu hình khi kiến trúc thực sự sử dụng giao thức/tích hợp được tài liệu hỗ trợ. Nếu dùng, đặt Valve trước các authentication Valves theo hướng dẫn chính thức, vì redirect phải xảy ra trước khi authentication layer tạo session mới.

## 6. Xử lý HTTP requests đang chạy

### 6.1. Request đồng bộ

Request đồng bộ thường kết thúc khi Servlet trả response. Trong giai đoạn drain:

- Không gửi request mới tới node.
- Cho request đang xử lý hoàn tất trong deadline.
- Theo dõi thời gian xử lý dài bất thường.
- Xác định request có transaction đang mở.
- Không dừng database connection hoặc executor khi request vẫn cần chúng.

### 6.2. Request upload/download dài

Upload file hoặc download lớn có thể kéo dài hơn request thông thường. Cần quyết định:

- Có cho phép upload đang chạy hoàn tất không?
- Client có thể resume upload/download không?
- LB timeout có đủ dài không?
- Dữ liệu tạm được ghi ở local disk hay shared storage?
- Nếu node bị dừng giữa upload, file tạm có được cleanup không?

Không giảm timeout của Connector xuống quá ngắn ngay trước khi drain; thay đổi đó có thể làm request hiện tại thất bại.

### 6.3. Servlet asynchronous processing

Một request gọi startAsync() có thể tiếp tục sau khi Servlet thread ban đầu đã được trả về pool. Chỉ nhìn số request threads active có thể khiến bạn tưởng node đã idle trong khi AsyncContext vẫn đang hoạt động.

Ứng dụng cần quản lý danh sách async operations hoặc cung cấp metric cho chúng. Khi drain:

1. Ngừng tạo async work mới.
2. Chờ callback/AsyncContext hoàn tất.
3. Nếu deadline tới, gọi complete/error theo semantics của ứng dụng.
4. Đảm bảo callback không ghi vào resource đã đóng.

### 6.4. Scheduled tasks và executor do ứng dụng tạo

Một ExecutorService do ứng dụng tạo có thể không thuộc Tomcat Connector thread pool. Cần quản lý lifecycle trong ServletContextListener hoặc framework lifecycle:

~~~java
import java.util.concurrent.TimeUnit;

executor.shutdown();
if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
    executor.shutdownNow();
}
~~~

Đây là ví dụ quản lý executor trong application. Thời gian chờ và hành vi interrupt phải phù hợp với từng task; shutdownNow() chỉ gửi interrupt, không đảm bảo mọi task dừng ngay. Không gọi nó khi chưa biết task có thể rollback hoặc đóng tài nguyên an toàn hay không.

## 7. Xử lý WebSocket và Server-Sent Events

HTTP drain đơn thuần thường không kết thúc các kết nối lâu dài.

### 7.1. WebSocket

WebSocket connection tồn tại qua nhiều message sau handshake. Khi node chuẩn bị dừng:

1. Đưa node ra khỏi lựa chọn cho handshake mới ở LB.
2. Ứng dụng phát thông báo server đang bảo trì nếu protocol cho phép.
3. Client lưu trạng thái cần thiết và chuẩn bị reconnect.
4. Server đóng session theo close code/reason phù hợp.
5. Client reconnect tới pool còn hoạt động và xác thực lại.

Close code 1001 (Going Away) thường phù hợp khi endpoint/server đang rời đi. Ứng dụng cần bảo đảm message chưa được xác nhận không bị mất hoặc được client gửi lại an toàn.

### 7.2. SSE

SSE là HTTP response stream dài hạn. Khi drain, ứng dụng có thể gửi một event báo reconnect/maintenance rồi kết thúc response. Client EventSource thường tự reconnect, nhưng phải kiểm tra retry delay, Last-Event-ID và khả năng phát lại event từ nguồn dữ liệu.

### 7.3. Heartbeat và idle timeout

LB/proxy có thể đóng kết nối idle trước khi Tomcat shutdown. Kiểm tra timeout của từng tầng và heartbeat interval. Khi toàn cluster restart, reconnect đồng loạt có thể tạo spike; dùng exponential backoff và jitter ở client.

### 7.4. WebSocket/SSE không nên làm node chờ vô hạn

Một kết nối lâu dài có thể không bao giờ tự kết thúc. Phải có thời hạn tối đa, thông điệp drain và client behavior rõ ràng. Nếu ứng dụng không có cơ chế reconnect hoặc phục hồi state, cần đưa rủi ro mất kết nối vào maintenance plan.

## 8. Chuyển traffic tại load balancer

Load balancer là nơi chính để quyết định node nào nhận traffic mới. Tomcat không thể tự thay đổi trạng thái pool của mọi LB.

### 8.1. Trình tự chung

1. Xác nhận các backend còn lại đủ capacity và healthy.
2. Chuyển readiness của node sắp dừng sang false hoặc dùng API/admin action của LB.
3. Đặt backend ở chế độ drain/disabled theo đúng sản phẩm.
4. Xác minh LB không còn chọn node cho request/kết nối mới.
5. Giữ các kết nối hiện có theo connection draining policy.
6. Theo dõi active requests, sessions, connections và error rate.
7. Khi đã đạt điều kiện drain, mới bắt đầu Tomcat stop.

### 8.2. Health check không phải lúc nào cũng là drain

Một LB có thể loại backend khi health check fail, nhưng cũng có thể đánh dấu node unhealthy rồi đóng kết nối hiện có ngay. Một số hệ thống có chế độ drain riêng để ngừng phân phối mới và giữ kết nối đang tồn tại.

Đọc tài liệu LB để biết:

- Drain/disable có ảnh hưởng connection hiện tại không?
- Sticky sessions được xử lý thế nào?
- Health check propagation mất bao lâu?
- Deregistration delay tối đa bao nhiêu?
- Khi hết delay, LB đóng socket hay chỉ ngừng chọn backend?
- Có hỗ trợ graceful reload hoặc runtime API không?

### 8.3. Không dùng lệnh giả định cho mọi load balancer

Tên trạng thái có thể là drain, disabled, maintenance, out of rotation hoặc deregister. Không copy một lệnh HAProxy/Nginx/Cloud LB sang sản phẩm khác. Dùng API, CLI hoặc console của hệ thống thực tế và ghi lại kết quả xác nhận.

### 8.4. Ví dụ cụ thể với HAProxy Runtime API

Nếu môi trường dùng HAProxy và đã cấu hình admin socket cục bộ có quyền truy cập hạn chế, có thể chuyển backend server sang drain:

~~~sh
echo "set server orders_pool/orders_a state drain" |
  socat stdio /var/run/haproxy/admin.sock
~~~

orders_pool/orders_a là tên backend/server minh họa; thay bằng tên đúng trong cấu hình đang chạy. Admin socket path cũng phải lấy từ cấu hình thực tế.

Kiểm tra trạng thái/counters:

~~~sh
echo "show stat" | socat stdio /var/run/haproxy/admin.sock
~~~

Quan sát số session/connection hiện tại của server trong thống kê và so sánh theo thời gian. Khi đã nâng cấp, kiểm tra node sẵn sàng rồi mới đưa trở lại:

~~~sh
echo "set server orders_pool/orders_a state ready" |
  socat stdio /var/run/haproxy/admin.sock
~~~

Trong HAProxy, trạng thái drain loại server khỏi lựa chọn cân bằng tải thông thường nhưng vẫn duy trì health checks và có thể tiếp tục chấp nhận một số persistent connections theo cơ chế persistence. Vì vậy, cần kiểm tra sticky/persistent behavior và số session còn lại; nếu cần chặn hoàn toàn traffic thì trạng thái maintenance có semantics khác và có thể cắt luồng đang tồn tại.

Runtime API thay đổi trạng thái trong bộ nhớ HAProxy, không tự cập nhật file cấu hình trên đĩa. Automation/reload sau đó có thể khôi phục trạng thái theo cấu hình. Hãy đồng bộ desired state vào quy trình vận hành và bảo vệ admin socket; không mở socket quản trị ra mạng không tin cậy.

### 8.5. Traffic shifting theo trọng số

Khi chuyển sang pool version mới, có thể tăng tỷ lệ traffic từng bước, ví dụ:

| Giai đoạn | Pool cũ | Pool mới | Điều kiện |
|---|---:|---:|---|
| Baseline | 100% | 0% | Ghi nhận SLO và metrics |
| Canary | 95% | 5% | Error/latency/CPU trong ngưỡng |
| Mở rộng | 75% | 25% | Business checks và dependency ổn định |
| Mở rộng tiếp | 50% | 50% | Không có regression |
| Cutover | 0% | 100% | Đạt thời gian quan sát và rollback ready |

Đây là tỷ lệ minh họa, không phải công thức bắt buộc. Với workload nhạy cảm hoặc ít traffic, cần thiết kế tỷ lệ và thời gian quan sát khác.

### 8.6. Tránh chuyển traffic khi schema chưa tương thích

Nếu version mới đã thay đổi database schema, message format hoặc session serialization, old/new pools có thể không chạy song song. Dùng expand-and-contract migration:

1. Thêm schema mới theo cách version cũ vẫn đọc/ghi được.
2. Deploy ứng dụng mới tương thích cả schema cũ và mới.
3. Chuyển traffic và quan sát.
4. Sau khi không còn node cũ, mới loại bỏ cột/API cũ.

Không cutover toàn bộ chỉ vì health endpoint trả 200.

## 9. Tomcat Connector pause và resume

Tomcat Connector có các thao tác lifecycle pause() và resume(). Chúng có thể được điều khiển qua JMX hoặc từ code quản trị có quyền phù hợp. Đây là công cụ ở tầng Tomcat, không thay thế trạng thái drain của load balancer.

### 9.1. Khi nào cân nhắc pause?

- Cần ngăn Connector tiếp tục nhận traffic trong một quy trình vận hành đã kiểm soát.
- Cần tạm dừng một Connector riêng biệt mà không tắt toàn bộ Server.
- Cần phối hợp với LB drain và đo trạng thái request/connection.

### 9.2. Pause không phải nút “đảm bảo mọi request hoàn tất”

API mô tả thao tác pause/resume của Connector, nhưng ứng dụng không nên suy luận rằng mọi loại request, keep-alive, async, WebSocket hoặc SSE đều đã được drain chỉ vì gọi pause thành công. Hành vi thực tế phụ thuộc protocol handler và trạng thái connection. Phải kiểm thử trên đúng Tomcat version và Connector đang dùng.

### 9.3. Gọi qua JMX

Tomcat đăng ký các thành phần lifecycle thành MBeans. Có thể dùng JMX client hoặc JMXProxyServlet được bảo vệ để truy vấn MBean và gọi operation.

Mẫu lệnh JMXProxy:

~~~text
GET /manager/jmxproxy/?invoke=BEANNAME&op=pause&ps=
GET /manager/jmxproxy/?invoke=BEANNAME&op=resume&ps=
~~~

BEANNAME phải lấy từ JMX query trên đúng instance, không đoán tên ObjectName. Manager JMX Proxy yêu cầu quyền quản trị thích hợp. Chỉ cho phép truy cập từ management network/loopback, bảo vệ bằng authentication và TLS, không public endpoint này ra Internet.

### 9.4. Trình tự điều khiển

1. Đưa node ra khỏi LB pool.
2. Xác nhận LB đã ngừng chọn node.
3. Kiểm tra active requests/long-lived connections.
4. Nếu quy trình yêu cầu, gọi Connector.pause() qua kênh quản trị.
5. Theo dõi metrics và logs.
6. Sau khi xác nhận điều kiện dừng, stop Tomcat.
7. Nếu hủy kế hoạch, gọi resume() và kiểm tra traffic phục hồi trước khi đưa node lại vào LB.

### 9.5. Không pause Connector trước khi LB được cập nhật mà không có kế hoạch

Nếu LB vẫn coi node healthy và tiếp tục gửi request, pause có thể làm client nhận lỗi hoặc khiến LB đánh dấu backend fail. Trong rolling maintenance, thao tác LB drain thường phải diễn ra trước.

## 10. Cấu hình gracefulStopAwaitMillis trong Tomcat 10.1

Tomcat 10.1 có thuộc tính gracefulStopAwaitMillis trên StandardService. Khi dừng Service, Tomcat có thể yêu cầu các protocol handlers đóng server socket theo cách graceful và chờ các connections đóng trước khi dừng container hierarchy.

### 10.1. Điều kiện quan trọng: bindOnInit

Thuộc tính này chỉ áp dụng cho Connectors cấu hình bindOnInit="false". Mặc định bindOnInit là true. Với bindOnInit=true, socket được bind lúc Connector init và unbind khi destroy; với false, socket được bind lúc start và unbind lúc stop.

Do đó, chỉ thêm gracefulStopAwaitMillis vào Service mà giữ nguyên Connector bindOnInit mặc định không tự kích hoạt thời gian chờ như mong đợi.

### 10.2. Ví dụ cấu hình

Đây là fragment minh họa; giữ nguyên các Engine/Host/Realm/Valve và Connector attributes phù hợp môi trường:

~~~xml
<Service name="Catalina" gracefulStopAwaitMillis="30000">
    <Connector
        port="8080"
        protocol="HTTP/1.1"
        bindOnInit="false"
        connectionTimeout="20000"
        keepAliveTimeout="10000" />

    <Engine name="Catalina" defaultHost="localhost">
        <!-- Host and application configuration -->
    </Engine>
</Service>
~~~

Trong ví dụ, Service chờ tối đa 30 giây để connections đóng. Đây là timeout minh họa, phải căn cứ vào request duration, LB drain delay và thời hạn của orchestrator/service manager.

Nếu không khai báo gracefulStopAwaitMillis, mặc định là 0; giá trị bằng 0 hoặc nhỏ hơn có nghĩa không chờ. Chỉ tăng giá trị sau khi đã kiểm thử drain trên đúng protocol handler và workload.

### 10.3. Điều gì xảy ra khi hết thời gian?

Nếu connections chưa đóng hết khi hết gracefulStopAwaitMillis, quá trình stop tiếp tục. Đây là deadline, không phải bảo đảm rằng mọi request đã thành công. Cần ghi nhận connections còn lại và xác định loại công việc bị giữ.

### 10.4. Không đặt timeout vô hạn

Một connection treo, WebSocket không đóng hoặc client không gửi FIN có thể khiến drain không kết thúc. Dùng thời hạn có giới hạn và cơ chế xử lý riêng cho long-lived sessions.

### 10.5. Không nhầm với connectionTimeout

connectionTimeout kiểm soát thời gian Connector chờ request line sau khi accept connection. keepAliveTimeout kiểm soát thời gian chờ request kế tiếp trên keep-alive connection. gracefulStopAwaitMillis là thời gian Service chờ connections đóng trong lúc stop. Ba giá trị giải quyết ba việc khác nhau.

### 10.6. Cấu hình này không thay thế LB drain

gracefulStopAwaitMillis không tự cập nhật backend state, không chuyển sticky sessions, không phát thông báo cho WebSocket clients và không kiểm tra readiness. Hãy drain tại LB trước, sau đó dùng thời gian chờ của Tomcat như một lớp bảo vệ bổ sung.

## 11. Dừng Tomcat qua lifecycle/service manager

### 11.1. Linux chạy bằng catalina.sh

Nếu Tomcat được chạy theo shell scripts và shutdown port đang bật, lệnh stop chuẩn:

~~~sh
CATALINA_HOME=/opt/tomcat
CATALINA_BASE=/srv/tomcat/orders
export CATALINA_HOME CATALINA_BASE
"$CATALINA_HOME/bin/catalina.sh" stop
~~~

Lệnh gửi shutdown command theo cấu hình Server. Đảm bảo chạy đúng user, CATALINA_BASE và instance. Không gửi shutdown command tới một Tomcat khác cùng host.

### 11.2. Linux chạy bằng systemd

~~~sh
systemctl status tomcat-orders.service
systemctl show tomcat-orders.service -p ExecStart -p ExecStop -p TimeoutStopUSec -p KillSignal
systemctl stop tomcat-orders.service
systemctl status tomcat-orders.service
~~~

Tên unit là ví dụ. Đọc unit thực tế để biết ExecStop gọi catalina.sh stop, Commons Daemon hay gửi signal. TimeoutStopSec/TimeoutStopUSec phải đủ cho drain deadline cộng thời gian cleanup. Nếu timeout quá ngắn, systemd có thể chuyển sang kill theo policy của unit.

### 11.3. Windows Service

Tomcat Windows Service thường được quản lý bởi Apache Commons Daemon/Procrun. Xác minh tên service và StopTimeout. Lệnh ví dụ:

~~~powershell
Get-Service -Name TomcatOrders
Stop-Service -Name TomcatOrders
Get-Service -Name TomcatOrders
~~~

Tên TomcatOrders là ví dụ. Chỉ dừng đúng service đã xác nhận thuộc node đang drain. Kiểm tra Procrun StopTimeout và logs để biết service đã thoát graceful hay bị timeout.

### 11.4. Shutdown port

Server.port trong server.xml là cổng nhận shutdown command. Nếu đặt port="-1", shutdown port bị vô hiệu. Cấu hình này phù hợp với một số service managers, nhưng catalina.sh/catalina.bat stop chuẩn không thể dùng shutdown port để dừng instance.

Trước khi thay đổi shutdown port, xác minh cơ chế stop/start của service manager. Không mở shutdown port ra mạng ngoài; giữ ở loopback hoặc tắt khi lifecycle manager không cần nó.

### 11.5. Không dùng force kill làm bước mặc định

kill -9, taskkill /F hoặc Stop-Process -Force bỏ qua shutdown hooks và application cleanup. Chỉ dùng theo incident policy khi process thực sự không thể kết thúc và người vận hành đã chấp nhận hậu quả. Trước đó hãy thu thread dump/logs, xác định request/job đang giữ process và áp dụng deadline.

## 12. Thiết kế thời hạn drain

Thời hạn tổng phải bao phủ các bước, không chỉ thời gian Tomcat chờ.

Ví dụ một ngân sách thời gian:

| Giai đoạn | Thời gian minh họa |
|---|---:|
| LB propagation và xác nhận ngừng chọn node | 10 giây |
| Chờ HTTP requests ngắn hoàn tất | 20 giây |
| Chờ request nghiệp vụ dài/async | 30 giây |
| Đóng WebSocket/SSE theo protocol | 15 giây |
| Tomcat Service graceful wait | 30 giây |
| Process cleanup và xác minh | 10 giây |

Các giai đoạn có thể chạy chồng lấn tùy hệ thống. Bảng là ví dụ để thiết kế deadline, không phải cấu hình khuyến nghị chung.

### 12.1. Timeout lồng nhau

Nếu LB deregistration delay là 60 giây nhưng systemd TimeoutStopSec chỉ 30 giây, process có thể bị kill trước khi LB kết thúc drain. Nếu orchestrator terminationGracePeriodSeconds ngắn hơn application shutdown window, application hook không có đủ thời gian.

Xếp thứ tự hợp lý:

~~~text
Orchestrator termination grace
    >= LB drain window
     + application/Tomcat graceful wait
     + process cleanup margin
~~~

Tổng thời gian thực tế phải phù hợp với cách orchestrator thực hiện preStop, readiness propagation và signal delivery. Không cộng máy móc nếu các giai đoạn chạy song song; hãy đo bằng thử nghiệm.

### 12.2. Grace period không thể lớn hơn mọi timeout bên ngoài một cách tùy tiện

Client, proxy, LB và orchestrator đều có timeout riêng. Nếu request nghiệp vụ có thể kéo dài 10 phút nhưng LB chỉ giữ connection 1 phút, tăng gracefulStopAwaitMillis lên 10 phút không ngăn LB đóng connection. Phải đồng bộ contract và timeout ở các tầng.

### 12.3. Deadline và force policy

Khi hết deadline:

- Nếu còn một số request an toàn để chờ thêm, đánh giá tác động tới SLO và node capacity.
- Nếu request đang giữ transaction, xác định commit/rollback state.
- Nếu WebSocket còn mở, gửi close/reconnect signal nếu có thể.
- Nếu process bị kẹt, thu thread dump và logs trước escalation.
- Không kéo dài vô hạn chỉ vì active connection count chưa về 0.

## 13. Quan sát tiến trình drain

Không chỉ dựa vào một health endpoint. Cần xem trạng thái ở LB, Tomcat và application.

### 13.1. Chỉ số tại load balancer

- Backend state: active, draining, disabled hoặc deregistered.
- Số request mới được chọn vào node.
- Số active connections và in-flight requests.
- Số sticky-session requests còn quay lại node.
- Connection close/timeout/reset.
- Upstream 5xx/502/503 và retry rate.

### 13.2. Chỉ số tại Tomcat

- Connector currentThreadCount/currentThreadsBusy.
- GlobalRequestProcessor requestCount, errorCount, processingTime, bytesReceived/bytesSent.
- Connector connection count và protocol-specific metrics.
- Executor activeCount/queueSize nếu dùng shared Executor.
- JVM heap/non-heap, GC pause, CPU và thread count.
- Application active requests, async operations và background jobs.

Tên/khả năng metrics phụ thuộc JMX exporter, monitoring agent và Tomcat version. Kiểm tra đúng MBeans/attributes trên instance thực tế.

### 13.3. Chỉ số ứng dụng

- Request đang chạy theo route và thời gian.
- Transaction đang mở và transaction rollback.
- Upload/download đang hoạt động.
- AsyncContext đang chờ.
- WebSocket/SSE active sessions.
- Message queue consumer in-flight/unacked.
- Scheduled/batch jobs đang chạy.
- Session count và session creation rate.

### 13.4. Access logs

Access log giúp biết request cuối cùng từ client/LB tới node và response status. Có thể bổ sung request ID, node identity và duration theo policy. Không ghi token, cookie, body nhạy cảm hoặc session ID nguyên vẹn nếu không cần.

### 13.5. Xác nhận node không còn nhận request mới

Sau khi LB chuyển node sang drain:

1. Kiểm tra backend state trên LB.
2. Quan sát request rate theo node giảm về 0 hoặc chỉ còn traffic được phép.
3. So access logs với request IDs mới.
4. Gửi một probe management được kiểm soát nếu cần, không dùng public health endpoint làm phép thử traffic routing.
5. Kiểm tra sticky sessions và long-lived connections còn tồn tại.

## 14. Thực hành rolling restart một node

Giả sử có ba nodes orders-a, orders-b, orders-c sau LB. Mục tiêu là nâng cấp orders-a trước.

### Bước 1. Ghi baseline

Ghi lại:

- Tomcat/JDK/WAR versions.
- Node IDs, LB pool và health status.
- Traffic rate, p95/p99 latency, 5xx.
- Active sessions/connections.
- Capacity của orders-b và orders-c.
- Phiên bản cấu hình và rollback artifact.

### Bước 2. Xác minh pool còn lại đủ capacity

Kiểm tra orders-b và orders-c đang healthy, kết nối database/message broker còn headroom. Nếu không đủ capacity, scale thêm hoặc hoãn restart.

### Bước 3. Đưa orders-a vào drain

Đặt backend state theo LB, hoặc chuyển readiness false nếu LB sử dụng readiness đó. Chờ config propagation và xác minh không có request mới được chọn vào orders-a.

### Bước 4. Chờ request và connection

Theo dõi HTTP, async, upload/download, WebSocket, SSE, session affinity và background jobs. Gửi thông điệp maintenance/reconnect nếu application hỗ trợ.

### Bước 5. Xác nhận điều kiện stop

Điều kiện có thể gồm:

- Không còn request nghiệp vụ đang chạy.
- Active HTTP connections đã về ngưỡng chấp nhận.
- WebSocket/SSE đã đóng hoặc được chuyển reconnect.
- Job/message consumer đã dừng nhận việc mới.
- Transaction và resource pool không có operation chưa xử lý.
- LB vẫn giữ node ở trạng thái drain.

### Bước 6. Stop Tomcat

Dùng catalina.sh stop, systemd hoặc Windows Service theo cách node được quản lý. Cho process thời gian cleanup đã thiết kế. Không force kill khi chưa hết deadline và chưa thu bằng chứng.

### Bước 7. Upgrade/deploy

Thay distribution/WAR/config theo release procedure. Kiểm tra quyền file, CATALINA_BASE, JDK, secrets, ports, JNDI resources và các cấu hình node-specific.

### Bước 8. Start và warm up

Khởi động Tomcat, chờ startup hoàn tất, kiểm tra logs. Gọi readiness, kiểm tra database/JNDI, cache, authentication, JSP/JSTL và WebSocket endpoint. Nếu có warm-up, giới hạn load để không làm quá tải node mới.

### Bước 9. Canary traffic

Đưa một phần traffic nhỏ vào node mới nếu LB hỗ trợ. Theo dõi 5xx, latency, thread/heap, DB connections và business transactions. Đừng đưa 100% ngay sau một lần curl 200.

### Bước 10. Đưa node về pool

Khi đạt acceptance criteria, đánh dấu node healthy/active. Xác minh traffic thực sự tới node mới và metrics ổn định.

### Bước 11. Tiếp tục node kế tiếp

Chỉ drain orders-b khi orders-a đã hoạt động ổn định và pool còn đủ capacity. Lặp lại từng node.

## 15. Thực hành blue-green traffic cutover

Blue-green dùng hai pool:

~~~text
Blue  = pool version hiện tại
Green = pool version mới
~~~

Quy trình:

1. Deploy Green và chạy smoke/integration tests mà chưa nhận traffic người dùng.
2. Xác nhận database/schema tương thích với Blue trong thời gian song song.
3. Chuyển một tỷ lệ nhỏ traffic sang Green.
4. Theo dõi SLO và business metrics.
5. Tăng tỷ lệ theo từng bước.
6. Khi Green nhận toàn bộ traffic và ổn định, drain Blue.
7. Giữ Blue có thể khôi phục trong rollback window.
8. Sau khi hết rollback window, mới cleanup Blue và contract schema cũ.

### 15.1. Session và WebSocket trong blue-green

Session được tạo trên Blue có thể không đọc được trên Green nếu session store hoặc serialized classes không tương thích. WebSocket connections đã handshake với Blue vẫn gắn với node Blue tới khi đóng. Cần chiến lược:

- Shared/external session store có schema tương thích.
- Client reconnect và khôi phục state.
- Message schema backward/forward compatible.
- LB stickiness và routing rules trong giai đoạn song song.

### 15.2. Khi rollback

Nếu Green lỗi, chuyển traffic về Blue theo LB. Không cần restart toàn bộ Blue nếu nó vẫn healthy. Giữ Green ngoài pool để điều tra, lưu logs/metrics và artifact checksum. Nếu database đã thay đổi schema, rollback application phải tương thích schema mới; tránh hạ schema ngay khi chưa biết data đã được ghi theo format mới hay chưa.

## 16. Kubernetes: preStop, readiness và termination grace

Trong Kubernetes, Pod termination có thể kích hoạt readiness changes, preStop hook và gửi termination signal tới container. Thứ tự/thời gian chính xác phụ thuộc kubelet, endpoint propagation và cấu hình Pod.

Ví dụ minh họa:

~~~yaml
spec:
  terminationGracePeriodSeconds: 90
  containers:
    - name: tomcat
      image: example/orders-tomcat:release
      lifecycle:
        preStop:
          exec:
            command:
              - /opt/app/bin/drain-and-wait.sh
~~~

Đây là fragment, không phải manifest hoàn chỉnh. Script cần:

1. Đánh dấu application readiness false.
2. Chờ EndpointSlice/LB propagation trong khoảng giới hạn.
3. Chờ active requests và long-lived connections theo policy.
4. Kết thúc trước khi hết terminationGracePeriodSeconds.

### 16.1. Tránh preStop sleep cố định mà không kiểm tra trạng thái

Một lệnh sleep 30 giây có thể quá ngắn khi endpoint propagation chậm hoặc lãng phí thời gian khi node đã drain xong. Nên poll trạng thái readiness/active requests với deadline và log lý do thoát.

### 16.2. Signal và process

Container entrypoint phải truyền signal tới JVM/Tomcat process chính (exec form hoặc init phù hợp). Nếu shell wrapper giữ PID 1 và không forward signal, Tomcat có thể không nhận SIGTERM như mong đợi.

### 16.3. terminationGracePeriodSeconds

Giá trị phải lớn hơn thời gian drain + shutdown + cleanup. Khi hết grace period, kubelet có thể gửi SIGKILL. Kiểm tra preStop execution time nằm trong grace period và không cộng thêm thời gian một cách sai lầm.

### 16.4. Pod disruption budget

PodDisruptionBudget giúp giới hạn số Pods bị gián đoạn tự nguyện trong một số hoạt động eviction. Nó không thay thế readiness, capacity checks, application drain hoặc xử lý long-lived connections.

## 17. Docker và service managers

### 17.1. Docker stop timeout

Docker stop gửi signal dừng tới container và chờ timeout trước khi force kill. Cần xác minh entrypoint, signal được JVM nhận, shutdown hooks và timeout. Nếu process không phải PID 1 hoặc wrapper không forward signal, graceful shutdown có thể không chạy.

### 17.2. Compose rolling maintenance

Compose trên một host không tự tạo một LB có drain semantics đầy đủ. Nếu dùng reverse proxy phía trước, cần điều khiển proxy/backend state trước khi docker stop. Không dùng docker compose down cho cả stack khi chỉ muốn thay một Tomcat node.

### 17.3. systemd TimeoutStopSec

Đặt TimeoutStopSec phù hợp với tổng shutdown deadline. Nếu unit gọi catalina.sh stop, script và service manager phải phối hợp đúng; nếu unit gửi SIGTERM, xác minh Tomcat JVM xử lý signal theo cách mong muốn.

### 17.4. Windows Procrun StopTimeout

Procrun có StopTimeout để chờ service thoát graceful. Đảm bảo timeout đủ dài và StopMethod/StopMode phù hợp với cách service được cài đặt. Ghi logs của Commons Daemon và Tomcat để phân biệt lỗi service wrapper với lỗi ứng dụng.

## 18. Failure scenarios và cách xử lý

| Tình huống | Dấu hiệu | Hành động |
|---|---|---|
| LB vẫn gửi request mới | Request rate không giảm | Kiểm tra backend state, health propagation, sticky sessions |
| Drain kéo dài | Active connections không giảm | Phân loại HTTP keep-alive, WebSocket, SSE, upload, async |
| Request bị 502 khi drain | LB đóng socket quá sớm hoặc backend stop sớm | So drain delay, timeout và shutdown sequence |
| Session mất sau chuyển node | Người dùng logout hoặc mất state | Kiểm tra stickiness, replication/store, session serialization |
| WebSocket reconnect storm | Nhiều client reconnect cùng lúc | Backoff/jitter, gradual node rotation, close signaling |
| Node khác quá tải | CPU/p99/5xx tăng sau khi rút node | Dừng rollout, đưa traffic/capacity về cân bằng |
| Tomcat không stop | Thread/job/socket còn sống | Thread dump, JMX, application executor và deadline |
| systemd force-kill | Service timeout trước Tomcat cleanup | Tăng/điều chỉnh TimeoutStopSec, sửa ExecStop |
| Node mới không Ready | Health dependency fail | Giữ ngoài pool, kiểm tra startup logs/config/JNDI |
| Rollback lỗi | Schema/protocol mới không tương thích | Dùng backward-compatible migration và rollback artifact |
| Shutdown port không hoạt động | catalina.sh stop không dừng | Kiểm tra Server.port=-1 và service manager |
| Một Connector vẫn nhận traffic | Chỉ drain HTTP nhưng AJP/HTTPS còn mở | Inventory tất cả Connectors/LB paths |

### 18.1. Request đang xử lý lâu bất thường

Kiểm tra access log, request URI đã làm sạch, thread dump, database query, external HTTP call và lock contention. Xác định request có thể kết thúc tự nhiên, cần cancel hay cần tiếp tục chờ. Không interrupt mọi thread cùng lúc; thread có thể đang giữ transaction hoặc tài nguyên.

### 18.2. Connection count không về zero

Phân loại connection:

- Keep-alive idle.
- HTTP/2 multiplexed connections.
- WebSocket.
- SSE.
- Client upload/download.
- Connection đang đọc request body.
- Connection từ health checks/monitoring.

Đặt keepAliveTimeout hợp lý cho workload và policy. Đừng hạ timeout ngay trong maintenance nếu chưa biết tác động tới client.

### 18.3. Một số request vẫn tới node đã drain

LB có thể có propagation delay, sticky sessions hoặc client đang dùng connection đã mở. Kiểm tra request timestamps và nguồn gửi. Nếu LB dùng connection reuse tới backend, cần xem backend connection pool/connection draining behavior của LB.

### 18.4. Node đã stop nhưng client còn nhận response cũ

Client hoặc proxy có thể retry tới node khác, cache response hoặc giữ connection. Correlate request ID, backend node ID và version để xác định response tới từ đâu. Không dùng một response 200 đơn lẻ làm bằng chứng node cũ vẫn nhận traffic.

## 19. Rollback và quyết định dừng rollout

### 19.1. Điều kiện dừng rollout

- Error rate vượt ngưỡng.
- p95/p99 latency tăng kéo dài.
- Database pool exhaustion hoặc downstream throttling.
- Readiness fail trên node mới.
- WebSocket/SSE disconnect vượt ngưỡng.
- Session errors hoặc authentication failures tăng.
- Node còn lại thiếu capacity.

### 19.2. Rollback trước khi stop node cũ

Nếu node cũ vẫn đang chạy và healthy, có thể đưa traffic về node cũ theo LB. Không cần stop node cũ cho đến khi phiên bản mới được xác minh. Nếu node cũ đã stop, khởi động lại với artifact/config cũ và xác minh readiness trước khi rejoin.

### 19.3. Không rollback schema một cách mù quáng

Nếu version mới đã ghi dữ liệu vào schema mới, rollback code có thể không đọc được. Dùng migration expand/contract và backup/restore plan đã được kiểm thử. Giữ compatibility layer trong khoảng thời gian hai version cùng tồn tại.

### 19.4. Sau rollback

Giữ node lỗi ngoài LB, thu logs/thread dump/metrics, so config và artifact checksum, tạo incident record. Không tự động re-enable một node chỉ vì process đã start.

## 20. Bài thực hành staging: graceful shutdown có kiểm chứng

Thực hành trong môi trường test có ít nhất hai Tomcat nodes hoặc một LB giả lập. Không cố tình dừng node production để học quy trình.

### Bài 1. Đo baseline

1. Chạy hai Tomcat nodes với cùng WAR.
2. Đưa cả hai vào LB pool.
3. Gửi tải HTTP đều và tạo một số session.
4. Ghi request rate, latency, 5xx, active connections và session counts.

**Tiêu chí:** xác định được node ID trong logs và biết cách quan sát traffic phân phối.

### Bài 2. Drain một node

1. Chọn node A.
2. Đặt readiness false hoặc chuyển A sang drain state trên LB.
3. Xác nhận request mới được gửi tới node B.
4. Giữ một HTTP request test có thời gian xử lý dài.
5. Quan sát request A hoàn tất và connection count giảm.

**Tiêu chí:** node A không còn nhận công việc mới, request đang chạy được xử lý theo policy.

### Bài 3. Kiểm tra keep-alive

1. Dùng client giữ HTTP keep-alive.
2. Đưa node vào drain.
3. Gửi request tiếp theo trên cùng client connection.
4. Quan sát LB và Tomcat xử lý connection đã tồn tại.

**Tiêu chí:** hiểu LB drain có ảnh hưởng thế nào tới connection đã mở và request kế tiếp.

### Bài 4. Kiểm tra WebSocket/SSE

1. Mở WebSocket/SSE connection tới node A.
2. Drain A khỏi LB.
3. Gửi maintenance signal hoặc đóng connection theo policy.
4. Xác nhận client reconnect tới node B.
5. Kiểm tra state/message không bị lặp hoặc mất ngoài dự kiến.

**Tiêu chí:** không có kết nối dài hạn giữ node vô thời hạn; client phục hồi đúng contract.

### Bài 5. Kiểm tra gracefulStopAwaitMillis

1. Dùng Tomcat staging version hỗ trợ thuộc tính.
2. Đặt Connector bindOnInit=false và cấu hình gracefulStopAwaitMillis.
3. Tạo connection test đang hoạt động.
4. Thực hiện stop bằng lifecycle manager.
5. Quan sát thời gian chờ, log và số connection còn lại khi timeout.

**Tiêu chí:** phân biệt thời gian chờ của Service với LB drain và application-level graceful handling.

### Bài 6. Thử timeout

1. Tạo một request test kéo dài hơn graceful wait.
2. Bắt đầu drain.
3. Để deadline hết.
4. Ghi nhận request/connection còn lại và kết quả stop.
5. Xác định cách application rollback/cancel/retry.

**Tiêu chí:** hiểu rằng graceful wait có deadline và process vẫn có thể dừng khi request chưa hoàn tất.

### Bài 7. Rolling restart

1. Drain node A.
2. Stop, nâng cấp và start A.
3. Kiểm tra readiness, JSP/API/DB/WebSocket.
4. Canary traffic vào A.
5. Đưa A về pool.
6. Chỉ sau khi A ổn định mới lặp với B.

**Tiêu chí:** không có thời điểm cả hai nodes cùng unavailable và không vượt capacity.

## 21. Checklist vận hành trước, trong và sau shutdown

### Trước khi drain

- [ ] Có change window, người trực và rollback owner.
- [ ] Đúng node, service, CATALINA_BASE và Tomcat version.
- [ ] Các nodes còn lại healthy và đủ capacity.
- [ ] LB có chế độ drain đã được xác minh.
- [ ] Readiness và liveness tách biệt.
- [ ] Có metric active requests/connections/sessions.
- [ ] Có policy cho WebSocket/SSE/async/upload/background jobs.
- [ ] Session state và retry/idempotency đã được đánh giá.
- [ ] Timeout của LB, Tomcat, service manager/orchestrator được đồng bộ.
- [ ] Artifact/config cũ có thể rollback.

### Trong khi drain

- [ ] Đã ngừng chọn node cho traffic mới.
- [ ] Request rate mới tới node giảm theo kỳ vọng.
- [ ] Theo dõi sticky sessions và connection reuse.
- [ ] Active requests/async jobs giảm.
- [ ] WebSocket/SSE được thông báo và đóng/reconnect theo policy.
- [ ] Background consumers ngừng nhận việc mới.
- [ ] Không có tăng bất thường 5xx/latency trên nodes còn lại.
- [ ] Không dừng process trước khi đạt điều kiện stop hoặc hết deadline.

### Sau khi stop

- [ ] Tomcat process đã thoát theo lifecycle manager.
- [ ] Connector ports đóng.
- [ ] LB vẫn giữ node ngoài pool.
- [ ] Logs không có shutdown exception nghiêm trọng chưa xử lý.
- [ ] Upgrade/deploy hoàn tất trên đúng CATALINA_BASE.
- [ ] Node start và readiness pass.
- [ ] Smoke tests và business checks pass.
- [ ] Canary traffic không làm SLO xấu đi.
- [ ] Node được đưa lại pool có kiểm soát.
- [ ] Chỉ chuyển sang node kế tiếp khi pool ổn định.

## 22. Câu hỏi tự ôn tập

**Câu 1.** Vì sao không thể chỉ gọi catalina.sh stop khi node vẫn nằm trong LB pool?

**Gợi ý:** LB vẫn có thể gửi request mới trong lúc shutdown; client có thể nhận lỗi và request đang chạy bị ngắt. Cần drain traffic trước.

**Câu 2.** Readiness false có tự chờ request hiện tại hoàn tất không?

**Gợi ý:** Không. Nó chỉ báo node không nên nhận traffic mới; hành vi drain phụ thuộc LB/orchestrator.

**Câu 3.** gracefulStopAwaitMillis của Tomcat 10.1 có điều kiện gì?

**Gợi ý:** Chỉ áp dụng với Connector bindOnInit=false; mặc định bindOnInit=true. Khi hết thời gian, Service tiếp tục stop.

**Câu 4.** Connector.pause() có thay thế LB drain không?

**Gợi ý:** Không. Pause/resume là thao tác Connector; LB cần được cập nhật để ngừng chọn node và xử lý connections theo policy.

**Câu 5.** Vì sao WebSocket cần xử lý riêng?

**Gợi ý:** Nó là kết nối lâu dài và có thể không tự kết thúc. Ứng dụng cần signal/close/reconnect và phục hồi state.

**Câu 6.** Vì sao sticky sessions làm drain lâu?

**Gợi ý:** LB có thể tiếp tục gửi client có JSESSIONID về node cũ dù đã ngừng tạo session mới trên node đó.

**Câu 7.** Tomcat Manager stop Context có phải node drain không?

**Gợi ý:** Không. Context stop làm ứng dụng unavailable; request tới Context đã stop có thể nhận 404. LB vẫn cần quản lý node/traffic.

**Câu 8.** Vì sao không force kill khi active connection count chưa về zero?

**Gợi ý:** Có thể còn request/transaction/job cần cleanup. Cần phân loại, deadline và escalation theo policy.

**Câu 9.** TimeoutStopSec hoặc terminationGracePeriodSeconds nên liên hệ với drain thế nào?

**Gợi ý:** Phải đủ bao phủ LB propagation/drain, Tomcat wait và cleanup, có margin; tránh supervisor kill process quá sớm.

**Câu 10.** Vì sao không đưa node mới vào 100% traffic ngay sau khi health endpoint trả 200?

**Gợi ý:** Cần xác minh dependencies, business flows, JSP/API, session, WebSocket, metrics và capacity qua canary.

## 23. Kết luận

Graceful shutdown và traffic shifting là một quy trình phối hợp giữa load balancer, Tomcat lifecycle, ứng dụng, session store và service manager. Bắt đầu bằng việc ngừng phân phối traffic mới, sau đó theo dõi và hoàn tất công việc đang chạy, xử lý riêng kết nối dài hạn và cuối cùng mới dừng Tomcat.

Trong Tomcat 10.1, Connector có pause/resume; StandardService có gracefulStopAwaitMillis nhưng chỉ chờ connections đóng khi Connector dùng bindOnInit=false. Cấu hình này là lớp hỗ trợ cho lifecycle stop, không thay thế LB drain hoặc application-level handling. Session affinity, WebSocket/SSE, async requests và background jobs cần kế hoạch riêng.

Rolling restart an toàn cần capacity headroom, readiness đúng, timeout lồng nhau, metrics theo node, canary và rollback. Chỉ chuyển sang node tiếp theo khi node vừa nâng cấp đã hoạt động ổn định.

## 24. Tài liệu tham khảo chính thức

- Apache Tomcat 10.1 — The Service Component (gracefulStopAwaitMillis): https://tomcat.apache.org/tomcat-10.1-doc/config/service.html
- Apache Tomcat 10.1 — The HTTP Connector (bindOnInit, keepAliveTimeout, executor termination): https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 — Connector JavaDoc (pause/resume): https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/connector/Connector.html
- Apache Tomcat 10.1 — Lifecycle JavaDoc: https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/Lifecycle.html
- Apache Tomcat 10.1 — Server Component (shutdown port): https://tomcat.apache.org/tomcat-10.1-doc/config/server.html
- Apache Tomcat 10.1 — Manager App How-To (stop Context, JMX Proxy): https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html
- Apache Tomcat 10.1 — Load Balancer Draining Valve: https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html
- Apache Tomcat 10.1 — Load Balancer Draining Valve JavaDoc: https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/valves/LoadBalancerDrainingValve.html
- Apache Tomcat 10.1 — Monitoring and Managing Tomcat: https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html
- Apache Tomcat 10.1 — Windows Service How-To: https://tomcat.apache.org/tomcat-10.1-doc/windows-service-howto.html
- Kubernetes — Pod Lifecycle: https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/
- Kubernetes — Configure Liveness, Readiness and Startup Probes: https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/
- Kubernetes — Pod Disruptions and PodDisruptionBudget: https://kubernetes.io/docs/concepts/workloads/pods/disruptions/
- HAProxy Runtime API — set server state and drain: https://www.haproxy.com/documentation/haproxy-runtime-api/reference/set-server/
