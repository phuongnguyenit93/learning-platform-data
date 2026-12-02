# Chuẩn bị máy đích, registry, cấu hình, dữ liệu và quyền truy cập

Một nhóm đã đóng gói ứng dụng Spring Boot thành Docker image và chạy thành công bằng `docker compose up` trên laptop. Họ chuẩn bị triển khai lên máy Linux phục vụ khách hàng. Nhưng ở máy đích, cổng 443 đã có reverse proxy khác sử dụng; tài khoản triển khai không được pull private image; thư mục bind mount chỉ tồn tại trên laptop; database nằm trong named volume của host cũ; file cấu hình chứa mật khẩu được lưu cùng repository; và không ai biết khôi phục dữ liệu nếu migration lỗi.

Image **đã build và chạy được** không có nghĩa môi trường đích **đã sẵn sàng tiếp nhận nó**. Lỗi triển khai nguy hiểm thường nằm ở ranh giới giữa Docker Engine, registry, cấu hình runtime, tài nguyên host, quyền truy cập và dữ liệu bền vững. Chuẩn bị đầy đủ những thành phần này là điều kiện cho một lần triển khai **đúng đối tượng, kiểm chứng được và có đường phục hồi**.

Bài thuộc chương **Triển khai và phục hồi** trong module Docker, nối với kiến thức Docker Engine, image/container, network, volume, Dockerfile, BuildKit, Compose, giới hạn tài nguyên, bảo mật chuỗi cung ứng và troubleshooting. Trọng tâm là **giai đoạn chuẩn bị trước khi triển khai**: xác định máy đích, kiểm khả năng truy cập registry, cung cấp config/secrets, bảo vệ dữ liệu và xác định quyền của người, pipeline và process container.

**Sau bài học**, người học có thể xây bảng preflight host/registry/config/data/IAM; phân biệt client host và daemon host; kiểm digest và platform; chuẩn bị secret/volume với quyền phù hợp; xác định backup, restore, RPO/RTO; triển khai có stop conditions; và chuẩn bị rollback/DR trước khi ứng dụng thực sự thay đổi.

> **Quy tắc:** Đừng bắt đầu bằng `docker compose up -d`. Bắt đầu bằng chứng cứ cho biết **artifact nào sẽ chạy, trên Docker Engine nào, với cấu hình/dữ liệu nào, do identity nào kiểm soát**, cùng điều kiện dừng và phục hồi.

## 1. Năm hợp đồng đầu vào của một deployment

Một lần triển khai thực tế cần tối thiểu năm hợp đồng tương thích:

1. **Máy đích:** hostname, Docker context, OS/architecture, Engine/Compose, disk, CPU/RAM và network.
2. **Registry/image:** registry/namespace, publisher, tag/digest, platform, registry authentication và khả năng pull.
3. **Runtime configuration:** Compose model, environment, configs, secrets, DNS, TLS, host/container ports và resource limits.
4. **Dữ liệu:** volume, bind mount, ownership, database schema, backup/restore và migration.
5. **Quyền:** ai có thể build/push/pull/deploy/restore, quyền Docker API/socket và UID/capabilities của app.

~~~mermaid
flowchart TB
    R["Release request + risk profile"] --> HOST["Máy đích / Engine / capacity"]
    R --> IMG["Registry / image digest / platform"]
    R --> CFG["Config / secrets / network / TLS"]
    R --> DATA["Volumes / backup / migration"]
    R --> IAM["IAM / Docker API / runtime permissions"]
    HOST --> G{"Đủ bằng chứng preflight?"}
    IMG --> G
    CFG --> G
    DATA --> G
    IAM --> G
    G -->|"Không"| HOLD["HOLD: không triển khai"]
    G -->|"Có"| PLAN["Deployment plan + rollback + approval"]
    PLAN --> DEPLOY["Triển khai có kiểm soát"]
    DEPLOY --> TEST["Kiểm health, dữ liệu, nghiệp vụ"]
    TEST -->|"Fail"| REC["Khôi phục theo runbook"]
~~~

`docker info` không thể biết database đã được backup; `docker compose config` không tự verify image signature; `docker image inspect` không chứng minh file chứa secret được bảo vệ. Cần **bằng chứng từ nhiều công cụ và người chịu trách nhiệm**.

### 1.1. Mức rủi ro theo môi trường

| Môi trường | Rủi ro | Yêu cầu chuẩn bị nổi bật |
|---|---|---|
| Laptop dev | Cổng/config phụ thuộc máy, dữ liệu thử | Host loopback và không dùng prod secrets |
| CI/CD runner | Lộ credential, build context, token | Credential scope, ephemeral secrets, provenance |
| Staging | Drift cấu hình, dữ liệu gần production | Test đúng digest và migration rehearsal |
| Production | SLA, PII, giao dịch, HA | Approval, backup restore test, giới hạn quyền |
| Docker Engine quản trị database/CI | Quản lý hạ tầng nhạy cảm | Isolation, audit, disk/backup và recovery |
| DR site | Không khớp state/config/keys | Registry artifact, backup và DNS cutover |

Môi trường gọi là `staging` vẫn có thể nhạy cảm nếu chứa dữ liệu hoặc credential production.

### 1.2. Hồ sơ triển khai mẫu

~~~yaml
release_id: REL-2026-EXAMPLE
service: payment-api
environment: production
business_owner: payments-team
target:
  docker_context: prod-app-01
  expected_engine_name: prod-app-01
  platform: linux/amd64
artifact:
  image: registry.example.com/payments/api
  digest: sha256:REPLACE_WITH_VERIFIED_DIGEST
config_revision: change-12345
secrets_source: approved-secret-manager
data:
  database_schema_version: 18
  backup_reference: VERIFIED_BACKUP_ID
approval:
  decision: HOLD
  change_id: CHG-2026-EXAMPLE
rollback:
  previous_digest: sha256:REPLACE_WITH_VERIFIED_PREVIOUS_DIGEST
  owner: oncall-team
~~~

Đây là **mẫu hồ sơ chứ không phải bằng chứng thật**. Để `decision: HOLD` tới khi mọi yêu cầu cần thiết đạt; không đặt token/password trực tiếp vào record. Digest ở trên là placeholder không thể pull.

## 2. Hiểu đúng client host, daemon host, registry và nơi giữ dữ liệu

~~~mermaid
flowchart LR
    LAP["Laptop / CD runner<br/>Docker CLI + Compose files"] -->|"SSH / mTLS"| D["Máy đích<br/>Docker Engine"]
    REG["Private registry"] -->|"Pull image manifest/layers"| D
    D --> CT["Containers / images / networks"]
    D --> VOL["Host disks / Docker volumes / bind mounts"]
    CT --> DB["Database / external services"]
    SEC["Secret manager / PKI"] -.->|"Cấp secrets theo IAM"| CT
    USER["Người dùng"] --> ING["Ingress / TLS / firewall"]
    ING --> CT
~~~

- Compose YAML và `.env` thường được đọc và nội suy **bởi Compose CLI trên máy chạy lệnh**.
- Engine API và container hoạt động **ở daemon host đích**, kể cả khi Docker context trỏ qua SSH.
- **Runtime bind mount** tham chiếu filesystem do **daemon host** nhìn thấy. Nó không đồng bộ một path trên laptop tới server.
- Named volumes thuộc Engine/volume driver cụ thể. Cùng tên ở hai host có thể là hai tập dữ liệu khác nhau.
- Image ở local Engine không tự có trên remote Engine dù tag giống nhau.
- Published ports thuộc host cung cấp network path của Engine, không phải mặc nhiên laptop.
- Build context có thể được gửi từ client tới BuildKit builder; khác với bind mount runtime.

### 2.1. Xác minh Engine trước một lệnh có hiệu ứng

~~~bash
docker context ls
docker context show
docker version
docker info --format 'engine={{.Name}} os={{.OperatingSystem}} arch={{.Architecture}}'
~~~

Với production nên chỉ rõ endpoint trong từng câu lệnh:

~~~bash
# MẪU — thay context bằng tên thật trong inventory đã được cấp quyền.
docker --context prod-app-01 info \
  --format 'engine={{.Name}} os={{.OperatingSystem}} arch={{.Architecture}}'
~~~

**Không tin tên context là đủ**. Kiểm hostname/name và inventory chính thức. Lệnh `compose down --volumes` trên context nhầm có thể phá dữ liệu đúng như lệnh trên host đích; không có lớp “bảo vệ vì chạy từ laptop”.

## 3. Preflight máy đích: OS, Docker Engine và năng lực vận hành

### 3.1. Danh sách kiểm host

| Nhóm | Nội dung kiểm | Vì sao quan trọng |
|---|---|---|
| OS/kernel | Linux distro, kernel, supported cgroups | Engine/feature/security behavior khác |
| Docker Engine | Version, daemon status, API compatibility | Support Compose, network, storage |
| Docker CLI/Compose | `docker version`, `docker compose version` | Parser/flags có thể khác |
| Architecture | `linux/amd64`, `linux/arm64` | Image cần manifest platform phù hợp |
| Rootless/rootful | Socket, user namespace, cgroup/net limitations | Permissions khác |
| Disk/inodes | Trống/khả năng tăng dung lượng/quotas | Pull layer, log, DB và rollback image |
| CPU/RAM | Baseline/peak/spare capacity | OOM, throttling, downtime |
| Đồng hồ/CA | NTP, trusted root CA, cert validity | TLS registry, auth và secrets |
| Host access | SSH/mTLS, bastion, Docker socket permission | Identity và quyền |
| Fault domain | Host, AZ, hypervisor, storage | Đánh giá HA và disaster recovery |

Các lệnh Docker quan sát:

~~~bash
docker version
docker compose version
docker info
docker system df
~~~

Chúng **không tự chứng minh** còn đủ tài nguyên vật lý hay quota disk của filesystem. `docker info` có thể hiển thị metadata nhạy cảm; hạn chế chia sẻ log đầy đủ.

Trên máy Linux được phép truy cập:

~~~bash
uname -a
df -h
df -i
free -h
~~~

