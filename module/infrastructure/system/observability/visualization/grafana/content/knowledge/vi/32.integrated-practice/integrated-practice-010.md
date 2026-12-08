# Thiết kế dashboard ứng dụng Spring Boot có dữ liệu thiếu và lỗi mô phỏng

Một đội phát triển vừa triển khai ứng dụng Spring Boot xử lý đơn hàng. Dashboard Grafana đang hiển thị lưu lượng, nhưng khi một dependency chậm hoặc endpoint trả HTTP 503, người trực không biết lỗi bắt đầu từ đâu. Có lúc biểu đồ biến mất hoàn toàn; có lúc giá trị bằng 0 bị hiểu nhầm là ứng dụng khỏe. Để thiết kế dashboard đáng tin, ta cần chủ động tạo cả **traffic bình thường**, **lỗi có kiểm soát**, **độ trễ cao** và **khoảng trống dữ liệu**, rồi quan sát cách Prometheus và Grafana thể hiện từng tình trạng.

Bài thực hành thuộc chương **Thực hành tổng hợp** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module tập trung thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; người học dùng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Bài này hướng dẫn xây dựng dashboard cho **ứng dụng Spring Boot có dữ liệu thiếu và lỗi mô phỏng**, từ instrumentation đến dashboard và kiểm thử.

Sau bài này, người học có thể:

- Bật Spring Boot Actuator và Micrometer Prometheus registry để xuất metrics.
- Cấu hình Prometheus scrape endpoint của Spring Boot.
- Xác nhận metric names, labels, counters và histogram trong Explore.
- Tạo traffic thành công, HTTP 5xx và request chậm trong môi trường lab.
- Phân biệt giá trị 0, No data, scrape target down và metric chưa từng được tạo.
- Viết PromQL cho request rate, error ratio, latency p95 và scrape health.
- Thiết kế dashboard variables, panels, thresholds, annotations và data links.
- Mô phỏng một khoảng trống dữ liệu mà không làm sai lệch số liệu.
- Kiểm tra hành vi dashboard khi ứng dụng hồi phục.
- Ghi bằng chứng, giới hạn và kế hoạch dọn dẹp sau thực hành.

**Phạm vi an toàn:** mọi lỗi và khoảng trống dữ liệu trong bài chỉ được tạo trên ứng dụng local/lab được phép. Không dừng service, đổi scrape config, tạo tải hoặc gây lỗi trên production. Các phiên bản Spring Boot, Micrometer, Prometheus và Grafana có thể khác; luôn kiểm tra metric schema thực tế trước khi sao chép query.

## 1. Kịch bản, kiến trúc và tiêu chí hoàn thành

### 1.1. Kịch bản lab

Ứng dụng mẫu có tên `orders-api`, chạy Spring Boot và cung cấp ba endpoint:

| Endpoint | Hành vi dự kiến | Tín hiệu quan sát |
| --- | --- | --- |
| `GET /lab/ok` | Trả HTTP 200 nhanh | Request counter tăng, latency thấp |
| `GET /lab/fail` | Trả HTTP 503 có chủ đích | Counter tăng, status label 5xx xuất hiện |
| `GET /lab/slow` | Chờ khoảng 1–2 giây rồi trả HTTP 200 | Histogram latency dịch chuyển |

Một Prometheus instance scrape endpoint `/actuator/prometheus`. Grafana kết nối Prometheus và hiển thị dashboard. Nếu lab có Loki và Tempo, người học có thể mở rộng logs/traces; chúng không bắt buộc để kiểm tra metrics và dữ liệu thiếu.

### 1.2. Kiến trúc logic

```mermaid
flowchart LR
    U["Người học / test traffic"] --> A["Spring Boot orders-api"]
    A --> M["Actuator + Micrometer"]
    M --> P["/actuator/prometheus"]
    P --> PR["Prometheus scrape + TSDB"]
    PR --> G["Grafana panels / Explore"]
    G --> D["Dashboard: traffic, errors, latency, scrape health"]
    G -. "optional drilldown" .-> L["Loki logs"]
    G -. "optional drilldown" .-> T["Tempo traces"]
```

Prometheus chủ động scrape ứng dụng; Grafana truy vấn Prometheus khi cần vẽ panel. Grafana không tự tạo metrics, và việc endpoint `/actuator/prometheus` trả HTTP 200 chưa chứng minh mọi business metrics đã được tạo.

### 1.3. Các trạng thái phải phân biệt

| Trạng thái | `up` của target | HTTP request metric | Ý nghĩa |
| --- | ---: | --- | --- |
| Ứng dụng được scrape, có traffic thành công | 1 | Có samples | Có dữ liệu để tính RED |
| Có request trả 503 | 1 | Có samples với status 5xx | Ứng dụng vẫn được scrape; request gặp lỗi |
| Chưa có request trong lúc metrics mới khởi động | 1 | Có thể chưa có series HTTP | Chưa thể kết luận lỗi bằng 0 |
| Ứng dụng ngừng hoặc scrape endpoint lỗi | 0 nếu target còn được phát hiện | Có thể stale/không có series mới | Scrape target down |
| Target bị xóa khỏi discovery/config | Có thể không còn series `up` | Có thể không có series | Không giống `up=0` |
| Có traffic nhưng không instrument histogram | 1 | Counter có, bucket không có | Thiếu tín hiệu latency |

`up=1` chỉ cho biết scrape thành công tại lần đánh giá; nó không chứng minh ứng dụng không có lỗi nghiệp vụ. Ngược lại, HTTP 503 từ một endpoint mô phỏng vẫn có thể đi cùng `up=1`.

### 1.4. Tiêu chí hoàn thành

- Prometheus nhìn thấy target `orders-api`.
- Metrics endpoint được scrape thành công.
- Dashboard hiển thị request rate, 5xx ratio, p95 latency và scrape health.
- Traffic `/lab/ok`, `/lab/fail`, `/lab/slow` làm thay đổi tín hiệu tương ứng.
- Một tình huống thiếu dữ liệu hiển thị No data/Unknown hoặc target down đúng ngữ nghĩa.
- Khi ứng dụng hồi phục, dashboard quay lại có dữ liệu mà không cần gán mặc định null thành 0.
- Người học có thể giải thích từng panel và chứng minh bằng Explore.

### 1.5. Biến thể khi không có sẵn Loki/Tempo

Hoàn thành dashboard metrics với Prometheus trước. Nếu Loki/Tempo chưa được cấu hình, đánh dấu phần logs/traces là `NOT_VERIFIED`; không tự giả định datasource, tenant, trace ID hay quyền truy cập. Bài học vẫn đạt mục tiêu chính nếu metrics, lỗi mô phỏng và dữ liệu thiếu được kiểm chứng đầy đủ.

## 2. Chuẩn bị Spring Boot và Micrometer

### 2.1. Thêm dependencies

Trong một ứng dụng Spring Boot dùng Maven, các dependency thường cần:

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

Phiên bản Spring Boot BOM/parent quản lý version tương thích. Không tự thêm một version Micrometer độc lập nếu Spring Boot đã quản lý dependency; xung đột version có thể khiến registry không hoạt động.

Với Gradle, dependency tương ứng thường là:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Chọn một hệ build thực tế của ứng dụng; hai đoạn trên là hai phương án thay thế, không cần khai báo cả hai.

### 2.2. Cấu hình Actuator endpoint

Ví dụ `application.yml` cho môi trường lab:

```yaml
server:
  port: 8080

spring:
  application:
    name: orders-api

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      show-details: never
  metrics:
    tags:
      application: orders-api
    distribution:
      percentiles-histogram:
        http.server.requests: true
```

Giải thích:

- `prometheus` được expose để Prometheus đọc metrics qua HTTP.
- Common tag `application=orders-api` giúp phân biệt ứng dụng khi nhiều targets cùng được scrape.
- Histogram cho `http.server.requests` được bật để có bucket metrics cho latency quantile.
- `show-details: never` giữ health endpoint tối giản trong lab; môi trường thật cần policy xác thực/ủy quyền phù hợp.

