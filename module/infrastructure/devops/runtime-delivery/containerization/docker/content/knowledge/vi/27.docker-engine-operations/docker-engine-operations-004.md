# Phân biệt storage driver, image store và volume driver

Một Docker host có thể có hàng chục image, nhiều container và những volume chứa dữ liệu quan trọng. Khi ổ đĩa đầy, ứng dụng mất dữ liệu sau khi recreate, hoặc `docker image ls` bỗng trống sau khi thay cấu hình Engine, câu hỏi thường xuất hiện là: **Docker đang lưu cái gì, ở đâu, và thành phần nào quản lý nó?**

Ba thuật ngữ dễ bị dùng lẫn nhau:

- **Storage driver** theo kiến trúc Docker cổ điển: quản lý **các image layers và writable layer của container**; ví dụ `overlay2`, `btrfs`, `zfs`, `vfs`.
- **Image store**: backend giữ **image objects/metadata và dữ liệu layer** mà Docker dùng để pull, build, lưu, tra cứu và chạy image. Docker hiện có **classic image store** dùng graph/storage drivers và **containerd image store** dùng **content store + snapshotters**.
- **Volume driver**: quản lý **volumes dành cho dữ liệu ứng dụng**, độc lập với writable layer của container; mặc định thường là `local`, ngoài ra có thể sử dụng volume plugins.

**Một volume dùng driver `local` không có nghĩa Docker Engine đang dùng storage driver `local`.** Một máy dùng `overlay2` hoặc containerd `overlayfs` cho image vẫn có thể dùng `local` cho hàng chục named volumes.

Bài thuộc chương **Vận hành Docker Engine** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Kiến thức kết nối Docker Engine, image/container, Dockerfile/BuildKit, Compose, persistent storage và bảo mật: hiểu ba lớp này giúp phân loại sự cố dung lượng, giữ dữ liệu đúng vòng đời, lựa chọn backend và tránh những thao tác xóa hoặc di chuyển dữ liệu nguy hiểm.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Chỉ ra **image layer**, **container writable layer** và **mounted volume** nằm ở các vòng đời khác nhau.
2. Phân biệt classic storage driver (`overlay2`, `vfs`, `btrfs`, `zfs`) với containerd snapshotter (`overlayfs` và các backend khác).
3. Giải thích vì sao **containerd image store** có thể giữ multi-platform image indices và build attestations, trong khi classic image store không hỗ trợ những đối tượng đó theo cùng cách.
4. Đọc `docker info`, đặc biệt `Storage Driver` và `driver-type`, để xác định **backend thật** của Docker daemon.
5. Đọc `docker volume inspect` để biết volume name, `Driver`, `Scope`, `Options` và mountpoint nếu có.
6. Giải thích `volume driver: local` khác với bind mount, tmpfs, filesystem host và remote/plugin volume.
7. Tạo một lab chứng minh file ở **container layer biến mất khi container bị xóa**, trong khi dữ liệu trong **named volume tồn tại**.
8. Hiểu ảnh hưởng của Docker Engine 29+, Docker Desktop, rootless mode, `data-root` và chuyển đổi image store.
9. Phân tích disk usage, backup, retention, plugin permissions và các rủi ro khi dùng `prune` hoặc `down -v`.
10. Xây dựng checklist chẩn đoán mà **không chỉnh sửa trực tiếp** thư mục dữ liệu nội bộ của Docker.

**Phạm vi chính:** Docker Engine chạy Linux containers. Windows-native containers, Docker Desktop VM, rootless daemon và remote Docker context có chi tiết on-disk khác nhau; các đường dẫn Linux chỉ là ví dụ có điều kiện.

## 2. Ba mặt phẳng lưu trữ trong một container

~~~mermaid
flowchart TD
    APP["Ứng dụng trong container"] --> FS["Container filesystem view"]
    IMG["OCI image: manifest/config/layers"] --> IS["Image store"]
    IS --> SNAP["Snapshotter hoặc classic storage driver"]
    SNAP --> LOWER["Image readonly layers"]
    SNAP --> UPPER["Container writable layer"]
    LOWER --> FS
    UPPER --> FS
    VOL["Docker volume<br/>driver: local/plugin"] --> MOUNT["Mount tại /data"]
    BIND["Bind mount từ host path"] --> BM["Mount tại /config"]
    TMP["tmpfs memory-backed"] --> TM["Mount tại /tmp"]
    MOUNT --> FS
    BM --> FS
    TM --> FS
~~~

Sơ đồ là **mô hình logic**. Nó không mô tả nguyên văn cấu trúc thư mục của mọi backend. Điểm cần nhớ:

- **Image layers** là thành phần của artifact được pull/build; nhiều containers có thể dùng chung lớp image bất biến.
- **Writable layer** là phần thay đổi của một container; nó thường bị bỏ khi container bị xóa/recreate.
- **Volume** là một object có vòng đời riêng, được gắn vào đường dẫn bên trong container; Docker quản lý object đó qua volume driver.
- **Bind mount** trực tiếp tham chiếu source path ở host; Docker không tạo named volume object qua volume driver cho nó.
- **tmpfs** giữ dữ liệu tạm trong RAM/swap theo semantics hệ thống; không trở thành persistent volume.

Một đường dẫn xuất hiện bên trong container, ví dụ `/data`, **chưa đủ để biết dữ liệu thực sự nằm ở image layer, writable layer, volume, bind mount hay tmpfs**. Phải xem cấu hình mount thực tế.

### 2.1. Ví dụ /app, /tmp và /data

Giả sử image chứa file `/app/release.txt`, app ghi log tạm vào `/tmp/worker.log`, rồi lưu đơn hàng vào named volume mount ở `/data`:

| Đường dẫn trong container | Nguồn dữ liệu ví dụ | Vòng đời kỳ vọng |
| --- | --- | --- |
| `/app/release.txt` | File đã `COPY`/`RUN` khi build image | Theo image artifact; không đổi khi container bị recreate từ cùng image |
| `/tmp/worker.log` | Writable layer nếu không có mount đè lên `/tmp` | Theo container; có nguy cơ mất khi recreate/remove |
| `/data/orders.db` | Named volume `orders-data` | Theo volume; có thể giữ khi container cũ bị xóa |
| `/etc/app/config.yml` | Bind mount file từ host | Theo file trên host; thay đổi ngoài container có thể tác động ngay |
| `/run/cache` | tmpfs nếu được mount tại đây | Tạm thời; không dùng để giữ dữ liệu bền vững |

**Đừng quyết định nơi lưu dữ liệu bằng tên thư mục**. `/var/lib/postgresql/data` có thể vô tình nằm trên container writable layer nếu volume bị khai báo sai; `/tmp` cũng có thể là tmpfs nếu được cấu hình.

## 3. Storage driver cổ điển: image layers và container writable layer

Theo kiến trúc **classic Docker image store**, một **storage driver** (thường còn gọi graphdriver) quản lý việc kết hợp các filesystem layers của image và writable layer của container.

Ví dụ:

- `overlay2`: dựa trên OverlayFS, dùng copy-on-write.
- `btrfs`/`zfs`: tận dụng tính năng snapshot và dữ liệu của filesystem tương ứng trong cấu hình hỗ trợ.
- `vfs`: dùng deep copy thay vì copy-on-write; đơn giản nhưng tốn disk hơn cho nhiều workloads.
- `fuse-overlayfs`: có vai trò ở một số môi trường rootless/host chưa hỗ trợ `overlay2` rootless phù hợp.

Đây là những tên ở **mặt phẳng image/container filesystem**, không phải lựa chọn để lưu dữ liệu Postgres trong một persistent volume.

### 3.1. OverlayFS và copy-on-write

~~~mermaid
flowchart TD
    F["Container thấy filesystem hợp nhất"] --> M["merged"]
    L1["Image layer A<br/>lowerdir"] --> M
    L2["Image layer B<br/>lowerdir"] --> M
    U["Writable container layer<br/>upperdir"] --> M
    W["Ghi file đã nằm ở lower layer"] --> C["Copy-up vào upperdir khi cần"]
    C --> U
~~~

Với classic `overlay2`, các khái niệm thường gặp:

- `lowerdir`: các lớp dữ liệu bên dưới, thường chỉ đọc.
- `upperdir`: lớp writable riêng của container.
- `merged`: góc nhìn hợp nhất các lớp.
- `workdir`: thư mục trợ giúp OverlayFS.

