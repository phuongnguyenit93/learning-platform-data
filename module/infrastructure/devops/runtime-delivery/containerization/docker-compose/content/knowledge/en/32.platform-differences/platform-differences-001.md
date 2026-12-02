# Phân biệt chạy trên Linux với Docker Desktop trên Windows hoặc macOS

> **Chương:** Khác biệt nền tảng  
> **Module:** DEVOPS_DOCKER_COMPOSE — Sử dụng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck. Thực hành dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo, xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố khi chạy.

Một nhóm viết `compose.yaml` trên Ubuntu: service API mount `./src` vào container, kết nối PostgreSQL qua hostname `db`, xuất HTTP ra `127.0.0.1:8080` và dùng volume cho dữ liệu. Khi một thành viên mở cùng repository trên macOS hoặc Windows với Docker Desktop, phần lớn câu lệnh vẫn giống nhau, nhưng file watcher chậm hơn, quyền truy cập tệp thay đổi, image không hỗ trợ kiến trúc CPU hoặc một đường dẫn host không được Docker daemon nhìn thấy. Điều đó không có nghĩa Docker Compose trên các hệ điều hành là ba ngôn ngữ khác nhau. Vấn đề là **cùng một Compose model được thực thi trên những kiến trúc host–daemon–filesystem–network khác nhau**.

Trên **Linux với Docker Engine local**, daemon và container Linux dùng trực tiếp kernel Linux của host. Trên **macOS**, Docker Desktop phải chạy Docker Engine/container Linux trong một môi trường Linux ảo hóa vì kernel macOS không chạy Linux container trực tiếp. Trên **Windows ở chế độ Linux containers**, Docker Desktop cũng dùng một backend Linux (thường là WSL 2 hoặc một lựa chọn ảo hóa được hỗ trợ). Windows còn có **chế độ Windows containers** khác với Linux containers; image Alpine/Linux không chạy trực tiếp ở chế độ đó.

Mục tiêu bài học là nhận diện chính xác tầng nào thay đổi, kiểm tra thay vì suy đoán, và xây dựng Compose stack dễ tái tạo từ laptop đến CI hoặc server Linux. Có lab dùng một image Python Linux, bind mount chỉ đọc, HTTP port loopback và một probe hiển thị hệ điều hành/kiến trúc **bên trong container**. Lab không cần quyền privileged, không chạm Docker socket, không dùng secrets hay dữ liệu thật.

## 1. Mục tiêu học tập và chuẩn bị

Sau bài học, bạn có thể:

1. Mô tả sự khác nhau giữa **host OS**, **Docker CLI**, **Docker Engine/daemon**, **Linux VM/backend** và **container OS**.
2. Giải thích vì sao cùng image Linux có thể chạy trên Ubuntu, Windows Docker Desktop và macOS Docker Desktop.
3. Phân biệt **Windows chạy Linux containers** với **Windows containers** và nhận biết image nào tương thích.
4. Kiểm tra `docker context`, `docker version`, `docker info`, `docker compose version` và architecture mà daemon báo.
5. Giải thích tại sao bind mounts trên Docker Desktop cần file sharing; tại sao đường dẫn trên client không tự xuất hiện trên remote daemon.
6. Nhận diện vấn đề đường dẫn POSIX/Windows/WSL, permissions, symbolic links, chữ hoa–thường, CRLF và file watching.
7. Phân biệt cổng **trong container**, cổng **publish trên Docker host**, `localhost` và `host.docker.internal`.
8. Đánh giá CPU/RAM/disk của Linux Engine so với resource budget của Linux VM trong Docker Desktop.
9. Hiểu `linux/amd64`, `linux/arm64`, multi-platform image, emulation và lựa chọn `platform` trong Compose.
10. Chạy và dọn lab bằng Bash hoặc PowerShell, so sánh những gì không đổi và những gì phụ thuộc nền tảng.
11. Thiết kế quy trình CI/test/production không lẫn giả định riêng của laptop vào Compose model.

**Chuẩn bị:** Docker Engine trên Linux hoặc Docker Desktop đã khởi động trên Windows/macOS, Docker Compose V2, quyền pull image `python:3.12-alpine` và một terminal. Nếu đang dùng Windows, cần bảo đảm daemon chạy ở **Linux containers mode** cho bài lab.

```bash
docker compose version
docker version
docker context show
docker info --format 'OSType={{.OSType}} Architecture={{.Architecture}} Engine={{.Name}}'
```

Ví dụ Bash phù hợp Linux, macOS Terminal và WSL/Git Bash. Với Windows PowerShell, cách tạo thư mục/đặt biến môi trường có cú pháp riêng; phần lab cung cấp cả hai. **Không chạy lab trên Docker context remote/production hoặc một daemon dùng chung không được phép thử nghiệm.**

## 2. Kiến trúc so sánh: cùng Linux container, khác nơi chạy daemon

### 2.1. Linux Docker Engine local

```text
Linux host: Ubuntu / Debian / Fedora / server Linux
┌───────────────────────────────────────────────┐
│ Terminal / Docker CLI / Docker Compose plugin │
│                  │ Docker API                 │
│                  v                            │
│ Docker Engine / containerd / runtime          │
│                  │                            │
│                  v                            │
│ Linux kernel + cgroups + namespaces           │
│        │                  │                   │
│        v                  v                   │
│  Linux container A   Linux container B        │
│                                               │
│ Host paths, network, volumes nằm trong host   │
└───────────────────────────────────────────────┘
```

Với Docker Engine cài **trực tiếp trên một Linux host**, container dùng kernel Linux của host; daemon quản lý network, mounts và resources thông qua các cơ chế Linux. Một đường dẫn `/home/dev/project` có thể vừa tồn tại trong terminal vừa nằm trên cùng host với daemon.

Điều đó **không bảo đảm** mọi Linux đều giống nhau. Kernel/cgroup version, rootless mode, SELinux/AppArmor, filesystem, distribution, Docker Engine version và chính sách mạng vẫn có thể khác. Một “Linux host” cũng có thể là **máy ảo cloud**, nên phần cứng vật lý không nhất thiết trùng host hệ điều hành.

### 2.2. macOS với Docker Desktop

```text
macOS host (Apple Silicon hoặc Intel)
┌───────────────────────────────────────────────┐
│ macOS Terminal + Docker CLI / Compose         │
│     │       host paths / ports / Desktop GUI  │
│     v                                         │
│ Docker Desktop integration + file sharing     │
│     │                                         │
│     v                                         │
│ Linux VM / virtualization backend             │
│  ┌─────────────────────────────────────────┐  │
│  │ Docker Engine + Linux kernel            │  │
│  │  ├─ Linux container web                 │  │
│  │  ├─ Linux container db                  │  │
│  │  └─ Docker-managed volumes              │  │
│  └─────────────────────────────────────────┘  │
└───────────────────────────────────────────────┘
```

Container Linux trên macOS chạy trên kernel Linux **trong VM**, không chạy trực tiếp trên kernel Darwin. Docker Desktop cung cấp cầu nối cho host paths, port publishing, CLI và network. Vì thế:

- `platform.system()` **bên trong Linux container** sẽ báo `Linux`, dù hệ điều hành máy là macOS.
- `localhost` trong container vẫn là **chính container**, không phải macOS.
- Path macOS như `/Users/dev/project` chỉ dùng được nếu Desktop có cơ chế file sharing phù hợp.
- Named volumes thường gắn với storage của Linux VM/daemon, không phải tự động thành thư mục tùy chọn nằm trong Finder.
- Máy Apple Silicon thường chạy image `linux/arm64` khi manifest hỗ trợ; image chỉ có `amd64` có thể cần emulation.

Không nên gọi macOS là “Linux host” chỉ vì `docker info` báo `OSType=linux`: thông số đó mô tả **daemon/server**, không mô tả kernel macOS.

### 2.3. Windows với Docker Desktop chạy Linux containers

```text
Windows host
┌─────────────────────────────────────────────────┐
│ PowerShell / Windows Terminal / IDE             │
│         │                                       │
│ Docker Desktop / Windows integration            │
│         │                 ┌──────────────────┐  │
│         │                 │ WSL distro       │  │
│         │                 │ bash + workspace │  │
│         │                 └─────────┬────────┘  │
│         v                           v           │
│ Linux backend (thường WSL 2 hoặc backend khác)  │
│   Docker Engine + Linux kernel                  │
│      ├─ Linux container web                     │
│      └─ Linux container db                      │
│ Windows paths/ports được chuyển qua integration │
└─────────────────────────────────────────────────┘
```

Với backend Linux, Docker CLI trên PowerShell và CLI trong WSL có thể đang kết nối **cùng Docker Desktop daemon**, nếu đã cấu hình integration đúng. Tuy nhiên shell và filesystem của chúng khác nhau:

- PowerShell dùng `$env:NAME`, đường dẫn Windows và lệnh hệ thống Windows.
- WSL Bash dùng `export NAME=...`, đường dẫn POSIX như `/home/user/project` hoặc `/mnt/c/...`.
- Linux container dùng path POSIX, lệnh Linux và kernel Linux, **không dùng** `C:\...` làm đường dẫn bên trong container.
- Một Windows host chạy Windows containers mode có semantics khác hoàn toàn, trình bày ở phần 4.

