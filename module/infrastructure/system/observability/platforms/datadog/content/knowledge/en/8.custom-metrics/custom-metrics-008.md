# Thu thập endpoint OpenMetrics của ứng dụng

Một ứng dụng có thể công bố metrics qua HTTP để bộ thu thập chủ động đọc theo chu kỳ. Trong mô hình này, ứng dụng không gửi từng metric tới Agent. Datadog Agent sử dụng integration OpenMetrics để đọc endpoint, diễn giải metric family và chuyển dữ liệu tới Datadog.

Bài học dựng một endpoint nhỏ, chọn rõ những metric cần lấy và kiểm tra đường thu thập đầu cuối. Trọng tâm là phân biệt endpoint có phản hồi với dữ liệu được parse đúng, đồng thời giữ đúng ngữ nghĩa gauge, counter và label.

Các ví dụ cấu hình dùng đường integration với `openmetrics_endpoint`. Schema, cách đặt tên đầu ra và tùy chọn có thể khác theo phiên bản; hãy xác nhận phiên bản Agent cùng integration trước khi áp dụng cho hệ thống thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả mô hình pull từ Agent tới ứng dụng.
- Đọc các phần HELP, TYPE, sample và label trong exposition.
- Dựng endpoint lab bằng thư viện chuẩn Python.
- Cấu hình instance OpenMetrics với namespace và danh sách metric được chọn.
- Phân biệt counter tích lũy tại endpoint với số liệu được biểu diễn ở Datadog.
- Kiểm tra kết nối từ môi trường Agent, parse và dữ liệu mới.
- Nhận diện rủi ro wildcard, labels động và thu trùng.

Chuẩn bị môi trường lab riêng có Docker Compose, organization và site đã xác định, API key được cấp cùng quyền xem metrics. Lab có thể phát sinh mức sử dụng theo sản phẩm và phạm vi tổ chức.

Không cần cài Python trên host nếu chạy ứng dụng bằng container trong ví dụ.

## 2. Mô hình pull khác gửi DogStatsD

```mermaid
flowchart LR
    A[Ứng dụng: endpoint /metrics] -->|Phản hồi exposition khi được đọc| B[OpenMetrics check trong Agent]
    B --> C[Diễn giải family, kiểu và labels]
    C --> D[Pipeline metrics của Agent]
    D --> E[Datadog site và organization]
```

Agent cần truy cập được endpoint ứng dụng. API key Datadog được cấp cho Agent để gửi tiếp, không cần đặt vào payload exposition của ứng dụng.

Hai câu hỏi cần kiểm tra riêng:

```text
Agent có đọc được endpoint và tạo metrics không?

Agent có gửi dữ liệu tới đúng organization không?
```

Một HTTP request từ laptop thành công chưa chứng minh Agent trong container hoặc trên node khác đọc được cùng endpoint.

## 3. Endpoint công bố gì?

Một phần dữ liệu lab có thể như sau:

```text
# HELP app_queue_depth Current number of queued lab items.
# TYPE app_queue_depth gauge
app_queue_depth 8
# HELP app_http_requests Total requests handled by the lab work endpoint.
# TYPE app_http_requests counter
app_http_requests_total{method="GET",route="/work",status_class="2xx"} 0
# EOF
```

### Thành phần của exposition

| Thành phần | Ý nghĩa |
| --- | --- |
| `HELP` | Mô tả metric family |
| `TYPE` | Loại dữ liệu nguồn, như gauge hoặc counter |
| Tên sample | Tên giá trị được công bố theo quy tắc kiểu và định dạng |
| Labels | Các chiều của sample |
| Giá trị số | Đại lượng đo hoặc bộ đếm tại nguồn |
| Dấu kết thúc | Thành phần của định dạng OpenMetrics trong ví dụ |

Counter family và tên sample có thể khác nhau bởi hậu tố như `_total`. Khi cấu hình selector, cần theo cách parser và integration nhận diện family của phiên bản đang dùng.

### OpenMetrics và exposition Prometheus

