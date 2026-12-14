# Rà soát cấu hình Docker Compose trước khi triển khai

> **Chương:** Cấu hình runtime  
> **Mô-đun:** DEVSECOPS_CONTAINER_SECURITY  
> **Đối tượng:** Developer, DevOps, DevSecOps, platform/SRE, người kiểm duyệt thay đổi cấu hình container.  
> **Phạm vi:** Đánh giá các file Compose và cấu hình đã hợp nhất trước khi triển khai Docker Compose; liên kết các quyết định với image/SBOM, registry, secrets, host, runtime monitoring và ứng phó sự cố.

Docker Compose giúp mô tả nhiều service, mạng, volume và secret bằng YAML. Cấu hình này không đơn thuần là “cách chạy ứng dụng”: nó còn xác định container có quyền gì, bind vào cổng nào, thấy đường dẫn nào trên host, sử dụng credential ra sao và có thể làm cạn tài nguyên host không. Một thay đổi chỉ vài dòng trong Compose có thể làm rộng bề mặt tấn công hơn nhiều so với sửa code ứng dụng.

**Thông điệp cốt lõi:** Hãy review cả **file nguồn**, **bộ biến môi trường**, **các file override/profile**, **cấu hình Compose cuối cùng** và **môi trường Docker host thực tế**. Kiểm tra cú pháp thành công không chứng minh workload đã an toàn.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích ranh giới trách nhiệm giữa Compose file, Docker Engine, container image, Linux kernel/host, registry và hạ tầng mạng.
2. Xác định cấu hình **thực sự sẽ được triển khai** khi dùng nhiều file `-f`, profiles, biến môi trường và mặc định của Compose.
3. Phát hiện rủi ro nghiêm trọng: `privileged`, `network_mode: host`, `pid: host`, mount Docker socket, bind mount host rộng, chạy root, `cap_add` vượt mức, tắt seccomp/AppArmor/SELinux và công khai port ngoài ý muốn.
4. Đề xuất cấu hình non-root, `cap_drop`, `security_opt`, `read_only`, tmpfs, volume/bind mount theo nhu cầu và permission rõ ràng.
5. Review việc cấp secrets/config/env để tránh token nằm trong YAML, repository, output `docker compose config` hoặc container image.
6. Thiết kế network segmentation, giới hạn ingress/egress, healthcheck, restart policy, resource limits và logging an toàn.
7. Kiểm tra image digest, registry provenance, `build` context và rủi ro của tag thay đổi.
8. Thực hành review trên một Compose file **giả định**, phân loại rủi ro, tạo bản sửa có căn cứ và thực hiện validation **không khởi chạy workload**.
9. Xây bộ gate CI/CD, checklist phê duyệt, bằng chứng triển khai và runbook xử lý ngoại lệ/bất thường.

## 1. Threat model: Compose có thể mở những ranh giới bảo mật nào?

### 1.1. Phân tách thành phần

```mermaid
flowchart LR
  S["Source repo / Compose YAML"] --> M["Compose merge + interpolation"]
  ENV["Environment / profiles / overrides"] --> M
  M --> E["Docker Engine / runtime"]
  IMG["Registry image by digest"] --> E
  E --> C["App container"]
  E --> N["Container networks + ports"]
  E --> V["Host paths + volumes"]
  HOST["Kernel / daemon / host policy"] --> E
  C --> LOG["Logs / telemetry / response"]
```

**Tài sản cần bảo vệ:**

- Registry credentials, database passwords, API keys và signing identities.
- Source code, package caches, host filesystem và Docker daemon API.
- Production/customer data trên volumes, database và logs.
- Mạng nội bộ, backend databases và cloud metadata/host services.
- CPU/RAM/PIDs/disk/inodes và tính sẵn sàng của host.
- Tính toàn vẹn image/SBOM/signature và cấu hình triển khai.

**Đối thủ hoặc điều kiện lỗi:**

- Kẻ tấn công có khả năng thực thi mã trong một container sau khi khai thác app.
- Một dependency hoặc image bị thay đổi độc hại.
- Người có quyền sửa Compose file hoặc environment override nhưng không có quyền quản trị host.
- CI runner bị compromise hoặc thiếu phân tách trust domain.
- Sai cấu hình vô ý: mở port ra Internet, mount secrets hoặc chạy privileged.

Một Compose file là **đầu vào được Docker Engine thực thi**. Nếu actor được phép chạy `docker compose up` trên Docker daemon rootful với quyền cao, actor ấy có thể có khả năng điều khiển host đáng kể, kể cả khi một số service trong file có cài `user`. Không thể dùng review Compose để thay thế kiểm soát quyền truy cập Docker socket, patch kernel hoặc hardening host.

### 1.2. Các vùng cần review

| Vùng | Câu hỏi chính | Ví dụ rủi ro |
|---|---|---|
| Image/build | Có đúng artifact được duyệt không? | Tag `latest` bị thay đổi, build context chứa secret |
| Identity/privileges | Process chạy với UID/capabilities nào? | `privileged: true`, root, `SYS_ADMIN` |
| Host integration | Container có thấy host path/device/socket nào? | Bind `/:/host`, `docker.sock` |
| Network | Ai truy cập service, service kết nối được tới đâu? | `ports: ["5432:5432"]` phơi DB |
| Secrets | Credential ở đâu và được cấp ra sao? | Token trong `environment` hoặc Git |
| Availability | Một service có thể chiếm hết CPU/RAM/PIDs/disk? | Không giới hạn tài nguyên, logs không rotate |
| Lifecycle | Service có sẵn sàng, restart và shutdown đúng không? | Nhầm `depends_on` với health |
| Change control | Override/profiles nào được dùng ở production? | Prod override bật debug/host port |
| Verification | Phát hành và runtime có khớp review không? | CI validate A nhưng host chạy file B |

### 1.3. Compose khác Kubernetes và Swarm

Compose là công cụ mô tả/vận hành multi-container, không phải Kubernetes admission controller và không tự cho tất cả bảo đảm của scheduler/orchestrator. Một số khóa từ phần `deploy` chịu ảnh hưởng của implementation và cách chạy. Không lấy policy của Kubernetes như `securityContext` hoặc `PodSecurity` gán nguyên sang Compose; cần kiểm tra các field Compose và Docker Engine thực.

Một số Compose implementations có thể diễn giải khác nhau các thuộc tính resource/deploy, networking hoặc secrets. Hãy cố định version Docker Compose plugin/Engine trong evidence và kiểm tra cơ chế **đã được triển khai** chứ không chỉ dựa vào ví dụ YAML.

### 1.4. Reviewer không nên làm gì?

- Không chạy `docker compose up` hoặc `down -v` trên môi trường lạ chỉ để review.
- Không dùng `docker system prune` hay xóa volume để “dọn trước khi test”.
- Không trích xuất production secrets nhằm in `docker compose config` ra ticket.
- Không ngắt mạng hoặc thay permission trên production host để chứng minh một cảnh báo.
- Không tự giả định default Compose hay Docker Desktop giống Linux production Engine.

## 2. Hiểu đúng file Compose sẽ được áp dụng

### 2.1. Compose Specification và các file

File chính thường tên `compose.yaml` hoặc `docker-compose.yml`. Một triển khai có thể dùng nhiều file:

```bash
docker compose -f compose.yaml -f compose.production.yaml config --quiet
```

Đây là lệnh **kiểm tra/chuẩn hóa cấu hình**, không tạo container. `--quiet` tránh in resolved config ra stdout, phù hợp khi có biến môi trường nhạy cảm, nhưng **không biến thao tác đó thành secret-safe tuyệt đối**: Compose vẫn có thể đọc các file/biến cấu hình trên máy. Chỉ chạy trong workspace đã được cấp quyền và không bật shell tracing.

Một triển khai thực có thể thêm:

- `--env-file path` để cung cấp biến cho interpolation.
- `--profile profile-name` để bật các service thuộc profile.
- Các file override, ví dụ `compose.local.yaml`, `compose.production.yaml`.
- Environment của shell/CI runner.
- Project name, working directory, context Docker Engine.

Review một file đơn lẻ chưa đủ nếu command triển khai dùng các nguồn còn lại.

### 2.2. Merge và override có thể làm thay đổi ý nghĩa

Ví dụ hai file:

```yaml
# compose.yaml — chỉ minh họa ý tưởng
services:
  api:
    image: registry.example.invalid/team/api:reviewed
    read_only: true
    ports:
      - "127.0.0.1:8080:8080"
```

```yaml
# compose.production.yaml — thay đổi cần review
services:
  api:
    read_only: false
    ports:
      - "0.0.0.0:8080:8080"
```

**Không được mặc định** rằng danh sách `ports` của file thứ hai luôn thay thế hoàn toàn file đầu, hoặc kết quả chỉ có một binding. Quy tắc merge của Compose có cơ chế đặc biệt đối với một số lists/unique resources và phụ thuộc cú pháp/version. Xem **resolved config** mới biết cuối cùng có bao nhiêu port bindings. Nếu lỡ giữ cả binding local và public, service vẫn có thể phơi ngoài ý muốn.

### 2.3. Biến môi trường và interpolation

Ví dụ:

```yaml
services:
  api:
    image: "registry.example.invalid/team/api:${IMAGE_TAG:?IMAGE_TAG_REQUIRED}"
    ports:
      - "${BIND_IP:-127.0.0.1}:8080:8080"
```

Biến `IMAGE_TAG` hoặc `BIND_IP` có thể đến từ shell/CI/`--env-file` theo quy tắc interpolation. Nếu đặt `BIND_IP=0.0.0.0` trong production, cùng file gốc sẽ cho network exposure khác. Cú pháp `:?` khiến Compose báo lỗi khi biến không có/để rỗng; điều này chỉ đảm bảo sự hiện diện, không xác minh giá trị an toàn.

**Phân biệt:**

- `.env` / `--env-file` thường cung cấp biến để Compose **interpolate**.
- `env_file:` dưới service cung cấp biến **vào môi trường container**.
- `environment:` trong service cung cấp/ghi đè biến cho container theo thứ tự ưu tiên.
- `secrets:` là cơ chế mount/file secret khác với biến môi trường.

Không coi `.env` là kho secret an toàn chỉ vì tên file bắt đầu bằng dấu chấm. Nó có thể chứa plaintext. Cũng không assume mọi biến trong `.env` đều được tự động đưa vào container: phải xem cách file và service reference thực sự dùng.

### 2.4. Profiles tạo nhiều cấu hình có hiệu lực

```yaml
services:
  api:
    image: registry.example.invalid/team/api:reviewed
  debug:
    image: registry.example.invalid/team/debug:lab
    profiles: ["debug"]
    privileged: true
```

Profile `debug` có thể không chạy trong chế độ mặc định, nhưng được bật khi ai đó dùng `--profile debug` hoặc môi trường cấu hình profile tương ứng. Reviewer phải kiểm tra **tất cả đường triển khai được cho phép**, không chỉ một lệnh mặc định. Một debug profile có quyền cao trong cùng file production là rủi ro quản trị cấu hình ngay cả khi thường không bật.

### 2.5. Quy trình xác định resolved configuration

1. Ghi chính xác CLI version, Engine/context, project directory và lệnh deploy từ pipeline.
2. Liệt kê các file `-f` theo đúng thứ tự.
3. Xác định `--env-file`, shell environment và mọi giá trị interpolation bắt buộc.
4. Liệt kê profiles được phép ở staging/production.
5. Chạy `docker compose ... config --quiet` trong môi trường kiểm thử đã cấp quyền; sửa lỗi parse/validate.
6. Nếu cần review chính xác resolved output, xuất cấu hình vào file tạm **được bảo vệ quyền**, **không đẩy lên Git/ticket/log** và xóa theo policy.
7. Đối chiếu resolved services, port bindings, volume mounts, runtime flags, image references, secrets và resource limits với checklist.
8. Chốt checksum/evidence cho các source files và deployment invocation; kiểm tra CI thực chạy đúng combination đó.

### 2.6. Cách xử lý cấu hình có secret khi review

Lệnh `docker compose config` thông thường có thể render nội dung `environment`/`env_file` đã được resolve và đường dẫn/metadata secrets. Vì vậy:

- Trong pull request có thể dùng placeholder/dummy environment an toàn để validate syntax/shape.
- Production secret values không được in trong console hoặc pipeline artifacts chỉ để thực hiện review.
- Dùng secret scanning cho source YAML/`env_file` và Docker build context.
- Không chụp màn hình resolved config chứa credential.
- Nếu phải giữ resolved evidence, áp redaction có kiểm chứng và phân quyền/truy cập có thời hạn.

## 3. Bảng review nhanh: phát hiện rủi ro nghiêm trọng trước

Ưu tiên các cấu hình sau trước khi xem style/format:

| Mẫu Compose | Rủi ro | Hướng review |
|---|---|---|
| `privileged: true` | Mở rộng thiết bị/capabilities, có thể phá isolation | Mặc định không chấp nhận, yêu cầu exception có căn cứ rất mạnh |
| `pid: host`, `ipc: host` | Truy cập namespace host | Loại bỏ nếu không có nhu cầu đặc biệt được duyệt |
| `network_mode: host` | Bỏ qua network namespace thông thường, port isolation khác đi | Kiểm tra lý do và host firewall; ưu tiên network riêng |
| Mount `/var/run/docker.sock` | Container có thể điều khiển daemon và host | Không mount; dùng remote API/proxy có ACL chặt nếu thực sự cần |
| Mount `/:/host`, `/etc`, `/root` | Expose sensitive host paths | Thu hẹp/sử dụng volumes; kiểm tra read-only và path owner |
| `cap_add: [SYS_ADMIN]` | Khả năng đặc quyền rộng | Bỏ; nếu cần capability, chứng minh từng capability |
| `security_opt: [seccomp=unconfined]` | Vô hiệu hóa lớp lọc syscall | Giữ default/seccomp profile được kiểm duyệt |
| `security_opt: [apparmor=unconfined]` | Giảm LSM isolation | Giữ profile chính sách thích hợp |
| `user: "0"` hoặc không khai báo | Process có thể chạy root theo image default | Xác minh image USER, ưu tiên UID/GID không root |
| Bind host port `"8080:8080"` | Có thể lắng nghe mọi interface trên host | Xác định có cần public không, bind localhost khi phù hợp |
| DB port `"5432:5432"` | Phơi database ra host/network | Bỏ `ports`; dùng network internal nếu hợp lý |
| Credential trong `environment` | Có thể lộ qua config/inspect/log | Secret store/Compose secrets hoặc workload identity |
| `image: ...:latest` | Artifact có thể thay đổi không kiểm soát | Pin digest/approved immutable artifact |
| `read_only: false` và mount RW rộng | Ransomware/data tamper/persistence | Rootfs read-only; chỉ cấp writable paths cần thiết |
| Không có resource limits | Một container có thể làm cạn CPU/RAM/PIDs | Thêm limits và kiểm chứng trên Engine/Compose version |
| `logging` không có retention | Disk/inodes có thể đầy | Config log driver/rotation đúng engine |

**Điểm quyết định:** Một file không chứa các chuỗi nguy hiểm vẫn có thể không an toàn. Ví dụ image default `USER root`, một bind mount thông qua env variable hoặc Docker daemon có cấu hình yếu có thể tạo rủi ro tương đương. Phải review **resolved config và image metadata**, không chỉ tìm keywords.

## 4. Identity, Linux capabilities và isolation

### 4.1. USER trong image khác user tại runtime

