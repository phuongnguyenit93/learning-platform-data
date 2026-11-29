# Actuator, trạng thái sẵn sàng và chỉ số Tomcat

Một ứng dụng Spring Boot sử dụng Apache Tomcat có thể đang chạy, cổng HTTP vẫn mở và endpoint `/actuator/health` trả `UP`, nhưng người dùng vẫn gặp timeout vì database connection pool cạn, Tomcat worker threads bận hết hoặc các request liên tục bị GC pause. Ngược lại, một ứng dụng vừa khởi động có thể hoàn toàn bình thường dù **chưa sẵn sàng nhận traffic**: JVM và Spring context còn đang hoàn tất khởi tạo. Khi rolling deployment, việc nhầm lẫn giữa “process còn sống” với “có thể xử lý request mới” sẽ làm load balancer chuyển traffic quá sớm hoặc restart hàng loạt những instance không hỏng.

**Spring Boot Actuator** là nhóm tính năng giúp quan sát và quản lý ứng dụng qua health indicators, application availability, metrics, HTTP endpoints/JMX và tích hợp Micrometer. Trong môi trường Tomcat, Actuator bổ sung góc nhìn ở tầng Spring application bên cạnh connector, servlet container và các MBeans của Tomcat. Nó không thay thế JMX/JULI, access log, tracing, hệ thống theo dõi JVM/host, hoặc một thiết kế readiness phù hợp business dependencies.

Bài học thuộc chương **Spring Boot** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, tập trung vào cấu trúc và vận hành Apache Tomcat như servlet container cho Java web: cách Actuator chạy trong Tomcat nhúng hoặc WAR trên Tomcat độc lập; phân biệt health/liveness/readiness/startup; cách đưa probes vào Kubernetes/load balancer; bật và đọc metrics `tomcat.*`; kết hợp HTTP/JVM/DB metrics; bảo vệ endpoint monitoring; thiết kế dashboard, cảnh báo, kiểm thử và runbook production.

Các cấu hình ví dụ hướng tới Spring Boot 3.5/4.x, Micrometer và Tomcat 10.1/11 trên Java 17+ theo bộ phiên bản tương thích. **Với một Spring Boot release cụ thể, cần dùng đúng dependency set, Spring Framework/Jakarta APIs và Tomcat version được hỗ trợ.** Các meter names, tags và cấu hình security có thể khác giữa phiên bản và exporter; luôn xác nhận trên application thực tế.

## 1. Actuator đứng ở đâu trong kiến trúc Tomcat?

~~~mermaid
flowchart TD
    C["Client / API / Browser"] --> L["Ingress / reverse proxy / load balancer"]
    L --> T["Tomcat HTTP Connector / Executor"]
    T --> F["Servlet Filter + Spring DispatcherServlet"]
    F --> A["Controllers / Services / Dependencies"]
    T --> M["Tomcat MBeans: connectors, threads, requests, sessions"]
    A --> H["Spring Boot Actuator: Health + Availability"]
    A --> O["Micrometer Observation + Metrics"]
    M --> O
    O --> P["Prometheus / OTel collector / monitoring agent"]
    H --> K["Kubernetes / LB health probes"]
    P --> D["Dashboards + alerts"]
    A --> DB[("DB / Cache / Broker")]
~~~

Sơ đồ tách các luồng **phục vụ traffic** và **quan sát trạng thái**. Request tới Actuator qua HTTP vẫn đi vào network stack/Servlet layer của ứng dụng, nhưng có thể dùng một management port hoặc Spring management context riêng. Kubelet/LB dùng health response để điều phối, trong khi Prometheus dùng metrics để đo xu hướng; **một probe trả 200 không tự nói lên p99 latency, GC, số request đang chờ hoặc dữ liệu nghiệp vụ đúng**.

### Các khái niệm không được đánh đồng

| Khái niệm | Phạm vi | Câu hỏi |
|---|---|---|
| Tomcat Connector | HTTP/TLS, connections, request threads | Server có tiếp nhận và phục vụ request được không? |
| Spring application context | Beans, lifecycle, services | Business application đã khởi tạo và có thể xử lý không? |
| Actuator `health` | Tổng hợp các `HealthIndicator` | Những kiểm tra được cấu hình báo gì? |
| Actuator `liveness` | `LivenessState` | Instance có đang ở trạng thái phải restart không? |
| Actuator `readiness` | `ReadinessState` và các indicators được chọn | Có nên đưa request mới tới instance không? |
| Micrometer `tomcat.*` | Container MBean-derived measurements | Thread pool, sessions, connector statistics thế nào? |
| Micrometer `jvm.*` | JVM memory, GC, threads và class loading | JVM còn headroom và có GC pressure không? |
| Micrometer `http.server.requests` | Các request đi qua instrumented web framework | Lượng request, outcome và latency theo route thế nào? |
| Logs/traces | Sự kiện/ngữ cảnh request và lỗi | Root cause và đường đi của request ở đâu? |

**Actuator không được tự cài trên mọi Tomcat**. Nó là tính năng trong **Spring Boot application**; một Tomcat chạy WAR Java Servlet thuần không tự nhiên xuất hiện `/actuator/*`. Nếu cùng Tomcat deploy nhiều WAR, chỉ những WAR có cấu hình Actuator mới có endpoint tương ứng.

## 2. Embedded Tomcat (executable JAR) và external Tomcat (WAR)

Hai mô hình deployment có boundary và cấu hình khác nhau:

~~~text
Mô hình A: executable JAR / embedded Tomcat
  java -jar shop.jar
    └── Spring Boot application context
          ├── Embedded Tomcat server (Spring Boot tạo và cấu hình)
          ├── DispatcherServlet / Controllers
          └── Actuator endpoints + Micrometer

Mô hình B: WAR trong Tomcat độc lập
  $CATALINA_BASE/bin/catalina.sh run
    └── Standalone Tomcat Engine / Host / Connector
          ├── /shop WAR: Spring Boot context + Actuator
          └── /admin WAR: Java Servlet app khác
~~~

| Điểm khác biệt | Embedded JAR | External WAR |
|---|---|---|
| Tomcat khởi động bởi | Spring Boot launcher | Tomcat service/systemd/container/Windows service |
| Connector và pool | Spring Boot properties/customizers và container | `server.xml`, Context/Executor trên Tomcat host |
| Tomcat MBean registry | Boot property `server.tomcat.mbeanregistry.enabled` | Do standalone Tomcat/JMX cấu hình; Boot không sở hữu toàn bộ Engine |
| `server.port` | Thường định tuyến embedded server | Không quyết định port Connector của external Tomcat |
| Context path | `server.servlet.context-path` cho embedded app | WAR context mapping/deployment name/Host config quyết định |
| Actuator URL | Thường `/actuator/health` tại app port | Ví dụ `/shop/actuator/health` theo WAR context |
| Restart/rollout | Thay process/pod JAR | Thay WAR hoặc cả standalone Tomcat instance |
| Metrics `tomcat.*` | Có thể được Boot bind khi MBean registry bật | Không giả định tự động giống embedded; kiểm tra Tomcat JMX và app/exporter |

Một cấu hình health probe đang đúng trên executable JAR có thể sai sau khi chuyển thành WAR nếu probe vẫn gọi `/actuator/health` thay vì `/shop/actuator/health`. Nếu `management.server.port` có tác dụng tạo management web server riêng trong kiểu embedded, **không mặc định** cùng property đó tạo cổng/Connector mới trong standalone external Tomcat; phải kiểm tra behavior của phiên bản Spring Boot và container thực tế.

### Runtime shared của nhiều WAR

Nếu hai WAR Spring Boot chạy trong cùng một Tomcat JVM, mỗi WAR có Spring context, health endpoint và Micrometer registry riêng, nhưng dùng chung JVM heap, Tomcat Connector, thread pool và một số hạ tầng container. Vì thế:

- `jvm.memory.used` tại mỗi WAR có thể phản ánh **cùng một JVM**; không cộng lại hai lần và gọi đó là tổng heap.
- Một WAR healthy không bảo đảm WAR khác healthy.
- LB readiness ở cấp node và readiness ở cấp Context có thể khác nhau.
- Tomcat Connector metrics thuộc container/shared Executor, không luôn quy được cho từng WAR.
- Nâng/restart Tomcat host ảnh hưởng mọi WAR, dù chỉ một WAR cần phát hành.

Để quan sát theo ứng dụng, cần thêm `http.server.requests`, business metrics và health groups của mỗi Context. Để quan sát toàn Tomcat instance, dùng container JMX/agent và OS/JVM metrics không đếm trùng.

## 3. Thêm Actuator và Prometheus registry

Với Spring Boot 3.x web MVC sử dụng embedded Tomcat, Maven dependencies tối thiểu thường gồm:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <!-- Chỉ cần nếu muốn expose Prometheus scrape endpoint. -->
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
</dependencies>
~~~

Đây là đoạn `pom.xml` minh họa, **không phải project hoàn chỉnh**: Spring Boot parent/BOM, plugin, Java version, packaging, security và các dependencies khác phải được quản lý ở build thật. Spring Boot 4.x thay đổi/tách một số starters, ví dụ có `spring-boot-starter-webmvc`; dùng đúng starter theo BOM và migration guide của phiên bản đã chọn, không copy Maven fragment 3.x sang 4.x mà không rà soát.

Trong Gradle dùng tương đương (theo Spring Boot 3.x):

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
~~~

Thêm Actuator chưa đồng nghĩa tất cả endpoints sẽ được xuất qua HTTP. Mặc định Spring Boot chỉ expose một tập nhỏ — **health** thường là endpoint HTTP được expose mặc định. `metrics`/`prometheus` muốn truy cập cần dependency và exposure phù hợp; **không** đặt `management.endpoints.web.exposure.include=*` để debug trên production mà không có kiểm soát quyền.

### Cấu hình lab có kiểm soát

~~~yaml
# application.yml: ví dụ dành cho một Spring Boot embedded-Tomcat service.
server:
  port: 8080
  tomcat:
    mbeanregistry:
      enabled: true

management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus"
  endpoint:
    health:
      show-details: never
      probes:
        enabled: true
        add-additional-paths: true
~~~

Với cấu hình này và dependencies tương ứng:

~~~text
GET /actuator/health              # Health tổng hợp
GET /actuator/health/liveness     # Liveness group
GET /actuator/health/readiness    # Readiness group
GET /livez                        # Liveness trên main server port
GET /readyz                       # Readiness trên main server port
GET /actuator/metrics             # Micrometer meter-name diagnostics
GET /actuator/prometheus          # Prometheus scrape khi registry có mặt
~~~

Các URL phụ thuộc `management.endpoints.web.base-path`, server/management port, application context path, reverse proxy và phiên bản. **Không coi việc các URL tồn tại là xác nhận được phép public chúng.** `/actuator/metrics` và `/actuator/prometheus` cần giới hạn qua network/security policy hoặc management plane có quyền đọc riêng.

### Lưu ý thay đổi giữa Spring Boot versions

Spring Boot 3.x tự động kích hoạt Kubernetes probe groups khi phát hiện Kubernetes, và có thể bật thủ công bằng `management.endpoint.health.probes.enabled=true` ở môi trường khác. Tài liệu Spring Boot 4.x mới hơn có thể đặt availability/health groups theo mặc định khác. Cấu hình **chủ động bật** trong ví dụ giúp lab nhất quán; khi production dùng một release cụ thể, kiểm tra reference docs và output runtime, không suy diễn mặc định qua bản khác.

## 4. Health endpoint: UP/DOWN không tương đương liveness

Actuator `/actuator/health` tổng hợp các `HealthIndicator` đang đăng ký, ví dụ disk space, database, application-specific dependencies và availability indicators khi đã bật. Output cơ bản:

~~~json
{"status":"UP"}
~~~

Khi một indicator quan trọng báo `DOWN`, health tổng hợp có thể chuyển xuống `DOWN`. Nhưng **không phải mọi trạng thái health tổng hợp đều là lý do restart JVM**. Nếu shared database vừa lỗi, toàn bộ replicas có thể báo `DOWN`; đồng loạt restart sẽ tạo thêm connection storm khi database hồi phục.

| Health status phổ biến | Ý nghĩa khái quát | HTTP mặc định |
|---|---|---|
| `UP` | Các indicators được kiểm tra khỏe theo contract | Thường 200 |
| `DOWN` | Có indicator báo lỗi | Thường 503 |
| `OUT_OF_SERVICE` | Chưa/không phục vụ traffic theo policy | Thường 503 |
| `UNKNOWN` | Không xác định | Thường 200 trừ khi custom mapping |

HTTP status mapping có thể custom bằng `HttpCodeStatusMapper`/các property tương ứng; khi thay đổi mappings phải test kubelet/LB, không giả định mọi tổ chức dùng default. Nếu thêm custom mapping nhưng bỏ mappings cho `DOWN` và `OUT_OF_SERVICE`, có thể vô tình khiến LB xem node lỗi là healthy.

### Health components và show-details

Với cấu hình đủ quyền và `show-details=always`/`when-authorized`, output có thể chứa components như DB/disk và thông tin lỗi. Trên production, **giữ details ẩn cho truy cập không tin cậy**; dùng auth role hoặc management-only interface. Một health response có thể làm lộ JDBC URL, hostname nội bộ hoặc exception nếu tùy chỉnh indicator không cẩn thận.

Health endpoint cũng không phải synthetic transaction đầy đủ: một DB ping trả UP chưa chứng minh query nghiệp vụ p99 tốt, dữ liệu versioned migration đúng hoặc checkout an toàn. Phần còn lại phải được đo qua HTTP request latency, traces, pool metrics và functional synthetic checks có kiểm soát.

## 5. Liveness và readiness là hai quyết định vận hành khác nhau

Spring Boot dùng `ApplicationAvailability` để biểu diễn:

- `LivenessState.CORRECT` hoặc `BROKEN`: instance còn đúng trạng thái nội bộ để tiếp tục chạy không?
- `ReadinessState.ACCEPTING_TRAFFIC` hoặc `REFUSING_TRAFFIC`: instance có nên nhận **request mới** không?

Actuator map thành health groups:

~~~text
ApplicationAvailability
├── LivenessStateHealthIndicator  -> /actuator/health/liveness
└── ReadinessStateHealthIndicator -> /actuator/health/readiness
~~~

### Lifecycle đơn giản

| Giai đoạn | Liveness | Readiness | Kỳ vọng của orchestrator |
|---|---|---|---|
| JVM/context đang start | BROKEN hoặc chưa trả probe | REFUSING_TRAFFIC | Không route, có startup allowance |
| Spring context đã khởi tạo nhưng init runners chưa xong | CORRECT | REFUSING_TRAFFIC | Không route |
| `ApplicationReadyEvent` đã xử lý xong | CORRECT | ACCEPTING_TRAFFIC | Cho phép nhận traffic |
| Ứng dụng đang drain/shutdown | Có thể vẫn CORRECT | REFUSING_TRAFFIC | Không route request mới, chờ in-flight |
| JVM vào trạng thái không thể phục hồi | BROKEN | Không đáng tin | Có thể restart theo policy |

**Liveness không nên phụ thuộc một dịch vụ bên ngoài**. Nếu database hoặc cache bị gián đoạn, tự động đánh `BROKEN` cho mọi pod sẽ khiến kubelet restart hàng loạt và có thể làm sự cố kéo dài. Readiness có thể xét dependency thiết yếu, nhưng phải đánh giá tradeoff: nếu DB toàn cluster hỏng, mọi node đều `not-ready` và LB không còn backend; đây là chính sách fail-fast/degraded-service cần được quyết định trước.

### Readiness mặc định không tự kiểm tra mọi dependency

Spring Boot cung cấp `ReadinessStateHealthIndicator`; nhóm readiness **không mặc định thêm mọi external health indicator** như `db` hoặc `redis` chỉ vì chúng tồn tại trong health tổng hợp. Đây là lựa chọn để tránh cascading failures. Nếu business thực sự không thể phục vụ khi một dependency chết, có thể thêm indicator được chọn vào readiness group.

## 6. Đưa readiness/liveness lên cùng cổng của ứng dụng

Spring Boot có thể chạy Actuator trên cổng management riêng như:

~~~properties
server.port=8080
management.server.port=9090
~~~

Một probe tới `:9090/actuator/health/readiness` có thể UP **trong khi** connector `:8080` bão hòa, firewall cổng ứng dụng lỗi hoặc request pipeline không hoạt động. Management context/cổng riêng có thể dùng infrastructure khác, nên false positive hoàn toàn có thể xảy ra.

Để giảm sai lệch, Spring Boot hỗ trợ:

~~~properties
management.endpoint.health.probes.enabled=true
management.endpoint.health.probes.add-additional-paths=true
~~~

Tạo `/livez` và `/readyz` trên **main application port** trong mô hình embedded web server, ngoài các health group routes qua Actuator management port. Có thể cấu hình `additional-path` riêng cho group tùy phiên bản; tránh chọn path trùng Controller hiện hữu.

### Một số điều vẫn không được kiểm tra

Probe trả UP ở main port chứng minh request đã đi qua một phần cùng HTTP infrastructure, nhưng không bảo đảm:

- Mọi Servlet/controller route còn hoạt động.
- Database pool còn đủ connection dưới peak load.
- Người dùng giữ được session/CSRF sau rolling deploy.
- JSP compile, WebSocket/SSE hoặc file upload thành công.
- Tomcat `currentThreadsBusy` không đang gần limit.
- p95/p99 latency vẫn đạt SLO khi concurrency tăng.

Vì vậy nên có readiness rẻ và ổn định, một số synthetic functional checks riêng, kết hợp metrics/alerts. **Đừng nhét toàn bộ load test hoặc truy vấn SQL nặng vào mỗi liveness/readiness probe**.

## 7. Tạo một HealthIndicator riêng cho readiness

Ứng dụng có thể có điều kiện sẵn sàng ngoài lifecycle mặc định, ví dụ đã nạp routing table, feature catalog hoặc schema/serializer tương thích phiên bản session hiện còn trong store. Spring Boot hỗ trợ `HealthIndicator` tùy biến. Ví dụ dùng một cờ trạng thái do thành phần khác cập nhật:

~~~java
package com.example.shop.monitoring;

import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("shopReady")
public class ShopReadyHealthIndicator implements HealthIndicator {
    private final AtomicBoolean initializationComplete =
            new AtomicBoolean(false);

    // Chỉ lifecycle coordinator đáng tin cậy gọi method này.
    public void markInitialized() {
        initializationComplete.set(true);
    }

    public void beginDraining() {
        initializationComplete.set(false);
    }

    @Override
    public Health health() {
        return initializationComplete.get()
                ? Health.up().build()
                : Health.outOfService()
                        .withDetail("reason", "initializing-or-draining")
                        .build();
    }
}
~~~

Đây là **ví dụ riêng về indicator**, chưa có lifecycle coordinator. Nếu không gọi `markInitialized()` sau khi startup thành công, readiness sẽ trả `OUT_OF_SERVICE` mãi. Trong thực tế, nên dùng một thành phần quản lý state được kiểm thử thay vì để bất kỳ HTTP request nào được phép đổi readiness.

Gộp indicator vào **readiness group**, không gắn vào liveness:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: "readinessState,shopReady"
~~~

Chú ý khi chỉ định `include`: nhóm mới chỉ gồm các indicators liệt kê. Cần có `readinessState` nếu muốn giữ nguyên tín hiệu từ `ApplicationAvailability`, và các tên khác phải khớp HealthIndicator bean IDs thật. Nếu thêm `db`, `redis`, `diskSpace` vào readiness, đó là thay đổi **policy** có thể khiến toàn bộ replicas đồng loạt bị đánh not-ready khi một dependency chung lỗi.

### Readiness indicator nên nhanh và có deadline

Một `HealthIndicator` chạy đồng bộ có thể chiếm request thread trên Tomcat. Không nên:

- Quét bảng database hàng triệu records mỗi 5 giây.
- Gọi một HTTP API ngoài không timeout.
- Ghi file/transaction chỉ để kiểm tra health.
- Thực hiện migrations hay cố sửa state khi nhận probe.
- Sử dụng một global lock khiến chính health endpoint làm request chính bị block.

