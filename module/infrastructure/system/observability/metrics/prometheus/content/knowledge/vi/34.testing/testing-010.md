# Kiểm thử tích hợp từ ứng dụng đến truy vấn, dashboard và Alertmanager

## 1. Tại sao exporter trả HTTP 200 vẫn chưa chứng minh giám sát hoạt động?

Một dịch vụ thanh toán `checkout` xuất metric ở `/actuator/prometheus`, nhưng Grafana hiển thị *No data*. Một alert test có thể không firing; đôi khi Prometheus đã báo Firing, nhưng webhook không nhận thông báo. Kết luận “metrics đã xuất hiện nên monitoring tốt” bỏ qua những tầng quan trọng:

- Ứng dụng xuất metric sai tên, loại, đơn vị, nhãn, hoặc chưa tạo series khi không có traffic.
- Service/Pod/EndpointSlice và ServiceMonitor bị sai selector, namespace hoặc tên cổng.
- Prometheus chưa chọn monitor, target bị relabel drop hoặc scrape lỗi.
- Metric có trong TSDB nhưng PromQL sai labels, range window hoặc cộng nhầm replicas.
- Recording/alerting rules chưa load, expression không trả series hoặc còn Pending.
- Grafana trỏ sai data source, dashboard variables/filter và time range làm panel rỗng.
- Alertmanager đã nhận alert nhưng route, grouping, silence/inhibition hoặc webhook bị lỗi.
- Bài test kiểm tra liveness/HTTP 200 nhưng không xác nhận **giá trị, labels, thời điểm, trạng thái và notification**.

Bài này thuộc chương **Kiểm thử** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Nó kết nối toàn bộ kiến thức time series, scrape/discovery/relabeling, PromQL, thiết kế nhãn, recording/alerting rules, TSDB, Grafana và vận hành hiệu năng/cardinality. Chủ đề trực tiếp là **kiểm thử tích hợp từ ứng dụng đến truy vấn, dashboard và Alertmanager**.

### Mục tiêu học tập

1. Lập hợp đồng test cho một metric và đường cảnh báo end-to-end.
2. Dựng môi trường thử nghiệm cô lập, không gửi cảnh báo production.
3. Xác nhận instrumentation Spring Boot/Micrometer và HTTP metrics endpoint.
4. Kiểm tra Service/ServiceMonitor/Endpoints, Prometheus Targets và TSDB.
5. Test PromQL instant/range, counter/rate, nhãn, staleness và kết quả số.
6. Phân biệt `promtool check rules`, `promtool test rules` và integration test thực.
7. Kiểm tra Grafana datasource, panel expressions, variables, time range và rendering.
8. Điều khiển trạng thái alert `inactive → pending → firing → resolved` trong lab.
9. Kiểm chứng Alertmanager routing, grouping, dedup, silences và webhook.
10. Xây CI gates, synthetic probes, failure-injection, runbook, rollback và checklist.
11. Đo freshness/correctness/delivery chứ không chỉ HTTP availability.
12. Giữ bí mật, nhãn cardinality thấp và hạn chế ảnh hưởng môi trường chạy thật.

## 2. Đường đi của tín hiệu kiểm thử và điểm quan sát

~~~mermaid
flowchart LR
    T["Traffic driver<br/>request có kiểm soát"] --> APP["Checkout application<br/>Micrometer Counter"]
    APP --> EXP["/actuator/prometheus<br/>exposition text"]
    EXP --> K8S["Kubernetes Service<br/>EndpointSlice"]
    K8S --> MON["ServiceMonitor<br/>scrape/relabel"]
    MON --> P["Prometheus TSDB"]
    P --> API["PromQL API<br/>instant/range"]
    API --> G["Grafana datasource<br/>dashboard"]
    P --> R["Recording / alerting rules"]
    R --> AM["Alertmanager<br/>routing/grouping"]
    AM --> WEB["Webhook test<br/>payload assertion"]
    M["Independent monitor"] -. "self-metrics" .-> P
~~~

**Mỗi cạnh là một hợp đồng.** Test exporter chỉ chứng minh exporter. Test PromQL chỉ chứng minh query tới backend đúng. Test Alertmanager API bằng cách tự POST một alert **bỏ qua Prometheus rule evaluation**, nên không thể thay thế bài test từ app đến notification.

### 2.1. Ma trận các tầng

| Tầng | Kiểm tra thành công | Chưa chứng minh |
| --- | --- | --- |
| Instrumentation | Counter/Histogram tăng đúng với input | Prometheus đã scrape |
| HTTP exporter | Metrics endpoint trả hợp lệ, không lộ PII | Monitor đã chọn target |
| Discovery | ServiceMonitor chọn Service/Endpoint đúng | Scrape thành công |
| Scrape/TSDB | Target UP, series có sample mới | Dashboard đúng datasource |
| PromQL | Nhãn và phép tính theo contract | Alertmanager đã nhận |
| Rules | Rule load, state Pending/Firing đúng | Notification được gửi |
| Grafana | Datasource + panel có data và units đúng | UI đầy đủ ở mọi time range |
| Alertmanager | Alert đúng route/receiver và webhook 2xx | Từng alert gửi một POST riêng |
| End-to-end | Tín hiệu lab phát tại app được query và notify | Có thể thay thế load/failover tests |

### 2.2. Available, correct, fresh, delivered

- **Available:** endpoint/giao diện mở được.
- **Correct:** series và giá trị đúng nhãn, đúng đơn vị, đúng dữ liệu nguồn.
- **Fresh:** thời điểm sample đủ gần hiện tại theo SLO.
- **Delivered:** webhook/receiver thực sự ghi nhận payload với các labels/annotations mong đợi.

`vector(1)` chạy thành công không đọc metric của ứng dụng. Grafana datasource health OK không có nghĩa dashboard có dữ liệu. Alert Firing trong Prometheus cũng chưa có nghĩa Alertmanager đã notify.

### 2.3. Phân biệt trạng thái, không tự zero-fill

| Triệu chứng | Ý nghĩa có thể |
| --- | --- |
| `up=1` | Active target scrape thành công |
| `up=0` | Active target scrape lỗi |
| Không có `up` series | Target chưa discovery, bị drop hoặc series đã stale |
| Business metric vắng | Chưa instrument, không traffic, bị metric relabel drop hoặc query sai |
| Rule inactive | Điều kiện không trả instant-vector element |
| Rule pending | Điều kiện còn đúng nhưng chưa đạt `for` |
| Rule firing | Prometheus coi condition đã đủ thời gian |
| Alertmanager active | Đã nhận alert, chưa chắc đã notify |
| Webhook nhận POST | Có notification, phải kiểm tra payload/grouping/status |

## 3. Hợp đồng test, scope và an toàn

### 3.1. Ví dụ test contract

~~~text
Environment:             integration isolated
App namespace:           e2e-observability
Prometheus namespace:    monitoring-e2e
App service:             checkout-e2e
Exporter path:           /actuator/prometheus
Scrape interval:         15s
Evaluation interval:     30s
Data source UID:         prometheus-e2e
Dashboard UID:           checkout-e2e
Alert environment:       integration
Webhook receiver:       webhook-e2e
Traffic:                 30 success + 10 expected error
Metric:                  demo_checkout_requests_total
Expected query:          number of errors / total, by service
Expected alert:          firing after condition continuously true through for
Expected webhook:        firing notification and, if configured, resolved
~~~

Các tên và ngưỡng là **minh họa**, không phải API/Prometheus defaults. Timeout E2E phải xét scrape interval, rule evaluation interval, khoảng `for`, Alertmanager `group_wait` và độ trễ network. **Không hard-code `sleep 5` rồi xem như hệ thống đã đồng bộ.**

### 3.2. Cô lập dữ liệu và cardinality

Dùng nhãn hữu hạn: `service="checkout"`, `environment="integration"`, `outcome="success|error"`. Không dùng UUID mỗi request, order ID, email, token, trace ID làm metric label. Correlation ID của run nằm ở CI artifacts hoặc test webhook logs, không tạo series mới vô hạn. Trong môi trường cô lập vẫn đặt sample/cardinality budget và cleanup.

### 3.3. Chống gửi page thật

- Dùng namespace lab/staging và receiver lab, không sửa Alertmanager route production.
- Route chỉ alert có label `environment="integration"` tới test webhook.
- Không dừng service production để thử `up=0`.
- Giới hạn fault injection, có owner/rollback, không chạy xóa toàn cluster.
- Cấu hình network/TLS và secrets theo chính sách, không mở lifecycle/admin endpoint công cộng.
- Không gửi raw Secret, Authorization headers, dữ liệu khách hàng vào logs/artifacts.
- Sau lab xác minh receiver test không chuyển tiếp PagerDuty/email/Slack production.

### 3.4. Artifact cho CI run (sơ đồ, không tạo files ngoài bài này)

~~~text
run-summary.json                 run ID, timing, result
exporter-contract.json            tên/nhãn/giá trị metric đã redact
prometheus-targets.json           active/dropped target metadata
promql-assertions.json            expression, time, expected và actual
rules-unit-test.txt               promtool output
prometheus-alert-state.json       pending/firing/resolved evidence
grafana-panels.json               query frames + datasource UID
alertmanager-route.json           receiver/status không chứa secrets
webhook-received.json             headers/payload được redact
cleanup-checklist.txt             namespace/fixtures đã phục hồi
~~~

Artifacts cần quyền truy cập và retention rõ ràng. Không đưa nguyên generated Prometheus Secret, Grafana token, webhook authentication hoặc private key vào artifacts.

## 4. Ứng dụng Spring Boot: tạo metric kiểm chứng được

### 4.1. Phụ thuộc cho Micrometer Prometheus

Ví dụ fragment `pom.xml` với versions do Spring Boot BOM quản lý:

~~~xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
  <groupId>io.micrometer</groupId>
  <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
~~~

Ứng dụng Spring Boot 3.x với Actuator và registry phù hợp thường xuất `/actuator/prometheus` nếu endpoint được expose. Ví dụ cấu hình cho lab:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  metrics:
    tags:
      service: checkout
      environment: integration
~~~

Đường dẫn, management port và security filter có thể được custom. Không expose mọi Actuator endpoint công cộng chỉ để chạy test.

### 4.2. Counter với nhãn cardinality thấp

Java/Micrometer minh họa:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class CheckoutMetrics {
  private final Counter succeeded;
  private final Counter failed;

  public CheckoutMetrics(MeterRegistry registry) {
    succeeded = Counter.builder("demo_checkout_requests")
        .description("Checkout requests processed")
        .tag("outcome", "success")
        .register(registry);

    failed = Counter.builder("demo_checkout_requests")
        .description("Checkout requests processed")
        .tag("outcome", "error")
        .register(registry);
  }

  public void onSuccess() { succeeded.increment(); }
  public void onExpectedError() { failed.increment(); }
}
~~~

Với Prometheus naming conventions, tên xuất thường là `demo_checkout_requests_total`; xác minh trực tiếp vì registry/version có thể thay đổi tên/định dạng. Code trên chỉ tạo meters; service thật phải gọi hai methods tại điểm xử lý thích hợp.

Chỉ dùng các giá trị `outcome` hữu hạn. Không đưa `order_id`/`trace_id`/UUID hay thông báo lỗi chi tiết vào labels; dùng logs/traces riêng.

### 4.3. Tạo traffic có thể kiểm soát

Một test runner có thể gửi một số requests success/error tới route lab hoặc trigger các code paths được cấp quyền. Với Counter đã tồn tại trước test, đo delta:

~~~text
before_success = 120
before_error   = 15
send 30 success events and 10 expected error events
after_success  = 150
after_error    = 25
delta_success  = 30
delta_error    = 10
~~~

Không assert giá trị tuyệt đối `after_success=30` nếu process đã phục vụ traffic trước khi test. Nếu có background workload, dùng ứng dụng/namespace lab riêng hoặc đặt tolerance có cơ sở. Tránh reset Counter trong runtime sống: Counter reset khi process restart và PromQL `rate()/increase()` xử lý chuyện đó, nhưng test delta thủ công phải nhận diện reset.

### 4.4. Kiểm tra exporter HTTP trước Prometheus

~~~bash
curl --fail --silent --show-error \
  'http://checkout-e2e:8080/actuator/prometheus' \
  | grep '^demo_checkout_requests'
~~~

Trong môi trường có TLS/auth, dùng CA và credentials theo cơ chế an toàn; không paste token vào command line hoặc log. Kiểm tra:

1. HTTP 200 và content type tương ứng Prometheus text/OpenMetrics.
2. Tên metric/TYPE HELP đúng.
3. Labels `service`, `environment`, `outcome` xuất đúng như hợp đồng.
4. Mẫu tăng sau khi runner gửi events, không âm hoặc NaN vô cớ.
5. Tên và loại metric thống nhất giữa những replicas của ứng dụng.
6. Không lộ PII, bearer token hoặc nội dung exception vào labels.
7. Không tạo series vô hạn sau traffic lặp lại.

