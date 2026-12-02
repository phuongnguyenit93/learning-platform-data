# Bảo vệ Docker daemon khi chạy công việc CI không tin cậy

Một pull request từ fork có thể thay đổi `Dockerfile`, scripts cài dependencies, tests hoặc workflow. Khi CI build/test PR đó, **mã của người gửi PR có thể được thực thi**, chứ không chỉ được đọc như dữ liệu. Nếu runner có quyền gọi Docker daemon rootful qua `/var/run/docker.sock`, kẻ kiểm soát mã build có thể biến một công việc “chỉ kiểm thử ứng dụng” thành việc **điều khiển tài nguyên mà daemon được phép quản lý**. Rủi ro không dừng ở container của job: các containers khác, host filesystem, images, volumes, caches, credentials và mạng nội bộ đều cần được đưa vào threat model.

Trong chương **Tích hợp CI/CD** của mô-đun `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, người học đã biết kiến trúc Docker Engine, image/container, Dockerfile, BuildKit, Compose và các vấn đề bảo mật/triển khai. Bài tập trung vào **bảo vệ Docker daemon khi chạy công việc CI không tin cậy**, tức **đặt ranh giới quyền đúng giữa source PR, CI runner, build daemon/builder, registry và máy chủ production**. Docker socket là điểm kiểm soát quan trọng nhưng không phải điểm duy nhất: untrusted build scripts, container privileges, mounted credentials, build cache và đường xuất bản artifacts đều có thể tạo đường tấn công khác.

**Mục tiêu học tập:** sau bài, bạn có thể:

- Nhận diện vì sao Docker Engine API/socket là quyền rất mạnh, ngay cả khi shell CI chạy non-root hoặc mount socket `:ro`.
- Phân biệt các mô hình Docker-outside-of-Docker (gắn host socket), Docker-in-Docker (DinD), remote daemon, BuildKit builder riêng và rootless Docker theo **ranh giới đặc quyền thật**, không theo tên.
- Thiết kế cách thực thi PR/fork không tin cậy bằng runner/builder **cô lập, dùng một lần**, không có publish/deploy secrets hoặc quyền truy cập production.
- Tách validation jobs khỏi trusted release jobs, quản lý `GITHUB_TOKEN`/OIDC/registry credentials và tránh sự cố `pull_request_target`, artifact/cache poisoning.
- Kiểm tra Docker contexts, endpoints, socket permissions, security options, volumes và CI configuration bằng các phép thử **đọc-only hoặc trên VM lab do mình sở hữu**.
- Xây dựng checklist, quy tắc review, evidence và runbook khi nghi Docker daemon/runner bị chiếm.

> **Nguyên tắc trọng tâm:** Đối với mã CI không tin cậy, **không trao quyền điều khiển Docker daemon đang giữ tài nguyên quan trọng**. Ưu tiên cô lập ở **ranh giới máy ảo/runner/builder riêng cho từng job hoặc trust zone**, hạn chế credentials, network và trạng thái dùng chung; kiểm chứng artifact trước khi publish. Một flag giảm đặc quyền có ích nhưng không thay thế isolation.

## 1. Xác định “công việc CI không tin cậy” là gì

Untrusted không chỉ là “code công khai”. Một đầu vào cần được xem là **không tin cậy tương ứng với quyền của pipeline** nếu người tạo nó chưa được cho phép thực thi mã trong môi trường đó.

| Nguồn đầu vào | Vì sao phải phân loại? | Quyền thường nên có |
| --- | --- | --- |
| Pull request từ fork/repo ngoài | Người gửi có thể thay source, Dockerfile, scripts và packages | Validate trên runner cô lập, không release secrets |
| Pull request từ contributor nội bộ chưa merge | Quyền ghi source có thể thấp hơn quyền deploy/registry | Test hạn chế, tách khỏi release |
| Dependency installer/`postinstall`/build plugin | Code bên thứ ba chạy tự động khi build/test | Chạy trong trust zone của PR, giảm network/secret |
| Build Dockerfile từ một branch chưa review | Các bước `RUN` được thực thi bởi builder | Không cấp privileged daemon hoặc tokens quan trọng |
| Generated artifact/cache từ untrusted CI | Nội dung có thể được thay hoặc ngụy trang | Không promote thẳng vào trusted release |
| Issue/PR title, branch name, workflow inputs | Có thể chèn dữ liệu nguy hiểm vào shell/đường dẫn | Treat as data, validation và quoting |
| Protected branch/release sau approval | Có quy trình review, nhưng vẫn có thể có dependency bị chiếm | Trusted builder và publish credentials theo scope |

**Mấu chốt:** Không phải mọi commit trong private repo đều được tin để chạy với cloud-admin key. Người có quyền tạo PR có thể **khác** người có quyền merge, quản trị runner hoặc publish image. Review/branch rules phải làm rõ thời điểm một revision được nâng từ nguồn untrusted sang trusted.

### 1.1. Sơ đồ luồng dữ liệu và ranh giới

```mermaid
flowchart TB
    PR["Fork / untrusted PR<br/>Dockerfile, scripts, deps"] --> VALID["PR validation job"]
    VALID --> RUNNER["Isolated ephemeral runner"]
    RUNNER --> BUILDER["Ephemeral builder / daemon<br/>không chứa host secrets"]
    BUILDER --> REPORT["Tests / scan report<br/>không phải release image"]
    REPORT --> REVIEW{"Review + protected merge?"}
    REVIEW -->|Không| FIX["Sửa hoặc từ chối"]
    REVIEW -->|Có| MAIN["Approved commit SHA"]
    MAIN --> RELEASE["Trusted release runner / builder"]
    CREDS["Short-lived scoped credentials"] --> RELEASE
    RELEASE --> IMAGE["Verified image digest + evidence"]
    IMAGE --> REG["Release registry"]
    REG --> DEPLOY["Deployment gate"]
```

**Không có mũi tên** từ PR runner đến Docker socket của production, trusted release cache có quyền ghi, deploy credentials hoặc privileged API của host đang chạy dịch vụ thật.

### 1.2. Phân biệt ba loại rủi ro

1. **Host/daemon compromise:** mã CI chiếm quyền quản lý Docker hoặc khai thác kernel/runtime để thao tác host.
2. **Credential/data compromise:** mã CI đọc PAT, cloud token, SSH key, source private, volumes, caches hay dữ liệu job khác.
3. **Artifact compromise:** mã CI thay image, tag, SBOM/provenance, cache hoặc artifact được job trusted dùng lại.

Ngay cả khi môi trường cô lập đủ tốt để host production không bị ảnh hưởng, **untrusted job vẫn có thể sửa output của chính nó**. Chỉ cho artifact đó vào release sau khi có trust transition và verification phù hợp.

## 2. Docker daemon và Docker socket là quyền điều khiển mạnh

Docker CLI không tự tạo container; nó gửi yêu cầu tới **Docker Engine API**, thường qua Unix socket `/var/run/docker.sock` trên Linux rootful Engine. Daemon có khả năng tạo containers, networks, mount paths, quản lý images/volumes và chọn runtime permissions. Nếu Docker daemon chạy với quyền root trên host, người được phép điều khiển toàn bộ API thường có **khả năng tương đương quyền root đối với host**.

```mermaid
flowchart LR
    JOB["CI job process<br/>UID 10001 hoặc host user"] --> SOCK["Docker API socket"]
    SOCK --> DAEMON["dockerd rootful trên host"]
    DAEMON --> C1["Tạo container mới"]
    DAEMON --> M["Yêu cầu bind mount host paths"]
    DAEMON --> V["Đọc/sửa volumes, images"]
    DAEMON --> N["Networking, privileges, lifecycle"]
```

**Không cần** tiến trình gửi request có UID 0 trong chính container CI; vấn đề là **quyền mà daemon sẽ thực hiện thay tiến trình gọi API**. Vì lý do này, quyền gọi Docker API là một security boundary **riêng** so với user/capabilities của CI container.

### 2.1. Bốn ngộ nhận nguy hiểm

| Khẳng định | Thực tế |
| --- | --- |
| “Runner non-root nên không thể chiếm host” | Nếu runner truy cập được rootful Docker socket/API, daemon vẫn có quyền host root |
| “Mount socket với `:ro` là chỉ xem được containers” | `:ro` chặn sửa file mount theo filesystem semantics, **không giới hạn HTTP requests gửi qua Unix socket đã kết nối** |
| “Chỉ có `docker build`, không có `docker run` nên an toàn” | Dockerfile `RUN`, install scripts và BuildKit worker vẫn thực thi code; nếu job có Docker API, nó có thể gọi thêm API khác |
| “Docker daemon ở máy khác nên localhost được bảo vệ” | Remote Docker API vẫn có quyền cao trên **máy chạy daemon**; SSH/TLS bảo vệ transport/auth, không tự áp least-privilege cho mọi endpoint |

### 2.2. Read-only bind mount của socket không phải API read-only

Ví dụ cấu hình **không được khuyến nghị cho untrusted CI**:

```yaml
# VÍ DỤ RỦI RO — không deploy lên shared hoặc production host.
services:
  ci-job:
    image: example/ci-image:1.0
    user: "10001:10001"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
```

Process UID 10001 có thể không kết nối socket do file mode/group/ACL; nhưng **nếu có khả năng kết nối**, hậu tố `:ro` **không biến Docker API thành “chỉ đọc”**. Một Unix socket là kênh giao tiếp; request như create/start/remove là thông điệp gửi đến daemon, không phải thao tác sửa file socket trên mount.

**Không thử nghiệm khai thác Docker socket** trên máy người khác để chứng minh nhận định. Có thể chứng minh mức độ rủi ro bằng **audit cấu hình, ownership của socket, Docker context và quyền API**.

### 2.3. Group `docker` khác Rootless mode

Trên Linux, một user host có thể chạy `docker ps` **không cần `sudo`** vì thuộc group `docker` được phép mở rootful Docker socket. Docker Docs nhấn mạnh group này cấp quyền mạnh tương đương root. Đây **không phải Rootless Docker**.

```bash
# ĐỌC-ONLY trên Linux host được phép kiểm tra:
id
ls -l /var/run/docker.sock
docker context show
docker info --format '{{json .SecurityOptions}}'
```

Nếu `docker info` báo rootless trong Security Options (trên daemon hỗ trợ), đó là dấu hiệu **daemon đang chạy Rootless**, không chỉ user CLI non-root. Ngược lại, context có tên `rootless` chỉ là nhãn, cần xác minh endpoint và daemon thực.

### 2.4. Tài nguyên bị ảnh hưởng không chỉ có container CI

Khi dùng **chung daemon** với ứng dụng khác, API có thể quản lý:

- Containers/services khác của host, kể cả application production.
- Named volumes/bind mounts và dữ liệu được daemon/container khác sử dụng.
- Local image store và caches có thể chứa code riêng tư hoặc build outputs.
- Network/container connectivity, port publication và runtime options.
- Credential/mount source liên quan tới các workloads được cấp quyền trên daemon.

Vì vậy không thể nói “CI chạy trong container nên nó chỉ ảnh hưởng container đó” khi CI có Docker API control. **Tách Docker daemon khỏi production và tách jobs theo trust zone** là điểm xuất phát, không phải tùy chọn tối ưu hiệu năng.

## 3. Phân biệt quyền host root, container root và Docker API

| Cấu hình | Giảm được rủi ro gì? | Điều vẫn không giải quyết |
| --- | --- | --- |
| Dockerfile `USER 10001` / `docker run --user` | Process trong container không dùng UID 0 theo mặc định | **Không** làm rootful daemon trở thành rootless; không giới hạn API khi có quyền socket |
| Drop Linux capabilities | Giảm capabilities của process/container | Không biến Docker API mà process truy cập được thành API read-only |
| `no-new-privileges` | Hạn chế privilege escalation qua `execve` ở kernel | Không hủy quyền truy cập daemon API hoặc credentials hiện có |
| `read_only: true` cho rootfs | Giảm writable image filesystem | Không chặn writable bind/volume hoặc Docker API requests |
| `userns-remap` | Ánh xạ container UID 0 khỏi host UID 0 cho một số operations | Docker daemon **vẫn chạy rootful** |
| Docker **Rootless mode** | Daemon và containers chạy không cần host root qua user namespace | Người điều khiển socket vẫn quản lý tài nguyên của user daemon; jobs cùng daemon không cô lập nhau |
| SSH/mTLS cho remote Docker API | Bảo mật kênh và xác thực client theo cấu hình | Client được xác thực vẫn có thể có **quyền API rất rộng** |
| Authorization policy/broker | Có thể giới hạn một tập requests/operations | Chỉ mạnh khi chính sách thực thi thực, không có đường bypass |
| VM/runner/daemon riêng cho mỗi untrusted job | Cô lập host resources/daemon state giữa jobs | Job vẫn có thể phá môi trường riêng và exfiltrate mọi secret/network được cấp trong job |

**Một cấu hình hardening không thay thế trust boundary.** Lý tưởng là untrusted job chạy trong sandbox có thể hủy được, không chia dữ liệu/credentials/builder state với jobs quan trọng và không có kết nối tới privileged daemon của môi trường khác.

## 4. Các đường Docker API mà một CI job có thể chạm tới

Đừng chỉ tìm `/var/run/docker.sock`. Một CI container/job có thể kết nối Docker Engine qua:

- Unix socket bind mount (Docker-outside-of-Docker).
- **Host user trong group `docker`** được phép gọi socket local.
- `DOCKER_HOST` trỏ `tcp://...` hoặc `ssh://...`; CLI/SDK gửi lệnh tới **daemon remote**.
- Docker CLI context được đặt làm default hoặc truyền qua `--context`.
- Client certificate/key trong `DOCKER_CERT_PATH`, token/SSH agent và credential helpers.
- Docker API proxy hoặc build broker có thể forward một tập requests.
- Rootless daemon socket thường ở `/run/user/<UID>/docker.sock`.
- Buildx builders với driver `docker-container`, `remote` hoặc cloud backend; **BuildKit executor** có security boundary riêng cần kiểm tra.

