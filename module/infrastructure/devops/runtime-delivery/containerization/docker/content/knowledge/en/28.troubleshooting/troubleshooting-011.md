# Máy chủ hết đĩa và cách xác định đối tượng chiếm dung lượng

## 1. Khi Docker host báo đầy đĩa: đừng xóa trước khi biết dữ liệu thuộc về ai

Một máy chủ Docker đang chạy API, database và các build jobs bỗng xuất hiện lỗi `no space left on device`. Deploy mới thất bại, PostgreSQL không thể ghi WAL, ứng dụng không tạo được file tạm, BuildKit không xuất được image layer, còn hệ thống logging liên tục báo lỗi. Người vận hành xem `docker images` và nhận thấy nhiều image cũ, nên định chạy:

```bash
# KHÔNG chạy như phản xạ khi chưa xác minh phạm vi và dữ liệu.
docker system prune -a --volumes
```

Đây là một lựa chọn **nguy hiểm**: lệnh có thể dọn containers, images, caches, networks và volumes theo điều kiện của Docker Engine. Một volume đang không được container tham chiếu vẫn có thể chứa **database backup, dữ liệu dịch vụ đã tạm dừng hoặc dữ liệu cần phục hồi**. Dọn nhầm có thể biến một sự cố thiếu dung lượng thành một sự cố mất dữ liệu.

Muốn xử lý đúng, phải trả lời được ba câu hỏi:

1. **Filesystem nào thực sự hết dung lượng?** Root filesystem, phân vùng chứa Docker data-root, bind mount, filesystem chứa logs, thư mục tạm hay một ổ đĩa của Docker Desktop VM?
2. **Đối tượng nào chiếm chỗ?** Image layers, writable layers, named volumes, application data, container logs, BuildKit cache, OS journals, file đã bị xóa nhưng process còn mở hoặc một nguồn khác?
3. **Giải phóng cái gì mà không làm mất state quan trọng?** Build cache không còn cần, artifact có thể tái dựng, logs hết hạn, container đã dừng được xác minh hay dữ liệu có chủ sở hữu cần retention/backup?

Bài thuộc chương **Sự cố và chẩn đoán** của module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**, với phạm vi Docker Engine, image/container, network, volume, Dockerfile, BuildKit, Compose, tài nguyên, bảo mật chuỗi cung ứng và vận hành an toàn.

Sau bài học, bạn có thể:

- Phân biệt **đầy dung lượng khối**, **hết inode**, **vượt quota** và **lỗi lưu trữ** có triệu chứng tương tự.
- Dùng `df`, `du`, `docker info`, `docker system df -v`, `docker ps --size`, `docker volume inspect` và `docker inspect` đúng mục đích.
- Đọc số liệu **shared layers / unique layers / reclaimable** mà không cộng trùng hoặc hiểu nhầm về khả năng thu hồi.
- Điều tra Docker container logs, BuildKit cache, named volumes, bind mounts, container writable layer và log của host.
- Hiểu vì sao `du` có thể thấp hơn `df` do file đã unlink nhưng process vẫn giữ file descriptor.
- Đưa ra phương án giải phóng dung lượng **ít rủi ro nhất**, có backup, owner và rollback.
- Thực hành tạo dữ liệu và logs nhỏ có kiểm soát, so sánh các công cụ quan sát mà **không cố làm đầy ổ đĩa**.
- Thiết lập logging rotation, image/cache retention, disk monitoring, alerts và runbook cho môi trường Docker thực tế.

## 2. Chẩn đoán chính xác “hết đĩa”: bytes, inodes, quota hay I/O?

### 2.1 Thông báo `No space left on device` chưa đủ định vị

Lỗi `ENOSPC` thường gắn với thiếu không gian lưu trữ, nhưng cần kiểm tra **nơi và loại tài nguyên**. Một filesystem có thể còn hàng chục GB nhưng không tạo được file mới vì hết inodes. Một container có thể gặp hạn mức lưu trữ riêng dù host tổng thể còn trống. Một hệ thống lưu trữ từ xa có thể lỗi vì quota/backend, trong khi `df` tại một mount không phản ánh mọi giới hạn.

| Tình huống | Tín hiệu thường thấy | Kiểm tra ban đầu |
| --- | --- | --- |
| Filesystem hết blocks | `df -h` báo gần 100% use | `df -hP`, mountpoint của path lỗi |
| Filesystem hết inodes | Tạo file mới lỗi dù còn GB | `df -iP`, thư mục có rất nhiều files nhỏ |
| Storage quota bị chạm | Chỉ user/container/path bị từ chối ghi | Quota của filesystem/storage driver/provider |
| Docker Desktop VM đầy | Docker báo hết đĩa dù host còn dung lượng | Docker Desktop disk image usage/limits theo phiên bản |
| Filesystem chuyển sang read-only | Ghi báo `Read-only file system` | Kernel/filesystem logs, mount options, tình trạng disk |
| Disk I/O hoặc backend lỗi | `I/O error`, timeout | OS/storage health, dmesg, provider monitoring |
| Ổ chứa bind mount đầy | Một service không ghi được vào mount riêng | `df` trên **host path thực** |
| Process giữ file đã xóa | `du` giảm nhưng `df` vẫn đầy | `lsof +L1` hoặc công cụ tương đương trên host |

**Không tự kết luận tất cả lỗi ghi trong container đều là vấn đề Docker image layers.** Phải gắn lỗi với đường dẫn, mount và filesystem cụ thể.

### 2.2 Ba con số không giống nhau

```text
Filesystem capacity: kích thước filesystem hoặc quota được cấp
Used bytes: số blocks filesystem đã được tính là sử dụng
Available bytes: số blocks mà chủ thể có quyền có thể sử dụng
```

Trên một số filesystem, phần reserved blocks, snapshots, quota, compression, CoW và cách tính metadata có thể làm `Used + Available` không đơn giản bằng kích thước tổng. `df` và `du` đo **những thứ khác nhau**: `df` dựa vào thống kê filesystem, còn `du` đi qua các filesystem entries có thể truy cập và cộng blocks mà các file sử dụng.

### 2.3 Đầy inode do hàng triệu file nhỏ

Một thư mục cache có thể chứa hàng triệu file vài byte; `du` nhìn không quá lớn, nhưng `df -i` gần 100%. Docker layer extraction và package manager đều cần tạo inode mới.

Ví dụ lệnh Linux:

```bash
df -hP
df -iP
```

**Đừng giải quyết bằng cách xóa ngẫu nhiên các file trong `overlay2` hoặc `containerd`.** Phải xác định thư mục và ứng dụng tạo nhiều files, sau đó dọn qua cơ chế quản trị tương ứng hoặc retention policy.

## 3. Đầu tiên phải xác minh đúng Engine, host và phân vùng

### 3.1 Docker CLI có thể đang thao tác trên daemon từ xa

```bash
docker context show
docker version
docker info --format '{{.Name}} | {{.DockerRootDir}} | {{.Driver}}'
```

- `docker context show` cho biết context được chọn; cũng kiểm tra các biến môi trường CLI liên quan như `DOCKER_HOST` hoặc `DOCKER_CONTEXT` theo tình huống.
- `docker version` giúp thấy kết nối CLI/Server đang hoạt động.
- `docker info --format` ghi lại daemon name, Docker data-root và storage driver theo phiên bản Engine.
- **Docker data-root là đường dẫn ở phía Docker daemon**, không chắc thuộc filesystem laptop đang chạy CLI.
- Nếu là Docker Desktop, Docker Engine thường chạy trong VM; data-root được báo trong VM, còn disk image được quản lý theo cơ chế Desktop.

Nếu bối cảnh là production, cần ghi **host ID, environment, Docker context, incident time và người chịu trách nhiệm** trước khi thao tác.

### 3.2 Xác định filesystem chứa path lỗi

Trên **Linux host chứa Docker daemon** (không phải máy khác đang dùng remote CLI):

```bash
df -hP /
df -iP /
```

Nếu Engine là rootful với data-root mặc định và path thực tồn tại, có thể kiểm tra:

```bash
df -hP /var/lib/docker
df -iP /var/lib/docker
```

**Nhưng không mặc định Docker luôn dùng `/var/lib/docker`.** Docker Engine có thể đặt `data-root` khác, rootless mode có đường dẫn theo user, hoặc Docker Desktop lưu trong VM. Hãy lấy giá trị thực từ `docker info` và kiểm tra **trên đúng daemon host**.

### 3.3 Không quên những mount khác

Ứng dụng có thể ghi vào:

- `/var/log` trên phân vùng riêng;
- `/data/postgres` là bind mount tới disk khác;
- `/mnt/uploads` trên NFS/cloud volume;
- `/tmp` hoặc build workspace trên root filesystem;
- Docker data-root và containerd storage trên những paths khác nhau tùy Engine/version.

Cần chạy `df` **trên path thật mà ứng dụng ghi**, chứ không chỉ `df /`. Một container có thể báo hết đĩa do bind mount đầy ngay khi Docker data-root còn nhiều chỗ.

### 3.4 Những lệnh an toàn trong giai đoạn đầu

```bash
# Chỉ đọc thông tin, chưa dọn đối tượng nào.
docker system df -v
docker ps -a --size
docker volume ls
docker compose ls
```

Các lệnh này tạo bức tranh Docker-level, nhưng **không thay thế `df`/`du` ở host**. Quyền xem Docker Engine có tính nhạy cảm; không cung cấp Docker socket cho job PR chưa được tin cậy chỉ để chạy các lệnh này.

## 4. Bản đồ nguồn chiếm dung lượng trong và ngoài Docker

### 4.1 Sơ đồ điều tra

