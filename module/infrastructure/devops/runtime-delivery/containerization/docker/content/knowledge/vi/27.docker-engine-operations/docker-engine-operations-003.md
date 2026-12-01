# Nơi Docker lưu dữ liệu và ranh giới với đường dẫn trong container

## Mục tiêu và bối cảnh

Trong chương **Vận hành Docker Engine** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, một ứng dụng đã được đóng gói thành Docker image có thể chạy trong container, dùng network, mount volume và được điều phối bằng Docker Compose. Nhưng khi vận hành, chúng ta còn phải trả lời những câu hỏi rất thực tế:

- Image tải về, lớp ghi của container, logs, named volumes và build cache thực sự nằm ở đâu trên **Docker daemon host**?
- Vì sao `docker exec` nhìn thấy `/app/data` mà trên host không nhất thiết có thư mục `/app/data`?
- Khi khai báo `./data:/app/data`, `./data` được giải quyết ở máy nào, còn `/app/data` là đường dẫn thuộc namespace nào?
- `docker info` báo `Docker Root Dir: /var/lib/docker` có nghĩa **mọi bytes** của Docker đều nằm tại đó không?
- Vì sao xóa rồi tạo lại container có thể làm mất file ở writable layer nhưng named volume vẫn giữ dữ liệu?
- Làm sao xác định storage backend, vị trí volume, nguyên nhân đầy đĩa hoặc dữ liệu “biến mất” **mà không tự sửa/xóa các thư mục nội bộ của Docker**?

Tài liệu này tập trung vào **ranh giới giữa đường dẫn host, Docker Engine và góc nhìn filesystem của container**, đồng thời bổ sung các khác biệt thực tế giữa Linux rootful/rootless, Docker Desktop, remote Docker daemon và Docker Engine dùng containerd image store.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt **Docker client**, **Docker daemon host**, **data-root**, **containerd root**, **container filesystem path** và **mount source/target**.
2. Dùng `docker context show`, `docker info`, `docker system df -v`, `docker inspect` và `docker volume inspect` để quan sát nơi Docker quản lý dữ liệu.
3. Giải thích image layers, container writable layer, copy-on-write, storage driver hoặc containerd snapshotter và filesystem hợp nhất.
4. Biết trên Linux rootful thường gặp `/var/lib/docker`; rootless và Docker Desktop dùng mô hình lưu trữ khác; Windows containers có vị trí mặc định riêng.
5. Hiểu khác biệt Docker Engine 29 trở đi: **containerd image store** trên một cài đặt mới có thể lưu image contents/snapshots dưới `/var/lib/containerd` thay vì toàn bộ trong Docker `data-root`.
6. Phân biệt named volume, anonymous volume, bind mount và tmpfs; đọc được `.Mounts` của container và volume `Mountpoint`.
7. Chứng minh trên môi trường lab rằng file trong writable layer, named volume và bind mount có **vòng đời khác nhau**.
8. Nhận biết bind mount che dữ liệu sẵn trong image và phân biệt `source` trên host với `target` trong container.
9. Điều tra disk pressure do image layers, stopped containers, volumes, BuildKit caches, container logs hoặc containerd data **không dùng `rm -rf` với thư mục Docker nội bộ**.
10. Đánh giá phương án di chuyển `data-root`, backup/restore, giới hạn quyền, logging rotation và bảo vệ dữ liệu có trạng thái.

> **Nguyên tắc đầu tiên:** Container path như `/app/data` là **đường dẫn trong filesystem mà container nhìn thấy**. Nó không phải địa chỉ tuyệt đối trên host. Cần xác định **cái gì được mount vào đó**, **daemon nào thực hiện mount**, và **dữ liệu thuộc vòng đời nào** trước khi kết luận nơi lưu hoặc có thể xóa.

## 1. Ba góc nhìn đường dẫn: client, daemon host và container

Một Docker CLI có thể chạy trên laptop, còn Docker daemon (`dockerd`) chạy trên một Linux server khác. Container chạy trên daemon host, không nhất thiết trên client host. Vì thế “đường dẫn hiện tại” không có cùng nghĩa tại ba nơi.

```mermaid
flowchart LR
    CLIENT["Docker CLI / Compose<br/>laptop hoặc CI runner"] -->|"Docker Engine API<br/>context / SSH / TLS / socket"| DAEMON["Docker daemon host<br/>Docker data-root / containerd root"]
    DAEMON --> STORE["Image contents + snapshots<br/>volume metadata + logs"]
    DAEMON --> RUN["Container filesystem view"]
    HOST["Path trên daemon host<br/>/srv/app-data"] -->|"bind mount: source"| RUN
    VOL["Docker named volume<br/>mountpoint do driver quản lý"] -->|"volume mount"| RUN
    RUN --> TARGET["Target path trong container<br/>/app/data"]
```

### 1.1. Một đường dẫn nhưng có thể thuộc bốn không gian khác nhau

| Ký hiệu | Ví dụ | Ai sử dụng? | Điều quan trọng |
| --- | --- | --- | --- |
| **Client working directory** | `~/project` khi gọi Compose trên laptop | Shell/Compose CLI | Có thể được dùng để giải quyết relative path khi tạo Compose model |
| **Docker daemon data-root** | `/var/lib/docker` trên Linux rootful mặc định | Docker daemon | Nơi quản lý volumes, metadata và một phần image/container data tùy backend |
| **Daemon host bind source** | `/srv/app-data` | Docker daemon host | File/directory thật được gắn vào container |
| **Container destination** | `/app/data` | Process trong container | Target trong mount namespace; không nói gì về absolute host path |
| **Volume Mountpoint** | `/var/lib/docker/volumes/demo_data/_data` trong một setup local | Docker volume driver/daemon | Metadata chỉ ra storage được quản lý; không phải path để ứng dụng tự thao tác trực tiếp |

Giả sử:

```bash
# Cú pháp minh họa trên một Linux daemon có source đã được chuẩn bị.
docker run --mount \
  type=bind,source=/srv/app-data,target=/app/data \
  example/app:1.0
```

Ở đây `source=/srv/app-data` là **đường dẫn daemon host**, `target=/app/data` là **đường dẫn container**. Image `example/app:1.0` chỉ là placeholder, không cần chạy nguyên văn. Nếu Docker CLI điều khiển daemon từ xa, Docker **không tự chuyển file** từ `/srv/app-data` trên laptop sang server.

### 1.2. `localhost`, `pwd` và `/` không luôn thuộc cùng host

Trong Linux container, `/` là filesystem root **nhìn từ mount namespace của process**. Nó không mặc nhiên tương đương `/` của host. Tương tự, `127.0.0.1` trong container là loopback network namespace của container (trừ khi dùng network mode khác).

Một lệnh `pwd` chạy **trong container** hiển thị container path; `pwd` chạy **trên host** hiển thị host working directory. Cả hai cùng hiển thị `/app` vẫn **không chứng minh** chúng là một directory vật lý. Phải đối chiếu `docker inspect .Mounts` hoặc mount metadata.

### 1.3. `DockerRootDir` thuộc daemon hiện đang được chọn

```bash
docker context show
docker version
docker info --format '{{.DockerRootDir}}'
```

Những lệnh trên có mục đích quan sát; **không** thay đổi container. Nhưng nếu context trỏ tới daemon remote, Docker Root Dir được trả về là của **daemon remote**. Trường này **không nhất thiết** là một directory trên máy chạy CLI.

`DockerRootDir` giúp xác định cấu hình root Docker daemon; ở các backend mới, một phần image data nằm dưới **containerd root riêng**. Không suy ra “`DockerRootDir=/mnt/docker` ⇒ mọi bytes của image đều ở `/mnt/docker`”.

## 2. Docker Engine mặc định lưu dữ liệu ở đâu?

Docker Engine có nhiều mô hình cài đặt. **Không có một đường dẫn tuyệt đối duy nhất áp dụng cho mọi OS, mọi version và mọi daemon context.**

### 2.1. Bảng định vị theo môi trường

| Môi trường | Ví dụ nơi lưu mặc định | Cần kiểm tra thêm |
| --- | --- | --- |
| Linux, Docker daemon **rootful** | `/var/lib/docker` | `data-root`, Docker Engine version, classic storage driver vs containerd image store |
| Linux, Docker daemon **rootless** | `~/.local/share/docker` | `$XDG_DATA_HOME`, user identity, rootless context, daemon config |
| Windows Server với Windows containers | `C:\\ProgramData\\docker` | Windows daemon config, storage driver `windowsfilter`, Windows path semantics |
| Docker Desktop macOS | Linux engine storage trong **VM disk image** | Docker Desktop Settings → Resources → Advanced → Disk image location |
| Docker Desktop Windows/WSL2, Hyper-V hoặc VMM khác | Linux engine storage trong disk image/VM của backend đang chọn | Backend/VMM, disk image location, file sharing, WSL distribution |
| Docker Desktop Linux | Docker Desktop VM riêng thay vì mặc nhiên dùng `/var/lib/docker` của host Linux | `desktop-linux` context, Docker Desktop disk image |
| Remote Docker context qua SSH/TCP | Theo OS/config của **remote daemon host** | Không lấy location của local client làm source |

Giá trị là **mặc định hoặc ví dụ thường gặp**, không phải lời khẳng định một installation cụ thể luôn có đường dẫn đó. Với Docker Desktop, đường dẫn bên trong VM không nhất thiết xuất hiện thành thư mục host có thể duyệt. Nên quản trị Docker Desktop disk image bằng **giao diện/công cụ được hỗ trợ**, không di chuyển trực tiếp file image khi Desktop đang chạy.

### 2.2. Docker `data-root`: Docker daemon quản lý gì?

Trên Linux rootful, Docker daemon thường dùng `/var/lib/docker` làm **daemon data directory**. Cấu hình tùy biến qua `data-root` trong Docker daemon configuration:

```json
{
  "data-root": "/mnt/docker-data"
}
```

**Đây là đoạn cấu hình minh họa, không phải lệnh cần áp dụng trong bài lab.** Thay đổi `data-root` trên daemon có dữ liệu thật cần quy trình backup/migration, quyền filesystem, dừng daemon và kiểm tra compatibility. **Không tự chỉnh `daemon.json` production chỉ để thấy dữ liệu đổi chỗ.**

`data-root` không phải biến môi trường app, không phải `WORKDIR` của Dockerfile và không phải top-level `volumes:` trong Compose. Nó là một **tùy chọn daemon**, thường ảnh hưởng nhiều projects trên cùng Engine.

### 2.3. Docker Engine 29+: containerd image store tạo một vùng lưu riêng

Từ Docker Engine **29.0**, các **cài đặt mới** mặc định dùng **containerd image store**. Theo Docker Docs, tại môi trường Linux rootful tiêu chuẩn:

- Docker daemon metadata/volumes/configuration tiếp tục có khu vực lưu dưới `/var/lib/docker` trừ khi đổi `data-root`.
- Image contents và container snapshots được containerd quản lý, mặc định dưới **`/var/lib/containerd`** với cấu hình containerd tương ứng.
- Một host **nâng cấp từ Docker Engine cũ** có thể vẫn dùng legacy `overlay2` graph driver; không thể suy backend chỉ từ số phiên bản Engine.
- Việc dùng `userns-remap` có giới hạn tương thích với containerd image store theo tài liệu hiện hành.

```mermaid
flowchart TB
    ENGINE["Docker Engine trên Linux"]
    ENGINE --> ROOT["Docker data-root<br/>/var/lib/docker mặc định"]
    ENGINE --> MODE{"Image storage backend?"}
    MODE -- "Classic overlay2" --> CLASSIC["Image layers + writable layers<br/>thường trong Docker data-root"]
    MODE -- "containerd image store" --> CTRD["Image contents + snapshots<br/>containerd root, ví dụ /var/lib/containerd"]
    ROOT --> VOL["Volumes + daemon-managed metadata"]
    ROOT --> LOG["Container metadata và logs<br/>tùy log driver"]
```

**Hệ quả vận hành:** `data-root: "/mnt/docker-data"` **không tự di chuyển** image data đã lưu trong containerd root. Nếu root partition của host còn chứa `/var/lib/containerd`, ổ đĩa đó vẫn có thể đầy dù `/mnt/docker-data` còn trống. Cần xác minh Docker backend và kế hoạch cấu hình **containerd storage root** riêng.

Một ví dụ cấu hình containerd từ Docker Docs (chỉ để hiểu khái niệm):

```toml
# /etc/containerd/config.toml — minh họa, KHÔNG tự áp dụng.
version = 2
root = "/mnt/containerd-data"
```

Không sao chép cấu hình này vào runtime đang chạy nếu chưa có hướng dẫn cho **chính xác Docker/containerd version, mode quản lý containerd, downtime và rollback**. Nhiều môi trường dùng containerd do package/systemd hoặc Docker quản lý, nên cấu hình/điểm tích hợp có thể khác.

### 2.4. Kiểm tra backend thực tế thay vì đoán theo thư mục

```bash
docker version
docker info --format 'DockerRootDir={{.DockerRootDir}}'
docker info --format 'Driver={{.Driver}}'
docker info --format 'DriverStatus={{json .DriverStatus}}'
docker info --format 'LoggingDriver={{.LoggingDriver}}'
```

Trên containerd image store, `DriverStatus` có thể cho thấy giá trị dạng `driver-type io.containerd.snapshotter.v1`; với classic storage driver, output có cấu trúc khác. Hãy quan sát **Docker info thực tế** và tham chiếu tài liệu storage backend tương ứng; không dựa vào việc tìm thư mục `overlay2` để xác nhận daemon đang sử dụng nó.

### 2.5. Rootless Docker: Docker data-root theo danh tính user

Rootless Docker vận hành daemon và containers dưới quyền một user không phải root trên host. Theo tài liệu rootless, data directory thường ở `~/.local/share/docker`, daemon configuration thường trong `~/.config/docker`, socket thường ở `$XDG_RUNTIME_DIR/docker.sock`. Đây là **ba loại path khác nhau**.

```text
~/.local/share/docker              data directory của rootless daemon (mặc định)
~/.config/docker/daemon.json       daemon config thường dùng cho rootless
$XDG_RUNTIME_DIR/docker.sock       Unix API socket endpoint (không phải data dir)
~/.docker/                         Docker CLIENT config/contexts/credentials (không phải daemon data dir)
```

Các đường dẫn có thể chịu ảnh hưởng cấu hình XDG, `data-root` và context. **Không** thấy socket `/var/run/docker.sock` là bằng chứng Docker không tồn tại; có thể CLI đang dùng rootless socket hoặc remote context.