Hai hệ sinh thái có nhiều phần tương thích, nhưng cần đọc đúng content type, phiên bản định dạng và metadata của nguồn. Không coi mọi trang text chứa con số là một endpoint metrics hợp lệ.

Một HTTP 200 trả HTML đăng nhập hoặc thông báo lỗi không chứng minh integration có thể parse metrics.

## 4. Chọn bộ metric nhỏ cho lần đầu

Lab chỉ công bố:

- `app_queue_depth`: gauge số phần tử đang chờ theo mô hình ứng dụng.
- `app_http_requests`: counter số request đã xử lý ở route `/work`.

Queue depth bắt đầu từ 8. Mỗi lần gọi `/work`, bộ đếm tăng một và queue depth giảm tối đa tới 0. Việc Agent đọc `/metrics` không làm tăng bộ đếm request nghiệp vụ này.

Định nghĩa đó giúp phân biệt lưu lượng scrape với hành vi cần quan sát. Một endpoint metrics khỏe không đồng nghĩa route nghiệp vụ đang hoạt động đúng trong mọi tình huống.

## 5. Cấu trúc thư mục lab

```text
openmetrics-learning/
├─ .env
├─ .gitignore
├─ compose.yaml
├─ app.py
└─ agent-conf/
   └─ openmetrics.d/
      └─ conf.yaml
```

Tất cả đường dẫn trong bài tính từ thư mục lab. Dùng một thư mục cùng tên project riêng để tránh thao tác nhầm workload khác.

`.gitignore`:

```gitignore
.env
.env.*
```

`.env` mẫu:

```dotenv
DD_API_KEY=<api-key-cua-organization-lab>
DD_SITE=datadoghq.eu
LAB_HOSTNAME=openmetrics-learning-lab-01
DATADOG_AGENT_IMAGE=datadog/agent:7
PYTHON_IMAGE=python:3.12-slim
```

Site EU là ví dụ. Thay bằng giá trị đúng cho organization nếu khác. `DD_SITE` nhận tên site, không phải URL giao diện.

Các image tag là ví dụ để dựng lab; ghi phiên bản hoặc digest đã kiểm tra khi cần tái hiện. Cấp API key qua cơ chế quản lý secret phù hợp, bảo vệ file cục bộ và không đưa secret vào Git hoặc output chia sẻ.

## 6. Viết ứng dụng công bố OpenMetrics

Tạo `app.py`:

```python
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

STATE_LOCK = threading.Lock()
REQUESTS_TOTAL = 0
QUEUE_DEPTH = 8


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def write_body(self, status, content_type, body):
        encoded = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def do_GET(self):
        global REQUESTS_TOTAL, QUEUE_DEPTH
        path = urlsplit(self.path).path

        if path == "/work":
            with STATE_LOCK:
                REQUESTS_TOTAL += 1
                QUEUE_DEPTH = max(0, QUEUE_DEPTH - 1)
                snapshot = {
                    "requests_total": REQUESTS_TOTAL,
                    "queue_depth": QUEUE_DEPTH,
                }
            self.write_body(200, "application/json", json.dumps(snapshot))
            return

        if path == "/metrics":
            with STATE_LOCK:
                requests_total = REQUESTS_TOTAL
                queue_depth = QUEUE_DEPTH
            lines = [
                "# HELP app_queue_depth Current number of queued lab items.",
                "# TYPE app_queue_depth gauge",
                f"app_queue_depth {queue_depth}",
                "# HELP app_http_requests Total requests handled by the lab work endpoint.",
                "# TYPE app_http_requests counter",
                'app_http_requests_total{method="GET",route="/work",status_class="2xx"} '
                    + str(requests_total),
                "# EOF",
                "",
            ]
            self.write_body(
                200,
                "application/openmetrics-text; version=1.0.0; charset=utf-8",
                "\n".join(lines),
            )
            return

        self.write_body(404, "text/plain; charset=utf-8", "not found\n")


if __name__ == "__main__":
    print("OpenMetrics lab listening on port 9000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 9000), Handler).serve_forever()
```