Chạy các lệnh trên **đúng host**. Với Docker Desktop, Engine nằm trong Linux VM/WSL và có thêm giới hạn CPU/RAM/disk của VM. Đặt `mem_limit` cho container không tăng RAM vật lý.

### 3.2. Dự toán tài nguyên trước khi pull và recreate

Cần dự trù đồng thời:

- Image layers mới, layers/image cũ để rollback và registry cache.
- Container writable layers, JSON/journald logs và rotation.
- Volume dữ liệu, DB temp/WAL, backup/snapshot và migration.
- App v1 **và** app v2 nếu blue-green/start-first.
- Java heap lẫn metaspace, native memory, thread stacks và page cache.
- CPU peak, PID/file descriptors, network bandwidth đến registry/DB.
- Số replicas, auto-restart và capacity khi một host thất bại.

Một container đang `Up` không chứng minh có đủ RAM để khởi động thêm một bản v2. Khả năng phục hồi phụ thuộc headroom và fault domains, không chỉ `docker stats` tại một thời điểm.

### 3.3. Kiểm kiến trúc image

~~~bash
# Chỉ truy vấn registry đã được phép.
docker buildx imagetools inspect \
  registry.example.com/payments/api:RELEASE_TAG
~~~

Cú pháp là mẫu; cần repo/tag thật, Buildx plugin và quyền truy cập registry. Xác minh manifest/index có biến thể đúng OS/architecture, không giả định AMD64 image sẽ chạy trực tiếp trên ARM64. Emulation có hạn chế và chi phí, cần thiết kế/test trước.

### 3.4. Engine rootless và host-level security

Rootless Docker giảm một số đặc quyền daemon nhưng có giới hạn khác nhau về cgroup, network/port và storage. Rootful Engine có socket/API với quyền quản lý host rất cao. Ghi rõ mode đang dùng, SELinux/AppArmor/seccomp, user namespaces, firewall và người được phép thao tác Docker; **không chuyển daemon mode ngay trong ngày release** chỉ để chữa lỗi quyền.

## 4. Preflight network: các tuyến đường cần tồn tại

~~~mermaid
flowchart TD
    ADMIN["CLI / CI"] -->|"SSH / mTLS"| ENG["Docker Engine"]
    ENG -->|"HTTPS / DNS / auth"| REG["Registry"]
    CLIENT["Client thật"] --> IN["Ingress / LB / TLS"]
    IN -->|"Host port / service network"| APP["App container"]
    APP -->|"DNS/TLS/secrets"| DEP["DB / broker / dependencies"]
    APP -->|"Logs / metrics"| OBS["Observability"]
    ENG -->|"Network/credentials"| BK["Backup destination"]
~~~

| Đường | Cần kiểm | Bằng chứng |
|---|---|---|
| CI → Engine | SSH host key hoặc mTLS CA/SAN, VPN/bastion, ACL | Engine identity khớp |
| Engine → Registry | DNS, HTTPS, authentication, proxy, egress | Pull đúng digest |
| Client → Ingress | DNS public, TLS, inbound ACL, LB health | Smoke từ đúng client |
| Ingress → API | Container name/IP, listener/bind, port | HTTP endpoint/health |
| App → DB | Private DNS, port, TLS, credential | Integration probe không lộ secret |
| App → Log/metrics | Endpoint, quyền, retention | Log/metric thuộc release |
| Backup → Storage | Route, key, quota/bandwidth | Backup + restore test |

### 4.1. Phân biệt published host port và container port

~~~yaml
services:
  api:
    image: example/api:version
    ports:
      - "127.0.0.1:18088:8080"
~~~

Host loopback 18088 chuyển tới **container port 8080**. Một service khác cùng Compose user-defined network thường gọi `api:8080`; `localhost` trong container luôn là loopback **của chính container**, không tự là API/DB container khác.

Nếu máy đích là remote Engine, published port `127.0.0.1:18088` thuộc **remote host**, không phải localhost laptop.

### 4.2. Không nới bảo mật để chữa network

- Không mở plaintext Docker API TCP `2375` ra mạng.
- Không tắt firewall/cloud security group hoặc TLS verify để “thử”.
- Không publish API lên mọi interface nếu chỉ cần ingress/loopback.
- Không gắn Docker socket vào container web để debug.
- Kiểm IPv4/IPv6, DNS và proxy env khi lỗi chỉ xảy ra ở một nơi.
- Với Docker Desktop, cân nhắc VM/WSL port forwarding; với remote Engine, kiểm đúng host.

Chứng chỉ registry, DB và ingress có thể hỏng do CA không hợp lệ, SAN sai hoặc clock lệch. Sửa **certificate/trust/clock** theo PKI chứ không bỏ xác thực.

## 5. Registry và image: nguồn, digest và quyền pull

### 5.1. Định danh artifact cuối cùng

~~~text
registry.example.com/payments/api:2.7.0
registry.example.com/payments/api@sha256:<64-hex-digest>
~~~

Chuỗi `<64-hex-digest>` là placeholder. Với production quan trọng, hồ sơ release cần **registry/repository@sha256 digest thật**, vì tag có thể thay đổi nếu registry cho phép. Image ID ở local Engine là hash của image config, **không tự đồng nhất** với registry manifest/index digest.

Ghi registry hostname, namespace/repository, publisher identity, tag cho con người, digest được duyệt, OS/architecture và các attestations/scan tương ứng.

### 5.2. Image phải có nguồn tin cậy và bằng chứng đúng digest

- Registry/publisher được phép theo policy, không dựa duy nhất vào tên `official` hoặc số pull.
- Source commit và CI builder/provenance liên hệ đúng image digest.
- Signature được verify bằng trust anchor được thiết lập **trước** từ nguồn độc lập.
- SBOM, CVE/EOL, secret scan và license review đủ mới, đúng platform.
- Không dùng một report của image `amd64` làm bằng chứng cho `arm64` nếu phần mềm/layers khác.
- Có quy trình quarantine/revoke khi signing key hoặc publisher compromise.
- Có approval record; missing evidence không tự thành PASS.

### 5.3. Đăng nhập registry bằng quyền tối thiểu

~~~bash
docker login registry.example.com
~~~

Với CI/CD, dùng token ngắn hạn/pull-only theo repository và credential helper/secret manager. Mẫu `--password-stdin`:

~~~bash
# PSEUDOCODE: SECRET_PROVIDER_COMMAND chưa tồn tại, phải thay bằng
# provider nội bộ không in secret ra log hoặc command history.
SECRET_PROVIDER_COMMAND | docker login registry.example.com \
  --username CI_PULL_IDENTITY --password-stdin
~~~

**Không chạy nguyên văn**. Token được đưa từ secret manager bảo vệ, không echo vào terminal/log. Nếu Docker client không dùng credential store, `~/.docker/config.json` có thể chứa auth material ở dạng base64 có thể giải mã; base64 **không phải mã hóa bảo mật**.

| Identity | Nên có | Không nên có |
|---|---|---|
| CI builder | Push đúng repo/release path | Admin toàn registry |
| CD runner | Pull image đã phê duyệt | Push/overwrite production tags |
| Security verifier | Read manifest/signature/SBOM | Quyền sửa artifact |
| Developer | Pull/test image sandbox | Push vào production repository |
| Registry admin | Quản lý access/retention theo audit | Admin token trong app runtime |

### 5.4. Khả năng lấy image khi khôi phục

Cần kiểm registry HA, DNS/TLS, egress, quotas/rate limits, retention, approved mirror và khả năng pull **cả digest mới lẫn digest rollback**. Mirror có thể yêu cầu re-verify digest/artifact cuối nếu quá trình đồng bộ thay nội dung. Không thay bằng image `latest` từ một nguồn ngẫu nhiên chỉ vì registry chính lỗi.

Sau khi được phép và đã có digest thật:

~~~bash
# IMAGE_REF và TARGET_CONTEXT là giá trị được cấp quyền, không phải literal.
docker --context TARGET_CONTEXT pull IMAGE_REF
~~~

`pull` tải manifest/layers về Engine đích, không chạy application entrypoint, nhưng sử dụng network/disk và có thể làm thay đổi local image store. Không pull image lạ lên production chỉ để “xem thử”.

## 6. Build một lần, promote đúng artifact được kiểm thử

~~~mermaid
flowchart LR
    SRC["Reviewed source commit"] --> CI["BuildKit / CI build"]
    CI --> DIG["Image digest + platform"]
    DIG --> TEST["Functional tests / security scans"]
    TEST --> SIGN["Signature / attestation + approval"]
    SIGN --> REG["Publish/promote exact artifact"]
    REG --> CD["Deploy approved digest"]
    CD --> ACT["Verify actual running image"]
~~~

Build lại riêng cho staging và production có thể tạo digest khác nhau do base image, dependencies, build metadata hoặc toolchain. **Build once, promote validated artifact** giữ liên kết giữa source, test, approval và production.

Nếu rebase/rebuild/mirror làm thay đổi artifact digest thì phải **đánh giá lại artifact cuối** thay vì coi report của image cũ là bằng chứng hợp lệ.

### 6.1. Đánh giá Dockerfile trước promotion

- Multi-stage build để tránh mang toolchain/cache vào final runtime khi phù hợp.
- Base image có version/EOL/digest và platform được xét.
- Non-root UID/GID, giới hạn quyền theo nhu cầu.
- Không copy `.env`, registry tokens, SSH keys hoặc build secrets vào layer.
- BuildKit secret mount thay vì `ARG PASSWORD` cho credential lúc build.
- `ENTRYPOINT`/`CMD` và xử lý `SIGTERM`/graceful shutdown đúng.
- Temp/log paths tương thích read-only rootfs.
- JVM heap/native memory không vượt giới hạn cgroup.
- Healthcheck/readiness phù hợp ứng dụng, không chỉ loopback port.
- Artifact có SBOM/provenance/scan evidence như yêu cầu.

## 7. Cấu hình Compose: interpolation khác runtime environment

### 7.1. Ba lớp giá trị riêng

1. **Interpolation:** Compose CLI đọc `${APP_IMAGE}` hoặc `${HOST_PORT}` khi render `compose.yaml`.
2. **Container environment:** giá trị ở service `environment:` hoặc `env_file:` có mặt khi process chạy.
3. **File-based config/secret:** nội dung file được mount vào container qua volumes/configs/secrets theo backend.

