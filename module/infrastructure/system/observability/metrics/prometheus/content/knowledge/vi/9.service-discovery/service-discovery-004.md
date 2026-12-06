# Khám phá qua HTTP và hợp đồng dữ liệu danh sách đích

## Mục tiêu bài học

Trong chương **Khám phá dịch vụ** của module `OBSERVABILITY_METRICS_PROMETHEUS`, bài này trình bày cách Prometheus nhận danh sách đích cần thu thập qua **HTTP Service Discovery (HTTP SD)**. Đây là cầu nối giữa dữ liệu inventory, scrape, thiết kế nhãn và relabeling, lưu trữ TSDB, truy vấn PromQL, recording/alerting rules và các dashboard Grafana.

Sau khi học, bạn có thể:

1. Phân biệt HTTP request tới **discovery API** với HTTP request scrape `/metrics` tới từng target.
2. Nêu đúng hợp đồng HTTP SD: `GET`, `200`, `Content-Type: application/json`, UTF-8, danh sách JSON đầy đủ ở mỗi lần refresh và `[]` khi không có target.
3. Viết `http_sd_configs`, hiểu cách target groups tạo target, dùng `__meta_*` và `relabel_configs` để lọc và gắn nhãn.
4. Chẩn đoán khác biệt giữa target bị gỡ khỏi discovery, HTTP SD lỗi và target vẫn có trong danh sách nhưng scrape thất bại.
5. Dựng lab có server discovery, endpoint metrics và thao tác thay đổi danh sách đích để quan sát phản ứng của Prometheus.
6. Lựa chọn refresh interval, kiểm soát cardinality, bảo mật nguồn discovery và xây dựng giám sát độ mới của inventory.

## 1. HTTP Service Discovery nằm ở đâu trong kiến trúc?

Prometheus hoạt động theo mô hình pull: trước khi scrape, nó cần biết **địa chỉ** và **nhãn** của những target muốn giám sát. Trong môi trường mà instance hoặc exporter xuất hiện/biến mất thường xuyên, chép địa chỉ thủ công vào `static_configs` rất khó bảo trì. HTTP SD cho phép Prometheus định kỳ hỏi một API do hệ thống inventory, CMDB, service catalog hoặc gateway của bạn cung cấp.

```mermaid
flowchart LR
    I["Inventory / CMDB / service catalog"] --> S["HTTP SD API<br/>GET /targets"]
    S -->|"JSON target groups"| D["Prometheus<br/>http_sd_configs"]
    D --> R["Target relabeling"]
    R --> T["Active targets"]
    T -->|"GET /metrics"| E["Exporters / ứng dụng"]
    E -->|"Metrics exposition"| DB[("Prometheus TSDB")]
    DB --> Q["PromQL / recording rules<br/>alerting rules / Grafana"]
```

Hai luồng HTTP có **mục đích và dữ liệu trả về khác nhau**:

| Thuộc tính | HTTP SD | Metrics scrape |
| --- | --- | --- |
| URL | Ví dụ `http://inventory:8001/targets` | Ví dụ `http://10.0.1.5:9100/metrics` |
| Cấu hình | `http_sd_configs` | `scrape_configs` và các tham số scrape |
| Nội dung | JSON chứa target groups | Samples theo exposition format của Prometheus/OpenMetrics |
| Lịch | `refresh_interval`, mặc định 60s | `scrape_interval`, thường cấu hình theo job |
| Lỗi | Danh sách target không cập nhật | Dữ liệu ứng dụng không cập nhật, `up` có thể bằng 0 |
| Thành công | Target mới được thêm/loại tùy snapshot | Mẫu dữ liệu được ghi vào TSDB |

**Điểm then chốt:** discovery tạo/duy trì danh sách đích; nó **không** trả về values của metric. Ngược lại, scrape trả values nhưng **không tự quyết định** tất cả target cần giám sát.

## 2. Hợp đồng HTTP SD: request

Prometheus gửi HTTP `GET` tới URL khai báo trong `http_sd_configs` theo khoảng `refresh_interval`. Khi không ghi đè, giá trị mặc định là **60 giây**.

Ví dụ request:

```http
GET /targets HTTP/1.1
Host: inventory.internal:8001
X-Prometheus-Refresh-Interval-Seconds: 30
```

Header `X-Prometheus-Refresh-Interval-Seconds` mang khoảng refresh mà Prometheus đang sử dụng. Discovery API có thể dùng để lập lịch cache hoặc quan sát hoạt động. Header này **không có nghĩa** các target được scrape 30 giây một lần.

HTTP SD là cơ chế **polling**, không phải đẩy sự kiện. Nếu inventory thay đổi ngay sau một GET, Prometheus thường chỉ nhìn thấy ở lần refresh tiếp theo.

Dịch vụ discovery có thể phục vụ nhiều Prometheus instances và có thể được triển khai độc lập với các exporter. Bản thân nó nên có log, health check, timeout và metrics riêng để tránh trở thành điểm mù giám sát.

## 3. Hợp đồng HTTP SD: response thành công

Một response thành công phải có HTTP **200**, header **`Content-Type: application/json`** và body là **JSON UTF-8**. Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8

