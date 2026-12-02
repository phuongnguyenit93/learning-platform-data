# Sao lưu cấu hình cần thiết mà không sao chép bí mật thiếu kiểm soát

Trong chương **Sao lưu và phục hồi** của module **DEVOPS_DOCKER_COMPOSE**, một stack thường được mô tả bởi Compose files, service, network, volume, biến môi trường, healthcheck và secrets. Khi máy chủ hỏng, một bản phát hành cần rollback hoặc môi trường CI phải tái tạo, chúng ta không chỉ cần dữ liệu database: còn cần **đúng cấu hình và đầu vào triển khai**. Tuy nhiên, việc chép nguyên thư mục Compose lên kho backup có thể vô tình đem theo mật khẩu, API token, private key hoặc dữ liệu khách hàng.

Bài này giải quyết hai mục tiêu phải cùng đạt:

1. **Có khả năng phục hồi:** xác định và lưu đủ Compose base/override, runtime config, scripts, build inputs, version image, tham chiếu tài nguyên và runbook để tái tạo stack.
2. **Giữ ranh giới bí mật:** không phát tán secret values khi sao lưu, xuất `docker compose config`, nén toàn bộ thư mục hoặc gửi CI artifacts. Secret được **khôi phục từ kho quản lý riêng hoặc xoay vòng có kiểm soát**.

Chúng ta sẽ thực hành trên stack **Python HTTP + Redis** có Compose `configs`, `secrets` file-backed, named volume, healthcheck, network và override cổng localhost. Bản sao cấu hình được tạo **theo allowlist**, kiểm tra danh sách và checksum, rồi phục hồi sang project khác. Bài cũng phân biệt rõ **backup cấu hình**, **backup dữ liệu** và **backup/khôi phục khóa bí mật**; ba công việc này không thể thay thế lẫn nhau.

> **Giới hạn:** Đây là hướng dẫn học tập trên môi trường cô lập, không phải chỉ dẫn sao lưu trực tiếp database đang phục vụ người dùng. Không dùng token hoặc dữ liệu production trong lab. Với hệ thống thật, lưu trữ bản sao theo quy định bảo mật, bảo đảm backup/restore database nhất quán và diễn tập bằng dữ liệu được phép sử dụng.

## 1. Sao lưu đúng những gì, và tại sao?

Một Compose project có thể chạy tốt nhiều tháng nhưng không dựng lại được vì:

- Thất lạc `compose.prod.yaml` hoặc không nhớ thứ tự `-f` đã dùng.
- Chỉ lưu `compose.yaml` nhưng thiếu `Dockerfile`, dependency lockfile hoặc script migration.
- Bỏ sót tệp Nginx, config JSON, healthcheck script hay config bind mount từ host.
- Dùng image tag `latest` đã bị ghi đè, không biết digest của bản release từng được kiểm thử.
- Không lưu tên project, external network, volume mapping và thông số host cần thiết.
- Thiếu quyền registry để pull image hoặc quyền truy cập secret manager.
- Thay hostname/port/credential nhưng chưa cập nhật tài liệu phục hồi.
- Có bản nén nhưng chưa từng thử restore; tới lúc sự cố mới phát hiện file bị thiếu.
- Backup bằng `tar -czf backup.tar.gz .`, vô tình thu cả secret và file database dump.

**Backup cấu hình là bảo toàn các đầu vào để tạo lại mô hình**, không phải snapshot vô điều kiện mọi byte trong runtime. Nó phải đủ để **định nghĩa lại hệ thống** nhưng không mở quyền đọc credential cho tất cả những người được phép đọc cấu hình.

### Ba dòng dữ liệu phải được bảo vệ riêng

```mermaid
flowchart TB
    SRC["Git + Compose + configs không bí mật + manifest image digest"] --> C["Config bundle được review"]
    S["Vault/KMS/secret manager: mật khẩu, token, keys"] --> K["Khôi phục/cấp mới secret theo quyền"]
    D["DB/Redis/uploads: dữ liệu runtime"] --> B["Backup dữ liệu nhất quán"]
    C --> R["Host/project phục hồi"]
    K --> R
    B --> R
    R --> V["config → start → health → kiểm tra nghiệp vụ và dữ liệu"]
```

Ngay cả khi cả ba loại backup được lưu trên cùng một nền tảng, **quyền đọc, mã hóa, retention, cách restore và người phê duyệt** nên được phân tách theo rủi ro. Không cho rằng một archive toàn bộ Docker data root là giải pháp an toàn hoặc nhất quán.

## 2. Phân loại tài sản trước khi chọn file

| Nhóm | Ví dụ | Cách xử lý phù hợp |
|---|---|---|
| **Cấu hình khai báo không bí mật** | `compose.yaml`, override, Dockerfile, scripts, Nginx config không credential, healthcheck, runbook | Version control; backup allowlist; review trước phát hành. |
| **Tham số đầu vào không bí mật** | `APP_ENV`, `HOST_PORT`, feature flags, image repository đã được phép chia sẻ | Có thể lưu cùng cấu hình sau khi kiểm tra từng giá trị. |
| **Secrets/identity** | DB password, registry token, webhook secret, TLS/SSH private key, encryption key, Docker CLI auth | Secret manager/vault/backup được mã hóa và kiểm soát quyền riêng; không sao chép vào bundle thông thường. |
| **Dữ liệu runtime** | PostgreSQL data/WAL, Redis AOF/RDB, user uploads, file khách hàng, queue state | Backup/restore riêng bằng phương pháp nhất quán, đặt mục tiêu RPO/RTO. |
| **Metadata phục hồi** | Git commit, image digest, Compose file order, project name, external dependencies, data backup ID, secret references | Lưu trong manifest/runbook nhưng vẫn phân loại thông tin nội bộ. |

**Không tin vào tên file.** `config.yaml` vẫn có thể chứa password; `app.json` có thể chứa private key; một file `.env` có thể trộn cổng không nhạy cảm với token nhạy cảm. Phải kiểm tra **nội dung**, không chỉ extension.

### Tại sao volume không đồng nghĩa backup?

Named volume giúp dữ liệu tồn tại qua `docker compose down` thông thường hoặc recreate container, nhưng:

- Volume ở cùng host có thể mất khi disk/host hỏng.
- Migration lỗi có thể sửa sai dữ liệu trong volume.
- `down --volumes` có thể xóa named volume của project.
- Sao chép file database đang ghi không phối hợp có thể tạo bản sao không nhất quán.
- Redis AOF có chính sách fsync và cửa sổ mất dữ liệu riêng, không bảo đảm mọi job hoặc giao dịch đã hoàn tất.
- Image/container layer không thay cho bản sao dữ liệu khách hàng.

Cấu hình trong Git và named volume trên host đều hữu ích, nhưng **mỗi loại chỉ bảo vệ một phần**. Với database thật cần snapshot hoặc backup ở mức ứng dụng cùng kiểm tra restore.