Một số meters chỉ xuất khi đã được tạo/đo lần đầu. Nếu metrics vắng, kiểm tra instrumentation/Actuator config **trước khi** sửa scrape/ServiceMonitor.

### 4.5. Test histogram latency có thể mở rộng

Nếu dùng Micrometer `Timer`, muốn query classic histogram quantile cần thiết lập histogram/SLO buckets tại registry. Ví dụ PromQL khi metric thực có `_bucket`:

~~~promql
histogram_quantile(
  0.95,
  sum by(le,service) (
    rate(demo_checkout_latency_seconds_bucket[5m])
  )
)
~~~

Tên `demo_checkout_latency_seconds_bucket` là ví dụ, **không được giả định exporter đã xuất đúng metric này**. Kiểm tra thực tế Histogram flavor, labels, units và buckets; không lấy Summary quantiles rồi aggregate sai qua replicas. Với native histograms, PromQL và data model khác classic buckets. Không đưa p95 của một traffic burst nhỏ vào CI làm giá trị tuyệt đối ổn định.

## 5. Kubernetes: discovery phải được test, không chỉ tồn tại CRD

### 5.1. Service và ServiceMonitor mẫu cho lab

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-e2e
  namespace: e2e-observability
  labels:
    app: checkout-e2e
spec:
  selector:
    app: checkout-e2e
  ports:
    - name: metrics
      port: 8080
      targetPort: http-metrics
---
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout-e2e
  namespace: e2e-observability
  labels:
    monitoring: e2e
spec:
  namespaceSelector:
    matchNames: [e2e-observability]
  selector:
    matchLabels:
      app: checkout-e2e
  endpoints:
    - port: metrics
      path: /actuator/prometheus
      interval: 15s
      scrapeTimeout: 10s
~~~

Giả định Pod có label `app=checkout-e2e` và container port tên `http-metrics`. Lưu ý:

- `ServiceMonitor.metadata.labels.monitoring=e2e` để Prometheus CR chọn monitor.
- `Prometheus.spec.serviceMonitorNamespaceSelector` phải bao gồm namespace chứa CR.
- `ServiceMonitor.spec.selector` chọn **Service.metadata.labels**, không phải Pod labels.
- `Service.spec.selector` chọn Pod, từ đó tạo EndpointSlice.
- `endpoints.port=metrics` là tên **Service port**, không phải tên container port `http-metrics`.

Trong môi trường không có Operator, bạn có thể dùng static `scrape_configs` và vẫn test exporter/PromQL/alert; nhưng phải ghi rõ giai đoạn **Operator ServiceMonitor selection** không được kiểm thử.

### 5.2. Preflight chỉ đọc trên Kubernetes

~~~bash
kubectl get prometheus -A
kubectl -n e2e-observability get svc checkout-e2e -o yaml
kubectl -n e2e-observability get servicemonitor checkout-e2e -o yaml
kubectl -n e2e-observability get pods -l app=checkout-e2e -o wide
kubectl -n e2e-observability get endpointslices \
  -l kubernetes.io/service-name=checkout-e2e -o wide
~~~

Xác nhận Pods Ready, Service có đúng selector/port và EndpointSlice có ready addresses. Nếu ServiceMonitor tồn tại nhưng job chưa có, kiểm tra Prometheus CR selector/namespace/Operator reconcile; không mở selector toàn cluster để chữa một monitor lab.

### 5.3. Operator-generated config và live config là hai tầng

Với Prometheus CR `k8s-e2e` ở namespace `monitoring-e2e`, Operator thường sinh Secret `prometheus-k8s-e2e`, key `prometheus.yaml.gz`:

~~~bash
kubectl -n monitoring-e2e get secret prometheus-k8s-e2e \
  -o json \
  | jq -r '.data["prometheus.yaml.gz"]' \
  | base64 --decode \
  | gzip --decompress \
  | grep 'checkout-e2e'
~~~

Lệnh chỉ đọc nhưng generated config có thể chứa thông tin nhạy cảm. Không đưa toàn bộ output lên ticket. Có job trong Secret không chứng minh Prometheus Pod đã reload; dùng API live `/api/v1/status/config` của đúng Pod để đối chiếu.

### 5.4. Test Targets API

Tên Pod chỉ là ví dụ:

~~~bash
kubectl -n monitoring-e2e get pods -o wide
kubectl -n monitoring-e2e port-forward \
  pod/prometheus-k8s-e2e-0 9090:9090
~~~

Trong terminal thứ hai:

~~~bash
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=any' \
  | jq '.data.activeTargets[] |
        {labels,discoveredLabels,scrapeUrl,health,lastError}'
~~~

**Assert** đúng scrape URL, labels, `health="up"` và recent lastScrape. Nếu target không xuất hiện, xem Service Discovery và Dropped Targets, generated relabel rules, Service labels, named port và Prometheus ServiceAccount RBAC. Target bị drop không tự sinh `up=0`.

### 5.5. Chọn đúng labels cho `up` và app metrics

Ví dụ:

~~~promql
up{job="checkout-e2e"}
~~~

Tên `job` trong thực tế phụ thuộc jobLabel/Operator/generated config, phải đọc nhãn của Targets trước. Nhãn `service=checkout`/`environment=integration` nằm trong **app metric** không mặc nhiên có trên `up` (trừ khi target relabeling thêm). Test ứng dụng bằng:

~~~promql
demo_checkout_requests_total{
  service="checkout",
  environment="integration",
  outcome="success"
}
~~~

Nếu `up=1` mà metric ứng dụng không có, kiểm tra exporter output, tên metric và `metricRelabelings`. So `scrape_samples_scraped` với `scrape_samples_post_metric_relabeling` để khoanh vùng mất sample sau scrape.

## 6. Kiểm thử TSDB và PromQL bằng API thật

### 6.1. Instant query và status/data type

~~~bash
curl --get --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode \
  'query=demo_checkout_requests_total{service="checkout",outcome="error"}' \
  | jq '{status, resultType:.data.resultType, result:.data.result}'
~~~

Với một series instant-vector, response thường có `data.resultType="vector"` và mỗi phần tử có `metric` labels, `value` gồm Unix timestamp dạng số và sample value dạng **string**. Không so chuỗi `"10"` với numeric 10 như cùng một type nếu test automation dùng JSON parser.

HTTP 200 không có nghĩa vector chứa series: `status=success` với `result=[]` là query hợp lệ nhưng No data.

### 6.2. Range query với step/time window

~~~bash
curl --get --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode \
  'query=sum by(service) (rate(demo_checkout_requests_total{outcome="error"}[2m]))' \
  --data-urlencode 'start=2026-12-06T03:00:00Z' \
  --data-urlencode 'end=2026-12-06T03:10:00Z' \
  --data-urlencode 'step=15s' \
  | jq '{status, resultType:.data.resultType, result:.data.result}'
~~~

**Khoảng ngày giờ chỉ là ví dụ**, phải dùng mốc thời gian của lab run; không gọi với dữ liệu không còn retention. Range query trả matrix với `values`; step là độ phân giải evaluation, không tự làm exporter scrape dày hơn. Range selector `[2m]` cần đủ samples để tính rate; ngay sau start có thể chưa đủ điểm.

### 6.3. Kiểm thử Counter bằng increase/rate

~~~promql
sum by(service,outcome) (
  increase(demo_checkout_requests_total[5m])
)
~~~

~~~promql
sum by(service,outcome) (
  rate(demo_checkout_requests_total[2m])
)
~~~

- `increase()` và `rate()` cho Counter có khả năng xử lý reset khi ứng dụng restart.
- `increase()` có extrapolation theo cửa sổ và step; kết quả **không nhất thiết là số nguyên đúng bằng số requests vừa gửi**.
- Để assert chính xác request count, nên dùng test runner snapshots hoặc per-request application assertions; PromQL có thể kiểm tra **range/tolerance và direction**.
- Ít nhất hai samples trong cửa sổ để `rate()` có ý nghĩa; một lần scrape không đủ.
- Nếu có nhiều replicas, chọn tổng nhãn phù hợp; đừng cộng series trùng từ hai Prometheus HA query backends khi chưa dedup.

### 6.4. Error ratio tránh chia 0

~~~promql
(
  sum by(service) (
    rate(demo_checkout_requests_total{outcome="error"}[5m])
  )
  /
  clamp_min(
    sum by(service) (
      rate(demo_checkout_requests_total[5m])
    ),
    1e-9
  )
)
~~~

Điều kiện trên an toàn hơn phép chia cho zero khi có mẫu tổng nhưng rate=0. Tuy nhiên khi không có **error series** (vì chưa từng đăng ký), phép chia trả vector rỗng, không tự 0. Hãy đăng ký cả success/error counters từ đầu như ví dụ và kiểm tra dữ liệu. Nếu traffic bằng 0, ratio không nên tự hiểu là 0% lỗi mà phải có trạng thái “insufficient traffic” theo hợp đồng SLI.

### 6.5. Test label completeness, duplicates và cardinality

~~~promql
count by(service,outcome) (
  demo_checkout_requests_total
)
~~~

~~~promql
count(demo_checkout_requests_total)
~~~

Nếu application có 2 Pods, số series thường là 2 per outcome khi có nhãn `instance`/`pod` tách. Đặt expected counts theo topology thật, không hard-code một giá trị cho môi trường autoscaling.

Một series không có nhãn `service`/`outcome` hoặc một tên metric mới ngoài whitelist là lỗi contract. Với ứng dụng tạo nhãn high-cardinality, test phân biệt tăng traffic bình thường (giá trị tăng) với tăng số series (cardinality tăng). CI nên fail nếu xuất label nhạy cảm hoặc label set có tập giá trị không kiểm soát.

### 6.6. Freshness và absence

Với Counter mới được scrape định kỳ, kiểm tra timestamp của mẫu mới nhất:

~~~promql
time() -
  timestamp(demo_checkout_requests_total{
    service="checkout",
    outcome="success"
  })
~~~

Đây là **sample freshness theo Prometheus evaluation time**, không phải latency từ request ứng dụng tới dashboard (còn nhiều tầng). Trường hợp vector rỗng không được biến thành tuổi 0. Dùng expected inventory và:

~~~promql
absent_over_time(
  demo_checkout_requests_total{
    service="checkout",
    outcome="success"
  }[5m]
)
~~~

`absent_over_time` trả sample khi **không có series** trong cửa sổ, khác metric tồn tại với giá trị Counter không đổi. Scrape target biến mất khỏi discovery có thể làm `up==0` không firing; phải test cả No data case.

### 6.7. Kết quả API phải kiểm tra status và warnings

Một test automation cần đánh giá:

- HTTP status, Prometheus JSON `status=success/error`.
- `data.resultType` có đúng vector/matrix/scalar không.
- Có ít nhất số series mong đợi không; nhãn đúng không.
- Sample timestamp trong cửa sổ và value finite/expected range.
- `warnings`/`infos` của API (nếu có), nhất là query qua backend tổng hợp hoặc tính native histograms.
- Dữ liệu có đúng tenant/data source không; `vector(1)` không thay thế business metric query.
- Result duplicates/series label collision không gây đếm đôi.

Không so dữ liệu tại một thời điểm cố định nếu CI không biết lịch scrape/evaluation. Poll với deadline, lưu actual timestamps và giải thích tolerance.

## 7. Quy tắc recording và alerting: từ unit test đến runtime

### 7.1. Bộ rules mẫu để đo và cảnh báo

Trong lab, có thể dùng file rules được Prometheus server tải:

~~~yaml
groups:
  - name: checkout-integration.rules
    interval: 30s
    rules:
      - record: checkout:errors_per_second:rate2m
        expr: |
          sum by(service) (
            rate(demo_checkout_requests_total{
              environment="integration",
              outcome="error"
            }[2m])
          )

      - alert: CheckoutE2EScrapeDown
        expr: up{job="checkout-e2e"} == 0
        for: 2m
        labels:
          severity: warning
          team: qa
          environment: integration
          service: checkout
        annotations:
          summary: "Checkout target {{ $labels.instance }} unavailable"
          runbook_url: "https://example.invalid/runbook/checkout-e2e"

      - alert: CheckoutE2EErrorBurst
        expr: |
          sum by(service) (
            rate(demo_checkout_requests_total{
              environment="integration",
              outcome="error"
            }[2m])
          ) > 0.1
        for: 1m
        labels:
          severity: warning
          team: qa
          environment: integration
        annotations:
          summary: "Checkout error throughput exceeded lab threshold"