```mermaid
flowchart TD
    INCIDENT["ENOSPC / disk alert"] --> FS{"Filesystem nào đầy?"}
    FS -->|"Docker data-root"| DOCKER["docker system df -v + host du"]
    FS -->|"Bind mount / data disk"| BIND["Quan sát mount + app data policy"]
    FS -->|"Host logs / tmp"| HOST["journalctl, du /var/log, temp"]
    FS -->|"Docker Desktop"| DESKTOP["Disk image / VM quota"]
    FS -->|"Inodes / quota"| QUOTA["df -i / filesystem quotas"]
    DOCKER --> TYPE{"Loại đối tượng lớn nhất?"}
    TYPE -->|"Images / layers"| IMAGE["Kiểm tra references / shared layers"]
    TYPE -->|"Containers"| RW["Writable layer và logs"]
    TYPE -->|"Volumes"| VOL["DB, uploads, backup / owner"]
    TYPE -->|"Build cache"| CACHE["BuildKit builders / retention"]
    IMAGE --> REVIEW["Review quyền sở hữu và tác động"]
    RW --> REVIEW
    VOL --> REVIEW
    CACHE --> REVIEW
    BIND --> REVIEW
    HOST --> REVIEW
    DESKTOP --> REVIEW
    QUOTA --> REVIEW
    REVIEW --> ACTION["Giảm tải, dọn có kiểm soát hoặc mở rộng storage"]
    ACTION --> VERIFY["df + Docker inventory + app/DB health"]
```

### 4.2 Bảng định vị nhanh

| Đối tượng | Ví dụ | Công cụ xem | Rủi ro nếu xóa sai |
| --- | --- | --- | --- |
| **Images/layers** | Image app cũ, base layers | `docker system df -v`, `docker image ls` | Mất artifact rollback/local cache; phải pull lại |
| **Container writable layer** | File tạo trong `/tmp`, `/app/data` không mount | `docker ps -a --size`, `docker diff` | Mất dữ liệu chỉ nằm trong container |
| **Container logs** | JSON logs, local driver | `docker inspect` LogConfig/LogPath; host usage | Mất bằng chứng điều tra, audit, gián đoạn logging |
| **Named volumes** | PostgreSQL, Redis persistence, user uploads | `docker system df -v`, `docker volume inspect` | **Mất dữ liệu nghiệp vụ** |
| **Bind mounts** | `/srv/uploads`, `/data/db` | `docker inspect .Mounts` + host `du` | **Mất dữ liệu ngoài Docker data-root** |
| **BuildKit cache** | Layers/records từ build jobs | `docker buildx du`, `docker system df` | Chậm lần build sau, cần tải lại dependencies |
| **Daemon/OS logs** | journald, `/var/log` | `journalctl --disk-usage`, `du` | Mất chứng cứ/audit nếu dọn sai |
| **Temporary/CI artifacts** | Test reports, archives, uploads | `du` ở đúng workspace | Mất artifacts/backup |
| **Deleted but open files** | Log đã unlink còn FD mở | `lsof +L1` | Không thu hồi blocks cho tới khi FD được đóng |
| **Filesystem metadata/snapshots** | Snapshot CoW, quotas | Công cụ filesystem/provider | Có thể phá snapshots hoặc recovery chain |

### 4.3 Một nguyên nhân có thể tồn tại ở nhiều lớp

Ví dụ một ứng dụng log lỗi mỗi request:

- Mỗi request tạo stdout/stderr.
- Docker logging driver ghi container logs trong vùng được quản lý.
- Collector cũng gửi logs ra host journal hoặc một bind-mounted file.
- Hệ thống backup giữ thêm copies của logs.
- Build pipeline có thể tạo logs/artifacts ở một ổ khác.

Chỉ thấy thư mục Docker `containers` lớn **không chứng minh** đó là nguồn duy nhất. Phải so mức sử dụng theo filesystem, chủ sở hữu và đường đi dữ liệu.

## 5. Điều tra ở host bằng `df` và `du` mà không làm rối trạng thái

### 5.1 Bắt đầu bằng filesystem capacity

Trên Linux host đích:

```bash
df -hP
df -iP
```

Chú ý cột `Mounted on`. Nếu `/` gần đầy nhưng `/data` còn rộng, dọn dữ liệu tại `/data` có thể **không** giúp root filesystem. Nếu inode ở một phân vùng cạn kiệt, mở rộng số GB mà không xử lý inode có thể chưa giải quyết nguyên nhân.

### 5.2 Dùng `du` đi từng tầng

Trên Linux với GNU coreutils:

```bash
sudo du -xhd1 /var 2>/dev/null
sudo du -xhd1 /var/lib 2>/dev/null
sudo du -xhd1 /var/log 2>/dev/null
```

Giải thích:

- `-d1` chỉ liệt kê một cấp thư mục con.
- `-h` hiển thị đơn vị dễ đọc.
- `-x` không đi sang filesystem khác; hữu ích khi muốn đo một mount cụ thể.
- `sudo` có thể cần để xem directory của daemon.
- `2>/dev/null` ẩn cảnh báo permission trong **ví dụ đọc nhanh**; khi điều tra nghiêm túc, **không bỏ qua** lỗi permission khiến phép đo thiếu dữ liệu.

Đường dẫn `/var/lib/docker` trong ví dụ không mặc nhiên đúng với mọi host. Thay bằng DockerRootDir thực được xác minh. Với host có NFS/overlay mounts lồng nhau, `-x` có thể **bỏ qua** một số dữ liệu trên mount riêng; đây là hành vi cần thiết để tránh cộng nhầm, nhưng cũng phải chủ động đo từng mount nếu chúng có liên quan.

### 5.3 Tại sao không quét vô hạn từ `/`?

`sudo du -ah / | sort -h` có thể rất chậm trên host production, đi vào bind mounts, NFS, virtual filesystems, mount snapshots, gây nhiều I/O và hiển thị dữ liệu nhạy cảm. Trong sự cố đang thiếu đĩa, scan không có phạm vi còn có thể tăng tải và làm hệ thống phản hồi kém.

Ưu tiên:

1. Từ `df` xác định **mountpoint** bị đầy.
2. Chọn 1–2 thư mục top-level thuộc mount ấy.
3. Dùng `du -xhd1` từng tầng.
4. Đối chiếu công cụ Docker/database tương ứng.
5. **Chỉ đi sâu vào đường dẫn do dịch vụ đó sở hữu**.

### 5.4 Khi `du` nhỏ hơn `df`

Nguyên nhân thường gặp:

- Process còn mở file đã bị xóa/unlink, nên directory entry biến mất nhưng blocks vẫn đang được giữ.
- Reserved blocks hoặc metadata filesystem.
- Snapshots/CoW hoặc cách storage backend báo cáo.
- `du` thiếu quyền, bị giới hạn bởi `-x` hoặc bỏ sót mount.
- Hardlinks/shared layers, sparse/compressed data, overlay mounts dẫn đến khác biệt cách tính.

Trên Linux host có công cụ `lsof`:

```bash
sudo lsof +L1
```

Lệnh giúp tìm file có link count dưới 1 nhưng vẫn được process mở. **Không xóa thêm tệp để “thử”**; tệp đã unlink sẽ chỉ giải phóng hoàn toàn khi process đóng file descriptor hoặc kết thúc theo cơ chế hệ điều hành. Xác định process owner trước khi graceful restart/rotate, nhất là database và logging daemon.

## 6. Đọc `docker system df -v` đúng cách

### 6.1 Nó tóm tắt những đối tượng nào?

```bash
docker system df
docker system df -v
```

Tùy Engine và image store, các nhóm thường có **Images**, **Containers**, **Local Volumes** và **Build Cache**. Chế độ `-v` mở thêm chi tiết images/containers/volumes và mức chia sẻ hoặc reclaimable theo cách Engine tính.

Ví dụ output minh họa, **không phải kết quả đo từ một máy thật**:

```text
TYPE            TOTAL   ACTIVE   SIZE      RECLAIMABLE
Images          14      5        4.8GB     1.7GB
Containers      9       6        400MB     120MB
Local Volumes   12      8        21GB      3GB
Build Cache     58      0        8GB       8GB
```

Các số ví dụ này **không được cộng cơ học để kết luận tổng dung lượng thật**. Docker dùng shared layers, references và các cách tính reclaimable khác với `df` ở filesystem.

### 6.2 `Reclaimable` không phải lời hứa an toàn để xóa

Một đối tượng được đánh dấu có thể reclaim khi Docker không thấy reference hoạt động theo tiêu chí của nó. Nhưng:

- Image không có container dùng hiện tại vẫn có thể là artifact rollback/cần cho job offline.
- Stopped container có thể chứa writable-layer data/logs phục vụ incident hoặc audit.
- Unused named volume có thể chứa database bị tạm dừng, bản backup hoặc state cần restore.
- Build cache có thể được các pipelines khác cần để build nhanh/có khả năng tái tạo trong network hạn chế.

Do đó, **reclaimable là gợi ý dung lượng theo metadata**, không phải quyết định nghiệp vụ rằng có thể xóa.

### 6.3 Vì sao image size dễ bị cộng trùng?

Nhiều images dùng chung các base layers. Ví dụ ba image API có thể cùng dùng một base Ubuntu/Python. Nếu cộng kích thước hiển thị trên từng image, bạn có thể tính lại shared layers nhiều lần.

Chế độ verbose của `docker system df` giúp quan sát **shared size và unique size** theo hình thức công cụ hỗ trợ. Khi xóa một image tag, không chắc số GB của image đó sẽ được giải phóng: layers còn được image/container khác tham chiếu sẽ vẫn tồn tại.

### 6.4 Điều gì không hiện đủ trong `docker system df`?

Không nên dùng output này như bản kê đầy đủ của host:

- Bind mounts có dữ liệu ở ngoài Docker data-root.
- OS journal, host applications, CI workspace, backups ngoài Docker.
- File log và metadata có thể không được phản ánh đầy đủ trong các nhóm size của Docker.
- Các object do plugin/volume driver/containerd hoặc snapshot backend quản lý khác nhau.
- Deleted-open files hoặc filesystem reserved blocks.

Nếu `docker system df` chỉ báo vài GB nhưng `df` báo cả filesystem 100%, **không nên kết luận Docker có lỗi ngay**. Tiếp tục xem `du` đúng mount, journald, open-deleted files, inodes và storage backend.

## 7. Images và layers: tìm những artifact nào có thể giải phóng

### 7.1 Liệt kê image và references

```bash
docker image ls
docker image ls -a
docker system df -v
```

Tìm xem images đến từ deployment hiện tại, build jobs, image cũ của release trước, dangling layers/tags và artifacts có thể pull lại từ registry.

Không tin rằng `docker image ls` “SIZE=1GB” nghĩa xóa image đó sẽ lấy lại đủ 1GB. Dung lượng có thể chia sẻ với image khác hoặc còn được container tham chiếu.

### 7.2 Container còn dùng image nào?

```bash
docker ps -a --format \
  'table {{.ID}}\t{{.Names}}\t{{.Image}}\t{{.Status}}'
```

Tên image/reference ở đây giúp định hướng nhưng không luôn khớp digest đang deploy. Với một container ID cụ thể:

```bash
docker inspect \
  --format '{{.Image}}' \
  <verified-container-id>
```

`.Image` là image ID local mà container dùng. So với registry manifest digest cần hiểu **cấp định danh khác nhau**; image index đa nền tảng có thể có digest riêng.

### 7.3 Dangling và unused images khác nhau

- **Dangling image** thường là image không có tag/reference trực tiếp theo tiêu chí của Docker.
- **Unused image** có thể vẫn có tag nhưng không container nào tham chiếu.
- **Active image** được container tham chiếu, kể cả container đã dừng tùy thao tác và điều kiện xóa.

`docker image prune` theo mặc định thường nhắm dangling images; thêm `-a` mở rộng đến images không được container sử dụng. Trong cả hai trường hợp phải **review release/rollback policy**, vì không có container chạy không có nghĩa image không còn cần thiết.

### 7.4 Ưu tiên xóa artifact có thể tái tạo và đã được duyệt

Một quy trình chọn image:

1. Xác định owner và mục đích của image.
2. Đối chiếu container references và rollback window.
3. Kiểm tra registry còn digest được ký/được phép pull và network/credential phục hồi khả dụng.
4. Xác định release tối thiểu cần giữ local.
5. Sau phê duyệt, gỡ **đúng image ID/tag đã xác minh**, không dùng wildcard mơ hồ.
6. Đo lại `df` và `docker system df`.

Không xóa image gốc đang dùng để rollback một incident quan trọng chỉ vì số liệu reclaimable cao.

## 8. Writable layer: nơi dữ liệu “vô tình” tồn tại

### 8.1 `docker ps --size` đo gì?

```bash
docker ps -a --size
```

Lệnh có thể hiển thị **SIZE** và **virtual size** của containers theo khả năng Engine. SIZE thể hiện dung lượng writable layer ước tính; virtual size có thể bao gồm các image layers được tham chiếu.

**Không dùng SIZE này để suy ra dung lượng named volumes, bind mounts hoặc logs.** Các đối tượng đó nằm ở lớp lưu trữ khác. Virtual size cũng không thể cộng thẳng giữa containers vì shared image layers.

### 8.2 Dấu hiệu data đang ghi sai chỗ

Một container API vốn stateless nhưng writable layer tăng vài GB mỗi ngày có thể:

- Ghi uploads vào `/app/uploads` mà không mount volume.
- Ghi debug logs vào `/tmp` hoặc `/var/log/app.log`.
- Sinh core dumps, heap dumps hoặc stack traces vào writable filesystem.
- Tạo file cache dưới home directory của app user.
- Download packages/assets vào runtime thay vì build image.
- Ghi kết quả xử lý queue vào file cục bộ rồi không dọn.

Đây không chỉ là bài toán dọn rác; có thể là **thiết kế persistence sai**. Xóa container để lấy lại chỗ có thể mất dữ liệu nghiệp vụ.

### 8.3 Dùng `docker diff` để thấy paths thay đổi

Với container đã xác minh:

```bash
docker diff <verified-container-id>
```

Các ký hiệu thường là:

- `A`: đường dẫn được thêm.
- `C`: nội dung/metadata được thay đổi.
- `D`: đường dẫn bị xóa trong writable layer.

Lệnh cho biết **đường dẫn thay đổi**, không báo tổng bytes của mỗi file. Filesystem được mount vào container (volumes/bind mounts) cũng không được đo như một phần writable layer thông thường.

Nếu cần điều tra từ bên trong container, có thể dùng một lệnh read-only với user phù hợp:

```bash
docker exec <verified-container-id> \
  sh -c 'du -h -d 1 /tmp 2>/dev/null'
```

**Lưu ý:** image tối giản có thể không có `sh`/`du`; BusyBox và GNU `du` có cú pháp khác. `du` bên trong container cũng có thể thấy dữ liệu từ mounted volumes hoặc shared paths; không lấy nó thay cho phép đo writable layer của Engine.

### 8.4 Không sửa trực tiếp directory `overlay2`

Đường dẫn kiểu `/var/lib/docker/overlay2` là chi tiết storage driver. Các layers, overlay mounts và metadata tham chiếu lẫn nhau. **Không thực hiện `rm -rf` vào các thư mục con ở đây khi Docker Engine đang quản lý chúng**. Có thể làm hỏng image/container hiện tại, mất khả năng phục hồi hoặc tạo inconsistent metadata.

Muốn dọn container/image, dùng **Docker Engine API/CLI** với ID/owner được phê duyệt. Nếu data-root bị corrupt, cần runbook chuyên dụng cho storage driver/backend chứ không gỡ files theo phỏng đoán.

## 9. Volumes và bind mounts: nhóm dữ liệu nguy hiểm nhất khi dọn

### 9.1 Volume lớn có thể là dữ liệu chính của doanh nghiệp

```bash
docker volume ls
docker volume inspect <verified-volume-name>
docker system df -v
```

Volume có thể chứa:

- PostgreSQL/MySQL database files.
- Redis persistence.
- Uploaded images/documents.
- Message queue data.
- Artifacts từ CI và caches cần retention.
- Backups đã được lưu tạm.
- Dữ liệu của một service **đang dừng bảo trì**.

Một volume không được container nào mount hiện tại vẫn có thể được giữ cho **restore/rollback**. Docker không biết chính sách kinh doanh của dữ liệu đó.

### 9.2 Phân biệt named, anonymous, external và bind

| Kiểu dữ liệu | Lifecycle | Nơi kiểm tra | Điều cần lưu ý |
| --- | --- | --- | --- |
| Named volume | Được tham chiếu bằng tên | `docker volume inspect` + owner | Có thể còn sau `docker compose down` |
| Anonymous volume | Được Docker tạo với tên ngẫu nhiên | Container mounts/volume list | Dễ mất reference, có thể bị prune theo chính sách |
| External volume | Được quản lý ngoài Compose project | Provider/volume inspect | Có thể là dữ liệu dùng chung, không tự quản trị/xóa |
| Bind mount | Path trên Docker daemon host | `docker inspect .Mounts` + host `df`/`du` | Có thể nằm ngoài data-root |
| Volume plugin/network storage | Backend riêng | Plugin/provider tooling | `docker system df` có thể không bao trùm đầy đủ |

Nếu Compose dùng `name:` top-level, `-p` hoặc `volumes: ... name:`, tên volume thực có thể khác ví dụ. **Không suy đoán tên volume rồi xóa.**

### 9.3 Xác định mount chính xác của một container

```bash
docker inspect \
  --format '{{json .Mounts}}' \
  <verified-container-id>
```

Thông tin `Source`, `Destination`, `Type` và `RW` giúp tìm dữ liệu. Path `Source` là trên host của **Docker daemon**, không nhất thiết là máy chạy CLI.

Nếu volume database tăng bất thường, cần dùng **công cụ của database** để xem WAL, binlogs, table bloat, backups, replication lag, temporary files, không xóa file bên trong datadir một cách thủ công.

### 9.4 Không xóa WAL, redo, binlog hay database files để lấy chỗ

Ví dụ những thao tác **không nên làm**:

```bash
# KHÔNG chạy trên dữ liệu database.
rm -rf /var/lib/postgresql/data/pg_wal/*
rm -rf /var/lib/mysql/*
```

PostgreSQL WAL và MySQL binary/redo logs có vai trò phục hồi giao dịch, crash recovery và replication. Xóa thủ công có thể làm DB mất nhất quán hoặc không khởi động được.

Cách xử lý hợp lý là:

1. Xác định vì sao WAL/binlog tăng: transaction dài, replication slot, lag, backup archiving, retention policy.
2. Đánh giá dung lượng cần để DB tiếp tục hoạt động an toàn; có thể **mở rộng volume trước**.
3. Dùng lệnh/cấu hình retention **đúng với DB và phiên bản** sau khi backup/replication được kiểm chứng.
4. Giám sát DB state sau khi can thiệp.
5. Không dùng Docker volume prune như cách sửa database hết dung lượng.

### 9.5 Bind mounts ngoài Docker data-root

Ví dụ:

```yaml
services:
  uploads:
    image: example/uploads:dev
    volumes:
      - type: bind
        source: /srv/uploads
        target: /app/uploads
```

Thư mục `/srv/uploads` có thể trên filesystem riêng. Khi đầy, `docker system df` có thể không hiển thị tương ứng. Phải chạy `df` và `du` tại **host thực** và hiểu ứng dụng đang ghi gì.