### 4.1. Kiểm tra context/endpoint mà không chỉnh trạng thái

```bash
docker context ls
docker context show
docker context inspect "$(docker context show)"
docker version
docker info --format 'server={{.ServerVersion}} name={{.Name}}'
docker buildx ls
```

**Lưu ý:** `docker context inspect` có thể chứa endpoint host, TLS/config paths hoặc metadata nội bộ. Không đưa nguyên output lên issue công khai. `docker buildx ls` chỉ cho thấy builders được cấu hình, chưa tự chứng minh build thực chạy trên backend nào nếu workflow override builder/context.

### 4.2. Environment variables có thể thay đổi daemon đích

```bash
# Chỉ in tên biến hoặc xem có cấu hình hay chưa; tránh in giá trị secret:
for name in DOCKER_HOST DOCKER_CONTEXT DOCKER_TLS_VERIFY DOCKER_CERT_PATH; do
  if printenv "$name" >/dev/null; then
    printf '%s=set\n' "$name"
  else
    printf '%s=unset\n' "$name"
  fi
done
```

Ví dụ dùng Bash/POSIX host với `printenv`. Khi `DOCKER_HOST`/`DOCKER_CONTEXT` được set, xác minh quy tắc ưu tiên theo CLI version và chính job environment; **không suy rằng `docker context show` luôn phản ánh toàn bộ override của từng command**. Build scripts cũng có thể dùng SDK hoặc tự set endpoint.

### 4.3. Nguy cơ mở TCP Docker API

Docker docs cảnh báo không expose Docker API TCP không bảo vệ. **Không cấu hình `dockerd -H tcp://0.0.0.0:2375`, `chmod 666 docker.sock` hoặc disable TLS để “CI đỡ lỗi permission”**. Remote daemon nên được quản trị qua SSH hoặc TLS mutual authentication theo policy và network allowlist, nhưng đó **vẫn là quyền quản lý daemon mạnh**.

Port `2376` thường dành cho TLS; bất kỳ ai có client certificate hợp lệ và được daemon chấp nhận **có thể có quyền API rộng**. Phải bảo vệ private key/cert như privileged credentials, rotate khi nghi lộ, quản lý CA và không để untrusted job nhận chúng.

## 5. Docker-outside-of-Docker (DooD): dễ dùng nhưng không phải sandbox

**DooD** là cách chạy Docker CLI/build scripts trong một job/container nhưng **dùng daemon ở bên ngoài**, phổ biến bằng việc mount `/var/run/docker.sock` của host.

```text
Linux CI host (rootful dockerd)
  |
  +-- Docker Engine socket /var/run/docker.sock
  |         |
  |         +---- Docker API: tạo containers/mount/network ở HOST
  |
  +-- CI job container
            |
            +-- Docker CLI -------------+
                                      |
                   (socket mounted) ---+
```

### 5.1. Mẫu cấu hình không được dùng với mã PR không tin cậy

```yaml
# VÍ DỤ ANTI-PATTERN, chỉ đọc để đánh giá; KHÔNG triển khai.
services:
  runner:
    image: example/ci:latest
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - /home/runner/.docker:/root/.docker:ro
```

Rủi ro gồm **cả** Docker socket có quyền cao, **cả** Docker CLI credentials (`config.json`, registry auth, context cert paths), và có thể cả Docker daemon state từ job khác. Không đủ để sửa thành `:ro` hoặc `user: 10001` nếu vẫn cấp được API.

### 5.2. Khi nào DooD có thể được chấp nhận?

Một số automation vận hành đã trusted cần quyền quản lý Docker host có thể sử dụng socket theo security policy, với **mục đích quản trị rõ, principal đã được phê duyệt, logs/audit, mạng hạn chế và tách host**. Nhưng khi task nhận **Dockerfile/shell code từ PR không đáng tin**, đó là **khác trust level** và không nên có đường tới daemon privileged.

**Quy tắc:** Nếu job chạy untrusted source, không cho nó thấy privileged host socket; nếu một job phải có quyền daemon, job đó không được thực thi code untrusted và chỉ dùng dữ liệu đầu vào đã thẩm định qua giao diện hẹp.

## 6. Docker-in-Docker (DinD): tách daemon nhưng phải xét host đặc quyền

**DinD** chạy một Docker daemon bên trong môi trường khác, thường một service container, để job Docker CLI gửi lệnh đến daemon đó. Sự khác biệt là API quản lý một **Docker daemon của job**, không phải host daemon qua socket bind trực tiếp. Tuy nhiên **mô hình DinD cổ điển thường yêu cầu container privileged hoặc quyền kernel/mount/network cao**, và vì vậy **không tự là ranh giới an toàn với mã độc**.

```mermaid
flowchart TB
    HOST["CI host / Docker Engine ngoài"] --> DIND["DinD service container<br/>dockerd bên trong"]
    HOST --> JOB["Job container<br/>Docker CLI"]
    JOB -->|Docker API trong trust zone| DIND
    DIND --> BUILDS["Build containers / layers"]
    DIND -.-> KERNEL["Host kernel và shared host resources"]
```

### 6.1. Vì sao `privileged: true` có thể nguy hiểm?

Với rootful host Docker, privileged DinD có thể có quyền capabilities/devices và hệ thống tệp cao hơn containers thông thường. Nếu attacker chiếm môi trường DinD và có khả năng khai thác kernel/runtime hoặc lợi dụng quyền đặc biệt, ranh giới host có thể bị đe dọa. **Không chạy untrusted PR trong DinD privileged trên một máy chứa production hoặc job quan trọng của nhiều tenants**.

Các ví dụ GitLab CI cổ điển cho `docker:dind` trong runner privileged có thể phù hợp một số môi trường CI tin cậy, **nhưng không nên copy và cho mọi pull request chạy trên shared runner**.

### 6.2. Rootless DinD có tự đủ an toàn?

Rootless DinD nhằm giảm daemon privilege nhưng các giới hạn/rootless service requirements phụ thuộc runner, kernel, cgroup, security profiles và CI implementation. Một số runner cần `services_privileged` cho các image rootless được allowlist; đây là **nới một ranh giới** phải được đánh giá, không phải bằng chứng “không còn rủi ro”.

**Kiến trúc đáng tin hơn cho untrusted builds:** chạy cả runner và daemon/build service trong một **ephemeral VM riêng**, không mount host production directories/socket, không chứa release credentials, có egress/resource controls; phá hủy toàn bộ VM sau job.

### 6.3. DinD và DooD: đừng chỉ so tốc độ

| Khía cạnh | DooD (host socket) | DinD (daemon trong job/service) | Daemon/builder trong VM riêng |
| --- | --- | --- | --- |
| Docker API điều khiển | Thường là host daemon | Daemon của job | Daemon/builder của VM riêng |
| Chia sẻ daemon state | Có nếu cùng host daemon | Có thể không, tùy DinD persistence/volumes | Có thể hủy toàn bộ sau job |
| Rủi ro privilege | Rất cao với rootful host socket | Cao nếu privileged DinD trên shared host | Giảm lateral movement khi VM cô lập đúng |
| Secrets/caches | Dễ lộ giữa jobs nếu chung daemon | Tùy volumes/cache/runner | Có thể tách hoàn toàn hoặc chỉ nhận cache kiểm soát |
| Kernel boundary | Host chung | Thường host kernel chung | VM kernel riêng |
| Phù hợp untrusted PR | **Không** trên privileged/shared daemon | **Không mặc định**, cần isolation nghiêm ngặt | **Ưu tiên** khi hạ tầng hỗ trợ |

**Từ “inside” trong Docker-in-Docker không phải mức chứng nhận bảo mật.** Hãy hỏi: DinD có privileged không, parent host có workload nào, socket nào được mount, network có route tới production không và trạng thái/cache nào được tái dùng?

## 7. Rootless Docker và `userns-remap`: giảm quyền nhưng không trộn trust zones

**Rootless Docker Engine** chạy daemon và containers dưới host user không có quyền root, thông qua user namespaces. **`userns-remap`** remap container UIDs nhưng daemon **vẫn rootful**. Còn **`USER` trong Dockerfile** chỉ đặt user cho process ứng dụng.

### 7.1. Nếu PR điều khiển rootless daemon thì sao?

Untrusted job được phép điều khiển rootless daemon vẫn có thể:

- Tạo/xóa containers, images và volumes thuộc daemon đó.
- Đọc/sửa host paths mà **user chạy rootless daemon** truy cập được, theo namespace/mount permission.
- Gây tiêu thụ resources, phá cache, thay outputs của các jobs dùng chung daemon.
- Đọc registry credentials, CI artifacts hoặc source private nếu cùng user/workspace cho phép.

Nó thường **không tự được quyền host root**, nhưng có thể **chiếm toàn bộ dữ liệu của user rootless đó**. Vì thế một rootless daemon dùng chung giữa PR và production/publish job **không phải isolation đầy đủ**.

### 7.2. Rootless nên triển khai như một lớp ở đâu?

Tốt hơn:

```text
Untrusted PR #101
  -> ephemeral isolated runner/VM #101
  -> rootless daemon/builder #101
  -> no privileged secrets, separate cache

Untrusted PR #102
  -> ephemeral isolated runner/VM #102
  -> rootless daemon/builder #102
  -> no shared daemon credentials

Protected main release
  -> separate trusted runner/VM
  -> trusted daemon/builder
  -> short-lived publish identity
```

Rootless là **defense in depth** bên trong môi trường tách biệt, không phải cách để PR #101 và production cùng điều khiển một daemon.

### 7.3. Kiểm chứng Rootless, không nhìn tên context

```bash
docker context show
docker context inspect "$(docker context show)"
docker info --format '{{json .SecurityOptions}}'
docker info --format 'cgroup={{.CgroupVersion}} driver={{.CgroupDriver}}'
```

Docker Docs Rootless nhấn mạnh các hạn chế tùy distro/kernel: storage/network backends, privileged host ports, user namespace policy, cgroup v2/systemd delegation. **Không tự nới sysctl, AppArmor hoặc `/etc/subuid` chỉ để một PR pipeline chạy được**; chuẩn bị host theo security policy.

## 8. Docker API transport, authorization và ranh giới giữa hai tầng

### 8.1. SSH hoặc TLS bảo vệ kênh, không làm request vô hại

Docker hỗ trợ kết nối remote daemon qua SSH hoặc **mTLS**. Các cơ chế này giúp xác thực và mã hóa kênh theo cấu hình; nếu client được tin để truy cập toàn bộ Docker API, nó vẫn có thể điều khiển daemon với quyền lớn.

```text
Untrusted CI job --(SSH/TLS, authenticated)--> Rootful production dockerd
                                              |
                                              +--> privileged daemon actions
```

**Mã hóa đường truyền không phải API authorization theo từng thao tác.** Không đưa SSH private key hoặc mTLS client key được quyền quản lý production daemon vào job chạy untrusted source.

### 8.2. Docker authorization plugins giúp gì, giới hạn ở đâu?

Docker Engine hỗ trợ **authorization plugins** để allow/deny requests theo principal và policy. Đây có thể là một lớp kiểm soát cho automation trusted cần truy cập API, **nhưng cấu hình phức tạp và không nên dùng như lớp cô lập duy nhất cho arbitrary untrusted build code**.

Theo tài liệu Docker, authorization plugins áp dụng cho **HTTP API requests**; các đường API/protocol đặc biệt như gRPC và HTTP upgrade có giới hạn phạm vi kiểm tra. Cần đánh giá **chính xác phiên bản/endpoint được bảo vệ** và các đường bypass; không tự nhận “mọi Docker operation đã read-only” chỉ vì proxy lọc vài request paths.