~~~

**Các nhãn và ngưỡng chỉ dùng trong lab.** Rule `CheckoutE2EErrorBurst` đo error throughput (errors/s), **không phải tỷ lệ phần trăm lỗi**. Muốn error ratio, chia error rate cho total rate và cần xử lý missing/no traffic theo contract. Việc cố ý làm target Down để test `CheckoutE2EScrapeDown` chỉ được phép ở lab/staging cô lập.

`job="checkout-e2e"` phải khớp **nhãn target thật**; nếu Operator sinh một job label khác, cập nhật rule/test theo nhãn thực. Alert labels không nên chứa giá trị biến thiên như `$value` vì sẽ đổi danh tính alert instance ở mỗi evaluation. Đặt giá trị trong annotations.

### 7.2. Static syntax check không phải integration test

~~~bash
promtool check rules checkout.rules.yml
promtool check config prometheus.yml
~~~

Hai lệnh kiểm tra định dạng/validity ở phạm vi tương ứng, **không tự chạy ứng dụng, scrape, truy vấn dashboard hay gửi webhook**. Nếu Operator nhận một Kubernetes CR `kind: PrometheusRule` thì không đưa nguyên wrapper `apiVersion/kind/metadata/spec.groups` vào `promtool check rules` như một Prometheus rule file; phải dùng rulefiles sinh ra hoặc trích `spec.groups` về định dạng top-level `groups:`.

Các lệnh dùng tên file minh họa; không tạo hoặc sửa file thật ngoài bài Markdown được giao trong workflow này.

### 7.3. Unit test quyết định: pending, firing, recovery

Tài liệu [Prometheus unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/) dùng `promtool test rules`. Ví dụ file riêng `alerts-test.yml` trong lab:

~~~yaml
rule_files:
  - checkout.rules.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'up{job="checkout-e2e",instance="checkout-e2e:8080"}'
        values: '1 0 0 0 0 1 1'
    alert_rule_test:
      - eval_time: 2m
        alertname: CheckoutE2EScrapeDown
        exp_alerts: []
      - eval_time: 3m
        alertname: CheckoutE2EScrapeDown
        exp_alerts:
          - exp_labels:
              job: checkout-e2e
              instance: checkout-e2e:8080
              severity: warning
              team: qa
              environment: integration
              service: checkout
            exp_annotations:
              summary: "Checkout target checkout-e2e:8080 unavailable"
              runbook_url: "https://example.invalid/runbook/checkout-e2e"
      - eval_time: 5m
        alertname: CheckoutE2EScrapeDown
        exp_alerts: []
    promql_expr_test:
      - expr: 'up{job="checkout-e2e"} == 0'
        eval_time: 3m
        exp_samples:
          - labels: 'up{job="checkout-e2e",instance="checkout-e2e:8080"}'
            value: 0
~~~

Ý nghĩa timeline giả định evaluation chạy mỗi phút:

| Thời điểm | `up` | Rule state | Lý do |
| --- | --- | --- | --- |
| 0m | 1 | Inactive | `up==0` không có element |
| 1m | 0 | Pending bắt đầu | Condition xuất hiện lần đầu |
| 2m | 0 | Pending | Chưa đủ 2 phút |
| 3m | 0 | Firing | Đã liên tục đúng 2 phút |
| 4m | 0 | Firing | Chưa phục hồi |
| 5m | 1 | Inactive/Resolved transition | Condition không còn |

**Chú ý PromQL:** `up == 0` trả sample **có giá trị 0** khi target down, nhưng element **tồn tại**, nên alert active. Không đổi thành `up == bool 0`: với healthy target, biểu thức bool vẫn trả element 0 và alerting rule có thể trở thành active sai.

Chạy trong lab:

~~~bash
promtool test rules alerts-test.yml
~~~

Nếu muốn unit test cho recording rule, thêm `promql_expr_test` với input Counter có đủ samples và expected labels/values phù hợp. Giá trị từ `rate()` cần tôn trọng sample interval và floating-point behavior; dùng `fuzzy_compare` theo nhu cầu, không tùy tiện tăng tolerance đến mức che logic sai.

### 7.4. Unit test không chứng minh Prometheus Operator/reload/alert delivery

Bài `promtool test rules` mô phỏng evaluations với input series, không tạo Pod, không scrape app, không query dashboard hoặc gửi alert đến Alertmanager. Do đó cả khi unit test PASS, integration pipeline vẫn cần:

- Prometheus/Operator **chọn và load** recording/alerting rules.
- Expression chạy trên **series thực** và nhãn đúng.
- State Pending/Firing đúng timeline.
- Prometheus đã cấu hình Alertmanager endpoints và kết nối được.
- Alertmanager route, grouping và receiver delivery đúng.
- Grafana query datasource đúng.

### 7.5. Rules API và self-metrics lúc chạy thật

~~~bash
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/rules' \
  | jq '.data.groups[] | {name, interval, rules}'

curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/alerts' \
  | jq '.data.alerts[] | {labels,annotations,state,activeAt}'
~~~

Mỗi endpoint dùng trên một Prometheus cụ thể. Với Operator, nếu `PrometheusRule` CR tồn tại mà Rules API không có, kiểm tra `ruleSelector/ruleNamespaceSelector`, generated rulefiles ConfigMaps, `rule_files` paths và config-reloader. Nếu Rules API đã có rule nhưng state Inactive, quay lại PromQL chứ không sửa discovery một cách mù quáng.

Self-metrics:

~~~promql
prometheus_config_last_reload_successful
~~~

~~~promql
increase(prometheus_rule_evaluation_failures_total[5m])
~~~

Cần kiểm tra label/version thực khi alerting. Reload success không có nghĩa expression đúng; evaluation failures tăng có thể do query timeout, parse/runtime issues hoặc thiếu data types thích hợp.

## 8. Tự động kiểm tra chuyển trạng thái alert trong lab

### 8.1. Hai kịch bản tạo điều kiện

**Kịch bản A — scrape failure:** trong một namespace **lab tách biệt**, cố ý chặn/dừng exporter demo đủ lâu để một target đang active trả `up=0`. Không xóa ServiceMonitor hoặc Service khỏi discovery vì khi target biến mất có thể **không còn series up**, khiến `up==0` không nhận ra sự cố.

**Kịch bản B — lỗi nghiệp vụ:** giữ scraper UP, tạo một chuỗi requests lỗi test với tốc độ > 0.1/s liên tục đủ thời gian để `CheckoutE2EErrorBurst` firing. Kịch bản này kiểm thử toàn tuyến instrumentation → scrape → PromQL → alert trong khi ứng dụng vẫn xuất metrics, thường phù hợp cho E2E lab hơn cách làm target down.

Cả hai kịch bản phải có **precondition**: đúng version rule, đúng labels, baseline no-error/healthy, Alertmanager test route còn hoạt động.

### 8.2. Timeline cần đo, không đoán

~~~mermaid
flowchart LR
    A["T0 traffic/error<br/>tạo condition"] --> B["T1 exporter<br/>metric xuất hiện"]
    B --> C["T2 Prometheus scrape<br/>series mới"]
    C --> D["T3 rule evaluation<br/>Pending"]
    D -->|"for liên tục"| E["T4 Firing"]
    E --> F["T5 Alertmanager nhận"]
    F -->|"group_wait + route"| G["T6 Webhook test nhận"]
    G --> H["T7 Recovery/resolved<br/>nếu send_resolved"]
~~~

Tổng thời gian tối thiểu chịu các yếu tố:

- Scrape interval và thời điểm metric được tạo trước/sau scrape.
- Rule expression window và rule group evaluation interval.
- `for` đo thời gian **condition liên tục tồn tại** qua evaluations.
- Alertmanager `group_wait`, `group_interval`, `repeat_interval`, grouping/inhibition/silence.
- Thời gian HTTP, retry, webhook xử lý, clock skew và network.
- Khi condition mất, Prometheus có thể resolve ở evaluation kế tiếp; Alertmanager notification “resolved” còn tùy thời gian xử lý/grouping/`send_resolved`.

**Không cộng máy móc “range [2m] + for 1m = chính xác 3 phút”**. Range selector dùng lịch sử samples, `for` dùng thời gian trạng thái; thời điểm expression bắt đầu trả vector phụ thuộc dữ liệu/traffic/evaluation.

### 8.3. Không dùng fixed sleep làm oracle

Ví dụ một test runner logic (pseudocode):

~~~text
deadline = now + e2e_budget
assert baseline target UP and alert not firing

generate test traffic with controlled outcome/error rate

poll with jitter until deadline:
    read Prometheus query expression
    record observation timestamp and sample count
    read Prometheus /api/v1/alerts
    if Pending observed: record transition
    if Firing observed: record transition, break

assert Firing within deadline; fail with diagnostic evidence otherwise

poll Alertmanager /api/v2/alerts and test webhook inbox
assert matching alert labels + status=firing
assert webhook payload contains required annotations and receiver identity

stop fault injection / restore successful traffic
poll until condition no longer holds and alert resolves
if send_resolved is enabled:
    assert resolved webhook event (allow documented grouping delay)
cleanup test resources and route
~~~

**Đường poll là non-destructive**. Không POST alert thẳng vào Alertmanager cho E2E từ app, vì như vậy bỏ qua Prometheus rule engine. POST alert trực tiếp có giá trị như **route-only integration test** trong một môi trường Alertmanager **cô lập**.

### 8.4. Kiểm thử Firing không đồng nghĩa notification nhận

Đọc Prometheus targets/rules/alerts, sau đó xác minh cấu hình giao tiếp Alertmanager:

~~~bash
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/alertmanagers' \
  | jq '.data'
~~~

Nếu target Alertmanager không active/reachable, Prometheus vẫn có thể Firing nhưng không gửi. Nếu Prometheus đã gửi, Alertmanager vẫn có thể **group, silence, inhibit hoặc lỗi receiver**. Phải xem Alertmanager API/UI và test webhook.

## 9. Alertmanager: route, grouping, dedup và webhook assertion

### 9.1. Một cấu hình Alertmanager chỉ cho hệ lab

~~~yaml
global:
  resolve_timeout: 5m

route:
  receiver: lab-fallback
  group_by: [alertname,environment,service]
  group_wait: 10s
  group_interval: 30s
  repeat_interval: 5m
  routes:
    - receiver: webhook-e2e
      matchers:
        - environment="integration"
        - team="qa"

receivers:
  - name: lab-fallback
    webhook_configs:
      - url: http://webhook-e2e:8081/unexpected
        send_resolved: true
  - name: webhook-e2e
    webhook_configs:
      - url: http://webhook-e2e:8081/alerts
        send_resolved: true
~~~

**Chỉ lab cô lập.** Route mặc định trỏ tới `/unexpected` để test bắt được alert sai nhãn thay vì âm thầm bỏ qua. Production config không được copy nguyên xi; receiver URL/TLS/auth, routing, grouping và privacy cần theo policy. Service `webhook-e2e` ở đây là ví dụ, phải tồn tại trong network namespace/Service Discovery của lab.

Kiểm tra trước khi load:

~~~bash
amtool check-config alertmanager.yml
~~~

Đây là syntax/config validation, **không bảo đảm webhook trả 2xx hoặc payload đúng**.

### 9.2. Alertmanager API và webhook có hai mức xác nhận

Từ một endpoint Alertmanager test đã được phép:

~~~bash
curl --fail --silent --show-error \
  'http://127.0.0.1:9093/api/v2/alerts' \
  | jq '.[] | {labels,annotations,status}'
~~~

Dữ liệu trong Alertmanager API có thể gồm active alerts nhưng chưa phản ánh notification delivery. Test webhook nên lưu:

~~~json
{
  "receiver": "webhook-e2e",
  "status": "firing",
  "groupLabels": {
    "alertname": "CheckoutE2EScrapeDown",
    "environment": "integration",
    "service": "checkout"
  },
  "alerts": [
    {
      "status": "firing",
      "labels": {
        "alertname": "CheckoutE2EScrapeDown",
        "environment": "integration",
        "service": "checkout",
        "team": "qa",
        "severity": "warning"
      }
    }
  ]
}
~~~

JSON chỉ là **fragment cấu trúc cần assert**, Alertmanager webhook payload thực còn nhiều fields như `commonLabels`, `commonAnnotations`, `externalURL`, `startsAt`, `endsAt`, `generatorURL`... Không assert payload đúng bằng JSON fragment này nếu sender bổ sung instance/job hoặc các trường khác. Chỉ lấy các trường đã định trong hợp đồng test.

### 9.3. Grouping, HA dedup và số lượng notifications

Alertmanager có thể gộp nhiều alert instances vào **một notification với mảng alerts**, và không gửi lại notification cho từng firing evaluation. Với nhiều Prometheus HA replicas, cùng labels có thể được dedup; khác labels có thể tạo alert instances khác. Do đó:

- Assert **ít nhất một matching notification** theo điều kiện và deadline, không “mỗi alert một HTTP POST”.
- Assert receiver/route/labels/annotations và trạng thái firing.
- Phân biệt notification đầu tiên (sau `group_wait`) và update cho cùng group (theo `group_interval`).
- `repeat_interval` kiểm soát notification lặp, không làm rule evaluation nhanh hơn.
- Nếu alert resolve **trước group_wait**, Alertmanager có thể không gửi notification firing.
- Khi HA Alertmanager bị network partition, có thể có duplicate notifications, vì vậy test không nên giả định exactly-once trên mọi fault modes.

### 9.4. Silences và inhibition

**Silence**: một matcher đang active có thể chặn notification dù Alertmanager nhận alert. **Inhibition**: một alert khác có thể suppress alerts cấp dưới theo policy. Test route cần có ca:

1. Cùng alert, không silence → webhook nhận firing.
2. Tạo silence riêng trong lab match đúng labels → alert vẫn active nhưng không notify.
3. Gỡ/hết silence → notification có thể tiếp tục theo group timers.
4. Có source alert gây inhibition → alert target bị inhibit theo cấu hình.
5. Không leak silences sang môi trường production hoặc để lại silence test sau cleanup.

Kiểm tra silences/inhibitions qua Alertmanager UI/API theo version, không suy chỉ từ tên receiver.

### 9.5. Resolved events và receiver readiness

Khi điều kiện biến mất, Prometheus ngừng xuất alert Firing, Alertmanager nhận resolved update/expiration theo cơ chế của nó. Với `webhook_configs.send_resolved: true`, receiver có thể nhận payload trạng thái resolved. Assertion cần chờ có deadline, không yêu cầu resolved HTTP POST xảy ra **ngay tại một evaluation**.

Receiver test cần trả 2xx nhanh và ghi mốc nhận/payload một cách bền vững trong lab; liveness 200 từ chính webhook endpoint không chứng minh nó đã nhận notification. Nếu receiver trả 500, Alertmanager có retry behavior riêng; kiểm tra notification failure metrics/logs, không biến retry thành duplicate business incident.

### 9.6. Route-only test (không thay thế app-to-AM)

Trong một **Alertmanager test riêng** có thể gửi POST `/api/v2/alerts` với alert giả để kiểm thử routing/receiver ngay mà không chờ scrape/`for`. Đường này **bỏ qua Prometheus**; báo cáo là `Alertmanager route integration PASS`, không được ghi `full E2E PASS`. Chỉ dùng một Alertmanager cô lập và payload/labels test, không đẩy dữ liệu giả vào Alertmanager production.

## 10. Kiểm thử Grafana: datasource khỏe chưa đủ, panel phải đúng

### 10.1. Grafana có một lớp truy vấn và một lớp trình bày

Một panel hiển thị số liệu đi qua:

~~~mermaid
flowchart LR
    B["Browser / Dashboard UID"] --> V["Variables, time range<br/>interval / min step"]
    V --> G["Grafana backend<br/>data source UID"]
    G --> P["Prometheus query API"]
    P --> F["Series frames<br/>labels + timestamps"]
    F --> X["Transformations / Overrides"]
    X --> UI["Panel / Legend / Units"]
~~~

Lỗi có thể xảy ra ở bất kỳ bước nào. Grafana mở được và datasource health endpoint trả OK **không chứng minh panel trả dữ liệu**. Query Inspector là điểm tách giữa **data frame** và **cách panel render**.

### 10.2. Datasource provisioning có UID ổn định

Ví dụ file provisioning trong môi trường lab Grafana:

~~~yaml
apiVersion: 1
datasources:
  - name: Prometheus E2E
    uid: prometheus-e2e
    type: prometheus
    access: proxy
    url: http://prometheus-operated.monitoring-e2e.svc:9090
    isDefault: false
    editable: false
~~~

Tên Kubernetes Service và DNS là ví dụ; xác minh Service thực sự tồn tại, Grafana Pod truy cập được, TLS/auth/tenant headers đúng. Việc `access: proxy` làm Grafana backend truy vấn datasource; browser trực tiếp curl được Prometheus **không** chứng minh Grafana backend cũng kết nối được.

Không đưa credentials plaintext vào Git provisioning. Dùng secret refs/secureJsonData theo policy, không log tokens hoặc print env trong CI.

### 10.3. Dashboard provisioning

~~~yaml
apiVersion: 1
providers:
  - name: checkout-e2e-provider
    orgId: 1
    folder: Integration Tests
    type: file
    disableDeletion: true
    allowUiUpdates: false
    updateIntervalSeconds: 30
    options:
      path: /var/lib/grafana/dashboards/e2e
~~~

Đây là provisioning provider cho **file dashboard JSON** nằm trong volume/path đã mount. Theo tài liệu Grafana, nếu `updateIntervalSeconds > 10`, Grafana poll file; với giá trị nhỏ hơn hoặc bằng 10 có thể dùng filesystem watch. Phải tính đến bản đồ volumes của Pod/GitOps và kiểm tra phiên bản dashboard thực đã được load, không kết luận vì file JSON vừa thay ở CI workstation.

### 10.4. Fragment dashboard JSON kiểu classic

~~~json
{
  "uid": "checkout-e2e",
  "title": "Checkout E2E",
  "panels": [
    {
      "id": 1,
      "title": "Checkout error throughput",
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus-e2e"
      },
      "targets": [
        {
          "refId": "A",
          "expr": "sum by(service) (rate(demo_checkout_requests_total{outcome=\"error\",environment=\"integration\"}[2m]))"
        }
      ],
      "fieldConfig": {
        "defaults": {
          "unit": "reqps"
        }
      },
      "gridPos": {
        "h": 8,
        "w": 12,
        "x": 0,
        "y": 0
      }
    }
  ]
}
~~~

Đây là **fragment minh họa các trường cần test**, không phải bảo đảm một dashboard import-ready trên mọi Grafana version. Dashboard schema/API thay đổi: Grafana 12+ hỗ trợ Dashboard API v1/v2; Grafana 13 bắt đầu deprecate các đường `/api` legacy nhưng chưa xóa ngay. Khi tự động hóa, xác nhận version/schema và endpoint phù hợp thay vì dùng một JSON format cho mọi bản.

### 10.5. Test datasource từ Grafana API

Nếu CI đã được cấp Grafana API credentials bảo mật qua file config curl trong lab:

~~~bash
curl --fail --silent --show-error \
  --config /run/secrets/grafana-test.curl \
  'http://grafana-e2e:3000/api/datasources/uid/prometheus-e2e' \
  | jq '{uid,name,type,url,access}'
~~~

Dấu hiệu cần assert: UID, type=prometheus và URL target đúng. Một số plugin hỗ trợ health endpoint:

~~~bash
curl --silent --show-error \
  --config /run/secrets/grafana-test.curl \
  'http://grafana-e2e:3000/api/datasources/uid/prometheus-e2e/health'
~~~

Health endpoint **không bắt buộc với mọi datasource plugin** và có thể bị RBAC từ chối; 404/unsupported không tự chứng minh datasource hỏng. Với Grafana 12/13+, các API mới nằm dưới `/apis/...`; sử dụng API reference và service-account permissions phù hợp bản chạy. File curl config phải được secret manager cung cấp, chứa token nếu cần, không xuất vào CI logs.

### 10.6. Test dashboard UID và panel content

Bên trong Grafana test UI:

1. Mở dashboard theo UID `checkout-e2e`.
2. Xác nhận chọn datasource UID `prometheus-e2e`.
3. Chọn time range bao gồm thời gian runner phát request, ví dụ last 15 minutes.
4. Đặt refresh interval đủ để xem samples mới.
5. Xem **Query Inspector**: request tới Prometheus có đúng expression, start/end/step không?
6. Kiểm tra response frames: có series `service="checkout"`, timestamps mới, finite values.
7. Kiểm tra transformations không ẩn series hoặc đổi sai đơn vị.
8. Legend, unit và threshold hiển thị đúng semantics (errors/s khác error percentage).
9. Sau rollback về healthy, panel thay đổi theo nguồn, không tiếp tục hiển thị stale sample như dữ liệu mới.
10. Test cả no-data case và accessibility (panel No data vs error vs zero).

Một screenshot pixel-perfect không thay thế query assertion: Grafana themes, font, device scaling và version có thể thay đổi bố cục. Nên test **datasource/query/frame/unit/semantic labels**, chỉ dùng screenshot regression ở những panel có mục tiêu UX thực sự.

### 10.7. Dashboard variables có thể làm mất series

Ví dụ variable `service` có query theo data source, như:

~~~text
label_values(demo_checkout_requests_total, service)
~~~

Tùy plugin/schema Grafana, query variable có kiểu và cấu trúc khác nhau. Khi panel sử dụng biến, biểu thức có thể là:

~~~promql
sum by(service) (
  rate(
    demo_checkout_requests_total{
      service=~"$service",
      environment="integration"
    }[2m]
  )
)
~~~

`service=~"$service"` dùng regex matching; một giá trị “All” có thể được expand thành regex nhiều service theo thiết lập variable. Test một giá trị cụ thể, All, không có giá trị hợp lệ, giá trị chứa ký tự regex đặc biệt và khi variable được URL-param override. Không nhầm `service="$service"` (exact match) với `=~` khi multi-select.

Nếu variable dùng dữ liệu từ remote backend khác Prometheus query của panel, nó có thể chọn service không tồn tại trong datasource hiện tại. Cần test variable datasource và panel datasource nhất quán.

### 10.8. Time range, timezone và step

Một panel trống có thể vì:

- Time range hiện tại không chứa run có timestamp trước đó.
- Browser timezone khác UTC của logs/artifacts; Prometheus dùng Unix timestamps.
- Scrape interval 30s nhưng range quá ngắn chưa đủ 2 samples để tính `rate()`.
- Grafana `$__rate_interval` có giá trị khác cửa sổ hard-code, nên panel và CI query không cùng expression.
- Min step quá cao tạo ít evaluation points, downsampling/remote query frontend trả dữ liệu khác.
- Query max data points/timeout, datasource tenant headers, permissions hoặc cache.
- Transformations/field overrides ẩn series.
- No data hiển thị như 0 do một transformation, che monitoring gap.

Khi so Prometheus API và Grafana, ghi lại **cùng query sau variable expansion, cùng start/end/step/timezone, cùng datasource UID**.

### 10.9. Đừng nhầm Grafana-managed alerting với Prometheus → Alertmanager

Grafana có hệ thống alerting riêng; một Grafana-managed alert có thể đánh giá rule và gửi notification theo contact points của Grafana, **không phải Prometheus Alertmanager route** đang được test. Bài này kiểm thử **Prometheus alerting rules → Alertmanager**, và dashboard Grafana là đường truy vấn/hiển thị riêng. Nếu tổ chức dùng Grafana Alerting, phải có một bộ contract tests khác cho Grafana Ruler/contact points và phân biệt nguồn alert trong incident.

## 11. CI pipeline: đơn vị, tích hợp và E2E có những gates khác nhau

### 11.1. Các pha thực thi gợi ý

~~~mermaid
flowchart TD
    C["Source commit / PR"] --> S["Static schema & config checks"]
    S --> U["Micrometer unit test / promtool rule unit test"]
    U --> E["Create isolated ephemeral stack"]
    E --> R["Wait ready / discovery / rule load"]
    R --> T["Generate controlled app traffic"]
    T --> Q["Poll metrics and PromQL assertions"]
    Q --> G["Test Grafana datasource/dashboard"]
    G --> A["Induce alert state in lab"]
    A --> W["Assert Alertmanager webhook"]
    W --> H["Recovery + send_resolved + cleanup"]
    H --> REP["Evidence report / gate result"]
~~~

**Không cần mọi PR chạy fault injection 10 phút.** Tách nhanh/chậm:

| Gate | Kỳ vọng | Thời điểm |
| --- | --- | --- |
| G0 — Static | YAML/schema syntax, labels, no secrets | Mỗi commit |
| G1 — Unit | Metrics instrumentation, promtool rule tests | Mỗi PR |
| G2 — Scrape smoke | App endpoint, target UP, series tồn tại | Mỗi PR hoặc sau image build |
| G3 — Query | PromQL value/range/freshness/absence assertions | Mỗi PR trên stack cô lập |
| G4 — Grafana | Datasource UID, panel query and render semantics | PR thay dashboard/provisioning |
| G5 — Alert E2E | Pending/Firing → AM route → webhook firing/resolved | Nightly, release gate hoặc PR thay rule/route |
| G6 — Failure/HA | Wrong label, target down, receiver 500, network partition, duplicates | Staging periodic chaos exercise |
| G7 — Performance | Scrape/cardinality/rule eval/query p95 and budgets | Release/scale testing |

