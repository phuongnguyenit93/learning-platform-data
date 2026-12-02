# Cập nhật sổ tay vận hành, chủ sở hữu và quy trình bàn giao ứng dụng

Trong chương **Bảo trì và nâng cấp** thuộc module **DEVOPS_DOCKER_COMPOSE**, biết viết `compose.yaml` và chạy `docker compose up -d` mới là một nửa công việc. Phần còn lại là **duy trì khả năng vận hành khi người triển khai ban đầu không có mặt**: người trực ca biết mình đang phụ trách dịch vụ nào, dùng đúng Docker host/context và project nào, chẩn đoán từ healthcheck/log ở đâu, bảo vệ volume và secrets thế nào, khi nào cần gọi chủ sở hữu khác, và làm sao chuyển giao quyền quyết định sau một lần nâng cấp.

Một sổ tay vận hành (*operational runbook*) không nên chỉ là danh sách lệnh Docker không có ngữ cảnh. Nó là **giao diện giữa hệ thống kỹ thuật và con người**: nêu phạm vi, quyền hạn, quy trình kiểm tra, bằng chứng cần ghi lại và những điểm phải dừng để xin quyết định. Một quy trình bàn giao (*handover*) tốt cũng không kết thúc ở việc gửi đường dẫn tài liệu. Người nhận phải **xác minh được quy trình trên một môi trường được phép**, hiểu rủi ro dữ liệu và chấp nhận trách nhiệm thông qua một tiêu chí nghiệm thu rõ ràng.

Bài này hướng dẫn cách quản lý **sổ tay có phiên bản, chủ sở hữu chính/dự phòng, ma trận trách nhiệm, kênh trực ca, escalation, thay đổi/rollback, backup/restore và biên bản bàn giao**. Lab sử dụng Python HTTP + Redis AOF với service, network, volume, file-backed secret, healthcheck và one-shot smoke test. Đường baseline chạy trên một Docker Engine hỗ trợ Linux containers; các bước dừng dependency chỉ được làm **trên dữ liệu lab**.

> **Giới hạn:** Ví dụ tên đội, vai trò, thời gian và mã phiên bản trong bài chỉ để minh họa; không đại diện cho người thật hoặc quy định nội bộ của một công ty. Hãy điền người/kênh/địa chỉ tài liệu bằng **nguồn chính thức của tổ chức**, không công bố số điện thoại cá nhân, token, mật khẩu hay đường dẫn vault nhạy cảm trong runbook được chia sẻ rộng.

## 1. Mục tiêu của một sổ tay vận hành tốt

Một người vận hành được phân quyền nhưng chưa từng viết Compose file phải có thể trả lời:

1. **Tôi đang vận hành cái gì?** Chức năng nghiệp vụ, SLA/SLO liên quan, service nào là điểm vào, service nào giữ trạng thái, dependency nội bộ và bên ngoài.
2. **Hệ thống ở đâu?** Docker context, host/Engine, Compose project, Git repository, file base/override, môi trường và image digest được phát hành.
3. **Tình trạng tốt là gì?** Endpoints health/readiness, tình trạng container, Redis/PostgreSQL connection, queue lag, error rate, latency và phép smoke test nghiệp vụ.
4. **Nếu lỗi, tôi được làm gì?** Lệnh chẩn đoán ít tác động; trình tự khoanh vùng; ngưỡng escalation; điều **không được tự ý thực hiện**.
5. **Nếu phải thay đổi, quy trình là gì?** Cửa sổ bảo trì, preflight, quyền phê duyệt, backup, test, khả năng gián đoạn, rollback và truyền thông.
6. **Dữ liệu được bảo vệ thế nào?** Named volume, backup ID, RTO/RPO, kiểm tra restore, migration compatibility, secret references.
7. **Ai chịu trách nhiệm quyết định?** Owner chính, người thay thế, trực ca, DB/platform/security owner, người có quyền approve, người được thông báo.
8. **Làm sao biết tài liệu còn đúng?** Phiên bản, ngày review, người xác thực, bằng chứng lần diễn tập cuối và cơ chế cập nhật sau thay đổi/sự cố.

**“Có wiki” chưa đủ.** Tài liệu có thể đã hết hạn nếu Compose project được đổi tên, port mapping được tách sang override, image registry di chuyển, quyền secret manager thay đổi, người trực ca nghỉ việc hoặc schema migration làm rollback cũ không còn dùng được.

### Ba tài sản nên quản lý cùng nhau

| Tài sản | Nội dung | Đối tượng sử dụng |
|---|---|---|
| **Service card / inventory** | Mô tả ứng dụng, môi trường, owner role, kênh trực ca, RTO/RPO, repository, Docker host/context, đường dẫn runbook. | On-call, SRE/platform, quản lý thay đổi. |
| **Operational runbook** | Lệnh và điều kiện sử dụng, kiểm tra baseline, sự cố, deploy, rollback, backup/restore, cảnh báo không an toàn. | Người trực tiếp thao tác theo quyền. |
| **Handover record** | Ai chuyển/nhận, phạm vi, thay đổi đang mở, access checklist, kết quả diễn tập, rủi ro còn lại, ngày/phiên bản nghiệm thu. | Owner cũ/mới, người phê duyệt, audit. |

Có thể lưu phần **không nhạy cảm** trong repository cùng Compose files và liên kết tới hệ thống ticket/CMDB/on-call roster. Không sao chép toàn bộ bí mật hoặc thông tin liên hệ riêng tư vào nhiều bản runbook không kiểm soát.

## 2. Owner không chỉ là người đã tạo container

Một Compose project có thể có các vai trò chủ sở hữu khác nhau:

| Vai trò | Trách nhiệm tiêu biểu | Không nên mặc định đồng nhất với |
|---|---|---|
| **Service owner (accountable)** | Tính đúng nghiệp vụ, mức độ chấp nhận rủi ro, SLO/SLA, quyết định release/rollback và thứ tự ưu tiên. | Người chạy `docker compose up` lần gần nhất. |
| **Technical owner / maintainer** | Sửa app, review image/Compose config, integration tests, schema compatibility, release notes. | Chủ tài khoản root của Docker host. |
| **Platform/host owner** | Docker Engine, OS patches, disk/cgroup/network, registry access, host backups, bảo vệ daemon và runbook host. | Người sở hữu logic của app. |
| **Data owner / DBA** | Backup/restore database, migration, retention, data access, RPO và kiểm tra tính nhất quán. | Người đang trực app lúc 2 giờ sáng. |
| **Security/IAM owner** | Secret management, cấp/thu hồi quyền, incident security, chứng chỉ và audit. | Người biết mật khẩu production. |
| **On-call primary/secondary** | Tiếp nhận alert, triage, khôi phục trong runbook, escalation và bàn giao ca. | Người có quyền thay đổi schema hoặc phá dữ liệu. |
| **Incident commander/change approver** | Điều phối liên nhóm, chấp thuận hành động rủi ro, truyền thông và quyết định đóng sự cố. | Người có shell mở sẵn trên host. |

Có thể một nhóm nhỏ kiêm nhiều vai trò, nhưng **trách nhiệm và quyền thực thi phải được ghi rõ**. Người on-call không nên phải đoán ai được quyền chạy `down --volumes`, restore database hay rotate encryption key. Mỗi quy trình rủi ro cao cần **đầu mối có thẩm quyền** và phương án thay thế.

### Ma trận RACI tham khảo

`R` = Responsible (thực hiện), `A` = Accountable (chịu trách nhiệm cuối), `C` = Consulted (cần tham vấn), `I` = Informed (được thông báo).

| Hoạt động | Service owner | Platform/host | Data owner | Security/IAM | On-call |
|---|---|---|---|---|---|
| Phê duyệt release ứng dụng | **A** | C | C khi đụng schema | C khi tăng rủi ro | R trong cửa sổ đã phê duyệt |
| Sửa Engine, disk, network host | I | **A/R** | C khi đụng storage | C khi thay quyền | R cho bước triage được phép |
| Backup/restore dữ liệu | C | R cho storage nếu cần | **A/R** | C nếu dữ liệu nhạy cảm | I hoặc R theo runbook |
| Rotate secret production | C | C | C nếu DB credential | **A/R** | I và xác nhận smoke |
| Tiếp nhận và điều phối alert | A về tác động nghiệp vụ | C | C khi DB lỗi | C khi security incident | **R** cho triage |
| Review runbook và nghiệm thu bàn giao | **A** | R/C phần host | R/C phần data | R/C phần quyền | **R** diễn tập |

Đây là **mẫu để thảo luận**, không phải sơ đồ phân quyền tự áp dụng cho mọi tổ chức. Một dòng công việc nên có **đầu mối A rõ ràng**, đặc biệt khi hành động có thể làm mất dữ liệu hoặc gián đoạn dịch vụ. Ghi quyết định thật ở hệ thống quản trị chính thức, không chỉ trong một bảng Markdown sao chép nhiều nơi.

## 3. Cấu trúc một runbook có thể kiểm tra được

