# Ảnh hưởng triển khai lại tới session và tác vụ đang chạy

Khi triển khai một WAR mới lên Apache Tomcat, việc thay thế mã ứng dụng có thể tác động trực tiếp tới người dùng đang đăng nhập, HTTP request chưa trả kết quả, WebSocket đang mở và các tác vụ chạy nền. Ứng dụng mới khởi động thành công không có nghĩa người dùng đã được chuyển đổi an toàn: một đơn hàng đang ghi database có thể bị ngắt, session có thể mất dữ liệu, hoặc một job có thể chạy lại và gửi email hai lần.

Bài học này tập trung vào **vòng đời của ứng dụng khi reload, redeploy hoặc thay đổi instance Tomcat**, cách quản lý HttpSession và công việc đang thực thi, cùng quy trình triển khai giảm gián đoạn trong môi trường production. Chi tiết phụ thuộc phiên bản Tomcat, cấu hình Manager, cách tạo task và hạ tầng cân bằng tải; vì vậy cần phân biệt hành vi mặc định với khả năng chỉ có khi cấu hình thêm.

## 1. Triển khai lại có thể xảy ra ở những cấp nào?

Trong Tomcat, một ứng dụng web là một Context. Không phải mọi cách cập nhật ứng dụng đều gây ra cùng một mức độ gián đoạn.

| Thao tác | Phạm vi ảnh hưởng thường gặp | Tác động cần kiểm tra |
|---|---|---|
| Reload Context | Dừng và khởi tạo lại Context, giữ Tomcat JVM hoạt động | ClassLoader ứng dụng được tạo lại; request và tài nguyên trong Context bị ảnh hưởng |
| Undeploy rồi deploy WAR | Gỡ Context cũ và tạo Context mới | Session, endpoint, listener và công việc của Context cũ có thể bị chấm dứt |
| Thay WAR trong `appBase` khi `autoDeploy` hoạt động | Tomcat phát hiện thay đổi và triển khai lại theo cơ chế của Host | Có khoảng chuyển đổi giữa phiên bản cũ và mới, phụ thuộc cách deploy |
| Restart Tomcat instance | Tác động mọi Context trong JVM | Connector ngừng nhận traffic; session, request và tác vụ của mọi ứng dụng cần được xử lý |
| Rolling deployment nhiều instance | Thay lần lượt từng instance sau load balancer | Session affinity/failover và việc drain traffic quyết định trải nghiệm người dùng |
| Blue-green deployment | Chuyển lưu lượng giữa hai nhóm instance | Version cũ vẫn tồn tại trong giai đoạn chuyển traffic nhưng session và tác vụ cần chiến lược riêng |
| Parallel deployment Tomcat | Cùng tồn tại nhiều version của cùng Context path | Session cũ có thể tiếp tục ở version cũ; session mới được định tuyến theo quy tắc version |

`Reload`, `redeploy`, `restart` và `rollout` không thể được xem là tương đương. Khi mô tả thay đổi, cần nêu chính xác thao tác nào sẽ diễn ra và hệ thống còn bao nhiêu instance khả dụng.

## 2. Điều gì xảy ra khi Context cũ được dừng?

Một lượt chuyển phiên bản có thể hình dung như sau:

~~~mermaid
sequenceDiagram
    participant User as Trình duyệt
    participant LB as Reverse proxy / LB
    participant Old as Context phiên bản cũ
    participant Job as Task nền của bản cũ
    participant New as Context phiên bản mới

    User->>LB: Request đang hoạt động
    LB->>Old: Chuyển request
    Note over Old: Bắt đầu reload / undeploy
    Old->>Old: Dừng nhận công việc mới theo quy trình triển khai
    Old->>Job: Yêu cầu dừng hoặc bàn giao task
    Old-->>LB: Request hoàn tất hoặc bị ngắt
    Note over Old: Hủy/đóng tài nguyên của Context
    Note over New: Khởi tạo classloader, listener, servlet
    LB->>New: Request mới sau chuyển traffic
    New-->>User: Response từ phiên bản mới
~~~

Sơ đồ là mục tiêu vận hành lý tưởng. Nếu chỉ ghi đè WAR và trông chờ auto-deploy, không thể mặc định Tomcat sẽ chờ vô hạn cho request lâu, job nền hoặc WebSocket hoàn tất. Các hoạt động đang chạy có thể kết thúc bất thường, phụ thuộc kiểu công việc và cơ chế dừng.

Một Context mới thường có Web Application ClassLoader mới. Singleton, static field, cache trong JVM, scheduler của ứng dụng và các object trong bộ nhớ của Context cũ không tự động được chuyển sang bản mới. Một số dữ liệu có thể được phục hồi khi có persistence/replication được cấu hình đúng, nhưng đó là cơ chế riêng cần thử nghiệm.

