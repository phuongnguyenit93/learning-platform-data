# Theo dõi trạng thái, nhật ký và sự kiện của các service

## 1. Vì sao vận hành Compose phải nhìn đồng thời trạng thái, log và sự kiện?

Một hệ thống Docker Compose có thể gồm `web`, `api`, `db` và `worker`. Lệnh `docker compose up -d` trả về thành công **không đồng nghĩa** toàn bộ ứng dụng sẵn sàng nhận traffic hoặc đang xử lý nghiệp vụ đúng. Một service có thể ở trạng thái `running` nhưng liên tục trả HTTP 500; một container khác đã `exited` sau lỗi cấu hình; database còn đang khởi tạo; hoặc một healthcheck đánh dấu `unhealthy` dù process chính vẫn sống.

Để điều tra, cần ba nguồn tín hiệu bổ sung cho nhau:

1. **Trạng thái (state):** Hiện service/container đang `running`, `exited`, `restarting`, `healthy` hay `unhealthy`? Container được tạo từ image nào, thuộc project nào, exit code và restart count ra sao?
2. **Nhật ký (logs):** Process/container đã ghi những gì vào stdout/stderr, khi nào và liên quan tới request/thao tác nào? Có thông báo lỗi khởi động, timeout, permission hoặc dependency không?
3. **Sự kiện (events):** Docker Engine/Compose ghi nhận các chuyển trạng thái như `create`, `start`, `stop`, `die`, `destroy` hay cập nhật health vào thời điểm nào? Có một lần recreate/restart hoặc OOM liên quan tới sự cố không?

Ba loại thông tin trả lời **những câu hỏi khác nhau**. Ví dụ thấy `ExitCode=137` chưa đủ để kết luận memory OOM; cần đối chiếu `OOMKilled`, sự kiện, logs và resource telemetry. Tương tự, một log “server started” không chứng minh service vẫn hoạt động 30 phút sau.

```mermaid
flowchart LR
    Project["Compose project\nweb, api, db"] --> State["Trạng thái hiện tại\ncompose ps / inspect"]
    Project --> Logs["Dòng log của ứng dụng\ncompose logs"]
    Project --> Events["Chuyển đổi vòng đời\ncompose events"]
    State --> Timeline["Dòng thời gian sự cố"]
    Logs --> Timeline
    Events --> Timeline
    Timeline --> Decision["Phân tích nguyên nhân\nvà xác minh phục hồi"]
```

Bài thuộc chương **Vận hành Compose** trong module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Kiến thức này nối Docker Engine, container lifecycle, network, volume, resource limits, Dockerfile/BuildKit và Docker Compose thành một quy trình **quan sát, chẩn đoán và khắc phục có bằng chứng**.

Sau bài học, bạn có thể:

1. Dùng `docker compose ls`, `ps`, `logs` và `events` để quan sát đúng Compose project và service.
2. Phân biệt **service** với **container instance/replica**, tránh dùng container ID cũ sau recreate.
3. Đọc `State.Status`, `State.ExitCode`, `State.OOMKilled`, `RestartCount` và `State.Health` khi có healthcheck.
4. Theo dõi log mới, giới hạn theo thời gian, service và số dòng; hiểu stdout/stderr, timestamps, logging driver và retention.
5. Theo dõi event stream, lọc sự kiện theo project label và ghép thành timeline với logs/state.
6. Tạo lab có HTTP service, healthcheck và structured logs; quan sát trạng thái `healthy → unhealthy → healthy` có kiểm soát.
7. Phân tích restart, recreate, crash và khác biệt giữa Docker events với application logs.
8. Lập runbook xử lý sự cố và checklist giám sát an toàn, không xóa volume/container production tùy tiện.

> **Phạm vi:** Lệnh minh họa dùng Docker Compose v2 (`docker compose`), Docker Engine cho Linux containers và terminal POSIX. Tùy Compose/Engine version, định dạng output và cờ bổ sung có thể khác. Các lab chỉ chạy trong Docker host được phép, không dùng production service hoặc dữ liệu nhạy cảm để mô phỏng lỗi.

## 2. Nắm đúng ngữ cảnh: project, service và container instance

Docker Compose quản lý một **project** gồm một hoặc nhiều **services**. Một service là cấu hình logic trong `compose.yaml`, còn container là một **instance được tạo** theo cấu hình đó. Khi Compose recreate hoặc scale service, ID và tên container thực tế có thể thay đổi.

### 2.1. Ví dụ tổ chức

```yaml
name: checkout-lab

services:
  web:
    image: nginx:alpine

  worker:
    image: alpine:3.21
    command: ["sh", "-c", "sleep 3600"]
```

Ở đây:

- `checkout-lab` là Compose project name trong ví dụ.
- `web` và `worker` là **service names**.
- Compose có thể tạo container names mang project/service/index, nhưng đừng lưu cứng chúng trong ứng dụng.
- Khi `web` có nhiều replicas, **một service** có thể tương ứng **nhiều container IDs**.
- Một service đổi image/command có thể được recreate: container cũ bị thay bằng container mới, dù tên service vẫn là `web`.

### 2.2. Đầu tiên phải xác nhận đúng Docker context và project

```bash
docker context ls
docker compose version
docker compose ls
docker compose config --services
docker compose ps
```

Ý nghĩa:

| Lệnh | Câu hỏi được trả lời |
| --- | --- |
| `docker context ls` | Docker CLI đang chọn local/remote daemon nào? |
| `docker compose version` | CLI plugin Compose đang dùng phiên bản nào? |
| `docker compose ls` | Daemon đang có những Compose projects nào được nhận diện? |
| `docker compose config --services` | File Compose hiện tại khai báo những tên service nào? |
| `docker compose ps` | Container instances của **project hiện tại** đang ở trạng thái nào? |

Project name có thể đến từ `name:`, `-p`, environment hoặc tên thư mục theo quy tắc ưu tiên Compose. **Hai thư mục cùng có file `compose.yaml` không nhất thiết thuộc cùng project.**

Nếu dùng tham số:

```bash
docker compose -f compose.yaml -p checkout-lab ps
```

thì phải dùng **cùng file/project context** cho `logs`, `events`, `exec` và những thao tác khác. Không điều tra nhầm một service cùng tên nhưng thuộc project khác.

### 2.3. Service name ổn định hơn container ID

```bash
docker compose ps -q web
docker compose ps --all
```

`docker compose ps -q web` trả ID container của service `web` trong project hiện tại; khi scale có thể có **nhiều ID**. Dùng ID thực tế để inspect instance cụ thể; không suy từ tên `web` rằng luôn có đúng một instance.

**Ví dụ output minh họa** của `docker compose ps`:

```text
NAME                   IMAGE          SERVICE   STATUS
checkout-lab-web-1     nginx:alpine   web       Up 2 minutes
checkout-lab-worker-1  alpine:3.21    worker    Up 2 minutes
```

Cột/định dạng thay đổi theo Compose version và terminal width. `Up` chỉ mô tả process/container lifecycle; nó không xác nhận HTTP endpoint hoặc công việc nghiệp vụ thành công.

### 2.4. Compose labels giúp lọc đúng phạm vi

Docker Compose gắn các labels chuẩn cho container, thường gồm:

```text
com.docker.compose.project=checkout-lab
com.docker.compose.service=web
```

Các labels này giúp lọc Docker events/containers theo **project** thay vì xem lẫn mọi container của host. Có thể đối chiếu bằng:

```bash
# Dùng tên/ID container thực tế, không phải literal placeholder.
docker inspect --format '{{json .Config.Labels}}' TEN_CONTAINER_ID
```

Đừng chỉnh labels bằng tay trên container rồi mong Compose coi chúng như một service được quản lý đúng. Dùng Compose để tạo lifecycle và labels phù hợp.

## 3. Quan sát trạng thái service bằng `ps` và Docker inspect

### 3.1. Các trạng thái thường gặp

| Trạng thái hoặc tín hiệu | Diễn giải | Điều chưa thể kết luận |
| --- | --- | --- |
| `created` | Container object đã được tạo | Process đã bắt đầu hay chưa |
| `running` / `Up` | Process chính/container đang chạy | App đã ready/đạt SLO |
| `exited` | Process chính đã kết thúc | Chắc chắn là lỗi; one-off job có thể exit 0 |
| `restarting` | Restart policy/runtime đang thử khởi động lại | Lỗi sẽ tự khỏi hoặc restart an toàn |
| `paused` | Process bị tạm dừng | App vẫn đáp ứng request |
| `dead` / `removing` | Trạng thái lifecycle bất thường/đang xóa | Có thể truy cập logs sau khi xóa |
| `healthy` | Healthcheck gần đây thành công theo quy tắc được cấu hình | Mọi endpoint/dependency đều đạt chất lượng |
| `unhealthy` | Healthcheck thất bại đủ lần theo policy | Process chắc chắn đã chết |
| `starting` (health) | Healthcheck đang trong pha khởi đầu | Service đã ready |

