# Dừng có kiểm soát và request đang xử lý

Dừng có kiểm soát (graceful shutdown) là quá trình đưa một instance Tomcat ra khỏi trạng thái phục vụ request mới, cho các request đang xử lý có cơ hội hoàn tất trong một khoảng thời gian xác định, sau đó dừng ứng dụng và giải phóng tài nguyên. Mục tiêu là giảm lỗi 5xx, tránh cắt ngang giao dịch và hạn chế mất dữ liệu khi triển khai phiên bản mới, bảo trì hoặc thu hẹp số instance.

Một lệnh dừng Tomcat thành công chưa đủ để chứng minh mọi request nghiệp vụ đã hoàn tất. Cần phối hợp nhiều lớp: load balancer hoặc orchestrator ngừng định tuyến traffic mới, Connector ngừng nhận kết nối mới, ứng dụng hoàn tất request đang chạy và background task, rồi service manager kết thúc JVM sau timeout phù hợp. Nếu hết thời gian chờ, hệ thống phải có chính sách xử lý phần công việc còn lại.

## 1. Vì sao cần dừng có kiểm soát?

Một request HTTP có thể kéo dài từ vài mili giây đến vài phút. Trong lúc xử lý, ứng dụng có thể đang:

- Đọc hoặc ghi dữ liệu trong database transaction.
- Gọi dịch vụ thanh toán, kho hàng hoặc hệ thống bên ngoài.
- Tạo báo cáo, xuất file hoặc truyền dữ liệu lớn.
- Chờ kết quả từ một tác vụ bất đồng bộ.
- Truyền dữ liệu theo luồng hoặc giữ kết nối lâu như Server-Sent Events và WebSocket.

Nếu JVM bị kết thúc ngay, request có thể nhận lỗi kết nối, client không biết giao dịch đã commit hay chưa, hoặc một phần công việc đã thực hiện nhưng kết quả không được trả về. Với các thao tác không idempotent, client retry có thể tạo giao dịch trùng lặp.

Graceful shutdown giúp giảm rủi ro bằng cách tạo một giai đoạn drain (rút traffic) và một giai đoạn chờ hoàn tất. Nó không thể bảo đảm mọi công việc đều thành công: request có thể bị treo, phụ thuộc ngoài có thể không phản hồi, hoặc thời hạn dừng của nền tảng có thể ngắn hơn thời gian xử lý thực tế. Ứng dụng vẫn cần timeout, transaction boundary, idempotency và cơ chế phục hồi.

## 2. Các trạng thái cần phân biệt

Trong quá trình dừng, một instance có thể đi qua các trạng thái logic sau:

| Trạng thái | Ý nghĩa | Hành vi mong muốn |
|---|---|---|
| Ready | Instance đủ điều kiện nhận traffic | Load balancer có thể gửi request mới |
| Draining | Instance đang rời khỏi pool phục vụ | Ngừng phân phối request mới và chờ request đang chạy |
| Quiescing | Connector hoặc ứng dụng bắt đầu ngừng tiếp nhận công việc mới | Request hiện hữu tiếp tục theo chính sách shutdown |
| Stopping | Tomcat dừng Context, Engine, Connector và các thành phần liên quan | Không nhận thêm request; ứng dụng giải phóng tài nguyên |
| Terminated | JVM đã kết thúc | Instance không còn phục vụ |

Đây là mô hình vận hành để tổ chức quy trình; không phải tên các trạng thái Lifecycle chính thức của mọi lớp Tomcat. Trong triển khai thực tế, health endpoint, trạng thái target trong load balancer và trạng thái tiến trình có thể cập nhật ở những thời điểm khác nhau.

## 3. Luồng graceful shutdown tổng thể

Một quy trình an toàn thường gồm các bước sau:

1. Đánh dấu instance không còn nhận traffic mới, ví dụ readiness trả về trạng thái không sẵn sàng hoặc deregister target khỏi load balancer.
2. Chờ nền tảng cập nhật trạng thái và ngừng gửi request mới tới instance. Khoảng chờ này thường được gọi là deregistration delay hoặc drain period.
3. Gửi yêu cầu dừng Tomcat thông qua service manager hoặc cơ chế shutdown được cấu hình.
4. Tomcat ngừng nhận kết nối/request mới theo vòng đời của Connector và các thành phần con; request đang xử lý được cho thời gian hoàn tất theo khả năng của container và ứng dụng.
5. Ứng dụng dừng các background worker, scheduler, consumer và tài nguyên được quản lý.
6. Nếu hết thời gian cho phép, service manager hoặc orchestrator có thể gửi tín hiệu kết thúc mạnh hơn. Khi đó request chưa hoàn tất có thể bị gián đoạn.
7. Xác nhận tiến trình đã kết thúc, target đã rời pool và instance thay thế đã sẵn sàng trước khi kết thúc toàn bộ đợt triển khai.

```mermaid
flowchart TD
    A[Nhận lệnh bảo trì hoặc deploy] --> B[Đánh dấu instance Not Ready]
    B --> C[Load balancer ngừng gửi traffic mới]
    C --> D[Chờ drain period]
    D --> E[Yêu cầu Tomcat dừng]
    E --> F[Ngừng nhận request mới]
    F --> G[Chờ request đang xử lý hoàn tất]
    G --> H[Dừng worker và giải phóng tài nguyên]
    H --> I{Đã dừng trong timeout?}
    I -->|Có| J[JVM kết thúc]
    I -->|Không| K[Hết hạn: áp dụng chính sách terminate]
    K --> J
    J --> L[Xác minh instance mới sẵn sàng]
```

Thứ tự chi tiết phụ thuộc nền tảng. Một số môi trường yêu cầu gọi endpoint nội bộ để chuyển readiness trước khi gửi lệnh dừng; môi trường khác có lifecycle hook để thực hiện hai việc này. Điều quan trọng là không để khoảng trống giữa thời điểm instance bị loại khỏi pool và thời điểm nó thực sự ngừng nhận request.

## 4. Tomcat dừng như thế nào?

Tomcat tổ chức vòng đời qua các thành phần `Server`, `Service`, `Connector` và hệ Container. Khi nhận lệnh dừng hợp lệ, Server điều phối việc dừng các Service và thành phần trực thuộc.

Trong quá trình dừng Service, Tomcat có thể pause các Connector trước khi dừng Engine và các Connector. Việc pause nhằm ngừng tiếp nhận công việc mới ở endpoint trong khi các thành phần ứng dụng được đưa qua vòng đời stop. Cơ chế cụ thể của Connector và protocol handler phụ thuộc phiên bản và cấu hình.

Lệnh dừng truyền thống của Tomcat thường được gọi qua script:

```bash
$CATALINA_HOME/bin/shutdown.sh
```

Trên Windows:

```bat
%CATALINA_HOME%\bin\shutdown.bat
```

Các script này sử dụng cấu hình shutdown của Server, thường là shutdown port và shutdown command trong `server.xml`. Nếu shutdown listener bị tắt hoặc không thể truy cập, lệnh script có thể không điều khiển được instance theo cách này. Khi đó cần dùng service manager hoặc cơ chế quản lý tiến trình đã được thiết kế cho instance.

Ví dụ cấu hình shutdown listener:

```xml
<Server port="8005" shutdown="SHUTDOWN">
    <!-- Service, Connector và Engine -->
</Server>
```

Cổng shutdown là giao diện quản trị nhạy cảm. Không mở nó ra mạng công cộng; giới hạn địa chỉ bind và quyền truy cập theo hướng dẫn phiên bản Tomcat. Một số cấu hình đặt `port="-1"` để tắt shutdown port; khi đó phải có cơ chế dừng thay thế do service manager hoặc nền tảng vận hành quản lý.

Không nên nhầm shutdown port với HTTP Connector. Gửi chuỗi `SHUTDOWN` tới HTTP port không phải cách dừng Tomcat. Cũng không nên dùng `kill -9` hoặc Task Kill cưỡng bức làm quy trình dừng thông thường vì JVM không có cơ hội chạy shutdown hook và giải phóng tài nguyên.

## 5. Request đang xử lý được đối xử như thế nào?

Một request đang xử lý có thể nằm ở nhiều giai đoạn:

- Đã được Connector nhận nhưng chưa vào servlet.
- Đang chạy trong filter hoặc servlet.
- Đang chờ database, HTTP client hoặc một dịch vụ bên ngoài.
- Đã chuyển sang asynchronous processing và chưa gọi `AsyncContext.complete()`.
- Đang stream response hoặc giữ kết nối lâu.