## 3. Bảng đối chiếu nhanh ba môi trường

| Thuộc tính | Linux Engine local | Docker Desktop macOS | Docker Desktop Windows, Linux containers |
|---|---|---|---|
| Host OS | Linux | macOS | Windows |
| Nơi chạy Docker Engine Linux | Trực tiếp trên Linux host | Linux VM/backend | Linux backend, thường WSL 2 hoặc lựa chọn ảo hóa được hỗ trợ |
| Kernel Linux container dùng | Kernel host Linux | Kernel Linux VM | Kernel Linux backend |
| `docker info OSType` khi chạy Linux containers | `linux` | `linux` | `linux` |
| Bind mount source | Filesystem Docker daemon host | Host path chia sẻ qua Desktop → Linux VM | Windows/WSL path qua Desktop integration → backend |
| Named volumes | Docker storage/driver trên Linux host | Backend/VM storage | Backend/VM storage |
| Host port publish | Network của Docker host Linux | Desktop chuyển tiếp ra macOS host | Desktop chuyển tiếp ra Windows host |
| `host.docker.internal` | Không mặc nhiên luôn có; có thể cần cấu hình | Thông thường được Desktop cung cấp | Thông thường được Desktop cung cấp cho Linux containers |
| Resource budget | RAM/CPU host/VM mà Engine chạy trên đó | Giới hạn/cài đặt của VM/backend Desktop | Giới hạn của WSL/VM backend và Desktop |
| CPU architecture | Theo server, thường amd64/arm64 | Intel amd64 hoặc Apple Silicon arm64 | Theo backend/hardware, thường amd64, cũng có trường hợp ARM |
| File watching | Thường gần native filesystem | Phụ thuộc cơ chế file sharing | Phụ thuộc vị trí WSL/NTFS và integration |
| Quyền tệp | Unix permissions/ACL/SELinux theo host | Quyền biểu diễn qua backend/file sharing | Windows ACL/WSL permissions được chuyển dịch qua backend |

**Không nên dùng bảng như quy định tuyệt đối của mọi phiên bản.** Docker Desktop, Engine, kernel, backend và quyền tổ chức có thể thay đổi theo version, edition và configuration. Hãy dùng `docker info`, `docker inspect` và phép thử tối thiểu trên **môi trường thật** để xác minh.

## 4. Windows containers và Linux containers là hai chế độ khác nhau

### 4.1. Image Linux không tự chạy trên Windows containers daemon

Docker images mang thông tin hệ điều hành và kiến trúc. Image `python:3.12-alpine` trong lab là **Linux image**. Nếu Docker Desktop trên Windows đang kết nối daemon ở **Windows containers mode**, daemon có thể báo:

```text
OSType=windows
```

Khi đó bạn không thể mặc định khởi chạy `python:3.12-alpine` như trên Linux. Một lỗi về platform/OS compatibility không phải lỗi cú pháp `compose.yaml`.

**Cách kiểm tra:**

```powershell
docker info --format 'OSType={{.OSType}} Architecture={{.Architecture}}'
docker version
docker compose version
```

Với bài lab, chỉ tiếp tục khi `OSType=linux`. Việc có thể chuyển đổi giữa Linux và Windows containers phụ thuộc phiên bản Docker Desktop, Windows edition và tính năng đã được cài; dùng tính năng chính thức nếu được hỗ trợ, không chỉnh Docker daemon của tổ chức khi chưa được phép.

### 4.2. Windows containers dùng mô hình riêng

Windows containers sử dụng Windows kernel/container images phù hợp với Windows; chúng có quy tắc tương thích build/version, process isolation hoặc Hyper-V isolation và nền tảng networking/filesystem riêng. Ví dụ lệnh `/bin/sh`, đường dẫn `/var/lib/...` hoặc image Alpine **không phải mô hình mặc định** để chạy Windows container.

Trong module Docker Compose này, các YAML/lab Linux được hiểu là **Compose trên Linux containers runtime**, kể cả khi người học gõ lệnh từ PowerShell. Nếu cần triển khai Windows containers thực, phải thiết kế image/command/path/healthcheck và CI riêng, không chỉ thay host OS.

### 4.3. Máy Mac không chạy Windows containers trực tiếp bằng Docker Desktop Linux mode

macOS Docker Desktop cung cấp môi trường Linux containers. Không thể đổi một Linux image sang Windows image chỉ bằng `platform: windows/amd64` rồi mong Linux daemon chạy được Windows kernel workloads. Với nhu cầu Windows containers, cần runtime/host hỗ trợ Windows containers và kiểm tra license/phiên bản tương ứng.

## 5. Kiểm tra Docker context, client OS và server OS

### 5.1. Chuỗi kiểm tra trước khi chạy Compose

```bash
docker context show
docker context ls
docker version
docker info --format 'Server={{.Name}} OSType={{.OSType}} Arch={{.Architecture}}'
docker compose version
```

**Giải thích:**

- `docker context show` giúp xác định context CLI đang chọn.
- `docker context ls` liệt kê contexts đã cấu hình; không có nghĩa mọi endpoint đều đang sống.
- `docker version` phân biệt Docker Client và Server; OS/architecture của chúng có thể khác.
- `docker info` phản ánh **daemon/server** mà CLI đang kết nối, không phải toàn bộ đặc điểm host người dùng.
- `docker compose version` giúp biết implementation/feature set Compose V2.

Nếu biến `DOCKER_HOST`/`DOCKER_CONTEXT` hoặc CI wrapper ghi đè endpoint, cần xét cả chúng cùng với context đã chọn. Không gửi toàn bộ environment hoặc nội dung endpoint có credential vào log công khai; chỉ ghi lại các thông tin chẩn đoán được phép.

### 5.2. Cùng terminal chưa chắc cùng daemon

Ví dụ:

```text
Laptop macOS / PowerShell
       |
       +-- Context A -> Docker Desktop local Linux Engine
       |
       +-- Context B -> Remote Linux host qua SSH
                             |
                             +-- Containers/volumes trên máy B
```

Nếu context chuyển từ A sang B, lệnh `docker compose up` có thể tạo container tại B. Port `127.0.0.1:18091` được publish **trên Docker host B**, không tự mở trên laptop A. Một bind source ở workspace laptop cũng **không được copy qua SSH context**.

Trước mọi bước chạy hoặc xóa tài nguyên:

1. Xác nhận Docker context và daemon name.
2. Xác nhận Compose project name (`-p`/`COMPOSE_PROJECT_NAME`).
3. Xác nhận đúng file `-f`/profile/`--env-file`.
4. Chỉ thao tác trên môi trường được phép.

## 6. Đường dẫn và bind mounts: khác biệt gây lỗi thường gặp nhất

### 6.1. Bind mount truy cập filesystem phía daemon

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

Compose chuẩn hóa relative path ở phía cấu hình. Nhưng Docker daemon/runtime mới là nơi thực hiện mount. Với Linux Engine local, `./fixtures` thường nằm trong cùng filesystem host. Với Desktop, cơ chế file sharing nối workspace Windows/macOS/WSL tới Linux backend. Với remote Engine không có cầu nối đó, client-side source không tự chuyển tới remote.

### 6.2. Relative path trong multi-file Compose

Giả sử:

```text
repo/
  compose.yaml
  fixtures/
  deploy/
    compose.dev.yaml
```

Nếu `deploy/compose.dev.yaml` thêm:

```yaml
services:
  web:
    volumes:
      - ./fixtures:/fixtures:ro
```

và lệnh thực là:

```bash
docker compose -f compose.yaml -f deploy/compose.dev.yaml config
```

thì relative paths trong bộ file theo các quy tắc của Compose được xác định từ **base Compose file/project directory** (thường từ file đầu tiên), không mặc nhiên từ directory của riêng file override. `--project-directory` có thể ảnh hưởng base. Luôn xem source path **đã resolve** và môi trường daemon, không đoán từ vị trí terminal hoặc file override.

### 6.3. `create_host_path: false` giúp fail sớm

Short syntax như:

```yaml
volumes:
  - ./fixture:/fixtures:ro
```

có thể tự tạo một **thư mục host rỗng** khi source chưa tồn tại, che lỗi gõ nhầm `fixture` thay vì `fixtures`. Long syntax:

```yaml
volumes:
  - type: bind
    source: ./fixtures
    target: /fixtures
    read_only: true
    bind:
      create_host_path: false
```

yêu cầu không tự tạo host source khi thiếu. Điều này rất hữu ích cho config, file fixture và tài liệu cần có sẵn. `docker compose config --quiet` vẫn **không đảm bảo** source có quyền/đúng dữ liệu trên Docker host; cần kiểm tra khi tạo container và thông qua `docker inspect .Mounts`.

### 6.4. Windows và WSL dùng đường dẫn khác nhau

