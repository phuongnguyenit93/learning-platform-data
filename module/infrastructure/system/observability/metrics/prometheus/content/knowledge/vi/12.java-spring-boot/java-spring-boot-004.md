# Khai báo đích Prometheus cho từng instance ứng dụng Spring Boot

## Mục tiêu bài học

Trong chương **Java và Spring Boot** của module `OBSERVABILITY_METRICS_PROMETHEUS`, chúng ta tập trung vào một công việc cụ thể: **đưa từng instance ứng dụng Spring Boot vào danh sách đích mà Prometheus sẽ scrape**. Spring Boot thường công bố metrics qua Actuator và Micrometer, còn Prometheus lấy mẫu theo lịch, gắn các nhãn `job`/`instance`, lưu chuỗi thời gian trong TSDB rồi phục vụ PromQL, recording/alerting rules và Grafana.

Một cấu hình tưởng như đúng nhưng chỉ trỏ tới load balancer có thể khiến metrics JVM, request counters và trạng thái từng instance bị pha trộn hoặc bỏ sót. Vì thế, cần thiết kế target theo **instance thật**, hiểu địa chỉ truy cập từ Prometheus, cách service discovery cập nhật danh sách khi scale, và cách kiểm tra mỗi target trong môi trường vận hành.

Sau bài này, người học có thể:

1. Phân biệt **ứng dụng**, **replica/instance**, **scrape target**, **Service/load balancer** và bộ nhãn xác định chuỗi thời gian.
2. Bật endpoint Prometheus của từng Spring Boot instance bằng Actuator và Micrometer, xác định chính xác cổng và đường dẫn quản trị.
3. Tạo `static_configs` cho hai hoặc nhiều instance, hiểu nhãn `job` và `instance` được hình thành ra sao.
4. Dùng `file_sd_configs` và discovery thích hợp cho môi trường động, đồng thời biết vì sao một địa chỉ load balancer không thay thế việc scrape mỗi instance.
5. Triển khai discovery trên Kubernetes bằng `ServiceMonitor`, `PodMonitor` hoặc `kubernetes_sd_configs` và kiểm chứng target được chọn thực sự tương ứng từng Pod.
6. Xác minh target, bảo mật `/actuator/prometheus`, xử lý lỗi `up=0`, target biến mất và nhãn cardinality cao.
7. Thiết kế truy vấn và cảnh báo vừa có **góc nhìn toàn dịch vụ**, vừa giữ được **góc nhìn từng instance** để điều tra lỗi.

## 1. Vì sao phải scrape từng instance?

Giả sử dịch vụ checkout chạy ba instance cùng một phiên bản:

```text
checkout-a:8081  (JVM A, Counter A, Heap A)
checkout-b:8081  (JVM B, Counter B, Heap B)
checkout-c:8081  (JVM C, Counter C, Heap C)
```

Mỗi JVM có bộ nhớ heap, thread, garbage collection, uptime và bộ Counter/Timer riêng. Chẳng hạn, bộ đếm HTTP request:

| Instance | `http_server_requests_seconds_count` (minh họa) | `jvm_memory_used_bytes` (minh họa) |
| --- | ---: | ---: |
| checkout-a | 1.200 | 210 MiB |
| checkout-b | 2.800 | 380 MiB |
| checkout-c | 900 | 175 MiB |

Các giá trị chỉ nhằm minh họa; tên metric xuất ra tùy phiên bản Micrometer, Boot và instrumentation.

Nếu Prometheus scrape từng instance, dữ liệu có thể mang nhãn:

```text
http_server_requests_seconds_count{job="spring-checkout",instance="checkout-a:8081",uri="/checkout",status="200"} 1200
http_server_requests_seconds_count{job="spring-checkout",instance="checkout-b:8081",uri="/checkout",status="200"} 2800
http_server_requests_seconds_count{job="spring-checkout",instance="checkout-c:8081",uri="/checkout",status="200"} 900
```

Ta có thể biết instance nào tăng lỗi, bộ nhớ nào bất thường và cộng lưu lượng từ nhiều JVM đúng cách.

### Điều gì xảy ra nếu chỉ scrape một load balancer?

```mermaid
flowchart TD
    P["Prometheus"] -->|"GET /actuator/prometheus"| LB["checkout.internal:8080<br/>load balancer"]
    LB -->|"lần 1"| A["Spring Boot A"]
    LB -->|"lần 2"| B["Spring Boot B"]
    LB -->|"lần 3"| C["Spring Boot C"]
```

Nếu đường `/actuator/prometheus` qua load balancer được phân phối sang instance khác nhau mỗi lần scrape, Prometheus có thể thấy những bộ Counter độc lập dưới **một target label `instance` cố định** (địa chỉ của load balancer). Kết quả:

- Counter có vẻ giảm hoặc reset liên tục dù không JVM nào restart.
- Histogram, Gauge và JVM metrics xen kẽ từ các Pod khác nhau, không phản ánh một nguồn đo ổn định.
- Chỉ thu được dữ liệu từ instance được chọn ở mỗi lần scrape; những instance còn lại có thể không có mẫu trong kỳ.
- Một instance hỏng nhưng load balancer chỉ đưa request tới instance khỏe sẽ khiến `up=1`, che mất instance hỏng.
- Recording rules và Grafana tổng hợp trên danh tính target giả có thể gây sai tốc độ, phần trăm lỗi hoặc chẩn đoán memory.

**Nguyên tắc:** dùng **địa chỉ đến từng instance/exporter metrics** làm scrape target. Một `Service` Kubernetes vẫn hữu ích để *khám phá* các endpoint Pod phía sau nó, nhưng Prometheus cần thực sự scrape **mỗi endpoint**, không chỉ gọi ClusterIP load-balanced như một địa chỉ duy nhất.

Ngoại lệ phải được thiết kế có chủ đích: một endpoint thực sự **tổng hợp số đo toàn hệ thống** với ngữ nghĩa đúng có thể được scrape như một nguồn aggregate độc lập. Nó không đại diện cho bộ Counter/JVM per-instance của Spring Boot và không thay thế giám sát từng replica.

## 2. Kiến trúc dữ liệu từ Spring Boot tới Prometheus

```mermaid
flowchart LR
    subgraph Pods["Spring Boot instances"]
        A["A: Actuator + Micrometer<br/>/actuator/prometheus"]
        B["B: Actuator + Micrometer<br/>/actuator/prometheus"]
        C["C: Actuator + Micrometer<br/>/actuator/prometheus"]
    end
    D["Static / file SD / K8s SD<br/>ServiceMonitor / PodMonitor"] --> T["Prometheus target manager"]
    T -->|"scrape A"| A
    T -->|"scrape B"| B
    T -->|"scrape C"| C
    A --> S[("Prometheus TSDB")]
    B --> S
    C --> S
    S --> Q["PromQL / recording rules<br/>alerting rules / Grafana"]
```

Ở mỗi lần scrape, Prometheus nhận các mẫu của **một instance**. Tên metric và bộ nhãn, trong đó có `job`, `instance`, xác định danh tính series; một lần thay nhãn sẽ tạo series mới. `scrape_interval` quyết định nhịp thu thập. `evaluation_interval` hoặc interval của rule group quyết định nhịp tính recording/alerting rules; dashboard Grafana có nhịp refresh và `step` truy vấn riêng.

Giữ thiết kế nhãn nhất quán:

| Nhãn | Vai trò | Gợi ý |
| --- | --- | --- |
| `job` | Nhóm các target cùng chức năng scrape | Ví dụ `spring-checkout` |
| `instance` | Danh tính target scrape, thường mặc định từ `__address__` | Đủ phân biệt giữa các replicas |
| `env` | Môi trường | `dev`, `staging`, `prod` |
| `service` | Tên logic ứng dụng | `checkout` |
| `namespace` | Namespace Kubernetes | Hữu ích khi giám sát nhiều namespace |
| `pod` | Tên Pod trong Kubernetes | Hữu ích cho điều tra từng replica nhưng có churn khi rollout |
| `version` | Bản phát hành khi thực sự cần | Chỉ dùng nếu số lượng giá trị có kiểm soát |

Không đưa `request_id`, `user_id` hoặc URL chứa ID biến thiên vào nhãn. Việc scrape đúng từng instance không cứu được hệ thống nếu cardinality tăng không kiểm soát.

## 3. Bật `/actuator/prometheus` cho Spring Boot instance

Spring Boot Actuator tích hợp Micrometer. Để Prometheus scrape được metrics theo cách thông dụng, dự án cần **Actuator** và **Micrometer Prometheus registry**.

### 3.1. Phụ thuộc cho Maven

Trong một dự án Spring Boot sử dụng dependency management tương thích (BOM/parent của Spring Boot), thêm:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Đây là **đoạn dependencies** đưa vào `pom.xml` hiện hữu; không thay toàn bộ file project. Phiên bản các thư viện cần do Spring Boot dependency management đang dùng quản lý. Không tự ghép ngẫu nhiên một phiên bản Micrometer mới với một bản Boot cũ.

### 3.2. Phụ thuộc cho Gradle

Trong dự án Gradle Spring Boot:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

Đoạn trên minh họa cú pháp **Groovy DSL**. Với Kotlin DSL, dùng `implementation("...")` và `runtimeOnly("...")`. Nếu dự án dùng Spring Boot 4.x hoặc cấu trúc starter khác theo bản phát hành, phải kiểm tra hướng dẫn dependencies tương ứng với phiên bản đang sử dụng.

### 3.3. Cấu hình Actuator endpoint

Trong `application.yml`:

```yaml
spring:
  application:
    name: checkout

server:
  port: 8080

management:
  server:
    port: 8081
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
```

Cấu hình này tách **cổng ứng dụng `8080`** và **cổng quản trị `8081`**. Nếu muốn cùng một cổng, bỏ `management.server.port`; khi đó Actuator thường ở cổng của server ứng dụng.

Đường dẫn mặc định để Prometheus đọc là:

```text
http://<host>:8081/actuator/prometheus
```

Trong phần minh họa đường dẫn, `<host>` là ký hiệu thay thế bằng hostname/IP thật. `/actuator/prometheus` **khác** `/actuator/metrics`: endpoint `metrics` trả dữ liệu chẩn đoán JSON theo tên meter, còn `prometheus` trả exposition format phù hợp để Prometheus scrape.

**Điều kiện để endpoint tồn tại và truy cập được:**

- Có dependency Actuator và registry `micrometer-registry-prometheus` tương thích.
- Endpoint `prometheus` được expose qua HTTP (theo mặc định của Spring Boot, không phải tất cả endpoints đều expose).
- Cổng và đường dẫn được truy cập từ môi trường Prometheus; proxy, firewall, network policy và authentication không chặn.
- Một cấu hình Spring Security có thể bảo vệ hoặc chặn endpoint; phải cho phép tài khoản scraper truy cập theo chính sách bảo mật.

**Không bật tất cả endpoints bằng `include: "*"` chỉ để phục vụ Prometheus.** Các endpoint khác như `env`, `heapdump`, `loggers` có nguy cơ tiết lộ dữ liệu hoặc cung cấp thao tác quản trị. Chỉ expose những endpoint cần thiết và giới hạn truy cập theo mạng/quyền.

### 3.4. Cổng và đường dẫn có thể khác mặc định

| Cấu hình | URL metrics thường dùng |
| --- | --- |
| Không đặt `management.server.port`, app cổng 8080 | `http://host:8080/actuator/prometheus` |
| `management.server.port: 8081` | `http://host:8081/actuator/prometheus` |
| `management.endpoints.web.base-path: /manage` | `http://host:management-port/manage/prometheus` |
| `server.servlet.context-path: /api`, không tách management port | Thường `http://host:8080/api/actuator/prometheus` |
| `server.servlet.context-path: /api`, có management port riêng | Management path dựa trên cổng/base-path quản trị riêng, **không** tự thêm `/api` vào trước `/actuator` |

Đối với WebFlux, cũng cần xem `spring.webflux.base-path`. Với management server port riêng, `management.endpoints.web.base-path` là đường dẫn tương đối với `management.server.base-path`. Đừng sửa Prometheus `metrics_path` theo phỏng đoán; hãy kiểm tra URL thực tế bằng HTTP request.

## 4. Lab cơ bản: hai Spring Boot instances trên cùng máy

Mục tiêu là triển khai **hai tiến trình JVM độc lập** chạy cùng một artifact, dùng **hai cổng management riêng**. Ví dụ artifact tên `spring-metrics-lab.jar`; thay bằng tên JAR thật đã build của dự án.

Terminal A:

```bash
java -jar spring-metrics-lab.jar \
  --server.port=18081 \
  --management.server.port=19081 \
  --spring.application.name=checkout
```

Terminal B:

```bash
java -jar spring-metrics-lab.jar \
  --server.port=18082 \
  --management.server.port=19082 \
  --spring.application.name=checkout
```

Với Windows PowerShell, đặt toàn bộ lệnh trên **một dòng** hoặc dùng cú pháp xuống dòng PowerShell phù hợp; dấu `\` ở cuối dòng của ví dụ là cách nối dòng của shell kiểu POSIX.

Hai tiến trình cùng tên logic `checkout` nhưng mỗi tiến trình có heap/JVM, counters và endpoint `/actuator/prometheus` **riêng**. Kiểm tra:

```bash
curl -i http://127.0.0.1:19081/actuator/prometheus
curl -i http://127.0.0.1:19082/actuator/prometheus
```

HTTP 200 và body chứa những dòng như `# HELP`, `# TYPE` và các sample JVM/process là dấu hiệu endpoint đang xuất metrics. Nếu trả 404, kiểm tra dependency, endpoint exposure, base-path và cổng. Nếu 401/403, kiểm tra chính sách xác thực thay vì cho rằng registry hỏng.

Khi chạy các request qua proxy, cần kiểm tra URL mà **Prometheus** sẽ gọi, bởi request từ terminal của developer không chứng minh container/VM khác có thể truy cập giống vậy.

### 4.1. Khai báo **hai** targets trong `prometheus.yml`

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: spring-checkout
    metrics_path: /actuator/prometheus
    scheme: http
    static_configs:
      - targets:
          - "127.0.0.1:19081"
          - "127.0.0.1:19082"
        labels:
          env: lab
          service: checkout
