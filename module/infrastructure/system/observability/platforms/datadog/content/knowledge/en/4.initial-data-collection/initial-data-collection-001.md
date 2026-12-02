# Dựng ứng dụng thử nghiệm và Agent trong môi trường riêng

Một môi trường thử nghiệm nhỏ giúp bạn nhìn rõ đường đi từ ứng dụng tới Agent rồi tới Datadog. Bạn có thể tạo request thành công, request chậm và request lỗi mà không ảnh hưởng dịch vụ thật; đồng thời biết chính xác metric và log nào cần xuất hiện.

Bài học dựng hai container bằng Docker Compose: một ứng dụng HTTP dùng thư viện chuẩn Python và một Datadog Agent. Ứng dụng gửi metrics qua DogStatsD trong mạng của project, đồng thời ghi log JSON vào volume dùng chung để Agent đọc. Chỉ cổng HTTP của ứng dụng được ánh xạ về loopback của máy lab.

Lab phục vụ mục tiêu thu thập đầu tiên của module: xác nhận dữ liệu, tag và đích nhận trước khi xây dashboard, cảnh báo hay kết nối APM traces ở các bước tiếp theo.

## 1. Kết quả cần đạt và điều kiện chuẩn bị

Sau bài học, bạn cần chứng minh được:

- Ứng dụng phản hồi các route được định nghĩa.
- Agent nhận metrics ứng dụng và đọc log của đúng nguồn.
- Dữ liệu xuất hiện trong organization Datadog đích với `env:lab` và tên dịch vụ nhất quán.
- Có thể tạo một ít dữ liệu lỗi hoặc chậm để luyện điều tra.
- Có thể dừng lab và biết những dữ liệu nào còn lưu lại.

Chuẩn bị:

- Một máy hoặc máy ảo dành cho học tập có Docker và Docker Compose hỗ trợ Linux containers.
- Kết nối mạng để tải image và để Agent gửi dữ liệu tới Datadog.
- Organization, site và API key đã được cấp cho mục đích lab.
- Quyền xem dữ liệu và phạm vi sử dụng sản phẩm cần thiết.
- Một thư mục lab riêng, tách khỏi mã và secret của hệ thống production.

Agent và telemetry lab có thể phát sinh mức sử dụng hoặc chi phí theo organization. Xác nhận phạm vi được phép trước khi chạy. Không tự bắt đầu trial hoặc mở rộng sản phẩm chỉ để vượt qua một màn hình chưa có dữ liệu.

Các tag image trong ví dụ là lựa chọn minh họa cho lab. Khi cần tái hiện chặt chẽ, ghi lại image digest đã kiểm tra và dùng phiên bản được môi trường của bạn phê duyệt.

## 2. Kiến trúc lab và phạm vi cách ly

```mermaid
flowchart LR
    U[Máy người học: 127.0.0.1:18080] --> A[Container ứng dụng]
    A -->|DogStatsD UDP trong mạng project| G[Container Agent]
    A -->|Ghi JSON Lines| V[(Volume logs của lab)]
    V -->|Agent chỉ đọc| G
    G -->|Kết nối ra ngoài| D[Datadog site và organization đích]
```

Mạng riêng của project vẫn cho phép Agent kết nối ra ngoài để gửi dữ liệu. Đây là cách tách tài nguyên lab về mặt triển khai; container vẫn chia sẻ tài nguyên máy Docker theo cơ chế nền tảng. Với yêu cầu cách ly cao hơn, dùng máy ảo lab riêng.

Thiết kế này không cần Docker socket, mount toàn bộ filesystem host hoặc chế độ `privileged`. Dữ liệu ứng dụng chỉ đi qua mạng project và volume được tạo cho bài học.

Lab tập trung vào metrics tùy chỉnh và file logs. Khả năng quan sát toàn bộ host hoặc APM chi tiết cần cấu hình phù hợp ở những bài liên quan.

## 3. Cấu trúc thư mục

Tạo một thư mục riêng với cấu trúc sau:

```text
datadog-learning/
├─ .env
├─ .gitignore
├─ compose.yaml
├─ app.py
└─ agent-conf/
   └─ lab-app.d/
      └─ conf.yaml
```

