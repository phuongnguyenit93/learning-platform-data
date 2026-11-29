# Kết thúc êm khi nhận SIGTERM và quản lý kết nối đang xử lý

> **Chương:** Ứng dụng Java
>
> **Phạm vi:** Vận hành ứng dụng Java/Spring Boot trên Kubernetes theo trạng thái mong muốn, đặc biệt khi Deployment rolling update, Pod bị eviction để bảo trì node hoặc được scale down. Trọng tâm là cách nhận và xử lý SIGTERM, ngừng nhận request mới, hoàn tất công việc đang chạy, giải phóng kết nối và kiểm chứng khả dụng thực tế.

## 1. Vì sao Pod bị dừng không đồng nghĩa với ứng dụng đã kết thúc an toàn?

Giả sử `checkout-api` là dịch vụ Java nhận request thanh toán. Một phiên bản mới được triển khai và Deployment cần thay Pod cũ. Nếu container bị dừng khi vẫn xử lý giao dịch:

- Client có thể nhận `connection reset`, `502`, `503` hoặc timeout.
- Transaction đã ghi vào database nhưng phản hồi chưa gửi tới client, khiến client retry và tạo giao dịch trùng nếu thiếu idempotency.
- Message consumer có thể xử lý một message nhưng chưa commit offset/acknowledgment.
- WebSocket, gRPC stream hoặc SSE bị ngắt không có tín hiệu để client reconnect.
- File tạm, buffer telemetry, trace và log chưa flush hết.
- Database connection, thread pool hoặc executor bị đóng trước khi request hoàn tất.

Kubernetes có cơ chế **graceful termination** để cho tiến trình thời gian tự kết thúc, nhưng **không tự bảo đảm logic nghiệp vụ Java hoàn thành**. Kubelet có thể gửi tín hiệu đúng thứ tự, trong khi ứng dụng vẫn xử lý SIGTERM sai hoặc Pod hết thời gian grace.

Bài toán phải được giải quyết đồng thời ở ba tầng:

1. **Kubernetes:** đánh dấu Pod đang kết thúc, cập nhật endpoint, chạy preStop nếu có, gửi SIGTERM và sau đó cưỡng bức dừng khi quá hạn.
2. **Java/application server:** nhận tín hiệu, dừng nhận công việc mới, chờ request đang chạy, xử lý tài nguyên và shutdown hook.
3. **Client/traffic/data:** tránh gửi request mới vào Pod đang kết thúc, hỗ trợ timeout/retry/reconnect và đảm bảo tác dụng phụ nghiệp vụ an toàn.

### Mục tiêu bài học

Sau bài này, bạn có thể:

- Mô tả chính xác vòng đời Pod termination, `terminationGracePeriodSeconds`, `preStop`, SIGTERM và SIGKILL.
- Phân biệt **readiness**, loại Pod khỏi endpoint và thực tế những connection đã được thiết lập.
- Cấu hình graceful shutdown của Spring Boot và JVM theo container/PID 1.
- Thiết kế thời gian shutdown cho HTTP, gRPC, WebSocket, message consumer, job dài và connection pool.
- Viết manifest Deployment với probes, preStop, termination grace period và rolling update có kiểm soát.
- Kiểm thử bằng request đang chạy, quan sát log, Events, EndpointSlice và SLI.
- Hiểu giới hạn: node chết đột ngột, SIGKILL, force delete hay network partition không bảo đảm shutdown hook sẽ chạy.

## 2. Các trường hợp khiến Kubernetes kết thúc một Pod

| Nguyên nhân | Có thể lên kế hoạch? | Pod có cơ hội nhận SIGTERM? | Điểm cần lưu ý |
|---|---|---|---|
| Deployment rolling update | Có | Thường có với termination bình thường | Readiness, chiến lược rollout, connection draining |
| Scale down Deployment/ReplicaSet | Có | Thường có | Pod bị chọn để giảm replica có thể còn in-flight requests |
| `kubectl delete pod` thông thường | Có | Thường có | Grace period có thể bị override theo lệnh/chính sách |
| `kubectl drain` và eviction | Có | Thường có nếu node còn hoạt động | PDB có thể chặn eviction; sau đó Pod termination bắt đầu |
| Liveness failure | Không mong muốn | Thường kubelet cố chấm dứt container theo termination flow | Container-level grace và restart; không coi là rollout có kiểm soát |
| OOMKilled / SIGKILL | Không | Không bảo đảm | Không có thời gian chạy cleanup |
| Node mất điện, kernel panic | Không | Không | Kubelet/JVM không thể chạy shutdown hook |
| Node/network partition | Không | Không thể giả định | API object có thể không phản ánh tiến trình còn chạy trên node |
| `delete --force --grace-period=0` | Có nhưng cưỡng bức | Không thể tin cậy vào graceful cleanup | API xóa object mà không chờ kubelet xác nhận; cần tránh với stateful data |

**Quan trọng:** kết thúc êm là cơ chế **best effort** trong những điều kiện cho phép. Nó giúp giảm gián đoạn khi thay đổi có chủ đích, nhưng ứng dụng vẫn phải có idempotency, transaction, retry hợp lý và khả năng phục hồi khỏi crash.

## 3. Chuỗi sự kiện khi Pod bị termination

~~~mermaid
sequenceDiagram
    participant C as Controller/API
    participant E as EndpointSlice/traffic
    participant K as Kubelet trên node
    participant J as Java process
    participant U as Client
    C->>C: Pod được yêu cầu xóa/evict
    C->>K: Pod có deletionTimestamp + grace period
    C->>E: Endpoint được đánh dấu terminating
    Note over E: ready=false cho terminating endpoint
    K->>K: Bắt đầu đếm termination grace
    opt Có preStop hook
        K->>J: Chạy preStop trong container
        Note over J: Hook nằm trong ngân sách grace
    end
    K->>J: Gửi SIGTERM tới tiến trình PID 1
    J->>J: Dừng nhận request mới
    J->>J: Chờ in-flight; flush và cleanup
    E-->>U: Dần ngừng định tuyến connection mới
    U->>J: Request/connection cũ có thể đang chạy
    alt Hoàn thành trước deadline
        J-->>K: Process exit bình thường
    else Quá grace period
        K->>J: SIGKILL / cưỡng bức dừng
    end
    K->>C: Cập nhật trạng thái khi có thể
~~~

Sơ đồ nêu các bước chính, không khẳng định cập nhật EndpointSlice và xử lý preStop/SIGTERM có thời điểm đồng bộ tuyệt đối trên mọi node hoặc mọi proxy. API, kubelet, EndpointSlice controller, kube-proxy, service mesh và load balancer có các độ trễ khác nhau.

### 3.1. deletionTimestamp và EndpointSlice

Khi một Pod được yêu cầu xóa theo cách bình thường:

- API server ghi nhận Pod đang bị xóa bằng `metadata.deletionTimestamp` và grace period.
- EndpointSlice controller phản ánh endpoint đang kết thúc qua các điều kiện liên quan.
- Với endpoint `terminating=true`, điều kiện `ready` được đặt `false` theo cách biểu diễn thông thường nhằm ngăn traffic mới; trường `serving` có thể giúp consumer biết endpoint đang kết thúc nhưng vẫn xử lý traffic cũ.
- Các proxy/load balancer theo dõi endpoint thay đổi và **dần** cập nhật routing.

**Không giả định tất cả client ngừng gửi lưu lượng ngay thời điểm deletionTimestamp xuất hiện.** Những kết nối TCP đã thiết lập, client keep-alive, HTTP/2 multiplexing, HTTP/gRPC connection pool, DNS cache và external load balancer có thể còn hướng traffic vào Pod cũ.

Đối với Service có selector, kiểm tra EndpointSlice:

~~~bash
kubectl -n orders get endpointslices \
  -l kubernetes.io/service-name=checkout-api -o yaml
kubectl -n orders get pod <TEN_POD> \
  -o jsonpath='{.metadata.deletionTimestamp}{"\n"}'
~~~

Xem `endpoints[].conditions.ready`, `serving` và `terminating` nếu được công bố. Phiên bản Kubernetes và loại EndpointSlice có thể làm cách diễn giải/khả dụng của trường khác nhau; kiểm tra giá trị thực của cluster.

### 3.2. Grace period bắt đầu khi nào?

`terminationGracePeriodSeconds` đặt ngân sách thời gian Pod được phép hoàn tất chấm dứt, mặc định thường là **30 giây** nếu không thay đổi. Khi kubelet bắt đầu trình tự chấm dứt sau khi nhận thông tin Pod termination, đồng hồ grace được tính; **thời gian chạy preStop được tính vào cùng ngân sách**, chứ không phải thời gian cộng thêm miễn phí.

Trình tự khái quát:

~~~text
Pod termination được bắt đầu
    |
    +-- Countdown grace bắt đầu
    |
    +-- preStop hook chạy, nếu cấu hình
    |
    +-- kubelet gửi SIGTERM tới PID 1 của container
    |
    +-- Java/Spring bắt đầu graceful shutdown
    |
    +-- process thoát trước deadline?
          | Có   → container kết thúc bình thường
          | Không → SIGKILL / force termination
