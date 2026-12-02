# Triển khai trên một host

## Chuẩn bị host, runtime, registry và quyền thực thi

Một Docker Compose file có thể hợp lệ nhưng triển khai thất bại trên máy chủ: Docker Engine chưa chạy, CLI chọn nhầm Docker context, image không có ở registry, tài khoản deploy thiếu quyền, host hết disk, cổng host đã bị chiếm hoặc ứng dụng thiếu secrets. Ngay cả khi **docker compose up -d** báo thành công, container vẫn có thể unhealthy, kết nối Redis/PostgreSQL thất bại hoặc dữ liệu chưa được backup.

Bài thuộc chương **Triển khai trên một host** của module **DEVOPS_DOCKER_COMPOSE**. Module hướng dẫn khai báo và vận hành stack nhiều container với service, network, volume, biến môi trường, healthcheck, phụ thuộc, secrets, dữ liệu bền vững và xử lý sự cố. Bài này tập trung vào **bốn lớp tiền triển khai**: **host**, **runtime**, **registry** và **quyền thực thi**, rồi kiểm chứng chúng qua một stack Compose có thể tái tạo.

> **Quy tắc:** Xác minh đúng **host → Engine/context → Compose model → registry image → quyền thao tác → health/smoke và dữ liệu**. Một lệnh CLI thành công không thể thay thế toàn bộ những bằng chứng đó.

### 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Kiểm kê OS, kiến trúc CPU, CPU/RAM/disk, network, clock và tài nguyên host trước deploy.
2. Phân biệt Docker CLI, Docker Engine/daemon, Compose v2 plugin và Docker context.
3. Chẩn đoán lỗi CLI có sẵn nhưng daemon chưa chạy, socket bị từ chối hoặc context trỏ sai host.
4. Đánh giá quyền rootful/rootless, docker group, sudo, Docker socket và CI deploy identity.
5. Xác thực private registry, phân biệt image tag với digest, kiểm tra quyền pull và kiến trúc.
6. Tách build/test/push trong CI khỏi pull/up trên deploy host.
7. Chuẩn bị Compose project với image từ local build hoặc registry mà không lưu token trong YAML.
8. Triển khai lab Python API + Redis + Nginx gateway, healthchecks, network DNS và named volume.
9. Kiểm tra cấu hình, container/image, logs, health và smoke từ đúng host.
10. Lập runbook go/no-go về backup, TLS, firewall, secrets, rollout và rollback.

### 2. Mô hình triển khai trên một host

~~~mermaid
flowchart LR
    Source["Source + CI build/test"] --> Image["Image tag + digest"]
    Image --> Registry["Registry public/private"]
    Registry -->|"docker pull"| Engine["Docker Engine trên host"]
    Operator["Operator/CI được ủy quyền"] --> CLI["Docker CLI + Compose v2"]
    CLI --> Engine
    Engine --> Network["Compose network"]
    Network --> Gateway["gateway: Nginx"]
    Network --> API["api: Python HTTP"]
    Network --> Cache["cache: Redis"]
    Cache --> Volume["Named volume cache_data"]
    Host["Host OS/disk/RAM/network"] --> Engine
~~~

Stack trên **một host** phụ thuộc chung vào máy đó. Nếu host hoặc disk hỏng, mọi service và volumes tại host đều có thể bị ảnh hưởng. Docker Compose không tự cung cấp high availability đa host.

| Lớp | Câu hỏi quan trọng | Bằng chứng |
|---|---|---|
| Host | OS/arch, dung lượng, network và đồng hồ đã sẵn sàng? | uname, df, free, firewall |
| Runtime | Daemon có chạy và có tương thích CLI/plugin? | docker version/info |
| Context | CLI điều khiển daemon nào? | docker context show/ls |
| Artifact | Image nào được duyệt, có đúng digest/platform? | pull/inspect/manifest |
| Quyền | Ai được SSH, gọi Docker, pull registry, đọc secret? | id, groups, policy |
| Compose | File set, service, port, network và volume nào hiệu lực? | docker compose config |
| Ứng dụng | Cache/API/gateway đã healthy và có smoke test? | ps, logs, curl |
| Dữ liệu | Named volume có backup/restore plan? | volume inventory, backup ID |

### 3. Kiểm kê OS, kiến trúc và user

Trên Linux host được phép quản trị:

~~~bash
uname -a
uname -m
cat /etc/os-release
date -u
id
~~~

Ghi lại:

- **Distro/release** được Docker Engine và security support phù hợp.
- **CPU arch** như amd64/x86_64 hoặc arm64/aarch64; image registry phải có platform phù hợp.
- **Clock/NTP** đúng cho TLS certificates, log correlation và token expiration.
- **Host identity** là VM nào, bare metal hay Docker Desktop Linux VM.
- **User identity** thực hiện deploy và cơ chế cấp quyền Docker/SSH của họ.

Nếu host là Docker Desktop/WSL, daemon có thể nằm trong Linux VM với cấp phát RAM/disk riêng; các lệnh của hệ điều hành desktop không nhất thiết mô tả đúng data-root của daemon.

### 4. CPU, RAM, disk và lưu trữ

Lệnh quan sát trên Linux:

~~~bash
free -h
df -h
df -i
nproc
~~~

Khi Docker chạy:

~~~bash
docker info --format '{{.DockerRootDir}}'
docker system df
docker volume ls
~~~

Không mặc định data-root là **/var/lib/docker**: rootless Docker hoặc cấu hình riêng có thể dùng đường dẫn khác.

~~~text
Host storage cần tính:
- Image hiện tại và image mới
- Image cũ cần giữ cho rollback
- Container writable layers và logs
- Named volumes của database/cache
- Build cache nếu host cũng build
- Backup staging và khoảng trống dự phòng
~~~

Ví dụ nếu image mới 1 GiB, logs 500 MiB và database dự kiến tăng nhanh nhưng disk chỉ còn 300 MiB, chưa nên deploy. **Không dùng docker system prune -a --volumes để chữa cháy**: đó có thể xóa dữ liệu, artifact hoặc khả năng rollback. Kiểm kê và dọn đúng tài nguyên.

CPU/RAM phải tính tải cực đại của cả gateway, API, Redis/database và OS, không lấy mức tiêu thụ lúc rảnh làm bằng chứng đủ tài nguyên production.

### 5. Network, cổng host và firewall

Trước khi chạy, xác định:

- **Inbound**: dịch vụ cần chỉ ở localhost/VPN hay phục vụ Internet qua HTTPS?
- **Outbound**: host có truy cập DNS, registry, monitoring, backup storage và NTP?
- **Service DNS**: API có gọi Redis bằng **cache:6379** trong Compose network?
- **Port conflicts**: port 80/443 hoặc port của gateway đã bị process khác giữ?
- **TLS**: ai quản lý certificate, trust chain và renewal?
- **Firewall**: cloud security group và firewall trong host có đúng quy tắc?

~~~bash
ip address
ip route
ss -lnt
getent hosts registry-1.docker.io
~~~

Không phải Linux tối giản nào cũng cài sẵn các công cụ này; dùng công cụ tương đương của distro khi cần.

**Không publish Redis 6379 hoặc PostgreSQL 5432 ra Internet chỉ để app kết nối.** Các service cùng Compose network có thể gọi nhau qua DNS và cổng nội bộ mà không cần host **ports**.

### 6. Docker CLI, Engine, Compose v2 và context

| Thành phần | Lệnh | Chứng minh |
|---|---|---|
| Docker CLI | docker --version | Có client binary |
| Docker Engine | docker version; docker info | Có thể nói chuyện với Server |
| Compose plugin v2 | docker compose version | Có plugin hỗ trợ Compose |
| Docker context | docker context show/ls | Endpoint daemon được chọn |
| Buildx nếu cần | docker buildx version | Có khả năng build chuyên biệt |
| Image store | docker image ls | Images cục bộ của daemon hiện tại |

