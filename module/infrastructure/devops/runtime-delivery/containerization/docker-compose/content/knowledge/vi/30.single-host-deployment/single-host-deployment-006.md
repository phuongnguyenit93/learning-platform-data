# Chuẩn bị cửa sổ bảo trì và không mặc định up bảo đảm không gián đoạn

Trong chương **Triển khai trên một host** của module **DEVOPS_DOCKER_COMPOSE**, chúng ta đã dùng Docker Compose để khai báo nhiều service, network, volume, biến môi trường, secrets, healthcheck và phụ thuộc khởi động. Bước tiếp theo là đưa một stack đang phục vụ người dùng sang phiên bản mới mà vẫn kiểm soát được thời điểm thay đổi, tác động tới request đang chạy và dữ liệu cần giữ.

Một nhầm lẫn phổ biến là coi lệnh:

```bash
docker compose up -d
```

như một cơ chế **triển khai không gián đoạn (zero-downtime deployment)**. Thực tế, `up` có thể **tạo lại container** nếu cấu hình hoặc image thay đổi. Khi một service cũ đang giữ cổng host, Compose thường phải dừng/xóa hoặc thay thế container đó để đưa container mới lên. Trong khoảng chuyển đổi, request có thể kết nối thất bại, nhận lỗi 502/503 từ reverse proxy hoặc bị ngắt giữa chừng. `-d` chỉ làm lệnh chạy ở chế độ detached; **nó không biến Compose thành một hệ thống rolling update có connection draining và load balancer**.

Vì vậy, triển khai trên một host cần **cửa sổ bảo trì**, kế hoạch kiểm tra trước/sau, đánh giá dữ liệu, phương án rollback, người chịu trách nhiệm và tiêu chí dừng. Bài này giải thích giới hạn của `up`, `--wait`, `depends_on`, `restart` và `--scale`; sau đó thực hành với stack Python HTTP + Redis để **quan sát thời gian chưa sẵn sàng khi container bị recreate**. Phần cuối cung cấp runbook dùng được làm khung cho một lần triển khai single-host có kiểm soát.

> **Phạm vi:** Ví dụ là lab trên một Docker Engine, không phải công thức zero-downtime production. Các lệnh thao tác dữ liệu cần được thực hiện trong đúng Docker context/project, trên dữ liệu thử nghiệm hoặc theo change request đã duyệt. Bài không yêu cầu cố ý ngắt dịch vụ thật hay xóa named volume để minh họa downtime.

## 1. “Ứng dụng chạy” khác “không có gián đoạn”

Một deployment có thể đạt các kết quả khác nhau:

| Mốc | Có nghĩa là | Không có nghĩa là |
|---|---|---|
| CLI trả exit code 0 cho `up -d` | Lệnh tạo/khởi chạy theo yêu cầu không báo lỗi tại thời điểm trả kết quả. | API đã sẵn sàng hoặc mọi request vẫn liên tục thành công. |
| Container có trạng thái `running` | Tiến trình chính đang tồn tại. | App đã mở cổng, kết nối database thành công hoặc nhận request được. |
| Container `healthy` | Healthcheck của container đã thành công. | Không có request nào bị rớt trong lúc thay container. |
| `docker compose up --wait` hoàn thành | CLI (nếu hỗ trợ tùy chọn) đã chờ điều kiện **running/healthy** phù hợp của service. | Có quá trình chuyển phiên bản với overlap, drain connection hoặc rollback tự động. |
| Smoke test `GET /health` thành công | Endpoint kiểm tra vừa hoạt động tại thời điểm test. | Tất cả nghiệp vụ và các session cũ đều đúng. |
| Người dùng không quan sát thấy lỗi trong một phép thử | Trong khoảng kiểm tra đó không phát hiện lỗi. | Có bảo đảm zero downtime dưới mọi tải và tình huống lỗi. |

**Zero downtime** là thuộc tính của **kiến trúc, quy trình chuyển traffic, cách ứng dụng xử lý session/connection và khả năng tương thích dữ liệu**, không phải kết quả tự động từ một tham số của `docker compose up`.

### Dòng thời gian khi một web container bị thay thế

```mermaid
sequenceDiagram
    participant O as Operator
    participant C as Compose
    participant W1 as Web phiên bản cũ
    participant W2 as Web phiên bản mới
    participant U as Client
    O->>C: up -d sau khi image/config đổi
    C->>W1: Stop (SIGTERM, hết grace nếu cần)
    W1-->>C: Container dừng
    Note over U,W2: Có thể có khoảng không có web nhận request
    U->>W1: GET /health hoặc request đang chạy
    W1--xU: Kết nối thất bại / bị ngắt
    C->>W2: Create + start
    Note over W2: App còn warmup, DB/cache chưa sẵn sàng
    W2-->>C: running
    W2-->>C: healthy sau healthcheck
    U->>W2: Request mới
    W2-->>U: HTTP 200 nếu ứng dụng hoạt động
```

Trên một host, nếu chỉ có **một instance** của service nhận HTTP và nó publish **một host port cố định**, việc recreate không nhất thiết có container khác tiếp nhận request. Ngay cả khi Docker tạo container mới nhanh, app vẫn có thể cần thời gian khởi tạo, nạp cache, kiểm tra schema hoặc thiết lập pool kết nối.

Trong một số cấu hình, Compose không cần thay container ở lần `up` tiếp theo vì mô hình và image chưa thay đổi. Điều đó **không biến `up` thành bảo đảm ổn định**: mỗi lần thay đổi khác nhau có thể dẫn tới recreate, pull image mới, thay network hoặc restart dependency.

## 2. Khi nào up có thể làm gián đoạn?

Các tình huống thường gặp:

1. **Image đổi:** một service chạy tag/digest khác hoặc image ID khác, Compose có thể recreate service.
2. **Cấu hình service đổi:** environment, command, port mapping, mount hoặc healthcheck thay đổi có thể khiến container được tạo lại để áp cấu hình.
3. **Đổi secrets/config/volume theo cách đòi hỏi recreate:** cần kiểm tra riêng từng cơ chế; sửa nội dung file bind-mounted không luôn tự tạo lại container.
4. **Một service phụ thuộc DB/cache bị thay hoặc mất kết nối:** ngay cả khi web không recreate, dependency lỗi có thể làm web ngắt chức năng.
5. **Host thiếu CPU/RAM/disk:** new image pull, container init, logging và kiểm tra health đều dùng tài nguyên của cùng host.
6. **Migrations hoặc thay đổi dữ liệu:** app cũ và mới có thể không tương thích schema, không thể rollback chỉ bằng đổi image.
7. **Cổng host cố định:** web mới và web cũ không đơn giản cùng bind một địa chỉ/cổng `127.0.0.1:8097` trên cùng Engine để nhận traffic song song.
8. **Ứng dụng không xử lý SIGTERM hợp lý:** request đang chạy có thể bị gián đoạn khi Docker stop container.

### Một số lệnh dễ bị hiểu nhầm

| Lệnh/cấu hình | Công dụng thực | Không được suy ra |
|---|---|---|
| `docker compose up -d` | Tạo/chạy và có thể recreate service đã thay đổi, trả quyền điều khiển cho terminal. | Không có downtime. |
| `docker compose up --wait` | Ở CLI hỗ trợ, chờ các service đạt trạng thái running hoặc healthy theo định nghĩa. | Có blue-green, connection draining hoặc automatic rollback. |
| `docker compose restart web` | Restart process/container hiện hữu. | Áp dụng mọi thay đổi image/environment trong YAML hoặc có zero downtime. |
| `docker compose up -d --no-build` | Không tự build image khi up. | Bảo đảm image đã test/pull đúng digest, hoặc không recreate. |
| `depends_on: condition: service_healthy` | Chờ dependency healthy khi điều phối startup. | Dependency luôn khỏe về sau hoặc không có gap khi thay web. |
| `restart: unless-stopped` | Chính sách restart tiến trình/container theo Docker Engine. | Tự chữa schema, ngắt kết nối hoặc lỗi healthcheck; tự scale khi tải cao. |
| `stop_grace_period` | Cho process thời gian dọn dẹp sau tín hiệu stop trước khi có thể bị cưỡng bức. | Có một replica khác tiếp nhận request cũ hoặc không có connection reset. |
| `--scale web=2` | Yêu cầu nhiều container cho service nếu cấu hình cho phép. | Có sẵn load balancer, tránh xung đột published port hoặc rolling update orchestration. |
| `deploy.update_config` | Mô tả chính sách update của Deploy Specification theo backend hỗ trợ. | Local `docker compose up` tự vận hành như Swarm/Kubernetes với rolling update HA. |