Đối với request đồng bộ, container phải quản lý vòng đời servlet sao cho `destroy()` không được gọi đồng thời với các lần gọi `service()` đang chạy trên servlet instance đó; việc dừng ứng dụng có thể phải chờ các lần gọi đang hoạt động kết thúc. Tuy vậy, thời gian chờ và cách xử lý request treo còn phụ thuộc Connector, Context, ứng dụng và cơ chế dừng của nền tảng.

Request bất đồng bộ cần được xử lý cẩn thận hơn. Servlet có thể trả quyền điều khiển cho container bằng `startAsync()` và hoàn tất sau đó bằng `complete()`, `dispatch()` hoặc timeout. Ứng dụng phải theo dõi các tác vụ async, hủy hoặc hoàn tất chúng theo chính sách shutdown và không để chúng chờ vô hạn.

Với WebSocket, SSE hoặc response streaming, kết nối có thể tồn tại lâu hơn request HTTP thông thường. Cần xác định rõ khi drain: có đóng kết nối ngay, gửi tín hiệu ứng dụng, cho phép hoàn tất trong một khoảng thời gian hay yêu cầu client reconnect. Không nên giả định tất cả kết nối lâu dài sẽ tự kết thúc trong timeout ngắn.

## 6. Drain traffic ở load balancer và reverse proxy

Tomcat không phải thành phần duy nhất quyết định request mới có được gửi đến instance hay không. Nếu instance nằm sau load balancer, reverse proxy, ingress hoặc service mesh, cần loại nó khỏi pool trước khi dừng.

Quy trình điển hình:

1. Health/readiness endpoint của instance chuyển sang `NOT_READY`.
2. Control plane cập nhật trạng thái target và ngừng gửi request mới.
3. Các kết nối keep-alive hiện tại được xử lý theo chính sách của proxy; request mới trên kết nối cũ vẫn cần được tính đến.
4. Chờ thời gian deregistration/drain đã cấu hình.
5. Bắt đầu dừng Tomcat.

Một số load balancer có thể tiếp tục dùng kết nối đã mở hoặc có khoảng trễ trước khi cập nhật trạng thái target. Vì vậy, readiness false không có nghĩa mọi request mới lập tức ngừng đến. Hãy đo thời gian hội tụ thực tế của nền tảng và cấu hình drain period đủ dài.

Nếu có nhiều lớp proxy, ví dụ CDN → ingress → service mesh → Tomcat, mỗi lớp có thể có connection pool và timeout riêng. Quy trình cần tính đến tất cả các lớp có thể gửi request tới instance.

## 7. Cấu hình graceful shutdown trong Spring Boot dùng Tomcat nhúng

