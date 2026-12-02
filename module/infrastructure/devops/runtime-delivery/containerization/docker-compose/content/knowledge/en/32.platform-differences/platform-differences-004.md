# Nhận diện ảnh hưởng của WSL và filesystem tới hiệu năng bind mount

## 1. Vì sao cùng một file Compose nhưng máy này nhanh, máy kia chậm?

Một nhóm dùng Docker Compose để chạy API Node.js, frontend, PostgreSQL và Redis trong môi trường phát triển. Trên Linux, `docker compose up --build` và hot reload diễn ra tương đối nhanh. Trên Windows dùng Docker Desktop với WSL2, cùng repository đó có thể gặp các biểu hiện:

- `npm install`, `npm ci`, `pip install -e .` hoặc bài test tạo nhiều file nhỏ chạy lâu hơn khi mã nguồn đặt dưới `C:\Users\...`.
- Truy cập từng file nhỏ qua bind mount có độ trễ lớn dù CPU, RAM và Docker image tương tự.
- IDE lưu một file trên Windows nhưng trình theo dõi thay đổi trong Linux container không nhận sự kiện kịp thời.
- Một ứng dụng phát triển quét `node_modules`, `.git`, cache hoặc hàng chục nghìn file trên bind mount, làm độ trễ tăng mạnh.
- Chuyển repository vào `~/projects` của WSL làm tác vụ nhanh hơn, nhưng người dùng vẫn cần mở dự án bằng editor Windows.
- Permission, ký tự xuống dòng hoặc tính phân biệt chữ hoa/chữ thường khác nhau khiến ứng dụng lỗi theo cách dễ nhầm với vấn đề hiệu năng.

Nguyên nhân có thể không nằm ở Dockerfile, Compose CLI hay sức mạnh CPU, mà nằm ở **đường đi I/O** khi container truy cập filesystem qua một bind mount.

Bài **“Nhận diện ảnh hưởng của WSL và filesystem tới hiệu năng bind mount”** thuộc chương **Khác biệt nền tảng** của module **DEVOPS_DOCKER_COMPOSE**. Module hướng dẫn sử dụng Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường, healthcheck; dựng stack phát triển/kiểm thử tích hợp có thể tái tạo, xử lý dependencies, secrets, dữ liệu bền vững và sự cố runtime. Trong bối cảnh ấy, hiểu filesystem giúp lựa chọn đúng vị trí đặt **source code**, **cache**, **database**, **bind mount** và **named volume** ở từng nền tảng.

**Sau bài học, bạn có thể:**

1. Phân biệt WSL1, WSL2, Linux filesystem của distro và Windows filesystem được mount qua `/mnt/c`.
2. Giải thích vì sao workload tạo/đọc/stat hàng nghìn file nhỏ nhạy cảm với chi phí đi qua ranh giới Windows–Linux.
3. Phân biệt Docker Desktop WSL integration, Docker Engine chạy độc lập trong distro WSL và remote Docker context.
4. Xác minh bind mount source thực tế bằng `docker compose config`, `docker inspect .Mounts` và lệnh nhận diện filesystem.
5. Chạy lab so sánh cùng một chương trình Python I/O qua bind mount từ thư mục Linux WSL, bind mount từ thư mục Windows NTFS và named volume.
6. Nhận diện file watcher/hot reload không nhận sự kiện và đánh giá giải pháp polling có chi phí CPU.
7. Phân biệt vấn đề filesystem performance với permissions, CRLF/LF, symlink, case sensitivity, antivirus hoặc thiếu tài nguyên.
8. Tổ chức workflow dùng editor Windows nhưng thao tác Git, build, tests và Compose gần filesystem Linux.
9. Chọn named volume cho database và dữ liệu bền vững thay vì mặc định bind `PGDATA` vào Windows host directory.
10. Thiết lập checklist chẩn đoán có số đo thay vì kết luận “WSL luôn chậm” hay đổi cấu hình mù quáng.

> **Phạm vi:** Bài tập chỉ thao tác với hai thư mục test mới và một Docker Compose project thử nghiệm. Không chỉnh `/etc/wsl.conf`, cấu hình Docker Desktop toàn máy, Windows registry, antivirus hoặc volume ứng dụng thật. Kết quả benchmark phụ thuộc Windows/WSL/Docker Desktop phiên bản, máy tính, đĩa, antivirus, số file và workload — **không có một hệ số nhanh/chậm áp dụng cho tất cả**.

## 2. Tách bốn tầng: Windows, WSL, Docker Engine và container

### 2.1. WSL2 không chỉ là một terminal Bash

WSL (Windows Subsystem for Linux) cho phép chạy môi trường Linux trên Windows. Với **WSL2**, các distro Linux hoạt động trên nền kernel Linux trong môi trường ảo hóa nhẹ. Thông thường distro lưu filesystem Linux của mình trên một ổ đĩa ảo định dạng Linux, thường là **ext4 trong VHDX**, còn ổ `C:\` của Windows thường là **NTFS**.

Khi mở terminal Ubuntu trên WSL2, có hai nhóm đường dẫn khác nhau:

| Đường dẫn gõ trong WSL | Vị trí thường gặp | Đặc tính chính |
| --- | --- | --- |
| `/home/<linux-user>/project` hoặc `~/project` | Filesystem Linux của distro, thường ext4 | Metadata, permission và I/O Linux-native hơn |
| `/mnt/c/Users/<windows-user>/project` | Ổ Windows `C:\` được WSL trình bày qua cơ chế mount Windows drive | Truy cập filesystem khác hệ điều hành, có overhead và semantics khác |
| `/mnt/d/...` | Ổ Windows khác nếu được mount | Tùy filesystem/ổ, quyền, đồng bộ và cơ chế truy cập |
| `/tmp` trong distro | Filesystem tạm theo môi trường Linux hiện tại | Không tự đồng nghĩa persistent host volume |
| `/workspace` bên trong container | Mount target hoặc image filesystem | Không thể suy source host chỉ từ tên target |

**Lưu ý:** `/home` không phải lúc nào cũng ext4 và `/mnt/c` không phải trong mọi cài đặt đều có cùng backend. Có thể là mount ngoài, distro import/custom VHD, remote storage hoặc cấu hình WSL khác. Luôn kiểm tra filesystem thực tế trước khi gán nguyên nhân.

### 2.2. Docker Desktop với WSL2 và Docker Engine trong distro là hai mô hình

Trên Windows phổ biến có **Docker Desktop dùng WSL2 backend**. Docker Desktop vận hành Docker Engine ở môi trường Linux riêng và có cơ chế **WSL integration** giúp Docker CLI bên trong một distro như Ubuntu gọi được Engine đó.

Nhưng còn một mô hình khác: người dùng tự cài Docker Engine và `dockerd` **trực tiếp trong distro WSL**. Hai mô hình có thể có contexts, image stores, volumes và cơ chế path sharing khác nhau.

Đừng suy rằng chỉ vì lệnh `docker` chạy được trong terminal Ubuntu thì Engine đang chạy “bên trong Ubuntu distro này”. Kiểm tra:

```bash
docker context show
docker info --format 'server={{.ServerVersion}} os={{.OperatingSystem}} root={{.DockerRootDir}}'
docker compose version
```

Lệnh trên **chỉ đọc** thông tin Engine. Nó không tự xác minh chính xác topology file sharing, nhưng giúp phát hiện bạn đang dùng nhầm một context/daemon khác với bối cảnh dự kiến.

Trên PowerShell Windows, có thể kiểm tra distro và phiên bản WSL:

```powershell
wsl --list --verbose
wsl --status
```

Đọc cột `VERSION` để biết distro chạy WSL1 hay WSL2. Các lệnh quản lý WSL có thể khác đôi chút theo bản Windows/WSL. Nếu hệ thống dùng WSL1 hoặc Docker Engine remote khác, những giả thuyết về WSL2 ext4/DrvFs cần điều chỉnh.

### 2.3. Docker context là một phần của “host”

Trong Compose:

```yaml
services:
  app:
    image: python:3.12-alpine
    volumes:
      - type: bind
        source: ./src
        target: /workspace
```

`./src` được Compose CLI resolve theo quy tắc base/project directory; nhưng Docker Engine cần thực sự truy cập được **source bind mount trên Docker host**. Với Docker Desktop có tích hợp WSL, Desktop xử lý chia sẻ đường dẫn qua backend tương ứng. Với một **remote Docker daemon**, path trong máy bạn có thể không tồn tại trên host remote.

**Không** dùng kết quả test ở Docker context `desktop-linux` để kết luận về một VM Linux remote hay một Engine khác chạy trong WSL. Cũng đừng chuyển Docker context hoặc khởi chạy thêm `dockerd` để “tối ưu” khi chưa hiểu hệ thống đang dùng.

## 3. Đường đi của I/O: vì sao bind mount từ `/mnt/c` có thể tốn kém?

### 3.1. Sơ đồ khái niệm

```mermaid
flowchart TD
    A["App trong Linux container"] --> B{"Bind source là gì?"}
    B -->|"Linux path trong WSL distro"| C["WSL Linux filesystem<br/>thường ext4"]
    B -->|"Windows drive từ WSL"| D["WSL/Windows file access layer<br/>ví dụ DrvFs qua /mnt/c"]
    D --> E["Windows filesystem<br/>ví dụ NTFS, filter drivers"]
    B -->|"Named volume"| F["Docker-managed storage<br/>thường trên Linux Engine filesystem"]
    C --> G["I/O và metadata operations"]
    E --> G
    F --> G
    G --> H["Latency, throughput, file events<br/>phụ thuộc topology và workload"]
