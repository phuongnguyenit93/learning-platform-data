# Nhận diện vòng lặp khởi động lại và điều tra nguyên nhân trước khi tăng retry trong Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Sức khỏe và khởi động lại  
> **Bài học:** Nhận diện vòng lặp khởi động lại và điều tra nguyên nhân trước khi tăng retry

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt trạng thái container **`restarting`**, **`exited`**, **`running (unhealthy)`** và **`running (healthy)`** thay vì coi mọi lỗi là “Docker tự restart liên tục”.
2. Đọc `ExitCode`, `OOMKilled`, `RestartCount`, `State.Error` và `State.Health.Log` bằng `docker inspect`, kết hợp `docker compose ps -a` và `docker compose logs`.
3. Giải thích sự khác biệt giữa **`healthcheck.retries`**, **`restart` policy của Docker Engine**, **retry trong ứng dụng** và **`depends_on.condition: service_healthy`**.
4. Chẩn đoán các nguyên nhân lặp khởi động: cấu hình sai, lệnh khởi động lỗi, secret không có, quyền volume, dependency chưa sẵn sàng, bộ nhớ không đủ, kiến trúc image không tương thích và healthcheck sai.
5. Dựng stack Docker Compose gồm Python API, PostgreSQL, network, named volume, secret và healthcheck, sau đó **tái hiện an toàn hai loại sự cố khác nhau**: tiến trình cố ý thoát và tiến trình vẫn chạy nhưng healthcheck thất bại.
6. Chứng minh tại sao tăng `retries` hoặc đổi `restart: always` có thể **che triệu chứng**, tăng tải và kéo dài sự cố mà không sửa nguyên nhân.
7. Đề xuất chiến lược phục hồi có giới hạn: timeout, exponential backoff có jitter, retry chỉ với lỗi tạm thời, readiness/liveness phù hợp và phương án dừng an toàn.
8. Thiết kế cách thu thập bằng chứng trên máy phát triển và trong CI mà không làm lộ bí mật hoặc vô tình xóa dữ liệu bền vững.

## 1. Bắt đầu bằng câu hỏi: “Cái gì đang lặp?”

Trong một hệ thống Compose nhiều container, người vận hành có thể thấy API không phản hồi và nghĩ “nó restart liên tục”. Nhưng ít nhất có ba tình huống khác nhau:

- **Tình huống A — PID 1 thoát:** tiến trình chính trong container kết thúc, Docker Engine thấy chính sách `restart` phù hợp nên tạo vòng chạy lại cho **cùng container**. Trạng thái có thể chuyển giữa `restarting` và `running`, bộ đếm restart tăng.
- **Tình huống B — PID 1 còn sống:** container vẫn `running` nhưng healthcheck liên tiếp thất bại, trạng thái sức khỏe thành `unhealthy`. Docker Engine với cấu hình Compose thông thường **không tự restart chỉ vì healthcheck unhealthy**.
- **Tình huống C — Dependency lỗi tạm thời:** API còn sống, endpoint liveness vẫn ổn nhưng PostgreSQL chưa sẵn sàng; readiness hoặc request nghiệp vụ lỗi. Restart toàn bộ API có thể không cần thiết, thậm chí làm sự cố nặng hơn.

Sơ đồ nhận diện:

~~~mermaid
flowchart TD
    U["Người dùng báo service không sẵn sàng"] --> PS["docker compose ps -a"]
    PS --> Q{"Container đang ở trạng thái nào?"}
    Q -->|"restarting / exited"| P["Điều tra PID 1, ExitCode, RestartCount, OOMKilled"]
    Q -->|"running + unhealthy"| H["Điều tra healthcheck test, timeout, logs và readiness"]
    Q -->|"running + healthy"| R["Kiểm tra đường request, cổng, DNS, auth, dependency và ứng dụng"]
    P --> F["Sửa nguyên nhân trước khi chỉnh restart policy"]
    H --> F
    R --> F
~~~

**Nguyên tắc:** trạng thái `unhealthy` không đồng nghĩa có restart loop; trạng thái `restarting` không chứng minh healthcheck là nguyên nhân.

## 2. Các trạng thái và số đo cần đọc

Docker quản lý **trạng thái tiến trình container**, và có thể quản lý thêm **trạng thái sức khỏe** nếu image/service khai báo healthcheck.

| Quan sát | Diễn giải thường gặp | Hành động kế tiếp |
| --- | --- | --- |
| `Up ... (healthy)` | Container chạy, lần healthcheck gần đây đạt | Vẫn cần kiểm tra chức năng nghiệp vụ và dependency thực tế |
| `Up ... (starting)` | Container chạy, healthcheck chưa quyết định healthy/unhealthy | Xem `start_period`, thời gian khởi tạo và probe |
| `Up ... (unhealthy)` | Tiến trình chính vẫn chạy, healthcheck đã thất bại đủ lần | Xem `State.Health.Log`, không vội tăng restart |
| `Restarting (1) ...` | Tiến trình đã thoát và restart policy đang xử lý | Xem exit code, log ứng dụng, bộ đếm restart |
| `Exited (1)` | Tiến trình đã thoát với mã khác 0, hiện không chạy | Kiểm tra lệnh khởi động, policy, số lần restart tối đa |
| `Exited (0)` | Tiến trình kết thúc thành công theo mã trả về | Xác định đây là job dự kiến kết thúc hay service chạy lâu dài |
| `Created` nhưng không chạy | Container đã được tạo, có thể chưa khởi động thành công | Xem `State.Error` và sự kiện/engine logs |
| `Dead` | Container bị lỗi ở giai đoạn dọn dẹp/runtime | Điều tra runtime/Engine theo ngữ cảnh |

**Không đọc tất cả từ một snapshot.** Restart loop có thể nhanh hơn khoảng thời gian giữa hai lần chạy `ps`; lấy thêm log có timestamp và inspect.

### 2.1. Bộ lệnh quan sát cơ bản

~~~bash
docker compose config --quiet
docker compose ps -a
docker compose logs --timestamps --tail=100
~~~

- `config --quiet` bắt lỗi YAML/nội suy nhưng **không chạy container**, không xác minh secret hay health.
- `ps -a` bao gồm cả service container đã dừng, giúp thấy `exited` bên cạnh `running`.
- `logs --timestamps` đưa log stdout/stderr kèm thời điểm, hữu ích tìm sự kiện trước mỗi lần thoát.

Nếu chỉ một service gặp vấn đề:

~~~bash
docker compose ps -a api
docker compose logs --timestamps --tail=120 api
~~~

Khi cần xem diễn tiến liên tục:

~~~bash
docker compose logs -f --timestamps api
~~~

Lệnh theo dõi kết thúc bằng `Ctrl+C`; đó là thao tác **ngừng xem log**, không phải lệnh dừng container đang chạy ở chế độ detach.

### 2.2. Đọc exit code và bộ đếm restart

Lấy ID của service, bao gồm container đã dừng:

~~~bash
docker compose ps -a -q api
~~~

