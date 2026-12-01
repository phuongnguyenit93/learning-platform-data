# Đọc giới hạn hỗ trợ thay vì giả định mọi thuộc tính hoạt động giống nhau

> **Chương:** Khác biệt nền tảng  
> **Module:** DEVOPS_DOCKER_COMPOSE — Sử dụng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck. Thực hành dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo, xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố khi chạy.

Một nhóm viết `compose.yaml` có `deploy.resources.limits.memory`, `depends_on` chờ `service_healthy`, `secrets`, `network_mode: host` và một vài bind mounts. Lệnh `docker compose config --quiet` trả về mã 0. Nhóm kết luận: “Mọi thuộc tính đều được hỗ trợ và hoạt động giống nhau trên Ubuntu, Docker Desktop Windows/macOS, CI runner, Docker Swarm và mọi máy có Docker”.

Kết luận đó **không có đủ cơ sở**. Cấu hình **đúng cú pháp**, được **implementation chấp nhận**, được **runtime áp dụng**, và thực sự **đạt mục tiêu vận hành** là bốn mức bằng chứng khác nhau. Docker Compose Specification mô tả mô hình khai báo; Docker Compose CLI/plugin hiện thực một tập hành vi; Docker Engine, hệ điều hành, kernel, driver, kiến trúc CPU, Docker Desktop backend hoặc nền tảng điều phối khác mới quyết định một số khả năng ở runtime.

Ví dụ, `read_only: true` có thể được Compose chấp nhận nhưng ứng dụng vẫn ghi được vào **volume được mount writable**. Một `mem_limit` được parse không tự chứng minh kernel đã áp hard limit nếu runtime không có controller phù hợp. `host.docker.internal` hoạt động trên Docker Desktop không đồng nghĩa tự có trên mọi Docker Engine Linux. Và `deploy` trong Compose model không bảo đảm một lệnh triển khai bằng công cụ khác sẽ hiểu toàn bộ semantics như nhau.

Nguyên tắc xuyên suốt của bài là: **đọc đúng phạm vi hỗ trợ, xác định phiên bản và backend thực, kiểm tra cấu hình hiệu lực, đối chiếu container/runtime, rồi thử hành vi bằng phép thử nhỏ có kiểm soát.** Không dùng “chạy được trên máy tôi” hoặc “YAML hợp lệ” làm bằng chứng duy nhất để triển khai môi trường quan trọng.

## 1. Mục tiêu và phạm vi bài học

Sau bài học, bạn có thể:

1. Phân biệt **Compose Specification**, **Docker Compose V2 implementation**, **Docker Engine/runtime**, **host/VM/kernel** và **ứng dụng**.
2. Xác định khả năng hỗ trợ bằng tài liệu, yêu cầu phiên bản, command help, ngữ cảnh Docker, cấu hình đã resolve và runtime evidence.
3. Diễn giải đúng kết quả `docker compose config --quiet`: **kiểm tra model**, không chứng minh mọi field được runtime áp dụng hoặc đạt tác dụng mong muốn.
4. Nhận diện các nhóm dễ khác nhau: `deploy.resources`, `mem_limit`, `depends_on`, healthchecks, `profiles`, `secrets`/`configs`, bind mounts, network, `security_opt`, `platform`, `build` và Compose Watch.
5. Phân biệt `docker compose up` trên Docker Engine với `docker stack deploy`/Swarm và những công cụ khác đọc file định dạng tương tự.
6. Kiểm tra feature theo **đúng tổ hợp file, nguồn biến, profile, project và Docker context** dùng khi triển khai.
7. Lập ma trận **feature → giả định → bằng chứng → giới hạn → quyết định GO/NO-GO** có thể dùng trong CI/CD.
8. Chạy lab hai service Linux an toàn, thu bằng chứng về healthcheck, dependency, readonly rootfs, UID và memory limit.
9. Giải thích vì sao sự khác nhau giữa Linux native, Docker Desktop, rootless, cgroup, CPU architecture và network driver có thể làm cấu hình hợp lệ nhưng hành vi khác nhau.
10. Đề xuất fallback hoặc thay đổi kiến trúc khi feature cần thiết **không được hỗ trợ hoặc không thể kiểm chứng**.

**Điều kiện:** Docker Engine/Docker Desktop có Linux containers và Docker Compose V2; truy cập registry để pull `python:3.12-alpine` nếu image chưa có. Lab dùng Bash trên Linux/macOS/WSL, có chỉ dẫn PowerShell cho Windows. Chỉ chạy lab trên Docker daemon **thử nghiệm được phép**, không chạy trên remote production hay máy có dữ liệu quan trọng.

```bash
docker compose version
docker version
docker context show
docker info --format 'OSType={{.OSType}} Arch={{.Architecture}} Name={{.Name}}'
```

Các câu lệnh trong bài thuộc Docker Compose V2 hiện đại, trừ những đoạn được ghi rõ là ví dụ cho công cụ hoặc môi trường khác. **Không suy ra hỗ trợ theo tên hệ điều hành hoặc số phiên bản Compose file `version:`.** Hỗ trợ thật có thể khác theo phiên bản CLI, daemon, Desktop backend, host policy và implementation.

## 2. Bốn tầng của “được hỗ trợ”

### 2.1. Tầng 1 — Đặc tả có định nghĩa trường đó không?

**Compose Specification** định nghĩa model gồm services, networks, volumes, configs, secrets và các thuộc tính khác. Nó là tài liệu tham chiếu để hiểu:

- Trường khai báo có nghĩa gì.
- Kiểu dữ liệu/format nào hợp lệ.
- Cách merge, interpolation và profile có tác động ra sao.
- Có yêu cầu về tính nhất quán giữa hai cách khai báo hay không.
- Chức năng nào phụ thuộc backend/implementation.

Một trường xuất hiện trong Compose Specification **không bảo đảm** mọi công cụ nhận file Compose đã triển khai toàn bộ chức năng đó. Spec và implementation tiến hóa theo thời gian; một phiên bản cũ có thể không nhận một key vừa được thêm.

### 2.2. Tầng 2 — Implementation hiện tại hiểu và xử lý trường đó thế nào?

**Docker Compose V2** (lệnh `docker compose`) khác với:

- Docker Compose V1 cũ (lệnh `docker-compose`, đã lỗi thời).
- `docker stack deploy` trong Docker Swarm mode.
- Các công cụ Compose-compatible bên thứ ba hoặc backend điều phối khác.

Các công cụ có thể cùng chấp nhận YAML na ná nhau nhưng **khác tập trường được hỗ trợ, quy tắc triển khai và lệnh CLI**. Phải đọc tài liệu của **đúng công cụ và đúng phiên bản**; không chuyển thẳng một khẳng định về `docker compose up` sang `docker stack deploy`.

### 2.3. Tầng 3 — Docker Engine/backend/kernel/driver có áp dụng được không?

Một trường có thể được Docker Compose hiểu nhưng hiệu lực còn phụ thuộc:

- Docker Engine/API version và chế độ Linux/Windows containers.
- Linux kernel, cgroup v1/v2, rootless/userns-remap.
- Docker Desktop Linux VM và các cơ chế file sharing, port forwarding.
- Network/storage drivers, SELinux/AppArmor, swap controller.
- CPU architecture, image platform và bộ runtime container.
- Quyền của người gọi Docker/CI runner và chính sách host.

Ví dụ `mem_limit: 256m` nên được kiểm tra bằng `docker inspect .HostConfig.Memory` và cgroup khi cần, **không chỉ dựa vào việc YAML đã parse**.

### 2.4. Tầng 4 — Ứng dụng có đạt hành vi yêu cầu không?

`healthcheck` pass chưa chứng minh có thể xử lý request nghiệp vụ, đăng nhập đúng database, dùng đúng secret hoặc thỏa SLO. `depends_on` chờ DB healthy chưa bảo đảm migration hoàn tất hoặc app tự reconnect khi DB chết về sau. `ports` được publish cũng chưa chứng minh endpoint an toàn vì firewall, reverse proxy và auth nằm ngoài một phần Compose model.

### 2.5. Sơ đồ kiểm chứng nhiều tầng

```text
Yêu cầu vận hành: "Service cần không nhận traffic cho tới khi ready"
                         |
                         v
   [A] Compose Specification có mô tả healthcheck/depends_on?
                         |
                         v
   [B] Docker Compose VERSION này chấp nhận/diễn giải đúng?
                         |
                         v
   [C] Docker Engine thực tạo healthcheck, trạng thái health?
                         |
                         v
   [D] Probe và ứng dụng thực sự phân biệt ready/not ready?
                         |
                 PASS / FAIL / CHƯA CÓ BẰNG CHỨNG
```

Quy tắc ra quyết định: **không nâng “PASS ở tầng A/B” thành “PASS ở tầng C/D” bằng suy đoán**.

## 3. “YAML hợp lệ” chứng minh được đến đâu?

### 3.1. `docker compose config --quiet` rất hữu ích nhưng có phạm vi

```bash
docker compose -f compose.yaml config --quiet
```

Lệnh này kiểm tra và xử lý Compose model theo implementation hiện tại, báo lỗi khi model không hợp lệ trong phạm vi kiểm tra của Compose. Nó giúp tìm lỗi thụt dòng, field/kiểu dữ liệu không được chấp nhận, biến nội suy thiếu và một số mâu thuẫn cấu hình.