```

Sơ đồ này **không** mô tả chính xác mọi phiên bản Docker Desktop. Đường đi qua virtualization/file sharing có thể thay đổi theo backend, Windows/WSL build và Docker Desktop version. Giá trị của sơ đồ là nhắc rằng **một bind mount không tự có cùng đường đi I/O trên mọi filesystem**.

### 3.2. Tại sao file nhỏ quan trọng hơn dung lượng tổng?

Giả sử có hai workload:

- **A:** đọc một file 1 GiB theo khối lớn, liên tục.
- **B:** tạo 20.000 file 2 KiB, sau đó `stat`, mở, đọc, đổi tên và xóa từng file.

Cả hai có thể truyền một lượng bytes đáng kể, nhưng workload B yêu cầu **rất nhiều syscall/metadata operations** như `open`, `stat`, `readdir`, `close`, `unlink`. Khi mỗi thao tác phát sinh overhead qua boundary Windows–Linux, tổng độ trễ có thể tăng đáng kể dù tổng dữ liệu chỉ vài chục MiB.

Đây là lý do `node_modules`, dependency caches, package managers, incremental compilers, test runners và Git scans thường là ví dụ nhạy cảm khi repository nằm trên Windows filesystem và được bind vào Linux container.

### 3.3. Hiệu ứng bộ nhớ đệm và filesystem watcher

Kết quả đo còn chịu ảnh hưởng của:

- Page cache/metadata cache và tác vụ đã chạy trước đó (warm cache).
- Windows Defender hoặc phần mềm antivirus/filter drivers quét file mới.
- OneDrive/backup/sync client đang theo dõi thư mục.
- Indexer, IDE, Git background scans.
- Dung lượng/loại disk, IOPS, CPU/thermal throttling, WSL VM memory.
- Docker Desktop/WSL version và cơ chế file sharing đang dùng.
- Số lượng container truy cập cùng mount, bind mount mode và quyền file.

Một bài test nhỏ lặp 1 lần không thể tách mọi ảnh hưởng. Vì vậy ta sẽ dùng **cùng image, cùng script, cùng số file, cùng Engine** rồi **chỉ đổi bind source**, chạy lặp lại để quan sát độ lệch chứ không “đoán” nguyên nhân.

## 4. Bind mount, named volume và image filesystem không thay thế cho nhau

| Loại lưu trữ | Trong Compose | Mục đích phù hợp | Hệ quả cần nhớ |
| --- | --- | --- | --- |
| Bind mount từ WSL Linux | `source: /home/user/project`, `type: bind` | Source code cần sửa trực tiếp trong WSL, hot reload | Phụ thuộc tích hợp Docker/WSL và quyền/mount thực tế |
| Bind mount từ Windows drive | `source: /mnt/c/Users/...` | Dev workflow yêu cầu truy cập code trên NTFS | Metadata/file watcher/perms có thể khác, cần đo |
| Named volume | `type: volume`, `source: app_data` | Database, state bền vững trong Docker Engine | Không tự hiện thành folder source code dễ sửa trên host |
| Image filesystem | `COPY` source vào image khi build | Code/dependencies bất biến cho CI/release | Thay source cần build/recreate; không có live edit qua bind |
| tmpfs | `type: tmpfs` | Temp files/scratch có thể mất | Không dùng để giữ database hoặc uploads |

**Quy tắc định hướng:** Với Docker Desktop WSL2 và các tác vụ Linux có nhiều file nhỏ, thường nên ưu tiên để **repository và tools Linux chạy trên filesystem Linux của WSL**, nếu workflow cho phép. Với database PostgreSQL/MySQL trong container, named volume do Engine quản lý thường là lựa chọn an toàn và phù hợp hơn một bind mount PGDATA sang `/mnt/c`.

Đây là **khuyến nghị theo mô hình và workload**, không phải lời hứa named volume luôn nhanh nhất hoặc bind từ NTFS luôn chậm. Thực tế còn quyền, latency, caching, consistency, backup và độ bền dữ liệu.

### 4.1. Điều `docker compose config` cho biết

Giả sử:

```yaml
services:
  app:
    image: python:3.12-alpine
    volumes:
      - type: bind
        source: "${SOURCE_DIR:?SOURCE_DIR is required}"
        target: /workspace
        bind:
          create_host_path: false
```

Khi chạy:

```bash
SOURCE_DIR="$HOME/my-project" docker compose config
```

Compose sẽ xuất source đã nội suy/resolve. Nhưng `config` **không đo hiệu năng**, không chứng minh Docker Engine truy cập được source và không phân biệt tự động “WSL ext4 tốt hơn” cho mọi workload. Sau khi tạo container, cần so runtime `docker inspect .Mounts` và test thực tế.

### 4.2. Tránh nhầm `./data` và `data`

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - ./data:/var/lib/postgresql/data
```

Đó là **bind mount**, source thường được resolve tới một thư mục host theo base Compose file. Khác với:

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
```

Đây là **named volume** do Docker quản lý. Khi dùng WSL2, hai kiểu storage có thể có performance và permission semantics khác biệt. Không đổi từ bind sang named volume rồi kết luận dữ liệu “bị xóa”: nó có thể còn trong source cũ, trong khi DB vừa khởi tạo một storage khác.

## 5. Nhận diện filesystem thực tế trước khi tối ưu

### 5.1. Lệnh chỉ đọc trong terminal WSL

Ví dụ từ distro Ubuntu:

```bash
pwd -P
printf 'home=%s\n' "$HOME"
df -T "$HOME"
df -T /mnt/c
findmnt -T "$HOME"
findmnt -T /mnt/c
```

Nếu một công cụ như `findmnt` không có sẵn, dùng `mount` và `df -T` đã có hoặc công cụ quản trị tương đương; không cần cài thêm gói chỉ để đổi giả thuyết. Đọc **filesystem type/mount source** thực, không suy từ ký tự `/`.

Thông thường:

- `~/project` ở distro WSL2 trên filesystem Linux (thường ext4).
- `/mnt/c/project` ở Windows drive (thường qua DrvFs/9P-like interoperability), không phải cùng filesystem với WSL home.

Kết quả thực tế phụ thuộc WSL config, distro, Windows version và cách mount.

### 5.2. Windows nhìn thấy filesystem Linux qua UNC

Windows có thể truy cập file trong distro qua đường dẫn như:

```text
\\wsl$\Ubuntu\home\<linux-user>\project
```

hoặc các đường UNC khác tùy phiên bản WSL/distro. **Không** xem một đường UNC là source Linux path của bind mount trong container. Nếu command chạy trong Ubuntu WSL, source nên dùng đường dẫn Linux `/home/...`; nếu dùng editor Windows, nên mở dự án bằng tính năng **Remote WSL** của editor khi có hỗ trợ.

Truy cập file Linux thường xuyên từ các ứng dụng Windows thông qua UNC cũng có chi phí giao tiếp qua boundary, đặc biệt khi chúng quét hàng nghìn file. Phương án thực tế là **để Git, package manager, build và tests chạy bên trong WSL** gần source; editor chỉ là giao diện người dùng.

### 5.3. Chẩn đoán source đã mount trên container

Sau khi tạo một container thử nghiệm:

```bash
docker compose -p wsl-io-lab ps -a
cid="$(docker compose -p wsl-io-lab ps -q app)"
docker inspect --format '{{json .Mounts}}' "$cid"
```

Đây là lệnh mẫu cho service `app` giả định; trong **lab thật** phía sau tên service là `bench-bind`. Điều cần đọc là `Type=bind`, `Source` và `Destination=/workspace`, không chỉ tên container.

Nếu Compose CLI đang trỏ remote Docker context, Docker daemon có thể không truy cập source mà local WSL nhìn thấy. `docker compose config --quiet` pass vẫn chưa đủ để khẳng định mount chạy được.

## 6. Quy tắc thực hành trước khi chuyển repository

**Đừng di chuyển cả workspace ngay khi thấy một lệnh chậm.** Chọn một thay đổi có thể cô lập và đo.

1. Xác nhận Windows đang dùng WSL2, Docker Desktop WSL integration hoặc Engine độc lập theo thiết kế.
2. Xác định chính xác path của repository/container mount; đừng chỉ nhìn tab terminal đang ghi “Ubuntu”.
3. Kiểm tra test đang tốn thời gian ở **metadata file I/O**, network package download, CPU compile hay DB/registry; các nguyên nhân khác nhau cần giải pháp khác nhau.
4. Đo một benchmark nhỏ với cùng image/Engine ở hai nguồn WSL Linux và Windows mount.
5. Nếu chuyển source, giữ Git metadata/dependency environment nhất quán, kiểm soát line endings, symlink và case-sensitivity.
6. Chọn vị trí data/database riêng với source code; migration volume cần backup và restore, không kéo `PGDATA` giữa filesystems khi DB đang chạy.
7. Sau thay đổi, so kết quả benchmark **và** tác vụ thực: `npm ci`, test suite, hot reload, DB query và file watcher.

**Không thay đổi đồng thời** WSL config, antivirus settings, Docker Desktop memory, source location và Docker Compose YAML rồi kết luận một điều nào đó đã làm nhanh hơn. Hãy đổi một biến mỗi lượt để còn biết nguyên nhân.

## 7. Thiết kế lab đo I/O bind mount có kiểm soát

Lab dùng cùng **Python image, script, Docker Engine và số lần thao tác** ở ba tình huống:

| Nhãn | Source | Đường đi cần so sánh |
| --- | --- | --- |
| `WSL-LINUX` | Directory trong `~/wsl-bind-io-lab/linux-data` của WSL distro | Bind mount từ Linux filesystem |
| `WINDOWS-DRIVE` | Directory trong Windows user profile, truy cập từ WSL qua `/mnt/c/...` | Bind mount từ Windows filesystem qua tích hợp WSL/Docker |
| `DOCKER-VOLUME` | Compose-managed named volume `bench_data` | Docker volume trong Engine; đối chứng khác kiểu storage |

**Mục tiêu không phải lập kỷ lục tốc độ** mà là học cách chứng minh nguồn I/O và phân biệt ảnh hưởng của filesystem. Một named volume có đặc tính sử dụng khác bind mount: nó thuận tiện cho dữ liệu Docker quản lý nhưng không thay thế nhu cầu live-edit source từ IDE.

### 7.1. Yêu cầu môi trường

- Windows có WSL2, một distro Linux như Ubuntu và terminal chạy **bên trong distro**.
- Docker Engine/Compose V2 chạy được từ terminal WSL (Docker Desktop WSL integration hoặc một Engine đã được xác định rõ).
- Có thể tải `python:3.12-alpine`; bài watcher tùy chọn cần thêm `node:22-alpine`.
- Có quyền tạo thư mục test trong WSL home và Windows user profile; không chạy với thư mục production, thư mục có dữ liệu riêng tư hoặc source repository đang dùng.
- Docker context dùng xuyên suốt cùng một Engine để so sánh. Không thử trên remote daemon không truy cập được source.
- Cần có chút disk headroom: benchmark chỉ tạo vài trăm file tạm và khoảng 16 MiB dữ liệu mỗi lượt, nhưng image/volume cũng tốn dung lượng.
- Chọn project name `wsl-io-lab` **chỉ khi không trùng tài nguyên thật**. Nếu đã có, chọn tên khác cho toàn bộ lệnh.

### 7.2. Cây thư mục

```text
WSL Linux filesystem:
  ~/wsl-bind-io-lab/
  ├── compose.yaml
  └── linux-data/          # Nơi benchmark tạo file tạm

Windows filesystem, xem từ WSL:
  /mnt/c/Users/<windows-user>/wsl-bind-io-lab/
  └── data/                # Một thư mục test mới khác
```

Chỉ tạo `compose.yaml` và hai directory dữ liệu test. Không cần copy repository thật hoặc các secret files.

### 7.3. Tạo thư mục phía Linux WSL

Trong terminal WSL:

```bash
mkdir -p "$HOME/wsl-bind-io-lab/linux-data"
cd "$HOME/wsl-bind-io-lab"

LINUX_SOURCE="$HOME/wsl-bind-io-lab/linux-data"
test -d "$LINUX_SOURCE"
printf 'Linux bind source: %s\n' "$LINUX_SOURCE"
```

Giữ vị trí `compose.yaml` **trong WSL Linux filesystem** cho cả ba phép thử, để tránh biến “Compose file nằm đâu” thành một yếu tố khác ngoài bind source.

### 7.4. Tạo thư mục test phía Windows

Nếu WSL interop đang bật, có thể tìm Windows user profile từ WSL:

```bash
windows_profile="$(cmd.exe /C 'echo %USERPROFILE%' | tr -d '\r')"
windows_home="$(wslpath -u "$windows_profile")"

WINDOWS_SOURCE="$windows_home/wsl-bind-io-lab/data"
mkdir -p "$WINDOWS_SOURCE"

test -d "$WINDOWS_SOURCE"
printf 'Windows bind source seen from WSL: %s\n' "$WINDOWS_SOURCE"
```

Trên cấu hình Windows phổ biến, output sẽ giống `/mnt/c/Users/Alice/wsl-bind-io-lab/data`, nhưng **không hard-code username**. Nếu `cmd.exe` interop hoặc `wslpath` không dùng được, người học hãy xác định thủ công một directory thử nghiệm **thuộc quyền sở hữu của mình** trên Windows drive rồi gán:

```bash
# Sửa đường dẫn dưới đây theo máy của bạn, không copy nguyên placeholder.
WINDOWS_SOURCE="/mnt/c/Users/<windows-user>/wsl-bind-io-lab/data"
```

**Quan trọng:** Chỉ gán biến như trên sau khi đã thay `<windows-user>` thành tên/path thật. Không tạo thư mục vào profile của người dùng khác hoặc dưới thư mục hệ thống Windows. Nếu Windows user folder chứa khoảng trắng, mọi lệnh lab đã bao quanh biến path bằng quotes.

### 7.5. Preflight xác minh hai nguồn không trỏ cùng filesystem

```bash
printf 'LINUX_SOURCE=%s\n' "$LINUX_SOURCE"
printf 'WINDOWS_SOURCE=%s\n' "$WINDOWS_SOURCE"

