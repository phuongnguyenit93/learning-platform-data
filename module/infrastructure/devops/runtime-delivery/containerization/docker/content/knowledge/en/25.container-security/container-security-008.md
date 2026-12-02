# Docker socket và khả năng điều khiển máy chủ từ container

## Mục tiêu và bối cảnh

Trong chương **Bảo mật container** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, chúng ta quan tâm đến việc ứng dụng được đóng gói thành image, chạy trong container, sử dụng mạng và volume một cách an toàn. Namespaces, cgroups, capabilities, seccomp và các chính sách filesystem có thể giảm quyền của **tiến trình bên trong container**. Tuy nhiên, các cơ chế đó không bảo vệ được máy chủ nếu một container đã được trao **quyền điều khiển Docker Engine** qua Docker socket mà không có kiểm soát phù hợp.

**Docker socket** thường là endpoint Unix domain socket `/var/run/docker.sock` của Docker Engine trên Linux. Docker CLI, Compose, dashboard và nhiều công cụ vận hành gửi lệnh tới **Docker daemon (`dockerd`)** qua Docker Engine API. Một tiến trình có thể kết nối đến socket và được daemon chấp nhận sẽ có khả năng yêu cầu những hành động mà daemon được phép thực hiện: liệt kê hoặc tạo container, điều chỉnh mount, network, volume, image hay công việc quản trị khác. Với **daemon rootful**, quyền điều khiển rộng này có thể dẫn đến **quyền tương đương root trên Docker host**.

Vì vậy, câu hỏi cốt lõi không phải “container đã chạy non-root chưa?”, mà là: **“tiến trình này có được gọi API của một daemon đặc quyền không, API cho phép những hành động nào và ai kiểm soát các yêu cầu?”**

### Kết quả học tập

Sau bài này, bạn có thể:

1. Vẽ được đường đi **Docker client → Docker API endpoint → Docker daemon → tài nguyên trên host**, khác biệt với ứng dụng bình thường chỉ dùng container network.
2. Hiểu Unix socket là **kênh điều khiển**, không chỉ là một file chứa dữ liệu có thể đọc bằng `cat`.
3. Phân tích vì sao cấp socket cho container trên **rootful Docker Engine** có thể làm mất ranh giới bảo mật container–host.
4. Giải thích được vì sao `-v /var/run/docker.sock:/var/run/docker.sock:ro`, `read_only: true`, `USER non-root` hoặc `no-new-privileges` **không tự giới hạn quyền API** khi tiến trình vẫn kết nối được với daemon.
5. Phân biệt Docker socket local, Docker API TCP, context SSH/TLS, quyền nhóm `docker`, rootless Docker và `userns-remap`.
6. Nhận diện những trường hợp hay lộ socket: CI runner, build agent, automation, dashboard, reverse proxy discovery, monitoring, backup sidecar hoặc web endpoint cho phép tạo container.
7. Đề xuất cách vận hành an toàn hơn: **không mount socket**, tách daemon/runner, cho phép thao tác qua service chuyên trách có chính sách, giới hạn API, dùng identity/authorization, audit và bảo vệ credentials.
8. Thực hiện các phép **kiểm tra chỉ đọc trên host**, kiểm toán Compose file và thử một mô phỏng API authorization mà không chạm tới daemon thật.
9. Xây dựng checklist phát hiện, giám sát và ứng phó khi một container hoặc CI job đáng ngờ từng được cấp Docker socket.

> **Luận điểm chính:** Containerization không phải ranh giới bảo vệ host khi ứng dụng trong container được cấp quyền điều khiển rootful Docker daemon. Bind-mount socket là **ủy quyền API đặc quyền**, không phải chỉ “đọc một file”; mount socket `:ro` không làm Docker Engine API chỉ đọc.

## 1. Docker Engine là mô hình client–server

Docker CLI không tự trực tiếp thực thi tất cả thao tác container ở kernel. Nó thường gửi API requests tới một Docker daemon có trách nhiệm quản lý images, containers, volumes, networks, builds và runtime. Compose cũng dùng Docker Engine API thông qua client/backend.

```mermaid
flowchart LR
  ADMIN["Người dùng / CI / ứng dụng"] --> CLI["Docker CLI / Compose / SDK"]
  CLI -->|"HTTP API qua Unix socket<br/>hoặc SSH / HTTPS"| DAEMON["Docker daemon: dockerd"]
  DAEMON --> RT["containerd / OCI runtime"]
  RT --> NS["Container processes<br/>namespaces + cgroups"]
  DAEMON --> FS["Host storage<br/>volumes + bind mounts"]
  DAEMON --> NET["Host networking<br/>bridges + port forwarding"]
```

### 1.1. Ba thành phần cần phân biệt

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| **Docker client** | `docker ps`, `docker compose up`, SDK dùng API | Đề nghị thao tác |
| **API endpoint** | Unix socket `unix:///var/run/docker.sock`, SSH endpoint hoặc HTTPS endpoint | Kênh gửi yêu cầu |
| **Docker daemon** | `dockerd` rootful hoặc rootless trên Docker host | Kiểm tra/xử lý yêu cầu và điều khiển tài nguyên |

Docker client **không cần** chạy cùng namespace hoặc thậm chí trên cùng máy với daemon. Nếu CLI ở laptop trỏ tới một Docker context remote, tác động của câu lệnh xảy ra trên **host daemon ở xa**, không phải laptop. Khi một container được cấp socket của daemon host, tiến trình bên trong container trở thành **một Docker API client khác**.

### 1.2. Unix domain socket không phải tập tin cấu hình

Trên nhiều Linux rootful installations, socket xuất hiện tại:

```text
/var/run/docker.sock
```

`/var/run` có thể là liên kết tới `/run`; đường dẫn thực tế còn phụ thuộc OS, Docker Desktop, rootless mode và daemon config. Unix domain socket là một đối tượng giao tiếp IPC trên filesystem, có quyền/owner để kiểm soát **ai được kết nối**. Nó không chứa danh sách container hoặc database theo kiểu file thường có thể mở rồi đọc từng dòng.

Sau khi một client **kết nối thành công**, nó có thể gửi các HTTP requests của Docker Engine API. Một Unix socket có thể chuyên chở cả các yêu cầu xem thông tin **và** thay đổi trạng thái daemon. Chính **API authorization** và quyền của daemon quyết định tác động, không phải tên file kết thúc bằng `.sock`.

```text
Client                             Docker daemon
   |                                      |
   |  CONNECT Unix socket                 |
   |------------------------------------->|
   |  GET /... (quan sát)                  |
   |------------------------------------->|
   |  HTTP response                       |
   |<-------------------------------------|
   |  POST /... (thay đổi trạng thái)      |
   |------------------------------------->|
   |  API xử lý theo quyền daemon          |
   |<-------------------------------------|
```

Các đường dẫn API ở sơ đồ được cố ý ẩn vì đây là **sơ đồ quyền hạn**, không phải hướng dẫn yêu cầu thao tác đặc quyền trên host thật. Có quyền mở socket đồng nghĩa cần đánh giá **toàn bộ bề mặt API** mà client có thể gửi tới.

### 1.3. Socket và container namespace là hai lớp khác nhau

Container thông thường không tự có đường truy cập socket host. Một Docker service chỉ cần gọi API nghiệp vụ qua HTTP hoặc truy cập volume đã cấp **không cần** Docker socket. Chỉ khi người vận hành cố ý mount socket, cấp credentials tới daemon từ xa hoặc cho workload một đường truy cập tương đương thì ứng dụng mới có quyền điều khiển Engine.

Đây là ranh giới **data plane** và **control plane**:

- **Data plane:** nhận request, truy vấn database, đọc/ghi file được cấp, xử lý công việc ứng dụng.
- **Control plane:** tạo/khởi động/dừng/reconfigure containers, mount host paths, quản lý images, networks, volumes và tài nguyên hạ tầng.

Không cho ứng dụng xử lý request không tin cậy truy cập control plane chỉ vì tác giả ứng dụng muốn gọi `docker ps` hoặc tự khởi tạo worker.

## 2. Vì sao Docker socket đặc biệt nguy hiểm với rootful daemon?

Docker Engine truyền thống thường chạy daemon với quyền cao trên host để quản lý containers, filesystems và host networking. Docker Documentation cảnh báo chỉ nên cho **người dùng đáng tin cậy** điều khiển daemon vì các tính năng mạnh như **bind mount host directories** có thể trao quyền truy cập file trên host.

### 2.1. Nền tảng suy luận về rủi ro

Một luồng kiểm soát có thể như sau:

```mermaid
flowchart TD
  A["Ứng dụng / dependency bị xâm nhập<br/>bên trong container"] --> B{"Có kết nối được<br/>Docker daemon API?"}
  B -- "Không" --> C["Kẻ tấn công còn bị giới hạn<br/>bởi isolation và quyền workload"]
  B -- "Có, quyền API rộng" --> D["Ra yêu cầu quản lý container / mounts"]
  D --> E["Docker daemon rootful<br/>thực thi thao tác đặc quyền"]
  E --> F["Có thể ảnh hưởng host, files,<br/>network, volumes và containers khác"]
```

Một tiền đề quan trọng: **tiến trình phải có quyền kết nối socket và API requests phải được cho phép**. Chỉ thấy file socket trong container chưa đủ để khẳng định tiến trình user thực tế có thể dùng; phải xem permissions, UID/GID, Unix socket ACL và authorization. Nhưng **nếu client điều khiển được rootful daemon không hạn chế**, hậu quả có thể vượt xa namespace của container ban đầu.

### 2.2. Các loại tác động có thể phát sinh

| Quyền API được cấp | Tác động tiềm tàng |
| --- | --- |
| Liệt kê và inspect containers | Lộ topology, image versions, environment/labels, mounts, internal endpoints |
| Đọc logs của containers | Lộ thông tin nghiệp vụ hoặc secrets bị ứng dụng ghi nhầm vào logs |
| Tạo/khởi chạy containers | Thay đổi workloads và cấu hình thực thi trên Docker host |
| Chỉ định host bind mounts | Yêu cầu daemon expose những host paths mà container ban đầu không được mount |
| Thao tác với volumes | Truy cập, làm thay đổi hoặc phá hủy dữ liệu khác trong phạm vi daemon |
| Quản lý networks/ports | Thay đổi đường kết nối, published ports và khả năng tiếp cận services |
| Quản lý images/builds | Thay thế artifact hoặc tạo mã thực thi mới trong workloads |
| Dừng/xóa containers | Gây gián đoạn dịch vụ và mất trạng thái không bền vững |

Đây là **mô hình hậu quả để đánh giá rủi ro**, không phải các bước thực hành. Không cần chứng minh bằng việc tạo container đặc quyền hay mount root filesystem của host; tài liệu Docker đã chỉ rõ đây là quyền rất cao cần bảo vệ.

### 2.3. Khác với lỗi container escape truyền thống

Trong nhiều vụ container escape, kẻ tấn công cần khai thác lỗi kernel/runtime hoặc sai cấu hình namespace để vượt ranh giới. Với socket đã được cấp và không có API authorization đủ hẹp, kẻ tấn công **không cần** khai thác lỗ hổng kernel; ứng dụng đã được ủy quyền hợp lệ để yêu cầu daemon thực hiện tác vụ mạnh.

Như vậy đây là **rủi ro ủy quyền control-plane**, không nhất thiết là lỗi của Docker isolation. Việc cập nhật kernel/seccomp vẫn cần thiết, nhưng **không khắc phục sự cố cấp socket quá rộng**.

### 2.4. Vì sao có thể nói “root-equivalent”?