Tốt hơn là giữ **kết quả kiểm tra** ở một state cache do startup/reconciliation logic cập nhật theo nhịp kiểm soát, hoặc dùng check rất nhẹ có timeout, đồng thời đo tuổi của dữ liệu cache. Nếu indicator có bug và luôn UP, một readiness endpoint chỉ trở thành vật trang trí; cần test failure injection trên staging.

## 8. ApplicationAvailability và sự kiện chuyển trạng thái

Spring Boot quản lý `ApplicationAvailability` và phát các `AvailabilityChangeEvent` khi lifecycle chuyển trạng thái. Ứng dụng có thể đọc trạng thái hiện tại, ví dụ:

~~~java
import org.springframework.boot.availability.ApplicationAvailability;
import org.springframework.boot.availability.LivenessState;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.stereotype.Service;

@Service
public class AvailabilitySnapshot {
    private final ApplicationAvailability availability;

    public AvailabilitySnapshot(ApplicationAvailability availability) {
        this.availability = availability;
    }

    public boolean acceptingTraffic() {
        return availability.getReadinessState()
                == ReadinessState.ACCEPTING_TRAFFIC;
    }

    public boolean live() {
        return availability.getLivenessState()
                == LivenessState.CORRECT;
    }
}
~~~

Chỉ số `acceptingTraffic()` phản ánh **state mà Boot biết**, không thay thế chính endpoint HTTP trên connector hoặc thực hiện synthetic transaction.

Khi ứng dụng có quy trình drain được điều phối, có thể phát sự kiện:

~~~java
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.ApplicationContext;

public final class DrainCoordinator {
    private final ApplicationContext context;

    public DrainCoordinator(ApplicationContext context) {
        this.context = context;
    }

    public void stopNewTraffic() {
        AvailabilityChangeEvent.publish(
                context, ReadinessState.REFUSING_TRAFFIC);
    }
}
~~~

Đây là một **fragment của coordinator**, không phải service shutdown hoàn chỉnh: không tự được Spring Boot gọi khi người vận hành drain backend, không chờ in-flight requests và không shutdown Tomcat. Release controller/lifecycle hook cần gọi đúng lúc; tránh xây endpoint public cho phép bất kỳ người dùng nào trigger `stopNewTraffic()`.

### Spring Boot shutdown và readiness

Spring Boot có thể chuyển readiness thành `REFUSING_TRAFFIC` trong shutdown lifecycle. Nếu bật graceful shutdown, embedded Tomcat có thể ngừng chấp nhận request mới và để request đang chạy hoàn thành trong giai đoạn được cấu hình. Nhưng trạng thái này **không thay đổi tức thời trên mọi proxy/EndpointSlice/LB** và không bảo đảm WebSocket/SSE hoặc job dài sẽ kết thúc trước deadline.

Điều quan trọng là **thứ tự**: đánh not-ready/cho drain ở gateway, chờ routing propagation và in-flight metrics, rồi shutdown có grace period. Nếu chỉ gọi `System.exit(0)` hoặc kill process khi endpoint vừa báo 503, một phần traffic cũ vẫn có thể tới node.

## 9. Kubernetes probes: startup, liveness, readiness

Với executable JAR dùng embedded Tomcat, có thể cấu hình Kubernetes gọi **main port** `/livez` và `/readyz` đã bật trong phần trước:

~~~yaml
# Fragment trong Deployment.spec.template.spec; không phải manifest đầy đủ.
containers:
  - name: shop
    image: registry.example.test/shop:release-2026-11-28
    ports:
      - name: http
        containerPort: 8080
    startupProbe:
      httpGet:
        path: /livez
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 30
    livenessProbe:
      httpGet:
        path: /livez
        port: http
      periodSeconds: 15
      timeoutSeconds: 2
      failureThreshold: 3
    readinessProbe:
      httpGet:
        path: /readyz
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 2
~~~

`registry.example.test` là image placeholder. Các giá trị 5/15/30 chỉ minh họa phải được chọn từ startup distribution, SLO và tài nguyên cụ thể. Đừng dùng `startupProbe` quá ngắn khiến JVM bị restart mãi khi startup chậm hợp lệ, nhưng cũng đừng để node lỗi treo hàng chục phút mà không cảnh báo.

| Probe | Kubernetes thường làm gì khi liên tục fail? | Ý nghĩa |
|---|---|---|
| Startup | Không chạy liveness/readiness cho tới khi startup thành công; có thể restart nếu quá budget | Ứng dụng có thể cần thời gian khởi tạo |
| Liveness | Restart container theo failureThreshold | Chỉ dùng cho lỗi khó tự phục hồi trong process |
| Readiness | Loại Pod khỏi danh sách endpoints eligible cho Service traffic | Giảm traffic mới mà không restart container |

### Chú ý path khi deploy WAR

Nếu một Spring Boot WAR chạy tại Context `/shop` trong external Tomcat, URL có thể là `/shop/actuator/health/readiness`, **không phải** `/readyz` ở server root. Một external Tomcat có nhiều WAR còn có nhiều readiness endpoints. Kubernetes probe phải gọi path/port đúng của workload được deploy; cần cấu hình release trên staging và kiểm tra 200/503 thật, không copy nguyên fragment embedded JAR sang WAR.

### readiness=false không thay graceful drain

- Service/Ingress có thời gian propagate thay đổi endpoints.
- Keep-alive connections/HTTP2 streams có thể sống tiếp.
- WebSocket/TCP connections đã mở không được “chuyển nóng” sang Pod khác.
- Sticky sessions và session store là vấn đề riêng.
- `terminationGracePeriodSeconds` chỉ cấp thời gian shutdown; không bảo đảm application ngừng tạo side effects sau deadline.

Vì vậy cần định nghĩa cả **maxUnavailable, maxSurge, PodDisruptionBudget, preStop/termination, idempotency và session affinity** theo chiến lược availability của hệ thống.

## 10. Tomcat metrics cần MBean registry ở embedded server

Spring Boot tự cấu hình Micrometer JVM metrics, nhưng các metrics dành riêng cho Tomcat lấy từ **Tomcat JMX/MBean registry**. Ở **embedded Tomcat**, registry thường tắt mặc định để giảm overhead. Muốn thu metric `tomcat.*` qua auto-configuration:

~~~properties
server.tomcat.mbeanregistry.enabled=true
~~~

hoặc:

~~~yaml
server:
  tomcat:
    mbeanregistry:
      enabled: true
~~~

Việc bật property này **không đồng nghĩa bật JMX remote qua mạng**, cũng không mở cổng 1099. Nó làm embedded Tomcat đăng ký các MBeans để Micrometer/Tomcat binder có thể lấy thông tin ở JVM. Remote JMX exposure là một cấu hình bảo mật khác, không nên bật công khai chỉ để scrape metrics.

### Những nhóm metric Tomcat phổ biến

| Meter name dạng Micrometer | Ý nghĩa | Điều cần lưu ý |
|---|---|---|
| `tomcat.threads.busy` | Số worker threads đang xử lý | Có thể khác số JVM platform threads |
| `tomcat.threads.current` | Threads đang tồn tại trong executor/pool được expose | Phụ thuộc connector và tên MBean |
| `tomcat.threads.config.max` | Max threads cấu hình khi thuộc tính áp dụng | Shared Executor/virtual threads có semantics khác |
| `tomcat.connections.current` | Connections đang mở trong Connector nếu binder hỗ trợ | Một connection không luôn tương đương một request |
| `tomcat.connections.config.max` | Giới hạn connections config | Không thay thread pool headroom |
| `tomcat.global.request` | Counter cho requests trên request processor | Phải kiểm tra bộ nhãn/type của binder |
| `tomcat.global.error` | Counter errors của Tomcat | Không đồng nghĩa mọi lỗi nghiệp vụ/HTTP 4xx |
| `tomcat.sessions.active.current` | Số active HttpSessions của một Manager khi binder tìm thấy | Không là toàn bộ sessions của mọi WAR nếu app registry riêng |
| `tomcat.sessions.active.max` | Mức active sessions tối đa được ghi nhận | Không nhất thiết là `maxActiveSessions` hard limit |
| `tomcat.sessions.created/expired/rejected` | Session lifecycle cumulative counters | Counter có thể reset khi restart |

Tên trong bảng phản ánh các **meter families thường gặp**, không cam kết mỗi phiên bản Boot/Micrometer/Tomcat đều expose mọi meter. Chẳng hạn `tomcat.sessions.*` có thể thiếu nếu ứng dụng chưa tạo Servlet Context/Manager phù hợp hoặc binder không tìm được Manager; một số gauges khác có thể không có với virtual-thread executor.

### Đặc biệt: `tomcat.threads.busy` khác `jvm.threads.live`

~~~text
JVM live platform threads    = 340
Tomcat current threads       = 200
Tomcat busy threads          = 198
DB connection pool active    = 30 / 30
CPU process                  = 35%
HTTP p99                     = 4.5 s
~~~

Ví dụ giả định này gợi ý request workers đang chờ DB pool hoặc external I/O dù CPU thấp. Tăng `server.tomcat.threads.max` ngay có thể chỉ làm request chờ nhiều hơn. Cần xem DB wait time, request queue, thread dumps và tracing trước.

**Không lấy JVM ThreadMXBean để đếm virtual threads Java 21.** Khi dùng virtual threads executor, Micrometer cần binder/JFR/JDK-specific metrics riêng, và `maxThreads` không còn cùng ý nghĩa như pool platform threads truyền thống.

## 11. Cách kiểm tra Tomcat meter có được xuất thật không

Trên môi trường lab có Actuator `metrics` được bảo vệ:

~~~bash
# URLs dùng localhost lab; nếu server có auth, dùng credentials qua vault.
curl --fail-with-body --silent \
  http://127.0.0.1:8080/actuator/metrics

# Ví dụ meter names, chỉ có dữ liệu nếu binder đã đăng ký.
curl --fail-with-body --silent \
  http://127.0.0.1:8080/actuator/metrics/tomcat.threads.busy

curl --fail-with-body --silent \
  http://127.0.0.1:8080/actuator/metrics/tomcat.sessions.active.current
~~~

Một response tương tự (giả định):