Nếu tổ chức cần release-blocking E2E, phải cấp tài nguyên/thời gian và retry policy; không âm thầm bỏ qua một gate quá chậm.

### 11.2. Readiness không thay thế các assertions

Ở lab:

~~~bash
curl --fail --silent --show-error \
  http://127.0.0.1:9090/-/ready
~~~

Prometheus ready trả HTTP 200 khi sẵn sàng phục vụ request, **không có nghĩa scrape đã thu được một mẫu**. Alertmanager `/-/ready` cũng không chứng minh route nhận notification. Đợi từng cổng contract: Service/Pod Ready → Target UP → Series mới → Rules active → Webhook nhận.

### 11.3. Poll theo deadline, không sleep cố định

Pseudocode:

~~~text
deadline = now + time_budget
while now < deadline:
    api = query Prometheus
    if api.status == success and expected labels/values/timestamps pass:
        return PASS
    record last response (redacted)
    wait with bounded interval + jitter
return FAIL with last response, target metadata and elapsed time
~~~

Khi test `for: 2m`, timeout phải vượt thời gian tạo condition + scrape/eval delays + 2m + AM group_wait + webhook network. Giữ **deadline hữu hạn** và dọn fixtures trong finally/cleanup stage ngay cả khi fail. Retry **quan sát** khác với retry chạy lại action tạo lỗi nhiều lần làm thay đổi Counter.

### 11.4. Assertion kiểm tra vector có series

Ví dụ check một expression có data, chỉ đọc:

~~~bash
curl --get --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode \
  'query=demo_checkout_requests_total{service="checkout",environment="integration"}' \
  | jq -e '.status == "success" and (.data.result | length > 0)'
~~~

Đây là **smoke contract**, không đủ để chứng minh expected deltas/labels/timestamps. Nếu cần tính rate, kiểm tra số samples trong window và so tolerance. `jq -e` trả exit nonzero khi boolean false, phù hợp làm CI gate, nhưng HTTP/API failure cũng cần được report rõ thay vì nuốt lỗi.

### 11.5. Release artifact và cleanup

Khi fail:

- Ghi lại run ID, labels, environment, time range và deploy revision.
- Lưu Targets API/Rules API, sample output và Grafana Query Inspector metadata đã redacted.
- Ghi trạng thái webhook, route match, group timers, silence ID nếu có.
- Trả metric/alert route về trạng thái bình thường và cleanup namespace fixtures.
- Không xóa các PersistentVolumeClaims/TSDB ngoài scope lab đã xác nhận.
- Không cập nhật production dashboard/alert receiver từ một test run chưa được duyệt.
- Dùng các diff/manifest version để rollback, không patch generated Operator Secret.

Khi PASS, lưu các mốc timing để phát hiện performance regression giữa releases, không chỉ chữ PASS.

## 12. SLO, time budget và tính không quyết định của pipeline

### 12.1. Một phương trình để lập deadline

~~~text
T_end_to_end ≈
    T_application_export
  + T_next_scrape
  + T_query_or_rule_evaluation
  + T_for_condition
  + T_alertmanager_group_wait
  + T_notification_network
  + T_receiver_processing
~~~

Các thành phần **không nhất thiết cộng thành thời gian cố định**. Ví dụ range window `[2m]` có thể dùng samples đã thu trước lúc test condition xuất hiện; không luôn cộng đủ 2 phút. Ngược lại nếu metric chưa được đăng ký và chỉ có một scrape sample, rate chưa thể được tính.

### 12.2. Ngưỡng ví dụ cho test contract

| SLI | Điều kiện pass minh họa | Caveat |
| --- | --- | --- |
| Target discovery | Trong 60s từ Service Ready | Depends Operator/reconcile |
| First scrape sample | Trong 2 × scrape interval sau target active | Có thể hơn nếu scrape lỗi/transient |
| Query freshness | Sample timestamp age dưới 2 phút | Counter có thể idle nhưng vẫn được scrape |
| Rate ready | Ít nhất 2 samples trong range window | Scrape interval/step matters |
| Rule load | Rule hiện trong /api/v1/rules | Không đồng nghĩa firing |
| Firing | Condition liên tục đủ `for` và deadline | Evaluation jitter |
| Webhook firing | Nhận matching alert sau `group_wait` | Grouping/silence/inhibit |
| Resolved notification | Nhận nếu `send_resolved=true` | Có thể không gửi khi alert quá ngắn |
| Grafana panel | Query frame chứa expected series và unit | Datasource/time range/version |

Thay số theo SLO thực tế và hệ thống đích. Nếu xếp một test Firing `for: 2m` vào CI timeout 90s, test sẽ fail do thiết kế chứ không phải chất lượng sản phẩm.

### 12.3. Tolerance khi so các dữ liệu bất định

- Counter delta ở ứng dụng cô lập: có thể assert exact nếu không traffic ngoài test.
- PromQL `rate()/increase()`: dùng dung sai/extrapolation hợp lý, không so nguyên số requests.
- Histogram p95: đặt range/trend, không assert một số chính xác khi ít samples.
- Alert group delivery: assert ít nhất một event phù hợp, không exactly-once trong mọi topology HA.
- Grafana screenshot: nếu dùng visual regression, chịu theme/timezone/breakpoint differences.
- Thời gian: dùng UTC/sample timestamps từ API, tránh chỉ dùng thời gian hiển thị của browser.
- Remote backend: phân biệt ingest freshness với query read path; nhận 2xx chưa đủ.

### 12.4. Thứ tự đánh giá khi CI bị flake

Đừng tăng sleep vô hạn hoặc rerun cho tới PASS. Hãy phân loại:

1. Không ổn định do test fixture/traffic driver.
2. Chờ scrape/metric registration không đủ samples.
3. Rule chưa reload hoặc Alertmanager group_wait khiến notification đến sau timeout.
4. Grafana query biến/time range sai sau deploy.
5. Infrastructure noisy-neighbor, throttling, DNS, network.
6. Lỗi thực: data missing, wrong labels, alerts misrouted, webhook 500.

Một flake phải có evidence để sửa deadline/fault model đúng nguyên nhân; không biến gate fail thành không bắt lỗi.

## 13. Ma trận failure injection: test phải chứng minh được cả đường lỗi

Một hệ thống quan sát tốt không chỉ phát hiện đúng khi mọi thứ hoạt động, mà còn phản ứng đúng khi một tầng bị lỗi. Chỉ thực hiện fault injection trong lab/staging đã được cho phép và có rollback.

| Test case | Cách tạo tình huống trong lab | Kỳ vọng | Bằng chứng |
| --- | --- | --- | --- |
| App metric chưa đăng ký | Không gọi code path tạo Counter | Exporter chưa có series, query rỗng | Raw exposition/Query API |
| Target healthy | Tạo traffic hợp lệ | Target UP, Counter tăng | Targets, delta, PromQL |
| Target DOWN | Chặn cổng metrics sau khi target đã active | `up=0`, alert Pending rồi Firing | Targets/Alerts API |
| Monitor bị loại | Thay label monitor ở lab | Job vắng, không có `up=0` cho target ấy | Generated config/SD |
| Named port sai | `endpoints.port` không khớp Service | Job có nhưng target bị drop/vắng | Service/SD/relabel |
| Metric relabel drop | Thêm rule drop test metric | `up=1`, metric business mất | scraped vs post relabel |
| Counter reset | Restart app test | Counter raw giảm/reset, rate không spike vô cớ | Application snapshots/rate |
| Traffic = 0 | Không gửi requests mới | Counter không đổi, có sample mới; rate≈0 | TSDB timestamps |
| Series missing | Exporter remove metric có kiểm soát | No data, không tự zero | absent/Query API |
| Lỗi nghiệp vụ | Tạo error burst theo route lab | Error rate tăng, rule Firing | Runner, PromQL, Alerts |
| Rule chưa được chọn | Sai `ruleSelector` trong lab | Rulefiles/Rules API thiếu | Operator/Rules API |
| Rule syntax fail | Sửa rule test invalid | promtool/admission/reloader error | CI logs |
| Alert Pending | Condition mới đúng chưa đủ `for` | Chưa notification Firing | Alerts API |
| Alert resolves sớm | Condition hết trước `group_wait` | Có thể không có notification | AM route/receiver logs |
| Silence | Tạo silence đúng label trong AM lab | Alert active nhưng không notify | AM API, webhook |
| Inhibition | Tạo source alert match inhibit rule | Target bị suppress | AM status/fixtures |
| Wrong receiver | Route matchers sai | Alert vào fallback, fail test | Webhook /unexpected |
| Webhook 500 | Receiver test cố trả 500 | Notification failed/retry theo AM | AM logs/metrics |
| Grafana wrong datasource | Chọn UID khác | Panel No data/wrong data | Query Inspector |
| Grafana narrow range | Chọn thời gian ngoài run | No data hợp lý | Query start/end |
| Grafana variable invalid | Chọn service không tồn tại | Empty data frames | Expanded query |
| Grafana wrong unit | Panel dùng percent cho req/s | Query đúng nhưng presentation sai | Panel JSON/UI |
| Remote write receiver down | Gián đoạn backend trung tâm trong lab | Local có sample, remote trễ | Local vs remote query |
| HA duplicate source | Hai Prometheus scrape cùng target | Query backend dedup hoặc phát hiện double count | Labels/aggregation |
| Cardinality regression | App thêm nhãn unique vào mỗi request trong lab ngắn | Series count tăng bất thường → gate fail | TSDB/head series |
| App/Prometheus process restart | Restart có kiểm soát | Counter reset/target stale và recovery có giới hạn | Time series timeline |
| Query overload | Query phức tạp trong lab | Timeout/error rõ, không giả 0 | HTTP API, engine metrics |

Các trường hợp “không có series” và “có series giá trị 0” phải được assert riêng. Cũng cần test khi query vẫn trả HTTP 200 nhưng sai nhãn/series — đây là lỗi khó phát hiện bằng health check thuần.

### 13.1. Test đếm đôi khi HA query

Giả sử hai Prometheus A/B scrape cùng ứng dụng, cùng metrics nhưng có label replica khác nhau. Nếu query qua backend tổng hợp không bật dedup, phép:

~~~promql
sum(rate(demo_checkout_requests_total[5m]))
~~~

có thể tính gấp đôi traffic. Test so với ground truth từ runner và kiểm tra replica labels/dedup policy; không xóa `replica` rồi cộng hai streams bằng `sum without(replica)` để gọi đó là HA dedup.

### 13.2. Test metric relabeling và retention

Metric có ở exporter nhưng bị `metric_relabel_configs` drop có thể làm `up=1` và `scrape_samples_scraped > scrape_samples_post_metric_relabeling`. Test phải báo **data contract fail** nếu đó là metric bắt buộc. Nhưng loại bỏ metric debug high-cardinality theo chính sách có thể là PASS. Thước đo đúng tùy allowlist/requirements, không theo tổng số samples luôn phải bằng nhau.

### 13.3. Failure injection đúng tầng

Nếu mục tiêu test `up==0`, hãy làm exporter trả lỗi hoặc chặn kết nối **sau khi target đang active**. Nếu xóa ServiceMonitor, bạn đang test target discovery bị mất; cảnh báo `up==0` có thể không firing vì series `up` biến mất. Nếu mục tiêu test Alertmanager routing, không cần phá app: có thể POST alert giả trực tiếp vào Alertmanager **lab** và ghi rõ phạm vi route-only.

### 13.4. Không tạo self-monitor blind spot

Nếu CI Grafana query datasource nằm ở remote backend đã lỗi, dashboard test có thể không đọc self-metrics của sender để phân tích. Với các bài test về remote_write/HA, có ít nhất một đường truy vấn/scrape độc lập, hoặc giữ Prometheus local test và remote query test riêng.

## 14. Runbook: dashboard trống hoặc alert không tới webhook

### 14.1. Bước 0 — Ghi bối cảnh có thể tái hiện

~~~text
Incident/test run ID:
Cluster/environment:
App version and namespace:
Metrics endpoint URL/path:
Prometheus CR and Pod:
ServiceMonitor/PodMonitor name:
Target labels / scrape interval:
Metric name and label sets:
PromQL expression and query time:
Grafana datasource UID/dashboard UID/panel ID:
Alert rule name and for:
Alertmanager instance/route/receiver:
Webhook observation and timestamps:
Last known good deployment:
~~~

Không lưu token/Secret values. Ghi UTC timestamps, labels đã redact, runner source version và time budget thực tế.

### 14.2. Bước 1 — Ứng dụng có xuất đúng metric?