**Đừng lấy một bản Compose CLI cụ thể làm chân lý cho mọi host.** Khả năng hỗ trợ option, flag và semantics thực tế có thể khác theo version, Docker Engine và backend. Kiểm tra bằng `docker compose version` và `docker compose up --help` trên máy sẽ triển khai.

## 3. Tại sao single-host cần cửa sổ bảo trì?

**Cửa sổ bảo trì** là khoảng thời gian được công bố và chấp thuận để thực hiện thay đổi có khả năng ảnh hưởng dịch vụ. Nó giúp người dùng, vận hành, đội ứng dụng và stakeholder chuẩn bị cho khả năng chậm hoặc gián đoạn, thay vì giả định mọi thao tác có thể diễn ra ngay giữa giờ cao điểm.

Một cửa sổ tốt không chỉ là “20 phút để chạy lệnh”; nó có:

- **Phạm vi:** service, image version, Compose files/overrides, host/network và dữ liệu nào sẽ đổi.
- **Người chịu trách nhiệm:** ai triển khai, ai quan sát, ai quyết định rollback/stop, ai thông báo.
- **Thời gian:** bắt đầu, kết thúc, các mốc kiểm tra và giới hạn khi nào phải dừng thay đổi.
- **Tác động dự kiến:** có hay không khả năng HTTP unavailable, request bị timeout, job dừng, read-only hoặc pause writes.
- **Chỉ số mục tiêu:** RTO/RPO phù hợp, thời gian warmup, error rate, latency và các smoke tests bắt buộc.
- **Rollback/recovery:** image/digest đã chạy tốt, cấu hình trước thay đổi, backup dữ liệu và phương án ứng dụng/schema tương thích.
- **Cổng ra quyết định:** điều kiện được phép bắt đầu, điều kiện tiếp tục và điều kiện hủy/rollback.

### RTO và RPO không phải một khái niệm

- **RTO (Recovery Time Objective):** khoảng thời gian mục tiêu để khôi phục chức năng sau gián đoạn.
- **RPO (Recovery Point Objective):** lượng dữ liệu/thời gian dữ liệu có thể chấp nhận mất khi phải phục hồi từ backup/replication.

Cửa sổ bảo trì 30 phút **không có nghĩa RTO là 30 phút**, cũng không có nghĩa RPO bằng 0. RTO/RPO phải được thỏa thuận từ yêu cầu nghiệp vụ và kiểm chứng bằng diễn tập restore/failover phù hợp.

### Mẫu phân bổ thời gian tham khảo

| Mốc | Nội dung | Điều kiện chuyển bước |
|---|---|---|
| Trước cửa sổ | Phê duyệt change; kiểm tra phụ thuộc; thông báo người dùng; đóng băng thay đổi đồng thời. | Có người chịu trách nhiệm và kế hoạch rollback. |
| T−30 đến T−10 | Kiểm tra host/disk/CPU/RAM; xác nhận image; kiểm tra backup/restore; chuẩn bị dashboard/log. | Không có cảnh báo nền nghiêm trọng hoặc thiếu dung lượng. |
| T−10 đến T0 | Xác nhận phiên bản, Docker context, project, override, secrets; chuẩn bị chế độ bảo trì/read-only nếu cần. | Đúng target, bảo vệ dữ liệu, sẵn sàng cho phép triển khai. |
| T0 đến T+10 | Áp cấu hình/image, chờ readiness với timeout hữu hạn, chạy smoke tests. | Pass toàn bộ gate kỹ thuật và nghiệp vụ tối thiểu. |
| T+10 đến T+20 | Quan sát metrics, kết nối DB, lỗi, worker/job và session; kiểm tra dữ liệu. | Mức lỗi/latency trong ngưỡng chấp nhận. |
| T+20 đến kết thúc | Quyết định release/rollback, kết thúc bảo trì, cập nhật trạng thái và ghi lại bằng chứng. | Chủ sở hữu thay đổi xác nhận. |

Các mốc chỉ là **một minh họa cách lập kế hoạch**, không phải SLA mặc định. Với database migration lớn hoặc cần restore từ backup, cửa sổ phải dựa trên thời gian đã được diễn tập và có thêm đệm rủi ro.

## 4. Preflight trước khi chạm tới stack đang phục vụ

### 4.1. Xác nhận đúng Docker Engine, project và file cấu hình

Một lệnh Compose chạy sai context/project có thể khiến bạn dừng một stack khác thay vì stack dự định. Với single host, đây thường là lỗi thao tác nghiêm trọng hơn lỗi cú pháp.

Ví dụ bộ lệnh chỉ đọc:

```bash
docker context show
docker compose version
docker compose up --help
docker compose ls
docker compose -p demo-singlehost config --quiet
docker compose -p demo-singlehost ps --all
```

Ở một stack thật sử dụng nhiều `-f`, `--env-file` và `--profile`, phải truyền **đúng bộ tham số trong mọi lệnh**. Không xem `-p demo-singlehost` trong ví dụ là tên project phải áp cho hệ thống hiện có.

Cần xác minh:

- Đây là Docker Engine **trên host nào**? CLI có dùng Docker context remote không?
- Project name và service nào đang phục vụ traffic?
- Tệp Compose và override theo **thứ tự** nào? Biến nội suy đến từ đâu?
- Port binding hiện tại của web/proxy là gì? Có publish DB/admin ngoài ý muốn không?
- Named volume và bind mount trỏ tới dữ liệu nào, có file secret được bảo vệ không?
- Image hiện tại là tag gì, digest/image ID nào và đã kiểm thử chưa?
- Container có healthcheck và trạng thái healthy ở baseline không?

**`docker compose config` có thể hiện giá trị environment đã nội suy**; trên môi trường có secrets, không đẩy nguyên output vào CI logs hay issue. `config --quiet` hữu ích để kiểm tra parse mà không phải xuất toàn bộ mô hình.

### 4.2. Giữ một bản ghi nhận cấu hình trước thay đổi

Một bản ghi change nên lưu **thông tin không nhạy cảm**: version image/digest, service count, published ports, cgroup limits, dependency graph, backup ID, thay đổi dự kiến và người duyệt. Nếu phải lưu Compose config nguyên bản, cần bảo vệ vì nó có thể chứa credential, đường dẫn bí mật hoặc metadata nội bộ.

**Đừng dùng mỗi tag `latest` làm định danh rollback.** Nếu tag mutable đã bị push lại, `latest` hôm nay có thể khác `latest` ở lần triển khai trước. Với hệ thống thật, ưu tiên image theo digest đã được kiểm thử và lưu lại manifest/deployment record.

### 4.3. Kiểm tra host capacity

Trên một host, việc pull image lớn, extract layer, ghi Redis AOF/PG WAL, nén backup và khởi động ứng dụng mới **chia sẻ chung CPU/RAM/disk/I/O**.

Các yếu tố nên kiểm tra:

- Dung lượng disk/inode còn lại trên filesystem chứa Docker data root và data volume.
- CPU/memory pressure, OOM kills, swap nếu được cấu hình, giới hạn cgroup.
- Số kết nối đến database/broker và connection pool của app.
- Image mới có kích thước bao nhiêu, có cần thêm dung lượng khi pull/extract.
- Thời gian warmup và healthcheck của service, timeout proxy/load balancer.
- Backup được chụp/kiểm chứng và có đường khôi phục thực sự.

Không tự động chạy `docker system prune -a` hoặc `docker volume prune` để “lấy chỗ trống” trên host chứa dữ liệu cần giữ. Những lệnh dọn toàn cục có thể tác động image/cache/volume của stack khác và phá kế hoạch rollback.

## 5. Chuẩn bị dữ liệu và điểm rollback trước thay đổi

### 5.1. Named volume không phải backup