### 8.3. Broker với API hẹp, policy kiểm tra server-side

Một thiết kế thay thế: untrusted job **không có Docker credentials/socket**, chỉ gửi một yêu cầu dạng **dữ liệu đã kiểm tra** tới build service riêng:

```text
PR validation --> request {repository, exact_commit, build_profile}
            --> policy broker (identity, allowlist, quotas)
            --> isolated builder/VM
            --> scan/test report + untrusted artifact digest
```

Broker không được nhận raw shell command hoặc arbitrary Docker flags được đẩy thẳng tới privileged daemon. Cần allowlist repo/commit, build profile, network egress, quota và output scopes; job privileged thực thi code user cung cấp cũng phải được cô lập.

**Quan trọng:** Broker giúp thu hẹp **API exposure**, nhưng arbitrary `Dockerfile RUN` vẫn có thể thực thi mã không đáng tin. Broker phải cấp builder sandbox riêng, không chỉ đứng trước cùng một privileged Docker daemon có secrets.

## 9. Gắn quyền với trust level của workflow CI

| Trust zone | Source được phép chạy | Docker daemon/builder | Credentials | Đầu ra được phép |
| --- | --- | --- | --- | --- |
| PR/fork validation | PR code, Dockerfile, dependencies không tin cậy | Ephemeral sandbox, không host production socket | Repository read-only hoặc không credential | Test/scan report và artifact mang nhãn untrusted |
| Internal integration chưa merge | Source nội bộ đang review | Tách khỏi release builder; policy theo project | Quyền tối thiểu, không deploy prod | CI feedback |
| Protected branch release | Đúng merge commit đã được approve | Trusted isolated builder, không chia cache write với PR | Publish/sign OIDC hoặc token ngắn hạn | Signed/digest-pinned release artifact |
| Deployment | Artifact digest từ release đã xác minh | Không cần chạy arbitrary build source | Deploy-only scoped identity | Deployment được giám sát |
| CI runner maintenance | Chỉ code automation quản trị đã review | Admin-only management plane | Privileged credentials riêng, audit | Patching/rotation/policy changes |

**Quy tắc thăng cấp độ tin cậy:** Kết quả build PR **không tự trở thành release image** khi người dùng nhấn “merge”. Hãy xây artifact release **từ commit merged được bảo vệ** trên trusted builder, rồi gắn digest với commit, workflow identity và evidence trước deploy.

## 10. GitHub Actions: PR khác `push` vào protected branch

GitHub Actions là ví dụ phổ biến cho CI tích hợp Docker. Các rủi ro tương tự xuất hiện trong GitLab CI, Jenkins, Buildkite và các hệ thống khác: **mã untrusted được chạy trong runner context nào, credentials nào được cấp, và builder/daemon thuộc ai?**

### 10.1. Pull request workflow tối thiểu theo mô hình ít quyền

```yaml
# .github/workflows/pr-validation.yml — khung minh họa, CHƯA checkout/build.
name: PR validation

on:
  pull_request:

permissions:
  contents: read

jobs:
  validate:
    runs-on: ubuntu-24.04
    timeout-minutes: 15
    steps:
      - name: Explain the trust boundary
        shell: bash
        run: |
          echo "PR job: no production Docker socket."
          echo "PR job: no registry push or deploy secrets."
```

Đây là **workflow chạy một bước minh họa**, chưa kiểm thử source. Khi thêm checkout và build/test cần:

- Dùng một **hosted/ephemeral runner tách biệt**, hoặc VM sandbox riêng cho PR; nếu runner có Docker Engine, đó phải là **daemon của VM dùng một lần**, không phải socket của production.
- Review version/identity của third-party actions; trong pipeline nghiêm ngặt, **pin full commit SHA đã xác minh** thay vì mutable tag.
- Giữ `permissions` đọc-only; không cấp cloud, registry push, deploy hoặc signing secrets cho PR.
- Xác định cách nền tảng xử lý PR từ fork (read-only tokens, secrets withholding và approval policy) và không tự nới các bảo vệ mặc định.
- Không dùng privileged self-hosted runner lâu dài cho mã người ngoài có thể gửi lên.

Đừng copy một `uses: actions/checkout@<SHA>` placeholder rồi coi YAML đã chạy được; phải chọn **real full commit SHA** của phiên bản action được kiểm duyệt. Ví dụ trên tránh dependency action để tập trung ranh giới quyền.

### 10.2. PR build có được dùng Docker Engine trên hosted runner không?

**Có thể**, nếu runner **VM được cấp mới và cô lập cho job**, không có production Docker socket/privileged shared assets hoặc secret quan trọng. Khi PR kiểm soát Dockerfile, hãy xem job có thể điều khiển **Docker Engine của runner VM đó** như một phần sandbox; đó không phải lý do phải cấm mọi lệnh Docker trong CI.

Phân biệt:

```text
Mô hình chấp nhận được sau khi đánh giá:
  Untrusted PR -> disposable hosted VM -> VM-local Docker Engine
               -> no sensitive secrets -> destroy VM after job

Mô hình rủi ro:
  Untrusted PR -> persistent shared runner -> rootful Docker socket
               -> production/internal containers, volumes, credentials
```

**Cùng dòng lệnh `docker buildx build`**, độ rủi ro khác nhau hoàn toàn tùy **daemon và host** mà nó tác động.

### 10.3. Cảnh báo đặc biệt với `pull_request_target`

Event `pull_request_target` chạy workflow trong **ngữ cảnh của base repository** và có thể được cấp privileges/secrets khác `pull_request`. Nếu workflow đó checkout rồi **thực thi code từ head của PR/fork**, kẻ gửi PR có thể lợi dụng ngữ cảnh privileged.

```yaml
# ANTI-PATTERN KHÁI NIỆM — không triển khai.
# on: pull_request_target
# steps:
#   - checkout mã tại ref head do fork kiểm soát
#   - build/test mã vừa checkout bằng token có quyền ghi
```

Nếu chỉ cần comment/label vào PR, chạy bước **xử lý metadata đã validate** trong workflow privileged, **không checkout và thực thi untrusted source**. Khi cần kết nối workflows, `workflow_run` cũng phải kiểm tra artifacts từ run trước: **untrusted artifact không tự trở thành trusted input**.

**Tính năng/chính sách GitHub thay đổi theo thời gian và org settings**; phải kiểm tra cấu hình event, fork policies, permissions và repository rulesets thực, không giả định mọi repo nhận token giống nhau.

### 10.4. Tách job phát hành khỏi job kiểm thử PR

```yaml
# .github/workflows/release-policy-example.yml
# KHUNG QUYỀN: chưa login/push vì cần registry được phê duyệt.
name: Trusted release policy example

on:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  release:
    runs-on: ubuntu-24.04
    environment: production
    timeout-minutes: 30
    steps:
      - name: Explicit trust boundary
        run: |
          echo "Release from protected main only."
          echo "Add reviewed checkout/build/sign/push in this trusted job."
```

Thực tế phải **bảo vệ branch `main` bằng rulesets/reviews/status checks**; event `push` không tự chứng minh commit được review. Một trusted release workflow chỉ được thêm `packages: write` hoặc `id-token: write` khi bước tương ứng thật sự cần, và phải xác minh permissions của token theo provider/registry.

**Không dùng artifacts/images do PR job upload trực tiếp để publish production** trừ khi có kiến trúc xác minh attestation/identity mạnh và chính sách chấp nhận rõ. Cách dễ đánh giá hơn là **rebuild từ commit sau merge** trong trusted builder.

### 10.5. Job permissions và artifact promotion

| Thiết lập | PR validation | Trusted release |
| --- | --- | --- |
| `contents` | `read` | `read` nếu chỉ checkout |
| `packages` | Không có quyền ghi | `write` chỉ nếu push package/registry tương ứng |
| `id-token` | Không cấp mặc định | `write` khi cần OIDC attestation/credential exchange |
| Deployment environment | Không | Có thể yêu cầu approval và protected branches |
| Docker host | Ephemeral untrusted runner | Trusted isolated runner/builder |
| Registry credentials | Không có push token | Scoped short-lived identity |
| Cache write | Tách hoặc giới hạn | Chỉ trusted cache namespaces |
| Artifact trust | Kết quả validation, không promote thẳng | Digest/provenance theo approved commit |

**Nhớ:** một job chạy sau khi merge **vẫn có thể bị compromise qua dependencies/build script**. Trusted nghĩa là được tổ chức cho phép chạy với một số quyền, không phải “chắc chắn không độc hại”; vì vậy tiếp tục bảo vệ builder, secrets và registry.

## 11. BuildKit và Buildx: builder là thực thể cần cô lập

Docker Buildx là CLI dùng BuildKit để thực hiện build. BuildKit có nhiều driver/đường chạy builder (ví dụ `docker`, `docker-container` và remote backends); vị trí builder không nhất thiết là nơi CLI chạy. Một job có thể dùng **Docker context A** nhưng chọn **builder B** thông qua `--builder` hoặc cấu hình môi trường.

### 11.1. Ba câu hỏi khi audit `docker buildx build`

1. **BuildKit daemon/worker thực chạy ở đâu?** Host VM, Docker container builder, remote service hay cloud?
2. **Source và secrets được truyền tới đâu?** Local context có thể gửi file tới remote builder; `--secret` đưa secret vào một bước `RUN`.
3. **Builder/cache thuộc trust zone nào?** Có chung với release jobs hoặc private repositories không?

```bash
# Chỉ đọc, không chạy build:
docker context show
docker buildx ls
docker buildx inspect
docker info --format '{{json .SecurityOptions}}'
```

`docker buildx inspect` có thể cần builder instance được cấu hình; đọc output để biết driver/endpoint. Nếu lệnh `inspect --bootstrap` được dùng, nó có thể **khởi động builder**, nên không coi nó là read-only. Không khởi động remote builder production chỉ để học.

### 11.2. `docker-container` driver không phải sandbox mạnh tự động

BuildKit chạy trong một container trên host Engine, nhưng **host daemon vẫn quản lý builder container**, build steps có khả năng thực thi code, và BuildKit được cấp quyền/configuration do người quản trị chọn. Nếu PR job đã có quyền tới **host Docker socket**, dùng driver `docker-container` không hủy được khả năng job gọi Docker API bên ngoài builder.

Tách builder names/containers trên cùng daemon giúp quản lý cache và hiệu năng, **không đủ để cách ly đối thủ có toàn quyền Docker API trên daemon đó**.

### 11.3. Build contexts và Dockerfile nằm trong vùng untrusted

```dockerfile
# Ví dụ Dockerfile cần được coi là mã thực thi trong builder.
FROM alpine:3.23
RUN apk add --no-cache ca-certificates
COPY app.sh /app.sh
RUN sh /app.sh
```

Nếu PR có quyền sửa `app.sh`, dòng `RUN sh /app.sh` thực thi **mã của PR** tại build time. Kể cả không có lệnh `RUN`, build plugins, package installation scripts, remote sources và Dockerfile frontend cũng cần xét. Không cấp host secrets/mounts/private network cho builder untrusted.

### 11.4. Entitlements và quyền đặc biệt

BuildKit có cơ chế entitlements như `security.insecure` và `network.host` với cấu hình cho phép ở builder/Buildx frontend. Chúng có thể mở rộng quyền network/security của build process. **Không kích hoạt `--allow security.insecure`, host networking hoặc privileged builder cho PR untrusted để “chữa build fail”** khi chưa có threat assessment và sandbox cách ly mạnh.

Khi nguồn mã yêu cầu quyền cao bất thường, hãy kiểm tra lý do, dependency/toolchain và lựa chọn **workflow trusted riêng** hoặc phương án build khác; đừng mặc định cấp quyền production host.

## 12. Build secrets: chỉ cấp cho bước thật sự cần và đúng trust zone

BuildKit hỗ trợ **`RUN --mount=type=secret`** và **`RUN --mount=type=ssh`**. Chúng tốt hơn `ARG`/`ENV` cho credential, vì tránh lưu secret **tự động** trong image layers/history/provenance theo cách dùng được thiết kế.

### 12.1. Ví dụ cấp secret đúng cú pháp

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23

RUN --mount=type=secret,id=read_only_repo_token,required=true \
    sh -eu -c 'test -s /run/secrets/read_only_repo_token && echo "token-mounted"'
