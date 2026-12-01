# Các trạng thái starting, healthy, unhealthy và cách đọc kết quả

Một container báo `Up 5 minutes` trong `docker ps` chưa chắc ứng dụng bên trong đã có thể phục vụ request. Tiến trình chính có thể vẫn sống nhưng HTTP server không trả lời, database chưa hoàn tất khởi tạo, hoặc ứng dụng bị kẹt khi xử lý công việc. Ngược lại, một container vừa được tạo có thể chưa sẵn sàng trong vài giây đầu mà không phải bị lỗi.

Docker **HEALTHCHECK** tạo thêm một kênh đánh giá tình trạng container ngoài trạng thái vòng đời thông thường. Nếu có healthcheck, Docker theo dõi các giá trị `starting`, `healthy` và `unhealthy`. Người vận hành cần **đọc đúng cả trạng thái, số lần lỗi liên tiếp và kết quả từng phép thử**, đồng thời hiểu healthcheck không tự thay thế cơ chế restart, giám sát hay readiness ở tầng điều phối.

Bài thuộc chương **Sức khỏe và khởi động** của module Docker, liên hệ với Dockerfile, Docker Engine, Docker Compose, mạng container, tài nguyên và xử lý sự cố trong vận hành. Mục tiêu là thiết kế phép kiểm tra đúng chức năng cần quan sát, giải thích các trạng thái và chẩn đoán khi kết quả không như mong đợi.

> **Môi trường thực hành:** Docker Engine hoặc Docker Desktop dùng Linux container, có Docker CLI và quyền build image. Ví dụ dùng `python:3.13-alpine` cùng thư viện chuẩn Python, nên **không cần cài thêm curl trong image**. Các tên `health-lab-*` chỉ dành cho bài tập. Đừng làm thay đổi healthcheck của dịch vụ production để thử nghiệm.

## 1. Hai nhóm trạng thái khác nhau: vòng đời và sức khỏe

Docker theo dõi **vòng đời container** (như `created`, `running`, `paused`, `restarting`, `exited`) và, khi có healthcheck, một **trạng thái sức khỏe độc lập**.

| Quan sát | Trả lời câu hỏi gì? | Ví dụ |
| --- | --- | --- |
| `.State.Status` | Container đang ở trạng thái vòng đời nào? | `running`, `exited` |
| `.State.Running` | Tiến trình chính container có còn chạy không? | `true`, `false` |
| `.State.Health.Status` | Phép kiểm tra sức khỏe gần đây đánh giá thế nào? | `starting`, `healthy`, `unhealthy` |
| `.State.Health.FailingStreak` | Có bao nhiêu lần healthcheck thất bại liên tiếp được tính? | `0`, `1`, `2` |
| `.State.Health.Log` | Những lần chạy probe gần đây trả mã gì và in gì? | `ExitCode`, `Output`, `Start`, `End` |

Các tình huống hợp lệ:

- Container `running` và health `starting`: tiến trình chính đã chạy nhưng chưa được healthcheck xác nhận đạt.
- Container `running` và health `healthy`: lần probe thành công gần nhất đưa health state về healthy.
- Container `running` và health `unhealthy`: tiến trình chính vẫn có thể chạy dù các probe thất bại đủ ngưỡng.
- Container `running` **không có healthcheck**: không có kết luận healthy/unhealthy; trong `docker ps` có thể chỉ thấy `Up ...` mà không có hậu tố `(healthy)`.
- Container `exited`: tiến trình chính đã dừng; không nên đánh giá availability hiện tại chỉ từ một kết quả healthcheck cũ.

**Không đồng nhất “running” với “ready”.** Healthcheck cũng chỉ đo những gì probe thật sự kiểm tra, không phải một chứng nhận mọi chức năng nghiệp vụ đều hoạt động.

## 2. Ý nghĩa của starting, healthy và unhealthy

| Health status | Ý nghĩa vận hành | Điều KHÔNG nên suy luận |
| --- | --- | --- |
| `starting` | Container có cấu hình healthcheck, đang ở giai đoạn chưa được xác nhận healthy, thường trong lúc vừa khởi động | “Process chưa chạy”, hoặc “Docker chắc chắn sẽ đợi đủ start-period mới chạy probe” |
| `healthy` | Có một lần probe thành công; healthcheck trả exit code 0 | Mọi dependency bên ngoài và luồng nghiệp vụ đều hoàn hảo |
| `unhealthy` | Đã đủ số lần probe thất bại liên tiếp theo ngưỡng `retries` | Container chắc chắn đã dừng hoặc Docker tự restart nó |
| Không có healthcheck / `none` | Image/container không thiết lập kiểm tra sức khỏe có hiệu lực | “Khỏe mạnh” hoặc “Hỏng” — đơn giản là **không được kiểm tra** |

Khi có HEALTHCHECK, trạng thái bắt đầu từ `starting`. Một lần kiểm tra **thành công** sẽ chuyển sang `healthy` dù trước đó ở `starting` hay `unhealthy`. Từ `healthy`, một lần lỗi đơn lẻ thường chưa đủ để chuyển `unhealthy` nếu cấu hình `--retries` lớn hơn 1.

```mermaid
stateDiagram-v2
    [*] --> starting: Container được tạo/chạy với HEALTHCHECK
    starting --> healthy: Probe exit 0
    starting --> unhealthy: Đủ số lần lỗi được tính
    healthy --> unhealthy: Đủ số lần lỗi liên tiếp
    unhealthy --> healthy: Một probe exit 0
    healthy --> healthy: Probe tiếp tục thành công
    unhealthy --> unhealthy: Probe vẫn lỗi
    starting --> starting: Probe lỗi trong grace period
```