Property names và endpoint access policy có thể khác giữa Spring Boot versions. Kiểm tra tài liệu đúng version. **Không expose mọi Actuator endpoints ra Internet hoặc mạng dùng chung**; `/env`, `/configprops`, `/heapdump` và các endpoint nhạy cảm cần được bảo vệ hoặc không expose.

### 2.3. Xác minh endpoint metrics

Khởi động ứng dụng trong lab rồi truy cập:

```text
http://localhost:8080/actuator/health
http://localhost:8080/actuator/prometheus
```

Kỳ vọng:

- Health endpoint trả trạng thái phù hợp.
- Prometheus endpoint trả text exposition format, có metric families.
- Sau khi có request, các HTTP server request metrics xuất hiện.

Nếu `/actuator/prometheus` trả 404, kiểm tra dependency registry, endpoint exposure, application port và security configuration. Nếu trả 401/403, xác nhận quyền scrape và chính sách bảo mật; không tắt authentication trên production chỉ để làm lab chạy.

### 2.4. HTTP metrics thường gặp

Với Spring Boot/Micrometer Prometheus registry, tên metric thường được chuẩn hóa từ meter `http.server.requests` thành các dạng như:

| Prometheus metric | Ý nghĩa |
| --- | --- |
| `http_server_requests_seconds_count` | Tổng số observations/request được ghi nhận bởi timer |
| `http_server_requests_seconds_sum` | Tổng thời gian quan sát, đơn vị giây |
| `http_server_requests_seconds_bucket` | Histogram buckets nếu histogram được bật |

Labels thường gặp có thể gồm `application`, `method`, `status`, `outcome`, `uri`, `exception`. Schema thực tế phụ thuộc Spring Boot/Micrometer version, filter, custom conventions và instrumentation. Mở `/actuator/prometheus` để xem **tên và labels thực tế** trước khi viết PromQL.

### 2.5. Thêm custom business metric khi cần

HTTP metrics mô tả request ở web layer. Nếu muốn đo một hoạt động nghiệp vụ, có thể đăng ký `Counter` hoặc `Timer` với tags có tập giá trị giới hạn. Ví dụ:

```java
Counter.builder("orders.simulated.failures")
    .description("Number of simulated lab failures")
    .tag("kind", "dependency")
    .register(meterRegistry)
    .increment();
```

Đây là ví dụ API Micrometer; cần inject `MeterRegistry` vào bean phù hợp. Không gắn `requestId`, `userId`, `orderId`, raw URL hoặc exception message vào metric tags vì chúng có cardinality cao. Không tạo một meter mới cho mỗi request bằng tên/tag động.

## 3. Tạo endpoint mô phỏng thành công, lỗi và độ trễ

### 3.1. Controller dành riêng cho lab

Ví dụ controller tối giản:

```java
@RestController
@RequestMapping("/lab")
public class LabController {

    @GetMapping("/ok")
    public Map<String, String> ok() {
        return Map.of("result", "ok");
    }

    @GetMapping("/fail")
    public ResponseEntity<Map<String, String>> fail() {
        return ResponseEntity
            .status(HttpStatus.SERVICE_UNAVAILABLE)
            .body(Map.of("result", "simulated failure"));
    }

    @GetMapping("/slow")
    public Map<String, String> slow() throws InterruptedException {
        Thread.sleep(1200);
        return Map.of("result", "slow response");
    }
}
```

Đây là controller mẫu cho một ứng dụng lab; cần có import Spring Web tương ứng. Trong ứng dụng production, không tạo endpoint công khai cố tình trả 503 hoặc sleep trên request thread. Giữ controller này trong profile/dev module được bảo vệ, không đóng gói vào production artifact nếu không có lý do rõ ràng.

### 3.2. Vì sao ba endpoint tạo ba tín hiệu khác nhau?

- `/lab/ok` tạo request bình thường, giúp counter và histogram có baseline.
- `/lab/fail` trả status 503; request vẫn tới ứng dụng và được ghi nhận trong HTTP server metrics. Đây không phải scrape failure.
- `/lab/slow` giữ request lâu hơn; timer duration tăng, histogram có thêm observations ở bucket cao hơn.

Lỗi được mô phỏng ở HTTP layer; nếu muốn đo lỗi dependency thực, cần instrument dependency call riêng. Không suy ra mọi 503 đều do database/network.

### 3.3. Tạo traffic có kiểm soát

PowerShell:

```powershell
1..20 | ForEach-Object {
  Invoke-WebRequest -UseBasicParsing http://localhost:8080/lab/ok |
    Out-Null
}

1..5 | ForEach-Object {
  try {
    Invoke-WebRequest -UseBasicParsing http://localhost:8080/lab/fail |
      Out-Null
  } catch {
    # HTTP 503 là kết quả mô phỏng có chủ đích trong lab.
  }
}

1..3 | ForEach-Object {
  Invoke-WebRequest -UseBasicParsing http://localhost:8080/lab/slow |
    Out-Null
}
```

Các lệnh chỉ gọi localhost. Dùng số request nhỏ để kiểm thử; không chạy vòng lặp tải lớn. Nếu dùng shell khác, thay cú pháp cho phù hợp và giữ cùng giới hạn request.

### 3.4. Dữ liệu lỗi có thể chưa xuất hiện ngay

Prometheus scrape theo chu kỳ. Sau khi gọi endpoint, chờ ít nhất một vài scrape intervals rồi mới kết luận query không có dữ liệu. Nếu scrape interval 15 giây, chờ khoảng 30–45 giây trong lab là cách quan sát ban đầu; thời gian thực tế phụ thuộc cấu hình và tải.

### 3.5. Xác nhận HTTP status label

Mở `/actuator/prometheus` hoặc Explore để kiểm tra status labels. Spring Boot/Micrometer thường dùng `status="200"` và `status="503"` cho HTTP server requests, nhưng không giả định label là `status_code`. Nếu query 5xx trả trống sau khi đã gọi `/lab/fail`, hãy kiểm tra raw series và thay label matcher theo schema thật.

## 4. Cấu hình Prometheus scrape ứng dụng

### 4.1. Cấu hình scrape job

Nếu Prometheus chạy trên cùng Docker Compose network với ứng dụng, ví dụ file `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: orders-api
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - orders-api:8080
```

Tên host `orders-api` phải phân giải được từ container Prometheus. Nếu Prometheus chạy trực tiếp trên máy host, target có thể là `localhost:8080`; nếu chạy trong container, `localhost` thường chỉ chính container Prometheus. Dùng hostname/service name hoặc host gateway phù hợp môi trường.

### 4.2. Kiểm tra trạng thái target

Mở Prometheus UI → **Status → Targets** (đường dẫn/menu tùy version), tìm job `orders-api`.

Kỳ vọng:

- State `UP`.
- Scrape URL là `/actuator/prometheus`.
- Last scrape và scrape duration có giá trị.
- Không có lỗi kết nối hoặc HTTP response.

Trong Prometheus query:

```promql
up{job="orders-api"}
```

Giá trị 1 cho biết lần scrape gần nhất thành công; 0 cho biết target còn được theo dõi nhưng scrape thất bại. Nếu query không trả series, target có thể không được discovery/config hoặc label job khác. Không gộp hai trường hợp này thành `up=0`.

### 4.3. Nếu dùng Docker Compose

Một cấu trúc lab có thể là:

```yaml
services:
  orders-api:
    build: .
    ports:
      - "8080:8080"

  prometheus:
    image: prom/prometheus
    ports:
      - "9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
    command:
      - "--config.file=/etc/prometheus/prometheus.yml"

  grafana:
    image: grafana/grafana
    ports:
      - "3000:3000"
```

Đây là skeleton cho lab, cần bổ sung version/image pin, volume persistence, health checks và credentials theo môi trường. Không dùng cấu hình mặc định không bảo vệ trên mạng công khai. Các service trong cùng Compose network có thể gọi nhau bằng service name.