Trong Bash/Zsh:

~~~bash
CID="$(docker compose ps -a -q api)"
docker inspect "$CID" --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}} error={{.State.Error}}'
~~~

Trong PowerShell:

~~~powershell
$cid = docker compose ps -a -q api
docker inspect $cid --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}} error={{.State.Error}}'
~~~

Trong kết quả:

- `.State.Status`: trạng thái vòng đời container tại thời điểm lấy mẫu.
- `.State.ExitCode`: exit code của lần kết thúc mà runtime đang ghi nhận; có thể là 0, 1, 42, 137 hoặc mã khác.
- `.State.OOMKilled`: cờ cho biết runtime ghi nhận container bị kill do cơ chế out-of-memory.
- `.RestartCount`: bộ đếm restart của **container đó**.
- `.State.Error`: mô tả lỗi runtime nếu có; có thể rỗng dù ứng dụng in lỗi vào logs.

Nếu container bị **Compose tạo lại** (recreate), ID mới có thể có `RestartCount=0` dù service đã nhiều lần được thay. Do đó không dùng RestartCount của container hiện tại làm tổng số lần restart/recreate xuyên suốt mọi deployment.

### 2.3. Đọc kết quả healthcheck

Với container có healthcheck:

~~~bash
CID="$(docker compose ps -a -q api)"
docker inspect "$CID" --format '{{json .State.Health}}'
~~~

Trên PowerShell dùng `$cid` tương tự. `State.Health` thường chứa `Status`, `FailingStreak` và các mục log gần đây gồm thời điểm, exit code, output.

Nếu service **không có healthcheck**, trường này có thể không tồn tại; không coi đó là lỗi Docker. Nếu service `unhealthy`, inspect log probe để biết lệnh nào đã lỗi và output của nó là gì.

Một healthcheck có thể thất bại vì **công cụ kiểm tra không tồn tại** (`curl: not found`), vì timeout quá ngắn, URL sai, sai cổng, sai DNS hoặc vì ứng dụng thật sự chưa sẵn sàng.

> **Bảo mật:** Healthcheck output và `docker inspect` có thể chứa cấu hình hoặc dữ liệu nhạy cảm. Chỉ chia sẻ phần cần thiết, không đăng dump toàn bộ environment/secret lên ticket hoặc log CI công cộng.

## 3. Ba loại “retry” hoàn toàn khác nhau

| Cơ chế | Cấu hình ví dụ | Điều nó theo dõi | Hành vi |
| --- | --- | --- | --- |
| **Healthcheck retries** | `healthcheck.retries: 3` | Số probe thất bại liên tiếp sau điều kiện grace phù hợp | Chuyển health status sang `unhealthy`; **không mặc định restart container** |
| **Docker restart policy** | `restart: on-failure:3` | Tiến trình chính của container đã thoát hay chưa, và exit code/policy | Docker Engine cố chạy lại container khi phù hợp |
| **Retry trong ứng dụng** | Backoff khi connect DB | Lỗi kết nối/request nghiệp vụ tạm thời | Giữ tiến trình sống và thử lại thao tác cần thiết theo chính sách ứng dụng |

Ngoài ra `depends_on.condition: service_healthy` là **điều kiện thứ tự tạo/khởi động** ở cấp Compose, không phải một loại retry cho mọi truy vấn runtime.

### 3.1. `healthcheck.retries` không điều khiển Docker restart

~~~yaml
healthcheck:
  test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/live', timeout=2)"]
  interval: 5s
  timeout: 3s
  retries: 3
  start_period: 15s
~~~

Nghĩa là Compose/Docker sẽ thực hiện một phép kiểm tra sức khỏe định kỳ. Nếu sau giai đoạn xử lý `start_period` phù hợp, probe thất bại liên tiếp đến ngưỡng, trạng thái chuyển sang `unhealthy`.

Các thuộc tính:

- `test`: lệnh kiểm tra, chạy **bên trong container**.
- `interval`: khoảng thời gian lập lịch giữa các lần kiểm tra theo cách Docker Engine triển khai.
- `timeout`: thời gian tối đa cho một probe trước khi bị coi là thất bại.
- `retries`: ngưỡng thất bại liên tiếp để đánh dấu unhealthy.
- `start_period`: giai đoạn grace cho khởi động ban đầu. Probe thành công trong giai đoạn này có thể làm Docker coi container đã khởi động thành công, sau đó các lần thất bại tiếp theo được tính theo quy tắc bình thường.

**Không tăng `retries` chỉ để làm mất chữ “unhealthy”** khi lệnh test sai, ứng dụng không chạy, secret thiếu hoặc DB không thể xác thực.

### 3.2. `restart` policy điều khiển tiến trình đã thoát

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sh", "-c", "echo demo; sleep 12; exit 42"]
    restart: "on-failure:3"
~~~

Chính sách `on-failure:3` có thể yêu cầu Docker Engine restart container sau lần tiến trình thoát với exit code khác 0, giới hạn số lần thử restart theo cấu hình. `sleep 12` trong demo giúp tiến trình có thời gian chạy ổn định đủ lâu trước khi cố ý thoát; chính sách restart của Engine có các điều kiện giám sát khởi động nhằm tránh vòng khởi động bất thường cực ngắn.

Nếu nguyên nhân là lệnh luôn `exit 42`, sau các lần chạy lại chương trình vẫn lỗi. Tăng số lần từ 3 thành 30 không sửa lệnh, chỉ khiến hiện tượng lặp kéo dài.

### 3.3. Retry trong ứng dụng cần biết lỗi tạm thời hay cố định

- **Tạm thời:** PostgreSQL chưa mở TCP port, DNS vừa được cập nhật, upstream trả 503 trong đợt deploy ngắn. Có thể retry có giới hạn với timeout/backoff.
- **Cố định:** mật khẩu sai, biến cấu hình không được cấp, đường dẫn dữ liệu không có quyền, schema sai, phiên bản binary không tương thích. Retry thường không làm lỗi biến mất.
- **Không chắc chắn:** kết nối bị ngắt sau khi request ghi đã được xử lý. Retry mù quáng có thể tạo bản ghi trùng hoặc giao dịch lặp nếu thao tác không idempotent.

Vì vậy retry cần **phân loại lỗi**, giới hạn thời gian, có giám sát và chiến lược idempotency cho thao tác ghi.

## 4. Bảng `restart` policy và các giới hạn cần nhớ

| Policy ở cấp service | Khi tiến trình thoát thành công | Khi tiến trình thoát lỗi | Ghi chú |
| --- | --- | --- | --- |
| `restart: "no"` | Không tự restart | Không tự restart | Mặc định nếu không có policy khác |
| `restart: always` | Có thể restart | Có thể restart | Phù hợp với service chạy lâu dài khi có lý do; manual stop có ngữ nghĩa đặc biệt |
| `restart: unless-stopped` | Có thể restart | Có thể restart | Thường dùng cho service nền, tôn trọng trạng thái dừng chủ động theo cơ chế Engine |
| `restart: on-failure` | Không restart chỉ vì exit 0 | Restart khi exit code khác 0 | Phù hợp với worker/service cần thử lại khi crash |
| `restart: "on-failure:3"` | Không restart do exit 0 | Thử lại tối đa theo giới hạn đã khai báo | Cần kiểm tra số lần thực tế và nguyên nhân trước khi tăng |