[
  {
    "targets": ["10.0.10.2:9100", "10.0.10.3:9100"],
    "labels": {
      "env": "staging",
      "team": "platform",
      "__meta_role": "node",
      "__meta_zone": "zone-a"
    }
  },
  {
    "targets": ["10.0.20.5:8080"],
    "labels": {
      "env": "staging",
      "team": "checkout",
      "__meta_role": "app",
      "__meta_zone": "zone-b"
    }
  }
]
```

Đây là **array JSON** gồm hai **target groups**, không phải một object đơn. Mỗi group gồm:

- `targets`: mảng chuỗi địa chỉ target, thường là `hostname:port` hoặc `IP:port`. Với IPv6 và port, dạng thường dùng là `[2001:db8::1]:9100`.
- `labels`: object tên nhãn → giá trị nhãn **chuỗi**, áp dụng cho **mọi target trong group**.
- Nhiều group được dùng để phân tách các tập target có nhãn khác nhau. Thứ tự các group và thứ tự target **không mang ý nghĩa ưu tiên**.

**Mỗi lần refresh thành công phải trả về toàn bộ danh sách target hiện tại.** HTTP SD không nhận một danh sách gia tăng kiểu “chỉ thêm A” hoặc “chỉ xóa B”, không hỗ trợ response `304 Not Modified` để thay cho snapshot đầy đủ.

Ví dụ một group gồm hai exporter có nhãn chung:

```json
[
  {
    "targets": ["node-a.internal:9100", "node-b.internal:9100"],
    "labels": {"env": "prod", "team": "observability"}
  }
]
```

Nếu một target có `team="billing"` còn target kia thuộc `team="observability"`, phải tách thành hai group hoặc tạo cấu trúc tương đương để không gắn sai nhãn.

### 3.1. Khi không còn đích nào

Hợp đồng yêu cầu trả **200 với mảng rỗng**:

```http
HTTP/1.1 200 OK
Content-Type: application/json

[]
```

`[]` có ý nghĩa **inventory đã xác nhận hiện không có target**. Nó không phải trạng thái lỗi. Các đáp án sau không tương đương:

| Kết quả | Có hợp lệ? | Ý nghĩa |
| --- | --- | --- |
| `200` + mảng target groups | Có | Snapshot đầy đủ |
| `200` + `[]` | Có | Snapshot rỗng |
| `200` + `{}` | Không | Sai schema, phần ngoài phải là array |
| `200` + body trống | Không | Không có JSON array hợp lệ |
| `204 No Content` | Không | Hợp đồng đòi 200 dù rỗng |
| `304 Not Modified` | Không | HTTP SD không dùng cập nhật incremental/304 |
| `200` + HTML trang login | Không | Body không phải JSON target groups |
| `200` + JSON nhưng `Content-Type: text/plain` | Không | Media type sai |
| `503`, timeout hoặc TLS lỗi | Không | Refresh thất bại |

**Quy tắc vận hành quan trọng:** nếu backend inventory không đọc được dữ liệu, đừng trả `[]` để che giấu lỗi. Prometheus sẽ hiểu danh sách rỗng như một kết quả hợp lệ và gỡ tất cả target tương ứng. Nên phản hồi bằng mã lỗi phù hợp và có logging/alerting riêng.

## 4. Target address và nhãn trong target groups

### 4.1. Địa chỉ target phải truy cập được từ Prometheus

Ví dụ:

```json
[
  {
    "targets": ["10.10.1.7:9100", "metrics.checkout.svc.local:8080"],
    "labels": {"env": "prod"}
  }
]
```

`targets` chứa **địa chỉ host:port**, không đưa nguyên URL `https://host:port/metrics` vào một phần tử trừ khi một cơ chế chuyển đổi được thiết kế riêng. `scheme` và `metrics_path` thường là thuộc tính của scrape job, có thể điều chỉnh bằng internal labels qua relabeling.

Địa chỉ `127.0.0.1:9100` hay `localhost:9100` là địa chỉ loopback của **môi trường mạng tiến trình Prometheus đang chạy**. Nếu Prometheus trong container, `localhost` không mặc nhiên trỏ tới máy host.

### 4.2. Giá trị nhãn phải là chuỗi

**Sai** vì có số và boolean:

```json
[
  {
    "targets": ["10.10.1.7:9100"],
    "labels": {"replicas": 3, "healthy": true}
  }
]
```

**Đúng về kiểu dữ liệu**:

```json
[
  {
    "targets": ["10.10.1.7:9100"],
    "labels": {"replicas": "3", "healthy": "true"}
  }
]
```

Tuy vậy, `healthy` thường **không nên** là label thay đổi theo lần kiểm tra. Khi nhãn của target thay đổi, các metric scrape có thể có bộ nhãn mới và tạo time series mới, gây xáo trộn dashboard, TSDB và các recording rules. Đo sức khỏe bằng `up` hoặc metric riêng thích hợp hơn.

Các nhãn ổn định thường hữu ích: `env`, `team`, `service`, `region`, `zone`, `role`. Tránh `request_id`, `session_id` hoặc URL chứa ID động.

### 4.3. Metadata tạm thời `__meta_*`

HTTP SD có thể trả những label đặc biệt như `__meta_role`, `__meta_zone`. Các nhãn này phục vụ **target relabeling**. Ngoài ra Prometheus tự tạo nhãn `__meta_url` trong giai đoạn relabeling, chứa URL của HTTP SD source.

- Nhãn bắt đầu bằng `__meta_` là metadata tạm, không được lưu nguyên dạng như nhãn bình thường vào TSDB.
- Nếu muốn dùng `zone` trong PromQL, hãy **copy** từ `__meta_zone` sang `zone` bằng `relabel_configs`.
- `__meta_url` là URL discovery source, không phải URL scrape metrics. Chỉ copy nó sang nhãn thường nếu thực sự cần và giá trị ổn định.
- `__meta_filepath` là nhãn đặc trưng của **file SD**, không phải nhãn HTTP SD.

## 5. Viết `http_sd_configs` trong `prometheus.yml`

Ví dụ job dùng HTTP SD để tìm Node Exporter:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: node-http-sd
    scheme: http
    metrics_path: /metrics
    http_sd_configs:
      - url: http://inventory.internal:8001/api/prometheus/targets
        refresh_interval: 30s
    relabel_configs:
      - source_labels: [__meta_role]
        regex: node
        action: keep
      - source_labels: [__meta_zone]
        target_label: zone
      - source_labels: [__meta_url]
        target_label: discovery_source