### 4.4. Kiểm tra cấu hình và reload

Sau khi thay `prometheus.yml`, kiểm tra cú pháp bằng công cụ Prometheus phù hợp với image/version đang dùng, rồi reload/restart theo workflow lab. Xác minh lại Targets và query `up`; không kết luận scrape đã thành công chỉ vì container Prometheus chạy.

### 4.5. Không đưa lỗi ứng dụng vào scrape health

Endpoint `/lab/fail` trả HTTP 503 nhưng `/actuator/prometheus` vẫn có thể trả 200. Do đó:

- `up=1`: Prometheus scrape được metrics endpoint.
- `http_server_requests_seconds_count{status="503"}` tăng: ứng dụng xử lý request có lỗi.

Đây là hai tín hiệu khác nhau. Dashboard nên có panel riêng cho **Scrape health** và **Application errors**.

## 5. Kết nối Grafana và kiểm tra Explore

### 5.1. Thêm Prometheus datasource

Trong Grafana lab:

1. Mở **Connections / Data sources** (tên menu tùy version).
2. Thêm Prometheus datasource.
3. URL phải là địa chỉ Prometheus mà Grafana truy cập được; trong Compose thường là `http://prometheus:9090`.
4. Lưu và **Save & test**.
5. Ghi lại datasource UID để dùng ổn định trong dashboard/provisioning nếu cần.

Không dùng `localhost:9090` nếu Grafana chạy trong container khác; localhost sẽ trỏ tới container Grafana. Datasource phải được giới hạn quyền phù hợp với người xem dashboard.

### 5.2. Thăm dò metric gốc

Mở **Explore**, chọn Prometheus datasource và thử:

```promql
up{job="orders-api"}
```

Sau đó:

```promql
http_server_requests_seconds_count
```

```promql
http_server_requests_seconds_bucket
```

Metric có thể chưa xuất hiện cho tới khi ứng dụng nhận request hoặc histogram được cấu hình. Nếu tên khác, tìm metric thực trong `/actuator/prometheus` hoặc dùng metric browser; đừng sửa dashboard để che lỗi schema.

### 5.3. Xác nhận labels

Thử đếm request series theo application/status:

```promql
count by (application, status) (
  http_server_requests_seconds_count
)
```

Nếu label `application` không có, có thể common tag chưa áp dụng hoặc meter naming khác. Nếu label status tên khác, thay query theo schema. Query này đếm số series, không đếm số requests.

### 5.4. Kiểm tra traffic mô phỏng

Gọi `/lab/ok` và đợi scrape, sau đó chạy:

```promql
sum by (application) (
  rate(http_server_requests_seconds_count{
    application="orders-api"
  }[5m])
)
```

Kết quả là request/second trung bình theo cửa sổ 5 phút, không phải số request tích lũy. Nếu chỉ có một vài request, giá trị có thể rất nhỏ; điều này không nhất thiết là lỗi.

### 5.5. Kiểm tra request lỗi

Sau khi gọi `/lab/fail`:

```promql
sum by (application, status) (
  increase(http_server_requests_seconds_count{
    application="orders-api",
    status=~"5.."
  }[5m])
)
```

Query trả ước lượng số request 5xx trong 5 phút. Với một lượng request rất nhỏ, `increase()` có thể cho số thập phân do extrapolation. Dùng nó để quan sát xu hướng; không coi mọi kết quả là bộ đếm integer chính xác.

### 5.6. Kiểm tra latency histogram

Sau khi gọi `/lab/slow`, kiểm tra:

```promql
sum by (le) (
  rate(http_server_requests_seconds_bucket{
    application="orders-api"
  }[5m])
)
```

Nếu không có bucket series, kiểm tra property histogram, registry, endpoint scrape và metric name. Không thay p95 bằng `http_server_requests_seconds_sum / ..._count` rồi gọi là p95; phép chia đó là **mean duration**, không phải percentile.

### 5.7. Lưu lại query kiểm chứng

Ghi các query và kết quả vào phiếu lab: target up, request rate, 5xx count/rate, histogram buckets, p95. Đây là baseline trước khi tạo dashboard; nó giúp tách lỗi query khỏi lỗi panel/transformation.

## 6. Xây dựng PromQL cho dashboard Spring Boot

### 6.1. Request rate

Với metric schema ví dụ, request rate:

```promql
sum by (application) (
  rate(
    http_server_requests_seconds_count{
      application="orders-api"
    }[5m]
  )
)
```

Đây là **requests/s**. `rate()` phải áp dụng trên từng counter series trước khi tổng hợp để xử lý counter reset. Nếu muốn tách theo `uri`, chỉ thêm `uri` khi cần drilldown; bảng overview theo application nên gộp để tránh nhiều dòng.

### 6.2. Error rate 5xx

```promql
sum by (application) (
  rate(
    http_server_requests_seconds_count{
      application="orders-api",
      status=~"5.."
    }[5m]
  )
)
```

Label `status` là giả định phổ biến của Spring Boot/Micrometer. Nếu metric thật dùng key khác, sửa matcher. Query này chỉ đếm HTTP 5xx; exception được xử lý thành HTTP 200 hoặc business failures khác có thể không được tính.

### 6.3. Error ratio

```promql
(
  sum by (application) (
    rate(
      http_server_requests_seconds_count{
        application="orders-api",
        status=~"5.."
      }[5m]
    )
  )
  /
  sum by (application) (
    rate(
      http_server_requests_seconds_count{
        application="orders-api"
      }[5m]
    )
  )
)
```

Kết quả là fraction từ 0 đến 1 khi mẫu số dương. Chọn Percent (0–1) trong Grafana để hiển thị; ví dụ `0.02` là 2%. Khi traffic bằng 0, tỷ lệ không xác định; giữ No data/N/A hoặc tạo status riêng thay vì gán 0%.

### 6.4. p95 latency

