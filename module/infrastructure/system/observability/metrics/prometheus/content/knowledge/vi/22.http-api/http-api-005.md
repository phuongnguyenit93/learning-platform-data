# Đọc trạng thái targets, service discovery, rules và alerts qua Prometheus HTTP API

## 1. Bài toán vận hành: vì sao Grafana không thấy metric mới?

Một nhóm vừa triển khai thêm ba replicas cho dịch vụ checkout. Kubernetes xác nhận Pods đang Running nhưng dashboard Grafana vẫn thiếu một số series. Trên Prometheus, một target hiện “Down”, một target khác hoàn toàn không xuất hiện trong danh sách đang scrape. Cùng lúc, alert `CheckoutTargetDown` không firing dù người vận hành thấy sự cố.

Để điều tra, cần trả lời **bốn câu hỏi khác nhau**:

1. **Targets:** Prometheus đang scrape những địa chỉ nào, lần scrape gần nhất thành công không?
2. **Service discovery:** Các đối tượng nào đã được khám phá, và chúng có bị `relabel_configs` loại bỏ hay đổi labels không?
3. **Rules:** Prometheus có nạp đúng recording/alerting rules không, nhóm quy tắc có đánh giá thành công không?
4. **Alerts:** Điều kiện của alert rule đã tạo một alert instance ở trạng thái `pending` hoặc `firing` chưa?

Prometheus cung cấp HTTP API phục vụ đọc trạng thái hoạt động. Biết sử dụng API giúp khoanh vùng nhanh giữa **discovery → relabeling → scraping → TSDB → rule evaluation → alerting**, thay vì xem mỗi biểu đồ `up` và đoán nguyên nhân.

Bài học thuộc chương **HTTP API**, trong module `OBSERVABILITY_METRICS_PROMETHEUS` về vận hành Prometheus từ scrape, discovery, relabeling, PromQL, nhãn, recording/alerting rules, TSDB, Grafana tới hiệu năng/cardinality. Trọng tâm của bài là **đọc trạng thái vận hành**, không phải ghi/xóa metrics hay gọi các API quản trị thay đổi cấu hình.

### Mục tiêu học tập

Sau bài, bạn có thể:

- Gọi các endpoint `/api/v1/targets`, `/api/v1/rules`, `/api/v1/alerts` và đọc JSON trả về.
- Phân biệt `activeTargets` và `droppedTargets`, `discoveredLabels` và `labels`, `health` và `up`.
- Chẩn đoán target mất ở lớp service discovery, target bị drop do relabeling và target scrape thất bại.
- Sử dụng filter `state`, `scrapePool` và những filter rules phù hợp, tránh lấy toàn bộ dữ liệu không cần thiết.
- Đọc rule groups, loại recording/alerting, `health`, `query`, `duration` và các alert instances đi kèm.
- Phân biệt alerts `pending`, `firing`, rule `inactive` và tình trạng đã gửi notification tới Alertmanager.
- Dùng `/api/v1/status/config`, `/api/v1/status/runtimeinfo`, `/api/v1/alertmanagers` và metric queries để đối chiếu.
- Viết các bước kiểm tra với `curl`, `jq`, Python standard library, có xử lý lỗi HTTP/JSON.
- Xây lab kiểm chứng một active target bị Down, một discovered target bị drop và một alert firing.
- Áp dụng bảo mật, giới hạn quyền đọc, tránh lộ địa chỉ nội bộ và không nhầm API trạng thái với API quản trị.

## 2. Bản đồ luồng dữ liệu và nơi mỗi API quan sát

```mermaid
flowchart LR
    SD["Service discovery<br/>static/file/Kubernetes/Consul"] --> TL["Discovered targets<br/>discoveredLabels"]
    TL --> RL["Target relabeling<br/>keep/drop/replace"]
    RL -->|"Giữ"| AT["Active scrape targets<br/>health/lastScrape"]
    RL -->|"Drop"| DT["Dropped targets"]
    AT --> SC["Scrape + ingest"]
    SC --> TS["TSDB + PromQL"]
    TS --> RG["Recording & alerting rules"]
    RG --> AL["Pending / Firing alerts"]
    AL --> AM["Alertmanager routes/notifications"]

    TAPI["GET /api/v1/targets"] -.-> AT
    TAPI -.-> DT
    RAPI["GET /api/v1/rules"] -.-> RG
    AAPI["GET /api/v1/alerts"] -.-> AL
```

Cùng một sự cố sẽ có biểu hiện khác nhau ở mỗi tầng:

| Hiện tượng | API cần ưu tiên | Điều quan trọng |
| --- | --- | --- |
| Target có trong hệ thống nhưng scrape timeout | `/api/v1/targets?state=active` | `health="down"`, `lastError`, `scrapeUrl` |
| Target bị cấu hình relabel drop | `/api/v1/targets?state=dropped` | `discoveredLabels`, `scrapePool` |
| Target không có ở cả active và dropped | `/api/v1/targets` + config/discovery source | Có thể chưa từng được discover hoặc dữ liệu dropped bị giới hạn |
| Metric không xuất hiện dù target up | Targets + `/api/v1/targets/metadata` + `/api/v1/query` | Kiểm tra exporter, metric relabel, tên metric |
| Rule file mới không thấy | `/api/v1/rules` + `/api/v1/status/config` | Rule đã được nạp, reload thành công hay chưa? |
| Alert expression đúng nhưng chưa page | `/api/v1/rules?type=alert`, `/api/v1/alerts` | `pending` chưa đủ `for`, hoặc alert chưa có instance |
| Prometheus firing nhưng không gửi notification | `/api/v1/alertmanagers` + Alertmanager riêng | Phân biệt tạo alert và delivery |

**Không có API đơn lẻ chứng minh toàn bộ pipeline khỏe.** Hãy nối các bằng chứng theo đúng đường đi của dữ liệu.

## 3. Địa chỉ API, các tiền đề và giới hạn truy cập

HTTP API ổn định chính của Prometheus nằm dưới:

```text
http://127.0.0.1:9090/api/v1
```

`127.0.0.1:9090` chỉ là địa chỉ **ví dụ khi truy cập ngay trên host hoặc network namespace chạy Prometheus**. Trong Docker hoặc Kubernetes, `localhost` từ máy khách không phải localhost của Pod Prometheus. Thay bằng URL thực tế có quyền truy cập.

Trước khi dùng, cần biết:

- Prometheus server version, build/revision và endpoint đã được proxy cho phép.
- Đường dẫn proxy prefix nếu Prometheus được reverse proxy dưới một subpath.
- Network/TLS/authentication policy; tránh truy cập trực tiếp dịch vụ production ngoài kênh được cấp phép.
- Có phải **Prometheus server** đang chạy rules và alerting không, hay một agent/query frontend có tập chức năng khác?
- Hệ thống HA có một hay nhiều Prometheus replicas; mỗi server giữ trạng thái scrape/rule riêng.
- Khi so sánh bằng API và Grafana, bạn có đang truy vấn cùng server/cluster/datasource không?

### 3.1. Kiểm tra server trước

```bash
curl -fsS http://127.0.0.1:9090/-/healthy
curl -fsS http://127.0.0.1:9090/-/ready
```

Đây là các endpoint **management health/readiness**, không phải JSON `/api/v1`:

- `/-/healthy` giúp kiểm tra tiến trình Prometheus còn trả HTTP hay không.
- `/-/ready` trả HTTP thành công khi Prometheus sẵn sàng phục vụ truy vấn.
- Cả hai **không chứng minh** rằng tất cả scrape targets đều up, rules đang chạy đúng hoặc notifications đã gửi.

Sau đó kiểm tra API JSON:

```bash
curl -fsS http://127.0.0.1:9090/api/v1/status/buildinfo
```

API này trả build/version để biết phiên bản nào đang thực thi. Trước khi dùng tham số mới hoặc endpoint thử nghiệm, hãy đối chiếu tài liệu **đúng bản Prometheus**.

### 3.2. HTTP API không đồng nghĩa API của Alertmanager

Cần phân biệt:

| Server | Ví dụ endpoint | Vai trò |
| --- | --- | --- |
| Prometheus (thường 9090) | `GET /api/v1/targets` | Đọc danh sách scrape targets |
| Prometheus | `GET /api/v1/rules` | Đọc recording/alerting rules đã nạp |
| Prometheus | `GET /api/v1/alerts` | Đọc alert instances active trong Prometheus |
| Prometheus | `GET /api/v1/alertmanagers` | Xem Alertmanager endpoints mà Prometheus discover |
| Alertmanager (thường 9093) | `GET /api/v2/alerts` | Xem alerts do Alertmanager đang quản lý |
| Alertmanager | `GET /api/v2/status` | Thông tin trạng thái Alertmanager |

Những endpoint Alertmanager chỉ là **phần đối chiếu mở rộng**. `/api/v1/alerts` trên Prometheus **không** phải `/api/v2/alerts` của Alertmanager. Alertmanager API v1 cũ đã bị loại bỏ ở những phiên bản hiện đại; không sao chép ví dụ `POST /api/v1/alerts` của các tài liệu quá cũ.

## 4. Mẫu JSON chung và cách hiểu HTTP status

Một thành công điển hình:

```json
{
  "status": "success",
  "data": {
    "activeTargets": [],
    "droppedTargets": []
  }
}
```

Một lỗi API điển hình (nội dung minh họa):

```json
{
  "status": "error",
  "errorType": "bad_data",
  "error": "invalid parameter"
}
```

### 4.1. Những field ở envelope

| Field | Ý nghĩa |
| --- | --- |
| `status` | `"success"` hoặc `"error"` của API request |
| `data` | Payload thành công; đôi khi vẫn có dữ liệu phụ trong trường hợp lỗi |
| `errorType` | Loại lỗi khi `status="error"` |
| `error` | Thông báo lỗi khi `status="error"` |
| `warnings` | Các cảnh báo không nhất thiết làm thất bại request |
| `infos` | Thông tin bổ sung/annotations có thể hữu ích |

**`status="success"` chỉ nói API request thành công, không có nghĩa targets đang up.** JSON thành công vẫn có thể chứa `health="down"`, rule có `health="err"` hoặc alert firing.