```

```bash
# CHỈ TRÊN VM LAB riêng và với token GIẢ hoặc credential trusted đọc-only:
# docker buildx build \
#   --secret id=read_only_repo_token,src=./dummy-token.txt \
#   -t ci005-secret-lab:local --load .
```

**Điểm quan trọng nhất:** `--secret` **không khiến lệnh `RUN` không đáng tin trở nên vô hại**. Process trong `RUN` có quyền đọc file secret và vẫn có thể in/ghi ra output hoặc gửi nó qua network. Vì thế **không cấp secret cho arbitrary PR Dockerfile**, ngay cả khi mount secret chỉ tồn tại trong một build step.

### 12.2. Sai lầm với `ARG`, `ENV` và file credentials

```dockerfile
# ANTI-PATTERNS — KHÔNG ÁP DỤNG:
ARG PRIVATE_TOKEN
ENV MY_TOKEN=placeholder
COPY .docker/config.json /root/.docker/config.json
```

Build arguments có thể xuất hiện trong image history hoặc provenance (đặc biệt `mode=max`); `ENV` tồn tại trong image config; `COPY` credentials tạo layer có thể bị phân phối qua image/cache ngay cả khi xóa ở layer sau. **Dùng secret mounts chỉ ở trusted build step**, rotate credential nếu đã lộ và không giả định `.dockerignore` là cơ chế quản lý bí mật đầy đủ.

### 12.3. Secret scopes

| Nhu cầu | Cách cấp thích hợp | Tuyệt đối tránh |
| --- | --- | --- |
| PR test public dependencies | Không cần token hoặc chỉ token đọc đã đánh giá riêng | Registry push/admin token |
| Trusted build cần private packages | BuildKit secret mount với read-only token ngắn hạn | `ARG PRIVATE_TOKEN=...` |
| SSH truy cập private Git repo | BuildKit SSH mount, known_hosts và commit pin | Copy private key vào image |
| Push release image | CI trusted OIDC/scoped registry identity | Push token trong job PR |
| Runtime app secret | Runtime secret manager/mount theo service | Bake credential vào image |
| Signing/attestation | Identity được cấp ở trusted release step | Signing key trên runner PR hoặc shared workspace |

### 12.4. Cache và secret không tách rời

BuildKit **không dùng secret value như input cache key theo cách thông thường**; nếu rotate secret, một cached step có thể vẫn được tái sử dụng. Cache mounts/build outputs có thể chứa dữ liệu nếu build scripts cố tình hoặc vô tình ghi secrets. Tách cache theo trust zone, review build commands, không export cache từ builder có dữ liệu nhạy cảm sang namespace mà PR được đọc.

## 13. Build cache và artifacts: đừng để untrusted job ghi vào trusted input

Docker daemon bảo vệ CI không chỉ bằng cách chặn API socket. Một job không có socket production vẫn có thể **đầu độc artifact/cache** nếu trusted release job tin một output mà PR job có quyền sửa.

### 13.1. Các vùng lưu trữ dễ bị bỏ sót

| Thành phần | Nơi lưu | Khi nào thành đường tấn công? |
| --- | --- | --- |
| Docker image cache | Local daemon/builder state | PR và release dùng chung daemon/cache mà không có trust separation |
| BuildKit cache mount | Filesystem của builder | Untrusted installer ghi package/binary dùng lại cho trusted builds |
| Registry-backed cache | Registry tag/ref dành cho cache | PR có quyền push/overwrite ref mà release `cache-from` |
| CI platform cache | Cache keys/scopes theo provider | Untrusted workflow ghi cache được trusted workflow restore |
| Artifacts giữa workflows | CI artifact store | Release workflow tải executable/tarball từ untrusted job mà không verify |
| Docker volumes/workspace | Persistent self-hosted runner | Job sau thấy files/credentials/processes job trước |
| Image tags | Registry namespace | PR có quyền push mutable release tag hoặc thay digest được deploy |

Một cách gọi “build nhanh nhờ cache” không chứng minh **builder đang dùng đúng dependencies**. Cache là **đầu vào có trust level**, cần quyền read/write, source identity, digests và retention riêng.

### 13.2. Policy cache đề xuất

- **PR:** cache riêng theo PR/fork/run hoặc chỉ đọc cache an toàn đã được quản lý. Không được ghi vào cache mà trusted release dùng làm nguồn tin cậy.
- **Release:** cache chỉ đến từ trusted job/namespace, được quản lý quyền ghi; xác minh output bằng tests, digest và provenance.
- **Dùng chung builder:** mặc định không cho PR và release cùng một daemon/volume mount chứa cache/write credentials.
- **Cross-project:** tách namespaces và tránh lộ packages/source private qua cached layers hoặc metadata.
- **Cache exporter:** không đưa secrets vào layer hay cache mounts; `--cache-to mode=max` có thể xuất nhiều intermediate layers.

Ví dụ cú pháp **không thực thi khi chưa có registry riêng**:

```bash
# MINH HỌA trusted release job; REGISTRY/... là placeholder.
docker buildx build \
  --cache-from type=registry,ref=REGISTRY/TEAM/APP:trusted-cache \
  --cache-to type=registry,ref=REGISTRY/TEAM/APP:trusted-cache,mode=max \
  -t REGISTRY/TEAM/APP:RELEASE --push .
```

**Không cho PR job có quyền `--cache-to` cùng `trusted-cache`**. Cache backend được hỗ trợ tùy builder driver/registry/Buildx version; với GitHub Actions `type=gha` còn có scope/access restrictions theo event. Cần tham khảo tài liệu đúng version, **không tự cấp thêm cache write token để “fix permission denied” cho untrusted PR**.

### 13.3. `workflow_run` và artifact promotion

Một workflow privileged được kích hoạt sau khi PR validation hoàn thành không nên tải rồi **thực thi arbitrary artifact** của PR như một chương trình trusted. Cần tách:

```text
UNTRUSTED: PR run -> test logs / linter report / result data
                       |
                       v
             Validate schema, source run, size, digest
                       |
                       v
TRUSTED: review/merge -> build lại trusted commit -> verify -> publish
```

Ngay cả với artifact được ký, phải xác minh **ai ký, job identity, source commit, subject digest và policy**. Một tool ký thuộc quyền PR không biến kết quả thành trusted release.

## 14. Cô lập runner theo trust zone, không dùng chung Linux user

Nếu CI runs trên máy chủ tự quản, câu hỏi không phải chỉ “job chạy trong container hay shell?” mà là **máy đó có tài nguyên gì và job có thể chạm tới đâu?**

### 14.1. Mô hình đề xuất

```mermaid
flowchart TB
    IN["Untrusted PR queue"] --> POOL["Ephemeral VM provisioner"]
    POOL --> VM1["VM A / isolated kernel<br/>Docker Engine A<br/>PR #101"]
    POOL --> VM2["VM B / isolated kernel<br/>Docker Engine B<br/>PR #102"]
    VM1 --> DESTROY1["Destroy VM A + disk after job"]
    VM2 --> DESTROY2["Destroy VM B + disk after job"]
    MAIN["Approved main commit"] --> RELVM["Trusted release VM<br/>separate daemon, cache, network"]
    RELVM --> RELEASE["Digest + attestations<br/>scoped registry push"]
```

Một **disposable VM** là một security boundary mạnh hơn việc chạy hai Docker containers với cùng host kernel/rootful daemon. Nhưng ngay cả VM cũng có rủi ro hypervisor/host/network/metadata/credentials; người quản trị phải patch và cấu hình security policy tương ứng.

### 14.2. Những điều phải kiểm tra với self-hosted runners

1. Runner có được tạo mới cho **từng job** và hủy toàn bộ VM/disk sau job không?
2. PR jobs có route tới production VPC, metadata/cloud credentials hoặc internal secrets service không?
3. Có Docker socket của **host chung** trong runner environment, nested container hay bind mount không?
4. Job có truy cập được SSH agent, PAT, keyring, registry credentials hoặc cloud service accounts ở host không?
5. Cache/workspace/logs còn tồn tại sau job? Ai có quyền ghi/đọc?
6. Runner có nhận jobs của **nhiều repositories/trust levels** theo cùng một Linux user không?
7. CI controller có khả năng chạy command thay job, thay image/container privileges hoặc thay daemon options không?
8. Egress, CPU, memory, PIDs, storage và job runtime có giới hạn hợp lý không?
9. Sau job kết thúc, có validation chứng minh VM đã bị **hủy/re-provision từ trusted image** không?
10. Có monitoring/alerting cho việc runner lạm dụng API, kết nối mạng bất thường và chi phí không?

**Dọn `rm -rf workspace` không chứng minh host đã sạch**: process nền, mounts, cron/systemd user services, Docker images, volumes, privileged socket state hoặc credential caches vẫn có thể tồn tại. Với arbitrary code, **recreate VM** đáng tin hơn chỉ “cleanup folders”.

### 14.3. Người dùng Linux riêng có đủ không?

Tạo `ci-user-1` và `ci-user-2` trên cùng host có thể hỗ trợ tách quyền POSIX, nhưng:

- Nếu cả hai thuộc group `docker` điều khiển **cùng rootful daemon**, cách ly gần như bị phá.
- Nếu dùng cùng rootless daemon/socket/user, jobs có thể thao tác state của nhau.
- Nếu runner đã privileged/container mount host paths rộng, UID separation không bảo vệ được.
- Nếu cả hai truy cập network/secrets chung, dữ liệu vẫn có thể bị đọc/exfiltrate.

**User separation chỉ là một lớp**, cần kết hợp daemon isolation, FS ACL, namespace, sandbox/VM, network restriction, credential scoping và cleanup.

## 15. Hạn chế privileged operations và network egress

### 15.1. Những cờ cần review chặt

| Docker/runtime option | Tại sao nhạy cảm? | Chính sách cho untrusted CI |
| --- | --- | --- |
| `--privileged` / `privileged: true` | Nới nhiều layers container isolation | Không dùng trên shared privileged host; bắt buộc review/sandbox |
| `--pid=host` / `--network host` | Dùng chung namespace host | Không cấp mặc định, nhất là cùng host production |
| `--userns=host` | Bỏ qua một số user namespace protections | Không dùng để chữa permission lỗi theo phản xạ |
| `--cap-add SYS_ADMIN` | Capability rất mạnh trong nhiều ngữ cảnh | Tránh, đánh giá chi tiết nếu workload cần |
| Bind mount `/`, `/etc`, `/var/lib/docker` | Có thể đọc/sửa host resources | Không cấp cho untrusted job |
| Bind `docker.sock` / privileged TCP API | Điều khiển Docker daemon | Không cấp khi daemon chứa tài nguyên quan trọng |
| `--device` / host devices | Chia sẻ phần cứng/kernel interfaces | Không cấp tùy tiện |
| BuildKit `security.insecure` | Nới build sandbox | Không cấp cho untrusted source |
| Direct internet/internal VPC egress | Exfiltration/SSRF và truy cập hạ tầng nội bộ | Chặn metadata/internal endpoints, allowlist khi khả thi |

**Không dùng “thêm một capability cho xong” để chữa lỗi môi trường builder** khi chưa xác định dependency nào đòi quyền đó. Nếu build cần nested container hoặc network đặc biệt, chọn loại runner VM thích hợp thay vì nới một host đang phục vụ workloads khác.

### 15.2. Không phải mọi outbound network đều xấu

CI cần tải base images, OS packages và dependencies từ registries được quản lý. Thiết kế thực tế:

- Cho phép **chỉ định** package registries, mirrors và build services được phép.
- Không cho untrusted runner truy cập Docker API của production, database, secret service hoặc cloud metadata endpoint.
- Kiểm soát DNS/proxies và tránh bypass qua network namespace `host`.
- Dùng timeout, quotas và logging cho bất thường; không tắt TLS verification để “fix CI”.
- Với build offline, chuẩn bị verified dependencies/mirrors và quy trình update CVEs.

Không dùng môi trường build **có sẵn production service account** rồi tin rằng firewall sẽ chặn mọi kênh exfiltration: credentials có thể gửi đến destination được phép nếu mã bị kiểm soát. **Đừng cấp credentials nếu job không cần chúng**.

### 15.3. Resource quotas và denial of service

Một untrusted PR có thể tạo rất nhiều containers/processes, ghi log vô hạn, chiếm disk bằng image layers và làm cạn CPU/RAM. Ngay cả daemon Rootless hoặc sandbox VM cũng cần:

- Giới hạn **job duration**, concurrency và compute budget.
- CPU/memory/PIDs/storage quotas theo VM/job; kiểm chứng cgroup enforcement.
- Network egress rate/connection limits nếu cần.
- Artifact/cache limits, retention và cảnh báo chi phí.
- Cơ chế hủy VM/runner khi vượt policy thay vì để job giữ trạng thái không giới hạn.

**Đừng chạy stress/prune/đo privileged escape trên runner dùng chung để chứng minh lý thuyết.** Có thể kiểm tra resource config và security policy bằng các lệnh đọc-only.

## 16. Image signing và provenance không sửa được host bị chia sẻ

Sau build, Docker/BuildKit có thể tạo SBOM/provenance và pipeline có thể ký image digest. Đây là bằng chứng hỗ trợ **truy vết artifact**, nhưng không chữa được việc PR đã được chạy trên privileged daemon:

- Nếu builder bị chiếm, attacker có thể tạo một image độc hại.
- Nếu signing identity được cấp cho cùng job đó, artifact độc hại có thể nhận **chữ ký hợp lệ**.
- Nếu provenance là metadata không được verify theo identity/trust policy, nó không phải assurance đầy đủ.
- Nếu registry tag mutable, người deploy phải xác minh **manifest/index digest** và signer/subject.
- Nếu image scan sạch, điều đó không chứng minh không có backdoor hoặc không có token bị lộ trong lúc build.

**Quy trình đúng:** build release từ approved commit trên trusted isolated builder, không cấp signing identity cho PR, generate attestations gắn với image digest, kiểm tra source/builder/workflow identity và policy **trước khi deploy**.

### 16.1. Tại sao có `--provenance` vẫn cần builder isolation?

BuildKit provenance có thể cho biết source, materials và builder metadata theo phạm vi attestation. Nhưng một assertion tự sinh trong một builder mà attacker kiểm soát chưa làm builder đó trở thành tin cậy. **Provenance + trusted builder identity + isolation + verification** là một chuỗi; provenance đơn lẻ chỉ là thông tin.

## 17. Các biện pháp phòng vệ theo lớp

```text
Layer 1: Source/CI policy
  protected branch, code review, workflow owners, event permissions

