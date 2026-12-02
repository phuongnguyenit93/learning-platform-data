# Phân biệt gắn socket máy chủ với chạy Docker-in-Docker

## 1. Vì sao pipeline CI/CD chạy trong container lại cần truy cập Docker?

Một pipeline build ứng dụng có thể chạy trong **CI job container** để có môi trường ổn định. Bên trong job, người phát triển gọi:

```bash
docker build -t example/app:ci .
docker image inspect example/app:ci
docker run --rm example/app:ci --version
```

Nhưng container job có sẵn lệnh `docker` **chưa chắc có Docker daemon**. Docker CLI là **client** gửi yêu cầu tới Docker Engine API; daemon mới là thành phần thực sự quản lý images, containers, networks, volumes và build workers.

Hai cách phổ biến để CI job giao tiếp với daemon:

1. **Gắn Unix socket của host** (Docker socket binding, thường gọi *Docker-outside-of-Docker*, viết tắt DooD): container CI dùng Docker daemon **đang chạy trên máy host**.
2. **Chạy Docker-in-Docker (DinD)**: một Docker daemon **riêng** chạy bên trong một container, CI client kết nối tới daemon đó qua socket hoặc TCP được bảo vệ.

Hai cách có thể làm cho lệnh `docker build` trông gần như giống nhau, nhưng **quyền hệ thống, nơi lưu artifact/cache, đường dẫn mounts, networking, bảo mật và vòng đời dữ liệu hoàn toàn khác**.

Tình huống minh họa: một GitLab Runner dùng Docker executor có job `build-image`. Với host socket, lệnh `docker ps` trong job có thể nhìn thấy containers thuộc **toàn bộ Docker Engine của runner host** nếu được cấp quyền. Với DinD sidecar đúng cách, lệnh tương tự thấy containers do **DinD daemon** quản lý, không mặc định liệt kê containers của daemon host. Tuy nhiên, DinD rootful sử dụng `--privileged` cũng đem đến **rủi ro rất lớn đối với kernel/host**, không được coi là sandbox chống mã độc.

Bài thuộc chương **Tích hợp CI/CD** của module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**, gắn với kiến thức Docker Engine, image/container, volume/network, Dockerfile, BuildKit, Compose, tối ưu bản dựng và bảo mật chuỗi cung ứng trong phát hành ứng dụng.

Sau bài học, bạn có thể:

- Giải thích mô hình **Docker CLI → Engine API → daemon → images/containers** và vì sao cài Docker CLI không đủ.
- Nhận biết job đang điều khiển **host daemon** hay **DinD daemon**, kể cả khi cả hai đều báo `DockerRootDir=/var/lib/docker`.
- So sánh socket binding với DinD về **isolation, privileges, security boundary, cache, performance, state, networking và cleanup**.
- Hiểu tại sao bind socket với `:ro` **không biến Docker API thành read-only**.
- Hiểu ý nghĩa `DOCKER_HOST`, `DOCKER_TLS_CERTDIR`, `DOCKER_TLS_VERIFY`, `DOCKER_CERT_PATH` và các cổng TCP 2375/2376.
- Chọn runner model phù hợp cho code tin cậy, pull request không tin cậy, build đa nền tảng hoặc môi trường bị hạn chế chạy privileged containers.
- Thiết kế GitLab CI minh họa cho hai cơ chế, với cảnh báo rõ về runner configuration, secrets, registry auth và việc không trộn chúng.
- Chạy hai lab **chỉ trong host lab tách biệt**: quan sát host socket và dựng một DinD daemon có TLS trên network riêng.
- Xử lý các lỗi thường gặp như `Cannot connect to Docker daemon`, `permission denied`, TLS handshake, DinD không lên, sai mount path hoặc cache không tái sử dụng.
- Đánh giá các lựa chọn khác như **remote builder, BuildKit rootless, managed builders** mà không mặc định chúng an toàn tuyệt đối.

## 2. Mô hình nền: Docker CLI không đồng nghĩa Docker daemon

### 2.1 Docker Engine hoạt động theo client–server

```mermaid
flowchart LR
    JOB["CI job / terminal chạy docker CLI"] --> API["Docker Engine API"]
    API --> DAEMON["dockerd / Engine backend"]
    DAEMON --> BUILD["BuildKit / image build"]
    DAEMON --> IMAGES["Image store / containers"]
    DAEMON --> VOLUMES["Networks / volumes / logs"]
```

Một số cách CLI chọn endpoint daemon:

- Unix socket local: `unix:///var/run/docker.sock`, thường là mặc định trên Linux Docker Engine rootful.
- TCP có TLS: `tcp://builder.example.invalid:2376` nếu endpoint được cấu hình bảo vệ tương ứng.
- SSH-based context: `ssh://user@builder-host` theo cơ chế Docker CLI.
- Docker context được chọn bằng `docker context use` hoặc `--context`.
- Một số môi trường rootless dùng Unix socket dưới thư mục runtime của user, ví dụ `/run/user/<uid>/docker.sock`, không nhất thiết là `/var/run/docker.sock`.

**Đường dẫn socket và địa chỉ TCP là địa chỉ daemon**, không phải nơi code Dockerfile đang chạy. Các cú pháp trên là ví dụ; không mở Docker API lên Internet chỉ vì CI cần build image.

### 2.2 Câu hỏi cốt lõi: CLI điều khiển daemon nào?

Trên đúng máy/container có Docker CLI:

```bash
docker context show
docker version
docker info --format '{{.Name}} | {{.DockerRootDir}} | {{.Driver}}'
```

`docker version` có thể in thông tin Client ngay cả khi không kết nối được Server. Vì vậy:

- **Client có version** không chứng minh daemon có tồn tại/được kết nối.
- `docker info` yêu cầu truy cập Server API; output giúp xác định tên daemon, data-root và storage driver.
- `docker context show` chưa mô tả toàn bộ tình huống nếu môi trường đặt các biến như `DOCKER_HOST` hoặc `DOCKER_CONTEXT`; phải xem precedence theo CLI đang dùng.
- Một CI job có thể đặt `DOCKER_HOST` sai khiến CLI trỏ tới một daemon khác với dự kiến.

Trước thao tác build, prune, deploy hoặc xóa resources, luôn xác định **host/daemon ID và trust boundary**. Sai daemon có thể đồng nghĩa build nhầm cache hoặc xóa container/volume của hệ thống khác.

### 2.3 Hai lệnh cùng cú pháp, kết quả lưu ở hai nơi

Ví dụ khi CI gọi:

```bash
docker build -t registry.example.invalid/team/app:ci .
```

Với **host socket binding**, image/caches thuộc daemon của CI host. Với **DinD**, image/caches thuộc daemon bên trong DinD. Cùng một tag `app:ci` ở hai daemons **không có nghĩa hai stores đã chia sẻ image**.

Việc một job tạo image mới không mặc định làm image đó xuất hiện trên daemon production; để triển khai qua nhiều machines thường phải **push image tới registry và deploy theo digest**.

### 2.4 “Docker chạy trong container” có nhiều nghĩa

Cần phân biệt ba mô hình:

| Cách gọi | Điều thực sự diễn ra |
| --- | --- |
| Container có binary `docker` | Chỉ có CLI; **chưa có daemon** |
| Container có mount `docker.sock` của host | CLI nói chuyện với **host daemon** (DooD) |
| Container chạy `dockerd` riêng | **DinD daemon** có image store riêng |
| Client kết nối remote Docker Engine qua SSH/TLS | Daemon ở máy khác, không phải DinD bắt buộc |
| BuildKit daemonless/rootless hoặc managed builder | Có thể build image mà không cấp full host Docker API cho job |

Không gọi mọi trường hợp “chạy docker command trong container” là DinD. Tên gọi chính xác giúp xác định ai chịu trách nhiệm quản trị daemon, cache và quyền.

## 3. Mô hình A: gắn Docker socket của host vào CI container

### 3.1 Kiến trúc host-socket binding

```mermaid
flowchart TD
    subgraph HOST["Máy CI Runner / Docker host"]
        D["Host dockerd / Docker Engine API"]
        SOCKET["/var/run/docker.sock"]
        JOB["CI job container\ncó docker CLI"]
        APP["Container app do job tạo"]
        OTHER["Containers của các job/owner khác"]
        STORE["Host images / volumes / networks / build cache"]
        JOB -->|"Unix socket mount"| SOCKET
        SOCKET --> D
        D --> APP
        D --> OTHER
        D --> STORE
    end
```

CI job là **một container được host daemon tạo**, còn các containers do lệnh `docker run` từ job tạo là **containers cùng cấp do host daemon quản lý** (thường gọi *sibling containers*), không phải những Docker daemon con thật sự chạy bên trong job.

Điều này giải thích tại sao:

- Job có thể nhìn thấy images/containers **không thuộc riêng job** nếu không được cơ chế khác hạn chế.
- Một lệnh xóa/truncate/stop có thể ảnh hưởng các workload khác trên host.
- Container mới tạo có thể dùng host networking/ports, named volumes và shared image store của chính daemon host.
- Job kết thúc **không tự dọn tất cả containers/networks/volumes mà nó đã tạo**.
- Image cache có thể dùng lại giữa nhiều jobs trên cùng Engine, nhưng cũng gây va chạm và tích lũy.

### 3.2 Ví dụ gắn socket ở môi trường lab

Trên một **Docker Engine Linux rootful dùng riêng cho lab**, với một image Docker CLI được tin cậy:

```bash
docker run --rm \
  --mount type=bind,source=/var/run/docker.sock,target=/var/run/docker.sock \
  docker:cli \
  docker info --format '{{.Name}} | {{.DockerRootDir}}'
```

Ở đây container có Docker CLI, nhưng **không khởi động `dockerd` riêng**. Nó kết nối Unix socket tới daemon host. Kết quả `.Name` thường trùng daemon name mà `docker info` trên host lab trả về.

**Không chạy lệnh này trên Docker production hoặc shared runner** chỉ để thử: gắn Docker socket cho một container đồng nghĩa trao quyền API rất mạnh cho image/entrypoint của container. `docker:cli` là image minh họa, trong hệ thống thực tế phải chọn bản image/digest đã được phê duyệt và xem xét supply-chain risk.

### 3.3 Chỉ gắn socket, chưa có Docker CLI

Một container `alpine:3.x` có thể đọc file socket được mount nhưng **chưa chắc có lệnh `docker`**:

```text
/var/run/docker.sock có mặt ≠ docker CLI được cài
docker CLI được cài ≠ Docker daemon có thể truy cập
Docker daemon truy cập được ≠ quyền hạn đã an toàn
```

Không cài trọn một Docker daemon bên trong job khi mục tiêu chỉ là dùng CLI kết nối một daemon khác; điều đó làm cấu hình và cache khó hiểu hơn. Nhưng việc cài chỉ CLI cũng **không giảm quyền** nếu CLI được cấp raw host socket.

### 3.4 `:ro` trên Docker socket có an toàn không?

Ví dụ người vận hành có thể viết:

```bash
# KHÔNG phải sandbox chỉ đọc Docker API.
docker run --rm \
  -v /var/run/docker.sock:/var/run/docker.sock:ro \
  docker:cli docker info
```

Cờ bind mount `:ro` hạn chế thao tác filesystem thông thường lên inode/mount được gắn, **không biến giao thức Docker Engine API thành giao thức read-only**. Process có thể gửi các **HTTP API requests mang tính ghi** qua Unix socket nếu quyền kết nối cho phép.

Vì vậy, `:ro` **không phải biện pháp bảo vệ** trước một job có thể yêu cầu daemon tạo privileged container, mount host filesystem, sửa/xóa container hoặc đọc dữ liệu bằng Engine API.

### 3.5 Quyền file socket cũng không tương đương RBAC API

Trên nhiều host Linux, `/var/run/docker.sock` có owner/group liên quan root và `docker` group. Một job chạy non-root có thể báo `permission denied` nếu UID/GID không có quyền kết nối socket.

Thêm user vào docker group hoặc chạy job container bằng root **có thể làm lệnh hoạt động**, nhưng đồng thời có thể trao khả năng điều khiển daemon với đặc quyền gần tương đương root trên host trong cấu hình Engine rootful.

**Đừng xem `usermod -aG docker ...` là một thay đổi permission vô hại trong runner đa tenant.** Nếu cần phân quyền, phải chọn kiến trúc builder/runner phù hợp, không chỉ thay quyền chmod socket thành `666`.

### 3.6 Bind-mount đường dẫn của client có thể trỏ sai trên daemon

Một CI job có mount source workspace từ host vào container tại `/workspace`. Job chạy:

```bash
# Ví dụ cơ chế; /workspace không phải tự có trên host daemon.
docker run --rm \
  --mount type=bind,source=/workspace,target=/app,readonly \
  alpine:3.21 ls /app
```

**Docker daemon host** xử lý `source=/workspace`, chứ không phải filesystem ảo của **job container**. Nếu host không có `/workspace`, lệnh có thể lỗi vì bind source không tồn tại, dù job container có thư mục này.