## 3. Những gì nên nằm trong configuration backup

Một recovery bundle phù hợp có thể bao gồm:

1. **Compose models:** base, overrides theo môi trường, profiles, thứ tự `-f` và các tệp cấu hình được tham chiếu.
2. **Build inputs:** Dockerfile, dependency manifests/lockfiles, scripts init/migration nếu việc rebuild thuộc kế hoạch DR.
3. **Runtime configs:** file app JSON/TOML/YAML không bí mật, config reverse proxy, template cần thiết, script health/smoke.
4. **Tham số nội suy an toàn:** file `--env-file` không chứa secret, các biến bắt buộc và nơi cấp.
5. **Danh mục service:** tên service, network, port bind, volume mount, external resource và yêu cầu hệ điều hành/cgroup.
6. **Release artifact:** registry, image digests, commit/source reference, platform, kết quả kiểm thử/provenance.
7. **Secret references:** ID/tên secret trong vault, service nào cần, người sở hữu, bước khôi phục hoặc rotation; **không phải secret value**.
8. **Data references:** DB backup ID, thời điểm, nơi lưu, phương pháp restore, schema compatibility, backup consistency.
9. **Runbook:** thứ tự phục hồi, health checks, smoke tests, rollback, các bước kiểm tra bảo mật.
10. **Chính sách bản sao:** quyền tải và sửa, mã hóa, retention, lịch diễn tập, audit.

Nếu code/build artifact đã có trong Git và registry với bản sao được quản lý, không nhất thiết copy tất cả vào cùng file tar. Mục tiêu là **không phụ thuộc một nguồn duy nhất** có thể mất trong thảm họa, chứ không phải tạo bản sao không kiểm soát của mọi thứ.

### File manifest không được trở thành nơi chứa secret

Một mục ghi nhận secret an toàn có dạng:

```yaml
# Ví dụ metadata minh họa, không phải file cần tạo trong lab.
release:
  source_commit: approved-commit-id
  image_digest: verified-sha256-reference
compose:
  files:
    - compose.yaml
    - overlays/local.yaml
  interpolation_file: env/release.env
secrets:
  admin_token:
    location: vault-reference-not-value
    owner: operations-role
    recovery_action: restore-or-rotate-by-approved-operator
data:
  redis_backup: separate-backup-reference
  consistency: verified-in-restore-drill
```

Các chuỗi ở trên là placeholder, **không phải digest/secret thật**. Manifest vẫn có thể chứa thông tin hạ tầng nội bộ (tên registry, vault path, database hostname), nên cần phân quyền; chỉ là không phải nơi ghi password.

## 4. Các cách vô tình lộ bí mật khi backup

### 4.1. Copy cả thư mục

Xem cấu trúc ví dụ:

```text
sample-stack/
├── compose.yaml
├── compose.prod.yaml
├── app/
├── .env
├── private/
│   ├── db_password.txt
│   └── signing_key.pem
├── export/
│   └── customers.sql
└── .git/
```

Lệnh dưới đây là **phản ví dụ**, không nên dùng để backup cấu hình một cách mù quáng:

```bash
tar -czf stack-everything.tar.gz .
```

Archive có thể chứa private key, mật khẩu, dữ liệu khách hàng và lịch sử Git. Khi upload artifact lên CI, object storage hoặc chia sẻ qua chat, người có quyền tải bản sao có thể nhận những quyền mà họ **không nên có**.

### 4.2. Hiểu sai .gitignore

`.gitignore` chỉ ảnh hưởng những file Git chưa theo dõi. Nó **không lọc file mà tar/cp sao chép**. Nếu file từng được commit, thêm rule ignore không tự xóa giá trị cũ khỏi Git history, clones, forks hay CI cache.

Dùng cả hai lớp:

- `.gitignore` để giảm nguy cơ commit nhầm source secret mới.
- **Allowlist riêng cho backup** và kiểm tra nội dung để tránh lấy file không được phê duyệt.

Khi phát hiện secret từng bị commit/lộ, phải xử lý **rotate/revoke, Git history/các bản sao và audit** theo chính sách, không chỉ xóa file trong working tree.

### 4.3. Xuất docker compose config hoặc inspect

`docker compose config` cho mô hình cuối sau nội suy, rất có ích để debug. Nhưng trong dự án thật nó có thể in giá trị environment, labels, paths hoặc credential đã được đặt sai trong YAML. Tương tự `docker inspect` có thể cho thấy environment và metadata container.

Đừng mặc định:

```bash
docker compose config > configuration-backup.yaml
```

là một bản sao sạch. Nếu một người đã đặt `DB_PASSWORD` trực tiếp trong `environment`, lệnh trên có thể sao chép password ra file backup. **Backup đầu vào source đã review** cùng manifest cần thiết sẽ kiểm soát phạm vi tốt hơn.

### 4.4. Docker client config

Docker login có thể lưu hoặc tham chiếu auth tại `~/.docker/config.json` hoặc credential helper. Khi không có helper bảo vệ, thông tin auth có thể nằm ở dạng Base64 **không phải mã hóa bảo mật**. Không copy cả `~/.docker` vào bundle với lý do “sau này còn đăng nhập registry”.

Thay vào đó, lưu **registry hostname/repository/digest** và quy trình cấp một token có quyền phù hợp từ CI/secret manager khi khôi phục.

### 4.5. File env lẫn secret

`--env-file ./env/release.env` của CLI khác với `env_file` trong service:

| Cơ chế | Nơi sử dụng | Rủi ro khi backup |
|---|---|---|
| `--env-file` hoặc `.env` | Compose CLI nội suy `${VAR}` | Có thể chứa token dù chỉ định dùng port/image. |
| `env_file:` dưới service | Cấp biến runtime cho container | Thường có credential hoặc endpoint riêng tư. |
| `environment:` | Đặt runtime environment trong YAML | Secret value có thể bị lộ qua `config`/inspect/log. |
| `configs:` từ file | Mount cấu hình cho service | **Không phải secret store**; phải review nội dung. |
| `secrets:` từ file | Mount secret vào service được khai báo | File nguồn trên host vẫn cần bảo vệ, không copy vào bundle chung. |

**Tên trường `configs` không chứng minh file không nhạy cảm**. Một app config chứa password vẫn cần xử lý như secret, dù được khai báo dưới `configs`.

## 5. Allowlist: sao lưu có chọn lọc

Một giải pháp đơn giản là tạo `backup-allowlist.txt` chứa **đúng những path được duyệt**:

```text
compose.yaml
overlays/local.yaml
env/release.env
config/app.json
app/server.py
backup-allowlist.txt
.gitignore
```

Sau đó `tar -T backup-allowlist.txt` chỉ lấy những mục này. Đừng thêm `private/`, `.env` chứa credentials, thư mục dump dữ liệu, toàn bộ `.git` hoặc Docker data root.