```

**Đọc cấu hình:**

- `job_name: spring-checkout` cung cấp giá trị nhãn `job="spring-checkout"` (trừ khi relabel/label conflict làm thay đổi theo cấu hình).
- Mỗi phần tử `targets` là một **địa chỉ HTTP độc lập**. Prometheus tạo hai target với `instance` mặc định lần lượt là `127.0.0.1:19081` và `127.0.0.1:19082`.
- `metrics_path: /actuator/prometheus` áp dụng cho mỗi target; không cần đi qua ứng dụng HTTP port 18081/18082.
- `env` và `service` là các nhãn tĩnh dùng chung, không làm mất sự phân biệt vì `instance` vẫn riêng.
- `scrape_interval=15s` nghĩa là từng target được scrape theo lịch; query ở Grafana không tạo thêm lần scrape.

Hai target cùng tên application **không sao chép metrics của nhau**. Mỗi instance công bố số đo của chính tiến trình đó, và Prometheus giữ chúng thành các series riêng.

### 4.2. Chạy và kiểm tra cấu hình

Trong môi trường đã cài `promtool`:

```bash
promtool check config prometheus.yml
```

Khởi động/reload Prometheus theo quy trình của lab rồi mở trang **Status → Targets** (hoặc endpoint `/targets` tương ứng phiên bản UI).

Kỳ vọng có hai dòng target cho job `spring-checkout`. Nếu mọi thứ được kết nối, cả hai có trạng thái **UP** sau những lần scrape thành công.

Kiểm tra PromQL:

```promql
up{job="spring-checkout"}

count by (job) (up{job="spring-checkout"})

up{job="spring-checkout",instance="127.0.0.1:19081"}

up{job="spring-checkout",instance="127.0.0.1:19082"}
```

Trong một tình huống lab lý tưởng, `count by(job)(up{job="spring-checkout"})` trả 2 vì có hai series `up`, kể cả một target đang down. Muốn biết bao nhiêu target **scrape thành công**, dùng `sum by(job)(up{job="spring-checkout"})`; chỉ số này cộng các giá trị 0/1 và sẽ nhỏ hơn khi một target down.

**Thử nghiệm có kiểm soát:** dừng riêng Terminal B nhưng giữ A chạy. Khi Prometheus vẫn còn cấu hình target cổng 19082, `up{instance="127.0.0.1:19082"}` sẽ chuyển thành `0` sau lần scrape thất bại; A tiếp tục `up=1`. Đây là sự khác biệt quan trọng giữa một replica lỗi với cả dịch vụ lỗi.

## 5. Nhãn `job` và `instance`: giữ nguồn dữ liệu phân biệt rõ ràng

Prometheus tạo target labels trong quá trình discovery và target relabeling. `job` thường xuất phát từ `job_name`, `instance` mặc định được gán bằng giá trị `__address__` nếu chưa được thiết lập sau relabeling.

Ví dụ response trích từ hai JVM (đơn giản hóa):

```text
# JVM A qua scrape target đầu tiên
jvm_memory_used_bytes{area="heap",job="spring-checkout",instance="127.0.0.1:19081",service="checkout"} 223600000

# JVM B qua scrape target thứ hai
jvm_memory_used_bytes{area="heap",job="spring-checkout",instance="127.0.0.1:19082",service="checkout"} 354100000
```

Đây là **mẫu sau khi Prometheus gắn target labels** để minh họa, không phải body nguyên gốc của ứng dụng. Trong `/actuator/prometheus` do Spring Boot trả trực tiếp có thể **không có** `job` hoặc `instance`, vì chúng được Prometheus gắn ở phía scrape.

### Vì sao không nên gắn cùng `instance="checkout"` cho tất cả replica?

Nếu mọi target bị ghi đè `instance` thành một chuỗi giống nhau và các nhãn còn lại cũng giống nhau, những series có cùng tên metric/tập nhãn có thể trùng danh tính. Điều này làm mất khả năng phân biệt origin, thậm chí gây lỗi duplicate/out-of-order trong quá trình ingest.

Giữ `instance` đủ phân biệt. Nếu cần tên ổn định qua đổi IP hoặc restart:

- Cân nhắc label riêng như `pod`, `node`, `service` để đối chiếu inventory.
- Chấp nhận rằng Pod UID/IP có vòng đời; metric per-instance không nhất thiết duy trì một danh tính bất biến qua rollout.
- Với các yêu cầu aggregating service-level, dùng `sum by (service, env)` hoặc các grouping phù hợp, không xoá mất identity của target gốc.

### Phân biệt nhãn được xuất từ Spring và nhãn do Prometheus gắn

Spring Boot/Micrometer có thể công bố common tag, ví dụ `application="checkout"`. Prometheus thêm `job`, `instance` và nhãn discovery. Khi label name trùng nhau, việc xử lý phụ thuộc `honor_labels`: mặc định Prometheus ưu tiên target labels và có thể đổi nhãn bị xung đột từ dữ liệu nguồn thành `exported_<label>`. Không dựa vào “nhãn của app luôn thắng” hoặc “nhãn của Prometheus luôn thắng” mà bỏ qua cấu hình và kết quả thực tế.

Một ví dụ common tag nếu cần:

```yaml
management:
  metrics:
    tags:
      application: checkout
      env: lab
```

Nhãn `application` do ứng dụng tự xuất có thể giống nhau ở hai JVM và có ích để lọc theo service. Đừng tự thêm `instance` giống nhau vào common tags. Hãy chọn một nơi làm nguồn sự thật cho các nhãn quản trị, tránh tạo xung đột không cần thiết giữa app và discovery.

## 6. Chọn cách khai báo target theo môi trường

`static_configs` phù hợp một vài JVM cố định; các hệ thống autoscaling cần cơ chế cập nhật danh sách instance. Điểm chung của mọi lựa chọn là **mỗi target phải đến được một endpoint metrics của một instance riêng**.

| Môi trường | Cơ chế thường dùng | Đối tượng scrape thực tế | Điểm dễ cấu hình sai |
| --- | --- | --- | --- |
| Lab hai tiến trình JVM | `static_configs` | `127.0.0.1:19081` và `127.0.0.1:19082` | Chỉ khai báo một port |
| VM có inventory | `file_sd_configs` hoặc HTTP SD | Mỗi `VM_IP:management_port` | Quên xóa VM đã dừng |
| Docker Compose hai container | Target theo DNS của từng service | `checkout-a:8081`, `checkout-b:8081` | Dùng `localhost` trong container Prometheus |
| Kubernetes có Prometheus Operator | `ServiceMonitor` hoặc `PodMonitor` | Mỗi Pod endpoint được chọn | Nhầm Service ClusterIP với endpoint của từng Pod |
| Kubernetes không có Operator | `kubernetes_sd_configs`, relabeling | Mỗi Pod/container management port | Thiếu RBAC hoặc lọc label sai |
| Cloud/service registry khác | Native SD, file SD hoặc HTTP SD | Mỗi địa chỉ instance độc lập | Trả về load balancer chung |

Nếu hai scrape jobs vô tình chọn cùng endpoint với các nhãn khác nhau, hệ thống có thể ghi hai bộ series và tổng hợp sai. Cần xác định quyền sở hữu discovery của mỗi job thay vì bật nhiều nguồn discovery một cách tùy tiện.

## 7. File-based discovery cho danh sách JVM thay đổi

Ví dụ dùng `file_sd_configs` khi nhóm vận hành có một hệ thống khác cập nhật inventory.

**Trong `prometheus.yml`:**

```yaml
scrape_configs:
  - job_name: spring-checkout-file-sd
    metrics_path: /actuator/prometheus
    scrape_interval: 15s
    file_sd_configs:
      - files:
          - /etc/prometheus/targets/spring-checkout.yml
        refresh_interval: 30s