- `USER` trong Dockerfile đặt user mặc định của image.
- `user: "10001:10001"` trong Compose yêu cầu runtime khởi chạy process với UID/GID đó, nếu image/entrypoint hỗ trợ.
- `user: "0"` hoặc `root` có thể ghi đè lựa chọn không root trong image.
- UID 10001 bên trong container có thể được ánh xạ ra host khác tùy user namespaces/rootless Engine.

Ví dụ:

```yaml
services:
  api:
    image: registry.example.invalid/team/api@sha256:REPLACE_WITH_VALID_DIGEST
    user: "10001:10001"
```

UID/GID là ví dụ; phải kiểm tra file ownership, CA trust, temp dirs, socket, database connectivity và app behavior. **Non-root trong container không đồng nghĩa Docker Engine rootless**; hai lớp kiểm soát có vai trò riêng.

### 4.2. Linux capabilities

Root trong container thường có tập capabilities hạn chế hơn host root, nhưng vẫn có thể gây rủi ro nếu service hoặc mounts bị lạm dụng. Ưu tiên bỏ tất cả và chỉ cấp lại capability thực sự cần:

```yaml
services:
  api:
    cap_drop:
      - ALL
    # cap_add: ["NET_BIND_SERVICE"] # Chỉ cân nhắc nếu buộc phải bind cổng thấp.
```

Để đơn giản, app nên lắng nghe cổng cao như 8080/8443, tránh nhu cầu `NET_BIND_SERVICE`. `cap_drop: [ALL]` cần được kiểm thử tương thích với image/entrypoint. Không tự thêm `SYS_ADMIN`/`NET_ADMIN` chỉ vì một startup error chưa được phân tích.

### 4.3. Ngăn tăng đặc quyền qua exec

```yaml
services:
  api:
    security_opt:
      - no-new-privileges:true
```

Control `no-new-privileges` giúp hạn chế tiến trình giành thêm quyền qua exec/setuid theo cơ chế Linux. Nó **không** thay thế non-root, capability minimization, seccomp, AppArmor/SELinux, user namespaces hoặc patch kernel.

### 4.4. Seccomp, AppArmor, SELinux

| Control | Vai trò | Lỗi review thường gặp |
|---|---|---|
| Seccomp | Giới hạn syscall | Tắt bằng `seccomp=unconfined` để app chạy |
| AppArmor | Chính sách truy cập process/file/network theo profile | Dùng `apparmor=unconfined` ở production |
| SELinux | Mandatory access control và labeling | Tắt label globally hoặc bỏ qua volume relabel |
| Capabilities | Chia nhỏ quyền root | Thêm `SYS_ADMIN` vì “permission denied” |
| User namespaces/rootless | Giảm quyền ánh xạ giữa container và host | Tưởng `user: 10001` đã bật rootless daemon |

Hãy giữ các profile mặc định được host quản lý, dùng profile cụ thể đã review nếu cần, và kiểm tra kernel/distro support. Với bind mounts trên SELinux host, syntax `:z`/`:Z` có thể ảnh hưởng relabel; cần cân nhắc kỹ vì sửa label host ngoài ý muốn là rủi ro. Không dùng `privileged` làm biện pháp “fix permission” chung.

### 4.5. Các chế độ host namespace cần xem như exception

```yaml
# MẪU KHÔNG ĐƯỢC KHUYẾN NGHỊ CHO APP THÔNG THƯỜNG
services:
  probe:
    network_mode: host
    pid: host
    ipc: host
    privileged: true
```

Mỗi field có rủi ro riêng. Nếu có agent giám sát host cần namespace đặc biệt, hãy tách thành deployment chuyên biệt với review độc lập, image/signer tin cậy, permissions tối thiểu và giám sát audit. Không đưa agent đặc quyền vào Compose ứng dụng chỉ để tiện vận hành.

### 4.6. User namespaces, Docker socket và daemon

Nếu Compose client có thể điều khiển Docker daemon rootful qua local/remote socket, việc chạy một service non-root không giới hạn quyền của **chính client** lên daemon. Bind Docker socket vào container cũng cho phép code bên trong gọi API daemon; **mount socket ở chế độ `:ro` không biến Docker API thành read-only**. Quyền đọc/ghi socket API phụ thuộc daemon/authorization.

Chỉ dùng cơ chế điều khiển Docker trong container khi có kiến trúc proxy/authorization và threat model được phê duyệt, không cấp mặc định cho app/service thông thường.

## 5. Filesystem, bind mounts, volumes và thiết bị host

### 5.1. Bốn kiểu dữ liệu cần phân biệt

| Kiểu | Vai trò | Điểm cần review |
|---|---|---|
| Image filesystem | Artifact từ image layers, mặc định có writable container layer | Không chứa secrets/cache không cần, có thể chạy rootfs read-only |
| Named volume | Data do Docker quản lý, vòng đời độc lập với container | Ownership, backup, retention, encryption, phân quyền |
| Bind mount | Ánh xạ đường dẫn host vào container | Host path, SELinux/AppArmor, đọc/ghi, path traversal, symlink |
| tmpfs | Dữ liệu tạm trong memory-backed filesystem | Size, mode, owner, memory pressure, mất khi container dừng |

Một root filesystem chỉ đọc **không** tự làm named volume/bind mount trở thành chỉ đọc. Mỗi mount phải có permission và scope riêng; secret/data được mount từ host vẫn có thể lộ nếu container có quyền đọc.

### 5.2. Các mount cần chặn hoặc escalate

```yaml
# CẤU HÌNH XẤU, CHỈ DÙNG ĐỂ REVIEW — KHÔNG DEPLOY.
services:
  api:
    volumes:
      - "/:/host"
      - "/var/run/docker.sock:/var/run/docker.sock"
      - "/etc:/host-etc:rw"
```

Rủi ro:

- Mount `/:/host` cho container thấy nhiều tài nguyên host, có thể dẫn tới data theft/tampering.
- Docker socket thường cho quyền điều khiển daemon; kể cả ghi `:ro`, client vẫn có thể gọi các API thao tác qua Unix socket nếu daemon cho phép.
- Mount `/etc`/`/root`/`/home` có thể lộ credential, host configs hoặc SSH keys.
- Bind mount relative path có thể trỏ tới nơi khác sau khi thay working directory/CI checkout; cần resolve tuyệt đối trước review.
- Mount named volume shared giữa nhiều services có thể tạo đường truyền dữ liệu và tăng blast radius.

### 5.3. Chọn mount hẹp, read-only khi có thể

```yaml
services:
  api:
    read_only: true
    volumes:
      - type: bind
        source: ./config/public
        target: /app/config
        read_only: true
      - type: volume
        source: api-data
        target: /var/lib/api
    tmpfs:
      - /tmp:size=33554432,mode=1777
volumes:
  api-data:
```

Ví dụ này chỉ minh họa, cần kiểm tra:

- `./config/public` đã resolve đúng directory và không chứa secrets/symlink ngoài scope.
- Container process có UID/GID phù hợp để đọc file cấu hình và ghi volume.
- `/tmp` cần bao nhiêu dung lượng, có bắt buộc mode 1777 không, có phù hợp mount options không.
- `api-data` có owner, retention, backup và cleanup policy.
- Chỉ volume thật sự cần ghi mới được ghi; ưu tiên tách upload/business data sang storage có durability.

Hành vi parsing và option tmpfs phụ thuộc Compose/Engine version; xem cấu hình đã resolve và test thực tế trong môi trường lab.

### 5.4. Root filesystem read-only

```yaml
services:
  api:
    read_only: true
    tmpfs:
      - /tmp:size=33554432
    cap_drop: [ALL]
```

Khi bật `read_only`:

1. Xác định tất cả đường dẫn ứng dụng cần ghi: `/tmp`, cache, uploads, PID files, Unix sockets, logs.
2. Chuyển logs sang stdout/stderr, cache/temp sang volume/tmpfs có quota.
3. Chỉ cấp writable mount cho dữ liệu được phép.
4. Chạy smoke tests, startup, graceful shutdown, healthcheck và đường lỗi.
5. Xác minh service không “tự sửa” bằng quyền root/privileged.

Nếu app không chạy vì cần ghi `/var/cache/app`, không nên tắt `read_only` toàn bộ ngay; có thể cấp mount riêng và kiểm tra permission. Rootfs read-only không ngăn sửa nội dung trên RW volume hoặc gửi dữ liệu ra network.

### 5.5. Short syntax và long syntax

Ví dụ tương đương về ý định (kiểm chứng theo Compose version):

```yaml
services:
  api:
    volumes:
      - "./config/public:/app/config:ro"
      - type: bind
        source: ./certs/public-ca
        target: /etc/ssl/certs/custom
        read_only: true
```

Short syntax dễ viết nhưng có thể che các chi tiết như tạo source path khi không tồn tại. Long syntax cho phép mô tả bind mount options rõ hơn trong Compose implementation. Reviewer nên xem resolved source path, quyền, symlink, tồn tại thực và điều kiện tạo thư mục; không chấp nhận bind mount chỉ vì path “trông an toàn”.

### 5.6. Mount secrets và cấu hình

Không để file `.env` chứa database password được mount vào web root hoặc source directory. Nếu cần cấu hình không nhạy cảm, dùng `configs` hoặc bind `:ro` với file được review. Với secret, ưu tiên secret manager/Compose secrets, xem kỹ vòng đời và permissions trên host.

**Điểm khó:** Compose standalone dùng secret dựa trên file local thường không có những bảo đảm lưu trữ/phân phối như secret manager hoặc Kubernetes encrypted Secret. Dữ liệu nguồn vẫn có thể là plaintext trên host và người có quyền Docker daemon có thể truy cập. Chọn mechanism theo deployment architecture.

### 5.7. Devices, GPUs và runtime socket khác

Mọi mục `devices`, `device_cgroup_rules`, `gpus` hoặc mount các socket host như Podman/Docker/containerd, DBus, kubelet hay cloud agent cần review riêng. Một container có device access có thể vượt ra ngoài phạm vi ứng dụng thông thường.

Không tự cấp device/capability để tăng hiệu năng khi chưa có nhu cầu thực và audit. Nếu cần GPU/accelerator, tham khảo driver/plugin và security guidance của nền tảng, chỉ ánh xạ device/capability tối thiểu.

### 5.8. Named volumes không tự có backup

`docker compose down -v` có thể **xóa named volumes** do project quản lý (tùy định nghĩa và ngữ cảnh). Không đưa lệnh này vào runbook “dọn lab” chung của production. Một chiến lược an toàn cần:

- Volume inventory, classification (cache, temporary, durable business data).
- Backup, retention, restore testing.
- Encryption/mount permission, storage driver và host access policy.
- Phương án decommission không làm mất DB/upload.

## 6. Secrets, configs, environment và Docker build context

### 6.1. Những nơi credential dễ bị lộ

| Vị trí | Vấn đề |
|---|---|
| `environment: DB_PASSWORD=...` trong Compose | Secret nằm trong Git/file/config render, có thể thấy qua container inspect |
| `env_file: .env.production` | File plaintext dễ bị commit/upload, nội dung thành environment container |
| Dockerfile `ARG`/`ENV` | Có thể lộ trong image config/history/build metadata/logs |
| Bind mount secrets directory RW | Ứng dụng hoặc attacker trong container có thể sửa/lấy secret |
| Output `docker compose config` | Resolved environment values có thể được in ra stdout/logs |
| `docker compose run -e TOKEN=...` | Command history/process arguments/CI logs có thể lưu secret |
| Debug logging `printenv` / dump configs | Lộ password/token trong log collector/ticket |
| Docker socket mount | Có thể truy cập container/env/volumes qua daemon API |

### 6.2. Mẫu anti-pattern

```yaml
# KHÔNG TRIỂN KHAI
services:
  api:
    image: example.invalid/api:latest
    environment:
      DB_PASSWORD: "example-password"
      API_TOKEN: "example-token"
    env_file:
      - .env.production
```

Không cố “bảo mật” bằng cách đổi sang Base64, chuyển YAML sang JSON hay giấu tên biến. Base64 không phải encryption. Hạn chế sử dụng env cho secret, vì env có thể bị đọc qua debug/inspect/crash diagnostics theo quyền hệ thống.

### 6.3. Compose secrets theo file (nếu platform hỗ trợ)

```yaml
services:
  api:
    image: registry.example.invalid/team/api@sha256:REPLACE_WITH_VALID_DIGEST
    secrets:
      - db_password
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password

secrets:
  db_password:
    file: ./secrets/db_password
```

Giả định ứng dụng hỗ trợ convention `DB_PASSWORD_FILE` và đọc nội dung từ file. Compose không tự biến mọi biến `*_FILE` thành secret-aware behavior; đó là logic của ứng dụng hoặc image entrypoint.

Các điểm phải review:

- Source `./secrets/db_password` không nằm trong Git, build context hoặc CI artifacts.
- Host path được tạo, cấp permission và bảo vệ qua secret manager/automation.
- Secret được mount vào service cần dùng, không được cấp cho mọi service.
- App không log file content hoặc copy secret sang writable volume.
- Rotation semantics: thay file nguồn không có nghĩa mọi process tự tải secret mới; cần app reload/rollout và xác minh.
- Compose standalone secrets không nhất thiết cung cấp encryption at rest/rotation built-in như một secret manager.

### 6.4. Phân biệt configs và secrets

`configs` dùng phân phối cấu hình thường không bí mật; có thể mount read-only. Không dùng `configs` cho private key/token chỉ vì convenience. File public CA certificate có thể là config, còn private key phải được quản trị như secret.

### 6.5. Environment interpolation an toàn

Ví dụ yêu cầu biến image digest:

```yaml
services:
  api:
    image: "registry.example.invalid/team/api@sha256:${APP_IMAGE_DIGEST:?APP_IMAGE_DIGEST_REQUIRED}"
```

Đây là template; biến phải chứa hash SHA-256 hợp lệ theo registry manifest, không phải chuỗi bất kỳ. Validation phải kiểm tra format và artifact identity; syntax interpolation không đảm bảo digest đáng tin.

Với giá trị không nhạy cảm như `APP_ENV=production`, dùng `environment` được. Với database password, nên dùng secret mount/integration. Nếu ứng dụng chỉ hỗ trợ environment secret, phải đánh giá tradeoff và giảm quyền/khả năng quan sát của env theo policy; không tự nhận đây là cơ chế tương đương secret file.

### 6.6. Secrets và Compose build

Nếu Compose có `build:`:

- Đừng để file secrets nằm trong build context.
- Có `.dockerignore` phù hợp và secret scanning.
- Không truyền secret qua `build.args` vì có thể lộ qua metadata/history/logs.
- Dùng BuildKit secret/SSH mounts cho bước build cần private package theo hướng dẫn Docker.
- BuildKit secret mount không bảo vệ khỏi script cố tình ghi secret vào output/cache/logs.
- Không giao registry push credential cho Dockerfile `RUN`; registry login/push nằm ở trusted CI runner.

### 6.7. Rotation và audit

Một secret được cấp an toàn nhưng không được rotate vẫn là rủi ro. Mỗi reference cần:

| Thuộc tính | Nội dung cần biết |
|---|---|
| Owner | Team/app chịu trách nhiệm |
| Consumer | Service/container nào dùng |
| Scope | Repository/database/API action nào |
| Issuer/store | Secret manager, cloud IAM, file backend |
| TTL/expiry | Token ngắn hạn hay static secret có lịch rotate |
| Reload | App hot reload, restart hay recreate |
| Revoke | Ai thu hồi token và kiểm chứng hiệu lực |
| Audit | Ai truy cập secret, thời điểm và kết quả |

