# Đọc nhãn, giá trị nhãn và metadata của chuỗi

## 1. Vì sao cần đọc metadata qua Prometheus HTTP API?

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus thu thập metrics dạng chuỗi thời gian thông qua scrape, service discovery và relabeling, lưu vào TSDB, sau đó hỗ trợ truy vấn PromQL, recording/alerting rules và dashboard Grafana. Trước khi viết một truy vấn đáng tin cậy, người vận hành cần biết **metrics nào thật sự có trong Prometheus, chúng mang nhãn nào, nhãn có những giá trị gì và metric có ý nghĩa gì**.

Ví dụ, một dashboard lỗi HTTP cần lọc `job="checkout"`, `code=~"5.."`. Nhưng nếu exporter thực tế dùng nhãn `status` thay vì `code`, hoặc job đã được đổi thành `checkout-api` bằng relabeling, truy vấn có thể trả vector rỗng. Kiểm tra nhãn qua HTTP API giúp phân biệt **sai bộ lọc** với **mất dữ liệu** và tránh đoán theo tên file cấu hình.

Bài thuộc chương **HTTP API** và tập trung vào năm endpoint:

```text
GET/POST /api/v1/labels
GET      /api/v1/label/<label_name>/values
GET/POST /api/v1/series
GET      /api/v1/metadata
GET      /api/v1/targets/metadata
```

Một endpoint truy vấn bổ trợ là `GET/POST /api/v1/query`, dùng khi cần xem **mẫu gần thời điểm đánh giá** chứ không chỉ định danh series.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **tên nhãn**, **giá trị nhãn**, **bộ nhãn định danh series**, và **metadata của metric** gồm `type`, `help`, `unit`.
2. Gọi đúng endpoint, sử dụng `match[]`, `start`, `end`, `metric`, `match_target` và URL encoding an toàn.
3. Đọc phản hồi JSON, kiểm tra `status`, `data`, `errorType`, `warnings`/`infos` trước khi dùng trong script.
4. Giải thích vì sao kết quả `/series` hoặc `/labels` **không chứng minh series đang có sample mới**.
5. Sử dụng API để debug service discovery, relabeling, cardinality, biến Grafana và metadata không nhất quán giữa exporters.
6. Thiết kế truy vấn và script chỉ đọc, có giới hạn phạm vi và không làm lộ dữ liệu nhãn nhạy cảm.

> Tất cả tên service, job, instance, URL và dữ liệu JSON trong bài là **ví dụ giả lập**. Các lệnh `curl` chỉ chạy được khi Prometheus được triển khai tại địa chỉ tương ứng và người thực hiện có quyền truy cập.

## 2. Bốn lớp thông tin cần phân biệt

Giả sử exporter công bố một sample:

```text
http_requests_total{job="checkout",instance="checkout-a:8080",method="GET",code="200"} 12540
```

Trong Prometheus, mẫu này có **giá trị** `12540` tại một **timestamp**. Các thành phần khác:

| Thành phần | Ví dụ | Câu hỏi được trả lời |
| --- | --- | --- |
| **Tên metric** | `http_requests_total` | Đại lượng nào được đo? |
| **Tên nhãn** | `job`, `instance`, `method`, `code` | Có những chiều dữ liệu nào? |
| **Giá trị nhãn** | `checkout`, `GET`, `200` | Chiều ấy nhận những giá trị nào? |
| **Bộ nhãn series** | Tên metric cùng nhãn `job/instance/method/code` | Một chuỗi thời gian cụ thể là chuỗi nào? |
| **Metric metadata** | `type=counter`, `help=...`, `unit=...` | Đại lượng có kiểu và cách diễn giải nào? |
| **Sample** | `[timestamp, "12540"]` | Metric có giá trị gì ở thời điểm query? |

Một **series** được định danh bằng tên metric và tập nhãn. Trong dữ liệu API, tên metric thường được biểu diễn qua nhãn đặc biệt `__name__`:

```json
{
  "__name__": "http_requests_total",
  "job": "checkout",
  "instance": "checkout-a:8080",
  "method": "GET",
  "code": "200"
}
```

Đối tượng này là **label set của series**, chưa có timestamp hay giá trị sample. Muốn đọc sample thực tế, dùng `/api/v1/query` hoặc `/api/v1/query_range`; muốn biết kiểu/HELP/UNIT của metric, dùng `/api/v1/metadata` hoặc `/api/v1/targets/metadata`.

### 2.1. Sơ đồ các tầng metadata

```mermaid
flowchart TD
    A["Exporter exposition<br/>HELP / TYPE / UNIT, samples"] --> B["Prometheus scrape"]
    B --> C["Target relabel + metric relabel"]
    C --> D["TSDB: series label sets + samples"]
    B --> M["Metadata từ target<br/>type, help, unit"]
    D --> E["/api/v1/labels<br/>Danh sách tên nhãn"]
    D --> F["/api/v1/label/.../values<br/>Giá trị của một nhãn"]
    D --> G["/api/v1/series<br/>Bộ nhãn của từng series"]
    D --> H["/api/v1/query<br/>Giá trị sample/query result"]
    M --> I["/api/v1/metadata<br/>Metadata theo metric"]
    M --> J["/api/v1/targets/metadata<br/>Metadata kèm target"]
```

**Lưu ý:** sơ đồ mô tả quan hệ khái niệm, không có nghĩa các endpoint luôn truy vấn cùng một kho lưu trữ hoặc dùng cùng khoảng thời gian. Chẳng hạn metadata về `HELP/TYPE/UNIT` phụ thuộc thông tin exporter được Prometheus thu thập, còn danh sách series liên quan đến chỉ mục TSDB.

### 2.2. Nhãn trong service discovery không nhất thiết là nhãn trong TSDB

Khi dùng Kubernetes service discovery, Prometheus có thể có nhãn nội bộ như `__meta_kubernetes_pod_name` ở giai đoạn khám phá. Những nhãn dạng `__meta_*` phục vụ relabeling và **thường không được lưu vào time series cuối cùng**. Nếu muốn query theo Pod, phải chuyển metadata cần giữ sang nhãn bình thường (ví dụ `pod`), theo chính sách cardinality phù hợp.

Vì vậy `/api/v1/labels` trả về nhãn trong dữ liệu đã lưu, **không phải danh sách đầy đủ metadata khám phá target**. Để debug các nhãn trước/sau target relabeling, hãy xem trang Service Discovery hoặc endpoint `/api/v1/targets` với `discoveredLabels` và `labels` của target.

## 3. Bản đồ HTTP API: endpoint nào cho câu hỏi nào?

| Câu hỏi vận hành | Endpoint | Dữ liệu trả về |
| --- | --- | --- |
| Prometheus biết những **tên nhãn** nào? | `/api/v1/labels` | Mảng chuỗi tên nhãn |
| Nhãn `job` có những **giá trị** nào? | `/api/v1/label/job/values` | Mảng giá trị chuỗi |
| Những series nào khớp `up{job="node"}`? | `/api/v1/series` | Mảng đối tượng label set |
| Metric `http_requests_total` có TYPE/HELP/UNIT gì? | `/api/v1/metadata` | Object theo metric, mỗi metric có các metadata entries |
| Target nào công bố metadata của metric ấy? | `/api/v1/targets/metadata` | Mảng metadata entries kèm nhãn target |
| Một instance có `up=1` ở thời điểm này không? | `/api/v1/query` | Kết quả PromQL, gồm metric và sample |
| Target nào đang được scrape hoặc bị loại? | `/api/v1/targets` | Thông tin trạng thái target, không phải series metadata thuần |

**Đừng dùng một endpoint cho mọi mục đích.** Danh sách giá trị `instance` có thể bao gồm instance cũ; nó không chứng minh endpoint đang UP. Metadata nói `type=counter` nhưng không cung cấp tốc độ request. Và `/series` liệt kê danh tính series chứ không trả giá trị sample.

## 4. Chuẩn bị gọi API: base URL, encoding và JSON

HTTP API ổn định của Prometheus nằm dưới đường dẫn gốc:

```text
http://localhost:9090/api/v1
```

Khi gọi remote server, thay bằng địa chỉ nội bộ/HTTPS qua proxy được phép. Không mặc định một Prometheus production có thể truy cập công khai từ laptop.

### 4.1. Cấu trúc kết quả thành công

```json
{
  "status": "success",
  "data": [
    "job",
    "instance",
    "__name__"
  ]
}
```

Đây là **minh họa shape JSON**, không phải danh sách tên nhãn đầy đủ hay thứ tự chuẩn. Khi server có cảnh báo/chú thích, phản hồi có thể còn trường `warnings` và `infos`.

### 4.2. Cấu trúc lỗi

```json
{
  "status": "error",
  "errorType": "bad_data",
  "error": "example of an invalid request",
  "data": null
}
```

Đây là **ví dụ mô phỏng**, không phải thông báo lỗi nguyên văn từ Prometheus. API dùng HTTP status code thích hợp cho lỗi đầu vào, execution, internal error hoặc timeout. Một script không nên chỉ kiểm tra “body có chữ data” hay “curl chạy xong”: cần kiểm tra **HTTP status code** và trường `status`.

### 4.3. Dùng `curl -G --data-urlencode` để tránh lỗi ký tự