Khi sửa một file vốn ở image layer, OverlayFS có thể **copy-up** file vào writable layer trước khi ghi. Việc ghi thay đổi **không sửa trực tiếp image layer dùng chung**. Khi container bị remove, writable layer của container có thể bị bỏ đi; image còn nguyên.

### 3.2. Vì sao database không nên ghi trực tiếp vào writable layer?

- Writable layer gắn với vòng đời container; recreate có thể làm mất thay đổi không nằm ở volume.
- Cơ chế copy-on-write và layer semantics có thể phát sinh overhead cho workloads ghi nhiều.
- Backup/snapshot/lifecycle dữ liệu khó quản lý đúng hơn so với volume hoặc storage backend được thiết kế.
- Cần tách **artifact application** khỏi **persistent business state** để rollback image không vô tình xóa dữ liệu.
- Không phải storage driver nào cũng có cùng tính năng/quota và hỗ trợ backing filesystem.

Vì vậy, **dữ liệu nghiệp vụ cần tồn tại lâu dài phải được thiết kế trên volume, bind mount đã kiểm soát hoặc storage service thích hợp**, không dựa vào writable layer của container.

### 3.3. Storage driver có thể khác nhau giữa hosts

Classic `overlay2` yêu cầu kernel/filesystem phù hợp. Một số cấu hình XFS cần `d_type`/ftype support. `btrfs`/`zfs` yêu cầu filesystem và quản trị tương ứng. Trong những điều kiện đặc biệt, `vfs` hoạt động đơn giản nhưng deep copy chậm và chiếm nhiều dung lượng.

**Không đổi driver chỉ vì nghe tên một driver có tốc độ cao hơn.** Hãy kiểm tra distro, kernel, backing filesystem, workload, khả năng sao lưu và hướng dẫn tương thích của Docker Engine version thực tế.

## 4. Image store: backend giữ image metadata, content và snapshots

Một **image** không chỉ là một thư mục đã giải nén. Trong mô hình OCI, image có manifest hoặc image index, image configuration, descriptors và content blobs/layers. Image store tổ chức chúng để Docker pull, list, inspect và chạy container.

Hai họ backend quan trọng:

| Khía cạnh | Classic image store | containerd image store |
| --- | --- | --- |
| Quản lý image/container filesystem | Classic storage/graph driver như `overlay2` | containerd **content store + snapshotters** |
| Tên thường thấy trong `docker info` | `Storage Driver: overlay2` | `Storage Driver: overlayfs` và `driver-type: io.containerd.snapshotter.v1` |
| Multi-platform OCI index/manifest list lưu cục bộ | Hạn chế; không lưu index đa nền tảng theo cách mới | Hỗ trợ image indices đa nền tảng |
| Provenance/SBOM attestations gắn index | Không giữ theo định dạng hiện đại tương ứng | Hỗ trợ index/attestation artifacts |
| Vị trí lưu mặc định Linux | Chủ yếu dưới Docker data-root, thường `/var/lib/docker` | Image contents/container snapshots thường dưới `/var/lib/containerd`; Docker volumes/configs vẫn ở Docker data-root |
| Engine mặc định | Thường gặp ở bản cài cũ đã nâng cấp | **Docker Engine 29+ cài mới** mặc định dùng containerd store, theo Docker Docs |
| Tác động khi đổi backend | Images/containers cũ có thể không hiển thị | Chuyển lại backend cũ có thể thấy dữ liệu cũ nếu chưa bị xóa |

**Không suy ra backend chỉ từ phiên bản Docker CLI.** Docker daemon có thể là bản nâng cấp giữ `overlay2`, Docker Desktop có cấu hình riêng, hoặc CLI đang trỏ tới host từ xa.

### 4.1. Containerd image store không phải một “volume driver mới”

Trong containerd backend:

- **Content store** lưu content blobs/metadata của image theo cách content-addressed.
- **Snapshotter** quản lý các snapshot/unpacked filesystem dùng để chạy image/container.
- **Volume driver** vẫn là lớp Docker volume riêng, ví dụ `local` hoặc plugin.

Tên snapshotter `overlayfs` và classic driver `overlay2` có liên hệ công nghệ OverlayFS, nhưng **không nên coi chúng là cùng một implementation và cùng layout thư mục trên disk**.

### 4.2. Docker Engine 29.0 trở lên có thay đổi mặc định

Theo tài liệu Docker Engine hiện hành:

- **Cài đặt mới của Docker Engine 29.0+** mặc định dùng **containerd image store**, trừ một số cấu hình ngoại lệ.
- **Máy nâng cấp** từ Engine cũ có thể tiếp tục dùng classic storage driver (`overlay2`) cho tới khi được chuyển đổi.
- **Docker Desktop** quản lý lựa chọn backend trong cơ chế của Desktop; đừng cố chỉnh Docker daemon files như một Linux host thường.
- `userns-remap` có giới hạn tương thích với containerd image store trong những phiên bản Engine được tài liệu mô tả; cần kiểm tra trước migration.

**Không có quy tắc “Engine 29 thì luôn containerd store”**. Hãy **đọc `docker info` của daemon thực tế**.

### 4.3. Tại sao containerd store hữu ích cho BuildKit?

BuildKit/Buildx có thể tạo:

- OCI image **index** chứa nhiều platform image manifests.
- Provenance attestations (thông tin nguồn và quá trình build).
- SBOM attestations (inventory thành phần phần mềm).

Classic image store không hỗ trợ lưu các image indices/attestations theo cách containerd store hỗ trợ. Vì thế, một workflow `docker buildx build --platform linux/amd64,linux/arm64 --load` trên backend classic có thể không có khả năng lưu trọn output như kỳ vọng.

**Cần phân biệt Buildx builder driver** (ví dụ `docker`, `docker-container`) **với Docker image store**. Một builder dùng driver `docker-container` có thể build và **push** multi-platform image lên registry dù local Docker Engine đang dùng classic store. Nhưng điều đó không có nghĩa classic local image store tự hỗ trợ nạp toàn bộ multi-platform index.

### 4.4. Containerd store có thể dùng thêm disk

Containerd image store có thể giữ **cả compressed blobs và unpacked snapshots** để phục vụ pull/push nhanh và chạy container. Vì vậy, cùng image có thể chiếm nhiều disk hơn backend classic trong một số tình huống.

**Không so trực tiếp kích thước từ `docker image ls` với kích thước của một thư mục rồi kết luận có dữ liệu bị mất.** Compression, shared layers, snapshot usage và cache có cách tính khác nhau.

## 5. Nhận diện backend thật bằng docker info

Đây là nhóm lệnh **read-only** nên thực hiện trước khi bàn về driver hoặc dọn dẹp dữ liệu:

~~~bash
docker context show
docker version
docker info
~~~

Trong output Docker Engine có thể xuất hiện:

~~~text
# Classic backend, minh họa
Storage Driver: overlay2
 Backing Filesystem: extfs

# Containerd backend, minh họa
Storage Driver: overlayfs
 driver-type: io.containerd.snapshotter.v1
~~~

Các dòng chỉ là **mẫu diễn giải**, không phải output chính xác của mọi distro. Đừng xác định backend bằng từ `overlay` một mình.

### 5.1. Lọc các trường có ích

~~~bash
docker info --format 'Server={{.ServerVersion}}'
docker info --format 'Driver={{.Driver}}'
docker info --format 'DriverStatus={{json .DriverStatus}}'
docker info --format 'DockerRootDir={{.DockerRootDir}}'
~~~

Nếu `DriverStatus` có entry tương tự:

~~~text
driver-type = io.containerd.snapshotter.v1
~~~

thì daemon đang sử dụng **containerd image store/snapshotter path**. Nếu báo `overlay2` classic mà không có entry snapshotter, đó là dấu hiệu classic storage driver.

Các template fields/format có thể khác theo CLI/API version; nếu template không hoạt động, đọc `docker info` thông thường. **Không chỉnh daemon config chỉ vì không thấy một trường trong output đã lọc**.

### 5.2. Kiểm tra hỗ trợ build nhiều nền tảng

~~~bash
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
~~~

`docker buildx ls` nói về **builder instances và drivers của Buildx**. Nó **không cho biết volume driver**. Để xác minh khả năng lưu image index/attestations vào local Engine, cần biết cả builder/exporter **và** image store.