**Allowlist không tự bảo đảm an toàn tuyệt đối.** Một file được phép vẫn có thể chứa secret vì người khác vừa thêm value vào. Symlink trong allowlist có thể trỏ tới nơi không mong muốn. Trước khi phát hành backup, cần review file, dùng secret scanning và kiểm tra đường dẫn/source theo quy định; không tin allowlist do một pull request không đáng tin cậy tự sửa.

### So sánh allowlist và denylist

| Chiến lược | Cách hoạt động | Rủi ro |
|---|---|---|
| Denylist/exclude `private/`, `*.key` | Copy gần như mọi thứ, trừ mẫu bị cấm. | Một loại secret mới hoặc file đặt tên lạ vẫn được copy. |
| Allowlist file cụ thể | Chỉ copy những gì đã được duyệt. | Có thể bỏ sót file cần restore, nên phải diễn tập phục hồi. |
| Repo/tag versioned + recovery manifest | Truy xuất nguồn xác định và các tham chiếu runtime. | Phụ thuộc quyền/tính sẵn sàng của repo, registry, secret store. |

Bản sao tốt thường kết hợp **allowlist + nguồn có version + manifest + restore drill**. Không chỉ chạy lệnh nén rồi tin rằng đã có phương án khôi phục.

## 6. Lab: Python HTTP + Redis với config và secret tách biệt

Lab minh họa một cấu hình **không nhạy cảm** được mount qua Compose `configs`, một file **admin token** được mount qua `secrets`, và Redis dùng named volume. Web chỉ publish cổng trên `127.0.0.1` thông qua override local. Một smoke test dùng profile `test` kiểm tra HTTP và Redis nhưng **không cần đọc secret**.

### 6.1. Cây thư mục

```text
config-safe-lab/
├── compose.yaml
├── overlays/
│   └── local.yaml
├── env/
│   └── release.env
├── config/
│   └── app.json
├── app/
│   └── server.py
├── private/
│   └── admin_token.txt       # KHÔNG nằm trong config bundle
├── backup-allowlist.txt
└── .gitignore
```

Tạo thư mục và file bằng editor. Các lệnh tạo archive bên dưới dành cho **Bash trên Linux/macOS với tar, grep, sha256sum và openssl**; nếu dùng Windows/PowerShell, cần áp dụng cú pháp tương đương. Python chỉ chạy trong container nên không cần cài Python trên host.

### 6.2. Hai file cấu hình không bí mật

Tạo `config/app.json`:

```json
{
  "label": "config-safe-lab-v1",
  "feature_enabled": true
}
```

Tạo `env/release.env`:

```dotenv
APP_ENV=local
HOST_PORT=8098
```

File JSON chỉ chứa thông số demo; file env chỉ cung cấp nhãn môi trường và port. **Không thêm password/token vào hai file này** rồi vẫn coi chúng an toàn; mọi thay đổi đều cần được review.

### 6.3. Sinh token demo riêng

Ở gốc `config-safe-lab`:

```bash
mkdir -p private
umask 077
openssl rand -hex 32 > private/admin_token.txt
```

Đây là token ngẫu nhiên **chỉ dùng thử nghiệm**, không được in ra terminal/log. `umask 077` đặt quyền tạo file hạn chế trên Unix thường gặp. Docker Desktop, file sharing hoặc rootless engine có thể ảnh hưởng quyền đọc file trong container; kiểm tra đúng quyền thay vì mở rộng toàn bộ quyền host.

Trong production, nguồn bí mật nên là secret manager/vault phù hợp, có audit và rotation. Việc bài lab tự sinh token **không có nghĩa** ta có thể tự sinh lại khóa mã hóa gốc và đọc dữ liệu đã mã hóa bằng khóa cũ.

### 6.4. Viết Python app/server.py

```python
import hmac
import json
import os
import signal
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


PORT = int(os.environ.get("PORT", "8000"))
ENV_NAME = os.environ.get("APP_ENV", "local")
REDIS_HOST = os.environ.get("REDIS_HOST", "cache")
CONFIG_FILE = os.environ.get("CONFIG_FILE", "/etc/app.json")
TOKEN_FILE = os.environ.get("ADMIN_TOKEN_FILE", "/run/secrets/admin_token")

with open(CONFIG_FILE, encoding="utf-8") as stream:
    SETTINGS = json.load(stream)

with open(TOKEN_FILE, encoding="utf-8") as stream:
    ADMIN_TOKEN = stream.read().strip()

if not ADMIN_TOKEN:
    raise SystemExit("Admin token missing or empty")


def redis_command(*args):
    packet = f"*{len(args)}\r\n".encode()
    for value in args:
        raw = str(value).encode()
        packet += f"${len(raw)}\r\n".encode() + raw + b"\r\n"

    with socket.create_connection((REDIS_HOST, 6379), timeout=2) as conn:
        conn.settimeout(2)
        conn.sendall(packet)
        with conn.makefile("rb") as reply:
            line = reply.readline().strip()

    if line.startswith(b"+"):
        return line[1:].decode()
    if line.startswith(b":"):
        return int(line[1:])
    raise RuntimeError("Redis error or invalid response")


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, data):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        route = self.path.split("?", 1)[0]
        if route == "/health":
            try:
                ok = redis_command("PING") == "PONG"
            except (OSError, RuntimeError):
                ok = False
            self.respond(200 if ok else 503, {"ready": ok})
            return

        if route == "/status":
            self.respond(
                200,
                {"environment": ENV_NAME, "label": SETTINGS["label"]},
            )
            return

        if route == "/counter":
            try:
                value = redis_command("INCR", "lab:counter")
                self.respond(200, {"counter": value})
            except (OSError, RuntimeError):
                self.respond(503, {"error": "redis_unavailable"})
            return

        if route == "/admin":
            supplied = self.headers.get("X-Admin-Token", "")
            if not hmac.compare_digest(supplied, ADMIN_TOKEN):
                self.respond(403, {"error": "forbidden"})
                return
            self.respond(200, {"admin": True, "label": SETTINGS["label"]})
            return

        self.respond(404, {"error": "not_found"})


def main():
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)

    def stop(signum, frame):
        print(f"[web] signal={signum}, stopping", flush=True)
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    print("[web] started; token not printed", flush=True)
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
```

Code có bốn endpoint:

- `/health` kiểm tra kết nối Redis.
- `/status` trả environment và nhãn cấu hình **không bí mật**.
- `/counter` tăng key trong Redis, cho phép phân biệt dữ liệu runtime với config.
- `/admin` chỉ trả dữ liệu demo nếu request có header token hợp lệ; nếu thiếu token trả 403.

**Không mang HTTP server này vào production.** Nó chưa có TLS, rate limit, mô hình phân quyền người dùng, bảo vệ brute-force hoặc web server hardened. Secret chỉ được đọc từ file được mount; code không in giá trị. `hmac.compare_digest` chỉ xử lý phép so sánh chuỗi, không tự giải quyết những lớp bảo mật còn thiếu.

### 6.5. File compose.yaml hoàn chỉnh