Với classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (application, le) (
    rate(
      http_server_requests_seconds_bucket{
        application="orders-api"
      }[5m]
    )
  )
)
```

Giữ label `le` tới khi gọi `histogram_quantile`. Kết quả là giây nếu timer ghi duration bằng seconds. Nếu histogram chưa được bật, query không trả dữ liệu; đừng map thành 0ms.

### 6.5. Latency mean để đối chiếu, không thay p95

Có thể xem mean duration:

```promql
sum by (application) (
  rate(http_server_requests_seconds_sum{
    application="orders-api"
  }[5m])
)
/
sum by (application) (
  rate(http_server_requests_seconds_count{
    application="orders-api"
  }[5m])
)
```

Mean có thể thấp trong khi một nhóm nhỏ requests rất chậm. Hiển thị mean và p95 thành hai panels/cột khác nhau nếu cả hai hữu ích.

### 6.6. Scrape health và missing target

```promql
up{job="orders-api"}
```

Query này có thể trả 1 hoặc 0 khi target còn được Prometheus quản lý. Để phát hiện không có series `up`:

```promql
absent(up{job="orders-api"})
```

`absent()` trả một vector khi selector không có series. Đây là dấu hiệu target không xuất hiện trong dữ liệu query, có thể do target bị xóa khỏi discovery/config hoặc label job không đúng; nó khác với `up=0` khi scrape thất bại.

### 6.7. Kiểm tra HTTP metrics chưa từng xuất hiện

```promql
absent_over_time(
  http_server_requests_seconds_count{
    application="orders-api"
  }[10m]
)
```

Query này chỉ báo không có samples của metric trong 10 phút. Nó có thể xảy ra vì chưa có request, metric schema sai, scrape thất bại hoặc instrumentation thiếu. **Không dùng một mình query này để kết luận service down**; đối chiếu với `up`, target status và traffic expectations.

### 6.8. Không dùng `or vector(0)` để che mọi missing data

Ví dụ không nên áp dụng vô điều kiện:

```promql
sum(rate(http_server_requests_seconds_count[5m])) or vector(0)
```

Khi metric không tồn tại do scrape hỏng hoặc instrumentation bị mất, biểu thức có thể hiển thị 0 và khiến dashboard trông khỏe. Nếu cần zero-fill, chỉ thực hiện khi đã có nguồn xác nhận nhóm service đang tồn tại và metric thiếu mang ý nghĩa “chưa phát sinh event”; luôn có panel scrape health/freshness riêng.

## 7. Tạo dashboard và sắp xếp panels

### 7.1. Bố cục theo thứ tự điều tra

Đặt các panels theo luồng người trực cần trả lời:

1. **Target / scrape health:** Prometheus có lấy được metrics không?
2. **Traffic:** ứng dụng có nhận request không?
3. **Errors:** 5xx rate/ratio có tăng không?
4. **Latency:** p95 có vượt ngưỡng không?
5. **Request status breakdown:** status code nào tăng?
6. **Logs/traces drilldown (nếu có):** xem chi tiết sự kiện.

Một dashboard lab có thể có:

| Vị trí | Panel | Visualization | Query |
| --- | --- | --- | --- |
| Hàng 1 | Target health | Stat | up theo job orders-api |
| Hàng 1 | Requests/s | Time series | Request rate |
| Hàng 1 | 5xx ratio | Stat / Time series | Error ratio |
| Hàng 1 | p95 latency | Time series | Histogram quantile |
| Hàng 2 | Requests by status | Time series / Bar chart | rate group by status |
| Hàng 2 | HTTP requests table | Table | application/uri/status |
| Hàng 3 | Logs / trace links | Logs / Text / links | Optional Loki/Tempo |

### 7.2. Tạo dashboard mới

1. Mở Grafana lab, chọn đúng organization và folder được phép.
2. Tạo dashboard mới, đặt title **Spring Boot - Orders API**.
3. Đặt default time range **Last 1 hour**.
4. Đặt refresh theo scrape interval, ví dụ 15s hoặc 30s trong lab; không refresh mỗi giây khi dữ liệu chỉ được scrape mỗi 15 giây.
5. Thêm panel **Prometheus target health**, chọn Prometheus datasource.
6. Thêm các panels request rate, error ratio và p95.
7. Kiểm tra từng panel với cùng time range.

Tên menu có thể là **Add visualization**, **New panel** hoặc tương tự tùy Grafana version.

### 7.3. Panel Target health

Query:

```promql
up{job="orders-api"}
```

Gợi ý:

- Visualization: Stat.
- Unit: none.
- Value mappings: 1 → UP, 0 → SCRAPE DOWN.
- No value/no series: hiển thị NO TARGET DATA hoặc No data, không map thành UP.
- Description: “1 = scrape thành công; 0 = target được phát hiện nhưng scrape thất bại; không có series = target không xuất hiện hoặc selector sai.”

Nếu có nhiều replicas, up có thể trả nhiều series; chọn rõ cách tổng hợp như min/avg hoặc hiển thị theo instance. Không để Stat tự reduce không rõ nghĩa. Với health toàn service, min by(job)(up{job="orders-api"}) có thể cho 0 nếu bất kỳ target nào down, nhưng cần kiểm tra job có nhiều targets và labels thực tế.

### 7.4. Panel Requests/s

Query request rate ở mục 6.1. Visualization Time series:

- Unit: requests/s (custom hoặc unit tương đương).
- Legend: application.
- Title: **HTTP request rate (5m)**.
- Description nêu đây là rate trên 5 phút, không phải tổng requests.

Sau khi gọi /lab/ok, đường rate tăng rồi giảm dần theo cửa sổ rolling; không nhất thiết tạo một đỉnh kéo dài bằng số requests đã gửi.

### 7.5. Panel 5xx ratio

Query error ratio ở mục 6.3:

- Visualization: Stat cho snapshot hoặc Time series để xem xu hướng.
- Unit: Percent (0–1).
- Decimals: 2.
- Thresholds lab ví dụ: 0.01 = Warning, 0.05 = Critical; điều chỉnh theo policy của bài.
- No data: Unknown/No data, không ép 0%.

Sau khi gọi /lab/fail, tỷ lệ 5xx có thể tăng. Khi không có traffic trong window, tỷ lệ không xác định; hiển thị N/A.

### 7.6. Panel p95 latency

Query histogram quantile ở mục 6.4:

- Visualization: Time series hoặc Stat.
- Unit: seconds (s) nếu metric đo giây.
- Legend: application.
- Threshold lab ví dụ: 0.5s Warning, 1s Critical; đây không phải SLO phổ quát.
- Description ghi rõ classic histogram, window 5 phút và bucket source.

Sau khi gọi /lab/slow, p95 có thể tăng khi đủ observations trong histogram. Một vài request chậm chưa chắc đẩy p95 vượt ngưỡng 1.2s; p95 là quantile của phân phối, không phải max latency.

### 7.7. Panel breakdown theo status

```promql
sum by (status) (
  rate(
    http_server_requests_seconds_count{
      application="orders-api"
    }[5m]
  )
)
```

Visualization: Time series hoặc Bar chart. Dùng legend theo label status nếu metric thực tế có label đó. Panel này giúp nhận ra status 503 sau khi gọi /lab/fail. Nếu cần so sánh 2xx/4xx/5xx, có thể dùng outcome nếu instrumentation có label đó, nhưng phải xác minh semantics.

### 7.8. Panel traffic theo URI

```promql
sum by (uri, method) (
  rate(
    http_server_requests_seconds_count{
      application="orders-api"
    }[5m]
  )
)
```

Chỉ dùng trong lab với route template có số lượng hữu hạn. Nếu uri chứa raw path động, bảng/legend có thể bùng nổ cardinality; không group theo request ID hoặc URL chứa order ID. Overview nên gộp theo application, drilldown mới tách URI.

### 7.9. Thêm panel mô tả tình trạng dữ liệu

Có thể thêm Stat cho:

```promql
absent_over_time(
  http_server_requests_seconds_count{
    application="orders-api"
  }[10m]
)
```

Nhưng title phải là **HTTP request metric absent (10m)** và description nói rõ nó có thể do không có request hoặc instrumentation/scrape/schema. Không đổi kết quả absent thành 0 requests nếu không có bằng chứng.

### 7.10. Lưu dashboard và ghi UID

Save dashboard vào folder lab được phép. Ghi lại UID và datasource UID. Nếu dashboard được provisioned/as-code và UI không cho Save, dùng source workflow được tổ chức chỉ định; không chỉnh file production trong container để làm bài.

## 8. Variables và phạm vi truy vấn

### 8.1. Variable application

Tạo variable application:

- Type: Query (Prometheus) hoặc Custom trong lab nhỏ.
- Label: Ứng dụng.
- Name: application.
- Query gợi ý nếu metric tồn tại: label_values(http_server_requests_seconds_count, application).
- Multi-value/All: tắt trong bài cơ bản để tránh query mở rộng ngoài ý muốn.
- Default: orders-api.

Query variable syntax thay đổi theo Grafana datasource/plugin version. Nếu query editor hiện tại không hỗ trợ label_values() trực tiếp, dùng Query type tương đương hoặc Custom variable cho lab.

### 8.2. Dùng variable trong tất cả panels

Ví dụ request rate:

```promql
sum by (application) (
  rate(
    http_server_requests_seconds_count{
      application=~"${application:regex}"
    }[$__rate_interval]
  )
)
```

Dùng cùng variable trong error ratio, histogram và status breakdown. Nếu variable single-value, matcher equality với application variable cũng phù hợp; nếu multi-value, regex formatter giúp tạo matcher đúng.

### 8.3. Không để All mặc định nếu phạm vi rộng

Khi có nhiều ứng dụng, All có thể truy vấn tất cả targets và làm dashboard nặng. Đặt default rõ ràng hoặc tách dashboard theo team/service. Variable chỉ lọc dữ liệu; backend vẫn phải enforce quyền truy cập. Không dùng biến application như cơ chế bảo mật.

### 8.4. Kiểm tra interpolation

Mở Query Inspector, xem query sau khi Grafana thay variables và macros. Xác nhận:

- application không rỗng.
- Multi-value có matcher đúng.
- $__rate_interval được nội suy thành range hợp lệ.
- Datasource đúng.
- Time range đúng với kịch bản.

Nếu query chạy khi bỏ variable nhưng trống khi thêm variable, kiểm tra label values thực tế và case sensitivity.

## 9. Mô phỏng lỗi ứng dụng có kiểm soát

### 9.1. Baseline bình thường

1. Xác nhận target up=1.
2. Gọi /lab/ok một số lần nhỏ.
3. Đợi Prometheus scrape.
4. Quan sát Requests/s tăng.
5. Quan sát 5xx ratio ở mức 0 hoặc rất thấp nếu có series status đầy đủ.
6. Quan sát p95 latency trong baseline.

Không kỳ vọng error ratio bằng đúng 0 nếu còn probes/health requests khác hoặc metric có population rộng hơn endpoint lab.

### 9.2. Mô phỏng lỗi HTTP 503

Gọi /lab/fail vài lần bằng PowerShell loop ở mục 3.3. Đợi scrape rồi:

- Xem status breakdown có 503 không.
- Xem 5xx rate tăng không.
- Xem error ratio thay đổi theo window 5 phút không.
- Xác nhận up vẫn bằng 1 nếu metrics endpoint còn scrape được.

Đây là **application-level failure**, không phải Prometheus scrape failure.

### 9.3. Mô phỏng độ trễ

Gọi /lab/slow vài lần. Quan sát:

- HTTP request duration histogram bucket.
- p95 latency sau khi có đủ observations.
- Requests/s có thể không đổi nhiều.
- up vẫn bằng 1.

Không diễn giải p95 như max latency; số lần gọi chậm ít có thể chưa đủ làm p95 vượt ngưỡng.

### 9.4. Mô phỏng exception

Nếu muốn thêm lỗi ứng dụng do exception, dùng một endpoint lab trả 500 qua handler có kiểm soát. Ghi rõ exception được map thành status nào và Micrometer gắn exception/status ra sao. Không tạo vòng lặp exception, log storm hoặc lỗi không giới hạn.

### 9.5. Mô phỏng dependency failure

Không cần tắt một dependency thật. Có thể tạo một endpoint lab trả 503 với response “simulated dependency failure” để tạo tín hiệu. Nếu cần minh họa dependency metrics, tạo Timer/Counter riêng với tag tĩnh như dependency=inventory và result=error; không gắn URL hoặc exception message làm label.

## 10. Mô phỏng dữ liệu thiếu và phân biệt các nguyên nhân

### 10.1. Bốn loại “không có dữ liệu”

Không có một trạng thái No data duy nhất:

1. **Query không khớp:** sai metric name, label, variable hoặc time range; Prometheus vẫn khỏe.
2. **Metric chưa từng được tạo:** meter chỉ xuất hiện sau sự kiện đầu tiên, ví dụ timer chưa ghi request.
3. **Target down:** Prometheus vẫn phát hiện target nhưng scrape thất bại; giá trị up bằng 0.
4. **Target absent:** target không còn trong discovery/config hoặc series đã stale; query up không trả series.

Dashboard phải giúp người trực nhận biết loại nào đang xảy ra. Một panel RED trống không đủ thông tin để kết luận ứng dụng down.

### 10.2. Tình huống A — không có request trong cửa sổ

Sau khi có traffic baseline, chờ không gửi thêm request trong ít nhất 5 phút. Counter series thường vẫn tồn tại và giữ giá trị tích lũy; rate trong cửa sổ 5 phút có thể giảm về 0 khi không còn increment. Đây là **zero traffic trong window**, không phải missing metric.

Kết quả kỳ vọng:

- up vẫn bằng 1.
- Request counter series vẫn có thể tồn tại.
- Request rate giảm về 0.
- Error ratio có thể không xác định nếu mẫu số bằng 0.
- p95 có thể không có observations trong cửa sổ.

Không map p95 null thành 0 giây. Ghi trạng thái NO TRAFFIC hoặc N/A.

### 10.3. Tình huống B — ứng dụng không scrape được

Chỉ trên lab local:

1. Ghi lại trạng thái ứng dụng và Prometheus target.
2. Dừng **chỉ tiến trình orders-api lab** theo cách bạn đã khởi chạy nó.
3. Chờ Prometheus thử scrape lại.
4. Mở Targets và xác nhận scrape error.
5. Chạy query up theo job orders-api.

Kỳ vọng up=0 nếu target vẫn còn trong scrape configuration. Request metrics có thể trở thành stale và không còn trả giá trị instant. Đây là **scrape failure**, không phải HTTP 503 được ứng dụng trả về.

Không dừng Prometheus, Grafana hoặc ứng dụng dùng chung; không thực hiện thao tác này ở staging/production.

### 10.4. Tình huống C — target bị loại khỏi scrape config

Đây là cách mô phỏng target absent riêng biệt, chỉ làm trong lab:

1. Sao lưu file scrape config lab.
2. Tạm bỏ target orders-api:8080 khỏi danh sách targets của job.
3. Kiểm tra cú pháp và reload/restart Prometheus theo cách lab hỗ trợ.
4. Chờ dữ liệu cũ vượt qua stale lookback theo cấu hình Prometheus.
5. Chạy query up và absent(up) theo job orders-api.
6. Khôi phục file config ban đầu, reload lại và xác minh target xuất hiện.

Kỳ vọng: query up không còn series sau khi dữ liệu cũ stale; absent() có thể trả vector báo selector không có series. Trong khoảng chuyển tiếp, series cũ có thể vẫn hiện tùy staleness/lookback. Không dùng một lần query ngay sau reload để kết luận target absent.

### 10.5. Tình huống D — query sai label hoặc variable

Giữ ứng dụng và Prometheus hoạt động, nhưng chọn variable application không tồn tại hoặc sửa matcher sang label không có:

```promql
http_server_requests_seconds_count{
  application="unknown-app"
}
```

Query không có kết quả dù target vẫn up=1. Đây là **query mismatch**, không phải service down. Khôi phục variable đúng và xác minh metric labels trong Explore.

### 10.6. Tình huống E — metric histogram chưa được instrument

Trong một bản lab riêng, có thể tắt histogram configuration cho HTTP timer, khởi động lại ứng dụng và gửi request. Request counter vẫn có thể hoạt động trong khi bucket series không xuất hiện. Dashboard p95 sẽ No data.

Không tắt histogram trên ứng dụng dùng chung. Ghi lại cấu hình trước/sau và khôi phục sau bài. Nếu không có một bản lab riêng, mô phỏng bằng query sai metric name rồi ghi rõ đây là **query mismatch**, không phải instrumentation gap thực tế.

### 10.7. Ma trận kết quả kỳ vọng

| Tình huống | up | Request rate | 5xx ratio | p95 | Trạng thái nên hiển thị |
| --- | --- | --- | --- | --- | --- |
| Traffic OK | 1 | >0 | 0 hoặc thấp | Có giá trị | UP / NORMAL |
| HTTP 503 | 1 | >0 | Tăng | Có thể có | APPLICATION ERROR |
| Request chậm | 1 | >0 | Có thể không đổi | Tăng khi đủ mẫu | LATENCY HIGH |
| Không có traffic | 1 | 0 | N/A | N/A/không có observations | NO TRAFFIC |
| Scrape lỗi | 0 | Có thể stale/No data | No data | No data | SCRAPE DOWN |
| Target absent | Không có series | No data | No data | No data | TARGET ABSENT / UNKNOWN |
| Sai variable/selector | 1 | Query trống | Query trống | Query trống | QUERY SCOPE / NO MATCH |
| Histogram thiếu | 1 | >0 | Có thể có | No data | LATENCY METRIC MISSING |

Giá trị trong bảng là hành vi khái niệm; staleness, lookback và datasource settings ảnh hưởng thời điểm chuyển trạng thái.

### 10.8. Không biến mọi trạng thái thành màu xanh

Không dùng value mapping kiểu null → 0 → OK cho mọi panels. Thiết kế rõ:

- **0:** số đo có thật và bằng 0.
- **No data:** không có kết quả query.
- **Unknown:** chưa đủ bằng chứng để phân loại.
- **Down:** target scrape thất bại hoặc health signal đã định nghĩa xác nhận down.
- **Error:** ứng dụng trả lỗi theo metric nghiệp vụ/HTTP.

Nếu dùng zero-fill, chỉ áp dụng khi có một danh sách service/target hợp lệ làm khung và đã chứng minh series vắng mặt mang nghĩa “không phát sinh event”. Không zero-fill khi toàn bộ target hoặc datasource mất.

## 11. Phục hồi sau lỗi và ghi nhận sự kiện

### 11.1. Khôi phục ứng dụng

Sau các tình huống dừng app hoặc loại target:

1. Khởi động lại orders-api lab.
2. Khôi phục scrape configuration gốc nếu đã thay đổi.
3. Xác nhận Prometheus target quay lại UP.
4. Gửi một vài request /lab/ok.
5. Chờ scrape và xác nhận request metrics có samples mới.
6. Kiểm tra error ratio và p95 trên cửa sổ mới.

Các samples cũ vẫn có thể nằm trong time range; khi đọc chart, xác định chính xác thời điểm phục hồi và không kết luận lỗi còn tiếp diễn chỉ vì đường biểu đồ lịch sử còn màu đỏ.

### 11.2. Recovery không đồng nghĩa xóa lịch sử

Sau khi service hồi phục, Grafana vẫn hiển thị lỗi đã xảy ra trong time range đang chọn. Đây là hành vi đúng: dashboard phản ánh lịch sử. Dùng time picker/annotation để phân biệt thời điểm lỗi và recovery, không xóa metric history hoặc đổi time range để che incident.

### 11.3. Thêm annotation cho sự kiện lab

Tạo annotation thủ công hoặc annotation query (tùy phiên bản) với các sự kiện:

- Simulated HTTP 503 started.
- Slow endpoint test started.
- Prometheus scrape target stopped.
- Prometheus target restored.

Annotation giúp người xem đối chiếu thời điểm traffic/lỗi/latency đổi. Nếu ghi annotation thủ công, dùng timestamp chính xác và ghi đây là lab event; không ghi credentials, request payload hoặc dữ liệu cá nhân.

### 11.4. Không nhầm dashboard threshold với alert rule

Threshold màu của panel chỉ là cách trực quan hóa. Nếu muốn cảnh báo thật, tạo Grafana Alerting rule hoặc Prometheus alert rule riêng, xác định:

- Query/condition và evaluation interval.
- Pending period/for duration.
- No data và error handling.
- Labels/annotations.
- Contact point và notification policy.

Lab này không yêu cầu gửi thông báo ra ngoài. Không tạo contact point thật hoặc gửi message cho người khác nếu chưa được cấp quyền và phê duyệt.

### 11.5. Mô hình alert logic khái niệm

Ví dụ một điều kiện:

```promql
(
  sum by (application) (
    rate(http_server_requests_seconds_count{
      application="orders-api",
      status=~"5.."
    }[5m])
  )
  /
  sum by (application) (
    rate(http_server_requests_seconds_count{
      application="orders-api"
    }[5m])
  )
) > 0.02
```

Điều kiện trên so error ratio với 2% trong 5 phút. Nó không tự xử lý zero traffic, missing target, alert pending period hoặc notification routing. Cần thêm các rule riêng cho scrape health và No data nếu triển khai thật.

## 12. Mở rộng logs và traces nếu lab có datasource

### 12.1. Logs giúp giải thích vì sao request lỗi

Nếu ứng dụng gửi structured logs tới Loki, giữ các labels có cardinality thấp như service_name, environment, cluster. Trace ID, request ID và exception details có thể nằm trong log fields/structured metadata theo kiến trúc, không nên biến thành Loki stream labels.

Query minh họa:

```logql
{service_name="orders-api", environment="lab"}
  |= "simulated failure"
