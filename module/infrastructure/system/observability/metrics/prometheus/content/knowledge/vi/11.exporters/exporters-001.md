# Exporter là gì và khi nào cần thay vì gắn phép đo trực tiếp vào ứng dụng

## Mục tiêu bài học

Trong chương **Exporter** của module **OBSERVABILITY_METRICS_PROMETHEUS**, chúng ta cần giải quyết một câu hỏi thiết kế thường gặp: *muốn đưa số liệu của một hệ thống vào Prometheus thì sửa ứng dụng để phát metrics, hay triển khai một exporter ở bên cạnh?* Câu trả lời phụ thuộc vào quyền sửa mã nguồn, loại dữ liệu cần quan sát, chi phí vận hành và độ chính xác nghiệp vụ, chứ không chỉ vào việc có sẵn một binary exporter.

Sau bài học, bạn có thể:

1. Mô tả exporter là một **bộ chuyển đổi/giao tiếp dữ liệu đo lường** giữa hệ thống nguồn và định dạng mà Prometheus có thể scrape.
2. Phân biệt **direct instrumentation**, **exporter**, **collector trong exporter**, **service discovery**, **Pushgateway** và **Blackbox Exporter**.
3. Quyết định khi nào dùng client library trong ứng dụng, khi nào dùng exporter có sẵn, khi nào phải viết custom exporter, và khi nào kết hợp cả hai.
4. Thiết kế cách thu thập đảm bảo đúng ngữ nghĩa Counter, Gauge, Histogram, nhãn, độ mới của dữ liệu và trạng thái nguồn.
5. Cấu hình Prometheus scrape exporter, kiểm tra `up`, metric sức khỏe backend, lỗi thu thập và tác động tới PromQL, recording/alerting rules, TSDB, Grafana.
6. Thực hành xây một exporter tối giản để lấy dữ liệu từ API JSON của dịch vụ cũ mà không sửa mã nguồn dịch vụ đó.

## 1. Exporter là gì?

**Prometheus exporter** là một chương trình hoặc thành phần đọc số liệu từ một hệ thống nguồn rồi **công bố chúng dưới dạng metrics mà Prometheus có thể thu thập**, thường qua HTTP `/metrics`.

Ví dụ một hệ quản trị cơ sở dữ liệu cung cấp thống kê kết nối qua SQL hoặc API quản trị nhưng chưa trực tiếp phát Prometheus metrics. Một exporter có thể kết nối tới database, truy vấn thống kê, chuyển đổi các trường kết quả thành tên metric, nhãn và số đo thích hợp rồi để Prometheus scrape.

```mermaid
flowchart LR
    A["Hệ thống nguồn<br/>API / SQL / SNMP / OS"] -->|"Giao thức nguồn"| B["Exporter<br/>collector + chuyển đổi"]
    B -->|"HTTP /metrics<br/>Prometheus/OpenMetrics"| C["Prometheus scraper"]
    D["Service discovery<br/>target relabeling"] --> C
    C --> E[("TSDB")]
    E --> F["PromQL, recording rules,<br/>alerting rules, Grafana"]
```

Một exporter thực hiện hai trách nhiệm chính:

- **Lấy thông tin từ hệ thống được giám sát:** API, giao thức SQL, trạng thái hệ điều hành, message broker, thiết bị mạng hoặc một endpoint HTTP riêng.
- **Chuyển số liệu sang hợp đồng Prometheus:** các metric có tên rõ, HELP/TYPE phù hợp, giá trị số, label ổn định và một HTTP response có thể parse.

Ví dụ số liệu bên nguồn:

```json
{
  "active_connections": 19,
  "queue_depth": 6,
  "completed_jobs": 2080
}
```

Một exporter có thể tạo ra:

```text
# HELP legacy_active_connections Current active connections.
# TYPE legacy_active_connections gauge
legacy_active_connections{service="checkout"} 19

# HELP legacy_queue_depth Jobs currently waiting.
# TYPE legacy_queue_depth gauge
legacy_queue_depth{service="checkout"} 6

# HELP legacy_completed_jobs_total Total completed jobs since source start.
# TYPE legacy_completed_jobs_total counter
legacy_completed_jobs_total{service="checkout"} 2080
```

Điểm cốt lõi: **exporter không phải Prometheus server**. Nó thường không lưu toàn bộ lịch sử như TSDB, không quyết định vòng đời retention và không tự thực hiện các recording/alerting rules. Prometheus chịu trách nhiệm scrape, lưu samples và chạy PromQL. Một exporter có thể giữ cache vì yêu cầu kỹ thuật, nhưng cache đó không được ngụy trang thành dữ liệu nguồn mới.

### Exporter có nhất thiết là process riêng?

Không phải lúc nào cũng là một executable riêng theo nghĩa triển khai. Một ứng dụng có thể nhúng collector hoặc cung cấp metrics tích hợp; một **exporter độc lập** là mô hình phổ biến khi nguồn không thể sửa. Về mặt lựa chọn kiến trúc, câu hỏi thực chất là: **mã đo lường có nằm trong logic ứng dụng đang chạy hay nằm ở bộ chuyển đổi bên ngoài?**

- **Direct instrumentation:** mã nghiệp vụ hoặc thư viện ngay trong process ghi lại sự kiện, thời lượng và trạng thái rồi công bố metrics.
- **Exporter bên ngoài:** process khác hỏi dữ liệu sẵn có ở nguồn (hoặc đọc hệ điều hành), sau đó chuyển thành định dạng cho Prometheus.

Cả hai có thể cùng hiện diện trong một hệ thống, phục vụ những lớp quan sát khác nhau.

## 2. Direct instrumentation: đo ngay trong ứng dụng

Khi **sở hữu mã nguồn và có thể sửa**, thường nên dùng **Prometheus client library** để đo các sự kiện nghiệp vụ tại đúng vị trí xảy ra.

```mermaid
flowchart LR
    U["Request / công việc"] --> A["Ứng dụng"]
    A --> M["Client library<br/>Counter / Gauge / Histogram"]
    M --> X["HTTP /metrics của ứng dụng"]
    X --> P["Prometheus"]
```

Ví dụ Python sử dụng `prometheus-client`:

```python
from prometheus_client import Counter, Histogram, Gauge

REQUESTS = Counter(
    "checkout_http_requests_total",
    "Total completed checkout HTTP requests.",
    ["route", "code"],
)
DURATION = Histogram(
    "checkout_http_request_duration_seconds",
    "Duration of completed checkout requests in seconds.",
    ["route"],
)
INFLIGHT = Gauge(
    "checkout_inflight_requests",
    "Number of checkout requests currently being processed.",
)

def handle_checkout():
    INFLIGHT.inc()
    try:
        with DURATION.labels(route="/checkout").time():
            # Thực thi logic nghiệp vụ ở đây.
            ...
        REQUESTS.labels(route="/checkout", code="200").inc()
    except Exception:
        REQUESTS.labels(route="/checkout", code="500").inc()
        raise
    finally:
        INFLIGHT.dec()
```

Đây là **đoạn minh họa instrumentation**, chưa phải web server hoàn chỉnh; process phải triển khai HTTP `/metrics` bằng client library hoặc tích hợp framework phù hợp.

Vì instrumentation chạy tại nơi sự kiện xảy ra, nó có thể biết những thông tin bên ngoài khó quan sát được:

- Request vào lúc nào, kết thúc khi nào, thuộc route chuẩn hóa nào và kết quả ra sao.
- Các lần retry nội bộ, lỗi nghiệp vụ, độ trễ từng bước của pipeline.
- Số công việc đang xử lý hoặc queue nội bộ mà một API bên ngoài không lộ.
- Ranh giới transaction, reset Counter và thứ tự sự kiện có ý nghĩa.

Ví dụ yêu cầu “đo p95 thời gian checkout từ lúc handler nhận request tới lúc trả response” nên được instrument ngay bên trong request path hoặc middleware. Một exporter chỉ đọc số liệu tổng hợp qua API quản trị có thể không có đủ dữ liệu để tái tạo histogram của những request đã xảy ra.