Nhưng `config --quiet` **không**:

- Tạo container hoặc khẳng định có image phù hợp.
- Bảo đảm source bind mount thực sự tồn tại trên Docker daemon host.
- Chứng minh kernel áp đúng giới hạn CPU/RAM/swap.
- Kiểm tra secret file có đúng dữ liệu/owner/rotation.
- Chứng minh healthcheck phản ánh readiness nghiệp vụ.
- Đảm bảo DB/broker/network reachable.
- Chứng nhận container bảo mật hoặc image không có CVE.
- Biến một Compose project thành scheduler đa host.

### 3.2. Cần xem cấu hình **đã resolve**

Ví dụ:

```yaml
services:
  web:
    image: "${APP_IMAGE:?APP_IMAGE required}"
    ports:
      - "${BIND_IP:-127.0.0.1}:${PORT:-18099}:8000"
```

Với `BIND_IP=0.0.0.0`, cấu hình hiệu lực khác với giá trị mặc định loopback. Nếu còn dùng nhiều file `-f`, một override có thể bổ sung `ports`, thay `privileged`, thêm mount hoặc đổi image.

Để kiểm tra:

```bash
# Chỉ minh họa: các file phải có thật trong repository tương ứng.
docker compose \
  --env-file env/staging.env \
  -f compose.yaml \
  -f compose.staging.yaml \
  --profile integration \
  config --quiet
```

Lệnh dùng để audit phải có **cùng file list theo thứ tự, env sources, profiles, project và context** như khi deploy. Không chỉ review file base rồi triển khai với override chưa được xem.

### 3.3. Đừng in toàn bộ resolved config nếu có secrets

`docker compose config` hoặc `config --format json` có thể chứa environment values đã nội suy, đường dẫn nội bộ hoặc thông tin nhạy cảm. `config --environment` có thể đưa nguồn biến nội suy ra màn hình. Trong CI:

- Dùng `config --quiet` để kiểm tra cấu trúc không in giá trị.
- Dùng `config --images` hoặc các kiểm tra **chọn trường** khi chỉ cần tên image.
- Nếu policy scanner cần JSON, truyền qua kênh được bảo vệ và **không in bản raw ra log**.
- Không nhúng password/token thật vào tài liệu hay ví dụ học.

## 4. Quy trình “đọc giới hạn hỗ trợ” trước khi dùng một thuộc tính

### 4.1. Ghi danh tính đầy đủ của môi trường

```bash
docker context show
docker version
docker compose version
docker info --format 'OSType={{.OSType}} Arch={{.Architecture}} CPUs={{.NCPU}} Mem={{.MemTotal}}'
```

Ghi vào hồ sơ thay đổi: OS client, Docker Engine version, Compose V2 version, Docker context/daemon, Linux/Windows container mode, architecture, Docker Desktop/backend/rootless nếu có, cgroup/driver liên quan và network/storage driver đang dùng. Đừng lưu endpoint có credential hoặc dump toàn bộ environment vào log.

### 4.2. Đọc tài liệu đúng nguồn theo trình tự

1. **Compose Specification:** ý nghĩa/giới hạn của key ở model.
2. **Docker Compose CLI/reference + release notes:** lệnh/option được hỗ trợ từ phiên bản nào, có caveat không.
3. **Docker Engine/driver docs:** field được ánh xạ vào API/HostConfig hay yêu cầu kernel, storage, networking nào.
4. **Docker Desktop/WSL/macOS/Windows docs:** tính năng nào được chuyển tiếp qua VM/backend và có ràng buộc không.
5. **Docs của orchestrator khác:** nếu không dùng `docker compose up`, phải đọc chính công cụ đích, không tự áp Compose behavior.
6. **Bằng chứng runtime:** tạo thử workload nhỏ đúng platform, inspect state và đo hành vi.

### 4.3. Tra cứu command help thay vì nhớ theo thói quen

```bash
docker compose --help
docker compose config --help
docker compose up --help
docker compose run --help
docker compose watch --help
```

Nếu lệnh/flag không tồn tại hoặc báo lỗi trên phiên bản đang dùng, **không tự thay bằng flag của một công cụ khác**. Tài liệu mới nhất trên website có thể mô tả feature chưa có trong một máy CI đang dùng bản cũ; cần khóa/nâng cấp phiên bản hoặc thiết kế fallback.

### 4.4. Ghi rõ mức độ hỗ trợ

| Trạng thái review | Ý nghĩa |
|---|---|
| **SUPPORTED + VERIFIED** | Docs đúng implementation/phiên bản và runtime test phù hợp đạt |
| **SUPPORTED, NOT VERIFIED** | Có mô tả/hỗ trợ dự kiến nhưng chưa có bằng chứng trên host mục tiêu |
| **SUPPORTED WITH CONDITIONS** | Chỉ phù hợp với version, OS, driver, quyền hoặc chế độ cụ thể |
| **NOT SUPPORTED** | Tài liệu/CLI/runtime xác định không có feature yêu cầu |
| **UNKNOWN** | Chưa đủ bằng chứng; không được gán mặc định là “có” |
| **FALLBACK APPROVED** | Có thiết kế khác đáp ứng cùng yêu cầu và đã được kiểm tra |

Với chức năng quan trọng như bảo vệ dữ liệu, host networking, security isolation hoặc failover, **UNKNOWN là NO-GO**, không phải “cứ chạy lên xem có lỗi không”.

## 5. Đọc ma trận support đúng: môi trường nào và thao tác nào?

### 5.1. Không trộn ba loại câu hỏi

| Câu hỏi | Ví dụ | Nơi tìm câu trả lời |
|---|---|---|
| **Syntax** | `mem_limit` chấp nhận `256m` không? | Compose Specification / `config` |
| **Implementation** | Docker Compose V2 phiên bản này có `watch`/`--wait` không? | Compose version/help/release notes |
| **Runtime/behavior** | Kernel có enforce hard limit không? | Engine capabilities, HostConfig, cgroup, phép thử |

Các cột này không tương đương. Nhiều vấn đề triển khai xảy ra vì nhóm chỉ kiểm tra cột đầu tiên.

### 5.2. Ma trận tổng quan để biết **cần kiểm chứng gì**

| Nhóm thuộc tính | Có thể bị giới hạn bởi | Bằng chứng cần |
|---|---|---|
| `deploy.resources` / `mem_limit` / `cpus` | Compose implementation, Engine, cgroup, swap, mode triển khai | Config đã resolve + HostConfig + cgroup/metrics |
| `depends_on` điều kiện | Compose implementation/version, healthcheck thực, loại lệnh triển khai | Help/docs + container timeline + exit/status |
| `healthcheck` | Có executable trong image, kernel/runtime, probe semantics | `docker inspect .State.Health` + logs + test ứng dụng |
| `profiles` | Compose model/service targeting và invocation | `config --profiles`/`--services` với đúng args |
| `secrets` / `configs` | Local file source, backend mount, quyền/rotation | Runtime mount, user quyền đọc, secret owner/policy |
| `ports` / `network_mode` | Linux/Desktop/Windows, driver/IPv6, remote daemon | `PortBindings` + reachability/firewall |
| `volumes` / bind mounts | Filesystem daemon host, Desktop sharing, SELinux/rootless | Resolved source + `.Mounts` + đọc/ghi thực |
| `privileged` / `cap_add` / `security_opt` | Linux/Windows, kernel, host policy/rootless | HostConfig, process capabilities, kiểm thử đúng mục tiêu |
| `platform` / image | OS/architecture manifest, runtime emulation | Image manifest + local OS/Arch + test binary |
| `build` / `pull_policy` | Compose version, Buildx/BuildKit, registry, network | Resolved model, build logs, image digest |
| `develop.watch` | Compose version, watcher/file-sharing, project layout | Version/help + sync/rebuild smoke test |
| Scale / rolling / failover | Một Engine so với orchestrator nhiều node | Số replica, node placement, node-loss/rollout test |

**Đây là ma trận hướng dẫn kiểm tra, không phải bảng tuyên bố mọi feature có hoặc không có trên một OS cụ thể.** Hỗ trợ được đánh giá theo phiên bản và môi trường của hệ thống đang dùng.

## 6. `deploy.resources`, `mem_limit` và tài nguyên: chấp nhận YAML không đủ

### 6.1. Ví dụ hai cách biểu diễn

```yaml
services:
  worker:
    image: example/worker:demo
    mem_limit: 512m
    mem_reservation: 256m
    cpus: 0.50
```

```yaml
services:
  worker:
    image: example/worker:demo
    deploy:
      resources:
        limits:
          memory: 512M
          cpus: "0.50"
        reservations:
          memory: 256M
```

Đây là **hai ví dụ minh họa**, không có image `example/worker:demo` để chạy lab. `mem_limit`/`mem_reservation` là thuộc tính service; `deploy.resources` nằm trong Compose Deploy Specification. Với một số backend/implementation, cách áp dụng phần `deploy` có thể khác hoặc không đầy đủ. Không kết luận `deploy` bị bỏ qua hay được áp dụng trên **mọi** Compose V2 chỉ dựa trên kinh nghiệm từ phiên bản khác.

### 6.2. Khi dùng cả hai phải nhất quán

Nếu cùng khai báo `mem_limit` và `deploy.resources.limits.memory`, giá trị phải **nhất quán** theo Compose Specification. Không tạo hai hard limits mâu thuẫn để “phòng trường hợp nền tảng này đọc key A, nền tảng khác đọc key B” — điều đó gây mơ hồ về policy.