## 3. Những loại dữ liệu Docker quản lý: không phải tất cả có cùng lifecycle

Để trả lời “Docker chiếm bao nhiêu đĩa?”, cần phân loại đối tượng trước. Image layers, container writable layers, logs, named volumes và build cache có mức chia sẻ, cách tính dung lượng và chính sách xóa khác nhau.

| Loại dữ liệu | Ai tạo và sử dụng? | Nơi lưu/nguồn tùy backend | Điều gì xảy ra khi xóa container? |
| --- | --- | --- | --- |
| Image manifests/config/content layers | Registry pull, build, Docker Engine | Classic Docker graphdriver hoặc containerd image store | Image độc lập có thể vẫn còn để container khác dùng |
| Container snapshots/writable layer | Container process thay đổi filesystem ngoài mounts | Classic storage driver hoặc containerd snapshotter | **Bị loại cùng container** |
| Container metadata | Docker daemon: state, mount config, networking, restart policies | Daemon data directory | Metadata của container bị xóa cùng container |
| Container stdout/stderr logs | Logging driver, collector | Docker-managed log files, journald, remote logging hoặc driver/plugin khác | Phụ thuộc driver/retention; không coi file log là business data cần giữ tự động |
| Named volumes | Container/service được cấp volume | Volume driver quản lý storage, local volume thường trên daemon host | **Thường còn**, cho đến khi volume được xóa theo chính sách |
| Anonymous volumes | Image `VOLUME`, `docker run -v /path`, Compose mounts không đặt source | Volume driver quản lý, tên do Docker sinh | Có thể còn nhưng **dễ bị bỏ quên/khó tái gắn** hoặc bị xóa theo options phù hợp |
| Bind mounts | Operator chỉ định host file/directory | **Ngoài hoặc trong** data-root tùy host path thực | Dữ liệu ở host source thường vẫn còn, lifecycle riêng |
| tmpfs mounts | Runtime tạo filesystem tạm | RAM của host/VM và cơ chế memory/swap theo môi trường | Không persist khi container dừng |
| Build cache | BuildKit/buildx giữ stages, layers, cache metadata | Backend/builder driver và builder instance | Không nhất thiết mất khi xóa container ứng dụng |
| Registry data | Container registry server hoặc remote provider | Storage của registry, không phải máy client pull image | Không liên quan trực tiếp đến container local |

### 3.1. Image không phải thư mục ứng dụng đã giải nén có tên cố định

Một Docker image có metadata về root filesystem, layers, entrypoint, environment và các thông tin khác. Nhiều images chia sẻ read-only layers; layer có thể được nén trong content store và được unpack vào snapshot/graph driver data cho container sử dụng.

```mermaid
flowchart TB
    I1["Image A"] --> BASE["Shared read-only base layers"]
    I2["Image B"] --> BASE
    I1 --> APP1["App A layers"]
    I2 --> APP2["App B layers"]
    BASE --> C1["Container A: writable snapshot"]
    APP1 --> C1
    BASE --> C2["Container B: writable snapshot"]
    APP2 --> C2
```

Do cơ chế layer sharing và metadata, không nên lấy tổng cột `SIZE` của `docker images` làm số bytes **duy nhất** trên đĩa bằng cách cộng thẳng. Có thể có shared layers, unpacked snapshots, content blobs, cache, log files và metadata khác.

### 3.2. `docker image inspect` khác `docker container inspect`

```bash
# Chỉ quan sát. Thay bằng image/container của bạn.
docker image inspect IMAGE_NAME_OR_ID
docker container inspect CONTAINER_NAME_OR_ID
```

Image inspect cho biết metadata của artifact; container inspect cung cấp runtime-specific data như mounts, network, state và (tùy storage backend) graph driver metadata. Cả hai không có nghĩa Docker hỗ trợ bạn tự sửa trực tiếp file content trong data-root.

Để xem một phần metadata hữu ích mà tránh dump mọi environment variables:

```bash
docker image inspect IMAGE_NAME_OR_ID \
  --format 'ImageId={{.Id}}'

docker container inspect CONTAINER_NAME_OR_ID \
  --format 'Image={{.Image}} State={{.State.Status}}'
```

`IMAGE_NAME_OR_ID` và `CONTAINER_NAME_OR_ID` là placeholders; không nhập nguyên văn khi chưa có tên thật. `docker inspect` toàn bộ có thể lộ environment values, mount paths hoặc secrets: rà kỹ trước khi chia sẻ.

### 3.3. BuildKit cache không thuộc vòng đời một container app

Docker build có thể dùng BuildKit để lưu intermediate content, cache metadata, exported caches và builder state. `docker buildx` hỗ trợ nhiều builder drivers, ví dụ builder dùng Docker Engine hoặc builder chạy dưới dạng container riêng. Vì thế:

- `docker rm my-app` không nhất thiết xóa build cache từng dùng để tạo image.
- `docker image prune` không phải công cụ quản lý **mọi** BuildKit cache.
- `docker builder du`/`docker buildx du` hoặc các lệnh builder tương ứng (tùy CLI/builder) giúp xem cache usage; cache cleanup phải theo owner và chính sách CI.
- Cache có thể được chia sẻ giữa builds và giúp giảm thời gian build; xóa bừa cache có thể làm pipeline chậm hoặc mất artifacts chưa export.
- Cache độc lập không có nghĩa có thể tin mọi content: build secrets phải dùng cơ chế BuildKit thích hợp, không đưa mật khẩu vào layers.

Trong điều tra disk usage, phải nhận diện cả **Docker daemon** và **builder instance** đang dùng, tránh chỉ nhìn `docker system df` rồi kết luận đã đo đủ disk consumption.

### 3.4. Docker container logs có thể chiếm đĩa ngoài writable layer

Ứng dụng thường ghi stdout/stderr; Docker logging driver tiếp nhận và lưu/chuyển log. Với `json-file`, log file được daemon quản lý, không nhất thiết tính vào container writable layer. Mặc định `json-file` có thể **không tự rotate logs** nếu chưa cấu hình, dẫn đến disk pressure trên host.

```bash
docker info --format 'DaemonDefaultLogDriver={{.LoggingDriver}}'
docker container inspect CONTAINER_NAME_OR_ID \
  --format 'ContainerLogDriver={{.HostConfig.LogConfig.Type}}'
docker logs --tail 30 CONTAINER_NAME_OR_ID
```

Một logging driver như `local` có định dạng quản lý/rotation riêng; remote drivers có lifecycle/retention tại hệ thống đích. **Không đọc/chỉnh/sửa/truncate trực tiếp file logs trong Docker internal directories** khi daemon đang quản lý chúng. Điều chỉnh logging policy và rotation qua API/config được hỗ trợ, kết hợp central logging nếu cần.

Ví dụ chính sách `json-file` **mang tính minh họa**, không áp dụng mặc định:

```json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
```

Các giá trị trong `log-opts` phải là **chuỗi** theo quy tắc Docker daemon config. Thay đổi default driver/opts thường chỉ có hiệu lực đối với **containers mới được tạo** sau khi cập nhật daemon; các containers hiện tại có thể cần recreate đúng quy trình để nhận cấu hình mới.

## 4. Đường dẫn container được dựng từ nhiều lớp filesystem

Khi chạy:

```bash
docker exec CONTAINER_NAME_OR_ID ls -la /app/data
```

Bạn thấy directory `/app/data` trong **container filesystem view**. Nhưng bytes có thể đến từ:

1. Một file trong **image read-only layers**.
2. Một file được tạo/sửa trong **container writable layer**.
3. Một **named/anonymous volume** được mount vào `/app/data`.
4. Một **bind mount** lấy từ daemon host path hoặc đường file share của Docker Desktop.
5. Một **tmpfs** mount.
6. Một loại filesystem/mount ảo khác như `/proc`, `/sys`, `/dev` do runtime/kernel cung cấp.

Nếu một mount gắn vào `/app/data`, nội dung image/writable filesystem trước đó ở vị trí ấy có thể bị **che khuất**. Không thể chỉ nhìn tên path để biết lớp nào đang cung cấp dữ liệu.

### 4.1. Tư duy layered filesystem

Với classic `overlay2`, mô hình đơn giản:

```text
Container thấy /
     |
     +-- mounted path /data ------------> named volume / bind / tmpfs
     |
     +-- merged filesystem view
             |
             +-- upperdir: thay đổi riêng của container
             +-- lowerdir: nhiều image read-only layers
             +-- workdir: vùng hỗ trợ OverlayFS
```

Một lần ghi sửa file vốn ở lowerdir có thể kích hoạt **copy-up** sang upperdir trước khi sửa. Khi container bị xóa, upperdir riêng bị loại bỏ, nhưng shared image layers vẫn có thể được containers khác sử dụng.

Với **containerd image store**, snapshotters quản lý content/snapshots thay vì chỉ dùng classic graph driver; nguyên lý nhìn thấy một root filesystem được hợp nhất vẫn hữu ích, nhưng **tên và layout directory vật lý không nhất thiết trùng `/var/lib/docker/overlay2/...`**.

### 4.2. `docker container diff` hiển thị thay đổi nào?

Docker cung cấp `docker container diff` để xem một số thay đổi trong filesystem của container so với image tại những paths mà Docker theo dõi:

```bash
docker container diff CONTAINER_NAME_OR_ID
```

Các ký hiệu có thể gồm `A` (added), `C` (changed), `D` (deleted). Nhưng không coi `diff` là backup tool hoặc phương pháp kiểm toán đầy đủ data trong volumes/bind mounts/tmpfs. **Mounted data có lifecycle riêng**, không nên suy luận từ `diff` rằng một volume trống hay không bị sửa.

### 4.3. `docker ps --size` không đo tổng dữ liệu của ứng dụng

```bash
docker ps -a --size
docker system df
docker system df -v
```

`docker ps --size` mô tả dung lượng writable layer/container filesystem (và một vài thông tin virtual size theo backend), **không** cộng đầy đủ mọi bytes ở named volumes, bind mounts, logging backends, BuildKit builders và containerd artifacts trong mọi setup.

`docker system df` thống kê theo categories mà Docker Engine quản lý, có các cột `TOTAL`, `ACTIVE`, `SIZE`, `RECLAIMABLE` tùy CLI. Nó **không phải kết quả `df -h` của host** và không mặc nhiên bao gồm storage bên ngoài daemon hay dữ liệu remote logs.

### 4.4. `docker inspect .GraphDriver.Data` có thể phụ thuộc backend

Trên classic `overlay2`, `docker inspect` đôi khi hiển thị `GraphDriver.Data.LowerDir`, `UpperDir`, `MergedDir`, `WorkDir`. Các giá trị này là **chi tiết implementation**, không phải stable API cho ứng dụng đọc/ghi dữ liệu.

```bash
docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .GraphDriver}}'
```

Không nên hard-code `MergedDir` hoặc `UpperDir` trong backup scripts. Trên containerd snapshotter/backend khác, field có thể thiếu hoặc có cấu trúc khác. Lấy data thông qua **đường dẫn container được mount hoặc volume APIs/backup tools**, không sửa trực tiếp snapshot internals.

### 4.5. Linux kernel mounts và những file trông giống nằm trong image

Các đường dẫn như `/proc`, `/sys`, `/dev` thường là virtual filesystems/runtime mounts. Các files `/etc/hosts`, `/etc/hostname`, `/etc/resolv.conf` có thể được Docker quản lý và mount vào container tùy môi trường. Vì vậy:

- File xuất hiện ở path quen thuộc không chứng minh nó được `COPY` vào image.
- Sửa file do runtime quản lý có thể mất sau recreate hoặc ghi đè khi network config đổi.
- Không nên dùng image layer hoặc `docker commit` để lưu business data/runtime secrets.
- Kiểm tra mount tables/runtime config trước khi dựa vào một path làm storage bền vững.

Trong một image distroless không có shell, không thể giả định `docker exec ... mount` hoặc `ls` luôn chạy được; `docker inspect` từ host có thể phù hợp hơn và tránh cài tool debug vào production container.

## 5. Named volume: đường dẫn dữ liệu do Docker volume driver quản lý

Một **Docker volume** là một tài nguyên storage được Docker quản lý theo một tên/ID và driver. Khi container được gắn volume, ứng dụng đọc/ghi **destination path trong container**, còn driver xử lý nơi lưu và lifecycle ngoài writable layer.

### 5.1. Cấu hình volume bằng Docker CLI

Ví dụ **minh họa**:

```bash
# Trên daemon lab, không dùng tên của dự án khác.
docker volume create example_data

docker run --rm \
  --mount type=volume,source=example_data,target=/data \
  busybox:1.36 sh -c 'ls -la /data'
```

`example_data` là **volume name**. `/data` là container target. Với `local` driver trên Linux rootful mặc định, volume có thể có mountpoint giống:

```text
/var/lib/docker/volumes/example_data/_data
```

**Đây chỉ là dạng path thường gặp.** Driver không nhất thiết là `local`, daemon có thể đổi `data-root`, Docker Desktop giữ dữ liệu trong VM, và storage plugins có thể dùng remote/network backends. Ứng dụng không nên tự ghép chuỗi `/var/lib/docker/volumes/<name>/_data`.

### 5.2. `docker volume inspect` cho biết `Mountpoint`, không phải container path

```bash
docker volume ls
docker volume inspect example_data
docker volume inspect example_data --format '{{.Mountpoint}}'
docker volume inspect example_data --format 'Name={{.Name}} Driver={{.Driver}} Scope={{.Scope}}'
```

`Mountpoint` được trả về bởi **daemon/volume driver**. Nó có thể là path trên daemon Linux hoặc một mountpoint do plugin/VM quản lý, **không nhất thiết truy cập được** trên client laptop hay Windows/macOS host.

Để tìm đúng destination trong một container, dùng `docker container inspect .Mounts`, không tự suy từ `Mountpoint`:

```bash
docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .Mounts}}'
```

Một mount volume có thể cho metadata dạng minh họa:

```json
[
  {
    "Type": "volume",
    "Name": "example_data",
    "Source": "/var/lib/docker/volumes/example_data/_data",
    "Destination": "/data",
    "Driver": "local",
    "Mode": "z",
    "RW": true,
    "Propagation": ""
  }
]
```

**Đây không phải output bảo đảm đúng trên mọi hệ thống.** `Mode`, `Source`, `Driver`, `Propagation` có thể khác; ý chính là `Destination=/data` thuộc container namespace, `Source`/`Name` mô tả storage ở bên ngoài container writable layer. Không cần ghi/chmod vào `Source` bằng host commands.