Thay vì một trang dài toàn kinh nghiệm cá nhân, tổ chức tài liệu theo các phần ổn định:

1. **Header quản trị tài liệu:** mã/tên runbook, ứng dụng, môi trường, revision, ngày review, owner role, reviewer, trạng thái hiệu lực.
2. **Service inventory và sơ đồ phụ thuộc:** entrypoint, service, database/cache/queue, external APIs, network, ports, volumes, secrets.
3. **Danh tính triển khai:** Docker context/host, project name, working directory, source commit, image digest, tập cờ `-f`, `--env-file`, `--profile`.
4. **Access policy:** ai được đọc log, ai được exec, ai có quyền deploy/restore, kênh cấp quyền tạm thời và audit.
5. **Healthy baseline:** lệnh `ps`/`logs`/`port`, healthcheck, readiness, số liệu SLO, smoke tests, ngưỡng chấp nhận.
6. **Triage theo triệu chứng:** app down, dependency unhealthy, OOM, disk full, port conflict, secrets/registry failure.
7. **Standard operations:** xem status, đọc log, khởi chạy/sửa config, restart có kiểm soát, quản lý profiles, cleanup.
8. **Release/rollback:** preflight, backup, maintenance window, cấu hình/app version, health/smoke gates, dữ liệu tương thích.
9. **Backup/restore:** loại dữ liệu, backup ID/khả năng truy xuất, thời điểm, RPO/RTO, quyền restore, kiểm thử.
10. **Escalation và communication:** severities, kênh trực, thời hạn phản hồi theo policy, người phê duyệt, update sau sự cố.
11. **Change history, known issues và review cadence:** thay đổi gần nhất, rủi ro chưa đóng, drift, bản runbook đã diễn tập.

### Một dòng lệnh cần đi cùng điều kiện và xác nhận

Không đủ nếu viết:

```bash
docker compose down
```

Một đoạn runbook tốt phải nêu:

- **Khi nào được dùng:** project cần tháo trong cửa sổ có phê duyệt; không đang phục vụ traffic hoặc job chưa checkpoint.
- **Phạm vi chính xác:** context, project name, bộ `-f`, `--env-file` và profile áp dụng.
- **Dữ liệu nào bị tác động:** `down` thông thường giữ named volume, nhưng container và network bị tháo; external dependencies vẫn là bài toán khác.
- **Điều cấm:** không thêm `--volumes`, không xóa volume hoặc chạy `docker system prune` theo phản xạ.
- **Bằng chứng sau lệnh:** `ps --all`, health/monitoring, trạng thái upstream và bản ghi ticket.
- **Điểm gọi người có thẩm quyền:** nếu phát hiện sai context, dữ liệu chưa backup, gateway còn nhận traffic hoặc số liệu không đạt.

**Sổ tay không nên biến một thao tác nguy hiểm thành một dòng lệnh dễ dán chạy mà thiếu cảnh báo.**

## 4. Định danh stack Compose: ngăn thao tác nhầm project

Một runbook phải chỉ ra **đầy đủ những gì quyết định Compose model và phạm vi thao tác**.

| Thành phần | Ví dụ | Vì sao cần ghi |
|---|---|---|
| Docker context | `docker context show` | CLI có thể trỏ tới remote Engine, không phải laptop. |
| Working directory | Thư mục repo được checkout từ commit release | Ảnh hưởng đường dẫn CLI `--env-file` và file tương đối. |
| Base file | `-f compose.yaml` | Nguồn định nghĩa service/network/volume. |
| Override | `-f overlays/local.yaml` | Có thể mở host port, đổi image, mount, policy. |
| Input interpolation | `--env-file ./env/lab.env` | Nội suy biến như `${HOST_PORT}`, `${RELEASE_ID}`. |
| Project name | `-p ops-handover-demo` | Scope container/network/named volume mặc định. |
| Optional profiles | `--profile test` | Chọn smoke/debug jobs; không phải môi trường độc lập. |
| Artifact | Image tag, digest, commit | Quyết định version thực tế có thể deploy/rollback. |
| External resources | Network/volume external, registry, secret store | Không nhất thiết bị Compose project quản lý vòng đời. |

**`docker compose ps` và `docker compose -p other-project down` không phải hai lệnh nhắm cùng tài nguyên.** Không suy project name từ tên folder nếu runbook đã chọn `-p` tường minh. Nếu file có `name:`, hoặc environment đặt `COMPOSE_PROJECT_NAME`, phải hiểu thứ tự ưu tiên của CLI/project settings.

### Bộ cờ canonical

Một mẫu lệnh nên được ghi **đúng thứ tự và dùng lại nguyên bộ**:

```bash
docker compose \
  --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  config --quiet
```

Từ `config` sang `up`, `ps`, `logs`, `exec`, `run` hay `down` phải giữ cùng `--env-file`, `-p` và `-f` trừ khi có lý do được duyệt. Đặc biệt, **biến nội suy được giải quyết trước khi service chạy** và thứ tự `-f` ảnh hưởng merge/đường dẫn.

### Không nhầm “có container” với “đúng trạng thái ứng dụng”

- `running` chỉ chứng minh process container còn chạy.
- `healthy` chứng minh healthcheck đã đạt điều kiện được cấu hình tại thời điểm đó.
- `depends_on: condition: service_healthy` giúp điều phối startup, **không tự chữa dependency chết về sau**.
- `up -d` có thể recreate container và tạo khoảng không sẵn sàng; `--wait` nếu hỗ trợ chỉ chờ trạng thái running/healthy, **không đảm bảo không gián đoạn**.
- Log một request thành công chưa chứng minh mọi luồng nghiệp vụ hoạt động; cần smoke/integration tests và metrics.

## 5. Lab mô phỏng bàn giao một ứng dụng Compose

Lab có hai service lõi:

- **`cache`** dùng Redis AOF, healthcheck và named volume để lưu `lab:counter`.
- **`web`** là Python HTTP API, có `/live`, `/ready`, `/info`, `/counter` và endpoint `/ops` yêu cầu token demo. Nó kết nối Redis qua network backend.
- **`smoke`** là test một lần, thuộc profile `test`, kiểm tra health/version **không thay dữ liệu**.
- **`secrets/ops_token.txt`** chỉ cấp cho web, không đưa giá trị vào YAML, log hoặc runbook.
- **Override** riêng chỉ publish web trên loopback Docker host.

Mục tiêu là để **người bàn giao và người nhận** cùng thực hành: kiểm tra đúng Engine/project, tìm service unhealthy, gọi smoke, đối chiếu dữ liệu bền vững, thấy giới hạn của restart/rollback và hoàn thiện biên bản trách nhiệm. Không bắt buộc cài Python trên host vì Python chạy trong container.

### 5.1. Cấu trúc thư mục

```text
ops-handover-lab/
├── compose.yaml
├── overlays/
│   └── local.yaml
├── env/
│   └── lab.env
├── secrets/
│   └── ops_token.txt           # KHÔNG commit, không đưa vào runbook
├── app/
│   └── server.py
└── RUNBOOK.md                  # mẫu nội dung ở phần 9, tạo khi thực hành
```

Lệnh shell trong lab ưu tiên **Bash trên Linux/macOS/WSL2** với `openssl` và `curl`. Nếu dùng PowerShell, điều chỉnh cú pháp tạo token, biến môi trường và vòng lặp. Các lệnh `curl` dùng loopback của **Docker host**; với remote Engine, bạn phải truy cập đúng host hoặc sử dụng đường kết nối được phép, không tự mở cổng production.

### 5.2. Biến môi trường không nhạy cảm

Tạo `env/lab.env`:

```dotenv
APP_ENV=handover-lab
RELEASE_ID=r1
HOST_PORT=8092
```

Đây là nguồn giá trị để Compose CLI nội suy. Nó **không phải secret manager** và không mặc nhiên nạp mọi biến vào container. Các giá trị trong file đều là dữ liệu demo không bí mật; nếu về sau một biến được thay thành password/token, file phải được phân loại lại.

### 5.3. Token lab riêng, không xuất vào log

Từ gốc `ops-handover-lab`:

```bash
mkdir -p secrets
umask 077
openssl rand -hex 32 > secrets/ops_token.txt
```

Secret này chỉ dùng để chứng minh rằng một runbook nên ghi **cách cấp quyền/khôi phục secret** chứ không sao chép secret value. Không gửi file token vào ticket, chat hoặc kho Git; thêm `secrets/` vào `.gitignore` của repository thực hành nếu bạn tạo Git repo. `.gitignore` không xóa secret đã từng được Git track.

Với Docker Desktop/rootless Engine, quyền file-backed secrets có thể khác Linux native; bảo đảm process được cấp quyền đọc mà không mở quyền quá rộng trên host. Không sử dụng token thật từ môi trường khác để thử lab.

### 5.4. Python API: app/server.py

