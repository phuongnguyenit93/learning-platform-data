# Theo dõi kết quả nạp cấu hình và phiên bản đang chạy

## 1. Vấn đề vận hành: đã sửa tệp không đồng nghĩa Prometheus đã áp dụng

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, chúng ta vận hành Prometheus từ scrape, service discovery, relabeling, thiết kế nhãn và PromQL đến recording/alerting rules, TSDB, Grafana, HA và cardinality. Một phần thường bị bỏ qua là giám sát **chính Prometheus**: bản cấu hình nào đã được nạp thành công, lần nạp gần nhất khi nào, bản binary nào thực sự đang chạy và các replicas có nhất quán hay không?

Giả sử đội vận hành chỉnh `prometheus.yml` để bổ sung job `payments`. Tệp YAML trên máy hoặc trong Git đã thay đổi, nhưng dashboard vẫn không thấy metrics. Có nhiều khả năng:

- Tệp mới **chưa được mount** vào container đang chạy.
- Tệp mới đã mount nhưng **chưa được reload**.
- Reload **thất bại**, process tiếp tục sử dụng cấu hình trước đó.
- Reload thành công nhưng target bị **drop bởi relabeling**, không discover hoặc scrape thất bại.
- Prometheus được nâng image trong manifest nhưng **pod cũ chưa được thay thế**.
- Hai Prometheus HA replicas đang chạy **khác phiên bản hoặc khác cấu hình**.
- Query/Grafana đang trỏ sang **một Prometheus khác**, không phải instance vừa sửa.

Chỉ kiểm tra `docker compose ps`, Kubernetes Pod `Running` hoặc HTTP `/-/ready` không phân biệt được các trường hợp trên. Cần kết hợp **trạng thái nạp cấu hình, thời điểm nạp thành công, cấu hình active, build information, flags và kiểm tra tác động lên targets/rules**.

### Mục tiêu học tập

Sau bài này bạn có thể:

1. Đọc `prometheus_config_last_reload_successful` và `prometheus_config_last_reload_success_timestamp_seconds` đúng ngữ nghĩa.
2. Biết `prometheus_build_info` trả phiên bản/revision đang được process expose, không phải phiên bản đang mong muốn trong Git.
3. Phân biệt `promtool check config` trước triển khai, reload ở runtime và health/readiness.
4. Sử dụng `/api/v1/status/config`, `/api/v1/status/runtimeinfo`, `/api/v1/status/buildinfo` và `/api/v1/status/flags`.
5. Xác định reload thành công nhưng target/rule chưa hoạt động đúng và phát hiện config drift.
6. Thiết kế recording/alerting rules và dashboard giám sát config/release theo từng instance.
7. Thử một thay đổi hợp lệ và một lần reload lỗi trong lab Docker Compose cô lập.
8. Xử lý version mismatch, lỗi config mount, GitOps rollout, ConfigMap reload, SIGHUP và endpoint lifecycle.
9. Xây quy trình triage, rollback, audit và release verification an toàn.
10. Luyện tập với các tình huống vận hành có đáp án, checklist production và nguồn chính thức.

**Phạm vi:** tập trung vào **kết quả nạp cấu hình và phiên bản Prometheus đang chạy**. Các metric nội bộ về TSDB/query/SD khác chỉ được đề cập khi giúp xác minh tác động của config mới, không biến bài thành tài liệu giám sát mọi thành phần.

## 2. Bốn trạng thái khác nhau cần theo dõi

| Trạng thái | Câu hỏi | Nguồn bằng chứng phù hợp |
| --- | --- | --- |
| **Desired** | Git/Helm/ConfigMap muốn cấu hình và image nào? | Manifest, Git commit, release controller |
| **On-disk** | Trong container, `--config.file` trỏ tới nội dung tệp nào? | Mount/volume/file kiểm tra ở đúng container |
| **Active** | Process đã **nạp và áp dụng** cấu hình nào? | `status/config`, reload metrics, runtime info |
| **Observed behavior** | Job/target/rule mới có hoạt động như dự kiến không? | `/targets`, `/rules`, `up`, rule metrics và sample queries |
| **Running binary** | Process thực tế là phiên bản/revision gì? | `prometheus_build_info`, `status/buildinfo`, runtime image digest |

Không gộp những nguồn bằng chứng đó thành một dấu “deployment thành công”. Một Git commit mới **không** chứng minh reload đã thành công; một reload thành công **không** chứng minh target mới scrape được; một image tag trong manifest **không** chứng minh process mới đã khởi động.

### Sơ đồ đường thay đổi

```mermaid
flowchart LR
  G["Git/Helm desired config"] --> V["Preflight: promtool"]
  V --> F["File/ConfigMap được mount"]
  F --> R["Reload: SIGHUP hoặc POST /-/reload"]
  R --> M{"Reload thành công?"}
  M -->|"Có"| A["Active config mới"]
  M -->|"Không"| OLD["Config cũ tiếp tục dùng"]
  A --> T["Targets / Rules / Series"]
  OLD --> AL["Alert và điều tra"]
  B["Image deployment"] --> P["Process binary"]
  P --> BI["Build info / version"]
```

**Hai luồng riêng:** đổi YAML/rule files thường có thể reload; **đổi binary flags bất biến hoặc Prometheus version** đòi restart/rollout process đúng cách. Reload không biến image cũ thành phiên bản mới.

## 3. Metrics trọng tâm của việc nạp cấu hình

Prometheus tự công bố metrics ở `/metrics`. Nếu Prometheus scrape chính nó, các series tương ứng sẽ vào local TSDB.

```text
# HELP prometheus_config_last_reload_successful Whether the last configuration reload attempt was successful.
# TYPE prometheus_config_last_reload_successful gauge
prometheus_config_last_reload_successful 1

# HELP prometheus_config_last_reload_success_timestamp_seconds Timestamp of the last successful configuration reload.
# TYPE prometheus_config_last_reload_success_timestamp_seconds gauge
prometheus_config_last_reload_success_timestamp_seconds 1765000000
```

Các số là **minh họa**, không phải thời điểm thực của lab.

| Metric | Ý nghĩa | Giá trị/điểm cần nhớ |
| --- | --- | --- |
| `prometheus_config_last_reload_successful` | Lần **thử nạp cấu hình gần nhất** thành công hay không | Gauge `1` thành công, `0` thất bại |
| `prometheus_config_last_reload_success_timestamp_seconds` | Mốc Unix seconds của **lần nạp thành công gần nhất** | Không nhất thiết thay đổi sau một lần reload lỗi |
| `prometheus_build_info` | Thông tin build của Prometheus binary đang chạy | Gauge `1` với labels như `version`, `revision`, `branch` và thông tin Go/platform theo version |
| `process_start_time_seconds` | Thời điểm process khởi động | Phân biệt reload config với restart process |
| `up{job="prometheus-self"}` | Self-scrape thành công hay thất bại | Không đủ để kết luận config đúng hoặc bản mới đã chạy |

**Không được nhầm timestamp của lần reload thành công với timestamp của lần reload đã thử.** Khi lần thử mới bị từ chối, `prometheus_config_last_reload_successful` có thể chuyển thành `0` nhưng **timestamp lần thành công gần nhất giữ nguyên**.

### Đọc qua PromQL

```promql
prometheus_config_last_reload_successful{job="prometheus-self"}
```

```promql
prometheus_config_last_reload_success_timestamp_seconds{job="prometheus-self"}
```

```promql
time() -
prometheus_config_last_reload_success_timestamp_seconds{job="prometheus-self"}
```

Biểu thức cuối trả **số giây đã trôi qua kể từ lần nạp thành công** tại thời điểm đánh giá. Nó **không tự là lỗi**: một instance không thay đổi cấu hình suốt 30 ngày có thể vẫn hoạt động đúng và có giá trị lớn.

## 4. Xử lý ba tình huống: success, failed và missing

| Tình huống | `up` self | Last reload success | Success timestamp | Diễn giải |
| --- | ---: | ---: | --- | --- |
| Process đang chạy, config nạp tốt | 1 | 1 | Có thời gian thành công | Chỉ chứng minh cơ chế nạp thành công |
| Process đang chạy, thử reload mới bị lỗi | 1 | 0 | Thường vẫn giữ mốc cũ | Cấu hình dự định chưa được áp dụng |
| Process không scrape được chính nó | 0 hoặc không có series | Có thể stale/absent | Có thể stale/absent | Không kết luận “reload thành công” từ metrics cũ |
| Config sửa nhưng không hề trigger reload | 1 | 1 | Giữ mốc cũ | **Drift giữa file và active config** có thể tồn tại |
| Reload thành công nhưng job target sai | 1 | 1 | Cập nhật | Reload OK **không tương đương scrape OK** |
| Process restart bằng image mới | 1 khi trở lại | 1 nếu startup config hợp lệ | Có mốc mới | Phải kiểm tra `build_info` + `process_start_time_seconds` |

### Alert an toàn cho reload failure

```promql
prometheus_config_last_reload_successful{job="prometheus-self"} == 0
```

Expression giữ lại từng series lỗi. Dùng `for: 2m` hoặc window phù hợp để tránh nhiễu sau transient, nhưng cần cân nhắc đặc điểm failed reload: trạng thái `0` có thể giữ nguyên cho tới khi một reload tiếp theo thành công.

### Vì sao `absent` khác `==0`?

```promql
absent(prometheus_config_last_reload_successful{job="prometheus-self"})
```

Expression này phát tín hiệu khi **không có matching series tại thời điểm đánh giá**, chứ không phải khi lần reload thất bại. Khi Prometheus chết, một rule engine chạy **trong chính Prometheus chết** không thể tự alert. Cần external monitoring/HA ruler hoặc Prometheus độc lập cho health và instance coverage.

## 5. Build information: phiên bản đang chạy được chứng minh bằng đâu?

Prometheus có `prometheus_build_info`, ví dụ:

```text
prometheus_build_info{
  version="3.5.0",
  revision="EXAMPLE_REVISION",
  branch="HEAD",
  goversion="goX.Y.Z"
} 1
```

Đây là **schema minh họa**, không phải revision/Go version chính xác. Trên một binary thật, có thể có các labels bổ sung `goos`, `goarch`, `tags` hoặc tên khác tùy release.

### PromQL cho fleet

```promql
count by (version) (
  prometheus_build_info{job="prometheus-self"}
)
```

Cho biết số series/instances được scrape theo version. Nếu scrape config chỉ thấy một instance, không thể suy đây là trạng thái của toàn bộ HA fleet.

```promql
count by (cluster, version) (
  prometheus_build_info{job="prometheus-self"}
)
```

Chỉ dùng `cluster` khi các series thật sự có nhãn phân biệt cluster. Trường hợp không có, aggregation có thể gộp nhiều nguồn, khiến đánh giá rollout sai.

### Khi nào `build_info` đổi?

Khi process được thay bằng binary/image khác và self metrics của process mới được scrape. **Reload YAML không thay đổi `version` hoặc `revision`**. Cấu hình `--storage.tsdb.retention.time`, `--web.enable-lifecycle` và `--config.file` thuộc nhóm flags; thay chúng trong manifest mà không restart process cũng chưa bảo đảm có hiệu lực.

### Phân biệt image tag và image digest

Một Helm chart báo image tag `v3.5.0` nhưng process có thể còn chạy image cũ do Pod chưa rollout, pod/container bị kẹt hoặc danh sách targets đang đọc replica khác. Ngược lại, bản image tag có thể bị thay nội dung nếu registry policy cho phép. Với release auditing, đối chiếu **running build info/revision, image digest, deployment revision và time khởi động**. `prometheus_build_info` không trực tiếp chứng thực chữ ký image hoặc supply-chain provenance.

## 6. Bốn Status APIs có giá trị trong bài này

| Endpoint | Trả về | Câu hỏi vận hành |
| --- | --- | --- |
| `GET /api/v1/status/config` | YAML cấu hình **đang được nạp** | Rules/jobs/scrape settings active là gì? |
| `GET /api/v1/status/runtimeinfo` | Runtime fields như `reloadConfigSuccess`, `lastConfigTime`, `startTime` | Lần reload thành công? Process đã restart chưa? |
| `GET /api/v1/status/buildinfo` | `version`, `revision`, `branch`, `buildUser`, `buildDate`, `goVersion` theo version | Binary thực sự đang chạy là gì? |
| `GET /api/v1/status/flags` | Flags hiệu lực khi process được chạy | `config.file`, web flags, TSDB retention, log level đúng chưa? |