~~~bash
docker --version
docker version
docker compose version
docker info
docker context show
docker context ls
~~~

**docker --version thành công không đồng nghĩa Engine đang chạy.** Khi gặp **Cannot connect to the Docker daemon**, kiểm tra service, endpoint, context, DOCKER_HOST, permission và network của daemon từ xa.

Các ví dụ trong bài dùng plugin **docker compose** (có dấu cách), không giả định binary legacy **docker-compose** có cùng phiên bản/tính năng.

### 7. Cài runtime từ nguồn được quản lý

Quy trình chuẩn cho host mới:

1. Xác minh distro/release/CPU và các packages cũ có thể xung đột.
2. Sử dụng repository Docker Engine chính thức hoặc nguồn package nội bộ đã duyệt với signing key đúng.
3. Cài Engine, CLI và Compose v2 plugin tương thích.
4. Ghi nhận version và kế hoạch cập nhật bảo mật.
5. Bật/kiểm tra daemon theo cơ chế OS, xác minh storage/network.
6. Chỉ cấp Docker access cho deploy identity được ủy quyền.
7. Chạy preflight/khởi động một workload test trước khi dùng image nghiệp vụ.

Trên Linux có systemd với **rootful Docker đã cài packages**:

~~~bash
sudo systemctl status docker
sudo systemctl enable --now docker
docker version
docker compose version
~~~

Nếu dùng **rootless daemon**, phải làm việc với user-level service/socket và quy tắc networking riêng. Không chuyển máy rootless thành rootful chỉ vì lệnh **sudo systemctl status docker** không phản ánh user daemon.

Không nâng cấp Engine/Compose giữa release ứng dụng mà không có kiểm tra tương thích, maintenance window và rollback plan.

### 8. Docker context: deploy nhầm host nguy hiểm hơn sai cú pháp

Một laptop có thể có context local, staging và production. Kiểm tra ngay trước lệnh tác động runtime:

~~~bash
docker context ls
docker context show
docker info --format '{{.Name}}'
~~~

Ví dụ deployment record cần xác nhận bằng dữ liệu thực:

~~~text
Environment: staging
Expected host: staging-vm-01
Expected context: staging-remote
Project name: shop-staging
Compose files: compose.yaml + compose.staging.yaml
Release image digest: sha256:<digest-thực>
~~~

Các tên ở trên chỉ minh họa. **Tên context không phải bằng chứng đang trỏ tới host phù hợp**; kiểm tra endpoint và host identity. Với remote Docker context, một lệnh **docker compose down** có thể tác động daemon ở máy khác, nên phải xác minh cả **host/context/project/file set**.

### 9. SSH access, quyền hệ điều hành và quyền Docker là ba lớp riêng

Một người có thể SSH được vào host nhưng không có quyền Docker daemon. Một người có quyền Docker daemon cũng không mặc nhiên phải được phép pull mọi registry repository hoặc truy cập mọi secret ứng dụng.

| Identity | Nhu cầu | Không nên cấp mặc định |
|---|---|---|
| Developer | Build/test trên máy cá nhân | Quyền daemon production |
| CI build identity | Build, test, scan, push image vào repository đã duyệt | Quyền runtime của production host |
| Deploy identity | SSH/TLS tới host, pull image và thao tác project đã được phê duyệt | Registry push token và app secrets không cần thiết |
| App container | Gọi API, database và cache theo chức năng | Docker socket, deploy SSH key, registry admin token |
| Backup identity | Backup/restore theo retention và policy | Full Docker daemon access nếu không cần |
| Auditor | Kiểm tra release record/config/logs | Quyền sửa hạ tầng không liên quan |

**Project name -p không tạo authorization boundary cho Docker daemon.** Nhiều Compose projects dùng chung rootful daemon vẫn nằm trong phạm vi kiểm soát của những người có Docker API access.

### 10. Quyền docker group và Docker socket rất nhạy cảm

Trên rootful Docker Linux thông thường, Docker CLI giao tiếp với Engine qua một Unix socket, thường là **/var/run/docker.sock**. Một user thuộc nhóm **docker** có thể được cấp quyền gửi yêu cầu tới daemon. Daemon thường có quyền rất mạnh trên host, nên Docker group thường được coi gần tương đương **quyền quản trị host**.

Kiểm tra trên Linux rootful:

~~~bash
id
groups
ls -l /var/run/docker.sock
docker context show
~~~

**Không thực hiện cách sửa permission sau:**

~~~bash
# NGUY HIỂM: KHÔNG CHẠY
sudo chmod 666 /var/run/docker.sock
~~~

Điều này có thể mở daemon cho mọi user local. Lệnh thêm user vào nhóm docker cũng phải được phê duyệt như một quyết định cấp quyền hạ tầng, **không phải mẹo vô hại để hết Permission denied**.

**Không mount Docker socket vào app container**, kể cả hậu tố **:ro**. Read-only filesystem mount **không biến Docker Engine API thành một API chỉ đọc**; nếu process kết nối được endpoint, quyền thực tế phụ thuộc API/daemon authorization.

### 11. So sánh rootful, rootless và remote daemon

**Rootful Engine** chạy daemon với quyền cao trên host. Người được quyền gửi yêu cầu tới daemon thường có thể thao tác containers, images, networks và volumes trên host đó.

**Rootless Engine** chạy daemon trong user context. Nó có thể giảm phạm vi quyền đối với nhiều host resources, nhưng người có quyền điều khiển rootless daemon vẫn thao tác được workloads/volumes mà daemon ấy quản lý. Cần chuẩn bị user systemd, socket, storage và networking/cgroups theo nền tảng.

**Docker Desktop** thường sử dụng Linux VM. Ảnh hưởng lên OS desktop phụ thuộc filesystem sharing và quyền VM, không mặc định giống host Linux native.

**Remote Docker context** có thể dùng SSH/TLS endpoint. Không thấy Docker socket local **không chứng minh CLI không điều khiển một daemon có quyền cao** ở máy khác.

Không dùng **sudo docker compose** theo phản xạ khi gặp lỗi: sudo có thể đổi **HOME, registry credentials, Docker context** hoặc daemon được lựa chọn. Cần giải quyết quyền theo identity đã được ủy quyền và endpoint thực.

### 12. Chuẩn bị SSH và deploy identity

Một host deploy đáng tin cần:

1. Tài khoản deploy riêng, authentication mạnh và host key verification.
2. Quyền OS/daemon được ghi rõ; tách người quản trị hệ thống khỏi job build không tin cậy.
3. Quyền registry **pull** theo repository tối thiểu.
4. Application secrets cấp bằng cơ chế tách biệt, không đưa vào deploy SSH key.
5. Log/audit ai triển khai release nào, vào host nào, thời điểm nào.
6. Quy trình rotate/revoke keys/tokens nếu identity bị compromise.
7. Xác nhận bản build và approval gate trước khi operator được phép thay đổi production.

Không tắt **StrictHostKeyChecking** chỉ để tiện SSH. Nếu CI chạy code của pull request bên ngoài trên **self-hosted runner dùng chung với deploy host**, rủi ro tăng mạnh khi runner có full Docker Engine access.

### 13. Registry cung cấp image, không bảo đảm image chạy đúng

Pipeline triển khai điển hình:

~~~mermaid
flowchart LR
    S["Source code"] --> CI["CI: test/build/scan"]
    CI --> I["Image + tag/digest"]
    I --> R["Registry"]
    R -->|"deploy pull"| D["Docker Engine"]
    D --> C["Compose up -d --no-build"]
    C --> H["Health/smoke + release record"]
~~~