Trên một **rootful Docker Engine không bị giới hạn đáng kể bởi policy bổ sung**, quyền API đầy đủ thường cho phép người điều khiển yêu cầu daemon tạo workload với những quyền/mount mà một container thường không có. Daemon quản lý host filesystems và các containers khác; điều đó có thể mang lại tác động tương đương quyền quản trị host.

Đây là **mô tả phạm vi đặc quyền**, không phải cam kết cùng một kết quả trên mọi nền tảng: rootless Docker, Docker Desktop VM, authorization plugins, user namespace policy, OS security modules và môi trường được quản trị riêng có thể làm thay đổi giới hạn. Nhưng **không nên lấy một giới hạn môi trường đặc thù để coi raw socket trên rootful production host là an toàn**.

## 3. Mount `/var/run/docker.sock` vào container thay đổi trust boundary

Một service trong Compose có thể được cấu hình:

```yaml
# ANTI-PATTERN: chỉ dùng để nhận diện rủi ro, KHÔNG chạy file này.
services:
  dashboard:
    image: example/dashboard:1.0
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
```

**Đây không phải Compose file được phép triển khai**: image placeholder, và mount socket cấp quyền rộng cho service. Trong một dự án thật, cấu hình tương đương có thể xuất hiện ở monitoring dashboard, container-management UI, auto-updater, build agent hoặc service tự khởi chạy job.

### 3.1. Mount socket khác với bind mount dữ liệu thường

Bind mount một file cấu hình `./config.yaml:/app/config.yaml:ro` chủ yếu cho phép process **đọc nội dung file đó**. Nhưng mount **socket** cho process **kết nối đến một server khác**. Một khi kết nối được, các HTTP requests đi qua socket có thể thực hiện những thao tác được server/daemon cho phép.

```text
File thường bind-ro:
   container --read()--> bytes của file

Docker socket bind-ro:
   container --connect()--> HTTP request --> Docker daemon
                                     │
                                     └--> thao tác trên Docker host
```

Mount flags điều chỉnh khả năng thay đổi mount/file theo filesystem semantics, **không diễn giải Docker Engine API** để loại các HTTP methods thay đổi trạng thái.

### 3.2. `:ro` KHÔNG biến Docker API thành read-only

Ví dụ cấu hình dễ gây hiểu nhầm:

```yaml
# VẪN RỦI RO CAO — chỉ để phân tích, KHÔNG khởi chạy.
services:
  monitoring:
    image: example/monitor:1.0
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
```

Hậu tố `:ro` làm **bind mount read-only** theo lớp filesystem. Tuy nhiên, đối tượng được mount là **Unix socket**, và tiến trình có khả năng kết nối vẫn có thể gửi Docker API requests để tạo/sửa/xóa các objects nếu daemon không có chính sách authorization hạn chế. Vì vậy:

> **Filesystem read-only ≠ Docker API read-only.**

Để có **quyền API chỉ đọc**, phải có một điểm enforcement thật sự phân biệt routes/methods/resources, ví dụ một gateway/proxy được thiết kế và kiểm thử chặt chẽ hoặc Docker authorization mechanism phù hợp. Thậm chí “chỉ đọc API” vẫn có thể **lộ dữ liệu nhạy cảm** từ metadata/logs, nên read-only không đồng nghĩa zero risk.

### 3.3. `read_only: true` không giải quyết rủi ro socket

```yaml
# CHỈ phân tích — chưa an toàn khi vẫn mount raw socket.
services:
  monitor:
    image: example/monitor:1.0
    read_only: true
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
```

`read_only: true` giảm khả năng ghi lên **root filesystem của chính container**; `cap_drop: ALL` giảm Linux capabilities của process; `no-new-privileges` giảm một số con đường process nâng quyền. Những biện pháp đó hữu ích **cho container thông thường**, nhưng chúng **không tự thu hẹp quyền quản trị của daemon** sau khi client đã kết nối socket.

Nếu một tiến trình non-root **không có quyền mở socket** thì nó có thể không gọi được API. Đó là một giới hạn có thật; nhưng nếu bạn thay đổi group/ACL hoặc chuyển sang UID được quyền, vấn đề ủy quyền rộng lại xuất hiện. **Không hạ thấp mức độ rủi ro của thiết kế chỉ vì trong một phép thử một user tình cờ nhận `Permission denied`.**

### 3.4. Cài hoặc không cài Docker CLI trong image

Container **không bắt buộc** có binary `docker` để truy cập Docker Engine API. Một HTTP client hoặc thư viện có khả năng nói chuyện qua Unix domain socket và được phép kết nối có thể là một Docker API client. Ngược lại, việc `docker` CLI có trong image **không tự cấp quyền daemon** nếu socket/context/credentials không được cung cấp.

Do đó cách phòng vệ “xóa Docker CLI khỏi container” có thể giảm công cụ tiện dụng sẵn có, nhưng **không phải security boundary** nếu socket vẫn accessible.

### 3.5. Cần rà soát cả socket dưới đường dẫn khác

Không phải mọi exposure đều viết đúng:

```yaml
volumes:
  - /var/run/docker.sock:/var/run/docker.sock
```

Một số cấu hình có thể đặt target khác:

```yaml
# ANTI-PATTERN phân tích: Docker API vẫn là cùng raw socket.
volumes:
  - type: bind
    source: /var/run/docker.sock
    target: /tmp/engine-control.sock
    read_only: true
```

Hãy kiểm tra **source mount trên host**, không chỉ tìm chuỗi `/var/run/docker.sock` ở target. Một container có thể dùng Unix socket qua `DOCKER_HOST=unix:///tmp/engine-control.sock`; quyền API không thay đổi vì tên socket ở container khác đi.

### 3.6. Một số tính năng cấp API socket gián tiếp

Compose Specification có thể cung cấp tính năng/nền tảng cho phép một service **sử dụng container engine API socket** theo cách không cần khai báo `volumes` raw socket truyền thống (ví dụ `use_api_socket` ở những triển khai hỗ trợ). Cần kiểm toán các flags và **quyền thực sự được cấp**, không chỉ grep `volumes`.

Nếu một phần mềm nói “cần Docker socket để pull image” hoặc “để xem container status”, hãy làm rõ nó thực sự cần **API operations nào**, trên daemon nào và có lựa chọn delegation **ít quyền hơn** không.

## 4. Quyền người dùng, nhóm `docker` và các lớp môi trường

### 4.1. Owner và Unix group permissions

Trên nhiều Linux Docker Engine rootful installations, socket thuộc root và nhóm đặc biệt `docker`, với quyền cho phép thành viên nhóm kết nối. Điều này có nghĩa **nhóm `docker` là một nhóm có đặc quyền cao**, thường được Docker Documentation xem là trao quyền gần tương đương root khi daemon rootful nhận lệnh quản trị.

Ví dụ kiểm tra metadata, **chỉ đọc**:

```bash
# Linux host, không phải trong container:
ls -l /var/run/docker.sock
stat -Lc 'type=%F owner=%U group=%G mode=%a' /var/run/docker.sock
id
id -nG
```

Lệnh chỉ minh họa cho một Linux host có socket tại path nêu trên. Kết quả có thể khác trên rootless Docker, Desktop, môi trường đã cấu hình ACL hay khi Docker daemon chưa chạy. Không đưa số mode cụ thể làm một “giá trị đúng” bất biến cho mọi hệ thống.

### 4.2. Không thêm user vào nhóm `docker` tùy tiện

Việc cho một user hoặc một service account vào nhóm `docker` có thể cho các process chạy dưới danh tính đó quyền thao tác với daemon rootful. Đó không phải “chỉ bỏ yêu cầu nhập `sudo`”, mà là **quyết định cấp đặc quyền quản trị**.

Đặc biệt:

- Không thêm user chạy web server nhận input bên ngoài vào `docker` group để tiện khởi chạy job.
- Không cho CI runner nhận code pull request không tin cậy quyền truy cập daemon dùng chung với production.
- Không đổi permission socket thành `0666` hoặc tạo ACL world-writable để vượt qua `Permission denied`.
- Không truyền Docker socket vào một container **chỉ** vì ứng dụng cần xem tên/version của service khác; dùng API nghiệp vụ hoặc metadata được cấp riêng.

Docker Documentation có các hướng dẫn chạy Docker CLI với non-root user và phương án rootless. Cần phân biệt **non-root Docker client đang điều khiển rootful daemon** với **rootless daemon thực sự**.

### 4.3. `USER 10001` không bảo vệ nếu user đó vẫn mở được socket

```dockerfile
# Pattern tốt cho một ứng dụng bình thường:
USER 10001:10001
```

`USER` giảm quyền process trong container theo nhiều hoạt động hệ điều hành. Nhưng nếu người vận hành đồng thời cấu hình UID/GID/ACL cho user này mở được Docker socket rootful, process lại có một đường **ủy quyền quyền quản trị của daemon**. Cần xem cả quyền của client **và** quyền của server.

Ngược lại, nếu user không được phép connect và file socket bị chặn bởi permission policy, đây có thể là một kiểm soát có hiệu lực — **đừng phá bỏ** nó bằng cách đổi group, `chmod 666` hoặc thêm quyền root.

### 4.4. Rootless Docker: giảm phạm vi, không xóa rủi ro

Trong **rootless mode**, Docker daemon và containers chạy dưới một danh tính không phải root trong host user namespace. Socket thường nằm ở:

```text
$XDG_RUNTIME_DIR/docker.sock
# Ví dụ điển hình: /run/user/<UID>/docker.sock
```

Kẻ điều khiển rootless daemon thường bị giới hạn hơn so với rootful daemon về quyền host. Tuy nhiên, client có toàn quyền API vẫn có thể quản lý các containers/data/resources **thuộc quyền daemon/user đó**, đọc những files mà user có quyền, ảnh hưởng đến workloads của người đó hoặc làm gián đoạn dịch vụ. Rootless **không biến socket thành một endpoint public được phép cho mọi container**.

**Rootless Docker khác `userns-remap`:** Với `userns-remap`, containers có thể remap UID 0 sang UID host ít quyền, nhưng **Docker daemon vẫn chạy root**. Nó không tự làm một raw rootful Docker socket trở nên vô hại. Hãy kiểm tra **đúng daemon/context** trước khi nói kết quả bảo vệ.

### 4.5. Docker Desktop và Windows containers

Trên Docker Desktop cho Windows/macOS, Docker Engine Linux thường chạy trong VM và cơ chế kết nối socket có lớp forwarding/vận hành riêng. Một số đường dẫn socket trên host có thể không trực tiếp là Unix socket rootful của Linux host theo nghĩa native. Quyền kiểm soát **Docker Desktop VM, containers, host file shares, credentials và các tích hợp khác** vẫn nhạy cảm.

Windows containers có thể dùng **named pipe** hoặc cơ chế API endpoint khác, không nên sao chép nguyên câu lệnh Linux `/var/run/docker.sock` sang Windows rồi coi đó là chuẩn. Cần đánh giá cả host OS, Desktop/daemon backend, ACL của named pipe, file sharing và quyền của user đang điều khiển Docker.

## 5. Các tình huống thực tế dễ cấp quyền Docker socket quá rộng

Một số công cụ có nhu cầu chính đáng về metadata Docker hoặc khả năng quản lý containers. Nhưng **nhu cầu thao tác một phần** không đồng nghĩa cần cấp **toàn bộ** quyền điều khiển daemon.

### 5.1. Monitoring và container discovery

Ví dụ một dashboard muốn liệt kê container names, trạng thái `running/healthy`, published ports hoặc Docker labels để hiển thị. Nếu mount raw Docker socket vào dashboard, một lỗi remote code execution trong web UI hoặc một dependency độc hại có thể khiến service đó trở thành **Docker API client đặc quyền**.

Các hướng thay thế:

- Dùng **metrics exporter/daemon metrics endpoint** giới hạn phạm vi, không cung cấp control-plane write API.
- Cấp metadata qua một **collector/gateway riêng** có output schema và ACL rõ ràng.
- Dùng **socket proxy** được thiết kế/test thực sự hạn chế routes/methods và chặn các operations nhạy cảm; không coi việc chỉ thêm `:ro` là một proxy.
- Tách host/daemon xử lý workload không tin cậy khỏi daemon production.

Ngay cả API GET chỉ đọc cũng có thể lộ environment variables, mount paths, container image references và logs; cần phân quyền **cả dữ liệu quan sát**.

### 5.2. Reverse proxy tự phát hiện containers

Một reverse proxy có thể đọc Docker labels để tự tạo routes. Nếu proxy phục vụ Internet vừa được mount raw socket, lỗ hổng trong edge component có thể kéo theo quyền quản trị Docker host.

Hãy cân nhắc tách:

```text
Docker metadata collector (đặc quyền hạn chế)
        ↓ chỉ publish route config đã kiểm tra
Reverse proxy nhận Internet (không có Docker socket)
        ↓ HTTP/TLS theo network policy
Ứng dụng backend
```

Nếu sản phẩm bắt buộc cần socket, đánh giá chính sách API proxy/authorization, image provenance, plugin support, đường tương tác Internet và có phương án cô lập host/VM. Không nên mặc định đưa cùng socket cho **mọi reverse-proxy replica**.

### 5.3. CI/CD runner và build agent

Một CI runner thực thi mã từ pull request có thể đọc source không tin cậy, chạy scripts trong build steps và sử dụng Docker CLI. Nếu runner được cấp host Docker socket của một daemon có chứa production containers, **ranh giới từ untrusted code sang host control plane bị thu hẹp nghiêm trọng**.

Thay thế thường được xem xét:

- **Ephemeral runner/VM** dành riêng cho từng job hoặc một nhóm jobs cùng mức tin cậy, hủy sau khi hoàn tất.
- **Isolated Docker Engine** chỉ chứa tài nguyên CI, không chứa production secrets, không chung daemon/host mounts.
- **Rootless build tool/BuildKit worker** với quyền hạn phù hợp và build secret scopes giới hạn.
- Remote BuildKit/builder service có policy, authentication, logging và network egress hạn chế.
- Không đưa raw production Docker API credentials vào pull request workflows.

**Docker-in-Docker (DinD)** có thể là một môi trường Docker Engine khác để build/test, nhưng nó **không tự đồng nghĩa an toàn**. Nếu DinD dùng `--privileged`, chia sẻ host paths hoặc chạy trên một runner không cô lập, vẫn có rủi ro kernel/host; đánh giá theo runtime, user namespace, isolation và secret handling thực tế.

### 5.4. Ứng dụng web “tạo container theo yêu cầu”

Một dịch vụ muốn cung cấp API tạo worker containers theo yêu cầu người dùng. Nếu endpoint đó nhận gần như nguyên mẫu cấu hình Docker từ client và chuyển tiếp tới rootful daemon, client có thể chọn những trường mà họ **không đáng được phép quyết định** (mount source, network, image, user, privileged flags, entrypoint, resource limits).

Mẫu phòng vệ:

1. **Authentication và authorization ở cấp nghiệp vụ**: user nào được yêu cầu loại job nào?
2. **Server-side templates/allowlist**: image digest, command, mounts, network, secrets, CPU/memory đều do trusted scheduler quyết định.
3. **Không nhận raw Docker API request hoặc tùy chọn arbitrary bind mount** từ user.
4. **Quotas và timeouts**: số job, network egress, disk, CPU và logs.
5. **Quyền điều khiển daemon độc lập**: scheduler chạy trên host/VM bị cô lập, không cùng production control plane nếu có thể.
6. **Audit**: ghi lại request ID, user identity, approved job spec và các thao tác đã được phép.

API ứng dụng của bạn không được vô tình trở thành **cổng chuyển tiếp đặc quyền không xác thực** tới Docker daemon.

### 5.5. Sidecar/backup/auto-updater

Backup tool cần copy dữ liệu từ một volume **không nhất thiết** phải được cấp toàn bộ Docker API. Có thể dùng:

- Backup agent được cấp **read-only access tới đúng volume**, snapshot/database-aware backup phù hợp.
- Docker host-level service do administrator quản lý, không mount socket vào workload nghiệp vụ.
- Một job có identity/capabilities giới hạn trong isolated runner để lấy dữ liệu đã được phép.

Auto-updater có thể cần pull image và restart/recreate containers. Đây là quyền **thay đổi production workloads**, nên cần release approvals, signature/provenance verification, rollback và audit; không để một service public hoặc image không tin cậy nắm quyền đó chỉ vì “tự cập nhật”.

### 5.6. Một Compose file không tin cậy cũng là nguồn rủi ro

Compose file có thể khai báo host bind mounts, Docker socket, privileged containers, host network, extra capabilities, external secrets/network và build contexts. **Xem việc chạy một Compose file như chạy mã có quyền**, không chỉ đọc dữ liệu YAML.

Người vận hành cần review `compose.yaml`, các override files, `include`/`extends` và các biến nội suy trước `up`. Một file `compose.yaml` đến từ repository không tin cậy có thể yêu cầu những quyền daemon mà người chạy CLI không mong muốn.

```yaml
# ĐOẠN CẦN CHẶN trong code review; KHÔNG triển khai.
services:
  service:
    image: example/untrusted:1.0
    volumes:
      - /var/run/docker.sock:/engine-control.sock:ro
```

Không vì file thuộc repository “không có code” mà coi `docker compose up` là thao tác an toàn.

## 6. Docker API qua TCP, SSH và TLS: đường truy cập khác, quyền vẫn mạnh

Docker daemon thường cung cấp **Unix socket local**; cũng có thể được cấu hình để các clients truy cập qua SSH hoặc HTTPS/TLS. Đây là thay đổi **đường truyền và danh tính client**, không mặc nhiên thu nhỏ nhóm API operations mà client được phép thực hiện.

### 6.1. TCP API không được xác thực/mã hóa là rủi ro nghiêm trọng

Trong các môi trường Docker cũ, cấu hình TCP endpoint không dùng TLS (thường được gắn với cổng 2375) là một lỗi cấu hình cực kỳ nguy hiểm: network client có thể gọi trực tiếp API điều khiển daemon. Các phiên bản Docker Engine hiện đại có thể cảnh báo, hạn chế hoặc từ chối cấu hình này tùy release/policy. **Không** mở Docker daemon API HTTP plaintext trên `0.0.0.0` hoặc publish endpoint đó qua ingress.

Nếu một daemon expose TCP endpoint nhưng không có authentication và network isolation đủ chặt, đó là **exposure của control plane**, không phải một service HTTP bình thường. Firewall một lớp không tự thay thế TLS/mTLS, identity và API authorization.

### 6.2. Dùng SSH context cho operator có quyền

Docker CLI hỗ trợ context trỏ tới Docker daemon ở host khác qua SSH. Về nguyên tắc:

```text
Trusted operator Docker CLI
        │
        └── SSH authenticated connection
                │
                └── Docker daemon trên remote host
```

SSH giúp bảo vệ kết nối truyền và xác thực host/user theo chính sách SSH. Nhưng **remote SSH user vẫn phải có quyền Docker socket ở host kia**, và quyền này có thể tương đương quyền quản trị daemon/host rootful.

Đừng đưa SSH private key có quyền Docker production vào container public hoặc CI job chạy code không tin cậy. Khi cần remote context, giữ authentication material ở trusted operator/runner và dùng least privilege/cô lập workload thực sự.

Lệnh **chỉ đọc cấu hình hiện có**:

```bash
docker context show
docker context ls

# Môi trường có thể trả về endpoint loại unix, ssh hoặc tcp.
# Output context cần được rà trước khi chia sẻ vì tiết lộ hostnames/path.
docker context inspect
```

Không dùng lệnh đổi context hoặc thiết lập endpoint mới trong lab này: một thao tác `docker` với context sai có thể ảnh hưởng **host remote**.

### 6.3. HTTPS/mTLS bảo vệ kết nối chứ không định nghĩa role tinh vi

Docker Engine có cơ chế **TLS với client certificates** cho API HTTPS. Một certificate client được chấp nhận thường mang quyền mạnh để điều khiển Docker daemon, trừ khi có lớp authorization thực sự giới hạn actions.

**Các lưu ý:**

- Private key/client certificate có quyền điều khiển daemon phải được bảo vệ như một credential quản trị.
- TLS cần kiểm tra danh tính **cả server và client**, CA trust, certificate expiry/revocation và quản lý khóa.
- Không tắt certificate verification để vượt lỗi tên host hay CA.
- Một client certificate được daemon cho phép **không tự có RBAC per-container**. Muốn có phạm vi operations hẹp, cần policy enforcement ngoài TLS.
- Chặn network egress từ workloads không cần Docker API là một lớp kiểm soát bổ sung.

**Tóm lại:** Unix socket permissions, SSH và mTLS là các cơ chế quyết định **ai có thể vào kênh API**. Chúng không tự định nghĩa **người đó được phép gọi GET/POST/DELETE nào với resource nào**.

### 6.4. Docker authorization plugins và giới hạn của chúng

Docker Engine có cơ chế **authorization plugin (AuthZ)** để daemon gửi thông tin request và hỏi policy trước khi cho phép thao tác. Một plugin có thể ra quyết định theo authenticated client identity, method, URI và các trường mà nó hỗ trợ. Đây là hướng thực sự triển khai authorization, khác với chỉ chmod hoặc mount `:ro`.

Tuy vậy, cần hiểu giới hạn theo tài liệu Docker hiện hành:

- Authorization áp dụng cho **các HTTP API requests** thuộc phạm vi được hỗ trợ, không nên giả định bảo vệ mọi giao diện nội bộ.
- Một số cơ chế **gRPC/upgrade** và payload types có giới hạn cách authorization plugin nhìn thấy hoặc xét duyệt; với các request nâng cấp kết nối như `exec`, enforcement có thể chỉ diễn ra ở giai đoạn đầu.
- Tính chính xác của policy, mapping client identity, plugin availability và behavior khi plugin fail là trách nhiệm vận hành.
- Chỉ dựa vào một method allowlist đơn giản có thể **không bảo vệ được metadata nhạy cảm** từ những API GET được cho phép.

Khi cần phân quyền chi tiết, nên dùng một gateway/API service chuyên dụng có **schema-level validation, policy tests, auditing**, hoặc giải pháp AuthZ được chứng minh đáp ứng threat model. Không coi proxy tự viết vài dòng hay “chặn POST là đủ” như biện pháp sẵn sàng cho production.

## 7. Thiết kế thay thế: cấp đúng khả năng, không cấp nguyên daemon

Khi một service yêu cầu Docker socket, câu hỏi đầu tiên phải là **“thao tác nghiệp vụ nào bắt buộc phải cần Docker daemon API?”**. Nhiều yêu cầu có thể đạt bằng các interfaces ít đặc quyền hơn.

### 7.1. Ma trận nhu cầu và lựa chọn