### 5.3. Named volume sống ngoài vòng đời một container

Một container có thể bị xóa, image được nâng version, container ID đổi, nhưng named volume **vẫn tồn tại nếu không bị xóa**. Container mới gắn đúng volume có thể thấy dữ liệu cũ. Nếu mount đúng **một volume khác**, ứng dụng nhìn thấy dữ liệu khác; Docker không tự copy state giữa hai volumes.

Phân biệt:

```text
Container A -- /data --> named volume A
Container B -- /data --> named volume A   (cùng dữ liệu khi được phép)
Container C -- /data --> named volume B   (dữ liệu khác)
```

Trong Compose:

```yaml
name: reporting_dev

services:
  worker:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - data:/app/state

volumes:
  data: {}
```

Volume key `data` thường được Compose đặt tên Docker resource theo project, ví dụ `reporting_dev_data`. Nếu operator đổi tên project sang `reporting_ci`, volume được tạo/tra cứu theo project mới, trừ khi có `name:` hoặc `external` cụ thể. **Tên project thay đổi không tự di chuyển dữ liệu**.

### 5.4. Named volume khác anonymous volume

```bash
# -v /data chỉ yêu cầu một volume mount có target /data,
# không cung cấp tên nguồn rõ ràng.
docker run --rm -v /data busybox:1.36 sh -c 'ls -la /data'
```

Docker có thể tạo **anonymous volume** với tên/ID tự sinh cho target đó. Với những thao tác như `docker run --rm`, anonymous volumes gắn với container có thể bị xóa theo vòng đời/tùy chọn, còn named volume được giữ nếu không có lệnh xóa riêng. Các thao tác Compose recreate/down cũng có flags và behavior riêng đối với anonymous volumes.

**Không dùng anonymous volume như cơ chế backup dữ liệu production** chỉ vì đôi khi volume cũ vẫn còn sau khi container mất. Hãy đặt tên rõ, khai báo owner/lifecycle, backup và quan sát bằng Docker APIs.

### 5.5. Volume và bind mount đều có thể che dữ liệu image

Khi mount một volume rỗng vào thư mục trong container đã có file từ image, Docker có thể **populate nội dung image vào volume lần đầu** trong các điều kiện được hỗ trợ (trừ khi chọn cơ chế `volume-nocopy`). Bind mount thường **che nội dung image** bằng source host ngay lập tức mà không có cơ chế population tương tự.

Vì vậy:

- Named volume mới mount vào `/app/default-data` đôi khi xuất hiện file “mặc định” từ image.
- Bind mount một thư mục host rỗng vào cùng path có thể khiến file mặc định **không còn nhìn thấy** trong container.
- Lần chạy sau với named volume đã có dữ liệu **không có nghĩa Docker luôn ghi đè dữ liệu đó** bằng bản image mới.

Đây là nguyên nhân phổ biến của hiện tượng “file biến mất sau khi mount volume” hoặc “image mới đã thay defaults nhưng volume vẫn chứa dữ liệu cũ”.

### 5.6. Local volume không đồng nghĩa đã được sao lưu

Docker named volume `local` thường gắn với **một Docker daemon host/VM**. Nó không tự:

- Replicate sang host thứ hai.
- Có transaction-consistent snapshots cho PostgreSQL/MySQL.
- Được encrypt at rest bằng KMS.
- Có chính sách retention/point-in-time restore.
- Sống sót sau xóa nhầm volume, disk failure hoặc mất VM disk image.

Nếu là database hoặc data có giá trị, cần sử dụng backup tool phù hợp với ứng dụng/volume driver và **thử restore**, thay vì chỉ xác nhận `docker volume inspect` trả về thành công.

## 6. Bind mount: `source` thuộc host, `target` thuộc container

Với **bind mount**, Docker ánh xạ một file/directory cụ thể của **Docker daemon host** vào một path của container. Đường dẫn host source được người vận hành chọn; Docker không tự chuyển source thành `<data-root>/volumes/...` như named volume.

### 6.1. Hai cách viết

```bash
# Dạng tường minh được khuyến nghị khi cần kiểm soát source:
docker run --mount \
  type=bind,source=/srv/myapp/config,target=/etc/myapp,readonly \
  example/app:1.0

# Dạng ngắn: host-source:container-target[:options]
docker run \
  -v /srv/myapp/config:/etc/myapp:ro \
  example/app:1.0
```

Các lệnh mang tính **minh họa**, không chạy nếu host path chưa tồn tại hay image chỉ là placeholder. Tùy chọn `readonly`/`:ro` giới hạn quyền ghi **qua mount** trong container, không chứng minh source đã mã hóa, backup hay hạn chế Docker daemon API nếu source là socket.

### 6.2. Đường dẫn tuyệt đối trên host khác đường dẫn trong container

Giả sử host có:

```text
Host daemon:
/srv/app/logs/event.log

Container:
/var/log/myapp/event.log
```

Khi bind source `/srv/app/logs` vào target `/var/log/myapp`, một process trong container đọc `/var/log/myapp/event.log` nhưng host operator xem `/srv/app/logs/event.log`. **Hai đường dẫn khác nhau có thể trỏ đến cùng data**, vì mount namespace ánh xạ chúng.

Ngược lại, nếu không có mount tương ứng, file trong container `/var/log/myapp/event.log` có thể nằm ở container writable layer. **Đừng tìm một file bằng cách grep cùng tên đường dẫn trên host rồi suy rằng Docker đã mất dữ liệu.**

### 6.3. Relative bind path và Docker Compose

Compose hỗ trợ short syntax như:

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - ./site:/usr/share/nginx/html:ro
```

Ở Compose local, `./site` là host source được giải quyết theo **quy tắc Compose project directory và thứ tự các file `-f`**. Trong nhiều-file merge thông thường, relative paths dùng base directory của file Compose đầu tiên, trừ các cơ chế/tùy chọn đổi base được hỗ trợ.

Lệnh cần kiểm tra model trước khi thay đổi:

```bash
docker compose -p myproject -f compose.yaml config
```

`config` có thể hiển thị host source path đã được normalize; đó **không phải bằng chứng** host directory có file đúng, permissions hợp lệ hoặc daemon remote có thể sử dụng source.

### 6.4. Remote daemon: đường dẫn source nằm phía daemon

```text
Laptop chạy Docker CLI:
    ~/myproject
    /home/me/data

Remote Linux Docker daemon:
    /srv/app/data

Container trên remote daemon:
    /data
```

Nếu Docker CLI trên laptop yêu cầu bind mount `source=/srv/app/data,target=/data`, đường dẫn source thuộc **remote Linux daemon host**. Docker không tự đồng bộ `/home/me/data` từ laptop tới server.

Docker Desktop là **ngoại lệ có tích hợp file sharing** để cho container Linux VM mount các host paths được chia sẻ. Cơ chế này không chứng minh một remote Docker Engine thông thường hỗ trợ truyền source từ client qua mạng.

### 6.5. Bind mount có thể ghi trực tiếp vào host

Nếu bind mount được cấp write access, container process có thể tạo/xóa/chỉnh file trong host source theo quyền filesystem. Điều này có nghĩa:

- Bảo vệ mount source bằng `readonly` khi chỉ cần đọc.
- Không mount host filesystem root `/`, Docker socket, home directory chứa secrets hoặc cấu hình daemon vào ứng dụng không tin cậy.
- Không chạy process root hoặc `--privileged` chỉ để vượt quyền UID/GID của host file.
- Nếu dùng SELinux, AppArmor, user namespace/rootless, cần hiểu mount labeling và ownership tương ứng.
- Bind mount data không có cơ chế tự versioning hay backup; sự thay đổi có thể xuất hiện ngay trên host.

Một bind mount không nằm dưới Docker `data-root` **vẫn** là dữ liệu mà một container có thể thao tác. Vì vậy nếu chỉ backup `/var/lib/docker` bạn có thể **bỏ sót hoàn toàn** bind-mounted database và source files đặt ở `/srv`.

## 7. tmpfs và filesystem ảo: không phải mọi đường dẫn đều lưu trên đĩa

Docker có thể cấp **tmpfs mounts** cho container Linux để đặt dữ liệu tạm trong bộ nhớ của host/VM. Dữ liệu trên tmpfs **không persist** sau khi container dừng, dù path trông giống một directory bình thường.

```bash
# Chỉ ví dụ trên daemon LAB; không chứa dữ liệu thật.
docker run --rm \
  --tmpfs /scratch \
  busybox:1.36 sh -c \
  'printf "temporary\n" > /scratch/example.txt; cat /scratch/example.txt'
```

Đường dẫn `/scratch` trong container là target của tmpfs, **không phải** `/scratch` trên host và cũng không phải `/var/lib/docker/scratch`. Trên Linux, memory/swap/accounting và tmpfs constraints tùy kernel, cgroups/daemon settings; **không dùng tmpfs làm storage bền vững cho database**.

### 7.1. So sánh nơi dữ liệu đến từ

| Path container | Nguồn dữ liệu có thể | Có tồn tại sau container remove? |
| --- | --- | --- |
| `/app/bin/server` | Image read-only layers | Image vẫn có file, nhưng không phải trạng thái writable của container |
| `/app/runtime/cache.txt` | Writable layer (nếu không mount) | **Không**, khi xóa chính container |
| `/data/orders.db` | Named volume vào `/data` | **Thường có**, nếu volume không bị xóa |
| `/config/app.yaml` | Host bind mount vào `/config` | File host tồn tại độc lập, nếu không bị xóa/sửa |
| `/scratch/temp.bin` | tmpfs vào `/scratch` | **Không**, khi mount không còn |
| `/proc/self/status` | procfs ảo | Không phải dữ liệu ứng dụng được lưu như file trên disk |
| `/run/secrets/token` | Tùy backend: Compose file source, Swarm tmpfs, secret agent | Phụ thuộc backend, không suy từ tên path |

### 7.2. Một path tên “secrets” không chứng minh lưu trong RAM

Một Docker Compose secret được cấp từ **file host** thường đi qua read-only bind mount (trong Compose local Linux), có thể xuất hiện tại `/run/secrets/token`. Nhưng source host file vẫn có thể nằm trên disk. Trong Docker Swarm Linux, secret objects có cơ chế quản lý và in-memory task mount khác.

Do đó **container path `/run/secrets/...` không tự bảo đảm encryption at rest hay in-memory backing**. Phải biết ai cấp mount và source/storage backend.

### 7.3. Read-only root filesystem cũng không thay đổi volume lifecycle

Một container chạy `--read-only` có root filesystem read-only, nhưng vẫn có thể được cấp writable volume/tmpfs theo cấu hình:

```bash
# Pattern runtime minh họa cho app hỗ trợ rootfs read-only.
docker run --read-only \
  --mount type=volume,source=app_state,target=/var/lib/app \
  --tmpfs /tmp \
  example/app:1.0
```

`app_state` cần tồn tại hoặc được Docker tạo trong môi trường phù hợp; image placeholder không chạy nguyên văn. Ở đây rootfs read-only **không có nghĩa** `/var/lib/app` hoặc `/tmp` cũng read-only: những mount có permissions riêng. Vì vậy phải xem từng mount và quyền `RW`, không chỉ một flag container.

## 8. Các công cụ quan sát storage đáng tin cậy của Docker

Thay vì tự tìm và chỉnh file dưới `/var/lib/docker`, bắt đầu bằng **Docker Engine API/CLI**. Những lệnh sau không xóa data, nhưng vẫn có thể tiết lộ host paths, labels, image IDs và metadata nhạy cảm.

### 8.1. Xác định đúng Docker daemon

```bash
docker context show
docker context ls
docker version
docker info --format \
  'DockerRootDir={{.DockerRootDir}} StorageDriver={{.Driver}}'
docker info --format \
  'DriverStatus={{json .DriverStatus}}'
```

Docker CLI có thể chạy qua context SSH/remote; kết quả data-root thuộc daemon được chọn. Không dùng lệnh Docker quản lý dữ liệu nếu chưa kiểm tra context/host vì dễ thao tác nhầm production.

### 8.2. Phân tích dung lượng theo đối tượng

```bash
docker system df
docker system df -v

# Chỉ quan sát danh sách objects:
docker image ls
docker ps -a --size
docker volume ls
```

`docker system df -v` thường giúp nhận biết images shared/unique size, containers writable size và local volumes theo khả năng backend. Tuy nhiên không coi `RECLAIMABLE` là **được phép xóa ngay**: stopped container, image hay volume có thể là thành phần rollback/backup quan trọng.

Khi Docker Desktop báo disk image lớn, `docker system df` có thể khác dung lượng nhìn từ host filesystem do VM, sparse disk image, internal space và garbage collection. Cần đối chiếu **Desktop Settings** với metrics bên trong backend, không tự xóa disk image file để “tiết kiệm đĩa”.

### 8.3. Xem một container gắn những storage nào

```bash
docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .Mounts}}'

docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .HostConfig.Binds}}'

docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .HostConfig.Tmpfs}}'

docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .GraphDriver}}'
```

`Mounts` thường là nguồn phù hợp nhất cho **effective mounts**, gồm `Type`, `Source`, `Destination`, `RW`, `Name`, `Driver` tùy loại. Các trường `.HostConfig.*` có thể giúp điều tra cách container được cấu hình nhưng **không phải lúc nào cũng phản ánh toàn bộ mounts** nếu chỉ nhìn một field.

**Điểm quan trọng:** `.Mounts[].Destination` là container path. `.Mounts[].Source` mô tả host/driver source theo backend. Đừng nhầm field `Source` với file path của laptop khi dùng remote context.

### 8.4. Quan sát named volume qua API

```bash
docker volume ls
docker volume inspect VOLUME_NAME
docker volume inspect VOLUME_NAME \
  --format 'Name={{.Name}} Driver={{.Driver}} Mountpoint={{.Mountpoint}}'
