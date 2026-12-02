# Theo dõi dung lượng bằng docker system df

## 1. Bài toán: tại sao cần đo dung lượng Docker Engine thay vì chỉ nhìn ổ đĩa?

Một Docker host có thể chạy hàng chục ứng dụng từ nhiều Compose project, liên tục build image bằng BuildKit, tạo rồi xóa container, ghi dữ liệu vào volumes và phát sinh nhật ký. Sau một thời gian, người vận hành thấy phân vùng chứa Docker tăng từ 45% lên 91%. Nếu phản ứng ngay bằng `docker system prune -a --volumes`, có thể xóa các tài nguyên còn cần thiết hoặc **dữ liệu nghiệp vụ**. Nếu chỉ nhìn `docker image ls` và cộng cột SIZE, kết quả lại có thể **đếm trùng shared image layers** và làm sai dự báo dung lượng.

Lệnh `docker system df` cung cấp một **bản tổng hợp sử dụng đĩa theo các nhóm tài nguyên Docker Engine**: images, containers, local volumes và build cache. Nó là điểm khởi đầu để trả lời:

1. Docker đang ghi nhận bao nhiêu dung lượng ở từng nhóm?
2. Nhóm nào tăng nhanh và cần điều tra chi tiết?
3. Bao nhiêu dung lượng được đánh dấu **RECLAIMABLE**, và vì sao con số đó chưa phải cam kết “xóa an toàn”?
4. Có bao nhiêu images/containers/volumes **ACTIVE** và ảnh hưởng gì đến khả năng thu hồi?
5. Image nào chia sẻ layers, container nào có writable layer lớn, volume nào cần có chủ sở hữu và backup?
6. Disk fullness có nằm trong phạm vi số liệu Docker báo cáo không, hay còn logs, bind mounts, daemon metadata và dữ liệu của hệ điều hành?
7. Sau một hành động dọn dẹp có kiểm soát, **số liệu và ứng dụng** thay đổi thế nào?

Bài thuộc chương **Vận hành Docker Engine** trong module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`: từ Docker Engine, image/container, mạng/volume, Dockerfile và BuildKit cho đến kiểm soát tài nguyên, bảo mật chuỗi cung ứng và xử lý sự cố vận hành. Trọng tâm ở đây không phải ghi nhớ một lệnh dọn rác, mà là **đọc chỉ số đúng ngữ nghĩa, điều tra bằng chứng và bảo vệ dữ liệu trước khi thao tác**.

### 1.1. Sau bài học, bạn có thể

- Dùng `docker system df` và `docker system df -v` để đọc số liệu theo lớp storage.
- Diễn giải `TOTAL`, `ACTIVE`, `SIZE`, `RECLAIMABLE` và tỷ lệ phần trăm, biết đây là **bản chụp tại thời điểm đo**.
- Phân biệt shared/unique image size, writable container layer, named/anonymous/local volumes và BuildKit cache.
- Đối chiếu Docker-reported disk usage với dung lượng filesystem/VM của Docker host mà không cộng trùng.
- Thiết kế lab nhỏ có dữ liệu tạo ở container layer và named volume, xác minh bằng CLI chỉ đọc.
- Ghi snapshots và trend, nhận diện nguyên nhân disk tăng trong CI/CD và Compose environments.
- Lập kế hoạch reclaim có phê duyệt, giữ image rollback, dữ liệu cần backup và cache hữu ích.
- Phân biệt sự cố thiếu **bytes**, thiếu **inodes**, log growth, build cache growth và khác biệt do remote Docker context.
- Viết runbook và checklist trước/sau cleanup để giảm rủi ro production.

> **Phạm vi thực hành:** Docker CLI/Engine trên Linux containers; Docker Desktop, rootless Docker, containerd image store và Buildx builders có thể làm một số trường và cơ chế accounting khác nhau. Các lệnh lab dùng Docker daemon được phép truy cập, không giả định mọi phiên bản trả đúng cùng một định dạng. Worker không thực thi các lệnh Docker khi soạn bài. **Không chạy lệnh prune hoặc xóa volume production chỉ để thử ví dụ.**

## 2. `docker system df` cung cấp thông tin gì?

Cú pháp cơ bản:

```bash
docker system df

# Xem thêm chi tiết theo tài nguyên:
docker system df --verbose

# Dạng viết tắt:
docker system df -v
```

Lệnh liên hệ với **Docker daemon trong context đang được chọn**, không nhất thiết là ổ đĩa của laptop đang gõ terminal. Thường Docker trả một bảng tương tự (đây là **số liệu giả định**, không phải kết quả đo thực tế):

```text
TYPE            TOTAL     ACTIVE    SIZE       RECLAIMABLE
Images          24        11        18.40GB    7.10GB (38%)
Containers      39        18        1.30GB     420MB (32%)
Local Volumes   31        21        16.20GB    5.20GB (32%)
Build Cache     87        0         9.40GB     8.50GB
```

Bảng không được hiểu là “Docker có thể xóa an toàn 7.10 + 0.42 + 5.20 + 8.50 GB”. Những cột là **số liệu accounting và ước lượng khả năng thu hồi theo quan hệ sử dụng được Engine ghi nhận**, không tự biết giá trị nghiệp vụ, điểm rollback hay hợp đồng lưu giữ dữ liệu.

### 2.1. Các cột chính

| Cột | Ý nghĩa thực hành | Lưu ý quan trọng |
| --- | --- | --- |
| `TYPE` | Nhóm tài nguyên: Images, Containers, Local Volumes, Build Cache | Không đại diện toàn bộ ổ đĩa của hệ điều hành |
| `TOTAL` | Số đối tượng Engine đang tính trong nhóm | Không phải kích thước; số object nhiều không nhất thiết chiếm nhiều disk |
| `ACTIVE` | Số đối tượng được coi là đang được sử dụng/tham chiếu theo quy tắc của Engine | Không đồng nghĩa đối tượng có traffic hay không còn giá trị nếu inactive |
| `SIZE` | Dung lượng Engine quy cho nhóm theo logic storage hiện tại | Có sharing, metadata, storage-driver/platform differences |
| `RECLAIMABLE` | Ước lượng dung lượng có thể thu hồi từ tài nguyên được xem là không còn được sử dụng | **Không phải** danh sách tài nguyên được phép xóa; không bảo đảm số bytes giải phóng thực tế |
| `(%)` | Tỷ lệ số liệu reclaimable trên size được trình bày | Không phải % disk free và không thay backup policy |

Một số phiên bản Docker hiển thị khác ở nhóm Build Cache hoặc cách tính tỷ lệ; output chi tiết và các tùy chọn `--format` có thể thay đổi theo phiên bản. **Đọc ý nghĩa theo chính Engine đang dùng** và không hard-code vị trí cột khi xây collector.

### 2.2. `ACTIVE` là trạng thái liên kết, không phải mức độ bận rộn

Ví dụ:

- Image có container còn tham chiếu — kể cả **container đã stop** — có thể được tính là active theo image usage accounting.
- Một volume có container còn tham chiếu có thể là active dù container đó tạm dừng; một volume **không được container tham chiếu** có thể chứa database backup hoặc dữ liệu cần phục hồi.
- Build cache có mức độ sử dụng và điều kiện reclaim khác cách hiểu “service đang chạy”. Một cache record có thể hữu ích cho build sắp tới dù chưa được truy cập gần đây.
- Container stopped có thể có writable layer và logs phục vụ điều tra sự cố; đừng suy stopped nghĩa là vô giá trị.

Từ `TOTAL=31, ACTIVE=21` ở Local Volumes, chỉ biết Engine phân loại 10 volumes là chưa active theo quan hệ hiện tại; **không thể** kết luận 10 volumes đó được phép xóa.

### 2.3. Chọn đúng Docker Engine trước khi kết luận

```bash
docker context show
docker context ls
docker version
docker info --format '{{.Name}} {{.DockerRootDir}}'
docker system df
```

- `docker context show` cho biết context CLI đang chọn.
- `docker version` giúp phân biệt CLI với Engine API/runtime version.
- `docker info` lấy thông tin từ **daemon**, bao gồm Docker Root Dir khi được hỗ trợ.
- Một Docker context remote có thể báo dung lượng trên **server xa**; lệnh `df -h` chạy trên laptop sẽ không đo cùng filesystem.
- Với Docker Desktop, Engine thường chạy trong Linux VM/disk image; đường dẫn Docker Root Dir ở **bên trong VM**, không nhất thiết hiện như thư mục trực tiếp ở host Windows/macOS.

**Quy tắc:** Trước khi đối chiếu hai lần đo, phải ghi lại context/daemon identity. Không so `docker system df` của Engine A hôm nay với Engine B hôm qua rồi gọi đó là tốc độ tăng.

### 2.4. Bản chụp chứ không phải thời gian thực và không phải hóa đơn ổ đĩa

`docker system df` quan sát trạng thái **tại thời điểm gọi**. Trong lúc build, pull, ghi logs hoặc xoay volumes, số liệu có thể đổi giữa hai lần chạy. Ngoài ra, physical disk usage của host còn phụ thuộc:

- CoW, filesystem metadata, block allocations, sparse files, compression/deduplication.
- Log files do Docker daemon/container lưu và log rotation behavior.
- Bind mount source hoặc data nằm ngoài Docker-managed storage.
- Docker daemon metadata, containerd state, registry caches, hệ điều hành và ứng dụng khác.
- BuildKit driver khác nhau, cache ở builder khác, remote builders.
- Dung lượng ảo/allocated file của Docker Desktop VM.

Do đó, **đừng dùng tổng các dòng SIZE làm đẳng thức với `df -h` của host**. Dùng chúng để **phân loại hướng điều tra**, rồi đo filesystem thật trên đúng daemon host bằng nguồn giám sát hệ điều hành.

## 3. Đọc `-v`: từ bảng tổng hợp đến từng đối tượng

Khi thấy Images tăng hoặc Local Volumes chiếm nhiều, bước tiếp theo là:

```bash
docker system df -v
```

Trên nhiều phiên bản Engine, đầu ra chi tiết chứa các bảng cho Images, Containers, Local Volumes và Build Cache. Ví dụ **minh họa định dạng** (giá trị không phải output của một Docker host cụ thể):

```text
Images space usage:
REPOSITORY   TAG   IMAGE ID     SIZE      SHARED SIZE   UNIQUE SIZE   CONTAINERS
my-api       1.2   0a1b...      1.10GB    800MB         300MB         2
my-api       1.3   9c2d...      1.18GB    820MB         360MB         1

