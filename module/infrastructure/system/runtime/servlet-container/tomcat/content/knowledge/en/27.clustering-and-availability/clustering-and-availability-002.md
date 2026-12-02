# Chạy nhiều Tomcat sau bộ cân bằng tải

Một instance Apache Tomcat có thể phục vụ nhiều ứng dụng web Java, nhưng khi cần tăng throughput, giảm tác động bảo trì hoặc chịu được lỗi một node, chúng ta thường triển khai **nhiều Tomcat instances phía sau một bộ cân bằng tải** (load balancer — LB). Mô hình này không chỉ là thêm hai địa chỉ IP vào cấu hình proxy. Hệ thống còn phải quyết định: request nào đến node nào, session của người dùng nằm ở đâu, khi node lỗi thì dữ liệu nào còn lại, khi rolling deploy làm sao không ngắt request đang chạy, ai kiểm tra sức khỏe node và địa chỉ/HTTPS ban đầu được truyền đến Servlet như thế nào.

Bài học thuộc chương **Cụm và tính sẵn sàng** của module Apache Tomcat: kiến trúc servlet container, connector, triển khai WAR, session, TLS, logging, giám sát và vận hành production. Nội dung hướng tới Tomcat 11 chạy trên Java 17+ cùng các reverse proxy/LB như HAProxy, NGINX, Apache httpd hoặc thiết bị/cloud LB có chức năng tương đương. Một số ví dụ dùng IP riêng và domain `app.example.test` để minh họa; **không sử dụng chúng như cấu hình production đã được harden hoàn chỉnh**.

Điều quan trọng nhất: **cân bằng tải (load balancing), độ sẵn sàng cao (high availability), session affinity và session replication là bốn vấn đề khác nhau**. Thêm hai Tomcat có thể tăng năng lực xử lý; chỉ khi health checks, failure routing, session strategy, dependency availability, rollout và giám sát được thiết kế đúng thì mô hình mới đạt mức availability mong muốn.

## 1. Kiến trúc hai Tomcat sau một load balancer

~~~mermaid
flowchart TD
    U["Trình duyệt / API clients"] --> DNS["DNS: app.example.test"]
    DNS --> LB["Load balancer / reverse proxy<br/>TLS + routing + health checks"]
    LB -->|"HTTP hoặc HTTPS nội bộ"| A["Tomcat A: 10.20.0.11:8080"]
    LB -->|"HTTP hoặc HTTPS nội bộ"| B["Tomcat B: 10.20.0.12:8080"]
    A --> DB[("Database")]
    B --> DB
    A --> S[("Shared sessions / cache / broker nếu cần")]
    B --> S
    A -.-> OBS["Metrics + logs + tracing"]
    B -.-> OBS
    LB -.-> OBS
~~~

Luồng chuẩn:

1. Client kết nối tới một địa chỉ công khai duy nhất, ví dụ `https://app.example.test`.
2. LB chấm dứt TLS hoặc chuyển tiếp TCP/TLS đến backend theo kiến trúc.
3. LB chọn một backend **healthy/ready** dựa trên thuật toán phân phối và chính sách affinity.
4. Tomcat xử lý Servlet/Filter, session, JDBC/JNDI và trả response qua LB.
5. LB ghi nhận lỗi, request latency, trạng thái pool; Tomcat cung cấp logs/JMX/app metrics.
6. Khi node A không nhận request mới được nữa, LB có thể định tuyến request kế tiếp sang B; **không có nghĩa session của A chắc chắn tồn tại trên B**.

### Các thành phần không tự động được Tomcat quản lý

| Thành phần | Vai trò | Ai thường chịu trách nhiệm? |
|---|---|---|
| Public DNS, public VIP, TLS certificate | Một điểm vào ổn định | Network/platform/LB |
| Routing request, health checks, sticky cookie | Phân phối và loại backend lỗi | LB |
| Servlet container, WAR, HTTP Connector | Xử lý request | Mỗi Tomcat instance |
| HttpSession storage | Giữ trạng thái người dùng | Tomcat Manager hoặc framework session |
| Session replication | Di chuyển/bản sao trạng thái | Tomcat cluster hoặc external session system |
| Database, files/uploads, cache, message broker | State nghiệp vụ dùng chung | Hệ thống bên ngoài Tomcat |
| Deploy/rollback và node drain | Thay node có kiểm soát | CI/CD, orchestrator, vận hành |
| Metrics, traces, incident alerts | Biết backend nào lỗi và vì sao | Observability stack |

Nếu hai WAR giống nhau nhưng node A ghi file upload vào ổ đĩa cục bộ, node B **không tự thấy file đó**. Nếu job scheduler chạy trong cả hai JVM mà không có coordination, job có thể thực thi hai lần. Nếu một WebSocket đang nối node A, LB không thể tự chuyển kết nối đó đang mở sang B mà vẫn bảo toàn socket. Những vấn đề này phải được giải quyết theo từng tầng.

## 2. L4 và L7 load balancing: chọn theo nhu cầu

Một LB tầng 4 (L4) thường đưa quyết định dựa trên TCP/UDP metadata và kết nối; LB tầng 7 (L7) hiểu HTTP request, host, path, cookie và status.

| Tiêu chí | L4 TCP | L7 HTTP/HTTPS |
|---|---|---|
| Cơ sở routing | IP/port, kết nối, flow hash | Host/path/header/cookie/method và backend health |
| TLS | Có thể pass-through hoặc terminate nếu LB hỗ trợ | Thường terminate TLS để xem HTTP |
| Cookie-based affinity | Không có ở kiểu TCP thuần | Có thể đặt/đọc affinity cookie |
| HTTP path health check | Tùy thiết bị; không mặc định từ TCP-only | Hỗ trợ trực tiếp |
| HTTP/2/WebSocket | Chuyển luồng TCP hoặc proxy-aware tùy sản phẩm | Phải xử lý protocol/Upgrade/tunnel đúng |
| Client IP tại Tomcat | Có thể thấy trực tiếp hoặc chỉ LB IP | Thường cần forwarded header/PROXY protocol phù hợp |
| Lợi thế | Đơn giản, ít phụ thuộc HTTP semantics | Policy, observability, routing tinh |

**Kết nối TCP thành công không đồng nghĩa application sẵn sàng.** Một Tomcat có thể nhận SYN và trả HTTP 500 cho mọi endpoint do DB pool chưa initialized. LB L7 nên kiểm tra một endpoint readiness đã xác minh đúng tình trạng cần phục vụ.

### Các thuật toán phân phối

- **Round robin:** luân phiên request/connection; phù hợp node gần tương đương, nhưng không biết session size hay thời gian request.
- **Least connections / least outstanding requests:** ưu tiên node có ít kết nối/request đang xử lý, hữu ích khi request duration thay đổi; phải hiểu HTTP/2 và WebSocket làm số kết nối không tương đương số request.
- **Weighted distribution:** node mạnh nhận nhiều hơn; cần đo thật throughput/CPU/memory và capacity.
- **Consistent hash:** ổn định mapping theo key khi topology thay đổi phần nào, nhưng không thay shared state hay bảo đảm session tồn tại trên node mới.
- **Sticky session:** route cùng client/session về cùng backend trong thời gian thích hợp; là chính sách affinity, có thể phối hợp một thuật toán phân phối ban đầu.

Không có thuật toán đúng cho mọi workload. Nên đo RPS, request duration, kết nối lâu, session distribution và CPU/GC theo từng node trước khi quyết định.

## 3. Định nghĩa availability và failure domain trước khi cấu hình

Hai backend trong cùng một VM hoặc cùng một host vật lý vẫn có điểm lỗi chung. Hai Tomcat ở hai availability zones nhưng cùng một database đơn có thể cùng chết khi database mất. Một LB duy nhất không có HA có thể trở thành single point of failure.

| Tình huống | Hai Tomcat giúp gì? | Cần thêm gì? |
|---|---|---|
| Một JVM crash | LB bỏ node lỗi, node khác phục vụ request mới | Health detection, session policy, capacity |
| Một host hỏng | Chỉ hữu ích khi hai Tomcat ở hai hosts/failure domains | Hạ tầng mạng/host độc lập |
| LB process/host hỏng | Backend vẫn khỏe nhưng không thể nhận traffic | LB có HA, managed LB hoặc failover VIP |
| DB hỏng | Cả hai app có thể lỗi | DB HA và dependency resilience |
| WAR mới có bug trên mọi node | Nhiều node cùng lỗi | Canary, staged rollout, rollback |
| Nhà mạng/AZ lỗi | Tùy topology | Multi-AZ, network routing, quorum/consistency |
| Session chỉ ở node A | B phục vụ request nhưng user có thể mất phiên | Sticky + session replication/shared store hoặc chấp nhận re-login |

Mô hình availability thực tế cần đặt mục tiêu, ví dụ SLO 99,9%/99,95%, **RTO** (thời gian khôi phục) và **RPO** (mức mất dữ liệu chấp nhận được). RPO cho giỏ hàng, draft form và thao tác thanh toán có thể khác nhau. Không thể khẳng định “zero downtime” chỉ bằng cách bật round-robin.

