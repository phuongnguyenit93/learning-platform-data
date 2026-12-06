# Cấu hình thu thập native histogram theo phiên bản và khả năng của đích

**Native histogram** cho phép Prometheus lưu cả một phân phối thống kê trong một histogram sample, thay vì buộc exporter công bố một time series riêng cho từng bucket như **classic histogram**. Điều này đặc biệt hữu ích khi cần truy vấn p95/p99 độ trễ, SLO, thời gian chờ hàng đợi và các đại lượng có phân phối rộng trên nhiều instance. Tuy nhiên, **bật native histogram ở Prometheus không có nghĩa mọi target sẽ lập tức gửi được native histogram**: khả năng phụ thuộc đồng thời vào phiên bản Prometheus, client library/exporter, cấu hình scrape, định dạng HTTP exposition được thương lượng và backend lưu trữ.

Bài học thuộc chương **Thu thập** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Trọng tâm là vận hành luồng **scrape → parse → ingest TSDB → PromQL/rules → remote_write/Grafana** một cách kiểm chứng được, không nhầm việc bật cờ với việc thực tế đã ingest native histograms. Kiến thức liên quan trực tiếp đến metric design, cardinality, hiệu năng scrape, recording/alerting rules và tính tương thích của hệ thống quan sát.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **classic histogram**, **native histogram chuẩn exponential buckets** và **native histogram with custom buckets (NHCB)**.
2. Xác định cách bật ingest theo phiên bản Prometheus: giai đoạn thử nghiệm `2.40+`/`3.0–3.7`, `3.8`, và `3.9+`.
3. Giải thích vì sao cần **target có dữ liệu native**, **scrape_native_histograms**, và thương lượng `PrometheusProto` để thực sự nhận native histogram từ `/metrics`.
4. Cấu hình scrape cho target xuất **classic-only**, **native-only** hoặc **cả classic và native**; hiểu rõ `always_scrape_classic_histograms` và `convert_classic_histograms_to_nhcb`.
5. Truy vấn native histogram bằng `rate()`, `histogram_quantile()`, `histogram_count()` và `histogram_sum()`; đối chiếu với cú pháp classic `_bucket`/`_count`/`_sum`.
6. Xác minh kết quả ingest, tìm lỗi giao thức/khả năng exporter và đánh giá ảnh hưởng đến TSDB, Grafana, recording rules và `remote_write`.

## 2. Phân biệt ba dạng histogram

Giả sử ứng dụng đo `checkout_request_duration_seconds` và quan sát mỗi lần request hoàn tất.

### 2.1. Classic histogram

Classic histogram công bố nhiều series float cùng một metric family, trong đó các bucket **tích lũy**:

```text
# HELP checkout_request_duration_seconds Checkout request duration.
# TYPE checkout_request_duration_seconds histogram
checkout_request_duration_seconds_bucket{route="/pay",le="0.1"} 120
checkout_request_duration_seconds_bucket{route="/pay",le="0.3"} 185
checkout_request_duration_seconds_bucket{route="/pay",le="1"} 197
checkout_request_duration_seconds_bucket{route="/pay",le="+Inf"} 200
checkout_request_duration_seconds_sum{route="/pay"} 31.8
checkout_request_duration_seconds_count{route="/pay"} 200
```

Với bốn bucket (kể cả `+Inf`), cùng một tập nhãn cần **6 series float** gồm `4 × _bucket`, `_sum` và `_count`. Khi nhiều label như route, instance, method và status được thêm vào, số series tăng theo tích số chiều.

Truy vấn p95 classic:

```promql
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(checkout_request_duration_seconds_bucket[5m])
  )
)
```

### 2.2. Native histogram

Native histogram là **một histogram sample** chứa count, sum, zero bucket và dữ liệu phân phối các buckets (tùy schema). Với mô hình exponential buckets, ranh giới bucket được xác định bằng schema/độ phân giải chứ không phải một danh sách `le` cố định.

Trong PromQL, series native thường mang **tên metric không có hậu tố**:

```promql
checkout_request_duration_seconds{job="checkout"}
```

Để tính p95 native:

```promql
histogram_quantile(
  0.95,
  sum by (route) (
    rate(checkout_request_duration_seconds[5m])
  )
)
```

**Không có nghĩa “mỗi histogram chỉ chiếm một số byte cố định”**: kích thước sample thay đổi theo bucket populations/schema. Native histogram thường giúp giảm số time series và thuận lợi khi gộp phân phối nhiều instance, nhưng vẫn phải đánh giá độ phân giải, số nhãn và chi phí truy vấn/remote write.

### 2.3. NHCB: native histogram với custom bucket boundaries

NHCB giữ các ranh giới bucket tùy chỉnh kiểu classic nhưng biểu diễn dưới **native histogram sample**. Prometheus có thể **chuyển đổi một classic histogram đã scrape** sang NHCB bằng cấu hình `convert_classic_histograms_to_nhcb: true` ở phiên bản hỗ trợ.

NHCB hữu ích khi muốn giảm số series lưu cục bộ hoặc tăng tính nguyên tử của histogram mà exporter **chưa xuất native exponential buckets**. Nó không tự làm các bucket classic trở nên mịn hơn: phân phối vẫn chỉ biết độ chính xác theo các ranh giới gốc. Những NHCB có ranh giới custom khác nhau **không tự gộp hoàn hảo** như native exponential cùng schema; cần chú ý tính tương thích giữa nhiều instance khi aggregate.