```python
import hmac
import json
import os
import signal
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


PORT = int(os.environ.get("PORT", "8000"))
REDIS_HOST = os.environ.get("REDIS_HOST", "cache")
RELEASE_ID = os.environ.get("RELEASE_ID", "r1")
APP_ENV = os.environ.get("APP_ENV", "handover-lab")
TOKEN_PATH = os.environ.get("OPS_TOKEN_FILE", "/run/secrets/ops_token")

with open(TOKEN_PATH, encoding="utf-8") as secret_file:
    OPS_TOKEN = secret_file.read().strip()

if not OPS_TOKEN:
    raise SystemExit("Missing ops token")


def redis_command(*args):
    payload = f"*{len(args)}\r\n".encode("ascii")
    for item in args:
        encoded = str(item).encode("utf-8")
        payload += f"${len(encoded)}\r\n".encode("ascii")
        payload += encoded + b"\r\n"

    with socket.create_connection((REDIS_HOST, 6379), timeout=2) as conn:
        conn.settimeout(2)
        conn.sendall(payload)
        with conn.makefile("rb") as stream:
            reply = stream.readline().strip()

    if reply.startswith(b"+"):
        return reply[1:].decode("utf-8")
    if reply.startswith(b":"):
        return int(reply[1:])
    raise RuntimeError("Redis response error")


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, value):
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        route = self.path.split("?", 1)[0]

        if route == "/live":
            self.respond(200, {"process": "running"})
            return

        if route == "/ready":
            try:
                ok = redis_command("PING") == "PONG"
            except (OSError, RuntimeError):
                ok = False
            self.respond(200 if ok else 503, {"ready": ok})
            return

        if route == "/info":
            self.respond(
                200,
                {"release": RELEASE_ID, "environment": APP_ENV},
            )
            return

        if route == "/counter":
            try:
                count = redis_command("INCR", "lab:counter")
                self.respond(200, {"counter": count})
            except (OSError, RuntimeError):
                self.respond(503, {"error": "cache_unavailable"})
            return

        if route == "/ops":
            supplied = self.headers.get("X-Ops-Token", "")
            if not hmac.compare_digest(supplied, OPS_TOKEN):
                self.respond(403, {"error": "forbidden"})
                return
            self.respond(200, {"ops": True, "release": RELEASE_ID})
            return

        self.respond(404, {"error": "not_found"})


def main():
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)

    def stop(signum, frame):
        print(f"[web] signal={signum}; stopping", flush=True)
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    print(f"[web] started release={RELEASE_ID}", flush=True)
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
```

Giải thích cho runbook:

- `/live` chỉ xác nhận HTTP process đang lắng nghe; **không kiểm tra Redis**.
- `/ready` mới thử kết nối `cache:6379` và phản ánh dependency readiness; nếu Redis lỗi, web vẫn có thể `running` nhưng healthcheck báo unhealthy.
- `/info` cho biết phiên bản logic, **không xuất token**.
- `/counter` là thao tác **có ghi dữ liệu Redis**. Không dùng endpoint ghi để làm smoke test lặp liên tục trên dữ liệu thật.
- `/ops` nhận token qua header; trả 403 nếu thiếu/sai. Đây là ví dụ authentication rất đơn giản, **không phải mẫu admin API an toàn cho Internet**: thiếu TLS, quyền theo người dùng, rate limit và audit chi tiết.
- SIGTERM có xử lý để HTTP server dừng gọn hơn, nhưng **không cam kết hoàn tất mọi request dài** hoặc zero downtime.
- Lệnh Redis RESP tối giản dùng chỉ để minh họa; workload production cần client library, timeout/retry/idempotency và auth phù hợp.

### 5.5. File compose.yaml

```yaml
name: ops-handover-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - backend_net
    labels:
      com.example.ops.owner-role: "data-operations"
      com.example.ops.runbook: "RUNBOOK.md"

  web:
    image: python:3.12-alpine
    working_dir: /app
    command: ["python", "server.py"]
    environment:
      PORT: "8000"
      REDIS_HOST: cache
      APP_ENV: ${APP_ENV:-handover-lab}
      RELEASE_ID: ${RELEASE_ID:-r1}
      OPS_TOKEN_FILE: /run/secrets/ops_token
    secrets:
      - ops_token
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s
    stop_grace_period: 15s
    restart: unless-stopped
    networks:
      - web_net
      - backend_net
    labels:
      com.example.ops.owner-role: "application-operations"
      com.example.ops.runbook: "RUNBOOK.md"

  smoke:
    image: python:3.12-alpine
    profiles: ["test"]
    command:
      - python
      - -c
      - |
        import json
        import urllib.request
        for path in ("/ready", "/info"):
            with urllib.request.urlopen(
                "http://web:8000" + path, timeout=3
            ) as response:
                assert response.status == 200
                data = json.load(response)
            if path == "/ready":
                assert data["ready"] is True
            else:
                assert data["release"]
            print("SMOKE_OK", path, data)
    depends_on:
      web:
        condition: service_healthy
    networks:
      - web_net

networks:
  web_net:
  backend_net:
    internal: true

volumes:
  redis_data:

secrets:
  ops_token:
    file: ./secrets/ops_token.txt
```

**Lưu ý về metadata ownership:** Labels `com.example.ops.owner-role` chỉ để **giúp tìm nguồn runbook**, không tự thực thi RBAC, không tự tạo ca trực và không chứng minh ai có quyền xử lý sự cố. Các label có thể đọc qua Compose config/inspect. Không đưa số điện thoại cá nhân, bearer token, password hay thông tin liên hệ riêng tư vào Docker labels.

Trong lab, `web` tham gia `web_net` và `backend_net` vì cần phục vụ smoke và kết nối cache; `cache` chỉ ở backend. Redis không publish host port 6379. `backend_net.internal: true` là một lớp cách ly mạng theo backend, không thay xác thực Redis hay phân quyền app.

**Vòng đời dữ liệu:** Named volume `redis_data` lưu AOF để bộ đếm còn qua recreate/down thông thường. Nó không phải backup độc lập và không bảo vệ khỏi host disk failure hoặc thao tác xóa volume.

### 5.6. Override và port cục bộ

Tạo `overlays/local.yaml`:

```yaml
services:
  web:
    ports:
      - "127.0.0.1:${HOST_PORT:-8092}:8000"
```

Chúng ta **không publish web trong file base**; override phục vụ lab mới gắn loopback port. Không đưa cấu hình demo hoặc endpoint `/ops` lên Internet. Trong production, một ingress/gateway có TLS, authentication, audit, network policy và quyền ứng dụng phù hợp là bài toán riêng.

Nếu Docker context trỏ remote host, `127.0.0.1` của published port thuộc **host chạy Engine**, không mặc định laptop chạy Docker CLI. Runbook phải nêu rõ nơi kiểm tra và đường truy cập được phép.

## 6. Chạy và ghi baseline cho người nhận bàn giao

Tất cả lệnh trong mục này chạy **từ gốc `ops-handover-lab`**. Trong lab dùng project `ops-handover-demo` tường minh để tránh nhầm với những Compose project khác.

### 6.1. Preflight

```bash
docker context show
docker compose version
docker info --format '{{.OSType}}/{{.Architecture}}'

docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  config --quiet
```

Chỉ khi YAML và file secret/source tồn tại, Docker Engine đang hỗ trợ Linux containers và cổng 8092 chưa bị chiếm, mới tiếp tục. `config --quiet` **không xác nhận ứng dụng healthy**; nó chỉ xác nhận Compose model parse/nội suy hợp lệ.

### 6.2. Start service và đọc trạng thái

```bash
docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  up -d

docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  ps --all
```

Trên project mới, `web` và `cache` được start; `smoke` không tự chạy nếu profile `test` chưa được chọn. Redis có thể cần vài giây để healthy, web có thể còn trong trạng thái starting.

Kiểm tra log có giới hạn:

```bash
docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  logs --timestamps --tail=80 web cache
```

**Không dump toàn bộ log nếu có dữ liệu nhạy cảm**; đánh giá xem app có vô tình log token, query hoặc dữ liệu người dùng không trước khi chia sẻ.

### 6.3. Xác minh cổng và endpoint

```bash
docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  port web 8000

curl -i http://127.0.0.1:8092/live
curl -i http://127.0.0.1:8092/ready
curl -i http://127.0.0.1:8092/info
curl -i http://127.0.0.1:8092/ops
```

Kết quả mong đợi khi service bình thường:

| Kiểm tra | Kết quả dự kiến | Phạm vi chứng minh |
|---|---|---|
| `/live` | HTTP 200 | Web process nhận request. |
| `/ready` | HTTP 200, `ready=true` | Web ↔ Redis PING hoạt động tại thời điểm gọi. |
| `/info` | `release=r1`, `environment=handover-lab` | Version/config runtime đúng với `env/lab.env`. |
| `/ops` không token | HTTP 403 | Endpoint không trả thông tin ops khi không có token. |
| `docker compose port web 8000` | `127.0.0.1:8092` | Port binding hiện tại phía Docker host. |

Nếu đã export `RELEASE_ID` hoặc `HOST_PORT` trong shell, giá trị đó có thể được Compose dùng ưu tiên hơn file env. **Không coi bảng kỳ vọng là bằng chứng**, luôn đối chiếu `config` và runtime.