Các endpoints thuộc **Prometheus HTTP API**, thường ở port `9090`. Trong lab đơn giản:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
```

### Hạn chế cần biết

1. `status/config` trả **dữ liệu cấu hình active được serialize**, không nhất thiết có cùng comments/ordering/whitespace như YAML trên disk. Không so raw hash từ API JSON với hash tệp Git để kết luận drift.
2. `runtimeinfo` có những keys thay đổi theo Prometheus version; không viết automation phụ thuộc tất cả keys đều có mãi.
3. `buildinfo` là thông tin build, không phải danh sách job/alert rules.
4. `flags` phản ánh process flags, **không** phải toàn bộ cấu hình YAML.
5. Các endpoints có thể lộ thông tin vận hành/topology; **chỉ cho quyền truy cập phù hợp** và tránh lưu full response vào logs công khai.

## 7. Runtimeinfo: `reloadConfigSuccess` và `lastConfigTime`

Ví dụ rút gọn:

```json
{
  "status": "success",
  "data": {
    "reloadConfigSuccess": true,
    "lastConfigTime": "2026-12-06T02:00:00Z",
    "startTime": "2026-12-05T20:00:00Z",
    "serverTime": "2026-12-06T02:05:00Z"
  }
}
```

Các thời điểm **chỉ minh họa**, không phản ánh máy đang chạy. `reloadConfigSuccess` trả trạng thái lần reload gần nhất; `lastConfigTime` gắn với lần nạp thành công; `startTime` phản ánh lifecycle process. So chúng để phân biệt:

- Reload thành công mà process chưa restart: `lastConfigTime` thay, `startTime` thường giữ.
- Reload thất bại: `reloadConfigSuccess=false`, `lastConfigTime` vẫn phản ánh lần thành công trước.
- Upgrade/restart: `startTime` thay và có thể `buildinfo.version/revision` đổi.

Nếu API trả thành công nhưng metadata khác PromQL, kiểm tra **endpoint đang gọi có đúng cùng Prometheus replica không**, scrape lag/staleness, Query API evaluation time và proxy cache trước khi nghi bug.

## 8. `status/config`: bằng chứng cấu hình thực sự đang được sử dụng

Ví dụ response rút gọn:

```json
{
  "status": "success",
  "data": {
    "yaml": "global:\n  scrape_interval: 15s\nscrape_configs:\n- job_name: prometheus-self\n  static_configs:\n  - targets: ['prometheus:9090']\n"
  }
}
```

Giá trị `data.yaml` là **chuỗi YAML nằm trong JSON**, không phải object có thuộc tính `scrape_configs` ở tầng JSON. Muốn xử lý bằng script, phải decode JSON trước, sau đó parse nội dung YAML hoặc đối chiếu các trường có chủ đích.

### Khi file on-disk đã khác nhưng API vẫn là cấu hình cũ

Khả năng thường gặp:

1. Người vận hành **chưa trigger reload** hoặc reload endpoint bị chặn.
2. Reload đã thử nhưng **invalid YAML/invalid Prometheus config**, nên cấu hình mới bị từ chối.
3. File mount sai path hoặc ứng dụng đang dùng `--config.file` khác.
4. Kubernetes ConfigMap/Secret cập nhật nhưng volume dạng **`subPath`** không nhận các thay đổi tương tự normal projected volume.
5. Load balancer đưa request `status/config` vào **replica khác**.
6. Request bị cache bởi proxy ngoài ý muốn.

Không nên lấy response `status/config` rồi **tự động so từng byte** với tệp Git: YAML comments có thể bị loại, default values có thể được serialize, key ordering có thể khác. Nên so **nội dung ngữ nghĩa** tại những trường quan trọng, hoặc dùng một **revision marker** được triển khai có kiểm soát và kiểm chứng active status.

### Không log nguyên cấu hình một cách vô tư

`status/config` có thể chứa đường dẫn nội bộ, endpoints, relabeling rules, discovery metadata và các giá trị cấu hình nhạy cảm tùy cách ứng dụng được cấu hình. Chỉ đọc qua kênh nội bộ đã xác thực, không dán JSON response vào chat/ticket công khai hay xuất raw configuration vào một metrics label `config_yaml=...`.

## 9. `status/flags`: vì sao thay command-line flags đòi restart

Prometheus có hai miền cài đặt:

- **Config file YAML**: các scrape jobs, rule file references, global scrape/evaluation settings, remote write và nhiều cấu hình reloadable.
- **Process flags**: file path, web listener/enable-lifecycle, storage TSDB settings và các startup features. Theo hướng dẫn Prometheus, phần lớn system parameters thuộc nhóm **khởi động**; muốn thay phải restart/rollout binary.

Ví dụ Docker Compose:

```yaml
command:
  - --config.file=/etc/prometheus/prometheus.yml
  - --storage.tsdb.path=/prometheus
  - --storage.tsdb.retention.time=24h
  - --web.listen-address=0.0.0.0:9090
```

Thay `--storage.tsdb.retention.time=24h` thành `48h` trong manifest **không** tự kích hoạt bằng `POST /-/reload` nếu process chưa được thay. Kiểm tra:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
```

Response trả keys/values dưới dạng strings. Các keys của flags có thể khác theo release; dùng `prometheus --help` hoặc tài liệu đúng version thay vì copy flags mù quáng.

### Trường hợp nâng Prometheus image

Thay `prom/prometheus:v3.5.0` thành một image tag khác chỉ thay **desired image**. Cần rollout/recreate container, kiểm chứng `buildinfo`, `prometheus_build_info` và `process_start_time_seconds`. **Không** dùng reload YAML thay cho upgrade binary.

## 10. Health, readiness và reload success: ba phép đo khác nhau

Prometheus Management API có:

```text
GET /-/healthy
GET /-/ready
POST /-/reload   (khi bật --web.enable-lifecycle)
```

Theo tài liệu, `/-/healthy` là health endpoint có response 200; `/-/ready` trả 200 khi Prometheus ready để phục vụ request/query. Các endpoint đó **không chứng minh lần reload mới nhất thành công**, cũng không chứng minh một target được discover hay rule đang firing đúng.

### Bảng minh họa

| Tình huống | `/-/healthy` | `/-/ready` | Reload metric | Điều cần làm |
| --- | --- | --- | --- | --- |
| Start và reload hợp lệ | 200 | 200 khi ready | 1 | Kiểm tra targets/rules |
| Reload invalid khi process vẫn sống | 200 | 200 có thể vẫn tiếp tục | **0** | Xem logs, giữ old config, fix |
| Target mới DOWN sau reload thành công | 200 | 200 | 1 | Kiểm tra SD/relabel/scrape |
| Process down | Không thể kết nối | Không thể kết nối | Self series stale/absent ở external monitor | External probe/failover |
| LB trỏ replica còn chạy version cũ | 200 | 200 | Có thể 1 | Buildinfo + revision từng replica |

**Đừng alert chỉ dựa trên HTTP 200.** Một deployment có thể “healthy” trong khi đang chạy **cấu hình cũ** và bỏ qua thay đổi bảo mật hoặc monitoring mới.

## 11. Cơ chế reload: SIGHUP và HTTP lifecycle endpoint

Prometheus hỗ trợ:

1. Gửi **`SIGHUP`** tới Prometheus process.
2. HTTP **`POST /-/reload`** (hoặc PUT theo Management API) khi start với **`--web.enable-lifecycle`**.

Theo tài liệu cấu hình, nếu cấu hình mới **không hợp lệ**, thay đổi đó **không được áp dụng**. Process đang chạy có thể tiếp tục phục vụ cấu hình cũ. Cần xem metric/logs/API để chắc điều gì đã xảy ra.

```bash
# Chỉ trong lab cô lập có --web.enable-lifecycle:
curl -sS -o /dev/null -w '%{http_code}\n' \
  -X POST 'http://127.0.0.1:9090/-/reload'
```

HTTP 200 là dấu hiệu reload request đã được xử lý thành công theo endpoint, nhưng không tự chứng minh job mới có targets và dữ liệu. Trong failure lab, HTTP có thể trả lỗi 5xx; luôn đối chiếu `prometheus_config_last_reload_successful`, `runtimeinfo` và logs.

### Khi lifecycle endpoint không bật

```text
--web.enable-lifecycle
```

**Mặc định tắt**. Không bật flag trên một Prometheus công khai để dễ `curl`: nó cũng mở các thao tác quản lý lifecycle khác như `/-/quit`. Với Kubernetes và production, ưu tiên cơ chế rollout/reload controller được kiểm soát, signal trong process namespace hoặc quản trị qua network/auth policy phù hợp.

### Dùng SIGHUP có gì cần kiểm tra?

SIGHUP là signal cho process **đang chạy**, không giống restart hoặc thay binary. Nếu đang trong container/Pod, process PID/namespace đúng mới nhận signal. Không gửi signal tới process khác do đoán PID. Với Docker Compose lab có thể dùng:

```bash
docker compose kill -s HUP prometheus
```

Lệnh này gửi SIGHUP trong container có tên service `prometheus`; không dùng trên production nếu chưa hiểu signal handler và orchestrator. Tránh lệnh `kill -9` vì nó kết thúc process thay vì reload.

## 12. Preflight với promtool: kiểm tra trước khi gọi reload

`promtool check config` kiểm tra tính hợp lệ của Prometheus configuration theo binary/version promtool được chọn, bao gồm một số tham chiếu rule files và các cấu hình con được hỗ trợ.

```bash
promtool check config prometheus.yml
promtool check rules rules.yml
```

Trong Docker lab sẽ dùng **`promtool` bên trong cùng image tag Prometheus** để hạn chế lệch schema giữa công cụ kiểm tra và server.

### Phạm vi kiểm tra

| Việc cần biết | `promtool check config` | Runtime verification |
| --- | --- | --- |
| YAML/schema hợp lệ | Thường có thể kiểm tra | Reload còn phải đọc file/mount thực |
| Rule file syntax | Có thể kiểm tra; chạy `check rules` riêng khi cần | Rule groups thực sự được nạp? |
| Exporter reachable | **Không bảo đảm** | Targets/up/scrape errors |
| SD permission/discovery | Không bảo đảm | `/targets`, `/service-discovery`, logs |
| Binary mới đã chạy | **Không** | `prometheus_build_info`/buildinfo |
| Live config đã đổi | **Không** | `status/config`, reload metrics |
| Rule có firing đúng | **Không** | `/rules`, test data, alerts |

### Cẩn trọng với version drift của promtool

Một config hợp lệ ở Prometheus phiên bản mới **có thể chứa trường/feature không được binary cũ hiểu**. Đừng chỉ dùng promtool mới nhất từ máy dev rồi kết luận instance production sẽ reload. Dùng đúng phiên bản binary mục tiêu, validate trong CI **và** xác minh ở runtime.

## 13. Reload rules cũng cần kiểm tra sau khi thành công

Prometheus config `rule_files` xác định các tệp rule phải được nạp:

```yaml
rule_files:
  - /etc/prometheus/rules.yml
```

Khi cấu hình reload, Prometheus cũng nạp lại rule files được tham chiếu. Một rule file **sai syntax** có thể khiến config reload không thành công. Một rule hợp lệ về syntax vẫn có thể sai về meaning, không match metric hoặc đánh giá quá chậm.

### Kiểm tra riêng từng tầng

```bash
promtool check rules /etc/prometheus/rules.yml
```