Sơ đồ thể hiện health state khi container còn chạy; việc container dừng, bị xóa hoặc khởi động lại thuộc **vòng đời container**, không phải một trạng thái health thứ tư.

### 2.1. Khi không có HEALTHCHECK

Nếu image không có HEALTHCHECK và không được cấu hình healthcheck khi chạy:

```bash
docker run -d --name health-lab-no-check busybox:1.36 sleep 3600
docker ps --filter name=health-lab-no-check
docker inspect --format '{{json .State.Health}}' health-lab-no-check
docker rm -f health-lab-no-check
```

Trường `.State.Health` có thể là `null`/không hiện diện khi không có healthcheck; không nên viết truy vấn cố đọc `.State.Health.Status` mà mặc định nó luôn tồn tại. API mô tả enum có giá trị `none`, nhưng khi dùng Docker CLI cần kiểm tra dữ liệu thực tế của phiên bản Engine.

## 3. HEALTHCHECK hoạt động ra sao?

Docker Engine định kỳ thực thi một **probe command bên trong container**, quan sát mã thoát và lưu lịch sử kết quả gần đây. Probe có thể gọi HTTP endpoint trên loopback, kiểm tra một socket nội bộ hoặc thực thi lệnh tự kiểm tra của ứng dụng.

```mermaid
sequenceDiagram
    participant D as Docker Engine
    participant C as Container / Process chính
    participant P as Tiến trình HEALTHCHECK
    D->>C: start container
    D->>D: Health = starting
    loop Đến kỳ chạy probe
      D->>P: Exec probe trong container
      P->>C: Gọi endpoint hoặc kiểm tra nội bộ
      C-->>P: Kết quả kiểm tra
      P-->>D: ExitCode + stdout/stderr
      D->>D: Cập nhật Health.Status và FailingStreak
    end
```

**Probe không phải tiến trình chính:** Khi lệnh probe kết thúc với mã lỗi, nó **không khiến PID 1 tự thoát**. Nếu PID 1 vẫn chạy, container có thể vẫn `running` dù `unhealthy`. Ngược lại, healthcheck không thay thế cấu hình signal handling/graceful shutdown của tiến trình chính.

### 3.1. Mã thoát probe

| Exit code | Diễn giải theo Dockerfile reference | Kết quả thường thấy |
| --- | --- | --- |
| `0` | Healthcheck thành công | Health trở thành `healthy`, reset số lần lỗi liên tiếp |
| `1` | Healthcheck thất bại | Tăng chuỗi lỗi được tính; có thể chuyển `unhealthy` |
| `2` | **Reserved** | Không sử dụng trong healthcheck tự viết |
| Mã khác 0 khác | Probe thực thi lỗi/điều kiện thất bại theo cơ chế runtime | Đọc `ExitCode` và `Output`; đừng tự quy hết thành app hỏng |

**Thực hành tốt:** Viết probe trả `0` khi điều kiện đạt và `1` khi không đạt. Bắt lỗi HTTP/connection và đặt timeout. Tránh probe trả 0 chỉ vì lệnh `echo OK` chạy được, bởi phép kiểm tra đó gần như không đánh giá ứng dụng.

### 3.2. Dockerfile: shell form và exec form

```dockerfile
# Ví dụ shell form; cần /bin/sh và curl trong final image.
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD curl --fail --silent http://127.0.0.1:8080/health || exit 1
```

```dockerfile
# Ví dụ exec form; lệnh healthcheck thật phải có trong image.
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD ["my-app", "health"]
```

Shell form dùng shell mặc định bên trong container; exec form chạy trực tiếp chương trình chỉ định. Với image `scratch` hay distroless thường không có `/bin/sh`, `curl` hoặc Python: không thể copy nguyên probe phụ thuộc shell từ một builder stage rồi mong runtime tối giản chạy được. Khi đó nên cung cấp **health subcommand trong chính binary** hoặc một probe executable có chủ đích.

### 3.3. HEALTHCHECK được lưu vào image thế nào?

Dockerfile `HEALTHCHECK` khai báo **metadata để Docker kiểm tra khi container được chạy**, không chạy probe khi `docker build`. Một Dockerfile có hiệu lực **một HEALTHCHECK**; nếu khai báo nhiều lần, instruction sau cùng có hiệu lực. `HEALTHCHECK NONE` dùng để vô hiệu healthcheck kế thừa từ base image.

```dockerfile
FROM example-with-healthcheck:tag
# Chỉ làm khi có chủ đích bỏ healthcheck do base image cung cấp.
HEALTHCHECK NONE
```

Đây là mẫu cú pháp, không phải image đã xác minh tồn tại. Trong triển khai thực tế, bỏ healthcheck sẽ làm mất tín hiệu quan sát; không dùng `NONE` chỉ để “xóa cảnh báo unhealthy” khi lỗi gốc chưa được xử lý.

## 4. Thông số thời gian và ngưỡng lỗi

| Tùy chọn HEALTHCHECK | Mặc định trong Dockerfile reference | Tác dụng |
| --- | --- | --- |
| `--interval` | `30s` | Khoảng nghỉ giữa các đợt probe thông thường |
| `--timeout` | `30s` | Một probe chạy quá lâu được tính thất bại |
| `--retries` | `3` | Số **lần lỗi liên tiếp được tính** để đánh dấu `unhealthy` |
| `--start-period` | `0s` | Khoảng grace period khi container bắt đầu, lỗi probe chưa tính vào ngưỡng (trừ khi đã có thành công) |
| `--start-interval` | `5s` | Khoảng probe trong start-period; yêu cầu Docker Engine 25.0+ |