```

**File `/etc/prometheus/targets/spring-checkout.yml`:**

```yaml
- targets:
    - "10.30.1.11:8081"
    - "10.30.1.12:8081"
  labels:
    env: staging
    service: checkout
    zone: zone-a

- targets:
    - "10.30.2.15:8081"
  labels:
    env: staging
    service: checkout
    zone: zone-b
```

Ba địa chỉ là **ba endpoint Actuator**. Mỗi lần danh sách cập nhật, Prometheus có thể nhận lại target groups mới mà không cần sửa toàn bộ scrape job. Khi chạy trong Docker, bảo đảm file bên host được **mount** đến đúng đường dẫn container `/etc/prometheus/targets/spring-checkout.yml`.

Nguyên tắc vận hành:

- Địa chỉ phải reachable từ mạng Prometheus; `127.0.0.1` của một container không phải địa chỉ JVM trên host.
- Dùng công cụ sinh snapshot đầy đủ, kiểm tra YAML hợp lệ, ưu tiên ghi file tạm rồi đổi tên nguyên tử; tránh để Prometheus đọc giữa lúc file còn dở dang.
- Khi scale lên, thêm target mới; khi scale xuống, gỡ target không còn tồn tại. Một target bị gỡ sẽ không tự sinh `up=0` lâu dài; chuỗi cũ có thể stale.
- Giữ nhãn ổn định và không đưa secrets/ID động vào target groups.
- File SD dùng YAML hoặc JSON phù hợp; **HTTP SD** là một cơ chế khác với hợp đồng HTTP 200 và JSON target groups.

## 8. Docker Compose: kết nối tới từng container

Trong một Docker Compose network, tên service có thể được phân giải qua DNS nội bộ. Nếu ứng dụng được chạy thành hai services riêng, Prometheus có thể truy cập `checkout-a:8081` và `checkout-b:8081`.

Ví dụ `compose.yaml` (image ứng dụng phải được build trước):

```yaml
services:
  checkout-a:
    image: example/spring-checkout:lab
    environment:
      SERVER_PORT: "8080"
      MANAGEMENT_SERVER_PORT: "8081"
      MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE: "health,prometheus"

  checkout-b:
    image: example/spring-checkout:lab
    environment:
      SERVER_PORT: "8080"
      MANAGEMENT_SERVER_PORT: "8081"
      MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE: "health,prometheus"

  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
    ports:
      - "127.0.0.1:9090:9090"

volumes:
  prometheus-data:
```

Cấu hình target bên trong Compose:

```yaml
scrape_configs:
  - job_name: spring-checkout
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - "checkout-a:8081"
          - "checkout-b:8081"
        labels:
          env: lab
          service: checkout
```

`example/spring-checkout:lab` là tên image minh họa, cần thay bằng image chứa ứng dụng đã bật Actuator Prometheus. Các container trong cùng Compose network không cần publish management port ra host để kết nối với nhau.

**Giới hạn:** nếu một Compose service được scale thành nhiều containers dưới một tên DNS, truy vấn cùng tên service không đảm bảo mỗi lần scrape đến một container cố định. Muốn giám sát từng replica, hãy dùng discovery liệt kê được từng endpoint/container hoặc triển khai target riêng rõ ràng. Không coi DNS trả nhiều địa chỉ hay load balancing là cơ chế scrape per-instance an toàn nếu không kiểm chứng kết quả.

## 9. Kubernetes: một Pod Spring Boot là một instance

Đối với Deployment 3 replicas, Prometheus nên tìm **ba Pod endpoint** thay vì chỉ gọi ClusterIP của một Service.

```mermaid
flowchart LR
  P["Prometheus CR"] -->|"chọn ServiceMonitor"| SM["ServiceMonitor"]
  SM -->|"chọn Service"| SV["Service checkout<br/>port metrics"]
  SV --> ES["EndpointSlices"]
  ES --> A["Pod checkout-1<br/>8081"]
  ES --> B["Pod checkout-2<br/>8081"]
  ES --> C["Pod checkout-3<br/>8081"]
```

### 9.1. Deployment có cổng ứng dụng và cổng quản trị

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: demo
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      containers:
        - name: checkout
          image: example/spring-checkout:lab
          ports:
            - name: web
              containerPort: 8080
            - name: management
              containerPort: 8081
          env:
            - name: SERVER_PORT
              value: "8080"
            - name: MANAGEMENT_SERVER_PORT
              value: "8081"
            - name: MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE
              value: "health,prometheus"
          readinessProbe:
            httpGet:
              path: /actuator/health
              port: management
            initialDelaySeconds: 10
            periodSeconds: 10
```

Đây là manifest mẫu để minh họa quy tắc chọn target, chưa phải hệ thống production hoàn chỉnh: namespace `demo` và image cần tồn tại; cần bổ sung requests/limits, security context, rollout strategy và các điều kiện thực tế theo chính sách cluster.

### 9.2. Service khai báo cổng metrics có tên

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout
  namespace: demo
  labels:
    app: checkout
spec:
  selector:
    app: checkout
  ports:
    - name: web
      port: 8080
      targetPort: web
    - name: metrics
      port: 8081
      targetPort: management
```

Service chọn Pods bằng nhãn `app=checkout`. `metrics` là tên **Service port**; `management` là tên **container port** trong Pod. Hai tên này không đồng nhất về vai trò dù chúng cùng ánh xạ tới TCP 8081.

Service phục vụ kết nối ứng dụng bình thường qua ClusterIP. Khi dùng ServiceMonitor, operator tìm các endpoint đằng sau Service rồi tạo scrape targets cho các Pod/địa chỉ endpoint phù hợp.

### 9.3. ServiceMonitor chọn đúng Service và cổng

Với Prometheus Operator và CRD `ServiceMonitor` đã cài:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout
  namespace: demo
  labels:
    monitoring: platform
spec:
  selector:
    matchLabels:
      app: checkout
  endpoints:
    - port: metrics
      path: /actuator/prometheus
      interval: 15s
      scrapeTimeout: 10s
```

Ba tầng lựa chọn phải khớp:

1. **Prometheus CR chọn ServiceMonitor** theo `serviceMonitorSelector` và `serviceMonitorNamespaceSelector`.
2. **ServiceMonitor chọn Service** theo `spec.selector.matchLabels` cùng phạm vi namespace mà nó được phép tìm.
3. **Service chọn Pods** theo `spec.selector`; endpoints từ các Pod đó trở thành các scrape targets theo cơ chế operator/discovery.

`ServiceMonitor.spec.endpoints[].port` ở đây là **tên cổng Service** `metrics`. Nếu viết `management` theo tên container port, ServiceMonitor này có thể không tìm thấy endpoint phù hợp.

Ví dụ fragment selector của Prometheus CR:

```yaml
spec:
  serviceMonitorSelector:
    matchLabels:
      monitoring: platform
  serviceMonitorNamespaceSelector:
    matchLabels:
      monitoring-enabled: "true"
```

Fragment trên đòi namespace chứa ServiceMonitor (ví dụ `demo`) có nhãn `monitoring-enabled="true"`. Đây là **mẫu lựa chọn**, không phải cấu hình mặc định của mọi chart. Nhiều bản triển khai kube-prometheus-stack có selector theo nhãn release; cần đọc **Prometheus CR thực tế của cluster** khi ServiceMonitor không được chọn.

