# Xử lý SIGTERM, hoàn tất yêu cầu đang chạy và đóng kết nối

> **Chương:** Chuẩn bị ứng dụng để chạy đúng trong container

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Để một ứng dụng chạy ổn định trong container, nó cần biết dừng đúng cách khi runtime yêu cầu kết thúc tiến trình.

Khi container được triển khai lại, scale down hoặc dừng, container engine thường gửi **SIGTERM** đến tiến trình chính. Ứng dụng cần tiếp nhận tín hiệu, ngừng nhận công việc mới, cho request hoặc job đang xử lý hoàn tất trong giới hạn thời gian, đóng kết nối đến dependency và thoát với trạng thái rõ ràng. Quy trình đó được gọi là *graceful shutdown*.

Nếu ứng dụng bỏ qua SIGTERM, đóng kết nối quá sớm hoặc chờ vô hạn, runtime có thể buộc kết thúc bằng SIGKILL. Khi ấy, request đang xử lý có thể thất bại, message có thể bị xử lý dở, transaction có thể không hoàn tất và log cuối cùng có thể chưa được ghi. Bài viết trình bày cách thiết kế trình tự dừng cho HTTP service và worker, cách triển khai trong ứng dụng, và cách phối hợp thời gian chờ với Docker hoặc Kubernetes.

## 1. Graceful shutdown là gì?

Graceful shutdown là quá trình ứng dụng chủ động chuyển từ trạng thái phục vụ bình thường sang trạng thái kết thúc có kiểm soát. Mục tiêu là dừng nhận việc mới, hoàn thành hoặc xử lý an toàn công việc đang diễn ra, giải phóng tài nguyên và kết thúc trước deadline của nền tảng.

Một trình tự tổng quát:

```mermaid
flowchart TD
    A["Nhận SIGTERM"] --> B["Đánh dấu ứng dụng đang shutdown"]
    B --> C["Chuyển readiness sang not ready"]
    C --> D["Ngừng nhận request/job mới"]
    D --> E["Drain request và job đang chạy"]
    E --> F["Đóng kết nối và dependency"]
    F --> G["Flush log, metric và dữ liệu cần thiết"]
    G --> H["Thoát tiến trình"]
    E -->|Hết deadline| I["Áp dụng chính sách timeout"]
    I --> F
```

Các bước cần được phối hợp theo thứ tự. Ví dụ, nếu đóng database pool trước khi HTTP request đang chạy hoàn tất, handler có thể gặp lỗi khi đang truy vấn. Nếu đóng message broker trước khi worker xác nhận hoặc trả lại message đang xử lý, hệ thống có thể mất khả năng hoàn tất công việc đúng cách.

Graceful shutdown không có nghĩa là giữ mọi request mở vô hạn. Ứng dụng phải có deadline. Công việc không thể hoàn tất trong thời gian cho phép cần được hủy có kiểm soát, trả lại queue, đánh dấu retry hoặc kết thúc theo chính sách nghiệp vụ.

## 2. Phân biệt tín hiệu dừng và trạng thái ứng dụng

SIGTERM là tín hiệu yêu cầu tiến trình kết thúc. Nó không tự biết ứng dụng đang có bao nhiêu request, worker hay kết nối. Mã ứng dụng phải chuyển tín hiệu hệ điều hành thành quy trình shutdown của chính nó.

| Thành phần | Vai trò |
|---|---|
| SIGTERM | Yêu cầu ứng dụng kết thúc; thường là tín hiệu dừng mặc định của container |
| SIGINT | Tín hiệu ngắt, thường xuất hiện khi người dùng nhấn Ctrl+C |
| SIGKILL | Buộc kernel kết thúc tiến trình; ứng dụng không thể bắt hoặc xử lý |
| Readiness | Cho nền tảng biết instance có nên nhận traffic mới hay không |
| Liveness | Cho nền tảng biết tiến trình có còn hoạt động theo tiêu chí kiểm tra hay không |
| Grace period | Thời gian nền tảng chờ ứng dụng kết thúc trước khi cưỡng bức dừng |

Readiness và liveness có mục đích khác nhau. Khi shutdown bắt đầu, ứng dụng thường cần chuyển readiness sang not ready để hệ thống điều phối ngừng gửi traffic mới. Không nên cố ý làm liveness thất bại để kích hoạt restart trong khi ứng dụng đang drain; việc đó có thể khiến nền tảng giết tiến trình trước khi cleanup hoàn tất.