```

Ý nghĩa:

1. `http_sd_configs.url` là API trả **JSON danh sách target**; nó không phải URL exporter.
2. `refresh_interval: 30s` quyết định lúc hỏi lại inventory.
3. `scrape_interval: 15s` quyết định lúc thu thập metrics từ từng target active.
4. Quy tắc `keep` chỉ giữ những target có `__meta_role="node"`.
5. `__meta_zone` được sao chép sang nhãn thường `zone` để PromQL có thể truy vấn `{zone="zone-a"}`.
6. `__meta_url` được sao chép sang `discovery_source` để biết nguồn target. Với production, nên cân nhắc bỏ nhãn này nếu URL nhạy cảm, dài hoặc thay đổi nhiều.

Nếu file `prometheus.yml` đã có `scrape_configs`, chỉ thêm một **phần tử job** mới; không khai báo hai khóa `scrape_configs` cấp cao nhất.

### 5.1. Tham số kết nối của HTTP SD

| Tham số | Vai trò |
| --- | --- |
| `url` | Endpoint discovery (bắt buộc) |
| `refresh_interval` | Khoảng hỏi lại, mặc định 60s |
| `basic_auth` | Xác thực HTTP Basic |
| `authorization` | Header Authorization, ví dụ bearer token |
| `oauth2` | Cấu hình OAuth2 nếu có |
| `tls_config` | CA, certificate, key và TLS |
| `proxy_url` / proxy options | Định tuyến qua proxy phù hợp |
| `http_headers` | Header bổ sung khi được hỗ trợ |

Những thiết lập này là **HTTP client cho discovery request**. Chúng khác với auth/TLS được cấu hình ở cấp `scrape_config` để truy cập `/metrics` của exporters.

## 6. Target relabeling: từ discovered target đến active target

Có target trong JSON **không đồng nghĩa** chắc chắn Prometheus sẽ scrape nó: mỗi target còn đi qua `relabel_configs`.

Giả sử discovery trả:

```json
[
  {
    "targets": ["10.1.1.10:9100", "10.1.1.11:9100"],
    "labels": {"env": "staging", "__meta_role": "node", "__meta_zone": "a"}
  },
  {
    "targets": ["10.1.2.10:8080"],
    "labels": {"env": "staging", "__meta_role": "app", "__meta_zone": "b"}
  }
]
```

Với rule `keep role=node` ở trên:

- Hai địa chỉ cổng 9100 được giữ làm target của job `node-http-sd`.
- Địa chỉ cổng 8080 bị loại trước scrape.
- Metadata `__meta_zone="a"` có thể trở thành nhãn thường `zone="a"`.
- Các nhãn nội bộ `__meta_*` còn lại không tự động thành nhãn TSDB.

Ví dụ nhãn cuối cùng cho một target được giữ (trước khi tính đến labels từ exporter):

```text
job="node-http-sd"
instance="10.1.1.10:9100"
env="staging"
zone="a"
discovery_source="http://inventory.internal:8001/api/prometheus/targets"
```

### 6.1. Target relabeling khác metric relabeling

| Bước | Thời điểm | Tác dụng |
| --- | --- | --- |
| `relabel_configs` | Sau discovery, **trước scrape** | Chọn/loại target, biến đổi địa chỉ hoặc target labels |
| `metric_relabel_configs` | Sau scrape, **trước lưu sample** | Lọc/sửa nhãn metric của samples từ target |
| Recording rules | Sau khi samples đã lưu trong TSDB | Truy vấn và tạo series kết quả theo lịch |
| Dashboard Grafana | Khi query API | Hiển thị dữ liệu đã có |

Nếu `keep` drop 80 trong 100 target, Prometheus chỉ scrape 20 target còn lại. Kiểm tra **Service Discovery**, **Targets** và API `/api/v1/targets?state=any` để phân biệt discovered, active và dropped.

### 6.2. Nhãn nội bộ định tuyến

`__address__` thường lấy từ địa chỉ trong `targets`. `__scheme__` và `__metrics_path__` định nghĩa scheme/path scrape; có thể sửa qua relabeling nếu hệ thống có nhu cầu đặc biệt. Chúng **khác** với URL của HTTP SD.

Không cho một inventory không đáng tin kiểm soát tự do `__address__`, `__scheme__` hoặc nhãn định tuyến: nó có thể khiến Prometheus kết nối tới dịch vụ không được phép.

## 7. Cập nhật, refresh lỗi và tính nhất quán dữ liệu

### 7.1. Mỗi refresh thành công là một snapshot đầy đủ

```text
t=00s  GET -> 200 [A, B]      Active: A, B
t=30s  GET -> 200 [A, B, C]   Active: A, B, C
t=60s  GET -> 200 [B, C]      Active: B, C
t=90s  GET -> 200 []          Active: rỗng
```

Nếu service inventory đang cập nhật nhiều nguồn mà response được tạo giữa chừng, nó có thể vô tình thiếu target vẫn còn sống. HTTP SD service nên trả **snapshot nhất quán**, không trả danh sách nửa hoàn tất.

### 7.2. Refresh thất bại giữ snapshot đang có

Theo tài liệu chính thức, khi không tải được bản mới, Prometheus **tiếp tục sử dụng danh sách target hiện tại trong bộ nhớ**:

```text
t=00s  GET -> 200 [A, B]       Active: A, B
t=30s  GET -> 503              Active: A, B (cache cũ)
t=60s  GET -> JSON lỗi         Active: A, B (cache cũ)
t=90s  GET -> 200 [B]          Active: B
```

Ảnh hưởng:

- Nếu A vẫn còn hoạt động, Prometheus có thể tiếp tục scrape A bình thường dù nguồn inventory đã lỗi.
- Nếu A đã biến mất, Prometheus còn thử scrape A; `up` có thể chuyển `0`.
- Nếu C mới xuất hiện trong lúc inventory lỗi, Prometheus chưa khám phá C; **không có series `up` cho C**.
- Cache này **không được lưu bền vững qua restart**. Prometheus restart khi HTTP SD đang lỗi có thể chưa có danh sách target nào từ nguồn này.

### 7.3. Phân biệt những trạng thái tưởng giống nhau

| Tình huống | Hệ quả với `up` |
| --- | --- |
| Target còn trong inventory nhưng endpoint `/metrics` lỗi | `up=0` cho target active đó |
| Target còn trong inventory, scrape thành công | `up=1` |
| HTTP SD trả `200 []` và target bị loại | Series `up` cũ có thể stale/biến mất, không phải chuyển tự động thành 0 |
| HTTP SD GET thất bại nhưng còn cache | `up` vẫn phản ánh những target **cũ** được tiếp tục scrape |
| HTTP SD lỗi ngay sau restart | Có thể không có target từ nguồn, và không có series `up` tương ứng |

Một alert:

```promql
up{job="node-http-sd"} == 0
```

chỉ phát hiện những target **vẫn còn được biết đến** nhưng scrape thất bại. Nếu job bắt buộc phải có ít nhất một target, có thể thêm kiểm tra hiện diện:

```promql
absent(up{job="node-http-sd"})
```

Nếu một job **được phép không có target**, alert `absent` không nên bật vô điều kiện.

### 7.4. Độ trễ từ inventory đến alert

Giả sử refresh 30s, scrape 15s, evaluation 30s và `for: 2m`. Một instance mới có thể phải chờ gần một nhịp refresh để được nhận ra, tiếp tục chờ đến scrape đầu tiên, sau đó chờ nhịp rule evaluation. `for` lại yêu cầu điều kiện tồn tại đủ lâu trước khi chuyển alert sang firing.

Giảm refresh interval có thể giúp phát hiện target sớm hơn nhưng **không tăng tần suất sample** của target đang có. Đó là công việc của `scrape_interval`.

## 8. HTTP SD so với static configs và file SD

| Khía cạnh | `static_configs` | `file_sd_configs` | `http_sd_configs` |
| --- | --- | --- | --- |
| Nguồn target | Khai báo trong `prometheus.yml` | File JSON/YAML tại filesystem Prometheus | Endpoint HTTP/HTTPS |
| Thay đổi động | Thường cần reload cấu hình | Theo dõi file và đọc lại định kỳ | GET định kỳ theo `refresh_interval` |
| Format | YAML cấu hình | JSON hoặc YAML target groups | JSON target groups |
| Vị trí phù hợp | Một số target cố định | Công cụ ghi file trên cùng host/volume | CMDB/inventory API tập trung |
| Bảo mật | Phân quyền file cấu hình | Phân quyền filesystem | TLS, Basic, bearer, OAuth2... |
| Mặc định kiểm tra lại | Theo việc reload config | Theo file watch, và fallback refresh | Mặc định 60 giây |
| Độ phức tạp vận hành | Thấp | Vừa | Phải vận hành và quan sát HTTP SD service |

**HTTP SD không phải API query của Prometheus.** URL trong `http_sd_configs` là nguồn dữ liệu do bạn cung cấp. API `http://prometheus:9090/api/v1/targets` có nhiệm vụ báo trạng thái các target **Prometheus đang sử dụng**, không phải endpoint mà HTTP SD phải gọi để lấy inventory (trừ một tích hợp đặc thù được thiết kế rõ).