Mã tự tạo exposition chỉ nhằm làm rõ đường dữ liệu trong lab. Với ứng dụng lớn, sử dụng client hoặc exporter phù hợp giúp quản lý kiểu, escaping labels, tính đồng thời và các family phức tạp.

Các labels trong ví dụ có tập giá trị nhỏ. Không ghi query string, user ID, request ID hoặc thông tin xác thực vào label.

## 7. Cấu hình integration OpenMetrics

Tạo `agent-conf/openmetrics.d/conf.yaml`:

```yaml
init_config: {}

instances:
  - openmetrics_endpoint: http://app:9000/metrics
    namespace: lab.openmetrics
    metrics:
      - app_queue_depth
      - app_http_requests
    tags:
      - env:lab
      - service:openmetrics-lab
      - project:openmetrics-learning
```

### Ý nghĩa từng phần

| Trường | Vai trò |
| --- | --- |
| `openmetrics_endpoint` | URL mà check đọc từ môi trường Agent |
| `namespace` | Tiền tố để nhận diện metrics theo cấu hình integration |
| `metrics` | Danh sách chọn những family hoặc metric cần thu thập theo schema |
| `tags` | Ngữ cảnh chung của instance |

`app` là tên service trong mạng Compose của lab. Nó không phải hostname có ý nghĩa trên mọi máy bên ngoài project.

### Counter family và hậu tố _total

Trong endpoint OpenMetrics của ví dụ, family được khai báo là `app_http_requests`, còn sample counter là `app_http_requests_total`. Cấu hình chọn family phù hợp với đường integration đang minh họa.

Một nguồn Prometheus hoặc một phiên bản integration khác có thể yêu cầu chú ý quy tắc chọn tên và hậu tố đầu ra. Nếu counter không xuất hiện, kiểm tra family thực tế và hành vi parser của phiên bản; đừng tự đổi counter thành gauge để làm hết lỗi.

### Chọn rõ thay vì wildcard ngay từ đầu

Một ứng dụng có thể công bố nhiều metric mặc định từ runtime và thư viện. Thu toàn bộ bằng một biểu thức rộng có thể làm tăng số series, labels và mức sử dụng.

Bắt đầu với một danh sách nhỏ gắn với câu hỏi vận hành. Mở rộng sau khi biết số metric thực tế và tag được tạo.

## 8. Khai báo Compose

Tạo `compose.yaml`:

```yaml
services:
  app:
    image: '${PYTHON_IMAGE:?Can_chon_Python_image}'
    command: ["python", "-u", "/app/app.py"]
    volumes:
      - ./app.py:/app/app.py:ro
    ports:
      - "127.0.0.1:18082:9000"

  agent:
    image: '${DATADOG_AGENT_IMAGE:?Can_chon_Agent_image}'
    environment:
      DD_API_KEY: '${DD_API_KEY:?Can_cung_cap_API_key}'
      DD_SITE: '${DD_SITE:?Can_xac_nhan_site}'
      DD_HOSTNAME: '${LAB_HOSTNAME:?Can_dat_hostname_lab}'
      DD_ENV: lab
      DD_TAGS: "project:openmetrics-learning purpose:training"
      DD_APM_ENABLED: "false"
      DD_LOGS_ENABLED: "false"
    volumes:
      - ./agent-conf/openmetrics.d:/etc/datadog-agent/conf.d/openmetrics.d:ro
    depends_on:
      - app
```

Compose tạo mạng project để Agent truy cập `http://app:9000/metrics`. Port 18082 chỉ giúp người học kiểm tra từ loopback host; Agent không cần đi vòng qua port host đó.

`depends_on` thiết lập thứ tự khởi động cơ bản, không tự kiểm tra endpoint đã sẵn sàng. Một lỗi ban đầu khi ứng dụng còn khởi tạo cần được đối chiếu với lần thu thập sau đó.

Không cần publish cổng nhận DogStatsD cho đường pull này. Cũng không cần Docker socket hoặc quyền đặc biệt để Agent đọc endpoint HTTP trong mạng lab.