### 5.3. Đọc network, log và volume driver riêng

~~~bash
docker info --format 'VolumePlugins={{json .Plugins.Volume}}'
docker volume ls
docker plugin ls
~~~

Danh sách `VolumePlugins` mô tả các volume drivers/plugins **có thể sử dụng**, không phải “storage driver hiện tại”, cũng không có nghĩa **tất cả volumes đang dùng một driver duy nhất**. `docker plugin ls` tập trung vào plugin Docker quản lý; kết quả và các external drivers khả dụng còn tùy host.

Một Docker host có thể đồng thời chứa volume `local` và volume do plugin khác cung cấp, trong khi chỉ dùng **một image storage backend** cho daemon đang hoạt động.

## 6. Volume driver: quản lý dữ liệu ứng dụng ngoài writable layer

**Docker volume** là một tài nguyên có tên hoặc ẩn danh, được cấp phát qua **volume driver**. Khi mount vào container, nó được nhìn thấy ở một `target` cụ thể; dữ liệu trong volume có thể tồn tại sau khi container bị xóa.

Ví dụ:

~~~bash
docker volume create --driver local --name engine-data-lab-004
docker volume inspect engine-data-lab-004
~~~

Output thường có dạng khái niệm:

~~~json
[
  {
    "Name": "engine-data-lab-004",
    "Driver": "local",
    "Mountpoint": "/var/lib/docker/volumes/engine-data-lab-004/_data",
    "Scope": "local",
    "Options": {},
    "Labels": {}
  }
]
~~~

**Mountpoint ví dụ chỉ phù hợp trên một Linux host cấu hình mặc định.** Docker Desktop có VM và path khác; Docker Engine rootless có data-root khác; plugin volume có thể trả mountpoint khác hoặc do remote backend quản lý.

### 6.1. Local volume driver làm gì?

`local` là volume driver mặc định của Docker Engine cho named volumes thông thường. Nó cung cấp một vùng dữ liệu được quản lý qua Docker và gắn vào container theo `--mount type=volume` hoặc Compose `volumes:`.

Một local volume:

- Không nằm trong writable layer của container.
- Có object/name riêng; `docker volume ls` và `docker volume inspect` quản lý được.
- Thường **không bị xóa khi container bị xóa**, trừ những hành động rõ ràng hoặc policy khác.
- Có thể được mount bởi nhiều containers trên cùng host; **không tự cung cấp lock/transaction consistency**.
- **Không mặc định trở thành distributed shared volume** khi nhiều Docker hosts có volume cùng tên.

### 6.2. local driver không nhất thiết có nghĩa “chỉ trên local disk”

Local driver có thể được cấu hình **driver options** để dùng host filesystem mounts như NFS, tùy Linux host/kernel và tùy chọn hợp lệ. Ví dụ Compose minh họa:

~~~yaml
volumes:
  shared-data:
    driver: local
    driver_opts:
      type: "nfs"
      o: "addr=192.0.2.20,nfsvers=4,soft,rw"
      device: ":/exports/shared"
~~~

`192.0.2.20` là IP **tài liệu minh họa**, không phải NFS server thật. Đừng chạy trước khi có server, mount policy, credential và data-consistency plan. `soft` mount có rủi ro với workloads ghi dữ liệu quan trọng; chọn NFS options theo hướng dẫn storage team, không coi dòng ví dụ là cấu hình production.

**Điểm cốt lõi:** `driver: local` cho biết **Docker volume driver**, không chứng minh dữ liệu ở local SSD; có thể là host filesystem mount do local driver quản lý. NFS vẫn là **remote storage backend** ở tầng dưới.

### 6.3. Volume plugins và external storage

Các plugin/driver khác có thể tích hợp với storage service, network filesystem hoặc hệ thống quản trị volumes của tổ chức.

Một plugin có thể xử lý lifecycle `Create`, `Mount`, `Unmount`, `Remove` và cấp một mountpoint để Docker đưa vào container. Khả năng snapshot, encryption, replication, multi-host sharing hay failover **phụ thuộc từng driver**, không phải tính năng tự động của mọi Docker volumes.

Với plugin, cần kiểm tra:

- Driver name/version và tính tương thích Docker Engine/kernel.
- Plugin được cài/enable ở **đúng host** hay chưa.
- Quyền truy cập backend storage, service identity và secrets.
- Data path, encryption at rest/in transit, snapshot/backup và restore.
- Semantics concurrent read/write, locks, durability, availability và error recovery.
- Quyền của plugin: một số plugin cần quyền rộng với host để mount devices/filesystems.
- Các lệnh `docker volume inspect`/plugin diagnostics và audit policy.

**Không chạy `docker plugin install --grant-all-permissions` một cách tùy tiện** trên host dùng chung. Volume plugin mở rộng bề mặt tin cậy của Docker daemon.

### 6.4. Volume driver không đồng nghĩa storage driver

~~~text
Docker Engine image backend:  containerd image store
Snapshotter:                  overlayfs
Volume A:                     driver=local
Volume B:                     driver=third-party-storage-plugin
Container web:                image layers + writable snapshot + mount Volume A
Container db:                 image layers + writable snapshot + mount Volume B
~~~

Tất cả có thể đồng thời đúng. Không cần và không nên đổi Docker image backend khi muốn chuyển DB sang remote volume.

## 7. Named volume, bind mount và tmpfs khác nhau thế nào?

| Đặc tính | Named volume | Bind mount | tmpfs |
| --- | --- | --- | --- |
| Docker volume object | Có | **Không** | **Không** |
| Dùng volume driver | **Có**, mặc định `local` | Không | Không |
| Nguồn | Tài nguyên do volume driver quản lý | Host path cụ thể | Bộ nhớ theo tmpfs semantics |
| Bền vững qua container recreate | Thường có nếu vẫn dùng cùng volume | Có theo file trên host | Không |
| `docker volume ls` | Có thể thấy | Không thấy như named volume | Không thấy |
| Chuyển host | Phải backup/migrate hoặc dùng backend hỗ trợ | Phải đảm bảo host path/dữ liệu có mặt | Không phù hợp |
| Use case | Database, uploads, dữ liệu ứng dụng | Source dev, config file, host paths có chủ đích | Secret/cache/scratch ngắn hạn khi phù hợp |
| Rủi ro | Xóa nhầm volume, chọn sai driver | Phụ thuộc host path, quyền host, có thể ghi ngoài ý muốn | Mất dữ liệu khi dừng/xóa; áp lực memory |
| Liên quan image storage driver | Độc lập | Độc lập | Độc lập |

### 7.1. Ba cú pháp mount minh họa

~~~bash
# Named volume: dùng volume driver
docker run --rm \
  --mount type=volume,source=engine-data-lab-004,target=/data \
  alpine:3.21 ls -la /data

# Bind mount: nguồn là đường dẫn host, KHÔNG tạo Docker volume
docker run --rm \
  --mount type=bind,source="$PWD",target=/source,readonly \
  alpine:3.21 ls -la /source

# tmpfs: vùng tạm, không phải volume driver
docker run --rm \
  --mount type=tmpfs,target=/scratch \
  alpine:3.21 sh -c 'echo temp >/scratch/note; cat /scratch/note'
~~~

Các lệnh giả định Bash/Linux/macOS/WSL, đúng Docker context và cho phép truy cập `$PWD`. Trên Windows PowerShell, cách truyền path có thể cần điều chỉnh. Trên Docker daemon remote, **bind source tồn tại ở daemon host**, không mặc nhiên ở máy CLI.

### 7.2. Mount có thể che nội dung image

Nếu image chứa `/data/default.txt`, mount volume hoặc bind mount tại `/data` có thể **che nội dung image tại đường dẫn đó** trong filesystem view của container.

Một empty Docker volume khi được mount lần đầu vào target có sẵn dữ liệu có thể được **populate/copy-up** nội dung ban đầu từ image; điều này khác bind mount và có thể bị ngăn bằng `volume-nocopy`.

**Không nhầm “file biến mất trong container” với “image layer bị xóa”.** Có thể file chỉ bị mount che. Hãy xem `.Mounts` trước khi thay Dockerfile.

### 7.3. Nhiều container dùng chung named volume chưa chắc an toàn

Local volume có thể được mount vào hai containers trên cùng daemon, nhưng:

- Hai processes cùng ghi một SQLite file có thể gây tranh chấp và yêu cầu locking đúng.
- Database server không tự cho phép nhiều DB processes ghi cùng data directory.
- Remote/NFS volume có consistency/locking semantics khác local filesystem.
- Volume **không phải một cơ chế application-level distributed transaction**.

Quyết định shared storage cần dựa vào semantics dữ liệu và storage backend, không chỉ vào khả năng Docker chấp nhận mount.

## 8. Thực hành: chứng minh image layer, writable layer và volume khác vòng đời

Phần này dùng **một lab riêng** trên Docker host được phép, không sửa daemon config, storage driver hay dữ liệu hệ thống.

**Điều kiện:**

- Docker Engine chạy Linux containers và có thể pull `alpine:3.21`.
- Người học có quyền build/run/inspect trong Docker daemon phù hợp.
- Tên image `engine-store-app:lab004`, volume `engine-data-lab-004`, container `engine-store-one-004` chưa thuộc workload khác.
- Có thư mục lab riêng; các lệnh shell bên dưới theo Bash.
- **Không thao tác trên production/shared host** khi chưa có quyền xác nhận phạm vi tài nguyên.

### 8.1. Dockerfile: tạo một file ở image layer

Trong thư mục riêng `engine-storage-lab`, tạo `Dockerfile`:

~~~dockerfile
FROM alpine:3.21

RUN mkdir -p /app /data \
    && printf 'image-release-v1\n' > /app/release.txt

CMD ["sh", "-c", "cat /app/release.txt && sleep 3600"]
~~~

Build:

~~~bash
docker build -t engine-store-app:lab004 .
docker image inspect engine-store-app:lab004 \
  --format 'ImageID={{.Id}}'
~~~

`/app/release.txt` nằm trong image đã build. Lệnh `RUN` khi build tạo **image filesystem layer**; nó không tạo Docker volume.

### 8.2. Tạo volume bằng driver local

~~~bash
docker volume create \
  --driver local \
  --label lesson=engine-store-004 \
  engine-data-lab-004

docker volume inspect engine-data-lab-004
~~~

Kiểm tra trong output `Driver: local`. **Không suy ra `Storage Driver` của Docker Engine từ kết quả `docker volume inspect`**.

### 8.3. Chạy container và ghi hai nơi

~~~bash
docker run -d \
  --name engine-store-one-004 \
  --mount type=volume,source=engine-data-lab-004,target=/data \
  engine-store-app:lab004

docker exec engine-store-one-004 \
  sh -c 'echo layer-temporary > /tmp/container-only.txt; echo volume-persistent > /data/state.txt'

docker exec engine-store-one-004 \
  sh -c 'cat /app/release.txt; cat /tmp/container-only.txt; cat /data/state.txt'
~~~

Kết quả kỳ vọng:

~~~text
image-release-v1
layer-temporary
volume-persistent
~~~

Đến đây, ba file **nhìn thấy trong cùng container**, nhưng không có cùng nguồn hoặc vòng đời.

### 8.4. Quan sát mounts và writable size

~~~bash
docker inspect engine-store-one-004 \
  --format 'Mounts={{json .Mounts}}'

docker inspect engine-store-one-004 \
  --format 'GraphDriver={{json .GraphDriver}}'

docker ps -s --filter name=engine-store-one-004
docker system df -v
~~~

`.Mounts` thường liệt kê volume `engine-data-lab-004` với `Type=volume`, `Destination=/data` và `Driver=local`.

`GraphDriver` phản ánh một số metadata về container/image filesystem backend; output/fields có thể khác hoặc trống trên containerd image store. **Không dùng `.GraphDriver` để xác định volume driver**.

`docker ps -s` hiển thị kích thước writable layer theo cách CLI hỗ trợ, **không bao gồm đầy đủ dữ liệu named volumes**. Muốn đánh giá volume size, cần công cụ/thống kê của volume driver/backend, không chỉ số `SIZE` của container.

### 8.5. Xóa container, giữ volume

Chỉ khi đã xác nhận đúng tên container lab:

~~~bash
docker rm -f engine-store-one-004

docker volume ls --filter name=engine-data-lab-004
docker volume inspect engine-data-lab-004
~~~

Lệnh `docker rm` xóa container và writable layer của nó, nhưng không tự xóa named volume trong ví dụ này.

### 8.6. Tạo container khác từ cùng image và volume

~~~bash
docker run --rm \
  --mount type=volume,source=engine-data-lab-004,target=/data \
  engine-store-app:lab004 \
  sh -c '
    cat /app/release.txt
    if test -e /tmp/container-only.txt; then
      echo unexpected-container-file
    else
      echo writable-layer-file-is-gone
    fi
    cat /data/state.txt
  '
~~~

Kết quả:

~~~text
image-release-v1
writable-layer-file-is-gone
volume-persistent
~~~

**Kết luận thực nghiệm:**

1. Image layer còn vì image vẫn tồn tại.
2. File chỉ ghi ở writable layer của container cũ không còn trong container mới.
3. File trên named volume còn vì volume có vòng đời riêng và được mount lại.
4. Storage driver/image store **không quyết định chính sách xóa named volume**.

### 8.7. Dọn lab có kiểm soát

Giữ volume nếu muốn tiếp tục bài Compose bên dưới. Nếu muốn bỏ dữ liệu giả và đã chắc chắn volume **do chính lab này tạo, không gắn container khác**, dùng:

~~~bash
# Đọc trạng thái trước; lệnh rm phía dưới xóa dữ liệu giả trong volume
docker volume inspect engine-data-lab-004

# Chỉ chạy sau khi hoàn thành lab và xác nhận không cần dữ liệu nữa
docker volume rm engine-data-lab-004
~~~

**Không xóa `/var/lib/docker/volumes/...` bằng shell để “dọn cho nhanh”**; chỉ dùng Docker API/CLI và backup nếu cần. Không chạy `docker volume prune` trên host chia sẻ vì nó có phạm vi rộng hơn một volume.

## 9. Lab Compose: image store của daemon và volume driver của service

Docker Compose khai báo volume driver trong **application model**, không đổi storage driver/image store của Docker daemon.

Ví dụ `compose.yaml` đặt trong thư mục lab đã build image:

~~~yaml
name: engine-storage-compose-004

services:
  app:
    image: engine-store-app:lab004
    command: ["sh", "-c", "cat /app/release.txt; sleep 3600"]
    read_only: true
    tmpfs:
      - "/tmp:rw,nosuid,noexec,size=8m,mode=1777"
    volumes:
      - type: volume
        source: app_data
        target: /data
    security_opt:
      - "no-new-privileges:true"

volumes:
  app_data:
    driver: local
    labels:
      lesson: engine-store-004
~~~

**Quan sát các lớp:**

- `image: engine-store-app:lab004`: Docker tìm image trong **image store của daemon** đang được CLI/Compose chọn.
- `read_only`: chính sách runtime cho container root filesystem. Lab này giữ user mặc định của image (root) để việc ghi vào volume mới khởi tạo đơn giản; **đây không phải cấu hình quyền được khuyến nghị cho production**.
- `tmpfs`: chỗ ghi tạm tách khỏi writable layer.
- `services.app.volumes`: service được gắn volume vào `/data`.
- `volumes.app_data.driver: local`: **Docker volume driver**, không phải snapshotter.
- Top-level volume được Compose tạo với tên có phạm vi project (ví dụ gần `engine-storage-compose-004_app_data`), trừ khi cấu hình `name:` riêng.

### 9.1. Kiểm tra Compose model

~~~bash
docker compose config --quiet
docker compose config
docker compose config --volumes
~~~

Cần nhớ `docker compose config` chỉ cho biết **effective model**, không chứng minh volume đã được tạo, đang mount đúng source hoặc dữ liệu có thể ghi bằng UID 10001.

### 9.2. Chạy và xác minh volume

~~~bash
docker compose up -d app
docker compose ps

docker compose exec app \
  sh -c 'id; cat /app/release.txt; echo durable-compose >/data/state.txt; cat /data/state.txt'

docker compose ps -q app

docker inspect "$(docker compose ps -q app)" \
  --format '{{json .Mounts}}'
~~~