Layer 2: Runner isolation
  ephemeral VM, no shared host kernel/socket/secrets with production

Layer 3: Builder isolation
  per-job daemon/rootless when supported, no privileged host mounts

Layer 4: Credentials and network
  no secrets for PR, read-only scope, short-lived identities, egress policy

Layer 5: Cache/artifact boundaries
  separate cache write namespaces, verify digests, rebuild trusted source

Layer 6: Release verification
  scan/tests, approved commit, SBOM/provenance/signature + policy enforcement

Layer 7: Response and audit
  record principal/job/daemon/builder identity, isolate and rotate on incident
```

Không lớp nào tự đủ. Một workflow có `permissions: contents: read` nhưng chạy trên rootful Docker host production vẫn có vấn đề; một VM cô lập nhưng được cấp cloud-admin key vẫn có thể gây thiệt hại bên ngoài VM; một release có signature hợp lệ nhưng không verify source/builder identity vẫn có thể không đạt chính sách.

## 18. Lab 1 — Kiểm kê daemon và builder không thay đổi trạng thái

**Mục tiêu:** nhận diện CLI đang điều khiển Docker daemon nào, có quyền gì, builder nào được chọn, và liệu có dấu hiệu rootless hay không. **Không chạy build, không tạo container, không dừng daemon và không đọc dữ liệu của container khác**.

**Điều kiện:** được phép quan sát Docker Engine/CI runner tương ứng. Các lệnh dành cho Bash/POSIX shell trên Linux, macOS hoặc trong Linux VM; với PowerShell dùng lệnh tương đương khi có khác biệt.

### Bước 1. Xác định user, Docker context và endpoint

```bash
id
docker context ls
docker context show
docker context inspect "$(docker context show)"
docker version
```

Ghi lại:

- User/group của shell và Docker CLI context.
- Engine endpoint là Unix socket, SSH, TLS/TCP hay backend Desktop.
- Địa chỉ máy chủ (chỉ ghi trong báo cáo nội bộ), identity/version của server.
- Có credential/client certificate path nào được cấu hình ở client không?

**Không tự tin rằng tên context `default` có nghĩa là máy cá nhân an toàn**. Context chỉ là một lựa chọn endpoint; CI environment có thể dùng `DOCKER_HOST` hoặc override `--context`/`--host`. Không đăng output chứa hostnames/paths/certs lên issue công khai.

### Bước 2. Xem daemon security options

```bash
docker info --format 'name={{.Name}} server={{.ServerVersion}}'
docker info --format '{{json .SecurityOptions}}'
docker info --format 'cgroup_driver={{.CgroupDriver}}'
```

**Diễn giải:**

- Có mục `rootless` trong security options (nếu daemon reporting hỗ trợ): daemon Rootless, giảm host-root privileges.
- Chỉ thấy `name=rootless-test` trong context: **không đủ chứng minh Rootless**.
- Không thấy rootless: daemon có thể rootful với các security features khác; đừng tự khẳng định mọi container process có quyền root trên host.
- Có `userns`/`userns-remap`: cần hiểu daemon **có thể vẫn rootful**.

### Bước 3. Xem Docker socket trên Linux native host

```bash
# Chỉ khi host Linux thực có socket này:
if test -S /var/run/docker.sock; then
  ls -l /var/run/docker.sock
else
  echo "No rootful Unix socket at the usual path"
fi
```

Socket mode/group có thể cho thấy ai được kết nối, nhưng **đừng chmod/chgrp** để sửa lỗi trong lab. Docker Desktop, remote contexts và rootless daemons dùng endpoint khác; absence không chứng minh hệ thống không có Docker Engine.

### Bước 4. Xem builder hiện tại

```bash
docker buildx version
docker buildx ls
docker buildx inspect
```

`buildx inspect` không thêm `--bootstrap` để tránh khởi động builder. Ghi lại driver/endpoint và xét liệu PR và release có thể dùng **cùng builder state** hay không.

### Bước 5. Kết luận theo một bảng

| Câu hỏi | Bằng chứng đã có | Còn thiếu |
| --- | --- | --- |
| CLI trỏ daemon nào? | Context/endpoint, `docker version` | Overrides của riêng từng CI step |
| Daemon rootful hay rootless? | Security Options, endpoint | UID/host service identity nếu cần |
| User có quyền mở Docker socket? | `id`, socket owner/group/ACL | Có thể có authz proxy/policy khác |
| Builder thực ở đâu? | `buildx ls/inspect` | Builder runtime config và trust zone |
| Có thể an toàn chạy PR không tin cậy không? | **Chưa thể kết luận chỉ từ CLI** | Runner isolation, secrets/network/cache, VM lifecycle |

**Đáp án trọng tâm:** Một `docker info` thành công không thể thay cho security review của runner. Cần xác minh **daemon, host, credentials và nguồn mã CI** trước khi cho arbitrary code chạy.

## 19. Lab 2 — Review cấu hình CI có gắn Docker socket

**Mục tiêu:** phân loại một cấu hình rủi ro từ chính văn bản, không chạy nó.

### 19.1. Cấu hình cần đánh giá

```yaml
# CI configuration MINH HỌA: không triển khai.
services:
  pipeline:
    image: example/ci-runner:latest
    user: "10001:10001"
    privileged: true
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - /srv/ci-cache:/cache
      - /home/ci/.docker:/home/ci/.docker:ro
    environment:
      BUILD_MODE: "pr"
      DOCKER_HOST: "unix:///var/run/docker.sock"
```

Giả sử job này đọc source từ một public PR fork, rồi thực thi `docker buildx build .` và `npm ci`. Host chạy pipeline cũng chứa application containers và production volumes.

### 19.2. Tìm ít nhất tám rủi ro

| Dấu hiệu | Vì sao nguy hiểm? | Biện pháp gốc |
| --- | --- | --- |
| PR source không tin cậy | Dockerfile/installer/test có thể chạy mã tùy ý | PR isolated runner |
| `privileged: true` | Nới container isolation, không phù hợp shared host | Bỏ privileged hoặc dùng isolated VM |
| Host rootful socket | Có quyền quản lý host daemon | Không gắn host socket |
| Socket mount `:ro` | Không giới hạn Docker API requests nếu kết nối được | Loại đường API hoặc policy broker + sandbox |
| Registry client config mount | Có thể lộ Docker credentials/contexts | Không cấp secrets cho PR |
| Cache host dùng chung | Có khả năng poisoning/read dữ liệu jobs khác | Tách cache và quyền write theo trust |
| Host còn chạy production | PR lạm dụng daemon có thể ảnh hưởng services thật | Tách host/VM hoàn toàn |
| `image: ...:latest` | Base runner mutable, khó audit | Pin/mirror/review runner image |
| `DOCKER_HOST` trỏ socket privileged | Xác định rõ daemon nhạy cảm được dùng | Trỏ daemon của VM disposable |
| Chạy `npm ci` | Lifecycle scripts/dependencies có thể thực thi | Chạy trong môi trường untrusted với no secrets |

**Một câu sửa sai:** “Chỉ cần đổi `:ro` sang `:ro,Z` hoặc thêm `user: 10001` là an toàn.” Không đúng: quyền Linux filesystem hoặc SELinux labels có thể ảnh hưởng khả năng mở socket, nhưng **không tạo API role read-only** sau khi đã kết nối.

### 19.3. Thiết kế thay thế

```text
PR source (untrusted)
  -> short-lived clean VM, no production routes
  -> VM-local Docker daemon / isolated BuildKit
  -> no privileged credentials or shared Docker socket
  -> cache namespace per PR / verified read-only cache
  -> test report and untrusted image digest
  -> destroy VM

Approved merge commit
  -> trusted builder/VM (separate)
  -> verified source + dependencies
  -> scoped registry push and attestation
  -> deploy only after policy verification
```

Giải pháp thay thế **không bắt buộc** một công nghệ runner cụ thể; có thể dùng hosted VMs, managed isolated builders hoặc tự quản lý ephemeral VMs. Điều cốt lõi là **không chia shared privileged Docker Engine** giữa untrusted jobs và tài nguyên quan trọng.

## 20. Lab 3 — BuildKit secret mount với chuỗi giả trên VM riêng (tùy chọn)

**Lab này được phép thực hiện chỉ trên Docker Engine của VM/runner dùng riêng mà bạn sở hữu hoặc được cấp để thử**, không phải production/shared daemon. Mục tiêu là thấy secret mount có vòng đời ở build step, nhưng **không kết luận rằng untrusted build code có thể an toàn nhận secret thật**.

### 20.1. Cấu trúc thư mục học tập

```text
ci005-secret-lab/
├── Dockerfile
├── .dockerignore
└── dummy-token.txt
```

Tạo thư mục và dummy token bằng Bash:

```bash
mkdir -p ci005-secret-lab
cd ci005-secret-lab
printf 'NOT-A-REAL-SECRET-005\n' > dummy-token.txt
```

Không đặt PAT/cloud key/SSH key thật vào thư mục này. `dummy-token.txt` chỉ là **dữ liệu giả** giúp minh họa mount.

### 20.2. File `Dockerfile`

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23

RUN --mount=type=secret,id=demo,required=true \
    sh -eu -c 'test -s /run/secrets/demo && echo secret-was-mounted'

CMD ["sh", "-ec", "test ! -e /run/secrets/demo && echo no-secret-in-runtime"]
```

### 20.3. File `.dockerignore`

```dockerignore
dummy-token.txt
.git
.env
*.pem
*.key
```

`.dockerignore` loại token giả khỏi **build context thông thường**. Lệnh `--secret src=...` cấp token **tường minh cho BuildKit**, độc lập với việc file không nằm trong context. Không coi `.dockerignore` là bảo vệ khi user đã có quyền truyền file bằng kênh khác.

### 20.4. Thử thiếu secret

```bash
# Expected failure vì required=true và không cấp secret.
docker buildx build --progress=plain --load \
  -t ci005-secret-lab:local .
```

Nếu BuildKit hỗ trợ Dockerfile frontend, build sẽ báo thiếu secret. Đây là lỗi dự kiến trong lab; không đổi thành `required=false` để che lỗi khi production thật sự phụ thuộc private package.

### 20.5. Cấp fake token qua secret mount

```bash
docker buildx build --progress=plain --load \
  --secret id=demo,src=./dummy-token.txt \
  -t ci005-secret-lab:local .

docker run --rm ci005-secret-lab:local
docker history --no-trunc ci005-secret-lab:local
```

Kỳ vọng output khi build là `secret-was-mounted` và khi chạy container là `no-secret-in-runtime`. Secret value **không được in ra** bởi Dockerfile lab. `docker history` giúp kiểm tra metadata có chứa command/giá trị đáng ngờ không; **không đủ chứng minh mọi layer/cache/output khác hoàn toàn không có secret**.

### 20.6. Rút ra bài học đúng

1. BuildKit `--secret` tốt hơn `ARG`/`ENV` để truyền credential cho bước build **được tin cậy**.
2. **Untrusted Dockerfile `RUN` vẫn có thể đọc secret** nếu được mount và gửi nó qua network.
3. Vì vậy **PR job không được cấp production token ngay cả khi dùng `--secret` chuẩn**.
4. Build output và cache có thể bị ảnh hưởng bởi code trong Dockerfile; không tự promote artifact lab thành release.
5. Run trên **VM disposable** giúp giảm thiệt hại tới các jobs khác nếu build code bị kiểm soát.