## 9. Khởi động và kiểm tra exposition trực tiếp

Chạy từ thư mục lab:

```powershell
docker compose -p openmetrics-learning config --quiet
docker compose -p openmetrics-learning up -d
docker compose -p openmetrics-learning ps
```

Dùng `--quiet` khi kiểm tra cấu hình để tránh in API key đã được nội suy.

Xem endpoint từ host:

```powershell
(Invoke-WebRequest 'http://127.0.0.1:18082/metrics').Content
```

Kết quả nên có hai family, gauge ban đầu bằng 8 và counter ban đầu bằng 0 nếu chưa gọi `/work`.

HTTP 200 mới là điều kiện đầu. Kiểm tra nội dung, TYPE, nhãn và giá trị. Nếu phản hồi là HTML hoặc lỗi parse, cần sửa exposition hoặc đường kết nối trước.

Kiểm tra log ứng dụng khi cần:

```powershell
docker compose -p openmetrics-learning logs --tail=30 app
```

Lệnh từ host không chứng minh đường mạng của Agent. Vì vậy, tiếp tục kiểm tra instance integration ở bước sau.

## 10. Xác nhận Agent nhận cấu hình và scrape thành công

```powershell
docker compose -p openmetrics-learning exec agent agent configcheck
docker compose -p openmetrics-learning exec agent agent status
```

Tìm integration OpenMetrics và đúng instance URL trong cấu hình. Sau đó đọc trạng thái thực thi: lần chạy, lần thành công, lỗi hoặc warning và dữ liệu được tạo theo output phiên bản.

Nếu cần một lần thu thập chẩn đoán được phép:

```powershell
docker compose -p openmetrics-learning exec agent agent check openmetrics
```

Lệnh check thực thi hoạt động đọc endpoint, không chỉ xem trạng thái cục bộ. Với lab nhỏ, một lần đọc giúp xác nhận parse và tên metric; tránh lặp liên tục không cần thiết.

Kiểm tra output trước khi chia sẻ vì cấu hình hoặc log có thể chứa thông tin nội bộ. Không in toàn bộ môi trường Agent.

### Các điều cần phân biệt

```text
Cấu hình được nhận diện
≠ endpoint truy cập được
≠ exposition parse đúng
≠ mọi metric được chọn đều khớp
≠ dữ liệu đã tới Datadog.
```

Giữ từng bước có bằng chứng riêng để sửa đúng chặng.

## 11. Tạo thay đổi sau khi có baseline

Chờ xác nhận ít nhất một lần scrape thành công rồi tạo vài request:

```powershell
Get-Date -Format o
1..3 | ForEach-Object {
    Invoke-RestMethod 'http://127.0.0.1:18082/work'
}
Get-Date -Format o

(Invoke-WebRequest 'http://127.0.0.1:18082/metrics').Content
```

Nếu nguồn chưa restart và trước đó chưa có request khác, endpoint sẽ thể hiện counter bằng 3 và queue depth bằng 5.

Counter tại nguồn là tổng tích lũy từ lúc ứng dụng khởi động. Datadog có thể biểu diễn dữ liệu đã được integration chuyển đổi thành số tăng hoặc rate theo cơ chế của phiên bản.

Tạo baseline trước giúp bạn hiểu chênh lệch giữa các lần scrape. Không mặc định giá trị counter đầu tiên mà collector nhìn thấy là số sự kiện mới trong một cửa sổ đã biết.

Nếu ứng dụng restart, counter nguồn trở về giá trị ban đầu theo mã lab. Integration cần xử lý reset theo cơ chế hỗ trợ; không tự cộng các snapshot tích lũy để tính tổng sự kiện.

## 12. Tìm dữ liệu tại Datadog

Mở đúng site, organization và khoảng thời gian. Tìm metrics theo namespace:

```text
lab.openmetrics
```

Với gauge trong ví dụ, tìm tên tương ứng như:

```text
lab.openmetrics.app_queue_depth
```