```

Với Compose, tên volume thực có thể gồm project prefix hoặc bị override bằng top-level `volumes.<key>.name`. Ví dụ container mount `/var/lib/postgresql/data` nhưng volume name là `shop_prod_dbdata` và volume Mountpoint là một path do Docker quản lý. **Ba chuỗi này không cùng là một đường dẫn.**

### 8.5. Quan sát file nào thay đổi trong container writable layer

```bash
docker container diff CONTAINER_NAME_OR_ID
docker ps -a --size
```

Không coi `container diff` là cách thấy mọi changes trong volume/bind mount. Một file `/data/report.json` bên trong container có thể thuộc bind mount; `diff` không phải công cụ xác nhận có backup file đó.

### 8.6. Kiểm tra logging backend

```bash
docker info --format '{{.LoggingDriver}}'
docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .HostConfig.LogConfig}}'
docker logs --tail 100 CONTAINER_NAME_OR_ID
```

Không truy cập trực tiếp Docker daemon-managed log files để truncate hoặc chỉnh sửa. `docker logs` có thể chứa user data/secrets; tránh đăng nội dung đầy đủ vào public tickets. Khi disk pressure, chọn logging options, aggregation, retention đúng chính sách.

### 8.7. Docker Desktop: dùng Settings và công cụ được hỗ trợ

Trên Docker Desktop macOS/Windows/Linux, storage của Linux containers thường nằm trong **disk image của VM/backend**, không phải một bản sao nguyên dạng của `/var/lib/docker` trên native host. Trong Settings → Resources → Advanced có thể xem **Disk image location** và resource limits (giao diện/khả năng thay đổi theo OS/version).

Với Docker Desktop, **đừng di chuyển VM disk image bằng Finder/Explorer khi Desktop đang chạy**. Một số phiên bản/VMM có image riêng và thay backend làm images/containers/volumes của backend cũ không xuất hiện trong backend mới dù dữ liệu có thể vẫn còn trên disk cũ. Dùng workflow chính thức để move/backup/restore và luôn xác minh Docker context đang dùng.

### 8.8. Phân biệt Docker-managed paths và OS disk usage

Các nguồn cần đo khác nhau:

```text
Docker Engine API:
    docker system df -v

Operating system host:
    filesystem free space/quota, mount points, disk health

Containerd backend:
    content/snapshotter root, nếu được bật/cấu hình riêng

Docker Desktop:
    VM disk image logical size vs actual host disk usage

External volumes / bind paths:
    storage driver, NFS/cloud disk hoặc host directory khác
```

Không có một lệnh Docker duy nhất đo đầy đủ tất cả những nơi trên trong mọi topology. Khi dung lượng bị đầy, trước hết xác định **filesystem nào thực sự đã cạn** rồi mới xem object nào tiêu thụ nó.

## 9. Bài thực hành A — Xác định backend và đường dẫn Docker mà không sửa dữ liệu

Mục tiêu là **đọc metadata** của daemon hiện tại, không can thiệp vào Docker internal files hay làm thay đổi workloads.

### 9.1. Điều kiện an toàn

- Chỉ chạy trên Docker Engine/daemon bạn **được phép quan sát**. Trước khi sử dụng Docker CLI, xác định context có phải production/remote không.
- Câu lệnh áp dụng Docker CLI hiện đại; format của output phụ thuộc Docker Engine version và backend.
- Không cần `sudo` hoặc quyền root trên host nếu current Docker client đã được phép kết nối daemon. Nếu không có quyền, liên hệ operator; không tự đổi ACL socket.
- Không chạy `prune`, `rm`, `mv`, `chown`, `chmod` hay `systemctl restart docker`.

### 9.2. Thu thập sự thật về daemon

```bash
docker context show
docker version
docker info --format 'Root={{.DockerRootDir}}'
docker info --format 'StorageDriver={{.Driver}}'
docker info --format 'DriverStatus={{json .DriverStatus}}'
docker info --format 'LogDriver={{.LoggingDriver}}'
```

Hãy ghi vào bảng:

| Thông số | Giá trị từ môi trường thực |
| --- | --- |
| Docker context | Điền từ `docker context show` |
| Engine version | Điền từ `docker version` |
| DockerRootDir | Điền từ `docker info` |
| Storage backend | Điền từ Driver/DriverStatus |
| Rootful hay rootless? | Xác minh từ daemon security options và chính sách runtime |
| Default logging driver | Điền từ `docker info` |
| Có containerd image store? | Chỉ kết luận khi metadata/backend xác nhận |

Nếu `DockerRootDir` khác `/var/lib/docker`, phân biệt đây là **config đã tùy biến**, rootless Docker, Windows backend hoặc Docker Desktop context. Không “sửa” dữ liệu về `/var/lib/docker` để đồng nhất bài học.

### 9.3. So sánh storage consumption

```bash
docker system df
docker system df -v
docker ps -a --size
docker volume ls
```

Hãy quan sát ít nhất một ví dụ `Images`, `Containers`, `Local Volumes` nếu có. Trả lời: điều gì thuộc writable layer? Dữ liệu logs và external bind mounts có được tính đầy đủ không? Nếu `docker system df -v` không báo một category bạn mong đợi, **đó không chứng minh category ấy không tiêu tốn disk**.

### 9.4. Trình bày kết luận cho lab A

Một báo cáo đạt yêu cầu không cần chép host-sensitive paths và full container metadata:

```text
Context type: local / desktop / remote
Engine backend: classic storage driver / containerd image store / unknown
DockerRootDir: <đường dẫn đã được redacted nếu cần>
containerd storage root: <có xác minh bằng cấu hình backend hay chưa>
Volume location: do volume driver quản lý, không suy từ container path
Logging driver: <quan sát thực tế>
Kết luận: DockerRootDir và container filesystem target không cùng namespace.
```

**Không** dùng `sudo ls -R /var/lib/docker` như điều kiện bắt buộc của bài, vì nó có thể tiết lộ metadata/credentials và không phản ánh containerd backend mới hoặc Docker Desktop VM.

## 10. Bài thực hành B — Ba loại dữ liệu, ba vòng đời: layer, volume, bind, tmpfs

Lab này chạy một container BusyBox **trên daemon thử nghiệm riêng** để quan sát bốn target paths trong container:

| Path container | Loại storage | Kỳ vọng qua `stop/start` cùng container | Kỳ vọng sau xóa container |
| --- | --- | --- | --- |
| `/layer-only.txt` | Container writable layer | Còn | Mất khỏi container mới |
| `/persistent/volume.txt` | Named volume | Còn | Còn nếu dùng lại đúng named volume |
| `/host/share.txt` | Host bind mount | Còn | Còn trên host source nếu chưa bị xóa |
| `/scratch/temp.txt` | tmpfs | Mất sau stop/restart | Mất |

### 10.1. Preflight và chuẩn bị thư mục chỉ cho lab

**Chỉ thực hiện nếu** Docker context là daemon lab, không phải production/shared host có dữ liệu của người khác. Dùng Bash trên Linux/WSL với Docker Engine Linux containers; nếu host/shell khác, cần điều chỉnh path syntax.

```bash
docker context show
docker version

# Tên cố định của lab: CHỈ chạy nếu chưa tồn tại.
docker ps -a --filter 'name=^/engine03_lab$'
docker volume ls --filter 'name=^engine03_lab_data$'
```

Nếu một container/volume cùng tên đã có, **dừng và chọn tên khác**, không xóa tài nguyên của người khác. Cũng kiểm tra working directory bạn định sử dụng là thư mục riêng của lab.

Từ một thư mục mới do bạn sở hữu:

```bash
mkdir -p engine03-lab/host-share
cd engine03-lab
```

Hãy xác nhận `pwd` trỏ đúng **thư mục lab vừa tạo**. Khi dùng Docker Desktop, thư mục này phải nằm trên filesystem được chia sẻ vào Linux VM; khi dùng remote daemon, `$(pwd)` trên client không phải host source remote hợp lệ trong mọi trường hợp.

### 10.2. Tạo named volume và chạy container

```bash
# Chỉ trên daemon lab đã kiểm tra tên chưa được dùng:
docker volume create engine03_lab_data

docker run -d --name engine03_lab \
  --mount type=volume,source=engine03_lab_data,target=/persistent \
  --mount "type=bind,source=$(pwd)/host-share,target=/host" \
  --tmpfs /scratch \
  busybox:1.36 sh -c 'sleep 3600'
```

`--tmpfs /scratch` dành cho Linux containers. Không publish network ports, không mount host root, không gắn Docker socket và không dùng `--privileged`. Container BusyBox chỉ sleep để bạn có thể thực hiện `docker exec` trong thời gian lab.

### 10.3. Tạo file trong từng loại storage

```bash
docker exec engine03_lab sh -c '
  printf "from-writable-layer\n" > /layer-only.txt
  printf "from-named-volume\n" > /persistent/volume.txt
  printf "from-host-bind\n" > /host/share.txt
  printf "from-tmpfs\n" > /scratch/temp.txt
'
```

Các file chỉ chứa **chuỗi demo vô hại**. Việc ghi `/host/share.txt` qua container sẽ tạo file `./host-share/share.txt` trên host source của lab.

Kiểm tra bằng công cụ được hỗ trợ:

```bash
docker exec engine03_lab sh -c '
  cat /layer-only.txt
  cat /persistent/volume.txt
  cat /host/share.txt
  cat /scratch/temp.txt
'

# Trên host trong engine03-lab:
cat ./host-share/share.txt

docker container inspect engine03_lab --format '{{json .Mounts}}'
docker volume inspect engine03_lab_data --format '{{.Mountpoint}}'
docker container diff engine03_lab
```

`docker container diff` có thể thấy `/layer-only.txt` được thêm vào container writable layer; nó **không phải bằng chứng đầy đủ** về nội dung named volume, bind hoặc tmpfs. Với mount inspect, `Destination` có thể lần lượt là `/persistent`, `/host`, `/scratch`. Path `Mountpoint` thuộc daemon/volume driver, không phải path `/persistent` bên trong container.

### 10.4. Dừng và khởi động lại **cùng container**

```bash
docker stop engine03_lab
docker start engine03_lab

docker exec engine03_lab sh -c '
  test -f /layer-only.txt && echo "layer: still present"
  test -f /persistent/volume.txt && echo "volume: still present"
  test -f /host/share.txt && echo "bind: still present"
  if test ! -e /scratch/temp.txt; then
    echo "tmpfs: previous file is gone"
  else
    echo "UNEXPECTED: inspect tmpfs setup"
  fi
'
```

Kết quả thường gặp: **writable layer, named volume, bind giữ file**; **tmpfs mất file** sau khi stop/start. Điều này làm rõ: dừng process không giống xóa container, và tmpfs được thiết kế không persist.

### 10.5. Xóa riêng container lab; dùng container mới để đọc lại dữ liệu còn tồn tại

Trước khi xóa:

```bash
docker inspect engine03_lab --format 'Name={{.Name}} Image={{.Config.Image}}'
docker container inspect engine03_lab --format '{{json .Mounts}}'
```

Chỉ nếu tên, image và mounts đúng như lab:

```bash
docker stop engine03_lab
docker rm engine03_lab

# Tạo container MỚI nhưng dùng lại cùng named volume và bind directory lab:
docker run --rm \
  --mount type=volume,source=engine03_lab_data,target=/persistent \
  --mount "type=bind,source=$(pwd)/host-share,target=/host" \
  --tmpfs /scratch \
  busybox:1.36 sh -c '
    test ! -e /layer-only.txt && echo "old writable layer: gone"
    test -f /persistent/volume.txt && echo "named volume: retained"
    test -f /host/share.txt && echo "bind source: retained"
    test ! -e /scratch/temp.txt && echo "tmpfs: fresh and empty"
  '
```

`docker rm` loại container và writable layer riêng; **named volume và bind source không bị xóa** bởi lệnh đó. `docker run --rm` ở bước sau không tự xóa **named volume** được chỉ định theo tên.

Nếu không còn file nào như mong đợi, điều tra lại Docker context, volume name, working directory, bind source và mount metadata trước khi chạy cleanup; không dùng `docker system prune` để “khắc phục”.

### 10.6. Cleanup có chủ đích

Các tài nguyên có thể còn sau lab: named volume `engine03_lab_data`, thư mục `engine03-lab/host-share`, BusyBox image local. **Giữ lại để tự kiểm tra cũng được**. Nếu thật sự muốn xóa đúng dữ liệu lab, xác minh bằng:

```bash
docker volume inspect engine03_lab_data
docker ps -a --filter 'name=^/engine03_lab$'
```

Lệnh xóa được giữ **dưới dạng comment** để tránh bị copy/run nhầm:

```bash
# Chỉ chạy khi đã xác nhận volume chỉ chứa dữ liệu lab và có backup nếu cần:
# docker volume rm engine03_lab_data
#
# Chỉ xóa ./host-share/share.txt và thư mục engine03-lab
# sau khi xác nhận tuyệt đối đây là thư mục do bạn vừa tạo.
```

Không dùng `docker volume prune`, `docker system prune -a --volumes` hoặc xóa trực tiếp data-root để dọn bài trên shared daemon.

## 11. Bài thực hành C — Mount che mất file trong image mà không xóa file image

Một path trong container có thể hiện nội dung khác sau khi mount không phải vì file image bị xóa, mà do mount **che khuất** nội dung được dựng từ image layers. Đây là lỗi phổ biến khi container được thêm bind mount hoặc named volume vào path ứng dụng.

### 11.1. Tạo image demo có dữ liệu mặc định

Trên **daemon lab**, trong một thư mục test mới `engine03-obscure/` chưa tồn tại hoặc do bạn tạo, chuẩn bị Dockerfile:

```dockerfile
FROM busybox:1.36
RUN mkdir -p /opt/demo \
    && printf "from-image-layer\n" > /opt/demo/origin.txt
CMD ["sh"]
```

Build từ thư mục đó:

```bash
docker context show
docker build -t engine03-obscure:lab .
```

Không tạo file secrets trong build context và không build image trên Docker daemon production chỉ để học. Image này chỉ thêm một file dummy dưới `/opt/demo`.

### 11.2. Không mount: thấy file từ image

```bash
docker run --rm engine03-obscure:lab sh -c '
  test -f /opt/demo/origin.txt
  cat /opt/demo/origin.txt
'
```

Kỳ vọng:

```text
from-image-layer
```

Container này không có mount `/opt/demo`, nên file có từ layer image theo ví dụ.

### 11.3. Bind một thư mục host rỗng đè vào target

```bash
# Trong thư mục lab engine03-obscure/
mkdir -p ./empty-dir

docker run --rm \
  --mount "type=bind,source=$(pwd)/empty-dir,target=/opt/demo,readonly" \
  engine03-obscure:lab sh -c '
    if test -e /opt/demo/origin.txt; then
      echo "UNEXPECTED: image file still visible"
    else
      echo "EXPECTED: mount obscures image file"
    fi
  '