Khi dùng `-v /workspace:/app`, một số trường hợp daemon tự tạo host directory trống, làm lỗi khó phát hiện hơn. Đừng sửa bằng cách tạo thư mục ngẫu nhiên trên production host. Cách đúng là hiểu **host path thật**, volume mapping đã cấp cho runner và cách builder chuyển build context.

Một câu đáng nhớ: **`docker build` có cơ chế gửi build context tới builder; `docker run -v` tham chiếu path ở phía Docker daemon. Đây là hai đường xử lý không thể đánh đồng.**

## 4. Mô hình B: Docker-in-Docker với daemon tách biệt

### 4.1 DinD là gì?

**Docker-in-Docker (DinD)** chạy một `dockerd` mới trong một container do host Docker/container runtime tạo ra. Job CI có thể:

- Chạy client và daemon trong **cùng container DinD**; hoặc
- Chạy **CI job container chỉ có Docker CLI**, kết nối tới một **DinD service/sidecar container** trên network được cấp.

Trong CI, biến thể **client container + DinD service** thường dễ phân tách trách nhiệm và thấy rõ hơn.

```mermaid
flowchart TD
    subgraph HOST["CI Runner host / outer Engine"]
        OUTER["Host Docker Engine"]
        JOB["CI job container\ndocker CLI"]
        DIND["DinD service container\ndockerd riêng"]
        OUTER --> JOB
        OUTER --> DIND
        JOB -->|"TCP 2376 + TLS trên network riêng"| DIND
        DIND --> INNERSTORE["DinD image store/cache/volumes"]
        DIND --> INNER["Containers do DinD daemon tạo"]
    end
```

Đây là **mô hình phân tách namespaces quản lý Docker**, không phải chứng minh sự cô lập kernel tuyệt đối. Container DinD rootful cần quyền đặc biệt để chạy nested daemon và tạo containers/networks, làm tăng rủi ro với host.

### 4.2 Khác biệt quan sát rõ nhất: daemon và image store

Khi job trỏ tới DinD:

```bash
docker info
docker image ls
docker ps -a
docker volume ls
```

Các lệnh phản ánh **DinD daemon** thay vì host daemon. Một image trên host không tự xuất hiện trong DinD. Một volume tạo bởi DinD không tự trở thành volume của host daemon với cùng tên.

Điều này giảm tình trạng **lẫn resource names** giữa các jobs khi mỗi job thực sự có daemon DinD riêng. Nhưng nó không bảo đảm Docker-in-Docker an toàn trước code độc hại, vì boundary còn phụ thuộc outer container privileges và kernel.

### 4.3 DinD rootful thường yêu cầu `--privileged`

Ví dụ **mô hình thực hành chỉ trên host lab cách ly**:

```bash
docker run -d \
  --name dind-daemon-lab-006 \
  --privileged \
  docker:dind
```

Lệnh trên chưa cấu hình client network/certificates, **không phải lab hoàn chỉnh**. Nó dùng để chỉ ra quyền: `--privileged` mở rộng mạnh các capabilities, devices và giới hạn mặc định của container, làm suy yếu đáng kể hàng rào bảo vệ.

**Không đưa rootful privileged DinD vào multi-tenant runner nhận pull request không đáng tin và tuyên bố “đã tách daemon nên an toàn”.** Một job có code độc hại, có quyền với DinD hoặc khai thác privileged container, vẫn có thể gây rủi ro cho host/kernel.

### 4.4 Vì sao DinD còn cần overlay/cgroups/network đúng?

Inner daemon phải dùng các khả năng kernel/storage được host hỗ trợ:

- Namespaces/cgroups cho containers.
- Storage driver và filesystem tương thích, thường liên quan `overlay2`.
- Network bridge/NAT/iptables hoặc cơ chế được cấu hình khác.
- Disk/inode và mount permissions của nơi đặt inner data-root.
- Quyền tạo nested containers và network interfaces.

Một DinD service có thể báo `failed to mount overlay` hoặc lỗi iptables khi runner không cho phép các thao tác cần thiết. Không nên cứ thêm `--privileged` vào toàn bộ runner để né lỗi mà chưa đánh giá threat model và cấu hình bảo mật.

### 4.5 DinD rootless là lựa chọn có điều kiện

Docker có các biến thể **rootless DinD** và cơ chế rootless daemon tùy phiên bản, host kernel/user namespaces và driver. Chúng có thể giảm rủi ro từ daemon chạy dưới UID không phải root trên host, nhưng:

- Rootless DinD **không tự bảo đảm** không cần privileged container trong mọi thiết lập CI; một số Docker-in-Docker rootless patterns vẫn dùng privileged service vì seccomp/AppArmor/mount constraints.
- Có giới hạn liên quan network, storage, cgroups, performance hoặc host platform.
- Code độc hại được cấp quyền với daemon rootless vẫn có thể kiểm soát tài nguyên mà daemon đó truy cập.
- Rootless không thay chính sách runner isolation, TLS/secret management và artifact scanning.

**So sánh phải dựa trên cách runner thật sự chạy**, không chỉ dựa vào chữ “rootless” trong tag image.

### 4.6 Vòng đời image và state của DinD

DinD thường có data-root riêng, phổ biến là `/var/lib/docker` **bên trong namespace filesystem của DinD container**. Tùy Docker image/config, path này có thể nằm trên container writable layer, anonymous volume hoặc named volume/bind mount được gắn rõ ràng.

Nếu DinD sidecar được tạo mới cho mỗi pipeline:

- Image store và build cache có thể **mất theo job**, làm build tiếp theo chậm.
- Một số volumes tự động có thể **còn lại ngoài ý muốn** tùy runner cleanup policy.
- Nếu mount persistent DinD data-root dùng chung nhiều jobs, lại phát sinh rủi ro concurrency, dữ liệu/secret rò rỉ hoặc metadata conflict.
- Để tái sử dụng cache có kiểm soát, có thể dùng **remote BuildKit cache/registry cache**, không cần chia sẻ raw `/var/lib/docker` giữa các daemon độc lập.

**Không mount cùng một Docker data-root writable cho nhiều DinD daemons chạy đồng thời.** Đó không phải cache sharing được hỗ trợ.

## 5. Bảng so sánh host socket và Docker-in-Docker

| Tiêu chí | Host socket (DooD) | DinD daemon riêng |
| --- | --- | --- |
| Docker daemon job sử dụng | **Daemon host** | **Daemon bên trong container/sidecar DinD** |
| Job có cần docker CLI? | Có | Có, nếu client là job khác DinD |
| Job cần chạy dockerd riêng? | Không | Có, do DinD service đảm nhiệm |
| API endpoint thường gặp | `unix:///var/run/docker.sock` | `tcp://docker:2376` có TLS hoặc Unix socket riêng |
| Image store | Chia sẻ với host daemon | Riêng của DinD |
| Container được tạo | Containers do host Engine quản lý | Containers do inner daemon quản lý |
| Tính “nested” | Không có daemon lồng nhau | Có daemon lồng nhau |
| Build cache giữa jobs | Có thể dùng chung trên host | Thường ephemeral khi DinD bị tạo lại |
| Nguy cơ ảnh hưởng host | **Rất lớn** nếu có raw rootful host socket | **Vẫn lớn** với privileged DinD/rootful; khác cơ chế |
| Privileged container có bắt buộc? | Không để dùng socket, nhưng API vẫn mạnh | Thường có với rootful DinD |
| Quyền file/socket | Unix socket permission/GID | TLS certificates hoặc socket nội bộ |
| Khi client trỏ sai daemon | Có thể đụng host khác | Có thể kết nối nhầm DinD/host khác |
| Bind mount source | Path trên **host daemon** | Path trong filesystem/mounts của **DinD daemon** |
| Named volumes | Do host daemon sở hữu | Do DinD daemon sở hữu |
| Docker Compose `up` | Tạo host sibling containers | Tạo containers dưới DinD daemon |
| Port publishing | Có thể chiếm host ports | Inner ports trong nested network; cần topology/NAT riêng |
| Network/iptables | Chủ yếu host Docker network | Nested Docker networks/NAT, có thể thêm overhead |
| Daemon lifecycle | Gắn với runner host | Có thể tạo/hủy theo job |
| Cleanup | Job có thể để lại host resources | Cleanup DinD/service/storage theo runner lifecycle |
| Debug cache/image | Xem daemon host | Xem đúng inner daemon |
| Phù hợp máy dùng chung? | **Không** nếu chạy code không tin cậy | Cũng **không** với privileged DinD thiếu isolation |
| Giải pháp chuẩn cho untrusted PR? | Không cấp raw socket | Không cấp privileged DinD không cô lập; cân nhắc sandbox/managed builder |
| Registry push | Cần registry auth | Cũng cần registry auth |
| Multi-platform build | Tùy Buildx/builder support | Tùy Buildx/builder support |
| Bảo mật chuỗi cung ứng | Cần review Dockerfile/secrets/cache | Cũng cần review, thêm daemon/container privilege |

**Kết luận bảng:** Host socket **đơn giản hơn về kết nối và tận dụng cache**, nhưng cấp quyền lên Engine host. DinD **tách namespace quản lý images/containers**, nhưng thường tiêu tốn thêm tài nguyên và đòi quyền rộng cho daemon nested. **Không có cơ chế nào an toàn chỉ nhờ cái tên của nó.**

## 6. Ranh giới bảo mật của host socket: vì sao gần tương đương quyền root?

### 6.1 Docker Engine API là API điều khiển hạ tầng

Với rootful host Engine và quyền API đầy đủ, một client có thể yêu cầu:

- Tạo containers với host bind mounts.
- Cấp capabilities hoặc privileged mode cho container.
- Sử dụng host network/PID namespaces khi policy cho phép.
- Đọc/write files qua mounts, bao gồm thông tin nhạy cảm host.
- Tạo/xóa volumes, networks, images và containers.
- Xem environment/config của containers khác.
- Dừng workloads hoặc thay đổi cách host sử dụng tài nguyên.

Một job bị compromise có raw host socket có thể trở thành đường **lateral movement** tới workloads khác hoặc host files. Vì thế nhiều tài liệu vận hành coi quyền thành viên `docker` group trên Linux rootful gần tương đương quyền quản trị host.

**Không cần minh họa exploit.** Chỉ cần hiểu tập hành động Engine API cho phép là đủ đánh giá threat model.

### 6.2 Vì sao `docker.sock:ro` không phải phương án giảm quyền?

Bind mount read-only tác động lên mountpoint trong filesystem, không lọc Docker API methods. Một client đã connect tới socket có thể gửi request tạo/xóa containers theo permission của socket.

Nếu thực sự cần **chỉ đọc metadata**, một giải pháp có thể là API proxy/authorization plugin hoặc một service nội bộ trả về **chính xác trường được phép**. Tuy vậy, API proxy phải được kiểm thử, giới hạn endpoints/verbs và không lộ đường tạo container/mount/exec hoặc thông tin nhạy cảm; **không tự gọi một TCP proxy là read-only chỉ vì path URL có chữ “metrics”.**

### 6.3 Untrusted pull request và fork CI

Một pull request có thể thay Dockerfile, shell scripts, package install hooks hoặc CI configuration để thực thi code tùy ý trong job. Nếu job ấy nhận raw host socket, nó có thể điều khiển host daemon chứ không chỉ build source của PR.

Quy tắc thiết kế:

- **Không đưa raw Docker host socket vào pipeline chạy code từ nguồn không tin cậy** trên shared runner.
- Không cấp production registry tokens, cloud credentials hay signing keys cho untrusted jobs.
- Dùng runner ephemeral có isolation phù hợp, chỉ chạy các tests/fixture không secret cho PR.
- Chỉ cấp quyền publish/deploy sau approval, branch protection và bước xác minh policy.
- Dùng registry OIDC/short-lived credentials hoặc secret manager phù hợp thay vì hardcode token.
- Phân tách runners cho trusted release và untrusted validation.

Một image Docker CLI đã được ký vẫn không cứu được pipeline nếu chính Dockerfile hoặc `RUN` của PR có thể yêu cầu Engine làm điều không được phép.

### 6.4 Các biện pháp giảm thiểu host-socket nếu bắt buộc phải dùng

- Chỉ dùng trên **runner riêng, tin cậy, có lifecycle ngắn**, không chia cho unrelated tenants.
- Kiểm soát người có quyền thay workflow/Dockerfile, job permissions và approval gates.
- Hạn chế network egress, cloud IAM, secrets và artifact access của runner.
- Không mount thêm host filesystem không cần thiết.
- Theo dõi Docker API activities, images/containers được tạo và runner cleanup.
- Đặt budgets về disk, builds, resource quotas và timeout cho jobs.
- Xóa/reimage runner host có kiểm soát sau những jobs rủi ro cao.
- Bảo vệ Docker Engine endpoint và không để job có khả năng truy cập production Docker daemon.
- Ưu tiên remote builder được quản trị hoặc builder không cấp full host API khi có thể.

Đây là **giảm thiểu**, không làm một raw rootful Docker socket trở thành capability hẹp.