| Nhu cầu | Phương án nên ưu tiên xem xét | Khi nào vẫn cần quyền Engine? |
| --- | --- | --- |
| App cần biết phiên bản của **chính nó** | Build-time metadata, image labels, biến cấu hình versioned | Thường không cần |
| Health/readiness của service | HTTP `/health`/`/ready`, metrics endpoint | Thường không cần |
| Truy cập service khác | Docker/Compose DNS + cổng ứng dụng | Không cần Docker socket |
| Đọc application logs | Centralized logging agent/syslog/OTel với phân quyền | Không cần full Docker API nếu collector hỗ trợ |
| Tập hợp container metadata | Exporter/collector chuyên biệt, output được lọc | Có thể cần một trusted collector, không phải mọi workload |
| Build image trong CI | Isolated BuildKit builder/ephemeral runner | Builder có quyền thích hợp, không nhất thiết production daemon |
| Deploy phiên bản mới | Trusted CD deployer/host agent, release approval | Deployer có quyền quản lý nhưng phải được bảo vệ mạnh |
| Tạo job container theo request | Job scheduler + allowlisted templates + isolated worker nodes | Cần một control-plane component; không expose raw socket cho app |
| Backup DB volume | Database-aware backup hoặc volume snapshot/backup job có ACL | Có thể thao tác host-level qua trusted backup service |
| Auto-update container | Release pipeline có signature/digest verification và rollback | Quyền quản lý phải đi kèm approval/audit |

Nếu app chỉ cần metadata như `APP_VERSION`, việc mount Docker socket để tự lấy tên image/tag là **không tương xứng**. Truyền version qua environment hoặc build labels có thể loại bỏ cả class rủi ro này.

### 7.2. Mẫu kiến trúc “tách ứng dụng và agent điều phối”

```mermaid
flowchart TB
  USER["Untrusted user / Internet"] --> API["Ứng dụng web/API<br/>không có Docker socket"]
  API -->|"Job request đã xác thực<br/>và có quota"| QUEUE["Queue / trusted service boundary"]
  QUEUE --> SCHED["Trusted scheduler<br/>policy + allowlist + audit"]
  SCHED -->|"Quyền Engine chỉ ở đây"| D["Isolated Docker daemon<br/>chỉ chạy workload thuộc job"]
  SCHED --> AUD["Audit / metrics"]
  D --> JOB["Ephemeral job containers"]
```

Trong kiến trúc này:

- Web/API tiếp nhận input không tin cậy **không được cấp** Docker socket.
- Scheduler kiểm tra **danh tính và quyền user, loại job, image digest, mounts, networks, privileges, resource limits**.
- Chỉ scheduler mới có quyền quản lý daemon, và daemon **được cô lập khỏi production assets** nếu workload không tin cậy.
- Logs/sự kiện được thu thập theo policy; secrets được cấp scope/TTL cần thiết.
- Mọi thay đổi policy/schema do người vận hành review, có tests chống bỏ sót các trường Docker API nhạy cảm.

Một trusted scheduler bị compromise vẫn nguy hiểm; kiến trúc này **giảm bề mặt tấn công và cô lập tác động**, không biến quyền Engine thành quyền thấp.

### 7.3. Mẫu “chỉ xuất dữ liệu cần quan sát”

```mermaid
flowchart LR
  DAEMON["Docker Engine"] --> COL["Trusted collector<br/>có quyền quan sát được kiểm soát"]
  COL -->|"Metrics/metadata đã lọc"| OUT["Metrics store / read-only API"]
  APP["Dashboard public"] --> OUT
```

Dashboard không cần socket nếu nó nhận được **health metrics và labels đã lọc** qua một API có RBAC. Collector có thể chạy ở host-level/VM hoặc trên một daemon riêng với quyền tối thiểu. Nếu collector vẫn cần raw socket, coi đó là **thành phần đặc quyền**, áp dụng hardening, audit và hạn chế network ingress giống một control-plane service.

### 7.4. Socket proxy: giải pháp có điều kiện

Một số sản phẩm dùng proxy để cho một container chỉ truy cập một số Docker API endpoints. Đây có thể là phương án khi không thể bỏ Docker API, nhưng phải đánh giá kỹ:

1. **Default deny**, chỉ allow những endpoints/methods cụ thể đã qua kiểm toán.
2. Kiểm tra cả resource scopes, not just HTTP method (ví dụ không cho inspect/logs chứa secrets của project khác).
3. API version, query params, upgraded connections, streaming và endpoint aliases có thể ảnh hưởng enforcement.
4. Proxy phải bảo vệ chính raw socket ở phía sau; container client **không được bypass proxy**.
5. Có authentication giữa client và proxy, network isolation và logging không ghi secrets.
6. Có bộ **negative tests** chứng minh các operations thay đổi tài nguyên hoặc đọc dữ liệu nhạy cảm bị từ chối.
7. Cập nhật chính sách theo Docker Engine/API versions; không coi một allowlist cũ vĩnh viễn đúng.

**Không khuyên “đặt một reverse proxy HTTP bất kỳ trước docker.sock là xong”**. Proxy trở thành một phần của **trusted computing base** và có thể tạo cảm giác an toàn giả nếu policy bỏ sót đường API đặc biệt.

### 7.5. Quy tắc quyết định

```text
Ứng dụng có thật sự cần Docker Engine API?
    │
    ├─ Không → Bỏ socket; cấp dữ liệu qua API/config/metrics bình thường.
    │
    └─ Có
         ├─ Có thể tách tác vụ vào trusted service? → Tách.
         ├─ Chỉ cần vài tác vụ được định nghĩa? → Allowlisted API gateway/AuthZ.
         ├─ Chạy code không tin cậy? → Isolated/ephemeral daemon hoặc VM.
         └─ Cần quyền quản trị toàn daemon?
                 → Chỉ trusted operator, host/agent hardening, audit,
                   secrets/credentials/approvals và recovery.
```

## 8. Defense in depth: biện pháp nào bảo vệ ở tầng nào?

Không có một “cờ thần kỳ” nào thay thế việc **bỏ quyền socket khỏi container**. Hãy phân loại theo phạm vi biện pháp thực sự tác động.

| Biện pháp | Giảm được rủi ro gì? | Có giới hạn Docker API khi đã mở được socket? |
| --- | --- | --- |
| Không cấp Docker socket / remote credentials | **Loại bỏ đường đi control plane** khỏi workload | Không cần vì không có đường truy cập |
| Unix socket owner/group/ACL phù hợp | Hạn chế user/process nào kết nối được | Chỉ ở bước kết nối, không phải per-action |
| `USER` non-root | Hạn chế quyền process/container | **Không**, nếu user vẫn connect được |
| `cap_drop: [ALL]` | Giảm Linux capabilities của process trong container | **Không** |
| `no-new-privileges:true` | Hạn chế một số hình thức tăng quyền process | **Không** |
| `read_only: true` | Bảo vệ container rootfs khỏi ghi | **Không** |
| `/var/run/docker.sock:ro` | Hạn chế thay đổi mount object qua filesystem | **Không** |
| Seccomp, AppArmor, SELinux | Giảm bề mặt syscall/OS access theo policy | Không tự lọc Docker API methods |
| User namespace remapping | Giảm trực tiếp quyền UID trong container trên host | Daemon rootful vẫn có quyền mạnh |
| Rootless Docker daemon | Giảm quyền của daemon và phạm vi host impact | **Không** lọc từng thao tác trong rootless daemon |
| SSH/mTLS đến daemon | Bảo vệ kênh và xác thực peer | **Không tự** cấp RBAC per-action |
| Docker AuthZ plugin / policy gateway | Có thể thực thi policy theo request/resource | **Có thể**, nếu cấu hình/triển khai đúng và hiểu giới hạn |
| Network/firewall policy | Chặn những clients/network không được gọi endpoint TCP | Không thu nhỏ quyền của client đã được phép |
| Isolated host/VM/daemon | Cô lập tài nguyên và giảm blast radius | Không giảm API quyền trong daemon đó, nhưng giảm phạm vi ảnh hưởng |
| Audit, anomaly detection và rollback | Phát hiện/khôi phục sau sự cố | Không ngăn trực tiếp thao tác chưa được chặn |

### 8.1. Các flag vẫn có ích cho container thông thường

Một service không cần control-plane access có thể được harden:

```yaml
# Ví dụ khung hardening cho một ứng dụng không cần Docker API.
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp
    networks:
      - appnet

networks:
  appnet:
    driver: bridge
```

`example/api:1.0` là placeholder. Cấu hình này chỉ có thể chạy nếu image/app tương thích non-root, readonly rootfs và tmpfs writable paths. Cần xem app có cần bind privileged ports, ghi cache/logs hay thư mục dữ liệu khác không. **Không mount Docker socket** và không nhét credential daemon qua environment/secret.

### 8.2. Không coi `--privileged` là cách sửa quyền socket

Nếu Docker API báo `Permission denied`, đừng thử:

- Chạy container `--privileged`.
- Cho container `user: "0:0"` chỉ để đọc Docker socket.
- `chmod 666 /var/run/docker.sock` trên host.
- `group_add` để trao socket access cho một ứng dụng public chưa được đánh giá.
- Chuyển daemon sang TCP không có TLS.

Những cách này thường **mở rộng đặc quyền** thay vì xử lý bài toán authorization. Hãy quay lại hỏi vì sao ứng dụng cần API, có lựa chọn an toàn hơn và ai chịu trách nhiệm cho quyền điều khiển host.

### 8.3. Nhiều defense layers có thể cùng cần thiết

Ngay khi đã tách workload khỏi Docker socket, vẫn cần:

- Image provenance/signatures/digests, vulnerability scanning và cập nhật runtime.
- Least privilege, seccomp/AppArmor/SELinux theo policy.
- Network segmentation giữa workloads và hạ tầng control plane.
- Secrets management với TTL/rotation, không leak qua environment/logs.
- Storage permissions, backups, tested recovery và observability.
- Resource limits, supply-chain policy và cô lập multi-tenant workloads.

Ngược lại, tất cả các lớp trên **không bù được** việc vẫn trao API quản trị toàn daemon cho service xử lý mã không tin cậy.

## 9. Bài thực hành A — Quan sát Docker socket trên host, không trao quyền cho container

**Mục đích:** Xác định Docker CLI đang giao tiếp với daemon nào, local socket thuộc owner/group nào và rootless mode có được bật hay không. Bài này **không** tạo container, không mount socket, không chỉnh daemon config, không gọi API thay đổi trạng thái, không nâng quyền để vượt ACL.

### 9.1. Điều kiện và phạm vi

- Linux host có Docker Engine được cài đặt hoặc một VM Linux thử nghiệm do bạn sở hữu.
- Docker CLI/daemon hoạt động nếu cần quan sát thông tin runtime; nếu không có quyền, ghi nhận `Permission denied` là kết quả kiểm tra chính sách, **không cố bypass**.
- Ví dụ Bash; Docker Desktop/Windows container có endpoint/socket khác, cần điều chỉnh.
- **Không dùng Docker host production của người khác** để thu thập toàn bộ metadata/inspect. Chỉ kiểm tra host bạn có quyền vận hành.

### 9.2. Kiểm tra Docker context

```bash
docker context show
docker context ls
docker version
```

`docker context show` cho biết context đang chọn; `context ls` giúp thấy có các context local/remote hay không. Trong một số môi trường, `DOCKER_HOST`, `DOCKER_CONTEXT` hoặc CLI `-H` có thể thay đổi endpoint được sử dụng; không kết luận mọi lệnh `docker` đều nói chuyện với `/var/run/docker.sock`.

**Cảnh báo:** Hostnames/context endpoints có thể là thông tin nội bộ. Không đăng output nguyên văn của các lệnh này lên diễn đàn công khai.

### 9.3. Chỉ quan sát metadata socket local

```bash
# Chỉ áp dụng cho Linux có Docker rootful Unix socket ở path mặc định.
if [ -S /var/run/docker.sock ]; then
  ls -l /var/run/docker.sock
  stat -Lc 'type=%F owner=%U group=%G mode=%a' /var/run/docker.sock
else
  echo 'Không tìm thấy socket mặc định; kiểm tra rootless/context/daemon.'
fi

id
id -nG
```