PromQL selectors chứa dấu ngoặc nhọn, nháy kép và ký tự đặc biệt. Nên dùng:

```bash
curl -fsS -G 'http://localhost:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="node"}'
```

`-G` đặt các tham số dữ liệu vào **URL query string** của yêu cầu GET; `--data-urlencode` mã hóa tên/giá trị đúng cách. Với `curl -fsS`, HTTP 4xx/5xx thường làm exit code khác 0 thay vì để script âm thầm xử lý response body như thành công.

Để xem cấu trúc dễ hơn, nếu máy có `jq`:

```bash
curl -fsS -G 'http://localhost:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="node"}' \
  | jq .
```

Tránh viết một URL thủ công chứa nhiều dấu `{`, `}`, `[`, `]` vì shell, công cụ HTTP hoặc reverse proxy có thể xử lý chúng khác nhau. Đặc biệt tham số tên `match[]` là tên literal có ngoặc vuông, **không phải** cú pháp mảng của shell.

### 4.4. Thời gian và giới hạn

Nhiều endpoint discovery hỗ trợ `start` và `end` ở định dạng **RFC3339** hoặc **Unix timestamp tính bằng giây**, ví dụ:

```text
2026-12-06T02:00:00Z
2026-12-06T03:00:00Z
```

Các tham số thời gian giúp **thu hẹp phạm vi**, nhưng không nên hiểu là một bảo đảm lọc chính xác tới từng sample đối với API metadata của series. Một số endpoint có `limit`; giới hạn số kết quả giúp bảo vệ UI/script nhưng không thay thế việc thu hẹp selector, và cú pháp/ý nghĩa cụ thể của `limit` tùy endpoint và phiên bản.

## 5. Lấy danh sách tên nhãn với `/api/v1/labels`

**Endpoint:**

```http
GET /api/v1/labels
POST /api/v1/labels
```

Mục đích là biết những **tên nhãn** như `job`, `instance`, `code`, `method`, `namespace`, `pod` hoặc `le` xuất hiện trong dữ liệu có thể khám phá. Kết quả **không phải** danh sách giá trị của từng nhãn.

### 5.1. Ví dụ lấy toàn bộ tên nhãn

```bash
curl -fsS 'http://localhost:9090/api/v1/labels' | jq .
```

Một phản hồi giả lập:

```json
{
  "status": "success",
  "data": [
    "__name__",
    "code",
    "instance",
    "job",
    "le",
    "method",
    "service"
  ]
}
```

Điều này cho biết Prometheus biết một nhãn tên `code`, **không chứng minh mọi metric đều có `code`**. Một query HTTP sử dụng `code` còn cần đúng metric và tập series liên quan.

### 5.2. Giới hạn tên nhãn theo một selector

Muốn biết tập nhãn **liên quan đến job checkout**, thay vì thu toàn bộ TSDB:

```bash
curl -fsS -G 'http://localhost:9090/api/v1/labels' \
  --data-urlencode 'match[]={job="checkout"}' \
  | jq -r '.data[]'
```

**Cách đọc:** `match[]={job="checkout"}` là selector PromQL tìm những series có nhãn `job="checkout"`; API trả danh sách tên nhãn tìm thấy trong phạm vi ấy.

Không nhầm `match[]` với `query=...`. Endpoint `/labels` nhận **series selector**, không chạy tùy ý một biểu thức tổng hợp như `sum(rate(...))`. Khi cần kết quả từ phép tính, dùng `/api/v1/query`.

### 5.3. Thêm khoảng thời gian

```bash
curl -fsS -G 'http://localhost:9090/api/v1/labels' \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}' \
  --data-urlencode 'start=2026-12-06T02:00:00Z' \
  --data-urlencode 'end=2026-12-06T03:00:00Z' \
  | jq -r '.data[]'
```

API này hỗ trợ `start`, `end` và `match[]` để giảm phạm vi, nhưng vì tối ưu chỉ mục TSDB, nó **có thể trả tên nhãn của series không thực sự có sample trong khoảng đã chỉ định**. Đây là đặc điểm cần nhớ khi debugging một instance đã dừng từ trước.

### 5.4. Hai selectors với `match[]` lặp lại

```bash
curl -fsS -G 'http://localhost:9090/api/v1/labels' \
  --data-urlencode 'match[]=up{job="checkout"}' \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}' \
  | jq .
```

Các tham số `match[]` lặp lại chọn **hợp** các series khớp ít nhất một selector; tập tên nhãn trả về có thể rộng hơn từng selector riêng. Đây không phải phép giao “vừa thuộc `up` vừa thuộc `http_requests_total`”.

### 5.5. Khi kết quả nhãn không có thứ bạn mong đợi

Giả sử ứng dụng có metadata Pod trong Kubernetes nhưng API không thấy nhãn `pod`. Các khả năng:

- Prometheus discovery thấy `__meta_kubernetes_pod_name` nhưng **không có rule giữ lại thành nhãn `pod`**.
- Target được scrape bằng một cấu hình khác dự kiến (job, namespace, cluster khác).
- Nhãn bị loại ở `target relabeling` hoặc `metric_relabel_configs`.
- Selector `match[]`, khoảng thời gian hoặc metric name không khớp.
- Exporter không thực sự công bố nhãn mà dashboard giả định.

Kiểm tra `/api/v1/targets`, đầu ra exporter, cấu hình relabeling và `/api/v1/series`. **Không vội đổi dashboard thành regex `.*` cho mọi nhãn**; làm vậy có thể che sai phạm vi và tăng chi phí query.

## 6. Lấy giá trị của một nhãn với `/api/v1/label/<name>/values`

**Endpoint:**

```http
GET /api/v1/label/<label_name>/values
```

Đây là phép khám phá **giá trị của một nhãn**. Nếu phần 5 trả “có nhãn `job`”, phần này trả “`job` có những giá trị như `checkout`, `node` hay `prometheus`”.

### 6.1. Giá trị nhãn `job`

```bash
curl -fsS 'http://localhost:9090/api/v1/label/job/values' | jq .
```

Ví dụ:

```json
{
  "status": "success",
  "data": [
    "checkout",
    "node",
    "prometheus"
  ]
}
```

Những giá trị này có thể dùng để xây **danh sách chọn job** trong một công cụ vận hành, nhưng khi dùng trong dashboard hoặc script cần hiểu đây là dữ liệu được tìm từ TSDB, **không bảo đảm mọi job đều đang chạy khỏe**.

### 6.2. Giá trị `instance` trong một job cụ thể

```bash
curl -fsS -G 'http://localhost:9090/api/v1/label/instance/values' \
  --data-urlencode 'match[]=up{job="checkout"}' \
  | jq -r '.data[]'
```

Ví dụ đầu ra:

```text
checkout-a:8080
checkout-b:8080
checkout-old:8080
```

`checkout-old:8080` có thể là instance cũ còn dấu trong TSDB; không được kết luận hiện còn target đang scrape chỉ vì nó xuất hiện ở đây. Đối chiếu với:

```promql
up{job="checkout"}
```

hoặc `/api/v1/targets?state=active` để phân biệt series còn lịch sử với target hiện được quản lý.

### 6.3. Giá trị nhãn `code` cho metric HTTP

```bash
curl -fsS -G 'http://localhost:9090/api/v1/label/code/values' \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}' \
  | jq -r '.data[]'
```

Ví dụ kết quả:

```text
200
404
500
503
```

Để kiểm tra hệ thống có dùng `status` thay `code`, có thể xem danh sách nhãn (phần 5), rồi truy vấn `/api/v1/label/status/values`. **Chọn metric cụ thể qua `match[]` rất quan trọng**, vì `code` của gRPC có thể không mang cùng ngữ nghĩa với HTTP status code.

### 6.4. Giá trị đặc biệt `__name__` để tìm tên metric

Tên metric cũng là một nhãn đặc biệt trong dữ liệu series. Có thể lấy:

```bash
curl -fsS 'http://localhost:9090/api/v1/label/__name__/values' \
  | jq -r '.data[]'
```

Danh sách có thể rất lớn ở một Prometheus có nhiều exporters. Không coi việc tải tất cả metric names mỗi lần người dùng gõ chữ là phương án hiệu quả cho một hệ thống có cardinality cao. Nên cache hợp lý, thu hẹp các selector khi có thể hoặc sử dụng API tìm kiếm phù hợp **nếu phiên bản và feature flag hỗ trợ**.

### 6.5. Giá trị `le` trong classic histogram

```bash
curl -fsS -G 'http://localhost:9090/api/v1/label/le/values' \
  --data-urlencode 'match[]=http_request_duration_seconds_bucket{job="checkout"}' \
  | jq -r '.data[]'
```

Ví dụ:

```text
+Inf
0.1
0.3
0.5
1
```

Kết quả là **các giá trị chuỗi**. Không coi thứ tự liệt kê là thứ tự số học của ranh giới bucket; ở ứng dụng cần sắp xếp theo số nếu muốn trình bày tăng dần, xử lý riêng giá trị `+Inf`. Khi dùng `histogram_quantile()` cho **classic histogram**, nhãn `le` là một phần cấu trúc phân phối, không được xóa bừa để giảm cardinality.

### 6.6. Label name có ký tự đặc biệt