Chọn HTTP SD khi bạn đã có nguồn inventory trung tâm và muốn adapter chuẩn hóa dữ liệu thành target groups. Không cần tạo thêm HTTP SD server chỉ để phục vụ vài địa chỉ exporter hoàn toàn cố định.

## 9. Lab: tạo HTTP SD server có thể đổi danh sách đích

Lab dùng **Python standard library**, chạy trên máy phát triển có Prometheus cài trực tiếp trên **cùng host**, không cần framework bên ngoài. Một process HTTP nhỏ cung cấp:

- `GET /targets`: JSON array của target groups cho HTTP SD.
- `GET /metrics`: một Counter kiểu Prometheus text để thật sự scrape.
- `POST /admin/state`: bật/tắt việc liệt kê target từ API.

**Chỉ dùng cho môi trường thử nghiệm:** API điều khiển này không có xác thực, vì vậy server chỉ lắng nghe `127.0.0.1`. Không triển khai nguyên mẫu này trên production hoặc mở nó ra Internet.

### 9.1. Tạo `http_sd_lab.py`

```python
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock

lock = Lock()
state = {"enabled": True, "metrics_requests": 0}


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, content_type, body):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def reply_json(self, code, data):
        body = (json.dumps(data) + "\n").encode("utf-8")
        self.reply(code, "application/json; charset=utf-8", body)

    def do_GET(self):
        if self.path == "/targets":
            with lock:
                enabled = state["enabled"]

            target_groups = (
                [
                    {
                        "targets": ["127.0.0.1:8001"],
                        "labels": {
                            "env": "lab",
                            "__meta_lab_role": "demo",
                            "__meta_lab_team": "observability",
                        },
                    }
                ]
                if enabled
                else []
            )
            self.reply_json(200, target_groups)
            return

        if self.path == "/metrics":
            with lock:
                state["metrics_requests"] += 1
                count = state["metrics_requests"]

            body = (
                "# HELP lab_metrics_requests_total Total requests to /metrics.\n"
                "# TYPE lab_metrics_requests_total counter\n"
                f'lab_metrics_requests_total{{service="http-sd-lab"}} {count}\n'
            ).encode("utf-8")
            self.reply(
                200,
                "text/plain; version=0.0.4; charset=utf-8",
                body,
            )
            return

        self.reply_json(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/admin/state":
            self.reply_json(404, {"error": "not found"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 256:
                raise ValueError("invalid payload length")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("invalid object")
            if type(data.get("enabled")) is not bool:
                raise ValueError("enabled must be boolean")
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
            self.reply_json(400, {"error": "expected enabled boolean"})
            return

        with lock:
            state["enabled"] = data["enabled"]

        self.reply_json(200, {"enabled": data["enabled"]})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8001), Handler)
    print("Discovery API: http://127.0.0.1:8001/targets")
    print("Metrics API:   http://127.0.0.1:8001/metrics")
    server.serve_forever()
```