### 20.7. Dọn đúng phạm vi

```bash
# Chỉ sau khi xác minh đây là VM riêng và tag đúng image lab:
docker image inspect ci005-secret-lab:local --format '{{.Id}}'
docker image rm ci005-secret-lab:local
```

Không chạy `docker system prune` hoặc xóa volumes/caches của daemon khác. Xóa directory `ci005-secret-lab` bằng file manager hoặc lệnh có kiểm tra đúng đường dẫn nếu không còn cần; lab không tạo secret Docker runtime.

## 21. Lab 4 — Audit một pipeline CI trước khi bật cho PR fork

Lab này chỉ đọc cấu hình và đưa ra quyết định, **không tạo workflow thật, không chạy mã từ fork**.

### 21.1. Bối cảnh

```text
Repo: team/backend
Public: yes, bất kỳ người dùng nào có thể gửi PR từ fork
Runner: self-hosted persistent Linux, nhận nhiều repositories
Host: cũng chứa database staging và private artifact cache
Docker: rootful dockerd, runner trong group docker
Workflow: chạy npm ci và docker buildx build từ PR head
Credentials: GITHUB_TOKEN, registry push PAT, OIDC cloud identity
Cache: type=registry ref=registry/team/backend:buildcache
Release: tải image tar của PR rồi push tag stable
```

### 21.2. Tìm ranh giới bị vi phạm

| Câu hỏi audit | Tình trạng trong kịch bản | Đề xuất |
| --- | --- | --- |
| Source PR có được thực thi không? | Có, qua installer và Dockerfile | Chỉ trên sandbox isolated |
| Daemon rootful chung host? | Có, runner thuộc group docker | Không cho PR dùng daemon đó |
| Có dữ liệu job/host khác? | DB staging và private cache | Tách host/VM, network, storage |
| Có registry push PAT? | Có | Thu hồi khỏi PR; push chỉ trusted release |
| Có cloud OIDC capability? | Có | Không cho PR xin credentials quyền cao |
| Cache có người ghi không tin cậy? | Có | Tách cache; không promote cache PR |
| Artifact có trust transition? | Không, image tar PR được push stable | Rebuild approved commit, verify digest/evidence |
| Runner có tái tạo hoàn toàn sau job? | Không | Ephemeral VM/re-provision |
| Workflows/permissions được review? | Chưa rõ | Protected branch, CODEOWNERS, permissions |

### 21.3. Thay đổi kiến trúc để đạt điều kiện tối thiểu

- PRs chạy trên **runner/VM disposable**, Docker daemon của VM đó, không internal network/privileged host socket.
- Job nhận only `contents: read` theo chính sách nền tảng, không có push/deploy/OIDC identity quan trọng.
- PR artifacts chỉ dùng làm báo cáo validation; không tải/thực thi chúng trên privileged runner.
- Protected branch có approval và workflow owners; release runner tách riêng đọc **exact merged commit SHA**.
- Release có scoped credential ngắn hạn, image digest, attestation/source/builder policy trước push/deploy.
- Cache độc lập theo trust zone; không shared writable cache giữa PR và release.
- Có audit principal, runner VM ID, Docker context/endpoint, buildx builder, registry events.

### 21.4. Mục tiêu hoàn thành

Vẽ lại đường đi sao cho **không tồn tại kết nối có quyền cao từ untrusted code tới trusted daemon**. Sau đó kiểm tra từng cạnh: ngay cả khi không thấy `docker.sock`, liệu `DOCKER_HOST`, SSH key, GitHub token, artifact API, registry cache hoặc private network có tạo **một đường vòng** không?

## 22. Lab 5 — So sánh output của “quyền khác nhau” mà không khai thác host

Hãy đọc bốn bản cấu hình và chọn mức tin cậy phù hợp:

### Mô hình A

```text
User: non-root
Container: unprivileged
Docker socket: bind-mounted :ro, group permissions cho kết nối
Daemon: rootful production
Source: PR từ fork
```

**Đánh giá:** Không an toàn để chạy untrusted PR. Non-root/unprivileged container không chặn Docker API privilege nếu socket kết nối được; `:ro` không tạo API read-only.

### Mô hình B

```text
User: root in container
Runner: fresh disposable VM
Docker: VM-local rootful daemon
Source: PR từ fork
Secrets: none
Network: deny production/internal, allow package mirrors only
VM lifecycle: destroyed after job
```

**Đánh giá:** Có thể phù hợp cho untrusted PR sau khi kiểm tra VM/hypervisor/network isolation, quotas và policy. Root trong **VM disposable** khác rất xa rootful daemon trên **shared production host**; vẫn phải bảo vệ VM platform.

### Mô hình C

```text
User: non-root
Docker: rootless daemon của shared CI user
Jobs: PR và release cùng dùng socket/cache
Release secret: tồn tại ở workspace của shared user
```

**Đánh giá:** Không đủ. Rootless giảm host-root quyền nhưng PR có thể thao tác mọi state/host files mà shared user truy cập được, có thể đọc/đổi cache, release artifacts và secret.

### Mô hình D

```text
PR runner: ephemeral, no trusted secrets, isolated builder
Trusted release: separate clean runner, protected commit
Registry identity: short-lived and write only to expected namespace
Image: digest + signed provenance, verify before deploy
Docker API: no access from PR to release/production daemon
```

**Đánh giá:** Đây là kiến trúc phù hợp hơn. Phải kiểm tra implementation thực tế (network rules, host metadata, artifact store, audit logs) thay vì tin mô tả policy trên giấy.

### Bài tập

1. Mô hình nào sai dù đã dùng UID non-root? **A và C**.
2. Mô hình nào vẫn có thể cấp khả năng tạo privileged containers nhưng **trong VM được hủy sau job**? **B**, với boundary đúng.
3. Mô hình nào mô tả trust transition và release evidence? **D**.
4. Có thể nói B/D “an toàn tuyệt đối” không? **Không**; còn dependency, image, hypervisor, credentials và network risks.

## 23. Runbook ứng cứu khi nghi CI job chiếm Docker daemon

Khi có dấu hiệu Docker API/runner bị kiểm soát, **không chỉ xóa container của job rồi khởi động lại runner**. Nếu attacker đã điều khiển rootful daemon hoặc có quyền trong shared host, phải xem **host, images, volumes, containers, tokens và mọi job cùng daemon** là có thể bị ảnh hưởng.

### 23.1. Dấu hiệu đáng điều tra

- Container/image/volume/network mới xuất hiện mà không tương ứng CI run được phép.
- Docker daemon/runner logs có request hoặc endpoint lạ, tạo container privileged/mount path bất thường.
- PR build truy cập `docker.sock`, Docker TCP API, host networking hoặc private VPC không được cấp.
- Registry tag/digest/caches thay đổi không có trusted release run.
- Runner còn process/container sau job, hoặc disk/network usage bất thường.
- CI output/logs có token/certificate/private key; cloud account có hoạt động bất thường.
- Builder bị đổi config/driver/endpoint, cache bị export tới một registry khác.
- Một workflow privileged chạy PR source qua `pull_request_target` hoặc chuỗi `workflow_run` không có trust gate.

**Không có alert chưa đủ chứng minh không bị xâm nhập.** Daemon logs, CI telemetry và network monitoring có thể chưa thu đủ; cần điều tra nguyên nhân và khoảng thời gian ảnh hưởng.

### 23.2. Quy trình từng bước

1. **Dừng nhận jobs mới** vào runner/daemon nghi ngờ và ngăn pipeline publish/deploy từ đường đó; phối hợp chủ sở hữu hệ thống.
2. **Cô lập network/credentials** theo incident plan, chú ý tránh làm mất bằng chứng hoặc gây gián đoạn tài nguyên không liên quan.
3. **Thu thập evidence:** runner/job IDs, PR commit/actor, source/workflow revisions, daemon identity/version, Docker events/containers/images/mounts, registry logs, cache refs và network traces.
4. **Giả định credentials đã có thể bị lộ** nếu chúng có mặt ở host/runner/CI job: revoke/rotate registry PAT, GitHub/CI tokens, SSH/mTLS keys, cloud credentials, signing identity theo phạm vi.
5. **Xác định phạm vi daemon:** rootful/shared daemon có những workloads, volumes hoặc data paths nào? Có các services khác cùng host bị tác động không?
6. **Quarantine artifacts và caches** được tạo/ghi trong khoảng nghi vấn, chặn promotion; lưu hashes/metadata phục vụ điều tra.
7. **Re-provision VM/runner/daemon từ trusted image** và config được review, thay vì tin vào việc xóa một container/volume là đủ.
8. **Build lại release artifacts** từ approved commit với verified dependencies trên trusted clean builder; tạo digest mới, SBOM/provenance/signature phù hợp.
9. **Verify/redeploy/rollback** theo release policy và kiểm tra production data/volumes/certificates; đánh giá data exfiltration.
10. **Postmortem:** root cause, affected run IDs, detection gaps, privilege reduction, cache isolation, code review policy và diễn tập incident.

### 23.3. Không tự xóa hết state để “làm sạch”

```text
Sai: chạy docker system prune -a --volumes trên shared host.
Sai: chmod 666 docker.sock để truy cập cứu hộ.
Sai: chỉ restart dockerd rồi tiếp tục trusted release.
Sai: chỉ xóa PR container rồi coi host không bị chiếm.
Đúng: isolate, evidence, rotate, re-provision từ trusted base, verify.
```

Prune có thể xóa forensic evidence, cache hoặc volumes có dữ liệu cần giữ. Nếu host/daemon thật sự bị compromise với mức rootful, việc phát lại backup/scan sơ bộ có thể không đủ; đội vận hành/security cần quyết định **rebuild host** và khôi phục dữ liệu theo runbook.

### 23.4. Khi socket credentials lộ

Nếu Docker mTLS client key hoặc SSH key có quyền Docker host bị đưa vào PR/log/image:

- Hủy/rotate credential, điều tra mọi client đã dùng identity đó.
- Kiểm tra daemon/API access logs và hiệu lực CA/policy, không chỉ rotate một tên file.
- Tách secret khỏi CI PR job, thu hẹp endpoint access và mạng.
- Nếu đã có quyền rootful Docker API trên production host, kiểm tra giả thiết **host integrity đã mất** cho tới khi có evidence đủ bác bỏ.

### 23.5. Nếu chỉ có rootless daemon bị dùng sai

Không tự gọi đó là “root compromise”, nhưng vẫn phải điều tra **tất cả dữ liệu/containers/volumes của user rootless**, các token ở home/workspace, registry/cache và khác jobs có chung user. Rootless giảm privilege escalation lên host root nhưng không vô hiệu hóa data theft hoặc output manipulation trong scope user.

## 24. Bảng chẩn đoán CI/Docker theo lớp quyền

Các lỗi quyền không nên được sửa bằng cách mở Docker daemon cho mọi người. Hãy xác định **lệnh chạy ở đâu, với identity nào, và nguyên tắc nào bị vi phạm**.

