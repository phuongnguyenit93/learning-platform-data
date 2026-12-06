# Đối chiếu số liệu ứng dụng với tải thử nghiệm và truy vấn PromQL

## 1. Vì sao load test và Prometheus không luôn báo cùng một con số?

Một nhóm vận hành Spring Boot chạy thử tải với mục tiêu 20 HTTP request/giây trong 4 phút. Công cụ sinh tải báo khoảng 4.800 requests, 5% HTTP 503 và p95 latency khoảng 230ms. Trong Grafana, truy vấn PromQL lại thấy số request 4.750, p95 250ms hoặc throughput chỉ khoảng 19,8 RPS.

Các con số khác nhau chưa đủ chứng minh instrumentation có lỗi. Có ít nhất bốn góc nhìn:

1. **Load generator** đếm request đã gửi, response đã nhận, lỗi kết nối, duration phía client và lượt tải không khởi chạy được.
2. **Spring Boot/Micrometer** ghi các HTTP requests đã đi qua instrumentation, thường phân nhóm theo method, route template và status.
3. **Prometheus** scrape định kỳ các counter và histogram, rồi `rate()`/`increase()` ước lượng dựa trên các điểm mẫu.
4. **Grafana** vẽ dữ liệu qua một khoảng thời gian và bước truy vấn; nếu chọn thời gian hoặc bộ lọc khác báo cáo test, số liệu khó khớp.

Mục tiêu là kiểm chứng **cùng một đại lượng, cùng đối tượng, cùng thời điểm**, thay vì ép hai số từ hai công cụ phải bằng tuyệt đối.

Bài này thuộc chương *Java và Spring Boot* của module Prometheus: kết nối instrument ứng dụng, endpoint Actuator, scrape, PromQL, TSDB, histogram, nhãn, recording/alerting rules, Grafana và bài toán hiệu năng/cardinality.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Bật endpoint `/actuator/prometheus` và HTTP request metrics của Micrometer.
- Tạo ba handler trả HTTP 200 nhanh, HTTP 200 chậm và HTTP 503 có chủ ý.
- Chạy một kịch bản tải k6 theo arrival rate, với cơ cấu request được kiểm soát.
- So sánh request count, RPS, HTTP 5xx ratio, mean latency, p95 và SLO bucket.
- Hiểu sai số từ scrape interval, nội suy `rate()`/`increase()`, counter reset và các cửa sổ đo.
- Phân biệt lỗi phía client, proxy, load generator và HTTP server observation.
- Chẩn đoán các chênh lệch và bảo đảm nhãn route không gây high cardinality.
- Thiết kế checklist, dashboard và quy trình ghi nhận kết quả có thể lặp lại.

## 2. Kiến trúc đối chiếu: request thật đi đường nào?

```mermaid
flowchart LR
    K["k6<br/>http_reqs / http_req_failed / http_req_duration"] -->|"HTTP load"| A["Spring Boot<br/>HTTP handlers"]
    A --> M["Micrometer<br/>http.server.requests"]
    M --> E["Actuator<br/>/actuator/prometheus"]
    P["Prometheus Server"] -->|"Scrape 15s"| E
    P --> T["TSDB"]
    T --> Q["PromQL<br/>rate / increase / histogram_quantile"]
    Q --> G["Grafana / alerting rules"]
```

Một chuỗi kiểm thử hợp lệ cần bảo đảm k6 và Prometheus đều đang nhìn **cùng instance** hoặc cùng tập replicas. Nếu k6 gọi Kubernetes Service phân phối request tới bốn Pods nhưng Prometheus chỉ scrape một Pod, số lượng server metrics có thể chỉ bằng khoảng một phần tư của k6.

### 2.1. Phân biệt các metric

| Nguồn | Tên thường gặp | Đại lượng đo |
| --- | --- | --- |
| k6 | `http_reqs` | Số HTTP requests đã thực hiện ở phía client |
| k6 | `http_req_failed` | Tỷ lệ HTTP requests bị coi là failed theo expected-response policy của k6 |
| k6 | `http_req_duration` | Thời gian gửi request + chờ server + nhận response; **không bao gồm** thời gian thiết lập connection/DNS/TLS |
| k6 | `dropped_iterations` | Iterations không thể bắt đầu đúng lịch do không đủ VUs/điều kiện thực thi |
| Spring Boot / Micrometer | `http.server.requests` | Meter HTTP server observations, tên dùng trong ứng dụng/Actuator JSON |
| Prometheus exposition | `http_server_requests_seconds_count` | Count của HTTP Timer, tăng theo observations hoàn tất |
| Prometheus exposition | `http_server_requests_seconds_sum` | Tổng thời gian của các observations, đơn vị giây |
| Prometheus exposition | `http_server_requests_seconds_bucket` | Classic histogram tích lũy theo nhãn `le`, **chỉ xuất nếu được bật** |
| Prometheus | `up` | Lần scrape target thành công (`1`) hoặc thất bại (`0`); không phải uptime/nghiệp vụ HTTP |

Tên `http_server_requests_seconds_*` là cách xuất phổ biến, **không phải cam kết áp dụng cho mọi phiên bản**. Phải xem dữ liệu thực ở `/actuator/prometheus`; tên meter ở `/actuator/metrics` có thể khác tên đã normalize sang Prometheus.

## 3. Điều kiện để số liệu có thể so sánh

Sử dụng lab được kiểm soát, không tạo tải không được phép lên production. Giả định:

- Một ứng dụng Spring Boot Web chạy `127.0.0.1:8080`.
- Prometheus chạy `127.0.0.1:9090`.
- k6 chạy cùng host hoặc một máy có thể truy cập endpoint ứng dụng.
- JDK và Spring Boot version tương thích project; dependencies do Spring Boot BOM quản lý.
- Không có traffic ngoài load test đến ba route dùng để so sánh, hoặc có baseline để loại nhiễu.

Nếu Prometheus/k6/app chạy trong Docker, VM hoặc Kubernetes, `127.0.0.1` chỉ chính network namespace của từng tiến trình. Dùng DNS/Service/IP thực tế chứ không mặc định localhost có thể liên thông.

Trước khi thực hiện, ghi lại:

| Yếu tố | Thông tin cần lưu |
| --- | --- |
| Build | JDK, Spring Boot, Micrometer, ứng dụng commit/version |
| Hạ tầng | Số replica, CPU/RAM, network, load balancer |
| Tải thử | Request mix, RPS mục tiêu, duration, VU limit |
| Scrape | `scrape_interval`, timeout, job, instance, path |
| Metric | Tên metric, nhãn `uri`/`method`/`status`, histogram buckets |
| Thời gian | Start/end k6, múi giờ, đồng bộ đồng hồ |
| Dashboard | Query window, step, label filters, panel unit |