Chạy chương trình trong một terminal:

```bash
python http_sd_lab.py
```

Giải thích:

- Dịch vụ chạy ở cổng `8001`, gồm hai endpoint GET với **hai định dạng dữ liệu khác nhau**.
- Khi `enabled=true`, `/targets` trả group chứa chính địa chỉ `127.0.0.1:8001`; khi false, trả `[]`.
- `/metrics` trả counter `lab_metrics_requests_total` và tăng counter cho mỗi request tới endpoint này.
- `__meta_lab_role` và `__meta_lab_team` là metadata cho ví dụ target relabeling. Chúng không tồn tại trong exposition của `/metrics` trừ khi bạn tự thêm metric labels; trong lab nhãn `team` sẽ do Prometheus gắn sau relabeling.

**Giới hạn của lab:** Counter trong chương trình chỉ lưu trong bộ nhớ; khi restart process, counter bắt đầu lại từ 0. Đây là hành vi reset Counter hợp lệ. Server không có state persistence, xác thực hoặc kiểm tra nguồn inventory thật.

### 9.2. Kiểm tra hợp đồng bằng curl

Trong terminal khác:

```bash
curl -i http://127.0.0.1:8001/targets
curl -i http://127.0.0.1:8001/metrics
```

Kết quả mong đợi:

| Endpoint | Content-Type | Body |
| --- | --- | --- |
| `/targets` | `application/json; charset=utf-8` | JSON array gồm một group khi enabled |
| `/metrics` | `text/plain; version=0.0.4; charset=utf-8` | Các dòng `HELP`, `TYPE`, sample Counter |

Xem JSON đã parse được hay không:

```bash
curl -fsS http://127.0.0.1:8001/targets | python -m json.tool
```

**Chú ý:** Lệnh `python -m json.tool` đọc từ stdin. Nếu chạy riêng không pipe hoặc input, lệnh có thể chờ dữ liệu; nên dùng trọn lệnh trên khi thực hành.

### 9.3. Thêm job HTTP SD vào `prometheus.yml`

Ví dụ file đầy đủ tối giản:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 10s

scrape_configs:
  - job_name: lab-http-sd
    metrics_path: /metrics
    http_sd_configs:
      - url: http://127.0.0.1:8001/targets
        refresh_interval: 10s
    relabel_configs:
      - source_labels: [__meta_lab_role]
        regex: demo
        action: keep
      - source_labels: [__meta_lab_team]
        target_label: team
```

Nếu thêm vào file Prometheus đang dùng, chỉ thêm phần tử `- job_name: lab-http-sd` vào danh sách `scrape_configs` hiện hữu. Không khai báo thêm một khóa `scrape_configs` thứ hai ở root.

Kiểm tra cấu hình:

```bash
promtool check config prometheus.yml
```

Khởi động/reload Prometheus theo quy trình của lab. Sau đó mở Status → **Service Discovery**, Status → **Targets**, hoặc API `/api/v1/targets?state=any` (giao diện có thể khác nhau theo phiên bản).

Kỳ vọng:

- HTTP SD GET `/targets` mỗi khoảng 10 giây.
- Prometheus active target `127.0.0.1:8001` có nhãn `job="lab-http-sd"`, `env="lab"` và `team="observability"`.
- HTTP scrape `/metrics` mỗi khoảng 5 giây.
- `up{job="lab-http-sd"}` có giá trị 1 sau khi scrape thành công.

Các truy vấn thử:

```promql
up{job="lab-http-sd"}
lab_metrics_requests_total{job="lab-http-sd"}
lab_metrics_requests_total{team="observability"}
rate(lab_metrics_requests_total{job="lab-http-sd"}[1m])
```

`rate(...[1m])` cần ít nhất hai sample trong cửa sổ; ngay khi khởi chạy có thể chưa có kết quả.

**Mạng container:** Nếu Prometheus chạy trong Docker, `127.0.0.1` từ container là loopback **của container đó**, nên không kết nối được Python server trên host. Với Docker Desktop có thể dùng hostname host gateway phù hợp, còn Linux Docker Engine có thể cần cấu hình mạng bổ sung. Nếu hai dịch vụ chạy trong cùng Compose network, hãy dùng tên service thật và địa chỉ được khai báo trong danh sách targets. Không sửa demo server thành mở trên mọi interface nếu không có biện pháp truy cập phù hợp.

### 9.4. Chủ động loại target khỏi discovery

Chạy trong shell hỗ trợ cú pháp curl ví dụ (trên PowerShell có thể dùng `curl.exe`):

```bash
curl -X POST http://127.0.0.1:8001/admin/state \
  -H 'Content-Type: application/json' \
  -d '{"enabled":false}'
```

Đọc lại:

```bash
curl -i http://127.0.0.1:8001/targets
```

Body phải là `[]` với status 200. Sau lần refresh tiếp theo, Prometheus gỡ target khỏi active discovery của job. Quan sát:

```promql
up{job="lab-http-sd"}
absent(up{job="lab-http-sd"})
```

`up` có thể **biến mất** khỏi instant query khi series được đánh dấu stale, thay vì có giá trị 0. Không giả định chuyển trạng thái xảy ra tại một giây cố định, vì còn refresh, lịch scrape, staleness và thời điểm query.

Bật lại target:

```bash
curl -X POST http://127.0.0.1:8001/admin/state \
  -H 'Content-Type: application/json' \
  -d '{"enabled":true}'