**Đọc tài liệu implementation để chọn một cách khai báo chính**, sau đó kiểm tra runtime trên chính target platform. Trong nhiều trường hợp Docker Compose V2 local có thể ánh xạ resource constraints xuống Docker Engine; không coi hành vi đó là lời hứa cho mọi công cụ tương thích Compose.

### 6.3. Soft reservation không phải đặt trước RAM

`mem_reservation: 256m` hoặc reservations ở tầng deploy không có nghĩa hệ điều hành đã khóa 256 MiB vật lý chỉ dành riêng cho service. Hard limit, soft reservation, scheduling request và actual usage là các ý nghĩa khác nhau tùy nền tảng.

Nếu đang tính capacity, cần hỏi: platform có scheduler dùng reservation cho placement không? Container có được cgroup hard limit không? Host/VM có đủ headroom không?

### 6.4. Kiểm chứng hiệu lực

Trên một container được tạo trong môi trường được phép:

```bash
docker inspect --format \
  'memory_bytes={{.HostConfig.Memory}} cpu_quota={{.HostConfig.CpuQuota}} cpu_period={{.HostConfig.CpuPeriod}}' \
  CONTAINER_ID
```

`HostConfig.Memory` cho biết hard memory limit Docker đã cấu hình cho container. Muốn xác minh enforcement sâu hơn, kiểm tra cgroup v1/v2 và số liệu runtime trên host được phép. Không ép host cạn RAM để “chứng minh” giới hạn; dùng kiểm tra nhẹ, an toàn và documentation.

### 6.5. Swap và container platform

`memswap_limit` thường diễn tả giới hạn memory cộng swap theo semantics của Docker Engine Linux khi được hỗ trợ; khả năng thực tế phụ thuộc host swap và accounting. Trong Docker Desktop, container Linux nằm trong backend VM có budget khác RAM vật lý của laptop.

**Không dùng con số trong Compose model làm bằng chứng** rằng swap đang hoạt động hoặc sẽ ngăn OOM. Kiểm tra HostConfig/cgroup, Docker Desktop backend và chính sách host.

## 7. `depends_on`, healthcheck và các điều kiện khởi động

### 7.1. Ngắn gọn không đồng nghĩa “đã ready”

```yaml
services:
  api:
    image: example/api:demo
    depends_on:
      - db
```

Ví dụ này diễn tả phụ thuộc khởi động, nhưng **không tự chứng minh DB đã sẵn sàng nhận SQL**. Container có thể đã running trong khi database vẫn đang recovery, tạo schema hoặc chưa mở listener.

### 7.2. Long syntax và `service_healthy`

```yaml
services:
  api:
    image: example/api:demo
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app"]
      interval: 5s
      retries: 10
```

Đây là **fragment minh họa**, thiếu config bootstrap PostgreSQL và chưa thể chạy độc lập. Trên Docker Compose hỗ trợ semantics này, `api` chờ `db` đạt trạng thái healthy theo probe được định nghĩa.

**Những điều vẫn cần hiểu:**

- `pg_isready` là phép thử trạng thái kết nối database, không chứng minh migration/schema/authorization đầy đủ.
- Probe phải dùng executable thật sự có trong image.
- `service_healthy` quyết định điều kiện khởi động; nó không bảo đảm app **tự reconnect** khi DB chết về sau.
- `docker stack deploy` và các orchestrators khác **không mặc nhiên** thực hiện cùng điều kiện `depends_on` như Docker Compose V2.

### 7.3. `service_completed_successfully` cho init job

```yaml
services:
  api:
    image: example/api:demo
    depends_on:
      migrate:
        condition: service_completed_successfully

  migrate:
    image: example/migrate:demo
    command: ["migrate", "up"]
    restart: "no"
```

Mục tiêu: chờ job init/migrate **exit 0**, khác với chỉ chờ `running` hoặc `healthy`. Cần implementation có hỗ trợ điều kiện này. Hơn nữa migration phải idempotent, có chính sách schema compatibility và không chạy đồng thời trên nhiều release không kiểm soát.

### 7.4. `restart: true` dưới `depends_on` không phải restart policy

Trong long syntax của `depends_on`, một số phiên bản Compose hỗ trợ khóa `restart: true` để **Compose chủ động khởi động lại dependent** sau một số thao tác update/restart dependency **do Compose điều khiển**. Nó **không đồng nghĩa** container runtime tự restart app bất cứ khi nào DB crash hoặc OOM.

Tương tự, `required: false` cho dependency là feature có ràng buộc phiên bản. Trước khi dùng, phải xem docs/version; không dựa vào `version: "3"` hoặc copy snippet mới nhất mà không kiểm chứng.

### 7.5. Unhealthy không tự kích hoạt Docker restart policy

Container `running (unhealthy)` vẫn có process đang chạy. Docker `restart: always`/`unless-stopped` thường dựa vào **container process exit**, không mặc nhiên restart chỉ vì healthcheck unhealthy. Nếu cần recovery theo readiness, thiết kế app/lifecycle/controller/alert riêng.

## 8. `profiles` và lựa chọn service không phải security isolation

### 8.1. Một service tùy chọn

```yaml
services:
  web:
    image: python:3.12-alpine

  debug:
    image: alpine:3.20
    profiles: ["debug"]
```

Profile cho phép chọn service nào tham gia model/command theo invocation. Khi không bật `debug`, service profile `debug` thường không được khởi động cùng default services. Tuy nhiên người vận hành vẫn có thể **bật profile hoặc target trực tiếp**.

### 8.2. Phân biệt liệt kê với kích hoạt

```bash
docker compose -f compose.yaml config --profiles
docker compose -f compose.yaml config --services
docker compose --profile debug -f compose.yaml config --services
```

Những lệnh này là **mẫu** cho repository có profile `debug`, không phải lab ở phần sau. `config --profiles` liệt kê tên profile được khai báo; nó **không có nghĩa mọi profile đều active**. `--services` phụ thuộc model/invocation đang xét.

### 8.3. Profile có phụ thuộc chéo

Nếu service trong profile A phụ thuộc service chỉ thuộc profile B, model có thể không hợp lệ hoặc không chạy được khi lựa chọn profile không kích hoạt được dependency. Kiểm tra **đúng tổ hợp profile** trong CI, không chỉ tổ hợp mặc định.

Profile **không** phải RBAC, firewall, sandbox, secret isolation hoặc cách bảo đảm debug service không bao giờ được bật ở production. Review mọi service có thể được tạo bởi pipeline thật, kể cả optional services.

## 9. `secrets` và `configs`: cùng tên nhưng không cùng cơ chế ở mọi backend

### 9.1. Compose local: nguồn secret file cần được bảo vệ

```yaml
services:
  api:
    image: example/api:demo
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Đây là fragment minh họa, **không tạo hay dùng password thật trong lab**. Docker Compose local có thể cấp secret cho container qua file mount như `/run/secrets/db_password`. Việc tạo file trên host, quản lý owner/permission/backup và rotation vẫn là trách nhiệm vận hành.

**Không kết luận “secret đã được mã hóa tập trung” chỉ vì YAML có `secrets:`.** Swarm secrets/secret manager/cloud secret provider có cơ chế, lifecycle và quyền khác với Compose local file-backed secrets.

### 9.2. `configs` và metadata của file được mount

```yaml
services:
  api:
    image: example/api:demo
    configs:
      - source: api_config
        target: /app/config.yaml
        uid: "103"
        gid: "103"
        mode: 0440

configs:
  api_config:
    file: ./config/api.yaml
```

Ví dụ này **không được phép kết luận luôn** container sẽ thấy UID 103, GID 103 và mode 0440 trên mọi host. Trong Docker Compose local với `file` source, file-backed configs có thể được triển khai qua bind mount, và các thuộc tính `uid`/`gid`/`mode` **không nhất thiết được thực thi như kỳ vọng**. Một số hạn chế này được ghi rõ trong tài liệu Compose Specification cho implementation local.

Nếu ứng dụng yêu cầu quyền chính xác cho config/secret, phải:

1. Kiểm tra tài liệu đúng backend/Compose version.
2. Inspect mount và stat file **bên trong container**.
3. Kiểm tra process UID/GID thực tế có thể đọc file không.
4. Không dùng `chmod 777` hoặc mount secrets rộng làm workaround.
5. Chọn cơ chế phân phối secret/config khác nếu yêu cầu không đạt.

### 9.3. `external: true` không tự tạo tài nguyên

Một `external` secret/network/volume tham chiếu tài nguyên nằm ngoài project. Nếu tài nguyên không tồn tại trên backend đích hoặc user thiếu quyền, deployment có thể fail dù model parse hợp lệ.

**Quản lý vòng đời và ownership** của external resources độc lập; đừng nhầm tên giống nhau ở hai daemon với cùng dữ liệu hoặc cùng quyền truy cập.

## 10. Bind mounts, named volumes và giới hạn filesystem

### 10.1. Bind source nằm ở nơi Docker daemon truy cập được

```yaml
services:
  web:
    image: python:3.12-alpine
    volumes:
      - type: bind
        source: ./fixtures
        target: /fixtures
        read_only: true
        bind:
          create_host_path: false