~~~

Nếu preStop còn chạy đúng lúc grace hết, kubelet có thể xin thêm một khoảng gia hạn nhỏ theo cơ chế triển khai, nhưng **không được thiết kế dựa vào khoảng gia hạn đó**. Hãy dành buffer trong thời gian cấu hình.

### 3.3. preStop không phải SIGTERM

`preStop` là lifecycle hook được kubelet thực thi **trước khi gửi TERM** trong trình tự chấm dứt bình thường. Nó có thể là lệnh chạy trong container hoặc HTTP request tới container theo cấu hình.

Ví dụ một khoảng trễ ngắn:

~~~yaml
lifecycle:
  preStop:
    exec:
      command: ["/bin/sh", "-c", "sleep 8"]
~~~

Đây là một kỹ thuật để dành thời gian cho thay đổi routing lan truyền, **không phải cấu hình cần dùng mặc định cho mọi dịch vụ**:

- Hook chạy khi grace countdown đã bắt đầu.
- Trong thời gian `sleep`, ứng dụng **chưa nhận SIGTERM** từ kubelet theo thứ tự thông thường và vẫn có thể nhận request; phải kiểm tra tương tác với proxy.
- Image phải có shell và lệnh `sleep`; distroless image thường không có `/bin/sh`.
- Nếu hook bị kẹt, nó tiêu hết thời gian dành cho Java shutdown.
- Hook không bảo đảm chạy trong node crash, SIGKILL hoặc xóa cưỡng bức.
- Hook không thay thế việc server chủ động ngừng nhận request mới sau SIGTERM.

Nếu dùng preStop để gọi endpoint chuyển ứng dụng sang chế độ draining, endpoint đó phải được thiết kế idempotent, có kiểm soát truy cập và không vô tình cho người dùng ngoài cluster kích hoạt shutdown. Kiểu `httpGet` dùng GET theo định nghĩa hook, do đó cân nhắc semantics và bề mặt tấn công trước khi triển khai endpoint đặc quyền.

## 4. SIGTERM, SIGKILL và PID 1 trong container Java

### 4.1. SIGTERM cho JVM biết đã đến lúc dừng

Trên Linux, `SIGTERM` là tín hiệu yêu cầu tiến trình kết thúc. JVM thông thường sẽ kích hoạt trình tự shutdown khi nhận SIGTERM, bao gồm các shutdown hook được đăng ký và cơ chế lifecycle của framework.

`SIGKILL` thì khác: kernel cưỡng bức kết thúc process, JVM không thể xử lý bằng shutdown hook. Nếu ứng dụng không thoát trước grace deadline, kubelet/container runtime có thể phải dùng SIGKILL.

Đừng coi `SIGTERM` là lệnh bảo đảm hoàn tất request; JVM chỉ có thể làm những gì code và framework đã hỗ trợ, trong ngân sách thời gian còn lại.

### 4.2. Tại sao PID 1 quan trọng?

Một image có thể chạy theo nhiều cách.

**Khuyến nghị: exec-form ENTRYPOINT để Java là process chính**

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/checkout-api.jar /app/app.jar
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Trong mô hình này, JVM thường là PID 1 trong PID namespace của container và nhận tín hiệu từ runtime trực tiếp.

**Cẩn trọng với shell-form ENTRYPOINT:**

~~~dockerfile
FROM eclipse-temurin:21-jre
COPY target/checkout-api.jar /app/app.jar
ENTRYPOINT java -jar /app/app.jar
~~~

Shell-form có thể tạo shell trung gian; nếu shell PID 1 không forward TERM đúng, Java không nhận SIGTERM như mong đợi. Với script khởi động, nên thực thi:

~~~sh
#!/bin/sh
set -eu
exec java -jar /app/app.jar
~~~

`exec` thay shell bằng Java, giúp tín hiệu được chuyển tới JVM trực tiếp. Nếu image cần quản lý nhiều process, cần thiết kế signal forwarding và reaping thích hợp, chẳng hạn init process hỗ trợ; không chạy nhiều daemon tự phát trong một container rồi giả định chúng tự xử lý SIGTERM.

### 4.3. Java shutdown hooks

Có thể dùng shutdown hook cho tác vụ nhẹ như ghi log, báo ngừng xử lý, đóng tài nguyên do ứng dụng tự quản:

~~~java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    System.out.println("SIGTERM/shutdown: cleanup requested");
    // Thông báo dừng nhận việc, đóng resource sở hữu riêng.
    // Tránh chờ vô hạn hoặc gọi network không có timeout.
}, "application-shutdown-hook"));
~~~

Lưu ý:

- Hook chạy khi JVM shutdown theo các con đường thích hợp, không phải chỉ duy nhất SIGTERM.
- Không chạy khi `SIGKILL`, mất điện, container bị OOMKilled hoặc runtime chết đột ngột.
- Thứ tự chạy của nhiều shutdown hook không được dùng làm cơ chế điều phối nghiệp vụ; thiết kế phụ thuộc thứ tự phải có lifecycle riêng.
- Hook có thể bị cắt giữa chừng khi kubelet hết grace period.
- Framework Spring Boot đã quản lý lifecycle; đừng tự gắn nhiều hook cạnh tranh đóng cùng connection pool.

**Thực hành tốt:** dùng lifecycle chuẩn của framework cho HTTP server, executor và bean resources. Chỉ thêm hook riêng khi thật sự có tài nguyên ngoài cơ chế đó và phải kiểm soát thời gian thực thi.

## 5. Spring Boot graceful shutdown

### 5.1. Cấu hình ứng dụng web

Với Spring Boot phiên bản hỗ trợ graceful shutdown và embedded web server phù hợp, thiết lập:

~~~yaml
server:
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 40s

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
~~~

Các điểm chính:

- `server.shutdown: graceful` yêu cầu web server cố gắng không nhận request mới trong khi hoàn tất request đang xử lý theo khả năng của server.
- `spring.lifecycle.timeout-per-shutdown-phase` đặt thời gian tối đa **cho mỗi pha shutdown lifecycle**; nó không đồng nghĩa thời gian chấm dứt toàn bộ tiến trình chắc chắn là đúng 40 giây.
- `management.endpoint.health.probes.enabled` giúp dùng các probe chuyên cho Kubernetes khi Actuator được cấu hình và có mặt trong ứng dụng.
- Spring Boot embedded Tomcat, Jetty, Reactor Netty hoặc Undertow có hành vi cụ thể khác nhau khi graceful shutdown; cần kiểm tra server đang dùng và thử trên phiên bản thực tế.
- Nếu management endpoint chạy trên cổng riêng, probe thành công trên management port **không nhất thiết chứng minh application port còn phục vụ**. Khi có thể, đặt probe qua cùng đường listener với traffic thực.

Đây là cấu hình minh họa cho ứng dụng web Spring Boot có dependency Spring Web hoặc WebFlux và Spring Boot Actuator tương ứng. Nó không tự áp dụng cho ứng dụng Java thuần, Quarkus, Micronaut hoặc một Netty server tự viết.

### 5.2. Readiness và liveness không cùng mục đích

- **Readiness probe:** Pod có đang sẵn sàng nhận request mới không? Khi fail, Pod thường bị loại khỏi endpoint Ready của Service.
- **Liveness probe:** process có còn có thể phục hồi bằng restart không? Liveness quá nhạy có thể gây restart dưới tải.
- **Startup probe:** ứng dụng đã khởi động xong chưa? Giúp bảo vệ ứng dụng khởi động chậm khỏi bị liveness giết quá sớm.

Đối với Spring Boot Actuator, endpoint thường dùng:

~~~text
/actuator/health/liveness
/actuator/health/readiness
~~~

Readiness cần phản ánh khả năng phục vụ yêu cầu của ứng dụng, tránh đánh dấu Ready khi vẫn khởi tạo connection pool hoặc nạp cache bắt buộc. Đồng thời không nên đưa mọi dependency tạm thời vào liveness: database bị nghẽn có thể cần giảm traffic/chuyển sang degraded mode thay vì restart mọi JVM.

Spring Boot có mô hình `ApplicationAvailability` với các trạng thái như `ReadinessState.ACCEPTING_TRAFFIC` và `ReadinessState.REFUSING_TRAFFIC`. Hành vi readiness trong startup/shutdown phụ thuộc framework version và application lifecycle. **Đừng giả định readiness đổi ngay và endpoint removal được áp dụng đồng thời** khi TERM đến.

### 5.3. Graceful shutdown thực sự làm gì với request?

Với embedded server hỗ trợ:

1. Khi Spring context bắt đầu đóng, web server vào cơ chế graceful stop.
2. Server cố từ chối/ngừng tiếp nhận request mới theo hành vi triển khai.
3. Những request đã được chấp nhận được phép hoàn thành trong giới hạn.
4. Khi đạt trạng thái dừng hoặc hết timeout lifecycle, framework tiếp tục đóng các thành phần khác.
5. JVM kết thúc khi không còn công việc giữ process sống và các cơ chế shutdown hoàn tất.