```

Quan sát target xuất hiện trở lại sau refresh và có `up=1` khi scrape thành công.

### 9.5. Thử lỗi HTTP SD khác việc trả `[]`

Để thấy sự khác biệt, trước hết bật `enabled=true` và chắc chắn Prometheus đã discovery thành công. Sau đó dừng Python server:

- HTTP SD GET thất bại: nếu đã có snapshot thành công, Prometheus **giữ target cũ** trong bộ nhớ.
- Scrape `/metrics` cũng thất bại vì cùng một process đã dừng: `up` có thể chuyển thành 0 cho target cũ.

Lab này gộp discovery và metrics vào một process nên hai lỗi cùng xảy ra. Trong production, inventory API và exporters thường là các dịch vụ độc lập; discovery có thể lỗi trong khi metrics vẫn scrape được, hoặc ngược lại.

Khi Python server chạy lại, Prometheus có thể refresh được danh sách và tiếp tục scrape. Để tạo trạng thái **không còn target** mà API vẫn khỏe, dùng `POST /admin/state` trả `enabled=false` như phần trước.

## 10. Kiểm tra trạng thái discovery và metric nội bộ

### 10.1. API Targets của Prometheus

Sau khi job chạy, gọi:

```bash
curl -fsS "http://127.0.0.1:9090/api/v1/targets?state=any"
```

Trong response, những trường hữu ích bao gồm:

| Trường | Ý nghĩa |
| --- | --- |
| `activeTargets` | Target đang được scrape sau relabeling |
| `droppedTargets` | Những target bị loại bởi target relabeling (có thể chịu giới hạn hiển thị) |
| `discoveredLabels` | Nhãn có ở bước discovery, kể cả metadata tạm phù hợp |
| `labels` | Nhãn target sau relabeling |
| `scrapeUrl` | URL `/metrics` mà Prometheus thực sự scrape |
| `health`, `lastError` | Tình trạng scrape và lỗi gần nhất |

Nếu endpoint JSON đã có một target mà nó không xuất hiện trong activeTargets, hãy kiểm tra nhãn và `keep/drop` trong `relabel_configs`. Nếu nó active nhưng `health="down"`, chuyển sang xử lý scrape URL, mạng, timeout, auth và body exposition.

### 10.2. Theo dõi lỗi refresh của HTTP SD

Prometheus thường có chỉ số:

```promql
prometheus_sd_http_failures_total
increase(prometheus_sd_http_failures_total[10m])
```

Tài liệu và phiên bản khác cũng có thể nhắc tới các metric nhóm refresh chung, chẳng hạn `prometheus_sd_refresh_failures_total` và `prometheus_sd_refresh_duration_seconds`. **Kiểm tra `/metrics` của Prometheus đang chạy** để xác nhận những tên metric thực sự tồn tại trước khi đưa vào alerting rule; metric và labels nội bộ có thể thay đổi theo phiên bản.

Một dashboard hữu ích cần có cả:

- Lỗi refresh HTTP SD và thời gian phục vụ discovery.
- Số lượng target active/dropped theo job.
- `up`, `scrape_duration_seconds` và các metric scrape của target.
- Số active series và tốc độ ingest để phát hiện thay đổi cardinality sau cập nhật inventory.

Nếu HTTP SD lỗi nhưng cache target cũ còn hoạt động, nhiều metric `up` vẫn bằng 1. Vì vậy **`up` không đủ để giám sát sức khỏe discovery**.

### 10.3. Bộ truy vấn thực hành

```promql
# Target đã biết còn scrape được không?
up{job="lab-http-sd"}

# Phân bố theo nhãn đã relabel.
count by (job, env, team) (up{job="lab-http-sd"})

# Job bắt buộc nhưng không còn bất kỳ series up nào.
absent(up{job="lab-http-sd"})

# Discovery HTTP lỗi trong khoảng 10 phút.
increase(prometheus_sd_http_failures_total[10m])

# Tổng series trong TSDB head.
prometheus_tsdb_head_series
```

Với biểu thức `count by(...)`, vector trống có thể cho ra **không có series**, khác một sample chứa 0. Đừng dùng fallback `or vector(0)` tùy tiện cho alert “sức khỏe” nếu nó có thể che giấu pipeline mất dữ liệu.

## 11. Thiết kế hợp đồng HTTP SD cho production

Một service discovery endpoint tốt nên thiết kế theo bộ tiêu chí rõ ràng:

| Nội dung | Câu hỏi thiết kế | Quy ước đề xuất |
| --- | --- | --- |
| Địa chỉ | Prometheus thực sự kết nối tới IP và port nào? | Chuẩn hóa hostname/IP, port và kiểm tra từ mạng Prometheus |
| Tính đầy đủ | GET mới có phản ánh toàn bộ target trong phạm vi không? | Snapshot nhất quán; không dùng delta |
| Nguồn dữ liệu | Khi backend inventory lỗi thì làm gì? | Trả lỗi và telemetry, không trả `[]` giả |
| Grouping | Target có chung nhãn có được nhóm cùng nhau không? | Gom group theo label set ổn định |
| Nhãn | Nhãn nào nên xuất thành series? | Chỉ giữ nhãn hữu hạn, có giá trị vận hành |
| Refresh | Inventory mới được phản ánh sau bao lâu? | Đặt SLA và chọn `refresh_interval` |
| Auth/TLS | Ai được xem và sửa inventory? | Xác thực, phân quyền, HTTPS/mTLS khi cần |
| Quan sát | Làm sao biết discovery đã lỗi hoặc cũ? | Log, latency, refresh errors, age của snapshot |
| Thử nghiệm | Thay đổi contract có làm target biến mất không? | JSON validation, contract tests, rollout từng job |

**Nguyên tắc snapshot:** Ở mỗi lần GET, hãy tạo danh sách đầy đủ và nhất quán tại một thời điểm. Nếu nguồn inventory dùng nhiều bảng, không ghép kết quả trong trạng thái mới nửa chừng. Nên xuất thêm telemetry **của chính discovery service**, ví dụ số target trả về, thời điểm snapshot gần nhất và số lỗi backend.

### 11.1. Nhãn ổn định và chi phí cardinality

Giả sử HTTP SD cung cấp 20 instance, mỗi instance phát metric Counter có 4 method, 5 code, 50 route đã chuẩn hóa: số series tối đa theo phép nhân các chiều có thể là `20 × 4 × 5 × 50 = 20.000` cho một metric nếu mọi tổ hợp đều xuất hiện. Nếu thêm nhãn `request_id` có giá trị duy nhất theo mỗi request, số series có thể tăng không kiểm soát.

Cần phân biệt:

- **Thêm target:** tăng số endpoint scrape và số series từ exporter.
- **Thêm nhãn ổn định:** tăng khả năng phân tích, đôi khi tăng số lượng series nếu phân tách tổ hợp mới.
- **Đổi giá trị nhãn đã được lưu:** có thể tạo danh tính series mới dù địa chỉ exporter không đổi.
- **Thay `refresh_interval`:** thay tải discovery, không trực tiếp thay số sample của target đang có.

### 11.2. Ước tính chi phí theo các đồng hồ khác nhau

Giả sử một Prometheus dùng HTTP SD có 1.200 target:

- `refresh_interval=60s`: một GET danh sách đầy đủ mỗi phút, khoảng 1.200 entry.
- `scrape_interval=15s`: theo lịch trung bình khoảng **80 target scrapes mỗi giây**.
- Nếu mỗi target có 1.000 series active thì tổng tối đa minh họa khoảng **1,2 triệu active series**, còn phải xét labels và metric thực tế.

Giảm refresh từ 60s xuống 5s làm số GET inventory theo lịch tăng khoảng **12 lần**, nhưng không tăng độ phân giải thời gian của samples. Giảm scrape interval từ 15s xuống 5s làm số lần thu thập/samples theo lịch tăng khoảng **3 lần** nếu số target và số metric giữ nguyên.

## 12. Bảo mật nguồn discovery và hạn chế phạm vi scrape

Prometheus hỗ trợ xác thực tới HTTP SD bằng các cơ chế HTTP client như TLS, Basic, Authorization hoặc OAuth2 khi được phiên bản hỗ trợ.

Ví dụ có bearer token được lưu trong file riêng:

```yaml
scrape_configs:
  - job_name: private-http-sd
    http_sd_configs:
      - url: https://sd.internal.example/api/v1/targets
        refresh_interval: 1m
        authorization:
          type: Bearer
          credentials_file: /etc/prometheus/secrets/sd-token
        tls_config:
          ca_file: /etc/prometheus/certs/internal-ca.pem
    relabel_configs:
      - source_labels: [__meta_role]
        regex: node
        action: keep
