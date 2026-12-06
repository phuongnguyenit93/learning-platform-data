# Nâng cấp phiên bản và đối chiếu thay đổi về PromQL, định dạng hoặc cờ tính năng

**Tình huống:** một hệ Prometheus 2.x vẫn thu thập tốt, dashboard tỷ lệ lỗi HTTP ổn định và các alerting rules đã được kiểm thử. Đội vận hành thay image lên Prometheus 3.x. Một số recording rules trả ít samples hơn, exporter cũ bị `up=0` vì thiếu HTTP `Content-Type`, bộ quy tắc lọc bucket `le="1"` không còn nhận dữ liệu, còn một PromQL function từng chạy được trở thành experimental. Nếu chỉ thấy process đã `ready` và `promtool check config` trả thành công, đội vận hành có thể cho rằng nâng cấp đã hoàn tất — trong khi **ngữ nghĩa dữ liệu và cảnh báo đã thay đổi**.

Bài học này thuộc chương **Quản lý thay đổi** của `OBSERVABILITY_METRICS_PROMETHEUS`: vận hành Prometheus từ thu thập time series, scrape/discovery/relabeling, thiết kế nhãn, truy vấn PromQL đến recording/alerting rules, TSDB, Grafana, remote storage và hiệu năng/cardinality. Đề tài trực tiếp là **nâng cấp phiên bản và đối chiếu thay đổi về PromQL, định dạng hoặc cờ tính năng**. `SPECIAL_NOTE` không có ràng buộc bổ sung.

**Tư duy vận hành:** nâng cấp không phải chỉ thay binary/image. Một release là thay đổi của **hợp đồng giữa producer → scrape/ingest → TSDB → PromQL → recording/alerting rules → API/remote backend → Grafana/Alertmanager**. Chỉ coi nâng cấp thành công khi **syntax, dữ liệu, semantics, labels, hiệu năng và alert delivery** cùng đạt tiêu chí đã định.

> **Phạm vi phiên bản:** ví dụ có đối chiếu cụ thể **Prometheus 2.55 → 3.x** vì hướng dẫn di trú chính thức ghi nhận những thay đổi quan trọng ở ranh giới major. Một số tính năng nêu rõ từ **3.8**, **3.9**, hoặc phiên bản khác. Không suy rằng mọi release 3.x có cùng tập flags, defaults và storage formats; khi triển khai phải xem tài liệu đúng **tag/binary đích**. Các cấu hình được đánh dấu “ví dụ” không có nghĩa đã được chạy trên production.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Lập ma trận **current version → target version** và inventory các consumers phụ thuộc Prometheus.
2. Đọc release notes, migration guides, deprecations và feature flags thay vì chỉ nhìn số version.
3. Xác định thay đổi PromQL về **regex, lookback/range boundary, function names và query flag gating**.
4. So sánh thay đổi **scrape exposition protocol, Content-Type, native/classic histogram và tên nhãn UTF-8**.
5. Đối chiếu **flags mặc định, flags bị loại/đổi tên, cấu hình YAML và môi trường process**.
6. Phân biệt **reloadable config** với **startup flags** phải restart process.
7. Kiểm thử recording/alerting rules, cảnh báo `for` và labels bằng `promtool` chạy trên **binary đích**.
8. Thiết kế canary/shadow queries để so kết quả version cũ/mới tại **cùng timestamp và cùng dữ liệu**.
9. Hiểu rủi ro **TSDB/WAL forward/backward compatibility** và lập rollback path có thể thực hiện.
10. Nâng cấp HA replicas tuần tự, không làm mất toàn bộ alert evaluation/notification cùng lúc.
11. Kiểm cấu hình remote write/read, OTLP, native histograms và backend compatibility theo đúng giao thức.
12. Xây gate, runbook và biên bản bằng chứng để phê duyệt hoặc rollback.

## 2. Bản đồ phụ thuộc khi nâng cấp Prometheus

```mermaid
flowchart LR
    SDK["Client libraries / exporters"] --> SCRAPE["Scrape + SD + relabeling"]
    SCRAPE --> TSDB["WAL / Head / TSDB blocks"]
    TSDB --> Q["PromQL engine + HTTP API"]
    Q --> RULES["Recording + Alerting rules"]
    RULES --> AM["Alertmanager + receivers"]
    Q --> G["Grafana / dashboards"]
    TSDB --> RW["Remote write backend"]
    RW --> GLOBAL["Global query / ruler"]
    SDK --> OTLP["OTLP receiver (nếu dùng)"]
    OTLP --> TSDB
```

Mỗi mũi tên là một **hợp đồng** có thể khác sau nâng cấp:

| Tầng | Hợp đồng cần giữ | Ví dụ sai lệch |
|---|---|---|
| Exporter | Format/`Content-Type`/metric name | Exporter cũ HTTP 200 nhưng scrape fail |
| SD/relabel | Target labelset và regex | Regex thay cách match newline |
| TSDB | WAL/block format và retention | Binary cũ không đọc được dữ liệu mới |
| PromQL | Selector/function/type semantics | Range chính xác một biên mất mẫu |
| Rules | Output labels, eval timing, health | Alert pending reset/no-data |
| HTTP API | Query result/error/warnings | Client không đọc được histogram response |
| Remote backend | Protobuf format, metadata, dedup | Sender ghi lỗi hoặc data mất |
| Grafana | Query/legend, no-data settings | Panel xanh giả vì No Data được ép 0 |
| Alertmanager | API v2, route/receiver | Prometheus gửi lỗi tới Alertmanager cũ |

## 3. Định nghĩa một thay đổi cần kiểm chứng

```text
CHANGE_ID: PROM-UPGRADE-2026-EXAMPLE
SOURCE_VERSION: v2.55.x        (ví dụ)
TARGET_VERSION: v3.x.y         (thay bằng tag đã được duyệt)
DEPLOYMENT_MODE: Server / Agent
DEPLOYMENT_PLATFORM: systemd / container / Kubernetes
TSDB_STORAGE: persistent volume / ephemeral
PROMQL_CONSUMERS: Grafana, recording rules, alerting rules, API clients
INTEGRATIONS: Alertmanager, remote-write/read, OTLP, federation
FEATURE_FLAGS: old and target exact lists
SUCCESS_BUDGET: scrape coverage, rule failures, data freshness, query parity
ROLLBACK_TARGET: version có thể đọc TSDB/WAL thực tế
OWNER: Observability Team
```

Không dùng một câu mơ hồ như “nâng Prometheus lên bản mới nhất”: version tag phải **bất biến** để tái lập lỗi và rollback. Pin cả image digest nếu quy trình cung ứng yêu cầu, không dùng `latest` cho deployment quan trọng.

### 3.1. Ba loại khác biệt

1. **Breaking:** cấu hình không còn hợp lệ, scrape fail, query parse error hoặc TSDB không thể downgrade.
2. **Behavioral:** query vẫn chạy nhưng output khác do range boundary/normalization, alert delay hoặc dedup.
3. **Operational:** hiệu năng, default resources, logging format, lifecycle, HTTP flags, remote queue.

Nhóm thứ hai thường nguy hiểm nhất vì health checks có thể **đều xanh**; cần golden queries và phép so output.

## 4. Tạo baseline trước thay đổi

Từ **chính Prometheus hiện tại**, ghi:

```bash
prometheus --version
promtool --version
prometheus --help
```

Đồng thời lưu **startup args đang chạy thật**, config effective, rule inventory, số targets và TSDB/remote state. File YAML trên Git có thể không bằng config runtime (ConfigMap được render, Helm values, mount secrets, API reload thất bại).

### 4.1. API về build và configuration

```bash
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/status/buildinfo'

curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/status/config'

curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/status/flags'
```

**Chỉ thực hiện tại endpoint đã cấp quyền.** Config API có thể phản ánh địa chỉ hệ thống và các phần cấu hình nhạy cảm; che thông tin trước khi lưu vào ticket. `flags` phản ánh runtime flags thực tế; `config` phản ánh cấu hình đã nạp, không thay cho audit file trên đĩa.

### 4.2. Snapshot rule và target inventory

```bash
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/rules'

curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=active'
```

Ghi expected `job,instance`, target state, rule `file/group`, recording metric names, alert labels và Alertmanager endpoints. Không chỉ đếm `up==1`, vì target **biến khỏi discovery** có thể không còn series `up`.

### 4.3. Baseline hiệu năng và data freshness

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

```promql
increase(prometheus_rule_evaluation_failures_total[30m])
```

```promql
increase(prometheus_rule_group_iterations_missed_total[30m])
```

```promql
time() - timestamp(up{job="prometheus"})
```

**Đừng so một con số tức thời** trong giờ thấp tải với mục tiêu giờ cao tải: lấy ít nhất một khoảng tải đại diện và mô tả mùa vụ/traffic.

## 5. Chốt bộ nguồn thông tin cho nâng cấp

Thứ tự ưu tiên khi quyết định tính tương thích:

1. **Release notes đúng tag đích** và các tag trung gian.
2. **Migration guide** cho ranh giới major/minor liên quan.
3. **Reference configuration** và **feature flags** của đúng tag.
4. **PromQL docs**/API stability/docs versioned và unit tests.
5. **Client/receiver compatibility docs** (Alertmanager, Thanos, Cortex, Mimir, VictoriaMetrics, Grafana/OTel) theo các hệ thật sự dùng.
6. Test và log trong chính staging/canary.

**Không đọc một trang `latest` rồi suy kết quả ngược cho version cũ.** Ở nhiều trang Prometheus, mục `latest` là hợp đồng hiện hành, còn cấu hình bản 2.x có thể thiếu fields hoặc có defaults khác.

### 5.1. Ma trận thay đổi nên lập

| Change | Version ảnh hưởng | Query/config bị tác động | Chủ sở hữu | Test | Risk |
|---|---|---|---|---|---|
| Range trái mở | 2.x→3.x | `rate/count_over_time`, subqueries | SLO | Golden queries | High |
| Regex newline | 2.x→3.x | Label matcher, relabel | Platform | Selector tests | Medium |
| Header Content-Type | 2.x→3.x | Scrape exporter cũ | Service | HTTP scrape | High |
| `le/quantile` normalize | 2.x→3.x | Histogram alerts | Observability | Query parity | High |
| TSDB downgrade floor | 2.x→3.x | Persistent data | SRE | Rollback drill | Critical |
| Native histogram controls | 3.8/3.9 | Scrape/remote write | Observability | Type tests | High |
| Experimental PromQL function | Tùy tag | Rule parse/runtime | Query owner | Binary-specific tests | High |

Gán risk dựa trên **tác động sản xuất** chứ không chỉ dựa vào “breaking” từ changelog. Một thay đổi log format có thể làm mất điều tra nếu parser phụ thuộc key cũ; một thay đổi `le` có thể làm mất cảnh báo latency.

## 6. PromQL thay đổi ranh giới range selector khi lên 3.x

Trong Prometheus 3, **range selectors và lookback sử dụng biên trái mở, biên phải đóng**: một range `metric[5m]` tại timestamp T xét các mẫu trong **(T−5m, T]**. Trước Prometheus 3, trường hợp mẫu nằm đúng biên trái có thể được tính vào range, nhất là khi scrape, query step và cửa sổ được căn thẳng hàng.

Ví dụ các samples:

```text
t=0m  0
t=1m  60
t=2m  120
t=3m  180
t=4m  240
t=5m  300
```

Tại T=5m:

```promql
count_over_time(demo_requests_total[5m])
```

- Với biên trái mở của v3, kết quả là **5 samples** (t=1,2,3,4,5).
- Với một số trường hợp v2 có biên trái đóng, có thể thấy **6 samples** khi sample t=0 đúng biên.
- Với `[6m]` ở T=5m, cả sáu mẫu nằm trong cửa sổ, nhưng phải test đúng evaluation time.

### 6.1. Lỗi dễ bỏ sót ở subquery

```promql
rate(
  (sum by (job) (some_gauge))[1m:1m]
)
```

Đây chỉ là ví dụ về **hình dạng query ở cửa sổ ngắn**, không phải công thức rate chuẩn cho Gauge. Nếu subquery resolution là 1m và range 1m, ở v3 có thể chỉ còn **một** giá trị vì biên trái mở; `rate` cần ít nhất hai samples nên có thể **trả empty**. Trong v2 cùng test căn thời gian có thể từng thấy hai points.

Nếu nghiệp vụ thực sự cần mức thay đổi của một chuỗi đã aggregate và phù hợp Counter semantics, hãy **chọn cửa sổ đủ ít nhất hai điểm** theo cadence thực; ví dụ `[2m:1m]` có thể chứa hai điểm aligned. Không dùng quy tắc “đổi mọi [1m] thành [2m]” trên mọi PromQL; phải xem ý nghĩa và coverage.

### 6.2. Quy tắc test mới

- Đặt test với samples **nằm đúng biên trái**.
- Đặt test lệch biên (ví dụ evaluation timestamp giữa hai scrapes).
- Test cả một sample, hai samples và missing sample.
- Với `rate/increase`, kiểm Counter reset/extrapolation, không chỉ số samples.
- Với alert `for`, xác nhận expression không chuyển empty khi vừa nâng phiên bản.

**Rủi ro:** một recording rule giờ trả empty, rồi alert dùng output ấy im lặng dù syntax vẫn hợp lệ.

## 7. PromQL: regex dot có thể match newline sau nâng cấp

Trong Prometheus 3, các regex label matchers có pattern `.` match cả ký tự newline. Ví dụ `.*` từng không match các giá trị có newline trong v2 theo semantics Go RE2 trước thay đổi, còn v3 có thể match.

```promql
http_requests_total{route=~"foo.*bar"}
```

Khi một label value là `foo` + newline + `bar`, query ở v3 có thể chọn series ấy. Nếu business cần **không match newline**, dùng kiểu:

```promql
http_requests_total{route=~"foo[^\\n]*bar"}
```

Ở đây `[^\\n]` diễn đạt “không gồm newline” trong regex string theo escaping của PromQL; kiểm bằng test với giá trị nhãn thật và cú pháp escape đúng. Đừng thay mọi `.` bằng một pattern khác mà chưa xem mục tiêu matcher.

### 7.1. Ảnh hưởng tới relabeling