### 4.2. HTTP status codes

| HTTP status | Ý nghĩa điển hình |
| --- | --- |
| `2xx` | API xử lý thành công |
| `400` | Tham số thiếu hoặc không hợp lệ |
| `422` | Biểu thức truy vấn không thực thi được (áp dụng ở các endpoint query) |
| `503` | Query timeout hoặc abort |
| `401/403` | Có thể từ reverse proxy/auth gateway, không phải logic của PromQL |
| `404` | URL/path sai, endpoint không có ở version đó, hoặc proxy route không đúng |
| `5xx` khác | Lỗi server/proxy; cần xem logs và tình trạng dịch vụ |

Trình tự kiểm tra **cả HTTP status và JSON `status`**, đừng chỉ kiểm tra response body không rỗng. Với `curl`, dùng `-f` hoặc `--fail-with-body` nếu curl version hỗ trợ; `curl -s` một mình có thể trông bình thường dù HTTP 500.

### 4.3. Các lệnh thực hành dễ đọc

Nếu có `jq`:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active' |
  jq '.data.activeTargets'
```

Nếu dùng Windows PowerShell 5.1, `curl` có thể là alias của `Invoke-WebRequest`. Có thể dùng `curl.exe` hoặc native PowerShell:

```powershell
$response = Invoke-RestMethod -Uri 'http://127.0.0.1:9090/api/v1/targets?state=active'
$response.data.activeTargets | Select-Object scrapePool, health, lastError
```

Đây là ví dụ truy vấn **read-only**. Không chạy trên production với số lượng requests lớn hoặc chu kỳ polling rất dày mà chưa đánh giá tải.

## 5. Đọc tất cả targets qua GET /api/v1/targets

Endpoint chính:

```http
GET /api/v1/targets
```

Lệnh:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets'
```

Response mẫu **rút gọn** (các values, thời gian chỉ để minh họa):

```json
{
  "status": "success",
  "data": {
    "activeTargets": [
      {
        "discoveredLabels": {
          "__address__": "10.0.0.12:9100",
          "__metrics_path__": "/metrics",
          "__scheme__": "http",
          "job": "node"
        },
        "labels": {
          "job": "node",
          "instance": "node-a"
        },
        "scrapePool": "node",
        "scrapeUrl": "http://10.0.0.12:9100/metrics",
        "lastError": "",
        "lastScrape": "2026-12-06T02:00:00Z",
        "lastScrapeDuration": 0.08,
        "health": "up",
        "scrapeInterval": "15s",
        "scrapeTimeout": "10s"
      }
    ],
    "droppedTargets": [
      {
        "discoveredLabels": {
          "__address__": "10.0.0.13:9100",
          "job": "node",
          "environment": "staging"
        },
        "scrapePool": "node"
      }
    ]
  }
}
```

Payload có thể có các field bổ sung (ví dụ `globalUrl`) hoặc thay đổi theo Prometheus version. **Không viết client cố định theo đúng mọi field trong mẫu**; ưu tiên kiểm tra tồn tại và dùng các field cần thiết.

### 5.1. activeTargets nghĩa là gì?

`activeTargets` là các targets **được giữ lại sau target relabeling và có trong scrape pool hiện tại**.

“Active” mô tả trạng thái **được lên lịch scrape**, không phải tình trạng khỏe. Trong `activeTargets` có thể có:

```json
{
  "health": "down",
  "lastError": "Get \"http://10.0.0.12:9100/metrics\": context deadline exceeded"
}
```

Đây là target active nhưng scrape bị lỗi. Muốn biết healthy hay không, đọc `health`, `lastError` và mốc `lastScrape`.

### 5.2. droppedTargets nghĩa là gì?

`droppedTargets` là targets **đã được khám phá nhưng bị loại trong target relabeling**. Chúng không được scrape theo job đó, nên không có last scrape health như active target.

**Dropped không đồng nghĩa down.** Một endpoint bị drop có thể hoạt động bình thường nhưng bị chính sách `relabel_configs` loại khỏi job, ví dụ do `environment="staging"`.

### 5.3. Dropped list có thể không đầy đủ

Khi `keep_dropped_targets` giới hạn số targets bị drop được giữ trong bộ nhớ, API chỉ trả phần được lưu. Vì vậy:

- Không thấy một địa chỉ trong `droppedTargets` **không chứng minh** địa chỉ đó chưa từng được khám phá.
- Nếu service discovery chưa có địa chỉ, nó cũng không xuất hiện trong dropped list.
- Số lượng dropped targets mà API thấy không nhất thiết bằng lịch sử tổng số targets đã drop trong một khoảng thời gian.

Tham số `keep_dropped_targets` mặc định 0 theo ý nghĩa **không giới hạn**, nhưng cấu hình production có thể đặt giới hạn để kiểm soát bộ nhớ. Đối chiếu config thực tế trước khi suy ra completeness.

## 6. Lọc targets: state và scrapePool

### 6.1. state=active

```bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=active'
```

Response vẫn có cả keys `activeTargets` và `droppedTargets`; phần bị lọc có thể là mảng rỗng. Không giả định key `droppedTargets` biến mất hoàn toàn.

### 6.2. state=dropped

```bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=dropped'
```

Hữu ích khi nghi ngờ `keep`/`drop`/`replace` trong `relabel_configs` đang loại sai các targets.

### 6.3. state=any

```bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=any'
```

Tương tự mục tiêu lấy cả active và dropped theo phiên bản docs đang dùng. Nếu client cần tương thích nhiều version, ưu tiên gọi endpoint mặc định và kiểm tra các keys trong response.

### 6.4. Lọc theo scrape pool

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/targets' \
  --data-urlencode 'state=active' \
  --data-urlencode 'scrapePool=node'
```

`scrapePool` thường tương ứng `job_name` của scrape config. Đừng nhầm nó với một nhãn `job` đã bị relabeling đổi giá trị: cấu hình scrape pool và labels cuối cùng có thể không hoàn toàn giống nhau.

### 6.5. Không có filter label selector tổng quát cho targets như PromQL

`/api/v1/targets` hỗ trợ những filters được tài liệu liệt kê như `state` và `scrapePool`. Nếu muốn chọn `labels.namespace="commerce"`, thường cần đọc response rồi lọc ở client:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active' |
  jq '.data.activeTargets[]
      | select(.labels.namespace == "commerce")
      | {scrapePool, health, labels, lastError}'
```

**Lưu ý:** `jq` cú pháp xử lý JSON phía client, không phải một loại query filter được Prometheus cung cấp.

## 7. Giải mã các field trong activeTargets

| Field | Cách đọc | Lưu ý |
| --- | --- | --- |
| `discoveredLabels` | Bộ nhãn nhận từ discovery trước target relabeling | Thường có internal labels `__address__`, `__meta_*` |
| `labels` | Nhãn cuối cùng sau target relabeling | `job`/`instance` có thể bị thay đổi; internal labels thường không còn |
| `scrapePool` | Nhóm scrape gắn với config | Dùng để xác định job config cần kiểm tra |
| `scrapeUrl` | Endpoint thực mà Prometheus scrape | Xác minh scheme/host/port/path |
| `globalUrl` | URL phục vụ tham chiếu từ bên ngoài khi được cung cấp | Không dùng làm bằng chứng scrape thật; dùng `scrapeUrl` |
| `lastError` | Lỗi của lần scrape gần nhất khi có | Chuỗi rỗng thường là scrape không lỗi |
| `lastScrape` | Mốc thời gian lần scrape gần nhất | Dạng thời gian RFC3339 |
| `lastScrapeDuration` | Thời gian scrape gần nhất | Đơn vị **giây** |
| `health` | `up`, `down`, hoặc trạng thái khác tùy version | Không tương đương toàn bộ service health |
| `scrapeInterval` | Chu kỳ scrape hiệu lực khi API/version có | Có thể override global |
| `scrapeTimeout` | Timeout scrape hiệu lực khi API/version có | Phải nhất quán với interval |

### 7.1. Discovered labels và final labels không phải một

Ví dụ:

```text
discoveredLabels:
  __address__="10.0.1.20:9100"
  __meta_kubernetes_namespace="commerce"
  __meta_kubernetes_pod_name="checkout-abc"
  job="kubernetes-pods"

labels:
  job="checkout"
  instance="checkout-abc"
  namespace="commerce"
```

Những nhãn `__meta_kubernetes_*` thường chỉ có ý nghĩa trong giai đoạn discovery/relabeling và không tự thành nhãn time series. `relabel_configs` có thể chuyển `__meta_kubernetes_namespace` thành `namespace`. Target API cho phép xem **trước/sau** của quá trình đó.

### 7.2. Last scrape mới không đồng nghĩa đã ingest đúng metric cần đo

`health="up"` và `lastError=""` chứng minh scrape endpoint thành công theo điều kiện scrape, nhưng:

- Exporter có thể không phát metric HTTP bạn cần.
- `metric_relabel_configs` có thể loại metric sau scrape.
- Metric có thể chưa tạo series vì route chưa từng có traffic.
- Labelset bị đổi hoặc không khớp query Grafana.
- Recording rule có thể không được nạp dù raw metrics tồn tại.

Vì vậy cần đối chiếu bằng `/api/v1/query`, `/api/v1/targets/metadata` và kiểm tra exposition khi cần.

### 7.3. Health không phải metrics `up` tại một timestamp tùy ý

PromQL:

```promql
up{job="node"}
```

là time series trong TSDB, phản ánh kết quả scrape. API target `health` phản ánh trạng thái target hiện được giữ trong scrape manager.

Hai nguồn thường tương ứng nhưng có thể khác tạm thời vì **timestamp query, staleness/lookback, scrape đang diễn ra, relabeling và target vừa được thêm/xóa**. Không dùng một snapshot API và một range query cách nhau 10 phút để kết luận mâu thuẫn.

## 8. Bốn kiểu “mất target” cần phân biệt