```

Đây là cấu hình **minh họa**; khi dùng thật phải chuẩn bị chứng chỉ, mount secret, DNS, quyền đọc file và kiểm chứng phiên bản Prometheus.

Các nguyên tắc quan trọng:

1. URL HTTP SD **không được coi là secret**. Không nhúng API token vào URL hoặc query string; dùng cơ chế credentials phù hợp và loại khỏi Git.
2. Không cho người không được phép chỉnh response target list. Một nguồn bị điều khiển có thể khiến Prometheus scrape **địa chỉ ngoài phạm vi cho phép**, gây nguy cơ kết nối nhầm dịch vụ.
3. Kiểm tra hostname/IP/port trong inventory; dùng allowlist hoặc giới hạn mạng thích hợp cho target scrape, đặc biệt ở production.
4. Bảo vệ metadata có thể chứa thông tin hạ tầng; không copy nhãn tạm chứa thông tin nhạy cảm thành nhãn TSDB.
5. Nếu HTTP SD qua proxy, bảo đảm proxy được phép truy cập endpoint nội bộ và không làm rò nội dung response.
6. Credentials dành cho HTTP SD **khác** credentials của exporters; cần cấu hình scrape target độc lập trong `scrape_configs`.

## 13. Bảng xử lý sự cố HTTP SD

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và hướng xử lý |
| --- | --- | --- |
| Không thấy target dù đã cấu hình HTTP SD | Sai DNS/URL, timeout, auth hoặc firewall | Gửi GET từ mạng Prometheus, xem Service Discovery và logs |
| HTTP 200 nhưng refresh vẫn lỗi | JSON sai schema hoặc Content-Type không đúng | `curl -i`, validate JSON, kiểm tra string labels |
| Target trong JSON nhưng không active | Regex `keep/drop` hoặc target relabeling sai | So sánh `discoveredLabels` và `labels`, droppedTargets |
| Target active nhưng `up=0` | Endpoint `/metrics` lỗi, timeout, TLS, auth hoặc exposition sai | Xem `scrapeUrl`, `lastError`, truy cập trực tiếp metrics endpoint |
| HTTP SD trả `[]`, `up` biến mất | Snapshot xác nhận không có target | Kiểm tra inventory upstream và chính sách target bắt buộc |
| HTTP SD trả 503, target cũ vẫn hiện | Prometheus dùng snapshot cache | Theo dõi metric refresh failure, kiểm tra backend discovery |
| Restart Prometheus xong không còn target | Cache HTTP SD không lưu qua restart, endpoint đang lỗi | Khôi phục discovery và chờ refresh thành công |
| Target là `127.0.0.1:9100`, Prometheus chạy container | Loopback nằm trong container | Sửa địa chỉ theo mạng thực, tránh sửa thiếu kiểm soát |
| Biểu đồ Grafana đứt sau đổi nhãn inventory | Target labels thay đổi tạo series mới | Đối chiếu labels và loại nhãn động |
| `absent(up)` báo nhầm | Job được phép có 0 target | Chỉ cảnh báo hiện diện cho job có inventory tối thiểu bắt buộc |
| Số series tăng mạnh | Nhãn có cardinality cao hoặc thêm nhiều targets | Kiểm tra labels, `prometheus_tsdb_head_series`, scrape samples |
| Inventory chậm | Snapshot quá lớn, refresh quá dày hoặc backend quá tải | Cache, giảm payload, điều chỉnh refresh interval |

### Quy trình điều tra nhanh

1. Gọi **đúng URL discovery** từ môi trường Prometheus; kiểm tra HTTP status, Content-Type và toàn bộ body.
2. Xác nhận JSON là array, có `targets` và `labels` hợp lệ, và mỗi lần thành công trả full snapshot.
3. Kiểm tra **Service Discovery** để biết Prometheus đã nhận gì, sau đó **Targets** để biết target nào active, dropped, hoặc bị scrape lỗi.
4. Đối chiếu `__meta_*`, `relabel_configs`, nhãn `job` và `instance`. Kiểm tra regex `keep/drop`.
5. Với target active và `up=0`, kiểm tra URL `/metrics`, kết nối mạng, auth/TLS, thời gian và format.
6. Với HTTP SD refresh lỗi nhưng targets còn, đánh giá khả năng snapshot cache đã cũ; dùng telemetry discovery để biết tình trạng backend.
7. Với truy vấn recording rules/Grafana bị trống, kiểm tra sự hiện diện time series, staleness, nhãn đã đổi và cửa sổ PromQL trước khi sửa dashboard.

## 14. Bài tập: chọn target bằng metadata

Một HTTP SD service trả:

```json
[
  {
    "targets": ["10.1.1.10:9100", "10.1.1.11:9100"],
    "labels": {"env": "prod", "__meta_role": "node", "__meta_zone": "a"}
  },
  {
    "targets": ["10.1.2.10:9100"],
    "labels": {"env": "staging", "__meta_role": "node", "__meta_zone": "b"}
  },
  {
    "targets": ["10.1.3.10:8080"],
    "labels": {"env": "prod", "__meta_role": "app", "__meta_zone": "a"}
  }
]
```

**Đề bài:** Job `node-prod` chỉ scrape Node Exporter ở môi trường `prod`, đồng thời giữ `zone` làm nhãn thường.

Một cấu hình phù hợp:

```yaml
scrape_configs:
  - job_name: node-prod
    http_sd_configs:
      - url: https://inventory.example.internal/targets
        refresh_interval: 1m
    relabel_configs:
      - source_labels: [__meta_role]
        regex: node
        action: keep
      - source_labels: [env]
        regex: prod
        action: keep
      - source_labels: [__meta_zone]
        target_label: zone