Containers space usage:
CONTAINER ID   IMAGE       SIZE     NAMES
aabb...        my-api:1.2  240MB    api-old
ccdd...        my-api:1.3  9MB      api-new

Local Volumes space usage:
VOLUME NAME    LINKS   SIZE
app-data       1       5.60GB
old-backup     0       8.10GB
```

Các cột phụ thuộc Engine version, driver và độ rộng terminal. Một số builder/Engine cung cấp bảng Build Cache riêng có record metadata. Nếu `-v` không hiển thị đúng thông tin cần, dùng lệnh chuyên biệt `docker image ls`, `docker container ls -a`, `docker volume ls`, `docker builder du` hoặc `docker buildx du` trong phạm vi được hỗ trợ.

### 3.1. Không cộng các dòng IMAGE SIZE một cách máy móc

Hai image versions có thể cùng dùng các layers cơ sở (OS libraries, language runtime). Nếu cộng `1.10GB + 1.18GB = 2.28GB` từ bảng ví dụ rồi bảo Docker cần đúng 2.28GB vật lý, bạn có thể **đếm trùng** phần shared layer.

Cột `SHARED SIZE`/`UNIQUE SIZE` giúp nhận diện sự dùng chung. Tuy nhiên, kích thước được tính phụ thuộc snapshotter/storage driver và cách Engine định nghĩa sharing; không nên tự cộng mọi unique size rồi kỳ vọng khớp toàn bộ Docker Root Dir. Build cache còn có thể tham chiếu/cùng dùng dữ liệu layers.

### 3.2. Một container có SIZE nhỏ không có nghĩa app ít chiếm đĩa

Container có `SIZE=9MB` ở phần Containers thường nói đến **writable container layer**, không phải tổng kích thước image + mounted volumes + toàn bộ logs + backup.

Nếu database ghi dữ liệu vào named volume 20GB, writable layer container có thể gần 0 trong khi storage thực sự lớn. Nếu app ghi log ra stdout với logging driver không giới hạn, host filesystem có thể đầy dù container `SIZE` không phản ánh tương xứng. Vì vậy, phải đọc đồng thời cả **Containers**, **Local Volumes** và thông tin log driver.

### 3.3. Một volume có LINKS=0 chưa phải dữ liệu rác

`LINKS` trong bảng volumes thường biểu diễn số container liên kết/tham chiếu tới volume (không phải số file hay số kết nối database). Nếu `old-backup` có `LINKS=0`, Docker không biết rằng nó có thể là bản backup dự phòng dùng cho đợt restore tháng sau.

Đánh dấu volume “không còn container tham chiếu” là **tín hiệu cần owner review**, không phải chỉ thị xóa. Cần xác minh:

- Tên volume thật, labels, project và chủ sở hữu.
- Đây là volume chứa dữ liệu live, backup, migration artifact hay tài nguyên thử nghiệm?
- Có application ngoài Docker đang dùng backing storage không?
- Backup/restore và retention policy là gì?
- Có triển khai/rollback dự kiến cần lại volume này không?

### 3.4. Chi tiết không luôn bằng một bảng ổn định cho máy đọc

Docker có thể cung cấp `docker system df --format` với template tùy phiên bản. Trước khi làm automation:

```bash
docker system df --help
docker system df -v
```

Không parse bằng `cut -d' '` hoặc index cột cố định rồi đưa ra lệnh xóa. Đơn vị `kB/MB/GB`, số cột, khoảng trắng và dấu % có thể thay. Nếu cần xuất số liệu máy đọc được, hãy dùng các định dạng output/API được Engine version hỗ trợ và schema đã kiểm chứng trên môi trường của mình; collector nên lưu **timestamp, daemon identity, units và version**.

## 4. Images: hiểu shared layers, tag, dangling và cơ hội reclaim

### 4.1. Image là tập metadata/layers, tag chỉ là tên tham chiếu

`docker image ls` hoặc `docker images` hiển thị danh sách image references. Một image có thể có nhiều tags; tags thay đổi mà không nhất thiết tạo layers mới. Hai image versions cũng có thể dùng chung base layers. Khi bạn pull `node:22-alpine` và build nhiều ứng dụng Node từ base ấy, shared layers giúp giảm physical storage so với việc lưu bản sao đầy đủ cho mỗi tag.

Các lệnh **chỉ đọc**:

```bash
docker image ls
docker image ls -a
docker system df -v
docker image inspect --format '{{.Id}}' TEN_IMAGE
```

`TEN_IMAGE` là image reference thật, không chạy nguyên văn placeholder. `image ls -a` giúp thấy images bị ẩn bởi filter mặc định/định dạng UI tùy phiên bản.

### 4.2. Dangling image không tự đồng nghĩa “không có giá trị”

Image `<none>:<none>` thường được gọi là *dangling* khi không còn tag tham chiếu theo quy tắc Docker. Nó có thể là kết quả build lặp lại, layer trung gian, image được giữ bởi container cũ, hoặc artifact mà người vận hành muốn dùng để rollback.

```bash
docker image ls --filter dangling=true
docker container ls -a
```

Quan trọng: nếu một **container đã dừng** vẫn được tạo từ image ID đó, việc gỡ tag/layer có thể không giải phóng bytes như mong muốn. Đừng xóa stopped containers trong production chỉ để tạo điều kiện “image reclaimable” nếu chưa xác định giá trị logs/data/rollback.

### 4.3. Virtual size, shared size và unique size

Hình dung image A và B:

```text
base layers:      300 MiB (dùng chung)
image A changes:   40 MiB
image B changes:   80 MiB
--------------------------------
size nhìn riêng: A=340 MiB, B=380 MiB
unique hợp lý: A~40 MiB, B~80 MiB
storage layers dùng chung: ~420 MiB
```

Đây là mô hình **giản lược**, không phải công thức chính xác cho mọi snapshotter/host. Phần image metadata, compression/dedup, manifest config và BuildKit cache có thể khiến con số Engine khác ví dụ. Điểm cần nhớ là **không thể cộng size của các image references như cộng bốn file hoàn toàn độc lập**.

### 4.4. Khi nào image có thể gỡ?

Trước khi cân nhắc remove image, kiểm tra:

1. Có container **running hoặc stopped** nào đang tham chiếu image ID?
2. Image có là release được giữ cho rollback, canary hoặc offline recovery không?
3. Registry có bản sao tin cậy và có quyền pull lại không?
4. Base image/pinned digest có cần cho build sắp tới không?
5. Nếu nhiều tags trỏ cùng image ID, gỡ một tag có thực sự giải phóng bytes không?
6. Host có ở môi trường air-gapped, link chậm, rate-limited hoặc production disaster recovery không?

`RECLAIMABLE` không thay câu trả lời của các câu hỏi này. Nếu remove diễn ra sau approval, cần đo lại disk và kiểm thử ứng dụng; không hứa sẽ giải phóng chính xác `UNIQUE SIZE` được báo.

### 4.5. Image lớn không đồng nghĩa writable layer lớn

Một image 1.2GB có thể phục vụ container chỉ ghi vài KiB ở writable layer. Ngược lại, image 50MB có thể chạy ứng dụng ghi hàng chục GiB vào `/tmp` hoặc database files trong writable layer nếu không dùng volume đúng chỗ. Cần tách:

- **Image size**: artifact/layers cần cho container.
- **Writable layer**: thay đổi filesystem gắn với container instance.
- **Volumes**: dữ liệu được mount ngoài writable layer.
- **Logs/cache**: có các vị trí lưu và accounting riêng.

Không chữa một volume tăng do dữ liệu người dùng bằng cách optimize Dockerfile image trước khi xác định nguyên nhân.

## 5. Containers: đo writable layers nhưng đừng bỏ sót logs

### 5.1. Writable layer là gì?

Container thường có một tầng ghi riêng bên trên image read-only layers (copy-on-write). Khi ứng dụng thay/sinh file ở đường dẫn thuộc writable filesystem, dữ liệu có thể tăng trong layer đó. Khi container bị **xóa và tạo lại**, dữ liệu chỉ ở writable layer cũ không được bảo đảm giữ; dữ liệu cần persistence phải chuyển sang managed volume/object storage.

Kiểm tra các container đang có:

```bash
docker container ls
docker container ls -a
docker system df -v
```

Một container stopped vẫn có writable layer. Nếu nó có file quan trọng chưa chuyển sang volume, xóa container có thể đồng thời xóa dữ liệu đó.

### 5.2. Inspect writable layer cụ thể

Trên Docker Engine/CLI hỗ trợ tùy chọn tính size:

```bash
docker container inspect --size \
  --format 'name={{.Name}} size_rw={{.SizeRw}} size_rootfs={{.SizeRootFs}}' \
  TEN_CONTAINER_ID
```

- `SizeRw`: ước lượng bytes ở writable container layer.
- `SizeRootFs`: kích thước gộp image + writable filesystem view theo cơ chế inspect.
- `TEN_CONTAINER_ID` phải thay bằng ID thật từ `docker container ls -a`.
- Thông số size có thể không khả dụng hoặc tốn chi phí đo tùy driver/runtime; nếu field trống, ghi **không đo được** thay vì đoán bằng image size.

Đừng lấy `SizeRootFs` rồi cộng thêm image SIZE cho cùng container: bạn có thể đếm trùng dữ liệu mà size root filesystem đã bao gồm.

### 5.3. Logs có thể làm đầy disk mà `docker system df` không giải thích đủ

Ứng dụng ghi liên tục ra stdout/stderr. Docker logging driver thu nhận logs; đường lưu có thể nằm trong Docker Root Dir, journal hoặc external logging service tùy driver. Kích thước log **không nhất thiết được phản ánh như writable layer** của container.

```bash
docker info --format '{{.LoggingDriver}}'

docker container inspect --format \
  '{{json .HostConfig.LogConfig}}' TEN_CONTAINER_ID