## 3. HttpSession lưu ở đâu và vì sao có thể mất?

`HttpSession` đại diện cho trạng thái phiên người dùng do Servlet container quản lý trong phạm vi một web application. Dữ liệu thường được truy cập qua `session.setAttribute(...)` và `session.getAttribute(...)`.

Ví dụ:

~~~java
HttpSession session = request.getSession();
session.setAttribute("cartId", "CART-123");
session.setAttribute("locale", "vi_VN");
~~~

Trình duyệt thường chỉ lưu **mã định danh session**, chẳng hạn cookie `JSESSIONID`. Nội dung `cartId` và `locale` không được tự động lưu trong cookie đó; nó nằm trong session store do Tomcat Manager quản lý.

Sau khi Context cũ bị thay thế, có thể xuất hiện các tình huống:

1. Session cũ đã bị hủy và request sau tạo session mới. Người dùng có thể phải đăng nhập lại.
2. Session được khôi phục từ file hoặc store đã cấu hình, nếu dữ liệu và lớp Java tương thích.
3. Session được tìm tại một instance khác trong cluster nhờ replication hoặc external session store.
4. Cookie `JSESSIONID` vẫn còn trong browser nhưng server không còn session tương ứng; cookie còn tồn tại **không** chứng minh session vẫn hợp lệ.

Một ứng dụng không nên xem HttpSession là kho lưu duy nhất cho dữ liệu nghiệp vụ quan trọng. Giỏ hàng, đơn hàng, tiến độ thanh toán hoặc bản nháp có giá trị cần được lưu ở hệ thống bền vững thích hợp, thường là database.

### Session tồn tại khác với trạng thái đăng nhập còn hợp lệ

Kể cả khi session được khôi phục, thông tin xác thực hoặc quyền truy cập có thể đã thay đổi. Token, principal, role, CSRF token và các đối tượng bảo mật cần được framework/ứng dụng kiểm tra theo chính sách tương ứng. Không giả định rằng deserialize được session là đủ để duy trì đăng nhập an toàn.

## 4. Session Manager và khả năng giữ trạng thái qua restart

Tomcat cho phép lựa chọn Session Manager. Khả năng lưu/phục hồi session phụ thuộc loại Manager, cách cấu hình và điều kiện dừng.

| Cơ chế | Ý nghĩa | Giới hạn |
|---|---|---|
| Session trong bộ nhớ của một instance | Truy cập nhanh, đơn giản | Mất trạng thái nếu instance/Context bị thay thế mà không có cơ chế lưu |
| `StandardManager` với session persistence khi cấu hình phù hợp | Có thể serialize session ra đĩa và khôi phục trong một số lần dừng/khởi động hoặc reload bình thường | Không bảo đảm khi kill đột ngột; attribute cần serializable và tương thích |
| `PersistentManager` + Store | Có thể lưu/passivate session vào store theo chính sách quản lý | Cần cấu hình, kiểm thử, bảo vệ store và đánh giá hiệu năng |
| Cluster replication như `DeltaManager`/`BackupManager` | Sao chép trạng thái session giữa instance phù hợp trong cluster | Cần cấu hình cluster; có yêu cầu serialization, mạng, tương thích version và failover |
| External session store do ứng dụng/framework quản lý | Dùng kho chung ngoài JVM, ví dụ database/Redis | Không tự có trong mọi Tomcat; phải cấu hình vòng đời, TTL và bảo mật |

Tomcat có các lựa chọn persistence và clustering, nhưng chỉ nhắc tên Manager không bảo đảm session sống sót qua mọi redeploy. Đặc biệt, khi cấu trúc lớp Java thay đổi, dữ liệu session được serialize bằng lớp của phiên bản cũ có thể không đọc được ở phiên bản mới.

### Ví dụ vấn đề tương thích serialization

Giả sử bản cũ lưu object vào session:

~~~java
public class CheckoutDraft implements java.io.Serializable {
    private static final long serialVersionUID = 1L;
    private String address;
}
~~~

Bản mới thay đổi class, tên package hoặc ý nghĩa các field. Nếu không thiết kế tương thích serialization, việc đọc session cũ có thể lỗi hoặc cho ra trạng thái không còn phù hợp nghiệp vụ. `serialVersionUID` giúp kiểm soát tương thích phiên bản serialization ở mức Java, nhưng không thay thế kiểm thử ngữ nghĩa dữ liệu.

Với session cần giữ giữa các phiên bản, ưu tiên thuộc tính nhỏ, đơn giản, có khả năng tương thích rõ ràng (mã người dùng, mã giỏ hàng, tùy chọn hiển thị). Tránh lưu EntityManager, JDBC Connection, Thread, ServletContext, các tài nguyên không serializable hoặc object chứa trạng thái runtime vào HttpSession.