```

Với payload trên, hai active targets được chọn là `10.1.1.10:9100` và `10.1.1.11:9100`. Target staging bị loại theo `env` và target app bị loại theo role. Sau đó vẫn phải kiểm tra `up` để chắc rằng endpoint metrics của hai node kết nối được.

### Câu hỏi tự kiểm tra

1. Vì sao HTTP SD không chấp nhận `304 Not Modified` thay vì `200` và snapshot đầy đủ?
2. Khi inventory thực sự không có target, response hợp lệ là gì?
3. Vì sao trả `[]` khi database inventory lỗi có thể gây hại?
4. `__meta_zone` có tự trở thành nhãn `zone` trong TSDB không?
5. `refresh_interval=10s` có buộc Prometheus scrape metrics mỗi 10 giây không?
6. Khi một target bị xóa khỏi JSON, vì sao `up` có thể biến mất thay vì chuyển thành 0?
7. Prometheus vẫn scrape target cũ khi HTTP SD trả lỗi liên tiếp vì sao?
8. Nếu có `up=0` đồng thời với lỗi refresh HTTP SD, cần điều tra hai đường kết nối nào?
9. Vì sao quyền sửa HTTP SD target list là quyền nhạy cảm?
10. Nên lọc target ứng dụng khỏi job Node Exporter ở bước nào?

**Đáp án định hướng:** (1) hợp đồng yêu cầu 200 với toàn bộ danh sách; (2) 200 + `[]`; (3) nó làm mất danh sách cũ và các target có thể stale; (4) không, phải relabel sang tên thường; (5) không, đó là lịch discovery; (6) vì không còn target, `up` cũ có thể stale; (7) có snapshot cache trong bộ nhớ; (8) GET discovery và GET metrics; (9) có thể hướng Prometheus kết nối các địa chỉ không được phép; (10) `relabel_configs` với `keep` hoặc lọc rõ phạm vi từ inventory.

## 15. Checklist triển khai

- [ ] HTTP discovery trả GET `200` với `Content-Type: application/json` và JSON UTF-8 đúng array target groups.
- [ ] Mỗi response thành công là **full snapshot**; `[]` chỉ dùng khi thật sự không có target.
- [ ] Dữ liệu nguồn lỗi được phản hồi bằng lỗi và telemetry, không ngụy tạo danh sách rỗng.
- [ ] Mỗi target address có thể được Prometheus kết nối trong mạng thật.
- [ ] Label values là chuỗi, nhãn có ý nghĩa và cardinality thấp; `__meta_*` được relabel đúng.
- [ ] `refresh_interval` và `scrape_interval` được chọn độc lập theo yêu cầu và ngân sách tải.
- [ ] TLS/auth/secret, phân quyền sửa inventory và giới hạn đích kết nối đã được kiểm soát.
- [ ] Đã kiểm tra cấu hình bằng `promtool check config` và hợp đồng JSON bằng `curl`.
- [ ] Đã kiểm tra Service Discovery, Targets và API `/api/v1/targets?state=any`.
- [ ] Có giám sát refresh failures và freshness của inventory, độc lập với `up`.
- [ ] Đã thử ba trạng thái: snapshot có target, snapshot `[]` và refresh thất bại rồi phục hồi.
- [ ] Đã xem tác động lên PromQL, recording/alerting rules, TSDB và Grafana khi thêm/xóa target hoặc thay đổi labels.

## Tài liệu tham khảo

- [Prometheus — Writing HTTP service discovery](https://prometheus.io/docs/prometheus/latest/http_sd/): hợp đồng GET/200/JSON, refresh, snapshot đầy đủ, cache và bảo mật.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `http_sd_configs`, `scrape_configs`, `relabel_configs` và các thuộc tính HTTP client.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/targets` và metadata target.
- [Prometheus — Relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): các thao tác keep, drop và replace với internal labels.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): nhãn, tên metric và cardinality.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): cách biểu thức và `for` ảnh hưởng tới cảnh báo.
