# Đánh giá quyền tệp, UID, GID và chia sẻ thư mục host trong Docker Compose

Một stack Docker Compose có thể chạy tốt trên Linux nhưng báo `Permission denied` khi chuyển sang Docker Desktop trên macOS, Windows hoặc WSL2. Trên một máy, service tạo được file trong thư mục bind mount; trên máy khác, cùng image không thể ghi vào thư mục ấy. Đôi khi container ghi thành công nhưng file trở thành owner `root` khiến editor trên Linux host không sửa được. Những tình huống này phản ánh sự khác biệt giữa **danh tính tiến trình container**, **quyền filesystem tại mount**, **người dùng của host**, và **cơ chế chia sẻ tệp của Docker Engine/VM**.

Ví dụ: nếu thư mục host `./workspace` thuộc UID `1000`, GID `1000`, mode `0755`, một process container chạy `10001:10001` thường không thể tạo file mới trong đó trên Linux Engine native. Nhưng chuyển sang Docker Desktop, kết quả còn phụ thuộc lớp chia sẻ giữa Linux VM và filesystem macOS/Windows; numeric UID/GID nhìn thấy trong container **không nhất thiết tương ứng trực tiếp với user của host**.

Bài học thuộc chương **Khác biệt nền tảng** trong module **DEVOPS_DOCKER_COMPOSE**, gắn trực tiếp với việc dùng Compose để quản lý service, network, bind mount, named volume, cấu hình và dữ liệu bền vững. Mục tiêu không phải tìm một lệnh `chmod` có thể “sửa mọi thứ”, mà là **xác định ai đang truy cập, nơi dữ liệu thật sự nằm và lớp nào kiểm soát quyền**. Ta sẽ thực hành cùng một Compose model trên các hệ điều hành, so sánh bind/named volume/tmpfs và sửa ownership của **một volume test** mà không tác động đến thư mục hệ thống.

> **Phạm vi:** các lệnh `id`, `stat`, `chmod`, `chown` trong bài chạy trong **Linux containers**. Windows containers dùng Windows security identities (SID)/ACL, có mô hình riêng. Không thử các lệnh sửa quyền trên dữ liệu production, repository công ty hay Docker data root. Lab dùng dữ liệu giả, không mount Docker socket, không đụng secrets thật.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt UID, primary GID, supplementary groups, tên user và numeric owner của file trong Linux.
2. Đọc permission bits của file và directory, đặc biệt quyền `w+x` khi tạo/xóa mục.
3. Hiểu sự khác nhau giữa `Dockerfile USER`, Compose `user:`, `docker compose run --user` và user namespace của daemon.
4. Dự đoán tác động của bind mount, named volume, anonymous volume và tmpfs tới dữ liệu/ownership.
5. Đánh giá giới hạn của cách “chạy container với UID/GID giống host” trên Linux native, macOS Docker Desktop, Windows Docker Desktop và WSL2.
6. Nhận biết trường hợp quyền bị chặn bởi filesystem mount RO, POSIX ACL, SELinux, rootless Docker hoặc userns-remap.
7. Thiết kế tách **source code read-only** khỏi **runtime data writable** và quản lý quyền của volume đúng phạm vi.
8. Dùng `id`, `ls -ln`, `stat` và Docker mount metadata để chẩn đoán lỗi thực tế.
9. Chạy bài lab với UID 0 và 10001, quan sát ba mount khác nhau rồi provision named volume cho user non-root.
10. Tránh các cách chữa có rủi ro cao như `chmod -R 777`, `privileged: true` và `chown -R` lên thư mục không thuộc quyền sở hữu công việc.

**Chuẩn bị:** Docker Engine/Docker Desktop với Docker Compose plugin v2, có thể kéo `alpine:3.20`. Lab không cần Dockerfile, database, kết nối host port hay package ngoài. Trên Windows hãy chạy phần lệnh host bằng PowerShell; trên Linux/macOS/WSL2 dùng shell POSIX/Bash. Chỉ tạo file trong thư mục lab và named volume do lab quản lý.

## 2. Mô hình quyền: ba lớp không nên trộn lẫn

Khi ứng dụng cố ghi `/workspace/report.txt`:

1. **Process:** container đang chạy UID/GID nào, có supplementary groups nào?
2. **Mount:** `/workspace` là bind mount, named volume, tmpfs hay read-only? Quyền parent directories, filesystem, ACL, SELinux có cho phép không?
3. **Host/VM backend:** source nằm trên Linux filesystem, Linux VM của Docker Desktop, macOS host, Windows NTFS hay filesystem WSL2?

```mermaid
flowchart TD
  P["Process trong Linux container<br/>UID / GID / groups"] --> M{"Mount nào?"}
  M -->|Bind| H["Nguồn trên host hoặc VM file sharing"]
  M -->|Named volume| V["Docker volume driver"]
  M -->|Tmpfs| T["Filesystem tạm trong memory"]
  H --> C["DAC, ACL, SELinux, namespace, host policy"]
  V --> C
  T --> C
  C --> Q{"Được quyền read/write/traverse?"}
  Q -->|Có| OK["I/O thành công"]
  Q -->|Không| ERR["EACCES / EPERM / EROFS"]
```

**Không phải lỗi nào cũng do chmod**. `EACCES` thường báo bị từ chối truy cập; `EPERM` có thể gặp khi `chown`/thao tác đặc quyền bị chặn; `EROFS` thường biểu thị read-only filesystem/mount; `No such file or directory` có thể là sai path hoặc Docker context. Muốn tìm đúng nguyên nhân phải kiểm tra cả ba lớp.

### 2.1. Bảng lệnh quan sát nhanh

| Cần biết | Lệnh trong Linux container | Ý nghĩa |
| --- | --- | --- |
| UID/GID process | `id`, `id -u`, `id -g` | User/primary group dạng số |
| Các nhóm tham gia | `id -G` | Supplementary groups có thể cấp quyền |
| Owner/mode thư mục | `ls -ldn /workspace` | Owner và group dưới dạng số |
| Thông tin file | `stat -c '%u:%g %a %n' /workspace` | UID, GID và mode dạng octal |
| Mount source/target | `docker inspect CONTAINER_ID`, xem `.Mounts` | Type, Source, Destination, RW |
| Project/daemon nào | `docker context show`, `docker compose ps -a` | Tránh nhầm host hoặc project |
| Compose có hợp lệ | `docker compose config --quiet` | Kiểm tra model mà không in environment nhạy cảm |

Tên user có thể khác giữa host và container; vì vậy **ưu tiên numeric UID/GID** khi đối chiếu quyền. `id -un` có thể báo không tìm thấy tên user nếu image không khai một UID cụ thể trong `/etc/passwd`, nhưng process đó vẫn có thể chạy.