```

`/opt/demo` bây giờ được bind tới **thư mục host rỗng** `./empty-dir`; file `/opt/demo/origin.txt` từ image không còn nhìn thấy tại target path. **Không có thao tác `rm` nào trong container xóa file khỏi image**. Nếu chạy lại **không có mount**, file image vẫn hiện.

### 11.4. Khác biệt khi dùng named volume mới

Named volume mới khi mount vào path trong image có file có thể được Docker **populate từ nội dung image vào volume** theo các điều kiện được hỗ trợ. Đừng diễn giải hành vi đó thành “Docker luôn ghi đè dữ liệu volume bằng image mỗi lần up”.

Để quan sát trong một daemon **test**:

```bash
# Chỉ nếu tên volume chưa thuộc dự án nào khác:
docker volume create engine03_obscure_data

docker run --rm \
  --mount type=volume,source=engine03_obscure_data,target=/opt/demo \
  engine03-obscure:lab sh -c '
    test -f /opt/demo/origin.txt &&
    cat /opt/demo/origin.txt
  '
```

Kết quả thường gặp là `from-image-layer` đã được copy vào **volume lúc ban đầu**. Sau đó volume giữ lifecycle độc lập; nếu build image mới có file khác, volume cũ không tự reset thành nội dung image mới. Khi muốn tránh population, Docker `--mount` hỗ trợ cơ chế như `volume-nocopy` trong trường hợp phù hợp.

### 11.5. Kết luận của lab C

| Thử nghiệm | File `origin.txt` đến từ đâu? |
| --- | --- |
| Không mount | Image layer |
| Bind host empty directory vào `/opt/demo` | File image bị mount che, không nhìn thấy |
| Named volume mới vào `/opt/demo` | Có thể được copy từ image vào volume lúc đầu |
| Named volume đã có dữ liệu | Nội dung volume có ưu tiên tại mount target |
| Recreate container bỏ mount | File image có thể lại nhìn thấy |

**Đừng xóa volume hoặc file host production chỉ vì file image bị che.** Việc sửa đúng là kiểm tra mount mapping và mục đích storage, sau đó recreate container với cấu hình đúng.

Sau lab, nếu muốn dọn image/volume demo, chỉ xóa đúng tài nguyên **đã xác nhận mình tạo và không còn cần**; các lệnh destructive được để dạng comment:

```bash
# docker volume rm engine03_obscure_data
# docker image rm engine03-obscure:lab
```

## 12. Khi thay Docker `data-root`: đây là bài toán migration của daemon

Đổi vị trí lưu của Docker Engine không giống thay một biến `DATA_DIR` trong container. `data-root` thuộc **daemon** và có thể liên quan đến tất cả projects/containers/volumes và một phần image storage trên host. Thay đổi sai có thể khiến Docker khởi động như một daemon mới với kho rỗng, làm các services dừng hoạt động hoặc tạo nhầm volumes.

### 12.1. Tình huống

Host Linux có partition `/` chỉ còn ít dung lượng. Operator muốn chuyển Docker-managed data sang disk riêng `/mnt/docker-data`.

**Câu hỏi phải trả lời trước:**

1. Docker daemon là rootful hay rootless? Docker context và host thực sự nào?
2. `docker info` cho biết `DockerRootDir` hiện tại là gì?
3. Đang dùng **classic overlay2** hay **containerd image store/snapshotter**?
4. Docker Engine 29 fresh install có phần image data trong `/var/lib/containerd` không?
5. Các named volumes nào chứa database/critical state? Có backup/restore thử nghiệm chưa?
6. Có bind mounts **ngoài DockerRootDir** ở `/srv`, `/mnt`, NFS, host directories không?
7. Filesystem mới có đủ capacity, inode, permissions, SELinux labels, overlay/snapshotter support và I/O durability không?
8. Có maintenance window, rollback và phương án kiểm tra sau migration không?

### 12.2. Vì sao sửa `daemon.json` thôi không đủ?

Nếu đổi config thành:

```json
{
  "data-root": "/mnt/docker-data"
}
```

trong khi data cũ vẫn ở `/var/lib/docker`, Docker daemon sau restart có thể **không thấy những containers/volumes của data-root cũ** và tạo cấu trúc mới ở destination. Dữ liệu cũ không nhất thiết bị xóa, nhưng hiện trạng nhìn từ Docker CLI có thể như “mất toàn bộ containers”.

Với containerd image store, ảnh/snapshots trong **containerd root** còn cần migration/configuration riêng; thay Docker `data-root` **không tự thay** containerd `root`. Một kế hoạch di chuyển thiếu một nửa backend có thể vẫn để root partition đầy.

### 12.3. Runbook khái niệm — không chạy trực tiếp trên production

Đây là **trình tự kỹ thuật**, không phải script chạy nguyên văn; lệnh/số bước cụ thể phụ thuộc OS, systemd units, containerd integration, backend và storage driver:

1. **Inventory**: xác định Docker context, Engine version, storage backend, current data-root, containerd root và tất cả source mounts bên ngoài.
2. **Capacity/quota**: tính dung lượng đang dùng và tăng trưởng; kiểm tra inode, filesystem type, rootless permissions/SELinux và mounts.
3. **Backup**: sao lưu dữ liệu ứng dụng/database bằng cơ chế nhất quán, snapshot/backup đúng platform và thử restore trên môi trường khác.
4. **Freeze operations**: thống nhất maintenance window, ngừng deployment jobs, tạm dừng writes, dừng workloads theo thứ tự phụ thuộc và bảo đảm dữ liệu được flush.
5. **Stop daemon/backend đúng thứ tự**: xác định Docker/containerd services và những mounts cần detach; không copy đang có writes mà không có snapshot-consistency.
6. **Copy/migrate dữ liệu theo quy trình chính thức**: giữ ownership, xattrs, hardlinks, symlinks, ACL, SELinux contexts; storage backend có thể yêu cầu thao tác riêng, không tùy tiện copy snapshot directories.
7. **Cập nhật cấu hình daemon và containerd** theo đúng backend đã xác minh; kiểm tra các flags CLI/systemd tránh khai báo `data-root` trùng/mâu thuẫn.
8. **Start có kiểm soát**: xác nhận daemon hoạt động, DockerRootDir/DriverStatus, containers/networks/volumes hiện lại đúng IDs/names/mountpoints.
9. **Functional validation**: thử app/DB connections, đọc/ghi test, healthchecks, logs, backup jobs, scheduled tasks, CI builds.
10. **Rollback plan**: chỉ quyết định chuyển hẳn khi đã xác nhận dữ liệu; giữ bản sao cũ cho đến khi chính sách cho phép dọn.

**Không có một lệnh `mv /var/lib/docker ...` chung an toàn cho mọi version/backend.** Không đưa `rsync`/`cp`/`mv` vào lệnh thực hành khi chưa xác minh storage driver và trạng thái daemon. Copy “thô” trong lúc database đang chạy có thể làm dữ liệu phục hồi sai.

### 12.4. Hai daemons không được chia sẻ một data-root

Docker Docs cảnh báo **mỗi daemon cần một data directory riêng**. Hai daemons cùng dùng một directory trên NFS/shared filesystem không phải cách tạo HA, có thể gây lỗi không xác định hoặc hỏng metadata. Dùng đúng cơ chế networking/storage driver/cluster management nếu yêu cầu nhiều hosts, không trỏ cùng `data-root` cho hai daemon.

### 12.5. Chuyển storage backend có thể làm images/containers “ẩn”

Docker Docs cho biết khi chuyển giữa legacy graphdriver và containerd image store, một số images/containers của backend trước có thể **tạm không hiển thị trong backend mới** dù dữ liệu trên disk chưa bị xóa. Đây là vấn đề khác với đổi `data-root` nhưng có triệu chứng giống “Docker mất dữ liệu”.

Vì vậy hãy ghi rõ:

```text
Trước thay đổi: Docker version + DriverStatus + DockerRootDir
Sau thay đổi:   Docker version + DriverStatus + DockerRootDir
```

Đừng xoá các directories được cho là “cũ không sử dụng” trước khi hiểu backend switch, backup và migration path. Một số data vẫn cần để rollback.

## 13. Backup và khôi phục: cần biết dữ liệu thuộc lớp nào

**Sao lưu Docker** không đồng nghĩa nén toàn bộ `/var/lib/docker`. Có nhiều loại dữ liệu với cách khôi phục khác nhau, và Docker Desktop/containerd có thể lưu data ở nơi khác.

### 13.1. Bản đồ trách nhiệm backup

| Đối tượng | Cách tiếp cận thường phù hợp | Những gì dễ bị bỏ sót |
| --- | --- | --- |
| Image đã build và publish | Registry có quyền truy cập và retention; lưu digest/provenance, có thể `docker image save` cho bản offline theo quy trình | Build secret không được đưa vào image; cache/build context khác artifact |
| Application config | GitOps/source control, backup có mã hóa cho configuration nhạy cảm | Local env/secrets không được commit và cần provision riêng |
| Database trên named volume | DB-native logical/physical backup, WAL/PITR, restore test | Volume tồn tại không có nghĩa là backup nhất quán |
| Bind-mounted host data | Host/filesystem backup với quyền ACL và application-consistency | Source nằm ngoài Docker data-root |
| Container writable layer | Thường được xem là **ephemeral**, tránh giữ business state ở đó | Những file quan trọng bị app ghi nhầm vào layer |
| Docker/Compose metadata | Infrastructure-as-code, manifests, container/image/volume inventory | Runtime secrets, cài đặt daemon và context của môi trường |
| Docker Desktop VM/disk image | Workflow backup chính thức khi Desktop đã dừng, hoặc export dữ liệu từng workload | Sparse disk image, backend-specific data và VM state |
| External volume/plugin | Backup theo storage backend/cloud provider | Docker local `docker volume inspect` không chứa toàn bộ dữ liệu |
| Logs | Centralized logging/retention theo chính sách | Local log file không nên tự chỉnh để “backup” |

### 13.2. `docker save`, `docker export`, `docker cp` không thay thế backup volume

```text
docker image save    → serialize image layers/metadata để lưu và nạp lại image
docker export        → export container filesystem view theo semantics của CLI
docker cp            → copy files giữa container và client filesystem
docker volume inspect→ xem metadata của volume, KHÔNG sao lưu bytes
```

Đặc biệt `docker export` **không export nội dung mounted volumes** như một bản backup data volume đầy đủ; nội dung image/underlying directory có thể được export thay vì contents mount. `docker commit` cũng **không bao gồm dữ liệu trong mounted volumes**, và không phù hợp làm database backup.

`docker cp` hữu ích cho việc sao chép file được phép từ container, nhưng **không tự bảo đảm snapshot/transaction consistency** nếu ứng dụng/database đang thay đổi dữ liệu. Các công cụ này không tự cung cấp database point-in-time restore.

### 13.3. Database data volume: backup phải application-aware

Với PostgreSQL:

- `pg_dump`/`pg_restore` phù hợp logical backup trong phạm vi database/objects hỗ trợ.
- `pg_basebackup` và WAL archiving/PITR hỗ trợ những yêu cầu physical backup/point-in-time recovery phù hợp.
- Storage snapshots cần phối hợp với database và quy trình recovery để bảo đảm crash/transaction consistency.

Đối với MySQL, Redis, Elasticsearch hoặc hệ thống khác, **không áp dụng máy móc PostgreSQL backup commands**; dùng công cụ và consistency contract tương ứng. Mục đích của volume là **đưa state ra ngoài writable layer**, còn backup/restore là vòng đời độc lập.

### 13.4. Một bài kiểm chứng backup cần trả lời gì?

1. Đã xác minh dữ liệu thực sự nằm ở **volume/bind source nào**, trên daemon/VM nào?
2. Backup được tạo ở **thời điểm nào**, có nhất quán với transaction/app requirements không?
3. Backup nằm **khác fault domain** với host chứa Docker data-root không?
4. Có mã hóa at rest/in transit và IAM phù hợp cho file backup không?
5. Có thể restore vào **môi trường cô lập** với image/DB version tương thích không?
6. Đã kiểm tra dữ liệu restore và quyền app, không chỉ xem file backup có dung lượng không?
7. RPO/RTO có được đo bằng restore rehearsal không?
8. Khi đổi `data-root`/containerd backend, backup có bao phủ cả volumes và data sources ngoài Docker root không?

Một đội chỉ lưu `compose.yaml` có thể tái tạo containers nhưng **không tự có business data**. Một đội chỉ lưu VM disk image có thể khôi phục được storage nhưng không có source code/registry credentials/secret manager keys để vận hành. Cần **hệ thống backup theo tầng**.

### 13.5. Restore sang host mới không phải gắn lại đường dẫn cũ là xong

Khi chuyển Docker workload sang daemon mới:

- Image cần tồn tại trong registry hoặc được import đúng platform.
- Compose project name và named volume identity cần được xác định nhất quán.
- Bind mounts cần **source paths thực sự tồn tại trên daemon mới**.
- Dữ liệu volume cần restore vào đúng storage backend/mountpoint qua phương pháp được hỗ trợ.
- UID/GID, file permissions, SELinux, encryption keys và secrets phải tương thích.
- Database image major version/PGDATA path phải đúng với data format.
- Network, published ports, TLS, DNS, firewall và dependency endpoints cần được cập nhật.

**Không** coi cùng tên `/var/lib/docker/volumes/mydb/_data` trên hai hosts là đã đồng bộ dữ liệu; chúng có thể là **hai volumes độc lập**.

## 14. Quản lý dung lượng: đĩa nào đầy và vì sao?

Một sự cố `no space left on device` có thể xảy ra dù `docker system df` báo dung lượng không lớn, do data-root khác containerd root, host bind paths, logs, filesystem quotas, inodes hoặc Docker Desktop VM disk limit.

### 14.1. Phân biệt những kiểu cạn tài nguyên

| Triệu chứng | Nguyên nhân cần kiểm tra | Công cụ/nguồn bằng chứng |
| --- | --- | --- |
| Docker pull/build fail do đầy `/` | containerd image store vẫn dùng root partition | Docker version/DriverStatus, containerd root config, OS disk |
| Container ghi `/tmp` thất bại | Writable layer/quota/tmpfs size/inodes | `.Mounts`, resource limits, host/VM filesystem |
| PostgreSQL báo disk full | Named volume hoặc bind source filesystem đầy | Mount mapping, host storage metrics, DB logs |
| `docker system df` nhiều images | Images/build cache/stopped containers | `docker system df -v`, builder usage |
| Daemon logs tăng không ngừng | `json-file` không rotate hoặc app log quá nhiều | LoggingDriver, LogConfig, central logging |
| Docker Desktop báo disk image lớn | VM disk image/limit, backend-specific image storage | Docker Desktop Settings → Resources → Advanced |
| Không tạo được file dù `df -h` còn trống | Hết inode, quota/user permissions/readonly mount | OS inode/quota, container mounts, error details |
| Volume `Mountpoint` không truy cập được từ laptop | Volume nằm trên remote daemon hoặc VM | `docker context`, volume driver/host |
| Sau cleanup image không giảm host disk usage | Shared layers, VM sparse image, BuildKit cache hoặc file được giữ bởi process | Docker/host metrics và backend-aware tools |

### 14.2. Đọc các chỉ số trước khi xóa

```bash
docker context show
docker info --format \
  'DockerRootDir={{.DockerRootDir}} DriverStatus={{json .DriverStatus}}'