Tên counter và hậu tố đầu ra cần được xác nhận từ dữ liệu của phiên bản integration. Đối chiếu metric phát ra từ family `app_http_requests` thay vì suy đoán chỉ từ tên sample `_total` tại endpoint.

Dùng các tag:

```text
env:lab
service:openmetrics-lab
project:openmetrics-learning
```

Kiểm tra labels hữu ích của counter, như route và lớp trạng thái, đã được chuyển thành ngữ cảnh mong muốn theo cấu hình. Không giả định mọi label đều giữ nguyên tên hoặc tự xuất hiện trong mọi loại dữ liệu.

### Tiêu chí dữ liệu đúng

- Gauge phản ánh trạng thái mới của queue trong cửa sổ phù hợp.
- Counter được đọc theo ngữ nghĩa tăng thêm hoặc rate của pipeline, không phải gauge tổng tích lũy do tự ép kiểu.
- Tag và đơn vị phù hợp với nguồn.
- Có mẫu mới của đúng instance, không chỉ giá trị cũ còn trên biểu đồ.

Cửa sổ thu thập, chuyển tiếp và rollup khiến dữ liệu không nhất thiết xuất hiện ngay sau request. Ghi thời gian và chờ theo nhịp đã cấu hình, đồng thời kiểm tra lỗi nếu vượt kỳ vọng.

## 13. Labels và cardinality

Labels nguồn thường có thể trở thành các chiều của metrics theo cơ chế integration. Vì vậy, chúng ảnh hưởng trực tiếp đến số tổ hợp.

Các label có giá trị hữu hạn như method, route template hoặc lớp kết quả thường dễ kiểm soát hơn URL đầy đủ, request ID hoặc user ID.

Ví dụ nên tránh:

```text
route="/orders/123456"
request_id="request-unique-001"
```

Một hướng biểu diễn công việc:

```text
route="/orders/{order_id}"
```

Cú pháp route template chỉ minh họa ý nghĩa chuẩn hóa. Ứng dụng hoặc exporter cần công bố giá trị phù hợp; Agent không tự biết mọi đoạn đường dẫn nào là ID.

Không thu mọi labels chỉ vì endpoint có sẵn. Kiểm tra những chiều cần giữ, cách loại hoặc đổi nhãn được phiên bản hỗ trợ và tác động tới các truy vấn.

Namespace giúp đặt tên, không giảm cardinality của tập labels.

## 14. Histogram và summary cần được đọc theo mô hình nguồn

Khi mở rộng ngoài gauge và counter, endpoint có thể công bố histogram hoặc summary.

Histogram có thể gồm bucket, sum và count. Bucket có tính chất và biên riêng; không cộng tùy ý mọi bucket như những nhóm rời nhau nếu chúng biểu diễn số tích lũy theo ngưỡng.

Summary có thể công bố các quantile cục bộ. Trung bình các quantile qua nhiều instance không tự thành quantile toàn dịch vụ.

Integration có những khả năng chuyển đổi hoặc tổng hợp tùy cấu hình và phiên bản. Trước khi thu các family này, xác định:

- Nguồn công bố theo mô hình nào?
- Các bucket hoặc quantile có cùng cấu trúc giữa nguồn không?
- Datadog tạo loại metric và tên nào?
- Phép truy vấn toàn dịch vụ có được dữ liệu đó hỗ trợ không?
- Số metric cùng mức sử dụng tăng ra sao?

Không ép mọi thành phần của histogram thành gauge chỉ để thấy chúng xuất hiện. Giữ đúng ngữ nghĩa để còn phân tích được độ trễ và tỷ lệ theo ngưỡng.

## 15. Thu trùng, tải scrape và bảo vệ endpoint

### Thu trùng

Nếu cùng endpoint toàn cục được khai báo ở nhiều Agent, có thể tăng tải và làm dữ liệu trùng theo pipeline. Nếu mỗi endpoint mô tả một instance ứng dụng riêng, việc thu từng nguồn lại có thể cần thiết.

Xác định đối tượng được đo và nơi được giao scrape. Kiểm tra cả cấu hình tĩnh lẫn discovery để tránh khai báo chồng nhau.