**Không xóa uploads của người dùng** để dọn disk; áp retention, archive, tiering, object storage hoặc mở rộng storage theo chính sách nghiệp vụ.

## 10. Container logs: file có thể tăng dù image và volume không lớn

### 10.1 Stdout/stderr đi đâu?

Ứng dụng trong container thường ghi logs qua stdout/stderr. Docker logging driver nhận và xử lý chúng; nơi lưu phụ thuộc driver:

- `json-file` có thể ghi JSON log files do daemon quản lý.
- `local` lưu log theo định dạng dành cho driver và có cơ chế rotation được hỗ trợ.
- `journald` chuyển logs tới journal của host.
- `syslog` hoặc remote logging drivers có cơ chế gửi riêng; vẫn có thể có buffering/dual-logging tùy cấu hình.

Không phải mọi container dùng cùng driver. Default driver của daemon có thể bị service hoặc container override.

### 10.2 Xem driver và đường dẫn log

Với container ID đã xác minh:

```bash
docker inspect \
  --format '{{.HostConfig.LogConfig.Type}}' \
  <verified-container-id>

docker inspect \
  --format '{{json .HostConfig.LogConfig.Config}}' \
  <verified-container-id>

docker inspect \
  --format '{{.LogPath}}' \
  <verified-container-id>
```

`.LogPath` chỉ có ý nghĩa khi driver lưu file path theo cách Docker hỗ trợ; có thể rỗng hoặc không áp dụng đối với một số drivers. Không suy ra mọi container log đều ở `/var/lib/docker/containers/<id>/<id>-json.log`.

Khi cần đọc sample logs:

```bash
docker logs --since 1h --tail 100 <verified-container-id>
```

Không in toàn bộ log của container production ra ticket công khai nếu có credentials, dữ liệu cá nhân hoặc thông tin nội bộ. Dùng giới hạn thời gian/tail và quy trình redaction được duyệt.

### 10.3 Dùng đường dẫn log chỉ để điều tra, không sửa thủ công

Nếu driver là `json-file`, log file có thể chiếm nhiều dung lượng. Tuy nhiên, các file đó **do Docker daemon quản lý**. Không tự `rm`, `truncate` hoặc sửa nội dung log files bên dưới DockerRootDir như bước cleanup mặc định: có thể làm hỏng state, mất forensic evidence hoặc ảnh hưởng khả năng đọc logs.

Cần xử lý **nguyên nhân phát log quá nhiều**, thiết kế log rotation/retention và recreation có kiểm soát. Khi bị thiếu dung lượng khẩn cấp, một thao tác trên log file đang mở cần runbook đã được thẩm định cho **driver/Engine version cụ thể**, không làm từ một lệnh mẫu trên Internet.

### 10.4 Giới hạn log theo service trong Compose

Ví dụ:

```yaml
services:
  api:
    image: example/api:dev
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
```

Ý nghĩa:

- Chọn logging driver `local` cho service khi môi trường Engine hỗ trợ.
- `max-size` giới hạn kích thước file/đơn vị quay vòng theo driver.
- `max-file` giới hạn số file giữ trong cơ chế rotation.
- Các giá trị tùy driver/Engine version; kiểm tra `docker info`, `docker compose config --quiet` và tài liệu driver trước khi deploy.
- Đây là **ví dụ cấu hình**, không phải lời bảo đảm logs không bao giờ vượt một con số chính xác trên mọi backend.

Cấu hình này phải được áp vào **container mới hoặc được recreate** theo quy trình phù hợp; chỉ sửa YAML rồi `docker compose restart` không chắc đổi logging driver/config của container đã tạo.

### 10.5 Default daemon logging policy

Một ví dụ `daemon.json` trên Linux Engine được quản trị:

```json
{
  "log-driver": "local",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
```

Đây là **mẫu tham khảo**, không yêu cầu ghi file `daemon.json` trên một host thật. Một thay đổi daemon configuration có thể ảnh hưởng tất cả workloads mới; cần kiểm tra khả năng hỗ trợ của driver, override service, restart/rolling maintenance, logs retention và quyền quản trị.

**Quan trọng:** thay default logging driver của daemon **không tự thay driver của các containers đã tồn tại**. Cần recreate những containers muốn áp dụng chính sách mới, sau khi đánh giá downtime và logs cần lưu.

### 10.6 Log storm và triệu chứng vòng lặp

Một container restart liên tục có thể ghi cùng exception hàng nghìn lần:

```text
connect ECONNREFUSED db:5432
retrying in 0ms
connect ECONNREFUSED db:5432
...
```

Cách xử lý đúng thường là:

1. Xác định error loop và dependency bị lỗi.
2. Giảm log verbosity/thiết lập exponential backoff/circuit breaker phù hợp.
3. Thiết lập log rotation và central logging policy.
4. Phân biệt container logs với application logs được ghi **trực tiếp vào mounted file**; hai đường có thể chiếm hai nơi khác nhau.
5. Theo dõi disk usage sau sửa, không chỉ xóa file log cũ.

**Không biến logging tắt hoàn toàn thành giải pháp lâu dài**, vì có thể mất audit/diagnostics.

## 11. BuildKit cache và builder storage

### 11.1 Vì sao build host tăng dung lượng nhanh?

Một CI/BuildKit host có thể build nhiều branches, architectures và tags:

- Dockerfile layers cho mỗi biến thể.
- Cache records của BuildKit.
- Compiler/package manager caches.
- Intermediate build stages/artifacts.
- Multi-platform build outputs.
- Remote/local cache import/export copies tùy pipeline.
- Source/build contexts và test artifacts nằm ngoài Docker.

Khi có nhiều project trên cùng builder, build cache có thể tăng dù số containers đang chạy rất ít.

### 11.2 Công cụ xem cache

```bash
docker system df -v
docker buildx ls
docker buildx du
```

`docker buildx du` cung cấp thông tin disk usage của build cache cho builder được chọn trong các phiên bản Buildx có hỗ trợ. Mức hiển thị và scope tùy driver/builder; đừng coi nó luôn bằng toàn bộ bytes BuildKit trên host hoặc remote cache registry.

Với nhiều builders:

```bash
docker buildx du --builder <verified-builder-name>
```

`<verified-builder-name>` là placeholder. Phải biết builder thuộc job/team nào trước khi quyết định prune.

### 11.3 Cache reclaimable không đồng nghĩa cache vô chủ

Build cache có thể không được container nào dùng, nhưng:

- Pipeline release đang cần build lại offline.
- Cache giúp tránh tải hàng GB dependencies.
- Một build đang chạy có thể cần records khi workflow tiếp tục.
- Builder dùng chung có thể phục vụ nhiều nhóm.
- Remote cache khác local, nên prune local chưa chắc giảm toàn bộ quota.

Chỉ quyết định retention dựa vào **age, owner, build activity, khả năng tái tạo và dung lượng**, không nhìn mỗi cột Reclaimable.

### 11.4 Prune có phạm vi, sau khi review

Ví dụ cú pháp tham khảo:

```bash
# Không chạy trên builder chia sẻ trước khi xác minh owner.
docker builder prune --filter "until=168h"
```

Với Buildx builder được xác minh:

```bash
docker buildx prune --builder <verified-builder-name> \
  --filter "until=168h"
```

Các lệnh prune **thực sự xóa** cache records theo điều kiện và CLI version, có thể yêu cầu xác nhận; không phải dry-run. Bộ lọc `until` dựa vào chính sách tuổi/metadata của công cụ, **không biết release rollback hoặc backup policy của bạn**. Trước khi xóa nên có inventory và bảo đảm không có build quan trọng đang diễn ra.

### 11.5 Đừng dọn bằng `rm -rf` thư mục BuildKit

Cấu trúc cache dưới DockerRootDir hoặc containerd snapshotter là dữ liệu được Engine/BuildKit quản lý. Xóa thủ công directories có thể tạo metadata inconsistent. Hãy dùng Docker/Buildx interfaces đúng builder/driver, hoặc quy trình chuyên biệt do nhà cung cấp xác nhận.

## 12. Những nguồn ngoài `docker system df` dễ bị bỏ sót

### 12.1 Journald và log host

Trên Linux host dùng systemd/journald:

```bash
journalctl --disk-usage
sudo du -xhd1 /var/log 2>/dev/null
```

Journald có retention, quota và cơ chế vacuum riêng. Nếu cần điều chỉnh, phải xét yêu cầu audit, incident forensics, quyền và storage. **Không xóa trực tiếp thư mục journal** hoặc đặt retention bằng 0 theo phản xạ.

Ngoài journal còn có logs từ host agent, reverse proxy, database chạy ngoài container, monitoring tools và CI runners.

### 12.2 Docker Desktop và máy phát triển

Trên Docker Desktop, images, containers, volumes và cache có thể nằm trong **disk image của VM** (một file lớn trên host). Những số liệu bên trong Docker Engine và kích thước disk image host có thể khác nhau do sparse allocation, discard/trim và cách Desktop quản lý dung lượng.

Để điều tra:

1. Xem Docker Desktop settings/resources/disk usage theo phiên bản đang dùng.
2. Dùng `docker system df -v` trong Engine của Desktop.
3. Kiểm tra dung lượng filesystem host chứa VM disk image.
4. Không tự xóa file disk image hoặc sửa nội bộ VM khi còn dữ liệu cần giữ.
5. Dùng tính năng reclaim/cleanup chính thức nếu được hỗ trợ và đã có backup.

**Không chuyển nguyên hướng dẫn `sudo du /var/lib/docker` của Linux host sang macOS/Windows Desktop** và mặc định nhận kết quả đúng.