Theo Dockerfile reference hiện hành, probe đầu tiên chạy sau một khoảng `interval` kể từ lúc container start; trong `start-period`, nhịp chạy dùng `start-interval` nếu tính năng được hỗ trợ. Các lần sau được lên lịch sau khi probe trước hoàn thành; `timeout` giới hạn một lần chạy. Đừng lấy `interval × retries` làm **thời điểm tuyệt đối chính xác** đánh dấu unhealthy: còn thời gian khởi tạo, thời điểm probe, timeout, start-period và lập lịch runtime.

### 4.1. start-period không có nghĩa Docker không kiểm tra

`start-period` là **khoảng không tính các lỗi ban đầu vào ngưỡng** để ứng dụng có thời gian bootstrap. Probe **vẫn được thực thi** trong giai đoạn này. Khi một probe thành công trong start-period, Docker coi container đã bắt đầu thành công và **các lỗi liên tiếp về sau được tính**, kể cả nếu thời gian còn lại của start-period chưa kết thúc.

Ví dụ `--start-period=20s --retries=3`:

| Mốc logic | Probe | Health state / ngưỡng |
| --- | --- | --- |
| Vừa start | Chưa có kết quả | `starting` |
| Trong grace period, chưa từng thành công | Fail | Thường vẫn `starting`; lỗi chưa bị tính |
| Một lần pass | Exit 0 | `healthy`, lỗi liên tiếp về 0 |
| Hai lần fail sau lần pass | Exit 1, exit 1 | Còn `healthy` với `retries=3` |
| Lần fail thứ ba liên tiếp | Exit 1 | Chuyển `unhealthy` |
| Lần pass tiếp theo | Exit 0 | Chuyển lại `healthy` |

Không dùng healthcheck quá nặng hoặc interval quá ngắn. Một probe phải nhanh, có giới hạn thời gian, và không tạo ra tải DB/HTTP đáng kể khi hàng trăm container cùng chạy.

### 4.2. Phân biệt start-period và start-interval

`--start-period` xác định **thời gian grace**, còn `--start-interval` xác định **tần suất probe trong thời gian đó**. Các bản Docker Engine cũ có thể chưa hỗ trợ `start-interval`; kiểm tra version trước khi đưa vào Dockerfile/Compose dùng chung cho nhiều môi trường.

## 5. Thực hành hoàn chỉnh: quan sát ba trạng thái với Python

Bài lab tạo một HTTP service đơn giản: endpoint `/health` trả HTTP **503** khi chưa có file `/tmp/health-lab-ready` và HTTP **200** khi file tồn tại. Dùng `docker exec` tạo/xóa file đó để **chủ động làm probe thành công hoặc thất bại**, không cần dừng tiến trình chính.

### 5.1. Tạo ứng dụng trong thư mục bài lab

Trong một thư mục mới trên máy có Docker CLI, tạo file `server.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

READY_FILE = Path("/tmp/health-lab-ready")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/health":
            self.send_error(404)
            return

        is_ready = READY_FILE.exists()
        body = b"ready\n" if is_ready else b"not-ready\n"

        self.send_response(200 if is_ready else 503)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print("HTTP server listening on :8080", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

**Chú ý:** File `/tmp/health-lab-ready` chỉ là công tắc mô phỏng **mức sẵn sàng** để học trạng thái. Ứng dụng production cần kiểm tra điều kiện thực sự phục vụ workload, không lấy sự tồn tại của file rỗng này làm “chứng nhận khỏe mạnh”.

### 5.2. Dockerfile tự chứa probe không cần curl

Tạo `Dockerfile` cùng thư mục:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-alpine
WORKDIR /app
COPY server.py /app/server.py

EXPOSE 8080/tcp

HEALTHCHECK --interval=5s --timeout=2s --start-period=10s --retries=2 \
  CMD python -c "import http.client,sys; c=http.client.HTTPConnection('127.0.0.1',8080,timeout=1); c.request('GET','/health'); sys.exit(0 if c.getresponse().status==200 else 1)"

CMD ["python", "-u", "/app/server.py"]
```

Ở đây probe dùng `http.client` trong **Python standard library** có sẵn trong image cuối. Nó gọi HTTP ở `127.0.0.1:8080` **bên trong chính container**, không cần publish cổng ra host. HTTP 200 trả `exit 0`, 503 trả `exit 1`; kết nối thất bại sẽ làm lệnh Python thoát khác 0. `timeout=1` ở HTTP client ngăn yêu cầu treo lâu; `HEALTHCHECK --timeout=2s` là giới hạn từ Docker.

`--start-period=10s` cho phép các lần thất bại đầu chưa bị tính vào `retries` khi app khởi động. Mỗi môi trường có thời điểm probe khác nhau; **không kỳ vọng kết quả chuyển trạng thái ở đúng giây thứ 10**.

### 5.3. Build và chạy

```bash
docker build -t health-lab:1 .

docker run -d --name health-lab-app \
  -p 127.0.0.1:18086:8080 \
  health-lab:1

docker ps --filter name=health-lab-app
docker inspect --format 'lifecycle={{.State.Status}} health={{.State.Health.Status}}' health-lab-app
```

Ngay sau khi tạo container, health status thường là `starting` (nếu bạn quan sát trước khi probe đánh dấu trạng thái khác). Nếu máy xử lý nhanh/chậm hoặc bạn chạy các lệnh ở thời điểm khác nhau, có thể đã thấy `unhealthy` khi xem; đây không phải lỗi bài lab.

Lệnh `-p 127.0.0.1:18086:8080` chỉ mở cho các kiểm tra HTTP **trên loopback host**. Probe HEALTHCHECK vẫn gọi loopback bên trong container. Nếu host port 18086 đã có ứng dụng khác dùng, chọn cổng host trống khác.

### 5.4. Giữ service chưa sẵn sàng để thấy unhealthy

Ban đầu file `/tmp/health-lab-ready` không tồn tại, endpoint trả 503. Kiểm tra bằng:

```bash
# curl -i vẫn in HTTP 503, không dùng --fail ở bước cố ý kiểm tra lỗi.
curl -i http://127.0.0.1:18086/health

docker ps --filter name=health-lab-app
docker inspect --format \
  'status={{.State.Health.Status}} failing={{.State.Health.FailingStreak}}' \
  health-lab-app
```

Sau khi qua grace period và có đủ **2 lần probe thất bại liên tiếp được tính**, trạng thái sẽ là `unhealthy`. Tiến trình HTTP server vẫn có thể `running`, và endpoint vẫn trả 503. Không cần tạo áp lực bộ nhớ, kill process hoặc thay đổi cấu hình Docker để quan sát lỗi.

### 5.5. Chuyển từ unhealthy sang healthy

Trong container demo (có `touch`):

```bash
docker exec health-lab-app touch /tmp/health-lab-ready

# Endpoint lập tức có thể trả HTTP 200; Docker cập nhật health ở probe kế tiếp.
curl -i http://127.0.0.1:18086/health
docker inspect --format \
  'status={{.State.Health.Status}} failing={{.State.Health.FailingStreak}}' \
  health-lab-app
```

Sau khi probe kế tiếp thành công, Docker chuyển `unhealthy → healthy` và chuỗi thất bại về 0. **Lưu ý sự khác biệt thời điểm:** HTTP endpoint có thể trả 200 **trước khi** Docker cập nhật Health.Status, vì Docker không liên tục gọi probe theo mỗi request của người dùng.

### 5.6. Chuyển từ healthy sang unhealthy lần nữa

```bash
docker exec health-lab-app rm /tmp/health-lab-ready
curl -i http://127.0.0.1:18086/health

# Quan sát qua vài chu kỳ probe.
docker inspect --format \
  'status={{.State.Health.Status}} failing={{.State.Health.FailingStreak}}' \
  health-lab-app
docker ps --filter health=unhealthy
```

Lần probe lỗi đầu tiên sau `healthy` thường chỉ tăng `FailingStreak` lên 1; khi có đủ 2 lần lỗi liên tiếp, status đổi sang `unhealthy`. Một lần probe thành công bất kỳ sau đó có thể làm nó trở lại `healthy`.

**Thử thêm:** Tạo lại file ready rồi xác nhận health state hồi phục mà không cần `docker restart`. Điều này cho thấy Docker đánh giá **khả năng đáp ứng của probe**, không tự coi một trạng thái `unhealthy` là không thể phục hồi.

## 6. Cách đọc docker ps và docker inspect

### 6.1. docker ps là thông tin tóm tắt

```bash
docker ps --filter name=health-lab-app
docker ps --filter health=starting
docker ps --filter health=healthy
docker ps --filter health=unhealthy

docker ps --format 'table {{.Names}}\t{{.Status}}'
```

Với container có HEALTHCHECK, cột `STATUS` có thể biểu diễn:

```text
Up 20 seconds (health: starting)
Up 2 minutes (healthy)
Up 3 minutes (unhealthy)
```

Đây là **minh họa**, không phải kết quả đã chạy từ máy của bạn. Phần `Up ...` là thông tin vòng đời; phần trong ngoặc là health. Bộ lọc `health=...` giúp tìm container đang ở tình trạng cần điều tra; đừng coi “không thấy trong danh sách” là đã xác nhận container healthy nếu container đang dừng hoặc không có healthcheck.

### 6.2. docker inspect là nguồn chi tiết

```bash
# Lọc chỉ tình trạng sức khỏe.
docker inspect --format '{{.State.Health.Status}}' health-lab-app

# Xem chuỗi lỗi.
docker inspect --format '{{.State.Health.FailingStreak}}' health-lab-app

# Xem toàn bộ object Health dưới dạng JSON.
docker inspect --format '{{json .State.Health}}' health-lab-app

# Xem cấu hình probe được áp dụng cho container.
docker inspect --format '{{json .Config.Healthcheck}}' health-lab-app
```

Ví dụ **cấu trúc** kết quả `.State.Health`:

```json
{
  "Status": "unhealthy",
  "FailingStreak": 2,
  "Log": [
    {
      "Start": "2026-11-30T11:00:00Z",
      "End": "2026-11-30T11:00:00.100000000Z",
      "ExitCode": 1,
      "Output": "example probe output"
    }
  ]
}
```

Đây là JSON minh họa trường, **không phải log đo được**, không phải mốc thời gian của máy người học. Hãy đọc các thuộc tính theo ý nghĩa:

| Trường | Cách hiểu | Cần kiểm tra thêm |
| --- | --- | --- |
| `Status` | Kết luận sức khỏe hiện tại của Docker | Đối chiếu trạng thái tiến trình và endpoint |
| `FailingStreak` | Số lần probe lỗi liên tiếp **được tính** | So sánh với `retries` và start-period |
| `Log[].Start` | Thời điểm probe bắt đầu | Probe có chạy đều không? |
| `Log[].End` | Thời điểm probe kết thúc | Có timeout hoặc độ trễ bất thường không? |
| `Log[].ExitCode` | Mã thoát của probe | 0 hay 1? Có lỗi executable không tồn tại? |
| `Log[].Output` | stdout/stderr mà probe ghi và Docker giữ lại | Có thông báo lỗi socket, HTTP, permission? |

Engine chỉ lưu **một số kết quả gần đây**, không phải lịch sử vô hạn. Output cũng bị giới hạn (Dockerfile reference hiện ghi tối đa **4096 byte đầu**). Tránh in credentials, token hoặc dữ liệu nhạy cảm trong stdout/stderr của probe vì chúng có thể xuất hiện trong `docker inspect` và hệ thống thu thập telemetry.

### 6.3. Xem các lần probe gần đây