### Tải đọc

Endpoint có thể tính toán nhiều dữ liệu mỗi lần scrape. Tần suất ngắn cùng nhiều collector có thể tăng tải ứng dụng. Chọn khoảng đọc, timeout và phạm vi metrics theo nhu cầu freshness cùng khả năng nguồn.

### Quyền và dữ liệu

Endpoint có thể công bố thông tin hạ tầng hoặc ứng dụng nhạy cảm. Trong lab, chỉ publish loopback host và dùng mạng project. Trong hệ thống thật, thiết kế xác thực, TLS và chính sách mạng phù hợp với cơ chế integration hỗ trợ.

Không đưa secret vào labels hoặc dùng việc bỏ xác minh TLS để vượt một lỗi chưa được hiểu.

## 16. Bảng khoanh vùng lỗi

| Hiện tượng | Kiểm tra tiếp |
| --- | --- |
| Host đọc được, Agent không đọc được | DNS và mạng của chính container Agent, hostname instance |
| HTTP 200 nhưng check parse lỗi | Content type, exposition, TYPE, syntax và nội dung có phải metrics không |
| Gauge có nhưng counter không có | Family, `_total`, selector và cách parser của phiên bản xử lý |
| Cấu hình đúng trong file nhưng instance không xuất hiện | Mount, nguồn cấu hình, schema và Agent thực sự đọc file nào |
| Counter đầu ra khác số tích lũy nguồn | Chuyển đổi monotonic, delta/rate, reset và cửa sổ |
| Endpoint có dữ liệu mới nhưng Datadog trống | Chuyển tiếp, site, API key, organization, thời gian và tag |
| Số metric tăng ngoài dự kiến | Wildcard, runtime metrics, labels động và metric dẫn xuất |
| Số tổng có vẻ bị nhân lên | Nhiều collector đọc cùng đối tượng hoặc truy vấn cộng nguồn trùng |

Không thay nhiều lớp cấu hình cùng lúc. Ghi chặng cuối đã có bằng chứng và kiểm tra chặng kế tiếp.

## 17. Hoàn thành và dọn lab

Hoàn thành khi bạn có bằng chứng:

- Endpoint trả exposition đúng với trạng thái lab.
- Agent nhận diện đúng instance và scrape thành công.
- Gauge cùng counter được thu thập với ngữ nghĩa đã xác nhận.
- Dữ liệu mới xuất hiện trong organization đích với tag lab.
- Giải thích được sự khác nhau giữa counter nguồn và cách biểu diễn đầu ra.

Ghi phiên bản image, khoảng thời gian, tên metric thực tế cùng truy vấn; không ghi API key.

Dừng project từ thư mục lab:

```powershell
docker compose -p openmetrics-learning down
```

File nguồn và secret cục bộ vẫn cần được quản lý. Dữ liệu đã gửi lên Datadog tiếp tục chịu chính sách lưu giữ của organization. Xử lý key lab theo quy trình khi không dùng nữa.

## 18. Tự kiểm tra

1. Pull OpenMetrics khác gửi metric qua DogStatsD như thế nào?
2. Vì sao đọc endpoint từ host chưa chứng minh Agent đọc được?
3. HELP, TYPE, sample và labels có vai trò gì?
4. Counter family khác sample `_total` ra sao trong ví dụ?
5. Vì sao cần baseline trước khi dùng một counter tích lũy để đối chiếu sự kiện mới?
6. Namespace có giải quyết labels cardinality cao không?
7. Vì sao HTTP 200 không đủ để xác nhận parse thành công?
8. Histogram bucket và summary quantile cần lưu ý gì khi tổng hợp nhiều nguồn?
9. Thu trùng endpoint có thể ảnh hưởng tải và kết quả như thế nào?

Hãy trả lời theo nguồn công bố, instance đọc, kiểu được diễn giải và dữ liệu mới tại Datadog. Cách tiếp cận này giúp endpoint OpenMetrics trở thành một hợp đồng dữ liệu có thể kiểm tra và vận hành lâu dài.