```yaml
name: config-safe-lab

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

  web:
    image: python:3.12-alpine
    working_dir: /app
    command: ["python", "server.py"]
    environment:
      APP_ENV: ${APP_ENV:-local}
      PORT: "8000"
      REDIS_HOST: cache
      CONFIG_FILE: /etc/app.json
      ADMIN_TOKEN_FILE: /run/secrets/admin_token
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    configs:
      - source: app_settings
        target: /etc/app.json
    secrets:
      - admin_token
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
    stop_grace_period: 10s
    networks:
      - frontend_net
      - backend_net

  smoke:
    image: python:3.12-alpine
    profiles: ["test"]
    command:
      - python
      - -c
      - |
        import json
        import urllib.request
        for path in ("/health", "/status", "/counter"):
            with urllib.request.urlopen(
                "http://web:8000" + path, timeout=3
            ) as result:
                assert result.status == 200
                payload = json.load(result)
            print("SMOKE_OK", path, payload)
    depends_on:
      web:
        condition: service_healthy
    networks:
      - frontend_net

configs:
  app_settings:
    file: ./config/app.json

secrets:
  admin_token:
    file: ./private/admin_token.txt

volumes:
  redis_data:

networks:
  frontend_net:
  backend_net:
    internal: true
```

Điểm cần phân biệt:

| Thành phần | Có đưa vào configuration bundle? | Vì sao |
|---|---|---|
| `compose.yaml` | **Có**, sau review. | Ghi mô hình service, network, healthcheck, mount và secret reference. |
| `config/app.json` | **Có**, vì bài lab chỉ có giá trị không nhạy cảm. | Tái tạo cấu hình hoạt động của app. |
| `env/release.env` | **Có**, sau review. | Dùng nội suy `APP_ENV` và `HOST_PORT`. |
| `app/server.py` | **Có** trong lab. | Bind mount code vào container; thiếu nó web không chạy. |
| `private/admin_token.txt` | **Không** trong bundle thông thường. | Đây là secret value; phải provision riêng. |
| `redis_data` | **Không** trong config bundle. | Đây là dữ liệu runtime; cần backup dữ liệu riêng nếu cần giữ. |

Config `configs.app_settings` **không mã hóa JSON**. Secret `secrets.admin_token` được cấp cho service `web` và **không cấp cho smoke**. Redis AOF trong named volume hỗ trợ persistence theo cấu hình nhưng không phải backup khi host hỏng.

### 6.6. Chỉ publish web trên localhost khi thực hành

Tạo `overlays/local.yaml`:

```yaml
services:
  web:
    ports:
      - "127.0.0.1:${HOST_PORT:-8098}:8000"
```

Web không có `ports` trong base. Override local thêm mapping loopback của Docker host. Nếu dùng remote Docker Engine, `127.0.0.1` trong binding thuộc máy chạy Engine, không mặc định laptop của người dùng CLI.

### 6.7. File backup-allowlist.txt và .gitignore

Tạo `backup-allowlist.txt`:

```text
compose.yaml
overlays/local.yaml
env/release.env
config/app.json
app/server.py
backup-allowlist.txt
.gitignore
```

Tạo `.gitignore`:

```gitignore
private/
.env
.env.*
*.pem
*.key
*.tar.gz
__pycache__/
*.pyc
```

**Không đưa `private/` vào allowlist.** File `.gitignore` được giữ trong archive để phục hồi cách làm việc với Git, nhưng nó không tác động tới file nào được `tar` chọn.

## 7. Chạy lab và kiểm tra secret không được log

### 7.1. Kiểm tra Compose trước khi start

Từ thư mục `config-safe-lab`, sau khi tạo mọi file và token:

```bash
docker compose version
docker context show
docker compose --env-file ./env/release.env \
  -f compose.yaml -f overlays/local.yaml \
  config --quiet

docker compose --env-file ./env/release.env \
  -f compose.yaml -f overlays/local.yaml \
  up -d

docker compose --env-file ./env/release.env \
  -f compose.yaml -f overlays/local.yaml \
  ps --all
```

Nếu báo thiếu file secret hoặc config, xử lý source/permission trước khi start. Không sửa bằng cách paste token vào `environment` hoặc log. File-backed Compose secret trên Docker Desktop/rootless có đặc tính quyền truy cập khác nhau tùy backend; cần bảo đảm web được quyền đọc mà không mở quyền cho mọi người trên host.

### 7.2. Gọi API từ Docker host

```bash
curl -i http://127.0.0.1:8098/health
curl -i http://127.0.0.1:8098/status
curl -i http://127.0.0.1:8098/counter
curl -i http://127.0.0.1:8098/admin
```

Khi web/Redis healthy:

- `/health` trả 200 và `ready=true`.
- `/status` có `environment=local` và `label=config-safe-lab-v1`.
- `/counter` tăng số nguyên lưu trong Redis.
- `/admin` không có token header, **trả 403**; đây là hành vi mong muốn.

Để thử token **mà không in giá trị** hoặc đặt plaintext token vào `curl` command arguments, có thể chạy Python bên trong web container:

```bash
docker compose --env-file ./env/release.env \
  -f compose.yaml -f overlays/local.yaml \
  exec -T web python -c 'import urllib.request; token=open("/run/secrets/admin_token").read().strip(); req=urllib.request.Request("http://127.0.0.1:8000/admin",headers={"X-Admin-Token":token}); print(urllib.request.urlopen(req,timeout=3).status)'
```

Kết quả mong đợi là `200`, chỉ hiển thị HTTP status. **Không cấp quyền Docker exec lên container production cho người không được phép đọc secret**; chủ thể có quyền exec có thể truy cập nhiều dữ liệu của process/container.

### 7.3. Smoke test một lần

```bash
docker compose --env-file ./env/release.env \
  -f compose.yaml -f overlays/local.yaml \
  --profile test run --rm smoke
```

Output dự kiến gồm ba dòng `SMOKE_OK`. Smoke chỉ gọi endpoint HTTP không cần token, không có secret mount. Một smoke pass **không** đồng nghĩa bài đã kiểm chứng backup, tính an toàn ứng dụng hoặc khả năng restore dữ liệu.

## 8. Tạo bản sao allowlist thay vì nén toàn thư mục

Tại root `config-safe-lab`, chạy:

```bash
tar -czf ../config-snapshot-lab.tar.gz -T backup-allowlist.txt
tar -tzf ../config-snapshot-lab.tar.gz
```

Archive nằm ở thư mục cha, chứa các file được khai báo trong `backup-allowlist.txt`. Nếu thiếu tệp đầu vào, `tar` có thể báo lỗi; cần coi đó là **backup chưa đầy đủ**, không bỏ qua.

**Điều kiện an toàn trước khi tạo archive thật:** kiểm tra tệp regular/symlink, quyền đọc, đường dẫn, nội dung, kích thước và sự phù hợp của allowlist. Nếu pull request không tin cậy có thể sửa `backup-allowlist.txt`, nó có thể cố tình thêm secrets vào archive; không dùng bản do PR tự ý thay làm backup có quyền production.