## 7. Ranh giới bảo mật của DinD: tách daemon không phải sandbox tuyệt đối

### 7.1 Tại sao `--privileged` là rủi ro lớn?

Rootful DinD thường cần quyền bổ sung để chạy inner daemon và containers. Nếu chạy DinD container `--privileged` trên host, host Docker giảm/loại bỏ nhiều ràng buộc container mặc định và cấp quyền rộng với devices/capabilities.

Mô hình sau **không phải sandbox tin cậy cho attacker-controlled code**:

```text
untrusted PR code
   -> Docker CLI trong job
      -> DinD daemon privileged
         -> nested containers, host kernel chung
```

Mặc dù job không trực tiếp mount host `/var/run/docker.sock`, privileged DinD vẫn chia sẻ kernel với host. **Khả năng thoát khỏi ranh giới/ảnh hưởng host phải được đánh giá nghiêm trọng**, thay vì kết luận “image store riêng nên an toàn”.

### 7.2 Trách nhiệm cô lập runner

Nếu tổ chức cần build untrusted code:

- Ưu tiên builder/runner trong **VM/microVM/isolation boundary có thể hủy sau job** khi phù hợp.
- Nếu chạy DinD, hạn chế network, access secrets, registry scope và host interfaces.
- Tách riêng runner pools, registry credentials, cache namespaces và artifacts theo trust.
- Cân nhắc rootless BuildKit/Buildah/managed build service có policy phù hợp nhưng vẫn đánh giá remote code execution trong build steps.
- Không tái sử dụng builder chứa secrets/cache nhạy cảm cho code không tin cậy.
- Kiểm tra host kernel, user namespace support, cgroup limits, LSM và hardening theo hệ điều hành.

Không có một cờ Docker nào thay thế được **mô hình tenant isolation**.

### 7.3 Docker daemon qua TCP: vì sao 2375 không được dùng vô tư?

Hai địa chỉ thường gặp trong ví dụ DinD:

- `tcp://docker:2375`: Docker Engine API **không mã hóa TLS** trong nhiều cấu hình DinD dùng chế độ không TLS.
- `tcp://docker:2376`: thường dùng Docker Engine API với TLS nếu daemon đã được cấu hình và client có certificates tương ứng.

**2375/2376 là convention chứ không tự cấp bảo mật.** Nếu chạy Docker daemon không authentication trên TCP reachable bởi container/host khác, bên đó có thể chiếm quyền điều khiển daemon.

Không bao giờ publish `2375` ra Internet hoặc một mạng untrusted. Với DinD service, ưu tiên TLS client authentication và một network/namespace chỉ có job được phép truy cập, hoặc Unix socket nội bộ với file permissions chính xác.

### 7.4 Các biến môi trường TLS quan trọng

Trong các Docker official DinD images/CI recipes hỗ trợ:

```bash
DOCKER_HOST=tcp://docker:2376
DOCKER_TLS_CERTDIR=/certs
DOCKER_TLS_VERIFY=1
DOCKER_CERT_PATH=/certs/client
```

Giải thích:

- `DOCKER_HOST` trỏ Docker CLI tới hostname service `docker` và cổng API 2376 trên network CI.
- `DOCKER_TLS_CERTDIR` thường được entrypoint của **DinD image** dùng để tạo/quản trị certificates cho daemon TLS; phải kiểm tra hành vi theo image/version. Đây không phải magic biến làm TLS cho mọi daemon tùy ý.
- `DOCKER_TLS_VERIFY=1` yêu cầu Docker CLI xác minh kết nối TLS theo cấu hình.
- `DOCKER_CERT_PATH` trỏ tới client cert/key/CA files do runner chia sẻ qua volume được quản trị.

Chỉ đặt bốn biến ở job mà daemon **không có certs đúng** sẽ không tạo ra kết nối thành công. Cần daemon lắng nghe đúng endpoint, hostname DNS đúng, certificates đã tạo, client được mount đúng và có quyền đọc.

### 7.5 Quản lý chứng chỉ là một phần của isolation

- Certificate private keys trong `/certs/client` là **secret**.
- Dùng volume chia sẻ giữa DinD service và job theo thiết kế runner, không đưa chúng vào image hoặc CI artifacts.
- Tránh chia sẻ certificate directory giữa unrelated jobs nếu không có isolation/versioning rõ.
- Thời gian tạo certs của DinD có thể tạo race condition: job thử `docker info` trước khi daemon sẵn sàng.
- Không tắt xác minh TLS để “fix” lỗi tạm thời khi endpoint đi qua network.
- Không lạm dụng certificate dùng dài hạn trên shared runner; cleanup theo lifecycle và secret policy.

### 7.6 Rootless DinD và TLS vẫn là hai chủ đề khác nhau

Rootless hạn chế đặc quyền của daemon/process ở một số khía cạnh, còn TLS bảo vệ **đường truyền và định danh client/server**. Một Daemon rootless vẫn có thể gặp API exposure nếu TCP port không bảo vệ; một daemon có TLS vẫn có thể cực kỳ nguy hiểm nếu chạy privileged và bị cấp quyền bởi mã độc.

**Luôn đánh giá cả ba:** container privilege → API authorization/network → dữ liệu/secret/cache được builder truy cập.

## 8. Build context, bind mounts, volumes và sự khác nhau về đường dẫn

### 8.1 Build context đi qua Docker client/builder

Khi job CI đứng ở `/work/repo` và chạy:

```bash
docker build -t example/app:test .
```

Docker client/BuildKit sẽ xử lý **build context** từ thư mục được chỉ định theo cơ chế builder, bao gồm `.dockerignore` và tối ưu truyền các file cần thiết. Những file được `COPY` sử dụng phải thuộc context hoặc các sources được hỗ trợ.

Do đó, job có thể build source mà không cần một bind mount `/work/repo` tương ứng tồn tại bên daemon host. **Nhưng không thể suy ra rằng mọi file/đường dẫn trong container job được daemon nhìn thấy khi chạy `docker run -v`.**

### 8.2 Bind mounts luôn được daemon giải thích

Ví dụ:

```bash
docker run --rm \
  --mount type=bind,source=/work/repo,target=/src,readonly \
  alpine:3.21 ls /src
```

- Với **host socket**: Docker daemon host kiểm tra `/work/repo` trên host filesystem.
- Với **DinD**: Docker daemon DinD kiểm tra `/work/repo` trong filesystem/mount namespace của DinD container.
- Nếu job client có `/work/repo` nhưng daemon không có, source path có thể không tồn tại.
- Nếu hai bên có cùng path name nhưng nội dung khác, việc mount có thể **đọc nhầm dữ liệu**.

Trong GitLab CI, job container và DinD service là **hai containers khác nhau**. Bind mounts cho nested containers không tự tham chiếu filesystem của job container. Nếu cần chia sẻ source, phải sử dụng **đúng cơ chế volume/artifact/copy** giữa job và daemon hoặc tạo image từ build context, không tự đoán path.

### 8.3 Docker Compose trong job với host socket

Một CI job chạy:

```bash
docker compose -p ci-demo up -d
```

khi trỏ host socket có thể tạo containers, networks, named volumes và publish ports **trên runner host**. Những tài nguyên này có thể còn tồn tại sau khi CI job container bị xóa. Nếu nhiều jobs chọn cùng Compose project name, chúng có thể **thay thế/xung đột** tài nguyên của nhau.

Cần:

- Tên project duy nhất theo job/runner (ví dụ từ CI job ID đã sanitize).
- Đảm bảo cleanup trong `after_script`/finalizer theo điều kiện.
- Không gọi `docker compose down -v` bừa bãi nếu volumes chứa dữ liệu cần giữ.
- Rõ lệnh đang dùng daemon nào, host port nào và external networks nào.
- Nếu job dùng DinD, Compose tạo resources trong daemon DinD và có vòng đời riêng; port mapping/network đến job container có thể cần cấu hình bổ sung.

### 8.4 Volumes của host không tương đương volumes của DinD

| Lệnh và đối tượng | Host socket | DinD |
| --- | --- | --- |
| `docker volume create cache` | Tạo volume `cache` ở host Engine | Tạo volume `cache` ở DinD Engine |
| `docker run -v cache:/cache` | Sử dụng host Engine volume | Sử dụng DinD Engine volume |
| `docker volume ls` | Thấy host Engine volumes | Thấy DinD volumes |
| `docker volume inspect cache` | Source/storage từ host daemon | Source/storage từ DinD daemon |
| Khi job kết thúc | Host volume có thể còn | DinD volume tùy lifecycle/data-root/runner cleanup |

Đừng coi việc volume có cùng tên `cache` là bằng chứng dữ liệu được chia sẻ. Nếu dùng BuildKit registry cache, đó lại là một **không gian cache có lifecycle/ACL riêng**.

### 8.5 Những lỗi do relative paths và người dùng non-root

- `$PWD` trong CI job là path của **client container**, không nhất thiết có trên daemon.
- `docker run -v "$PWD:/src"` với host socket có thể mount path host khác ý muốn.
- Unix socket permission có thể từ chối job non-root.
- DinD có thể dùng root inside daemon namespace, tạo files với UID/GID khác với CI job.
- Rootless mode dùng user namespaces/storage paths riêng, gây khác biệt ownership.
- SELinux/AppArmor/Windows file sharing/remote daemon có thể tạo thêm hạn chế.

Giải quyết bằng **mapping minh bạch** và workload design, không mở rộng quyền bằng `chmod -R 777` hoặc `--privileged` theo phản xạ.

## 9. Image cache, BuildKit builder và hiệu năng trong CI/CD

### 9.1 Host socket: cache dùng chung nhưng dễ chồng chéo

Ưu điểm:

- Image layers và build cache trên runner host có thể dùng lại giữa jobs.
- Không cần tạo inner daemon cho mỗi job.
- Ít lớp network/storage nested hơn đối với nhiều công việc.
- Tiện khi chạy local integration tests cần Docker Engine.

Nhưng:

- Cache nhiều dự án có thể làm đầy host disk.
- Một job `docker system prune -a` có thể ảnh hưởng jobs khác.
- Có nguy cơ cache poisoning hoặc dữ liệu nhạy cảm nằm trong exported layers nếu build không sạch.
- Build concurrency có thể gây tranh chấp CPU, RAM, IO, ports và filenames.
- Runner host trở thành điểm tập trung quyền/sự cố.

**Hiệu năng tốt hơn về cache không thể biện minh việc đưa raw host socket cho code không tin cậy.**

### 9.2 DinD: isolation của image namespace, chi phí cold builds

Một DinD daemon mới thường chưa có image layers/cache cũ. Job có thể phải:

- Pull lại base images.
- Download lại language dependencies.
- Rebuild layers tốn CPU/IO.
- Tạo nested network/iptables.
- Chờ daemon sẵn sàng và có TLS certs.

Ưu điểm là dễ tạo môi trường **fresh** hơn cho từng job, nhưng chỉ ở cấp DinD daemon state. Để giảm cold-build cost, cân nhắc **registry-backed BuildKit cache** được phân quyền và namespaced theo repo/branch/trust level.

### 9.3 Buildx còn có builder riêng

`docker buildx` hỗ trợ nhiều builder drivers như `docker`, `docker-container` và remote/Kubernetes drivers theo cài đặt. Một CLI có thể:

- Trỏ tới host daemon nhưng tạo BuildKit builder container trên host.
- Trỏ tới DinD daemon và tạo BuildKit builder container bên trong DinD.
- Trỏ tới remote BuildKit builder được quản lý riêng.

```bash
docker buildx version
docker buildx ls
docker buildx inspect
```

**Dùng `buildx` không tự thay đổi trust boundary của Docker socket.** Nếu một job được cấp raw host socket để tạo builder, job vẫn có toàn quyền tương ứng đối với host daemon, dù builder dùng driver `docker-container`.

### 9.4 `--load` và `--push` khác nhau

```bash
# Ví dụ minh họa syntax; cần Dockerfile/image hợp lệ và builder phù hợp.
docker buildx build --load -t example/app:local .
```

`--load` nạp output vào image store của **daemon liên kết với builder/CLI** theo khả năng driver và định dạng output. Nó không tự đẩy image tới registry hoặc làm image xuất hiện trên daemon khác.

```bash
# Ví dụ registry placeholder, không chạy với registry thật khi chưa có quyền.
docker buildx build --push \
  -t registry.example.invalid/team/app:ci \
  .
```

`--push` đẩy image lên registry khi credentials/quyền và builder hỗ trợ. Đây thường là đường phát hành giữa build runner và cluster production, nhưng phải ghi/verify **image digest**, signature/attestations và áp deploy riêng.

### 9.5 Remote cache phải được quản lý như artifact

Ví dụ với BuildKit registry cache:

```bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.invalid/team/app:buildcache \
  --cache-to type=registry,ref=registry.example.invalid/team/app:buildcache,mode=max \
  --tag registry.example.invalid/team/app:ci \
  --push \
  .
```