Nếu PostgreSQL/Redis dùng named volume, dữ liệu thường tồn tại qua `docker compose down` hoặc recreate container. Nhưng **dữ liệu được giữ không đồng nghĩa dữ liệu đã được sao lưu**:

- Một migration schema sai vẫn có thể thay đổi dữ liệu **bên trong volume**.
- Một lệnh `down --volumes` có thể xóa volume thuộc project.
- Một lỗi disk/host, ransomware hoặc operator mistake có thể ảnh hưởng volume và backup nếu chúng cùng failure domain.
- Redis persistence AOF giúp giảm rủi ro mất dữ liệu theo cấu hình, nhưng không thay việc có backup được kiểm tra restore.
- Copy trực tiếp file database đang mở mà không có phương pháp nhất quán có thể cho backup không phục hồi được.

Dùng phương thức backup **phù hợp database** (ví dụ PostgreSQL logical/physical backup hoặc snapshot được phối hợp đúng), kiểm tra checksum/restore theo quy trình và lưu ở nơi an toàn. Đừng dựa vào việc “Docker volume vẫn còn” làm kế hoạch dữ liệu.

### 5.2. Rollback ứng dụng không đồng nghĩa rollback schema

```mermaid
flowchart LR
    A["App r1 + DB schema N"] --> B["Migration N → N+1"]
    B --> C["App r2 + DB schema N+1"]
    C --> D{"r2 lỗi, đổi image về r1?"}
    D -->|"r1 tương thích N+1"| E["Có thể rollback app sau kiểm thử"]
    D -->|"r1 không tương thích N+1"| F["Cần kế hoạch roll-forward/restore khác"]
```

Nếu r2 ghi dữ liệu theo schema mới, chỉ thay lại image r1 có thể khiến r1 không đọc được database hoặc làm sai dữ liệu. Với thay đổi lớn, cân nhắc **expand–migrate–contract**: trước tiên mở rộng schema tương thích với app cũ, chuyển dữ liệu, nâng app, rồi mới xóa cấu trúc cũ ở một release sau.

Khi có migration phá tương thích hoặc mất dữ liệu, quy trình rollback phải được thiết kế riêng: backup được kiểm tra, thời điểm khóa ghi, ranh giới giao dịch, khả năng restore, RPO và phương án roll-forward. Không hứa “rollback chỉ mất một lệnh” nếu chưa đánh giá dữ liệu.

### 5.3. Phân biệt ba loại quyết định

| Quyết định | Khi nào | Điều kiện |
|---|---|---|
| **Retry startup** | Sai thứ tự start/transient dependency, app chưa ready. | Giới hạn thời gian, không che lỗi cấu hình hoặc migration. |
| **Rollback image/config** | Bản mới lỗi nhưng schema/data vẫn tương thích với bản trước. | Có đúng artifact trước đó và smoke tests sau rollback. |
| **Restore dữ liệu** | Dữ liệu đã bị thay đổi/hỏng không thể khôi phục qua đổi image. | Có phương pháp backup/restore được diễn tập, chấp nhận RPO, phê duyệt vận hành. |

Không tự xoá volume hoặc recreate database trắng để “đưa web trở lại màu xanh” nếu dữ liệu cần giữ; làm vậy có thể biến lỗi triển khai thành mất dữ liệu.

## 6. Lab: quan sát khoảng mất sẵn sàng khi Compose recreate web

Ta dựng một stack **Python HTTP web + Redis** trên một Docker Engine. Redis có healthcheck và named volume AOF để thấy dữ liệu tồn tại qua việc thay web. HTTP web có **thời gian warmup có thể điều chỉnh** bằng biến `STARTUP_DELAY`, endpoint `/health` kiểm tra Redis, endpoint `/status` trả version và endpoint `/counter` tăng giá trị trong Redis.

Khi thay `RELEASE_ID=r1` thành `r2` trong **file đầu vào CLI `release.env`**, Compose nhận ra **cấu hình environment của web đổi**. Trong lab mới, `up -d` có thể recreate web và thời gian warmup khiến HTTP tạm thời không đáp ứng. Việc thay chỉ `RELEASE_ID` **không giả lập nâng image/binary thực tế**; nó minh họa hệ quả của việc container bị thay trong quá trình phát hành.

### 6.1. Cấu trúc project

```text
single-host-window-lab/
├── compose.yaml
├── release.env
└── app/
    ├── app.py
    └── check.py
```

Tạo thư mục `app`, sau đó tạo bốn file dưới đây. Lab dùng image Python và Redis public, **không yêu cầu Python cài trên máy host**. Mã Python được bind mount **read-only** để dễ học, không phải cách đóng gói release production.

### 6.2. File release.env

```dotenv
RELEASE_ID=r1
STARTUP_DELAY=8
HOST_PORT=8097
```

Đây là **file đầu vào nội suy của Compose CLI**, nên mọi lệnh trong lab sẽ dùng `docker compose --env-file ./release.env ...`. File này không chứa password/token. Trong sản phẩm thật, cấu hình nhạy cảm nên dùng secret store; file env nội suy có thể xuất hiện trong kết quả `config`/environment container.

Giữ `HOST_PORT` không đổi ở hai phiên bản để quan sát việc thay một service có **cổng host cố định**. Nếu 8097 đã bị dùng trên Docker host, chọn một cổng trống và điều chỉnh lệnh kiểm tra cho khớp.

### 6.3. File app/app.py

```python
import json
import os
import signal
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


PORT = int(os.environ.get("PORT", "8000"))
REDIS_HOST = os.environ.get("REDIS_HOST", "cache")
REDIS_PORT = int(os.environ.get("REDIS_PORT", "6379"))
RELEASE_ID = os.environ.get("RELEASE_ID", "r1")
STARTUP_DELAY = max(0.0, float(os.environ.get("STARTUP_DELAY", "8")))


def redis_command(*items):
    # RESP protocol: demo only, commands/keys cố định, không nhận input người dùng.
    request = b"*" + str(len(items)).encode() + b"\r\n"
    for value in items:
        raw = str(value).encode("utf-8")
        request += b"$" + str(len(raw)).encode() + b"\r\n" + raw + b"\r\n"

    with socket.create_connection((REDIS_HOST, REDIS_PORT), timeout=2) as sock:
        sock.settimeout(2)
        sock.sendall(request)
        with sock.makefile("rb") as stream:
            line = stream.readline().strip()

    if line.startswith(b"+"):
        return line[1:].decode("utf-8")
    if line.startswith(b":"):
        return int(line[1:])
    raise RuntimeError("Unexpected Redis response")


def redis_ready():
    return redis_command("PING") == "PONG"


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]

        if path == "/health":
            try:
                ready = redis_ready()
            except (OSError, RuntimeError):
                ready = False
            self.send_json(200 if ready else 503, {"ready": ready})
            return

        if path == "/status":
            self.send_json(200, {"release": RELEASE_ID, "status": "serving"})
            return

        if path == "/counter":
            try:
                count = redis_command("INCR", "demo:counter")
                self.send_json(200, {"release": RELEASE_ID, "count": count})
            except (OSError, RuntimeError):
                self.send_json(503, {"error": "redis_unavailable"})
            return

        self.send_json(404, {"error": "not_found"})


def main():
    print(
        f"[web] release={RELEASE_ID} warmup_seconds={STARTUP_DELAY}",
        flush=True,
    )
    # Cố ý chờ trước khi bind HTTP để quan sát khoảng chưa sẵn sàng.
    time.sleep(STARTUP_DELAY)

    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)

    def stop(signum, frame):
        print(f"[web] signal={signum}; stopping", flush=True)
        # shutdown() phải được gọi từ thread khác serve_forever().
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    print(f"[web] listening port={PORT}, release={RELEASE_ID}", flush=True)
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()
        print("[web] stopped", flush=True)


if __name__ == "__main__":
    main()
```

Điểm cần hiểu:

- `time.sleep(STARTUP_DELAY)` nằm **trước** khi Python mở cổng 8000. Đây là một khoảng warmup **cố ý tạo cho lab**, đại diện việc khởi tạo app/connection pool. Không thêm `sleep` vô cớ vào production.
- `/health` kiểm tra đường kết nối Redis tại thời điểm request. Nó chưa kiểm tra tất cả chức năng nghiệp vụ.
- `/status` cho biết phiên bản logic đang phục vụ.
- `/counter` ghi key `demo:counter` trên Redis. Nó cho phép xác minh **dữ liệu cache/DB không cần bị xóa khi web được recreate**.
- Trong lab, Redis không có auth và HTTP server không có TLS/auth; vì vậy chỉ publish trên **loopback của Docker host**.
- Việc nhận `SIGTERM` giúp tiến trình có cơ hội dừng gọn, nhưng **không đảm bảo một request đang xử lý lâu sẽ được hoàn tất** hoặc có instance thay thế. Không dùng `ThreadingHTTPServer` này làm server production.

### 6.4. File app/check.py — smoke test one-shot

```python
import json
import os
import time
import urllib.error
import urllib.request


BASE_URL = os.environ.get("BASE_URL", "http://web:8000")
EXPECTED_RELEASE = os.environ.get("EXPECTED_RELEASE", "r1")


def fetch(path):
    with urllib.request.urlopen(BASE_URL + path, timeout=3) as response:
        return response.status, json.load(response)


def main():
    for attempt in range(20):
        try:
            status, health = fetch("/health")
            if status == 200 and health.get("ready") is True:
                break
        except (OSError, urllib.error.URLError, TimeoutError):
            pass
        time.sleep(1)
    else:
        raise SystemExit("SMOKE_FAIL: health readiness timeout")

    status, payload = fetch("/status")
    if status != 200 or payload.get("release") != EXPECTED_RELEASE:
        raise SystemExit(
            f"SMOKE_FAIL: expected={EXPECTED_RELEASE} actual={payload}"
        )

    status, counter = fetch("/counter")
    if status != 200 or not isinstance(counter.get("count"), int):
        raise SystemExit("SMOKE_FAIL: Redis counter unavailable")

    print(
        f"SMOKE_PASS release={EXPECTED_RELEASE} count={counter['count']}",
        flush=True,
    )


if __name__ == "__main__":
    main()
```

`check.py` kiểm tra **HTTP readiness, phiên bản và kết nối Redis**. Nó có vòng chờ hữu hạn thay vì giả định sau đúng một số giây service đã sẵn sàng. Lỗi hoặc kết quả sai phải khiến tiến trình test thoát mã khác 0, để pipeline ngăn việc tiếp tục phát hành.

**Giới hạn:** Smoke test trên chỉ là ví dụ; chưa xác nhận login, quyền, các API nghiệp vụ khác hoặc các giao dịch dài. Môi trường thật cần bộ kiểm thử phù hợp cùng thời gian timeout tổng thể.

## 7. compose.yaml cho stack single-host

Nội dung `compose.yaml` tại gốc lab:

```yaml
name: single-host-window-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 5s
    networks:
      - backend_net

  web:
    image: python:3.12-alpine
    working_dir: /app
    command: ["python", "app.py"]
    environment:
      PORT: "8000"
      REDIS_HOST: cache
      REDIS_PORT: "6379"
      RELEASE_ID: ${RELEASE_ID:-r1}
      STARTUP_DELAY: ${STARTUP_DELAY:-8}
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:${HOST_PORT:-8097}:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 15s
    restart: unless-stopped
    stop_grace_period: 15s
    networks:
      - frontend_net
      - backend_net

  smoke:
    image: python:3.12-alpine
    profiles: ["test"]
    working_dir: /app
    command: ["python", "check.py"]
    environment:
      BASE_URL: http://web:8000
      EXPECTED_RELEASE: ${RELEASE_ID:-r1}
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    depends_on:
      web:
        condition: service_healthy
    networks:
      - frontend_net

volumes:
  redis_data:

networks:
  frontend_net:
  backend_net:
    internal: true
```

### Giải thích cấu trúc

| Thành phần | Lý do tồn tại |
|---|---|
| `web.image: python:3.12-alpine` | Cho lab chạy mà không cần build image riêng. Production phải dùng image ứng dụng đã build/pin. |
| `RELEASE_ID: ${RELEASE_ID:-r1}` | Giá trị **được nội suy vào environment của web**; đổi nó sẽ làm cấu hình container thay đổi. |
| `STARTUP_DELAY` | Mô phỏng ứng dụng cần thời gian khởi tạo trước khi bind HTTP; không phải tính năng thật của Compose. |
| `ports: 127.0.0.1:8097:8000` | Chỉ publish web trên loopback Docker host, tránh mở ứng dụng demo ra LAN/Internet. |
| `cache.healthcheck` | Chờ Redis PING tốt trước khi start web; không tự tạo HA cho Redis. |
| `web.healthcheck` | Kiểm tra HTTP + Redis từ trong container web. Chỉ khi web mở HTTP và /health trả tốt mới healthy. |
| `depends_on` | Sắp thứ tự khi start; không bảo đảm Redis vẫn sống mãi sau deploy. |
| `restart: unless-stopped` | Chính sách restart khi process lỗi theo Engine; không restart chỉ vì container unhealthy, không cung cấp rolling update. |
| `stop_grace_period: 15s` | Cho web cơ hội dừng sạch khi stop; không duy trì request availability trong lúc web được thay thế. |
| `smoke.profiles: ["test"]` | Job test một lần không tự chạy trong `up -d` của core stack; dùng `run --rm` khi cần. |
| `redis_data` + AOF | Giữ Redis data qua recreate/down thông thường; không phải backup hoàn chỉnh. |
| `frontend_net` / `backend_net` | Smoke kết nối web theo tên service; cache ở mạng backend không publish host port. |

**Tại sao không đặt `container_name`?** Vì tên cố định cản trở scale và dễ đụng giữa nhiều project. Lab chỉ chạy một web tại một host port, nhưng không nên mang thói quen gắn tên container cố định sang production.

**Tại sao file `release.env` không tự được nạp vào container?** Vì nó dùng dưới dạng **`--env-file` của CLI**: Compose đọc giá trị rồi nội suy vào `environment` của web/smoke. Không nhầm với `env_file` dưới một service.

## 8. Chạy phiên bản r1 và xác nhận baseline

### 8.1. Preflight lab

Từ thư mục `single-host-window-lab`:

```bash
docker compose version
docker compose up --help
docker compose --env-file ./release.env config --quiet
docker compose --env-file ./release.env config --services
docker context show
```

Nếu `config --quiet` lỗi vì đường dẫn `./app` hoặc file `release.env` thiếu, hãy sửa đúng file trước khi chạy. Nếu cổng `8097` đã có ứng dụng khác sử dụng, sửa `HOST_PORT` thành cổng loopback còn trống và điều chỉnh những lệnh `curl` phía dưới.

### 8.2. Start core stack

```bash
docker compose --env-file ./release.env up -d
docker compose --env-file ./release.env ps --all
docker compose --env-file ./release.env logs --timestamps --tail=80 cache web
```

**Không mặc định** `up -d` đã chờ web healthy. Trong lab, `STARTUP_DELAY=8` khiến web cố ý chưa lắng nghe HTTP ngay sau khi container bắt đầu.

Kiểm tra từ Docker host sau khi healthcheck đã đạt:

```bash
curl -i http://127.0.0.1:8097/health
curl -i http://127.0.0.1:8097/status
curl -i http://127.0.0.1:8097/counter
```

Kết quả tham khảo:

```json
{"release":"r1","status":"serving"}
```

Lệnh `/counter` làm tăng key `demo:counter`, ví dụ:

```json
{"release":"r1","count":1}
```

Số counter thực tế phụ thuộc số lần bạn gọi. Không hard-code rằng mọi lần đầu đều bằng 1 nếu volume Redis đã có dữ liệu từ lần thực hành trước.

### 8.3. Kiểm tra bằng smoke test

```bash
docker compose --env-file ./release.env \
  --profile test run --rm smoke
```

Kết quả mong đợi:

```text
SMOKE_PASS release=r1 count=...
```

`smoke` dùng `http://web:8000` **trên Docker network**, không thông qua published host port. Nó kiểm tra đúng `RELEASE_ID` đã nội suy từ `release.env` và có thể truy cập Redis gián tiếp qua API.

**Smoke pass chỉ xác nhận những điều đã kiểm tra.** Nó không chứng minh request của người dùng đã không bị ngắt ở thời điểm startup.

## 9. Quan sát khoảng gián đoạn khi thay r1 → r2