Không chỉ PromQL: regex trong `relabel_configs` hoặc `metric_relabel_configs` có thể cùng chịu thay đổi matching. Một nhãn exporter chứa newline có thể bỗng khớp rule `keep/drop`, làm một target/series bị nhận hoặc loại khác trước.

### 7.2. Regex matchers có anchoring

Prometheus regex matchers và relabeling thường được **fully anchored** theo ngữ cảnh. Một selector `job=~"api"` không tự bằng contains substring; đừng thêm `.*` bừa bãi để khắc phục vì `.*` có thể match empty value và tăng cardinality.

### 7.3. Cách điều tra

```promql
count by (job, namespace) (
  http_requests_total{route=~".*"}
)
```

Không chạy regex quá rộng trên toàn TSDB lớn. Giới hạn `job/cluster`, so số series matched giữa version cũ/mới **cùng data**, rồi kiểm thực sự có nhãn mang newline. Đây có thể là thay đổi behavior không có query execution error.

## 8. PromQL: `holt_winters` đổi tên và trở thành experimental

Một chuyển đổi ghi trong hướng dẫn v3:

```promql
# Kiểu cũ ở v2.x:
holt_winters(node_memory_MemAvailable_bytes[2h], 0.1, 0.3)
```

```promql
# Ở bản v3 hỗ trợ experimental function:
double_exponential_smoothing(
  node_memory_MemAvailable_bytes[2h],
  0.1,
  0.3
)
```

Function mới được đặt sau flag `--enable-feature=promql-experimental-functions`. Do đó, **chỉ sửa tên function mà không bật feature** có thể khiến query/rule không hợp lệ; chỉ bật feature mà không sửa tên cũ cũng có thể không chạy.

### 8.1. Hệ quả với recording rules

Một rule dùng function experimental có thể khiến `promtool check rules` của binary mới thất bại khi **công cụ cũng chưa được bật feature phù hợp**; Prometheus runtime có thể khác vì flags không đồng bộ. Phải kiểm **cùng tag, cùng feature assumptions** và chạy test thực với biểu thức đó.

### 8.2. Không dùng experimental cho alert critical nếu chưa kiểm ổn định

Experimental functions có thể đổi name/syntax/semantics hoặc bị loại về sau. Khi triển khai, pin version và có **golden data fixtures** chứng minh output, xác định owner/rủi ro và phương án thay thế. Không xem `--enable-feature=...` là cam kết API stability.

### 8.3. Không đoán toàn bộ hàm experimental

Danh sách flags và functions thay đổi theo release. Mở `prometheus --help`, `promtool --help` và tài liệu tag đích. Nếu trong release đích function đã trở thành stable hoặc đổi tên, cập nhật ma trận; tránh giữ hướng dẫn v3.0 như một mặc định vĩnh viễn.

## 9. PromQL: đổi cách bỏ metric name và các flags mới

Một số phiên bản có `--enable-feature=promql-delayed-name-removal`. Khi bật, PromQL trì hoãn bỏ `__name__` đến cuối evaluation ở một số functions/operators thay vì sớm hơn. Mục đích gồm giảm lỗi `vector cannot contain metrics with the same labelset` và hỗ trợ thao tác tên metric trong một số biểu thức.

```promql
rate({job="api",__name__=~".*_total"}[5m])
```

Đây là dạng chọn nhiều metric names qua một selector; **không mặc định** output labelsets và collision behavior sẽ giống nhau giữa flags. Với raw Counters khác nhau nhưng các nhãn thường còn lại giống nhau, nếu tên bị bỏ sớm, các series có thể trùng result labelset.

### 9.1. Khi cần đổi `__name__`, hãy test trên cả hai engines

Test cần ghi:

- Input metric names (nhiều metrics cùng normal labels).
- Expression đầy đủ.
- Kết quả/labelsets ở old vs new flags.
- Có collision hay empty/error không.
- Query consumer cần tên trong output hay recording rule gán metric name mới.

**Không bật flag chỉ để một dashboard hết lỗi** mà chưa kiểm các recording rules khác. Có thể thay đổi semantics những query đang dùng `__name__` như grouping/label manipulation.

## 10. Tên metric và label UTF-8: 3.x cho phép nhiều dạng hơn

Prometheus 3 hỗ trợ UTF-8 trong metric và label names. Trước đó, bộ tên “legacy” chủ yếu gồm ký tự chữ Latin, số, dấu gạch dưới và một số ký tự đặc biệt như dấu hai chấm. Điều này ảnh hưởng:

- Exposition format/content negotiation của exporter.
- Metric name validation tại ingestion.
- PromQL parser/selector.
- Remote Write receiver và downstream query backend.
- Mapping của OTel resource attributes.

### 10.1. Query một metric có dấu chấm hoặc ký tự UTF-8

```promql
{"http.server.request.duration"}
```

Hoặc dùng selector `__name__`:

```promql
{__name__="http.server.request.duration"}
```

Label name không hợp cú pháp unquoted legacy có thể phải đặt trong quotes theo extended selector syntax:

```promql
{"http.server.request.duration", "service.name"="checkout"}
```

**Tránh copy làm rule production trước khi kiểm parser tag/feature.** Một số release có feature flag cho unquoted UTF-8 names; cú pháp quoted trong braces được thiết kế cho interoperability và giảm ambiguity.

### 10.2. Giữ legacy validation nếu ecosystem chưa tương thích

```yaml
global:
  metric_name_validation_scheme: legacy
```

Hướng dẫn v3 cho phép cấu hình validation scheme để ép tên metric/label theo legacy. Có thể override per-scrape nếu release hỗ trợ. Tuy nhiên **validation ≠ translation**: chặn một tên mới không tự đổi tên thành một tên cũ đúng mapping.

### 10.3. Không phải cứ lên 3.x là names tự đổi

Tên thực tế còn phụ thuộc client library, exporter escaping/Accept negotiation, OTLP translation strategy, metric relabeling và downstream. Một exporter vẫn xuất `http_requests_total` thì vẫn là tên cũ. Nên so **số series cho từng metric name**, không mặc định toàn hệ sẽ chuyển UTF-8.

## 11. UTF-8 content negotiation và tránh double naming

Trong hệ sinh thái mới, scraper có thể gửi `Accept` với tham số `escaping=allow-utf-8` để yêu cầu tên UTF-8 nguyên bản. Khi không được thông báo hỗ trợ, exporter có thể chuyển tên không hợp legacy sang underscore-escaped hoặc schema khác.

Ví dụ một producer có nguồn tên:

```text
http.server.request.duration
```

Nếu một backend thấy `http_server_request_duration` còn backend mới thấy `http.server.request.duration`, đó có thể là **hai time series names** khác nhau, không phải một query lỗi ngẫu nhiên. Cần chính sách canonical naming cho multi-cluster và migration window.

### 11.1. Đối chiếu mapping trước và sau

| Input name | Legacy translation giả định | UTF-8/no-translation |
|---|---|---|
| `http.server.requests` | `http_server_requests` | `http.server.requests` |
| `service.name` label | `service_name` | `service.name` |
| `my_metric_total` | `my_metric_total` | `my_metric_total` |

**Các biến thể trên chỉ minh họa có thể xảy ra**, không khẳng định mọi exporter/OTel SDK dùng cùng translation scheme. Tham số negotiation như `underscores`, `dots` hoặc `values` có chiến lược riêng; xác minh actual response từ exporter.

### 11.2. Không tự động tạo hai recording names cho một event

Nếu dùng cả legacy và UTF-8 names trong giai đoạn chuyển tiếp, tránh ghi cùng logical event hai lần trong cùng SLO denominator. Có thể tạo shadow query/recording output **tách tên** để so, sau đó cutover consumers. Ghi rõ “cái nào authoritative” cho alerting.

## 12. Cờ parser liên quan đến UTF-8 không giống validation ingest

Ví dụ feature flag `--enable-feature=promql-unquoted-utf8-names` ở các bản hỗ trợ cho phép một số tên UTF-8/dấu chấm ở dạng không quoted:

```promql
http.server.requests{service.name="api"}
```

Nhưng:

- Ingestion validation scheme quyết định tên nào được chấp nhận.
- Exposition negotiation quyết định producer gửi encoding nào.
- PromQL parsing flag quyết định cú pháp **viết truy vấn**.
- Remote storage/query engine phải hỗ trợ tên đầy đủ để end-to-end thành công.

Không đánh đồng “Prometheus đã ingest UTF-8” với “mọi Grafana/PromQL expressions cũ đều còn đúng”. Trong canary kiểm cả client queries, recording expressions, labels và dashboard aliases.

## 13. Scrape Content-Type nghiêm ngặt hơn từ Prometheus 3

Một breaking change lớn: Prometheus v3 yêu cầu scrape response mang `Content-Type` hợp lệ/được nhận biết theo protocol. Prometheus v2 có những trường hợp fallback ngầm sang Prometheus text exposition khi thiếu hoặc không hiểu header; v3 có thể **fail scrape** dù endpoint HTTP trả status 200.

### 13.1. Kiểm endpoint trước upgrade

```bash
curl --silent --show-error --head \
  'http://exporter-lab:9100/metrics'
```

Vì một số exporters **không hỗ trợ HTTP HEAD**, phương pháp chắc hơn là GET và xem response headers (không xuất secrets):

```bash
curl --silent --show-error --include \
  'http://exporter-lab:9100/metrics'
```

Các Content-Type được tài liệu di trú liệt kê gồm Prometheus text protocol các version được hỗ trợ, OpenMetrics text và protobuf MetricFamily. Đối chiếu chính xác tên và version từ **migration guide**, không đoán “text/plain là đủ” khi version/content format sai.

### 13.2. Cách xử lý ưu tiên

1. **Sửa exporter** để trả Content-Type đúng protocol thực sự được xuất.
2. Nâng client library/exporter nếu nó cũ, không tự đổi payload type bằng proxy.
3. Nếu thật sự chưa sửa được exporter, cấu hình `fallback_scrape_protocol` cho scrape job **khi target release hỗ trợ**; chỉ rõ protocol thực của payload.

Ví dụ **chỉ dùng khi endpoint thực trả Prometheus text 0.0.4** nhưng thiếu header:

```yaml
scrape_configs:
  - job_name: legacy-exporter
    static_configs:
      - targets: ["legacy-exporter:9100"]
    fallback_scrape_protocol: PrometheusText0.0.4
```

**Không gán fallback cho một endpoint xuất OpenMetrics hay protobuf mà không kiểm payload**. Fallback giúp tương thích tạm; không tự chữa sample malformed hoặc cardinality/metric name errors.

### 13.3. Lỗi liên quan nhưng khác loại

| Triệu chứng | Nguyên nhân có thể | Kiểm ở đâu |
|---|---|---|
| HTTP 200 nhưng `up=0` | Content-Type thiếu/không hợp lệ | Scrape logs / target page |
| HTTP 200 và `up=1` nhưng metrics mất | Metric relabeling/format/labels | `/metrics` và raw query |
| HTTP 401/403 | Auth/TLS/proxy | Scrape config/credentials |
| HTTP 404 | `metrics_path` sai | Target URL |
| `sample_limit` exceeded | Ingest giới hạn | Scrape logs/metrics |

Nếu upgrade 2.x→3.x làm hàng loạt exporters `up=0` cùng thời điểm, Content-Type phải nằm trong danh sách kiểm **sớm**, không chỉ tăng `scrape_timeout`.

## 14. Nhãn `le` và `quantile` được chuẩn hóa khi ingest

Trong Prometheus 3, giá trị nhãn `le` của classic histograms và `quantile` của summaries được chuẩn hóa thành biểu diễn float khi ingest. Ví dụ:

```text
Trước (tùy exposition protocol): le="1"
Sau v3:                       le="1.0"
```

Đây là **thay đổi giá trị nhãn**, nên **series identity thay đổi**. Query pin nhãn cũ có thể trả empty:

```promql
# Có thể không còn match series v3:
http_request_duration_seconds_bucket{le="1"}
```

Query mới tương ứng:

```promql
http_request_duration_seconds_bucket{le="1.0"}
```

### 14.1. Histogram quantile chuẩn thường không cần pin `le="1"`

```promql
histogram_quantile(
  0.95,
  sum by (cluster, namespace, service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Biểu thức này sử dụng **toàn bộ buckets** và giữ nhãn `le`; nếu bucket schemas phù hợp, nó thường chịu được việc format string của `le` thay đổi hơn selector pin một giá trị. Nhưng trong cửa sổ **bắc qua thời điểm migration**, một số series cũ và mới có thể đồng tồn tại/đổi labelset, nên vẫn cần kiểm output bằng dữ liệu lịch sử.

### 14.2. Những chỗ phải tìm regex/exact matching

- Alerting rule `le="1"` hoặc `quantile="0.5"`.
- Dashboard variable filters và panel queries.
- Recording rule output grouped by `le`.
- Tests có expected labels `le="1"`.
- Remote backend/analytics cần series identity ổn định.

**Không dùng `le=~"1.*"` để chữa nhanh** nếu matcher có thể chọn cả buckets `1.0` và `10` hoặc những giá trị khác. Chỉ chọn đúng series/boundaries theo data contract.

### 14.3. Metric relabeling giữ representation cũ chỉ là phương án có điều kiện

Migration guide có nêu cách dùng `metric_relabel_configs` để duy trì một số nhãn cũ, nhưng cách này phải kiểm chính xác regex/capture groups và ảnh hưởng histogram cardinality. Ưu tiên **cập nhật consumers sang dạng normalized** khi có thể; nếu giữ representation cũ, chỉ áp với metrics cần giữ tương thích trong khoảng di trú có kiểm thử.

## 15. Thay đổi target address/port mặc định trong v3

Một số flags v2 liên quan tự thêm default scrape port theo scheme được tích hợp thành behavior v3. V3 **không tự động thêm cổng mặc định** vào target label/address theo cách cũ nếu URL đã khai báo không có port.

### 15.1. Vì sao biểu đồ bỗng tách series?

Trước upgrade:

```text
up{job="web",instance="example.internal:443"} 1
```

Sau upgrade có thể xuất:

```text
up{job="web",instance="example.internal"} 1
```

Nếu target config/discovery được khai báo thiếu explicit port, nhãn `instance` thay đổi, tạo một time series mới và làm rules pin instance cũ không match. Đây là **thay đổi identity**, không nhất thiết target down.

### 15.2. Cách phòng tránh

Khai báo rõ port khi endpoint/protocol đòi hỏi ổn định, ví dụ `example.internal:443`, hoặc chuẩn hóa target labels có chủ đích. Không dùng relabeling regex xóa mọi port vì hai instances khác ports có thể trở thành cùng labelset.

### 15.3. Cần kiểm SD trên workload động

Với Kubernetes SD, metadata port/endpoints có thể thay khi Service/Pod rollout. Đối chiếu `/api/v1/targets`, label `instance`, `__address__` sau relabel và raw `up`; `promtool check config` không chứng minh target inventory runtime đúng.

## 16. Alertmanager API v1 không còn được Prometheus 3 hỗ trợ

Hướng dẫn di trú v3 ghi nhận Prometheus không còn hỗ trợ Alertmanager **v1 API**; cần Alertmanager tương thích với **v2 API**.

Ví dụ cấu hình target:

```yaml
alerting:
  alertmanagers:
    - api_version: v2
      static_configs:
        - targets:
            - alertmanager.internal:9093