| Tình huống | Active | Dropped | `up` hiện tại | Hướng xử lý |
| --- | --- | --- | --- | --- |
| Đang scrape tốt | Có, `health=up` | Không | Thường 1 | Kiểm tra metric/labels nếu Grafana trống |
| Đang scrape thất bại | Có, `health=down` | Không | Thường 0 | `lastError`, endpoint, auth, TLS, timeout |
| Bị target relabel drop | Không | Có nếu được lưu | Không có series từ job đó | `discoveredLabels`, relabel rule |
| Không được discover | Không | Không | Không có series từ target đó | SD source, selectors, RBAC, namespace, config |

### 8.1. Target active nhưng down

Ví dụ `lastError`:

```text
Get "http://10.0.1.20:9100/metrics": dial tcp 10.0.1.20:9100: connect: connection refused
```

Đây là lỗi kết nối đến exporter/port. Điều tra:

1. `scrapeUrl` có đúng host/port/path không?
2. Endpoint có lắng nghe trên network interface reachable từ Prometheus không?
3. Firewall/NetworkPolicy/Service endpoint có cho phép không?
4. Exporter có đang restart hoặc bị OOM không?
5. TLS/auth/HTTP redirect có thay đổi không?

Không sửa `relabel_configs` khi target vốn đã active và vấn đề là connection refused, trừ khi chính relabeling đã tạo sai `__address__` hoặc `__scheme__`.

### 8.2. Target bị drop

Có `discoveredLabels` nhưng không được scrape. Tìm:

- Label nào bị lọc theo `keep`/`drop`?
- `namespace`/`service`/`pod` có đổi tên không?
- Quy tắc `regex` có match toàn chuỗi ngoài ý muốn không?
- `source_labels` có dùng nhãn chưa được tạo ở bước trước không?
- Bản relabel rules hiệu lực đã được reload chưa?

### 8.3. Target không hề được khám phá

Không có ở cả hai danh sách: xem nguồn SD như `file_sd_configs`, `kubernetes_sd_configs`, Consul hoặc HTTP SD. Với Kubernetes, kiểm tra RBAC, selectors, namespace, pod state, API errors và cấu hình service discovery **ngoài API targets**.

Đừng kết luận “mọi target biến mất đều bị relabel drop” vì một target không được khám phá sẽ không trải qua relabeling.

### 8.4. DroppedTargets bị giới hạn số lượng

Nếu một job khám phá hàng trăm nghìn endpoints, giới hạn `keep_dropped_targets` có thể giữ lại ít mẫu dropped để tránh bùng bộ nhớ. Số kết quả API chỉ là phần đang được giữ; để kiểm tra nguyên nhân thiếu target, cần kết hợp SD source/config hoặc giao diện relabel visualizer nếu được hỗ trợ.

## 9. Service discovery là nguồn đầu vào, không phải synonym của /api/v1/targets

Trong Prometheus, **service discovery (SD)** có thể lấy danh sách targets từ:

- `static_configs`.
- `file_sd_configs`.
- `kubernetes_sd_configs`.
- `consul_sd_configs`.
- `http_sd_configs`.
- Các tích hợp khác theo phiên bản.

API `/api/v1/targets` cho một **tổng quan trạng thái targets mà Prometheus biết ở thời điểm đó**. Nó không nhất thiết cho biết lý do một source **chưa bao giờ** discover một đối tượng.

### 9.1. Không nhầm ba API/URL

| Địa chỉ | Là gì? |
| --- | --- |
| Prometheus `/api/v1/targets` | JSON read API về các active/dropped scrape targets |
| Prometheus web UI `/service-discovery` | Trang quan sát service discovery/relabeling trên phiên bản có hỗ trợ |
| Endpoint do `http_sd_configs.url` chỉ tới | Một dịch vụ **khác** trả target groups JSON để Prometheus khám phá |

Không có lý do tự suy rằng một endpoint `GET /api/v1/service-discovery` ổn định phải tồn tại. Hãy dùng những endpoint chính thức của Prometheus và kiểm tra version.

### 9.2. HTTP SD và Prometheus HTTP API phục vụ hai chiều khác nhau

`http_sd_configs` làm **Prometheus chủ động gọi** một URL để lấy target groups:

```json
[
  {
    "targets": ["10.0.1.10:9100", "10.0.1.11:9100"],
    "labels": {
      "environment": "lab"
    }
  }
]
```

Trong khi `GET /api/v1/targets` là **operator/client gọi Prometheus** để kiểm tra những targets đã được discover và relabel.

Nếu HTTP SD service trả 200 nhưng payload thiếu địa chỉ, Prometheus có thể không có target tương ứng. Targets API không thể tạo ra địa chỉ mà SD source chưa cung cấp.

## 10. Xem từng bước target relabeling trên bản Prometheus hỗ trợ

Các bản Prometheus mới có khả năng trực quan hóa relabeling qua giao diện Service discovery. Tài liệu HTTP API cũng mô tả endpoint **thử nghiệm**:

```http
GET /api/v1/targets/relabel_steps
```

Tham số chính:

- `scrapePool`: tên scrape pool.
- `labels`: **JSON object** của discovered labels trước khi áp dụng target relabeling.

Ví dụ:

```bash
curl -G -fsS \
  'http://127.0.0.1:9090/api/v1/targets/relabel_steps' \
  --data-urlencode 'scrapePool=node' \
  --data-urlencode 'labels={"__address__":"127.0.0.1:9100","job":"node"}'
```

Khi endpoint/version hỗ trợ, response có thể gồm danh sách `steps`, mỗi bước cho biết rule, labels sau bước đó và target còn được giữ hay đã bị drop.

**Lưu ý bắt buộc:** Đây là API thử nghiệm, hướng tới giao diện nội bộ Prometheus; tên endpoint, params và JSON fields có thể thay đổi hoặc bị loại. Không xây automation production cứng vào endpoint này mà không pin version và test tương thích.

### 10.1. Khi nào dùng?

- Nhãn `__address__` bị rewrite nhầm sang port không chạy.
- Quy tắc `keep` đang loại Pod mới.
- Một `labeldrop`/`labelmap` tạo ra tập nhãn không mong muốn.
- Pipeline có nhiều relabel steps, khó suy ra giá trị cuối.

Nếu không có endpoint thử nghiệm, dùng giao diện phiên bản hiện có, so `discoveredLabels`/`labels` hoặc kiểm tra quy tắc relabel trực tiếp từ effective config được phép truy cập.

### 10.2. Phân biệt target relabeling với metric relabeling

- **`relabel_configs`:** thực hiện **trước scrape**, có thể drop target hoặc đổi địa chỉ/target labels.
- **`metric_relabel_configs`:** thực hiện **sau scrape**, có thể drop hoặc đổi sample/metric labels nhưng không làm target rời active list chỉ vì metric bị drop.

Target `health=up` nhưng PromQL thiếu một metric là một tình huống thường cần kiểm tra **metric relabeling**, không phải chỉ nhìn droppedTargets.

## 11. Metadata endpoint: kiểm tra exporter có metric gì

Nếu target active/up nhưng PromQL `http_requests_total` trả rỗng, metadata có thể giúp kiểm tra tên, kiểu và mô tả metric exporter.

```http
GET /api/v1/targets/metadata
```

Ví dụ:

```bash
curl -G -fsS \
  'http://127.0.0.1:9090/api/v1/targets/metadata' \
  --data-urlencode 'match_target={job="prometheus"}' \
  --data-urlencode 'metric=go_goroutines' \
  --data-urlencode 'limit=2'
```

Response mẫu rút gọn:

```json
{
  "status": "success",
  "data": [
    {
      "target": {
        "job": "prometheus",
        "instance": "127.0.0.1:9090"
      },
      "type": "gauge",
      "help": "Number of goroutines that currently exist.",
      "unit": ""
    }
  ]
}
```

### 11.1. Ý nghĩa của match_target

`match_target` là một **label selector cho target**, không phải PromQL expression đánh giá giá trị metric.

- `metric=go_goroutines` chọn metadata theo tên metric.
- `match_target={job="prometheus"}` chọn các targets có labels phù hợp.
- `limit=2` giới hạn số targets được chọn.

### 11.2. Metadata không chứng minh có sample hiện tại trong TSDB

Metadata cho biết những mô tả metric exporter được thu thập. Nó không phải lời đảm bảo rằng một time series hiện có sample trong khoảng bạn query, hoặc không bị metric relabeling loại ở bước lưu.

Hãy dùng:

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=go_goroutines{job="prometheus"}'
```

### 11.3. Giới hạn theo nguồn ingest

Tài liệu chính thức lưu ý `/api/v1/targets/metadata` phản ánh metadata **scraped trực tiếp từ targets**. Metadata của metrics chỉ đi vào Prometheus qua **remote write hoặc OTLP** không được endpoint đó trả về như target-scraped metadata.

Đừng kết luận metric không tồn tại nếu nguồn dữ liệu thực tế được ingest bằng con đường khác.

### 11.4. /api/v1/metadata khác /targets/metadata

`GET /api/v1/metadata` trả metadata theo **tên metric**, không kèm target mapping cụ thể như `/targets/metadata`. Khi cần tìm exporter cụ thể phát metric, chọn `/targets/metadata`; khi cần tra HELP/TYPE chung, `/metadata` có thể hữu ích.

Cả hai có những phần thử nghiệm/version-sensitive; không khóa cứng client vào tất cả fields mà không kiểm tra build.

## 12. Đọc rules đã nạp bằng GET /api/v1/rules

Endpoint:

```http
GET /api/v1/rules
```

Lệnh:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'
```

Mục đích: lấy **rule groups** và các **recording/alerting rules đang được Prometheus nạp**, cùng thông tin health/last evaluation/alerts khi phiên bản có cung cấp.

Response mẫu **rút gọn để học cấu trúc**:

```json
{
  "status": "success",
  "data": {
    "groups": [
      {
        "name": "checkout-availability",
        "file": "rules/checkout.rules.yml",
        "interval": 30,
        "limit": 0,
        "rules": [
          {
            "name": "job:targets_up:sum",
            "type": "recording",
            "query": "sum by(job) (up{job=\"checkout\"})",
            "health": "ok"
          },
          {
            "name": "CheckoutTargetDown",
            "type": "alerting",
            "query": "up{job=\"checkout\"} == 0",
            "duration": 60,
            "labels": {
              "severity": "warning",
              "team": "payments"
            },
            "annotations": {
              "summary": "Checkout scrape failed"
            },
            "health": "ok",
            "alerts": [
              {
                "labels": {
                  "alertname": "CheckoutTargetDown",
                  "instance": "10.0.1.20:8080",
                  "job": "checkout"
                },
                "state": "firing",
                "value": "0",
                "activeAt": "2026-12-06T02:00:00Z"
              }
            ]
          }
        ]
      }
    ]
  }
}
```

**Mẫu không phải output lấy từ server thật.** Một số thuộc tính như `evaluationTime`, `lastEvaluation`, `lastError`, `groupNextToken` có thể xuất hiện tùy version và trạng thái.

### 12.1. Đọc rule group

| Field | Ý nghĩa |
| --- | --- |
| `data.groups` | Danh sách groups đang được nạp |
| `name` | Tên group trong rule file |
| `file` | Đường dẫn rule file mà server đã nạp |
| `interval` | Chu kỳ group; ở API mẫu là **số giây** |
| `limit` | Giới hạn output series/alerts nếu được cấu hình |
| `rules` | Các recording/alerting rules trong group |
| `lastEvaluation` | Lần đánh giá gần nhất nếu endpoint/version cung cấp |
| `evaluationTime` | Thời gian đánh giá nếu cung cấp |

Group rỗng sau lọc không nhất thiết bị lỗi; endpoint có thể bỏ một group nếu không còn rule nào khớp bộ lọc.

### 12.2. Đọc một rule

| Field | Ý nghĩa |
| --- | --- |
| `name` | Recording name hoặc alert name |
| `type` | `recording` hoặc `alerting` trong response |
| `query` | PromQL expression đã nạp |
| `health` | Trạng thái rule evaluation, thường `ok`/`err`/`unknown` tùy version |
| `lastError` | Lỗi đánh giá gần đây khi có |
| `labels` | Labels định nghĩa cho alert/rule, không nhất thiết mọi labels sau template |
| `annotations` | Metadata hiển thị đối với alerting rule |
| `duration` | Thời gian `for` ở các alerting rules, tính bằng giây trong API mẫu |
| `alerts` | Alert instances active của alerting rule, khi trả kèm |

**`health="ok"` không có nghĩa kết quả rule khác rỗng hoặc người dùng không gặp lỗi.** Nó có nghĩa rule không ghi nhận lỗi đánh giá theo cách API/version đang thể hiện. Một biểu thức hoàn toàn hợp lệ có thể trả vector rỗng.

## 13. Lọc rules để giảm chi phí và tập trung điều tra

### 13.1. Chỉ alerting rules

```bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/rules?type=alert'
```

### 13.2. Chỉ recording rules

```bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/rules?type=record'
```

**Khác biệt quan trọng:** URL filter dùng `type=alert` hoặc `type=record`, còn JSON output có thể dùng `"type":"alerting"` và `"type":"recording"`. Đừng nhầm giá trị filter với field hiển thị.

### 13.3. Chọn group hoặc rule name

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/rules' \
  --data-urlencode 'rule_group[]=checkout-availability'
```

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/rules' \
  --data-urlencode 'rule_name[]=CheckoutTargetDown'
```

Các tên tham số có ký tự `[]` nên dùng `--data-urlencode` để tránh lỗi mã hóa URL hoặc shell globbing.

### 13.4. Chọn file

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/rules' \
  --data-urlencode 'file[]=rules/checkout.rules.yml'
```

Giá trị `file[]` cần khớp đường dẫn mà server ghi nhận. Có hệ thống dùng absolute path hoặc prefix khác, nên kiểm tra `data.groups[].file` trước.

### 13.5. Chỉ lấy rules, bỏ alert instances lồng trong rules

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/rules' \
  --data-urlencode 'type=alert' \
  --data-urlencode 'exclude_alerts=true'
```

Hữu ích khi muốn inventory rule definitions mà không cần hàng nghìn alert instances đi kèm. **Nếu dùng `exclude_alerts=true`, đừng kết luận không có alert firing chỉ vì field `alerts` không có.**

### 13.6. Lọc theo configured labels

Ở những version hỗ trợ `match[]`:

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/rules' \
  --data-urlencode 'match[]={severity="critical"}'
```

Lưu ý `match[]` áp dụng lên **labels cấu hình trong rule definition**, không nhất thiết labels sau template expansion. Một alert có `severity` tạo động hoặc lấy từ expression có thể không hiện trong filter như bạn mong đợi.

### 13.7. Pagination khi có rất nhiều groups

Các bản API mới có `group_limit` và `group_next_token`:

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/rules' \
  --data-urlencode 'group_limit=100'
```

Nếu response có `data.groupNextToken` (hoặc vị trí trường theo docs version cụ thể), client cần lấy token đó cho lượt sau bằng `group_next_token` cùng `group_limit`.

Trong lúc bạn phân trang, nếu rules được reload/thay đổi, **các trang không bảo đảm là snapshot nhất quán tuyệt đối**. Dùng version/config hash/observation timestamp khi automation yêu cầu đối chiếu chặt, và xử lý HTTP 400 khi token không còn hợp lệ.

## 14. Rule file nạp khác file bạn vừa sửa trên đĩa

Tình huống: developer sửa `checkout.rules.yml` trong Git, nhưng API vẫn trả expression cũ.

Nguyên nhân có thể:

- Prometheus chưa reload cấu hình hoặc rule files.
- File được mount vào container không phải file đã sửa.
- `rule_files` không khớp đường dẫn mới.
- Reload thất bại vì YAML/PromQL lỗi, server tiếp tục chạy cấu hình hợp lệ trước đó.
- Bạn đang gọi nhầm Prometheus replica/environment.
- Quy tắc được sinh từ operator/Helm nhưng resource chưa được reconcile.

### 14.1. Đối chiếu effective config

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
```

Response chứa `data.yaml`, là bản cấu hình Prometheus đang nạp, được dump dưới dạng YAML (thường không còn comments). Kiểm tra `rule_files`, `scrape_configs` và configuration effective.

Không mặc định `/api/v1/status/config` trả toàn bộ nội dung rule YAML; để biết rule definitions thực tế, đọc `/api/v1/rules`.

### 14.2. Xem runtime info về lần reload

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
```

Các fields tùy version có thể bao gồm `reloadConfigSuccess`, `lastConfigTime` và `serverTime`. Kết hợp Prometheus logs và self-metrics để điều tra reload.

### 14.3. Kiểm tra trước khi reload

```bash
promtool check config ./prometheus.yml
promtool check rules ./rules/checkout.rules.yml
```

Đây là lệnh để người học chạy trong lab hoặc CI. **Đọc trạng thái qua API không cần gọi reload**. Endpoint `/-/reload` là API quản trị có tác động thay đổi cấu hình, chỉ dùng khi có quyền và quy trình cho phép; không đưa vào script kiểm tra read-only.

## 15. Đọc alert instances qua GET /api/v1/alerts

Endpoint:

```http
GET /api/v1/alerts
```

Lệnh:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
```

JSON mẫu:

```json
{
  "status": "success",
  "data": {
    "alerts": [
      {
        "labels": {
          "alertname": "CheckoutTargetDown",
          "job": "checkout",
          "instance": "10.0.1.20:8080",
          "severity": "warning",
          "team": "payments"
        },
        "annotations": {
          "summary": "Checkout scrape failed",
          "runbook_url": "https://runbooks.example.com/payments/scrape-failed"
        },
        "state": "firing",
        "activeAt": "2026-12-06T02:00:00Z",
        "value": "0"
      }
    ]
  }
}
```

`/api/v1/alerts` chỉ trả **các alerts active trong Prometheus**, thường gồm `pending` hoặc `firing`. Nó **không liệt kê mọi rule đang inactive**. Để biết một rule tồn tại nhưng không kích hoạt, dùng `/api/v1/rules?type=alert`.

### 15.1. Phân biệt pending và firing

- **Pending:** expression đã trả phần tử phù hợp nhưng alert chưa thỏa `for`.
- **Firing:** điều kiện đã thỏa `for` hoặc rule không có `for` và đang active theo evaluation.
- **Inactive:** rule không có alert instance đang active, nên thường không xuất hiện trong `/api/v1/alerts`.

Một rule có `for: 5m` và expression mới đúng trong 2 phút sẽ có thể pending, chưa firing. Không gửi pager dựa vào “pending có xuất hiện” nếu policy chỉ page firing.

### 15.2. Thời điểm activeAt không phải thời gian gửi notification

`activeAt` phản ánh lúc alert bắt đầu active trong ngữ nghĩa Prometheus, **không phải** lúc Alertmanager gửi notification hoặc người trực xác nhận.

Giữa pending/firing và notification còn có:

```text
Expression true
  → pending theo for
  → firing trong Prometheus
  → Prometheus chuyển alerts đến Alertmanager
  → Alertmanager grouping/routing/silencing/inhibition
  → receiver dispatch
  → notification đến người trực
