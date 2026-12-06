# Dựng Prometheus, Spring Boot, Node Exporter, Grafana và Alertmanager bằng Compose

## 1. Mục tiêu của dự án thực hành tổng hợp

Bạn có một dịch vụ Spring Boot và muốn tự dựng hệ thống quan sát gồm **năm container**. Người vận hành cần thấy ứng dụng đang xử lý bao nhiêu requests/s, bao nhiêu lỗi 5xx, độ trễ HTTP; Linux host còn bao nhiêu tài nguyên; và khi lỗi tăng, cảnh báo có đi từ Prometheus tới Alertmanager và một webhook thử nghiệm hay không.

Bài thuộc chương **Thực hành tổng hợp**, với đề bài **“Dựng Prometheus, Spring Boot, Node Exporter, Grafana và Alertmanager bằng Compose”** trong module `OBSERVABILITY_METRICS_PROMETHEUS`. Các phần của module liên quan gồm mô hình metric/time series, scrape, discovery/relabeling, PromQL, rules, TSDB, dashboard và kiểm soát hiệu năng/cardinality. `SPECIAL_NOTE` được giao rỗng.

### 1.1. Năm thành phần và trách nhiệm

| Thành phần | Vai trò | Endpoint/đầu ra cần kiểm tra |
| --- | --- | --- |
| Spring Boot + Micrometer | Xử lý HTTP, phát metrics, nhận webhook lab | `/api/work`, `/actuator/prometheus`, `/alerts` |
| Prometheus | Scrape metrics, lưu TSDB, query PromQL, evaluate alerts | `/targets`, `/api/v1/query`, `/api/v1/rules` |
| Node Exporter | Xuất Linux CPU, memory, filesystem metrics | `node-exporter:9100/metrics` |
| Grafana | Provision datasource/dashboard và visualize | `127.0.0.1:3000` |
| Alertmanager | Nhận alerts, grouping/routing, gửi webhook lab | `127.0.0.1:9093` |

### 1.2. Kết quả mong đợi

Sau khi **người học tự chạy** lab:

1. `docker compose ps` hiển thị 5 services đang chạy.
2. `/actuator/prometheus` có metric nghiệp vụ `demo_requests_total` và latency histogram.
3. Prometheus có 4 scrape jobs: Spring Boot, Node Exporter, Prometheus self và Alertmanager.
4. `up` của các targets khỏe bằng 1.
5. Grafana có datasource `prometheus-lab` và dashboard `demo-compose-overview`.
6. Tạo workload lỗi làm rule `DemoHighErrorRatio` firing; Alertmanager nhận và gửi webhook `/alerts` khi Spring Boot vẫn hoạt động.
7. Tắt Spring Boot làm `up{job="spring-app"}=0`; alert `SpringAppDown` có thể firing; **webhook vào app đã chết không thể nhận** — một giới hạn được kiểm chứng có chủ đích.
8. Người học có runbook kiểm tra lỗi cổng, DNS, scrape, Grafana, alerts và rollback.

**Giới hạn STEP 4:** worker chỉ ghi nội dung vào Markdown được giao. Các lệnh/lab được trình bày để người học tự thực hiện, không phải kết quả worker đã chạy. Vòng Content QA chuyên môn STEP 6 nằm ở giai đoạn khác.

## 2. Sơ đồ kiến trúc và phụ thuộc quan trọng

```mermaid
flowchart LR
    CLIENT["Người học / curl"] -->|"GET /api/work"| APP["spring-app:8080<br/>Micrometer / Actuator"]
    PROM["prometheus:9090<br/>TSDB + PromQL + rules"] -->|"GET /actuator/prometheus"| APP
    PROM -->|"GET /metrics"| NODE["node-exporter:9100"]
    PROM -->|"self-scrape"| PROM
    PROM -->|"GET /metrics"| AM["alertmanager:9093"]
    GRAF["grafana:3000"] -->|"PromQL HTTP API"| PROM
    PROM -->|"firing alerts"| AM
    AM -->|"POST /alerts"| APP
```

### 2.1. Hai đường riêng: metrics và alerts

**Đường metrics:** Spring Boot/Node Exporter expose → Prometheus scrape → TSDB → Grafana query. **Đường alerts:** Prometheus rule evaluation → pending/firing → Alertmanager route/group → webhook.

`up=1` không có nghĩa một alert đã được gửi. Alert firing trong Prometheus không chứng minh Alertmanager receiver đã nhận.

### 2.2. Phụ thuộc vòng cố ý của webhook lab

Để giữ đúng năm services, Spring Boot sẽ nhận webhook của Alertmanager ở `POST /alerts`. Điều này đủ để chứng minh gửi notification cho một alert tỷ lệ lỗi **khi app còn sống**.

Khi app chết, Alertmanager có thể nhận `SpringAppDown` nhưng **không thể chuyển webhook vào ứng dụng đã chết**. Đây là thiết kế **chỉ để học**, không dùng production. Trong production cần một receiver độc lập như hệ thống trực ca, một staging webhook sink riêng hoặc một dịch vụ alerting ở failure domain khác, kèm giám sát Watchdog/dead-man switch.

### 2.3. Phạm vi Compose

Compose minh họa Docker networking, filesystem mounts, process, storage và PromQL trên một host; không tự đại diện cho Kubernetes Operator, HA đa vùng, service mesh, long-term storage hoặc production security.

## 3. Điều kiện chuẩn bị

| Hạng mục | Yêu cầu |
| --- | --- |
| Docker | Engine/Desktop hoạt động và có `docker compose` v2 |
| Host | Khuyến nghị Linux; CPU/RAM/disk đủ chạy 5 services và Maven build |
| Ports | Host 3000, 8080, 9090, 9093 chưa bị chiếm |
| Internet | Có thể pull images và Maven dependencies; offline cần mirror/cache |
| Tools | Shell Bash/WSL; `docker`, `curl`; `jq` tùy chọn |
| Quyền | Chỉ triển khai trên máy lab được cấp phép, không phải production |

```bash
docker version
docker compose version
docker info
```

### 3.1. Docker Desktop không phải native Linux host metrics

Node Exporter có thể đọc host Linux kernel/procfs khi được bind mount đúng. Nhưng Docker Desktop trên Windows/macOS thường chạy Linux VM: `node_cpu_seconds_total`, `node_memory_MemAvailable_bytes` có thể mô tả **VM Linux**, không phải CPU/RAM native Windows/macOS. Với Windows host cần Windows exporter thích hợp.

### 3.2. Giao tiếp trong Docker network

| Service | Container port | Host publish |
| --- | ---: | --- |
| `spring-app` | 8080 | `127.0.0.1:8080` |
| `prometheus` | 9090 | `127.0.0.1:9090` |
| `node-exporter` | 9100 | Không publish |
| `grafana` | 3000 | `127.0.0.1:3000` |
| `alertmanager` | 9093 | `127.0.0.1:9093` |

DNS `spring-app` hoặc `prometheus` chỉ được phân giải từ container trong cùng Compose network. Browser host dùng `127.0.0.1`. Bên trong Grafana, `localhost:9090` là **Grafana container**, không phải Prometheus.

### 3.3. Chỉ publish local ports

Tất cả host port mapping của bài gắn `127.0.0.1` để giảm vô tình expose API cho mạng ngoài. Điều đó chưa thay HTTPS, authentication và firewall của production.

## 4. Cấu trúc thư mục dự án

```text
prometheus-compose-lab/
├── compose.yaml
├── .env
├── .env.example
├── .gitignore
├── spring-app/
│   ├── Dockerfile
│   ├── pom.xml
│   └── src/main/
│       ├── java/com/example/observability/
│       │   ├── DemoMetricsApplication.java
│       │   └── DemoController.java
│       └── resources/application.yml
├── prometheus/
│   ├── prometheus.yml
│   ├── rules/demo.rules.yml
│   └── tests/demo.test.yml
├── alertmanager/
│   └── alertmanager.yml
└── grafana/
    ├── provisioning/
    │   ├── datasources/prometheus.yml
    │   └── dashboards/dashboards.yml
    └── dashboards/demo-overview.json
```

### 4.1. Tạo thư mục mới

```bash
mkdir -p prometheus-compose-lab
cd prometheus-compose-lab
mkdir -p spring-app/src/main/java/com/example/observability
mkdir -p spring-app/src/main/resources
mkdir -p prometheus/rules prometheus/tests alertmanager
mkdir -p grafana/provisioning/datasources grafana/provisioning/dashboards
mkdir -p grafana/dashboards
```

Không chạy các lệnh tạo/ghi file trong một cấu hình production có sẵn.

### 4.2. `.gitignore`

```gitignore
.env
*.log
spring-app/target/
.idea/
.vscode/
.DS_Store
```

### 4.3. `.env.example`

```dotenv
GRAFANA_ADMIN_PASSWORD=replace-with-a-unique-local-password
```

```bash
cp .env.example .env
# Dùng editor đổi giá trị trong .env trước khi chạy Compose.
```

Không commit `.env`. Mật khẩu này chỉ đủ cho local lab; production dùng secret manager, tài khoản/permissions, TLS và mạng riêng.

### 4.4. Phiên bản minh họa

Các ví dụ dưới đây dùng Spring Boot `3.5.16`, Java `21`, Maven builder `3.9.11-eclipse-temurin-21`, Prometheus `v3.5.0`, Node Exporter `v1.9.1`, Grafana `12.1.1` và Alertmanager `v0.28.1`. Chúng là **baseline cố định để học**, không tuyên bố mới nhất hoặc đã chạy được trên mọi architecture. Xác minh tags/digests và cập nhật security patches theo release policy khi triển khai thật; không dùng `latest` cho reproducibility.

## 5. File Compose hoàn chỉnh: năm dịch vụ trên một mạng riêng

Lưu `compose.yaml` tại root dự án:

```yaml
name: prometheus-compose-lab

services:
  spring-app:
    build:
      context: ./spring-app
      dockerfile: Dockerfile
    image: local/spring-metrics-demo:0.1.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:8080:8080"
    networks:
      - monitoring

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=2d
      - --web.listen-address=0.0.0.0:9090
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./prometheus/rules:/etc/prometheus/rules:ro
      - ./prometheus/tests:/etc/prometheus/tests:ro
      - prometheus-data:/prometheus
    networks:
      - monitoring

  node-exporter:
    image: quay.io/prometheus/node-exporter:v1.9.1
    restart: unless-stopped
    pid: host
    command:
      - --path.rootfs=/host
      - --path.procfs=/host/proc
      - --path.sysfs=/host/sys
    volumes:
      - /:/host:ro,rslave
    expose:
      - "9100"
    networks:
      - monitoring

  alertmanager:
    image: prom/alertmanager:v0.28.1
    restart: unless-stopped
    command:
      - --config.file=/etc/alertmanager/alertmanager.yml
      - --storage.path=/alertmanager
      - --web.listen-address=0.0.0.0:9093
    ports:
      - "127.0.0.1:9093:9093"
    volumes:
      - ./alertmanager/alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro
      - alertmanager-data:/alertmanager
    networks:
      - monitoring

  grafana:
    image: grafana/grafana:12.1.1
    restart: unless-stopped
    environment:
      GF_SECURITY_ADMIN_USER: admin
      GF_SECURITY_ADMIN_PASSWORD: "${GRAFANA_ADMIN_PASSWORD:?Set GRAFANA_ADMIN_PASSWORD in .env}"
      GF_USERS_ALLOW_SIGN_UP: "false"
    ports:
      - "127.0.0.1:3000:3000"
    volumes:
      - grafana-data:/var/lib/grafana
      - ./grafana/provisioning:/etc/grafana/provisioning:ro
      - ./grafana/dashboards:/var/lib/grafana/dashboards:ro
    networks:
      - monitoring

networks:
  monitoring:
    driver: bridge

volumes:
  prometheus-data:
  alertmanager-data:
  grafana-data:
```

### 5.1. Giải thích từng phần

- `build.context` trỏ source Spring Boot; Dockerfile có multi-stage build.
- `ports: "127.0.0.1:HOST:CONTAINER"` chỉ expose ra loopback của host. Node Exporter dùng `expose` và không publish host port.
- Bind mounts cấu hình có `:ro`, giảm khả năng process vô tình sửa source config.
- Named volumes giữ Prometheus TSDB, Alertmanager local state và Grafana database qua `docker compose down` bình thường.
- `--storage.tsdb.retention.time=2d` chỉ để giới hạn retention lab; không dùng để ước lượng production disk.
- Tất cả services nằm trên bridge network `monitoring`, có Docker DNS bằng service name.
- Không khai báo `depends_on` vì Prometheus có thể retry scrape khi app chưa ready và Grafana retry datasource. Một vài lần scrape ban đầu `up=0` là chấp nhận được.

### 5.2. `depends_on` không đồng nghĩa readiness

Nếu muốn chặn startup theo readiness, thêm healthcheck thực sự trong dependency và dùng `depends_on.condition: service_healthy`. Compose short-form chỉ chờ container *started*. Không đặt `curl` vào healthcheck của image không chứa curl hoặc vào `node-exporter` nếu image không có shell.

### 5.3. Named volumes và lệnh dọn dữ liệu

`docker compose down` sẽ dừng/xóa containers và network nhưng thường giữ named volumes; `docker compose down -v` xóa cả volumes project, **mất TSDB và Grafana state lab**. Chỉ chạy `-v` khi muốn xóa dữ liệu và đã xác minh project/volumes đúng.

### 5.4. Node Exporter mount host là quyền nhạy cảm