```

Với hệ thống cho phép Docker `local` driver và rotation, một cấu hình Compose mẫu:

```yaml
services:
  api:
    image: example/api:1.0
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
```

Image là placeholder, không chạy trực tiếp. Logging driver khác `json-file`, `journald`, remote syslog hoặc `none` có đặc tính retention/đọc log khác. Đổi log driver/options thường cần tạo container mới mới có hiệu lực; phải kiểm tra compatibility với `docker logs`, collector và compliance retention.

### 5.4. Writable layer tăng nhanh thường là dấu hiệu kiến trúc

Nếu một service tạo bản dump/temporary files trong `/var/tmp` hoặc `/app/output` mà không quản trị vòng đời, mỗi lần chạy có thể làm layer tăng. Cần hỏi:

- File có phải dữ liệu nghiệp vụ cần giữ? Nếu có, chuyển sang volume/storage và backup.
- File chỉ là cache có thể tái tạo? Nếu có, thiết kế quota/expiry/tmpfs phù hợp.
- File được tạo mỗi request hay mỗi worker? Có memory/disk leak logic không?
- Log có bị ghi thành file bên trong container thay vì stdout/stderr không?
- Container tồn tại quá lâu nhưng không được thay/clean có làm files tích lũy không?

**Không giải pháp mặc định** bằng xóa container nếu chưa biết file trong layer có giá trị cần phục hồi. Một build/recreate có thể làm dữ liệu biến mất khỏi ứng dụng, tạo sự cố nghiêm trọng hơn cảnh báo dung lượng.

## 6. Local Volumes: `RECLAIMABLE` không biết giá trị dữ liệu nghiệp vụ

### 6.1. Vì sao volume quan trọng hơn một cache có thể tải lại?

Docker volumes là cơ chế lưu dữ liệu độc lập với writable container layer. Một volume có thể lưu:

- Database data files, WAL, object indexes.
- Tệp người dùng tải lên, tài liệu được sinh trong runtime.
- Dữ liệu migration hoặc checkpoint giữa các lần chạy.
- Repository cache, registry storage, artifacts cần rollback.
- Bản backup offline/định kỳ chờ kiểm chứng khôi phục.

Nếu container bị xóa, **named volume thường vẫn tồn tại** cho đến khi có hành động xóa volume cụ thể. Vì vậy, một named volume không còn container tham chiếu có thể rất cần thiết, hoặc có thể là tài nguyên bị bỏ quên. Docker Engine không hiểu business owner/retention và không thể tự quyết định an toàn.

### 6.2. Kiểm kê volume mà không thay đổi dữ liệu

```bash
docker volume ls
docker system df -v