Khi Tomcat được nhúng trong ứng dụng Spring Boot, có thể bật graceful shutdown qua cấu hình ứng dụng ở các phiên bản Spring Boot hỗ trợ tính năng này:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
```

`server.shutdown: graceful` yêu cầu web server ngừng nhận request mới và cho request đang xử lý thời gian hoàn tất. `spring.lifecycle.timeout-per-shutdown-phase` đặt giới hạn thời gian cho từng phase của lifecycle processor trong Spring; nó không phải tổng timeout của toàn bộ hệ thống vận hành.

Khi Spring ApplicationContext đóng, embedded web server được dừng theo lifecycle của ứng dụng. Các bean có callback dừng như `SmartLifecycle`, `DisposableBean` hoặc `@PreDestroy` có thể dùng để đóng executor, scheduler, consumer và resource do ứng dụng sở hữu. Thứ tự phụ thuộc phase và quan hệ lifecycle; cần thiết kế để thành phần nhận request dừng trước khi dependency mà request cần bị đóng.

Ví dụ một bean quản lý worker riêng:

```java
import jakarta.annotation.PreDestroy;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public class ReportWorker {
    private final ExecutorService executor;

    public ReportWorker(ExecutorService executor) {
        this.executor = executor;
    }

    @PreDestroy
    public void stop() throws InterruptedException {
        executor.shutdown();
        if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
            executor.shutdownNow();
        }
    }
}
```

Ví dụ này minh họa ý tưởng chờ worker hoàn tất; trong ứng dụng thực tế cần xử lý interruption đúng cách, bảo đảm executor được tạo và quản lý bởi Spring, và không gọi `shutdownNow()` khi chưa đánh giá tác động đến tác vụ đang ghi dữ liệu. Tên API annotation có thể khác tùy namespace và phiên bản framework.

`server.shutdown=graceful` là cấu hình của Spring Boot. Với Tomcat cài độc lập, không đặt thuộc tính này trong `server.xml` và mong nó có tác dụng; phải dùng cơ chế lifecycle của Tomcat cùng service manager và ứng dụng.

## 8. Timeout phải được thiết kế theo nhiều tầng

Graceful shutdown có nhiều timeout độc lập. Nếu timeout của tầng ngoài ngắn hơn thời gian cần thiết ở tầng trong, tiến trình có thể bị kết thúc trước khi ứng dụng hoàn tất.

| Tầng | Ví dụ timeout | Mục đích |
|---|---|---|
| Client | Request deadline | Giới hạn thời gian client chờ kết quả |
| Application | Database/HTTP client timeout | Tránh request chờ dependency vô hạn |
| Application lifecycle | Spring shutdown phase hoặc timeout worker | Chờ bean và background worker dừng |
| Load balancer | Deregistration delay / connection drain | Ngừng định tuyến và cho kết nối hiện tại kết thúc |
| Container platform | Termination grace period | Thời gian tổng từ khi bắt đầu terminate tới khi gửi tín hiệu cưỡng bức |
| Service manager | Stop timeout | Thời gian chờ tiến trình kết thúc trước hành động tiếp theo |

Ví dụ minh họa:

```text
Request deadline tối đa:              20 giây
Ứng dụng chờ lifecycle phase:         30 giây
Load balancer drain:                  35 giây
Orchestrator termination grace:       60 giây
```

Các con số trên chỉ minh họa cách tạo ngân sách thời gian, không phải giá trị khuyến nghị chung. Cần xác định timeout dựa trên p95/p99 latency, request dài nhất được hỗ trợ, thời gian đóng dependency và giới hạn của nền tảng.

Ngân sách tổng phải có phần dự phòng cho thời gian cập nhật readiness, drain, dừng web server, đóng worker và kết thúc JVM. Nếu orchestrator chỉ cho 30 giây nhưng ứng dụng có thể cần 45 giây để dừng, timeout Spring 45 giây không giúp ích: tiến trình ngoài vẫn có thể bị kill ở giây 30.

Timeout của request cũng cần nhỏ hơn thời gian drain tối đa theo chính sách. Nếu request có thể chạy vô hạn, graceful shutdown không thể đưa ra bảo đảm hoàn tất hữu hạn.

## 9. Background task, scheduler và message consumer

Request đang xử lý chỉ là một phần của công việc trong JVM. Ứng dụng có thể có scheduler, thread pool, message listener, batch worker hoặc tác vụ nền được tạo thủ công.

Khi bắt đầu shutdown, ứng dụng nên:

1. Ngừng nhận công việc mới từ scheduler, queue hoặc message broker.
2. Cho tác vụ đang chạy hoàn tất trong giới hạn đã định.
3. Commit hoặc rollback transaction theo kết quả thực tế.
4. Ack message chỉ sau khi công việc được xử lý thành công; nếu chưa hoàn tất, để message được retry theo cơ chế broker.
5. Đóng connection pool, client, file và các tài nguyên được sở hữu.

Không ack message trước khi công việc hoàn tất nếu hệ thống yêu cầu bảo đảm xử lý. Nếu tiến trình bị dừng giữa lúc xử lý và ack, message có thể được gửi lại; consumer cần idempotent hoặc có cơ chế chống xử lý trùng.

Không nên chỉ gọi `ExecutorService.shutdownNow()` ngay khi nhận tín hiệu dừng. Phương thức này yêu cầu thread dừng bằng interrupt; tác vụ chỉ dừng nếu code hợp tác với interrupt. Nó không rollback transaction hoặc tự phục hồi trạng thái nghiệp vụ.

## 10. Dừng có kiểm soát trong Docker và Kubernetes

### 10.1. Docker

Khi container nhận tín hiệu dừng, runtime thường gửi `SIGTERM` tới tiến trình PID 1, sau đó chờ khoảng grace period trước khi gửi `SIGKILL` nếu tiến trình chưa kết thúc. Tiến trình Java cần nhận được tín hiệu và có cơ hội chạy shutdown hook.

Ví dụ Docker Compose:

```yaml
services:
  tomcat:
    image: example/tomcat-app:1.0
    stop_grace_period: 60s