Docker `State.Status` mô tả **lifecycle**; `State.Health.Status` (nếu có) mô tả **healthcheck**. Một container có thể vừa `running` vừa `unhealthy`.

### 3.2. Xem cả container đã thoát

```bash
docker compose ps
docker compose ps --all
docker compose ps -q web
```

Một số output `ps` mặc định tập trung vào container đang hoạt động; dùng `--all` để tránh bỏ sót service đã `exited`. Lệnh `docker compose ps --format json` có thể hỗ trợ kết quả máy đọc được trên các Compose version hiện đại, nhưng cấu trúc JSON/output fields tùy phiên bản.

Ví dụ:

```bash
docker compose ps --all --format json
```

**Không đoán** service đã crash chỉ vì không xuất hiện trong bảng đầu tiên: kiểm tra `ps --all`, `compose config --services` và project/context.

### 3.3. Inspect instance: exit code, OOM, restart count

Lấy một ID thực tế từ `docker compose ps -q web` rồi dùng:

```bash
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}' \
  TEN_CONTAINER_ID
```

Trong đó:

- `Status`: trạng thái lifecycle hiện tại.
- `ExitCode`: mã thoát của lần chạy process được ghi nhận.
- `OOMKilled`: Docker Engine đánh dấu việc container bị kill do OOM khi có đủ thông tin.
- `RestartCount`: số lần restart được daemon ghi nhận cho **container instance này**.

**Cẩn trọng:** Exit code `137` thường liên quan SIGKILL, **không đủ chứng minh memory OOM**; cần xem `OOMKilled`, logs và kernel/cgroup events. `RestartCount` của container mới sau recreate không đại diện cho lịch sử cả đời service.

### 3.4. Healthcheck và quá trình chuyển trạng thái

Nếu image hoặc Compose khai báo `healthcheck`, inspect:

```bash
docker inspect --format \
  '{{json .State.Health}}' TEN_CONTAINER_ID
```

Khi có, trường health thường có `Status`, `FailingStreak` và một số bản ghi chạy gần đây trong `Log`, gồm thời gian, exit code và output của probe. Không nên để healthcheck **in credentials** trong output vì các giá trị đó có thể xuất hiện khi inspect.

Healthcheck khác với:

- **Liveness:** Process/service còn hoạt động ở mức nào?
- **Readiness:** Instance đã nên nhận traffic thật chưa?
- **SLO:** Latency/throughput/error rate có đạt yêu cầu người dùng không?

Docker healthcheck đơn giản **không tự cung cấp readiness routing hoàn chỉnh** hoặc sửa mọi lỗi dependency. Một HTTP `/health` trả 200 không chứng minh endpoint thanh toán đã xử lý đúng.

### 3.5. Restart policy và health không phải một thứ

```yaml
services:
  web:
    image: nginx:alpine
    restart: on-failure
```

`restart: on-failure` có thể yêu cầu runtime restart khi process chính thoát không thành công, tùy chính sách và môi trường. Trạng thái `unhealthy` **một mình** không khiến Docker Engine standalone tự restart container theo mọi restart policy. Không nhầm health failure với process exit.

Đối với các workload quan trọng, cần kết hợp health telemetry, retry, alert và cơ chế remediation đã được quản trị, không cho rằng thêm `restart: always` giải quyết được một app đang trả HTTP 500.

## 4. Đọc nhật ký với `docker compose logs`

### 4.1. Logs đến từ đâu?

Trong phần lớn setup Docker phổ biến, Docker capture **stdout/stderr** của process trong container và chuyển tới logging driver của daemon. `docker compose logs` tổng hợp các log có thể đọc từ containers thuộc Compose project/service, thêm ngữ cảnh service/replica cho người quan sát.

```mermaid
flowchart LR
    App["Ứng dụng\nstdout + stderr"] --> Runtime["Docker logging driver"]
    Runtime --> Compose["docker compose logs"]
    Runtime --> Collector["External log collector\nnếu được cấu hình"]
    Compose --> Human["Operator theo service"]
    Collector --> Query["Tìm kiếm theo timestamp,\nservice, request_id"]
```

Một số image/app **ghi log chỉ vào file bên trong container hoặc volume**, không đẩy ra stdout/stderr. Khi đó `docker compose logs` có thể không hiện các dòng file ấy; cần cấu hình ứng dụng forward logs hoặc dùng logging agent đọc đúng nguồn theo policy.

### 4.2. Xem log toàn project hoặc một service

```bash
docker compose logs
docker compose logs web
docker compose logs web worker
```

- Không nêu service: tập hợp các logs mà Compose có thể truy cập trong **project**.
- Nêu `web`: tập trung vào instance/replica của service `web`.
- Có thể nêu nhiều services nếu muốn đối chiếu dependency.
- Các container đang scale có thể tạo log xen kẽ; cần service/replica metadata để tránh lẫn.

### 4.3. Theo dõi liên tục và giới hạn số dòng

```bash
docker compose logs --follow web

docker compose logs --follow --tail=50 web

docker compose logs --tail=100 --timestamps web

docker compose logs --since=10m --timestamps web
```

`--follow` (hay `-f`) giữ luồng mở để theo dõi **log mới**; dừng xem bằng `Ctrl+C` thường chỉ ngừng lệnh CLI, **không dừng service/container**.

`--tail` giới hạn log lịch sử đầu luồng để tránh đổ hàng triệu dòng vào terminal. `--timestamps` thêm timestamp do hệ thống log thu thập; `--since` giúp tập trung khoảng thời gian gần sự cố. Các cờ time window/format hỗ trợ phụ thuộc phiên bản Compose; kiểm tra `docker compose logs --help` trong môi trường thật.

### 4.4. Dùng timestamp và mốc thời gian để ghép sự cố

Ví dụ log giả định:

```text
web-1  | 2026-11-30T10:01:02.125Z {"event":"startup","port":8000}
web-1  | 2026-11-30T10:01:18.742Z {"event":"request","path":"/","status":200,"request_id":"a1"}
web-1  | 2026-11-30T10:02:05.004Z {"event":"request","path":"/fail","status":500,"request_id":"a2"}
```

Cần phân biệt:

- Timestamp **log driver** khi ghi nhận stdout/stderr.
- Timestamp **ứng dụng** tự chèn vào JSON nếu có.
- Thời điểm **Docker event** hoặc client timeout ở một máy khác.

Các đồng hồ có thể lệch nếu các host không đồng bộ thời gian; nên dùng UTC/timestamp có timezone và NTP/chrony theo chính sách tổ chức. Không ghép sự kiện chỉ bằng các dòng xuất hiện cạnh nhau trong terminal — dùng timestamp và correlation IDs.

### 4.5. Logs không giống events hay metrics

| Nguồn | Mạnh nhất để trả lời | Không trực tiếp trả lời |
| --- | --- | --- |
| `docker compose logs` | Ứng dụng đã ghi lỗi/thông điệp gì? | Ai đã gửi request nếu app không log; CPU throttling chính xác |
| `docker compose ps` | Container/service hiện ở trạng thái nào? | Vì sao một request thất bại trước đó |
| `docker compose events` | Khi nào Docker/Compose xảy ra chuyển trạng thái? | Mọi lỗi nghiệp vụ trong app |
| `docker inspect` | Cấu hình/trạng thái **instance** hiện có | Toàn bộ lịch sử nếu container đã bị xóa |
| `docker stats`/cgroup | CPU, RAM, I/O, PIDs và resource pressure | Đường đi của một request cụ thể |
| Distributed tracing/metrics app | Request spans, p95/p99, error rate | Mặc nhiên đầy đủ Docker lifecycle |

Muốn xác định nguyên nhân, cần kết hợp thay vì thay thế nguồn nọ bằng nguồn kia.

### 4.6. Những sai lầm khi dùng logs