Ví dụ:

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?APP_IMAGE must be approved}"
    ports:
      - "127.0.0.1:${HOST_PORT:-18088}:8080"
    environment:
      SPRING_PROFILES_ACTIVE: "production"
      LOG_LEVEL: "INFO"
~~~

`APP_IMAGE` được Compose dùng để chọn image, **không tự xuất hiện** như biến môi trường trong container. `SPRING_PROFILES_ACTIVE` là runtime environment. `HOST_PORT` là **port host** chứ không làm app thay listener 8080.

### 7.2. `.env` khác service `env_file`

File `.env` của Compose cung cấp biến **để nội suy Compose model**, không tự đưa mọi biến trong file vào container.

~~~dotenv
APP_IMAGE=registry.example.com/payments/api@sha256:REPLACE_WITH_REAL_DIGEST
HOST_PORT=18088
~~~

Trong khi:

~~~yaml
services:
  api:
    env_file:
      - ./config/api.runtime.env
~~~

cung cấp container environment từ file được chỉ định, với precedence và file path semantics theo Compose. `docker compose --env-file ...` là một nguồn cho **interpolation**, không đồng nhất với service `env_file:`. Có nhiều mức ưu tiên shell, Compose `environment`, `env_file` và image `ENV`; kiểm đúng cả **interpolation precedence** và **runtime precedence** theo tài liệu.

### 7.3. Fail-fast thay vì chấp nhận biến rỗng

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?Approved image digest required}"
    environment:
      APP_ENV: "${APP_ENV:?Select deployment environment}"
~~~

Cú pháp `:?` yêu cầu biến tồn tại và không rỗng. Nó **không tự kiểm** digest thuộc registry/publisher allowlist hoặc `APP_ENV` là giá trị được phép; cần policy CI riêng.

### 7.4. Render model mà không triển khai

~~~bash
docker compose config --quiet
docker compose config --images
docker compose config --services
docker compose config --volumes
~~~

`config --quiet` kiểm cấu trúc và tính hợp lệ của model theo parser; **không** kiểm backup, image signature, host bind path hay application readiness. `config --images` liệt kê reference để xem xét; không chứng minh artifact an toàn.

**Cảnh báo:** `docker compose config` và `config --environment` có thể in giá trị env nhạy cảm. Dùng `--quiet`/danh sách hẹp trong CI và redaction khi cần chia sẻ bằng chứng.

## 8. Configs và secrets phải có nguồn, quyền và thời hạn sống rõ

### 8.1. Phân loại thay vì đưa mọi thứ vào `environment`

| Dữ liệu | Cơ chế thường phù hợp | Giới hạn |
|---|---|---|
| Port, log level, feature flags không nhạy cảm | Config/environment | Có thể kiểm tra và version |
| File cấu hình không bí mật | Read-only bind mount/config | Đúng source/owner/path |
| DB password, API token, private key | Secrets/secret manager, file hạn chế quyền | Không commit/in logs |
| Registry pull token | CI credential helper/secret store | Không cấp cho app |
| SSH key/mTLS client key quản trị Docker | IAM/PKI vault | Đặc quyền daemon, không mount app |
| CA certificate public | Trusted config | Phải có đúng nguồn và rotation |
| Database data | Volumes/DB/backup | Không coi là file config |

### 8.2. Ví dụ Compose secret

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?Approved image required}"
    secrets:
      - db_password
    environment:
      DB_PASSWORD_FILE: "/run/secrets/db_password"

secrets:
  db_password:
    file: ./secrets/db-password.txt
~~~

File `./secrets/db-password.txt` phải được provision an toàn và **không commit Git**. Process/app phải hỗ trợ đọc `/run/secrets/db_password` (hoặc có entrypoint được đánh giá); Docker không tự ép thư viện Java đọc mọi biến `*_FILE`.

**Quan trọng:** trong Compose local, file-based secrets không tự có mọi tính chất bảo mật của **Swarm secrets** do Raft quản lý. File nguồn vẫn cần kiểm host/client permissions và vòng đời; không khẳng định luôn được mã hóa at rest theo cùng cách. Với secret manager ngoài, cần kiểm IAM/network/availability.

### 8.3. Quy tắc trước khi cấp secrets

- Provision theo **release và environment**, không dùng credential staging cho prod.
- Identity runtime chỉ đọc secret cần thiết, không nhận toàn bộ secret store.
- Không đưa secret vào Dockerfile `ARG`/`ENV`, image, history hoặc CI stdout.
- Không đưa DB password qua CLI argument nếu dễ lộ trong process listing/history.
- Có quy trình rotation/expiry và thu hồi khi lộ.
- Kiểm quyền file/owner/mount, SELinux/AppArmor và path trong container.
- Nếu secret mới không tương thích với app v1, rollback cần kế hoạch secret version.
- Không copy context export chứa TLS private key lên ticket.

### 8.4. Compose local và Swarm là hai mô hình khác

Docker Compose quản lý containers trên một Engine; Swarm service/stack có cơ chế quản lý secrets/configs và manager quorum riêng. Một YAML định nghĩa `secrets` có thể có semantics khác theo backend/phiên bản. Không suy rằng `docker compose up` trên một Engine tự kích hoạt Raft encryption hoặc có RBAC như secret manager chuyên dụng.

## 9. Identity và quyền: ai có thể làm gì?

| Identity | Phạm vi hợp lý | Tránh |
|---|---|---|
| Developer/CI | Build/test image, push repo được giao | Docker production socket |
| CD deployer | Triển khai đúng digest theo change approval | Admin registry và mọi host |
| Registry pull account | Đọc image thuộc allowlist | Push/delete |
| Runtime app UID | Đọc config, ghi đúng data/temp | Root/privileged, Docker socket |
| Backup operator | Backup/restore storage đúng phạm vi | Truy cập mọi volume không kiểm soát |
| Platform admin | Quản trị Engine/network theo audit | Shared credential vô thời hạn |

**Docker socket/API ở Engine rootful thường trao đặc quyền gần tương đương root host.** Không cấp nhóm `docker` cho người muốn chỉ xem logs mà không có tầng authorization thích hợp. Với remote Engine, SSH phải xác minh host key và quyền user/socket; TCP phải dùng **mTLS xác thực cả client/server**, firewall/VPN và credential management, không mở daemon plaintext ra Internet.

### 9.1. Runtime hardening cần kiểm trên chính image

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?Approved digest required}"
    user: "10001:10001"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,size=64m
    pids_limit: 128
    mem_limit: 512m
~~~

Đây là **baseline mẫu**: không bảo đảm Java/Node/Python app bất kỳ chạy được ngay. Cần test temp paths, file permissions, memory overhead, capabilities và logging. Không tự bỏ ràng buộc hoặc thêm `privileged: true` chỉ vì startup lỗi.

### 9.2. UID/GID và host filesystem

`user: "10001:10001"` không tự làm chủ files trong bind mount; owner/mode/ACL/SELinux labels của **daemon host** vẫn áp dụng. Cần biết:

- UID/GID của app và file host, access read/write cần thiết.
- Read-only config vs writable data path, temp/cache/log directories.
- User namespace/rootless Docker và Docker Desktop VM file sharing.
- Không `chmod -R 777` dữ liệu production để chữa lỗi permission.
- Không chown toàn bộ DB volume khi chưa có backup/owner mapping.

**Tách người có quyền deploy Docker khỏi process chạy trong container**: người triển khai có thể cần quyền Engine cao, nhưng process app thường không cần và không nên nhận quyền đó.
## 10. Lập inventory dữ liệu trước khi tạo container mới

### 10.1. Writable layer không phải chỗ giữ dữ liệu quan trọng

Container writable layer có thể biến mất khi container bị xóa/recreate. Một ứng dụng có dữ liệu cần sống qua lần thay image phải dùng **named volume, bind mount, external database/storage** hoặc cơ chế persistence phù hợp.

~~~mermaid
flowchart LR
    OLD["App container v1"] -.->|"Đã dùng"| VOL["Named volume / host bind"]
    NEW["App container v2"] -->|"Sẽ dùng"| VOL
    VOL --> HOST["Storage của daemon host / volume driver"]
    HOST --> BACKUP["Backup đã test restore"]
    NEW --> DB["External database"]
    DB --> DBBACKUP["DB-consistent backup"]
~~~

Trước deploy, phải ghi rõ **data source**, **owner**, **driver**, **mount target**, **permission**, **schema** và **recovery plan**. Đừng chỉ ghi “Docker tự lưu volume”.

### 10.2. So sánh kiểu lưu trữ

| Kiểu | Source được hiểu theo | Vấn đề cần chuẩn bị |
|---|---|---|
| Named volume | Engine/volume driver ở host đích | Volume cùng tên ở host khác có thể không có data |
| Bind mount | Path thực từ **daemon host** | Thiếu path, sai kiểu file/dir, UID/GID, SELinux |
| tmpfs | Memory của runtime | Mất khi container dừng/recreate |
| Remote DB | Server/cluster database | TLS/IAM, network, schema, migration, backup |
| Object storage | API/storage tách biệt | Credentials, versioning, retention, consistency |
| Distributed volume driver | Driver/plugin/storage backend | Plugin health, mount semantics, failover testing |

Không giả định Docker Swarm/Compose tự đồng bộ local named volumes giữa hosts. Nếu chuyển workload sang máy khác mà dùng volume local cùng tên, dữ liệu có thể khác hoặc trống.

### 10.3. Kiểm volumes bằng các lệnh chỉ đọc

~~~bash
docker volume ls
docker volume inspect APP_DATA_VOLUME
docker compose config --volumes
~~~

`APP_DATA_VOLUME` là placeholder. `inspect` cho biết driver/options/mountpoint, **không chứng minh backup hay dữ liệu đã nhất quán**. Dùng đúng Docker context: volume của remote daemon không nằm trên filesystem laptop.

### 10.4. Dùng external volume để tránh tự tạo nhầm

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?Approved image required}"
    volumes:
      - type: volume
        source: app_data
        target: /var/lib/app

volumes:
  app_data:
    external: true