```

### 16.1. Không chỉ sửa YAML thành v2

- Xác định Alertmanager binary/version đích hỗ trợ API v2.
- Kiểm network/TLS/auth/route_prefix/reverse proxy.
- Test alert sandbox từ Prometheus tới Alertmanager và receiver.
- Kiểm `/api/v1/alertmanagers` trong Prometheus để biết discovered Alertmanagers.
- Kiểm notifications failed/dropped/retried ở cả Prometheus và Alertmanager.

Một rule có thể `firing` trong Prometheus mà notification không đến nếu đường Alertmanager API không tương thích. **Rule engine health và alert delivery là hai lớp độc lập**.

### 16.2. HA và dedup

Khi rolling upgrade hai Prometheus replicas, tạm thời hai instances có thể đánh giá rules theo semantics hơi khác nhau. Alertmanager có thể deduplicate nếu alert labels/identities giống nhau; nếu external labels/alert_relabeling đổi, có thể tạo **hai alert instances khác nhau** và page trùng. Kiểm nhãn `cluster,alertname,service,severity` và replica label policy.

## 17. Flags v2 được thay bằng behavior hoặc flags khác ở v3

Một số thay đổi được migration guide ghi rõ:

| Cách gọi cũ/feature | Ý nghĩa tại v3 | Hành động |
|---|---|---|
| `promql-at-modifier` | Hành vi tích hợp | Bỏ flag cũ khỏi `--enable-feature` |
| `promql-negative-offset` | Hành vi tích hợp | Rà lại tests sử dụng negative offset |
| `new-service-discovery-manager` | Hành vi tích hợp | Kiểm target inventory |
| `expand-external-labels` | Hành vi tích hợp | Kiểm biến môi trường khi expand labels |
| `no-default-scrape-port` | Hành vi tích hợp | Kiểm nhãn instance/address |
| `agent` feature | Chế độ Agent dùng `--agent` | Sửa startup args theo binary |
| `remote-write-receiver` feature | Dùng `--web.enable-remote-write-receiver` | Sửa startup args và auth/security |
| `auto-gomemlimit` | V3 có memory-limit behavior tự động | Kiểm quota/container limits |
| `auto-gomaxprocs` | V3 có CPU quota behavior tự động | So CPU/tuning với baseline |

Tùy release, một flag cũ có thể chỉ cảnh báo deprecated hoặc thành **không hiệu lực**, thay vì gây lỗi startup. **Không chấp nhận warning “ignored” như evidence feature vẫn hoạt động**.

### 17.1. External labels dùng biến môi trường

Ví dụ cấu hình:

```yaml
global:
  external_labels:
    cluster: "prod-eu"
    replica: "a"
```

Nếu actual config dùng environment references, v3 behavior có thể thay giá trị label dựa trên **môi trường process runtime**, missing variable thành empty và ký tự dollar có escape rules riêng. Kiểm explicit resolved labels qua remote write/Alertmanager trước rollout; không in secrets ra logs để debug interpolation.

### 17.2. Không làm mất HA identity

Hai Prometheus replicas gửi remote write cần một identity/tập external labels phù hợp HA dedup backend. Nếu env expansion đổi `replica` thành empty trên một node, global backend có thể gặp duplicate/out-of-order hoặc double count. Đối chiếu runtime env, flags, config, và remote backend contract trên từng replica.

## 18. CPU/memory defaults cũng là thay đổi vận hành

Prometheus v3 có behavior liên quan `GOMEMLIMIT` và `GOMAXPROCS` dựa vào container memory/CPU quota (theo migration guide). Điều này có thể làm metrics CPU, GC và query latency thay đổi khi nâng cấp, nhất là nếu trước đây process không tự lấy giới hạn container.

### 18.1. Các phép kiểm

```promql
process_resident_memory_bytes
```

```promql
rate(process_cpu_seconds_total[5m])
```

```promql
go_memstats_heap_alloc_bytes
```

Theo dõi thêm CPU throttling, OOMKilled, TSDB head series và rule evaluation duration theo metric thực của phiên bản đang chạy. Một số Go runtime metrics có thể đổi tên/deprecate theo Go/prometheus exporter, do đó dashboard không được phụ thuộc tuyệt đối một family mà không kiểm availability.

### 18.2. Không tắt defaults ngay để “giống v2”

Nếu GC load thay đổi, so resource limits, memory pressure, traffic, query concurrency và GOGC/GOMEMLIMIT. Chỉ override default bằng flags/env **được binary đích hỗ trợ** và có benchmark/rollback. Tăng CPU concurrency mù quáng có thể làm TSDB/query contention cao hơn.

## 19. Log format và các hệ thống phân tích phụ thuộc log

Prometheus 3 chuyển logger sang `log/slog`, làm thay đổi format/fields của log entries so với một số bản v2.

Hệ quả:

- Parser/grok rule dựa vào `caller=` hoặc `ts=` có thể không còn match.
- Log severity có thể được viết theo convention khác.
- Dashboard “scrape failure count from logs” có thể đột nhiên về 0 **vì parser hỏng**, không phải lỗi đã hết.
- Truy vấn bảo mật/audit có thể bỏ qua events mà parser không nhận.

### 19.1. Kiểm canary log pipeline

Đẩy logs canary qua pipeline ingestion đang dùng, tạo một config validation failure trong staging có kiểm soát, kiểm parser extract `time/level/source/msg` và alert logs. Không đổi production log parser trước khi biết đủ các phiên bản cũ/mới cùng tồn tại trong rolling rollout.

### 19.2. Tách structured logs khỏi text matching

Ưu tiên parse field names có version-aware mappings; log error types ổn định ở dashboard layer, không hardcode cả dòng log format. Giữ raw logs trong thời hạn cần để điều tra nếu parser chưa theo kịp.

## 20. Native histograms: feature flag có thể trở thành no-op

Native histograms được hỗ trợ thử nghiệm trong các bản v2 với `--enable-feature=native-histograms`. Theo tài liệu chính thức:

- Bắt đầu từ **Prometheus 3.8**, native histogram hỗ trợ ở mức stable, nhưng **scrape native histograms vẫn cần bật** thông qua cấu hình `scrape_native_histograms`.
- Ở 3.8, flag cũ còn có tác dụng chuyển default `scrape_native_histograms` thành true trong một số trường hợp tương thích.
- Bắt đầu từ **3.9**, `--enable-feature=native-histograms` trở thành **no-op**; muốn scrape native histograms phải đặt cấu hình rõ ràng.

Vì vậy, việc giữ một dòng flag cũ trên command line rồi kiểm không có startup error **không chứng minh** native samples vẫn được ingest.

### 20.1. Ví dụ cấu hình explicit ở bản hỗ trợ

```yaml
global:
  scrape_interval: 15s
  scrape_native_histograms: false

scrape_configs:
  - job_name: native-hist-canary
    scrape_native_histograms: true
    static_configs:
      - targets: ["histogram-canary:8080"]
```

Đây là ví dụ **bật native histogram cho canary job**, không tự bật cho toàn bộ workloads. Khi đã xác nhận receiver/query backend compatibility, có thể mở rộng; phải xem `global` và `scrape_config` fields đúng target version.

### 20.2. Classic và native có thể khác series inventory

Với classic histograms, input điển hình là các `_bucket{le=...}`, `_sum` và `_count`; với native histogram, một sample chứa phân phối. Tùy `scrape_native_histograms` và `always_scrape_classic_histograms`, số lượng series/metric names có thể thay, ảnh hưởng dashboard dùng `_bucket`.

```promql
# Classic:
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

```promql
# Native (nếu histogram samples thực tồn tại):
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
```

**Không dùng một biểu thức thay thế máy móc:** verify sample type, bucket bounds/schemas, units, reset semantics, API warnings và output quantile bằng dữ liệu mẫu có thể tính được.

### 20.3. Kiểm cho cả remote write

Nếu native histograms được ingest local nhưng backend remote không nhận/không gửi, Grafana datasource dùng remote backend có thể thấy No Data trong khi local query khỏe. Tại remote_write, kiểm `send_native_histograms` (hoặc behavior của protobuf message v2), receiver capabilities và số samples dropped/retried.

### 20.4. Không đưa cấu hình v3.8 vào binary cũ

`promtool check config` trên một version có thể từ chối `scrape_native_histograms` nếu version ấy chưa hỗ trợ field. Đặt config file versioned hoặc dùng templating theo deployment; không ép parser cũ bỏ qua unknown fields trong production để “deploy chung” YAML.

## 21. Sự thay đổi sample type ảnh hưởng toán học PromQL

Native histogram không phải một float Counter bình thường:

- `rate`/`increase` có thể xử lý Counter native histogram theo syntax hỗ trợ.
- Một range chứa float + native histogram có thể làm một số functions **loại element** với warning.
- Một số toán tử giữa float/native histogram không hợp lệ.
- Bucket schema không tương thích có thể làm aggregation không có output như kỳ vọng.

### 21.1. Golden queries cho histogram

```promql
count({__name__="http_request_duration_seconds_bucket"})
```

```promql
count({__name__="http_request_duration_seconds"})
```

```promql
histogram_quantile(
  0.9,
  sum by (cluster, service, le) (
    rate(http_request_duration_seconds_bucket[10m])
  )
)
```

```promql
histogram_quantile(
  0.9,
  sum by (cluster, service) (
    rate(http_request_duration_seconds[10m])
  )
)
```

Chọn những queries thật sự **tồn tại** ở deployment; hai `count` chỉ đếm số **series names**, không chứng minh kiểu sample native vs float. Query API JSON metadata/`HELP/TYPE`, warnings và nguồn exporter phải được đối chiếu.

### 21.2. Không so p95 với dung sai tuyệt đối 0

Classic histogram và native histogram có mô hình buckets khác nhau, nên quantile ước lượng có thể khác dù latency thực không đổi. Thống nhất **đơn vị giây**, phân phối đầu vào và tolerance dựa trên SLO/độ chính xác mong muốn, không định nghĩa “PASS nếu số bit float y hệt”.

### 21.3. Lưu ý khi đổi remote-backend storage

Remote Write 1.0 và 2.0 có biểu diễn metadata/native histograms khác nhau; một receiver có thể không hỗ trợ Native Hist hoặc schema mới. Không bật scrape native trước khi kiểm full pipeline, nhất là khi long-term backend là nguồn duy nhất cho báo cáo lịch sử.

## 22. Remote Write 1.0 và 2.0 không phải cùng payload

Prometheus hỗ trợ protobuf message cũ `prometheus.WriteRequest` của Remote Write 1.0 và message `io.prometheus.write.v2.Request` của Remote Write 2.0 (theo version). Giao thức v2 cải thiện hiệu quả và mang metadata, start timestamps và native histograms theo contract khác.

### 22.1. Cấu hình ví dụ có chủ đích

```yaml
remote_write:
  - url: https://metrics-receiver.example.invalid/api/v1/write
    protobuf_message: io.prometheus.write.v2.Request
    # Một số cấu hình khác được lược bỏ cho lab.
```

**Đây không phải config để deploy trước khi kiểm receiver**. URL ví dụ không trỏ vào backend thật; tham số `protobuf_message` có thể không tồn tại trong binary cũ. Một số backends chỉ nhận `prometheus.WriteRequest` hoặc dùng đường API riêng.

### 22.2. Ma trận khả năng tương thích

| Sender | Receiver | Kết luận |
|---|---|---|
| RW1 payload | Chỉ RW1 | Có thể hoạt động nếu auth/schema đúng |
| RW2 payload | Có RW2 | Test metadata, exemplars/native hist |
| RW2 payload | Chỉ RW1 | Có thể từ chối request/không ingest |
| RW1 payload | Receiver hỗ trợ cả | Có thể vẫn thiếu metadata/features của RW2 |

Không chỉ xem HTTP 200: kiểm **ingested series/sample counts** và query thực sau receiver. Một receiver có thể trả success một phần hoặc xử lý khác dự kiến; cần inspect response headers/metrics theo spec và producer queue metrics.

### 22.3. Rollout remote protocol độc lập

Đừng đồng thời đổi Prometheus major version, remote protobuf message, authentication và toàn bộ receiver cluster. Mỗi thay đổi độc lập phải có:

- Target receiver version/capabilities.
- Sender queue/retries/dropped samples baseline.
- One canary sender (không double send nếu backend không dedup).
- Backend sample freshness and metadata readback.
- Rollback protobuf setting nếu receiver chưa tương thích.

## 23. Remote write 2.0: kiểm cả phản hồi một phần

Với Remote Write, một HTTP response có thể không chỉ là “thành công toàn bộ hoặc thất bại toàn bộ” ở mức nghiệp vụ; behavior của receiver có thể liên quan đến số samples đã được ghi và schema/errors. Các sản phẩm có thể hỗ trợ subset.

### 23.1. Bộ kiểm vận hành

```promql
prometheus_remote_storage_samples_pending
```

```promql
rate(prometheus_remote_storage_failed_samples_total[5m])
```

```promql
rate(prometheus_remote_storage_dropped_samples_total[5m])
```