```

Trên Linux Engine local, `./fixtures` được Compose resolve từ base path và daemon thường truy cập được host directory đó. Trên Docker Desktop macOS/Windows, file-sharing/WSL integration phải đưa source tới Linux VM. Trên remote daemon, client không tự upload file từ laptop. Một số Compose implementations từ chối relative bind paths khi triển khai tới non-local runtime, phù hợp với quy tắc của đặc tả.

### 10.2. Short syntax có rủi ro tạo source còn thiếu

```yaml
volumes:
  - ./config:/app/config:ro
```

Với short syntax, Compose có thể tạo một thư mục host khi source không tồn tại để tương thích hành vi cũ. Khi đó một typo đường dẫn có thể tạo **directory rỗng**, che file có sẵn trong image và gây lỗi app khó chẩn đoán.

Long syntax `bind.create_host_path: false` giảm rủi ro đó. Nhưng hỗ trợ flag và quyền filesystem phải được kiểm tra theo implementation; `config --quiet` chưa xác nhận source thật tồn tại trên daemon.

### 10.3. Named volume không là thư mục bên cạnh YAML

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data: {}
```

Ví dụ cấu trúc này thiếu bootstrap DB. Named volume được Docker volume driver quản lý; location và khả năng chuyển dữ liệu phụ thuộc Docker daemon/backend. Trên Docker Desktop volume thường nằm trong Linux VM/backend; trên remote host nó thuộc remote daemon/driver.

Named volume giúp khai báo bền vững hơn so với hard-code path laptop, nhưng **không tự làm state di động sang host khác**. `down --volumes` có thể xóa dữ liệu, không dùng làm bước troubleshoot tùy tiện.

### 10.4. SELinux, bind propagation và filesystem flags

Những tùy chọn như SELinux `z`/`Z`, propagation mode, read-only mounts và file-sharing consistency có thể chịu giới hạn Linux kernel, Desktop backend, rootless hoặc storage driver. Không thử relabel directory hệ thống để “sửa quyền” khi chưa có host policy.

Trên môi trường không có SELinux, cờ relabel có thể không mang ý nghĩa giống host SELinux. Trên Docker Desktop, behavior file sharing không tương đương mọi Linux native filesystem. **Đọc docs platform và xác minh một mount thật**, không kỳ vọng các tùy chọn filesystem có semantics phổ quát.

## 11. Networking: `ports`, host mode, DNS và IPv6

### 11.1. Port publish không chỉ là một cặp số

```yaml
services:
  api:
    image: example/api:demo
    ports:
      - "127.0.0.1:18109:8000"
```

Đây là ví dụ cú pháp. Nó yêu cầu Docker publish container port `8000` trên loopback host port `18109`. Nhưng “host” là nơi daemon/network backend cung cấp endpoint:

- Linux Engine local: host Linux.
- Docker Desktop: Desktop chuyển tiếp endpoint từ Linux backend/VM tới Windows/macOS host theo cơ chế hỗ trợ.
- Remote Docker context: endpoint ở **remote daemon host**, không tự mở ở laptop CLI.

`"18109:8000"` không mặc định là loopback-only. Nếu bỏ host IP, có thể publish rộng hơn theo default/bind behavior của daemon; kiểm tra HostConfig.PortBindings/firewall và chính sách truy cập thực tế.

### 11.2. `network_mode: host` có ràng buộc platform

```yaml
services:
  collector:
    image: example/collector:demo
    network_mode: host
```

Trên Linux Engine, host network dùng network namespace của host Linux theo semantics driver. Trên Docker Desktop Windows/macOS, daemon nằm trong Linux VM và host networking có thể chỉ được hỗ trợ khi **bật feature ở phiên bản phù hợp**, với giới hạn khác Linux native.

Không thêm `ports` rồi mong host network xử lý như bridge; trong host network mode, việc publish ports không hoạt động theo cách của bridge. Đây là ví dụ cần đọc docs/phiên bản trước khi thiết kế monitoring agent hoặc proxy đặc biệt.

### 11.3. `host.docker.internal` không phải service DNS chung

Docker Desktop thường cung cấp hostname `host.docker.internal` để container nói chuyện với dịch vụ trên host. Trên Docker Engine Linux, hostname này **không mặc nhiên** tồn tại trên mọi cấu hình.

Một lựa chọn khi Linux Engine/Compose hỗ trợ:

```yaml
services:
  client:
    image: python:3.12-alpine
    extra_hosts:
      - "host.docker.internal:host-gateway"
```

Đây là fragment minh họa; còn phải kiểm tra network mode, host gateway, firewall và **địa chỉ mà host service lắng nghe**. Nếu API kết nối database Compose service `db` cùng network, dùng `db:5432`, không dùng `localhost` hoặc `host.docker.internal`.

### 11.4. `internal: true`/IPv6/driver không tự có nghĩa bảo mật toàn diện

`networks.*.internal` có ý nghĩa tạo mạng nội bộ theo driver/backend phù hợp; **không phải chứng nhận container không thể tiếp cận mọi tài nguyên khác qua các interface/mount/service khác**. IPv6, DNS, driver options và networking trên Desktop có thể khác với Linux native.

Với yêu cầu cô lập thật, kiểm tra network interfaces/routes, egress behavior, firewall và quyền truy cập dịch vụ. Không dùng `network_mode: host` như workaround nhanh cho vấn đề DNS trong ứng dụng.

## 12. Quyền Linux, `security_opt`, rootless và Windows containers

### 12.1. Linux-specific options không thể giả định trên mọi OS

```yaml
services:
  api:
    image: python:3.12-alpine
    user: "65534:65534"
    cap_drop: [ALL]
    security_opt:
      - "no-new-privileges:true"
    read_only: true
    pids_limit: 128
```

Các thuộc tính này liên quan Linux process/security/container isolation khi chạy Linux containers. Docker Engine/kernel/rootless mode và host security profiles quyết định chi tiết. Trên Windows containers, Linux capabilities, seccomp và một số đường dẫn/process semantics **không có ý nghĩa tương đương**.

### 12.2. Đọc kết quả, không chỉ đọc key

Với container Linux đã tạo:

```bash
docker inspect --format \
  'user={{.Config.User}} readonly={{.HostConfig.ReadonlyRootfs}} privileged={{.HostConfig.Privileged}} pid_limit={{.HostConfig.PidsLimit}}' \
  CONTAINER_ID
```

Kiểm tra theo yêu cầu bảo mật cụ thể:

- Process thực chạy UID/GID gì?
- Root filesystem readonly có mount nào writable?
- `cap_add`/`cap_drop` và `security_opt` có áp dụng cho đúng container?
- Rootless/user namespace có ảnh hưởng quyền source file/device không?
- Host có SELinux/AppArmor/seccomp profile được bật và enforced không?

**Đặc biệt:** Mount Docker socket `/var/run/docker.sock` vào workload (kể cả dạng read-only mount) có thể cấp khả năng điều khiển Docker API nếu socket permissions cho phép. Đừng dùng mount socket để vượt limitation của builder/CI khi chưa đánh giá quyền.

### 12.3. `privileged: true` không phải công tắc sửa mọi lỗi

Nếu service fail `Permission denied` trên Docker Desktop hoặc Linux, việc bật `privileged` có thể tăng rủi ro nghiêm trọng mà vẫn **không khắc phục** source path không tồn tại, network routing sai hoặc image architecture không phù hợp. Hãy xác định nguyên nhân bằng log/inspect, rồi cấp đúng quyền tối thiểu.

## 13. Image OS/architecture, `platform` và emulation

### 13.1. Cùng tag có thể chọn image khác theo kiến trúc

```text
python:3.12-alpine (manifest/index)
  |
  +-- linux/amd64 -> manifest và image config cho x86_64
  |
  +-- linux/arm64 -> manifest và image config cho ARM64
```

Linux server x86_64 và Mac Apple Silicon có thể pull **cùng tag** nhưng chọn hai platform-specific manifests. Local image IDs có thể khác dù cùng release index digest. Không lấy việc IDs khác làm bằng chứng một máy đã build sai.

### 13.2. Xác nhận platform support

```bash
docker info --format 'OSType={{.OSType}} Arch={{.Architecture}}'
docker buildx imagetools inspect python:3.12-alpine
```

Lệnh `imagetools inspect` đọc manifest ở registry khi có Buildx/network/registry access; hỗ trợ platform phụ thuộc publisher. Nếu có image local:

```bash
docker image inspect --format '{{.Os}}/{{.Architecture}}' python:3.12-alpine
```

`docker image inspect` cho biết platform của image local, **không liệt kê mọi manifest của tag trên registry**.

### 13.3. `platform: linux/amd64` có điều kiện

```yaml
services:
  api:
    image: example/api:release
    platform: linux/amd64
```

Khi chạy trên ARM64, dòng này có thể yêu cầu emulation phù hợp, với giới hạn hiệu năng/tương thích. Nếu không có emulation hoặc image/binary phù hợp, container có thể fail `exec format error`/manifest resolution.

Đừng cố ép `platform` trên toàn project để sửa một image đơn lẻ. Ưu tiên multi-platform image được kiểm thử trên architectures thực sự cần hỗ trợ. Đối với production, kiểm tra **image digest/index, manifest per platform và behavior**.

### 13.4. Buildx và Compose Build Specification

`build` mô tả nguồn build, nhưng khả năng thực thi build đa kiến trúc, cache, secrets at build time hoặc attestations phụ thuộc BuildKit/Buildx, phiên bản và builder. Một runner có lệnh `docker compose build` không tự có đủ capability để push multi-platform image index.