Sau reload:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
```

Và xem các metric liên quan evaluation, ví dụ:

```promql
prometheus_rule_evaluation_failures_total
```

Metric trên nói về **rule evaluation failures**, không thay thế `prometheus_config_last_reload_successful`. Nếu rule không được load vì reload fail, old groups có thể vẫn hoạt động; cần xem active `/rules` và logs, không chỉ nhìn một dashboard rule có data cũ.

### Rule versioning là yêu cầu riêng

Prometheus không tự phát một label `git_commit` trên `prometheus_build_info`. Muốn biết rule files thuộc Git commit nào, kết hợp deployment audit và marker bên ngoài đáng tin cậy. Tuyệt đối không gắn toàn bộ nội dung rule/config hoặc secret hashes vào time-series labels.

## 14. Config drift: desired, mounted, active và behavior

Một thay đổi cần ít nhất **bốn lời xác nhận**:

1. **CI:** desired YAML/rules được kiểm tra bằng tool phù hợp.
2. **Deployment:** file/mount trong container thực sự có nội dung mới.
3. **Runtime:** `status/config`/reload metrics xác nhận process đã nạp thành công.
4. **Behavior:** targets/rules/PromQL phản ánh hiệu lực thực tế.

### Case study: CI xanh nhưng alert không đổi

Một Git commit bổ sung rule `HighErrorRate`. Pipeline `promtool check rules` PASS. Helm rollout cập nhật ConfigMap nhưng Prometheus Pod vẫn mount `rules.yml` qua `subPath`, không nhận file mới. `prometheus_config_last_reload_successful` vẫn là 1 từ lần reload cũ. `status/config` vẫn trỏ `rule_files` đúng path, nhưng `/api/v1/rules` không có group mới.

**Điểm xử lý:** kiểm tra cách mount ConfigMap, checksum/reloader controller và actual file content; trigger reload khi file đã cập nhật. Không sửa PromQL threshold trước khi xác minh rule được load.

### Case study: file mới có nhưng API vẫn cũ

Tệp đã mount, nhưng reload bị từ chối vì duplicate scrape job name hoặc duration không hợp lệ. Log ghi rõ lỗi, metric success về 0, `status/config` tiếp tục phản ánh config cũ. Khắc phục YAML/rules, validate và trigger reload lại; không restart/xóa TSDB theo phản xạ.

## 15. Theo dõi nhiều Prometheus replicas và phát hiện version skew

Trong mô hình HA, hai Prometheus replicas thường scrape một tập targets tương đương. Khi rolling upgrade:

```text
Replica A: prometheus_build_info{version="3.5.0"} 1
Replica B: prometheus_build_info{version="3.6.0"} 1
```

Đây là **dữ liệu minh họa**, không khẳng định một release cụ thể đã được cài vào môi trường. Mixed versions có thể là **giai đoạn tạm thời hợp lệ** của rolling deployment. Nhưng nếu kéo dài ngoài rollout window, cần kiểm tra Pod rollout, image digest, dependency compatibility và alerting behavior.

### Phân theo đúng phạm vi

```promql
count by (cluster, version) (
  prometheus_build_info{job="prometheus-self"}
)
```

Kết quả này hữu ích khi metric có `cluster` label và `instance` của mỗi Prometheus là duy nhất. Để tính số phiên bản đang xuất hiện trong mỗi cluster:

```promql
count by (cluster) (
  count by (cluster, version) (
    prometheus_build_info{job="prometheus-self"}
  )
)
```

Giá trị `> 1` là một tín hiệu **version skew** trong phạm vi cluster. Dữ liệu vẫn cần phân biệt job/fleet: không trộn server Prometheus và Thanos Ruler hoặc exporters chỉ vì đều có một metric tên gần giống.

### Vì sao không dùng `topk(1, ...)` để kiểm tra rollout?

`topk(1)` chỉ giữ một phiên bản đang xuất hiện, có thể che replica cũ. Cần **inventory đầy đủ**, query theo `version,revision,instance,cluster` và quan sát expected replica count.

### Khi version nhất quán nhưng revision khác

`version="3.5.0"` giống nhau chưa bảo đảm binary identical: xem `revision`, build metadata và image digest. Rebuild hoặc supply-chain policy có thể tạo khác biệt. Một dashboard cảnh báo cả version skew lẫn revision skew cần phân biệt thay đổi hợp lệ của build platform, không phán một label `goversion` đổi là lỗi dịch vụ.

## 16. Theo dõi process start và kết hợp build info với reload

`process_start_time_seconds` là gauge thời điểm process khởi động. Nó giúp phân biệt **reload config** với **restart process**.

```promql
time() - process_start_time_seconds{job="prometheus-self"}
```

cho biết uptime tính bằng giây tại thời điểm đánh giá, nếu sample hiện diện.

```promql
changes(process_start_time_seconds{job="prometheus-self"}[1h])
```

có thể phát hiện startup timestamp thay đổi trên cùng series identity trong một giờ. Tuy nhiên, series mất và tạo lại với labels khác nhau có thể không thể nối trực tiếp bằng `changes`; kết hợp deployment events/Kubernetes restart count và buildinfo.

### Các tổ hợp diễn giải

| Build version | Process start | Last reload timestamp | Khả năng |
| --- | --- | --- | --- |
| Không đổi | Không đổi | Mới hơn | Reload cấu hình trên process cũ |
| Mới | Mới | Mới | Rolling upgrade/restart |
| Không đổi | Mới | Mới | Restart với cùng binary |
| Không đổi | Không đổi | Không đổi | Không có evidence đã reload gần đây |
| Mới trên một replica | Không đổi trên replica còn lại | Khác nhau | Rolling upgrade hoặc drift |

**Không thể xác định nguyên nhân từ chỉ ba số:** cần đối chiếu release controller, logs, signals, Git revision, file mounts và targets. `process_start_time_seconds` cũng có thể đến từ exporters khác nếu lọc sai `job`.

## 17. Alerting rules: lỗi reload, mất self monitoring và version skew

Ví dụ rule file cho một hệ giám sát Prometheus **ở bên ngoài** hoặc một Prometheus quản lý có thể scrape fleet:

```yaml
groups:
  - name: prometheus-config-version-health
    interval: 30s
    rules:
      - alert: PrometheusConfigReloadFailed
        expr: |
          prometheus_config_last_reload_successful{
            job="prometheus-self"
          } == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus reload failed: {{ $labels.instance }}"
          description: "Lần thử reload gần nhất thất bại; kiểm tra logs và active config"

      - alert: PrometheusSelfMetricsMissing
        expr: |
          up{job="prometheus-self"} == 0
          or
          absent_over_time(
            prometheus_build_info{job="prometheus-self"}[5m]
          )
        for: 3m
        labels:
          severity: critical
        annotations:
          summary: "Không lấy được self metrics của Prometheus"

      - alert: PrometheusVersionSkew
        expr: |
          count by (cluster) (
            count by (cluster, version) (
              prometheus_build_info{job="prometheus-self"}
            )
          ) > 1
        for: 30m
        labels:
          severity: warning
        annotations:
          summary: "Nhiều phiên bản Prometheus cùng tồn tại trong {{ $labels.cluster }}"
```

### Giới hạn quan trọng của ví dụ

- **Rule thiếu self metrics:** `absent_over_time` với selector chung chỉ cho biết **toàn bộ selector vắng mặt**, không tự tạo một alert cho **từng expected replica** bị xóa khỏi discovery. Muốn biết instance nào mất cần inventory/expected targets độc lập, chẳng hạn probe từng endpoint hoặc bảng desired replicas.
- **Rule version skew:** yêu cầu series có `cluster`; nếu không có, grouping có thể gộp unrelated instances. Trên một cụm production nên có service scope rõ hơn (`environment`/`tenant`).
- **Chạy trong chính Prometheus:** process down thì evaluation cũng down; alert thiếu metrics cần external monitoring hoặc HA ruler sống độc lập.
- `for: 30m` là **giả định rollout window**; sửa theo release SLO thật, tránh alert khi rolling upgrade bình thường.
- Rule reload-failed chỉ là trạng thái nạp, không chứng minh source targets hoặc rules đã hoạt động đúng.

### Có nên alert khi quá lâu không reload?

```promql
time() -
prometheus_config_last_reload_success_timestamp_seconds{job="prometheus-self"}
  > 86400
```

Chỉ có ý nghĩa nếu **chính sách deployment** yêu cầu mỗi instance phải nhận config mới ít nhất một lần/24h. Trong một hệ cấu hình ổn định, 10 ngày không reload là điều bình thường. Với GitOps, tốt hơn dùng **desired revision vs observed revision**, không dùng age của last successful reload để suy drift.

## 18. Recording rules: chuẩn hóa dashboard nhưng không che mất nguồn lỗi

Trong hệ nhiều instances, một recording rule có thể tổng hợp số replicas đang nạp lỗi:

```yaml
groups:
  - name: prometheus-configuration-observability
    interval: 30s
    rules:
      - record: cluster:prometheus_config_reload_failed:count
        expr: |
          count by (cluster) (
            prometheus_config_last_reload_successful{
              job="prometheus-self"
            } == 0
          )

      - record: cluster:prometheus_build_versions:count
        expr: |
          count by (cluster) (
            count by (cluster, version) (
              prometheus_build_info{job="prometheus-self"}
            )
          )
```

Nhưng `count(expr == 0)` **không tự tạo zero series** cho clusters không có lỗi; khi không có matching error series có thể không có output. Nếu muốn panel hiển thị 0 cho **từng expected cluster**, cần reference inventory (metric expected labels) hoặc xử lý hiển thị rõ ràng; không dùng `or vector(0)` vô điều kiện cho critical alert, vì có thể biến **source missing** thành false “healthy”.

### Vì sao nên giữ drill-down per-instance?

Aggregate count chỉ nói “có 2/10 replicas lỗi”, không cho biết instance, version hay file path nào. Luôn giữ panels liên kết tới:

```promql
prometheus_config_last_reload_successful{job="prometheus-self"}
```

```promql
prometheus_build_info{job="prometheus-self"}
```

và có quy trình mở logs/`status/config` trên **đúng instance**. Tránh tự gắn toàn bộ cấu hình JSON thành labels để phục vụ dashboard; vừa high-cardinality vừa có nguy cơ lộ config.

## 19. Thiết kế dashboard Grafana về config và version

Một dashboard nên trả lời năm câu hỏi:

| Panel | PromQL/API đề xuất | Ý nghĩa |
| --- | --- | --- |
| Reload health theo instance | `prometheus_config_last_reload_successful` | 0/1 của lần thử gần nhất |
| Thời gian từ lần reload thành công | `time() - prometheus_config_last_reload_success_timestamp_seconds` | Dấu mốc, không tự là incident |
| Running version/revision | `prometheus_build_info` | Phân phiên bản và commit của binary |
| Process uptime/restarts | `time()-process_start_time_seconds` | Phân biệt restart/reload |
| Self scrape availability | `up{job="prometheus-self"}` | Nguồn metric đã được thu thập không |

### Cách đặt panel tránh hiểu nhầm

- **Stat reload:** màu warning khi `0`, nhưng no-data phải hiển thị **unknown/missing**, không ép thành healthy.
- **Table version:** hiển thị `instance,cluster,version,revision`, tránh chỉ một `max(version)` (version là string, không phải số).
- **Last reload:** format Unix seconds sang thời gian người đọc hoặc age. Múi giờ hiển thị ở Grafana không thay đổi timestamp trong Prometheus.
- **Annotations:** overlay deployment changes/rollouts từ CI/CD khi có source riêng; không cho rằng buildinfo tự biết GitOps event.
- **Drilldown:** link tới trang runbook và Prometheus Status APIs qua gateway được bảo vệ, không đăng URLs chứa credential/token vào panel.

### Dashboard không phải audit source duy nhất

Grafana Query API có thể được cache, datasource trỏ sai remote cluster, hoặc missing series không được phân biệt rõ. Với incident, so metrics và Status APIs từ **chính endpoint instance** cùng deployment revisions/logs.

## 20. HA và alerting path: đừng chỉ để Prometheus tự báo lỗi của nó

Một instance tự scrape `prometheus:9090` rất hữu ích khi nó vẫn chạy. Nhưng nếu process không khởi động vì **startup config invalid**, không có self metrics và không có rule engine để gửi alert.

```mermaid
flowchart LR
  P1["Prometheus A"] -->|"/metrics"| X["External monitoring Prometheus / Ruler"]
  P2["Prometheus B"] -->|"/metrics"| X
  X --> AM["Alertmanager"]
  AM --> OC["On-call"]
  P1 -->|"local self scrape"| L["Local diagnostic metrics"]