| Thuộc tính | Classic histogram | Native exponential histogram | NHCB |
|---|---|---|---|
| Dạng dữ liệu lưu | Nhiều float series `_bucket`/`_sum`/`_count` | Một histogram series với sample chứa buckets | Một histogram series với custom buckets |
| Truy vấn p95 | `histogram_quantile` trên `rate(_bucket)` có `le` | `histogram_quantile` trên `rate(metric)` | `histogram_quantile` trên `rate(metric)` |
| Ranh giới bucket | Do instrumentation quy định | Theo exponential schema/độ phân giải | Giữ ranh giới tùy chỉnh từ nguồn |
| Hỗ trợ của exporter | Rộng rãi | Phải xuất native trong định dạng phù hợp | Có thể convert tại scraper từ classic |
| Rủi ro migration | Nhiều series; cần bảo trì các bucket | Cần tương thích sender/scraper/storage/query | Cần kiểm tra cấu hình convert, kỹ thuật aggregate và phiên bản |

**Điểm mấu chốt:** classic histogram và native histogram là **hai dạng sample khác nhau**. Không thể giả định PromQL viết cho `_bucket` sẽ tự làm việc với histogram sample tên gốc, hay ngược lại.

## 3. Tính năng thay đổi theo phiên bản Prometheus

Không nên lấy một lệnh copy từ bài viết cũ rồi áp vào mọi phiên bản. Native histogram đã trải qua quá trình chuyển từ experimental feature flag sang cấu hình scrape chính thức.

| Phiên bản Prometheus | Trạng thái / cơ chế bật native histogram scrape | Điều cần tránh |
|---|---|---|
| **Trước 2.40** | Chưa có khả năng native histogram của Prometheus Server theo đặc tả hiện tại | Không áp dụng cấu hình/cờ chỉ có ở phiên bản sau |
| **2.40–2.55** | Native histogram còn ở giai đoạn thử nghiệm, bật bằng `--enable-feature=native-histograms` | Không giả định có `scrape_native_histograms` per-job |
| **3.0–3.7** | Giai đoạn chuyển tiếp vẫn dùng feature flag `--enable-feature=native-histograms`; kiểm tra cấu hình tương ứng chính xác với minor version | Không copy các khóa scrape được bổ sung về sau rồi coi là hợp lệ |
| **3.8** | Native histogram **ổn định**; có thể bật ở `global` hoặc từng `scrape_configs` bằng `scrape_native_histograms: true`. Flag cũ còn tác dụng chuyển tiếp bằng cách đặt mặc định bật | Không dựa vào flag khi muốn kiểm soát rõ target nào nhận native |
| **3.9+ (dòng 3.x)** | Dùng `scrape_native_histograms: true` rõ ràng; `--enable-feature=native-histograms` là **no-op** | Không dùng mỗi feature flag để kỳ vọng native sẽ được ingest |

**Đối với Prometheus 4.x trong tương lai:** tài liệu đặc tả nêu dự kiến giá trị mặc định của việc scrape native và gửi native qua remote write đổi sang `true`. Vì mặc định có thể đổi theo major version, **kiểm tra tài liệu đúng phiên bản đang cài**, không dùng bảng 3.x để suy đoán cho 4.x.

Trên môi trường thật, bắt đầu bằng:

```bash
prometheus --version
promtool --version
promtool check config prometheus.yml
```

Ghi lại cả **phiên bản Prometheus Server**, **phiên bản client/exporter**, **kiểu exposition thực tế**, và **khả năng của remote storage**. Chỉ số phiên bản Prometheus cao không chứng minh exporter hỗ trợ native.

## 4. Các điều kiện để một scrape thật sự ingest native histogram

Cần phân biệt **bật tính năng** và **nhận được dữ liệu**. Một luồng native histogram hoạt động chỉ khi đồng thời:

1. **Ứng dụng/client library có instrument histogram native** và đang thực sự công bố dữ liệu native, không chỉ classic buckets hoặc Summary.
2. **Exporter/HTTP endpoint có thể trả native histogram trong định dạng được hỗ trợ**, và Prometheus thương lượng thành công định dạng ấy.
3. **Prometheus đủ phiên bản và đã bật ingest native cho scrape job** (hoặc global default trong phiên bản hỗ trợ).
4. **TSDB tiếp nhận và lưu mẫu**, không bị lỗi parse/schema/giới hạn bucket hoặc filtering làm mất series.
5. Nếu dùng **remote write / backend truy vấn tập trung**, cả bên gửi và backend phải chấp nhận native và có cấu hình tương thích.

```mermaid
flowchart LR
    APP["Client library<br/>observe duration"] --> EXP["Exporter /metrics<br/>classic, native hoặc cả hai"]
    EXP -->|"HTTP Content Negotiation"| SCRAPE["Prometheus scrape<br/>scrape_native_histograms"]
    SCRAPE -->|"parse + bucket checks"| TSDB["TSDB / WAL<br/>histogram samples"]
    TSDB --> QUERY["PromQL, rules<br/>histogram_quantile"]
    TSDB --> RW["remote_write<br/>send_native_histograms"]
    RW --> REM["Remote receiver + storage<br/>cần hỗ trợ native"]
```

**Tại sao `curl /metrics` chưa đủ?** Một lệnh `curl` thông thường thường nhận **text exposition**, nơi classic `_bucket` dễ đọc; native histogram có thể chỉ được exporter truyền khi client đề nghị định dạng Protobuf. Vì vậy việc không thấy mẫu native ở output text **không chứng minh** exporter không thể xuất native.