df -T "$LINUX_SOURCE" "$WINDOWS_SOURCE"
findmnt -T "$LINUX_SOURCE"
findmnt -T "$WINDOWS_SOURCE"

docker context show
docker compose version
```

Nếu cả hai source thực tế nằm trên cùng filesystem hoặc context đang remote và không mount được, kết quả test sẽ không trả lời câu hỏi WSL Linux-vs-Windows. Dừng, điều chỉnh setup và đo lại. **Không** chuyển Docker context sang Engine khác chỉ để có “kết quả nhanh hơn”.

## 8. File `compose.yaml` cho ba phép benchmark

Tạo `compose.yaml` trong `~/wsl-bind-io-lab`:

```yaml
x-bench-common: &bench-common
  image: python:3.12-alpine
  working_dir: /workspace
  environment:
    BENCH_LABEL: "${BENCH_LABEL:-unnamed}"
    BENCH_FILES: "600"
  command:
    - python
    - -u
    - -c
    - |
      import os
      import tempfile
      import time
      from pathlib import Path

      n = int(os.environ.get("BENCH_FILES", "600"))
      if not 1 <= n <= 2000:
          raise ValueError("BENCH_FILES must be between 1 and 2000")

      label = os.environ.get("BENCH_LABEL", "unnamed")
      root = Path("/workspace")
      payload = b"x" * 4096
      large_payload = b"y" * (16 * 1024 * 1024)
      print(f"BENCH_START label={label} files={n}", flush=True)

      def duration(call):
          start = time.perf_counter()
          result = call()
          return time.perf_counter() - start, result

      with tempfile.TemporaryDirectory(
          prefix=".compose-bench-", dir=root
      ) as temporary_dir:
          folder = Path(temporary_dir)
          files = [folder / f"file-{i:05d}.dat" for i in range(n)]

          def write_small():
              for path in files:
                  path.write_bytes(payload)

          def read_small():
              return sum(len(path.read_bytes()) for path in files)

          def stat_small():
              return sum(path.stat().st_size for path in files)

          def delete_small():
              for path in files:
                  path.unlink()

          t_write, _ = duration(write_small)
          t_read, bytes_read = duration(read_small)
          t_stat, stat_total = duration(stat_small)
          t_delete, _ = duration(delete_small)

          large_file = folder / "large.dat"
          t_large_write, _ = duration(
              lambda: large_file.write_bytes(large_payload)
          )
          t_large_read, large_read = duration(
              lambda: len(large_file.read_bytes())
          )
          large_file.unlink()

      print(
          f"BENCH_RESULT label={label} "
          f"small_write_s={t_write:.4f} "
          f"small_read_s={t_read:.4f} "
          f"small_stat_s={t_stat:.4f} "
          f"small_delete_s={t_delete:.4f} "
          f"large_write_s={t_large_write:.4f} "
          f"large_read_s={t_large_read:.4f} "
          f"small_bytes_read={bytes_read} "
          f"stat_bytes={stat_total} "
          f"large_bytes_read={large_read}",
          flush=True,
      )

services:
  bench-bind:
    <<: *bench-common
    volumes:
      - type: bind
        source: "${BENCH_SOURCE:?Set an absolute BENCH_SOURCE path}"
        target: /workspace
        bind:
          create_host_path: false

  bench-volume:
    <<: *bench-common
    volumes:
      - type: volume
        source: bench_data
        target: /workspace

  watcher:
    image: node:22-alpine
    working_dir: /workspace
    volumes:
      - type: bind
        source: "${BENCH_SOURCE:?Set an absolute BENCH_SOURCE path}"
        target: /workspace
        bind:
          create_host_path: false
    command:
      - node
      - -e
      - |
        const fs = require("node:fs");
        const watcher = fs.watch("/workspace", (event, filename) => {
          console.log("WATCH_EVENT", event, String(filename || ""));
        });
        watcher.on("error", (error) => {
          console.error("WATCH_ERROR", error.message);
          process.exitCode = 2;
        });
        console.log("WATCH_READY /workspace");
        setTimeout(() => {
          watcher.close();
          console.log("WATCH_END");
        }, 30000);

volumes:
  bench_data:
```

### 8.1. Giải thích từng phần quan trọng

| Thành phần | Tác dụng |
| --- | --- |
| `x-bench-common` và `&bench-common` | YAML anchor giúp hai services dùng **cùng image/command**, tránh hai đoạn benchmark khác nhau |
| `<<: *bench-common` | Dùng lại các trường chung trong mỗi service; YAML merge ở cùng file |
| `BENCH_SOURCE:?` | Chặn lệnh nếu biến path nguồn bind chưa được cấp |
| `create_host_path: false` | Không tự tạo nhầm thư mục nếu source path thiếu |
| `bench-bind` | Chỉ thay bind source giữa WSL Linux và Windows drive |
| `bench-volume` | Chạy cùng script trên Docker-managed named volume |
| `watcher` | Dùng Node `fs.watch` để quan sát sự kiện file trong bind mount tùy chọn |
| `TemporaryDirectory(dir=/workspace)` | Tạo **directory ngẫu nhiên riêng** trong mount, tự xóa khi thành công |
| `BENCH_FILES` từ 1 đến 2000 | Chặn vô tình tạo quá nhiều file trong ví dụ |
| `4096 bytes/file` | Nhấn vào metadata I/O và open/read/write nhỏ |
| `16 MiB large file` | Đối chứng đọc/ghi tuần tự tương đối lớn |
| `time.perf_counter()` | Đo thời gian của **từng nhóm thao tác**, không gộp start container vào các mốc nội bộ |

**Giới hạn phép đo:** Script **không gọi `fsync`**. Kết quả có thể hưởng lợi từ page cache và không phản ánh durability/latency ghi ra vật lý; nó cũng không phải benchmark IOPS tổng quát. `TemporaryDirectory` xóa file sau khi đo các pha; nếu container bị kill giữa chừng, thư mục tạm có thể còn trên bind source hoặc named volume, nên cần kiểm tra chính xác prefix trước khi dọn trong sandbox của mình.

Chỉ chạy trên **thư mục test rỗng**. Benchmark tạo/xóa files dưới thư mục random của chính nó, không cần quyền vào source repository thật. Không mount toàn bộ `C:\`, Windows user profile gốc hoặc thư mục chứa secrets vào container để so tốc độ.

### 8.2. Tại sao anchor không giải quyết mọi thứ?

Anchor giúp tránh drift giữa các service trong cùng file YAML; nó **không** bảo đảm cả hai filesystem có semantics hay quyền giống nhau. Nếu một mount không ghi được hoặc file watcher không hoạt động, nguyên nhân không phải do code benchmark khác nhau.

Đừng giả định anchor ở file Compose này có thể được tham chiếu trực tiếp từ một file override khác: YAML aliases có phạm vi document, còn Compose merge `-f` là cơ chế khác.

### 8.3. Kiểm tra model mà chưa chạy

```bash
cd "$HOME/wsl-bind-io-lab"

BENCH_SOURCE="$LINUX_SOURCE" \
BENCH_LABEL=WSL-LINUX \
docker compose -p wsl-io-lab -f compose.yaml config --quiet

BENCH_SOURCE="$LINUX_SOURCE" \
BENCH_LABEL=WSL-LINUX \
docker compose -p wsl-io-lab -f compose.yaml config
```

Trong model cuối, `services.bench-bind.volumes` phải có `Type=bind`, source là một **Linux path trong distro** và target `/workspace`; `bench-volume` phải có `Type=volume` trỏ tới `bench_data`.

**Lưu ý:** `BENCH_SOURCE` cần được cấp **ngay cả khi chỉ chạy `bench-volume`**, vì Compose thường nội suy và validate toàn bộ file gồm service `bench-bind`. Trong các lệnh bên dưới, ta luôn cấp một source hợp lệ để tránh warning/lỗi không liên quan.

## 9. Lab A — đo bind mount từ filesystem Linux WSL

### 9.1. Xác nhận project thử nghiệm chưa trùng dữ liệu khác

```bash
docker ps -a --filter label=com.docker.compose.project=wsl-io-lab
docker volume ls --filter label=com.docker.compose.project=wsl-io-lab
```

Nếu đã có tài nguyên không rõ chủ sở hữu, **không** chạy và không `down --volumes`. Chọn một project name khác cho tất cả lệnh thực hành.

### 9.2. Chạy ba lượt, giữ nguyên source và image

```bash
for pass in 1 2 3; do
  printf 'WSL Linux run %s\n' "$pass"
  BENCH_SOURCE="$LINUX_SOURCE" \
  BENCH_LABEL=WSL-LINUX \
  docker compose -p wsl-io-lab -f compose.yaml \
    run --rm --no-deps bench-bind
done
```

Output mỗi lượt trông như:

```text
BENCH_START label=WSL-LINUX files=600
BENCH_RESULT label=WSL-LINUX small_write_s=... small_read_s=... small_stat_s=... small_delete_s=... large_write_s=... large_read_s=... small_bytes_read=2457600 stat_bytes=2457600 large_bytes_read=16777216
```

Dấu `...` là chỗ cho số đo **thật trên máy bạn**, không phải kết quả đo được cung cấp sẵn. `small_bytes_read` dự kiến bằng \(600 \times 4096 = 2\,457\,600\) bytes và `large_bytes_read` bằng \(16 \times 1024 \times 1024 = 16\,777\,216\) bytes.

Lệnh `run --rm` tạo một container một lần, chạy benchmark rồi xóa container đó; nó **không** xóa named volume nào hoặc source bind mount. Docker image tải lần đầu có thể khiến **wall-clock cả lệnh** dài hơn, nhưng các mốc `*_s` do script đo **bên trong container** không tính thời gian pull image và create container.

### 9.3. Nếu Linux bind test không tạo file được

Đừng suy ngay rằng “WSL I/O lỗi”. Kiểm tra:

- `BENCH_SOURCE` có được đặt đúng path, thư mục có tồn tại không?
- `docker compose config` resolve path thành gì?
- Docker context/Engine có hỗ trợ chia sẻ path của distro WSL này không?
- Permission/ACL trên directory cho phép tiến trình trong container tạo file không?
- Container có file khác chạy cùng tên hoặc filesystem read-only không?

`create_host_path: false` giúp phát hiện source path thiếu thay vì âm thầm tạo một directory ở vị trí sai.

## 10. Lab B — chỉ đổi bind source sang Windows drive

### 10.1. Kiểm tra source Windows là thư mục test hợp lệ

```bash
test -d "$WINDOWS_SOURCE"
df -T "$WINDOWS_SOURCE"

BENCH_SOURCE="$WINDOWS_SOURCE" \
BENCH_LABEL=WINDOWS-DRIVE \
docker compose -p wsl-io-lab -f compose.yaml config --quiet

BENCH_SOURCE="$WINDOWS_SOURCE" \
BENCH_LABEL=WINDOWS-DRIVE \
docker compose -p wsl-io-lab -f compose.yaml config
```

Đặc biệt so `services.bench-bind.volumes[].source` với lab A. Các trường image, command, target, file count và project name phải **không đổi**.

### 10.2. Chạy cùng phép thử ba lượt

```bash
for pass in 1 2 3; do
  printf 'Windows drive run %s\n' "$pass"
  BENCH_SOURCE="$WINDOWS_SOURCE" \
  BENCH_LABEL=WINDOWS-DRIVE \
  docker compose -p wsl-io-lab -f compose.yaml \
    run --rm --no-deps bench-bind