Phần lớn sai lệch nghiêm trọng bắt nguồn từ **định nghĩa hoặc phạm vi phép đo không nhất quán**, không phải từ một phép tính PromQL đơn lẻ.

## 4. Bật metrics Spring Boot với Actuator và Micrometer

Ứng dụng Spring Boot Web thông thường sử dụng Actuator và Prometheus registry.

Đoạn dependencies Maven (đặt trong `<dependencies>` của project đã có Spring Boot BOM):

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
  <groupId>io.micrometer</groupId>
  <artifactId>micrometer-registry-prometheus</artifactId>
  <scope>runtime</scope>
</dependency>
```

Gradle Groovy DSL:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

Ở Spring Boot 4 và những version thay đổi starter/auto-configuration, rà soát tài liệu đúng version và dependency tree. Đừng trộn registry Prometheus client mới và legacy simpleclient chỉ để “chắc tương thích”.

### 4.1. application.yml minh họa

```yaml
server:
  port: 8080

spring:
  application:
    name: metrics-load-lab

management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus"
  metrics:
    tags:
      application: metrics-load-lab
      environment: lab
    distribution:
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests: 50ms,100ms,250ms,300ms,500ms,1s
```

Ở các phiên bản Spring Boot hỗ trợ nhóm properties này:

- `exposure.include` mở các endpoint chẩn đoán/metrics qua HTTP.
- `management.metrics.tags` thêm tags ổn định vào metrics của ứng dụng.
- `percentiles-histogram` cấu hình phát histogram cho `http.server.requests`.
- `slo` đặt ranh giới bucket có ý nghĩa, gồm `300ms` để so trực tiếp SLO.

Các properties và cách phiên bản registry xuất histogram cần được kiểm chứng trên runtime thật. Nếu `_bucket` không xuất hiện, đừng chạy ngay query p95 rồi kết luận Prometheus lỗi: kiểm tra hiệu lực của cấu hình distribution, tên meter và phiên bản.

### 4.2. Đừng scrape nhầm Actuator endpoint

| Endpoint | Đầu ra | Dùng cho |
| --- | --- | --- |
| `/actuator/health` | Health của ứng dụng | Readiness/liveness theo cấu hình |
| `/actuator/metrics` | JSON danh sách/chi tiết Micrometer meters | Chẩn đoán có meter nào |
| `/actuator/prometheus` | Prometheus/OpenMetrics exposition | **Prometheus server scrape** |

Actuator endpoint phải được expose và bảo vệ bằng network/security policy; exposure không đồng nghĩa xác thực. Với Spring Security hoặc management port riêng, kiểm tra quyền, base path và port thực tế.

## 5. Ba HTTP endpoints có tải dự đoán được

Để đối chiếu, ta cần một API có response và latency được kiểm soát:

| Route | Kết quả | Latency lab chủ yếu | Dùng để kiểm tra |
| --- | --- | --- | --- |
| `GET /api/lab/ok` | 200 | Nhanh | Throughput thành công |
| `GET /api/lab/slow` | 200 | Chờ khoảng 200ms | Đuôi phân phối latency |
| `GET /api/lab/fail` | 503 | Nhanh | HTTP 5xx ratio |

Ví dụ Controller chỉ dành cho lab:

```java
package example.observability;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/lab")
public class LoadLabController {
    private final Counter accepted;
    private final Counter rejected;

    public LoadLabController(MeterRegistry registry) {
        accepted = Counter.builder("lab.business.operations")
            .description("Lab business operations")
            .tag("result", "accepted")
            .register(registry);

        rejected = Counter.builder("lab.business.operations")
            .description("Lab business operations")
            .tag("result", "rejected")
            .register(registry);
    }

    @GetMapping("/ok")
    public ResponseEntity<String> ok() {
        accepted.increment();
        return ResponseEntity.ok("ok");
    }

    @GetMapping("/slow")
    public ResponseEntity<String> slow() throws InterruptedException {
        // Mô phỏng chờ 200ms; không chặn thread theo cách này trong production.
        Thread.sleep(200);
        accepted.increment();
        return ResponseEntity.ok("slow");
    }

    @GetMapping("/fail")
    public ResponseEntity<String> fail() {
        rejected.increment();
        return ResponseEntity.status(503).body("planned_failure");
    }
}
```

Ở Spring MVC với observation HTTP server được bật, framework thường tự tạo meter `http.server.requests` cho cả ba routes. Counter custom `lab.business.operations` là **một phép đo khác**, phản ánh điểm code gọi `increment()` trong handler.

Với hệ thống nghiệp vụ thật, việc một request nhận HTTP 200 không nhất thiết tương đương một operation đã commit transaction; hãy đặt counter tại điểm mang ngữ nghĩa nghiệp vụ chính xác. Một request có thể tạo nhiều operation hoặc không có operation nào.

### 5.1. Xác minh API trước khi tải

```bash
curl -i http://127.0.0.1:8080/api/lab/ok
curl -i http://127.0.0.1:8080/api/lab/slow
curl -i http://127.0.0.1:8080/api/lab/fail
```

Kỳ vọng lần lượt HTTP `200`, `200` và `503`. Không dùng `curl -f` để kiểm tra `/fail` vì 503 là response **được lên kế hoạch**, không phải lỗi lab.

Tiếp theo:

```bash
curl -fsS http://127.0.0.1:8080/actuator/metrics
curl -fsS http://127.0.0.1:8080/actuator/metrics/http.server.requests
curl -fsS http://127.0.0.1:8080/actuator/prometheus
```

Tìm các dòng dạng minh họa:

```text
http_server_requests_seconds_count{uri="/api/lab/ok",status="200",...} 1
http_server_requests_seconds_count{uri="/api/lab/fail",status="503",...} 1
http_server_requests_seconds_sum{uri="/api/lab/slow",status="200",...} 0.20
http_server_requests_seconds_bucket{uri="/api/lab/slow",le="0.3",...} 1
```

Trong thực tế có thêm method, application, exception, outcome và labels khác. Không sao chép dấu ba chấm vào metric exposition; bảng chỉ mô tả hình dạng.

### 5.2. Không nhầm dữ liệu giả với độ trễ cam kết

`Thread.sleep(200)` chỉ là thời gian chờ tối thiểu của nhánh slow; thời gian HTTP thực có thêm framework scheduling, serialization, JVM GC và network. Nếu kết quả p95 cao hơn 200ms, trước tiên xác định ranh giới latency đo được.

## 6. Đặt Prometheus scrape đúng ứng dụng

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: spring-lab
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["127.0.0.1:8080"]
        labels:
          environment: lab
```