```

Tên labels phải theo pipeline ingestion thật. Nếu chưa có Loki, đánh dấu phần này NOT_VERIFIED.

### 12.2. Giữ correlation ID trong log context

Khi có tracing, log có thể ghi trace_id và span_id như fields để mở trace liên quan. Không gắn các IDs này vào Prometheus labels vì cardinality cao. Đảm bảo log format không ghi token, password, session cookie hoặc payload nhạy cảm.

### 12.3. Trace cho endpoint chậm

Nếu Spring Boot được instrument với OpenTelemetry/Micrometer Tracing và export traces tới Tempo, kiểm tra trace của /lab/slow:

- Service/resource name đúng orders-api.
- HTTP route/span name tương ứng.
- Duration lớn hơn baseline.
- Status/error attributes phù hợp.
- Child spans (nếu có) chỉ ra dependency nào chiếm thời gian.

Không mặc định Thread.sleep(1200) tạo child span dependency; nó chỉ làm span/request duration dài. Muốn minh họa dependency latency, cần instrument một dependency call lab riêng.

### 12.4. Data links từ metrics sang logs/traces

Có thể tạo link từ panel error/latency tới Explore:

- Giữ time range đang xem.
- Truyền application/environment đúng.
- Dùng service/route field từ dòng đang chọn nếu link xuất phát từ Table.
- Với Tempo, chỉ truyền Trace ID khi có trace ID thật.

Kiểm tra URL preview, datasource UID, quyền và tenant. Không tạo TraceQL với Trace ID giả rồi kết luận link hỏng.

### 12.5. No logs hoặc no traces không chứng minh không có lỗi

Logs/traces có thể vắng do sampling, ingestion delay, retention, exporter/collector hoặc quyền datasource. Dashboard nên hiển thị “No logs/traces found” như một trạng thái truy vấn, và người trực cần đối chiếu metrics cùng pipeline telemetry.

## 13. Troubleshooting và tiêu chí nghiệm thu

### 13.1. Bảng xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| /actuator/prometheus 404 | Thiếu registry hoặc chưa expose endpoint | Dependencies, endpoint exposure, path |
| /actuator/prometheus 401/403 | Security policy chặn scrape | Auth/authorization và Prometheus credentials |
| Prometheus target DOWN | Sai host/port/path hoặc app không chạy | Targets page, scrape error, network |
| up không có series | Job label sai hoặc target không còn discovery | Scrape config và labels thực |
| up=1 nhưng request metric trống | Chưa có request, meter chưa tạo, metric name sai | Gọi endpoint và kiểm tra raw exposition |
| /lab/fail không tăng 5xx | Status label khác, exception mapping hoặc request chưa scrape | Raw series theo status/outcome |
| p95 không có dữ liệu | Histogram chưa bật hoặc sai metric name | Bucket series, property histogram, le |
| p95 luôn bằng 0 | Unit/mapping/query sai hoặc không có observations | Histogram count, query raw, unit |
| p95 không tăng sau slow request | Ít samples, scrape/window, histogram bucket | Tạo thêm một lượng nhỏ request lab và kiểm tra buckets |
| Error ratio NaN/No data | Mẫu số bằng 0 hoặc thiếu series | Giữ N/A; kiểm tra traffic và numerator/denominator |
| Error ratio bằng 0 sau 503 | Status matcher sai hoặc window chưa chứa samples | Kiểm tra label values và time range |
| Dashboard trống nhưng Explore có data | Panel datasource, variable, transformation | Query Inspector và panel data frames |
| Tất cả panels No data | Sai datasource/time range/tenant | Test datasource và Explore |
| Variable không có options | Query variable sai cú pháp/label | Query variable editor và label schema |
| application=All làm query nặng | Selector mở rộng mọi app | Default selection, grouping, dashboard scope |
| Logs không tìm thấy failure | Loki labels/ingestion/parser sai | Stream selector và raw logs |
| Trace không tìm thấy | Sampling, export, tenant, retention | Collector, Tempo datasource, trace ID |
| Dashboard cho UP dù app trả 503 | Chỉ xem scrape health | Tách panel up và application error ratio |
| Dashboard cho 0% khi không có traffic | Null/NaN bị ép thành 0 | Sửa No data/value mapping |
| Alert không firing dù panel đỏ | Visualization threshold không phải alert rule | Kiểm tra rule riêng và query evaluation |
| Người xem khác không truy vấn được | Quyền datasource/tenant/folder khác | Kiểm tra authorization, không lách selector |

### 13.2. Trình tự điều tra

1. Xem target health và Prometheus Targets.
2. Kiểm tra endpoint /actuator/prometheus trực tiếp.
3. Mở Explore tìm metric gốc và labels.
4. Chạy request rate, 5xx rate và histogram query riêng.
5. Kiểm tra variables/time range trong Query Inspector.
6. Xác nhận panel transformations không lọc mất frames.
7. Phân biệt No traffic, No data, scrape down và query mismatch.
8. Nếu có Loki/Tempo, kiểm tra pipeline/tenant/retention trước khi kết luận.
9. Ghi lại thời điểm sự kiện và trạng thái phục hồi.

### 13.3. Tiêu chí nghiệm thu

- [ ] /actuator/prometheus hoạt động trong lab.
- [ ] Prometheus target được phát hiện và trạng thái up đúng.
- [ ] Request rate tăng sau /lab/ok.
- [ ] 5xx rate/ratio tăng sau /lab/fail.
- [ ] p95/latency tăng phù hợp sau /lab/slow khi có đủ observations.
- [ ] Scrape health tách biệt với HTTP application errors.
- [ ] No traffic, No data, target down và target absent được phân biệt.
- [ ] Dashboard không map mọi null thành 0/Healthy.
- [ ] Variables/query scope không vô tình mở rộng.
- [ ] Các panels có title, unit, window và description rõ.
- [ ] Query Inspector và Explore xác nhận dữ liệu.
- [ ] Recovery được kiểm tra sau khi khôi phục lab.

## 14. Bài lab end-to-end

### 14.1. Phạm vi và giả định

Lab chạy trên ứng dụng Spring Boot local hoặc sandbox được cấp quyền, Prometheus và Grafana trong môi trường riêng. Tên metric/labels ở bài là ví dụ; thay bằng schema thật. Không chạy lỗi mô phỏng, dừng target hoặc tải traffic trên production.

### Phần A — Chuẩn bị ứng dụng

1. Ghi phiên bản Spring Boot và build tool.
2. Thêm Actuator dependency.
3. Thêm Micrometer Prometheus registry.
4. Cấu hình server port và application name.
5. Expose health và prometheus endpoints theo policy lab.
6. Thêm common tag application.
7. Bật histogram cho HTTP server request timer nếu muốn p95.
8. Khởi động ứng dụng và kiểm tra health endpoint.
9. Mở /actuator/prometheus, xác nhận exposition text.
10. Ghi metric names/labels thực tế vào phiếu lab.

### Phần B — Tạo traffic và metric

11. Thêm controller lab /lab/ok, /lab/fail, /lab/slow.
12. Giới hạn endpoint trong profile/dev module.
13. Gọi một lượng nhỏ /lab/ok.
14. Gọi vài lần /lab/fail và xử lý HTTP 503 trong test client.
15. Gọi vài lần /lab/slow.
16. Chờ ít nhất vài scrape intervals.
17. Xác nhận counter count và status labels.
18. Xác nhận histogram bucket/count/sum.

### Phần C — Scrape và datasource

19. Cấu hình Prometheus job orders-api.
20. Đặt metrics_path /actuator/prometheus.
21. Dùng target hostname đúng với network lab.
22. Kiểm tra Prometheus config và reload.
23. Mở Targets và xác nhận UP.
24. Tạo Prometheus datasource trong Grafana.
25. Save & test datasource, ghi UID.
26. Mở Explore và query up.

### Phần D — PromQL và dashboard

27. Viết request rate từ http_server_requests_seconds_count.
28. Viết 5xx rate với status label thực.
29. Viết error ratio cùng population/window.
30. Viết p95 từ histogram buckets và giữ label le.
31. Viết mean latency để đối chiếu nếu cần.
32. Viết query up và absent(up...) để phân biệt target down/absent.
33. Tạo dashboard Spring Boot - Orders API.
34. Tạo panel Target health.
35. Tạo panel Requests/s.
36. Tạo panel 5xx ratio.
37. Tạo panel p95 latency.
38. Tạo panel status breakdown.
39. Cấu hình units, thresholds và descriptions.

### Phần E — Missing data và phục hồi

40. Chạy baseline /lab/ok, xác nhận traffic và target health.
41. Gọi /lab/fail, xác nhận application error tăng trong khi up vẫn 1.
42. Gọi /lab/slow, kiểm tra histogram/p95.
43. Dừng riêng ứng dụng lab, quan sát up=0.
44. Khởi động lại ứng dụng, kiểm tra target hồi phục.
45. Nếu được phép, loại target khỏi config Prometheus lab, chờ stale và quan sát absent(up...).
46. Khôi phục config gốc, xác nhận target được scrape lại.
47. Thử một application variable không tồn tại để mô phỏng query mismatch.

### Phần F — Kiểm chứng và bàn giao

48. Tạo variable application và kiểm tra query interpolation.
49. Kiểm tra dashboard No data không bị tô xanh.
50. Thêm annotation cho thời điểm 503/slow/scrape down/recovery.
51. Nếu có Loki/Tempo, thử links với time range và application đúng.
52. Dọn dẹp endpoint lab hoặc tắt profile lab sau khi thực hành.
53. Ghi dashboard UID, datasource UID và kết quả PASS/FAIL/NOT_VERIFIED.
54. Hoàn thành phiếu nghiệm thu và ghi các giả định còn lại.

### 14.2. Phiếu kết quả

| Hạng mục | Giá trị / kết quả |
| --- | --- |
| Spring Boot version | … |
| Micrometer/Prometheus registry version | … |
| Grafana version | … |
| Application name | … |
| Prometheus job/target | … |
| Datasource UID | … |
| Metric names và labels thực tế | … |
| Histogram enabled | PASS / FAIL |
| /lab/ok request rate | PASS / FAIL |
| /lab/fail 5xx signal | PASS / FAIL |
| /lab/slow p95 behavior | PASS / FAIL / NOT_VERIFIED |
| up=0 khi app lab dừng | PASS / FAIL |
| Target absent sau loại khỏi lab config | PASS / FAIL / NOT_VERIFIED |
| Query mismatch được nhận diện | PASS / FAIL |
| No traffic khác No data | PASS / FAIL |
| Recovery được xác minh | PASS / FAIL |
| Dashboard panels/units/thresholds | PASS / FAIL |
| Query Inspector/Explore | PASS / FAIL |
| Loki/Tempo drilldown | PASS / FAIL / NOT_VERIFIED |
| Cleanup lab | PASS / FAIL |
| Kết quả cuối | PASS / FAIL / NOT_VERIFIED |

### 14.3. Rubric chấm bài gợi ý

| Tiêu chí | Trọng số | Cách đánh giá |
| --- | ---: | --- |
| Instrumentation và schema | 20% | Actuator/registry, metric names, labels, histogram |
| Prometheus scrape và Explore | 15% | Target UP, scrape path và query raw |
| PromQL RED | 25% | Request rate, 5xx ratio, p95 đúng semantics |
| Dashboard và trạng thái thiếu | 20% | Panels, units, thresholds, No data/zero/down |
| Mô phỏng và recovery | 15% | HTTP 503, slow request, scrape gap, restore |
| Bằng chứng và cleanup | 5% | UID, Inspector, phiếu kết quả và dọn lab |

Rubric là gợi ý học tập, không thay tiêu chí đánh giá chính thức của tổ chức.

### 14.4. Điều kiện PASS

Bài được coi là hoàn thành kỹ thuật khi người học giải thích được nguồn của từng metric, tạo và quan sát traffic bình thường cùng HTTP 5xx, dashboard phân biệt application error với scrape health, có p95 nếu histogram khả dụng, mô tả đúng khác nhau giữa zero/No data/target down/target absent và khôi phục lab sau mô phỏng. Bước nào không có môi trường hoặc quyền để chạy phải ghi NOT_VERIFIED.

## 15. Câu hỏi tự kiểm tra và đáp án

**1. Vì sao cần Actuator và Micrometer Prometheus registry?**  
Actuator expose endpoint quản trị/metrics; Micrometer registry chuyển các meters sang định dạng Prometheus để Prometheus scrape.

**2. Prometheus scrape endpoint nào trong lab?**  
Endpoint metrics, thường là /actuator/prometheus sau khi dependency registry được thêm và endpoint được expose.

**3. Vì sao không expose tất cả Actuator endpoints ra mạng?**  
Một số endpoint có thể tiết lộ cấu hình, môi trường hoặc dữ liệu nhạy cảm; cần giới hạn endpoint và bảo vệ bằng network/authentication policy.

**4. Metric http_server_requests_seconds_count đo điều gì?**  
Số observations/request đã được timer ghi nhận, là counter; không phải RPS.

**5. Vì sao dùng rate() trên request counter?**  
Để ước lượng tốc độ requests/second trong một cửa sổ và xử lý counter reset.

**6. Vì sao rate() phải áp dụng trước khi sum?**  
Để reset của từng counter series được xử lý trước khi tổng hợp các series.

**7. HTTP 503 từ /lab/fail có làm Prometheus up=0 không?**  
Không nhất thiết. Nếu /actuator/prometheus vẫn scrape thành công, up vẫn bằng 1; 503 là application-level error.

**8. up=0 có nghĩa gì?**  
Target vẫn được Prometheus phát hiện nhưng lần scrape thất bại; cần xem Targets và scrape error.

**9. Không có series up khác up=0 thế nào?**  
Không có series có thể do target bị loại khỏi discovery/config hoặc selector sai; up=0 là target còn tồn tại nhưng scrape thất bại.

**10. Vì sao request counter có thể chưa xuất hiện trước request đầu tiên?**  
Meter có thể chỉ được đăng ký/ghi nhận khi handler thực thi lần đầu, tùy instrumentation.

**11. Vì sao p95 cần histogram buckets?**  
Classic histogram lưu observations theo bucket boundaries; Prometheus có thể tổng hợp buckets rồi ước lượng quantile.

**12. Vì sao phải giữ label le khi gọi histogram_quantile?**  
le biểu diễn bucket boundary; bỏ label này trước khi tính quantile sẽ làm mất cấu trúc cần thiết.

**13. Mean duration có thay được p95 không?**  
Không. Mean là tổng thời gian chia số observations; p95 mô tả tail của phân phối và phải được tính từ histogram/quantile phù hợp.

**14. Vì sao không map No data thành 0?**  
No data có thể do scrape, instrumentation hoặc selector sai; 0 là một số đo có thật. Gộp chúng sẽ che mất lỗi telemetry.

**15. Không có request trong 5 phút khác metric absent thế nào?**  
Counter series có thể vẫn tồn tại nhưng rate bằng 0; metric absent nghĩa selector không tìm thấy series/samples trong phạm vi đánh giá.

**16. absent_over_time(http metric[10m]) có chứng minh service down không?**  
Không. Nó chỉ cho biết không có samples của metric trong cửa sổ; phải đối chiếu up, target status, traffic và instrumentation.

**17. Vì sao /lab/slow có thể không làm p95 tăng ngay?**  
P95 là quantile của tất cả observations trong window; vài requests chậm có thể chưa đủ thay đổi percentile đáng kể.

**18. Dashboard threshold có tự tạo alert không?**  
Không. Threshold chỉ điều khiển hiển thị; alert rule cần query, evaluation, no-data handling và notification policy riêng.

**19. Khi target được thêm lại, dashboard có xóa lịch sử lỗi không?**  
Không. Dữ liệu lịch sử vẫn hiển thị trong time range; người trực dùng annotation/time picker để phân biệt lỗi và recovery.

**20. Nếu không có Loki/Tempo trong lab thì báo cáo thế nào?**  
Hoàn thành metrics dashboard và ghi phần logs/traces là NOT_VERIFIED; không giả định datasource, tenant hoặc link đã hoạt động.

## 16. Tài liệu tham khảo, giới hạn phiên bản và ghi nhớ

### 16.1. Tài liệu chính thức

1. [Spring Boot Actuator](https://docs.spring.io/spring-boot/reference/actuator/): endpoints, exposure và security.
2. [Spring Boot metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer meters, common tags và distribution settings.
3. [Micrometer Prometheus registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html): Prometheus naming và exposition.
4. [Prometheus configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape configs, targets và scrape intervals.
5. [Prometheus querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, instant/range queries và absent data.
6. [Prometheus query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, absent, absent_over_time và histogram_quantile.
7. [Grafana Prometheus datasource](https://grafana.com/docs/grafana/latest/datasources/prometheus/): kết nối datasource và query editor.
8. [Grafana dashboards](https://grafana.com/docs/grafana/latest/dashboards/): tạo dashboard, panels và time range.
9. [Grafana thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/): cấu hình threshold trong visualization.
10. [Grafana annotations](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/annotate-visualizations/): đánh dấu sự kiện trên dashboard.
11. [Grafana alerting](https://grafana.com/docs/grafana/latest/alerting/): alert rules, no-data handling và notification policies.
12. [Grafana Loki LogQL](https://grafana.com/docs/loki/latest/query/): stream selectors và log queries.
13. [Grafana Tempo TraceQL](https://grafana.com/docs/tempo/latest/traceql/): tìm kiếm traces và span/resource attributes.

### 16.2. Giới hạn phiên bản và môi trường

Tên metric, label, endpoint security, Actuator property, histogram configuration, Grafana menu và PromQL histogram behavior phụ thuộc phiên bản Spring Boot, Micrometer, Prometheus, Grafana và plugin. Các metric names trong bài là ví dụ phổ biến; hãy đọc trực tiếp exposition endpoint và query Explore trước khi dùng. Query examples giả định classic histogram và label application/status; native histograms hoặc custom conventions có thể cần biểu thức khác.

Không chạy lỗi mô phỏng, dừng target hoặc thay scrape configuration trên production. Dashboard có thể dùng chung cho nhiều môi trường, nhưng data source authorization, tenant isolation và quyền xem cần được enforce ở backend; variables không phải cơ chế bảo mật. Các ngưỡng 5xx/p95 trong bài là ngưỡng lab, không phải SLO mặc định.

### Ghi nhớ

Dashboard Spring Boot đáng tin phải tách **sức khỏe scrape** khỏi **sức khỏe ứng dụng**. HTTP 503 có thể xảy ra trong khi Prometheus vẫn scrape thành công; ngược lại, target có thể down dù dashboard chưa có error samples. Dùng Actuator/Micrometer để xuất counters và histogram, Prometheus scrape đúng endpoint, rồi dùng PromQL tính request rate, 5xx ratio và p95. Mô phỏng traffic bình thường, lỗi và độ trễ trong lab; kiểm tra riêng zero traffic, No data, scrape failure, target absent và query mismatch. Giữ No data khác 0, ghi annotation cho sự kiện, xác minh bằng Explore/Query Inspector và luôn khôi phục môi trường lab sau khi thực hành.