Với metric label names có ký tự không tiện đặt trong URL path (đặc biệt dấu `/`), tài liệu Prometheus hiện hành hỗ trợ một phương pháp **Values Escaping** cho path `/api/v1/label/<label_name>/values`. Ví dụ label tên `http.status_code` có thể biểu diễn trong path thành:

```text
/api/v1/label/U__http_2e_status_code/values
```

Các tên nhãn phổ biến như `job`, `instance`, `pod` không cần mã hóa đặc biệt này. Tránh tự xây path bằng cách nối tên nhãn từ input không kiểm soát; dùng quy tắc escape đúng phiên bản để không gây lỗi hoặc path injection.

## 7. Liệt kê bộ nhãn của từng series bằng `/api/v1/series`

**Endpoint:**

```http
GET /api/v1/series
POST /api/v1/series
```

Tham số quan trọng:

- **`match[]`:** ít nhất một series selector bắt buộc, có thể lặp nhiều lần.
- **`start` / `end`:** giới hạn khoảng quan sát cần khám phá; metadata index có thể trả thêm series không có sample đúng khoảng.
- **`limit`:** giới hạn số series trả ra khi endpoint/phiên bản hỗ trợ.

### 7.1. Liệt kê các series `up` của job checkout

```bash
curl -fsS -G 'http://localhost:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="checkout"}' \
  | jq .
```

Ví dụ:

```json
{
  "status": "success",
  "data": [
    {
      "__name__": "up",
      "job": "checkout",
      "instance": "checkout-a:8080"
    },
    {
      "__name__": "up",
      "job": "checkout",
      "instance": "checkout-b:8080"
    }
  ]
}
```

Hai objects biểu diễn **hai series khác danh tính**, nhưng không cho biết giá trị `up` là 1 hay 0. Đọc giá trị bằng `/api/v1/query?query=up{job="checkout"}` (với URL encoding đúng).

### 7.2. Giới hạn theo thời gian và nhãn

```bash
curl -fsS -G 'http://localhost:9090/api/v1/series' \
  --data-urlencode 'match[]=http_requests_total{job="checkout",code=~"5.."}' \
  --data-urlencode 'start=2026-12-06T02:00:00Z' \
  --data-urlencode 'end=2026-12-06T03:00:00Z' \
  --data-urlencode 'limit=1000' \
  | jq .
```

Selector tìm các series có `code` khớp regex 5xx. Kết quả là label sets như `{__name__,job,instance,code,method}`, chứ không phải tổng số lỗi hay counter increase trong giờ. Để tính lượng lỗi thực tế theo cửa sổ, cần query PromQL với `increase()` hoặc `rate()`.

### 7.3. Nhiều selector tạo hợp các series

```bash
curl -fsS -G 'http://localhost:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="checkout"}' \
  --data-urlencode 'match[]=process_start_time_seconds{job="checkout"}' \
  | jq '.data'
```

Kết quả là **các series khớp selector A hoặc selector B**, không phải kết quả JOIN hai metric theo `instance`. Muốn ghép nhãn/giá trị hai metrics, cần PromQL vector matching hoặc xử lý dữ liệu rõ ngữ nghĩa ở phía client.

### 7.4. Khi URL quá dài: dùng POST form

Đối với nhiều selectors hoặc bộ lọc dài, HTTP URL có thể vượt giới hạn reverse proxy:

```bash
curl -fsS -X POST 'http://localhost:9090/api/v1/series' \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'match[]=up{job="checkout"}' \
  --data-urlencode 'match[]=process_start_time_seconds{job="checkout"}'
```

Endpoint `/series` hỗ trợ POST với form-urlencoded; không phải gửi một JSON body tùy ý. Lưu ý `/api/v1/label/<name>/values` trong tài liệu API chuẩn được mô tả là **GET**, nên không suy rằng endpoint nào cũng nhận POST.

### 7.5. Khác biệt giữa `/series` và `/targets`

Một series cũ có thể còn trong TSDB trong khi target đã bị loại khỏi service discovery. Endpoint `/api/v1/series` có thể vẫn liệt kê label set đó; ngược lại `/api/v1/targets` mô tả **trạng thái các target mà Prometheus hiện quản lý và thông tin target bị loại còn được giữ**.

Do đó khi điều tra một service:

1. Dùng `/series` để xem **danh tính chuỗi và nhãn** đang/đã xuất hiện trong dữ liệu.
2. Dùng `/targets` hoặc Status → Targets để xem **active scrape targets** và trạng thái UP/DOWN tương ứng.
3. Dùng `/query` để biết **giá trị sample khả dụng tại thời điểm đánh giá**.

Không gộp ba nguồn này thành một khái niệm “mọi instance còn sống”.

## 8. Đọc TYPE, HELP và UNIT qua `/api/v1/metadata`

Một bộ nhãn series chỉ nói **series có những chiều nào**. Nếu muốn biết metric đại diện cho counter, gauge hay histogram và được mô tả như thế nào, cần đọc **metric metadata**.

**Endpoint:**

```http
GET /api/v1/metadata
```

Tham số thường dùng:

| Tham số | Mục đích |
| --- | --- |
| `metric=<name>` | Chỉ lấy metadata của metric được yêu cầu; bỏ qua để xem nhiều metrics |
| `limit=<number>` | Giới hạn số tên metric được trả |
| `limit_per_metric=<number>` | Giới hạn số metadata entries của mỗi tên metric |

### 8.1. Lấy metadata của một counter

```bash
curl -fsS -G 'http://localhost:9090/api/v1/metadata' \
  --data-urlencode 'metric=http_requests_total' \
  | jq .
```

Phản hồi giả lập, lấy đơn giản một metric:

```json
{
  "status": "success",
  "data": {
    "http_requests_total": [
      {
        "type": "counter",
        "help": "Total number of HTTP requests processed.",
        "unit": ""
      }
    ]
  }
}
```

Cách diễn giải:

- **`type="counter"`**: đây là metric có ngữ nghĩa bộ đếm tích lũy; thường dùng `rate()`/`increase()` khi tính tốc độ/lượng tăng.
- **`help`**: câu mô tả do instrumentation/exporter cung cấp; hữu ích để phân biệt request, error, queue size hoặc CPU time.
- **`unit`**: metadata đơn vị do exporter cung cấp, có thể là chuỗi rỗng. **Không tự hiểu chuỗi rỗng là metric không có đơn vị**; nhiều exporter chưa khai báo UNIT dù tên metric có hậu tố `_seconds`, `_bytes`.

### 8.2. Một metric có thể có nhiều metadata entries

Trong hệ thống nhiều exporters, cùng tên metric có thể được các targets công bố với HELP khác nhau:

```json
{
  "status": "success",
  "data": {
    "http_requests_total": [
      {
        "type": "counter",
        "help": "All HTTP requests.",
        "unit": ""
      },
      {
        "type": "counter",
        "help": "Requests handled by the web server.",
        "unit": ""
      }
    ]
  }
}
```

API trả **danh sách metadata objects duy nhất** của tên metric từ những targets liên quan; không phải một metadata duy nhất được bảo đảm đúng cho mọi instance. Nếu `type` hoặc `help` khác giữa exporters, cần điều tra instrumentation, phiên bản thư viện hoặc việc trùng tên metric nhưng khác ngữ nghĩa.

**Không giải quyết bằng cách chọn đại entry đầu tiên.** Metadata khác nhau có thể làm dashboard và alert tính lẫn những metric vốn không cùng ý nghĩa, đặc biệt khi aggregate bằng `sum by(job)` hoặc gom các replica có phiên bản khác.

### 8.3. Vì sao `/metadata` không phải “mọi metric series đang có”?

Endpoint này phản ánh **metadata từ metrics hiện được Prometheus scrape trực tiếp ở targets**; nó không phải thống kê đầy đủ mọi series còn nằm trong TSDB. Một số metric lịch sử có thể vẫn xuất hiện ở `/series` hoặc `/label/__name__/values` trong khi metadata không còn sẵn.

Ngược lại, metadata có thể tồn tại trong bối cảnh metric đã được biết qua target scrape nhưng **không chứng minh có sample hữu ích tại đúng thời điểm query**. Muốn xác minh dữ liệu hiện tại phải chạy `/api/v1/query`.

Đặc biệt, metadata của metrics được **remote write** hoặc **OTLP push** vào Prometheus không nhất thiết hiện trong các endpoint metadata lấy từ targets được scrape trực tiếp. Không diễn giải metadata rỗng là kết luận “Prometheus chưa từng có metric này”.

## 9. Đọc metadata theo target với `/api/v1/targets/metadata`

Khi hai exporters cùng công bố tên metric nhưng `HELP/TYPE/UNIT` khác nhau, cần biết **target nào cung cấp metadata nào**.

**Endpoint:**

```http
GET /api/v1/targets/metadata
```

Các tham số:

- **`metric`:** lọc một tên metric; nếu bỏ qua có thể liệt kê metadata của nhiều metrics.
- **`match_target`:** selector nhãn của target, ví dụ `{job="checkout"}`.
- **`limit`:** giới hạn số **targets** cần xem, không phải số series metric hay số samples.

### 9.1. Xem metadata của một metric từ job