## 3. UID, GID và permission bits trên Linux

### 3.1. Numeric identity quan trọng hơn tên

Ví dụ người dùng host:

```text
uid=1000(dev) gid=1000(dev) groups=1000(dev),...
```

Process container:

```text
uid=10001 gid=10001 groups=10001
```

Linux kernel kiểm tra UID/GID số và các quyền tương ứng. Tên `dev` hay `appuser` chỉ là ánh xạ cục bộ; user có tên giống nhau trên host/container **không nhất thiết cùng ID số**.

### 3.2. Đọc mode file

```text
-rw-r-----  1 1000 2000 ... report.txt
```

Mode `0640` nghĩa là:

- Owner UID `1000` có `rw-`.
- Người thuộc group GID `2000` có `r--`.
- Other không có quyền.

Process UID `10001` thuộc GID `2000` có thể **đọc** file nếu quyền traverse đường dẫn cho phép, nhưng **không ghi** vì group không có `w`.

### 3.3. Quyền directory khác quyền file

| Bit trên directory | Ý nghĩa điển hình |
| --- | --- |
| `r` | Liệt kê các tên mục |
| `x` | Traverse/search: đi qua thư mục để truy cập tên đã biết |
| `w+x` | Tạo, xóa, rename mục, có thêm điều kiện như sticky bit/ACL |
| `r+x` | Liệt kê và truy cập mục theo permission liên quan |

Ví dụ `drwxr-xr-x 1000 1000 /workspace` (mode `0755`) cho phép owner tạo file; group/other thường **không có quyền tạo file mới**. Dù một file bên trong là world-writable, process vẫn có thể không xóa được **tên file** do thư mục cha không cho phép.

### 3.4. Umask tác động lên file mới

Ví dụ với chương trình tạo file mode cơ sở `0666`:

- Umask `022` → file thường `0644`.
- Umask `027` → file thường `0640`.
- Thư mục tạo từ mode cơ sở `0777` tương ứng thường `0755` hoặc `0750`.

Umask không thể cấp quyền vào một directory mà process đã không được phép tạo file. Dùng umask `000` để “chữa lỗi” có thể làm dữ liệu đọc/ghi quá rộng.

## 4. Dockerfile USER, Compose user và --user

| Cơ chế | Ví dụ | Tác động |
| --- | --- | --- |
| Dockerfile `USER` | `USER 10001:10001` | Default identity khi image được chạy |
| Compose `user:` | `user: "10001:10001"` | Override default của image cho service |
| CLI one-off `--user` | `docker compose run --rm --user 10001:10001 app` | Override identity cho container chạy thử |
| `group_add` | `group_add: ["2000"]` | Cấp supplementary group có chủ đích |
| Rootless/user namespace | Daemon/runtime policy | Có thể ánh xạ container UID sang UID host khác |

### 4.1. Dockerfile USER không tự sửa bind source

```dockerfile
FROM python:3.12-slim

RUN useradd --uid 10001 --create-home appuser
WORKDIR /app
COPY --chown=10001:10001 . /app
USER 10001:10001
CMD ["python", "app.py"]
```

Khi không mount gì, file đã `COPY --chown` trong image có quyền như lúc build. Nhưng khi Compose khai:

```yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - ./src:/app
```

thư mục `/app` trong image bị **che** bởi file từ host. `COPY --chown` không thay owner của host `./src`; container vẫn phải tuân theo quyền của bind source.

### 4.2. Compose user không tự chạy chown

```yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    volumes:
      - app-data:/data

volumes:
  app-data:
```

Service này chạy non-root nhưng **named volume không tự chuyển owner** thành `10001:10001`. Nếu `/data` là root-owned mode `0755`, app vẫn có thể không ghi được. Cần bước provision volume/entrypoint đúng tài liệu image, không ép quyền bừa bãi.

**Không áp dụng `user: "1000:1000"` cho mọi image database.** Một số image cần entrypoint khởi tạo quyền riêng hoặc drop privileges có chủ đích. Override user tùy tiện có thể phá startup hoặc permissions của data directory.

### 4.3. Khi nào dùng host UID/GID?

Trên Linux native Engine không remap, dev tool có thể chạy:

```bash
docker compose run --rm --user "$(id -u):$(id -g)" tool
```

Cách này thường giúp file mới trong bind-mounted workspace có numeric owner tương ứng host user, **nếu** host user sở hữu path và permission cho phép.

Nhưng vẫn cần kiểm tra group bổ sung, ACL, userns/rootless và backend. Trên Windows PowerShell không có khái niệm Linux `id -u` tương đương Windows SID. Trên macOS, lệnh host `id -u` tồn tại nhưng Docker Desktop dùng Linux VM và file-sharing translation nên numeric equality chưa đủ bảo đảm.

### 4.4. Host environment nội suy trước khi container chạy

```yaml
services:
  app:
    image: alpine:3.20
    user: "${LOCAL_UID:-1000}:${LOCAL_GID:-1000}"
```

Compose nội suy `LOCAL_UID` và `LOCAL_GID` từ môi trường/`.env` theo quy tắc Compose khi đọc model. Đây **không phải phép tự phát hiện UID/GID trong container**. Linux POSIX shell có thể truyền:

```bash
LOCAL_UID="$(id -u)" LOCAL_GID="$(id -g)" docker compose up -d app
```

Không mặc định cả nhóm macOS, Windows, CI và Linux đều có UID/GID `1000`. Tên project và đường dẫn mount cũng có thể ảnh hưởng nơi dữ liệu được tạo.

### 4.5. Supplementary group là một lớp riêng

Nếu thư mục thuộc GID `2000` với mode `0770`, process `10001:10001` không tự thuộc group `2000`. Trong phạm vi có kiểm soát:

```yaml
services:
  worker:
    image: alpine:3.20
    user: "10001:10001"
    group_add:
      - "2000"
```

Nhưng phải xác nhận GID 2000 đúng trên filesystem đang mount, không trùng nhóm đặc quyền, và security policy cho phép. Ưu tiên cấp quyền tối thiểu thay vì đưa user vào mọi group.

## 5. Quyền của bind, named volume, anonymous volume và tmpfs

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - ./src:/app/src:ro
      - app-data:/app/data
    tmpfs:
      - /app/cache

volumes:
  app-data:
```

| Loại | Nguồn dữ liệu | Điều cần đánh giá | Mục đích thường gặp |
| --- | --- | --- | --- |
| **Bind** `./src:/app/src` | Thư mục/file host được Docker daemon truy cập | Host owner/ACL, mount mode, Desktop sharing, userns | Hot reload source, config, artifact |
| **Named volume** `app-data:/app/data` | Volume driver do Docker quản lý | Owner/mode khởi tạo, app UID, storage backend | Database/state bền vững |
| **Anonymous volume** `/app/cache` trong `volumes` | Volume Docker không có source name ổn định | Ownership, recreate/down lifecycle, orphan cleanup | Dữ liệu riêng container cần disk-backed volume |
| **Tmpfs** | Mount trong memory | Mode/owner, memory limit, lifecycle | Tệp tạm, cache, scratch |
| **Compose secret** | Secret được mount từ nguồn được khai | Identity/mode thực tế, cách local Compose triển khai file-backed secret | Credential runtime ít lộ hơn environment |

**Named volume không tự writable cho mọi UID** và cũng **không phải backup**. `down` thường giữ named volume; `down -v` có thể xóa volume dữ liệu. Bind mount có vòng đời tách biệt: `down -v` không xóa source host.

### 5.1. Bind mount che file của image

Nếu Dockerfile đã tạo `/app/config` thuộc UID10001, sau đó bạn mount `./config:/app/config`, những file gốc trong image bị che. Việc image có user non-root và `COPY --chown` không sửa owner/mode của thư mục host.

### 5.2. Read-only mount là bảo vệ theo chiều truy cập

```yaml
volumes:
  - type: bind
    source: ./config
    target: /app/config
    read_only: true
    bind:
      create_host_path: false
```

Container không thể sửa nội dung nguồn qua mount này **ngay cả khi chạy root**. Một process host hoặc container khác có mount RW vẫn có thể thay nguồn, nên RO không bảo đảm snapshot bất biến.

### 5.3. Named volume cần provision ownership

Một volume mới có thể root-owned và mode `0755`. Khi app chạy UID10001, cần chuẩn bị owner/group/mode của **đúng mount target** trong một init job hoặc cơ chế image hỗ trợ.

**Không** chạy `chown -R` trên `/var/lib/docker` hoặc toàn bộ source tree. Nếu rootless/userns-remap, cách thay owner trong volume có thể chịu giới hạn riêng; phải xét backend thực tế.

## 6. Khác biệt Linux, macOS, Windows và WSL2

| Môi trường | Linux container chạy trên | Quyền nguồn bind thường có đặc điểm |
| --- | --- | --- |
| **Linux native Engine** | Kernel Linux của Docker host | UID/GID số phản ánh khá trực tiếp trên POSIX filesystem khi không userns-remap/rootless |
| **macOS Docker Desktop** | Linux VM do Desktop quản lý | Host macOS file sharing dịch quyền và metadata; chmod/chown từ container có thể khác native Linux |
| **Windows Docker Desktop + Linux containers** | Linux VM/WSL2 backend | NTFS ACL/SID và lớp file sharing; UID trong container không phải Windows account ID |
| **WSL2 + Docker Desktop integration** | Linux VM/backend tương ứng | Source ở filesystem Linux `/home` khác source ở Windows filesystem `/mnt/c` |
| **Remote Docker Engine** | Daemon host từ xa | Bind source phải tồn tại và truy cập được **trên daemon host** |
| **Windows containers** | Windows container runtime | Windows SID/ACL, không áp dụng nguyên xi lệnh Linux UID/GID |

### 6.1. Linux native: kiểm tra quyền dạng số

Trên host Linux thông thường không remap, container UID1000 tạo file trong bind mount có thể làm file host thuộc UID1000. Nhưng điều đó không nói gì về `:ro`, ACL, supplementary groups, SELinux hay rootless daemon.

Nếu file mới thuộc UID0 và IDE của dev không sửa được, đừng làm workspace world-writable; hãy chạy tool bằng UID phù hợp hoặc đổi đường ra output, sửa owner **chỉ trên file cần thiết** khi có quyền.

### 6.2. macOS Docker Desktop: Linux VM và file sharing

macOS không chạy Linux container trực tiếp trên kernel của macOS. Docker Desktop dùng Linux VM và lớp chia sẻ file từ host; cơ chế có thể khác theo phiên bản/cấu hình.

- `stat` trong container có thể cho UID/GID khác cách Finder hoặc `ls -l` trên macOS diễn giải.
- `chown` trong container có thể không thay owner của host-shared source như trên ext4 Linux.
- Quyền của macOS user và quyền cho Docker Desktop truy cập thư mục vẫn quan trọng.
- File change notifications, case sensitivity, symlink và I/O latency có thể ảnh hưởng hot reload và thư viện nhiều tệp.

Với PostgreSQL hoặc dependencies cần nhiều I/O, named volume có thể phù hợp hơn bind data directory vào thư mục host. Không cấp quyền chia sẻ toàn bộ home chỉ để một thư mục lab hoạt động.

### 6.3. Windows Docker Desktop: NTFS và SID/ACL

Windows dùng SID/ACL, không phải một Unix UID/GID tương đương. Khi bind mount `C:\projects\app` vào Linux container, Docker Desktop chuyển đường dẫn và quyền giữa Windows filesystem và Linux VM.

- `ls -ln`/`stat` bên trong container có thể hiển thị owner/mode được dịch hoặc biểu diễn theo backend.
- `chmod` và `chown` không nhất thiết sửa Windows ACL.
- NTFS và filesystem Linux có thể khác về case sensitivity và symlinks.
- Script CRLF có thể lỗi `/bin/sh^M` hoặc `bad interpreter`; đó không phải lỗi ownership.
- Đường dẫn container nên dùng cú pháp Linux như `/workspace`; đường dẫn PowerShell host có thể có ổ đĩa và dấu gạch ngược.

**Windows containers** dùng security model khác, không nên chạy `id -u` Linux trong đó và kỳ vọng kết quả.

### 6.4. WSL2: /home khác /mnt/c

Trong WSL2, project ở `/home/user/project` thường nằm trong Linux filesystem của distro, có semantics quyền gần Linux hơn và thường tốt cho toolchain Linux nhiều I/O. Project trong `/mnt/c/Users/...` đi qua Windows filesystem/WSL mount; Windows ACL và metadata options ảnh hưởng hành vi.

Trường hợp `chmod` trong WSL trên `/mnt/c` hiển thị khác mong đợi cần phân tích NTFS quyền, WSL metadata mount, Docker Desktop sharing. **Không chown/chmod cả `/mnt/c`** chỉ để chạy một service.

### 6.5. Docker context từ xa

```bash
docker context show
docker context ls
```

Nếu CLI nói chuyện với remote Docker daemon, bind source phải tồn tại/được daemon truy cập trên **máy từ xa**. File nằm trên laptop không tự xuất hiện ở remote daemon chỉ vì Compose YAML có `./workspace`.

## 7. Path, case sensitivity, symlink và line endings

Lỗi tưởng như quyền có thể là lỗi path hoặc định dạng.

- **Relative path:** Compose resolve theo project/model path và môi trường daemon. Đứng sai thư mục hoặc dùng khác Compose file có thể mount nơi khác.
- **File-vs-directory:** bind một file không tồn tại bằng một số short syntax có thể gây tạo thư mục host rồi lỗi `not a directory`; dùng long syntax với `create_host_path: false` khi muốn fail sớm.
- **Case:** `App.py` khác `app.py` trên Linux case-sensitive, không nên dựa vào case-insensitive behavior của một host.
- **CRLF:** script Windows có thể lỗi interpreter mặc dù mode đúng; kiểm tra shebang, line endings và executable bit.
- **Symlink:** source link/target link có thể đi qua filesystem hoặc path không được share; xem đường dẫn thực trước khi sửa quyền.
- **Executable bit:** `./script.sh` thường yêu cầu executable permission, trong khi `sh script.sh` đọc file bằng shell; cả hai vẫn cần file readable và nội dung hợp lệ.

**Không dùng `chmod 777` để sửa `bad interpreter` hoặc sai đường dẫn.**

## 8. Lab: một image Alpine, ba nơi ghi và nhiều UID

Bài thực hành chỉ tạo file thử trong `./workspace` và named volume của project. Không tạo database, không lộ host ports và không yêu cầu đặc quyền mở rộng. Ta sẽ đo quyền **thực tế**, không hứa kết quả giống nhau trên mọi hệ điều hành.

Mục tiêu:
1. Quan sát identity và mode/owner tại `/workspace` (bind), `/state` (named volume), `/scratch` (tmpfs).
2. Thử ghi bằng Alpine default user và UID/GID 10001.
3. Provision **riêng named volume lab** cho UID10001 rồi đối chiếu.
4. Kiểm tra mount `read_only: true` từ chối ghi.
5. So sánh kết quả trên Linux native, macOS/Windows Desktop và WSL2.

### 8.1. Tạo thư mục

```text
uid-gid-hostshare-lab/
├── compose.yaml
└── workspace/
```

**Linux/macOS/WSL POSIX shell:**

```bash
mkdir -p uid-gid-hostshare-lab/workspace
cd uid-gid-hostshare-lab
```

**Windows PowerShell:**

```powershell
New-Item -ItemType Directory -Force uid-gid-hostshare-lab/workspace
Set-Location uid-gid-hostshare-lab
```

Tệp `compose.yaml` đặt trong thư mục này. Thư mục `workspace` phải tồn tại trước, để tránh bind source được tự tạo nhầm vị trí.

### 8.2. File compose.yaml đầy đủ

```yaml
name: uid-gid-hostshare-lab