Ứng dụng nên có một trạng thái nội bộ như `shuttingDown`. Trạng thái này được dùng để từ chối hoặc điều hướng công việc mới, trả readiness false và bảo đảm handler tín hiệu chỉ khởi chạy quy trình shutdown một lần.

## 3. Thiết kế trình tự shutdown cho HTTP service

Với một HTTP service, các bước phổ biến là:

1. Đặt cờ shutdown để không nhận thêm công việc mới.
2. Chuyển readiness sang not ready.
3. Ngừng accept kết nối mới tại listener.
4. Cho request đang xử lý hoàn tất trong thời gian cho phép.
5. Xử lý kết nối dài như WebSocket, streaming hoặc HTTP/2 theo chính sách riêng.
6. Đóng client connection pool, database pool và các dependency sau khi handler đã hoàn tất.
7. Flush log và telemetry, sau đó thoát.

### 3.1. Ngừng nhận request mới

Khi bắt đầu shutdown, server cần ngừng nhận kết nối mới hoặc từ chối request mới một cách rõ ràng. Tùy HTTP server, thao tác này có thể được gọi là `shutdown`, `close`, `drain` hoặc `stop accepting`.

Không nên chỉ trả readiness false rồi để listener tiếp tục nhận traffic vô thời hạn. Readiness update cần thời gian lan truyền qua endpoint controller, load balancer hoặc service mesh. Trong khoảng chuyển tiếp, có thể vẫn có request đến instance. Server phải có hành vi xử lý an toàn cho tình huống đó.

Một số hệ thống dùng khoảng chờ ngắn giữa lúc đánh dấu not ready và lúc đóng listener để endpoint được cập nhật. Khoảng chờ này phải được đo và tính vào grace period; không đặt một sleep tùy ý quá dài.

### 3.2. Hoàn tất request đang chạy

Sau khi ngừng nhận công việc mới, server cần đợi các request đã bắt đầu xử lý. Một request có thể đang:

- Đọc hoặc ghi database.
- Gọi API của service khác.
- Ghi file hoặc object storage.
- Gửi message hoặc cập nhật trạng thái nghiệp vụ.
- Truyền response lớn hoặc stream dữ liệu.

Nếu kết thúc tiến trình giữa transaction, ứng dụng cần dựa vào transaction boundary và cơ chế retry/idempotency để phục hồi. Không phải mọi request đều có thể được hoàn tất an toàn; request vượt deadline cần bị hủy theo quy tắc của ứng dụng và trả lỗi phù hợp nếu kết nối còn tồn tại.

### 3.3. Xử lý kết nối dài

Keep-alive, WebSocket, Server-Sent Events, streaming response và gRPC stream có vòng đời dài hơn một request ngắn. Server cần xác định:

- Có cho stream hiện tại hoàn tất không?
- Có gửi thông báo close hoặc reconnect cho client không?
- Có deadline tối đa cho kết nối đang mở không?
- Có cơ chế client reconnect sang instance khác không?
- Có cần gửi mã trạng thái hoặc trailer báo server đang shutdown không?

Nếu không quản lý kết nối dài, một vài client có thể giữ server sống đến khi runtime hết grace period và gửi SIGKILL.

## 4. Ví dụ Node.js: đóng HTTP server và chờ request hoàn tất

Node.js cho phép gọi `server.close()` để ngừng nhận kết nối mới và đợi các kết nối đang hoạt động đóng. Các phiên bản Node.js hiện đại còn đóng những kết nối keep-alive đang idle khi `server.close()` được gọi. Với phiên bản cũ hoặc loại kết nối đặc biệt, cần kiểm tra tài liệu của phiên bản đang dùng và có thể quản lý socket rõ ràng.

Ví dụ minh họa một server có readiness state và deadline:

```javascript
const http = require("node:http");

let shuttingDown = false;

const server = http.createServer(async (req, res) => {
  if (shuttingDown) {
    res.writeHead(503, { "Connection": "close" });
    res.end("server is shutting down");
    return;
  }

  if (req.url === "/ready") {
    res.writeHead(200);
    res.end("ready");
    return;
  }

  // Xử lý request nghiệp vụ tại đây.
  res.writeHead(200);
  res.end("ok");
});

server.listen(3000);

function closeHttpServer() {
  return new Promise((resolve, reject) => {
    server.close((error) => {
      if (error) reject(error);
      else resolve();
    });
  });
}

let shutdownStarted = false;

async function shutdown(signal) {
  if (shutdownStarted) return;
  shutdownStarted = true;
  shuttingDown = true;

  console.log("received", signal, "- starting graceful shutdown");

  const deadlineMs = 25000;
  const timer = setTimeout(() => {
    console.error("shutdown deadline exceeded");
    // Chỉ cưỡng bức đóng kết nối sau khi đã hết thời gian drain.
    if (server.closeAllConnections) {
      server.closeAllConnections();
    }
  }, deadlineMs);

  try {
    await closeHttpServer();

    // Chỉ đóng dependency sau khi HTTP handler đã hoàn tất.
    await databasePool.end();
    await messageClient.close();

    console.log("shutdown completed");
    process.exitCode = 0;
  } catch (error) {
    console.error("shutdown failed", error);
    process.exitCode = 1;
  } finally {
    clearTimeout(timer);
  }
}

process.once("SIGTERM", () => shutdown("SIGTERM"));
process.once("SIGINT", () => shutdown("SIGINT"));
```

Trong ví dụ, `databasePool` và `messageClient` đại diện cho client thực tế của ứng dụng; cần thay bằng API đóng kết nối của thư viện đang dùng. Khi server đóng xong, các handler đã hoàn tất nên mới đóng dependency. Timer chỉ minh họa giới hạn thời gian; ứng dụng production cần bảo đảm timer có thể kích hoạt hành động timeout thực sự và không bị xóa trước khi các tác vụ bị treo kết thúc.

Trong Node.js, `server.closeAllConnections()` có ở các phiên bản hỗ trợ tương ứng và đóng các kết nối HTTP đang mở; nó không thay thế việc quản lý socket đã upgrade như WebSocket. Nếu ứng dụng dùng WebSocket hoặc raw TCP, cần lưu danh sách socket và yêu cầu chúng đóng, sau đó mới destroy các socket còn sót khi deadline hết.

Với service production, nên tách riêng:
- `markNotReady()` để cập nhật readiness.
- `stopAccepting()` để đóng listener.
- `waitForInflightRequests()` để drain handler.
- `closeDependencies()` để đóng database, broker và client pool.
- `flushTelemetry()` để đẩy log/metric còn lại.

Cách tách này giúp kiểm thử từng bước và tránh một handler tín hiệu chứa quá nhiều logic không thể quan sát.

## 5. Ví dụ Go: dùng http.Server.Shutdown

Trong Go, `http.Server.Shutdown(ctx)` là API dành cho graceful shutdown. Nó đóng listener, đóng các kết nối idle và chờ kết nối đang hoạt động trở về idle cho đến khi hoàn tất hoặc context hết hạn.

Ví dụ:

```go
package main

import (
    "context"
    "errors"
    "log"
    "net/http"
    "os"
    "os/signal"
    "syscall"
    "time"
)

func main() {
    mux := http.NewServeMux()
    mux.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
        // Xử lý request; không giữ tài nguyên lâu hơn cần thiết.
        _, _ = w.Write([]byte("ok"))
    })

    server := &http.Server{
        Addr:              ":8080",
        Handler:           mux,
        ReadHeaderTimeout: 5 * time.Second,
    }

    serveErr := make(chan error, 1)
    go func() {
        err := server.ListenAndServe()
        if !errors.Is(err, http.ErrServerClosed) {
            serveErr <- err
            return
        }
        serveErr <- nil
    }()

    signalCtx, stopSignals := signal.NotifyContext(
        context.Background(),
        syscall.SIGTERM,
        syscall.SIGINT,
    )
    defer stopSignals()

    select {
    case <-signalCtx.Done():
        log.Println("shutdown signal received")
    case err := <-serveErr:
        if err != nil {
            log.Printf("HTTP server failed: %v", err)
        }
        return
    }

    shutdownCtx, cancel := context.WithTimeout(
        context.Background(),
        25*time.Second,
    )
    defer cancel()

    if err := server.Shutdown(shutdownCtx); err != nil {
        log.Printf("graceful shutdown timed out: %v", err)
        if closeErr := server.Close(); closeErr != nil {
            log.Printf("forced server close failed: %v", closeErr)
        }
    }

    // Đóng database và các client sau khi handler đã drain.
    // Ví dụ: database.Close(), transport.CloseIdleConnections().
    log.Println("shutdown complete")
}
```