**Điểm cần phân biệt:** Spring Boot có thể dừng nhận request mới, nhưng gateway/service mesh/client keep-alive vẫn có thể còn connection tới Pod. Vì vậy cần phối hợp endpoint draining, connection retry và giới hạn thời gian in-flight.

### 5.4. Dùng @PreDestroy đúng cách

Ví dụ Spring bean ghi nhận một resource riêng cần đóng:

~~~java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

@Component
public class ResourceCleanup {
    private final ExternalClient client;

    public ResourceCleanup(ExternalClient client) {
        this.client = client;
    }

    @PreDestroy
    public void close() {
        client.close();  // Có timeout bên trong implementation
    }
}
~~~

`ExternalClient` là interface/đối tượng minh họa của ứng dụng; cần thay bằng client thực. Không đặt `Thread.sleep(60000)` trong `@PreDestroy` để “chờ request” nếu framework đã có graceful server lifecycle. Cần biết bean nào sở hữu client và thứ tự đóng, đặc biệt khi request còn dùng resource đó.

Nếu client.close() có thể đợi vô hạn khi network lỗi, cần đặt timeout và phương án cắt ngắn. Kubelet không quan tâm bean nào chưa cleanup khi deadline hết; Pod sẽ bị dừng cưỡng bức.

## 6. Khác biệt giữa request mới và công việc đang xử lý

Phải thiết kế hai hành động riêng:

- **Ngừng nhận việc mới (stop admission):** server/router không tiếp nhận request hoặc message mới vào Pod đang kết thúc.
- **Hoàn tất việc cũ (drain in-flight):** request/transaction đã bắt đầu có một khoảng thời gian hợp lý để kết thúc, trả kết quả, commit trạng thái hoặc bàn giao một cách an toàn.

### 6.1. HTTP request đồng bộ

Một request ngắn có thể xử lý xong vài chục mili giây, nhưng một request upload hoặc gọi dependency chậm có thể kéo dài hàng chục giây.

Ví dụ endpoint thử nghiệm:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class SlowEndpoint {
    @GetMapping("/work")
    public ResponseEntity<String> work(
        @RequestParam(defaultValue = "1500") long ms
    ) throws InterruptedException {
        long boundedMs = Math.max(0, Math.min(ms, 20000));
        Thread.sleep(boundedMs); // Chỉ mô phỏng in-flight request
        return ResponseEntity.ok("finished after " + boundedMs + "ms");
    }
}
~~~

Đoạn trên chỉ dành cho lab Spring MVC; **không dùng blocking sleep trong request handler production** nếu không có lý do cụ thể, và tránh đặc biệt trong reactive/event-loop server.

Khi request được chấp nhận trước lúc server bắt đầu shutdown, ta mong nó hoàn tất nếu ngân sách cho phép. Tuy nhiên không được hứa rằng mọi request sẽ kết thúc thành công: socket có thể lỗi, client có thể tự timeout hoặc backend có thể chết.

### 6.2. HTTP keep-alive và HTTP/2

Kết nối TCP có thể phục vụ nhiều HTTP requests theo keep-alive. HTTP/2 còn có nhiều streams trên cùng một connection. Một request đã hoàn thành không có nghĩa connection đã đóng; client/proxy có thể muốn gửi request tiếp trên connection cũ.

Các biện pháp:

- Server/graceful protocol handler cần ngừng nhận request/stream mới.
- Gateway/ingress/service mesh phải loại backend khỏi routing và có chính sách drain.
- Client cần retry an toàn khi nhận lỗi kết nối bị đóng, không retry vô hạn.
- Keep-alive/max connection age và idle timeout cần phù hợp với rollout.
- Với HTTP/2, cần cơ chế ngừng stream mới/GOAWAY ở mức protocol nếu thư viện/server hỗ trợ.

**Readiness False không tự ngắt mọi kết nối đang tồn tại.** Network dataplane thường xử lý endpoint mới khác với kết nối đã được thiết lập qua connection tracking hoặc pool phía client.

### 6.3. WebSocket và Server-Sent Events (SSE)

WebSocket/SSE có thể sống hàng phút hoặc hàng giờ, lâu hơn nhiều so với grace period. Không hợp lý đặt `terminationGracePeriodSeconds` thành vài giờ để chờ hết mọi connection.

Thiết kế phù hợp:

1. Khi drain, ngừng tạo session/stream mới.
2. Chủ động thông báo client sắp ngắt kết nối (WebSocket close handshake với mã phù hợp như `1001 Going Away` khi có thể; SSE có thể gửi event thông báo).
3. Ghi checkpoint hoặc lưu session state cần thiết ở storage chung.
4. Client tự reconnect sang Pod khác, dùng resume token/last-event-id nếu protocol hỗ trợ.
5. Đặt giới hạn tối đa cho thời gian đóng connection; không giữ JVM sống vô hạn.

Một hệ thống stateful giữ session trong bộ nhớ Pod mà không có cơ chế chuyển tiếp/khôi phục sẽ khó đạt zero interruption chỉ bằng cách tăng grace period.

### 6.4. gRPC

Với gRPC Java server, cơ chế graceful stop thường là:

~~~java
import io.grpc.Server;
import java.util.concurrent.TimeUnit;

public void stopGrpcServer(Server server) throws InterruptedException {
    server.shutdown(); // Ngừng nhận RPC mới theo graceful semantics
    if (!server.awaitTermination(25, TimeUnit.SECONDS)) {
        server.shutdownNow(); // Cắt các RPC còn lại sau deadline
        server.awaitTermination(5, TimeUnit.SECONDS);
    }
}
~~~

Đây là đoạn minh họa cho **gRPC Java server** đã được tạo ở nơi khác. Không gọi phương thức này từ một lifecycle hook mà không cân đối với shutdown của framework và Kubernetes. Phải kiểm tra deadline/cancellation của RPC, streaming kéo dài, GOAWAY/protocol behavior và client retry.

Đối với gRPC streams dài, không thể giả định tất cả hoàn tất trong vài chục giây; thiết kế stream reconnect và xử lý lặp lại dữ liệu cần thiết.

## 7. Công việc bất đồng bộ, background jobs và message consumers

### 7.1. HTTP 202 không đồng nghĩa job đã hoàn thành

Ví dụ `POST /export` trả HTTP 202 ngay, rồi chạy job trong một `ExecutorService` local. Khi Pod nhận TERM:

- HTTP request đã kết thúc, nên graceful web-server shutdown không nhất thiết biết job vẫn chạy.
- Nếu executor bị tắt đột ngột, job dở dang mất mà client vẫn tưởng đã được nhận.
- Nếu job chỉ nằm trong bộ nhớ, Pod chết bất ngờ là mất công việc.

Thiết kế an toàn hơn:

- Ghi job request vào hàng đợi hoặc database **trước khi** trả 202 nếu cần độ bền.
- Worker xử lý từ queue, có idempotent job ID và timeout.
- Khi shutdown, dừng lấy job mới và hoàn tất/rollback job đang xử lý trong ngân sách.
- Job chưa hoàn tất phải có khả năng được giao lại cho Pod khác.
- Không lưu trạng thái duy nhất của job vào `emptyDir` nếu mất sẽ gây mất dữ liệu nghiệp vụ.

### 7.2. ExecutorService shutdown

Ý tưởng cho một executor do ứng dụng sở hữu:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public final class WorkerDrain {
    public static boolean finishWithin(
        ExecutorService executor,
        long timeoutSeconds
    ) throws InterruptedException {
        executor.shutdown(); // Không nhận tác vụ mới
        if (executor.awaitTermination(timeoutSeconds, TimeUnit.SECONDS)) {
            return true;
        }
        executor.shutdownNow(); // Yêu cầu interrupt tác vụ còn chạy
        return false;
    }
}
~~~

Cần hiểu:

- `shutdown()` không tự hủy task đang chạy, nhưng cũng không tự bảo đảm task sẽ hoàn thành trước deadline.
- `shutdownNow()` cố interrupt; code không hỗ trợ interrupt có thể vẫn chưa dừng.
- `awaitTermination` là thao tác blocking và thời gian của nó phải nằm trong grace budget.
- Tác vụ dài cần checkpoint/lease/idempotency để có thể chạy lại sau crash.
- Với Spring, nên quản lý executor qua bean/lifecycle và tránh đóng lại executor đã được framework quản lý.

Một `ExecutorService` được tạo thủ công mà không được đóng có thể giữ non-daemon threads sống, khiến process chưa thoát sau khi server dừng. Đây là nguồn gốc phổ biến của Pod bị SIGKILL khi hết grace.

### 7.3. Kafka consumer và offset commit

Với Kafka consumer Java, việc shutdown đúng khác với chỉ đợi web requests:

1. Đánh dấu consumer không nhận batch mới.
2. Ngắt vòng `poll` bằng cơ chế phù hợp, ví dụ `KafkaConsumer.wakeup()` từ thread khác.
3. Hoàn tất hoặc ghi nhận trạng thái của records đang xử lý.
4. Commit offset/ack sau khi công việc được xử lý thành công theo semantics đã chọn.
5. Đóng consumer an toàn, phối hợp consumer group rebalance.

Pseudocode:

~~~text
shutdown_requested = true
consumer.wakeup()

poll_loop:
    try:
        while not shutdown_requested:
            records = consumer.poll(...)
            process_records_with_idempotency(records)
            commit_according_to_processing_policy()
    catch WakeupException:
        if not shutdown_requested:
            rethrow
    finally:
        finish_or_requeue_inflight_with_timeout()
        consumer.close(bounded_timeout)
~~~

**Không hứa exactly-once chỉ từ graceful shutdown.** Ví dụ record đã ghi database xong nhưng chưa commit offset, sau restart có thể được giao lại. Cần idempotency/deduplication hoặc transaction semantics phù hợp với Kafka và hệ thống dữ liệu bên ngoài.

### 7.4. JMS, RabbitMQ, scheduled jobs và leader election

Các hệ thống khác có quy tắc riêng:

| Kiểu công việc | Khi bắt đầu shutdown | Điều cần bảo vệ |
|---|---|---|
| RabbitMQ manual acknowledgment | Dừng nhận delivery mới, xử lý hoặc requeue | Chỉ ACK sau khi side effect thành công; duplicate-safe |
| JMS listener | Stop listener container, hoàn tất transaction | Session/transaction rollback và redelivery |
| Scheduled task chạy trong Pod | Dừng lịch mới, kiểm tra job đang chạy | Chống thực thi trùng nhiều replica |
| CronJob Kubernetes | Pod/Job có vòng đời riêng, cần completion/termination policy | Job idempotency, checkpoint và deadline |
| Leader-elected worker | Ngừng giữ lease, không xử lý công việc mới | Bàn giao leader, fencing nếu stateful |
| File-processing worker | Flush output/rename atomically khi có thể | Không để file dở thành output hợp lệ |
| Telemetry exporter | Flush batch và đóng exporter có timeout | Không trì hoãn shutdown quá mức vì monitoring |

Khi tiến trình nhận TERM, “đóng mọi connection ngay” có thể làm mất ACK, transaction hoặc trace. Cần định nghĩa thứ tự: **stop admission → finish/mark work → flush/commit → close resources → exit**.

## 8. Tính toán ngân sách thời gian shutdown

### 8.1. Một nguyên tắc bảo thủ

Gọi:

- `G`: `terminationGracePeriodSeconds`.
- `P`: thời gian preStop dự kiến.
- `D`: ngân sách chờ request/job đang chạy và graceful server shutdown.
- `C`: thời gian cleanup/flush/close cần thiết ngoài `D`.
- `M`: biên dự phòng cho scheduling delay, latency, GC pauses hoặc biến động thực thi.

Một bất đẳng thức thiết kế đơn giản:

~~~text
G >= P + D + C + M
~~~

Đây là cách lập **ngân sách bảo thủ**, không phải bảo đảm thời gian tuyệt đối. Một số giai đoạn có thể trùng nhau; trong Spring, `timeout-per-shutdown-phase` có thể áp dụng cho nhiều pha khác nhau. Nếu có nhiều SmartLifecycle phases, tổng shutdown vượt timeout của một pha. Cần đo thời gian thực thay vì chỉ dùng công thức.

Ví dụ lựa chọn:

~~~text
preStop / routing buffer:          8 s
graceful web + worker drain:      40 s
cleanup / telemetry flush:         8 s
margin:                           14 s
--------------------------------------
terminationGracePeriodSeconds:    70 s
~~~

Không sao chép các con số trên cho mọi ứng dụng. Nếu p99 request là 2 giây và không có stream dài, có thể cần ít hơn. Nếu có export job 15 phút, nên thiết kế checkpoint/redelivery thay vì giữ Pod chờ suốt 15 phút.

### 8.2. Đối chiếu timeout giữa các tầng

| Timeout/giới hạn | Mục đích | Quan hệ với shutdown |
|---|---|---|
| `terminationGracePeriodSeconds` | Thời gian Pod được phép shutdown trước SIGKILL | Trần cuối cùng của quy trình bình thường |
| `preStop` duration | Đệm routing/chuẩn bị drain | Nằm **bên trong** grace period |
| `spring.lifecycle.timeout-per-shutdown-phase` | Ngân sách cho từng pha Spring lifecycle | Cần tính nhiều phase và cleanup |
| Ingress/LB connection draining timeout | Cho phép kết nối đang hoạt động kết thúc khi backend rút | Cần phù hợp với server deadline |
| Client request timeout/deadline | Thời gian client chấp nhận chờ kết quả | Nếu ngắn hơn request thực, client có thể retry dù server vẫn xử lý |
| DB/socket timeout | Giới hạn các cuộc gọi dependency | Không để dependency treo vô hạn khi đang shutdown |
| gRPC deadline | Giới hạn thời gian RPC | Phải hỗ trợ cancellation/retry hợp lệ |
| Worker lease/visibility timeout | Khi job được phép chuyển cho worker khác | Cần tránh hai worker đồng thời ghi không an toàn |
| Deployment `progressDeadlineSeconds` | Báo rollout không có tiến triển đủ lâu | Không trực tiếp thay grace period |
| PDB | Kiểm soát một số voluntary evictions | Không điều chỉnh thời gian Java shutdown |

### 8.3. Thời gian long tail phải được đo

Nếu 99% HTTP requests hoàn tất dưới 500 ms nhưng 1% mất 45 giây, cấu hình grace 20 giây có thể cắt đứt những request chậm hơn.

Có thể chọn một trong các cách:

1. Tăng grace period vừa đủ nếu workload và rollout cho phép.
2. Thiết kế endpoint bất đồng bộ có durable queue, client polling trạng thái theo job ID.
3. Tách background processing sang worker/Job độc lập.
4. Dùng checkpoint/resume cho upload/stream/job.
5. Giới hạn request deadline từ đầu để không có in-flight vô hạn.

Không tăng grace quá lớn mà không xem tác động đến rollout, drain node, thời gian bảo trì và khả năng xử lý sự cố hạ tầng.

## 9. Manifest Deployment mẫu cho Spring Boot

Ví dụ dưới đây giả định bạn đã xây dựng image Java/Spring Boot có Actuator và cấu hình ở mục 5. **`registry.example.invalid` chỉ là placeholder**; phải thay bằng image thật đã được kiểm thử. Các giá trị tài nguyên và timeout dùng để minh họa quan hệ giữa các tầng.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: orders
spec:
  replicas: 3
  minReadySeconds: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 70
      containers:
        - name: app
          image: registry.example.invalid/checkout-api:graceful-v1
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 384Mi
            limits:
              memory: 768Mi
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 8"]
---
apiVersion: v1
kind: Service
metadata:
  name: checkout-api
  namespace: orders
spec:
  selector:
    app: checkout-api
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

### 9.1. Vì sao cấu hình như vậy?

- `replicas: 3` tạo sự dự phòng; không đủ nếu cả ba Pod ở cùng một node hoặc zone và node đó hỏng. Cần cân nhắc topology spread/anti-affinity.
- `maxSurge: 1` cho phép tạo thêm một Pod trong rollout nếu cluster đủ capacity.
- `maxUnavailable: 0` yêu cầu controller cố giữ mức available mong muốn theo strategy khi thay Pod.
- `minReadySeconds: 5` chỉ tính Pod available khi đã Ready ổn định đủ thời gian.
- `startupProbe` cho JVM thời gian warm-up, ngăn liveness can thiệp trước khi startup hoàn tất.
- `readinessProbe` quyết định nhận traffic mới qua Service endpoint; endpoint phải thật sự đo khả năng phục vụ.
- `livenessProbe` không nên kiểm tra dependency tạm thời khiến mọi replica bị restart đồng loạt.
- `preStop sleep 8` tạo đệm trước TERM, nhưng đòi hỏi image có `/bin/sh` và `sleep`.
- `terminationGracePeriodSeconds: 70` dành thời gian cho preStop, Spring graceful shutdown và cleanup.
- Request/limit cần được benchmark theo tải thực; cấu hình JVM heap và native memory phải phù hợp memory limit để tránh OOMKilled.

**Lưu ý về image:** nếu dùng distroless hoặc image chỉ chứa JRE không có shell, thay preStop bằng cơ chế phù hợp, chẳng hạn HTTP hook được bảo vệ hoặc thực thi một binary sẵn có. Không thêm shell chỉ để có `sleep` nếu chính sách hardening không cho phép.

### 9.2. Probes không thay server.shutdown

Một Pod có thể bị loại khỏi EndpointSlice khi readiness fail, nhưng JVM vẫn nhận request qua connection cũ hoặc trực tiếp qua Pod IP. Ngược lại, Spring graceful shutdown có thể ngừng nhận request mới sau TERM nhưng proxy chưa cập nhật endpoint.