Ở đây `job="spring-lab"` xuất phát từ Prometheus config và `instance="127.0.0.1:8080"` thường từ target address. Những tags Micrometer như `application="metrics-load-lab"` có thể xuất trong metrics ứng dụng nhưng **không bắt buộc xuất trên `up`** (vì `up` do Prometheus tự tạo).

Kiểm tra config:

```bash
promtool check config ./prometheus.yml
```

Sau khi khởi chạy/reload, xem Targets và truy vấn:

```promql
up{job="spring-lab"}
```

```promql
scrape_duration_seconds{job="spring-lab"}
```

```promql
scrape_samples_scraped{job="spring-lab"}
```

`up=1` cho thấy scrape thành công, **không** chứng minh service nghiệp vụ không có lỗi. `scrape_samples_scraped` đếm số mẫu đọc từ exporter trong một lần scrape; **không được** so trực tiếp với `http_reqs` của k6.

Nếu `up=0`, kiểm tra `lastError` ở Targets: network, port, Actuator path, 401/403, timeout hoặc lỗi parse. Chỉ tiếp tục load test khi đã có chuỗi metrics ứng dụng hợp lệ.

## 7. Phải biết metric name và labelset thực sự có gì

Spring Boot/Micrometer thường có meter `http.server.requests`. Khi export sang Prometheus có thể xuất:

```text
http_server_requests_seconds_count
http_server_requests_seconds_sum
http_server_requests_seconds_bucket
```

Tuy nhiên tên, tags và kiểu histogram phụ thuộc registry, phiên bản và cấu hình. Dùng PromQL:

```promql
http_server_requests_seconds_count{job="spring-lab"}
```

Nếu trống, quay lại `/actuator/prometheus`, kiểm tra meter đã được tạo chưa, endpoint có xuất metric không và filter/metric relabeling có loại nó không.

### 7.1. Đặc biệt quan tâm nhãn uri

Với lab, cần `uri` mang route template:

```text
uri="/api/lab/ok"
uri="/api/lab/slow"
uri="/api/lab/fail"
```

Nếu app thật có `GET /api/orders/1001` và `GET /api/orders/1002`, nhãn nên là `uri="/api/orders/{id}"` chứ không phải hai URL thật. Đưa `user_id`, `request_id`, ID order hoặc query string vào tags có thể tạo high cardinality/series churn làm cả exporter và Prometheus quá tải.

### 7.2. Nhãn status và failure definition

Nhãn `status` thường dạng `"200"`/`"503"`. Nhưng cần kiểm tra đúng tên `status` và labels của runtime. Một ứng dụng có thể có nhãn `outcome` hoặc `exception` bổ sung. Đừng viết alert với matcher không hề tồn tại.

## 8. Ghi baseline trước khi chạy k6

Counter không tự reset về 0 khi bạn bắt đầu test. Nếu trước đó gọi `curl` vài lần, counter đã có số lớn hơn 0. Muốn so đúng một đợt tải, ghi **baseline** của đúng ba route:

```promql
sum(
  http_server_requests_seconds_count{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)"
  }
)
```

Trong điều kiện không có traffic khác/restart, gọi giá trị trước bài `C_before` và sau test + scrape cuối `C_after`:

```text
Observed server requests ≈ C_after - C_before
```

Phương pháp này phù hợp để kiểm tra nhanh trong lab một instance, nhưng không đúng nếu có counter reset, thiếu replica hoặc nhiều traffic nền. K6 và Prometheus phải cùng nhìn đúng service/instance và cùng khoảng thời gian.

Ghi thời điểm trước tải, trạng thái `up=1` và giá trị `lab_business_operations_total` (nếu có). Đợi tối thiểu vài chu kỳ scrape để baseline có điểm đo ổn định.

## 9. Thiết kế tải k6 với tỷ lệ request biết trước

Sử dụng **constant-arrival-rate** để k6 cố khởi chạy 20 iterations/giây trong 4 phút. Mỗi iteration gửi **một HTTP request**. Phân bổ dự kiến:

- 80% đến `/api/lab/ok`.
- 15% đến `/api/lab/slow`.
- 5% đến `/api/lab/fail`.

Với điều kiện mọi iteration đã lên lịch đều thực hiện:

```text
4 phút = 240 giây
Tổng dự kiến = 20 × 240 = 4800 HTTP requests

/ok   = 16/20 × 4800 = 3840
/slow =  3/20 × 4800 = 720
/fail =  1/20 × 4800 = 240
HTTP 503 dự kiến = 5%
```

Đây chỉ là **tải dự kiến**. Nếu không đủ VU, k6 ghi `dropped_iterations` và có thể phát ít request hơn. Nếu request lỗi trước khi tới app, client/server counts cũng có thể lệch.

### 9.1. load-lab.js minh họa

```javascript
import http from 'k6/http';
import { check } from 'k6';
import exec from 'k6/execution';

const BASE_URL = __ENV.BASE_URL || 'http://127.0.0.1:8080';

export const options = {
  discardResponseBodies: true,
  scenarios: {
    lab_load: {
      executor: 'constant-arrival-rate',
      rate: 20,
      timeUnit: '1s',
      duration: '4m',
      preAllocatedVUs: 30,
      maxVUs: 80,
    },
  },
  thresholds: {
    'http_req_failed{scenario:lab_load}': ['rate<0.10'],
    'http_req_duration{scenario:lab_load}': ['p(95)<500'],
    dropped_iterations: ['count<1'],
  },
};

export default function () {
  const slot = exec.scenario.iterationInTest % 20;

  let route;
  let expected;
  if (slot < 16) {
    route = '/api/lab/ok';
    expected = 200;
  } else if (slot < 19) {
    route = '/api/lab/slow';
    expected = 200;
  } else {
    route = '/api/lab/fail';
    expected = 503;
  }

  const response = http.get(BASE_URL + route, {
    tags: { name: route },
  });
  check(response, {
    'status matches planned route': (r) => r.status === expected,
  });
}
```

Giải thích:

- `constant-arrival-rate` cố duy trì tốc độ **bắt đầu iterations**; không đảm bảo số requests server xử lý.
- `iterationInTest % 20` tạo cơ cấu 16:3:1 giữa ba routes trên các iteration thực thi.
- `preAllocatedVUs` là năng lực VU khởi tạo, `maxVUs` cho phép tăng có giới hạn. Nếu thấy `dropped_iterations`, kiểm tra cả thiếu VU và hệ thống đang phản hồi quá chậm.
- `tags: { name: route }` cố định nhóm URL trong dữ liệu k6, tránh tag theo dynamic path.
- `http_req_failed` theo mặc định coi HTTP 503 là failure. `check` kiểm tra “HTTP status đúng theo kịch bản”; vì vậy check có thể PASS ở route trả 503, **không mâu thuẫn** với failure rate tăng.
- Thresholds là ví dụ lab, trong đó 503 ~5% nên `http_req_failed < 10%` được đặt có chủ ý; sản phẩm thật cần ngưỡng theo SLO.