```promql
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

**Tên/labels có thể khác theo version**. Cần xác minh `HELP/TYPE` thực và queue labels như `remote_name`/`url`, không lấy một family vắng mặt làm zero. Receiver phải có hệ giám sát riêng về ingest/dropped/out-of-order.

### 23.2. Không tăng retry budget mù quáng

Nếu receiver từ chối RW2 payload vì không hỗ trợ, tăng `queue_config.max_shards` hoặc retry không làm payload đúng. Nó có thể tăng memory/WAL backlog. Phải phân biệt **permanent protocol incompatibility** với **temporary 429/5xx** theo policy retry trong version đích.

## 24. OTLP receiver: ingestion path và translation strategy

Prometheus có khả năng nhận OTLP metrics (theo version/flags), ví dụ qua `/api/v1/otlp/v1/metrics` khi OTLP receiver được bật. Tuy nhiên **metric name translation**, resource attribute promotion và temporality có thể thay đổi giữa các release.

### 24.1. Ví dụ kiểm source map

```text
OTLP source:
  metric = http.server.request.duration
  resource = service.name=checkout, k8s.namespace.name=shop

Prometheus query:
  có thể là http_server_request_duration_seconds_*
  hoặc tên UTF-8/OTel khác tùy translation strategy
```

Không tuyên bố một tên cụ thể là universal. Khi thay `otlp.translation_strategy`, đối chiếu actual label names, unit suffixes, metric type và recording rules/alerts.

### 24.2. Delta vs cumulative temporality

PromQL `rate` và `increase` cho Counter được thiết kế với **cumulative** samples. Nếu một receiver lưu **delta** samples thay vì chuyển sang cumulative, biểu thức đang dùng `rate(counter[5m])` có thể cho kết quả sai. Một số phiên bản cung cấp experimental flags chuyển delta→cumulative hoặc ingest native delta.

Phải phân biệt:

1. Cumulative OTLP metrics được xử lý tương thích Prometheus Counters.
2. Delta OTLP được chuyển sang cumulative ở receiver có state.
3. Delta samples được lưu theo native delta semantics ở feature experimental.

Không bật hai feature delta conversion/native delta đồng thời nếu tài liệu ghi **mutually exclusive**. Với conversion state trong bộ nhớ, restart receiver có thể tạo reset Counter synthetic; cần test qua restart.

### 24.3. Đánh giá kết quả với dữ liệu có số đếm

Gửi một số lượng sự kiện tổng biết trước trong lab, so receiver output, Counter reset behavior, labels, start timestamps và remote-write readback. Đừng chỉ kiểm OTLP HTTP 200; metric có thể được chấp nhận nhưng **translated name khác** khiến SLO query cũ trả empty.

## 25. Experimental features cần inventory theo từng version

Các feature flags có thể thay:

| Nhóm | Ví dụ flags | Rủi ro |
|---|---|---|
| Experimental PromQL | `promql-experimental-functions` | Function name/semantics thay |
| Tên metric query | `promql-unquoted-utf8-names` | Parser/query portability |
| Metric name removal | `promql-delayed-name-removal` | Result labelset collision/behavior |
| Native histogram (theo release) | `native-histograms` và `scrape_native_histograms` | Flag no-op, samples không được scrape |
| Start timestamps | `st-storage`, `use-start-timestamps` | WAL/TSDB compatibility, rate semantics |
| OTLP delta | `otlp-deltatocumulative`, `otlp-native-delta-ingestion` | Temporality và state resets |
| Query binary fill | `promql-binop-fill-modifiers` | No Data được fill, semantics có thể đổi |

**Không coi đây là danh sách đầy đủ hoặc mặc định đang bật.** Kiểm tên flag, version first-supported, stage (experimental/stable/deprecated/no-op), default và tính năng xung đột trong tài liệu tag tương ứng.

### 25.1. Ví dụ kiểm startup args thực

```bash
prometheus --version
prometheus --help
```

Nếu một flag experimental không có trong `--help` của binary đích, không cố dùng nó. Nếu có nhưng đã no-op, kiểm **behavior metric thực**; logs warning và feature docs quyết định có thể giữ bỏ flag.

### 25.2. Golden tests phải chạy với cả feature enabled và disabled

Nếu một function/query chỉ chạy khi feature flag bật, tạo ít nhất hai tests: negative case khi flag tắt (query phải bị reject nếu documented) và positive case khi bật (result đúng). Đừng chuyển flag ở production chỉ dựa trên parser mà không so output.

### 25.3. Lưu ý storage flags không thể rollback như PromQL flags

Feature `st-storage` trong tài liệu hiện hành dùng WAL records/chunk encodings đặc biệt và có version-read floor. Một flag kiểu này ảnh hưởng **data on disk**, không thể xem như bật/tắt một query feature rồi downgrade tùy ý.

## 26. Storage compatibility: rollback không luôn là thay binary cũ

Một upgrade có thể thay định dạng TSDB index, chunks, WAL hoặc metadata. Từ hướng dẫn di trú **Prometheus 3.0**:

- TSDB đã có thay đổi trong **Prometheus 2.55** để chuẩn bị cho v3.
- Dữ liệu TSDB được Prometheus v3 ghi **chỉ có thể được đọc bởi v2.55 trở lên** theo yêu cầu tương thích này; không được giả định binary v2.54 hoặc cũ hơn mở an toàn.
- Một số features storage xuất hiện **sau v3.0** có thể tạo WAL records/chunk formats với **version floor mới hơn**, nên điều kiện “v2.55 đọc được dữ liệu v3.0” **không phải bảo đảm** cho mọi v3.x và mọi feature.

### 26.1. Ví dụ rủi ro rollback

```text
Trước:
  prometheus-2.54 → PV/data
Nâng:
  prometheus-3.10 → cùng PV/data
Rollback sai:
  prometheus-2.54 → cùng PV/data
```

Nếu TSDB format không được binary cũ đọc, process có thể không khởi động hoặc dữ liệu không an toàn. **Không xóa WAL/blocks để ép nó chạy** nếu chưa có quyết định data recovery rõ ràng; như vậy có thể mất monitoring history.

### 26.2. Mốc trung gian 2.55

Trong migration v2→v3, một phương án là nâng lên **v2.55** trước rồi kiểm tính ổn định, sau đó lên v3. Việc này làm rõ rollback floor cho phần TSDB được guide nêu, nhưng **không thay snapshot, không bảo đảm tính tương thích các flags storage thử nghiệm mới**.

### 26.3. Kiểm feature ảnh hưởng WAL

Ví dụ `st-storage` hiện có chú thích WAL record mới `SamplesV2` chỉ được replay ở Prometheus **3.11 trở lên**. Nếu đã bật feature này và ghi WAL, rollback về 3.10 hoặc v2.55 có thể không xử lý được WAL đó. **Kiểm chính xác các release notes và docs storage của phiên bản đang chạy** trước khi chốt rollback target.

### 26.4. Ma trận quyết định rollback

| Hướng | Điều kiện tối thiểu |
|---|---|
| v3.x → v3.x trước đó | Không dùng WAL/chunk/flags không được bản trước hỗ trợ |
| v3.0 → v2.55 | Đối chiếu TSDB format như migration guide, kiểm config/flags |
| v3.x → v2.54 hoặc cũ hơn | **Không giả định an toàn** với TSDB v3; cần restore bản cũ phù hợp |
| Bản mới → snapshot trước nâng cấp | Restore snapshot **đã xác minh và bảo vệ**, chấp nhận khoảng data gap sau snapshot |
| Bản mới → fresh TSDB + remote backend | Chấp nhận mất local history và tác động rules/alerts; có phê duyệt |

**Rollback khả thi** phải được **thử bằng binary mục tiêu và bản sao dữ liệu** trong staging. Một kế hoạch viết trên giấy nhưng chưa từng thử mở TSDB không đủ.

## 27. Chụp snapshot và sao lưu trước nâng cấp

### 27.1. Dữ liệu/config nào cần bảo vệ?

1. Runtime Prometheus config (đã loại/chặn secrets khi chia sẻ).
2. Recording/alerting rule files theo Git commit/tag.
3. Startup flags, environment variables, image digest, resource limits.
4. TSDB blocks và WAL/head theo phương pháp backup được hỗ trợ.
5. Remote write credentials/config, backend tenancy mapping.
6. Alertmanager config/silences và HA labels nếu thay đổi.
7. Snapshot golden queries, target inventory và labels.

### 27.2. TSDB snapshot API

Prometheus có TSDB snapshot API khi **admin API được bật**:

```bash
curl --fail --silent --show-error --request POST \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot'
```

Đây là ví dụ **môi trường lab/on-prem đã được phép**, không nên mở admin API công khai. `--web.enable-admin-api` là quyền nhạy cảm; giới hạn bằng firewall/auth/reverse proxy và change control. Snapshot tạo directory/metadata theo API; phải **copy an toàn ra storage độc lập** và xác minh restore, không coi cùng một PV là backup.

### 27.3. Không dùng file-copy tùy tiện lúc process đang ghi

Sao chép một phần TSDB directory trong khi WAL/chunks còn đang được cập nhật có nguy cơ tạo bản không nhất quán. Dùng TSDB snapshot API, storage-consistent snapshot hoặc dừng cleanly theo SOP. Phân biệt snapshot blocks với WAL/head khi thiết kế RPO; nếu backup thiếu dữ liệu mới nhất phải ghi rõ recovery gap.

### 27.4. Có cần restore toàn bộ TSDB để rollback?

Tùy chiến lược. Nếu có long-term backend đáng tin và chấp nhận local history gap, có thể dùng fresh TSDB; nhưng recording rules/alerts phụ thuộc lookback, `for` state và query history sẽ bị ảnh hưởng. Khi yêu cầu không mất dữ liệu, phải thiết kế restore đã thử và tính tương thích binary/format.

## 28. Kế hoạch nâng cấp HA: từng replica và không double-alert

Hai Prometheus Server replicas A/B scrape cùng workloads để dự phòng:

```text
                 ┌── Prometheus A (old)
Exporters ───────┤
                 └── Prometheus B (old)
                        │
                   Alertmanager
```

Thứ tự khuyến nghị:

1. Xác nhận **A/B healthy**, cùng rule inventory và external labels/Alertmanager routing phù hợp.
2. Upgrade **A** lên version đích; **B vẫn old** để giữ baseline và khả năng alert evaluation.
3. So metric data, PromQL outputs, rules, target inventory và remote write **A vs B**.
4. Đợi đủ cửa sổ đánh giá có tải đại diện; xử lý khác biệt hoặc rollback A nếu fail.
5. Upgrade **B** sau khi A qua các gates.
6. So A/B sau cùng tag, cùng flags/config, kiểm HA dedup và alert delivery.

### 28.1. Vì sao không nâng đồng thời?

Nếu v3 có breaking scrape protocol hoặc sai rules, nâng cùng lúc sẽ khiến **cả hai replicas** mất signals. Rolling giảm blast radius, nhưng bản old và new vẫn có thể tạo dữ liệu khác nhau trong cửa sổ migration.

### 28.2. Không dùng replica chưa upgrade làm dữ liệu “bằng nhau tuyệt đối”

A/B scrape targets ở lịch khác nhau, có scrape jitter, reset/timestamps và WAL lag, nên raw samples có thể không bitwise identical. So **semantic invariants**: target coverage, labelsets theo contract, rate/ratio trong tolerance, recording outputs, alerts theo scenarios. Với test thuật toán thuần, dùng **fixtures giống hệt** trên old/new PromQL engines.

### 28.3. HA alerts khi semantics khác

Một rule có thể pending trên A (new) nhưng firing trên B (old) vì range boundary khác nhau; đừng coi đó chỉ là “HA dedup bị lỗi”. Kiểm expression, data coverage và output per-instance. Alertmanager dedup dựa trên alert identity labels; nếu external labels khác, có thể page lặp.

### 28.4. Tránh double remote write

Nếu A/B cùng ghi remote backend, xác định **HA dedup** đã cấu hình. Đổi `replica` label/remote-write sender version có thể làm backend nhận hai bản sao như hai series khác nhau. Không dùng `sum without(replica)` làm dedup vì nó **cộng hai lần dữ liệu**.

## 29. Canary, shadow và golden queries

Đặt một bản Prometheus canary ở môi trường cô lập hoặc nâng một replica HA, rồi kiểm:

| Hạng mục | Baseline old | Candidate new | Cách so |
|---|---|---|---|
| Build/version/flags | Snapshot | Target | Exact diff |
| Targets active/up | Count + identities | Count + identities | Set of labels |
| Scrape failures | Rate/instances | Rate/instances | Delta/threshold |
| Total Head series | Theo giờ tải | Theo giờ tải | Cardinality envelope |
| Rule health | OK/ERR | OK/ERR | Diff per rule |
| Alert firing set | Alert labels | Alert labels | Symmetric difference |
| 5xx error ratio | Golden query | Same query | Numeric tolerance |
| Histogram p95 | Query + schema | Query + schema | Units/tolerance |
| `count_over_time` boundary | Golden aligned | New engine | Expected version change |
| Remote write lag | Queue timestamps | Queue timestamps | Freshness budget |

### 29.1. Golden query phải có lý do

Không đủ tạo 100 queries ngẫu nhiên. Chọn bộ query đại diện:

- Counter rate reset-safe theo service.
- Error ratio có numerator/denominator cùng scope.
- P95 classic histogram `_bucket` và native histogram nếu dùng.
- `absent`/stale/missing sample behavior.
- Regex label selectors/SD relabel impact.
- `count_over_time`/subquery đúng ranh giới thời gian.
- Alerts/recording output cụ thể đang phục vụ on-call.

### 29.2. Đánh giá giữa cùng timestamps

```bash
curl --fail --silent --show-error --get \
  'http://old-prometheus:9090/api/v1/query' \
  --data-urlencode 'query=sum by(job)(rate(http_requests_total[5m]))' \
  --data-urlencode 'time=1765000000'

curl --fail --silent --show-error --get \
  'http://new-prometheus:9090/api/v1/query' \
  --data-urlencode 'query=sum by(job)(rate(http_requests_total[5m]))' \
  --data-urlencode 'time=1765000000'