**Phân biệt namespace selectors:** `serviceMonitorNamespaceSelector` trên Prometheus CR chọn namespace chứa đối tượng ServiceMonitor. `namespaceSelector` trên ServiceMonitor (nếu đặt) chọn namespace chứa các Service được theo dõi. Khi Service và ServiceMonitor cùng namespace `demo`, thường có thể bỏ `ServiceMonitor.spec.namespaceSelector`.

### 9.4. Kiểm chứng ba Pod thành ba targets

Trong môi trường Kubernetes được phép kiểm tra:

```bash
kubectl get pods -n demo -l app=checkout -o wide
kubectl get service checkout -n demo -o yaml
kubectl get endpointslice -n demo -l kubernetes.io/service-name=checkout
kubectl get servicemonitor checkout -n demo -o yaml
```

Trên trang **Targets** của Prometheus, kỳ vọng thấy các địa chỉ Pod endpoint gần dạng:

```text
10.42.1.17:8081  UP
10.42.2.09:8081  UP
10.42.3.25:8081  UP
```

Đây là **IP ví dụ**, không phải output từ cluster thật. Nếu có ba Pod nhưng chỉ hai targets, kiểm tra tình trạng endpoint readiness, nhãn Service selector, cổng và relabeling trước khi kết luận Prometheus tự bỏ ngẫu nhiên một Pod.

### 9.5. PodMonitor nếu không cần Service

`PodMonitor` chọn các Pod trực tiếp:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PodMonitor
metadata:
  name: checkout
  namespace: demo
  labels:
    monitoring: platform
spec:
  selector:
    matchLabels:
      app: checkout
  podMetricsEndpoints:
    - port: management
      path: /actuator/prometheus
      interval: 15s
      scrapeTimeout: 10s
```

Với PodMonitor, `port: management` tham chiếu **tên container port** trong Pod, không phải Service port `metrics`. Prometheus CR cũng phải có `podMonitorSelector`/`podMonitorNamespaceSelector` chọn được resource này.

Không cấu hình cả **ServiceMonitor và PodMonitor** cho cùng Pods/endpoint chỉ để “dự phòng”, vì có thể scrape trùng làm tăng tải và gây nhầm lẫn khi cộng series.

| Tiêu chí | ServiceMonitor | PodMonitor |
| --- | --- | --- |
| Chọn bằng nhãn | Service | Pod |
| Yêu cầu Service | Có | Không |
| Tên cổng endpoint | `spec.ports[].name` của Service | `ports[].name` của container |
| Prometheus CR selector | `serviceMonitorSelector` | `podMonitorSelector` |
| Dùng khi | App đã có Service và muốn discovery qua Service | Workload cần scrape trực tiếp từ Pod |

## 10. Kubernetes discovery trực tiếp khi không dùng Operator

Nếu Prometheus được vận hành bằng `prometheus.yml` thay vì Prometheus Operator, có thể dùng `kubernetes_sd_configs` để khám phá Pods và `relabel_configs` để chỉ giữ các container có tên cổng management.

Ví dụ một job:

```yaml
scrape_configs:
  - job_name: spring-checkout-pods
    metrics_path: /actuator/prometheus
    scrape_interval: 15s
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: ["demo"]
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_label_app]
        regex: checkout
        action: keep

      - source_labels: [__meta_kubernetes_pod_container_port_name]
        regex: management
        action: keep

      - source_labels: [__meta_kubernetes_pod_phase]
        regex: Running
        action: keep

      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod

      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace

      - target_label: service
        replacement: checkout
```

**Đường đi của dữ liệu:**

- `role: pod` tìm Pod/container ports từ Kubernetes API. Với Pod có hai cổng được khai báo `web` và `management`, Prometheus có thể khám phá cả hai, nên cần filter theo `__meta_kubernetes_pod_container_port_name="management"`.
- `__meta_kubernetes_pod_label_app` lấy từ label `app` của Pod; rule `keep` chỉ chọn checkout.
- `__meta_kubernetes_pod_phase` lọc Pods có phase `Running`; không có nghĩa mọi Pod đang chạy đều có endpoint sẵn sàng hoặc đủ điều kiện nhận traffic.
- `__meta_kubernetes_pod_name` và `__meta_kubernetes_namespace` là nhãn tạm thời. Sao chép chúng sang `pod` và `namespace` giúp PromQL tách target theo instance.
- `instance` mặc định vẫn là địa chỉ `PodIP:managementPort` sau target relabeling (nếu không có rule ghi đè). Khi Pod bị thay, target mới có địa chỉ/nhãn phù hợp vòng đời của nó.

**Yêu cầu môi trường:** Prometheus phải có quyền Kubernetes API phù hợp để list/watch Pods trong namespace được chọn, có mạng tới Pod IP/management port, và có CA/token nếu chạy trong cluster. Với `role: endpointslice` cần quyền đọc EndpointSlices và có thể dùng thêm metadata Service; đó là một cách khác phù hợp khi discovery qua Service. Cấu hình trên dùng `role: pod` nên không cần tự chuyển sang EndpointSlice.

Trong một cluster đã dùng Operator, không cần tạo job native này song song với ServiceMonitor cho cùng Pod, trừ khi cố ý vận hành nhiều scrape jobs với mục đích khác nhau.

## 11. Scale và vòng đời target: thay đổi số replica không đồng nghĩa lỗi scrape

Giả sử Deployment checkout từ 2 tăng lên 4 replicas:

```text
Trước scale:
  Pod A → PodIP-A:8081   up=1
  Pod B → PodIP-B:8081   up=1

Sau scale thành công:
  Pod A → PodIP-A:8081   up=1
  Pod B → PodIP-B:8081   up=1
  Pod C → PodIP-C:8081   up=1
  Pod D → PodIP-D:8081   up=1