Đây là bài thử quan trọng nhất: **đừng chạy trên ứng dụng thật hoặc dữ liệu khách hàng**. Chúng ta tạo một cửa sổ bảo trì **trong lab** và quan sát HTTP ngay trước, trong và sau khi Compose áp thay đổi environment.

### 9.1. Tạo phép đo HTTP hữu hạn

Trên terminal A của **Docker host**, chạy một vòng đo tối đa 40 lần, mỗi lần cách nhau khoảng một giây:

```bash
for i in $(seq 1 40); do
  code="$(curl -sS --connect-timeout 1 --max-time 2 \
    -o /dev/null -w '%{http_code}' \
    http://127.0.0.1:8097/health 2>/dev/null || true)"
  printf 'probe=%02d code=%s\n' "$i" "$code"
  sleep 1
done
```

Khi web healthy, status thường là `200`. Trong lúc container bị thay, bạn có thể thấy `000` do không có kết nối/không nhận được HTTP response, hoặc `503` nếu request đi tới một web/proxy trả lỗi readiness. **Không hứa luôn xuất hiện một mẫu HTTP code cố định**: nó tùy timing, host, Docker networking, retry và proxy. Nếu vòng đo kết thúc trước khi bạn đổi version, chạy lại phép đo với cùng giới hạn.

`000` ở output của `curl -w '%{http_code}'` là ký hiệu không có HTTP status code được nhận, **không phải một status chuẩn do server trả**.

### 9.2. Thay file release.env theo kế hoạch

Trên terminal B, mở `release.env` và đổi thành:

```dotenv
RELEASE_ID=r2
STARTUP_DELAY=12
HOST_PORT=8097
```

Chỉ thay hai biến `RELEASE_ID` và `STARTUP_DELAY`; giữ host port 8097 để quan sát **một địa chỉ phục vụ duy nhất**. Khi chạy trong CI hoặc máy chung, hãy đảm bảo có một người chịu trách nhiệm đổi file và không có tiến trình khác đang tự động triển khai project.

### 9.3. Áp thay đổi bằng up -d

```bash
docker compose --env-file ./release.env config --quiet
docker compose --env-file ./release.env up -d
docker compose --env-file ./release.env ps --all
docker compose --env-file ./release.env logs --timestamps --tail=100 web
```

Vì environment của `web` đổi, Compose cần áp cấu hình mới qua việc **recreate web container**. Trong khoảng web cũ bị dừng và web mới còn warmup 12 giây, đường HTTP có thể không trả response. Terminal A có thể quan sát những lần probe không phải 200. Khi web mới healthy:

```bash
curl -i http://127.0.0.1:8097/health
curl -i http://127.0.0.1:8097/status
curl -i http://127.0.0.1:8097/counter
```

Kết quả `/status` bây giờ cần có `"release":"r2"`. Counter tiếp tục tăng nhờ Redis giữ dữ liệu riêng với container web.

### 9.4. Ghi nhận bằng chứng thay vì chỉ nhìn màu xanh

| Bằng chứng | Trước deploy | Trong deploy | Sau deploy |
|---|---|---|---|
| `GET /health` | Thường 200 | Có thể 000/503/timeout | Trở lại 200 khi healthy |
| `GET /status` | `release=r1` | Có thể không kết nối | `release=r2` |
| `docker compose ps --all` | Web running/healthy | Web có thể starting/recreating tùy thời điểm | Web running/healthy |
| `logs --timestamps web` | Log r1 | Thông báo stop/start | Log r2 đang phục vụ |
| Redis `demo:counter` | Có giá trị cũ | Không bị web recreate xóa | Vẫn tăng trên cùng volume |

**Kết luận đúng của lab:** thay service đang phục vụ bằng `up -d` **có thể tạo khoảng mất sẵn sàng**, đặc biệt khi web startup lâu. Không nên diễn giải “tôi chưa thấy request fail” thành “Compose bảo đảm không có downtime”: kết quả còn phụ thuộc tần suất probe và thời điểm lấy mẫu.

## 10. up --wait giúp gì, và không giúp gì?

Một số phiên bản Docker Compose CLI có tùy chọn `--wait` và `--wait-timeout` cho `up`. **Kiểm tra trên host trước khi dùng:**

```bash
docker compose up --help
```

Nếu CLI hiển thị các flag đó, có thể chạy:

```bash
docker compose --env-file ./release.env \
  up -d --wait --wait-timeout 90
```

`--wait` chờ service đạt **running hoặc healthy** tùy healthcheck của service; nó kéo theo detached mode. `--wait-timeout 90` giới hạn thời gian chờ theo hỗ trợ CLI. Trong lab, `web` có HTTP healthcheck, nên Compose có thể chờ web trở lại healthy thay vì trả ngay khi process mới running.

**Ba điều không được suy ra từ `--wait`:**

1. Nó **không bảo đảm** quá trình dừng web cũ và start web mới không có gap. Một probe có thể đã fail **trước lúc lệnh `up --wait` trả thành công**.
2. Nó **không thay thế smoke test nghiệp vụ** hoặc đảm bảo một dependency luôn khỏe về sau.
3. Khi timeout/lỗi, nó **không đồng nghĩa Compose đã tự rollback** về web cũ. Cần xem `ps`, `logs`, image/config và thực hiện runbook phục hồi có chủ đích.

Nếu CLI không có `--wait`, dùng `up -d` rồi tự polling `/health` **có timeout hữu hạn**, theo dõi `ps/logs` và cho pipeline thất bại nếu không đạt. Tránh dùng `docker compose wait` như lệnh đợi readiness: ở Compose CLI, `wait` có ngữ nghĩa **chờ container dừng**, không phải chờ service healthy.

### Một vòng readiness check đơn giản không cần CLI --wait

Trên Bash và Docker host:

```bash
ready=0
for i in $(seq 1 30); do
  if curl -fsS --connect-timeout 1 --max-time 2 \
    http://127.0.0.1:8097/health >/dev/null; then
    ready=1
    break
  fi
  sleep 2
done

if [ "$ready" -ne 1 ]; then
  echo "READINESS_FAIL: web not ready before timeout" >&2
  exit 1
fi

echo "READINESS_PASS"
```

Đây là script kiểm tra readiness khi chạy **trong shell kiểm thử độc lập**. Nếu copy nguyên vào terminal đang có các thao tác khác, `exit 1` sẽ kết thúc shell/script tương ứng; trong CI đó là hành vi mong muốn. Với remote Docker Engine, `127.0.0.1` là loopback của host **đang publish port**, không nhất thiết là laptop đang gọi CLI.

Với production, health endpoint phải phản ánh điều kiện service cần có và việc chờ nên tính cả timeout của DNS, TLS, authentication và backend. Không tăng timeout vô hạn để che service không bao giờ ready.

## 11. Runbook triển khai single-host có cửa sổ bảo trì

Một runbook thực tế nên đủ rõ để một người khác **có quyền hạn phù hợp** có thể kiểm tra và thực hiện, không phụ thuộc trí nhớ của người triển khai.

### Giai đoạn A — chuẩn bị trước T0

1. **Xác định artifact:** image tag/digest đã build và test, release notes, migration/schema compatibility.
2. **Tạo change ticket:** phạm vi, người phụ trách, cửa sổ, tác động dự kiến, người phê duyệt và kênh thông báo.
3. **Ghi baseline:** error rate, latency p95/p99, DB connections, queue depth, healthy state, version hiện tại.
4. **Kiểm tra dung lượng host:** disk, RAM, CPU, inode, dung lượng Docker images và backup.
5. **Đảm bảo backup/restore:** backup ID, vị trí, checksum, thử restore theo mức độ rủi ro và RPO được chấp nhận.
6. **Kiểm tra secrets:** token registry cho pull, secret DB, certificate, quyền truy cập và hạn dùng; không đưa giá trị secret lên log.
7. **Xác minh context/project/ports/volumes:** không nhầm host, không publish admin/debug không cần thiết, không đụng project khác.
8. **Chuẩn bị rollback:** bản image trước đó, Compose file/env version cũ, compatibility schema và câu lệnh/thời gian dự kiến.
9. **Xác định điểm hủy:** không đủ dung lượng, backup chưa kiểm tra, baseline đang lỗi hoặc thiếu người ra quyết định → **không bắt đầu**.