### 8.1. Kiểm tra danh sách entry cấm trong lab

```bash
if tar -tzf ../config-snapshot-lab.tar.gz |
   grep -E '(^|/)private(/|$)|(^|/)\.env$|\.pem$|\.key$'
then
  echo "BACKUP_FAIL: sensitive path present" >&2
  exit 1
else
  echo "BACKUP_PATH_CHECK_PASS"
fi
```

Kết quả bình thường là `BACKUP_PATH_CHECK_PASS`. Lệnh chỉ kiểm tra **tên entry**, không chứng minh tệp `config/app.json` hoặc `compose.yaml` không có token hard-coded. Dự án thật phải dùng thêm **secret scanning nội dung** và review người có quyền; secret có thể nằm trong file tên rất bình thường.

Một `grep` trả exit code khác 0 vì không tìm thấy mẫu được xử lý có chủ đích trong nhánh `else`, nên không đồng nghĩa script bị lỗi backup.

### 8.2. Tạo checksum và xác minh

```bash
(
  cd ..
  sha256sum config-snapshot-lab.tar.gz > config-snapshot-lab.tar.gz.sha256
  sha256sum -c config-snapshot-lab.tar.gz.sha256
)
```

Checksum giúp kiểm tra file không bị thay đổi so với giá trị tham chiếu, **không mã hóa nội dung**. Nếu người tấn công sửa được **cả archive và checksum** ở cùng nơi lưu, họ cũng có thể tính checksum mới; cần dùng checksum từ nguồn đáng tin cậy, chữ ký/immutability hoặc kiểm soát quyền phù hợp với rủi ro.

Không đăng archive lên public bucket/chat/email chỉ vì đã loại `private/`. Bản cấu hình có thể còn chứa hostname, đường dẫn nội bộ, tên registry hoặc các tham chiếu cần bảo vệ.

## 9. Restore drill: khôi phục vào project mới

Đọc được archive không có nghĩa sẽ dựng lại được stack. Cần **khôi phục trên host hoặc project cô lập**, dùng một secret mới của lab và quan sát dữ liệu Redis mới.

### 9.1. Kiểm tra trước khi giải nén

Từ root `config-safe-lab`:

```bash
(
  cd ..
  sha256sum -c config-snapshot-lab.tar.gz.sha256
)
```

Nếu archive lấy từ nguồn ngoài, phải kiểm tra **danh sách entry, đường dẫn traversal, symlinks và độ tin cậy chữ ký** trước khi giải nén. Bài này giả định archive được tạo từ allowlist do người học vừa review; không giải nén nguồn không tin cậy vào thư mục đang chứa dữ liệu quan trọng.

### 9.2. Giải nén tại thư mục mới

```bash
mkdir -p ../config-restore-lab
tar -xzf ../config-snapshot-lab.tar.gz -C ../config-restore-lab
cd ../config-restore-lab
```

Thư mục mới có `compose.yaml`, `overlays/local.yaml`, `env/release.env`, `config/app.json`, `app/server.py`, `backup-allowlist.txt` và `.gitignore`. Nó **không** có `private/admin_token.txt` hoặc dữ liệu từ Redis volume gốc.

### 9.3. Cấp lại token riêng cho lab

```bash
mkdir -p private
umask 077
openssl rand -hex 32 > private/admin_token.txt
```

Với lab này, token chỉ bảo vệ một endpoint demo, không dùng để mã hóa hoặc định danh dữ liệu tồn tại, nên có thể cấp mới. **Trong production**, không áp dụng máy móc:

- Password database phải tương thích với tài khoản DB **đang tồn tại**; đổi file password không tự đổi account đã tạo.
- API token tích hợp phải được đăng ký và rotate đúng phía đối tác/client.
- Khóa mã hóa dữ liệu cũ có thể phải được **restore nguyên gốc từ key escrow/secret manager**.
- Signing keys có thể phải giữ các phiên bản cũ trong thời hạn token/đối tượng ký còn hợp lệ.
- Chứng chỉ TLS phải được cấp đúng identity/trust chain; quy trình có audit và người chịu trách nhiệm.

### 9.4. Tránh trùng project và host port

Project gốc thường đang publish `127.0.0.1:8098`. Trên Bash, thay port chỉ cho lệnh Compose và đặt project mới `config-restore-lab`:

```bash
HOST_PORT=8099 docker compose \
  --env-file ./env/release.env \
  -p config-restore-lab \
  -f compose.yaml -f overlays/local.yaml \
  config --quiet

HOST_PORT=8099 docker compose \
  --env-file ./env/release.env \
  -p config-restore-lab \
  -f compose.yaml -f overlays/local.yaml \
  up -d
```

Biến môi trường gán trước lệnh có thể ưu tiên hơn `HOST_PORT=8098` trong file đầu vào của Compose. Trên PowerShell, cú pháp gán tạm khác Bash. Project name giúp tách container, network và named volume mặc định, nhưng **không namespace host ports** hay CPU/RAM.

### 9.5. Kiểm tra hành vi sau restore

```bash
HOST_PORT=8099 docker compose \
  --env-file ./env/release.env \
  -p config-restore-lab \
  -f compose.yaml -f overlays/local.yaml \
  ps --all

curl -i http://127.0.0.1:8099/health
curl -i http://127.0.0.1:8099/status
curl -i http://127.0.0.1:8099/admin
curl -i http://127.0.0.1:8099/counter
```

Kỳ vọng:

- `/status` vẫn có nhãn `config-safe-lab-v1` từ config đã phục hồi.
- `/admin` không có token trả 403; có thể kiểm tra token mới bằng lệnh nội bộ ở mục 7.
- Redis của project mới không tự có key từ volume gốc. Với volume mới hoàn toàn, lần `/counter` đầu tiên thường trả 1.
- Nếu trước đó đã chạy project restore này, volume có thể đã có dữ liệu; không xóa volume chỉ để ép kết quả demo.

**Kết luận:** archive giúp tái tạo **cấu hình và code**, còn secret và dữ liệu runtime có chu trình phục hồi riêng. Chỉ khi đúng secret, image, schema và data được khôi phục, hệ thống mới có cơ hội đạt chức năng nghiệp vụ ban đầu.

### 9.6. Dọn riêng project phục hồi

```bash
HOST_PORT=8099 docker compose \
  --env-file ./env/release.env \
  -p config-restore-lab \
  -f compose.yaml -f overlays/local.yaml \
  --profile test down
```

`down` mặc định giữ named volume Redis. Khi cần xóa dữ liệu **thử nghiệm** sau khi được phép, cần xác minh project/volume và retention; không dùng `--volumes` trên project chứa dữ liệu quan trọng.

## 10. Khôi phục secret: khi nào rotation, khi nào phải giữ khóa gốc?