### Các điểm dễ nhầm

- Restart policy là cơ chế **Docker Engine cho container**. `docker compose up --force-recreate` tạo container mới là thao tác Compose orchestration, không được cộng vào `RestartCount` cũ.
- Một lệnh `docker compose restart api` là **thao tác quản trị chủ động**; nó không chứng minh policy đã tự phục hồi sự cố.
- Khi bạn sửa Compose YAML, `docker compose restart` **không phải cách bảo đảm áp dụng cấu hình mới**. Dùng `docker compose up -d` để Compose đánh giá thay đổi và tạo lại container khi cần; `--force-recreate` chỉ sử dụng khi chủ động muốn ép tạo lại.
- `restart: always` có thể tạo vòng lặp không giới hạn nếu ứng dụng có lỗi cố định. **Không coi “service tự sống lại” là bằng chứng đã khỏe**.
- Khi người vận hành chủ động dừng container, hành vi của restart policy có ngoại lệ theo cơ chế Engine. Không dự đoán behavior của manual stop chỉ từ bảng ngắn ở trên.
- `deploy.restart_policy` thuộc nhóm khai báo deploy/orchestrator, không nên đánh đồng máy móc với `services.<name>.restart` khi dùng Docker Compose local. Kiểm tra công cụ triển khai thực tế trước khi chọn cú pháp.

## 5. `depends_on` và healthcheck: tránh nhầm thứ tự khởi động với khả năng phục hồi

Một API phụ thuộc PostgreSQL có thể khai báo:

~~~yaml
services:
  api:
    image: example/api:tested
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:17-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 5
~~~

Ở ví dụ cú pháp này, image `example/api:tested` chỉ là tên minh họa. Compose chờ DB đạt healthcheck khi khởi tạo API. Tuy nhiên:

1. `depends_on` chủ yếu xử lý thứ tự và điều kiện startup theo mô hình Compose.
2. Nếu DB **mất kết nối sau đó**, Compose không liên tục “giữ” API ở trạng thái chờ và không mặc nhiên restart API.
3. Healthcheck `pg_isready` chứng minh PostgreSQL chấp nhận kết nối theo phép kiểm tra sẵn sàng của công cụ này, **không chứng minh** API có mật khẩu đúng, schema/migration đã xong hoặc request SQL nghiệp vụ sẽ thành công.
4. Nếu API crash vì DB tạm mất, tăng `depends_on` hay `healthcheck.retries` của DB không thay được cơ chế reconnect của API.

Một số cấu hình `depends_on` dạng dài còn có `restart: true`. Nó dùng cho một số **thao tác Compose chủ động** với dependency, không phải cam kết tự restart dependent service mỗi khi dependency crash hoặc unhealthy. Cần đọc đúng ngữ nghĩa, không dùng nó như công cụ tự chữa mọi sự cố.

## 6. Liveness khác readiness: giảm restart không cần thiết

Hai loại tín hiệu phản ánh hai câu hỏi khác nhau:

- **Liveness:** tiến trình có còn hoạt động và tự xử lý các công việc tối thiểu không?
- **Readiness:** ứng dụng có sẵn sàng phục vụ loại request cần thiết hay không, kể cả dependency?

Ví dụ API có hai endpoint:

~~~text
GET /live  → 200 nếu HTTP server vẫn hoạt động
GET /ready → 200 nếu API gọi được cổng database; 503 nếu DB tạm không truy cập được
~~~

Nếu API còn sống nhưng DB đang restart:

- `/live` có thể vẫn 200.
- `/ready` có thể 503.
- Không nhất thiết phải giết và restart API; một ứng dụng được thiết kế tốt có thể chờ DB hồi phục và nhận lại request.

**Docker Engine healthcheck không có hai loại probe liveness/readiness độc lập theo kiểu nền tảng orchestration khác.** Trong Compose local, bạn phải chọn ý nghĩa healthcheck cho phù hợp và xây dựng thêm kiểm tra readiness ở tầng ứng dụng/test/monitoring khi cần.

Healthcheck quá “sâu”, truy vấn hàng loạt dependency mỗi vài giây có thể tự tạo tải hoặc chuyển trạng thái unhealthy khi upstream chậm ngắn hạn. Ngược lại, healthcheck quá “nông” chỉ kiểm tra PID sống có thể bỏ sót ứng dụng không phục vụ nghiệp vụ.

## 7. Thực hành: một stack API + PostgreSQL có healthcheck rõ ràng

Bài lab dùng:

- `db`: PostgreSQL 17, secret file cho mật khẩu, named volume để giữ dữ liệu và healthcheck `pg_isready`.
- `api`: Python HTTP server chỉ dùng thư viện chuẩn, có `/live` và `/ready`, healthcheck gọi `/live`.
- `crashy`: container cố tình thoát mã 42 theo profile `incident`, để quan sát restart loop mà không phá API/DB.
- `unhealthy`: container vẫn chạy HTTP nhưng healthcheck gọi **sai cổng**, để chứng minh `unhealthy` không mặc nhiên làm container restart.

Các service sự cố chỉ chạy khi bật profile `incident`, tránh lẫn với stack bình thường.

### 7.1. Cấu trúc thư mục

~~~text
health-restart-lab/
├── compose.yaml
├── .gitignore
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   └── app.py
└── secrets/
    └── db_password.txt
~~~

Tạo thư mục và mật khẩu demo trên Bash/Zsh:

~~~bash
mkdir -p health-restart-lab/api health-restart-lab/secrets
cd health-restart-lab
printf '%s' 'local-demo-change-me' > secrets/db_password.txt
~~~

Trên PowerShell:

~~~powershell
New-Item -ItemType Directory -Force health-restart-lab\api | Out-Null
New-Item -ItemType Directory -Force health-restart-lab\secrets | Out-Null
Set-Location health-restart-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'local-demo-change-me',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

Đây là mật khẩu **dùng riêng cho bài thực hành cục bộ**. File `.gitignore`:

~~~gitignore
secrets/
.env
~~~

Không commit hoặc in mật khẩu thật vào log. Docker Compose local secrets dựa trên file nguồn trong ví dụ này; bản thân việc khai báo `secrets` không đồng nghĩa có một secret manager tập trung.

### 7.2. File `api/Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY app.py .

USER 10001:10001
EXPOSE 8000

CMD ["python", "app.py"]
~~~

API chạy bằng non-root user số `10001:10001` và lắng nghe cổng 8000. `EXPOSE` chỉ là metadata; Docker không tự publish cổng ra host nhờ dòng này. Ta sẽ dùng `ports` trong Compose để kiểm tra bằng browser/CLI trên host.