```bash
docker inspect --format '{{json .State.Health.Log}}' health-lab-app

# Go template giản lược, in End / ExitCode / Output.
docker inspect --format \
  '{{range .State.Health.Log}}{{println .End .ExitCode .Output}}{{end}}' \
  health-lab-app
```

Nếu `Output` rỗng, điều đó không có nghĩa phép thử chắc chắn không chạy; probe có thể chỉ trả exit code mà không in gì. Để điều tra, so sánh `ExitCode`, thời điểm `Start`/`End`, ứng dụng có trả request không và logs liên quan.

### 6.4. docker logs khác healthcheck log

`docker logs` chủ yếu đọc stdout/stderr **của container application** do logging driver lưu. Trong ví dụ, Python HTTP server có thể ghi dòng truy cập `GET /health`. Nhưng kết quả probe như `ExitCode` và `FailingStreak` thuộc `docker inspect .State.Health`, không nhất thiết có trong `docker logs`.

```bash
docker logs --tail 30 health-lab-app
docker inspect --format '{{json .State.Health}}' health-lab-app
```

Nên dùng **cả hai** khi chẩn đoán: ứng dụng đã nhận request chưa, trả gì, và Docker đã diễn giải probe thành trạng thái nào.

## 7. Theo dõi sự kiện health_status

Docker Engine phát sự kiện `health_status` khi trạng thái sức khỏe thay đổi, ví dụ từ `starting` sang `unhealthy` hoặc từ `unhealthy` sang `healthy`.

Mở **terminal thứ hai** khi container bài lab đang chạy:

```bash
docker events \
  --filter type=container \
  --filter container=health-lab-app \
  --filter event=health_status
```

Ở terminal đầu, dùng `docker exec health-lab-app touch /tmp/health-lab-ready` hoặc `rm` để thay điều kiện probe. Sau các chu kỳ healthcheck, terminal sự kiện có thể hiển thị thay đổi tương ứng. Dừng lệnh theo dõi bằng Ctrl+C sau khi hoàn tất.

**Sự kiện không phải log vĩnh viễn:** `docker events` là luồng sự kiện theo thời gian và bộ nhớ sự kiện có giới hạn. Để theo dõi SLA/historical uptime, hệ thống cần lưu số liệu và cảnh báo trong công cụ quan sát chuyên dụng.

## 8. Vì sao unhealthy không tự restart container?

Đây là một nhầm lẫn gây hậu quả vận hành:

**Docker standalone không tự khởi động lại container chỉ vì healthcheck chuyển sang `unhealthy`.** Restart policies như `--restart=on-failure`, `always` hoặc `unless-stopped` được thiết kế xoay quanh **vòng đời/việc tiến trình chính thoát**, không phải để xử lý một event unhealthy như lệnh restart tức thời.

Ví dụ:

```bash
docker run -d --name health-lab-restart \
  --restart unless-stopped \
  health-lab:1

docker inspect --format \
  'status={{.State.Status}} health={{.State.Health.Status}} policy={{.HostConfig.RestartPolicy.Name}}' \
  health-lab-restart
```

Container HTTP server trong ví dụ vẫn chạy khi endpoint trả 503. Sau khi probe báo `unhealthy`, `RestartPolicy.Name=unless-stopped` **không** tự làm container restart vì tiến trình chính chưa thoát.

Nếu dùng hệ điều phối (ví dụ Swarm, Kubernetes) thì chính sách thay thế, readiness/liveness hoặc cơ chế tự phục hồi **có quy tắc riêng**. Đừng mang ngữ nghĩa HEALTHCHECK của Docker sang Kubernetes liveness/readiness một cách máy móc.

**Hướng xử lý:** Tích hợp health status vào giám sát, alerts, load balancer hoặc orchestration theo chính sách. Một ứng dụng có thể tự thoát khi gặp lỗi không thể hồi phục để restart policy xử lý, nhưng cần thiết kế có chủ đích và tránh vòng lặp restart che mất nguyên nhân.

## 9. Docker Compose: healthcheck và thứ tự khởi động

Docker Compose có thể dùng healthcheck của image hoặc khai báo ghi đè ở service:

```yaml
services:
  api:
    build: .
    image: health-lab:1
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import http.client,sys; c=http.client.HTTPConnection('127.0.0.1',8080,timeout=1); c.request('GET','/health'); sys.exit(0 if c.getresponse().status==200 else 1)"
      interval: 5s
      timeout: 2s
      retries: 2
      start_period: 10s

  worker:
    image: busybox:1.36
    command: ["sh", "-c", "echo dependency-ready; sleep 3600"]
    depends_on:
      api:
        condition: service_healthy
```

Đây là ví dụ dùng **Dockerfile và server.py của mục 5**, không phải một repository được clone sẵn. `api.healthcheck.test` trong Compose dùng **exec form**, không cần shell cho chính lệnh probe; nó trả cùng kết quả với cấu hình HEALTHCHECK trong image.

**Điểm cần nhớ:**

- `depends_on` dạng ngắn mặc định xét thứ tự khởi động, **không đợi ứng dụng sẵn sàng**.
- `depends_on: api: condition: service_healthy` yêu cầu `api` được xác nhận healthy **trước khi khởi động worker phụ thuộc**.
- Việc một service trở thành `unhealthy` sau khi worker đã chạy **không tự dừng/khởi động lại worker liên tục**. Ứng dụng worker vẫn phải xử lý lỗi kết nối, retries và phục hồi.
- Nếu `api` chưa bao giờ trở thành healthy, việc khởi động worker có thể bị chặn/thất bại; cấu hình health phải phù hợp với thời gian khởi tạo thực tế.

### 9.1. Thực hành Compose có chủ đích: gỡ chặn startup

Vì `server.py` cố ý không sẵn sàng cho tới khi có file cờ, hãy khởi chạy **riêng api trước**, rồi bật cờ và sau đó mới khởi động worker:

```bash
docker compose config
docker compose up -d api

# Chuyển API thành sẵn sàng.
docker compose exec api touch /tmp/health-lab-ready
docker compose ps

# Khi API đã healthy, Compose có thể chạy worker phụ thuộc.
docker compose up -d worker
docker compose logs worker

docker compose down
```

Nếu gọi `docker compose up -d` cho **cả hai** khi API luôn trả 503, Compose sẽ không có một dependency healthy để thỏa điều kiện; đó là tình huống minh họa đúng cơ chế gating. Vì vậy ví dụ thực hành tách hai bước, không tạo vòng đợi vô hạn.

Trong project thật, ứng dụng thường **tự chuyển sang ready** sau khi khởi tạo xong, không cần lệnh `touch` thủ công. Compose cũng có thể dùng `condition: service_completed_successfully` cho một tác vụ init/migration kết thúc thành công, khác với service chạy liên tục được đánh giá bằng HEALTHCHECK.

### 9.2. Healthcheck kế thừa và ghi đè

Một image có HEALTHCHECK được Compose dùng mặc định trừ khi service ghi đè hoặc tắt. Các biến thể:

```yaml
services:
  api:
    image: health-lab:1
    healthcheck:
      disable: true  # Chỉ khi đã đánh giá hệ quả mất health signal
```

Với Docker CLI, `docker run --no-healthcheck` có thể tắt healthcheck của image cho container đó. Hãy kiểm tra vì sao image unhealthy trước khi tắt; việc tắt thường chỉ **ẩn triệu chứng**, không sửa ứng dụng.

## 10. Thiết kế probe đáng tin cậy

Một probe tốt cần đo **điều kiện có ý nghĩa** nhưng **nhẹ, nhanh và tránh hiệu ứng phụ**:

| Thiết kế | Nên làm | Tránh |
| --- | --- | --- |
| Endpoint | `/health` nội bộ, trả HTTP 200 khi đáp ứng điều kiện rõ ràng | Endpoint tạo đơn hàng hoặc ghi dữ liệu thật |
| Địa chỉ | `127.0.0.1:PORT` trong cùng container khi hợp lý | Dùng `localhost` của Docker host rồi tưởng là container |
| Timeout | Cả ở client probe và Docker HEALTHCHECK | Probe chờ vô hạn hoặc rất lâu |
| Công cụ | Dùng binary/runtime thực sự có trong final image | Dùng `curl` không tồn tại ở `scratch`/distroless |
| Dependency | Kiểm tra phần cần thiết cho **mục tiêu health đã định nghĩa** | Phụ thuộc vào một API public bên ngoài khiến mọi container cùng unhealthy khi Internet chập chờn |
| Output | Ngắn, không chứa secrets, đủ giúp debug | In token, header Authorization, stack trace dài hoặc PII |
| Tần suất | Cân bằng tốc độ phát hiện với chi phí | Probe chạy dày gây tải hoặc race |
| Số lần thử | Nhiều lần liên tiếp để tránh tín hiệu nhiễu | Đánh dấu unhealthy vì một timeout thoáng qua nếu workload không yêu cầu |

### 10.1. Liveness và readiness không hoàn toàn giống nhau

**Liveness** hỏi “tiến trình có còn hoạt động đủ để tiếp tục không?”. **Readiness** hỏi “instance có nên nhận request mới tại lúc này không?”. Hai câu hỏi có thể cho kết quả khác nhau: một ứng dụng đang tải dữ liệu lớn có thể **còn sống nhưng chưa sẵn sàng**.

Docker HEALTHCHECK mặc định cung cấp **một health state** cho container; nó không có hai đối tượng probe độc lập theo cách một số orchestrator có liveness/readiness. Vì vậy cần quyết định probe đang đại diện cho trạng thái nào, tài liệu hóa rõ và cấu hình load balancer/orchestration theo ngữ nghĩa tương ứng.

**Ví dụ phân biệt:** Nếu chỉ cần kiểm tra event loop còn phản hồi, endpoint không nhất thiết phải gọi database. Nếu mục tiêu là không nhận request khi database chưa sẵn sàng, readiness probe có thể cần kiểm tra kết nối DB hoặc trạng thái pool — nhưng phải tránh truy vấn nặng gây sập DB khi được gọi hàng loạt.

### 10.2. Trường hợp cần tránh healthcheck “luôn xanh”

```dockerfile
# Ví dụ SAI: shell có thể echo thành công dù ứng dụng không hoạt động.
HEALTHCHECK CMD echo ok
```

Một phép thử luôn trả 0 có thể khiến Docker báo `healthy` dù ứng dụng không lắng nghe cổng, không phản hồi HTTP hoặc đã mất toàn bộ đường xử lý. Health status khi đó **gây hiểu nhầm hơn cả không có healthcheck**.

### 10.3. Khởi động chậm và start-period

Nếu một API cần khoảng một phút để chuẩn bị, `start-period=5s` có thể quá ngắn và khiến health chuyển `unhealthy` trong lúc ứng dụng đang khởi tạo hợp lệ. Ngược lại, đặt start-period rất dài có thể trì hoãn việc phát hiện lỗi startup thực sự.

Chọn các tham số dựa trên **thời gian khởi động đo được, p95/p99 và đặc điểm workload**. Phân biệt một probe fail do khởi động chưa xong với fail do chương trình crash/không thể kết nối. Một log `connection refused` ở giây đầu có thể chấp nhận được; cùng lỗi kéo dài nhiều phút là tín hiệu khác.

## 11. Bảng lỗi thường gặp và cách đọc kết quả