```

`stop_grace_period` là thời gian Docker chờ container dừng trước khi cưỡng bức. Giá trị cần lớn hơn thời gian drain và shutdown mà ứng dụng cần. Nếu entrypoint dùng shell wrapper, cần dùng `exec` để tiến trình Java trở thành tiến trình được signal trực tiếp hoặc bảo đảm wrapper forward signal đúng cách.

### 10.2. Kubernetes

Kubernetes có thể gọi `preStop` hook, gửi tín hiệu dừng tới container và chờ trong `terminationGracePeriodSeconds`. Readiness probe và endpoint của Service giúp loại Pod khỏi các endpoint phục vụ traffic, nhưng việc cập nhật endpoint và dừng kết nối không xảy ra tức thời.

Ví dụ cấu hình rút gọn:

```yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: tomcat
      image: example/tomcat-app:1.0
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 10"]
```

Đoạn `sleep` chỉ minh họa một khoảng chờ drain và không thay thế logic readiness hoặc shutdown của ứng dụng. Trong môi trường thực tế, nên thiết kế readiness để Pod ngừng nhận traffic, xác minh thời gian cập nhật EndpointSlice/ingress, rồi mới dừng server. `terminationGracePeriodSeconds` phải bao gồm cả thời gian chạy `preStop` và thời gian tiến trình kết thúc.

Nếu dùng Spring Boot embedded Tomcat, phối hợp `server.shutdown=graceful` với termination grace period. Nếu dùng Tomcat độc lập trong container, cần bảo đảm tín hiệu dừng được chuyển tới đúng tiến trình Tomcat và script/service wrapper không nuốt tín hiệu.

## 11. Shutdown hook và tín hiệu hệ điều hành

JVM hỗ trợ shutdown hook để ứng dụng hoặc framework thực hiện công việc dọn dẹp khi tiến trình nhận tín hiệu kết thúc có thể xử lý, chẳng hạn `SIGTERM` trên Unix-like systems hoặc lệnh dừng thông qua service manager. Tomcat và Spring Boot đều có cơ chế lifecycle/shutdown riêng được nối với quá trình đóng JVM.

Shutdown hook không được chạy trong mọi tình huống. Ví dụ `SIGKILL`, mất điện, kernel crash hoặc tiến trình bị terminate tức thời không cho JVM cơ hội thực thi hook. Vì vậy, không được dựa vào shutdown hook như cơ chế duy nhất bảo đảm dữ liệu nghiệp vụ được ghi an toàn.

Shutdown hook cũng có thể bị kẹt nếu chờ thread vô hạn hoặc phụ thuộc vào tài nguyên đã bị đóng. Các hook nên ngắn, có timeout và tránh deadlock giữa các thành phần cùng dừng.

Với Linux service manager, hãy cấu hình `ExecStop` và stop timeout phù hợp, chạy Tomcat dưới tài khoản riêng và để service manager gửi tín hiệu theo đúng quy trình. Với Windows Service, dùng cơ chế stop của service wrapper để yêu cầu JVM/Tomcat dừng; không kết thúc tiến trình Java bằng Task Manager như thao tác thường lệ.

## 12. Keep-alive, async và kết nối dài

Ngừng nhận request mới không đồng nghĩa tất cả socket đã đóng. HTTP keep-alive có thể giữ kết nối mở để tái sử dụng; một client có thể gửi request tiếp theo trên kết nối đã tồn tại. Reverse proxy cũng có thể giữ connection pool tới Tomcat.

Khi thiết kế drain, cần xem xét:

- Chính sách của load balancer đối với kết nối keep-alive đã mở.
- `keepAliveTimeout` và giới hạn request trên một kết nối của Connector.
- Request đang chạy và request tiếp theo trên cùng connection.
- Async Servlet và timeout của `AsyncContext`.
- WebSocket, SSE và streaming response.
- Client retry và khả năng reconnect sau khi instance bị loại khỏi pool.

Đối với kết nối dài, có thể cần gửi tín hiệu ứng dụng trước khi đóng, ví dụ thông báo client reconnect hoặc kết thúc stream ở một ranh giới dữ liệu an toàn. Nếu ứng dụng dùng WebSocket, cần có chiến lược reconnect, khôi phục session và xử lý message chưa xác nhận.

Không nên thay đổi `keepAliveTimeout` một cách tùy tiện để giải quyết mọi vấn đề drain. Giá trị quá thấp có thể làm tăng chi phí bắt tay kết nối; quá cao có thể kéo dài thời gian giữ socket. Cần đo hành vi thực tế giữa client, proxy và Connector.

## 13. Xử lý khi request không hoàn tất đúng hạn

Không thể chờ vô hạn trong production. Khi hết drain timeout, hệ thống cần một chính sách rõ ràng:

- Request đọc dữ liệu có thể bị hủy và client được yêu cầu retry.
- Giao dịch ghi phải bảo đảm transaction commit/rollback nhất quán; client nên dùng idempotency key khi retry thao tác có thể tạo side effect.
- Tác vụ dài nên được chuyển thành job bền vững trong queue thay vì giữ HTTP request mở quá lâu.
- Message consumer cần để message chưa ack được broker phân phối lại và bảo đảm xử lý lặp an toàn.
- Kết nối WebSocket/SSE cần thông báo reconnect hoặc có giao thức phục hồi.

Nếu timeout kết thúc, việc terminate tiến trình có thể cắt ngang công việc còn lại. Hãy ghi log request đang hoạt động, thời gian xử lý, trace ID và lý do dừng để phục vụ điều tra. Không ghi thông tin nhạy cảm hoặc payload bí mật vào log shutdown.

## 14. Kiểm thử graceful shutdown

Graceful shutdown phải được kiểm thử với request thực tế, không chỉ xác nhận process exit code bằng 0.

Một kịch bản kiểm thử có thể thực hiện trong môi trường staging:

1. Khởi động ít nhất hai instance sau load balancer.
2. Gửi một request cố ý kéo dài, ví dụ endpoint thử nghiệm chờ 15 giây trước khi trả response.
3. Trong khi request đang chạy, đánh dấu một instance không ready và bắt đầu drain.
4. Gửi thêm request mới và xác nhận load balancer chuyển chúng sang instance còn lại.
5. Quan sát request đang chạy trên instance bị drain có hoàn tất trong timeout hay không.
6. Kiểm tra log để xác nhận Context, worker, pool và JVM đã dừng đúng thứ tự.
7. Lặp lại với request timeout, async request, database transaction và kết nối dài nếu ứng dụng có sử dụng.
8. Thử một request vượt quá shutdown timeout để xác nhận chính sách terminate và phục hồi hoạt động như thiết kế.

Các chỉ số nên thu thập:

| Chỉ số | Điều cần xác nhận |
|---|---|
| Số request đang hoạt động | Giảm về 0 trước khi tiến trình kết thúc, nếu timeout cho phép |
| Tỷ lệ 5xx và connection reset | Không tăng bất thường trong thời gian deploy/drain |
| Thời gian drain | Nằm trong ngân sách timeout đã định |
| Số thread còn sống | Không còn thread ứng dụng ngoài dự kiến sau shutdown |
| Connection pool | Đã đóng hoặc trả về trạng thái hợp lệ |
| Message chưa ack | Được retry theo chính sách broker |
| JVM/process | Kết thúc trước thời hạn cưỡng bức |

Không dùng endpoint sleep hoặc test hook trong production. Kịch bản kiểm thử nên chạy ở staging hoặc môi trường thử nghiệm cô lập với dữ liệu giả lập.

## 15. Lỗi thường gặp và hướng điều tra

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Request bị reset ngay khi deploy | Tiến trình bị kill trước khi drain hoàn tất hoặc proxy vẫn gửi traffic | Kiểm tra termination grace period, deregistration delay và signal flow |
| Readiness đã false nhưng vẫn có request mới | Control plane chưa cập nhật, proxy giữ connection hoặc client gọi trực tiếp | Kiểm tra EndpointSlice/target state, keep-alive và đường mạng bỏ qua load balancer |
| Tomcat không dừng trước timeout | Request treo, async context chưa hoàn tất hoặc shutdown hook chờ vô hạn | Thread dump, active request, async timeout và log lifecycle |
| Process dừng nhưng worker còn mất dữ liệu | Background task không được drain hoặc ack/commit sai thời điểm | Kiểm tra scheduler, executor, message consumer và transaction boundary |
| Spring Boot dừng sớm | Chưa bật graceful shutdown hoặc timeout phase quá ngắn | Kiểm tra `server.shutdown`, lifecycle phase và thời gian terminate của nền tảng |
| Shutdown hook không chạy | Dùng `SIGKILL`, crash hoặc wrapper không forward signal | Kiểm tra PID 1, entrypoint, service manager và exit signal |
| Deploy kéo dài bất thường | Drain timeout lớn, request dài hoặc kết nối không kết thúc | Phân loại request, kiểm tra p95/p99, async, SSE/WebSocket và client retry |
| Lỗi trùng giao dịch sau retry | Client không biết request trước đã commit hay chưa | Dùng idempotency key, transaction log và cơ chế deduplication |

Khi điều tra, hãy ghi nhận mốc thời gian: readiness đổi lúc nào, target bị deregister lúc nào, lệnh stop được gửi lúc nào, Connector bắt đầu ngừng nhận request lúc nào và JVM kết thúc lúc nào. Timeline này giúp tìm ra timeout hoặc khoảng trống giữa các lớp.

## 16. Checklist thiết kế cho production

- Có readiness riêng với liveness; khi bắt đầu shutdown, readiness chuyển sang không sẵn sàng.
- Load balancer hoặc ingress có drain/deregistration delay được đo kiểm.
- Request và dependency có timeout hữu hạn.
- Các endpoint dài, async, streaming và WebSocket có chính sách shutdown riêng.
- Background worker và message consumer có thể ngừng nhận việc mới, drain hoặc retry an toàn.
- Database transaction và side effect có ranh giới rõ; thao tác retry có idempotency khi cần.
- Spring Boot hoặc Tomcat được cấu hình graceful shutdown phù hợp với mô hình triển khai.
- Timeout của ứng dụng, service manager và orchestrator tương thích, có dự phòng.
- Tín hiệu dừng được chuyển đến đúng tiến trình Java; tránh wrapper nuốt tín hiệu.
- Có log, metric và trace đủ để biết request nào còn hoạt động khi shutdown.
- Đã kiểm thử cả trường hợp hoàn tất đúng hạn và trường hợp phải terminate khi hết timeout.

## 17. Tự kiểm tra kiến thức

1. Vì sao đánh dấu instance không ready trước khi dừng Tomcat?
2. Phân biệt drain period của load balancer với shutdown timeout của ứng dụng.
3. Khi một servlet đang xử lý request đồng bộ, container phải lưu ý điều gì trước khi gọi `destroy()`?
4. Vì sao AsyncContext, WebSocket và SSE cần chính sách shutdown riêng?
5. `server.shutdown=graceful` thuộc cấu hình nào và có áp dụng trực tiếp cho Tomcat độc lập không?
6. Nếu `terminationGracePeriodSeconds` ngắn hơn timeout của Spring lifecycle, điều gì có thể xảy ra?
7. Vì sao không nên dùng `kill -9` như quy trình dừng Tomcat thông thường?
8. Làm thế nào để message consumer xử lý an toàn khi tiến trình dừng giữa lúc xử lý message và ack?

## 18. Kết luận

Dừng có kiểm soát là một quy trình phối hợp giữa load balancer, Connector, Tomcat lifecycle, ứng dụng và service manager. Trước hết cần ngừng định tuyến traffic mới, sau đó cho request và công việc đang chạy một khoảng thời gian hữu hạn để hoàn tất, cuối cùng mới kết thúc JVM. Muốn quy trình đáng tin cậy, ứng dụng phải quản lý async request, kết nối dài, background worker và transaction; các timeout phải được thiết kế nhất quán từ client đến orchestrator. Hãy kiểm thử graceful shutdown như một luồng production thực tế và chuẩn bị chính sách phục hồi cho công việc không thể hoàn tất trước deadline.