`pid: host` cùng `/:/host:ro,rslave` cho exporter đọc Linux host namespaces/filesystem. Nó không phải một config an toàn mặc định cho multi-tenant production. Đang dùng bridge network nên một số network collectors có thể phản ánh namespace container, không nhất thiết host; Docker Desktop thường phản ánh Linux VM, không phản ánh OS vật lý. Trên host có giới hạn bind mount, có thể cần biến thể Compose phù hợp thay vì cố chạy đặc quyền trên Windows/macOS.

### 5.5. Không có cloud/backend ngoài

Bài không cần Kubernetes, Grafana Cloud, remote_write, SMTP, PagerDuty hay external webhook sink. Điều này giúp lab làm việc offline ở runtime sau khi đã tải dependencies/images; nhưng **không** chứng minh HA, external alert delivery hoặc long-term storage.

## 6. Spring Boot: Maven `pom.xml`

Lưu `spring-app/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.16</version>
    <relativePath/>
  </parent>

  <groupId>com.example</groupId>
  <artifactId>demo-metrics</artifactId>
  <version>0.0.1-SNAPSHOT</version>
  <name>demo-metrics</name>

  <properties>
    <java.version>21</java.version>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
      <groupId>io.micrometer</groupId>
      <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-maven-plugin</artifactId>
      </plugin>
    </plugins>
  </build>
</project>
```

### 6.1. Vì sao cần ba dependencies?

- `spring-boot-starter-web`: HTTP endpoints để tạo requests và nhận webhook lab.
- `spring-boot-starter-actuator`: endpoint quản lý/health và Micrometer auto-configuration.
- `micrometer-registry-prometheus`: đưa metrics từ Micrometer sang Prometheus exposition format; không cần tự viết `/metrics` parser.

### 6.2. Tại sao pin Spring Boot version?

Version cụ thể tạo khả năng tái hiện và cho Maven dependency management nhất quán. `3.5.16` là một phiên bản thuộc dòng 3.5.x được phát hành; khi dùng cho hệ thống thực cần chọn patch còn được hỗ trợ và kiểm tra các advisory mới, không dùng nguyên mẫu chỉ vì bài học có số version.

## 7. Class khởi động ứng dụng

Lưu `spring-app/src/main/java/com/example/observability/DemoMetricsApplication.java`:

```java
package com.example.observability;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class DemoMetricsApplication {
    public static void main(String[] args) {
        SpringApplication.run(DemoMetricsApplication.class, args);
    }
}
```

File phải nằm đúng package path để Spring Boot component scan thấy `DemoController` ở cùng package. Nếu lớp ở package khác, controller có thể không được tạo, dẫn tới HTTP 404.

## 8. Class điều khiển: metrics có nhãn ít và có thể tính bằng tay

Lưu `spring-app/src/main/java/com/example/observability/DemoController.java`:

```java
package com.example.observability;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.time.Duration;
import java.util.Map;

@RestController
public class DemoController {

    private final Counter okRequests;
    private final Counter errorRequests;
    private final Counter alertWebhooks;
    private final Timer okLatency;
    private final Timer errorLatency;

    public DemoController(MeterRegistry registry) {
        this.okRequests = Counter.builder("demo.requests")
                .description("Number of synthetic requests, by outcome")
                .tag("outcome", "ok")
                .register(registry);

        this.errorRequests = Counter.builder("demo.requests")
                .description("Number of synthetic requests, by outcome")
                .tag("outcome", "error")
                .register(registry);

        this.alertWebhooks = Counter.builder("demo.alert.webhooks")
                .description("Alertmanager webhooks received by this lab")
                .register(registry);

        this.okLatency = createLatencyTimer(registry, "ok");
        this.errorLatency = createLatencyTimer(registry, "error");
    }

    private Timer createLatencyTimer(MeterRegistry registry, String outcome) {
        return Timer.builder("demo.work.duration")
                .description("Synthetic work duration")
                .tag("outcome", outcome)
                .serviceLevelObjectives(
                        Duration.ofMillis(50),
                        Duration.ofMillis(200),
                        Duration.ofSeconds(1)
                )
                .register(registry);
    }

    @GetMapping("/api/work")
    public ResponseEntity<Map<String, String>> work(
            @RequestParam(defaultValue = "false") boolean fail,
            @RequestParam(defaultValue = "0") long sleepMs) {

        long boundedSleep = Math.min(Math.max(sleepMs, 0), 2_000);
        Timer timer = fail ? errorLatency : okLatency;

        return timer.record(() -> {
            if (boundedSleep > 0) {
                try {
                    Thread.sleep(boundedSleep);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    return ResponseEntity.status(503)
                            .body(Map.of("outcome", "interrupted"));
                }
            }

            if (fail) {
                errorRequests.increment();
                return ResponseEntity.status(500)
                        .body(Map.of("outcome", "error"));
            }

            okRequests.increment();
            return ResponseEntity.ok(Map.of("outcome", "ok"));
        });
    }

    @PostMapping("/alerts")
    public ResponseEntity<Void> receiveAlert(@RequestBody String payload) {
        alertWebhooks.increment();
        // LAB ONLY: limit the logged payload. Never log production secrets.
        String shortPayload =
                payload.substring(0, Math.min(payload.length(), 500));
        System.out.println("LAB_ALERT_WEBHOOK " + shortPayload);
        return ResponseEntity.noContent().build();
    }
}
```

### 8.1. Vì sao MetricName trong Java không chứa `_total`?

Micrometer counter được khai báo `demo.requests`, registry Prometheus chuẩn hóa thành `demo_requests_total` theo counter naming conventions. **Không** đặt Java meter name `demo_requests_total` rồi mặc định nó được expose với cùng tên nếu registry áp lại hậu tố.

### 8.2. Nhãn `outcome` có cardinality thấp

Chỉ hai giá trị có chủ đích: `ok` và `error`. Không dùng `user_id`, `request_id`, URL thô hoặc stack trace làm labels vì số series sẽ bùng nổ. Mỗi lần gọi `/api/work` tạo một increment trong đúng outcome counter.

### 8.3. Timer có `serviceLevelObjectives`

Các ranh giới SLO 50ms, 200ms, 1s tạo histogram bucket boundaries để có thể dùng `rate(demo_work_duration_seconds_bucket[...])` và `histogram_quantile`. Giá trị trả về là ước lượng từ buckets, không phải exact p95 của mọi request.

### 8.4. Các request HTTP 500 là có chủ đích

`GET /api/work?fail=true` luôn trả 500 để tạo lỗi đo được. Nó **không làm `up=0`** nếu `/actuator/prometheus` vẫn hoạt động; `up` đo scrape health, không phải business HTTP error ratio.

### 8.5. Webhook trong app không phải receiver độc lập

`POST /alerts` trả 204 và tăng `demo_alert_webhooks_total`. Alertmanager có thể gửi payload khi app vẫn còn chạy. Nếu app ngừng, webhook này cũng không hoạt động; hãy quan sát Alertmanager UI/retry logs và giải thích giới hạn vận hành.

### 8.6. Trường hợp thread bị interrupt

Nếu `Thread.sleep` bị interrupt, phương thức trả 503 nhưng không tăng `demo_requests_total{outcome="error"}`. Đây là một nhánh **không thuộc lỗi mô phỏng `fail=true`**; trong ứng dụng production cần thống nhất HTTP metrics qua server instrumentation thay vì tự đếm mọi outcome thủ công. Spring Boot tự cung cấp thêm `http_server_requests_seconds_*` tùy registry/settings.

## 9. Actuator exposure trong `application.yml`

Lưu `spring-app/src/main/resources/application.yml`:

```yaml
server:
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      probes:
        enabled: true
  metrics:
    tags:
      application: compose-demo
```

### 9.1. Endpoint cần truy cập

- `GET /actuator/health`: sức khỏe ứng dụng (được Actuator quản lý).
- `GET /actuator/prometheus`: Prometheus exposition; phải có registry Prometheus và web exposure.
- `GET /api/work`: workload kiểm thử.
- `POST /alerts`: webhook lab do controller khai báo.

**Mặc định Spring Boot không tự expose mọi Actuator endpoint ra HTTP**. Hãy cho phép đúng `health,info,prometheus`; không mở `env`, `heapdump`, `threaddump`, `shutdown` hoặc `*` để tiện debug.

### 9.2. Common tag `application`

`management.metrics.tags.application=compose-demo` giúp gắn nhãn ứng dụng. Những biểu thức ở bài chủ yếu dùng `job`/`outcome` và không dựa vào exact order của labels, vì labels trong Prometheus không có thứ tự ý nghĩa.

### 9.3. Endpoint bảo mật trong production

Lab publish HTTP loopback không có auth. Production nên hạn chế bằng network policy, TLS/auth, management port riêng nếu cần và chỉ cho Prometheus scraper truy cập metrics. Webhook nhận alerts cần xác thực sender và không log thông tin nhạy cảm.

## 10. Spring Boot Dockerfile multi-stage

Lưu `spring-app/Dockerfile`:

```dockerfile
FROM maven:3.9.11-eclipse-temurin-21 AS build
WORKDIR /workspace

COPY pom.xml .
COPY src ./src
RUN mvn -B -ntp -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app

COPY --from=build \
    /workspace/target/demo-metrics-0.0.1-SNAPSHOT.jar \
    /app/app.jar

USER 10001:10001
EXPOSE 8080

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

### 10.1. Tại sao dùng multi-stage?

Stage đầu có Maven/JDK để build; stage hai chỉ có Java Runtime và JAR. Không chứa toàn bộ Maven cache hoặc source trong runtime image. `USER 10001:10001` giúp giảm quyền ứng dụng, nhưng production vẫn cần image scanning, dependency updates, filesystem policy và runtime limits.

### 10.2. Giải thích `-DskipTests`

Bài lab tập trung Compose/Prometheus, nên Docker build bỏ qua JVM test execution để giảm phụ thuộc. Với production CI phải chạy unit/integration tests riêng và kiểm tra chúng PASS; không dùng build bỏ tests như bằng chứng chất lượng.

### 10.3. Build jar path phải khớp Maven

`artifactId=demo-metrics` và `version=0.0.1-SNAPSHOT` cho JAR tên `demo-metrics-0.0.1-SNAPSHOT.jar` theo Spring Boot Maven plugin. Nếu đổi artifactId/version hoặc packaging, sửa `COPY` tương ứng.

### 10.4. Node Exporter và kernel incompatibilities không phải lỗi Spring Boot

Nếu Node Exporter không start trên Docker Desktop vì host bind mount hoặc pid namespace, Spring Boot, Prometheus và Grafana vẫn có thể chạy; hãy xác minh service riêng. Đừng gỡ TLS/disable OS security để bắt Node Exporter lấy metrics host không được phép.

## 11. Prometheus scrape config: địa chỉ phải dùng tên service Compose

Lưu `prometheus/prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 15s
  external_labels:
    cluster: compose-lab