File `api/.dockerignore`:

~~~dockerignore
.git
.env
__pycache__
*.pyc
secrets
~~~

Build context của API là `./api`. Secret database nằm ngoài context đó và không được copy vào image API.

### 7.3. File `api/app.py`

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))


def db_tcp_reachable() -> bool:
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=1.5):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/live":
            status = 200
            payload = {"live": True}
        elif self.path == "/ready":
            ready = db_tcp_reachable()
            status = 200 if ready else 503
            payload = {"ready": ready, "dbTcpReachable": ready}
        elif self.path == "/":
            status = 200
            payload = {"service": "api", "check": ["/live", "/ready"]}
        else:
            status = 404
            payload = {"error": "not found"}

        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print(f"API started; DB host={DB_HOST}, port={DB_PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Vì sao API **không thoát ngay** khi database tạm mất?

- Ứng dụng vẫn phục vụ `/live` và cho phép quan sát tình trạng.
- `/ready` trả 503 nếu không mở được TCP socket tới `db:5432`.
- Khi DB hồi phục, lần kiểm tra `/ready` tiếp theo tự thử kết nối lại.

**Giới hạn minh bạch:** mở TCP thành công không chứng minh xác thực PostgreSQL hoặc truy vấn SQL thành công. Trong hệ thống thật, readiness cần kiểm tra đủ điều kiện nghiệp vụ với timeout và chi phí hợp lý, nhưng không nên làm healthcheck quá nặng.

### 7.4. File `compose.yaml` đầy đủ

~~~yaml
name: health_restart_lab

services:
  db:
    image: postgres:17-alpine
    restart: unless-stopped
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test:
        - CMD-SHELL
        - "pg_isready -U \"$$POSTGRES_USER\" -d \"$$POSTGRES_DB\""
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 15s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: health-restart-api:dev
    restart: unless-stopped
    environment:
      DB_HOST: db
      DB_PORT: "5432"
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:${API_PORT:-8085}:8000"
    networks:
      - backend
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/live', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 15s

  crashy:
    profiles:
      - incident
    image: alpine:3.21
    command:
      - sh
      - -c
      - "echo 'fatal demo: process exits with code 42' >&2; sleep 12; exit 42"
    restart: "on-failure:3"

  unhealthy:
    profiles:
      - incident
    image: python:3.12-alpine
    command:
      - python
      - -m
      - http.server
      - "8001"
      - --bind
      - 0.0.0.0
    restart: unless-stopped
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9999/', timeout=1)"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 5s

networks:
  backend: {}

volumes:
  pg_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

### Giải thích các quyết định

| Khai báo | Mục đích |
| --- | --- |
| `restart: unless-stopped` ở API/DB | Dùng policy cho service chạy lâu dài; không khẳng định healthcheck sẽ tự restart |
| `db.healthcheck` | Kiểm tra PostgreSQL đã sẵn sàng nhận kết nối theo `pg_isready` |
| `api.depends_on.condition: service_healthy` | Chờ DB healthy ở giai đoạn startup do Compose điều phối |
| `api.healthcheck` gọi `/live` | Kiểm tra tiến trình HTTP server còn đáp ứng, tránh restart do DB chưa sẵn sàng |
| `api.ports: 127.0.0.1:8085:8000` | Host gọi API qua loopback, không publish rộng ra mọi interface theo mặc định |
| `pg_data` | Giữ dữ liệu PostgreSQL qua vòng đời container thông thường |
| `db_password` | Cấp mật khẩu DB qua file secret khi image hỗ trợ `_FILE` |
| `profiles: [incident]` | Bỏ hai service gây lỗi khỏi `up` thông thường |
| `crashy.restart: "on-failure:3"` | Tái hiện một tiến trình exit nonzero và số lần restart có giới hạn |
| `unhealthy.healthcheck` gọi cổng 9999 | Cố tình tạo healthcheck sai trong khi HTTP server đang chạy ở 8001 |

Chú ý `$$POSTGRES_USER` trong YAML: đây là cách **escape dấu `$` bằng `$$`** để biến được mở rộng bởi shell trong container, không bị Compose nội suy sớm từ shell trên host.

### 7.5. Kiểm tra rồi chạy stack bình thường

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose build api
docker compose up -d
docker compose ps
~~~

Vì `crashy` và `unhealthy` thuộc profile `incident`, `docker compose up -d` thông thường chỉ khởi động `db` và `api`.

Đợi trạng thái healthy của hai service; nếu Compose plugin hỗ trợ:

~~~bash
docker compose up -d --wait
~~~

Cờ `--wait` là tiện ích chờ service đạt trạng thái chạy/healthy theo hỗ trợ của phiên bản Compose; nếu CLI chưa hỗ trợ, dùng `docker compose ps` và polling endpoint có timeout. **Không mặc định rằng “up -d thành công” đồng nghĩa request sẽ sẵn sàng ngay.**

Gọi hai endpoint từ host Linux/macOS có curl:

~~~bash
curl -fsS http://127.0.0.1:8085/live
curl -fsS http://127.0.0.1:8085/ready
~~~

Kết quả mẫu:

~~~json
{"live": true}
~~~

~~~json
{"ready": true, "dbTcpReachable": true}
~~~

Trên PowerShell, có thể dùng:

~~~powershell
Invoke-RestMethod http://127.0.0.1:8085/live
Invoke-RestMethod http://127.0.0.1:8085/ready
~~~

Nếu host port `8085` đã có tiến trình khác dùng, set `API_PORT` (hoặc thêm `API_PORT=8086` trong `.env`), rồi chạy lại Compose. Một lỗi bind host port khi tạo container **không phải** healthcheck retry hay application restart loop.

## 8. Sự cố A: Tiến trình luôn thoát và Docker cố restart

### 8.1. Chạy riêng service gây lỗi

~~~bash
docker compose --profile incident up -d crashy
docker compose --profile incident ps -a crashy
docker compose --profile incident logs --timestamps --tail=30 crashy
~~~

`crashy` cố tình:

1. In một dòng `fatal demo`.
2. Chạy đủ lâu để Docker Engine quan sát quá trình khởi động.
3. Thoát với exit code 42.
4. Được restart theo `on-failure:3` cho đến khi đạt giới hạn policy.

Lặp lại phép kiểm tra `ps -a`/`logs` theo thời gian: bạn có thể thấy trạng thái `running`, `restarting` rồi `exited` tùy thời điểm, cùng các dòng log giống nhau ở những lần chạy.

**Không cần đợi hay cưỡng bức restart mãi** để thấy bài học; đây là sự cố nhân tạo với số lần restart giới hạn.

### 8.2. Đối chiếu `ExitCode` và `RestartCount`

Bash/Zsh:

~~~bash
CID="$(docker compose --profile incident ps -a -q crashy)"
docker inspect "$CID" --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}'
~~~

PowerShell:

~~~powershell
$cid = docker compose --profile incident ps -a -q crashy
docker inspect $cid --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}'
~~~