Ngược lại, có `# TYPE some_metric histogram` và các `_bucket` trong text chỉ xác nhận **classic representation** đang có; không chứng minh target cũng xuất native representation.

## 5. Content negotiation: `scrape_protocols` và `PrometheusProto`

Prometheus gửi HTTP `Accept` để thương lượng exposition format. Đối với native histogram trong đường scrape mô tả ở đây, **`PrometheusProto`** là định dạng cần thiết để nhận native parts; OpenMetrics 1.x text không phải định dạng truyền native của đường này.

Khi dùng phiên bản 3.8+ và bật `scrape_native_histograms: true` mà **không tùy chỉnh `scrape_protocols`**, Prometheus sẽ **ưu tiên `PrometheusProto`** trong thứ tự thương lượng, rồi mới thử các định dạng text. Đây thường là lựa chọn đơn giản nhất.

Một cấu hình chủ động (khi đã kiểm chứng exporter hỗ trợ Protobuf):

```yaml
scrape_configs:
  - job_name: checkout_native
    scrape_native_histograms: true
    scrape_protocols:
      - PrometheusProto
      - OpenMetricsText1.0.0
      - PrometheusText0.0.4
    static_configs:
      - targets: ["checkout-exporter:8080"]
```

**Lưu ý:** danh sách trên chỉ minh họa cách ưu tiên, không cần thiết nếu default phù hợp. Các giá trị protocol **phân biệt chữ hoa/chữ thường** và tập giá trị cụ thể phụ thuộc phiên bản. Nếu chính bạn cấu hình `scrape_protocols` nhưng **loại bỏ `PrometheusProto`**, thì dù `scrape_native_histograms: true`, Prometheus vẫn có thể chỉ nhận classic data qua text.

Nếu exporter **không hỗ trợ protobuf**, Prometheus có thể thương lượng/fallback sang text và tiếp tục scrape **classic histograms** khi endpoint có xuất classic. `up=1` lúc này chứng minh HTTP scrape thành công, **không chứng minh native đã được nhận**.

`fallback_scrape_protocol` là cấu hình dự phòng khi response có Content-Type trống/không hợp lệ; nó **không chuyển** một response text classic thành histogram native. Đừng ép `fallback_scrape_protocol: PrometheusProto` khi payload thực tế chỉ là text.

### Trade-off về hiệu năng

Việc ưu tiên protobuf có thể thay đổi tải encode/decode của exporter và scraper so với text. Theo đặc tả Prometheus, trong một số triển khai đường protobuf thậm chí **tốn tài nguyên hơn đường text**, dù native histogram tiết kiệm số series. Đừng chỉ nhìn `prometheus_tsdb_head_series`: đo thêm `scrape_duration_seconds`, `scrape_samples_scraped`, CPU, RAM, bytes HTTP và áp lực TSDB/remote_write trước và sau migration.

## 6. Cấu hình chuẩn Prometheus 3.8+ theo từng job

Thay vì bật native cho mọi target ngay, nên **bật từng job** để xác minh exporter và bảo toàn các dashboard đang dùng classic histogram.

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]

  - job_name: checkout_native
    metrics_path: /metrics
    scrape_native_histograms: true
    static_configs:
      - targets: ["checkout-exporter:8080"]
```

**Giả định:** `checkout-exporter:8080` là endpoint trong mạng mà Prometheus có thể kết nối, có native histogram đã instrument và hỗ trợ cách trao đổi phù hợp. Với cấu hình trên, Prometheus **được phép** ingest native samples từ job `checkout_native`; nếu exporter chỉ có classic, việc bật này không tự tạo native histogram.

Để thử song song cùng metric name khi exporter **xuất cả hai dạng**:

```yaml
scrape_configs:
  - job_name: checkout_migration
    scrape_native_histograms: true
    always_scrape_classic_histograms: true
    static_configs:
      - targets: ["checkout-exporter:8080"]
```

Trong migration, cùng metric family có thể sinh cả:

- **Native sample:** `checkout_request_duration_seconds{...}`.
- **Classic float series:** `checkout_request_duration_seconds_bucket{le="..."}`, `_sum` và `_count`.

Không có xung đột tên giữa classic `_bucket`/`_sum`/`_count` và native metric tên gốc; nhưng **bộ dữ liệu tăng**, các query tổng hợp phải chọn **một trong hai biểu diễn**, tránh cộng đôi cùng tập quan sát.

Mặc định `always_scrape_classic_histograms: false`: khi một histogram thực sự được exporter xuất **cả native và classic**, nếu native ingest được thì **ưu tiên native**, không giữ classic parts cho histogram đó. Nhưng histogram nào **chỉ có classic** vẫn được scrape ở dạng classic. Một cấu hình migration vì thế nên bắt đầu bằng giữ cả hai, cập nhật dashboards/rules, rồi mới cân nhắc bỏ classic.

### Global hay per-job?

Nếu toàn bộ exporter đều đã được kiểm chứng tương thích, có thể đặt:

```yaml
global:
  scrape_native_histograms: true

scrape_configs:
  - job_name: legacy_exporter
    scrape_native_histograms: false
    static_configs:
      - targets: ["legacy-exporter:8080"]

  - job_name: modern_exporter
    static_configs:
      - targets: ["modern-exporter:8080"]