```

### Một số yêu cầu tối thiểu

1. Có **external independent probe** hoặc Prometheus quản lý khác biết danh sách expected replicas.
2. External probe kiểm tra `/-/ready`/TLS/network và build/reload metrics theo từng endpoint.
3. Kiểm tra số replicas quan sát được so với **desired replica count**, không chỉ `sum(up)`.
4. Alertmanager hoặc notification path độc lập với đúng Prometheus đang hỏng.
5. Với remote_write sang central backend, theo dõi cả pipeline remote write; data missing ở trung tâm có thể do sender down hoặc WAN down.
6. Nếu external monitor cũng dùng Prometheus, chính nó cũng cần monitoring và failover policy.

**Một metric tự giám sát không phải một bảo đảm end-to-end.** Cần biết ai giám sát người giám sát.

## 21. Security và audit: Status APIs và lifecycle endpoint phải được kiểm soát

Để đọc `/api/v1/status/config`, `status/flags`, `/targets`, logs và HTTP lifecycle endpoints cần quyền hạn tương xứng:

- `status/config` có thể làm lộ endpoints, relabeling policy, config paths và kiến trúc nội bộ.
- `status/flags` lộ các tham số startup và tính năng có thể hữu ích cho attacker.
- `/-/reload` và `/-/quit` là **mutating management endpoints** khi bật `--web.enable-lifecycle`.
- Prometheus có thể dùng `--web.config.file` để cấu hình TLS/Basic Auth; nhưng Basic Auth tự nó **không phải per-label tenant RBAC**.
- Không public port `9090`/management APIs không có ingress/auth; hạn chế mạng và IP access thích hợp.
- CI/CD, reload controllers và service accounts dùng least privilege; không để Grafana viewers tùy ý gọi lifecycle APIs.
- Với curl/logs, không in toàn bộ `status/config` hoặc headers bí mật vào public CI artifact.

### HTTPS/TLS không thay đổi kết quả nạp cấu hình

TLS bảo vệ transport, không làm `prometheus_config_last_reload_successful` thành 1 khi config invalid. Khi có security incident hoặc thay đổi auth flags, phải phân biệt **lỗi kết nối tới API** với **lỗi nạp config**; cả hai đều quan trọng, nhưng sửa ở tầng khác.

## 22. Lab: phân biệt cấu hình hợp lệ, reload thành công, reload thất bại và build đang chạy

Lab dùng **Prometheus v3.5.0** và một exporter Python đơn giản:

```mermaid
flowchart LR
  E["Demo exporter :8000"] -->|"scrape"| P["Prometheus :9090"]
  P --> TSDB[("Local TSDB")]
  P --> SM["Self metrics /metrics"]
  SM --> P
  F["prometheus.yml + rules.yml"] -->|"SIGHUP hoặc /-/reload"| P
  P --> S["Status APIs, buildinfo"]
  S --> C["curl / browser"]
```

Người học thực hiện lần lượt:

1. Start với **config baseline hợp lệ**: `prometheus_config_last_reload_successful=1`.
2. Xem `prometheus_build_info` và `status/buildinfo` để ghi nhận running version.
3. Sửa một **target label an toàn** thành `config_stage="updated"`, validate rồi reload.
4. Chứng minh **`status/config` đổi và metric/timestamp nạp thành công cập nhật**, nhưng version/process start không đổi.
5. Cố tình thử một **config invalid trong lab cô lập** để thấy reload bị từ chối, metric chuyển thành 0 và cấu hình active vẫn là bản trước.
6. Khôi phục file hợp lệ, reload lại và xác minh metric trở về 1.
7. Quan sát sự khác nhau giữa source metric, `up`, rules và health endpoints.

### Điều lab không làm

- Không nâng Prometheus binary thật trong lúc học; chỉ hướng dẫn **cách xác minh phiên bản khi rollout**.
- Không bật Admin API, remote write receiver hay public HTTP.
- Không gắn credentials, PII hoặc endpoints production.
- Không dùng lỗi config trong môi trường production để chứng minh rollback.
- Không khẳng định có HA/external alerting vì lab chỉ một Prometheus.

### Các tiêu chí PASS

| Trường hợp | Reload metric | Loaded config | Build version |
| --- | --- | --- | --- |
| Baseline start | 1 | `config_stage=baseline` | Phiên bản image lab |
| Valid reload | 1 | `config_stage=updated` | Không đổi |
| Invalid reload | **0** | Vẫn là `updated` | Không đổi |
| Restore + valid reload | 1 | `updated` | Không đổi |

## 23. Chuẩn bị tệp và các cổng cho lab

Trong terminal hỗ trợ Docker Compose V2:

```bash
mkdir -p prometheus-config-observability-lab/config
mkdir -p prometheus-config-observability-lab/exporter
cd prometheus-config-observability-lab
```

Cấu trúc:

```text
prometheus-config-observability-lab/
├── compose.yaml
├── config/
│   ├── prometheus.yml
│   └── rules.yml
└── exporter/
    └── exporter.py
```

### Công cụ và image

| Image/công cụ | Vai trò | Ghi chú |
| --- | --- | --- |
| `prom/prometheus:v3.5.0` | Prometheus server + promtool trong image | Pin tag cho nội dung lab |
| `python:3.12-alpine` | Demo exporter | Không dùng thư viện ngoài stdlib |
| Docker Compose V2 | Chạy services | Lệnh `docker compose` |
| `curl` | Kiểm chứng API/HTTP status | Trên host có terminal |

Container Prometheus publish **`127.0.0.1:9090:9090`**; exporter chỉ có `demo-exporter:8000` trong Compose network. Dù host bind loopback, các containers thuộc cùng Docker network có thể reach Prometheus; lab không có auth và chỉ dùng dữ liệu tổng hợp vô hại.

### Không reuse volumes của những demo khác

Lab tạo volume riêng để bảo toàn TSDB state khi thử reload. **Không** dùng đường dẫn hoặc volume đang được Prometheus production sử dụng. Các files trong bảng là **ví dụ người học tự tạo**, không nằm trong các tệp worker được phép chỉnh ngoài bài học này.

## 24. Exporter Python: Counter và Gauge để kiểm tra tác động config

Tạo `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

START = monotonic()


def make_metrics():
    seconds = max(0, int(monotonic() - START))
    lines = [
        "# HELP demo_reload_probe_total Synthetic successful events.",
        "# TYPE demo_reload_probe_total counter",
        'demo_reload_probe_total{service="checkout"} ' + str(2 * seconds),
        "# HELP demo_reload_queue_depth Synthetic queue size.",
        "# TYPE demo_reload_queue_depth gauge",
        'demo_reload_queue_depth{service="checkout"} 3',
    ]
    return ("\n".join(lines) + "\n").encode("utf-8")


class MetricsHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Only /metrics is supported")
            return
        body = make_metrics()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("0.0.0.0", 8000), MetricsHandler).serve_forever()
```

**Metric semantics:** `demo_reload_probe_total` là Counter tăng xấp xỉ 2/s theo uptime; `demo_reload_queue_depth` là Gauge bằng 3. Chúng không chứa secrets, PII hoặc dynamic labels. Khi exporter restart, Counter reset; Prometheus `rate` phát hiện reset khi đủ samples.

### Vì sao cần một exporter?

Nó giúp kiểm chứng thay đổi cấu hình **không chỉ bằng API**: khi `config_stage` đổi, labelset của các series `demo_*` cũng thay đổi. Dù reload thành công, phải tiếp tục kiểm tra target discovery, `up` và raw query.

## 25. Cấu hình baseline của Prometheus

Tạo `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s
  external_labels:
    cluster: course-config-lab

rule_files:
  - /etc/prometheus/rules.yml

scrape_configs:
  - job_name: prometheus-self
    scrape_interval: 5s
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: demo-exporter
    scrape_interval: 5s
    static_configs:
      - targets: ["demo-exporter:8000"]
        labels:
          config_stage: baseline
```

Giải thích:

- `prometheus-self` scrape chính Prometheus từ bên trong Docker network.
- `demo-exporter` scrape Counter/Gauge của Python, với nhãn **`config_stage=baseline`** để đánh dấu config active.
- `external_labels.cluster` là nhãn integration; nó **không tự xuất hiện trên mọi local raw time series**. Lab không dùng `cluster` để query local `demo_*`.
- `rule_files` nạp file rules bên dưới. Nếu file không tồn tại/hỏng, startup/reload có thể thất bại.

### Một lưu ý quan trọng về marker

`config_stage` là **nhãn mô phỏng để dạy cách nhận biết config tác động tới series**, không phải quy tắc để đưa mỗi Git SHA mới lên mọi metric production. Một nhãn thay đổi thường xuyên trên hàng triệu series sẽ gây **cardinality churn, stale series và tăng TSDB footprint**. Trong production, dùng deployment metadata hoặc một metric inventory có cardinality kiểm soát, không gắn commit hash vào mọi time series.

## 26. Rule file để kiểm chứng cấu hình được nạp

Tạo `config/rules.yml`:

```yaml
groups:
  - name: demo-config-lab
    interval: 30s
    rules:
      - record: job:demo_reload_probe:rate1m
        expr: |
          sum by (job, config_stage) (
            rate(demo_reload_probe_total[1m])
          )

      - alert: PrometheusConfigReloadFailedLab
        expr: |
          prometheus_config_last_reload_successful{
            job="prometheus-self"
          } == 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Lần nạp cấu hình gần nhất thất bại"
```

Chỉ có một Prometheus lab, **không cấu hình Alertmanager receiver**: alert có thể hiện trong `/api/v1/alerts` sau thời gian `for`, nhưng **không tự gửi email/chat**. Khi test nhanh và sửa lỗi trước 1 phút, alert có thể chưa đi từ Pending sang Firing; metric reload `0` là bằng chứng trực tiếp hơn.

### Vì sao giữ `config_stage` trong recording rule?

Khi đổi marker từ `baseline` sang `updated`, source series đổi danh tính. Nếu chỉ `sum by(job)` trong một giai đoạn chuyển tiếp, dữ liệu hai labelsets cũ/mới có thể ảnh hưởng kết quả, nhất là khi có overlap/staleness. Lab giữ `config_stage` để người học **nhìn rõ hai giai đoạn**, thay vì nhầm đó là Counter business thật tăng đột biến.

### Không kết luận rule hoạt động chỉ từ syntax

`promtool check rules` chứng minh rule file parse được; `/api/v1/rules` chứng minh group đã được nạp, nhưng phải kiểm tra query output và evaluation failures để kết luận hoạt động theo ý nghĩa mong muốn.

## 27. Docker Compose với lifecycle endpoint chỉ dành cho lab

Tạo `compose.yaml`:

```yaml
services:
  demo-exporter:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "-u", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config:/etc/prometheus:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=24h
      - --web.listen-address=0.0.0.0:9090
      - --web.enable-lifecycle
    depends_on:
      - demo-exporter

volumes:
  prometheus-data:
```

### Vì sao mount cả thư mục `./config`?

Prometheus nhìn thấy cả `prometheus.yml` và `rules.yml` trong một volume read-only. Nó **không phải tác giả ghi** những file này: người học sửa files trên host và trigger reload. Việc mount cả directory cũng tránh một số khó khăn khi editor thay tệp bằng atomic rename trên một bind mount chỉ của một file.

### Vì sao bật `--web.enable-lifecycle`?

Chỉ để quan sát HTTP `POST /-/reload` trong môi trường cô lập. Flag này cũng có thể bật `/-/quit`, nên **không dùng nguyên Compose trong production** hoặc mở port ra Internet. Production có thể dùng SIGHUP hoặc reloader/controller với auth/network policy được review.

### Điều `depends_on` không làm

`depends_on` chỉ điều phối thứ tự tạo container, **không bảo đảm** exporter đã sẵn sàng trước lần scrape đầu tiên. Target có thể `up=0` lúc đầu, rồi trở thành 1. Không kết luận cấu hình sai chỉ từ một scrape trong giai đoạn startup.

## 28. Kiểm tra config/rules bằng promtool và khởi động lab

Trong thư mục `prometheus-config-observability-lab`:

```bash
# Kiểm tra cú pháp file Compose:
docker compose config

# Dùng chính promtool từ image của Prometheus lab:
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check rules /etc/prometheus/rules.yml
```

Kỳ vọng tools báo file config/rules được kiểm tra thành công, exit code 0. Nếu có lỗi, sửa **trước khi startup**. `docker compose config` chỉ kiểm tra Compose YAML, không biết scrape jobs/rule expressions của Prometheus có hợp lệ.

### Start các services

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=100 prometheus
docker compose logs --tail=60 demo-exporter
```

### Probe readiness và service HTTP

```bash
curl -fsS 'http://127.0.0.1:9090/-/healthy'
curl -fsS 'http://127.0.0.1:9090/-/ready'
```