### Khi nào direct instrumentation có lợi nhất?

Khi nhóm có quyền sửa mã, sở hữu vòng đời triển khai và cần metrics nghiệp vụ với độ chính xác cao, direct instrumentation thường có ưu thế: không cần thêm process chuyển đổi; các phép đo nằm sát logic; thay đổi tên metric/labels có thể review cùng code; không phải polling một API quản trị riêng.

Dù vậy, direct instrumentation **không tự bảo đảm đúng**. Nhãn có cardinality cao, Counter được cập nhật sai, Histogram có bucket không phù hợp hoặc endpoint `/metrics` quá nặng vẫn gây sự cố. Chất lượng thiết kế số đo vẫn quan trọng.

## 3. Những trường hợp nên dùng exporter

| Bối cảnh | Vì sao exporter phù hợp | Ví dụ |
| --- | --- | --- |
| **Không sở hữu mã nguồn** | Không thể thêm client library hoặc gắn code đo trực tiếp | Thiết bị mạng, database thương mại, appliance |
| **Hệ thống đã có API thống kê** | Có thể chuyển metrics hiện hữu mà không can thiệp luồng nghiệp vụ | SQL server status, Redis INFO, HAProxy stats |
| **Quan sát OS hoặc phần cứng** | Dữ liệu nằm ở kernel, filesystem, sensor, không thuộc một ứng dụng riêng | Node Exporter trên Linux, Windows Exporter |
| **Ứng dụng legacy khó nâng cấp** | Hạn chế rủi ro thay code/phát hành phiên bản mới | Dịch vụ cũ chỉ có HTTP JSON status |
| **Giao thức nguồn không phải HTTP metrics** | Cần dịch SNMP, JMX, SQL, IPMI... sang Prometheus exposition | SNMP Exporter, JMX Exporter |
| **Cần kiểm tra từ ngoài hệ thống** | Không thể tin hoàn toàn metric bên trong ứng dụng để đo tính sẵn sàng từ góc nhìn người dùng | Blackbox Exporter kiểm tra HTTP, TCP, DNS, ICMP |
| **Cần cầu nối tạm trong quá trình chuyển đổi** | Có thể bắt đầu giám sát trước khi đội ứng dụng thêm instrumentation chính thức | Custom exporter cho API thống kê hiện tại |

**Exporter không nhất thiết là lựa chọn tốt hơn cho mọi trường hợp.** Nếu cần đo latency của một bước business transaction không hề được nguồn công bố, exporter không thể tự suy ra sự kiện đó bằng cách hỏi `/health`. Khi có thể đo trực tiếp, nên bổ sung instrumentation trong ứng dụng; exporter có thể tiếp tục giám sát OS/database/đường mạng.

### Những tình huống không nên vội viết exporter mới

1. Ứng dụng **đã có** `/metrics` chuẩn: cấu hình Prometheus scrape trực tiếp, tránh thêm lớp chuyển đổi dư thừa.
2. Có client library phù hợp và mã nguồn do nhóm quản lý: ưu tiên instrumentation trực tiếp cho business metrics.
3. Hệ thống có exporter cộng đồng đang được duy trì tốt: thử và đánh giá trước khi viết mới.
4. Người dùng chỉ muốn dashboard: không cần exporter nếu metrics đã nằm trong Prometheus; hãy dùng PromQL/Grafana.
5. Nhu cầu là lịch sử dài hạn hoặc gửi dữ liệu sang nơi khác: đó là vấn đề TSDB/remote write, không phải lý do tạo exporter.
6. Nguồn là batch job kết thúc trước kỳ scrape: cần xem lựa chọn dành cho batch jobs như Pushgateway đúng ngữ cảnh; không coi việc thêm exporter luôn giải quyết thời gian sống ngắn.

## 4. So sánh lựa chọn theo tiêu chí thiết kế

| Tiêu chí | Direct instrumentation | Exporter |
| --- | --- | --- |
| Quyền sửa mã | Cần khả năng chỉnh ứng dụng/framework | Có thể chỉ cần quyền đọc API/hệ thống |
| Nguồn dữ liệu | Sự kiện và trạng thái bên trong process | Thống kê đã được nguồn công bố, thông tin OS hoặc phép probe |
| Độ chính xác nghiệp vụ | Thường tốt cho request, transaction, latency nội bộ | Bị giới hạn bởi độ chi tiết nguồn/API |
| Chi phí triển khai | Thay code, build, release ứng dụng | Thêm process/container, cấu hình, secret và target scrape |
| Chi phí vận hành | Tích hợp trong lifecycle ứng dụng | Phải giám sát exporter và nguồn backend riêng |
| Mức độ phụ thuộc | Client library tương thích ngôn ngữ/runtime | Giao thức nguồn, API version, credential và mạng |
| Lỗi thường gặp | Instrumentation sai, nhãn động, endpoint metrics quá nặng | API upstream lỗi, polling chậm, cache cũ, conversion sai |
| Ưu thế điển hình | Business SLI/SLO, latency, error rate | OS, database, thiết bị, legacy, blackbox |
| Mở rộng | Mỗi app instance tự phát metrics | Thường một exporter cạnh mỗi instance, hoặc multi-target phù hợp loại nguồn |

Quy trình quyết định thực tế:

```mermaid
flowchart TD
    A["Cần metric gì?"] --> B{"Nguồn đã có<br/>Prometheus /metrics?"}
    B -->|"Có"| C["Scrape trực tiếp;<br/>xác minh metric và labels"]
    B -->|"Không"| D{"Có quyền sửa mã<br/>và cần sự kiện nội bộ?"}
    D -->|"Có"| E["Dùng client library<br/>đo trực tiếp"]
    D -->|"Không / chưa thể"| F{"Có exporter phù hợp<br/>được duy trì tốt?"}
    F -->|"Có"| G["Triển khai và kiểm chứng exporter"]
    F -->|"Không"| H["Thiết kế custom exporter<br/>đọc API / giao thức nguồn"]
    E --> I["Đánh giá nhãn, độ trễ,<br/>sức khỏe và bảo mật"]
    G --> I
    H --> I
    C --> I
```

**Tình huống kết hợp:** Một dịch vụ checkout có thể trực tiếp phát `checkout_http_requests_total` và histogram latency, dùng Node Exporter cho CPU/RAM host, database exporter cho pool/replication, và Blackbox Exporter để kiểm tra endpoint qua tuyến mạng người dùng. Các lớp này bổ sung góc nhìn, không nên cố ép tất cả số liệu vào một exporter duy nhất.

## 5. Những nhóm exporter thường gặp

### 5.1. Exporter cho một instance: host, database, proxy

- **Node Exporter**: thống kê hệ điều hành/host cho hệ *NIX, thường lắng nghe cổng **9100**. Nó không thay metric ứng dụng.
- **Windows Exporter**: cung cấp các chỉ số Windows host, cần chọn collector phù hợp.
- **Database exporter**: đọc thống kê connection, query, storage hoặc replication từ database qua giao thức tương ứng.
- **JMX Exporter**: chuyển các MBean JVM thành metrics. Phải quản lý quy tắc ánh xạ tên, nhãn và phạm vi MBean được thu thập.
- **Exporter cho proxy, broker, queue**: đọc API trạng thái của HAProxy, Redis, messaging và các sản phẩm không có `/metrics` phù hợp.

Thông thường, một exporter dạng này gắn với **một nguồn cụ thể**. Nếu có 50 database instances, hãy xác định rõ cardinality, quyền kết nối và số exporter/target. Việc một exporter có thể hỏi nhiều nguồn không có nghĩa dùng một process duy nhất cho tất cả luôn là thiết kế phù hợp.