```bash
curl -fsS -G 'http://localhost:9090/api/v1/targets/metadata' \
  --data-urlencode 'metric=http_requests_total' \
  --data-urlencode 'match_target={job="checkout"}' \
  --data-urlencode 'limit=10' \
  | jq .
```

Ví dụ phản hồi:

```json
{
  "status": "success",
  "data": [
    {
      "target": {
        "job": "checkout",
        "instance": "checkout-a:8080"
      },
      "type": "counter",
      "help": "All HTTP requests.",
      "unit": ""
    },
    {
      "target": {
        "job": "checkout",
        "instance": "checkout-b:8080"
      },
      "type": "counter",
      "help": "Requests handled by the web server.",
      "unit": ""
    }
  ]
}
```

Đây là hai metadata objects với **hai bộ nhãn target khác nhau**. Nhờ đó, người vận hành biết hai instances dùng mô tả khác nhau để điều tra bản client library, deployment và dữ liệu exposition thực tế.

### 9.2. Khi không lọc `metric`

```bash
curl -fsS -G 'http://localhost:9090/api/v1/targets/metadata' \
  --data-urlencode 'match_target={job="checkout",instance="checkout-a:8080"}' \
  | jq '.data'
```

Khi yêu cầu nhiều metric metadata của target, mỗi entry có thể chứa thêm trường `metric` để chỉ rõ tên metric mà metadata thuộc về.

**Phân biệt `match_target` với `match[]`:**

| Endpoint | Tham số selector | Chọn đối tượng |
| --- | --- | --- |
| `/api/v1/series` | `match[]=http_requests_total{job="checkout"}` | Time series theo tên metric + labels |
| `/api/v1/labels` | `match[]=up{job="checkout"}` | Series dùng để khám phá nhãn |
| `/api/v1/targets/metadata` | `match_target={job="checkout"}` | **Scrape targets** theo target labels |

Không thay `match_target` bằng `match[]` trong request target metadata; server có thể bỏ qua tham số không hỗ trợ hoặc xử lý lỗi tùy phiên bản.

### 9.3. Giới hạn và độ ổn định

Theo tài liệu Prometheus, metadata endpoints này **có trạng thái experimental** và có thể thay đổi trong các phiên bản sau. Chúng chỉ trả metadata của targets phù hợp được Prometheus scrape trực tiếp, **không phải** mọi dữ liệu đi vào qua remote-write hoặc OTLP.

Nếu cần tích hợp lâu dài, khóa phiên bản tương thích, kiểm thử contract của API và xử lý trường hợp metadata thiếu/đổi shape. Không dùng metadata như một nguồn bắt buộc để hệ thống ứng dụng “sống được” nếu mục đích chỉ là hiện một tooltip trong dashboard.

## 10. Khi cần giá trị mẫu, hãy dùng `/api/v1/query`

Các endpoint trước giải quyết **khám phá tên và bộ nhãn**. Khi muốn xác minh một instance còn được scrape thành công hay giá trị counter ở thời điểm đánh giá, dùng **instant query**:

```http
GET /api/v1/query
POST /api/v1/query
```

### 10.1. Đọc giá trị `up` ở hiện tại

```bash
curl -fsS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  | jq .
```

Ví dụ:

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
          "instance": "checkout-a:8080"
        },
        "value": [1796522400, "1"]
      },
      {
        "metric": {
          "__name__": "up",
          "job": "checkout",
          "instance": "checkout-b:8080"
        },
        "value": [1796522400, "0"]
      }
    ]
  }
}
```

Đây là JSON **giả lập minh họa shape** của một instant vector. Trường `value` là cặp `[Unix timestamp giây, sample value dạng chuỗi]`. JSON dùng chuỗi cho sample value vì có thể cần biểu diễn các giá trị đặc biệt như `NaN`, `+Inf` và `-Inf` mà JSON không có kiểu số nguyên thủy tương ứng.

**Phân biệt:** `instance=checkout-b:8080` xuất hiện trong `/series` chưa nói nó đang DOWN; `value="0"` trong instant query của `up` mới cho thấy **scrape gần đây thất bại** ở thời điểm đánh giá đó.

### 10.2. So sánh dữ liệu hiện tại với một thời điểm lịch sử

```bash
curl -fsS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'time=2026-12-06T02:30:00Z' \
  | jq .
```

`time` là mốc đánh giá query, **không** phải yêu cầu liệt kê mọi series có sample trong ngày. Một instant vector selector có quy tắc **lookback** và **staleness**; nếu không còn sample hợp lệ, series có thể không xuất hiện.

### 10.3. Khi muốn chuỗi giá trị theo thời gian

```bash
curl -fsS -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'start=2026-12-06T02:00:00Z' \
  --data-urlencode 'end=2026-12-06T03:00:00Z' \
  --data-urlencode 'step=60s' \
  | jq '.data'
```

Kết quả thông thường có `resultType="matrix"` với các mẫu `values`. `step=60s` nghĩa là Prometheus **đánh giá expression tại các bước cách nhau 60 giây**, không phải yêu cầu chỉ những samples được scrape chính xác mỗi phút.

Để biết một metric có bao nhiêu mẫu thật trong cửa sổ, có thể dùng PromQL:

```promql
count_over_time(up{job="checkout"}[5m])
```

Không lấy số phần tử ở `/api/v1/series` làm số lần scrape hoặc số samples; đó là **số bộ nhãn series**, không phải số quan sát theo thời gian.

### 10.4. JSON của native histogram khác float sample

Với một instant vector có **native histogram samples**, phản hồi query có thể có trường `histogram` thay vì `value`, và range query có thể có `histograms` thay vì hoặc bên cạnh `values`. Một client chỉ đọc `result[].value[1]` sẽ không xử lý được mọi kiểu mẫu.

Các API khám phá nhãn và series **không đổi bản chất** vì histogram native: chúng vẫn liên quan tới tên metric và label set, nhưng để đọc nội dung bucket/count/sample phải dùng API truy vấn phù hợp với kiểu sample.

## 11. Chọn đúng API theo nhu cầu thực tế

| Nhu cầu | Cách làm phù hợp | Không nên làm |
| --- | --- | --- |
| Tạo bộ lọc job trong dashboard | `/label/job/values`, có scope khi cần | Lấy tất cả series rồi tự duyệt từng nhãn job |
| Tạo bộ lọc instance thuộc job | `/label/instance/values?match[]=up{job="..."}` | Giả định tất cả values là active targets |
| Tìm nhãn thật của metric lỗi HTTP | `/series?match[]=http_requests_total{...}` | Đoán nhãn `status`/`code` theo framework |
| Kiểm tra metric là counter hay gauge | `/metadata?metric=...` | Suy type chỉ từ tên, bỏ qua exporter |
| Tìm target có HELP khác | `/targets/metadata?metric=...&match_target=...` | Chỉ chọn metadata entry đầu tiên |
| Tìm target đang scrape lỗi | `/query?query=up{job="..."}` và `/targets` | Kết luận từ `/series` |
| Đếm request trong 5 phút | PromQL `increase(counter[5m])` qua `/query` | Dùng số series trong `/series` |
| Hiển thị p95 độ trễ | `histogram_quantile(...)` trên bucket rate qua `/query` | Diễn giải `/metadata` như percentile |
| Kiểm tra cardinality theo label | `count by(label)(metric)` và các chỉ số TSDB nếu cần | Đổ toàn bộ label values vào log production |

## 12. Lý giải kết quả rỗng, series lịch sử và staleness

Một trong những sai lầm lớn nhất khi đọc metadata của chuỗi là cho rằng **xuất hiện trong API khám phá = đang có dữ liệu hiện hành**.

Giả sử một checkout instance bị gỡ khỏi service discovery lúc 10:00:

```text
Trước 10:00:
  up{job="checkout",instance="checkout-old:8080"} có samples.

Sau 10:00:
  Prometheus không còn scrape instance này.
  Các samples lịch sử vẫn có thể còn trong TSDB.
```

Tùy retention, dữ liệu, cấu trúc index và mốc query:

- `/api/v1/series` **có thể** vẫn trả bộ nhãn của `checkout-old:8080`.
- `/api/v1/label/instance/values` **có thể** vẫn trả giá trị `checkout-old:8080`.
- `/api/v1/query?query=up{job="checkout"}` tại thời điểm hiện tại **có thể không trả** instance đó do quy tắc staleness/lookback.
- `/api/v1/targets?state=active` sẽ không liệt kê một target đã thực sự không còn active, dù dữ liệu cũ vẫn tồn tại.

API tài liệu Prometheus lưu ý endpoints khám phá nhãn/series có thể trả dữ liệu của series **không có mẫu trong khoảng được chọn**, thậm chí của series đã được đánh dấu xóa mẫu qua deletion API. Mức độ này là **chi tiết triển khai**, không phải bảo đảm chính xác tuyệt đối.

### 12.1. Ranh giới thời gian không phải bộ lọc sample hoàn hảo

`start=...` và `end=...` ở `/labels`, `/label/.../values` và `/series` là **bộ lọc tìm metadata**. Chúng không hứa trả đúng danh sách series có ít nhất một sample trong khoảng.

Để kiểm tra **một series thật sự có samples trong 10 phút**, dùng PromQL:

```promql
count_over_time(up{job="checkout",instance="checkout-a:8080"}[10m])
```

Để hỏi **hoàn toàn không có sample** cho một selector cụ thể trong 10 phút:

```promql
absent_over_time(up{job="checkout",instance="checkout-a:8080"}[10m])
```

Với selector của cả job checkout, `absent_over_time(up{job="checkout"}[10m])` chỉ phản ánh tình huống **không có series nào** của job, không phát hiện một replica đã mất trong khi các replica khác vẫn gửi samples.

### 12.2. Không có metric metadata cũng không đồng nghĩa không có metric

Hai hiện tượng đối xứng:

1. `/series` trả `http_requests_total` nhưng `/metadata?metric=http_requests_total` rỗng: có thể metric lịch sử còn trong TSDB, nhưng target không còn cung cấp metadata, hoặc dữ liệu đã được đẩy qua remote write/OTLP.
2. `/metadata` có metadata nhưng instant query không có sample: có thể target đã biết cấu trúc metric, nhưng không có sample hợp lệ ở thời điểm query hoặc selector không khớp.

Khi debug, hãy kiểm tra **cả danh tính series, trạng thái target và mẫu hiện tại**, không chỉ nhìn một API.

### 12.3. Ví dụ đối chiếu ba nguồn

```bash
# 1) Series label sets từng tồn tại/phù hợp phạm vi TSDB:
curl -fsS -G 'http://localhost:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="checkout"}' \
  | jq '.data'