- Đọc `docker compose logs web` của **project sai** rồi kết luận không có traffic.
- Chỉ đọc 10 dòng gần nhất, bỏ qua lỗi trước đó 20 phút.
- Chạy `logs --follow` rồi đợi “nó tự kết thúc”; đây là **luồng theo dõi**, phải chủ động dừng.
- Copy log có token/cookie/request body vào ticket công khai.
- Dùng `docker logs TEN_CONTAINER_ID` của **container đã bị recreate/xóa**; log cũ có thể không còn trong daemon.
- Tự coi log không có lỗi là service healthy. Một app có thể chết trước khi flush log hoặc không ghi exception ra stdout/stderr.
- Cấu hình logging driver `none` hoặc driver/remote logging mà `docker logs` không đọc được như kỳ vọng rồi cho rằng app không tạo log.

## 5. Theo dõi sự kiện Compose và Docker Engine

**Event** là thông báo về **một thay đổi**, khác với snapshot trạng thái hiện tại. Lúc bạn mở `docker compose ps`, trạng thái `running` có thể đã kéo dài 30 phút; event stream giúp thấy **khi nào** container `start`, `die` hoặc health status thay đổi.

### 5.1. Lệnh theo dõi sự kiện của Compose project

Trong thư mục chứa `compose.yaml` của project:

```bash
docker compose events
```

Luồng này thường tiếp tục chạy để hiển thị các sự kiện mới. Dùng terminal riêng, sau đó thực hiện `docker compose up`/`restart`/`stop` từ terminal thứ hai để quan sát. Dừng theo dõi bằng `Ctrl+C`; thao tác này không tự dừng containers.

Nếu cần định dạng dễ đưa vào hệ thống phân tích:

```bash
docker compose events --json
```

Định dạng các trường như timestamp, service, container, action/attributes có thể khác theo Compose version. Đừng viết parser production phụ thuộc một định dạng output giả định mà chưa kiểm tra `docker compose events --help` và output thật.

### 5.2. Docker Engine events cho góc nhìn host-level

```bash
docker events --filter type=container
```

Lệnh này có thể xem events của **nhiều container trên daemon**, không chỉ Compose project đang cần điều tra. Trên host dùng chung, nên lọc theo Compose project label:

```bash
docker events \
  --filter type=container \
  --filter label=com.docker.compose.project=checkout-lab
```

Đây là ví dụ tên project `checkout-lab`. Đổi cho đúng project bạn sở hữu; không dùng filter rộng hoặc thu thập logs/sự kiện nhạy cảm từ project khác nếu không được phép.

Lọc theo thời gian cho điều tra gần đây:

```bash
docker events \
  --since 10m \
  --filter type=container \
  --filter label=com.docker.compose.project=checkout-lab
```

`--since 10m` là ví dụ time window gần đây trên Docker Engine hỗ trợ dạng duration. Docker event stream **không phải nhật ký audit bền vững vô hạn**: daemon giữ lịch sử ở mức giới hạn, sự kiện có thể mất sau restart, đứt kết nối hoặc khi bộ nhớ event bị ghi đè. Muốn phục vụ incident investigation dài hạn, cần collector lưu sự kiện ra hệ thống quan sát riêng.

### 5.3. Những loại event thường có ý nghĩa

| Event/action | Gợi ý diễn giải |
| --- | --- |
| `create` | Container object được tạo |
| `start` | Process/container được start |
| `die` | Process chính đã kết thúc |
| `stop` / `kill` | Container được yêu cầu dừng hoặc nhận signal |
| `destroy` | Container object bị xóa |
| `restart` | Runtime ghi nhận hành động restart ở điều kiện phù hợp |
| `health_status: healthy` | Probe/health state chuyển healthy khi được hỗ trợ |
| `health_status: unhealthy` | Probe/health state chuyển unhealthy khi được hỗ trợ |
| `oom` | Có OOM event được daemon phát hiện trong điều kiện hỗ trợ |

Tên action/thuộc tính và mức hỗ trợ phụ thuộc Docker Engine version và loại object. **Không giả định** một event `die` luôn là OOM hoặc một event `health_status: unhealthy` luôn làm container restart.

### 5.4. Events thiếu gì?

- Không tự chứa stack trace của ứng dụng.
- Không chứa mọi thay đổi state của một hàng đợi hay database.
- Không bảo đảm giữ đủ quá khứ như log store hoặc hệ thống audit.
- Không thay thế `docker inspect` để biết cấu hình container đang tồn tại.
- Không thay thế telemetry về CPU throttling, GC pause hay request latency.
- Không xác thực ai đã thay cấu hình deployment nếu không có audit trail của CI/CD/orchestrator.

### 5.5. Ghép state + logs + events theo timeline

Ví dụ giả định:

```text
10:00:00  Event start: web-1
10:00:02  Log: server listening on :8000
10:00:05  Event health_status: healthy
10:05:12  Log: database timeout on request R123
10:05:18  Event health_status: unhealthy
10:05:20  PS: web-1 running (unhealthy)
10:06:00  Operator sửa cấu hình upstream và recreate web
10:06:01  Event die/destroy (instance cũ), create/start (instance mới)
10:06:09  Event health_status: healthy
```

Từ timeline có thể kết luận: service mất health **trong khi process vẫn running**, rồi được recreate và phục hồi. Nhưng **chưa đủ** để khẳng định database timeout là nguyên nhân gốc nếu chưa xem DB logs/traces và kiểm tra mạng. Mọi kết luận phải có bằng chứng hỗ trợ tương ứng.

## 6. Lab chuẩn bị: Compose service có healthcheck, stdout logs và HTTP endpoint

Lab tạo **một Compose project mới** với HTTP server Python, phát **structured logs** ra stdout và healthcheck. Bạn có thể chủ động khiến healthcheck thất bại bằng cách tạo một file dấu hiệu **trong container lab**, sau đó khôi phục. Không cần tấn công/đánh sập process hay tác động production.

**Điều kiện:** Docker Compose v2, Docker Engine chạy Linux containers, quyền pull `python:3.12-alpine`, và host port `18096` chưa được sử dụng. Dùng Docker host/desktop dev được phép, không dùng server production. Nếu đang ở remote Docker context, đường dẫn source phải hợp lệ cho daemon và `127.0.0.1` của laptop không tự trỏ remote host.

### 6.1. Tạo thư mục và hai file riêng của lab

```text
compose-observe-lab/
├── compose.yaml
└── server.py
```

Trong terminal POSIX, nếu chưa có thư mục này:

```bash
mkdir compose-observe-lab
cd compose-observe-lab
```

Nếu đã tồn tại thư mục cùng tên, chọn thư mục **mới** để không ghi đè. Những file dưới đây chỉ cần tạo **trong thư mục lab của người học**, không phải tệp của module đang viết.

### 6.2. File `server.py`: trả HTTP và ghi log JSON

```python
import json
import os
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

SERVICE = os.environ.get("SERVICE_LABEL", "web")
UNHEALTHY_FLAG = Path("/tmp/force_unhealthy")

def emit(event, **fields):
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "service": SERVICE,
        "event": event,
        **fields,
    }
    print(json.dumps(record, ensure_ascii=False), flush=True)

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Tránh trùng dòng access log mặc định; dùng emit() có cấu trúc.
        pass

    def respond(self, status, body, request_id):
        encoded = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("X-Request-ID", request_id)
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)
        emit(
            "http_request",
            request_id=request_id,
            path=self.path,
            http_status=status,
        )

    def do_GET(self):
        request_id = uuid.uuid4().hex[:12]

        if self.path == "/health":
            if UNHEALTHY_FLAG.exists():
                self.respond(503, {"status": "unhealthy"}, request_id)
            else:
                self.respond(200, {"status": "healthy"}, request_id)
        elif self.path == "/fail":
            self.respond(500, {"error": "simulated failure"}, request_id)
        elif self.path == "/":
            self.respond(200, {"message": "compose observer lab"}, request_id)
        else:
            self.respond(404, {"error": "not found"}, request_id)

if __name__ == "__main__":
    emit("startup", pid=os.getpid(), port=8000)
    HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Có ba endpoint cần quan sát:

- `GET /`: request bình thường, trả HTTP 200 và một `X-Request-ID`.
- `GET /fail`: **cố ý trả HTTP 500** để kiểm tra application log nhưng **không làm container chết**.
- `GET /health`: bình thường trả 200; nếu file `/tmp/force_unhealthy` tồn tại, trả 503. Healthcheck từ Docker dùng endpoint này.

Lưu ý: mọi request, kể cả healthcheck, tạo một dòng log JSON. Trong production, việc log mọi health probe có thể gây nhiễu và tăng khối lượng logs; cần policy sampling/mức log phù hợp. Server mẫu single-process, không có TLS/auth, rate limiting hay graceful shutdown đầy đủ; chỉ dùng trong lab local.

### 6.3. File `compose.yaml`

```yaml
name: compose-observe-lab