Nếu deployment chỉ cần image đã phê duyệt, ưu tiên `image: repo@sha256:...` và bỏ `build` khỏi Compose model production. Không build lại khác nhau theo môi trường rồi giả định kết quả staging chứng minh production artifact.

## 14. `build`, `pull_policy` và `develop.watch`: cú pháp không bảo đảm workflow

### 14.1. `image` và `build` phục vụ hai giai đoạn khác nhau

```yaml
services:
  api:
    build:
      context: .
    image: local/api:dev
```

Phù hợp local development, nhưng nếu pipeline staging/prod gọi `docker compose up --build` từ source khác nhau, artifact có thể thay đổi. Một tag `image` không biến build thành bất biến.

### 14.2. `--no-build` không cấm pull

| Lệnh | Ý nghĩa chính | Điều không chứng minh |
|---|---|---|
| `docker compose build` | Build image từ `build` khi được cấu hình | Image đã được kiểm thử/phê duyệt |
| `docker compose up --build` | Yêu cầu build trước khi start | Cùng digest với staging/prod |
| `docker compose up --no-build` | Không build service images trong lệnh `up` | Không pull image, tag không đổi |
| `docker compose pull` | Pull images từ registry theo model | Image đã qua security approval |
| `docker compose config --images` | In image references hiệu lực | Container thật đang chạy đúng digest |

`pull_policy` có các lựa chọn theo Compose Specification/implementation để kiểm soát thời điểm pull, nhưng **không làm tag mutable thành immutable**. Khi yêu cầu chính xác artifact, khóa bằng approved registry digest và runtime verification.

### 14.3. Compose Watch là tính năng theo phiên bản và workflow dev

`develop.watch` và `docker compose watch` giúp sync/rebuild source trong development khi Compose V2 implementation hỗ trợ. Nhưng version, file-sharing/backend, rule/action và process reload vẫn phải kiểm tra.

Ví dụ ý tưởng:

```yaml
services:
  api:
    build: .
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app/src
        - action: rebuild
          path: ./Dockerfile
```

Đây là **fragment**, cần Dockerfile/source thực. Không dùng nó làm production artifact distribution mechanism hoặc giả định mọi Compose-compatible implementation đều hỗ trợ Watch.

## 15. `restart`, stop behavior, health và scheduler

### 15.1. Docker restart policy là của container trên daemon

```yaml
services:
  api:
    image: example/api:demo
    restart: unless-stopped
    stop_grace_period: 30s
```

`restart: unless-stopped` do Docker Engine áp trên host/daemon đang chạy. Nó không tự đặt container lên host B nếu host A mất nguồn. `stop_grace_period` điều chỉnh khoảng chờ khi dừng process; app vẫn phải xử lý `SIGTERM`/shutdown an toàn.

`healthcheck` đánh giá sức khỏe container, nhưng Docker restart policy **không mặc nhiên restart container chỉ vì unhealthy**. Không đồng nhất các trạng thái running/healthy/ready với nhau.

### 15.2. Scale trên một daemon khác với orchestration nhiều node

```bash
docker compose up -d --scale worker=3
```

Khi service hỗ trợ scale (không `container_name` cố định hoặc host-port conflict), Docker Compose có thể tạo ba containers **trên cùng Docker Engine**. Lệnh này không tự cung cấp:

- Multi-node scheduling và host-failure rescheduling.
- Autoscaling theo CPU/RPS/queue.
- Rolling update có availability budget/traffic split xuyên host.
- Data replication cho database/volume.

### 15.3. Đọc docs **đúng lệnh triển khai**

`docker compose up` sử dụng Compose V2 implementation theo mô hình tương tác với Docker Engine. `docker stack deploy` sử dụng **Swarm mode** với ngữ nghĩa và tập trường khác; một số mục như `depends_on` không được dùng theo cách Compose startup order. Kubernetes cũng không tự đọc toàn bộ Compose file như một contract triển khai.

**Không nói “Docker hỗ trợ feature này” mà không ghi rõ Docker Compose V2 local, Swarm, Kubernetes hay backend nào.**

## 16. Lab an toàn: quan sát từ model đến runtime

### 16.1. Mục tiêu lab

Lab dùng hai service `web` và `probe`, **không có database, volumes dữ liệu, bind mounts, secrets, Docker socket hoặc privileged mode**:

- `web`: Python HTTP API trả JSON ở `/facts` và `/ready`. Có `healthcheck`, `mem_limit: 128m`, non-root UID, readonly rootfs, cap-drop và port loopback.
- `probe`: job one-shot thuộc profile `check`, dùng `depends_on: condition: service_healthy` rồi gọi API qua service DNS `web:8000`.

Mục đích là thu **năm loại bằng chứng**: Compose parse được model, Docker tạo container, resource/security fields được nhận, healthcheck thành healthy, probe thực hiện request thành công. Nếu host/backend không hỗ trợ một thuộc tính, lab sẽ giúp xác định **nó lỗi ở tầng nào**.

Lab **không thử OOM kill**, không cố tình dùng host networking, không xóa volumes và không chạy trên remote production. Các flag/thuộc tính nếu báo unsupported là dữ kiện cần ghi nhận, **không phải lời mời bật `privileged` hoặc chỉnh kernel trên máy dùng chung**.

### 16.2. Cấu trúc thư mục và tạo file

```text
compose-support-contract-lab/
  compose.yaml
```

**Bash** trên Linux/macOS/WSL:

```bash
mkdir -p compose-support-contract-lab
cd compose-support-contract-lab
```

**PowerShell** trên Windows:

```powershell
New-Item -ItemType Directory -Force compose-support-contract-lab
Set-Location compose-support-contract-lab
```

Chỉ tạo `compose.yaml` trong thư mục mới của lab. Các ví dụ khác trong bài có image `example/...` là **fragment để thảo luận**, không phải file chạy chung với lab.

### 16.3. File `compose.yaml` hoàn chỉnh

```yaml
name: compose-support-contract-lab

services:
  web:
    image: python:3.12-alpine
    user: "65534:65534"
    read_only: true
    cap_drop: [ALL]
    security_opt:
      - "no-new-privileges:true"
    mem_limit: 128m
    environment:
      LAB_LABEL: "${LAB_LABEL:-local}"
    command:
      - python
      - -B
      - -u
      - -c
      - |
        import json
        import os
        import platform
        import socket
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/ready":
                    payload = {"ready": True}
                elif self.path == "/facts":
                    payload = {
                        "service": "web",
                        "container_os": platform.system(),
                        "architecture": platform.machine(),
                        "uid": os.getuid(),
                        "container_host": socket.gethostname(),
                        "label": os.environ.get("LAB_LABEL", "missing"),
                    }
                else:
                    self.send_error(404, "Not Found")
                    return
                data = json.dumps(payload).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        print("WEB_READY", flush=True)
        ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    healthcheck:
      test:
        - CMD
        - python
        - -B
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 3s
    ports:
      - "127.0.0.1:${LAB_PORT:-18109}:8000"
    restart: "no"
    stop_grace_period: 10s

  probe:
    image: python:3.12-alpine
    profiles: ["check"]
    user: "65534:65534"
    read_only: true
    cap_drop: [ALL]
    depends_on:
      web:
        condition: service_healthy
    command:
      - python
      - -B
      - -c
      - |
        import json
        import urllib.request

        with urllib.request.urlopen("http://web:8000/facts", timeout=5) as res:
            facts = json.load(res)
        assert facts["service"] == "web", facts
        assert facts["container_os"] == "Linux", facts
        assert facts["uid"] == 65534, facts
        print("PROBE_PASS", json.dumps(facts), flush=True)
    restart: "no"
```

**Chủ đích thiết kế:**

| Cấu hình | Điều lab quan sát |
|---|---|
| `image: python:3.12-alpine` | Có pull/run Linux image tương thích platform không? |
| `healthcheck` ở `web` | Runtime có lưu và thực hiện probe đến `/ready` không? |
| `depends_on.service_healthy` ở `probe` | Compose có chờ dependency healthy cho job one-shot không? |
| `profiles: [check]` | Job tùy chọn không chạy trong `up web` mặc định |
| `user`, `read_only`, `cap_drop` | Quyền process/HostConfig trên Linux runtime |
| `mem_limit: 128m` | Runtime có nhận hard memory limit như mong đợi không? |
| `ports: 127.0.0.1:...` | Port publish và bridge networking/forwarding trên host |
| `LAB_LABEL` | Runtime env được nội suy; thay model và apply runtime là hai bước khác nhau |

Container không có writable bind mount/volume. Python dùng `-B` tránh tạo `__pycache__`, HTTP server chỉ trả response và ghi stdout. Không khai báo một option có thể phá isolation như `privileged`, `pid: host` hoặc Docker socket.

## 17. Chạy lab theo thứ tự kiểm chứng, không chỉ một lần `up`

### 17.1. Bước 1 — Preflight engine/Compose

```bash
docker context show
docker compose version
docker info --format 'OSType={{.OSType}} Arch={{.Architecture}} Name={{.Name}}'
docker compose -p support-contract-lab -f compose.yaml config --quiet
docker compose -p support-contract-lab -f compose.yaml config --services
docker compose -p support-contract-lab -f compose.yaml config --profiles
```