### Một nguyên tắc capacity đơn giản: N-1

Khi cần chịu lỗi một node, hãy tính công suất tại trạng thái còn **N-1 node**:

\[
\text{Peak request load}
\leq (N-1)\times \text{safe sustainable load per node}
\]

Đây là giới hạn lý tưởng cho các node đồng đều, không tính affinity skew, long-lived connections, GC và downstream bottleneck.

Ví dụ ba node, mỗi node đã load-test chịu **400 RPS ổn định** dưới SLO, peak là **600 RPS**. Sau khi một node mất, hai node còn lại chia khoảng 300 RPS/node (75% safe capacity), có headroom giả định. Nếu peak lại là 900 RPS thì hai node chỉ đủ 800 RPS và không đạt yêu cầu. Đừng dùng throughput đo trong điều kiện lý tưởng làm safe capacity nếu chưa kiểm tra p99/errors.

## 4. Health check: liveness khác readiness

LB phải biết **khi nào gửi traffic đến từng instance**. Có hai loại health thường bị nhầm:

- **Liveness:** process/JVM còn hoạt động đủ để supervisor cân nhắc giữ hay restart?
- **Readiness:** instance **hiện có thể nhận request mới** theo hợp đồng của ứng dụng hay chưa?

Một TCP health check chỉ xác nhận Connector lắng nghe. Một HTTP `GET /internal/ready` có thể phản ánh Context đã khởi động, cấu hình đã nạp, trạng thái drain, và những dependencies thiết yếu. Nhưng nếu endpoint gọi database đắt tiền mỗi 2 giây, chính health checker sẽ tạo áp lực.

### Những yêu cầu cho endpoint readiness

1. Trả **200** khi node sẵn sàng theo policy, trả **503** khi không nhận request mới.
2. Không tạo `HttpSession`; không login, không ghi DB hoặc tạo dữ liệu.
3. Rẻ, idempotent, timeout ngắn và chỉ truy cập được từ LB/monitoring network.
4. Không làm lộ secret, cấu hình nhạy cảm hoặc danh sách endpoints nội bộ.
5. Không tự báo healthy chỉ vì Java process còn sống nếu WAR chưa deploy hoặc dependency thiết yếu hỏng.
6. Có cách chuyển `ready=false` trước rolling restart để ngừng nhận lưu lượng mới.
7. Không coi một lần fail ngẫu nhiên là node chết ngay: cấu hình rise/fall/timeout hợp lý.

### Servlet readiness tối giản

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/internal/ready")
public class ReadinessServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest req,
                         HttpServletResponse resp) throws IOException {
        boolean ready = Boolean.TRUE.equals(getServletContext().getAttribute("ready"));
        resp.setStatus(ready ? 200 : 503);
        resp.setContentType("text/plain; charset=UTF-8");
        resp.getWriter().write(ready ? "ready" : "not-ready");
    }
}
~~~

**Đây chỉ là minh họa contract.** Ứng dụng phải cung cấp lifecycle quản lý thuộc tính `ready`, đặt `true` sau khi khởi tạo xong, đưa về `false` trước khi drain; nếu không đặt thì ví dụ trả 503 liên tục. Trong một nền tảng có readiness endpoint/framework sẵn, ưu tiên dùng endpoint đã được quản lý, có bảo mật và độ tin cậy phù hợp.

### Đừng để một dependency không thiết yếu làm mọi node bị loại

Nếu tính năng gửi email bị lỗi, app có thể vẫn phục vụ trang tra cứu. Readiness nên chỉ thất bại khi node **không thể đáp ứng traffic đang được LB gửi đến**, còn các dependency không thiết yếu nên có degraded metric/alert riêng. Ngược lại, nếu mọi request cần DB và DB không khả dụng, readiness từ chối traffic có thể đúng nhưng sẽ dẫn tới **toàn bộ backend bị unhealthy**; phải có policy response ở LB và runbook dependency outage.

## 5. Sticky sessions là affinity, không phải sao chép session

Với `StandardManager` giữ `HttpSession` trong heap của Tomcat A, những request cùng user nên quay lại A để đọc đúng attributes. LB có thể sử dụng affinity cookie hoặc route suffix. Nếu routing ngẫu nhiên:

~~~text
Request 1: Browser -> LB -> Tomcat A
           A tạo HttpSession S123 với cart=2 items

Request 2: Browser -> LB -> Tomcat B
           B không biết S123; app có thể xem như session mới
~~~

**Sticky session** làm giảm vấn đề ở **bình thường**, nhưng khi Tomcat A chết, LB phải chuyển request sang B và session S123 có thể không tồn tại. Kết quả: người dùng bị logout, mất giỏ hàng/draft hoặc app tạo session mới, tùy cách xây dựng.

### Hai loại affinity cookie dễ nhầm

1. **Cookie do LB tạo:** ví dụ `TOMCAT_ROUTE=a`, giúp proxy nhớ backend. Không phải `HttpSession` và không chứa session attributes.
2. **`JSESSIONID` do Tomcat tạo:** định danh session của webapp. Nếu cấu hình `Engine.jvmRoute`, Tomcat có thể tạo session ID có suffix route như `<random>.nodeA`, để các LB hỗ trợ route-aware routing (như mod_jk) nhận ra backend.

Nếu HAProxy ví dụ trong bài dùng một cookie `TOMCAT_ROUTE` riêng, **không bắt buộc** đặt `jvmRoute` để HAProxy hiểu cookie đó. Ngược lại, đặt `jvmRoute` một mình **không khiến mọi LB tự phân tích JSESSIONID suffix**. Phải chọn một chiến lược rõ ràng và kiểm chứng với LB thực tế.

### Khi nào không cần sticky?

Khi API thực sự stateless hoặc session/auth state nằm ở shared store với consistency phù hợp, LB có thể phân phối request linh hoạt. Tuy nhiên, phải kiểm tra:

- Security state, CSRF, OAuth authorization flow, session fixation protection.
- Cache local và background jobs có khác nhau giữa nodes không.
- File upload/draft và WebSocket subscriptions có state local không.
- Mỗi node đã deploy cùng WAR/schema/config và cùng logic signing/keys chưa.

Stateless HTTP không tự giải quyết WebSocket connection affinity trong **thời gian socket đang mở**, và không tự bảo đảm background jobs không chạy hai lần.

## 6. Engine.jvmRoute và session route suffix

Tomcat cho phép đặt `jvmRoute` ở `Engine` để tạo session ID có route suffix khi dùng cơ chế LB dựa trên `JSESSIONID`:

~~~xml
<!-- Fragment trong server.xml của Tomcat A, không phải cả file. -->
<Engine name="Catalina"
        defaultHost="localhost"
        jvmRoute="nodeA">
    <!-- Host, Realm, Valve... của A -->
</Engine>
~~~

Trên Tomcat B, dùng `jvmRoute="nodeB"`. **Mỗi node phải có route ID riêng** trong cùng pool; ID của Tomcat phải khớp cấu hình worker của một LB hiểu route (ví dụ mod_jk). Không dùng cùng `jvmRoute` trên cả hai node.

~~~text
JSESSIONID=5D8F...nodeA
                \______/ route suffix (minh họa)
~~~

Trong thực tế session ID chứa thành phần ngẫu nhiên bí mật, không nên ghi toàn bộ ID vào access log hoặc sử dụng session ID làm username. Route suffix chỉ giúp LB xác định backend, không phải token xác thực cho hệ thống phía sau.

### Failover và JvmRouteBinderValve

Trong mô hình Tomcat cluster + mod_jk có session replication, `JvmRouteBinderValve` có thể giúp rewrite route suffix khi session của một node lỗi chuyển sang node còn sống. Kịch bản này **chỉ có ý nghĩa khi B đã có/khôi phục được session state**, và cách cấu hình valve phải phù hợp với cluster. Nó không tự tạo replica hay làm cookie của mọi loại LB chuyển route.

Tomcat 11 có tài liệu riêng về cách dùng `JvmRouteBinderValve` với mod_jk. Với HAProxy cookie riêng, cần làm theo cơ chế health/affinity failover của HAProxy chứ không tự mặc định valve mod_jk sẽ giải quyết tất cả.

## 7. Các chiến lược HttpSession khi có nhiều node

| Chiến lược | Khi node A chết, B có state? | Chi phí chính | Trường hợp dùng |
|---|---|---|---|
| **Stateless** (không server-side HttpSession cần duy trì) | State nghiệp vụ nằm ngoài node hoặc client xác thực lại | External store/token design | API, service có state ngoài JVM |
| **Sticky + local StandardManager** | **Không**, trừ state từ nguồn khác | Re-login và mất session khi failover | Ứng dụng chấp nhận session loss |
| **Tomcat DeltaManager** | Có thể, nếu replication đã hoàn tất và app `<distributable/>` đúng | All-to-all network + heap + serialization | Cụm nhỏ |
| **Tomcat BackupManager** | Có thể, nếu primary/backup và failover đúng | Một backup per session, membership/consistency | Cụm cần giảm bản sao |
| **PersistentManager + Store** | Phụ thuộc store, policy restore và failover design | Disk/DB latency, serialization, shared path/store | Có persistence yêu cầu rõ |
| **External session system** (ví dụ framework tích hợp Redis) | Có thể, nếu store reachable và semantics đúng | Network, serialization, dependency HA | Scale ngang theo framework |