**Lưu ý Node Exporter trong Docker:** chạy nó trong container mà không mount host filesystem và cung cấp namespace phù hợp có thể khiến metrics phản ánh container thay vì host. Trên Linux có hướng dẫn chính thức về `--path.rootfs`, mount host root và tùy chọn network/PID; với Windows cần dùng exporter chuyên dụng. Không áp dụng bừa các cờ privileged/mount của môi trường production chỉ để chạy thử.

### 5.2. Multi-target exporter: blackbox, SNMP

Một số exporter chủ đích nhận **target qua tham số request**, thay vì luôn đại diện cho một instance cố định. Ví dụ:

```text
Prometheus
  └─ GET http://blackbox-exporter:9115/probe?module=http_2xx&target=https://example.org
                 │
                 └─ Blackbox exporter kiểm tra https://example.org
                      └─ Trả probe_success, probe_duration_seconds, ...
```

Prometheus scrape **Blackbox Exporter**, exporter lại chủ động kiểm tra URL. Đây là mẫu multi-target: một exporter có thể probe nhiều endpoint, mỗi lần scrape truyền tham số chỉ target cần kiểm tra. Với SNMP, exporter có thể hỏi các thiết bị qua SNMP.

Các metric `probe_success`/`probe_duration_seconds` biểu diễn kết quả thử kết nối, khác hoàn toàn với metric nghiệp vụ mà ứng dụng tự đếm. Chi tiết cấu hình relabeling cho mẫu này được trình bày ở phần thực hành nâng cao.

### 5.3. Exporter “có sẵn” không đồng nghĩa luôn phù hợp

Trước khi chọn một exporter, kiểm tra:

- Dự án có bảo trì, phát hành và tài liệu phiên bản rõ hay không?
- Đã hỗ trợ version/edition/API của nguồn đang chạy chưa?
- Có metric/nhãn cần cho alert hay chỉ xuất số đo chung chung?
- Phải cấp quyền gì: read-only metrics hay tài khoản quản trị quá rộng?
- Có ghi nhận cache, lỗi backend, timeout và startup behavior rõ không?
- Chi phí số metric, query nặng và cardinality có đáp ứng tài nguyên Prometheus không?

Danh sách exporter trên website Prometheus là điểm khởi đầu tìm kiếm; nhiều exporter do bên thứ ba duy trì, cần thẩm định tính phù hợp, quyền truy cập và chất lượng trước triển khai.

## 6. Exporter, collector, target và service discovery khác nhau thế nào?

Một số thuật ngữ thường bị dùng thay thế sai:

| Thuật ngữ | Chức năng thật |
| --- | --- |
| **Exporter** | Chạy logic đọc nguồn và phát metrics Prometheus |
| **Collector** | Một phần của exporter/client library thu thập và tạo các metric families, có thể gồm nhiều collector cho nhiều subsystem |
| **Target** | Một endpoint Prometheus sẽ scrape, mang nhãn như `job`, `instance` |
| **Service discovery** | Tìm những target cần scrape, ví dụ `file_sd_configs`, `http_sd_configs`, Kubernetes SD |
| **Target relabeling** | Chọn, loại hoặc sửa nhãn/địa chỉ target trước scrape |
| **Metric relabeling** | Lọc hoặc sửa nhãn các sample sau scrape trước khi lưu |
| **Prometheus TSDB** | Lưu chuỗi thời gian và mẫu lịch sử; exporter không thay nhiệm vụ này |
| **Recording rule** | Đánh giá PromQL theo lịch và ghi series tổng hợp mới |
| **Alerting rule** | Đánh giá điều kiện qua PromQL và cập nhật trạng thái cảnh báo |

Ví dụ với Node Exporter:

```yaml
scrape_configs:
  - job_name: linux-nodes
    scrape_interval: 15s
    static_configs:
      - targets:
          - "node-a.internal:9100"
          - "node-b.internal:9100"
```

Trong ví dụ này, mỗi endpoint Node Exporter là một **scrape target**. `static_configs` là nguồn discovery. Prometheus không tự chạy Node Exporter trên hai host; bạn phải cài và vận hành exporter riêng.

Với môi trường động, có thể dùng `http_sd_configs` hoặc Kubernetes SD để tìm exporter targets; **service discovery trả địa chỉ**, không tạo process exporter. Nếu exporter đang down, discovery thành công vẫn có thể dẫn tới `up=0` khi scrape thất bại.

## 7. Dòng dữ liệu và vấn đề sức khỏe hai tầng

Xét một exporter đọc dữ liệu từ database:

```mermaid
flowchart LR
    DB[("Database")] -->|"SQL/API query"| EX["Database exporter<br/>/metrics"]
    EX -->|"Scrape HTTP"| PR["Prometheus"]
    PR -->|"up{job=...}"| R["Monitoring"]
    EX -->|"exporter_source_up"| R
```

Có ít nhất **hai đường sức khỏe**:

1. **Prometheus → Exporter:** `up{job="db-exporter",instance="..."}` phản ánh scrape HTTP của exporter có thành công theo tiêu chuẩn Prometheus hay không.
2. **Exporter → Database:** cần metric nguồn, ví dụ `db_exporter_source_up` hoặc `db_exporter_last_scrape_error` theo exporter thật; tên metric tùy dự án. Nó phản ánh exporter có lấy được dữ liệu backend hay không.

Tình huống dễ mắc lỗi:

- Exporter HTTP server còn chạy và trả body hợp lệ nhưng database đã down. Prometheus có thể ghi `up=1` vì nó vẫn scrape được exporter. Nếu exporter xuất metric `db_exporter_source_up=0` thì có thể phát hiện database lỗi.
- Exporter process down. Prometheus scrape thất bại và `up=0`; các metric ứng dụng từ exporter sẽ không được cập nhật.
- Discovery loại exporter target. Series `up` tương ứng có thể biến mất/stale, không tự chuyển thành 0.
- Exporter cache giá trị cũ khi backend lỗi và vẫn xuất như số đo mới. Dashboard có thể xanh giả; cần metric `source_up`, thời điểm thu thập thành công cuối và chính sách không tái phát dữ liệu lỗi thời.

Vì vậy **`up=1` không chứng minh backend khỏe**. Đây là một nguyên tắc trọng yếu khi thiết kế alerting và vận hành Prometheus.

### Ví dụ PromQL phân biệt hai tình huống

Giả sử custom exporter trong lab có `demo_legacy_source_up`:

```promql
# HTTP /metrics của exporter có scrape được không?
up{job="legacy-exporter"} == 0

# Exporter còn trả /metrics nhưng không đọc được API nguồn?
demo_legacy_source_up{job="legacy-exporter"} == 0

# Cả job exporter biến mất khỏi danh sách target?
absent(up{job="legacy-exporter"})
```

Nếu chưa có metric nguồn, đừng tự suy ra backend khỏe từ `up=1`. Cần bổ sung hoặc tìm metric health riêng từ exporter đang dùng, đồng thời xem log backend.

## 8. Thiết kế metric đúng trong exporter

Một exporter phải chuyển đổi **ngữ nghĩa**, không chỉ đổi tên trường JSON. Sự khác biệt sai ở đơn vị, reset counter hoặc thời điểm đo có thể khiến PromQL hợp lệ về cú pháp nhưng sai ý nghĩa.

| Dữ liệu nguồn | Metric phù hợp | Truy vấn/ý nghĩa |
| --- | --- | --- |
| Tổng request từ lúc process khởi động | Counter `*_total` | `rate(...[5m])` nếu thực sự đơn điệu và reset rõ |
| Số connection hiện mở | Gauge | So sánh ngưỡng, `avg_over_time` |
| Queue depth hiện tại | Gauge | Có thể tăng hoặc giảm |
| Thời lượng request từng lần, có đủ phân bố | Histogram | `histogram_quantile` trên buckets |
| Timestamp sự kiện cuối | Gauge `*_timestamp_seconds` | `time() - metric` nếu nguồn cập nhật đúng |
| Nguồn truy vấn thành công hay không | Gauge 0/1 | Kiểm tra riêng với `up` của exporter |