`[ -S PATH ]` kiểm tra path có là Unix socket hay không, `stat` hiển thị file type/owner/group/mode. Kết quả thường gặp trên rootful Linux là socket thuộc root và một nhóm quản trị Docker, **nhưng không có giá trị mode bắt buộc chung**.

**Câu hỏi quan sát:** User hiện tại có nằm trong một nhóm được phép kết nối socket không? Nếu không, liệu điều đó là thiết kế phân quyền có chủ đích? Không đổi group/socket permissions trong bài này.

### 9.4. Xác nhận daemon có chạy rootless không

```bash
# Chỉ khi người dùng hiện tại được phép truy cập Docker daemon.
docker info --format 'SecurityOptions={{json .SecurityOptions}}'
```

Một rootless daemon có thể hiển thị marker `rootless` trong `SecurityOptions`, tùy version. Đối chiếu với Docker context và cấu hình daemon thực tế; **không** chỉ nhìn UID bên trong container để kết luận daemon đã rootless.

Với rootless Linux, socket thường ở `$XDG_RUNTIME_DIR/docker.sock`. Có thể chỉ **xem metadata**:

```bash
if [ -n "$XDG_RUNTIME_DIR" ] && [ -S "$XDG_RUNTIME_DIR/docker.sock" ]; then
  stat -Lc 'type=%F owner=%U group=%G mode=%a' \
    "$XDG_RUNTIME_DIR/docker.sock"
fi
```

Không cố mở socket rootless của **người dùng khác** hoặc sửa ACL.

### 9.5. Optional: một API GET vô hại từ host được cấp quyền

Nếu bạn sở hữu Linux host có Docker socket mặc định, được phép sử dụng nó và máy có `curl`, có thể thử **chỉ lệnh GET tới endpoint `_ping`**:

```bash
# Chỉ thực hiện trên host lab, KHÔNG bên trong container.
curl --fail --silent --show-error --max-time 3 \
  --unix-socket /var/run/docker.sock \
  http://localhost/_ping
```

Kỳ vọng nhận `OK` ở các Docker Engines tương thích. Lệnh này chỉ chứng minh **client có thể kết nối Docker API và thực hiện một phép đọc/health request**; nó không khẳng định client bị hạn chế ở GET. Đặc biệt **không sử dụng các API requests có side effect** trong bài thực hành.

Nếu trả `Permission denied`, dừng và ghi nhận đúng chính sách quyền. Nếu lỗi `No such file or directory`, kiểm tra Docker context/rootless/daemon; không tự tạo socket file mới hay mở daemon TCP.

### 9.6. Kết quả cần thu thập

| Câu hỏi | Bằng chứng đủ |
| --- | --- |
| Docker client đang nói chuyện với endpoint nào? | Context name/endpoint type được ghi nhận nội bộ |
| Rootful hay rootless? | Docker info security options + daemon config/owner |
| Socket có mặt trên host? | `[ -S ]`, `stat` |
| Unix group/permissions? | `stat`, `id -nG` |
| Có quyền kết nối? | `docker version` hoặc `_ping`, không nâng quyền |
| Có rủi ro cấp cho app? | Sơ đồ process identity và những operations app cần |

**Không kết thúc bài bằng `chmod 666`, thêm group membership hoặc mount socket vào container để chứng minh một cuộc tấn công.** Bằng chứng đã đủ để hiểu trust boundary.

## 10. Bài thực hành B — Kiểm toán Compose model và Docker mounts

Mục tiêu: học cách **phát hiện** Docker socket exposure trong cấu hình và hiện trạng, không tự khởi chạy một container có raw socket mount.

### 10.1. Nhận diện anti-pattern từ YAML

Đọc một đoạn Compose cấu hình sau:

```yaml
# FIXTURE CHỈ ĐỂ REVIEW — KHÔNG docker compose up.
services:
  web:
    image: example/web:1.0
    ports:
      - "127.0.0.1:18080:80"

  helper:
    image: example/helper:1.0
    volumes:
      - type: bind
        source: /var/run/docker.sock
        target: /run/control.sock
        read_only: true
    read_only: true
    security_opt:
      - no-new-privileges:true
```

Hãy xác định:

1. Service `web` có cần quyền Docker daemon từ cấu hình này không?
2. Service `helper` có được cấp raw socket không? Dựa trên **source** hay target?
3. `read_only: true` ở service và bind mount có tạo RBAC chỉ đọc API không?
4. Nếu helper image bị chiếm quyền, mức tác động lên rootful daemon có thể là gì?
5. Thiết kế thay thế nếu helper chỉ cần trạng thái/nhãn container?

**Đáp án định hướng:** `helper` có raw socket bind; hai cờ read-only không biến HTTP API thành read-only; nên tách metadata collector/gateway/metrics, không trực tiếp cấp daemon cho helper.

### 10.2. Kiểm tra Compose config của **dự án đáng tin**

Trên một **project được phép vận hành** và Compose file **đã được review**, có thể dùng lệnh chỉ kiểm tra model:

```bash
docker compose -p trusted_demo -f ./compose.yaml config
```

**Không chạy nguyên văn** nếu không có project `trusted_demo` và file phù hợp. `config` không tạo container, nhưng Compose parsing, variable interpolation, included files hoặc references **có thể vẫn làm lộ dữ liệu/cấu hình nhạy cảm**, nhất là với remote/untrusted Compose models. Chỉ chạy trên cấu hình có nguồn tin cậy, không coi đó là sandbox cho YAML độc hại.

Rà cả:

- Short syntax `- /var/run/docker.sock:/...` và long syntax `type: bind, source: ...`.
- File override, `extends`, `include`, profiles và các biến nội suy source path.
- `use_api_socket` ở implementation/Compose version hỗ trợ.
- Environment `DOCKER_HOST`, client TLS cert paths, SSH private keys hoặc volumes chứa credentials điều khiển daemon.
- Bất kỳ host path nào **trỏ gián tiếp** tới socket qua symlink hoặc endpoint đặc quyền khác.

Chỉ grep `docker.sock` là **phép lọc bước đầu**, không phải chứng nhận an toàn hoàn chỉnh.

### 10.3. Xem mount metadata của **một container thuộc quyền quản lý**

```bash
# Chọn CONTAINER_NAME_OR_ID do bạn quản lý, không dùng wildcard.
docker inspect CONTAINER_NAME_OR_ID \
  --format '{{json .Mounts}}'
```

Kết quả có thể cho biết `Type=bind`, `Source`, `Destination`, `RW`. Nếu source là Docker Engine control socket, cần phân loại rủi ro cấp quyền theo daemon mà socket kết nối. **`RW=false` không phải bằng chứng API chỉ có GET**.

`docker inspect` chỉ phản ánh mount hiện tại, không nhất thiết liệt kê mọi đường truy cập khác như remote Docker API credentials, host networking hoặc SSH. Không đưa nguyên output inspect/Compose config lên public issue nếu có host paths hoặc environment nhạy cảm.

### 10.4. Dùng labels để giới hạn phạm vi khi có nhiều containers

Trên một daemon đã được phê duyệt, nếu biết chính xác project:

```bash
# Chỉ liệt kê containers thuộc project được chỉ định:
docker ps -a --filter label=com.docker.compose.project=trusted_demo

# Inspect từng ID cần đánh giá, không thay đổi cấu hình.
docker inspect CONTAINER_NAME_OR_ID \
  --format 'Name={{.Name}} Mounts={{json .Mounts}}'
```

Không viết automation tự `docker rm` hoặc `docker restart` mọi container có socket mount: có thể làm ngừng monitoring, CI hoặc control-plane services đang chạy. Kiểm tra owner, business need và change window trước khi gỡ quyền.

### 10.5. Mẫu báo cáo finding

```text
Finding ID: DOCKER-SOCKET-ACCESS
Scope: <approved Docker daemon / project / container ID>
Source: <socket endpoint type, đã redacted host details>
Consumer identity: <UID/GID, service owner, trust level>
Permissions: <can connect? AuthZ restrictions? rootful/rootless?>
Business need: <operations thực sự cần>
Potential impact: <host/daemon/containers/data scope>
Remediation: <remove socket / gateway / isolated daemon>
Validation: <readback inspect, negative tests, app continuity>
Owner + deadline: <theo change management>
```

Không đặt access tokens, TLS private keys hoặc host-sensitive file contents vào finding. **Mục tiêu là quyết định remediation có bằng chứng**, không cần công khai toàn bộ chi tiết hạ tầng.

## 11. Bài thực hành C — Mô phỏng policy API bằng Python, không kết nối Docker

Một lỗi tư duy hay gặp là “ứng dụng monitoring chỉ gọi GET, vì thế cấp raw Docker socket có thể coi như read-only”. Thực tế, **Docker API server không biết** rằng bạn *dự định* chỉ gọi GET, trừ khi có policy được thực thi. Mô phỏng sau tạo một **authorization function độc lập**, không dùng Docker socket, không khởi chạy Docker Engine API.

### 11.1. Mục tiêu mô phỏng

- Phân biệt **ý định người viết client** với **quyền thật sự được server cấp**.
- Nhận ra “cho tất cả GET” vẫn có thể lộ thông tin metadata/logs.
- Thực hành kiểm tra **default-deny** cho những request không nằm trong allowlist.
- Hiểu lý do cần **negative tests** và policy versioning.

### 11.2. Chạy mô phỏng trong một Python interpreter

Đoạn dưới đây **không import Docker SDK**, không mở socket và không gửi request mạng; nó chỉ xử lý các chuỗi giả lập trong bộ nhớ:

```python
# MÔ PHỎNG OFFLINE. Không phải Docker AuthZ plugin production.
from dataclasses import dataclass


@dataclass(frozen=True)
class Request:
    principal: str
    method: str
    resource: str
    owner_project: str


READABLE_SUMMARY = {
    ("metrics-agent", "GET", "health-summary"),
    ("metrics-agent", "GET", "project-metrics"),
}
ALLOWED_PROJECT = "team-a"


def permit(request: Request) -> bool:
    # Mọi request ngoài 2 operation cố định đều bị deny.
    if (request.principal, request.method, request.resource) not in READABLE_SUMMARY:
        return False
    # Không để một agent đọc dự án của nhóm khác.
    if request.owner_project != ALLOWED_PROJECT:
        return False
    return True


cases = [
    (Request("metrics-agent", "GET", "health-summary", "team-a"), True),
    (Request("metrics-agent", "GET", "project-metrics", "team-a"), True),
    (Request("metrics-agent", "GET", "container-logs", "team-a"), False),
    (Request("metrics-agent", "POST", "create-container", "team-a"), False),
    (Request("metrics-agent", "DELETE", "delete-container", "team-a"), False),
    (Request("metrics-agent", "GET", "project-metrics", "team-b"), False),
    (Request("anonymous", "GET", "health-summary", "team-a"), False),
]

for index, (request, expected) in enumerate(cases, start=1):
    actual = permit(request)
    assert actual == expected, f"Case {index}: {actual} != {expected}"
    print(f"Case {index}: {'ALLOW' if actual else 'DENY'}")
```

**Kỳ vọng:** Hai requests đầu được allow; năm requests còn lại bị deny. Mô phỏng buộc policy kiểm tra đồng thời **client principal + action + resource + project**. Các resource names như `health-summary` và `create-container` ở đây là **giá trị giả**, không phải Docker API endpoint names và không gửi tới daemon.

### 11.3. Từ mô phỏng tới thực tế: còn thiếu những gì?

Để trở thành production authorization, một giải pháp cần thêm:

- Authentication đáng tin cho `principal`, chống giả mạo headers hoặc self-reported role.
- Identity binding giữa request và project/resource thực sự, không tin `owner_project` do client tự khai báo.
- API versioning, URI normalization, parameter parsing, method matching.
- Kiểm tra request body chứa fields nhạy cảm (mounts, capabilities, network, user, image, secrets).
- Xử lý streaming, hijacked/upgrade connections và các giao diện không nằm trong phạm vi plugin.
- Default-deny khi thiếu metadata hoặc không có rule tương ứng.
- Audit trails, rate limiting, observability và policy rollout/rollback.
- Tests xác minh **proxy không thể bị bypass** để client gọi trực tiếp raw socket.

Đoạn Python này **chỉ là bài tập tư duy và unit-level policy**, không được dùng làm proxy Docker Engine thật. Nó minh họa vì sao quyền đọc filesystem, HTTP GET và RBAC per-resource là ba tầng khác nhau.

### 11.4. Negative tests không gây hại

Trong môi trường mô phỏng:

```text
Test 1: metrics-agent GET health-summary team-a      -> ALLOW
Test 2: metrics-agent GET container-logs team-a      -> DENY
Test 3: metrics-agent POST create-container team-a   -> DENY
Test 4: metrics-agent GET project-metrics team-b     -> DENY
Test 5: anonymous GET health-summary team-a          -> DENY
```

Trong hệ thống thật, có thể kiểm thử tương đương trên **test gateway/daemon cô lập**, sử dụng **mock authorization decisions** hoặc integration tests có sandbox, không phát lệnh phá hủy lên Docker host dùng chung. Chỉ chạy các kiểm tra có tác động tới daemon thật sau khi có phạm vi và phê duyệt thử nghiệm chính thức.

## 12. Logging, kiểm toán và phát hiện socket exposure

Một chính sách phòng vệ tốt cần **phát hiện việc cấp thêm quyền** trước khi sự cố, không chỉ tìm hiểu sau khi host đã bị ảnh hưởng.

### 12.1. Các nguồn bằng chứng

| Nguồn | Cung cấp bằng chứng gì? | Giới hạn |
| --- | --- | --- |
| Git/Compose/Dockerfile review | Sửa đổi mới trong khai báo mounts, groups, privileges, Docker context credentials | Có thể bỏ sót runtime flags hoặc cấu hình ngoài repository |
| `docker inspect .Mounts` | Container đang gắn bind mounts/volumes nào | Không khẳng định client có mở được socket hoặc API bị AuthZ chặn |
| `docker context show/ls` | CLI có thể trỏ tới endpoint local/remote nào | Không chứng minh workload khác có credential tương tự |
| Socket owner/group/ACL | Ai có thể kết nối local IPC | Không cung cấp per-API method policy |
| Docker daemon logs/events | Thao tác tạo/xóa/start/stop containers hoặc lỗi daemon | Không mặc nhiên đủ thông tin user/identity cho audit |
| Host audit/eBPF/OS logs | Một số kết nối socket, process identity, file accesses nếu được cấu hình | Cần quyền, retention, schema và lọc dữ liệu nhạy cảm |
| AuthZ proxy/plugin logs | Request principal/method/resource/decision | Phụ thuộc coverage, không được log credentials |
| CI runner logs/provenance | Job/script nào đã được cấp Docker API, image nào đã deploy | Có thể lộ secrets, cần redaction và immutable storage |
| Registry/release records | Image digest, publisher, triển khai thay đổi | Không tự chứng minh daemon API không bị lạm dụng |

Docker `events` rất hữu ích để **quan sát container lifecycle changes**, nhưng **không phải audit log đầy đủ** về mỗi API caller, mỗi request body hoặc mọi hành động của daemon trong quá khứ.

### 12.2. Quan sát Docker events trên một daemon được cấp quyền

```bash
# Quan sát container lifecycle events; dừng bằng Ctrl+C.
# Chỉ chạy trên daemon do bạn quản lý và theo dõi đúng phạm vi.
docker events --filter type=container
```

Không dùng stream này làm hệ thống lưu trữ sự kiện dài hạn nếu không có collector và retention. Docker events phản ánh nhiều sự kiện nhưng không cung cấp một **security audit trail hoàn chỉnh** để quy trách nhiệm user.

Nếu phát hiện một container lạ xuất hiện, trước hết cần xác định **workload owner, Compose project, change/release record, image digest, creation time và mounts**. Không giả định mọi container mới là malicious; cũng không bỏ qua container lạ chỉ vì image tag trông đáng tin.

### 12.3. Dấu hiệu cần điều tra

- Một public-facing service mới được cấp `docker.sock` trong Compose/Kubernetes PodSpec/bind mounts.
- Service account hoặc CI runner mới được thêm vào nhóm có quyền Docker daemon.
- Docker Engine API endpoint mới xuất hiện trên TCP interface.
- Một Docker context/SSH/TLS credential được đưa vào một workload ít tin cậy.
- Container quản trị được tạo ngoài release pipeline, không có change record.
- Image/volume/network objects bị thay đổi ngoài maintenance window.
- Một service monitoring vốn chỉ đọc metadata bắt đầu yêu cầu operations thay đổi state.
- Secrets trong `docker inspect`/logs bị truy cập không phù hợp hoặc bất thường.
- Một host đang chạy jobs từ untrusted pull requests đồng thời dùng chung production daemon.

Những tín hiệu này là **triage triggers**, không tự chứng minh xâm nhập. Cần kết hợp nhiều nguồn logs/metrics và xử lý theo quy trình incident response của tổ chức.

### 12.4. Đặt alert và giảm false positives

Không đặt một alert chỉ dựa vào sự xuất hiện chuỗi `docker.sock` trong source code rồi kết luận đã lộ quyền production. Có thể đó là ví dụ học tập, test fixture hoặc đường dẫn không được mount.

Một finding nghiêm trọng hơn khi có đầy đủ:

```text
trusted daemon/context
   + actual socket mount/credential
   + untrusted or exposed consumer
   + successful connect / broad API privileges
   + sensitive host/resources reachable through daemon
```

Mỗi trường cần có bằng chứng kiểm chứng và owner chịu trách nhiệm. Việc sửa nên bắt đầu bằng **gỡ đường truy cập không cần thiết**, không chỉ giấu tên socket khỏi scanner.

## 13. Ứng phó khi phát hiện Docker socket bị cấp cho container không tin cậy

Phát hiện một socket mount trong Compose **không đồng nghĩa host chắc chắn đã bị xâm nhập**. Nhưng nếu container đó chạy mã không tin cậy hoặc đã có dấu hiệu compromise và có quyền điều khiển daemon rootful, phải coi đây là một **nguy cơ ở cấp host/control plane**, không chỉ một container đơn lẻ.

### 13.1. Xác định phạm vi ban đầu

Trước khi thay đổi:

1. **Xác nhận owner/daemon**: Docker Engine là rootful hay rootless, chạy trên host nào, có containers/volumes của những dự án nào?
2. **Xác nhận bằng chứng access**: socket có thực sự mount vào container không, process identity có connect được không, API authorization có giới hạn không?
3. **Đánh giá mức độ tin cậy của workload**: Internet-facing application, CI chạy PR không tin cậy, image từ bên thứ ba, hoặc service nội bộ có kiểm soát?
4. **Xác định tài sản có nguy cơ**: files trên host, credentials trong mounts, các project khác, images, volumes, networks, container logs, cloud access credentials.
5. **Ghi thời điểm bắt đầu và lịch sử thay đổi**: Compose commits, image digest, deploy records, daemon events/logs, host security telemetry.

Không chỉ nhìn `docker ps` rồi kết luận an toàn; một tác nhân có khả năng điều khiển daemon có thể tạo/thay đổi workloads hoặc đọc credentials của những dịch vụ khác trong phạm vi daemon.

### 13.2. Cô lập và bảo toàn bằng chứng

Trong môi trường production, cần phối hợp security incident response và operations:

- Nếu nghi host compromised, cô lập **đường truy cập control-plane** bằng các thay đổi đã được phê duyệt: ingress, network segmentation, CI credentials hoặc API endpoint access.
- Ưu tiên bảo toàn logs, image digests, file/process/network evidence có liên quan theo chính sách forensic, trước khi có thao tác dọn phá hủy.
- Tránh `docker system prune`, `docker container prune`, xóa volume/logs hoặc reboot host bừa bãi vì có thể mất bằng chứng hay gây downtime.
- Nếu phải dừng workload có nguy cơ, đánh giá tác động phụ thuộc, database durability, kết nối production và thời điểm phù hợp.
- Không chạy thêm commands từ **bên trong container đang bị nghi compromise** như thể container đó là máy quản trị đáng tin.

Một hệ thống bị nghi cấp quyền rootful daemon cho attacker có thể cần **tái tạo host từ image/hạ tầng tin cậy**, không chỉ `docker rm` container vi phạm. Điều này phụ thuộc kết quả điều tra và risk appetite.

### 13.3. Rotation và thu hồi quyền

Các credential có thể bị lộ tùy phạm vi thực tế:

- Docker API TLS client certs/private keys, SSH keys, daemon access tokens.
- CI/CD service account tokens, registry pull/push credentials.
- Cloud provider credentials hoặc instance roles có thể đọc được từ host/workloads.
- Application secrets được mount vào containers khác, database passwords, signing keys.
- Secrets đã từng bị in trong container logs hoặc artifact metadata.

Chỉ xóa Docker socket mount khỏi `compose.yaml` **không tự revoke** những credentials đã bị truy cập. Cần rotation, revoke, expiration, audit và policy update **tại nơi phát hành quyền** tương ứng. Đồng thời tránh đưa secrets mới trở lại cùng daemon không đáng tin trước khi hoàn tất việc cô lập/khôi phục.

### 13.4. Khôi phục dịch vụ đúng cách

Một kế hoạch thường có:

```mermaid
flowchart TD
  A["Phát hiện socket exposure / dấu hiệu compromise"] --> B["Triage: daemon + resources + identities"]
  B --> C["Cô lập phạm vi và bảo toàn evidence"]
  C --> D["Revoke/rotate credentials<br/>ở các issuers liên quan"]
  D --> E["Rebuild/redeploy trên host/runner tin cậy"]
  E --> F["Loại raw socket access khỏi workload"]
  F --> G["Validate chức năng + negative access tests"]
  G --> H["Audit + monitoring + post-incident review"]
```

Không mặc định **tất cả** incidents cần khôi phục toàn bộ host; nhưng không được **đánh giá thấp** rủi ro khi một container không tin cậy có khả năng điều khiển daemon rootful.

### 13.5. Phương án giảm rủi ro nếu chưa thể bỏ socket ngay

Trường hợp một hệ thống hiện hữu phụ thuộc raw socket và chưa có phương án thay thế ngay:

1. Xác định rõ business owner, deadline migration và lý do không thể bỏ.
2. Chuyển control-plane component ra khỏi public-facing network hoặc đặt trên isolated host/VM.
3. Giới hạn **ai** gọi API qua Unix permissions, authentication hoặc mTLS, **và** giới hạn **làm gì** qua policy enforcement phù hợp.
4. Kiểm tra các API operations thực sự cần; tránh full daemon admin access.
5. Hardening image, pin digest, dependency review, patching, monitoring và runtime policy.
6. Thiết lập audit/alert đối với daemon operations bất thường.
7. Kiểm thử việc gỡ socket dần với fallback để không phá vỡ availability.

Đây là **biện pháp tạm thời**, không phải xác nhận rằng `:ro` đủ an toàn. Nếu một container internet-facing bắt buộc dùng raw socket rootful, đây cần được coi là **risk acceptance nghiêm túc ở cấp hạ tầng**.

## 14. Chẩn đoán sự cố Docker API và phân biệt lỗi quyền

