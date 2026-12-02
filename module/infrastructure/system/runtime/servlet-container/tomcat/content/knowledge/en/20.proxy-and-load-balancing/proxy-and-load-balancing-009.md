# Health check, loại instance lỗi và khôi phục lưu lượng

Khi một ứng dụng Java chạy trên nhiều **Apache Tomcat instances** phía sau reverse proxy hoặc load balancer, mục tiêu không chỉ là phân phối request đều nhau. Hệ thống còn phải phát hiện **instance không còn đủ khả năng phục vụ**, ngừng gửi request mới đến instance đó và đưa nó trở lại cụm một cách có kiểm soát sau khi phục hồi. Các thao tác này gọi chung là **health checking, outlier detection, traffic draining và recovery**.

Một cổng TCP mở không đồng nghĩa ứng dụng hoạt động. Tomcat có thể nhận kết nối nhưng một Context đang khởi động lỗi, connection pool cạn, thread pool bão hòa hoặc endpoint bắt buộc đã mất khả năng phục vụ. Ngược lại, một instance có thể đang xử lý tốt những request đã nhận nhưng **không nên tiếp nhận request mới** vì sắp được bảo trì. Vì vậy, health check cần trả lời chính xác câu hỏi: *đối tượng nào khỏe, khỏe theo tiêu chí gì và hệ thống sẽ làm gì khi trạng thái thay đổi?*

Bài thuộc chương **Proxy và cân bằng tải** trong module `RUNTIME_SERVLET_CONTAINER_TOMCAT` — tìm hiểu kiến trúc và vận hành Tomcat như servlet container cho ứng dụng web Java, từ Connector, vòng đời Servlet, triển khai WAR, session và JNDI đến TLS, logging, giám sát, hiệu năng và xử lý sự cố production.

Các ví dụ tập trung vào Tomcat độc lập triển khai `orders.war` sau HAProxy; khái niệm tương tự áp dụng cho Apache HTTP Server, NGINX, ingress controller hoặc service mesh, nhưng **cú pháp và hành vi health check của từng sản phẩm không giống nhau**. Các địa chỉ IP, tên host và ngưỡng bên dưới chỉ dành cho môi trường thực hành.

## 1. Bức tranh tổng thể

Giả sử hệ thống có ba Tomcat instances và một proxy:

~~~mermaid
flowchart LR
    C[Clients] --> LB[Load balancer / reverse proxy]
    LB -->|healthy| A[Tomcat A :8080]
    LB -->|healthy| B[Tomcat B :8080]
    LB -.->|unhealthy - removed| D[Tomcat C :8080]
    HC[Health checker] -->|GET /orders/internal/ready| A
    HC -->|GET /orders/internal/ready| B
    HC -->|GET /orders/internal/ready| D
~~~

Trong mô hình:

- **Tomcat** sở hữu Connector, Servlet, application Context, session và các tài nguyên phục vụ request.
- **Ứng dụng** sở hữu thông tin nghiệp vụ để biết mình đã sẵn sàng: migration, khởi tạo cache, credential, database, message broker...
- **Load balancer** quyết định gửi request mới tới backend nào, dùng kết quả health check và chính sách routing.
- **Monitoring/operations** quan sát số instance khả dụng, nguyên nhân lỗi, thời gian chuyển trạng thái và quá trình phục hồi.

Tomcat không tự tạo một cụm load-balanced chỉ vì triển khai cùng WAR lên nhiều JVM. Việc chọn upstream, health check, retry và traffic recovery thường thuộc thành phần cân bằng tải **bên ngoài**.

### 1.1. Những trạng thái cần phân biệt

| Trạng thái | Ý nghĩa | Cách xử lý traffic |
|---|---|---|
| **STARTING** | Tomcat/process đã chạy nhưng ứng dụng đang khởi tạo | Chưa nhận request nghiệp vụ |
| **READY / HEALTHY** | Đạt điều kiện để nhận request mới | Có thể đưa vào pool |
| **DEGRADED** | Phục vụ được một phần, latency hoặc dependency bất thường | Giảm tải hoặc loại có điều kiện tùy policy |
| **UNREADY / UNHEALTHY** | Không đạt điều kiện tiếp nhận request | Loại khỏi lựa chọn request mới |
| **DRAINING** | Chủ động ngừng nhận traffic mới nhưng còn request đang chạy | Cho request cũ hoàn tất, hạn chế/tắt routing mới |
| **MAINTENANCE / DISABLED** | Được đưa ra khỏi pool bằng thao tác quản trị | Không tự tái nhập cho tới khi được cho phép |
| **RECOVERING** | Backend bắt đầu qua probe nhưng còn cần warm-up | Đưa vào dần theo chính sách |

Các nhãn này là **mô hình vận hành tổng quát**. HAProxy, Apache HTTP Server, Kubernetes hay các cloud load balancer có tên trạng thái và semantics riêng. Đừng coi các nhãn trên là một enum chuẩn của Tomcat.

## 2. Health check không phải một phép ping duy nhất

Khi nói một instance "khỏe", cần xác định kiểm tra ở tầng nào:

| Kiểu kiểm tra | Ví dụ | Chứng minh được | Không chứng minh được |
|---|---|---|---|
| Process check | JVM process còn sống | Process chưa chết | WAR đã deploy hoặc request chạy tốt |
| TCP check | Mở socket tới `:8080` | Connector/listener có thể chấp nhận TCP | Servlet trả đúng response |
| TLS check | Handshake với HTTPS Connector | TLS stack và certificate/handshake hoạt động | URL ứng dụng sẵn sàng |
| HTTP check | `GET /orders/internal/ready` nhận `200` | Route và logic health trả kết quả mong đợi | Mọi tính năng nghiệp vụ đều hoạt động |
| Synthetic transaction | Đọc dữ liệu test hoặc thực hiện giao dịch giả được kiểm soát | Một business flow quan trọng đang chạy | Tất cả dependency/tài nguyên đều khỏe |
| Passive health | Thống kê timeout, 502/503/504 từ traffic thật | Tình trạng thực tế với request người dùng | Nguồn lỗi chính xác khi chưa phân loại |

Health check nên đủ đại diện nhưng **nhẹ, nhanh và an toàn khi lặp lại liên tục**. Một probe dùng chính request nghiệp vụ có side effect, ghi dữ liệu production hoặc cần thao tác thanh toán là lựa chọn nguy hiểm nếu được gọi mỗi vài giây.

### 2.1. Active health check

**Active check** là proxy/controller chủ động gửi probe định kỳ đến từng backend, kể cả khi hiện không có người dùng gửi request. Ví dụ:

~~~http
GET /orders/internal/ready HTTP/1.1
Host: orders.internal.test
Connection: close
~~~

Ứng dụng trả:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=UTF-8
Cache-Control: no-store

READY
~~~

Khi không sẵn sàng:

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store

NOT_READY
~~~

HTTP status **quan trọng hơn** chữ trong body đối với cấu hình health check chỉ kỳ vọng `200`. Hãy nhất quán: một endpoint không nên trả `200` kèm `{"status":"DOWN"}` trừ khi load balancer được cấu hình **thực sự đọc body** và hiểu schema ấy.

### 2.2. Passive health check

**Passive check** dựa vào request thật: kết nối thất bại, upstream timeout, reset hoặc một số response code đã được quy định. Nó phát hiện những lỗi mà active probe đơn giản có thể không thấy, nhưng chỉ có dữ liệu khi có traffic.

Hành vi phụ thuộc sản phẩm và phiên bản:

- HAProxy hỗ trợ các cơ chế phân tích lỗi từ traffic và điều khiển trạng thái theo cấu hình.
- NGINX Open Source thông thường có cơ chế passive upstream failure như `max_fails`/`fail_timeout`; active HTTP health check là tính năng tùy sản phẩm/edition hoặc module.
- Apache HTTP Server có `mod_proxy_balancer` và, trong các bản cấu hình thích hợp, `mod_proxy_hcheck` để thực hiện active checks.

Không sao chép tham số `fall/rise` của HAProxy vào NGINX và kỳ vọng ý nghĩa giống nhau. Đọc tài liệu của đúng proxy và biết loại lỗi nào được coi là backend failure.

### 2.3. Cần kết hợp active và passive không?

Nhiều hệ thống kết hợp cả hai: active readiness nhanh chóng xác định instance có thể nhận traffic; passive error/latency giúp phát hiện sự cố chỉ xảy ra ở request thật. Nhưng nếu passive policy coi **mọi HTTP 500** là hỏng cả JVM, một lỗi nghiệp vụ ở một route có thể khiến nhiều backend bị loại đồng loạt.

Do đó, cần phân loại:

- Lỗi **instance-wide** (connection refused, Connector treo, pool cạn, JVM mất phản hồi).
- Lỗi **route-specific** (một Servlet bug hoặc dữ liệu đầu vào không hợp lệ).
- Lỗi **shared dependency** (database chung chậm) có thể ảnh hưởng tất cả instances.

Một bộ lọc thô không nên tự biến mọi application error thành một quyết định loại backend.

## 3. Liveness, readiness và startup: ba câu hỏi khác nhau

Trong orchestration như Kubernetes, các thuật ngữ **liveness**, **readiness** và **startup** thường có semantics riêng. Với Tomcat phía sau load balancer thuần, bạn có thể triển khai các endpoint tương ứng, nhưng **proxy không tự hiểu tên endpoint**; nó chỉ làm theo cấu hình.