Đây là khung minh họa; chương trình thực tế cần kết hợp lỗi từ goroutine server, dừng background worker và đóng dependency theo thứ tự. `Shutdown` không đợi các kết nối hijacked như WebSocket; ứng dụng phải quản lý chúng riêng. Nếu cần dừng worker, hãy yêu cầu worker ngừng nhận job mới và chờ job đang xử lý trước khi đóng client hoặc database mà worker sử dụng.

## 6. Ứng dụng Java và Spring Boot

Với ứng dụng Java, JVM có thể chạy shutdown hook khi tiến trình nhận SIGTERM. Framework thường quản lý vòng đời bean và cho phép đóng các pool, executor hoặc client trong giai đoạn context shutdown.

Spring Boot hỗ trợ graceful shutdown cho embedded web server. Có thể cấu hình:

```properties
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=25s
```

Khi ApplicationContext bắt đầu đóng, web server ngừng nhận request mới và cho các request đang xử lý hoàn tất trong khoảng timeout của lifecycle phase. Giá trị cần được điều chỉnh theo thời gian dừng của workload và grace period bên ngoài.

Các bean quản lý tài nguyên nên đóng bằng lifecycle callback phù hợp như `@PreDestroy`, `DisposableBean` hoặc cơ chế lifecycle của Spring. Ví dụ, một bean có thể đóng client do chính nó sở hữu:

```java
@Component
public class ExternalClientLifecycle {

    private final ExternalClient client;

    public ExternalClientLifecycle(ExternalClient client) {
        this.client = client;
    }

    @PreDestroy
    public void close() {
        client.close();
    }
}
```

Không nên đóng database pool hoặc client dùng chung trước khi web request và worker đã kết thúc. Hãy xác định thứ tự lifecycle và quan hệ phụ thuộc giữa bean. Nếu có executor hoặc scheduled task, cấu hình để ngừng nhận task mới và chờ task đang chạy trong một khoảng giới hạn.

Kiểm thử bằng cách gửi SIGTERM đến container và theo dõi log shutdown. Đảm bảo thời gian dừng thực tế nằm trong giới hạn `spring.lifecycle.timeout-per-shutdown-phase` và grace period của Docker hoặc orchestrator.

## 7. Dừng background worker và xử lý message an toàn

HTTP request không phải loại công việc duy nhất cần drain. Worker thường nhận job từ message broker, queue hoặc scheduler. Khi nhận SIGTERM, worker cần ngừng lấy job mới trước khi đóng kết nối broker.

Trình tự thường dùng:

1. Đánh dấu worker đang shutdown để readiness hoặc trạng thái quản lý phản ánh đúng.
2. Tạm dừng consumer hoặc ngừng poll/receive message mới.
3. Chờ các job đang xử lý hoàn tất trong deadline.
4. Với job chưa hoàn tất, áp dụng chính sách retry, nack/requeue hoặc visibility timeout của hệ thống queue.
5. Commit/ack những job đã hoàn tất theo đúng semantics của broker.
6. Đóng consumer, producer, broker connection và các dependency khác.

Không ack message trước khi xử lý xong nếu hệ thống yêu cầu at-least-once delivery; nếu tiến trình chết sau ack nhưng trước khi ghi kết quả, message có thể mất khỏi queue trong khi công việc chưa hoàn tất. Ngược lại, nếu job hoàn tất nhưng chưa ack, message có thể được gửi lại. Thiết kế handler idempotent để xử lý việc giao lại an toàn.

Ví dụ pseudocode:

```text
on SIGTERM:
    mark_not_ready()
    stop_receiving_new_messages()

    wait_until_inflight_jobs_finish(deadline)

    for each unfinished_job:
        release_or_requeue(unfinished_job)

    close_consumer()
    close_database_pool()
    flush_logs()
    exit
```

Nếu worker xử lý job lâu hơn grace period, hãy cân nhắc chia job thành bước nhỏ, lưu checkpoint hoặc hỗ trợ resume. Tăng grace period có thể giúp một số job hoàn tất, nhưng không thay thế thiết kế phục hồi khi tiến trình bị dừng đột ngột.

## 8. Đóng kết nối theo đúng thứ tự