### 8.1. Không biến số liệu tính sẵn thành Counter nếu nó có thể giảm

Một giá trị “số job xử lý trong cửa sổ 5 phút” là một số thay đổi lên xuống, **không phải Counter tích lũy**. Một API trả “total completed” nhưng reset không nhất quán hoặc truy vấn từ nhiều node cũng có thể gây ảo giác reset. Chỉ công bố type Counter nếu ngữ nghĩa nguồn đáp ứng quy tắc; khi không chắc phải nêu rõ giới hạn và chọn cách đo phù hợp.

### 8.2. Chuẩn hóa đơn vị, tên và nhãn

- Dùng base units: seconds, bytes, ratios; không trộn milliseconds với seconds trong cùng metric.
- Tên thường dùng `snake_case`, hậu tố `_seconds`/`_bytes` khi có đơn vị và `_total` cho Counter; đặt tên thể hiện subsystem, ví dụ `legacy_queue_depth`.
- Viết `HELP` để người vận hành biết **đại lượng nguồn**, phiên bản hoặc quy tắc chuyển đổi.
- Nhãn nên hữu hạn, ổn định và có ích như `service`, `role` hoặc `pool`, tránh user ID/request ID/session ID/đường dẫn không chuẩn hóa.
- Với classic histogram, các bucket `_bucket{le="..."}` phải nhất quán và có `+Inf`. Không tự “chế” histogram từ giá trị trung bình nếu không có dữ liệu phân bố.

### 8.3. Collector nên tạo số đo từ snapshot hiện tại

Theo hướng dẫn viết exporters của Prometheus, custom collector nên **tạo các metric families mới ở mỗi lần collect/scrape** thay vì cập nhật một tập Gauge gắn nhãn tồn tại mãi trong bộ nhớ mỗi lần scrape. Hai lý do:

1. Hai lần scrape đồng thời có thể gây race nếu cập nhật state toàn cục không được đồng bộ.
2. Nếu một đối tượng nguồn biến mất nhưng Gauge child cũ vẫn còn trong registry, exporter có thể xuất dữ liệu của đối tượng không tồn tại.

Direct instrumentation trong ứng dụng thì khác: các Counter/Gauge được tạo một lần và được cập nhật đúng lúc nghiệp vụ xảy ra. Trong exporter, mỗi lần collect nên đọc **snapshot nguồn hiện tại** và tạo ra những series tương ứng. Metrics nội bộ của chính exporter (ví dụ số lỗi HTTP của exporter) có thể được instrument trực tiếp.

### 8.4. Dữ liệu thiếu khác với dữ liệu bằng 0

Nếu API nguồn thất bại, không tự động xuất:

```text
legacy_queue_depth 0
```

vì như vậy diễn giải “không biết queue có bao nhiêu” thành “queue đã trống”. Nên:

- Xuất metric sức khỏe nguồn với `0` khi thu thập thất bại.
- Không xuất giá trị queue cũ như dữ liệu mới nếu nó không còn đáng tin, hoặc phải công bố độ cũ rõ ràng.
- Khi backend phục hồi, chỉ xuất số liệu đo được ở lần thành công.

Trong Prometheus, một time series không còn được exporter công bố có thể trở thành **stale**; các mẫu lịch sử vẫn còn cho đến khi hết retention. Cảnh báo phải phân biệt `up=0`, nguồn lỗi và việc thiếu toàn bộ series.

## 9. Lab: xây exporter đọc API thống kê của ứng dụng legacy

Bài thực hành giúp bạn tự nhìn thấy lợi ích và giới hạn của exporter. Ta dựng **hai HTTP server** chạy trên máy cá nhân:

- **Legacy service** ở cổng `8181`, chỉ có `GET /stats` trả JSON, không có `/metrics`.
- **Exporter** ở cổng `9181`, mỗi khi Prometheus scrape `/metrics` sẽ gọi `/stats` của legacy service, chuyển số đo sang Prometheus exposition.

```mermaid
flowchart LR
    L["Legacy service<br/>127.0.0.1:8181/stats<br/>JSON"] -->|"GET khi collect"| X["Custom exporter<br/>127.0.0.1:9181/metrics"]
    P["Prometheus<br/>scrape_interval: 10s"] -->|"GET /metrics"| X
    X -->|"HELP / TYPE / samples"| P
    P --> T[("TSDB")]
    T --> G["PromQL / Grafana"]
```

Lab dùng **Python 3.9+** với thư viện `prometheus-client`. Các server lắng nghe **`127.0.0.1`** để phục vụ máy thử nghiệm. Không đưa nguyên source ví dụ lên public network: `/stats` không có authentication.

### 9.1. Tạo dịch vụ nguồn không hỗ trợ Prometheus

Tạo file `legacy_app.py`:

```python
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

started = time.monotonic()


class LegacyHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/stats":
            self.send_error(404, "Not found")
            return

        elapsed = int(time.monotonic() - started)
        # Giả lập queue thay đổi theo thời gian.
        queue_depth = (elapsed // 8) % 6

        body = json.dumps({
            "queue_depth": queue_depth,
            "processed_jobs_total": elapsed // 2,
        }).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8181), LegacyHandler)
    print("Legacy API: http://127.0.0.1:8181/stats")
    server.serve_forever()
```

Chạy:

```bash
python legacy_app.py
```

Trong terminal khác, kiểm tra:

```bash
curl -i http://127.0.0.1:8181/stats
```

Kết quả có body kiểu:

```json
{
  "queue_depth": 2,
  "processed_jobs_total": 17
}
```

Các giá trị chỉ để minh họa và thay đổi theo thời gian chạy. Dịch vụ này không có `GET /metrics`, cho nên Prometheus chưa thể trực tiếp scrape theo giao thức exposition nếu không sửa mã nguồn hoặc thêm bộ chuyển đổi.

### 9.2. Tạo custom exporter dùng collector theo từng scrape

Cài Python client library:

```bash
python -m pip install prometheus-client
```

Tạo `legacy_exporter.py`:

```python
import json
import math
import time
from urllib.request import urlopen

from prometheus_client import REGISTRY, start_http_server
from prometheus_client.core import GaugeMetricFamily

SOURCE_URL = "http://127.0.0.1:8181/stats"
SERVICE = "legacy-checkout"


class LegacyCollector:
    def describe(self):
        # Khai báo các family có thể được exporter phát ra.
        yield GaugeMetricFamily(
            "demo_legacy_source_up",
            "Whether the legacy stats API was readable (1 or 0).",
            labels=["service"],
        )
        yield GaugeMetricFamily(
            "demo_legacy_queue_depth",
            "Current jobs waiting in the legacy queue.",
            labels=["service"],
        )
        yield GaugeMetricFamily(
            "demo_legacy_fetch_duration_seconds",
            "Time spent fetching legacy stats during this scrape.",
            labels=["service"],
        )

    def collect(self):
        started = time.monotonic()
        source_ok = 0
        depth = None

        try:
            with urlopen(SOURCE_URL, timeout=2) as response:
                if response.status != 200:
                    raise ValueError("upstream HTTP status not 200")
                data = json.loads(response.read(65536).decode("utf-8"))

            value = data["queue_depth"]
            # Không chấp nhận boolean, NaN, giá trị âm hoặc chuỗi.
            if type(value) not in (int, float):
                raise ValueError("queue_depth must be numeric")
            if not math.isfinite(value) or value < 0:
                raise ValueError("queue_depth invalid")

            depth = float(value)
            source_ok = 1
        except Exception as exc:
            # Lab: ghi lỗi ra terminal; ở production dùng logger.
            print(f"Failed to read legacy API: {exc}", flush=True)

        source = GaugeMetricFamily(
            "demo_legacy_source_up",
            "Whether the legacy stats API was readable (1 or 0).",
            labels=["service"],
        )
        source.add_metric([SERVICE], source_ok)
        yield source

        elapsed = GaugeMetricFamily(
            "demo_legacy_fetch_duration_seconds",
            "Time spent fetching legacy stats during this scrape.",
            labels=["service"],
        )
        elapsed.add_metric([SERVICE], time.monotonic() - started)
        yield elapsed

        # Chỉ phát queue_depth khi vừa lấy được dữ liệu hợp lệ.
        if source_ok:
            queue = GaugeMetricFamily(
                "demo_legacy_queue_depth",
                "Current jobs waiting in the legacy queue.",
                labels=["service"],
            )
            queue.add_metric([SERVICE], depth)
            yield queue


if __name__ == "__main__":
    REGISTRY.register(LegacyCollector())
    start_http_server(9181, addr="127.0.0.1")
    print("Exporter: http://127.0.0.1:9181/metrics")
    while True:
        time.sleep(60)
```