```

Do đó Prometheus firing nhưng không có page **không tự chứng minh** Prometheus HTTP API sai.

### 15.3. Value là chuỗi JSON, không phải số JSON

Trong mẫu API, `"value":"0"` là **string**. Các giá trị PromQL sample có thể được serialize thành string, chẳng hạn `"1e+00"` hoặc `"0.083"`.

Client cần parse thành số khi thực hiện tính toán, đồng thời xử lý `NaN`/`Inf` hoặc các dạng float đặc biệt nếu endpoint trả về. Không coi `value=0` của một alert `up == 0` là “alert không có mức nghiêm trọng”: phép so sánh PromQL không có `bool` có thể giữ nguyên giá trị 0 của `up` trong phần tử kết quả, trong khi điều kiện so sánh vẫn đúng.

### 15.4. Labels là định danh, annotations là ngữ cảnh

`labels` thường chứa `alertname`, `service`, `instance`, `team`, `severity`. `annotations` có `summary`, `description`, `runbook_url`.

Đừng đưa timestamp động, raw URL hoặc request ID vào labels của alert: chúng tạo alert instances mới và làm Alertmanager grouping/deduplication khó hơn. Nếu cần giá trị hiện tại, đặt ở annotation với template phù hợp.

## 16. Rules API và Alerts API khác nhau như thế nào?

| Câu hỏi | `/api/v1/rules` | `/api/v1/alerts` |
| --- | --- | --- |
| Rule có được nạp không? | **Có** | Không đủ thông tin |
| Recording rules hiện có? | **Có** | Không |
| Query/labels trong định nghĩa alert? | **Có** | Chỉ metadata của alert instance đang active |
| Rule hiện evaluation health ra sao? | **Có**, theo fields version hỗ trợ | Không phải nguồn chính |
| Những alert instances đang pending/firing? | Có thể lồng trong alerting rules | **Trực tiếp** |
| Liệt kê alert rules inactive? | Có nếu chúng đã được nạp | Không |
| Xem receiver đã gửi page không? | Không | Không |
| Đánh giá cả group interval/file? | **Có** | Không |

### 16.1. Cách phối hợp thực tế

Nếu alert không xuất hiện, hỏi theo thứ tự:

1. `/api/v1/rules?type=alert` có rule đó không?
2. Rule có `health="ok"` không? Query expression có đúng không?
3. `/api/v1/alerts` có instance pending hay firing không?
4. Nếu không, expression tức thời có series không?
5. Nếu có firing, `/api/v1/alertmanagers` có active Alertmanager endpoint không?
6. Alertmanager API/UI/receiver có thấy và gửi notification chưa?

Đừng bắt đầu bằng chỉnh receiver khi rule còn chưa được nạp.

### 16.2. API không cho biết lịch sử alert đầy đủ

`/api/v1/alerts` là **snapshot trạng thái active hiện tại**, không phải một event log đầy đủ mọi lần alert đã firing/resolved trong quá khứ.

Prometheus có synthetic time series `ALERTS{alertname="...",alertstate="pending|firing"}` cho thời gian active và có thể truy vấn theo thời gian trong TSDB. Nhưng lịch sử đó phụ thuộc retention, staleness, chất lượng ingest và labels; nó không thay thế audit log của hệ thống incident/notification.

## 17. Đọc Alertmanager targets mà Prometheus đang sử dụng

Endpoint:

```http
GET /api/v1/alertmanagers
```

Ví dụ:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alertmanagers'
```

Response mẫu:

```json
{
  "status": "success",
  "data": {
    "activeAlertmanagers": [
      {
        "url": "http://alertmanager:9093/api/v2/alerts"
      }
    ],
    "droppedAlertmanagers": []
  }
}
```

Một số tài liệu/phiên bản ví dụ hiển thị URL endpoint v1 cũ trong payload; dùng **URL mà server đang trả thực tế**, không suy protocol/version của việc push alerts chỉ từ mẫu ở tài liệu.

### 17.1. Active Alertmanager không bảo đảm notification thành công

Có một `activeAlertmanagers` nghĩa là Prometheus đã có một endpoint nhận alert theo discovery/relabeling, **không** chứng minh:

- Endpoint reachable.
- Request gửi alert thành công.
- Route của Alertmanager chọn đúng receiver.
- Receiver credentials hợp lệ.
- Notification đã tới pager/chat.
- Alert không bị silence hoặc inhibition.

Muốn xác minh delivery, dùng Alertmanager API/UI, logs và metrics notification của Alertmanager, ngoài phạm vi cơ bản Prometheus HTTP API.

### 17.2. Không nhầm dropped Alertmanagers với dropped scrape targets

Cả hai API có ý tưởng `active`/`dropped` nhưng đối tượng khác:

- `/api/v1/targets`: scrape targets.
- `/api/v1/alertmanagers`: Alertmanager endpoints mà Prometheus tìm thấy cho alert delivery.

Không ghép hai danh sách thành một inventory chung.

## 18. Đối chiếu với PromQL: hiện diện metric và trạng thái scrape

Một API target snapshot rất hữu ích, nhưng PromQL giúp xem **timeline** và ảnh hưởng lên TSDB.

### 18.1. Trạng thái up hiện tại

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}'
```

Response query có cấu trúc riêng, thường gồm:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {
          "__name__": "up",
          "job": "checkout",
          "instance": "10.0.1.20:8080"
        },
        "value": [1796522400, "0"]
      }
    ]
  }
}
```

Timestamp và số liệu minh họa. Đối chiếu labelset và thời điểm truy vấn với snapshot Targets API.

### 18.2. Số scrape thất bại trong khoảng

```promql
sum by(job, instance) (
  increase(up{job="checkout"}[15m] == bool 0)
)
```

**Không nên dùng biểu thức trên như một counter lỗi chuẩn.** `up` là gauge 0/1, trong khi `increase()` được thiết kế cho counter; áp dụng cho boolean gauge dẫn đến kết quả sai ý nghĩa. Thay vào đó, dùng truy vấn gauge/range-vector phù hợp:

```promql
count_over_time(up{job="checkout"}[15m])
-
sum_over_time(up{job="checkout"}[15m])
```

Với các samples 0/1 hiện diện trong cửa sổ, hiệu này là số samples `up=0`. Nó **không** đếm những lần scrape chưa hề có series khi target rời discovery, cũng không phải số giây outage. Nếu scrape interval thay đổi hoặc thiếu samples, cần đọc kết quả cẩn trọng.

### 18.3. Tỷ lệ samples up bằng 1

```promql
avg_over_time(up{job="checkout"}[30m])
```

Giá trị 0,95 nghĩa là khoảng 95% samples `up` hiện diện trong cửa sổ có giá trị 1. Đây là **tỷ lệ số lần scrape thành công trong các samples hiện có**, không phải availability SLO của dịch vụ theo người dùng.

### 18.4. Target biến mất khỏi discovery

```promql
absent(up{job="checkout"})
```

`absent` trả một phần tử khi **không còn bất kỳ** series nào khớp selector ở evaluation timestamp. Nó không tự phát hiện **một instance cụ thể biến mất** nếu những instance khác trong cùng job vẫn còn.

Muốn phát hiện “mất một trong ba replicas”, cần nguồn inventory kỳ vọng (Kubernetes/CMDB/other metrics), so sánh đúng định danh, và hiểu lifecycle của targets.

## 19. Lab thực hành: một target Up, một target Down và một target Dropped

Phần lab mô tả file/command **người học có thể dùng trong môi trường riêng**. Worker STEP 4 chỉ ghi tài liệu; không tạo những file lab đó trong repository và không chạy workload ngoài phạm vi bài được giao.

Mục tiêu quan sát:

- Prometheus scrape chính nó: target `health=up`.
- Một địa chỉ không có exporter: target `health=down`.
- Một địa chỉ khác bị `relabel_configs` drop: xuất hiện trong `droppedTargets` nếu được giữ.
- Một alert dựa vào `up==0` đi từ pending tới firing.
- `/api/v1/rules` và `/api/v1/alerts` có thể được đối chiếu trực tiếp.

### 19.1. Cấu hình prometheus.yml cho lab

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

rule_files:
  - "lab.rules.yml"

scrape_configs:
  - job_name: prometheus-lab
    static_configs:
      - targets: ["127.0.0.1:9090"]

  - job_name: api-lab
    file_sd_configs:
      - files: ["lab-targets.json"]
        refresh_interval: 30s

    relabel_configs:
      - source_labels: [__address__]
        regex: ".*:9918"
        action: drop

    keep_dropped_targets: 10
```

Trong lab, `127.0.0.1:9917` được giữ lại để scrape và thường Down khi không có exporter nào lắng nghe; `127.0.0.1:9918` bị drop bởi quy tắc regex. Cả hai chỉ là cổng giả lập và **không** được khuyến nghị dùng trên môi trường thật.

**Lưu ý:** `keep_dropped_targets` là tùy chọn theo scrape config ở những version hỗ trợ. Nếu dùng phiên bản rất cũ, kiểm tra docs/schema và điều chỉnh trước khi nạp.

### 19.2. Tạo lab-targets.json cho file-based SD

```json
[
  {
    "targets": [
      "127.0.0.1:9917",
      "127.0.0.1:9918"
    ],
    "labels": {
      "environment": "lab",
      "service": "example-api"
    }
  }
]
```

Bằng file SD, Prometheus có thể cập nhật targets sau khi nội dung file thay đổi mà không nhất thiết phải reload toàn bộ config cho mỗi biến động target group.

### 19.3. Tạo lab.rules.yml

```yaml
groups:
  - name: api-lab-rules
    interval: 30s
    rules:
      - record: job:targets_up:sum
        expr: |
          sum by(job) (
            up{job="api-lab"}
          )

      - alert: ApiLabTargetDown
        expr: |
          up{job="api-lab"} == 0
        for: 1m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "API lab exporter {{ $labels.instance }} is down"
          description: "Scrape fails for at least 1 minute"
          runbook_url: "https://runbooks.example.com/lab/scrape-down"
```

`job:targets_up:sum` ghi tổng số targets up. Khi chỉ có một target active/down, nó có thể ghi giá trị 0. Nếu toàn bộ active targets biến mất khỏi discovery, phép `sum by(job)` trên vector rỗng có thể **không tạo một series nào**, không tự bằng 0.

### 19.4. Kiểm tra cấu hình

```bash
promtool check config ./prometheus.yml
promtool check rules ./lab.rules.yml
```

Sau đó chạy một Prometheus lab bằng cách phù hợp với máy/container:

```bash
prometheus --config.file=./prometheus.yml
```

Đảm bảo cổng `9090` chưa bị chiếm và thư mục TSDB được chọn phù hợp. Không vô tình khởi chạy server lab với cùng TSDB data directory của production.

### 19.5. Bước A — Xem active/dropped

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=any' |
  jq '.data | {
    active: [.activeTargets[] | {scrapePool, labels, health, lastError}],
    dropped: [.droppedTargets[] | {scrapePool, discoveredLabels}]
  }'
```

Kỳ vọng:

- `prometheus-lab`: target self-scrape thường `up`.
- `api-lab`, địa chỉ 9917: target active nhưng `health=down`.
- `api-lab`, địa chỉ 9918: nằm trong dropped targets vì regex drop.
- Không có `up` series cho 9918 từ job `api-lab`.