### 3.1. Liveness: tiến trình còn có khả năng tự phục vụ?

**Liveness** trả lời: "Instance có đang ở trạng thái mà việc restart có thể là biện pháp hợp lý khi không còn phản hồi?"

Một liveness endpoint nên nhẹ, không truy vấn nhiều dependency bên ngoài. Nếu cứ database tạm gián đoạn là liveness thất bại và orchestrator restart mọi Tomcat, hệ thống có thể tạo **restart storm**, làm tình trạng tồi hơn.

~~~text
/orders/internal/live
  200  -> application process đang phản hồi
  503  -> health mechanism xác định trạng thái lỗi nghiêm trọng
~~~

Không được suy ra rằng `200` của liveness chứng minh WAR đã khởi tạo mọi dependency và có thể tiếp nhận request mới.

### 3.2. Readiness: có nên nhận request mới?

**Readiness** trả lời: "Instance có thể phục vụ loại traffic đang được cân bằng tải không?"

Tín hiệu readiness thường phụ thuộc:

- Context và Servlet/filter chain đã khởi tạo đủ.
- Cấu hình/secrets bắt buộc đã nạp thành công.
- Connection pools, cache khởi tạo, dữ liệu tham chiếu thiết yếu sẵn sàng.
- Ứng dụng không đang drain hoặc chủ động bảo trì.
- Dependency thật sự bắt buộc cho chức năng mà pool này phục vụ không bị lỗi.

~~~text
/orders/internal/ready
  200  -> eligible for routing
  503  -> do not route new business traffic
~~~

Không dùng readiness để kiểm tra **mọi** downstream service nếu chúng có thể degrade độc lập và một phần ứng dụng vẫn phục vụ được. Với ứng dụng nhiều loại request, có thể cần tách backend pools hoặc kiểm tra theo capability rõ ràng.

### 3.3. Startup: khi nào nên bắt đầu đánh giá liveness/readiness?

Một WAR có thể cần migration, warm cache hoặc kết nối khởi tạo lâu. Startup check/initial delay ngăn việc system controller coi quá trình khởi động bình thường thành lỗi chết JVM.

Phân biệt:

- **Startup check** cho biết ứng dụng đã qua giai đoạn khởi động.
- **Readiness** cho biết đã đủ điều kiện nhận traffic, kể cả sau startup.
- **Liveness** nhằm phát hiện trạng thái không thể tiến triển hoặc cần phục hồi bằng restart.

Với Kubernetes, startup probe thành công có thể mở đường cho liveness/readiness hoạt động theo cấu hình. Với HAProxy, thường không có một khái niệm "startupProbe" độc lập giống Kubernetes, nhưng bạn có thể sử dụng readiness endpoint, initial delays/warm-up và ngưỡng rise/fall.

### 3.4. Ma trận phản hồi nên thiết kế

| Tình huống | Liveness | Readiness | Hành động gợi ý |
|---|---|---|---|
| Tomcat process mới chạy, app đang warm-up | Pass nếu handler đã sẵn | Fail | Chưa route request |
| Application chạy bình thường | Pass | Pass | Phục vụ |
| Chủ động deploy/drain | Pass | Fail | Ngừng request mới, chờ in-flight |
| Database bắt buộc gián đoạn tạm thời | Thường pass | Fail hoặc degrade theo capability | Không restart hàng loạt |
| Một optional cache/CDN lỗi | Pass | Thường pass nếu có fallback | Ghi nhận degraded, không loại vô cớ |
| Deadlock hoặc event loop/worker bị treo | Fail/timeout nếu probe bị ảnh hưởng | Fail/timeout | Điều tra và có thể restart |
| JVM chết hoặc Connector không lắng nghe | Không kết nối được | Không kết nối được | Loại khỏi LB, phục hồi process |

Một probe được xử lý bởi **cùng Connector và worker pool** như traffic thật có thể phát hiện tình trạng bão hòa tốt hơn một probe hoàn toàn tách biệt; nhưng nếu health check bị ngăn bởi rate limiting hoặc authentication không phù hợp, nó có thể tạo false negative.

## 4. Thiết kế endpoint readiness cho ứng dụng Tomcat

Endpoint phải có hợp đồng rõ, idempotent, thời gian phản hồi ngắn và không tiết lộ nội tình. Với WAR ở Context `/orders`:

~~~text
GET /orders/internal/live
GET /orders/internal/ready
~~~

Không gọi path `/internal/ready` khi gửi trực tiếp tới Connector nếu Context path là `/orders`, trừ khi ứng dụng được deploy dưới root. Health check cần đi tới **đúng Context, đúng Host, đúng port**.

### 4.1. Mẫu Servlet tối giản

Ví dụ sau dùng Jakarta Servlet (Tomcat thuộc thế hệ Jakarta); không phụ thuộc framework. Trạng thái readiness được giữ trong process; sau mỗi redeploy classloader mới sẽ tạo gate mới ở trạng thái false.

~~~java
package com.example.orders.health;

import java.util.concurrent.atomic.AtomicBoolean;

public final class ReadinessGate {
    private static final AtomicBoolean READY = new AtomicBoolean(false);

    private ReadinessGate() {}

    public static boolean isReady() {
        return READY.get();
    }

    public static void markReady() {
        READY.set(true);
    }

    public static void markUnready() {
        READY.set(false);
    }
}
~~~

Servlet trả 200/503:

~~~java
package com.example.orders.health;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet(urlPatterns = {"/internal/live", "/internal/ready"})
public class HealthServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest req, HttpServletResponse resp)
            throws IOException {
        boolean readinessCheck =
                "/internal/ready".equals(req.getServletPath());
        boolean ok = !readinessCheck || ReadinessGate.isReady();

        resp.setHeader("Cache-Control", "no-store");
        resp.setContentType("text/plain; charset=UTF-8");
        resp.setStatus(ok ? HttpServletResponse.SC_OK
                          : HttpServletResponse.SC_SERVICE_UNAVAILABLE);
        resp.getWriter().println(
                ok ? (readinessCheck ? "READY" : "LIVE") : "NOT_READY");
    }
}
~~~

**Phần tích hợp còn bắt buộc:** code khởi động ứng dụng phải gọi `ReadinessGate.markReady()` **sau khi** các thành phần thiết yếu hoàn tất khởi tạo; quy trình drain gọi `markUnready()` **trước khi** dừng nhận traffic. Nếu không gọi `markReady()`, readiness luôn trả 503, đúng với cách thiết kế gate fail-closed của ví dụ.

Không coi servlet này là triển khai health production hoàn chỉnh: nó chỉ minh họa giao thức và state gate. Cần bổ sung lifecycle hooks, dependency checks có giới hạn thời gian, metrics và tests theo kiến trúc ứng dụng. Servlet cũng chỉ gọi đúng khi Context đã được Tomcat deploy thành công.

### 4.2. Khi nào nên kiểm tra database?

Có hai cách:

**Kiểm tra đồng bộ trên mỗi probe:** gọi một truy vấn nhẹ rồi trả health result. Dễ hiểu nhưng mỗi health checker/instance liên tục gây tải thêm cho database; nếu database chậm, probe có thể kéo dài và tạo cascade.

**Kiểm tra bất đồng bộ rồi cache trạng thái:** một health monitor chạy định kỳ có timeout, cập nhật trạng thái/expiry; readiness handler đọc trạng thái gần nhất. Cách này giới hạn tải và latency endpoint, nhưng phải có giới hạn độ cũ và trả "unready" nếu không thể chứng minh health trong thời gian cho phép.

Ví dụ tiêu chí:

~~~text
ready = applicationInitialized
        AND NOT draining
        AND criticalDatabaseUsable
        AND criticalConfigLoaded
~~~

Không đưa health probe vào logic thanh toán, tạo đơn hàng mới hay gửi message có side effect. Kiểm tra dependency nên là thao tác **read-only, bounded, có timeout và có quyền tối thiểu**.

### 4.3. Tránh false positive và false negative

**False positive:** endpoint trả 200 dù request thực tế thất bại, ví dụ chỉ kiểm tra Servlet được gọi nhưng pool database đã cạn.

**False negative:** endpoint trả 503 vì một tùy chọn không quan trọng bị lỗi hoặc vì probe bị security filter chặn 401, dù ứng dụng vẫn phục vụ tốt.

Endpoint tốt phải diễn giải đúng **khả năng phục vụ của pool**. Nếu cùng Tomcat phục vụ orders và reports với dependency khác nhau, một endpoint chung có thể không mô tả đầy đủ; cân nhắc tách traffic route/pool hoặc health theo chức năng quan trọng.

### 4.4. Bảo vệ health endpoint

Health URL phải được load balancer gọi được mà không gây vòng login/redirect, nhưng không vì thế phải public ra Internet.

- Chỉ cho phép từ proxy/health checker subnet hoặc qua kênh mTLS/mesh tin cậy.
- Không in stack trace, JDBC URL, secret, tên user hay danh sách host nội bộ.
- Dùng response nhỏ, ổn định; đừng trả JSON lớn với toàn bộ dependency tree.
- Không để CDN/cache proxy giữ kết quả health cũ; dùng `Cache-Control: no-store`.
- Không dùng cùng endpoint lộ nhiều chi tiết như actuator diagnostics mà không có kiểm soát truy cập.

Khi backend yêu cầu HTTP Host header để map đúng Tomcat Host, health checker phải gửi Host đúng. Nếu HTTPS backend, SNI và certificate verification cần khớp backend hostname.