| Ngữ cảnh | Ví dụ source host | Lưu ý |
|---|---|---|
| Linux terminal | `/home/alice/repo/fixtures` | POSIX path trên máy daemon nếu local |
| macOS Terminal | `/Users/alice/repo/fixtures` | Desktop cần chia sẻ path tới Linux VM |
| Windows PowerShell | `C:\Users\Alice\repo\fixtures` | Windows path parsing, share/integration và drive |
| WSL Bash trong distro | `/home/alice/repo/fixtures` | Linux path trong WSL, Desktop integration |
| WSL Bash trên ổ C | `/mnt/c/Users/Alice/repo/fixtures` | File trên NTFS qua WSL, có thể khác performance/permissions |
| Remote Linux daemon | `/srv/app/fixtures` | Source **phải tồn tại ở remote daemon host** |

Dùng `./fixtures` trong cùng repository khi có thể để giảm hard-coded host paths. Nhưng relative path **không bảo đảm** môi trường remote có dữ liệu tương ứng.

**Windows short syntax có dấu hai chấm của ổ đĩa** nên long syntax với `type: bind`/`source`/`target` thường dễ đọc/ít nhầm hơn. Không ghi `C:\...` làm đường dẫn **target trong Linux container**.

### 6.5. Filesystem sharing cần được kiểm tra trên Desktop

Nếu container không thấy file:

- Trên macOS/Windows, xem workspace có thuộc vùng file sharing hoặc integration mà Docker Desktop cho phép không.
- Trên WSL, kiểm tra distro nào đã được bật integration.
- Xác nhận quyền đọc path/file của user trong container.
- Kiểm tra file là file, không phải directory/symlink trỏ ra ngoài phạm vi.
- Xem `docker inspect --format '{{json .Mounts}}' CONTAINER_ID` để biết runtime source.
- Không chữa bằng `privileged: true` hoặc mount toàn bộ home directory.

**Bind mount là quyền truy cập tới dữ liệu host**, không chỉ là mẹo hot-reload; cần quản lý quyền và dữ liệu nhạy cảm trên mọi nền tảng.

## 7. Named volumes, dữ liệu bền vững và vị trí lưu khác nhau

### 7.1. Named volume không giống thư mục workspace

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data: {}
```

Đây là **fragment minh họa**, chưa đủ bootstrap PostgreSQL để chạy độc lập. Docker-managed named volume giúp dữ liệu tồn tại khi container được recreate nếu đúng quy trình và không xóa volume. Nhưng nơi lưu thực:

- Linux Engine local: Docker volume driver quản lý dưới filesystem daemon host.
- Docker Desktop: thường gắn với storage của Linux VM/backend.
- Remote Engine: dữ liệu thuộc daemon/volume backend **của remote host**.

Đừng mở Finder/File Explorer rồi suy rằng phải thấy một directory `db_data` ngay cạnh source code. Cũng đừng sửa trực tiếp data directory PostgreSQL đang chạy chỉ vì đã tìm được đường lưu volume.

### 7.2. `down` và `down --volumes` có tác động khác nhau

`docker compose down` thường xóa container/network của project, **giữ named volumes** theo mặc định. `docker compose down --volumes` có thể xóa named volumes được Compose quản lý và anonymous volumes liên quan theo quy tắc lệnh. Không dùng `--volumes` với stack có dữ liệu quan trọng nếu chưa được xác nhận ownership và backup.

**Xóa Docker Desktop VM hoặc reset dữ liệu Desktop** có thể gây mất Docker-managed state, dù Compose file và source code còn trên host. Cần chính sách backup/restore, không coi Desktop VM là storage production.

### 7.3. Bind mount và named volume dùng cho mục tiêu khác nhau

| Nhu cầu | Thường nên chọn | Lý do |
|---|---|---|
| Source code dev/hot-reload | Bind mount hoặc Compose Watch | Sửa file từ editor host |
| PostgreSQL data | Named volume/managed storage | Không gắn chặt vào path workspace |
| File cấu hình runtime | Configs/secrets/readonly mount tùy policy | Kiểm soát ownership và quyền |
| File được đóng gói cùng release | Image đã build/kiểm chứng | Di động theo image digest |
| Dữ liệu tạm không cần giữ | tmpfs hoặc ephemeral path | Giảm dữ liệu bền vững không cần thiết |
| Dữ liệu chia sẻ nhiều host | Storage/DB/object store phù hợp | Local volume không tự replication giữa host |

Named volume di động về **cách khai báo**, không di động tự động về **bytes dữ liệu**.

## 8. Networking: ba khái niệm `localhost` dễ bị lẫn

### 8.1. Trong container, `localhost` là container

```text
Windows/macOS/Linux host
   |
   +-- Docker container api
   |     127.0.0.1 -> chính api container
   |     db:5432   -> service db trong Compose network
   |
   +-- Docker container db
         127.0.0.1 -> chính db container
```

Một API trong container muốn kết nối PostgreSQL service `db` phải dùng `db:5432` (với app config đúng), **không dùng `localhost:5432`**, dù API và DB đang chạy trên cùng Docker Desktop/Linux host.

### 8.2. Port publish ánh xạ container port ra Docker host

```yaml
services:
  web:
    image: python:3.12-alpine
    ports:
      - "127.0.0.1:18091:8000"
```

Ý nghĩa mong muốn:

- Container nghe port `8000`.
- Docker publish trên interface loopback `127.0.0.1` của host Docker theo khả năng runtime.
- Linux Engine local: thử từ host Linux `http://127.0.0.1:18091`.
- Docker Desktop: phần chuyển tiếp mạng của Desktop thường làm endpoint truy cập được từ Windows/macOS host `http://127.0.0.1:18091`.
- Remote context: port được mở **tại remote daemon host**, không tự mở trên laptop chạy CLI.

Không nhầm:

```yaml
ports:
  - "18091:8000"
```

với loopback-only. Nếu **không chỉ rõ host IP**, Docker có thể publish trên nhiều interface theo daemon/network configuration; cần review security/firewall. Một port bind loopback vẫn có thể chịu ảnh hưởng của proxy/tunnel, local users và đặc điểm phiên bản runtime; không coi nó là biện pháp bảo mật duy nhất cho dữ liệu nhạy cảm.

### 8.3. `host.docker.internal` dùng cho chiều container → host

Docker Desktop thường cung cấp DNS name:

```text
host.docker.internal
```

để một Linux container truy cập một **dịch vụ chạy trên host** thông qua mạng được Desktop cung cấp. Đây **không** phải hostname dành để giao tiếp giữa hai service Compose: với `api` và `db` trong một Compose network, dùng tên service `db`.

Trên Linux Engine thông thường, `host.docker.internal` **không mặc nhiên luôn được định nghĩa**. Với Engine/Compose hỗ trợ `host-gateway`, một phương án có kiểm soát là:

```yaml
services:
  client:
    image: python:3.12-alpine
    extra_hosts:
      - "host.docker.internal:host-gateway"
```

Đây là **fragment minh họa**, không cần cho lab. Nó tạo ánh xạ host name qua gateway mà Docker hỗ trợ; vẫn phải bảo đảm dịch vụ host **đang lắng nghe ở địa chỉ mà container thực sự truy cập được**, firewall cho phép, và không expose dịch vụ nhạy cảm tùy tiện. Dịch vụ host chỉ bind `127.0.0.1` không nhất thiết được truy cập qua gateway IP.

### 8.4. `network_mode: host` khác theo nền tảng

Trên Linux Engine phù hợp, host networking dùng network namespace của host Linux; container không còn ý nghĩa port mapping thông thường như bridge network. Trên Docker Desktop, host networking **chỉ được hỗ trợ trong những phiên bản/chế độ có tính năng tương ứng và có giới hạn riêng** vì daemon nằm trong Linux VM/backend. Không giả định `network_mode: host` trên macOS/Windows giống 100% với Linux Engine native.

Ứng dụng thông thường nên ưu tiên bridge network/Compose DNS và `ports` cần thiết. Chỉ dùng host networking khi có yêu cầu rõ, đã xác minh version và security/network semantics.

### 8.5. IPv4, IPv6, DNS và VPN

Khác biệt nền tảng có thể xuất hiện ở:

- Docker Desktop VPN/proxy integration và network route qua VM.
- DNS resolver của host/VM khác; search domain nội bộ có thể không đến container như mong đợi.
- IPv6 hỗ trợ/địa chỉ publish thay đổi theo daemon/network settings.
- Corporate firewall/endpoint security chặn port forwarding hoặc registry.
- Mạng remote daemon nằm ở subnet/VPC khác laptop.

Khi gặp lỗi “Linux chạy nhưng Desktop fail”, đừng vội sửa container `localhost` thành IP của laptop. Kiểm tra DNS, gateway, `docker network inspect` (trên project được phép), firewall và đúng chiều kết nối.

## 9. RAM, CPU, disk và cgroups: giới hạn nằm ở đâu?

### 9.1. Linux Engine local

Container chạy trong kernel Linux host/VM đang dùng; giới hạn `mem_limit`, `cpus` và PIDs được Engine/kernel áp dụng khi hỗ trợ. Khả năng sử dụng thực tế còn phụ thuộc container khác, workload hệ thống, swap, disk I/O và cgroup configuration.