### Không nhầm session persistence với dữ liệu nghiệp vụ bền vững

Session persistence là cơ chế hỗ trợ trải nghiệm người dùng; nó không phải giải pháp bảo đảm giao dịch nghiệp vụ. Khi tiến trình dừng giữa lúc cập nhật đơn hàng, điều cần bảo đảm là trạng thái database và xử lý retry đúng, không phải chỉ khôi phục object trong HttpSession.

## 5. Session khi có nhiều instance sau load balancer

Trong mô hình nhiều Tomcat instance, cân bằng tải có thể gửi request của cùng người dùng tới các instance khác nhau.

**Session affinity** (*sticky session*) cố gắng đưa các request tiếp theo của một người dùng về cùng instance. Cách này giúp ứng dụng dùng session cục bộ hoạt động bình thường trong lúc instance đó còn sống. Tuy nhiên, nếu instance bị rút khỏi cụm hoặc chết, session chưa được đồng bộ sang nơi khác có thể mất.

**Replication** hoặc **shared session store** cho phép request trên instance khác tìm lại session, nếu đã cấu hình và dữ liệu phù hợp. Những cơ chế này vẫn phải xử lý xung đột cập nhật, độ trễ đồng bộ và phiên bản lớp Java.

Với rolling deployment, cần kiểm tra đồng thời:

- Load balancer có giữ affinity không?
- Có ít nhất một instance sẵn sàng nhận request trong suốt rollout không?
- Session có được chia sẻ/replicate không, và dữ liệu có tương thích giữa hai phiên bản không?
- Khi rút instance cũ, session có thời gian chuyển đổi hợp lý không?
- Các phiên bản cũ và mới có dùng chung schema database và API tương thích không?

Sticky session có thể giảm chuyển session giữa các node trong trạng thái bình thường, nhưng không tự giải quyết yêu cầu không gián đoạn khi instance sở hữu session bị gỡ khỏi hệ thống.

## 6. Parallel deployment: giữ version cũ cho session cũ

Tomcat hỗ trợ nhiều version của cùng một ứng dụng trên **cùng context path** thông qua quy ước tên WAR có dấu `##`:

~~~text
webapps/
├── shop##20261101.war
└── shop##20261128.war
~~~

Cả hai đều có context path `/shop`, nhưng container phân biệt version. Trong cơ chế parallel deployment của Tomcat:

- Session đang gắn với version cũ có thể tiếp tục được phục vụ bởi version đó.
- Request không có session phù hợp thường được đưa tới version mới nhất theo quy tắc lựa chọn của Tomcat.
- Version cũ cần được giữ tới khi các session cũ không còn cần nó, hoặc có chiến lược ép hết hạn/chuyển đổi được kiểm soát.

Sơ đồ:

~~~text
/shop  ── session của bản 20261101 ──> shop##20261101
       └─ session mới              ──> shop##20261128
~~~

Parallel deployment hữu ích để giảm tác động của thay đổi class hoặc session schema. Nó không làm session của version cũ tự chuyển thành session của version mới và không giữ mã cũ mãi mãi. Cần theo dõi session còn hoạt động trên từng version, quyết định khi nào undeploy bản cũ và kiểm thử chức năng với nhiều phiên bản cùng tồn tại.

Nếu ứng dụng lưu dữ liệu chung vào database, cache, hàng đợi hoặc filesystem, hai version vẫn cần tương thích ở những tài nguyên đó. Parallel deployment chỉ giải quyết một phần bài toán chuyển version của ứng dụng web.

## 7. HTTP request đang chạy sẽ ra sao?

Một request đồng bộ đã được giao cho worker thread có thể đang đọc body, chạy Servlet, gọi database hoặc ghi response. Nếu Context bị dừng hoặc JVM thoát trước khi công việc hoàn tất, kết quả phụ thuộc thời điểm và cách dừng:

| Tình trạng request | Tác động có thể xảy ra | Rủi ro |
|---|---|---|
| Đang chờ trong proxy / mới kết nối | Bị từ chối, kết nối đóng hoặc được chuyển tới node còn hoạt động | 502/503, timeout, phải retry |
| Đã vào Servlet và đang chờ database | Có thể tiếp tục một phần hoặc bị ngắt khi ngừng Context/JVM | Không xác định từ client liệu giao dịch đã commit |
| Đang tải lên file lớn | Upload chưa hoàn tất, connection đứt | File tạm hoặc bản ghi dở dang |
| Đang streaming response | Dữ liệu trả về một phần rồi socket đóng | Client nhận response thiếu |
| Request vừa commit giao dịch nhưng chưa gửi response | Client nhận timeout dù giao dịch đã thành công | Retry có thể tạo bản ghi hoặc thanh toán trùng |
| Request có xử lý `AsyncContext` | Async lifecycle có thể bị timeout/hủy khi Context ngừng | Callback không chạy hoặc response không hoàn tất |