done
```

Nếu các pha `small_write_s`, `small_stat_s` hoặc `small_delete_s` trên Windows drive cao hơn đáng kể so với WSL Linux, đó là **bằng chứng thực nghiệm về workload metadata-sensitive trong setup của bạn**. Nó **không** chứng minh mọi kiểu đọc/ghi hoặc mọi phiên bản Docker Desktop đều chậm cùng mức.

### 10.3. Khi thấy chênh lệch, phân tích đúng phạm vi

| Pha | Nếu chậm rõ ở Windows source, có thể gợi ý | Không đủ chứng minh |
| --- | --- | --- |
| `small_write_s` | Tạo nhiều file qua boundary, scanning/metadata overhead | Ứng dụng thật sẽ chậm cùng tỷ lệ |
| `small_read_s` | Open/read nhiều file nhỏ chịu latency | Sequential I/O chắc chắn chậm |
| `small_stat_s` | Chi phí metadata/stat/readdir-like workloads | CPU compile là nút thắt |
| `small_delete_s` | Xóa nhiều file, cập nhật metadata/filter drivers | Docker đang mất dữ liệu |
| `large_write_s` | Ghi một file lớn có overhead/throughput khác | Hiệu năng disk vật lý khi đã `fsync` |
| `large_read_s` | Page cache và tốc độ đọc ứng dụng | Cold-cache throughput của toàn hệ thống |

Nếu output bất thường hoặc pha nào đó bằng gần 0 vì cache, chạy lại nhiều lượt và so median; đừng biến kết quả thành benchmark hardware tổng quát.

## 11. Lab C — named volume như đối chứng, không phải nguồn code

### 11.1. Chạy cùng script trên Docker-managed volume

Vì model vẫn có `bench-bind` cần nội suy path, ta truyền `BENCH_SOURCE` hợp lệ nhưng service được chọn là `bench-volume`:

```bash
for pass in 1 2 3; do
  printf 'Named volume run %s\n' "$pass"
  BENCH_SOURCE="$LINUX_SOURCE" \
  BENCH_LABEL=DOCKER-VOLUME \
  docker compose -p wsl-io-lab -f compose.yaml \
    run --rm --no-deps bench-volume
done
```

Named volume `bench_data` được Docker Engine tạo khi cần. Các file benchmark được tạo trong temporary directory và xóa khi script hoàn tất; **named volume vẫn tồn tại** sau khi container `run --rm` được xóa.

### 11.2. Giải thích sự khác biệt về semantics

Một named volume có thể có đường I/O Linux-native gần Docker Engine và thuận tiện cho database/cache state, nhưng:

- Bạn không thể coi nó là một folder source mà IDE Windows tự sửa được qua Git checkout như bind mount.
- Nó có lifecycle/backup/ownership riêng; `docker compose down` thông thường giữ named volume.
- Nó có thể che file image tại target mount hoặc copy-up dữ liệu theo semantics của volume; cần hiểu trước khi dùng cho dependency directories.
- Nếu dùng `volumes: ... name: fixed-global-name` hoặc external volumes, việc đổi `-p` có thể **không** tạo volume riêng.
- Volume được Docker quản lý **không đồng nghĩa backup**, và container rootfs read-only không tự làm volume read-only.

### 11.3. Bảng điền kết quả thực nghiệm

Điền median của ba lượt, cùng đơn vị giây. Không dùng số từ ví dụ khác như kết luận cho máy bạn.

| Nguồn | Small write (s) | Small read (s) | Stat (s) | Delete (s) | Large write/read (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| WSL Linux bind | _Tự đo_ | _Tự đo_ | _Tự đo_ | _Tự đo_ | _Tự đo_ |
| Windows drive bind | _Tự đo_ | _Tự đo_ | _Tự đo_ | _Tự đo_ | _Tự đo_ |
| Docker named volume | _Tự đo_ | _Tự đo_ | _Tự đo_ | _Tự đo_ | _Tự đo_ |

**Cách đọc hợp lý:** Nếu Windows-drive bind chậm hơn ở workload nhiều file nhỏ, cân nhắc chuyển source sang WSL Linux filesystem hoặc điều chỉnh workflow. Nếu named volume nhanh hơn, nó vẫn chỉ thích hợp khi dữ liệu **không cần sửa trực tiếp như code trên host**. Cần thử tác vụ sản phẩm thật trước khi quyết định.

## 12. Đo lại bằng công việc thật: benchmark chỉ là chỉ báo

Sau lab, hãy chọn **một** tác vụ có liên quan tới ứng dụng:

- Với Node/TypeScript: `npm ci` và test/incremental build trên một checkout thử nghiệm.
- Với Python: `pytest` hoặc tạo virtualenv/cache nhiều file, đo cùng dependencies.
- Với frontend: initial watcher scan, hot reload sau một lần sửa file, số sự kiện được nhận.
- Với Go/Rust/Java: incremental compile và file metadata scanning.
- Với PHP/Ruby: cài dependencies, auto-loader scanning và unit tests.

Thiết kế phép đo:

1. Dùng cùng commit, lockfile, image/platform và mức tài nguyên.
2. So cùng workload từ source Linux WSL và Windows drive, không đổi image cùng lúc.
3. Phân biệt **network download** (npm/PyPI/Maven registry) với local filesystem time; nếu cần test install, chuẩn bị cache/đo offline ở phạm vi có thể.
4. Chạy nhiều lượt, tách cold/warm cache nếu có thể.
5. Đo end-to-end và theo dõi CPU/IO để biết thời gian đi đâu.
6. Đánh giá chất lượng workflow: file watcher có hoạt động, IDE có thao tác thuận tiện, permissions/line endings có ổn không?

Khi chuyển source, không vội copy nguyên `node_modules` từ Windows sang WSL hoặc ngược lại: native binaries, symlinks và install paths có thể khác. Thường nên checkout source tại vị trí mới rồi cài dependencies theo lockfile trong đúng môi trường mục tiêu.

## 13. Lab D — file watcher và hot reload trên hai nguồn bind

### 13.1. Vì sao ứng dụng có thể đọc file mới nhưng không nhận sự kiện?

Nhiều công cụ dev dựa vào **file change notification**:

- Node.js `fs.watch`/các thư viện dùng inotify trên Linux.
- Webpack/Vite/Next.js watcher hoặc tooling tương đương.
- Một số Python auto-reloaders, IDE language servers và test runners.
- Các dịch vụ theo dõi thư mục để tái nạp config.

Trong Linux container, những thư viện này thường dựa trên **inotify** hoặc một cơ chế watcher nền tảng. Khi file được chỉnh sửa trực tiếp trên Windows filesystem qua một Windows-native editor, sự kiện thay đổi có thể **không được chuyển tới Linux/inotify giống như một thao tác trên ext4**. Khả năng chuyển sự kiện phụ thuộc đường đi filesystem và phiên bản WSL/Docker Desktop/ứng dụng.

Vì vậy:

- File mới **đọc được** qua bind mount không đồng nghĩa watcher **đã nhận event**.
- `stat`/`ls` nhìn thấy nội dung mới không chứng minh hot reload tự kích hoạt.
- Nếu watcher không báo event, có thể liên quan backend filesystem, cách editor save bằng rename/atomic replace, giới hạn watcher hoặc config exclude patterns.

### 13.2. Chạy watcher trên Linux source

Mở **terminal WSL thứ nhất** trong `~/wsl-bind-io-lab`:

```bash
cd "$HOME/wsl-bind-io-lab"
LINUX_SOURCE="$HOME/wsl-bind-io-lab/linux-data"

BENCH_SOURCE="$LINUX_SOURCE" \
docker compose -p wsl-io-lab -f compose.yaml \
  run --rm --no-deps watcher
```

Chờ dòng:

```text
WATCH_READY /workspace
```

Trong **30 giây** watcher đang chạy, mở **terminal WSL thứ hai** rồi tạo/chỉnh một file thử nghiệm:

```bash
probe="$HOME/wsl-bind-io-lab/linux-data/watch-probe.txt"
if [ -e "$probe" ]; then
  echo "Probe file already exists; choose another test filename" >&2
else
  printf '%s\n' 'changed-from-wsl' > "$probe"
fi
```

Watcher thường sẽ in sự kiện như `WATCH_EVENT rename watch-probe.txt` hoặc `WATCH_EVENT change ...`. **Tên event và số event không được bảo đảm giống nhau**; mục tiêu là thấy có tín hiệu sau thao tác.

Sau khi lấy đủ bằng chứng, chỉ xóa file `watch-probe.txt` **nếu chính bạn đã tạo file test đó**. Không dùng lệnh `rm -rf` trên cả source directory.

### 13.3. Chạy watcher với Windows source

Ở terminal WSL đầu, dùng `WINDOWS_SOURCE` đã thiết lập ở phần 7:

```bash
BENCH_SOURCE="$WINDOWS_SOURCE" \
docker compose -p wsl-io-lab -f compose.yaml \
  run --rm --no-deps watcher
```

Khi thấy `WATCH_READY`, trong **Windows PowerShell** của cùng tài khoản, chỉnh một file thuộc đúng directory test đã tạo:

```powershell
$probe = Join-Path $env:USERPROFILE "wsl-bind-io-lab\data\watch-probe.txt"
if (Test-Path -LiteralPath $probe) {
    Write-Output "Probe exists; choose another test filename"
} else {
    Set-Content -LiteralPath $probe -Value "changed-from-windows"
}
```

Ví dụ này tạo sự kiện **từ tiến trình Windows-native**, giúp phân biệt với thao tác `printf` trực tiếp qua WSL. Nếu Windows user profile được chuyển hướng hoặc bạn đã chọn source khác, dùng đường Windows thật tương ứng với `WINDOWS_SOURCE`.

Theo dõi output cho đến `WATCH_END`. Nếu **không có** `WATCH_EVENT` nhưng bạn vẫn nhìn thấy file mới khi chạy `ls` hoặc `cat` từ container, đó là dữ kiện để nghi vấn cơ chế chuyển sự kiện.

### 13.4. Lập bảng quan sát

| Test | Container đọc file mới? | `fs.watch` báo event? | Ghi chú |
| --- | --- | --- | --- |
| WSL Linux source, sửa từ WSL/editor Remote WSL | _Tự kiểm tra_ | _Tự kiểm tra_ | Ghi event type/latency |
| Windows source, sửa từ Windows PowerShell/editor | _Tự kiểm tra_ | _Tự kiểm tra_ | Ghi event/missing event |

Đọc file bằng container, ví dụ:

```bash
BENCH_SOURCE="$WINDOWS_SOURCE" \
docker compose -p wsl-io-lab -f compose.yaml \
  run --rm --no-deps --entrypoint cat bench-bind \
  /workspace/watch-probe.txt