## 5. Những lý do một instance bị đánh dấu unhealthy

Không phải mọi lỗi đều xảy ra ở tầng Java application:

| Nhóm lỗi | Ví dụ | Kiểm tra tương ứng |
|---|---|---|
| Process/JVM | JVM exit, OOM, stop service | OS supervisor, container status |
| Connector | Port không listen, accept queue đầy, TLS handshake thất bại | TCP/TLS probe, Connector logs |
| Deployment | WAR fail, Context `/orders` không có | HTTP check đúng Context, Catalina logs |
| Worker concurrency | `maxThreads`/Executor bão hòa, request xếp hàng | Active threads, p95/p99 latency |
| Dependency | Connection pool cạn, DB/messaging không sẵn sàng | Bounded readiness dependency checks |
| Proxy config | Sai path, Host, scheme, upstream address | Manual direct probe và proxy logs |
| Resource pressure | Heap, GC pause, CPU, disk I/O | JVM metrics, system metrics |
| Draining | Instance chủ động trả 503 readiness | Deployment/orchestration state |
| Security mismatch | Health URL bị 401/403 hoặc redirect login | Auth/filter/Valve/allowlist |
| Routing/network | DNS, firewall, NAT, packet loss | Network telemetry và layer-4 checks |

Khi backend bị loại, cần xác định **lý do do ứng dụng tự báo unready hay do checker không kết nối được**. Hai nhóm có phương án xử lý khác nhau.

## 6. Ví dụ HAProxy: active HTTP readiness check

HAProxy là một load balancer có thể kiểm tra HTTP endpoint của từng upstream rồi đánh dấu server `UP` hoặc `DOWN`. Ví dụ fragment backend (HAProxy phiên bản hỗ trợ cú pháp `http-check send` và `http-check expect`):

~~~haproxy
backend orders_tomcat
    mode http
    balance roundrobin

    option httpchk
    http-check send meth GET uri /orders/internal/ready ver HTTP/1.1 hdr Host orders.internal.test
    http-check expect status 200

    default-server inter 3s fall 3 rise 2

    server tomcat-a 10.20.0.11:8080 check
    server tomcat-b 10.20.0.12:8080 check
    server tomcat-c 10.20.0.13:8080 check
~~~

Các IP thuộc mạng lab, không phải topology production thực tế. Đây là **phần cấu hình backend**; frontend bind, TLS termination, logging, security và timeouts cần được định nghĩa bởi cấu hình HAProxy đầy đủ. Đường dẫn `/orders/internal/ready` giả định WAR có Context path `/orders`. Nếu WAR được triển khai thành `ROOT.war`, path thực tế cần thay đổi.

Giải thích:

| Cấu hình | Ý nghĩa |
|---|---|
| `mode http` | HAProxy xử lý HTTP semantics cho traffic backend |
| `balance roundrobin` | Phân phối đều theo lịch khi tất cả server đủ điều kiện |
| `option httpchk` | Bật active HTTP check |
| `http-check send ...` | Gửi GET với URL và Host được chỉ định |
| `http-check expect status 200` | Chỉ coi HTTP 200 là kết quả phù hợp |
| `inter 3s` | Khoảng kiểm tra thông thường giữa các probes |
| `fall 3` | Cần các kết quả fail liên tiếp theo cơ chế health check trước khi đánh DOWN |
| `rise 2` | Cần các kết quả pass liên tiếp trước khi đánh UP |
| `server ... check` | Đăng ký backend server và bật check trên server đó |

Không nên suy ra ngưỡng này là cấu hình tối ưu mặc định. Phải cân đối **thời gian phát hiện** với chi phí false positive, đặc biệt trong môi trường GC pause, mạng không ổn định hoặc database có độ trễ biến thiên. Một checker có timeout ngắn hơn latency bình thường của endpoint sẽ gây flapping.

### 6.1. Điều gì xảy ra khi tomcat-b bị lỗi?

~~~mermaid
sequenceDiagram
    participant LB as HAProxy
    participant B as Tomcat B
    participant A as Tomcat A/C
    LB->>B: GET /orders/internal/ready
    B-->>LB: 503 NOT_READY
    LB->>B: Repeat health probes
    B-->>LB: Repeated failures
    LB->>LB: Mark B DOWN after configured threshold
    LB->>A: Route new requests to eligible nodes
    Note over LB,B: B remains configured; checks continue
    LB->>B: Periodic readiness probe
    B-->>LB: 200 READY
    LB->>B: Confirm enough successive passes
    LB->>LB: Mark B UP / eligible again
~~~

Sau khi B bị đánh DOWN, load balancer **thường ngừng chọn B cho request mới**, nhưng **không có nghĩa mọi kết nối đang hoạt động bị cắt ngay**. Chính sách close connection, retry và xử lý in-flight phụ thuộc phần mềm/proxy configuration và cách backend bị down (health check, manual maintenance hay process failure).

### 6.2. Health checker phải gọi được đúng backend

Để xác nhận việc cấu hình:

~~~bash
curl --fail-with-body --silent --show-error \
  -H "Host: orders.internal.test" \
  http://10.20.0.11:8080/orders/internal/ready
~~~

Tùy phiên bản curl, cờ `--fail-with-body` có thể không có; dùng `curl -i` hoặc `--fail` theo khả năng công cụ. Nếu Tomcat nằm sau một HTTPS connector backend, phải thay scheme, cấu hình SNI/certificate và health check transport đúng. **Không dùng HTTP check trên cổng TLS rồi kết luận Tomcat chết khi handshake thất bại.**

### 6.3. Không đi health check qua chính load balancer

Một lỗi thiết kế:

~~~text
HAProxy health check for tomcat-b
  -> GET https://public.example.test/orders/internal/ready
  -> public LB
  -> healthy tomcat-a
  -> 200
~~~

Checker sẽ nhận tín hiệu 200 từ **A** nhưng lại dùng nó để đánh giá **B**; B bị hỏng vẫn có thể được coi là khỏe. Active probe nên kết nối **trực tiếp tới backend được kiểm tra** hoặc qua một kênh xác thực mà vẫn xác định đích tới đúng backend đó.

### 6.4. Health checks và proxy timeouts

Phải có timeout cho **connect** và **response**. Nếu health endpoint chậm, checker cần quyết định thời gian chờ hợp lý. Ví dụ tách bạch:

- Thời gian connect tới backend.
- Thời gian tối đa chờ phản hồi check.
- Chu kỳ giữa các check.
- Số lần fail/pass trước khi chuyển trạng thái.

Chỉ tăng timeout để che một endpoint bị block bởi database là không đủ: hãy xác định thread pool, dependency và đường gọi thực sự của health code.

## 7. Các proxy khác: hành vi không đồng nhất

### 7.1. NGINX upstream và passive failure

Với NGINX Open Source thông dụng, upstream có thể dùng `max_fails` và `fail_timeout` cho **passive** failures:

~~~nginx
upstream orders_backend {
    server 10.20.0.11:8080 max_fails=3 fail_timeout=10s;
    server 10.20.0.12:8080 max_fails=3 fail_timeout=10s;
    server 10.20.0.13:8080 max_fails=3 fail_timeout=10s;
}

server {
    listen 8088;
    server_name orders.internal.test;

    location /orders/ {
        proxy_pass http://orders_backend;
        proxy_set_header Host $host;
    }
}
~~~

Snippet trên minh họa hành vi upstream; cổng `8088` là lab và **không thay thế** cấu hình public HTTPS, firewall, forwarded headers và các timeout cần thiết. Các directive `max_fails`/`fail_timeout` không tự tạo request định kỳ `GET /internal/ready`. Nếu cần active check với NGINX, phải xác minh tính năng, edition hoặc module/controller hỗ trợ của môi trường.

**Lưu ý riêng:** upstream chỉ có một server có thể có các trường hợp đặc biệt đối với failed-server marking; không nên suy mặc định của một cluster nhiều node sang cấu hình chỉ một node.

### 7.2. Apache HTTP Server làm reverse proxy

Apache HTTP Server có thể kết hợp `mod_proxy`, `mod_proxy_http`, `mod_proxy_balancer` và một số load balancing method. Ví dụ backend pool cơ bản:

~~~apache
<Proxy "balancer://orders-cluster">
    BalancerMember "http://10.20.0.11:8080" route=tomcat-a
    BalancerMember "http://10.20.0.12:8080" route=tomcat-b
    BalancerMember "http://10.20.0.13:8080" route=tomcat-c
    ProxySet lbmethod=byrequests
</Proxy>

ProxyPass "/orders/" "balancer://orders-cluster/orders/"
ProxyPassReverse "/orders/" "balancer://orders-cluster/orders/"
~~~

Các `route` minh họa khả năng định danh worker; chúng **không tự bật sticky sessions**. Khi cần sticky, phải cấu hình proxy/balancer và session route tương ứng trong Tomcat (`jvmRoute` hoặc chính sách khác), tránh chỉ đặt tên route mà cho rằng request cùng user sẽ giữ nguyên node.

**Active health check** ở Apache HTTP Server cần xem `mod_proxy_hcheck`, `hcmethod`/`hcuri`/`hcinterval` và version tương ứng; một `BalancerMember` trần như trên **không đủ** để bảo đảm chủ động gọi HTTP readiness. Nếu dùng `mod_jk` thay vì HTTP proxy, trạng thái worker, ping, recovery và stickiness có semantics riêng của mod_jk.