Do vậy **phải phối hợp** cả readiness/endpoint transition và server shutdown. Chỉ dựa vào một trong hai có thể gây lỗi ở cửa sổ chuyển tiếp.

### 9.3. Điều gì xảy ra khi maxUnavailable=0?

Với ba replica và `maxUnavailable: 0`, Deployment controller cố giữ đủ ba replica available trong rolling update. Nhưng đây **không phải cam kết tuyệt đối zero downtime**:

- Node/capacity có thể thiếu và Pod mới Pending.
- Readiness báo Ready quá sớm trước khi dependency hoạt động.
- Client giữ connection cũ tới Pod đang terminating.
- Lỗi ứng dụng hoặc dependency có thể xảy ra ngoài cơ chế rollout.
- Khi request có side effect, retry không idempotent có thể tạo lỗi nghiệp vụ ngay cả khi available replicas đầy đủ.

Với bảo trì node qua Eviction API, **PodDisruptionBudget (PDB)** có vai trò riêng. Deployment rollout không bị PDB làm giới hạn trực tiếp theo cùng cơ chế eviction; không nhầm PDB với `maxUnavailable` của rolling strategy.

## 10. Readiness, termination và routing ở nhiều tầng

### 10.1. Service không phải router duy nhất

Đường request thực tế có thể là:

~~~mermaid
flowchart LR
    U["Client"] --> L["External Load Balancer"]
    L --> I["Ingress / Gateway"]
    I --> M["Service mesh proxy<br/>nếu có"]
    M --> S["Service / Endpoints"]
    S --> P["Java Pod"]
    P --> D["DB / queue / dependencies"]
~~~

Mỗi tầng có thể giữ connection pool, cache endpoint hoặc có chính sách riêng khi backend rút khỏi lưu lượng. Trong một số kiến trúc, ingress/gateway theo dõi EndpointSlice trực tiếp; trong kiến trúc khác traffic qua kube-proxy/Service VIP. Không áp dụng một giả định duy nhất về connection draining cho mọi mô hình.

### 10.2. Readiness False không hủy request cũ

Khi một Pod bị đánh dấu không Ready, Kubernetes thường ngừng chọn nó làm endpoint nhận connection mới sau khi routing cập nhật. Tuy nhiên:

- Request đã tới process vẫn phải được application xử lý hoặc trả lỗi có chủ đích.
- Connection TCP cũ không biến mất tức thì.
- HTTP keep-alive và HTTP/2 multiplexing có thể tiếp tục gửi dữ liệu theo cùng connection.
- Service mesh có thể có drain duration riêng.
- Client ngoài cluster có thể đang kết nối trực tiếp Pod hoặc dùng discovery/cache riêng.

Vì vậy cần định nghĩa lúc nào ứng dụng **dừng nhận việc mới** và lúc nào **đóng connection cũ**, không chỉ “readiness chuyển đỏ”.

### 10.3. Kịch bản dễ xảy ra lỗi 502/503

~~~text
t0  Pod được yêu cầu terminate.
t1  EndpointSlice đánh dấu terminating/ready=false.
t2  Một ingress/proxy vẫn giữ kết nối cũ tới Pod.
t3  preStop hoàn tất, kubelet gửi SIGTERM.
t4  Spring Boot ngừng nhận request mới.
t5  Proxy tái sử dụng kết nối cũ gửi thêm request.
t6  Proxy nhận connection close/refusal hoặc timeout.
t7  Client nhìn thấy 502/503 nếu proxy không retry an toàn.
~~~

Có thể giảm cửa sổ lỗi bằng cấu hình server/grace, readiness, proxy drain, retry có giới hạn và quan sát connection reuse. Không bảo đảm chèn `sleep` cố định sẽ giải quyết mọi trường hợp, vì độ trễ đồng bộ và hành vi proxy phụ thuộc nền tảng.

### 10.4. Retry chỉ an toàn khi nghiệp vụ cho phép

Với `GET` thông thường, retry có thể chấp nhận nếu hệ thống đảm bảo semantics phù hợp. Với `POST /payments`, server có thể đã ghi transaction nhưng response bị ngắt trong lúc shutdown.

Một thiết kế an toàn có thể dùng:

- Idempotency key do client tạo, được server ghi nhận bền vững.
- Unique constraint/transaction để không ghi trùng.
- Outbox/inbox pattern cho message và side effects.
- Client retry với exponential backoff + jitter và deadline hữu hạn.
- Log correlation ID/trace ID để xác định request gốc và retry.
- Giao thức trả trạng thái giao dịch rõ ràng khi client không biết request đã commit chưa.

**Graceful shutdown làm giảm xác suất mất kết nối, không thay thế tính đúng đắn của giao dịch.**

## 11. Tài nguyên đóng đúng thứ tự trong ứng dụng Java

Một thứ tự logic hữu ích:

~~~text
1. Nhận thông báo shutdown / bắt đầu drain
2. Ngừng tạo request, stream, poll hoặc scheduled task mới
3. Chờ in-flight request/job có giới hạn
4. Commit/ack/chuyển giao việc đang dở theo policy
5. Flush telemetry, output và buffer có giới hạn
6. Đóng DB/HTTP client, message consumer, thread pool
7. Hoàn tất application context và exit
~~~

Đây là trình tự nghiệp vụ, không phải thứ tự chính xác của từng Spring bean lifecycle. Spring Boot có nhiều pha shutdown, tài nguyên có thể được đóng theo dependency ordering và `SmartLifecycle` phases. Phải kiểm chứng bằng log và thử tải thực.

### 11.1. Connection pool database

Với HikariCP hoặc pool tương đương:

- Đừng đóng pool trong `preStop` khi HTTP request vẫn có thể vào Pod.
- Đừng đóng pool trước khi request/job đang chạy xong transaction.
- Cấu hình connect/read/query timeout để dependency bị lỗi không treo mãi.
- Khi shutdown quá hạn, cần chắc chắn DB transaction đang dang dở được rollback bởi DB/driver theo semantics của hệ thống.
- Không kéo dài grace period vô hạn chỉ để chờ một connection bị mất mạng.

### 11.2. Outbound HTTP client và downstream dependency

Một Java API có thể nhận request nhanh nhưng gọi nhiều downstream services. Khi shutdown:

- Stop admission cho request mới.
- Cho phép các call in-flight kết thúc trong deadline chung.
- Nếu client HTTP pool bị đóng quá sớm, request đang xử lý có thể thất bại.
- Nếu downstream chậm hơn thời gian grace còn lại, cần deadline/circuit breaker và ứng xử phục hồi.
- Log nguyên nhân dừng và correlation ID thay vì chỉ ghi “shutdown completed”.

Một request chain có nhiều tầng đều đang rolling update có thể gặp nhiều lần disconnect; cần kiểm thử tương tác giữa cả client và server, không chỉ một JVM.

### 11.3. Telemetry và logging

Log/trace/metrics thường dùng batching và exporter bất đồng bộ. Khi shutdown:

- Flush có timeout hợp lý.
- Không để exporter gọi network vô hạn vì backend quan sát đang lỗi.
- Xác minh log tập trung ghi được marker bắt đầu/kết thúc shutdown.
- Nếu log collector là DaemonSet cũng bị reboot, có thể có khoảng trống telemetry.
- Không coi thiếu log “shutdown completed” là bằng chứng tuyệt đối rằng SIGTERM không được gửi; log buffer có thể bị mất.

## 12. Phân biệt graceful termination với restart do lỗi

### 12.1. SIGTERM bình thường

Trong rolling update hoặc eviction có điều phối, bạn có thể thấy:

- Pod chuyển sang `Terminating`.
- `deletionTimestamp` xuất hiện.
- EndpointSlice phản ánh terminating endpoint.
- Java log ghi nhận application context shutdown.
- Process thoát bình thường trước deadline.
- Pod mới được tạo, Ready và nhận traffic.

### 12.2. OOMKilled, CrashLoopBackOff và liveness restart

Nếu container bị OOMKilled:

- Kernel/cgroup có thể cưỡng bức dừng tiến trình.
- Shutdown hook không có cơ hội chạy.
- `kubectl describe pod` có thể hiện `Last State: Terminated` và `Reason: OOMKilled`.
- Cần xem JVM heap, direct buffers, thread stacks, metaspace, native memory và memory limit.
- Graceful shutdown không sửa được memory leak hoặc sizing không phù hợp.

Nếu liveness probe liên tục thất bại:

- Kubelet có thể restart container theo policy.
- Container có thể được cho grace time theo cấu hình lifecycle/probe của phiên bản Kubernetes.
- Thao tác restart liveness có thể tạo churn và gián đoạn nếu liveness phụ thuộc dịch vụ ngoài.
- Cần sửa nguyên nhân, tránh tăng ngưỡng chỉ để che lỗi.

### 12.3. Node outage

Khi node mất điện hoặc bị network partition, JVM không thể trông chờ SIGTERM từ kubelet. Các Pod có thể được đánh dấu NotReady/Unknown sau khi control plane phát hiện node lỗi, nhưng tiến trình trên node cũ có thể vẫn chạy nếu chỉ là network partition.