Chạy:

```bash
k6 run load-lab.js
```

Nếu app ở host khác, truyền `BASE_URL` qua environment hoặc tùy chọn CLI k6 phù hợp hệ điều hành. Không chạy tải này trên production nếu chưa có kiểm soát thay đổi.

### 9.2. Cần ghi gì từ báo cáo k6?

| Chỉ số k6 | Dùng để đối chiếu |
| --- | --- |
| `http_reqs` | Số HTTP requests đã thực hiện và tốc độ trung bình |
| `http_req_failed` | Failure rate theo định nghĩa client |
| `http_req_duration` | Mean, p90, p95 và p99 latency phía client |
| `checks` | Phần trăm assertion thành công |
| `dropped_iterations` | Những iteration k6 không khởi chạy được |
| `vus`/`vus_max` hoặc cấu hình executor | Nguồn lực tạo tải |
| Start/end timestamps | Mốc thời gian để đặt truy vấn PromQL |

Không dùng `http_reqs` như số **operations nghiệp vụ đã commit**, và không dùng `dropped_iterations` như số HTTP errors; đó là hai loại sự kiện khác nhau.

## 10. Đồng bộ thời gian: test duration khác PromQL range

Mô hình thời gian:

```text
t0         t1                            t2          t3
|----------|=============================|-----------|
warm-up    k6 bắt đầu                   k6 dừng    scrape tiếp
  ↑        <------ tải 4 phút -------->             ↑
baseline                                          snapshot sau test
```

- `t0`: warm-up JVM, kiểm tra endpoint, đợi đủ lần scrape, chép counter baseline.
- `t1`: bắt đầu lịch iteration của k6.
- `t2`: k6 ngừng phát iteration theo lịch; có thể vẫn còn request đang hoàn tất trong một khoảng kết thúc có kiểm soát.
- `t3`: đợi các request hoàn tất và có scrape tiếp theo, chép counter cuối.

Nếu ngay khi k6 kết thúc bạn chạy `increase(counter[4m])`, thời điểm cửa sổ có thể **không khớp chính xác** t1–t2. Tương tự Grafana “Last 1h” có thể bao gồm một khoảng dài không có tải.

**Phân biệt mục đích:**

- Đo **RPS ổn định**: truy vấn `rate(...[1m])` hoặc `[2m]` ở giữa bài test.
- Đo **tổng request toàn bài**: snapshot counter trước/sau hoặc `increase()` trên cửa sổ được chọn.
- Đo **p95 của giai đoạn**: dùng histogram buckets của cùng tập requests và khoảng thời gian tương ứng.
- So client/server latency: lưu ý biên đo khác nhau dù đồng bộ cửa sổ.

Các đồng hồ host k6/Prometheus/app phải được đồng bộ đủ tốt. `step` trong Grafana điều chỉnh độ phân giải truy vấn vẽ đồ thị, **không** làm ứng dụng xuất thêm mẫu.

## 11. Đếm số request bằng PromQL

Counter HTTP server thường có series `http_server_requests_seconds_count`. Tổng count tức thời của ba route:

```promql
sum(
  http_server_requests_seconds_count{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)"
  }
)
```

Nếu không có restart và traffic nền, chênh lệch snapshot t0–t3 có thể gần số requests k6 đã hoàn tất trên app.

### 11.1. increase() có nội suy và có thể trả số lẻ

```promql
sum(
  increase(http_server_requests_seconds_count{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)"
  }[4m])
)
```

`increase()` tính tăng trưởng counter trong range, điều chỉnh resets và **extrapolate** đến ranh giới cửa sổ, nên có thể trả `4751.7` thay vì số nguyên.

Vì thế không dùng `increase()` làm một hệ audit đếm từng HTTP transaction với đòi hỏi trùng tuyệt đối khi scrape 15 giây. Dùng logs hoặc công cụ ghi request-level khi cần đối soát chính xác.

### 11.2. Rate trước, sum sau

Đúng:

```promql
sum(
  rate(http_server_requests_seconds_count{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)"
  }[2m])
)
```

`rate()` nên tính trên **từng counter** trước khi aggregate để xử lý counter reset của từng instance hoặc tag set. Tổng hợp trước có thể che reset của một replica.

### 11.3. Khi request count lệch

| k6/client và app/server | Nguyên nhân khả dĩ |
| --- | --- |
| k6 thấp hơn RPS lên lịch | `dropped_iterations` do không đủ VUs, latency tăng hoặc test dừng sớm |
| k6 gửi nhưng server không đếm | DNS/TCP/timeout, gateway/proxy trả response trước app, target mismatch |
| server count cao hơn k6 | Traffic ngoài test, manual curl, health probes, cửa sổ query rộng |
| chỉ 1/2 số requests | Prometheus chỉ scrape một trong hai replica, k6 qua load balancer |
| count lệch sau restart | Counter reset; snapshot delta không hợp lệ |
| count còn thiếu ngay sau k6 | Prometheus chưa thực hiện scrape cuối hoặc requests chưa hoàn tất |
| count rỗng nhưng `up=1` | Sai tên metric/tag, HTTP observation bị vô hiệu hóa hoặc metric relabeling drop mẫu |

Mỗi sai lệch phải được truy vết đến một lớp cụ thể; không đổi PromQL window chỉ để ép kết quả giống báo cáo.

## 12. Throughput: so rate thực với arrival rate mong muốn

K6 `rate:20` là lịch tải. HTTP server throughput trong một cửa sổ 2 phút:

```promql
sum(
  rate(http_server_requests_seconds_count{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)"
  }[2m])
)
```

Kết quả đơn vị **request/giây**. Nếu có đủ VU và ứng dụng đáp ứng bình thường, giá trị ở giữa test có thể xấp xỉ 20.