### 7.3. Cloud LB, ingress và service mesh

Trong cloud hoặc Kubernetes, một service có thể bị loại khỏi pool dựa trên:

- Health check của external load balancer.
- Kubernetes Endpoint/EndpointSlice readiness.
- Ingress controller configuration.
- Service mesh outlier detection, retries hoặc active checks.

Phân biệt **ai thực sự ra quyết định**. Pod readiness fail không đồng nghĩa ngay tức khắc mọi cloud load balancer đã xóa target, vì state có thể cần thời gian đồng bộ. Ngược lại, cloud LB có thể tự đánh target unhealthy dù Pod readiness vẫn báo pass.

## 8. Chống flapping bằng thresholds và hysteresis

Nếu instance thay đổi nhanh giữa UP và DOWN, traffic có thể dao động và gây cascading failure. Hiện tượng đó gọi là **flapping**.

~~~mermaid
flowchart LR
    U[UP] -->|consecutive failures reach fall threshold| D[DOWN]
    D -->|consecutive successes reach rise threshold| U
    U -.->|one transient failure| U
    D -.->|one transient success| D
~~~

Hai ngưỡng **fall** và **rise** tạo hysteresis: không chuyển trạng thái ngay khi gặp một probe thất bại hoặc thành công ngắn ngủi.

### 8.1. Chọn ngưỡng theo thực tế

Các yếu tố phải cân đối:

- Health endpoint p95/p99 latency và GC pause.
- Network jitter, DNS/load balancer hop và TLS handshake overhead.
- Thời gian tối đa chấp nhận tiếp tục gửi traffic tới instance lỗi.
- Thời gian warm-up application/database pool sau restart.
- Số nodes trong pool và tỷ lệ dự phòng capacity.
- Mức độ rủi ro khi tái nhập backend chưa ổn định.

Ngưỡng quá nhạy khiến instance khỏe bị loại do transient failure. Ngưỡng quá chậm khiến proxy tiếp tục gửi request tới instance hỏng lâu hơn. **Không dùng một ngưỡng chung** cho tất cả dịch vụ có đặc tính response khác nhau mà không đo.

### 8.2. Health threshold không thay thế alert threshold

LB có thể quyết định routing sau vài lỗi, còn monitoring có thể alert theo tỷ lệ instance unhealthy trong một khoảng thời gian. Cần thiết kế cả hai:

| Chính sách | Câu hỏi | Hành động |
|---|---|---|
| Health threshold | Có nên route request mới tới instance này? | UP/DOWN |
| Alert threshold | Cụm đang có rủi ro cần người xử lý không? | Gửi cảnh báo |
| Autoscaling threshold | Có cần tăng/giảm capacity không? | Scale out/in |
| Incident threshold | Hệ thống có mất SLO hoặc tính sẵn sàng không? | Kích hoạt runbook |

Nếu ba node đều mất readiness do cùng một database down, tự scale thêm nhiều Tomcat nodes có thể **tăng tải** lên database chứ không giải quyết lỗi.

### 8.3. Slow start khi trở lại pool

Một node mới qua `rise` có thể chưa có cache nóng, JIT warm-up hoặc đầy đủ connection pool. Nếu LB đưa nó vào nhận phần traffic ngang bằng node đã chạy lâu, node có thể tái quá tải rồi lại DOWN.

Khi proxy hỗ trợ **slow start/weight ramp-up**, có thể bắt đầu bằng tỷ trọng thấp rồi tăng dần sau khi ổn định. HAProxy có cơ chế `slowstart` trên server ở các phiên bản hỗ trợ; cần kiểm tra phiên bản và loại load balancing algorithm. Điều này khác với ngưỡng `rise`: *rise* xác nhận trở lại trạng thái đủ điều kiện, còn *slow start* giảm tải trong giai đoạn vừa tái nhập.

Nếu dùng weighted routing, đặt trọng số phù hợp capacity từng Tomcat instance; không bắt buộc mọi JVM có cùng heap/CPU đều nhận được cùng số request nếu workload và session distribution khác nhau.

## 9. Graceful draining trước bảo trì hoặc rolling deployment

**Loại instance vì lỗi** và **chủ động drain để bảo trì** là hai sự kiện khác nhau. Khi instance gặp lỗi cứng, LB cần dừng gửi traffic nhanh. Khi chuẩn bị deploy, nên cho request hiện tại hoàn tất:

~~~mermaid
sequenceDiagram
    participant OP as Operator / deploy controller
    participant LB as Load balancer
    participant T as Tomcat B
    OP->>T: Signal planned drain / readiness=false
    OP->>LB: Mark B draining or disabled for new traffic
    LB->>T: Health check sees NOT_READY
    T-->>LB: HTTP 503
    LB->>LB: Stop selecting B for new requests
    Note over T: Existing requests may still execute
    OP->>OP: Wait for active requests/connections to drain
    OP->>T: Graceful stop / deploy WAR / restart
    T-->>OP: Startup complete, dependencies initialized
    OP->>T: readiness=true after checks
    LB->>T: Consecutive successful health probes
    LB->>LB: Return B to pool, optionally slow start
~~~

Thứ tự chính xác phụ thuộc proxy, automation và cách service shutdown. Nếu có HAProxy runtime API hoặc orchestrator điều khiển trạng thái trực tiếp, có thể drain ở LB **trước** hoặc đồng thời đánh readiness false. Điểm bắt buộc là **đừng bắt đầu stop process khi nó vẫn đang nhận request mới mà không có kế hoạch xử lý**.

### 9.1. Drain không nhất thiết đóng các connection cũ

Với HTTP/1.1 keep-alive, HTTP/2 multiplexing, long polling, streaming hoặc WebSocket, một kết nối có thể sống lâu. Thậm chí sau khi instance bị loại khỏi lựa chọn request mới, client vẫn có thể dùng connection đang tồn tại nếu proxy/backend policy cho phép.

Do đó cần chính sách:

- Ngừng tạo request/stream mới tới backend draining theo khả năng proxy.
- Đợi các request đang xử lý hoàn tất trong một **drain timeout** hữu hạn.
- Nếu còn WebSocket/streaming lâu, quyết định cơ chế thông báo/reconnect.
- Sau deadline, đóng hoặc chuyển kết nối theo policy, không giữ mãi một instance.

Không gọi `kill -9` hay tắt JVM đột ngột như đường đi mặc định của rolling deployment.

### 9.2. Tomcat graceful shutdown và application lifecycle

Tomcat có lifecycle của Connector, Context, Servlet và các thread/resource được quản lý. Ứng dụng phải dừng nhận công việc mới ở các queue/workers do nó tạo, cho công việc đang làm thời gian hoàn tất và giải phóng resource. Với embedded Tomcat/Spring Boot, có cấu hình graceful shutdown của framework nếu phiên bản hỗ trợ.

Không suy rằng chỉ bật một cờ `server.shutdown=graceful` ở Spring Boot thì external Tomcat nhận được signal từ framework này. Với WAR trên Tomcat độc lập, quá trình dừng/redeploy do **container và deployment controller** kiểm soát, cần tích hợp readiness và drain với thành phần bên ngoài.

### 9.3. Quy trình bảo trì từng node

1. Kiểm tra cụm còn đủ số nodes/capacity khi một node bị rút.
2. Chọn một node để drain, ghi deployment identifier.
3. Rút node khỏi target selection hoặc chuyển readiness false.
4. Quan sát số active requests, open connections và in-flight sessions.
5. Chờ drain deadline; xử lý request dài theo runbook.
6. Dừng/redeploy/restart node theo quy trình.
7. Kiểm tra startup, WAR version, readiness và smoke tests.
8. Đưa node trở lại pool với rise threshold và slow start nếu cần.
9. Chỉ sau khi node ổn định mới chuyển sang node kế tiếp.

Nếu cụm có hai node và một node đang lỗi, không nên rút node còn lại để deploy mà không có kế hoạch capacity hoặc downtime rõ ràng.

### 9.4. Phân biệt trạng thái tạm thời và maintenance

Một node tự báo readiness 503 có thể trở lại UP khi probe pass. Một node được đặt **maintenance** vì điều tra bảo mật hoặc cấu hình lỗi thường không nên tự tái nhập khi endpoint bất ngờ trả 200.

Một số LB cho phép đánh trạng thái admin `MAINT`/`DRAIN` tách khỏi health status. Cần kiểm tra trạng thái thủ công lẫn automated để tránh node bị người vận hành loại vì sự cố nghiêm trọng nhưng controller lại tự động bật lại.

## 10. Sticky sessions, jvmRoute và failover

Một trong những hậu quả thường bị bỏ sót khi loại instance là **trạng thái phiên (session state)** của người dùng.

Giả sử người dùng đã đăng nhập vào Tomcat A và session chỉ tồn tại trong RAM của A. Khi A bị loại, proxy chuyển request của cùng người dùng đến B. Nếu B không có dữ liệu session, ứng dụng có thể coi người dùng như chưa đăng nhập hoặc mất dữ liệu phiên.

~~~mermaid
sequenceDiagram
    participant U as User with JSESSIONID
    participant LB as Load balancer
    participant A as Tomcat A
    participant B as Tomcat B
    U->>LB: Request with session cookie
    LB->>A: Sticky route to A
    A-->>LB: Normal response
    Note over A: A becomes unavailable
    U->>LB: Next request with same cookie
    LB->>B: Fail over to B
    B->>B: Session not found if state is local only
    B-->>U: New/anonymous session or error