Tomcat có cơ chế dừng Connector và thành phần nội bộ theo vòng đời, nhưng thao tác redeploy đơn giản không phải hợp đồng đảm bảo mọi HTTP request đang chạy đều được phục vụ tới cuối. Muốn bảo đảm giảm gián đoạn, cần điều phối ở load balancer và thiết kế endpoint có khả năng chịu retry.

### Phân biệt HTTP response với kết quả nghiệp vụ

Nếu `POST /orders` đã tạo đơn hàng rồi connection bị đứt trước khi client nhận `201 Created`, client không thể kết luận yêu cầu đã thất bại. Hệ thống nên hỗ trợ kiểm tra trạng thái hoặc idempotency key để tránh tạo hai đơn trong lần gửi lại.

Ví dụ ý tưởng:

~~~http
POST /orders HTTP/1.1
Host: shop.example.com
Idempotency-Key: checkout-req-73ca
Content-Type: application/json

{"cartId":"C-123"}
~~~

Ứng dụng lưu khóa idempotency và kết quả đã xử lý trong kho bền vững với ràng buộc duy nhất. Khi request tương đương đến lại với cùng khóa, ứng dụng trả kết quả đã ghi nhận hoặc trạng thái hiện tại thay vì tạo giao dịch mới. Chỉ thêm header mà không kiểm soát ở backend sẽ không có tác dụng.

## 8. Async Servlet, SSE và WebSocket khi redeploy

**Async Servlet** dùng `AsyncContext` để giải phóng worker thread trong lúc đợi xử lý khác. Bản thân AsyncContext vẫn gắn với request/Context. Nếu Context bị dừng, container không có nghĩa vụ giữ request bất đồng bộ sống qua phiên bản mới. Async processing giúp sử dụng thread hiệu quả hơn, không làm task trở nên bền vững.

**Server-Sent Events (SSE)** duy trì HTTP response dạng stream kéo dài. Khi instance dừng, stream có thể bị đóng. Client cần hỗ trợ reconnect, và nếu muốn tiếp tục từ event chưa nhận thì server cần event ID và cơ chế replay tương thích.

**WebSocket** là kết nối tồn tại lâu sau HTTP upgrade. Khi ứng dụng bị undeploy hoặc instance dừng, phiên WebSocket có thể bị đóng. Browser/client cần nhận biết close, reconnect với backoff và tái xác thực/phục hồi subscription nếu cần.

Các kênh kết nối dài không nên giữ dữ liệu nghiệp vụ quan trọng chỉ trong bộ nhớ của kết nối. Để không mất thông điệp, hãy dùng cơ chế lưu, acknowledgment và replay phù hợp. Việc reconnect có thể đưa client tới version mới, vì vậy message schema cũng cần tương thích khi rolling deployment.

## 9. Tác vụ nền trong ứng dụng có thể tiếp tục, mất hoặc chạy trùng

Ứng dụng có thể tạo công việc ngoài vòng đời của một HTTP request:

- Job định kỳ bằng `ScheduledExecutorService`.
- Công việc gửi email hoặc tạo báo cáo trong `ExecutorService`.
- Consumer đọc message từ broker.
- Thread tùy chỉnh được tạo bằng `new Thread(...)`.
- Job của thư viện scheduler hoặc framework.
- Callback I/O chạy sau khi HTTP response đã được gửi.

Khi Context dừng, Tomcat gọi các lifecycle callback phù hợp, nhưng không thể luôn dừng an toàn mọi thread tự tạo trong ứng dụng. Một thread còn chạy có thể giữ reference tới Web Application ClassLoader cũ, gây **classloader leak** qua nhiều lần redeploy. Thread đó còn có thể truy cập resource đã đóng, ghi dữ liệu theo logic phiên bản cũ hoặc tạo công việc trùng với scheduler của phiên bản mới.

Do đó, không nên xem thread tự tạo là nơi tin cậy để lưu công việc quan trọng. Tối thiểu cần quản lý rõ quá trình khởi tạo và shutdown; với công việc quan trọng, hãy đưa task vào hệ thống bền vững độc lập với vòng đời webapp.

## 10. Quản lý Executor theo vòng đời ServletContext

Một Executor dùng riêng cho ứng dụng cần được quản lý bởi một thành phần có lifecycle rõ ràng. `ServletContextListener` là một lựa chọn cho ứng dụng Servlet đơn giản.