### 6.4. Smoke test one-shot

```bash
docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  --profile test run --rm smoke
```

Smoke kiểm tra `/ready` và `/info` qua Docker DNS `web:8000`. Kết quả có `SMOKE_OK` và exit code 0 khi pass. Nó **không tăng counter và không cần secret**. Trong production, nên có một tập smoke test **không thay đổi dữ liệu thật** và bộ test nghiệp vụ riêng ở staging/CI.

### 6.5. Kiểm tra dữ liệu bền vững bằng key vô hại

Chỉ trong lab:

```bash
curl -i http://127.0.0.1:8092/counter

docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  exec cache redis-cli GET lab:counter
```

Counter lưu trên Redis `redis_data`. Nếu thay `RELEASE_ID` và recreate web, counter không phải reset. Bản runbook cần nêu **dữ liệu cần giữ nằm ở đâu** và những thao tác nào là thay đổi dữ liệu, để người nhận không vô tình dùng `down --volumes` như một bước sửa lỗi.

## 7. Sổ tay thao tác: mô tả lệnh, bằng chứng và điểm dừng

### 7.1. Khung chuẩn cho một thao tác

Mỗi mục runbook nên có những trường sau:

| Trường | Cần ghi |
|---|---|
| **Mục đích** | Khắc phục triệu chứng nào, dữ liệu/service nào được phép tác động. |
| **Điều kiện** | Context, project, account/role, change window và backup status. |
| **Lệnh** | Bộ cờ Compose đầy đủ, không có credential inline; phân biệt read-only/mutating. |
| **Tác động** | Có recreate/downtime/ghi dữ liệu/xóa container hay không. |
| **Xác minh** | Health, smoke, metrics, logs, phiên bản, DB consistency. |
| **Stop/escalate** | Điều kiện bất thường, ngưỡng lỗi, ai quyết định. |
| **Ghi nhận** | Ticket, thời gian, artifact, kết quả, người thao tác/reviewer. |

Ví dụ, `docker compose restart web` có thể **làm gián đoạn** và **không áp image/environment mới đã sửa trong YAML**. Không được mô tả nó như một “refresh config không ảnh hưởng người dùng”.

### 7.2. Phân loại lệnh theo mức rủi ro

| Nhóm | Lệnh ví dụ | Kiểm soát |
|---|---|---|
| **Đọc mô hình** | `config --quiet`, `config` nếu không chứa secret, `ps --all`, `port` | Thường dùng trong triage; không phát tán output nhạy cảm. |
| **Đọc runtime** | `logs --tail=80`, `docker inspect` theo trường cần thiết | Log/inspect có thể lộ metadata/secret; phân quyền và lọc. |
| **Đọc qua API** | `GET /live`, `GET /ready`, `GET /info` | Theo luồng ingress được phép, không giả định localhost nằm trên laptop. |
| **Tác động có thể gián đoạn** | `up -d`, `restart`, `stop`, `start`, `down` | Change/incident runbook, thông báo và quan sát tác động. |
| **Tác động dữ liệu** | Migration, Redis `SET/DEL`, `rm`, restore từ backup | Quyền data owner, backup/consistency và rollback rõ. |
| **Phá hủy cao** | `down --volumes`, volume prune, system prune, xóa DB cluster | Không dùng như “khắc phục nhanh”; phê duyệt chuyên biệt. |
| **Quyền truy cập** | Docker socket, privileged, secrets rotation, daemon permissions | Theo IAM/security và audit; không đưa token vào ticket. |

**Lưu ý:** `docker compose config` có thể hiện giá trị environment đã nội suy; với môi trường có secret, chỉ xuất phần cần thiết hoặc dùng `config --quiet` khi đủ. `docker inspect` không phải một bản ghi có thể chia sẻ công khai vô điều kiện.

## 8. Runbook triage theo triệu chứng

Một runbook có giá trị cần thể hiện cả **trình tự** lẫn **điểm dừng**, tránh “restart toàn bộ” trước khi biết nguyên nhân.

### 8.1. Web unavailable

**Triệu chứng:** request timeout, 502/503 từ gateway hoặc `/live` không nhận HTTP.

Quy trình:

1. Xác nhận **Docker context, host, project** và trạng thái incident/change.
2. Dùng `ps --all` để xem `web` có đang restart/exit/recreate không.
3. Xem `logs --timestamps --tail=... web`, tìm lỗi bind port, thiếu file, không đọc được secret, OOM.
4. Xem `port web 8000` và mapping gateway, phân biệt localhost của Engine với laptop.
5. Nếu web running, gọi `/live` và `/ready` để phân biệt process với dependency.
6. Chỉ sau khi xác định nguyên nhân và quyền, cân nhắc `up -d`/restart hoặc rollback; **ghi nhận tác động gián đoạn**.
7. Chạy smoke + metrics; nếu không đạt trong timeout đã quy định, **escalate** thay vì retry vô hạn.

### 8.2. Web running nhưng unhealthy

**Triệu chứng:** `web` vẫn running, `/live` 200 nhưng `/ready` 503.

Trong lab, khả năng cao Redis không sẵn sàng. **`depends_on` chờ dependency lúc start, không bảo đảm dependency luôn chạy tốt về sau**. Kiểm tra `cache` trước:

```bash
docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  ps --all

docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  logs --timestamps --tail=100 cache
```

Nếu Redis có vấn đề về disk/AOF/permission hoặc resource, **restart web không chữa nguồn lỗi**. Nếu là môi trường production có data quan trọng, cần data owner trước khi can thiệp vào Redis persistence.

### 8.3. Diễn tập sự cố dependency chỉ trong lab

Đây là bước **tùy chọn, chỉ trên project demo**. Không dừng cache trên project có người dùng thật:

```bash
docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  stop cache
```

Kiểm tra `/live` và `/ready`:

```bash
curl -i http://127.0.0.1:8092/live
curl -i http://127.0.0.1:8092/ready
```

Trong lab, `/live` có thể vẫn 200 trong khi `/ready` trả 503 do Redis mất kết nối. Đây là bằng chứng **process liveness khác dependency readiness**. Khôi phục cache của lab:

```bash
docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  start cache
```

Chờ Redis healthy, gọi lại `/ready` và chạy smoke. **Không giả định `start` tự khôi phục một Redis AOF bị hỏng**; nếu log báo lỗi dữ liệu, escalation tới data owner theo runbook.

### 8.4. Host đầy disk hoặc container bị OOM

Trước khi làm lệnh dọn:

- Xác định có nhiều Compose projects trên cùng Engine không.
- Kiểm tra memory/cgroup limits, `docker stats --no-stream` (đọc số liệu ở thời điểm đo), logs sự kiện OOM/disk.
- Kiểm tra volume data, log rotation, image layers và filesystem backing Docker data.
- Đánh giá image pull/build gần đây và backup jobs đang tranh disk.
- Nếu cần giải phóng dung lượng, chọn **đúng đối tượng an toàn** và có quyền; không chạy `docker system prune -a` hoặc `docker volume prune` trên host có nhiều ứng dụng thiếu review.
- Sau thay đổi, quan sát error rate, latency, Redis AOF và health; không chỉ nhìn container running.

Runbook host cần liên kết tới **quy trình platform owner**, không tự hướng dẫn mọi on-call can thiệp vào filesystem của Docker daemon.

### 8.5. Secret hoặc registry access lỗi

Một lỗi `permission denied` khi đọc secret file, image pull `unauthorized` hay certificate hết hạn cần:

1. Xác định service nào chịu ảnh hưởng, source file/secret reference nào cần dùng.
2. Kiểm tra quyền theo IAM/secret manager của môi trường, **không in giá trị secret**.
3. Liên hệ security/platform owner nếu thiếu quyền hoặc cần rotation.
4. Nếu phải thay password DB, **đổi credential trong DB thật**, không chỉ thay file env/secret trong Compose.
5. Chạy smoke và kiểm tra consumer sau khi hoàn tất thay đổi.
6. Ghi incident/change ID và audit mà không đính kèm token/private key.

## 9. Mẫu nội dung RUNBOOK.md cho lab

Phần dưới đây là mẫu có thể dùng làm **khung** để người nhận điền các đầu mối thật qua nguồn nội bộ. Trong học tập, tạo `RUNBOOK.md` nếu cần; đây không phải yêu cầu sửa file ngoài bài được giao trong STEP 4.

### 9.1. Thẻ nhận dạng

```markdown
# Runbook: ops-handover-demo

- Service: Python web + Redis (lab)
- Purpose: demo handover, không có dữ liệu khách hàng
- Environment: local lab, Linux containers
- Source of truth: repository/commit đã review (điền khi áp dụng)
- Docker context: kiểm tra bằng docker context show
- Working directory: ops-handover-lab/
- Project: ops-handover-demo
- Files: compose.yaml + overlays/local.yaml
- CLI inputs: --env-file ./env/lab.env
- Normal profiles: không cần; smoke dùng --profile test
- Owner role: application-operations
- Backup owner role: platform-operations
- Data escalation: data-operations
- Secret owner role: security-iam
- On-call contacts: tra cứu trong hệ thống trực ca được bảo vệ
- Last reviewed: [ngày và reviewer thật]
- Last restore drill: [mã diễn tập và kết quả thật]
- Image/version baseline: [digest/commit thật khi triển khai]
- Data policy: redis_data là dữ liệu demo; không dùng production
```