### 12.3 Deleted-open files

Một log có thể đã được một script `rm` xóa khỏi directory, nhưng application/daemon vẫn đang giữ file descriptor. `du` không thấy file, `df` vẫn tính blocks.

Trên Linux:

```bash
sudo lsof +L1
```

Nếu phát hiện, tìm process, owner, service và loại file. Một **graceful restart/log rotation** đúng cơ chế có thể giải phóng blocks khi FD đóng. **Không kill database hoặc Docker daemon bừa bãi** trong sự cố thiếu disk; phải đánh giá ảnh hưởng, thời gian dừng, WAL/recovery và HA.

### 12.4 Filesystem snapshots/quota/metadata

Các filesystem như ZFS, Btrfs, LVM thin provisioning hoặc cloud block volumes có thể dùng snapshots, CoW hoặc quota khiến cách đo khác nhau. Một snapshot còn reference blocks của files đã xóa, nên `du` thư mục active giảm nhưng không lấy lại toàn bộ disk.

Dùng công cụ chuyên dụng của filesystem/provider khi cần, có owner và retention policy. **Không xóa snapshot phục hồi duy nhất chỉ để tăng vài GB trống.**

### 12.5 CI workspace và artifacts ngoài DockerRootDir

Build runner có thể lưu source checkout, test reports, package caches, container exports, files download, coverage, core dumps và backup files ngay ở filesystem host. Những file này nằm ngoài Docker inventory.

Nếu `docker system df` nhỏ, hãy xem đúng workspace/temporary directory theo ownership, không dùng `docker system prune` để giải quyết data ngoài Docker.

## 13. Runbook ứng cứu: từ read-only triage tới hành động ít rủi ro

### 13.1 Giai đoạn 0 — Giữ hệ thống khỏi xấu thêm

Khi filesystem gần 100%:

- Xác nhận mức độ: ứng dụng ghi lỗi, database có đang hoạt động, backup có đang chạy không.
- Xác định owner và mức ưu tiên; tránh cho nhiều người cùng chạy cleanup không phối hợp.
- Nếu log storm hoặc build queue tiếp tục tăng, xem xét **giảm nguồn ghi** hoặc tạm dừng jobs không quan trọng theo runbook.
- Ưu tiên **mở rộng capacity** khi database/stateful workloads có nguy cơ hỏng nếu thiếu disk.
- Bảo vệ backup, logs điều tra và crash evidence trước khi xóa.
- Ghi thời gian và các chỉ số ban đầu: filesystem, used/free, inodes, top consumers.

### 13.2 Giai đoạn 1 — Thu bằng chứng không phá hủy

Với Linux host chứa Engine local:

```bash
# Trạng thái host
df -hP
df -iP

# Ngữ cảnh Docker
docker context show
docker info --format '{{.Name}} | {{.DockerRootDir}} | {{.Driver}}'

# Đối tượng do Docker quản lý
docker system df -v
docker ps -a --size
docker volume ls
docker buildx ls
```

Nếu Engine remote, chỉ các lệnh Docker CLI trỏ tới daemon remote; những lệnh `df`/`du` trên laptop không kiểm tra remote host. Cần quyền/truy cập đúng host hoặc công cụ metrics của provider.

### 13.3 Giai đoạn 2 — Phân nhánh theo nhóm tiêu thụ

```mermaid
flowchart TD
    DF["df/df -i xác định mount đầy"] --> DROOT{"Docker data-root nằm trên mount này?"}
    DROOT -->|"Không"| NON["Kiểm tra bind, host logs, CI workspace, quota"]
    DROOT -->|"Có"| SDF["docker system df -v"]
    SDF --> IM{"Nhóm nào lớn?"}
    IM -->|"Build cache"| BC["Xem buildx du + owner + retention"]
    IM -->|"Images"| IMG["So image refs, shared layers, rollback"]
    IM -->|"Containers"| CONT["Writable layer, docker diff, log driver"]
    IM -->|"Volumes"| VOL["DB/backup/uploads và actual mounts"]
    IM -->|"Không khớp df"| EXTRA["Host du, journald, deleted-open files"]
    BC --> REVIEW["Xác minh ảnh hưởng và quyền dọn"]
    IMG --> REVIEW
    CONT --> REVIEW
    VOL --> REVIEW
    EXTRA --> REVIEW
    NON --> REVIEW
    REVIEW --> FIX["Cleanup nhỏ nhất / capacity expansion"]
    FIX --> POST["Đo lại + app/DB validation"]
```

### 13.4 Giai đoạn 3 — Đề xuất cleanup có thể review

Trước khi xóa bất cứ object nào, lập danh sách:

```text
Incident: <id>
Host / Docker context: <verified>
Filesystem: <mountpoint>
Current usage: <df bytes/inodes>
Candidate object: <type + exact ID/name>
Owner: <person/team>
Last use / references: <evidence>
Data classification: <ephemeral | cached | persistent | backup>
Restore path: <registry | backup | rebuild | none>
Expected gain: <estimated, not guaranteed>
Risk: <service impact / data loss / audit impact>
Approver: <name>
Rollback/Recovery: <tested approach>
```

Đây là **mẫu ghi nhận**, không phải dữ liệu một hệ thống cụ thể. Nếu restore path là `none` cho một volume có dữ liệu quan trọng, **không xóa nó để giảm disk**.

### 13.5 Giai đoạn 4 — Hành động có kiểm soát

Ưu tiên theo mức rủi ro và hiệu quả:

1. Tạm ngừng **nguồn sinh thêm dữ liệu** không thiết yếu nếu được phép: build jobs, log storm, export jobs.
2. Mở rộng disk/storage capacity cho stateful service khi có thể và theo runbook.
3. Xóa artifact **không nhạy cảm/có thể tái tạo** với owner đã xác nhận, chẳng hạn cache đã hết retention.
4. Dọn image/stopped containers **được phê duyệt** sau kiểm tra references và rollback.
5. Giảm dung lượng logs bằng **cơ chế retention/rotation của logging driver hoặc provider**, không can thiệp thô vào metadata.
6. Di chuyển/archive dữ liệu ứng dụng theo chính sách, không tự xóa uploads/DB files.
7. Đo lại `df`, inodes và các nhóm Docker; ghi lại bytes thực đã thu hồi.

### 13.6 Giai đoạn 5 — Xác minh không phá ứng dụng

- PostgreSQL/MySQL có khởi động, giao dịch bình thường không?
- API/worker có lỗi ghi file hoặc log không?
- Volumes đã được mount đúng, UID/GID/ACL không đổi?
- Image releases cần cho rollback còn đủ không?
- Backup/restore jobs có còn hoạt động, không bị mất catalog?
- Logs/audit đã giữ đủ và chính sách mới có ngăn tái diễn?
- Disk free/inodes có ổn định sau 30–60 phút quan sát hoặc theo SLO, không tăng trở lại?
- Có thể cập nhật capacity planning và remediation ticket từ kết quả đo thực?

Một lệnh prune trả exit code 0 **không chứng minh sự cố đã được xử lý**.

## 14. Bảng quyết định dọn: an toàn, có điều kiện và phải tránh

| Đối tượng | Cách xử lý điển hình | Khi nào phù hợp? | Rủi ro cần chú ý |
| --- | --- | --- | --- |
| Build cache không còn cần | `docker builder prune`/`docker buildx prune` có filter | Builder/owner/retention đã rõ | Cache dùng chung, build mất tốc độ |
| Dangling images | `docker image prune` | Đã review các artifacts và không cần giữ | Artifact rollback/forensics |
| Unused tagged images | `docker image prune -a` | Chắc chắn có thể pull/rebuild lại và đã qua rollback window | Xóa nhiều images hơn dự kiến |
| Stopped containers | `docker container prune` hoặc `docker rm <ID>` | Không còn data/log cần giữ; owner đồng ý | Writable data/logs, audit |
| Unused volumes | **Không prune theo phản xạ** | Chỉ sau đối chiếu owner, backup và phạm vi | **Mất database/uploads/backup** |
| Application logs | Log rotation/retention policy | Đã giữ audit, không xóa chứng cứ đang điều tra | Mất khả năng chẩn đoán |
| OS journal | Journald retention có kiểm soát | Có policy, log collector hoạt động | Mất audit/incident evidence |
| Database WAL/binlog | Công cụ/retention của DB | DB backup/replication đã kiểm chứng | **Hỏng database hoặc mất PITR** |
| Bind-mounted uploads | Archive/tiering/migration | Được phê duyệt theo dữ liệu/retention | **Mất dữ liệu người dùng** |
| Docker data-root internals | **Không xóa trực tiếp** | Chỉ theo quy trình vendor/support đặc biệt | Metadata corrupt, downtime |
| Filesystem snapshots | Provider snapshot retention | Có nhiều bản phục hồi và policy rõ | Mất khả năng restore |

### 14.1 Lệnh “dọn tất cả” là ngoại lệ, không phải khuyến nghị

```bash
# Không dùng mặc định trên production.
docker system prune -a --volumes
```

Phạm vi xóa phụ thuộc Docker Engine version và flags. Điều đáng nhớ là lệnh **rất rộng**, chạm các objects Docker coi là không được sử dụng theo metadata; điều đó khác hoàn toàn với việc chúng không còn giá trị nghiệp vụ.

Nếu cần thu hồi một object, hãy chọn **đúng ID/name và đúng CLI quản lý đối tượng đó**. Không dùng một lệnh toàn Engine để giải quyết sự cố của một service.

## 15. Lab A — Xác định named volume và container logs nhỏ trong project riêng

**Mục tiêu:** tạo một volume với 2 MiB dữ liệu giả, một container in vài dòng log, rồi so `docker system df`, `docker ps --size`, `docker inspect` và `df` để hiểu **dung lượng nằm ở đâu**. Lab **không cố tạo tình trạng hết đĩa**, không có dữ liệu cá nhân và không xóa volumes của dự án khác.