Tomcat clustering **không tự động bật** chỉ vì có nhiều backend và sticky cookie. Muốn dùng session replication cần cấu hình cluster, Manager, application `<distributable/>`, các attributes có khả năng serializable và network membership/replication tin cậy.

**Một giao dịch nghiệp vụ quan trọng không nên chỉ tồn tại trong HttpSession.** Đơn hàng, số dư, payment state hoặc inventory phải có authoritative store và giao thức idempotency/concurrency phù hợp. Replication session không thay database transaction hoặc distributed consistency.

## 8. Ví dụ HAProxy: hai backend, HTTPS, readiness và affinity

HAProxy là một phương án L7 phổ biến. Ví dụ sau minh họa **TLS termination tại HAProxy**, hai Tomcat chạy HTTP trên mạng riêng, kiểm tra `GET /shop/internal/ready` và LB phát hành cookie affinity riêng. Các địa chỉ, đường dẫn certificate, tên backend và tên Context là **giả định**.

~~~haproxy
global
    log stdout format raw local0
    maxconn 10000

defaults
    mode http
    timeout connect 5s
    timeout client 60s
    timeout server 60s
    timeout http-request 10s

frontend https_app
    bind :443 ssl crt /etc/haproxy/certs/app.example.test.pem

    # Giới hạn Host header thay vì phản chiếu giá trị tùy ý.
    acl expected_host hdr(host) -i app.example.test
    http-request deny unless expected_host

    # Không tin các forwarded headers do client tự gửi.
    http-request del-header Forwarded
    http-request del-header X-Forwarded-For
    http-request del-header X-Forwarded-Proto
    http-request del-header X-Forwarded-Host
    http-request set-header X-Forwarded-For %[src]
    http-request set-header X-Forwarded-Proto https
    http-request set-header X-Forwarded-Host %[req.hdr(Host)]

    default_backend tomcat_pool

backend tomcat_pool
    balance roundrobin
    option httpchk
    http-check send meth GET uri /shop/internal/ready ver HTTP/1.1 hdr Host app.example.test
    http-check expect status 200
    default-server inter 2s fall 3 rise 2

    # LB cookie khác với JSESSIONID của Tomcat.
    cookie TOMCAT_ROUTE insert indirect nocache secure httponly

    # Với kết nối WebSocket/tunnel, timeout riêng phải được kiểm thử.
    timeout tunnel 1h

    server nodeA 10.20.0.11:8080 check cookie a
    server nodeB 10.20.0.12:8080 check cookie b
~~~

### Mẫu trên thực sự làm gì?

1. Client dùng TLS tới LB trên cổng 443; LB đọc HTTP request.
2. LB chỉ cho một giá trị Host được phép (cần điều chỉnh nếu hợp lệ có hostname khác hoặc `:443`).
3. LB loại các forwarded headers chưa tin rồi tự tạo từ nguồn đã xác định.
4. Mỗi backend phải trả **200** tại readiness path; `fall 3` và `rise 2` điều tiết việc đánh dấu node down/up sau một số kết quả check.
5. LB phân phối kết nối/request mới bằng round-robin, sau đó phát cookie `TOMCAT_ROUTE` giúp các request sau ưu tiên backend đã chọn.
6. Nếu backend không sẵn sàng, LB chọn backend khác theo policy. **Cookie LB không sao chép HttpSession**.

### Những phần phải bổ sung trước production

- Có HA cho chính HAProxy (managed LB, active/passive hoặc phương án tương đương).
- Giới hạn quản trị cổng 8080 bằng firewall/security group, chỉ cho traffic từ LB.
- Nếu mạng LB → Tomcat không được tin cậy hoặc chính sách bắt buộc encryption in transit, dùng HTTPS backend/mTLS và xác minh certificate thay cho HTTP nội bộ.
- Có TLS versions/cipher policy, certificate rotation, key protection, OCSP nếu theo tiêu chuẩn tổ chức.
- Có `timeout http-keep-alive`, queue limits, maxconn/backend limits, retries/circuit breakers được kiểm thử với thực tế.
- Xác nhận cookie affinity attributes/path/domain/SameSite theo browser và ứng dụng; `TOMCAT_ROUTE` không thay cookie session `JSESSIONID`.
- Giới hạn quyền truy cập readiness URL tại network/LB. Trong một deployment có `/shop` là Context, health path phải tồn tại đúng đường.
- Cần thiết kế access logging, metrics, status admin socket riêng và chính sách rate limiting/WAF.
- Áp cấu hình qua pipeline với `haproxy -c -f <config>`, có rollback và kiểm thử failover. **Không chạy lệnh reload trên production chỉ từ ví dụ này.**

**Lưu ý:** ví dụ dùng HAProxy L7 với affinity cookie **riêng**. Nó không phụ thuộc Tomcat `Engine.jvmRoute`. Nếu triển khai với mod_jk/mod_proxy_balancer hoặc một cloud LB có cookie stickiness khác, cấu hình routing và failover phải bám đúng sản phẩm đó.

## 9. Tomcat nằm sau reverse proxy: nhận đúng HTTPS và client IP

Khi LB terminate TLS và kết nối HTTP tới Tomcat, Servlet có thể thấy:

~~~text
request.getRemoteAddr()     = 10.20.0.10    (IP của LB)
request.getScheme()         = "http"
request.isSecure()          = false
request.getServerPort()     = 8080
~~~

Trong khi URL public thật là `https://app.example.test/shop`. Nếu ứng dụng generate redirect, absolute URL hoặc kiểm tra `isSecure` dựa trên giá trị sai, sẽ gặp redirect loop, HTTP links trong trang HTTPS, cookie Secure policy sai, lỗi OAuth callback hoặc CSRF origin/scheme mismatches.

Tomcat hỗ trợ `RemoteIpValve` để suy ra thông tin request ban đầu từ **forwarded headers do proxy tin cậy thiết lập**. Ví dụ fragment `Engine` trên Tomcat A:

~~~xml
<Engine name="Catalina" defaultHost="localhost">
    <Valve className="org.apache.catalina.valves.RemoteIpValve"
           internalProxies="10.20.0.10/32"
           remoteIpHeader="x-forwarded-for"
           protocolHeader="x-forwarded-proto"
           requestAttributesEnabled="true" />

    <Host name="localhost"
          appBase="webapps"
          autoDeploy="false">
        <Alias>app.example.test</Alias>
        <Valve className="org.apache.catalina.valves.AccessLogValve"
               directory="logs"
               prefix="access."
               suffix=".log"
               pattern="%a %t %m %U %s %D"
               requestAttributesEnabled="true" />
    </Host>
</Engine>
~~~

Đây **chỉ là fragment giải thích** chứ không thay thế `server.xml` đầy đủ; ở instance thật phải giữ cấu trúc Service/Engine/Host/Realm/Valve cần thiết và cấu hình port, Context đúng. Mạng `10.20.0.10/32` là IP LB giả định, **không** dùng nếu LB của bạn có nhiều egress IP hoặc proxy chain khác.

### Vì sao không tin X-Forwarded-For trực tiếp?

Client HTTP có thể tự gửi `X-Forwarded-For: 127.0.0.1` hoặc `X-Forwarded-Proto: https`. Nếu Tomcat tin header bất kể TCP peer là ai, attacker có thể giả IP, làm sai access policy, rate limiting, audit hoặc redirect scheme.

Điều kiện bắt buộc:

1. LB/edge **xóa hoặc ghi đè** forwarded headers do client cung cấp theo chính sách.
2. Tomcat chỉ áp `RemoteIpValve` cho các proxy có peer IP nằm trong `internalProxies`/`trustedProxies` hợp lệ.
3. Connector backend không mở trực tiếp cho Internet để client bypass LB.
4. Không tin `X-Forwarded-Host`/`Forwarded` từ untrusted hops khi generate URL.
5. Có test cho IPv4, IPv6, nhiều proxy hops và Host header có port.
6. Khi dùng `RemoteIpValve` cùng `AccessLogValve`, `requestAttributesEnabled="true"` cần được kiểm tra ở access log để ghi đúng client IP đã xử lý.

Tomcat 11 có default `internalProxies` rộng cho nhiều private ranges; với môi trường có threat model cụ thể, nên cấu hình dải proxy chính xác chứ không mặc định mọi host ở mạng private đều là proxy đáng tin.

### proxyName/proxyPort khác RemoteIpValve

`<Connector>` hỗ trợ `proxyName`, `proxyPort` và một số thiết lập về scheme/secure. Chúng có thể phù hợp với cấu hình proxy tĩnh, một public host/port, nhưng **không tự xử lý chain client IP** và có thể xung đột khi cùng Connector nhận nhiều public hosts hoặc có nhiều lớp TLS termination. Đừng đồng thời cấu hình nhiều nguồn “truth” về HTTPS/Host mà không có test về URL, redirect và cookie.

