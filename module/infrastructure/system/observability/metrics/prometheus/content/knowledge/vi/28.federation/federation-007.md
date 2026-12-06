# Giới hạn về lịch sử, chu kỳ thu thập và độ trễ qua nhiều tầng

## 1. Tình huống: Global Prometheus đã thấy metric nhưng đồ thị mất chi tiết

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus thu thập metrics dạng chuỗi thời gian từ exporters, xử lý service discovery, relabeling, lưu TSDB, truy vấn PromQL, đánh giá recording/alerting rules và kết nối Grafana. Một hệ thống lớn có thể có **Prometheus ở từng cluster**, **Prometheus vùng** và một **Prometheus toàn cục**.

Giả sử ứng dụng thanh toán expose một Counter và Prometheus cluster scrape ứng dụng mỗi 15 giây; Prometheus vùng lấy dữ liệu qua `/federate` mỗi 60 giây; Prometheus toàn cục lại federate từ vùng mỗi 120 giây. Trên Grafana toàn cục:

- **Các đỉnh ngắn 15–30 giây có thể biến mất** vì tầng trên không nhìn thấy mọi sample.
- **Dữ liệu mới nhất có thể trễ vài phút** dù tất cả các federation targets đang `UP`.
- **Lịch sử trước ngày tạo job federation không tự xuất hiện**, dù Prometheus cluster đã giữ dữ liệu 30 ngày.
- Counter reset, sự biến mất của series và nhãn replica/cluster có thể bị hiểu nhầm.
- Một panel dài hạn có thể hiển thị đường thẳng mượt nhưng **không trung thực với độ phân giải nguồn**.

Đây không chỉ là chuyện chọn `scrape_interval`. Bài học sẽ xây một mô hình rõ ràng về **giới hạn lịch sử, sampling/cadence, timestamp, lookback/staleness, độ trễ nhiều tầng và thiết kế SLO**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích Federation là gì và `/federate` **không phải** endpoint backfill lịch sử.
2. Tính số cơ hội lấy mẫu qua các tầng từ scrape interval của từng hop.
3. Ước lượng **độ cũ dữ liệu** trong tình huống bình thường và khi có outage.
4. Phân biệt **timestamp nguồn**, **thời điểm federation scrape**, **thời điểm query** và **event timestamp trong metric**.
5. Nhận biết mất thông tin do downsampling, đặc biệt Counter reset, spike và histogram buckets.
6. Cấu hình `match[]`, `honor_labels` và `honor_timestamps`, bảo toàn danh tính series qua nhiều tầng.
7. Dùng PromQL và scrape self-metrics giám sát freshness, gaps và lỗi federation.
8. Chọn nơi đánh giá recording/alerting rules và nơi giữ dữ liệu chi tiết.
9. So sánh Federation với Remote Write, Remote Read hoặc global query trên nhiều backends.
10. Thực hành các lab chỉ đọc, phân tích sự cố và checklist trước rollout.

## 2. Federation là luồng pull từ Prometheus này sang Prometheus khác

Prometheus hỗ trợ **Federation** bằng việc cho Prometheus B scrape **endpoint `/federate` của Prometheus A**, chọn một tập time series được xuất từ A. Đây là mô hình **pull theo lịch**, không phải gửi một lô lịch sử mọi khi kết nối.

```mermaid
flowchart LR
    E["Exporters /metrics"] -->|"Scrape 15s"| L["Leaf Prometheus<br/>local TSDB"]
    L -->|"/federate<br/>parent scrape 60s"| R["Regional Prometheus<br/>TSDB riêng"]
    R -->|"/federate<br/>global scrape 120s"| G["Global Prometheus<br/>TSDB riêng"]
    G --> A["Grafana / global alerts"]
    L --> D["Local troubleshooting<br/>dữ liệu 15s"]
```

**Giới hạn cốt lõi:** tại mỗi hop, tầng trên chỉ thấy những **giá trị đang phù hợp với instant vector selectors** vào thời điểm nó scrape tầng dưới. Những mẫu nằm giữa hai lần federate có thể không bao giờ được chuyển lên.

### Federation có hai kiểu sử dụng phổ biến

| Kiểu | Luồng | Mục tiêu |
| --- | --- | --- |
| **Hierarchical federation** | Cluster → vùng → toàn cục | Các tầng cao lưu series đã tổng hợp để tiết kiệm chi phí |
| **Cross-service federation** | Prometheus service A → Prometheus service B | Một hệ thống có thêm một tập metrics của hệ thống khác để query/alert |