~~~json
{
  "name": "tomcat.threads.busy",
  "measurements": [
    {"statistic": "VALUE", "value": 7.0}
  ],
  "availableTags": [
    {"tag": "name", "values": ["http-nio-8080"]}
  ]
}
~~~

Nếu meter trả 404, không kết luận ngay Tomcat không chạy. Cần kiểm tra:

1. Spring Boot app có thực sự dùng **Tomcat**, hay đang dùng Jetty/Undertow/Netty?
2. Đây là **embedded** Tomcat hay external standalone WAR?
3. `server.tomcat.mbeanregistry.enabled=true` đã được áp đúng profile/release với embedded Tomcat chưa?
4. Actuator dependency có mặt, `metrics` được expose và auth có cho phép không?
5. Tomcat MBeans đã được đăng ký trong JVM, có Connector/Manager tương ứng không?
6. Metric đã được filter/disable qua `management.metrics.enable.*` hoặc MeterFilter chưa?
7. App có đang gọi sai port/context path/proxy route không?
8. Bản Micrometer có đổi tên/thêm tags cho meter đó không?

### Actuator metric names và Prometheus names khác nhau

Trong `/actuator/metrics`, dùng **tên Micrometer có dấu chấm**, ví dụ `jvm.memory.max`. Trong `/actuator/prometheus`, Prometheus registry chuẩn hóa theo naming convention, thường đổi dấu chấm sang dấu gạch dưới và thêm hậu tố đơn vị/counter:

~~~text
Micrometer:
  tomcat.threads.busy
  jvm.memory.used
  http.server.requests

Prometheus (ví dụ, tùy version/type):
  tomcat_threads_busy_threads
  jvm_memory_used_bytes
  http_server_requests_seconds_count
  http_server_requests_seconds_sum
~~~

Không chuyển tên bằng cách tự động thay dấu chấm rồi đoán hậu tố. **Xem output thực tại `/actuator/prometheus`** trước khi viết PromQL hoặc alert; Micrometer naming, base units, tags và histogram options thay đổi theo bản.

## 12. Metrics JVM, HTTP, DB và Tomcat cần xem cùng nhau

Các metrics không thuộc Tomcat vẫn rất quan trọng để tìm bottleneck:

| Nhóm Micrometer | Ví dụ | Diễn giải |
|---|---|---|
| JVM heap | `jvm.memory.used/max/committed` | Tổng heap/non-heap theo memory pool/area |
| JVM GC | `jvm.gc.pause`, allocation/promotion nếu có | Pause/event, cần xem p95/p99 và after-GC live set |
| JVM threads | `jvm.threads.live/daemon/peak` | Platform threads, không bao gồm mọi virtual threads |
| Process/system | `process.cpu.usage`, `system.cpu.usage`, uptime | JVM CPU và node CPU, không phải cgroup throttling đầy đủ |
| Tomcat | `tomcat.threads.*`, `tomcat.connections.*`, `tomcat.sessions.*` | Connector/Executor và session Manager |
| HTTP server | `http.server.requests` | Route-level RPS, latency, status/outcome |
| DB pool | `jdbc.connections.active/idle/max`, `hikaricp.*` | Connection saturation và wait/pool activity |
| Application | `application.started.time`, `application.ready.time` | Startup và readiness durations |
| Security/business | Login failures, cart errors, payment errors | Correctness vượt ngoài JVM metrics |

**Một source quan sát không thể giải thích mọi vấn đề.** Nếu HTTP p99 tăng và Tomcat busy threads gần max nhưng GC ổn, xem database/external service. Nếu active sessions tăng cùng Old Gen live set, xem session attributes/TTL. Nếu container bị `OOMKilled` dù `jvm.memory.used` không quá cao, xem RSS/cgroup, Metaspace, direct buffers và native thread stacks.

### Application metrics trong multi-WAR Tomcat

Actuator của `/shop` có thể expose HTTP timers chỉ cho những request đi qua Spring MVC của `/shop`. Servlet filters/valves và các WAR khác không nhất thiết được ghi theo cùng metric. Tomcat `GlobalRequestProcessor` metric đo tầng connector có thể bao toàn bộ webapps. Tránh so hai counters như thể phải bằng nhau byte-for-byte.

Tương tự, nếu một Tomcat đang phục vụ nhiều Context, không cộng `jvm.memory.used` của từng WAR — tất cả có thể phản ánh cùng JVM, dẫn tới double counting.

## 13. Prometheus: scrape, histogram và dashboard

Để Prometheus lấy metrics, ứng dụng cần `micrometer-registry-prometheus` và endpoint `prometheus` được phép truy cập trên **mạng quan sát**. Mẫu cấu hình phía Prometheus:

~~~yaml
# Trích từ prometheus.yml ở staging, không phải cấu hình bảo mật đầy đủ.
scrape_configs:
  - job_name: "shop-spring-boot"
    metrics_path: "/actuator/prometheus"
    scrape_interval: 15s
    static_configs:
      - targets:
          - "10.20.0.11:8080"
          - "10.20.0.12:8080"
        labels:
          service: "shop"
          environment: "staging"
~~~

IPs là ví dụ, không yêu cầu app có hai địa chỉ đó. Khi mỗi pod/container có IP biến động, dùng Kubernetes service discovery/ServiceMonitor/PodMonitor tương ứng thay vì danh sách tĩnh. Khi WAR có context path `/shop`, `metrics_path` có thể phải là `/shop/actuator/prometheus`; với management port riêng dùng port/path đúng.

### Rủi ro khi scrape qua public load balancer

Nếu Prometheus chỉ scrape một VIP load-balanced và LB đổi backend mỗi lần, time series `jvm.*`/`tomcat.*` có thể nhảy giữa JVMs; cumulative counters cũng reset bất ngờ theo node, gây biểu đồ sai. **Hãy scrape từng JVM/pod riêng** qua endpoint được bảo vệ, gắn `instance`/`pod`/`release` và không cho client Internet truy cập metrics.

Trong một Tomcat host có nhiều WAR, quyết định nơi xuất container/JVM metrics để tránh lặp. Với Spring Boot app A và B chia sẻ một JVM, hai ứng dụng có thể cùng xuất `jvm.*`, làm trùng thời gian quan sát khi query sum. Phân loại metrics theo cấp **process** hay **application**.

### Các truy vấn PromQL minh họa

Tất cả truy vấn dưới đây giả định metric names/tags thực tế tương thích; kiểm tra tại `/actuator/prometheus` trước khi dùng.

**Requests/second theo instance:**

~~~promql
sum by (instance) (
  rate(http_server_requests_seconds_count{uri!~"/actuator.*|/livez|/readyz"}[5m])
)
~~~

**Tỷ lệ HTTP 5xx:**

~~~promql
100 * sum by (instance) (
  rate(http_server_requests_seconds_count{status=~"5..",uri!~"/actuator.*|/livez|/readyz"}[5m])
) / clamp_min(
  sum by (instance) (
    rate(http_server_requests_seconds_count{uri!~"/actuator.*|/livez|/readyz"}[5m])
  ),
  0.001
)
~~~

Với một hệ thống không dùng status label dạng `"500"`/`"503"` mà dùng `outcome`, điều chỉnh theo series đã expose. Denominator cần cùng tập traffic với numerator; hai phía trong ví dụ đã áp cùng filter exclusions để tránh trộn probe traffic với user-facing APIs. `clamp_min` tránh chia 0 nhưng giá trị khi traffic ít phải được trình bày là không đủ mẫu, không “dịch vụ khỏe 100%”.

**Tomcat thread utilization:**

~~~promql
100 *
tomcat_threads_busy_threads
/
clamp_min(tomcat_threads_config_max_threads, 1)
~~~

Chỉ có ý nghĩa với connector/thread pool expose được cả hai gauges, cùng labels và max thread semantics phù hợp. Khi dùng shared Executor hoặc virtual threads, không tùy tiện áp ngưỡng 90% theo metric `maxThreads` của Connector vốn có thể không điều khiển executor thực.

**Heap usage theo instance:**

~~~promql
sum by (instance) (
  jvm_memory_used_bytes{area="heap"}
)
~~~

Muốn tính phần trăm heap max, phải kiểm tra `max` của pool hợp lệ và tử/mẫu cùng scope; một số memory pools có `max=-1` hoặc không xác định. Đừng chia cho mẫu số âm hay cộng hai exporter của cùng JVM.

### HTTP p99 cần histogram buckets

Một Micrometer timer có `_sum` và `_count` chỉ giúp tính **mean duration**, không đủ để suy p99. Muốn query:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, instance) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

phải có `_bucket` histogram series thực. Để bật histogram cho một meter đã định nghĩa, có thể cân nhắc cấu hình theo tài liệu phiên bản:

~~~properties
# Chỉ minh họa; kiểm tra lại naming trong Spring Boot release đang dùng.
management.metrics.distribution.percentiles-histogram.http.server.requests=true
~~~

Histogram làm tăng số time series và chi phí scrape/storage. Chọn buckets/SLO boundaries theo latency objectives, tránh bật cho mọi meter có nhiều tag. Khi tính p99 toàn service từ histogram, cộng **buckets** rồi tính quantile — không lấy trung bình p99 từng pod.

## 14. Dashboard Tomcat/Spring Boot tối thiểu

Một dashboard giúp on-call trả lời **server có sẵn sàng không**, **người dùng bị ảnh hưởng không**, **giới hạn ở đâu**:

| Khu vực | Biểu đồ/giá trị | Đọc kèm để tránh hiểu sai |
|---|---|---|
| Release & availability | Số Ready replicas, version, restarts, transition time | Rollout/drain, lỗi ứng dụng |
| HTTP | RPS, 4xx/5xx, p50/p95/p99, inflight nếu có | Theo URI template, status, instance |
| Tomcat workers | busy/current/max, connection count, queued requests nếu có | DB wait, CPU, servlet async |
| Sessions | active, created, expired, rejected | Session TTL, logout, Old Gen |
| JVM | heap used/committed/max, GC pause, threads, Metaspace | RSS/cgroup OOM, JFR/GC logs |
| Dependencies | DB active/idle/max, connection wait, outbound HTTP latency | Worker thread blocking |
| Observability health | Prometheus scrape up, exporter errors, gaps | Mất metric không phải giá trị 0 |
| Business | Login success, cart/checkout errors, idempotency mismatches | Correctness sau rollout |