```yaml
services:
  web:
    image: python:3.12-alpine
    mem_limit: 256m
    cpus: 0.5
```

Đây là fragment về tài nguyên, không mô tả CPU/RAM được **cấp trước**. `mem_limit` đặt giới hạn, còn `cpus` điều tiết CPU theo cơ chế hỗ trợ. Không coi số `docker stats` của một container là tổng mức RAM của cả host.

### 9.2. Docker Desktop có budget của Linux VM/backend

Trên macOS/Windows, các Linux containers cùng cạnh tranh bên trong Linux VM/backend. Nếu VM được giới hạn ít RAM hoặc disk, host laptop dù có RAM trống vẫn có thể thấy Docker container OOM, build chậm hoặc pull image fail do dung lượng backend.

Điều kiện giới hạn CPU/RAM/swap/disk có thể được điều chỉnh trong Docker Desktop settings hoặc cấu hình backend WSL theo sản phẩm/phiên bản. **Không có một vị trí menu hoặc thông số mặc định phổ quát cho mọi Docker Desktop version**.

**Không chỉnh tài nguyên, reset VM hoặc xóa Docker Desktop data trên máy đang có volume quan trọng** mà chưa có backup và quyền thay đổi. Thay đổi budget VM có thể gây restart/recreate backend, ảnh hưởng toàn bộ containers dùng chung Desktop.

### 9.3. Số liệu và cách kiểm tra

```bash
docker info --format 'CPUs={{.NCPU}} MemTotalBytes={{.MemTotal}}'
docker stats --no-stream
docker compose ps -a
```

`docker info` phản ánh thông tin của **Docker daemon/backend**, có thể khác tổng tài nguyên của Windows/macOS. `docker stats` phản ánh từng container tại thời điểm lấy mẫu và cách Docker hiển thị memory/cache; không phải dữ liệu lịch sử peak.

Nếu cùng Compose stack chạy tốt trên Linux server nhưng OOM trên laptop, kiểm tra `MemTotal` daemon và hard memory limits trước khi kết luận code bị memory leak. Nếu container exit 137, cần đối chiếu `OOMKilled`/Docker events: SIGKILL vì lý do khác cũng có thể exit 137.

### 9.4. Dữ liệu và storage backend

Build cache, images và named volumes sử dụng disk mà daemon quản lý. Với Docker Desktop, lượng storage còn lại **trong backend** và lượng storage còn lại trên ổ host có thể không được thể hiện bằng cùng một chỉ số. `docker system df` giúp xem object Docker chiếm chỗ, nhưng không thay thế chẩn đoán filesystem host/VM.

Không chạy `docker system prune -a --volumes` để chữa một lỗi disk đầy trên máy dùng chung: nó có thể xóa cache/image/volume của dự án khác. Áp retention/cleanup có ownership rõ.

## 10. CPU architecture và image multi-platform

### 10.1. Host architecture ảnh hưởng image được chọn

Ví dụ:

```text
Linux x86_64 server           -> thường linux/amd64
Mac Intel                     -> Docker Linux/amd64
Mac Apple Silicon             -> Docker Linux/arm64
Windows laptop x86_64 + WSL2  -> thường linux/amd64
Windows ARM machine           -> tùy backend, thường linux/arm64 khi hỗ trợ
```

Một image tag có thể trỏ tới **multi-platform index** gồm nhiều manifest:

```text
python:3.12-alpine
       |
       +-- linux/amd64 -> image cho CPU x86_64
       |
       +-- linux/arm64 -> image cho ARM64
       |
       +-- các platform khác nếu publisher cung cấp
```

Docker chọn manifest phù hợp với daemon/platform khi image hỗ trợ. Một tag giống nhau **không có nghĩa** container trên ARM64 và AMD64 có cùng local image ID; chúng có thể là hai image config khác nhau dưới cùng một multi-platform index.

### 10.2. Kiểm tra architecture trước khi sửa YAML

```bash
docker info --format 'DaemonArch={{.Architecture}} OSType={{.OSType}}'
docker image inspect --format '{{.Os}}/{{.Architecture}}' python:3.12-alpine
```

Lệnh `docker image inspect` chỉ chạy khi image **đã tồn tại local**; nếu chưa pull thì lệnh báo không tìm thấy. Có thể pull image được phép trước. Lệnh trên cho biết platform của image local, **không liệt kê mọi platform trên registry**.

Để xem manifest/platforms ở registry khi có mạng và công cụ phù hợp:

```bash
docker buildx imagetools inspect python:3.12-alpine
```

Không buộc mọi người chạy cùng local image config ID nếu họ ở hai kiến trúc khác nhau; kiểm tra digest index/release và platform manifest được chọn.

### 10.3. `platform` có thể ép kiến trúc nhưng cần thận trọng

```yaml
services:
  web:
    image: example/web:release
    platform: linux/amd64
```

Ví dụ cấu trúc. Trên Mac Apple Silicon, ép `linux/amd64` có thể yêu cầu emulation/hỗ trợ runtime tương ứng. Điều này có thể chậm hơn native arm64 và **không phải mọi binary/syscall/toolchain đều tương thích hoặc có hiệu năng tốt**.

**Không đặt `platform: linux/amd64` lên toàn bộ project chỉ để xử lý một image lỗi**. Tốt hơn là chọn image multi-platform, build/publish đúng architecture, kiểm tra dependency native modules và benchmark. Với image có `linux/arm64` native, để runtime chọn platform phù hợp thường hợp lý hơn.

### 10.4. Multi-stage build và compiled dependencies

Những vấn đề thường chỉ xuất hiện khi đổi kiến trúc:

- Python wheels có native C extensions chỉ cung cấp cho một architecture.
- Node.js native addons, Java JNI libraries hoặc Go binary build sai `GOARCH`.
- Dockerfile tải binary `amd64` bằng URL hard-code.
- CMake/build tools dùng architecture của builder thay vì target.
- Scanner/provenance/test chỉ chạy trên một platform rồi deploy platform khác.

Trong pipeline release, dùng Buildx multi-platform khi cần, có CI tests **cho các target architecture quan trọng** và lưu digest/provenance. Cùng source code không tự bảo đảm binary ARM64 hoạt động như AMD64.

## 11. Filesystem semantics: case, CRLF, executable bit và file watching

### 11.1. Case sensitivity

Trên nhiều filesystem macOS/Windows, tên `Config.json` và `config.json` có thể được xử lý không phân biệt hoa/thường; Linux filesystem điển hình thì phân biệt. Một Dockerfile:

```dockerfile
COPY config.json /app/config.json
```

có thể gặp lỗi khi source thực là `Config.json` và build context chuyển từ host không phân biệt hoa/thường sang Linux CI. Kiểm tra **tên file theo đúng chữ hoa/chữ thường** trong Git và build context, không sửa code chỉ để chạy trên laptop.

### 11.2. CRLF và shebang

Một script Linux có:

```bash
#!/bin/sh
echo "ready"
```

Nếu file được checkout với CRLF, khi container thực thi trực tiếp, kernel có thể hiểu interpreter path là `/bin/sh\r` (có ký tự carriage return sau `sh`) và báo lỗi kiểu `bad interpreter` hoặc `not found`, dù nội dung trông đúng trong editor.

Gợi ý dùng `.gitattributes` cho script Linux:

```gitattributes
*.sh text eol=lf
Dockerfile text eol=lf
```

Đây là ví dụ nội dung file quản lý repository, **không phải file được worker tạo trong lần này**. Khi cần sửa line endings, nên sửa source/checkout policy, không thay đổi image liên tục hoặc cấp privileged.

### 11.3. Executable bit và ownership

Linux tôn trọng mode bits, UID/GID/ACL. Windows NTFS và file sharing của Desktop có thể **biểu diễn** quyền Unix khác với Linux filesystem native. Trên WSL, mount `/mnt/c` và Linux ext4 distro có thể khác permissions/executable bit.

Nếu `./scripts/start.sh` chạy ở Ubuntu nhưng `Permission denied` trên Desktop:

1. Kiểm tra file có tồn tại tại đúng bind mount source không.
2. Kiểm tra line endings và shebang.
3. Kiểm tra Unix executable bit và permissions trong container.
4. Kiểm tra mount `read_only`, filesystem sharing, UID/GID và user namespace.
5. Chỉ điều chỉnh permission cần thiết; tránh `chmod -R 777` hoặc chạy root một cách mặc định.

### 11.4. File watcher và hiệu năng I/O

Bind mount source code rất tiện cho hot reload. Nhưng trên Linux local, file events thường đi qua kernel filesystem trực tiếp; trên Docker Desktop chúng có thể đi qua lớp chuyển tiếp từ host/WSL/VM. Do đó:

- Một số watcher nhận sự kiện chậm hoặc thiếu sự kiện.
- Toolchain Node/Python/Java đọc hàng nghìn tệp nhỏ có thể chậm.
- Event semantics cho rename/atomic replace có thể khác.
- Nơi đặt repository trên **WSL ext4** so với `/mnt/c` có thể ảnh hưởng hiệu năng.