# 2) Target được Prometheus hiện quản lý:
curl -fsS -G 'http://localhost:9090/api/v1/targets' \
  --data-urlencode 'state=active' \
  | jq '.data.activeTargets[] | select(.labels.job == "checkout") | {health: .health, labels: .labels}'

# 3) Sample hiện tại:
curl -fsS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  | jq '.data.result[] | {metric: .metric, value: .value}'
```

Trong ví dụ, `/targets` có thể có nhiều active targets từ các jobs khác; biểu thức `jq` sau đó chỉ chọn checkout. Nếu kết quả rỗng, kiểm tra cả trường `status`/HTTP code và dữ liệu trả về trước khi kết luận.

## 13. Quy trình điều tra thực tế dựa trên label metadata

### 13.1. Case A — Dashboard lỗi HTTP không có dữ liệu

Grafana dùng:

```promql
sum(rate(http_requests_total{job="checkout",status=~"5.."}[5m]))
```

Nhưng panel rỗng. Đừng vội thêm `or vector(0)` để biến “không dữ liệu” thành “không lỗi”. Thực hiện lần lượt:

**Bước 1 — Metric có trong danh sách tên không?**

```bash
curl -fsS 'http://localhost:9090/api/v1/label/__name__/values' \
  | jq -r '.data[] | select(. == "http_requests_total")'
```

**Bước 2 — Metric này có nhãn nào?**

```bash
curl -fsS -G 'http://localhost:9090/api/v1/labels' \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}' \
  | jq -r '.data[]'
```

**Bước 3 — Đọc full label sets:**

```bash
curl -fsS -G 'http://localhost:9090/api/v1/series' \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}' \
  | jq '.data[:5]'
```

Giả sử series trả về có `code="500"` nhưng **không có nhãn `status`**. Bộ lọc `status=~"5.."` không khớp những series thiếu nhãn status. Truy vấn đúng theo instrumentation này là:

```promql
sum(rate(http_requests_total{job="checkout",code=~"5.."}[5m]))
```

**Bước 4 — Kiểm tra mẫu và số lần scrape:**

```promql
count_over_time(http_requests_total{job="checkout",code="500"}[5m])
```

Nếu selector đã đúng mà `rate` vẫn rỗng, có thể series vừa mới xuất hiện hoặc chưa có đủ mẫu trong range; đồng thời cần kiểm tra `up` và target health.

**Bài học:** nhãn API giúp tìm **tên label đúng**; PromQL/target status giúp tìm **giá trị hiện tại và tính liên tục của scrape**.

### 13.2. Case B — Kubernetes Pod không có trong label values

Giả sử dashboard muốn chọn Pod:

```bash
curl -fsS 'http://localhost:9090/api/v1/label/pod/values'
```

nhưng kết quả không có Pod mong muốn.

Cần kiểm tra:

1. Target có được service discovery tìm thấy chưa?
2. Target có bị `relabel_configs` loại bỏ trước scrape không?
3. Nhãn nội bộ `__meta_kubernetes_pod_name` có được map sang `pod` không?
4. Sample đã ingest có `pod` hay exporter dùng nhãn khác?
5. `/label/pod/values` có được giới hạn `match[]`/thời gian đúng không?

Ví dụ một rule relabeling **minh họa**:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_name]
    target_label: pod
```

Rule này chỉ có ý nghĩa khi nằm trong **scrape job sử dụng Kubernetes pod discovery** và tên nhãn nội bộ tồn tại. Không thêm nhãn Pod vào mọi metric bằng tên tùy ý nếu gây bùng nổ cardinality hoặc phá chính sách định danh của hệ thống.

### 13.3. Case C — Cùng tên metric nhưng dashboards hiểu khác nhau

Hai nhóm triển khai cùng `http_requests_total` nhưng metadata:

```text
Exporter A: TYPE counter, HELP "All HTTP requests."
Exporter B: TYPE counter, HELP "Requests served after retry."
```

Cả hai có thể cùng type nhưng đo **hai populations khác nhau**. Nếu bạn cộng chúng qua nhiều jobs, tổng request có thể bị đếm đôi hoặc sai nghĩa. Dùng:

```bash
curl -fsS -G 'http://localhost:9090/api/v1/targets/metadata' \
  --data-urlencode 'metric=http_requests_total' \
  --data-urlencode 'match_target={job=~"checkout|gateway"}' \
  | jq '.data'
```

Sau đó đối chiếu exporter, instrumentation và labels. **Type/HELP/UNIT là tín hiệu để kiểm tra, không tự bảo đảm các chuỗi có thể cộng cùng nhau**.

### 13.4. Case D — Giá trị label tăng bất thường

Một dashboard chọn nhãn `route`. Số giá trị `route` tăng từ khoảng 20 lên hàng chục nghìn sau release. API `/label/route/values` cho phép phát hiện nhiều giá trị, nhưng tải toàn bộ danh sách có thể tốn tài nguyên và có nguy cơ đưa URL khách hàng vào log.

Ưu tiên kiểm tra đúng metric và job:

```bash
curl -fsS -G 'http://localhost:9090/api/v1/label/route/values' \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}' \
  | jq '.data | length'
```

Số lượng giá trị ở API discovery là một **tín hiệu khám phá**, không phải phép đếm active cardinality chính xác theo thời gian. Để kiểm tra số giá trị `route` hiện có trong instant vector của metric:

```promql
count(count by (route) (http_requests_total{job="checkout"}))
```

Và nếu cần xem series count theo route:

```promql
count by (route) (http_requests_total{job="checkout"})
```

Nguyên nhân thường gặp là dùng raw URL như `/orders/12345` thay cho route template `/orders/{id}`. Việc tăng nhãn động không chỉ làm đầy kết quả API mà còn gây chi phí RAM, TSDB, remote write và PromQL.

## 14. Tích hợp với Grafana, scripts và tool nội bộ

### 14.1. Dùng nhãn để xây lựa chọn cho dashboard

Một dashboard có thể có biến `job` và `instance` phụ thuộc nhau. Về ý tưởng:

```text
job choices:
    /api/v1/label/job/values

instance choices for selected job:
    /api/v1/label/instance/values
    match[]=up{job="<job chosen>"}
```

Đây là **mô tả ý tưởng**, không phải cấu hình biến Grafana nguyên văn. Grafana có cơ chế variable query riêng tùy phiên bản/datasource. Nếu script tự gọi API, phải mã hóa giá trị selector và giới hạn chúng trong một allowlist hợp lý để tránh truy vấn quá rộng.

Đừng giả định instance choice từ API label values là danh sách hiện đang healthy. Nếu UI cần chỉ các instance active, lấy tập từ `/api/v1/targets` hoặc kết quả instant query có sample `up`, rồi lọc/sắp xếp theo chính sách sản phẩm.

### 14.2. Đọc nhãn trong script với `jq`

Ví dụ xuất các job names thành mỗi dòng một giá trị:

```bash
curl -fsS 'http://localhost:9090/api/v1/label/job/values' \
  | jq -er '.data[]'
```

**Lưu ý:** nếu không có giá trị `job`, `jq -e` có exit behavior khác so với muốn kiểm tra mọi trường hợp mảng rỗng. Trong automation quan trọng nên **kiểm tra `.status=="success"` trước**, sau đó mới sử dụng dữ liệu, và có nhánh riêng cho danh sách rỗng.

Một cách kiểm tra hợp đồng đơn giản:

```bash
curl -fsS 'http://localhost:9090/api/v1/label/job/values' \
  | jq -e 'if .status == "success" and (.data | type) == "array" then .data else error("Unexpected Prometheus API response") end'
```

Trong ví dụ này, `jq -e` trả mã khác 0 khi cấu trúc không như mong đợi; nó không giải quyết tình huống proxy trả HTML nhưng lệnh HTTP không kiểm tra content type. Script production nên có timeout, retry/backoff phù hợp và log lỗi **không lộ thông tin nhạy cảm**.