```

Lệnh này **chỉ đọc file test**, dùng cùng bind mount mà watcher sử dụng.

**Không nên suy:** “Không có WATCH_EVENT nghĩa là Docker không mount file”; nếu `cat` thấy file, mount đọc được, còn vấn đề nằm ở file event delivery, watcher config hoặc thao tác save.

### 13.5. Khi watcher không hoạt động: giải pháp và đánh đổi

Ưu tiên:

1. Đặt source code vào filesystem Linux của WSL và chạy dev tooling từ distro.
2. Mở repository qua editor có tích hợp Remote WSL, thay vì tool Windows đi qua `/mnt/c`.
3. Kiểm tra watchers bị exclude, resource limits, cách editor ghi file (atomic save/rename) và Docker Engine context.
4. Nếu bắt buộc giữ source trên Windows drive, bật **polling** theo đúng framework/library khi được hỗ trợ.

Ví dụ **chỉ cho các công cụ có hỗ trợ những biến này**, không phải thuộc tính chung của Docker:

```yaml
services:
  frontend:
    image: node:22-alpine
    environment:
      CHOKIDAR_USEPOLLING: "true"
      WATCHPACK_POLLING: "true"
```

Biến nào thực sự có tác dụng phụ thuộc **framework, watcher library và phiên bản**: Chokidar, Watchpack hoặc các tool khác có cấu hình riêng. Đừng thêm cả hai và coi đó là “sửa toàn bộ hot reload”.

Polling có thể đọc `stat` định kỳ cho nhiều file, **tăng CPU, I/O và năng lượng**, đặc biệt trên Windows bind mount vốn đã nhạy với metadata operations. Hãy giới hạn watched directories, loại `node_modules`/`.git`/build outputs và đo `docker stats` sau khi bật.

## 14. Workflow khuyến nghị: code nằm gần Linux tooling, editor vẫn thuận tiện

### 14.1. Khi có thể, giữ source trong WSL Linux filesystem

Một workflow thường có hiệu quả cho app phát triển bên trong Linux containers:

```text
Windows desktop
  └── IDE hỗ trợ Remote WSL
          │
          ▼
WSL2 distro (Ubuntu)
  ├── ~/projects/my-app         (Git checkout)
  ├── git / node / python tools (chạy trong Linux)
  └── docker compose CLI        (WSL integration)
          │
          ▼
Docker Engine / Linux containers
  ├── bind ~/projects/my-app -> /app
  ├── named volume -> /app/node_modules (nếu có chủ đích)
  └── named volume -> /var/lib/postgresql/data
```

Điều này tránh để **mỗi lần package manager quét file** phải đi qua Windows drive. Editor vẫn chạy giao diện ở Windows nhưng các server/terminal/extension phù hợp có thể chạy trong WSL, gần filesystem Linux.

**Không bắt buộc mọi dự án theo cách này.** Nếu workflow chủ yếu Windows-native tools cần NTFS và chỉ một ít thao tác container I/O, chi phí đổi workflow có thể lớn hơn lợi ích. Hãy đo tác vụ thật trước.

### 14.2. Repository được checkout ở đâu?

So sánh:

| Thói quen | Trải nghiệm có thể gặp | Khi cân nhắc |
| --- | --- | --- |
| `git clone` vào `C:\Users\...\repo`, WSL truy cập qua `/mnt/c` | Windows-native tools thuận tiện, Linux container I/O nhiều file nhỏ có thể chịu overhead | Dự án cần Windows toolchain |
| `git clone` vào `~/projects/repo` bên trong WSL | Git/package managers/Linux containers có thể truy cập metadata trực tiếp hơn | Dự án phát triển chủ yếu bằng Linux tooling |
| Repo trong WSL nhưng mọi công cụ Windows quét qua `\\wsl$` | Một số thao tác Windows có thể lại đi qua boundary | Dùng editor Remote WSL khi có hỗ trợ |
| Repo đồng bộ qua OneDrive/Dropbox rồi bind | Sync/lock/scan có thể tăng latency hoặc tạo file conflicts | Tránh để build/cache/test outputs nằm trong folder sync nếu không cần |

Đặc biệt, **đừng cùng lúc chỉnh một checkout bằng hai toolchains** có cách quản lý `node_modules`/virtualenv/cache khác nhau nếu chúng can thiệp cùng files. Dùng một toolchain chính và container/WSL commands tương ứng.

### 14.3. Cách mở thư mục Linux từ Windows

Với editor hỗ trợ WSL integration, thường có thể mở dự án Linux trực tiếp từ terminal WSL, ví dụ:

```bash
cd "$HOME/projects/my-app"
code .
```

Lệnh `code .` chỉ hoạt động khi editor/WSL integration đã được cài và có trong PATH. Nếu editor khác, dùng cách mở Remote WSL tương ứng. **Không bắt buộc** copy source sang NTFS chỉ để editor có cửa sổ Windows.

### 14.4. Phân tách source code, dependencies và database

Một cấu trúc minh họa (chưa đủ credentials/healthcheck để chạy production):

```yaml
services:
  frontend:
    build: .
    working_dir: /app
    volumes:
      - type: bind
        source: "${APP_SOURCE_DIR:?Set WSL source path}"
        target: /app
        bind:
          create_host_path: false
      - type: volume
        source: node_deps
        target: /app/node_modules

  db:
    image: postgres:16-alpine
    volumes:
      - type: volume
        source: db_data
        target: /var/lib/postgresql/data

volumes:
  node_deps:
  db_data:
```

Trong đó:

- **Bind source** giúp editor sửa code, container đọc được thay đổi.
- **Named volume `node_deps`** giữ nhiều file dependencies gần Docker Engine, có thể giảm I/O qua Windows/WSL boundary nếu app cần phụ thuộc như vậy.
- **Named volume `db_data`** cung cấp storage bền cho PostgreSQL trong container.

**Cảnh báo về `node_deps`:** Named volume tại `/app/node_modules` **che** directory tương ứng từ bind mount `/app`. Lúc tạo volume rỗng, Docker có quy tắc copy-up tùy nội dung image/target, nhưng khi dependencies thay đổi qua lockfile, volume cũ có thể **không tự nhận dependency mới**. Cần quy trình cài/cập nhật dependencies có kiểm chứng, không dùng `down --volumes` bừa vì lệnh ấy có thể xóa **cả `db_data`**.

Production thường build dependencies vào image và không bind source code; pattern `node_deps` ở đây chủ yếu là workflow dev, cần kiểm thử lại trên từng dự án.

## 15. Database trên WSL: hiệu năng và tính đúng đắn đều quan trọng

### 15.1. Vì sao không mặc định bind PostgreSQL PGDATA sang `/mnt/c`?

PostgreSQL phụ thuộc vào:

- File permissions và ownership đúng user database.
- Filesystem semantics và write-ahead log (WAL), fsync/durability.
- Nhiều file data/index/WAL có kích thước, pattern I/O đa dạng.
- Đồng bộ metadata và khóa file theo cách Linux/DB mong đợi.

Bind PGDATA từ Windows drive qua WSL/Docker Desktop có thể gặp **khác biệt quyền, hiệu năng hoặc hỗ trợ filesystem**, tùy setup và phiên bản. Với development stack chạy trong Linux containers, **named volume thường được ưu tiên** cho database.

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
```

Đây là phần cấu trúc storage, **không phải PostgreSQL service hoàn chỉnh**: image còn cần cấu hình init/credentials/secret và healthcheck tương ứng.

### 15.2. Named volume bền vững nhưng không phải backup

Named volume tồn tại qua recreate/`down` thông thường và gắn với Docker Engine. Nhưng:

- `docker compose down --volumes` có thể xóa volume của project.
- Đổi Docker context/Engine có thể làm bạn nhìn thấy bộ volumes hoàn toàn khác.
- Đổi `-p` thường đổi prefix volume name mặc định; DB mới có thể trống dù DB cũ vẫn còn.
- Volume có thể bị lỗi, bị xóa nhầm hoặc nằm trên cùng host bị hỏng.

Với database thực, cần backup PostgreSQL phù hợp (logical/physical/WAL theo RPO/RTO), off-host copies, restore drill và khả năng phục hồi khi WSL VHDX/host bị mất.

### 15.3. Không “di chuyển” PGDATA bằng thao tác copy thô khi DB đang chạy

Nếu cần chuyển database từ bind mount Windows sang named volume:

1. Xác định project/context/volume hiện tại, image major và database version.
2. Backup dữ liệu bằng công cụ PostgreSQL hỗ trợ, không chỉ copy directory đang chạy.
3. Tạo **volume đích mới** có quyền/ownership phù hợp.
4. Restore vào DB đích, chạy SQL consistency/integration tests.
5. Chỉ cutover khi đã có kế hoạch downtime và rollback.
6. Không xóa source cũ trước khi xác nhận dữ liệu phục hồi đúng và đạt chính sách retention.

Đừng ép `chmod -R 777` lên PGDATA để sửa permission khi mount từ Windows; đó không phải cách bảo đảm dữ liệu và có thể tạo rủi ro.

## 16. Phân biệt lỗi I/O chậm với permission, symlink và case sensitivity

### 16.1. Quyền trên ext4 và Windows drive

Trên filesystem Linux, các bit mode, UID/GID và symlink thường tuân theo Linux semantics. Trên Windows drive được WSL mount, kết quả `ls -l`, `chmod` và `chown` có thể chịu ảnh hưởng của:

- Windows ACL và quyền tài khoản Windows.
- DrvFs metadata/mount options của WSL.
- UID/GID mapping và user của tiến trình container.
- Cơ chế Docker Desktop chia sẻ đường dẫn sang Linux Engine.

Một file không executable trong container có thể gây `Permission denied` dù đọc file vẫn nhanh. Đó là **lỗi quyền**, không phải bằng chứng WSL filesystem quá chậm.

Kiểm tra:

```bash
id
ls -ld "$LINUX_SOURCE" "$WINDOWS_SOURCE"
stat "$LINUX_SOURCE"
stat "$WINDOWS_SOURCE"
```

Trong container có thể kiểm tra `id`, `ls -l` và quyền của bind target. Đừng thay quyền owner/ACL của cả Windows user profile hoặc bật container `privileged` chỉ để một script chạy được.

### 16.2. `chmod +x` và script không chạy

Một shell script trên bind mount từ Windows có thể:

- Chưa có executable bit được mapping như Linux mong đợi.
- Có CRLF khiến shebang bị diễn giải thành `/bin/sh^M`.
- Trỏ tới interpreter không tồn tại trong image.

Để phân loại, kiểm tra `file`, `od`, `head` hoặc Git line endings. Với script cần chạy trong container, dùng LF, shebang đúng và quyền phù hợp. Không áp dụng `chmod -R 777` như mẹo chung.

### 16.3. Case sensitivity

Filesystem Linux thường phân biệt `Config.json` và `config.json`; nhiều thư mục trên Windows/NTFS mặc định không phân biệt chữ hoa/chữ thường, dù Windows có hỗ trợ cấu hình case-sensitive theo directory trong một số tình huống.

Ví dụ:

```python
from pathlib import Path
print(Path("config.json").exists())
```

Nếu repository chỉ chứa `Config.json`, code tìm `config.json` có thể chạy ở một môi trường nhưng thất bại ở môi trường khác. Đây là **lỗi portability/path casing**, không phải vấn đề tốc độ.

Tránh đặt hai file chỉ khác nhau về chữ hoa/chữ thường khi project cần đi qua cả Windows và Linux. Chuẩn hóa tên import/path trong Git và test bằng Linux container sớm.

### 16.4. Symlinks và công cụ quản lý dependencies

`node_modules` hoặc virtualenv có thể chứa symlinks, executable scripts và native modules. Khi copy từ Windows sang WSL hoặc ngược lại:

- Symlink có thể bị chuyển thành file thường, không giữ đúng target hoặc bị hạn chế bởi Windows policy.
- Native binary modules có thể không tương thích OS/architecture.
- File permissions/paths đã cài trong môi trường cũ có thể không còn đúng.

Giải pháp thường là tạo checkout sạch và **cài lại dependencies trong đúng môi trường** thay vì copy dependency tree đang dùng.