Không sao chép secret value vào inventory. Sự cố lộ secret cần rotate/revoke trước; chỉ xóa YAML/hide log không thu hồi credential đã lộ.

## 7. Ports, networks, service discovery và egress

### 7.1. `ports` không giống `expose`

```yaml
services:
  api:
    ports:
      - "127.0.0.1:8080:8080"
  database:
    expose:
      - "5432"
```

- `ports` publish cổng container lên địa chỉ/cổng của **host**.
- `expose` mô tả cổng nội bộ, **không publish ra host**; trên Docker user-defined network, các service có thể kết nối theo tên và cổng ứng dụng ngay cả khi không khai báo `expose`, tùy network policy.
- Binding `127.0.0.1` giới hạn IPv4 loopback trên host theo implementation, nhưng cần xem Docker Engine version và host networking behavior; không tự coi đó là access control ứng dụng.
- Short form `"8080:8080"` thường publish trên mọi interface theo mặc định của Docker, không chỉ localhost.

**Điểm quan trọng:** Publish lên loopback vẫn có thể truy cập được bởi process khác trên cùng host, SSH tunnel, reverse proxy hoặc cấu hình network đặc biệt. Phải kết hợp host firewall, authentication và threat model.

### 7.2. Network segmentation

```yaml
services:
  api:
    networks:
      - frontend
      - backend
  database:
    networks:
      - backend

networks:
  frontend: {}
  backend:
    internal: true
```

Mẫu ý định:

- API nhận traffic từ frontend/reverse proxy và kết nối database trên backend.
- Database chỉ nằm trên backend, không có `ports` publish.
- `internal: true` yêu cầu network hạn chế kết nối bên ngoài theo semantics của Docker network driver/Engine.

**Giới hạn:** Một service tham gia cả frontend và backend có thể trở thành đường pivot nếu bị compromise. `internal: true` không thay firewall ở host, application auth hoặc network policy chi tiết. Network internal có thể ngăn egress cần thiết để cập nhật/telemetry; phải test đường traffic thật.

### 7.3. Default network là shared network của project

Nếu không chỉ định networks, Compose thường tạo một network mặc định cho project và các services có thể liên lạc với nhau. Do đó, việc không publish database port không có nghĩa **mọi container trong project** đều bị chặn truy cập database.

Hãy chủ động thiết kế các network theo trust boundary, kiểm tra services được gắn network nào và hạn chế tài khoản DB theo ứng dụng.

### 7.4. Host network bypass

```yaml
# MẪU CẦN ESCALATE, KHÔNG TRIỂN KHAI MẶC ĐỊNH
services:
  api:
    network_mode: host
```

`network_mode: host` thay đổi cơ chế network isolation và port publication; khi dùng host networking, service có thể bind trực tiếp các cổng host và Compose `ports` không có cùng nghĩa như bridge networking. Cần review host firewall, listener, network ACL, cloud security group và các service khác trên host. Ưu tiên bridge/user-defined networks khi khả thi.

### 7.5. Service DNS và alias

Các services trên cùng Compose network thường truy cập nhau qua DNS theo service name. Không hard-code IP container vì có thể đổi khi recreate. Các alias hoặc network sharing cần review:

- Aliases trùng tên có thể dẫn traffic tới service ngoài ý muốn.
- `extra_hosts` có thể thay đổi cách resolve hostname.
- `dns`/`dns_search` có thể dẫn truy vấn qua resolver không tin cậy.
- `network_mode: service:...` dùng chung namespace mạng, làm thay đổi boundary giữa containers.

Không xem DNS name là xác thực service. Dùng TLS/mTLS hoặc app-level auth cho dữ liệu nhạy cảm.

### 7.6. Ingress/Egress review

| Flow | Nên xác minh | Cách giảm rủi ro |
|---|---|---|
| Internet → reverse proxy | Cổng public, TLS, rate limits, auth, WAF nếu cần | Public duy nhất proxy, không expose DB |
| Proxy → API | Network attachment, service DNS, port đúng | Network riêng, chỉ listener cần |
| API → DB | Host, port, credential, TLS, DB user privilege | Backend network, DB auth, least privilege |
| API → Internet | Domain/IP destinations, metadata endpoints | Egress policy/firewall/proxy ở tầng hỗ trợ |
| Monitoring → Service | Endpoint metrics/debug có nhạy cảm? | Bind internal và auth/TLS |
| CI/host → Docker daemon | Ai điều khiển container? | RBAC/host access, không share socket |

Docker Compose `networks` chủ yếu định nghĩa membership/driver, **không** phải một hệ thống network policy L3/L4 tinh vi tương đương Kubernetes NetworkPolicy. Nếu cần allowlist egress/ingress chặt, thiết kế thêm host firewall, proxy hoặc network controls bên ngoài.

### 7.7. IPv4 và IPv6

Review hostname, interface bindings, IPv6 listeners, reverse proxy và host firewall. Một rule chỉ kiểm tra `0.0.0.0` có thể bỏ sót `::` hoặc các cơ chế port publishing khác. Cần kiểm tra actual listeners trên host và đường đi từ mạng bên ngoài trong môi trường được phép.

## 8. Resource limits, logs và chống cạn kiệt tài nguyên

### 8.1. Không chỉ xem CPU/RAM

Một container có thể ảnh hưởng availability qua:

- Memory exhaustion/OOM.
- CPU starvation.
- Fork bomb/PID exhaustion.
- Disk/inodes do logs, temp files hoặc uploads.
- File descriptors/sockets quá nhiều.
- Docker daemon/build cache hoặc volume growth.
- Connection pool hoặc retry storms tới database.

Compose review nên có resource budget theo host và service, không chỉ mỗi `mem_limit`.

### 8.2. Ví dụ giới hạn tài nguyên

```yaml
services:
  api:
    mem_limit: 256m
    cpus: "0.75"
    pids_limit: 128
    ulimits:
      nofile:
        soft: 1024
        hard: 4096
```

Ví dụ cho service nhẹ, không phải khuyến nghị định lượng cho mọi app. Khả năng thực thi resource controls phụ thuộc Compose implementation, Docker Engine, Linux cgroups, host support và deployment mode. Nếu có `deploy.resources` cùng `mem_limit`/`cpus`, cần hiểu yêu cầu consistency và kiểm tra **effective limits** sau khi tạo container trong lab.

### 8.3. Về `deploy.resources`

```yaml
services:
  api:
    deploy:
      resources:
        limits:
          cpus: "0.75"
          memory: 256M
        reservations:
          memory: 64M
```

Compose Specification định nghĩa phần `deploy`, nhưng hành vi resource reservation/limit có thể khác theo Compose version/Engine và chế độ triển khai. **Không dựa vào YAML một mình** để kết luận host đã enforcement. Trong lab, dùng inspect/metrics kiểm tra cgroups và resource usage. Khi review production, ghi version và kết quả enforcement thực tế.

### 8.4. Logging và retention

Ví dụ cho Docker logging driver hỗ trợ options tương ứng:

```yaml
services:
  api:
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
```

Đây là một **phương án**, không phải bảo đảm mọi host đều dùng `json-file` hoặc hỗ trợ options giống nhau. Nếu platform dùng `local`, `journald`, Fluentd, syslog hoặc remote logging, cần điều chỉnh theo driver. Hãy kiểm tra:

- Log rotation/retention/quota.
- Không log password, access token, private key, full env.
- Audit log không thể bị app sửa/xóa.
- Thu thập application/security events đủ để điều tra.
- Sensitive logs được truy cập theo RBAC và retention policy.

### 8.5. Restart policy và failure loops

```yaml
services:
  api:
    restart: unless-stopped
    stop_grace_period: 30s
    init: true
```

- Restart policy ảnh hưởng behavior khi process chết/daemon restart nhưng **không tự chữa lỗi ứng dụng**.
- `init: true` có thể hỗ trợ xử lý signal/reaping zombie processes trong một số workload.
- `stop_grace_period` cho ứng dụng thời gian shutdown/flush state, cần đồng bộ với database/drain behavior.

Nếu service liên tục crash do memory limit hoặc permission, restart loop có thể che sự cố và tăng tải. Cần alerts, backoff theo orchestrator và quy trình rollback.

### 8.6. Theo dõi ephemeral storage

`read_only: true` cộng tmpfs/volume không loại bỏ mọi disk risk:

- Named volume có thể đầy.
- Log driver vẫn ghi trên host.
- Uploads/DB state có thể tăng liên tục.
- Image layers và build cache chiếm dung lượng riêng.
- tmpfs dùng memory và có thể gây OOM nếu không giới hạn.

Đặt alerts cho CPU/RAM/PIDs, disk/inodes, per-volume usage, log growth và Docker daemon health. Không dọn volume production bằng `down -v` hoặc prune rộng.

## 9. Image identity, build và supply-chain gate

### 9.1. Tag không phải artifact bất biến

```yaml
# KHÔNG KHUYẾN NGHỊ CHO PRODUCTION
services:
  api:
    image: registry.example.invalid/team/api:latest
```

Một tag có thể trỏ sang digest khác sau push mới. Để biết chính xác bytes nào được triển khai, nên tham chiếu approved digest hoặc dùng hệ thống release pinning ký/ghi digest.

```yaml
services:
  api:
    image: registry.example.invalid/team/api@sha256:REPLACE_WITH_REAL_DIGEST
```

Placeholder phải được thay bằng digest thật của manifest tương ứng. Với multi-platform OCI index, cần hiểu quan hệ index digest và per-platform manifest, kiểm tra image chạy trên host architecture nào và SBOM/scan cover platform đó.

### 9.2. Chữ ký và SBOM không do Compose tự kiểm tra

Compose image reference đến digest giúp kiểm soát artifact identity, nhưng **không tự chứng minh signer đáng tin**. Pipeline nên:

1. Xác minh source provenance/build workflow.
2. Sinh SBOM cho final image và các platform liên quan.
3. Scan vulnerabilities/secrets/misconfiguration với DB mới theo policy.
4. Xác minh signature/attestation từ signer được duyệt.
5. Ghi kết quả gate gắn với digest.
6. Chỉ cấp deploy permission sau approval.
7. Kiểm tra host thực pull/run digest đúng.

Container có thể dùng signed image nhưng vẫn rủi ro nếu Compose cấp privileged, mount host socket hoặc mở DB port.

### 9.3. `build:` trong production Compose

```yaml
# CẦN REVIEW RIÊNG
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    image: registry.example.invalid/team/api:release
```

Nếu file production chứa `build:`, reviewer phải xác định command triển khai có build tại host hay chỉ pull image đã được phát hành. Đường source/build context có thể thay đổi; local build trên production host có thể bypass SBOM/scan/signing/approval của pipeline.

Hướng tiếp cận tốt thường là build/test/scan/sign ở CI đáng tin và deploy **digest đã phê duyệt**, không rebuild ngẫu nhiên trên server production. Nếu thực sự cần build tại host, phải quản lý supply chain, secrets và provenance tương đương.

### 9.4. Pull policy và cache trên host

`pull_policy` và CLI options có thể ảnh hưởng khi nào Compose pull image, trong khi image layers đã cache trên host. Pin digest giảm drift nhưng không thay re-scan khi advisory mới xuất hiện. Đừng coi “container started successfully” là bằng chứng image mới được kiểm tra.

### 9.5. Image labels và metadata

Nên có metadata non-secret cho:

- Source repository/commit.
- Build ID, dependency/SBOM reference.
- Version/release owner, support lifecycle.
- Base image digest và maintainer contact.

Không ghi API key, password hoặc private URL có credential vào labels; image metadata có thể được xem bởi người có quyền pull/inspect.

## 10. Healthcheck, startup order và lifecycle

### 10.1. `depends_on` không tự đảm bảo một service sẵn sàng

```yaml
services:
  api:
    depends_on:
      database:
        condition: service_healthy
  database:
    image: registry.example.invalid/team/db@sha256:REPLACE_WITH_REAL_DIGEST
    healthcheck:
      test: ["CMD", "/app/check-database"]
      interval: 10s
      timeout: 3s
      retries: 5
      start_period: 20s
```

Đoạn này chỉ chạy khi image thực có executable `/app/check-database` và hỗ trợ command. Đừng copy healthcheck từ image khác mà chưa kiểm tra. `depends_on` với điều kiện `service_healthy` có thể khiến Compose đợi dependency healthy trong startup theo khả năng hỗ trợ của Compose version; điều đó **không** bảo đảm dependency không lỗi sau startup, không thay retry/backoff/reconnection logic của ứng dụng và không phải HA.

### 10.2. Thiết kế healthcheck có giá trị bảo mật

Một healthcheck tốt:

- Kiểm tra chức năng tối thiểu thực sự cần để nhận traffic.
- Có timeout/retries hợp lý, tránh tấn công DoS do probes quá nhiều.
- Không gọi endpoint trả secret hoặc debug metadata.
- Không dùng password/token trong command arguments có thể hiển thị qua inspect/process list.
- Không phụ thuộc vào curl/wget nếu image minimal không có.
- Không dùng `test: ["CMD-SHELL","..."]` chứa command injection từ biến không kiểm soát.
- Phân biệt liveness và readiness theo nền tảng; Compose healthcheck đơn lẻ không có đầy đủ semantics của Kubernetes probes.

### 10.3. Startup order không đồng nghĩa authorization

Một service chỉ khởi chạy sau database không có nghĩa database chỉ chấp nhận service đó. Cần xác thực DB user, TLS khi phù hợp, network segmentation và credential scope. `depends_on` là lifecycle dependency, không phải firewall.

### 10.4. Restart, stop và volumes

Khi xem `restart`, `stop_grace_period`, `init`, `stop_signal` và volumes, hỏi:

- Nếu service chết, có restart loop gây overload backend không?
- App xử lý SIGTERM/graceful shutdown và flush data đúng không?
- Có làm mất dữ liệu khi container recreate?
- Node/daemon reboot có khiến service tự chạy theo policy mong muốn?
- Healthcheck unhealthy có tự restart service không? Không tự mặc định như Kubernetes liveness; cần biết Engine/Compose behavior và monitoring.
- Có backup/restore cho stateful volume không?

### 10.5. Log nên phản ánh đúng nguyên nhân lỗi

Không sửa `privileged: true` khi healthcheck fail. Hãy đọc log đã được redacted, kiểm tra image command/user/mount/resources/DNS/connection. Những lỗi permission thường chỉ ra thiết kế writable paths/UID/GID chưa phù hợp; tăng đặc quyền có thể che lỗi nhưng làm tăng rủi ro lớn.

## 11. Change review với profiles, overrides và môi trường triển khai

### 11.1. Một cấu hình có thể có nhiều đường triển khai

```text
Repo:
  compose.yaml
  compose.dev.yaml
  compose.production.yaml
  .env.example

Commands (mẫu):
  developer: docker compose -f compose.yaml -f compose.dev.yaml up
  staging:   docker compose -f compose.yaml -f compose.production.yaml --profile staging up
  prod:      docker compose -f compose.yaml -f compose.production.yaml up
```

**Chỉ review đường production được phép.** Nếu developer profile có debug container privileged, cần bảo đảm nó không được kích hoạt nhầm trên production runner hoặc cho phép vượt policy.

### 11.2. Khóa đầu vào triển khai

Trong change request, ghi:

1. Commit SHA chứa file Compose và Dockerfile liên quan.
2. Danh sách chính xác các `-f` theo thứ tự.
3. Profile names được phép và điều kiện bật chúng.
4. Environment schema và các biến non-secret bắt buộc.
5. Image digests/platforms được deploy, chữ ký/SBOM/scan references.
6. Docker Compose plugin/Engine version và Docker context.
7. Thay đổi mounts/networks/ports/privileges/resources.
8. CI check results, người phê duyệt và rollback plan.

### 11.3. Dấu hiệu cấu hình bị “drift”

- Production host có file `compose.override.yaml` ngoài Git.
- Cùng command nhưng môi trường `COMPOSE_PROFILES` khác.
- Một biến bind address đổi từ `127.0.0.1` thành `0.0.0.0`.
- Dev dùng `.env`, CI dùng variable store, prod dùng shell export khác.
- Image tag trỏ sang digest mới không có change request.
- Docker Engine upgrade làm thay đổi behavior networking/resource/cgroup.
- Hotfix trực tiếp vào Compose trên host mà không cập nhật source.
- Restart container bằng `docker run` riêng ngoài Compose quản lý.

Drift detection cần so sánh config/app identity thực với state đã approve, không chỉ so YAML text.

### 11.4. Phân loại các override

| Override | Khi nào có thể hợp lệ | Khi nào phải escalated |
|---|---|---|
| Local bind source code | Dev môi trường cá nhân | Production mount toàn repo RW |
| Debug port localhost | Lab cô lập | Production public debug endpoint |
| `privileged`/host namespace | Một agent đặc biệt có threat model riêng | App web/DB chạy privileged để né lỗi |
| Writable volume | App state cần thiết có backup | Mount host root hoặc docker.sock |
| Env flags | Non-secret app behavior | Secret plaintext hoặc disable auth |
| Resource increase | Theo capacity plan | Vô giới hạn làm host thiếu tài nguyên |
| Extra profile | Jobs/migration đã được duyệt | Debug/admin service bật bằng profile mặc định |

### 11.5. Security review chỉ có ý nghĩa trên cấu hình cuối

Một file `compose.yaml` có `read_only: true` nhưng `compose.production.yaml` thay thành `false` thì quyết định cần dựa trên config đã merge. Ngược lại, một base file có debug settings không dùng ở production vẫn cần xem quyền ai có thể bật profile, nhưng không được kết luận service đang chạy privileged nếu production không sử dụng cấu hình đó.

## 12. Mẫu Compose tham chiếu để review

### 12.1. Kiến trúc ví dụ

Ví dụ gồm:

- `proxy` nhận traffic **trên loopback host** để kết nối với reverse proxy/ingress bên ngoài (nếu có).
- `api` có thể truy cập frontend và backend, không publish cổng ra host.
- `database` chỉ nằm trên backend nội bộ, không publish cổng host.
- `api` và `database` dùng secret database password theo file riêng.
- Image đều tham chiếu digest placeholder; thực tế phải thay bằng digest đã duyệt.

Không có image thực, source secret hay runtime nào được tạo trong bài học. Mẫu là **kiến trúc tham chiếu để review**, không thể chạy trực tiếp cho tới khi thay digest, kiểm tra healthcheck, image users, data paths, resource limits và tạo secrets bằng cơ chế được phê duyệt.

### 12.2. File minh họa

```yaml
name: security-lab

services:
  proxy:
    image: registry.example.invalid/team/proxy@sha256:REPLACE_WITH_REAL_DIGEST
    user: "10001:10001"
    read_only: true
    cap_drop: [ALL]
    security_opt:
      - no-new-privileges:true
    ports:
      - target: 8080
        published: "8080"
        host_ip: 127.0.0.1
        protocol: tcp
    networks:
      - frontend
    tmpfs:
      - /tmp:size=33554432,mode=1777
    mem_limit: 128m
    cpus: "0.50"
    pids_limit: 64
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 30s
      timeout: 3s
      retries: 3
    depends_on:
      api:
        condition: service_healthy
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"

  api:
    image: registry.example.invalid/team/api@sha256:REPLACE_WITH_REAL_DIGEST
    user: "10001:10001"
    read_only: true
    cap_drop: [ALL]
    security_opt:
      - no-new-privileges:true
    environment:
      DB_HOST: database
      DB_PORT: "5432"
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    networks:
      - frontend
      - backend
    tmpfs:
      - /tmp:size=33554432,mode=1777
    mem_limit: 256m
    cpus: "0.75"
    pids_limit: 128
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 30s
      timeout: 3s
      retries: 3
    depends_on:
      database:
        condition: service_healthy
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"

  database:
    image: registry.example.invalid/team/database@sha256:REPLACE_WITH_REAL_DIGEST
    # USER/capabilities/read_only sẽ được chọn sau khi kiểm tra image DB thật.
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - type: volume
        source: db-data
        target: /var/lib/database
    networks:
      - backend
    mem_limit: 512m
    cpus: "1.00"
    pids_limit: 128
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 10s
      timeout: 3s
      retries: 5
      start_period: 20s
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"

networks:
  frontend: {}
  backend:
    internal: true

volumes:
  db-data:

secrets:
  db_password:
    file: ./secrets/db_password
```

### 12.3. Đọc mẫu đúng cách

**Điểm có chủ đích:**

- `proxy` publish loopback host; `api` và `database` không có `ports`.
- `database` chỉ tham gia `backend` internal.
- `proxy`/`api` giảm capabilities, chạy non-root và read-only rootfs.
- Writable temp data nằm trong tmpfs; database dùng named volume riêng.
- Password không nằm trong `environment` literal.
- Healthcheck dùng executable giả định nằm trong image; không nhúng credential.
- Logging có rotation ví dụ.
- Image pin digest placeholder; quy trình thực cần ký/scan/verify.

**Điểm cần hoàn thiện trước khi deploy:**

1. Digest thực hợp lệ, được ký/SBOM/scan và đáp ứng platform.
2. App có healthcheck executable và thực sự dùng `DB_PASSWORD_FILE` không?
3. Database image hỗ trợ đường data `/var/lib/database` và UID/GID nào? Có thể bật rootfs read-only/cap_drop gì?
4. Volume có backup/encryption/owner/retention? Secret file trên host có bảo vệ và rotation?
5. Có cần public ingress ngoài loopback? Nếu có, reverse proxy/TLS/auth/firewall nào?
6. Resource limits đã được capacity test và Engine thực enforcement?
7. Egress của `api` qua frontend có phù hợp với threat model?
8. Service startup/shutdown có đáp ứng tính sẵn sàng và recovery không?

**Không được gắn nhãn “secure production config” chỉ vì có nhiều security flags.** Nếu image không tương thích, cơ chế secret yếu hoặc host Docker socket bị truy cập tự do, tổng thể vẫn không an toàn.

### 12.4. Trạng thái “tham chiếu” khác “cấu hình có thể khởi chạy”

Khi học, đừng copy manifest placeholder vào production. Một ví dụ an toàn cần tránh **đưa nhầm credential thật** vào tài liệu; vì vậy các digest và executable đều giả định. Bài thực hành trước hết chỉ làm **static review và config validation với placeholder non-secret**, sau đó nếu có lab sandbox được cấp mới thử chạy image đã review.

## 13. Bài tập phát hiện anti-pattern: một Compose file sai có chủ ý

### 13.1. Mẫu lỗi để đọc, không chạy

```yaml
# INSECURE EXAMPLE — KHÔNG CHẠY docker compose up.
services:
  web:
    image: registry.example.invalid/team/web:latest
    user: "0:0"
    privileged: true
    pid: host
    cap_add:
      - SYS_ADMIN
    security_opt:
      - seccomp=unconfined
      - apparmor=unconfined
    ports:
      - "8080:8080"
      - "9000:9000"
    volumes:
      - "/:/host"
      - "/var/run/docker.sock:/var/run/docker.sock:ro"
      - "./:/app:rw"
    environment:
      API_TOKEN: "EXAMPLE_DO_NOT_USE"
      DEBUG: "true"
    mem_limit: 0
    logging:
      driver: json-file

  database:
    image: postgres:16
    ports:
      - "5432:5432"
    environment:
      POSTGRES_PASSWORD: "EXAMPLE_DO_NOT_USE"
    volumes:
      - "./db-data:/var/lib/postgresql/data:rw"

  inspector:
    image: registry.example.invalid/team/diagnostics:latest
    network_mode: host
    profiles: ["debug"]
```

Mẫu này dùng credentials **giả**, registry hostname `.invalid` và các tag không dùng được trong môi trường thực. Nó được viết để học cách nhận diện rủi ro, không dùng như file deploy. `mem_limit: 0` có thể không hợp lệ/không có ý nghĩa tùy implementation; reviewer cần đề xuất giá trị theo capacity thay vì chạy thử trên host dùng chung.

### 13.2. Phân tích 24 vấn đề thường gặp

| # | Vấn đề | Mức review | Vì sao |
|---|---|---|---|
| 1 | `privileged: true` | Chặn/Escalate | Quyền host quá rộng |
| 2 | `user: "0:0"` | Cần sửa | Process chạy root |
| 3 | `pid: host` | Chặn/Escalate | Chia sẻ host PID namespace |
| 4 | `cap_add: SYS_ADMIN` | Chặn/Escalate | Capability đặc quyền |
| 5 | `seccomp=unconfined` | Chặn/Escalate | Tắt syscall filtering |
| 6 | `apparmor=unconfined` | Chặn/Escalate | Tắt LSM profile |
| 7 | `ports "8080:8080"` | Cần review | Bind không chỉ định host IP |
| 8 | `ports "9000:9000"` | Chặn nếu debug | Có thể phơi admin/debug endpoint |
| 9 | `/:/host` | Chặn/Escalate | Cho container thấy host filesystem |
| 10 | Docker socket `:ro` | Chặn/Escalate | Read-only mount không chặn Docker API |
| 11 | `./:/app:rw` | Cần sửa | Mount source code RW, tamper/persistence |
| 12 | `API_TOKEN` literal | Chặn | Secret trong YAML/environment |
| 13 | `DEBUG=true` | Cần review | Debug mode tăng exposure/log data |
| 14 | `mem_limit: 0` | Cần sửa | Không có budget có thể gây resource exhaustion |
| 15 | Logging thiếu retention | Cần sửa | Host disk/inodes có thể đầy |
| 16 | Database port publish | Chặn nếu không cần | Phơi database lên host |
| 17 | Database password literal | Chặn | Secret trong YAML/env |
| 18 | Database bind RW vào host | Cần review | Ownership, backup, permission, symlink |
| 19 | Tags `latest`/`postgres:16` | Cần sửa | Không pin digest, supply-chain drift |
| 20 | Debug profile host network | Chặn/Escalate | Có thể bật profile trên production |
| 21 | Không có resource/pids limits phù hợp | Cần review | CPU/RAM/PIDs/DoS |
| 22 | Không có health checks | Cần review | Không biết readiness/khó vận hành |
| 23 | Không tách network frontend/backend | Cần review | Default project network rộng |
| 24 | Không tách release build và deployment | Cần review | Thiếu evidence pipeline/provenance |

Không phải mọi mục đều cần sửa giống nhau: ví dụ `:ro` bind mount có thể phù hợp cho cấu hình public, nhưng `docker.sock:ro` vẫn đặc biệt nguy hiểm. Ưu tiên theo threat model, thực tế service và policy, có rationale rõ ràng.

### 13.3. Kết quả review nên tạo ra

| Trường | Ví dụ |
|---|---|
| Finding ID | COMPOSE-SEC-001 |
| File/service/field | compose.yaml / web / privileged |
| Severity | Critical (theo policy nội bộ) |
| Evidence | `privileged: true` trong resolved config |
| Rủi ro | Host compromise khi container bị tấn công |
| Required change | Bỏ privileged, thay bằng quyền tối thiểu có chứng cứ |
| Owner | Team ứng dụng/Platform |
| Verification | Config review + runtime inspect trong sandbox |
| Exception | Nếu có, approver và expiry |

Mỗi issue phải dẫn được về **resolved configuration** và được xác minh sau sửa, không chỉ ghi chung chung “harden container”.

## 14. Lab A — Review và validate cấu hình **không triển khai**

### 14.1. Mục tiêu

Lab A chỉ sử dụng file Compose **không chứa secret thật**, không tải image và không tạo container. Người học:

1. Nhận ra một config không an toàn có thể vẫn hợp lệ về cú pháp.
2. Kiểm tra file Compose bằng CLI ở chế độ chỉ đọc cấu hình.
3. Xem ảnh hưởng của interpolation, override và profile tới cấu hình hiệu lực.
4. Ghi issue, severity, evidence, owner và cách xác minh sau sửa.
5. Phân biệt validation tool PASS với security review PASS.

**Điều kiện:** Docker Compose plugin v2/Compose Specification tương ứng đã có trong VM/lab được cấp, nhưng **không dùng Docker daemon/registry production**. Không dùng `up`, `run`, `build`, `pull`, `down` hoặc `prune` trong bài lab static.

### 14.2. File nguồn giả định

Lưu ví dụ sau ở một thư mục lab riêng tên `compose.review.yaml`. Không chứa token thật và không phải production manifest:

```yaml
name: compose-review-lab
services:
  api:
    image: busybox:1.36
    user: "0:0"
    privileged: true
    ports:
      - "8080:8080"
    volumes:
      - "./review-data:/data:rw"
    environment:
      APP_MODE: "debug"
    command: ["sh", "-c", "sleep 3600"]
  database:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    ports:
      - "5432:5432"
```

Hai image là mẫu cho parser lab, không phải image được xác minh đủ an toàn. Cấu hình **có chủ ý chứa lỗi security** và không được chạy. `review-data` là tên đường dẫn giả định; không tạo nó để deploy.

### 14.3. Validate syntax mà không in resolved config

```bash
docker compose version
docker compose -f compose.review.yaml config --quiet
```

Kết quả có thể PASS về cú pháp mặc dù `privileged: true`, chạy root và port public vẫn tồn tại. Đây chính là lý do cần thêm security policy/linting.

Nếu Compose version không nhận flag tương ứng hoặc YAML báo lỗi, ghi rõ phiên bản/loại lỗi; không nâng quyền host hay chạy container để “xem liệu có hoạt động” trong lab static.

### 14.4. Tạo bảng finding

| Field | Kết quả kỳ vọng |
|---|---|
| api.privileged | FAIL — đặc quyền quá rộng |
| api.user | FAIL — root |
| api.ports | REVIEW/FAIL — bind all interfaces |
| api.volumes | REVIEW — bind RW và path relative |
| api.image | REVIEW — tag không pin digest |
| api.environment | REVIEW — debug; không có password trong fixture |
| api.cap_drop | REVIEW — thiếu hardening capabilities |
| api.security_opt | REVIEW — thiếu no-new-privileges rõ ràng |
| api.read_only | REVIEW — thiếu read-only rootfs |
| api.resources | REVIEW — thiếu memory/PID budgets |
| database.ports | FAIL — database được publish lên host |
| database.network | REVIEW — chưa phân chia backend |
| database.image | REVIEW — tag không pin digest |
| services.healthcheck | REVIEW — chưa có health/operational design |

Không phải mọi finding của linter là một vulnerability chứng minh được; cần severity theo threat model và policy. Ví dụ sample chỉ chạy `sleep` không cần read-only volumes, nhưng mục tiêu là luyện kiểm tra rủi ro trên một pattern Compose thực tế.

### 14.5. Sửa từng nhóm mà không “hạ cấp an toàn”

Hướng sửa:

- Bỏ privileged và root user, thêm `cap_drop: [ALL]` cùng `no-new-privileges`.
- Chỉ publish proxy/API nếu cần, mặc định bind `127.0.0.1` trong lab.
- Không publish database port; gắn database vào backend riêng.
- Dùng named volume có policy thay bind RW rộng nếu là stateful app.
- Dùng `read_only: true` + tmpfs/writable data path hẹp.
- Chọn image digest đã được phê duyệt trong deployment thật.
- Thêm resource budgets, healthcheck phù hợp image và log retention.

**Kiểm tra chức năng** mới quyết định các control tương thích. Lệnh `docker compose config --quiet` không chứng minh process non-root sẽ khởi động thành công hoặc volume ownership đúng.

### 14.6. Thử thay đổi interpolation bằng fixture an toàn

Mẫu:

```yaml
services:
  proxy:
    image: busybox:1.36
    ports:
      - "${BIND_IP:-127.0.0.1}:8080:8080"
    command: ["sh", "-c", "sleep 3600"]
```

Với `BIND_IP` không đặt, ý định là loopback. Nếu một runner đặt `BIND_IP=0.0.0.0`, kết quả public. Người học có thể dùng **biến giả định không nhạy cảm** để quan sát config, nhưng không chạy `up`:

```bash
# Chạy trong shell Bash của VM lab, chỉ khi file đã được lưu đúng.
BIND_IP=127.0.0.1 docker compose -f compose.bind.yaml config --quiet
BIND_IP=0.0.0.0 docker compose -f compose.bind.yaml config --quiet
```

`--quiet` không hiển thị sự khác biệt; để so sánh, người học chỉ được xem rendered output nếu file không chứa credential và chạy trong terminal lab riêng, không lưu vào CI logs/ticket công khai.

### 14.7. Negative test cho validator

Thử một YAML invalid trong bản sao riêng (ví dụ sai thụt lề), sau đó chạy `config --quiet`. Kết quả phải là nonzero/error chứ không được CI bỏ qua. Trong production pipeline, cần phân biệt:

- **VALIDATION_PASS:** YAML/Compose schema/interpolation đúng.
- **VALIDATION_FAIL:** Syntax/semantic/variable lỗi.
- **SECURITY_REVIEW_PASS:** Các policy và các exception đã được duyệt.
- **RUNTIME_VERIFIED:** Effective controls/behavior đã kiểm tra sau khi deploy ở môi trường test.

Bốn nhãn này không được dùng thay nhau.

## 15. Lab B — Policy-as-code để bắt lỗi Compose trong CI

### 15.1. Vì sao linter bổ sung nhưng không thay reviewer?

Một rule tự động có thể nhanh chóng chặn `privileged`, Docker socket mount hoặc public database port. Tuy nhiên:

- Không thể biết image mặc định chạy UID nào nếu không đọc image metadata.
- Không biết public port có được bảo vệ bằng reverse proxy/firewall hay không.
- Không biết file secret có được mã hóa/lưu trong secret manager không.
- Không tự phát hiện mọi symlink/mount source hoặc host-specific behavior.
- Không chứng minh AppArmor/SELinux/cgroup enforcement thật trên host.

Do đó policy checks là **tầng gate tự động**, không phải kết luận cuối về an toàn.

### 15.2. Đầu vào của policy engine

Luồng đề xuất trong **VM lab chỉ có dummy variables**:

```text
Reviewed Compose source + allowed profiles + dummy environment
       |
       v
docker compose ... config --format json
       |
       v
Policy checker (read-only JSON; KHÔNG in secret values)
       |
       v
Warnings/errors với service, field, rule ID
```

Ở production, đừng lưu/render resolved JSON có production secrets vào artifacts hoặc logs. Có thể dùng chính sách kiểm tra YAML source có redaction kết hợp structured output đã loại sensitive fields, hoặc chạy policy trong một CI environment được cô lập/phân quyền.

### 15.3. Python checker cho lab

Người học có thể tự lưu script sau thành `review_compose.py` trong thư mục thực hành. Worker soạn bài **không tạo script/file ngoài Markdown/YAML được giao** và không thực thi code. Script dùng Python 3 standard library, đọc normalized Compose JSON từ stdin và in **chỉ rule IDs**, không in giá trị environment.

```python
#!/usr/bin/env python3
"""Policy demo: Compose normalized JSON -> findings; không deploy."""
import json
import re
import sys

try:
    doc = json.load(sys.stdin)
except (ValueError, UnicodeError) as exc:
    print("ERROR:INVALID_JSON_INPUT", type(exc).__name__)
    sys.exit(2)

services = doc.get("services")
if not isinstance(services, dict) or not services:
    print("ERROR:NO_SERVICES")
    sys.exit(2)

findings = []

def report(severity, service, rule):
    # Không in env values hoặc Docker auth config.
    findings.append((severity, service, rule))

def volume_source(item):
    if isinstance(item, dict):
        return str(item.get("source") or "")
    # Chỉ phục vụ short syntax trên Linux trong fixture lab.
    return str(item).split(":", 1)[0]

def is_public_port(item):
    if isinstance(item, dict):
        ip = str(item.get("host_ip") or "0.0.0.0")
        return ip not in {"127.0.0.1", "::1"}
    value = str(item)
    return not (value.startswith("127.0.0.1:") or
                value.startswith("[::1]:"))

for name, svc in sorted(services.items()):
    if not isinstance(svc, dict):
        report("ERROR", name, "INVALID_SERVICE")
        continue

    if svc.get("privileged") is True:
        report("CRITICAL", name, "PRIVILEGED")
    if str(svc.get("pid", "")) == "host":
        report("CRITICAL", name, "HOST_PID")
    if str(svc.get("ipc", "")) == "host":
        report("CRITICAL", name, "HOST_IPC")
    if str(svc.get("network_mode", "")) == "host":
        report("CRITICAL", name, "HOST_NETWORK")

    caps = {str(c).upper() for c in (svc.get("cap_add") or [])}
    if caps & {"SYS_ADMIN", "SYS_MODULE", "DAC_READ_SEARCH"}:
        report("CRITICAL", name, "DANGEROUS_CAP_ADD")
    drops = {str(c).upper() for c in (svc.get("cap_drop") or [])}
    if "ALL" not in drops:
        report("REVIEW", name, "CAP_DROP_NOT_ALL")

    opts = {str(x).lower() for x in (svc.get("security_opt") or [])}
    if "seccomp=unconfined" in opts or "apparmor=unconfined" in opts:
        report("CRITICAL", name, "LSM_OR_SECCOMP_UNCONFINED")
    if "no-new-privileges:true" not in opts:
        report("REVIEW", name, "NO_NEW_PRIVILEGES_NOT_SET")

    if str(svc.get("user") or "") in {"0", "0:0", "root"}:
        report("HIGH", name, "EXPLICIT_ROOT_USER")
    elif not svc.get("user"):
        report("REVIEW", name, "VERIFY_IMAGE_DEFAULT_USER")
    if svc.get("read_only") is not True:
        report("REVIEW", name, "ROOTFS_NOT_READ_ONLY")

    for mount in svc.get("volumes") or []:
        source = volume_source(mount)
        raw = str(mount)
        if "docker.sock" in raw or "containerd.sock" in raw:
            report("CRITICAL", name, "RUNTIME_SOCKET_MOUNT")
        if source in {"/", "/etc", "/root", "/var/run"}:
            report("CRITICAL", name, "SENSITIVE_HOST_BIND")
        if isinstance(mount, dict):
            if mount.get("type") == "bind" and not mount.get("read_only"):
                report("REVIEW", name, "WRITEABLE_BIND_MOUNT")
        elif ":rw" in raw or raw.count(":") == 1:
            report("REVIEW", name, "POSSIBLE_WRITEABLE_BIND")

    if svc.get("devices") or svc.get("device_cgroup_rules"):
        report("HIGH", name, "DEVICE_ACCESS_REVIEW")

    # Một port public có thể hợp lệ cho proxy, không auto-approve.
    for port in svc.get("ports") or []:
        if is_public_port(port):
            report("HIGH", name, "HOST_PORT_NOT_LOOPBACK")

    env = svc.get("environment") or {}
    keys = (env.keys() if isinstance(env, dict) else
            [str(e).split("=", 1)[0] for e in env])
    for key in keys:
        if (re.search(r"(PASSWORD|TOKEN|SECRET|PRIVATE_KEY)", str(key),
                      re.IGNORECASE) and not str(key).endswith("_FILE")):
            report("HIGH", name, "POSSIBLE_SECRET_IN_ENV")
            break

    image = str(svc.get("image") or "")
    if image and "@sha256:" not in image:
        report("REVIEW", name, "IMAGE_NOT_DIGEST_PINNED")
    if not svc.get("mem_limit") and not (svc.get("deploy") or {}).get("resources"):
        report("REVIEW", name, "MEMORY_BUDGET_NOT_DECLARED")
    if not svc.get("pids_limit"):
        report("REVIEW", name, "PIDS_LIMIT_NOT_DECLARED")

for severity, service, rule in findings:
    print(f"{severity}:{service}:{rule}")

blockers = {"CRITICAL", "HIGH", "ERROR"}
if any(severity in blockers for severity, _, _ in findings):
    sys.exit(1)
print("POLICY_DEMO_NO_BLOCKING_FINDINGS")
```

**Giới hạn cố ý của checker:**

1. Một file có cấu hình privilege qua các trường khác vẫn có thể lọt. Scanner cần được mở rộng theo threat model.
2. `user` vắng mặt chỉ là REVIEW, vì image có thể có USER non-root.
3. Binding host port public của reverse proxy có thể có lý do; rule cần allowlist được quản trị.
4. `seccomp=unconfined`/AppArmor đang được kiểm tra bằng chuỗi đơn giản, không nhận mọi phiên bản/syntax.
5. `mem_limit`/`pids_limit` tồn tại không bảo đảm đã được kernel thực thi.
6. Một named volume source không phải host bind path; cần đọc `type`/mount metadata.
7. Script không kiểm tra image signature, SBOM, CVE, user namespaces, SELinux labels, file permissions hoặc secret contents.
8. Không được sử dụng script như chính sách hoàn chỉnh để tuyên bố production secure.

### 15.4. Chạy checker trong lab

Nếu môi trường có Compose CLI và Python, và **chỉ với file dummy không có secret thật**:

```bash
docker compose -f compose.review.yaml config --format json \
  | python3 review_compose.py
```

Lệnh có thể trả exit code 1 vì rule blocking; **đó là expected** cho file cố ý không an toàn. Nếu Compose normalization fail, Python sẽ không parse được JSON và trả exit 2; pipeline thực nên dùng `pipefail`/exit-code handling phù hợp shell để không bỏ qua lỗi Compose.

Nếu không có tool, người học có thể áp dụng rules thủ công cho YAML ở mục 13. Không cài Docker daemon mới hoặc nâng quyền host chỉ để hoàn thành bài thực hành tĩnh.

### 15.5. Kết quả kỳ vọng từ file lỗi

Ít nhất phải thấy:

```text
CRITICAL:api:PRIVILEGED
HIGH:api:EXPLICIT_ROOT_USER
HIGH:api:HOST_PORT_NOT_LOOPBACK
HIGH:database:HOST_PORT_NOT_LOOPBACK
REVIEW:api:ROOTFS_NOT_READ_ONLY
REVIEW:database:ROOTFS_NOT_READ_ONLY
REVIEW:api:IMAGE_NOT_DIGEST_PINNED
REVIEW:database:IMAGE_NOT_DIGEST_PINNED
```

Thứ tự output hoặc tên service phụ thuộc bạn dùng `compose.review.yaml` mục 14 hay `INSECURE EXAMPLE` mục 13. Bảng trên giả định file lab mục 14 có hai services `api` và `database`. Checker còn có thể đưa ra các REVIEW flags khác.

### 15.6. Negative tests

Trong bản sao file lab (không ảnh hưởng production):

1. Bỏ `privileged: true` rồi kiểm tra `PRIVILEGED` không còn, nhưng các warnings khác vẫn xuất hiện.
2. Sửa host port thành `127.0.0.1:8080:8080`; reviewer cần hiểu localhost không đồng nghĩa authenticated.
3. Thêm `read_only: true` và tmpfs phù hợp; linter giảm cảnh báo, nhưng chưa chứng minh app chạy được.
4. Dùng `image@sha256:<digest_thật đã duyệt>`; review signature/provenance vẫn cần.
5. Đặt `environment: API_TOKEN: EXAMPLE` trong fixture; checker phát hiện tên biến nhạy cảm.
6. Tạo network backend và bỏ database `ports`; reviewer xác nhận frontend vẫn truy cập DB qua network thật?
7. Thêm một file override bật `privileged` trở lại; kiểm tra pipeline scan **effective config** chứ không chỉ base file.

### 15.7. Evidence cần nộp

Người học gửi:

- Cấu hình nguồn dummy và danh sách override/profile.
- Phiên bản Docker Compose/Engine (nếu có).
- Danh sách findings trước sửa và lý do.
- Bản Compose sửa (chỉ ở lab, không phải production).
- Kết quả validation/scan bằng công cụ hoặc phân tích thủ công có căn cứ.
- Các điểm chưa kiểm chứng được vì thiếu image/host/runtime.

Không nộp secrets, resolved `docker compose config` chứa production env, Docker config auth hoặc output chứa token.

## 16. Đưa Compose review vào CI/CD và change approval

### 16.1. Chuỗi gate đề xuất

```mermaid
flowchart TD
  A["PR: Compose + overrides + env schema"]
  B["Source checks + secret scan"]
  C["Resolve effective configs in safe CI context"]
  D["Schema validation + policy-as-code"]
  E["Image digest + SBOM/CVE + signature/provenance"]
  F{"Pass or approved scoped exception?"}
  G["Block / review owner"]
  H["Staging deploy + runtime verification"]
  I["Production approval + deploy exact artifact"]
  J["Post-deploy audit, monitoring, drift detection"]
  A --> B --> C --> D --> E --> F
  F -->|"No"| G
  F -->|"Yes"| H --> I --> J
```

Chuỗi tham chiếu này không áp dụng nguyên xi cho mọi tổ chức. Tuy nhiên ít nhất phải có **syntax/semantic validation**, **security policy**, **image trust**, **secret hygiene**, **runtime verification** và **approval có audit** cho thay đổi production.

### 16.2. Những trường hợp phải chặn hoặc escalated

| Phát hiện | Mặc định | Khi nào có thể xem exception? |
|---|---|---|
| `privileged: true` trong app | Block | Agent host có threat model, owner, giám sát, quyền tối thiểu khả thi |
| Bind Docker socket | Block | Proxy/API authorization được review; không mount socket trực tiếp cho app |
| Host root bind RW | Block | Hầu như không phù hợp app; cần đổi kiến trúc |
| `seccomp=unconfined`/`apparmor=unconfined` | Block | Profile chuyên biệt có bằng chứng, được security approve |
| Public DB/debug port | Block | Chỉ khi có lý do quản trị rõ, firewall/TLS/auth và phạm vi hạn chế |
| Plaintext secret trong Git/Compose | Block + xử lý secret exposure | Không dùng exception thay việc rotate token đã lộ |
| Image không rõ nguồn hoặc tag floating | Block trong release | Có policy exception có hạn nếu artifact identity đã chứng minh bằng cách khác |
| Thiếu memory/PID limits | Review/fail theo policy | Workload đặc biệt cần capacity plan, host enforcement |
| Read-only rootfs chưa bật | Review | Ghi writable path cần thiết, plan hardening |
| Healthcheck chưa có | Review | Job one-shot có lifecycle khác long-running service |