**Lưu ý thực tế:** volume mới thường được Docker tạo/mount với quyền root hoặc quyền phụ thuộc backend. Lab dùng user mặc định root nên việc ghi file vào volume `local` mới thường hoạt động ngay. **Trong production, nên chạy app bằng UID/GID không phải root**, khởi tạo owner/ACL volume qua quy trình init job hoặc storage provisioning được kiểm soát, và kiểm tra `id`, `ls -ld /data`, `.Mounts`. Nếu chuyển service sang `user: "10001:10001"` mà chưa chuẩn bị quyền source, thao tác ghi có thể thất bại dù `read_only: true` chỉ áp lên root filesystem. Không sửa bằng `chmod 777` hoặc `--privileged`.

### 9.3. down và down --volumes khác nhau

~~~bash
docker compose ps
docker compose down
~~~

Lệnh `down` thông thường xóa service containers và networks do project tạo, **không tự xóa named volume**.

~~~bash
# KHÔNG chạy trên volume có dữ liệu thật
docker compose down --volumes
~~~

Cờ `--volumes` là yêu cầu xóa volumes được định nghĩa trong project (và anonymous volumes gắn với containers) theo semantics Compose, có thể **mất dữ liệu nghiệp vụ**. Một volume `external: true` có vòng đời bên ngoài project và thường không bị Compose quản lý/xóa theo cách đó.

### 9.4. Volume external là ranh giới quản trị khác

~~~yaml
services:
  db:
    image: postgres:17
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
    external: true
    name: organization-postgres-data
~~~

Đây là mẫu minh họa, **không phải Postgres stack hoàn chỉnh** (thiếu credentials, readiness, backup, policy). `external: true` yêu cầu volume tồn tại và do hệ thống bên ngoài quản lý lifecycle. Nó không tự thiết lập replication, backup hoặc remote driver.

## 10. Không nhầm volume driver với các loại driver khác

Lệnh `docker info` có thể cùng lúc liệt kê:

~~~text
Storage Driver: overlayfs
 driver-type: io.containerd.snapshotter.v1

Plugins:
 Volume: local
 Network: bridge host overlay ...
 Log: json-file local journald ...

Buildx builder driver:
 docker / docker-container / remote / kubernetes ...
~~~

Bốn từ “driver” không có cùng mục đích:

| Thuật ngữ | Quản lý việc gì? | Công cụ kiểm tra |
| --- | --- | --- |
| **Classic storage driver** | Image layers và container writable layer theo legacy backend | `docker info`, `.GraphDriver` khi khả dụng |
| **containerd snapshotter** | Unpacked filesystem snapshots dùng cùng containerd image store | `docker info` `driver-type`, cấu hình containerd |
| **Volume driver** | Docker volumes và lifecycle mount source | `docker volume inspect`, `docker info` plugins |
| **Buildx builder driver** | BuildKit builder chạy ở đâu và exporter/capabilities | `docker buildx ls` |
| **Network driver** | Network connectivity/topology | `docker network inspect` |
| **Logging driver** | Thu thập/ghi logs container | `docker info`, `docker inspect .HostConfig.LogConfig` |

Ví dụ **`docker buildx ls` hiển thị `docker-container` không có nghĩa volume driver là `docker-container`**. **`Log: local` cũng không phải `Volume: local`**; chúng chỉ trùng tên cấu hình của những subsystem khác nhau.

### 10.1. Docker BuildKit cache là một lớp lưu trữ khác

Dockerfile/BuildKit có cache cho các bước build, và `RUN --mount=type=cache` có thể duy trì dữ liệu giữa các lần build theo chính sách của builder. Cache này **không đồng nghĩa** với Docker named volume và không phải container runtime writable layer.

~~~bash
docker buildx ls
docker buildx du
docker system df -v
~~~

Tùy builder driver, cache có thể nằm trong môi trường BuildKit riêng. Vì vậy, xóa image không nhất thiết giải phóng toàn bộ build cache, và xóa volume không phải cách dọn BuildKit cache.

**Đừng gọi `docker builder prune` hoặc `docker buildx prune` trước khi kiểm tra builder/CI workload và mục tiêu dọn cache.**

## 11. Nơi dữ liệu nằm trên disk: Docker data-root và containerd root

Trên Linux Docker Engine cấu hình mặc định phổ biến:

~~~text
Classic storage driver:
  /var/lib/docker/
    image/
    overlay2/              # nếu dùng classic overlay2
    containers/
    volumes/
    buildkit/              # tùy daemon/builder

containerd image store:
  /var/lib/containerd/     # image content + snapshots (mặc định điển hình)
  /var/lib/docker/         # volumes, configs, phần metadata khác của Docker
~~~

**Đây là bản đồ khái niệm**, không phải danh mục thư mục chắc chắn có ở mọi Docker version/distro. Không mở hoặc chỉnh các thư mục đó để “sửa metadata”.

### 11.1. data-root không nhất thiết di chuyển mọi image

Trong classic backend, Docker daemon `data-root` xác định phần lớn vùng dữ liệu Docker, thường mặc định `/var/lib/docker` trên Linux.

Với containerd image store, Docker Docs nêu rõ:

- Image contents/container snapshots được lưu dưới **containerd data root**, thường `/var/lib/containerd`.
- Volumes và một số daemon data khác tiếp tục ở Docker data-root.
- Thay đổi Docker daemon `data-root` **không tự di chuyển containerd data root**.

Vì vậy, nếu chuyển Docker data-root sang ổ khác nhưng ổ hệ thống vẫn đầy, cần xác định containerd store vẫn ghi ở đâu. Việc đổi **containerd root** đòi quản trị riêng, migration/backup và cấu hình containerd phù hợp; không chỉ sửa một JSON key của dockerd.

### 11.2. Docker Desktop và rootless khác

- Docker Desktop chạy Linux engine và storage trong VM/disk image theo hệ điều hành và cấu hình Desktop; đường dẫn host không trùng `/var/lib/docker` theo nghĩa truy cập trực tiếp.
- Rootless Docker dùng đường dẫn data riêng dưới home/XDG data directories hoặc cài đặt tương ứng.
- Docker context trỏ tới remote host có nghĩa mọi đường dẫn trên là **đường dẫn của daemon host**, không phải laptop đang gõ CLI.

Không dùng `du -sh /var/lib/docker` trên laptop để giải thích dung lượng của **remote Docker daemon**.

### 11.3. Vì sao không chỉnh file trực tiếp dưới data-root?

Docker/containerd quản lý content hashes, reference counts, layer/snapshot metadata, mount state, GC và file ownership. Xóa thủ công một directory `overlay2`, `volumes` hoặc containerd blob có thể làm metadata rơi vào trạng thái không nhất quán và gây mất dữ liệu.

**Quản lý bằng Docker API/CLI, snapshot/backup chính thức và quy trình dừng daemon được kiểm soát**. Với production, trước mọi migration phải có restore test và plan rollback.

## 12. Chuyển image store có thể khiến image/container “biến mất”

Đây là rủi ro vận hành đáng chú ý khi đi từ classic `overlay2` sang containerd image store.

### 12.1. Hiện tượng

Trước thay đổi, Docker daemon báo:

~~~text
Storage Driver: overlay2
Images: 50
Containers: 14
~~~

Sau khi bật containerd image store và restart daemon, `docker image ls` hoặc `docker ps -a` có thể hiển thị **ít hơn hoặc trống**.

**Không vội kết luận tất cả image/container bị xóa vật lý**. Docker Docs giải thích: backend được chuyển đổi có thể tạm **che khuất những image/container thuộc backend cũ**. Nếu đổi lại backend và dữ liệu cũ chưa bị thay đổi/xóa, chúng có thể xuất hiện trở lại.

### 12.2. Ví dụ config mang tính giải thích, KHÔNG chạy trong lab

Một Docker Engine được nâng cấp có thể bật containerd image store với cấu hình daemon:

~~~json
{
  "features": {
    "containerd-snapshotter": true
  }
}
~~~

Tài liệu Docker yêu cầu chỉnh daemon configuration và restart Engine để áp thay đổi. **Không tự sửa `/etc/docker/daemon.json` hoặc restart Docker daemon trên host dùng chung/production trong bài này.** Việc restart có thể gián đoạn workloads, và đổi backend khiến một tập containers/images không còn hiển thị.

Đây là một **hạng mục migration cần change control**, không phải lựa chọn runtime per-container.

### 12.3. Runbook tối thiểu trước khi đổi backend