## 10. Cấu hình Connector và giới hạn mạng của mỗi Tomcat

Trên Tomcat A, Connector backend có thể dùng:

~~~xml
<!-- Fragment trong Service đang dùng. IP phải tồn tại trên node A. -->
<Connector address="10.20.0.11"
           port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           connectionTimeout="20000"
           maxThreads="200"
           maxConnections="8192" />
~~~

Trên B thay `address` cho đúng interface `10.20.0.12`. Nếu process trong container không có IP này làm interface local, bind theo cơ chế container (thường `0.0.0.0` bên trong namespace) rồi hạn chế bằng NetworkPolicy/firewall/security group. **Không ràng buộc trực tiếp một IP mẫu không tồn tại trên host.**

Đặt `maxThreads`/`maxConnections` theo tải, Servlet async, HTTP/2, DB pool và memory headroom. Nếu Connector dùng shared Executor, giá trị `maxThreads` trên Connector có thể không điều khiển pool thực tế như trường hợp default. Khi scale từ một lên nhiều node, DB pool tổng cũng tăng — phải kiểm tra số kết nối tối đa của database, tránh khiến hệ thống chung nghẽn.

### Kiểm tra health qua đúng backend

Trong lab nội bộ, sau khi URL readiness đã tồn tại:

~~~bash
# Chỉ kiểm tra node test được phép; không bỏ qua TLS verification với public HTTPS.
curl -i --connect-timeout 2 --max-time 5 \
  -H 'Host: app.example.test' \
  http://10.20.0.11:8080/shop/internal/ready

curl -i --connect-timeout 2 --max-time 5 \
  -H 'Host: app.example.test' \
  http://10.20.0.12:8080/shop/internal/ready
~~~

Hai node cần cùng route/Host/Context path, trừ khi routing được thiết kế khác có chủ đích. Khi backend URL trực tiếp trả 200 nhưng LB vẫn đánh dấu down, kiểm tra health request Host/method/path, firewall, timeout, TLS mode, proxy route, status 301/302 và response code expectation.

## 11. Tomcat cluster replication: khi nào và cách bắt đầu

Tomcat có clustering module dựa trên Apache Tribes. Trong lab **cách ly, tin cậy** để quan sát behavior, tài liệu Tomcat mô tả cấu hình đơn giản:

~~~xml
<!-- Cấu hình demo đơn giản, KHÔNG phải baseline production an toàn. -->
<Cluster className="org.apache.catalina.ha.tcp.SimpleTcpCluster"/>
~~~

Đặt trong `Engine` hoặc `Host` theo topology. Với cấu hình tối giản này, Tomcat thường dùng `DeltaManager` mặc định và **multicast discovery** — không hoạt động ở mọi cloud/Kubernetes network, và không an toàn nếu chạy trên mạng không tin cậy mà không có chính sách bảo vệ cluster traffic.

Ứng dụng cần chỉ rõ rằng session có thể phân phối:

~~~xml
<!-- Fragment trong WEB-INF/web.xml theo Jakarta Servlet 6.1 -->
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.1">
    <distributable/>
</web-app>
~~~

Đây chỉ là skeleton; trong ứng dụng thực tế, giữ nguyên những Servlet/Filter/Listener/security mappings của `web.xml` và bổ sung `<distributable/>` tại vị trí hợp lệ.

### Điều kiện hoạt động

- Các Tomcat nodes tương thích về version/module và deploy WAR/context tương thích.
- Session attributes được lưu dưới dạng có thể serialize theo yêu cầu cluster manager.
- Các node tìm thấy nhau bằng membership phù hợp (multicast hoặc static membership).
- Replication ports, receiver bind address và advertised addresses phải hoạt động qua firewall.
- Đồng bộ thời gian, tránh bất thường khi expiry/timeline/audit.
- Có sticky routing để giảm request hopping, dù session replicated.
- Security cho membership và replication traffic, không expose cluster service port ra Internet.
- Kiểm thử mutable session attributes: cập nhật object bên trong mà không gọi `setAttribute` lại có thể không được phát hiện và replicate như kỳ vọng.

### DeltaManager, BackupManager và external store

**DeltaManager** sao chép session deltas tới **mọi thành viên**. Thường phù hợp cụm nhỏ, đồng nhất; tài liệu Tomcat lưu ý không nên dùng all-to-all cho cụm lớn (khoảng trên bốn nodes). Với nhiều node, replication bandwidth và heap replicas tăng rất nhanh.

**BackupManager** lưu bản backup vào **một node** thay vì mọi node, biết node nào đã deploy Context tương ứng và thích hợp hơn khi cần giảm số replica. Nhưng nó vẫn phụ thuộc đúng membership, failover routing và bảo đảm consistency đã chọn.

**External session store** do framework quản lý có thể cho phép scale độc lập với Tomcat cluster, nhưng thêm điểm phụ thuộc network và store HA. Không vừa bật Tomcat replication vừa bật framework session replication độc lập trên cùng một logical session nếu chưa xác định rõ ownership.

### Đồng bộ so với bất đồng bộ

| Replication mode | Chi phí | Rủi ro/giới hạn |
|---|---|---|
| Sync/ack | Request có thể phải chờ replication acknowledgment | p99 latency tăng theo network/backup |
| Async | Thường giảm request-path latency | RPO có thể lớn hơn 0 nếu node chết trước khi replica cập nhật |

Ngay cả đồng bộ không tự biến HTTP session thành database transaction phân tán. Hai request đồng thời chỉnh cùng mutable attribute trên các node có thể race, và lưu trạng thái nghiệp vụ không có idempotency vẫn có lỗi. Hãy test login, cart, logout, failover và duplicate POST trước khi lựa chọn mode.

### Bảo vệ cluster channel

Tomcat cluster giả định mạng **đáng tin**. Sử dụng private LAN, VPN, IPsec hoặc TLS của channel theo tính năng/version hỗ trợ; cấu hình discovery/tin cậy phù hợp. **Không copy các ví dụ JMX hoặc cluster với `authenticate=false`/`ssl=false` vào mạng không tin cậy**. Tài liệu Tomcat cũng cảnh báo `EncryptInterceptor` là giải pháp cũ không còn được khuyến nghị; không xem nó thay thế một trusted network.

## 12. State ngoài HttpSession: những thứ dễ bỏ sót

Một cluster có session replication vẫn có thể lỗi vì các loại state khác:

| State | Nếu lưu local trên A | Phương án thiết kế |
|---|---|---|
| File upload, ảnh, report | B không thấy file hoặc thấy khác version | Object storage/shared store với ACL/quyền, atomic publish |
| Local in-memory cache | Data có thể khác giữa A/B | Cache TTL + invalidation, distributed cache khi cần |
| Scheduled jobs | Job có thể chạy **hai lần** | Leader election, distributed lock, singleton scheduler hoặc idempotent jobs |
| Database schema migrations | Hai nodes cùng thay schema hoặc version lệch | Migration trước/cùng rollout theo backward compatibility |
| WebSocket room membership | Chỉ nằm trong process A | Broker/pub-sub; reconnect và resubscribe trên B |
| Per-node rate limit | Client có thể đổi backend để né limit | Shared counter/bucket hoặc bảo vệ tại LB/gateway |
| Authentication/signing secrets | Node B không verify cookie/token do A phát | Secret distribution có kiểm soát/rotation đồng bộ |
| JNDI DataSource config | Khác URL/pool/credential giữa A/B | Config management, secret store và validation |
| Background message consumer | Duplicate processing khi scale replicas | Consumer-group/offset/idempotency và hợp đồng broker |

**Nguyên tắc:** xác định owner của mỗi state (request, session, JVM, database, broker, object store); đừng gọi hệ thống “stateless” chỉ vì Controller không dùng `HttpSession` trong khi các thư viện vẫn giữ cache/lock/secret local quan trọng.

## 13. TLS termination, cookie và bảo mật trong mô hình proxy

Một kết nối ngoài thường là `https://app.example.test`, nhưng backend có thể dùng HTTP nội bộ hoặc HTTPS re-encryption. Chọn theo threat model:

| Mô hình | Ưu điểm | Rủi ro/điểm kiểm tra |
|---|---|---|
| TLS terminate tại LB, HTTP nội bộ | Đơn giản, giảm TLS cost trên node | Chỉ phù hợp nếu network path tin cậy và policy cho phép |
| TLS terminate + TLS tới Tomcat | Bảo vệ traffic mỗi hop | Cần xác minh certificate, trust chain, SNI/mTLS và rotation |
| TLS pass-through (L4) | Tomcat quản lý TLS trực tiếp | LB không thể dùng cookie/path-based HTTP routing nếu không giải mã |

Cookie `JSESSIONID` (nếu ứng dụng dùng HttpSession) và LB affinity cookie phải được cấu hình bảo vệ đúng mức: `Secure` khi public HTTPS, `HttpOnly` nếu không cần JavaScript đọc, `SameSite`/domain/path theo login/SSO flow, session ID rotation sau authentication, logout/invalidation và CSRF protection.