### Dashboard nên drill-down theo node/Context

Nếu `busyThreads` của A là 195/200 nhưng B chỉ 30/200, xem sticky sessions, load balancer weights, connections/WebSockets và application specific traffic; một tổng `225/400` trông bình thường nhưng A có thể timeout. Nếu nhiều WAR chia sẻ pool, cần phân biệt metrics container với request metrics từng WAR để tìm Context gây tải.

### Chọn alert theo SLO, không chỉ heap %

- **Ready replicas thấp hơn N-1 capacity:** phục vụ đang mong manh khi một node tiếp tục lỗi.
- **Readiness flapping:** một node liên tục UP/DOWN, kiểm tra dependency và timeout chính probe.
- **Tomcat busy/max duy trì cao cùng HTTP p99 tăng:** nghi queue, DB pool wait hoặc blocking Servlet.
- **GC pause p99 tăng cùng request latency:** cần JFR/GC logs, live-set after GC.
- **HTTP 5xx, lỗi phiên hoặc login failures tăng sau release:** canary rollback gate.
- **Tomcat sessions rejected tăng:** kiểm tra `maxActiveSessions`, tạo session ngoài ý muốn, capacity.
- **Prometheus scrape `up=0` nhưng app vẫn trả response:** exporter/ACL/mTLS mismatch hoặc management endpoint lỗi.

Ngưỡng/sustain duration phải từ baseline/load test, không dùng số tuyệt đối cho mọi JVM. Một chỉ số CPU thấp không bảo đảm Tomcat còn khả năng xử lý nếu request đang bị block ở external services.

## 15. Tùy chỉnh Micrometer: meter naming, tags và tính bền vững

Micrometer là API thu metrics; Actuator giúp Boot auto-bind. Tên metric/nội dung metric phụ thuộc **đối tượng đo**:

- **Gauge:** giá trị hiện tại như busy threads, sessions active, heap used.
- **Counter:** tổng sự kiện từ lúc process start như sessions created hoặc request count; chỉ số này thường reset khi restart.
- **Timer/DistributionSummary:** đếm, tổng thời gian/lượng và histogram tùy cấu hình.
- **Long-task timer:** đo công việc đang chạy dài nếu workload phù hợp.

### Ví dụ metric nghiệp vụ

Một service có thể ghi count giao dịch xử lý thành công:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Service;

@Service
public class OrderMetrics {
    private final Counter ordersSucceeded;

    public OrderMetrics(MeterRegistry registry) {
        this.ordersSucceeded = Counter.builder("shop.orders.succeeded")
                .description("Number of successful order transactions")
                .tag("source", "web")
                .register(registry);
    }

    public void recordCommittedOrder() {
        // Chỉ gọi SAU khi biết giao dịch đã commit thành công.
        ordersSucceeded.increment();
    }
}
~~~

Đoạn code chỉ minh họa pattern instrumentation, **không** giải quyết exactly-once transactions. Nếu service tăng counter trước khi DB commit, dashboard có thể báo thành công dù giao dịch rollback. Với yêu cầu kiểm toán, cần durable business events/outbox chứ không chỉ in-process counter.

### Kiểm soát cardinality

Nên dùng tags ít biến thể như `service`, `instance`, `environment`, `outcome`, `method`, `uri` ở dạng template (`/orders/{id}`). Không dùng:

- Session ID, JWT, cookie, CSRF token.
- User ID/email/IP cá nhân.
- Full raw URL path với hàng triệu ID hoặc query parameters.
- Exception stack trace, SQL query string.
- Thread name/connection ID thay đổi liên tục cho mọi sample.

Nếu tạo một time series cho mỗi request hoặc user, Prometheus có thể bị cardinality explosion, mất bộ nhớ và giảm hiệu năng giám sát.

### Dùng `MeterFilter`/Observations có chủ đích

Khi cần đặt quy tắc tag hoặc loại bỏ meter, dùng Micrometer `MeterFilter`/Spring Observation configuration theo version đã chọn. Cẩn thận khi xóa metric: các dashboards/alerts có thể mất tín hiệu thay vì ứng dụng thực sự khỏe hơn. Cần có contract về tên, labels và ownership giữa app team và SRE.

## 16. Lưu lượng probe cũng ảnh hưởng metrics

Kubelet thường gọi liveness/readiness mỗi vài giây, Prometheus scrape mỗi 10–30 giây. Nếu bạn tính RPS hoặc lỗi từ toàn bộ `http.server.requests` nhưng không phân biệt routes, một ứng dụng có business traffic thấp có thể bị probe chiếm phần lớn mẫu.

~~~text
Business requests:  10 requests/min
Readiness probes:  12 requests/min
Liveness probes:    4 requests/min
Metrics scrapes:    4 requests/min
-------------------------------
Total HTTP events:  30 requests/min
~~~

Các số chỉ minh họa; với nhiều Pod và probe/lb ở nhiều tầng, số requests health có thể còn lớn hơn. Cần xác nhận các endpoint Actuator có được ghi vào cùng `http.server.requests` hay không trong phiên bản/instrumentation thực tế. Sau đó dùng label theo route để phân loại hoặc cấu hình Observation filter phù hợp.

### Cảnh báo giả từ probe

Khi một node đang drain, readiness 503 có thể **đúng chủ đích**; nếu tính 503 này vào alert “user-facing HTTP 5xx” mà không tách đường probe, một rollout an toàn tạo alert liên tục. Nhưng cũng không được lọc mọi 503 vô điều kiện, vì các API nghiệp vụ thực sự trả 503 phải được phát hiện.

### Kiểm tra phản hồi trực tiếp

~~~bash
# Trên máy có quyền kiểm tra private endpoint.
curl -i --max-time 3 http://127.0.0.1:8080/livez
curl -i --max-time 3 http://127.0.0.1:8080/readyz
curl -i --max-time 3 http://127.0.0.1:8080/actuator/health
~~~

Cần xác minh **HTTP code** và thời gian trả lời, không chỉ JSON body có chữ `UP`. Cũng phải test public LB path/Host/TLS bằng client thật khi cần, vì localhost request bỏ qua proxy, WAF và TLS termination.

## 17. Bảo mật Actuator và cổng quản trị

Actuator chứa nhiều endpoint cực kỳ nhạy cảm nếu được expose:

| Endpoint | Rủi ro |
|---|---|
| `health` với details | Tiết lộ dependency names, internal hostnames, trạng thái nhạy cảm |
| `info` | Có thể lộ version/git/build metadata nếu cấu hình rộng |
| `metrics`/`prometheus` | Lộ traffic patterns, JVM sizing, backend identities |
| `env`/`configprops` | Có thể lộ config nội bộ, dù có sanitization |
| `beans`/`mappings` | Lộ topology class và application routes |
| `threaddump` | Stack traces, class names, internal addresses/requests |
| `heapdump` | Có thể chứa password, session tokens và dữ liệu người dùng |
| `loggers` | Thay logger level nếu cho phép write; ảnh hưởng volume và khả năng lộ dữ liệu |
| `shutdown` | Dừng service nếu được bật và caller có quyền |

### Exposure không phải authentication

Cấu hình:

~~~properties
management.endpoints.web.exposure.include=health,metrics,prometheus
~~~

chỉ xác định endpoints được route qua HTTP, **không tự xác thực người gọi**. Phải thiết kế network ACL/Private Service/Ingress rules, Spring Security authorization, mTLS hoặc monitoring gateway cho production. Không route `/actuator/prometheus` từ public load balancer chỉ vì Prometheus cần scrape.

Nếu Spring Security được dùng:

- Khi tự khai báo `SecurityFilterChain`, phải quản lý explicit security cho Actuator paths thay vì dựa vào default auto-security behavior.
- Đặt quyền read-only/role monitoring riêng; không cấp quyền management/admin cho tài khoản chỉ scrape.
- Đảm bảo `/livez`/`/readyz` vẫn truy cập được từ kubelet/LB theo network policy nhưng không public diagnostics.
- Không gộp health probe credentials vào cùng quyền deploy/DB admin.
- Cân nhắc `management.server.address` để bind vào private interface khi dùng management port riêng ở deployment hỗ trợ.

### Spring Boot 4 có thể điều khiển access riêng

Trong các bản Spring Boot mới hỗ trợ management endpoint access policy, có thể giới hạn `read-only` hoặc `none` bằng `management.endpoint.<id>.access` và `management.endpoints.access.*`, ngoài danh sách exposure. Khi nâng từ Boot 3.x sang 4.x, kiểm tra properties đã thay đổi và xác minh endpoint thực sự có thể truy cập theo role/port/method yêu cầu.

**Không sao chép một “mọi endpoint đều được exposure” profile từ staging sang production.** Đặc biệt `heapdump`, `threaddump`, `env`, `loggers`, `mappings`, `configprops`, `shutdown` cần chính sách tách biệt, audit, rate limits và TLS.

### Heap dump không phải dữ liệu log thông thường

Heap dumps có thể chứa toàn bộ `HttpSession` attributes, credentials, người dùng và token. Nếu cần phân tích OOME qua Actuator/JDK, ưu tiên thu trong môi trường có quyền giới hạn, lưu vào vùng mã hóa, có retention, và tránh download qua HTTP public. Không bật `heapdump` chỉ vì muốn có thêm metric.

## 18. Graceful shutdown và readiness trong rolling deployment

Khi rolling một Spring Boot service nhúng Tomcat, readiness phải giúp LB tránh gửi traffic mới tới instance sắp dừng, còn graceful shutdown dành thời gian cho các requests đang xử lý. Spring Boot hỗ trợ:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s

management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
~~~

`server.shutdown=graceful` là cấu hình minh họa rõ chủ đích; ở Spring Boot 3.x cần kiểm tra mặc định của release đang dùng, còn các tài liệu Spring Boot 4.x mới ghi graceful shutdown được bật mặc định cho embedded web servers được hỗ trợ. `timeout-per-shutdown-phase` cấp thời gian cho một shutdown phase, **không có nghĩa hệ thống sẽ hoàn thành mọi streaming/WebSocket/request dài trong 30 giây**.

### Một quy trình triển khai đúng thứ tự