Điều kiện GO: `OSType=linux`, daemon local/Desktop được phép thử nghiệm, model parse được, `config --profiles` liệt kê `check` và Compose V2 hiện tại hỗ trợ các thuộc tính của lab. Nếu báo unknown/unsupported hoặc backend không phù hợp, **dừng bước chạy** và ghi lại version/field lỗi.

Để kỳ vọng ví dụ là `label: local` và host port 18109, kiểm tra shell **không có sẵn** biến `LAB_LABEL`/`LAB_PORT` ghi đè default. Trong một terminal chỉ dùng cho lab, có thể chạy `unset LAB_LABEL LAB_PORT` (Bash) hoặc `Remove-Item Env:LAB_LABEL, Env:LAB_PORT -ErrorAction SilentlyContinue` (PowerShell). Thư mục lab mới cũng không nên có file `.env` ngoài ý muốn. Nếu chủ động giữ biến đã đặt, đọc lại resolved model và dùng **giá trị hiệu lực**, không khẳng định mặc định vẫn đang áp dụng.

Không giả định `--services` mặc định liệt kê mọi optional service như các service sẽ được tạo: phải xét profile đang active. Và `config --profiles` **liệt kê tên profile được khai báo**, không chứng minh nó đã được bật.

### 17.2. Bước 2 — Chỉ start service `web`

```bash
docker compose -p support-contract-lab -f compose.yaml up -d web
docker compose -p support-contract-lab -f compose.yaml ps -a
docker compose -p support-contract-lab -f compose.yaml logs --no-color --tail=30 web
```

Kỳ vọng một container `web` đang chạy, log `WEB_READY`. Ban đầu trạng thái health có thể là `starting`; xem lại `ps` cho đến khi `healthy`. Nếu port 18109 đã bận, đổi **host port loopback** bằng `LAB_PORT` rồi phải dùng chính giá trị đó khi gọi HTTP; không đổi sang `0.0.0.0` như workaround.

**Bash:** `export LAB_PORT=18110`; **PowerShell:** `$env:LAB_PORT = "18110"`. Khi thay biến sau khi container đã tạo, cần dùng `up` để Compose xem xét recreate theo model mới; chỉ `restart` không tự áp port mapping mới.

### 17.3. Bước 3 — Kiểm tra API từ Docker host

**Bash/Linux/macOS/WSL:**

```bash
curl -fsS http://127.0.0.1:18109/ready
curl -fsS http://127.0.0.1:18109/facts
```

**PowerShell:**

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:18109/ready"
Invoke-RestMethod -Uri "http://127.0.0.1:18109/facts"
```

Ví dụ response `/facts` (hostname/architecture khác theo môi trường):

```json
{
  "service": "web",
  "container_os": "Linux",
  "architecture": "x86_64",
  "uid": 65534,
  "container_host": "<container-id>",
  "label": "local"
}
```

Khi dùng Docker Desktop Linux mode, `container_os` vẫn thường là Linux. Trên Apple Silicon, architecture có thể là `aarch64`. Nếu context là remote Docker daemon, `127.0.0.1` của laptop **không phải** endpoint remote; đó là lý do lab yêu cầu context local/Desktop.

### 17.4. Bước 4 — Chạy optional probe và chứng minh service DNS

```bash
docker compose -p support-contract-lab -f compose.yaml --profile check run --rm probe
```

Kỳ vọng:

```text
PROBE_PASS {"service": "web", "container_os": "Linux", ...}
```

Probe dùng `http://web:8000` **trong Compose network**; không dùng host port 18109 và không dùng `localhost` để kết nối service `web`. Nó có `depends_on: condition: service_healthy`, nên Compose implementation hỗ trợ sẽ kiểm tra trạng thái của dependency trước khi start probe theo model.

**Giới hạn của bằng chứng:** Vì `web` có thể đã healthy từ bước 2, một lần probe pass **chứng minh connectivity và flow được dùng**, nhưng chưa đủ chứng minh Compose đã **thực sự chờ** khi dependency ban đầu unhealthy. Muốn chứng minh startup gating dưới điều kiện khó hơn, cần thiết kế một fault/delay test cô lập có kiểm soát, thu timestamp và đo kết quả; không cố gây sự cố trên host dùng chung.

`run --rm` xóa one-shot container khi kết thúc, không xóa `web`. Nếu command/healthcheck không được hỗ trợ hoặc fail, ghi lại lỗi trước khi dọn.

### 17.5. Bước 5 — Inspect runtime: so field với ý định

**Bash:**

```bash
cid="$(docker compose -p support-contract-lab -f compose.yaml ps -q web)"
test -n "$cid"

docker inspect --format \
  'user={{.Config.User}} readonly={{.HostConfig.ReadonlyRootfs}} privileged={{.HostConfig.Privileged}} hard_memory_bytes={{.HostConfig.Memory}}' \
  "$cid"

docker inspect --format '{{json .HostConfig.PortBindings}}' "$cid"
docker inspect --format '{{json .State.Health}}' "$cid"
docker stats --no-stream "$cid"
```

**PowerShell:**

```powershell
$cid = docker compose -p support-contract-lab -f compose.yaml ps -q web
docker inspect --format 'user={{.Config.User}} readonly={{.HostConfig.ReadonlyRootfs}} privileged={{.HostConfig.Privileged}} hard_memory_bytes={{.HostConfig.Memory}}' $cid
docker inspect --format '{{json .HostConfig.PortBindings}}' $cid
docker inspect --format '{{json .State.Health}}' $cid
docker stats --no-stream $cid
```

Trên Docker Engine Linux hỗ trợ resource constraints, dự kiến:

```text
user=65534:65534 readonly=true privileged=false hard_memory_bytes=134217728
```

`134217728 bytes = 128 MiB`. Nếu `HostConfig.Memory=0` hoặc giá trị khác, **chưa được khẳng định hard limit đã áp**. Xem warnings, daemon/kernel/Compose version và cgroup. `docker stats` hiển thị **mức dùng tức thời**, không phải bằng chứng duy nhất về OOM/peak.

Health output thường có `Status: healthy` sau khi probe thành công. Nếu `Health` không tồn tại/null, kiểm tra Docker image/runtime/Compose đã tạo container thế nào; không tự suy rằng app “healthy” chỉ vì HTTP từ host đang trả về 200.

### 17.6. Bước 6 — Kiểm tra thay đổi model khác với thay đổi runtime

Không dùng secrets; chỉ đổi một nhãn không nhạy cảm của lab:

**Bash:**

```bash
export LAB_LABEL=reviewed
docker compose -p support-contract-lab -f compose.yaml config --quiet
docker compose -p support-contract-lab -f compose.yaml restart web
curl -fsS http://127.0.0.1:18109/facts
```

**PowerShell:**

```powershell
$env:LAB_LABEL = "reviewed"
docker compose -p support-contract-lab -f compose.yaml config --quiet
docker compose -p support-contract-lab -f compose.yaml restart web
Invoke-RestMethod -Uri "http://127.0.0.1:18109/facts"
```

Kỳ vọng nhãn trong container **vẫn là `local`** sau `restart` vì Compose thường restart **container hiện tại**, không recreate từ environment mới. Đợi web healthy nếu query ngay sau restart chưa thành công.

Nếu đã đổi `LAB_PORT` từ giá trị mặc định ở bước 2, thay URL 18109 trong bước này bằng cổng thực đang được publish. Khi phân tích kết quả, dùng `docker inspect` để tránh nhầm thay đổi biến của CLI với cấu hình của container đang chạy.

Muốn áp thay đổi model, dùng:

```bash
docker compose -p support-contract-lab -f compose.yaml up -d web
```

Compose có thể recreate container vì service configuration thay đổi. Sau đó gọi lại `/facts`; kỳ vọng `label: reviewed`. Đây là ví dụ vì sao **`docker compose config` đã đổi không tự chứng minh runtime đang chạy đúng config mới**.

### 17.7. Bước 7 — Dọn đúng lab, không xóa tài nguyên ngoài phạm vi

```bash
docker compose -p support-contract-lab -f compose.yaml down
docker compose -p support-contract-lab -f compose.yaml ps -a
```

Lệnh trên giữ `image` trong local cache nếu Docker không tự dọn và không xóa thư mục học trên host. Không có named volumes ở lab. Không dùng `docker system prune`, `down -v` trên stack thật, hay thay đổi Docker Desktop resource settings chỉ để “làm bài pass”.

## 18. Ghi nhận support evidence theo từng nền tảng

### 18.1. Mẫu bảng bằng chứng nên điền

| Thuộc tính/đòi hỏi | Bằng chứng model | Bằng chứng runtime | Diễn giải |
|---|---|---|---|
| `healthcheck` | `config` có `healthcheck.test` | `inspect .State.Health` | Được tạo và có trạng thái; vẫn cần test readiness nghiệp vụ |
| `depends_on.service_healthy` | Resolved dependency model | Timeline startup/probe | Một probe PASS chưa đủ chứng minh mọi tình huống wait |
| `mem_limit: 128m` | Resolved `mem_limit` | `HostConfig.Memory=134217728` + cgroup nếu cần | Container được cấp hard limit theo HostConfig |
| `read_only: true` | Resolved `read_only` | `ReadonlyRootfs=true` và mounts | Rootfs readonly, nhưng từng mount phải kiểm tra riêng |
| `user: 65534` | Resolved `user` | `Config.User`, `id` nếu có | Process identity được cấu hình, cần kiểm tra quyền file |
| `ports` loopback | Resolved host_ip/published port | `PortBindings` + request/firewall | Host endpoint theo backend hoạt động |
| `profiles: [check]` | `config --profiles` | Optional probe chỉ chạy khi chọn | Không có security isolation chỉ nhờ profile |
| `LAB_LABEL` | Model sau nội suy | HTTP `/facts` sau recreate | Thay model cần apply vào runtime |