Nếu `9917` tình cờ có dịch vụ đang nghe, target có thể trả kết quả khác. Kiểm tra cổng trước hoặc chọn một endpoint lab chắc chắn không có exporter.

### 19.6. Bước B — Lọc một scrape pool

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/targets' \
  --data-urlencode 'scrapePool=api-lab' \
  --data-urlencode 'state=active' |
  jq '.data.activeTargets[] | {labels, health, lastError, lastScrape}'
```

Ghi lại:

- `health` là gì?
- `lastError` nói connection refused hay timeout?
- `lastScrape` mới trong khoảng bao lâu?
- `scrapeUrl` có đúng port 9917 không?

### 19.7. Bước C — Xem rules

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/rules' \
  --data-urlencode 'rule_group[]=api-lab-rules' |
  jq '.data.groups[] | {name, interval,
      rules: [.rules[] | {name, type, health, query, alerts}]}'
```

Kỳ vọng group có **một recording rule** và **một alerting rule**.

Nếu JSON không có group, kiểm tra:

- `rule_files` trong effective config.
- Rule file có được mount/đọc đúng chỗ không.
- `promtool check rules` có PASS không.
- Reload có thành công không.
- Client có đang gọi đúng server lab không.

### 19.8. Bước D — Xem alert pending rồi firing

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts' |
  jq '.data.alerts[]
    | {state, labels, activeAt, value, annotations}'
```

Với `for: 1m` và evaluation interval 30s, sau khi `up==0` lần đầu, alert thường pending trước khi firing. Đợi đủ các lần đánh giá để quan sát.

Một response `alerts: []` ngay sau khởi động **không chứng minh rule hỏng**: target có thể chưa có lần scrape, rule chưa evaluate hoặc `for` chưa đạt.

### 19.9. Bước E — Chẩn đoán mất do relabeling

Thay quy tắc drop từ `9918` sang `9917` trong config lab, kiểm tra/reload theo quy trình được phép. Sau đó `9917` không còn active; `up{job="api-lab"}` cho địa chỉ đó cũng không còn series hiện hành.

Khi đã không còn active down targets, alert `ApiLabTargetDown` có thể trở về inactive sau cơ chế xử lý trạng thái. Nó **không còn phát hiện** rằng cấu hình relabeling vừa loại mục tiêu đáng ra phải được scrape.

Đây là điểm học quan trọng: **“không có alert target down” không có nghĩa mọi mục tiêu kỳ vọng đang up**. Cần theo dõi inventory/SD coverage riêng.

### 19.10. Bước F — Hoàn nguyên

Dừng server lab, khôi phục cấu hình và kiểm tra không còn target cổng 9917/9918 trong production. Dọn dẹp chỉ trong thư mục lab được phép; không xóa TSDB hoặc config của Prometheus đang hoạt động.

## 20. Viết script đọc trạng thái bằng Python standard library

Đoạn mã minh họa một **read-only status checker**, không cần thư viện HTTP ngoài Python standard library.

Nó sẽ:

1. Lấy targets, rules và alerts.
2. Kiểm tra HTTP/JSON status.
3. In số active/dropped/Down targets.
4. In số rule groups, số rules báo health error.
5. Đếm pending và firing alerts.
6. Không log nguyên các labels nhạy cảm hoặc URL nội bộ ra stdout mặc định.

Lưu trong thư mục thực hành thành `prometheus_status.py`:

```python
#!/usr/bin/env python3
import argparse
import json
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

def get_api(base, path, timeout):
    url = base.rstrip("/") + path
    request = Request(
        url,
        headers={"Accept": "application/json"}
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            if response.status < 200 or response.status >= 300:
                raise RuntimeError(f"HTTP status {response.status}")
            payload = json.load(response)
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        raise RuntimeError(f"Cannot read {path}: {exc}") from exc

    if not isinstance(payload, dict):
        raise RuntimeError(f"{path}: response is not JSON object")
    if payload.get("status") != "success":
        raise RuntimeError(
            f"{path}: {payload.get('errorType')}: {payload.get('error')}"
        )
    return payload.get("data") or {}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--url",
        default="http://127.0.0.1:9090",
        help="Prometheus base URL (prefer secured endpoint)"
    )
    parser.add_argument("--timeout", type=float, default=5.0)
    args = parser.parse_args()

    try:
        targets = get_api(args.url, "/api/v1/targets?state=any", args.timeout)
        rules = get_api(args.url, "/api/v1/rules", args.timeout)
        alerts = get_api(args.url, "/api/v1/alerts", args.timeout)
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    active = targets.get("activeTargets") or []
    dropped = targets.get("droppedTargets") or []
    down = [t for t in active if t.get("health") == "down"]
    groups = rules.get("groups") or []

    all_rules = [
        rule
        for group in groups
        for rule in (group.get("rules") or [])
    ]
    unhealthy_rules = [
        rule for rule in all_rules
        if rule.get("health") == "err"
    ]

    active_alerts = alerts.get("alerts") or []
    pending = [a for a in active_alerts if a.get("state") == "pending"]
    firing = [a for a in active_alerts if a.get("state") == "firing"]

    print(f"targets_active={len(active)}")
    print(f"targets_dropped_retained={len(dropped)}")
    print(f"targets_down={len(down)}")
    print(f"rule_groups={len(groups)}")
    print(f"rules_loaded={len(all_rules)}")
    print(f"rules_health_err={len(unhealthy_rules)}")
    print(f"alerts_pending={len(pending)}")
    print(f"alerts_firing={len(firing)}")

    if down:
        print("down targets (scrapePool/job/instance):")
        for target in down:
            labels = target.get("labels") or {}
            print(
                f"  {target.get('scrapePool', '?')}"
                f" / {labels.get('job', '?')}"
                f" / {labels.get('instance', '?')}"
            )

    return 0

if __name__ == "__main__":
    raise SystemExit(main())