~~~mermaid
sequenceDiagram
    participant Ops as Release controller
    participant LB as LB / Kubernetes Service
    participant A as Spring Boot + Tomcat A
    participant B as Spring Boot + Tomcat B
    participant U as Client

    Ops->>A: Bắt đầu drain / readiness từ chối traffic
    A-->>LB: Readiness 503 hoặc EndpointSlice terminating
    LB->>B: Chọn B cho request mới
    U->>A: Một request cũ vẫn in-flight
    A-->>U: Hoàn thành request trong grace window nếu có thể
    Ops->>A: SIGTERM / stop application context
    A-->>Ops: Đã shutdown
    Ops->>A: Deploy/start release mới
    A-->>LB: /readyz 200 sau init
    LB->>A: Trả traffic lại theo policy
~~~

Trình tự ở đây là ý tưởng vận hành, không phải guarantee của từng Ingress. Thời gian truyền EndpointSlice/health state và connection reuse có thể khiến một số requests cũ vẫn tới instance trong giai đoạn drain; cần **quan sát in-flight requests, timeout và grace period** thực tế.

### Session ảnh hưởng rolling như thế nào?

Nếu Spring Boot lưu `HttpSession` trong Tomcat local `StandardManager`, khi A bị thay bằng Pod mới session ở A có thể mất; LB còn node B không đồng nghĩa B có state của A. Có thể dùng sticky session để giảm việc đổi node lúc bình thường, nhưng muốn giữ phiên khi A chết phải thiết kế Tomcat replication hoặc external session store (ví dụ Spring Session) **và kiểm thử serialization/compatibility** trong cửa sổ mixed-version.

Khi two releases dùng cùng Redis/JDBC session store, R2 phải đọc được data R1; nếu rollback về R1 thì R1 có thể phải đọc data R2 ghi. Không được cho rằng Actuator readiness `UP` chứng minh tự động compatibility của serialized objects/auth tokens.

### POST đang xử lý khi node bị kill

Một POST có thể đã commit đơn hàng trong DB nhưng LB chưa nhận response. Nếu proxy retry sang node khác, có nguy cơ **duplicate order/payment**. Phải dùng idempotency keys/unique constraints/business deduplication; không bật retry non-idempotent bừa bãi chỉ để giảm 502/504 lúc deploy.

## 19. Actuator trong external Tomcat WAR: lưu ý vận hành

Một WAR Spring Boot thường kế thừa `SpringBootServletInitializer` (theo hướng dẫn đóng gói WAR cho release tương ứng), dùng Servlet API do Tomcat container cung cấp và được triển khai qua Context path. Actuator ở trong Spring context của WAR, không quản lý vòng đời toàn bộ Tomcat host.

### Khác biệt đáng chú ý

| Vấn đề | WAR trên external Tomcat |
|---|---|
| URL probe | Ví dụ `/shop/actuator/health/readiness`, phải tính Context |
| Main connector | Do standalone Tomcat `server.xml`/Executor quản lý |
| `server.tomcat.mbeanregistry.enabled` | Property embedded không thay cấu hình Registry của Tomcat standalone |
| Multiple WAR | Mỗi WAR có health/application metrics; container/JVM chung |
| Restart | Redeploy WAR hoặc restart Tomcat là hai thao tác khác nhau |
| `server.shutdown` | Không kiểm soát external container giống embedded server |
| JMX Tomcat | MBeans có thể do container expose, cần kiểm soát attach/exporter |
| Servlet/Tomcat API | Jakarta `jakarta.servlet.*` và WAR dependencies phải khớp version |
| Spring Security | WAR path/management endpoints cần được bảo vệ trong chính Context |

Một deployment có thể muốn **node readiness** (toàn Tomcat host) và **application readiness** (Context `/shop`) riêng:

~~~text
Tomcat host A:
  /shop/actuator/health/readiness  -> shop WAR có sẵn sàng?
  /billing/actuator/health/readiness -> billing WAR có sẵn sàng?

Node-level Connector metrics:
  Catalina MBeans / monitor agent -> Tomcat host có bận, lỗi, hết threads?
~~~

LB route `/shop` và `/billing` có thể dùng các pools/health checks khác nhau. Nếu chỉ check `/shop`, không được tuyên bố `/billing` đã healthy. Ngược lại, nếu chỉ check Tomcat Manager server status, một WAR có thể chưa deploy/failed initialization trong khi Engine vẫn nhận requests.

### Micrometer/Tomcat metrics trong external container

Đừng đặt `server.tomcat.mbeanregistry.enabled=true` trong WAR rồi nghĩ đó là cách duy nhất để Tomcat standalone có MBeans. MBean registry của standalone Tomcat đã có lifecycle và configuration của container; có thể quan sát qua JMX exporter/management agent riêng và kết hợp app-level Micrometer metrics.

Khi đăng ký binder trong một WAR tới MBeans của container, phải phân biệt:

- Application meter registry bị hủy khi WAR redeploy.
- Connector MBeans tồn tại ở mức JVM/Engine.
- Tên ObjectName phụ thuộc Host, Service, Connector, app Context.
- Hai WAR xuất cùng container MBeans sẽ tạo **duplicate samples** nếu aggregation không đúng.
- Classloader/webapp lifecycle có thể để lại listeners/threads/metrics nếu cleanup không đúng.

Một mô hình hiệu quả có thể là: Spring Actuator expose HTTP/business/health per WAR, còn một JMX exporter chạy **mỗi Tomcat JVM** lấy Connector/session MBeans, GC/threads, và hệ thống giám sát ghép bằng `instance`/`context` labels có kiểm soát.

## 20. Khi ứng dụng Spring Boot không dùng Tomcat

Spring Boot có thể chạy với Jetty, Undertow (tùy release) hoặc Reactor Netty (WebFlux), không nhất thiết Tomcat. Vì vậy, một service có `spring-boot-starter-actuator` và `/actuator/health` hợp lệ **không chứng minh** nó đang chạy trên Tomcat.

### Kiểm tra runtime

- Startup logs/`ServletWebServerApplicationContext` và dependency list cho biết embedded server provider.
- JMX `Catalina:type=ThreadPool,...`/Servlet Tomcat MBeans chỉ có nếu Tomcat thật được dùng và MBean registry đăng ký.
- `tomcat.*` không xuất nếu service dùng Netty/Jetty; khi đó dùng metric families tương ứng.
- Tomcat-specific properties dưới `server.tomcat.*` không có tác dụng ở web server khác.
- Spring WebFlux có thể chạy trên Reactor Netty mặc định, dù lớp ứng dụng vẫn dùng Actuator.

Không chẩn đoán “Tomcat busy threads thiếu” khi ứng dụng thực chất chạy Reactor Netty event loop. Cần xác minh runtime trước khi chọn metric, tuning và runbook.

## 21. Bốn tình huống chẩn đoán từ production

### Tình huống A — Readiness UP nhưng API trả 504

~~~text
/readyz                           200
/actuator/health                 UP
HTTP /api/orders p99             8.0 s
Tomcat busy threads              197 / 200
Hikari active connections        30 / 30
Hikari pending connections       tăng
Process CPU                      35%
~~~

Giả thuyết: workers đang block chờ DB hoặc downstream; readiness không kiểm tra **capacity under load**. Bước xác minh:

1. So thời điểm tăng `tomcat.threads.busy`, DB wait và HTTP p99.
2. Xem thread dump/JFR/trace để xác định stack chờ.
3. Kiểm tra query slow, connection leaks/long transactions và pool max.
4. Tối ưu SQL/downstream, timeout, concurrency/backpressure.
5. Đánh giá có nên đưa một overload/queue-saturation signal có hysteresis vào readiness không; **không tự động trả 503 tức thì vì một spike 1 giây**.

Đừng tăng maxThreads gấp 5 hoặc restart tất cả pods chỉ vì CPU chưa cao.

### Tình huống B — DB outage khiến mọi Pod restart liên tục

Ai đó đã đưa DB connectivity vào `liveness`. Khi database lỗi tạm, liveness trả `DOWN` cho mọi node; kubelet restart tất cả, mỗi pod startup lại tạo connections, làm DB càng quá tải.

Khắc phục:

- Loại external DB indicator ra khỏi liveness; để liveness theo `LivenessState`/internal unrecoverable failure.
- Nếu DB thiết yếu, quyết định readiness policy với alert và fallback rõ ràng; không mặc định đưa DB vào mọi probe.
- Dùng circuit breaker/connection timeout hợp lý, theo dõi DB recovery.
- Thử failure injection trên staging và kiểm chứng không có restart storm.

### Tình huống C — Không thấy `tomcat.*` dù `jvm.*` vẫn có

Thường là embedded Tomcat MBean registry chưa bật, metric không được binder đăng ký hoặc runtime không phải Tomcat. Xác minh:

~~~properties
server.tomcat.mbeanregistry.enabled=true
management.endpoints.web.exposure.include=health,metrics,prometheus
~~~

Sau restart trong lab, kiểm tra `/actuator/metrics` và Tomcat MBeans; nếu vẫn không có, xem auto-configuration, dependency version, meter filter, security và app context. **Không bật remote JMX bằng cấu hình không xác thực** để chữa missing metric.

### Tình huống D — Pod OOMKilled trong khi Actuator heap used còn thấp

Actuator `jvm.memory.used` không bao trùm toàn bộ process RSS/cgroup memory. Ngoài heap còn có Metaspace, code cache, thread stacks, direct buffers và native allocations. Nếu cgroup limit chạm trước `-Xmx`, kubelet có thể thấy OOMKilled ngay cả khi heap used còn thấp.

Điều tra:

- Process RSS/cgroup limit, container memory usage và node-level memory pressure.
- ThreadCount/Tomcat Connector concurrency, direct/mapped buffers, Metaspace.
- JFR/GC logs, NMT nếu được bật từ JVM startup và có quyền.
- Thời điểm memory spike so với sessions, uploads và deploy.

Không gọi đây là “heap leak” khi chưa có bằng chứng retained object graph; tăng `-Xmx` khi thiếu native headroom có thể làm tình trạng tệ hơn.

### Tình huống E — Canary release mới healthy nhưng login thất bại