Không cho phép label “false positive” để hợp thức hóa một cấu hình thực sự có rủi ro. Nếu phải chấp nhận rủi ro, dùng ngoại lệ có phạm vi/owner/expiry/mitigation.

### 16.3. CI phải kiểm tra đúng deploy invocation

Giả sử production thực chạy:

```bash
docker compose -f compose.yaml -f compose.production.yaml \
  --profile worker config --quiet
```

Nếu CI chỉ kiểm tra `compose.yaml`, nó có thể bỏ qua override mở port hoặc profile chứa service đặc quyền. Cần:

1. Enumerate mọi deployment combination **được phép**.
2. Ghi thứ tự `-f` và profiles thực tế, không suy từ tên file.
3. Dùng dummy environment phù hợp để validate interpolation.
4. Chạy policy trên resolved configuration của từng combination.
5. Kiểm tra deploy runner/production dùng cùng source/inputs đã approve.
6. Không cho phép một “debug override” không review xuất hiện sau approval.

### 16.4. Source scan, policy scan và runtime audit là ba lớp khác nhau

| Layer | Ví dụ | Bắt được | Không tự bắt được |
|---|---|---|---|
| Source lint/secret scan | Semgrep/gitleaks/tương đương | Secret literal, pattern YAML nguy hiểm | Effective merge/context |
| Config policy | Conftest/OPA, Trivy config, Checkov, custom rules | Privileged, mounts, public ports, resource fields | Image default UID, host enforcement |
| Image security | Trivy/Grype/SBOM/signature | CVE/image misconfig/artifact trust | Host mount/ports Compose |
| Staging runtime audit | Docker inspect, network/permission smoke tests | Effective flags/mounts/ports và app behavior | Security của mọi future runtime state |
| Continuous monitoring | SIEM/runtime telemetry/drift | Config drift, suspicious behavior | Tất cả latent vulnerabilities chưa biết |

Chọn công cụ theo nhu cầu; tên scanner không phải bảo đảm coverage. Các tools khác nhau có rules, defaults và versions khác nhau, nên cần pin version, cập nhật rules và ghi policy snapshot.

### 16.5. Tách trách nhiệm giữa build, release và host

Một pipeline build không nên có toàn quyền production Docker daemon chỉ để thử Compose. Các vai trò nên tách:

- Developer: sửa Compose source, xem feedback trên PR.
- Security reviewer: duyệt risk/exception và policy rules.
- Build identity: build/test/scan/sign candidate artifact trong CI sandbox.
- Release identity: approve/promote digest đã kiểm chứng.
- Deployment operator/GitOps: triển khai theo change đã duyệt.
- Host platform owner: quản lý Docker daemon socket, Linux host, firewall và backups.

Người có quyền nói chuyện với rootful Docker daemon có khả năng cao trên host; giảm blast radius bằng RBAC ở hệ thống quản trị, SSH/daemon API controls, nhóm vận hành phù hợp và isolated runners.

### 16.6. Không in secret để chứng minh CI pass

Artifact evidence nên lưu:

- Hash/commit của Compose source và các override.
- Docker Compose/Engine versions.
- Tên profiles và danh sách biến môi trường (tên, không phải giá trị secret).
- Policy engine version/ruleset revision.
- Sanitized findings với service/field/rule ID.
- Image digests/SBOM references/signature attestation.
- Approval/exception IDs và timestamps.

Không lưu resolved config chứa `environment`/`env_file` production values, raw Docker auth, private key hoặc database password trong job logs/PR comments.

### 16.7. Bảo vệ chính policy

Nếu người viết Compose có thể sửa luôn CI policy và cho phép ignore mọi finding trong cùng PR, gate mất ý nghĩa. Có thể:

- Đặt policy/ruleset trong repository riêng hoặc CODEOWNERS/review bắt buộc.
- Yêu cầu review độc lập khi thay suppression/exception logic.
- Đặt hạn expiry cho ngoại lệ và alert khi hết hạn.
- Dùng CI workflow protected branch/environment.
- Chặn tắt scanner hoặc bỏ qua lỗi với `|| true` trong release pipeline.
- Lưu version của policy và kết quả đánh giá bất biến cùng release evidence.

## 17. Kiểm chứng **sau** khi triển khai trong sandbox/staging

### 17.1. Compose config pass vẫn chưa chứng minh enforcement

YAML được normalize thành công không chứng minh:

- Image default USER non-root.
- Kernel thực thi seccomp/AppArmor/SELinux/cgroup limits.
- Root filesystem thực sự read-only.
- Port chỉ lắng nghe đúng interface hoặc host firewall đã chặn.
- Mount source path/permissions đúng.
- App có healthcheck đáp ứng sau startup.
- Container runtime dùng image digest đúng.

Các kiểm tra runtime nên thực hiện trong staging/sandbox được cấp, **không** làm trên production ngoài change window.

### 17.2. Lệnh quan sát an toàn ở môi trường được cho phép

```bash
# Read-only status; không tạo hoặc xóa container.
docker compose -f compose.yaml -f compose.staging.yaml ps
docker compose -f compose.yaml -f compose.staging.yaml ps -q api
```

Với container ID đã lấy trong staging:

```bash
# ID được lấy từ service api đã được deploy trên sandbox.
CID=$(docker compose -f compose.yaml -f compose.staging.yaml ps -q api)
docker inspect --format '{{.Config.User}}' "$CID"
docker inspect --format '{{.HostConfig.Privileged}}' "$CID"
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' "$CID"
docker inspect --format '{{.HostConfig.NetworkMode}}' "$CID"
docker inspect --format '{{.HostConfig.PidMode}}' "$CID"
docker inspect --format '{{.HostConfig.Memory}}' "$CID"
docker inspect --format '{{.HostConfig.PidsLimit}}' "$CID"
docker inspect --format '{{json .HostConfig.CapDrop}}' "$CID"
docker inspect --format '{{json .HostConfig.SecurityOpt}}' "$CID"
```

Đây là lệnh đọc metadata **có chọn lọc**, tránh in toàn bộ `docker inspect` vì object inspect có thể chứa environment secrets và mount paths. Output vẫn là metadata nội bộ cần bảo vệ. Không tự chạy khi chưa có service và quyền truy cập staging.

### 17.3. Kiểm tra actual network exposure

Trong sandbox Linux host với quyền quan sát được cấp:

```bash
# Xem listener ở host; không thử truy cập IP bên ngoài phạm vi lab.
ss -lnt
docker compose -f compose.yaml -f compose.staging.yaml port api 8080
```

`docker compose port` cần service thực sự publish port và trạng thái phù hợp. Nếu service không publish port, lệnh có thể không trả binding; đó có thể là điều kiện an toàn mong muốn. Kết hợp với firewall/host security group và network inventory để xác minh đường truy cập, cả IPv4 và IPv6.

### 17.4. Kiểm chứng UID, caps, rootfs và writable paths

Hãy lập test plan:

1. Container process chạy với UID/GID nào?
2. Có capability nào ngoài allowlist không?
3. Rootfs đã được mount read-only đúng chưa?
4. App có ghi được đúng `/tmp`, cache/data paths đã cho phép?
5. App bị từ chối khi cố ghi vào đường dẫn chỉ đọc? (thử bằng tác vụ vô hại, không đụng secrets).
6. Không có Docker socket/host root bind hoặc device không cần?
7. Khi app lỗi startup, không ai thêm `privileged` để né test?

Lệnh `docker exec` có thể giúp kiểm tra trong sandbox, nhưng shell có thể không có trong distroless image và một số tác vụ có thể thay đổi state. Thiết kế smoke tests trong application/image hoặc dùng quan sát từ Engine; không lấy lý do “image không có shell” để tăng quyền hoặc cài debugger vào production image.

### 17.5. Resource enforcement và fail behavior

- Dùng `docker stats`/cgroup metrics để xác minh memory/CPU limits phù hợp.
- Kiểm tra PID limit và request concurrency qua load test an toàn trong staging.
- Quan sát OOM/restart behavior và healthcheck state.
- Xác minh tmpfs/mount quotas, volume growth và log rotation.
- Kiểm tra restart không xóa persistent data hoặc khiến service dùng credential cũ.

Không dùng fork bomb, flood network hoặc stress test trên host dùng chung. Capacity tests phải có chủ sở hữu, mức tải và rollback plan.

### 17.6. Kiểm tra image digest và registry evidence

Trước/sau rollout:

1. Ghi digest đã ký/scan trong release record.
2. Lấy image ID/digest mà container runtime đang dùng.
3. So sánh image reference/platform với artifact được kiểm duyệt.
4. Kiểm tra không có local rebuild ngoài pipeline.
5. Kiểm tra volume/port/privilege drift sau restart/recreate.
6. Thiết lập re-scan/rebuild khi vulnerability DB/base advisory cập nhật.

### 17.7. Dấu hiệu cần dừng rollout

- Container có privileged, host PID/network hoặc docker.sock ngoài exception.
- Port database/debug xuất hiện trên host public.
- Lộ token qua config/logs/inspect evidence.
- Image digest không khớp bản phát hành có chữ ký.
- Healthcheck không hợp lệ hoặc service không thể khởi động non-root.
- Resource limit không được enforcement hoặc tạo OOM loop.
- Bind source resolve ra host path nhạy cảm ngoài phạm vi.

Khi phát hiện, dừng rollout, giữ evidence, mở incident/change issue và khôi phục phiên bản được duyệt. Không tự xóa volumes để “reset” nếu chưa phân loại dữ liệu.

## 18. Troubleshooting: vì sao cấu hình và thực tế không khớp?

### 18.1. Ma trận triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Hành động phù hợp |
|---|---|---|
| `config --quiet` PASS nhưng scanner báo privileged | Cú pháp hợp lệ nhưng rủi ro security | Bỏ privileged hoặc exception có owner |
| CI PASS, production public DB port | Khác file override, profile, env hoặc Docker context | Ghi exact invocation, inspect resolved prod config an toàn |
| App không ghi được log/cache | Rootfs read-only, writable path thiếu, UID/GID sai | Dùng stdout/stderr và scoped tmpfs/volume |
| Chạy non-root bị permission denied | File owner/mode hoặc bind mount SELinux label | Chỉnh image/volume quyền hẹp, không bật root/privileged |
| Container bị OOM | Memory limit nhỏ hoặc memory leak | Capacity test, tuning limits, metrics |
| CPU bị nghẽn | Budget quá thấp hoặc noisy neighbor | Đo usage/limits, điều chỉnh theo SLO |
| Healthcheck unhealthy | Probe command không có, URL sai hoặc app chưa ready | Kiểm tra image/probe/timeout và dependency |
| `depends_on` không ngăn DB drop sau startup | Chỉ hỗ trợ startup ordering/health theo implementation | App retries/reconnection và monitoring |
| Database lộ trên mạng | `ports` bind mọi interface hoặc host network | Bỏ host port, network isolation, firewall |
| `expose` được thêm nhưng kết nối không đổi | `expose` không phải firewall/publish rule | Kiểm tra network membership và app auth |
| `internal: true` làm app mất Internet | Network không cho egress như mong muốn | Tách networks, thêm proxy/egress path được duyệt |
| Docker socket `:ro` vẫn nguy hiểm | Socket API không trở thành read-only | Bỏ mount/proxy có authorization |
| Secret có mặt trong config output | `environment`/`env_file` chứa plaintext | Rotate nếu đã lộ, chuyển secret store, redaction |
| Thay secret file nhưng app vẫn dùng giá trị cũ | App không reload, Compose secret source lifecycle khác | Quy trình reload/recreate có kiểm soát |
| Tag image drift | Tag mutable hoặc pull policy khác | Pin/verify digest, rebuild/rollout theo release |
| Service không chạy đúng profile | `COMPOSE_PROFILES`/CLI khác, service có dependencies | Kiểm tra exact command/profile/override |
| Resource limits không có hiệu lực | Docker/Compose version, cgroup support, deploy semantics | Inspect HostConfig/cgroup trên sandbox |
| Ports bị duplicate sau merge | Merge rules khiến binding cũ và mới cùng tồn tại | Review resolved ports, sửa override đúng syntax |
| Bind path bất ngờ | Relative path/symlink/workdir/override | Resolve source trên host, check owner/perms |
| `docker compose down -v` xóa dữ liệu | Volume lifecycle bị hiểu sai | Restore backup, bổ sung change/safety policy |
| SELinux AVC denies | Bind labeling hoặc container policy khác | Kiểm tra audit/policy và mount labels, không disable toàn hệ thống |
| Image có CVE dù Compose “hardened” | Runtime flags không vá dependency | Patch base/dependency, scan image mới |

### 18.2. Sơ đồ quyết định

```mermaid
flowchart TD
  A["Phát hiện bất thường"]
  B{"Compose parse/merge thành công?"}
  C["Kiểm tra YAML, biến, override, profiles"]
  D{"Effective config vi phạm policy?"}
  E["Sửa Compose hoặc quản lý exception"]
  F{"Runtime đúng với config?"}
  G["Kiểm tra Docker context, image digest, inspect/host policy"]
  H["Đánh giá app, secrets, network, resources, logs"]
  I["Re-test staging rồi ghi evidence"]
  A --> B
  B -->|"Không"| C --> I
  B -->|"Có"| D
  D -->|"Có"| E --> I
  D -->|"Không"| F
  F -->|"Không"| G --> I
  F -->|"Có"| H --> I
```

### 18.3. Evidence khi phát hiện drift

| Loại | Thu thập |
|---|---|
| Source/config | Compose commit, override names/order, profiles, env schema |
| Tooling | Compose CLI version, Engine version, Docker context |
| Artifact | Image digest/platform, SBOM, signature/provenance |
| Runtime flags | UID/GID, privileged, cap add/drop, seccomp/LSM, read-only rootfs |
| Host integration | Port bindings, network attachments, volumes, devices |
| Runtime health | Health states, restart counts, OOM, CPU/RAM/PIDs |
| Audit | Who changed config, deployed time, CI approval, incidents |

Không đính kèm toàn bộ resolved config hoặc inspect JSON khi có thể chứa secret values; lưu evidence đã redacted, đủ để reviewer xác minh mà không lộ credential.

## 19. Tình huống thực tế để rèn luyện quyết định

### Tình huống A — Database port vô tình public

Một team thêm `ports: ["5432:5432"]` để developer kết nối Postgres thuận tiện. Khi deploy production, Docker publish port trên host public interface, firewall ở một môi trường khác chưa chặn.

**Nguyên nhân:** Nhầm `ports` cần thiết để API nội bộ kết nối DB. Trên user-defined network, API có thể kết nối DB qua service name và cổng container mà không cần publish host port.

**Khắc phục:** Bỏ DB host port, tách backend network, giới hạn DB user/password, TLS khi phù hợp, kiểm tra actual listener/firewall. Nếu cần truy cập quản trị, dùng bastion/tunnel/service access đã được duyệt thay vì mở cổng trực tiếp.

### Tình huống B — Docker socket mount `:ro`

Một debug service được mount `/var/run/docker.sock:/var/run/docker.sock:ro`. Reviewer nghĩ chế độ ro chỉ cho phép xem container status.

**Nguyên nhân:** `:ro` kiểm soát mount filesystem; các request qua Unix socket tới Docker daemon vẫn có thể chứa thao tác thay đổi tùy daemon/authorization. Socket access trên Docker rootful có thể mang quyền rất cao.