1. Xác nhận **Docker context/daemon**, phiên bản Engine, `Storage Driver`, `DriverStatus`, Docker root, containerd root.
2. Kiểm kê images, containers, build caches, volumes, plugin dependencies và Compose projects.
3. Lập danh sách OCI digest của image releases; bảo đảm image có thể pull lại từ registry hoặc export đúng cách trước thay đổi.
4. **Backup dữ liệu ứng dụng trên volumes và các bind mounts riêng**; không đồng nhất backup image với backup database.
5. Kiểm tra free disk space vì hai backend có thể dùng hai vùng dữ liệu song song.
6. Đánh giá containerd store compatibility, `userns-remap`, runtime, Buildx, Docker Desktop/rootless constraints.
7. Có maintenance window, restore test và plan rollback đủ rõ ràng.
8. Thử chuyển đổi trên staging có kernel/filesystem giống production.
9. Sau đổi backend, kiểm tra `docker info`, images, manifests, containers, volumes, mounts, networking, health và dữ liệu.
10. Không xóa storage directory cũ cho tới khi đã xác nhận migration và chính sách giữ dữ liệu.

**Một phương án thường dùng là đưa images lên registry trước để pull lại bằng digest**, còn persistent data được backup/migrate bằng quy trình volume/storage riêng. Image layers và volume data không phải cùng một loại tài nguyên để di chuyển.

### 12.4. Không coi việc không thấy image là phép xóa an toàn

Sau switch, nếu `docker image ls` trống, đừng chạy hàng loạt `prune`/dọn `/var/lib/docker` để “giải phóng rác”. Những dữ liệu backend cũ có thể vẫn cần cho rollback. Cần hiểu backend nào đang active và kế hoạch migration trước khi làm cleanup.

## 13. Quan sát dung lượng đúng tầng

Một container ghi rất ít vào writable layer vẫn có thể khiến Docker host đầy vì **image blobs, build cache, named volumes hoặc remote storage cache**.

### 13.1. Các lệnh an toàn để kiểm kê

~~~bash
docker context show
docker info --format 'StorageDriver={{.Driver}}'
docker info --format 'DriverStatus={{json .DriverStatus}}'
docker info --format 'DockerRootDir={{.DockerRootDir}}'

docker system df
docker system df -v

docker image ls
docker container ls -a --size
docker volume ls

docker buildx ls
docker buildx du
~~~

`docker system df -v` có thể phân tích image/container/volume/cache usage theo dữ liệu Docker nắm được, nhưng **không nhất thiết là phép đo vật lý đầy đủ của mọi backend/plugin/remote storage**. Đừng cộng thẳng các con số có thể dùng shared layers hoặc compressed/uncompressed representations để suy đoán disk thực.

### 13.2. Vì sao docker ps --size không đo volume?

`docker ps -s` và `docker container ls -a --size` tập trung vào container writable layer/virtual size theo CLI. **Dữ liệu do application ghi vào named volume không phải phần chính của container writable layer**, nên có thể cực lớn mà container `SIZE` vẫn nhỏ.

Ví dụ DB volume 200 GB và image 500 MB không đồng nghĩa `docker ps -s` phải báo 200.5 GB. Kiểm tra volume/backend metrics riêng.

### 13.3. Containerd compressed và unpacked layer data

Containerd store có thể lưu:

- Compressed content blobs lấy từ registry.
- Unpacked filesystem snapshots cho runtime.
- Content/snapshots được nhiều images/containers dùng chung.
- Metadata/attestations và cache tùy hệ thống.

Vì vậy **image store có thể tăng dung lượng sau migration** mà không có thêm nhiều application data. Cần thiết kế capacity riêng cho containerd root thay vì giả định Docker `data-root` đã chứa tất cả.

### 13.4. Dữ liệu do volume plugin quản lý nằm ở đâu?

Với plugin remote storage, Docker `Mountpoint` có thể chỉ là một path được mount trên host, còn dữ liệu thực nằm trên NFS/SAN/object-backed service. `df -h` trong container có thể phản ánh filesystem được mount nhưng metric/capacity/quotas thực tế phải lấy từ backend.

Không dùng `du` trên mountpoint plugin như cơ chế backup chuẩn; có thể tốn I/O, bị permission denied hoặc không thấy snapshots/metadata của storage service.

## 14. Dọn dung lượng: prune cái gì và rủi ro gì?

| Đối tượng | Lệnh liên quan | Cần lưu ý |
| --- | --- | --- |
| Image dangling | `docker image prune` | Không phải lệnh xóa volume |
| Image không dùng | `docker image prune -a` | Có thể xóa image còn cần rollback dù chưa có container tham chiếu |
| Stopped containers | `docker container prune` | Xóa writable layers của containers đã dừng |
| Builder cache | `docker builder prune`, `docker buildx prune` | Có thể làm build sau chậm, không xóa volume dữ liệu |
| Unused volumes | `docker volume prune` và tùy chọn `--all` nếu CLI hỗ trợ | Có thể **mất dữ liệu** dù volume hiện không gắn container |
| Compose volumes | `docker compose down -v` | Xóa volumes thuộc phạm vi project theo semantics |
| Nhiều loại objects | `docker system prune` | Dọn images/containers/networks/cache; `--volumes` tăng phạm vi xóa |

**Không chạy các lệnh prune trong bài học**. Chúng được liệt kê để phân biệt phạm vi. Khi cần dọn production:

1. Đọc `docker system df -v`, `docker volume ls`, `docker ps -a`, labels, backup và ownership.
2. Xác nhận kiểu object, project, tenant và retention policy.
3. Đảm bảo không có image rollback/volume backup đang giữ bằng trạng thái “unused”.
4. Lọc có chủ đích hoặc xóa bằng **object name/ID đã kiểm chứng**, thay vì prune toàn host.
5. Đo lại disk/backend usage sau thao tác và ghi audit.

Lưu ý phiên bản: tài liệu Docker Engine hiện hành mô tả `docker volume prune` mặc định nhắm anonymous unused volumes, còn `--all` có thể bao gồm named unused volumes. **Kiểm tra `docker volume prune --help` trên đúng phiên bản CLI** trước khi dựa vào semantics xóa.

## 15. Quyền truy cập dữ liệu và rủi ro của volume plugins

### 15.1. Docker daemon có quyền host rất lớn

Người dùng có quyền điều khiển Docker daemon thông thường có thể tạo containers với host bind mounts và nhiều khả năng nhạy cảm. Không coi `docker volume create` là quyền vô hại nếu user đó có thể tạo container privileged hoặc mount các host paths nhạy cảm.

Quản trị Docker socket/API, rootless mode, authorization plugin và host security policy phải được xem cùng storage design.

### 15.2. Volume không tự mã hóa dữ liệu

`driver: local` **không tự đảm bảo encryption at rest**. Nếu yêu cầu mã hóa, xem filesystem/block device encryption, cloud KMS, storage backend encryption hoặc ứng dụng tự mã hóa theo threat model.

Nếu volume plugin nói “encrypted”, phải hiểu key lifecycle, IAM, disk/transport encryption, backup copies và failure modes. Không suy ra dữ liệu được bảo vệ chỉ từ tên driver.

### 15.3. NFS/remote volumes có yêu cầu an toàn riêng

- Không hard-code password/token vào Compose `driver_opts` hoặc lệnh CLI có thể xuất hiện trong shell history, inspect hoặc logs.
- Kiểm soát network, NFS export permissions, IAM/service accounts và audit.
- Đánh giá đồng bộ ghi, fsync, locking, split-brain, failure recovery.
- Đảm bảo các hosts cùng dùng đúng source/export và policies; trùng volume name **không đủ**.
- Backup/restore/retention ở tầng storage backend, không chỉ tại Docker container.

### 15.4. SELinux/AppArmor và quyền volume

Một bind mount hoặc volume được gắn đúng nhưng application bị `Permission denied` có thể do:

- UID/GID/mode bits/ACL không khớp.
- SELinux label hoặc AppArmor policy từ chối.
- Filesystem được mount read-only.
- Volume plugin không cấp mount permission phù hợp.
- `userns-remap`/rootless UID mapping.
- Host filesystem hoặc network storage policy.

Không giải quyết bằng `chmod 777`, `--privileged` hoặc `:Z` trên thư mục hệ thống. Phân loại nguồn mount và cơ chế chặn trước khi chỉnh quyền tối thiểu.

## 16. Troubleshooting: từ triệu chứng đến đúng thành phần