Với worker stateless, controller có thể tạo Pod thay thế khi điều kiện cho phép. Với database/leader-elected workload, cần fencing/lease/ownership để tránh hai writer đồng thời. **Không dùng force deletion để “bảo đảm shutdown hook chạy”**; force deletion không mang lại bảo đảm đó.

## 13. Quan sát và xử lý sự cố Pod không kết thúc êm

### 13.1. Những lệnh Kubernetes cần biết

~~~bash
kubectl -n orders get deployments checkout-api
kubectl -n orders get pods -l app=checkout-api -o wide
kubectl -n orders describe pod <TEN_POD>
kubectl -n orders get pod <TEN_POD> -o yaml
kubectl -n orders get events --sort-by=.lastTimestamp
kubectl -n orders get endpointslices \
  -l kubernetes.io/service-name=checkout-api -o yaml
~~~

Tín hiệu quan trọng:

| Tín hiệu | Cách diễn giải |
|---|---|
| `metadata.deletionTimestamp` | Pod đã được yêu cầu xóa/terminate |
| `metadata.deletionGracePeriodSeconds` | Grace period áp dụng khi xóa, nếu được thể hiện |
| `spec.terminationGracePeriodSeconds` | Giá trị grace cấu hình trong Pod spec |
| `status.containerStatuses[].lastState` | Termination reason/exit code của container trước đó khi có |
| `conditions.Ready` | Trạng thái sẵn sàng hiện tại theo Kubernetes |
| EndpointSlice `ready/serving/terminating` | Service routing có thể đã nhận biết Pod đang kết thúc |
| Deployment `availableReplicas` | Số Pod available theo controller, không phải số request thành công |
| Events | FailedScheduling, probe failure, termination hoặc runtime errors |
| App logs | Marker SIGTERM/lifecycle, in-flight request count, timeout và cleanup |

Dữ liệu của Pod đã bị xóa có thể không còn qua API. Đừng phụ thuộc vào việc chạy `kubectl logs` sau khi container/POD bị xóa; hệ thống log tập trung nên lưu dấu vết.

### 13.2. Kiểm tra PID 1

Nếu container còn chạy và tài khoản có quyền:

~~~bash
kubectl -n orders exec <TEN_POD> -c app -- ps -o pid,ppid,args
~~~

Trong minimal/distroless image có thể không có `ps` hoặc shell. Không thay image production chỉ để có công cụ; sử dụng ephemeral debug container nếu tổ chức cho phép, hoặc kiểm tra Dockerfile/image build và log process.

Kỳ vọng với exec-form Java ENTRYPOINT: tiến trình Java là PID 1 trong container; một shell PID 1 không forward signal là điểm cần điều tra.

### 13.3. Phân biệt các nguyên nhân timeout shutdown

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Pod gần hết grace mới biến mất | preStop chờ lâu, lifecycle phase bị kẹt, thread không thoát | Log timeline, thời gian preStop và Spring shutdown |
| Không có log SIGTERM | Java không nhận tín hiệu, hook không có, log bị mất | PID 1, entrypoint, node status, runtime, log exporter |
| Request 502/503 tăng lúc rollout | Routing lag hoặc connection reuse tới terminating Pod | EndpointSlice, ingress/mesh drain, keep-alive, retry |
| In-flight request bị cắt | Grace quá ngắn, server không graceful, client timeout | So sánh p99 request, server timeout, grace và termination logs |
| Pod thoát rồi job nền mất | HTTP server drain nhưng executor local không durable | Queue/checkpoint/idempotency, executor lifecycle |
| Kafka duplicate sau restart | Xử lý xong nhưng offset chưa commit | Idempotency, commit policy, visibility/rebalance |
| `Terminating` kéo dài khác thường | Finalizer, kubelet/node không phản hồi, volume unmount | Pod metadata, node condition, volume, controller |
| Có SIGKILL/OOMKilled | Quá grace hoặc memory pressure | Exit reason, memory, preStop, resource limits |
| Spring không dừng JVM | Non-daemon thread, custom executor hoặc hook treo | Thread dump trước termination, executor shutdown |
| Readiness báo OK khi backend lỗi | Probe đo quá ít chức năng | Readiness semantics và SLI; tách liveness |

### 13.4. Đọc exit code không theo kiểu một-một

Một container có exit code `143` thường phù hợp với quy ước `128+15` (SIGTERM) trong nhiều môi trường Linux; `137` thường phù hợp với `128+9` (SIGKILL). Tuy nhiên exit code có thể bị wrapper/shell/process tự trả về và **không đủ để kết luận nguyên nhân duy nhất**.

Đối chiếu `Reason`, Events, container logs, Pod deletion timestamp và rollout history. `137` có thể liên quan OOMKilled hoặc bị kill sau timeout; đừng chỉ dựa vào một số duy nhất.

## 14. Runbook chuẩn bị rolling update cho Java service

### Bước 1 — Định nghĩa SLO và request classes

Liệt kê:

- HTTP/gRPC request thường, p50/p95/p99 thời gian xử lý.
- Upload, export, stream, WebSocket, SSE và batch lâu.
- Side effects: payment, DB write, queue publish, consumer ack.
- Client timeout/deadline, retry và idempotency policy.
- Phụ thuộc của từng request và thời gian cleanup cần thiết.

Nếu ứng dụng có job dài hơn grace budget, cần chuyển sang durable processing hoặc checkpoint thay vì coi mọi công việc là HTTP in-flight.

### Bước 2 — Xác minh Java nhận SIGTERM

Kiểm tra Dockerfile/ENTRYPOINT, process PID 1 và lifecycle logs. Trong môi trường lab, gửi yêu cầu termination qua Kubernetes và xem:

- Có marker “shutdown started” không?
- Spring web server có ngừng nhận request mới không?
- Có hoàn tất request đang chạy trước deadline không?
- Executor, consumer, connection pool và telemetry có đóng đúng không?

Không thử `kill -9` hoặc `kubectl delete --force` trên production để “kiểm tra shutdown”; đó là lỗi cưỡng bức, không phải phép thử graceful.

### Bước 3 — Cấu hình probe và timeout

- Có startup probe cho JVM warm-up nếu cần.
- Readiness phản ánh nhận traffic, không nhầm lẫn với liveness.
- `server.shutdown=graceful` và lifecycle timeout có ngân sách phù hợp.
- `terminationGracePeriodSeconds` đủ cho preStop, in-flight và cleanup có margin.
- Ingress/service mesh/client timeout và connection drain phù hợp.
- Không có thread pool hoặc shutdown hook có thể chờ vô hạn.

### Bước 4 — Chuẩn bị rollout

~~~bash
kubectl -n orders get deployment checkout-api -o yaml
kubectl -n orders get pods -l app=checkout-api -o wide
kubectl -n orders get pdb
kubectl -n orders get endpointslices \
  -l kubernetes.io/service-name=checkout-api
~~~

Đảm bảo đủ replica Ready và capacity cho `maxSurge`; xác minh Pod phân bố failure domain khi cần HA. PDB liên quan các eviction có chủ đích như drain node, nhưng không thay thế rolling strategy.

### Bước 5 — Theo dõi trong lúc rollout

Khi triển khai image mới qua pipeline/GitOps được phê duyệt:

~~~bash
kubectl -n orders rollout status deployment/checkout-api --timeout=300s
kubectl -n orders get pods -l app=checkout-api -w
~~~

Quan sát đồng thời dashboard 5xx/connection reset/timeout, latency p95/p99, request đang xử lý, consumer lag, DB pool usage và telemetry.

**Không quyết định thành công chỉ dựa vào `rollout status`.** Controller có thể báo đủ Available trong khi client reuse connection tới Pod cũ hoặc một endpoint nghiệp vụ đặc thù đang lỗi.

### Bước 6 — Sau rollout

- Mọi Pod mong muốn Ready, image đúng revision.
- Không còn Pod cũ treo bất thường.
- EndpointSlice không chứa các backend không mong đợi.
- Graceful shutdown logs xuất hiện với thời gian thực tế.
- Không có tăng bất thường 5xx, timeout, duplicate business operations.
- Không còn message/job dở không được redeliver.
- Có thể rollback ứng dụng và cấu hình nhưng phải xét database migration tương thích.

## 15. Bài thực hành: kiểm chứng một Java Pod đang xử lý request

Bài lab cần **namespace thử nghiệm** và một image Spring Boot do người học build, không thao tác vào workload sản xuất. Các image `registry.example.invalid/...` là placeholder. Không cần đặc quyền cluster-admin.

### 15.1. Chuẩn bị ứng dụng lab

Tạo một dự án Spring Boot tương thích với JDK đang sử dụng, có dependencies:

- Spring Web (MVC) để tạo endpoint `/work`.
- Spring Boot Actuator để cung cấp `/actuator/health/liveness` và `/actuator/health/readiness`.