docker system df
docker system df -v
docker ps -a --size
docker volume ls
```

Nếu bạn quản lý một Linux Docker daemon native, cần xem thêm **filesystem free space và inodes của host** bằng OS tools do operator cung cấp. Nhưng với remote context hoặc Desktop, các OS commands chạy trên laptop **không phản ánh** đĩa chứa daemon data.

### 14.3. `RECLAIMABLE` không có nghĩa có thể xóa ngay

Một image không gắn với container hiện tại có thể là artifact cần cho rollback. Một volume không có container hiện đang chạy vẫn có thể chứa database backup, migration data hoặc state của một service đã dừng theo lịch. Build cache có thể là shared CI accelerator được nhiều teams sử dụng.

**Trước cleanup, phân loại:**

1. Ai sở hữu resource? Có labels/project/release records không?
2. Có chứa business data/secret/rollback artifact không?
3. Resource thực sự không còn reference hay chỉ workload đang dừng?
4. Có backup và restore rehearsal chưa?
5. Mức free space dự kiến thu hồi và ảnh hưởng pipeline sau cleanup?
6. Cleanup cần change approval/maintenance window không?

Các lệnh như `docker system prune`, `docker image prune`, `docker volume prune`, `docker builder prune` **có tác dụng xóa dữ liệu/tài nguyên** theo option và backend. Không đưa chúng vào script chữa disk full mặc định mà không kiểm kê scope. `--volumes`, `-a` và các options khác có thể thay đổi phạm vi xóa; phải đọc help/docs tương ứng trước khi chạy.

### 14.4. Đừng tự xóa file dưới `/var/lib/docker` hoặc `/var/lib/containerd`

Một hành động sai thường gặp:

```text
Thấy /var/lib/docker/overlay2 hoặc /var/lib/containerd rất lớn
  → tự vào thư mục bằng root
  → xóa vài directories "có vẻ cũ"
  → Docker metadata/refs, image layers hoặc snapshots bị hỏng
```

**Tuyệt đối không dùng cách này để dọn dung lượng.** Những directories này do Docker Engine/containerd/storage driver quản lý; reference counts, snapshot relationships, metadata và open file handles không được thể hiện đầy đủ qua tên path. Dùng Docker CLI/storage APIs theo chính sách và backup phù hợp.

### 14.5. Biện pháp phòng tránh disk pressure

- Chọn dung lượng/partition phù hợp cho Docker `data-root` **và** containerd root nếu backend dùng vùng riêng.
- Cấu hình log rotation/retention phù hợp và thu thập centralized logs.
- Đặt quotas/resource limits trên volumes/filesystems khi backend hỗ trợ, với alerting trước khi cạn.
- Giữ build cache policy phù hợp CI, prune có điều kiện sau khi kiểm kê references.
- Theo dõi image growth, shared layers, container writable layer và số lượng stopped containers.
- Tách database/stateful volumes khỏi root partition nhỏ, có backup và I/O monitoring.
- Xây lifecycle policies cho dev/CI/ephemeral resources; gắn labels/ownership trước khi dọn.
- Với Docker Desktop, theo dõi disk image location, disk limit và VMM backend đang sử dụng.
- Cảnh báo cả **disk bytes, inode usage, filesystem read-only state, storage latency** và error rates ứng dụng.

## 15. Bảo mật và quyền truy cập khi làm việc với Docker storage

Biết data-root ở đâu là cần thiết để quan sát/backup, nhưng **không có nghĩa mọi ứng dụng hay người dùng cần được truy cập trực tiếp directory đó**. Docker Engine quản lý dữ liệu của nhiều containers và projects dưới cùng daemon, có thể gồm secrets, databases, logs và network metadata.

### 15.1. Docker API và host storage có quyền rất cao

Trên **rootful Docker Engine**, người có toàn quyền Docker API (qua Docker socket/remote credentials) có thể thực hiện các thao tác quản lý host mounts và workloads mà một container bình thường không được phép. Vì vậy:

- Không mount `/var/run/docker.sock` vào ứng dụng Internet-facing chỉ để đọc container status.
- Không chạy container `--privileged` hoặc mount `/var/lib/docker` vào app container để “xem dữ liệu Docker”.
- Không cấp quyền đọc/ghi toàn bộ daemon data directory cho process non-root đang xử lý input không tin cậy.
- Không dùng `chmod -R 777 /var/lib/docker` hoặc `/var/lib/containerd` để vượt lỗi permissions.
- Không copy toàn bộ container metadata/log files ra nơi không được kiểm soát vì có thể lộ credentials, mount paths, tokens hoặc thông tin nội bộ.

Khi cần quan sát storage, ưu tiên **Docker CLI/API được cấp quyền cụ thể**, exporter hoặc service vận hành đáng tin, thay vì đẩy raw host filesystem vào container business.

### 15.2. Container path không phải ranh giới phân quyền đủ mạnh

Một ứng dụng trong container có thể nhìn path `/data`. Nếu `/data` là bind mount read-write tới `/srv/prod-db`, nó có thể tác động trực tiếp host source theo quyền filesystem. Nếu `/data` là named volume được nhiều services gắn chung, nhiều processes có thể sửa cùng data.

Đánh giá theo:

```text
Ai chạy process trong container?   UID/GID, capabilities, user namespaces
Container có mount gì?             type, source, target, RW, propagation
Storage owner/driver là ai?        local, remote, external, rootless, Desktop
Data nhạy cảm tới mức nào?         credentials, database, logs, keys
Ranh giới truy cập là gì?          filesystem permissions, SELinux/AppArmor, IAM
Backup và audit thế nào?           version, access logs, encrypted backups
```

`read_only: true` của container rootfs **không tự làm named volume/bind mount chỉ đọc**. Ngược lại, `readonly` trên một mount có thể làm ứng dụng không ghi được dù image layer có quyền ghi theo mode truyền thống.

### 15.3. Mount source `:ro` không đồng nghĩa an toàn với Docker socket

Đối với data file, `:ro` giảm rủi ro ghi qua bind mount. Nhưng nếu bind source là **Docker Engine Unix socket**, quyền kết nối socket có thể cho process gọi API thay đổi trạng thái của daemon; **mount read-only không biến API thành chỉ đọc**.

Không đánh giá một mount chỉ dựa vào field `RW=false`; phải kiểm tra **đối tượng source là file thông thường, directory, socket hay resource đặc quyền**.

### 15.4. UID/GID, rootless và user namespace

Files trên bind mount chịu Unix owner/group/permissions của host theo user namespace mapping. UID 1000 trong container **không phải lúc nào** là UID 1000 thực trên host nếu có userns remap/rootless mapping. Named volumes cũng cần ownership theo runtime image/user.

Khi gặp `Permission denied`:

1. Xác minh đúng daemon/host source, mount type và `RW`.
2. Xác minh runtime UID/GID của ứng dụng và owner/mode của data source.
3. Kiểm tra SELinux/AppArmor, rootless/userns và filesystem ACL.
4. Chọn chown/ACL/labeling phù hợp **trên đúng tài nguyên có owner rõ ràng**, theo change process.
5. Không chown toàn bộ Docker internal directory hoặc tắt SELinux để chữa một mount.

### 15.5. Không đưa secret vào image layers hoặc container logs

Một bí mật được `COPY` vào image có thể nằm trong layer/history/cache được push lên registry. Xóa file ở layer sau **không bảo đảm** secret biến mất khỏi image history. Một app log secret ra stdout/stderr có thể khiến Docker logging driver lưu plaintext trong host-managed logs.

Ưu tiên BuildKit secret mounts khi build, secret manager hoặc runtime secret delivery theo policy, image scanning, log redaction và rotation. **Docker Root Dir là một vùng storage đặc quyền**; backup nó có thể mang theo thông tin nhạy cảm cần mã hóa và phân quyền.

## 16. Chẩn đoán đường dẫn và storage mà không phá hủy dữ liệu

Khi xuất hiện một lỗi path/storage, cần kiểm tra theo **đúng tầng**: client/context → daemon/backend → mount mapping → app permissions/lifecycle.

### 16.1. Bảng triệu chứng thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra không phá dữ liệu |
| --- | --- | --- |
| Không thấy `/var/lib/docker` trên laptop | CLI đang dùng Desktop VM hoặc remote daemon; rootless data-root khác | `docker context show`, `docker info .DockerRootDir` |
| `DockerRootDir` là `/mnt/docker` nhưng `/` vẫn đầy | containerd image store còn lưu image ở `/var/lib/containerd`, hoặc logs/OS data khác | `DriverStatus`, host disk usage, containerd config |
| Thấy thư mục `/var/lib/docker/overlay2` nhưng không thấy images tương ứng | Backend đã chuyển, orphaned data hoặc driver khác | Docker Engine version, DriverStatus và records trước/sau switch |
| Image “biến mất” sau nâng Docker Engine | Chuyển classic graphdriver ↔ containerd image store | Kiểm tra backend configuration, không xóa dữ liệu cũ |
| `docker ps --size` nhỏ nhưng Docker host gần đầy | Named volumes, logs, caches, image content, bind source hoặc containerd root | `docker system df -v`, logging driver, host FS |
| `docker system df` báo reclaimable nhưng volume là DB quan trọng | Data còn phục vụ rollback/backup dù không được container tham chiếu | `volume inspect`, owner/labels, restore plan |
| File xuất hiện trong container nhưng không tìm thấy cùng path trên host | Container path thuộc image/writable layer hoặc mount target khác | `docker inspect .Mounts`, backend/volume inspection |
| File app “mất” sau thêm bind mount | Mount che file có sẵn trong image | So sánh container chạy có/không mount bằng image lab |
| `/app/data` trống sau redeploy Compose | Project name đổi; volume name khác; target/source sai | `compose config`, `volume ls/inspect`, `.Mounts` |
| `docker volume inspect` trả Mountpoint không tồn tại trên macOS | Volume nằm trong Docker Desktop Linux VM | Docker Desktop Settings/backend/context |
| `--mount type=bind` báo source not exist | Host path sai hoặc source nằm trên client của remote daemon | Daemon host path, context, Docker Desktop sharing |
| `-v source:target` tạo directory ngoài ý muốn | Short bind syntax có behavior tạo missing directory | Kiểm tra host path; dùng `--mount`/long syntax để fail rõ |
| `not a directory` / bind file thất bại | Source là directory nhưng target là file, hoặc ngược lại | `Source`/`Destination`, file type, actual path |
| `permission denied` ghi vào mount | Read-only mount, UID/GID, SELinux/userns, ACL | `.Mounts.RW`, runtime user, host source ownership |
| `no space left on device` trong PostgreSQL volume | Backend filesystem/quota chứa data dir đầy | DB logs, volume source driver, host storage metrics |
| File `/scratch` biến mất sau restart | Tmpfs không persist | `.Mounts` và tmpfs type |
| `/run/secrets` tồn tại nhưng file vẫn plaintext trên host | Compose file secret là bind source host | Secret backend và filesystem encryption |
| `docker logs` lớn nhưng `docker ps --size` nhỏ | Logs không nằm trong writable layer mà do driver quản lý | Logging driver/LogConfig, retention |
| Container không start sau đổi data-root | Chưa migrate đầy đủ, quyền/SELinux, containerd root hoặc config conflict | System/daemon logs, backend config, rollback plan |
| Windows Docker Desktop backend mới không thấy volumes cũ | VMM/WSL/Hyper-V image riêng | Docker Desktop VMM settings, backup/restore |
| Không thấy named volume sau `down` | Lệnh có `-v`, volume external khác, project khác hoặc prune | Volumes inventory/backup records, không thực hiện cleanup thêm |
| Dữ liệu trong writable layer không còn sau recreate | Writable layer gắn với container đã bị xóa | `docker container diff`, image/volume design |

### 16.2. Sơ đồ chẩn đoán

```mermaid
flowchart TD
    A["Không tìm thấy data / disk full / path lỗi"] --> B["Docker context: daemon nào?"]
    B --> C["Docker info: DockerRootDir + DriverStatus"]
    C --> D{"Dữ liệu đang tìm<br/>nằm trong mount không?"}
    D -- "Có" --> E["inspect .Mounts: Type,<br/>Source, Destination, RW"]
    E --> F{"Volume / bind / tmpfs?"}
    F -- "Volume" --> V["volume inspect, driver,<br/>name, owner, backup"]
    F -- "Bind" --> H["Kiểm tra source trên daemon host,<br/>quyền và file sharing"]
    F -- "tmpfs" --> T["Dữ liệu tạm, không persist"]
    D -- "Không" --> G["Image/snapshot/writable layer<br/>hoặc virtual filesystem"]
    G --> I["container diff, ps --size,<br/>image/backend metadata"]
    V --> J["So sánh owner + lifecycle<br/>trước mọi thao tác sửa"]
    H --> J
    T --> J
    I --> J
    J --> K["Backup/rollback nếu cần,<br/>sửa bằng API/config hỗ trợ"]
```

### 16.3. Quy trình ít rủi ro nhất

```bash
# 1) Đúng daemon?
docker context show
docker version
docker info --format \
  'Root={{.DockerRootDir}} DriverStatus={{json .DriverStatus}}'

# 2) Dung lượng và objects nào?
docker system df -v
docker ps -a --size
docker volume ls

# 3) Đúng container có path cần tìm?
docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .Mounts}}'
docker container diff CONTAINER_NAME_OR_ID