| Hiện tượng | Cần nghĩ tới | Lệnh/chẩn đoán đầu tiên |
| --- | --- | --- |
| `docker info` báo `overlay2` | Classic image store/graphdriver | `docker info`, backing filesystem, daemon version |
| `docker info` báo `overlayfs` | Có thể là containerd snapshotter | Xem `driver-type: io.containerd.snapshotter.v1` |
| `docker volume inspect` báo `Driver: local` | Named volume dùng volume driver local | Không suy ra image storage backend |
| `docker image ls` trống sau khi bật snapshotter | Image/container của backend cũ bị che | Kiểm tra đổi backend, không prune |
| Image multi-platform `--load` thất bại | Classic store không giữ index multi-platform | Image store, Buildx driver, `--push` |
| Attestation/SBOM không thấy ở local image | Store/exporter không hỗ trợ lưu OCI index | Kiểm tra containerd store/registry |
| Image pull xong nhưng root disk đầy | containerd content/snapshots ở root riêng | Docker info, containerd root, disk usage |
| DB mất dữ liệu sau recreate | DB viết vào writable layer hoặc mount đổi | `docker inspect .Mounts`, volume name |
| `docker ps -s` nhỏ nhưng disk vẫn đầy | Volume, image blobs hoặc build cache lớn | `docker system df -v`, volume/backend metrics |
| `docker volume ls` không thấy bind mount | Bind mount không phải volume object | Inspect container `.Mounts`, source path |
| Compose volume mới có tên khác kỳ vọng | Project name prefix hoặc `name:` override | `docker compose config`, `volume ls` |
| `volume is in use` khi rm | Container running/stopped vẫn tham chiếu | `docker ps -a`, inspect mounts |
| Plugin driver không tìm thấy | Chưa cài/enable ở đúng host | `docker plugin ls`, `docker info` |
| Remote volume mount timeout | Backend network, IAM, DNS, mount options | Plugin logs, host/driver connectivity |
| Container ghi volume bị Permission denied | UID/GID, read-only, LSM, plugin policy | `id`, `ls -ld`, `inspect .Mounts`, audit |
| File có trong image nhưng “mất” khi chạy | Mount đã che image content ở target | `docker inspect .Mounts`, image filesystem |
| Empty volume bỗng có file | Volume population lần mount đầu | Xem target image content, `volume-nocopy` |
| Cùng volume name trên hai hosts nhưng dữ liệu khác | Local volumes thuộc từng daemon | Xác minh Docker context, driver/backend |
| `docker compose down -v` làm mất database | Volumes bị xóa theo project | Backup/restore; không blind recreate |
| Build chậm sau prune | BuildKit cache bị xóa | `docker buildx du`, CI cache strategy |
| Daemon không start sau chỉnh storage | Config JSON/backend/filesystem không tương thích | Daemon logs, change rollback, storage runbook |
| Docker Desktop path khác Linux host | Dữ liệu nằm trong VM | Docker Desktop settings/VM storage diagnostics |
| Rootless driver không giống tài liệu host rootful | Filesystem/kernel/userns khác | Docker info, rootless mode support |
| Volume plugin không báo dung lượng đúng | Backend từ xa ngoài Docker local accounting | Metrics từ plugin/storage service |

### 16.1. Chuỗi lệnh read-only điều tra nhanh

~~~bash
# 1. Đang nói chuyện với daemon nào?
docker context show
docker version

# 2. Image store / snapshotter / data-root
docker info --format 'Driver={{.Driver}}'
docker info --format 'DriverStatus={{json .DriverStatus}}'
docker info --format 'DockerRootDir={{.DockerRootDir}}'

# 3. Volume drivers khả dụng và volume objects
docker info --format 'VolumePlugins={{json .Plugins.Volume}}'
docker volume ls
docker volume inspect TEN_VOLUME

# 4. Container thực tế dùng mount gì?
docker inspect TEN_CONTAINER \
  --format 'Mounts={{json .Mounts}}'

# 5. Dung lượng images, containers, volumes và builder cache
docker system df -v
docker buildx ls
docker buildx du
~~~

`TEN_VOLUME`, `TEN_CONTAINER` là placeholders. Dùng đúng object names và Docker context trước khi chạy. `docker inspect .Mounts` có thể hiển thị **host source paths**, cần bảo vệ output trong môi trường nhạy cảm.

### 16.2. Luồng chẩn đoán

~~~mermaid
flowchart TD
    S["Sự cố disk/data/driver"] --> Q{"Đối tượng có vấn đề?"}
    Q -->|"Image / layers / local multi-platform"| I["docker info DriverStatus<br/>classic hay containerd store?"]
    Q -->|"Dữ liệu /data trong container"| V["docker inspect .Mounts<br/>volume, bind hay writable layer?"]
    Q -->|"Build cache"| B["docker buildx ls / du"]
    I --> II{"Đổi backend gần đây?"}
    II -->|Có| H["Ảnh/container cũ có thể bị ẩn<br/>Không prune, dùng migration runbook"]
    II -->|Không| IM["Kiểm tra image digest,<br/>exporter/store/disk usage"]
    V --> VV{"Type=volume?"}
    VV -->|Có| VD["docker volume inspect<br/>Driver, Options, Scope, permissions"]
    VV -->|Không| BD["Kiểm tra bind source, tmpfs,<br/>writable layer và lifecycle"]
    VD --> VALID["Kiểm tra backup, dữ liệu,<br/>permissions và runtime"]
    BD --> VALID
    IM --> VALID
    H --> VALID
    B --> VALID
~~~

**Sự cố “disk đầy” và “dữ liệu mất” cần phân tích hai luồng khác nhau.** Dọn image layer không sửa một lỗi permission của remote volume; thay volume driver cũng không làm classic image store hỗ trợ multi-platform attestations.

## 17. Chọn giải pháp lưu trữ theo loại workload

| Workload | Lựa chọn khởi đầu | Lý do |
| --- | --- | --- |
| Web API stateless | Image layers + writable layer rất ít, tmpfs cho scratch khi cần | State ở service khác; recreate dễ |
| Redis cache có thể tái tạo | Volume nếu cần bền vững; tmpfs nếu thật sự ephemeral | Rõ yêu cầu persistence/restore |
| PostgreSQL/DB | Named volume/backend đã kiểm chứng | Quản lý dữ liệu qua vòng đời containers |
| Uploads lớn | Volume hoặc object storage tùy kiến trúc | Backup, khả năng mở rộng và chia sẻ |
| Source code dev | Bind mount từ host | Hot reload; không phù hợp mặc định cho immutable production |
| Runtime secret ngắn hạn | Docker/Compose secret hoặc secret manager, có thể tmpfs | Không đưa credential vào image/writable layer |
| Shared data nhiều hosts | Storage driver/plugin/backend có multi-host semantics đã chứng minh | Local volume name không đủ tạo shared storage |
| CI build nhiều nền tảng | Registry push hoặc containerd image store + Buildx builder phù hợp | Image index/attestation support |
| CI temporary build files | BuildKit cache, build contexts có policy | Tách build cache khỏi runtime volume |
| Logs | stdout/stderr và logging pipeline | Tránh ghi vô hạn vào writable layer |

**Không có một “driver nhanh nhất” phù hợp tất cả hệ thống.** Cần thử benchmark theo kiểu I/O (random writes, fsync, many small files, metadata ops), durability, backup, security, cost và giới hạn kernel/filesystem.

### 17.1. Đưa ra quyết định về image store

Chọn giữa classic và containerd image store là **quyết định cấp daemon**, không phải một flag riêng cho từng container. Nếu cần local multi-platform image indices, attestations/provenance/SBOM và snapshotter features, containerd store có lợi thế rõ rệt.

Nếu host đang chạy ổn trên classic và có ràng buộc compatibility, cần kế hoạch migration thay vì đổi ngay trong giờ làm việc. Docker Engine 29+ fresh installs đã dùng containerd mặc định nên **không cần “migrate” một host mới không có dữ liệu cũ**.

### 17.2. Đưa ra quyết định về volume driver

Câu hỏi thực tế:

- Dữ liệu có cần tồn tại sau container remove/recreate không?
- Có phải shared data giữa hosts hoặc chỉ một daemon?
- Khối lượng, IOPS/latency và consistency yêu cầu?
- Khả năng snapshot, backup/restore và RPO/RTO?
- Quyền UID/GID, rootless/userns, SELinux, encryption và network access?
- Driver/plugin được cập nhật, hỗ trợ, audit như thế nào?
- Có cần object storage hoặc managed database **thay vì filesystem volume**?