Dùng controller `SlowEndpoint` ở mục 6.1. Đặt `application.yaml`:

~~~yaml
server:
  port: 8080
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
management:
  endpoint:
    health:
      probes:
        enabled: true
~~~

Thêm log lifecycle để dễ đối chiếu thời gian:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.event.ContextClosedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class ShutdownLogger {
    private static final Logger log =
        LoggerFactory.getLogger(ShutdownLogger.class);

    @EventListener(ContextClosedEvent.class)
    public void onContextClosing() {
        log.info("JAVA_SHUTDOWN_START context closing");
    }
}
~~~

Event này cho biết Spring context bắt đầu đóng, **không phải bằng chứng mọi request đã drain xong**. Kết hợp log request start/end, request metrics và thời điểm container exit để kiểm tra.

Ví dụ Dockerfile:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/grace-demo.jar /app/app.jar
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Tên JAR là giả định. Build từ dự án thực tế, bảo đảm file đúng tên và version image được pin/bảo vệ theo quy trình. Push image tới registry mà cluster lab có quyền pull. Không để image production chưa kiểm thử trong manifest thử nghiệm.

### 15.2. Tạo Deployment và Service lab

Lưu manifest `lab-java-grace.yaml` sau khi thay `image` bằng image thật:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: lab-java-grace
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: grace-demo
  namespace: lab-java-grace
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: grace-demo
  template:
    metadata:
      labels:
        app: grace-demo
    spec:
      terminationGracePeriodSeconds: 50
      containers:
        - name: app
          image: registry.example.invalid/grace-demo:lab
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 5"]
---
apiVersion: v1
kind: Service
metadata:
  name: grace-demo
  namespace: lab-java-grace
spec:
  selector:
    app: grace-demo
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

**Trước khi áp dụng:** xác minh image có shell cho preStop, có Actuator endpoint và không sử dụng cổng management tách biệt. Nếu không có shell, loại bỏ `preStop` và điều chỉnh ngân sách theo mục tiêu lab, hoặc dùng image test có binary phù hợp.

~~~bash
kubectl apply -f lab-java-grace.yaml
kubectl -n lab-java-grace rollout status deployment/grace-demo --timeout=180s
kubectl -n lab-java-grace get pods -l app=grace-demo -o wide
kubectl -n lab-java-grace get service grace-demo
~~~

Kỳ vọng hai Pod Ready, Service có endpoint. Nếu Pod `Pending` hoặc `ImagePullBackOff`, xử lý image/capacity trước khi thử shutdown.

### 15.3. Tạo request đang chạy

Dùng một client có quyền vào Service trong namespace lab, chẳng hạn một Pod test với image curl được cho phép:

~~~bash
kubectl -n lab-java-grace run client \
  --image=curlimages/curl:8.10.1 \
  --restart=Never \
  --command -- sh -c \
  'while true; do curl -sS --max-time 25 -o /dev/null -w "%{http_code} %{time_total}\n" "http://grace-demo/work?ms=10000"; sleep 1; done'
~~~

Shell quoting trên dành cho Bash/sh; trên PowerShell hoặc CMD có thể cần cách quote khác. Image tag là ví dụ, kiểm tra registry policy và image availability của môi trường. Dừng client khi hoàn tất lab để tránh request liên tục.

Đọc kết quả:

~~~bash
kubectl -n lab-java-grace logs pod/client --tail=30
kubectl -n lab-java-grace get pods -o wide
~~~

Vì mỗi request mẫu mất khoảng 10 giây, nhiều request có cơ hội đang chạy khi Pod bị thay thế. Để có phép đo ổn định hơn, nên chạy nhiều request có correlation ID và timestamp bằng một load generator nhẹ đã được phê duyệt **chỉ trong namespace lab**. Không cần bắn tải cao.

### 15.4. Chủ động rollout restart

Sau khi client đã gửi request:

~~~bash
kubectl -n lab-java-grace rollout restart deployment/grace-demo
kubectl -n lab-java-grace rollout status deployment/grace-demo --timeout=180s
kubectl -n lab-java-grace get pods -l app=grace-demo -w
~~~

Quan sát:

- Pod mới được tạo và Ready trước khi giảm Pod cũ theo strategy.
- Pod cũ chuyển sang `Terminating`; preStop chạy.
- Java bắt đầu shutdown sau TERM; framework cố hoàn thành request đã nhận.
- Tỷ lệ HTTP 200 so với timeout/connection error của client.
- Sự xuất hiện của log `JAVA_SHUTDOWN_START` và thời gian process thoát.

Khi Pod đã bị xóa, log của nó có thể không truy cập được bằng `kubectl logs`. Nếu muốn đọc lifecycle log đầy đủ, dùng hệ thống log tập trung của lab hoặc theo dõi log Pod trước khi xóa. `kubectl logs --previous` chủ yếu giúp xem container instance trước trong Pod còn tồn tại, **không bảo đảm truy xuất được Pod đã bị xóa**.

### 15.5. Đọc EndpointSlice trong lúc Pod đang kết thúc

Ở một terminal khác:

~~~bash
kubectl -n lab-java-grace get endpointslices \
  -l kubernetes.io/service-name=grace-demo -o yaml
~~~

Kiểm tra các endpoint với `conditions.terminating`, `ready` và `serving` nếu xuất hiện trong khoảng quan sát. Vì quá trình termination có thể ngắn, không thấy một endpoint terminating trong snapshot đơn lẻ **không có nghĩa Kubernetes không cập nhật trạng thái**.

Lưu ý: request từ một Pod client qua Service thường giúp quan sát kết quả routing; dùng `kubectl port-forward` tới một Pod cụ thể có thể bỏ qua hoặc không đại diện cho cơ chế cân bằng tới nhiều endpoint, nên không dùng duy nhất port-forward để chứng minh không có lỗi rollout.

### 15.6. Thử nghiệm đối chứng trong lab

Để hiểu tại sao graceful quan trọng, có thể **trên môi trường lab độc lập** điều chỉnh lần lượt:

- Giảm `terminationGracePeriodSeconds` xuống rất thấp so với request 10 giây.
- Tắt `server.shutdown=graceful` ở một phiên bản ứng dụng kiểm thử.
- Bỏ preStop delay rồi quan sát cửa sổ routing.
- Đổi request thành stream dài và thiết kế reconnect.

Không chạy các đối chứng phá gián đoạn trên production. Khi so sánh, giữ tải, số replica, client timeout và phiên bản proxy càng giống nhau càng tốt, bởi nếu nhiều biến cùng thay sẽ khó kết luận nguyên nhân.

**Kết quả kỳ vọng:** cấu hình hợp lý làm giảm số request bị cắt giữa chừng khi Pod thay thế; không cam kết kết quả “0 lỗi” trên mọi môi trường nếu chưa kiểm chứng client, proxy và dependency.

### 15.7. Dọn dẹp

Dừng client lab và xóa namespace sau khi chắc chắn nó được tạo riêng:

~~~bash
kubectl -n lab-java-grace delete pod client --ignore-not-found
kubectl delete namespace lab-java-grace
~~~

Không xóa namespace nếu có người khác sử dụng hoặc chứa tài nguyên cần giữ.

## 16. Tình huống chuyên sâu

### Tình huống A — Server đã shutdown nhưng Ingress còn gửi traffic

**Dấu hiệu:** app log bắt đầu shutdown lúc 10:00:00, sau đó Ingress tăng `502` trong 2–3 giây, Pod đã có `deletionTimestamp`.

**Phân tích:** có thể có độ trễ endpoint propagation hoặc connection reuse trong proxy. Kiểm tra EndpointSlice, ingress/service mesh drain, keep-alive/HTTP2 và request IDs. preStop buffer có thể giúp nhưng không thay client retry hay cấu hình router.

### Tình huống B — SIGTERM tới JVM nhưng Pod vẫn bị SIGKILL

**Dấu hiệu:** log thấy `JAVA_SHUTDOWN_START`, sau đó Pod chờ gần hết grace period và bị cưỡng bức dừng.

**Phân tích:** có thể shutdown phase hoặc hook kẹt, executor non-daemon thread chưa tắt, DB client close không timeout hoặc nhiều Spring lifecycle phases vượt ngân sách. Đo timeline, thread dump khi có thể và kiểm tra timeout của từng resource.

### Tình huống C — JVM không thấy SIGTERM

**Dấu hiệu:** Pod được terminate bình thường nhưng không có log shutdown hook; process bị kill cuối grace.

**Phân tích:** kiểm tra ENTRYPOINT/shell PID 1, node/kubelet state và hệ thống thu log. Nếu shell không forward signal, chuyển sang exec-form hoặc `exec java ...`. Không kết luận duy nhất từ việc thiếu một dòng log.

### Tình huống D — Payment POST bị retry hai lần

**Dấu hiệu:** một request tạo giao dịch thành công trong database nhưng kết nối bị ngắt khi Pod shutdown. Client retry và sinh thêm giao dịch.

**Phân tích:** graceful shutdown chưa đủ để bảo đảm exactly-once. Cần idempotency key, transaction/unique constraint và cơ chế trả trạng thái giao dịch khi client không nhận response.