Mẫu mang tính khái niệm, yêu cầu registry auth, builder hỗ trợ exporter và chính sách cache phù hợp. `mode=max` có thể đưa nhiều intermediate build results vào cache. Nếu build step vô tình ghi tokens vào layers, **remote cache có thể phân phối bí mật**. Dùng BuildKit `RUN --mount=type=secret`, không dùng `ARG`/`ENV` mang credentials, và giới hạn quyền đọc/ghi cache.

Với untrusted PRs, không cho phép jobs sửa cùng một trusted release cache ref nếu điều đó có thể ảnh hưởng artifact được phát hành; dùng cache scopes riêng và policy xác minh.

### 9.6 Kết quả build cần tách khỏi state của daemon

Một pipeline đáng tin nên:

1. Xác định source commit và Dockerfile/lockfile.
2. Build bằng builder được phê duyệt.
3. Test image thực tế.
4. Scan SBOM/dependencies và kiểm soát secrets.
5. Push image tới registry và nhận **immutable digest**.
6. Gắn provenance/signature nếu chính sách yêu cầu.
7. Deploy **digest đã kiểm thử**, không phụ thuộc image cache local còn hay mất.
8. Cleanup resources CI theo ownership, không prune toàn host.

Làm được như vậy giúp pipeline có thể chuyển giữa host socket, DinD và remote builders mà **không mất khả năng truy xuất nguồn gốc artifact**.

## 10. Networking: CLI, daemon, nested containers và ports

### 10.1 Host socket chỉ cần Unix socket, không cần mở 2375

Trên Linux host rootful, CLI trong job có thể dùng Unix socket được mount; **không cần bật Docker daemon TCP API** trên host. Việc mở `tcp://0.0.0.0:2375` để job “dễ kết nối” có thể biến Docker API thành endpoint nguy hiểm nếu không có authentication/TLS.

Khi cần remote daemon, ưu tiên **SSH hoặc TLS với xác thực chặt chẽ**, network allowlist và quyền quản trị rõ. Tránh public Docker API endpoint.

### 10.2 DinD service hostname phải resolve được

Trong một CI executor kiểu container-service, client có thể đặt:

```bash
DOCKER_HOST=tcp://docker:2376
```

Hostname `docker` ở đây thường là **service alias** trong network của job. Nó không phải hostname chung của mọi Docker daemon. Nếu alias khác, hoặc job không cùng network, sẽ gặp:

```text
dial tcp: lookup docker: no such host
```

Lỗi này ở lớp **DNS/network giữa job và DinD service**, không phải vấn đề Dockerfile, image tag hay registry.

### 10.3 Cổng 2376 khác published application port

DinD có thể chạy daemon API trên `2376` nội bộ service network. Những containers do DinD tạo có thể publish ports **trong namespace/network do DinD quản lý**. Không mặc định các ports ấy xuất hiện trên runner host, laptop hoặc external load balancer.

Ví dụ integration test:

```bash
docker run -d --name test-web -p 18086:80 nginx:stable-alpine
```

Với host socket, mapping `-p 18086:80` ảnh hưởng host daemon port (theo kiểu network hỗ trợ). Với DinD, mapping thường ảnh hưởng **DinD container/daemon network namespace và nested forwarding**, nên client job có thể không reach `localhost:18086` như mong đợi.

Cách đúng là thiết kế networking rõ: shared CI service network, cổng/alias hợp lệ, hoặc test trực tiếp qua container/service names trên network thuộc inner daemon với một test container cùng daemon.

### 10.4 Địa chỉ `localhost` luôn phụ thuộc namespace

- `localhost` trong **CI job container** là network namespace của job.
- `localhost` trong **DinD service container** là namespace của DinD.
- `localhost` của **host runner** là host network namespace.
- `localhost` bên trong **nested app container** là network namespace của app.

Vì vậy, `curl http://127.0.0.1:8080` ở CI job không mặc nhiên gọi app container được DinD tạo. Cần biết nơi publish/forward và DNS/service network chính xác.

### 10.5 MTU và network layers của DinD

DinD có thể tạo bridge/NAT riêng bên trong container, dẫn tới thêm network encapsulation hoặc netfilter paths. Khi CI runner chạy trong cloud/Kubernetes/VPN có MTU thấp, Docker pulls, apt/npm install hoặc integration tests có thể time out chỉ với payload lớn.

Điều tra:

- Client ↔ DinD connectivity và TLS.
- DinD ↔ registry/network egress.
- Daemon-side DNS và proxy settings.
- Inner bridge MTU/cgroup/iptables và underlying host network.
- HTTP timeout và packet captures trong môi trường được phép.

**Không tắt TLS hay hạ toàn bộ network security** để chữa một lỗi DNS/MTU không được xác minh.

## 11. Quyết định chọn mô hình nào theo trust và nhu cầu

### 11.1 Không chọn theo cú pháp lệnh ngắn nhất

```mermaid
flowchart TD
    START["CI cần build/test image?"] --> TRUST{"Job chạy code/PR không tin cậy?"}
    TRUST -->|"Có"| ISOLATE["Ưu tiên ephemeral VM/microVM / managed build / sandbox"]
    TRUST -->|"Không"| PRIV{"Có được cấp privileged service?"}
    PRIV -->|"Có"| CHOOSE{"Cần daemon riêng mỗi job?"}
    PRIV -->|"Không"| ALT["Rootless/remote BuildKit hoặc trusted remote builder có policy"]
    CHOOSE -->|"Có"| DIND["DinD với TLS, runner chuyên dụng, cache scopes"]
    CHOOSE -->|"Không"| HOST{"Runner host chuyên dụng, trusted và chấp nhận quyền socket?"}
    HOST -->|"Có"| SOCK["Host socket có kiểm soát"]
    HOST -->|"Không"| ALT
    ISOLATE --> POLICY["Review secrets, cache, egress, image digest và provenance"]
    ALT --> POLICY
    DIND --> POLICY
    SOCK --> POLICY
```

### 11.2 Những tình huống điển hình

| Yêu cầu | Cách tiếp cận nên đánh giá |
| --- | --- |
| Developer local trusted build, runner host riêng | Host socket có thể đơn giản nhưng vẫn cần policy |
| CI build từ trusted protected branch, cần cache lâu dài | Dedicated host runner hoặc remote builder đã bảo vệ |
| CI nhiều projects/tenants dùng chung host | Tránh raw host socket; dùng isolated builders/runners |
| PR từ forks hoặc code chưa review | Không cấp host socket hay privileged DinD chung host; chọn sandbox/managed build |
| Cần Docker API để chạy integration tests | Daemon/runner riêng; xem DinD, ephemeral host hoặc test containers có giới hạn |
| Runner cấm privileged containers | Xem remote builder, rootless BuildKit phù hợp; rootful DinD có thể không chạy |
| Cần multi-platform builds | Buildx builder có khả năng multiarch, platform tests và registry manifests |
| Cần cache xuyên runner nodes | Registry/remote cache có ACL và policy thay vì raw shared data-root |
| Cần deploy lên production | Build/push digest rồi deploy qua identity riêng, không gắn production Docker socket vào build job |
| Cần mount host paths cho nested app | Thiết kế rõ daemon-side path; host socket và DinD khác semantics |
| Cần bảo vệ registry signing keys | Build/publish theo trust tiers, secrets chỉ ở release step được phép |
| Muốn giảm attack surface | Tránh full Docker API nếu chỉ cần build; sandbox/managed remote builder |

### 11.3 Ba câu hỏi bắt buộc trước khi chấp thuận

1. **Job code đáng tin đến mức nào?** Có thể chạy fork PR, unreviewed Dockerfile, package install scripts hoặc arbitrary shell commands không?
2. **Daemon được cấp quyền với host/dữ liệu nào?** Rootful host socket, privileged DinD, rootless remote worker hay isolated VM?
3. **Sau khi job kết thúc, state nào còn lại và ai đọc được?** Images/cache/containers/volumes, TLS certs, secrets, logs, registry artifacts.

Nếu không trả lời được ba câu hỏi này, không nên phê duyệt runner setup chỉ vì pipeline đã chạy thành công.

## 12. Ví dụ GitLab CI: runner cấp host socket cho job tin cậy

### 12.1 Cấu hình Runner và file pipeline nằm ở hai nơi khác nhau

Trong GitLab CI sử dụng **Docker executor**, runner administrator có thể cấp Unix socket từ host vào CI job containers bằng volume mount trong `config.toml`. Một cấu hình **tham khảo ở cấp runner**:

```toml
# Trích đoạn mẫu, không phải toàn bộ config.toml hoàn chỉnh.
[[runners]]
  name = "isolated-trusted-socket-runner"
  executor = "docker"

  [runners.docker]
    image = "docker:cli"
    privileged = false
    volumes = [
      "/var/run/docker.sock:/var/run/docker.sock",
      "/cache"
    ]
```

**Cảnh báo:** phải áp dụng bằng quy trình quản lý runner của tổ chức, không chép nguyên block này vào một `config.toml` đã có. Nó còn thiếu thông tin đăng ký runner, auth và executor settings phụ thuộc cài đặt. Dòng `privileged = false` chỉ nói **job container không được chạy privileged trực tiếp**; nó **không làm raw host Docker API an toàn**.

Docker socket path trên rootless Runner/Desktop/remote Engine có thể khác. Một mount tới `/var/run/docker.sock` không tồn tại hoặc không đúng daemon sẽ báo lỗi. Không tạo Docker socket giả hoặc bật Docker API TCP không TLS để “khắc phục”.

### 12.2 Pipeline chỉ kiểm tra daemon và build image

Ví dụ `.gitlab-ci.yml` minh họa:

```yaml
stages:
  - build

build-with-host-socket:
  stage: build
  tags:
    - trusted-host-socket-runner
  image: docker:cli
  script:
    - docker context show
    - docker version
    - docker info --format '{{.Name}} | {{.DockerRootDir}}'
    - docker build --tag "example/app:$CI_COMMIT_SHORT_SHA" .
```

Mẫu giả định repository có **Dockerfile hợp lệ**, runner đã đăng ký đúng tag và người quản trị phê duyệt job. Cú pháp image/tag `docker:cli` là convenient trong tài liệu; production nên **pin phiên bản/digest được kiểm thử** và quản lý cập nhật định kỳ, không chỉ tin một mutable tag.

Lệnh `docker build` có thể để lại image/cache trên **host runner daemon**. Job không có bước cleanup tự động ở đây để tránh vô tình xóa resource đang dùng chung. Với runner dùng riêng, thiết kế retention/cleanup theo owner và lịch phù hợp.

### 12.3 Tại sao không dùng runner này cho mọi branch?

Nếu pipeline chạy từ untrusted PR hoặc branch ai cũng sửa được, người gửi có thể sửa `Dockerfile` hoặc shell script để dùng Docker API theo ý muốn. Gắn raw host socket nghĩa là họ có thể yêu cầu daemon thực hiện các hành động vượt xa build image.

Đối với GitLab, cần xem xét đồng thời:

- Runner có **protected** hay chỉ nhận jobs từ refs được bảo vệ?
- Runner tag và job registration có tránh dự án/nhóm khác tùy ý sử dụng?
- Ai có quyền chỉnh `.gitlab-ci.yml` và Dockerfile/build scripts?
- Jobs có chạy trên ephemeral host hay host còn data của các pipelines khác?
- Có môi trường hợp lệ để build image mà không cần rootful Docker API không?
- Registry credentials, deployment credentials và image-signing keys có được tách khỏi build job không?

Nếu một pipeline có thể chạy code không tin cậy, **không dùng host socket** chỉ vì nó giúp build chạy nhanh và có cache tốt.

### 12.4 Cleanup là trách nhiệm riêng của runner

Một job host-socket tạo image `example/app:abc123` không tự xóa image ấy khi job container kết thúc. Tương tự, các containers do `docker compose up -d` tạo có thể tiếp tục chạy, chiếm port và volume.

**Không nên** thêm dòng `docker system prune -a --volumes` vào `after_script` chỉ để ép host sạch. Trước hết phân tách runner theo job, gán resources bằng labels/names duy nhất và dùng lifecycle policy với ID/owner rõ.

Các helper commands có thể được thiết kế để xóa **đúng image/container do job tạo**, nhưng phải kiểm tra release/rollback windows và bảo vệ dữ liệu. Nếu CI host không được dành riêng, cleanup global là nguồn sự cố nghiêm trọng.

### 12.5 So sánh runner host-socket với shell executor

GitLab **shell executor** chạy job trên host dưới account của runner. Nếu account ấy có quyền Docker daemon, job có thể gọi Docker CLI host trực tiếp mà không cần socket mount vào job container. Về trust boundary, **quyền điều khiển Engine host vẫn mạnh**, và môi trường shell còn có quyền filesystem/process theo account.

Đừng nhầm “không có socket mount trong YAML” là bằng chứng pipeline không điều khiển được host Docker. Phải xem cả executor loại gì, account quyền nào và `DOCKER_HOST` trỏ đâu.

## 13. Ví dụ GitLab CI: Docker-in-Docker service với TLS

### 13.1 Mô hình runner có Docker executor + DinD service

Một mẫu DinD CI điển hình có:

- **CI job container** dùng image Docker CLI.
- **Service container** dùng Docker DinD image để chạy `dockerd`.
- DNS alias `docker` cho service.
- Shared client-cert directory do runner cấp.
- `DOCKER_HOST=tcp://docker:2376` với client TLS verification.
- Runner được cấu hình cho phép service hoạt động với quyền cần thiết.

Đây là pipeline **khác** với host-socket runner. **Không gắn host `/var/run/docker.sock` cho job khi muốn kiểm thử DinD thật sự**, nếu không có thể khiến Docker CLI trỏ nhầm daemon hoặc xung đột với cấu hình network/certs.

### 13.2 Runner configuration minh họa

Trích đoạn cấu hình runner dành riêng cho DinD:

```toml
# Trích đoạn chỉ để hiểu cách chia sẻ certs; cần người quản trị cấu hình.
[[runners]]
  name = "isolated-dind-runner"
  executor = "docker"

  [runners.docker]
    image = "docker:cli"
    privileged = true
    volumes = [
      "/certs/client",
      "/cache"
    ]
```

Những điểm cần hiểu:

- DinD rootful thường đòi hỏi privileged service trong nhiều Docker executor installations.
- Với `privileged=true`, phạm vi của executor/runner có thể khiến **nhiều containers được chạy với quyền rộng**, không chỉ DinD service; phải hiểu implementation và security policy.
- Runner riêng, trusted branch và host isolation vẫn là những yêu cầu quan trọng.
- `/certs/client` phải được chia sẻ đúng giữa DinD service và job để CLI có client certificates.
- Không dùng chung anonymous/shared cert volumes giữa unrelated untrusted jobs.
- Cấu hình trên **không đủ để đăng ký/khởi tạo runner thật**; chỉ diễn giải các trường liên quan.

Một số phiên bản GitLab Runner hỗ trợ tùy chọn giới hạn privileged services và danh sách images cho phép, giúp giảm phạm vi so với privileged mọi container. Cần đối chiếu khả năng hỗ trợ và chính sách của **runner version/administrator**, không copy thiết lập security từ một tutorial cũ.

### 13.3 Pipeline có TLS

```yaml
stages:
  - build

build-with-dind:
  stage: build
  tags:
    - isolated-dind-runner
  image: docker:cli

  services:
    - name: docker:dind
      alias: docker
      variables:
        HEALTHCHECK_TCP_PORT: "2376"

  variables:
    DOCKER_HOST: "tcp://docker:2376"
    DOCKER_TLS_CERTDIR: "/certs"
    DOCKER_TLS_VERIFY: "1"
    DOCKER_CERT_PATH: "/certs/client"

  script:
    - docker version
    - docker info --format '{{.Name}} | {{.DockerRootDir}}'
    - docker build --tag "example/app:$CI_COMMIT_SHORT_SHA" .
```

Giải thích:

- Image `docker:cli` chứa client; `docker:dind` chạy inner daemon.
- `HEALTHCHECK_TCP_PORT` có thể hỗ trợ service health check theo hành vi image/runner nhưng **không thay việc chờ daemon TLS thực sự ready**.
- Client certs phải được sinh và mount đúng trước khi `docker info` thành công.
- `DOCKER_TLS_CERTDIR` không tự cung cấp certificate nếu DinD image/entrypoint không hỗ trợ hoặc volume permissions sai.
- Image tags `docker:cli` và `docker:dind` trong mẫu là **mutable**. Khi dùng thực tế hãy pin **cặp CLI/DinD versions tương thích** và rà quét/pin digest theo chính sách; tránh thay đổi ngầm giữa các builds.
- Build command trong ví dụ chỉ build **local image trong DinD**, chưa push hay triển khai.
- Không đưa production credentials hoặc private signing keys vào job không tin cậy.

### 13.4 Phương án 2375 không TLS dễ gặp nhưng rủi ro

Có những ví dụ cũ dùng:

```text
DOCKER_HOST=tcp://docker:2375
DOCKER_TLS_CERTDIR=""
```

Trong một số setup điều này khiến DinD daemon được cấu hình **không dùng TLS**, và job kết nối tới port 2375. **Đừng dùng nó như lời khuyên mặc định**, đặc biệt khi network có containers khác hay service aliases bị chia sẻ. Ai reach được daemon API không xác thực có thể chiếm quyền rất lớn.

Nếu một môi trường đã tồn tại bắt buộc dùng kết nối không TLS, đó phải là **quyết định security architecture có risk acceptance và isolation network nghiêm ngặt**, không phải mẹo “fix certificate error”. Bài học ưu tiên 2376 + mutual TLS hoặc socket có quản trị quyền.

### 13.5 Chú ý sự khác nhau giữa executors

GitLab Runner có Docker executor, Kubernetes executor, shell executor, custom executor và các runner implementations khác. Cách service DNS, mount volumes, privilege escalation và TLS cert-sharing **không nhất thiết giống nhau**.

Một `.gitlab-ci.yml` chạy được với Docker executor không có nghĩa copy sang Kubernetes executor sẽ chạy như vậy. Khi chuyển executor, thiết kế lại:

- Service/sidecar network and DNS.
- Privileged/rootless security context.
- Shared cert/cache/workspace volumes.
- Nested storage driver and cgroups.
- Pull/registry authentication.
- Health/readiness của DinD daemon.
- Resource requests/limits và isolation policy.

**Kết luận:** runner configuration là một phần của kiến trúc CI, không phải thông tin có thể suy ra chỉ từ file YAML job.

## 14. Lab A — Nhận diện host Docker daemon qua socket

**Mục tiêu:** chứng minh Docker CLI nằm trong một container có thể kết nối **cùng host daemon**, không tạo inner daemon. Lab chỉ đọc thông tin daemon; nó **không cần tạo build/containers thông qua API từ bên trong job**.

**Điều kiện:** một **Docker Engine Linux rootful cách ly, dành riêng cho lab**, không chứa dữ liệu người dùng/production, có quyền chạy Docker CLI và quyền kéo image Docker CLI. Không chạy trên CI runner dùng chung hoặc cluster production. Không sử dụng Docker Desktop/Windows mà không kiểm tra socket/VM behavior riêng.

### 14.1 Preflight trên lab host

```bash
docker context show
docker version
docker info --format '{{.Name}} | {{.DockerRootDir}} | {{.Driver}}'
```

Ghi lại tên host daemon và DockerRootDir để so sánh. Chỉ dùng thông tin không nhạy cảm và không đăng nguyên output nếu nó có chi tiết nội bộ.

### 14.2 Client Docker trong container được gắn socket

```bash
docker run --rm \
  --mount type=bind,source=/var/run/docker.sock,target=/var/run/docker.sock \
  docker:cli \
  docker info --format '{{.Name}} | {{.DockerRootDir}} | {{.Driver}}'
```

Nếu socket thực tồn tại và container có quyền kết nối, giá trị `.Name`/`.DockerRootDir`/`.Driver` thường phản ánh **cùng host daemon** đã quan sát ở bước trước.

**Điều không được suy ra:** mặc dù container chỉ chạy `docker info`, nó **đã được cấp khả năng truy cập socket**. Nếu command/image thay đổi, nó có thể gọi những API khác. Chỉ chạy khi host là lab đã cô lập và image được chọn đã được chấp thuận.

### 14.3 Thử `:ro` chỉ để hiểu mount semantics (không phải hardening)

```bash
docker run --rm \
  --mount type=bind,source=/var/run/docker.sock,target=/var/run/docker.sock,readonly \
  docker:cli \
  docker info --format '{{.Name}}'
```

Lệnh quan sát này có thể vẫn kết nối tới daemon nếu quyền file/host cho phép. Kết luận đúng là **read-only bind mount không giới hạn Docker API thành read-only**. Không chạy bất cứ lệnh API ghi nào để “chứng minh” trên hệ thống chưa được cấp phép.

### 14.4 Câu hỏi sau lab

- Có `dockerd` riêng được khởi động trong CI client container không? **Không**.
- `docker image ls` từ client sẽ liệt kê image của daemon nào? **Host daemon**.
- Nếu client gọi `docker rm` sai ID, phạm vi ảnh hưởng nằm ở đâu? **Host daemon**, có thể ảnh hưởng workloads khác.
- Nếu CI job container kết thúc, host images/volumes được xóa hết không? **Không tự động**.
- `:ro` trên bind socket có ngăn API create/delete không? **Không phải ranh giới bảo vệ như vậy**.

### 14.5 Cleanup

`--rm` chỉ dọn container Docker CLI của lab. **Không cần prune** host image cache, containers hoặc volumes. Nếu image `docker:cli` được pull cho lab, nó có thể vẫn nằm trong local image store theo chính sách; không có lý do bắt buộc xóa.

## 15. Lab B — DinD riêng với TLS trong mạng thử nghiệm

**Mục tiêu:** chứng minh job Docker CLI có thể điều khiển **daemon DinD riêng** qua TCP + TLS, với image store khác host. Đây là **lab có rủi ro vì DinD container chạy privileged**, chỉ thực hiện trên **máy ảo/host disposable dành riêng, không chạy untrusted code**.

**Điều kiện:** Linux Docker Engine rootful trong VM/host lab, host hỗ trợ privileged containers/nested daemon/storage, Docker CLI và khả năng pull `docker:dind`/`docker:cli`/`alpine:3.21`, đủ vài GB disk trống cho image layers. Dùng POSIX shell; tên lab/resources phải chưa tồn tại. **Không chạy trên CI runner/host production hoặc môi trường multi-tenant**.

### 15.1 Tài nguyên được tạo và giới hạn truy cập

Lab dùng:

```text
Docker outer host
├── Docker network: dind-net-lab-006
├── Named volume: dind-state-lab-006
├── Named volume: dind-certs-lab-006
└── Container: dind-engine-lab-006 (privileged)
    ├── dockerd / TLS port 2376 trên network riêng
    ├── /var/lib/docker <- dind-state-lab-006
    └── /certs/client <- dind-certs-lab-006

Một docker:cli container tạm
    -> DOCKER_HOST=tcp://docker:2376
    -> client certs gắn read-only
```

**Không publish port 2376 từ DinD ra host**. Job/client chỉ giao tiếp trong user-defined Docker bridge network của lab. Không đưa bất kỳ credential thật nào vào demo.

### 15.2 Kiểm tra tên trước khi tạo

```bash
docker context show
docker network inspect dind-net-lab-006
docker volume inspect dind-state-lab-006
docker volume inspect dind-certs-lab-006
docker container inspect dind-engine-lab-006
```

Trên host lab mới, những lệnh inspect theo tên có thể trả “not found” — điều đó **được kỳ vọng để kiểm tra chưa trùng tên**, không phải lỗi cần chữa bằng cách xóa tài nguyên đang có. Nếu bất kỳ tên nào đã được dùng bởi người khác, chọn tên lab khác và cập nhật tất cả lệnh.

### 15.3 Tạo network/volumes riêng

```bash
docker network create dind-net-lab-006
docker volume create dind-state-lab-006
docker volume create dind-certs-lab-006
```

- `dind-state-lab-006` sẽ là nơi lưu inner daemon data-root cho lab; **không chia sẻ writable volume này với daemon DinD thứ hai**.
- `dind-certs-lab-006` lưu client certificates để CLI kết nối TLS.
- Volumes chỉ tồn tại trong **host Engine của lab**; chúng khác các volumes do inner daemon tạo.

### 15.4 Khởi động rootful DinD trong container có kiểm soát

```bash
docker run -d \
  --name dind-engine-lab-006 \
  --privileged \
  --network dind-net-lab-006 \
  --network-alias docker \
  -e DOCKER_TLS_CERTDIR=/certs \
  -v dind-state-lab-006:/var/lib/docker \
  -v dind-certs-lab-006:/certs/client \
  docker:dind
```

Điều gì xảy ra:

- **Outer Docker daemon** tạo một container privileged.
- Entry point của `docker:dind` khởi động **inner dockerd** trong container theo hành vi image/version.
- `DOCKER_TLS_CERTDIR=/certs` yêu cầu image tạo/configure certificates như cơ chế hỗ trợ.
- `--network-alias docker` tạo DNS name `docker` trong **mạng lab riêng**, client tạm có thể gọi `tcp://docker:2376`.
- `/certs/client` được share qua volume; key/cert files vẫn là credentials nhạy cảm dù chỉ dùng lab.
- **Không dùng `-p 2376:2376`** vì không cần mở daemon API ra ngoài network.
- `--privileged` chính là điểm rủi ro, không được bỏ qua trong threat model.

**Khả năng chạy được tùy host**: một số kernel/storage/cgroup/security settings không cho DinD chạy kể cả khi `--privileged` được yêu cầu. Không tự sửa toàn bộ host hardening để ép lab chạy.

### 15.5 Kiểm tra daemon từ client có TLS

DinD cần thời gian tạo certificates và khởi động daemon. Khi đã sẵn sàng, từ host lab dùng một **Docker CLI container tạm**:

```bash
docker run --rm \
  --network dind-net-lab-006 \
  -v dind-certs-lab-006:/certs/client:ro \
  -e DOCKER_HOST=tcp://docker:2376 \
  -e DOCKER_TLS_VERIFY=1 \
  -e DOCKER_CERT_PATH=/certs/client \
  docker:cli \
  docker info --format '{{.Name}} | {{.DockerRootDir}} | {{.Driver}}'
```

Nếu báo không kết nối được ngay sau `docker run -d`, kiểm tra daemon logs và trạng thái, **không tắt TLS ngay**:

```bash
docker ps -a --filter name=dind-engine-lab-006
docker logs --tail 80 dind-engine-lab-006
```

Chờ daemon ready rồi gọi lại lệnh `docker info`. Nếu logs có certificate/path nội bộ, không chuyển nguyên log ra kênh công khai. **Không lưu certificate private keys thành CI artifact**.

### 15.6 So sánh hai daemons

Ở host outer:

```bash
docker info --format '{{.Name}} | {{.DockerRootDir}}'
docker image ls
```

Ở DinD client (dùng đúng network/TLS/volume như bước 15.5):

```bash
docker run --rm \
  --network dind-net-lab-006 \
  -v dind-certs-lab-006:/certs/client:ro \
  -e DOCKER_HOST=tcp://docker:2376 \
  -e DOCKER_TLS_VERIFY=1 \
  -e DOCKER_CERT_PATH=/certs/client \
  docker:cli docker image ls
```

Danh sách image **khác nhau theo daemon**. Nếu cả hai đều báo `DockerRootDir=/var/lib/docker`, điều này **không làm cho store là một**: đường dẫn cùng tên nằm trong các namespaces/mounts khác nhau.

### 15.7 Tạo container thử nghiệm trong inner daemon

Ví dụ chỉ chạy lệnh in thông điệp cố định và xóa nested container sau khi hoàn tất:

```bash
docker run --rm \
  --network dind-net-lab-006 \
  -v dind-certs-lab-006:/certs/client:ro \
  -e DOCKER_HOST=tcp://docker:2376 \
  -e DOCKER_TLS_VERIFY=1 \
  -e DOCKER_CERT_PATH=/certs/client \
  docker:cli \
  docker run --rm alpine:3.21 sh -c 'printf "%s\n" "hello-from-dind-daemon"'
```

Lệnh `docker run` **bên ngoài** tạo container Docker CLI tạm; lệnh `docker run` **bên trong** nói với DinD daemon để tạo nested application container.

Kết quả mong đợi:

```text
hello-from-dind-daemon
```

Đây là output **dự kiến**, chưa được thực thi trong bài viết. Nó chứng minh client nói chuyện được với inner daemon; **không** chứng minh kernel isolation của DinD hoặc security của privileged container.

### 15.8 Dọn lab có kiểm soát

Sau khi chắc chắn mọi resources chỉ thuộc lab của bạn, không có nested workload cần giữ:

```bash
docker stop dind-engine-lab-006
docker rm dind-engine-lab-006

docker network rm dind-net-lab-006

docker volume rm dind-state-lab-006
docker volume rm dind-certs-lab-006
```

**Thứ tự quan trọng:** container DinD phải được dừng/xóa trước khi gỡ network/volumes đang mount. Các lệnh xóa volume là **destructive** đối với dữ liệu lab; chỉ chạy khi đã kiểm tra tên thực và không cần giữ. Không dùng `docker system prune`, không xóa volume của job khác, không dùng `docker swarm leave` để dọn DinD lab.

### 15.9 Diễn giải kết quả

| Điều quan sát | Host socket lab | DinD lab |
| --- | --- | --- |
| CLI ở trong container? | Có | Có |
| Client điều khiển daemon nào? | Host daemon | DinD daemon |
| Có daemon mới được khởi động trong container không? | Không | Có |
| Cần privileged cho mẫu rootful DinD? | Không trong job client | Có cho daemon container |
| Image stores có trộn lẫn? | Job dùng host image store | DinD có image store riêng |
| Có bảo mật tuyệt đối trước mã độc không? | Không | Cũng không |
| Kết thúc job có bảo đảm xóa hết cache? | Không | Phụ thuộc lifecycle DinD/volume |
| Published port ảnh hưởng ở đâu? | Host Docker networking | Inner daemon/network và topology nested |

## 16. Lab C — Chứng minh build context khác bind mount source

**Mục tiêu:** quan sát Docker CLI chạy trong container **gửi source build context tới DinD daemon**, dù đường dẫn source chỉ được mount ở client. Đây là điểm thường gây nhầm khi người học chuyển từ host socket sang DinD.

**Phạm vi:** tiếp tục trên DinD lab ở mục 15 **trước khi cleanup**, không làm trên host/runner production. Nếu đã dọn DinD, chỉ thực hiện lại khi có quyền thiết lập lab riêng.

### 16.1 Dockerfile không có secrets

Trong một thư mục riêng của lab, tạo `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

ARG LAB_REVISION=fixture
RUN printf '%s\n' "$LAB_REVISION" > /revision.txt

CMD ["cat", "/revision.txt"]
```

Và `.dockerignore`:

```dockerignore
.git
.env
.env.*
secrets/
backups/
*.pem
*.key
```

Dữ liệu lab không chứa credentials thật. `ARG LAB_REVISION` là giá trị giả không nhạy cảm; **không dùng ARG để truyền token/password vào BuildKit**.

### 16.2 Mount project vào Docker CLI container, build tới DinD

Từ thư mục chứa `Dockerfile`, trên host Linux lab:

```bash
docker run --rm \
  --network dind-net-lab-006 \
  -v dind-certs-lab-006:/certs/client:ro \
  -v "$PWD":/workspace:ro \
  -w /workspace \
  -e DOCKER_HOST=tcp://docker:2376 \
  -e DOCKER_TLS_VERIFY=1 \
  -e DOCKER_CERT_PATH=/certs/client \
  docker:cli \
  docker build --tag dind-build-lab-006:fixture .
```

Docker CLI container thấy source tại `/workspace`. **Docker build context được truyền tới DinD builder**, dù DinD container không có bind mount `/workspace`. Đây là điểm khác với lệnh `docker run --mount type=bind,source=/workspace,...`: daemon sẽ tìm path ở filesystem của chính nó.

### 16.3 Xác minh image ở đúng store

Trong DinD:

```bash
docker run --rm \
  --network dind-net-lab-006 \
  -v dind-certs-lab-006:/certs/client:ro \
  -e DOCKER_HOST=tcp://docker:2376 \
  -e DOCKER_TLS_VERIFY=1 \
  -e DOCKER_CERT_PATH=/certs/client \
  docker:cli \
  docker run --rm dind-build-lab-006:fixture
```

Dự kiến output:

```text
fixture
```

Trên host outer:

```bash
docker image inspect dind-build-lab-006:fixture
```

Lệnh outer có thể báo **No such image** nếu image tag đó chỉ được build trong DinD và chưa `push`/`load` vào host daemon. Đó là **bằng chứng hình thức quản lý store khác nhau**, không phải build thất bại.

### 16.4 Điều người học cần phân biệt

- **`COPY file .` trong Dockerfile:** lấy file từ build context, không phụ thuộc đường dẫn bind mount nguồn của nested runtime container.
- **`docker run --mount type=bind,source=...`:** đường dẫn nguồn phải tồn tại/được cho phép trên **daemon host** tương ứng.
- **`docker compose up`:** dùng daemon mà CLI đã kết nối để tạo containers/volumes/networks; app ports phụ thuộc daemon network topology.
- **`docker build --push`:** có thể phân phối artifact qua registry, cho các daemons khác pull theo digest, nhưng không tự chuyển volumes/test data.

Nếu đổi từ DinD sang host socket, phải rà soát lại build contexts, volume paths, port binding, cleanup và runner trust boundary.

## 17. Các lựa chọn khác ngoài raw host socket và rootful privileged DinD

### 17.1 Tách nhu cầu build image khỏi nhu cầu điều khiển Docker Engine

Nhiều pipelines chỉ cần:

1. Đọc source.
2. Xây OCI image.
3. Chạy tests.
4. Xuất image/manifest tới registry.

Chúng **không cần quyền tạo bất kỳ privileged container nào trên shared CI host**. Trong trường hợp đó, full Docker Engine API là **một tập quyền rộng hơn nhu cầu**.

Các kiến trúc thay thế có thể gồm:

- **BuildKit daemon/rootless workers** với policy và namespace riêng.
- **Remote builder** qua TLS/SSH hoặc build service được quản lý.
- **Buildah/Podman** hoặc các công cụ OCI build khác trong runner được cấu hình phù hợp.
- **Isolated VM/microVM** tạo mới cho từng build.
- **Managed CI image build services** có identity/log/cache isolation rõ.
- **Remote registry cache** để tránh phụ thuộc cache local của host/dind.

Các công cụ này khác nhau về Dockerfile compatibility, cache, privileges và sandboxing. **Không mặc định một công cụ “không dùng Docker daemon” là chống mã độc hoàn toàn**; Dockerfile/build scripts vẫn có thể thực thi code và tiếp cận network/secrets.

### 17.2 Rootless BuildKit: giảm đặc quyền nhưng vẫn phải kiểm tra

Rootless BuildKit có thể dựng OCI images mà không cần rootful host Docker daemon trong một số môi trường, nếu kernel/user namespaces và filesystem hỗ trợ. Tùy setup có thể cần policy cho `unprivileged_userns_clone`, FUSE/overlay, seccomp, network helpers và cgroup constraints.

Điểm cần kiểm chứng:

- Có dùng remote worker hay rootless local builder?
- Process có quyền hệ điều hành nào?
- Build steps được chạy với isolation ra sao?
- Mount secrets/SSH agents được cấp như thế nào?
- Registry cache có bị share giữa trust levels không?
- Chạy multi-platform có cần emulation/binfmt hay workers riêng?
- Builder có hỗ trợ `--push`, SBOM/provenance và ký theo policy?

Không coi “rootless” là lý do để bỏ kiểm tra source, network egress và credential scope.

### 17.3 Remote Docker Engine và remote BuildKit là hai trường hợp

**Remote Docker Engine**: CLI điều khiển một daemon Docker từ xa. Nếu quyền API đầy đủ, rủi ro điều khiển tài nguyên của host từ xa **vẫn còn**, chỉ chuyển vị trí.

**Remote BuildKit-only builder**: CI có thể chỉ được cấp build API/worker mà không có toàn bộ Docker Engine API, tùy triển khai. Đây có thể giảm attack surface, nhưng vẫn phải bảo vệ builder host/kernel, network, secrets và artifact pipeline.

Nếu dùng Docker context qua SSH, bảo mật SSH identity/host key và hạn quyền account. Nếu dùng TCP Docker API, yêu cầu TLS client auth, network ACL và audit. **Không mở remote Docker Engine port 2375 không TLS** như mẹo thay host socket.

### 17.4 Buildx `docker-container` driver chưa chắc là isolation

```bash
docker buildx create --name example-builder --driver docker-container
```

Lệnh này yêu cầu một Docker Engine tạo BuildKit builder container. Nếu CI client dùng **host raw socket**, việc tạo builder đó **không làm mất quyền truy cập toàn host Engine** của job. Đây là một chỗ dễ nhầm giữa **builder isolation/storage** và **Engine API permission boundary**.

### 17.5 Khi nào vẫn cần Docker API?

Một số integration tests cần tạo networks, chạy database/test containers, kiểm tra Docker-specific semantics. Có thể cần daemon, nhưng tốt nhất là:

- Daemon/VM tách biệt theo job hoặc tenant.
- Không có production secrets/volumes trên runner.
- Cơ chế giới hạn lifetime, resources và egress.
- Có cleanup/teardown theo job IDs.
- Có khả năng reset/reimage khi test code không tin cậy.
- Image/digest và test logs được kiểm soát.

**Nhu cầu integration tests không tự cho phép cấp Docker production socket cho CI.**

## 18. Bảo mật chuỗi cung ứng: builder nào cũng phải được quản trị

### 18.1 Dockerfile là chương trình có thể thực thi code

```dockerfile
FROM alpine:3.21
RUN apk add --no-cache curl
RUN ./install-dependencies.sh
```

Các bước `RUN` có thể gọi network, thực thi package scripts hoặc build plugins. Nếu code từ PR chưa tin cậy được cấp secret/host socket/privileged DinD, attacker có thể lợi dụng chính build step.

**Đừng quyết định trust bằng câu “chỉ chạy docker build, không chạy docker run”.** Bản thân build chạy code của Dockerfile và build tools.

### 18.2 Không truyền secret qua ARG/ENV để tiện CI

Ví dụ **không an toàn**:

```bash
docker build --build-arg REGISTRY_TOKEN=actual-secret .
```

Build args/history/provenance/logs có thể ghi nhận giá trị theo cách builder/version hoạt động. Dùng BuildKit secret mounts cho **build-time secrets**:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=repo_token,required=true \
    test -s /run/secrets/repo_token \
    && echo "build credential available"