```

**Ưu tiên per-job trong giai đoạn chuyển đổi** để một exporter chưa tương thích không vô tình nhận chính sách chung. `scrape_native_histograms` có ý nghĩa ở cả `global` và `scrape_configs` trong phiên bản hỗ trợ; per-job có thể ghi đè default global.

## 7. Ba kiểu exporter và cách lựa chọn cấu hình

| Khả năng exporter/định dạng scrape | `scrape_native_histograms` | `always_scrape_classic_histograms` | Dữ liệu mong đợi khi chưa bật NHCB conversion |
|---|---|---|---|
| **Classic-only**, chỉ có `_bucket`/`_sum`/`_count` | `false` hoặc `true` | Bất kỳ | **Classic**; không tự có native |
| **Native-only**, hỗ trợ Protobuf và đúng schema | `true` | Bất kỳ | **Native**; không có classic buckets thực chất để giữ |
| **Native-only** nhưng native scrape **tắt** | `false` | Bất kỳ | Native parts bị bỏ qua; có thể chỉ thấy classic biểu diễn nghèo nàn `+Inf` hoặc không đủ histogram hữu dụng |
| **Dual-exposition** (cả native và classic) | `false` | Bất kỳ | **Classic** (native bị bỏ qua) |
| **Dual-exposition** | `true` | `false` | **Native**, classic parts không được ingest cho histogram dual |
| **Dual-exposition** | `true` | `true` | **Native + classic** song song |
| **Dual-exposition** nhưng thương lượng chỉ ra text không có native | `true` | Bất kỳ | **Classic** nếu exporter trả classic ở format đó |

**Điểm cần cảnh giác:** một exporter có thể có cả metrics classic-only, native-only và dual cùng lúc. Do đó không thể chỉ nhìn một metric để kết luận **toàn bộ target** đã chuyển sang native. Bảng này áp dụng theo **histogram family thực sự xuất ra**, không theo nhãn “exporter hỗ trợ native” chung chung.

## 8. Khi đích chỉ có classic: chuyển thành NHCB

Trong các phiên bản có hỗ trợ (đặc biệt 3.8+), `convert_classic_histograms_to_nhcb` cho phép Prometheus **chuyển classic histogram đã scrape thành native histogram với ranh giới bucket tùy chỉnh** tại bước ingest.

```yaml
scrape_configs:
  - job_name: checkout_classic_to_nhcb
    scrape_native_histograms: true
    convert_classic_histograms_to_nhcb: true
    always_scrape_classic_histograms: true
    static_configs:
      - targets: ["classic-checkout:8080"]
```

Với một histogram **chỉ được xuất classic**, cấu hình trên cho phép giữ **cả NHCB lẫn classic** trong giai đoạn chuyển đổi. Khi đã kiểm thử xong, có thể đổi `always_scrape_classic_histograms` sang `false` để chỉ ingest bản NHCB, nếu không còn query/rule nào phụ thuộc `_bucket`.

**Những điều kiện không được bỏ qua:**

- NHCB **không phải** native histogram exponential bins do client phát trực tiếp; độ chính xác vẫn bị giới hạn bởi classic bucket boundaries ở nguồn.
- Nếu exporter **đã có native parts** và `scrape_native_histograms: true`, Prometheus ưu tiên native thực, **không tạo thêm NHCB** gây va chạm với nó. `always_scrape_classic_histograms` quyết định có ingest thêm classic hay không.
- Chỉ bật conversion ở scrape job khi xác nhận các consumers/remote backend chấp nhận histogram samples. Việc giữ classic tạm thời có chi phí series/sample; cần thời hạn kết thúc migration.
- Những tập classic buckets không đồng nhất giữa các instance có thể khiến NHCB khó được gộp đúng nghĩa. Kiểm tra ranh giới bucket giữa replicas khi viết `sum by(...)`.

Ví dụ: nếu một client cũ chỉ có bucket `0.1`, `0.3`, `1`, `+Inf`, NHCB không thể tái tạo chính xác độ trễ mỗi request hay tạo độ phân giải vô hạn ở khoảng `0.3–1`.

## 9. Giới hạn bucket và độ phân giải

Histogram native dùng nhiều buckets có thể tốn bộ nhớ, CPU, TSDB và băng thông truyền. Prometheus có các lựa chọn kiểm soát:

```yaml
scrape_configs:
  - job_name: checkout_native_bounded
    scrape_native_histograms: true
    native_histogram_bucket_limit: 200
    native_histogram_min_bucket_factor: 1.1
    static_configs:
      - targets: ["checkout-exporter:8080"]