Kết quả dự kiến có:

- `ExitCode=42` sau một lần lỗi đã được ghi nhận.
- `OOMKilled=false`, vì demo chủ động `exit 42` chứ không bị OOM.
- `RestartCount` tăng khi Engine tự restart container theo policy.

Đừng yêu cầu đúng một số `RestartCount` trong mọi snapshot: lần chạy có thể đang ở giữa vòng restart, và ngữ nghĩa giới hạn/lịch chạy còn phụ thuộc Engine. **Xu hướng tăng của bộ đếm cùng log lặp là bằng chứng**.

### 8.3. Nguyên nhân và hướng xử lý đúng

Trong bài lab, nguyên nhân gốc là command **luôn exit 42**. Thay `restart: "on-failure:3"` bằng `restart: always` không làm code hết exit 42, mà có thể tạo vòng lặp không giới hạn.

Trong ứng dụng thật, hãy tìm **lỗi đầu tiên trước thời điểm tiến trình thoát**, ví dụ exception, không tìm thấy executable, cấu hình sai, dữ liệu không hợp lệ hoặc quyền filesystem.

Khi điều tra đủ, dừng riêng service demo:

~~~bash
docker compose --profile incident stop crashy
~~~

Sau đó xóa container demo khi không còn cần:

~~~bash
docker compose --profile incident rm -f crashy
~~~

Các lệnh trên chỉ nhằm service `crashy`; không xóa named volume PostgreSQL.

## 9. Sự cố B: Container `unhealthy` nhưng không restart

### 9.1. Chạy riêng service có healthcheck cố ý sai

~~~bash
docker compose --profile incident up -d unhealthy
docker compose --profile incident ps -a unhealthy
docker compose --profile incident logs --timestamps --tail=30 unhealthy
~~~

Ở đây:

- Python HTTP server thực sự lắng nghe cổng **8001**.
- Healthcheck lại cố mở `http://127.0.0.1:9999/` **bên trong chính container đó**.
- Vì cổng 9999 không có ứng dụng lắng nghe trong demo, probe thất bại, sức khỏe có thể thành `unhealthy`.
- Tiến trình HTTP server **vẫn chạy** và policy `unless-stopped` không phải công tắc tự restart khi unhealthy.

### 9.2. Đọc health và restart count

Bash/Zsh:

~~~bash
CID="$(docker compose --profile incident ps -a -q unhealthy)"
docker inspect "$CID" --format 'status={{.State.Status}} restarts={{.RestartCount}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}'
docker inspect "$CID" --format '{{json .State.Health}}'
~~~

PowerShell thay `CID` bằng `$cid` như các ví dụ trước.

Sau khi đủ chu kỳ kiểm tra, kỳ vọng:

~~~text
status=running restarts=0 health=unhealthy
~~~

Đây là **kết quả minh họa phụ thuộc thời điểm**, không phải output đã chạy thật. `State.Health.Log` sẽ cho bạn dấu vết lệnh probe thất bại.

### 9.3. Xác nhận ứng dụng vẫn sống

Dùng lệnh chạy **bên trong container**:

~~~bash
docker compose --profile incident exec unhealthy python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8001/', timeout=2).status)"
~~~

Kết quả kỳ vọng **200**. Điều đó chứng minh Python server thực sự phản hồi, còn healthcheck thất bại vì **sai cổng 9999**, không phải vì process đã chết.

### 9.4. Sửa nguyên nhân thay vì tăng retries

Cách sửa đúng là thay URL trong `healthcheck.test` từ `9999` thành `8001`, rồi áp dụng lại cấu hình:

~~~bash
docker compose --profile incident config --quiet
docker compose --profile incident up -d --force-recreate unhealthy
docker compose --profile incident ps -a unhealthy
~~~

Đợi một vài chu kỳ healthcheck và kiểm tra lại. `--force-recreate` được sử dụng ở đây để thí nghiệm rõ container nhận cấu hình healthcheck mới; trong quy trình bình thường, `docker compose up -d` có thể tự phát hiện thay đổi và recreate khi cần.

**Không tăng `retries: 3` thành 30** để “sửa” URL sai. Nó chỉ khiến trạng thái `unhealthy` xuất hiện muộn hơn, không biến cổng 9999 thành 8001.

## 10. Sự cố C: Database ngừng nhưng API không nên crash loop

### 10.1. Quan sát khi DB còn khỏe

~~~bash
docker compose ps
curl -i http://127.0.0.1:8085/live
curl -i http://127.0.0.1:8085/ready
~~~

Với stack đã khởi tạo đúng, hai endpoint trả 200. Nếu bạn thay `API_PORT`, dùng cổng host tương ứng thay 8085.

### 10.2. Chủ động dừng DB của **bài lab**

Chỉ thực hiện trên stack demo riêng:

~~~bash
docker compose stop db
docker compose ps -a
curl -i http://127.0.0.1:8085/live
curl -i http://127.0.0.1:8085/ready
~~~

Kết quả có cơ sở kỳ vọng:

| Kiểm tra | Khi DB đã dừng |
| --- | --- |
| `api` vẫn `running` | Có, nếu không có lỗi độc lập |
| `/live` | **200** vì HTTP server vẫn hoạt động |
| `/ready` | **503** vì không kết nối được TCP đến DB |
| API tự crash/restart chỉ do DB dừng? | **Không** trong code mẫu |

`depends_on.condition: service_healthy` đã phục vụ **khởi động ban đầu**, không chặn API tiếp tục chạy khi DB bị dừng sau đó.

### 10.3. Khởi động lại DB, kiểm tra phục hồi

~~~bash
docker compose start db
docker compose ps
curl -i http://127.0.0.1:8085/ready
~~~

Sau khi PostgreSQL thực sự sẵn sàng, `/ready` trở lại 200. API không cần restart chỉ để nhận kết nối TCP mới.

Trong ứng dụng thật, connection pool cần phát hiện kết nối cũ hỏng và có cơ chế reconnect, timeout, backoff và xử lý transaction phù hợp. Ví dụ `socket.create_connection` chỉ minh họa kiểm tra availability, không mô phỏng toàn bộ connection pool.

## 11. Đọc exit code đúng: tránh chẩn đoán sai từ một con số

| Dấu hiệu | Ý nghĩa có thể xảy ra | Bằng chứng bổ sung cần tìm |
| --- | --- | --- |
| `ExitCode=0` | Tiến trình kết thúc bình thường | Job có cần chạy lâu không? Policy `always` có khiến chạy lại không? |
| `ExitCode=1` | Lỗi chung do ứng dụng hoặc command | Exception và dòng lỗi đầu tiên trong logs |
| `ExitCode=42` | Mã được ứng dụng/demo chọn | Xem chương trình hoặc log, không suy nghĩa hệ thống cố định |
| `ExitCode=126` | Lệnh tồn tại nhưng không thể thực thi trong nhiều shell/runtime | Quyền execute, interpreter, mount `noexec` |
| `ExitCode=127` | Lệnh không tìm thấy trong nhiều shell/runtime | `ENTRYPOINT`, `CMD`, PATH, package thiếu |
| `ExitCode=137` | Tiến trình bị SIGKILL trong ngữ cảnh Linux thông thường | `OOMKilled`, memory limits, kernel/daemon events, manual kill |
| `ExitCode=143` | Tiến trình nhận SIGTERM trong ngữ cảnh Linux thông thường | Có deploy/restart/stop chủ động không? |
| `OOMKilled=true` | Docker ghi nhận out-of-memory kill | `docker stats`, memory limit, OOM events, đồ thị memory |