**Điều kiện:** Docker Engine Linux containers, Docker Compose CLI plugin, có thể pull `busybox:1.36`; quyền tạo container/volume trên **Engine lab được phép**; đủ vài chục MB trống. Các bước host dùng POSIX shell/Linux. Nếu project `disk-triage-lab-011` hoặc volume dự kiến đã tồn tại, chọn một tên lab riêng trước khi tiếp tục; **không xóa tài nguyên trùng tên**.

### 15.1 Cấu trúc và Compose file

```text
disk-triage-lab-011/
└── compose.yaml
```

Tạo `compose.yaml`:

```yaml
name: disk-triage-lab-011

services:
  store:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - data:/data
    restart: "no"

  logger:
    image: busybox:1.36
    command:
      - sh
      - -c
      - |
        for i in 1 2 3 4 5; do
          echo "lab-log-message-$$i"
        done
        sleep 3600
    logging:
      driver: local
      options:
        max-size: "1m"
        max-file: "2"
    restart: "no"

volumes:
  data: {}
```

Trong Compose YAML, cú pháp `$$i` **thoát ký tự `$` ở lớp nội suy Compose**, để shell trong container nhận và mở rộng biến `i` đúng lúc thực thi. Nếu viết `$i` trực tiếp trong Compose YAML, Compose có thể nội suy biến từ môi trường phía CLI và làm sai kết quả. Mã ở trên đã dùng đúng `$$i`.

**Lưu ý:** `logger` chỉ tạo năm dòng log rồi ngủ; không dùng loop sinh hàng triệu dòng hay `dd` vài GB để thử một host chưa được cấp hạn mức. Driver `local` được đặt rotation trong lab để thể hiện cơ chế kiểm soát.

### 15.2 Preflight và khởi động

```bash
docker context show
docker compose version
docker compose config --quiet
docker compose config --services
docker compose up -d
docker compose ps -a
```

Nếu đã có project trùng tên hoặc Docker context trỏ production/remote Engine không được phép, **dừng lab** và dùng môi trường riêng. Không tự thêm `--remove-orphans` khi model khác với môi trường người khác.

### 15.3 Ghi 2 MiB fixture vào volume

```bash
docker compose exec -T store sh -ec \
  'dd if=/dev/zero of=/data/fixture.bin bs=1M count=2 status=none'
```

Lệnh ghi **khoảng 2 MiB dữ liệu vô nghĩa** vào named volume. BusyBox `dd` trên một số phiên bản có thể không hỗ trợ `status=none`; nếu lệnh báo sai option, dùng:

```bash
docker compose exec -T store sh -ec \
  'dd if=/dev/zero of=/data/fixture.bin bs=1M count=2'
```

Dữ liệu nằm ở volume mount `/data`, **không phải writable layer của container**. Vì là dữ liệu toàn số 0, storage có khả năng sparse/compression/dedupe có thể báo blocks dùng nhỏ hơn 2 MiB; so sánh theo filesystem thực tế thay vì mặc định số bytes disk phải tăng đúng 2 MiB.

### 15.4 Đo theo nhiều góc nhìn

```bash
docker system df -v
docker ps -a --size
docker volume ls
docker compose logs --tail=20 logger
```

Từ đó, quan sát:

- `docker system df -v` có thông tin về local volume và các images/cache theo khả năng Engine.
- `docker ps -a --size` đo writable layer/virtual size, **không bao gồm dung lượng của named volume** theo cách hiển thị SIZE.
- `docker compose logs` đọc stdout/stderr của `logger`, chỉ có năm dòng.
- `docker volume ls` cho thấy volume được Compose tạo theo project/volume config, thường có tên tương đương `disk-triage-lab-011_data` nếu không override.

Kiểm tra mounts của container:

```bash
docker inspect \
  --format '{{json .Mounts}}' \
  "$(docker compose ps -q store)"
```

Kết quả sẽ chỉ ra type/actual source/destination. Không suy đoán volume mountpoint bằng cách tự ghép chuỗi `/var/lib/docker/volumes/<name>/_data` ở mọi Engine.

### 15.5 Tìm log driver thật của container

```bash
docker inspect \
  --format '{{.HostConfig.LogConfig.Type}}' \
  "$(docker compose ps -q logger)"

docker inspect \
  --format '{{json .HostConfig.LogConfig.Config}}' \
  "$(docker compose ps -q logger)"
```

Dự kiến driver là `local` với các options rotation đã khai báo. Không suy ra `docker ps --size` sẽ hiển thị năm dòng log thành một phần writable layer.

### 15.6 Dọn container mà giữ lại volume để chứng minh vòng đời

```bash
docker compose down
docker volume ls
```

`docker compose down` mặc định thường **không xóa named volume**. Vì vậy nếu `disk-triage-lab-011_data` vẫn còn, đây là minh họa rằng **“không còn container chạy” không đồng nghĩa volume là rác**.

Nếu muốn xóa volume của **lab riêng** sau khi đã xác minh không có dữ liệu cần giữ, xác nhận tên thực và ownership; chỉ khi đó mới cân nhắc `docker volume rm <verified-lab-volume-name>`. Không chạy `docker volume prune` toàn Engine để dọn bài lab.

## 16. Lab B — Build cache và image size có thể tăng khác nhau

**Mục tiêu:** tạo hai image demo nhỏ từ cùng base với hai build arguments không nhạy cảm; quan sát cache và shared layers, nhưng **không chạy prune** trong lab mặc định.

### 16.1 Tạo Dockerfile nhỏ

Trong **một thư mục lab riêng**:

```text
disk-cache-lab-011/
├── Dockerfile
└── .dockerignore
```

`Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

ARG LAB_REVISION=v1
RUN mkdir -p /opt/lab \
 && printf '%s\n' "$LAB_REVISION" > /opt/lab/revision.txt

CMD ["cat", "/opt/lab/revision.txt"]
```

`.dockerignore`:

```dockerignore
.git
.env
.env.*
secrets/
backups/
```

`LAB_REVISION` chỉ là nhãn thí nghiệm không nhạy cảm; **không truyền passwords/tokens qua `--build-arg`**.

### 16.2 Xây hai variants

```bash
docker buildx version

docker buildx build \
  --build-arg LAB_REVISION=v1 \
  --tag disk-cache-lab-011:v1 \
  --load \
  .

docker buildx build \
  --build-arg LAB_REVISION=v2 \
  --tag disk-cache-lab-011:v2 \
  --load \
  .
```

Trong một builder có hỗ trợ, hai images dùng chung base layers và có thể chia sẻ cache records. Không nhất thiết tổng dung lượng disk bằng tổng SIZE của hai image tags.

### 16.3 Quan sát image, cache và container

```bash
docker image ls disk-cache-lab-011
docker system df -v
docker buildx du

docker run --rm disk-cache-lab-011:v1
docker run --rm disk-cache-lab-011:v2
```

Hai lệnh `docker run` dự kiến in lần lượt `v1` và `v2`. Số liệu `docker buildx du` phụ thuộc builder, driver, tuổi cache và các projects khác nên **không có một con số chuẩn**.

Nếu cache ở builder chung được dùng bởi nhiều team, không prune từ lab. **Phần điều tra đúng là xác định cache owner và những records có thể mất mà không phá release workflow.**

### 16.4 Dọn đúng image demo

Sau khi chắc chắn không còn container dùng các tags này và cả hai images thuộc riêng lab:

```bash
docker image rm disk-cache-lab-011:v1
docker image rm disk-cache-lab-011:v2
```

Việc xóa tags không đảm bảo BuildKit cache đã mất hoặc bytes được thu hồi đúng tổng SIZE. Nếu vẫn cần giữ artifacts phục vụ thí nghiệm, không cần xóa. Không dùng `docker builder prune -a` trên builder dùng chung.

## 17. Các kịch bản cụ thể và dấu hiệu phân biệt

### 17.1 Disk đầy nhưng `docker system df` không lớn

**Giả thuyết:** bind mounts nằm ngoài data-root, host logs/CI artifacts lớn, process giữ file đã unlink, hoặc filesystem quota/snapshots. Quy trình:

1. `df -hP` chọn đúng mount.
2. `docker info` đối chiếu data-root.
3. `du -xhd1` trên thư mục của mount đầy.
4. `docker inspect .Mounts` với service liên quan.
5. `journalctl --disk-usage` hoặc `lsof +L1` nếu thích hợp.
6. Chỉ dọn source có owner và retention policy.

### 17.2 `/var/lib/docker/overlay2` lớn

**Giả thuyết:** image layers, containers writable layers và shared references. **Không xóa directory overlay2 trực tiếp.** So:

```bash
docker system df -v
docker ps -a --size
docker diff <verified-container-id>
```

Dữ liệu `overlay2` do Engine quản lý, `du` có thể khác với Docker reporting vì shared lower/upper mounts và cách driver đo. Cần hiểu layer references trước khi xóa image/container.

### 17.3 `/var/lib/docker/containers` lớn nhưng `ps --size` nhỏ

**Giả thuyết:** container logs hoặc metadata ngoài writable layer. Đọc driver/LogPath qua `docker inspect`, so host filesystem metrics, tìm log storm và thay chính sách rotation đúng driver. Không thay bằng `rm *-json.log` khi daemon đang chạy.

### 17.4 Local Volumes lớn và `Reclaimable` cao

**Giả thuyết:** database của service đã dừng, uploads/backup không được container mount. Trước mọi prune:

- Đọc tên/mountpoints, Compose project/service owner.
- Xác nhận retention và backup/restore.
- Dừng hành động nếu volume chứa dữ liệu cần giữ.
- Chọn archive/migration/expansion nếu data vẫn quan trọng.