### Chính sách mạng tối thiểu

- Chỉ mở public 443 của LB; không public backend 8080, JMX, Manager, Host Manager hoặc AJP.
- LB chỉ nói tới đúng backend IP/port; Tomcat chỉ chấp nhận từ mạng/hệ thống proxy được cấp phép.
- Mọi forwarded headers do edge xác nhận, không dùng header từ client như bằng chứng IP/HTTPS.
- Mã hóa traffic cluster replication và shared session store khi network không được tin cậy.
- Không log toàn bộ `JSESSIONID`, Authorization hoặc secret trong proxy/Tomcat access logs.
- Quản lý certificate, signing keys, CI credentials, backend service accounts riêng cho từng môi trường.
- Bật rate limiting/bot controls phù hợp ở edge để một backend outage không thành traffic storm trên node còn lại.

Tomcat Manager và Host Manager có quyền deploy/host management mạnh: chỉ mở chúng qua kênh quản trị riêng, không route `/manager/*` từ public virtual host chỉ vì backend chạy chung Connector.

## 14. HTTP keep-alive, HTTP/2, Servlet async và WebSocket

Không phải mọi request đi qua LB có cùng tuổi thọ hoặc cùng cơ chế gắn backend.

### HTTP/1.1 keep-alive

LB có thể giữ kết nối giữa client ↔ LB và LB ↔ Tomcat để tái sử dụng TCP/TLS. **Không đồng nhất connection affinity với session affinity**: một client có thể mở nhiều TCP connections; một HTTP request mới có thể dùng backend connection khác; HTTP keep-alive giữa LB và Tomcat có thể phục vụ requests của nhiều client tùy implementation.

Một server có nhiều connection idle chưa chắc có nhiều request threads đang bận. Với Tomcat NIO Connector, request worker thread không bắt buộc bị chiếm toàn bộ thời gian TCP keep-alive còn mở.

### HTTP/2

HTTP/2 cho phép multiplex nhiều streams trên một kết nối client ↔ LB. Nếu LB terminate HTTP/2 rồi gửi HTTP/1.1 đến Tomcat, cần đo connection pooling và concurrency ở cả hai hop. Nếu LB chuyển HTTP/2 tới backend, phải cấu hình ALPN/h2 hoặc h2c phù hợp và kiểm tra connector/protocol thực tế.

Không chọn “least connections” rồi giả định một connection tương đương một request: HTTP/2 có thể phục vụ nhiều requests đồng thời, WebSocket giữ connection lâu, requests streaming có thời gian sống khác nhau.

### Servlet asynchronous requests

`AsyncContext` cho phép Servlet request tạm giải phóng container thread trong lúc chờ công việc async. Nhưng request vẫn đang tồn tại và cần một backend để hoàn tất response. Khi drain/stop node, asynchronous requests, server-sent events (SSE) và streaming phải được xử lý trong **grace period** hoặc có cơ chế reconnect.

### WebSocket

WebSocket bắt đầu bằng HTTP Upgrade (thường HTTP/1.1), sau đó là kết nối hai chiều lâu dài. LB chọn node cho **handshake**, còn WebSocket đã mở vẫn gắn node đó cho tới khi đóng. Node A chết → socket mất; LB không “di chuyển live socket” sang B.

Ứng dụng cần:

- Client tự reconnect có exponential backoff và jitter.
- Re-authenticate và subscribe lại vào room/topic sau reconnect.
- Pub/sub hoặc broker để B nhận các events cần gửi cho client vốn ở A.
- Sequence/ACK/replay nếu dữ liệu không được phép mất; `HttpSession` replication không thay replay WebSocket messages.
- Idle/ping-pong, read/write timeout và maximum connections phù hợp ở LB lẫn Tomcat.
- Drain có deadline và close frame khi có thể; khi node crash thì client phải chấp nhận reconnect.

Ví dụ NGINX cho **đường WebSocket đơn**, giả định upstream đã được cấu hình và backend path hợp lệ:

~~~nginx
http {
    upstream tomcats {
        server 10.20.0.11:8080;
        server 10.20.0.12:8080;
    }

    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;
        # ssl_certificate và ssl_certificate_key phải được cấu hình.

        location /shop/ws/ {
            proxy_pass http://tomcats;
            proxy_http_version 1.1;
            proxy_set_header Host $host;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_read_timeout 3600s;
        }
    }
}
~~~

**Đây là fragment minh họa Upgrade/tunnel, không phải cấu hình NGINX production hoàn chỉnh**: thiếu certificate paths, trusted forwarded headers, HTTP routes còn lại, health checking theo khả năng bản NGINX đang dùng, authentication/authorization và session affinity. `proxy_read_timeout` cần kết hợp traffic/heartbeat, không đặt một số rất lớn rồi bỏ kiểm soát zombie connections.

## 15. Retry, timeout và tránh duplicate khi backend lỗi

Giả sử client gửi:

~~~http
POST /shop/orders HTTP/1.1
Host: app.example.test
Content-Type: application/json

{"sku":"item-123","quantity":1}
~~~

LB chuyển tới Tomcat A. A tạo đơn hàng và commit DB, nhưng **đường truyền giữa A và LB đứt trước khi response tới client**. Nếu LB tự động retry POST sang B, B có thể tạo thêm một đơn hàng. Người dùng cuối nhận một success/error không đồng nghĩa business transaction đã xảy ra đúng một lần.

### Phân loại retry

| Request | Khi nào có thể cân nhắc retry? | Rủi ro |
|---|---|---|
| GET/HEAD idempotent đúng chuẩn ứng dụng | Backend chưa xử lý hoặc failure được định nghĩa rõ; retry có giới hạn | Backend GET có side effect trái chuẩn thì vẫn nguy hiểm |
| PUT/DELETE được thiết kế idempotent | Theo hợp đồng nghiệp vụ và auth | Concurrent updates, version checks |
| POST thanh toán/tạo đơn | Chỉ khi có idempotency key và deduplication bền vững | Duplicate charges/orders nếu retry mù |
| File upload / streaming | Cần cơ chế resume/part IDs | Upload một phần, file hỏng hoặc hai bản sao |
| WebSocket/SSE | Reconnect rồi resume theo protocol | Mất/nhận trùng events |

**Không bật retry tất cả 5xx hoặc broken connections mà chưa phân loại method và trạng thái commit.** Timeout trên một hop cũng không chứng minh ứng dụng chưa xử lý. Đối với POST quan trọng, đưa client-generated `Idempotency-Key` hoặc request ID có cơ chế unique/durable storage ở tầng nghiệp vụ, kèm transaction logic và TTL phù hợp.

### Timeout là một chuỗi

~~~text
Client deadline
    |
    +-- LB timeout (connect / queue / backend response / tunnel)
          |
          +-- Tomcat Connector timeout và async timeout
                |
                +-- JDBC/HTTP client timeout tới dependency
~~~

Nếu timeout outer layer ngắn hơn thời gian thực thi downstream, LB có thể trả 504 trong khi backend còn tiếp tục chạy. Vì vậy, thiết kế **deadline propagation/cancellation** và idempotent completion phù hợp, không chỉ tăng timeout từ 30 giây lên 5 phút. Với WebSocket/SSE, dùng timeout tunnel/read khác request HTTP ngắn.

## 16. Rolling deploy và graceful drain

“Zero-downtime deployment” cần nhiều hơn việc restart lần lượt hai JVM. Khi tắt node A, LB phải ngừng gửi **request mới** tới A trước khi A kết thúc những request đang xử lý. Cũng phải quyết định điều gì xảy ra với **sticky sessions**, WebSocket và jobs chạy nền.

Một trình tự triển khai thường dùng:

~~~mermaid
sequenceDiagram
    participant Ops as Release controller
    participant LB as Load balancer
    participant A as Tomcat A
    participant B as Tomcat B
    participant C as Clients

    Ops->>A: Chuyển trạng thái readiness/draining
    A-->>LB: Readiness 503 hoặc LB API đổi state
    LB->>LB: Không chọn A cho traffic mới theo policy
    LB->>B: Định tuyến new requests
    Ops->>A: Chờ in-flight requests / sessions theo deadline
    Ops->>A: Dừng A có kiểm soát
    Ops->>A: Deploy artifact/config mới và start
    A-->>LB: Readiness 200 sau validation
    LB->>A: Tăng traffic vào A dần
    Ops->>Ops: Quan sát p99, errors, session loss
~~~

**Không có một lệnh duy nhất của Tomcat bảo đảm mọi thành phần graceful.** Cách drain tùy LB, framework và orchestration; `catalina.sh stop`/SIGTERM có lifecycle riêng, còn user requests đang dài/WebSocket có thể bị ngắt khi hết grace period.

### Mười bước triển khai được kiểm soát