Các kết nối outbound thường gồm database pool, HTTP client, message broker, cache, object storage, telemetry exporter và file handle. Đóng chúng quá sớm có thể làm request đang chạy thất bại.

Thứ tự tham khảo cho HTTP service:

| Giai đoạn | Hành động | Lý do |
|---|---|---|
| 1 | Đánh dấu not ready | Hạn chế traffic mới từ hệ thống điều phối |
| 2 | Ngừng accept request mới | Bắt đầu drain ở listener |
| 3 | Chờ request đang chạy | Handler còn có thể cần dependency |
| 4 | Dừng worker và scheduler | Không tạo thêm công việc trong lúc shutdown |
| 5 | Đóng database/broker/client pool | Giải phóng kết nối sau khi công việc đã dừng |
| 6 | Flush log và telemetry | Ghi nhận kết quả shutdown |
| 7 | Thoát | Hoàn tất vòng đời tiến trình |

Trong hệ thống có cả HTTP server và worker, thứ tự dừng cần dựa vào quan hệ giữa chúng. Có thể cần dừng scheduler và producer trước để không tạo thêm việc; sau đó drain consumer, drain HTTP request rồi mới đóng dependency dùng chung.

Không đóng một client dùng chung từ nhiều thành phần cho đến khi tất cả thành phần đã hoàn tất. Có thể dùng một shutdown coordinator để điều phối theo giai đoạn, thay vì để mỗi thành phần tự xử lý SIGTERM và đóng tài nguyên độc lập.

## 9. Deadline và timeout nhiều tầng

Grace period của container là giới hạn bên ngoài. Ứng dụng nên có deadline nội bộ ngắn hơn giới hạn đó để còn thời gian đóng dependency, flush log và thoát.

Ví dụ minh họa:

```text
Container termination grace period: 40 giây
├── Đánh dấu not ready và ngừng nhận việc mới: 2 giây
├── Drain request/job đang chạy: tối đa 25 giây
├── Đóng dependency: tối đa 8 giây
└── Flush log và thoát: tối đa 3 giây
```

Các con số phải dựa trên số liệu của workload. Nếu runtime gửi SIGKILL sau 30 giây nhưng ứng dụng cần 35 giây để drain, cấu hình sẽ không đạt mục tiêu.

Nên xác định riêng:
- Deadline tổng thể của shutdown.
- Timeout drain request.
- Timeout cho từng dependency khi đóng.
- Thời gian dự phòng để flush log và hoàn tất tiến trình.

Mỗi giai đoạn phải tuân thủ deadline tổng thể. Không nên để từng dependency có timeout dài độc lập khiến tổng thời gian vượt grace period.

Khi deadline hết, cần có chính sách rõ: hủy request còn lại, đóng socket, trả lại job chưa hoàn tất, ghi log timeout và thoát. Không chờ vô hạn vì orchestrator cuối cùng vẫn sẽ cưỡng bức kết thúc.

## 10. Phối hợp với Docker

Docker gửi stop signal đã cấu hình cho image/container. Thông thường đó là SIGTERM. Nếu tiến trình chưa kết thúc sau timeout của lệnh `docker stop`, Docker gửi SIGKILL.

Ví dụ:

```bash
docker stop --time 40 api-service
```

Có thể cấu hình thời gian chờ mặc định khi tạo container:

```bash
docker run -d \
  --name api-service \
  --stop-timeout 40 \
  api-image:1.0
```

Với Docker Compose:

```yaml
services:
  api:
    image: api-image:1.0
    stop_grace_period: 40s
```

Giá trị `stop_grace_period` cần lớn hơn thời gian shutdown nội bộ có dự phòng. Nếu Dockerfile khai báo STOPSIGNAL khác SIGTERM, Docker sẽ dùng stop signal đã cấu hình, trừ khi lệnh vận hành ghi đè.

Đảm bảo tiến trình ứng dụng thực sự nhận tín hiệu. Ưu tiên exec form cho ENTRYPOINT/CMD:

```dockerfile
ENTRYPOINT ["node", "server.js"]
```

Nếu shell script là entrypoint, script nên dùng `exec` để thay thế shell bằng ứng dụng sau khi chuẩn bị xong. Nếu không, shell trung gian có thể giữ PID 1 và không chuyển tiếp tín hiệu như ứng dụng mong đợi. Với nhiều tiến trình con, cân nhắc init nhỏ và kiểm tra cách init chuyển tiếp signal, thu gom zombie process.