# 4) Nếu Mount Type=volume, kiểm tra resource được chỉ ra trong .Mounts.
docker volume inspect VOLUME_NAME
```

Đây là lệnh minh họa **chỉ đọc** với placeholders. Nếu cần kiểm tra bên trong một container đang chạy, `docker exec` có thể dùng khi image có công cụ; tuy nhiên một lệnh exec do bạn chọn vẫn có thể thay đổi dữ liệu nếu chứa thao tác ghi, vì vậy chỉ dùng các phép đọc được phê duyệt.

### 16.4. Bốn câu hỏi cần trả lời trước khi kết luận “Docker mất dữ liệu”

1. Docker daemon/context hiện tại **có phải daemon đã chứa dữ liệu trước đó** không?
2. Container/service có còn sử dụng **đúng named volume/bind source** và đúng `Destination` không?
3. Dữ liệu trước đó nằm trong **writable layer bị xóa**, tmpfs, hay storage bền vững?
4. Có thay đổi **backend classic/containerd, Docker Desktop VMM, project name, `data-root` hoặc version image/PGDATA path** không?

Nếu bốn câu hỏi chưa có câu trả lời, đừng restore đè hoặc chạy `prune`. Một container “khởi tạo sạch” không chứng minh dữ liệu cũ đã bị mất khỏi disk; nó có thể đang nhìn vào **một vùng storage khác**.

## 17. Tình huống vận hành: cùng là “file path”, nhưng nguyên nhân khác nhau

### 17.1. Tình huống A — Đã đổi Docker `data-root` nhưng phân vùng `/` vẫn đầy

**Bối cảnh:** Một máy Linux có Docker Engine 29 cài mới, operator đặt Docker daemon `data-root` tại `/mnt/docker-data`. Sau một tuần, các build/pull mới vẫn khiến filesystem `/` báo hết dung lượng.

**Không nên kết luận:** “Docker không dùng cấu hình `data-root`”, hoặc xóa `/var/lib/containerd` trực tiếp.

**Cần kiểm chứng:**

1. Docker context/daemon đúng host chưa?
2. `docker info .DockerRootDir` có thực sự là `/mnt/docker-data` không?
3. `DriverStatus` có cho biết containerd snapshotter không?
4. Cấu hình containerd storage root hiện hành là gì? Có còn ở `/var/lib/containerd` trên root filesystem không?
5. OS disk/inode/BuildKit/logging usage có khớp triệu chứng không?

**Kết luận có điều kiện:** Docker `data-root` và containerd root là hai cấu hình liên quan nhưng **không đồng nhất** khi dùng containerd image store. Cần migration/containerd config theo runbook riêng, không chữa bằng `rm -rf`.

### 17.2. Tình huống B — Compose redeploy làm database “trắng dữ liệu”

**Bối cảnh:**

```text
Lần triển khai trước:
    project = shop_prod
    volume  = shop_prod_dbdata
    target  = /var/lib/postgresql/data

Lần triển khai mới:
    project = shop_production
    volume  = shop_production_dbdata
    target  = /var/lib/postgresql/data
```

Container destination `/var/lib/postgresql/data` **không hề đổi**, nhưng `Source` của mount là **volume khác** do project name thay đổi. PostgreSQL có thể khởi tạo database mới trong volume trống.

**Điều tra an toàn:**

```bash
docker compose ls --all
docker volume ls --filter label=com.docker.compose.project=shop_prod
docker volume ls --filter label=com.docker.compose.project=shop_production
```

Sau đó inspect volume/mount và xác minh database identity bằng công cụ DB đáng tin. **Không tự xoá một trong hai volumes**, không restore đè trước khi hiểu nguồn dữ liệu gốc. Tên container path không cho biết volume identity.

### 17.3. Tình huống C — Developer tìm `/var/lib/docker/volumes` trên macOS

**Bối cảnh:** Developer dùng Docker Desktop trên Mac, chạy `docker volume inspect` thấy `Mountpoint` là đường dẫn Linux nhưng Finder không tìm thấy.

**Nguyên nhân hợp lý:** Docker Linux Engine chạy trong VM, Docker-managed storage được lưu trong **VM disk image**. `Mountpoint` có ý nghĩa đối với daemon/VM, **không phải Finder directory trên macOS**.

**Cách đúng:** Dùng `docker volume inspect`, container mount, `docker cp` hoặc backup tool phù hợp; xem Docker Desktop Settings để xác định disk image location/limit. Không tạo thư mục cùng tên trên Mac rồi coi như Docker tự chuyển dữ liệu sang đó; cũng không move/xóa VM disk image tùy tiện.

### 17.4. Tình huống D — Bind mount thư mục rỗng làm file image biến mất

**Bối cảnh:** Image có `/etc/myapp/default.yaml`, container chạy không mount hoạt động. Sau khi thêm `- ./config:/etc/myapp:ro`, app báo không tìm thấy file.

**Nguyên nhân hợp lý:** Host `./config` đang rỗng hoặc sai đường dẫn, được mount che toàn bộ directory `/etc/myapp` của image. File image vẫn có trong layers nhưng không nhìn thấy ở mount target.

**Cách đúng:** Kiểm tra effective Compose config/path và nội dung host source, sau đó đặt mount ở đúng subpath hoặc cung cấp file cần thiết. Tránh kết luận app image build sai hoặc xóa image layers để “đỡ che”.

### 17.5. Tình huống E — API tạo file `/data/report.csv`, xóa container thì file mất

**Bối cảnh:** Một API ghi báo cáo dưới `/data/report.csv` nhưng Compose file **không có mount** tại `/data`. CI deploy phiên bản mới, recreate container và không còn tìm thấy báo cáo.

**Nguyên nhân:** Dữ liệu nằm trong **container writable layer**, bị loại khi container bị xóa. Không phải Docker “bỏ qua data-root”; đó là thiết kế lifecycle của writable layer.

**Hướng sửa:** Chuyển state có giá trị sang named volume, bind path được quản lý hoặc object storage. Backup/migration dữ liệu cũ cần thực hiện trước khi xóa container còn giữ state. Với file đã mất cùng container và không có backup, không có lệnh Docker API chung đảm bảo khôi phục.

### 17.6. Tình huống F — Disk usage tăng nhưng `docker images` không lớn

**Bối cảnh:** Dùng `docker ps --size` thấy writable layer vài MB, `docker image ls` không có image khổng lồ, nhưng filesystem chứa Docker data gần đầy.

**Những khu vực cần kiểm tra thêm:**

- Named/anonymous volumes, nhất là database và files upload.
- Container stdout/stderr logs theo logging driver.
- BuildKit/buildx caches và builder instances.
- Containerd content/snapshot root ở backend mới.
- Host bind paths nằm trên chính filesystem đó.
- Deleted files vẫn còn open bởi process, filesystem snapshots, inodes và OS data không thuộc Docker Engine.

**Cách đúng:** Dùng `docker system df -v` kết hợp logging/config/host storage metrics, phân loại owner trước khi dọn. Không dựa riêng vào image size hoặc container writable size.

### 17.7. Tình huống G — Rootless Docker “mất containers” sau khi đổi user/context

**Bối cảnh:** Operator đăng nhập user khác hoặc chuyển Docker context từ rootless sang rootful, thấy danh sách containers/volumes trống.

**Nguyên nhân có thể:** Hai daemons sử dụng **data directories/socket endpoints khác nhau**, quản lý hai bộ Docker objects độc lập. `~/.local/share/docker` của user A không phải `/var/lib/docker` của rootful daemon hoặc data-root của user B.

**Điều tra:** Xác định user, context, DockerRootDir, rootless SecurityOptions và endpoint trước/sau. Không copy/chown directories rootless giữa users bằng quyền root mà chưa có runbook migration được hỗ trợ.

### 17.8. Những điểm chung rút ra

| Dạng lỗi | Biến số thường bị bỏ quên |
| --- | --- |
| “Data biến mất” | Container lifecycle, volume name, project name, backend/context |
| “Docker ở sai thư mục” | Rootful/rootless/Desktop/remote, data-root vs containerd root |
| “File trong image biến mất” | Bind/volume mount obscuring |
| “Host đầy đĩa” | Logs, caches, volumes, containerd root, bind paths/inodes |
| “Permission denied” | Source owner/ACL, runtime UID/GID, read-only, SELinux/userns |
| “Backup không restore được” | Không nhất quán, backend/major version/keys/host mismatch |

Thói quen quan trọng nhất: **quan sát data owner và mount mapping trước khi thay đổi**. Một path duy nhất không đủ để xác định nguyên nhân.

## 18. Bài tập vận dụng và tự kiểm tra

### Bài tập A — Đọc chính xác ba đường dẫn

Giả sử container có `.Mounts`:

```json
[
  {
    "Type": "bind",
    "Source": "/srv/team-a/config",
    "Destination": "/etc/service",
    "RW": false
  },
  {
    "Type": "volume",
    "Name": "team_a_dbdata",
    "Source": "/var/lib/docker/volumes/team_a_dbdata/_data",
    "Destination": "/var/lib/postgresql/data",
    "RW": true
  }
]
```

Đây là **metadata minh họa** cho local Linux volume driver, không phải output mặc định ở mọi backend. Trả lời:

1. `/srv/team-a/config` nằm ở host nào khi Docker context là remote?
2. `/etc/service` và `/var/lib/postgresql/data` thuộc góc nhìn filesystem nào?
3. `RW=false` nói gì, và **không** nói gì về encryption/backup?
4. Tại sao ứng dụng không nên tự mở `/var/lib/docker/volumes/team_a_dbdata/_data`?
5. Nếu volume driver là remote hoặc Docker Desktop, `Source` có còn truy cập được nguyên dạng trên laptop không?

**Gợi ý:** Bắt đầu từ **daemon identity**, sau đó đọc `Type`, `Source`, `Destination`, `RW`.

### Bài tập B — Phân biệt `data-root` và containerd root

Một Linux Docker Engine 29 cài mới báo:

```text
DockerRootDir=/mnt/docker-data
DriverStatus=[[driver-type io.containerd.snapshotter.v1]]
```

Host có hai filesystem:

```text
/mnt/docker-data  còn nhiều dung lượng
/                sắp đầy
```

Hãy giải thích vì sao Docker vẫn có thể gây đầy `/` khi pull/build image và các thông số nào cần kiểm tra. Đề xuất một kế hoạch **không phá dữ liệu** để điều chỉnh containerd root theo tài liệu và maintenance window.

**Gợi ý:** `data-root` không tự di chuyển image/snapshot data của containerd image store.

### Bài tập C — Dự đoán lifecycle của bốn file

Container lab chứa:

```text
/layer/a.txt    writable layer
/volume/b.txt   named volume
/host/c.txt     bind host directory
/tmpfs/d.txt    tmpfs
```

Hãy lập ma trận:

1. `docker restart` cùng container.
2. `docker stop` rồi `docker start` cùng container.
3. `docker rm` rồi tạo **container mới** với cùng image nhưng không gắn volume.
4. `docker rm` rồi tạo container mới **gắn lại đúng volume và bind source**.
5. Xóa named volume sau khi chắc chắn không được dùng.

**Gợi ý:** Writable layer gắn container, volume gắn storage resource, bind gắn host source, tmpfs chỉ tạm thời.

### Bài tập D — File image bị che khuất

Image chứa `/app/config/default.json`. Operator bind mount host `./config` rỗng vào `/app/config` rồi khởi động app; file không còn nhìn thấy.

Giải thích:

- File image đã bị xóa khỏi layer chưa?
- File mới cần xuất hiện ở đâu nếu giữ nguyên bind mount?
- Nếu bỏ bind mount và recreate container, điều gì thay đổi?
- Named volume mới mount vào cùng target có behavior populate gì, và giới hạn nào?

### Bài tập E — Nhầm client host với daemon host

Một developer ở laptop có `/Users/dev/app-data`, Docker context trỏ tới Linux server. Developer chạy một command yêu cầu source bind `/Users/dev/app-data`, target `/data`.

Tại sao Docker remote daemon có thể báo source không tồn tại? `docker compose config` thành công có đủ chứng minh source mount hợp lệ trên remote host không? Nêu giải pháp phù hợp như provision source trên daemon, chuyển dữ liệu có kiểm soát, dùng registry/object storage hoặc một cơ chế shared storage được quản lý.

### Bài tập F — Tại sao `docker ps --size` không khớp `df -h`?

Một container có writable size 2 MiB, nhưng Docker host đã dùng 200 GiB:

- 150 GiB database ở named volume.
- 20 GiB stdout/stderr logs.
- 20 GiB build cache.
- 10 GiB image/snapshot data hoặc metadata khác.

Hãy giải thích từng category nằm ngoài số 2 MiB như thế nào. Những lệnh Docker/OS nào giúp quan sát, và tại sao không dùng `rm -rf /var/lib/docker/...`?

### Bài tập G — Docker Desktop và VM disk image

Một người dùng macOS chạy `docker volume inspect cachedata` thấy `Mountpoint=/var/lib/docker/volumes/cachedata/_data` nhưng Finder không có path đó.

Hãy giải thích lớp VM và disk image, đường dữ liệu được container nhìn thấy, nơi cần xem Disk image location và vì sao không di chuyển disk image khi Docker Desktop đang chạy. Phân biệt host directory dùng làm **bind mount** với directory của **named volume** trong Linux VM.

### Bài tập H — Rootless, Docker client config và daemon data

Phân biệt:

```text
~/.docker
~/.config/docker
~/.local/share/docker
$XDG_RUNTIME_DIR/docker.sock
```

Cái nào thuộc Docker CLI config/contexts? Cái nào thường là rootless daemon config, data directory, socket? Vì sao chuyển từ rootless context sang rootful context có thể làm danh sách containers thay đổi?

### Bài tập I — `docker export` có lưu database volume không?

Một nhóm dùng:

```bash
# Minh họa câu lệnh, không cần thực hiện:
docker export db-container > db-container.tar
```

và tin rằng đã có backup database vì data directory được gắn named volume. Hãy giải thích vì sao giả định này sai. Đề xuất PostgreSQL-aware backup, kiểm chứng restore và khác biệt giữa image export và data volume backup.

### Bài tập J — Di chuyển `data-root` production

Bạn được giao chuyển storage của Docker daemon sang disk mới. Hãy liệt kê ít nhất 10 bước preflight/migration/verification quan trọng; đặc biệt đề cập `containerd image store`, volumes, bind mounts, UID/GID/SELinux, backup, downtime, open writes và rollback.

Vì sao không thể “đổi một dòng trong `daemon.json` rồi tự tin xóa thư mục `/var/lib/docker` cũ”?

### Bài tập K — Xử lý permission denied ở bind mount

Container chạy non-root UID 10001. File host source thuộc UID 0, mode `0600`; bind target `/config/key.pem` read-only. App báo không đọc được.

Hãy giải thích các yếu tố owner/mode, UID/GID mapping, SELinux/AppArmor, rootless Docker. Đề xuất chiến lược secret provisioning/permissions phù hợp mà **không** chạy `--privileged`, `chmod 777`, hoặc cấp raw Docker socket.

### Bài tập L — Thay log driver và kiểm soát disk growth

Daemon dùng `json-file` và chưa cấu hình rotation. Một service log nhiều GB/ngày. Hãy:

1. Đọc logging driver của daemon và container.
2. Đề xuất `max-size`/`max-file` hợp lý theo retention/SLO và central logging.
3. Giải thích vì sao thay default log driver không tự thay cấu hình mọi containers đang tồn tại.
4. Nêu cách validation và lý do không chỉnh/truncate daemon-owned JSON log file thủ công.

### Bài tập M — Kiểm tra an toàn dữ liệu khi đổi project name

Compose có:

```yaml
name: orders_dev
services:
  db:
    image: postgres:17-alpine
    volumes:
      - data:/var/lib/postgresql/data