Những đường dẫn trong bài là đường dẫn tương đối tính từ thư mục lab. Hãy chạy các lệnh Compose tại thư mục đó và giữ cùng tên project trong suốt bài.

Tạo `.gitignore` trước khi điền secret:

```gitignore
.env
.env.*
```

`.gitignore` giúp tránh thêm file vào Git theo cách thông thường; nó không bảo vệ file đã được commit, bản sao, ảnh chụp hay log. Giữ quyền truy cập file phù hợp và không chia sẻ thư mục có secret.

## 4. Khai báo thông tin lab

Tạo `.env` với nội dung mẫu:

```dotenv
DD_API_KEY=<api-key-cua-organization-lab>
DD_SITE=datadoghq.eu
LAB_HOSTNAME=datadog-learning-lab-01
DATADOG_AGENT_IMAGE=datadog/agent:7
PYTHON_IMAGE=python:3.12-slim
```

Thay placeholder API key bằng giá trị được cấp qua cách quản lý secret phù hợp với môi trường học. File `.env` trong ví dụ là dữ liệu nhạy cảm lưu cục bộ, không phải một hệ thống quản lý secret hoàn chỉnh. Nếu môi trường có cơ chế cấp secret riêng, sử dụng cơ chế đó thay cho lưu key thật trong thư mục.

`DD_SITE=datadoghq.eu` chỉ phù hợp với organization thuộc site EU. Ví dụ US1 thường dùng `datadoghq.com`. Với site khác, lấy giá trị tương ứng đã được xác nhận cho organization. Giá trị `DD_SITE` là tên site, không phải URL giao diện.

`LAB_HOSTNAME` nên ổn định trong một lab và phân biệt được giữa các lab cùng organization. Không dùng dữ liệu cá nhân không cần thiết làm định danh.

## 5. Viết ứng dụng HTTP nhỏ

Tạo `app.py`:

```python
import json
import os
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

AGENT_HOST = os.environ.get("DD_AGENT_HOST", "agent")
DOGSTATSD_PORT = int(os.environ.get("DD_DOGSTATSD_PORT", "8125"))
LOG_PATH = os.environ.get("LAB_LOG_PATH", "/var/log/lab/app.jsonl")
SERVICE = "datadog-lab-app"
ENV = "lab"
VERSION = "1.0.0"
LOG_LOCK = threading.Lock()

os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)


def record_request(route, status, duration_ms):
    tags = (
        f"env:{ENV},service:{SERVICE},version:{VERSION},"
        f"project:datadog-learning,route:{route},status:{status}"
    )
    metrics = (
        f"lab.demo.requests:1|c|#{tags}\n"
        f"lab.demo.last_duration_ms:{duration_ms:.2f}|g|#{tags}"
    )
    metric_send_error = False
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
            client.sendto(metrics.encode("utf-8"), (AGENT_HOST, DOGSTATSD_PORT))
    except OSError:
        metric_send_error = True

    event = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "level": "error" if status >= 500 else "info",
        "message": "lab request completed",
        "service": SERVICE,
        "env": ENV,
        "version": VERSION,
        "route": route,
        "status_code": status,
        "duration_ms": round(duration_ms, 2),
        "metric_send_error": metric_send_error,
    }
    line = json.dumps(event, ensure_ascii=False)
    with LOG_LOCK:
        with open(LOG_PATH, "a", encoding="utf-8") as stream:
            stream.write(line + "\n")
    print(line, flush=True)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Dùng log JSON ở record_request thay cho access log mặc định.
        return

    def do_GET(self):
        started = time.perf_counter()
        path = urlsplit(self.path).path
        scenarios = {
            "/health": ("health", 200, 0.0),
            "/work": ("work", 200, 0.03),
            "/slow": ("slow", 200, 0.4),
            "/error": ("error", 500, 0.0),
        }
        route, status, delay = scenarios.get(path, ("not_found", 404, 0.0))
        time.sleep(delay)
        body = json.dumps({"route": route, "status": status}).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        finally:
            elapsed = (time.perf_counter() - started) * 1000
            record_request(route, status, elapsed)


if __name__ == "__main__":
    print("Lab HTTP server listening on port 8080", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Ứng dụng không có dependency Python bên ngoài. Image Python sẽ chạy mã bằng thư viện chuẩn; bạn không cần cài Python lên host để thực hiện lab.

### Những lựa chọn có chủ đích trong mã

- Route được chuyển thành tập giá trị hữu hạn để tránh dùng URL tùy ý làm tag metric.
- Không ghi query string, token, nội dung biểu mẫu hoặc địa chỉ người dùng vào log.
- `lab.demo.requests` là counter gửi qua DogStatsD.
- `lab.demo.last_duration_ms` là gauge của thời lượng lần xử lý được gửi theo tổ hợp tag. Nó không phải phân bố độ trễ và không dùng để suy ra P95.
- `metric_send_error=false` chỉ cho biết thao tác gửi UDP không báo lỗi cục bộ. UDP không có xác nhận rằng Agent đã nhận và chuyển tiếp thành công.
- `/health` xác nhận HTTP server phản hồi; nó không kiểm tra toàn bộ đường telemetry tới Datadog.

Dữ liệu của log và metrics có cùng `env`, `service`, `version` để dễ đối chiếu. Các biến `DD_AGENT_HOST` và `DD_DOGSTATSD_PORT` ở đây được chính mã lab đọc; chúng không tự instrument ứng dụng hay tạo traces.

## 6. Cấu hình nguồn logs cho Agent

Tạo `agent-conf/lab-app.d/conf.yaml`:

```yaml
logs:
  - type: file
    path: /var/log/lab/app.jsonl
    service: datadog-lab-app
    source: python
    tags:
      - env:lab
      - project:datadog-learning