Giải pháp tùy workflow: để source trong WSL filesystem khi phù hợp, tránh bind mount những thư mục quá lớn, giữ dependency cache ở named volume hoặc dùng `docker compose watch`/sync khi version hỗ trợ.

**Không mặc định** dùng polling interval thật thấp để chữa watcher vì có thể làm CPU/Disk I/O tăng mạnh; nên xác định tầng gây lỗi trước.

## 12. Healthcheck, process và shell: host Windows không biến container thành Windows

### 12.1. `CMD-SHELL` trong Linux container vẫn là shell Linux

```yaml
services:
  web:
    image: python:3.12-alpine
    healthcheck:
      test: ["CMD-SHELL", "test -f /fixtures/marker.txt"]
```

Dù gõ `docker compose up` từ PowerShell, Docker chạy healthcheck **trong container**. Với Linux container, `CMD-SHELL` dùng shell của Linux image theo runtime, không chạy PowerShell của host. Nếu image distroless không có shell, healthcheck `CMD-SHELL` có thể fail; dùng `CMD` với executable có sẵn.

### 12.2. `SIGTERM` và graceful shutdown

Compose `stop`/`down` điều khiển container process thông qua runtime. Với Linux container, ứng dụng cần xử lý `SIGTERM` và thời gian `stop_grace_period` phù hợp nếu có request/job đang chạy. Docker Desktop Windows/macOS **không tự biến** tín hiệu container Linux thành sự kiện PowerShell/macOS process trực tiếp.

Không nhầm:

- **CTRL+C của terminal**: tín hiệu/interrupt ở shell/client, có thể dẫn tới lệnh Compose ngắt.
- **Stop container**: Docker gửi signal stop theo configuration và có thể buộc kill sau timeout.
- **Đóng Docker Desktop/tắt VM**: có thể ảnh hưởng toàn bộ containers và named volumes; không mô phỏng bằng cách tắt máy khi đang có dữ liệu thật.

### 12.3. Readiness không phải proof môi trường giống nhau

HTTP healthcheck pass trên cả Linux và Desktop chỉ chứng minh **phép thử đó** thành công. Nó không chứng minh DB auth/TLS, permission, file sharing performance, CPU architecture, log retention hoặc dữ liệu bền vững giống nhau. Cần test nghiệp vụ và kiểm thử tích hợp có định nghĩa rõ.

## 13. Compose model và interpolation: file chung, input từng môi trường khác

### 13.1. Compose V2 dùng cùng một cú pháp cốt lõi

```yaml
services:
  api:
    image: example/api:demo
    environment:
      APP_ENV: "${APP_ENV:-development}"
    ports:
      - "127.0.0.1:${HOST_PORT:-18091}:8080"
```

Biến `APP_ENV`/`HOST_PORT` được Compose nội suy từ môi trường gọi lệnh hoặc nguồn env theo quy tắc. Nhưng **cú pháp cấp biến ở host shell khác nhau**:

| Mục tiêu | Bash/zsh (Linux/macOS/WSL) | PowerShell |
|---|---|---|
| Đặt biến session | `export HOST_PORT=18092` | `$env:HOST_PORT = "18092"` |
| Xem biến | `printf '%s\n' "$HOST_PORT"` | `$env:HOST_PORT` |
| Xóa biến session | `unset HOST_PORT` | `Remove-Item Env:HOST_PORT` |
| Chạy lệnh | `docker compose up -d` | `docker compose up -d` |

Không copy dòng Bash `HOST_PORT=18092 docker compose up -d` rồi chạy nguyên trong PowerShell 5.1. Shell chỉ ảnh hưởng **cách bạn gọi CLI**; bản thân Compose YAML không trở thành PowerShell script.

### 13.2. `.env`, `--env-file` và `env_file` không đồng nhất

`.env` hoặc `--env-file` cấp dữ liệu cho **Compose interpolation**; `env_file` là cấu hình của service để đưa biến vào môi trường container. Quy tắc ưu tiên của chúng khác và có thể bị shell environment ghi đè.

Hãy dùng:

```bash
docker compose config --quiet
docker compose config --services
docker compose config --profiles
```

để kiểm tra model ở mức phù hợp. Nếu cần xem `config --format json`, dùng môi trường được phép và **lọc/redact secrets**. Đừng in toàn bộ output vào CI public logs vì các giá trị environment có thể đã được nội suy.

### 13.3. Nền tảng không thay thế kiểm tra cấu hình hiệu lực

File base có thể bind loopback nhưng override dev/CI thêm public port hoặc bind mount source. Với nhiều `-f`, profile, `--env-file` và project name:

```bash
docker compose -f compose.yaml -f compose.dev.yaml --env-file env/dev.env config --quiet
```

Đây là **lệnh ví dụ** dành cho repository thật có các file tương ứng, không thuộc lab. Cần review **chính tổ hợp được triển khai**; `config --quiet` hợp lệ không chứng minh bảo mật hay host source đã tồn tại.

## 14. Lab: quan sát Linux container từ Linux, Windows và macOS

### 14.1. Mục tiêu và ranh giới an toàn

Lab chỉ chạy Linux containers và dùng **một image official Python**:

- `web`: phục vụ `fixtures/marker.txt` qua HTTP; file được bind mount **chỉ đọc**, chỉ publish trên loopback host.
- `probe`: service one-shot thuộc profile `probe`, in OS/architecture/UID/hostname của **container** và nội dung file được mount.

Lab giúp quan sát:

1. Container OS đều là `Linux` khi daemon chạy Linux containers.
2. `platform.machine()` có thể là `x86_64` hoặc `aarch64` tùy architecture image/runtime.
3. Mỗi laptop có **fixtures từ filesystem host riêng**, dù YAML/image giống.
4. Host thay file thì container thấy dữ liệu mới, nhưng dữ liệu đó **không nằm trong image**.
5. `docker inspect .Mounts` hiển thị nguồn/mode của bind mount; đường dẫn có thể khác giữa Linux và Docker Desktop.

**An toàn:** Chỉ lab trên daemon local/Desktop được phép; không chạy trên production/remote context. Không có database, named volumes, privileged, Docker socket hay mount thư mục cá nhân chứa secrets. Không thử tắt Docker daemon/VM để chứng minh sự khác biệt.

### 14.2. Cấu trúc thư mục lab

```text
compose-platform-lab/
  compose.yaml
  fixtures/
    marker.txt
```

**Bash trên Linux/macOS/WSL:**

```bash
mkdir -p compose-platform-lab/fixtures
cd compose-platform-lab
printf 'source=local-workspace\n' > fixtures/marker.txt
```

**Windows PowerShell:**

```powershell
New-Item -ItemType Directory -Force compose-platform-lab/fixtures
Set-Location compose-platform-lab
Set-Content -Path fixtures/marker.txt -Value "source=local-workspace" -Encoding ascii
```

Dữ liệu chỉ chứa ASCII giả để tránh khác biệt BOM/encoding giữa PowerShell 5.1 và Bash. Khi muốn dùng UTF-8 có dấu trong dự án thật, hãy chủ động chọn encoding, newline và cách parser xử lý, thay vì phụ thuộc mặc định shell.

### 14.3. File `compose.yaml` hoàn chỉnh

```yaml
services:
  web:
    image: python:3.12-alpine
    user: "65534:65534"
    read_only: true
    cap_drop: [ALL]
    security_opt:
      - "no-new-privileges:true"
    environment:
      PYTHONDONTWRITEBYTECODE: "1"
    command:
      - python
      - -B
      - -m
      - http.server
      - "8000"
      - --bind
      - "0.0.0.0"
      - --directory
      - /fixtures
    volumes:
      - type: bind
        source: ./fixtures
        target: /fixtures
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:${HOST_PORT:-18091}:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -B
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/marker.txt', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 3s
    restart: "no"

  probe:
    image: python:3.12-alpine
    profiles: ["probe"]
    user: "65534:65534"
    read_only: true
    cap_drop: [ALL]
    security_opt:
      - "no-new-privileges:true"
    command:
      - python
      - -B
      - -c
      - |
        import json
        import os
        import platform
        import socket
        from pathlib import Path

        p = Path("/fixtures/marker.txt")
        data = {
            "container_os": platform.system(),
            "container_arch": platform.machine(),
            "container_host": socket.gethostname(),
            "uid": os.getuid(),
            "marker": p.read_text(encoding="utf-8").strip(),
        }
        print(json.dumps(data, ensure_ascii=False), flush=True)
    volumes:
      - type: bind
        source: ./fixtures
        target: /fixtures
        read_only: true
        bind:
          create_host_path: false
    restart: "no"
```

**Vì sao lab dùng những cấu hình này?**