Các trường trong ngoặc là **chỗ cần điền**, không giả vờ tài liệu đã được nghiệm thu. Với project thật, runbook phải có **link ổn định tới service card**, kênh trực và escalation. Không đặt số điện thoại cá nhân, mật khẩu hoặc private URL chứa bearer token vào repository công khai.

### 9.2. Khối lệnh chuẩn

```markdown
## Canonical Compose invocation

Tại ops-handover-lab/ và đúng Docker context:

docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  config --quiet

Kiểm tra:
- ps --all: web, cache ở trạng thái đúng
- port web 8000: 127.0.0.1:8092 trên Docker host
- GET /live: 200
- GET /ready: 200 khi Redis sẵn sàng
- GET /info: release khớp bản dự kiến
- --profile test run --rm smoke: exit 0
- redis_data: named volume dữ liệu, KHÔNG xóa để chữa lỗi
```

**Sổ tay được sử dụng trực tiếp nên đặt mỗi lệnh vào code fence đúng định dạng**, có nhãn thao tác và điều kiện. Đoạn mẫu ở trên nhấn mạnh nội dung; phần 6–8 đã đưa các lệnh Bash hoàn chỉnh.

### 9.3. Sự cố và escalation

```markdown
## Incident quick reference

P1 (theo policy tổ chức): mất chức năng chính / có khả năng mất dữ liệu
- Primary: trực ca hiện hành theo roster
- Commander/owner: điều phối theo quy trình incident
- Data owner: gọi trước mọi restore/migration/sửa data
- Security owner: gọi khi nghi lộ secret hoặc truy cập trái phép
- Communication: cập nhật qua kênh incident được duyệt
- Stop conditions: sai project/context, backup chưa kiểm tra,
  xung đột phiên bản schema, thiếu người approve

P2/P3: tham chiếu severity policy thực tế, không đoán SLA

Không tự chạy:
- docker compose down --volumes
- docker volume prune
- docker system prune -a
- chmod/chown rộng hoặc mount Docker socket
- sửa secret trong log/ticket, restore dữ liệu production thiếu phê duyệt
```

Mức độ nghiêm trọng, thời gian phản hồi và các kênh liên lạc phải lấy từ **policy đang có hiệu lực**. Không chép ví dụ “P1 = 15 phút” nếu tổ chức chưa xác nhận.

## 10. Bàn giao sau một lần nâng cấp: cần bàn giao cái gì?

Giả sử team A thay image/app config từ release `r1` sang `r2` và team B sẽ nhận trực sau triển khai. Một bản bàn giao có chất lượng cần chứa **thông tin thay đổi** và **bằng chứng hệ thống ổn định**, không phải chỉ “deploy thành công”.

### Thông tin release

- Change/ticket ID, repository commit, image digest trước và sau, Docker Engine/context/project.
- Compose files và thứ tự `-f`, input `--env-file`, profiles đã bật.
- Những service bị recreate hoặc restart; thời điểm bắt đầu/kết thúc, downtime quan sát được, thay đổi port/network/volume.
- Schema migrations và khả năng tương thích app cũ/mới.
- Thay đổi secrets/certificates/registry permissions, không ghi secret value.
- Backups và restore point tương ứng; nếu thay data, nêu ai phê duyệt và cách đối chiếu.
- Smoke/integration tests, health, error rate và độ trễ sau triển khai.
- Những alert tạm thời/suppressions đã bật và **thời điểm phải gỡ**.
- Rollback path: image/config bản cũ, giới hạn schema/data và người có quyền quyết định.
- Known issues, lịch theo dõi và đầu mối giải quyết.

### Một mẫu biên bản chuyển giao

| Trường | Cách ghi |
|---|---|
| Mã thay đổi | `CHG-...` trong hệ thống ticket; không bịa ticket thật. |
| Người chuyển giao | Vai trò/đầu mối chính thức, thời điểm và link liên hệ trong directory. |
| Người nhận | On-call primary/secondary và người approve ownership. |
| Phạm vi | Service/project/host/environment, những tài nguyên không thuộc phạm vi. |
| Release | Source commit, image digest, Compose config revision. |
| Tác động | Có hoặc không có downtime quan sát; không suy ra zero downtime chỉ từ `up`. |
| Health/metrics | Kết quả `ps`, smoke, SLO/error rate, kiểm tra dữ liệu theo timestamp. |
| Backup/restore | Backup ID, điểm phục hồi, lần diễn tập gần nhất, người phụ trách. |
| Secrets/permissions | Xác nhận quyền được cấp/thu hồi; **không đính kèm password**. |
| Vấn đề chưa đóng | Severity, owner, deadline, workaround và ngưỡng escalation. |
| Rollback | Quy trình đã review, điều kiện dừng và tương thích data. |
| Nghiệm thu | Người nhận kiểm tra thực tế và ghi ACCEPTED/BLOCKED cùng lý do. |

**Bản ghi phải tránh mô tả sai thực tế**: nếu chưa từng restore data, ghi “restore chưa diễn tập” thay vì “backup bảo đảm khôi phục”; nếu image vẫn dùng tag mutable, ghi hạn chế đó. Những khoảng trống này có thể là blocker hoặc rủi ro được chấp thuận theo severity.

## 11. Quy trình handover theo ba chặng

### Chặng A — chuẩn bị từ người bàn giao

1. **Đối chiếu service inventory** với Compose/CMDB/on-call roster thực tế.
2. **Cố định revision** của runbook, release manifest và cấu hình được review.
3. **Liệt kê dependency và data resources**: Redis/DB, volume, external services, secret manager, registry, DNS/TLS.
4. **Xác nhận quyền** cho người nhận trên đúng Docker host, pipeline, dashboard, log storage và secret store thông qua IAM; không gửi tài khoản dùng chung.
5. **Chuẩn bị kịch bản sự cố** có thể diễn tập trên lab/staging mà không phá dữ liệu.
6. **Ghi rủi ro còn mở**: thiếu backup drill, image chưa pin digest, alarm noise, schema rollback chưa được xác nhận.
7. **Xác nhận lịch và kênh trực**: người nhận chính và dự phòng đã được tổ chức chỉ định.

### Chặng B — người nhận diễn tập, không chỉ xem tài liệu

1. Đăng nhập bằng **tài khoản của mình** và xác nhận quyền tối thiểu theo role.
2. Chạy `docker context show`, xác định project qua `ps`, xem mô hình `config --quiet`.
3. Kiểm tra port/health và chạy one-shot smoke test trong môi trường được phép.
4. Chứng minh mình biết phân biệt web process lỗi và Redis dependency lỗi.
5. Diễn tập một incident nhẹ trên **môi trường cô lập**; người nhận tự đọc log và giải thích phương án escalate.
6. Đối chiếu volume/data backup ID, biết ai có quyền restore và giới hạn RPO/RTO.
7. Kiểm tra secret references và cách xin quyền/rotation, **không cần biết giá trị token production**.
8. Trình bày rollback decision tree: lỗi app thuần vs migration không tương thích vs mất dữ liệu.
9. Ghi câu hỏi, bước không đúng hoặc thiếu; người bàn giao cập nhật runbook qua review.

### Chặng C — nghiệm thu và chuyển ownership

1. Người nhận chứng minh **baseline, triage và escalation** theo checklist.
2. Owner chính/dự phòng được cập nhật trong nguồn chính thức (on-call schedule, service catalog, repository ownership, change approvals).
3. IAM thu hồi quyền không còn cần của người rời vai trò; **không giữ tài khoản dùng chung** chỉ để “dễ bàn giao”.
4. Những blocker được giải quyết hoặc rủi ro được cấp có thẩm quyền chấp thuận và có thời hạn.
5. Ghi ACCEPTED/BLOCKED, ngày giờ, revision runbook, người xác nhận và bằng chứng vào hệ thống ticket.
6. Theo dõi một khoảng chuyển tiếp theo chính sách; không kết thúc handover trước khi người trực mới có thể tiếp nhận alert.

**Chỉ gửi link runbook không phải bàn giao hoàn tất.** “Đã được share quyền vào dashboard” cũng chưa chứng minh người nhận có quyền hoặc khả năng deploy/rollback đúng host.

## 12. Bàn giao theo ca và bàn giao giữa hai nhóm khác nhau

Hai kiểu handover thường bị gộp chung:

| Kiểu | Thời hạn | Tập trung |
|---|---|---|
| **Shift handoff** | Theo ca trực hằng ngày/tuần | Alert đang mở, sự cố chưa đóng, change trong ca, thời gian chờ, ai đang xử lý, tình trạng backup/jobs. |
| **Ownership transfer** | Khi đổi nhóm duy trì/dịch vụ | Trách nhiệm dài hạn, quyền IAM, ngân sách/SLO, kiến trúc, source/registry, backlog, runbook, DR, escalation và sign-off. |

### Handoff theo ca: tối thiểu cần có

- Dịch vụ nào đang degraded, ticket/incident ID và timeline.
- Những điều đã kiểm tra, điều đã thử và hệ quả; tránh lặp một thao tác nguy hiểm.
- Alert bị tắt/silence và thời gian hết hạn.
- Change/backup/restore/migration đang chạy, bước kế tiếp, **ai được phép tiếp tục**.
- Rủi ro nếu chờ hoặc restart, cửa sổ bảo trì còn lại.
- Người trực thay thế xác nhận đã nhận và có thể truy cập dashboard.

### Ownership transfer: đừng quên quyền và dữ liệu

- Chuyển quyền phê duyệt release, không chỉ quyền `docker ps`.
- Đảm bảo người nhận được quyền registry, secrets, backups và observability đúng role.
- Xác nhận ai chi trả/vận hành host và ai được quyền nâng Docker Engine.
- Rà lại RTO/RPO và phương án restore; runbook chỉ có `down/up` không đủ cho dữ liệu quan trọng.
- Phân rõ dữ liệu/trách nhiệm bên thứ ba như managed DB và cloud load balancer.
- Chốt backlog kỹ thuật: image update, CVE, capacity, log retention, dependency EOL.
- Gỡ hoặc chuyển giao các robot credentials/service accounts theo IAM policy; không lấy secret từ tài khoản cá nhân cũ.

## 13. Release và rollback: cập nhật runbook ngay lúc thay đổi

Một thay đổi cấu hình không chỉ là chỉnh YAML. Nếu thay `RELEASE_ID`, image, Docker Engine, port, healthcheck hoặc secrets, người nhận cần biết **cái gì khác** và **cách kiểm tra lại**.

### 13.1. Minh họa thay release ID trong lab

Từ `env/lab.env`:

```dotenv
APP_ENV=handover-lab
RELEASE_ID=r1
HOST_PORT=8092
```

Sau khi ghi baseline r1, chỉnh thành:

```dotenv
APP_ENV=handover-lab
RELEASE_ID=r2
HOST_PORT=8092
```

Sau đó:

```bash
docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  config --quiet

docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  up -d

docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  --profile test run --rm smoke
```

`/info` sẽ trả `release=r2` nếu web đã được recreate/áp environment mới. **`docker compose up -d` có thể gây gián đoạn trong thời điểm thay container**, ngay cả khi smoke sau đó pass. Lab chỉ thay **nhãn logic trong environment**, không phải thay binary/image thật. Một release production cần artifact/digest đã test, migration plan và monitoring.

### 13.2. Cập nhật sổ tay sau thay đổi

Người thực hiện cập nhật:

- `Last reviewed`, release ID/digest, Compose file order và môi trường.
- Healthcheck/readiness path, port hay dependency nếu thay đổi.
- Các lệnh không còn chính xác, ảnh chụp màn hình bị lỗi thời.
- Known issues và điều kiện rollback thực tế của bản r2.
- Backup/restore dependencies và secret access nếu có thay đổi.
- Contact ownership, lịch trực/đầu mối escalation, không copy giá trị bí mật.
- Bằng chứng smoke/integration/metrics và liên kết tới ticket phát hành.
- Bước mới cần bổ sung vào checklist của người nhận trực.

**Không sửa runbook chỉ ở nhánh local rồi tuyên bố đã bàn giao.** Nó cần được review/merge/publish theo luồng tài liệu chính thức, và người on-call biết **revision nào hiện hành**.

### 13.3. Rollback nhãn r2 → r1 không khôi phục dữ liệu

Chỉnh `RELEASE_ID=r1` rồi `up -d` có thể recreate web thêm lần nữa. Redis counter còn vì volume `redis_data` không bị xóa. Nhưng nếu trong production r2 đã thay database schema hoặc format message, rollback image r1 **có thể không tương thích**. Runbook phải nêu:

- App cũ có đọc/ghi được schema mới không?
- Cần expand–migrate–contract, roll-forward hay restore riêng?
- Backup ID và RPO/RTO đã kiểm chứng?
- Khi nào dừng xử lý traffic mới hoặc pause worker?
- Ai được phê duyệt rollback có ảnh hưởng dữ liệu?

**Không dùng `docker compose down --volumes` làm phương án rollback**. Nó có thể xóa named volume dữ liệu, không khôi phục schema hay dữ liệu đúng phiên bản.

## 14. Secrets và access trong handover

Runbook nên ghi **tham chiếu và quy trình**:

| Câu hỏi | Cần có trong runbook | Không cần xuất vào tài liệu |
|---|---|---|
| Secret nào cần? | Tên/ID tham chiếu, service dùng, owner role, nơi xin quyền. | Plaintext password/token/private key. |
| Đổi secret khi nào? | Lịch rotation, trigger sự cố, thông báo dependencies. | Chỉ dẫn paste secret lên chat. |
| Nếu secret mất? | Khôi phục key gốc hoặc rotate tùy loại và ảnh hưởng. | Giả định tạo key mới giải mã được dữ liệu cũ. |
| Ai được phép đọc? | Role tối thiểu và cách cấp quyền tạm thời có audit. | Tài khoản chia sẻ lâu dài. |
| Nếu quyền không hoạt động? | Ticket/IAM escalation, kiểm tra ứng dụng sau cấp quyền. | Bỏ authentication hoặc `chmod 777`. |

File-backed secret trong lab nằm ở `./secrets/ops_token.txt` và được mount `/run/secrets/ops_token`. File nguồn trên host vẫn cần bảo vệ; **Compose local secrets không tự biến plaintext thành encrypted vault**. Người bàn giao không được lấy file đó rồi đính kèm email để “người nhận khỏi phải xin quyền”.

Đối với khóa mã hóa dữ liệu cũ, có thể phải phục hồi **đúng key/version gốc** từ escrow được bảo vệ, không tùy tiện rotate rồi mong giải mã được dữ liệu cũ. Với database password, chỉ đổi file secret chưa chắc đổi account DB đã khởi tạo. Đây là các **điểm escalations chuyên môn**, không phải lỗi có thể giải quyết bằng restart ngẫu nhiên.

## 15. Dữ liệu bền vững và runbook phục hồi

### 15.1. Ghi rõ RTO, RPO và bằng chứng backup

- **RTO:** mục tiêu thời gian phục hồi chức năng.
- **RPO:** mức mất dữ liệu có thể chấp nhận khi khôi phục từ điểm backup.
- **Restore drill:** lần thực hành phục hồi thật trên project/host cô lập và kết quả đối chiếu dữ liệu.
- **Backup ID/location:** tham chiếu tới kho backup được bảo vệ; không sao chép dump vào runbook.

Với Redis AOF trong lab, `redis_data` giữ counter qua việc recreate web hoặc `down` thông thường. Nhưng **named volume không phải backup**: dữ liệu vẫn có thể mất khi host hỏng, disk lỗi, người vận hành xóa volume hoặc ứng dụng ghi sai.

### 15.2. Sổ tay backup không được chỉ là “nén thư mục”

Nếu một project dùng database thật:

1. Chọn backup method nhất quán theo công nghệ DB (logical/physical/snapshot có phối hợp).
2. Xác định encryption, storage separation, retention và key recovery.
3. Ghi backup ID/timestamp, người chịu trách nhiệm và bước verify checksum/restore.
4. Diễn tập phục hồi ở môi trường riêng; kiểm tra schema và dữ liệu nghiệp vụ.
5. Biết tác động của migration và khi nào phải lock writes.
6. Không đính kèm dump dữ liệu khách hàng vào ticket handover.

**Không copy trực tiếp data directory của PostgreSQL/Redis đang ghi rồi mặc định có thể restore được**. Sự nhất quán phụ thuộc database, cơ chế WAL/AOF, checkpoint và quy trình được hỗ trợ.

### 15.3. Thời điểm cần data owner

Hãy escalate trước các hành động:

- Sửa trực tiếp Redis keys/DB tables phục vụ nghiệp vụ.
- Chạy migration phá tương thích hoặc cần rollback dữ liệu.
- Khôi phục snapshot làm mất ghi mới hơn điểm backup.
- Đổi credential quản trị database hoặc encryption key.
- Dùng lệnh xóa volume/storage.
- Tắt queue/worker có job chưa hoàn tất và không có checkpoint.

**Người trực có quyền `docker exec` không có nghĩa được quyền ra quyết định phá dữ liệu**. Runbook phải phân biệt quyền kỹ thuật và quyền nghiệp vụ/phê duyệt.

## 16. Lịch cập nhật runbook và nguồn sự thật

Một runbook tốt có **chu kỳ review** và **trigger cập nhật theo sự kiện**. Không cần đoán một số ngày cố định cho mọi dự án; lịch nên dựa trên mức độ rủi ro của dịch vụ.