**Khắc phục:** Bỏ socket mount. Nếu cần quan sát, dùng metrics exporter/API proxy có ACL/authorization riêng và giảm API surface. Test quyền trong sandbox, không cho app thông thường điều khiển daemon.

### Tình huống C — Đã non-root nhưng vẫn privileged

Compose có `user: "10001:10001"` và `privileged: true`. Team cho rằng chạy non-root đủ để giảm mọi rủi ro.

**Phân tích:** Non-root user là một lớp, trong khi privileged mở rộng capabilities/devices và giảm isolation; không thể coi hai field bù trừ nhau. Rootless Engine cũng là vấn đề riêng.

**Khắc phục:** Loại privileged, capabilities không cần, dùng no-new-privileges/seccomp/LSM; xác minh permissions và health trong sandbox.

### Tình huống D — Override production mở port nhưng CI chỉ kiểm tra base

`compose.yaml` bind `127.0.0.1:8080`; một override thay port public hoặc giữ thêm binding. CI chỉ scan base file nên report PASS.

**Nguyên nhân:** Review sai input; Compose merge có quy tắc dành riêng cho ports/list. “File an toàn” không đủ nếu effective config khác.

**Khắc phục:** CI resolve đúng chuỗi `-f`, profiles và env; kiểm tra cuối cùng các host IP/ports; record deployment invocation và dùng drift detection.

### Tình huống E — `docker compose config` làm lộ token

Một pipeline in resolved config để debug. File có `environment: API_TOKEN: ...` được inject từ CI secret. Token xuất hiện trong public build logs.

**Nguyên nhân:** Config command là thao tác render, có thể xuất values; masking không phải cơ chế chắc chắn cho mọi dữ liệu đã biến đổi.

**Khắc phục:** Thu hồi/rotate credential lộ, điều tra log viewers/retention, chuyển sang secret store, tránh in resolved values và chỉ lưu evidence redacted. Không chỉ xóa dòng log rồi coi sự cố kết thúc.

### Tình huống F — Healthcheck “unhealthy” trong distroless image

Service chuyển sang distroless và healthcheck vẫn gọi `curl`. Image không có curl; Compose báo unhealthy dù API hoạt động.

**Nguyên nhân:** Probe command phụ thuộc binary không tồn tại trong runtime image.

**Khắc phục:** Dùng healthcheck executable tích hợp vào ứng dụng/image hoặc cơ chế kiểm tra phù hợp; test trước release. Không thêm shell/curl vào image production một cách tùy tiện chỉ để green health.

### Tình huống G — Resource limits không được thực thi

File dùng `deploy.resources.limits.memory` nhưng Docker Engine/Compose implementation ở production không áp dụng như team kỳ vọng. Container chiếm nhiều RAM gây OOM host.

**Nguyên nhân:** Tin YAML mà chưa kiểm tra runtime/cgroup enforcement và khả năng hỗ trợ.

**Khắc phục:** Dùng fields được implementation hỗ trợ, kiểm tra `HostConfig.Memory` và cgroups trong staging, có metrics/alerts và capacity plan.

### Tình huống H — Xóa volume khi cleanup

Runbook có `docker compose down -v` để “reset” dịch vụ. Một môi trường production mất named volume chứa DB state.

**Nguyên nhân:** Không phân loại temporary cache với persistent data và không kiểm soát lệnh phá hủy.

**Khắc phục:** Dừng thao tác, bảo toàn evidence, khôi phục backup theo incident process. Sửa runbook, chặn lệnh destructive trên môi trường quan trọng, đánh dấu volumes stateful, test restore.

### Tình huống I — `internal: true` gây mất egress

API chỉ tham gia backend network `internal`, sau deploy không gọi được external identity provider và healthcheck lỗi.

**Nguyên nhân:** Network segmentation chặn đường egress hợp lệ, không phải lỗi password.

**Khắc phục:** Phân loại traffic, thêm egress path/proxy hoặc network đúng quyền, bảo vệ API nội bộ qua auth. Không bật `network_mode: host` để khắc phục vội.

### Tình huống J — Tag `latest` chạy bản khác nhau giữa hosts

Hai servers dùng cùng Compose file với `image: app:latest`; một host có cache cũ, host khác pull digest mới.

**Nguyên nhân:** Tag mutable và pull/cache behavior khiến artifacts drift. Có thể dẫn đến mismatch SBOM/scan và khó rollback.

**Khắc phục:** Pin image digest đã duyệt; xác minh actual runtime imageID/platform, CI release provenance và rollout/rollback record.

### Tình huống K — Read-only rootfs nhưng app vẫn ghi được data ngoài ý muốn

Container có `read_only: true` nhưng mount `/data` RW từ host và process bị exploit để thay files trên mount.

**Nguyên nhân:** Read-only rootfs không áp cho RW bind/named volumes. Rootfs hardening không tự bảo vệ business data.

**Khắc phục:** Giới hạn mount đến path cần thiết, owner/GID, permission, backup, audit, app authorization và network containment. Nếu chỉ đọc thì đặt `read_only: true` cho mount.

### Tình huống L — Debug profile chạy nhầm production

Debug service trong profile `debug` có host networking và elevated caps. Một deployment script đặt `COMPOSE_PROFILES=debug` trong environment production.

**Nguyên nhân:** CI review default config, không review profile/allowlist và environment drift.

**Khắc phục:** Tách debug Compose riêng khỏi production path, bảo vệ environment variables/CI workflow, enforce policy trên allowed profiles và audit deployment invocation.

### Tình huống M — SELinux chặn bind mount

Trên host bật SELinux, app non-root không đọc được file dù POSIX permissions nhìn hợp lệ. Team muốn tắt SELinux hoặc chuyển privileged.

**Nguyên nhân:** Label/context của mount và policy không cho truy cập.

**Khắc phục:** Xem audit/AVC trong sandbox, xác định path và labeling cần thiết; dùng option relabel đúng, tránh thay context nhạy cảm ngoài scope. Không tắt LSM toàn host để né một mount.

### Tình huống N — Rootless bị hiểu nhầm với Compose user

Team cấu hình `user: "10001"` và tuyên bố runtime hoàn toàn rootless, nhưng Docker daemon vẫn chạy rootful với socket rộng.

**Nguyên nhân:** Nhầm danh tính process trong container với privilege model của Docker Engine.

**Khắc phục:** Đánh giá host daemon/rootless mode, quyền socket, user namespaces và Linux kernel; giữ non-root app cùng các hardening khác nhưng không mô tả sai control.

## 20. Bài tập tự đánh giá

### Bài tập 1 — Phân biệt cấu hình nguồn và cấu hình có hiệu lực

Một ứng dụng dùng `compose.yaml` và `compose.production.yaml`. File base đặt `read_only: true`, override chuyển sang `false`. Hãy mô tả:

1. Vì sao review base file không đủ?
2. Lệnh kiểm tra exact combination mà không deploy.
3. Bằng chứng nào chứng minh production dùng cùng files/profiles/env?
4. Cách CI báo lỗi nếu effective config thiếu read-only?

**Gợi ý:** Dùng `docker compose -f ... -f ... config --quiet` để validate, sau đó policy trên normalized config đã redacted/dummy env.

### Bài tập 2 — Ưu tiên xử lý 10 anti-pattern

Chọn 10 vấn đề trong bảng mục 13. Sắp xếp theo mức độ nguy hiểm trên host production rootful và giải thích phụ thuộc threat model. Không bắt buộc có một thứ tự tuyệt đối; cần chỉ ra vì sao Docker socket, privileged và host root bind thường là critical.

### Bài tập 3 — Non-root và capabilities

Một service chạy root vì cần bind cổng 80 và ghi `/var/log/app`. Đề xuất thay đổi để dùng UID 10001, port 8080 sau reverse proxy, stdout logging, `cap_drop: [ALL]` và no-new-privileges. Nêu các test chứng minh app vẫn hoạt động.

### Bài tập 4 — Docker socket read-only

Giải thích vì sao `/var/run/docker.sock:/var/run/docker.sock:ro` không đảm bảo Docker API read-only. Thiết kế kiến trúc quan sát containers không cần mount socket trực tiếp vào app; nêu authorization, logging và hạn chế API.

### Bài tập 5 — Phân loại filesystem paths

Ứng dụng cần:

- Đọc `/app/config/public.yaml`.
- Ghi `/tmp/uploads` tạm thời.
- Lưu DB data lâu dài.
- Ghi logs để vận hành.
- Đọc database password.

Chọn bind `:ro`, tmpfs, named volume/PVC, stdout/stderr và secret mount tương ứng; ghi owner, quota, backup và rotation.

### Bài tập 6 — Port và network

Một API, database và reverse proxy cùng default network, DB publish host port 5432. Thiết kế frontend/backend networks, bỏ DB port, chỉ bind proxy loopback hoặc public theo policy. Nêu lý do `expose` không phải firewall.

### Bài tập 7 — Debug profile

Một profile `debug` chứa `privileged: true` và `network_mode: host`. Hãy xác định khi nào nó có thể chạy, ai bật profile, cách CI enumerate allowed combinations và giải pháp tách deployment debug khỏi production.

### Bài tập 8 — Quản lý secrets

```yaml
services:
  api:
    environment:
      DB_PASSWORD: EXAMPLE_NOT_REAL_PASSWORD
      REGISTRY_TOKEN: EXAMPLE_NOT_REAL_TOKEN
```

Hãy đánh giá các nơi hai values có thể lộ, viết lại mẫu sử dụng `secrets:` hoặc secret manager, và giải thích sự khác nhau giữa Compose standalone secret file và secret management của orchestrator/cloud.

### Bài tập 9 — Validate Docker Compose

Trong lab, tạo `compose.review.yaml` và chạy chỉ `docker compose config --quiet`. Kết luận tại sao YAML valid vẫn có `privileged: true`. Nêu ít nhất năm rule policy-as-code cần có và kiểm thử một negative scenario.

### Bài tập 10 — Image integrity

Compose dùng `image: app:latest`. Hãy đề xuất quy trình pin digest, kiểm tra image index/platform, SBOM, vulnerability scan, signature/provenance và runtime imageID. Giải thích vì sao pin digest mà không có rebuild/patch cadence vẫn chưa đủ an toàn.

### Bài tập 11 — Cgroup và availability

Một service có resource limits trong `deploy` nhưng host vẫn OOM. Hãy lập kế hoạch kiểm tra Compose/Engine version, cgroup v2 support, runtime HostConfig/cgroup và workload metrics. Không chạy stress test trên host production.

### Bài tập 12 — Healthcheck đúng chức năng

Một image distroless không có shell/curl. Viết đề xuất healthcheck dựa trên executable/endpoint của ứng dụng, thiết kế interval/timeout/retries và giải thích `depends_on` không xử lý reconnection lâu dài.

### Bài tập 13 — Xử lý sự cố secret leak

Một CI job đã in resolved Compose config chứa token. Lập runbook: detect, revoke/rotate, audit viewers, xóa/expire log theo policy, sửa pipeline, bảo vệ artifact và xác minh credential cũ không còn hiệu lực.

### Bài tập 14 — Review override như attacker

Bạn là reviewer và thấy PR chỉ sửa hai dòng trong override: đặt `network_mode: host` cho monitoring service và bind `./data:/data:rw`. Hãy hỏi ít nhất tám câu hỏi về host network, data path, owner, profiles, permission, effective merge, audit và rollback.

### Bài tập 15 — Viết report phê duyệt có điều kiện

Từ file insecure ở mục 13, viết security review report gồm:

- Kết luận BLOCK/CONDITIONAL PASS.
- Critical/high findings với service, field, evidence, owner.
- Remediation plan và migration impacts.
- Các điểm phải test trong sandbox.
- Tên profiles/overrides/env schema và Docker context.
- Image digests, scan/signature/provenance refs.
- Ngoại lệ nào cần approver, expiry và compensating control.
- Tiêu chí cuối cùng để release/rollback.

**Yêu cầu:** Không đánh dấu PASS chỉ vì một linter chạy không lỗi; không dùng thông tin secret thật trong report.

## 21. Checklist tổng hợp trước khi triển khai

Checklist này dùng cho mỗi deployment combination **thực tế**: đúng Compose files, overrides, profiles, environment và Docker context. Mục `Không áp dụng` cần rationale, không tự coi là PASS.

### 21.1. Phạm vi và cấu hình hiệu lực

- [ ] Có thông tin người chịu trách nhiệm deployment/app/platform.
- [ ] Đã chốt exact command, project directory, Docker context, Compose/Engine version.
- [ ] Mọi `-f` được liệt kê đúng thứ tự, các override ngoài Git đã được phát hiện.
- [ ] Profiles được phép trong production có allowlist; debug/maintenance profile không bật tùy tiện.
- [ ] `--env-file`/interpolation schema và default values đã được rà soát.
- [ ] Effective configuration đã được validate bằng `config --quiet` trong môi trường an toàn.
- [ ] Cấu hình cuối cùng đã được policy scan, không chỉ file base.
- [ ] Không in/đính kèm resolved config chứa credential thật vào log/ticket.
- [ ] Có hash/commit của nguồn Compose và deployment invocation để chống drift.

### 21.2. Image và supply chain

- [ ] Mỗi service dùng approved image từ registry tin cậy.
- [ ] Image được pin digest/immutable release theo policy, không dùng floating tag tùy ý.
- [ ] Multi-platform digest và actual host platform được hiểu, SBOM/scan cover đúng target.
- [ ] Image có SBOM, vulnerability/secret scan và provenance/signature phù hợp.
- [ ] Nếu dùng `build:`, đã xác định rõ production có build local hay không.
- [ ] Build context và `.dockerignore` không chứa secrets/private keys/test data nhạy cảm.
- [ ] Build secrets không đi qua Dockerfile `ARG`/`ENV`.
- [ ] Có quy trình rebuild khi base/dependency xuất hiện CVE mới.

### 21.3. Process identity và privilege

- [ ] Kiểm tra image default USER; service có non-root user khi tương thích.
- [ ] Không có `privileged: true` ngoài exception được duyệt.
- [ ] Không có `pid: host`, `ipc: host`, `network_mode: host` không có lý do.
- [ ] Không có `userns_mode: host` hoặc lựa chọn user namespace vô hiệu hóa isolation ngoài policy.
- [ ] Capabilities được giảm; `cap_drop: [ALL]` và `cap_add` tối thiểu khi khả thi.
- [ ] Không có `SYS_ADMIN`, `SYS_MODULE` hoặc capabilities nguy hiểm khác ngoài exception.
- [ ] `no-new-privileges` đã được áp khi phù hợp.
- [ ] Seccomp/AppArmor/SELinux không bị tắt vô lý; profile phù hợp host.
- [ ] Không truy cập Docker daemon/socket không được kiểm soát.
- [ ] Không cấp device/GPU/host IPC/PID namespace chỉ để sửa lỗi permission.

### 21.4. Filesystem và host integration

- [ ] Rootfs read-only khi có thể; mọi đường cần ghi đã được liệt kê.
- [ ] Không mount `/`, `/etc`, `/root`, SSH directory hay Docker socket vào app.
- [ ] Bind mounts được resolve trên host; kiểm tra symlink, owner, mode và SELinux labels.
- [ ] Config public dùng `read_only`; secrets không được mount RW toàn thư mục.
- [ ] Named volumes có classification, ownership, backup/restore và retention.
- [ ] Tmpfs có size/mode phù hợp; không dùng cho dữ liệu cần persistence.
- [ ] Container không thể sửa code/config/deployment files ngoài nhu cầu.
- [ ] Không có `down -v`/prune rộng trong runbook production.