| Chi tiết | Mục đích |
|---|---|
| `python:3.12-alpine` | Linux image dùng được trên platform mà registry cung cấp |
| `user: "65534:65534"` | Non-root để quan sát permission nhất quán |
| `read_only: true` | Hạn chế ghi rootfs; Python chạy với `-B` không cần tạo bytecode |
| `cap_drop: [ALL]` | Hạn chế capabilities Linux không cần thiết |
| `./fixtures` bind read-only | Thể hiện phụ thuộc host filesystem |
| `create_host_path: false` | Không âm thầm tạo host directory nếu đường dẫn sai |
| `127.0.0.1:...` | Chỉ publish endpoint thử nghiệm qua host loopback theo runtime |
| `probe` thuộc profile | Không tự chạy probe khi `up -d web` |
| `/ready` không có | Healthcheck lab kiểm tra HTTP đọc `marker.txt`, không phải database/application readiness phức tạp |

Không khai báo `platform: linux/amd64` để runtime tự chọn architecture phù hợp. Nếu một platform chưa có image tương thích, ghi nhận lỗi và phân tích manifest/runtime; không ép emulation toàn stack tùy tiện.

## 15. Chạy lab và ghi nhận khác biệt thực tế

### 15.1. Kiểm tra daemon trước khi khởi động

Tại thư mục `compose-platform-lab`:

```bash
docker context show
docker info --format 'OSType={{.OSType}} Arch={{.Architecture}} CPUs={{.NCPU}} MemBytes={{.MemTotal}}'
docker compose -p platform-compare config --quiet
docker compose -p platform-compare config --services
```

**Điều kiện để tiếp tục:** `OSType=linux`, daemon local/Desktop được phép, `fixtures/marker.txt` tồn tại và Docker Engine có quyền đọc source. Nếu context remote hoặc Windows containers, dừng và kiểm tra điều kiện, không chạy lab mù quáng.

Trên Bash:

```bash
test -f fixtures/marker.txt
cat fixtures/marker.txt
```

Trên PowerShell:

```powershell
Test-Path -Path fixtures/marker.txt -PathType Leaf
Get-Content fixtures/marker.txt
```

**Chú ý:** `config --quiet` có thể pass dù source bị sai permission/file sharing. Kiểm tra nguồn ngoài container và khi runtime start.

### 15.2. Khởi động HTTP viewer

```bash
docker compose -p platform-compare up -d web
docker compose -p platform-compare ps -a
docker compose -p platform-compare logs --no-color --tail=30 web
```

Khi chưa có image, Docker có thể pull từ registry; pull cần mạng và registry access. Khi container `web` sẵn sàng, thử từ **chính máy local/Desktop host**.

**Linux/macOS/WSL Bash:**

```bash
curl -fsS http://127.0.0.1:18091/marker.txt
```

**PowerShell trên Windows:**

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:18091/marker.txt"
```

Kết quả kỳ vọng:

```text
source=local-workspace
```

Nếu request fail ngay sau `up -d`, container có thể chưa mở listener; xem `ps -a`, logs và healthcheck trước khi thử lại. Docker Desktop có thể cần cấu hình file sharing hoặc firewall/port forwarding phù hợp.

Nếu cổng 18091 đã bận, hãy chọn cổng loopback khác và **giữ biến HOST_PORT nhất quán** cho mọi lệnh:

```bash
# Bash/zsh/WSL:
export HOST_PORT=18092
docker compose -p platform-compare up -d web
curl -fsS http://127.0.0.1:18092/marker.txt
```

PowerShell tương đương đặt `$env:HOST_PORT = "18092"` rồi chạy `docker compose -p platform-compare up -d web`, dùng URL port 18092. Không đổi thành `0.0.0.0` chỉ vì xung đột host port.

### 15.3. Chạy probe one-shot trong Linux container

```bash
docker compose -p platform-compare --profile probe run --rm probe
```

Kỳ vọng JSON với cấu trúc như:

```json
{
  "container_os": "Linux",
  "container_arch": "x86_64",
  "container_host": "<hostname của container>",
  "uid": 65534,
  "marker": "source=local-workspace"
}
```

Trên Mac Apple Silicon, `container_arch` có thể là `aarch64` nếu image ARM64 được chọn. Trên máy khác, giá trị khác tùy platform. **Dù host Windows/macOS, `container_os` vẫn là `Linux` khi đang dùng Linux containers**.

`run --rm` xóa one-off probe container khi kết thúc bình thường; service `web` và network project vẫn tồn tại cho tới khi cleanup.

### 15.4. Xem source mount thực trong Docker runtime

**Bash:**

```bash
cid="$(docker compose -p platform-compare ps -q web)"
test -n "$cid"
docker inspect --format '{{json .Mounts}}' "$cid"
docker inspect --format '{{json .HostConfig.PortBindings}}' "$cid"
```

**PowerShell:**

```powershell
$cid = docker compose -p platform-compare ps -q web
docker inspect --format '{{json .Mounts}}' $cid
docker inspect --format '{{json .HostConfig.PortBindings}}' $cid
```

Tìm trong output:

```text
Mount:
  Type        = bind
  Source      = đường dẫn daemon/runtime nhìn thấy
  Destination = /fixtures
  RW          = false

Port:
  container port 8000 -> host loopback 127.0.0.1:18091
```

Đây là **giải thích các trường**, không phải output JSON nguyên văn. `Source` có thể trông khác giữa Linux Engine, macOS Desktop và Windows/WSL Desktop. Không suy rằng `Source` trong inspect luôn giống chính xác string trong `compose.yaml`.

### 15.5. Sửa file host để chứng minh bind mount không nằm trong image

**Bash:**

```bash
printf 'source=edited-on-host\n' > fixtures/marker.txt
curl -fsS http://127.0.0.1:18091/marker.txt
docker compose -p platform-compare --profile probe run --rm probe
```

**PowerShell:**

```powershell
Set-Content -Path fixtures/marker.txt -Value "source=edited-on-host" -Encoding ascii
Invoke-RestMethod -Uri "http://127.0.0.1:18091/marker.txt"
docker compose -p platform-compare --profile probe run --rm probe
```

Kỳ vọng cả HTTP response và probe in `source=edited-on-host`. Không cần `docker compose build` hoặc recreate container. Server HTTP trong lab đọc file theo mỗi request; ứng dụng thật có thể cache file hoặc cần reload, nên không được suy rằng mọi code/config sẽ tự cập nhật ngay.

Nếu bạn đã đổi `HOST_PORT`, dùng URL mới. Trên Desktop, độ trễ file sharing có thể làm file change xuất hiện chậm hơn native Linux; hãy kiểm tra đường dẫn/mount trước khi quy kết lỗi cho app.

### 15.6. Cleanup đúng project

```bash
docker compose -p platform-compare down
docker compose -p platform-compare ps -a
```

Không có named volume hoặc external resources trong lab. `down` dọn container/network do project tạo; thư mục `fixtures` **vẫn còn trên host** và image `python:3.12-alpine` có thể vẫn nằm trong Docker image cache. Không dùng `docker system prune -a --volumes` để dọn một lab nhỏ.

Nếu bạn đổi Docker context hoặc project name sau khi chạy lab, phải trở lại đúng context/project để cleanup; không gọi `down` trên context production vì nhầm lẫn.

## 16. Các phép thử lỗi an toàn để hiểu giới hạn

### 16.1. File nguồn bị thiếu

**Chỉ trên thư mục fixture giả của lab, sau khi đã `down`.** Trong Bash:

```bash
mv fixtures fixtures.parked
docker compose -p platform-compare --profile probe run --rm probe
```

Lệnh `run` **được kỳ vọng thất bại** vì source `./fixtures` không tồn tại và `create_host_path: false`. Đây là kết quả có chủ đích: thay vì tự tạo thư mục trống, runtime phát hiện thiếu source.

Sau khi quan sát, **luôn khôi phục** trên Bash:

```bash
mv fixtures.parked fixtures
docker compose -p platform-compare down
```

PowerShell tương ứng: `Rename-Item -Path fixtures -NewName fixtures.parked`, chạy lệnh thử và `Rename-Item -Path fixtures.parked -NewName fixtures`. Không thực hiện trên file hệ thống, data volume thật hoặc khi container đang phục vụ production.

**Quan trọng:** Nếu shell đang bật `set -e` thì một lệnh lỗi có chủ đích có thể khiến các câu lệnh tiếp theo không chạy. Hãy tách bước khôi phục rõ ràng hoặc dùng một `trap` phù hợp khi tự động hóa lab.

### 16.2. Khác biệt đường dẫn giữa máy A và máy B

Không cần dùng hai máy thật để hiểu:

```text
Machine A:
  ./fixtures/marker.txt = "source=linux"

Machine B:
  ./fixtures/marker.txt = "source=mac"

Same compose.yaml, same image reference
    |
    +-- Docker daemon A bind source của A
    |
    +-- Docker daemon B bind source của B