### 14.3. Một bộ kiểm tra hợp lệ nên tách ba câu hỏi

Nếu cần xây trình kiểm tra job checkout:

1. **Job có nhãn trong dữ liệu không?** `/api/v1/label/job/values`.
2. **Job có series `up` và những instance nào?** `/api/v1/series?match[]=up{job="checkout"}`.
3. **Những instance nào UP lúc này?** `/api/v1/query?query=up{job="checkout"}`, hoặc trạng thái active targets.

Nếu một bước thiếu, báo lỗi rõ “không có nhãn”, “không có series” hoặc “không có mẫu hiện hành”, chứ không gộp tất cả thành một trạng thái “service down”.

## 15. Bảo mật, hiệu năng và khả năng tương thích API

Các endpoint trong bài chủ yếu là **API chỉ đọc**, nhưng chúng vẫn tiết lộ tên hệ thống, jobs, hostnames, namespaces và đôi khi giá trị nhãn có dữ liệu kinh doanh. Bảo vệ chúng như một bề mặt quản trị hạ tầng.

### 15.1. Không công khai Prometheus API

- Chỉ expose qua mạng quản trị tin cậy, VPN hoặc reverse proxy có chính sách.
- Cấu hình TLS và xác thực theo kiến trúc triển khai; nếu dùng proxy, kiểm tra cả đường xác thực từ Grafana/các clients.
- Hạn chế phân quyền theo nhóm ứng dụng: một dashboard cho người dùng không nhất thiết cần được khám phá **mọi nhãn của toàn TSDB**.
- Không gửi bearer token trong URL query string vì có nguy cơ lộ qua browser history/proxy logs.
- Tránh log nguyên văn series labels nếu chứa IP nội bộ, email, user IDs hay trace IDs.
- Kiểm tra và vô hiệu hóa các **admin/write APIs** không cần thiết; một endpoint chỉ đọc không có nghĩa toàn bộ HTTP server an toàn khi mở công khai.

**Không cần bật API admin** để thực hiện các truy vấn metadata/labels trong bài. Người quản trị cần kiểm soát toàn bộ diện tích tấn công, không chỉ tên endpoint.

### 15.2. Chi phí của việc liệt kê metadata

Một Prometheus lớn có thể có hàng triệu active series. Các thao tác sau cần thận trọng:

```text
GET /api/v1/series?match[]=...
GET /api/v1/label/__name__/values
GET /api/v1/label/route/values
GET /api/v1/labels
```

Một số endpoint có thể gây truy cập dữ liệu chỉ mục TSDB lớn, tạo JSON response rất dài và áp lực CPU/RAM/băng thông. **Các tham số `limit` không thay thế việc thu hẹp chính xác nguồn dữ liệu**; nếu kết quả bị giới hạn, client không được coi response là tập đầy đủ.

Ưu tiên:

1. Xác định **metric cụ thể** hoặc `job` trước khi gọi `/series`.
2. Dùng `match[]` và thời gian đủ ngắn cho mục đích, hiểu rằng metadata time bounds có thể xấp xỉ.
3. Đặt giới hạn hợp lý ở client: timeout, response size, concurrency và số request mỗi giây.
4. Cache danh sách lựa chọn tương đối ổn định thay vì tải lại mỗi lần người dùng bấm phím.
5. Không dùng một API metadata request lớn trên mọi refresh dashboard nếu PromQL query/variable query đã giải quyết được.
6. Theo dõi CPU, query latency và lỗi của Prometheus khi triển khai công cụ khám phá mới.

### 15.3. Không coi `limit` là phân trang

Với các API truyền thống, `limit=1000` có thể cắt bớt kết quả nếu có nhiều hơn 1000 entries. Nó **không tự cung cấp cursor hay offset** để client lấy phần tiếp theo. Nếu cần đầy đủ, hãy **thu hẹp selector và chia miền truy vấn theo job/service/time**, sau đó xử lý khả năng trùng lặp và tính đầy đủ một cách rõ ràng; tránh tự giả định tham số `page=2` tồn tại.

Các API tìm kiếm thử nghiệm trong một số phiên bản có cơ chế dữ liệu khác. Khi xây tích hợp, ưu tiên **tài liệu đúng phiên bản Prometheus server**, không suy từ API khác hay từ một URL blog cũ.

### 15.4. Tính ổn định theo phiên bản

Các endpoint nền tảng `/api/v1/labels`, `/api/v1/label/.../values`, `/api/v1/series` là phần thường dùng của HTTP API. Endpoint metadata có những giới hạn và cảnh báo về độ ổn định trong tài liệu chính thức. Ngoài ra, một số phiên bản mới có các endpoints tìm kiếm metric/label được bật qua feature flag `--enable-feature=search-api`; **không mặc định hệ thống nào cũng bật tính năng này**.

Đối với code tích hợp:

- Kiểm tra version/feature flags thật của Prometheus trước khi gọi endpoint không phổ biến.
- Chấp nhận các trường JSON **tùy chọn** như `warnings` và `infos`.
- Bỏ qua trường mới chưa hiểu thay vì crash khi API mở rộng non-breaking.
- Không hardcode thứ tự các arrays trừ khi tài liệu cam kết.
- Kiểm thử với metric float, classic histogram và native histogram khi có xử lý samples.

### 15.5. Khi nào dùng HTTP GET và POST?

`/api/v1/labels` và `/api/v1/series` có thể hỗ trợ cả GET và POST form. GET dễ thử trong terminal, nhưng với nhiều `match[]`, URL có thể quá dài nên POST form-urlencoded phù hợp hơn.

`/api/v1/label/<label_name>/values`, `/api/v1/metadata` và `/api/v1/targets/metadata` trong tài liệu chuẩn được mô tả là GET. **Không giả định mọi endpoint đều nhận POST**, dù đều nằm dưới `/api/v1`.

## 16. Runbook: API trả dữ liệu sai, thiếu hoặc quá lớn

```mermaid
flowchart TD
    A["Không thấy nhãn / metadata mong đợi"] --> B{"HTTP status và JSON status=success?"}
    B -->|Không| C["Kiểm tra URL, auth, proxy, method,<br/>encoding và thông tin lỗi"]
    B -->|Có| D{"Đúng endpoint cho câu hỏi?"}
    D -->|Không| E["labels vs values vs series<br/>vs metadata vs query"]
    D -->|Có| F{"Selector / khoảng thời gian đúng?"}
    F -->|Không| G["Kiểm tra match[], start/end,<br/>metric, match_target"]
    F -->|Có| H{"Dữ liệu đã ingest đúng?"}
    H -->|Không| I["Kiểm tra exporter, Targets,<br/>relabeling, remote-write, staleness"]
    H -->|Có| J{"Kết quả có thể là lịch sử/metadata khác nguồn?"}
    J -->|Có| K["Đối chiếu /query hiện tại,<br/>target health và source metadata"]
    J -->|Không| L["Đọc limit, warnings/infos,<br/>version và chi phí truy vấn"]
```

### 16.1. Kiểm tra cơ bản theo thứ tự

**Bước 1: endpoint còn truy cập được không?**

```bash
curl -fsS 'http://localhost:9090/api/v1/labels' | jq '.status'
```

Nếu trả 401/403, kiểm tra xác thực và quyền ở proxy; nếu trả HTML thay vì JSON, kiểm tra base URL và reverse proxy path. Không coi lỗi kết nối là danh sách nhãn rỗng.

**Bước 2: selector có sai tên metric/nhãn không?**

```bash
curl -fsS -G 'http://localhost:9090/api/v1/series' \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}' \
  | jq '.data[:3]'
```

**Bước 3: type/HELP/UNIT có được exporter cung cấp không?**

```bash
curl -fsS -G 'http://localhost:9090/api/v1/metadata' \
  --data-urlencode 'metric=http_requests_total' \
  | jq '.data'
```

**Bước 4: metadata đến từ target nào?**

```bash
curl -fsS -G 'http://localhost:9090/api/v1/targets/metadata' \
  --data-urlencode 'metric=http_requests_total' \
  --data-urlencode 'match_target={job="checkout"}' \
  | jq '.data'
```

**Bước 5: có sample hiện tại không?**

```bash
curl -fsS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  | jq '.data.result'
```

**Bước 6: nếu thiếu cả series lẫn metadata, kiểm tra nguồn:** trạng thái targets, body `/metrics` của exporter, cấu hình target/metric relabeling, ingestion errors và chính sách remote write/OTLP.

### 16.2. Ma trận lỗi nhanh