Ví dụ sau minh họa tạo pool khi Context khởi động và yêu cầu dừng khi Context bị hủy:

~~~java
package com.example.web;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

@WebListener
public class WorkerLifecycle implements ServletContextListener {
    private ExecutorService executor;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        executor = Executors.newFixedThreadPool(4);
        event.getServletContext()
             .setAttribute("backgroundExecutor", executor);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        event.getServletContext()
             .removeAttribute("backgroundExecutor");

        if (executor == null) {
            return;
        }

        executor.shutdown(); // Dừng nhận task mới
        try {
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow(); // Gửi interrupt đến task còn chạy
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

Đây là ví dụ vòng đời, không phải hệ thống job production hoàn chỉnh. Một pool thực tế cần giới hạn queue, xử lý từ chối task, ghi log lỗi, theo dõi số task chưa hoàn tất, shutdown deadline và tránh giữ classloader cũ. `shutdownNow()` chủ yếu gửi tín hiệu interrupt; nó không thể cưỡng bức kết thúc an toàn mọi thao tác blocking hay tác vụ bỏ qua interrupt.

Job phải hợp tác với cơ chế dừng:

~~~java
while (!Thread.currentThread().isInterrupted()) {
    Task task = nextTask();
    if (task == null) {
        break;
    }
    process(task);
}
~~~

Ví dụ này minh họa việc kiểm tra interrupt; `nextTask()` và `process()` cần tự xử lý timeout, interruption, retry và đóng resource. Không dùng `Thread.stop()` để cưỡng bức dừng thread.

Nếu ứng dụng dùng framework có lifecycle manager, ưu tiên tích hợp cơ chế shutdown của framework thay vì tạo thêm pool độc lập không được quản lý.

## 11. Khi task cần sống qua redeploy: tách khỏi webapp

Giả sử người dùng yêu cầu xuất báo cáo mất 5 phút. Nếu Servlet tạo thread trong JVM và trả `202 Accepted`, sau đó WAR bị thay, thread có thể biến mất giữa chừng. Client có mã công việc nhưng không có cách khôi phục tiến độ.

Một thiết kế bền vững hơn:

~~~mermaid
flowchart LR
    C[Client] -->|POST tạo báo cáo| A[Tomcat API]
    A -->|Ghi job record| D[(Database)]
    A -->|Enqueue job| Q[Durable queue]
    A -->|202 + jobId| C
    W[Worker riêng] -->|Nhận task| Q
    W -->|Ghi kết quả và trạng thái| D
    C -->|GET /jobs/jobId| A
    A -->|Đọc trạng thái| D
~~~

Các nguyên tắc cần có:

- **Durability:** job và trạng thái được lưu bền vững trước khi cam kết đã nhận yêu cầu.
- **Idempotency:** cùng job có thể được giao lại mà không tạo kết quả sai hoặc tác động lặp.
- **Acknowledgment:** worker chỉ xác nhận hoàn tất khi đã xử lý và lưu trạng thái đúng.
- **Retry:** phân biệt lỗi tạm thời với lỗi không thể phục hồi; đặt giới hạn retry và dead-letter policy.
- **Lease/visibility timeout:** nếu worker dừng giữa chừng, job có thể được một worker khác nhận lại.
- **Observability:** theo dõi số job đang chờ, đang chạy, thất bại và thời gian xử lý.
- **Compatibility:** worker của phiên bản mới phải đọc được job do phiên bản cũ tạo hoặc có chiến lược version hóa payload.

Với luồng cần cập nhật database rồi gửi message, cân nhắc **transactional outbox** để tránh tình huống đã commit database nhưng chưa kịp gửi message vào hàng đợi trước khi JVM dừng. Mẫu outbox cũng cần worker publish và xử lý idempotent; nó không tự đảm bảo exactly-once end to end.

## 12. Database transaction và side effect khi ứng dụng dừng

Một request có thể tạo side effect trước khi gửi response: ghi database, thanh toán, gửi email hoặc cập nhật hệ thống bên ngoài. Việc dừng Context không tự rollback mọi side effect đã xảy ra.

Ví dụ chuỗi hành động nguy hiểm:

1. Servlet tạo đơn hàng trong database.
2. Commit transaction thành công.
3. JVM bị dừng trước khi gửi response.
4. Client timeout và retry.
5. Ứng dụng tạo đơn thứ hai nếu thiếu idempotency.

Một giao dịch database chỉ bao phủ những thao tác nằm trong transaction đó. Gửi email hoặc gọi payment gateway thường nằm ngoài transaction database nên cần chiến lược nhất quán riêng, chẳng hạn outbox, trạng thái xử lý và khóa idempotency.

Trong rollout, phải bảo đảm bản cũ và mới có thể cùng làm việc với database trong giai đoạn chuyển tiếp. Khi schema cần thay đổi, áp dụng **expand–migrate–contract**: thêm cấu trúc mới tương thích, triển khai ứng dụng đọc/ghi phù hợp, chuyển dữ liệu rồi mới loại bỏ cấu trúc cũ sau khi không còn phiên bản phụ thuộc.

## 13. Graceful shutdown và connection draining

Mục tiêu của shutdown có kiểm soát là ngừng nhận request mới, cho công việc đủ điều kiện thời gian hoàn tất, rồi dừng instance trong giới hạn deadline đã định.

~~~text
Đánh dấu instance Not Ready
          |
          v
Gỡ khỏi routing / bắt đầu drain
          |
          v
Chờ request ngắn hoàn tất
          |
          v
Ngừng nhận job mới, dừng consumer / scheduler
          |
          v
Lưu checkpoint, nhả lease, đóng tài nguyên
          |
          v
Dừng Context / Tomcat
          |
          v
Đưa version mới vào nhận traffic
~~~

Một quy trình thực tế với load balancer:

1. Đảm bảo các node còn lại đủ sức xử lý tải.
2. Đưa instance sắp thay sang trạng thái không nhận **request mới** qua readiness hoặc cơ chế deregister của load balancer.
3. Chờ hết thời gian propagation của load balancer và theo dõi active requests/connections.
4. Cho request ngắn hoàn tất trong drain timeout; xử lý riêng upload lớn, SSE và WebSocket.
5. Ngừng nhận job mới; hoàn tất, checkpoint hoặc trả task chưa xử lý về queue.
6. Dừng Tomcat bằng cơ chế quản lý service; kiểm tra tiến trình thoát và tài nguyên được giải phóng.
7. Triển khai artifact mới, kiểm tra startup, readiness và smoke test.
8. Chỉ đưa node trở lại khi đã sẵn sàng; tiếp tục với node tiếp theo.

**Readiness** và **liveness** khác nhau. Readiness cho biết node có nên nhận traffic mới hay không. Liveness cho biết tiến trình cần được khởi động lại hay không. Không nên dùng liveness failure như cách drain thường xuyên vì nó có thể khiến orchestration giết tiến trình trước khi request hoàn tất.

Lệnh dừng JVM đột ngột, hết thời gian shutdown của orchestration hoặc sự cố máy chủ có thể bỏ qua cleanup. Vì vậy, ngay cả khi có graceful drain vẫn phải thiết kế task chịu retry và endpoint idempotent.

## 14. Phân biệt reload tự động và quy trình release có kiểm soát

Tomcat hỗ trợ nhiều cơ chế triển khai, ví dụ Host `autoDeploy`, `deployOnStartup`, `unpackWARs` hoặc Context `reloadable` tùy phiên bản.

- `reloadable=true` có thể khiến Context được reload khi thay đổi các class/thư viện được theo dõi; thường thuận tiện cho phát triển hơn production.
- `autoDeploy=true` cho phép Host theo dõi thay đổi artifact trong lúc Tomcat chạy.
- `deployOnStartup=true` cho phép Tomcat triển khai ứng dụng khi khởi động.
- `unpackWARs=true` cho phép bung WAR thành thư mục ứng dụng.

Các cơ chế tự động không thay thế chiến lược drain traffic và quản lý session/job. Trong production, thường nên xây dựng artifact bất biến, chuẩn bị WAR ngoài `appBase`, kiểm tra checksum, rồi chuyển sang release mới theo quy trình có thể quan sát và rollback.

Nếu sử dụng công cụ deploy qua Tomcat Manager, phải kiểm soát quyền và hiểu lệnh đó sẽ reload/undeploy Context nào. Không để chức năng deploy quản trị tiếp xúc trực tiếp với Internet.

## 15. Kịch bản triển khai tham khảo với hai Tomcat instance

Giả sử hệ thống gồm `tomcat-a` và `tomcat-b` phía sau load balancer, đều chạy ứng dụng `/shop`.

Trước triển khai:

~~~text
User -> Load Balancer -> tomcat-a (v1)
                      -> tomcat-b (v1)
~~~

Mục tiêu đưa cả hai lên v2 với khả năng phục vụ liên tục:

1. Xác nhận v1 và v2 có thể dùng chung database schema, session data và API trong giai đoạn chuyển tiếp.
2. Kiểm tra tài nguyên còn lại đủ để một node nhận lưu lượng trong lúc node kia drain.
3. Đưa `tomcat-a` ra khỏi pool nhận traffic mới; kiểm tra active request và session affinity.
4. Đợi request phù hợp hoàn tất, xử lý job có checkpoint/queue, dừng `tomcat-a`.
5. Deploy WAR v2, khởi động, chạy config/health/readiness/smoke test.
6. Đưa `tomcat-a` v2 vào pool và theo dõi error rate, p95 latency, active sessions, database pool.
7. Lặp lại tương tự với `tomcat-b`.
8. Tiếp tục quan sát phiên bản mới; chỉ dọn artifact cũ sau khi hết nhu cầu rollback.

Nếu session chỉ lưu cục bộ và không có session migration, người dùng gắn với `tomcat-a` vẫn có thể mất phiên khi node đó bị gỡ. Rolling deployment đảm bảo năng lực phục vụ tổng thể khi làm đúng, nhưng **không tự bảo đảm giữ session** của từng người dùng.

Nếu các job chỉ được khởi động từ scheduler trong mỗi webapp, cần tránh v1 và v2 cùng chạy một lịch và tạo tác vụ trùng. Dùng scheduler/worker riêng, leader election, distributed lock có lease hoặc cơ chế bảo đảm đơn tác vụ phù hợp.

## 16. Monitoring trong và sau redeploy

Cần theo dõi chỉ số từ proxy, Tomcat, ứng dụng và dependency:

| Nhóm | Chỉ số cần quan sát | Ý nghĩa |
|---|---|---|
| Người dùng | Tỷ lệ đăng nhập lại, session invalidation, lỗi CSRF | Phát hiện mất session và lỗi chuyển phiên |
| HTTP | 5xx, 502/503, timeout, reset, active requests | Nhìn thấy gián đoạn và request dở dang |
| Tomcat | Current threads busy, request processing time, Context deployment log | Phát hiện nghẽn thread và lỗi khởi tạo |
| Session Manager | Active sessions, session creation/expiration, replication/persistence errors | Đánh giá khả năng duy trì session |
| Async/WebSocket | Pending async, reconnect rate, connection close reason | Phát hiện luồng dài bị ngắt |
| Jobs | Queue depth, retry, duplicate, in-progress, dead letter | Phát hiện job mất hoặc chạy trùng |
| Database | Connection pool, lock wait, transaction rollback, deadlock | Theo dõi side effect khi chuyển phiên |
| JVM | Heap, GC, thread count, classloader leak warnings | Phát hiện tài nguyên không được giải phóng |

JMX có thể cung cấp các metric của ThreadPool, GlobalRequestProcessor và Manager, nhưng tên ObjectName/thuộc tính cần kiểm tra theo phiên bản và cấu hình thực tế. Đọc access log kết hợp tracing và correlation ID để biết request nào bị ngắt đúng thời điểm deploy.

Tomcat có thể ghi cảnh báo về thread, ThreadLocal hoặc JDBC driver không được ứng dụng giải phóng khi Context dừng. Cần coi đó là tín hiệu cần sửa vòng đời tài nguyên, không chỉ là cảnh báo log có thể bỏ qua.

## 17. Thực hành kiểm chứng trên staging

Có thể tạo ứng dụng thử nghiệm với một session attribute và một endpoint xử lý lâu:

~~~java
@WebServlet("/session-test")
public class SessionTestServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        HttpSession session = request.getSession();
        Integer count = (Integer) session.getAttribute("count");
        int next = count == null ? 1 : count + 1;
        session.setAttribute("count", next);
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("count=" + next);
    }
}
~~~