services:
  web:
    image: python:3.12-alpine
    command: ["python", "-u", "/server.py"]
    environment:
      SERVICE_LABEL: "web"

    # Không cần build image riêng; mount đúng một file lab read-only.
    volumes:
      - type: bind
        source: ./server.py
        target: /server.py
        read_only: true
        bind:
          create_host_path: false

    # Chỉ cho Docker host local truy cập trong bài học.
    ports:
      - "127.0.0.1:18096:8000"

    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 2
      start_period: 5s
```

Ý định:

- `command` chạy Python không buffer để logs hiển thị kịp.
- `environment` cung cấp tên service để dùng trong structured log.
- Bind mount cho phép app đọc `server.py`, nhưng không ghi ngược qua mount.
- `ports` chỉ publish trên IPv4 loopback của **Docker host**; trong container app lắng nghe `0.0.0.0:8000`.
- Healthcheck chạy **trong container** qua `127.0.0.1:8000/health`, không phụ thuộc vào host-published port.
- Không khai báo `restart` để bài thử dễ phân biệt **unhealthy** và **process exit**.

Ở những bản Compose không hỗ trợ `bind.create_host_path: false`, hãy kiểm tra version; không bỏ qua việc source `./server.py` phải là **file có thật** trước khi `up`.

### 6.4. Kiểm tra và khởi chạy

```bash
docker context ls
docker compose version
docker compose config
docker compose up -d
docker compose ps
```

Đợi cho tới khi healthcheck có kết quả, rồi:

```bash
docker compose ps --all
docker compose logs --tail=20 --timestamps web
```

Mục tiêu quan sát ban đầu:

- Container `web` đang `running`.
- Health status cuối cùng thường chuyển `starting → healthy`.
- Log có event `startup` và các dòng `http_request` từ `/health`.
- Port host 18096 được publish đến container port 8000/TCP.

Nếu port 18096 bị chiếm, chọn một **port lab khác chưa dùng** và thay thống nhất URL/lệnh dưới đây. Đừng dừng container hoặc dịch vụ không thuộc project để “giành” port.

## 7. Lab quan sát logs, state và event stream cùng lúc

### 7.1. Chuẩn bị ba terminal

Vẫn ở thư mục `compose-observe-lab`, mở ba terminal (hoặc các phiên tương đương) và dùng **cùng Docker context và Compose project**.

**Terminal A — theo dõi logs liên tục:**

```bash
docker compose logs --follow --tail=10 --timestamps web
```

**Terminal B — theo dõi events liên tục:**

```bash
docker compose events --json
```

**Terminal C — gửi request và xem trạng thái:**

```bash
docker compose ps
docker compose port web 8000
```

Nếu bạn khởi động event stream **sau** khi container đã `up`, những event `create/start` ban đầu có thể đã xảy ra và sẽ không xuất hiện trong luồng mới. Điều đó không phải lỗi; thực hiện một thay đổi có chủ đích ở các bước sau để tạo sự kiện mới.

### 7.2. Gửi request thành công

Từ Docker host phù hợp:

```bash
curl --silent --show-error -i \
  http://127.0.0.1:18096/
```

Kết quả thường gồm `HTTP/1.0 200 OK`, header `X-Request-ID` và JSON message. Terminal A xuất hiện dòng `http_request` có `http_status: 200` và `path: "/"`; terminal B **không nhất thiết có event Docker mới**, bởi request HTTP thông thường không phải sự kiện container lifecycle.

Đây là bằng chứng trực tiếp rằng:

> **Application request log** và **Docker lifecycle event** là hai nguồn khác nhau. Không có event mới sau một request **không có nghĩa** ứng dụng không nhận request.

### 7.3. Tạo lỗi HTTP 500 nhưng container vẫn sống

```bash
curl --silent --show-error -i \
  http://127.0.0.1:18096/fail

docker compose ps
```

`curl -i` cho phép bạn nhìn rõ HTTP 500; không sử dụng `--fail` ở đây để tránh nhầm exit code curl với exit code container.

Kỳ vọng:

- Log ứng dụng có `path: "/fail"` và `http_status: 500`.
- Container vẫn `running` và healthcheck `/health` vẫn có thể `healthy`.
- Không cần có event `die`, `restart` hoặc `health_status: unhealthy`.

**Bài học:** Một container đang healthy vẫn có thể trả HTTP 500 trên endpoint nghiệp vụ. Cần theo dõi error rate, traces và SLO bên cạnh healthcheck.

### 7.4. Quan sát event do restart

```bash
docker compose restart web
docker compose ps
docker compose logs --tail=20 --timestamps web
```

Khi restart, terminal B thường nhận được các action lifecycle liên quan stop/start/restart tùy Engine. Terminal A có thể xuất hiện log `startup` mới. Trong `ps`, status sẽ quay lại `running` rồi health được kiểm tra lại.

**Không kết luận** startup thông thường chắc chắn tạo đúng một event `restart` với tên cố định trên mọi Engine; event sequence và output phụ thuộc runtime/Compose version. Dựa vào container ID, timestamps và health states quan sát thật.

### 7.5. Dừng các lệnh theo dõi, không dừng service

Ở terminal A và B, dùng `Ctrl+C` để ngừng `logs --follow`/`compose events`. Các lệnh này chỉ đang **đọc dữ liệu**, không phải process `web`.

Kiểm tra:

```bash
docker compose ps
```

Nếu `web` vẫn `running`, thao tác dừng log/event stream đã không dừng ứng dụng. **Đừng dùng `docker compose down`** khi chỉ muốn thoát lệnh theo dõi.

## 8. Lab chuyển health: `healthy → unhealthy → healthy`

Healthcheck cho phép minh họa rõ sự khác biệt giữa **process vẫn sống** và **probe báo lỗi**.

### 8.1. Tạo cờ lỗi chỉ trong container lab

Với `web` còn đang chạy:

```bash
docker compose exec web \
  sh -c 'touch /tmp/force_unhealthy'
```

Ứng dụng đọc file `/tmp/force_unhealthy` và bắt đầu trả HTTP 503 cho `/health`, nhưng vẫn phục vụ `GET /` bình thường. File này nằm trên **writable container filesystem**, không ở host bind source và không chứa dữ liệu cần giữ.

Theo dõi bằng:

```bash
docker compose logs --follow --tail=10 web
```

Trong terminal khác:

```bash
docker compose ps
```

Sau những lần healthcheck liên tiếp theo `interval`/`retries`, health có thể chuyển `unhealthy`. Quan sát event stream ở một terminal khác nếu muốn bắt chuyển trạng thái mới:

```bash
docker compose events --json
```

Nếu chỉ mở event watcher **sau** khi transition đã xảy ra, có thể không thấy event đó. Hãy dựa thêm vào `ps` và `inspect`.

### 8.2. Đọc health evidence của Docker Engine

Lấy ID hiện tại của `web`:

```bash
docker compose ps -q web
```

Sau đó:

```bash
docker inspect --format '{{json .State.Health}}' TEN_CONTAINER_ID
```

Trong `State.Health`, tìm:

- `Status: unhealthy` hoặc trạng thái mới nhất tương ứng.
- `FailingStreak` tăng sau các probe thất bại (theo semantics engine).
- Các mục trong `Log` gần đây với exit code khác 0 và output lỗi HTTP 503.

Không đọc `.State.Health.Log` nếu container không có healthcheck hoặc đã bị xóa. Dữ liệu health log được Docker giới hạn phạm vi/độ dài; đây không phải trace đầy đủ từ đầu thời gian.

### 8.3. Xác nhận ứng dụng vẫn chạy khi unhealthy

```bash
curl --silent --show-error -i \
  http://127.0.0.1:18096/

curl --silent --show-error -i \
  http://127.0.0.1:18096/health

docker compose ps
```

Có thể thấy `GET /` trả 200, `GET /health` trả 503, nhưng container vẫn `running`. Đây là **mục đích của bài thử**, không phải lỗi Docker.

Quan trọng: Docker Engine standalone thông thường **không tự restart container chỉ vì `unhealthy`** nếu process chính vẫn đang chạy. Một orchestrator hay automation khác có thể có remediation policy riêng. Không dùng một health status để khẳng định đã xảy ra restart nếu events/inspect không hỗ trợ.

### 8.4. Khôi phục health bình thường

```bash
docker compose exec web \
  sh -c 'rm -f /tmp/force_unhealthy'