Không phải mọi lỗi từ Docker CLI là một lỗ hổng hoặc dấu hiệu cần cấp quyền nhiều hơn. Hãy điều tra theo lớp:

| Triệu chứng | Các giả thuyết ưu tiên | Điều tra an toàn |
| --- | --- | --- |
| `Cannot connect to the Docker daemon` | Daemon chưa chạy, context sai, socket sai hoặc quyền thiếu | `docker context show`, `docker version`, socket metadata |
| `permission denied ... docker.sock` | UID/GID/ACL không cho phép mở Unix socket | `stat`, `id -nG`, service identity; **không chmod 666** |
| `no such file or directory` cho socket | Docker rootless/remote, daemon down, socket path khác | Context endpoint, `$XDG_RUNTIME_DIR`, daemon config |
| `docker` CLI không có trong container | Image tối giản không chứa CLI | Không vội cài CLI/socket; xem business need |
| Container có CLI nhưng không kết nối được | Không có socket/credentials, policy chặn | Xác nhận thiết kế có chủ ý, không cố bypass |
| Socket mount `RW=false`, vẫn quản lý được containers | Mount read-only không hạn chế Docker API HTTP | Loại raw socket, dùng AuthZ/gateway có policy |
| `Unauthorized`/`Forbidden` từ API proxy | Authentication hoặc authorization từ gateway/plugin từ chối | Xem policy/identity/authorized scope; không bypass proxy |
| TLS error `unknown authority` | CA trust sai, certificate chain sai | Kiểm tra CA/cert validity và endpoint identity |
| TLS hostname mismatch | Client gọi hostname khác certificate SAN | Sửa FQDN/certificate, không tắt verification |
| Daemon rootless nhưng client gọi rootful | `DOCKER_HOST`/context hoặc environment override | `docker context`, `docker info SecurityOptions` |
| Script CI được quyền Docker trên shared runner | Runner group/credentials/host mount quá rộng | Kiểm tra runner trust level/daemon isolation |
| Dashboard cần container info nhưng yêu cầu raw socket | Thiết kế phụ thuộc API quản trị | Xây metrics/collector/gateway trả dữ liệu tối thiểu |
| Một container lạ được tạo | Scheduled job, operator action hoặc API misuse | Đối chiếu change records, image digest, audit |
| Logs không có caller identity | Daemon events không phải per-request audit đầy đủ | Host audit, gateway/AuthZ logs, CI/release records |
| API qua TCP có thể gọi từ mạng không mong muốn | Daemon endpoint lộ, firewall/IAM/TLS sai | Cô lập endpoint, kiểm tra remote access được phép |
| `--privileged` được đề xuất để sửa permission | Đang giải quyết sai lớp | Xem lại socket ACL/authorization/kiến trúc |
| Rootless daemon vẫn bị lạm dụng | Client vẫn có quyền quản lý resources của user | Tách workloads, policy và identities trên rootless daemon |

### 14.1. Quy trình chỉ đọc để xác định vấn đề

```bash
# Bắt đầu bằng endpoint, không suy đoán socket local.
docker context show
docker version

# Trên Linux host có rootful socket:
if [ -S /var/run/docker.sock ]; then
  stat -Lc '%F owner=%U group=%G mode=%a' /var/run/docker.sock
fi

# Nếu user có quyền gọi daemon:
docker info --format '{{json .SecurityOptions}}'
```

**Nếu không có quyền**, báo owner/admin theo quy trình. Không tự đổi ACL, không thêm user vào `docker` group hoặc restart daemon production chỉ để một bài demo chạy.

### 14.2. Sơ đồ chẩn đoán

```mermaid
flowchart TD
  A["Ứng dụng/CLI cần Docker API"] --> B{"Có thật sự cần<br/>quyền control plane?"}
  B -- "Không" --> C["Bỏ Docker socket;<br/>dùng app API/metrics/config"]
  B -- "Có" --> D{"Đã chọn đúng<br/>daemon/context?"}
  D -- "Không" --> E["Sửa endpoint trong<br/>trusted operator config"]
  D -- "Có" --> F{"Có thể kết nối<br/>và xác thực?"}
  F -- "Không" --> G["Kiểm tra Unix ACL, SSH/TLS,<br/>không mở rộng quyền tùy tiện"]
  F -- "Có" --> H{"Có policy hạn chế<br/>operations/resource?"}
  H -- "Không" --> I["Dừng thiết kế raw access;<br/>tách agent/daemon hoặc AuthZ"]
  H -- "Có" --> J["Kiểm tra policy negative tests,<br/>audit, isolation, recovery"]
  C --> K["Kiểm chứng chức năng app"]
  E --> K
  G --> K
  I --> K
  J --> K
```

### 14.3. Hai lỗi suy luận thường gặp

**Lỗi 1 — “Container đã chạy non-root nên raw socket không nguy hiểm.”** Non-root giảm quyền process. Nếu user bên trong vẫn được phép kết nối socket rootful, nó vẫn có thể gọi API theo quyền daemon. Nếu không có quyền, đó là điều nên giữ, không phải lỗi cần sửa bằng `chmod 666`.

**Lỗi 2 — “Tôi đã thêm `:ro` nên API chỉ đọc được.”** `:ro` áp dụng cho bind mount trong filesystem. Một Unix socket là kênh gửi thông điệp tới daemon; quyền thực hiện hành động nằm ở server/API. Cần **API policy được thực thi** hoặc loại bỏ quyền truy cập.

## 15. Checklist kiểm tra trước khi cấp Docker daemon access

Không nên phê duyệt yêu cầu “mount Docker socket” chỉ vì một package documentation có snippet mẫu. Mọi access tới Docker Engine control plane nên được review giống một quyền **quản trị hạ tầng**.

| Nhóm kiểm soát | Câu hỏi cần trả lời | Bằng chứng cần có |
| --- | --- | --- |
| **Business need** | Workload cần operation Docker API nào? Có thay thế không? | Danh sách actions/resources và lựa chọn thay thế |
| **Trust level** | Workload xử lý input/mã từ Internet hoặc PR không tin cậy không? | Threat model, code/CI provenance |
| **Daemon identity** | Engine đang rootful, rootless, Desktop hay remote? | Docker context + daemon security options |
| **Access path** | Raw socket, named pipe, SSH, mTLS hay gateway? | Effective runtime config, credentials scope |
| **Unix permissions** | UID/GID/ACL có mở socket cho process đó? | Socket metadata + service user |
| **API authorization** | Có default-deny per-action/per-resource không? | Policy tests, deny cases và audit records |
| **Exposure** | Container public-facing có được cấp control plane không? | Ingress/network architecture review |
| **Image trust** | Image digest, build provenance và dependencies có được review không? | SBOM, scanning, signatures/digests nếu áp dụng |
| **Mounted resources** | Có host root paths, other sensitive mounts hoặc external volumes? | Compose/inspect mount inventory |
| **Capabilities** | Workload có `--privileged`, host network, broad group access? | Compose/Docker runtime settings |
| **Docker socket `:ro`** | Có ai nhầm `ro` là read-only API? | Review finding + giải pháp API policy |
| **Secrets** | Có TLS/SSH keys, registry creds, cloud tokens trong workload? | Secret store/IAM ACL/TTL/rotation |
| **CI isolation** | Untrusted jobs có dùng chung daemon chứa prod resources? | Runner isolation + host inventory |
| **Network** | Docker API TCP/SSH endpoints có bị network clients ngoài phạm vi gọi tới? | Firewall/security groups/TLS/identity |
| **Logging** | Ghi được ai/agent nào thực hiện Docker actions? | AuthZ/gateway/CI/host audit với retention |
| **Incident response** | Có cách revoke access và rebuild host/runner không? | Runbook, backups, exercised recovery |
| **Lifecycle** | Khi app không còn cần API, access có bị thu hồi không? | Access review, expiration/owner |

### 15.1. Checklist code review Compose file

Trong mỗi thay đổi liên quan Compose:

- [ ] Không có bind mount `/var/run/docker.sock` hoặc socket tương đương, trừ ngoại lệ được review.
- [ ] Không có `use_api_socket`/Docker remote credentials được thêm ngoài dự kiến.
- [ ] Không có `privileged: true` hoặc `userns_mode: host` được dùng để vượt permission lỗi.
- [ ] Container nhận user input không được cấp raw host control-plane API.
- [ ] Không có mounts `/`, host secret directories, SSH private keys hoặc credentials thừa.
- [ ] `docker compose config` đã được kiểm tra trên nguồn file đáng tin, cùng `-f`, project và env.
- [ ] Images được pin/check nguồn, logs không in secrets, network egress có giới hạn.
- [ ] Deployment plan có test ứng dụng khi **không có Docker socket**.
- [ ] Có bằng chứng policy/negative tests nếu dùng trusted API gateway.
- [ ] Có owner, audit, rollback/incident response cho mọi ngoại lệ.

Checklist này là hỗ trợ review, **không phải công cụ chứng nhận an toàn**: một image độc hại hoặc startup script bị sửa vẫn có thể gây rủi ro ngoài các key Compose đã được liệt kê.

### 15.2. Phân loại mức độ rủi ro để ưu tiên remediation

| Mô hình truy cập | Mức độ cần ưu tiên đánh giá | Giải thích |
| --- | --- | --- |
| Public API container + raw rootful Docker socket | **Rất cao / cần xử lý khẩn theo policy** | Input Internet có thể ảnh hưởng trực tiếp control plane |
| CI chạy untrusted PR + shared production daemon access | **Rất cao** | Mã không tin cậy và production assets nằm chung ranh giới |
| Internal monitoring agent + raw rootful socket | **Cao** | Agent/dependencies bị compromise có thể điều khiển daemon |
| Trusted deployer + rootful daemon access | **Quyền quản trị có kiểm soát** | Có thể cần hợp pháp; phải có IAM, approvals, audit và isolation |
| Rootless builder riêng cho job, không có production assets | **Blast radius giảm** | Vẫn cần bảo vệ tài nguyên/credentials của builder user |
| App container không socket/daemon creds, dùng app API bình thường | **Không có đường Docker API trực tiếp** | Vẫn cần các lớp security khác |

Mức độ thực tế còn tùy **khả năng kết nối, quyền API thật, host/daemon assets và môi trường**. Đây là định hướng triage, không phải CVSS score hay phân loại tuân thủ chính thức.

## 16. Bài tập vận dụng

### Bài tập A — Giải thích một sơ đồ trust boundary

Xét:

```text
Internet → Web container → /var/run/docker.sock → rootful dockerd → Docker host
```

Hãy nêu:

1. Thành phần nào xử lý input không tin cậy?
2. API nào được trao quyền cho Web container và có giới hạn hay không?
3. Vì sao Docker namespaces/cgroups không đủ bảo vệ host ở mô hình này?
4. Nếu Web image bị xâm nhập, những nhóm tài sản nào của host có thể chịu ảnh hưởng?
5. Đề xuất thiết kế **không cấp Docker socket cho Web**.

**Gợi ý:** Tách trusted scheduler/control plane sang daemon/VM cô lập và chỉ nhận job spec đã kiểm tra.

### Bài tập B — `:ro` có hạn chế HTTP POST không?

File Compose:

```yaml
# CHỈ phân tích, không chạy.
services:
  monitor:
    image: example/monitor:1.0
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
```

Giải thích khác biệt giữa read-only filesystem mount và read-only Docker API. Vì sao một process có quyền connect vẫn có thể yêu cầu daemon thực hiện state-changing actions nếu không có AuthZ? Hãy liệt kê **ít nhất ba kiểm soát thật sự** thay thế `:ro`.

### Bài tập C — `USER` và nhóm Docker

Một container chạy `USER 10001:10001`. Khi truy cập Docker socket, nó báo `Permission denied`. Người vận hành đề nghị `chmod 666` trên socket host hoặc đổi `user: root`.