**Không kết luận “ExitCode 137 = OOM” chỉ từ mã 137.** SIGKILL có thể đến từ những nguyên nhân khác. Ngược lại, `OOMKilled=true` là bằng chứng mạnh cần điều tra memory pressure và container limits.

### 11.1. Kiểm tra tài nguyên

~~~bash
docker stats --no-stream
docker compose ps -a
~~~

`docker stats --no-stream` phản ánh thời điểm lấy mẫu, không phải lịch sử toàn bộ đợt OOM. Nếu nghi OOM, kết hợp lịch sử metrics/monitoring, `docker inspect`, sự kiện daemon/kernels ở môi trường có quyền phù hợp.

### 11.2. Kiểm tra log theo timestamp

~~~bash
docker compose logs --timestamps --tail=200 api
docker compose logs --timestamps --tail=200 db
~~~

So sánh:

1. DB có thông báo init/ready lúc nào?
2. API bắt đầu và thoát lúc nào?
3. Lỗi đầu tiên xuất hiện trước hay sau healthcheck?
4. Có người chạy `docker compose restart`, `up --force-recreate`, đổi image hay secret không?

Sắp xếp dấu vết theo thời gian giúp phân biệt **lỗi gốc** với các lỗi phụ xuất hiện khi dependency đã ngừng.

### 11.3. Không thấy log không có nghĩa không có lỗi

Một container có thể dừng trước khi ứng dụng kịp ghi stdout/stderr, hoặc log bị giới hạn/định tuyến sang logging driver khác. Khi đó kiểm tra `.State.Error`, `ExitCode`, cấu hình `Entrypoint/Cmd`, image/architecture, Docker daemon events và logs của Engine theo quyền được phép.

## 12. Điều tra nguyên nhân trước khi thay `retry`: bảng quyết định

| Triệu chứng | Giả thuyết ưu tiên | Bằng chứng cần kiểm tra | Cách xử lý có nguyên nhân |
| --- | --- | --- | --- |
| Lặp `Restarting (1)` | Ứng dụng crash ngay sau khởi động | `ExitCode`, traceback, config | Sửa exception/entrypoint, kiểm tra cấu hình |
| `unhealthy` nhưng `RestartCount=0` | Probe sai URL/port/command hoặc ứng dụng chưa ready | `State.Health.Log`, gọi endpoint bằng `exec` | Sửa test, timeout hoặc logic readiness |
| `curl: not found` trong healthcheck | Image tối giản không có curl | Health log, kiểm tra binary trong image | Dùng công cụ sẵn có hoặc đóng gói probe đúng |
| DB chưa ready nên API lỗi | Race lúc startup hoặc app thiếu retry | DB logs, readiness, `depends_on` | Thêm healthcheck phù hợp và reconnect có giới hạn |
| DB healthy nhưng app báo authentication failed | Secret/credential sai | App logs, DB auth log, secret mapping | Sửa credential/quyền; không tăng retry |
| `ExitCode=137` và `OOMKilled=true` | Memory pressure hoặc memory limit quá thấp | Metrics memory, limits, OOM evidence | Sửa memory leak/limit/workload có cơ sở |
| `Permission denied` khi tạo file | UID/GID, read-only volume, SELinux | `id`, `.Mounts`, file ownership | Sửa quyền/mount mục tiêu thay vì `privileged` |
| `exec format error` khi start | Image sai kiến trúc hoặc executable format | Image OS/ARCH và host/builder | Build/pull đúng platform |
| Host port already allocated | Trùng `ports` trên host | `docker compose ps`, port binding | Chọn port khác hoặc tránh publish |
| RestartCount tăng khi deploy | PID 1 thoát trong quá trình cập nhật, có policy | Events, release timeline, logs | Phân biệt thao tác deploy với lỗi vận hành |
| `Exited (0)` cho service chạy lâu dài | Command chỉ chạy tác vụ rồi thoát | Entrypoint/Cmd, intent của service | Dùng command phục vụ lâu dài hoặc chuyển thành job |
| Healthy quá sớm nhưng request nghiệp vụ lỗi | Probe quá nông | Integration test, dependency auth/schema | Cải thiện readiness và test nghiệp vụ |
| Startup lâu, `starting`/`unhealthy` trước khi ready | Khởi tạo/migration hợp lệ nhưng chậm hoặc bị treo | Thời gian init và probe logs | Đo rồi điều chỉnh `start_period`/timeout, không tăng mù |
| Container vẫn chạy nhưng CPU cao | Busy retry loop trong ứng dụng | CPU metrics, logs liên tục | Thêm backoff, deadline, giới hạn concurrency |
| DB mất sau `down -v` | Volume đã bị xóa, không liên quan healthcheck | `docker volume ls`, logs init | Restore backup; bảo vệ volume và cleanup |

### Quy trình điều tra từng bước

~~~text
1. Xác định service và thời điểm lỗi
                   │
                   ▼
2. docker compose ps -a → exited/restarting/running/unhealthy?
                   │
                   ▼
3. docker inspect → ExitCode / RestartCount / OOMKilled / Health.Log
                   │
                   ▼
4. docker compose logs --timestamps → lỗi đầu tiên
                   │
                   ▼
5. Kiểm tra config, secret, image, mounts, DNS, ports, dependencies
                   │
                   ▼
6. Tái hiện trong môi trường cô lập và kiểm tra giả thuyết
                   │
                   ▼
7. Sửa nguyên nhân; chỉ chỉnh retry/timeout nếu có bằng chứng lỗi tạm thời
                   │
                   ▼
8. Kiểm chứng không tái phát qua các lần chạy và deployment
~~~

Đây là chuỗi điều tra ngắn gọn nhưng có tính phân lớp: **mỗi quan sát dẫn đến một kiểm tra riêng**, không đổi nhiều tham số cùng lúc.

## 13. Thiết kế retry đúng chỗ: timeout, backoff, jitter và ngân sách thử

Một retry tốt thường có các tính chất:

1. **Giới hạn thời gian cho mỗi lần thử**: không treo vô hạn khi kết nối TCP, DNS hoặc request bị chậm.
2. **Giới hạn tổng số lần hoặc deadline**: không chiếm tài nguyên mãi mãi.
3. **Backoff**: tăng thời gian chờ giữa các lần thử để tránh đánh dồn upstream.
4. **Jitter**: giảm việc hàng trăm replicas đồng thời retry vào đúng một nhịp.
5. **Phân loại lỗi**: retry những lỗi có cơ sở tạm thời; dừng sớm khi credential/schema/config không hợp lệ.
6. **Idempotency**: tránh gửi lại tác vụ ghi dữ liệu một cách gây trùng lặp.
7. **Quan sát được**: ghi số lần retry, nguyên nhân và thời gian chờ với giới hạn log.