```

Image code giống nhau nhưng output file khác, vì bind mount là **dependency bên ngoài image**. Nếu muốn kết quả giống nhau trong CI, đóng gói fixtures đã kiểm chứng vào test image hoặc đảm bảo source được cung cấp/tạo bằng bước có kiểm soát trên host runtime.

### 16.3. Không thử bằng cách kill Docker Desktop hoặc daemon

Tắt Linux VM/daemon có thể ngắt cả project khác và làm mất state không được backup. Lab chỉ cần inspect, đọc file và thử lỗi thiếu file của chính mình. Thử failure/recovery cấp host phải có môi trường staging/runner riêng và quyền được cấp.

## 17. Chẩn đoán khi “chạy được trên Linux nhưng không chạy trên Desktop”

### 17.1. Trình tự điều tra

```text
Compose stack lỗi trên Windows/macOS?
          |
          v
1) docker context / docker info
   OSType là linux hay windows? daemon nào?
          |
          v
2) docker compose config --quiet
   Đúng -f, profiles, env source, project?
          |
          v
3) Image OS/architecture
   linux/amd64 hay linux/arm64?
          |
          v
4) docker compose ps -a / logs
   Container không tạo được hay app tự exit?
          |
          v
5) docker inspect .Mounts / PortBindings
   Source chia sẻ được, read-only, target đúng?
          |
          v
6) Network và DNS
   localhost ở đâu? db service name? host gateway?
          |
          v
7) Permissions / CRLF / case / file watcher
   Source có được đọc/thực thi/reload?
          |
          v
8) CPU/RAM/disk backend và app dependencies
   OOM, disk full, native module, TLS/proxy?