Xem theo route:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_count{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)"
  }[2m])
)
```

Giá trị lý thuyết:

```text
/ok   khoảng 16 request/s
/slow khoảng  3 request/s
/fail khoảng  1 request/s
Tổng  khoảng 20 request/s
```

Vì HTTP observations được ghi khi request hoàn tất, thời điểm server thấy count có thể trễ hơn thời điểm client bắt đầu request. `rate[2m]` làm mượt xu hướng; khi tải kết thúc, biểu đồ còn hiển thị rate cao một thời gian vì cửa sổ vẫn bao gồm dữ liệu giai đoạn tải.

### 12.1. rate() khác irate()

- `rate(counter[2m])`: tốc độ trung bình, thường phù hợp đồ thị throughput và alert.
- `irate(counter[2m])`: dùng hai điểm gần nhất, nhạy với biến động ngắn và có thể nhiễu hơn.

Không dùng một điểm `irate()` để đối chiếu với **trung bình toàn bài test** từ k6.

### 12.2. Load generator cũng có thể là nút nghẽn

Khi `dropped_iterations` tăng, không thể kết luận server đạt giới hạn trước khi kiểm tra VU/CPU/network của máy k6. Nếu dùng `constant-vus` thay `constant-arrival-rate`, response time tăng làm một VU mất lâu hơn mỗi vòng, throughput có thể giảm ngay cả khi không có dropped iterations.

Mục tiêu RPS và concurrency là hai phép đo khác nhau, cần ghi rõ mô hình executor.

## 13. Tỷ lệ lỗi: HTTP 5xx khác http_req_failed

Route `/api/lab/fail` trả 503 có chủ ý cho khoảng 5% requests.

Truy vấn server 5xx rate:

```promql
sum(
  rate(http_server_requests_seconds_count{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)",
    status=~"5.."
  }[2m])
)
```

Tỷ lệ lỗi 5xx:

```promql
sum(
  rate(http_server_requests_seconds_count{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)",
    status=~"5.."
  }[2m])
)
/
sum(
  rate(http_server_requests_seconds_count{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)"
  }[2m])
)
```

Kết quả `0.05` tức là `5%` khi mẫu số có dữ liệu; không đọc `0.05` thành `0,05%`. Trong Grafana, chọn đơn vị Percent 0–1, hoặc nhân 100 để hiển thị theo thang 0–100.

### 13.1. Tại sao hai tỷ lệ có thể khác nhau?

`http_req_failed` của k6 tuân theo expected-response policy. Mặc định những HTTP status không được mong đợi, trong đó có 503, được tính là failed. Ngoài ra còn có request timeout/lỗi kết nối ở phía client.

PromQL matcher `status=~"5.."` chỉ nhìn thấy những observations server thực sự ghi có status 5xx. Nó không tính:

- DNS/connect failure trước khi request tới app.
- Gateway/proxy trả 502 hoặc 503 mà app chưa nhìn thấy.
- Lỗi HTTP 4xx có thể bị k6 xem là failed.
- Iteration bị drop nên chưa gửi request.
- Những mã HTTP không được framework instrumentation ghi nhận.

Vì thế chỉ so hai tỷ lệ trực tiếp khi cùng **định nghĩa lỗi** và cùng **tập request**.

### 13.2. Checks trong k6 không đồng nghĩa không có HTTP errors

Script `check` rằng response khớp status dự kiến. Route `/fail` trả 503 đúng kế hoạch nên assertion có thể PASS trong khi `http_req_failed` là khoảng 5%.

- `checks`: API có phản hồi đúng theo testcase hay không?
- `http_req_failed`: client coi bao nhiêu requests là failures?
- Server 5xx rate: ứng dụng ghi nhận bao nhiêu responses 5xx?

Tùy SLO, cần thiết kế một định nghĩa chuẩn và diễn giải rõ trên dashboard.

## 14. Latency: Timer server và duration client không cùng phạm vi

k6 `http_req_duration` đo thời gian HTTP gửi/chờ/nhận response, **không gồm DNS/connect/TLS**. Server Timer của Micrometer đo giai đoạn request đi qua framework observation trong ứng dụng. Các pha này không trùng tuyệt đối:

| Thành phần độ trễ | k6 duration | Server Timer |
| --- | --- | --- |
| DNS/TCP/TLS setup | Không thuộc `http_req_duration` | Không |
| Client gửi request và chờ network | Có | Chỉ đo phần framework xử lý |
| JVM, controller, serialization | Có ảnh hưởng tới client duration | Có trong phạm vi server instrumentation |
| Proxy/ingress xử lý trước app | Có thể có | Không có nếu nằm ngoài JVM |
| Truyền/nhận response đến client | Có | Không nhất thiết tính toàn bộ |
| Client scheduler/timeouts | Có thể ảnh hưởng | Không nhất thiết |

Vì vậy k6 p95 và Prometheus p95 không cần bằng nhau tới từng mili giây. Một proxy chậm làm k6 duration tăng nhưng server Timer có thể vẫn thấp.

### 14.1. Mean latency từ _sum/_count

```promql
sum(
  rate(http_server_requests_seconds_sum{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)"
  }[2m])
)
/
sum(
  rate(http_server_requests_seconds_count{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)"
  }[2m])
)
```

Đơn vị kết quả là **giây/request**. Để so với k6 thường hiển thị milliseconds, nhân `1000`. Đây là trung bình được **trọng số theo số request**; không lấy mean của từng route rồi trung bình đều vì các route có lưu lượng 80/15/5 khác nhau.

### 14.2. Không suy p95 từ mean

Hai hệ thống có cùng `_count` và `_sum` có thể có phân phối latency rất khác. Chúng không đủ để khôi phục p95. Muốn phân vị cần histogram, summary hoặc raw observations thích hợp.

## 15. Histogram classic: p95 có sai số nội suy

Nếu `http_server_requests_seconds_bucket` thực sự tồn tại:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="spring-lab",
      uri=~"/api/lab/(ok|slow|fail)"
    }[2m])
  )
)
```

Đây là **p95 của tổng hợp observations** theo các bucket, đơn vị giây. Giữ `le` khi aggregate là bắt buộc với classic histograms.

Để xem p95 theo route:

```promql
histogram_quantile(
  0.95,
  sum by (uri, le) (
    rate(http_server_requests_seconds_bucket{
      job="spring-lab",
      uri=~"/api/lab/(ok|slow|fail)"
    }[2m])
  )
)
```

Không lấy trung bình ba p95 theo route hay p95 từ nhiều replicas để tính p95 toàn service. Quantile không cộng/trung bình như số lượng.

### 15.1. Vì sao p95 Prometheus khác p95 k6?

- k6 có thể tính từ tập durations của requests phía client.
- Classic histogram đếm observations theo các buckets `le`, sau đó `histogram_quantile` **nội suy** trong bucket chứa p95.
- Bucket quá rộng làm ước lượng phân vị kém chính xác.
- Cửa sổ `[2m]` của query và giai đoạn k6 tổng hợp 4 phút có thể khác nhau.
- Request mix hoặc filter status/route không giống nhau.
- K6 và server Timer có biên đo khác nhau.