~~~

`external: true` yêu cầu volume đã được provision bên ngoài Compose project. Khi không có, Compose báo lỗi thay vì tạo mới như volume do project quản lý. Điều này có ích để **fail closed** trong production, nhưng **không tự tạo backup hoặc kiểm data integrity**.

Nếu giữ data quan trọng trong named volume do Compose quản lý, phải có lifecycle/runbook riêng và **không dùng `docker compose down --volumes` trong quy trình deploy/rollback thông thường**.

### 10.5. Bind mount: không tự tạo folder thay file cấu hình

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?Image required}"
    volumes:
      - type: bind
        source: /srv/payments/config/application.yml
        target: /run/config/application.yml
        read_only: true
        bind:
          create_host_path: false
~~~

Với Compose/runtime hỗ trợ `create_host_path: false`, cấu hình yêu cầu source path phải tồn tại thay vì tự tạo đường dẫn thiếu. Điều này giúp nhận ra typo trước khi container khởi động sai. File `/srv/payments/config/application.yml` phải tồn tại **trên daemon host**, đúng kiểu file, nội dung, owner/mode và nhãn bảo mật.

Cẩn trọng với Windows/macOS Docker Desktop và remote Docker Engine: path được dịch/chia sẻ theo backend tương ứng. Không suy rằng `./config` trên laptop tự là file của server khi Compose trỏ remote.

### 10.6. Quyền ghi, mount point và Java app

Nếu app chạy UID 10001 nhưng thư mục `/var/lib/app` do root sở hữu với mode không cho ghi, có thể gặp `Permission denied`. Quy trình chuẩn bị:

1. Xác định UID/GID app sẽ chạy.
2. Kiểm volume chứa data cũ và quyền hiện hữu.
3. Kiểm mount target/driver đúng path mà app thực sự ghi.
4. Đánh giá ACL/SELinux/AppArmor/rootless/user namespace.
5. Nếu phải thay ownership, có backup và thủ tục migration/chown **giới hạn scope**.
6. Kiểm app đọc/ghi được trong môi trường lab/test bằng identity thực.
7. Không `chmod 777` và không dùng root/privileged làm giải pháp mặc định.

### 10.7. Disk persistence và sự cố full disk

Khi disk đầy, Docker pull/extract có thể fail, DB WAL có thể ngừng ghi, container log tăng liên tục, image cũ bị xóa làm mất phương án rollback. Cần dự tính **dung lượng cho release mới, release cũ, logs và backup tạm**, có cảnh báo disk/inodes và kế hoạch mở rộng dung lượng.

Không tự chạy `docker system prune -a --volumes` để lấy chỗ trống trên production, vì lệnh có thể phá volumes không được sử dụng theo đánh giá tức thời nhưng vẫn cần phục hồi.

## 11. Backup phải đủ nhất quán và có thể restore

### 11.1. Hai loại backup khác nhau

**Backup cấu hình/điều phối:** Compose files, release record, Docker context policy (không lưu private keys tùy tiện), image digests, hạ tầng IaC, network/port plan, certificates/config revisions và quyền IAM.

**Backup dữ liệu nghiệp vụ:** Database snapshots/dumps/WAL, named volumes, bind mounts, object storage state, offsets, event logs và encryption keys theo hệ thống.

Một bản backup `compose.yaml` không khôi phục database; một bản sao volume không tái tạo access policies/registry credentials.

### 11.2. RPO và RTO định hình phương án backup

- **RPO (Recovery Point Objective):** khoảng mất dữ liệu tối đa chấp nhận, ví dụ 5 phút.
- **RTO (Recovery Time Objective):** khoảng thời gian mục tiêu để phục hồi dịch vụ, ví dụ 30 phút.

Nếu DB chỉ backup mỗi 24 giờ và không có WAL/binlog/replication, nó **không thể chứng minh** đáp ứng RPO 5 phút. Nếu bản backup mất 3 giờ để tải/restore, nó khó đáp ứng RTO 30 phút dù file backup tồn tại.

### 11.3. Backup dữ liệu ứng dụng thường và database khác nhau

Đối với một volume chỉ chứa static files/asset đã **dừng ghi**, có thể sao lưu qua snapshot/copy/archive và verify checksum/restore. Với PostgreSQL/MySQL đang ghi, **tar volume trực tiếp trong lúc DB hoạt động** có thể tạo backup không nhất quán.

Cần dùng quy trình phù hợp engine:

- Logical dump hoặc physical backup có consistency.
- Quiesce/transaction checkpoint hoặc filesystem snapshot phối hợp DB.
- WAL/binlog/PITR khi yêu cầu RPO thấp.
- Backup encryption, retention và bản sao tách host/availability zone.
- Restore test ở môi trường cách ly, kiểm row count/checksum/nghiệp vụ.
- Version compatibility và quy trình phục hồi khóa.

**Backup job báo SUCCESS không đủ:** phải chứng minh có thể **restore dữ liệu** và app thực sự sử dụng được.

### 11.4. Bảng kiểm backup/restore

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Backup gần nhất là của dữ liệu nào? | Volume/DB identifier, timestamp và size |
| Consistency theo ứng dụng ra sao? | Phương thức DB backup/snapshot |
| Backup nằm cùng host hay off-host? | Storage location và failure-domain |
| File có còn đọc/giải mã được? | Checksum, key access, restore rehearsal |
| Restore mất bao lâu? | RTO test trên data size thực tế |
| Mất dữ liệu tối đa bao nhiêu? | RPO đo được và transaction log coverage |
| Ai được restore/xóa backup? | IAM, approval và audit |
| Có dữ liệu nhạy cảm trong backup? | Encryption/retention/secure disposal |
| Có cần restore schema/secret/config cùng nhau? | Release-compatible recovery plan |

Không dùng thông tin nhạy cảm thật làm dữ liệu diễn tập trên laptop cá nhân hoặc trong CI artifact công khai.

## 12. Database migration không thể rollback bằng image một cách tự động

### 12.1. Schema và artifact là hai trạng thái khác nhau

~~~mermaid
flowchart TD
    PRE["Preflight + approval"] --> BK["Backup DB-consistent + restore test"]
    BK --> COMP["Kiểm schema compatibility / migration plan"]
    COMP --> MIG["Migration có kiểm soát"]
    MIG --> NEW["Release image mới"]
    NEW --> TEST["Business + data integrity checks"]
    TEST -->|"Pass"| CLOSE["Theo dõi và đóng change"]
    TEST -->|"Fail"| DEC["Quyết định app rollback / schema repair / restore"]
    DEC --> REST["Phục hồi có RPO/RTO và approval"]
~~~

Một migration xóa cột/biến đổi dữ liệu có thể khiến app v1 **không tương thích** dù người vận hành đưa image v1 trở lại. Rollback image, rollback config và restore data phải được đánh giá **riêng biệt**.

### 12.2. Expand–migrate–contract

Với hệ thống cần giảm downtime, có thể dùng:

1. **Expand:** thêm cột/index/schema mới tương thích với app cũ.
2. **Migrate:** xử lý dữ liệu/backfill an toàn, test app cũ và mới khi cần.
3. **Deploy:** chuyển app theo chiến lược rollout/traffic phù hợp.
4. **Contract:** bỏ thành phần cũ **ở release sau** khi xác nhận không ai còn dùng.

Không phải mọi migration đều có thể chạy theo mô hình này, nhưng nó giúp tránh tình huống release mới ép DB không thể rollback. Cần kiểm transaction/idempotency/lock và khối lượng dữ liệu thực.

### 12.3. Phiếu migration bắt buộc

| Mục | Câu hỏi |
|---|---|
| Schema hiện tại/mới | Version nào, ứng dụng nào dùng? |
| Tính phá vỡ | Additive hay destructive? |
| Mixed-version | App v1 và v2 có thể cùng truy cập DB không? |
| Dung lượng/tải | Migration mất bao lâu trên dataset thật? |
| Quyền | Ai được phép đổi schema? |
| Backup | Backup nào và restore đã test chưa? |
| Lỗi nửa chừng | Migration idempotent/transactional hay cần repair? |
| Rollback | Chỉ app rollback hay data restore? |
| Side effects | Event đã gửi/external writes có thể hoàn tác không? |

Nếu migration cần downtime, phải có maintenance window và business communication; đừng tuyên bố zero-downtime chỉ vì Docker hỗ trợ restart policy.

## 13. Mẫu Compose cho deployment đã chuẩn bị

Đây là **bản tham khảo có placeholders**, không phải Compose file có thể chạy nguyên văn. Mục tiêu là cho thấy năm hợp đồng đầu vào được thể hiện trong runtime model; mỗi service thực cần thêm image/port/health/permissions đúng ứng dụng.

~~~yaml
name: payment-api
services:
  api:
    image: "${APP_IMAGE:?Full approved digest is required}"
    pull_policy: always
    user: "10001:10001"
    restart: unless-stopped

    ports:
      - "127.0.0.1:${HOST_PORT:-18088}:8080"

    environment:
      APP_ENV: "production"
      APP_CONFIG_PATH: "/run/config/application.yml"
      APP_SECRET_PATH: "/run/secrets/db_password"

    volumes:
      - type: bind
        source: "${APP_CONFIG_DIR:?Approved config dir required}/application.yml"
        target: "/run/config/application.yml"
        read_only: true
        bind:
          create_host_path: false
      - type: volume
        source: app_data
        target: /var/lib/app

    secrets:
      - db_password

    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,size=64m
    pids_limit: 128
    mem_limit: 512m
    stop_grace_period: 30s

volumes:
  app_data:
    external: true

secrets:
  db_password:
    file: "${APP_SECRET_FILE:?Provide secure source path}"
~~~

### 13.1. Các giả định phải được chứng minh