~~~bash
curl --fail --silent --show-error \
  http://checkout-e2e:8080/actuator/prometheus \
  | grep '^demo_checkout_requests'
~~~

Nếu vắng: kiểm tra actuator exposure, micrometer registry dependency, code path, traffic driver và naming conventions. Nếu exporter lỗi HTTP/TLS, sửa app endpoint hoặc auth trước. Đừng sửa Grafana dashboard khi exporter chưa tạo series.

### 14.3. Bước 2 — Service/Pod/EndpointSlice có thật?

~~~bash
kubectl -n e2e-observability get svc checkout-e2e --show-labels
kubectl -n e2e-observability get pods -l app=checkout-e2e -o wide
kubectl -n e2e-observability get endpointslices \
  -l kubernetes.io/service-name=checkout-e2e -o wide
kubectl -n e2e-observability get servicemonitor checkout-e2e -o yaml
~~~

So Service metadata labels, Service.spec.selector, Pod labels, readiness và named port. Đối chiếu Prometheus CR selectors nếu Operator chưa sinh job. Một ServiceMonitor CR có tồn tại chưa chứng minh nó được Prometheus chọn.

### 14.4. Bước 3 — Generated config, live config và Targets

~~~bash
curl --fail --silent --show-error \
  http://127.0.0.1:9090/api/v1/status/config \
  | jq -r '.data.yaml' \
  | grep -n 'checkout-e2e'

curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=any' \
  | jq '.data.activeTargets[] | {labels,health,lastError,scrapeUrl}'
~~~

Nếu generated Secret có job nhưng live config thiếu: kiểm tra config-reloader/Prometheus reload. Nếu live job có nhưng targets thiếu: discovery/relabel/RBAC. Nếu Active DOWN: HTTP path/auth/TLS/network/timeout. Nếu UP mà metric thiếu: exporter naming/metric relabel/label selectors.

### 14.5. Bước 4 — TSDB và PromQL có đúng series không?

~~~bash
curl --get --fail --silent --show-error \
  http://127.0.0.1:9090/api/v1/query \
  --data-urlencode \
  'query=demo_checkout_requests_total{service="checkout",outcome="error"}' \
  | jq '.'
~~~

Kiểm tra resultType, labels, timestamps, 0 vs absent. Sau đó thử nguyên expression của panel/rule với cùng time range và step. Nếu expression dùng `rate()[2m]` nhưng chỉ có một scrape mới, chờ đủ samples hoặc tăng window theo yêu cầu, không thay thành `or vector(0)` làm che missing.

### 14.6. Bước 5 — Grafana đúng datasource và panel chưa?

- Datasource UID của panel có đúng?
- Grafana server kết nối được Prometheus từ network của nó không?
- Query Inspector có query sau khi expand variables, start/end/step đúng không?
- Result frames có series/data points không?
- Panel transformations/legend/unit đang đổi kết quả không?
- Browser timezone và current dashboard range có bao gồm thời điểm test không?
- Có cache/downsampling/remote query errors hoặc query limit không?

Nếu Prometheus API đúng, Grafana data frame rỗng thì điều tra datasource/time/variables/network. Nếu frame có data nhưng panel không hiển thị, điều tra transformations/units/axis/thresholds.

### 14.7. Bước 6 — Rule được load và chuyển trạng thái đúng chưa?

~~~bash
curl --fail --silent --show-error \
  http://127.0.0.1:9090/api/v1/rules \
  | jq '.data.groups[].name'

curl --fail --silent --show-error \
  http://127.0.0.1:9090/api/v1/alerts \
  | jq '.data.alerts[] | {state,labels,activeAt}'
~~~

Nếu thiếu rule: xem PrometheusRule selector/Operator-generated rulefiles (nếu dùng Operator), config reload. Nếu rule present Inactive: chạy expression và xem input labels. Nếu Pending: chờ đủ `for` qua consecutive evaluations; đừng reset condition giữa chừng. Nếu Firing mà không notify, chuyển Alertmanager.

### 14.8. Bước 7 — Alertmanager nhận, route và notify?

~~~bash
curl --fail --silent --show-error \
  http://127.0.0.1:9090/api/v1/alertmanagers \
  | jq '.data'

curl --fail --silent --show-error \
  http://127.0.0.1:9093/api/v2/alerts \
  | jq '.[] | {labels,annotations,status}'
~~~

Xem matchers route, group_wait, group_interval, repeat_interval, silence/inhibition và receivers. Nếu Alertmanager có active alert nhưng webhook không nhận, kiểm tra route, receiver HTTP status/logs và AM notification failed metrics. Nếu receiver nhận nhưng assertion fail, so groupLabels/commonLabels và mảng alerts thực thay vì giả định payload bằng một alert.

### 14.9. Bước 8 — Khôi phục, đối soát và đóng incident

- Ngừng fault injection và trả traffic baseline.
- Xác nhận metric mới vẫn đến và `up=1`.
- Xác nhận rule về inactive/resolved, webhook resolved nếu cấu hình.
- Xác nhận Grafana panel hiển thị dữ liệu đúng sau test.
- Không còn unknown alerts trong fallback route.
- Dọn fixtures/namespaces có owner, không xóa PV hoặc Secret ngoài lab.
- Lưu failure timeline, expected vs actual, SLO violation nếu có.
- Cập nhật test contract để chặn lỗi tái diễn bằng gate tương ứng.

## 15. Quan sát hiệu năng, cardinality và data correctness ở quy mô

### 15.1. Scrape health không đủ khi tăng traffic

Theo dõi trên Prometheus:

~~~promql
scrape_duration_seconds
~~~

~~~promql
scrape_samples_scraped
~~~

~~~promql
scrape_samples_post_metric_relabeling
~~~

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

Những metrics này giúp nhìn số samples/series, scrape payload và TSDB pressure. Một exporter có `up=1` nhưng scrape duration gần timeout hoặc series tăng không kiểm soát là rủi ro sắp xảy ra.

### 15.2. Rule evaluation và query latency budget

~~~promql
prometheus_rule_group_last_duration_seconds
~~~

~~~promql
prometheus_rule_group_interval_seconds
~~~

~~~promql
increase(prometheus_rule_evaluation_failures_total[5m])
~~~

Nếu duration gần/vượt interval, rule execution có thể trễ hoặc bỏ missed evaluations. Nhãn metric theo version; kiểm tra output thực trước khi dùng. Với query range nặng, nên đo latency p95/CPU và series scanned/estimated cost, không chỉ HTTP 200.

### 15.3. Cardinality contract

Thiết kế test với khoảng 100 requests và nhãn hữu hạn: số series `demo_checkout_requests_total` chỉ tăng theo số Pods và số outcome values cho phép, **không tăng tuyến tính theo số requests**. Cảnh báo regression khi xuất nhãn mới như URL chứa ID, request UUID, user ID hoặc exception detail. Nếu đã có series cũ trong TSDB, so delta trên job/namespace cô lập hoặc metric family/label cardinality theo thời gian, không so một con số tuyệt đối trên cluster dùng chung.

### 15.4. SLO của telemetry khác SLO ứng dụng

Một app trả 200 cho user không bảo đảm exporter hoạt động, query backend khỏe hay người trực nhận alert. Nên định nghĩa SLI:

- **Collection:** % required targets UP và expected metrics hiện diện.
- **Freshness:** sample timestamp age theo consumer.
- **Query correctness:** percent các synthetic queries trả labels/value hợp đồng.
- **Alert timeliness:** thời gian condition đạt ngưỡng tới Prometheus Firing.
- **Delivery timeliness:** thời gian Prometheus Firing tới webhook/receiver nhận.
- **Data completeness:** số records/series expected không bị mất do relabel/dedup/remote write.

Các số này có thể xấu dù ứng dụng vẫn khỏe; test E2E chỉ là một phần của chiến lược observability.

### 15.5. Khi kiểm thử long-range queries hoặc remote storage

Nếu Grafana dùng remote backend (Mimir/Thanos), đừng chỉ kiểm tra local Prometheus. Cần so:

1. Local source: metrics được scrape và TSDB có samples.
2. Remote write/receiver: samples đã gửi/nhận, không có permanent failed/dropped.
3. Query backend: correct tenant, time range, HA dedup và partial-response warnings.
4. Grafana: đúng datasource URL/UID, query frames không stale.

Một remote query HTTP 200 với partial data có thể làm dashboard báo số thấp hơn thật; đây là lỗi correctness dù availability pass. Các queries dùng cho billing/error budget nên fail closed hoặc rõ ràng hiển thị Unknown nếu nguồn thiếu.

## 16. Tám bài lab tích hợp có tiêu chí nghiệm thu

**Điều kiện chung:** lab/staging độc lập, có Prometheus server, Grafana, Alertmanager và webhook nhận notification test; không dùng sản phẩm production làm đối tượng fault injection. Tên/đường dẫn có thể tùy cluster, phải xác minh trước. Các thao tác tạo/xóa được thực hiện bởi người có quyền phù hợp, trong phạm vi đã duyệt.

### Lab A — Instrumentation và exporter contract

1. Dựng checkout test với Micrometer Prometheus registry và `/actuator/prometheus`.
2. Đăng ký Counter outcome success/error ngay từ khi startup.
3. Gửi 30 requests thành công và 10 requests lỗi chủ động trong namespace riêng.
4. Ghi snapshot Counter trước/sau, khẳng định delta 30/10 nếu không traffic nền.
5. Đọc exporter output, xác minh name, type, labels, timestamps và HTTP status.
6. Lặp thêm 1.000 requests, xác nhận **cardinality không tăng tỷ lệ theo số requests**.
7. Kiểm tra không có email/order ID/token trong nhãn, body metrics hoặc test logs.
8. Dọn workload/fixtures theo owner.

**Tiêu chí đạt:** exporter hợp lệ, Counter delta đúng, nhãn bounded, không lộ PII. Đây vẫn chưa phải full E2E.

### Lab B — Discovery, scrape và stale series

1. Dựng Service + ServiceMonitor ở namespace lab đúng nhãn/cổng.
2. Xem Prometheus CR selectors và generated config.
3. Đợi live config có job, Targets Active UP và business metric có samples.
4. Trong lab riêng, thay sai tên Service port ở ServiceMonitor; quan sát target bị drop/vắng.
5. Khôi phục port rồi tạm làm exporter trả 503 (không xóa Service).
6. Quan sát target Active DOWN và `up=0`.
7. Phân biệt trường hợp `up==0` với `absent_over_time(up{...}[5m])`.
8. Khôi phục exporter, xác nhận TSDB có samples mới.

**Tiêu chí đạt:** nói chính xác vì sao target vắng khác target DOWN; không chữa bằng zero-fill hoặc mở selector toàn cluster.

### Lab C — PromQL instant/range và Counter reset

1. Tạo một Counter và baseline traffic liên tục 3–5 phút.
2. Query instant Counter, lưu labels và latest sample timestamp.
3. Query `rate(counter[2m])` và `increase(counter[5m])` với nhiều step.
4. So delta Counter snapshot từ application với kết quả PromQL, giải thích extrapolation.
5. Restart ứng dụng trong lab rồi tạo traffic tiếp.
6. Xác minh Counter raw reset nhưng rate/increase không tạo spike vô lý.
7. Thử cửa sổ quá ngắn chỉ có một sample, xem vector rỗng/không đủ data.
8. Kiểm tra metric vắng và metric tồn tại giá trị 0 không bị hiểu lẫn nhau.

**Tiêu chí đạt:** hiểu cửa sổ/step, reset, labels, missing và tolerance.

### Lab D — Rule unit tests với `for`

1. Viết file Prometheus rule có alert `up==0`, `for: 2m`, labels test.
2. Chạy `promtool check rules`.
3. Viết test fixtures `up=1,0,0,0,0,1` theo interval 1m.
4. Chạy `promtool test rules` với assertions ở 2m, 3m và 5m.
5. Thử thay expr bằng `up==bool 0`, quan sát vì sao có nguy cơ alert active khi target healthy.
6. Sửa lại, kiểm tra annotations/labels khớp toàn bộ expected values.
7. Đưa rule vào Prometheus lab và xác nhận Rules API đã load.
8. Không coi unit test là bằng chứng webhook nhận notification.

**Tiêu chí đạt:** unit test có timeline Pending/Firing/Resolved và phân biệt PromQL boolean/filter semantics.

### Lab E — Error burst app → Prometheus → Alertmanager