Điểm chung của cả hai: **chỉ lấy tập hiện tại được chọn**; không tự sao chép nguyên lịch sử hay đếm lại mọi sample của nguồn. Xem [tài liệu Federation chính thức](https://prometheus.io/docs/prometheus/latest/federation/).

## 3. Khác nhau giữa Federation, Remote Write, Remote Read và query tập trung

| Cơ chế | Ai khởi tạo? | Đối tượng chuyển | Có truyền lịch sử cũ tự động? | Đặc điểm |
| --- | --- | --- | --- | --- |
| Federation `/federate` | Prometheus **đích** pull | Giá trị hiện tại của selected series | **Không** | Có thể giảm cardinality qua recording rules nguồn |
| Remote Write | Prometheus **nguồn** push | Samples phát sinh để gửi; queue/WAL | Không tự backfill toàn bộ TSDB cũ | Phục vụ ingest sang remote backend, có retries |
| Remote Read | Query-capable Prometheus hỏi remote store | Dữ liệu theo phạm vi truy vấn | Có thể đọc lịch sử **nếu remote store có** | Không tương đương nhập dữ liệu vào TSDB local |
| Global query layer | Query frontend tổng hợp nhiều backends | Kết quả query/range từ các stores | Đọc được lịch sử **còn retained** ở từng store | Phụ thuộc backend, dedup và query federation |

**Sai lầm:** dùng Federation với interval 15 phút rồi tin rằng backend toàn cục có 30 ngày dữ liệu chi tiết mỗi 15 giây. Nó có thể **giữ 30 ngày các samples đã được federate**, không tạo lại những samples đã bỏ qua.

### Quy tắc chọn kiến trúc

- Cần **tổng quan global theo service**: Federation của **recorded aggregates** là ứng viên hợp lý.
- Cần **truy vấn chi tiết Pod/instance trên nhiều cluster**: cân nhắc global query layer hoặc backend lưu samples chi tiết.
- Cần **sao chép gần đầy đủ mọi sample khi chúng được sinh ra**: xem Remote Write với đủ năng lực và data-loss policy.
- Cần **backfill dữ liệu cũ**: phải có công cụ/cơ chế historical migration riêng, không dùng `/federate` như một `query_range`.

## 4. `/federate` trả gì và không trả gì?

Endpoint `/federate` trả **giá trị hiện tại** của những series nguồn thỏa ít nhất một tham số `match[]`. Mỗi `match[]` phải là **instant vector selector**, ví dụ:

```text
up
{job="api"}
{__name__=~"service:.*"}
http_requests_total{environment="production"}
```

Các selectors có thể được ghép **union** khi có nhiều `match[]`. Không cần mỗi selector lấy các series rời nhau; series bị match trùng vẫn thuộc tập hợp được chọn.

**Không phải đầu vào phù hợp:**

```promql
rate(http_requests_total[5m])        # biểu thức function, không phải selector
sum by (service) (up)                 # aggregation, không phải selector
http_requests_total[7d]              # range vector, không phải instant selector
```

Muốn federate **kết quả một biểu thức**, trước tiên tính nó bằng **recording rule** ở nguồn, rồi cho `match[]` chọn tên metric recording output đó.

### URL minh họa

```bash
# Dùng URL và credentials đúng môi trường được phép đọc.
curl -fsSG 'http://leaf-prometheus:9090/federate' \
  --data-urlencode 'match[]={job="api"}' \
  --data-urlencode 'match[]={__name__=~"service:.*"}'
```

`curl` chỉ minh họa cú pháp. Một source lớn có thể trả payload rất nhiều series, tiêu tốn CPU/RAM/network; **không dùng selector `{__name__=~".+"}` để thử toàn bộ production**.

## 5. Cấu hình một hop từ cluster Prometheus lên regional Prometheus

Tại **regional Prometheus** đang ở **server mode**:

```yaml
global:
  scrape_interval: 30s
  evaluation_interval: 30s

scrape_configs:
  - job_name: federate-clusters
    scrape_interval: 60s
    scrape_timeout: 20s
    metrics_path: /federate
    honor_labels: true
    honor_timestamps: true
    params:
      "match[]":
        - '{__name__=~"service:.*"}'
        - 'up{job="api"}'
    static_configs:
      - targets:
          - prom-cluster-a.monitoring.svc:9090
          - prom-cluster-b.monitoring.svc:9090
        labels:
          federation_source: regional-input
```

**Giải thích:**

| Field | Vai trò |
| --- | --- |
| `metrics_path: /federate` | Đọc endpoint federation, không scrape `/metrics` của nguồn |
| `params."match[]"` | Chỉ chọn các instant vectors được phép lên tầng trên |
| `honor_labels: true` | Giữ labels `job/instance` gốc khi trùng với target labels regional |
| `honor_timestamps: true` | Tôn trọng sample timestamps được nguồn xuất ra |
| `scrape_interval: 60s` | Tầng regional chỉ lấy một snapshot khoảng mỗi 60 giây |
| `scrape_timeout: 20s` | Giới hạn thời gian mỗi lần gọi, phải không lớn hơn interval |
| `federation_source` | Nhãn target phụ, chỉ được thêm nếu không làm sai identity |

**Lưu ý:** Khi dùng `honor_labels: true`, nếu sample nguồn đã có nhãn `federation_source` thì nhãn target cùng tên **không tự ghi đè sample label**. Trước khi dựa vào nhãn này để audit nguồn, kiểm tra output labels thực. Cần có `cluster` ổn định ở **source series/external labels**, không trông đợi `job=federate-clusters` ghi đè `job=api` của nguồn.

### Không có bảo đảm “đọc mọi điểm” do interval 60s

Nếu nguồn scrape một Counter mỗi 15 giây, trong một phút có thể có ~4 points, nhưng regional federation có thể chỉ lưu **một** trong những points đó. Không có cơ chế tự động yêu cầu nguồn trả 4 mẫu lịch sử giữa hai lần scrape.

## 6. Cấu hình hop thứ hai: regional lên global

Tại **global Prometheus**:

```yaml
scrape_configs:
  - job_name: federate-region
    scrape_interval: 120s
    scrape_timeout: 30s
    metrics_path: /federate
    honor_labels: true
    honor_timestamps: true
    params:
      "match[]":
        - '{__name__=~"service:.*"}'
    static_configs:
      - targets:
          - prom-regional-1.monitoring.svc:9090
```

Từ góc nhìn global, **regional cũng là một nguồn Prometheus**. Nó không phân biệt được metric tại regional là:

- scraped trực tiếp từ exporter,
- recording rule do regional tính,
- sample regional đã federate từ cluster,

nếu chỉ nhìn tên metric và labels. Vì thế **quy ước tên metric, nhãn cluster và tài liệu provenance** cực kỳ quan trọng khi có nhiều tầng.

### Tại sao global chỉ chọn `service:.*`?

Ở tầng cao, mục tiêu thường là dashboards và alerting theo service/region, không phải raw Pod-level. Cho raw `{job="api"}` qua cả ba tầng có thể đẩy cardinality lên gần bằng leaf, **giảm lợi ích hierarchical federation**.

## 7. `honor_labels`: giữ danh tính nguồn qua các tầng

Một series ở leaf:

```text
http_requests_total{
  job="api",
  instance="10.0.1.5:8080",
  cluster="cluster-a",
  service="orders"
}
```

Tại regional, federation target có thể có nhãn `job="federate-clusters"`, `instance="prom-cluster-a:9090"`. Nếu **`honor_labels: false`**, các nhãn scrape target có thể thắng; nhãn nguồn bị đẩy sang `exported_job`/`exported_instance`. Khi đó:

- Global filter `{job="api"}` không còn chọn như kỳ vọng.
- Hai leaf instances có thể bị gộp sai nếu các nhãn còn lại không phân biệt.
- Runbook có thể nhầm lỗi của API với lỗi của link federation.

Do đó hướng dẫn chính thức dùng **`honor_labels: true`** cho federation.

**Tuy nhiên `honor_labels` không bảo đảm hai nguồn không trùng labelsets.** Hai Prometheus leaf có cùng `job/instance/service` và không có `cluster` vẫn có thể sinh collisions khi cùng được parent scrape. Phải thiết kế nhãn nguồn độc nhất.

## 8. `external_labels` ở nguồn và tầng trên: phân biệt “nhãn bên ngoài”

Ví dụ tại **leaf Prometheus**:

```yaml
global:
  external_labels:
    cluster: prod-a
    region: hcm
```

Khi Prometheus giao tiếp với hệ thống bên ngoài — trong đó có Federation — `external_labels` có thể được thêm vào những series chưa có nhãn cùng tên.

### Quy tắc tránh nhầm

1. `external_labels` không nhất thiết hiện diện trên mọi sample khi query local tại leaf.
2. Khi xuất Federation, leaf có thể gắn các nhãn ngoài đó vào series.
3. `external_labels` của parent tiếp tục có vai trò **khi parent giao tiếp ra ngoài**, không phải tự động sửa những labels vừa được scrape vào TSDB theo ý muốn.
4. Một sample đã có nhãn `cluster` thì external label `cluster` tương ứng không ghi đè nó.

**Không coi `honor_labels: true` và `external_labels` là hai tên cho cùng chức năng.** Một cái xử lý va chạm labels khi scrape; cái kia thêm labels trong các kênh giao tiếp bên ngoài khi chưa có.

## 9. `honor_timestamps`: giữ thời điểm quan sát gốc

Ở federation, `/federate` xuất samples có **timestamp của sample nguồn**. Theo tài liệu cấu hình Prometheus, `honor_timestamps` mặc định là `true`:

```yaml
honor_timestamps: true
```

Khi bật, parent lưu timestamp của sample được nguồn xuất, thay vì coi thời điểm parent scrape là timestamp quan sát của metric.

### Ví dụ

```text
12:00:00  Exporter được leaf scrape: metric=10 @12:00:00
12:00:47  Regional scrape /federate
12:00:47  Regional nhận metric=10 nhưng timestamp gốc vẫn 12:00:00
12:01:02  Global scrape regional /federate
12:01:02  Global có thể giữ metric=10 @12:00:00
```

Nhờ đó:

```promql
time() - timestamp(service:http_requests:rate5m)
```

có thể phản ánh **độ cũ của sample đã được ghi tại nguồn** trong chuỗi nhiều tầng (nếu timestamp được giữ xuyên suốt).

### Tắt `honor_timestamps` có hệ quả nghiêm trọng

```yaml
honor_timestamps: false
```

Tầng regional/global có thể gán timestamp theo **thời điểm federation scrape**, khiến sample cũ trông **mới hơn**. Điều này làm:

- metrics freshness bị sai;
- Counter/reset và `rate` thay đổi ngữ nghĩa theo sampling ở parent;
- lỗ hổng dữ liệu có thể bị “làm mượt” giả tạo;
- việc truy vết từ alert global về raw leaf trở nên khó.

**Không tắt timestamp preservation chỉ để chữa một dashboard báo data cũ.** Phải xử lý nguyên nhân scrape/lag; nếu chọn restamp có chủ đích, phải ghi rõ contract và kiểm chứng kết quả.

## 10. Phân biệt bốn loại thời điểm

| Loại thời điểm | Ví dụ | Mục đích |
| --- | --- | --- |
| **Event time** của nghiệp vụ | Một payment lỗi lúc 11:59:59 | Nằm trong event metric/log nếu instrument |
| **Leaf sample timestamp** | Scrape metric lúc 12:00:00 | Timestamp của chuỗi time series |
| **Federation scrape time** | Regional đọc lúc 12:00:47 | Khi upstream request diễn ra |
| **Query evaluation time** | Grafana query tại 12:01:10 | Mốc PromQL `time()` sử dụng |

**Không đồng nhất event time với sample timestamp.** Counter phát sinh bởi event có thể tăng giữa hai scrapes; timestamp sample là thời điểm Prometheus quan sát Counter, trừ trường hợp exporter cung cấp explicit timestamp.

Trong một chuỗi federated chuẩn giữ timestamps:

\[
\mathrm{age}_{\mathrm{sample}}(t)=
t_{\mathrm{query}}-t_{\mathrm{sample\ origin}}.
\]

Độ tuổi này bao gồm thời gian chờ từ leaf đến parent/global nhưng **không đo riêng** HTTP latency từng hop. Cần cả federation scrape metrics để biết hop nào chậm.

## 11. Giới hạn lịch sử số một: `/federate` không tự backfill

Giả sử leaf giữ **30 ngày** lịch sử. Hôm nay regional mới cấu hình federation:

```text
Leaf TSDB:      [30 ngày trước ---------------------- hôm nay]
Regional TSDB:                                    [bắt đầu...]
                                                     ^
                                           job federation mới chạy
```

Regional **không được tự nhận 30 ngày sample cũ**. Nó bắt đầu lưu những samples hiện thời có thể lấy được trong mỗi lần `/federate`, và tích lũy thành lịch sử của **những lần nó đã federate**.

### Vì sao?

`/federate` sử dụng **instant vector selectors** tại hiện tại, không phải `query_range` với `start/end/step`. Mỗi lần scrape không nhận tất cả samples cũ của một series.

### Hai kết luận cần tách bạch

- **Retention dài ở leaf** không làm history ở parent tự đầy đủ.
- **Retention dài ở parent** chỉ giữ những samples parent thực sự đã ingest; nó không phục hồi samples bị skip trước đó.

Nếu cần chuyển lịch sử cũ, phải dùng **giải pháp backfill/migration/query aggregation khác**, có thiết kế kiểm tra labels/timestamps và khả năng tương thích; không thêm `start=...` vào `/federate` rồi mong nó chuyển đúng như `query_range`.

## 12. Giới hạn lịch sử số hai: mỗi hop có retention độc lập

Một topology giả định:

| Tầng | Scrape nguồn | Retention local | Độ chi tiết dự kiến |
| --- | --- | --- | --- |
| Leaf | 15s từ exporter | 7 ngày | Pod/instance-level |
| Regional | 60s từ leaf | 30 ngày | Service-level đã record hoặc selected raw |
| Global | 120s từ regional | 180 ngày | Region/service-level |

### Câu hỏi: Global có 180 ngày dữ liệu chi tiết 15s không?

**Không.** Global giữ tối đa 180 ngày của **những points đã ingest ở nhịp federation 120s**, có thể còn ít hơn nếu sau một số outage nó không nhận samples. Những điểm 15s bị bỏ trên đường đi không nằm trong global TSDB.

### Nếu leaf có retention ngắn hơn regional thì sao?

Leaf retention 7 ngày không tự cắt dữ liệu **đã federate và lưu tại regional**. Regional có thể giữ sampled/aggregated points trong 30 ngày. Nhưng regional cũng không truy xuất lại các khoảng thiếu ở leaf sau khi leaf xóa chúng.

**Retention là chiều sâu lưu trữ; scrape/federation interval là độ phân giải lấy mẫu.** Hai trục này không thay thế nhau.

## 13. Giới hạn chu kỳ thu thập: không thể “đọc bù” điểm đã bị bỏ

Cho một metric đơn giản với giá trị nguồn thay đổi mỗi 15 giây:

| Leaf timestamp | Giá trị |
| --- | ---: |
| 12:00:00 | 10 |
| 12:00:15 | 15 |
| 12:00:30 | **100** (spike) |
| 12:00:45 | 14 |
| 12:01:00 | 16 |

Nếu regional chỉ scrape tại **12:00:05** và **12:01:05**, nó có thể nhận giá trị **10** rồi **16**. Điểm **100** ở 12:00:30 **không được chuyển**. Tầng global scrape regional lại không thể tái tạo spike đã mất.

### Phân biệt sampling và aggregation

- **Sampling:** chọn một số mẫu theo thời điểm, có thể bỏ đỉnh/trough.
- **Aggregation:** tính phép có ý nghĩa trên một cửa sổ hoặc tập series, ví dụ `max_over_time`, `sum by`, `increase`.
- **Recording rule:** lưu kết quả aggregation ở nguồn theo lịch trước khi federation.

Nếu cần phát hiện spike ngắn, có thể record **window max/min** hoặc histogram/counter features ở leaf, thay vì mong global tự tính chúng từ một vài snapshots.

## 14. Công thức cơ hội lấy mẫu qua nhiều tầng

Giả sử mỗi tầng lấy snapshot gần nhất và intervals tương đối đều:

- `I_0`: leaf scrape exporter.
- `I_1`: regional scrape leaf.
- `I_2`: global scrape regional.

Trong thời gian quan sát `T`, số **lần global có cơ hội scrape** xấp xỉ:

\[
N_{\mathrm{global\ scrapes}}\approx \frac{T}{I_2}.
\]

Nhưng số **sample mới khác timestamp** mà global thật sự nhận có thể **ít hơn nữa** khi regional không có sample mới, source timestamp bị giữ nguyên, target down, hoặc sample bị loại.

### Ví dụ một giờ

```text
I0 = 15s  -> khoảng 240 lần leaf scrape mỗi giờ
I1 = 60s  -> khoảng 60 lần regional scrape mỗi giờ
I2 = 120s -> khoảng 30 lần global scrape mỗi giờ
```

Global có khoảng **30 cơ hội** lấy snapshot/giờ, không phải 240. **Không được suy rằng chính xác 30 unique samples**: các phases, lỡ scrape, duplicates, stale lookback và recording rule intervals đều ảnh hưởng.

### Tỷ lệ điểm có thể giữ ở hai tầng

Nếu mọi hop thành công và source changes đủ thường xuyên, tỷ lệ cơ hội lấy mẫu ở global so với leaf là gần:

\[
\frac{I_0}{I_2}=\frac{15}{120}=12.5\%.
\]

**12,5% chỉ là tỷ lệ opportunity trong mô hình đều**, không phải fidelity score và cũng không phải “87,5% giá trị nghiệp vụ chắc chắn bị mất”. Một Counter tăng đều có thể vẫn ước lượng rate tổng quát; spike 10 giây có thể biến mất hoàn toàn.

## 15. Với nhiều tầng, các sample timestamps có thể không đều

Giả sử regional scrape leaf ở thời điểm không đồng bộ với leaf scrape:

```text
Leaf samples:     00s    15s    30s    45s    60s    75s
Regional scrape:    05s                52s           81s
Regional gets:    @00s               @45s          @75s
```

Khoảng cách giữa các samples regional **45s, rồi 30s**, dù scrape interval của regional trong ví dụ không đều. Khi timestamp gốc được giữ, query ở regional phản ánh **gaps thực của source samples đã lấy**.

### Hệ quả lên PromQL

1. `rate(metric[1m])` yêu cầu **ít nhất hai điểm phù hợp trong cửa sổ**; nếu không đủ, có thể trả rỗng.
2. `increase` trên các Counter points thưa phụ thuộc nội suy/extrapolation và việc có quan sát resets.
3. `irate` dựa trên **hai điểm cuối**, dễ biến động khi interval/federation bị gián đoạn.
4. `avg_over_time` cho trung bình **theo sample count**, không phải luôn là time-weighted integral chính xác.
5. `histogram_quantile` cần các bucket/histogram samples đầy đủ và nhất quán ở từng evaluation point.

Một dashboard có `step=15s` **không tạo thêm raw 15s samples** ở parent. Nó chỉ evaluate nhiều lần trên tập points đã có, thậm chí có thể hiển thị cùng giá trị cũ ở nhiều step do lookback.

## 16. Mô hình độ trễ nhiều tầng: các kỳ lấy mẫu cộng dồn

Xét một sự kiện thay đổi giá trị metric ngay sau khi leaf vừa scrape. Để thay đổi được ghi ở global, nó có thể phải chờ:

1. Lần **leaf scrape exporter** kế tiếp.
2. Lần **regional scrape `/federate`** kế tiếp.
3. Lần **global scrape regional `/federate`** kế tiếp.
4. Thời gian scrape, xử lý, ghi TSDB và đến khi query có thể đọc.

Nếu ba lịch đều thành công và không có hàng đợi nội bộ đáng kể, một **mô hình upper-bound đơn giản cho sự chờ do lịch** là:

\[
L_{\mathrm{schedule}} \lesssim I_0+I_1+I_2.
\]

Đây **không phải SLA do Prometheus bảo đảm**; timeout, retry, thiếu nhãn, lỗi ingest, scrape mất kỳ, source stale hoặc network partition đều có thể tạo độ trễ lớn hơn và thậm chí data gap vĩnh viễn.

### Ví dụ

```text
Leaf scrape interval     I0 = 15s
Regional federation      I1 = 60s
Global federation        I2 = 120s
-----------------------------------
Tổng cơ hội chờ lịch         ≈ 195s = 3 phút 15 giây
```

Trong mô hình sự kiện đến ngẫu nhiên **đều và các phases độc lập**, thời gian chờ lịch kỳ vọng sơ bộ:

\[
E[L_{\mathrm{schedule}}]\approx
\frac{I_0+I_1+I_2}{2}=97.5\ \mathrm{s}.
\]

**Không dùng 97,5 giây làm p50/p95 SLA thật**: lịch scrape thường có phase cố định, có thể đồng bộ hoặc lệch pha; thời gian xử lý và rủi ro lỗi không phân phối đều đơn giản.

## 17. Timeline chi tiết: thay đổi lúc 12:00 chưa chắc hiện ngay

Giả sử các lịch có pha:

| Sự kiện | Thời điểm | Giá trị nhìn thấy |
| --- | --- | --- |
| Payment failure bắt đầu | 12:00:01 | Counter bắt đầu tăng ở ứng dụng |
| Leaf scrape | 12:00:15 | Leaf đọc Counter mới, sample @12:00:15 |
| Regional federate | 12:01:00 | Regional nhận sample @12:00:15 |
| Global federate | 12:02:00 | Global nhận sample @12:00:15 |
| Grafana query global | 12:02:10 | Có thể đọc điểm @12:00:15 |

Khi query ở 12:02:10:

```promql
time() - timestamp(http_requests_total{service="payments"})
```

giá trị có thể là **115 giây** — tuổi sample từ 12:00:15 đến 12:02:10. Lỗi nghiệp vụ bắt đầu 12:00:01 nên **event-to-visible** khoảng 129 giây trong ví dụ, không đúng bằng sample-age.

### Tại sao phải tách hai độ trễ?

- **Sample age** đo “điểm metric này được quan sát lúc nào?”
- **Event-to-query delay** còn bao gồm thời gian ứng dụng cập nhật metric và chờ leaf scrape.
- **Federation transport delay** đo từ một sample đã có ở nguồn đến khi sample được thấy ở tầng đích.

Nếu chỉ nhìn `time()-timestamp` mà không thấy một series mới trong vài phút, có thể bỏ sót sự cố ở **discovery hoặc exporter**. Cần thêm link/scrape health và telemetry independent.

## 18. Độ trễ không đơn giản là “mỗi hop cộng đúng một interval”

Mô hình `I_0+I_1+I_2` có ích để **sizing độ tươi**, nhưng có nhiều ngoại lệ:

- Khi các lịch **sát nhau thuận lợi**, sample có thể đi qua hai hop rất nhanh.
- Khi lệch pha xấu, mỗi hop có thể đợi gần trọn interval.
- Khi cùng timestamp đã có ở regional, global scrape nhiều lần có thể **không tạo sample mới**.
- Khi một scrape timeout hoặc thất bại, phải chờ **kỳ sau**, tạo độ trễ thêm một hoặc nhiều intervals.
- Khi nguồn trả 429/503 hoặc TSDB truy vấn chậm, parent có thể bị ngắt request.
- Khi nhìn dữ liệu ở Grafana, query interval/panel refresh có thể thêm độ trễ **quan sát bởi người dùng**.

### Mô hình vận hành đầy đủ hơn

\[
L_{\mathrm{end\!-\!to\!-\!end}}
\approx L_{\mathrm{producer}}+
\sum_i(L_{\mathrm{wait},i}+L_{\mathrm{scrape},i}+L_{\mathrm{ingest},i})
+L_{\mathrm{query/refresh}}.
\]

**Không dùng biểu thức này để hứa hard bound:** chỉ một target outage kéo dài cũng khiến `L` vô hạn đối với samples chưa có ở tầng trên. Dùng nó để nhận diện **chỗ cần instrument và những khoản không nằm trong interval**.

## 19. Chọn cadence: đâu là interval thích hợp cho từng cấp?

Một mô hình thiết kế tham khảo:

| Tầng | Scrape interval ví dụ | Nhu cầu |
| --- | --- | --- |
| Leaf → exporter | 15s | Chẩn đoán nhanh, local alerts và latency/CPU chi tiết |
| Regional → leaf | 30–60s | Tổng hợp service-level, dashboards vùng |
| Global → regional | 60–120s | Global overview, trend, capacity và business SLO phù hợp |

**Không có chuẩn “15/60/120” bắt buộc.** Chọn theo yêu cầu phát hiện sự cố, metric semantics, query volume, số targets, độ lớn `/federate` payload và ngân sách CPU/network.

### Công thức kiểm tra độ phân giải tối thiểu

Nếu alert tại global phải phát hiện một tình huống trong **60 giây**, topology có `I_2=120s` đã không thể bảo đảm điều đó, ngay cả khi regional/leaf chạy rất nhanh. Cần một trong các lựa chọn:

- chạy alert ở **leaf/regional** gần nguồn;
- giảm federation cadence nếu chi phí cho phép;
- chuyển sang dữ liệu gần real-time qua backend/remote write có SLO phù hợp;
- dùng alerting pipeline chuyên trách (không phụ thuộc toàn bộ multi-hop sampling).

## 20. Scrape interval không phải dashboard query step

Ba nút điều khiển phổ biến:

- **`scrape_interval`:** Prometheus lấy data từ target bao lâu một lần.
- **`evaluation_interval`:** Prometheus tính recording/alerting rules bao lâu một lần.
- **`query_range.step`:** Grafana/HTTP API muốn engine đánh giá biểu thức ở các mốc cách nhau bao lâu.

Ví dụ:

```text
Leaf: scrape 15s, rule evaluation 30s
Regional: federation scrape 60s
Global: federation scrape 120s
Grafana: query_range step 10s
```

Grafana có thể trả hàng trăm evaluation timestamps cách nhau 10s, **nhưng điểm nguồn global vẫn chỉ đến ở nhịp federation ~120s**. Query instant selector có thể chọn lại **last recent sample** trong mỗi step, khiến biểu đồ trông “mượt” dù không có dữ liệu mới.

### Đọc số điểm khác nhau thay vì chỉ xem chart line

```promql
count_over_time(service:http_requests:rate5m[1h])
```

Trong điều kiện sample timestamps được bảo toàn và không trùng, số points trong 1h thường gần số lần global **thực sự ingest** sample riêng biệt. **Không mặc định đúng 30**, vì federation lỡ kỳ, source chậm, empty/missing và boundary của cửa sổ làm biến thiên kết quả.

## 21. Rate trên Counter có thể sai lệch khi bỏ các samples trung gian

Một Counter được scrape tại leaf:

| Thời điểm | Counter | Diễn giải |
| --- | ---: | --- |
| 12:00:00 | 1000 | Bình thường |
| 12:00:15 | 1050 | Tăng 50 |
| 12:00:30 | 3 | Replica restart, Counter reset |
| 12:00:45 | 30 | Tăng sau restart |
| 12:01:00 | 80 | Tiếp tục tăng |

Leaf có thể dùng `rate(http_requests_total[5m])` và **thấy reset** vì có các samples trước/sau.

Nếu regional chỉ lấy Counter tại **12:00:00=1000** và **12:01:00=80**, bộ dữ liệu đã thiếu phần chuyển tiếp. `rate` có thể coi mức giảm là một reset và ước lượng lượng tăng từ hai mốc, nhưng nó **không biết đầy đủ các increments đã xảy ra giữa hai mốc**, và không biết có một hay nhiều resets.

### Trường hợp nguy hiểm hơn: reset bị che

```text
12:00:00  Counter = 1000
12:00:30  Restart -> Counter = 0
12:01:00  Counter = 1200
```

Nếu regional chỉ thấy `1000 → 1200`, **reset hoàn toàn bị che** và `rate` có thể đếm thấp so với tổng events thực.

**Kết luận:** Federation chỉ lấy snapshots có thể làm giảm độ chính xác Counter rate khi reset/burst nằm giữa các mốc. Đây là lý do nên tính `rate` **gần nguồn** rồi record kết quả được thiết kế cho tầng trên, hoặc truyền raw samples đầy đủ bằng cơ chế khác nếu cần dữ liệu chính xác.

## 22. Recording rules ở leaf giảm tải nhưng không loại hết giới hạn sampling

Tại **leaf Prometheus**, tạo các recording rules quan trọng:

```yaml
groups:
  - name: api-sli-local
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{job="api"}[5m])
          )

      - record: service:http_requests_5xx:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{job="api",code=~"5.."}[5m])
          )
```

Regional federation chỉ lấy:

```yaml
params:
  "match[]":
    - '{__name__=~"service:http_requests.*:rate5m"}'
```

**Ý nghĩa:** Leaf đã làm công việc nặng trên raw samples dày, và gửi ít service-level series lên regional. Regional không cần quét mọi instance/route raw Counter để dựng service chart.

### Vẫn còn giới hạn

- Recording metric được cập nhật **theo group interval 30s**.
- Regional scrape mỗi 60s vẫn có thể **bỏ qua một số recorded rate points**.
- Global lại lấy regional mỗi 120s và bỏ thêm intermediate points.
- Một spike cực ngắn trong đầu vào có thể bị làm mịn bởi `rate[5m]` trước cả khi federation.

**Pre-aggregation thay đổi loại thông tin giữ được; không biến Federation thành streaming hay historical replay.**

## 23. Giữ đúng ngữ nghĩa ratio: numerator và denominator

Nếu leaf chỉ record **ratio 5xx theo service**, global không thể lấy trung bình các ratios của nhiều services để ra tỷ lệ toàn region chính xác khi mỗi service có traffic khác nhau.

Một lựa chọn đáng tin hơn là federate cả:

```promql
service:http_requests:rate5m
service:http_requests_5xx:rate5m
```

Sau đó ở regional/global:

```promql
sum by (region) (
  service:http_requests_5xx:rate5m
)
/
sum by (region) (
  service:http_requests:rate5m
)
```

**Lưu ý:** `region` phải hiện diện trên các series, ví dụ thông qua labels phù hợp ở source và federation. Nếu dữ liệu đến từ nhiều clusters có freshness không đồng đều, tỷ lệ toàn vùng là **ước lượng từ những sampled rate values đã federate**, không phải tỷ lệ tuyệt đối chính xác của mọi request trong cùng một khoảng.

### Không nên làm

```promql
# SAI khi traffic từng service khác nhau
avg by (region) (service:http_5xx_ratio:rate5m)
```

**Nguyên tắc:** lưu các thành phần có thể tổng hợp (numerator/denominator), rồi mới tính ratio ở cấp cao, đồng thời kiểm soát lệch thời gian giữa các thành phần.

## 24. Histogram và p95: không gộp trung bình các quantiles

Classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (cluster, service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Ở leaf, nên cân nhắc recording **bucket rates đã gộp đúng scope nhưng giữ `le`**:

```yaml
groups:
  - name: latency-buckets
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds_bucket:rate5m
        expr: |
          sum by (cluster, service, le) (
            rate(http_request_duration_seconds_bucket{job="api"}[5m])
          )
```

Ở global:

```promql
histogram_quantile(
  0.95,
  sum by (region, le) (
    service:http_request_duration_seconds_bucket:rate5m
  )
)
```

**Không thể lấy trung bình p95 của các services** để có p95 global. Cũng không bỏ `le` trước khi gọi `histogram_quantile`. Với native histograms, cách `sum(rate(native_histogram[5m]))` khác theo sample type; khi federate, Prometheus hiện hành yêu cầu **`scrape_native_histograms: true`** ở scraping parent để có thể nhận native histogram payload qua protobuf, và phải kiểm tra version/protocol.

### Vấn đề thời gian giữa các buckets

Nếu tất cả bucket series tại cùng một source được ghi theo một evaluation timestamp, một response federation có thể mang chúng cùng mốc. Nhưng nếu các regions lệch vài phút, query global vẫn có thể cộng **histogram rates ở các mốc thời gian nguồn khác nhau**, tạo một “global p95 hiện tại” thiếu nhất quán. Muốn SLO cực kỳ nghiêm ngặt, cần thiết kế timestamp alignment/data completeness và query backend phù hợp.

## 25. Gauge có spike và Counter có reset — chọn loại aggregation phù hợp

| Metric | Nếu chỉ federate current value | Cách giữ thông tin tốt hơn |
| --- | --- | --- |
| CPU usage gauge | Spike 10s có thể biến mất | Record `max_over_time`/quantile theo cửa sổ ở leaf |
| Memory working set gauge | Trông ổn định dù có peak ngắn | Record window max, alert local nếu cần |
| HTTP Counter | Mất samples/reset giữa lần lấy | Record rate/increase gần nguồn |
| Histogram buckets | Chỉ có snapshots thưa; p95 global thiếu đồng bộ | Record aggregated bucket rates, giữ `le` |
| `up` | Link target ở leaf thay đổi nhanh có thể bị bỏ | Meta-monitoring ở nhiều tầng |
| Recording ratio | Có thể giữ số nhưng mất tử/mẫu | Record numerator và denominator để roll-up |

**Không có một phép recording giải quyết mọi mục tiêu.** Dùng Counter rate cho throughput, histogram cho latency distribution, max window cho spike, và chọn interval theo SLO cần quan sát.

## 26. Staleness: metric ngừng xuất hiện không giống federation target down

Prometheus phải giải quyết hai câu hỏi:

1. **Source metric không còn được xuất** (ứng dụng dừng/phép đo bị drop).
2. **Đường Federation bị lỗi** (parent không scrape được `/federate`).

Chúng **không đồng nghĩa**. Một link `/federate` có thể trả HTTP 200 nhưng thiếu một series vì nó đã stale tại leaf; ngược lại, link có thể `up=0` dù series lịch sử vẫn còn trong TSDB parent.

### Với instant vector selector

PromQL tại mốc `t` thường chọn sample gần nhất trước `t` trong **lookback period**, mặc định khoảng **5 phút**, nếu không có staleness marker ngăn việc chọn. Khi đã có staleness marker, instant selector sẽ bỏ series ở các mốc sau marker.

### Timestamp gốc qua federation cần lưu ý riêng

Do `/federate` cung cấp **explicit timestamps**, hành vi phát sinh staleness trong parent có thể **khác** scraping thông thường gán timestamp của scrape. Không mặc định một series bị missing sẽ biến mất lập tức theo cùng cách ở mọi phiên bản/cấu hình.

Đặc biệt phải kiểm tra `track_timestamps_staleness` (xem mục 28) và phân biệt:

- metric bị omit khỏi response;
- federation target toàn bộ bị lỗi;
- nguồn liên tục xuất **cùng một timestamp cũ**.

## 27. Lookback mặc định 5 phút: vì sao chart có “giá trị ma”?

Giả sử global đã lưu sample cuối:

```text
12:00:00  metric=42 @12:00:00
12:01:00  global query => có thể vẫn thấy 42
12:03:00  global query => có thể vẫn thấy 42
12:06:00  global query => không còn sample đủ mới (nếu không có điểm mới)
```

Với lookback ~5 phút, instant selector có thể trả giá trị cũ trong khoảng đó nếu không có stale marker loại nó.

### Sai lầm

```promql
service:http_requests:rate5m > 0
```

Một số service có thể **trông vẫn có traffic** dù không nhận recorded sample mới trong vài phút. Nếu Grafana tô đường liên tục, người vận hành có thể không thấy data freshness đang xấu.

### Chỉ số phụ cần có

```promql
time() - timestamp(service:http_requests:rate5m)
```

Xem tuổi sample, **không chỉ giá trị**. Tuy nhiên expression này cũng có thể rỗng nếu series đã rơi khỏi lookback, nên cần monitor riêng sự **vắng mặt** và health của federation jobs.

### Không kéo dài lookback để “chữa” thiếu data

Tăng `--query.lookback-delta` có thể khiến dữ liệu cũ tồn tại trong instant query lâu hơn và làm dịch vụ đang chết trông khỏe. Đó **không phải** cơ chế tăng data freshness hay backfill.

## 28. `track_timestamps_staleness`: tùy chọn cần hiểu khi federate

Tài liệu `scrape_config` hiện hành có trường:

```yaml
track_timestamps_staleness: true
```

Theo mô tả chính thức, khi bật, Prometheus sẽ theo dõi staleness của **metrics có explicit timestamps** và chèn stale marker khi metric không còn trong response hoặc target down. Mặc định được mô tả là `false`.

### Một job federation có chủ đích theo dõi missing

```yaml
scrape_configs:
  - job_name: federate-services
    scrape_interval: 60s
    scrape_timeout: 20s
    metrics_path: /federate
    honor_labels: true
    honor_timestamps: true
    track_timestamps_staleness: true
    params:
      "match[]":
        - '{__name__=~"service:.*"}'
    static_configs:
      - targets: ["prom-leaf:9090"]
```

### Điều này giải quyết được gì?

Nếu một metric **biến mất khỏi response** hoặc **federation target lỗi**, tracked-series có thể được đánh stale theo thiết kế và không bị giữ như current value trong suốt phần còn lại của lookback.

### Điều này không giải quyết được gì?

Nếu endpoint vẫn trả **một sample cùng timestamp cũ** ở các scrape mới (vì metric nguồn không có sample mới), series đó **vẫn hiện diện trong payload**. Staleness tracking không thay thế freshness check `time()-timestamp`.

**Cần kiểm tra hành vi theo Prometheus version và workload** trước rollout; không bật như một “magic fix” mọi khoảng trống.

## 29. Link `up` khác ứng dụng `up`

Khi global scrape regional:

- Global tạo series `up` cho **federation target** từ chính scrape loop của global.
- Regional có thể xuất qua `/federate` các series `up` của **ứng dụng hoặc leaf targets**.

Vì `honor_labels: true`, các series `up` nguồn giữ nhãn `job/instance` của nguồn; `up` link federation có nhãn `job=federate-region` và `instance=prom-regional-1:9090`.

### Hai câu hỏi khác nhau

```promql
# Ở global: đường Global -> Regional có scrape được?
up{job="federate-region"}

# Ở global: ứng dụng có được leaf scrape thành công ở nguồn?
up{job="api",cluster="prod-a"}
```

**Một link UP=1 không có nghĩa mọi application UP=1.** Và application `up` từ nguồn qua federation có thể **trễ** theo chu kỳ nhiều tầng, ngay cả khi link mới nhất UP.

### Nếu global không federate app `up`

Query ứng dụng sẽ **rỗng** vì selector `match[]` không chọn nó. Đó là quyết định topology, không tự chứng minh ứng dụng down. Để giám sát tầng cao, có thể record và federate một số **health summaries**, nhưng nên có meta-monitoring độc lập cho từng liên kết.

## 30. Freshness bằng PromQL: đo đúng thứ cần biết

Một panel ở **global**:

```promql
# Tuổi của sample hiện diện, đơn vị giây.
time() - timestamp(service:http_requests:rate5m)
```

Giám sát tuổi theo cluster:

```promql
max by (cluster) (
  time() - timestamp(service:http_requests:rate5m)
)
```

Để xem **phạm vi series hiện còn thấy**:

```promql
count by (cluster) (service:http_requests:rate5m)
```

Và link federation:

```promql
up{job=~"federate-.*"}
```

### Hai cạm bẫy

1. `max by(cluster)` chỉ tính trên **các series đang có trong instant vector**. Nếu series nào đã biến mất hoàn toàn, nó không góp vào `max`. Vì vậy vẫn cần expected target/series inventory và absence alert.
2. `time()-timestamp(...)` không đo **event age** hay HTTP transport latency thuần; nó đo tuổi của sample do engine chọn tại evaluation time.

Nếu requirements nói “global dữ liệu không quá 2 phút”, không chọn `scrape_interval=120s` và ba tầng rồi tự mặc định đạt yêu cầu. Phải benchmark end-to-end, tính cả leaf scrape và user refresh.

## 31. Recording rule freshness có thể tốt hơn, nhưng cần đo hai nhịp

Nếu leaf ghi:

```yaml
groups:
  - name: service-rate
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="api"}[5m])
          )
```

thì ngay cả khi source scraper lấy Counter mới mỗi 15s, recording output chỉ có **mốc tính mới khoảng mỗi 30s**. Regional federate mỗi 60s và global mỗi 120s càng làm chênh lệch tăng.

### Vì sao còn có độ cũ phía recording input?

`rate(...[5m])` dùng **cửa sổ 5 phút** để làm mượt Counter, nên một giá trị được ghi lúc 12:00 không đại diện cho tất cả requests **riêng lúc 12:00**. Nó là tốc độ được ước lượng từ samples gần thời điểm đánh giá.

Tách ba khái niệm:

- **Cửa sổ tính toán**: 5 phút dữ liệu nguồn.
- **Kỳ recording evaluation**: 30 giây.
- **Kỳ federation scrape**: 60 hoặc 120 giây.

Không cộng **5 phút rate window** vào latency như thể mỗi rate đợi đủ 5 phút sau sự kiện rồi mới phát; khi dữ liệu quá khứ sẵn có, `rate` có thể tính ngay ở kỳ evaluation. Tuy vậy, việc smoothing khiến sự kiện đột ngột cần thời gian để tác động đầy đủ lên rate.

## 32. Alerting qua global Federation: chọn vị trí theo thời gian phản ứng

Một alert page cho CPU throttling kéo dài 30 giây có thể yêu cầu:

```text
Phát hiện trong tối đa 60s từ khi sự cố bắt đầu
```

Nếu topology có **regional 60s + global 120s**, chỉ riêng lịch federation đã có khả năng vượt yêu cầu, chưa kể leaf scrape và rule evaluation. Cần chuyển **alerting rules quan trọng xuống leaf** hoặc nơi có dữ liệu đủ mới.

### Gợi ý phân bổ alert

| Loại alert | Vị trí thường hợp lý | Vì sao |
| --- | --- | --- |
| Target xuống, ứng dụng lỗi đột ngột | **Leaf** | Nhìn chi tiết và nhanh |
| SLO burn rate nhanh | Leaf / query backend có dữ liệu gần realtime | Tránh multi-hop lag |
| Một vùng mất nhiều services | Regional | Có tổng hợp nhiều clusters nhưng đủ gần |
| Capacity toàn bộ fleet | Global | Không cần phản ứng trong vài giây |
| Xu hướng traffic theo tháng | Global/reporting | Quan trọng độ bao phủ dài hạn hơn 15s raw |
| Một federation link lỗi | **Parent giám sát link** và bên ngoài | Không phụ thuộc app metrics đã federate |

### Mẫu alert freshness (phải tùy biến)

```yaml
groups:
  - name: global-federation-freshness
    interval: 30s
    rules:
      - alert: GlobalFederatedSampleTooOld
        expr: |
          max by (cluster) (
            time() - timestamp(service:http_requests:rate5m)
          ) > 240
        for: 5m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Dữ liệu federation của cluster cũ hơn 4 phút"

      - alert: GlobalFederationLinkDown
        expr: |
          up{job="federate-region"} == 0
        for: 3m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Không scrape được regional /federate"
```

**Đây không phải cấu hình copy-paste production.** `max` không nhận biết cluster đã mất hoàn toàn; điều kiện missing/expected inventory phải được xây riêng. Ngưỡng 240s cũng không phù hợp mọi interval. Nên có meta-monitoring độc lập nếu global Prometheus itself down.

## 33. Phát hiện “No Data” bằng expected inventory, không đoán từ `absent()`

`absent(service:http_requests:rate5m)` hữu ích khi **toàn bộ metric name không có series nào**. Nhưng nó **không tự biết** cluster A đã biến mất trong khi cluster B vẫn còn.

### Tình huống

```text
Expected clusters: prod-a, prod-b, prod-c
Actual federation: prod-a, prod-c
```

```promql
absent(service:http_requests:rate5m)
```

sẽ **không báo** cluster `prod-b` bị thiếu vì các cluster khác vẫn còn metric.

### Mẫu so với inventory ở cùng backend

Giả sử một metric **expected inventory** đáng tin cậy được cung cấp độc lập:

```text
monitoring_cluster_expected{cluster="prod-a"} 1
monitoring_cluster_expected{cluster="prod-b"} 1
monitoring_cluster_expected{cluster="prod-c"} 1
```

Có thể so:

```promql
monitoring_cluster_expected
unless on (cluster)
count by (cluster) (
  service:http_requests:rate5m
)
```

Kết quả gồm **expected clusters không có series** trong metric được chọn. Nhưng nếu service metric hợp lệ không tồn tại ở một cluster (ví dụ cluster chỉ có batch jobs), rule sẽ false positive. Inventory và metric contract phải khớp.

### Thiết kế tốt hơn cho nhiều cấp

- Inventory clusters/services là nguồn dữ liệu độc lập với chính federation path cần theo dõi.
- Meta-monitoring system theo dõi targets link `up`, expected series và data age.
- Có cảnh báo về **vắng mặt toàn bộ metrics**, **một cluster thiếu**, và **một metric chỉ mới gần đây biến mất**, với ngưỡng khác nhau.

**Không dùng `or vector(0)` trên toàn dashboard để “làm sạch No Data”**: nó có thể che data loss thật và khiến severity bị tính sai.

## 34. `offset` và `@` trong PromQL không sửa được dữ liệu bị bỏ qua

Khi so một chuỗi raw với chuỗi đã federate, bạn có thể dùng:

```promql
service:http_requests:rate5m offset 5m
```

để hỏi giá trị theo mốc 5 phút trước so với evaluation hiện tại; hoặc:

```promql
service:http_requests:rate5m @ 1796553600
```

để hỏi một mốc timestamp cố định (số Unix timestamp chỉ minh họa).

**Giới hạn:**

- `offset 5m` không yêu cầu upstream trả **những points bị bỏ trong lần federation 5 phút trước**.
- `@` chọn thời điểm evaluate query, không tự hồi phục dữ liệu nguồn.
- Range query với `step=15s` ở global cũng không tạo 15s raw samples.

Nếu mục tiêu là so các thành phần đến trễ khác nhau, có thể thiết kế rule với query offset hoặc recording ở nguồn; nhưng **phải thử consistency và hiểu rằng mọi phép offset là thay đổi câu hỏi về thời gian**, không phải phương thức truyền lịch sử.

## 35. Vì sao tăng `--query.lookback-delta` thường làm giám sát kém hơn?

Trong Prometheus, lookback delta mặc định là **5 phút** cho instant vector selection. Nếu ở global dữ liệu mất 7 phút, một operator có thể nghĩ:

```text
Tăng lookback lên 15 phút -> biểu đồ có đường liên tục -> sự cố đã được chữa.
```

Thực tế:

- Các series cũ có thể được chọn lại lâu hơn, làm dashboards **trông khỏe giả**.
- `rate` và `histogram_quantile` vẫn không có đủ raw information đã mất.
- Federation jobs vẫn đang lỗi hoặc chậm.
- Alerts dùng instant selectors có thể bị **trễ phát hiện No Data**.

**Khi cần phân tích khoảng trống có chủ đích**, range selectors như `last_over_time(...[15m])` có thể phục vụ báo cáo “điểm gần nhất trong 15 phút”, nhưng phải **gắn nhãn nó là dữ liệu có thể cũ**, không coi như current value.

## 36. Hạn chế về dữ liệu quá cũ và out-of-order ingest

Khi `honor_timestamps: true`, parent nhận explicit timestamps nguồn. Điều này quan trọng cho correctness nhưng cũng tạo một số giới hạn:

1. Nếu source lùi đồng hồ hoặc gửi timestamp cũ hơn sample đã lưu cho cùng labelset, parent có thể gặp **out-of-order sample**.
2. Nếu hai federation sources gửi cùng metric/labels/timestamp nhưng giá trị khác nhau, có thể gặp **duplicate timestamp conflict**.
3. Nếu source gửi cùng timestamp/giá trị lặp lại, parent thường không có thêm thông tin mới; không coi mỗi scrape thành một independent observation.
4. Nếu source timestamp quá cũ so với retention/head/wal constraints, việc ingest có thể thất bại theo TSDB config/version.
5. Nếu bật `honor_timestamps: false`, parent gán timestamp scrape mới nhưng chỉ **đổi hình dạng triệu chứng**, không sửa collision/source time.

### Những metrics tự giám sát hữu ích

```promql
# Scrape targets có samples out-of-order hoặc duplicate?
increase(prometheus_target_scrapes_sample_out_of_order_total[30m])
increase(prometheus_target_scrapes_sample_duplicate_timestamp_total[30m])
```

**Metric names/labels có thể khác theo phiên bản**, và Prometheus có thể không expose một counter trong một số builds. Kiểm tra `/metrics`, logs và `/targets`. Khi gặp errors, xác minh identity của từng source và xung đột `honor_labels` trước khi động vào cấu hình TSDB out-of-order window.

## 37. Cardinality và kích thước payload `/federate`

Một federation scrape có thể phải:

1. Query instant selector trên source.
2. Vật chất hóa một tập series/labels/timestamps.
3. Serialize exposition (text/protobuf tùy negotiation).
4. Gửi HTTP body đến parent.
5. Parse/ingest các series tại parent.

Nếu match quá rộng, source và parent đều tốn CPU/RAM/network; một response lớn có thể vượt `scrape_timeout` hoặc `sample_limit`.

### Một phép tính sơ bộ

Giả sử match chọn **200.000 active series**, mỗi sample sau serialization trung bình **100 bytes** (giả định minh họa, không phải tỷ lệ TSDB compressed):

\[
D_{\mathrm{response}}\approx
200000\times100=20000000\ \mathrm{bytes}
\approx20\ \mathrm{MB}.
\]

Nếu regional scrape mỗi 60s, egress trung bình khoảng:

\[
20\,\mathrm{MB}/60s\approx0.33\,\mathrm{MB/s}
\]

trước compression/overheads/retries. Nhưng **peak response** vẫn khoảng 20MB mỗi request; source cần tạo response đúng timeout, và concurrent parents có thể nhân tải.

### Dùng recording rules để giảm số series

Nếu 200.000 raw series được tổng hợp thành 200 service-level series, response có thể nhỏ hơn nhiều. Nhưng cái giá là **mất Pod/instance-level detail** ở tầng trên; cần giữ raw tại leaf hoặc lưu ở backend khác nếu muốn drill down.

## 38. `sample_limit`, body size và thời gian scrape

Ở federation job, có thể đặt các guardrails:

```yaml
scrape_configs:
  - job_name: federate-regions
    scrape_interval: 60s
    scrape_timeout: 20s
    metrics_path: /federate
    honor_labels: true
    params:
      "match[]":
        - '{__name__=~"service:.*"}'
    sample_limit: 10000
    body_size_limit: 16MB
    static_configs:
      - targets: ["prom-leaf:9090"]
```

**Hai ngưỡng 10.000/16MB chỉ minh họa**, không đủ cho mọi workload. Nếu payload vượt guardrail, scrape có thể **fail toàn bộ**, không đơn giản “nhận 10.000 samples đầu” rồi thành công.

### Cần cân bằng

| Giảm ngưỡng | Lợi ích | Rủi ro |
| --- | --- | --- |
| `sample_limit` | Bảo vệ ingestion cardinality | Loại mất cả scrape khi nguồn tăng series |
| `body_size_limit` | Hạn chế payload/memory bất thường | Source histogram/labels lớn có thể vượt dù series count thấp |
| `scrape_timeout` | Giới hạn request kéo dài | Fail khi source query chậm |
| `scrape_interval` | Giảm QPS khi tăng interval | Tăng freshness lag và bỏ nhiều samples |

**Không dùng giới hạn như cách “downsample” có trật tự.** Downsampling là chọn/aggregate một tập thông tin theo chủ đích; scrape fail vì quá hạn là data-loss symptom.

## 39. Federation nhiều nguồn và HA: tránh nhập trùng cùng series

Giả sử regional scrape **hai Prometheus replicas** cùng theo dõi một ứng dụng:

```text
Leaf A (replica=a) -> /federate
Leaf B (replica=b) -> /federate
               \      /
                Regional
```

Khi hai source trả các series cùng `job/instance/service`:

- Nếu **labels giống hệt**, parent có thể nhận samples trùng timestamp/khác value hoặc out-of-order.
- Nếu có `replica` label khác nhau, parent lưu **hai series**; query `sum` không được mù quáng cộng cả hai vì sẽ double count.
- Nếu remote backend/global frontend hỗ trợ dedup theo HA replica, phải biết rõ **nó thực hiện ở đâu**; Prometheus federation bản thân không bảo đảm dedup tương đương hệ thống khác.

### Ba lựa chọn kiến trúc

| Lựa chọn | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| Chỉ federate một leader/source active | Ít duplicate | Cần failover khi source lỗi |
| Federate cả hai với replica labels | Dự phòng dữ liệu | Phải dedup có chủ đích trong query/backend |
| Federate regional recording aggregate từ một owner rõ ràng | Ít series, dễ contract | Cần đảm bảo rule owner và khả dụng |

**Không gỡ nhãn `replica` bằng relabeling vô điều kiện** để làm hai streams “trông giống nhau”. Việc đó có thể tạo collisions tệ hơn.

## 40. Bảo mật federation giữa các cluster/regions

`/federate` là endpoint có thể **xuất dữ liệu metric và labels nhạy cảm về topology**. Không để nó public Internet hoặc mở selector quá rộng.

### Ví dụ cấu hình HTTPS cho parent

```yaml
scrape_configs:
  - job_name: federate-secure
    metrics_path: /federate
    scheme: https
    scrape_interval: 60s
    scrape_timeout: 20s
    honor_labels: true
    params:
      "match[]":
        - '{__name__=~"service:.*"}'
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/federate-token
    tls_config:
      ca_file: /etc/prometheus/certs/source-ca.pem
      server_name: prom-leaf.example.invalid
    static_configs:
      - targets: ["prom-leaf.example.invalid:9090"]
```

### Kiểm tra trước production

1. Source có TLS và xác thực phía reverse proxy/web config phù hợp.
2. Chỉ parent được phép gọi `/federate` theo network policy/firewall.
3. Token chỉ có scope đọc metrics cần thiết, không chia sẻ token admin.
4. Không ghi tokens vào `prometheus.yml` hoặc URLs công khai.
5. Không dùng `insecure_skip_verify: true` như giải pháp mặc định.
6. Giới hạn `match[]` tại cả config client và policy source/backend khi có cơ chế phù hợp.
7. Bảo vệ source khỏi truy vấn cardinality lớn gây resource exhaustion.
8. Có meta-monitoring TLS certificate expiry và 401/403.

**`match[]` của parent là lựa chọn theo nhu cầu, không thay thế kiểm soát quyền phía source.** Một client khác có quyền truy cập source có thể gửi `match[]` khác.

## 41. Một Prometheus chạy Agent mode có phục vụ Federation không?

Prometheus Agent mode **không có local PromQL query/TSDB blocks phục vụ truy vấn**, nên nó không phải một nguồn `/federate` có chức năng như **Prometheus server mode**. Đừng xây:

```text
App exporter -> Prometheus Agent -> /federate -> Regional
```

rồi kỳ vọng Regional scrape instant vectors từ Agent.

Thiết kế đúng khi dùng Agent là:

```text
App exporter -> Prometheus Agent -> Remote Write backend
                                    |
                                    v
                           Global query / ruler
```

Nếu cần Federation từ một server cụ thể, dùng **Prometheus server mode** hoặc component/query backend hỗ trợ endpoint tương thích và có rõ semantics. **Không coi mọi receiver Remote Write là Prometheus `/federate` source**.

## 42. Thay Federation bằng Remote Write có giải quyết mọi mất dữ liệu?

Remote Write thường gửi từng sample phát sinh theo queue/WAL và có thể giữ độ chi tiết tốt hơn federation snapshot, **nếu sender/receiver hoạt động và đủ throughput**. Nhưng:

- Receiver outage dài vẫn có thể vượt WAL/retention, gây mất dữ liệu.
- Write relabeling có thể chủ động drop metrics.
- Receiver có quota/429/5xx, latency và ingest/query visibility riêng.
- Remote Write không tự backfill toàn bộ lịch sử cũ trong local TSDB khi vừa bật.
- HA replicas vẫn cần dedup/tenant labels.

**Không đánh đồng “Remote Write gửi samples” với “không bao giờ mất samples”.** Chọn theo yêu cầu fidelity/retention/SLO và vận hành cả sender lẫn receiver.

### Một chiến lược thực dụng

- **Leaf**: Prometheus server giữ vài ngày raw detail cho incident response và local critical alerts.
- **Global**: backend Remote Write hoặc global query cho dữ liệu nhiều cluster khi cần high resolution.
- **Federation**: chỉ lấy một tập **đã tổng hợp và có latency tolerance** cho các view gọn nếu phù hợp kiến trúc.

Có thể kết hợp các cơ chế, nhưng phải tránh việc **ingest trùng một metric** qua cả Federation và Remote Write vào cùng series identity mà không có partition/dedup rõ.

## 43. Dữ liệu “lịch sử” phải được định nghĩa bằng ba chiều

Khi người dùng yêu cầu “global có 90 ngày lịch sử”, cần hỏi/ghi rõ:

| Chiều | Ví dụ | Vì sao quan trọng |
| --- | --- | --- |
| **Retention duration** | 90 ngày | Lâu bao nhiêu sau khi đã ingest |
| **Resolution/fidelity** | 15s raw hoặc 5m aggregate | Biết được spike/reset nào còn quan sát được |
| **Completeness/coverage** | 99,99% expected points | Có những khoảng trống khi federation lỗi không |

Một global TSDB có thể giữ **90 ngày của 120s snapshots** nhưng thiếu hàng nghìn points nguồn. Nó không tương đương **90 ngày raw 15s samples**.

### Nêu hợp đồng dữ liệu mẫu

```text
Local Prometheus:
  retention 7 ngày
  raw scrape resolution 15s
  mục tiêu troubleshooting instance-level

Regional:
  retention 30 ngày
  service rates 30s recorded tại leaf
  federation fetch 60s
  freshness SLO <= 3 phút khi links khỏe

Global:
  retention 180 ngày
  service/region aggregates được federate mỗi 120s
  không cam kết phục hồi raw 15s history
  có cảnh báo data age và missing clusters
```

Những con số trên chỉ là **bản thiết kế minh họa**. Cam kết 3 phút phải được benchmark (mô hình worst-schedule 15+30+60+120 đã lên tới 225s trước overhead), do đó ví dụ này **cần điều chỉnh interval hoặc SLO** trước khi duyệt; không coi nó đã thỏa yêu cầu.

## 44. Lab A — Kiểm tra chính endpoint `/federate` chỉ lấy hiện tại

**Mục tiêu:** thấy rõ `/federate` chọn instant vector hiện tại, không phải `query_range`.

**Điều kiện:** một Prometheus server **lab** đã hoạt động và self-scrape; chỉ cần quyền đọc API.

### Bước 1 — Xem current values

```bash
curl -fsSG 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]=up{job="prometheus"}'
```

Kết quả kỳ vọng là các samples `up` gần hiện tại của job `prometheus`, có labels và timestamps của source. Số series thực phụ thuộc job labels trong môi trường.

### Bước 2 — So với instant query

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus"}'
```

Hai endpoint có thể phản ánh **cùng tập values hiện tại**, nhưng khác exposition/JSON structure. Không kỳ vọng byte output giống nhau.

### Bước 3 — Lấy một khoảng lịch sử

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="prometheus"}' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:10:00Z' \
  --data-urlencode 'step=15s'
```

Đây là **truy vấn historical range API**, không phải federation. Nếu lab không giữ samples ở thời gian minh họa, response có thể rỗng; thay mốc bằng khoảng thời gian lab có dữ liệu.

### Câu hỏi lab

Nếu source có 41 points trong range 10 phút nhưng `/federate` chỉ trả một điểm hiện tại, có phải `/federate` bị lỗi?

**Đáp án:** Không. Đó là **đúng hợp đồng** của Federation. Muốn backfill 41 points, cần đường lịch sử chuyên biệt, không chỉ tăng `match[]`.

## 45. Lab B — Thiết lập một hop Federation trong staging

**Điều kiện:** hai Prometheus **server mode** lab, gọi là `leaf:9090` và `regional:9090`, có network và dung lượng lưu trữ riêng. Không dùng cấu hình production.

### Leaf

Leaf tự scrape một exporter lab mỗi 15s:

```yaml
# Trích đoạn prometheus.yml tại leaf
global:
  scrape_interval: 15s
  external_labels:
    cluster: lab-a
    region: lab-region

scrape_configs:
  - job_name: demo-api
    static_configs:
      - targets: ["demo-exporter:8080"]
```

### Regional

Regional chọn riêng metric nguồn từ leaf:

```yaml
# Trích đoạn prometheus.yml tại regional
scrape_configs:
  - job_name: federation-leaf
    scrape_interval: 60s
    scrape_timeout: 20s
    metrics_path: /federate
    honor_labels: true
    honor_timestamps: true
    params:
      "match[]":
        - 'up{job="demo-api"}'
        - '{__name__=~"service:.*"}'
    static_configs:
      - targets: ["leaf:9090"]
```

### Kiểm tra config trước khi chạy lab

```bash
promtool check config ./prometheus.yml
```

Hai trích đoạn thuộc **hai tiến trình/files riêng**. `promtool` kiểm cú pháp/schema, **không** xác nhận exporter hoặc link có network. Các bước đưa chúng vào process/containers là hoạt động lab có quyền.

### Sau khi cả hai chạy

Ở regional, kiểm tra:

```promql
up{job="federation-leaf"}
up{job="demo-api",cluster="lab-a"}
time() - timestamp(up{job="demo-api",cluster="lab-a"})
```

**Đừng nhầm:** `up{job="federation-leaf"}` là health của regional scrape leaf; `up{job="demo-api"}` là app target health **được leaf chuyển lên**.

## 46. Lab C — Tính độ trễ ba tầng theo lịch

**Tập dữ liệu minh họa:**

```text
I0 (leaf -> exporter):          15s
I1 (regional -> leaf):          60s
I2 (global -> regional):       120s
Grafana refresh:               30s
Scrape/network/ingest overhead: giả sử nhỏ, bỏ qua trước
```

### Câu 1 — Mốc worst-schedule sơ bộ

\[
L_{\mathrm{schedule,max}}\approx15+60+120=195s.
\]

Giá trị **195s** chỉ là tối đa chờ lịch trong mô hình lý tưởng, **không** gồm network failures/timeouts và không là SLO thực.

### Câu 2 — Kỳ vọng nếu phase ngẫu nhiên đều/độc lập

\[
E[L]\approx(15+60+120)/2=97.5s.
\]

**Không lấy trung bình này làm p95**. Trong topology có các scrape schedules cố định, arrival phases có thể tương quan.

### Câu 3 — Thêm Grafana refresh

Nếu người dùng chỉ nhìn panel được refresh mỗi 30s, có thể thêm **0–30s chờ giao diện** sau khi sample đã query-visible. Bound tổng theo **mô hình không có lỗi** có thể khoảng **225s** (195+30) trước chi phí mạng/processing.

### Câu 4 — Cần p95 end-to-end dưới 60s

Với `I2=120s`, topology hiện tại **không thể bảo đảm** một SLO phát hiện trong 60s. Phải thay topology, chuyển alert gần source hoặc dùng kênh dữ liệu khác, rồi benchmark.

## 47. Lab D — Chứng minh mẫu bị bỏ không thể tái tạo ở global

Giả sử một gauge có samples ở leaf:

```text
t= 0s -> 10
t=15s -> 12
t=30s -> 90  # peak
t=45s -> 11
t=60s -> 13
```

Regional scrape `/federate` ở `t=5s` và `t=65s`:

```text
Regional points:
t=0s  -> 10
t=60s -> 13
```

### Hỏi

**Regional query `max_over_time(gauge[2m])` có trả 90 không?**

**Đáp án:** Không, vì điểm 90 không bao giờ được ingest tại regional. `max_over_time` không thể tính trên dữ liệu không có.

### Một giải pháp với định nghĩa rõ

Ở leaf, recording rule lưu window peak:

```yaml
groups:
  - name: app-peaks
    interval: 30s
    rules:
      - record: service:request_queue_depth:max2m
        expr: |
          max by (cluster, service) (
            max_over_time(request_queue_depth[2m])
          )
```

Federate `service:request_queue_depth:max2m` thay cho raw gauge nếu mục tiêu global là **peak trong cửa sổ 2 phút**. **Không coi nó là raw gauge 15s**; nhãn tên và tài liệu phải nêu rõ đây là rolling maximum.

### Cẩn thận một giới hạn nữa

Nếu recording chạy mỗi 30s, `max_over_time(...[2m])` có thể giữ spike trong một số evaluation windows. Nhưng regional scrape thưa vẫn có thể bỏ những recorded points cụ thể. Cửa sổ và interval phải được chọn theo thời lượng spike cần giữ và được test với timeline thực, không coi một rolling maximum là bảo đảm tuyệt đối.

## 48. Lab E — Timestamp gốc so với timestamp ở parent

Một sample leaf:

```text
metric=7, timestamp 12:00:00
Regional scrape 12:00:42
Global scrape 12:01:52
Grafana query 12:02:00
```

### Với `honor_timestamps: true` ở cả hai hop

Global giữ **sample timestamp 12:00:00** nếu sample đó thực sự được truyền xuyên suốt; `time()-timestamp(metric)` tại 12:02:00 bằng **120 giây**.

### Với `honor_timestamps: false` ở regional

Regional có thể restamp thành **12:00:42**. Global (honor true) thấy timestamp này; age tại 12:02:00 còn **78 giây** — nhưng đây **không còn là age của sample leaf**.

### Với `honor_timestamps: false` ở global

Global có thể restamp thành **12:01:52**. Age tại 12:02:00 còn **8 giây**, tạo ảo giác dữ liệu rất mới dù observation từ leaf đã cũ 2 phút.

**Kết luận:** không so freshness panels giữa hai thiết kế có timestamp policy khác mà không giải thích restamping. Để theo dõi source lag, cần bảo toàn timestamp hoặc xuất một metric riêng về thời gian quan sát nguồn với contract rõ ràng.

## 49. Lab F — Mất một series và tác động lookback/staleness

**Mô phỏng giấy**, không cần làm target production down:

```text
12:00:00  Global có metric=1 @12:00:00
12:01:00  Regional federate response không còn metric
12:02:00  Global federate response không còn metric
12:03:00  Grafana query
```

### Nếu không có explicit stale marker

Instant query tại 12:03 có thể vẫn chọn sample 12:00, vì nằm trong **lookback 5m**. Một dashboard “current” có thể thấy giá trị 1 cũ.

### Nếu parent được cấu hình tracking timestamps staleness

Khi series **thực sự vắng khỏi response** hoặc target down, parent có thể chèn stale marker theo behavior của phiên bản, khiến instant query sau marker **không còn trả series**.

### Nếu response vẫn trả metric với timestamp @12:00

Trường hợp này **không phải missing series trong payload**. Staleness tracking không chứng minh dữ liệu mới; phải dùng `time()-timestamp(metric)` và đánh giá tuổi.

### Bài học

Đánh giá **từng hop**. Nếu regional đã stale series, global chỉ biết theo cái nó scrape được. Khi chưa có sample mới hoặc đã bị stale từ upstream, tầng trên không tự biết nguyên nhân là target chết, missing metric, lỗi rule hay thay selector.

## 50. Runbook A — Global chart có dữ liệu nhưng trễ hơn 5 phút

**Triệu chứng:** Global Dashboard vẫn có line, nhưng freshness `time()-timestamp` tăng và alerts dùng dữ liệu đó có thể phản ứng chậm.

### Chẩn đoán theo thứ tự

1. Xác minh **đúng data source** Grafana: global Prometheus hay backend khác?
2. Kiểm tra `time()-timestamp(metric)` ở global, chọn series/cluster thực tế.
3. Kiểm tra `up{job="federate-region"}` của link global → regional.
4. Kiểm tra `time()-timestamp(metric)` tại regional; nếu regional cũng cũ, lỗi nằm **trước hoặc tại regional**.
5. Kiểm tra `up{job="federate-clusters"}` của regional → leaf.
6. Ở leaf, kiểm tra raw metric và recording rule evaluation health.
7. Đối chiếu source `scrape_interval`, federation `scrape_interval`, rule interval, scrape failures và thời gian query.
8. Xem logs/`scrape_duration_seconds`/sample limit/body size/network.
9. Kiểm tra `honor_timestamps` và `track_timestamps_staleness` theo phiên bản.
10. Xác minh data lại **mới và đều** sau thay đổi, không chỉ làm biểu đồ liên tục bằng cách tăng lookback.

### Tín hiệu giúp khoanh vùng

| Global age | Regional age | Leaf age | Khả năng |
| --- | --- | --- | --- |
| Cao | Thấp | Thấp | Global → regional scrape/ingest/labels có vấn đề |
| Cao | Cao | Thấp | Regional → leaf federation/recording có vấn đề |
| Cao | Cao | Cao | Nguồn exporter/leaf scrape/recording có vấn đề |
| Thấp | Thấp | Thấp | Có thể bình thường; vẫn xem gaps/coverage |

Đây là mô hình logic; nếu timestamp policy khác ở các tầng, các age **không so trực tiếp được**.

## 51. Runbook B — Federation `up=1` nhưng thiếu một cluster

**Triệu chứng:** link global `up=1` nhưng metric `service:...` chỉ còn từ cluster A, thiếu cluster B.

### Kiểm tra

1. `match[]` có chọn metric/labels của cluster B không?
2. Parent dùng `honor_labels: true` chưa? Có biến `job` thành `exported_job` không?
3. Source có `cluster` external label/metric label ổn định không?
4. Series có bị source recording rule ngừng ghi, hoặc target bị stale?
5. `track_timestamps_staleness` khiến series vanish đúng kỳ vọng không?
6. Source `/federate` có trả metric B khi gọi trực tiếp bằng selector **hẹp** không?
7. Có policy `metric_relabel_configs` tại parent drop cluster B không?
8. Có `sample_limit`/timeout fail một số scrapes?
9. Có collision hai sources cùng labelsets gây duplicate timestamp?
10. Expected inventory có cluster B không; metric service có hợp lệ tồn tại ở B không?

**Không kết luận cluster B down** trước khi kiểm tra selector/label contract. Một cluster có thể UP nhưng không có service metric do không chạy dịch vụ đó.

## 52. Runbook C — Counter rate global thấp bất thường sau rollout

**Triệu chứng:** Leaf traffic bình thường, nhưng `rate(http_requests_total[5m])` trên global thấp/nhảy mạnh.

### Các giả thuyết cần thử

- Global chỉ federate thưa và bỏ Counter reset nằm giữa hai points.
- Leaf thay đổi scrape interval, làm `rate` window không còn đủ samples.
- Global có ít nhất hai samples trong range chưa? `count_over_time` kiểm tra.
- `honor_timestamps: false` làm source timestamps bị restamp, thay sample spacing.
- Parent match/relabel đang thiếu một số instances.
- HA duplicate labels bị gộp hoặc double count.
- Recording rate đã bị average/gộp sai ở regional/global.
- Source bị Counter reset thật, không phải network.

### Hướng giải quyết

1. So raw Counter tại leaf với samples đã federate.
2. So `resets(counter[1h])` tại leaf và global; số resets global có thể nhỏ hơn nếu không lấy đủ samples.
3. Thử recording `sum(rate(...[5m]))` tại leaf, federate output này.
4. Với SLO cần accuracy cao, cân nhắc backend nhận full samples thay vì snapshot.
5. Benchmark theo nhiều windows/traffic phases, không chỉ một thời điểm.

**Không dùng `rate(recorded_rate[5m])`** để “tăng độ chính xác”: recorded rate là một gauge-like value, không phải Counter tăng đơn điệu.

## 53. Runbook D — Duplicate/out-of-order samples khi có nhiều sources

**Triệu chứng:** Logs nhắc đến out-of-order hoặc duplicate timestamp khi scrape Federation.

### Cần kiểm tra

1. Liệt kê các federation targets và các Prometheus HA replicas đang được scrape.
2. So nhãn `job`, `instance`, `cluster`, `region`, `replica` của output từng source.
3. Xác minh `honor_labels` và `external_labels` có làm hai nguồn trùng labelsets không.
4. Kiểm tra source sample timestamps với `curl /federate` ở selector hẹp.
5. Đọc `prometheus_target_scrapes_sample_out_of_order_total` và `prometheus_target_scrapes_sample_duplicate_timestamp_total`.
6. Đối chiếu clock/NTP của các hosts và exporter explicit timestamps.
7. Chọn một owner/dedup architecture hoặc thêm nhãn replica có contract, **không relabel xóa mọi nhãn phân biệt**.
8. Kiểm tra series đã ingest trong TSDB sau thay đổi, không tuyên bố “khôi phục mọi sample bị reject”.

### Không làm

Không bật TSDB out-of-order window thật lớn như **giải pháp đầu tiên** khi nguyên nhân là identity collisions. Nó có thể làm tăng storage/complexity và không làm duplicate streams trở nên đúng nghĩa.

## 54. Runbook E — Query `/federate` chậm hoặc quá nhiều series

**Triệu chứng:** `scrape_duration_seconds` gần timeout, source CPU/query pressure tăng, parent trả `up=0` hay `sample_limit`.

### Xử lý

1. Kiểm tra query selectors `match[]` có quá rộng không.
2. Đếm raw series từ một selector **hẹp** tại source; không tự query toàn bộ TSDB.
3. Chọn recording **aggregates** phù hợp tại leaf.
4. Giảm số series thay vì chỉ kéo dài timeout.
5. Nếu cần high-cardinality detail, dùng cơ chế query backend chuyên biệt hoặc leaf direct query.
6. Bảo vệ `/federate` bằng auth/TLS/rate limits và network scopes.
7. Tách các federation jobs theo source/scope nếu giúp khoanh lỗi, nhưng **không làm nhiều jobs ghi cùng labelset**.
8. Theo dõi source query latency, memory, body size và parent sample count sau rollout.

### Không làm

`match[]: '{__name__=~".*"}'` không phải lựa chọn an toàn cho global production. Nó có thể xuất mọi series liên quan, gồm metrics debug/excessive labels, làm federation mất tính gọn nhẹ.

## 55. Dashboard vận hành cho từng hop và toàn hệ thống

Một dashboard khỏe cần có **hai phần**: sức khỏe link federation và chất lượng dữ liệu đầu cuối.

| Panel | PromQL/nguồn minh họa | Cách đọc |
| --- | --- | --- |
| Federation link UP | `up{job=~"federate-.*"}` | Parent scrape được source không? |
| Scrape duration | `scrape_duration_seconds{job=~"federate-.*"}` | Có sát timeout không? |
| Samples scraped | `scrape_samples_scraped{job=~"federate-.*"}` | Selector đang trả bao nhiêu samples mỗi scrape? |
| Samples post relabel | `scrape_samples_post_metric_relabeling` | Có bị filter mạnh ở parent không? |
| Age metric nguồn | `time()-timestamp(metric)` | Sample gốc đang cũ bao nhiêu? |
| Output series coverage | `count by(cluster)(metric)` | Cluster nào có/thiếu series? |
| Points mỗi giờ | `count_over_time(metric[1h])` | Federation đã ingest bao nhiêu points trong cửa sổ? |
| Scrape failures | `up==0`, scrape logs | Có target down/timeout không? |
| Duplicate/out-of-order | `increase(prometheus_target_scrapes_sample_..._total[30m])` | Có xung đột timestamps? |
| Source query pressure | Prometheus HTTP/query self-metrics | `/federate` có gây quá tải nguồn? |
| Retention/time coverage | TSDB status/range queries | Có thực sự giữ được lịch sử mong đợi? |
| Expected inventory | External inventory metric | Có cluster/service mất hoàn toàn không? |

### Quy tắc hiển thị

- Tách dashboards **leaf**, **regional**, **global** để lần theo nguyên nhân.
- Annotate khi thay `match[]`, scrape interval, retention, recording interval và HA topology.
- Trình bày **tuổi sample** song song giá trị metric quan trọng.
- Không nội suy đường liên tục qua các khoảng “No data” mà không có ký hiệu.
- Kiểm tra **step** hiển thị; step 15s không bằng độ phân giải nguồn khi global có samples ~120s.
- Các query self-metrics trên chính global Prometheus cần có monitor độc lập để phát hiện trường hợp global itself down.

## 56. Thiết kế hợp đồng dữ liệu và SLO qua Federation

Trước khi bật Federation đa tầng, ghi rõ:

| Trường hợp đồng | Ví dụ | Cách nghiệm thu |
| --- | --- | --- |
| Scope | `cluster,region,service` | Query selector/label inventory |
| Loại metric | Counter rate 5m, service-level | So expression recording nguồn |
| Cadence | Leaf record 30s, regional 60s, global 120s | Đếm timestamps/points |
| Freshness SLO | Max sample age dưới Xs khi bình thường | `time()-timestamp` + synthetic probe |
| Completeness | Không thiếu quá N expected clusters | Inventory so sánh với actual |
| Lịch sử | 90 ngày **sampled aggregates** | Retention + query_range coverage |
| Không bảo đảm | Raw 15s historical samples ở global | Ghi rõ trong tài liệu/dashboard |
| Alert placement | Critical tại leaf, trend tại global | Diễn tập outage |
| Ownership | Team của mỗi leaf/regional/global | Runbook routing |
| HA strategy | One active source hoặc explicit dedup | Không duplicate sample/series |
| Security | TLS, auth, allowed selectors/network | Kiểm tra IAM/firewall |

### Một mục tiêu có thể kiểm chứng

```text
Global availability:
  99.9% federation scrapes thành công trong giờ hoạt động chính

Data freshness:
  99% samples của metric service-level thiết yếu có tuổi < 5 phút
  khi leaf/regional/global và network khỏe

Completeness:
  không thiếu cluster trong expected inventory quá 10 phút

Fidelity:
  service-level 5m rates, không cam kết raw per-request/per-Pod data
```

**Các ngưỡng chỉ là mẫu để người học thảo luận.** Thống kê 99% phải định nghĩa rõ **đơn vị quan sát** (series, cluster, lần query hay time slots), phạm vi thời gian và cách xử lý No Data, nếu không con số SLO không kiểm chứng được.

### Đánh giá SLO hai mặt

Nếu chỉ đo link `up`, bạn có thể đạt 99.99% scrape success nhưng dữ liệu già do source không cập nhật. Nếu chỉ đo sample age trên các series còn hiện, bạn có thể bỏ sót **cluster đã mất tất cả series**. Vì vậy cần **freshness + completeness + link availability** song song.

## 57. Rollout và rollback một thay đổi Federation

```mermaid
flowchart TD
    A["Inventory source + labels + retention"] --> B["Định nghĩa metric contract<br/>và SLO freshness"]
    B --> C["Chọn match[] và recording<br/>giảm cardinality"]
    C --> D["promtool check config<br/>staging/readonly tests"]
    D --> E["Một regional canary<br/>thử phase/interval"]
    E --> F["So leaf và regional<br/>labels/time/series count"]
    F --> G["Global canary<br/>quan sát nhiều chu kỳ"]
    G --> H{"Đạt SLO và resource budget?"}
    H -->|Có| I["Rollout từng vùng<br/>và alerts"]
    H -->|Không| J["Rollback<br/>không xóa dữ liệu"]
    I --> K["Theo dõi 24h/7d<br/>đánh giá data gaps"]
```

### Trước rollout

1. Lưu các config hiện tại trong source-of-truth; không sửa tay trên Pod production.
2. Kiểm tra Prometheus version, `/federate` support và native histogram needs.
3. Đo source/parent CPU/RAM, series count, scrape duration và network.
4. Ghi expected output labels và **không trộn cluster**.
5. Xác định alerts nào không được phép đợi nhiều tầng.
6. Chọn retention ở từng cấp theo **fidelity contract**, không theo số ngày chung mơ hồ.

### Validate file

```bash
promtool check config ./prometheus.yml
```

Nếu config hợp lệ, triển khai qua workflow có quyền. Reload bằng SIGHUP hoặc HTTP `POST /-/reload` **khi `--web.enable-lifecycle` đã được bật và endpoint được bảo vệ**. Không bật lifecycle công khai chỉ để làm lab.

### Sau rollout

1. So source và parent metric labels.
2. Đo `count_over_time` và `time()-timestamp` tại mỗi cấp.
3. Kiểm tra expected clusters và link `up`.
4. Đảm bảo alerts không dùng dữ liệu thiếu/già mà không biết.
5. So CPU/network source và ingest của parent theo các mốc peak.
6. Kiểm tra lỗi duplicate/out-of-order, sample/body limit và staleness.

### Rollback

Rollback thay đổi `match[]`/interval/labels trong source-of-truth có thể dừng việc tạo thêm series sai, nhưng **không tự xóa hoặc hồi phục các samples đã lưu sai**. Không dùng TSDB admin delete để “dọn lịch sử” trừ khi có quy trình backup, owner và phân tích tác động.

## 58. Bài tập kiểm tra hiểu biết (có đáp án)

### Bài 1 — Federation có chuyển toàn bộ lịch sử 30 ngày không?

**Đáp án:** Không. `/federate` trả current samples thỏa selectors. Parent bắt đầu lưu dữ liệu nhận được từ các lần scrape kể từ khi job chạy; không tự backfill samples cũ.

### Bài 2 — `match[]` có nhận `rate(counter[5m])`?

**Đáp án:** Không. `match[]` yêu cầu instant vector selector. Muốn federate rate, tạo recording rule tại nguồn rồi match tên metric output.

### Bài 3 — Có thể có nhiều `match[]`?

**Đáp án:** Có. Kết quả là **union** của những series được các instant selectors chọn.

### Bài 4 — Vì sao dùng `honor_labels: true`?

**Đáp án:** Giữ `job/instance` và các labels nguồn khi trùng với labels của federation scrape target. Nhưng vẫn cần cluster/replica identity để tránh collisions giữa nhiều nguồn.

### Bài 5 — `honor_timestamps: false` làm gì?

**Đáp án:** Bỏ timestamps do source cung cấp và dùng thời điểm scrape parent, có thể làm sample cũ trông mới và thay ý nghĩa `rate`/freshness.

### Bài 6 — Event time khác sample time?

**Đáp án:** Event time là lúc sự kiện nghiệp vụ xảy ra; sample time thường là lúc nguồn được scrape/điểm ghi, có thể trễ hơn event.

### Bài 7 — Leaf scrape 15s, Regional 60s, Global 120s. Có mấy cơ hội global lấy mẫu/giờ?

**Đáp án:** Khoảng `3600/120=30` scrape opportunities. **Không bảo đảm 30 unique samples**; vẫn có missed scrapes hoặc timestamp lặp.

### Bài 8 — Tỷ lệ cơ hội lấy mẫu global/leaf?

**Đáp án:** `15/120=12.5%` trong mô hình đều, không phải phần trăm accuracy hay completeness mọi metric.

### Bài 9 — Worst-schedule lý tưởng cho 15s+60s+120s?

**Đáp án:** Khoảng **195s**, chưa gồm timeouts/retries/network/render và không phải hard bound nếu có lỗi.

### Bài 10 — Kỳ vọng nếu phases độc lập đều?

**Đáp án:** Khoảng `(15+60+120)/2=97.5s` trong mô hình toán minh họa, không phải p95 thực.

### Bài 11 — Global có thể thấy spike 15s khi federation 120s?

**Đáp án:** Có thể **bỏ lỡ hoàn toàn** nếu spike không hiện diện trong sample global lấy; phải đặt alert/recording metric phù hợp ở leaf.

### Bài 12 — Counter reset có thể bị che?

**Đáp án:** Có. Nếu source reset và tăng lại vượt giá trị cũ giữa hai federation snapshots, parent có thể không thấy reset; `rate` từ points thưa có thể đếm thấp.

### Bài 13 — Dùng `rate(recorded_rate[5m])` để “tăng chính xác”?

**Đáp án:** Sai. Recorded rate là kết quả gauge-like, không phải Counter; `rate` trên nó không mang nghĩa requests/s.

### Bài 14 — Vì sao phải federate numerator và denominator?

**Đáp án:** Để tính tỷ lệ tổng hợp đúng trọng số traffic ở cấp region/global. `avg(ratios)` của các services có traffic khác nhau thường sai.

### Bài 15 — Histogram p95 toàn vùng tính bằng `avg(p95 từng service)`?

**Đáp án:** Không. Ghi và federate bucket rates giữ `le` rồi `sum by(region,le)` trước `histogram_quantile`, hoặc dùng native histograms tương thích.

### Bài 16 — Native histograms qua federation cần gì?

**Đáp án:** Theo Prometheus hiện hành, parent cần `scrape_native_histograms: true` và phải dùng protocol/version phù hợp. Không mặc định mọi client exporter/backend xử lý native histograms giống nhau.

### Bài 17 — Link federation `up=1` có nghĩa ứng dụng `up=1`?

**Đáp án:** Không. Link và ứng dụng là hai scrape paths khác nhau. App `up` được federate còn có thể cũ.

### Bài 18 — Dữ liệu 12:00 vẫn có ở query 12:03 mặc dù source ngừng?

**Đáp án:** Có thể do lookback mặc định ~5m nếu chưa có stale marker phù hợp. Đây không chứng minh metric vẫn mới.

### Bài 19 — `track_timestamps_staleness: true` có làm sample stale dù payload vẫn liên tục chứa sample cũ?

**Đáp án:** Không tự động chỉ vì timestamp cũ. Tùy chọn xử lý series **không còn hiện diện hoặc target down**; dùng separate freshness check cho payload chứa cùng timestamp.

### Bài 20 — `count_over_time(metric[1h])=30` có nghĩa “mỗi 2 phút có đủ một sự kiện”?

**Đáp án:** Không. Nó đếm **points đã lưu**, không đếm events nghiệp vụ. Với Counter, một điểm có thể phản ánh rất nhiều events.

### Bài 21 — Global retention 180d, leaf retention 7d có vi phạm?

**Đáp án:** Không mặc định. Global có thể giữ **sampled/aggregated history** trong 180d dù leaf xóa raw >7d. Nó không chứa lại raw samples 15s.

### Bài 22 — Query `step=5s` ở global lấy mẫu 120s có tái tạo data 5s?

**Đáp án:** Không. Query engine có thể trả last sample trong lookback ở nhiều evaluation steps, nhưng không tạo raw 5s observations.

### Bài 23 — Có hai HA leaf replicas cùng federation nhưng không có nhãn replica?

**Đáp án:** Có thể va chạm labelsets/timestamps, gây duplicate/out-of-order hoặc dữ liệu trộn; cần source owner/dedup/replica identity phù hợp.

### Bài 24 — Global thiếu cluster B, nhưng `absent(metric)` không firing?

**Đáp án:** `absent(metric)` chỉ báo khi **không có series nào** của metric. Phải so actual clusters với expected inventory hoặc rule riêng cho cluster B.

### Bài 25 — Source metric age cao nhưng link `up=1`

**Đáp án:** Link có thể scrape thành công payload có sample cũ. Kiểm tra leaf scrape, recording evaluation và explicit timestamps; không chỉ tăng lookback.

### Bài 26 — `sample_limit` bị vượt có phải parent giữ N điểm đầu?

**Đáp án:** Thông thường **toàn bộ scrape bị từ chối**, không phải một cơ chế chọn N series đầu để downsample. Cần giảm match cardinality/thiết kế aggregate.

### Bài 27 — Có nên query cả `{__name__=~".*"}` production cho dễ?

**Đáp án:** Không. Rủi ro cardinality, payload, CPU, memory và lộ labels nhạy cảm. Chỉ chọn metric contract cần thiết.

### Bài 28 — Agent mode làm source federation được không?

**Đáp án:** Không theo mô hình Prometheus server `/federate` chuẩn, vì Agent không phục vụ local PromQL/TSDB query. Dùng server mode/queryable backend hoặc Remote Write.

### Bài 29 — Cần phát hiện outage trong dưới 30s nhưng global scrape 120s

**Đáp án:** Không đáp ứng bằng global federation alert. Đánh giá ở leaf hoặc luồng dữ liệu gần realtime có SLO phù hợp.

### Bài 30 — Điều gì phải nghiệm thu sau khi đổi `match[]`?

**Đáp án:** Các labels/time series thực nhận, data freshness, expected cluster coverage, tỷ lệ miss/timeout, sự thiếu dữ liệu/duplicate và resource usage source/parent, không chỉ config parse.

## 59. Checklist nghiệm thu lịch sử, cadence và độ trễ nhiều tầng

### Kiến trúc và mục tiêu

1. Đã xác định **vì sao dùng Federation** thay vì Remote Write/global query hay truy vấn leaf trực tiếp?
2. Đã vẽ topology leaf → regional → global với **đầy đủ các hops**?
3. Có phân biệt hierarchical federation và cross-service federation?
4. Đã ghi data owner, on-call và rollback owner ở từng tầng?
5. Đã phân loại metrics cần current overview với metrics cần raw historical detail?
6. Đã biết rằng `/federate` **không phải historical backfill API**?
7. Retention ở mỗi tầng có được ghi riêng cùng resolution và coverage contract?
8. Không quảng cáo “90 ngày full resolution” nếu chỉ có snapshots 120s?

### Selector, nhãn và timestamp

9. Mỗi `match[]` là **instant vector selector**, không phải function/aggregation/range expression?
10. Danh sách `match[]` chọn đúng metrics có owner và không quá rộng?
11. Đã kiểm tra union của nhiều `match[]` không làm chọn dữ liệu nhạy cảm ngoài scope?
12. `honor_labels: true` được cấu hình và xác minh?
13. `cluster`/`region`/`service`/`replica` có định danh ổn định và không va chạm?
14. `external_labels` của source có được hiểu đúng so với local metric labels?
15. `honor_timestamps: true` giữ source sample time theo hợp đồng?
16. Có xác minh **timestamp thật** trong response federation và TSDB parent?
17. Nếu restamp timestamp có chủ đích, đã ghi rõ điều này làm thay đổi freshness semantics?
18. Có kiểm tra NTP/clock skew và explicit timestamps từ nguồn?
19. Có hiểu default staleness/lookback và tác động của `track_timestamps_staleness`?
20. Không dùng tăng lookback như biện pháp che data gaps?

### Sampling và độ trễ

21. Đã ghi `I0/I1/I2` cùng rule evaluation intervals, query step và dashboard refresh?
22. Đã tính **worst-schedule delay sơ bộ** và phần overhead/network/failure còn lại?
23. Có test **thời gian xuất hiện dữ liệu** qua nhiều phases trong thực tế?
24. Có hiểu `step` của Grafana không tạo samples bị bỏ?
25. Có giám sát số điểm `count_over_time` và timestamp age qua các tiers?
26. Có biết short spikes có thể biến mất hoàn toàn khi sampling thưa?
27. Counter resets có được phát hiện/tính tại nơi đủ sample density?
28. Không dùng `rate(recorded_rate[5m])` để tính lại Counter rate?
29. Ratio numerator/denominator có được giữ để roll-up đúng trọng số?
30. Classic histogram federation có giữ `le`/bucket rates khi cần p95 global?
31. Native histogram có enabled `scrape_native_histograms` và phiên bản tương thích?
32. Có xem consistency giữa các source/region timestamps khi tổng hợp toàn vùng?

### Data correctness và meta-monitoring

33. Federation **link `up`** có được theo dõi tách khỏi **application `up`**?
34. Có đo `time()-timestamp(metric)` bên cạnh giá trị metric?
35. Có expected inventory để biết **một cluster/metric biến mất**, không chỉ `absent(metric)` toàn cục?
36. Có hiểu metric stale/No Data không đồng nghĩa giá trị 0?
37. Có một monitor độc lập khi global Prometheus itself down?
38. Alerts yêu cầu phản ứng nhanh có được chạy gần source hoặc backend có dữ liệu đủ mới?
39. Đã thử source unavailable, target missing và timestamp stale trong staging?
40. Có alert scrape timeout, sample limit, source query pressure và duplicate/out-of-order?

### Capacity, bảo mật và triển khai

41. Payload `/federate` theo selectors có vừa CPU/RAM/network budget?
42. `scrape_timeout` không lớn hơn `scrape_interval` và có headroom cho peak response?
43. `sample_limit`/`body_size_limit` có được chọn từ dữ liệu đo, không drop entire scrape ngoài dự kiến?
44. Source `/federate` có TLS/auth/network restrictions thích hợp?
45. Có tránh expose metadata nhạy cảm thông qua selectors quá rộng?
46. HA source replicas có owner/dedup rõ, không tạo duplicate streams?
47. Nếu dùng Prometheus Agent, không nhầm nó là source `/federate` queryable?
48. Đã chạy `promtool check config` và test labels/timestamps trong canary?
49. Rollout có quan sát ≥một chu kỳ ở từng tầng và có rollback qua source-of-truth?
50. Đã nghiệm thu cả **freshness + completeness + fidelity + retention** thay vì chỉ `up=1`?

## 60. Tổng kết: Federation cho cái nhìn tổng hợp, không phải bản sao mọi sample

**Federation cho phép một Prometheus scrape những series hiện tại của Prometheus khác** qua `/federate`. Nó rất phù hợp khi hệ thống cần tầm nhìn **global** trên các metrics đã tổng hợp: service request rate, error ratio components, cluster capacity và các tín hiệu quan trọng ít cardinality. Nhưng phải tôn trọng ba giới hạn nền tảng:

1. **Lịch sử:** `/federate` lấy **instant-vector snapshots**, không sao chép TSDB historical ranges và không tự backfill các khoảng đã bỏ.
2. **Chu kỳ:** Mỗi hop **lấy mẫu thưa thêm** theo `scrape_interval` của parent. Mẫu trung gian, Counter resets và spikes có thể không còn để tầng cao tái tạo. Recording ở nguồn giúp giữ **thông tin tổng hợp có chủ đích**, không khôi phục raw points.
3. **Độ trễ:** Lịch leaf scrape + regional federation + global federation + query/refresh tạo độ trễ **cộng dồn, biến động và có thể không bị chặn khi có outage**. Khi giữ timestamp gốc, `time()-timestamp(metric)` là chỉ báo dữ liệu cũ; khi metric biến mất, còn cần staleness/expected inventory/link health.

Vì vậy, khi triển khai production hãy **giữ chi tiết ở leaf**, chỉ federate metrics thật sự cần trên global, giữ `honor_labels`/timestamps phù hợp, bảo vệ endpoint, đo độ trễ tại **từng hop** và chạy alerts yêu cầu phản ứng nhanh ở nơi có dữ liệu đủ mới. Chỉ gọi một hệ thống là thành công khi đã xác minh **độ tươi, độ bao phủ, ngữ nghĩa số liệu và số ngày lịch sử đúng với hợp đồng**.

### Tài liệu chính thức và nguồn tham khảo

- [Prometheus — Federation: hierarchical federation, cross-service federation, match[], honor_labels và native histograms](https://prometheus.io/docs/prometheus/latest/federation/)
- [Prometheus — Configuration: scrape_interval, scrape_timeout, honor_labels, honor_timestamps, track_timestamps_staleness](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Querying basics: lookback, staleness, offset và @ modifier](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — HTTP API: instant query và range query](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Command-line flags: query lookback delta, limits và timeouts](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
- [Prometheus — Storage: TSDB block retention và compression](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Recording rules: evaluation interval, syntax và dependencies](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Alerting rules: evaluation và missing series](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus — Native histogram specification](https://prometheus.io/docs/specs/native_histograms/)
- [Prometheus — Remote Write tuning: khác biệt với Federation](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Agent mode và giới hạn local query](https://prometheus.io/docs/prometheus/latest/prometheus_agent/)
- [Prometheus — Security model và public endpoints](https://prometheus.io/docs/operating/security/)
- [PromLabs — Duplicate samples and out-of-order timestamps (phân tích kỹ thuật)](https://promlabs.com/blog/2022/12/15/understanding-duplicate-samples-and-out-of-order-timestamp-errors-in-prometheus/)