Muốn phân biệt sai số do histogram với sai số do mạng, trước tiên thử so **cùng một route/status và khoảng thời gian**; sau đó kiểm tra bucket boundaries.

### 15.2. Native histogram là đường truy vấn khác

Nếu registry/server thực sự xuất native histogram, một phép tính kiểu:

```promql
histogram_quantile(
  0.95,
  sum(
    rate(http_server_requests_seconds{
      job="spring-lab",
      uri=~"/api/lab/(ok|slow|fail)"
    }[2m])
  )
)
```

có thể phù hợp. **Chỉ dùng khi metric cơ sở chứa native histogram samples**; không thay thế máy móc query classic `_bucket` khi nguồn không có native histograms. Tùy version/format, tính năng có thể khác.

## 16. Kiểm tra SLO bằng bucket đúng ngưỡng

Giả sử yêu cầu: ít nhất 95% HTTP requests lab hoàn tất dưới 300ms.

Nếu có bucket `le="0.3"`, tính tỷ lệ:

```promql
sum(
  rate(http_server_requests_seconds_bucket{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)",
    le="0.3"
  }[2m])
)
/
sum(
  rate(http_server_requests_seconds_count{
    job="spring-lab",
    uri=~"/api/lab/(ok|slow|fail)"
  }[2m])
)
```

Giá trị `0.98` tương ứng 98% observations không vượt 300ms, nếu bucket và input labels hợp lệ.

Đây là cách đo trực tiếp **tỷ lệ dưới ranh giới SLO**, khác với việc ước lượng p95 rồi so với 300ms. Khi có bucket đúng ranh giới, tỷ lệ bucket thường dễ diễn giải cho SLO threshold hơn nội suy quantile.

### 16.1. Phải kiểm tra bucket có thật

```promql
count by (le) (
  http_server_requests_seconds_bucket{
    job="spring-lab",
    uri="/api/lab/slow"
  }
)
```

Nếu không có `le="0.3"`, query tỷ lệ ngưỡng trên sẽ không có đủ dữ liệu. Kiểm tra `management.metrics.distribution.slo`, việc bật histogram và exposition.

### 16.2. Latency SLO có bao gồm request lỗi không?

Một phản hồi 503 có thể trả rất nhanh. Nếu SLO latency tính cả status 503, nó được đếm như “đúng hạn” dù availability thất bại. Cần chọn rõ:

- Latency của mọi responses hay chỉ HTTP 2xx?
- Những request timeout trước app có nằm trong SLI không?
- Scope là toàn dịch vụ hay chỉ các route nghiệp vụ?

Nếu chỉ tính thành công, thêm cùng matcher `status="200"` vào cả bucket và count; so với nhóm requests tương ứng phía client, không so với toàn k6.

## 17. Đối chiếu custom business Counter để tìm nơi mất request

Controller đã dùng `lab.business.operations` và tags `result=accepted/rejected`. Tên Prometheus thường có dạng:

```text
lab_business_operations_total{result="accepted",...} ...
lab_business_operations_total{result="rejected",...} ...
```

Nhưng phải xác nhận đúng metric name ở runtime.

Truy vấn:

```promql
sum by (result) (
  rate(lab_business_operations_total{
    job="spring-lab"
  }[2m])
)
```

Nếu mọi request tới đúng handler:

- `accepted` từ `/ok` + `/slow`, dự kiến khoảng 95% requests.
- `rejected` từ `/fail`, dự kiến khoảng 5%.
- Tổng business counter gần count HTTP của ba routes, nếu không có request fail trước handler.

Khi custom counter không bằng HTTP Timer, hãy xem semantics:

- Auth/filter có thể trả 401/403 trước handler.
- Request 404 có thể không vào Controller.
- Một request có thể trigger nhiều operations nghiệp vụ.
- Request trả response trước khi job bất đồng bộ commit xong.
- Retry có thể tạo nhiều requests nhưng chỉ một business operation hợp lệ.
- Client disconnect giữa chừng có thể ảnh hưởng trạng thái completion.

Do đó, **không đặt quy tắc mọi HTTP request phải bằng một business operation** trong hệ thống thật. Chỉ dùng so sánh này khi định nghĩa việc đếm tương thích.

## 18. Bảng minh họa kết quả có thể quan sát

Giả sử một lần test ghi (số liệu **giả định để minh họa**, không phải kết quả đã chạy trong repository):

| Chỉ số | k6 | Prometheus/ứng dụng | Cách đọc |
| --- | ---: | ---: | --- |
| Lịch tải | 4.800 iterations | Không có metric tương đương | Giá trị mục tiêu |
| HTTP requests thực hiện | 4.785 | ~4.780–4.790 observations | So đúng route/replica/cửa sổ; `increase` có nội suy |
| Dropped iterations | 15 | Không có server sample tương ứng | Những requests chưa được phát đi |
| RPS steady state | ~20/s | ~19,8–20/s | Trung bình 2 phút giữa test |
| Client failure / server 5xx | ~5% | ~5% | Chỉ gần nhau khi failures chủ yếu là HTTP 503 app |
| Mean latency | 65ms | 60ms | Biên đo client/server khác nhau |
| p95 latency | 225ms | 250ms | Histogram nội suy theo buckets |
| Scrape health | Không áp dụng | `up=1` | Chỉ báo endpoint metrics được scrape |

Số `4.785` có thể phù hợp với 4.800 iterations theo lịch trừ 15 dropped iterations nếu kịch bản thực hiện một request mỗi iteration và không có lỗi khác; trong thực tế phải dùng `http_reqs` và các metric hiện có, không suy số một cách máy móc.

**Không “tuning window cho khớp”**: nếu `increase[4m]` thấp hơn, kiểm tra sample time, scrape boundary, route, replica và counter reset. Mở rộng cửa sổ tùy tiện có thể đưa warm-up/traffic nền vào kết quả.

## 19. Quy trình chẩn đoán sai lệch theo từng lớp