Volume driver `local` là lựa chọn hợp lý cho nhiều single-host workloads; remote/plugin backend chỉ nên được thêm khi thực sự cần và vận hành được.

## 18. Câu hỏi tự kiểm tra

1. **Storage driver classic quản lý đối tượng gì?** Image layers và container writable layer.
2. **Image store là gì?** Backend tổ chức image metadata/content và filesystem snapshots cho pull/build/run.
3. **Volume driver quản lý cái gì?** Volumes/mount lifecycle dành cho dữ liệu ứng dụng.
4. **`overlay2` và `local` có thể xuất hiện cùng một host không?** Có; `overlay2` cho classic image, `local` cho volume.
5. **`overlayfs` trong containerd store có đồng nghĩa `overlay2` classic không?** Không; liên quan OverlayFS nhưng subsystem/implementation khác.
6. **Engine 29+ fresh install dùng image store mặc định nào?** containerd image store theo Docker Docs, trừ ngoại lệ cấu hình.
7. **Engine 29 nâng cấp từ bản cũ có luôn chuyển sang containerd không?** Không; có thể vẫn dùng classic `overlay2`.
8. **Dấu hiệu `docker info` đang dùng containerd snapshotter là gì?** `driver-type: io.containerd.snapshotter.v1`.
9. **`docker volume inspect` báo `Driver: local` có xác định image store không?** Không.
10. **Vì sao containerd store có thể cần nhiều disk hơn classic?** Có thể giữ compressed blobs và unpacked snapshots.
11. **`docker image ls` trống sau đổi backend có chứng minh dữ liệu đã bị xóa?** Không; images/containers backend cũ có thể tạm bị ẩn.
12. **`data-root` của Docker có tự di chuyển containerd content store không?** Không theo cấu hình Engine/containerd hiện hành.
13. **Docker Desktop path storage có luôn là `/var/lib/docker` của laptop không?** Không; Linux Engine thường nằm trong VM.
14. **Vì sao app viết nhiều vào writable layer có nguy cơ?** Dữ liệu gắn với container, có thể mất khi recreate; có COW overhead.
15. **Dữ liệu trong named volume có mất khi `docker rm` container không?** Thường không; volume object có lifecycle riêng.
16. **`docker compose down` và `down -v` khác ở đâu?** `-v` yêu cầu xóa volumes thuộc project theo semantics.
17. **Bind mount có được `docker volume ls` liệt kê không?** Không.
18. **tmpfs có phải Docker volume driver không?** Không.
19. **Một `local` volume driver có thể dùng NFS ở dưới không?** Có, với driver_opts/mount phù hợp.
20. **Volume plugin có mặc định cung cấp multi-host replication không?** Không; phụ thuộc driver/backend.
21. **Dùng cùng tên local volume trên hai Docker hosts có bảo đảm chung dữ liệu không?** Không.
22. **`docker ps -s` có đo toàn bộ dữ liệu volume không?** Không.
23. **Vì sao `docker system df` có thể khác disk physical?** Shared layers, compression, backend/cache/remote plugin semantics.
24. **Lệnh nào xem volume driver của một volume cụ thể?** `docker volume inspect TEN_VOLUME`.
25. **Lệnh nào xem container đang dùng loại mount gì?** `docker inspect TEN_CONTAINER` với `.Mounts`.
26. **`docker buildx ls` hiển thị driver nào?** Buildx builder driver, không phải volume driver.
27. **BuildKit cache mount có phải persistent runtime volume không?** Không; build cache có lifecycle khác.
28. **Vì sao file trong image có thể “mất” khi mount volume?** Mount target có thể che nội dung image.
29. **Empty volume có thể được populate từ image target không?** Có trong trường hợp mặc định thích hợp; `volume-nocopy` có thể ngăn.
30. **Hai containers cùng ghi một volume có tự bảo đảm nhất quán không?** Không.
31. **Vì sao không xóa tay folder `overlay2`/`containerd`?** Docker/containerd quản lý content, refs và metadata; dễ hỏng data.
32. **Một Docker context remote ảnh hưởng cách hiểu host path thế nào?** Source path và storage thuộc daemon host.
33. **Đổi image store có phải cách di chuyển DB data không?** Không; volumes cần backup/migration riêng.
34. **Vì sao chạy `docker volume prune` trên host chung nguy hiểm?** Có thể xóa dữ liệu volume hiện không gắn container nhưng vẫn cần.
35. **Volume local có tự cung cấp encryption-at-rest không?** Không.
36. **Khi mount volume bị `Permission denied`, có chắc storage driver lỗi không?** Không; có thể do UID/GID, SELinux, AppArmor, readonly hoặc plugin.
37. **`volume=local` và `log driver=local` có cùng ý nghĩa không?** Không; khác subsystem.
38. **Muốn giữ image attestations local, cần chú ý gì?** Buildx exporter/builder và containerd-capable image store.
39. **Muốn chuyển image store production, trước tiên cần gì?** Inventory, backups, compatibility, disk capacity, maintenance/rollback plan.
40. **Mô hình ghi nhớ ba lớp là gì?** Image store/storage driver quản lý artifact và root filesystem layers; volume driver quản lý persistent application volumes.

## 19. Tài liệu chính thức

- [Docker Docs – Storage drivers](https://docs.docker.com/engine/storage/drivers/): classic image layers, writable layer và sự khác nhau với volumes.
- [Docker Docs – Select a storage driver](https://docs.docker.com/engine/storage/drivers/select-storage-driver/): `overlay2`, rootless, backing filesystem và lựa chọn backend.
- [Docker Docs – OverlayFS storage driver](https://docs.docker.com/engine/storage/drivers/overlayfs-driver/): lower/upper/merged, copy-on-write và lưu ý không chỉnh `/var/lib/docker`.
- [Docker Docs – containerd image store](https://docs.docker.com/engine/storage/containerd/): Docker Engine 29+ fresh installs, snapshotters, attestations, data roots và migration visibility.
- [Docker Docs – Docker daemon configuration](https://docs.docker.com/engine/daemon/): Docker data-root và containerd data location.
- [Docker Docs – Docker Engine 29 release notes](https://docs.docker.com/engine/release-notes/29/): mặc định containerd image store và các ngoại lệ.
- [Docker Docs – Volumes](https://docs.docker.com/engine/storage/volumes/): tạo, inspect, volume copy-up, lifecycle và volume drivers.
- [Docker Docs – Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): source path và những khác biệt với volumes.
- [Docker Docs – tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): tạm thời, memory-backed.
- [Docker Docs – Volume plugins](https://docs.docker.com/engine/extend/plugins_volume/): giao diện plugin, driver operations và mountpoints.
- [Docker Docs – Compose volumes](https://docs.docker.com/reference/compose-file/volumes/): `driver`, `driver_opts`, `external`, lifecycle.
- [Docker Docs – Prune unused Docker objects](https://docs.docker.com/engine/manage-resources/pruning/): phạm vi cleanup image/container/volume/cache.
- [Docker Docs – Docker system df](https://docs.docker.com/reference/cli/docker/system/df/): thống kê image/container/volume/build cache.
- [Docker Docs – Buildx builder drivers](https://docs.docker.com/build/builders/drivers/): phân biệt builder driver và image store.
- [Docker Docs – Multi-platform images](https://docs.docker.com/build/building/multi-platform/): image index và các backend hỗ trợ.
- [Docker Docs – Build attestations](https://docs.docker.com/build/metadata/attestations/): provenance/SBOM và image-store/exporter compatibility.

**Mô hình ghi nhớ:** **Storage driver (classic) hoặc containerd snapshotter quản lý image layers và writable layer của container; image store là nơi Docker tổ chức image content/metadata; volume driver quản lý Docker volumes cho dữ liệu ứng dụng.** Docker Engine 29+ mới cài thường dùng **containerd image store** với snapshotter, trong khi host nâng cấp có thể còn `overlay2`; cả hai vẫn có thể dùng **volume driver `local`**. Đọc `docker info` để biết image backend, `docker volume inspect` để biết driver của một volume, `docker inspect .Mounts` để biết dữ liệu trong container thật sự đến từ đâu. **Đổi backend image không phải migration dữ liệu volume; dọn image/cache cũng không thay thế backup và quản trị persistent data.**