~~~

Health checking chỉ giải quyết **routing eligibility**. Nó không tự làm các session có trên A xuất hiện ở B.

### 10.1. Sticky sessions

**Sticky** (session affinity) là chính sách cố gửi các request của cùng session về một backend khi backend ấy còn khỏe. Các chiến lược:

- Dựa trên cookie do load balancer cấp.
- Dựa trên route suffix của `JSESSIONID`.
- Dựa trên hash của client IP hoặc header/cookie khác (cần thận trọng với NAT, privacy và phân phối tải).

Tomcat có cơ chế `jvmRoute` ở Engine cho môi trường load balancing. Ví dụ **đoạn cấu hình Engine** trên A:

~~~xml
<Engine name="Catalina"
        defaultHost="localhost"
        jvmRoute="tomcat-a">
    <!-- Existing Host/Realm/Valve configuration remains here. -->
</Engine>
~~~

Trên B, dùng một `jvmRoute` khác, ví dụ `tomcat-b`. Khi session ID có route suffix, proxy có thể sử dụng suffix đó để chọn backend tương ứng **nếu proxy được cấu hình hỗ trợ**.

Giá trị `jvmRoute` cần thống nhất với route name trong load balancer. **Chỉ đặt `jvmRoute` không tự cấu hình HAProxy/Apache HTTP Server/NGINX để sticky**.

### 10.2. Sticky không bảo đảm session survive

Nếu A hỏng hoặc bị rút khỏi pool, proxy có thể chuyển request đến B theo failover policy. Nếu session chỉ giữ trong A, B không có state. Các giải pháp cần được cân nhắc:

| Cách quản lý session | Khi A lỗi | Chi phí / rủi ro |
|---|---|---|
| Session local + sticky | Người dùng có thể mất session trên failover | Đơn giản nhưng không bảo đảm HA session |
| Tomcat session replication | Node khác có thể giữ phiên đã được nhân bản | Cần cấu hình clustering, serialization, mạng và consistency |
| External session store | B có thể đọc session từ nguồn dùng chung | Độ trễ và sự sẵn sàng phụ thuộc session backend |
| Stateless token/client state | Backend xử lý request không phụ thuộc local session | Cần token security, revocation và state design đúng |

Tomcat hỗ trợ một số cơ chế clustering/Manager như `DeltaManager` và `BackupManager` ở những phiên bản phù hợp, nhưng **không tự bật session replication chỉ vì đặt các node sau proxy**. Việc nhân bản object trong session yêu cầu tuân thủ serialization/compatibility, có thể tăng network/memory và làm rollout khó hơn.

### 10.3. Rolling deployment và phiên không tương thích

Nếu phiên bản ứng dụng mới thay đổi cấu trúc object đặt trong `HttpSession`, session từ bản cũ có thể không deserialize được hoặc hành xử khác trên node mới. Trước rolling deploy, thiết kế:

- Backward-compatible session schema hoặc cơ chế migration.
- Session timeout/expiration và chính sách logout rõ ràng.
- Có hay không pin phiên về nhóm node theo version trong giai đoạn chuyển tiếp.
- Thời gian drain cho long-lived sessions và rollback.

Tuyên bố “zero downtime” chỉ có ý nghĩa khi **cả in-flight requests lẫn session/business state** đều được xử lý đúng, không chỉ khi load balancer trả HTTP 200.

### 10.4. Cookie và path

Cookie `JSESSIONID` có thể gắn Path tương ứng Context. Nếu proxy rewrite `/orders` thành một prefix khác, route và cookie Path phải nhất quán. Sai Path hoặc Domain khiến browser không gửi cookie và tạo ấn tượng rằng load balancer làm mất session.

Hãy phân biệt mất session vì backend failover với mất cookie vì reverse proxy rewrite, Secure/SameSite policy hoặc lỗi authentication.

## 11. Retry và failover: tránh nhân đôi side effect

Khi upstream hỏng, proxy có thể thử backend khác. Nhưng **retry không phải thao tác luôn an toàn**.

Ví dụ:

~~~text
POST /orders
  -> Tomcat A nhận request, ghi đơn hàng thành công
  -> A mất kết nối trước khi client nhận response
  -> Proxy retry POST trên B
  -> B tạo đơn hàng thứ hai
~~~

Khách hàng thấy một request, nhưng hệ thống có thể ghi hai giao dịch. Hệ quả tương tự xuất hiện khi mạng timeout sau khi backend đã commit transaction.

### 11.1. Chọn retry theo HTTP semantics và nghiệp vụ

| Loại request | Retry tự động | Điều kiện |
|---|---|---|
| GET/HEAD không có side effect | Thường khả thi | Bounded retry, timeout budget và routing an toàn |
| PUT/DELETE với semantics idempotent được triển khai đúng | Có thể | Kiểm soát concurrency, version/conditional requests |
| POST tạo resource hoặc thanh toán | Không retry mù | Idempotency key, deduplication và logic transaction |
| Streaming upload | Khó retry sau khi body đã gửi một phần | Client/proxy có thể cần buffer; xác định tính an toàn |
| WebSocket/long-lived stream | Không coi như HTTP request thường | Reconnect, resume cursor và application protocol riêng |

“GET là an toàn” phụ thuộc ứng dụng tuân thủ HTTP semantics. Nếu GET vô tình thay đổi dữ liệu, proxy retry có thể lộ lỗi thiết kế. Việc truyền một phần request/response cũng ảnh hưởng khả năng replay body; cần hiểu khả năng buffer và điểm mà proxy quyết định retry.

### 11.2. Idempotency key

Với API tạo đơn hàng, client có thể gửi một mã duy nhất cho ý định nghiệp vụ:

~~~http
POST /orders HTTP/1.1
Idempotency-Key: 7ddc8739-3e66-4de2-961d-f7a27b883bf1
Content-Type: application/json

{"sku":"A100","quantity":1}
~~~

Backend lưu kết quả theo key và scope phù hợp (tenant/user/operation) trong một giao dịch có khả năng chống race, để request lặp không tạo thêm đơn hàng. Chỉ có header mà không có deduplication phía server **không tạo tính idempotent**.

### 11.3. Retry storm

Khi 1 node hỏng trong cluster 3 node, traffic còn lại dồn vào 2 node. Nếu mỗi request timeout bị retry nhiều lần, số lần xử lý thực tế có thể tăng mạnh, làm hai node còn lại quá tải và tiếp tục bị loại.

Biện pháp:

- Retry budget rất rõ, thường chỉ một số lỗi đã phân loại.
- Timeout được tính theo end-to-end request deadline, không reset vô hạn.
- Backoff/jitter phù hợp ở client và upstream.
- Rate limiting/load shedding khi backend gần saturation.
- Circuit breaker hoặc tránh backend đã được đánh DOWN.
- Không retry non-idempotent writes nếu không có bảo đảm nghiệp vụ.

**Đừng tăng số retry để chữa một cụm thiếu capacity.** Cần giải quyết nguyên nhân, thêm capacity thực sự hoặc trả lỗi có kiểm soát.

## 12. Khi một node chết: ảnh hưởng tới capacity và latency

Một cluster ba node với mỗi node đã sử dụng phần lớn capacity có thể không chịu nổi khi mất một node. Health check có thể hoạt động đúng — loại node lỗi thành công — nhưng hai node còn lại quá tải.

### 12.1. N+1 và headroom

Thiết kế nên xác định số node tối thiểu còn lại phải gánh được peak traffic:

~~~text
Required spare capacity depends on:
  peak requests/sec
  request CPU and DB work
  active sessions and affinity skew
  max worker threads / Executor
  connection and DB pool sizes
  proxy concurrency and queue limits
~~~

Không thể suy capacity bằng số Tomcat JVM đơn thuần; hai requests cùng HTTP status có thể tiêu tốn tài nguyên khác nhau rất lớn.

### 12.2. Thời gian detect, khôi phục và đồng bộ

Các giai đoạn ảnh hưởng RTO:

1. Lỗi xảy ra.
2. Probe bắt đầu thất bại hoặc passive detector ghi nhận lỗi.
3. Threshold đạt đủ để backend bị đánh DOWN.
4. Pool/ingress/proxy caches đồng bộ trạng thái.
5. Node được sửa hoặc restart.
6. App/Context warm-up và readiness pass.
7. `rise` threshold và optional slow start đưa node lại pool.

Thời gian khôi phục **không chỉ** là thời gian JVM restart. Nếu readiness phải chờ database/migration/cache, phần warm-up có thể dài hơn startup process.

### 12.3. Khi toàn bộ pool unhealthy

Trường hợp tất cả nodes đều trả readiness 503 thường là dấu hiệu **shared dependency** hoặc sai cấu hình đồng loạt. Load balancer có thể trả `503 No available server` hoặc status tương đương khi không còn backend đủ điều kiện.

Không thiết lập “khi toàn bộ unhealthy thì cứ route tới node bất kỳ” như default không qua đánh giá. Một fallback fail-open có thể tiếp tục đưa request vào hệ thống đang không bảo vệ được dữ liệu hoặc gây tăng tải dependency. Chính sách suy giảm phải được thiết kế theo nghiệp vụ và độ an toàn: ví dụ chỉ cho phép read-only từ cache khi database unavailable nếu dữ liệu phù hợp.

### 12.4. Một health checker cũng có thể bị lỗi