rule_files:
  - /etc/prometheus/rules/*.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager:9093

scrape_configs:
  - job_name: prometheus
    metrics_path: /metrics
    static_configs:
      - targets:
          - prometheus:9090

  - job_name: spring-app
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - spring-app:8080
        labels:
          service: demo-spring

  - job_name: node-exporter
    metrics_path: /metrics
    static_configs:
      - targets:
          - node-exporter:9100

  - job_name: alertmanager
    metrics_path: /metrics
    static_configs:
      - targets:
          - alertmanager:9093
```

### 11.1. Vì sao targets không phải `localhost`?

Trong Prometheus container, `localhost` là **Prometheus container**. Địa chỉ `spring-app:8080` được Docker DNS giải tới ứng dụng trong Compose network, tương tự `node-exporter:9100` và `alertmanager:9093`.

### 11.2. Tại sao scrape metrics path của Spring khác?

Spring Boot Actuator Prometheus endpoint là `/actuator/prometheus`, **không phải `/metrics`**. Nếu dùng path mặc định của Prometheus với Spring Boot, target có thể DOWN và `lastError` báo HTTP 404.

### 11.3. `global` và job labels

`scrape_interval: 15s` giúp tạo các samples để tính `rate(...[2m])` sau vài lần scrape. `evaluation_interval: 15s` là cadence mặc định rule engine; file rule có thể chọn `interval` riêng. Job `spring-app` gắn thêm `service=demo-spring` làm nhãn target/metric. Đừng gắn `user_id`/`request_id` ở target labels.

### 11.4. `external_labels` và nội dung lưu

`external_labels.cluster=compose-lab` chủ yếu dùng trong giao tiếp ra bên ngoài như Alertmanager/remote write/federation; không có nghĩa mọi raw series lưu local TSDB tự động có nhãn `cluster`. Vì vậy queries của dashboard lab không phụ thuộc `cluster` trong `up` local.

### 11.5. Không cần Kubernetes SD ở lab

`static_configs` đủ cho bốn targets ổn định của Compose. Khi chuyển sang Kubernetes, cần `kubernetes_sd_configs` hoặc Operator ServiceMonitor/PodMonitor cùng relabeling, selector/RBAC và target inventory — đây không phải một bước tự động do Compose cung cấp.

## 12. Recording rules và alerting rules

Lưu `prometheus/rules/demo.rules.yml`:

```yaml
groups:
  - name: demo-observability
    interval: 15s
    rules:
      - record: demo:requests:rate2m
        expr: |
          sum(
            rate(demo_requests_total{job="spring-app"}[2m])
          )

      - record: demo:errors:ratio2m
        expr: |
          sum(
            rate(demo_requests_total{
              job="spring-app",
              outcome="error"
            }[2m])
          )
          /
          sum(
            rate(demo_requests_total{job="spring-app"}[2m])
          )

      - alert: DemoHighErrorRatio
        expr: |
          (demo:errors:ratio2m > 0.20)
          and
          (demo:requests:rate2m > 0.05)
        for: 30s
        labels:
          severity: warning
          service: demo-spring
        annotations:
          summary: "Demo Spring Boot có tỷ lệ lỗi cao"
          description: "Tỷ lệ lỗi >20%, lưu lượng >0.05 req/s trong 30s"

      - alert: SpringAppDown
        expr: |
          up{job="spring-app"} == 0
        for: 45s
        labels:
          severity: critical
          service: demo-spring
        annotations:
          summary: "Prometheus không scrape được Spring Boot"
          description: "Kiểm tra container spring-app, Actuator và mạng Compose"

      - alert: SpringTargetMissing
        expr: |
          absent(up{job="spring-app"})
        for: 1m
        labels:
          severity: warning
          service: demo-spring
        annotations:
          summary: "Không còn target spring-app trong Prometheus"
          description: "Kiểm tra scrape config, discovery và relabeling"
```

### 12.1. Vì sao ghi `rate` trước `sum`?

Counter tăng đơn điệu theo từng series, có thể reset khi process restart. Dùng `sum(rate(counter[2m]))` để Prometheus phát hiện resets **trên từng series**, thay vì cộng raw counters rồi tính rate trên tổng.

### 12.2. Tỷ lệ lỗi có trọng số traffic

Ví dụ 30 requests trong 2 phút có 12 lỗi: `12/30=0.4` (40%). Query đúng:

\[
\text{error ratio}=\frac{\sum \operatorname{rate}(\mathrm{error\ counters})}
{\sum \operatorname{rate}(\mathrm{all\ counters})}.
\]

Không lấy `avg(error_ratio_per_instance)` nếu các instances khác traffic. Ở lab chỉ một app instance, nhưng viết query chuẩn giúp dễ mở rộng.

### 12.3. Vì sao thêm điều kiện traffic `>0.05`?

Khi counter không tăng, ratio có thể NaN/không xác định, hoặc một vài lỗi trên traffic thấp làm tỷ lệ dao động. Traffic gate là **quyết định của lab** để giảm noise. Trong production cần chọn threshold theo SLO và có detector riêng cho zero traffic nếu đó là dấu hiệu outage.

### 12.4. `for` và alert states

`DemoHighErrorRatio` cần condition true liên tục trong ít nhất 30s, `SpringAppDown` trong 45s. Trong khoảng trước firing, alert có thể Pending; chỉ sau đủ thời gian và các rule evaluations nó mới firing.

### 12.5. `up=0` và `absent(up)` khác nhau

- `up{job="spring-app"} == 0`: target vẫn active, scrape thất bại.
- `absent(up{job="spring-app"})`: không còn series matching ở thời điểm đánh giá, có thể do job/target biến mất hoặc PromQL labels sai.

Nếu **Prometheus đã chết** thì cả hai biểu thức **không thể được chính Prometheus đó evaluate**. Lab không chứng minh independent meta-monitoring.

### 12.6. Đầu ra recording rules

Sau đủ samples:

```promql
demo:requests:rate2m
```

và:

```promql
demo:errors:ratio2m
```

thể hiện RPS và tỷ lệ lỗi toàn app, có metric name mới. Vì recording expression dùng `sum` không `by(service)`, output không mang `service`; alert thêm `service=demo-spring` trong `labels` của rule.

### 12.7. Số rule series và alert cardinality

Hai recording rules tạo tối đa một series mỗi rule trong setup này, không tăng cardinality theo `path`/`user`. Nếu mở rộng nhiều services cần `sum by(service)` và matching labels phù hợp; một alert `for` theo mỗi service có thể tạo nhiều alert instances, ảnh hưởng Alertmanager grouping.

## 13. Alertmanager: route về webhook lab

Lưu `alertmanager/alertmanager.yml`:

```yaml
global:
  resolve_timeout: 5m

route:
  receiver: demo-webhook
  group_by:
    - alertname
    - service
  group_wait: 5s
  group_interval: 30s
  repeat_interval: 2m

receivers:
  - name: demo-webhook
    webhook_configs:
      - url: http://spring-app:8080/alerts
        send_resolved: true
```

### 13.1. Các giai đoạn alert

1. Prometheus rule `DemoHighErrorRatio` chuyển sang firing.
2. Prometheus gửi alert tới `alertmanager:9093`.
3. Alertmanager tạo nhóm theo `alertname` và `service`.
4. Sau `group_wait: 5s`, Alertmanager cố POST JSON payload tới `http://spring-app:8080/alerts`.
5. Spring Boot receiver trả 204, log dòng `LAB_ALERT_WEBHOOK` và tăng `demo_alert_webhooks_total`.
6. Prometheus scrape metric của app, có thể query counter để biết số webhooks lab đã nhận.

### 13.2. `group_interval` và `repeat_interval`

`group_interval: 30s` là khoảng trước khi thông báo các alerts mới/changed trong nhóm theo semantics Alertmanager; `repeat_interval: 2m` là chu kỳ nhắc lại notifications chưa resolved, chịu ảnh hưởng group interval/retention. Lab chọn khoảng ngắn để quan sát, **không copy vào production** vì có thể tạo notification spam.

### 13.3. Receiver không xác thực chỉ dùng nội bộ lab

Endpoint `/alerts` trong ứng dụng không có auth, vì thế **không được expose ra Internet**. Địa chỉ `spring-app` chỉ có trong mạng Compose; host 8080 được bind loopback. Với production phải xác thực webhook và dùng receiver độc lập, TLS, secret management và giới hạn dữ liệu alert payload.

### 13.4. Khi Spring Boot chết

Prometheus có thể gửi `SpringAppDown` tới Alertmanager và alert vẫn xuất hiện trong Alertmanager UI, nhưng receiver URL `spring-app:8080` không còn trả lời. Alertmanager có thể retry và ghi lỗi notification. Đây là **kết quả dự kiến của cấu trúc lab**, không phải “Alertmanager không phát hiện được lỗi”; muốn nhận thông báo ứng dụng down thực, thay receiver bằng một hệ thống nằm ngoài failure domain của app.

### 13.5. Firing không đồng nghĩa đã delivery

Để xác nhận một notification đi đến đích cần ít nhất hai chứng cứ: Alertmanager thấy alert/attempt và **Spring Boot receiver thực sự log webhook/tăng counter**. Với app down, chỉ có chứng cứ đầu; phải báo giới hạn trung thực.

## 14. Grafana datasource được tạo tự động

Lưu `grafana/provisioning/datasources/prometheus.yml`:

```yaml
apiVersion: 1

datasources:
  - name: Prometheus Lab
    uid: prometheus-lab
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false
    jsonData:
      httpMethod: POST
```

### 14.1. Vì sao datasource không dùng `localhost:9090`?

Grafana chạy trong container khác. `http://prometheus:9090` là DNS service name trên Compose network, còn `localhost:9090` trỏ tới Grafana container nên thường gây connection refused.

### 14.2. `uid` ổn định

Datasource UID `prometheus-lab` được dùng trong mỗi panel JSON. Nếu đổi UID không sửa dashboard, panels có thể No Data hoặc datasource not found.

### 14.3. `editable: false`

Người học không sửa datasource provisioned trên UI, giúp tránh divergence giữa file và database. Trong production, datasource auth/TLS nên dùng secret references, không commit password trực tiếp.

## 15. Grafana dashboard provisioning từ thư mục JSON

Lưu `grafana/provisioning/dashboards/dashboards.yml`:

```yaml
apiVersion: 1

providers:
  - name: compose-lab-dashboards
    orgId: 1
    type: file
    folder: Compose Lab
    disableDeletion: false
    updateIntervalSeconds: 30
    allowUiUpdates: false
    options:
      path: /var/lib/grafana/dashboards
```

### 15.1. File source of truth

Compose bind mount `./grafana/dashboards` vào `/var/lib/grafana/dashboards:ro`. Grafana đọc JSON từ directory này. Chỉnh dashboard trong UI không được lưu khi `allowUiUpdates: false`; muốn thay đổi, edit JSON và sync qua Git/file provisioning.

### 15.2. Polling 30 giây

Grafana provisioning dùng polling khi `updateIntervalSeconds` lớn hơn 10s. Lựa chọn `30` giúp tránh phụ thuộc hoàn toàn vào file watch events vốn có thể không tới container khi dùng một số bind mounts. Không cần khởi động lại Grafana chỉ để mỗi thay đổi JSON file nếu provisioning đang hoạt động và có thể đọc file.

### 15.3. Cảnh báo xóa file

`disableDeletion: false` nghĩa xóa JSON khỏi source có thể khiến Grafana xóa dashboard đã provision. Đây là hành vi phục vụ quản lý bằng Git, nhưng PR xóa file cần review và rollback plan. Với `disableDeletion: true`, xóa file có thể để dashboard cũ còn trong DB.

### 15.4. Một folder phẳng

Provider đã đặt `folder: Compose Lab`, nên **không** sử dụng `foldersFromFilesStructure: true` cùng cấu hình này. Nếu muốn map folder theo directories thì bỏ `folder` và thiết kế folder hierarchy riêng.

## 16. Grafana dashboard JSON: sáu panels dùng cùng datasource UID

Lưu `grafana/dashboards/demo-overview.json`. Đây là **Classic dashboard JSON model** cho provisioning file, không phải API envelope của lệnh import:

```json
{
  "id": null,
  "uid": "demo-compose-overview",
  "title": "Prometheus Compose Lab",
  "tags": ["compose", "spring-boot", "prometheus"],
  "timezone": "browser",
  "schemaVersion": 39,
  "version": 1,
  "refresh": "15s",
  "time": {
    "from": "now-15m",
    "to": "now"
  },
  "panels": [
    {
      "id": 1,
      "title": "HTTP requests/s by outcome",
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus-lab"
      },
      "gridPos": {"h": 8, "w": 12, "x": 0, "y": 0},
      "targets": [
        {
          "refId": "A",
          "expr": "sum by(outcome) (rate(demo_requests_total{job=\"spring-app\"}[2m]))",
          "legendFormat": "{{outcome}}"
        }
      ],
      "fieldConfig": {
        "defaults": {"unit": "reqps"},
        "overrides": []
      },
      "options": {}
    },
    {
      "id": 2,
      "title": "HTTP error ratio (%)",
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus-lab"
      },
      "gridPos": {"h": 8, "w": 12, "x": 12, "y": 0},
      "targets": [
        {
          "refId": "A",
          "expr": "100 * demo:errors:ratio2m",
          "legendFormat": "Errors %"
        }
      ],
      "fieldConfig": {
        "defaults": {"unit": "percent"},
        "overrides": []
      },
      "options": {}
    },
    {
      "id": 3,
      "title": "Work duration p95 (seconds)",
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus-lab"
      },
      "gridPos": {"h": 8, "w": 12, "x": 0, "y": 8},
      "targets": [
        {
          "refId": "A",
          "expr": "histogram_quantile(0.95, sum by(le) (rate(demo_work_duration_seconds_bucket{job=\"spring-app\"}[5m])))",
          "legendFormat": "p95"
        }
      ],
      "fieldConfig": {
        "defaults": {"unit": "s"},
        "overrides": []
      },
      "options": {}
    },
    {
      "id": 4,
      "title": "Scrape health (up)",
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus-lab"
      },
      "gridPos": {"h": 8, "w": 12, "x": 12, "y": 8},
      "targets": [
        {
          "refId": "A",
          "expr": "up{job=~\"spring-app|node-exporter|prometheus|alertmanager\"}",
          "legendFormat": "{{job}} / {{instance}}"
        }
      ],
      "fieldConfig": {
        "defaults": {"unit": "none"},
        "overrides": []
      },
      "options": {}
    },
    {
      "id": 5,
      "title": "Linux CPU busy (%)",
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus-lab"
      },
      "gridPos": {"h": 8, "w": 12, "x": 0, "y": 16},
      "targets": [
        {
          "refId": "A",
          "expr": "100 * (1 - avg by(instance) (rate(node_cpu_seconds_total{job=\"node-exporter\",mode=\"idle\"}[5m])))",
          "legendFormat": "{{instance}}"
        }
      ],
      "fieldConfig": {
        "defaults": {"unit": "percent"},
        "overrides": []
      },
      "options": {}
    },
    {
      "id": 6,
      "title": "Linux memory available",
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus-lab"
      },
      "gridPos": {"h": 8, "w": 12, "x": 12, "y": 16},
      "targets": [
        {
          "refId": "A",
          "expr": "node_memory_MemAvailable_bytes{job=\"node-exporter\"}",
          "legendFormat": "{{instance}}"
        }
      ],
      "fieldConfig": {
        "defaults": {"unit": "bytes"},
        "overrides": []
      },
      "options": {}
    }
  ]
}
```

### 16.1. Ý nghĩa dashboard queries

| Panel | Dữ liệu | Cảnh báo diễn giải |
| --- | --- | --- |
| Requests/s | Counter rates theo outcome | Không dùng raw Counter để biểu diễn throughput |
| Error ratio | Recording rule nhân 100 | `0.20` là 20%, `20` sau nhân 100 |
| p95 | Classic histogram buckets, giữ nhãn `le` | Là ước lượng, có thể rỗng nếu chưa có requests |
| Scrape health | Generated `up` từ bốn jobs | `up=1` không chứng minh business API không có 500 |
| CPU busy | `rate` phần idle của từng CPU rồi `avg` | Là Linux host/VM theo chế độ exporter, không phải CPU ứng dụng |
| Memory available | Node Exporter Gauge bytes | Không tự tương đương free RAM của Windows/macOS host |

### 16.2. Dashboard No Data trong những phút đầu

Counter `rate[2m]` cần ít nhất hai samples; `histogram_quantile` cần bucket samples có quan sát. Ngay sau khi các containers start, những panels này có thể No Data dù Prometheus/Grafana khỏe. Tạo traffic, đợi vài chu kỳ scrape rồi truy vấn lại. `up` thường có dữ liệu sớm hơn.

### 16.3. UID ổn định và provider file

`uid=demo-compose-overview` quyết định identity của dashboard. Không đổi UID mỗi lần export hoặc import cùng một bản thành nhiều dashboard khác nhau. JSON `id: null` phù hợp khi chuyển giữa Grafana instances vì numeric DB ID không có ý nghĩa toàn cục.

### 16.4. Kiểm tra JSON và datasource trước khi vào UI

```bash
# Chỉ cần jq trên máy người học:
jq -e . grafana/dashboards/demo-overview.json >/dev/null
```

Lệnh này xác nhận JSON parse, **không** chứng minh queries đúng, datasource tồn tại hoặc Grafana version chấp nhận toàn bộ dashboard model. Việc còn lại là kiểm tra bằng UI/API của Grafana staging.

## 17. Bổ sung unit test cho recording/alerting rules

Lưu `prometheus/tests/demo.test.yml`:

```yaml
rule_files:
  - /etc/prometheus/rules/demo.rules.yml

evaluation_interval: 15s
fuzzy_compare: true

tests:
  - name: demo-high-error-ratio
    interval: 15s
    input_series:
      - series: 'demo_requests_total{job="spring-app",outcome="ok"}'
        values: '0+9x20'
      - series: 'demo_requests_total{job="spring-app",outcome="error"}'
        values: '0+6x20'
      - series: 'up{job="spring-app",instance="spring-app:8080"}'
        values: '1x20'

    promql_expr_test:
      - expr: 'demo:requests:rate2m'
        eval_time: 3m
        exp_samples:
          - labels: 'demo:requests:rate2m'
            value: 1

      - expr: 'demo:errors:ratio2m'
        eval_time: 3m
        exp_samples:
          - labels: 'demo:errors:ratio2m'
            value: 0.4

    alert_rule_test:
      - eval_time: 30s
        alertname: DemoHighErrorRatio
        exp_alerts: []

      - eval_time: 1m
        alertname: DemoHighErrorRatio
        exp_alerts:
          - exp_labels:
              severity: warning
              service: demo-spring
            exp_annotations:
              summary: "Demo Spring Boot có tỷ lệ lỗi cao"
              description: "Tỷ lệ lỗi >20%, lưu lượng >0.05 req/s trong 30s"

      - eval_time: 2m
        alertname: SpringAppDown
        exp_alerts: []
```

### 17.1. Phép tính tay cho input

Mỗi 15 giây:

- Counter `ok` tăng 9 → `9/15 = 0.6 req/s`.
- Counter `error` tăng 6 → `6/15 = 0.4 req/s`.
- Tổng `1 req/s`.
- Tỷ lệ lỗi `0.4/1 = 0.4 = 40%`, vượt 20%.
- `up=1`, nên `SpringAppDown` không firing.

Tại t=3m, bộ dữ liệu có đủ 13 samples tính từ t0 để `rate[2m]` phản ánh mức tăng tuyến tính; expected 1 req/s và 0.4.

### 17.2. Timeline `for:30s`

Tại t=0 không đủ hai counter samples để tính `rate`, nên chưa có condition result. Từ t=15s, tỷ lệ lỗi ~40% và RPS ~1, condition đúng. Tại t=30s condition mới duy trì 15s → chưa firing. Tại t=45s đã đủ 30s → firing; t=1m vẫn firing.

### 17.3. Điều cần bảo đảm khi chạy promtool

- `rule_files` dùng path **bên trong container Prometheus**; Compose phải mount cả `./prometheus/rules` và `./prometheus/tests`.
- `fuzzy_compare` chỉ xử lý sai số floating-point rất nhỏ, không làm expected 0.4 hợp lệ nếu engine trả 0.25.
- File test chỉ mô phỏng Counter, không có dependency HTTP/Actuator hoặc Alertmanager.
- Nếu chỉ dùng promtool cài trên host và không có `/etc/prometheus/rules`, sửa `rule_files` theo local layout trong **bản sao lab test file**, không nhầm đường dẫn host/container.
- Thay đổi `job` hoặc threshold trong rule phải kèm update expected labels và canary tests.

## 18. Xác minh các files cấu hình trước khi chạy Compose

Từ thư mục `prometheus-compose-lab`:

### 18.1. Validate cấu trúc Compose

```bash
docker compose config --quiet
```

Nếu thiếu biến `GRAFANA_ADMIN_PASSWORD`, Compose phải báo lỗi ngay vì file Compose yêu cầu biến không rỗng. Nếu đã sửa `.env` nhưng Compose vẫn báo chưa có, kiểm tra current working directory, tên file và cú pháp interpolation.

### 18.2. Build Spring Boot trước

```bash
docker compose build spring-app
```

Maven tải dependencies, biên dịch Java và tạo JAR trong builder stage. Nếu build fail, kiểm tra Java/package names, Maven parent version, network/proxy và số resources; **không** tiếp tục chẩn đoán Prometheus khi container app còn chưa build được.

### 18.3. Validate Prometheus config và rules trong image

```bash
docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  check rules /etc/prometheus/rules/demo.rules.yml
```

### 18.4. Chạy unit test rules

```bash
docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  test rules /etc/prometheus/tests/demo.test.yml
```

Lệnh đánh giá synthetic data, không cần Prometheus server đang chạy. Nếu test báo mismatch, kiểm tra PromQL/expected values/labels và test timing, đừng sửa expected thành actual chỉ để chuyển xanh.

### 18.5. Validate Alertmanager config

```bash
docker compose run --rm --no-deps \
  --entrypoint /bin/amtool alertmanager \
  check-config /etc/alertmanager/alertmanager.yml
```

`amtool` kiểm tra Alertmanager config; `promtool` không thay thế công cụ này. Lệnh validate route config **không** chứng minh webhook receiver đang reachable.

### 18.6. JSON parse

```bash
jq -e . grafana/dashboards/demo-overview.json >/dev/null
```

Nếu máy không có `jq`, dùng JSON validator khác hoặc Grafana API/staging, nhưng không bỏ qua hoàn toàn việc kiểm tra JSON.

### 18.7. Điều kiện trước khi tiếp tục

| Kiểm tra | Tiêu chí |
| --- | --- |
| Compose | Render cấu hình không lỗi và đúng 5 services |
| Java build | Spring Boot image build thành công |
| Prometheus config | `promtool check config` PASS với rule file thực được mount |
| Rules | `promtool check rules` PASS |
| Synthetic tests | `promtool test rules` PASS |
| Alertmanager | `amtool check-config` PASS |
| Dashboard | JSON parse đúng, datasource UID thống nhất |

Đây là bảng **nghiệm thu để người học thực hiện**, không phải các trạng thái đã được worker xác nhận trên Docker.

## 19. Khởi động cả năm services

Sau khi các file cấu hình đã có và validation cơ bản đạt:

```bash
docker compose up -d --build
docker compose ps
```

Theo dõi logs:

```bash
docker compose logs --tail=100 spring-app
docker compose logs --tail=100 prometheus
docker compose logs --tail=100 node-exporter
docker compose logs --tail=100 alertmanager
docker compose logs --tail=100 grafana
```

### 19.1. Không đòi tất cả targets UP ngay ở giây đầu

Compose có thể start Prometheus trước khi Spring Boot đã mở cổng 8080. Một số scrape failures ban đầu không nhất thiết là lỗi triển khai. Kiểm tra trạng thái sau ít nhất một vài chu kỳ scrape và xác minh Spring Boot readiness.

### 19.2. Bốn giao diện/endpoint của host

Các URL sau chỉ dành cho máy lab của người học:

- Spring Boot: `http://127.0.0.1:8080/actuator/health`.
- Prometheus: `http://127.0.0.1:9090/targets`.
- Alertmanager: `http://127.0.0.1:9093`.
- Grafana: `http://127.0.0.1:3000`.

Trong bài đây là local endpoints minh họa; không copy thành URLs production.

### 19.3. Lệnh kiểm tra HTTP

```bash
curl -fsS http://127.0.0.1:8080/actuator/health
curl -fsS http://127.0.0.1:9090/-/ready
curl -fsS http://127.0.0.1:9093/-/ready
curl -fsS http://127.0.0.1:3000/api/health
```

Các health checks phản ánh lớp readiness/liveness khác nhau. `/-/ready=200` của Prometheus không tự chứng minh mọi scrape targets hoặc alert receiver đều healthy.

### 19.4. Đăng nhập Grafana

Mở `http://127.0.0.1:3000`, tài khoản `admin` và mật khẩu từ `.env`. Vào Connections/Data sources kiểm tra `Prometheus Lab`, sau đó Dashboards/`Compose Lab` tìm `Prometheus Compose Lab`. Nếu panel chưa có dữ liệu, tạo workload trước khi kết luận datasource bị hỏng.

## 20. Kiểm tra ứng dụng trước khi chẩn đoán Prometheus

Từ terminal host:

```bash
curl -fsS 'http://127.0.0.1:8080/actuator/health'
curl -fsS 'http://127.0.0.1:8080/actuator/prometheus' \
  | grep -E 'demo_requests_total|demo_work_duration_seconds'
```

### 20.1. Dữ liệu mong đợi

Sau khi ứng dụng start và controller được tạo:

- `demo_requests_total` có các chuỗi `outcome="ok"` và `outcome="error"`.
- `demo_work_duration_seconds_count`/`sum` có thể xuất hiện.
- `demo_work_duration_seconds_bucket{le=...}` có thể có các buckets SLO sau khi registry export và app ghi timer.
- `demo_alert_webhooks_total` có thể bằng 0 trước khi có webhook.
- Các metric JVM/process/HTTP có thể xuất hiện nhờ Actuator/Micrometer.

Nếu tên metric không khớp, **xem exposition thực** thay vì phỏng đoán. Các Micrometer registry/naming conventions có thể thay đổi theo phiên bản và loại meter.

### 20.2. Cách phân biệt lỗi Actuator với lỗi Prometheus

Nếu `curl /actuator/prometheus` từ host trả 404 hoặc 500, sửa Spring Boot dependencies/Actuator exposure trước. Một Prometheus scrape job không thể tạo metric mà app chưa expose. Nếu host curl thành công nhưng Prometheus target DOWN, kiểm tra DNS/port từ **Compose network namespace** và `lastError`.

### 20.3. Không expose endpoint nhạy cảm

`/actuator/env`, `/actuator/heapdump`, `/actuator/shutdown` không được mở trong config này. Việc có URL `/actuator/prometheus` cho localhost vẫn cần network restriction khi chuyển production.

## 21. Dùng API Prometheus đọc đúng trạng thái bốn targets

Truy cập `http://127.0.0.1:9090/targets` hoặc:

```bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=active'
```

Nếu có `jq`:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets' \
  | jq -r '.data.activeTargets[]
      | [.scrapePool, .health, .scrapeUrl, .lastError]
      | @tsv'
```

### 21.1. Bảng target kỳ vọng

| Scrape pool | Scrape URL trong container | Health |
| --- | --- | --- |
| `prometheus` | `http://prometheus:9090/metrics` | UP |
| `spring-app` | `http://spring-app:8080/actuator/prometheus` | UP |
| `node-exporter` | `http://node-exporter:9100/metrics` | UP |
| `alertmanager` | `http://alertmanager:9093/metrics` | UP |

Trong lab này mỗi job có một static target. **Bốn target UP là điều kiện nghiệm thu sau khi stack đã ổn định**, không phải cam kết sẽ UP ngay ở lần scrape đầu tiên.

### 21.2. Đếm targets qua PromQL

```promql
count(up)
```

Kỳ vọng = `4` khi toàn bộ bốn time series active, **kể cả khi có DOWN**. Vì `count` không xét value 0/1, nó không đủ để chứng minh health.

```promql
sum(up)
```

Kỳ vọng = `4` nếu cả bốn UP. Với ba UP và một DOWN, `sum(up)=3` nhưng `count(up)=4`.

### 21.3. Truy vấn qua HTTP API

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up'
```

Có thể xem một job:

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="spring-app"}'
```

Giá trị trả về là **instant vector** với labels và timestamp; không nhầm một HTTP API 200 với ý nghĩa `up=1` (API server có thể trả 200 và result cho target `up=0`).

### 21.4. Scrape health và sample count

```promql
scrape_duration_seconds{job="spring-app"}
```

```promql
scrape_samples_scraped{job="spring-app"}
```

```promql
scrape_samples_post_metric_relabeling{job="spring-app"}
```

Một target UP nhưng `scrape_samples_scraped` thấp hơn dự kiến có thể do exporter không expose meter family, thay config hoặc chưa có traffic. Đọc app exposition đối chiếu.

## 22. Tạo traffic thành công: Counter, Timer và biểu đồ

Từ terminal host:

```bash
for i in $(seq 1 40); do
  curl -fsS \
    'http://127.0.0.1:8080/api/work?sleepMs=80' \
    >/dev/null
done
```

Mỗi request `fail=false` mặc định trả HTTP 200, tăng `demo_requests_total{outcome="ok"}` một đơn vị và ghi thời gian vào `demo.work.duration` Timer.

### 22.1. Query raw Counter

```promql
demo_requests_total{job="spring-app",outcome="ok"}
```

Giá trị raw là **số requests tích lũy từ lúc process start**, không phải RPS. Nếu chạy 40 lần mà không có request trước đó, counter có thể tăng xấp xỉ 40. Nếu đã thử trước, nó sẽ cao hơn.

### 22.2. Query throughput

```promql
sum by(outcome) (
  rate(demo_requests_total{job="spring-app"}[2m])
)
```

Từ một burst 40 calls, `rate` cho tốc độ trung bình trong range, **không phải luôn bằng 40/giây**. Khi cửa sổ trôi qua mà không còn request, rate giảm về 0.

### 22.3. Query recorded RPS

```promql
demo:requests:rate2m
```

Đây là kết quả `sum(rate(...))`, không có label `outcome` (do đã aggregate). Nếu app vừa mới start, recording rule cần đủ samples/iterations mới có kết quả.

### 22.4. Query latency histogram

```promql
sum by(le) (
  rate(demo_work_duration_seconds_bucket{job="spring-app"}[5m])
)
```

```promql
histogram_quantile(
  0.95,
  sum by(le) (
    rate(demo_work_duration_seconds_bucket{job="spring-app"}[5m])
  )
)
```

Timer được khai báo với SLO buckets 0,05s, 0,2s, 1s. Với `sleepMs=80`, một phần duration thường nằm trong bucket `le=0.2` (có thêm overhead). **p95 là ước lượng nội suy trong bucket**, không thể nói chắc “p95 đúng 80ms” từ ba boundaries.

### 22.5. Nếu Histogram panel No Data

Kiểm tra lần lượt:

1. Raw `/actuator/prometheus` có `demo_work_duration_seconds_bucket` không?
2. Prometheus query raw bucket series có sample mới không?
3. Có ít nhất hai sample trong `[5m]` không?
4. Timer đã ghi events chưa?
5. `sum by(le)` đã giữ label `le` chưa?
6. Duration unit là **seconds**, không milliseconds.

## 23. Đo Node Exporter: CPU, RAM và disk có thực sự đến Prometheus?

Query:

```promql
up{job="node-exporter"}
```

Nếu `1`, Prometheus đã scrape endpoint Node Exporter. Tiếp theo:

```promql
node_cpu_seconds_total{job="node-exporter",mode="idle"}
```

```promql
node_memory_MemAvailable_bytes{job="node-exporter"}
```

```promql
node_filesystem_avail_bytes{job="node-exporter"}
```

### 23.1. Tính CPU busy theo instance

```promql
100 * (
  1 -
  avg by(instance) (
    rate(node_cpu_seconds_total{
      job="node-exporter",mode="idle"
    }[5m])
  )
)
```

Đây là xấp xỉ % CPU không idle trên các logical CPUs, không phải % quota CPU dành riêng cho Spring Boot container. Muốn container-level CPU, cần thêm cAdvisor/cgroup metrics phù hợp ở dự án nâng cao.

### 23.2. Dung lượng RAM available

`node_memory_MemAvailable_bytes` dùng đơn vị bytes; trong Grafana chọn unit bytes để nhìn GiB/MiB. Không áp một ngưỡng tuyệt đối cho mọi Linux hosts mà không biết tổng RAM và workload.

### 23.3. Disk host và container filesystem

Node exporter có thể phát `node_filesystem_*` cho nhiều mountpoints/container filesystems. Khi dùng `/:/host:ro,rslave`, cần kiểm tra `mountpoint`/`fstype` thật và filter phù hợp trong production. Trên Docker Desktop, metrics có thể mô tả Docker Linux VM — không gọi đó là Windows/macOS physical disk.

### 23.4. Node exporter `up=1` chưa đủ chứng minh đúng host

`up=1` chỉ chứng minh scrape HTTP thành công. Để xác định đúng host, kiểm tra `node_uname_info`, filesystem mountpoints, procfs settings, host identity và môi trường Docker. Đây là bài học quan trọng khi metrics **có dữ liệu nhưng thuộc nhầm nơi**.

## 24. Grafana: xác minh datasource và sáu panels

Mở `http://127.0.0.1:3000`, đăng nhập bằng mật khẩu trong `.env`.

### 24.1. Data source

Trong **Connections → Data sources**, kiểm tra `Prometheus Lab` có UID `prometheus-lab` và URL nội bộ `http://prometheus:9090`. Sử dụng chức năng test connection/Save & test tùy phiên bản UI.

### 24.2. Dashboard

Mở **Dashboards → Compose Lab → Prometheus Compose Lab**. Các panels:

1. HTTP requests/s by outcome.
2. HTTP error ratio (%).
3. Work duration p95 (seconds).
4. Scrape health (`up`).
5. Linux CPU busy (%).
6. Linux memory available.

Nếu RPS/error/latency trống khi app chưa nhận requests, hãy tạo traffic và kiểm tra ít nhất hai scrapes. Nếu **mọi panel** trống nhưng Prometheus UI có data, kiểm tra Grafana datasource UID và access. Nếu chỉ một panel trống, kiểm tra metric family/query cụ thể.

### 24.3. Sau khi đổi file JSON

Grafana provider dùng `updateIntervalSeconds: 30`. Thay JSON trên host trong thư mục bind mount, Grafana có thể reload qua polling. Không dùng UI edit làm source of truth vì `allowUiUpdates: false`. Nếu panel mới không xuất hiện, xem file mount trong container, provider logs, JSON parse và UID.

### 24.4. Không đánh đồng No Data với zero

- `up=0`: target được scrape nhưng scrape failed.
- `up` rỗng: target không còn hoặc query labels sai.
- Error ratio `0/0`: NaN, không phải 0%.
- Không có histogram bucket samples: `histogram_quantile` có thể rỗng hoặc NaN.
- Dashboard last 15m vẫn hiển thị historical samples ngay cả khi app hiện down.

## 25. Mô phỏng HTTP lỗi: tạo điều kiện alert `DemoHighErrorRatio`

Từ terminal host:

```bash
for i in $(seq 1 60); do
  curl -sS -o /dev/null \
    'http://127.0.0.1:8080/api/work?fail=true'
  sleep 0.1
done
```

Mỗi request cố ý trả 500 nhưng `curl` **không** bật `-f` nên vẫn tiếp tục vòng lặp. Với 60 lỗi trong vài giây, khi được Prometheus scrape, tỷ lệ lỗi có thể vượt `20%` và rate trung bình vượt `0.05 requests/s` nếu các counters còn trong range.

### 25.1. Kiểm tra raw metrics

```promql
demo_requests_total{job="spring-app",outcome="error"}
```

Kỳ vọng counter error tăng. Số chính xác phụ thuộc số lần chạy và process restart. Không tự gọi đây là “60 lỗi/s”; đó là tổng count của burst.

### 25.2. Kiểm tra tỷ lệ lỗi

```promql
demo:errors:ratio2m
```

Khi phần lớn requests trong cửa sổ là `fail=true`, tỷ lệ có thể gần 1. Nếu có success traffic khác, tỷ lệ thấp hơn. Không có giá trị cố định tuyệt đối vì workload runtime, scrape timing và cửa sổ trượt.

### 25.3. Trạng thái Pending → Firing

```promql
ALERTS{alertname="DemoHighErrorRatio"}
```

Hoặc API:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
```

Kỳ vọng rule chuyển Pending, sau `for:30s` true liên tục mới Firing. Nếu không có alerts, xem rule evaluation, recording rule data, threshold và timestamps trước khi tăng số requests.

### 25.4. Alertmanager có nhận alert?

Mở `http://127.0.0.1:9093`, xem alert `DemoHighErrorRatio`. UI có thể thay đổi theo version; API v2 có endpoint `/api/v2/alerts`:

```bash
curl -fsS 'http://127.0.0.1:9093/api/v2/alerts'
```

Thấy alert ở Alertmanager chứng minh Prometheus đã gửi đến Alertmanager, **chưa chứng minh webhook receiver đã nhận**.

### 25.5. Kiểm tra webhook giao được

```bash
docker compose logs --tail=200 spring-app \
  | grep 'LAB_ALERT_WEBHOOK'
```

Và PromQL:

```promql
demo_alert_webhooks_total{job="spring-app"}
```

Sau khi Alertmanager gửi và app xử lý, counter này tăng. Nếu chưa thấy, xem route, `group_wait`, readiness receiver, logs của Alertmanager, và scrape interval; không khẳng định đã gửi chỉ vì alert Firing.

### 25.6. Mất notification khi app chết là lỗi thiết kế receiver

Trước khi thử dừng app, xác minh webhook được giao **khi app còn sống**. Sau đó, chính endpoint này sẽ không còn nhận được; đó là lý do alerting production không được phụ thuộc hoàn toàn vào service bị monitor.

## 26. Mô phỏng Spring Boot mất kết nối và khôi phục

Chỉ chạy trên project lab đúng:

```bash
docker compose stop spring-app
```

### 26.1. Kỳ vọng trong Prometheus

Sau scrape tiếp theo:

```promql
up{job="spring-app"}
```

Kỳ vọng = `0` khi target vẫn ở `static_configs`, nhưng container/app không còn reachable. Đây là **active target DOWN**, không phải target bị relabel drop.

### 26.2. Cảnh báo `SpringAppDown`

Sau `for:45s` với evaluation interval 15s, alert có thể Firing:

```promql
ALERTS{alertname="SpringAppDown",alertstate="firing"}
```

Prometheus vẫn đang chạy nên rule engine có thể phát hiện lỗi. Alertmanager vẫn chạy và có thể hiển thị alert.

### 26.3. Vì sao webhook không đến?

Alertmanager receiver URL là `http://spring-app:8080/alerts`. Ứng dụng đã dừng, nên POST có thể `connection refused` hoặc timeout. **Không** được diễn giải việc thiếu `LAB_ALERT_WEBHOOK` khi app down là Prometheus không phát hiện down. Hãy kiểm tra Alertmanager UI/logs, và xem đây là bằng chứng phải dùng receiver độc lập trong production.

### 26.4. Khôi phục có kiểm soát

```bash
docker compose start spring-app
docker compose ps
curl -fsS 'http://127.0.0.1:8080/actuator/health'
```

Sau các lần scrape/evaluate kế tiếp, `up` trở lại `1` và `SpringAppDown` có thể resolved. Một phần dữ liệu bị gap khi app dừng sẽ **không tự được backfill**, và Java counters reset khi process restart (PromQL `rate` có xử lý counter reset).

### 26.5. Không dùng `down -v` để “khởi động lại app”

`docker compose down -v` xóa Prometheus TSDB và Grafana state volumes — không liên quan đến việc app stop. Chỉ `docker compose start spring-app` là đủ cho lần phục hồi này nếu image/config vẫn ổn.

## 27. Phân biệt relabel drop với scrape DOWN trong Compose

Ở lab mặc định, job `spring-app` dùng `static_configs` không có target relabeling. Người học có thể **tạo một bản sao config staging** để thử:

```yaml
  - job_name: spring-app
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - spring-app:8080
    relabel_configs:
      - source_labels: [__address__]
        action: keep
        regex: "never-matches"
```

Đây là **trích đoạn thay thế cho chính job spring-app**, không phải thêm một job trùng tên. Nếu enable rule này:

- SD có candidate `spring-app:8080`.
- Relabel `keep` không match nên target bị drop **trước scrape**.
- Target không active và **không có `up=0` mới cho target bị drop**.
- `SpringAppDown` sẽ không firing nếu chỉ dựa `up == 0`.
- `SpringTargetMissing` có thể firing khi không còn `up` series (sau staleness).

### 27.1. Thử nghiệm này khác app down ở mục 26

| Hiện tượng | App stop | Target relabel drop |
| --- | --- | --- |
| Target active? | Có | Không |
| HTTP scrape attempted? | Có, thất bại | Không |
| `up` mới? | 0 | Không |
| `SpringAppDown` | Có thể firing | Không từ `up==0` |
| `SpringTargetMissing` | Không | Có thể firing |
| Khắc phục | Khôi phục app/network/path | Sửa relabel config |

### 27.2. Validation và rollback

Trước khi đổi config, chạy `promtool check config` trên bản đã render. Reload bằng cơ chế được phép, không bật lifecycle API công khai. Sau khi ghi observations, **khôi phục job như ở mục 11** và xác minh `up=1`, target active.

### 27.3. Vì sao không dùng regex `.*` để chữa tất cả?

Mở toàn bộ targets có thể tăng ingest/cardinality và vượt security scope. Sửa selector với hợp đồng discovery/metadata đúng, không dùng wildcard không kiểm soát.

## 28. Restart Prometheus để hiểu TSDB và samples

Thử trong lab:

```bash
docker compose restart prometheus
```

Sau restart:

- Named volume `prometheus-data` vẫn được mount nên historical TSDB samples còn trong retention, nếu dữ liệu đã được ghi bền và không có lỗi storage.
- Process self-metrics như `process_start_time_seconds` đổi theo lần start.
- Alerting rule `for` state có các semantics restore riêng và có thể cần thời gian đánh giá; đừng mặc định mọi Pending/Firing giữ nguyên tức thì.
- Target scrapes có thể ngắn hạn gián đoạn khi server restart.
- Grafana datasource có thể ngắn hạn query fail rồi phục hồi.

### 28.1. Không nhầm retention và tính liên tục tuyệt đối

Named volume không bảo đảm không có một sample gap nào quanh thời điểm restart. Vẫn cần đánh giá RPO/RTO, backup/restore, WAL corruption và HA nếu triển khai thật.

### 28.2. Kiểm tra TSDB head series

```promql
prometheus_tsdb_head_series
```

và tốc độ append:

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

Đây là chỉ số tự quan sát Prometheus, hữu ích để thấy tác động khi tăng số labels hoặc scrape frequency.

### 28.3. Không dùng reset container để reset counters production

Khi restart Spring app, counters bắt đầu lại từ 0; `rate` xử lý counter reset trên từng series. Restart Prometheus không tự làm ứng dụng reset counter.

## 29. Kiểm soát cardinality: mở rộng workload một cách an toàn

### 29.1. Series count của demo Counter

Một meter `demo.requests` có hai values `outcome=ok/error`, cùng các labels chung như `job,instance,application,service`, sẽ tạo khoảng **hai** Counter series cho một instance. Với Timer có hai outcomes và nhiều bucket boundaries, số series nhiều hơn đáng kể.

### 29.2. Không gắn request ID thành label

Sai:

```java
Counter.builder("demo.requests")
       .tag("request_id", requestId)
       .register(registry)
       .increment();
```

Mỗi request ID mới có thể tạo một series mới, gây tăng TSDB head series, WAL/remote write, RAM và query CPU. Thay vào đó, request ID nằm trong structured logs/traces; labels metrics nên có cardinality thấp và ổn định.

### 29.3. Tăng scrape frequency tăng samples/s

Với 1000 series và interval 15s:

\[
1000/15 \approx 66.7\ \text{samples/s}.
\]

Đổi interval từ 15s xuống 5s có thể tăng từ ~67 lên ~200 samples/s, tức gần 3 lần nếu series không đổi. Đây là ước tính, chưa tính recording rules hoặc churn; không giảm scrape interval cho tất cả jobs chỉ để có “graph mượt hơn”.

### 29.4. Đọc samples scrape thực tế

```promql
scrape_samples_scraped{job="spring-app"}
```

Nếu tăng không tương xứng sau một thay đổi, điều tra metric families, histogram bucket count, labels và instance count.

## 30. Bảo mật của mô hình chỉ dành cho lab

### 30.1. Local endpoints không có authentication

Prometheus, Spring Boot API, Alertmanager và Grafana lab chạy HTTP trên loopback. Grafana có admin password nội bộ; Prometheus/Alertmanager/Spring metrics không có auth ứng dụng. Đừng publish các cổng đó ra `0.0.0.0` hoặc expose máy lab ra Internet.

### 30.2. Secrets

`.env` không commit. Trong production dùng secret store, TLS, reverse proxy/auth và least privilege. Compose `environment` có thể hiện trong `docker inspect`; mật khẩu local lab không đủ để bảo vệ production.

### 30.3. Node Exporter host mounts

Host PID namespace và bind mount rootfs tạo khả năng đọc metadata host nhạy cảm. Chỉ áp trên host Linux được phép. Không mount Docker socket `/var/run/docker.sock` vào các container của bài — không cần và tăng quyền nghiêm trọng.

### 30.4. Webhook nhận alert payload

`/alerts` không xác minh người gửi và có log một phần payload, vì vậy chỉ dùng nội bộ lab. Trong production receiver phải độc lập với app, xác thực webhook, rate limit, không log PII/secrets và dùng delivery monitoring.

### 30.5. Prometheus lifecycle API

Không bật `--web.enable-lifecycle` hoặc `--web.enable-admin-api` trong Compose này. Nếu cần reload config, ưu tiên recreate/restart service có kiểm soát hoặc cơ chế SIGHUP được cấp quyền; không cung cấp endpoint thao tác qua mạng public.

## 31. Runbook tổng hợp: năm lỗi gặp nhiều nhất khi dựng stack

### 31.1. Compose không start vì bind mount path sai

**Triệu chứng:** `docker compose up` báo `not a directory`, `file not found`, `permission denied` hoặc mount một thư mục nơi cần file.

**Kiểm tra:** tất cả source files tồn tại dưới root của Compose, đặc biệt `prometheus/prometheus.yml`, `prometheus/rules/demo.rules.yml`, `alertmanager/alertmanager.yml` và `grafana/provisioning/...`. Relative bind mounts được Compose resolve theo project/compose file context; nếu chạy từ folder khác hoặc đặt file sai, Docker có thể tạo một thư mục trống làm container nhận path không mong đợi.

**Xử lý:** xác định project folder và đường dẫn trong `docker compose config`. Tạo file đúng từ bài, không sửa bên trong container. Tránh xóa volumes để “sửa lỗi mount”.

### 31.2. Spring Boot build fail

**Triệu chứng:** `docker compose build spring-app` trả nonzero; log Maven báo `Could not resolve dependencies`, `Compilation failure` hoặc `package ... does not exist`.

**Kiểm tra:** POM parent Spring Boot, Java 21, file path từ package `com.example.observability`, imports Micrometer, Docker Maven access/proxy và version tags. Nếu build sau khi đổi artifactId, `COPY target/...jar` phải khớp.

**Xử lý:** sửa đúng source/POM, build lại. Không vô hiệu TLS validation/Maven signature checks để ép download.

### 31.3. Actuator `/actuator/prometheus` trả 404

**Triệu chứng:** `/api/work` chạy được nhưng endpoint metrics không tồn tại.

**Nguyên nhân thường gặp:** thiếu dependency `micrometer-registry-prometheus`, không có Actuator, `management.endpoints.web.exposure.include` không chứa `prometheus`, classpath khác runtime, app chưa build version mới.

**Xử lý:** kiểm tra dependencies và `application.yml`, chạy `curl` từ host, đọc Spring Boot logs, rồi recreate/build app. Không sửa Prometheus scrape path khi app chưa expose endpoint đúng.

### 31.4. Prometheus target Spring Boot DOWN nhưng host curl thành công

**Triệu chứng:** host `curl http://127.0.0.1:8080/actuator/prometheus` OK, Prometheus `up{job="spring-app"}=0`.

**Nguyên nhân:** dùng `localhost:8080` trong Prometheus config thay `spring-app:8080`; sai service name/network, port, scheme, metrics path, HTTP auth hoặc process chưa sẵn sàng.

**Xử lý:** xem `/api/v1/targets`, `scrapeUrl`, `lastError`, kiểm tra Docker Compose network DNS, cấu hình endpoint. Không tự tăng scrape timeout vô hạn khi HTTP status là 404.

### 31.5. Alertmanager không nhận alerts dù Prometheus rule firing

**Kiểm tra:** `alerting.alertmanagers.static_configs.targets` có `alertmanager:9093` không; Prometheus logs/sending metrics; Alertmanager API `/api/v2/alerts`; container network. Query `ALERTS` trong Prometheus không đủ kết luận đã giao.

**Xử lý:** kiểm tra route Prometheus→Alertmanager, không sửa webhook URL trước khi biết Alertmanager đã nhận alert hay chưa.

## 32. Troubleshooting nâng cao theo lớp

| Dấu hiệu | Điểm kiểm tra trước | Không nên làm |
| --- | --- | --- |
| `docker compose config` lỗi biến mật khẩu | `.env` và interpolation | Hardcode admin password vào Git |
| Spring app port 8080 conflict | `docker compose ps`, host port đang dùng | Expose `0.0.0.0` không cần thiết |
| Maven build không tải dependency | Proxy/DNS/registry/network, pinned version | Dùng image `latest` vô điều kiện |
| `node-exporter` bị stop | Host mounts, PID namespace, Linux/VM support | Cấp Docker socket hoặc privileged tùy tiện |
| Node Exporter UP nhưng thấy RAM VM | Docker Desktop VM semantics | Gọi nhầm là native Windows host |
| Prometheus DOWN toàn bộ jobs | Config path, server logs, network | Xóa TSDB/WAL |
| Spring app DOWN | `scrapeUrl`/`lastError`/app logs | Chỉnh Grafana panel để che lỗi |
| `up=1`, demo metric thiếu | Raw Actuator, registry, timer/counter creation | Sửa discovery trước khi inspect raw metric |
| RPS panel No Data | Chưa có ≥2 samples, selector labels | Dùng raw Counter làm RPS |
| Error ratio NaN | Traffic 0, mẫu số 0 | Tự biến mọi No Data thành 0% |
| Histogram p95 No Data | `_bucket` metric, label `le`, events | `sum` bỏ `le` trước quantile |
| Grafana không kết nối Prometheus | Datasource URL `prometheus:9090`, UID | Đổi thành localhost trong container |
| Dashboard không xuất hiện | Provision path/JSON/provider/polling | Tạo dashboard UID mới vô hạn |
| Grafana login fail | `.env`/volume chứa credentials cũ | Xóa Grafana volume khi còn dữ liệu cần giữ |
| Alerts không firing | Rule loaded, pending `for`, numerator/denominator | Giảm `for` ngay để ép alert |
| Alertmanager nhận nhưng webhook không tới | App receiver up? route/group wait/retries | Coi firing là delivered |
| App-down alert không được receiver nhận | Receiver cùng process Spring Boot | Tắt retry hoặc tuyên bố pipeline khỏe |
| Config reload không nhận rules mới | Mount path, reload, `/api/v1/rules` | Sửa generated file trong container |
| CPU/memory tăng sau đổi histogram | TSDB head series/append rate | Thêm dynamic labels để debug |

### 32.1. Một lệnh xem trạng thái hữu ích

```bash
docker compose ps
docker compose logs --tail=100 prometheus spring-app alertmanager
```

Dùng `logs` để xác định component fail. Đừng dán logs chứa credentials hoặc alert payload nội bộ ra môi trường công khai.

### 32.2. Khi Prometheus báo config parse error

```bash
docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  check config /etc/prometheus/prometheus.yml
```

Nếu parse lỗi vì rule YAML, kiểm tra thêm:

```bash
docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  check rules /etc/prometheus/rules/demo.rules.yml
```

Khi thay file đã mount mà đang chạy server, cần restart/reload theo cơ chế an toàn. Trong lab có thể dùng:

```bash
docker compose restart prometheus
```

Lệnh restart có khoảng gián đoạn scrape; trên production cần reload/rolling strategy tương ứng.

### 32.3. Khi Alertmanager báo config invalid

```bash
docker compose run --rm --no-deps \
  --entrypoint /bin/amtool alertmanager \
  check-config /etc/alertmanager/alertmanager.yml
```

Không chuyển route từ webhook lab sang PagerDuty/Slack real mà không có quyền và secret management. Đừng gửi synthetic production alerts qua kênh trực ca ngoài sự đồng ý.

### 32.4. Khi dữ liệu cũ che dữ liệu mới

Prometheus/Grafana hiển thị samples lịch sử; sau khi app stop, một panel range 15m vẫn có đường trước outage. Kiểm tra `up` hiện tại, `timestamp`/last sample freshness, recent range và query trực tiếp scrape owner.

### 32.5. Khi app restart làm Counter giảm

`demo_requests_total` là Counter của process; restart làm số raw về 0. `rate`/`increase` xử lý counter resets nếu vẫn có đủ samples. Không dùng `delta` trên Counter để tính request rate.

## 33. Quản lý thay đổi trong dự án: thay config mà không gây nhầm lẫn

### 33.1. Phân biệt ba thao tác

| Bạn sửa | Cách áp dụng trong lab | Kiểm chứng |
| --- | --- | --- |
| Spring Boot source | `docker compose up -d --build spring-app` | API/metrics/app startup |
| `prometheus.yml` hoặc `demo.rules.yml` | `docker compose restart prometheus` hoặc SIGHUP hợp lệ | Runtime config/rules và targets |
| `alertmanager.yml` | `docker compose restart alertmanager` hoặc reload riêng | Route loaded và webhook delivery |
| Grafana `demo-overview.json` | File provisioning polling 30s | UID/panels/query |
| Grafana datasource provisioning | Restart/reprovision theo lifecycle | Datasource UID/URL và query |
| `compose.yaml` image/ports/volumes | `docker compose up -d` có recreate khi cần | Container/network/volume state |

### 33.2. Không gộp mọi sự cố thành reset volumes

`docker compose restart` không xóa named volumes, nhưng `docker compose down -v` có thể xóa data. Chỉ xóa volumes nếu bạn **chủ động dọn lab** và chấp nhận mất TSDB/dashboard state. Không dùng `-v` trên một project chứa data cần giữ.

### 33.3. Config Git-as-code

Đưa `compose.yaml`, Prometheus YAML/rules/tests, Alertmanager YAML, Spring Boot code, Grafana JSON/provisioning vào version control. Giữ `.env` ngoài Git. Một PR đổi threshold phải có test và giải thích mức rủi ro (noise/firing time). Một PR đổi relabel/label contract phải cập nhật dashboards/alerts dùng labels ấy.

### 33.4. Rollback lab

Nếu sửa sai `demo.rules.yml`, khôi phục bản Git trước, chạy `promtool check rules` và restart/reload Prometheus. Nếu sửa dashboard JSON, restore file, chờ provisioning rồi kiểm tra UID. Nếu đổi versions, rollback image tag nhưng phải xét tương thích dữ liệu/volumes/migration, đặc biệt Grafana DB/TSDB.

## 34. Phân biệt những gì lab chứng minh và không chứng minh

| Bằng chứng lab | Có thể kết luận | Không thể kết luận |
| --- | --- | --- |
| `up{job="spring-app"}=1` | Prometheus scrape Actuator OK | Tất cả business requests đều OK |
| `demo_requests_total` tăng | App Counter instrumentation hoạt động | Count chính xác mọi lỗi ngoài demo endpoint |
| `rate`/histogram trả số | TSDB/PromQL có data đúng tên | SLO production đạt chuẩn |
| Grafana dashboard có data | Datasource/provisioning/queries đi qua | Grafana HA/backup/security đúng |
| `ALERTS` firing | Prometheus rule đã evaluate | Người trực đã nhận notification |
| Alertmanager UI có alert | Prometheus gửi alert đến Alertmanager | Receiver webhook giao thành công |
| App log `LAB_ALERT_WEBHOOK` | Webhook lab đến Spring Boot | App-down alert sẽ tới được on-call |
| Node Exporter `up=1` | Endpoint exporter được scrape | Metrics thuộc đúng physical host ở mọi OS |
| `docker compose up` có 5 containers | Processes có thể start | Production HA, cluster discovery, long-term retention |
| Named volume giữ data qua restart | Local data còn trong project volume | Backup/DR/RPO/RTO đạt yêu cầu |

### 34.1. Những phần muốn mở rộng phải thêm thiết kế

- HA Prometheus replicas và remote write HA dedup.
- Long-term storage (Thanos/Mimir/Cortex/VictoriaMetrics) và data retention budgets.
- Kubernetes Operator + ServiceMonitor/PodMonitor, RBAC và EndpointSlice SD.
- Independent Alertmanager receiver, external Watchdog.
- TLS/auth cho metrics/Alertmanager/Grafana và secrets.
- SLO/error budget metrics và business alerts thật.
- Multi-host, network isolation, backup/restore và DR drills.

## 35. Tiêu chí nghiệm thu có thể tự đối chiếu

### 35.1. Trước khi start

- [ ] Project có đúng năm services trong `compose.yaml`.
- [ ] Mọi bind mount source file tồn tại.
- [ ] `.env` có password riêng, không được commit.
- [ ] `docker compose config --quiet` PASS.
- [ ] Spring Boot build Java 21 PASS.
- [ ] `promtool check config` và `check rules` PASS.
- [ ] `promtool test rules` PASS theo synthetic input.
- [ ] `amtool check-config` PASS.
- [ ] Grafana JSON parse và UID không trùng.

### 35.2. Scrape và metrics

- [ ] Spring `/actuator/health` trả trạng thái sẵn sàng.
- [ ] Spring `/actuator/prometheus` có demo Counter/Timer.
- [ ] Prometheus `/-/ready` trả HTTP 200.
- [ ] Bốn jobs có active target và `up=1` sau ổn định.
- [ ] `count(up)=4` và `sum(up)=4`.
- [ ] `demo_requests_total{outcome="ok"}` tăng khi gọi API thành công.
- [ ] `demo_requests_total{outcome="error"}` tăng khi cố ý tạo 500.
- [ ] `demo:requests:rate2m` có kết quả sau đủ scrapes.
- [ ] `demo:errors:ratio2m` tính đúng tỷ lệ theo tổng traffic.
- [ ] `demo_work_duration_seconds_bucket` có samples sau request.
- [ ] `node_cpu_seconds_total` và memory available xuất hiện đúng scope host/VM.

### 35.3. Dashboard và alerts

- [ ] Grafana có datasource UID `prometheus-lab`.
- [ ] Dashboard UID `demo-compose-overview` xuất hiện.
- [ ] Sáu panels có queries đúng và không lỗi datasource.
- [ ] Burst lỗi làm `DemoHighErrorRatio` Pending rồi Firing khi duy trì đủ.
- [ ] Alert xuất hiện trong Alertmanager UI/API.
- [ ] Khi app còn sống, webhook được ghi log/tăng Counter.
- [ ] Dừng app khiến `up=0` và có thể có `SpringAppDown` Firing.
- [ ] Đã ghi rõ app-down webhook không nhận vì receiver chạy cùng app.
- [ ] Khởi động lại app, target UP và alert có thể resolved.
- [ ] Không có notification nào được gửi tới production on-call.

### 35.4. Bảo mật và vòng đời

- [ ] Host ports chỉ bind loopback.
- [ ] Node Exporter host mount chỉ chạy ở môi trường được phép.
- [ ] Không có Docker socket/host secrets được mount vào app.
- [ ] Không mở admin/lifecycle APIs nếu không cần.
- [ ] Đã biết lệnh cleanup giữ volumes và cleanup xóa volumes.
- [ ] Biết định vị logs, source configs và named volumes.
- [ ] Không đánh đồng lab với HA/security/DR production.

## 36. Tắt lab, backup và dọn dẹp an toàn

### 36.1. Dừng containers nhưng giữ dữ liệu

```bash
docker compose down
```

Compose dừng/xóa containers và project network, nhưng các named volumes `prometheus-data`, `grafana-data`, `alertmanager-data` vẫn còn theo hành vi mặc định. Lần sau `docker compose up -d --build` có thể dùng lại dữ liệu ở volumes.

### 36.2. Chỉ xóa volumes khi chủ động mất dữ liệu

```bash
# CẢNH BÁO: XÓA DỮ LIỆU LAB trong named volumes của Compose project.
# Chỉ chạy nếu bạn xác minh đang ở đúng prometheus-compose-lab.
docker compose down -v
```

Nếu muốn giữ lịch sử metrics hoặc Grafana state, **không chạy `-v`**. Trên shared Docker hosts, kiểm tra project name và volumes trước khi thực hiện thao tác phá hủy.

### 36.3. Kiểm tra project/volumes

```bash
docker compose ls
docker compose ps -a
docker volume ls
```

Đây là các lệnh đọc inventory. Không dùng `docker system prune --volumes` theo hướng dẫn chung, vì có thể xóa dữ liệu các project khác.

### 36.4. Backup chỉ có ý nghĩa khi có thể restore

Named volume giúp persistence cục bộ nhưng không đồng nghĩa backup. Nếu cần restore drill, phải snapshot/copy volume một cách nhất quán với tình trạng process (đặc biệt TSDB/WAL) và thử restore vào môi trường riêng. Không copy live TSDB tùy tiện rồi xem là backup production hợp lệ.

### 36.5. Điều chỉnh disk retention

Lab dùng `--storage.tsdb.retention.time=2d`. Nếu thay retention, xem capacity disk và chính sách xóa blocks; giảm retention có thể làm mất historical data không khôi phục được chỉ bằng rollback config. Ghi rõ thời hạn retention trong báo cáo project.

## 37. Bài tập suy luận có đáp án

Các bài tập này có thể giải sau khi đọc và tự dựng lab. Giá trị thực cần đối chiếu với runtime vì traffic, scrape timestamps và máy Linux khác nhau.

### Bài 1. Vì sao URL datasource trong Grafana là `http://prometheus:9090`?

*Đáp án:* Grafana và Prometheus cùng bridge network Compose; Docker DNS phân giải tên service `prometheus`. `localhost` bên trong Grafana container là chính nó.

### Bài 2. Host mở Prometheus tại URL nào?

*Đáp án:* `http://127.0.0.1:9090` vì Compose bind `127.0.0.1:9090:9090`. Không dùng tên `prometheus` từ host nếu không có DNS tương ứng.

### Bài 3. Có mấy services trong Compose, và mấy Prometheus scrape jobs?

*Đáp án:* 5 services (Spring Boot, Prometheus, Node Exporter, Grafana, Alertmanager); 4 scrape jobs (Spring, Prometheus self, Node Exporter, Alertmanager). Grafana **query** Prometheus, không phải một Prometheus scrape target trong cấu hình này.

### Bài 4. Spring Boot dùng endpoint metrics nào?

*Đáp án:* `/actuator/prometheus`, cần Actuator + Micrometer Prometheus registry + web exposure. Không mặc định là `/metrics`.

### Bài 5. `demo.requests` từ Micrometer Counter xuất hiện ở Prometheus theo tên nào?

*Đáp án:* Thông thường `demo_requests_total` theo Prometheus naming conventions; xác minh raw exposition của version được dùng.

### Bài 6. Tại sao không dùng `user_id` làm Counter label?

*Đáp án:* Mỗi user mới tạo thêm series, gây cardinality growth, RAM/TSDB/WAL/remote-write/query cost. Dùng low-cardinality labels như `outcome`.

### Bài 7. 40 requests được gọi trong 4 giây có bảo đảm `rate[2m]=10` req/s không?

*Đáp án:* Không. `rate[2m]` ước lượng tốc độ trên cửa sổ, tính từ samples scrape, có extrapolation và averaging. Raw burst rate và sliding-window average khác nhau.

### Bài 8. Khi nào `up{job="spring-app"}=0`?

*Đáp án:* Khi target vẫn active trong scrape config nhưng Prometheus scrape không thành công; ví dụ app stop hoặc path HTTP lỗi.

### Bài 9. Một target bị `relabel_configs keep` loại có `up=0` không?

*Đáp án:* Không có `up` mới của target đã bị loại trước scrape. Cần xem Service Discovery/dropped targets và `absent`/expected inventory.

### Bài 10. Tại sao `up=1` chưa chứng minh workload không có 500?

*Đáp án:* `up` đo scrape `/actuator/prometheus`, không phải tỷ lệ thành công của `/api/work`. App có thể expose metrics khỏe trong khi business endpoint trả 500.

### Bài 11. Nếu success Counter tăng 90, error Counter tăng 30 trong cùng một cửa sổ đủ đều, tỷ lệ lỗi?

*Đáp án:* `30/(90+30)=0.25=25%`; đơn vị ratio không phải requests/s.

### Bài 12. Hai instances có 1 RPS/50% lỗi và 9 RPS/0% lỗi: tỷ lệ toàn service?

*Đáp án:* `0.5/(1+9)=0.05=5%`. Trung bình 50% và 0% thành 25% sẽ sai vì không cân theo traffic.

### Bài 13. Tại sao recording rule trong lab dùng `sum(rate(counter))`?

*Đáp án:* `rate` trên từng Counter series phát hiện resets; tổng sau đó tạo traffic total. `rate(sum(raw_counter))` có thể che resets giữa instances.

### Bài 14. `demo:errors:ratio2m > 0.20` có nghĩa gì?

*Đáp án:* Tỷ lệ lớn hơn 20%; giá trị 0.20 là fraction, không phải 0,2%.

### Bài 15. Vai trò của traffic gate `demo:requests:rate2m > 0.05`?

*Đáp án:* Chỉ evaluate high-error alert khi traffic đủ ngưỡng ví dụ, giảm noise thấp lưu lượng. Phải có detector riêng nếu không có traffic là sự cố.

### Bài 16. Alert `for:30s` có firing ngay tại lần đầu expression true không?

*Đáp án:* Không. Condition phải true liên tục ít nhất 30s qua các evaluations. Nó có thể Pending trước khi Firing.

### Bài 17. Nếu Prometheus chết hoàn toàn, alert local `absent(up{job="prometheus"})` tự page được không?

*Đáp án:* Không. Không còn local rule evaluator; cần external/meta-monitoring, Watchdog receiver độc lập.

### Bài 18. Vì sao Alertmanager nhận `SpringAppDown` nhưng không POST thành công tới webhook lab?

*Đáp án:* Receiver `/alerts` nằm trong chính Spring Boot đã bị stop. Đây là phụ thuộc vòng có chủ đích của lab, không phù hợp production.

### Bài 19. Có thể dùng `demo_alert_webhooks_total` để xác minh gì?

*Đáp án:* Spring Boot receiver đã xử lý HTTP POST webhook và tăng Counter. Khi app down, không thể lấy sample mới của Counter này từ app.

### Bài 20. `count(up)=4` có chứng minh cả bốn targets UP không?

*Đáp án:* Không. Count đếm series hiện diện, gồm value 0. Với bốn targets active, ba UP một DOWN, `count(up)=4` nhưng `sum(up)=3`.

### Bài 21. CPU Node Exporter trên Docker Desktop tương đương CPU vật lý Windows/macOS không?

*Đáp án:* Không nhất thiết. Phần lớn trường hợp đó là thông tin Linux VM của Docker Desktop, không phải host OS native.

### Bài 22. Tại sao Node Exporter cần `--path.rootfs=/host` khi mount rootfs?

*Đáp án:* Để collectors đọc dữ liệu filesystem host từ bind mount `/host`, thay vì coi rootfs container là host. Các path.procfs/sysfs cần tương ứng với mount.

### Bài 23. Query p95 từ classic histogram phải giữ nhãn nào khi sum?

*Đáp án:* `le`. Biểu thức `sum by(le)(rate(..._bucket[5m]))` rồi `histogram_quantile(0.95,...)` mới có boundaries.

### Bài 24. p95 histogram từ buckets có chính xác bằng p95 raw request latencies không?

*Đáp án:* Không. Đây là ước lượng nội suy dựa bucket distribution; độ chính xác phụ thuộc bucket layout.

### Bài 25. Nếu app vừa start và chưa có hai samples, `rate[2m]` thường thế nào?

*Đáp án:* Không đủ samples để tính rate; query có thể trả empty/no data dù raw Counter đã được expose.

### Bài 26. Tại sao Grafana `allowUiUpdates: false`?

*Đáp án:* Giữ file JSON/Git là nguồn chân lý, tránh UI edits không được version hóa; cần cập nhật file và provisioning polling.

### Bài 27. Grafana UID khác datasource UID ra sao?

*Đáp án:* Dashboard `uid=demo-compose-overview` định danh dashboard; datasource `uid=prometheus-lab` định danh nguồn truy vấn. Panel JSON tham chiếu datasource UID.

### Bài 28. Grafana provider dùng `updateIntervalSeconds:30` vì sao?

*Đáp án:* Grafana polling file source mỗi 30s, tránh phụ thuộc vào bind-mount watch events có thể không được chuyển vào container.

### Bài 29. `docker compose down -v` nguy hiểm gì?

*Đáp án:* Nó xóa named volumes của project, gồm Prometheus TSDB, Alertmanager local state và Grafana DB; không phải lệnh restart thông thường.

### Bài 30. Vì sao cần `promtool test rules` ngoài `check rules`?

*Đáp án:* `check rules` xác minh syntax/parse; unit test kiểm tra expression values/labels và alert firing timeline trên synthetic data có expected đã tính tay.

### Bài 31. `amtool check-config` có chứng minh webhook delivered không?

*Đáp án:* Không. Nó kiểm tra Alertmanager config; cần alert firing/route + webhook receiver log/counter hoặc independent notification sink.

### Bài 32. Retention 2d có nghĩa phục hồi data lâu hơn 2 ngày chắc chắn không?

*Đáp án:* Không. Retention lab xóa blocks theo chính sách, storage failures cũng có thể gây mất dữ liệu. Rollback config không khôi phục blocks đã bị xóa.

### Bài 33. Tại sao phải giới hạn `sleepMs` trong API demo?

*Đáp án:* Giảm nguy cơ tạo các requests ngủ rất lâu/DoS cục bộ và giúp timer samples có phạm vi quan sát dễ tính. Bài clamp trong khoảng 0–2000ms.

### Bài 34. Có nên mount Docker socket vào Node Exporter để thấy host metrics không?

*Đáp án:* Không; không cần và tạo quyền thao tác Docker daemon nghiêm trọng. Dùng bind mounts/namespace đúng mức tối thiểu trong lab được phép.

### Bài 35. Khi nâng Prometheus hoặc Micrometer, vì sao phải kiểm tra metric name thực?

*Đáp án:* Tên/labels/exposition mode có thể đổi theo versions/registry. Rules/dashboard selector dựa tên cũ có thể No Data dù endpoint HTTP 200.

### Bài 36. Bài lab đã chứng minh HA/Grafana backup/remote write dedup chưa?

*Đáp án:* Chưa. Compose chỉ dựng single-node five-service topology, cần bổ sung multi-node/backup/remote storage/HA tests riêng.

## 38. Câu hỏi phỏng vấn dành cho kỹ sư vận hành

**1.** Trình bày đường đi của một Counter từ Spring Boot tới Grafana.

*Gợi ý:* Micrometer registry → Actuator exposition → Prometheus scrape → TSDB/recording rule → Grafana datasource/API → panel.

**2.** Phân biệt `up`, HTTP business error rate và webhook delivery status.

*Gợi ý:* Scrape health, service behavior và notification path là ba tầng khác nhau.

**3.** Vì sao Compose service name hoạt động trong Grafana/Prometheus container nhưng không phải trên host browser?

*Gợi ý:* Docker bridge DNS vs host network namespace.

**4.** Tại sao Counter không được dùng trực tiếp làm RPS?

*Gợi ý:* Counter cumulative; cần `rate` trong range window và xử lý resets.

**5.** Thiết kế recording/alerting rule để phát hiện lỗi >5% trong 10 phút khi traffic >1 RPS.

*Gợi ý:* `sum(rate(errors))/sum(rate(all))`, traffic gate, `for:10m`, labels owner/severity/runbook.

**6.** Nếu app down và Alertmanager route tới webhook trong app ấy, chuyện gì xảy ra?

*Gợi ý:* Alerts vẫn có thể được đánh giá và nhận nhưng receiver không tồn tại; cần receiver độc lập.

**7.** Cách kiểm tra Grafana No Data khi Prometheus query OK?

*Gợi ý:* Datasource UID/URL, dashboard labels, time window, provisioning JSON và folder.

**8.** Node Exporter running trên Docker Desktop sẽ phản ánh host nào?

*Gợi ý:* Linux VM/namespaces, không phải native Windows/macOS.

**9.** So sánh `docker compose restart prometheus` với `POST /-/reload`.

*Gợi ý:* Restart ngừng process tạm thời; reload config cần lifecycle enabled/protection hoặc SIGHUP, có một số flags vẫn cần restart.

**10.** Bạn sẽ phát hiện một target bị relabel drop thay vì scrape failed thế nào?

*Gợi ý:* Service Discovery/dropped targets, active target list, `up` absent vs 0, relabel stage.

**11.** Lỗi cardinality hay xảy ra ở Spring Boot meter tags nào?

*Gợi ý:* request_id, user_id, raw URL, dynamic exception messages; thay bằng low-cardinality route/outcome.

**12.** Cần làm gì để chuyển lab này thành stack production có alerting tin cậy?

*Gợi ý:* HA, secret management, TLS/auth, independent receivers, meta-monitoring Watchdog, backups, capacity planning, SLO runbooks và deployment tests.

## 39. Hướng mở rộng sau khi hoàn thành dự án cơ bản

### 39.1. Thêm Service Discovery có chọn lọc

Thay static targets bằng `file_sd_configs` hoặc Kubernetes `ServiceMonitor` khi đưa app vào cluster. Luyện `relabel_configs`, target labels, namespace selectors, RBAC và việc target bị drop trước scrape.

### 39.2. Recording rules cho latency/availability

Tạo `service:request_duration_seconds:p95_5m` từ classic histogram theo `service`/`le`. Viết synthetic tests/PromQL checks trước khi dùng rule làm business SLO.

### 39.3. Independent alert receiver

Thêm một receiver thứ sáu như webhook sink staging hoặc Alertmanager contact point được phép. Dừng Spring Boot; xác nhận **receiver độc lập vẫn nhận SpringAppDown**. Đây là yêu cầu quan trọng để tiến từ lab tới vận hành.

### 39.4. Blackbox Exporter

Bổ sung probe HTTP để thấy API reachability từ một vantage point khác; so `probe_success` với `up`. Một target scrape UP không chứng minh endpoint business path trả 200.

### 39.5. Grafana variables và template dashboards

Thêm variable `service` và reusable query templates. Khi làm nhiều services, gắn stable service/job labels, tránh dùng `instance` làm dimension business SLI nếu Pods thay đổi.

### 39.6. Remote write / long-term storage

Thử remote write tới backend local được cấp quyền; kiểm tra queue lag, HA external labels/dedup và query consistency trước khi loại TSDB local. Không gửi lab secrets hay metrics sang production tenant.

### 39.7. Tối ưu chi phí

Đo `prometheus_tsdb_head_series`, samples/s, query duration, node/exporter metrics; thay đổi `scrape_interval`/SLO buckets có kiểm soát, đo trước/sau.

### 39.8. Chaos drills

Thử tắt Spring app, Node Exporter, Prometheus hoặc Alertmanager riêng rẽ. Với mỗi lần, ghi: observer nào còn hoạt động, alert ở đâu có thể firing, notification delivery path nào đã mất. Không dùng chaos drills trên production nếu không có change window/rollback/owner.

## 40. Tổng kết dự án và các nguồn tham khảo

### 40.1. Luồng hoàn thành một dự án quan sát

```mermaid
flowchart LR
    FILES["Compose + configs + Java"] --> VALID["compose config<br/>promtool / amtool / JSON"]
    VALID --> BUILD["Build + up 5 services"]
    BUILD --> SCRAPE["4 Prometheus targets"]
    SCRAPE --> PROMQL["TSDB + PromQL rules"]
    PROMQL --> GRAF["6 Grafana panels"]
    PROMQL --> ALERT["Pending -> Firing"]
    ALERT --> AM["Alertmanager nhận"]
    AM --> WEBHOOK["Webhook tới app<br/>lab only"]
    WEBHOOK --> REVIEW["Đọc evidence + giới hạn"]
```

### 40.2. Các nguyên tắc cần ghi nhớ

1. **DNS nội bộ Compose khác host localhost.** Prometheus scrape `spring-app:8080`, Grafana query `prometheus:9090`; browser host sử dụng `127.0.0.1`.
2. **Spring Boot phải có Actuator + Micrometer Prometheus registry** và expose `/actuator/prometheus`; API application 200 không tự bảo đảm metrics endpoint tồn tại.
3. **Counter** có tính tích lũy, dùng `rate`/`increase` cho throughput. **Timer histogram** cung cấp buckets để tính p95 gần đúng bằng `histogram_quantile`.
4. **Nhãn low cardinality** như `outcome=ok/error` dễ tổng hợp. Nhãn request/user ID làm bùng series và chi phí.
5. **Prometheus có bốn scrape jobs** trong lab, lưu TSDB và evaluate recording/alerting rules. `up=1` chỉ xác nhận endpoint scrape được.
6. **Grafana provisioning** dùng datasource UID `prometheus-lab` và dashboard UID `demo-compose-overview`. UID là hợp đồng, không tạo mới mỗi lần export.
7. **Alert firing không đồng nghĩa webhook delivered.** Cần quan sát Alertmanager nhận và Spring Boot `LAB_ALERT_WEBHOOK`/`demo_alert_webhooks_total`.
8. **Webhook receiver đặt cùng Spring Boot là phụ thuộc vòng có chủ đích.** Khi app down, alert vẫn có thể tới Alertmanager nhưng receiver không hoạt động; production cần receiver độc lập.
9. **Node Exporter trên Docker Desktop thường quan sát Linux VM**, không phải trực tiếp Windows/macOS host.
10. **Named volumes không phải backup.** `down` và `down -v` có tác động khác nhau; rollback không hồi phục các TSDB blocks đã bị xóa.
11. **STEP 4 là tạo nội dung**, không phải xác nhận đã chạy Compose, đã gửi webhook thật hoặc đã qua QA học thuật STEP 6.

### 40.3. Bảng kết quả người học cần điền sau khi tự chạy

| Kiểm chứng | Kỳ vọng | Evidence thực tế |
| --- | --- | --- |
| `docker compose config` | Không lỗi, 5 services | Người học điền |
| Spring Boot build/start | Container chạy, health OK | Người học điền |
| Actuator | Có `demo_requests_total`, Timer metrics | Người học điền |
| Prometheus Targets | 4 active, 4 UP sau ổn định | Người học điền |
| Node Exporter | CPU/RAM metrics Linux host/VM | Người học điền |
| Recording rules | RPS/error ratio có samples | Người học điền |
| Grafana datasource | `prometheus-lab` hoạt động | Người học điền |
| Grafana dashboard | `demo-compose-overview`, sáu panels | Người học điền |
| Lỗi giả lập | `DemoHighErrorRatio` Pending rồi Firing | Người học điền |
| Alertmanager | Nhận Firing alert | Người học điền |
| Webhook khi app còn chạy | Có log/counter tăng | Người học điền |
| Dừng Spring Boot | `up=0`, `SpringAppDown` Firing | Người học điền |
| Webhook khi app down | Không thể giao vì receiver nằm trong app | Người học điền |
| Recovery | Spring Boot chạy lại, `up=1` | Người học điền |
| Cleanup | Biết rõ giữ volume và xóa volume | Người học điền |

Nếu chưa thực thi một kiểm tra, đánh dấu **“Chưa chạy”**, không tự ghi PASS. Đây là mẫu nghiệm thu dành cho người học, không phải báo cáo kết quả môi trường thực thi của worker.

### 40.4. Báo cáo thực hành nên có những bằng chứng gì?

- Phiên bản image/digest thực tế, loại host Linux/Docker Desktop, tên Compose project.
- Sơ đồ kiến trúc 5 containers, 4 scrape jobs và các cổng.
- Output của `docker compose config`, `promtool check config/rules/test rules` và `amtool check-config`.
- Raw `/actuator/prometheus` và Prometheus `/api/v1/targets` (ẩn thông tin nhạy cảm).
- Ít nhất ba PromQL queries có giải thích đơn vị, labelset và ý nghĩa.
- Dashboard UID/panels và datasource UID, ảnh hoặc transcript kiểm chứng nếu được phép.
- Timeline HTTP error burst, alert Pending/Firing, Alertmanager nhận, webhook được ghi log.
- Timeline dừng app, `up=0`, alert Firing, webhook không gửi được, khôi phục.
- Một sai cấu hình có chủ đích, phân tích nguyên nhân và cách rollback.
- Nêu rõ các hạn chế về production HA, security, backups và alert receiver independence.

### 40.5. Nguồn tài liệu chính thức và chuyên sâu

- [Docker Compose specification](https://docs.docker.com/reference/compose-file/): `services`, `ports`, `volumes`, `networks`, `environment`, interpolation.
- [Docker Compose CLI](https://docs.docker.com/reference/cli/docker/compose/): `config`, `up`, `run`, `ps`, `logs`, `down`.
- [Docker Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on` và `service_healthy`.
- [Spring Boot — Metrics / Prometheus](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html): Micrometer, registry Prometheus và exposition.
- [Spring Boot — Actuator endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html): `/actuator/prometheus`, health và exposure/security.
- [Micrometer — Prometheus registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html): Counter/Timer naming và scrape format.
- [Micrometer — Histograms and percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): `serviceLevelObjectives` và cumulative buckets.
- [Prometheus — Getting started](https://prometheus.io/docs/prometheus/latest/getting_started/): `prometheus.yml` và targets.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `rule_files`, alertmanagers.
- [Prometheus — Docker installation](https://prometheus.io/docs/prometheus/latest/installation/): image, mounts, TSDB data.
- [Prometheus — Query basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, ranges và staleness.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile` và `absent`.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): eval intervals, recording output.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, labels/annotations.
- [Prometheus — Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `input_series`, `promql_expr_test`, `alert_rule_test`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): targets, rules, alerts, queries.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB, WAL và retention.
- [Node Exporter — Official README](https://github.com/prometheus/node_exporter): Docker host mount flags, `path.rootfs` và container limitations.
- [Grafana — Provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/): datasource/dashboard files, UID, polling và UI edit behavior.
- [Grafana — Prometheus datasource](https://grafana.com/docs/grafana/latest/datasources/prometheus/): Grafana truy vấn Prometheus.
- [Grafana — Dashboard JSON model](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/view-dashboard-json-model/): Classic JSON.
- [Alertmanager — Overview](https://prometheus.io/docs/alerting/latest/alertmanager/): grouping, routing, silences/inhibition.
- [Alertmanager — Configuration](https://prometheus.io/docs/alerting/latest/configuration/): webhook receiver và route intervals.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config`, `check rules`, `test rules`.