Cả hai có thể trả 200 khi Prometheus start thành công; đây chỉ là dấu hiệu hạ tầng cơ bản. Nếu Prometheus không start vì config không hợp lệ, đọc **container logs** và kiểm tra tệp YAML trên host; không có lý do để kỳ vọng self-scrape metrics từ một process chưa chạy.

### Vì sao không kiểm tra bằng cách “ping Grafana”?

Grafana có thể trỏ sang một instance khác hoặc cache query. Một dashboard trả kết quả không chứng minh đúng **config revision** và **build** của container đang thao tác. Trong lab hãy gọi trực tiếp `127.0.0.1:9090`.

## 29. Thí nghiệm 1: chụp baseline reload status và build version

### A. Trạng thái nạp cấu hình

```bash
curl -fsSG \
  --data-urlencode 'query=prometheus_config_last_reload_successful{job="prometheus-self"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Kỳ vọng một vector có value `"1"` sau khi self-scrape đã diễn ra. Nếu query rỗng trong vài giây đầu, kiểm tra scrape target và đợi các **scrape/evaluation cycles** của lab, không đoán metric lỗi chỉ vì chưa có sample.

### B. Lần nạp thành công gần nhất

```bash
curl -fsSG \
  --data-urlencode 'query=prometheus_config_last_reload_success_timestamp_seconds{job="prometheus-self"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Kỳ vọng một Unix timestamp bằng giây, dùng `time()-...` để chuyển thành age. Để xem thời gian dễ đọc, dùng `runtimeinfo.lastConfigTime`.

### C. Version của binary

```bash
curl -fsSG \
  --data-urlencode 'query=prometheus_build_info{job="prometheus-self"}' \
  'http://127.0.0.1:9090/api/v1/query'

curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'
```

Kỳ vọng label `version="3.5.0"` nếu image được kéo và chạy đúng tag trong Compose, cùng revision/Go metadata tương ứng build thật. Đừng bịa revision. Nếu API buildinfo khác label buildinfo scrape, kiểm tra time/source cache/instance mapping.

### D. Query config và flags

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
```

`status/config.data.yaml` nên cho thấy job `demo-exporter` với `config_stage: baseline`. `status/flags` phản ánh `config.file`, TSDB flags và lifecycle flag; `runtimeinfo.reloadConfigSuccess` nên true.

### E. Scrape và recording rule

```promql
up{job="demo-exporter",config_stage="baseline"}
```

```promql
demo_reload_queue_depth{job="demo-exporter",config_stage="baseline"}
```

```promql
sum by (config_stage) (
  rate(demo_reload_probe_total[1m])
)
```

Kỳ vọng `up=1`, Gauge `3` và Counter rate xấp xỉ `2/s` khi đã đủ samples. Kiểm tra:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'
```

để thấy `demo-config-lab` group đã được nạp. Đây là bằng chứng về **behavior**, bổ sung cho việc `reload_success=1`.

## 30. Thí nghiệm 2: valid reload không đổi phiên bản Prometheus

Trong `config/prometheus.yml`, chỉ sửa nhãn static target của job `demo-exporter`:

```diff
  - job_name: demo-exporter
    scrape_interval: 5s
    static_configs:
      - targets: ["demo-exporter:8000"]
        labels:
-         config_stage: baseline
+         config_stage: updated
```

**Không sửa metric name hoặc thêm sensitive values**, vì mục đích chỉ là xác nhận config mới đã được áp dụng.

### A. Validate trước

```bash
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml
```

Nếu exit code khác 0, không trigger reload ở production. Trong lab, sửa cho pass rồi tiếp tục.

### B. Trigger reload

```bash
curl -sS -o /dev/null -w 'reload HTTP status: %{http_code}\n' \
  -X POST 'http://127.0.0.1:9090/-/reload'
```

Kỳ vọng HTTP 200 khi config/rules hợp lệ và endpoint được bật. Trước khi làm bất kỳ thay đổi tương tự trong production, dùng gateway/permissions được duyệt, không mở `--web.enable-lifecycle` công khai.

### C. Verify ba dấu mốc

**Dấu mốc 1 — Reload result:**

```promql
prometheus_config_last_reload_successful{job="prometheus-self"}
```

Kỳ vọng `1` sau self scrape cập nhật.

**Dấu mốc 2 — Active config:**

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
```

Kỳ vọng `config_stage: updated` trong YAML loaded và `lastConfigTime` mới hơn mốc trước khi reload. Chỉ so mốc khi reload thực sự được trigger, không mặc định hơn vì đồng hồ hệ thống có thời gian trôi.

**Dấu mốc 3 — Observed series:**

```promql
up{job="demo-exporter",config_stage="updated"}
```

```promql
demo_reload_queue_depth{job="demo-exporter",config_stage="updated"}
```

Kỳ vọng target mới `up=1` và Gauge `3` sau các lần scrape tiếp theo.

### D. Kiểm tra những gì KHÔNG nên thay đổi

```promql
prometheus_build_info{job="prometheus-self"}
```

vẫn phải phản ánh **cùng binary version/revision**. `process_start_time_seconds` cũng không cần thay vì chỉ reload, không restart. Điều này chứng minh **config reload và binary upgrade là hai hoạt động khác nhau**.

### E. Một hiệu ứng phụ quan trọng của đổi label

Series cũ với `config_stage="baseline"` **không lập tức bị xóa khỏi TSDB history**. Instant query có thể chuyển sang series mới sau vài scrapes và staleness handling; query_range về quá khứ vẫn có labelsets baseline. Đây là nguyên nhân không nên gắn Git SHA thay đổi thường xuyên lên **mọi** business series chỉ để chứng minh rollout.

## 31. Thí nghiệm 3: cố ý tạo config lỗi — chỉ trong lab

**Chỉ thực hiện trên Docker Compose lab được tạo trong bài**, tuyệt đối không gửi một config invalid vào Prometheus production để “test rollback”.

### A. Tạo bản sao dự phòng của file hợp lệ

```bash
cp config/prometheus.yml config/prometheus.yml.good
```

Lúc này `prometheus.yml.good` là **tệp backup lab**, không nằm trong `rule_files` và không ảnh hưởng process. Giữ nó tại chỗ để có thể khôi phục config `updated`.

### B. Sửa một dòng global duration thành không hợp lệ

Trong `config/prometheus.yml`:

```diff
global:
-  scrape_interval: 15s
+  scrape_interval: deliberately-not-a-duration
   evaluation_interval: 15s
```

Đây là YAML scalar nhưng **không hợp lệ theo định dạng duration Prometheus**, nên `promtool check config` phải trả lỗi. Mọi phần khác giữ nguyên.

### C. Kiểm tra preflight thất bại

```bash
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml
```

Kỳ vọng **nonzero exit status** và thông báo invalid duration. Đây là kết quả đúng của negative test. **Ở production, pipeline phải dừng tại bước này**, không reload.

### D. Trong lab, cố ý gửi reload invalid để quan sát rollback

```bash
curl -sS -o /dev/null -w 'reload HTTP status: %{http_code}\n' \
  -X POST 'http://127.0.0.1:9090/-/reload'
```

Kỳ vọng lỗi HTTP, thường 5xx, cùng log lý do:

```bash
docker compose logs --tail=120 prometheus
```

**Trường hợp này không phải lệnh triển khai được khuyến nghị**; nó chỉ cho thấy guardrail runtime khi nhận một config sai.

### E. Kiểm tra process không đổi sang config invalid

```promql
prometheus_config_last_reload_successful{job="prometheus-self"}
```

Kỳ vọng `0` sau self-scrape cập nhật (đây là **last reload attempt**), trong khi:

- `/-/ready` vẫn có thể trả 200 vì process đang chạy cấu hình trước.
- `status/config` vẫn có `config_stage: updated` và `scrape_interval: 15s` ở global (active YAML cũ).
- `runtimeinfo.reloadConfigSuccess` có thể là false.
- `runtimeinfo.lastConfigTime` vẫn là **lần nạp thành công trước đó**.
- `prometheus_build_info` và process start không đổi.
- `up{job="demo-exporter",config_stage="updated"}` có thể vẫn bằng 1.

**Bài học:** HTTP ready 200 và KPI demo có data **không có nghĩa cấu hình vừa sửa đã được áp dụng**. Giữ old config giúp tránh một số downtime, nhưng cũng có thể khiến những sửa đổi bảo mật/monitoring cần thiết **không có hiệu lực**.

### F. Reload result không lưu lịch sử mọi lần thử

`prometheus_config_last_reload_successful` là **Gauge hiện trạng kết quả lần thử gần nhất**, không phải counter có nhãn theo từng lần reload. Nếu bạn nhanh chóng sửa rồi reload thành công **trước lần self scrape tiếp theo**, giai đoạn Gauge bằng 0 có thể **không được TSDB ghi nhận**. Vì vậy hãy giữ audit logs/deployment events độc lập và monitor đủ cadence, không dùng duy nhất metric này như lịch sử đầy đủ các lần reload.

## 32. Thí nghiệm 4: khôi phục config và reload thành công

Khôi phục bản tốt:

```bash
cp config/prometheus.yml.good config/prometheus.yml
```

Validate:

```bash
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml
```

Reload:

```bash
curl -sS -o /dev/null -w 'reload HTTP status: %{http_code}\n' \
  -X POST 'http://127.0.0.1:9090/-/reload'
```

Kiểm chứng lại:

```promql
prometheus_config_last_reload_successful{job="prometheus-self"}
```

```promql
prometheus_config_last_reload_success_timestamp_seconds{
  job="prometheus-self"
}
```

Kỳ vọng Gauge success trở về `1` và timestamp lần nạp thành công mới tăng so với mốc trước lần lỗi, tùy độ phân giải thời gian và sample freshness. `status/config` vẫn chỉ chứa config hợp lệ `updated`; `buildinfo.version` giữ nguyên.

### Nếu lỗi sau khi restore?

Đọc log và xác định file thực tế đang mount; đừng cứ restart Prometheus rồi coi việc `up=1` là sửa xong. Nếu file `.good` bị lưu trong source control, nó cũng cần review để tránh chứa credentials; trong lab chỉ là cấu hình demo không chứa secret.

## 33. Thí nghiệm 5: kiểm tra rule active, process start và build info

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
```

Chạy PromQL:

```promql
job:demo_reload_probe:rate1m
```

```promql
prometheus_build_info{job="prometheus-self"}
```

```promql
process_start_time_seconds{job="prometheus-self"}
```

Một recording rule chỉ có output sau evaluation nếu input rate có đủ samples. Nếu chưa thấy `job:demo_reload_probe:rate1m` ngay, kiểm tra rule evaluation interval, raw Counter, query range và `/rules`; không coi đó là reload failure khi `reload_success=1`.

### Phiên bản đang chạy qua CLI

Trên image Prometheus điển hình có binary tại `/bin/prometheus`:

```bash
docker compose exec prometheus /bin/prometheus --version
```

Đối chiếu release/revision với `/api/v1/status/buildinfo`. Nếu binary path khác do image build/custom distribution, xem image documentation. Không dùng lệnh `docker compose images` như bằng chứng duy nhất vì thông tin image có thể khác binary thật đang thực thi.

### Vì sao không nâng image ngay trong bài?

Một upgrade version cần release notes, TSDB compatibility, backup/rollback, validation và maintenance policy. Lab này **chỉ kiểm chứng cách quan sát** build information; không trộn việc phá vỡ compatibility với bài học reload config.

## 34. Sự cố khó: reload metric vẫn 1 nhưng config không đúng kỳ vọng

`prometheus_config_last_reload_successful=1` có nghĩa **lần thử reload gần nhất thành công**, không trả lời “đã áp dụng chính xác commit mới nhất trong Git?”. Đây là điểm quan trọng với pipeline GitOps.

### Một ma trận tìm lỗi

| Bằng chứng | Giải thích có thể | Kiểm tra tiếp |
| --- | --- | --- |
| Git commit mới, file mount cũ, active cũ, reload 1 | Deployment chưa giao file | CD job, ConfigMap, Volume/Pod revision |
| Git mới, file mount mới, active cũ, reload 1 | Chưa gọi reload | Controller logs, SIGHUP/HTTP audit |
| Git mới, file mount mới, active cũ, reload 0 | Reload bị từ chối | Prometheus logs, promtool, rule files |
| Git mới, file mount mới, active mới, reload 1, target DOWN | Cấu hình hợp lệ nhưng runtime target sai | Targets, SD/relabel, network, exporter |
| Git mới, active mới, rule group chưa thấy | Rule path/expected group không đúng | `rule_files`, `/api/v1/rules`, logs |
| Image manifest mới, buildinfo cũ | Binary/pod chưa rollout hoặc đang query replica cũ | Pod IDs, image digests, endpoints |
| Buildinfo mới, config vẫn cũ | Upgrade binary không kèm config rollout thành công | Active config, mounts, reload result |
| Một replica reload 0, replica khác 1 | HA drift | Query từng replica và compare rollout history |