| Trigger | Những mục thường phải cập nhật | Ai phải xác nhận |
|---|---|---|
| Release app/config | Image digest, file order, env, health, smoke, rollback, known issues. | Technical owner + on-call. |
| Docker Engine/OS upgrade | Compatibility flags, network/volume permissions, CLI version, rootless/VM differences. | Platform owner. |
| Data migration/backup policy | Schema, RTO/RPO, restore instructions, backup ID, data access. | Data owner. |
| Secret rotation hoặc thay IAM | Vault references, service accounts, quyền, quy trình khôi phục. | Security/IAM owner. |
| Sự cố P1/P2 hoặc postmortem | Bước triage sai/thiếu, alarm routing, escalation, stop conditions. | Incident owner + service owner. |
| Thay người trực/nhóm sở hữu | Roster, primary/secondary, approval chain, access inventory. | Service owner + quản lý trực. |
| Thay network/port/DNS/TLS | Routing, ingress, firewall, endpoint tests và tác động đến khách hàng. | Platform/network + service owner. |
| Kiểm tra DR thất bại | Các dependency thiếu, restore gap, RTO/RPO thực tế, workaround. | Data/platform owner và người approve. |

Có thể đặt **review định kỳ mỗi quý hoặc mỗi kỳ release lớn** làm ví dụ, nhưng bắt buộc phải có trigger cập nhật ngay khi thay đổi làm tài liệu không còn đúng. Một trang đánh dấu “reviewed hôm qua” chưa chắc có giá trị nếu các lệnh chưa được diễn tập trên phiên bản Engine hiện hành.

### Metadata revision khuyến nghị

```text
Runbook ID       : OPS-HANDOVER-LAB
Revision         : v1.2 (ví dụ)
Repository commit: <approved reference>
Applies to       : Docker context + Compose project + release set
Owner role       : application-operations
Reviewer role    : platform-operations
Last reviewed    : <actual date>
Last exercised   : <actual drill ID>
Next review      : <policy-driven schedule>
Known limitations: <unresolved risks with owners>
```

Các placeholder trên phải được điền bằng thông tin thật khi sử dụng. Không ghi “đã kiểm tra” nếu không có bằng chứng về lệnh/monitoring/test.

## 17. Chất lượng handover: kiểm tra thực tế thay vì kiểm tra có file

### 17.1. Checklist nghiệm thu người nhận

| Tiêu chí | Bằng chứng cần xuất trình | Trạng thái |
|---|---|---|
| Đúng scope service/owner | Service card + on-call roster + project identification. | PASS/BLOCKED |
| Có quyền tối thiểu | Người nhận tự truy cập được Engine, CI, dashboard, ticket theo role. | PASS/BLOCKED |
| Xem được model hiệu lực | `config --quiet` và xác nhận đúng bộ `-f`/`--env-file`/`-p`. | PASS/BLOCKED |
| Nhận diện runtime | `ps --all`, `port`, healthcheck và log có giới hạn. | PASS/BLOCKED |
| Chạy được smoke | Test one-shot exit 0 trên lab/staging được phép. | PASS/BLOCKED |
| Phân biệt dependency failure | Giải thích `/live` vs `/ready` và triage Redis. | PASS/BLOCKED |
| Biết dữ liệu nằm đâu | Named volume, backup ID, restore owner, RTO/RPO. | PASS/BLOCKED |
| Biết vòng đời secrets | Vault reference, rotation/restore, quyền và audit. | PASS/BLOCKED |
| Biết rollback limitations | Image/digest, schema/data compatibility, stop conditions. | PASS/BLOCKED |
| Biết escalation | Primary/secondary, severity, người phê duyệt và kênh liên lạc. | PASS/BLOCKED |
| Known issues có owner | Backlog, deadline, workaround và risk acceptance có hạn. | PASS/BLOCKED |
| Có biên bản nghiệm thu | Ngày giờ, revision, người chuyển/nhận và người duyệt. | ACCEPTED/BLOCKED |

### 17.2. Một blocker thật phải được ghi rõ

Ví dụ:

```text
HANDOVER_STATUS=BLOCKED
SERVICE=ops-handover-demo
REASON=Backup exists, but restore drill not yet verified
OWNER_ROLE=data-operations
NEXT_ACTION=Run isolated restore drill with approved test data
EVIDENCE=Ticket link / drill result when completed
```

Không cần nêu tên người thật hoặc tạo ticket giả. Một blocker có owner và next action tốt hơn ô checklist được tích “PASS” vì áp lực bàn giao nhanh.

### 17.3. Quyền bàn giao phải chuyển theo kênh chính thức

Người chuyển giao không nên copy SSH private key hoặc credential registry cá nhân cho người nhận. IAM/platform owner cấp **identity riêng, MFA/SSO, role tối thiểu**, ghi audit, rồi thu hồi quyền thừa của người cũ theo chính sách. Trong project dùng Docker daemon, cần hiểu rằng quyền quản lý Docker trên host thường rất mạnh; không cấp cho tất cả người chỉ cần đọc metrics.

## 18. CI/CD: duy trì tài liệu cùng pipeline phát hành

Một số kiểm tra có thể tự động hóa để phát hiện runbook drift trước khi triển khai:

- **Kiểm tra file tồn tại:** đường dẫn runbook, Compose files, override, script health/smoke.
- **Parse mô hình:** `docker compose config --quiet` với bộ file/biến và project tương ứng.
- **Kiểm tra port/secrets references:** xác minh không mở admin/debug host port ngoài ý muốn; không lộ value trong `environment`.
- **Kiểm tra nhãn version/owner role:** kiểm tra có service card và owner role hợp lệ; Docker labels là gợi ý, nguồn ownership chính vẫn là hệ thống quản trị.
- **Kiểm tra image:** tag/digest phù hợp chính sách, không dùng tag mutable để giả định rollback.
- **Thử smoke:** chạy trên project CI riêng và lấy exit code.
- **Theo dõi doc change:** khi Compose/image/schema thay mà runbook không cập nhật, yêu cầu reviewer xác minh; không tự tuyên bố doc đã chính xác chỉ vì có commit.
- **DR drill có lịch:** diễn tập restore vào môi trường cô lập và ghi kết quả/điểm thiếu.

### Ví dụ khung CI smoke không đủ để thay handover

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${CI_JOB_ID:?CI_JOB_ID_is_required}"
PROJECT="ops-ci-${CI_JOB_ID}"

compose() {
  docker compose \
    --env-file ./env/lab.env \
    -p "$PROJECT" \
    -f compose.yaml -f overlays/local.yaml \
    "$@"
}

cleanup() {
  result=$?
  compose --profile test ps --all || true
  compose --profile test logs --tail=80 --no-color web cache || true
  compose --profile test down || true
  exit "$result"
}
trap cleanup EXIT