**CI build/test/push** thường tách khỏi **deploy host pull/run**. Host production không cần source checkout, compiler hay registry push token chỉ để chạy ứng dụng. Registry artifact vẫn cần đáp ứng test, code review, scanning, SBOM/signature/provenance khi chính sách yêu cầu.

Một image có thể tồn tại trong registry nhưng **không có CPU architecture của host**, bị lỗi lúc startup hoặc yêu cầu database schema chưa được migration. Vì vậy **docker pull thành công không đồng nghĩa deploy thành công**.

### 14. Tags, digests và khả năng rollback

Các tham chiếu minh họa:

~~~text
registry.example.org/team/api:1.4.2
registry.example.org/team/api:2026-11-30-abc123
registry.example.org/team/api@sha256:<digest-thực>
~~~

Đây là placeholder, **không phải image thật**. Trong thực tế cần ghi registry repository, version, commit, digest được công bố và kết quả test.

| Image reference | Lợi ích | Rủi ro |
|---|---|---|
| **latest** | Dễ gõ | Không xác định release, dễ thay đổi âm thầm |
| **Version tag** | Dễ vận hành | Có thể bị ghi đè nếu registry không khóa tag |
| **Commit SHA tag** | Liên hệ artifact với source | Vẫn cần tag immutability/digest evidence |
| **sha256 digest** | Gắn với image manifest cụ thể | Cần quản lý manifest, multi-platform và retention |

**Rollback đáng tin cần cả image cũ và dữ liệu/schema tương thích**. Việc thay image digest về bản trước không tự rollback migration database đã commit.

### 15. Xác thực registry private an toàn

Image public như **python:3.12-slim**, **redis:7-alpine**, **nginx:stable-alpine** có thể pull theo quyền/rate limits của registry. Để pull private image, deploy host cần credentials có quyền thích hợp.

Ví dụ cú pháp trên shell POSIX, **chỉ dùng khi các biến đã được cấp bằng kênh bảo mật**:

~~~bash
printf '%s' "$REGISTRY_TOKEN" |
  docker login "$REGISTRY_HOST" \
    --username "$REGISTRY_USER" \
    --password-stdin
~~~

- **REGISTRY_HOST** là hostname/endpoint registry thật.
- **REGISTRY_USER** là deploy identity; **REGISTRY_TOKEN** nên chỉ có quyền pull đúng repository.
- **--password-stdin** tránh đặt token vào CLI password argument; nó không tự xóa mọi nguy cơ từ process environment/logs.
- Docker có thể lưu credentials qua credential helper hoặc **~/.docker/config.json**. Khi thiếu helper, auth data có thể chỉ được encode, không phải mã hóa an toàn theo nghĩa secret vault.
- Login dưới **sudo** và login dưới user hiện tại có thể dùng hai credential stores khác nhau.
- Không commit token vào YAML, .env, Dockerfile hoặc shell script trong Git; dùng secret store và rotation/expiration phù hợp.

Nếu gặp **unauthorized**, kiểm tra identity/token/RBAC và repository path. Nếu gặp **x509**, kiểm tra CA chain, registry hostname và TLS trust. **Không mở private repository thành public hoặc tắt TLS verification làm cách chữa lỗi mặc định**.

### 16. Xác minh khả năng pull và platform

Sau khi có image thật và registry credentials:

~~~bash
APP_IMAGE="registry.example.org/team/api:2026-11-30-abc123"

docker pull "$APP_IMAGE"
docker image inspect "$APP_IMAGE" \
  --format '{{.Id}} {{.Os}}/{{.Architecture}}'
docker image inspect "$APP_IMAGE" \
  --format '{{json .RepoDigests}}'
~~~

Image reference trên là **ví dụ**, không thể pull nếu registry/repository không tồn tại. Với image đã build local chưa push, **RepoDigests** có thể không giống image được pull từ registry.

Preflight cần xác minh:

- DNS/TLS/network tới registry.
- Quyền pull của deploy identity và thời hạn token.
- Image tag/digest khớp release đã được phê duyệt.
- Manifest hỗ trợ **linux/amd64**, **linux/arm64** hoặc platform của host.
- Disk có chỗ tải image mới và giữ image rollback.
- Registry retention giữ release cũ đủ lâu.
- Artifact trust/scanning và image source phù hợp policy.

Không mặc định giải quyết lỗi platform bằng **platform: linux/amd64** trên mọi ARM host: emulation có giới hạn và không thay thế build image phù hợp kiến trúc.

### 17. Biến dùng nội suy không phải nơi cất secrets

Một Compose service có thể dùng:

~~~yaml
services:
  api:
    image: "${APP_IMAGE:-single-host-demo-api:dev}"
    environment:
      APP_RELEASE: "${APP_RELEASE:-local}"
~~~

**APP_IMAGE** là release artifact reference; **APP_RELEASE** là metadata không bí mật. Khi biến chưa đặt, lab dùng image local có tag **single-host-demo-api:dev**.

Một file **.env** có thể chứa:

~~~dotenv
APP_IMAGE=registry.example.org/team/api:1.4.2
APP_RELEASE=1.4.2
~~~

Không chứa registry token, DB password hoặc SSH private key ở đây. **.env dùng cho Compose interpolation** khác với **services.api.env_file** cấp biến vào container; cả hai không phải secret vault. Trên deploy host, yêu cầu image release được chỉ định tường minh, tránh vô tình dùng fallback lab:

~~~bash
: "${APP_IMAGE:?Cần APP_IMAGE đã duyệt}"
docker compose -f compose.yaml config --images
~~~

Lệnh thuộc shell POSIX và cần chạy với release metadata thật. Nó chặn deploy thiếu APP_IMAGE nhưng chưa thay policy kiểm tra image thuộc đúng registry và digest.

### 18. Lab: một host với Python API, Redis và Nginx

Lab gồm ba services:

| Service | Image và vai trò | Truy cập | Dữ liệu |
|---|---|---|---|
| **cache** | Redis 7 Alpine, đáp ứng PING | Chỉ network nội bộ, **không publish 6379** | Named volume **cache_data** |
| **api** | Python HTTP app; image build local hoặc lấy từ registry | Chỉ **api:8000** trong Compose network | Không giữ dữ liệu nghiệp vụ trong container |
| **gateway** | Nginx, chuyển HTTP tới API | Host loopback **127.0.0.1:8087** | Mount cấu hình Nginx read-only |

Bài cố ý dùng public images và app Python nhỏ không có authentication để có thể kiểm tra runtime mà không cần private registry thật. **Đừng mở gateway minh họa này ra Internet**; khi triển khai dịch vụ production phải có TLS/auth và chính sách mạng phù hợp.

Cấu trúc:

~~~text
single-host-delivery-lab/
├── compose.yaml
├── compose.build.yaml
├── api/
│   ├── app.py
│   ├── Dockerfile
│   └── .dockerignore
└── nginx/
    └── default.conf
~~~

Mọi lệnh lab bên dưới chạy từ **single-host-delivery-lab**. Dùng project name **singlehost-lab** để giảm nguy cơ ảnh hưởng project khác.

### 19. Tạo Python API gọi Redis thật

Tạo **api/app.py**:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


CACHE_HOST = os.environ.get("CACHE_HOST", "cache")
CACHE_PORT = int(os.environ.get("CACHE_PORT", "6379"))
APP_RELEASE = os.environ.get("APP_RELEASE", "local")