### 13.1. Ví dụ Python retry TCP có giới hạn

Mẫu sau minh họa một **bước chờ DB lúc startup** nếu nghiệp vụ thật sự cần kết nối trước khi bắt đầu xử lý. Nó không phải phần bắt buộc của API lab ở mục 7.

~~~python
import os
import random
import socket
import time

host = os.environ.get("DB_HOST", "db")
port = int(os.environ.get("DB_PORT", "5432"))

max_attempts = 5

for attempt in range(max_attempts):
    try:
        with socket.create_connection((host, port), timeout=2.0):
            print("TCP connection established")
        break
    except (OSError, TimeoutError) as exc:
        if attempt == max_attempts - 1:
            raise RuntimeError("DB unavailable after bounded retries") from exc

        base_delay = min(0.5 * (2 ** attempt), 8.0)
        delay = base_delay + random.uniform(0.0, 0.25)
        print(f"Retrying in {delay:.2f}s; attempt={attempt + 1}")
        time.sleep(delay)
~~~

Ưu điểm: có timeout, số lần thử tối đa và jitter nhỏ. Giới hạn: nó chỉ xác nhận TCP; để dùng với PostgreSQL thật, cần phân biệt authentication, TLS, SQL readiness và những lỗi không nên retry.

### 13.2. Không tăng retry mù quáng

Ví dụ, healthcheck:

~~~yaml
retries: 30
interval: 5s
~~~

có thể làm container bị lỗi liên tục nhưng phải qua nhiều probe hơn mới chuyển thành unhealthy. Nếu API luôn trả 500 do biến môi trường sai, thời gian phát hiện lỗi tăng lên mà chất lượng phục vụ không cải thiện.

Ngược lại, nếu một ứng dụng hợp lệ cần 60 giây để migration hoặc warm-up trên CI nhưng healthcheck đánh unhealthy sau vài giây, **đo thời gian startup trước**, rồi lựa chọn `start_period`/`timeout`/`retries` hợp lý. Không có một bộ số mặc định tối ưu cho mọi loại workload.

### 13.3. Tránh “thundering herd”

Khi PostgreSQL hoặc service upstream hồi phục sau sự cố, nhiều API/worker có thể đồng thời retry. Nếu mọi container cứ đúng 1 giây thử lại, upstream có thể tiếp tục bị quá tải. Backoff có jitter và giới hạn concurrency giúp hệ thống hồi phục ổn định hơn.

Các lỗi ghi dữ liệu cần thêm **idempotency key**, kiểm soát transaction và xử lý duplicate. Restart policy của Docker không giải quyết độ an toàn của thao tác nghiệp vụ.

## 14. Trong CI: biến phép kiểm tra thành bằng chứng có thể lặp lại

Một pipeline kiểm thử tích hợp nên phân biệt:

- **Compose config hợp lệ?**
- **Container tạo được và image chạy đúng?**
- **Service healthy sau startup?**
- **API thật sự ready và gọi DB được?**
- **Khi dependency tạm dừng, API có hành vi đúng thiết kế?**
- **Khi tiến trình lỗi cố định, pipeline có phát hiện nguyên nhân thay vì retry mãi?**

### 14.1. Quy trình kiểm thử gợi ý

1. Checkout đúng commit và kiểm tra Docker/Compose version.
2. Cấp secret bằng cơ chế CI theo project/job, tránh commit mật khẩu.
3. Đặt project name riêng cho job và chọn host port không xung đột; với runner chia sẻ, tốt hơn là test qua network nội bộ nếu không cần host port.
4. Chạy `docker compose config --quiet` với đúng tham số của lần `up`.
5. Build image; chạy stack; chờ health có giới hạn thời gian.
6. Kiểm tra `/live` và `/ready`, và nếu cần thực hiện SQL thật để kiểm chứng DB.
7. Khi test thất bại, lưu `ps -a`, `logs --timestamps`, exit code, health log và dữ liệu chẩn đoán không chứa secret.
8. Dọn container/network của đúng project, bảo vệ volume chứa dữ liệu cần giữ; xóa dữ liệu test dùng một lần chỉ khi chủ động.

### 14.2. Ví dụ các lệnh CI trên runner có Docker sẵn

Giả sử job đã được đặt working directory vào project, cung cấp file secret, và chỉ có một job dùng cổng host 8085:

~~~bash
docker compose config --quiet
docker compose build api
docker compose up -d --wait --wait-timeout 90
docker compose ps -a
curl -fsS http://127.0.0.1:8085/live
curl -fsS http://127.0.0.1:8085/ready
~~~

`--wait` và `--wait-timeout` cần phiên bản Compose plugin hỗ trợ. Nếu không hỗ trợ, hãy thay bằng polling có deadline. Nếu job thất bại, thu thập:

~~~bash
docker compose ps -a
docker compose logs --timestamps --tail=150
~~~

Và inspect từng container cần điều tra, tránh in toàn bộ biến môi trường có bí mật. Với runner dùng chung Engine, project name khác nhau **không tự tách host port**; cần quản lý cổng hoặc không publish cổng khi test từ container cùng network.

### 14.3. Đặt ngưỡng và kịch bản chấp nhận hợp lý

| Bài kiểm tra | Điều kiện đạt |
| --- | --- |
| Startup bình thường | DB và API khỏe trong deadline đã đo/đặt |
| API availability | `/live` trả 200 khi tiến trình bình thường |
| Dependency readiness | `/ready` trả 200 khi DB sẵn sàng |
| Tạm dừng DB có kiểm soát | `/live` còn phản hồi, `/ready` chuyển sang 503 |
| DB phục hồi | `/ready` trở lại 200 mà API không buộc phải restart |
| Crash cố định trong profile incident | Exit code/log và restart count phản ánh failure; không có vòng restart vô hạn vì demo giới hạn policy |
| Healthcheck sai trong profile incident | Container có thể `running + unhealthy` mà không tự restart; sửa test khiến health hồi phục |
| Cleanup | Không xóa nhầm volume/các project khác |

Bài test khởi động lại trong CI nên chạy trên **môi trường cô lập** và không cố ý kill hay OOM các service dùng chung. Các profile demo giúp tách bài thử lỗi khỏi stack nghiệp vụ.

## 15. Checklist trước khi thay retry hoặc restart policy