test -f compose.yaml
test -f overlays/local.yaml
test -f app/server.py
test -f RUNBOOK.md
compose config --quiet
compose up -d
compose --profile test run --rm smoke
echo "CI_SMOKE_PASS"
```

**Đây là khung, chưa phải pipeline production hoàn chỉnh.** Với mỗi CI job, cần cấp **secret test riêng** cho file `secrets/ops_token.txt` theo phương pháp an toàn; không chia sẻ token production cho PR/fork không tin cậy. File `RUNBOOK.md` trong ví dụ được tạo khi thực hành theo mục 9; nếu chưa tạo, `test -f RUNBOOK.md` sẽ fail — đó là một gate cố ý.

Hai CI jobs có project name khác nhau nhưng cùng host port `8092` vẫn có thể xung đột, vì project name không namespace host ports. CI thật nên **dùng override CI không publish web port** và cho smoke gọi nội bộ `web:8000`, hoặc cấp port host duy nhất mỗi job, thay vì chạy nhiều job với file local override trên một Engine.

**CI PASS không đồng nghĩa handover ACCEPTED**: pipeline không thể chứng minh người nhận đã hiểu escalation, có quyền restore đúng role hoặc đã xem tài liệu nghiệp vụ.

## 19. Một số tình huống bàn giao thất bại

| Tình huống | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| “Người tạo container là owner” | Người đó có thể đã rời nhóm hoặc không có quyền quyết định nghiệp vụ. | Dùng service catalog và accountable owner/backup role chính thức. |
| Runbook chỉ có `up`/`down` | Thiếu context, project, biến, volume, data, xác minh và stop conditions. | Thêm bộ cờ canonical, triage, backup, rollback, escalation. |
| Owner được ghi trong Docker label là email cá nhân | Label không thực thi RBAC và có thể lộ qua inspect. | Dùng role ID/lookup tới directory được bảo vệ, không nhét PII. |
| Thiếu secondary on-call | Khi người chính vắng mặt, alert không ai nhận. | Cập nhật roster, backup owner, diễn tập escalation. |
| Bàn giao quyền bằng SSH key dùng chung | Không audit được cá nhân, khó thu hồi khi thay người. | Identity/role riêng và quyền tối thiểu qua IAM. |
| Chỉ nhìn `up -d` exit 0 | Container có thể chưa ready hoặc business APIs lỗi. | Health, smoke, metrics và kiểm tra dữ liệu. |
| Runbook nêu port cũ | Override/env thay đổi mà tài liệu chưa sửa. | Đối chiếu `config` và `port` thực tế, review mỗi release. |
| Xóa volume khi muốn reset lỗi | Mất Redis/PostgreSQL data. | Dừng đúng service, kiểm tra backup và data owner. |
| Restore không có người phê duyệt | RPO, schema và dữ liệu mới có thể bị mất. | Data owner, DR runbook và change approval. |
| Lộ secret trong ticket/log | Token có thể bị phát tán qua artifact/channels. | Không in secret; rotate/revoke và điều tra theo quy trình. |
| “Rollback bằng image cũ chắc chắn an toàn” | Migration hoặc message format mới có thể phá tương thích. | Ghi compatibility và kế hoạch roll-forward/restore. |
| Sổ tay sửa nhưng chưa merge | Người trực mới vẫn dùng revision cũ. | Review, publish và chỉ rõ source of truth. |
| Không diễn tập trên đúng Engine | CLI option/backend khác khiến command thất bại lúc cần. | Review phiên bản Engine/Compose và thử trên staging phù hợp. |
| Ghi ACCEPTED dù thiếu backup drill | Tạo cảm giác an toàn sai về dữ liệu. | BLOCKED hoặc risk acceptance có thẩm quyền và deadline. |
| Sau bàn giao quyền người cũ vẫn còn | Rủi ro truy cập trái phép, on-call routing bị lệch. | IAM access review, revoke và audit. |
| Đổi nhóm sở hữu nhưng alerts vẫn route nhóm cũ | Incident thực tế bị bỏ lỡ. | Kiểm tra end-to-end alert routing và ca trực sau chuyển. |

## 20. Bài tập và câu hỏi tự kiểm tra

**Bài 1 — Chủ sở hữu.** Phân biệt service owner, technical owner, platform owner, data owner, security owner và on-call. Ai có quyền quyết định restore dữ liệu production?

**Bài 2 — Mục tiêu runbook.** Một README chỉ chứa `docker compose up -d` và `down` đã đủ bàn giao chưa? Hãy liệt kê những thông tin còn thiếu.

**Bài 3 — Project identity.** Tại sao phải ghi `docker context show`, `-p`, `-f`, `--env-file` và working directory cùng nhau trong runbook? Rủi ro nếu `down` dùng cờ khác `up`?

**Bài 4 — Trạng thái.** So sánh `running`, `healthy`, `/live` và `/ready`. Nếu Redis chết sau khi web start, `depends_on` có tự chữa không?

**Bài 5 — Smoke test.** Chạy smoke profile `test` trong lab. Vì sao smoke không dùng `/counter` làm healthcheck liên tục?

**Bài 6 — Dữ liệu.** Tăng counter của lab rồi recreate web. Vì sao dữ liệu thường còn? Nó có đồng nghĩa đã có database backup không?

**Bài 7 — Label owner.** Vì sao nhãn `com.example.ops.owner-role` có ích cho discovery nhưng không tự cấp quyền hay tạo ca trực? Tại sao không ghi mật khẩu và số điện thoại vào labels?

**Bài 8 — Secret scope.** Tại sao web có quyền đọc `ops_token` nhưng smoke không cần? Người nhận bàn giao nên biết giá trị token hay chỉ cần biết cách xin quyền/rotation?

**Bài 9 — Incident triage.** Web `running` nhưng `/ready` trả 503. Hãy đề xuất thứ tự kiểm tra service, log, network, Redis persistence và thời điểm escalation.

**Bài 10 — Sự cố lab.** Trên project test, dừng cache rồi kiểm tra `/live` và `/ready`. Tại sao kết quả khác nhau? Làm gì để khôi phục an toàn?

**Bài 11 — Lệnh rủi ro cao.** Vì sao `down --volumes`, `docker volume prune` hoặc `docker system prune -a` không thể nằm ở mục “thử đầu tiên khi lỗi”?

**Bài 12 — Bàn giao sau release.** Khi thay `RELEASE_ID=r1` thành `r2`, người triển khai phải chuyển giao những bằng chứng gì ngoài việc `up -d` trả mã 0?

**Bài 13 — Rollback.** Vì sao rollback image r1 có thể thất bại nếu r2 đã thay schema hoặc job payload? Ai cần tham gia quyết định?

**Bài 14 — RACI.** Xây dựng RACI cho release, backup/restore, secret rotation và incident response. Mỗi hoạt động phải có accountable owner nào?

**Bài 15 — Shift handoff.** Một incident còn mở vào cuối ca và alert đang bị silence. Người bàn giao cần ghi gì để người nhận không bỏ lỡ bước xử lý?

**Bài 16 — Ownership transfer.** Một nhóm mới tiếp nhận app. Ngoài runbook, cần thay những gì trong IAM, roster, repository ownership, dashboard và change approvals?

**Bài 17 — BLOCKED.** Nếu backup tồn tại nhưng chưa có restore drill, nên ký ACCEPTED vô điều kiện không? Hãy viết một bản ghi blocker có owner và next action.

**Bài 18 — Docs as code.** Khi Compose override đổi port hoặc healthcheck, CI có thể phát hiện drift ở mức nào? Phần nào vẫn cần reviewer/diễn tập của con người?

**Bài 19 — Không chia sẻ secrets.** Một operator paste `docker inspect`, file token và database URL vào chat handover. Rủi ro gì xuất hiện và cần xử lý như một incident bảo mật thế nào?

**Bài 20 — Runbook freshness.** Đề xuất chu kỳ review và trigger cập nhật khi đổi Engine/OS, image, schema, secrets, owner hoặc sau postmortem.

**Bài 21 — Port CI.** Hai CI jobs có `-p` khác nhau nhưng đều publish `127.0.0.1:8092`. Tại sao vẫn xung đột và cách viết override CI tốt hơn là gì?

**Bài 22 — Nghiệm thu thực tế.** Hãy thiết kế buổi handover 30–60 phút trên lab/staging để người nhận tự chứng minh khả năng quan sát, triage, biết stop conditions và escalation.

**Bài 23 — Backup và phục hồi.** Vì sao named volume không phải backup? Runbook cần ghi RTO, RPO, backup ID và restore drill thế nào?

**Bài 24 — Đánh giá rủi ro.** Một service owner yêu cầu bàn giao nhanh khi người nhận chưa có quyền vào secret manager và không biết ai phụ trách database. Bạn ghi ACCEPTED hay BLOCKED, và ai được phép chấp nhận rủi ro?

### Dọn lab sau buổi bàn giao

Nếu đang ở đúng `ops-handover-lab`, dùng cùng bộ cờ đã dựng stack:

```bash
docker compose --env-file ./env/lab.env \
  -p ops-handover-demo \
  -f compose.yaml -f overlays/local.yaml \
  --profile test down
```

`down` thông thường dừng/xóa container và network thuộc project, nhưng **giữ named volume `redis_data`**. File `secrets/ops_token.txt` trên host vẫn tồn tại; quản lý và xóa token thử nghiệm theo chính sách workspace. Không dùng `down --volumes` chỉ để tắt lab nếu còn cần đối chiếu dữ liệu. Nếu môi trường dùng external volume/network, runbook phải ghi vòng đời riêng của chúng.

## 21. Ghi nhớ

- **Runbook là sản phẩm vận hành có người sở hữu, revision và bằng chứng kiểm tra**, không phải danh sách lệnh Docker rời rạc.
- **Service owner, platform owner, data owner, security owner và on-call có trách nhiệm khác nhau**; cần accountable role, primary/backup và escalation rõ ràng.
- **Danh tính Compose phải chính xác:** context/host, project name, thứ tự `-f`, `--env-file`, profiles, image/digest và các resource ngoài project.
- **Running không đồng nghĩa healthy; healthy không đồng nghĩa mọi nghiệp vụ đều tốt.** Health, smoke, metrics và dữ liệu cần được xem cùng nhau.
- **Handover là một phép nghiệm thu có thực hành**: người nhận tự kiểm tra quyền, triage, backup/rollback limitations và ký ACCEPTED/BLOCKED dựa trên bằng chứng.
- **Secrets cần cấp qua IAM/vault, không chuyển bằng chat hoặc file runbook**; đừng đưa token, email cá nhân hay private key vào Docker labels.
- **Named volume không phải backup**; những bước phá dữ liệu/migration/restore phải có data owner, RTO/RPO và quyền phê duyệt.
- **Sau release, incident hoặc thay đổi người trực, phải cập nhật và publish runbook**. Không để tài liệu “đã review” nhưng lệnh/port/owner đã lỗi thời.
- **Không coi `docker compose up -d` là zero-downtime**; mọi can thiệp có thể ảnh hưởng service phải có phạm vi, xác minh sau thay đổi và kế hoạch rollback phù hợp.