Hạ tầng health check có thể bị sai DNS, firewall, client cert, timeout hoặc thậm chí bug của LB. Nếu nhiều nodes bị DOWN cùng lúc mà application metrics vẫn bình thường, kiểm tra **đường probe chung**:

- Config drift ở Host header, path và TLS/SNI.
- Certificate hết hạn trên backend.
- Firewall thay đổi chặn health checker subnet.
- Proxy deployment làm mất header/cookie bắt buộc.
- Rate-limit/WAF vô tình chặn user-agent health check.

Không restart toàn bộ Tomcat chỉ vì health checker trả “unhealthy” khi chưa xác định nguyên nhân.

## 13. Health check cho Tomcat nhiều Context và nhiều Host

Một Tomcat instance có thể phục vụ:

~~~text
http://tomcat-a:8080/orders/
http://tomcat-a:8080/reports/
http://tomcat-a:8080/admin-portal/
~~~

**TCP check tới port 8080** chỉ chứng minh Connector hoạt động. **Readiness `/orders/internal/ready`** chỉ phản ánh khả năng phục vụ của ứng dụng orders theo hợp đồng health của nó; không chứng minh reports hoặc admin-portal đang khỏe.

### 13.1. Một upstream pool cho nhiều WAR

Nếu proxy route `/orders` và `/reports` tới cùng một nhóm Tomcat nodes nhưng các WAR có lifecycle khác nhau:

- Có thể cần hai health checks và hai backend pools logic, dù danh sách IP giống nhau.
- Một node có thể khỏe cho orders nhưng lỗi deploy reports; không nhất thiết phải loại node khỏi traffic orders.
- Nếu mọi ứng dụng phụ thuộc một tài nguyên chung và có cùng failure domain, một health signal tổng hợp có thể phù hợp, nhưng phải công bố định nghĩa cụ thể.

Không nên thiết kế readiness instance-wide bằng phép “mọi WAR trên node đều phải sẵn sàng” nếu một ứng dụng phụ có thể khiến toàn bộ cụm bị loại không cần thiết.

### 13.2. Host header và virtual hosting

Tomcat có Engine/Host/Context hierarchy. Backend health request không gửi đúng `Host` có thể vào **defaultHost** và trả 404/200 từ một ứng dụng khác:

~~~http
GET /orders/internal/ready HTTP/1.1
Host: orders.internal.test
~~~

Nếu Host tên khác, cần cấu hình checker/proxy để chọn đúng Host. Với HTTPS backend, kiểm tra **SNI** và hostname verification riêng; chỉ gửi HTTP Host header đúng chưa đủ đảm bảo TLS certificate hợp lệ.

### 13.3. Khi Context redeploy, Connector vẫn hoạt động

Tomcat có thể restart/redeploy **một Context** trong khi Connector và các WAR khác vẫn phục vụ. Vì vậy active HTTP check ở đúng Context phát hiện một số lỗi mà TCP check không thấy.

Một trường hợp khó: Context dừng và ứng dụng health trả HTML error page `404`; checker phải coi status đó fail, chứ không kiểm tra “có bất kỳ HTTP response nào” là healthy.

## 14. Cần phân biệt health endpoint với actuator/management endpoint

Framework như Spring Boot có thể cung cấp health endpoints qua actuator, với khái niệm readiness/liveness ở những phiên bản có hỗ trợ. Nhưng một endpoint tên `/actuator/health` không tự động tương đương readiness.

Ví dụ những bất đồng thường gặp:

| Endpoint | Có thể phản ánh | Cần kiểm tra |
|---|---|---|
| `/actuator/health` | Tổng hợp nhiều health indicators | Có phải quá nghiêm hoặc không đủ nghiêm cho LB? |
| `/actuator/health/liveness` | Trạng thái process/framework | Có quá phụ thuộc external DB không? |
| `/actuator/health/readiness` | Khả năng phục vụ theo state/indicators được cấu hình | Có bao gồm dependency thiết yếu và draining không? |
| `/internal/ready` tự viết | Chính sách do ứng dụng xác định | Có timeout/cache/fail-closed và test đầy đủ không? |

Đối với embedded Spring Boot, readiness có thể được framework bật/khai báo; đối với WAR chạy trên external Tomcat, hãy kiểm tra sự tích hợp và đường dẫn Actuator thực tế. **Không đoán URL** bằng cách thêm `/actuator` vào trước mọi Context.

Management endpoint khác có thể tiết lộ environment variables, stack traces, metrics hoặc configuration. Chỉ expose tín hiệu tối thiểu cho LB, đặt endpoint chi tiết sau authentication và network control.

## 15. Quan sát health state và ảnh hưởng thực tế

Một dashboard hữu ích cần kết hợp **góc nhìn của load balancer** với **góc nhìn JVM/ứng dụng**. Chỉ có một ô xanh “Tomcat up” là chưa đủ.

### 15.1. Metrics và log nên thu

| Nhóm | Dữ liệu | Dùng để |
|---|---|---|
| LB state | UP/DOWN/DRAIN/MAINT, số eligible backends | Xác định capacity thực tế |
| Health check | Success/failure, latency, reason, consecutive fails | Phân biệt timeout, 503, network error |
| Traffic | Requests/sec từng node, active connections, active streams | Phát hiện skew và mất traffic |
| Error | 502/503/504, upstream reset, retry count | Phân biệt proxy/backend failures |
| Tomcat Executor | Busy/current threads, queue, active requests | Tìm saturation |
| Connector | Connections, error count, request time | Kiểm tra accept/processing |
| JVM | Heap, GC pause, CPU, thread count, OOM | Giải thích transient unready |
| Application | Readiness reason code, DB/pool health, warm-up progress | Xác định nguyên nhân từ nghiệp vụ |
| Session | Active sessions, affinity distribution, invalidation/failover | Giám sát sự ổn định người dùng |
| Deployment | WAR version, startedAt, readyAt, drain duration | Khôi phục truy vết release |

Tên metric/JMX MBean phụ thuộc Tomcat, proxy và monitoring stack. Đừng giả định có cùng một attribute về HTTP/2 streams hoặc readiness ở mọi bản Tomcat. Với external Tomcat có nhiều Context, nên gắn nhãn **node, Host, Context, backend pool, build version**.

### 15.2. Status code 502, 503, 504 chưa xác định được nguồn

| HTTP status phía client | Có thể do | Cách phân biệt |
|---|---|---|
| `502 Bad Gateway` | Proxy không nhận được response hợp lệ từ backend | Proxy error log, upstream connect/reset |
| `503 Service Unavailable` | LB hết backend khỏe, app chủ động báo unready/overload, hoặc policy khác | Response origin, LB target count, app logs |
| `504 Gateway Timeout` | Proxy chờ backend quá thời gian | Timeouts từng hop, backend latency/GC/DB |
| `500 Internal Server Error` | Lỗi ứng dụng hoặc lỗi server nội bộ | Stack trace, request ID, route-specific error |

Không dùng HTTP status **một mình** để kết luận "Tomcat bị lỗi". `503` có thể là câu trả lời đúng của health probe khi node đang drain, trong khi `503` cho request người dùng vì cả pool đều DOWN lại là sự cố mức hệ thống.

### 15.3. Mẫu sự kiện audit khi đổi trạng thái

~~~text
time=2026-11-28T10:30:00Z
cluster=orders-prod
backend=tomcat-b
transition=UP_TO_DOWN
reason=HTTP_503_READINESS
checks_failed=3
in_flight_requests=12
deployment=orders-2026.11
~~~

Sự kiện trên chỉ minh họa. Tránh ghi Authorization header, session ID, cookies, JDBC URL có secret hoặc payload nghiệp vụ vào log health. Nếu health check chuyển trạng thái quá thường xuyên, cần phân tích false positives, chứ không chỉ tăng log retention.

### 15.4. Cảnh báo theo số node khỏe, không chỉ có/không

Alert nên theo:

- Số eligible backends thấp hơn mức dự phòng tối thiểu.
- Tỷ lệ hoặc thời lượng node bị DOWN vượt ngưỡng.
- Traffic dồn vào ít nodes, p95/p99 latency tăng.
- Nhiều node chuyển DOWN cùng lúc (nghi shared dependency).
- Node ở DRAIN/MAINT quá deadline.
- Node pass readiness nhưng business error rate vẫn cao.

Nếu chỉ alert khi toàn bộ pool không còn node, đội vận hành đã bỏ qua khoảng thời gian rủi ro khi cluster mất khả năng chịu lỗi N+1.

## 16. Quy trình điều tra khi load balancer loại một instance

Khi dashboard hiển thị `tomcat-b DOWN`, hãy thu thập bằng chứng có thứ tự:

1. **Định danh chính xác backend:** hostname/IP/port, Context path, Host header, deployment version và node ID.
2. **Xác định check nào thất bại:** active HTTP, passive failure, TCP/TLS hay trạng thái maintenance thủ công.
3. **Đọc thông báo lý do:** timeout, connection refused, TLS error, 401/403, 404, 500 hay 503.
4. **Thử đúng endpoint trực tiếp từ vùng mạng được phép:** không kiểm tra qua load balancer để tránh được chuyển sang node khác.
5. **Kiểm tra Tomcat:** process, Connector, Catalina logs, WAR deploy, busy threads, JVM/GC.
6. **Kiểm tra readiness service:** state gate, dependency metrics, cache warm-up, drain flag.
7. **Kiểm tra shared dependency:** liệu các nodes khác cũng bị ảnh hưởng?
8. **Kiểm tra health configuration drift:** Host header, URL, proxy timeouts, certificate và allowlist.
9. **Khắc phục nguyên nhân hoặc rollback release** theo quy trình đã phê duyệt.
10. **Đợi đủ điều kiện tái nhập:** rise threshold, warm-up và observation window; đo business metrics sau recovery.