| Câu hỏi | Bằng chứng hoặc quyết định |
| --- | --- |
| Container có thực sự tự restart không? | `.RestartCount` tăng và log/exit code lặp |
| Hay chỉ là healthcheck unhealthy? | `.State.Health.Status` và `Health.Log` |
| Exit code nào, có OOM không? | `ExitCode`, `OOMKilled`, metrics |
| Tiến trình PID 1 là gì? | Dockerfile `CMD/ENTRYPOINT`, Compose `command/entrypoint` |
| Lỗi đầu tiên trong logs là gì? | Log kèm timestamp trước exit |
| Image/platform có phù hợp? | Inspect image, Engine architecture, lỗi exec format |
| Secret/config có tồn tại và hợp lệ? | Kiểm tra đường dẫn, quyền, key; không log giá trị bí mật |
| Volume có ghi được không? | `.Mounts`, UID/GID, permission, PostgreSQL logs |
| Dependency có ready không? | `pg_isready`, network/DNS, test xác thực/SQL cần thiết |
| Healthcheck đang kiểm tra đúng endpoint? | Test nội bộ container và `Health.Log` |
| Startup thật sự cần bao lâu? | Đo trước khi chỉnh `start_period` |
| Retry đang ở lớp nào? | Healthcheck, Engine policy hay app? |
| Đây có phải lỗi tạm thời không? | Evidence về thời gian/tần suất/phục hồi |
| Có timeout, backoff và retry budget? | Tránh retry vô hạn gây tải |
| Thao tác ghi có an toàn khi retry? | Idempotency và transaction |
| Việc đổi policy có che lỗi không? | So sánh trước/sau trên cùng kịch bản |
| Đã thử phục hồi sau khi sửa? | Startup, loss/recovery, health, integration test |
| Có kế hoạch giám sát và cảnh báo không? | Metrics, log, restart count, unhealthy duration |

Checklist giúp thay đổi từ kiểu “service lỗi thì tăng retry” sang kiểu **đo, phân loại, sửa nguyên nhân và xác nhận phục hồi**.

## 16. Câu hỏi tự kiểm tra và bài tập

**Bài 1 — Phân biệt hai trạng thái.** `docker compose ps` hiển thị container `api` đang `Up (unhealthy)`, nhưng `RestartCount=0`. Có được gọi đây là restart loop không? Cần đọc thêm trường inspect nào?

**Bài 2 — Ba cơ chế retry.** Trình bày khác nhau giữa `healthcheck.retries: 5`, `restart: "on-failure:5"` và retry kết nối DB trong code ứng dụng. Cơ chế nào tự thử lại request SQL của ứng dụng?

**Bài 3 — Exit code.** Container có `ExitCode=137`. Vì sao không thể kết luận ngay OOM? Cần kiểm tra gì để tăng độ tin cậy?

**Bài 4 — Probe sai.** Ứng dụng đang nghe cổng 8001, healthcheck gọi 9999. Tăng `retries` từ 3 lên 20 sẽ thay đổi triệu chứng gì và không giải quyết điều gì?

**Bài 5 — Thực hành crash.** Bật profile `incident` chỉ cho `crashy`, đọc logs timestamp, `ExitCode` và `RestartCount` qua nhiều lần quan sát. Chứng minh đây là tiến trình exit và restart, không phải healthcheck.

**Bài 6 — Thực hành unhealthy.** Bật `unhealthy`, inspect `State.Health.Log` rồi gọi HTTP ở cổng 8001 từ bên trong container. Vì sao HTTP thành công nhưng Docker vẫn đánh dấu unhealthy?

**Bài 7 — Sửa healthcheck.** Chỉnh healthcheck của `unhealthy` thành cổng 8001, tạo lại container và chờ trạng thái healthy. Tại sao đây là sửa nguyên nhân còn tăng retries chỉ trì hoãn tín hiệu lỗi?

**Bài 8 — Dependency recovery.** Khởi động API/DB demo; dừng DB, so sánh `/live` và `/ready`, rồi khởi động DB lại. Điều đó nói gì về vai trò của `depends_on` và readiness?

**Bài 9 — Mật khẩu sai.** API báo authentication failed liên tục nhưng TCP kết nối DB thành công và `pg_isready` healthy. Bạn sẽ tăng retry, restart DB hay kiểm tra credential và đường đi của secret trước? Vì sao?

**Bài 10 — Startup chậm có lý do.** Ứng dụng cần 45–60 giây để warm-up trên CI, không có lỗi chức năng. Hãy đề xuất cách đo thời gian, dùng `start_period` hợp lý và xác minh rằng startup thực sự tiến triển thay vì treo.

**Bài 11 — OOM.** Worker bị kill khi xử lý dữ liệu lớn. Hãy nêu cách lấy `OOMKilled`, metrics, kiểm tra memory limit và điều chỉnh batch/memory; vì sao `restart: always` đơn thuần không chữa memory leak?

**Bài 12 — RestartCount=0 sau deploy.** Vì sao container mới sau `up --force-recreate` có thể báo `RestartCount=0` dù service từng được tạo lại rất nhiều lần? Cần đối chiếu thông tin gì để biết lịch sử thay container?

**Bài 13 — CI.** Thiết kế một pipeline có deadline cho healthchecks, integration test, logging khi lỗi và cleanup theo project. Làm sao tránh để hai job đồng thời bind cổng host 8085 hoặc dùng nhầm named volume?

**Bài 14 — Retry và idempotency.** Client gửi một request ghi dữ liệu rồi timeout không rõ server đã commit hay chưa. Vì sao retry vô điều kiện có thể tạo dữ liệu trùng? Đề xuất idempotency key hoặc transaction phù hợp.

**Bài 15 — Triage.** Chọn một trường hợp bất kỳ trong bảng mục 12 và lập chuỗi bằng chứng từ `ps -a`, `logs`, `inspect` đến root cause; chỉ ra rõ bước nào cần hoàn tất **trước khi tăng `retries`**.

**Tiêu chí hoàn thành:** Bạn phân biệt được restart loop thực sự với unhealthy, thu thập được `ExitCode/OOMKilled/RestartCount/Health.Log`, lý giải được sự khác nhau giữa ba lớp retry, thực hiện đúng bài lab có giới hạn, và đề xuất giải pháp dựa trên bằng chứng thay vì tăng số lần thử một cách mù quáng.

## Kết luận

Trong Docker Compose, **`healthcheck.retries`, `restart` policy và retry trong ứng dụng không thay thế nhau**. Một container có thể `unhealthy` nhưng vẫn chạy; một tiến trình có thể crash loop dù không có healthcheck; một API có thể vẫn sống và sẵn sàng phục hồi khi DB tạm mất. Cách xử lý đáng tin cậy là **đọc trạng thái và exit code, kiểm tra log có timestamp, đối chiếu bộ đếm restart/OOM và lịch sử healthcheck, rồi xác định lỗi gốc**. Chỉ khi hiểu được thời gian startup và loại lỗi tạm thời mới điều chỉnh `start_period`, `retries`, timeout hoặc restart policy. Kết hợp kiểm tra readiness, backoff có giới hạn, secrets, mạng nội bộ, volume bền vững và test phục hồi giúp stack phát triển/CI có thể tái tạo, quan sát và vận hành an toàn hơn.