volumes:
  data: {}
```

Sau đó đổi top-level `name:` thành `orders_test`. Dự đoán volume name cũ/mới trong cấu hình mặc định, giải thích vì sao database có thể trống dù destination vẫn giống nhau. Nêu các lệnh **chỉ đọc** để tìm lại volume cũ; không xóa, prune hoặc restore đè khi chưa xác minh.

### Bài tập N — Phân loại nhận định đúng/sai

| Nhận định | Đánh giá |
| --- | --- |
| “`DockerRootDir` luôn là một thư mục trên máy chạy Docker CLI.” | **Sai** với remote/Desktop contexts |
| “`/app/data` trong container bắt buộc là `/app/data` trên host.” | **Sai** |
| “`docker volume inspect` trả `Mountpoint` từ volume driver/daemon.” | **Đúng** |
| “Named volume mặc định persist sau container remove nếu không bị xóa riêng.” | **Đúng**, trong phạm vi storage backend phù hợp |
| “Writables layer tồn tại vĩnh viễn sau khi xóa container.” | **Sai** |
| “Trên Engine 29 fresh install, containerd image store có thể dùng root riêng.” | **Đúng** |
| “Đổi `data-root` cũng tự đổi containerd root.” | **Sai** với containerd image store |
| “`docker ps --size` đo cả database volume và mọi logs.” | **Sai** |
| “Mount bind trỏ tới source ở Docker daemon host.” | **Đúng**; Docker Desktop có lớp file sharing hỗ trợ |
| “`tmpfs` dành cho dữ liệu database cần sống sau restart.” | **Sai** |
| “`docker export` luôn bao gồm data volumes được mount.” | **Sai** |
| “Một file tồn tại trong image có thể bị mount che ở container.” | **Đúng** |
| “Có volume nghĩa là đã backup.” | **Sai** |
| “`docker system prune` là cách an toàn nhất để chữa mọi lỗi storage.” | **Sai** |

### Tiêu chí hoàn thành bài

| Năng lực | Bằng chứng đạt |
| --- | --- |
| Nhận diện daemon | Biết `docker context show` và `DockerRootDir` thuộc daemon hiện tại |
| Phân biệt backend | Phân tích classic overlay2 và containerd image store từ Engine metadata |
| Hiểu filesystem | Giải thích image layers, writable layer, mount namespace, virtual filesystems |
| Hiểu mount mapping | Đọc `Type`/`Source`/`Destination`/`RW` trong `docker inspect` |
| Hiểu volume | Tìm volume `Name`/`Mountpoint` qua Docker API mà không sửa trực tiếp |
| Hiểu bind | Phân biệt source daemon host với container target và client machine |
| Hiểu tmpfs | Giải thích dữ liệu mất khi container stop/restart |
| Thực hành | Kiểm chứng 4 lifecycle bằng lab không có dữ liệu thật |
| Ranh giới bảo mật | Không cấp raw daemon storage/socket cho app không tin cậy |
| Vận hành dung lượng | Biết `docker system df -v` và các vùng chưa được đo đầy đủ |
| Backup | Không nhầm volume/`docker export` với backup nhất quán |
| Migration | Biết data-root/containerd root/permissions và rollback |
| Điều tra | Xác định đúng tầng lỗi trước khi xóa/sửa data |

## 19. Checklist vận hành Docker storage trước khi thay đổi hạ tầng

Một checklist chỉ có giá trị khi mỗi kết luận có **bằng chứng và đúng daemon/context**.

| Kiểm tra | Câu hỏi | Bằng chứng/nguồn |
| --- | --- | --- |
| Docker context | Có đang điều khiển đúng Docker daemon và host không? | `docker context show`, `docker version` |
| Installation mode | Rootful, rootless, Desktop VM hay remote? | Daemon info/config và host owner |
| Docker `data-root` | DockerRootDir đang là path nào? Có tùy biến không? | `docker info --format '{{.DockerRootDir}}'` |
| Image store backend | Classic graphdriver hay containerd snapshotter? | Docker version, `.Driver`, `.DriverStatus` |
| Containerd root | Image contents/snapshots thực sự ở đâu khi dùng backend mới? | Containerd config, storage backend evidence |
| Root filesystem capacity | Filesystem nào còn bao nhiêu bytes/inodes? | OS/VM disk usage, quotas và alerts |
| Image layers | Có image/cache nào shared/unused không? | `docker system df -v`, builder inventory |
| Container writable layer | Có business data bị ghi vào layer không? | `docker container diff`, app config, `ps --size` |
| Logs | Logging driver/retention/rotation có hợp lý? | `docker info .LoggingDriver`, container `LogConfig` |
| Named volumes | Volume owner, name, driver, scope, mountpoint đã rõ? | `docker volume inspect`, labels |
| Anonymous volumes | Có volume không rõ owner/lifecycle cần review? | Volume inventory và references |
| Bind mounts | Source thuộc daemon host nào, đúng path/owner/ACL? | Container `.Mounts`, Compose config, host config |
| tmpfs | App có nhầm dữ liệu tạm thành dữ liệu cần persist? | Runtime mounts, app storage policy |
| Image mount obscuring | Mount có che file image cần thiết? | `.Mounts` và lab verification |
| Project identity | `-p`/`name:`/`external` có thay volume name không? | `docker compose config`, labels/resources |
| Secrets | Có secrets trong images, logs, daemon storage hay backup? | Supply-chain/secret scanning và review |
| Database consistency | Backup có application-consistent và restore test? | DB backup logs + restore rehearsal |
| Storage migration | Có phương án riêng cho DockerRootDir/containerd root? | Change plan, host/backend version |
| Security | Ai có quyền Docker API, host paths và data-root? | Unix ACL/IAM, daemon access review |
| Rollback | Có thể khôi phục ứng dụng và data đúng RPO/RTO không? | Backup và runbook đã thử |

### 19.1. Preflight cho một thao tác “dọn đĩa”

**Không** bắt đầu bằng prune. Hãy ghi nhận:

```text
Host/daemon/context được duyệt: __________________________
Docker Root Dir / backend: ______________________________
containerd root (nếu dùng): ______________________________
FS đang đầy / quota / inode: _____________________________
Image/cache/container/volume/log category gây tăng: ______
Resource owner / business dependency: ____________________
Backup/restore tested: ___________________________________
Change window + rollback owner: __________________________
Lệnh Docker API dự kiến và scope xóa: ____________________
Sau thay đổi, phép kiểm chứng ứng dụng + dữ liệu: __________
```

Chỉ khi xác minh resource được phép xóa và dữ liệu không còn cần thiết (hoặc có backup/recovery phù hợp) mới xem xét lệnh cleanup theo policy.

### 19.2. Preflight cho đổi storage path hoặc di chuyển Docker host

Tách ba thứ:

1. **Cấu hình daemon/runtime:** `data-root`, containerd root, logging, storage driver/snapshotter, rootless/permissions.
2. **Dữ liệu của ứng dụng:** volumes, bind-mounted files, external storage, databases, secrets/backup.
3. **Mô hình triển khai:** Compose files, project name, images, networks, ports, environment, healthchecks, registry access.

Di chuyển một thứ **không tự di chuyển hai thứ còn lại**. Một host mới có đúng image nhưng thiếu DB volume vẫn chưa có state. Một volume đã restore nhưng đường kết nối/secrets chưa đúng cũng không làm ứng dụng hoạt động. Đổi storage backend mà không migrate image references đúng có thể làm CLI thấy empty image list dù bytes cũ vẫn trên disk.

### 19.3. Quy trình xác nhận sau migration

```text
Context/host đúng
    ↓
Docker Engine + containerd backend khỏe
    ↓
DockerRootDir / containerd root như kế hoạch
    ↓
Images/container inventory hợp lý
    ↓
Volume/bind mounts đúng Source, Destination, RW
    ↓
Ứng dụng start và healthchecks đạt
    ↓
App đọc/ghi đúng dữ liệu bằng credential/role mong đợi
    ↓
Backup, logs, monitoring và rollback còn hoạt động
```

Nếu bất kỳ bước nào không đạt, **giữ bản sao/nguồn data cũ** và điều tra theo kế hoạch trước khi chuyển tiếp hoặc dọn storage.

## 20. Kết luận

Docker không cung cấp một phép ánh xạ đơn giản kiểu “mọi file `/data` trong container nằm ở `/var/lib/docker/data` trên host”. Một container nhìn thấy root filesystem được tạo từ image layers và writable layer, **cộng các mounts** như volumes, bind mounts và tmpfs. Đường dẫn container là **destination của mount namespace**; muốn biết dữ liệu thực sự thuộc nguồn nào cần xem mount type, source, daemon host và storage backend.

Trên Linux rootful, Docker daemon thường có `data-root=/var/lib/docker`, nhưng **Docker Engine 29.0+ cài mới dùng containerd image store** có thể lưu image contents và snapshots ở **containerd root riêng** như `/var/lib/containerd`. Linux rootless, Docker Desktop và Windows có đường dẫn/mô hình khác. Do đó đừng sử dụng kiến thức về một path mặc định để đoán vị trí dữ liệu ở mọi host và version; luôn bắt đầu bằng `docker context show`, `docker info` và storage backend metadata.

**Named volumes** tách dữ liệu khỏi container writable layer, **bind mounts** đưa host paths vào container, **tmpfs** giữ dữ liệu tạm, còn **image/writable layers** phục vụ packaging và vòng đời container. Persistent volume **không tự là backup**, read-only mount **không tự là encryption**, và size của writable layer **không phải tổng dung lượng Docker**. Logs, BuildKit caches, containerd snapshots và Docker Desktop VM disk image đều cần được xét đúng phạm vi.

Quy trình vận hành an toàn là **xác định đúng daemon → phân loại data → kiểm tra mounts/ownership/backend → đo dung lượng → backup/restore có kiểm chứng → thay đổi có kế hoạch → xác minh lại**. Không tự xóa hoặc chép sửa directories nội bộ của Docker/containerd chỉ vì chúng trông như những thư mục bình thường trên host.

## Tài liệu tham khảo

Các tài liệu chính thức dưới đây là nguồn để đối chiếu đặc tính theo **Engine version, storage backend và OS/VMM** cụ thể. Khi Docker cập nhật storage implementation, luôn kiểm tra tài liệu của phiên bản daemon thực tế trước khi thao tác.

- [Docker Docs — Docker daemon configuration overview](https://docs.docker.com/engine/daemon/): default data directory cho Linux/Windows, `data-root` và lưu ý containerd image store.
- [Docker Docs — containerd image store with Docker Engine](https://docs.docker.com/engine/storage/containerd/): Docker Engine 29+, snapshotters, separate containerd storage root và backend switching.
- [Docker Docs — Docker Engine 29 release notes](https://docs.docker.com/engine/release-notes/29/): containerd image store mặc định trên fresh installs từ 29.0, thay đổi và compatibility.
- [Docker Docs — Storage overview](https://docs.docker.com/engine/storage/): image/container layers, volumes, bind mounts, tmpfs và lựa chọn persistence.
- [Docker Docs — Storage drivers](https://docs.docker.com/engine/storage/drivers/): copy-on-write, image layers và classic drivers.
- [Docker Docs — Select a storage driver](https://docs.docker.com/engine/storage/drivers/select-storage-driver/): backend snapshotters vs classic storage drivers theo host.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): named/anonymous volumes, mount data, backup/restore và lifecycle.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host source vs container target, remote daemon, mount obscuring và permissions.
- [Docker Docs — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): temporary in-memory mounts và lifecycle.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/), [Rootless mode tips](https://docs.docker.com/engine/security/rootless/tips/): rootless data directory, socket và daemon configuration.
- [Docker Docs — Docker Desktop Settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/): VM resources, file sharing và disk image location.
- [Docker Docs — Docker Desktop for Linux FAQs](https://docs.docker.com/desktop/troubleshoot-and-support/faqs/linuxfaqs/): `desktop-linux` context và VM disk image semantics.
- [Docker Docs — Docker Desktop for Mac FAQs](https://docs.docker.com/desktop/troubleshoot-and-support/faqs/macfaqs/): storage trong Linux VM disk image và cách đổi location an toàn.
- [Docker Docs — Docker Desktop backup and restore](https://docs.docker.com/desktop/settings-and-maintenance/backup-and-restore/): backup/restore dữ liệu VM/disk image.
- [Docker Docs — Docker system df](https://docs.docker.com/reference/cli/docker/system/df/): thống kê Docker disk usage và `--verbose`.
- [Docker Docs — Docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/): `Driver`, `Name`, `Mountpoint`, `Scope`.
- [Docker Docs — Docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): cấu hình container, mounts, graph driver metadata và state.
- [Docker Docs — Docker container diff](https://docs.docker.com/reference/cli/docker/container/diff/): các thay đổi trong container filesystem.
- [Docker Docs — Docker container export](https://docs.docker.com/reference/cli/docker/container/export/): export container filesystem và giới hạn về mounted volumes.
- [Docker Docs — Docker image save](https://docs.docker.com/reference/cli/docker/image/save/): export image layers/metadata, không thay volume backup.
- [Docker Docs — Docker Compose volumes reference](https://docs.docker.com/reference/compose-file/volumes/): project-scoped volume names, external volumes và driver options.
- [Docker Docs — Docker Compose config](https://docs.docker.com/reference/cli/docker/compose/config/): mô hình Compose sau merge/interpolation và đường dẫn host.
- [Docker Docs — Configure logging drivers](https://docs.docker.com/engine/logging/configure/): daemon/container logging drivers, default `json-file`, rotation.
- [Docker Docs — Local file logging driver](https://docs.docker.com/engine/logging/drivers/local/): quản lý file logs, rotation và cảnh báo không sửa file trực tiếp.
- [Docker Docs — Build cache management](https://docs.docker.com/build/cache/): cơ chế BuildKit cache và dọn theo builder/lifecycle.