```

Agent sẽ đọc file trong container Agent. Vì vậy, đường dẫn này phải khớp nơi volume được mount vào Agent, không phải đường dẫn `app.py` trên host.

Ứng dụng cũng in log ra stdout để người học kiểm tra cục bộ, nhưng Agent trong lab được cấu hình thu thập từ file dùng chung. Cách này giúp xác định rõ một nguồn thu thập và tránh vô tình gửi cả log của các container khác.

Việc các trường JSON có được xử lý và hiển thị theo cách mong muốn cần được kiểm tra trong pipeline. Có bản ghi log xuất hiện và có trường `duration_ms` truy vấn được là hai kết quả cần xác nhận riêng khi mở rộng bài tập.

## 7. Khai báo Docker Compose

Tạo `compose.yaml`:

```yaml
services:
  app:
    image: '${PYTHON_IMAGE:?Can_cung_cap_PYTHON_IMAGE}'
    command: ["python", "-u", "/app/app.py"]
    environment:
      DD_AGENT_HOST: agent
      DD_DOGSTATSD_PORT: "8125"
      LAB_LOG_PATH: /var/log/lab/app.jsonl
    volumes:
      - ./app.py:/app/app.py:ro
      - lab-logs:/var/log/lab
    ports:
      - "127.0.0.1:18080:8080"
    networks:
      - labnet
    depends_on:
      - agent

  agent:
    image: '${DATADOG_AGENT_IMAGE:?Can_cung_cap_DATADOG_AGENT_IMAGE}'
    environment:
      DD_API_KEY: '${DD_API_KEY:?Can_cung_cap_API_key}'
      DD_SITE: '${DD_SITE:?Can_xac_nhan_site}'
      DD_HOSTNAME: '${LAB_HOSTNAME:?Can_dat_hostname_lab}'
      DD_ENV: lab
      DD_TAGS: "project:datadog-learning purpose:training"
      DD_DOGSTATSD_NON_LOCAL_TRAFFIC: "true"
      DD_LOGS_ENABLED: "true"
      DD_LOGS_CONFIG_CONTAINER_COLLECT_ALL: "false"
      DD_APM_ENABLED: "false"
    volumes:
      - ./agent-conf/lab-app.d:/etc/datadog-agent/conf.d/lab-app.d:ro
      - lab-logs:/var/log/lab:ro
    networks:
      - labnet

volumes:
  lab-logs:

networks:
  labnet:
```

### Vì sao có những cấu hình này?

`DD_DOGSTATSD_NON_LOCAL_TRAFFIC=true` cho phép nhận metrics từ container ứng dụng qua mạng project. Cổng DogStatsD không được publish ra host trong ví dụ.

`DD_LOGS_ENABLED=true` bật pipeline logs; file cấu hình ở bước trước mới xác định nguồn cần đọc. Không dùng việc bật pipeline làm bằng chứng rằng mọi file log đã được thu thập.

Volume logs được ứng dụng ghi và Agent đọc. Container Agent không nhận Docker socket hoặc toàn bộ thư mục của host.

`depends_on` thiết lập quan hệ khởi động cơ bản; nó không tự bảo đảm Agent đã sẵn sàng nhận telemetry. Hãy kiểm tra trạng thái trước khi tạo tập dữ liệu dùng làm bằng chứng.

API key chỉ được truyền cho Agent. Ứng dụng lab gửi tới Agent trong mạng project và không cần giữ key organization.

## 8. Kiểm tra cấu hình và khởi động

Tại thư mục lab, chạy:

```powershell
docker compose -p datadog-learning config --quiet
docker compose -p datadog-learning up -d
docker compose -p datadog-learning ps
```

Lệnh kiểm tra dùng `--quiet` để tránh in toàn bộ cấu hình đã nội suy. Một bản cấu hình Compose được render đầy đủ có thể chứa API key; không chia sẻ output đó.

Nếu có lỗi biến thiếu, kiểm tra nguồn cung cấp biến. Docker Compose đọc và nội suy cấu hình trước khi tạo container. Đây là bước khác với cách Agent đọc môi trường bên trong container.

Nếu có lỗi tải image, cổng đang được dùng hoặc mount file, xử lý lỗi đó trước khi đi tiếp. Container ở trạng thái khởi động lại liên tục chưa được coi là lab sẵn sàng.

Kiểm tra log ứng dụng:

```powershell
docker compose -p datadog-learning logs --tail=30 app
```

Kiểm tra trạng thái Agent:

```powershell
docker compose -p datadog-learning exec agent agent status
```

Tên section thay đổi theo phiên bản. Tập trung kiểm tra Agent có chạy, DogStatsD có đầu vào phù hợp, pipeline logs có nhận nguồn và có lỗi chuyển tiếp nào đang tiếp diễn không.

Một số tính năng Agent không dùng trong lab có thể không có dữ liệu hoặc không được cấu hình. Hãy phân biệt thông báo ngoài phạm vi với lỗi ảnh hưởng trực tiếp tới metrics và log đang cần thu thập.

## 9. Tạo một tập request nhỏ

Ví dụ trong PowerShell:

```powershell
Invoke-RestMethod 'http://127.0.0.1:18080/health'

1..5 | ForEach-Object {
    Invoke-RestMethod 'http://127.0.0.1:18080/work'
}

1..3 | ForEach-Object {
    Invoke-RestMethod 'http://127.0.0.1:18080/slow'
}