### Vì sao chỉ nhìn `lastConfigTime` vẫn thiếu?

Mốc thời gian mới có thể là reload lại **chính file cũ**, không phải nội dung desired mới. Một reloader có thể trigger mỗi vài phút; timestamp sẽ luôn mới dù `prometheus.yml` trong mount chưa cập nhật. Muốn xác minh GitOps convergence cần **so nội dung/marker/version có nguồn kiểm soát**, không chỉ age.

### Config fingerprint an toàn

Không cần ghi toàn bộ YAML vào Prometheus label. Một hệ vận hành có thể xuất metric deployment inventory riêng:

```text
deployment_config_revision_info{
  component="prometheus",
  cluster="course-lab",
  revision="course-rev-2026-12-a"
} 1
```

Đây chỉ là **metrics contract đề xuất**; Prometheus không tự tạo metric này. Revision phải đến từ release system tin cậy, **không chứa secret/hash của secret** hoặc một nhãn thay đổi trên hàng triệu business series. Một metric desired revision và một metric observed revision cần được map theo **instance/cluster**; không dùng aggregate global che drift.

## 35. Kubernetes, Prometheus Operator và thay đổi ConfigMap/rule files

Ở Kubernetes, ConfigMap và Secret được mount theo nhiều cách. Khi config thay đổi, Prometheus **không tự reload mọi Pod** chỉ vì API object đã đổi; một số operator/controllers có cơ chế tự động riêng, cần kiểm tra.

```mermaid
flowchart LR
  G["Git/Helm/Prometheus CR"] --> K["Kubernetes API / ConfigMap"]
  K --> M["Projected volume / config-reloader"]
  M --> H["SIGHUP hoặc /-/reload"]
  H --> P["Prometheus active YAML / rules"]
  P --> Q["/status/config, /rules, /targets"]
  O["Deployment / StatefulSet image"] --> B["Pod process binary"]
  B --> BI["prometheus_build_info"]
```

### Năm điểm phải xác minh

1. **Prometheus Operator version/CRDs:** thực thể `Prometheus` và `PrometheusRule` được reconcile ra pods/config như thế nào?
2. **ConfigMap/Secret volume:** tệp cập nhật ở nơi process thực sự đọc? Với mount sử dụng `subPath`, một số cập nhật projected volume **không tự phản ánh** như mount directory thông thường.
3. **Config reloader:** có sidecar/controller theo dõi file và gửi reload không? Logs/HTTP failures/permissions?
4. **Rollout controller:** thay flags/image/PVC/rules có trigger recreate hay chỉ update objects?
5. **Observed endpoints:** gọi `status/config`/`buildinfo` trên **từng Pod**, không qua Service VIP có thể route ngẫu nhiên.

### Lệnh ví dụ khi có quyền trên cluster

```bash
kubectl -n monitoring get pods -l app.kubernetes.io/name=prometheus
kubectl -n monitoring get prometheus
kubectl -n monitoring get prometheusrules
```

Các labels/CRDs khác nhau giữa Helm charts/operators; lệnh có thể trả rỗng nếu namespace/label selector khác hoặc Operator không cài. **Không đoán resource names từ bài học rồi xóa/restart**.

### Xem version từng Pod

Thay vì gọi một load-balanced endpoint duy nhất, dùng truy cập được ủy quyền tới từng Pod/instance (qua internal service discovery hoặc port-forward được kiểm soát) và đọc:

```text
GET /api/v1/status/buildinfo
GET /api/v1/status/runtimeinfo
GET /api/v1/status/config
```

So với desired image digest và ConfigMap revision. Quyền xem config có thể chứa thông tin nội bộ nhạy cảm; áp dụng RBAC/TLS/auth và tránh dump full response ra chat công khai.

### Rolling upgrade và mixed versions

Trong một rollout thật, hai replicas có thể tạm thời mang hai phiên bản. Xác định **rollout window cho phép** theo SLO, đánh dấu deployment event và chỉ alert nếu skew kéo dài. Nếu một version xử lý rule file/feature flag khác, cần kiểm thử compatibility trước cutover.

## 36. Runbook chẩn đoán reload/config/version

### Bảng triệu chứng và hành động đầu tiên

| Triệu chứng | Nguyên nhân khả dĩ | Xác minh đầu tiên |
| --- | --- | --- |
| Prometheus process không khởi động | Startup YAML/rules invalid, permission/flag lỗi | Logs, `promtool check config`, file path |
| `/-/ready` 200, reload metric 0 | Failed reload, old config còn chạy | Logs + `status/config` |
| `/-/ready` 200, reload metric 1, job mới không có | Job không nằm trong active config hoặc SD drop | `status/config`, `/targets`, `/service-discovery` |
| `status/config` khác file Git | File mount chưa cập nhật hoặc chưa reload | Đúng path, revision, controller logs |
| `status/config` giống desired, `up=0` | Network/exporter/TLS/auth scrape lỗi | Targets last error và exporter |
| `/api/v1/rules` thiếu group | Rule file path/syntax/mount | `rule_files`, `promtool check rules` |
| `/api/v1/rules` có nhưng không có output | Input absent, eval chưa chạy/sai PromQL | Raw data, evaluation failures |
| `prometheus_build_info` vẫn version cũ | Chưa restart/rollout, query nhầm instance | Pod/image/process identity |
| `prometheus_build_info` có hai versions | Rolling update hoặc drift | Instance list, rollout age, digest |
| `status/flags` khác manifest | Process chưa recreate hoặc manifest sai | Actual command/image/deployment |
| `process_start_time_seconds` thay mà version không thay | Process restart cùng binary | Pod events, OOM/restart causes |
| API tự trả 403/404 | Proxy/auth/path khác hoặc flag lifecycle tắt | HTTP route, auth, flags |
| `POST /-/reload` trả 404 | Lifecycle endpoint không bật/route blocked | `--web.enable-lifecycle`, proxy |
| `POST /-/reload` lỗi 5xx | Config/rules reload thất bại | Prometheus logs, promtool |
| Reload metric mất series | Self scrape bị lỗi hoặc target bị loại | External probe, `up`, SD inventory |
| Last successful reload timestamp rất cũ | Có thể bình thường nếu không deploy | So desired revision/change ticket |
| Last reload timestamp rất mới nhưng job vẫn cũ | Reload lại file cũ | Active config + mounted file + Git |
| Grafana báo version cũ | Datasource/remote query cache/replica | Query trực tiếp từng instance |
| Alert config failure không firing | `for` chưa đạt, rule self down, Alertmanager chưa nối | `/rules`, `/alerts`, external monitor |

### Bước 1 — Xác nhận endpoint và process identity

Xác định `cluster,environment,instance,pod,revision`. Nếu đang gọi load balancer, pin endpoint của đúng replica. Kiểm tra `/-/ready` và `buildinfo` để xác nhận đúng binary; **không bắt đầu bằng cách chỉnh YAML** khi có thể đang hỏi nhầm server.

### Bước 2 — Đối chiếu desired và mounted

Lấy desired config từ Git/deployment controller, rồi xem process `--config.file` thực tế trỏ file nào. Kiểm tra tệp đó có được mount đúng, quyền đọc, symbolic link/projected volume và config-reloader controller; không giả định YAML trên laptop giống YAML trong Pod.

### Bước 3 — Kiểm tra preflight

Chạy `promtool check config` và `check rules` bằng version phù hợp. Nếu lỗi, dừng rollout hoặc rollback config file theo quy trình; không thử gửi reload nhiều lần với cùng YAML invalid.

### Bước 4 — Xác nhận runtime

Đọc `prometheus_config_last_reload_successful`, timestamp, `status/runtimeinfo` và `status/config`. Tách ba kết luận:

- **Reload 0:** lần thử cuối thất bại.
- **Reload 1 nhưng old active YAML:** chưa nạp desired revision hoặc reload lại file cũ.
- **Reload 1 và active YAML mới:** cấu hình được nạp; tiếp tục kiểm tra behavior.

### Bước 5 — Kiểm tra tác động lên targets và rules

Trong Prometheus UI/HTTP API, kiểm tra:

```text
GET /api/v1/targets
GET /api/v1/rules
GET /api/v1/alerts
GET /api/v1/status/config
```

So expected jobs, instance labels và `up`/sample counts. Đối với rules, xác minh expression, evaluation failures và nguồn metrics đã hiện diện.

### Bước 6 — Kiểm tra phiên bản và flags

So `prometheus_build_info.version/revision` và `status/buildinfo` với desired image digest; so `status/flags` với manifest. Nếu cần đổi binary/flags, thực hiện restart/rollout phù hợp thay vì gửi `/-/reload`.

### Bước 7 — Khôi phục và giảm tác động

Với config lỗi, sửa/rollback tới version đã validate, reload có kiểm soát và theo dõi metric về 1. Nếu partial rollout, xem HA replica healthy còn phục vụ hay không; không xóa WAL/TSDB hoặc kill all replicas để sửa một lỗi YAML.

### Bước 8 — Đóng incident

Ghi root cause, thời gian thay đổi, failed/successful reload events, config revision, running version, affected targets/rules và khoảng observability bị thiếu. Thêm CI test hoặc controller reconciliation check để ngăn tái phát. Không log nguyên config secrets.

## 37. Quy trình phát hành config và binary không gián đoạn giám sát

Một quy trình khả thi:

1. **Review:** diffs và mục tiêu thay đổi rõ ràng; phân nhóm YAML/rules vs process flags vs binary upgrade.
2. **CI preflight:** `promtool check config`, `promtool check rules` và tests phù hợp feature/version.
3. **Canary:** deploy lên một instance/cluster thử nghiệm, đảm bảo target/rule coverage và security.
4. **Apply:** update mount/file rồi reload, hoặc rollout Pods/binary khi flags/image thay đổi.
5. **Observe:** `reload_success`, lastConfigTime, buildinfo, runtime/start time, active config, targets và rules.
6. **Check parity:** so HA replica behavior, version skew, rules consistency và sample availability.
7. **Rollback:** có config/image đã kiểm thử; nếu config invalid thì quay về bản tốt, không rollback toàn bộ khi chỉ một scrape job mới sai.
8. **Audit:** lưu change ticket/commit/desired image digest và kết quả từng instance vào hệ audit đã phân quyền.

### SLO vận hành nên dựa trên sự kiện thay đổi

Thay vì đặt alarm “không reload trong 24 giờ”, nên kiểm tra **mỗi sự kiện deploy**:

- `T0`: desired revision đã được phát hành.
- `T1`: file mount đã cập nhật ở expected replicas.
- `T2`: reload success/active revision đã xác minh.
- `T3`: targets/rules có behavior mới, query data ổn định.

Ví dụ có policy “mọi replica phải đạt `T3` trong rollout window 10 phút” thì alert có ý nghĩa hơn chỉ kiểm tra timestamp. Khoảng 10 phút là **giả định minh họa**, chỉnh theo SLO và quy mô thực tế.

### Nhãn/metric version của riêng config phải có nguồn tin

`prometheus_build_info` là version của **binary**, không phải Git revision của `prometheus.yml`. Muốn xác nhận config revision, liên kết GitOps release audit với API `status/config` hoặc cung cấp một metric inventory đáng tin cậy có cardinality thấp. **Không** đưa raw config YAML/credentials vào metric labels, alerts hoặc dashboards.

## 38. Bài tập thực hành và đáp án

Các bài tập tập trung vào việc **khẳng định đúng những gì đã được kiểm chứng** và xác định giới hạn của từng tín hiệu. Các values, revisions và endpoints nếu không chỉ rõ đều là dữ liệu giả lập.

### Bài 1 — Metric nào báo kết quả lần reload gần nhất?

Một Prometheus process chạy được, nhưng mới thử nạp config sai. Metric nào trực tiếp nhất?