## 11. Phối hợp với Kubernetes

Khi Pod bị kết thúc, Kubernetes bắt đầu grace period, chạy `preStop` hook nếu có, sau đó gửi tín hiệu TERM đến tiến trình trong container theo cơ chế runtime. Khi hết grace period, tiến trình còn lại có thể bị kết thúc cưỡng bức.

Một số điểm cần lưu ý:

- `terminationGracePeriodSeconds` đặt thời gian chờ tổng thể của Pod.
- Thời gian chạy `preStop` hook được tính vào grace period; hook không tạo thêm một khoảng thời gian miễn phí sau deadline.
- Ứng dụng nên chuyển readiness sang not ready và ngừng nhận request mới khi shutdown bắt đầu.
- Việc cập nhật EndpointSlice và load balancer có độ trễ; không giả định traffic dừng tức thì.
- `preStop` có thể dùng cho thao tác drain cụ thể nếu cần, nhưng cần bảo đảm ứng dụng vẫn có đủ thời gian sau đó để xử lý SIGTERM và thoát.

Ví dụ cấu hình:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 40
      containers:
        - name: api
          image: api-image:1.0
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
```

Ví dụ này chỉ minh họa thời gian chờ và readiness probe. Endpoint `/ready` cần phản ánh trạng thái shutdown của ứng dụng. Không nên dựa vào probe để thay thế việc ngừng listener hoặc drain request bên trong server.

Trong rolling update, nhiều Pod có thể bị thay thế theo chiến lược Deployment. Readiness, `maxUnavailable`, `maxSurge`, thời gian drain và năng lực của các Pod còn lại cần được phối hợp để không làm giảm dịch vụ quá mức.

## 12. PID 1, entrypoint và chuyển tiếp tín hiệu

Trong PID namespace của container, tiến trình chính thường là PID 1. Cách khởi chạy ứng dụng ảnh hưởng đến việc tín hiệu được nhận và chuyển tiếp.

Exec form:

```dockerfile
CMD ["java", "-jar", "/app/app.jar"]
```

Shell form:

```dockerfile
CMD java -jar /app/app.jar
```

Shell form có thể tạo shell trung gian. Nếu shell không chuyển tiếp tín hiệu, ứng dụng con không nhận được yêu cầu dừng. Dùng exec form hoặc wrapper script có `exec "$@"` để ứng dụng trở thành tiến trình chính.

Nếu ứng dụng chạy nhiều process, cần supervisor hoặc init phù hợp để quản lý tiến trình con. Không nên dựa vào việc gửi SIGTERM đến một shell rồi hy vọng mọi process con đều dừng đúng cách. Kiểm tra process tree trong container và thử nghiệm hành vi stop thực tế.

## 13. Quan sát và kiểm thử graceful shutdown

Một bài kiểm thử cần xác nhận cả thứ tự và thời gian, không chỉ việc container chuyển sang exited.

Có thể thực hiện:

1. Khởi chạy ứng dụng với endpoint hoặc worker tạo công việc kéo dài có kiểm soát.
2. Gửi một số request và giữ chúng đang xử lý.
3. Gửi SIGTERM hoặc chạy `docker stop`.
4. Quan sát readiness chuyển sang not ready.
5. Xác nhận request mới không được nhận vào instance đang dừng.
6. Xác nhận request đang chạy được hoàn tất hoặc bị hủy theo deadline.
7. Xác nhận worker ngừng nhận job mới và xử lý message đang chạy đúng semantics.
8. Xác nhận database, broker và HTTP client được đóng sau khi handler/worker hoàn tất.
9. Kiểm tra log, exit code và tổng thời gian shutdown.
10. Thử một tình huống vượt deadline để xác nhận timeout path hoạt động.

Các lệnh quan sát Docker:

```bash
docker stop --time 40 api-service
docker logs --timestamps api-service
docker inspect --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} FinishedAt={{.State.FinishedAt}}' api-service
```

Có thể thêm log theo từng mốc, ví dụ `shutdown_started`, `readiness_disabled`, `listener_closed`, `inflight_drained`, `database_closed`, `shutdown_completed` và `shutdown_timeout`. Không ghi token, payload nhạy cảm hoặc dữ liệu cá nhân vào log chỉ để phục vụ shutdown.

Kiểm thử ít nhất các tình huống:
- Không có request đang chạy.
- Có request ngắn và request dài.
- Client giữ keep-alive hoặc kết nối WebSocket.
- Dependency không phản hồi khi đóng.
- Worker đang xử lý message.
- SIGTERM được gửi lặp lại.
- Deadline drain bị vượt quá.
- Ứng dụng đang gặp lỗi khi shutdown.

Handler nên idempotent: nếu nhận nhiều tín hiệu hoặc nhiều lời gọi shutdown, không khởi động nhiều quy trình cleanup cạnh tranh.

## 14. Lỗi thường gặp

**Container bị SIGKILL sau mỗi lần deploy.** Kiểm tra ứng dụng có handler SIGTERM không, tiến trình có nhận được signal không và thời gian drain có vượt grace period không.

**Request đang chạy bị lỗi khi shutdown.** Có thể listener hoặc dependency bị đóng trước khi handler hoàn tất. Sắp xếp lại trình tự để ngừng nhận việc mới, drain handler rồi mới đóng dependency.

**Readiness đã false nhưng vẫn có request đến.** Endpoint controller hoặc load balancer cần thời gian cập nhật; kết nối đã thiết lập cũng có thể gửi thêm request. Server cần xử lý trạng thái draining và giới hạn request mới.

**Worker nhận job mới trong khi đang dừng.** Dừng consumer/poll trước, sau đó chờ in-flight job hoàn tất. Không đóng broker connection khi worker còn cần ack hoặc nack.

**Database connection bị đóng quá sớm.** Đóng pool sau khi HTTP handler và background worker đã dừng. Quản lý thứ tự lifecycle của các thành phần dùng chung.

**Shutdown không kết thúc.** Tìm goroutine/thread, socket, timer, worker hoặc client connection còn mở. Mọi bước cần timeout và có log cho biết đang chờ tài nguyên nào.

**Log cuối cùng bị thiếu.** Flush logger/telemetry trước khi tiến trình thoát; tránh gọi `process.exit()` quá sớm trong Node.js khi còn dữ liệu bất đồng bộ cần ghi.

**Shell nhận tín hiệu nhưng ứng dụng không dừng.** Dùng exec form hoặc `exec` trong wrapper script; xác nhận process tree và PID 1.

**Grace period của orchestrator ngắn hơn deadline ứng dụng.** Điều chỉnh deadline nội bộ và cấu hình Docker/Kubernetes để ứng dụng có đủ thời gian, đồng thời chừa khoảng dự phòng.

## 15. Checklist triển khai

Trước khi phát hành containerized application, xác nhận:

- Ứng dụng đăng ký handler cho SIGTERM hoặc stop signal đã cấu hình.
- Handler chỉ khởi động shutdown một lần và có thể quan sát qua log/metric.
- Readiness chuyển sang not ready khi bắt đầu dừng.
- Listener ngừng nhận request mới.
- Request đang chạy được drain trong giới hạn thời gian.
- WebSocket, streaming, HTTP/2 và kết nối dài có chính sách đóng rõ ràng.
- Worker ngừng nhận job mới, xử lý ack/retry an toàn.
- Dependency chỉ đóng sau khi các thành phần đang dùng chúng đã dừng.
- Mỗi bước cleanup có timeout và shutdown có deadline tổng.
- ENTRYPOINT/CMD chuyển tiếp tín hiệu đến đúng tiến trình.
- Grace period của Docker/Kubernetes lớn hơn deadline nội bộ và có dự phòng.
- Đã kiểm thử cả đường đi thành công lẫn timeout path.

## 16. Kết luận

Xử lý SIGTERM đúng cách giúp ứng dụng trong container dừng có kiểm soát khi deploy, scale down hoặc shutdown node. Quy trình nên chuyển readiness sang not ready, ngừng nhận công việc mới, drain request và job đang chạy, đóng dependency theo thứ tự, flush dữ liệu quan sát rồi kết thúc trước grace period.

Một handler tín hiệu đơn lẻ không đủ nếu listener, worker, connection pool và orchestrator không phối hợp. Hãy thiết kế shutdown theo giai đoạn, đặt deadline cho từng bước, bảo đảm tiến trình chính nhận được signal và kiểm thử với request/job đang hoạt động. Cách làm này giảm lỗi request giữa chừng, hạn chế xử lý message trùng hoặc mất và giúp vòng đời container ổn định hơn.