### Giai đoạn B — vào cửa sổ

1. Thông báo trạng thái bảo trì cho người dùng và đội hỗ trợ theo kênh đã thỏa thuận.
2. Nếu ứng dụng có request dài, queue hoặc transaction, xác định **chế độ drain/read-only** phù hợp; không tự dừng worker đang xử lý dữ liệu quan trọng mà thiếu cơ chế checkpoint.
3. Dùng **đúng Docker context/project/Compose files/env inputs** đã được review.
4. Pull image release đã kiểm tra, không tự build phiên bản khác trong lúc deploy nếu quy trình phát hành yêu cầu artifact bất biến.
5. Áp thay đổi service từng bước, đọc mã thoát và trạng thái container.
6. Chờ readiness có hạn định; chạy smoke test kỹ thuật và nghiệp vụ.
7. Nếu có bất kỳ gate nào không đạt, dừng tiếp tục thay đổi và thực hiện quyết định retry/rollback/restore đã được duyệt.

### Giai đoạn C — xác nhận và đóng cửa sổ

1. Kiểm tra health, request success, error rate, latency và các thao tác nghiệp vụ đại diện.
2. Kiểm tra DB/schema, message backlog, background jobs và dữ liệu thay đổi trong cửa sổ.
3. Bảo đảm không còn container cũ/orphan gây tranh cổng hoặc dùng secrets cũ; dọn có chủ đích, **không xóa volume dữ liệu**.
4. Theo dõi thêm một khoảng ổn định phù hợp với tải và SLA, không chỉ một request thành công.
5. Quyết định kết thúc maintenance hoặc rollback theo tiêu chí; thông báo kết quả rõ ràng.
6. Ghi lại artifact/digest, timestamp, lệnh/commit, dashboard, sự cố và điều cần cải thiện.

### Ví dụ thông báo bảo trì ngắn

> Dự kiến bảo trì dịch vụ trong khung giờ đã thông báo để cập nhật ứng dụng trên máy chủ. Trong thời gian này, một số request có thể chậm hoặc tạm thời không thành công. Đội vận hành sẽ theo dõi tình trạng phục vụ, kiểm tra dữ liệu và thông báo khi xác nhận hệ thống ổn định.

Thông báo cho sản phẩm thật phải ghi **thời điểm, múi giờ, phạm vi, mức ảnh hưởng và kênh hỗ trợ cụ thể** theo chính sách tổ chức; không tự gán giờ hay cam kết không downtime khi chưa có cơ sở.

## 12. Triển khai image đã kiểm thử thay vì phụ thuộc tag bất biến giả

Lab thay `RELEASE_ID` để quan sát recreate, nhưng một deployment thật thường thay **image**. Nên tách rõ các pha:

```text
Build/test image theo commit
        ↓
Publish vào registry được kiểm soát
        ↓
Ghi nhận digest thật đã kiểm thử
        ↓
Preflight + backup + maintenance approval
        ↓
Pull đúng image trên Docker host
        ↓
Compose up có kiểm soát
        ↓
Readiness + smoke + monitor
        ↓
Đóng cửa sổ hoặc rollback/recovery
```

Ví dụ **chỉ để minh họa cấu hình image production**, không thay trực tiếp file lab:

```yaml
services:
  web:
    image: ${WEB_IMAGE:?WEB_IMAGE_must_be_set_to_a_tested_artifact}
    # Phần environment, network, volumes và healthcheck cần
    # được thiết kế riêng cho ứng dụng thật.
```

Giá trị `WEB_IMAGE` có thể là tag bất biến theo chính sách registry hoặc một digest `registry.example.com/team/web@sha256:...` đã được ghi lại sau test. Không chèn chuỗi placeholder vào project thật rồi kỳ vọng pull thành công.

Trong một runbook đã được chuẩn hóa, có thể tách:

```bash
# Với Compose model của ứng dụng thật, đã được review:
docker compose config --quiet
docker compose pull web
docker compose up -d --no-build
docker compose ps --all
docker compose logs --timestamps --tail=100 web
```

Khi CLI có hỗ trợ, thêm `--wait --wait-timeout <seconds>` vào `up` hoặc thay bằng readiness polling. **Phải bảo đảm lệnh pull/up dùng cùng tập `-f`, `--env-file`, `-p` và profile**, không vô tình chọn model khác. Các lệnh trên là **khung quy trình**, không thể áp vào lab Python hiện tại như một ví dụ pull ứng dụng đã build: lab dùng image Python public và bind mount code.

### Vì sao không build trực tiếp trên host production?

Build trên host đang phục vụ có thể tranh CPU/RAM/disk với ứng dụng, phụ thuộc mạng package registry và tạo artifact khó chứng minh trùng với CI. Với môi trường yêu cầu kiểm soát, nên **build một lần trên pipeline**, test image, publish digest, rồi pull chính xác artifact đã kiểm tra lên host triển khai.

Nếu do giới hạn hệ thống phải build trên host, vẫn cần đánh giá tài nguyên, downtime, source provenance, secret build và rollback trước khi chọn giải pháp đó.

## 13. Rollback lab và giới hạn rollback thực tế

### 13.1. Trở lại phiên bản mô phỏng r1

Nếu chỉ muốn thấy r1 được phục vụ lại trong lab, chỉnh `release.env`:

```dotenv
RELEASE_ID=r1
STARTUP_DELAY=8
HOST_PORT=8097
```

Rồi:

```bash
docker compose --env-file ./release.env config --quiet
docker compose --env-file ./release.env up -d
docker compose --env-file ./release.env ps --all
docker compose --env-file ./release.env \
  --profile test run --rm smoke
```

`/status` trở lại `r1`. **Nhưng thao tác này cũng có thể recreate web và gây thêm một khoảng gián đoạn**; rollback image/config không mặc nhiên nhanh hoặc không downtime. Việc Redis counter không mất cho thấy **không cần xóa named volume** chỉ để đổi release của web.

### 13.2. Khi rollback một lệnh là không đủ

Các tình huống cần kế hoạch khác:

- Release mới đã nâng database schema không còn tương thích với image cũ.
- Worker mới đã tiêu thụ và ghi job payload mới; worker cũ không đọc được.
- Session/token/cookie protocol đã đổi; người dùng phải đăng nhập lại.
- Cache/data được serialize theo định dạng mới.
- Migration ghi sai dữ liệu và rollback image không thể khôi phục.
- Host mất disk hoặc Redis/PostgreSQL storage lỗi; không thể sửa bằng thay image.

Trong những trường hợp đó, phải quyết định **roll-forward**, restore có kiểm soát, chế độ read-only hoặc giải pháp khôi phục khác. Backup/restore là một quy trình riêng, có RPO/RTO và rủi ro mất những ghi mới hơn điểm backup.

**Không dùng `docker compose down --volumes` như một thao tác rollback.** Nó có thể xóa named volumes mà hệ thống cần, biến sự cố ứng dụng thành mất dữ liệu.

## 14. Tại sao --scale, depends_on và restart không tạo zero downtime?

### 14.1. Scale web với published port cố định có thể không chạy được

Lab publish:

```yaml
ports:
  - "127.0.0.1:8097:8000"
```

Nếu yêu cầu nhiều bản sao của cùng service web trên **một Docker host**, cả hai container không thể cùng bind **một host IP:port** theo cách thông thường. Lệnh:

```bash
docker compose --env-file ./release.env \
  up -d --scale web=2
```

có thể thất bại vì xung đột cổng. Đây là **phản ví dụ để suy luận**, không nên chạy trên stack đang phục vụ nếu chưa chuẩn bị. Thêm replica cũng không tự tạo một load balancer hoặc chuyển traffic từ bản cũ sang bản mới theo readiness.

### 14.2. Khi cần giảm gián đoạn: cân nhắc reverse proxy và blue-green

Kiến trúc có thể có hai pool web **không publish cổng host riêng** và một reverse proxy/load balancer là đầu vào ổn định:

```mermaid
flowchart LR
    U["Client"] --> P["Gateway: host 443/TLS"]
    P --> B["web_blue r1: cổng nội bộ"]
    P -.-> G["web_green r2: cổng nội bộ"]
    B --> DB[("DB / broker chung")]
    G --> DB
    X["Deploy operator"] --> G
    G --> H{"readiness + smoke pass?"}
    H -->|"Có"| SWITCH["Chuyển route và drain blue"]
    H -->|"Không"| KEEP["Giữ route blue"]
```

Một quy trình blue-green trên một host thường đòi hỏi:

1. Có **tài nguyên đủ** để giữ web cũ và web mới chạy chồng lên nhau.
2. Mỗi pool có endpoint nội bộ riêng; gateway là nơi duy nhất giữ cổng host được publish.
3. Web mới đạt readiness và smoke pass **trước** khi gateway chuyển request.
4. Gateway có cơ chế đổi upstream và **drain kết nối** theo cách được kiểm chứng, tránh cắt request cũ.
5. Session, cookie, cache, websocket, job và database schema tương thích giữa hai phiên bản.
6. Có cơ chế quay lại web cũ nếu test/metric sau khi chuyển traffic lỗi.

Đây là **thiết kế kiến trúc**, không phải chức năng mà `docker compose up` tự bật chỉ từ `deploy.update_config`. Ngay cả blue-green trên một host cũng **không giải quyết host failure**; muốn HA trước lỗi cả host cần thiết kế multi-host/load balancing và data availability riêng.

### 14.3. depends_on chỉ giải quyết thứ tự ban đầu

`depends_on: condition: service_healthy` có thể giúp web không start trước khi Redis healthy lúc Compose điều phối. Nhưng:

- Redis có thể mất kết nối sau khi web đã start.
- Healthcheck Redis PING không xác nhận mọi thao tác nghiệp vụ.
- Nếu web được recreate, dependency healthy không có nghĩa request đang đi vào web cũ không bị ngắt.
- Nếu migrations có one-shot job, cần quản lý riêng `service_completed_successfully` và tính lặp lại của migration.

Ứng dụng thật cần retry/reconnect có giới hạn, idempotency, graceful shutdown và readiness đúng.

## 15. Lỗi thường gặp trong cửa sổ bảo trì

| Triệu chứng | Điều có thể xảy ra | Cách xử lý |
|---|---|---|
| `up -d` thành công nhưng HTTP trả 000 | Web đã start container nhưng chưa bind cổng hoặc container đang recreate. | Xem `ps --all`, healthcheck, `logs web`, poll readiness có timeout. |
| Reverse proxy trả 502/503 trong lúc thay web | Không còn backend ready hoặc upstream/socket cũ bị cắt. | Xem route, connection draining, số replica, healthcheck và timeline. |
| `up --wait` timeout | Web unhealthy, start chậm, dependency lỗi hoặc timeout quá ngắn. | Xem log/health; không mặc định rollback đã xảy ra. |
| `up --wait` pass nhưng người dùng vẫn báo lỗi | Có downtime trước khi pass, hoặc healthcheck chưa phủ chức năng. | Đối chiếu request logs, latency/error metrics và smoke tests. |
| Chỉ sửa YAML rồi `restart` không đổi version | Restart không áp mọi thay đổi container config/image. | Xác nhận `config` và dùng `up -d`/recreate có chủ đích. |
| Container cũ không nhận SIGTERM hoặc request bị cắt | Grace handling thiếu, stop grace quá ngắn, app request dài. | Cải thiện graceful shutdown, drain gateway và kiểm thử timeout. |
| `--scale web=2` báo port already allocated | Hai replica tranh cùng host port tĩnh. | Dùng reverse proxy và nội bộ không publish per-replica, hoặc thiết kế ingress khác. |
| Web mới ready nhưng schema/database lỗi | Healthcheck quá nông, migration chưa chạy hoặc thiếu quyền DB. | Kiểm tra version schema, migration status, DB credentials/quyền. |
| Sau rollback web về r1 vẫn lỗi | DB/data/job payload không tương thích với r1. | Thực hiện kế hoạch roll-forward/restore đã được duyệt. |
| Redis data biến mất sau cleanup | Xóa nhầm named volume, đổi project hoặc persistence lỗi. | Kiểm tra project/volume/backup; không dùng `--volumes` mù quáng. |
| Cổng localhost trên laptop không truy cập được | Docker Engine chạy remote hoặc port bind trên VM/host khác. | `docker context show`, `docker compose port` và đường SSH/tunnel nếu cần. |
| Deploy image sai dù tag đúng tên | Tag mutable bị ghi đè, pull policy không rõ hoặc chưa pull đúng digest. | Pin digest, ghi image ID/provenance, kiểm tra bằng registry/pipeline. |
| Host hết disk khi pull image mới | Layer extract và dữ liệu dùng chung filesystem. | Preflight capacity, retention/cleanup có kiểm soát; không prune toàn bộ. |
| Healthcheck unhealthy nhưng container không tự restart | Restart policy thường phản ứng tiến trình exit, không tự restart chỉ vì unhealthy. | Sửa app/health, giám sát và can thiệp theo runbook. |
| Không biết stack nào bị cập nhật | Sai context, project name, `-f` hoặc `--env-file`. | Chuẩn hóa các cờ, dùng `config`/`ps` trước lệnh thay đổi. |
| Deploy báo thành công nhưng customer error tăng | Chỉ kiểm tra trạng thái container, thiếu metrics/transaction smoke. | Theo dõi error budget, log/tỷ lệ lỗi và gate rollback. |

### Bộ lệnh chẩn đoán cho lab

```bash
docker context show
docker compose --env-file ./release.env config --quiet
docker compose --env-file ./release.env ps --all
docker compose --env-file ./release.env logs --timestamps --tail=120 web cache
docker compose --env-file ./release.env port web 8000
curl -i http://127.0.0.1:8097/health
curl -i http://127.0.0.1:8097/status
```

Nếu web đã exit, `docker compose exec web` không dùng được. Hãy xem logs/`ps --all` và container state trước; không restart lặp vô hạn để che lỗi. Với production, hạn chế chia sẻ raw output có IP/secret/metadata nội bộ.

## 16. CI và diễn tập triển khai trước cửa sổ thật

**Đừng lần đầu kiểm tra khả năng rollback trong chính cửa sổ bảo trì production.** Một môi trường CI/staging gần với production giúp thử:

- Image mới start và healthcheck pass trong thời gian dự kiến.
- Smoke/integration test đầy đủ, migration và quyền kết nối database.
- Thời gian cold start/warmup và resource peak.
- SIGTERM/graceful shutdown khi request hoặc background job đang xử lý.
- Rollback image/config r1 sau khi đã chạy r2, kiểm tra schema compatibility.
- Backup/restore trong môi trường riêng, tính thực tế của RTO/RPO.
- Sự khác nhau giữa Docker Engine/Compose CLI version của laptop và host thật.
- Tác động khi pull image trên host hạn chế disk/CPU.
- Cổng host, network, secrets và volume đã được mapping đúng.

### Một pipeline có nhiều bước, không chỉ up

```text
1. Build/pull artifact được định danh theo commit/digest
2. Dựng project CI riêng, dữ liệu test riêng
3. Kiểm tra config + health/readiness
4. Chạy smoke/integration test có timeout
5. Diễn tập recreate và ghi tỷ lệ probe lỗi
6. Kiểm tra rollback tương thích dữ liệu
7. Thu logs/metrics/biên bản
8. Cleanup đúng project, không đụng volume khác
```

Lệnh minh họa **cho một lab project CI riêng**:

```bash
docker compose --env-file ./release.env -p ci-singlehost-example \
  config --quiet

docker compose --env-file ./release.env -p ci-singlehost-example \
  up -d

docker compose --env-file ./release.env -p ci-singlehost-example \
  --profile test run --rm smoke

docker compose --env-file ./release.env -p ci-singlehost-example \
  down
```

**Đây là chuỗi khung, chưa phải pipeline có cleanup bảo đảm.** Với CI thật, dùng `finally`/`after_script` hoặc shell trap thu log/dọn project ngay cả khi test thất bại. Bởi lab có host port cố định `8097`, một project CI và một project dev **không thể cùng publish cổng đó trên cùng Docker Engine**. Cấp `HOST_PORT` riêng cho từng job hoặc làm một override CI bỏ `ports` và để test gọi `web:8000` trong network.