docker compose ps
```

Sau các lần probe tiếp theo, health thường trở lại `healthy`; log thể hiện `/health` trả 200, event stream có thể cho thấy `health_status: healthy`. Không cần xóa container/volume hoặc đổi image để khôi phục lab này.

Nếu health không phục hồi, kiểm tra `docker compose logs` và `docker inspect .State.Health`; có thể app đã lỗi vì lý do khác hoặc source file không đúng.

### 8.5. So sánh health failure với process exit

| Kịch bản | `docker compose ps` | App logs | Docker events |
| --- | --- | --- | --- |
| `GET /fail` trả 500 | `running`, có thể `healthy` | HTTP status 500 | Không bắt buộc có lifecycle event |
| File `force_unhealthy` tồn tại | `running (unhealthy)` theo phiên bản | HTTP /health 503 | Có thể phát health status transition |
| `docker compose restart web` | Restart/starting/running | Có log startup mới | Có các event stop/start hoặc tương đương |
| Process chính thoát | `exited` hoặc restart policy kích hoạt | Có thể có error/exit message | Thường có `die` |
| `docker compose up --force-recreate` | Instance mới `running` | Log theo instance mới | Có create/start và destroy của các instance tương ứng |

Tình huống exit do process bị kill, lỗi cấu hình hoặc OOM cần bằng chứng riêng; **không** dùng lệnh cố ý làm OOM trên máy chung để minh họa monitoring.

## 9. Lab restart, recreate và khác biệt giữa logs cũ/mới

### 9.1. Restart container đang có

```bash
docker compose ps -q web

docker compose restart web

docker compose ps -q web
```

Thông thường `restart` giữ nguyên **container object/ID** và khởi động lại process trong object đó, nên logs có thể còn theo instance hiện tại tùy logging driver/retention. Không giả định mọi thành phần state được giữ nguyên sau restart; file trong container layer vẫn còn nếu container không bị xóa, nhưng process memory mất.

### 9.2. Buộc Compose tạo container khác

```bash
docker compose ps -q web

docker compose up -d --force-recreate

docker compose ps -q web
docker compose ps --all
```

Lệnh này có thể thay container object bằng một **ID mới**. Nếu không có external log aggregation, logs của container cũ có thể không còn được `docker compose logs` truy cập sau khi object cũ bị xóa, kể cả khi `docker events` từng hiển thị `die/destroy`.

Đây là lý do một sự cố sau deployment cần **collect logs/events trước khi xóa/recreate nếu có thể**, hoặc dựa vào hệ thống log lưu bền vững. Không chạy `--force-recreate` trên production chỉ để “thử xem events”, vì có thể gây gián đoạn.

### 9.3. File cờ trong writable layer biến mất sau recreate

Lab có `/tmp/force_unhealthy` là một file trong container filesystem. Nếu file đó tồn tại khi bạn `--force-recreate`, nó thường **không đi sang container mới** vì không được gắn với named volume/bind mount.

Vì thế, có thể thấy health quay về `healthy` sau recreate mà **không phải** vì cơ chế reload đã sửa được lỗi trong container cũ; đơn giản là container mới không còn file cờ. Đây là ví dụ vì sao cần phân biệt **runtime instance state** và **persistent state** khi điều tra.

### 9.4. Stop/start và down/up khác nhau

```bash
docker compose stop
docker compose ps --all

docker compose start
docker compose ps
```

`stop` giữ container object, `start` khởi động lại chúng. `down` khác `stop`: nó thường **xóa containers/networks** được Compose quản lý và có thể làm mất khả năng truy cập Docker logs cũ.

Khi đã kết thúc lab, sau khi lưu những kết quả cần dùng và ngừng watchers:

```bash
docker compose down
```

Chỉ chạy từ **đúng project `compose-observe-lab`**. Không dùng `down -v` hoặc `docker system prune` để dọn lab; bài này không tạo named volume, nhưng thói quen xóa volume diện rộng rất nguy hiểm ở project khác. File `server.py` và `compose.yaml` trên host vẫn còn.

## 10. Quan sát nhiều service và lỗi lan truyền giữa dependencies

Một Compose project có thể gồm `web`, `api`, `db` và `worker`. Lỗi database có thể khiến API timeout, web trả HTTP 502 và worker retry liên tục. Nếu chỉ mở log của `web`, người vận hành biết rằng upstream thất bại nhưng chưa rõ vì sao.

```mermaid
flowchart TD
    Client["Người dùng"] --> Web["web"]
    Web --> API["api"]
    API --> DB["db"]
    API --> Queue["queue"]
    Worker["worker"] --> Queue
    Worker --> DB
    State["ps / inspect"] --> Timeline["Timeline điều tra"]
    Logs["logs"] --> Timeline
    Events["events"] --> Timeline
    Metrics["metrics / traces"] --> Timeline
```

### 10.1. Đối chiếu logs của nhiều service

```bash
docker compose ps --all
docker compose logs --timestamps --since=15m --tail=200 web api db
```

**Dòng thời gian minh họa:**

```text
10:11:24  Docker event: db container started
10:11:25  db log: database recovery in progress
10:11:29  api log: request_id=R-123 db connection timeout
10:11:30  web log: request_id=R-123 status=502
10:12:10  Docker event: db health_status healthy
```

Một giả thuyết là API gọi database trước khi database ready. Nhưng để kết luận, cần kiểm tra health history, app retry, migration, network và timestamp thật. Log thứ tự gần nhau **không tự chứng minh quan hệ nhân quả**.

### 10.2. Replicas và container ID

Một Compose service có thể có nhiều replicas với **container IDs khác nhau**. Nếu chỉ một replica lỗi, `docker compose ps --all` có thể thấy service có instance khỏe và instance lỗi cùng lúc. `docker compose logs api` có thể trộn logs giữa nhiều instances của service.

Hãy lấy IDs thực tế qua `docker compose ps -q api`; inspect riêng instance đang bất thường. Cờ lọc replica/index của Compose nếu được phiên bản hỗ trợ có thể giúp, nhưng không đặt toàn bộ quy trình điều tra phụ thuộc một lệnh chưa xác minh qua `--help`.

### 10.3. Startup order khác readiness

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:17-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER"]
      interval: 5s
      timeout: 3s
      retries: 10
```

Đây là **mẫu cấu trúc, không phải project chạy được nguyên văn**: API image là placeholder, database còn cần thông tin khởi tạo/secret/volume và ứng dụng phải retry/backoff đúng. `depends_on` với `service_healthy` trong Compose hỗ trợ giúp điều phối khởi tạo, nhưng **không tự đảm bảo API phục hồi** nếu DB ngắt kết nối sau đó.

Cần kết hợp Docker health transitions với lỗi ứng dụng: `web` có thể healthy trong lúc `api` trả 500, và `db` có thể running nhưng chưa hoàn tất schema migration.

### 10.4. Không công bố cổng chỉ để debug nội bộ

Hai service cùng user-defined network có thể gọi nhau theo service name/container port mà **không cần publish `ports`** ra Docker host. Khi chẩn đoán `api` không gọi được `db`, kiểm tra networks, DNS, listener, credentials và dependency logs, thay vì lập tức publish `5432:5432` rồi tạo rủi ro phơi lộ database.

Nếu cần test từ bên trong network, dùng container/debug service được phê duyệt và quyền hạn thích hợp, không tạo mới host endpoint công khai chỉ để xem trạng thái.

## 11. Runbook xử lý sự cố Compose theo bằng chứng

Một runbook vận hành cần giúp giảm thời gian khắc phục nhưng vẫn giữ dấu vết và dữ liệu. Quy trình nên bắt đầu từ **đúng project/context**, không phải `docker compose down` rồi hy vọng mọi thứ hoạt động trở lại.

### 11.1. Bước 1 — Xác định phạm vi và thời điểm

Ghi lại service bị ảnh hưởng, mức nghiêm trọng, thời điểm bắt đầu với timezone, khách hàng/API/job bị tác động, dấu hiệu timeout/5xx, và có deployment/host restart nào gần thời điểm đó không.

```bash
docker context ls
docker compose version
docker compose ls
docker compose config --services
docker compose ps --all
```

Không ghi full output của `docker compose config` vào kênh công khai nếu YAML có environment được nội suy từ credentials. Xác minh cả `-f`, `-p` và thư mục project khi thao tác.