| Dấu hiệu | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| `up=1` nhưng query HTTP count rỗng | Instrumentation chưa được kích hoạt, metric bị drop, sai tên | `/actuator/metrics` và `/actuator/prometheus` |
| k6 20 RPS, app chỉ khoảng 10 RPS | Prometheus chỉ scrape một replica; k6 qua LB | Targets, `instance`, traffic distribution |
| k6 requests thấp hơn lịch | `dropped_iterations`, thiếu VUs, SUT quá chậm | k6 executor/VU resource |
| Server count lớn hơn k6 | Request ngoài k6, baseline chưa sạch, window quá rộng | Tách route và nguồn traffic |
| k6 count lớn hơn server | Network/connect error, proxy trả response trước app | k6 error codes, proxy logs |
| `increase` trả số không nguyên | Extrapolation tại ranh giới range | Hiểu ngữ nghĩa `increase` |
| RPS còn cao sau khi k6 dừng | Rate window vẫn chứa thời gian tải | Kiểm tra time range và `[2m]` |
| p95 query rỗng | Histogram buckets chưa được xuất | Kiểm tra `_bucket` và `le` |
| p95 k6 khác server nhiều | Biên đo khác, proxy/network, bucket rộng | Phân nhóm cùng route/status/window |
| HTTP 5xx thấp hơn `http_req_failed` | Lỗi connect/proxy/4xx từ phía client | Phân biệt failure definitions |
| Counter tụt sau deployment | Application restart reset counter | Rate từng series, uptime/restarts |
| Query sai sau đổi version | Meter naming/tags/format thay đổi | So exposition trước/sau |
| TSDB tải tăng mạnh khi bật histogram | Nhiều buckets × tags × instances | Đo series count, giới hạn buckets/tags |
| Load test lần hai nhanh hơn lần đầu | JVM JIT, caches, connection pools đã warm-up | Cố định warm-up và điều kiện lặp lại |

### 19.1. Kiểm tra performance của máy k6

Không kết luận ứng dụng đạt giới hạn chỉ vì tải không tăng. Máy k6 cũng có thể hết CPU/network hoặc thiếu VUs. Với `constant-arrival-rate`, `dropped_iterations` tăng có thể do load generator không còn VU để khởi chạy iteration đúng lịch hoặc do ứng dụng phản hồi quá lâu làm VUs bị giữ.

Khi so mô hình:

- `constant-vus`: throughput phụ thuộc số VUs và độ dài mỗi iteration.
- `constant-arrival-rate`: tải được lên lịch theo arrival rate; cần đủ VU và theo dõi dropped iterations.

Không so hai mô hình mà quên cách chúng tạo ra traffic.

## 20. Gợi ý dashboard Grafana và recording rules

Một dashboard cho load test nên có:

| Panel | Truy vấn hoặc tín hiệu | Đơn vị |
| --- | --- | --- |
| Scrape health | `up{job="spring-lab"}` | 0/1 |
| HTTP throughput | `sum(rate(http_server_requests_seconds_count{job="spring-lab",uri=~"/api/lab/(ok&#124;slow&#124;fail)"}[2m]))` | requests/s |
| Throughput theo route | `sum by(uri)(rate(http_server_requests_seconds_count{job="spring-lab"}[2m]))` | requests/s |
| Tỷ lệ 5xx | Biểu thức numerator 5xx / denominator all ở phần 13 | Percent 0–1 |
| Mean latency | `rate(_sum)/rate(_count)` của đúng metric family | seconds |
| p95 latency | `histogram_quantile` từ classic `_bucket` | seconds |
| Tỷ lệ đạt 300ms | Bucket `le="0.3"` / count | Percent 0–1 |
| JVM CPU/GC/memory | JVM metrics thực xuất | Theo metric |
| Scrape duration | `scrape_duration_seconds` | seconds |

Trong bảng có những nhãn metric được rút ngắn để mô tả ý tưởng; sao chép các query **đầy đủ** trong các mục trước khi triển khai.

### 20.1. Thời gian panel phải khớp test

- Ghi thời điểm bắt đầu/kết thúc k6 như annotation.
- So steady state tại khoảng giữa test, tránh warm-up và recovery nếu không nghiên cứu chúng.
- Panel step không phải scrape interval; downsampling có thể che dao động.
- Biến `job`, `instance`, `namespace` hoặc `service` không được bỏ sót replicas.
- Chọn unit Percent đúng thang và duration đúng giây/mili giây.

### 20.2. Recording rule dùng sau khi truy vấn đã được xác minh

```yaml
groups:
  - name: spring-lab-recordings
    interval: 30s
    rules:
      - record: job:lab_http_requests:rate2m
        expr: |
          sum by (job) (
            rate(http_server_requests_seconds_count{
              job="spring-lab",
              uri=~"/api/lab/(ok|slow|fail)"
            }[2m])
          )

      - record: job:lab_http_5xx:ratio2m
        expr: |
          sum by (job) (
            rate(http_server_requests_seconds_count{
              job="spring-lab",
              uri=~"/api/lab/(ok|slow|fail)",
              status=~"5.."
            }[2m])
          )
          /
          sum by (job) (
            rate(http_server_requests_seconds_count{
              job="spring-lab",
              uri=~"/api/lab/(ok|slow|fail)"
            }[2m])
          )
```

Rule group đánh giá mỗi 30s nhưng **không tăng tần suất scrape**. Recording rules sinh series mới, cần cân nhắc chi phí. Trong production, bổ sung lưu lượng tối thiểu, xử lý mẫu số bằng 0/no-data và kiểm thử rule trước khi đưa vào cảnh báo.

## 21. Bài thực hành nâng cao: tăng tải và quan sát bão hòa

Sau lần test 20 RPS, có thể thử từng giai đoạn trên môi trường riêng:

| Giai đoạn | Arrival rate | Thời lượng | Mục tiêu kiểm chứng |
| --- | ---: | --- | --- |
| Warm-up | 5/s | 1m | Ổn định JVM/JIT/cache |
| Baseline | 20/s | 4m | Đối chiếu client/server count/RPS |
| Medium | 40/s | 4m | Quan sát latency/CPU tăng |
| High, khi an toàn | 80/s | Ngắn, có giới hạn | Xác định dấu hiệu saturation |
| Recovery | 0/s | 2m | Rate/lỗi/truy vấn trở về baseline |

Không áp dụng các mức cao lên production nếu không được phê duyệt. Không chạy đồng thời các lần test trừ khi thiết kế cần vậy; hãy ghi lại timestamp và điều kiện mỗi lần.

Giả thuyết ví dụ: tăng từ 20 lên 40 RPS mà còn tài nguyên thì HTTP server request rate tăng tương ứng, p95 không tăng vượt SLO. Nếu request rate không tăng nhưng latency và k6 dropped iterations tăng, điều tra thread pool, DB pool, downstream RPC, CPU/GC và load generator.

Một phép test tốt có giả thuyết rõ, dữ liệu đủ để bác bỏ/chấp nhận giả thuyết và đủ ngữ cảnh để tái lập.

## 22. Checklist đối chiếu và nghiệm thu bài thực hành