**Vì sao ví dụ này dùng `GaugeMetricFamily` trong `collect()`?**

1. Collector được gọi khi client library tạo exposition cho `/metrics`. Mỗi lần collect nó đọc **trạng thái hiện tại** từ API nguồn.
2. Các metric families mới được xây trong lần collect. Nó không cập nhật một Gauge cache tồn tại mãi qua nhiều scrape, nên khi nguồn không còn giá trị hợp lệ thì chuỗi `demo_legacy_queue_depth` cũng không được tái xuất như số liệu mới.
3. Một response nguồn bị lỗi sẽ làm `demo_legacy_source_up=0`, đồng thời **không phát** queue depth; không biến tình trạng thiếu dữ liệu thành queue bằng 0.
4. Duration được tính bằng `time.monotonic()` cho chính lần fetch, phản ánh chi phí thu thập phía exporter.
5. `describe()` khai báo các metric families cho registry mà không cần thực hiện request tới nguồn lúc đăng ký collector.

Đây là ví dụ tối giản. Việc bắt `Exception` rộng giúp lab vẫn trả health metric khi API hỏng; production nên phân loại lỗi mạng, xác thực, parse và lỗi lập trình để logging/alerting cụ thể. Nếu nguồn trả nhiều đối tượng, tạo metric trong collect cho **những đối tượng còn tồn tại trong snapshot**, tránh giữ label child đã biến mất.

**Lưu ý về Counter:** API JSON có thêm `processed_jobs_total` để minh họa số tích lũy. Lab chủ động chỉ xuất Gauge của queue và health, vì trước khi xuất Counter phải xác nhận counter nguồn thật sự đơn điệu trong vòng đời, cách reset sau restart và nhãn phân biệt instance. Không tự đổi tên một thống kê bất kỳ thành `_total` nếu chưa kiểm tra ngữ nghĩa.

### 9.3. Chạy exporter và kiểm tra exposition

Mở terminal thứ hai để chạy exporter (giữ legacy service đang chạy):

```bash
python legacy_exporter.py
```

Tại terminal thứ ba:

```bash
curl -i http://127.0.0.1:9181/metrics
```

Trong body, tìm các chuỗi:

```text
# HELP demo_legacy_source_up Whether the legacy stats API was readable (1 or 0).
# TYPE demo_legacy_source_up gauge
demo_legacy_source_up{service="legacy-checkout"} 1.0

# HELP demo_legacy_queue_depth Current jobs waiting in the legacy queue.
# TYPE demo_legacy_queue_depth gauge
demo_legacy_queue_depth{service="legacy-checkout"} 2.0
```

Các giá trị và thứ tự dòng chỉ để minh họa; client library còn xuất các metrics nội bộ khác, ví dụ process hoặc GC tùy phiên bản/cấu hình. Một request `/metrics` có thể làm exporter đọc `/stats`; nếu source API bị lỗi, metric source health phải báo 0.

Nếu có `promtool` phù hợp trong môi trường lab:

```bash
curl -fsS http://127.0.0.1:9181/metrics | promtool check metrics
```

Kết quả kiểm tra format và một số quy ước metric. Kể cả khi lệnh thành công, bạn vẫn phải kiểm tra logic nghiệp vụ và tình trạng nguồn thật.

## 10. Để Prometheus scrape custom exporter

Giả sử Prometheus chạy trên **cùng máy host** với hai chương trình Python, dùng cấu hình tối giản:

```yaml
global:
  scrape_interval: 10s
  scrape_timeout: 5s
  evaluation_interval: 30s

scrape_configs:
  - job_name: legacy-exporter
    metrics_path: /metrics
    static_configs:
      - targets: ["127.0.0.1:9181"]
        labels:
          env: lab
```

Nếu Prometheus đã có `scrape_configs`, chỉ thêm job mới vào danh sách hiện có; không khai báo lại root key. Sau khi kiểm tra `promtool check config prometheus.yml`, khởi động hoặc reload cấu hình bằng quy trình lab.

Nếu Prometheus chạy **trong Docker**, `127.0.0.1:9181` trong config là loopback **của container**, không phải của host nơi Python exporter đang chạy. Chọn topology phù hợp: đặt các dịch vụ trong cùng container network, dùng DNS của service hoặc host gateway được hỗ trợ, rồi sửa địa chỉ target. Không tự mở exporter không có xác thực ra mọi interface trên host chỉ để giải quyết lỗi kết nối.

### 10.1. Các truy vấn phải thử

Trong Prometheus UI hoặc API:

```promql
# Prometheus có lấy được response /metrics từ exporter?
up{job="legacy-exporter"}

# Exporter có đọc được API legacy không?
demo_legacy_source_up{job="legacy-exporter"}

# Queue depth hiện được đo từ nguồn?
demo_legacy_queue_depth{job="legacy-exporter"}

# Bao lâu để đọc source API trong lần collect vừa rồi?
demo_legacy_fetch_duration_seconds{job="legacy-exporter"}

# Trung bình queue depth trong 5 phút theo samples có thật.
avg_over_time(demo_legacy_queue_depth{job="legacy-exporter"}[5m])
```

Không dùng `rate()` cho `demo_legacy_queue_depth`, vì đây là **Gauge có thể tăng hoặc giảm**. Nếu có Counter nguồn hợp lệ, hãy dùng `rate(counter[5m])` với cửa sổ đủ sample.

### 10.2. Dừng riêng legacy service để thấy “exporter còn sống, nguồn chết”

Giữ exporter ở cổng 9181 chạy, sau đó dừng `legacy_app.py` bằng `Ctrl+C`. Tiếp tục GET:

```bash
curl -i http://127.0.0.1:9181/metrics
```

Exporter vẫn trả HTTP hợp lệ; health metric cho biết:

```text
demo_legacy_source_up{service="legacy-checkout"} 0.0
```

Dòng `demo_legacy_queue_depth` không còn được phát sau fetch lỗi. Sau những lần scrape kế tiếp, Prometheus có thể báo:

| Truy vấn | Kết quả dự kiến | Điều chứng minh |
| --- | --- | --- |
| `up{job="legacy-exporter"}` | `1` | Prometheus vẫn scrape exporter thành công |
| `demo_legacy_source_up` | `0` | Exporter không truy cập được dữ liệu nguồn |
| `demo_legacy_queue_depth` instant | Không có chuỗi hiện hành sau staleness | Không có giá trị queue mới đáng tin |
| `avg_over_time(demo_legacy_queue_depth[5m])` | Có thể còn giá trị lịch sử trong cửa sổ | Dữ liệu cũ vẫn còn trong TSDB |

**Không thay queue depth mất mẫu bằng zero trong Grafana** vì sẽ che khuất sự cố dữ liệu nguồn.

Bật lại `legacy_app.py`; source health trở về 1 và queue depth xuất hiện lại. Tiếp đó thử dừng chính exporter: Prometheus sẽ không scrape được `/metrics` và `up{job="legacy-exporter"}=0` nếu target còn được cấu hình.

### 10.3. Alerting rules minh họa

Có thể khai báo:

```yaml
groups:
  - name: legacy-exporter-alerts
    interval: 30s
    rules:
      - alert: LegacyExporterUnavailable
        expr: up{job="legacy-exporter"} == 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Không scrape được legacy exporter"

      - alert: LegacySourceUnavailable
        expr: demo_legacy_source_up{job="legacy-exporter"} == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Exporter không đọc được legacy source"

      - alert: LegacyExporterMissing
        expr: absent(up{job="legacy-exporter"})
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Không còn target legacy exporter trong job"
```

Ví dụ này tách ba loại lỗi khác nhau: exporter không scrape được, exporter đọc backend thất bại, và mất hoàn toàn series `up` của job. `absent` chỉ phù hợp nếu nghiệp vụ quy định job **luôn phải có ít nhất một target**. Khi nhiều instances, cần bộ inventory để kiểm tra target nào biến mất; `absent(up{job=...})` chỉ phát hiện mất toàn bộ job.

Một rule hợp lệ không đồng nghĩa đã gửi thông báo: để thông báo thực tế còn cần cấu hình Alertmanager, receiver và routing. `for` được đánh giá theo nhịp rule, nên trạng thái firing không xuất hiện chính xác tức thì khi lỗi xảy ra.

## 11. Mẫu multi-target với Blackbox Exporter

Exporter ở lab phía trên gắn với **một nguồn API cụ thể**. Blackbox Exporter lại là mô hình khác: Prometheus gửi URL cần kiểm tra như tham số; exporter thực hiện HTTP/TCP/DNS/ICMP probe và trả kết quả.

Ví dụ minh họa cấu hình cho một dịch vụ Blackbox Exporter đã chạy và truy cập được qua hostname `blackbox-exporter:9115`:

```yaml
scrape_configs:
  - job_name: blackbox-http
    metrics_path: /probe
    params:
      module: [http_2xx]
    static_configs:
      - targets:
          - https://example.org/
          - https://status.example.org/health
    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target
      - source_labels: [__param_target]
        target_label: instance
      - target_label: __address__
        replacement: blackbox-exporter:9115

  - job_name: blackbox-self
    metrics_path: /metrics
    static_configs:
      - targets: ["blackbox-exporter:9115"]
```

**Cách hiểu đúng đường đi:**

1. Các `targets` trong job `blackbox-http` là **URL đích muốn probe**.
2. Rule đầu sao chép URL này sang `__param_target`, khiến nó được gửi bằng query parameter `target=...`.
3. Rule tiếp theo sao chép URL sang nhãn `instance` để đồ thị hiển thị đúng URL được kiểm tra.
4. Rule cuối đổi `__address__` thành địa chỉ **thực của Blackbox Exporter**; Prometheus sẽ gọi `/probe` của exporter, không gọi URL đích như một scrape metrics endpoint.
5. Job `blackbox-self` scrape `/metrics` thông thường để xem sức khỏe **chính exporter**.

Một request sau relabeling có dạng:

```text
GET http://blackbox-exporter:9115/probe?module=http_2xx&target=https%3A%2F%2Fexample.org%2F
```

Đây là sơ đồ URL minh họa với target được URL-encode. Việc hostname `blackbox-exporter` hoạt động hay không phụ thuộc mạng Docker/DNS thực tế, và các module probe phải tồn tại trong cấu hình Blackbox Exporter.

Các truy vấn:

```promql
# Prometheus có scrape được /probe của exporter?
up{job="blackbox-http"}

# HTTP probe tới URL đích có thành công không?
probe_success{job="blackbox-http"}

# Thời gian probe mục tiêu.
probe_duration_seconds{job="blackbox-http"}

# Self metrics của Blackbox Exporter.
up{job="blackbox-self"}
```

**Phân biệt `up` với `probe_success`:** `up=1` chỉ cho biết Prometheus nhận được metric response hợp lệ từ `/probe`. Một endpoint đích trả 503 hoặc timeout vẫn có thể khiến `probe_success=0` **trong khi `up=1`**. Nếu Blackbox Exporter không truy cập được, `up=0`.

Chọn danh sách URL probe có kiểm soát; tránh cho người dùng nhập URL tùy ý rồi chuyển thẳng thành `__param_target` khi exporter có quyền truy cập các mạng nhạy cảm.

## 12. Triển khai, mạng, quyền truy cập và vòng đời

### 12.1. Nơi chạy exporter

Thông thường, một exporter đọc trạng thái nội bộ của một database hoặc một host nên nằm **gần hệ thống nguồn**, để giảm số bước mạng và tránh một exporter trung tâm thành điểm lỗi chung. Tuy nhiên, multi-target exporter như Blackbox/SNMP có thể chạy tập trung nếu bài toán chính là probe từ một vị trí mạng cụ thể.

| Kiểu bố trí | Điểm mạnh | Hạn chế |
| --- | --- | --- |
| Exporter cạnh mỗi instance | Rõ ownership, dễ tìm nguồn, độ trễ thấp, hạn chế quyền truy cập xa | Nhiều process/container cần vận hành |
| Exporter sidecar trong Pod | Chia sẻ vòng đời và địa chỉ với ứng dụng | Dùng tài nguyên Pod, phải cấu hình quyền và liveness phù hợp |
| Exporter trung tâm nhiều target | Ít instance exporter, thích hợp blackbox/SNMP | Tập trung quyền truy cập, rủi ro fan-out, tải và cô lập lỗi |
| Exporter ở host | Phù hợp Node Exporter hoặc metrics OS | Cần quyền đọc host và cơ chế phân quyền chính xác |

Trên Kubernetes, một sidecar có thể gắn cùng Pod, nhưng không bắt buộc; một exporter cũng có thể là DaemonSet (theo host) hoặc Deployment (multi-target). Chọn theo đối tượng đo và nguyên tắc giới hạn quyền truy cập.

### 12.2. Bảo mật HTTP và credential nguồn

Exporter thường giữ credential để truy cập database, JMX, SNMP, management APIs hoặc dịch vụ nội bộ. Rủi ro bảo mật gồm:

- `/metrics` có thể công bố tên database, hostname, label nội bộ hoặc thông tin business nhạy cảm.
- Exporter được cấp account quản trị thay vì chỉ đọc thống kê.
- Endpoint metrics mở Internet, không có TLS/auth hoặc network policy.
- Một exporter multi-target nhận URL do người lạ điều khiển, có thể probe tới địa chỉ ngoài phạm vi.
- Token/DSN được đưa vào command-line, logs, dashboards hoặc label values.
- Query tới nguồn tốn tài nguyên, có thể gây quá tải backend nếu bị scrape dày.

Biện pháp phù hợp: tạo credential chỉ đọc, tách secret khỏi Git, giới hạn network ingress tới `/metrics` và outbound từ exporter, dùng HTTPS/auth hoặc reverse proxy khi cần, định nghĩa allowlist target, và kiểm tra các labels trước khi xuất. **Không nhúng mật khẩu/URI có secret vào nhãn**: Prometheus có thể lưu và phân phối series qua API, federation, Grafana hoặc remote write.

### 12.3. Cần theo dõi tài nguyên và quá trình thu thập

Prometheus cung cấp các metric scrape cơ bản:

```promql
up{job="legacy-exporter"}
scrape_duration_seconds{job="legacy-exporter"}
scrape_samples_scraped{job="legacy-exporter"}
scrape_samples_post_metric_relabeling{job="legacy-exporter"}
```

Ngoài ra có thể có metric theo exporter cụ thể, ví dụ collector duration, collector success hoặc errors. Tên metric khác nhau giữa Node Exporter, database exporters và custom exporters; kiểm tra body `/metrics` trước khi thiết kế cảnh báo.

Nếu `scrape_duration_seconds` tiến gần `scrape_timeout`, có nguy cơ timeout. Với exporter đọc API upstream theo yêu cầu, đặt timeout truy vấn nguồn **nhỏ hơn timeout scrape tổng** và để dư thời gian serialize metrics, truyền network.

## 13. Hiệu năng, nhịp scrape và chi phí TSDB