### 16.1. Khi direct probe tốt nhưng LB vẫn thấy DOWN

Có thể:

- LB đang gọi **URL/Host/port khác**.
- LB dùng timeout thấp hơn request trực tiếp.
- IP health checker bị firewall/WAF/Valve chặn, còn máy của bạn được phép.
- Backend là HTTPS nhưng health checker dùng HTTP hoặc SNI sai.
- LB đang giữ trạng thái admin MAINT ngoài health status.
- Con đường tới backend từ mỗi LB node khác nhau.
- Status chưa đủ lần pass để đạt `rise`.

Đọc **log của checker ở LB**, không chỉ log ứng dụng.

### 16.2. Khi LB báo UP nhưng người dùng lỗi

Đây là trường hợp readiness false positive. Kiểm tra:

- Endpoint health chỉ trả tĩnh 200 hay thực sự xét điều kiện thiết yếu?
- App có lỗi ở riêng một route/tenant hoặc chỉ khi tải cao không?
- Passive error rate trên các backend.
- Session affinity: người dùng được gửi tới backend khác nhưng mất session.
- Database pool, queue và thread saturation.
- Timeout lớn/nhỏ giữa LB và service.

Phải nâng chất lượng readiness hoặc thêm synthetic test/observability phù hợp, không chỉ tăng `fall`.

### 16.3. Khi tất cả nodes bị rút sau deploy

Các khả năng:

- Cùng deploy WAR lỗi và health endpoint không đăng ký được.
- Mọi node bật `draining=true` nhưng không reset sau startup.
- Health check path đổi tên nhưng proxy chưa cập nhật.
- Auth/security filter mới bảo vệ nhầm health endpoint, trả 401/302.
- Database migration không tương thích và readiness fail trên mọi node.
- TLS certificate/Host config lỗi đồng loạt.

Ưu tiên bảo toàn evidence và rollback có điều kiện. Không lặp tự động việc restart toàn bộ nodes vì chúng sẽ tiếp tục bị rút nếu nguyên nhân là shared config hoặc dependency.

## 17. Thực hành: kiểm tra và phục hồi từng node

Các bài này dành cho **lab hoặc staging đã được phép**, không chủ động phá traffic production. Dùng WAR `orders` và HAProxy backend ví dụ mục 6.

### 17.1. Bài 1: So sánh ba kiểu probe

Thiết lập:

~~~text
Tomcat A: 10.20.0.11:8080, /orders/health
Tomcat B: 10.20.0.12:8080, /orders/health
Tomcat C: 10.20.0.13:8080, /orders/health
~~~

Thử:

1. TCP connect check tới cổng.
2. HTTP check tới root `/`.
3. HTTP readiness check tới `/orders/internal/ready`.

Tạo tình huống app orders chưa READY trong khi Connector vẫn nghe cổng. Ghi nhận check nào thấy khác biệt và giải thích vì sao **TCP pass** không chứng minh Context sẵn sàng.

### 17.2. Bài 2: Threshold và flapping

Trong môi trường test, cho readiness của B trả xen kẽ `200,503,200,503`. Quan sát backend có bị chuyển DOWN không với `fall=3` và khi nào đủ `rise=2` để UP. Sau đó thử nhiều lần 503 liên tiếp.

Mục tiêu là hiểu **consecutive checks** và cách threshold giảm dao động, không phải tạo health endpoint bất định ở production.

### 17.3. Bài 3: Draining trước deploy

Mô phỏng:

1. Cho cả ba nodes READY.
2. Đánh B draining bằng readiness flag hoặc LB admin state.
3. Quan sát new requests chỉ chọn A/C sau khi trạng thái được áp dụng.
4. Đảm bảo active requests của B hoàn tất theo drain timeout.
5. Deploy lại B, đợi Context khởi tạo và readiness 200.
6. Quan sát rise threshold và traffic ramp-up.

Ghi lại thời gian chuyển trạng thái, số request lỗi, in-flight count và bước nào cần operator phê duyệt.

### 17.4. Bài 4: Sticky session failover

Tạo session trên A; lưu `JSESSIONID` trong client. Cho A unready rồi kiểm tra session khi proxy chuyển request sang B:

- Với session chỉ lưu local, điều gì xảy ra?
- Với external session store hoặc Tomcat clustering cấu hình đúng, kết quả thay đổi thế nào?
- Cookie Path/Domain và `jvmRoute` có khớp proxy stickiness không?

Không đưa session ID hoặc cookie giá trị thật vào log/báo cáo công khai.

### 17.5. Bài 5: HTTP status không đồng nghĩa instance failure

Cho backend trả:

~~~text
GET /orders/internal/ready -> HTTP 200
GET /orders/999999        -> HTTP 404
POST /orders              -> HTTP 500 for a simulated bad input
~~~

Kiểm tra rằng LB vẫn coi backend healthy nếu active health check là 200 và passive policy không đánh DOWN từ lỗi nghiệp vụ không đại diện. Sau đó thiết kế cảnh báo application error riêng.

### 17.6. Bài 6: Retry idempotency

Trong staging, mô phỏng một POST mà backend đã commit nhưng client mất response. Xác định nguy cơ duplicate write nếu proxy retry; triển khai idempotency key với lưu kết quả atomic ở service rồi chứng minh request lặp không tạo hai bản ghi.

### 17.7. Bài 7: Common dependency outage

Giả lập một critical dependency không sẵn sàng để cả ba instances unready. Giải thích vì sao health check hoạt động đúng nhưng cụm vẫn trả 503. Đề xuất degraded mode, fail-closed, caching, dependency recovery và alert policy theo nghiệp vụ.

## 18. Điều khiển thủ công backend: DRAIN, MAINT và READY

Trong một số đợt bảo trì hoặc incident, đợi health check tự đánh DOWN chưa đủ; operator cần điều khiển trạng thái của một backend. Nhiều load balancers có management API/socket/UI riêng để làm điều đó.

### 18.1. Ví dụ HAProxy Runtime API trong lab

Giả sử HAProxy **đã được cấu hình** một Unix-domain stats/admin socket tại `/run/haproxy/admin.sock` và account vận hành có quyền truy cập thích hợp. Từ terminal quản trị **trong môi trường lab**, có thể gửi:

~~~bash
# Đưa backend B sang trạng thái drain.
printf '%s\n' 'set server orders_tomcat/tomcat-b state drain' \
  | socat stdio /run/haproxy/admin.sock

# Chặn backend B ở trạng thái maintenance.
printf '%s\n' 'set server orders_tomcat/tomcat-b state maint' \
  | socat stdio /run/haproxy/admin.sock

# Sau khi bảo trì và xác minh health, cho phép lại.
printf '%s\n' 'set server orders_tomcat/tomcat-b state ready' \
  | socat stdio /run/haproxy/admin.sock
~~~

Cú pháp này thuộc HAProxy Runtime API được hỗ trợ trong nhiều phiên bản hiện đại. Trước khi áp dụng, phải xác minh tính năng, socket path, backend/server names và privilege level của **đúng bản đang chạy**. Các thao tác thực sự thay đổi routing, do đó không chạy trên production ngoài quy trình change đã được phê duyệt.

**Không nhầm `DRAIN` với `MAINT`:**

- `DRAIN` thường ngừng chọn server cho **new load-balanced sessions**, nhưng có thể tiếp tục phục vụ những phiên đã sticky/được ánh xạ tới server, tùy mode và policy.
- `MAINT` là trạng thái hành chính loại server khỏi phục vụ, sử dụng khi cần bảo trì/cô lập mạnh hơn; ảnh hưởng lên connection hiện có tùy config.
- `READY` bỏ trạng thái hành chính drain/maintenance, **không bỏ qua** các điều kiện health check nếu server vẫn thật sự unhealthy.

Vì thế, một lệnh “state ready” không phải phép biến node lỗi thành khỏe. Nó chỉ cho phép health/routing policy đánh giá lại node theo cấu hình.

### 18.2. Bảo vệ admin socket

Admin socket có thể thay đổi cấu hình chạy và trạng thái backend; không đưa socket này vào public TCP listener. Hạn chế bằng quyền file, account chuyên trách và log thao tác. Trong container environment, không mount admin socket vào container ứng dụng không đáng tin cậy.

Một số thay đổi Runtime API chỉ có hiệu lực trên cấu hình **đang chạy** và có thể mất sau restart/reload nếu không lưu/replay state phù hợp. Cần quản lý trạng thái kỳ vọng trong deployment controller/IaC và xác minh sau khi HAProxy reload.

### 18.3. Khi nào dùng health check, khi nào dùng admin action?

| Tình huống | Hành động ưu tiên |
|---|---|
| Instance tự phát sinh lỗi | Active/passive health đánh unhealthy, alert |
| Triển khai WAR tuần tự | Chủ động drain, đợi in-flight, deploy, readiness, đưa lại pool |
| Điều tra nghi xâm nhập | Cô lập bằng maintenance/network control; không tự reenable chỉ vì probe pass |
| Endpoint health bị lỗi cấu hình | Sửa probe và kiểm chứng, không force-up mù |
| Đang giảm capacity có kế hoạch | Drain và đánh giá headroom, autoscaling policy |
| Shared dependency outage | Xử lý dependency/chiến lược degraded; tránh restart storm |