### Tình huống E — Kafka consumer bị rebalance khi drain

**Dấu hiệu:** Pod nhận TERM, đóng consumer, message đang xử lý bị giao lại Pod khác.

**Phân tích:** thiết kế shutdown stop polling, complete/commit có hạn, idempotency ở phía business write; kiểm tra consumer group rebalancing và thời hạn session. Không cố giữ Pod sống vô hạn để hoàn tất toàn bộ backlog.

### Tình huống F — WebSocket ngắt mỗi lần deploy

**Dấu hiệu:** người dùng bị reconnect hàng loạt dù Pod khác vẫn Ready.

**Phân tích:** connection sống lâu hơn grace; phải có protocol close/reconnect, session state bên ngoài Pod, resume token và điều phối client connection. Tăng grace lên hàng giờ không phải giải pháp vận hành bền vững.

### Tình huống G — Readiness fail do database overload

**Dấu hiệu:** tất cả Pod trở thành NotReady khi database chậm, Service không có endpoint Ready.

**Phân tích:** readiness dependency cần được thiết kế với mục tiêu khả dụng thực, tránh loại mọi Pod khi hệ thống vẫn có thể phục vụ degraded mode. Liveness không nên restart toàn bộ JVM vì database gặp lỗi tạm thời.

### Tình huống H — Rollout status thành công nhưng SLI tăng lỗi

**Dấu hiệu:** Deployment báo đủ Available replicas, nhưng client p99 và 503 tăng.

**Phân tích:** rollout là một tầng. Cần xem ingress/gateway connection draining, readiness, client pools, ứng dụng mới, dependency latency và metrics người dùng để xác nhận nguyên nhân.

### Tình huống I — Pod chết vì node mất điện

**Dấu hiệu:** không có log TERM/preStop, node NotReady và Pod cũ không phục vụ.

**Phân tích:** không có cơ hội graceful shutdown. Phải dựa vào HA replicas, failure-domain spread, durable queues, transactional semantics và recovery, không phải chỉ tăng grace period.

## 17. Anti-pattern thường gặp

| Sai lầm | Vì sao gây hại | Thay bằng |
|---|---|---|
| `ENTRYPOINT java -jar ...` qua shell không forward signal | JVM có thể không nhận TERM | Exec-form ENTRYPOINT hoặc shell script `exec` |
| Chỉ tăng `terminationGracePeriodSeconds` | Không sửa logic server/job hoặc connection draining | Graceful shutdown, stop admission, đo in-flight, deadline |
| preStop `sleep 60` khi grace cũng 60 giây | Không còn ngân sách cho Java shutdown | Chia thời gian rõ ràng, dùng buffer vừa đủ |
| Chỉ dựa vào readiness false | Connection cũ vẫn có thể gửi request | Server/proxy drain, retry và deadline |
| Chỉ dựa vào Spring graceful server | Background task và consumer có lifecycle khác | Stop intake, commit/checkpoint, executor shutdown |
| Đóng Hikari pool ngay lúc SIGTERM | Request đang xử lý không còn DB connection | Chờ in-flight theo lifecycle rồi mới đóng pool |
| Shutdown hook thực hiện network call không timeout | JVM có thể treo tới SIGKILL | Timeout, fallback và telemetry best-effort |
| Force delete Pod để hoàn tất rollout | Bỏ qua cơ hội graceful, nguy cơ stateful data | Điều tra termination chậm, dùng runbook và budget |
| Cho `POST` retry không idempotent | Có thể tạo tác dụng phụ trùng | Idempotency key và transaction |
| Dùng liveness để kiểm tra mọi dependency | Phụ thuộc lỗi dẫn tới restart toàn bộ replicas | Readiness/degraded mode và liveness nội tại |
| Xem `Running` là đang nhận traffic | Pod có thể NotReady hoặc đang terminating | Ready/EndpointSlice/SLI |
| Chỉ kiểm tra exit code 143/137 | Không đủ để phân biệt nguyên nhân | Reason, logs, Events, node, timeline |
| Cho background job chạy trong Pod không lưu trạng thái | Mất job nếu Pod bị restart | Durable queue, checkpoint, redelivery |

## 18. Checklist triển khai production

### A. JVM và application lifecycle

- [ ] JVM nhận SIGTERM trực tiếp hoặc qua init/signal-forwarding đúng.
- [ ] Framework đã bật và thử graceful shutdown với embedded server đang dùng.
- [ ] Có cơ chế dừng nhận request mới khi terminate.
- [ ] Đo được in-flight requests và có deadline xử lý.
- [ ] Async task, executor, scheduler và message consumers có shutdown có giới hạn.
- [ ] DB pool và outbound clients được đóng sau công việc phụ thuộc.
- [ ] Log/trace/metrics flush có timeout, không cản shutdown vô hạn.
- [ ] Request side effects quan trọng có idempotency và transaction semantics.

### B. Kubernetes workload

- [ ] `readinessProbe` thể hiện khả năng phục vụ đúng; không Ready quá sớm.
- [ ] `startupProbe` bảo vệ JVM warm-up khi cần.
- [ ] `livenessProbe` không gây restart loop vì dependency tạm thời.
- [ ] `preStop` chỉ dùng khi hiểu lý do, cách chạy và thời lượng thực tế.
- [ ] `terminationGracePeriodSeconds` đủ ngân sách và margin.
- [ ] Deployment rollout strategy, capacity và topology phân bố hợp lý.
- [ ] PDB phục vụ bảo vệ voluntary eviction khi phù hợp; không nhầm với rollout.
- [ ] Có cách thu log trước/sau Pod termination từ hệ thống quan sát.

### C. Networking và clients

- [ ] Đã thử routing update qua EndpointSlice và Ingress/service mesh.
- [ ] Client keep-alive, HTTP/2/gRPC stream và connection pooling được xem xét.
- [ ] WebSocket/SSE có tín hiệu đóng và reconnect/resume.
- [ ] Client timeout, retry/backoff và idempotency được thống nhất.
- [ ] Không có session/job state chỉ nằm trong RAM Pod nếu không thể mất.
- [ ] Có SLI lỗi/timeout/latency và công cụ đối soát giao dịch.

### D. Kiểm thử và vận hành

- [ ] Đã chạy rollout restart trong lab dưới in-flight load.
- [ ] Đã so sánh graceful và non-graceful trong môi trường tách biệt.
- [ ] Đã đo timeline preStop → TERM → shutdown → process exit.
- [ ] Đã theo dõi `Terminating`, EndpointSlice và client errors.
- [ ] Đã thử tình huống node failure/abrupt loss bằng kỹ thuật an toàn phù hợp.
- [ ] Có runbook rollback và xử lý request/job bị cắt giữa chừng.

## 19. Ghi nhớ

1. **SIGTERM là yêu cầu dừng, không phải bảo đảm hoàn tất.** Java phải tiếp nhận tín hiệu và có logic lifecycle đúng; SIGKILL/node outage không cho cơ hội cleanup.
2. **preStop chạy trước SIGTERM và nằm trong cùng grace budget.** Sleep quá dài có thể làm hại nhiều hơn lợi.
3. **Readiness, EndpointSlice và application graceful shutdown giải quyết các phần khác nhau.** Một Pod ngừng nhận traffic mới không đồng nghĩa mọi connection cũ đã hoàn tất.
4. **Spring Boot hỗ trợ graceful shutdown**, nhưng `timeout-per-shutdown-phase` là theo pha; HTTP server không tự bảo vệ background worker hoặc dữ liệu giao dịch.
5. **Quản lý in-flight cần deadline.** HTTP, gRPC, WebSocket, SSE, consumer và job dài có chiến lược khác nhau.
6. **Đúng đắn nghiệp vụ cần idempotency và durable state.** Một response bị mất sau commit có thể khiến client retry; graceful shutdown chỉ giảm xác suất.
7. **Deployment strategy và số replica chỉ là một phần HA.** Cần đủ capacity, readiness tốt, phân bố failure domain và quan sát SLI.
8. **Đo bằng hành vi thực tế dưới tải**, không chỉ bằng `kubectl rollout status` hoặc một exit code. Sử dụng logs, EndpointSlice, in-flight metrics và tỷ lệ lỗi người dùng.
9. **Không có cấu hình zero-downtime duy nhất cho mọi ứng dụng.** Thiết kế phải theo request duration, transport, proxy, transaction và failure scenarios.

Chuỗi tư duy vận hành: **Pod được yêu cầu kết thúc → routing dần ngừng nhận việc mới → JVM nhận SIGTERM → ứng dụng hoàn tất hoặc bàn giao công việc đang xử lý → đóng tài nguyên → process thoát trong grace period → kiểm chứng SLI và dữ liệu**. Khi các tầng Kubernetes, Java và client được thiết kế đồng bộ, rolling update và bảo trì node sẽ an toàn hơn mà không phải phụ thuộc vào việc kéo dài thời gian chờ một cách mù quáng.