```

Chạy:

```bash
python3 prometheus_status.py --url http://127.0.0.1:9090
```

**Giới hạn của script:**

- Đây là **ví dụ triage**, không phải monitoring system đầy đủ.
- `targets_dropped_retained` là số dropped targets hiện được giữ, **không** đại diện mọi target từng bị drop.
- `health=unknown` hoặc thiếu fields không được script tính thành Down; cần kiểm tra thêm theo phiên bản.
- `rules_health_err` chỉ đếm rules có field health chính xác `err`; API/version có thể thêm trạng thái khác.
- Script không đếm target đã biến mất khỏi SD inventory kỳ vọng.
- Script chỉ lấy một snapshot, chưa đánh giá alert notification delivery.
- Nếu bật pagination `/rules` cho tập rules rất lớn, cần triển khai đủ các trang.
- URL có TLS/internal auth cần cơ chế credential an toàn; không nhúng password vào code hoặc in token ra logs.

## 21. Đối chiếu nhiều Prometheus replicas trong kiến trúc HA

Một hệ thống HA thường có Prometheus A và Prometheus B cùng scrape một tập targets, mỗi server tự:

- Chạy service discovery.
- Relabel targets.
- Scrape và ghi TSDB cục bộ.
- Evaluate recording/alerting rules.
- Gửi alerts tới Alertmanager, nơi có thể deduplicate.

Vì vậy:

```text
Prometheus A: active target node-x = down
Prometheus B: active target node-x = up
```

có thể là một **bất đối xứng mạng/quyền truy cập** giữa hai replicas, không nhất thiết target node-x luôn down đối với mọi nơi.

### 21.1. Các bước đối chiếu HA

1. Gọi `/api/v1/status/buildinfo` trên cả A và B.
2. Gọi `/api/v1/targets?state=active` trên từng server.
3. So `scrapePool,labels,health,lastError,lastScrape` cho cùng target identity.
4. So `/api/v1/rules` và `/api/v1/alerts` tại cùng thời điểm gần nhau.
5. Kiểm tra external labels `replica`/`cluster` trong cấu hình và chính sách HA Alertmanager.
6. Nếu một server nạp rules khác, điều tra config reload/reconciliation.
7. Nếu notification lặp, kiểm tra grouping/deduplication và external labels thay vì sửa alert expression vô căn cứ.

**Không lấy kết quả từ một query frontend đã deduplicate data rồi giả định đó là trạng thái scrape manager của mỗi Prometheus server.** Gọi API trực tiếp từng server khi cần chẩn đoán nguồn.

## 22. Bảo mật và vận hành an toàn của HTTP API

Dù phần lớn endpoint trong bài chỉ đọc, phản hồi vẫn có thể tiết lộ:

- Địa chỉ IP/port nội bộ.
- Pod names, namespaces, cluster names.
- Tên services và topology.
- Nội dung PromQL rules và ngưỡng cảnh báo.
- Discovered labels chứa metadata hạ tầng.
- Runbook/dashboard URLs và tên các nhóm vận hành.

### 22.1. Không expose Prometheus API công khai

Khuyến nghị:

- Dùng network isolation, firewall, VPN hoặc internal ingress.
- Bật TLS/authentication hoặc đặt reverse proxy có xác thực/phân quyền.
- Chỉ cấp read access cần thiết cho automation.
- Giới hạn tốc độ polling và response size; tránh vòng lặp 1 giây lấy toàn bộ rules/dropped targets.
- Không ghi response JSON có thông tin nhạy cảm vào issue/public logs.
- Kiểm tra CSP/proxy configurations và audit logs theo chính sách tổ chức.

### 22.2. Phân biệt read APIs với admin/lifecycle APIs

| API | Có thể gây thay đổi không? | Phạm vi |
| --- | --- | --- |
| `GET /api/v1/targets` | Không | Đọc scrape/SD status |
| `GET /api/v1/rules` | Không | Đọc loaded rules |
| `GET /api/v1/alerts` | Không | Đọc active alerts |
| `GET /api/v1/status/config` | Không | Đọc effective config |
| `POST/PUT /-/reload` | **Có** | Nạp lại config/rules khi lifecycle API được bật |
| `POST/PUT /-/quit` | **Có** | Yêu cầu tắt server khi được bật |
| TSDB admin API | **Có thể có** | Các thao tác thay đổi dữ liệu, cần hạn chế riêng |

Bài chỉ dùng **read operations**. Không thử admin endpoint trên production chỉ để “kiểm tra API hoạt động”.

### 22.3. Không truyền token trong URL query nếu tránh được

Khi cần auth, sử dụng HTTP headers hoặc cơ chế của proxy; không nhúng API token vào `?token=...` vì URL có thể xuất hiện trong logs, history, screenshots hoặc monitoring. Nếu dùng `curl` với credential, cân nhắc `--config`/biến môi trường/secret store theo chính sách, tránh lộ trên shell history/process list.

## 23. Chi phí truy vấn và giới hạn polling

Các trạng thái Targets/Rules/Alerts thường rẻ hơn những truy vấn PromQL rất nặng, nhưng không phải miễn phí:

- `/targets` trả thông tin tất cả active/dropped targets, có thể hàng chục nghìn phần tử.
- `/rules` có thể mang nhiều group definitions và các alert instances lồng bên trong.
- `/alerts` có thể lớn khi xảy ra alert storm.
- `/targets/metadata` có thể rất nhiều metric metadata nếu không lọc.
- `/targets/relabel_steps` là API thử nghiệm, không thiết kế để polling liên tục ở quy mô lớn.

### 23.1. Thực hành giảm tải

- Chọn `state=active` và `scrapePool=...` khi chỉ cần một job.
- Chọn `type=alert`, `rule_group[]=...` hoặc `exclude_alerts=true` khi xem rules inventory.
- Giới hạn `metric=...` và `match_target=...` cho metadata.
- Dùng cache/poll interval hợp lý theo nhịp scrape/rule evaluation.
- Tránh script mỗi vài giây scrape toàn bộ rules từ hàng chục servers.
- Khi cần pagination của rules, đọc đủ trang và phát hiện kết quả không nhất quán do reload.

### 23.2. Không coi polling API là nguồn lịch sử

Snapshots API mô tả trạng thái hiện tại. Nếu muốn biết target thường down bao nhiêu lần trong 24 giờ hoặc alert từng firing khi nào, cần:

- PromQL/range queries và retention cho metrics tương ứng.
- Synthetic `ALERTS` time series.
- Prometheus self-metrics.
- Lịch sử notification/incident event trong Alertmanager hoặc hệ thống on-call.
- Logs/audit theo chính sách.

Đừng lưu vô hạn mọi JSON response nếu không có mục tiêu/retention plan; nó có thể tạo dữ liệu vận hành trùng lặp và nhạy cảm.

## 24. Các lỗi thường gặp khi đọc trạng thái

| Triệu chứng | Hiểu sai hay nguyên nhân | Kiểm tra đúng |
| --- | --- | --- |
| `status="success"` nhưng target vẫn không scrape được | API request thành công không phải target up | `health,lastError,lastScrape` |
| Target có trong active nhưng báo Down | Active chỉ nghĩa là được lên lịch scrape | Endpoint/network/TLS/timeout |
| Target không trong active nên coi là Down | Có thể bị drop hoặc chưa discover | Dropped list, SD source |
| Dropped target mà hiểu là exporter lỗi | `drop` là quyết định relabeling | `discoveredLabels` và relabel rules |
| Dropped list trống nên cho rằng không có target bị drop | Bị giới hạn `keep_dropped_targets` hoặc không discover | Effective config và SD source |
| `/targets` trả up nhưng HTTP metric rỗng | Metric không export hoặc bị metric relabel | `/targets/metadata`, exposition, PromQL |
| Thấy `rules: []` sau filter | Có thể không match name/type/file | Bỏ filter và kiểm tra full groups |
| `type=alerting` trả không như kỳ vọng | Query filter dùng `type=alert` | Dùng giá trị filter từ docs |
| Có rule trong `/rules` nhưng không có alert trong `/alerts` | Rule inactive hoặc chưa qua `for` | Rule query, pending/firing states |
| Alert firing trong Prometheus nhưng không nhận pager | Vấn đề ở Alertmanager/receiver | `/alertmanagers` + Alertmanager API |
| `lastError=""` nhưng PromQL thiếu metric | Scrape thành công không đảm bảo từng metric | Metadata, metric relabeling |
| `up==0` không báo target mất | Target rời discovery → không còn series | Inventory kỳ vọng và absent logic |
| `/rules` health ok nhưng query kết quả rỗng | Query hợp lệ có thể không có match | Test expression trực tiếp |
| API thay fields sau nâng version | Endpoint/fields version-sensitive | Build info, API docs, tolerant parser |
| Python script ra Down=0 nhưng một target unknown | Chỉ lọc `health=down` | Theo dõi unknown/missing riêng |
| Target scrape khác giữa hai HA replicas | Bất đối xứng network/config | Gọi API từng server |
| Thấy `activeAt` là thời điểm gửi page | Nó là mốc alert active | Đối chiếu Alertmanager receiver |
| API 200 nhưng `data` thiếu như dự kiến | Filter/permission/proxy/API change | Kiểm tra JSON schema/version |
| Dùng metadata để kết luận remote-write series không tồn tại | Metadata API chỉ cho target-scraped metrics | Query data và nguồn ingest |
| `/service-discovery` UI được hiểu là API ổn định | Giao diện web, không phải API v1 được cam kết | Dùng `/targets`; thử nghiệm có kiểm soát |
| Tạo polling 1s trên toàn bộ Prometheus fleet | Tải API/JSON, tăng memory/network | Scoped polling, cache và rate limit |

## 25. Runbook điều tra: “Pods có nhưng metrics không xuất hiện”

Một tình huống minh họa: Kubernetes cho thấy `checkout` có ba Pods Ready, nhưng Grafana chỉ hiển thị hai `instance`.

### Bước 1 — Xác định đúng Prometheus server

Lấy `buildinfo`, `runtimeinfo` và URL. Xác nhận Grafana datasource trỏ tới đúng hệ thống/tenant/cluster; nếu HA, lấy cả hai replicas.

### Bước 2 — Đếm activeTargets của scrape pool

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/targets' \
  --data-urlencode 'state=active' \
  --data-urlencode 'scrapePool=checkout-api' |
  jq '.data.activeTargets
      | map({labels, health, lastError, scrapeUrl})'
```

Phân loại:

- Có đủ ba? Nếu có một `health=down`, xử lý scrape.
- Chỉ hai? Chuyển bước 3.
- Không có? Kiểm tra scrape config và SD source.

### Bước 3 — Xem droppedTargets

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/targets' \
  --data-urlencode 'state=dropped' \
  --data-urlencode 'scrapePool=checkout-api' |
  jq '.data.droppedTargets | map({scrapePool, discoveredLabels})'
```

Nếu Pod thứ ba xuất hiện, kiểm tra target relabeling. Nếu không xuất hiện, chưa kết luận: nó có thể không được discover hoặc dropped list đã bị giới hạn.

### Bước 4 — Kiểm tra discoveredLabels và nhãn sau relabel

Với một target active, so `discoveredLabels.__address__` và `labels.instance`. Kiểm tra namespace/pod/service selectors và `__meta_*` trong discovery.

Nếu mọi Pods đều discover nhưng một Pod bị drop, dùng relabel visualizer UI hoặc API thử nghiệm trên version hỗ trợ để xác định rule làm mất target.

### Bước 5 — Kiểm tra scrape URL và lastError

Nếu target active/down, xác định lỗi:

- Connection refused: exporter/port/listener.
- Timeout: network/latency, scrape timeout, exporter treo.
- 401/403: auth/authorization.
- TLS/certificate: trust/SNI/scheme.
- 404: metrics path sai.
- Parse error/sample limit: payload exporter không hợp lệ hoặc vượt giới hạn.

### Bước 6 — Kiểm tra metric thật

Nếu health up cho cả ba:

```promql
up{job="checkout-api"}
```

```promql
count by(instance) (
  http_requests_total{job="checkout-api"}
)
```

Tên `http_requests_total` chỉ minh họa; kiểm tra tên exporter thật và metric relabeling.

### Bước 7 — Xem rule nếu dashboard dùng recording metric

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/rules' \
  --data-urlencode 'type=record' |
  jq '.data.groups[].rules[] | {name, health, query}'
```

Nếu recording rule đã `sum by(job)`, nó **cố ý bỏ nhãn instance**. Không thể mong Grafana hiển thị ba instance từ metric đã tổng hợp. Nếu rule query lỗi hoặc mới reload, kiểm tra health/lastError.

### Bước 8 — Kiểm tra alert, không coi nó là tín hiệu duy nhất

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts' |
  jq '.data.alerts[] | {labels, state, activeAt}'