### 11.2. Bước 2 — Chụp state trước khi recreate

```bash
docker compose ps --all
docker compose ps -q api

docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}' \
  TEN_CONTAINER_ID

docker inspect --format \
  '{{json .State.Health}}' TEN_CONTAINER_ID
```

`TEN_CONTAINER_ID` phải thay bằng ID thật. Nếu container bị xóa, lệnh inspect sẽ không còn dữ liệu instance đó. Ghi timestamp của snapshot để không lẫn trạng thái hiện tại với thời điểm lỗi đã qua.

### 11.3. Bước 3 — Đối chiếu logs và events

```bash
docker compose logs --timestamps --since=30m --tail=300 api db

docker events \
  --since 30m \
  --filter type=container \
  --filter label=com.docker.compose.project=TEN_PROJECT
```

Thay `TEN_PROJECT` bằng project thật. Docker events có lịch sử **giới hạn**, log container cũ có thể biến mất sau destroy và logging-driver retention; kết quả rỗng không chứng minh không có sự cố. Với incident cũ, sử dụng log/event collector đã lưu lâu dài.

### 11.4. Bước 4 — Lấy metric và tín hiệu nghiệp vụ

```bash
docker stats --no-stream TEN_CONTAINER_ID
```

Đối chiếu thêm: request p50/p95/p99, error rate, throughput, retry counts; CPU quota/throttling, memory/OOM, PIDs, disk/volume, network/DNS, queue depth và dependency latency.

**Ví dụ:** Exit 137 có thể do SIGKILL không liên quan memory; cần `OOMKilled`, memory events và runtime logs. CPU% thấp nhưng request timeout có thể do database/network I/O. Health `unhealthy` không đồng nghĩa Docker Engine đã tự restart container.

### 11.5. Bước 5 — Khắc phục theo nguyên nhân đã có bằng chứng

| Nguyên nhân | Hành động có kiểm soát |
| --- | --- |
| Sai config/command/env | Sửa Compose, `config`, áp dụng `up -d` và kiểm chứng config mới |
| DB chưa ready | Kiểm tra health, startup dependency và retry/backoff của app |
| Process crash do code | Phân tích logs/exit, rollback image/config theo quy trình |
| Memory OOM | Xem peak memory/leak, điều chỉnh limit/capacity có test |
| DNS/network mismatch | Kiểm tra network membership, service name và listener |
| Disk/volume đầy | Xem storage owner/backup, quản lý retention đúng policy |
| Logs bị mất | Kiểm tra stdout/stderr, log driver, retention và collector |
| Health probe sai | Chỉnh endpoint, timeout, retries dựa trên thực nghiệm |

Không restart/recreate production chỉ để “tạo event xem có gì xảy ra”. Trước mọi tác động, cân nhắc downtime, dữ liệu bền vững, quyền thao tác, rollback và phương án theo dõi phục hồi.

### 11.6. Bước 6 — Xác minh phục hồi và viết biên bản

Sau remediation, kiểm tra `docker compose ps`, logs mới, health, HTTP nghiệp vụ và metrics p95/errors/backlog. Healthy **không tự đồng nghĩa** trải nghiệm người dùng đã phục hồi hoàn toàn.

Báo cáo incident nên có:

| Trường | Dữ liệu cần ghi |
| --- | --- |
| Định danh | Compose project, Docker context, service/container IDs trước và sau |
| Khoảng thời gian | Start, detect, mitigate, recover theo UTC/timezone |
| Artifact | Image tag/digest, cấu hình và source commit |
| State | Running/exit, health, OOMKilled, restart count |
| Logs & events | Trích đoạn đã che secrets, timestamps, request IDs, event actions |
| Metrics | Error rate, latency, CPU/memory/dependency indicators |
| Kết luận | Nguyên nhân được hỗ trợ bằng evidence, phần còn chưa rõ |
| Hành động | Khắc phục, rollback, người phụ trách và phòng tái diễn |

Nếu nguyên nhân gốc chưa xác định, ghi **chưa kết luận** và các giả thuyết cần xác minh. Không suy từ một error message duy nhất.

## 12. Logging driver, rotation và quan sát dài hạn

`docker compose logs` phù hợp với troubleshooting gần thời gian thực, nhưng **không phải hệ thống lưu trữ audit bền vững**. Sau một lần recreate/down, logs của container cũ có thể không còn trong Docker daemon; Docker events cũng có lịch sử giới hạn và có thể bị mất khi daemon/collector gặp sự cố.

### 12.1. Pipeline quan sát dài hạn

```mermaid
flowchart LR
    App["Service stdout/stderr"] --> Driver["Docker logging driver"]
    Driver --> Agent["Collector"]
    Agent --> Store["Central log store\nretention + access"]
    Docker["Docker Engine events"] --> EventAgent["Event collector"]
    EventAgent --> Store
    Metrics["App metrics/traces"] --> Monitor["Monitoring backend"]
    Store --> Alert["Tra cứu incident"]
    Monitor --> Alert
```

Tùy tổ chức, dùng logging/telemetry collector được phê duyệt; cần bảo vệ kết nối tới Docker API và không cấp Docker socket toàn quyền cho một app chỉ muốn đọc log của nó.

### 12.2. Log rotation trong Compose

Ví dụ một service dùng Docker `local` logging driver trên Engine hỗ trợ:

```yaml
services:
  api:
    image: example/api:1.0
    logging:
      driver: "local"
      options:
        max-size: "10m"
        max-file: "3"
```

`example/api:1.0` là image placeholder. Driver `local` thường hỗ trợ log rotation và `docker logs`/`docker compose logs`. Các drivers như `json-file`, `journald`, `syslog`, remote logging hoặc `none` có semantics đọc/retention khác nhau.

```bash
docker info --format '{{.LoggingDriver}}'

docker inspect --format \
  '{{json .HostConfig.LogConfig}}' TEN_CONTAINER_ID
```

Driver mặc định của daemon có thể khác driver ghi đè trong Compose. **Thay `logging` thường cần tạo lại container**, không chỉ `docker compose restart`. Kiểm tra output của `docker compose config` và `docker inspect` trước khi kết luận cấu hình đã được áp dụng.

### 12.3. Retention và disk pressure

Nếu application liên tục ghi stdout/stderr mà daemon không giới hạn dung lượng local logs, disk host có thể đầy, kéo theo nhiều container cùng bị ảnh hưởng. Nếu rotate quá ngắn, logs quan trọng lại biến mất trước khi on-call truy xuất.

Cần xác định:

- Peak bytes/s, dung lượng max, thời hạn giữ và khả năng truy vấn log sau khi container bị xóa.
- Phân quyền đọc log, masking token/PII, encryption và audit truy cập khi cần.
- Correlation IDs, tên service/project, container ID và timestamp có timezone.
- Cơ chế reconnect và backpressure của collector.
- Nơi lưu logs phải độc lập đủ để tồn tại qua restart/recreate của service nguồn.

Rotation local không phải backup, và Docker events không thay deployment audit history.

### 12.4. Structured logging và correlation IDs

Một JSON log mẫu:

```json
{"timestamp":"2026-11-30T10:30:00Z","level":"ERROR","service":"api","event":"upstream_timeout","request_id":"req-482","upstream":"db","duration_ms":1500}
```

Đây chỉ là **dữ liệu minh họa**. Log nên phát sinh có cấu trúc, chuyển tiếp request ID hoặc trace ID qua các services và cho phép lọc theo environment/instance. Không dùng correlation ID làm credential. Tránh in request bodies, Authorization headers hoặc biến môi trường nhạy cảm.

### 12.5. Event stream có thể bỏ sót hoặc trùng event

Một event collector phải xử lý reconnect, mất mạng, duplicate observations và thiếu lịch sử sau daemon restart. Không dựa vào exactly-once delivery của `docker events` mà chưa có bảo đảm của hệ thống thu thập. Nếu có yêu cầu audit mạnh, kết hợp deployment records, host security logs và các nguồn audit chính thống, thay vì chỉ lưu Docker lifecycle actions.

## 13. Bảo mật khi đọc logs, inspect và events

### 13.1. Quyền quan sát vẫn có thể rất mạnh

Docker API cung cấp nhiều khả năng quản lý host và containers. Quyền gọi `docker logs`, `docker inspect` hay `docker events` trong một môi trường có thể đi kèm quyền quản trị mạnh hơn chỉ-read. Tránh mount `/var/run/docker.sock` vào container không tin cậy chỉ để “xem Docker events”.