```

Với discovery phù hợp, Prometheus thêm hai target mới khi inventory/EndpointSlices/Pod discovery cập nhật. Mỗi target bắt đầu có series khi lần scrape thành công đầu tiên kết thúc. Điều này có thể trễ so với thời điểm Kubernetes tạo Pod do lịch discovery, readiness, startup, scrape interval và network.

Khi rollout thay Pod A bằng Pod E:

- Pod A bị xóa khỏi discovery: time series `up` và các metric JVM của nó có thể trở thành stale trong instant query, nhưng dữ liệu lịch sử vẫn tồn tại đến khi hết retention.
- Pod E được thêm: metrics mới thường có nhãn `instance`/`pod` khác. Counter của E bắt đầu từ trạng thái của chính tiến trình E, không “nối tiếp” Counter của A.
- Grafana theo `service` vẫn có thể hiển thị xu hướng tổng hợp; Grafana theo `pod` sẽ cho thấy hai lifecycle khác nhau. Không cố giữ cùng một label `instance` cho A và E để giả vờ chúng là một JVM bất biến.

### 11.1. `up=0` khác với không có series `up`

| Quan sát | Ý nghĩa gần nhất | Cần kiểm tra tiếp |
| --- | --- | --- |
| `up{instance="A"}=1` | Prometheus scrape endpoint A thành công | Chất lượng metrics, backend/health riêng |
| `up{instance="A"}=0` | A vẫn là target nhưng scrape thất bại | Network, cổng, Actuator, auth, timeout, response |
| Không có `up` cho A sau rollout | A có thể đã bị xóa khỏi discovery hoặc series stale | Kubernetes Pod lifecycle, selectors, ServiceMonitor |
| Không có bất kỳ `up{job="spring-checkout"}` nào | Job có thể chưa discovery target hoặc không còn tồn tại | Prometheus config, ServiceMonitor selectors, namespace/RBAC |
| `up=1` nhưng metrics custom thiếu | Scrape được response, metric chưa được instrument hoặc label selector sai | Micrometer registry, meter names, code, filtered metrics |

Không nhầm “không còn Pod A sau rolling update” với “Pod A bị down”. Nó không còn là mục tiêu scrape nên `up=0` không phải biểu diễn chuẩn của việc Pod bị xóa.

### 11.2. Theo dõi expected replicas và actual targets

Đối với job luôn phải có tối thiểu một replica, có thể dùng `absent(up{job="spring-checkout"})` để phát hiện mất **toàn bộ job**. Nhưng nó không phát hiện khi một trong ba Pods biến mất khỏi discovery mà hai Pods còn lại vẫn khỏe.

Để đối chiếu số replica kỳ vọng với số target thật, cần nguồn inventory đáng tin, chẳng hạn **kube-state-metrics** nếu đã triển khai, hoặc một metric kỳ vọng từ hệ thống điều phối:

- `kube_deployment_spec_replicas` là số replicas mong muốn của Deployment.
- `kube_deployment_status_replicas_available` là số replicas Kubernetes coi là available.
- `count(up{job="..."})` là số time series `up` mà Prometheus đang thấy; bao gồm cả `up=0`, và kết quả có thể rỗng khi không có đầu vào.
- `sum(up{job="..."})` phản ánh tổng số targets có scrape thành công trong những series hiện tồn tại.

Những metric kube-state-metrics chỉ có khi đã chạy và scrape được exporter tương ứng, và labels/nhãn `job` có thể khác nhau giữa các bản cài. Khi so sánh cần **khớp namespace và deployment/service**, tránh cộng nhầm những workloads không liên quan. Đừng xây alert “mất một Pod” chỉ dựa vào `up==0`.

## 12. PromQL: giữ góc nhìn từng instance và tổng hợp toàn dịch vụ

Sau khi target đã được scrape, hãy bắt đầu bằng `up` và xem các tên metric thực được xuất. Spring Boot sử dụng meter names của Micrometer; khi trình bày trong Prometheus exposition, tên được chuẩn hóa. Ví dụ Timer `http.server.requests` thường tạo các series có tiền tố `http_server_requests_seconds`, tùy phiên bản và loại meter.

### 12.1. Scrape health per instance

```promql
up{job="spring-checkout"}

# Liệt kê số instance đang được biết:
count by (job) (up{job="spring-checkout"})

# Tổng instance scrape được:
sum by (job) (up{job="spring-checkout"})

# Những instance đã được discovery nhưng scrape lỗi:
up{job="spring-checkout"} == 0
```

Lưu ý: với Prometheus Operator, `job` có thể được sinh theo tên Service/ServiceMonitor hoặc cấu hình operator, không nhất thiết là `spring-checkout`. Hãy lấy **labels thật từ `/api/v1/targets` hoặc query `up`** trước khi dùng nguyên các selector trên.

### 12.2. JVM memory riêng theo instance

Ví dụ với meter heap memory phổ biến:

```promql
sum by (instance) (
  jvm_memory_used_bytes{job="spring-checkout",area="heap"}
)
```

Mỗi kết quả biểu diễn một target JVM. Nếu metric nguồn có label pool/id, hàm `sum by(instance)` gộp các pool bên trong **cùng một instance**. Nếu cần so sánh ứng dụng, dùng nhãn `service`/`namespace` theo cấu hình discovery thực tế.

Không cộng heap của nhiều JVM rồi diễn giải thành “heap một JVM”; đó là số tổng cộng nhiều process.

### 12.3. Tốc độ request và lỗi HTTP

Với metric HTTP server Timer phù hợp:

```promql
# Request mỗi giây, chia theo instance:
sum by (instance) (
  rate(http_server_requests_seconds_count{job="spring-checkout"}[5m])
)

# Tổng request mỗi giây của toàn bộ dịch vụ:
sum by (service) (
  rate(http_server_requests_seconds_count{job="spring-checkout"}[5m])
)