Loại bí mật quyết định khả năng phục hồi:

| Secret | Có thể cấp lại không? | Điều kiện |
|---|---|---|
| Token API ngắn hạn | Thường có thể rotate/cấp mới | Thu hồi token cũ, cập nhật bên dùng token, audit. |
| Password DB đã khởi tạo | Có thể đổi, nhưng không chỉ thay file | Phải thay credential account DB và đồng bộ các client. |
| TLS private key/certificate | Có thể cấp mới theo PKI policy | Đúng hostname/identity, trust chain, triển khai và thu hồi phù hợp. |
| SSH deploy key | Có thể cấp mới nếu quyền cho phép | Cập nhật authorized key/CI và xóa quyền khóa cũ. |
| Encryption key dùng để giải mã dữ liệu đã lưu | **Không thể tùy ý tạo mới** để đọc dữ liệu cũ | Phải restore đúng key/version hoặc có kế hoạch re-encryption. |
| Signing key kiểm chứng token cũ | Cần đánh giá thời hạn đối tượng đã ký | Có thể phải giữ key cũ theo key ID/rotation policy. |
| Credential root của vault/secret store | Cần quy trình DR đặc biệt | Phân tách nhiệm vụ, backup/recovery material và audit. |

Vì thế, “không copy secrets vào config bundle” **không có nghĩa bỏ backup secrets**. Hệ thống cần **một kế hoạch riêng** được bảo vệ mạnh hơn, để người có quyền phù hợp khôi phục đúng khóa hoặc thực hiện rotation.

### Phân tách quyền tối thiểu

Người được phép đọc cấu hình để debug không nhất thiết cần:

- Quyền truy xuất password DB production.
- Quyền đọc encryption key hoặc signing key.
- Quyền restore dữ liệu khách hàng.
- Quyền push image registry production.
- Quyền điều khiển Docker daemon trên host khác.

Khi backup secret buộc phải tồn tại dưới dạng file mã hóa, **khóa giải mã không được nằm cạnh archive với cùng quyền đọc/ghi không kiểm soát**. Dùng key manager/escrow và chính sách kiểm toán, không tin rằng đổi extension `.enc` là đủ.

## 11. Phân biệt khôi phục cấu hình và khôi phục dữ liệu

| Sau khi chỉ restore config bundle | Có gì / còn thiếu gì |
|---|---|
| Compose models, overrides, code, config JSON | Có thể tái tạo cấu trúc nếu source và path đúng. |
| File secret đã được loại khỏi archive | **Thiếu**, cần provision riêng. |
| Image runtime đúng phiên bản | Có thể cần pull từ registry; source backup không bảo đảm digest còn tồn tại. |
| Redis named volume bản gốc | **Không có** trong project restore mới; cần data backup nếu muốn phục hồi giá trị cũ. |
| PostgreSQL schema/data | Cần backup nhất quán, restore, migration tương thích với app version. |
| DNS/TLS/firewall/external network | Có thể cần tài liệu và cấu hình hạ tầng độc lập. |
| Host OS/Docker Engine/cgroup/storage | Phải chuẩn bị capacity, phiên bản và quyền tương thích. |
| Quản lý secret/registry | Phụ thuộc vault, CI identity, repository và policy truy cập. |

**RTO** là mục tiêu thời gian khôi phục dịch vụ; **RPO** là mức mất dữ liệu có thể chấp nhận sau phục hồi. Backup cấu hình đầy đủ có thể giảm thời gian dựng lại stack nhưng **không tự quyết định RPO của database**. Cần lịch backup dữ liệu, kiểm thử restore và bằng chứng thời điểm dữ liệu được bảo vệ.

Không `tar` thư mục database đang mở mà không hiểu cơ chế nhất quán của database. PostgreSQL, MySQL và Redis có phương pháp backup/restore khác nhau; một volume mount được thấy trong Compose không phải bằng chứng rằng mọi record đã được flush và phục hồi được.

## 12. Image digests và khả năng tái tạo release

Tệp `compose.yaml` có thể chứa:

```yaml
services:
  web:
    image: registry.example.com/team/web:latest
```

Nhưng tag mutable có thể trỏ tới một image khác theo thời gian. Một bản config backup chứa `latest` có thể phục hồi **sai mã ứng dụng** dù YAML không đổi.

Để giảm rủi ro:

1. Build trên pipeline tin cậy từ commit được review.
2. Test image, không chỉ test source ở một runtime khác.
3. Publish image và lưu **digest thực tế**, platform và thông tin provenance.
4. Bảo đảm registry có retention/immutability hoặc backup image artifact theo chính sách.
5. Khi restore, pull image đúng digest rồi chạy smoke/integration tests.
6. Đừng lưu registry token trong archive: lưu **quy trình cấp token** và quyền registry cần thiết.

Nếu ứng dụng cần build lại từ source sau sự cố, backup phải bao gồm Dockerfile/lockfiles/build scripts hoặc tham chiếu repo có thể truy xuất. Không coi Docker build cache local là artifact phục hồi đáng tin cậy trên host mới.

## 13. Kho lưu bản sao: mã hóa, quyền và integrity

Một config bundle đã loại secret value vẫn có thể bộc lộ thông tin nội bộ: tên registry, service topology, IP, hostname, secret reference IDs, tệp reverse proxy. Vì vậy:

- Lưu trên storage có **ACL/least privilege** và audit.
- Áp dụng mã hóa khi truyền/lưu phù hợp mức phân loại.
- Đặt retention và cơ chế bảo vệ khỏi xóa/sửa trái phép theo yêu cầu.
- Tách nguồn đáng tin cậy cho checksum/chữ ký khỏi nơi attacker có thể thay cả archive và metadata.
- Dùng immutable backup hoặc khóa ghi phù hợp với khả năng ransomware/thao tác nhầm.
- Đặt ít nhất một bản trong failure domain độc lập với host chính nếu cần chịu được mất host.
- Ghi ownership, người phê duyệt và tần suất diễn tập restore.

Checksum `sha256sum` giúp phát hiện khác biệt bit **nếu giá trị tham chiếu đáng tin**; nó không thay authentication/chữ ký, không mã hóa secret và không chứng minh archive an toàn về nội dung.

### Tránh CI artifact rò rỉ

Nhiều CI providers có retention/quyền download artifact rộng hơn Git repo hoặc vault. Không mặc định upload backup lên artifact của mọi pull request. Một PR không tin cậy có thể sửa allowlist/script để đưa secrets vào archive, đặc biệt nguy hiểm trên runner có token production. Phải giữ secret write/read permissions, bảo vệ nhánh job backup và review file được đóng gói.