| Triệu chứng | Khả năng | Xác minh ít phá hủy | Hướng xử lý |
| --- | --- | --- | --- |
| `permission denied` với `/var/run/docker.sock` | UID/GID/ACL không được phép truy cập socket rootful | `id`, `ls -l`, context, job identity | Không `chmod 666`; đổi kiến trúc builder/runner có quyền hợp lệ |
| CI shell không dùng `sudo` nhưng Docker chạy được | Runner thuộc group docker | `id`, socket owner/group, daemon info | Coi như quyền daemon mạnh, không dùng cho untrusted PR trên host quan trọng |
| Socket được bind `:ro` nhưng vẫn gọi Docker API | Read-only bind không giới hạn socket protocol | Review Compose/CI mounts | Bỏ socket hoặc dùng broker có authz + isolated builder |
| Docker CLI trỏ sai daemon | `DOCKER_HOST`, `DOCKER_CONTEXT`, explicit `--host` | `docker context inspect`, env names, logs | Chọn đúng VM sandbox endpoint; không đổi production context bằng tên |
| `docker buildx ls` có nhiều builders | Job có thể chọn remote/trusted builder ngoài ý muốn | Build flags/`--builder`/environment | Chỉ cho PR builder isolated, explicit selected backend |
| `docker buildx inspect --bootstrap` tạo resource | Lệnh bootstrap builder state | Review CLI flags | Dùng `inspect` read-only khi audit |
| PR job cần private package nhưng không có token | Security policy intentionally withholds secrets | Job event/trust, package source | Tách validation hoặc trusted test path; không cấp release token cho PR |
| `pull_request_target` job checkout PR head | Privileged workflow thực thi untrusted code | Workflow event/ref/checkout | Không chạy PR code trong privileged context |
| `workflow_run` tải artifact PR rồi thực thi | Trust transition không có verify | Artifact provenance/run/source, release steps | Treat artifact as data; build lại approved commit |
| Runner self-hosted vẫn chứa container cũ sau job | Persistent shared state | Runner lifecycle, local Docker state, node audit | Recreate VM/runner; không dựa vào thư mục cleanup |
| CI dùng DinD nhưng service `privileged` trên shared host | DinD không là ranh giới VM | Runner config, Docker service privileges | Tách VM; đánh giá rootless/least-privileged builder |
| Rootless Docker job đọc được cache của job khác | Shared user/socket/cache | `docker info`, ownership/cache scope | Per-job daemon/user/VM, cache trust separation |
| `userns-remap` đã bật nhưng socket vẫn rootful | Daemon vẫn root | Docker Security Options, host daemon identity | Không cho untrusted code Docker API |
| Docker socket được expose qua TCP | Endpoint có thể bị truy cập ngoài dự kiến | Daemon listener/config, firewall, TLS policy | Không plaintext; SSH/mTLS + allowlist + privilege review |
| TLS client có cert hợp lệ vẫn quyền quá cao | Authenticated không có fine-grained authz | API authz policy, certificate scope | Broker/authorization + isolated builder |
| Remote builder có thể thấy private source | Context gửi tới backend remote | Builder endpoint và context scope | Minimize build context, approved backend, no extra secrets |
| Dockerfile `RUN` gửi request bất thường | Installer/PR code thực thi trong build | Build logs, egress metrics, Dockerfile/scripts | Isolate builder, restrict network, investigate |
| `--secret` vẫn rò token | Untrusted `RUN` cố ý đọc/in/gửi secret | Source code review, logs, egress, token audit | Revoke token, không cấp cho PR, scoped secrets |
| `ARG` không có trong container nhưng token vẫn lộ | History/provenance metadata hoặc build logs | Image history, attestations trong phạm vi được phép | Rotate, thay bằng secret mount, rebuild clean |
| PR không ghi được GitHub cache | Event policy/permissions giới hạn cache write | Workflow event, provider cache policy | Không cấp cache write vượt trust; dùng read-only/separate cache |
| Trusted release đọc cache của PR | Namespace/read/write policy sai | `cache-from`/`cache-to` refs, access controls | Cách ly cache, rebuild trusted |
| Image tag đã thay dù CI report không có release | Registry token/tag mutation | Registry audit, digest, CI run IDs | Rotate credentials, lock release namespace và verify digest |
| Container runtime non-root nhưng host bị lạm dụng | Daemon API hoặc privileged mount | Socket access, Docker API audit | Sửa kiến trúc isolation; `USER` không giải quyết |
| CI builder báo thiếu cgroup/network feature | Kernel/rootless limitations | Docker info, runner VM backend | Chọn runner được cấu hình đúng; không bật `--privileged` mù quáng |
| Job timeout, disk/CPU đầy | PR resource exhaustion/DoS | Runner metrics, job quotas, cache growth | Limits, ephemeral teardown, autoscaling policy |
| Signing artifact thành công nhưng source không trusted | Signing key được cấp quá sớm | Attestation identity, workflow run, commit | Ký chỉ trong trusted release, verify policy |

### 24.1. Bốn câu hỏi khi gặp `permission denied`

1. **Client hiện kết nối daemon nào?** Host socket, remote TLS/SSH hay rootless user socket?
2. **Tài khoản/job có nên được phép điều khiển daemon đó không?** Nếu là PR untrusted và production daemon, câu trả lời nên là **không**.
3. **Nhu cầu thực là build/test hay quản trị host?** Nếu chỉ cần build, chọn runner/builder isolated thay vì cấp docker group.
4. **Có môi trường VM dùng một lần hoặc broker API hẹp thay thế không?** Nếu có, đây thường là cách sửa thiết kế tốt hơn việc thay socket ACL.

**Tín hiệu lỗi có thể là biện pháp bảo vệ đang hoạt động.** Không làm cho lệnh Docker “chạy được bằng mọi giá” nếu phải mở đường tới tài nguyên quan trọng.

## 25. Checklist chấp nhận một runner cho untrusted Docker build

### 25.1. Nguồn và workflow

- [ ] Repo/PR/fork trust level đã được phân loại; không tự cho private repo là trusted.
- [ ] Có review cho `Dockerfile`, CI workflow, dependency files/lockfiles và scripts.
- [ ] `pull_request_target` và `workflow_run` không checkout/thực thi untrusted code với quyền cao.
- [ ] PR workflow có `permissions` tối thiểu và không phát hành/triển khai.
- [ ] Không inject PR title/body/branch name trực tiếp như shell code.
- [ ] Release workflow chạy từ protected approved commit, có gate xác minh.

### 25.2. Runner và daemon

- [ ] Runner PR là **ephemeral VM/isolated environment**, không chia host production.
- [ ] Không có host rootful Docker socket mount, Docker group quyền cao hoặc Docker API credentials production.
- [ ] Rootless/userns-remap được hiểu đúng là defense in depth, không được dùng thay isolation.
- [ ] DinD privileged nếu có được giới hạn trong VM cô lập/đã review, không shared multi-tenant host.
- [ ] Docker CLI contexts/`DOCKER_HOST`/Buildx builder không trỏ sang trusted daemon ngoài ý muốn.
- [ ] Builder/daemon state, images, volumes, workspace và cache được tách theo job/trust zone.
- [ ] Không reuse persistent runner bị PR tác động cho trusted release.
- [ ] VM/container runtime, kernel, Docker Engine, BuildKit và actions được patch theo policy.
- [ ] Có cơ chế teardown/re-provision và bằng chứng runner đã bị hủy sau job.

### 25.3. Credentials và network

- [ ] PR không có deploy/signing/registry push/cloud-admin secrets.
- [ ] Token cần thiết là **short-lived**, scoped, chỉ cấp đúng job và đúng resource.
- [ ] BuildKit secret/SSH mounts chỉ dùng trong trusted build steps cần credential.
- [ ] Docker socket/TCP endpoint bảo vệ authentication/authorization; không `chmod 666`, không plaintext API.
- [ ] Không có Docker mTLS/SSH client key được đưa vào build context, image hoặc PR workspace.
- [ ] Egress từ PR không vào production network, metadata service hoặc secret endpoint.
- [ ] Không dùng `--privileged`, host namespaces, extra capabilities hoặc host mounts nếu không có đánh giá riêng.
- [ ] VM/job CPU/RAM/PIDs/disk/timeouts/egress quotas được enforce.

### 25.4. Artifacts, cache và deployment

- [ ] PR không ghi cache registry namespace mà trusted release đọc như trusted input.
- [ ] Images/artifacts/scan reports của PR được gắn nhãn untrusted và có retention riêng.
- [ ] Trusted release **build lại approved commit** hoặc kiểm chứng attestation theo policy nghiêm ngặt.
- [ ] Base images/dependencies được pin và cập nhật qua review; không dựa duy nhất vào tag mutable.
- [ ] Release image gắn digest, SBOM/provenance/signature và kiểm chứng ở deployment.
- [ ] Không cấp signing identity cho PR builder.
- [ ] Có audit Docker API, builder, runner ID, CI job ID, registry changes và source commit.
- [ ] Có runbook revoke/rotate, cách ly VM, quarantine cache và rebuild sạch.

### 25.5. Mẫu quyết định go/no-go

| Điều kiện | PASS khi | NO-GO khi |
| --- | --- | --- |
| Daemon scope | Chỉ VM/tenant sandbox riêng | Shared production/rootful Docker daemon |
| Runner lifecycle | Ephemeral/clean và teardown có evidence | Persistent shared runner không tin cậy |
| Credentials | No privileged PR secrets | Cloud/registry/signing token quyền ghi trong PR |
| Builder permissions | Quyền tối thiểu, không host secrets | Privileged shared DinD hoặc host socket rộng |
| Cache | Namespace/provenance trust tách biệt | PR có write access tới trusted release cache |
| Network | Egress scoped, không reach internal prod | Truy cập production/metadata services |
| Release | Approved commit và digest verification | Promote artifact PR trực tiếp không kiểm chứng |

**Nếu một tiêu chí NO-GO quan trọng vẫn còn, không cần chạy thử “Docker escape” để chứng minh cần sửa.** Đã đủ bằng chứng kiến trúc rằng untrusted code nhận quyền không phù hợp.

## 26. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Vì sao chạy một container CI với `user: "10001:10001"` không đủ bảo vệ host nếu container có quyền mở rootful Docker socket?

**Câu 2.** `/var/run/docker.sock` là một file hoặc đường giao tiếp gì? Lệnh `docker ps` gửi yêu cầu tới đâu?

**Câu 3.** Tại sao Linux user thuộc group `docker` thường không cần `sudo` nhưng có thể có quyền mạnh tương đương root?

**Câu 4.** Gắn `/var/run/docker.sock:/var/run/docker.sock:ro` có biến Docker API thành API chỉ đọc không?

**Câu 5.** Nêu ba loại dữ liệu/tài nguyên có thể bị ảnh hưởng nếu CI untrusted có quyền gọi daemon dùng chung.

**Câu 6.** Phân biệt `Dockerfile USER`, `userns-remap` và Docker Rootless mode theo đặc quyền của **daemon**.

**Câu 7.** Nếu CI dùng một rootless Docker daemon của cùng user với release job, có phải PR và release đã tách biệt an toàn không?

**Câu 8.** Docker-outside-of-Docker (DooD) là gì và rủi ro điển hình của nó?

**Câu 9.** Docker-in-Docker (DinD) có luôn an toàn vì daemon ở bên trong một container khác không?

**Câu 10.** Vì sao DinD `privileged` trên host dùng chung khác với DinD nằm trong một VM disposable riêng?

**Câu 11.** Nếu một Docker daemon ở remote host qua mTLS, người dùng có client cert hợp lệ có tự bị giới hạn quyền chỉ đọc không?

**Câu 12.** Docker authorization plugin có thể thay thế toàn bộ VM isolation cho arbitrary untrusted Dockerfile không? Vì sao?

**Câu 13.** Tên Docker context là `rootless` có đủ chứng minh daemon đang Rootless không?

**Câu 14.** Khi điều tra lệnh Docker trong CI, cần kiểm tra những nơi nào để biết endpoint thực?

**Câu 15.** Vì sao `docker buildx inspect --bootstrap` không nên được coi là thao tác quan sát không làm thay đổi trạng thái?

**Câu 16.** Trong một PR job, Dockerfile có `RUN npm ci`. Vì sao đây là thực thi mã không tin cậy dù final image không có các build scripts?

**Câu 17.** `RUN --mount=type=secret` bảo đảm điều gì và không bảo đảm điều gì?

**Câu 18.** Tại sao không truyền private registry PAT bằng `ARG` hoặc `ENV`?

**Câu 19.** Có nên cấp registry push token cho pull request từ fork nếu job cần kéo một base image public không?

**Câu 20.** Tại sao `pull_request_target` có rủi ro khi checkout và chạy code của PR head?

**Câu 21.** `workflow_run` hoàn thành sau PR validation. Trusted workflow có thể chạy thẳng binary artifact của PR không?

**Câu 22.** GitHub-hosted ephemeral VM và self-hosted persistent runner khác gì về rủi ro compromise tồn tại giữa jobs?

**Câu 23.** Nếu self-hosted runner dùng group `docker` nhưng không có socket mount trong container PR, đã đủ an toàn chưa?

**Câu 24.** Vì sao `docker-container` Buildx driver không tự xóa được quyền API khi CI vẫn điều khiển rootful host daemon?

**Câu 25.** `--allow security.insecure` hoặc `--network host` của BuildKit cần được xem là gì đối với PR?

**Câu 26.** Tại sao cache registry do PR được phép ghi không nên làm `--cache-from` cho release một cách vô điều kiện?

**Câu 27.** Khi nào một artifact/digest được coi là đủ tin để deploy?

**Câu 28.** Một image có SBOM/signature hợp lệ nhưng ký ngay trên PR runner có production signing identity: đâu là lỗi kiến trúc?

**Câu 29.** Một runner non-root có route vào production VPC và cloud service account. VM isolation có tự ngăn data exfiltration ra khỏi VM không?

**Câu 30.** Vì sao tách Linux UID trên cùng host chưa đủ nếu mọi user có quyền cùng một Docker daemon?

**Câu 31.** Nếu có lỗi `permission denied` khi PR gọi `docker.sock`, cách xử lý an toàn ở cấp thiết kế là gì?

**Câu 32.** Tại sao chạy `docker system prune -a --volumes` ngay khi nghi bị tấn công là sai?