1. Kiểm tra N-1 capacity: B và những node còn lại phải chịu được tải khi A ra khỏi pool.
2. Xác nhận B hiện healthy, cùng schema/data model tương thích với release mới.
3. Tắt việc **chọn A cho new sessions/requests** bằng LB drain/weight/health policy đã được thử. Với sticky clients, phải quyết định cho tiếp tục về A trong giai đoạn drain hay chuyển sang node khác; behavior khác nhau theo LB.
4. Đặt readiness của A là false trước stop, nhưng không giả định LB thấy thay đổi ngay — health check có interval và fall threshold.
5. Chờ request in-flight, async, streaming, cluster session sync và background jobs theo deadline.
6. Nếu WebSocket: phát tín hiệu reconnect/close có kiểm soát; yêu cầu client support retry và resubscribe.
7. Dừng A; deploy WAR/config/image từ artifact đã được phê duyệt.
8. Start A, kiểm tra bootstrap, Context/readiness, DB compatibility, JMX/GC và sample chức năng.
9. Đưa A trở lại pool rồi tăng weight/traffic từ từ; theo dõi 4xx/5xx, p99 và session loss.
10. Lặp với B, có rollback nếu canary A lỗi; không thay mọi node đồng thời.

### Bài toán sticky session lúc drain

Nếu session **chỉ trong heap A**, để tránh mất phiên bạn có thể phải:

- Chờ client logout/session expire trong maintenance window đủ dài, hoặc
- Chấp nhận re-login khi routing chuyển, hoặc
- Thực hiện chiến lược shared session/replication đã kiểm thử.

Không có phép màu để “drain xong trong 30 giây mà không mất phiên” với một ứng dụng lưu session local có TTL 30 phút và không hỗ trợ migrate. Nếu LB hỗ trợ trạng thái “không nhận session mới nhưng vẫn nhận sticky clients cũ”, cần hiểu thời gian session sống và timeout. Với mobile clients, user có thể quay lại sau hàng chục phút, không thể giữ node A mãi chỉ để tránh re-login.

## 17. Kubernetes và container orchestration

Trong Kubernetes, Deployment replicas tạo nhiều Pods chạy Tomcat; Service/Ingress/Gateway cung cấp routing. Tuy nhiên, **Kubernetes Service thông thường không đồng nghĩa một HTTP cookie-aware load balancer**.

| Thành phần | Hành vi cần hiểu |
|---|---|
| Deployment replicas | Số Tomcat Pods, rolling update strategy, resource requests/limits |
| Service (ClusterIP) | Phân phối ở mức connection/flow theo implementation |
| Service `sessionAffinity: ClientIP` | Affinity theo địa chỉ nguồn, **không đồng nghĩa browser HttpSession**; NAT/proxy có thể gom nhiều user |
| Ingress/Gateway | HTTP Host/path/TLS routing, có thể hỗ trợ cookie affinity tùy controller |
| ReadinessProbe | Loại pod chưa sẵn sàng khỏi Service endpoints sau khi phản ánh trạng thái |
| LivenessProbe | Có thể gây restart pod nếu báo fail; không nên dùng check DB dễ lỗi tạm |
| StartupProbe | Cho phép startup dài mà không bị liveness giết sớm |
| preStop / SIGTERM / terminationGracePeriodSeconds | Cửa sổ ứng dụng drain/stop |
| PodDisruptionBudget | Giảm nguy cơ voluntary disruptions làm mất quá nhiều replicas |

### Mẫu probe trong Deployment

Đoạn YAML **không phải một Deployment manifest hoàn chỉnh**:

~~~yaml
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: tomcat
          image: registry.example.test/shop/tomcat:release-2026-11-28
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /shop/internal/ready
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /shop/internal/live
              port: 8080
            periodSeconds: 15
            timeoutSeconds: 2
          startupProbe:
            httpGet:
              path: /shop/internal/live
              port: 8080
            periodSeconds: 5
            failureThreshold: 30
~~~

Phải tạo route `/shop/internal/live` và `/shop/internal/ready`; demo readiness Servlet trước đó **không** tự tạo liveness route. `registry.example.test` là image registry ví dụ; cần image thật từ pipeline tin cậy. Các ngưỡng 60 s/5 s/30 là ví dụ, không là best practice cố định.

### Lưu ý khi rolling pods

- Endpoint removal không nhất thiết tức thì ở mọi kube-proxy/Ingress. Có thời gian propagate; cần preStop/lifecycle và graceful shutdown đúng.
- Khi tất cả Pods dùng cùng DB/shared store, test sức chịu tải N-1 và giới hạn DB connections tổng.
- Pod-local disk và JVM HttpSession **không tồn tại vĩnh viễn** qua pod restart; nếu cần HA state phải thiết kế ngoài.
- Tomcat Tribes multicast discovery mặc định có thể không dùng được trên cloud CNI; static discovery và network policy phải được cấu hình chủ đích, hoặc dùng external state system.
- `Service.sessionAffinity: ClientIP` không bảo đảm session không mất sau node/pod replacement.
- HPA scale-out có độ trễ; một pod bị OOMKilled có thể khiến traffic dồn sang các pod còn lại trước khi replacement sẵn sàng.

## 18. Giám sát pool backend và Tomcat cluster

Một hệ thống nhiều node cần hai góc nhìn: **LB thấy backend thế nào** và **JVM/ứng dụng từng node thực sự đang ra sao**.

| Tầng | Những tín hiệu nên có | Câu hỏi |
|---|---|---|
| LB frontend | Requests/s, 4xx/5xx/502/503/504, p95/p99, connections | Người dùng có lỗi chung không? |
| LB backend | Health state, rise/fall, active/queued requests, retries, timeouts | Node nào bị loại/chậm, pool còn capacity? |
| Affinity | Cookie distribution, backend hit ratio, failover count | Có sticky skew hoặc session đảo node không? |
| Tomcat Connector | `currentThreadsBusy`, `maxThreads`, connections, request/error count | JVM quá tải ở request worker? |
| JVM | CPU, GC pauses, heap/Metaspace, threads, file descriptors | Có OOM/GC spike sau failover? |
| Application | Login/logout, sessions active/expired/rejected, HTTP route errors | User state và chức năng có đúng? |
| Session replication | Cluster members, replication bytes/latency/failures | Backup thực sự nhận session không? |
| Dependencies | DB pool, SQL latency, Redis/cache availability, broker backlog | Hai Tomcat có cùng lỗi từ upstream? |
| Rollout | WAR/image version, deploy ID, readiness transitions | Node mới/cũ có tương thích và healthy? |
| WebSocket | Open connections/node, disconnect/reconnect, replay backlog | Drain làm ảnh hưởng realtime clients? |

### Tại sao metric tổng cluster không đủ?

Giả sử 2 nodes cùng nhận tổng 800 RPS, bình quân 400 RPS/node. Nếu sticky cookie khiến 80% sessions dồn vào A, node A có thể quá tải trong khi B nhàn rỗi. Một dashboard tổng RPS/CPU che mất mất cân bằng này.

Luôn có drill-down theo `instance`/`backend`/`availability_zone` và annotation deploy. Đừng tạo labels theo `JSESSIONID`/user ID vì cardinality và rủi ro riêng tư; dùng phân phối buckets hoặc số lượng aggregated.

### JMX cho cluster là kênh nhạy cảm

Tomcat cluster/Manager có MBeans phục vụ quan sát. Nhưng remote JMX có khả năng điều khiển rộng; không bật JMX server với `authenticate=false`/`ssl=false` trên mạng production. Dùng exporter/monitoring agent được bảo vệ, chỉ đọc khi phù hợp, network isolation và policy tách quyền quản trị.

## 19. Các tình huống sự cố thường gặp

### A. User bị logout khi một node hỏng

~~~text
Trước sự cố:
  Browser --TOMCAT_ROUTE=a--> Tomcat A, HttpSession có login

Tomcat A chết:
  LB chuyển request --TOMCAT_ROUTE=a--> Tomcat B
  B không có session tương ứng → app xem như user chưa đăng nhập
~~~

Đây thường là **hành vi đúng với sticky + local StandardManager**, không phải lỗi phân phối load. Cần chọn rõ: chấp nhận re-login (RPO cho session > 0), dùng Tomcat replication hoặc shared session store. Nếu đã bật replication, kiểm tra `<distributable/>`, Serializable attributes, Manager, membership, network, session ID và thời điểm replica update. Đừng ép LB giữ request tới node đã down.

### B. Một node trả 200 ở health check nhưng mọi API trả 500

Health check chỉ gọi `GET /` hoặc một trang tĩnh, nên không thử được WAR/DB cần phục vụ. Cần:

1. Xác nhận status và response source từ LB và từ từng node.
2. So readiness route với business dependencies thiết yếu.
3. Kiểm tra Context deployment, DB pool, secret/config và logs.
4. Tùy policy, cho node unhealthy hoặc trả degraded response có giám sát.
5. Test probe bằng failure injection có kiểm soát trên staging.

Health check quá nặng cũng có thể khiến mọi node unhealthy khi một dependency tạm lỗi; phân biệt **dependency global outage** với **node-specific failure** để LB không tạo loop restart/health-flapping.