R2 bootstrap tốt, `/readyz=200` và `jvm.*` bình thường, nhưng requests với `JSESSIONID` từ R1 đến R2 bị redirect login hoặc CSRF 403. Lý do có thể là session store format, security context, signing key, cookie path/SameSite hoặc route suffix không tương thích.

Vì vậy:

- Readiness không tự xác nhận **data/session compatibility**.
- Canary synthetic tests cần dùng **session tạo ở R1**, rồi gửi vào R2 với cùng cookie.
- Có alert về forced re-login, CSRF failures, deserialization exceptions và cart/draft mismatch.
- Không rollback blind nếu R2 đã ghi data mà R1 không đọc được; cần compatibility gate và kế hoạch roll-forward.

## 22. Thực hành staging: xem probe thực sự quyết định routing

Mục tiêu bài thực hành là làm rõ `health`, `liveness`, `readiness` và metrics — không chỉ thấy một URL trả `200`.

### Chuẩn bị

- Một Spring Boot app dùng embedded Tomcat, Actuator và Prometheus registry trên một JDK được release hỗ trợ.
- Một môi trường staging có thể khởi động lại, Kubernetes namespace riêng hoặc LB lab.
- Routes `/livez` và `/readyz` trên main port và `/actuator/metrics` ở network riêng.
- Một HealthIndicator như `ShopReadyHealthIndicator`, có lifecycle coordinator/feature flag **được xác thực và chỉ bật trên staging**.
- Prometheus scrape theo từng Pod/JVM, có Grafana/dashboard hoặc biểu đồ tương đương.
- Một endpoint nghiệp vụ giả có thể tạo controlled latency/load mà không ghi data thật.

### Bước A — Kiểm tra lifecycle

1. Khởi động app; quan sát thời gian port 8080 mở và `application.ready.time`.
2. Trong lúc startup, readiness chưa UP hoặc route chưa phục vụ; liveness có thể chưa phản hồi nếu server chưa chạy.
3. Đợi application ready, xác nhận `/livez` và `/readyz` đều 200.
4. Dùng lifecycle coordinator lab đặt `shopReady=false`, xác nhận readiness về 503 trong khi liveness vẫn 200.
5. Khôi phục `shopReady=true` và kiểm tra LB/Kubernetes đưa node vào endpoints theo threshold.

**Không gắn endpoint HTTP public có thể đặt shopReady=false**. Nếu muốn test, dùng flag qua deployment config được quản lý hoặc test-only internal hook có auth và audit.

### Bước B — Quan sát Tomcat MBeans

1. Khi embedded Tomcat `mbeanregistry.enabled=false`, ghi danh sách `tomcat.*` hiện có.
2. Bật property đúng profile và restart staging.
3. Kiểm tra `/actuator/metrics` có thêm các `tomcat.threads.*` và/hoặc `tomcat.sessions.*` phù hợp.
4. Tạo tải và session test có kiểm soát, đối chiếu gauges với JMX.
5. Giảm tải, xác minh `busyThreads` giảm và sessions có thể vẫn tồn tại theo TTL.
6. Restart app để thấy cumulative counters reset; verify PromQL `rate()` xử lý reset đúng.

### Bước C — Phân biệt success của probe và error của người dùng

1. Cho `shopReady=true`, chứng minh `/readyz=200`.
2. Dùng dependency giả tăng latency của một endpoint nghiệp vụ lên 1–3 giây.
3. Quan sát p99 của `http.server.requests` và `tomcat.threads.busy`.
4. Không thay liveness từ UP sang DOWN chỉ vì endpoint chậm; xác định root cause.
5. Thêm alert latency/dependency phù hợp, test khi load tăng.

### Bước D — Tách management port

1. Trong môi trường **embedded lab**, đặt `management.server.port=9090` và ứng dụng `server.port=8080`.
2. Bảo vệ 9090 và không đưa 9090 vào public LB.
3. Xác nhận `/actuator/health` ở management port và `/readyz` ở main port.
4. Mô phỏng failure hoặc overload trên app port và xem có trường hợp management port vẫn trả UP.
5. Viết kết luận vì sao readiness main port quan trọng hơn management-only check trong kiểu deployment này.

### Bước E — Rolling và graceful shutdown

1. Triển khai hai replicas, cùng WAR/JAR version và test state.
2. Dùng LB/Kubernetes thay một replica; quan sát readiness/draining và in-flight traffic.
3. Kiểm tra `terminationGracePeriodSeconds` đủ so với `timeout-per-shutdown-phase` và thời gian propagation.
4. Test keep-alive, POST có idempotency, session affinity, WebSocket reconnect nếu ứng dụng có.
5. Ghi số HTTP 5xx, p99, session loss và RTO thực tế.
6. Không tuyên bố “zero downtime” chỉ vì readiness không fail trong khi request nghiệp vụ bị mất.

## 23. Runbook khi Actuator/health hoặc Tomcat metrics có vấn đề

### 23.1. Probe trả 404 hoặc bị timeout

1. Xác nhận ứng dụng **đã cài Actuator** và Context deploy hoàn tất.
2. Xác nhận route: `/actuator/health/readiness`, `/readyz` hay `/shop/actuator/health/readiness`.
3. Kiểm tra `management.server.port`, `server.port`, management base path, WAR Context và Ingress path rewrite.
4. Kiểm tra `management.endpoint.health.probes.enabled`, additional paths và HealthIndicator group.
5. Phân biệt **404** route không tồn tại, **401/403** bị security chặn, **503** không ready, **connection refused** và **timeout**.
6. Nếu có management port riêng, kiểm tra cả app port và management port; không suy từ một port sang port còn lại.
7. Kiểm tra Tomcat Connector/Executor, threadsBusy, GC pause, CPU throttling và SSL/TLS/Host headers.

Nếu `/readyz` không phản hồi trong vài giây do Tomcat worker pool bị block, readiness có thể không được kubelet đánh healthy — đây là tín hiệu **tầng HTTP thực tế** cần chẩn đoán, không phải lý do tắt readiness để node vẫn nhận traffic.

### 23.2. Health UP nhưng request latency vượt SLO

1. Xem p95/p99 của business routes; loại probe traffic khỏi số liệu người dùng.
2. Xem `tomcat.threads.busy/current/config.max`, keep-alive connections và request queue nếu có.
3. So sánh `jvm.gc.pause`, Old Gen live set, CPU, RSS và cgroup throttling.
4. Xem Hikari/`jdbc.connections.active`, DB wait times, SQL slow logs và outbound HTTP timers.
5. Dùng tracing/JFR/thread dumps có kiểm soát để tìm blocking/deadlocks.
6. Cân nhắc backpressure, query optimization, timeout policy hoặc scaling với DB headroom; không tăng `maxThreads` mù quáng.

### 23.3. Health DOWN do dependency chung, toàn bộ replicas bị loại

1. Xác định indicator nào ảnh hưởng readiness/liveness.
2. Nếu **liveness** phụ thuộc DB/cache/broker chung, thay policy để tránh restart storm.
3. Nếu **readiness** làm tất cả nodes not-ready, xác nhận application có chế độ degraded hay phải trả lỗi có kiểm soát.
4. Kiểm tra DB service thật sự, DNS/network/tls/auth và connection pool; không giả định mọi JVM đều hỏng.
5. Nếu global outage, cân nhắc maintenance/503 response ở edge và incident escalation thay vì bypass health checks không có kiểm soát.
6. Sau phục hồi, để các nodes vào pool dần; theo dõi connection storm và load skew.

### 23.4. Metrics biến mất sau khi nâng Spring Boot

1. Xem **release trước/sau** và migration guide cho endpoint access, metric naming và dependencies.
2. Kiểm tra Actuator starter, Micrometer registry và management exposure.
3. Kiểm tra embedded Tomcat MBean registry và JMX MBeans thực tế.
4. Kiểm tra `management.metrics.enable.*`/MeterFilter và security filter chains.
5. So sánh output `/actuator/metrics` (Micrometer names) và `/actuator/prometheus` (Prometheus convention).
6. Kiểm tra exporters, service discovery, scrape path, TLS/mTLS và Prometheus `up`.
7. Cập nhật dashboard/alert nếu tên series thay đổi; không gọi metric missing là hệ thống khỏe.

### 23.5. Actuator endpoint bị truy cập ngoài ý muốn

1. Cô lập ở ingress/network policy và bảo vệ secrets/credentials nếu có bằng chứng lộ dữ liệu.
2. Xác định những endpoints đã expose, HTTP methods, auth roles và nguồn truy cập.
3. Kiểm tra access logs có bị ghi bearer/session token hay không.
4. Không xóa toàn bộ evidence trước khi bảo đảm forensic/retention.
5. Thu hẹp exposure; áp Spring Security/mTLS/network ACL và audit; không chỉ đổi URL base path.
6. Kiểm tra lại từ mạng không tin cậy rằng `metrics`, `heapdump`, `env`, `threaddump` và `shutdown` không thể truy cập khi không được phép.

## 24. Quy trình triển khai Actuator theo hướng an toàn

Một quy trình đưa Actuator/Tomcat metrics lên production nên tách ba loại thay đổi:

| Loại thay đổi | Mục tiêu | Kiểm tra trước rollout |
|---|---|---|
| Bổ sung Actuator/registry | Expose health và metrics | Compatibility của BOM/Boot/Micrometer, CPU/memory overhead |
| Thêm health groups/probes | Điều khiển routing/restart | Failure injection, 200/503 policy, startup/drain |
| Mở Tomcat MBean metrics | Theo dõi connector/session | Có Tomcat thật, MBean names, đúng scope/process |

### Giai đoạn A — Inventory

- Ghi Spring Boot, Spring Framework, Micrometer, Tomcat, JDK versions.
- Xác định executable JAR hay WAR external container; ghi `server.port`/management port/Context path.
- Xác định service đang có JMX exporter/Prometheus registry nào để tránh double count.
- Xác định load balancer/Ingress và chính sách readiness/liveness hiện tại.
- Xác định users/roles cần xem health/metrics và exposure boundaries.

### Giai đoạn B — Thử nghiệm