x-common: &common
  image: alpine:3.20
  working_dir: /workspace
  volumes:
    - type: bind
      source: ./workspace
      target: /workspace
      bind:
        create_host_path: false
    - type: volume
      source: state-data
      target: /state
  tmpfs:
    - /scratch

services:
  inspect:
    <<: *common
    command:
      - sh
      - -ec
      - |
        echo "=== process identity ==="
        id
        echo "=== numeric ownership / mode ==="
        for path in /workspace /state /scratch; do
          ls -ldn "$$path"
          stat -c 'path=%n uid=%u gid=%g mode=%a' "$$path"
        done

  write-test:
    <<: *common
    command:
      - sh
      - -c
      - |
        id
        umask 027
        for dir in /workspace /state /scratch; do
          dest="$$dir/from-uid-$$(id -u)-gid-$$(id -g).txt"
          if printf 'demo-file\n' > "$$dest"; then
            echo "WRITE_OK $$dest"
            stat -c 'uid=%u gid=%g mode=%a path=%n' "$$dest"
          else
            echo "WRITE_FAILED $$dest"
          fi
        done

  state-init:
    image: alpine:3.20
    profiles: ["tools"]
    volumes:
      - state-data:/state
    command:
      - sh
      - -ec
      - |
        # Chỉ đổi ownership của named volume lab.
        chown 10001:10001 /state
        chmod 0770 /state
        stat -c 'state uid=%u gid=%g mode=%a' /state

  readonly-check:
    image: alpine:3.20
    profiles: ["tools"]
    volumes:
      - type: bind
        source: ./workspace
        target: /workspace
        read_only: true
        bind:
          create_host_path: false
    command:
      - sh
      - -ec
      - |
        if touch /workspace/should-not-appear.txt; then
          echo "FAIL: readonly mount unexpectedly writable"
          exit 1
        fi
        echo "PASS: readonly mount refused write"

volumes:
  state-data:
```

**Đọc cấu trúc:**

| Service | Nhiệm vụ | Quyền mong muốn |
| --- | --- | --- |
| `inspect` | Xem `id`, owner/mode các đường dẫn | Không sửa file |
| `write-test` | Thử tạo file ở cả ba mount và in kết quả | Thất bại ở mount nào sẽ báo cụ thể |
| `state-init` | Chown/chmod **một named volume lab** | Không mount/chown host `./workspace` |
| `readonly-check` | Kiểm tra write denial tại bind mount RO | Không tạo được file trên host source |

`state-init` và `readonly-check` nằm trong profile `tools`, không chạy mặc định với `up`. Lệnh `docker compose run --rm state-init` nhắm service trực tiếp, phù hợp cho one-off job. YAML anchor `&common`/`*common` chỉ giảm lặp cấu hình; nó không nhân bản volume.

**Cơ chế escaping biến:** trong Compose YAML dùng `$$path`, `$$(id -u)`, `$$dest` để chuyển **một dấu `$`** sang shell của container. Nếu viết trực tiếp `$path` có thể bị Compose nội suy sai trên host trước khi shell chạy. Không tự nhân đôi dấu `$` trong script shell thông thường nằm ngoài Compose model.

### 8.3. Preflight

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --services
```

Nếu Compose không truy cập Engine, sửa daemon/context trước; nếu `./workspace` thiếu, tạo đúng thư mục. Với Docker Desktop, đảm bảo đang chạy **Linux containers**, vì lab dùng Alpine/Linux shell.

### 8.4. Quan sát owner/mode mặc định

```bash
docker compose run --rm inspect
```

Một kết quả ví dụ trên Linux native, workspace do host UID1000 tạo:

```text
uid=0(root) gid=0(root) groups=0(root)
path=/workspace uid=1000 gid=1000 mode=755
path=/state uid=0 gid=0 mode=755
```

Đây **không phải output bắt buộc**: Docker Desktop có thể trình bày UID/GID khác; mode tmpfs có thể khác. Ghi lại số thực tế từ chính máy đang học.

### 8.5. Thử ghi bằng UID mặc định