Phân tích:

- Vì sao lỗi hiện tại có thể là dấu hiệu permission policy hoạt động?
- Nếu đổi quyền cho phép connect, phạm vi rootful daemon có thể mở rộng ra sao?
- Phương án nào giúp workload vẫn có được metadata cần thiết mà không cấp raw socket?
- Nếu ứng dụng thật sự cần một operation Docker API, ai nên được ủy quyền và qua lớp kiểm soát nào?

### Bài tập D — Rootless khác `userns-remap` ở đâu?

So sánh ba hệ thống:

1. Rootful daemon, containers mặc định.
2. Rootful daemon với `userns-remap`.
3. Rootless daemon dưới user không đặc quyền.

Đối với mỗi hệ thống, daemon chạy quyền gì trên host? Nếu client có **toàn quyền API** của daemon đó, phạm vi tác động nào còn cần xem xét? Vì sao rootless không có nghĩa “socket có thể public”?

### Bài tập E — CI runner chạy mã pull request

Một CI runner nhận PR từ người ngoài, trong khi Docker socket của runner trỏ tới daemon chạy staging và database containers.

Hãy lập threat model: nguồn mã không tin cậy, quyền runner, Docker API endpoint, secrets, registry, volumes và tác động xuyên project. Đề xuất một kiến trúc build thay thế dùng **ephemeral VM/runner hoặc isolated rootless builder** và kiểm soát release credentials.

### Bài tập F — Dashboard chỉ cần container health

Dashboard muốn hiển thị:

```text
service name
health status
last transition time
request count
```

Hãy thiết kế một collector/API chỉ xuất các fields cần thiết. Những Docker metadata nào không nên công khai mặc định? Vì sao đọc full `docker inspect` hoặc container logs có thể lộ secrets? Cần những negative tests nào để chứng minh dashboard không thể gọi raw Docker API?

### Bài tập G — Điều tra socket exposure từ Compose

Một project có nhiều Compose override files. Base file không chứa `/var/run/docker.sock`, nhưng một runtime container thực tế có mount:

```text
Type=bind
Source=/var/run/docker.sock
Destination=/tmp/daemon.sock
RW=false
```

Hãy nêu thứ tự kiểm tra `docker context`, effective Compose model, `-f` files, `include`/`extends`, `docker inspect .Mounts`, user identity và proxy/authorization. Vì sao chỉ grep `/var/run/docker.sock` theo **target** là chưa đủ?

### Bài tập H — Docker API HTTPS và mTLS

Docker daemon được cấu hình cho phép một client certificate kết nối qua HTTPS. Operator nói: “Đã dùng mTLS nên client không thể xóa container của project khác.”

Hãy giải thích:

- mTLS xác thực và bảo vệ **điều gì**?
- Nó có tự tạo RBAC trên từng Docker container/project không?
- Authorization plugin/gateway còn cần xét các trường nào?
- Vì sao private key/client cert phải được bảo vệ như quyền quản trị host?

### Bài tập I — Proxy chỉ cho HTTP GET

Một nhóm đặt proxy trước Docker socket và chỉ cho phương thức GET, rồi công bố đây là “least privilege”.

Phân tích:

- GET metadata/logs có thể chứa thông tin nhạy cảm gì?
- Proxy có chặn được **mọi** đường bypass tới raw socket không?
- API versioning, query/path normalization, upgraded connections có gây khó khăn gì?
- Cần những tests per-resource/per-principal nào?
- Nếu proxy không đáp ứng threat model, nên loại bỏ direct API access bằng kiến trúc nào?

### Bài tập J — Ứng phó sự cố host-level

Đội security phát hiện một container public-facing đã mount Docker socket của rootful production host trong nhiều tuần và image có dấu hiệu bị compromise.

Hãy xây runbook gồm:

1. Triage phạm vi daemon, container, service owner và API exposure.
2. Cô lập đường control-plane và bảo toàn evidence.
3. Xác định credentials, volumes, images và các workloads có nguy cơ.
4. Rotate/revoke tại issuers phù hợp.
5. Rebuild/redeploy trên host/runner tin cậy khi kết quả điều tra yêu cầu.
6. Gỡ raw socket, thêm authorization/segmentation và negative tests.
7. Audit, monitoring và post-incident improvements.

Vì sao chỉ `docker rm` container vi phạm **không đủ bằng chứng** rằng rootful host đã sạch?

### Bài tập K — Cấp quyền hợp lý cho auto-updater

Một auto-updater muốn tự pull image mới rồi restart các container production. Hãy phân biệt nhu cầu này với một monitoring service chỉ đọc trạng thái. Nêu các kiểm soát phải có: image provenance/digest, release approval, backup/rollback, trusted agent, IAM/credentials và audit. Khi nào nên chuyển nhiệm vụ sang CD pipeline thay vì chạy auto-updater có raw Docker socket trong cùng mạng Internet-facing services?

### Bài tập L — Phân loại khẳng định đúng/sai

| Khẳng định | Đánh giá |
| --- | --- |
| “Unix socket là điểm giao tiếp tới Docker Engine API.” | **Đúng** |
| “Socket `:ro` khiến tất cả Docker API POST bị từ chối.” | **Sai** |
| “Không cài Docker CLI nghĩa là container không thể nói chuyện qua socket.” | **Sai** |
| “Rootless Docker làm giảm quyền của daemon so với rootful.” | **Đúng**, trong phạm vi thiết kế |
| “`userns-remap` làm rootful Docker daemon thành non-root.” | **Sai** |
| “mTLS bảo vệ kênh nhưng không tự định nghĩa RBAC per-container.” | **Đúng** |
| “Docker `events` tự là forensic audit log đầy đủ cho mọi API request.” | **Sai** |
| “Có Docker socket thì phải xét quyền daemon, không chỉ UID trong container.” | **Đúng** |
| “Tên Compose project khác đồng nghĩa security isolation hoàn chỉnh.” | **Sai** |
| “Trusted deployer có thể cần Docker API nhưng phải được đối xử như control plane.” | **Đúng** |

### Thang tự đánh giá

| Năng lực | Bằng chứng đạt |
| --- | --- |
| Kiến trúc | Vẽ đúng Docker client → socket → daemon → runtime/host |
| Trust boundary | Giải thích khả năng root-equivalent của rootful daemon API |
| Mount semantics | Chứng minh bằng lập luận `:ro` không biến API thành read-only |
| Unix permissions | Đọc owner/group/mode mà không thay ACL |
| Rootless/userns | Phân biệt hai mô hình và quyền daemon tương ứng |
| Network access | Phân biệt Unix socket, SSH, TLS và API authorization |
| Compose security | Nhận diện source socket dù target path khác |
| Architecture | Đề xuất bỏ raw socket hoặc delegation có policy |
| Monitoring | Biết events/inspect chỉ là một phần evidence, không đủ audit |
| Incident response | Có kế hoạch cô lập, revoke, rebuild, verify và audit |
| Thực hành an toàn | Không mount socket vào untrusted container hoặc chạy breakout demo |

## 17. Kết luận

**Docker socket là một kênh điều khiển Docker Engine**, không phải một file dữ liệu thông thường. Khi một tiến trình trong container được cấp quyền kết nối socket của **rootful Docker daemon** và không có API authorization đủ hẹp, nó có thể yêu cầu daemon thao tác với **containers, images, volumes, networks và host mounts** với những đặc quyền không có sẵn trong container ban đầu. Vì vậy, một workload tưởng như bị hạn chế bởi namespaces, cgroups, `USER` non-root hay seccomp vẫn có thể trở thành con đường ảnh hưởng tới toàn Docker host.

Cần nhớ một phân biệt then chốt: **mount `docker.sock:ro` không biến Docker Engine API thành read-only**. `read_only: true` trên rootfs, `no-new-privileges` và `cap_drop` có thể harden process nhưng **không thay thế policy kiểm soát daemon**. Rootless Docker có thể giảm blast radius so với rootful; `userns-remap` chỉ remap container user trong khi daemon có thể vẫn chạy root. SSH và mTLS bảo vệ danh tính/kênh truyền, nhưng không tự cho client RBAC per-resource.

Cách tiếp cận tốt nhất là **không cấp Docker socket cho ứng dụng không thực sự cần quyền quản trị**. Khi cần automation, hãy tách trusted scheduler/collector/deployer, dùng các operations được kiểm soát bằng allowlist, authorization và audit, đồng thời cô lập workloads không tin cậy trên daemon/VM/runner riêng. Những service có quyền Docker Engine phải được quản trị như **control-plane components**: identity chặt chẽ, image provenance, secret rotation, network segmentation, monitoring và runbook khôi phục.

Quy trình thực hành an toàn của bài là **xác định daemon/context → quan sát socket permissions → kiểm tra quyền API thật → rà mounts/credentials → xây kiến trúc ít quyền → xác nhận negative tests và audit**. Không cần thử chiếm quyền host bằng cách mount root filesystem hay tạo privileged containers để hiểu rủi ro. Chính việc đánh giá và **không trao quyền quá mức ngay từ đầu** mới là kiểm soát quan trọng nhất.

## Tài liệu tham khảo

Các tài liệu dưới đây giúp đối chiếu các khẳng định theo **Docker Engine/Compose version và nền tảng** thực tế. Với các tính năng như AuthZ, remote API hoặc rootless, cần đọc caveats của phiên bản đang triển khai.

- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): bề mặt tấn công của Docker daemon và hệ quả cho phép client quản lý host resources.
- [Docker Docs — Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): Unix socket, SSH context, TLS/HTTPS, quản trị client certificates.
- [Docker Docs — Linux post-installation steps](https://docs.docker.com/engine/install/linux-postinstall/): Unix socket owner/group, đặc quyền nhóm Docker và các phương án vận hành non-root client.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): daemon và containers chạy trong user namespace không có quyền root host.
- [Docker Docs — Rootless mode tips](https://docs.docker.com/engine/security/rootless/tips/): đường dẫn rootless socket và runtime directory.
- [Docker Docs — User namespace remapping](https://docs.docker.com/engine/security/userns-remap/): remap container UID/GID trong khi rootful daemon vẫn được quản trị riêng.
- [Docker Docs — Access authorization plugin](https://docs.docker.com/engine/extend/plugins_authorization): AuthZ request policy, method/URI và những giới hạn với API/upgrade/gRPC.
- [Docker Docs — Docker Engine API reference](https://docs.docker.com/reference/api/engine/): API client–server, operations và versioned endpoints.
- [Docker Docs — Docker container run](https://docs.docker.com/reference/cli/docker/container/run/): bind mounts, read-only rootfs, runtime flags và tác động của host socket mount.
- [Docker Docs — Compose service specification](https://docs.docker.com/reference/compose-file/services/): `volumes`, `read_only`, `security_opt`, `cap_drop`, `privileged`, `user`, `group_add`.
- [Docker Docs — Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/): container runtime attributes và các tính năng engine API socket trong môi trường hỗ trợ.
- [Docker Docs — Compose trust model](https://docs.docker.com/compose/trust-model/): lý do Compose files từ nguồn không tin cậy cần được xem như mã có thể thay đổi host/resources.
- [Docker Docs — Docker inspect](https://docs.docker.com/reference/cli/docker/inspect/): cách kiểm tra runtime mount metadata, status và cấu hình đã áp dụng.
- [Docker Docs — Docker events](https://docs.docker.com/reference/cli/docker/system/events/): lifecycle events và giới hạn của việc chỉ dựa vào event stream.
- [OWASP Cheat Sheet Series — Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet): các khuyến nghị không cấp raw Docker socket cho untrusted containers, phân quyền, runtime hardening.