```

Nếu không có alert, rule có thể chưa nạp, pending, inactive hoặc không bao phủ target mất khỏi discovery. Không dùng “không có firing alert” để chứng minh metrics pipeline đầy đủ.

### Bước 9 — Xác nhận khôi phục

Sau sửa SD/relabel/scrape:

- API `/targets` cho đủ expected targets active và `health=up`.
- PromQL `up` và metrics ứng dụng xuất đúng labels/values.
- Rule groups không báo lỗi và recording series xuất hiện.
- Alerts phù hợp với trạng thái thực; không có alert masking.
- Dashboard/SLI trở lại với expected replica count.

## 26. Một bảng quyết định nhanh cho on-call

| Câu hỏi đầu tiên | API/chỉ số | Bước tiếp |
| --- | --- | --- |
| Prometheus có sống không? | `/-/healthy`, `/-/ready` | Kiểm tra network/server nếu thất bại |
| Có load đúng config không? | `/api/v1/status/config` | So rule_files/scrape_configs |
| Có khám phá targets không? | `/api/v1/targets?state=any` | So active/dropped/SD source |
| Target có bị relabel drop không? | `droppedTargets.discoveredLabels` | Xem relabel rules/visualizer |
| Target được scrape có lỗi không? | `activeTargets.health/lastError` | Network/auth/TLS/path/timeout |
| Metrics có được ingest không? | `/api/v1/query?query=up...` | Query metric, metric relabel |
| Rule có tồn tại không? | `/api/v1/rules` | Xem loaded name/file/group |
| Rule đánh giá có thành công? | `rules[].health/lastError` | Self-metrics, rule expression |
| Alert đang pending/firing? | `/api/v1/alerts` | Đọc activeAt/labels |
| Prometheus có Alertmanager endpoint? | `/api/v1/alertmanagers` | Kiểm tra Alertmanager connectivity |
| On-call đã nhận thông báo chưa? | Alertmanager/receiver API, logs | Routes/silences/inhibition/integration |

## 27. Bài tập tự kiểm tra

**Câu 1.** Một target nằm trong `activeTargets` nhưng có `health="down"`. Nó có “active” hay không?

*Đáp án:* Có. Active nói nó được lên lịch scrape; Down nói lần scrape gần nhất lỗi.

**Câu 2.** Một target nằm trong `droppedTargets`. Có thể kết luận exporter chết?

*Đáp án:* Không. Target bị loại bởi target relabeling; không được scrape theo job đó.

**Câu 3.** `discoveredLabels` và `labels` khác nhau ở giai đoạn nào?

*Đáp án:* `discoveredLabels` là labels từ SD trước target relabeling; `labels` là nhãn sau relabeling của active target.

**Câu 4.** Không thấy Pod trong active hay dropped. Có thể kết luận Pod không tồn tại trong Kubernetes không?

*Đáp án:* Không. Có thể SD không discover Pod do selector/RBAC/config, hoặc dropped list đã bị giới hạn; cần nguồn inventory độc lập.

**Câu 5.** Lệnh nào chỉ lấy alerting rules?

*Đáp án:* `GET /api/v1/rules?type=alert`. JSON output dùng `type="alerting"`.

**Câu 6.** `/api/v1/alerts` không có alert instance. Rule có chắc bị xóa?

*Đáp án:* Không. Rule có thể đang inactive, pending chưa xuất hiện vì chưa có matching series, hoặc chưa nạp. Dùng `/api/v1/rules` kiểm tra.

**Câu 7.** Một alert có `state="pending"` nghĩa là gì?

*Đáp án:* Điều kiện đã đúng nhưng chưa thỏa thời gian `for`; chưa firing theo Prometheus.

**Câu 8.** Alert firing có nghĩa receiver đã nhận page?

*Đáp án:* Không. Cần kiểm tra Prometheus→Alertmanager delivery, routing, silence/inhibition và receiver.

**Câu 9.** Vì sao `/api/v1/targets/metadata` không thấy metric được ingest qua remote write?

*Đáp án:* Endpoint phản ánh metadata từ targets scraped trực tiếp; không bảo đảm cho dữ liệu remote write/OTLP.

**Câu 10.** `state=dropped` có trả đầy đủ mọi target đã từng bị drop?

*Đáp án:* Không. Nó phản ánh targets bị drop hiện được giữ trong trạng thái discovery, giới hạn bởi `keep_dropped_targets` và không là historical log.

**Câu 11.** `health=up` và `status=success` trong cùng response có nghĩa giống nhau không?

*Đáp án:* Không. `status` là thành công API request; `health` là trạng thái scrape target.

**Câu 12.** Query `increase(up[15m])` có phù hợp đếm scrape failures không?

*Đáp án:* Không. `up` là gauge; sử dụng `count_over_time(up[15m]) - sum_over_time(up[15m])` để đếm samples có giá trị 0 trong khoảng khi series hiện diện.

**Câu 13.** Một rule output bị thiếu `instance`. Có thể truy lại instance qua `/api/v1/alerts` không?

*Đáp án:* Không chắc. Nếu recording expression đã `sum by(job)` bỏ instance, nó không còn trong output; sửa recording rule hoặc query raw metrics.

**Câu 14.** API nào hỗ trợ xem relabeling step-by-step? Có ổn định không?

*Đáp án:* `/api/v1/targets/relabel_steps` trên bản hỗ trợ, nhưng được ghi rõ là thử nghiệm, có thể thay đổi/loại bỏ.

**Câu 15.** Tại sao không cần chạy `/-/reload` để xem trạng thái?

*Đáp án:* Những endpoint `GET` trong bài chỉ đọc. Reload là hành động quản trị thay đổi config/rules, cần quyền và quy trình.

**Câu 16.** Hai Prometheus HA replicas báo health của cùng target khác nhau. Kết luận?

*Đáp án:* Có thể khác network/config/discovery phase. Cần gọi API trực tiếp từng replica, so scrapeUrl, labels, lastError, lastScrape và build/config.

**Câu 17.** `rule_group[]=checkout` không trả group mặc dù server có rules. Vì sao?

*Đáp án:* Tên group không khớp, client URL encoding sai, rule không nạp hoặc filter/version khác. Kiểm tra `/api/v1/rules` không filter và build info.

**Câu 18.** Trong JSON, `"value":"1e+00"` là kiểu gì?

*Đáp án:* Chuỗi biểu diễn số sample; client phải parse nếu muốn tính toán.

## 28. Checklist nghiệm thu một công cụ đọc trạng thái Prometheus

- [ ] Gọi đúng Prometheus server/version, không nhầm Alertmanager hoặc query frontend.
- [ ] Mọi HTTP request có timeout hợp lý và kiểm tra cả HTTP status lẫn JSON `status`.
- [ ] Parser xử lý thiếu optional fields, `warnings`/`infos` và schema version khác nhau.
- [ ] `activeTargets` và `droppedTargets` được đọc như hai loại trạng thái khác nhau.
- [ ] `health` và `lastError` được dùng để kiểm tra scrape, không dựa chỉ vào `active`.
- [ ] Phân biệt `discoveredLabels`/`labels` và target relabeling/metric relabeling.
- [ ] Số dropped targets được ghi là “retained”, không phải lịch sử đầy đủ.
- [ ] Lọc `scrapePool`/`state` khi chỉ cần một job; không lấy toàn bộ dữ liệu với tần suất quá cao.
- [ ] Đối chiếu `/rules` cho loaded definitions và `/alerts` cho pending/firing instances.
- [ ] Dùng filter `type=alert|record` đúng theo API request.
- [ ] Không coi API rule health ok là query có sample hoặc alert đã delivered.
- [ ] Xác minh `/alertmanagers` và Alertmanager receiver khi cần end-to-end paging.
- [ ] Có kiểm tra source discovery/inventory cho targets không xuất hiện trong cả active/dropped.
- [ ] Theo dõi metadata/labels/metric relabeling khi scrape thành công nhưng metric rỗng.
- [ ] Có phân biệt các Prometheus replicas trong HA.
- [ ] URL/credentials được bảo vệ, không công bố raw JSON có topology/metadata nhạy cảm.
- [ ] Script kiểm tra chỉ đọc, không tự reload/quit/delete series.
- [ ] Test với một target healthy, một Down, một Dropped, một alert pending/firing.
- [ ] Có runbook cho kết quả trống, HTTP error và API version không tương thích.

## 29. Tổng kết

- **`GET /api/v1/targets`** là điểm đầu tiên để quan sát scrape/discovery: `activeTargets` được lên lịch scrape, `droppedTargets` bị target relabeling loại. **Active không đồng nghĩa Up; Dropped không đồng nghĩa Down.**
- **`discoveredLabels`** mô tả labels trước target relabeling; **`labels`** mô tả bộ nhãn sau relabeling. So hai tập này giúp hiểu vì sao địa chỉ và `job/instance` thay đổi.
- Các trường **`health`, `lastError`, `lastScrape`, `scrapeUrl`** giúp phân biệt lỗi timeout, port, TLS/auth, metrics path và target stale.
- **Không có target trong hai danh sách** chưa đủ kết luận; cần kiểm tra SD source, selector/RBAC và giới hạn `keep_dropped_targets`.
- **`GET /api/v1/rules`** trả rule groups và recording/alerting rules đã nạp. Request filter dùng `type=record|alert`; trong JSON thường là `recording|alerting`.
- **`GET /api/v1/alerts`** trả alert instances active (`pending`/`firing`), **không** liệt kê mọi rule inactive. Firing trong Prometheus chưa có nghĩa Alertmanager/receiver đã gửi thành công.
- **Service discovery UI** và API thử nghiệm `/api/v1/targets/relabel_steps` hỗ trợ phân tích relabel, nhưng cần kiểm tra version và không mặc định là stable contract.
- **`/api/v1/targets/metadata`** chỉ giúp với metadata scraped trực tiếp từ targets; cần `/api/v1/query` để xác nhận samples/TSDB.
- Dùng **`/api/v1/status/config`, `/runtimeinfo`, `/buildinfo` và `/api/v1/alertmanagers`** để đối chiếu config/reload/version/delivery target.
- Để chẩn đoán đúng, nối bằng chứng theo **SD → relabel → scrape → TSDB → rules → alerts → Alertmanager**. Giữ scripts đọc trạng thái an toàn, có timeout và giới hạn polling.

### Tài liệu tham khảo chính thức

- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): response envelope, targets, rules, alerts, target metadata, alertmanagers, status.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, SD, `relabel_configs`, `keep_dropped_targets`, `rule_files`.
- [Prometheus — Service discovery: target relabeling visualizer](https://prometheus.io/blog/2025/12/02/visualizing-target-relabeling-rules-in-the-prometheus-ui/): giao diện trực quan hóa quy tắc relabel trong các bản hỗ trợ.
- [Prometheus — File-based service discovery](https://prometheus.io/docs/guides/file-sd/): mô hình file SD và cập nhật target groups.
- [Prometheus — Writing HTTP service discovery](https://prometheus.io/docs/prometheus/latest/http_sd/): payload JSON SD source và cách Prometheus gọi endpoint đó.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant vector, sample timestamps, lookback, staleness.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `count_over_time`, `sum_over_time`, `absent`, `rate`.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): group evaluation và rule output.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, pending/firing, `ALERTS` time series.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): `/-/healthy`, `/-/ready` và phân biệt read với lifecycle endpoints.
- [Prometheus Alertmanager — API v2](https://prometheus.io/docs/alerting/latest/alerts_api/): API riêng của Alertmanager và những lưu ý phiên bản.