```

Lệnh build minh họa:

```bash
docker buildx build \
  --secret id=repo_token,env=BUILD_REPO_TOKEN \
  --tag registry.example.invalid/team/app:ci \
  --push \
  .
```

`BUILD_REPO_TOKEN` phải được cấp từ secret provider đã bảo vệ trong **trusted release job**, không được echo vào log, không đưa vào image. **Secret mount giảm việc tự động commit secret vào layer, nhưng build script độc hại vẫn có thể đọc/exfiltrate giá trị khi mount đang tồn tại.**

### 18.3 Registry credentials và deployment credentials tách rời

| Identity | Cần quyền gì? | Không nên có quyền gì? |
| --- | --- | --- |
| Untrusted PR test | Fetch source công khai, test fixtures | Production registry push, cloud admin, signing keys |
| Trusted builder | Read private deps scope hẹp | Production DB write, full host admin nếu không cần |
| Registry pusher | Push image tới repo đích | Quyền push toàn registry hoặc xóa không cần thiết |
| Image signer | Ký digest đã approved theo policy | Runtime DB credentials |
| Deployment job | Deploy đúng digest tới environment | Đọc raw build caches/secrets của runner khác |
| Runtime app | Gọi downstream API/DB cần thiết | Docker host socket và build registry admin token |

Không nên dùng cùng một token trong mọi giai đoạn từ build tới production. Dùng short-lived credentials/OIDC khi nền tảng hỗ trợ và policy cho phép, đồng thời audit/revoke rõ.

### 18.4 Không dùng artifact từ daemon làm source of truth duy nhất

Cả host socket lẫn DinD đều có thể chứa image local. Nhưng release phải gắn với:

- Git commit và Dockerfile/lockfile version.
- Base image digest đã duyệt.
- Builder identity và build parameters không chứa secrets.
- Image digest trên registry.
- SBOM và vulnerability scan tương ứng artifact.
- Provenance/attestations và signature theo policy.
- Integration test result và approvals.
- Deployment record + runtime digest verification.

Một CI job build xong nhưng chỉ còn image local trong DinD daemon **không phải release có khả năng phục hồi**. Khi DinD bị xóa, artifact có thể biến mất nếu không được push/export.

### 18.5 Quản lý cache và logs như dữ liệu có thể nhạy cảm

Cache/logs có thể giữ:

- Dockerfile `RUN` output chứa token vô tình in ra.
- Package manager auth config bị copy sai.
- Intermediate layers chứa file secrets rồi xóa ở bước sau.
- Build provenance parameters có giá trị nhạy cảm.
- Source code riêng, test reports, customer fixtures hoặc core dumps.

Do đó:

- Không gắn PR jobs không tin cậy vào release cache writable.
- Cấp ACL/retention cho registry cache.
- Không in `docker inspect` đầy đủ hoặc `env` vào CI logs.
- Review các scripts với `set -x`, `curl -v` và error dumps.
- Có quy trình revoke/rotate khi secrets đã leak, không chỉ xóa cache/tag.

## 19. Pipeline chuẩn: build một lần, phát hành digest, deploy bằng quyền riêng

### 19.1 Một sơ đồ từ source đến runtime

```mermaid
flowchart TD
    SOURCE["Protected commit / reviewed Dockerfile"] --> CHECK["Lint + unit tests + secret scan"]
    CHECK --> BUILDER{"Chọn builder theo trust model"}
    BUILDER -->|"Dedicated daemon"| A["Trusted host socket runner"]
    BUILDER -->|"Isolated job daemon"| B["Dedicated DinD + TLS"]
    BUILDER -->|"Remote least-privilege"| C["Managed/rootless BuildKit"]
    A --> TEST["Build artifact + integration/security tests"]
    B --> TEST
    C --> TEST
    TEST --> GATE{"Policy PASS?"}
    GATE -->|"Không"| FAIL["Fail job, giữ bằng chứng bảo vệ"]
    GATE -->|"Có"| PUB["Push image theo digest + SBOM/provenance"]
    PUB --> SIGN["Verify signature/approvals"]
    SIGN --> DEPLOY["Deployment identity riêng"]
    DEPLOY --> RUNTIME["Runtime pull digest đã duyệt"]
    RUNTIME --> VERIFY["Health + digest verification + monitoring"]
```

Điểm kiến trúc quan trọng: **mô hình daemon phục vụ build không nên là quyền trực tiếp vào production host**. Build artifact một lần, ghi digest, rồi deploy qua identity/runner/chính sách riêng.

### 19.2 Các cổng kiểm soát tối thiểu

1. **Source trust:** chỉ source/branch được phép nhận secrets và quyền release.
2. **Runner selection:** xác định socket/DinD/remote builder và quyền isolation.
3. **Build context hygiene:** `.dockerignore` loại keys, backups, `.env` khỏi context.
4. **Dockerfile review:** base digest, package versions, không chạy curl tùy tiện không verify.
5. **Secret distribution:** BuildKit mounts hoặc secret manager, không ARG/ENV/log.
6. **Cache trust:** cache namespace, TTL và người có quyền push/read.
7. **Build/testing:** image thực được smoke/integration test.
8. **Security gate:** SBOM, vulnerability policy, exception có owner/thời hạn.
9. **Release provenance:** digest/signature/attestation theo policy và toolchain support.
10. **Deploy:** identity ít quyền, image digest không đổi giữa staging/production nếu phù hợp.
11. **Runtime verification:** xác nhận containers thực sự chạy image đã duyệt.
12. **Cleanup:** dọn đúng CI resources, không prune host đa tenant.

### 19.3 Hai kiểu pipeline cần quyền Docker khác nhau

**Build/publish image:** có thể không cần quyền full Docker Engine host. Nếu builder chỉ hỗ trợ API build/push, ưu tiên quyền đó với sandbox phù hợp.

**Deploy/test integration:** có thể cần tạo containers, networks hoặc volumes. Hãy để công việc này ở môi trường test tách biệt, và kiểm soát teardown/port collision/resource quotas. Deploy production càng cần identity và approval riêng.

Đừng dùng cùng một runner host có full Docker API và production secrets cho cả PR validation, build, integration tests và deployment chỉ để giảm số runner.

### 19.4 Đừng biến publish image thành thay đổi production

```bash
docker buildx build --push -t registry.example.invalid/team/app:release .
```

Lệnh này có thể đẩy một image mới tới registry, nhưng **không tự khiến production container dùng image mới**. Release/rollback cần cơ chế triển khai riêng; tagging `latest` và gọi `restart` không bảo đảm artifact đã được cập nhật.

### 19.5 Khi pipeline phải chạy nhiều architectures

Buildx/BuildKit có thể xây OCI multi-platform index/manifest khi runner/builder có khả năng target platforms, cross compilation hoặc emulation phù hợp. Dù là host socket hay DinD:

- Kiểm tra `linux/amd64` và `linux/arm64` artifacts thật đã được xây.
- Không nghĩ `--platform` tự cung cấp emulation/kernel handlers.
- Scan SBOM và vulnerabilities cho từng platform cần thiết.
- Giữ đúng registry index/manifest digest theo release policy.
- Test runtime trên kiến trúc phù hợp nếu ứng dụng có native dependencies.
- Không chia sẻ host binfmt/kernel configuration của runner không tin cậy mà chưa review.

**Builder choice** và **platform support** là hai quyết định có liên quan nhưng không đồng nhất.

## 20. Troubleshooting: phân biệt lỗi kết nối daemon, permission và nested storage

### 20.1 Bảng lỗi và cách suy luận

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra đầu tiên | Khắc phục phù hợp |
| --- | --- | --- | --- |
| `docker: command not found` | Job image thiếu Docker CLI | `command -v docker` | Dùng approved CLI image/installation |
| `Cannot connect to Docker daemon at unix:///var/run/docker.sock` | Không mount socket, sai path, daemon host ngừng | `docker context show`, socket path, daemon health | Mount đúng socket trên runner **được phép**, không bật TCP bừa |
| `permission denied while connecting to Docker socket` | UID/GID không có quyền socket | Socket owner/group và job user | Sửa runner permissions có review; không `chmod 666` |
| CLI version có mà Server trống | Docker CLI không tới daemon | `docker version` phần Server, `docker info` | Chọn đúng DOCKER_HOST/context, mạng/TLS |
| `lookup docker: no such host` | Không có DinD alias/network | Service alias, job network | Cấu hình Docker executor service đúng |
| `connection refused docker:2376` | Daemon chưa start/TLS port sai | DinD logs/health, service state | Chờ daemon ready, khớp TLS settings |
| `x509: certificate signed by unknown authority` | CA/certs sai hoặc thiếu | Certs share path, DOCKER_CERT_PATH | Cấp đúng client cert/CA, không tắt TLS |
| `client sent an HTTP request to an HTTPS server` | Client HTTP, daemon TLS | DOCKER_HOST/TLS env | Đồng bộ TLS client và daemon |
| `http: server gave HTTP response to HTTPS client` | Client TLS nhưng daemon không TLS | Docker TLS env/server mode | Sửa daemon/TLS config thay vì giảm bảo mật |
| DinD không khởi động dockerd | Thiếu privileges, storage/cgroups/iptables | DinD logs, runner config, host kernel | Dùng runner được phép hoặc builder thay thế |
| `failed to mount overlay` trong DinD | Storage/kernel/privileged hạn chế | DinD storage driver logs | Dùng driver/cấu hình được hỗ trợ; không xóa host overlay dirs |
| `iptables: Permission denied` | DinD thiếu quyền network | Daemon logs, runner privileges | Đổi builder/runner có policy, không bật privileged bừa |
| `docker images` không có image vừa build ở host | Image ở DinD store | `docker info` trên client và host | Push/pull registry hoặc chọn đúng daemon |
| `docker compose up` tạo container ở host ngoài dự kiến | Job trỏ raw host socket | `docker info .Name`/DOCKER_HOST | Dừng deploy, cô lập runner/context |
| `docker run -v /workspace:/src` mount rỗng | Path nằm ở client, không ở daemon | Inspect daemon-side path | Dùng đúng host path/volume design |
| Job container `localhost:8080` không gọi được app DinD | Khác network namespaces | App publish/inner daemon networking | Thiết kế service network/test container cùng daemon |
| Docker Desktop path khác Linux host | Engine ở VM/rootless layout khác | `docker info`, platform | Dùng platform-specific settings |
| Build cache biến mất giữa jobs | DinD daemon ephemeral | DinD lifecycle, Buildx builder/cache ref | Remote cache namespace/TTL có policy |
| Host disk tăng mãi dù jobs hết | Host socket tích lũy images/cache/containers | `docker system df -v`, owner inventory | Retention và cleanup theo ID, không prune mù |
| Certs của job cũ vẫn được dùng | Shared cert volume không reset | Runner volume lifecycle | Isolate certs per job, revoke/recreate |
| `docker buildx ls` hiển thị builder lạ | Shared host daemon/buildx state | Builder names/contexts | Tách runner/builder, không xóa builder của team khác |
| Buildx `--load` không thấy image ở production | Load vào local daemon store | Client docker info, registry digest | Push artifact và deploy đúng digest |
| `docker login` thành công nhưng push fail | Scope/repository/registry policy | Registry auth và push permissions | Cấp push scope hẹp, không admin token |
| Job leak token trong build log | `ARG`/`ENV` hoặc shell tracing | Build logs/parameters | Revoke/rotate, dùng BuildKit secrets |
| 2375 TCP truy cập từ container khác | Không có TLS/network isolation | DOCKER_HOST, listening endpoints | Cô lập network và bật TLS; điều tra compromise |
| Nested port test bind nhưng curl từ job fail | Published port thuộc DinD namespace | Network mapping và host topology | Chạy test trong inner daemon/network hoặc expose an toàn |
| Docker daemon trỏ remote host nhầm | DOCKER_HOST/context override | CLI environment và context | Xác nhận endpoint, tạm dừng lệnh phá hủy |
| Xóa DinD container nhưng disk chưa giảm | Named/anonymous volumes và cache còn | Host volume/container inventory | Cleanup chính xác resource lab/owner |
| Rootless builder gặp userns restriction | Kernel/security policy không hỗ trợ | Builder logs, userns/cgroups status | Đổi runner hoặc builder phù hợp, không bỏ hardening mặc định |
| Multi-platform build chỉ có amd64 | Builder không có target support | `buildx inspect`, registry manifests | Thêm worker/emulation được phê duyệt và test |
| Job cleanup làm mất DB của team khác | Prune host Engine không phạm vi | Incident timeline/volume inventory | Restore từ backup, thay policy isolation |

### 20.2 Tám bước debug có thứ tự

1. **Đúng client?** `docker --version`, image CLI được hỗ trợ.
2. **Đúng daemon?** `docker context show`, `DOCKER_HOST` và `docker info`.
3. **Kết nối theo cơ chế nào?** Unix socket host hay TCP tới DinD?
4. **Endpoint tồn tại và có quyền?** Socket permissions hoặc DinD service alias, TLS certs.
5. **Daemon thật sự ready?** Server version/`docker info`, logs DinD.
6. **Đúng filesystem/network namespace?** Host daemon vs DinD path, volumes và localhost.
7. **Builder/store/caches đúng scope?** `docker buildx ls`, `docker image ls`, registry artifacts.
8. **Sau sửa đã an toàn?** Không cấp raw socket cho PR, không để daemon API không TLS, không lộ secret/cache, có cleanup và test.