**Đáp án:** `prometheus_config_last_reload_successful`. Giá trị `0` nghĩa là lần thử reload gần nhất thất bại, `1` là thành công. Không dùng `up` hoặc `/-/ready` thay thế.

### Bài 2 — Metric timestamp trả thời điểm nào?

Sau một lần reload thất bại lúc 09:30, `prometheus_config_last_reload_success_timestamp_seconds` vẫn tương ứng 09:00. Tại sao?

**Đáp án:** metric lưu **thời điểm lần nạp thành công gần nhất**. Lần thử lỗi không phải lần nạp thành công, nên mốc cũ vẫn giữ.

### Bài 3 — Cách tính age

Viết PromQL trả số giây kể từ lần nạp config thành công gần nhất.

**Đáp án:**

```promql
time() - prometheus_config_last_reload_success_timestamp_seconds
```

Nhớ rằng mốc cũ không tự đồng nghĩa lỗi khi không có thay đổi cấu hình dự kiến.

### Bài 4 — Age 30 ngày có phải incident?

Prometheus reload success 1 và lần thành công cách đây 30 ngày, không có release nào trong tháng. Có nên tự alert critical?

**Đáp án:** **không mặc định**. Nếu không có thay đổi desired config, không reload 30 ngày có thể bình thường. Đặt cảnh báo dựa trên **expected rollout/revision và deadline**, không chỉ age.

### Bài 5 — Phân biệt health với reload

`/-/healthy` và `/-/ready` trả HTTP 200, nhưng `prometheus_config_last_reload_successful=0`. Có mâu thuẫn không?

**Đáp án:** **không**. Process còn healthy/ready trong khi **cấu hình mới bị từ chối**, thường tiếp tục chạy config cũ.

### Bài 6 — Preflight trước reload

Muốn kiểm tra Prometheus YAML đang sửa bằng binary phù hợp trước deployment, dùng lệnh gì?

**Đáp án:** `promtool check config path/to/prometheus.yml`; rule file có thể kiểm tra với `promtool check rules path/to/rules.yml`. Phải dùng promtool version tương thích với server mục tiêu.

### Bài 7 — Config validation có kiểm tra network không?

`promtool check config` PASS. Điều đó có bảo đảm target `payments:8080` sẽ `up=1` không?

**Đáp án:** **không**. Validation không đảm bảo DNS, network/TLS/auth/exporter hoặc relabeling. Cần `/targets`, `up` và scrape logs sau reload.

### Bài 8 — API config active

Endpoint nào cho biết YAML cấu hình Prometheus process **đã nạp**?

**Đáp án:** `GET /api/v1/status/config`. Trường `data.yaml` là YAML serialized thành JSON string; comments/format không bảo đảm giống file raw.

### Bài 9 — Có nên so SHA256 Git file với `status/config`?

Hash raw byte khác nhau nhưng các fields có vẻ giống. Có đủ cơ sở tuyên bố config drift không?

**Đáp án:** **chưa**. API có thể serialize YAML khác whitespace/default/comments. Cần semantic comparison/marker có kiểm soát và kiểm tra file mount thực tế.

### Bài 10 — Runtime fields

Trong `/api/v1/status/runtimeinfo`, hai fields nào phản ánh reload outcome và thời điểm nạp thành công?

**Đáp án:** `reloadConfigSuccess` và `lastConfigTime`. `startTime` là mốc khởi động process, không phải mốc nạp mọi thay đổi.

### Bài 11 — Build version

`prometheus_build_info{version="3.5.0"} 1` có nghĩa job scrape configuration version nào?

**Đáp án:** nhãn `version` mô tả **Prometheus binary build**, không phải Git commit/version của `prometheus.yml` hoặc exporter.

### Bài 12 — Vì sao phải xem revision?

Hai instances có cùng `version` nhưng khác `revision`. Có thể coi giống hệt nhau không?

**Đáp án:** **không chắc**. Cần đối chiếu build metadata/image digest và rollout policy. Version string không luôn mô tả binary bit-for-bit.

### Bài 13 — API về process flags

Vừa sửa `--storage.tsdb.retention.time` trong Compose nhưng chỉ POST reload. Cần endpoint nào để thấy flags đang chạy và bước nào để áp dụng?

**Đáp án:** `GET /api/v1/status/flags`; đổi process flags cần **restart/recreate/rollout process**, không chỉ reload YAML.

### Bài 14 — Reload có nâng Prometheus từ 3.5 lên 3.6 không?

Một team đổi image trong Git rồi POST `/-/reload`, `prometheus_build_info` vẫn là version cũ. Lý do?

**Đáp án:** reload chỉ nạp config/rules đã được process hỗ trợ; **binary upgrade cần thay process/container/pod**. Kiểm tra deployment/image digest và buildinfo trên từng instance.

### Bài 15 — HTTP reload cần flag gì?

`POST /-/reload` trả 404 trong môi trường không có proxy lạ. Prometheus yêu cầu điều kiện startup nào?

**Đáp án:** `--web.enable-lifecycle`. Mặc định tắt; mở flag cũng có bề mặt quản lý như `/-/quit`, nên không bật công khai.

### Bài 16 — Có thể reload mà không mở HTTP lifecycle?

Trên một máy Linux có quyền quản trị process, dùng tín hiệu gì?

**Đáp án:** **SIGHUP** gửi tới đúng Prometheus process. Nó không thay binary flags hay restart; cần xác minh logs/reload metrics/API sau signal.

### Bài 17 — Lab baseline

Trong config lab ban đầu, `up{job="demo-exporter",config_stage="baseline"}` nên là bao nhiêu?

**Đáp án:** `1` sau khi exporter ready và scrape thành công. Nếu rỗng/ngắn hạn bằng 0, kiểm tra target và thời điểm startup.

### Bài 18 — Lab valid reload

Sau đổi `config_stage: baseline` thành `updated` và reload thành công, ba bằng chứng nào quan trọng?

**Đáp án:** `reload_success=1`, `status/config` có `updated`, và `up/demo_reload_queue_depth` có label `config_stage="updated"` sau các lần scrape. Build version không cần đổi.

### Bài 19 — Vì sao series baseline còn trong query_range?

Đã đổi target label sang `updated` mà query lịch sử vẫn thấy `baseline`. Có phải rollback fail?

**Đáp án:** **không**. Old labelset/series vẫn tồn tại trong **historical TSDB** tới retention/lifecycle. Instant query và range query có thời điểm/ý nghĩa khác nhau.

### Bài 20 — Lab config invalid

`scrape_interval: deliberately-not-a-duration` có khiến Prometheus tự trở về config mặc định không?

**Đáp án:** **không**. Config reload invalid bị từ chối, **active config hợp lệ trước đó** thường tiếp tục được dùng; phải kiểm tra `status/config` và logs.

### Bài 21 — Alert không firing ngay

Rule `PrometheusConfigReloadFailedLab` có `for: 1m`. Bạn sửa config lỗi rồi sửa lại sau 10 giây, không thấy alert firing. Có nghĩa test sai không?

**Đáp án:** **không nhất thiết**. Condition không tồn tại đủ một phút, hơn nữa self scrape/evaluation có thể không bắt được trạng thái lỗi quá ngắn. Kiểm tra HTTP reload result, logs và runtime API.

### Bài 22 — Last attempt metric không có history đầy đủ

Reload lỗi rồi sửa thành công trước scrape tiếp theo. Liệu query trên `prometheus_config_last_reload_successful` luôn có một mẫu 0?

**Đáp án:** **không**. Gauge chỉ phản ánh trạng thái hiện thời ở mỗi lần scrape. Incident audit cần logs/change events riêng, không coi series này là event log của mọi lần thử.

### Bài 23 — Prometheus tự alert khi process down?

Một Prometheus tự scrape và tự evaluate alert `up{job="prometheus-self"}==0`. Khi chính process chết, alert có gửi chắc chắn không?

**Đáp án:** **không**. Process đã chết thì self rule evaluator cũng ngừng. Cần monitoring bên ngoài/HA ruler và danh sách expected endpoints.

### Bài 24 — Mất một replica khỏi discovery

Prometheus quản lý còn scrape được 2 trong 3 replicas, replica thứ ba biến mất khỏi discovery. `absent(prometheus_build_info{job="prometheus-self"})` có phát hiện replica thứ ba không?

**Đáp án:** **không**. Selector vẫn có series của hai replicas, nên `absent` không phát hiện **một instance riêng** bị mất. Cần expected replica inventory và so với observed series/targets.

### Bài 25 — Mixed versions trong một cluster

Trong cluster A, hai replicas có versions `3.5.0` và `3.6.0`. Viết PromQL đếm số phiên bản distinct theo cluster.

**Đáp án:**

```promql
count by (cluster) (
  count by (cluster, version) (
    prometheus_build_info{job="prometheus-self"}
  )
)
```

Kỳ vọng cluster A trả `2` nếu series có cluster labels đúng. Đây chưa tự nói skew có vượt rollout window hay không.

### Bài 26 — Image manifest mới nhưng buildinfo cũ

Helm values đã đổi tag nhưng `prometheus_build_info` ở một Pod vẫn bản cũ. Cần kiểm tra gì?

**Đáp án:** rollout status/Pod identity, actual container image ID/digest, image pull policy, replica endpoint, process start time và buildinfo; không chỉ reload YAML.

### Bài 27 — ConfigMap subPath

ConfigMap mới đã được apply, nhưng file Prometheus mount bằng `subPath` không đổi. Lỗi PromQL hay lỗi deployment?

**Đáp án:** là vấn đề **volume delivery/deployment**. Kiểm tra mount strategy và config reloader/rollout controller; không sửa PromQL khi process chưa nhận file mới.

### Bài 28 — Rule syntax đã pass, output vẫn rỗng

`promtool check rules` và reload success PASS, nhưng `job:demo_reload_probe:rate1m` chưa có. Cần điều tra gì?

**Đáp án:** group có trong `/rules` không, evaluation interval đã tới chưa, Counter raw có ít nhất hai samples trong range không, labels/expr có khớp không, evaluation failures. Syntax pass không đồng nghĩa data/behavior pass.

### Bài 29 — Thông tin nào nên tránh đưa vào metrics inventory?

Để theo dõi config revision, có nên tạo `config_yaml_info{yaml="full YAML with credentials"} 1`?

**Đáp án:** **không**. Vừa high-cardinality vừa rò rỉ config/secrets qua query/TSDB/remote write. Dùng **revision ID ổn định, cardinality thấp** từ trusted deploy source và API kiểm chứng active riêng.

### Bài 30 — Chứng minh release hoàn thành

Hãy nêu các kiểm tra tối thiểu sau khi triển khai Prometheus config và binary vào HA cluster.

**Đáp án:** (1) Desired Git/config và image digest được xác nhận; (2) `promtool` config/rules PASS; (3) file mounts đúng; (4) mỗi replica `reload_success=1` và `status/config` đúng desired; (5) `buildinfo`/`process_start_time_seconds`/`flags` phản ánh binary/flags mong muốn; (6) targets, samples và rules hoạt động; (7) expected replicas đầy đủ và mixed-version chỉ trong rollout window; (8) external monitoring/alerts/audit logs có đường hoạt động độc lập.

## 39. Checklist triển khai và giám sát cấu hình/phiên bản

### A. Thiết kế nguồn bằng chứng

- [ ] Có phân biệt **Git desired**, **on-disk config**, **active config**, **observed behavior** và **running binary**.
- [ ] Có release/change identifier từ deployment system đáng tin cậy, không bịa marker từ timestamp.
- [ ] Config/rules có owner, review, rollback version và môi trường áp dụng rõ.
- [ ] Không coi file Git đã merge tương đương Prometheus đã reload.
- [ ] Không coi `/-/healthy` hoặc `/-/ready` 200 là cam kết reload thành công.
- [ ] Một Grafana datasource không che mất instance khác do LB/cache/selector.
- [ ] Expected fleet/replica inventory được duy trì ngoài series hiện có.
- [ ] Mỗi endpoint được định danh đúng bằng `cluster,environment,instance` và triển khai revision.

### B. Trước khi triển khai