| Khai báo | Điều kiện trước deploy |
|---|---|
| `APP_IMAGE` | Registry/repository@sha256 digest có thật, trust/scan đạt |
| `pull_policy: always` | Được phép pull, network/registry khả dụng; digest vẫn phải được duyệt |
| `user: "10001:10001"` | App image và volume/config có đúng quyền đọc/ghi |
| `127.0.0.1:HOST_PORT:8080` | Có ingress/TLS thích hợp, port host rảnh |
| Bind `APP_CONFIG_DIR` | Path **daemon host** có file đúng version/permissions |
| `app_data external` | Volume tồn tại đúng Engine/driver và đã backup |
| Secret file | Được cấp qua kênh tin cậy, không nằm trong Git |
| `read_only + tmpfs` | App chỉ ghi đúng temp/data paths; health/probe test đạt |
| `mem_limit / pids_limit` | Đủ tài nguyên để chạy dưới peak và rollback |
| `stop_grace_period` | App hỗ trợ SIGTERM/stop graceful, traffic draining |

**Không có `healthcheck` chung cho mọi Java app.** Trước release thật phải bổ sung probe được app cung cấp, kiểm cả readiness từ ingress. Nếu dùng endpoint có auth, thiết kế probe không làm lộ credential.

### 13.2. Nội suy không thay validation

~~~bash
docker compose config --quiet
docker compose config --services
docker compose config --images
docker compose config --volumes
~~~

Với mô hình trên, `config --quiet` có thể đòi biến đã được cấp; điều đó **không chứng minh** file bind path trên remote Engine hay volume external tồn tại. Bước preflight phải kiểm đúng host/registry/storage/IAM.

### 13.3. Đừng nhầm Compose local và Swarm

`docker compose up` tạo containers trên Engine đã chọn. `docker stack deploy` triển khai services vào Docker Swarm với tập thuộc tính được hỗ trợ khác và yêu cầu manager/quorum. Không giả định tất cả `pull_policy`, local secrets và Compose model mới có semantics như nhau trong Stack deploy. Nếu dùng Swarm, cần kế hoạch placement, registry auth distribution, manager quorum và volumes đa host riêng.

## 14. Review quyền, mạng và dữ liệu theo nguyên tắc ít nhất

### 14.1. Ranh giới bảo mật khi triển khai

~~~mermaid
flowchart LR
    DEV["Developer"] -->|"Review source"| CI["CI build identity"]
    CI -->|"Push theo scope"| REG["Registry"]
    CD["CD identity"] -->|"Pull+deploy approved digest"| ENGINE["Docker Engine"]
    ENGINE --> APP["App UID không-root"]
    APP --> DATA["Data volume đúng scope"]
    APP --> SEC["Chỉ secret thuộc service"]
    ADMIN["Platform admin"] -->|"Host/rootful daemon admin"| ENGINE
~~~

CI, CD và runtime app **không cần có cùng credentials hoặc quyền**. Hạn chế khả năng một repo compromise cho attacker quyền đọc volume/secret production.

### 14.2. Tác vụ cần owner riêng

| Tác vụ | Owner có thẩm quyền | Bằng chứng |
|---|---|---|
| Cho phép registry/publisher | Security/platform | Trust policy |
| Push release artifact | CI identity | Build/provenance/signature |
| Pull/deploy image | CD/deployment identity | Change approval và audit |
| Provision config/secrets | Platform/secret owner | Config version và access log |
| Tạo volume/path/backup | Storage/DB operator | Backup + restore test |
| DB migration | DBA/application owner | Migration plan và validation |
| Đổi firewall/DNS/TLS | Network/PKI owner | ACL/cert/route approval |
| Restore dữ liệu | Incident/DB owner | RPO/RTO và restore log |

Một tài khoản có thể có nhiều vai trò ở môi trường nhỏ, nhưng vẫn nên ghi rõ **ai sở hữu quyền nào**, không cấp credential dùng chung vô thời hạn.

### 14.3. Không mở rộng quyền để tránh lỗi startup

Những cách chữa ngẫu hứng cần tránh:

~~~text
chmod -R 777 /srv/production-data
docker run --privileged ...
mount /var/run/docker.sock vào application container
mở Docker API TCP 2375 không xác thực
publish database lên 0.0.0.0 mà không firewall
tắt xác minh TLS cho registry/DB
đổi sang token registry admin khi pull-only token lỗi
~~~

Danh sách trên chỉ mô tả **anti-pattern**. Sửa sai UID/GID, path, TLS, registry scope và policy theo đúng chủ sở hữu, không vượt quyền rồi để đó.

## 15. Giai đoạn preflight: kết quả PASS/HOLD/REJECT

### 15.1. Gate không thể thay bằng “chạy thử trên production”

| Gate | Điều kiện đạt | Khi thiếu/sai |
|---|---|---|
| Target identity | Context và Engine thực khớp inventory | HOLD |
| Host capacity | Disk/CPU/RAM/port/VM policy đủ | HOLD |
| Image | Digest/platform, signature/evidence và registry policy đạt | HOLD/REJECT |
| Registry auth | Pull-only identity, TLS và network hoạt động | HOLD |
| Configuration | Model đã render, review, không thiếu biến/secret | HOLD |
| IAM/runtime | User/caps/mounts/network được duyệt | HOLD/REJECT |
| Data | Đúng volume/path/owner/schema, không rỗng nhầm | HOLD |
| Backup | Có backup nhất quán, kiểm restore theo policy | HOLD |
| Migration | Có compatibility, rollback/repair plan | HOLD |
| Release | Smoke/end-to-end tests và người phê duyệt | HOLD |
| Recovery | Bản cũ/digest/config/secret và data strategy sẵn sàng | HOLD |

**APPROVED chỉ khi các gate bắt buộc đạt**. Một image chạy được trong development không miễn việc xác định đúng Engine/dữ liệu/secret production.

### 15.2. Tách ba pha kiểm tra

**Pha 1 — Đọc cấu hình/metadata:** `docker info`, `docker compose config --quiet`, `docker volume inspect`, manifest info, access review. Không tạo container/volume.

**Pha 2 — Kiểm kết nối và quyền có kiểm soát:** registry pull trên môi trường phù hợp, test DNS/ingress/DB ở staging, xác minh config path/secret availability, backup restore rehearsal. Có thể tạo artifact/cache/test workload.

**Pha 3 — Deploy có approval:** tạo/recreate containers, migration, traffic switch và rollback nếu fail. Chỉ thực hiện khi người có thẩm quyền đã xác nhận scope/timing.

Không coi pha 1 PASS là bằng chứng pha 2/3 tự thành công.

## 16. Chuẩn bị quy trình triển khai và kiểm chứng sau thay đổi

### 16.1. Thứ tự triển khai mẫu

~~~mermaid
flowchart TD
    INIT["Release ticket + exact digest"] --> H["Host/context/network/capacity preflight"]
    H --> G["Registry + image/security approval"]
    G --> CFG["Render config + provision secret"]
    CFG --> DATA["Volume/data integrity + backups + migration plan"]
    DATA --> TEST["Staging smoke + recovery rehearsal"]
    TEST --> APPROVE{"Approval + change window?"}
    APPROVE -->|"Không"| HOLD["HOLD"]
    APPROVE -->|"Có"| PULL["Pull approved digest trên target"]
    PULL --> DEPLOY["Apply changes có giới hạn"]
    DEPLOY --> VERIFY["Verify running digest, health, logs, business"]
    VERIFY -->|"Fail"| ROLLBACK["Rollback/restore theo runbook"]
    VERIFY -->|"Pass"| MON["Monitor + close change"]
~~~

Giai đoạn chuẩn bị phải hoàn thành **trước** khi biến `up -d` hoặc migration thành hành động cuối cùng của pipeline. Không nên “đoán còn chỗ” và pull image mới rồi mới kiểm disk.

### 16.2. Những lệnh thay đổi trạng thái có hiệu ứng khác nhau

| Lệnh | Hiệu ứng cần biết |
|---|---|
| `docker compose config --quiet` | Phân tích/kiểm model, không tạo container |
| `docker compose config --images` | Hiển thị image references; không chạy image |
| `docker compose pull` | Kéo image về Engine, không recreate service |
| `docker compose up -d` | Tạo/recreate/start containers theo model |
| `docker compose restart` | Restart container đã có, **không** áp dụng env/port mappings mới kiểu recreate |
| `docker compose down` | Dừng/xóa containers và networks thuộc project; giữ named volumes mặc định |
| `docker compose down --volumes` | Có thể xóa volumes do project quản lý; nguy cơ mất dữ liệu |
| `docker volume rm` / `prune` | Xóa dữ liệu/lưu trữ theo phạm vi lệnh; không là cách “debug mạng” |
| `docker compose logs` / `ps` | Quan sát trạng thái, không thay ứng dụng |
| `docker inspect` | Đọc metadata; không tự xác minh nghiệp vụ |

Lệnh `down` cũng có thể gây downtime với một ứng dụng đơn replica. Đừng hứa `up -d` cung cấp rolling update zero-downtime. Muốn giảm gián đoạn cần blue-green/canary/HA proxy/ingress hoặc nền tảng orchestration và capacity phù hợp.

### 16.3. Sau triển khai phải kiểm **artifact thực**

Không chỉ kiểm tag trong Compose file; hãy đối chiếu **container đang chạy với digest được phê duyệt** và Image ID/reference thích hợp theo metadata Engine/registry. Chú ý `.Image` của container thường là image configuration hash, **không phải manifest/index digest registry**; cần lưu mapping từ approved digest → pulled image → running container ID để có bằng chứng chính xác.

Kiểm đồng thời:

- Đúng Docker Engine và Compose project.
- Đúng image/digest/platform/config version.
- Health/readiness từ proxy hoặc client thật, không chỉ container local healthcheck.
- Database queries/migrations và quyền ghi đúng data path.
- Logs/metrics/traces và resource consumption.
- TLS/ingress, DNS, ports, network ACL và authentication.
- Backup/recovery vẫn hợp lệ sau thay đổi.
- Không có container cũ lạc project hoặc secrets cũ còn hiệu lực ngoài ý muốn.

## 17. Rollback và phục hồi phải được chuẩn bị như một release thứ hai

### 17.1. Artifact và cấu hình của release cũ

Cần lưu:

- Image digest v1, nơi pull và kết quả security revalidation nếu cần.
- Compose revision v1 cùng variable values **không nhạy cảm** và link tới secret versions.
- Host/volume/path layout v1, user/group permissions.
- DNS/ingress/load balancer routes và feature flag states.
- DB schema/backup compatible và migration reversal hoặc restore plan.
- Monitoring/smoke tests để biết rollback đạt hay không.
- Người có thẩm quyền quyết định rollback vs continue-forward.