```bash
docker compose run --rm write-test
```

Lệnh tạo (nếu được phép) các file:

```text
/workspace/from-uid-0-gid-0.txt
/state/from-uid-0-gid-0.txt
/scratch/from-uid-0-gid-0.txt
```

Trên Linux native không remap với workspace thích hợp, Alpine default root thường ghi được. Nhưng trên Desktop/userns, root trong container **vẫn có thể** nhận `WRITE_FAILED` khi host-sharing/ACL không cho phép.

Trên Linux host:

```bash
ls -ln workspace/
```

Nếu file mới root-owned, người dùng host có thể phải dùng quyền khác để xóa/sửa. Đây là lý do nên chạy dev tools dưới UID phù hợp hoặc tách generated output khỏi source.

### 8.6. Thử với UID/GID 10001

```bash
docker compose run --rm --user 10001:10001 inspect
docker compose run --rm --user 10001:10001 write-test
```

Ví dụ kết quả khi workspace thuộc UID1000 mode 0755 và volume mới root-owned mode 0755:

```text
uid=10001 gid=10001 groups=10001
WRITE_FAILED /workspace/from-uid-10001-gid-10001.txt
WRITE_FAILED /state/from-uid-10001-gid-10001.txt
WRITE_OK /scratch/from-uid-10001-gid-10001.txt
```

Lý do:

- `/workspace` là bind mount của thư mục host UID khác, không cho non-owner tạo file.
- `/state` là named volume mới chưa provision cho UID10001.
- `/scratch` thường có tmpfs mode cho phép tạo file tạm, nhưng cần xem mode thực tế.

**Không buộc kết quả Desktop/WSL phải giống bảng này.** Hãy xem owner/mode và backend trước khi kết luận.

### 8.7. Provision một named volume đúng quyền rồi thử lại

Chỉ trong **project lab**, chạy:

```bash
docker compose run --rm state-init
docker compose run --rm --user 10001:10001 inspect
docker compose run --rm --user 10001:10001 write-test
```

Kỳ vọng `/state` báo owner `10001:10001` mode `770` và lệnh ghi trả:

```text
WRITE_OK /state/from-uid-10001-gid-10001.txt
```

Điều này **không thay quyền host `./workspace`**. Nếu `state-init` báo `Operation not permitted`, kiểm tra rootless/userns/volume driver; không chuyển sang chown Docker data root hoặc tắt security policy. Đừng chạy `state-init` với tên project khác rồi kỳ vọng nó sửa đúng volume.

### 8.8. Thử bằng UID/GID của Linux host

Dành cho Linux/WSL shell (macOS có lệnh tương tự nhưng semantics Desktop có thể khác):

```bash
id -u
id -g
docker compose run --rm \
  --user "$(id -u):$(id -g)" inspect
docker compose run --rm \
  --user "$(id -u):$(id -g)" write-test
```

Nếu bind source thuộc chính host user trên native Linux và owner có quyền `w+x`, việc ghi `/workspace` thường thành công. Nếu không, kiểm tra ACL, group, user namespaces và path chain.

Trên Windows PowerShell, `id -u` không cho Linux UID của Windows user; dùng `--user 10001:10001` ở lab để đo Linux identity trong container, **không suy đây là SID Windows**.

### 8.9. Kiểm tra read-only mount

```bash
docker compose run --rm readonly-check
```

Kỳ vọng:

```text
PASS: readonly mount refused write
```

Dù container thường chạy root, một read-only bind mount vẫn từ chối `touch`. Có thể thấy thêm `Read-only file system` trên stderr. Nếu thấy `FAIL: ... writable`, kiểm tra model/daemon/mount trước khi tiếp tục.

**Read-only không bảo đảm dữ liệu bất biến với mọi process:** một container khác có bind RW hoặc chính người dùng host vẫn có thể sửa nguồn.

### 8.10. Xem mount metadata khi cần

Service `inspect` chạy xong rồi container được xóa do `--rm`. Muốn inspect container còn đang chạy trong **lab riêng**, có thể tạo one-off tạm:

```bash
docker compose run -d --name uidgid-mount-inspection \
  inspect sleep 300

docker inspect uidgid-mount-inspection \
  --format '{{range .Mounts}}{{println .Type .Name .Source .Destination .RW}}{{end}}'

docker rm -f uidgid-mount-inspection
```

Nếu tên `uidgid-mount-inspection` đã được dùng trên một daemon chia sẻ, **đừng xóa container lạ** để lấy tên; chọn tên khác thuộc quyền sở hữu của bạn. `docker inspect .Mounts` cho biết loại bind/volume, nguồn thật, đích và read-write. Với Desktop, source có thể đi qua đường dẫn VM khác chuỗi người dùng nhập.

### 8.11. Dọn đúng phạm vi

Giữ named volume cho lần thử sau:

```bash
docker compose down
```

Chỉ khi chắc chắn `state-data` là dữ liệu disposable của project lab:

```bash
# CẢNH BÁO: xóa named volume của project lab.
docker compose down -v
```

Lệnh `down -v` có thể xóa `state-data` nhưng **không xóa thư mục host `workspace`**. Kiểm tra owner/file trong workspace trước khi xóa thủ công. Không dùng `docker system prune`/`volume prune` để dọn một project riêng: các lệnh đó có phạm vi toàn daemon.

## 9. Hướng sửa lỗi permission theo nguyên nhân

| Triệu chứng | Nguyên nhân thường gặp | Hướng sửa có phạm vi |
| --- | --- | --- |
| File output host bị root-owned | Process container chạy root trên bind Linux | Chạy dev tool với UID/GID phù hợp, sửa owner đúng file |
| Non-root không ghi được bind | Owner/group/ACL hoặc directory mode không cho ghi | Cấp quyền đúng thư mục, đúng user/group; dùng artifact dir riêng |
| Non-root không ghi được named volume | Volume chưa provision cho UID service | Init đúng volume, tránh chown Docker data root |
| Chown bind macOS không đổi owner như mong đợi | Desktop filesystem sharing/translation | Kiểm tra quyền host và dùng named volume cho state |
| Windows file chia sẻ bị denied | NTFS ACL, Desktop sharing/policy | Kiểm tra quyền Windows và Desktop, không chmod 777 |
| WSL2 `/mnt/c` có mode lạ | NTFS/WSL metadata translation | So sánh với source trong WSL Linux filesystem |
| File mode cho phép nhưng container không ghi | SELinux, ACL, parent directory, RO mount | Kiểm tra labels/ACL/mount trước |
| Chown báo EPERM | Rootless/userns hoặc volume driver policy | Provision phù hợp, không bật privileged |
| Script báo `bad interpreter` | CRLF, shebang sai hoặc interpreter thiếu | Sửa line endings/shebang, không thay quyền bừa |
| Bind source không tìm thấy | Nhầm path/Docker context | Kiểm tra source trên daemon host |
| DB data permission fail | Owner/mode không phù hợp image, bind backend khác | Tham khảo hướng dẫn image DB, dùng named volume đúng driver |
| Compose healthy nhưng ứng dụng lỗi ghi | Healthcheck chưa thử writable path | Bổ sung kiểm thử nghiệp vụ hoặc readiness phù hợp |