- Bật Actuator chỉ trên staging/namespace riêng, dùng configuration/profile đã review.
- Xác minh `/actuator/health` cùng `/livez`/`/readyz` tại main port.
- Tạo sự cố dependency giả, xác minh readiness lẫn liveness không phản ứng sai.
- Bật `server.tomcat.mbeanregistry.enabled=true` nếu embedded Tomcat và cần `tomcat.*`.
- Kiểm tra series/time units/tags, counter resets và HTTP response histogram.
- Benchmark overhead khi scrape theo chu kỳ dự kiến, không chỉ khi không có traffic.

### Giai đoạn C — Canary

1. Deploy một node/Pod với Actuator config mới.
2. Verify readiness routing và service SLO không xấu đi.
3. Xác minh Prometheus scrape từng node; không đi qua LB phân phối random.
4. So Tomcat busy/session metrics với JMX hoặc thread dumps trên canary để xác định semantics.
5. Kiểm tra dashboards, alerts và auth/ACL từ monitoring plane.
6. Quan sát ít nhất một vòng deploy/restart hoặc traffic spike theo kế hoạch.

### Giai đoạn D — Production và vận hành

- Tăng rollout theo batches và N-1 capacity, giữ rollback.
- Theo dõi startup/ready durations, unexpected restarts, session loss, p99 và Tomcat saturation.
- Thực hiện least-privilege security cho Actuator, bảo vệ heap/JFR dumps và credential rotation.
- Có runbook cho 404/401/403/503, missing metrics, OOMKilled và busyThreads.
- Khi nâng Boot/Micrometer, chạy compatibility tests cho metrics/health contract giống tests của HTTP API.

## 25. Các câu hỏi kiểm tra hiểu bài

**1. `/actuator/health=UP` có nghĩa Tomcat có đủ threads phục vụ HTTP không?**

Không. `health` là tổng hợp những indicators đã cấu hình; có thể không đo connector saturation, request queue, p99 latency hoặc DB wait. Cần `tomcat.*`, `http.server.requests`, DB metrics và SLO dashboards.

**2. Khi database tạm lỗi, có nên đánh liveness DOWN cho tất cả Pods?**

Thông thường không. Liveness nhằm phát hiện lỗi nội bộ không tự phục hồi để restart; shared database outage không được xử lý bằng restart mọi JVM. Readiness có thể xét dependency thiết yếu nhưng phải cân nhắc cascading failures.

**3. Vì sao `/actuator/health/readiness` trên cổng 9090 có thể gây đánh giá sai?**

Nếu 9090 là management context riêng, nó có thể phục vụ request trong khi app Connector 8080 lỗi hoặc pool/route chính không hoạt động. Thường cần probe trên `/readyz` ở main port, đồng thời giám sát business routes.

**4. Đã có `jvm.memory.used` thì `tomcat.threads.busy` có cần thiết không?**

Có. JVM memory không thể cho biết request workers đã bị bão hòa vì SQL/network blocking. `tomcat.threads.busy` giúp xác định saturation ở container; vẫn phải so với DB pool và latency.

**5. Bật `server.tomcat.mbeanregistry.enabled=true` có mở remote JMX công khai không?**

Không. Nó bật đăng ký Tomcat MBeans ở embedded server để binder có thể đọc. Remote JMX cần cấu hình riêng và phải được bảo vệ.

**6. Lấy tổng `jvm.memory.used` của hai WAR trên cùng Tomcat có đúng không?**

Thường không. Hai WAR có thể export cùng một JVM memory usage. Cần scrape/aggregate theo process và tránh double-count.

**7. Một readiness group có `db` bắt đầu trả 503 khi DB chung lỗi, có nên tăng `failureThreshold` lên rất cao để “che lỗi” không?**

Không chỉ che bằng timeout. Cần quyết định policy degraded operation, tách liveness, circuit breaker, alerts và phương án edge khi toàn bộ pool mất dependency.

**8. Prometheus chỉ có `http_server_requests_seconds_sum`/`_count`, có tính p99 chính xác được không?**

Không. Đó là cumulative duration và count, giúp tính mean/rate. Để tính distribution quantiles cần histogram buckets hoặc event/tracing data thích hợp; không lấy average làm p99.

**9. Nếu Actuator `metrics` trả 404, có phải Tomcat không chạy?**

Không. Endpoint có thể chưa expose, security chặn, sai context path/management port hoặc binder không đăng ký. Phải kiểm tra lớp HTTP/exposure/routing trước.

**10. Trong rolling deployment, readiness UP chứng minh HttpSession sống qua failover chưa?**

Chưa. Session availability và schema compatibility phụ thuộc Manager/replication/external store, cookie affinity, serialization và tests thực tế. Readiness chỉ là tín hiệu nhận traffic theo contract được cấu hình.

## 26. Checklist production: Actuator, readiness và Tomcat metrics

- [ ] Xác nhận ứng dụng thực sự dùng Tomcat, không chỉ Spring Boot Actuator.
- [ ] Xác định JAR embedded hay external WAR, các Context paths và management ports.
- [ ] Dùng dependencies Spring Boot/Micrometer/Tomcat tương thích với BOM/JDK.
- [ ] Chỉ expose những Actuator endpoints cần thiết; không bật `include=*` công khai.
- [ ] Bảo vệ `metrics`/`prometheus`/JMX bằng network ACL, auth/mTLS/role phù hợp.
- [ ] Không expose `heapdump`, `threaddump`, `env`, `shutdown` qua public ingress không kiểm soát.
- [ ] `/actuator/health` không trả sensitive details cho user không được ủy quyền.
- [ ] Liveness chỉ phụ thuộc internal recoverability, không check DB chung theo cách gây restart storm.
- [ ] Readiness chứa `readinessState` và đúng business-critical indicators với timeout hợp lý.
- [ ] Probe health không tự tạo session, thực hiện migrations hoặc gọi dependency đắt tiền.
- [ ] Health check có ý nghĩa phân biệt 200/503/401/403/404/timeout.
- [ ] Nếu management port riêng, có `/livez`/`/readyz` trên main port hoặc giải pháp tương đương.
- [ ] Kubernetes startup/liveness/readiness probes có failureThreshold/period/timeout test thực.
- [ ] Có chính sách drain/graceful shutdown, LB routing propagation và in-flight requests.
- [ ] `server.tomcat.mbeanregistry.enabled=true` chỉ áp khi embedded Tomcat và thực sự cần MBeans.
- [ ] Các metric `tomcat.*` hiện diện; đã xác minh names/tags/units trên app đang chạy.
- [ ] Không nhầm `tomcat.threads.busy` với tất cả JVM/virtual threads.
- [ ] Các chỉ số session/Tomcat MBeans được hiểu đúng theo Context/Manager/shared Executor.
- [ ] Theo dõi thêm `jvm.*`, `process.*`, `http.server.requests`, DB pool và business metrics.
- [ ] Prometheus scrape theo từng instance/pod, không scrape random qua public LB.
- [ ] Không cộng trùng JVM/container metrics từ nhiều WAR chạy chung process.
- [ ] HTTP p95/p99 dùng histogram/event data phù hợp; không dùng mean thay p99.
- [ ] Filters/labels không làm mất error routes hoặc gây high-cardinality từ session/user IDs.
- [ ] Dashboard có drill-down per instance, release, Context/Connector và deployment annotations.
- [ ] Alerts gắn với SLO, readiness replica count, Tomcat saturation, JVM memory/GC và upstream bottlenecks.
- [ ] Missing metrics/scrape errors được cảnh báo, không tự mặc định giá trị 0.
- [ ] Có staging failure injection cho startup, DB outage, GC pause, thread/DB pool saturation.
- [ ] Có session compatibility tests khi canary/rolling/rollback, không chỉ check readiness.
- [ ] Có runbook 404/401/403/503, probe timeout, OOMKilled, missing Tomcat metrics và Actuator exposure.
- [ ] Ghi versioned config, artifact hash, authorized owners, rollback steps và tài liệu tham khảo.

## Kết luận

Spring Boot Actuator giúp vận hành Tomcat theo hai cấp: **trạng thái ứng dụng có thể phục vụ** và **số đo về hiệu năng/sức khỏe container**. Health tổng hợp không thay liveness, readiness không đồng nghĩa liveness, và một endpoint UP trên management port riêng không bảo đảm Connector phục vụ người dùng hoạt động. Với Kubernetes hoặc load balancer, hãy dùng readiness để quyết định routing, liveness để phát hiện lỗi không tự phục hồi, startup probe cho ứng dụng khởi động lâu và graceful drain để bảo vệ những requests còn đang xử lý.

Đối với monitoring, **Tomcat metrics cần được kết nối đúng với MBean registry**, đặc biệt ở embedded Tomcat nơi `server.tomcat.mbeanregistry.enabled=true` giúp Micrometer thu `tomcat.*`. Song song, phải theo dõi JVM/GC, HTTP latency/errors, database pool, session và các business metrics; hiểu đúng metric scope khi nhiều WAR chia sẻ một JVM; bảo vệ Actuator endpoints khỏi truy cập không phép. Chỉ khi **probes, metrics, logs, traces và kiểm thử failover/canary** cùng chứng minh hệ thống đáp ứng SLO thì quyết định cho nhận traffic mới hoặc khôi phục một instance mới thật sự có cơ sở.

## Tài liệu tham khảo

- [Spring Boot 4.x — Actuator Endpoints, Health Groups và Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Boot 3.5 — Actuator Endpoints và Kubernetes Probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html)
- [Spring Boot — Metrics, JVM, Tomcat, HTTP và Prometheus](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot — Observability và Common Tags](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [Spring Boot — Embedded Web Servers và Tomcat MBean Registry](https://docs.spring.io/spring-boot/4.0/how-to/webserver.html)
- [Spring Boot — Monitoring and Management over HTTP](https://docs.spring.io/spring-boot/reference/actuator/monitoring.html)
- [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html)
- [Spring Boot — Traditional Deployment as a WAR](https://docs.spring.io/spring-boot/how-to/deployment/traditional-deployment.html)
- [Micrometer — Apache Tomcat Metrics Instrumentation](https://docs.micrometer.io/micrometer/reference/reference/tomcat.html)
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html)
- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 11 — HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — Manager Component, Session metrics](https://tomcat.apache.org/tomcat-11.0-doc/config/manager.html)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Pod Lifecycle and Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