### 16.5. CRLF/LF không phải “chỉ là hiệu năng”

Một repository được Windows editor checkout với CRLF có thể làm script trong Linux container lỗi `/bin/sh^M: not found`. Mẫu `.gitattributes` có thể giúp thống nhất:

```gitattributes
* text=auto
*.sh text eol=lf
Dockerfile text eol=lf
*.yml text eol=lf
*.yaml text eol=lf
```

Đây là **mẫu minh họa**; cần review chính sách Git của repository và các file binary trước khi áp dụng. Nó không tự chuyển line endings của files đang dirty theo cách vô hại. Đừng dùng một lệnh thay hàng loạt line endings trong source production chỉ để chữa một script lab.

## 17. Build context, Git và cache: có thể chậm trước khi container chạy

### 17.1. Source nằm trên Windows drive có thể ảnh hưởng bước build

Một lệnh:

```bash
docker compose build frontend
```

không chỉ chạy Dockerfile. Docker/BuildKit phải xử lý **build context**: đọc các file cần đưa vào build và truyền chúng tới builder theo cơ chế phù hợp. Nếu context đặt trên Windows filesystem và chứa hàng chục nghìn file nhỏ, việc quét files, kiểm tra metadata và chuẩn bị context có thể tạo overhead trước khi compiler thực sự chạy.

Do đó:

- Chậm ở bước **“transferring context”** khác với chậm ở `RUN npm ci`/`RUN pip install`.
- Chậm khi **bind mount source vào container chạy** khác với chậm khi **build image từ context**.
- Một build cache tốt có thể ẩn một phần chi phí, nhưng làm rối kết luận nếu so hai lượt cache state khác nhau.

### 17.2. Dùng `.dockerignore` để giảm files không cần chuyển

Một ví dụ:

```dockerignore
.git
node_modules
dist
build
coverage
.pytest_cache
__pycache__
*.log
.env
secrets
```

**Lưu ý:** Đây là mẫu khởi đầu, phải xem file nào Dockerfile cần `COPY`. Một dự án đặc thù có thể cần `dist` hoặc các assets được tạo trước. Không copy `.dockerignore` theo thói quen khiến build mất file cần thiết.

`.dockerignore` có thể giảm context size và các thao tác file, nhưng **không** làm một bind mount runtime từ `/mnt/c` trở thành Linux-native. Hai tối ưu thuộc hai giai đoạn khác nhau.

### 17.3. Phân biệt `COPY` vào image và bind mount runtime

Ví dụ:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
CMD ["npm", "start"]
```

Nếu runtime service **không bind mount `/app`**, quá trình chạy ứng dụng dùng các files đã nằm trong image/container filesystem. Nó có thể tránh overhead của source bind mount, nhưng không hỗ trợ chỉnh code trên host lập tức hiện trong container.

Nếu dev Compose bind `./:/app`, mount sẽ **che** những files của image tại `/app` theo semantics của mount. Cần hiểu vị trí dependencies và dùng volume riêng có chủ đích khi cần, không suy rằng `RUN npm ci` trong Dockerfile chắc chắn làm `node_modules` trong runtime bind mount hiện diện đúng.

### 17.4. Giữ source và build ở filesystem nào?

| Hoạt động | Tối ưu cần xét |
| --- | --- |
| Dev hot reload | Source filesystem Linux WSL, event watcher, bind mount |
| Initial image build | Build context path, `.dockerignore`, cache, registry/network |
| Package install | Số file nhỏ, cache, native binaries, vị trí `node_modules` |
| CI trên Linux runner | Image reproducibility, context artifact, cache, không phụ thuộc Windows drive |
| Production runtime | Immutable image, persistent volumes, không bind source code dev |

Nếu log build chỉ ra network fetch bị chậm, chuyển repo sang ext4 có thể **không giải quyết** phần lớn thời gian. Dùng số đo để chọn nút thắt.

## 18. Khác biệt giữa Windows, WSL2, Linux và macOS cần đọc đúng phạm vi

### 18.1. Ma trận thực hành

| Nền tảng chạy Docker CLI/Engine | Source bind thường gặp | Điều cần kiểm tra |
| --- | --- | --- |
| Native Linux Engine | Linux filesystem (ext4/XFS/btrfs...) | Permission/UID, storage driver, filesystem, mount options |
| Windows + Docker Desktop WSL2 + CLI trong distro | WSL Linux `/home` hoặc Windows `/mnt/c` | WSL integration, cross-filesystem I/O, watcher events |
| Windows PowerShell + Docker Desktop | Windows path `C:\Users\...\repo` | Path conversion/file sharing, Docker Desktop backend |
| Docker CLI trong WSL + remote Linux Engine | `/home` hoặc `/mnt/c` local CLI, Engine ở host khác | Host bind source phải tồn tại **trên remote daemon host** |
| macOS + Docker Desktop | Host filesystem chia sẻ vào Linux VM | File-sharing backend/performance; **không** cùng DrvFs của WSL |
| CI Linux container runner | Checkout/workspace của runner, DinD hoặc remote daemon | Context, mount visibility, ephemeral runner data và quyền |

Không lấy kết quả benchmark `/mnt/c` để gắn nhãn cho **mọi** Docker Desktop trên macOS hoặc mọi bind mount từ native Linux. Cơ chế filesystem sharing khác nhau.

### 18.2. Đường dẫn Windows và đường dẫn Linux không nên trộn trong cùng CLI

Khi Compose chạy từ WSL terminal:

```bash
BENCH_SOURCE="/mnt/c/Users/Alice/wsl-bind-io-lab/data" \
docker compose -p wsl-io-lab -f compose.yaml config
```

Khi Compose chạy từ Windows PowerShell, path thường có dạng:

```powershell
$env:BENCH_SOURCE = "C:\Users\Alice\wsl-bind-io-lab\data"
docker compose -p wsl-io-lab -f compose.yaml config
```

Hai ví dụ **chỉ minh họa cú pháp theo môi trường**, phải thay username/path thật. Docker Desktop có thể xử lý path conversion khác nhau khi CLI chạy trong Windows hay WSL. Đừng đưa một path `C:\...` vào lệnh Bash WSL rồi giả định Compose luôn tự hiểu tương đương `/mnt/c/...`.

### 18.3. Chọn working directory nhất quán

Một nguồn sai khác thường gặp:

```bash
# Chạy từ repo Linux WSL
cd "$HOME/projects/my-app"
docker compose -f compose.yaml config
```

so với một script chạy `docker compose -f /mnt/c/.../compose.yaml` từ working directory khác. Với Compose, path base/project directory, `--env-file` của CLI và thứ tự `-f` đều có thể làm final model khác.

**Preflight bắt buộc:** `docker compose config` đúng file set, project, env, profile, context trước khi đo hoặc chạy app. Một sự thay đổi path tình cờ có thể khiến bạn đang đo **hai thư mục khác nhau**, không phải hai lần cùng workload.

### 18.4. Tránh các “tối ưu hệ thống” thiếu chứng cứ

Không áp dụng hàng loạt:

- Chỉnh `/etc/wsl.conf` hoặc mount metadata/case options trên máy làm việc chung.
- Tắt Windows Defender/antivirus toàn hệ thống.
- `wsl --shutdown` trong khi có processes/containers đang phục vụ công việc.
- Chuyển Docker Desktop backend/context hoặc cài thêm một `dockerd` song song.
- Đặt toàn bộ repository trong Windows system directories và mount privileged.
- Di chuyển Docker Root Dir hoặc VHDX bằng file operations thủ công.

Các thay đổi này có thể ảnh hưởng quyền, bảo mật, dữ liệu và những project khác. Thử thay đổi **có rollback, đo lường và phê duyệt** khi thật sự cần. Ưu tiên di chuyển **một repository thử nghiệm** hoặc đổi cách mở editor trước.

## 19. Giảm độ trễ mà vẫn giữ tính tái tạo của Compose

### 19.1. Phân môi trường rõ ràng

Đặt mục đích môi trường đúng chỗ:

| Môi trường | Khuyến nghị cấu trúc |
| --- | --- |
| Dev WSL2 | Bind source Linux WSL vào container cho hot reload; dependency/cache chọn volume phù hợp |
| Dev Windows-native | Nếu buộc source ở NTFS, đo và cân nhắc watcher polling có giới hạn |
| CI test integration | Build image từ commit cố định, dùng named volumes cho DB test; tránh phụ thuộc path developer |
| Single-host production | Dùng immutable image, named volumes/storage cho dữ liệu, secrets, health, logging |

Một base Compose dùng chung nên tránh hard-code host path chỉ tồn tại trên laptop:

```yaml
services:
  api:
    image: example/api:1.0
    # Base không bind ./src vào /app, không mở cổng dev tùy tiện.
```

Dev overlay có thể thêm bind riêng:

```yaml
services:
  api:
    volumes:
      - type: bind
        source: "${APP_SOURCE_DIR:?APP_SOURCE_DIR is required}"
        target: /app
        bind:
          create_host_path: false
```

Đây là **mẫu cấu hình**, không phải stack production chạy độc lập (image chỉ minh họa). Khai báo path dưới dạng biến làm nguồn dev WSL hoặc Windows rõ ràng, nhưng **không tự giải quyết** tốc độ hay quyền của filesystem nguồn.

### 19.2. Tránh đồng bộ dependency cache bừa bãi

Đừng đưa thư mục `node_modules` vào cả Windows sync client và Linux container rồi kỳ vọng mọi tool dùng chung nhất quán. Với package managers:

- Chọn rõ nơi chạy install (host WSL, container hoặc CI image).
- Chọn rõ nơi dependencies lưu (image layer, named volume, bind mount).
- Tránh hai quá trình cài dependencies vào cùng thư mục từ hai OS/toolchains khác nhau.
- Khi lockfile thay, verify dependencies được cài lại/refresh đúng môi trường.
- Khi cần reset một **dependency-only** volume, xác minh tên volume cụ thể; không dùng `down --volumes` nếu cùng project có database volume cần giữ.

### 19.3. Không dùng hiệu năng để biện minh nới bảo mật

Ví dụ một bind mount Windows path chậm không phải lý do để:

- Mount `C:\` hoặc `/mnt/c` gốc vào container với quyền ghi rộng.
- Cấp `privileged: true`/Docker socket không kiểm soát.
- Chạy service app bằng root để bỏ qua lỗi permission.
- Vô hiệu hóa antivirus/EDR toàn máy không qua quy trình.
- Đưa database password vào `environment`/file Git để tránh file secret mount.

Tối ưu phù hợp là **đúng chỗ đặt dữ liệu và đúng workload**, kết hợp least privilege và kiểm tra runtime.

## 20. Quy trình chẩn đoán khi Compose bind mount “chậm”

### Bước 1. Nhận diện symptom có thể đo

Không dùng câu “Docker chậm” như kết luận. Hãy viết:

```text
Tác vụ: npm ci trong container dev
Repository: Windows NTFS dưới /mnt/c/Users/.../repo
Số file: nhiều package + node_modules
Mẫu chạy: 3 lần, cùng image và lockfile
Hiệu ứng: thời gian lớn chủ yếu ở tạo file nhỏ
So sánh: checkout thử nghiệm ở ~/projects/repo trong WSL2
```

Không ghi số liệu giả. Dùng logs/time của tác vụ thật.

### Bước 2. Ghi topology và context

```bash
docker context show
docker compose version
docker info --format 'os={{.OperatingSystem}} root={{.DockerRootDir}}'
pwd -P
df -T .
```

Nếu Engine đang remote hoặc source nằm trên một mount không phải như dự kiến, sửa bài toán đo trước khi tối ưu.

### Bước 3. Kiểm tra model Compose cuối

```bash
BENCH_SOURCE="$LINUX_SOURCE" \
docker compose -p wsl-io-lab -f compose.yaml config --quiet