## 14. Hướng dẫn kiểm tra và xử lý sai sót

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
|---|---|---|
| Archive có `private/admin_token.txt` | Allowlist sai, nén cả project hoặc path bị lợi dụng. | Không phát hành, điều tra nguồn, rotate secret nếu đã lộ. |
| `.gitignore` bỏ qua secret nhưng tar vẫn copy | tar không dùng .gitignore. | Dùng allowlist và quét nội dung. |
| Restore thiếu file `/run/secrets/admin_token` | Chưa provision secret sau giải nén. | Lấy qua secret manager/cấp lab token mới; không nhặt từ log. |
| File `config/app.json` chứa token | File configs không tự là bí mật được mã hóa. | Phân loại lại, đưa secret vào kênh riêng và xử lý lộ. |
| App trả 403 trên `/admin` | Header thiếu/sai token hoặc token đã rotate. | Kiểm tra auth flow có quyền, không in credential. |
| Web healthy nhưng data Redis không giống nguồn | Config backup không chứa named volume. | Restore dữ liệu theo runbook riêng. |
| Image pull thất bại | Thiếu registry access, tag/digest mất hoặc auth hết hạn. | Cấp quyền đúng từ vault/CI, kiểm tra artifact retention. |
| `docker compose config` lộ secret trong log | Environment chứa value bí mật, CI dump config. | Thu hồi/rotate, xử lý log và dùng secret store. |
| Git history còn secret đã xóa | File từng được track/commit. | Xử lý history/các bản sao và revoke/rotate. |
| Checksum pass nhưng archive bị thay | Archive và checksum cùng bị chỉnh sửa. | Dùng chữ ký/manifest tin cậy, storage protection. |
| Restore cùng host bị port conflict | Hai project publish cùng `127.0.0.1:8098`. | Dùng project mới và `HOST_PORT` khác. |
| App start nhưng mount thiếu source | Allowlist bỏ sót file, path base sai, permission không phù hợp. | Kiểm tra Compose file order, mount source và quyền. |
| DB password file mới không login được | Account DB cũ không tự đổi theo file mới. | Dùng recovery/rotation DB đúng quy trình. |
| Dữ liệu mã hóa không giải được bằng key mới | Key gốc cần thiết nhưng không được phục hồi. | Key escrow/version/re-encryption plan. |
| Dọn lab làm mất Redis data | Dùng `down --volumes` hoặc xóa nhầm project. | Dùng `down` mặc định; xác minh trước khi xóa volume. |
| Backup tồn tại nhưng khôi phục thiếu service | Không diễn tập restore, manifest thiếu dependency. | Bổ sung allowlist/runbook qua review và thử restore lại. |

### Trình tự xử lý khi restore không thành công

1. Xác minh nguồn archive và checksum/chữ ký từ nguồn tin cậy.
2. Xem danh sách entry, kiểm tra đường dẫn và những file còn thiếu.
3. Kiểm tra Docker context, Compose CLI, `-f`, `--env-file`, project name.
4. Provision secrets theo quyền mà **không in value**, xác định loại secret có cần giữ gốc không.
5. Pull đúng image/digest, chuẩn bị external networks/storage dependencies.
6. Phục hồi dữ liệu DB/volume riêng, đối chiếu schema và version ứng dụng.
7. Chạy `docker compose config --quiet`, `ps --all`, đọc log đã lọc dữ liệu nhạy cảm.
8. Chạy health/smoke, đối chiếu nghiệp vụ và dữ liệu; chỉ mở traffic khi đạt tiêu chí.
9. Ghi thiếu sót vào allowlist/manifest và diễn tập lại theo chính sách.

## 15. Runbook phục hồi thực tế phải có những bước nào?

```mermaid
flowchart TD
    I["Sự cố hoặc bài diễn tập được phê duyệt"] --> A["Lấy archive và xác minh nguồn/chữ ký/checksum"]
    A --> P["Giải nén trong khu vực cô lập"]
    P --> H["Chuẩn bị host/Engine, network, registry, storage"]
    H --> S["Cấp/khôi phục secrets từ kho riêng"]
    S --> D{"Có dữ liệu cần phục hồi?"}
    D -->|"Có"| DB["Restore dữ liệu nhất quán + schema validation"]
    D -->|"Không, chỉ lab"| E["Tạo volume dữ liệu mới"]
    DB --> E2["Pull đúng digest / build từ nguồn tin cậy"]
    E --> E2
    E2 --> U["Start dependency, web/worker và chờ health"]
    U --> T["Smoke/integration tests, kiểm tra quyền và dữ liệu"]
    T --> G{"Đạt RTO/RPO và acceptance gates?"}
    G -->|"Có"| O["Mở traffic, theo dõi, ghi audit"]
    G -->|"Không"| R["Giữ cô lập, khắc phục/restore lại"]
```

Bên cạnh các bước kỹ thuật cần ghi **người chịu trách nhiệm**, phương án go/no-go, kênh liên lạc, backup ID, khoảng thời gian phục hồi và cách thu bằng chứng. Không có một thứ tự startup/migration giống nhau cho mọi database: có trường hợp DB container phải tồn tại trước để nhận restore, trong khi app chỉ được start sau khi schema và dữ liệu đã sẵn sàng.

### Kế hoạch backup khác kế hoạch restore

Một lịch chạy backup thành công không chứng minh nó **được restore đúng**. Cần định kỳ thử trên host/project khác:

- Lấy được artifact trong điều kiện mất host chính.
- Tìm được image digest và secret store theo quyền được phê duyệt.
- Dựng đúng cổng/network/volume không ảnh hưởng production.
- Phục hồi dữ liệu và đối chiếu số lượng/bất biến nghiệp vụ.
- Chạy smoke test, migration compatibility và kiểm tra auth.
- Đo thời gian khôi phục thực để đối chiếu RTO và dữ liệu còn giữ được để đối chiếu RPO.

Không chạy thử backup/restore bằng các thao tác phá dữ liệu trên production chỉ để “chứng minh” quy trình.

## 16. Checklist sao lưu cấu hình an toàn

| Câu hỏi | Điều phải đạt |
|---|---|
| Có danh sách file cần backup không? | Allowlist tường minh, chỉ file đã review. |
| Có đủ Compose base/override và thứ tự dùng không? | Manifest ghi đúng `-f` và profile. |
| Build inputs có được bảo vệ không? | Source commit/Dockerfile/lockfile hoặc artifact digest có thể truy xuất. |
| File env/config có chứa secret không? | Đã phân loại nội dung và secret scan. |
| Có backup cả `private/`, `.env`, `~/.docker` hoặc DB dump không? | **Không** trong config bundle thường; mỗi loại có nơi và quyền bảo vệ riêng. |
| Secret sẽ được cấp/khôi phục thế nào? | Secret manager/rotation/escrow và người chịu trách nhiệm. |
| Khóa mã hóa cũ có còn dùng để giải mã không? | Có kế hoạch key version/escrow, không thay khóa ngẫu nhiên. |
| Dữ liệu DB/Redis được backup ở đâu? | Bản sao nhất quán riêng, rõ thời điểm, RPO và cách restore. |
| Có symlink/path traversal không? | Đã review source và archive entries. |
| Archive có mã hóa/ACL/retention phù hợp không? | Có phân quyền, audit, nơi lưu tin cậy. |
| Checksum/chữ ký có nguồn tin cậy không? | Không để attacker sửa cả backup và checksum mà không bị phát hiện. |
| CI/PR có được phép tạo/tải backup không? | Nhánh tin cậy và quyền tối thiểu, không cấp production secret cho nguồn không tin cậy. |
| Backup trên host khác có restore được không? | Đã diễn tập config + secrets + data + smoke trên môi trường cô lập. |
| Nếu có dấu hiệu lộ secret, xử lý thế nào? | Dừng phân phối, điều tra, revoke/rotate và xử lý bản sao/log. |