Ví dụ cần các import `jakarta.servlet.annotation.WebServlet`, `jakarta.servlet.http.*` và `java.io.IOException` trên Tomcat 10.1; với Tomcat 9 thay bằng `javax.servlet.*`.

Dùng cookie jar để giữ cùng session giữa các request:

~~~bash
curl -i -c cookies.txt -b cookies.txt \
  http://localhost:8080/myapp/session-test
curl -i -c cookies.txt -b cookies.txt \
  http://localhost:8080/myapp/session-test
~~~

Kết quả kỳ vọng trước redeploy là `count=1`, sau đó `count=2`. Sau khi triển khai lại trong staging, gọi lại URL bằng cùng cookie jar. Nếu count quay về 1, session cũ không được phục hồi trên đường đi này. Nếu count tiếp tục tăng, cần kiểm tra Manager/session store và xác nhận cơ chế đã giữ trạng thái, sau đó thử cả tình huống dừng bình thường và dừng đột ngột có kiểm soát.

Để kiểm tra request dài, có thể tạo endpoint giả lập công việc có timeout và log mốc bắt đầu/kết thúc. Khi drain/redeploy, quan sát status trả về và side effect đã ghi. Không dùng transaction tài chính hoặc dữ liệu production thật cho thử nghiệm mất kết nối.