- [ ] K6 và Prometheus trỏ tới cùng build, môi trường và toàn bộ instance(s) được test.
- [ ] Đã xác nhận `/actuator/prometheus` có HTTP Timer và labels đúng, histogram bucket có thật nếu cần p95.
- [ ] `up=1` ổn định, không có scrape timeout hoặc metric relabeling làm mất series cần đo.
- [ ] Đã kiểm tra metric name thực, không suy từ tên `http.server.requests` trong Actuator JSON.
- [ ] Đã loại traffic nền hoặc có baseline trước/sau.
- [ ] Đã ghi start/end của k6, request mix và dropped iterations.
- [ ] Đã đối chiếu `http_reqs` thực tế, không dựa duy nhất vào rate × duration.
- [ ] Đã dùng `rate()` trước aggregate và hiểu `increase()` có nội suy.
- [ ] Đã tách failure rate phía k6 khỏi HTTP 5xx rate phía server.
- [ ] Đã xác định ranh giới latency và đơn vị seconds/milliseconds.
- [ ] Đã kiểm tra các `le` để lý giải sai số percentile/histogram.
- [ ] Đã quan sát counter reset/restart và đủ các replica khi cần.
- [ ] Không có tag chứa request/user/order ID hoặc URL chưa chuẩn hóa.
- [ ] Cổng Actuator và quyền truy cập đã được bảo vệ.
- [ ] Đã lưu PromQL, kết quả k6, cấu hình và hạn chế đo lường để tái lập.

## 23. Câu hỏi tự đánh giá

**Câu 1.** K6 lên lịch 4.800 iterations nhưng báo 30 dropped iterations. Có thể mặc định Spring Boot xử lý đúng 4.770 requests không?

*Trả lời:* Không. Cần xem `http_reqs` và lỗi kết nối; dropped iterations chưa từng gửi request, nhưng các requests thực hiện cũng có thể không đến ứng dụng.

**Câu 2.** Vì sao `increase(counter[4m])` có thể là `4750.2` thay vì số nguyên?

*Trả lời:* Vì Prometheus nội suy đến ranh giới cửa sổ, xử lý reset và không lưu từng request như event log.

**Câu 3.** `up=1` nhưng không có `http_server_requests_seconds_count`. Là lỗi Prometheus server?

*Trả lời:* Chưa chắc. `up` chỉ xác nhận scrape thành công. Kiểm tra Micrometer observation, exposure, metric name, query matcher và metric relabeling.

**Câu 4.** Client báo 7% request failed nhưng server chỉ có 5% 5xx. Cần điều tra gì?

*Trả lời:* 4xx, client connection/timeout, proxy errors, expected-response policy, request không đến app và sự khác nhau về tập mẫu/thời gian.

**Câu 5.** Có thể lấy trung bình p95 từ từng route để suy p95 chung?

*Trả lời:* Không. Cần tổng hợp histogram buckets của đúng tập observations, giữ `le`, sau đó tính `histogram_quantile`.

**Câu 6.** Muốn biết 95% requests dưới 300ms, sao cần bucket `le="0.3"`?

*Trả lời:* Bucket đó cho phép đo trực tiếp số observations ≤300ms chia cho tổng; nếu không có bucket đúng ngưỡng, không thể dùng phép chia bucket cụ thể ấy.

**Câu 7.** Vì sao một HTTP request có thể không tạo đúng một business counter increment?

*Trả lời:* Có thể lỗi trước handler, retry, nhiều operations trong một request, async processing hoặc lỗi trước điểm đếm. HTTP và business có ngữ nghĩa khác.

**Câu 8.** K6 báo 20 RPS mục tiêu nhưng server đạt 10 RPS. Bước đầu tiên nên làm gì?

*Trả lời:* Kiểm tra k6 `dropped_iterations`, số request thực sự, host/network/proxy và các target/instance được Prometheus scrape trước khi thay đổi cấu hình metric.

**Câu 9.** Vì sao tag `request_id` không phù hợp để đối soát request count?

*Trả lời:* Mỗi request tạo labelset mới, gây cardinality và chi phí exporter/TSDB lớn; dùng logs/traces để truy vết chi tiết.

**Câu 10.** Đặt Grafana refresh 1s có làm Prometheus scrape mỗi giây không?

*Trả lời:* Không. Grafana refresh và query step tách biệt với `scrape_interval`; không tự tạo mẫu mới trong ứng dụng.

## 24. Tổng kết

- Kết quả load test và Prometheus chỉ so sánh được khi đồng nhất **lưu lượng, scope, timestamp, đơn vị và định nghĩa phép đo**.
- k6 đo ở client; Micrometer và Spring Boot Actuator đo ở JVM; Prometheus scrape snapshots để tính PromQL. Không mặc định mọi request client đều vào HTTP server metrics.
- `http_reqs` khác arrival rate dự kiến, `dropped_iterations` khác HTTP errors, `up` khác sức khỏe nghiệp vụ.
- `rate()` là request/s, `increase()` là tăng trưởng ước tính; cả hai xử lý reset và nội suy. Tính rate trên từng counter **trước khi tổng hợp**.
- HTTP error rate theo `status=~"5.."` không phải bản sao tuyệt đối của `http_req_failed`.
- Mean server latency lấy `rate(_sum)/rate(_count)`. P95 cần histogram phù hợp; classic histogram tính qua bucket và `histogram_quantile`, có sai số nội suy.
- Có bucket đúng ngưỡng SLO giúp kiểm tra tỷ lệ request dưới ngưỡng một cách trực tiếp.
- Không coi một kết quả k6 duy nhất là baseline production; cần warm-up, lặp lại, kiểm soát load generator và lưu ngữ cảnh.
- Đưa thông tin request cụ thể vào logs/traces, không thêm user/request/order ID hoặc URL thô làm nhãn metrics.

### Tài liệu tham khảo chính thức

- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Actuator metrics, Prometheus endpoint, HTTP server observations.
- [Spring Boot — Application properties](https://docs.spring.io/spring-boot/appendix/application-properties/): histogram và SLO distribution settings.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): count/sum/totalTime và hành vi Timer.
- [Micrometer — Histograms and percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): histogram, percentiles và khả năng tổng hợp.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, increase, histogram_quantile và extrapolation.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): range vector, instant query, lookback.
- [k6 — Built-in metrics](https://grafana.com/docs/k6/latest/using-k6/metrics/reference/): http_reqs, http_req_failed, http_req_duration.
- [k6 — Constant arrival rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/): arrival scheduling và giới hạn VU.
- [k6 — Dropped iterations](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/dropped-iterations/): iterations không thể thực hiện và ý nghĩa khi phân tích kết quả.