### C. Redirect loop HTTPS → HTTP → HTTPS

TLS terminate ở LB, backend nhìn `request.isSecure=false` và generate redirect không đúng scheme. Proxy lại redirect HTTP sang HTTPS → loop.

Xác minh:

- Các forwarded headers có được LB ghi đè chính xác không?
- `RemoteIpValve` trust đúng TCP peer IP của LB chưa?
- Servlet `getScheme()`, `isSecure()` và `getServerPort()` nhận đúng giá trị?
- `Host`/`X-Forwarded-Host` có đúng public hostname/port?
- Cookie `Secure`, authentication callbacks và application base URL có nhất quán?

Không “chữa” bằng việc tắt HTTPS redirect hoặc nới security cookies. Sửa trust chain và scheme/Host configuration trước.

### D. Một backend quá tải, backend kia nhàn

Nguyên nhân có thể gồm sticky session skew, một tenant nóng, connection pinning, long WebSockets, node mới chưa warm, LB weight sai hoặc node yếu.

Xem RPS/node, active sessions/node, request durations, GC, backend connections, queue depth và affinity cookie distribution. Nếu sticky sessions giữ phần lớn clients tại A, round-robin mới chỉ cân bằng **new sessions**, không tái cân bằng những sessions hiện có. Có thể cần chuyển sang shared state + route linh hoạt, điều chỉnh weights cho new sessions, tăng capacity hoặc phân vùng theo workload.

### E. Backend bình thường, LB vẫn trả 502/503/504

- **502**: LB không nhận valid response hoặc lỗi kết nối/protocol từ upstream.
- **503**: LB không có backend sẵn sàng/queue policy, hoặc chính application trả 503.
- **504**: Timeout chờ upstream theo LB; backend có thể vẫn xử lý.

Cần xác định status do LB tạo hay do Tomcat trả; xem proxy logs, backend state, request ID, connection resets, TLS handshake, Connector saturation, GC pauses và dependency latency.

Không quy mọi 503 thành “Tomcat down”; một app readiness endpoint chủ động 503 trong lúc drain là behavior mong đợi. Nhưng nếu LB đang loại mọi backend, users vẫn nhận lỗi — phải kiểm tra rollout/availability budget.

### F. Rollout thành công nhưng WebSocket/SSE clients mất kết nối

Khi node được drain/kill, WebSockets gắn vào node đó bị đóng; SSE cũng phụ thuộc response stream còn sống. Nếu client không reconnect hoặc không có broker/resume, người dùng thấy realtime updates ngừng dù HTTP APIs khỏe.

Kiểm tra `101 Switching Protocols` ở handshake, LB Upgrade forwarding, `timeout tunnel`/`proxy_read_timeout`, ping/pong, reconnect jitter và subscriptions. Đừng giả định session replication có thể lưu byte stream/socket đang mở.

### G. Sau khi scale node, job hoặc đơn hàng bị tạo đôi

Một scheduler chạy trong mỗi WAR có thể tạo job hai lần; LB retry POST sau timeout có thể gây duplicate order. Xác định xem duplicate phát sinh ở scheduler, broker consumer hay retry path. Cần idempotent business operations, shared coordination/locks/leases, transactional outbox hoặc consumer offset protocol phù hợp, thay vì dựa vào một Tomcat instance duy nhất xử lý mãi.

## 20. Bài thực hành: dựng hai Tomcat trên môi trường lab

Mục tiêu là chứng minh **routing và state behavior** bằng phép thử, không chỉ thấy hai JVM khởi động. Dùng các máy/VM/container trong mạng lab được phép.

### Chuẩn bị

| Thành phần | Mô tả ví dụ |
|---|---|
| Tomcat A | `10.20.0.11:8080`, env `NODE_ID=A` |
| Tomcat B | `10.20.0.12:8080`, env `NODE_ID=B` |
| Load balancer | `10.20.0.10:443`, domain `app.example.test` |
| WAR | `/shop` trên cả hai nodes, cùng version/hash |
| Readiness route | `/shop/internal/ready`, không tạo session |
| Node diagnostics route | `/shop/internal/whoami`, **chỉ bật trong lab/private network** |
| State test route | `/shop/test-session` để tăng counter trong HttpSession |

Ứng dụng lab có thể trả:

~~~json
{
  "node": "A",
  "session_counter": 3,
  "release": "shop-2026.11.28"
}
~~~

**Đây là format minh họa, không phải endpoint Tomcat cung cấp mặc định.** Tránh để node diagnostics, session details và bản build lộ trên Internet. Không trả nguyên `JSESSIONID` hoặc chi tiết secret vào JSON.

### Bước 1 — Xác minh từng backend trước

~~~bash
# Chạy từ lab network, kiểm tra đúng Host và Context.
curl -i -H 'Host: app.example.test' \
  http://10.20.0.11:8080/shop/internal/ready

curl -i -H 'Host: app.example.test' \
  http://10.20.0.12:8080/shop/internal/ready
~~~

Phải xác minh cả hai trả 200 và WAR version/hash đúng. Nếu một backend chưa ready, đừng đưa vào pool chỉ vì cổng TCP mở.

### Bước 2 — Xác minh HTTPS và cookie affinity

Trong lab đã có DNS/cert hợp lệ:

~~~bash
# Dùng tài khoản/URL staging; file cookie jar có thể chứa secret.
curl -i --cookie-jar /tmp/tomcat-lab-cookies.txt \
  https://app.example.test/shop/internal/whoami

curl -i --cookie /tmp/tomcat-lab-cookies.txt \
  https://app.example.test/shop/internal/whoami
~~~

Với HAProxy cookie affinity, các request lặp cùng cookie nên ưu tiên cùng backend **khi node healthy**. Dùng cookie jar riêng cho lab và xóa an toàn theo policy; không paste cookie/session token vào ticket hoặc log công khai. Khi không giữ cookie, nhiều requests có thể luân phiên A/B, nhưng thuật toán và connection reuse ảnh hưởng phân phối thực tế.

### Bước 3 — Kiểm tra local HttpSession

1. Đặt `StandardManager` local, không bật replication.
2. Gọi `/shop/test-session` nhiều lần với cookie jar, xác nhận counter 1 → 2 → 3.
3. Đưa node mang session ra khỏi LB trên môi trường lab.
4. Gọi tiếp bằng cookie cũ; LB chuyển sang node còn lại.
5. Quan sát session counter bắt đầu lại hoặc người dùng bị re-login theo app behavior.

Đây là bằng chứng **sticky không bảo đảm session availability**. Không chạy thao tác tắt backend trên production nếu chưa có change/incident window.

### Bước 4 — Kiểm tra replication hoặc shared store

Chỉ trong lab, bật cơ chế state sharing đã chọn và có test xác thực/serialization:

1. Tạo session mới, lưu vài attributes nhỏ có thể serialize.
2. Chờ/quan sát replication ack hoặc store write theo policy.
3. Tắt node sở hữu primary session có kiểm soát.
4. Gọi lại từ client cũ và xác minh counter/cart/login state còn đúng trong phạm vi RPO cam kết.
5. Thử hai requests concurrent sửa cùng attribute để phát hiện lost updates.
6. Lặp test trong giai đoạn mixed WAR versions của rolling deploy.

Không nhận “PASS” chỉ vì một lần login tồn tại sau failover. Thử session expiry, invalidation, large objects, concurrent changes, network packet loss và node restart.

### Bước 5 — Kiểm thử security/trust

- Gửi request có `X-Forwarded-For` giả rồi xác minh LB ghi đè, Tomcat chỉ tin proxy.
- Kiểm tra `https://` redirects, `Secure` cookies, Host validation và external URL generation.
- Thử kết nối trực tiếp cổng 8080 từ mạng client không tin cậy; phải bị firewall policy chặn.
- Kiểm tra /manager, /host-manager, JMX/AJP không xuất hiện qua public routes.
- Với TLS backend/mTLS, thử certificate invalid và xác minh connection bị từ chối.

## 21. Ma trận kiểm thử availability và failure injection

| Tình huống | Thao tác trên staging | Kỳ vọng và bằng chứng |
|---|---|---|
| Mọi node khỏe | Load test qua LB | RPS/latency đáp SLO, error rate thấp |
| A chết đột ngột | Kill một **pod/node lab** | LB loại A sau detection budget, B còn capacity |
| A draining | Chuyển readiness=false và drain | New traffic tránh A theo policy, in-flight có grace period |
| B mới startup | Giữ readiness=false tới khi init hoàn tất | LB không gửi traffic quá sớm |
| LB chết | Stop LB active lab hoặc failover test | Public VIP/DNS vẫn hoạt động theo HA design |
| DB down | Inject dependency failure | Có degraded/503 policy, không loop restart mọi node vô hạn |
| Session local + A chết | Sticky client cũ | Session loss được dự báo và UX xử lý |
| Session replicated + A chết | Đợi replica rồi failover | State còn đúng theo consistency/RPO test |
| Replication lag | Delay/drop cluster messages | Alert lag, xác định state loss window |
| 50% sticky skew | Load lệch session | Node không vượt capacity; có cảnh báo lệch |
| HTTP/2 nhiều streams | Multiplex concurrency | Pool/request metrics đúng, không chỉ count TCP |
| WebSocket đang mở | Drain/crash backend | Reconnect, re-auth, resume hoạt động |
| POST commit rồi connection drop | Inject failure đúng thời điểm | Không tạo duplicate nhờ idempotency |
| Mixed-version rollout | Một node old, một node new | DB/schema/session compatibility, khả năng rollback |
| Header spoofing | Gửi fake X-Forwarded-* từ Internet | IP/HTTPS trust không thể bị giả |
| TLS cert rotation | Thay cert staging | Không cắt traffic bất ngờ, backend validation vẫn đúng |
| High GC on A | Gây pause bằng workload lab | Health/latency phát hiện, không gây retry storm |
| HPA scale out/in | Tăng/giảm replicas | Readiness, drain, session policy và DB limit đáp ứng |