```

| Khóa cấu hình | Ý nghĩa | Cần lưu ý |
|---|---|---|
| `native_histogram_bucket_limit` | Giới hạn tổng số buckets âm và dương trong **một native histogram** khi scrape; `0` là không giới hạn | Prometheus có thể **giảm độ phân giải** để vào giới hạn; nếu không thể đáp ứng, scrape bị lỗi |
| `native_histogram_min_bucket_factor` | Ngưỡng tối thiểu cho hệ số tăng trưởng giữa các buckets | Giúp hạn chế schema quá mịn; việc hạ resolution làm mất chi tiết phân phối |
| `scrape_protocols` | Thứ tự thương lượng format | Bỏ `PrometheusProto` có thể khiến histogram native không được nhận |
| `sample_limit` / `body_size_limit` | Ngân sách samples và HTTP body | Cần đánh giá chi phí thật khi chuyển classic ↔ native; các giới hạn có thể làm scrape fail |
| `scrape_interval` / `scrape_timeout` | Tần suất và timeout HTTP scrape | Đo tải và độ trễ exporter; thay đổi tùy tiện sẽ ảnh hưởng dữ liệu PromQL/rules |

Giá trị `200` buckets và `1.1` factor chỉ là **ví dụ để học**, không phải preset tối ưu. Độ phân giải histogram phải dựa trên SLO thực tế, chiều dài đuôi phân phối, lưu lượng, số target, scrape interval và giới hạn memory/TSDB/backend. Nếu truy vấn cần đo chính xác tỷ lệ request ≤ 300ms, việc hạ độ phân giải có thể tác động tới sai số của ước lượng.

Trước khi bật giới hạn trên phiên bản cũ, **chạy `promtool check config` bằng `promtool` cùng phiên bản với Server**: không phải mọi bản 2.x/3.x đều có đầy đủ các khóa. Không tự ý sửa exporter để bù đắp một lỗi do parser không hỗ trợ schema.

## 10. PromQL: kiểm chứng đúng sample type đã ingest

Giả sử exporter sinh tên `checkout_request_duration_seconds` theo labels `route`, `job` và `instance`.

### 10.1. Truy vấn native histogram

```promql
# Instant vector native histogram, nếu có sample native tại thời điểm truy vấn.
checkout_request_duration_seconds{job="checkout_native"}
```

```promql
# Số request mỗi giây dựa trên native histogram samples.
sum by (route) (
  histogram_count(rate(checkout_request_duration_seconds{job="checkout_native"}[5m]))
)
```

```promql
# Trung bình thời gian xử lý (giây) theo route.
sum by (route) (
  histogram_sum(rate(checkout_request_duration_seconds{job="checkout_native"}[5m]))
)
/
sum by (route) (
  histogram_count(rate(checkout_request_duration_seconds{job="checkout_native"}[5m]))
)
```

```promql
# p95 theo route: gộp các histogram giữa instances trước, tính quantile sau.
histogram_quantile(
  0.95,
  sum by (route) (
    rate(checkout_request_duration_seconds{job="checkout_native"}[5m])
  )
)
```

Lưu ý:

- Hàm `rate()` xử lý counter histogram trong cửa sổ, bao gồm các trường hợp reset; bản chất counter/gauge histogram và khả năng merge schema vẫn phải hợp lệ.
- Hàm `histogram_count()` và `histogram_sum()` xử lý histogram samples, không phải biểu thức classic `_count`/`_sum`.
- Nếu sau migration trong **cùng một series và cùng cửa sổ** có lẫn float samples với histogram samples, một số hàm range như `rate()` sẽ **bỏ series kết quả và phát warning**, thay vì âm thầm tạo phân phối sai. Nên kiểm tra API warnings và các đoạn chuyển đổi.
- Khi `rate(...)` không có đủ mẫu trong `[5m]`, kết quả có thể trống; cần xem scrape interval, traffic và thời điểm rollout.

### 10.2. Truy vấn classic để đối chiếu

```promql
# Số request/giây từ classic histogram.
sum by (route) (
  rate(checkout_request_duration_seconds_count{job="checkout_migration"}[5m])
)
```

```promql
# p95 classic: bắt buộc giữ nhãn le khi sum buckets.
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(checkout_request_duration_seconds_bucket{job="checkout_migration"}[5m])
  )
)
```

Để so sánh trực tiếp trong migration, hãy chạy **hai truy vấn độc lập** trên cùng `job`/`route`/phạm vi thời gian khi `always_scrape_classic_histograms: true` và exporter thực sự xuất cả hai. Chênh lệch nhỏ của p95 có thể đến từ độ phân giải buckets khác nhau; chênh lệch lớn cần điều tra schema, nhãn, thiếu dữ liệu, reset hoặc sự khác nhau ở exporter.

**Tránh:** `sum(rate(metric_bucket[5m]))` rồi cộng thêm `histogram_count(rate(metric[5m]))` để tính thông lượng. Nếu hai biểu diễn cùng nguồn, phép cộng này **đếm hai lần cùng request**.

## 11. Kiểm tra exporter, negotiated protocol và kết quả ingest

Không dùng mỗi `up` để kết luận. Một lần scrape HTTP thành công nhưng chỉ ingest classic là trạng thái **hợp lệ** nếu exporter không hỗ trợ native hoặc đã fallback về text.

### Bước 1 — Xác minh phiên bản và cấu hình thực sự đang chạy

```bash
prometheus --version
promtool check config prometheus.yml
```

Sau khi thay YAML, reload Prometheus theo phương thức triển khai, rồi xem:

```promql
prometheus_config_last_reload_successful
```

Xác minh target `checkout_native` trên **Status → Targets**, đối chiếu scrape URL và các tham số timeout/auth/TLS. `up{job="checkout_native"} == 1` chỉ cho biết lần HTTP scrape thành công, **không phải bằng chứng có native histogram**.

### Bước 2 — Kiểm tra khả năng HTTP của exporter

Trong lab, có thể hỏi exporter những định dạng nó hỗ trợ:

```bash
# Kiểm tra text exposition (dễ đọc classic series).
curl -fsS http://checkout-exporter:8080/metrics

# Yêu cầu Protobuf exposition và xem Content-Type trả về.
# Nội dung protobuf là binary: chỉ xem HTTP headers, không cố đọc như text.
curl -sS -D - -o /dev/null \
  -H 'Accept: application/vnd.google.protobuf;proto=io.prometheus.client.MetricFamily;encoding=delimited' \
  http://checkout-exporter:8080/metrics