Một image cũ từng hoạt động có thể **không còn an toàn** vì CVE/EOL/key compromise; cần cân nhắc chính sách an ninh khi chọn rollback.

### 17.2. Rollback app không có nghĩa restore DB

| Thay đổi thất bại | Cách phục hồi có thể cần | Lưu ý |
|---|---|---|
| Image logic lỗi, schema không đổi | Deploy lại digest v1 | Kiểm CVE và data compatibility |
| Runtime config sai | Khôi phục config revision và recreate | Không lộ secret values |
| Secret hết hạn/thu hồi | Provision/rotate đúng secret | Không hard-code token |
| DB migration phá schema | Repair/restore theo DBA plan | Image rollback không đủ |
| Volume bị hỏng/xóa | Restore dữ liệu từ backup hợp lệ | Không giải bằng `docker build` |
| Host hỏng hoàn toàn | DR Engine + volumes + registry + IAM + DNS | Volume local không tự chuyển host |
| Registry outage | Cache/mirror đã phê duyệt | Không dùng tag/source ngẫu nhiên |

### 17.3. Stop conditions và bằng chứng sau recovery

Dừng rollout và kích hoạt runbook khi gặp:

- Container liên tục restart/OOM, không đạt readiness trong ngưỡng.
- Số lỗi nghiệp vụ/latency vượt SLO canary/production.
- DB migration fail hoặc phát hiện bất nhất dữ liệu.
- Bind mount trỏ nhầm thư mục/volume rỗng ngoài dự kiến.
- Registry artifact/digest không khớp hồ sơ.
- Secret/TLS/identity thiếu hoặc bị lộ.
- Disk/capacity tụt dưới ngưỡng an toàn.
- Application không thể graceful stop hoặc rollback path chưa xác thực.

Sau rollback/restore, kiểm **business request**, dữ liệu thực, performance, logs và audit record. Đừng đóng incident chỉ vì `docker compose ps` hiển thị `Up`.
## 18. Lab A — Lập phiếu preflight chỉ đọc trên Docker Engine được phép

**Mục tiêu:** nhận biết Engine mục tiêu, phiên bản, tài nguyên Docker, volumes và image list mà **không** pull, tạo hay xóa container.

**Điều kiện:** có Docker CLI/Compose plugin, Engine lab hoặc staging được cấp quyền. Không dùng production làm nơi thử nghiệm nếu không có authorization. Nếu Engine chưa chạy hoặc không được cấp quyền, dừng tại phần đọc kết quả mẫu.

### 18.1. Xác minh danh tính đích

~~~bash
docker context ls
docker context show
docker version
docker compose version
docker info --format 'engine={{.Name}} os={{.OperatingSystem}} arch={{.Architecture}}'
~~~

Viết:

~~~text
Target context: [điền]
Expected Engine identity: [điền từ inventory]
Observed Engine name: [điền từ docker info]
OS / architecture: [điền]
Engine version / Compose version: [điền]
Kết luận target identity: PASS / HOLD
~~~

Nếu thấy Engine name khác hồ sơ, **HOLD** thay vì chuyển sang một context khác theo cảm tính.

### 18.2. Kiểm storage/capacity theo phạm vi được cấp

~~~bash
docker system df
docker volume ls
docker network ls
docker image ls
~~~

Đây là các lệnh chủ yếu chỉ đọc nhưng output có thể lộ tên workload/registry nội bộ. Không in `docker inspect` của container chứa env secrets hoặc copy log toàn bộ sang nơi công khai.

Nếu có quyền SSH tới Linux host lab:

~~~bash
df -h
df -i
free -h
~~~

So sánh disk host với Docker image usage; còn chỗ trong image store không có nghĩa volume storage có đủ dung lượng. Với Docker Desktop cần xét thêm VM disk/resource limits.

### 18.3. Tính liệu còn chỗ cho rollback không

Dữ kiện giả định:

~~~text
VM/host còn trống: 12 GiB
Image v2 cần thêm 3 GiB
Logs và temp trong release window: 2 GiB
Temporary backup/migration: 5 GiB
Buffer tối thiểu theo policy: 4 GiB
Tổng cần: 14 GiB
~~~

12 GiB nhỏ hơn 14 GiB → **HOLD** dù `docker compose config` có thể PASS. Không chạy prune để tự ý tạo chỗ; cần tăng capacity, chuyển backup temp theo plan hoặc giảm phạm vi ở cấp thiết kế.

### 18.4. Phiếu chấm điều kiện máy đích

| Gate | Bằng chứng | PASS/HOLD |
|---|---|---|
| Engine identity | `docker info .Name` khớp inventory | ... |
| Platform | OS/arch được image hỗ trợ | ... |
| Engine/Compose version | Trong support matrix | ... |
| Disk/inodes | Đủ release + rollback + backup buffer | ... |
| CPU/RAM/PIDs | Capacity và limits phù hợp | ... |
| Registry reachability | Network/DNS/TLS trong policy | ... |
| Ingress/egress | Firewall/port/TLS được duyệt | ... |
| Backup & restore | Restore test còn hiệu lực | ... |

Bài lab hoàn thành khi có **một bảng trạng thái rõ ràng**, không nhất thiết mọi gate phải PASS. Ghi HOLD đúng thời điểm là kết quả tốt.

## 19. Lab B — Kiểm thử Compose interpolation mà không tạo container

**Mục tiêu:** thấy khác biệt giữa file cấu hình được render và container runtime; phát hiện biến thiếu hoặc host port không phù hợp trước khi chạy `up`.

Chỉ tạo hai file **trong thư mục lab riêng của người học**, không phải trong thư mục module này. Mẫu dùng image public để phân tích cấu hình, **không coi image là đủ điều kiện production**, và lab **không pull/run image**.

### 19.1. File `compose.lab.yaml`

~~~yaml
name: deploy-preflight-lab
services:
  demo:
    image: "${APP_IMAGE:?Choose a lab image reference}"
    command: ["sh", "-c", "echo demo-ready"]
    user: "10001:10001"
    ports:
      - "127.0.0.1:${LAB_HOST_PORT:-18088}:8080"
    environment:
      APP_MODE: "${APP_MODE:?APP_MODE required}"
      SERVER_PORT: "8080"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
~~~

Mẫu này dùng để **render model**, không bảo đảm image `busybox` có HTTP server trên port 8080. `ports` là một yêu cầu publish, không tự tạo listener.

### 19.2. File `.env.lab`

~~~dotenv
APP_IMAGE=busybox:1.36
LAB_HOST_PORT=18088
APP_MODE=lab
~~~

Không chứa secret. Với deployment thật, `APP_IMAGE` phải là digest đã kiểm duyệt; không dùng tag mutable này làm mẫu production.

### 19.3. Render mà không chạy

~~~bash
docker compose --env-file .env.lab -f compose.lab.yaml config --quiet
docker compose --env-file .env.lab -f compose.lab.yaml config --images
docker compose --env-file .env.lab -f compose.lab.yaml config --services
~~~

Kỳ vọng:

~~~text
config --quiet: exit code 0 nếu YAML/variables hợp lệ
config --images: busybox:1.36
config --services: demo
~~~

Không có container nào được tạo. Nếu không có Docker Engine đang chạy, một số lệnh `config` vẫn có thể xử lý file cục bộ theo khả năng plugin; đừng suy chúng đã kiểm Engine target hoặc quyền registry.

### 19.4. Diễn tập fail-fast

Xóa dòng `APP_MODE=lab` khỏi `.env.lab` (ở file lab), rồi chạy lại `config --quiet`. Với mẫu dùng `${APP_MODE:?APP_MODE required}`, Compose cần báo lỗi vì biến thiếu/rỗng. Đó là **kết quả mong muốn**: chặn trước khi deploy.

Đặt lại dòng, sau đó giả sử operator chọn `LAB_HOST_PORT=443` mà chưa kiểm port conflict/ingress. `config --quiet` có thể vẫn PASS, vì nó **không chứng minh cổng 443 trên host thực đã trống**. Kết luận: parse PASS không thay preflight host/network.

### 19.5. Câu hỏi kết thúc lab

- `APP_IMAGE` có tự xuất hiện trong container environment không? **Không**, trừ khi được khai báo rõ.
- `.env.lab` có tự trở thành secret store không? **Không**.
- Có `ports` là app tự listen port 8080 không? **Không**.
- `config --quiet` có kiểm registry token hoặc signature không? **Không**.
- `LAB_HOST_PORT` làm đổi port app trong container không? **Không**; container vẫn tham chiếu port 8080 trong mapping.
- Nếu remote context được chọn thì bind path/host port thuộc máy nào? **Daemon host**, không mặc nhiên laptop.

## 20. Lab C — Backup/restore một volume **thử nghiệm**, không dùng dữ liệu production

**Mục tiêu:** phân biệt volume của Engine và việc chứng minh có thể restore. Lab tạo **ba volumes mang tên riêng** trên Engine lab được phép: một volume dữ liệu, một volume giữ bản tar, một volume phục hồi. Cả ba đều thuộc **cùng một Engine**, do đó **bài lab chưa chứng minh off-host DR**.

**Điều kiện:** chỉ chạy trên Engine lab, không chạy production; có quyền tạo volumes và chạy image `busybox:1.36` được môi trường cho phép. Trước khi chạy, kiểm không có volume trùng tên thuộc ứng dụng khác. Nếu không được phép tạo volumes, làm bài như tình huống trên giấy.

### 20.1. Kiểm tên không trùng

~~~bash
docker context show
docker volume ls
docker volume inspect preflight-lab-data-v1
docker volume inspect preflight-lab-backup-v1
docker volume inspect preflight-lab-restored-v1
~~~

Nếu `inspect` báo không tồn tại, đó là kết quả hợp lý trước lab. **Nếu một tên đã tồn tại, dừng và chọn ba tên lab khác**, không ghi đè hoặc xóa nó.

### 20.2. Tạo volumes test và một file dữ liệu giả