BENCH_SOURCE="$LINUX_SOURCE" \
docker compose -p wsl-io-lab -f compose.yaml config
```

Trong app thật, kiểm tra `services.*.volumes`, `build.context`, `env_file`, `ports` và các file override. Không lấy `compose.yaml` đơn lẻ thay cho model base+dev nếu lệnh thực dùng nhiều `-f`.

### Bước 4. Xác minh filesystem và benchmark

```bash
df -T "$LINUX_SOURCE" "$WINDOWS_SOURCE"
findmnt -T "$LINUX_SOURCE"
findmnt -T "$WINDOWS_SOURCE"
```

Chạy ba bộ test cùng script và ghi số đo trung vị. Nếu khác biệt chỉ ở `small_stat_s`/`small_write_s`, tập trung metadata-heavy workloads. Nếu cả large writes chậm, xem thêm disk, filter drivers, caching, VM resources và concurrent workloads.

### Bước 5. Tách watcher, quyền và line endings khỏi throughput

- File mới `cat` đọc được nhưng hot reload không chạy → thử `fs.watch`.
- `Permission denied` → kiểm tra UID/GID/ACL/mount type.
- `/bin/sh^M` → kiểm tra CRLF/LF.
- Import file sai chữ hoa → kiểm tra case sensitivity.
- Code không đổi dù `docker compose config` đúng → container có thể chưa recreate, mount khác hoặc dùng image code thay vì bind.

### Bước 6. Chỉ thử một thay đổi

Ví dụ chuyển **bản checkout thử nghiệm** từ `/mnt/c` sang WSL home, giữ image/CLI/context/command. Chạy lại benchmark và tác vụ thực. Nếu nhanh hơn nhưng Windows editor không phù hợp, thử Remote WSL thay vì quay lại NTFS ngay.

### Bước 7. Đối chiếu hậu quả và giữ an toàn dữ liệu

Không đổi source của DB volume hoặc xóa cache/containers thật chỉ để làm điểm benchmark đẹp hơn. Khi chuyển source dev, kiểm tra Git status, symlinks, scripts, migrations, file watcher và integration tests. Ghi nhận kết quả để nhóm có thể tái tạo.

## 21. Bảng troubleshooting theo lỗi và triệu chứng

| Triệu chứng | Nghi ngờ ưu tiên | Bằng chứng/giải pháp |
| --- | --- | --- |
| `npm ci` rất chậm trên `/mnt/c` | Nhiều file nhỏ và metadata overhead | So cùng lockfile trên WSL Linux source, xem install phases |
| `docker compose build` chậm ở context | Quá nhiều files trong build context | `.dockerignore`, context path, cache state |
| Một file lớn đọc nhanh, nhiều file nhỏ chậm | Metadata/open/stat overhead | So các mốc `small_*` và `large_*` trong lab |
| Hot reload không phản ứng khi editor Windows save | File events không đến Linux watcher, atomic rename | Thử `fs.watch`, kiểm tra đọc file và Remote WSL |
| Polling làm CPU tăng | Watcher liên tục stat nhiều files | Giới hạn watch dirs/excludes, đo `docker stats` |
| Linux source cũng chậm | Bottleneck không chỉ NTFS | CPU, disk, VM memory, image, network, antivirus, tools |
| Benchmark báo source path missing | Biến `BENCH_SOURCE` thiếu hoặc source không tồn tại | `config`, `test -d`, `create_host_path:false` |
| Container nhìn thấy thư mục khác | Sai working dir, context, file override | `config` effective model, inspect mount source |
| Docker CLI trong WSL thấy Engine khác Windows | Docker context/Engine riêng | `docker context show`, `docker info`, chọn một Engine nhất quán |
| Source trên WSL, daemon remote không mount được | File không tồn tại trên remote host | Provision artifact hoặc dùng remote storage đúng thiết kế |
| `chmod +x` không có tác dụng như mong đợi | DrvFs/Windows ACL, mount metadata | Kiểm tra filesystem, ACL, UID, không nới quyền bừa |
| Script báo `/bin/sh^M` | CRLF line endings | `.gitattributes` LF, chỉnh file đúng công cụ |
| Linux import không thấy `config.json` | File thực tên `Config.json` | Sửa casing, test trên Linux |
| Symlink không còn đúng | Copy từ Windows hoặc toolchain khác | Clone/install dependencies trong WSL target |
| `node_modules` biến mất sau bind mount | Bind mount `/app` che image content | Volume riêng/installation lifecycle được kiểm soát |
| `node_modules` volume có code cũ | Lockfile đổi, volume không refresh | Reinstall đúng môi trường; không xóa DB volume cùng project |
| PostgreSQL permission lỗi khi bind NTFS | PGDATA và filesystem semantics | Dùng named volume + backup/restore, không chown toàn host |
| Database “trống” sau đổi `-p` | Named volume project prefix khác | Inspect volumes/labels; không kết luận source cũ đã mất |
| NTFS source chịu antivirus/OneDrive scan | Filter drivers/sync cạnh tranh I/O | Đo workload tại folder không sync, theo chính sách IT |
| Disk full sau nhiều benchmark attempts | Image/volume/test temp còn lại | `docker system df`, kiểm kê resource lab; không prune toàn Engine |
| Watcher test không báo event nhưng `cat` đọc file | Event delivery khác file visibility | Phân loại watcher riêng; không thay source path ngẫu nhiên |
| Cùng source nhưng benchmark run đầu chậm | Pull image/cold cache/background tasks | Đọc nội bộ `*_s`, chạy lặp, xem warm/cold |

**Cách dùng bảng:** bắt đầu từ triệu chứng, thu một phép kiểm chứng. Đừng dùng thay đổi bảo mật/hệ thống diện rộng để “thử cho nhanh” khi vẫn chưa biết filesystem nào đang được mount.

## 22. Câu hỏi tự đánh giá và bài tập vận dụng

### Câu 1. Vì sao `/home` và `/mnt/c` trong cùng terminal Ubuntu có thể cho tốc độ khác?

Một developer nghĩ rằng vì cả hai path đều xuất hiện trong WSL Bash nên chúng phải có cùng đặc tính filesystem. Nhận định này có đúng không?

**Đáp án:** Không. WSL2 Linux home thường nằm trên filesystem Linux của distro, trong khi `/mnt/c` truy cập ổ Windows qua cơ chế interoperability. Đường đi I/O, metadata operations, quyền và file events khác nhau. Cần xác minh filesystem và đo cùng workload.

### Câu 2. Source code đặt trên `C:\` nhưng Docker daemon nằm ở đâu?

`docker context show` cho biết đang gọi Docker Desktop Engine. Có thể kết luận các thao tác bind mount từ WSL trực tiếp đọc ext4 không?

**Đáp án:** Không. Docker context xác định Engine, không biến Windows NTFS source thành ext4. Cần đọc source path thực, backend share và kiểm tra bằng benchmark/inspect.

### Câu 3. Cùng benchmark, chỉ thay `BENCH_SOURCE` có ích gì?

**Đáp án:** Nó cố gắng cố định image, script, số file, lệnh và Docker Engine, để khác biệt dễ quy về source filesystem/path. Tuy nhiên cache, antivirus, background load và máy vẫn là những biến nhiễu; cần lặp và báo cáo điều kiện đo.

### Câu 4. Chậm `stat` nhưng không chậm đọc file lớn

Windows bind source chậm hơn rõ rệt khi tạo/`stat` 600 file nhỏ, còn đọc file 16 MiB có số đo gần nhau. Nên kết luận gì?

**Đáp án:** Đặc tính workload metadata-heavy có thể đang chịu overhead trên Windows path; không đủ chứng minh sequential throughput hay mọi ứng dụng đều chậm. Hãy kiểm tra tác vụ thật như dependency install/hot reload.

### Câu 5. Named volume nhanh thì có nên lưu source code vào đó?

**Đáp án:** Không nhất thiết. Named volume phù hợp data/cache do Docker quản lý, nhưng không có semantics live-edit source Git/IDE tiện như bind mount. Chọn storage theo mục đích, không chỉ theo một điểm benchmark.

### Câu 6. File mới đọc được nhưng hot reload không chạy

`cat /workspace/watch-probe.txt` cho thấy nội dung mới, nhưng Node `fs.watch` không báo event. Bạn có thể khẳng định bind mount lỗi không?

**Đáp án:** Không. File visibility và file event propagation là hai cơ chế khác nhau. Kiểm tra watcher, nơi xuất phát thao tác save và thử source Linux WSL hoặc polling phù hợp.

### Câu 7. Vì sao không bật polling cho mọi thư mục?

**Đáp án:** Polling có thể liên tục kiểm tra metadata của rất nhiều file, tăng CPU/I/O, đặc biệt trên Windows bind mount. Chỉ dùng khi thư viện/framework hỗ trợ, giới hạn phạm vi watch và đo tác động.

### Câu 8. Tại sao `--env-file` hoặc path source có thể khác khi gọi từ PowerShell?

**Đáp án:** Windows PowerShell và WSL Bash dùng cú pháp đường dẫn/working directory khác; Compose CLI chạy trong ngữ cảnh nào sẽ giải quyết input theo ngữ cảnh đó. Không tự coi `C:\Users\...` và `/mnt/c/Users/...` là biểu thức có thể thay trực tiếp trong mọi lệnh.

### Câu 9. Vì sao không mặc định bind PostgreSQL data sang `/mnt/c`?

**Đáp án:** PostgreSQL cần permissions, durability/fsync, WAL và filesystem semantics phù hợp; Windows drive qua WSL/Docker có thể gây khác biệt hiệu năng/quyền và compatibility. Named volume do Engine quản lý thường phù hợp hơn cho DB container, nhưng vẫn cần backup và restore.

### Câu 10. Chuyển từ bind `./data` sang named volume làm database trống

Người dùng nghĩ Docker xóa dữ liệu cũ. Cần làm gì?

**Đáp án:** Kiểm tra `docker compose config` và `docker inspect .Mounts`. Có thể app đang dùng **storage khác**, dữ liệu cũ vẫn ở host directory. Không xóa volume/thư mục hoặc copy PGDATA sống.

### Câu 11. `chmod +x` không sửa được script

Một script bind từ NTFS báo `/bin/sh^M`. Nguyên nhân có thể là gì?

**Đáp án:** CRLF trong shebang làm Linux tìm interpreter sai; đó không phải lỗi tốc độ và không chỉ do executable bit. Kiểm tra line endings, sửa về LF theo Git policy.

### Câu 12. `Config.json` và `config.json` khác nhau ở đâu?

**Đáp án:** Linux filesystem thường phân biệt hai tên, Windows directories nhiều khi không phân biệt mặc định. Việc chuyển project qua các filesystem có thể làm bug import/path lộ ra; dùng tên nhất quán và test trong Linux.

### Câu 13. Nên mở source WSL bằng cách nào từ Windows?

**Đáp án:** Có thể dùng editor hỗ trợ Remote WSL (ví dụ mở từ terminal WSL), để Git, package manager, language server và Docker CLI cần I/O nặng chạy gần filesystem Linux. Không buộc phải copy repo về NTFS chỉ vì editor có UI Windows.

### Câu 14. Vì sao `.dockerignore` không sửa toàn bộ bind mount chậm?

**Đáp án:** `.dockerignore` ảnh hưởng build context khi build image. Bind mount runtime được dùng sau khi container chạy có đường I/O riêng. Hai nút thắt cần chẩn đoán và đo riêng.

### Câu 15. Chạy `npm ci` từ hai môi trường cùng một `node_modules` có thể gây gì?

**Đáp án:** Native binary/symlink/permission/cache có thể không tương thích hoặc xung đột giữa Windows và Linux. Cần chọn một toolchain chính, cài dependencies theo lockfile trong môi trường mục tiêu và kiểm soát volume lifecycle.

### Câu 16. Có thể chạy `wsl --shutdown` để tối ưu mặc định không?

**Đáp án:** Không. Nó dừng môi trường WSL đang chạy, có thể ảnh hưởng IDE, shell, processes và Docker workload. Chỉ thực hiện khi có nhu cầu chẩn đoán cụ thể, đã thông báo/kiểm soát tác động và có kế hoạch khởi động lại.

### Câu 17. Benchmark volume nhanh nhưng source Windows chậm: đổi Docker Root Dir được không?

**Đáp án:** Không nên suy ra đó là giải pháp đầu tiên. Đổi Docker Root Dir/VHDX là thay đổi hạ tầng có rủi ro dữ liệu. Trước hết thử chuyển **source checkout thử nghiệm** sang WSL filesystem, loại build outputs không cần, hoặc tối ưu workflow.

### Câu 18. Hai môi trường có số đo khác nhau nhưng nguồn từ cùng commit

Vì sao không thể so thời gian nếu một bên vừa pull image, một bên đã có cache, một bên chạy Windows Defender scan?

**Đáp án:** Những biến ngoài filesystem khác nhau có thể chi phối end-to-end time. Cần đo các pha nội bộ và ghi điều kiện, cố định image/context, lặp nhiều lần và phân biệt cold/warm cache.

### Câu 19. Container nhận một path không tồn tại

Compose short syntax tự tạo source thành thư mục, rồi ứng dụng báo lỗi file. Cần sửa như thế nào?

**Đáp án:** Dùng long syntax `type: bind` và `create_host_path: false` khi source bắt buộc tồn tại; kiểm tra file/directory đúng kiểu, không tạo file rỗng giả để che sai path.

### Câu 20. Dùng một command chạy nhanh để kết luận production cũng nhanh?

**Đáp án:** Không. Development hot reload trên bind source, CI image build và production runtime từ image có những I/O path khác nhau. Chọn phép đo phù hợp với workload cần tối ưu.

## 23. Checklist trước khi chọn vị trí bind mount trên Windows + WSL2

### 23.1. Nhận diện môi trường

- [ ] Tôi biết distro đang dùng WSL1 hay WSL2 và Docker Engine thuộc Docker Desktop, distro hay remote host.
- [ ] Tôi đã kiểm tra `docker context show`, Compose CLI version và Docker host thực tế.
- [ ] Tôi biết repo nằm trên Windows NTFS `/mnt/c` hay filesystem Linux WSL `/home`.
- [ ] Tôi đã dùng `df -T`/`findmnt` để nhận diện loại mount thực tế thay vì chỉ nhìn đường dẫn.
- [ ] Tôi phân biệt source host, container target và named volume trong `docker compose config`.
- [ ] Tôi không thay Docker context/daemon/WSL global settings không có chủ đích.

### 23.2. Benchmark và quy tắc so sánh

- [ ] Tôi chạy cùng image, Compose service command và số file cho từng source.
- [ ] Tôi dùng thư mục test rỗng, không mount source nhạy cảm hoặc cả Windows user profile.
- [ ] Tôi dùng `create_host_path: false` để chặn tạo nhầm host directory.
- [ ] Tôi thử cả file nhỏ/metadata operations và đọc/ghi file lớn.
- [ ] Tôi hiểu số đo không có `fsync` là app-level timing, không phải durability benchmark.
- [ ] Tôi lặp ít nhất vài lượt, ghi median và phân biệt warm/cold cache.
- [ ] Tôi đo thêm tác vụ thật như package install, Git scan, tests hoặc hot reload.
- [ ] Tôi không tự gán một hệ số “nhanh/chậm” chung cho mọi máy Windows/WSL.
- [ ] Tôi kiểm tra antivirus/sync/background scans nếu kết quả dao động.

### 23.3. Watcher, permissions và portability

- [ ] Tôi đã phân biệt “đọc file mới được” với “watcher nhận sự kiện”.
- [ ] Tôi thử chỉnh file từ **Windows process** và từ **WSL Linux process** khi cần.
- [ ] Tôi biết polling có chi phí CPU/I/O và chỉ dùng với framework thực sự hỗ trợ.
- [ ] Tôi loại `node_modules`, `.git`, build outputs khỏi phạm vi watcher khi phù hợp.
- [ ] Tôi kiểm tra quyền UID/GID, executable bit và Windows ACL/DrvFs trước khi sửa permission.
- [ ] Tôi kiểm tra CRLF/LF, shebang, case sensitivity và symlink behavior.
- [ ] Tôi không áp `chmod -R 777` hoặc tắt antivirus toàn máy để “sửa tốc độ”.
- [ ] Tôi chọn cách editor mở repository phù hợp, ưu tiên Remote WSL nếu dùng Linux toolchain.

### 23.4. Docker Compose, database và CI

- [ ] Tôi kiểm tra final model từ đúng `-f`, `-p`, `--env-file` và working directory.
- [ ] Tôi không nhầm `./data` bind mount với `data` named volume.
- [ ] Tôi không dùng source bind Windows drive cho PostgreSQL data chỉ vì dễ mở bằng Explorer.
- [ ] Named volume DB có backup/restore và lifecycle độc lập; không coi volume là backup.
- [ ] Nếu dùng volume `node_modules`, tôi có cách cập nhật dependencies khi lockfile đổi.
- [ ] Dev bind mounts không lọt vào CI/production overlay ngoài ý muốn.
- [ ] Production image không phụ thuộc một checkout trong laptop Windows.
- [ ] Tôi tránh mount Docker socket/host paths nhạy cảm hoặc chạy privileged để tăng tốc.
- [ ] Tôi không chạy `down --volumes`/`volume prune` để reset benchmark khi không rõ dữ liệu.

## 24. Dọn lab có kiểm soát và bảo toàn dữ liệu khác

### 24.1. Kiểm tra đúng project trước khi dọn

Trong terminal WSL, từ thư mục lab:

```bash
cd "$HOME/wsl-bind-io-lab"
LINUX_SOURCE="$HOME/wsl-bind-io-lab/linux-data"