```

Timestamp ở đây **chỉ minh họa**, cần thay bằng thời gian cả hai có data. **Không gửi endpoint lab ra Internet**; đảm bảo auth/TLS/internal networking và không lộ credentials.

### 29.3. Chọn so sánh chính xác cho từng loại query

| Kiểu | Comparator |
|---|---|
 Boolean/empty | Exact result presence/absence |
 Labelset | So set of identities, không phụ thuộc thứ tự JSON |
 Counter rate | Relative/absolute tolerance theo traffic và scrape offsets |
 Error ratio | Fraction ± epsilon có lý do SLO |
 Histogram quantile | Tolerance theo bucket resolution |
 Rule state | Pending/firing/labels với thời gian grace period |
 Cardinality | Absolute count + nhóm labels mới/mất |

**Không so hai kết quả chỉ theo thứ tự mảng JSON**; PromQL API không bảo đảm thứ tự series luôn ổn định. Mẫu nên được map theo labels canonical trước khi so.

## 30. Shadow testing không được tạo alerts thật

Nếu canary Prometheus có cùng alerting rules và kết nối Alertmanager production, nó có thể tạo **double notifications** hoặc firing sớm/khác version. Trong shadow environment:

- Chạy alert rules nhưng route sang Alertmanager sandbox/receiver giả.
- Hoặc tắt alert delivery trên canary theo cấu hình hợp lệ, vẫn quan sát `/api/v1/alerts` nội bộ.
- Không thay đổi alert labels chỉ để thử rồi quên sửa, vì kết quả query/routing có thể khác production.
- Với remote_write, dùng backend/tenant canary hoặc HA-dedup plan; không double-ingest cùng production tenant.
- Có owner và thời gian dừng shadow đúng hạn để không tạo chi phí vô hạn.

### 30.1. Canary không được tự thành nguồn sự thật

Mục tiêu shadow là đối chiếu. Không trỏ Grafana SLA/alerting production sang canary trước phê duyệt. Khi canary rule cho kết quả khác, phải biết đâu là baseline data, đâu là semantic change được chấp thuận.

## 31. Preflight binary/config/rules trên môi trường target

`promtool` nên là **phiên bản tương ứng binary Prometheus đích** (hoặc ít nhất tag được xác nhận tương đương đối với tính năng đang test).

```bash
promtool --version
promtool check config /etc/prometheus/prometheus.yml
promtool check rules /etc/prometheus/rules/recording.yml
promtool check rules /etc/prometheus/rules/alerting.yml
```

Nếu config tham chiếu tất cả `rule_files`, `promtool check config` theo mặc định có thể kiểm cả referenced files, tùy options/version. Kiểm external files thật tồn tại ở mount path của container đích, không chỉ path của CI worker.

### 31.1. Unknown fields cần làm fail hợp lý

Một file config có `scrape_native_histograms` sẽ không được parser bản cũ chấp nhận nếu release không có field. Đừng bật `--ignore-unknown-fields` ở validation rồi cho rằng Prometheus runtime sẽ bỏ qua tương tự; production thường strict và không nạp config.

### 31.2. Feature-gated PromQL trong promtool

Nếu rule dùng experimental function, xác định cách bật feature trong `promtool` tương ứng và chạy test cùng behavior runtime. Một test file chạy PASS trên công cụ có flag nhưng server không có flag vẫn **không đủ**.

### 31.3. Kiểm rule/target relabeling riêng

`promtool check service-discovery /etc/prometheus/prometheus.yml <job>` (nếu binary đích hỗ trợ) có thể xem kết quả SD/relabeling của job. Nó không thay hoàn toàn test runtime với credentials/tokens/Kubernetes API access, nhưng hữu ích khi regex/ports thay đổi.

## 32. Unit test riêng cho ranh giới PromQL v3

Golden fixture:

```yaml
# /lab/boundary-v3.test.yml
rule_files: []

evaluation_interval: 1m
tests:
  - name: v3-range-excludes-left-boundary
    interval: 1m
    input_series:
      - series: 'demo_requests_total{job="canary"}'
        values: '0+60x6'

    promql_expr_test:
      - expr: 'count_over_time(demo_requests_total{job="canary"}[5m])'
        eval_time: 5m
        exp_samples:
          - labels: '{job="canary"}'
            value: 5

      - expr: 'count_over_time(demo_requests_total{job="canary"}[6m])'
        eval_time: 5m
        exp_samples:
          - labels: '{job="canary"}'
            value: 6
```

`0+60x6` tạo samples ở phút 0,1,2,3,4,5,6. Tại T=5m, với PromQL v3 range `[5m]` là (0m,5m] nên có năm samples; `[6m]` là (−1m,5m] nên có sáu.

### 32.1. Chạy trên binary đích

```bash
promtool --version
promtool test rules /lab/boundary-v3.test.yml
```

Fixture này **cố ý đóng băng semantics v3**. Nếu chạy với một bản v2 có behavior biên trái khác và test fail, đó là thông tin chẩn đoán về migration, **không mặc định rằng Promtool bị lỗi**. Lưu expected file/baseline riêng theo engine phiên bản cần kiểm.

### 32.2. Không dùng `count_over_time` để đo requests

`count_over_time` đếm số **samples** trong range, không đếm events. Với Counter, requests/s thường dùng `rate` hoặc mức tăng ước tính `increase`. Test boundary sample count chứng minh **selector semantics**, không chứng minh toàn bộ SLO ratio đúng.

## 33. Unit test ratio qua upgrade, không chỉ syntax

Rule dùng Counter rates:

```yaml
# /lab/slo.rules.yml
groups:
  - name: request-slo
    interval: 1m
    rules:
      - record: service:http_5xx:ratio5m
        expr: |
          sum by (cluster, namespace, service) (
            rate(http_requests_total{status=~"5.."}[5m])
          )
          /
          sum by (cluster, namespace, service) (
            rate(http_requests_total[5m])
          )
```

Test có hai Pods với volumes khác nhau:

```yaml
# /lab/slo.test.yml
rule_files:
  - /lab/slo.rules.yml

evaluation_interval: 1m
fuzzy_compare: true

tests:
  - name: weighted-error-ratio
    interval: 1m
    input_series:
      - series: 'http_requests_total{cluster="prod",namespace="shop",service="checkout",pod="a",status="200"}'
        values: '0+81x8'
      - series: 'http_requests_total{cluster="prod",namespace="shop",service="checkout",pod="a",status="500"}'
        values: '0+9x8'
      - series: 'http_requests_total{cluster="prod",namespace="shop",service="checkout",pod="b",status="200"}'
        values: '0+5x8'
      - series: 'http_requests_total{cluster="prod",namespace="shop",service="checkout",pod="b",status="500"}'
        values: '0+5x8'

    promql_expr_test:
      - expr: 'service:http_5xx:ratio5m{cluster="prod",namespace="shop",service="checkout"}'
        eval_time: 7m
        exp_samples:
          - labels: 'service:http_5xx:ratio5m{cluster="prod",namespace="shop",service="checkout"}'
            value: 0.14
```

Expected 0,14 vì `(9 + 5) / (81 + 9 + 5 + 5) = 14/100`. Hai Pods có ratio 10% và 50% nên `avg(pod ratio)=30%` là **sai** cho request-weighted SLO. Một lần upgrade giữ syntax hợp lệ nhưng đổi metric labels/types hoặc matching có thể làm query trả empty hoặc tỷ lệ khác.

### 33.1. Chạy logic trên hai binary

```bash
promtool check rules /lab/slo.rules.yml
promtool test rules /lab/slo.test.yml
```

Lưu chính xác version của mỗi lần chạy. Nếu bộ tests chỉ PASS trên v3 nhưng fail trên v2, phân tích xem do function/feature support hay range boundary; đừng tự đổi expected value để “cả hai xanh” nếu chưa giải thích được chênh lệch.

### 33.2. Bổ sung edge cases

- Mỗi Pod Counter reset độc lập.
- Chỉ có total Counter, không có 5xx Counter.
- Một Pod missing samples hoặc stale.
- Numerator/denominator bằng 0.
- Hai environments cùng tên service nhưng khác `cluster`.
- HTTP bucket metric đổi `le` representation.
- One-to-one matching mất nhãn `namespace` sau một aggregation.

**Một regression test có đủ nhãn output** tránh việc query hợp lệ nhưng gộp production và staging, dẫn đến SLO sai.

## 34. Syntax, semantics và hiệu năng là ba cổng độc lập

| Cổng | Công cụ | Chứng minh | Không chứng minh |
|---|---|---|---|
| Config syntax | `promtool check config` | Cấu hình hợp lệ theo binary | Query nghiệp vụ đúng |
| Rule syntax | `promtool check rules` | Expression/rule file parse hợp lệ | Metric thực có dữ liệu |
| Unit semantics | `promtool test rules` | Output đúng với synthetic fixtures | Scrape/TSDB/Alertmanager end-to-end |
| Integration | Canary exporter/server | Pipeline ingest/query thực | Hiệu năng peak trên toàn fleet |
| Performance | Baseline vs candidate | Tài nguyên/duration trên workload thử | Mọi tình huống production |
| Alert delivery | Sandbox Alertmanager | Đường notification đúng | Tất cả downstream integrations prod |

### 34.1. Một timestamp không đủ

Query `rate` có thể trùng ở T nhưng khác T+1m khi mẫu nằm sát biên; một alert có `for:5m` cần quan sát cả timeline pending→firing. Chọn nhiều mốc: trước biên, đúng biên, sau biên, lúc Counter reset và khi sample stale.

### 34.2. Test labels quan trọng như values

```text
Expected:
  {cluster="prod",namespace="shop",service="checkout"} 0.14

Regression:
  {service="checkout"} 0.14
```

Con số bằng nhau trong một fixture nhưng output mất `cluster,namespace` vẫn là regression: ở production có thể trộn namespaces/tenants và page sai team. So toàn bộ labelsets, không chỉ numeric value.

## 35. Lab A — kiểm Content-Type của exporter cũ

**Mục tiêu:** tái hiện và sửa scrape failure của endpoint thiếu `Content-Type`.

### 35.1. Chuẩn bị

Trong sandbox, dùng exporter lab trả valid Prometheus text payload nhưng cố ý bỏ HTTP `Content-Type`. Cấu hình canary v3:

```yaml
scrape_configs:
  - job_name: exporter-no-content-type
    scrape_interval: 15s
    static_configs:
      - targets:
          - legacy-exporter-lab:9100