Nếu `--wait` được hỗ trợ, có thể dùng nó như một bước kiểm tra **có hạn định**, rồi vẫn chạy smoke test. Nếu không, dùng polling chủ động. Test fail phải trả exit code khác 0, không tiếp tục promote release.

## 17. Checklist triển khai trên một host

| Giai đoạn | Câu hỏi kiểm tra | Đạt khi |
|---|---|---|
| **Phê duyệt** | Người dùng và đội liên quan đã biết thời gian/tác động? | Có change record và người quyết định go/no-go. |
| **Target** | Đúng Docker host/context/project/Compose files? | Đối chiếu `context`, `config`, `ps` và port. |
| **Artifact** | Bản image mới đã build/test/pin digest? | Có provenance và bản cũ dùng để rollback. |
| **Capacity** | Host đủ RAM/CPU/disk cho pull, warmup, backup? | Có headroom được đo, không đang thiếu tài nguyên. |
| **Dữ liệu** | Backup phù hợp, restore đã được kiểm tra? | Có backup ID, RPO/RTO và người phụ trách DB. |
| **Tương thích** | r1/r2 và schema/job/session có thể cùng tồn tại? | Có kiểm tra/chiến lược migration. |
| **Ingress** | Người dùng có thể gặp gap? Có maintenance/drain? | Tác động được chấp thuận; route/proxy sẵn sàng. |
| **Secrets** | Credential/quyền truy cập có đủ và đúng scope? | Không lộ token trong YAML/log, không bật debug/admin port. |
| **Thực thi** | Lệnh thay đổi có timeout/readiness? | Có gate rõ và lưu lại logs/exit code. |
| **Smoke** | Gọi endpoint nghiệp vụ đại diện có thành công? | Kết quả đúng trên image mới, không chỉ health 200. |
| **Metrics** | Error rate, latency, worker/DB ổn định? | Đạt tiêu chí trong khoảng theo dõi. |
| **Rollback** | Nếu fail, có thể trở về release trước an toàn? | Có phương án đã diễn tập, tính cả schema/data. |
| **Kết thúc** | Có xác nhận sau bảo trì, thông báo và biên bản? | Người chịu trách nhiệm sign off và lưu bằng chứng. |

## 18. Bài thực hành và câu hỏi tự kiểm tra

**Bài 1 — Ý nghĩa up.** Vì sao `docker compose up -d` không mặc nhiên là zero-downtime? Những thay đổi nào có thể khiến web container bị recreate?

**Bài 2 — Running và healthy.** Một web process `running` nhưng còn warmup 12 giây. Điều gì có thể xảy ra với request? Healthcheck giúp ích gì và không giúp gì?

**Bài 3 — Ranh giới --wait.** So sánh `up -d` và `up -d --wait --wait-timeout 90` trên CLI hỗ trợ. Vì sao lệnh sau pass vẫn không chứng minh không có request nào lỗi trong giai đoạn replace?

**Bài 4 — Probe HTTP.** Trong lab, chạy vòng `curl` 40 lần trước khi đổi r1→r2. Vì sao có thể quan sát mã `000`? Nó có phải HTTP status code do server trả không?

**Bài 5 — Recreate có chủ đích.** Thay `RELEASE_ID` trong `release.env` và gọi `up -d`. Compose có thể recreate service nào? Redis named volume có cần xóa để web nhận cấu hình mới không?

**Bài 6 — Smoke test.** Tại sao `--profile test run --rm smoke` cần kiểm tra cả release ID và Redis counter? Chỉ một `curl /health` có đủ để chấp nhận release production không?

**Bài 7 — Rollback lab.** Chuyển r2 về r1. Vì sao rollback cũng có thể gây thêm downtime? Những điều kiện nào khiến rollback image không thể sửa database?

**Bài 8 — Mục tiêu bảo trì.** Giải thích RTO khác RPO thế nào. Vì sao “maintenance window 30 phút” không phải “RPO = 0”?

**Bài 9 — Backup.** Tại sao named volume Redis/PostgreSQL không phải backup? Những loại kiểm chứng nào cần có trước khi thay schema hay dữ liệu?

**Bài 10 — Lỗi cổng khi scale.** Với web publish `127.0.0.1:8097:8000`, tại sao `--scale web=2` có thể báo port conflict? Nếu muốn giữ hai phiên bản song song, cần thành phần nào?

**Bài 11 — Blue-green.** Thiết kế gateway + web_blue + web_green. Điều kiện nào phải đạt trước khi chuyển traffic? Vì sao connection draining và schema compatibility quan trọng?

**Bài 12 — SIGTERM.** `stop_grace_period: 15s` có đảm bảo request dài 60 giây hoàn tất không? Khi nào phải drain/stop nhận request mới?

**Bài 13 — Dependency.** Redis healthy khi web start, nhưng Redis tắt sau đó. `depends_on` có tự khôi phục kết nối hay restart web không? Ứng dụng cần làm gì?

**Bài 14 — Bảo mật.** Một operator muốn bật `ports: ["5432:5432"]` để debug DB và in `docker compose config` đầy đủ lên kênh chat. Rủi ro là gì và phương án ít quyền hơn là gì?

**Bài 15 — CI rehearsal.** Lập kế hoạch thử cold start, lỗi healthcheck, rollback và quá tải host trên một project staging/CI riêng. Vì sao phải giới hạn thử tải và không chạy những phép thử phá dữ liệu trên production?

**Bài 16 — Go/no-go.** Hãy viết điều kiện để hủy triển khai khi chưa có backup được xác minh, host gần hết disk, error rate baseline đã cao hoặc chưa biết image digest của bản cũ.

**Bài 17 — Lệnh có cùng scope.** Khi dùng `--env-file`, `-p`, `-f` và `--profile`, vì sao phải truyền cùng bộ tham số vào `config`, `up`, `logs`, `run` và `down`?

**Bài 18 — Khôi phục có kiểm soát.** Bản r2 tạo dữ liệu theo schema N+1 nhưng r1 chỉ hỗ trợ N. Bạn chọn rollback, roll-forward hoặc restore thế nào, và ai cần phê duyệt?

### Dọn lab mà không xóa dữ liệu

Trong đúng thư mục `single-host-window-lab`, sau khi kết thúc bài học:

```bash
docker compose --env-file ./release.env \
  --profile test down
```

`down` mặc định dừng/xóa container và network thuộc project, nhưng **giữ named volume `redis_data`**. File `release.env` và mã Python trên host cũng không bị lệnh này xóa. Khi muốn tạo môi trường test mới, hãy xác định đúng project/volume và chính sách dữ liệu trước khi dọn; **không dùng `down --volumes` chỉ để đổi release hoặc giải quyết timeout**.

## 19. Ghi nhớ

- **`docker compose up -d` không đồng nghĩa zero downtime.** Thay image hoặc config có thể recreate container, cắt kết nối cũ và tạo khoảng chưa ready; `-d` chỉ là detached mode.
- **`--wait` giúp đợi running/healthy, không rollback hoặc chuyển traffic không gián đoạn.** Healthcheck, `depends_on`, `restart` và `stop_grace_period` giải quyết các vấn đề khác nhau, không tự tạo HA.
- **Single-host cần cửa sổ bảo trì được lập kế hoạch**: tác động, lịch thông báo, người chịu trách nhiệm, backup, RTO/RPO, baseline, readiness, smoke và tiêu chí rollback.
- **Định danh artifact bằng version/digest đã test và giữ cấu hình cũ.** Rollback image không tự rollback schema/data; có thể cần expand–migrate–contract, roll-forward hoặc restore.
- **Đừng cố scale web có published host port cố định rồi kỳ vọng load balancing.** Nếu cần giảm gián đoạn, thiết kế reverse proxy, chạy chồng phiên bản, health gate và connection draining; một host vẫn là single point of failure.
- **Dữ liệu và secrets có vòng đời riêng.** Named volume không phải backup, đừng xóa volume để chữa sự cố deploy; tránh publish DB/admin port và bảo vệ credential khỏi log.
- **Đo và xác minh sau mỗi lần thay đổi** bằng `ps`, `logs`, health/readiness, kiểm thử nghiệp vụ và metrics, thay vì chỉ nhìn exit code của `up`.