### 9.1. Trình tự an toàn

1. Xác định project và Docker context đúng.
2. Xem service user thực tế và Dockerfile/Compose overrides.
3. Xem mount type, source, destination, read-only.
4. Kiểm tra owner/mode dạng số ở target **và parent directories**.
5. Kiểm tra ACL, SELinux và userns/rootless nếu phù hợp.
6. Xác định host path thuộc native Linux hay Desktop/WSL/NTFS.
7. Thử một tệp giả trong lab để cô lập nguyên nhân.
8. Chỉ sửa **một nguồn cụ thể** (UID, group, volume init, ACL hoặc mount mode).
9. Chạy lại test và kiểm tra file ở host.
10. Dọn đúng project; không xóa dữ liệu production để chữa permission.

### 9.2. Phản ví dụ cần tránh

```bash
# KHÔNG CHẠY:
# sudo chmod -R 777 .
# sudo chown -R 1000:1000 /var/lib/docker
```

Những lệnh này có thể làm mất kiểm soát permission và ownership, lộ secrets, phá database volumes, và **không giải quyết** RO mount, Windows ACL, rootless mapping hoặc SELinux. Cách tốt hơn là xác định đúng UID/GID, thư mục và quyền tối thiểu.

## 10. Rootless Docker và userns-remap

### 10.1. Một UID container không nhất thiết là UID host cùng số

Khi Docker dùng **user namespace remapping**, UID/GID trong container có thể được ánh xạ vào một dải khác trên host. Container UID0 có thể tương ứng một host UID **không đặc quyền**. Vì thế bind path owner UID1000 trên host có thể vẫn từ chối tiến trình trong container hiển thị UID1000.

Điều cần làm:
- Xác nhận rootless/userns-remap đang bật hay không từ cấu hình daemon được quản lý.
- Xác định file source, mapping và giới hạn của storage driver.
- Dùng provision/ownership đúng cơ chế, không sửa toàn bộ host directories.
- Không coi `docker compose run --user "$(id -u):$(id -g)"` là bằng chứng quyền sẽ luôn khớp khi có remap.

### 10.2. Rootless không làm bind mount tự writable

Rootless Docker giúp tránh nhiều thao tác daemon chạy quyền root trên host nhưng **không cấp quyền mới** trên tệp thuộc user khác. Mount, cgroup/network và ownership có thể có giới hạn riêng. Đừng tắt rootless hoặc mở quyền host để một test tùy tiện ghi được; trước hết điều chỉnh data layout và provisioning.

## 11. SELinux, ACL và quyền chia sẻ của Desktop

### 11.1. SELinux trên Linux host

Host có SELinux có thể từ chối I/O dù POSIX mode/owner trông đúng. Docker có những tùy chọn relabel bind mount trên các môi trường hỗ trợ:

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - ./workspace:/workspace:z
```

- `:z` được dùng trong một số trường hợp source cần chia sẻ giữa containers theo cơ chế SELinux label.
- `:Z` được dùng cho nhãn riêng theo container theo cơ chế tương ứng.

**Không relabel thư mục hệ thống/home/data quan trọng**: thay context có thể ảnh hưởng process ngoài Docker và container khác. Chỉ cân nhắc trên directory dành riêng cho container, sau khi xem logs/audit và tài liệu host. Đây không phải giải pháp cho macOS/Windows Desktop.

### 11.2. POSIX ACL

File/directory có thể có ACL cấp quyền riêng cho UID/GID khác ngoài owner/group/other. Trên Linux, xem ACL theo công cụ của host được cấp quyền, đồng thời kiểm tra default ACL cho file mới. Dùng ACL đúng phạm vi thường an toàn hơn mở `other+w` cho toàn thư mục.

ACL không thể biến **read-only mount** thành writable và không tự khắc phục Windows host-sharing policy.

### 11.3. Docker Desktop file access

Nếu macOS/Windows host không cho Docker Desktop truy cập thư mục, việc đổi UID từ 10001 sang 0 trong container có thể không vượt qua host policy. Kiểm tra quyền thư mục/share đúng nơi; không cấp quyền toàn ổ đĩa khi nhu cầu chỉ là một thư mục code.

## 12. Thiết kế Compose portable và ít quyền

### 12.1. Mẫu code RO, data volume RW, temp tmpfs

```yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    read_only: true
    volumes:
      - type: bind
        source: ./src
        target: /app/src
        read_only: true
        bind:
          create_host_path: false
      - type: volume
        source: app-data
        target: /app/data
    tmpfs:
      - /tmp

volumes:
  app-data:
```

**Đây là kiến trúc minh họa, chưa runnable** vì `example/api:1.0` là placeholder và volume cần được provision quyền UID10001. Ý tưởng:

- Code/config thường chỉ cần đọc → mount RO.
- Runtime state → named volume với owner đúng.
- Tệp tạm → tmpfs.
- Root filesystem → read-only nếu image tương thích.

Phân biệt `read_only: true` ở cấp service (root filesystem) với `volumes[*].read_only: true` ở mount. Một mount RW khai tường minh vẫn có thể writable dù root filesystem là RO, nếu process có quyền.

### 12.2. Quyết định theo môi trường

| Môi trường | Source code | State/database | Artifact output | Identity |
| --- | --- | --- | --- | --- |
| Linux dev native | Bind mount để hot reload | Named volume | Bind output path riêng | Có thể dùng UID/GID host phù hợp |
| macOS Desktop | Bind các file cần sửa, xét file I/O | Named volume thường thuận tiện | Chỉ bind khi cần nhìn từ host | Thử quyền thực tế, không suy UID trực tiếp |
| Windows + WSL2 | Ưu tiên source trong Linux filesystem khi dùng Linux toolchain | Named volume | Workspace của job/WSL có quản lý | Phân biệt Linux UID và Windows ACL |
| CI | Image/workspace riêng per job | Named volume theo Compose project | Artifact store riêng | UID cố định với provisioning chuẩn |
| Production | Immutable image/readonly config | Managed storage/volume có backup | Logs/stdout/artifact store | Non-root, quyền tối thiểu và monitoring |

### 12.3. Host path và tính di động

Không hard-code `/Users/alice/...`, `C:\Users\Bob\...` hoặc một ổ đĩa đặc biệt trong Compose dùng chung nếu có thể dùng relative path. Nhưng relative path vẫn phải được phân giải đúng và tồn tại trên daemon host. Một file thiếu không được “chữa” bằng thay đổi ownership của volume khác.

### 12.4. Config và secrets

Config thường mount read-only:

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
```