# Thay TEN_VOLUME bằng volume thực đã được phép kiểm tra:
docker volume inspect TEN_VOLUME
```

`docker volume inspect` cung cấp driver, scope, mountpoint, labels và tùy phiên bản có options khác. Một mountpoint của `local` driver dưới Docker Root Dir **không có nghĩa** bạn nên vào trực tiếp thư mục đó để xóa file. Docker có thể dùng userns/rootless, snapshotter, namespaces và mount ownership khác nhau.

**Không nên** dùng `du -sh /var/lib/docker/volumes/*` trên một host bất kỳ rồi coi đó là cách đo chính thức cho mọi storage driver. Nó có thể không thấy remote volumes, không chính xác với VM/rootless hoặc vượt quyền filesystem. Ưu tiên `docker system df -v` và storage observability được quản trị; chỉ dùng host inspection khi được phép và hiểu driver.

### 6.3. `Local Volumes` chưa bao trùm mọi nguồn dữ liệu

Một service Compose có thể dùng:

```yaml
services:
  db:
    image: example/db:1.0
    volumes:
      - type: volume
        source: db-data
        target: /var/lib/db

  web:
    image: example/web:1.0
    volumes:
      - type: bind
        source: ./uploads
        target: /srv/uploads

volumes:
  db-data:
```

Đây là **ví dụ cấu trúc**; images chỉ là placeholder. `db-data` là named local volume (nếu dùng default local driver). `./uploads` là **bind mount** trỏ filesystem host. Nếu `./uploads` chiếm 80GB, không nên mặc định `docker system df` báo nó dưới Local Volumes. Network volumes/remote plugins cũng có semantics accounting khác.

Do đó, tổng filesystem utilization trên Docker host có thể tăng mạnh dù bảng `Local Volumes` chỉ tăng ít. Phải phân loại **volume managed bởi Docker**, **bind mount paths**, **remote storage** và **filesystem ngoài Docker**.

### 6.4. `LINKS=0` không có nghĩa không ai cần volume

Một số volume có thể không còn được container nào mount vì:

- Project Compose được `down` bình thường để bảo trì.
- Database đang chờ khôi phục từ snapshot.
- Volume backup giữ theo retention 30/90 ngày.
- Stack đã đổi tên project, tạo volume mới, volume cũ được giữ để điều tra.
- Job one-off đã exit và container đã được remove.

Khi muốn xác nhận có container nào còn tham chiếu:

```bash
docker container ls -a
docker volume inspect TEN_VOLUME
```

Trong một số phiên bản Docker có thể dùng các filter phù hợp khi liệt kê containers/volumes; ưu tiên xem tên/container mounts qua inspect thay vì tin vào một biểu thức filter chưa kiểm tra. Một volume hoàn toàn không được Docker container nào sử dụng **vẫn** có thể được giữ theo chính sách ngoài Docker.

### 6.5. Tên volume, labels và Docker Compose project

Compose thường tạo tên vật lý theo dạng `<project>_<volume>` trừ khi chỉ định name/external. Do đó `db-data` trong YAML có thể xuất hiện thành `checkout_db-data` trên Engine.

```bash
docker compose ls
docker volume ls
docker volume inspect TEN_VOLUME
```

Nếu project name thay đổi, một volume mới có thể được tạo, trong khi volume cũ vẫn còn. Đây là tình huống vừa khiến `docker system df` thấy dung lượng tăng, vừa khiến ứng dụng tưởng “mất dữ liệu”. **Không xóa volume cũ** trước khi xác nhận đã backup/migrate và ứng dụng đang trỏ đúng storage.

### 6.6. Các câu hỏi bắt buộc trước khi reclaim volume

| Câu hỏi | Bằng chứng tối thiểu |
| --- | --- |
| Ai sở hữu volume? | Labels, Compose project, application/team inventory |
| Có chứa dữ liệu không thể tạo lại? | Dữ liệu nghiệp vụ, backup policy, restore test |
| Volume hiện được tham chiếu không? | `LINKS`, containers inspect, workflow schedules |
| Tên volume thay đổi do deploy không? | Project history, deployment records |
| Có volume khác đang dùng chung underlying storage? | Driver/documentation, storage owner |
| Có khả năng rollback/recovery không? | Restore plan, retention, runbook |
| Ai phê duyệt xóa và xóa bao giờ? | Change ticket, owner, maintenance window |

**Quy tắc vận hành:** Đối với volumes, giá trị `RECLAIMABLE` mang nghĩa **Docker nghĩ không còn references thích hợp để giữ theo policy của nó**, không phải xác nhận quyền xóa dữ liệu của doanh nghiệp.

## 7. Build Cache: vì sao CI và BuildKit làm disk tăng?

### 7.1. Build cache là tài nguyên riêng với images đang chạy

BuildKit giữ các kết quả intermediate layers, source snapshots, metadata, cache records và nội dung phục vụ tăng tốc các lần build sau. Khi bạn sửa `src`, BuildKit có thể tái sử dụng bước `RUN npm ci` nếu lockfile không đổi. Cache có thể tăng theo:

- Nhiều commits, branches, Pull Requests hoặc release channels.
- Nhiều `--platform`: linux/amd64, linux/arm64, v.v.
- Nhiều build targets, toolchains, dependencies và Dockerfiles.
- Build steps sinh artifacts tạm, compiler caches.
- Buildx named builders hoặc builder containers dùng state riêng.
- Retention/GC chưa được cấu hình hoặc CI jobs tạo builders mới.

Một Docker host ít runtime containers vẫn có thể đầy vì build cache. Ngược lại, production node chỉ pull prebuilt images có thể có ít BuildKit cache nhưng nhiều local volumes.

### 7.2. Bắt đầu từ tổng hợp và builder cụ thể

```bash
docker system df
docker system df -v

# Tùy Docker CLI/Engine hỗ trợ:
docker builder du

# Xem Buildx builders đang được định nghĩa:
docker buildx ls

# Xem cache usage của builder được chọn, khi lệnh hỗ trợ:
docker buildx du
```

**Quan trọng:** Buildx có thể dùng builder drivers như `docker`, `docker-container`, `remote` hoặc `kubernetes`. Cache của **named builder `docker-container`** có thể được giữ trong builder volume/container riêng; cache ở remote builder không nhất thiết được phản ánh đầy đủ trong `docker system df` của Engine đang được hỏi. Vì vậy khi Buildx/CI builds đang dùng nhiều builders, cần **đối chiếu builder đang được chọn** và nơi lưu cache của nó.

Không suy `docker system df` báo Build Cache 0 nghĩa là mọi build cache liên quan đến pipeline CI đều bằng 0.

### 7.3. `ACTIVE`, cache age và `RECLAIMABLE`

Build cache có tính giá trị tương lai: một record không được dùng gần đây có thể giúp rebuild nhanh sau incident; một record dung lượng lớn cũng có thể được thay/tạo lại khi build mới. Cần đánh giá:

- Cache dùng cho nhánh/build target nào?
- Cache có còn tham chiếu hoặc được bảo vệ theo GC policy của builder không?
- Tần suất build, băng thông mạng, latency và chi phí pull/build lại.
- Có đang giữ cache cho platform/release cần rollback không?
- Có remote cache export/import theo policy không?
- Bộ build đang có job chạy dở dang hay không?

Dọn cache thường **không xóa mã nguồn trong Git/registry images**, nhưng có thể làm lần build sau chậm đáng kể, tăng bandwidth/CPU, và với một số workflow không bảo đảm tái lập, bộc lộ lỗi build vốn bị cache che lấp. Không làm trong giờ CI cao điểm nếu chưa tính tác động.

### 7.4. Docker build cache khác application cache và registry storage

| Nguồn tăng đĩa | Có hiển thị trong `docker system df`? | Hướng điều tra |
| --- | --- | --- |
| Image layers trên daemon | Thường có ở Images | `docker system df -v`, image/container refs |
| Writable container layer | Thường có ở Containers | `docker container inspect --size` |
| Named local volume | Thường có ở Local Volumes theo driver | `docker volume inspect`, owner |
| Builder cache dùng Docker-integrated storage | Thường có ở Build Cache tùy builder/driver | `docker builder du`, `buildx du` |
| Buildx remote/Kubernetes cache | Không nhất thiết | Builder host/cluster metrics |
| App cache ở bind mount `./cache` | Không nên mặc định được tính là Docker Local Volumes | Host filesystem usage/owner |
| Remote container registry storage | Không phải local images trên daemon | Registry storage metrics |
| Docker logs/journald/external logs | Không được bảo đảm thể hiện đầy đủ qua các dòng `system df` | Logging driver/rotation/host disk |
| Docker Desktop VM disk allocation | Không trực tiếp là một nhóm trong bảng | Desktop VM/disk image metrics |

Đây là bảng **phân loại chẩn đoán**, không phải cam kết chính xác cho mọi Engine version/driver.

### 7.5. Chính sách GC quan trọng hơn dọn tùy hứng

BuildKit/Buildx có cơ chế garbage collection (GC) và tùy chọn prune; cách cấu hình phụ thuộc builder driver và version. Ở pipeline CI, nên lựa chọn:

1. **Max storage/keep storage** và các rule tuổi/sử dụng theo policy.
2. Builder lifecycle: builder lâu dài có GC, builder ephemeral có cleanup được quản trị.
3. Cache export/import phù hợp với tốc độ build và bảo mật supply chain.
4. Alert theo dung lượng builder thực sự và mức trống của filesystem chứa cache.
5. Không để nhiều jobs tự prune builder chung khi một build khác đang dùng cache.

Ví dụ `docker builder prune` hoặc `docker buildx prune` là **lệnh có thể xóa cache**, không nằm trong lab chỉ đọc của bài. Chỉ sử dụng sau khi chọn đúng builder, xem hướng dẫn `--help` trên phiên bản đang dùng, tính tác động và được phép bởi owner. **Không chạy prune toàn daemon chỉ vì cột Build Cache báo lớn**.

## 8. Docker Root Dir, Docker Desktop, remote Engine và số liệu filesystem

### 8.1. Docker Root Dir nằm trên daemon host, không mặc định tại `/var/lib/docker`

```bash
docker context show
docker info --format '{{.DockerRootDir}}'
docker info --format '{{.Driver}}'
docker info --format '{{.LoggingDriver}}'
docker system df
```

- Rootful Docker Engine trên Linux truyền thống thường lưu dữ liệu ở Docker Root Dir như `/var/lib/docker`, nhưng cấu hình có thể khác.
- Rootless Docker có thể dùng đường dẫn trong home của tài khoản vận hành và user namespaces.
- Docker Desktop thường dùng Linux VM/disk image; disk mà host macOS/Windows quan sát có cách accounting khác từ daemon nội bộ.
- Storage driver như `overlay2` hoặc image store dựa containerd có thể tính/giữ snapshots khác nhau.
- Remote Docker context trả số liệu từ remote daemon, không phải máy client.

Do đó, không viết automation giả định “mọi máy Docker đều dùng `/var/lib/docker` và có thể du trực tiếp thư mục đó”.

### 8.2. So sánh với sức chứa filesystem của host

Trên **chính Linux daemon host** (không phải laptop nếu daemon remote), có thể dùng công cụ hệ điều hành để kiểm tra:

```bash
# Đo bằng công cụ OS của daemon host; không tự chạy trên production nếu chưa được cấp quyền.
df -h
df -i
```

- `df -h`: tổng capacity/used/available theo filesystem mounts.
- `df -i`: số inodes; filesystem có thể báo “No space left on device” do **hết inodes** dù bytes available vẫn còn.
- `docker system df`: phân nhóm Docker resources, không tự thay thế hai chỉ số trên.
- Filesystem cho Docker Root Dir có thể dùng chung với systemd journal, applications và filesystem khác.

Nếu chạy `df -h` trên **client laptop** đang kết nối remote daemon, số liệu đó **không thể đối chiếu trực tiếp** với `docker system df` của server. Với Docker Desktop, cần thêm màn hình/telemetry về VM disk allocation nếu muốn hiểu disk host đã chiếm.

### 8.3. Tại sao sau khi xóa image, `df -h` không tăng đúng số báo reclaimable?

Có nhiều lý do:

- Shared layers vẫn được image/container/cache khác tham chiếu.
- Size Engine là số liệu logic/snapshotter, filesystem blocks/metadata là phép đo khác.
- Một process/log writer tiếp tục ghi data trong lúc cleanup.
- Sparse file/VM disk image có thể không giảm physical host file size ngay sau khi bỏ dữ liệu bên trong VM.
- Overlay/snapshot layers, reserved filesystem blocks và background GC chưa hoàn tất.
- Một mount/file đã bị unlink nhưng vẫn có process giữ open file descriptor, nên không giải phóng blocks ngay (phải điều tra bằng host tools được cấp phép).
- Alert dựa một mount khác với Docker Root Dir.

Do vậy đánh giá reclaim phải ghi **baseline**, **hành động**, **kết quả Docker**, **kết quả filesystem host**, **tình trạng ứng dụng**, không chỉ so một con số RECLAIMABLE.

### 8.4. Giới hạn scope quan sát

`docker system df` không phải:

- Lệnh thống kê CPU/RAM; dùng `docker stats` và hệ thống metrics cho tài nguyên runtime khác.
- Công cụ kiểm kê dữ liệu nhạy cảm trong volume; không cho biết file nào chứa PII.
- Công cụ chứng minh backup có thể restore.
- Bản kiểm tra vulnerability/SBOM/provenance của image.
- Máy phân tích dung lượng remote registry hoặc cloud object storage.
- Cơ chế giám sát 24/7 hay alert threshold tự động.
- Công cụ dọn dẹp; **lệnh df là phép đo**, không xóa dữ liệu.

Với hạ tầng nhiều Docker Engines, cần thu metrics cho **từng daemon** rồi gộp theo nhãn môi trường, không kết luận từ một context đại diện cho cả cluster.

## 9. Lab an toàn: tạo dữ liệu nhỏ trong writable layer và named volume

Mục tiêu lab là tự chứng minh: **cùng một container có thể tăng writable layer và volume riêng**, trong khi image layers không cần tăng tương ứng. Sử dụng dữ liệu test nhỏ, tên tài nguyên rõ ràng, không chạy prune.

### 9.1. Điều kiện và ranh giới an toàn

- Chỉ dùng Docker host dev/lab được phép, còn đủ dung lượng (cần khoảng vài chục MiB cộng image Alpine).
- Các tên `df-lab-container` và `df-lab-data` **chưa tồn tại**; nếu đã có, **không ghi đè**, chọn tên lab khác và thay nhất quán.
- Không chạy lab trên Engine production, không dùng tên volume của workload thật.
- Có khả năng pull image `alpine:3.21` từ registry được phê duyệt.
- Các command bên dưới chỉ tạo dữ liệu `16 MiB` ở named volume và `8 MiB` ở writable container layer.
- Không dùng `--privileged`, host bind mount, Docker socket hoặc lệnh xóa hàng loạt.
- Khác biệt số liệu thực tế phụ thuộc CoW/compression/block accounting; mong đợi **xu hướng**, không ép khớp chính xác từng MiB.

### 9.2. Chụp baseline của Engine trước thử nghiệm

```bash
docker context show
docker system df
docker system df -v

# Đảm bảo không trùng tên.
docker container ls -a --filter name=df-lab-container
docker volume ls --filter name=df-lab-data
```

Nếu những tên này đã có dữ liệu, dừng bước tạo và chọn tên khác thay vì `docker container rm -f` hay `docker volume rm -f`. Lưu lại baseline cùng timestamp và context, vì host khác có thể build trong lúc lab chạy.

### 9.3. Tạo named volume và container thử nghiệm

```bash
docker volume create df-lab-data

docker run \
  --name df-lab-container \
  --label lesson.docker.df=lab \
  --mount type=volume,src=df-lab-data,dst=/data \
  alpine:3.21 \
  sh -c '
    dd if=/dev/zero of=/data/volume.bin bs=1M count=16
    dd if=/dev/zero of=/tmp/writable.bin bs=1M count=8
    du -h /data/volume.bin /tmp/writable.bin
  '
```

Giải thích:

- `docker volume create` tạo named volume do Docker quản lý.
- `--mount type=volume,src=df-lab-data,dst=/data` gắn volume vào `/data`.
- `/data/volume.bin` nằm trên **named volume**, không ở writable container layer.
- `/tmp/writable.bin` không thuộc volume của ví dụ, nên thường nằm trong **writable layer** của container.
- `dd` tạo file bằng zero bytes, khoảng 16 MiB và 8 MiB tương ứng theo môi trường; CoW/compression và filesystem accounting có thể làm kết quả size báo cáo khác.
- Container chạy xong **thoát** nhưng được giữ lại vì không dùng `--rm`; đây là chủ ý để inspect writable layer và volume references.

**Lưu ý:** Nếu `dd` báo thiếu quyền/đĩa hoặc Docker image chưa có, không tự tăng count lên lớn hơn để “ép khác biệt”. Hãy kiểm tra quota/available space và giữ host an toàn. Không cần tạo file lớn hàng GiB cho bài học.

### 9.4. Đọc kết quả sau khi container exit

```bash
docker container ls -a --filter name=df-lab-container
docker volume inspect df-lab-data
docker system df
docker system df -v

docker container inspect --size \
  --format 'size_rw={{.SizeRw}} size_rootfs={{.SizeRootFs}}' \
  df-lab-container
```

Kỳ vọng về **quan hệ dữ liệu**:

| Đối tượng | File của lab | Phần Docker thường ghi nhận |
| --- | --- | --- |
| Image `alpine:3.21` | Image layers đã pull | Images |
| Container `df-lab-container` | `/tmp/writable.bin` (8 MiB) | Containers/writable layer |
| Volume `df-lab-data` | `/data/volume.bin` (16 MiB) | Local Volumes nếu local driver/accounting hỗ trợ |
| Build Cache | Không dùng Dockerfile build trong lab | Có thể không đổi do lab, nhưng host background jobs vẫn có thể thay |

Vì container đã exited, volume thường vẫn được **tham chiếu bởi container object** cho tới khi container bị remove, nên `ACTIVE`/`LINKS` có thể phản ánh quan hệ này ngay cả khi process không running. Dùng `docker volume inspect` và `docker container inspect` để kiểm chứng.

### 9.5. Nếu muốn chứng minh thay đổi sau khi xóa container mà giữ volume

Chỉ áp dụng cho **đúng container lab đã tạo**, sau khi bạn đã thu evidence; lệnh dưới có tác dụng xóa nên phải đọc kỹ tên:

```bash
# Chỉ xóa container lab đã exited, không -f, không dùng prune:
docker container rm df-lab-container

# Volume vẫn còn, vì không được xóa trong lệnh trên:
docker volume inspect df-lab-data
docker system df
docker system df -v
```

Khi container object bị remove, writable layer (và file `/tmp/writable.bin`) biến mất theo lifecycle. Named volume `df-lab-data` vẫn tồn tại cùng file `/data/volume.bin`. Lúc này volume có thể hiện `LINKS=0`/inactive, nhưng dữ liệu chưa tự mất.

**Đây là điểm học tập then chốt:** `RECLAIMABLE` đối với local volumes có thể tăng sau khi container bị xóa, mặc dù volume vẫn chứa **dữ liệu đã chủ động tạo**. Docker không biết dữ liệu đó quan trọng hay không.

### 9.6. Có thể xác minh dữ liệu volume còn bằng container đọc-only

Nếu policy môi trường cho phép tạo container lab thứ hai:

```bash
docker run --rm \
  --mount type=volume,src=df-lab-data,dst=/data,readonly \
  alpine:3.21 \
  sh -c 'ls -lh /data/volume.bin && du -h /data/volume.bin'
```

Lệnh chỉ đọc content metadata của file đã tạo, gắn volume `readonly`. Nó không cần thay đổi volume và sẽ remove **container phụ** sau khi kết thúc vì `--rm`. Nếu lab đang dùng rootless/LSM khác hoặc Docker Engine cần pull image, hành vi có thể khác; không nới quyền cao chỉ để đọc được file.

### 9.7. Dọn có kiểm soát, không xóa volume mặc định

Sau khi xác nhận volume chỉ chứa file test và được phép hủy:

```bash
docker volume inspect df-lab-data

# CHỈ SAU KHI đã xác nhận đây là volume lab dùng được phép xóa:
docker volume rm df-lab-data
```

`docker volume rm` là lệnh xóa **một named volume chỉ định**, không có chế độ rollback tự động. Nếu bạn còn muốn giữ dữ liệu để luyện tập hoặc volume có tên khác, **không chạy** lệnh xóa. Không dùng `docker system prune`, `docker volume prune` hay `docker system prune --volumes` để dọn lab.

Image `alpine:3.21` vẫn có thể nằm trong cache local; **không cố gỡ** nếu Engine còn workload khác dùng. Chỉ vì một lab dùng image đó không có nghĩa worker có quyền xóa image ở daemon shared.

### 9.8. Cách diễn giải sau lab

So sánh ba snapshots:

1. Trước khi tạo tài nguyên.
2. Sau khi container exit nhưng còn container object và volume.
3. Sau khi remove container nhưng giữ volume.

Bạn có thể quan sát **Images** tăng khi pull image lần đầu, **Containers** tăng vì writable layer, và **Local Volumes** tăng vì file dữ liệu. Sau remove container, `Containers` giảm và volume có thể chuyển inactive/được ước lượng reclaimable. Dung lượng vật lý không nhất thiết trùng số byte tạo bằng `dd` vì ảnh hưởng của filesystem/cache/snapshotter.

Đây là phép thử làm rõ **accounting và lifecycle**, không phải benchmark hiệu năng I/O, không đo Docker memory usage và không chứng minh có thể xóa toàn bộ dung lượng `RECLAIMABLE` của Engine production.

## 10. Biến `docker system df` thành chuỗi số liệu vận hành

Một bảng `system df` tại 10:00 chỉ trả lời “hiện tại dung lượng được Engine phân loại ra sao?”. Muốn dự báo **bao lâu nữa filesystem đầy** hoặc phát hiện BuildKit cache đang tăng bất thường, phải thu thập chuỗi thời gian có mốc đo và identity rõ ràng.

### 10.1. Bản ghi đo nên bao gồm những gì?

| Nhóm | Trường cần lưu | Vì sao? |
| --- | --- | --- |
| Định danh | Docker context, daemon name/ID, Engine version | Tránh trộn nhiều hosts/daemons |
| Thời gian | UTC timestamp, timezone và độ trễ lấy mẫu | So sánh đúng phiên đo |
| `docker system df` | TOTAL, ACTIVE, SIZE, RECLAIMABLE theo từng TYPE | Quan sát biến động Docker resources |
| Image detail | Image IDs, references, shared/unique, containers referencing | Phân biệt release mới vs duplication |
| Container detail | Container IDs, stopped/running, writable layer | Phát hiện process ghi data sai tầng |
| Volume detail | Volume names, links, owners, sizes theo khả năng driver | Điều tra persistent data, không tự gỡ volumes |
| Build detail | Builder identity/driver, cache usage, GC configuration | Phân biệt Docker builder với Buildx/remote cache |
| OS disk | Filesystem capacity, available bytes, inode usage | Biết áp lực thật trên disk chứa Docker data |
| Logs | Logging driver, rotation, ingestion rate | Truy nguyên disk growth do log |
| Workload | Số builds/rollouts, image digests, app traffic | Liên hệ thay đổi với nghiệp vụ |

Nếu chỉ lưu kết quả `docker system df` mà bỏ host/context identity, một hệ thống nhiều daemons có thể tạo ra “đồ thị dung lượng giảm 100%” chỉ vì collector vừa chuyển context.

### 10.2. Snapshot thủ công chỉ đọc

Trên một Docker host/lab, có thể ghi mốc đo:

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
docker context show
docker info --format 'daemon={{.Name}} root={{.DockerRootDir}}'
docker system df
docker system df -v
```

Các lệnh này **chỉ quan sát**, không xóa object. Với automation, nên dùng JSON/templates/API fields được phiên bản Docker hỗ trợ thay vì parse bảng bằng cột vị trí. Hệ thống thu thập phải xử lý CLI errors, empty outputs và thời gian đo lâu khi số volumes/images rất lớn.

Nếu dùng PowerShell hoặc Windows terminal, `date -u` không nhất thiết tồn tại; dùng đồng hồ UTC của shell tương ứng. Thông điệp cần ghi rõ timestamp/timezone, **không bắt buộc shell POSIX**.

### 10.3. Đặt lịch đo và alert theo tín hiệu hữu ích

Ví dụ một kế hoạch **tham khảo, không phải chuẩn bắt buộc**:

- Thu disk capacity/available/inodes của daemon host mỗi vài phút qua OS monitoring.
- Thu `docker system df` theo chu kỳ thưa hơn, ví dụ 15–60 phút tùy số đối tượng và chi phí đo.
- Lấy `system df -v` khi cần triage chi tiết hoặc trong cửa sổ được phê duyệt; không nhất thiết chạy trên tất cả hosts mỗi giây.
- Theo dõi Buildx builder cache ở nơi thực sự lưu dữ liệu.
- Alert khi free bytes giảm dưới **headroom an toàn đã định nghĩa**, tốc độ tăng bất thường hoặc disk/inodes gần cạn.
- Liên kết sự kiện build/rollout/logging changes để phân tích vì sao các nhóm tăng.

**Một alert chỉ nói “reclaimable cao” có thể sai mục tiêu.** Đĩa còn 70% free nhưng cache có thể reclaimed nhiều không phải incident; ngược lại, disk còn 1% free dù Images reclaimable nhỏ vẫn là sự cố cấp bách nếu logs/volumes đang tăng.

### 10.4. Tính tốc độ tăng và thời gian còn trống

Giả sử trên cùng Docker daemon, cùng filesystem, số liệu **minh họa**:

| Thời điểm | Available disk | Build Cache | Local Volumes |
| --- | --- | --- | --- |
| Thứ hai 09:00 | 80 GiB | 8 GiB | 30 GiB |
| Thứ ba 09:00 | 68 GiB | 14 GiB | 35 GiB |
| Thứ tư 09:00 | 55 GiB | 20 GiB | 40 GiB |

Dung lượng trống giảm khoảng 12–13 GiB mỗi ngày, trong khi cache tăng khoảng 6 GiB/ngày và local volumes tăng khoảng 5 GiB/ngày. Có thể đặt giả thuyết các builds và dữ liệu ứng dụng đang cùng góp phần, nhưng **chưa được kết luận** chỉ từ sự tương quan.

Nếu reserve an toàn là 25 GiB, còn 55 GiB available và tốc độ giảm giả định 12 GiB/ngày, khoảng thời gian trước khi chạm reserve là:

\[
T_{\text{reserve}} \approx \frac{55-25}{12} = 2.5\ \text{ngày}.
\]

Đây là **ước lượng tuyến tính** dùng để ưu tiên điều tra, không phải dự báo chính xác: workload, compression, filesystem behavior và log rates có thể thay đổi. Với production cần theo dõi tốc độ theo peak và lập kế hoạch mở rộng dung lượng trước khi chạm ngưỡng.

### 10.5. Biểu đồ nên có các series độc lập

Một dashboard tốt thường tách:

1. **Disk available %/bytes**, inode usage của filesystem thực.
2. **Images size/reclaimable** từ Docker Engine.
3. **Containers writable layer size**.
4. **Local Volumes size**, nếu driver hỗ trợ.
5. **Build Cache size**, theo builder identity nếu dùng Buildx.
6. **Log volume/ingestion rate** và hệ thống log store.
7. **Build count/deploy count** để đối chiếu changes.

Không cộng tất cả như thể cùng là một nguồn dữ liệu không giao nhau. Một số Docker accounting có chia sẻ layers, external volumes hay builder caches không thể tổng hợp theo phép cộng đơn giản.

### 10.6. Đừng biến `docker system df -v` thành một cuộc quét đĩa gây tải

Trên Engine có rất nhiều volumes/images, thao tác đo kích thước chi tiết có thể mất thời gian hoặc I/O. Trước khi thu thập dày đặc:

- Xem tài nguyên Engine/builder có đang chịu tải không.
- Giới hạn tần suất đo verbose; tránh nhiều collectors trùng.
- Có timeout, retries có giới hạn, lịch đo phù hợp.
- Khi daemon timeout, ghi “metric unavailable” thay vì số 0 (tránh false alert).
- Không làm scan trực tiếp hàng triệu file trong mounted DB volume chỉ để theo dõi mỗi phút.
- Thu chỉ số host filesystem từ OS telemetry riêng với Docker resource accounting.

## 11. Dọn dung lượng an toàn: phép đo trước, phê duyệt sau

### 11.1. Thứ tự xử lý khi disk gần đầy

Một chuỗi quyết định giảm rủi ro:

```mermaid
flowchart TD
    Alert["Disk available giảm / alert"] --> Scope["Xác nhận daemon context\nvà filesystem thật"]
    Scope --> Snapshot["Chụp Docker df + OS disk\nlogs/volumes/builder"]
    Snapshot --> Classify{"Nhóm nào tăng?"}
    Classify -->|Images| Images["Kiểm tra refs, stopped containers,\nrollback image digests"]
    Classify -->|Volumes| Vols["Xác định owner, backup,\nretention, restore policy"]
    Classify -->|Build cache| Cache["Builder identity, jobs active,\nGC policy/impact"]
    Classify -->|Logs/other| Logs["Logging driver, rotation,\nhost filesystem/inodes"]
    Images --> Approve{"Đã có kế hoạch\nvà phê duyệt?"}
    Vols --> Approve
    Cache --> Approve
    Logs --> Approve
    Approve -->|Chưa| Preserve["Giữ nguyên dữ liệu\nthu thập evidence/giảm tải an toàn"]
    Approve -->|Có| Change["Reclaim chọn lọc\ntrong maintenance policy"]
    Change --> Verify["Đo lại + ứng dụng healthy\n+ có rollback"]
```

Ở môi trường production đang sắp hết dung lượng, cần cả biện pháp **ổn định dịch vụ** (giảm log verbosity đúng policy, mở rộng disk, tạm dừng job build theo phê duyệt) chứ không chỉ xóa dữ liệu. Không tự chạy thao tác phá hủy khi chưa biết dữ liệu trên volume có cần phục hồi hay không.

### 11.2. Phân biệt các lệnh dọn dẹp — chỉ để hiểu phạm vi rủi ro

| Lệnh hoặc nhóm lệnh | Phạm vi tác động thường gặp | Rủi ro cần review |
| --- | --- | --- |
| `docker image prune` | Các images không còn tag/tham chiếu phù hợp theo tùy chọn | Có thể mất bản image cũ cần rollback hoặc cache pull |
| `docker image prune -a` | Mở rộng tới unused images theo Docker references | Mất artifacts đã pull phục vụ offline/recovery |
| `docker container prune` | Stopped containers theo policy | Mất writable layers, logs/evidence và container metadata |
| `docker builder prune` | Build cache của builder liên quan | CI builds có thể chậm, mất cache hữu ích |
| `docker buildx prune` | Buildx builder cache theo builder được chọn | Dễ nhầm builder; có thể tác động pipeline khác |
| `docker network prune` | Unused networks theo rules | Ảnh hưởng stacks/deployment tạm dừng |
| `docker volume prune` | Unused local volumes theo CLI/version filters | **Có thể xóa dữ liệu nghiệp vụ/backup** |
| `docker system prune` | Nhiều loại objects unused: containers, networks, images/cache theo flags | Phạm vi rộng, khó bảo toàn evidence/rollback |
| `docker system prune -a` | Mở rộng phạm vi unused images | Gây re-pull/cold starts, mất images giữ cho rollback |
| `docker system prune --volumes` | Bổ sung hành vi xóa volumes theo CLI/version semantics | **Nguy cơ mất dữ liệu không thể hoàn tác**, cần đặc biệt tránh |

Bảng trên để **nhận diện hậu quả**, không phải runbook yêu cầu thực thi. Flags/filter và định nghĩa “unused” có thể khác nhau theo Docker version; kiểm tra help và tài liệu version được tổ chức phê duyệt trước một hành động thật. Đặc biệt, một unused volume theo Docker không đồng nghĩa có thể xóa theo chính sách dữ liệu.

### 11.3. Vì sao không dùng `-f`/`--force` khi chưa kiểm chứng?

Một số lệnh prune có `--force` để bỏ bước xác nhận tương tác. Điều này **không làm lệnh chính xác hoặc an toàn hơn**; nó chỉ giảm cơ hội người vận hành nhận ra phạm vi quá rộng. Đối với production, thay vì đẩy “force” vào script, hãy có:

1. Tên/ID tài nguyên cụ thể đã được owner xác nhận.
2. Danh sách dependencies/containers/images references.
3. Backup/restore hoặc phương án re-pull/rebuild có thể chứng minh.
4. Tác động dự kiến tới CI builds và runtime.
5. Approved maintenance window và rollback plan.
6. Đo lại capacity/health sau khi thay đổi.

Nếu chưa có dữ liệu này, giải pháp đúng là **giữ nguyên hoặc tăng capacity hợp lệ trong lúc điều tra**, không phải đoán một lệnh prune.

### 11.4. Cleanup chọn lọc vẫn có thể ảnh hưởng workload

Ngay cả `docker container rm TEN_CONTAINER` chỉ xóa **một** container, nó cũng có thể làm mất:

- Writable layer chứa thông tin cần điều tra.
- Container logs/metadata chưa thu thập.
- Ability to restart stopped instance cho rollback.
- Mount references khiến volume chuyển từ active sang reclaimable.
- Một phần dependencies của workflow test/recovery.

Vì vậy phải xác minh đối tượng đúng Docker context và ownership trước khi remove. Đối với image, gỡ tag không nhất thiết giải phóng layer; đối với build cache, GC có thể ảnh hưởng throughput build. Không có hành động xóa “rõ ràng an toàn” chỉ dựa vào output của `docker system df`.

### 11.5. Sau cleanup, cần những phép đo nào?

```bash
docker context show
docker system df
docker system df -v
docker container ls -a
```

Ở Docker host được phép, theo dõi thêm OS disk bytes/inodes trên đúng filesystem, logs và app health. So:

- Số liệu Engine trước/sau; ảnh hưởng shared layers.
- Disk available thật, inode usage và tốc độ tăng tiếp.
- Số images/containers/volumes/builders còn.
- Service up/healthy, API smoke tests, latency/error rate và backlog.
- Khả năng rollback/re-pull/rebuild nếu hành động đã làm giảm cache.
- Dữ liệu volume quan trọng vẫn truy cập và backup policy không bị phá.

Nếu reclaimed bytes thấp hơn dự kiến, **không lặp prune rộng hơn một cách phản xạ**. Quay lại inventory layers, builder driver, logs, VM disk allocation và filesystem usage.

## 12. Phân tích sáu kịch bản tăng dung lượng thường gặp

### 12.1. Kịch bản A — CI build mỗi commit, cache tăng không ngừng

**Triệu chứng:** `docker system df` cho thấy Build Cache tăng từ 4GB lên 25GB sau vài ngày. Containers/Local Volumes gần như không đổi.

**Giả thuyết:** Nhiều branches, targets hoặc platforms tạo cache records, builder GC chưa phù hợp hoặc CI tạo named builders và giữ volumes. Điều tra:

```bash
docker system df -v
docker buildx ls
docker buildx du
docker builder du
```

Không mặc định cache của builder đang được CI dùng nằm trong Docker Engine được truy vấn. Kiểm tra buildx driver/selected builder, CI job log và Docker Root Dir. Điều chỉnh GC/retention theo team build pipeline, cân bằng cache hit rate và disk headroom. Không tự chạy `builder prune -a` giữa giờ build.

**Xác minh:** Cache ổn định theo chu kỳ build, disk available không giảm quá mức, build time/cache hit rate sau thay đổi vẫn chấp nhận được.

### 12.2. Kịch bản B — Images tăng theo mỗi deploy nhưng containers ổn định

**Triệu chứng:** Images SIZE/RECLAIMABLE tăng, số running services hầu như không đổi.

**Giả thuyết:** CI/CD pull nhiều image tags/digests, releases cũ được giữ hoặc base layers thay đổi. Điều tra:

```bash
docker image ls -a
docker system df -v
docker container ls -a
```

Chụp image IDs, tags, shared/unique size, containers referencing và list rollback images. **Đừng** tự xóa mọi image `<none>` hoặc unused images nếu host air-gapped/offline hay có runbook rollback phụ thuộc.

**Xác minh:** Retention phù hợp số releases cần giữ, pull/recovery được kiểm thử và dung lượng host ổn định. Việc xóa một image tag có thể không giải phóng layer nếu tag khác vẫn tham chiếu.

### 12.3. Kịch bản C — Volume tăng nhanh dù image size nhỏ

**Triệu chứng:** `Local Volumes` tăng liên tục; image/app binary nhỏ. Một container DB dùng named volume `db-data`.

**Giả thuyết:** Dữ liệu nghiệp vụ tăng tự nhiên, WAL/snapshots/backups giữ quá lâu, hoặc app ghi cache sai path. Điều tra:

```bash
docker system df -v
docker volume ls
docker volume inspect TEN_VOLUME
```

Xem ownership/retention/DB metrics và backup/restore. **Không dùng `docker volume prune` để “xóa rác”** trong môi trường DB. Volume có `LINKS=0` có thể là bản backup cần giữ.

**Xác minh:** Có capacity planning và cleanup **ở tầng ứng dụng/storage đúng policy** (ví dụ backup/WAL retention, archival) mà không làm mất dữ liệu. Docker không tự xác định file nào trong volume được phép xóa.

### 12.4. Kịch bản D — Disk host 95% nhưng `docker system df` nhỏ

**Triệu chứng:** OS báo filesystem chứa Docker sắp đầy, nhưng tổng các dòng `system df` nhìn không lớn.

**Giả thuyết:** Container logs, journald, bind mounts, files ngoài Docker, Docker Desktop VM image hoặc một mount khác. Điều tra:

```bash
docker context show
docker info --format '{{.DockerRootDir}}'
docker info --format '{{.LoggingDriver}}'
docker system df
```

Trên chính daemon host, kiểm tra disk/inode telemetry, log driver/rotation, Docker Root Dir mount và external/bind data. Không xóa image/volume theo phản xạ vì chúng có thể không phải nguồn làm đầy disk.

**Xác minh:** OS filesystem available tăng hoặc growth rate được kiểm soát từ nguồn đúng; Docker services vẫn chạy và logs cần giữ còn nguyên.

### 12.5. Kịch bản E — Docker Desktop đã xóa image nhưng file disk VM vẫn lớn

**Triệu chứng:** `docker system df` giảm rõ rệt sau reclaim hợp lệ trong Desktop VM, nhưng file/dung lượng Docker Desktop trên Windows/macOS chưa giảm tương ứng.

**Giả thuyết:** Dữ liệu bên trong VM được thu hồi nhưng virtual disk image của VM chưa được compact/reclaim theo cơ chế nền tảng.

**Cách tiếp cận:** Xác minh `system df` và free space **bên trong Engine VM** bằng công cụ được Docker Desktop hỗ trợ; xem policy của Docker Desktop version về disk image management. Không sửa/xóa thủ công file disk image hoặc chạy filesystem utilities trên host mà chưa có hướng dẫn chính thức và backup phù hợp.

### 12.6. Kịch bản F — Engine gần như không có images nhưng hệ thống báo hết inodes

**Triệu chứng:** Build/pull thất bại với `no space left on device`, `df -h` vẫn còn GB trống nhưng `df -i` gần 100% trên filesystem liên quan.

**Giả thuyết:** Quá nhiều file nhỏ trong cache, logs, workspace bind mount hoặc image/storage metadata. `docker system df` báo SIZE bằng bytes, không trực tiếp cho biết inode exhaustion.

**Cách tiếp cận:** Phân loại filesystem/inodes bằng host observability và workload owner. Không chạy prune rộng chỉ vì số bytes reclaimable có vẻ nhỏ. Cần xác định cây file gây inode pressure và chính sách cleanup tương ứng trước khi xóa.

## 13. Bảng chẩn đoán nhanh khi `docker system df` gây hiểu nhầm

| Triệu chứng | Cách diễn giải sai thường gặp | Điều tra đúng |
| --- | --- | --- |
| `docker system df` cho `RECLAIMABLE=8GB` | “Chạy prune sẽ giải phóng chính xác 8GB an toàn” | Kiểm tra objects/refs/shared layers, backup/rollback, host disk và policy |
| Images có `TOTAL` cao | “Mỗi image chiếm một bộ base layers độc lập” | `docker system df -v` shared/unique, tag/image IDs |
| `docker image ls` có nhiều `<none>` | “Tất cả đều là rác được xóa ngay” | Kiểm tra container references, build/rollback artifacts, retention |
| Image `SIZE=1GB` nhưng container `SIZE=10MB` | “Ứng dụng chỉ dùng 10MB disk tổng cộng” | Image layers + writable layer + volumes + logs |
| Container `exited` nhưng Docker vẫn ghi dung lượng | “Docker không giải phóng cache đúng” | Writable layer và metadata của stopped container vẫn có thể tồn tại |
| Local Volume có `LINKS=0` | “Không ai cần dữ liệu” | Volume owner, backup, retention, pending restore/project history |
| Dung lượng volume lớn nhưng `docker container inspect --size` nhỏ | “Sai số liệu container” | Data nằm ở named volume, không phải writable layer |
| Bind upload dir 40GB nhưng `Local Volumes` không tăng | “Docker không ghi được file” | Bind mount nằm trên host filesystem, không nhất thiết trong Local Volumes |
| Build Cache tăng nhanh | “Images mới quá lớn” | `docker builder du`, `docker buildx ls/du`, selected builder/driver |
| `docker system df` Build Cache thấp, CI disk cao | “Không có cache CI” | Cache ở Buildx `docker-container`/remote builder, workspace, logs |
| Docker system SIZE giảm nhưng OS free không tăng | “Lệnh dọn xóa sai” | Shared layers, VM disk allocation, held-open files, host logs, FS metadata |
| Disk full nhưng `Images RECLAIMABLE=0` | “Không thể điều tra tiếp” | Volumes, writable layers, logs, bind mounts, inodes, other host data |
| `docker system df -v` chạy chậm | “Engine đang hỏng” | Nhiều local volumes, driver accounting, disk I/O pressure; giảm tần suất đo |
| `docker system df` khác sau đổi context | “Docker vừa xóa hết dữ liệu” | So daemon identity/context, Docker Desktop vs remote host |
| `df -h` laptop khác số Docker CLI | “Docker báo số sai” | CLI đang tới remote Engine/VM khác filesystem |
| `df -h` còn trống nhưng create file thất bại | “Docker bị lỗi image” | `df -i`, filesystem quota, mount read-only, ownership, disk blocks |
| `docker image rm` một tag không giảm dung lượng | “Layers không thể xóa” | Tags khác, containers, shared layers, build cache references |
| Sau cleanup build thời gian tăng mạnh | “Docker BuildKit bị chậm đột ngột” | Cache bị reclaim, dependency pull/rebuild; kiểm tra policy/GC |
| Sau thay Compose project thấy volume mới lớn dần | “Ứng dụng làm mất volume cũ” | Project prefix, external volumes, mount target và migration history |
| Sau log rotation disk vẫn tăng | “Đổi driver đã không có tác dụng” | Container có được recreate chưa, logs còn ở driver khác, app file logs |
| `docker system df --format ...` lỗi | “Máy không có Docker df” | `docker system df --help`, Engine/CLI version và syntax hỗ trợ |
| Local volume size không hiển thị | “Volume có size bằng 0” | Driver/accounting không hỗ trợ hoặc không thể đo; ghi unknown |
| App rollback thất bại sau image cleanup | “Re-pull tự phục hồi được mọi release” | Registry digest availability, credentials, offline dependencies, policy |
| `docker volume prune` được đề xuất khi thiếu disk | “Unused nghĩa là không có dữ liệu cần giữ” | Chặn quyết định tự động, review data owners và restore capability |

### 13.1. Chẩn đoán theo lớp, không suy từ một chỉ số

Một quy trình ngắn cho production host:

1. **Đúng Engine:** `docker context show`, daemon identity, Root Dir, Engine version.
2. **Đúng filesystem:** OS disk capacity, inode usage và mount chứa Docker data.
3. **Đúng nhóm:** `docker system df` để thấy Images/Containers/Local Volumes/Build Cache.
4. **Đúng object:** `docker system df -v`, image/container/volume inspect và Buildx builder identity.
5. **Đúng chủ sở hữu:** Compose project, labels, CI build pipeline, dữ liệu state và rollback plan.
6. **Đúng hành động:** Chỉ đề xuất reclaim/retention thay đổi dựa trên nguyên nhân được chứng minh.
7. **Đúng bằng chứng sau sửa:** Docker df, OS disk, app health/SLO, backup và rollback.

Nếu thiếu bằng chứng ở bước 4–5, nên ghi **CHƯA XÁC ĐỊNH ĐƯỢC TÀI NGUYÊN AN TOÀN ĐỂ XÓA** thay vì đoán.

### 13.2. Đừng tạo hành động dọn dẹp từ chuỗi text một cách tự động

Đầu ra `docker system df -v` là báo cáo, không phải manifest xóa dữ liệu. Một script đọc dòng có `LINKS=0` rồi gọi `docker volume rm` cho tất cả volumes có thể gây mất dữ liệu nghiêm trọng. Tương tự, một script thấy `RECLAIMABLE > 50%` rồi gọi `system prune --volumes` đã trộn lẫn **capacity observation** với **authorization**.

Nếu tổ chức tự động hóa cleanup, hệ thống phải có danh sách loại tài nguyên **được phép quản lý**, labels/owner, retention cutoff, locks/concurrency, backup validation, audit logs, rate limits và kiểm thử phục hồi. Không lấy một chỉ số Docker làm quyền xóa mặc định.

### 13.3. Điều gì cần escalation thay vì dọn?

- Volume dữ liệu nghiệp vụ tăng bất thường nhưng chưa có owner/backup.
- Filesystem 99% full và Docker daemon bắt đầu lỗi I/O.
- Dung lượng mất sau cleanup không như dự kiến, có nguy cơ filesystem/VM issue.
- Cảnh báo hết inode trên host dùng chung, không biết workload gây tăng.
- Remote builder cache ảnh hưởng CI/CD của nhiều nhóm.
- Logs chưa được archive và đang cần cho incident/security investigation.
- Registry không bảo đảm image digest cũ có thể tải lại cho rollback.

Trong các trường hợp này, ưu tiên xử lý sự cố theo mức nghiêm trọng, phối hợp chủ sở hữu hạ tầng/storage/security/ứng dụng và bảo toàn dữ liệu.

## 14. Bài tập thực hành và câu hỏi tư duy

### 14.1. Bài tập A — Đọc bảng tổng hợp mà không xóa gì

Cho output **giả định**:

```text
TYPE            TOTAL   ACTIVE    SIZE       RECLAIMABLE
Images          40      18        28.0GB     10.0GB (35%)
Containers      55      20        2.5GB      1.1GB (44%)
Local Volumes   62      37        45.0GB     17.0GB (37%)
Build Cache     130     0         15.0GB     13.0GB
```

**Yêu cầu:** Xác định loại nào lớn nhất theo SIZE, loại nào có reclaimable lớn nhất theo số tuyệt đối; phân biệt tại sao **không** được chọn Local Volumes làm mục tiêu xóa đầu tiên chỉ vì 17GB reclaimable. Chọn lệnh read-only để điều tra từng loại.

**Gợi ý:** `Local Volumes` lớn nhất theo SIZE (45GB) và theo RECLAIMABLE absolute (17GB), nhưng có thể chứa dữ liệu cần giữ; việc quyết định dọn phải dựa trên owners/backup. `Build Cache` là hướng điều tra GC, nhưng phải xác định builder/CI jobs.

### 14.2. Bài tập B — Hai image chia sẻ layer

Image A có base shared 200 MiB và unique 40 MiB. Image B cùng base shared 200 MiB và unique 70 MiB.

**Yêu cầu:** Vì sao cộng `A size 240 MiB + B size 270 MiB` sẽ đếm trùng base? Hãy ước lượng logical unique storage cần cho hai images theo mô hình giản lược, rồi giải thích vì sao kết quả thực tế vẫn phải đọc từ Docker Engine thay vì coi đó là physical bytes chính xác.

**Gợi ý:** Theo mô hình không có yếu tố khác, storage layers là khoảng 200 + 40 + 70 = 310 MiB, không phải 510 MiB. Còn thực tế phụ thuộc snapshotter, cache sharing và filesystem accounting.

### 14.3. Bài tập C — Writable layer và volume độc lập

Dùng lab mục 9, ghi lại `docker system df` và `docker system df -v` trước/sau khi tạo container. Xác minh trong container stopped có `/tmp/writable.bin` và volume `df-lab-data` chứa `/data/volume.bin`.

**Yêu cầu:** Giải thích khác biệt giữa file trong writable layer và named volume. Sau khi **xóa chính container lab** mà giữ volume, `RECLAIMABLE`/`ACTIVE`/`LINKS` có thể thay thế nào? Tại sao giữ volume không tự mất 16 MiB dữ liệu?

Không thực hiện bất kỳ bước cleanup nào trên Engine dùng chung hoặc nếu tên lab không đúng/tên trùng tài nguyên khác.

### 14.4. Bài tập D — Disk OS tăng nhưng Docker df ít đổi

Một Linux daemon host có `df -h` báo 94% used, trong khi Docker Images/Containers/Local Volumes/Build Cache tổng báo khá nhỏ và không tăng.

**Yêu cầu:** Liệt kê ít nhất năm nguồn dung lượng có thể nằm ngoài báo cáo hoặc có cách accounting khác: Docker logs, journald, bind mount application data, non-Docker processes, filesystem metadata, open-but-deleted files, khác partition. Đề xuất thứ tự điều tra **trên đúng daemon host**, bao gồm `df -i`.

### 14.5. Bài tập E — CI Buildx cache tăng theo branches

Docker Engine sản xuất image cho nhiều PRs trên một builder tên riêng, thường chạy `linux/amd64` và `linux/arm64`. Build Cache tăng, build duration vẫn thấp.

**Yêu cầu:** Khi nào cần đo `docker builder du`, khi nào cần `docker buildx ls`/`buildx du`? Vì sao không nên chạy `buildx prune` trong lúc build đang diễn ra? Lập tiêu chí retention gồm builder owner, cache age/size, target platforms, build SLA và disk headroom.

### 14.6. Bài tập F — Rollback image và tag mutable

Deploy đang chạy image digest D2. Một image tag `app:stable` từng trỏ D1 nhưng hôm nay đã được push lại trỏ D2. Operator định xóa mọi unused image vì `RECLAIMABLE` cao.

**Yêu cầu:** Vì sao image D1 có thể cần giữ cho rollback dù không còn container chạy? Registry có cam kết giữ D1 theo digest không? Có thể tải lại D1 trong môi trường offline không? Nên lưu bằng chứng release nào?

### 14.7. Bài tập G — Volumes không được mount nhưng có retention

`docker system df -v` liệt kê `migration-backup` có `LINKS=0`, size 12GB. Nhóm dữ liệu xác nhận cần giữ 30 ngày để có thể phục hồi một migration.

**Yêu cầu:** Đánh dấu volume là “được Docker xem là unused” hay “được phép xóa”? Thiết kế label/inventory, retention expiry, restore test và approval để tránh automated cleanup nhầm.

### 14.8. Bài tập H — Không có CPU/disk monitoring từ `docker system df`

Một container có CPU throttling cao nhưng image size nhỏ; một container khác ghi log 500MB/phút. Cả hai được xem trong `docker system df`.

**Yêu cầu:** Chỉ rõ lệnh nào không có khả năng chẩn đoán CPU throttling, và vì sao logs có thể làm disk đầy mà không làm writable layer tăng tương ứng. Nêu thêm `docker stats`/cgroup telemetry, log driver/rotation và application metrics cần bổ sung.

### 14.9. Câu hỏi ôn tập

1. `docker system df` là thao tác đọc hay xóa tài nguyên?
2. Bốn nhóm TYPE thường xuất hiện là gì?
3. `TOTAL` khác `SIZE` ở chỗ nào?
4. `ACTIVE` có đồng nghĩa container đang nhận request không?
5. Vì sao một volume có `LINKS=0` vẫn có thể chứa dữ liệu nghiệp vụ?
6. `RECLAIMABLE` có đồng nghĩa xóa toàn bộ là an toàn không?
7. `RECLAIMABLE (35%)` có phải % disk free của host không?
8. Vì sao `docker image ls` SIZE có thể đếm trùng khi cộng?
9. `SHARED SIZE` và `UNIQUE SIZE` giúp nhận diện điều gì?
10. Tag khác nhau có thể trỏ tới cùng image ID không?
11. Container stopped có thể tiếp tục tham chiếu image và volume không?
12. Writable layer chứa gì, khác với image layers như thế nào?
13. Vì sao `SizeRw` nhỏ chưa chứng minh app không tốn disk?
14. `docker container inspect --size` dùng để đo những thông tin nào?
15. Local volume và bind mount khác nhau ở cơ chế quản lý/khả năng được Docker df báo cáo?
16. `docker system df -v` cung cấp thêm gì so với bảng tổng hợp?
17. Khi dùng Buildx `docker-container` hoặc remote builder, cache có thể được lưu ở đâu?
18. `docker builder du` và `docker buildx du` hữu ích khi nào?
19. Vì sao không nên xem Build Cache là dữ liệu vô ích mặc định?
20. Docker Root Dir nằm ở máy chạy CLI hay daemon?
21. Docker Desktop VM disk image có thể thay đổi chậm hơn logical reclaim như thế nào?
22. Vì sao `df -h` và `docker system df` không nhất thiết có tổng bằng nhau?
23. Hết inode có thể báo “No space left on device” khi còn free bytes không?
24. Lệnh nào cần kiểm tra trước khi so hai snapshots để chắc cùng daemon?
25. Vì sao log driver/rotation ảnh hưởng dự báo disk capacity?
26. Sau khi xóa container nhưng giữ named volume, điều gì xảy ra với data?
27. Vì sao không được chạy `docker volume prune` chỉ vì LINKS=0?
28. Dữ liệu nào cần lưu để đánh giá trend và thời gian còn trống?
29. Điều kiện nào khiến image cleanup không giải phóng như mong đợi?
30. Bằng chứng nào chứng minh cleanup vừa hiệu quả vừa không làm mất khả năng phục hồi?

## 15. Checklist vận hành: theo dõi và xử lý dung lượng đúng phạm vi

### 15.1. Trước khi đọc số liệu

- [ ] Xác nhận Docker context, daemon name/identity và Engine version.
- [ ] Biết Docker Root Dir, filesystem chứa dữ liệu Engine và biến thể host/rootless/Desktop/remote.
- [ ] Ghi UTC timestamp và môi trường đang đo (dev/staging/prod).
- [ ] Xác nhận không so số liệu hai daemons khác nhau.
- [ ] Hiểu `docker system df` chỉ là **ảnh chụp hiện tại**, không phải monitoring time series.
- [ ] Có baseline/trend và free space/inode usage từ host monitoring đúng máy.

### 15.2. Khi phân tích `docker system df`

- [ ] Đọc đủ Images, Containers, Local Volumes, Build Cache.
- [ ] Không nhầm `TOTAL` object count với dung lượng.
- [ ] Phân biệt `ACTIVE` theo quan hệ tham chiếu và application activity.
- [ ] Đọc `SIZE` và `RECLAIMABLE` theo từng TYPE; không coi reclaimable là phép xóa được phê duyệt.
- [ ] Dùng `docker system df -v` khi cần xem object-level detail.
- [ ] Phân biệt image shared/unique layers, multiple tags và dangling refs.
- [ ] Kiểm tra stopped containers, writable layer và logs/evidence chưa lưu.
- [ ] Xác minh volume name/links/owner/backup/retention; đặc biệt volume có LINKS=0.
- [ ] Kiểm tra BuildKit/Buildx builder identity, cache driver và GC policy.
- [ ] Xem logging driver/rotation và bind mount/external storage khi OS disk khác Docker df.

### 15.3. Trước khi reclaim bất kỳ tài nguyên nào

- [ ] Có xác nhận đúng Docker daemon/project/object IDs.
- [ ] Đã điều tra vì sao dung lượng tăng, không chỉ nhìn một con số phần trăm.
- [ ] Có owner, mục đích và giá trị nghiệp vụ của image/container/volume/cache.
- [ ] Không còn running/stopped dependencies quan trọng hoặc chưa kiểm kê.
- [ ] Image rollback có registry digest và khả năng re-pull đã kiểm chứng.
- [ ] Volume data đã được owner duyệt, backup và restore/retention đã được xác thực.
- [ ] Build cache cleanup không ảnh hưởng CI jobs đang chạy hoặc builder chung ngoài quyền quản trị.
- [ ] Đã lưu logs và metadata cần cho incident investigation.
- [ ] Có phạm vi xóa tối thiểu, không chọn lệnh prune rộng theo phản xạ.
- [ ] Không dùng `--force` để bỏ qua approval khi chưa review.
- [ ] Có maintenance/rollback plan và nơi ghi audit thay đổi.

### 15.4. Sau một thay đổi hoặc cleanup

- [ ] Đo lại `docker system df`/`-v` trên cùng daemon.
- [ ] Đo filesystem available/inodes và tốc độ tăng trên đúng host/VM.
- [ ] Không cộng trùng image/shared layers hoặc so logical size với physical bytes theo đẳng thức.
- [ ] Đối chiếu containers/images/volumes/builders còn lại với inventory.
- [ ] Ứng dụng vẫn healthy, smoke tests và SLO/error rate đạt yêu cầu.
- [ ] Database/user data và rollback artifacts còn theo chính sách.
- [ ] Build pipeline cache hit/build time không suy giảm ngoài dự kiến.
- [ ] Log pipeline/retention và security evidence không bị phá.
- [ ] Cập nhật dashboard, threshold/GC policy và nguyên nhân gốc.
- [ ] Lưu lại change record cùng timestamps, object IDs, số liệu trước/sau và người phê duyệt.

### 15.5. Bảng quyết định chọn hướng điều tra

| Tín hiệu đầu tiên | Bước kế tiếp | Không nên làm ngay |
| --- | --- | --- |
| Images SIZE tăng | `docker system df -v`, image/container refs, rollback inventory | Xóa tất cả `<none>`/unused images |
| Containers SIZE tăng | `docker container inspect --size`, app writes/logs | Xóa container đang có evidence |
| Local Volumes SIZE tăng | `docker volume inspect`, owner/data retention | `docker volume prune` |
| Build Cache SIZE tăng | `docker buildx ls`/`du`, GC config, CI cadence | Prune builder chung khi build đang chạy |
| Disk free giảm nhưng Docker df thấp | Host filesystem/logs/bind/inodes/VM metrics | Xóa images/volumes theo phỏng đoán |
| Docker Desktop file VM không thu nhỏ | Desktop VM disk accounting & supported management | Xóa thủ công disk image VM |
| Sau cleanup bytes giảm ít | Shared layers, open files, FS metadata và re-growth | Tự động lặp prune rộng hơn |
| Alert phục hồi sau cleanup | App smoke test + data/rollback verification | Tuyên bố hoàn tất chỉ từ một bảng SIZE |

**Ghi nhớ:** `docker system df` giúp bạn **nhìn dung lượng theo nhóm tài nguyên Docker Engine**, còn `docker system df -v` giúp truy đến đối tượng cụ thể. Nhưng `SIZE` và `RECLAIMABLE` không nói thay quyền sở hữu dữ liệu, backup policy hay khả năng rollback. Hãy xác nhận **đúng Docker daemon**, phân biệt **image layers – writable container layer – local volumes – BuildKit cache – logs/bind mounts**, đối chiếu với **filesystem và inodes của host**, rồi chỉ reclaim những tài nguyên đã được duyệt. **Đo đúng và giữ dữ liệu an toàn quan trọng hơn một lệnh dọn đĩa nhanh.**