1. Bật `CheckoutE2EErrorBurst` trong Prometheus lab.
2. Xem baseline alert Inactive và Counter theo outcome.
3. Traffic driver gửi error events >0.1/s liên tục đủ qua range window và `for`.
4. Poll Prometheus Query/Rules/Alerts APIs, ghi timestamps Pending rồi Firing.
5. Xác minh Prometheus có Alertmanager active endpoint.
6. Xem Alertmanager API nhận đúng labels/annotations.
7. Webhook lab xác nhận notification firing với receiver đúng.
8. Ngừng errors, chờ condition trở về false và notification resolved nếu cấu hình.
9. Kiểm tra không có payload lọt sang route production hoặc fallback /unexpected.

**Tiêu chí đạt:** một tín hiệu phát tại app đã đi toàn bộ đường **instrumentation → scrape → PromQL/rule → Alertmanager → webhook**.

### Lab F — Grafana variables, panel unit và time range

1. Provision datasource UID `prometheus-e2e`, kiểm tra URL và quyền từ Grafana server.
2. Provision dashboard UID `checkout-e2e` với panel errors/s.
3. Mở Query Inspector, đối chiếu query thực với PromQL API.
4. Kiểm tra data frames và field unit errors/s.
5. Chọn time range không chứa test run, xác nhận No data (không biến thành 0).
6. Đổi variable service sang giá trị không tồn tại; xác minh empty result có giải thích.
7. Thử All/multi-select và regex-escaped values nếu dashboard hỗ trợ.
8. Sửa một transformation trong lab để làm ẩn series, nhận diện lỗi presentation.
9. Khôi phục dashboard nguồn provisioning, không sửa trực tiếp dashboard production.

**Tiêu chí đạt:** datasource/query/frame/panel đều được xác minh, không coi Health OK là hoàn thành.

### Lab G — Alertmanager route, group_wait, silence và webhook 500

1. Dùng Alertmanager lab có root fallback route /unexpected và matched route /alerts.
2. Kiểm tra `amtool check-config` và receiver readiness.
3. Gửi một **alert giả trực tiếp tới APIv2 lab** để test routing (báo rõ route-only).
4. Xác nhận webhook /alerts nhận labels/annotations đúng.
5. Tạo hai alert instances cùng group labels, kiểm tra một POST có thể chứa nhiều alerts.
6. Tạo silence test và xác nhận active alert không tạo notification theo policy.
7. Test webhook trả 500; xem notification failure/retry metrics/logs.
8. Bỏ silence, khôi phục webhook 2xx, gửi resolved và cleanup.
9. Chạy lại từ Prometheus rule thật để có full E2E evidence.

**Tiêu chí đạt:** nhận biết grouping/silence/retry/dedup và route-only không thay thế full pipeline.

### Lab H — HA, remote receiver và regression hiệu năng

1. Dùng Prometheus A/B tách TSDB, scrape cùng exporter test.
2. So labels/dedup policy trong remote query backend nếu có.
3. Test một Prometheus ngừng scrape trong lab, bản còn lại vẫn có data.
4. Dừng remote receiver tạm thời trong lab, local queries vẫn có samples.
5. Khôi phục receiver và so remote samples/query canary với local source.
6. Thử một nhãn high-cardinality trong app lab với input hạn chế, ghi sự tăng series.
7. Thiết lập alert cho missing targets/sender và query freshness.
8. Đối chiếu rule execution cost, scrape duration, TSDB head series và CPU/RAM.
9. Trả tất cả configs/Secrets/routes về baseline, lưu run summary.

**Tiêu chí đạt:** test không đếm đôi HA, không coi 2xx là data complete, thấy giới hạn cardinality và có rollback.

### 16.1. Template báo cáo lab

~~~text
Lab ID:
Run ID, app build/image digest:
Prometheus/Grafana/Alertmanager versions:
Namespace(s) and owners:
Baseline checks:
Traffic/fault injection timestamps:
Target labels and health:
PromQL expression, expected and observed:
Rule pending/firing/resolved times:
Grafana datasource UID, panel frame and unit:
Alertmanager matched receiver and webhook payload:
No-data and negative-case outcomes:
Unexpected counters/series:
Cleanup and rollback:
PASS / FAIL / INCONCLUSIVE with evidence:
~~~

**INCONCLUSIVE không được tự động tính PASS.** Nếu webhook lab down hoặc test thiếu permissions, báo blocker và thực hiện lại khi điều kiện được đáp ứng. Không sửa production để cứu một bài lab chưa được cấu hình đúng.

## 17. Câu hỏi tự đánh giá có đáp án

### Câu 1 — Exporter 200 là E2E PASS?

Ứng dụng trả HTTP 200 ở `/actuator/prometheus`. Có thể khẳng định dashboard và alert đang hoạt động không?

**Đáp án:** Không. Còn ServiceMonitor/discovery, scrape, TSDB, PromQL, Grafana datasource, rule evaluation, Alertmanager routing và webhook delivery.

### Câu 2 — Endpoint trả 200 nhưng Counter vắng

Người test chưa tạo traffic, nhưng Counter chỉ khởi tạo theo code path khi có request. Prometheus Query không thấy metric. Đổ lỗi scrape được chưa?

**Đáp án:** Chưa. Phải xác minh ứng dụng đã đăng ký/đo meter, test runner đã tạo sự kiện và exporter thực sự xuất series trước.

### Câu 3 — Delta bằng số request

Counter trước test là 120, sau khi gửi 30 requests success thành 150. Test có nên đòi after=30 không?

**Đáp án:** Không. Với Counter có lịch sử, nên assert delta=30 khi không có background traffic và không có reset.

### Câu 4 — Metric labels nguy hiểm

Có nên thêm `request_id` random UUID thành nhãn để trace từng request trong Prometheus?

**Đáp án:** Không. Điều đó gây cardinality rất cao. Dùng logs/traces/correlation artifacts, chỉ dùng labels có tập giá trị bị giới hạn.

### Câu 5 — ServiceMonitor chọn gì?

`ServiceMonitor.spec.selector.matchLabels.app=checkout-e2e` khớp Pod labels nhưng Service metadata thiếu nhãn. Có thể không thấy target không?

**Đáp án:** Có. ServiceMonitor chọn **Service labels**, còn Service.spec.selector mới chọn Pods.

### Câu 6 — Named port

Service port name `metrics`, targetPort `http-metrics`. `ServiceMonitor.endpoints.port` phải dùng tên nào?

**Đáp án:** `metrics`, là tên Service port; không dùng tên container port.

### Câu 7 — Monitor CR có là đủ?

`kubectl get servicemonitor` thấy object nhưng generated Prometheus config không có job. Xem gì trước?

**Đáp án:** Prometheus CR `serviceMonitorSelector/serviceMonitorNamespaceSelector`, monitor metadata labels, namespace labels và Operator rejection/events.

### Câu 8 — Secret có job, runtime chưa có

Generated Secret đã chứa `checkout-e2e` nhưng Prometheus `/api/v1/status/config` chưa có. Vì sao?

**Đáp án:** Có thể chưa mount/reload, config-reloader lỗi, Prometheus từ chối reload hoặc đang xem sai Pod/replica. Kiểm tra live config và logs.

### Câu 9 — Target biến mất

ServiceMonitor bị drop bởi relabeling, target không còn active. `up==0` có chắc báo không?

**Đáp án:** Không. Khi không còn target/series, query có thể rỗng. Cần expected-target inventory/absent alert phù hợp.

### Câu 10 — Target DOWN

Targets API có target với `health=down` và `lastError=connection refused`. Đây là lỗi chọn ServiceMonitor không?

**Đáp án:** Không phải giai đoạn chọn CR. Target đã active nhưng scrape thất bại; kiểm tra port, listener, network và endpoint.

### Câu 11 — App metric thiếu sau scrape

`up=1`, `scrape_samples_scraped` cao nhưng `scrape_samples_post_metric_relabeling` thấp. Nghi gì?

**Đáp án:** Metric relabeling có thể đã loại samples; xem rules/names/labels và contract allowlist.

### Câu 12 — Instant vector rỗng

Prometheus API trả HTTP 200, JSON `status=success`, `data.result=[]`. Có chứng minh không có lỗi không?

**Đáp án:** Chỉ chứng minh expression hợp lệ và không match series; E2E test vẫn FAIL nếu hợp đồng yêu cầu dữ liệu.

### Câu 13 — Counter rate với một sample

Sau deploy 10 giây, chỉ có một scrape sample trong `[2m]`. `rate(counter[2m])` có thể chưa có data không?

**Đáp án:** Có. Cần ít nhất hai samples phù hợp trong range window; test phải đợi đủ scrape cycles.

### Câu 14 — Increase luôn integer?

Driver gửi đúng 10 events, `increase(counter[5m])` phải bằng đúng 10.0 tới từng chữ số?

**Đáp án:** Không nhất thiết. PromQL có extrapolation theo cửa sổ, reset handling và step/timestamps. So delta application nếu cần exact, hoặc dùng tolerance có cơ sở cho PromQL.

### Câu 15 — bool modifier khi viết alert

Rule dùng `up == bool 0`. Có thể firing cho target `up=1` không?

**Đáp án:** Có. Bool comparison có thể giữ phần tử với giá trị 0; alerting rule coi một instant-vector element được trả về là condition active. Dùng `up==0` không bool.

### Câu 16 — promtool check vs test

`promtool check rules` PASS có chứng minh logic Pending/Firing đúng không?

**Đáp án:** Không. Nó kiểm tra cú pháp; `promtool test rules` với input_series/eval_time kiểm tra behavior unit. Cả hai chưa thay thế integration test.

### Câu 17 — promtool với Kubernetes CR

Có thể đưa nguyên `kind: PrometheusRule` Kubernetes YAML vào `promtool check rules` như rule file Prometheus không?

**Đáp án:** Không trực tiếp. Cần chuyển `spec.groups` thành top-level `groups:` hoặc dùng generated rulefiles.

### Câu 18 — Pending timeline

Rule `for:2m` bắt đầu condition đúng ở evaluation t=1m. Tại t=2m có firing không?

**Đáp án:** Chưa; thường Pending. Nếu liên tục đúng đến t=3m evaluation, bắt đầu Firing. Phải xét evaluation schedule thật.

### Câu 19 — Range selector cộng với for

Biểu thức `rate(errors_total[2m])>0.1`, `for:1m`. Có chắc firing đúng 3 phút sau request lỗi đầu tiên không?

**Đáp án:** Không. Range window và time condition không cộng như timer cố định; phụ thuộc samples/evaluations, ngưỡng rate và traffic.

### Câu 20 — Recording rule load nhưng không có sample

Rule có trong Rules API, nhưng recording series chưa có. Có thể do những gì?

**Đáp án:** Input query vector rỗng, evaluation failure, chờ evaluation đầu tiên hoặc labels không khớp; cần chạy nguyên expr và kiểm tra group health.

### Câu 21 — HTTP 200 từ Grafana health

Grafana datasource health trả OK. Panel checkout No data. Đã test thành công chưa?

**Đáp án:** Chưa. Kiểm tra datasource UID của panel, query frames, variables, time range, expression, step và transformations.

### Câu 22 — Panel sai đơn vị

Panel vẽ `rate(error_counter[2m])` nhưng đặt unit percent. Query có đúng mà dashboard vẫn lỗi không?

**Đáp án:** Có. Rate Counter là events/s, không phải percent. Cần đơn vị phù hợp hoặc tính ratio và chuyển sang percent đúng cách.

### Câu 23 — Grafana variable multi-select

Panel dùng `service="$service"` nhưng variable cho phép multi-select. Vì sao có thể No data?

**Đáp án:** Exact equality không xử lý chuỗi/regex multi-value theo cách kỳ vọng. Dùng matcher `=~` với variable expansion đúng và kiểm tra Query Inspector.

### Câu 24 — Grafana datasource URL

Browser curl được Prometheus nhưng Grafana backend không query được. Có thể xảy ra không?

**Đáp án:** Có. Với access proxy, Grafana backend phải kết nối tới Prometheus theo network/DNS/TLS/auth của nó, khác browser.

### Câu 25 — Dashboard time range

Query API trên 10 phút trước có data, dashboard Last 5 minutes trống. Có phải Prometheus mất data?

**Đáp án:** Không nhất thiết. Test phải cùng start/end/step, timezone và query sau variable expansion.

### Câu 26 — Firing chưa notify

Prometheus API báo Firing. Có thể đóng E2E test Alertmanager ngay không?

**Đáp án:** Không. Phải xác minh endpoint Alertmanager, matchers/routes, silences, inhibition, webhook HTTP delivery và payload.

### Câu 27 — group_wait

Alert Firing rồi Resolved trước khi `group_wait` hết. Có nhất thiết xuất notification firing không?

**Đáp án:** Không. Alertmanager có thể không gửi notification cho alert flapping quá ngắn, giảm noise.

### Câu 28 — Grouping

Hai alert instances cùng group labels. Webhook có bắt buộc nhận hai HTTP POST riêng không?