| Hiện tượng | Nguyên nhân có thể | Kiểm tra/khắc phục |
| --- | --- | --- |
| `docker ps` hiện `Up` nhưng ứng dụng lỗi | Process còn sống, không chứng minh ready | Xem `.State.Health`, app logs và endpoint thật |
| Trạng thái mãi `starting` | Probe chưa pass, start-period dài, probe lỗi, scheduler chưa đủ vòng | Đọc `.State.Health.Log`, thông số thời gian và trạng thái process |
| Chuyển `unhealthy` quá sớm | Start-period quá ngắn hoặc `retries` quá thấp | Đo thời gian bootstrap, chỉnh theo dữ liệu |
| `healthy` nhưng user vẫn gặp lỗi | Probe quá nông, chỉ đánh giá một endpoint | Xác định lại health contract, bổ sung smoke/integration tests |
| `unhealthy` mà Docker không restart | Restart policy không kích hoạt chỉ vì health state | Thiết kế alert/orchestrator/recovery riêng, không tự giả định |
| `ExitCode=127` | Lệnh probe không tồn tại hoặc shell không tìm được | Kiểm tra binary/shell trong **final image** |
| `connection refused` | App chưa lắng nghe port, sai địa chỉ, process lỗi | Kiểm tra server logs, bind `0.0.0.0`/`127.0.0.1` và cổng |
| HTTP 503 nhưng ứng dụng vẫn chạy | Endpoint báo chưa ready hoặc dependency lỗi | Đọc response, điều kiện readiness, upstream |
| Probe timeout lặp lại | Probe quá nặng, app chậm, quá ít timeout | Quan sát CPU/memory, latency và định mức timeout phù hợp |
| Health status không có / `null` | Image không có HEALTHCHECK hoặc đã bị tắt | Đọc `.Config.Healthcheck`, `--no-healthcheck`, Compose |
| `docker logs` không có lý do lỗi probe | Kết quả probe lưu trong Health.Log | Dùng `docker inspect --format '{{json .State.Health.Log}}'` |
| Một lần fail nhưng vẫn `healthy` | Chưa đạt số lỗi liên tiếp `retries` | Xem `FailingStreak`, đừng coi là bug |
| Probe chạy được ở builder, lỗi ở runtime | Runtime stage thiếu curl, shell, CA hoặc file cấu hình | Chạy thử đúng final image; sửa HEALTHCHECK theo runtime |
| Health flapping healthy/unhealthy | Endpoint dao động, load cao, dependency nhiễu | Quan sát events, probe duration, chọn retries/threshold hợp lý |
| Compose worker không start | `depends_on: condition: service_healthy` chưa được thỏa | Kiểm tra health của dependency và thời gian khởi tạo |
| Probe sai vì `localhost` | Loopback được hiểu theo **container thực thi probe** | Dùng địa chỉ/cổng đúng trong container, không nhầm host |

### 11.1. Quy trình chẩn đoán theo tầng

```mermaid
flowchart TD
    A["Container không phục vụ đúng"] --> B{"PID 1/container còn running?"}
    B -->|"Không"| C["Inspect exit code, logs, restart policy"]
    B -->|"Có"| D{"Có HEALTHCHECK?"}
    D -->|"Không"| E["Thiết kế probe phù hợp hoặc kiểm tra endpoint trực tiếp"]
    D -->|"Có"| F["Inspect Status, FailingStreak, Log"]
    F --> G{"ExitCode / Output gợi ý gì?"}
    G -->|"Command not found"| H["Kiểm tra công cụ trong final image"]
    G -->|"Connection refused / HTTP lỗi"| I["Kiểm tra listener, port, readiness, dependency"]
    G -->|"Timeout"| J["Kiểm tra latency, tài nguyên, timeout"]
    H --> K["Sửa probe, thử lại và quan sát"]
    I --> K
    J --> K
```

## 12. Healthcheck, bảo mật và tài nguyên hệ thống

- **Không lộ dữ liệu nhạy cảm:** Probe output được Docker giữ trong inspect; không in token, cookie hoặc thông tin cá nhân. Tránh chèn secrets trực tiếp vào Dockerfile HEALTHCHECK vì image metadata có thể bị đọc.
- **Giới hạn nguồn lực:** Một healthcheck quá dày có thể tăng CPU, I/O, log volume và tải lên chính dependency đang quá yếu. Theo dõi overhead và điều chỉnh.
- **Không publish endpoint vô cớ:** Probe gọi `127.0.0.1` bên trong container thường không cần `-p`. Nếu endpoint health công khai, phải có policy phù hợp.
- **TLS/xác minh đúng:** Nếu probe dùng HTTPS, kiểm tra CA trust store; không tắt xác minh chứng chỉ chỉ để trạng thái chuyển xanh.
- **Non-root và minimal runtime:** HEALTHCHECK chạy trong môi trường container với filesystem, user và công cụ sẵn có. Đảm bảo probe đọc được file/socket mà không đòi đặc quyền root hoặc mount Docker socket.
- **Không tự restart bằng script vô hạn:** Probe nên kiểm tra, không âm thầm sửa dữ liệu hay restart process trong mỗi chu kỳ. Cơ chế recovery phải được thiết kế riêng và có giới hạn.
- **Quan sát cả đường chạy bên ngoài:** HEALTHCHECK thành công với loopback không chứng minh DNS, firewall, published port, load balancer hoặc client ngoài container hoạt động. Cần monitor từ vị trí thực tế của người dùng khi đánh giá end-to-end availability.

## 13. Thực hành mở rộng và câu hỏi tự đánh giá

### 13.1. Bài tập