Kiểm tra riêng:

- Reload Context và redeploy WAR.
- Restart Tomcat bình thường và instance bị dừng đột ngột.
- Request ngắn, upload lớn, async request, SSE và WebSocket.
- Job nền chạy vượt thời gian drain.
- Session ở node bị rút khỏi load balancer.
- V1/V2 đồng thời với schema và serialization khác nhau.
- Khả năng rollback khi health check của v2 thất bại.

## 18. Bảng chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Người dùng bị logout ngay sau deploy | Session chỉ nằm trong Context/JVM cũ, persistence không hoạt động | Kiểm tra Session Manager, affinity, replication, lưu dữ liệu tối thiểu cần thiết |
| Browser còn `JSESSIONID` nhưng giỏ hàng trống | Cookie không còn trỏ tới session có dữ liệu | Kiểm tra session store, timeout, app/context path, version |
| `InvalidClassException` khi khôi phục session | Class/serialVersionUID không tương thích | Kiểm tra serializer, phiên bản class và chiến lược migrate |
| Request `POST` timeout nhưng đơn vẫn tồn tại | Transaction đã commit trước khi response bị ngắt | Idempotency key và endpoint tra cứu trạng thái |
| Email gửi hai lần sau rollout | Job bị retry hoặc scheduler của hai version cùng chạy | Job ID duy nhất, idempotent worker, scheduler coordination |
| WebSocket đóng khi deploy | Context hoặc instance bị dừng | Reconnect/backoff và phục hồi subscription/event |
| Thread leak warning khi undeploy | Task nền/thread pool/ThreadLocal chưa cleanup | Quản lý Executor lifecycle, interrupt, đóng resource |
| 502/503 khi rolling deployment | Node chưa readiness, LB chưa drain hoặc thiếu capacity | Kiểm tra routing, health probe, drain timeout và headroom |
| Session hoạt động trên node A nhưng mất ở node B | Chỉ lưu local session và thiếu affinity/replication | Kiểm tra LB cookie, session store, cluster config |
| V1 lỗi sau migration database | Thay đổi schema không tương thích ngược | Expand–migrate–contract và phối hợp rollout |
| Job treo sau restart | Trạng thái “running” không có lease/recovery | Lease timeout, checkpoint và cơ chế nhận lại task |