Với secrets, ưu tiên Compose `secrets` hoặc secret manager. Trong local Compose, file-backed secret có thể được triển khai qua bind mount; các thuộc tính `uid/gid/mode` không phải lúc nào cũng có hiệu lực như một Linux secret filesystem chuyên biệt. Cần kiểm tra **quyền thực tế** mà application non-root nhìn thấy và không mở quyền host secret cho mọi user.

## 13. Database volume và sự khác nhau giữa các filesystem

Một cách dễ gặp lỗi là mount raw PostgreSQL data directory từ thư mục developer:

```yaml
# Cấu hình có rủi ro nếu chưa xác minh backend/permissions:
services:
  db:
    image: postgres:16-alpine
    volumes:
      - ./pgdata:/var/lib/postgresql/data
```

PostgreSQL cần ownership, fsync, locks, WAL, rename và latency phù hợp. Thư mục host Windows/macOS chia sẻ qua Linux VM có thể không có cùng đặc tính hoặc hiệu năng như native Linux filesystem. Không mặc định `chown` trong container thay đổi Windows ACL/mode theo ý muốn.

Với dev đa nền tảng, named volume của Docker thường thuận tiện cho dữ liệu PostgreSQL/Redis/RabbitMQ khi driver và image hỗ trợ. Nhưng:

- Named volume vẫn cần permission phù hợp với user server.
- Nó không tự backup/replicate giữa Docker Engines.
- Không scale hai PostgreSQL server cùng một PGDATA để “làm HA”.
- Backup database đang chạy nên dùng công cụ DB như `pg_dump`/`pg_basebackup` hoặc snapshot có phối hợp đúng tài liệu, **không** đơn giản tar raw data files.

## 14. Quy trình troubleshoot có thứ tự

| Triệu chứng | Cách nghĩ đúng |
| --- | --- |
| `Permission denied` | Owner/group/mode, parent directory, ACL, SELinux hoặc host-sharing policy |
| `Operation not permitted` | Chown/capability/user namespace/volume driver hạn chế thao tác |
| `Read-only file system` | Mount/filesystem RO; chmod không thay trạng thái RO |
| `No such file or directory` | Sai source, path, context hoặc file chưa tồn tại |
| `Not a directory` / `Is a directory` | Bind source và target khác loại |
| `Bad interpreter` | Shebang/CRLF hoặc interpreter thiếu |
| Script không chạy với `./script.sh` | Executable bit/noexec/shebang; thử `sh script.sh` để cô lập |
| App chạy được nhưng editor không sửa output | File root-owned hoặc host ACL |
| Healthcheck PASS nhưng app không ghi được | Healthcheck chưa thử đúng writable path |

Checklist chẩn đoán:

1. Đúng Docker context, project name và Compose file.
2. Đúng mount source/target, loại bind/volume/tmpfs, RW/RO.
3. Đúng process UID/GID/supplementary groups.
4. Đúng owner/mode của target và toàn bộ parent path.
5. Có ACL/SELinux/userns/rootless/host sharing không?
6. Có source Windows NTFS/WSL2/macos VM translation không?
7. Test bằng file giả trong một thư mục riêng.
8. Sửa tối thiểu một chỗ rồi test lại.
9. Kiểm tra dữ liệu của project khác không bị ảnh hưởng.
10. Không dùng global prune hoặc xóa volume để chữa permission.

## 15. Bài tập và lời giải

### 15.1. Mode file và directory

Giả sử:

```text
drwxr-xr-x  1000 1000 /workspace
-rw-r-----  1000 2000 /workspace/report.txt
```

Process `uid=10001, gid=2000`:

- **Tạo `new.txt`?** Thường không: directory 0755 không cho group/other `w`.
- **Đọc `report.txt`?** Có thể, vì group 2000 có `r` và directory có `x`.
- **Ghi `report.txt`?** Không, vì group thiếu `w`.

Giả định không có policy/ACL/namespace khác.

### 15.2. Dockerfile đã chown nhưng bind vẫn fail

Dockerfile có:

```dockerfile
RUN mkdir -p /app/data && chown 10001:10001 /app/data
USER 10001:10001
```

Compose:

```yaml
volumes:
  - ./data:/app/data
```

**Đáp án:** bind source host che directory đã chown trong image. Phải cấp quyền cho host source/đổi sang named volume được provision đúng.

### 15.3. Root và RO

Process UID0 mount `./config:/config:ro`, cố `chmod 777 /config/file` và ghi.

**Đáp án:** RO mount chặn ghi; quyền root không giải quyết. Sửa source theo quy trình rồi recreate/reload nếu cần.

### 15.4. Nhiều group

Process `10001:10001`, thư mục group owner là GID2000 và mode `0770`.

**Đáp án:** cần supplementary group GID2000 hoặc thay group/ACL có chủ đích; `user: "10001:10001"` không mặc nhiên đưa process vào group2000.

### 15.5. Volume root-owned

Volume mới có `0:0 0755`, app chạy `10001` không ghi.

**Đáp án:** provision đúng target volume với owner/group hoặc ACL theo image/backend. Không chạy `chmod -R 777` host.

### 15.6. Windows WSL2

Source trong `/mnt/c/Users/...` có mode lạ và non-root container fail.

**Đáp án:** kiểm tra NTFS ACL, WSL metadata, Docker Desktop sharing; thử project disposable ở Linux filesystem `/home/...`. Không chmod cả ổ C.

### 15.7. SELinux

Mode 0664, owner/group trùng nhưng host logs có SELinux denial.

**Đáp án:** kiểm tra security labels và host audit. Nếu được phép, relabel một bind source riêng đúng mục đích; không disable SELinux hoặc relabel thư mục hệ thống.

### 15.8. Rootless/userns

Host UID1000 bằng container `id -u` nhưng bind vẫn deny.

**Đáp án:** kiểm tra UID mapping/capability backend, không suy numeric equality đồng nghĩa host identity khi namespace remapping.

### 15.9. File-backed secret

App non-root không đọc được `/run/secrets/credential`, người khác đề nghị `chmod 777`.

**Đáp án:** không làm vậy. Xem secret provisioning/mount mode, UID/GID thực tế, policy của Docker Desktop/Compose; cấp quyền đọc tối thiểu hoặc secret manager phù hợp, không in secret khi debug.

### 15.10. CI và host path