| Hiện tượng | Nguyên nhân khả dĩ | Hành động |
| --- | --- | --- |
| `/labels` trả `status=error` | Tham số sai, quyền/route/API lỗi | Xem HTTP status, `errorType`/`error` |
| `/label/code/values` rỗng | Metric không dùng `code` hoặc selector sai | Xem `/series` và nhãn `status` |
| `/series` vẫn có instance đã xóa | Chỉ mục TSDB giữ metadata lịch sử | So `/query` và active targets |
| `/metadata` rỗng nhưng metric query có dữ liệu | Không có target metadata, remote write/OTLP, exporter không công bố | Kiểm tra nguồn metric và metadata exposition |
| `/metadata` trả nhiều HELP cho một metric | Exporters không thống nhất instrumentation | Xem `/targets/metadata` theo job/instance |
| `/targets/metadata` không thấy target | `match_target` sai, target đã biến mất hoặc metadata chưa có | Xem `/targets` và exporter |
| `/series` mất nhãn Pod | Nhãn discovery `__meta_*` không được giữ hoặc relabel xóa | Xem Service Discovery/target labels |
| `/query` trả rỗng còn `/series` không rỗng | No recent sample, staleness/lookback hoặc selector sai | Kiểm tra thời điểm, count_over_time và Targets |
| API mất nhiều giây hoặc timeout | Selector quá rộng, lượng series/labels lớn | Thu hẹp `match[]`, thời gian, giảm concurrency |
| Có HTTP 200 nhưng dữ liệu không hợp lệ cho client | Giả định shape/kiểu sample cứng | Kiểm tra `status`, `data`, JSON type và warning |
| Giá trị nhãn chứa URL/user ID động | High-cardinality instrumentation | Sửa nhãn ở exporter, chuẩn hóa route template |
| Kết quả bị giới hạn thiếu entries | `limit` cắt bớt | Thu hẹp truy vấn; không giả định paging |
| Metrics tên giống nhưng type khác | Trùng tên/phiên bản exporter không đồng nhất | So metadata theo target và xác định lại semantic |

## 17. Bài lab: lần theo metric từ tên nhãn tới sample thật

**Mục tiêu:** trên một Prometheus thử nghiệm có job `checkout`, truy ra cấu trúc nhãn của metric, xem giá trị nhãn, đọc metadata exporter và xác nhận sample hiện tại bằng query. Bài lab chỉ thực hiện các yêu cầu **đọc**; không chỉnh sửa TSDB hay xóa metrics.

### Điều kiện trước khi thực hành

- Có endpoint Prometheus HTTP API được phép sử dụng, giả sử `http://localhost:9090`.
- Job `checkout` đang scrape metrics; nếu không có, thay bằng job thực tế trong môi trường lab.
- Có `curl` và tùy chọn `jq` trong terminal; nếu chưa có `jq`, đọc JSON thô.
- Không chạy query khám phá tất cả series của hệ thống production chỉ để hoàn thành bài tập.
- Tên `http_requests_total` trong ví dụ không mặc định tồn tại. Có thể thay bằng metric được exporter thật công bố.

### Bước 1 — Xác nhận HTTP API hoạt động

```bash
curl -fsS 'http://localhost:9090/api/v1/labels' | jq '.status'
```

**Kỳ vọng:** một chuỗi `"success"`. Nếu lỗi, kiểm tra URL, proxy, TLS, quyền truy cập và trạng thái tiến trình Prometheus.

### Bước 2 — Lấy danh sách job names

```bash
curl -fsS 'http://localhost:9090/api/v1/label/job/values' \
  | jq -r '.data[]'
```

**Quan sát:** tìm job bạn sẽ dùng cho lab. Nếu không thấy `checkout`, đừng sửa bừa selector; kiểm tra tên job thật và target config.

### Bước 3 — Xác định các nhãn có trong job

```bash
curl -fsS -G 'http://localhost:9090/api/v1/labels' \
  --data-urlencode 'match[]={job="checkout"}' \
  | jq -r '.data[]'
```

**Quan sát:** nhãn `instance`, `job`, `__name__`; nếu metrics HTTP đã ingest, có thể có `method`, `code` hoặc `status`.

### Bước 4 — Đọc danh sách instance liên quan đến `up`

```bash
curl -fsS -G 'http://localhost:9090/api/v1/label/instance/values' \
  --data-urlencode 'match[]=up{job="checkout"}' \
  | jq -r '.data[]'
```

**Quan sát:** giá trị `instance` có thể chứa host/port hoặc định danh target đã relabel. **Chưa kết luận active/healthy** ở bước này.

### Bước 5 — Xem full label sets

```bash
curl -fsS -G 'http://localhost:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="checkout"}' \
  --data-urlencode 'limit=100' \
  | jq '.data'
```

**Quan sát:** mỗi object là một label set của series, có `__name__="up"`. Nếu có 2 objects, ta biết có **hai danh tính series phù hợp**, không phải “hai lần scrape” và cũng chưa biết có bao nhiêu target UP.

### Bước 6 — So với target status

```bash
curl -fsS -G 'http://localhost:9090/api/v1/targets' \
  --data-urlencode 'state=active' \
  | jq '.data.activeTargets[] | select(.labels.job=="checkout") | {labels: .labels, health: .health}'
```

**Quan sát:** target active có `health` và nhãn mục tiêu. Một series cũ vẫn có thể xuất hiện ở bước 5 nhưng không còn trong danh sách active targets ở bước 6.

### Bước 7 — Đọc sample hiện tại

```bash
curl -fsS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  | jq '.data.result[] | {instance: .metric.instance, value: .value[1]}'
```

**Quan sát:** `"1"` là scrape thành công, `"0"` là scrape thất bại. Không có phần tử là không có sample hiện tại phù hợp selector, **không tự động** là một sample 0.

### Bước 8 — Đọc nhãn của metric nghiệp vụ

```bash
curl -fsS -G 'http://localhost:9090/api/v1/series' \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}' \
  --data-urlencode 'limit=20' \
  | jq '.data'
```

**Quan sát:** xác định metric dùng nhãn `code` hay `status`, có `method`/`route` hay không. Nếu không có metric `http_requests_total`, thay tên bằng metric exporter thật, không tự tạo nội dung giả trong Prometheus.

### Bước 9 — Đọc TYPE/HELP/UNIT và target nguồn

```bash
curl -fsS -G 'http://localhost:9090/api/v1/metadata' \
  --data-urlencode 'metric=http_requests_total' \
  | jq '.data'

curl -fsS -G 'http://localhost:9090/api/v1/targets/metadata' \
  --data-urlencode 'metric=http_requests_total' \
  --data-urlencode 'match_target={job="checkout"}' \
  | jq '.data'
```

**Quan sát:** nếu hai exporters công bố HELP khác nhau, tìm chính xác instance liên quan. Nếu không có metadata, không kết luận metric chưa từng tồn tại trước khi kiểm tra raw series/samples và nguồn ingest.

### Bước 10 — Tự kiểm tra giới hạn của metadata lịch sử

Trong lab được phép thay đổi và kiểm soát, ngừng scrape một target **chỉ ở môi trường thử nghiệm** hoặc chọn một instance lịch sử vốn đã rời discovery. So:

```text
/api/v1/series           -> label set có thể còn
/api/v1/label/.../values -> giá trị nhãn có thể còn
/api/v1/targets          -> target không còn active
/api/v1/query            -> sample hiện tại có thể vắng mặt
```

Không cần làm gián đoạn dịch vụ thật để hoàn thành bài; chỉ cần đọc một chuỗi đã stale trong lab hoặc mô tả đúng kết quả dự kiến.

### Tiêu chí hoàn thành lab

Người học cần giải thích được:

1. Khác nhau giữa **tên nhãn**, **giá trị nhãn**, **label set của series** và **metric metadata**.
2. Cách chọn và URL-encode `match[]`, `metric`, `match_target`.
3. Lý do series cũ vẫn có thể hiện trong API discovery dù target không còn active.
4. Cách xác định metric type/HELP/UNIT và target có phiên bản exposition khác.
5. Cách đọc sample `up` qua `/query` mà không đồng nhất `vector rỗng` với `up=0`.

## 18. Bài tập vận dụng có đáp án

### Bài 1 — Tên nhãn hay giá trị nhãn?

**Câu hỏi:** Bạn muốn biết Prometheus có nhãn `namespace` hay không và muốn liệt kê các namespace. Dùng một hay hai endpoint?

**Đáp án:** Hai câu hỏi khác nhau. Lấy **tên nhãn** qua `/api/v1/labels`; lấy **giá trị của namespace** qua `/api/v1/label/namespace/values`, thêm `match[]` khi muốn giới hạn metrics/jobs. Tên nhãn tồn tại không có nghĩa mọi metric đều gắn nhãn đó.

### Bài 2 — Lấy tên metric từ series label đặc biệt

**Câu hỏi:** Làm sao liệt kê những tên metric Prometheus đang biết?

**Đáp án:** Dùng `GET /api/v1/label/__name__/values`. Nhưng vì TSDB lớn có thể có rất nhiều metric names, cần cân nhắc truy vấn có scope, cache và response size. Danh sách đó không chứng minh metric đều có sample mới.

### Bài 3 — Tìm đúng nhãn HTTP status

**Câu hỏi:** Query dùng `status=~"5.."` trả rỗng. API `/series` cho `http_requests_total` lại cho nhãn `code="503"` nhưng không có `status`. Sửa gì?

**Đáp án:** Đổi selector cho metric đó thành `code=~"5.."` sau khi xác nhận instrumentation, ví dụ:

```promql
sum(rate(http_requests_total{job="checkout",code=~"5.."}[5m]))
```

Không sửa bằng `status=~".*"` để giả vờ tìm thấy 5xx, vì regex có thể khớp series **thiếu nhãn status** và làm metric bị đo sai.

### Bài 4 — Nhiều HELP cho cùng một metric

**Câu hỏi:** `/api/v1/metadata?metric=http_requests_total` trả hai metadata objects với HELP khác nhau. API lỗi không?