Không vội tăng HTTP timeout hoặc `maxThreads` khi gặp lỗi sau deploy. Cần đối chiếu thời điểm thay WAR/Context, lifecycle event, tình trạng session và log của hệ thống xử lý nền.

## 19. Checklist trước khi triển khai bản mới

- [ ] Đã xác định thao tác thực hiện là reload, redeploy, restart, rolling, blue-green hay parallel deployment.
- [ ] Đã mô tả rõ session nằm ở đâu và có tồn tại sau thao tác đó không.
- [ ] Đã kiểm tra khả năng serialize, deserialize và tương thích session giữa các version khi có persistence/replication.
- [ ] Đã đánh giá session affinity và khả năng failover nếu có nhiều node.
- [ ] Đã xác định cách xử lý request đang chạy, upload lớn, async request, SSE và WebSocket.
- [ ] Đã đặt drain timeout và shutdown deadline phù hợp với workload.
- [ ] Đã dừng nhận job mới và có phương án hoàn tất, checkpoint hoặc trả job vào queue.
- [ ] Tác vụ quan trọng có durable storage, retry, idempotency và trạng thái có thể tra cứu.
- [ ] Scheduler giữa các version không tạo công việc trùng.
- [ ] Listener/Executor/driver/cache kết thúc lifecycle sạch khi Context bị hủy.
- [ ] API và database schema tương thích giữa v1 và v2 trong thời gian chuyển đổi.
- [ ] Load balancer, readiness và health check được kiểm thử.
- [ ] Có smoke test cho đăng nhập, giỏ hàng, checkout, gửi email và endpoint quan trọng.
- [ ] Có ngưỡng rollback rõ ràng theo 5xx, timeout, lỗi session và job failure.
- [ ] Đã thử rollout và rollback trên staging với request/session/job đang hoạt động.

Triển khai lại ứng dụng Tomcat không chỉ là thay file WAR. Context cũ có vòng đời riêng, session có thể nằm trong bộ nhớ hoặc store tùy cấu hình, request dài có thể bị gián đoạn, và task nền cần cơ chế dừng/phục hồi rõ ràng. Khi thiết kế session phù hợp, tách công việc dài khỏi vòng đời webapp, thực hiện drain traffic và bảo đảm idempotency, đội ngũ có thể chuyển phiên bản an toàn hơn mà vẫn kiểm soát được dữ liệu và trải nghiệm người dùng.