Mỗi lần Prometheus scrape exporter có thể tạo nhiều truy vấn vào hệ thống nguồn. Một cấu hình tăng nhịp scrape từ 30s xuống 10s có thể làm tần suất đọc API tăng khoảng ba lần (nếu collector luôn query nguồn mỗi scrape), đồng thời tăng số samples ghi vào TSDB.

| Tham số | Tác động chính |
| --- | --- |
| `scrape_interval` | Tần suất HTTP scrape; có thể là tần suất đọc backend nếu collector on-demand |
| `scrape_timeout` | Hạn trên cho một lần scrape |
| Số collector bật | Số nguồn, API, query cần chạy trong một lần collect |
| Số series mỗi lần scrape | Ingest, WAL, bộ nhớ head TSDB, độ lớn query |
| Số nhãn/tập giá trị nhãn | Cardinality và độ bền của identity series |
| Thời lượng quy tắc PromQL | Khả năng recording/alerting rules bắt kịp `evaluation_interval` |
| Lịch refresh dashboard | Tần suất query lại TSDB; không khiến nguồn exporter tự cập nhật nhanh hơn nếu scrape chưa đến |

Ví dụ một exporter xuất 400 metric families nhưng mỗi family có 50 tổ hợp label thì có thể tạo tới **20.000 series**. Nếu bạn thêm nhãn `user_id` có 100.000 giá trị, số chuỗi có thể vượt xa ngân sách RAM/storage dù dữ liệu nguồn API rất nhỏ.

### 13.1. Không xuất các label biến thiên theo từng request

Một exporter lấy JSON:

```json
{
  "request_id": "req-423a",
  "queue_depth": 5
}
```

Không nên biến thành:

```text
legacy_queue_depth{request_id="req-423a"} 5
```

Mỗi lần scrape có thể sinh một series mới. Hãy xuất số đo theo nhãn ổn định (nếu cần) và giữ request ID trong logs hoặc tracing.

### 13.2. Tránh truy vấn nguồn quá nặng

Nếu một exporter chạy `SELECT COUNT(*)` trên bảng nhiều tỷ dòng ở mỗi lần scrape 5 giây, nó có thể gây tải database lớn hơn giá trị giám sát mang lại. Nên ưu tiên API thống kê hoặc counters có sẵn, chọn collector phù hợp, kiểm tra độ trễ thực và giới hạn truy vấn tốn kém.

Nếu thực sự cần cache, phải thiết kế rõ:

- Cache làm mới theo lịch nào, và có thể trễ bao lâu?
- Khi refresh thất bại, metrics cũ được giữ lại hay không?
- Có xuất `last_success_timestamp_seconds`/source health để PromQL biết dữ liệu đã cũ?
- Khi nguồn biến mất, metric family và labels tương ứng còn tiếp tục xuất không?
- Có đối phó được nhiều scrape đồng thời và không nhân đôi truy vấn upstream không?

Tránh mô hình “lưu giá trị cũ vô thời hạn, cứ có scrape thì phát lại” vì đó là một nguồn tạo **số liệu mới với thông tin cũ**.

## 14. Exporter khác Pushgateway và OpenTelemetry Collector ra sao?

### Exporter so với Pushgateway

**Exporter** thường được Prometheus scrape để lấy trạng thái sống của một ứng dụng hoặc hệ thống; dữ liệu được lấy từ nơi đang chạy hoặc API upstream tại thời điểm scrape.

**Pushgateway** là thành phần được một số **batch job ngắn hạn** đẩy metrics vào để Prometheus scrape về sau. Nó không tự là exporter cho một database hoặc hệ điều hành; metrics đã push có thể **tồn tại** sau khi job kết thúc, cần quản lý lifecycle/cleanup phù hợp. Không dùng Pushgateway làm đường thay thế mặc định cho mọi service dài hạn, vì có thể mất ý nghĩa health của instance.

### Exporter so với OpenTelemetry Collector

OpenTelemetry Collector là pipeline nhận, xử lý và gửi telemetry, có thể nhận metrics từ nhiều nguồn và hỗ trợ các định dạng/exporters của OpenTelemetry. Đây không đồng nhất với một **Prometheus exporter chuyên lấy thống kê từ một hệ thống không có metrics**. Trong một triển khai có OpenTelemetry Collector, đôi khi nó vẫn đóng vai trò chuyển đổi hoặc xuất Prometheus metrics; cần xem mô hình receive/convert/export thực tế và người sở hữu pipeline.

### Exporter so với recording rules

Exporter **tạo ra dữ liệu đầu vào** bằng cách hỏi nguồn; recording rule **tính toán trên dữ liệu đã lưu trong TSDB** bằng PromQL. Nếu thiếu một phép đo tại nguồn, recording rule không thể suy ra chính xác lịch sử sự kiện chỉ từ một giá trị tổng hợp không liên quan.

## 15. Chẩn đoán lỗi exporter theo dấu hiệu

| Dấu hiệu | Nguyên nhân thường gặp | Kiểm tra/khắc phục |
| --- | --- | --- |
| `up=0` cho exporter | Exporter down, port sai, TLS/auth/network, response invalid, timeout | Trang Targets, `scrapeUrl`, `lastError`, truy cập `/metrics` từ mạng Prometheus |
| `up=1` nhưng metric ứng dụng thiếu | Backend API lỗi, collector bỏ qua metric, nhãn/tên đổi hoặc relabel drop | Truy cập `/metrics`, xem exporter logs, query raw metric |
| `up=1`, `source_up=0` | Exporter sống nhưng không đọc được backend | Kiểm tra connection/credentials/API permissions, backend health |
| Value đứng yên quá lâu | Backend thật không đổi hoặc exporter đang phát cache cũ | Kiểm tra freshness metric, thời gian sample/nguồn, cache policy |
| Counter giảm đột ngột | Backend restart/reset, aggregation sai hoặc nhãn đổi | Kiểm tra uptime nguồn, series identity, hàm `rate` |
| `rate` trả rỗng | Counter có quá ít samples, metric chưa từng xuất, cửa sổ quá ngắn | So sánh interval, `count_over_time`, tên metric |
| Dashboard “No data” sau upgrade exporter | Tên/nhãn metric đổi, collector không còn hỗ trợ | So sánh exposition cũ/mới, release notes, rules |
| Scrape bị timeout khi bật collector mới | Collector thực hiện API query nặng | Đo `scrape_duration_seconds`, exporter collector duration, tắt collector nặng |
| TSDB series tăng vọt | Thêm nhãn biến thiên hoặc collector xuất quá nhiều đối tượng | Xem `prometheus_tsdb_head_series`, sample counts, label cardinality |
| Tất cả exporter targets biến mất | Service discovery/relabeling drop, cấu hình không còn job | Xem Service Discovery/Targets, kiểm tra `absent(up{job="..."})` |
| Blackbox probe fail nhưng `up=1` | Exporter còn sống, đích probe lỗi | Xem `probe_success`, `probe_http_status_code`, logs và module |
| Exporter hoạt động trên host nhưng Docker Prometheus không scrape được | Dùng `127.0.0.1` sai ngữ cảnh mạng | Kiểm tra hostname/IP từ container Prometheus |
| Node Exporter trả ít metrics hơn kỳ vọng | Collector bị disable, thiếu quyền đọc host hoặc container namespace | Kiểm tra flags, host mounts, logs và collector-specific metrics |

### Trình tự runbook

1. **Nhận diện đúng câu hỏi:** exporter down, upstream down hay metric missing? Đây là các tình huống khác nhau.
2. **Xem target trong Prometheus:** job, instance, scrape URL, nhãn và `lastError`. Với target không còn, kiểm tra discovery/relabeling trước.
3. **Truy cập `/metrics` từ mạng Prometheus:** xác minh HTTP status, `Content-Type`, HELP/TYPE, sample và labels thực sự được công bố.
4. **Kiểm tra nguồn:** API/SQL/SNMP có truy cập được từ exporter không? Có timeout, auth, permission, khác version hoặc JSON schema?
5. **Kiểm tra collector và cache:** collector bị tắt, lỗi chuyển đổi, giá trị đã stale, timeouts khác nhau?
6. **Kiểm tra quy ước metric:** loại Counter/Gauge, đơn vị, histogram buckets, tên và label sets; thử `promtool check metrics` khi phù hợp.
7. **Kiểm tra PromQL/Grafana:** truy vấn tên metric gốc; sau đó xem recording rules, label matching và cửa sổ `rate`.
8. **Kiểm tra tải:** scrape duration, số samples, TSDB series, API latency và query rule runtime.