```

Địa chỉ exporter là placeholder; thay bằng endpoint mà **Prometheus Server thực sự truy cập được**. Nếu exporter trả Content-Type text dù client hỏi protobuf, khả năng trao đổi native parts qua đường này **chưa được xác nhận**. Nếu Content-Type là protobuf, bạn vẫn cần xác minh **payload có native histogram thật**, không phải chỉ classic được encode bằng protobuf.

Trong môi trường có proxy/auth, kiểm tra từ **cùng network namespace, TLS CA và credential** như Prometheus. Đừng bật `insecure_skip_verify` để vượt qua lỗi certificate và đừng đặt bearer token trong URL query.

### Bước 3 — Xác minh sample histogram trong query/API

Truy vấn:

```promql
checkout_request_duration_seconds{job="checkout_native"}
```

Kiểm tra Prometheus Expression Browser hoặc query API:

```bash
curl -fsSG \
  --data-urlencode 'query=checkout_request_duration_seconds{job="checkout_native"}' \
  http://127.0.0.1:9090/api/v1/query
```

Khi API trả vector có native histogram sample, biểu diễn JSON có trường dữ liệu **`histogram`** thay vì chỉ `value` float. Kiểm tra response, query warnings và thời điểm sample. Ngược lại, `checkout_request_duration_seconds_bucket` là dấu hiệu classic buckets còn được ingest. Dạng hiển thị chính xác phụ thuộc phiên bản UI/API và nơi đang query (Prometheus Server hay backend).

**Kiểm tra mạnh nhất:** query `histogram_count(rate(...[5m]))` và `histogram_quantile(..., sum by (...)(rate(...[5m])))` có kết quả theo route mong đợi trong khoảng thời gian đủ dài. Nếu chỉ thấy classic `_bucket`, cần quay lại các bước khả năng exporter và protocol.

### Bước 4 — Theo dõi scrape/TSDB

```promql
up{job="checkout_native"}
```

```promql
scrape_duration_seconds{job="checkout_native"}
```

```promql
scrape_samples_scraped{job="checkout_native"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout_native"}
```

```promql
prometheus_tsdb_head_series
```

Các chỉ số này giúp đánh giá scrape hoạt động và thay đổi về số series, nhưng **không tự nói bao nhiêu histogram sample thực sự là native**. Native có thể giảm series count dù sample payload và tài nguyên parse biến động. Quan sát cả CPU/RAM, WAL, query duration, remote write backlog và storage sizing khi rollout.

## 12. Remote Write: local ingest được chưa chắc backend cũng có

Nếu Prometheus vừa lưu local TSDB vừa gửi metrics đến hệ thống trung tâm, cần kiểm tra riêng đường **remote_write**. Với remote write v1 message type phổ biến:

```yaml
remote_write:
  - name: central_metrics
    url: https://metrics.example.internal/api/v1/push
    send_native_histograms: true
```

Endpoint ở đây là ví dụ; dùng đúng URL, TLS và auth của backend thật. `send_native_histograms: true` cho phép gửi native histograms khi dùng message `prometheus.WriteRequest`, nhưng **không tạo native histograms từ classic** và không sửa được backend không hỗ trợ loại sample này.

Nếu cấu hình `protobuf_message: io.prometheus.write.v2.Request` (Remote Write 2.0), cấu hình `send_native_histograms` trở thành **no-op** vì message v2 luôn gửi native; vẫn phải xác minh receiver hỗ trợ v2 trước khi đổi protocol. Gửi đến một receiver không tương thích có thể khiến series bị bỏ qua/từ chối hoặc pipeline sinh lỗi; không dùng `up=1` ở target để xác nhận dữ liệu đã tới remote.

Quan sát `prometheus_remote_storage_samples_pending`, failed/retried totals, sent timestamp và log của sender/receiver. So sánh query native histogram **tại local Prometheus** và **tại backend/Grafana trung tâm** trên cùng khoảng thời gian. Nếu local có dữ liệu nhưng remote không có, vấn đề nhiều khả năng thuộc **remote_write/receiver/query backend**, không phải URL scrape.

Các downstream như federation, recording rules, Grafana, TSDB remote hoặc query federation cũng cần hỗ trợ histogram samples. Không mọi giao thức/định dạng của môi trường quan sát đều vận chuyển native tự động.

## 13. Sự cố thường gặp và cách khoanh vùng

| Hiện tượng | Nguyên nhân có thể | Kiểm tra/khắc phục |
|---|---|---|
| `promtool check config` báo khóa không tồn tại | Prometheus/`promtool` quá cũ so với `scrape_native_histograms` hoặc khóa tuning | Đối chiếu `--version`; dùng cú pháp đúng minor version hoặc nâng cấp có kế hoạch |
| Đã bật `--enable-feature=native-histograms` ở 3.9+ nhưng không thấy native | Feature flag đã no-op | Đặt `scrape_native_histograms: true` trong `global` hoặc job |
| `up=1` nhưng chỉ có `_bucket` | Exporter classic-only, scrape flag tắt, hoặc negotiation chỉ dùng text | Kiểm tra exporter, Content-Type và `scrape_protocols` có `PrometheusProto` |
| `up=1` nhưng metric native trống | Native chưa instrument/không có observations, sai selector hoặc exporter chưa xuất | Query tên gốc, xem dữ liệu exporter và khoảng thời gian có lưu lượng |
| `up=0` sau khi bật native | Exporter/proxy xử lý protobuf lỗi, parse/schema không hỗ trợ, giới hạn bucket | Xem `lastError` trong Targets, logs, Content-Type và giới hạn; tạm quay về config cũ |
| Classic `_bucket` biến mất sau bật native | Exporter dual và mặc định chỉ ingest native | Bật tạm `always_scrape_classic_histograms: true`, cập nhật rules/dashboards |
| Classic-only nhưng muốn ít time series | Chưa có native ở client | Cân nhắc `convert_classic_histograms_to_nhcb` khi phiên bản hỗ trợ, thử trong lab |
| `histogram_quantile()` trả rỗng | Query classic dùng sai selector, thiếu dữ liệu/cửa sổ, histogram type khác mong đợi | So tên gốc vs `_bucket`; kiểm tra `rate` và API histogram samples |
| Query range có warning hoặc ngắt đoạn ngay lúc migration | Lẫn float và histogram samples trong range của một series | Kiểm tra warnings, truy vấn phạm vi trước/sau migration, tránh làm SLO sai |
| p95 ở hai môi trường khác nhau | Schema/buckets khác, thiếu labels, window không cùng, backend chưa native | So local và remote, số request, instance labels và interval |
| Local có native nhưng remote mất | `send_native_histograms` chưa bật với v1, receiver không hỗ trợ, queue lỗi | Kiểm tra remote write protocol, backend docs, errors/queue và query receiver |
| RAM/CPU tăng sau bật | Protobuf parsing hoặc độ phân giải/số buckets quá lớn | Đo tải trước/sau, xem `native_histogram_bucket_limit` và `native_histogram_min_bucket_factor` |

**Không sửa mọi lỗi bằng `sample_limit` hay `metric_relabel_configs`.** Nếu parser không đọc được exposition hoặc exporter không có native data, lọc samples sau scrape không thể “biến” classic thành native (ngoại trừ tính năng NHCB conversion chuyên biệt được thiết kế cho việc đó). Nếu TSDB đang lưu nhiều classic series, thay đổi cấu hình chỉ ảnh hưởng **samples về sau**; lịch sử cũ không tự chuyển đổi.

## 14. Quy trình migration có kiểm soát

Một rollout production nên thực hiện **theo từng job hoặc từng cụm exporter**:

1. **Kiểm kê phiên bản:** Prometheus, exporter/client library, remote write receiver, Grafana/query backend. Ghi rõ exporter thuộc classic-only, native-only hay dual.
2. **Chọn chỉ số pilot:** một histogram độ trễ có SLO rõ, số route/instance đủ để so sánh; đừng bắt đầu với metric có nhãn `request_id` hoặc cardinality cao bất thường.
3. **Kiểm tra baseline:** lưu lại p95/p99, `rate(_count)`, `_bucket`, số series, scrape duration, CPU/RAM, remote write pending và tài nguyên backend.
4. **Bật per-job:** `scrape_native_histograms: true`; nếu exporter dual, bật `always_scrape_classic_histograms: true` trong giai đoạn kiểm chứng.
5. **Xác minh protocol và dữ liệu:** scrape URL, Content-Type, query API trả native histogram, các biểu thức `histogram_count(rate(...))` và `histogram_quantile(... rate(...))`.
6. **Đối chiếu dashboards/rules:** chuyển PromQL từ `_bucket` sang histogram sample tên gốc. Thử cảnh báo trên dữ liệu thật, tính cả lưu lượng thấp và lúc counter reset.
7. **Xác minh downstream:** local TSDB, remote write, remote storage, Grafana và ruler. Không xóa classic cho đến khi đường mới thực sự hoạt động.
8. **Đo chi phí:** series count có giảm không; bytes/sample, CPU scraper, WAL, query latency và băng thông/ingest remote có tăng không.
9. **Kết thúc migration:** tắt `always_scrape_classic_histograms` trên các job dual chỉ khi consumer đã chuyển; ghi lại quyết định về retention và cách truy vấn lịch sử classic/native.
10. **Có phương án rollback:** nếu exporter hoặc parser lỗi, tắt `scrape_native_histograms` hoặc quay về bộ config đã được kiểm tra, giữ dữ liệu classic trong giai đoạn rollback phù hợp.

**Đừng trông chờ retroactive conversion:** dữ liệu lịch sử trong TSDB và remote storage có thể đã được lưu dưới dạng classic. Việc bật native hay NHCB hôm nay không tự chuyển những blocks cũ sang định dạng mới.

## 15. Bài thực hành: xác minh ba loại target

### Chuẩn bị

Cần một Prometheus **3.8+** (hoặc phiên bản mới hơn đã xác minh có các khóa cấu hình dưới đây), `promtool` cùng phiên bản, một target classic-only và một target dual/native có khả năng xuất Prometheus Protobuf, cộng quyền xem Targets, PromQL và logs. Chỉ sử dụng môi trường lab. Các hostname và metric name bên dưới là minh họa, thay bằng những target thật.

### Phần A — Khởi tạo và kiểm tra cấu hình

Sử dụng:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: classic_only
    static_configs:
      - targets: ["legacy-metrics:8080"]

  - job_name: native_pilot
    scrape_native_histograms: true
    always_scrape_classic_histograms: true
    static_configs:
      - targets: ["native-metrics:8080"]
```

1. Chạy `promtool check config prometheus.yml`.
2. Reload theo quy trình vận hành, xác minh `prometheus_config_last_reload_successful == 1`.
3. Mở Targets, kiểm tra `up` của từng job bằng PromQL. Nếu chưa UP, sửa DNS, auth, TLS hoặc exporter trước khi điều tra histogram type.
4. Kiểm tra `native_pilot` có trả histogram sample tên gốc qua query API và `classic_only` có `_bucket`.

### Phần B — So sánh query classic và native

Với metric `checkout_request_duration_seconds` có thật trong lab:

```promql
# Classic p95.
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(checkout_request_duration_seconds_bucket[5m])
  )
)
```

```promql
# Native p95.
histogram_quantile(
  0.95,
  sum by (route) (
    rate(checkout_request_duration_seconds[5m])
  )
)
```

Để so sánh công bằng, thêm matcher `job="native_pilot"` ở cả hai truy vấn khi endpoint dual đang được scrape trong mode giữ cả hai. Chạy thêm `histogram_count(rate(checkout_request_duration_seconds{job="native_pilot"}[5m]))`; nếu kết quả trống, kiểm tra native sample và protocol. Không kết luận sai chỉ từ việc p95 native lệch vài phần trăm so với classic vì cách ước lượng khác nhau.

### Phần C — Kiểm tra migration và fallback

1. Trên job dual, lần lượt đặt `always_scrape_classic_histograms: true` rồi `false`; quan sát classic `_bucket` có còn trong **dữ liệu mới** không. Nhớ rằng instant query có thể vẫn hiển thị series cũ trong thời gian lookback cho tới khi stale.
2. Với exporter classic-only, bật `scrape_native_histograms: true` nhưng giữ `convert_classic_histograms_to_nhcb: false`; xác minh vẫn chỉ có classic khi không có native parts.
3. Bật `convert_classic_histograms_to_nhcb: true` và `always_scrape_classic_histograms: true` cho job classic-only nếu phiên bản hỗ trợ; xem query API có NHCB và classic song song hay không.
4. Trong lab có receiver native-compatible, cấu hình `remote_write.send_native_histograms: true` khi dùng message v1; đối chiếu native query local với remote.
5. Theo dõi scrape duration, TSDB head series, CPU/RAM, queue remote write và ghi lại tác động. Không cố nâng bucket_limit thật cao chỉ để làm mất lỗi mà chưa hiểu nguyên nhân.

### Câu hỏi tự đánh giá

1. **Đã bật `scrape_native_histograms: true` nhưng exporter chỉ xuất classic thì có native exponential histogram không?** Không. Chỉ có classic, trừ khi dùng NHCB conversion thì có thể tạo NHCB.
2. **Từ Prometheus 3.9 chỉ thêm `--enable-feature=native-histograms` đã đủ chưa?** Chưa; flag này không còn tác dụng, phải cấu hình scrape.
3. **Tại sao `up=1` nhưng truy vấn `histogram_count(rate(metric[5m]))` trống?** Vì HTTP scrape có thể thành công nhưng chưa ingest histogram sample native, hoặc dữ liệu/cửa sổ/query không phù hợp.
4. **Khi dual histogram và `always_scrape_classic_histograms: true`, có nên cộng cả `_count` classic với `histogram_count()` native không?** Không; thường là cùng observations nên sẽ đếm đôi.
5. **Nếu exporter không hỗ trợ `PrometheusProto`, bật native scrape có giúp không?** Không đủ; Prometheus có thể fallback sang text classic và không nhận native parts.
6. **NHCB có cho phép suy ra chính xác p99 ngoài các bucket ranh giới ban đầu không?** Không; độ phân giải bị ràng buộc bởi classic histogram gốc.

## 16. Tài liệu tham khảo chính thức

- [Prometheus — Native Histograms specification](https://prometheus.io/docs/specs/native_histograms/): trạng thái theo phiên bản, định dạng exposition, cách ingest dual/native, NHCB và remote write.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_native_histograms`, `scrape_protocols`, `always_scrape_classic_histograms`, `convert_classic_histograms_to_nhcb`, bucket limits và `remote_write`.
- [Prometheus — Migration guide](https://prometheus.io/docs/prometheus/latest/migration/): thay đổi tính năng và tên khóa cấu hình trên dòng 3.x, bao gồm hành vi flag từ 3.9.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic/native histograms, ước lượng quantile và tính tỷ lệ SLO.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()`, `histogram_quantile()`, `histogram_sum()` và `histogram_count()`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): response query có histogram samples và warnings.
- [Prometheus — Remote Write](https://prometheus.io/docs/specs/remote_write_spec_2_0/): tương thích khi truyền histogram samples đến nơi nhận.

**Ghi nhớ:** Thu thập native histogram phải kiểm tra **đủ bốn lớp**: phiên bản Prometheus, cấu hình scrape, exporter/định dạng Protobuf và TSDB/query; nếu có remote storage thì phải thêm lớp receiver. Trong Prometheus 3.8+ dùng `scrape_native_histograms: true` một cách chủ động; trong migration giữ classic bằng `always_scrape_classic_histograms: true` khi cần; với exporter classic-only có thể cân nhắc NHCB conversion. Chỉ kết luận đã chuyển sang native sau khi **query thực tế cho thấy histogram sample và các PromQL SLO hoạt động**, không dựa riêng vào `up` hoặc trạng thái reload.