def redis_ping():
    try:
        with socket.create_connection(
            (CACHE_HOST, CACHE_PORT), timeout=2
        ) as conn:
            conn.settimeout(2)
            conn.sendall(b"*1\r\n$4\r\nPING\r\n")
            return conn.recv(64).startswith(b"+PONG\r\n")
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404, "Not Found")
            return

        ready = redis_ping()

        if self.path == "/health":
            payload = {"status": "ok" if ready else "not_ready"}
        else:
            payload = {
                "service": "single-host-api",
                "release": APP_RELEASE,
                "cache_host": CACHE_HOST,
                "redis_ok": ready,
            }

        body = json.dumps(payload).encode("utf-8")
        self.send_response(200 if ready else 503)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print("API listening on 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

**Phân tích:**

- API lắng nghe **0.0.0.0:8000 trong container**; nếu chỉ bind 127.0.0.1, gateway ở container khác có thể không gọi được.
- API truy cập Redis bằng **cache:6379**, DNS service nội bộ do Docker Compose cung cấp.
- **/health** trả HTTP 200 khi nhận PONG và 503 khi Redis lỗi; đây là readiness probe hữu ích nhưng không kiểm thử mọi nghiệp vụ.
- **/** trả metadata release không chứa secrets để operator biết app đang sử dụng cấu hình nào.
- Redis PING dùng một client nhỏ dựa trên Python socket. Sản phẩm thật nên dùng thư viện Redis hỗ trợ authentication/TLS, pooling, retry và reconnect khi phù hợp.

### 20. Dockerfile: ứng dụng chạy non-root

Tạo **api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

RUN groupadd --gid 10001 appuser \
    && useradd --uid 10001 --gid 10001 \
       --create-home --shell /usr/sbin/nologin appuser

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

USER 10001:10001

EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
~~~

**USER 10001:10001** giảm quyền của process bên trong API container. **EXPOSE 8000** mô tả container port, **không publish 8000 ra host**. Việc chạy non-root không có nghĩa image tự an toàn tuyệt đối: vẫn phải quản lý runtime isolation, packages, dependencies, network và secrets.

Tạo **api/.dockerignore**:

~~~text
.git/
.env
.env.*
secrets/
backups/
__pycache__/
*.pyc
.venv/
*.log
~~~

Do build context của API là **./api**, tệp **api/.dockerignore** ngăn các file phù hợp trong context đó tham gia build. Nếu sau này đổi context thành repository root, phải điều chỉnh ignore file ở đúng context root. **Không mặc định .gitignore sẽ bảo vệ build context khỏi secrets**.

### 21. Cấu hình gateway Nginx dùng Docker DNS

Tạo **nginx/default.conf**:

~~~nginx
server {
    listen 80;
    server_name _;

    resolver 127.0.0.11 valid=5s ipv6=off;

    location / {
        set $api_upstream api;
        proxy_pass http://$api_upstream:8000;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 2s;
        proxy_read_timeout 5s;
    }
}
~~~

Nginx nghe **cổng 80 trong gateway container**, proxy tới **api:8000** trên Docker network. DNS Docker trong network do Compose tạo thường dùng **127.0.0.11**. Biến **$api_upstream** buộc Nginx giải tên qua resolver lúc runtime, tránh giữ một địa chỉ backend đã thay đổi sau recreate.

Đây chỉ là HTTP demo loopback, **không có TLS, authentication, rate limiting hay health-aware load balancing production**. Một gateway duy nhất cũng là điểm hỏng riêng.

### 22. Tạo compose.yaml ba service

~~~yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s
    restart: unless-stopped

  api:
    image: "${APP_IMAGE:-single-host-demo-api:dev}"
    environment:
      APP_RELEASE: "${APP_RELEASE:-local}"
      CACHE_HOST: cache
      CACHE_PORT: "6379"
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
      start_period: 5s
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    restart: unless-stopped

  gateway:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8087:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
    depends_on:
      api:
        condition: service_healthy
    restart: unless-stopped

volumes:
  cache_data:
~~~

**Giải thích cấu hình:**

| Thuộc tính | Ý nghĩa |
|---|---|
| **cache.image** | Redis lấy từ registry public |
| **cache_data** | Named volume giúp dữ liệu Redis còn qua recreate |
| **api.image** | Local image cho lab; image registry thật khi APP_IMAGE được cấp |
| **depends_on service_healthy** | Đợi cache ready trước API, API ready trước gateway lúc startup |
| **api.read_only, tmpfs, cap_drop** | Giảm một số quyền ghi và capabilities; app không cần root |
| **gateway.ports** | Chỉ gateway mở cổng trên host loopback |
| **Không publish Redis/API** | Backend chỉ giao tiếp qua Compose network |
| **Không gắn docker.sock** | Workload không được cấp Docker API |
| **restart: unless-stopped** | Docker quản lý một số trường hợp restart process/daemon, không tự restart chỉ vì unhealthy |

**Lưu ý:** Healthcheck đo tại từng container; **restart policy không tự coi healthcheck unhealthy là điều kiện bắt buộc restart**. **Named volume persistence cũng không phải backup**: cần kế hoạch bảo vệ dữ liệu riêng.

### 23. compose.build.yaml chỉ dùng khi build local

Tạo **compose.build.yaml**:

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
~~~

File này **chỉ bổ sung build config** khi được chỉ định tường minh. Quy trình lab có hai pha: **build image** với base + build override, sau đó **run image** chỉ với base.

Trong production, CI thường build/test/scan/push image. Deploy host chỉ **pull image đã duyệt** và chạy base file. Không tự xây image trên production host từ source đang thay đổi tại thời điểm deploy.

### 24. Preflight Compose, context và image reference

Chạy từ thư mục lab:

~~~bash
id
docker context show
docker version
docker compose version

docker compose -p singlehost-lab \
  -f compose.yaml -f compose.build.yaml config --quiet

docker compose -p singlehost-lab \
  -f compose.yaml config --services

docker compose -p singlehost-lab \
  -f compose.yaml config --images
~~~

**Kỳ vọng:** base có ba service **cache**, **api**, **gateway**; image API mặc định là **single-host-demo-api:dev** nếu APP_IMAGE chưa được đặt. **config --quiet** chỉ kiểm tra model, không khẳng định daemon có quyền pull/build hoặc ứng dụng healthy.

Nếu shell hoặc file **.env** từ workspace đã định nghĩa APP_IMAGE, nó có thể thay đổi image được dùng. Hãy **xem config --images** trước khi build/up để tránh dùng nhầm registry image sản xuất trong lab.

### 25. Build local image và kiểm tra metadata

Dùng file build override:

~~~bash
docker compose -p singlehost-lab \
  -f compose.yaml -f compose.build.yaml build api
~~~

Kỳ vọng image local **single-host-demo-api:dev** được tạo. Kiểm tra:

~~~bash
docker image inspect single-host-demo-api:dev \
  --format '{{.Id}} {{.Os}}/{{.Architecture}}'

docker image inspect single-host-demo-api:dev \
  --format '{{.Config.User}}'
~~~

Field **Config.User** dự kiến là **10001:10001**. Đây là image metadata, không thay thế việc kiểm tra runtime mounts, quyền dữ liệu hay chính sách OS.

Nếu build lỗi, phân biệt vấn đề permission của Docker daemon, thiếu storage, registry pull, platform và Dockerfile. Đừng mặc định chạy sudo hoặc sửa socket permission để bỏ qua lỗi.

### 26. Run base image không build lại ở runtime

Sau khi image API local đã có:

~~~bash
docker compose -p singlehost-lab \
  -f compose.yaml up -d --no-build

docker compose -p singlehost-lab \
  -f compose.yaml ps -a

docker compose -p singlehost-lab \
  -f compose.yaml logs --tail=80 cache api gateway
~~~

Image Redis/Nginx public có thể được pull ở lần đầu. Trình tự dự kiến:

1. Compose tạo network và volume **cache_data**.
2. Redis khởi động và healthcheck **redis-cli ping**.
3. Sau khi cache healthy, Compose tạo API.
4. API ping Redis và phản hồi /health HTTP 200.
5. Sau khi API healthy, Compose tạo Nginx gateway.
6. Gateway lắng nghe host loopback **127.0.0.1:8087**.

**Đợi các probe hoàn tất thay vì chỉ xem trạng thái running**. Nếu cache hoặc API không healthy, đọc logs, healthcheck và phụ thuộc thực tế. Trên host lab chưa có internet để pull images public, cần chuẩn bị image cache/registry mirror được phê duyệt trước.

### 27. Smoke test host → gateway → API → Redis

Trên **chính host có Docker daemon chạy stack**:

~~~bash
curl -i http://127.0.0.1:8087/health
curl -i http://127.0.0.1:8087/
~~~

Ví dụ response:

~~~json
{
  "service": "single-host-api",
  "release": "local",
  "cache_host": "cache",
  "redis_ok": true
}
~~~

HTTP status mong đợi là **200** khi API/Redis hoạt động. Smoke test xác nhận đường **gateway → API → Redis PING**, nhưng chưa kiểm tra các chức năng nghiệp vụ có ghi dữ liệu hoặc backup.

Kiểm tra Redis trong container:

~~~bash
docker compose -p singlehost-lab -f compose.yaml \
  exec cache redis-cli ping
~~~

Kỳ vọng **PONG**. Kiểm tra health từ chính API container:

~~~bash
docker compose -p singlehost-lab -f compose.yaml \
  exec api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).status)"
~~~

Kỳ vọng **200**.

**127.0.0.1 trong API container là loopback container**, khác **127.0.0.1 của host**. Tên **cache** trong API là Docker DNS service name, không nhất thiết phân giải từ terminal host.

### 28. Tại sao host loopback không truy cập được trực tiếp từ laptop khác?

Mapping:

~~~yaml
ports:
  - "127.0.0.1:8087:80"
~~~

chỉ mở cổng trên loopback của **Docker host**. Nếu chạy stack trên VM từ xa, **http://127.0.0.1:8087** ở laptop trỏ về laptop, không tự trỏ tới VM.

Nếu chính sách cho phép, dùng SSH local port forwarding để kiểm tra:

~~~bash
ssh -L 8087:127.0.0.1:8087 deployer@your-host.example
~~~

Thay account và hostname, xác minh SSH host key và local port 8087 còn trống. Trong lúc SSH session tồn tại, laptop có thể gọi **http://127.0.0.1:8087/** qua tunnel.

**Đừng đổi gateway thành 0.0.0.0:8087 chỉ để debug** khi service demo chưa có HTTPS/auth. Khi phục vụ public traffic, cần cấu hình TLS ingress, firewall, application auth và bảo mật proxy theo kiến trúc thật.

### 29. Từ lab local sang registry deployment

Luồng chính thức trên host deploy nên là:

~~~text
CI checkout source
  → test/build/scan image
  → push image và ghi nhận digest
  → release approval
  → deploy identity xác minh host/context
  → docker login/pull image được duyệt
  → docker compose up -d --no-build
  → health/smoke, logs và release record
~~~

Ví dụ các lệnh CI minh họa **không chạy được khi chưa có registry thực**:

~~~bash
APP_IMAGE="registry.example.org/team/single-host-api:1.0.0-abc123"

docker build -t "$APP_IMAGE" ./api
docker push "$APP_IMAGE"

docker image inspect "$APP_IMAGE" --format '{{json .RepoDigests}}'
~~~

CI production cần test và scanning trước push, credentials chỉ có quyền push tới đúng repository và quy trình signature/provenance nếu tổ chức yêu cầu.

**Không coi docker push thành công là bằng chứng image chạy được hoặc có thể rollback database.** Artifact cần được test và quản lý retention.

### 30. Lệnh pull/up trên deploy host

Khi image registry thật đã được publish, APP_IMAGE đã được xác nhận và operator đăng nhập đúng registry, mô hình deploy:

~~~bash
: "${APP_IMAGE:?Cần APP_IMAGE đã duyệt}"

docker compose -p shop-staging -f compose.yaml config --quiet
docker compose -p shop-staging -f compose.yaml config --images

docker compose -p shop-staging -f compose.yaml pull

docker compose -p shop-staging -f compose.yaml up -d --no-build

docker compose -p shop-staging -f compose.yaml ps -a
docker compose -p shop-staging -f compose.yaml logs --tail=80 api gateway
~~~

**shop-staging** chỉ là ví dụ project name. Đối với production, chuẩn bị cấu hình môi trường riêng cho TLS, ports, volumes, secrets và backup; **không dùng nguyên gateway HTTP loopback như giải pháp ingress công khai**.

**docker compose pull** cố tải image references mà model chỉ định. Nếu image API có tag local-only **single-host-demo-api:dev**, pull từ registry sẽ không thành công; đó là lý do bước deploy bắt buộc đặt APP_IMAGE thành image registry thật.

**up -d --no-build** áp dụng model và có thể recreate containers khi image/config thay đổi. Lệnh không phải công cụ tự chứng minh phiên bản ứng dụng đã đổi: xác minh image ID, release metadata và health/smoke sau đó.

### 31. Xác minh image container thật đang dùng

Lấy API container ID:

~~~bash
docker compose -p singlehost-lab -f compose.yaml ps -q api
~~~

Thay **CONTAINER_ID** bằng giá trị thực:

~~~bash
docker inspect --format '{{.Image}}' CONTAINER_ID
docker inspect --format '{{.Config.Image}}' CONTAINER_ID
docker inspect --format '{{.State.Status}}' CONTAINER_ID
docker inspect --format '{{.State.Health.Status}}' CONTAINER_ID
~~~

- **.Config.Image** là image reference đã chỉ định lúc tạo container.
- **.Image** là image ID cụ thể của container.
- **RepoDigests** của registry image và release record giúp truy vết artifact khi tag mutable.
- **Health.Status** cho biết probe có pass, chưa bảo đảm mọi chức năng nghiệp vụ đều đúng.

Không dùng tag string duy nhất làm bằng chứng bytes đang chạy nếu registry cho phép tag bị ghi đè. Khi cần audit chặt, ghi digest, source commit, image label và timestamp triển khai.

### 32. Khởi động lại sau reboot và giới hạn restart policy

Một single-host deployment cần biết chuyện gì xảy ra nếu host/daemon restart.

Trên Linux host dùng systemd và rootful Docker, có thể khảo sát:

~~~bash
sudo systemctl is-enabled docker
sudo systemctl is-active docker
~~~

Docker service phải được quản lý đúng chính sách host. Trong lab, **restart: unless-stopped** cho phép Engine khởi động lại container trong một số tình huống tiến trình/daemon, nhưng **container đã được stop thủ công có thể không tự khởi động** theo cách operator kỳ vọng.

**Healthcheck khác restart policy:** Container API có thể running nhưng unhealthy nếu Redis PING lỗi. Healthcheck thất bại **không tự khiến Docker khởi động lại container** nếu PID 1 vẫn chạy. Cần logging, alerts, timeout/retry và chiến lược xử lý dependency ngoài trạng thái ban đầu của Compose.

Trong môi trường rootless, daemon và autostart có thể phụ thuộc user-level systemd/linger; phải kiểm tra service và chính sách đăng nhập của account chạy daemon. **Không tự reboot production host để test restart policy** nếu chưa có kế hoạch bảo trì và backup.

### 33. Registry outage có làm ứng dụng đang chạy dừng không?

**Không nhất thiết.** Container đã khởi động từ image trong Docker image store có thể tiếp tục chạy khi registry mất kết nối, miễn host và dependencies vẫn hoạt động.

| Tình huống | Ảnh hưởng thường gặp |
|---|---|
| Registry lỗi, containers đã chạy | Có thể tiếp tục phục vụ |
| Pull bản release mới | Thất bại nếu không truy cập được artifact |
| Recreate bằng image còn trong local cache | Có thể chạy được theo chính sách pull/config |
| Recreate bằng image chưa có trên host | Không thực hiện được nếu không pull |
| Rollback sang digest cũ | Cần image cũ còn ở local store hoặc registry |
| Host mất disk/data-root | Local images có thể mất; cần recovery bên ngoài |

Không đặt **pull_policy: always** trên mọi stack mà không hiểu registry availability, release immutability và thời điểm deploy. Một deployment đáng tin cần xác định **image nào có sẵn trước khi chuyển traffic**, có retention và phương án rollback.

### 34. Single host không tự có high availability

Cả gateway, API, cache và Docker volumes trong lab đều nằm trên một Docker environment. Nếu host bị mất nguồn, disk corruption, sự cố OS hoặc mạng của VM, **mọi replica/container trên host đó có thể cùng hỏng**.

**restart: unless-stopped** không giúp khi host hỏng hoàn toàn. **docker compose up --scale api=3** có thể tăng số container nhưng chưa tạo failover qua nhiều host. Một gateway Nginx duy nhất cũng có thể trở thành single point of failure.

Đối với hệ thống cần RTO/RPO hoặc availability cao:

- Cần backup/restore đã diễn tập và địa điểm lưu backup độc lập host.
- Có thể cần database replication, failover hoặc một nền tảng orchestration đa host phù hợp.
- Cần ingress và DNS failover, TLS, health checking, connection draining.
- Cần xác định nguồn dữ liệu chuẩn, quyền truy cập và consistency của shared state.
- Phải đo thời gian khôi phục thực tế, không chỉ suy luận từ việc đã có Docker images.

**Compose trên một host vẫn phù hợp** cho nhiều hệ thống nhỏ hoặc môi trường dev/test nếu yêu cầu rủi ro được chấp nhận và có vận hành/backup đúng mức.

### 35. Cấu hình cổng khi chuyển từ lab sang phục vụ người dùng

Lab publish:

~~~yaml
ports:
  - "127.0.0.1:8087:80"
~~~

Điều này giới hạn listener ở IPv4 loopback của **Docker host**, không mở cổng 8087 ra tất cả network interfaces.

Khi hệ thống thật cần phục vụ Internet:

1. Cấu hình hostname/domain và DNS.
2. Dùng một ingress/reverse proxy có TLS HTTPS và certificate rotation.
3. Mở đúng cổng cần thiết (thường 443) ở firewall và security group.
4. Không publish Redis/PostgreSQL hoặc API nội bộ trực tiếp ra Internet.
5. Áp dụng authentication, authorization và chính sách trusted proxy headers.
6. Cấu hình request limits, timeouts, access logs, monitoring và alerts.
7. Xem xét TLS termination, WAF/rate limiting theo threat model.
8. Kiểm thử smoke từ điểm truy cập thực của người dùng sau deploy.

**Không đổi loopback thành 0.0.0.0 chỉ vì muốn test nhanh từ laptop** nếu endpoint demo thiếu TLS/auth. Để debug host xa, ưu tiên đường truy cập được phê duyệt như SSH tunnel/VPN.

### 36. Project name, file set và đường dẫn release

Một host có thể chạy nhiều Compose projects, ví dụ staging/prod. Nên có thư mục và release metadata ổn định:

~~~text
/opt/apps/shop-staging/
  compose.yaml
  release.env

/opt/apps/shop-prod/
  compose.yaml
  release.env
~~~

**release.env chỉ nên chứa version/image reference và metadata không bí mật**. App secrets thuộc secret manager/file bảo mật riêng. Project name và file set phải được ghi trong runbook và được dùng nhất quán:

~~~bash
docker compose -p shop-staging -f compose.yaml config --quiet
docker compose -p shop-staging -f compose.yaml config --services
~~~

Hai projects khác tên vẫn **có thể xung đột host port** hoặc cùng dùng external volume/bind mount có tên cố định. Tránh hardcode **container_name** và external resources không cần thiết; không coi **-p** là network security isolation hoặc authorization boundary.

### 37. Permission cho file cấu hình, credentials và volumes

| Tài sản | Ai cần quyền? | Chú ý |
|---|---|---|
| Compose YAML và release metadata | Deploy operator/CI được duyệt | Không đưa registry token/DB password vào |
| Nginx config | Gateway cần đọc | Bind mount read-only nếu không cần ghi |
| Registry credentials | Docker deploy identity | Credential helper/config file cần bảo vệ |
| Application secrets | Chỉ service được cấp | Cần rotation và hạn chế in log |
| Named volume database/cache | Runtime process theo UID/GID cần thiết | Không chmod 777 hoặc xóa để sửa lỗi |
| Backup repository | Backup/restore identity, quyền tách biệt | Encryption, retention và restore drill |
| Docker socket/daemon | Operator thật sự được ủy quyền | Không mount vào ứng dụng |
| SSH key | Deploy identity/CI phù hợp | Không COPY vào image hoặc app container |

**Read-only bind mount** có thể hạn chế ghi qua mount, nhưng **không bảo vệ tính bí mật nếu process vẫn đọc được file**. User non-root giảm quyền trong container, không đồng nghĩa có quyền Docker Engine được giới hạn ở host.

Khi volume mount không ghi được do UID/GID, kiểm tra ownership và container user, xử lý đúng target. **Không dùng chmod -R 777 trên dữ liệu có giá trị** chỉ để vượt Permission denied.

### 38. Registry token khác application secret

**Registry credential** phục vụ Docker CLI/daemon lúc pull image. **Application secret** phục vụ tiến trình trong container lúc kết nối database, cloud API hoặc dịch vụ khác. Hai loại này có vòng đời, scope và nơi lưu khác nhau.

Ví dụ mẫu Compose secrets:

~~~yaml
secrets:
  app_password:
    file: ./secrets/app_password.txt

services:
  app:
    image: example/app:reviewed
    secrets:
      - app_password
~~~

**Đây là cấu hình minh họa**, không phải một image có thể pull để chạy bài lab. File-backed secret trong local Compose vẫn có file nguồn trên host; Compose không tự mã hóa file đó. Chỉ service cần secret mới được cấp, và image/process bị compromise vẫn có thể đọc secret khi đã được cấp quyền.

**Không mount ~/.docker/config.json, deploy SSH key hoặc Docker socket vào API** chỉ vì host cần pull image. Ứng dụng không cần quyền quản trị hạ tầng để trả HTTP request.

### 39. Backup và dữ liệu bền vững trước khi thay đổi

Trong lab, Redis dùng:

~~~yaml
volumes:
  cache_data:
~~~

Khi **docker compose down** hoặc recreate container mà không xóa volume, dữ liệu Redis có thể tiếp tục tồn tại. Nhưng **volume persistence không phải backup**; lỗi update, xóa dữ liệu qua API, corruption, mất disk/host hoặc xóa volume nhầm vẫn gây mất dữ liệu.

Trước migration/database upgrade:

1. Ghi lại schema/app version và trạng thái dữ liệu cần bảo vệ.
2. Tạo **recovery point trước thay đổi** bằng công cụ DB phù hợp.
3. Lưu backup ở storage khác failure domain của host khi dữ liệu quan trọng.
4. Kiểm tra checksum, quyền truy cập, encryption và retention.
5. **Restore thử** vào môi trường/volume tách biệt, đối chiếu schema/dữ liệu.
6. Xác định RPO/RTO, thời gian ngừng ghi và ảnh hưởng của transactions sau backup.
7. Chỉ sau đó chạy migration có phê duyệt và theo dõi kết quả.

**Không dùng docker compose down -v** để chữa API unhealthy, lỗi cổng hoặc lỗi permission. Lệnh đó có thể xóa named volumes của project. Việc rollback image cũng **không tự rollback schema/data** nếu migration đã commit.

### 40. Runbook go/no-go theo từng chặng

~~~text
A. Verify target
   - Host identity, Docker context, operator, Compose project

B. Verify capacity
   - OS/arch, CPU/RAM/disk, cổng, DNS, time, firewall

C. Verify runtime
   - Docker daemon, Compose v2, storage/network drivers, quyền

D. Verify artifact
   - Registry source, image tag/digest, credentials, platform, trust

E. Verify configuration
   - File set, env interpolation, secrets, network, ports, volumes

F. Protect data
   - Backup ID, restore drill, schema compatibility, rollback target

G. Deploy
   - docker compose pull; docker compose up -d --no-build

H. Validate
   - ps/health/logs, API smoke, image identity, monitoring

I. Observe and record
   - Time UTC, operator, image digest, result, rollback window
~~~

**No-go** nếu host không đủ disk, Docker context chưa xác nhận, image không đúng platform, registry credential không được cấp, schema migration thiếu recovery point hoặc bảo mật public endpoint chưa sẵn sàng.

Không cần nhất thiết tự động hóa mọi quyết định thành một shell script. Những thay đổi dữ liệu/production có thể cần approval và coordination giữa application, SRE, security và database owners.

### 41. Khi đổi image hoặc cập nhật config

Một lần cập nhật API đáng tin cần:

1. Chọn image digest đã được duyệt, biết app version/commit.
2. Đảm bảo registry còn image cũ phục vụ rollback.
3. Đánh giá migration/backup/schema compatibility.
4. Kiểm tra APP_IMAGE trong shell/file release metadata và **config --images**.
5. Pull image, up -d --no-build bằng đúng project/context.
6. Xác minh container mới có image ID/release metadata dự kiến.
7. Kiểm tra health/smoke và theo dõi errors/latency một khoảng đủ hữu ích.
8. Ghi release record, rollback decision và sự cố nếu có.

**docker compose restart** chỉ restart containers hiện có; nó **không phải cách chắc chắn áp dụng thay đổi image/environment/port/mount trong Compose model**. Khi image hoặc config thay đổi, thường cần **docker compose up -d** để Compose recreate đúng service.

**Rollback app image không tự rollback DB.** Nếu schema mới không còn tương thích image cũ, một lần revert image có thể làm lỗi nặng hơn. Với migration nên dùng chiến lược expand/contract hoặc recovery data đã kiểm chứng.

### 42. Troubleshooting theo đúng lớp

| Triệu chứng | Khả năng | Bước xác minh/xử lý |
|---|---|---|
| docker --version chạy nhưng docker info lỗi | Daemon không chạy, context/socket/endpoint sai | systemd/user service, context, permissions |
| **permission denied** tới Docker socket | Identity chưa có quyền Docker | Xác minh policy; không chmod 666 |
| **docker compose: command not found** | Compose v2 plugin thiếu/sai install | Cài plugin đúng distro và version |
| Docker host không đúng | Context hoặc DOCKER_HOST sai | Xem context show/ls và daemon host identity |
| **no space left on device** | Data-root hoặc filesystem đầy | df -h/df -i/docker system df, cleanup có kiểm soát |
| **unauthorized/denied** khi pull | Credentials/RBAC/registry repository sai | Kiểm tra deploy identity, token scope, path |
| **manifest unknown** | Tag/digest không tồn tại hoặc bị xóa | Release record, registry retention |
| **no matching manifest for platform** | Image sai kiến trúc host | OS/arch và multi-platform manifest |
| TLS **x509** lỗi | CA/hostname/proxy TLS không phù hợp | Kiểm tra trust chain; không bỏ TLS |
| Registry timeout | DNS/firewall/network/proxy | Kiểm tra từng lớp kết nối |
| Compose config invalid | File set/version/schema lỗi | config --quiet và plugin version |
| APP_IMAGE trỏ nhầm image local | Biến môi trường/.env nội suy sai | config --images và release env |
| Port 8087 bị chiếm | Service host/project khác giữ binding | ss -lnt, ps -a, đổi mapping có chủ đích |
| Redis healthy nhưng API unhealthy | App/network/Redis DNS/timeout | logs api/cache, healthcheck, exec |
| Gateway trả 502/504 | API chưa ready, resolver hoặc proxy timeout | logs gateway/api, nginx config, DNS |
| Down/up mà dữ liệu vẫn còn | Named volume được giữ | Hành vi đúng, không phải deploy thất bại |
| Down -v làm mất dữ liệu | Xóa volume trong project | Cần backup/restore; không dùng để dọn thường xuyên |
| User non-root ghi volume lỗi | UID/GID/mount ownership không khớp | Kiểm tra quyền đúng volume, không chmod rộng |
| Health unhealthy nhưng container running | Health không tự trigger restart | Chẩn đoán dependency/process và monitoring |
| Revert image nhưng app vẫn lỗi | Schema/data không tương thích | Recovery point và app/data migration strategy |

**Quy trình chẩn đoán:** Chọn đúng context → xem quyền/daemon → xem config/images → xem pull output → xem ps/health/logs → kiểm tra kết nối network → xác minh dữ liệu và release ID. Tránh nhảy thẳng sang sudo, prune hoặc down -v.

### 43. Khi deployment thất bại giữa chừng

Compose có thể đã tạo một số containers trước khi một service lỗi. Chẳng hạn, cache khởi động thành công nhưng API image private bị từ chối pull. **Không suy rằng mọi thứ đã rollback**; kiểm tra **docker compose ps -a** và các images/volumes đã tồn tại.

Nên làm:

1. Giữ lại thông điệp lỗi, thời điểm UTC, image reference và Docker context.
2. Xác định container nào đã tạo, service nào chưa sẵn sàng.
3. Kiểm tra dữ liệu/backup trước khi recreate hoặc xóa tài nguyên.
4. Nếu registry auth lỗi, sửa credentials/permissions thay vì mở registry public.
5. Nếu image/config không tương thích, chọn image cũ đã được duyệt và schema compatible.
6. Chạy lại **pull/up** sau khi vấn đề được xử lý, rồi health/smoke.
7. Ghi nhận sự cố để không lặp lại trong release sau.

**Không sửa lỗi bằng cách xóa source_data/volume database** nếu không biết chính xác hậu quả. Các lỗi Docker host hoặc registry không phải lý do để phá bỏ dữ liệu nghiệp vụ.

### 44. Logs, metrics và quan sát

Dùng đúng project lab:

~~~bash
docker compose -p singlehost-lab -f compose.yaml ps -a
docker compose -p singlehost-lab -f compose.yaml logs --tail=100
docker compose -p singlehost-lab -f compose.yaml logs --tail=100 api
docker compose -p singlehost-lab -f compose.yaml top
docker stats --no-stream
~~~

Để kiểm tra health chi tiết, lấy ID:

~~~bash
docker compose -p singlehost-lab -f compose.yaml ps -q api
~~~

Sau đó dùng ID thực thay **CONTAINER_ID**:

~~~bash
docker inspect --format '{{.State.Status}}' CONTAINER_ID
docker inspect --format '{{.State.Health.Status}}' CONTAINER_ID
docker inspect --format '{{json .State.Health.Log}}' CONTAINER_ID
~~~

**Không chia sẻ nguyên logs, inspect outputs hoặc config của production lên kênh công khai** nếu chứa credential, network details hay dữ liệu nhạy cảm. Nên có log rotation, monitoring disk/CPU/RAM, health/latency/error alerts, restart counts, backup success và event trail.

### 45. Bài tập vận dụng

**Bài 1 — Docker CLI và daemon.** Docker CLI có sẵn nhưng docker info không lấy được Server. Hãy nêu ít nhất bốn nguyên nhân, cùng trình tự kiểm tra không cần nâng quyền tùy tiện.

**Bài 2 — Sai host.** Operator có context local, staging và production. Vì sao chạy compose down khi chưa kiểm tra context có thể nguy hiểm? Ghi ba thông tin bắt buộc phải xác nhận.

**Bài 3 — Capacity.** Host còn 400 MiB disk, image mới 800 MiB và Redis volume tăng nhanh. Bạn có cho deploy không? Cần xác minh data-root, logs, image rollback và backup như thế nào?

**Bài 4 — Platform.** Host ARM64, image chỉ có linux/amd64. Hãy giải thích cách kiểm tra manifest và đề xuất CI publish đúng platform thay vì bật emulation bừa bãi.

**Bài 5 — Docker group.** Vì sao cấp docker group trên rootful host không phải quyền “chỉ chạy ứng dụng”? Tại sao chmod 666 docker.sock là cách sửa lỗi sai?

**Bài 6 — Private registry.** Build identity có quyền push và deploy identity chỉ cần pull. Hãy thiết kế token scopes và các nơi không được lưu token.

**Bài 7 — Tag vs digest.** Phân biệt latest, semantic version, commit SHA tag và SHA-256 digest. Vì sao tag có thể thay đổi bytes và ảnh hưởng rollback?

**Bài 8 — Local lab.** Vì sao cần file compose.build.yaml cho bước build, nhưng khi chạy container ta chỉ dùng compose.yaml và --no-build?

**Bài 9 — Healthcheck.** Redis đang running nhưng redis-cli ping fail. API có depends_on service_healthy. Khi nào Compose tạo API? Vì sao healthcheck không phải restart controller liên tục?

**Bài 10 — Network.** Gateway gọi api:8000, API gọi cache:6379 và host gọi 127.0.0.1:8087. Phân tích ba ngữ cảnh DNS/loopback khác nhau.

**Bài 11 — SSH tunnel.** Docker chạy trên remote VM và gateway chỉ bind 127.0.0.1. Vì sao laptop không truy cập trực tiếp bằng localhost? Hãy giải thích tunnel có kiểm soát.

**Bài 12 — Volume.** Redis named volume giữ dữ liệu sau recreate. Vì sao nó không bảo đảm backup và RPO/RTO? Nêu quy trình restore test.

**Bài 13 — Secrets.** Docker host cần registry credential để pull nhưng API không cần registry. Vì sao không mount docker.sock hoặc ~/.docker/config.json vào API container?

**Bài 14 — Restart/recreate.** Operator đổi APP_IMAGE/APP_RELEASE nhưng chỉ chạy docker compose restart. Vì sao app vẫn có thể chạy phiên bản cũ?

**Bài 15 — Registry outage.** Registry offline nhưng app đang chạy. Điều gì vẫn hoạt động, điều gì có thể không, và vì sao retention/image cache quan trọng?

**Bài 16 — CI security.** Một self-hosted runner chạy pull requests không tin cậy được cấp Docker daemon production. Hãy mô tả blast radius và cách tách runner/deploy identity.

**Bài 17 — Project isolation.** Staging/prod khác -p nhưng cùng publish host port 8087. Xung đột có xảy ra không? Vì sao?

**Bài 18 — Rollback.** Image v1 còn trong registry nhưng DB đã migration v2. Vì sao pull lại v1 không đủ để phục hồi service?

**Bài 19 — Go/no-go.** Daemon healthy, nhưng disk gần đầy, backup chưa restore thử và image tag không rõ digest. Hãy viết quyết định go/no-go và hành động cần làm.

**Bài 20 — Quyền ghi volume.** App chạy UID 10001, volume thuộc UID 0 và ghi dữ liệu lỗi. Hãy đề xuất cách sửa quyền theo đúng phạm vi mà không mở chmod 777 toàn hệ thống.

### 46. Checklist trước khi deploy

- [ ] Tôi xác minh đúng host/VM, Docker context và deploy identity.
- [ ] Tôi biết OS/arch và image có đúng platform của host.
- [ ] Tôi kiểm tra disk/data-root, inode, CPU/RAM, clock và port conflicts.
- [ ] Tôi kiểm tra DNS, registry TLS và firewall inbound/outbound.
- [ ] Tôi phân biệt Docker CLI, Engine/daemon và Compose v2 plugin.
- [ ] Tôi không nhầm CLI version với bằng chứng daemon đang chạy.
- [ ] Tôi đã kiểm tra context show/ls trước thao tác production.
- [ ] Tôi hiểu Docker group và socket là quyền hạ tầng rộng.
- [ ] Tôi không chmod 666 docker.sock và không mount socket vào ứng dụng.
- [ ] Tôi biết rootful/rootless/remote daemon có quyền và đường socket khác nhau.
- [ ] Tôi phân quyền SSH, Docker, registry pull, registry push và app secrets riêng.
- [ ] Tôi không chạy code PR không tin cậy với quyền Docker production.
- [ ] Tôi xác minh image tag/digest, manifest platform và artifact retention.
- [ ] Tôi không dùng latest làm bằng chứng release duy nhất.
- [ ] Tôi giữ registry token trong credential store/secret manager, không lưu vào YAML.
- [ ] Tôi chọn đúng Compose file set và project name, kiểm tra config --quiet.
- [ ] Tôi tách build/test/push CI khỏi pull/up deploy host.
- [ ] Tôi không publish database/cache ports ra public host khi không cần.
- [ ] Tôi có ingress/TLS/auth/firewall phù hợp trước khi mở truy cập Internet.
- [ ] Tôi kiểm tra healthcheck, depends_on và smoke endpoint.
- [ ] Tôi biết container running không đồng nghĩa ứng dụng ready.
- [ ] Tôi biết named volume persistence không thay backup/restore.
- [ ] Tôi có recovery point, dữ liệu/schema compatible và rollback plan.
- [ ] Tôi không dùng down -v hoặc prune để sửa lỗi thiếu disk/quyền tùy tiện.
- [ ] Tôi phân biệt restart container với recreate khi image/config đổi.
- [ ] Tôi có logs/metrics, release record và on-call/escalation.
- [ ] Tôi hiểu một host Compose không tự mang lại HA đa host.

### 47. Kết thúc lab không phá hủy dữ liệu

Dừng và dọn **đúng project lab**:

~~~bash
docker compose -p singlehost-lab -f compose.yaml down
~~~

Lệnh **down** mặc định xóa container/network của project, **giữ named volume cache_data**. Nếu chạy lại, Redis có thể dùng dữ liệu cũ. Không thêm **--volumes/-v** chỉ để dọn container; việc xóa volume cần xác nhận loại dữ liệu và backup.

Nếu muốn dọn image local **single-host-demo-api:dev** sau lab, trước tiên kiểm tra container nào còn dùng và có cần image cho rollback/rebuild không. **Không dùng prune toàn cục** như một lệnh cleanup mặc định.

### 48. Tổng kết

Một host có thể sẵn sàng chạy Docker Compose khi **OS/CPU/RAM/disk/network hợp lệ**, Docker daemon/Compose plugin hoạt động, **context trỏ đúng host**, operator có **quyền Docker đã được phê duyệt**, registry cung cấp **đúng image và digest**, config được kiểm tra, và dữ liệu/secrets/backup đã được chuẩn bị.

Lab đã minh họa một đường deploy có thể tái tạo: **build Python API image riêng → chạy base Compose với Nginx + Redis + API → kiểm tra health/smoke → quan sát image ID và logs → dọn đúng project không xóa volume**. Với production, build/test/push thường thuộc CI còn deploy host chỉ pull/run image đã duyệt; phải bổ sung TLS, monitoring, access control, backup và kế hoạch khôi phục phù hợp.

**Kết quả mong đợi:** Bạn biết chuẩn bị host, runtime, registry và quyền thực thi như những điều kiện **bắt buộc kiểm tra trước docker compose up -d**, thay vì coi một YAML hợp lệ hoặc một container đang chạy là bằng chứng triển khai an toàn, đúng phiên bản và có khả năng phục hồi.