1. Build image `health-lab:1` từ `server.py` và Dockerfile ở mục 5; chạy container `health-lab-app`.
2. Ngay sau startup, ghi nhận `.State.Status` và `.State.Health.Status`. Giải thích vì sao container có thể `running` nhưng health vẫn `starting`.
3. Khi file ready chưa tồn tại, quan sát `curl -i` trả HTTP 503; sau đủ probe fail được tính, xem `unhealthy` và `FailingStreak`.
4. Tạo `/tmp/health-lab-ready` bằng `docker exec`, quan sát HTTP 200 xuất hiện trước hoặc đồng thời với health `healthy` và giải thích sự khác biệt thời gian.
5. Xóa file ready và kiểm tra lần lỗi đầu chưa đủ gây `unhealthy` vì `retries=2`; theo dõi lần lỗi tiếp theo.
6. Mở `docker events` trong terminal khác; ghi các event chuyển trạng thái.
7. So sánh `docker logs` với `docker inspect .State.Health.Log`: mỗi nguồn chứa thông tin gì?
8. Thử Compose `depends_on: condition: service_healthy` và chủ động kích hoạt readiness của API trước khi khởi động worker.
9. Phân tích rủi ro nếu healthcheck phụ thuộc vào một API công khai bên ngoài thay vì điều kiện cốt lõi của service.
10. Với một Dockerfile runtime `scratch`, đề xuất cách làm probe không cần shell/curl.

### 13.2. Câu hỏi suy luận

1. `starting` có nghĩa PID 1 chưa chạy không? Vì sao?
2. `healthy` có đồng nghĩa mọi API, database, network path đều sẵn sàng không?
3. Docker chuyển `unhealthy → healthy` sau bao nhiêu lần probe thành công? Vì sao?
4. `--retries=3` khác `--start-period=30s` về mặt đếm lỗi như thế nào?
5. Probe lỗi trong start-period có luôn bị bỏ qua không nếu trước đó đã có một probe thành công?
6. Tại sao `docker ps` đôi khi chỉ ghi `Up 2 minutes` mà không có `(healthy)`?
7. Khi `FailingStreak=1` và status `healthy`, điều đó có mâu thuẫn không?
8. Vì sao `docker run --restart unless-stopped` không tự restart chỉ vì HEALTHCHECK báo unhealthy?
9. Healthcheck cần `curl` nhưng final image không có curl: nên sửa theo những hướng nào?
10. `docker logs` và `Health.Log` khác nhau về nguồn và thời gian lưu thế nào?
11. Compose `service_healthy` giúp giải quyết vấn đề khởi động trước dependency như thế nào? Nó có tự đảm bảo worker phục hồi nếu API unhealthy sau đó không?
12. Vì sao việc tắt HEALTHCHECK để bỏ trạng thái đỏ không phải cách khắc phục sự cố thích hợp?

### 13.3. Dọn tài nguyên bài lab

Sau khi xong, dừng đúng các đối tượng đã tạo:

```bash
# Dùng docker compose down nếu đã chạy thử Compose trong thư mục lab.
docker rm -f health-lab-app health-lab-restart health-lab-no-check
docker image rm health-lab:1
```

Container có thể đã bị xóa từ phần trước hoặc chưa từng được tạo, khiến Docker báo không tìm thấy — không cần dọn bất kỳ container nào ngoài lab. Không chạy `docker system prune` hay xóa volume của dự án khác.

## 14. Checklist đưa HEALTHCHECK vào ứng dụng thực tế

| Câu hỏi cần xác nhận | Tiêu chí đạt |
| --- | --- |
| Probe có kiểm tra đúng mục tiêu? | Đo một điều kiện có ý nghĩa, không chỉ `echo ok` |
| Lệnh có chạy trong final image? | Có binary, user và quyền cần thiết; không giả định có curl/shell |
| Có timeouts hợp lý? | Probe và HTTP client không treo lâu |
| Đã xét startup latency? | `start-period` phản ánh bootstrap thật, không che lỗi quá lâu |
| Đã điều chỉnh retries/interval? | Hạn chế flapping và không tạo tải thừa |
| Đã kiểm tra `docker inspect`? | Đọc được `Status`, `FailingStreak`, `Log` |
| Có hành động với unhealthy? | Alert, giảm traffic, sự cố hoặc điều phối phù hợp; không mặc định Docker tự restart |
| Có kiểm soát dữ liệu nhạy cảm? | Không in secret trong command/output/health logs |
| Compose/CI có startup gate phù hợp? | Dùng `service_healthy` khi cần, worker vẫn có retry |
| Có kiểm thử end-to-end riêng? | Health loopback không thay thế kiểm tra network/host/client |

**Kết luận:** `starting`, `healthy` và `unhealthy` là kết quả của một **phép thử có lịch và ngưỡng**, không phải bản án về toàn bộ hệ thống. Để ra quyết định đúng, luôn đọc đồng thời **trạng thái vòng đời**, **health status**, **failing streak**, **log/exit code của probe** và **tín hiệu ứng dụng thực tế**.

## Tài liệu tham khảo

- [Dockerfile reference — HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck): trạng thái, exit codes, interval, timeout, retries, start-period, start-interval và stdout/stderr.
- [Docker CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): đọc trạng thái và metadata của container.
- [Docker Engine API — Health schema](https://docs.docker.com/reference/api/engine/version/v1.57/schemas/Health/): `Status`, `FailingStreak`, `Log`.
- [Docker CLI — docker system events](https://docs.docker.com/reference/cli/docker/system/events/): sự kiện `health_status` và các bộ lọc.
- [Docker Docs — Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/): restart policies hoạt động theo vòng đời/exit của container.
- [Docker Compose — Startup order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on` và `condition: service_healthy`.
- [Docker Compose — Services](https://docs.docker.com/reference/compose-file/services/): định nghĩa `healthcheck.test`, `interval`, `timeout`, `retries`, `start_period` và `disable`.
- [Docker CLI — docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/): log stdout/stderr của ứng dụng, khác với health results trong inspect.