## 19. Những hiểu nhầm thường gặp

**“TCP port 8080 mở nghĩa là Tomcat đã sẵn sàng.”** Sai. Connector có thể lắng nghe khi Context đang lỗi; cần kiểm tra ứng dụng.

**“Liveness và readiness phải giống nhau.”** Sai. Liveness trả lời có cần hồi phục process, readiness trả lời có nên nhận traffic; readiness có thể false trong lúc drain khi liveness true.

**“Một lần health 503 là đủ để xóa node.”** Không luôn. Ngưỡng fall/rise giúp giảm flapping; phải chọn theo mục tiêu phát hiện lỗi và hệ thống thật.

**“Health check tới public URL là đủ biết từng node khỏe.”** Sai nếu public LB chọn node khác. Probe phải gắn đúng target.

**“Proxy sẽ chuyển session sang node khác khi node lỗi.”** Không. Routing failover không đồng nghĩa session replication.

**“Sticky session luôn bảo đảm high availability.”** Không. Sticky có thể giảm mất state trong hoạt động bình thường nhưng nếu node chết và state chỉ nằm local, session vẫn mất.

**“Cho phép retry tất cả requests sẽ tăng độ tin cậy.”** Có thể gây duplicate POST, retry storm và làm quá tải các node còn lại.

**“Nếu readiness fail vì database thì restart Tomcat là cách sửa.”** Thường không. Một shared dependency outage có thể khiến tất cả nodes cùng restart mà vẫn lỗi.

**“Đưa node UP lại ngay khi probe đầu tiên trả 200.”** Không nhất thiết. Nên có rise threshold và kiểm tra warm-up, đôi khi slow start.

**“DRAIN nghĩa là toàn bộ kết nối cũ bị đóng.”** Không đúng trong mọi LB và mode. Cần kiểm tra sticky/persistent connections, in-flight requests và timeout.

**“503 ở client chắc chắn do ứng dụng trả 503.”** Không. Proxy cũng có thể trả 503 khi không còn backend khả dụng.

**“Có ba Tomcat nodes nghĩa là có ba lần capacity và không cần dự phòng.”** Không. Mỗi node còn phụ thuộc DB, session affinity, payload distribution và phần headroom.

**“Không cần kiểm tra HTTP Host vì đã gửi tới đúng IP.”** Sai với Tomcat virtual hosting: Host/Context mapping có thể chuyển probe sang webapp khác.

**“Active check trả 200 thì không cần giám sát business errors.”** Sai. Một endpoint nhẹ có thể hoạt động trong khi route nghiệp vụ vẫn lỗi hoặc chỉ lỗi dưới tải.

## 20. Checklist production

- [ ] Biết mỗi backend pool phục vụ Context/Host nào; health path đúng Context path.
- [ ] Không dùng duy nhất TCP check để suy ra WAR đã sẵn sàng.
- [ ] Có định nghĩa rõ liveness, readiness, startup/warm-up và draining.
- [ ] Readiness phản ánh dependencies thực sự bắt buộc, không thực hiện transaction có side effect.
- [ ] Probe có timeout, response nhỏ, không cache, không tiết lộ bí mật.
- [ ] Health checker kết nối trực tiếp đúng backend, gửi đúng Host/SNI/TLS scheme.
- [ ] Endpoint health chỉ truy cập từ mạng/identity checker được phép.
- [ ] Active/passive health policy phân biệt instance failure và lỗi nghiệp vụ theo route.
- [ ] `fall`/`rise` hoặc thresholds tương ứng được kiểm thử với jitter/GC pauses.
- [ ] Có cơ chế chống flapping, restart storm và slow start khi tái nhập.
- [ ] Capacity vẫn đủ phục vụ khi một node rời pool, hoặc có kế hoạch degraded mode.
- [ ] LB và Tomcat có timeout nhất quán và end-to-end request deadline.
- [ ] Retry được giới hạn; không retry mù các thao tác non-idempotent.
- [ ] Có idempotency key/transaction dedup nếu business flow cần retry an toàn.
- [ ] Sticky session, `jvmRoute` và session replication/external store được thiết kế có chủ đích.
- [ ] Rolling deployment bắt đầu bằng drain, đợi in-flight, rồi mới dừng/redeploy.
- [ ] HTTP/2, WebSocket và long-lived connections có chiến lược drain/reconnect.
- [ ] Trạng thái admin MAINT không bị automation tự ý xóa khi chưa được phép.
- [ ] Có alert khi eligible nodes giảm dưới mức dự phòng, không đợi toàn pool DOWN.
- [ ] Quan sát proxy health reason, request error rates, Tomcat busy threads, GC và downstream latency.
- [ ] Phân biệt 502/503/504 do proxy hay application tạo ra.
- [ ] Có runbook xử lý một node lỗi, toàn cluster lỗi và shared dependency outage.
- [ ] Smoke test direct backend, qua proxy, failover, session và rollback trên staging.
- [ ] Ghi release version/health transition trong audit mà không ghi cookie, token hoặc secret.

## 21. Tóm tắt lựa chọn theo mục tiêu

| Mục tiêu | Cơ chế chính | Lưu ý quan trọng |
|---|---|---|
| Phát hiện Tomcat process chết | TCP/connectivity check + process supervisor | Không thay readiness ứng dụng |
| Chỉ route vào instance xử lý được request | Active HTTP readiness check | Đúng Context/Host và status |
| Phát hiện lỗi thực tế dưới tải | Passive error/latency monitoring | Không coi mọi HTTP 500 là hỏng instance |
| Giảm nhảy UP/DOWN | Fall/rise hysteresis | Cân đối detection delay và false positives |
| Không mất request khi deploy | Drain + graceful shutdown + readiness | Long-lived connections cần timeout/reconnect |
| Khôi phục ổn định sau restart | Rise threshold + warm-up + slow start | Theo dõi actual business latency |
| Giảm mất session khi node chết | Session replication/store hoặc stateless design | Sticky session không đủ |
| Tránh duplicate write khi failover | Idempotency + bounded retry | POST không retry mù |
| Điều tra backend bị loại | Proxy logs + direct probe + Tomcat/JVM metrics | Không kiểm tra qua LB rồi nhầm node |
| Mọi nodes unready | Shared dependency diagnosis / degraded mode | Không tự fail-open hoặc restart storm |

## 22. Ghi nhớ

**Health check là một tín hiệu phục vụ quyết định routing, không phải một phép ping vạn năng.** Với Tomcat, cần phân biệt process/Connector sống, Context và ứng dụng đã READY, một phần chức năng DEGRADED và trạng thái đang DRAINING trước bảo trì. Một HTTP readiness endpoint trả `200` khi đủ điều kiện nhận traffic và `503` khi chưa đủ; load balancer phải kiểm tra **đúng backend, Host, Context và TLS hop**.

Load balancer có thể dùng **active HTTP checks**, **passive failure detection**, ngưỡng **fall/rise**, cơ chế **maintenance/drain** và **slow start** để quyết định loại và tái nhập instance. Nhưng việc loại node không đồng nghĩa giải quyết được **session failover, retry của request có side effect hay thiếu capacity dự phòng**.

Khi thực hiện rolling deployment, hãy rút traffic mới, để in-flight requests kết thúc, dừng/deploy có kiểm soát, khởi tạo ứng dụng đủ điều kiện, xác minh readiness rồi đưa node trở lại cụm từng bước. Khi sự cố xảy ra, kiểm tra cả góc nhìn **proxy** lẫn **Tomcat/Servlet/JVM**, không bắt đầu bằng việc restart tất cả nodes hoặc vô hiệu hóa health check.

## Tài liệu tham khảo

- [Apache Tomcat – HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): Connectors, threads, connection và timeout.
- [Apache Tomcat – Cluster Configuration](https://tomcat.apache.org/tomcat-11.0-doc/cluster-howto.html): clustering, session replication và giới hạn vận hành.
- [Apache Tomcat – Engine Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/engine.html): `jvmRoute` và Host routing.
- [HAProxy Configuration Manual](https://docs.haproxy.org/): active health check, `http-check`, `rise`/`fall`, `slowstart` và backend state theo phiên bản.
- [HAProxy Runtime API](https://www.haproxy.com/documentation/haproxy-runtime-api/): `set server ... state`, thống kê và điều khiển admin state.
- [NGINX – HTTP Health Checks](https://docs.nginx.com/nginx/admin-guide/load-balancer/http-health-check/): sự khác biệt active/passive và tính năng theo edition.
- [Apache HTTP Server – mod_proxy_balancer](https://httpd.apache.org/docs/2.4/mod/mod_proxy_balancer.html) và [mod_proxy_hcheck](https://httpd.apache.org/docs/2.4/mod/mod_proxy_hcheck.html): balancing và active checks.
- [Kubernetes – Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/): semantics của probe trong orchestrator.

Các cấu hình và giá trị trong bài chỉ là ví dụ học tập. Hãy đối chiếu tài liệu của **đúng Tomcat, reverse proxy, JDK, framework và orchestrator version** trước khi áp dụng. Tập trung vào tính đúng đắn của chính sách loại/tái nhập instance và sự ổn định của ứng dụng, không chỉ làm dashboard hiển thị màu xanh.