~~~bash
# CHỈ TRONG ENGINE LAB ĐƯỢC PHÉP.
docker volume create preflight-lab-data-v1
docker volume create preflight-lab-backup-v1

docker run --rm \
  --mount type=volume,source=preflight-lab-data-v1,target=/data \
  busybox:1.36 sh -c 'printf "release-test-data\n" > /data/check.txt'
~~~

Không có password, database, dữ liệu cá nhân hoặc đường host production trong lab này. `docker run` tạo và xóa một container tạm, **không xóa named volume**.

### 20.3. Archive dữ liệu **đã dừng ghi**

~~~bash
docker run --rm \
  --mount type=volume,source=preflight-lab-data-v1,target=/data,readonly \
  --mount type=volume,source=preflight-lab-backup-v1,target=/backup \
  busybox:1.36 sh -c 'cd /data && tar -czf /backup/data.tar.gz .'
~~~

Không có writer đang hoạt động nên file thử nghiệm nhất quán ở mức đơn giản. Đối với PostgreSQL/MySQL/Redis production đang ghi, **không dùng lệnh tar đơn giản này làm database-consistent backup**.

### 20.4. Restore sang volume **khác**, không đè dữ liệu nguồn

~~~bash
docker volume create preflight-lab-restored-v1

docker run --rm \
  --mount type=volume,source=preflight-lab-backup-v1,target=/backup,readonly \
  --mount type=volume,source=preflight-lab-restored-v1,target=/restore \
  busybox:1.36 sh -c 'cd /restore && tar -xzf /backup/data.tar.gz'
~~~

Xác minh:

~~~bash
docker run --rm \
  --mount type=volume,source=preflight-lab-restored-v1,target=/restore,readonly \
  busybox:1.36 cat /restore/check.txt
~~~

Kỳ vọng in:

~~~text
release-test-data
~~~

**Bài học chính:** có bản backup chưa đủ; phải restore được và kiểm đúng dữ liệu. Backup volume test vẫn nằm **trên cùng Engine/storage fault domain**; nếu host mất, cả backup cũng có thể mất. Production cần off-host/off-site copy, encryption, policy retention và restore rehearsal.

### 20.5. Dọn tài nguyên lab có giới hạn

Chỉ sau khi xác minh ba volume là **do chính bạn tạo**, không có container nào đang dùng và không cần giữ chứng cứ:

~~~bash
# MẪU DỌN DẸP — xác nhận rõ đúng ba tên volume lab.
docker volume rm preflight-lab-data-v1 \
  preflight-lab-backup-v1 preflight-lab-restored-v1
~~~

**Không chạy `docker volume prune` hoặc `docker compose down --volumes` để dọn lab**. Xóa volume xóa dữ liệu trong volume; trên Engine chung, luôn kiểm đúng context và scope.

## 21. Lab D — Tabletop: quyết định có được đưa release vào production?

**Tình huống:** một nhóm có image Java v2. Registry tư nhân còn truy cập được từ CI nhưng production host chưa được cấp pull token. Image tag `2.7.0` chưa pin digest. Host production gần đầy disk, còn 5 GiB. Database schema migration đổi tên cột, rollback v1 có thể fail. Named volume `db-data` tồn tại trên host staging, chưa thấy trên production. Compose bind `./config/application.yml` nhưng CLI chạy từ laptop và Engine là remote. File `.env` của nhóm có DB password thật, chưa có secret management; app chạy root vì UID non-root không ghi được log directory.

### 21.1. Đánh giá từng hợp đồng

| Gate | Bằng chứng hiện có | Quyết định hợp lý |
|---|---|---|
| Target identity | Chưa xác nhận Engine hostname/context | HOLD |
| Host capacity | 5 GiB, chưa tính layers/backup/rollback | HOLD |
| Image identity | Chỉ tag, chưa có digest/verification | HOLD |
| Registry auth | Host production chưa có pull identity | HOLD |
| Config/bind path | Source path không được kiểm trên daemon host | HOLD |
| Secret | DB password trong `.env` và workflow không được bảo vệ | HOLD/REJECT theo policy |
| Runtime UID | App chưa chạy được non-root; root dùng như workaround | HOLD |
| Data volume | Chỉ có volume staging; prod data chưa rõ | HOLD |
| DB migration | Chưa có backward-compatibility/restore plan | HOLD |
| Rollback | V1 có thể không dùng schema mới | HOLD |

**Kết luận mẫu:** không triển khai. Tạo issue/ticket cho từng owner, đừng giải quyết bằng một lệnh `compose up -d` hoặc copy password trực tiếp vào YAML.

### 21.2. Người học cần đề xuất bước sửa tối thiểu

1. Kiểm đúng Docker context và inventory production host.
2. Kiểm disk/capacity, phương án image cache/rollback.
3. Verify publisher, manifest digest/platform và supply-chain evidence.
4. Provision identity **pull-only** ở production qua credential store/runner.
5. Đưa secrets vào cơ chế được duyệt, rotate password nếu đã lộ.
6. Provision config file đúng path **daemon host** hoặc configs phù hợp.
7. Xác định DB/volume thật, backup-consistent và restore test.
8. Thiết kế migration expand–contract hoặc kế hoạch phục hồi dữ liệu.
9. Sửa permissions UID/GID/write path theo least privilege.
10. Render Compose model, thử trên staging với đúng artifact, rồi mới xem xét approval.

### 21.3. Phiếu quyết định mẫu

~~~yaml
release: payment-api-v2
target_engine_verified: false
image_digest_verified: false
registry_pull_ready: false
configuration_reviewed: false
secrets_provisioned_securely: false
volumes_and_data_verified: false
backup_restore_tested: false
migration_rollback_compatible: false
runtime_permissions_reviewed: false
business_smoke_tested: false
decision: HOLD
approver: NOT_ASSIGNED
~~~

Đây không phải policy engine thực. **Boolean do người dùng tự khai báo không thay bằng chứng xác thực** từ CI/registry/backup/PKI/owner.

## 22. Bảng lỗi preflight và hướng điều tra

| Triệu chứng | Lớp lỗi thường gặp | Hành động phù hợp |
|---|---|---|
| `Cannot connect to Docker daemon` | Context, socket, daemon service, SSH/mTLS | Xác định Engine/identity/socket thay vì chmod tùy tiện |
| `permission denied /var/run/docker.sock` | User không có quyền Engine | IAM/authorization review; không cấp rộng nhóm docker |
| `unauthorized: authentication required` khi pull | Registry credentials/scope | Pull-only token, credential helper, expiry |
| `denied: requested access` | Repository/scope không được phép | Kiểm registry path và IAM |
| `manifest unknown` | Tag/digest/reference sai hoặc artifact bị xóa | Đối chiếu release record |
| `no matching manifest for linux/arm64` | Image không hỗ trợ platform | Build/publish đúng platform; không assume emulation |
| `x509: certificate signed by unknown authority` | CA/trust chain không đúng | Quản lý CA hợp lệ, không tắt TLS |
| `no space left on device` | Disk hoặc inodes đầy | Capacity plan, xem Docker df/host disk, không prune bừa |
| `bind: address already in use` | Host port conflict | Kiểm process/port/ingress, chọn port theo policy |
| `bind source path does not exist` | Bind mount source thiếu ở daemon host | Provision đúng path/owner, không tự tạo thư mục rỗng |
| `permission denied` trên volume | UID/GID/ACL/SELinux/readonly | Review ownership và write paths |
| File config chỉ có trên laptop | Remote Engine bind semantics | Provision host path hoặc dùng configs/secrets phù hợp |
| `compose config` PASS nhưng app crash | Parser không kiểm runtime logic | Logs, health, resource limits, secrets, DB |
| `OOMKilled` / exit 137 | Memory/limit/native JVM/host pressure | Metrics, heap/native sizing, limits/capacity |
| Container healthy nhưng client fail | Ingress/DNS/bind/port/proxy | Probe theo đúng client path |
| DB rỗng sau recreate | Volume name/path/Engine khác | Dừng ghi, kiểm inventory/restore; không migrate bừa |
| Migration fail nửa chừng | Schema incompatibility/lock/transaction | DBA runbook, stop rollout, backup evidence |
| Rollback image cũ không chạy | DB/config/secret version không còn phù hợp | Schema/config recovery plan, không chỉ đổi image |
| Pull được nhưng container không start | Runtime UID, mounts, secrets, command | Inspect/logs đúng artifact |
| Private registry outage | Network/availability/retention/rate limit | Approved mirror/cache, không bỏ verification |

**Đừng khắc phục lỗi đầu tiên bằng cách nới quyền root/privileged hoặc xóa volumes.** Ghi rõ nguyên nhân, thay một thành phần, kiểm lại đường nghiệp vụ và giữ khả năng quay lại.

## 23. Checklist chuẩn bị triển khai sẵn để áp dụng

### 23.1. Host và Engine

- [ ] Docker context/host identity chính xác, có người chịu trách nhiệm.
- [ ] OS/architecture/Engine/Compose phù hợp và còn trong support matrix.
- [ ] Disk/inodes/CPU/RAM/PIDs đủ cho release mới, release cũ và backup.
- [ ] Docker data-root, logs/rotation và VM quotas được kiểm.
- [ ] Firewall/VPN/SSH/mTLS/TLS/DNS/clock có điều kiện hoạt động.
- [ ] Cổng publish/ingress/reverse proxy không conflict và không mở ngoài phạm vi.
- [ ] Có host access khôi phục ngoài băng khi Docker daemon hoặc mạng lỗi.

### 23.2. Image và registry

- [ ] Registry/publisher/repository được tin cậy và xác minh danh tính.
- [ ] Full image digest và OS/platform được ghi trong release record.
- [ ] Image đã test/scan, provenance/signature/SBOM/CVE/license theo policy.
- [ ] Registry TLS/DNS/egress đạt, token pull-only có scope/expiry phù hợp.
- [ ] Có thể pull **digest rollback** qua registry/mirror được phê duyệt.
- [ ] CI không rebuild production artifact ngoài quy trình promotion.

### 23.3. Cấu hình/secrets và quyền