# Tốc độ HTTP 5xx theo instance:
sum by (instance) (
  rate(
    http_server_requests_seconds_count{
      job="spring-checkout",
      status=~"5.."
    }[5m]
  )
)
```

**Tính `rate` trước `sum`** để xử lý counter reset của từng JVM khi restart. Nếu tổng hợp Counter trước rồi mới tính `rate`, sự thay đổi tập replicas và reset của từng source có thể làm tốc độ sai.

Không phải mọi version/stack đều xuất cùng tên metric HTTP hay cùng label `status`. Hãy xác minh `/actuator/prometheus` và API Prometheus thay vì sao chép selector từ ví dụ mà không kiểm tra.

Cửa sổ `[5m]` là khoảng dữ liệu đầu vào cho rate, không phải chu kỳ scrape. Với `scrape_interval=15s`, cửa sổ 5 phút thường cho đủ samples khi target hoạt động; rate cần tối thiểu hai samples trong cửa sổ để trả kết quả.

### 12.4. Recording/alerting rules dùng chung

Ví dụ recording rule (tên `service` phải có trong target labels nếu muốn tổng hợp theo nó):

```yaml
groups:
  - name: checkout-http
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_server_requests_seconds_count{
              service="checkout"
            }[5m])
          )
      - alert: CheckoutInstanceScrapeFailed
        expr: up{service="checkout"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Không scrape được instance {{ $labels.instance }}"
```

Rule thứ nhất tạo series **tổng lưu lượng**; rule thứ hai giữ **nhãn instance** để báo target cụ thể. Không sửa rule `up==0` thành một cảnh báo duy nhất cho toàn dịch vụ nếu yêu cầu vận hành cần biết Pod nào bị lỗi.

Một alert khác cho tình huống **mất toàn bộ target** có thể dùng:

```promql
absent(up{service="checkout"})
```

Chỉ áp dụng khi hệ thống kỳ vọng dịch vụ luôn có ít nhất một replica; một batch hoặc môi trường tắt theo lịch có thể hợp lệ khi danh sách rỗng.

## 13. Bảo vệ cổng Actuator và tài nguyên của ứng dụng

Endpoint `/actuator/prometheus` thường chứa thông tin như JVM, tên thread, route, thành phần framework hoặc các nhãn môi trường. Nó là một endpoint quản trị có thể tiết lộ cấu trúc nội bộ nếu mở công khai.

Các nguyên tắc:

1. **Chỉ expose endpoint cần thiết:** `management.endpoints.web.exposure.include=health,prometheus` cho lab, và xét nhu cầu thật trong production. Không mở tất cả endpoints chỉ để scrape.
2. **Phân tách cổng khi phù hợp:** `management.server.port` cho phép chạy management trên cổng riêng. Cổng này chỉ cần truy cập từ Prometheus và các hệ thống giám sát được phép.
3. **Giới hạn đường mạng:** NetworkPolicy, security groups, ACL/firewall hoặc reverse proxy có kiểm soát; không yêu cầu publish metrics ra Internet.
4. **Xác thực nếu chính sách yêu cầu:** Spring Security có thể bảo vệ endpoint; Prometheus cần cấu hình `basic_auth`, `authorization`, TLS/client certificate hoặc cơ chế phù hợp. Không đưa mật khẩu/token vào nhãn metrics.
5. **Không nhầm binds:** `management.server.address: 127.0.0.1` nếu áp dụng bên trong container có thể khiến Prometheus bên ngoài Pod/container không kết nối được, dù `curl localhost` bên trong container hoạt động.
6. **Scrape không được gây tải quá mức:** Actuator/Micrometer có chi phí tạo exposition; chọn interval hợp lý, hạn chế số labels và meter families quá lớn.

Ví dụ scrape qua HTTPS với CA và token đọc từ file (chỉ là fragment, cần file/cert thật):

```yaml
scrape_configs:
  - job_name: spring-secure
    scheme: https
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["checkout-a.internal:8443"]
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/checkout-token
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.pem
```

Nếu ứng dụng sử dụng Spring Security tự khai báo `SecurityFilterChain`, quy tắc truy cập endpoint do ứng dụng cấu hình có thể khác các mặc định của Spring Boot. Khi gặp HTTP 401/403, cần rà soát authentication/authorization đúng cách, không vô hiệu hóa toàn bộ security.

### Cảnh báo về nhãn cardinality

Khi có nhiều replicas, một metric như `http_server_requests_seconds_count` thường có nhãn `method`, `uri`, `status`, `exception` và `outcome` tùy stack. Không thêm nhãn route chứa ID cụ thể, username, session hoặc request ID.

Ví dụ 10 instances × 6 HTTP methods × 20 routes chuẩn hóa × 5 nhóm status × 2 outcomes có thể tạo tối đa khoảng **12.000 series** chỉ từ một metric family nếu mọi tổ hợp xuất hiện. Nếu có histogram buckets, số series còn tăng theo số buckets. Việc tăng replicas và số labels cùng lúc dễ làm TSDB/PromQL tốn tài nguyên.

## 14. Runbook: target Spring Boot không xuất hiện hoặc `UP=0`

| Triệu chứng | Khả năng nguyên nhân | Hướng kiểm tra |
| --- | --- | --- |
| `/actuator/prometheus` trả 404 | Thiếu registry, endpoint chưa expose, sai context path, sai cổng | Kiểm tra dependencies và `application.yml`, đường dẫn thật |
| `/actuator/prometheus` trả 401/403 | Spring Security, gateway hoặc proxy chặn | Xác minh credential/authorization, network rules |
| `/actuator/prometheus` trả 200 nhưng Prometheus báo scrape lỗi | Response sai format/header, timeout, network từ Prometheus khác host, duplicate series | Targets `lastError`, `curl -i` trong cùng môi trường |
| Target không xuất hiện trong `/targets` | Chưa khai báo, SD không phát hiện, relabel drop, monitor không được chọn | Service Discovery, cấu hình job, ServiceMonitor/PodMonitor selectors |
| Chỉ thấy một target cho ba replicas | Scrape Service ClusterIP/load balancer hoặc thiếu endpoint discovery | Kiểm tra `scrapeUrl` và `instance`, EndpointSlices/PodMonitor |
| Target `UP=0` chỉ khi chạy Docker | `localhost`/host IP sai trong container | Dùng DNS service/địa chỉ container có thể kết nối |
| Target `UP=0` trong Kubernetes | NetworkPolicy, Pod chưa ready, cổng/port name sai, Actuator bind localhost | Kiểm tra Pod IP:port và chính sách mạng |
| Target xuất hiện nhưng metrics custom trống | Meter chưa được đăng ký, không có sự kiện, tag/query sai | Đọc body exporter, Micrometer meter names |
| `count(up)` khác replicas Kubernetes | Lifecycle/readiness/filter, SD trễ, target drop hoặc scrape trùng | So sánh Pods, EndpointSlices, active/dropped targets |
| `up=1` nhưng app không khỏe | Actuator metrics endpoint trả 200, lỗi nghiệp vụ nằm ở chỗ khác | `/actuator/health`, business metrics và logs |
| Metrics chập chờn qua các kỳ scrape | Scrape load balancer đi nhiều JVM hoặc target không ổn định | Kiểm tra identity target, Counter resets và đường network |
| Series bùng nổ sau rollout | Thêm tags động hoặc duplicate scrape jobs | Kiểm tra `prometheus_tsdb_head_series`, sample counts và labels |
| Grafana “No data” sau đổi deployment | `instance`/`pod` đổi, selectors hardcode tên cũ | Query theo `service`/`namespace` và kiểm tra series mới |

### 14.1. Chẩn đoán theo thứ tự từ xa đến gần

1. Mở **Targets** của Prometheus, xác định số targets, `job`, `instance`, `scrapeUrl`, health và `lastError`. Với Prometheus Operator, đừng mặc định `job` bằng tên tự đặt trong lab static config.
2. Nếu target **không tồn tại**, kiểm tra SD trước: static list, file SD, Pod/Service labels, Prometheus CR selectors, RBAC, endpoint port names.
3. Nếu target **có nhưng DOWN**, thử kết nối HTTP từ môi trường mạng Prometheus tới chính `scrapeUrl` (cổng management, path, TLS/auth), rồi xem log ứng dụng.
4. Nếu target **UP nhưng thiếu metric**, xem exposition thật và Micrometer registry, cấu hình meter filter, labels/metric name. Nhớ `up=1` không bảo đảm mọi metric nghiệp vụ có mặt.
5. Nếu số liệu **sai hoặc biến động**, kiểm tra có scrape qua load balancer không, các nhãn target có ổn định không, Counter bị reset hay query gộp sai thứ tự `rate`/`sum`.
6. Nếu tải tăng sau scale, đo `scrape_duration_seconds`, `scrape_samples_scraped`, số TSDB head series và thời gian rule/query.

### 14.2. API hữu ích

```bash
# Danh sách active/dropped targets:
curl -fsS "http://127.0.0.1:9090/api/v1/targets?state=any"

# Query trạng thái scrape:
curl -G "http://127.0.0.1:9090/api/v1/query" \
  --data-urlencode 'query=up{job="spring-checkout"}'
```

Khi Prometheus chạy bên ngoài máy cá nhân hoặc có xác thực, chỉnh URL/cổng/credential phù hợp. Các API này chỉ **quan sát trạng thái**, không thay thế kiểm tra HTTP exposition trực tiếp.

## 15. Thực hành: kiểm tra đủ hai instance và xử lý khi một instance dừng

**Bối cảnh:** Bạn đã bật Actuator/Micrometer và chạy hai JVM trên các cổng `19081` và `19082`, Prometheus scrape bằng `static_configs`.

Thực hiện theo trình tự:

1. Truy cập độc lập hai URL `http://127.0.0.1:19081/actuator/prometheus` và `http://127.0.0.1:19082/actuator/prometheus`, xác nhận cả hai có dữ liệu JVM/process hợp lệ.
2. Kiểm tra cấu hình bằng `promtool check config prometheus.yml`. Đảm bảo job có **hai** phần tử trong `targets`.
3. Quan sát trang Targets: phải có hai target khác `instance`, trạng thái UP sau scrape.
4. Chạy `count by (job) (up{job="spring-checkout"})`; trong lab tĩnh ban đầu kết quả kỳ vọng là 2.
5. Dừng JVM B. Sau lần scrape lỗi, `up{instance="127.0.0.1:19082"}` dự kiến về 0; `up` của JVM A vẫn 1. `sum by(job) (up{job="spring-checkout"})` về 1.
6. Khởi động lại JVM B. Quan sát `up` quay về 1, và chú ý các Counter của JVM B có thể bắt đầu lại từ 0. Truy vấn `rate` trên từng series thay vì so sánh tổng Counter tuyệt đối giữa hai JVM.
7. Nếu chạy Kubernetes, thử scale Deployment từ 2 lên 3 rồi trở về 2; đối chiếu Pods, EndpointSlices, Targets và labels. Không diễn giải Pod vừa bị xóa như scrape failure vô hạn.

**Tiêu chí PASS:** số target tương ứng số instance được cấu hình hoặc discover (trong trạng thái readiness hợp lệ), mỗi target có identity khác nhau, lỗi một instance không làm mất dữ liệu của instance còn lại, và service-level PromQL tổng hợp trên các samples đúng.

### Bài tập mở rộng: phát hiện một instance bị xóa khỏi inventory

Với `file_sd_configs`, gỡ dòng `"10.30.1.12:8081"` rồi kiểm tra `up{instance="10.30.1.12:8081"}`. Nó không bắt buộc chuyển thành 0; khi Prometheus ngừng theo dõi, series có thể stale. Để biết **đủ số replicas** cần nguồn sự thật về inventory kỳ vọng, như kube-state-metrics hoặc bản ghi từ hệ thống quản lý deployment.

## 16. Câu hỏi tự kiểm tra

**1.** Một Spring Boot Deployment có 4 replicas, nhưng Prometheus chỉ scrape `checkout.demo.svc:8081` qua ClusterIP một lần. Có chứng minh cả 4 replicas khỏe không?

**Đáp án:** Không. Một request qua ClusterIP thường đi tới một endpoint được chọn; `up=1` chỉ chứng minh scrape của địa chỉ load-balanced đã thành công. Hãy cấu hình discovery từng Pod/endpoint và xem 4 targets riêng.

**2.** App chạy HTTP port 8080, `management.server.port=8081`. Prometheus phải dùng target port nào?

**Đáp án:** Port 8081 với `metrics_path: /actuator/prometheus` nếu không đổi base path hoặc cấu hình server khác.

**3.** `/actuator/metrics` và `/actuator/prometheus` khác nhau thế nào?

**Đáp án:** `/actuator/metrics` phục vụ tra cứu meter dạng chẩn đoán; `/actuator/prometheus` xuất mẫu theo định dạng Prometheus scrape.

**4.** Tại sao `job="checkout"` giống nhau trên nhiều targets không gây trùng series?

**Đáp án:** Các targets có nhãn khác nhau, thường là `instance`, và có thể thêm `pod`/`namespace`. Nhãn `job` dùng để nhóm các instance cùng chức năng.

**5.** Khi Pod bị xóa khỏi discovery, `up` của nó có nhất thiết bằng 0 không?

**Đáp án:** Không. Series có thể biến mất/stale. `up=0` dành cho target còn được theo dõi nhưng scrape lỗi.

**6.** Trong ServiceMonitor, `port: metrics` phải khớp với trường nào?

**Đáp án:** Tên `Service.spec.ports[].name`. Trong PodMonitor, `port: management` khớp với tên container port.

**7.** Prometheus không thấy ServiceMonitor dù Service và Pods hoạt động. Kiểm tra gì?

**Đáp án:** Prometheus CR `serviceMonitorSelector`, `serviceMonitorNamespaceSelector`, nhãn của ServiceMonitor, namespace, RBAC và cấu hình Operator.

**8.** Khi cộng tốc độ request từ các JVM, thứ tự xử lý Counter chuẩn là gì?

**Đáp án:** `rate` trên từng series trước, sau đó `sum by(service)` hoặc nhóm cần thiết. Tránh cộng counters trước rồi rate.

**9.** `count(up)` và `sum(up)` khác nhau thế nào?

**Đáp án:** `count` đếm các series `up` có mặt kể cả bằng 0; `sum` cộng các giá trị 0/1, phản ánh số target scrape thành công trong các series đó.

**10.** Một dashboard theo `pod="checkout-xyz"` đột nhiên No data sau rollout. Điều gì có thể xảy ra?

**Đáp án:** Pod cũ đã bị thay bằng Pod mới có nhãn khác; hãy truy vấn theo service/namespace hoặc xác định đúng Pod hiện tại, tránh coi Pod mất khỏi discovery là lỗi scrape.

## 17. Checklist triển khai mỗi instance Spring Boot

- [ ] Mỗi JVM/Pod có `/actuator/prometheus` riêng; đã cài Actuator và Micrometer Prometheus registry phù hợp.
- [ ] Endpoint đã được expose có chủ đích; management port/base-path được xác định bằng URL thực tế.
- [ ] Cổng và đường dẫn scrape reachable từ **mạng Prometheus**, không chỉ từ trình duyệt host.
- [ ] Target discovery trả **mỗi instance một endpoint**, không chỉ một load balancer chung.
- [ ] `job` và `instance` giúp phân biệt nguồn; không ép tất cả replicas vào cùng bộ nhãn.
- [ ] Với file SD, inventory được cập nhật đầy đủ và ghi an toàn.
- [ ] Với Docker Compose, dùng DNS/địa chỉ container đúng ngữ cảnh.
- [ ] Với ServiceMonitor, nhãn của Monitor được Prometheus CR chọn, nhãn Service đúng, `endpoints[].port` trùng tên Service port.
- [ ] Với PodMonitor, Pod labels đúng, `podMetricsEndpoints[].port` trùng tên container port.
- [ ] Với native Kubernetes SD, đã cấu hình RBAC, role, namespace, relabeling và cổng management.
- [ ] Không scrape trùng một Pod qua nhiều jobs/Monitors ngoài ý định.
- [ ] Đã xem trang Targets hoặc `/api/v1/targets?state=any`: đúng số target, `scrapeUrl` và labels.
- [ ] Đã thử `up=1`, `up=0` và target biến mất; có runbook riêng cho từng tình huống.
- [ ] PromQL tính `rate` trước khi tổng hợp counters, giữ được góc nhìn service và instance.
- [ ] Actuator management endpoints được bảo vệ bằng phân quyền mạng/TLS/auth phù hợp.
- [ ] Đã kiểm soát cardinality của HTTP metrics và số replicas; đo ingest, TSDB series và chi phí truy vấn.
- [ ] Khi ứng dụng scale/rollout, dashboards và alerts không phụ thuộc cứng vào tên Pod cũ.

## Tài liệu tham khảo

- [Spring Boot — Metrics và Prometheus](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Actuator, Micrometer, registry, `/actuator/prometheus` và tên meter.
- [Spring Boot — Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposure, endpoint access và bảo mật quản trị.
- [Spring Boot — Monitoring and Management over HTTP](https://docs.spring.io/spring-boot/reference/actuator/monitoring.html): `management.server.port`, base-path và context path.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `static_configs`, `file_sd_configs`, `kubernetes_sd_configs`, relabeling và labels.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant vector, staleness và lookback.
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/): chọn Counter/Gauge/Histogram và đo metrics ứng dụng.
- [Prometheus — Naming](https://prometheus.io/docs/practices/naming/): labels, đơn vị và cardinality.
- [Prometheus Operator — Getting Started](https://prometheus-operator.dev/docs/developer/getting-started/): `ServiceMonitor`, `PodMonitor` và cách Prometheus chọn monitors.
- [Prometheus Operator — API Reference](https://prometheus-operator.dev/docs/api-reference/api/): selector, port và các trường của custom resources.
- [Kubernetes — Services và EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/service/): Service selector và endpoint discovery.