Cần phân quyền theo least privilege, xác thực/authorization của hệ thống logging, và bảo vệ data plane lẫn audit trail.

### 13.2. Những dữ liệu không nên phát ra logs

- Password, session cookies, Bearer tokens, private keys và database credentials.
- Toàn bộ request/response body có PII hay nội dung khách hàng.
- `docker inspect .Config.Env`, `docker compose config` nguyên vẹn nếu chứa secrets.
- Output healthcheck có mật khẩu hoặc command line lộ token.
- Raw user input chưa được xử lý có thể gây log injection hoặc phá JSON lines.

Đừng vô tình biến log aggregator thành kho secrets. Redact tại nguồn, chọn retention tối thiểu cần thiết và kiểm tra quyền người có thể xem.

### 13.3. Theo dõi không được làm sự cố nặng thêm

`logs --follow` và `events` thường là thao tác quan sát, nhưng kéo khối lượng log lớn trên Docker host đang quá tải vẫn có thể tiêu thụ CPU/network/disk. Giới hạn `--tail`/`--since`, scope service/project và tránh nhiều collectors trùng lặp.

Không tự động restart `unhealthy` vô hạn mà không kiểm tra nguyên nhân; có thể tạo restart storm, làm mất context logs của container cũ và gây overload cho DB. Cần alert, triage và remediation policy rõ ràng.

### 13.4. Bảo toàn dữ liệu trước cleanup

`docker compose down` xóa container/network của project, có thể làm mất khả năng truy log của container cũ. `docker compose down -v` còn xóa named/anonymous volumes theo phạm vi project, có thể làm mất dữ liệu nghiệp vụ.

Trước khi cleanup sau incident: xác nhận project/context, thu thập logs/state/events cần thiết, kiểm tra backup/volume identity, thống nhất downtime/rollback và chỉ thao tác sau khi được phép. Không dùng `docker system prune` hoặc `docker volume prune` như cách chữa một healthcheck thất bại.

## 14. Bảng chẩn đoán lỗi thường gặp khi giám sát Compose

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra phù hợp |
| --- | --- | --- |
| `docker compose ps` không thấy service mong đợi | Sai project, sai Docker context hoặc container đã exited | `docker context ls`, `compose ls`, `config --services`, `ps --all` |
| `ps` thấy `Up` nhưng HTTP trả 500 | Process sống nhưng ứng dụng lỗi nghiệp vụ/dependency | `compose logs`, HTTP error metrics/traces, request ID |
| `running (unhealthy)` | Probe thất bại nhưng PID 1 chưa thoát | `inspect .State.Health`, probe output, HTTP endpoint |
| `unhealthy` nhưng container không tự restart | Engine standalone không restart chỉ vì health fail | Kiểm tra restart policy/process exit, không coi đây là lỗi Compose |
| Container `restarting` liên tục | Crash, command sai, permission, OOM hoặc restart policy | `logs`, `inspect .State`, exit/OOM, runtime config |
| `ExitCode=137` | Process bị SIGKILL; có thể OOM hoặc nguồn khác | `OOMKilled`, cgroup memory events, kernel logs và operator actions |
| `docker compose logs web` rỗng | App log vào file, logging driver không hỗ trợ đọc, process chưa output, sai project | `logs`, `HostConfig.LogConfig`, app logging config, `ps --all` |
| `logs --follow` không kết thúc | Lệnh đang ở chế độ streaming theo thiết kế | Dùng `Ctrl+C` để dừng theo dõi, không `down` |
| Log có timestamps nhưng sắp xếp khó hiểu | Clock skew, buffering, logs đa service/replica, collector latency | Đồng bộ UTC, gắn IDs, đối chiếu timestamps/correlation |
| Không có event `start` sau khi mở watcher | Start xảy ra trước lúc subscribe | Tạo event lab mới, `docker events --since` nếu history còn |
| Docker events quá nhiều từ services khác | Lọc thiếu project/container type | `--filter type=container` + `label=com.docker.compose.project=...` |
| `docker compose events --json` không parse như ví dụ | Compose version/format khác | `compose events --help`, xem output thật, parser versioned |
| Event `die` nhưng không thấy log lỗi | Process bị kill, flush log chưa kịp hoặc driver/retention hạn chế | `inspect` khi còn object, cgroup, daemon logs, external collector |
| Log cũ mất sau `up --force-recreate` hoặc `down` | Container instance cũ bị destroy, local logs không còn đọc được | Central log collection, thu evidence trước recreate |
| Health lúc `starting` lâu | App startup chậm hoặc healthcheck sai/timeout | Health logs, app startup logs, `start_period`, dependency |
| Thay healthcheck trong Compose nhưng trạng thái không đổi | Container cũ chưa được cập nhật/recreate | `compose config`, `up -d` đúng project, `inspect` mới |
| `docker compose restart` không áp dụng ENV mới | Restart process trong object hiện tại | Apply Compose config với recreate khi cần, inspect lại |
| Một replica healthy, replica khác unhealthy | Instance-level problems, phân phối workload khác nhau | `ps --all`, IDs, từng `State.Health`, từng replica logs |
| Container logs bị quá lớn, host hết disk | Thiếu log rotation/retention | Logging driver/options, disk metrics, external collection |
| Có Docker event `oom` nhưng app không ghi exception | Kernel chấm dứt process trước khi app log | Memory events, `OOMKilled`, runtime logs; xử lý memory |
| Alert `unhealthy` nhấp nháy liên tục | Probe quá nhạy, dependency chậm, resource throttling | Probe history, latency, retries/interval/timeout, SLO |
| `compose logs` có lỗi nhưng `events` im lặng | Application error không thay đổi Docker lifecycle | Đúng mô hình quan sát; dùng app logs/metrics |
| Docker CLI nói chuyện với remote host | `localhost`/project/path khác môi trường mong đợi | `docker context ls`, host endpoint và quyền truy cập |
| Event collector mất events sau restart | Docker event stream không lưu bền vững vô hạn | Dùng collector có reconnect/retention/audit nguồn khác |

### 14.1. Chẩn đoán theo thứ tự, không đoán từ một tín hiệu

**Quy trình ngắn:**

1. Định danh **daemon + project + service**.
2. Đọc `docker compose ps --all` để nhận trạng thái và container IDs.
3. Đọc `docker compose logs --timestamps --since ...` của service và dependency.
4. Nếu có healthcheck, inspect `.State.Health`; nếu có exit, inspect `ExitCode/OOMKilled/RestartCount`.
5. Xem Docker/Compose events theo scope project để biết chuyển trạng thái.
6. Đối chiếu logs với request metrics, deployment timeline và resource telemetry.
7. Chỉ đề xuất/sửa cấu hình sau khi nêu **giả thuyết, chứng cứ, phạm vi tác động và cách xác minh**.

### 14.2. Khi nào phải mở rộng phạm vi ngoài Docker Compose?

Nếu cả `ps`, logs và events đều bình thường nhưng người dùng vẫn gặp timeout hoặc dữ liệu sai, cần kiểm tra thêm:

- DNS/network routes và published ports/ingress bên ngoài Docker host.
- Dependency database, cache, queue hoặc SaaS ngoài Compose project.
- TLS/certificates, HTTP 4xx/5xx, authentication/authorization.
- Storage/volume permissions, I/O latency, disk pressure.
- Host CPU/memory cgroups, Docker daemon, kernel, networking/firewall.
- Metrics p95/p99, distributed traces và payload validation.
- Client retries, DNS cache, stale connections hoặc load balancer behavior.

**Compose monitoring là một lớp quan sát**, không phải toàn bộ bảo đảm chất lượng/bảo mật hệ thống.

## 15. Bài tập tình huống, câu hỏi và checklist giám sát

### 15.1. Tình huống A — `running` nhưng khách hàng báo lỗi

`docker compose ps` cho thấy `api` đang `running (healthy)`. Trong 5 phút gần đây HTTP 500 tăng mạnh, logs có `database connection refused`.

**Yêu cầu:** Giải thích vì sao healthy không chứng minh API đạt SLO. Hãy chọn lệnh xem logs của `api` và `db` theo cùng mốc thời gian, xác minh network/service name, DB state/health và correlation ID.

### 15.2. Tình huống B — HTTP 503 ở healthcheck nhưng không restart

Trong lab mục 8, file `/tmp/force_unhealthy` tồn tại. `docker compose ps` hiển thị `unhealthy` sau các probe, nhưng container vẫn `running` và `GET /` vẫn trả 200.