**Đáp án:** Không nhất thiết. Hai targets có thể công bố cùng tên metric nhưng metadata khác nhau. Gọi `/api/v1/targets/metadata` với `metric=http_requests_total` và `match_target` để biết nguồn. Kiểm tra instrumentation/phiên bản; không chọn đại entry đầu tiên rồi coi là chân lý cho mọi series.

### Bài 5 — Series cũ còn tên

**Câu hỏi:** `/api/v1/series` có `instance="checkout-old:8080"`, nhưng instant query `up{job="checkout"}` không có nó. Có mâu thuẫn không?

**Đáp án:** **Không**. Metadata series có thể còn trong TSDB/chỉ mục dù target đã biến khỏi discovery hoặc sample mới không còn. Xác minh bằng active targets và chính sách staleness/lookback của `/query`.

### Bài 6 — Nhiều `match[]`

**Câu hỏi:** Một request `/series` có `match[]=up` và `match[]=process_start_time_seconds`. Nó thực hiện JOIN hai metrics không?

**Đáp án:** **Không**. Nó lấy **hợp** các series khớp bất kỳ selector nào. Muốn so quan hệ giữa hai giá trị metric, dùng PromQL với matching key phù hợp hoặc xử lý có kiểm soát ở client.

### Bài 7 — Chọn target metadata theo job

**Câu hỏi:** Endpoint nào giúp kiểm tra HELP của metric `go_goroutines` trên những targets có `job="prometheus"`?

**Đáp án:**

```bash
curl -fsS -G 'http://localhost:9090/api/v1/targets/metadata' \
  --data-urlencode 'metric=go_goroutines' \
  --data-urlencode 'match_target={job="prometheus"}'
```

Ở đây `match_target` lọc **nhãn target**, không dùng `match[]` của series API.

### Bài 8 — Không có sample và sample bằng 0

**Câu hỏi:** `/query` trả một phần tử `up=0` và một trường hợp khác trả vector rỗng. Hai tình huống giống nhau không?

**Đáp án:** **Không**. `up=0` là một sample cho target hiện được Prometheus đánh giá là scrape thất bại. Vector rỗng là **không có phần tử phù hợp tại thời điểm query** — có thể do target rời discovery, selector sai hoặc staleness. Cần theo dõi expected targets nếu muốn biết replica nào đang thiếu.

### Bài 9 — Giá trị route bùng nổ

**Câu hỏi:** Sau deployment, nhãn `route` xuất hiện 50.000 giá trị mới như `/orders/1234`. Có nên cache toàn bộ values cho dashboard và coi đây là lỗi API?

**Đáp án:** Không. Đây là tín hiệu **high-cardinality instrumentation**. Kiểm tra nguồn exporter, thay raw URL bằng route template như `/orders/{id}`, đo active series count và TSDB impact. Cache không giải quyết được gốc của vấn đề; tải hết danh sách còn làm nặng UI.

### Bài 10 — TYPE và dữ liệu hiện tại

**Câu hỏi:** `/metadata` cho `process_cpu_seconds_total` trả `type=counter`. Có thể dùng ngay giá trị metadata để tính CPU%?

**Đáp án:** **Không**. Metadata chỉ mô tả metric. Cần lấy **samples** rồi tính `rate(process_cpu_seconds_total[5m])` (CPU-seconds/second); muốn phần trăm capacity phải chuẩn hóa theo đơn vị CPU cụ thể. TYPE giúp chọn hàm đúng nhưng không cung cấp sample.

### Bài 11 — GET so với POST

**Câu hỏi:** Một query `/series` có vài trăm selectors và URL vượt giới hạn proxy. Nên gửi JSON body ngẫu nhiên hay đổi sang POST form?

**Đáp án:** Với endpoint hỗ trợ POST, dùng `application/x-www-form-urlencoded` và các trường `match[]` lặp lại:

```bash
curl -fsS -X POST 'http://localhost:9090/api/v1/series' \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'match[]=up{job="checkout"}'
```

Đồng thời cần xem có thể **giảm số selectors hoặc thu hẹp phạm vi** thay vì gửi request khổng lồ. Không giả định endpoint `/metadata` cũng nhận POST.

### Bài 12 — Đọc response an toàn

**Câu hỏi:** Script chỉ kiểm tra JSON có key `data`, sau đó đọc `.data[]` mà không xem `status`. Rủi ro gì?

**Đáp án:** Response lỗi có thể chứa `data` khác dự kiến hoặc null; kiểu dữ liệu khác nhau giữa endpoints. Kiểm tra HTTP status, `status=="success"` và kiểu `data` đúng endpoint; xử lý `warnings`/`infos`, response rỗng và lỗi parse JSON trước khi dùng.

## 19. Checklist trước khi dùng API trong sản xuất

| Kiểm tra | Điều kiện đạt |
| --- | --- |
| Đúng câu hỏi? | Tách rõ tên nhãn, giá trị nhãn, label set, metric metadata và sample |
| Đúng endpoint? | `/labels`, `/label/.../values`, `/series`, `/metadata`, `/targets/metadata` hoặc `/query` |
| Selector hợp lệ? | `match[]` là series selector; `match_target` chọn target labels; `metric` chọn metric metadata |
| URL được encode? | Không nối raw selector vào query string tùy tiện; dùng client URL encoding |
| Phạm vi đủ hẹp? | Chọn job, metric, service và khoảng thời gian phù hợp |
| JSON được kiểm tra? | HTTP status, `status`, `data`, `errorType`, `warnings`/`infos` nếu có |
| Có hiểu lịch sử TSDB? | Series/label values còn không đồng nghĩa sample mới hoặc target active |
| Có kiểm tra time window? | `start`/`end` của metadata không được dùng làm chứng cứ có sample chính xác |
| Có xác minh type/HELP/UNIT? | So metadata, nhất là khi tên metric dùng trên nhiều exporters |
| Có xác minh target metadata? | Biết metadata đến từ target nào khi các bản client không thống nhất |
| Có nhận biết remote write/OTLP? | Không coi thiếu metadata target là không có samples trong TSDB |
| Có xử lý native histogram? | Client không giả định mọi instant vector element có trường `value` float |
| Có kiểm tra sample hiện tại? | Dùng `/query` và `/targets` thay vì chỉ `/series` |
| Có xử lý zero/no-data? | Phân biệt vector rỗng, sample 0, lỗi API và selector sai |
| Có giới hạn tài nguyên? | Timeout, response size, concurrency, selectors và `limit` được cân nhắc |
| Có tránh nhãn động? | Không tạo raw URL/user ID trong labels gây cardinality cao |
| Có chính sách bảo mật? | TLS, auth, network scope, secret handling và quyền đọc API |
| Có kiểm thử đúng phiên bản? | Client xử lý endpoint experimental/feature flag và trường mới an toàn |
| Có quy trình lỗi? | Log đủ HTTP code, endpoint và error type nhưng không rò thông tin nhạy cảm |

## 20. Tóm tắt và mô hình tư duy

**Đọc “metadata của chuỗi” thực chất gồm nhiều tầng thông tin:**

```text
Tên nhãn có những gì?
    /api/v1/labels

Nhãn này có những giá trị nào?
    /api/v1/label/<label_name>/values

Series nào có bộ nhãn cụ thể?
    /api/v1/series

Metric có kiểu/HELP/UNIT nào?
    /api/v1/metadata

Target nào công bố metadata ấy?
    /api/v1/targets/metadata

Ở thời điểm này metric có sample gì?
    /api/v1/query

Target nào thật sự đang được Prometheus scrape?
    /api/v1/targets
```

**Ba nguyên tắc quan trọng nhất:**

1. **Không nhầm khám phá với quan sát hiện tại.** Label names, label values và series label sets giúp khám phá chỉ mục TSDB; một series xuất hiện không đảm bảo sample hiện còn hợp lệ hay target vẫn active.
2. **Không nhầm label metadata với metric metadata.** Bộ nhãn định danh series khác với TYPE/HELP/UNIT của metric. Khi metadata bị lệch giữa các targets, cần đối chiếu từng exporter thay vì lấy một entry ngẫu nhiên.
3. **Sử dụng đúng phạm vi và chính sách an toàn.** Các yêu cầu GET/POST chỉ đọc vẫn có thể nặng và làm lộ thông tin hạ tầng. Hãy giới hạn selector, xử lý JSON đúng kiểu, kiểm tra phiên bản và bảo vệ API.

Khi phối hợp với PromQL, service discovery, relabeling, Grafana, recording/alerting rules, việc hiểu các endpoint này giúp xác định **dữ liệu nào thật sự có trong Prometheus và liệu truy vấn vận hành có đang diễn giải đúng dữ liệu đó hay không**.

### Tài liệu tham khảo chính thức

- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): tài liệu chuẩn cho `/labels`, `/label/.../values`, `/series`, `/metadata`, `/targets/metadata` và `/query`.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): time series, metric names, labels và danh tính series.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vector, selector, lookback, staleness và kiểu mẫu.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): nhãn `job`, `instance` và metric `up`.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): service discovery, target relabeling, metric relabeling và cấu hình scrape.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB, retention và tác động của số lượng series.
- [Prometheus — Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/): HELP/TYPE và ngữ nghĩa metrics được exporter công bố.