## 17. Bài tập và câu hỏi tự kiểm tra

**Bài 1 — Phân loại.** Với `compose.yaml`, `config/app.json`, `private/admin_token.txt`, `Dockerfile`, `dump.sql`, `release.env` và `~/.docker/config.json`, hãy phân nhóm và giải thích vì sao tên file không đủ để quyết định độ nhạy cảm.

**Bài 2 — Nguy cơ tar.** Vì sao `tar -czf all.tar.gz .` thường không phù hợp để sao lưu cấu hình? `.gitignore` có lọc nội dung mà tar lấy không?

**Bài 3 — Compose environment.** Phân biệt `--env-file`, service `env_file`, `environment`, `configs` và `secrets`. Khi nào một file “cấu hình” phải được xem là secret?

**Bài 4 — Allowlist.** Viết `backup-allowlist.txt` đủ để dựng lại lab nhưng không chứa token/dữ liệu Redis. Tại sao vẫn cần quét nội dung của file được phép?

**Bài 5 — Secrets khi startup.** Nếu `private/admin_token.txt` thiếu hoặc rỗng, web sẽ xử lý thế nào? Vì sao không nên tự cấp token bằng cách in một chuỗi cố định lên log?

**Bài 6 — Test admin.** Khi gọi `/admin` không có header token, API trả gì? Có thể kiểm tra quyền mà không hiển thị plaintext token trong terminal bằng cách nào?

**Bài 7 — Archive inspection.** `tar -tzf` cung cấp loại bằng chứng nào? Symlink và nội dung secret nằm trong file tên vô hại có thể vượt qua kiểm tra đường dẫn không?

**Bài 8 — Checksum.** `sha256sum -c` giải quyết việc gì? Nếu người khác sửa được cả archive và checksum, bạn sẽ thêm biện pháp nào?

**Bài 9 — Restore isolation.** Vì sao dùng `-p config-restore-lab` và host port 8099 thay vì ghi đè project cũ đang chạy ở 8098?

**Bài 10 — Data khác config.** Khi chỉ restore config bundle sang project mới, vì sao bộ đếm Redis không tự giữ giá trị cũ? Cần bổ sung backup nào để đáp ứng RPO?

**Bài 11 — Rotate token.** Vì sao token demo của lab có thể được tạo lại? Với token tích hợp production, cần phối hợp với những người/hệ thống nào?

**Bài 12 — Encryption key.** Dữ liệu mã hóa bằng K1 có tự giải mã bằng K2 vừa tạo không? Vì sao cần escrow/key versions và kiểm tra restore?

**Bài 13 — Git history.** Secret từng commit rồi bị xóa. Vì sao thêm `private/` vào `.gitignore` không đủ? Trình tự xử lý lộ thông tin là gì?

**Bài 14 — CI artifacts.** Vì sao không nên cấp quyền đọc production secrets cho một job backup từ fork pull request? Nó có thể thay allowlist/script ra sao?

**Bài 15 — Image digest.** `image: web:latest` có rủi ro gì khi phục hồi sau nhiều tháng? Bạn cần lưu những metadata nào của image đã test?

**Bài 16 — Phân quyền.** Người được phép download config bundle có cần đọc DB password hoặc database dump không? Đề xuất mô hình phân quyền ba luồng backup.

**Bài 17 — Restore thiếu file.** Nếu host mới báo thiếu healthcheck script hoặc reverse proxy config, làm sao sửa allowlist theo review thay vì chép cả ổ đĩa cho nhanh?

**Bài 18 — Runbook.** Viết trình tự kiểm tra nguồn archive, cấp secrets, restore database, pull digest, start service, chạy smoke và quyết định go/no-go.

**Bài 19 — Incident response.** Một config archive vô tình chứa registry token và được upload lên storage public. Hãy đề xuất bước khẩn cấp, thu hồi/rotate, audit và ngăn tái diễn.

**Bài 20 — RTO/RPO.** Một team chỉ backup cấu hình sau mỗi release. Có thể suy ra RPO database = 0 không? Cần diễn tập gì để chứng minh khả năng phục hồi?

### Dọn project lab

Ở **thư mục gốc** `config-safe-lab`:

```bash
docker compose --env-file ./env/release.env \
  -f compose.yaml -f overlays/local.yaml \
  --profile test down
```

`down` mặc định dừng/xóa container và network của project nhưng **giữ named volume `redis_data`**. File `private/admin_token.txt` trên host vẫn còn; việc thu hồi/xóa token lab theo chính sách workspace là quyết định riêng.

Không dùng `down --volumes` để “xóa secret” hoặc chữa lỗi sao lưu; cờ này có thể xóa Redis data. Với archive và checksum thử nghiệm đặt ở thư mục cha, chỉ xóa khi không còn cần dữ liệu/bằng chứng diễn tập và đã xác định đúng file.

## 18. Ghi nhớ

- **Backup cấu hình theo allowlist và nguồn versioned, không nén mù quáng cả project.** Giữ Compose files, runtime configs, build inputs và manifest cần thiết để tái tạo.
- **Secrets không thuộc config bundle dùng chung.** Lưu tham chiếu và quy trình cấp lại/khôi phục từ secret manager; secret values, private keys và Docker auth có lớp bảo vệ riêng.
- **`.gitignore` không lọc tar và không xóa lịch sử Git.** Kiểm tra cả path, nội dung, symlink, CI artifacts và log.
- **`--env-file`, service `env_file`, `environment`, `configs` và `secrets` khác nhau.** File được gọi là “config” vẫn có thể chứa bí mật.
- **Named volume không phải backup dữ liệu nhất quán.** Backup config có thể dựng lại service nhưng không tự trả lại Redis/PostgreSQL records hoặc đạt RPO.
- **Không phải secret nào cũng được phép sinh lại.** Token có thể rotate với client; encryption key cũ có thể bắt buộc phải khôi phục nguyên vẹn để đọc dữ liệu.
- **Checksum không mã hóa và không tự xác thực nguồn.** Dùng lưu trữ có quyền, tính toàn vẹn tin cậy, retention và diễn tập restore.
- **Restore vào project/host cô lập** để chứng minh đủ cấu hình, secret provisioning, image/version, dữ liệu và health/smoke trước khi khôi phục môi trường thật.