**Một volume 50 GB không active có thể đáng giữ hơn một image 500 MB không active.**

### 17.5 Build cache chiếm phần lớn trên CI runner

**Giả thuyết:** các builders/caches theo branch quá nhiều. Xem `docker buildx ls`, `docker buildx du` và job history, sau đó thiết kế TTL/size policy cho đúng builder và không prune khi build đang chạy. Có thể cần **dedicated build workers** hoặc cache store riêng.

### 17.6 `df -i` 100% nhưng `df -h` còn nhiều GB

**Giả thuyết:** hàng triệu file nhỏ trong cache/workspace, mail queues, uploads metadata hoặc ứng dụng ghi mỗi event thành một file. Dùng `du` theo hướng khoanh vùng và công cụ inode/file count thích hợp trong một path được phê duyệt. Không xóa bừa files database storage hoặc Docker internals.

### 17.7 `du` đã giảm nhưng `df` chưa giảm

**Giả thuyết:** deleted-open files, filesystem snapshots, metadata/reserved blocks. Dùng `sudo lsof +L1` và filesystem-specific tools; graceful restart đúng process sau khi hiểu tác động. Không khởi động lại toàn Docker Engine bừa vì có thể gây downtime nhiều services.

## 18. Bảng lỗi thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xác minh | Hướng xử lý |
| --- | --- | --- | --- |
| `no space left on device` khi `docker build` | Docker data-root/cache đầy | `df` đúng mount, `docker system df -v`, `buildx du` | Retention cache có owner, mở rộng disk |
| `docker pull` fail gần 100% | Không đủ chỗ giải nén layers | `df`, image store, shared layers | Dọn images đã phê duyệt hoặc cấp thêm dung lượng |
| `docker logs` rất lớn | Log storm, không rotation | LogConfig/LogPath và host usage | Sửa nguyên nhân, rotate/retain theo policy |
| Container SIZE nhỏ nhưng host đầy | Volumes, logs hoặc host data | `docker ps --size` + `du` + mounts | Dọn đúng nguồn, không chỉ xóa container |
| `docker system df` thấp hơn `df` nhiều | Bind mounts, journald, deleted-open files | `du`, `lsof +L1`, host paths | Điều tra ngoài Docker inventory |
| DB không ghi được WAL | Datadir volume đầy, replication retention | DB metrics + volume mount + `df` | Mở rộng space, DB-aware retention/backup |
| `docker volume prune` định xóa DB cũ | DB đã dừng, volume unused | Volume owner/backup catalog | **Không prune**, archive/giữ theo policy |
| `docker image prune -a` giải phóng rất ít | Shared layers, images đang referenced | `docker system df -v` | Không kỳ vọng reclaim bằng tổng SIZE |
| Xóa image tag nhưng disk không giảm | Layer vẫn được reference/cache giữ | Image/container/cache inventory | Review references; không xóa backend files |
| `docker compose restart` không giảm log size | Restart không đổi logging config/retention hiện có | `docker inspect LogConfig` | Recreate có kiểm soát và áp driver config |
| Log driver `journald` dùng nhiều disk | Host journal retention | `journalctl --disk-usage` | Điều chỉnh journald policy, giữ audit |
| `docker info` báo root khác dự đoán | data-root custom, rootless, Desktop | `DockerRootDir`, Engine context | Điều tra đúng host/path |
| Mac/Windows có disk image lớn | Desktop VM disk allocation | Docker Desktop resource settings | Dùng cleanup chính thức và backup trước |
| `df` còn chỗ nhưng tạo file lỗi | Hết inodes/quota | `df -iP`, quota tools | Xác định tiny-file producer và fix |
| Cleanup xong vài phút lại đầy | Nguồn ghi chưa được sửa | Growth rate, logs, DB/CI metrics | Xử lý log storm/retention/capacity |
| `du` thấp, `df` vẫn đầy | Unlinked open file/snapshot | `lsof +L1`, filesystem tools | Graceful close/restart đúng process |
| Dữ liệu mất sau `docker container prune` | Writable layer của stopped container | Backup/owner/version history | Khôi phục từ backup nếu có; cải thiện persistence |
| `rm -rf overlay2` làm Docker lỗi | Sửa metadata storage driver ngoài Engine | Engine logs/storage health | Dừng thao tác, dùng runbook vendor/recovery |
| Prune cache làm build chậm hàng giờ | Cache của nhiều teams bị xóa | Builder owner/job history | Cache retention và dedicated builder |
| Disk đầy do core dumps | Process crash tạo file lớn | Host/volume `du`, app crash logs | Fix crash, giới hạn dump theo policy |
| `docker compose down -v` mất DB | Lệnh xóa volumes của project | Backup/runbook | Không dùng cho incident cleanup, restore dữ liệu |
| Docker trên remote host đầy, laptop còn chỗ | CLI/Engine host khác nhau | `docker context show`, daemon name | Chạy host diagnostics trên daemon host |
| Image scan/registry artifacts lớn nhưng host Docker nhỏ | Artifacts lưu ngoài Engine | Registry/CI storage metrics | Dọn theo registry lifecycle và policy |
| Host space giảm bất thường sau backup | Backup archive lưu cùng filesystem | `du` thư mục backup + schedule | Chuyển backup offsite, lifecycle/retention |
| Dọn logs xong không còn forensic trail | Không giữ audit/central logs | Incident logging policy | Bảo vệ logs, thay rotation có phê duyệt |

### 18.1 Đừng nhầm nguyên nhân gốc với triệu chứng

Ví dụ một database đầy vì replication slot giữ WAL:

- **Triệu chứng:** filesystem chứa PGDATA đầy.
- **Đối tượng lớn:** WAL files trong volume database.
- **Nguyên nhân gốc:** consumer/replica không nhận hoặc slot retention sai, tùy DB.
- **Hành động sai:** `rm -rf pg_wal/*`.
- **Hành động đúng:** điều tra replication/backup theo công cụ DB, giữ recovery chain, khắc phục consumer/retention, có thể tăng disk tạm, xác minh lại DB.

Tương tự với log storm: xóa log mà giữ exception loop chỉ trì hoãn sự cố.

## 19. Ngăn tái diễn bằng thiết kế và giám sát

### 19.1 Chỉ số cần theo dõi

| Chỉ số | Ý nghĩa | Hướng cảnh báo |
| --- | --- | --- |
| Filesystem used/available bytes | Dung lượng thực trên mount | Cảnh báo sớm theo % và bytes còn lại |
| Filesystem free inodes | Khả năng tạo file mới | Cảnh báo inode gần cạn |
| Disk growth rate | Tốc độ tiêu thụ chỗ | Dự báo thời gian tới ngưỡng |
| Docker image/cache usage | Build artifacts và layers | Phát hiện CI cache tăng liên tục |
| Container writable size | App ghi dữ liệu ngoài mounts | Alert với service dự kiến stateless |
| Container log bytes/rate | Log storm hoặc retention lỗi | Giới hạn throughput và rotate |
| Volume size theo owner | DB/uploads/backup tăng trưởng | Capacity planning và data policies |
| DB WAL/binlog metrics | Replication/backups/retention | Cảnh báo vượt mức thông thường |
| Backup job success + restore drill | Khả năng phục hồi khi cleanup lỗi | Không chỉ theo dõi có file backup |
| Host/Engine context inventory | Đúng đối tượng quản lý | Tránh dọn nhầm environment |

### 19.2 Đặt ngưỡng có xét tốc độ tăng

Một ngưỡng **80% cảnh báo, 90% nghiêm trọng** thường được nhắc như ví dụ, nhưng **không đủ cho mọi filesystem**. Một ổ 1 TB còn 100 GB có thể dư cho nhiều ngày, trong khi ổ 20 GB còn 2 GB có thể hết trong vài phút với log storm.

Nên kết hợp:

- **% used** và **available bytes tuyệt đối**.
- **Growth rate** dự báo time-to-full.
- Inode usage và quota.
- Tải công việc sắp tới: backup, image pull/build, DB WAL, index/migration.
- SLO của database và khả năng mở rộng capacity.
- Ngưỡng khác nhau cho host production, CI builder và máy dev.

### 19.3 Chính sách dung lượng theo lớp

- **Images:** dùng immutable release tags/digests, retention theo rollback window.
- **BuildKit cache:** quota/TTL theo builder và owner, không prune chung tùy tiện.
- **Logs:** structured logging, giới hạn độ chi tiết, rotation, central collection và retention.
- **Volumes:** inventory, data lifecycle, backups, cảnh báo tăng trưởng, tránh anonymous state.
- **Databases:** WAL/binlog monitoring, backup/replication health và capacity headroom.
- **Bind mounts:** rõ owner và filesystem, retention/archiving hợp lệ.
- **CI workspaces:** dọn artifact tạm theo job lifecycle với hạn mức.
- **Host:** journald quota, filesystem health, snapshots và offsite backups.

### 19.4 Kiểm soát bảo mật khi điều tra

Thông tin `docker inspect` đầy đủ có thể chứa environment credentials, host mount paths và command arguments. `docker logs` có thể chứa token hoặc dữ liệu người dùng. Không đưa raw output lên issue/chat công khai.

Với từng lệnh, chỉ in **các trường được phép**; người vận hành phải có quyền phù hợp để xem volumes/logs. Không cấp Docker Engine socket rộng rãi cho một công cụ monitoring tự viết nếu chỉ cần metrics đọc-only từ exporter được phê duyệt.

### 19.5 Bảo toàn khả năng khôi phục

Trước cleanup lớn:

1. Xác minh backup hiện có và restore được.
2. Ghi image digests/manifest versions cho release/rollback.
3. Định danh named/external volumes và dữ liệu cần giữ.
4. Ghi incident timeline và trạng thái filesystem.
5. Thực hiện thay đổi theo từng bước nhỏ.
6. Đo lại sau mỗi bước thay vì xóa hàng loạt.
7. Theo dõi mức dung lượng tăng lại và hoàn tất root-cause fix.

## 20. Checklist thao tác thực tế

### Trước khi điều tra sâu

- [ ] Xác nhận host/Engine context, rootless/Desktop/remote khác nhau.
- [ ] Xác định filesystem bị đầy bằng `df -hP` và inode bằng `df -iP`.
- [ ] Có incident owner, mức nghiêm trọng và đánh giá tình trạng database.
- [ ] Không tự chạy `docker system prune -a --volumes`.
- [ ] Không tự xóa thư mục `overlay2`, `containerd`, `volumes` hay database WAL.
- [ ] Không làm mất logs/audit của incident đang điều tra.
- [ ] Biết data-root thực từ `docker info`.
- [ ] Có đủ quyền để quan sát nhưng không vượt quyền sản xuất.

### Khi định vị đối tượng

- [ ] Đã đọc `docker system df -v` mà không cộng trùng shared layers.
- [ ] Đã xem container writable sizes nhưng không nhầm với volumes/logs.
- [ ] Đã kiểm tra named volumes, anonymous/external volumes và bind mount host paths.
- [ ] Đã xác minh logging driver và cấu hình rotation.
- [ ] Đã kiểm tra BuildKit builders/cache nếu là build/CI host.
- [ ] Đã đối chiếu host `du`, journald, deleted-open files và snapshots/quota.
- [ ] Đã xác định owner và vòng đời dữ liệu của những đối tượng lớn.
- [ ] Nếu là DB, đã dùng công cụ hiểu DB chứ không xóa data files thủ công.
- [ ] Không suy ra `Reclaimable` là danh sách xóa an toàn.
- [ ] Có danh sách object IDs/names cụ thể trước thao tác.

### Sau khắc phục

- [ ] Đã thực hiện hành động có phạm vi hẹp nhất và được duyệt.
- [ ] Đã đo `df` và inodes trước/sau, ghi bytes thực thu hồi.
- [ ] Docker/Compose app vẫn healthy và có thể ghi vào storage.
- [ ] Database/WAL/replication/backup hoạt động bình thường.
- [ ] Named volumes/uploads và rollback images cần thiết vẫn còn.
- [ ] Log rotation/cache retention được cập nhật đúng container/builder.
- [ ] Không có nguồn ghi tiếp tục tăng bất thường.
- [ ] Có alerting theo bytes, inodes và tốc độ tăng disk.
- [ ] Incident record chứa nguyên nhân gốc, không chỉ lệnh đã chạy.
- [ ] Có kế hoạch capacity và restore drill phù hợp.

## 21. Câu hỏi tự kiểm tra

1. **Lỗi `no space left on device` có luôn nghĩa root filesystem hết GB không?** Không. Có thể do inode, quota, mount khác hoặc storage backend.
2. **`df -h` và `df -i` khác nhau ở đâu?** Một lệnh đo dung lượng blocks, một lệnh đo số inode.
3. **Đầu tiên cần xác nhận điều gì khi Docker host đầy?** Đúng Docker Engine/host và filesystem chứa path lỗi.
4. **`docker info --format '{{.DockerRootDir}}'` cho biết gì?** Data-root của Docker daemon theo cấu hình.
5. **DockerRootDir có chắc nằm trên máy CLI không?** Không nếu Engine remote/Desktop VM.
6. **`docker system df -v` dùng để làm gì?** Quan sát images, containers, local volumes, build cache và thông tin chi tiết theo Engine.
7. **Vì sao không cộng kích thước tất cả images?** Layers có thể được chia sẻ và bị tính trùng.
8. **`Reclaimable` có nghĩa mọi dữ liệu đó có thể xóa an toàn không?** Không. Nó là tiêu chí Docker, không chứa chính sách nghiệp vụ/backup.
9. **`docker ps --size` có bao gồm named volumes không?** Không như phần writable layer SIZE.
10. **Container writable layer tăng có thể báo điều gì?** Ứng dụng ghi files/cache/logs ngoài mounts hoặc tạo artifacts tạm không được dọn.
11. **`docker diff` cho biết gì?** Paths được thêm, thay đổi hoặc xóa trong writable layer theo khả năng công cụ.
12. **Có nên xóa trực tiếp `/var/lib/docker/overlay2` không?** Không. Đó là storage internals do Engine quản lý.
13. **Named volume không được container mount có chắc là rác không?** Không. Có thể chứa dữ liệu stateful/backup/rollback.
14. **Bind mount ở Engine remote thuộc filesystem nào?** Filesystem host phía Docker daemon.
15. **Vì sao `docker system df` có thể nhỏ hơn `df` rất nhiều?** Vì host logs, bind mounts, deleted-open files, snapshots hoặc nguồn khác.
16. **`sudo lsof +L1` giúp tìm điều gì?** Files đã unlink nhưng còn được process mở.
17. **Nếu `du` giảm mà `df` không giảm, có nên tiếp tục xóa files tùy tiện không?** Không. Kiểm tra FD mở và snapshots.
18. **Lệnh nào giúp xem logging driver container?** `docker inspect --format '{{.HostConfig.LogConfig.Type}}'` với container ID.
19. **Tại sao không `rm` file `*-json.log` đang được daemon quản lý?** Có thể can thiệp state logging và mất bằng chứng/khả năng đọc logs.
20. **Sửa `daemon.json` có đổi logging driver của container đang chạy không?** Không tự đổi; thường cần recreate container với cấu hình mới.
21. **`docker compose restart` có áp chính sách logging mới của YAML không?** Không nên giả định; cần recreate đúng cách.
22. **BuildKit cache có thể lớn khi không có container chạy không?** Có. Build jobs tạo nhiều cache records/layers.
23. **`docker buildx du` được dùng để làm gì?** Xem disk usage của builder cache theo công cụ/driver hỗ trợ.
24. **Vì sao không prune cache của builder dùng chung mà không hỏi owner?** Có thể ảnh hưởng release builds/offline workflows của nhóm khác.
25. **`docker image prune -a` khác `docker image prune` thế nào?** `-a` mở rộng nhóm images không được containers sử dụng, không chỉ dangling.
26. **`docker volume prune` có an toàn hơn xóa volume theo owner không?** Không. Volume unused vẫn có thể chứa dữ liệu cần giữ.
27. **Vì sao không xóa PostgreSQL WAL để lấy chỗ?** WAL cần cho crash recovery/replication/PITR; xóa thủ công có thể làm DB hỏng.
28. **Tại sao cần xử lý nguồn phát log thay vì chỉ dọn log?** Nếu không, disk sẽ nhanh chóng đầy lại.
29. **`docker system prune -a --volumes` có phải bước đầu tiên nên làm khi disk đầy không?** Không, lệnh có phạm vi rất rộng và có nguy cơ mất dữ liệu.
30. **Đầy inode có thể xuất hiện khi tổng byte usage thấp không?** Có, đặc biệt khi có quá nhiều file nhỏ.
31. **Một file lớn đã xóa có giải phóng blocks ngay khi process còn giữ FD không?** Thường chưa; phải đóng FD theo cơ chế OS.
32. **Docker Desktop VM disk image có giống một directory `/var/lib/docker` trên máy host không?** Không; quản lý disk image/VM riêng theo nền tảng.
33. **Lab A cố làm đầy disk không?** Không; chỉ ghi khoảng 2 MiB dữ liệu giả và năm dòng log.
34. **Vì sao Lab A giữ volume sau `docker compose down`?** Để chứng minh lifecycle volume độc lập và tránh xóa dữ liệu vô ý.
35. **Lab B chứng minh điều gì về images?** Hai image variants có thể chia sẻ base layers/cache; tổng SIZE không bằng bytes sẽ thu hồi khi xóa tags.
36. **Khi cleanup xong, tiêu chí thành công là gì?** Disk/inodes còn ổn định, service/DB healthy, state và backup vẫn an toàn, nguồn tăng trưởng đã được sửa.
37. **Vì sao cần alert theo growth rate thay vì chỉ theo % used?** Disk có thể từ mức an toàn sang đầy rất nhanh nếu logs/builds tăng đột biến.
38. **Có nên đăng raw `docker inspect` lên ticket công khai không?** Không, có thể chứa credentials và thông tin nội bộ.
39. **Giải pháp lâu dài cho host thiếu disk là gì?** Inventory chính xác, policy retention/quota/log rotation, capacity planning, alerts và backup/restore đã thử.
40. **Thông điệp quan trọng nhất của bài?** **Định vị filesystem và owner trước; xóa theo dữ liệu có thể tái tạo/được duyệt, không dọn toàn Engine theo phản xạ.**

**Ghi nhớ:** Khi Docker host báo hết đĩa, hãy **xác định đúng filesystem và loại tài nguyên trước khi xóa**. Dùng `df -hP`/`df -iP` để nhận diện blocks/inodes, `docker info` để tìm daemon data-root, `docker system df -v` để phân loại image/container/volume/cache, rồi kết hợp `docker ps --size`, `docker volume inspect`, `docker inspect`, `du`, `journalctl` và `lsof +L1` theo tình huống. **Logs và build cache khác dữ liệu database/uploads**: có thể dọn theo retention/owner nhưng không được xóa volume/WAL/overlay2 tùy tiện. Kết thúc sự cố chỉ khi **dung lượng ổn định, ứng dụng và dữ liệu vẫn an toàn, nguồn tăng trưởng đã được khắc phục**, đồng thời có monitoring, backup và runbook để tránh tái diễn.