curl.exe -i 'http://127.0.0.1:18080/error'
```

Trên môi trường khác, có thể gọi cùng URL bằng HTTP client phù hợp. `curl.exe` trong ví dụ Windows giúp thấy trực tiếp mã HTTP 500 mà không cần coi exception của một HTTP client khác là lỗi ngoài dự kiến.

Kết quả mong đợi:

| Route | Phản hồi | Mục đích |
| --- | --- | --- |
| `/health` | HTTP 200 | Kiểm tra ứng dụng có phản hồi |
| `/work` | HTTP 200, chờ ngắn | Tạo request bình thường |
| `/slow` | HTTP 200, chờ dài hơn | Tạo khác biệt độ trễ dễ nhận biết |
| `/error` | HTTP 500 | Tạo lỗi chủ động có kiểm soát |

Các thời gian chờ trong mã chỉ là dữ liệu mô phỏng. Độ trễ đo thực tế có thể lớn hơn do lập lịch, container và máy lab.

Không tạo vòng lặp vô hạn hoặc tải lớn. Một số ít request đủ để xác nhận đường dữ liệu ban đầu và hạn chế mức sử dụng không cần thiết.

## 10. Xác nhận dữ liệu ở cả ba chặng

### Chặng 1: ứng dụng đã tạo dữ liệu

Đọc log ứng dụng:

```powershell
docker compose -p datadog-learning logs --tail=50 app
```

Tìm các bản ghi có route `work`, `slow`, `error`, trạng thái tương ứng và thời gian phù hợp. Nếu `metric_send_error=true`, kiểm tra tên `agent`, mạng project và cấu hình đầu vào DogStatsD.

Nếu không có lỗi gửi UDP, vẫn cần đi tiếp vì không có xác nhận nhận ở cấp ứng dụng.

### Chặng 2: Agent thu thập và chuyển tiếp

Xem trạng thái sau khi tạo request:

```powershell
docker compose -p datadog-learning exec agent agent status
```

Kiểm tra dấu hiệu nhận metrics, nguồn file logs và lỗi chuyển tiếp. Nếu cần xem log Agent, chỉ lấy phạm vi liên quan và che thông tin nhạy cảm trước khi chia sẻ:

```powershell
docker compose -p datadog-learning logs --tail=100 agent
```

File `app.jsonl` có thể chỉ xuất hiện sau request đầu tiên. Một nguồn đang chờ file trước thời điểm đó cần được diễn giải khác với một file đã có nhưng Agent không đọc được.

### Chặng 3: dữ liệu xuất hiện trong organization đích

Mở đúng organization và site. Trong công cụ xem metrics, tìm:

```text
lab.demo.requests
lab.demo.last_duration_ms
```

Lọc theo ngữ cảnh:

```text
env:lab
service:datadog-lab-app
project:datadog-learning
```

Metrics qua DogStatsD được xử lý theo chu kỳ và cách tổng hợp; không kỳ vọng từng gói UDP xuất hiện ngay như một sự kiện riêng. Khi đọc counter, cần hiểu giao diện đang biểu diễn số lượng hay tốc độ theo thời gian.

Trong công cụ tìm logs, bắt đầu với:

```text
service:datadog-lab-app env:lab
```

Chọn khoảng thời gian bao phủ lúc chạy request và kiểm tra các bản ghi tương ứng. Dùng `status_code` và `duration_ms` theo khả năng parse dữ liệu thực tế để phân biệt request lỗi và chậm.

Dữ liệu gauge thời lượng trong bài chỉ dùng để nhìn giá trị được gửi gần nhất theo tổ hợp tag. Muốn phân tích phân bố hoặc phân vị độ trễ toàn bộ request, cần chọn loại dữ liệu và cách thu thập phù hợp ở bài về metrics hoặc APM.

## 11. Tiêu chí hoàn thành lab

| Hạng mục | Bằng chứng cần ghi nhận |
| --- | --- |
| Ứng dụng | Các route phản hồi đúng tình huống đã thiết kế |
| Metrics | Tìm được hai metric đúng tên với tag lab trong khoảng thời gian đã chạy |
| Logs | Tìm được bản ghi bình thường, chậm và lỗi của đúng dịch vụ |
| Đích nhận | Organization và site đúng với thiết kế |
| Cấu hình | API key chỉ cấp cho Agent; không xuất hiện trong mã ứng dụng hoặc tài liệu |
| Khả năng giải thích | Chỉ ra được nguồn, đường gửi và giới hạn của dữ liệu |

Không đánh dấu hoàn thành chỉ vì `docker compose ps` cho thấy container đang chạy. Kết quả cần được kiểm chứng đầu cuối.

Ghi mốc thời gian, hostname lab và phiên bản image đã dùng. Không đưa key hoặc toàn bộ cấu hình đã nội suy vào ghi chú.

## 12. Khoanh vùng lỗi thường gặp

| Hiện tượng | Kiểm tra trước tiên |
| --- | --- |
| Không mở được HTTP | Container ứng dụng, lỗi mã hoặc mount, cổng 18080 và địa chỉ loopback |
| Ứng dụng có log nhưng không có metrics | Tên service `agent`, mạng project, DogStatsD nhận lưu lượng không cục bộ và trạng thái gửi |
| Có metrics nhưng không có logs | Đường dẫn file trong hai container, volume, cấu hình nguồn và pipeline logs |
| Agent báo lỗi xác thực | Key đúng loại, đúng organization và đúng site; biến thực sự được truyền |
| Dữ liệu không ở nơi đang xem | Organization, site, secret tham chiếu và bộ lọc |
| Đã sửa `.env` nhưng hành vi chưa đổi | Workload đã nhận cấu hình mới chưa; container cũ có cần được tạo lại không |
| Logs xuất hiện nhiều lần | Có đang bật thêm một nguồn thu thập khác ngoài nguồn file không? |
| Có metrics nhưng không có traces | Lab đang xác nhận metrics và logs; APM cần instrumentation và cấu hình tương ứng |

Không dùng cách in toàn bộ môi trường container để debug vì Agent có API key. Không thử key trên nhiều site tùy ý; xác nhận đích trước khi sửa.

Nếu file hoặc volume không đọc được trên một nền tảng có chính sách truy cập riêng, kiểm tra quyền và cơ chế mount của chính môi trường đó. Không bật đặc quyền rộng để che một lỗi chưa được xác định.

## 13. Dừng và dọn tài nguyên lab

Để dừng và xóa các container cùng mạng project theo cấu hình:

```powershell
docker compose -p datadog-learning down
```

Named volume logs vẫn có thể được giữ lại để dùng tiếp. Nếu muốn xóa cả dữ liệu log cục bộ của lab, trước tiên xác nhận đang ở đúng thư mục và đúng project, rồi mới dùng:

```powershell
docker compose -p datadog-learning down --volumes
```

Lệnh có `--volumes` xóa volume thuộc phạm vi xử lý của project. Không áp dụng cho một project có dữ liệu cần giữ hoặc dùng các lệnh dọn toàn bộ Docker của máy chỉ để kết thúc bài này.

Dữ liệu đã gửi lên Datadog không biến mất cùng container. Nó tiếp tục chịu chính sách lưu giữ và quản trị của organization. Khi không dùng key lab nữa, xử lý việc thu hồi hoặc lưu giữ theo quy trình quản lý secret.

Nếu khởi động lại với volume cũ, file log cũ có thể vẫn tồn tại. Khi đọc kết quả, luôn dùng mốc thời gian và hiểu trạng thái đọc file; không giả định mỗi lần `up` đều là một tập dữ liệu hoàn toàn mới.

## 14. Bài tập mở rộng có giới hạn

Sau khi lab đạt tiêu chí hoàn thành:

1. Tạo thêm ba request `/slow` và một request `/error`.
2. Ghi lại khoảng thời gian thực hiện.
3. So sánh log của hai loại request và tìm các tag giúp liên hệ metrics với logs.
4. Giải thích vì sao gauge thời lượng không đủ để tính P95 của toàn bộ request.
5. Dừng ứng dụng nhưng giữ Agent trong một khoảng kiểm tra ngắn theo phạm vi lab; quan sát khác biệt giữa “Agent còn chạy” và “ứng dụng còn phục vụ”.
6. Kết thúc bằng lệnh dừng project và ghi lại tài nguyên còn giữ.

Không mở rộng sang dữ liệu người dùng thật hoặc tải production trong bài tập. Mục tiêu là hiểu đường đi và giới hạn của tín hiệu trong một môi trường có thể kiểm soát.

## 15. Tự kiểm tra

1. Vì sao cổng HTTP được bind vào `127.0.0.1` và DogStatsD không được publish ra host?
2. Vì sao ứng dụng không cần API key khi gửi metrics tới Agent trong mô hình này?
3. `depends_on` có đảm bảo Agent sẵn sàng nhận dữ liệu không?
4. Vì sao gửi UDP không báo lỗi chưa đủ để xác nhận metric đã tới Datadog?
5. Hai container cần nhìn thấy cùng file log bằng cơ chế nào?
6. Vì sao phải kiểm tra đúng site và organization trước khi đổi cấu hình pipeline?
7. Những dữ liệu nào còn lại sau `down`, sau `down --volumes` và tại Datadog?
8. Cần bổ sung gì để chuyển từ lab metrics và logs sang quan sát đường đi request bằng APM?

Hãy trả lời bằng ba chặng: ứng dụng tạo dữ liệu, Agent nhận và chuyển tiếp, Datadog hiển thị dữ liệu đúng phạm vi. Đây cũng là cách kiểm tra những integration phức tạp hơn trong các bài sau.