## 16. Bài tập tình huống chọn đúng cách đo

### Tình huống A — Hệ checkout mới

Nhóm quản lý mã nguồn service checkout, muốn đo số request, lỗi business `PAYMENT_DECLINED` và latency từng bước gọi cổng thanh toán.

**Lựa chọn:** direct instrumentation trong handler/middleware hoặc các lớp nghiệp vụ. Dùng Counter/Histogram có labels hữu hạn như `route`, `result`; ưu tiên timing thực tại điểm xảy ra. Một exporter chỉ gọi `/health` không thể khôi phục lịch sử từng request.

### Tình huống B — Cơ sở dữ liệu không thể sửa mã

Nhóm vận hành muốn đo connections, replication lag và kích thước database từ thống kê có sẵn.

**Lựa chọn:** exporter được bảo trì hỗ trợ phiên bản database; cấp quyền đọc thống kê, giới hạn query nặng, xác minh metric loại/đơn vị, theo dõi backend health và exporter health riêng.

### Tình huống C — Kiểm tra endpoint từ bên ngoài

SRE cần xác minh URL public có trả HTTP 2xx và thời gian kết nối thế nào.

**Lựa chọn:** Blackbox Exporter với probe module phù hợp. Kết hợp metric direct instrumentation của service để phân biệt lỗi luồng mạng bên ngoài với lỗi backend nội bộ. `probe_success` mô tả probe, không phải tỷ lệ lỗi HTTP trong ứng dụng.

### Tình huống D — Batch job chạy 20 giây mỗi ngày

Batch job không thể được scrape dễ dàng trong khoảng chạy vì ngắn hơn chu kỳ scrape và không có process tồn tại liên tục.

**Lựa chọn:** đánh giá Pushgateway theo mô hình dành cho batch jobs hoặc giải pháp đo trạng thái job ở scheduler; không dựng exporter hỏi một process đã thoát rồi kỳ vọng nhìn thấy metrics lịch sử. Cần giám sát lần chạy gần nhất, kết quả và cleanup.

### Tình huống E — Legacy API chỉ trả queue depth

Service cũ có `/stats` nhưng không có metrics endpoint; không thể thay đổi chương trình trong đợt phát hành này.

**Lựa chọn:** custom exporter đọc JSON, công bố Gauge queue depth và metric health nguồn. Chính là mô hình lab ở trên. Khi có thời gian sửa mã, cân nhắc direct instrumentation để đo thêm latency/Counter nghiệp vụ tại điểm xảy ra.

### Câu hỏi tự kiểm tra

1. Exporter khác Prometheus server và TSDB ở nhiệm vụ nào?
2. Nếu `up{job="db-exporter"}=1`, có khẳng định database luôn khỏe không?
3. Muốn đo p95 latency một hàm nội bộ không có trong API thống kê, dùng exporter có chắc đo được không?
4. Vì sao custom collector nên tạo metric families mỗi lần collect thay vì cập nhật child labels cũ?
5. Trong Blackbox Exporter, `up` và `probe_success` khác nhau thế nào?
6. Một API trả số job đang chờ giảm từ 7 xuống 2: nên là Counter hay Gauge?
7. Khi backend API lỗi, vì sao không nên tự xuất queue depth bằng 0?
8. Nếu exporter phục vụ 10.000 customer IDs thành labels, hậu quả là gì?
9. `scrape_interval` thay từ 30s thành 10s có thể tác động tới tải nguồn ra sao?
10. Trong tình huống service đã có `/metrics` hợp lệ, việc thêm exporter trung gian có bắt buộc không?

**Đáp án định hướng:** (1) exporter chuyển số liệu nguồn thành exposition, Prometheus scrape và lưu lịch sử; (2) không, phải kiểm tra health nguồn; (3) không nếu không có thông tin sự kiện phù hợp; (4) tránh race, giữ các series đã biến mất; (5) sức khỏe scrape exporter so với kết quả probe đích; (6) Gauge; (7) dữ liệu thiếu khác 0; (8) cardinality bùng nổ; (9) có thể tăng số lần query upstream khoảng ba lần; (10) không, nên scrape trực tiếp trước.

## 17. Checklist triển khai exporter đáng tin

- [ ] Đã xác định metric cần đo và quyền sửa mã; chọn direct instrumentation nếu yêu cầu dữ liệu nghiệp vụ nội bộ.
- [ ] Với exporter có sẵn, đã thẩm định version tương thích, bảo trì, quyền truy cập và metric naming.
- [ ] Mỗi metric có ngữ nghĩa Counter/Gauge/Histogram đúng, HELP/TYPE đầy đủ và đơn vị chuẩn.
- [ ] Nguồn lỗi không bị xuất thành số 0 hoặc cache cũ mà không có tín hiệu độ mới.
- [ ] Có metric sức khỏe backend/source độc lập với `up` từ Prometheus scrape.
- [ ] Collector được thiết kế đúng theo snapshot hiện tại; không giữ label children của đối tượng đã biến mất.
- [ ] Không có label chứa user ID, request ID hoặc trường động gây cardinality lớn.
- [ ] `scrape_interval`, `scrape_timeout` và upstream query timeout phù hợp chi phí API.
- [ ] Có giới hạn mạng, xác thực, TLS và tài khoản chỉ đọc; không đưa secret vào labels.
- [ ] Đã xác minh endpoint `/metrics`, chạy `promtool check metrics` khi cần, kiểm tra Targets và PromQL.
- [ ] Recording/alerting rules xử lý riêng exporter down, source down và mất target.
- [ ] Đã kiểm tra mức ingest, TSDB series, scrape duration và load trên nguồn trước/sau triển khai.
- [ ] Với multi-target exporter, đã kiểm tra `__param_target`, `instance`, `__address__` và giới hạn địa chỉ probe.
- [ ] Với Node Exporter container hóa, đã kiểm tra metric phản ánh đúng host/namespace cần quan sát.
- [ ] Grafana biểu diễn **No data/Unknown** rõ ràng thay vì lặng lẽ bù zero khi mất nguồn.

## Tài liệu tham khảo

- [Prometheus — Exporters and integrations](https://prometheus.io/docs/instrumenting/exporters/): exporter cho hệ thống bên thứ ba và các phần mềm đã có metrics endpoint.
- [Prometheus — Writing exporters](https://prometheus.io/docs/instrumenting/writing_exporters/): hướng dẫn thiết kế collector, naming, labels, scrape health và deployment.
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/): metrics cho HTTP, backend, batch jobs và các loại service.
- [Prometheus — Client libraries](https://prometheus.io/docs/instrumenting/clientlibs/): thư viện đo trực tiếp theo ngôn ngữ lập trình.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): tên metric, đơn vị và cardinality.
- [Prometheus — Understanding the multi-target exporter pattern](https://prometheus.io/docs/guides/multi-target-exporter/): Blackbox Exporter, `__param_target`, `__address__` và relabeling.
- [Prometheus — Monitoring Linux host metrics with Node Exporter](https://prometheus.io/docs/guides/node-exporter/): triển khai và sử dụng Node Exporter.
- [Node Exporter — README](https://github.com/prometheus/node_exporter): giới hạn namespace khi chạy container và các collectors.
- [Prometheus — When to use the Pushgateway](https://prometheus.io/docs/practices/pushing/): sử dụng Pushgateway cho batch jobs và giới hạn của nó.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape configs, relabeling, authentication và timeout.