```

### 35.2. Quan sát

```promql
up{job="exporter-no-content-type"}
```

Nếu canary v3 có `up=0` và logs báo Content-Type missing/unrecognized, kiểm response headers và protocol thực. Không bỏ qua 401/404/timeout, vốn có nguyên nhân khác.

### 35.3. Khắc phục

Ưu tiên sửa exporter trả đúng `Content-Type` của payload (ví dụ Prometheus text 0.0.4) rồi kiểm `up=1`. Nếu phải dùng `fallback_scrape_protocol`, khai báo protocol đúng như payload và có owner/time-to-remove.

### 35.4. Nghiệm thu

- Target canary scrape thành công.
- Metric names/labels/samples đúng và có data tại query time.
- Không còn scrape parser/Content-Type errors.
- Không vượt sample/body limits.
- Không mở workaround cho toàn bộ exporters khi chỉ một endpoint bị lỗi.

## 36. Lab B — nhãn `le` chuẩn hóa và cảnh báo latency

Giả sử query trước nâng cấp:

```promql
http_request_duration_seconds_bucket{le="1"}
```

Sau ingest v3, thực tế có thể là:

```promql
http_request_duration_seconds_bucket{le="1.0"}
```

### 36.1. Các bước kiểm

1. Dùng cùng exporter/traffic fixture ở old/new.
2. Query exact matchers và liệt kê các `le` values thực.
3. So kết quả `histogram_quantile` trên toàn bucket set.
4. Tìm alerting/recording/dashboard selector pin `le="1"`.
5. Cập nhật selector sang normalized representation; kiểm windows qua cutover.
6. Ghi lại series identity thay đổi và ảnh hưởng alert `for`.

### 36.2. Không dùng regex chữa nhanh

`le=~"1.*"` có thể match `10` hoặc `1.5`. Chỉ dùng exact matcher đúng value hoặc biểu thức histogram gộp đầy đủ theo `le`. Một dashboard hết No Data nhưng chọn sai bucket là nguy hiểm.

## 37. Lab C — native histogram feature flag no-op

**Mục tiêu:** chứng minh native samples được ingest thật, không chỉ thấy process start với flag cũ.

1. Exporter canary phát native histogram và (nếu có) classic buckets.
2. Ghi Prometheus version, flags, `scrape_native_histograms` và `scrape_protocols`.
3. Đo sample types thực, query native `histogram_quantile`.
4. Ở canary 3.9+, thử flag cũ mà chưa khai báo field **chỉ trong lab** để quan sát no-op.
5. Thêm `scrape_native_histograms: true`, kiểm ingest mới.
6. Kiểm remote_write receiver và global query có dữ liệu native không.

**Acceptance:** Native histogram đúng sample type/labels, query p95/p99 hợp lệ, không có warnings bất thường, backend đọc được và tài nguyên trong budget. Không dùng raw metric count đơn lẻ để suy sample type.

## 38. Lab D — so PromQL engines trên cùng fixtures

Hai vòng kiểm:

1. `promtool test rules` old/new trên **cùng synthetic input** để cô lập PromQL semantic diff.
2. Old/new Prometheus thật scrape exporter lab để kiểm ingest/protocol/relabeling, chấp nhận timestamp jitter có giải thích.

Test suite gồm:

```text
CASE 1: count_over_time ở biên trái.
CASE 2: rate trên Counter reset.
CASE 3: regex matcher với newline label.
CASE 4: histogram le="1" và le="1.0".
CASE 5: absent/stale khi target mất.
CASE 6: double_exponential_smoothing với flag enabled/disabled.
CASE 7: vector matching có environment/namespace.
```

### 38.1. Mẫu báo cáo diff

```text
QUERY_ID: q-boundary-5m
OLD_VERSION: 2.55.x
NEW_VERSION: 3.x.y
EVAL_TIME: t=300s from fixture start
OLD_OBSERVED: 6 samples (aligned boundary behavior)
NEW_OBSERVED: 5 samples
CLASSIFICATION: EXPECTED_BUT_NEEDS_RULE_REVIEW
ACTION: kiểm recording/alert rules dùng range ngắn
```

Không mặc định old value 6 cho mọi time alignment; đây là một test fixture được thiết kế để nằm đúng biên.


## 39. Lab E — diễn tập rollback trên bản sao TSDB

**Mục tiêu:** biết chắc binary rollback có đọc được **dữ liệu đã được phiên bản mới ghi** hay không, mà không thử phá dữ liệu production.

### 39.1. Quy trình

1. Chụp snapshot TSDB nhất quán từ staging/lab và lưu riêng khỏi persistent volume.
2. Ghi source binary version, feature flags và timestamp snapshot.
3. Khởi chạy target binary trên **bản sao** dữ liệu, không cho hai processes ghi cùng directory.
4. Cho target binary ingest một số samples/chunks/WAL trong lab.
5. Sao chép nhất quán dữ liệu đã được phiên bản mới ghi.
6. Khởi chạy binary rollback trên **bản sao mới**, không phải dữ liệu production.
7. Kiểm startup logs, sample history, storage integrity, query API và tình trạng WAL replay.

### 39.2. Ma trận kiểm thử

| Trường hợp | Kết luận |
|---|---|
| v2.55 snapshot → v3 target | Kiểm target đọc và khởi động |
| v3.0 TSDB → v2.55 | Chỉ đạt nếu features/format tương thích thực |
| v3.x TSDB → v2.54 | Không mặc định an toàn theo migration guide |
| v3.11 có `st-storage` → v3.10 | Có rủi ro WAL record `SamplesV2` không replay được |
| Restore pre-upgrade snapshot | Có thể cần chấp nhận RPO gap |

### 39.3. Tiêu chí đạt

- Binary rollback mở được đúng bản copy TSDB/WAL.
- Không có corruption/missing chunks ngoài kỳ vọng.
- Có bằng chứng query được samples ở các mốc trước/sau.
- RPO/RTO và khoảng mất dữ liệu được lượng hóa.
- Không cần xóa WAL/blocks theo cách chưa được phê duyệt.

**Không thực hiện destructive rollback production** để kiểm tính tương thích. Nếu binary cũ không đọc được dữ liệu mới, cần restore snapshot và quy trình phục hồi được duyệt.


## 40. Lab F — kiểm Remote Write protocol và OTLP translation

**Mục tiêu:** phân biệt “binary nâng version thành công” với “dữ liệu đi hết đường remote storage/OTLP”.

### 40.1. Remote Write

1. Dùng metric canary có labels định danh duy nhất và traffic synthetic.
2. Ghi sample count tại source, queue pending/failed/dropped và receiver count.
3. Thử Remote Write 1.0, kiểm query và metadata readback ở backend.
4. Nếu backend công bố hỗ trợ v2, đổi **chỉ canary sender** sang `io.prometheus.write.v2.Request`.
5. Kiểm response codes, accepted samples/metadata, queue lag, sample timestamps.
6. Thử native histogram nếu cả sender và receiver hỗ trợ; nếu không, giữ protocol cũ và ghi lý do.

### 40.2. OTLP

```text
Input: resource service.name=checkout, metric http.server.requests
Output: canonical metric name/labels theo translation policy
Checks: cumulative/delta temporality, units, resource attributes
```

Receiver không bật OTLP có thể trả HTTP 404; ingest thành công nhưng translation đổi metric name có thể khiến PromQL consumer cũ trả empty. Test cả HTTP ingress **và** query output.

### 40.3. Tránh double ingestion

Canary sender ghi cùng logical samples vào production tenant có thể gây duplicate/out-of-order nếu backend không có HA dedup. Dùng tenant/endpoint canary hoặc labels/metric names tách biệt; không đoán receiver sẽ tự chọn bản sao đúng.

## 41. Quy trình nâng cấp Kubernetes/Prometheus Operator

Một deployment StatefulSet có hai Prometheus replicas, persistent volumes và Operator/Helm cần tính đến cả CRD reconciliation.

### 41.1. Trước rollout

```bash
kubectl -n monitoring get statefulset
kubectl -n monitoring get pods -o wide
kubectl -n monitoring get pvc
```

Các lệnh này dùng để **kiểm kê** trong môi trường được cấp quyền. Chưa thay đổi cluster.

- Pin image tag/digest và architecture.
- Kiểm Operator/Helm/CRD compatibility với fields mới.
- Snapshot/rollback floor và persistent-volume capacity đã được xác minh.
- Pod readiness/liveness grace period cho WAL replay hợp lý.
- Resource requests/limits và storage I/O có headroom.
- Rule ConfigMaps/Secrets được mount đúng.
- HA update policy có thể nâng từng replica, không drain đồng thời.
- External labels và Alertmanager routing không đổi ngoài ý định.

### 41.2. Sau canary replica

```bash
kubectl -n monitoring get pods -o wide
kubectl -n monitoring logs prometheus-canary-0 --tail=100
```

Tên Pod là **giả định**, cần thay tên thật. Kiểm build info, config loaded, WAL replay, target inventory, rule health, alert delivery, remote queue và data freshness. `Pod Running`/`Ready` không chứng minh mọi recording rules đúng.

### 41.3. Không mount chung data directory

Không khởi động old/new Prometheus processes cùng ghi **một local TSDB data directory**. Đây không phải shared multi-writer database. Canary dùng PV riêng hoặc snapshot copy. HA replicas cũng cần lưu trữ local đúng thiết kế.

### 41.4. Giữ cấu hình GitOps nhất quán

Nếu Operator tự reconcile, thay đổi thủ công Pod/StatefulSet có thể bị ghi đè. Rollback phải dùng chart/CR/version control đúng source-of-truth; không trông chờ `kubectl edit` tồn tại sau reconcile.

## 42. Quy trình nâng cấp systemd hoặc container trực tiếp

Với systemd:

```bash
systemctl status prometheus
prometheus --version
prometheus --help
```

### 42.1. Preflight

1. Ghi current `ExecStart`, flags, environment và service user.
2. Kiểm file permissions của config, secrets, data directory.
3. Pin binary mới/cũ và checksum; không chỉ thay file không backup.
4. Chạy target-version `promtool check config` và `check rules`.
5. Snapshot TSDB, kiểm restore trên bản copy.
6. Thực hiện update ở canary/node không critical trước.

### 42.2. Post-restart

Kiểm `/-/ready`, build info, config reload status, TSDB replay logs và HTTP query API. Xem rule evaluation/missed/failed metrics, target inventory và Alertmanager connections.

### 42.3. Container quotas

Nếu dùng container, `GOMEMLIMIT/GOMAXPROCS` có thể chịu ảnh hưởng của CPU/memory limits. So baseline process RSS/GC, query latency, `prometheus_tsdb_head_series`, CPU throttling và OOM. Đừng “chữa” regression bằng tăng query concurrency trước khi có evidence.

## 43. Go/No-Go gates đã thống nhất trước change window

| Gate | Evidence | Kết luận |
|---|---|---|
| Startup | Candidate chạy, không unknown flags | No-Go nếu fail |
| Config/rules | `promtool check` và runtime health PASS | No-Go nếu fail |
| Scrape | Expected targets đủ, `up` và labels đúng | No-Go nếu mất targets critical |
| PromQL | Golden labels/values trong tolerance | No-Go nếu SLO sai |
| Alertmanager | Test alert sandbox qua API v2 | No-Go nếu notification path broken |
| Remote write | Queue pending/failed/dropped trong budget | No-Go nếu mất data |
| TSDB | Snapshot + rollback rehearsal | No-Go nếu chưa có recovery path |
| Resource | CPU/RSS/series trong envelope | Hold rollout nếu vượt |
| Histogram | Classic/native types và p95 đúng | No-Go nếu mất latency SLO |
| Security | Auth/TLS/admin endpoints không exposed sai | No-Go nếu security regression |

**Ngưỡng là quyết định tổ chức**, không phải default Prometheus. Có thể chấp nhận rate ngắn hạn hơi lệch do scrape jitter, nhưng **không chấp nhận mất nhãn tenant** hoặc không có Alertmanager integration.

### 43.1. Quy tắc dừng

Nếu gate critical fail, **dừng trước replica kế tiếp** và giữ ít nhất một evaluator/data path đang khỏe. Không override gate PromQL bằng lý do “Pod đã ready”.

### 43.2. Cửa sổ quan sát

Quan sát ít nhất nhiều lần scrape/evaluation, một khoảng tải đại diện và remote-write flush window. Alert có `for:10m` không thể được nghiệm thu bằng bài thử 2 phút.

## 44. Phân loại chênh lệch giữa old/new

| Loại | Ví dụ | Hướng xử lý |
|---|---|---|
| EXPECTED | `count_over_time` đổi ở aligned left boundary | Review consumers, chấp thuận nếu đúng |
| EXPECTED_WITH_MIGRATION | `le="1"` → `le="1.0"` | Sửa queries/alerts/tests |
| REGRESSION | Critical exporter `up=0` | Sửa header/protocol hoặc fallback |
| CONFIG_MISMATCH | Chỉ canary bật `scrape_native_histograms` | Đồng bộ đúng theo policy |
| INGESTION_DIFF | RW2 payload bị receiver từ chối | Rollback protobuf/upgrade receiver |
| UNKNOWN | SLO ratio lệch chưa giải thích | Hold rollout và điều tra |
| OUT_OF_SCOPE | Grafana đổi màu/legend nhưng values đúng | Xử lý riêng sau khi xác minh |

**Không gắn nhãn EXPECTED chỉ vì release notes nhắc một thay đổi tương tự.** Phải có bằng chứng trên actual test fixture/series và phê duyệt ảnh hưởng nghiệp vụ.


## 45. Runbook A — Prometheus không khởi động sau nâng cấp

**Triệu chứng:** process crash-loop, `/-/ready` không trả OK, logs báo unknown flag, unknown config field hoặc TSDB open error.

### 45.1. Ưu tiên kiểm

1. Binary version và architecture có đúng deployment manifest không?
2. Startup args có flags từ phiên bản cũ đã bị bỏ/đổi không?
3. ConfigMap/Secrets/mount paths có tồn tại ở canary không?
4. Target-version `promtool check config` có trả lỗi field không được hỗ trợ không?
5. Rule parser có feature-gated PromQL functions không?
6. User/permissions có đọc được config và ghi được PV không?
7. TSDB/WAL format có tương thích binary đích không?
8. Resource limits có khiến process OOM trong WAL replay không?

### 45.2. Command kiểm kê an toàn

```bash
prometheus --version
prometheus --help
promtool check config /etc/prometheus/prometheus.yml
promtool check rules /etc/prometheus/rules/recording.yml
```

Các file paths là ví dụ. Trong Kubernetes, lỗi có thể đến từ manifest render bởi Operator/Helm chứ không phải YAML trong Git; lấy **effective configuration** và env thực.

### 45.3. Khắc phục theo loại lỗi

| Error | Xử lý |
|---|---|
| Unknown CLI flag | Xem migration flags, sửa startup args |
| Unknown YAML field | Đối chiếu config version, tách config theo release |
| Unknown PromQL function | Rename và feature flag đúng target binary |
| Permission denied | Kiểm service UID, FS permissions, SELinux/AppArmor |
| WAL/chunk incompatible | Dùng rollback/restore plan, không xóa data tùy tiện |
| Memory/OOM at startup | Kiểm quotas/GOMEMLIMIT, replay duration và TSDB size |
| Port already in use | Kiểm duplicate process/Service config, không mount chung PV |

### 45.4. Đóng incident

Prometheus start/ready, TSDB replay thành công, config/rules được load, target inventory và golden queries đạt. **Không coi process running là kết quả đầy đủ** nếu rules vẫn evaluate lỗi.

## 46. Runbook B — sau upgrade hàng loạt `up=0`

**Triệu chứng:** exporter vẫn HTTP 200 khi curl nhưng Prometheus 3 scrape fail.

### 46.1. Cây chẩn đoán

```text
Target còn trong service discovery?
  ├── Không → relabeling/SD/port/label contract
  └── Có
      ├── HTTP 401/403 → auth/TLS/proxy
      ├── HTTP 404 → metrics_path / route_prefix
      ├── HTTP 200 + scrape failed →
      │      kiểm Content-Type, exposition payload/parser
      └── Timeout/size limit → scrape_timeout/body/sample limits
```

### 46.2. Kiểm header

```bash
curl --silent --show-error --include \
  'http://legacy-exporter-lab:9100/metrics'