**Câu 33.** Nếu registry token bị lộ qua image history/provenance, chỉ xóa tag rồi tiếp tục CI có đủ không?

**Câu 34.** Khi một CI runner bị nghi compromise, vì sao nên re-provision VM thay vì chỉ xóa workspace?

**Câu 35.** Nêu ba quyền mà PR job thường **không được nhận**.

**Câu 36.** Nêu ít nhất năm bằng chứng trước khi cho phép một runner xử lý arbitrary PR Docker build.

### Gợi ý đáp án

1. UID của CI process không hạn chế requests mà rootful Docker daemon sẽ thực thi khi process có quyền API; daemon vẫn có quyền host cao.
2. Unix socket giao tiếp Docker Engine API; CLI gửi HTTP API requests tới `dockerd`, không trực tiếp tự tạo container.
3. Quyền gọi rootful Docker API cho khả năng tạo containers và mount host tài nguyên nhạy cảm, tương đương nhiều tác vụ host root.
4. Không. `:ro` là read-only filesystem mount, không phải quyền read-only trên Docker API protocol.
5. Containers, host bind mounts, volumes, images, networks, Docker cache, registry credentials hoặc các jobs khác.
6. `USER` đổi process UID; `userns-remap` map container UID nhưng daemon vẫn rootful; Rootless chạy daemon/containers không cần host root.
7. Không. Người có socket rootless vẫn quản lý resources của daemon/user; PR có thể đọc/đổi cache/volumes/secrets cùng user.
8. Docker CLI của job dùng **daemon host** qua mounted socket; rủi ro cấp quyền điều khiển host rootful daemon cho untrusted code.
9. Không. DinD classic có thể cần `privileged` và chia host kernel; phải đánh giá parent host/VM.
10. VM disposable có boundary kernel/host resources riêng và được hủy sau job; privileged DinD trên shared host có thể đe dọa các workloads khác.
11. Không. TLS xác thực/mã hóa transport; authenticated client có thể có quyền API rất rộng nếu không có authorization phù hợp.
12. Không nên xem nó là thay thế. Authorization phải bao phủ đúng API paths/protocols và không loại bỏ arbitrary build code trong builder.
13. Không. Context là nhãn. Dùng daemon `SecurityOptions`, endpoint và host identity để xác minh.
14. Docker context, `DOCKER_HOST`/`DOCKER_CONTEXT`, explicit flags, Buildx builder selection, credential/SSH/TLS paths và CI job environment.
15. `--bootstrap` có thể khởi động builder/create state; audit read-only nên dùng `inspect` không bootstrap.
16. Package lifecycle scripts hoặc build tooling của PR/dependencies có thể chạy trong builder ngay tại build time và truy cập tài nguyên được cấp.
17. Secret xuất hiện tạm ở bước `RUN`, không tự tồn tại trong final image; `RUN` được cấp secret vẫn có thể đọc/in/gửi nó ra ngoài.
18. `ARG` có thể lộ qua history/provenance, `ENV` tồn tại trong image config; dùng BuildKit secret mounts trong trusted build.
19. Không. Base image public không cần credential push; PR chỉ cần quyền đọc tối thiểu nếu thực sự cần.
20. Workflow privileged có thể được cấp secrets/token ghi của base repo, còn PR head chứa mã do fork kiểm soát.
21. Không. Artifact PR là untrusted input; cần schema/identity verification và thường build lại approved commit trong trusted job.
22. Ephemeral VM giảm persistence/cross-job contamination; self-hosted shared runner có thể giữ process, disks, sockets, tokens sau job.
23. Không. Group Docker trên host là quyền mạnh nếu job có đường tới socket/API; phải audit runner host và mọi access path.
24. Driver builder container không tự ngăn CLI thực hiện Docker API calls khác tới cùng rootful daemon.
25. Dangerous entitlements cần review và sandbox isolation; không bật tự động để build PR thành công.
26. PR có thể ghi cached binaries/intermediate outputs, tạo cache poisoning/cross-trust contamination; tách write scopes và verify.
27. Từ approved commit trên trusted builder; digest được verify cùng signer/builder/source/workflow policy, tests/scan và deployment approval.
28. Signing identity được cấp cho untrusted job, kẻ gửi PR có thể khiến artifact của họ được ký đúng credential; phải chỉ sign từ trusted release.
29. Không. Job vẫn có thể truy cập production resources qua network/credential đã cấp; phải hạn chế network và identity.
30. Tất cả vẫn điều khiển cùng daemon rootful và các tài nguyên mà nó quản lý; UID separation không tạo Docker API isolation.
31. Không cấp quyền rộng; dùng isolated VM/daemon của PR hoặc build service có trust boundary đúng, giữ protected host socket inaccessible.
32. Có thể xóa data/cache/forensic evidence của jobs khác, không chứng minh host đã sạch; cần isolate, evidence và re-provision theo runbook.
33. Không. Revoke/rotate token, điều tra image layers/cache/provenance/logs/registry usage, rebuild artifact sạch và sửa secret injection.
34. Arbitrary code có thể để lại process, images, mounts, system/user persistence hoặc credential cache ngoài workspace; VM mới có baseline rõ hơn.
35. Production Docker socket/API, deploy/registry push/signing credentials và quyền tới production/internal networks.
36. Runner VM identity/lifecycle, Docker context/server/backend, socket/access permissions, builder driver/endpoint, secrets/network scopes, cache rights, workflow trigger/permissions, teardown evidence.

## 27. Bài tập tình huống tổng hợp

### Tình huống A — “Read-only Docker socket”

Một maintainer thêm `:ro` cho Docker socket volume rồi tuyên bố public PR giờ chỉ được xem containers trên production host.

**Phân tích:** Sai. Nếu PR process có thể kết nối socket, nó vẫn gửi Docker API requests; mount mode không định nghĩa API authorization. Cần **loại access path** tới production daemon, không “chứng minh” bằng cách thử gửi destructive requests.

### Tình huống B — “Rootless thì chia cho tất cả”

Team cấu hình rootless daemon dùng chung một user host cho PR và release. PR không có host root nhưng có thể đọc image cache và CI credential files trong workspace user.

**Phân tích:** Rootless giảm quyền daemon với host root, nhưng **không phân tách tenants dùng chung user/daemon**. Phải tách user/socket/workspace hoặc mạnh hơn, VM/builder riêng cho PR; release secrets không có trên PR host.

### Tình huống C — “DinD đã bên trong container”

GitLab self-hosted runner bật privileged Docker-in-Docker trên máy cũng chạy database nội bộ, nhận PR từ contributors bên ngoài.

**Phân tích:** Mô hình này vẫn nguy hiểm vì privileged nested environment có thể ảnh hưởng shared host/kernel. Chuyển PR jobs sang isolated ephemeral VM, bỏ production connectivity/secrets; chỉ dùng DinD theo policy đã đánh giá.

### Tình huống D — “Không cần socket, nhưng có remote Docker cert”

CI workflow không mount `docker.sock` nhưng được cấp mTLS client certificate để kết nối rootful Docker daemon quản lý production services.

**Phân tích:** Vẫn có privileged API access qua **remote endpoint**. TLS bảo vệ đường truyền và identity, không làm API read-only. Hãy thu hồi quyền đó khỏi PR job, dùng builder isolation và xoay vòng credential nếu có nguy cơ lộ.

### Tình huống E — “PR cache giúp release nhanh”

Untrusted PR được push cache vào `registry/team/app:release-cache`, còn job release từ `main` dùng chính ref này làm `--cache-from` và push image sau khi tests tối thiểu pass.

**Phân tích:** Cache đang vượt trust boundary. Hạn chế cache write của PR, tách namespace, xem lại materials/build outputs và rebuild trusted artifact khi có dấu hiệu poisoning.

### Tình huống F — “GitHub Actions của base repo có secrets”

Workflow `pull_request_target` checkout commit của fork rồi thực thi `npm ci`/`docker buildx build` bằng token có quyền publish. Không có Docker socket production.

**Phân tích:** Dù không có privileged host socket, **secrets và release quyền vẫn bị cấp cho mã untrusted**. Chuyển build/test sang `pull_request` isolated no secrets; privileged workflow chỉ xử lý metadata đã validate hoặc release sau merge.

### Tình huống G — “Tag được ký nên hợp lệ”

PR runner có registry push token và signing key, tạo image với payload độc hại rồi ký và đẩy tag release.

**Phân tích:** Signature không bù cho sai ranh giới cấp quyền ký. Chỉ cấp signing identity trên trusted release builder từ approved commit, verify provenance/source/builder and digest ở deploy.

## Tài liệu tham khảo chính thức và chuyên sâu

Những nguồn sau dùng để đối chiếu định nghĩa, giới hạn và khuyến nghị bảo mật. **Tài liệu Docker, GitHub, GitLab và các runner providers thay đổi theo phiên bản**, nên cần xác nhận môi trường thực khi biến ví dụ thành chính sách production.

- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): đặc quyền daemon/API, namespace và các lớp container isolation.
- [Docker Docs — Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): SSH, mTLS, client certificate và bảo vệ daemon endpoint.
- [Docker Docs — Configure remote access for Docker daemon](https://docs.docker.com/engine/daemon/remote-access/): quyền API cao, nguy cơ khi expose TCP, TLS/SSH.
- [Docker Docs — Linux post-installation steps](https://docs.docker.com/engine/install/linux-postinstall/): quyền group `docker` tương đương root trên host.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): chạy daemon và containers dưới host user không có quyền root.
- [Docker Docs — Rootless troubleshooting/limitations](https://docs.docker.com/engine/security/rootless/troubleshoot/): feature support, cgroup, network và kernel restrictions.
- [Docker Docs — Isolate containers with userns-remap](https://docs.docker.com/engine/security/userns-remap/): remap UID, daemon vẫn rootful và giới hạn.
- [Docker Docs — Access authorization plugin](https://docs.docker.com/engine/extend/plugins_authorization/): API authorization và những đường kiểm tra không bao phủ đầy đủ.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): chọn đúng daemon và phân biệt endpoints.
- [Docker Docs — Docker Buildx builders](https://docs.docker.com/build/builders/): kiến trúc builder và các drivers.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): BuildKit secret và SSH mounts.
- [Docker Docs — Build variables](https://docs.docker.com/build/building/variables/): `ARG`, `ENV` và nguyên nhân không dùng làm secrets.
- [Docker Docs — Build cache backends](https://docs.docker.com/build/cache/backends/): cache exporters, intermediate layers và dữ liệu nhạy cảm.
- [Docker Docs — Cache management with GitHub Actions](https://docs.docker.com/build/ci/github-actions/cache/): `type=gha`, cache scopes và quyền write theo event.
- [Docker Docs — Docker Build GitHub Actions](https://docs.docker.com/build/ci/github-actions/): Buildx, workflows và publish pipeline.
- [Docker Docs — Build attestations](https://docs.docker.com/build/metadata/attestations/): SBOM/provenance theo image digest và exporter.
- [GitHub Docs — Secure use reference for Actions](https://docs.github.com/en/actions/reference/security/secure-use): untrusted PR, self-hosted runner, `workflow_run` và action pinning.
- [GitHub Docs — Securely using pull_request_target](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target): base-repo privileged context và rủi ro chạy mã fork.
- [GitHub Docs — Disabling or limiting GitHub Actions for your organization](https://docs.github.com/en/organizations/managing-organization-settings/disabling-or-limiting-github-actions-for-your-organization): kiểm soát việc sử dụng self-hosted runners.
- [GitLab Docs — Using Docker-in-Docker with GitLab CI](https://docs.gitlab.com/ci/docker/using_docker_in_docker/): DinD runners, TLS và privileged service trade-offs.
- [GitLab Runner Docs — Security](https://docs.gitlab.com/runner/security/): nguy cơ Docker socket/privileged runners và CI isolation.
- [OpenSSF — SLSA Specification](https://slsa.dev/spec/): evidence về build platform, provenance và trust model.

**Kết luận:** **Bảo vệ Docker daemon trước CI không tin cậy là bài toán phân tách đặc quyền, không phải chỉ sửa quyền một file socket.** Với daemon rootful, người điều khiển Docker API thường có khả năng tương đương root trên host; socket `:ro`, process non-root, TLS hay một builder container riêng **không tự giảm quyền API đã được cấp**. Docker Rootless và `userns-remap` giúp giảm một số rủi ro nhưng không thay thế sự cô lập giữa PR và release/production. Hãy chạy mã PR trong **ephemeral VM/runner với daemon hoặc builder riêng**, không có secrets/quyền production, giới hạn network và tách cache. Chỉ phát hành image từ **approved commit trên trusted builder**, với credential ngắn hạn và digest/provenance được verify. Khi có sự cố, cần điều tra **daemon, host, runner, secrets, volumes, cache và artifacts**, không chỉ xóa container của CI job.