```

Không sửa đồng thời nhiều yếu tố. Hãy xác định lớp lỗi trước, giữ một phép thử nhỏ tái tạo được, sau đó kiểm tra từng thay đổi trên môi trường mục tiêu.

### 17.2. Ma trận triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `docker info` báo `OSType=windows` | Docker Desktop đang dùng Windows containers | Chọn Linux containers mode nếu được hỗ trợ/được phép |
| `no matching manifest for linux/arm64` | Image thiếu ARM64 manifest | Inspect multi-platform index; dùng image hỗ trợ platform |
| `exec format error` | Binary khác architecture/OS hoặc script lỗi | Xem image/platform, binary, shebang và line endings |
| Container báo `/bin/sh: not found` | Image không có shell, sai OS image hoặc CRLF | Kiểm tra image, entrypoint, script format |
| Bind path không tồn tại | Desktop file sharing/WSL path/relative base sai | `docker compose config` và `inspect .Mounts` |
| `is a directory` khi mong file config | Short syntax tự tạo directory hoặc source sai loại | Long syntax `create_host_path: false`, kiểm tra host |
| `Permission denied` chỉ trên Desktop | Host file ACL/VM mapping/UID/GID | Kiểm tra source sharing và user non-root |
| Dev hot reload rất chậm | Workspace qua file sharing/NTFS, quá nhiều file nhỏ | Đo I/O, dùng WSL filesystem/Watch/volume khi phù hợp |
| Case mismatch | Host filesystem khác Linux | Chuẩn hóa tên file trong Git và code |
| Script `bad interpreter` | CRLF hoặc executable bit | `.gitattributes`, shebang, chmod đúng |
| `localhost:5432` fail trong app container | App kết nối tới chính container | Dùng Compose service DNS `db:5432` |
| `host.docker.internal` không resolve trên Linux Engine | Linux không tự cấp DNS Desktop | Cấu hình host gateway khi thực sự cần |
| `curl localhost:port` trên laptop fail với remote context | Port publish ở remote Docker host | Xác định daemon host, đường truy cập và firewall |
| Linux VM OOM trong Desktop dù laptop có RAM | VM/backend budget nhỏ hoặc workload cạnh tranh | `docker info MemTotal`, stats, Desktop/backend settings |
| Mac Apple Silicon chạy image amd64 rất chậm | Image cần emulation | Tìm native arm64 build, benchmark đúng platform |
| Docker Desktop GUI không thấy project | Sai Docker context/project hoặc daemon khác | Kiểm tra `docker context show`, Compose `-p` |
| `docker compose config --quiet` pass nhưng app fail | Config hợp lệ, runtime path/perm/network vẫn sai | Inspect, logs và kiểm thử file/endpoint thực |
| Dữ liệu volume biến mất sau reset Desktop | State ở VM/backend đã reset/mất | Backup/restore theo chính sách, không dùng Desktop làm DB production |
| API chạy nhưng healthcheck unhealthy | Probe sai command/port/đường dẫn hoặc readiness | Kiểm tra command bên trong Linux image, logs |
| CI Linux pass nhưng Windows job fail | Runner thiếu Linux daemon, khác shell/path/arch | Xác minh runner, daemon OSType và CI parity |

### 17.3. Các lệnh chẩn đoán thường đủ để bắt đầu

```bash
docker context show
docker version
docker info --format 'OSType={{.OSType}} Arch={{.Architecture}} MemBytes={{.MemTotal}}'
docker compose version
docker compose -p platform-compare config --quiet
docker compose -p platform-compare ps -a
docker compose -p platform-compare logs --no-color --tail=80
```

Chỉ chạy lệnh project `platform-compare` nếu đó là project lab bạn vừa tạo. Trong dự án thật, thêm lại đúng `-f`, `--env-file`, profile và project name; không dùng lệnh `down` hoặc `prune` như một phương pháp chẩn đoán đầu tiên.

## 18. CI, integration tests và khả năng tái tạo giữa các nền tảng

### 18.1. Không coi máy developer là chuẩn tuyệt đối

Nếu production là Linux Engine/cluster, một CI runner Linux có backend tương đồng thường giúp tái tạo path, filesystem và image architecture sát production hơn. Nhưng CI Linux cũng có thể khác kernel, CPU architecture, cgroup, storage/network và quyền Docker. Docker Desktop trên laptop rất hữu ích cho phát triển, **không phải thay thế** một bài kiểm thử production-like.

### 18.2. Ma trận CI tối thiểu theo nhu cầu

| Rủi ro đang kiểm tra | Test nên chạy ở đâu? | Bằng chứng |
|---|---|---|
| Compose YAML/interpolation | Linux CI và các developer platform cần hỗ trợ | `config --quiet`/model sau nội suy |
| Linux container runtime | Linux Engine đại diện production | Functional test/healthcheck/log |
| Windows/macOS Desktop compatibility | Máy/runner có Desktop Linux daemon phù hợp | Smoke test port, bind, permissions |
| Native ARM64 dependencies | linux/arm64 runner/emulation được kiểm chứng | Manifest + test dưới platform mục tiêu |
| Linux/amd64 release | linux/amd64 environment | Artifact digest, integration tests |
| Host file sharing và hot reload | Windows/macOS/WSL developer machines | File update, watcher latency, ownership |
| Secrets/data persistence | Environment riêng được quản lý | Restore/rotation/permissions, không in secret |
| Cross-host networking/HA | Staging nhiều host nếu có yêu cầu | Failover/traffic tests an toàn |

Không bắt mọi dự án chạy một ma trận khổng lồ khi rủi ro không cần. Nhưng những platform **được tuyên bố hỗ trợ** và đặc biệt platform production phải có bằng chứng test thích hợp.

### 18.3. Docker-in-Docker không giống Docker Desktop file sharing

Trong CI dùng Docker-in-Docker, job container và daemon DinD có thể có **filesystem riêng**. Checkout tại `/builds/project` trong job container không tự xuất hiện trong daemon container. Bind mounts phải có shared workspace/volume rõ hoặc bỏ bằng cách đóng gói fixture vào image.

Đừng copy cấu hình Windows/macOS Desktop file sharing sang Docker-in-Docker rồi nghĩ source sẽ tự đồng bộ. Đó là hai cơ chế khác nhau.

### 18.4. Build once, promote theo image đã kiểm chứng

Khác biệt architecture có thể khiến nhiều platform manifests thuộc cùng release. Pipeline nên:

1. Khóa source commit, dependency inputs và base image theo policy.
2. Build cho `linux/amd64`/`linux/arm64` khi cần.
3. Test từng platform quan trọng, ghi digest và provenance.
4. Dùng `image` đã kiểm chứng trong Compose; không rebuild tùy tiện riêng ở từng môi trường.
5. Cấp runtime env/secrets riêng, tránh nhúng credentials trong image.
6. Xác nhận image/platform thực chạy sau deploy.

Đừng mặc định cùng tag `latest` là cùng artifact qua mọi platform/time. Digest multi-platform và per-platform manifest/image ID phải được so ở đúng tầng.

### 18.5. Xử lý secrets và dữ liệu

`.env` dùng cho Compose interpolation **không phải secret vault**. `docker compose config` có thể hiển thị giá trị đã nội suy; `docker inspect` có thể hiển thị environment. Trên Windows/macOS, file sharing có thể tăng phạm vi đường dẫn host được container đọc khi mount. Chỉ cấp secret qua mechanism được tổ chức chấp nhận, quyền tối thiểu và kiểm soát artifact logs.

Named volumes trên laptop dùng cho **dev data**, không thay thế backup/restore thật. Khi chuyển sang Linux production, dùng storage/data migration được thiết kế riêng; không copy nóng raw PostgreSQL directory khi DB đang ghi.

## 19. Quy tắc chọn thiết kế Compose đa nền tảng

| Mục tiêu | Thiết kế nên ưu tiên | Tránh |
|---|---|---|
| Dev trên Linux/macOS/Windows | Linux multi-platform images, service DNS, ports rõ | Hard-code path của một user |
| Dev hot reload | Bind mount nhỏ hoặc Compose Watch, source ở filesystem phù hợp | Mount cả home, source trên drive rất chậm |
| Integration tests | Image/fixture đã kiểm chứng, project name riêng, cleanup | Phụ thuộc file trên laptop của người viết |
| Database/cache/broker | Compose network nội bộ, named volume/managed storage | Publish port public không cần, bind data path tùy ý |
| macOS Apple Silicon | Native `linux/arm64` nếu available, test dependencies | Ép `linux/amd64` cho mọi service mà không đo |
| Windows PowerShell | CLI flags giống Compose, host env bằng `$env:...` | Sao chép Bash assignment và đường dẫn POSIX sai |
| Windows WSL | Distro integration và Linux workspace phù hợp | Giả định `/mnt/c` luôn như Linux ext4 |
| Linux production | Image digest, cgroups/security, host network/volume review | Lệ thuộc Docker Desktop-only DNS/file sharing |
| Remote Docker host | Provision đúng host resources, image/registry | Giả định remote daemon thấy workspace client |
| Nhiều host/HA | Orchestration/storage/network được thiết kế riêng | Chỉ scale Compose trên một daemon và coi là HA |

**Quyết định quan trọng:** Càng đưa code/fixtures vào image đã kiểm chứng và secrets/config qua cơ chế có quản trị, càng ít giả định phụ thuộc filesystem của developer. Bind mount vẫn là công cụ tốt cho local development, nhưng phải có ranh giới rõ với staging/production.

## 20. Checklist kiểm tra trước khi bàn giao stack

- [ ] Tôi biết **host OS** và **daemon OSType/architecture** là hai thông tin khác nhau.
- [ ] Tôi đã xác minh Windows Docker Desktop đang chạy **Linux containers** khi dùng Linux images.
- [ ] Tôi hiểu Docker Desktop macOS/Windows dùng Linux VM/backend cho Linux containers.
- [ ] Tôi kiểm tra `docker context show` và không thao tác nhầm remote/production host.
- [ ] Tôi biết `docker compose` là CLI/plugin; command và healthcheck chạy trong container OS.
- [ ] Tôi dùng Linux image có manifest tương thích `amd64`/`arm64` với những platform cần hỗ trợ.
- [ ] Tôi không ép `platform: linux/amd64` toàn stack khi native platform đã có.
- [ ] Tôi đã xem image/platform thực, không chỉ tag.
- [ ] Tôi tránh hard-code source paths như `C:\Users\...` hoặc `/Users/...` trong Compose dùng chung.
- [ ] Tôi hiểu relative bind paths theo base Compose file/project directory và thứ tự `-f`.
- [ ] Tôi dùng `type: bind`/`create_host_path: false` khi source phải tồn tại sẵn.
- [ ] Tôi kiểm tra file sharing trên Docker Desktop và WSL integration nếu mount fail.
- [ ] Tôi đã kiểm tra `docker inspect .Mounts` và không chỉ dựa vào `config --quiet`.
- [ ] Tôi phân biệt host bind mount, named volume và file đóng gói trong image.
- [ ] Tôi không dựa vào Docker Desktop VM storage làm dữ liệu production không backup.
- [ ] Tôi phân biệt `localhost` trong container với `localhost` của host/remote daemon.
- [ ] Tôi sử dụng service DNS cho các kết nối API → DB/cache/broker trong Compose network.
- [ ] Tôi không dựa vào `host.docker.internal` trên mọi Linux Engine nếu không có cấu hình tương ứng.
- [ ] Tôi không mặc định host networking của Desktop giống hoàn toàn Linux host networking.
- [ ] Tôi review host IP của `ports` và không công khai database/cache/broker không cần thiết.
- [ ] Tôi kiểm tra CPU/RAM/disk của **daemon/backend VM** khi Desktop bị OOM/chậm.
- [ ] Tôi kiểm tra case sensitivity, CRLF, executable bit và UID/GID/permissions.
- [ ] Tôi hiểu file watchers/hot reload có thể khác Linux native và Desktop file sharing.
- [ ] Tôi tránh bind Docker socket hoặc thư mục secrets/home rộng vào app.
- [ ] Tôi sử dụng `docker compose config` với đúng env/files/profiles và không làm lộ secrets.
- [ ] Tôi kiểm tra integration tests trên platform tương tự production và những developer platforms được hỗ trợ.
- [ ] Tôi có quy trình build/test/promote image theo digest; không rebuild tùy tiện ở từng OS.
- [ ] Tôi dọn đúng Compose project của lab, không chạy global prune trên shared daemon.

**Câu hỏi tự kiểm tra**

1. Vì sao `docker info OSType=linux` trên Mac không có nghĩa macOS dùng kernel Linux?
2. Linux containers trên Windows Docker Desktop thường chạy thông qua loại backend nào?
3. Windows containers mode có chạy được image `python:3.12-alpine` không? Vì sao?
4. Một Linux container có `platform.system()` là gì khi host là Windows?
5. Sự khác nhau giữa Docker CLI OS và Docker daemon OS là gì?
6. Nếu `docker context` trỏ tới server từ xa, `127.0.0.1:18091` của port publish ở máy nào?
7. `localhost` từ API container có trỏ tới DB container cùng Compose không?
8. Khi nào nên dùng `db:5432`, khi nào có thể dùng `host.docker.internal`?
9. Tại sao `host.docker.internal` trên Linux Engine không phải lúc nào cũng có?
10. Docker Desktop file sharing giải quyết khác biệt nào giữa host và Linux VM?
11. Vì sao `create_host_path: false` hữu ích với source path của config/fixtures?
12. Dữ liệu trong Docker named volume trên Windows Desktop có tự nằm cạnh file Compose không?
13. Một image tag đa kiến trúc có thể tạo hai local image IDs khác nhau giữa ARM64 và AMD64 không?
14. Khi nào `platform: linux/amd64` trên Apple Silicon có thể khiến hiệu năng giảm?
15. Vì sao file `Config.json` chạy ở laptop nhưng fail khi deploy Linux CI?
16. CRLF trong `start.sh` có thể gây lỗi gì bên trong Linux container?
17. Tại sao `docker stats` trên Desktop chưa chắc phản ánh tổng RAM macOS/Windows?
18. Trong lab, vì sao sửa `fixtures/marker.txt` đổi HTTP response mà không build image?
19. `read_only: true` của bind mount khác read-only của container root filesystem thế nào?
20. Bằng chứng nào đủ để nói cùng Compose model **thực sự** hoạt động trên cả Linux và Docker Desktop?

## 21. Tài liệu tham khảo chính thức

- [Docker Engine — Overview](https://docs.docker.com/engine/)
- [Docker Engine — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/)
- [Docker Engine — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker Engine — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Engine — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/)
- [Docker Engine — Host network driver](https://docs.docker.com/engine/network/drivers/host/)
- [Docker Desktop — Install on macOS](https://docs.docker.com/desktop/setup/install/mac-install/)
- [Docker Desktop — Install on Windows](https://docs.docker.com/desktop/setup/install/windows-install/)
- [Docker Desktop — WSL 2 backend](https://docs.docker.com/desktop/features/wsl/)
- [Docker Desktop — Networking](https://docs.docker.com/desktop/features/networking/)
- [Docker Desktop — File sharing/settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/#file-sharing)
- [Docker Desktop — Host networking (platform-dependent)](https://docs.docker.com/engine/network/drivers/host/)
- [Compose Specification — Services](https://docs.docker.com/reference/compose-file/services/)
- [Docker Compose — Multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Compose — Watch](https://docs.docker.com/compose/how-tos/file-watch/)
- [Docker Compose — Environment interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker Build — Multi-platform](https://docs.docker.com/build/building/multi-platform/)
- [Docker Buildx — imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/)
- [Docker CLI — docker info](https://docs.docker.com/reference/cli/docker/system/info/)
- [Docker CLI — docker inspect](https://docs.docker.com/reference/cli/docker/inspect/)

**Ghi nhớ:** **Docker Compose dùng mô hình gần như thống nhất, nhưng Docker Engine và container luôn chạy trong một runtime cụ thể.** Linux Engine local dùng kernel Linux host; Docker Desktop Windows/macOS chạy Linux containers qua Linux backend/VM, nên file sharing, networking, resource budget và quyền tệp có thể khác. Windows containers mode còn là một hệ sinh thái image/kernel khác. Hãy kiểm tra `docker context`, `docker info`, architecture/image, resolved bind mounts, port publishing và runtime logs; dùng service DNS thay vì `localhost` cho container-to-container, ưu tiên image multi-platform đã kiểm chứng và tách dữ liệu/secrets khỏi workspace. Một Compose stack được coi là đa nền tảng khi **đã được kiểm thử trên các runtime được tuyên bố hỗ trợ**, không phải chỉ vì `config --quiet` báo PASS.