Các phép thử phải ghi: **thời gian phát hiện lỗi**, thời gian LB loại node, RTO theo request, tỷ lệ errors, p95/p99, dữ liệu session/transaction còn đúng, và thời gian phục hồi. Một kết quả “có HTTP 200 sau 30 giây” chưa đủ nếu có đơn hàng bị trùng hoặc người dùng bị logout hàng loạt.

## 22. Runbook vận hành khi một node hoặc pool bị lỗi

1. **Triage phạm vi:** chỉ node A, cả pool, LB hay dependency dùng chung? Kiểm tra LB backend state, RPS, 502/503/504 và app error rates.
2. **Xác nhận nguồn lỗi:** health path, TCP connectivity, Catalina/JULI, JVM/GC, Connector threads, DB pool, network/TLS.
3. **Bảo vệ người dùng:** LB drain node lỗi hoặc giảm traffic theo runbook, bảo đảm node còn lại có N-1 capacity; không ép retry POST không idempotent.
4. **Kiểm tra session impact:** sticky local có thể mất phiên; shared state/replication có còn hoạt động không? Không tuyên bố zero state loss nếu chưa test.
5. **Giới hạn blast radius:** nếu rollout gần đây, tạm dừng deploy trên các node còn lại, giữ ít nhất một node đã biết tốt.
6. **Thu thập bằng chứng:** request ID, LB routing logs, node IDs, release hash, JMX/heap/GC, proxy headers và replication/channel events.
7. **Khôi phục node sạch:** restart/redeploy từ artifact chuẩn, cấu hình đúng Realm/JNDI/Connector, health/readiness và TLS/network.
8. **Kiểm thử canary:** health, login/session, route status, REST, JSP, WebSocket và transaction idempotency tùy app.
9. **Đưa vào pool dần:** theo dõi p99, GC, threads, sessions, backend queue và error rate; tránh flood node mới chưa warm.
10. **Postmortem:** xác định detection/MTTR/RPO thật, vì sao alert phát hoặc không phát, cập nhật runbook và fault-injection tests.

### Khi mọi backend đều unhealthy

Đừng cố “sửa” bằng việc vô hiệu hóa health checks rồi gửi traffic tới mọi node nếu chưa biết nguyên nhân. Có thể health probe bị sai Host/path, tất cả node đang DB outage, một certificate vừa hết hạn hoặc cấu hình rollout đồng loạt lỗi. Cần xác minh trạng thái ứng dụng và dependency, có thể bật degraded response/maintenance page tại LB, bảo đảm hành động không che lấp một sự cố bảo mật hoặc làm lỗi dữ liệu.

## 23. Checklist production cho mô hình nhiều Tomcat

- [ ] Có ít nhất hai Tomcat instances trên failure domains phù hợp, không chỉ hai process cùng một host nếu yêu cầu chịu lỗi host.
- [ ] LB/public endpoint cũng có HA và certificate management.
- [ ] Xác định L4/L7 routing, thuật toán, weights, connection reuse và sticky policy.
- [ ] Tất cả node deploy cùng WAR version/hash theo giai đoạn rollout, có schema compatibility.
- [ ] Đã xác định owner cho HttpSession, cache, file upload, broker messages, schedulers và business transactions.
- [ ] Hiểu rõ sticky session **không tự replicate** state.
- [ ] Nếu dùng `jvmRoute`, route IDs duy nhất và LB hỗ trợ parse route suffix.
- [ ] Nếu dùng LB affinity cookie riêng, không nhầm nó với `JSESSIONID`.
- [ ] Có readiness độc lập với liveness, trả status đúng và không tạo session.
- [ ] Health path/Host/method/status được test từ chính LB, có rise/fall thích hợp.
- [ ] Có N-1 capacity budget dưới peak load và DB/Redis/backend headroom tương ứng.
- [ ] TLS/HTTPS scheme, forwarded headers, real client IP và Host validation đúng.
- [ ] Untrusted forwarded headers bị xóa/ghi đè tại edge; RemoteIpValve chỉ trust proxy được phép.
- [ ] Backend/JMX/Manager/AJP/Tribes ports không public.
- [ ] Cookies Secure/HttpOnly/SameSite theo auth flow và không log session ID.
- [ ] Session attributes serializable nếu dùng Tomcat replication, có test mutation/invalidation.
- [ ] Chọn DeltaManager, BackupManager hoặc shared store bằng đo RPO/latency/network, không theo thói quen.
- [ ] Cluster membership/network được bảo vệ và giám sát; không dùng multicast mặc định trên mạng không tin cậy.
- [ ] Session store/DB/cache/messaging có HA, timeout, retries/idempotency và credentials riêng.
- [ ] Không để background jobs chạy trùng ngoài ý muốn khi tăng replicas.
- [ ] WebSocket/SSE có reconnect/resubscribe; event quan trọng có replay/ACK nếu cần.
- [ ] LB retry rules được review theo HTTP method và trạng thái commit; POST quan trọng có idempotency.
- [ ] Rolling deploy có canary, readiness drain, in-flight grace period, session policy và rollback.
- [ ] Container/Kubernetes có startup/readiness/liveness probes và shutdown lifecycle phù hợp.
- [ ] Metrics có cả LB frontend/backend, mỗi Tomcat instance, cluster replication và dependencies.
- [ ] Alert khi backend healthy count xuống dưới ngưỡng, skew, timeout, queue, 5xx, session loss hoặc replication fail.
- [ ] Đã thử kill node, LB failover, DB outage, mixed versions, POST duplicate và WebSocket reconnect trên staging.
- [ ] Có runbook khôi phục, RTO/RPO đo được và người trực ca biết phải mở logs/metrics nào.

## Kết luận

Đặt nhiều Tomcat sau bộ cân bằng tải giúp tăng throughput và giảm rủi ro từ một instance hỏng, **nhưng không tự đem lại high availability cho toàn ứng dụng**. LB phải chọn backend theo health/readiness và capacity, proxy phải truyền thông tin HTTPS/client IP an toàn, các node phải chạy artifact/config tương thích và state phải được đặt ở tầng có thể sống qua failover.

Với ứng dụng stateful, hãy phân biệt **sticky sessions (định tuyến lại cùng node)**, **Tomcat replication (sao chép session)** và **external state store (trạng thái nằm ngoài node)**. Với HTTP requests phải chú ý retry/idempotency, với WebSocket cần reconnect/replay, còn rolling deploy cần readiness drain và chấp nhận một khoảng grace period thật. Cuối cùng, chỉ những phép thử failure injection đo được lỗi người dùng, RTO, RPO, p99 và correctness mới chứng minh mô hình thực sự đáng tin cậy.

## Tài liệu tham khảo

- [Apache Tomcat 11 — Clustering/Session Replication How-To](https://tomcat.apache.org/tomcat-11.0-doc/cluster-howto.html)
- [Apache Tomcat 11 — The Cluster object](https://tomcat.apache.org/tomcat-11.0-doc/config/cluster.html)
- [Apache Tomcat 11 — ClusterManager Component](https://tomcat.apache.org/tomcat-11.0-doc/config/cluster-manager.html)
- [Apache Tomcat 11 — The Engine Container: jvmRoute](https://tomcat.apache.org/tomcat-11.0-doc/config/engine.html)
- [Apache Tomcat 11 — Proxy Support How-To](https://tomcat.apache.org/tomcat-11.0-doc/proxy-howto.html)
- [Apache Tomcat 11 — Valve Configuration: RemoteIpValve và AccessLogValve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 11 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — Manager Component](https://tomcat.apache.org/tomcat-11.0-doc/config/manager.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 11 — WebSocket How-To](https://tomcat.apache.org/tomcat-11.0-doc/web-socket-howto.html)
- [HAProxy — Session Persistence](https://www.haproxy.com/documentation/haproxy-configuration-tutorials/proxying-essentials/session-persistence/)
- [HAProxy — Health Checks](https://www.haproxy.com/documentation/haproxy-configuration-tutorials/reliability/health-checks/)
- [NGINX — WebSocket Proxying](https://nginx.org/en/docs/http/websocket.html)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