### 21.5. Secrets và environment

- [ ] Không có secret/password/token hard-coded trong Compose source.
- [ ] `.env`/`env_file` được coi là plaintext trừ khi có lớp bảo vệ chứng minh được.
- [ ] Sensitive values được cấp qua secret manager/Compose secrets hoặc integration thích hợp.
- [ ] Chỉ service cần secret mới được nhận; rotation/revoke được thiết kế.
- [ ] Secret source trên host không nằm trong Git/build context/CI artifacts.
- [ ] Docker/Compose debug logs không in secret/env dump.
- [ ] Container inspect/diagnostics có quyền truy cập phù hợp, evidence được redacted.
- [ ] Không sử dụng signing/registry admin credential làm runtime application secret.

### 21.6. Network và service discovery

- [ ] Chỉ proxy/ingress có host ports thực sự cần thiết.
- [ ] Database/cache/admin/debug không publish public port mặc định.
- [ ] Host IP rõ ràng; kiểm tra IPv4 và IPv6 listener.
- [ ] `expose` không bị hiểu nhầm là firewall.
- [ ] Các services được gắn networks theo trust boundary, default network đã được review.
- [ ] `internal` network có egress plan; không làm mất chức năng hợp lệ.
- [ ] DNS/`extra_hosts`/network aliases được kiểm tra khi thay đổi.
- [ ] Host firewall/security groups/reverse proxy/TLS/auth được cấu hình ở lớp tương ứng.

### 21.7. Resource, health và availability

- [ ] CPU/memory/PID budgets được định nghĩa hoặc có ngoại lệ/capacity rationale.
- [ ] Engine/cgroups thực enforce resource constraints trong staging.
- [ ] Có log rotation/retention và quy tắc không log secrets.
- [ ] Data uploads, DB volumes và temp storage có quota/monitoring.
- [ ] Healthcheck phù hợp với image thực, không dùng command không tồn tại.
- [ ] `depends_on` không bị coi là giải pháp retry/HA.
- [ ] Restart/stop signals/grace period và recovery behavior được kiểm thử.
- [ ] Monitoring có alerts cho OOM, restart loops, disk/inodes, unexpected listeners.

### 21.8. CI/CD, release và evidence

- [ ] Policy/linter rule set có version và review độc lập.
- [ ] Scanner/policy failure không bị bỏ qua bằng `|| true` hoặc report rỗng.
- [ ] Insecure profiles/overrides bị chặn ngay cả khi default configuration sạch.
- [ ] Candidate image scan/signature khớp digest deploy.
- [ ] Staging đã kiểm tra runtime UID, privilege, cap, rootfs, mounts, ports, resources.
- [ ] Có owner/approver/expiry cho ngoại lệ, không có suppress vĩnh viễn.
- [ ] Production rollout theo change approval, có rollback plan không làm mất data.
- [ ] Sau deploy có kiểm tra imageID/digest/port/privilege drift.
- [ ] Có lịch review lại khi Docker Engine/Compose/image/host/kernel/policy đổi.

### 21.9. Mẫu bảng quyết định release

| Kết quả | Khi nào dùng | Hành động |
|---|---|---|
| **BLOCK** | Privileged/socket/secret leak/public DB hoặc policy violation nghiêm trọng chưa xử lý | Không deploy; sửa và kiểm thử lại |
| **NEEDS_REVIEW** | Chưa biết image USER, mount scope, healthcheck compatibility hoặc effective limits | Gán owner, bổ sung evidence, chưa tự đánh dấu PASS |
| **CONDITIONAL_APPROVAL** | Có ngoại lệ được người có thẩm quyền duyệt, hạn và mitigation rõ | Deploy trong phạm vi, theo dõi và review hạn |
| **PASS_CONFIGURATION** | Schema, merge và policy static checks đạt | Chuyển sang staging runtime verification |
| **PASS_RUNTIME** | Runtime behavior/privileges/ports/mounts/resource enforcement đạt | Cho phép phát hành theo quy trình release |

Không gộp `PASS_CONFIGURATION` và `PASS_RUNTIME` thành một nhãn “secure”. Tính an toàn còn phụ thuộc image contents, host patching, registry identity, app auth và monitoring liên tục.

## 22. Câu hỏi thường gặp

**1. `docker compose config --quiet` có kiểm tra bảo mật không?**

Không. Nó dùng để validate/resolve cấu hình (tùy version/flags), không đánh giá mọi rủi ro như privileged, host socket, thiếu secrets management hoặc public DB port. Cần policy-as-code và review độc lập.

**2. Một Compose file hợp lệ có thể khai báo `privileged: true` không?**

Có. Hợp lệ về syntax không đồng nghĩa an toàn. Policy của tổ chức mới xác định nên block/escalate field này.

**3. Tôi chỉ review `compose.yaml`, có đủ không?**

Không nếu production dùng thêm `-f` override, profiles, `--env-file`, shell variables hoặc context khác. Phải review effective config của **exact deploy invocation**.

**4. Vì sao `ports: ["8080:8080"]` có thể nguy hiểm?**

Vì host bind không chỉ định IP có thể publish trên mọi interface theo behavior của Engine. Nên chỉ publish cổng thật sự cần, ghi host IP rõ, kiểm tra actual listener/firewall.

**5. `expose` có làm cổng an toàn hơn không?**

`expose` không phải firewall. Containers trên cùng user-defined network thường có thể kết nối nhau qua cổng ứng dụng dù không khai báo `expose`. Cần network segmentation và authentication.

**6. `read_only: true` có bảo vệ cả named volumes không?**

Không. Root filesystem của container có thể chỉ đọc trong khi named volume/bind mount vẫn writable. Phải cấu hình từng mount và bảo vệ app data riêng.

**7. Có nên mount Docker socket ở chế độ ro cho monitoring?**

Không coi `:ro` là an toàn. Unix socket vẫn có thể nhận API calls có tác động. Dùng cơ chế metrics/proxy có authorization được duyệt hoặc tránh mount.

**8. `user: "10001"` có làm Docker Engine rootless không?**

Không. Nó đặt UID của process trong container. Rootless Docker/Podman liên quan daemon/user namespace và host privilege model, phải cấu hình riêng.

**9. `cap_drop: [ALL]` có đủ thay privileged check không?**

Không. Cần xác minh `privileged`, LSM/seccomp, host namespace, devices, mounts và daemon access. Mỗi control giảm một nhóm khả năng riêng.

**10. Vì sao ứng dụng lỗi sau khi bật read-only rootfs?**

App có thể cần ghi tmp/cache/PID/socket/upload. Hãy cấp writable tmpfs/volume hẹp và sửa owner/mode; không tắt hardening toàn bộ chỉ để né lỗi.

**11. Biến môi trường có bảo mật hơn secrets file không?**

Không mặc nhiên. Env có thể lộ qua inspect/debug/process diagnostics và config rendering. Secret file cũng có rủi ro host plaintext và lifecycle; phải chọn cơ chế theo threat model và secret manager.

**12. Compose `secrets:` có mã hóa secret tại rest không?**

Không được giả định như vậy với Compose standalone. Nếu source là local file plaintext, dữ liệu cần được bảo vệ trên host; khác với hệ thống secret manager/orchestrator có cơ chế riêng.

**13. `depends_on` có bảo đảm DB luôn healthy không?**

Không. Nó giúp startup ordering/condition theo version, nhưng app cần retry/reconnection và monitoring khi DB lỗi sau startup.

**14. Có nên dùng `network_mode: host` để giảm độ trễ?**

Chỉ sau khi có đo lường/kiến trúc chứng minh cần, review firewall, port bindings và host attack surface. Với app thông thường, user-defined network an toàn/dễ quản trị hơn.

**15. `deploy.resources` có luôn được Docker Compose áp dụng không?**

Không nên giả định. Semantics tùy Compose implementation, Docker Engine, cgroups và deployment mode. Kiểm tra effective resource limits trên runtime thực.

**16. Pin image digest có giải quyết mọi CVE không?**

Không. Pin digest bảo đảm artifact identity, nhưng artifact đó vẫn có thể chứa CVE. Cần SBOM/scan, refresh base/dependency và phát hành digest mới khi có fix.

**17. Tôi đã chạy image scanner và thấy 0 CVE; Compose đã an toàn chưa?**

Chưa. Scanner image có thể không đánh giá host port, privileged, Docker socket, bind mounts, secret exposure hoặc host kernel. Cần Compose config review và runtime checks.

**18. Nếu logging không có retention thì hậu quả gì?**

Container logs có thể làm đầy host disk/inodes và ảnh hưởng dịch vụ. Cần giới hạn/rotate theo driver và giám sát; đồng thời tránh log secrets.

**19. Vì sao không dùng `docker compose down -v` để dọn lab trên production?**

Flag `-v` có thể xóa volumes chứa dữ liệu quan trọng. Dọn chỉ đúng objects của lab sau khi xác minh owner; production phải có backup, retention và change control.

**20. Làm sao xác minh Compose đã thực sự harden runtime?**

Sau static validation, deploy sandbox/staging có kiểm soát, inspect các field cần thiết (không in env secrets), thử network/permissions/resource behavior, kiểm tra image digest và theo dõi logs/metrics.

**21. Một service cần mở public port thì có phải policy failure không?**

Không nhất thiết. Reverse proxy/ingress có thể cần public listener, nhưng phải có threat model, firewall, TLS, authentication, rate limiting và approval. Database/debug port public thường phải block.

**22. Lint có thể thay security reviewer không?**

Không. Linter bắt patterns nhưng không hiểu hết ảnh hưởng của image, host, data classification và business controls. Kết hợp automation, owner review, runtime verification và exception governance.

## 23. Tài liệu tham khảo và hướng học tiếp

Để triển khai thực tế, đối chiếu phiên bản Docker Compose plugin, Docker Engine, hệ điều hành và registry cụ thể. Các ví dụ trong bài dùng image/digest placeholder hoặc cấu hình **cố ý không an toàn để học**, không phải production-ready deployment.

### 23.1. Docker Compose Specification và CLI

- [Docker Compose file reference](https://docs.docker.com/reference/compose-file/): cú pháp và các service-level options.
- [Docker Compose services](https://docs.docker.com/reference/compose-file/services/): `privileged`, `user`, `cap_drop`, `security_opt`, `ports`, `volumes`, `healthcheck`.
- [Docker Compose networks](https://docs.docker.com/reference/compose-file/networks/): user-defined/internal networks.
- [Docker Compose volumes](https://docs.docker.com/reference/compose-file/volumes/): named volumes và lifecycle.
- [Docker Compose secrets](https://docs.docker.com/reference/compose-file/secrets/): secret declarations và service grants.
- [Docker Compose build specification](https://docs.docker.com/reference/compose-file/build/): `build`, contexts, args và build behavior.
- [Docker Compose deploy specification](https://docs.docker.com/reference/compose-file/deploy/): resource/deploy attributes và semantics.
- [Docker Compose CLI: config](https://docs.docker.com/reference/cli/docker/compose/config/): validation/normalization/config output.
- [Docker Compose profiles](https://docs.docker.com/compose/how-tos/profiles/): activation và service profiles.
- [Docker Compose interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): biến môi trường và precedence.
- [Docker Compose merge](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/): quy tắc override/merge của nhiều file.

### 23.2. Docker Engine và security controls

- [Docker Engine security](https://docs.docker.com/engine/security/): isolation, daemon và security model.
- [Docker Engine rootless mode](https://docs.docker.com/engine/security/rootless/): giảm quyền daemon/containers.
- [Docker seccomp](https://docs.docker.com/engine/security/seccomp/): syscall filtering và default profile.
- [Docker AppArmor](https://docs.docker.com/engine/security/apparmor/): profile-based access controls.
- [Docker resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): CPU/memory và kernel enforcement.
- [Docker logging configuration](https://docs.docker.com/engine/logging/configure/): logging drivers/rotation.
- [Docker bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host path security và permissions.
- [Docker tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): memory-backed temporary storage.
- [Docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): runtime metadata; tránh in nhạy cảm.

### 23.3. Security benchmarks và supply chain

- [CIS Docker Benchmark](https://www.cisecurity.org/benchmark/docker): tham khảo các kiểm soát Docker host/daemon/image/container.
- [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html): hardening containers.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): cấp/lưu/rotate secrets.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): quản trị rủi ro image, registry, runtime và host.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): manifests, digests, layers và multi-platform identity.
- [SLSA](https://slsa.dev/): build provenance và artifact integrity.
- [Open Policy Agent](https://www.openpolicyagent.org/docs/latest/): policy-as-code.
- [Conftest](https://www.conftest.dev/): kiểm tra configuration bằng policy.
- [Trivy](https://trivy.dev/): scan image, IaC/misconfiguration và SBOM theo version.
- [Checkov](https://www.checkov.io/): kiểm tra IaC/Compose misconfig theo rule set.

### 23.4. Từ vựng cần nhớ

| Thuật ngữ | Ý nghĩa ngắn |
|---|---|
| Effective/resolved Compose config | Cấu hình sau merge/interpolation/profile ở một invocation cụ thể |
| Rootless Engine | Daemon/runtime giảm quyền trên host, khác `user` của process |
| Capability | Nhóm quyền Linux có thể cấp/bỏ riêng |
| Seccomp | Lọc syscall |
| AppArmor/SELinux | Mandatory access control |
| Bind mount | Ánh xạ host path vào container |
| Named volume | Storage do Docker quản lý có lifecycle độc lập |
| Docker socket | API điều khiển daemon; rủi ro host control |
| Host port publishing | Đưa cổng container ra host |
| Network segmentation | Phân chia mạng theo trust boundary |
| Image digest | Định danh immutable manifest/OCI artifact |
| Build provenance | Bằng chứng source/build identity và quá trình tạo artifact |
| Healthcheck | Tín hiệu trạng thái app, không thay logic retry/HA |
| Policy-as-code | Quy tắc security được version/test và chạy tự động |
| Drift detection | Phát hiện khác biệt giữa state đang chạy và baseline đã approve |

## Tổng kết

Rà soát Docker Compose trước triển khai không dừng ở việc kiểm tra YAML hợp lệ. Reviewer phải xác định **cấu hình cuối cùng** từ file nguồn, overrides, profiles, biến môi trường và Docker context; sau đó đánh giá quyền process/capabilities, host namespaces, Docker socket, mounts, secrets, port publishing, networks, resources, health, logging và image provenance.

**Những lỗi có thể gây hậu quả lớn nhất** thường là privileged/host socket, bind mounts host nhạy cảm, public database/debug ports, secrets nằm trong environment hoặc logs, image mutable không được kiểm duyệt và quyền host/daemon quá rộng. Các control như non-root, `cap_drop`, `no-new-privileges`, rootfs read-only, networks tách biệt, scoped secrets và resource limits cần được kiểm thử tương thích và **xác minh runtime** — không chỉ được viết trong Compose file.

Một quy trình DevSecOps tốt tạo vòng phản hồi có thể kiểm toán: **PR → resolve cấu hình → static/policy/secret scan → verify image digest/SBOM/signature → staging runtime tests → approval → production rollout → monitoring/drift detection**. Chỉ báo PASS khi evidence thực sự đạt; nếu còn điểm chưa kiểm tra, giữ trạng thái REVIEW/BLOCK hoặc ngoại lệ có owner, hạn và biện pháp bù trừ.