- [ ] Dùng `promtool check config` trên đúng version mục tiêu.
- [ ] Dùng `promtool check rules` khi thay alerting/recording rules.
- [ ] Không có duplicate scrape job names, invalid durations, sai YAML types hay thiếu file rule.
- [ ] Xác minh paths/permissions của config và rule files trong container/Pod.
- [ ] Review target discovery, relabeling và tác động label/metric cardinality.
- [ ] Kiểm tra rules có nguồn metrics và đúng threshold, không chỉ syntax hợp lệ.
- [ ] Thay đổi process flags được phân loại là **restart/recreate/rollout**, không chỉ reload.
- [ ] Thay image được đánh giá release notes, storage/query compatibility và rollback.
- [ ] Endpoint lifecycle chỉ bật khi có cơ chế auth/network isolation phù hợp.
- [ ] Canary và rollback plan đã được thử trên staging hoặc môi trường độc lập.

### C. Quan sát kết quả reload

- [ ] `prometheus_config_last_reload_successful` có mặt và mang đúng `job/instance`.
- [ ] Gauge success=0 được alert và điều tra; Gauge missing khác trạng thái 0.
- [ ] `prometheus_config_last_reload_success_timestamp_seconds` được hiển thị đúng Unix timestamp.
- [ ] Biết timestamp này là **lần thành công gần nhất**, không phải lần thử thất bại gần nhất.
- [ ] Không alert “lâu không reload” trừ khi có policy expected cadence.
- [ ] Logs/HTTP audit ghi sự kiện reload (có redaction), vì một failure ngắn có thể không được scrape.
- [ ] `runtimeinfo.reloadConfigSuccess` và `lastConfigTime` được đối chiếu khi điều tra.
- [ ] `status/config` được đọc từ đúng replica và so semantic fields quan trọng với desired config.
- [ ] ConfigMap/projected volumes/reloader state không bị bỏ qua trong GitOps audit.
- [ ] Khi reload lỗi, active config cũ được xác nhận và rollback/fix an toàn.

### D. Quan sát version và process

- [ ] `prometheus_build_info` được scrape, có `version` và `revision` khi image cung cấp.
- [ ] `/api/v1/status/buildinfo` khớp running binary của đúng endpoint.
- [ ] `/api/v1/status/flags` khớp flags đã áp dụng sau restart.
- [ ] `process_start_time_seconds` được dùng để nhận biết restart, không nhầm reload.
- [ ] Image digest/running container IDs được kiểm tra tại orchestrator.
- [ ] Version skew trong HA cluster được cho phép có thời hạn rollout rồi phải hội tụ.
- [ ] Không dùng `max(version)` trên string label để chọn “version mới nhất”.
- [ ] Không coi version label giống nhau là đủ khẳng định revision/image digest giống nhau.
- [ ] Không tăng cardinality bằng cách gắn mỗi Git SHA vào mọi business metric.
- [ ] Có sự kiện release/Pod restart được hiển thị trên dashboard hoặc audit system.

### E. Xác minh tác động tới metrics/rules

- [ ] Job/targets mới xuất hiện trong `/api/v1/targets`, labels đúng.
- [ ] `up` và scrape errors được kiểm tra, nhưng hiểu có thể thiếu target hoàn toàn.
- [ ] Config reload success=1 **không được** thay bằng giả định tất cả targets đều UP.
- [ ] Rule group mới hiển thị trong `/api/v1/rules`.
- [ ] Recording rules có output đúng và Alerting rules có state/evaluation đúng.
- [ ] Rule evaluation failures được monitor riêng với config reload failures.
- [ ] Khi đổi labels, kiểm tra old/new series và staleness/retention; không nhầm với mất data.
- [ ] Không tự xóa TSDB/WAL để xử lý lỗi nạp cấu hình.
- [ ] Observability query có đường drill-down tới correct instance và active status.
- [ ] Rollout không để một vùng/cluster mất mọi replicas hoặc local critical alerts.

### F. Tự giám sát và bảo mật

- [ ] Có external monitoring/HA ruler nhận biết process down và replica biến mất.
- [ ] External monitoring có danh sách expected endpoints, không chỉ `absent` trên selector chung.
- [ ] Alertmanager/notification path không phụ thuộc vào đúng instance hỏng.
- [ ] Query logs, status/config và flags API chỉ được đọc theo quyền thích hợp.
- [ ] `--web.enable-lifecycle` không mở không kiểm soát ra public network.
- [ ] Authentication/TLS/service accounts có quyền tối thiểu.
- [ ] Không in raw config/secrets hoặc credentials vào metrics labels/audit public.
- [ ] Có timeout/rollback policy nếu config không đạt convergence.
- [ ] Thực hiện canary/failure injection **chỉ trong lab hoặc staging được phép**.
- [ ] Runbook của on-call phân biệt startup, failed reload, SD/scrape, rules và binary mismatch.

### G. Kết quả lab cần thu được

- [ ] `docker compose config` và `promtool check config/rules` pass ở baseline.
- [ ] `prometheus_build_info` và `status/buildinfo` trả thông tin chạy thật.
- [ ] `prometheus_config_last_reload_successful=1` khi start config hợp lệ.
- [ ] `status/config` ban đầu có `config_stage: baseline`.
- [ ] Sau valid reload, loaded config có `config_stage: updated` và `up`/Gauge tương ứng.
- [ ] `process_start_time_seconds` và `buildinfo.version` không đổi chỉ vì reload.
- [ ] Với invalid duration, `promtool` fail và **chỉ trong lab** reload API trả lỗi.
- [ ] Sau failed reload, success gauge=0 và active config vẫn là bản hợp lệ trước đó.
- [ ] Sau restore/reload, success gauge trở lại 1 và timestamp success cập nhật.
- [ ] `/rules` hiển thị rule group; không coi recording rule rỗng vài giây đầu là config fail.
- [ ] Không claim production HA/upgrade test đã chạy vì Compose có một Prometheus.
- [ ] Không xóa volumes production hoặc bật HTTP management API công khai.

## 40. Tài liệu chính thức, dừng lab và tổng kết

### Tài liệu Prometheus về config và reload

- **Configuration:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/ — phân biệt command-line flags và YAML config, SIGHUP và reload.
- **Management API:** https://prometheus.io/docs/prometheus/latest/management_api/ — `/-/healthy`, `/-/ready`, `/-/reload` và quyền enable lifecycle.
- **HTTP API:** https://prometheus.io/docs/prometheus/latest/querying/api/ — `/api/v1/status/config`, `status/flags`, `status/runtimeinfo`, `status/buildinfo`, targets/rules.
- **Getting started / reloading config:** https://prometheus.io/docs/prometheus/latest/getting_started/ — quy trình signal reload trên môi trường POSIX.
- **Security Model:** https://prometheus.io/docs/operating/security/ — những endpoint HTTP cần giới hạn, rủi ro lifecycle/admin APIs.
- **HTTPS and Authentication:** https://prometheus.io/docs/prometheus/latest/configuration/https/ — bảo vệ web/API bằng TLS/Basic Auth.
- **Recording Rules:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/ — nạp và kiểm tra rule files.
- **Alerting Rules:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/ — `for`, labels/annotations, rule evaluation.
- **Querying Basics:** https://prometheus.io/docs/prometheus/latest/querying/basics/ — vector selectors, lookback, staleness và evaluation.
- **PromQL Functions:** https://prometheus.io/docs/prometheus/latest/querying/functions/ — `time`, `timestamp`, `changes`, `absent_over_time`.
- **Prometheus Query Log:** https://prometheus.io/docs/guides/query-log/ — query log enablement, related metrics và rủi ro logging.

### Nguồn triển khai/mixin

- **Prometheus mixin alerts (source code):** https://github.com/prometheus/prometheus/blob/main/documentation/prometheus-mixin/alerts.libsonnet — tham khảo pattern cảnh báo configuration failures.
- **Kubernetes ConfigMaps:** https://kubernetes.io/docs/concepts/configuration/configmap/ — cách cập nhật ConfigMap và hạn chế của mounted files/`subPath`.
- **Kubernetes volumes, subPath:** https://kubernetes.io/docs/concepts/storage/volumes/#using-subpath — semantics mount, đặc biệt khi update data.
- **Prometheus Operator documentation:** https://prometheus-operator.dev/docs/ — reconciliation của Prometheus/PrometheusRule và các tài nguyên liên quan.
- **Grafana Prometheus data source:** https://grafana.com/docs/grafana/latest/datasources/prometheus/ — dashboard/query PromQL từ đúng datasource.

### Tính tương thích theo phiên bản

Các docs `latest` có thể mô tả trường/flag khác với Prometheus bạn đang chạy. Trước khi sao chép snippet:

1. Đọc `/api/v1/status/buildinfo` hoặc `prometheus_build_info` để xác định **version/revision thực tế**.
2. Kiểm tra `prometheus --help` và `promtool` theo **cùng phiên bản** để xác định flags/schema.
3. Kiểm tra `/api/v1/status/runtimeinfo` trên version đích: properties có thể thay đổi giữa các releases.
4. Kiểm tra rules/alerts/PromQL behavior trên staging; cùng syntax nhưng labelsets và data availability có thể khác.
5. Kiểm soát authorization trước khi cho CI/controller gọi `/-/reload` hoặc đọc full config.

**Lưu ý riêng:** `prometheus_config_last_reload_successful` và timestamp thuộc self metrics của process; không phải một event ledger vĩnh viễn. `prometheus_build_info` là thông tin **binary**, không phải Git revision của file cấu hình. Những giới hạn này quyết định cách thiết kế dashboard, release audit và incident response.

### Kết thúc lab

Khi hoàn thành các phép thử, tại thư mục `prometheus-config-observability-lab`:

```bash
docker compose down
```

Lệnh này dừng containers và network nhưng mặc định **giữ named volume** `prometheus-data`. Muốn thực hành lại sạch hoàn toàn, dùng **Compose project mới** hoặc cleanup **chỉ volumes thuộc lab đã xác minh ownership**. Không dùng `docker compose down --volumes` hoặc xóa TSDB/WAL với production/shared project. Nếu file lab `config/prometheus.yml` vẫn ở trạng thái invalid, hãy **khôi phục bản tốt** trước khi chạy lại; process khởi động mới với config invalid có thể không lên được để bạn quan sát reload metric.

### Mười nguyên tắc cần nhớ

1. **Config mong muốn trong Git khác file đang mount, khác active config và khác behavior.**
2. **`prometheus_config_last_reload_successful` là kết quả của lần thử nạp gần nhất**, không phải một log lịch sử mọi lần thử.
3. **Timestamp reload thành công không thay đổi vì một lần thử thất bại**, và không có reload mới nhiều ngày có thể bình thường.
4. **`/-/healthy`/`/-/ready` 200 không chứng minh YAML vừa sửa đã được áp dụng.**
5. **`promtool check config/rules` là preflight**, không thay bằng chứng `status/config`, targets và rules sau runtime reload.
6. **`status/config` cho active YAML**, `status/runtimeinfo` cho trạng thái reload/process, `status/flags` cho startup flags.
7. **`prometheus_build_info`/`status/buildinfo` cho running binary version/revision**, không cho config Git commit.
8. **Đổi YAML/rules có thể reload; đổi binary/process flags cần restart/rollout** theo deployment policy.
9. **HA version skew, missing replica và source self-down cần external monitoring**; một Prometheus đã chết không thể tự chạy alert rule.
10. **Reload thành công là điểm bắt đầu hậu kiểm**, không phải kết thúc: xác minh targets, rules, labelsets, sample freshness và rollback.

**Kết luận:** **Theo dõi kết quả nạp cấu hình và phiên bản đang chạy** là một phần thiết yếu của tự giám sát Prometheus. Một quy trình đáng tin cậy kết hợp **promtool trước triển khai**, **`prometheus_config_last_reload_successful` cùng timestamp** để phát hiện reload lỗi, **`/api/v1/status/config`** để xem cấu hình đã áp dụng, **`prometheus_build_info`/`status/buildinfo` và `status/flags`** để xác minh binary và startup parameters, cuối cùng là **Targets/Rules/PromQL** để kiểm tra tác động thực tế. Không dùng riêng readiness, file Git, reload timestamp hoặc dashboard “xanh” làm chứng cứ mọi thay đổi đã tới đúng tất cả replicas. Khi process chết, reload thất bại hoặc rollout dở dang, **external monitoring, release audit, phân quyền API và rollback có kiểm soát** giúp đội vận hành nhận biết sự khác biệt giữa **ý định cấu hình** và **trạng thái thực tế** trước khi một lỗi nhỏ trở thành khoảng mù quan sát toàn hệ thống.