Không bắt đầu bằng việc chạy `docker system prune`, bật `--privileged` cho mọi job hoặc tắt TLS mà chưa có bằng chứng.

### 20.3 Tình huống “Cannot connect” do biến môi trường mâu thuẫn

Ví dụ job mount socket nhưng đặt:

```bash
DOCKER_HOST=tcp://docker:2376
```

Khi đó CLI có thể cố kết nối một hostname DinD service **không tồn tại**, dù Unix socket host đã được mount. Ngược lại, job DinD có thể vô tình dùng host socket nếu entrypoint/context hoặc environment ưu tiên host endpoint khác.

**Biện pháp:** cấu hình một endpoint rõ ràng cho mỗi job; không vừa mount raw host socket vừa khai báo DinD mà không có lý do/kiểm soát cụ thể. Kiểm tra precedence của CLI hiện hành trước khi thao tác.

### 20.4 Tình huống “DinD chạy được nhưng build quá chậm”

Cần phân tích:

- Cold base image pulls ở mỗi ephemeral DinD.
- Package downloads và network latency.
- Storage driver nested filesystem và I/O saturation.
- CPU/memory limits của runner/DinD.
- BuildKit cache không được export/import.
- Dockerfile `COPY . .` làm invalid cache liên tục.
- Architecture emulation hoặc multi-platform build.
- Concurrent jobs tranh disk/network.
- Registry ratelimits và authentication.

**Giải pháp không nhất thiết là gắn host socket.** Có thể tối ưu Dockerfile/lockfile, dùng registry cache, mở rộng builder resources hoặc chọn dedicated remote builder theo security policy.

## 21. Checklist chọn và vận hành Docker builder cho CI/CD

### Trước khi chọn host socket

- [ ] Đã xác định job code có trusted hay có thể nhận pull request từ fork.
- [ ] Runner host không chứa production volumes/secrets và không bị unrelated tenants sử dụng.
- [ ] Hiểu raw Docker host socket cấp quyền điều khiển daemon rất mạnh.
- [ ] Không coi `:ro` trên socket là Docker API read-only.
- [ ] Không coi `privileged=false` của job là đủ khi job có full host socket.
- [ ] Docker CLI và Engine endpoints đã được xác minh, không có `DOCKER_HOST` override sai.
- [ ] Bind mount paths được hiểu theo filesystem của daemon host.
- [ ] Có policy riêng cho cleanup images, containers, networks, volumes và cache.
- [ ] Không chạy `docker system prune -a --volumes` trên shared host để dọn một job.
- [ ] Đã cân nhắc remote/isolated builder nếu chỉ cần build image.

### Trước khi chọn DinD

- [ ] Đã đánh giá rủi ro `--privileged` và kernel/host isolation.
- [ ] Runner/VM dành riêng, có lifecycle rõ và không cấp production secrets cho untrusted code.
- [ ] DinD image/CLI image versions tương thích và được review/pin phù hợp.
- [ ] `DOCKER_HOST` chỉ tới đúng DinD service alias/endpoint.
- [ ] Cổng daemon API 2376 dùng TLS client authentication đúng cấu hình.
- [ ] Không publish 2375/2376 ra mạng công cộng hoặc network không tin cậy.
- [ ] `/certs/client` volume lifecycle, quyền đọc và rotation được quản lý.
- [ ] Health/readiness của DinD daemon được chờ và kiểm tra trước build.
- [ ] Storage driver/cgroups/memory/disk/MTU/iptables phù hợp host.
- [ ] Data-root/caches của DinD không được chia sẻ writable giữa nhiều daemons độc lập.
- [ ] Port publishing/nested networking có thiết kế cho integration tests.
- [ ] Có cleanup cho DinD container/volume và không để lại TLS private keys.

### Với mọi mô hình

- [ ] Mỗi pipeline ghi rõ nguồn source commit, Dockerfile, lockfile và builder.
- [ ] Không đưa secret qua `--build-arg`, Dockerfile `ENV` hoặc CI logs.
- [ ] BuildKit secret/SSH mounts chỉ cấp đúng trusted build steps.
- [ ] Registry/remote cache phân tách namespaces theo mức trust, có ACL/retention.
- [ ] Artifact được kiểm tra SBOM/vulnerabilities, signed/provenance theo policy.
- [ ] Chỉ promote/push image digest đã được kiểm thử.
- [ ] Build identity tách khỏi production deployment identity.
- [ ] Không dựa vào local image store để làm nguồn phát hành duy nhất.
- [ ] Integration tests dùng môi trường riêng, không dùng production Docker Engine.
- [ ] Logs, Docker inspect và daemon info được chia sẻ ở mức tối thiểu cần thiết.
- [ ] Có monitoring disk/inodes/cache, builder resource limits và alerts.
- [ ] Có cách revoke/rotate khi credentials hoặc CI runner bị compromise.
- [ ] Đã diễn tập hỏng DinD/host runner và khôi phục artifact bằng registry.

## 22. Câu hỏi tự kiểm tra

1. **Docker CLI có tự tạo container khi không có daemon không?** Không; cần Docker Engine/API backend.
2. **Vì sao CI job container có lệnh `docker` vẫn báo Cannot connect?** Thiếu/sai daemon endpoint, socket permission, service readiness hoặc TLS.
3. **Host socket binding là gì?** Gắn socket Docker daemon host vào CI job container để client điều khiển host Engine.
4. **DooD khác DinD ở đâu?** DooD dùng daemon bên ngoài job trên host; DinD có daemon mới trong container.
5. **Containers do job host-socket tạo là nested containers trong job không?** Không; chúng là containers do host Engine quản lý, thường là siblings.
6. **Kết thúc CI job có tự xóa containers do host daemon tạo không?** Không tự động.
7. **Mount socket `:ro` có giới hạn API thành read-only không?** Không.
8. **Vì sao quyền docker group trên rootful host nhạy cảm?** Nó có thể cho phép hành động Engine API gần tương đương quyền quản trị host.
9. **DinD có image store chung với host không?** Không mặc định; inner daemon có state riêng.
10. **DinD có an toàn trước attacker-controlled PR vì tách image store không?** Không; rootful privileged DinD vẫn có rủi ro host/kernel lớn.
11. **Rootful DinD thường cần quyền gì?** Privileged container hoặc khả năng kernel/cgroups/storage đặc biệt theo triển khai.
12. **Có thể cài chỉ Docker CLI trong CI job host-socket không?** Có; daemon đang ở host.
13. **`DOCKER_HOST` dùng để làm gì?** Chọn daemon endpoint mà Docker CLI kết nối.
14. **`tcp://docker:2376` mặc định là server công khai không?** Không; hostname `docker` thường là service alias trong network CI.
15. **Vì sao không dùng 2375 không TLS trên network untrusted?** Ai truy cập API không bảo vệ có thể điều khiển daemon.
16. **`DOCKER_TLS_CERTDIR` có tự bật TLS cho mọi custom daemon không?** Không; phụ thuộc image/entrypoint và daemon config.
17. **`DOCKER_TLS_VERIFY=1` hỗ trợ điều gì?** Bắt Docker CLI xác minh kết nối TLS với certificates tương ứng.
18. **Client certificate trong DinD có cần bảo vệ không?** Có, đó là credential có thể cấp quyền tới inner daemon.
19. **Dockerfile `COPY` lấy file từ đâu?** Build context theo builder/source đã khai báo.
20. **Docker `run -v /workspace:/app` tìm `/workspace` ở đâu?** Trên filesystem của daemon đang được CLI điều khiển.
21. **Trong host-socket job, đường dẫn `/workspace` của CI container có tự tồn tại trên host daemon không?** Không.
22. **Trong DinD, volume tên `data` có phải volume `data` của host không?** Không; chúng thuộc hai daemons khác nhau.
23. **Tại sao `localhost` trong job không luôn truy cập được app do DinD tạo?** Network namespaces và nested port forwarding khác nhau.
24. **Nếu job DinD kết thúc thì build cache có còn không?** Tùy data-root/volume và runner cleanup policy; thường ephemeral nếu không thiết kế cache.
25. **Giải pháp cache xuyên jobs nào không cần share raw Docker data-root?** BuildKit registry/remote cache có ACL và retention.
26. **`docker buildx` có tự khiến raw host socket an toàn hơn không?** Không; job vẫn giữ quyền API tương ứng.
27. **`--load` có đẩy image lên production registry không?** Không; nó nạp image vào image store theo builder/driver hỗ trợ.
28. **`--push` có tự deploy production không?** Không; chỉ xuất artifact tới registry theo cấu hình.
29. **Tại sao cần image digest trong release record?** Xác định artifact bất biến đã test/scan/approved.
30. **Untrusted PR có nên dùng raw host socket runner đa tenant không?** Không.
31. **Untrusted PR có nên dùng privileged DinD trên cùng host có production secrets không?** Không.
32. **Nếu GitLab CI dùng Docker executor, các settings quan trọng nằm ở đâu ngoài `.gitlab-ci.yml`?** Runner `config.toml`, privilege, volume sharing, network và executor policy.
33. **Có nên gắn host socket đồng thời với DinD service để “dự phòng” không?** Không mặc định; dễ trỏ nhầm daemon và mở rộng quyền.
34. **`docker info .DockerRootDir` của host và DinD đều là `/var/lib/docker`, có nghĩa store là một không?** Không, path giống tên nhưng filesystem namespaces khác nhau.
35. **Vì sao không share writable `/var/lib/docker` giữa các DinD daemons?** Rủi ro metadata/storage corruption, concurrency và leak giữa jobs.
36. **BuildKit rootless có nghĩa build scripts không thể chạy mã độc không?** Không; vẫn phải đánh giá source, network, secrets và sandbox.
37. **Remote Docker Engine khác remote BuildKit-only builder thế nào?** Một bên có thể cấp full Engine API, bên kia có thể giới hạn ở build API theo triển khai.
38. **DinD TLS có bù đắp hoàn toàn rủi ro privileged không?** Không; TLS bảo vệ transport/authentication, không thay kernel isolation.
39. **Khi Docker push lỗi permission, có nên cấp cloud admin token cho build job?** Không; sửa đúng registry repository scope và credentials.
40. **Đo hiệu năng host socket vs DinD nên xét gì?** Cache, storage driver, network, resource contention, startup overhead và trust boundary.
41. **Khi nào chọn ephemeral VM/microVM builder?** Khi cần isolation mạnh hơn giữa untrusted builds và host, theo hạ tầng/policy.
42. **Vì sao không lưu production credentials vào image hoặc Docker build args?** Image/history/provenance/logs/cache có thể làm lộ secret.
43. **Build Dockerfile từ PR chưa tin cậy có thể dùng BuildKit secret mount production không?** Không; script được cấp mount có thể đọc/exfiltrate.
44. **Điều đầu tiên khi `docker compose up` tạo resources trên host lạ là gì?** Kiểm tra Docker endpoint/context và dừng hành động phá hủy.
45. **Dọn một job CI có nên `docker system prune -a --volumes` không?** Không trên host dùng chung; dọn theo owner và phạm vi đã kiểm chứng.
46. **Vì sao cần giới hạn 2376/TLS certs cho đúng job?** Tránh job/container không được phép điều khiển inner Docker daemon.
47. **Một job cần image build và push có nhất thiết được cấp toàn Docker host API không?** Không; có thể dùng builder chuyên dụng chỉ cấp chức năng phù hợp.
48. **Thông điệp chính của bài là gì?** **Mô hình socket sử dụng host daemon và cấp quyền rất mạnh; DinD dùng daemon riêng nhưng thường đặc quyền. Hãy chọn theo trust boundary và quy trình quản lý artifact, không chỉ lệnh build chạy được.**

**Ghi nhớ:** Cài Docker CLI trong CI container chưa đủ để build image: phải biết **nó đang kết nối với daemon nào**. **Gắn `/var/run/docker.sock`** là dùng **host Docker Engine**, tận dụng cache nhưng trao quyền API có thể ảnh hưởng toàn runner host; `:ro` không làm API an toàn. **Docker-in-Docker** tạo **daemon riêng**, thường được CI job truy cập bằng `DOCKER_HOST=tcp://docker:2376` và mutual TLS, có image store/cache riêng nhưng rootful DinD thường dùng **privileged container**, không phải sandbox tuyệt đối. Dù dùng cách nào, hãy **tách trusted/untrusted jobs, quản trị secrets/registry/cache, tránh đường dẫn bind mount sai daemon, đẩy artifact theo digest và deploy bằng quyền riêng**. Mục tiêu của CI/CD không chỉ là lệnh `docker build` chạy thành công, mà là **build có thể tái lập, phát hành an toàn và không trao quyền quá rộng cho code không tin cậy**.