docker ps -a --filter label=com.docker.compose.project=wsl-io-lab
docker volume ls --filter label=com.docker.compose.project=wsl-io-lab

BENCH_SOURCE="$LINUX_SOURCE" \
docker compose -p wsl-io-lab -f compose.yaml config --quiet
```

Nếu project `wsl-io-lab` không còn thuộc đúng lab của bạn, **không dọn bằng tên đó**. Chỉ thao tác trên tài nguyên do chính bài tập tạo và đã kiểm tra ownership.

### 24.2. Dừng/xóa containers và network của riêng lab

Các `run --rm` thường đã xóa one-off containers. Nếu vẫn còn containers/network của project thử nghiệm và đã xác minh:

```bash
BENCH_SOURCE="$LINUX_SOURCE" \
docker compose -p wsl-io-lab -f compose.yaml down
```

`down` thông thường không xóa named volume `bench_data`; không thêm `--volumes` một cách vô thức. Nếu muốn xóa volume thử nghiệm, xác minh **đúng tên và project label** rồi dùng quy trình xóa scoped volume được phép. Không bao giờ dùng `docker volume prune` trên Docker Engine có data không rõ chủ sở hữu chỉ để dọn một bài lab.

### 24.3. Kiểm tra files do lab tạo

Benchmark dùng `TemporaryDirectory` để tự xóa files trong các thư mục nguồn. Tuy nhiên nếu container bị kill giữa chừng, có thể còn directory tên bắt đầu `.compose-bench-`. Kiểm tra **chính xác thư mục test**:

```bash
ls -la "$HOME/wsl-bind-io-lab/linux-data"

# Thư mục Windows chỉ kiểm tra sau khi xác định WINDOWS_SOURCE đúng.
printf 'Windows source: %s\n' "$WINDOWS_SOURCE"
ls -la "$WINDOWS_SOURCE"
```

Bạn có thể xóa **file `watch-probe.txt` hoặc directory test `.compose-bench-*` do chính lab tạo**, nhưng phải kiểm tra path/owner trước khi xóa. **Không** dùng wildcard recursive delete trên một source có thể đã trỏ sang repository hoặc dữ liệu khác.

Hai thư mục `linux-data` và `data` trong Windows user profile vẫn có thể để lại để so sánh sau; không có yêu cầu xóa. File `compose.yaml` nằm trong WSL home, không bị `docker compose down` xóa.

### 24.4. Những gì bài lab đã và chưa chứng minh

| Bằng chứng | Kết luận hợp lệ |
| --- | --- |
| `df -T`/`findmnt` khác nhau cho hai nguồn | Hai source có filesystem/mount topology khác |
| `config` source bind thay đổi đúng | Compose đã nội suy đúng đường dẫn host mong đợi |
| Chạy cùng Python script với cùng số file | Có cơ sở so sánh application-level file I/O |
| Các pha small-file cao hơn ở một nguồn | Có khác biệt cho workload file nhỏ trong setup được đo |
| `fs.watch` nhận/không nhận event | Có bằng chứng về file event delivery của phương pháp sửa đang dùng |
| Named volume có thời gian khác bind | Docker-managed volume có đường storage/semantics khác |
| `cat` đọc file mới nhưng watcher không báo | File visibility không tương đương file change notification |
| `down` giữ named volume | Cleanup container/network không tự xóa Docker persistent volume |

Lab **chưa** chứng minh mọi trường hợp Docker Desktop/WSL đều có cùng tỷ lệ hiệu năng, không đo I/O bền vững có `fsync`, không thay benchmark DB transaction và không chứng minh một remote production host có cùng filesystem path.

## 25. Kết luận: tìm đúng đường đi I/O trước khi tối ưu

Với ứng dụng Compose có nhiều file nhỏ hoặc hot reload trên Windows/WSL2, **source filesystem là một phần của cấu hình thực tế**:

- Repository ở `~/projects` của WSL2 thường có đường I/O Linux-native hơn cho Git, package manager, Linux containers và watchers.
- Repository ở Windows drive qua `/mnt/c` có thể chịu chi phí metadata/file sharing và hành vi watcher khác, đặc biệt khi công cụ Windows và Linux cùng tác động vào nhiều files.
- Named volume thường là lựa chọn phù hợp cho database hoặc persistent runtime data do Docker quản lý; **không** thay trực tiếp một bind mount source dùng để live edit.
- Image build/CI/production không có cùng đường I/O với dev bind mount; phải đo đúng giai đoạn.
- Permission, CRLF/LF, case sensitivity, symlinks, antivirus và Docker context có thể tạo triệu chứng giống “filesystem chậm” nhưng cần sửa bằng giải pháp khác.

**Ghi nhớ:** Đừng kết luận “WSL chậm” chỉ từ một lần `docker compose up`. Hãy kiểm tra **Windows vs WSL Linux filesystem**, Docker context, `docker compose config` và runtime mount; chạy **cùng workload** trên hai bind sources, đo thao tác file nhỏ/metadata, file lớn và khả năng nhận sự kiện thay đổi. Sau đó ưu tiên một workflow giữ source gần Linux tooling, dùng named volume đúng mục đích cho dữ liệu như database, và xác minh thực tế bằng build/tests/hot reload. **Không thay quyền, xóa volume, đổi daemon hay tắt bảo vệ hệ thống để tăng tốc khi chưa có bằng chứng.**