**Đáp án:** Không. Alertmanager có thể gửi một POST chứa mảng nhiều alerts; test payload theo group/labels, không theo số POST tuyệt đối.

### Câu 29 — Silence

Alertmanager UI có active alert nhưng webhook không nhận. Có thể do silence/inhibition không?

**Đáp án:** Có. Active alert không đồng nghĩa notification; kiểm tra status/silences/inhibition và route.

### Câu 30 — Alertmanager API direct POST

Người test gửi POST alert giả vào `/api/v2/alerts` và webhook nhận. Có thể báo full app-to-alert E2E PASS không?

**Đáp án:** Không. Đó là route-only test, bỏ qua app metrics, Prometheus scrape/rules và condition.

### Câu 31 — send_resolved

Webhook `send_resolved:true` nhưng chưa thấy resolved ngay khi app hết lỗi. Có chắc lỗi không?

**Đáp án:** Chưa. Cần chờ rule evaluation/Prometheus resolve rồi Alertmanager group processing và notification; kiểm tra time budget/route.

### Câu 32 — HA duplicate metric

A/B cùng scrape target và remote backend không dedup. `sum(rate(requests_total[5m]))` có thể bị gấp đôi không?

**Đáp án:** Có. Test so ground truth và replica labels/dedup policy; không dùng `sum without(replica)` thay thế HA dedup.

### Câu 33 — Cardinality regression

Số request tăng từ 100 lên 10.000, label set hữu hạn, số time series có nên tăng cùng tỷ lệ không?

**Đáp án:** Không. Giá trị Counter tăng nhưng số series phụ thuộc các tổ hợp nhãn, Pod/instance và metric family. Tăng tuyến tính gợi ý label vô hạn.

### Câu 34 — Local data, remote missing

Local Prometheus có sample nhưng Grafana dùng remote backend No data. Có nên sửa exporter trước không?

**Đáp án:** Không ngay. Xem remote_write sender errors/pending, receiver ingestion, tenant/HA dedup và query frontend/partial response.

### Câu 35 — CI sleep cố định

Alert `for:2m`, AM `group_wait:10s` nhưng CI có timeout 90s. Test FAIL có chứng minh hệ thống hỏng không?

**Đáp án:** Không. Budget không đủ theo thiết kế; dùng polling với deadline hợp lý và lưu timeline.

### Câu 36 — Điều kiện nghiệm thu

Exporter HTTP 200, Prometheus Targets UP, Grafana có một frame, rule Firing, nhưng webhook chưa nhận. Có thể tuyên bố E2E PASS không?

**Đáp án:** Không. Hợp đồng yêu cầu delivery end-to-end, nên phải xác nhận receiver thật nhận payload, route/labels đúng và resolved nếu cấu hình.

## 18. Checklist CI/CD và nghiệm thu trước production

### Instrumentation và dữ liệu đầu vào

- [ ] Có owner cho tên metric, TYPE, HELP, đơn vị, labels và cardinality budget.
- [ ] App cài Prometheus registry và expose endpoint đúng version/path/security.
- [ ] Test HTTP exporter sau khi traffic runner thực sự gọi code path cần đo.
- [ ] Counter dùng nhãn finite và không xuất PII/token/order ID/UUID.
- [ ] So Counter trước/sau test bằng delta, không dựa vào giá trị tuyệt đối của process sống lâu.
- [ ] Nếu app có nhiều Pods, mọi replicas xuất metric với cùng schema.
- [ ] Có baseline errors/success và các expected scenarios phục hồi.
- [ ] Kiểm thử metric chưa được đăng ký/no traffic và nhãn thiếu.
- [ ] Kiểm tra tên metric thật của Micrometer thay vì suy từ tên Java API.
- [ ] Với latency histogram, có bucket/type thực phù hợp PromQL và test dữ liệu đủ lớn.

### Discovery, scrape và TSDB

- [ ] Prometheus CR chọn đúng ServiceMonitor/PodMonitor và namespace.
- [ ] ServiceMonitor selector khớp Service metadata labels.
- [ ] Service.spec.selector khớp Pod labels và EndpointSlice có ready address.
- [ ] ServiceMonitor.endpoints.port khớp tên Service port, không nhầm container port.
- [ ] Đã kiểm tra Operator-generated config và Prometheus live config riêng.
- [ ] Target xuất hiện trong Active Targets, không bị relabel drop ngoài ý muốn.
- [ ] Target UP và Last Error rỗng/bình thường qua nhiều scrape cycles.
- [ ] Có query series mới theo đúng nhãn, timestamps và retention window.
- [ ] Test được cả trường hợp Active DOWN (`up=0`) và target vắng (không có `up`).
- [ ] Kiểm tra `scrape_samples_scraped` và post-metric-relabel counts.
- [ ] Không đặt `up=1` làm điều kiện duy nhất của E2E PASS.
- [ ] Không zero-fill No data để che target/metric biến mất.

### PromQL và rules

- [ ] Có contract cho instant query resultType, series labels, values và timestamps.
- [ ] Có test range query start/end/step/window đủ samples.
- [ ] Dùng `rate()/increase()` đúng Counter/reset semantics; tolerance có cơ sở.
- [ ] Error-rate numerator/denominator có label matching và xử lý no-traffic.
- [ ] Không cộng hai HA replicas khi backend chưa dedup.
- [ ] Tests phân biệt vector rỗng và series có giá trị 0.
- [ ] Đã chạy `promtool check config` cho Prometheus config phù hợp.
- [ ] Đã chạy `promtool check rules` và `promtool test rules` trên file đúng format.
- [ ] Unit tests có cases false, pending, firing, recovery và annotations.
- [ ] Không dùng `bool` comparison sai semantics cho alerting rule.
- [ ] Rule có trong Prometheus Rules API sau reconciliation/reload.
- [ ] Từ rule expression kiểm tra được input series thật, không chỉ `vector(1)`.
- [ ] Evaluation failures và duration được giám sát khi workload tăng.
- [ ] Có negative tests rule không được chọn/invalid/missing labels.

### Grafana dashboard

- [ ] Grafana datasource UID, type, URL, tenant/auth và proxy mode đúng.
- [ ] Grafana backend thực kết nối được Prometheus, không chỉ browser.
- [ ] Dashboard UID/panel IDs và JSON/provisioning schema hợp version.
- [ ] Query Inspector trả đúng expanded PromQL, time range và step.
- [ ] Data frame có labels/timestamps/values mong đợi.
- [ ] Variables default/All/multi-select/empty được test và escape regex đúng.
- [ ] Unit và legend nói đúng semantics: req/s, ratio, seconds, count...
- [ ] No data, query error và zero được hiển thị phân biệt.
- [ ] Transformations/overrides không vô tình ẩn hoặc đổi giá trị.
- [ ] Screenshot nếu dùng chỉ là UI regression, không thay query assertions.
- [ ] Đã kiểm tra API thay đổi theo version (Grafana 12+/13+).
- [ ] Dashboard provisioned từ Git/source of truth, không có drift UI không quản lý.

### Alertmanager và notification

- [ ] Test Alertmanager tách biệt khỏi receiver production.
- [ ] Mọi alert test có labels route rõ và không page người thật.
- [ ] Prometheus alerting config có Alertmanager endpoint active.
- [ ] Firing đã được Prometheus Alerts API xác nhận.
- [ ] Alertmanager API có đúng alert labels/annotations.
- [ ] Route tree/matchers chọn đúng receiver test, fallback ngoài dự kiến được phát hiện.
- [ ] Grouping có thể chứa nhiều alerts trong một POST; test không giả exactly-once.
- [ ] `group_wait`, `group_interval`, `repeat_interval` và `for` đã được tính vào deadline.
- [ ] Silence/inhibition được test theo yêu cầu, và cleanup sau lab.
- [ ] Webhook nhận HTTP POST thật, payload chứa đúng fields/status.
- [ ] Có test receiver 500, retry/failure logs và resolved behavior nếu cần.
- [ ] `send_resolved` được cấu hình và verify khi hợp đồng yêu cầu.
- [ ] Direct POST APIv2 Alertmanager chỉ được báo route-only PASS.
- [ ] Có full E2E từ app traffic đến webhook firing.

### Automation, khả năng phục hồi và bảo mật

- [ ] Mỗi gate có timeout/deadline, polling strategy và expected failures rõ.
- [ ] Các test fixtures và traffic đã được cô lập khỏi production.
- [ ] Cleanup/rollback luôn chạy kể cả test fail.
- [ ] Artifacts có version/timestamps, đã redact secrets/PII.
- [ ] Có health/no-data canary độc lập, không phụ thuộc duy nhất hệ thống được test.
- [ ] CI phân biệt FAIL thật, flaky, và INCONCLUSIVE do môi trường thiếu điều kiện.
- [ ] Có runbook tra lỗi theo app → discovery → TSDB → query → Grafana → Rules → Alertmanager.
- [ ] Fault injection đã thử target down và monitor removed như hai ca khác nhau.
- [ ] Có negative tests wrong datasource, wrong labels, invalid rules, webhook 500.
- [ ] Có test HA dedup, remote storage freshness/partial data nếu kiến trúc dùng.
- [ ] Theo dõi series cardinality, scrape duration, rule duration và query cost.
- [ ] Không bật Prometheus admin/lifecycle endpoint công cộng vì CI.
- [ ] Không lưu credentials trong dashboard URL/labels/logs hoặc CI artifacts.
- [ ] Báo cáo nghiệm thu ghi PASS/FAIL/INCONCLUSIVE với evidence, owner và commit.
- [ ] Phạm vi production rollout có canary, SLO gate và rollback định nghĩa trước.

**Kết luận:** Kiểm thử tích hợp Prometheus không dừng ở việc application exporter trả 200, `up=1` hay một PromQL expression cho kết quả. Phải chứng minh **một tín hiệu có thể kiểm soát từ ứng dụng** được scrape/ingest đúng, query đúng nhãn/thời gian, hiển thị đúng trong Grafana, kích hoạt rule theo thời gian `for`, được Alertmanager định tuyến và thực sự xuất hiện tại receiver test. Kiểm thử từng tầng giúp khoanh lỗi; **full E2E** giúp phát hiện các hợp đồng sai ở ranh giới giữa tầng. Kết quả chỉ đáng tin khi có bằng chứng, giới hạn thời gian, data correctness và quy trình cleanup/rollback rõ ràng.

## 19. Tài liệu tham khảo

- [Prometheus — HTTP API: Query, Query Range, Targets, Rules, Alerts, Status Config](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Unit testing for rules: promtool test rules, input_series, alert_rule_test](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
- [Prometheus — Recording rules: record, evaluation và output series](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Alerting rules: for, keep_firing_for, Pending/Firing và ALERTS](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — PromQL basics: selectors, staleness, range vectors](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — PromQL functions: rate, increase, absent, histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — PromQL operators: vector matching, bool, comparisons, aggregation](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Configuration: scrape, external labels, relabeling, Alertmanager endpoints](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — promtool CLI: check config, check rules và test rules](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus Operator — Troubleshooting selectors/generated Secret/Targets](https://prometheus-operator.dev/docs/platform/troubleshooting/)
- [Prometheus Operator — API Reference: Prometheus/ServiceMonitor/PodMonitor/PrometheusRule](https://prometheus-operator.dev/docs/api-reference/api/)
- [Prometheus Operator — Design: reconciliation and rule loading](https://prometheus-operator.dev/docs/getting-started/design/)
- [Alertmanager — Overview, grouping, silences và inhibition](https://prometheus.io/docs/alerting/latest/alertmanager/)
- [Alertmanager — Configuration: routes, group_wait, group_interval, webhook](https://prometheus.io/docs/alerting/latest/configuration/)
- [Alertmanager — Alerts API v2: POST /api/v2/alerts và payload](https://prometheus.io/docs/alerting/latest/alerts_api/)
- [Alertmanager — Management API, readiness và reload](https://prometheus.io/docs/alerting/latest/management_api/)
- [Grafana — Provision dashboards and data sources](https://grafana.com/docs/grafana/latest/administration/provisioning/)
- [Grafana — Data source HTTP API: UID, health và query](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/api-legacy/data_source/)
- [Grafana — Dashboard HTTP API: v1/v2 và schema theo version](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/dashboard/)
- [Grafana — Dashboard controls and variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/dashboard-controls/)
- [Grafana — TestData data source for simulated series and dashboard prototyping](https://grafana.com/docs/grafana/latest/datasources/testdata/)
- [Spring Boot — Observability and metrics reference](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot — Prometheus endpoint and Actuator exposure](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Micrometer — Concepts and meter types](https://docs.micrometer.io/micrometer/reference/concepts.html)
- [Kubernetes — Services and EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