### 18.2. Hệ thống khác cần lặp lại kiểm tra

Hãy giữ **cùng Git commit/Compose model** và thu bằng chứng riêng cho:

- Linux Engine local/production-like.
- Docker Desktop macOS trên Intel hoặc Apple Silicon.
- Docker Desktop Windows Linux containers backend.
- WSL2 Docker integration nếu team dùng WSL.
- CI runner Linux, Docker-in-Docker hoặc remote Docker daemon.
- Swarm/managed orchestration nếu dùng một **công cụ triển khai khác**.

Không tự chạy lab trên các host đó nếu thiếu quyền. Thu từ người vận hành đã được cấp phép, hoặc chạy trong môi trường thử nghiệm.

### 18.3. Khác biệt nào có thể chấp nhận?

| Khác biệt | Có thể chấp nhận khi | Phải điều tra khi |
|---|---|---|
| `architecture=x86_64` vs `aarch64` | Image multi-platform và tests đạt trên cả hai | Binary/native dependency chỉ hỗ trợ một platform |
| Source bind path hiển thị khác | Đúng workspace, read-only, data tương đương | Source rỗng/sai nơi/sai quyền |
| CPU/RAM daemon báo khác | Resource budget đủ cho mục tiêu | Hard limit thiếu hoặc OOM ảnh hưởng test |
| Port forwarding khác cơ chế | Endpoint mong muốn reachable và policy đúng | Cổng public ngoài dự kiến/remote endpoint nhầm |
| Probe timestamp/hostname khác | Khác biệt runtime bình thường | Code phụ thuộc hostname cố định/clock sai |
| `HostConfig.Memory` không khớp | Chỉ khi thuộc tính đó **không là yêu cầu bắt buộc**, có fallback rõ | Memory limit bắt buộc để cách ly workload |

**Không sửa tiêu chuẩn nghiệm thu sau khi thấy test fail.** Nếu một requirement là bắt buộc mà backend không đáp ứng, ghi NO-GO hoặc chọn giải pháp khác.

## 19. Kết hợp support contract với CI/CD

### 19.1. Gate theo phiên bản và backend

Một pipeline có thể:

```text
Checkout release commit + approved Compose files
                 |
                 v
Ghi Compose/Engine version, context, platform
                 |
                 v
Kiểm tra required features/version gates
                 |
                 v
Compose config --quiet + policy model đã resolve
                 |
            +----+----+
            |         |
          FAIL       PASS
            |         |
          NO-GO       v
                 Deploy sandbox đúng backend
                      |
                      v
                  Inspect runtime
                      |
                      v
                  Behavior tests
                      |
                +-----+-----+
                |           |
             FAIL         PASS
                |           |
               NO-GO     Approve/Promote
```

Một config gate không thay runtime gate. Nếu môi trường staging/production khác architecture, Docker version hoặc security profile, cần kiểm tra thêm trên platform thực tế trước khi promote.

### 19.2. Ví dụ guard tối giản trên runner Linux

```bash
#!/usr/bin/env bash
set -euo pipefail

# Chỉ chạy trong pipeline/daemon đã được cấp quyền.
test "$(docker info --format '{{.OSType}}')" = "linux" || {
  echo "NO-GO: Linux containers required" >&2
  exit 2
}

docker compose -p support-contract-ci -f compose.yaml config --quiet
docker compose -p support-contract-ci -f compose.yaml up -d web

# Thu bằng chứng, không in toàn bộ environment.
cid="$(docker compose -p support-contract-ci -f compose.yaml ps -q web)"
test -n "$cid"
docker inspect --format '{{.HostConfig.Memory}}' "$cid"
```

Đây là **ví dụ guard trong một pipeline kiểm soát**, không phải file script chạy độc lập trong lab. Trong CI thực, cần:

- Có `trap` cleanup project ngay cả khi test fail/job bị hủy, bảo toàn exit code.
- Chờ healthcheck/test hoàn tất có timeout.
- Thất bại khi các giá trị HostConfig không đạt chính sách (ví dụ memory bytes).
- Cấp project name duy nhất mỗi job, tránh host-port xung đột.
- Không để build/test runner có quyền truy cập Docker production daemon.
- Không tự bật `privileged`/host networking để né limitation.

### 19.3. Chỉ so version string chưa đủ

Phiên bản `Docker Compose vX.Y` hữu ích cho feature gate, nhưng một capability có thể đòi cả:

- Docker Engine API mới.
- Linux kernel/cgroup controller cụ thể.
- BuildKit/buildx plugin hoặc image platform manifest.
- Backend Desktop feature đã bật.
- Quyền daemon và host policy.

**Thứ tự hợp lý:** version/docs → model → runtime inspect → behavior test. Nếu cần một loại kiểm soát an toàn mà backend không thể chứng minh, không nên tự suy PASS vì số phiên bản “đủ mới”.

## 20. Bảng lỗi thường gặp khi nhầm phạm vi hỗ trợ

| Triệu chứng | Giả định sai | Hành động kiểm chứng |
|---|---|---|
| `config --quiet` PASS nhưng resource limit không xuất hiện | “Parser PASS = kernel limit active” | `HostConfig.Memory`, cgroup, Engine/controller docs |
| `deploy.resources` có nhưng container không như kỳ vọng | “Mọi backend hiểu `deploy` giống nhau” | Đọc docs implementation + HostConfig |
| `depends_on` có nhưng app vẫn lỗi DB | “Container started = DB ready” | Healthcheck, SQL readiness, app retry |
| App phụ thuộc DB lại fail sau DB restart | “`depends_on` tự reconnect runtime” | App connection/retry code, lifecycle semantics |
| `unhealthy` mà container không restart | “Healthcheck tự trigger restart policy” | `State.Health`, exit status và restart policy docs |
| `service_completed_successfully` không được nhận | “Mọi bản Compose đều có condition này” | Version/Compose Specification, CLI behavior |
| `required: false` không hoạt động | “Feature không có version gate” | Docs/release notes đúng Compose version |
| `config --profiles` có `debug` nhưng debug không chạy | “Profile được liệt kê tức active” | Invocation `--profile`/service target |
| Secret file được mount nhưng mode/UID sai | “`uid`/`gid`/`mode` luôn enforce giống nhau” | Local file-backed config/secret docs, `stat` trong container |
| `external` volume không tồn tại | “Compose tự tạo external resource” | List/inspect volume/network trên đúng daemon |
| Bind source rỗng trên CI DinD | “Job container và daemon share filesystem” | Đúng daemon path, shared workspace, long syntax |
| Mac/Windows mount file chậm/không thấy | “Desktop filesystem = Linux native” | Desktop sharing, WSL path, runtime `.Mounts` |
| Container không pull trên Apple Silicon | “Mọi tag có ARM64 image” | Registry manifest/platforms, emulation support |
| `host.docker.internal` không resolve Linux | “Tên Docker Desktop có sẵn trên mọi Engine” | `extra_hosts`/host-gateway và network/firewall |
| `network_mode: host` khác Desktop | “Host mode mọi OS giống Linux native” | Engine/Desktop docs và feature enablement |
| Port chạy trên remote daemon nhưng laptop không truy cập | “localhost CLI = localhost daemon” | Docker context/host, SSH tunnel/firewall |
| Rootfs readonly nhưng app ghi được | “`read_only` áp cho mọi mount” | `HostConfig.ReadonlyRootfs` và từng mount `RW` |
| `restart` không áp environment mới | “restart = recreate/re-resolve model” | Dùng `up` với config mới, inspect runtime |
| `--scale` tạo 3 containers trên 1 host | “Đã có HA đa host” | Host/node placement và failure domains |
| `docker stack deploy` bỏ qua behavior Compose | “Mọi công cụ Docker dùng cùng semantics” | Swarm-specific docs/support contract |
| CI pass nhưng production fail vì OS | “Linux/Windows containers tương đương” | `docker info OSType`, image/platform and commands |
| Build/Watch flag báo unknown | “Documentation mới = máy tôi đã có” | Compose V2 version/help/upgrade plan |

## 21. Khi nào nên chuyển thiết kế thay vì ép hỗ trợ?

### 21.1. Đừng giải quyết limitation bằng giảm bảo mật

Nếu mount file không đọc được, không mặc định chạy `privileged: true` hoặc mount `/var/run/docker.sock`. Nếu Docker Desktop không chạy host network như Linux, không mở tất cả host ports. Nếu cgroup memory controller thiếu, không bỏ hard limit trong CI multi-tenant mà không đánh giá ảnh hưởng.

Hướng xử lý đúng là **chọn fallback tương đương về yêu cầu** hoặc chuyển backend:

| Yêu cầu | Khi feature gốc không phù hợp | Hướng xem xét |
|---|---|---|
| Config file không lệ thuộc host path | Bind path thiếu/khác trên daemon | Config/secret provisioning, đóng gói nonsecret config trong image |
| Data bền vững và chuyển host | Local named volume chỉ có trên host A | Storage/DB replication hoặc backup/restore |
| CPU/RAM enforcement bắt buộc | Runtime không áp cgroup limit | Đổi runner/host/backend có controller hỗ trợ |
| Health-aware rollout | Compose startup order chưa đủ | App retry/readiness + LB/controller phù hợp |
| Multi-host HA | Compose một daemon không reschedule | Orchestrator/managed platform và data-plane HA |
| Native architecture | Image chỉ có amd64, host arm64 | Build/publish multi-platform, test ARM64 |
| Dev hot reload xuyên Desktop/CI | Bind sharing watcher kém | Compose Watch, sync, image-based tests |
| Secrets rotation và audit | Local Compose file secret không đáp ứng | Secret manager với IAM/rotation/monitoring |
| Privileged host integration | Docker socket hoặc host networking rủi ro | Cơ chế agent/builder cô lập và cấp quyền hẹp |

### 21.2. Đừng cố làm mọi môi trường giống hệt nhau

Linux production server, Mac Apple Silicon laptop và Windows WSL developer host **không cần** có cùng đường dẫn file, cùng image config ID hoặc cùng VM memory limit. Chúng cần thỏa **hợp đồng hành vi quan trọng**: API đúng, dữ liệu được bảo vệ, security controls có hiệu lực, giới hạn tài nguyên đủ, tests pass và release artifact được truy vết.

Khác biệt có chủ đích cần được **ghi lại và kiểm thử**, không che giấu bằng override không được review.

## 22. Checklist bàn giao một Compose model có giới hạn hỗ trợ rõ ràng

- [ ] Tôi biết rõ **Compose Specification** khác **Docker Compose V2 implementation** và **Docker Engine runtime**.
- [ ] Tôi ghi Docker Compose version, Engine version, Docker context, OSType và architecture.
- [ ] Tôi không dựa vào field `version:` ở đầu YAML để suy feature set; hiểu nó không thay thế kiểm tra implementation.
- [ ] Tôi đọc tài liệu **đúng lệnh triển khai**: `docker compose up`, `docker stack deploy` hoặc orchestrator khác.
- [ ] Tôi kiểm tra feature-specific version requirements, không tin tài liệu mới tự áp cho CLI cũ.
- [ ] Tôi xác nhận các file `-f` theo đúng thứ tự, `--env-file`, shell vars, profiles và project name.
- [ ] Tôi phân biệt `config --quiet` parse PASS với runtime enforcement.
- [ ] Tôi biết không nên in `config --environment`/full resolved JSON có secrets lên public CI log.
- [ ] Tôi kiểm tra `deploy.resources`/`mem_limit`/`cpus` và cgroup hiệu lực trên target.
- [ ] Tôi không coi `mem_reservation` là RAM đã cấp trước.
- [ ] Tôi kiểm tra `depends_on`, healthchecks, init job completion và app reconnection riêng.
- [ ] Tôi không kỳ vọng `unhealthy` mặc định gây Docker restart.
- [ ] Tôi biết profile chỉ chọn service, không phải security boundary.
- [ ] Tôi kiểm tra nguồn/ownership/lifecycle của configs, secrets và external resources.
- [ ] Tôi không giả định file-backed config `uid`/`gid`/`mode` sẽ được enforce trên mọi backend.
- [ ] Tôi không nhầm bind host path với file được gửi từ Docker CLI tới daemon.
- [ ] Tôi kiểm tra mount source/target/RW và Desktop file sharing/SELinux nếu liên quan.
- [ ] Tôi phân biệt port container/host và Docker Desktop/remote context networking.
- [ ] Tôi không dựa vào `host.docker.internal` hoặc `network_mode: host` giống nhau trên mọi OS.
- [ ] Tôi xác minh Linux/Windows containers mode và image `amd64`/`arm64` thích hợp.
- [ ] Tôi hiểu build/pull/watch có yêu cầu implementation, builder, registry và version riêng.
- [ ] Tôi không dùng `--no-build` làm bằng chứng image đã được phê duyệt.
- [ ] Tôi phân biệt container restart/local scale với multi-host rescheduling.
- [ ] Tôi có bảng **SUPPORTED/CONDITIONAL/UNKNOWN/NOT SUPPORTED** và bằng chứng tương ứng.
- [ ] Tôi dùng lab/canary an toàn trên đúng platform, không kiểm thử phá hoại trên host dùng chung.
- [ ] Tôi đã so runtime inspect/behavior với mục tiêu và ghi rõ các ngoại lệ, fallback hoặc NO-GO.
- [ ] Tôi có owner chịu trách nhiệm kiểm chứng lại sau Compose/Engine/Desktop upgrade.

**Câu hỏi tự kiểm tra**

1. Vì sao `docker compose config --quiet` PASS không chứng minh `mem_limit` được kernel enforce?
2. Compose Specification và Docker Compose V2 implementation khác nhau ở đâu?
3. Điều gì khiến một thuộc tính được CLI hiểu nhưng runtime không thực thi như mong đợi?
4. Tại sao phải phân biệt `docker compose up` và `docker stack deploy`?
5. `version: "3"` trong Compose YAML có đủ để chứng minh feature nào hoạt động không?
6. `mem_reservation` khác hard limit và scheduler placement request thế nào?
7. `depends_on: condition: service_healthy` có bảo đảm app tự reconnect khi DB chết không?
8. `service_completed_successfully` dùng khi nào? Cần xem điều kiện hỗ trợ gì?
9. Vì sao `config --profiles` liệt kê `debug` nhưng không chứng minh `debug` đang chạy?
10. Local Compose `secrets` có tự là secret manager mã hóa và rotation tập trung không?
11. Tại sao `uid`/`gid`/`mode` trên file-backed config cần kiểm chứng runtime?
12. Vì sao `./fixtures` của laptop không tự có trên remote Docker daemon?
13. `host.docker.internal` có tự động được cung cấp trong mọi Linux Engine không?
14. `network_mode: host` trên Docker Desktop có thể khác native Linux ở điểm nào?
15. Tại sao image cho Mac Apple Silicon có thể có local image ID khác Linux amd64?
16. Vì sao `read_only: true` không có nghĩa mọi bind/named volume đều readonly?
17. Nếu đổi `LAB_LABEL` rồi chỉ `docker compose restart`, điều gì có thể vẫn giữ nguyên?
18. Trong lab, `HostConfig.Memory=134217728` chứng minh mức cấu hình nào? Còn phải kiểm tra gì nếu yêu cầu enforce nghiêm ngặt?
19. Vì sao probe `PROBE_PASS` chưa tự chứng minh startup gating ở mọi trạng thái dependency?
20. Nếu một feature bắt buộc là UNKNOWN trên backend production, quyết định an toàn là gì?

## 23. Tài liệu tham khảo chính thức và kết luận

- [Compose Specification — Overview](https://docs.docker.com/reference/compose-file/)
- [Compose Specification — Services](https://docs.docker.com/reference/compose-file/services/)
- [Compose Specification — Deploy](https://docs.docker.com/reference/compose-file/deploy/)
- [Compose Specification — Build](https://docs.docker.com/reference/compose-file/build/)
- [Compose Specification — Develop](https://docs.docker.com/reference/compose-file/develop/)
- [Compose Specification — Profiles](https://docs.docker.com/reference/compose-file/profiles/)
- [Compose Specification — Configs](https://docs.docker.com/reference/compose-file/configs/)
- [Compose Specification — Secrets](https://docs.docker.com/reference/compose-file/secrets/)
- [Compose Specification — Merge](https://docs.docker.com/reference/compose-file/merge/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose CLI — run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Compose — Control startup/shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Compose — Profiles](https://docs.docker.com/compose/how-tos/profiles/)
- [Docker Compose — Watch](https://docs.docker.com/compose/how-tos/file-watch/)
- [Docker Compose — Production](https://docs.docker.com/compose/how-tos/production/)
- [Docker Engine — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/)
- [Docker Engine — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker Engine — Host networking](https://docs.docker.com/engine/network/drivers/host/)
- [Docker Engine — Security](https://docs.docker.com/engine/security/)
- [Docker Engine — Swarm stack deploy](https://docs.docker.com/engine/swarm/stack-deploy/)
- [Docker Desktop — Networking](https://docs.docker.com/desktop/features/networking/)
- [Docker Desktop — WSL 2](https://docs.docker.com/desktop/features/wsl/)
- [Docker Build — Multi-platform](https://docs.docker.com/build/building/multi-platform/)
- [Docker CLI — docker inspect](https://docs.docker.com/reference/cli/docker/inspect/)
- [Docker CLI — docker info](https://docs.docker.com/reference/cli/docker/system/info/)
- [Compose Specification source](https://github.com/compose-spec/compose-spec)

**Ghi nhớ:** Một thuộc tính “có trong YAML” mới chỉ là **lời khai báo**. Muốn biết nó hoạt động, phải đối chiếu **đặc tả → implementation/phiên bản → backend/kernel/driver → runtime và hành vi ứng dụng**. `docker compose config --quiet` giúp phát hiện lỗi model nhưng không thay thế `docker inspect`, cgroup/network/filesystem checks và smoke tests. Với các kiểm soát bắt buộc về tài nguyên, bảo mật, secrets, dữ liệu hoặc high availability, **không đủ bằng chứng là NO-GO**, không phải lý do để mặc định mọi platform hoạt động giống nhau.