- [ ] Compose files/project/profiles/`--env-file` đúng với deploy dự kiến.
- [ ] `docker compose config --quiet` và image/volume/service list hợp lệ.
- [ ] Từng env/config value có source, owner, revision và quy tắc precedence rõ.
- [ ] Password/token/private keys không nằm trong image/Git/log/CLI arguments.
- [ ] Secrets được provision/rotate đúng environment và app đọc đúng file/path.
- [ ] Runtime UID/GID, capabilities, read-only/tmpfs và mounts đã test.
- [ ] Không cấp `privileged`, Docker socket, host network/PID hay host mounts ngoài nhu cầu.
- [ ] Identity deploy, registry pull, secret provider, DB admin có scope/audit khác nhau.

### 23.4. Dữ liệu và phục hồi

- [ ] Volume/bind mount đúng Engine, path, driver, owner, loại dữ liệu và không rỗng nhầm.
- [ ] Data retention, backups và restore rehearsal có bằng chứng.
- [ ] RPO/RTO khả thi theo data size và phương thức backup.
- [ ] Migration/schema compatibility và kế hoạch rollback/repair được phê duyệt.
- [ ] Image digest/config/secrets/ingress versions cũ còn có thể phục hồi.
- [ ] Dự phòng capacity cho rollback/blue-green nếu chiến lược cần.
- [ ] Có stop conditions, người phê duyệt rollback và thời điểm escalation.

### 23.5. Kiểm sau release

- [ ] Actual running image/container đúng release artifact đã phê duyệt.
- [ ] Health/readiness và request nghiệp vụ từ client thật đạt.
- [ ] Database và volume được đọc/ghi đúng, không có mất/bất nhất dữ liệu.
- [ ] TLS/DNS/network/ingress và auth hoạt động đúng scope.
- [ ] Logs/metrics/alerts hoạt động, không rò rỉ secrets.
- [ ] Backup và rollback vẫn khả dụng sau thay đổi.
- [ ] Hồ sơ release ghi digest, target, config revision, data state và approvers.

**Quy tắc:** Một gate bắt buộc còn `UNKNOWN` không phải `PASS`. Chuyển trạng thái thành HOLD/REJECT theo policy, không “cho chạy thử” trên production như cách thay thế preflight.

## 24. Bài tập tổng hợp và câu hỏi tự đánh giá

**Bối cảnh:** một ứng dụng Spring Boot chạy trên Docker Engine remote bằng Compose. Team muốn release v3, đổi database schema và chuyển config sang secrets. Docker host Linux/ARM64, trong khi CI chỉ build image AMD64; registry private và chỉ CI có push token. Host còn 6 GiB disk; image v3 mới lớn 3 GiB, image v2 cần giữ để rollback, DB backup tạm 4 GiB. Compose file dùng `./config/application.yml` bind mount, secret được để ở `.env`, container chạy root để ghi `/var/log/app`. Database là named volume trên host cũ, chưa có restore test; RPO mục tiêu 15 phút, RTO mục tiêu 1 giờ. Team muốn chạy ngay `docker compose up -d` vì deadline.

### 24.1. Bài tập theo chuỗi bằng chứng

| Bước | Người học phải giải quyết | Vì sao quan trọng |
|---|---|---|
| 1 | Kiểm target Engine/arch | ARM64 cần artifact phù hợp |
| 2 | Kiểm manifest index và digest | Không dùng AMD64 tag sai |
| 3 | Đánh giá disk cho v2+v3+backup | Không có đủ buffer |
| 4 | Provision registry pull-only token | Không dùng CI push token cho runtime |
| 5 | Render đúng Compose files/env | Tìm biến thiếu và host port |
| 6 | Provision config trên daemon host | `./config` laptop có thể không tồn tại remote |
| 7 | Đưa password khỏi `.env` lộ | Rotation và secret manager |
| 8 | Kiểm UID/GID và writable dirs | Không dùng root làm workaround chung |
| 9 | Inventory named volume/driver | Dữ liệu không tự chuyển host |
| 10 | Chọn DB-consistent backup và restore | Tar DB live có thể hỏng |
| 11 | Kiểm RPO/RTO 15m/1h | Phương thức backup/restore phải đáp ứng |
| 12 | Thiết kế schema expand–migrate–contract | V2 và v3 còn có thể rollback |
| 13 | Đề xuất ingress/TLS/ports | Không mở public cổng bất kỳ |
| 14 | Ghi stop conditions và approvers | Không release bằng cảm tính |
| 15 | Lập phương án rollback/DR | Không chỉ thay image tag |
| 16 | Chứng minh post-deploy health/data | Up khác business ready |

### 24.2. Đáp án định hướng

Cần **HOLD** release cho tới khi có image ARM64 đúng digest, đủ disk, secret/registry IAM và data/restore plan. Cấp quyền và đường dẫn **đúng host**, không mở Docker API/plaintext hoặc dùng root/privileged để che lỗi. Backup database phải nhất quán và có bằng chứng đáp ứng RPO/RTO; migration không được phá rollback v2 nếu chưa có kế hoạch data restore.

### 24.3. Câu hỏi nhanh

- **Image chạy trên laptop có chắc chạy trên host ARM64?** Không; phải kiểm platform.
- **`docker compose config --quiet` có kiểm registry token không?** Không.
- **Dockerfile `EXPOSE 8080` có publish port không?** Không.
- **Tag `latest` có là artifact identity đáng tin không?** Không; có thể mutable.
- **Digest có thay signature/provenance/CVE review không?** Không.
- **Có private registry thì mọi image đã an toàn chưa?** Chưa.
- **CI push token có nên đưa sang production deployer?** Không; cần pull-only credential phù hợp.
- **`.env` có tự vào container không?** Không; Compose interpolation và runtime env khác nhau.
- **Service-level `env_file` có đồng nghĩa secret encryption không?** Không.
- **`docker compose config` có thể làm lộ env values không?** Có; cần tránh log nhạy cảm.
- **Compose local secret có tự giống Swarm encrypted secret không?** Không.
- **Bind path ở remote Docker Engine thuộc laptop hay daemon host?** Daemon host.
- **Named volume cùng tên trên hai hosts có cùng dữ liệu không?** Không bảo đảm.
- **`external: true` có tạo backup tự động không?** Không.
- **Root trong container có phải cách sửa permission tốt nhất không?** Không.
- **Quyền Docker socket rootful có thường rất cao không?** Có.
- **Cgroup limit có tăng RAM host không?** Không.
- **Tar DB volume khi đang ghi có đảm bảo consistency không?** Không.
- **Có backup file thì đã đáp ứng RTO chưa?** Chưa; phải restore test.
- **Rollback image có tự undo schema migration không?** Không.
- **`docker compose restart` có áp dụng env/ports mới như recreate không?** Không.
- **`docker compose down --volumes` có an toàn cho DB volume không?** Không nên dùng trong rollback thường ngày.
- **Host publish `127.0.0.1` có cho Internet truy cập theo mặc định không?** Không theo mục tiêu loopback-only.
- **Healthcheck healthy có thay end-to-end test không?** Không.
- **Khi gate bắt buộc UNKNOWN, nên làm gì?** HOLD/REJECT theo policy, không mặc định PASS.
- **Tài liệu phục hồi cần gì ngoài image digest cũ?** Config, secrets, schema/data backup, access/ingress và owner.
- **Khi nào coi deployment thành công?** Khi đúng artifact chạy trên đúng Engine, ứng dụng/DB/network phục vụ yêu cầu và có rollback/monitoring.

**Kết luận:** **Chuẩn bị máy đích, registry, cấu hình, dữ liệu và quyền truy cập là một chuỗi kiểm soát có bằng chứng trước khi tạo container**, không phải vài dòng `docker compose up`. Host phải đủ tài nguyên/đúng kiến trúc, Engine đúng identity, image được pin digest và truy xuất từ registry có trust/IAM, config/secrets có nguồn/phiên bản và quyền tối thiểu, volumes/DB có backup nhất quán và kế hoạch migration/restore. Một release chỉ sẵn sàng khi các gate bắt buộc đạt, deployment có giới hạn tác động, và rollback/DR đã được chuẩn bị cho **cả artifact lẫn dữ liệu**.

## Tài liệu tham khảo chính thức

- [Docker Docs — Docker Engine overview](https://docs.docker.com/engine/): kiến trúc daemon và vận hành Docker Engine.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): chọn và kiểm đúng Engine local/remote.
- [Docker Docs — Docker Compose production](https://docs.docker.com/compose/how-tos/production/): triển khai Compose cho môi trường production.
- [Docker Docs — Compose config CLI](https://docs.docker.com/reference/cli/docker/compose/config/): parse/merge/interpolation và kiểm model cuối.
- [Docker Docs — Compose environment interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): `.env`, `--env-file` và precedence.
- [Docker Docs — Set environment variables](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/): service `env_file` và runtime environment.
- [Docker Docs — Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/): khai báo và tiêu thụ secrets qua Compose.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): persistence, volume lifecycle và backup/restore.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): đường dẫn daemon host và quyền file.
- [Docker Docs — Docker login](https://docs.docker.com/reference/cli/docker/login/): registry auth, credential helpers và keychain.
- [Docker Docs — Build attestations](https://docs.docker.com/build/metadata/attestations/): provenance/SBOM trong chuỗi build.
- [Docker Docs — Security](https://docs.docker.com/engine/security/): quyền quản trị daemon và runtime boundaries.
- [Docker Docs — Runtime resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): memory/CPU/cgroups, OOM và giới hạn.
- [Docker Docs — Networking and published ports](https://docs.docker.com/engine/network/): network topology và ingress.
- [NIST SP 800-218 — Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final): kiểm soát SDLC và artifact provenance.

Docker Engine, Docker Desktop, Docker Compose, Buildx, registry và storage drivers thay đổi theo phiên bản và môi trường. Khi áp dụng thật, **đối chiếu tài liệu đúng phiên bản, dùng inventory/credential/approval của tổ chức và diễn tập khôi phục trên môi trường cách ly**; không lấy một lệnh `config` thành công hoặc container `Up` làm bằng chứng duy nhất rằng deployment an toàn và có thể phục hồi.