CI job A/B có project name khác nhau nhưng cùng bind `/shared/output:/output`.

**Đáp án:** hai job vẫn ghi vào cùng host path và có thể xung đột permission/race. Tách workspace/output path theo job hoặc dùng named volume project-scoped.

## 16. 15 câu hỏi tự kiểm tra nhanh

**1. UID và GID là gì?** UID định danh user, GID định danh group dùng trong kiểm tra quyền Linux.

**2. Tên user giống nhau trên host/container có đủ không?** Không, tên có phạm vi riêng; kiểm tra numeric IDs.

**3. Muốn tạo file mới trong directory thường cần gì?** Quyền `w+x` trên parent cùng các policy liên quan.

**4. Vì sao file writable nhưng không xóa được?** Xóa tên file phụ thuộc quyền parent directory, sticky bit/policy nếu có.

**5. Dockerfile `COPY --chown` có sửa bind mount host không?** Không; bind mount che nội dung image.

**6. Compose `user:` có tự chown named volume không?** Không.

**7. `group_add` dùng cho điều gì?** Bổ sung nhóm cho process khi cần truy cập tài nguyên được cấp group permission.

**8. Host UID từ `id -u` có luôn khớp trong Desktop không?** Không, có lớp VM/file-sharing/namespace.

**9. Anonymous volume có giống tmpfs không?** Không; anonymous volume là storage volume, tmpfs không bền vững.

**10. Root container có ghi vào RO mount được không?** Không.

**11. Windows ACL có giống Linux UID1000 không?** Không; Windows dùng SID/ACL.

**12. WSL2 `/home` và `/mnt/c` có luôn cùng permission semantics không?** Không.

**13. SELinux `:z/:Z` dùng để sửa lỗi nào?** Relabel phù hợp trên host hỗ trợ SELinux, không phải giải pháp Desktop Windows.

**14. `docker compose down -v` có xóa bind source host không?** Không theo hành vi bình thường; nó có thể xóa named/anonymous volumes liên quan.

**15. Project name riêng có tự cô lập hai job cùng bind host path không?** Không; cùng path host vẫn chia sẻ dữ liệu.

## 17. Checklist trước khi chia sẻ Compose giữa các hệ điều hành

- [ ] Đã xác định image chạy Linux hay Windows containers.
- [ ] Có lệnh kiểm tra UID/GID và groups của process thực tế.
- [ ] Không nhầm tên user với numeric ID.
- [ ] Đã kiểm tra mode và quyền parent directory, không chỉ file.
- [ ] Đã phân biệt Dockerfile USER, Compose user, one-off --user.
- [ ] Không khai mặc định UID1000 cho mọi nền tảng/CI.
- [ ] Host bind source tồn tại đúng path và Docker daemon context.
- [ ] Biết bind/named volume/tmpfs/anonymous volume đang dùng cho dữ liệu nào.
- [ ] Code/config mount RO khi không cần sửa từ container.
- [ ] State database nằm trên volume/driver có semantics phù hợp và được backup.
- [ ] Named volume đã được provision owner/mode cho non-root app.
- [ ] Với macOS/Windows, đã xét Desktop file sharing và host ACL.
- [ ] Với WSL2, đã xét source nằm trên Linux filesystem hay `/mnt/c`.
- [ ] Với Linux SELinux, đã kiểm tra labels mà không relabel host bừa bãi.
- [ ] Với rootless/userns-remap, không giả định UID bằng số là quyền tương đương.
- [ ] Đã kiểm tra CRLF, shebang, executable bit và filename case.
- [ ] Không dùng `privileged`, Docker socket hoặc `chmod -R 777` để che lỗi.
- [ ] CI jobs có workspace, project name và artifact path riêng.
- [ ] Cleanup không xóa named volumes dữ liệu thật hoặc file host ngoài phạm vi.
- [ ] Mọi điều chỉnh quyền đã được kiểm chứng bằng test đọc/ghi và kiểm tra owner.

## 18. Tổng kết

- **UID/GID là danh tính dạng số của Linux process**; container username không tự liên hệ với host username.
- **Quyền file và quyền directory khác nhau**. Tạo/xóa tên file thường cần write + execute trên parent directory.
- **Dockerfile `USER`, Compose `user:`, `run --user`** chỉ định process identity nhưng không tự thay ownership của bind/named volume.
- **Linux Engine native** thường phản ánh UID/GID trực tiếp trên POSIX bind filesystem khi không remap; **Docker Desktop macOS/Windows** có Linux VM và file-sharing policy khác.
- **WSL2** có thể dùng Linux filesystem hoặc Windows filesystem qua `/mnt/c`; quyền và performance không nhất thiết giống nhau.
- **Named volume** thích hợp cho state không cần sửa trực tiếp từ host, nhưng vẫn cần provision đúng và backup khi quan trọng.
- **Read-only mounts, userns/rootless, ACL và SELinux** có thể giới hạn root container; `chmod` không giải quyết mọi lớp.
- **Phân tách code/config RO, state volume RW và temp tmpfs** giúp Compose portable và giảm rủi ro.
- **Chẩn đoán bằng id/stat/mounts trước khi sửa quyền**, dùng thao tác nhỏ đúng scope, không cấp world-write hoặc xóa volume để thử may rủi.

### Tài liệu chính thức để tham khảo

- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/)
- [Docker Docs — Compose services: user](https://docs.docker.com/reference/compose-file/services/#user)
- [Docker Docs — Compose services: group_add](https://docs.docker.com/reference/compose-file/services/#group_add)
- [Docker Docs — Compose service volumes](https://docs.docker.com/reference/compose-file/services/#volumes)
- [Docker Docs — Dockerfile USER](https://docs.docker.com/reference/dockerfile/#user)
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/)
- [Docker Docs — User namespace remapping](https://docs.docker.com/engine/security/userns-remap/)
- [Docker Docs — Docker Desktop file sharing settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/#file-sharing)
- [Docker Docs — Docker Desktop WSL 2 integration](https://docs.docker.com/desktop/features/wsl/)
- [Docker Docs — Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Microsoft Learn — File permissions in WSL](https://learn.microsoft.com/en-us/windows/wsl/file-permissions)
- [Microsoft Learn — WSL filesystem guidance](https://learn.microsoft.com/en-us/windows/wsl/filesystems)

Khi một container báo `Permission denied`, đừng vội sửa tất cả file thành writable. Hãy trả lời **process là ai (UID/GID), source và mount là gì (bind/volume/tmpfs), filesystem/VM/host nào kiểm soát quyền, và hạn chế nào đang áp dụng**. Đó là cơ sở để một cấu hình Docker Compose chạy ổn định, ít quyền và có thể tái tạo trên Linux, macOS, Windows và WSL2.