```

Nếu thiếu/unrecognized Content-Type theo v3, **ưu tiên nâng/sửa exporter** trả header đúng. Dùng `fallback_scrape_protocol` theo đúng payload trong thời gian chuyển tiếp nếu target release hỗ trợ; không tắt validation rộng cho cả fleet.

### 46.3. Regex và address labels

Kiểm `relabel_configs` regex `.*` với newline, và default scrape port changes làm nhãn `instance` khác. Nếu `up` series cũ biến mất nhưng target mới `up=1`, đó có thể là **series identity change** thay vì outage.

### 46.4. Đóng incident

Tất cả expected targets xuất hiện trong active inventory, `up` lành, metrics thực ingest có labels đúng, không có scrape parser errors, rule outputs không stale. Cập nhật test exporter HTTP headers.

## 47. Runbook C — PromQL query đổi kết quả hoặc trả No Data

**Triệu chứng:** recording rule/API query ở bản mới khác kết quả bản cũ dù syntax hợp lệ.

### 47.1. Chạy cùng input và cùng time

- Query old/new ở cùng timestamp, cùng query và cùng selectors.
- Dùng fixture `promtool` nếu cần loại trừ scrape timing.
- So full labelsets, không chỉ sample values.
- Xem `warnings`/`infos` của API và rule health.

### 47.2. Kiểm breaking changes theo thứ tự

1. Range trái mở/right-closed khiến thiếu sample đúng boundary?
2. Cửa sổ quá ngắn nên `rate` chỉ còn một sample?
3. Regex dot match newline làm selector khác population?
4. Function `holt_winters` đã đổi tên/experimental gate?
5. `__name__` removal/experimental function thay labelsets?
6. `le`/`quantile` normalized làm exact matcher cũ không match?
7. UTF-8 naming/OTLP translation đổi tên metric/nhãn?
8. Missing/stale/No Data source hoặc mismatched vector labels?
9. Data type float/native hist changed?
10. Counter reset/HA replica duplication dẫn đến numerical bias?

### 47.3. Ví dụ lỗi range

```promql
count_over_time(demo_requests_total[5m])
```

Nếu synthetic aligned samples từng cho 6 ở v2 và nay cho 5 ở v3, đây là behavior boundary đã documented. Nếu downstream query `rate((...)[1m:1m])` nay empty, kiểm sample count và tăng cửa sổ **theo cadence nghiệp vụ**; không tăng tất cả range một cách máy móc.

### 47.4. Lỗi function gated

Nếu rule dùng `double_exponential_smoothing` nhưng server chưa bật `promql-experimental-functions` theo release đích, sửa flag có phê duyệt/rollback hoặc dùng thuật toán ổn định khác. Không chỉ bật cờ cho một panel mà quên test toàn bộ dependent rules.

### 47.5. Điều kiện đóng incident

Kết quả old/new đã được phân loại expected/regression; golden queries trên synthetic data có thể giải thích; rules/alerts có output đúng labels, values và detection latency; API không còn errors chưa giải quyết.

## 48. Runbook D — latency histogram hoặc tên metric sai sau upgrade

**Triệu chứng:** dashboard p95 No Data, `le="1"` không match, native histogram biến mất hoặc query có warnings.

### 48.1. Trình tự

1. Kiểm exporter output format và sample type.
2. Liệt kê actual `le`/`quantile` values trên Prometheus bản đích.
3. Sửa exact matchers theo representation normalized.
4. Với classic, bảo toàn `le` khi `sum by(...)` trước `histogram_quantile`.
5. Với native, xác nhận `scrape_native_histograms`, scrape protocols và remote-write settings.
6. Nếu mixed samples, xem annotations/warnings và schema compatibility.
7. Kiểm UTF-8 names/label translation, đặc biệt với OTLP.
8. So latency values, units và synthetic percentile baseline.

### 48.2. Không dùng trung bình p95 Pods

```promql
histogram_quantile(
  0.95,
  sum by (cluster, service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Đây là công thức classic; `avg` các giá trị p95 của nhiều Pods không thể thay cho p95 của phân phối gộp. Nếu metrics là native, dùng đúng histogram sample, không thêm `le` tùy tiện.

### 48.3. Điều kiện đóng incident

P95/p99 outputs có sample types đúng, không mất buckets hoặc labels, số liệu trong tolerance thống nhất, remote backend có thể query, alerts latency vẫn firing đúng theo test cases.

## 49. Runbook E — Remote Write/OTLP bị lỗi hoặc chậm

**Triệu chứng:** local query có data nhưng global backend không có, sender queue tăng, hoặc OTLP ingestion đổi tên metric.

### 49.1. Chẩn đoán

1. Xác định protocol RW1 hay RW2, protobuf message và receiver capabilities.
2. Kiểm HTTP response codes, accepted/rejected sample metrics theo backend.
3. So sender `samples_pending`, failures/dropped, highest sent timestamp.
4. Kiểm credentials, TLS, tenant headers và URL path.
5. Kiểm out-of-order/duplicate series do HA external labels.
6. Với native histograms, kiểm sample type và receiver support.
7. Với OTLP, kiểm translation strategy, cumulative/delta temporality và resource label promotion.
8. Query local và remote tại cùng timestamp sau khi account for ingestion lag.

### 49.2. Khắc phục

- Receiver không hỗ trợ RW2 → rollback `protobuf_message` trên canary hoặc upgrade receiver.
- Translation đổi tên metric → cập nhật canonical mapping và consumers, tránh double count.
- Remote backlog → điều tra retryable vs permanent failures, capacity và WAL; không chỉ tăng shards.
- HA duplicate ingestion → sửa dedup/replica labels, không `sum without(replica)`.
- Temporality mismatch → sửa OTLP conversion/feature policy, test counter resets.

### 49.3. Đóng incident

Queue/backlog hồi phục trong budget, receiver ingest đúng sample count, dữ liệu local/remote có timestamp và labels phù hợp, recording/alerts đọc đúng datasource, không có dropped samples chưa giải thích.


## 50. Runbook F — không thể downgrade vì TSDB hoặc WAL

**Triệu chứng:** rollback binary cũ không start được khi mount dữ liệu đã được binary mới ghi; logs báo record/chunk format không tương thích.

### 50.1. Dừng thao tác làm mất dữ liệu

- **Không xóa thư mục WAL, chunks hoặc blocks** chỉ để process chạy.
- Không mở data directory cùng lúc bằng old/new processes.
- Không ghi dữ liệu bằng binary thử nghiệm khi chưa có bản copy an toàn.
- Không thay `storage.tsdb.path` về một directory trống rồi báo “đã rollback thành công” nếu còn yêu cầu retention lịch sử.

### 50.2. Điều tra

1. Ghi old/new/rollback binary versions và enabled storage features.
2. Kiểm release notes/migration guides của **cả** đường forward và downgrade.
3. Xác định data format đang có trên disk từ logs/diagnostics.
4. Nếu từng bật `st-storage` hoặc chunk encoding experimental, kiểm version-read floor cụ thể.
5. Kiểm snapshot pre-upgrade còn nguyên vẹn và restore rehearsal PASS.
6. Lựa chọn: nâng rollback binary tới version tương thích, restore pre-upgrade snapshot, hoặc dùng fresh TSDB khi có phê duyệt mất history.
7. So gap time, alert `for` state và recording outputs sau recovery.

### 50.3. Không lầm sự cố TSDB với lỗi query

Nếu Prometheus khởi động và query historical data được nhưng một metric mới absent, có thể do source/labels/query migration. **Không restore TSDB** khi lỗi thực sự là `le` normalized hoặc Content-Type scrape; restore sai có thể làm mất dữ liệu đã thu sau snapshot.

### 50.4. Điều kiện đóng

Rollback target được xác minh đọc TSDB/WAL, data integrity test PASS, history và RPO/RTO được ghi nhận, rule engine/targets/Alertmanager hoạt động lại, có corrective action để ngăn upgrade vào feature storage không có đường downgrade.

## 51. Runbook G — alert không gửi hoặc bị nhân đôi sau rolling upgrade

**Triệu chứng:** một replica có alert firing nhưng người trực không nhận; hai replicas gửi hai notifications; hoặc alerts mất nhãn routing sau upgrade.

### 51.1. Kiểm từng tầng

1. Mỗi Prometheus replica có expected rule groups và API `/api/v1/alerts` không?
2. Rule health có ERR hoặc missed iterations trong cửa sổ upgrade không?
3. Query expression cũ/mới có bị range boundary, `le` hoặc UTF-8 label đổi không?
4. Alertmanager targets có kết nối qua **API v2** không?
5. Alerting `external_labels` và `alert_relabel_configs` có tạo cùng logical alert identity giữa HA replicas không?
6. Alertmanager có silences/inhibition/grouping/receiver routes làm delay hoặc suppress không?
7. Backend notification có trả 429/500/auth errors không?
8. Service labels/team ownership có còn đúng không?

### 51.2. Hai kiểu duplicate cần phân biệt

- **Duplicate evaluation**: hai Prometheus HA replicas cùng đánh giá một rule. Đây là chủ đích HA; Alertmanager dedup phù hợp nếu identities trùng logic.
- **Duplicate alert identity**: labels khác do `replica`, env expansion hoặc rule labels đổi, Alertmanager coi là hai alerts khác nhau; có thể page lặp.

### 51.3. Thử notification an toàn

Trong canary, dùng một sandbox Alertmanager/webhook, không page receiver production. Cho alert test chuyển `pending→firing→resolved` và ghi detection/notification latency. Không gọi alert `firing` trên Prometheus là bằng chứng PagerDuty đã nhận.

### 51.4. Điều kiện đóng

Golden alert scenarios khớp old/new semantics đã chấp thuận, không có duplicate paging, Alertmanager API v2 reachable và receiver nhận đủ events. Ghi rõ labels/route policy được áp dụng trên mỗi replica.

## 52. Những ngộ nhận phổ biến trong nâng cấp Prometheus

| Ngộ nhận | Hiểu đúng |
|---|---|
| “Thay image và Pod Ready nghĩa nâng cấp xong.” | Còn phải kiểm ingest, PromQL, rules, TSDB, remote và alert delivery |
| “Major upgrade chỉ thay tính năng, không thay PromQL semantics.” | Range boundary, regex và functions có thể đổi |
| “`count_over_time` phải trả số samples y hệt v2.” | Biên trái mở của v3 có thể thay kết quả |
| “Một range 1m với subquery step 1m luôn có hai điểm.” | V3 có thể chỉ còn một điểm khi aligned |
| “Regex `.*` luôn giống trước.” | Dot có thể match newline sau migration |
| “`holt_winters` chỉ cần sửa spelling.” | Function mới có thể yêu cầu experimental flag |
| “Experimental flag là lời hứa API ổn định.” | Function/semantics có thể đổi hoặc bị xóa |
| “Bật UTF-8 làm mọi metric tự động đổi tên.” | Còn phụ thuộc producer, negotiation, translation |
| “Tên UTF-8 ingest được thì PromQL unquoted cũng parse.” | Query parser/feature flag có contract riêng |
| “Tên metric có dấu chấm phải đổi sang underscore.” | Có cú pháp quoted selector/`__name__` khi engine hỗ trợ |
| “HTTP 200 từ exporter chứng minh scrape thành công.” | V3 kiểm Content-Type nghiêm ngặt hơn |
| “`fallback_scrape_protocol` chữa mọi lỗi exporter.” | Chỉ fallback đúng protocol payload; không chữa auth/malformed |
| “`le="1"` luôn khớp bucket một giây.” | V3 normalized label có thể là `le="1.0"` |
| “`le=~"1.*"` là sửa đổi vô hại.” | Có thể match nhiều buckets không mong muốn |
| “Native histogram flag cũ tồn tại nghĩa ingest native vẫn bật.” | Từ 3.9 flag no-op; phải kiểm `scrape_native_histograms` |
| “Native histogram luôn giống classic p95 từng bit.” | Bucket schemes/estimation khác |
| “RW2 là RW1 với cái tên mới.” | Protobuf message và metadata semantics khác |
| “Đổi sender lên RW2 thì receiver cũ tự hiểu.” | Phải test receiver capabilities |
| “`up=1` local nghĩa remote backend có data.” | Remote queue/receiver độc lập, có thể bị lag/drop |
| “OTLP ingestion thành công nghĩa metric names không đổi.” | Translation/resource promotion có thể đổi |
| “`rate` trên Delta OTLP luôn đúng.” | Counter rate mặc định dựa trên cumulative semantics |
| “Giữ flags cũ không cảnh báo thì behavior vẫn bật.” | Flag có thể deprecated/no-op/được tích hợp |
| “Startup flags có thể reload như YAML.” | Nhiều flags chỉ đọc lúc process start |
| “PromQL flag không ảnh hưởng labels.” | Feature name removal có thể đổi output/collision |
| “Prometheus v3 TSDB có thể mở với bất kỳ v2.” | Migration guide nêu floor v2.55 cho v3.0 TSDB |
| “v2.55 floor áp cho mọi storage feature về sau.” | WAL/chunk experimental có floor mới hơn |
| “Snapshot cùng một PV là backup.” | Cần copy/restore test độc lập |
| “Xóa WAL giúp downgrade luôn an toàn.” | Có thể mất data, phá recovery contract |
| “Có HA nên nâng cả A/B cùng lúc cũng ổn.” | Có thể mất cả alert evaluation/ingest khi config lỗi |
| “Hai Prometheus query cùng mục tiêu phải có raw points bằng nhau.” | Scrape schedule/jitter khác; dùng fixtures và tolerances |
| “`sum without(replica)` là HA dedup.” | Nó cộng duplicate series, có thể double count |
| “Golden query chỉ cần so số value.” | Nhãn/No Data/scope cũng là correctness |
| “`promtool check rules` chứng minh Alertmanager delivery.” | Không, cần integration sandbox |
| “Chênh lệch documented nghĩa có thể Go.” | Cần business acceptance và cập nhật consumers |
| “Rollback là đổi image tag cũ.” | TSDB/WAL/config/feature compatibility có thể ngăn |
| “Query API HTTP 200 có nghĩa đủ series.” | Có thể `result:[]` hoặc labels sai |
| “No Data nên đổi thành 0 để dashboard xanh.” | Có thể che mất data sau upgrade |
| “Log parser cũ tự hiểu slog.” | Log format/field names có thể đổi |
| “Tăng concurrency chữa mọi performance regression.” | Có thể tăng CPU/memory/TSDB contention |
| “Không phải data loss nếu receiver HTTP 200.” | Cần accepted samples/readback và backlog evidence |


## 53. Câu hỏi tự kiểm tra và đáp án ngắn

1. **Nâng cấp Prometheus có chỉ là thay image không?** Không; phải đối chiếu config, queries, rules, storage, exporters và integrations.
2. **Nguồn nào ưu tiên khi xác định breaking changes?** Migration guide và release notes **đúng target tag**, rồi tests.
3. **Tại sao ghi source và target versions cụ thể?** Để tái lập behavior, kiểm compatibility và rollback.
4. **Một query parse thành công đã đủ nghiệm thu chưa?** Chưa; semantics, labels và giá trị có thể sai.
5. **Prometheus v3 range selector có biên thế nào?** Trái mở, phải đóng.
6. **Nếu samples t=0..5m cách 1m, `count_over_time(x[5m])` tại 5m ở v3 có mấy mẫu?** Năm.
7. **Vì sao `rate` trên subquery `[1m:1m]` có thể empty ở v3?** Có thể chỉ còn một sample.
8. **Có cần đổi mọi cửa sổ `[1m]` thành `[2m]`?** Không; phải theo cadence và nghiệp vụ.
9. **Regex dot trong PromQL v3 khác gì?** Có thể match newline.
10. **Regex thay đổi ảnh hưởng relabeling không?** Có thể, phải kiểm keep/drop.
11. **`holt_winters` trong migration v3 được thay bằng gì?** `double_exponential_smoothing`.
12. **Function đó có cần feature gate ở release đề cập không?** Có, `promql-experimental-functions`.
13. **Có thể coi experimental functions là stable API?** Không.
14. **UTF-8 được v3 hỗ trợ cho những gì?** Metric và label names, tùy producer/consumer.
15. **Tên metric có dấu chấm query thế nào?** Dạng quoted selector như `{"http.server.requests"}`.
16. **Có flag riêng cho unquoted UTF-8 names không?** Có ở release hỗ trợ, phải đối chiếu flag.
17. **`metric_name_validation_scheme: legacy` làm gì?** Giữ schema validation tên kiểu legacy.
18. **Validation scheme có tự translate tên không?** Không.
19. **`escaping=allow-utf-8` liên quan tầng nào?** Scrape content negotiation với exporter.
20. **Nâng v3 có khiến mọi exporters tự đổi tên metrics không?** Không.
21. **Vì sao exporter HTTP 200 nhưng `up=0` sau v3?** Có thể Content-Type thiếu/không recognized.
22. **Cách sửa ưu tiên khi thiếu Content-Type?** Sửa/nâng exporter trả header và payload đúng protocol.
23. **`fallback_scrape_protocol` nên dùng thế nào?** Chỉ đặt đúng protocol thật, tạm thời và có owner.
24. **V3 normalize nhãn histogram nào?** `le` (và `quantile` của Summary).
25. **`le="1"` và `le="1.0"` có thể là hai series identities khác nhau?** Có.
26. **Tại sao tránh `le=~"1.*"`?** Có thể chọn nhầm buckets khác.
27. **Alertmanager API nào được Prometheus 3 hỗ trợ?** v2.
28. **Sửa `api_version` trong YAML là đủ chưa?** Chưa, receiver binary/network/routing cần test.
29. **`--enable-feature=native-histograms` từ v3.9 có còn bật scrape native không?** Không; flag no-op.
30. **Cấu hình rõ để scrape native từ bản hỗ trợ?** `scrape_native_histograms: true`.
31. **Classic histogram p95 cần giữ nhãn nào khi aggregate?** `le`.
32. **Native histogram query luôn tương đương classic p95?** Không, schema/precision khác.
33. **Remote Write 1.0 và 2.0 dùng cùng protobuf message?** Không.
34. **RW2 message tên gì?** `io.prometheus.write.v2.Request`.
35. **Đổi sender sang RW2 mà receiver chỉ hiểu RW1 thì sao?** Có thể reject/mất data.
36. **Để kiểm remote write success cần gì ngoài HTTP status?** Accepted samples, queue lag, readback.
37. **OTLP delta và cumulative dùng cùng `rate` semantics?** Không; cần temporality policy.
38. **`st-storage` có thể ảnh hưởng rollback thế nào?** Tạo WAL/chunk encoding cần version reader mới.
39. **Prometheus v3.0 TSDB downgrade floor được guide nêu là gì?** v2.55 trở lên.
40. **Floor v2.55 có bảo đảm mọi v3.x experimental WAL đọc được không?** Không.
41. **Vì sao snapshot trên cùng PV chưa đủ?** Chưa độc lập và chưa kiểm restore.
42. **Rollback có chỉ là đổi binary tag?** Không, data/config/WAL compatibility phải phù hợp.
43. **Được chạy hai Prometheus writers trên một TSDB directory không?** Không.
44. **Vì sao HA rolling từng replica?** Giữ evaluator cũ khi canary có regression.
45. **So raw samples old/new phải bitwise giống nhau không?** Không, scrape timing khác; dùng fixtures/tolerance.
46. **Golden query comparator phải so gì?** Presence, labelsets, values, types, warnings và timestamps.
47. **`promtool check rules` kiểm business SLO đúng không?** Không; cần unit fixtures và integration.
48. **`promtool test rules` kiểm Alertmanager delivery không?** Không.
49. **Nếu Pod Ready nhưng critical rule query mất labels, có Go được không?** Không nếu gate yêu cầu nhãn.
50. **Ba điều cần trước khi đánh dấu upgrade thành công?** Semantic parity/chấp thuận thay đổi, data/alert pipeline khỏe và rollback/recovery đã xác minh.

### 53.1. Tự đánh giá theo tình huống

Cho deployment 2.55→3.9, có ba tín hiệu:

```text
A. up{job="legacy-exporter"} chuyển 1→0; curl HTTP 200 nhưng thiếu Content-Type.
B. http_latency_bucket{le="1"} trả empty; {le="1.0"} có dữ liệu.
C. --enable-feature=native-histograms vẫn trong args nhưng remote query mất native data.
```

**Đáp án:**

- A: sửa exporter Content-Type hoặc áp fallback đúng exposition tạm thời; không tăng timeout trước khi đọc scrape error.
- B: chuẩn hóa selectors/tests cho `le`, kiểm bucket series identity qua cutover.
- C: từ 3.9 flag đã no-op; kiểm `scrape_native_histograms`, remote_write config và receiver support, không suy từ startup success.

Trong cả ba trường hợp, **syntax và readiness có thể hoàn toàn hợp lệ** nhưng dữ liệu SLO/alert đã bị tác động.


## 54. Checklist nghiệm thu production trước khi kết thúc change

| Hạng mục | Điều kiện PASS |
|---|---|
| Change ticket | Source/target exact tags, change owner và approval có đầy đủ |
| Release notes | Đã đọc các breaking/deprecated/experimental changes qua mọi version trung gian |
| Migration guide | Đã khoanh riêng PromQL, Content-Type, UTF-8, TSDB và flags |
| Image/binary | Pin tag hoặc digest, checksum, architecture |
| Runtime flags | Old/new inventory và unknown/deprecated/no-op được giải thích |
| Startup env | `external_labels` expansion, CPU/memory env được kiểm |
| Mode | Server/Agent và remote receiver flags đúng binary |
| Security | Auth/TLS/receiver/admin API không mở công khai ngoài ý định |
| YAML config | Target-version `promtool check config` PASS |
| Rule files | `promtool check rules` PASS |
| Golden rules | `promtool test rules` PASS trên engine/flags phù hợp |
| Rule inventory | Đủ groups/files và không có health errors |
| Target inventory | Expected jobs/instances còn đầy đủ |
| Scrape header | Exporters có Content-Type đúng protocol |
| Scrape fallback | Chỉ dùng cho endpoints legacy, có hạn bỏ workaround |
| Relabeling | Regex newline/ports và target labels đúng scope |
| Regex PromQL | Selectors không mở rộng/nén population ngoài ý định |
| Range boundary | Fixtures biên trái, subqueries/rate đã kiểm |
| Experimental funcs | `double_exponential_smoothing` và functions khác có gate đúng |
| Metric names | UTF-8/legacy/OTLP translation thống nhất |
| Output labels | `environment,cluster,namespace,service,tenant` đúng contract |
| `le/quantile` | Normalized values và queries/tests được cập nhật |
| Histogram | Classic/native sample types, bucket schemas và units đúng |
| Native scrape | `scrape_native_histograms` theo target release |
| Remote hist | Sender/receiver native histogram support có readback |
| Remote Write | RW1/RW2 protocol message phù hợp receiver |
| Remote queue | Pending/failed/dropped trong budget, sample freshness đảm bảo |
| OTLP | Receiver flags, temporality, resource promotion đúng |
| TSDB | Đã ghi rõ WAL/chunk format và version-read floor |
| Snapshot | Bản snapshot nhất quán ở nơi độc lập |
| Restore rehearsal | Mở dữ liệu bằng rollback target đã thử trong staging |
| HA rollout | Nâng từng replica, không mất toàn bộ evaluator |
| Alertmanager | API v2, endpoints, auth/TLS, routes đúng |
| Alert delivery | Canary alert test firing→resolved nhận ở sandbox |
| HA dedup | Không duplicate alerts hoặc remote-write samples |
| Recording output | Values, labels, timestamps trong SLA |
| No Data policy | Không ép absent thành zero một cách tùy tiện |
| Grafana | Dashboard queries/legend/units không che regression |
| Query API | Old/new so cùng timestamps, labels và warnings |
| Query budget | CPU/RSS/Head series/evaluation duration trong envelope |
| Log pipeline | Parser mới đọc format slog đúng |
| Rollout gate | Go/No-Go áp dụng cho từng giai đoạn |
| Rollback gate | Có tín hiệu/owner quyết định rollback ngay |
| RPO/RTO | Có thời hạn chấp nhận mất data và phục hồi |
| Evidence | Query IDs, test result, release notes links, change timestamps lưu đầy đủ |
| Post-change | Theo dõi ít nhất nhiều evaluation windows và một load period đại diện |

### 54.1. Mẫu biên bản kiểm chứng

```text
CHANGE_ID: PROM-UPGRADE-EXAMPLE
SERVICE: OBSERVABILITY_METRICS_PROMETHEUS
OWNER: Observability/SRE

VERSIONS
  Source: 2.55.x
  Target: 3.x.y
  Rollback tested: <tag thực đã thử>
  Promtool used: <tag thực>
  Feature flags old/new: <diff>

CRITICAL GATES
  Binary/startup: PASS / FAIL / NOT_RUN
  Config and rules: PASS / FAIL / NOT_RUN
  Scrape coverage: PASS / FAIL / NOT_RUN
  PromQL golden queries: PASS / FAIL / NOT_RUN
  Labels/UTF-8: PASS / FAIL / NOT_RUN
  Histogram le/native: PASS / FAIL / NOT_RUN
  Alertmanager API v2: PASS / FAIL / NOT_RUN
  Remote Write/OTLP: PASS / FAIL / NOT_APPLICABLE
  TSDB snapshot restore: PASS / FAIL / NOT_RUN
  Rollback data compatibility: PASS / FAIL / NOT_RUN
  HA/alert dedup: PASS / FAIL / NOT_APPLICABLE
  Resources/cardinality: PASS / FAIL / NOT_RUN
  Grafana/integrations: PASS / FAIL / NOT_RUN

RESULT
  Overall: GO / HOLD / ROLLBACK / INCOMPLETE
  Expected differences: <có bằng chứng và approval>
  Unexpected differences: <query, labels, timestamp, logs>
  RPO/RTO: <đã xác nhận>
  Follow-ups: <owner và deadline>
  Evidence links: <vị trí nội bộ đã redacted>
```

**Không đánh dấu PASS cho những bài test chưa chạy.** Bài học này cung cấp quy trình và các mẫu cấu hình/truy vấn; việc viết Markdown **không đồng nghĩa đã nâng cấp Prometheus hoặc thực thi các lệnh trên hệ thật**.

### 54.2. Quy tắc thông báo thay đổi

Một thông báo hoàn thành change phải nêu rõ:

1. Version cũ/mới, phạm vi cluster/replicas được nâng.
2. Các điểm khác biệt được chấp thuận như range boundary, names, labels.
3. Tình trạng targets, rule/alert health, remote queue, TSDB backup.
4. Golden queries và thời điểm đo; lỗi đã biết, workarounds có owner.
5. Rollback version khả thi và dữ liệu nào có thể mất nếu cần restore.

Không chỉ gửi “nâng version thành công” khi các dashboard chủ chốt còn No Data hoặc Alertmanager v2 chưa xác minh.

## 55. Tài liệu tham khảo chính thức

Các liên kết sau là nguồn ưu tiên khi lập change plan. **Chọn tài liệu theo đúng version/tag triển khai**, vì `latest` có thể phản ánh các flags và defaults được thay ở release mới hơn.

- [Prometheus — 3.0 migration guide](https://prometheus.io/docs/prometheus/latest/migration/): thay đổi từ 2.x lên 3.x về flags, PromQL range boundary/regex/functions, scrape Content-Type, `le/quantile`, UTF-8 và TSDB downgrade floor.
- [Prometheus — Versioned v3.10 migration guide](https://prometheus.io/docs/prometheus/3.10/migration/): ví dụ kiểm tài liệu theo tag thay vì suy mọi release có cùng defaults.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): các feature experimental/stable/no-op, `promql-experimental-functions`, start timestamps, UTF-8 names, OTLP temporality, delayed name removal.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_native_histograms`, `fallback_scrape_protocol`, `metric_name_validation_scheme`, `remote_write.protobuf_message`, `otlp.translation_strategy`.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): startup flags, storage, API, lifecycle và receiver options.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config`, `check rules`, `test rules` và `check service-discovery`.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): synthetic input series, `promql_expr_test`, `alert_rule_test` và `fuzzy_compare`.
- [Prometheus — PromQL basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range selectors, staleness, lookback và subqueries.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `count_over_time`, histogram functions và experimental functions.
- [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): label matching, `on/ignoring`, aggregations và output labelset semantics.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `query_range`, buildinfo, config/flags, rules và warnings.
- [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/): feature history (3.8 stable/3.9 flag no-op), scrape/remote settings và schema constraints.
- [Prometheus — UTF-8 guidance](https://prometheus.io/docs/guides/utf8/): exposition negotiation, escaping, validation và quoted metric syntax.
- [Prometheus — OpenTelemetry guide](https://prometheus.io/docs/guides/opentelemetry/): OTLP receiver, resource attribute translation và metric naming/temporality.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB/WAL/blocks và remote storage interfaces.
- [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/remote_write_spec_2_0/): message format, metadata/start timestamps, receiver interoperability và response semantics.
- [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/): alert routing, grouping, dedup và integration.
- [Prometheus — Security](https://prometheus.io/docs/operating/security/): bảo vệ management/admin APIs, endpoints và môi trường vận hành.

**Ghi nhớ:** một lần nâng cấp Prometheus chỉ được coi là hoàn tất khi đã chứng minh được **(1) dữ liệu vẫn được scrape/ingest đúng format và nhãn; (2) PromQL và rules cho kết quả đúng trên các case biên, Counter resets và histogram; (3) flags/features/config thực sự có hiệu lực ở binary đích; (4) alert/remote/Grafana consumers hoạt động; (5) TSDB/WAL có rollback path đã thử**. Những thay đổi như range selector biên trái mở, regex match newline, chuẩn hóa `le`, Content-Type bắt buộc, native histogram flag no-op và WAL format là ví dụ cho thấy một phiên bản “ready” vẫn có thể làm **ngữ nghĩa metrics lệch hoặc dữ liệu biến mất**. Dùng release notes chính xác, fixture có thể tính tay, canary từng replica, Go/No-Go gates và bản snapshot phục hồi được để tránh biến công việc nâng cấp thành outage quan sát.