**Yêu cầu:** Phân biệt process state và health state. Có bắt buộc xuất hiện event `die` không? `restart: on-failure` có tự xử lý mọi lần health fail không? Cách khôi phục có phạm vi nhỏ nhất trong lab là gì?

### 15.3. Tình huống C — Không tìm được log sau deploy

Sau `docker compose up -d --force-recreate`, container `web` có ID mới. Operator cần tìm log lỗi từ container cũ nhưng `docker compose logs web` chỉ có log mới.

**Yêu cầu:** Giải thích khác biệt giữa service identity và container instance, tác động của destroy/retention với logs. Đề xuất log collector/central store và cách ghi image digest, container ID, timestamps để điều tra lâu dài.

### 15.4. Tình huống D — Exit 137 trong lúc load tăng

Một worker exit 137 và restart. Docker host đã ghi nhận một số events liên quan lifecycle; không có application stack trace.

**Yêu cầu:** Có thể khẳng định OOM chỉ từ 137 không? Cần inspect `.State.OOMKilled`, memory cgroup events, daemon/kernel telemetry và deployment actions gì? Vì sao restart policy không thay thế sửa memory leak?

### 15.5. Tình huống E — Mất event vì đăng ký quá muộn

Người vận hành chạy `docker compose events --json` **sau** khi sự cố kết thúc và không thấy event `start` của container cũ.

**Yêu cầu:** Tại sao live event stream không tự chứa toàn bộ lịch sử? `docker events --since` hỗ trợ được gì và giới hạn gì? Hệ thống nào nên lưu evidence dài hạn?

### 15.6. Tình huống F — Trộn logs của nhiều replicas

Service `api` có ba replicas. `docker compose logs api` cho thấy vừa HTTP 200 vừa hàng loạt HTTP 500, nhưng chỉ một replica có health `unhealthy`.

**Yêu cầu:** Vì sao không thể kết luận cả service đồng nhất? Cách lấy container IDs bằng `ps -q`, inspect từng instance và đối chiếu log request IDs để tìm replica lỗi?

### 15.7. Tình huống G — Log quá nhiều làm disk đầy

Image ghi tất cả request bodies ra stdout. Docker daemon sử dụng logging driver với retention cục bộ không phù hợp và disk host đầy sau thời gian hoạt động.

**Yêu cầu:** Cần thay gì ở logging policy, redaction, sampling và rotation? Vì sao xóa toàn bộ volumes/`docker system prune` không phải biện pháp chữa log explosion? Log collector cần bảo vệ dữ liệu gì?

### 15.8. Câu hỏi tự kiểm tra

1. `docker compose ls` và `docker compose ps` trả lời hai câu hỏi khác nhau gì?
2. Service name có đồng nghĩa một container ID tồn tại mãi không?
3. Tại sao phải kiểm tra `docker context ls` trước khi thao tác?
4. Vì sao `running` không chứng minh application đã ready hoặc đạt SLO?
5. `State.Status` khác `State.Health.Status` như thế nào?
6. `ExitCode=137` đã đủ chứng minh container bị OOM chưa?
7. `RestartCount` của một container có bao gồm mọi lần recreate của cả service không?
8. `docker compose ps --all` giúp tránh bỏ sót trạng thái nào?
9. `docker compose logs --follow` có tự kết thúc sau khi log hiện đủ không?
10. `--tail` và `--since` giúp giảm vấn đề gì khi xem logs?
11. Vì sao phải quan tâm đến UTC/timezone và request ID khi ghép logs nhiều services?
12. Một HTTP 500 thông thường có bắt buộc phát Docker lifecycle event không?
13. `docker compose events --json` khác `docker compose logs` ở loại dữ liệu?
14. `docker events --filter label=com.docker.compose.project=...` giúp thu hẹp phạm vi ra sao?
15. Vì sao event stream không phải audit database bền vững?
16. Khi `unhealthy`, Docker Engine standalone có tự restart trong mọi trường hợp không?
17. Healthcheck HTTP `/health` có chứng minh endpoint nghiệp vụ khỏe không?
18. Vì sao logs container cũ có thể không còn sau recreate/down?
19. `docker compose restart` và `docker compose up --force-recreate` khác nhau về instance identity?
20. Cách xem logging driver thực tế của container qua `docker inspect` là gì?
21. Log rotation có phải backup/log archival không?
22. Tại sao không được ghi token và password vào stdout/stderr?
23. Một `request_id` giúp phân tích lỗi qua web/API/database ra sao?
24. Khi nào cần xem cgroup/`docker stats` thay vì chỉ đọc logs?
25. Vì sao `docker compose down -v` nguy hiểm khi đang điều tra một service production?
26. Quy trình nào giúp đảm bảo thay đổi cấu hình được áp dụng và đã phục hồi?
27. Tại sao nhiều replicas cùng service có thể hiển thị health và logs khác nhau?
28. Những loại sự cố nào bắt buộc mở rộng ngoài Docker Compose monitoring?

### 15.9. Checklist trước khi vận hành một Compose project

- [ ] Docker context, project name, `-f`/`-p` và service names được xác nhận.
- [ ] Biết lệnh `docker compose ps --all` và cách lấy container IDs từng replica.
- [ ] Có healthcheck có ý nghĩa; phân biệt readiness/liveness/SLO.
- [ ] Có log stdout/stderr, format/timezone thống nhất và request/trace IDs phù hợp.
- [ ] Có thể xem logs theo `service`, `--tail`, `--since` và `--timestamps`.
- [ ] Lưu ý `logs --follow`/`events` là stream; có cách ngừng quan sát mà không dừng service.
- [ ] Biết cách xem `.State.Health`, `ExitCode`, `OOMKilled` và `RestartCount`.
- [ ] Biết cách lọc Docker Engine events bằng project label khi host có nhiều projects.
- [ ] Có collector/retention cho logs/events cần bảo toàn qua container recreate.
- [ ] Logging driver, rotation và giới hạn dung lượng disk đã được review.
- [ ] Log không vô ý chứa password/token/private key/PII; quyền đọc đã được kiểm soát.
- [ ] Có metrics ứng dụng về request error rate, p95/p99, throughput, retries và backlog.
- [ ] Có resource telemetry CPU/memory/PIDs/I/O và alert cho restart/OOM/disk pressure.
- [ ] Có incident runbook để thu evidence trước khi sửa/recreate khi khả thi.
- [ ] Mọi thay đổi và rollback được thử bằng trạng thái **cùng kết quả ứng dụng**.
- [ ] Không dùng `down -v`, `prune` hoặc xóa volumes để “fix” sự cố chưa rõ nguyên nhân.
- [ ] Có người/nhóm nhận alert và quyền thao tác đúng môi trường.

### 15.10. Bảng tóm tắt chọn công cụ

| Bạn cần biết | Công cụ khởi đầu | Xác minh bổ sung |
| --- | --- | --- |
| Project/service nào đang chạy? | `docker compose ls`, `ps --all` | `docker context ls`, `config --services` |
| App log lỗi gì gần đây? | `docker compose logs --since=10m --tail=100 SERVICE` | Correlation ID, dependency logs |
| Container đang healthy không? | `docker compose ps` | `docker inspect .State.Health` |
| Container exit vì lý do gì? | `docker compose ps --all` | `ExitCode`, `OOMKilled`, kernel/cgroup logs |
| Container đã start/stop/recreate khi nào? | `docker compose events` | `docker events --since`, deployment records |
| CPU/RAM/PIDs ra sao? | `docker stats` | Cgroup counters, application metrics |
| Log cũ sau deploy ở đâu? | Central log store nếu được cấu hình | Retention/collector/container lifecycle |
| Phục hồi đã đủ chưa? | `ps` + health + logs | Client smoke test, error rate, latency và SLO |

**Ghi nhớ:** Vận hành Compose phải nhìn **trạng thái** bằng `docker compose ps`/`docker inspect`, **nhật ký** bằng `docker compose logs` và **sự kiện vòng đời** bằng `docker compose events` hoặc `docker events` được lọc theo project. Ba nguồn không thay thế nhau: `running` chưa chắc `healthy`, `healthy` chưa chắc request không lỗi, và event stream không lưu toàn bộ logs hoặc lịch sử vĩnh viễn. Hãy ghép timestamp, container ID, service name và request ID để chẩn đoán có bằng chứng; kết hợp metrics/health/SLO, bảo vệ dữ liệu nhạy cảm và giữ logs trước khi recreate/cleanup khi cần.


