# `VOLUME` và hệ quả khi image khai báo điểm lưu dữ liệu

## Mục tiêu và bối cảnh

Trong chương **Dockerfile** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, chúng ta đã biết image là artifact dùng để tạo container. Một ứng dụng thực tế không chỉ có mã và thư viện: nó còn có database, upload, cache, log và các thư mục cần ghi lúc chạy. Chỉ thị `VOLUME` trong Dockerfile cho phép tác giả image **đánh dấu một hoặc nhiều đường dẫn bên trong container là điểm gắn volume**. Quyết định này tác động trực tiếp đến cách Docker tạo container, khởi tạo dữ liệu và dọn tài nguyên.

Kiến thức này liên hệ với kiến trúc Docker Engine, image layers, copy-on-write, Dockerfile/BuildKit, Compose, kiểm soát tài nguyên và bảo mật chuỗi cung ứng. Quan trọng hơn, nó giúp tránh suy luận sai rằng có `VOLUME` thì dữ liệu đã được sao lưu, có tên cố định hoặc tự động xuất hiện lại sau mọi lần triển khai.

Sau bài này, người học có thể:

1. Viết đúng cú pháp `VOLUME`, đọc metadata `.Config.Volumes` và phân biệt **khai báo mount point ở image** với **chọn nguồn mount ở runtime**.
2. Giải thích vì sao Docker tạo **anonymous volume** nếu image khai báo `VOLUME` mà container không được gắn nguồn dữ liệu cụ thể.
3. Phân biệt writable layer, anonymous volume, named volume, bind mount và `tmpfs` về khởi tạo, chia sẻ, recreate và xóa.
4. Giải thích cơ chế **copy dữ liệu khởi tạo** từ đường dẫn trong image sang một volume rỗng, hiện tượng mount che dữ liệu và tùy chọn `volume-nocopy`.
5. Chọn cách quản lý storage bền vững bằng Docker CLI hoặc Compose, có kế hoạch quyền truy cập, sao lưu, khôi phục và dọn rác.
6. Nhận diện rủi ro do `VOLUME` được kế thừa từ base image, và giới hạn khác nhau giữa BuildKit và builder cũ khi thay file sau chỉ thị này.

> **Thông điệp chính:** `VOLUME ["/data"]` chỉ đánh dấu **đường dẫn đích trong container**. Nó **không** đặt tên volume, không khai báo `/data` nằm trên host ở đâu, không cấu hình backup, cũng không cam kết dữ liệu sẽ tự tìm lại đúng volume sau khi container bị xóa và tạo mới.

## 1. Vì sao cần tách dữ liệu khỏi lớp ghi của container?

Mỗi container thường có một **writable layer** nằm trên các image layers chỉ đọc. Khi tiến trình sửa file ở đường dẫn không được mount, thay đổi được lưu theo vòng đời của container. `docker restart` thường giữ writable layer; xóa container bằng `docker rm` sẽ loại bỏ nó.

Docker volume là một loại storage có vòng đời độc lập với writable layer. Khi được mount ở `/data`, thao tác đọc/ghi tại `/data` đi tới **volume** thay vì upper layer của filesystem hợp nhất. Dữ liệu volume có thể còn sau khi xóa container, nhưng còn hay không phụ thuộc loại volume và **lệnh dọn dẹp**.

```mermaid
flowchart TB
    SRC["Dockerfile và mã nguồn"] --> IMAGE["Image: layers chỉ đọc<br/>+ metadata VOLUME /data"]
    IMAGE --> CA["Container A"]
    IMAGE --> CB["Container B"]
    CA --> WA["Writable layer A"]
    CB --> WB["Writable layer B"]
    CA --> MA["Mount tại /data"]
    CB --> MB["Mount tại /data"]
    MA --> VA["Volume có tên / anonymous<br/>hoặc bind mount"]
    MB --> VB["Volume được cấu hình riêng<br/>hoặc cùng một volume khi chỉ định"]
```

Với `VOLUME`, điểm khác biệt là **image đã công bố đường dẫn dự kiến có storage ngoài writable layer**. Người tạo container vẫn phải quyết định volume nào, có dùng chung hay không và ai quản trị vòng đời dữ liệu.

| Nơi ghi dữ liệu | Nguồn đến từ đâu? | Hành vi khi xóa container |
| --- | --- | --- |
| Writable layer | Docker tạo riêng cho container | Bị xóa theo container |
| Anonymous volume | Docker tạo volume với tên ngẫu nhiên | Thường còn nếu xóa container bình thường; có thể bị xóa bằng `--rm`, `rm -v` hoặc lệnh dọn volume |
| Named volume | Docker volume có tên được chỉ định | Thường còn đến khi xóa volume rõ ràng |
| Bind mount | Đường dẫn trên host được chỉ định khi chạy | File host không bị xóa chỉ vì container bị xóa |
| `tmpfs` | Filesystem tạm do kernel cung cấp | Không giữ dữ liệu sau khi mount/container kết thúc |

`VOLUME` **không đồng nghĩa** root filesystem đã thành read-only. Phần còn lại của filesystem container vẫn có thể ghi được nếu quyền runtime cho phép; `read_only: true` hoặc `docker run --read-only` là một cơ chế khác.

## 2. Cú pháp và ý nghĩa thật sự của `VOLUME`

Dockerfile hỗ trợ dạng JSON array và dạng chuỗi:

```dockerfile
# Nên dùng JSON array rõ ràng.
VOLUME ["/data"]

# Hoặc nhiều đường dẫn:
VOLUME ["/data", "/var/log/myapp"]

# Dạng chuỗi cũng hợp lệ:
VOLUME /data
```

Chỉ đưa **một** dạng vào Dockerfile thật nếu không có chủ đích khai báo thêm mount point. Dạng JSON array dùng dấu nháy **kép** đúng cú pháp JSON: `VOLUME ['/data']` không hợp lệ theo dạng JSON.

Ví dụ image có dữ liệu khởi tạo:

```dockerfile
FROM alpine:3.22

RUN mkdir -p /opt/app /var/lib/demo-data \
    && printf 'schema=1\n' > /var/lib/demo-data/seed.txt \
    && printf 'application-binary-placeholder\n' > /opt/app/README.txt

VOLUME ["/var/lib/demo-data"]
CMD ["sleep", "600"]
```

Giả sử image này được build thành `local/volume10:1.0`. Có thể kiểm tra metadata của image:

```bash
docker image inspect local/volume10:1.0 \
  --format '{{json .Config.Volumes}}'
```

Kết quả thường có dạng:

```json
{"/var/lib/demo-data":{}}
```

Đây là một **map các đường dẫn mount point**; không có trường nào trong đó nói rằng dữ liệu được lưu vào volume `mydata`, ổ `/dev/sdb` hay thư mục `/srv/data` trên host.

### 2.1. Phân biệt `VOLUME`, `RUN mkdir`, `COPY` và `--mount`

| Cú pháp | Giai đoạn | Tác dụng |
| --- | --- | --- |
| `RUN mkdir -p /data` | Build image | Tạo thư mục trong filesystem của image; **không** khai báo volume |
| `COPY seed.txt /data/` | Build image | Đưa file vào image layer, có thể làm dữ liệu khởi tạo cho volume mới |
| `VOLUME ["/data"]` | Build image | Ghi metadata yêu cầu một điểm mount khi tạo container |
| `docker run -v appdata:/data IMAGE` | Tạo container | Chọn **named volume** `appdata` làm nguồn |
| `docker run --mount type=volume,target=/data IMAGE` | Tạo container | Yêu cầu anonymous volume ở `/data` |
| `docker run --mount type=bind,source=/srv/data,target=/data IMAGE` | Tạo container | Chọn đường dẫn host `/srv/data` |
| `docker run --tmpfs /data IMAGE` | Tạo container | Cấp vùng ghi tạm tại `/data`, không phải Docker volume bền vững |

Không thể ghi `VOLUME /host/path:/container/path` theo ý nghĩa “map thư mục host như `-v`” trong Dockerfile. Điều đó đánh tráo hai giai đoạn: image phải dùng được trên nhiều host, trong khi đường dẫn host chỉ được quyết định **khi tạo container**.

### 2.2. `VOLUME` là metadata image, không phải lệnh sao lưu

Dockerfile chỉ quy định **đích mount**. Nó không thực hiện các chức năng sau:

- Không tự tạo backup, snapshot, replication hoặc mã hóa.
- Không xác định storage class, ổ đĩa, dung lượng, quota hay độ bền.
- Không khai báo quyền người dùng tự động chính xác cho mọi storage backend.
- Không tạo named volume có tên cố định cho tất cả lần `docker run`.
- Không làm dữ liệu từ volume tự đóng gói vào image hoặc registry.
- Không bảo đảm container chạy trên node khác thấy cùng dữ liệu.

Để đảm bảo tính sẵn sàng, dữ liệu cần được thiết kế riêng với named volume, bind mount hoặc dịch vụ lưu trữ phù hợp; đo RPO/RTO và kiểm tra khôi phục thật.

## 3. Khi không chỉ định nguồn mount: anonymous volume xuất hiện

Giả sử image có `VOLUME ["/var/lib/demo-data"]`, còn lệnh chạy chỉ là:

```bash
docker run -d --name volume10-anon local/volume10:1.0
```

Docker Engine sẽ tạo một **anonymous volume** cho đường dẫn khai báo, trừ khi có mount khác được cấp tại cùng đích. Anonymous volume vẫn có thuộc tính `Name`, nhưng **tên do Docker tự sinh**, thường là chuỗi khó nhận biết; nó không phải tên ổn định được người vận hành thiết kế.

```bash
docker inspect --format '{{json .Mounts}}' volume10-anon
docker volume ls
```

Đầu ra `.Mounts` có thể chứa một object tương tự:

```json
[
  {
    "Type": "volume",
    "Name": "a1b2c3...random...",
    "Source": "/var/lib/docker/volumes/a1b2c3.../_data",
    "Destination": "/var/lib/demo-data",
    "Driver": "local",
    "Mode": "",
    "RW": true,
    "Propagation": ""
  }
]
```

Đây chỉ là **mô tả rút gọn**. Đường dẫn `Source` thay đổi theo Engine, Docker Desktop, rootless mode và volume driver; đừng suy đoán tên/path và đừng chỉnh trực tiếp thư mục nội bộ của Docker.

### 3.1. Vì sao anonymous volume dễ gây bất ngờ?

Nếu tạo hai container độc lập:

```bash
docker run -d --name volume10-a local/volume10:1.0
docker run -d --name volume10-b local/volume10:1.0
```

Docker thường tạo **hai anonymous volumes khác nhau** cho `/var/lib/demo-data`, không tự chia sẻ một volume chung chỉ vì hai container có cùng image. Ứng dụng ghi dữ liệu ở A không làm B tự thấy dữ liệu đó.

Một container mới được tạo lại sau khi xóa A cũng không tự biết tên volume ngẫu nhiên mà A từng gắn. Nếu không chủ động tái sử dụng theo tên thực hoặc cấu hình volume có tên, container mới có thể nhận một anonymous volume trống khác.

### 3.2. Xóa container không nhất thiết xóa anonymous volume

`docker stop` và `docker start` thường giữ mount của container hiện có. Khi `docker rm` xóa một container đã dừng, **anonymous volume thường được giữ lại** nếu không chỉ định xóa volume. Đây là lý do hệ thống có thể tích lũy nhiều volume ngẫu nhiên sau các đợt triển khai.

Ngược lại:

```bash
# Cờ -v trong docker rm dọn anonymous volumes gắn với container.
docker rm -v <stopped-container-id>
```

Chỉ dùng sau khi đã kiểm tra dữ liệu của đúng container; `-v` không có nghĩa là xóa mọi named volume. Khi dùng `docker run --rm`, Docker tự xóa container **và anonymous volumes liên quan** sau khi tiến trình kết thúc. Vì vậy không nên chạy workload có dữ liệu cần giữ chỉ bằng image khai báo `VOLUME` và `docker run --rm` mà không cấp named volume/bind mount cụ thể.

> **Bẫy phổ biến:** Có `VOLUME` có thể khiến dữ liệu **còn trên host sau `docker rm`**, nhưng container mới **không tự nối lại đúng dữ liệu đó**. “Dữ liệu chưa bị xóa” khác với “ứng dụng đã được cấu hình để tìm lại dữ liệu”.

## 4. Điều gì xảy ra với file đã có sẵn ở mount point?

Một cơ chế quan trọng của Docker volumes là **khởi tạo từ dữ liệu trong image**:

1. Tác giả image tạo file `/var/lib/demo-data/seed.txt` **trước** khi khai báo `VOLUME`.
2. Người dùng tạo container và gắn một **volume rỗng** vào đường dẫn đó.
3. Theo hành vi Docker volume mặc định, các file đang có trong filesystem tại đường dẫn đích được sao chép sang volume rỗng.
4. Container đọc dữ liệu từ volume đã mount, không phải sửa trực tiếp file ở lower image layer.

```mermaid
flowchart LR
    IMG["Image /data<br/>seed.txt: schema=1"] --> CHECK{"Mount vào /data"}
    CHECK -->|"Volume rỗng, copy mặc định"| V1["Volume nhận seed.txt"]
    CHECK -->|"Volume đã có dữ liệu"| V2["Dữ liệu có sẵn trong volume<br/>che dữ liệu image"]
    CHECK -->|"Volume rỗng, volume-nocopy"| V3["Volume vẫn rỗng<br/>seed.txt không được copy"]
    CHECK -->|"Bind mount từ host"| V4["Nội dung đường dẫn host<br/>che dữ liệu image"]
```

### 4.1. Volume rỗng được copy dữ liệu, không phải liên kết “đồng bộ”

Quy trình copy dữ liệu khởi tạo là **một lần theo trạng thái volume rỗng**, không phải kênh đồng bộ hai chiều giữa image và volume. Sau này image cập nhật `seed.txt`, một named volume đã có nội dung sẽ **không tự bị ghi đè** bằng bản trong image mới.

Điều này rất quan trọng với image có database hoặc dữ liệu cấu hình mặc định: **thay image không phải lệnh migration database**. Ứng dụng phải có migration/versioning dữ liệu thích hợp và kế hoạch backup trước khi thay đổi schema.

### 4.2. Mount che file đã nằm trong image

Nếu volume đã có dữ liệu được mount lên `/var/lib/demo-data`, nó che nội dung image ở đường dẫn đó trong góc nhìn container. Điều tương tự xảy ra với bind mount. File ở image không tự bị xóa vật lý, nhưng tiến trình không nhìn thấy nó ở mount point nữa.

Đây là nguyên nhân phổ biến của lỗi “image có file config, nhưng vào container không thấy”: kiểm tra `.Mounts` trước khi sửa image hoặc cài lại package.

### 4.3. Tùy chọn `volume-nocopy`

Để ngăn Docker sao chép nội dung từ image vào volume rỗng:

```bash
docker run --rm \
  --mount type=volume,source=volume10-empty,target=/var/lib/demo-data,volume-nocopy \
  local/volume10:1.0 \
  sh -c 'ls -la /var/lib/demo-data'
```

`volume10-empty` phải là volume mới hoặc được bảo đảm rỗng khi chạy thí nghiệm. Tùy chọn `volume-nocopy` chỉ áp dụng cho **volume mount**, không phải yêu cầu Docker “xóa mọi dữ liệu có sẵn”. Nó không làm thay đổi file trong image và cũng không xóa file đang có trong volume không rỗng.

Nếu không thật sự muốn bỏ dữ liệu seed, đừng bật `volume-nocopy` máy móc; nên lựa chọn dựa trên chức năng khởi tạo của image.

## 5. Bài thực hành A: image khai báo `VOLUME` và tạo anonymous volume

**Điều kiện:** Docker Engine trên Linux, có quyền sử dụng Docker CLI, BuildKit thông thường và kết nối để tải `alpine:3.22` nếu image chưa có. Thực hành trong môi trường riêng; không chạy các lệnh xóa volume trên host production. Dùng prefix `volume10-` để dễ kiểm kê.

### Bước 1 — Tạo image thử nghiệm

Tạo thư mục `volume10-lab/`, bên trong có file `Dockerfile` với **đúng nội dung** sau:

```dockerfile
FROM alpine:3.22
RUN mkdir -p /var/lib/demo-data /opt/app \
    && printf 'schema=1\n' > /var/lib/demo-data/seed.txt \
    && printf 'image-content\n' > /opt/app/build.txt
VOLUME ["/var/lib/demo-data"]
CMD ["sleep", "600"]
```

Ở thư mục **cha của** `volume10-lab/`, chạy:

```bash
docker build -t local/volume10:1.0 ./volume10-lab
docker image inspect local/volume10:1.0 \
  --format '{{json .Config.Volumes}}'
docker image history local/volume10:1.0
```

Kỳ vọng metadata gồm đường dẫn `/var/lib/demo-data`. File `/opt/app/build.txt` vẫn là nội dung image thông thường, không có `VOLUME` ở `/opt/app`.

### Bước 2 — Chạy container không truyền `-v` hoặc `--mount`

```bash
docker run -d --name volume10-anon local/volume10:1.0
docker inspect --format '{{json .Mounts}}' volume10-anon
docker exec volume10-anon cat /var/lib/demo-data/seed.txt
```

Kỳ vọng `.Mounts` có một entry `Type=volume`, `Destination=/var/lib/demo-data`, tên tự sinh; `cat` in `schema=1` do copy nội dung khởi tạo sang volume rỗng.

Để lưu lại tên volume trước khi xóa container, trên Bash:

```bash
anon_name="$(docker inspect \
  --format '{{range .Mounts}}{{.Name}}{{end}}' volume10-anon)"
printf 'Anonymous volume name: %s\n' "$anon_name"
docker volume inspect "$anon_name"
```

Trong bài lab này chỉ có **một mount** nên kết quả `range` là tên volume cần quan sát. Với container thật có nhiều mount, phải lọc theo `.Destination` thay vì ghép tất cả `.Name`.

### Bước 3 — Ghi dữ liệu rồi dừng và xóa container

```bash
docker exec volume10-anon sh -c \
  'printf "saved-by-container\n" > /var/lib/demo-data/state.txt'

docker restart volume10-anon
docker exec volume10-anon cat /var/lib/demo-data/state.txt

docker stop volume10-anon
docker rm volume10-anon

# Sau docker rm thông thường, volume vẫn có thể còn:
docker volume inspect "$anon_name"
```

Nếu `docker volume inspect "$anon_name"` vẫn thành công, hãy dùng container thứ hai **gắn rõ volume theo tên đã ghi nhận**:

```bash
docker run --rm \
  --mount "type=volume,source=$anon_name,target=/data,readonly" \
  alpine:3.22 cat /data/state.txt
```

Kỳ vọng `saved-by-container`: dữ liệu không nằm trong writable layer cũ, nhưng container mới **chỉ tìm thấy nó khi chỉ định đúng volume**. Dù volume ban đầu là anonymous, trong lệnh cuối nó được tham chiếu tường minh bằng `source=<tên thực>`, nên Docker không coi mount này là một anonymous volume mới cần xóa cùng container chạy `--rm`.

Chỉ sau khi xác định chắc chắn đây là volume của bài tập và không còn container dùng nó:

```bash
docker volume rm "$anon_name"
```

**Cảnh báo:** `docker volume rm` xóa dữ liệu trong volume; không thực hiện nếu biến `anon_name` rỗng, chứa nhiều tên hoặc trỏ tới volume không phải của lab. Không cần thao tác này để hiểu hành vi của Docker; có thể ghi tên vào báo cáo lab và dọn theo quy trình riêng.

### Bước 4 — Phân biệt `docker run --rm` với `docker rm`

```bash
docker run -d --rm --name volume10-autorun local/volume10:1.0
auto_name="$(docker inspect \
  --format '{{range .Mounts}}{{.Name}}{{end}}' volume10-autorun)"
printf 'Auto-remove volume: %s\n' "$auto_name"
docker volume inspect "$auto_name"

# Dừng container; --rm yêu cầu Docker tự xóa cả anonymous volume.
docker stop volume10-autorun

# Lệnh tiếp theo dự kiến báo không thấy volume nữa.
docker volume inspect "$auto_name"
```

Trái với `docker rm` thông thường, `docker run --rm` yêu cầu tự dọn **container và anonymous volumes gắn với nó** khi container kết thúc. Named volume được chỉ định bằng tên không bị xóa bởi chính cờ này. Đây là lý do `--rm` phù hợp job thử nghiệm ngắn, nhưng nguy hiểm nếu image đang ghi dữ liệu duy nhất vào anonymous volume.

## 6. Bài thực hành B: dùng named volume để tạo lại container có kiểm soát

Named volume có tên ổn định trong phạm vi Docker daemon đang sử dụng. Nó không đồng nghĩa volume có mặt trên tất cả host: nếu chuyển máy hoặc chạy nhiều node, cần chuẩn bị migration/restore hoặc storage driver phù hợp.

```bash
# Kiểm tra không có volume cùng tên trước khi học.
docker volume ls --filter name=volume10-persistent

# Tạo volume dùng riêng cho lab.
docker volume create volume10-persistent

# Image vẫn khai báo VOLUME tại /var/lib/demo-data,
# nhưng source đã được chỉ định tường minh.
docker run --rm \
  --mount type=volume,source=volume10-persistent,target=/var/lib/demo-data \
  local/volume10:1.0 \
  sh -c 'cat /var/lib/demo-data/seed.txt; echo hello > /var/lib/demo-data/user.txt'

# Dữ liệu do container thứ nhất ghi được đọc bởi container thứ hai.
docker run --rm \
  --mount type=volume,source=volume10-persistent,target=/var/lib/demo-data,readonly \
  local/volume10:1.0 cat /var/lib/demo-data/user.txt
```

Kết quả dự kiến: dòng `schema=1` được in lần đầu do volume trống nhận dữ liệu seed; container sau in `hello` vì đã được gắn **cùng named volume**. Không xảy ra việc tự tìm ra volume dựa trên tên image: chính `source=volume10-persistent` tạo sự liên kết ổn định.

### 6.1. Thử xem seed có tự cập nhật từ image không

Giả sử một image mới thay nội dung `/var/lib/demo-data/seed.txt` thành `schema=2`. Khi tiếp tục gắn `volume10-persistent` đã có dữ liệu, nội dung tại đường dẫn mount đến từ volume, không tự bị thay bằng seed mới của image. Không dựa vào `VOLUME` để cập nhật schema database hoặc thay file config đã được quản lý trong volume.

Để kiểm tra đặc điểm che dữ liệu ngay với image hiện tại:

```bash
docker run --rm \
  --mount type=volume,source=volume10-persistent,target=/var/lib/demo-data \
  local/volume10:1.0 \
  sh -c 'echo changed-by-volume > /var/lib/demo-data/seed.txt'

docker run --rm \
  --mount type=volume,source=volume10-persistent,target=/var/lib/demo-data,readonly \
  local/volume10:1.0 cat /var/lib/demo-data/seed.txt
```

Kỳ vọng dòng `changed-by-volume`. File gốc `schema=1` trong image chưa bị sửa; volume đã che file của image tại đích mount.

### 6.2. Kiểm chứng `volume-nocopy` với volume mới

```bash
docker volume create volume10-nocopy

docker run --rm \
  --mount type=volume,source=volume10-nocopy,target=/var/lib/demo-data,volume-nocopy \
  local/volume10:1.0 \
  sh -c 'if [ -e /var/lib/demo-data/seed.txt ]; then echo has-seed; else echo no-seed; fi'
```

Kỳ vọng `no-seed`. Chỉ riêng `volume-nocopy` đã thay đổi cách khởi tạo; nó không thay đổi metadata `VOLUME` của image. Nếu volume đã có dữ liệu, `volume-nocopy` không xóa dữ liệu cũ.

Khi lab hoàn thành và chắc chắn hai volume này không được dịch vụ khác dùng:

```bash
docker volume rm volume10-nocopy
docker volume rm volume10-persistent
```

Lệnh trên là thao tác xóa dữ liệu demo **có chủ đích**, không nên chạy nếu chưa đánh giá tên volume chính xác hoặc cần giữ kết quả.

## 7. Bài thực hành C: thay source bằng bind mount

Image khai báo `VOLUME` không bắt buộc người dùng phải dùng Docker-managed volume tại điểm đó. Người vận hành có thể chọn bind mount đường dẫn host:

```bash
mkdir -p ./volume10-host

docker run --rm \
  --mount "type=bind,source=$(pwd)/volume10-host,target=/var/lib/demo-data" \
  local/volume10:1.0 \
  sh -c 'if [ -e /var/lib/demo-data/seed.txt ]; then echo seed-visible; else echo seed-hidden; fi; echo host-value > /var/lib/demo-data/result.txt'

cat ./volume10-host/result.txt
```

Ví dụ dùng shell Bash trên host Linux, từ thư mục được phép tạo file, và yêu cầu `./volume10-host` không có dữ liệu quan trọng. Vì bind mount trỏ tới thư mục host đang rỗng, seed từ image bị **che khuất**; không có cơ chế tự sao chép seed tương tự một Docker volume mới. File `result.txt` còn trên host sau khi container `--rm` bị xóa.

Cẩn trọng khi dùng bind mount:

- Mount sai đường dẫn có thể khiến ứng dụng không tìm thấy dữ liệu trong image.
- Ghi trong container có thể thay đổi hoặc xóa **file thật của host**.
- Quyền UID/GID, SELinux/AppArmor và user namespaces có thể ảnh hưởng khả năng truy cập.
- Host khác không nhất thiết có cùng đường dẫn/thư mục dữ liệu.
- Với `--mount type=bind`, nguồn host thường phải tồn tại; dạng `-v` có thể tự tạo đường dẫn thiếu, khiến lỗi đánh máy khó nhận ra hơn.

Bind mount không tự tốt hơn named volume; lựa chọn phụ thuộc yêu cầu quản lý dữ liệu, portability, quyền và khả năng sao lưu. Đối với config chỉ cần đọc, hãy dùng mount read-only nếu ứng dụng hỗ trợ.

## 8. Cách đọc chính xác mounts và metadata

Hai nguồn cần xem là **image metadata** và **container mounts đang sử dụng**:

```bash
# Tác giả image khai báo những điểm VOLUME nào?
docker image inspect local/volume10:1.0 \
  --format '{{json .Config.Volumes}}'

# Container thực tế đang mount những gì?
docker inspect --format '{{json .Mounts}}' <container-id>

# Có những volume nào trên daemon?
docker volume ls

# Truy vết nguồn, driver và cấu hình của một volume cụ thể.
docker volume inspect <volume-name>
```

Đừng chỉ nhìn đường dẫn `/var/lib/demo-data` trong image rồi suy ra file đang nằm trên host tại `/var/lib/demo-data`. Phải nhìn `.Mounts[].Source` và `.Mounts[].Destination` của **container cụ thể** để biết dữ liệu thực sự nằm ở đâu. `.Mounts` có thể chứa thêm các mount không liên quan tới `VOLUME`, do Docker CLI/Compose hoặc hệ thống triển khai khai báo khi chạy.

### 8.1. Cách diễn giải một entry mount

| Trường | Câu hỏi giải đáp |
| --- | --- |
| `Type` | Đây là `volume`, `bind` hay `tmpfs`? |
| `Name` | Nếu là Docker volume, tên ổn định do user đặt hay tên tự sinh? |
| `Source` | Đường dẫn host/storage source mà Docker đang quản lý? |
| `Destination` | Ứng dụng trong container nhìn dữ liệu ở đường dẫn nào? |
| `RW` | Mount có cho phép ghi hay không? |
| `Driver` | Volume dùng driver nào, nếu là volume? |

Các trường này giúp xác minh hiện trạng, nhưng không chứng minh dữ liệu đã được backup, đồng bộ giữa host hoặc có khả năng khôi phục giao dịch.

### 8.2. Khác nhau giữa copy-up và copy dữ liệu khởi tạo volume

Đây là hai cơ chế **rất khác nhau**:

| Cơ chế | Xảy ra khi nào? | Đích ghi | Hệ quả |
| --- | --- | --- | --- |
| **OverlayFS copy-up** | Tiến trình sửa file vốn ở image lower layer và đường dẫn không mount riêng | Writable layer của container | Bản sửa thường mất khi xóa container |
| **Volume population** | Gắn volume rỗng lên đường dẫn trong image có sẵn nội dung, trừ khi dùng `volume-nocopy` | Docker volume được mount | Nội dung ở volume có vòng đời riêng, không tự đồng bộ tiếp từ image |

Nếu đường dẫn `/data` đã được volume mount, thao tác ghi `/data/file` không phải lúc nào cũng đi qua copy-up của image; ứng dụng đang viết lên volume được gắn. Nhầm hai cơ chế dẫn tới đánh giá sai dung lượng, hành vi recreate và nơi cần backup.

## 9. Khi dùng Docker Compose: khai báo volume tường minh

Compose tạo và quản lý các service containers theo project. Dù image có `VOLUME`, ứng dụng lâu dài nên khai báo **nguồn dữ liệu rõ ràng** trong `compose.yaml` để đội vận hành biết volume nào cần backup và được gắn lại khi recreate.

### 9.1. Một mẫu Compose có named volume

Ví dụ đặt `compose.yaml` trong dự án có image `local/volume10:1.0` đã build:

```yaml
services:
  storage-demo:
    image: local/volume10:1.0
    command: ["sleep", "600"]
    volumes:
      - demo_data:/var/lib/demo-data
    restart: unless-stopped

volumes:
  demo_data: {}
```

Kiểm tra cấu hình và chạy:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose ps -q storage-demo
docker volume ls
```

Compose thường đặt **tên volume thực tế** theo dạng `<project>_demo_data`, trừ khi cấu hình rõ `name:` hoặc `external:`. Điều này có nghĩa đổi **tên project** có thể khiến Compose chọn volume khác, ngay cả khi các service có cùng tên và image không đổi.

Ghi thử dữ liệu vào container đang chạy:

```bash
docker compose exec storage-demo sh -c \
  'echo compose-state > /var/lib/demo-data/compose.txt'
docker compose exec storage-demo cat /var/lib/demo-data/compose.txt
```

Sau đó thử recreate:

```bash
docker compose up -d --force-recreate
docker compose exec storage-demo cat /var/lib/demo-data/compose.txt
```

Do service đã gắn named volume rõ ràng, dữ liệu dự kiến vẫn là `compose-state`. Recreate thay container nhưng **không tự thay volume có tên**.

### 9.2. Phân biệt `up --force-recreate`, `up -V`, `down` và `down -v`

| Thao tác Compose V2 | Đối tượng container | Volume gắn với service |
| --- | --- | --- |
| `docker compose restart` | Khởi động lại container hiện tại | Mount giữ như cũ |
| `docker compose up -d` | Tạo hoặc recreate khi cần | Theo cấu hình service; thông thường giữ các mount đã có khi recreate |
| `docker compose up -d --force-recreate` | Buộc tạo lại container | **Giữ mounted volumes theo quy tắc Compose**, kể cả anonymous volume từ container trước trong quá trình recreate |
| `docker compose up -d -V` | Recreate anonymous volumes nếu cần | `-V`/`--renew-anon-volumes` yêu cầu dùng anonymous volume mới thay vì lấy lại dữ liệu cũ |
| `docker compose down` | Dừng và xóa service containers cùng networks thuộc project | Named volumes giữ; anonymous volumes mặc định không bị xóa nhưng **không tự gắn lại ở lần `up` sau** |
| `docker compose down -v` | Như `down` | Xóa named volumes khai báo trong top-level `volumes:` và anonymous volumes gắn với container; có nguy cơ mất dữ liệu |

**Điểm tinh tế:** Nói “Compose recreate luôn làm mất anonymous volume” là **quá tuyệt đối**. `docker compose up` khi recreate service có thể giữ các volume đã gắn với container trước; `--renew-anon-volumes` thay đổi hành vi đó. Nhưng khi đã `docker compose down`, các anonymous volumes không có tên ổn định trong cấu hình nên `up` sau đó không tự gắn lại chúng. Vì vậy **không dùng anonymous volume để thiết kế tính bền vững lâu dài**.

Các volumes được khai báo `external: true` không bị `docker compose down` xóa; điều đó không có nghĩa chúng tự có backup hoặc vẫn còn dữ liệu sau sự cố của hệ thống lưu trữ ngoài.

Với mẫu Compose ở mục 9.1, chỉ chạy:

```bash
docker compose down
```

Sau đó có thể `docker compose up -d` lại trong **cùng project** và đọc named volume. Khi chắc chắn toàn bộ dữ liệu là của bài lab và không còn cần:

```bash
# CẢNH BÁO: xóa cả named volume của project demo.
docker compose down -v
```

Không dùng lệnh này cho project có database/upload thực tế nếu chưa có phê duyệt, backup và phương án khôi phục.

### 9.3. `VOLUME` trong image và `volumes:` của Compose không thay thế nhau

Image có thể khai báo `VOLUME` ngay cả khi `compose.yaml` không khai báo `volumes:`. Docker Engine vẫn có thể tạo anonymous volume khi tạo container dựa trên image đó. Ngược lại, **Compose có thể mount named volume hoặc bind mount cho image hoàn toàn không khai báo `VOLUME`**.

Vì vậy, để đọc một deployment đang chạy, phải xem **cả image metadata lẫn Compose config và `.Mounts` của container thực tế**; không chỉ dựa vào một file Dockerfile.

## 10. Những lưu ý về thứ tự chỉ thị trong Dockerfile

### 10.1. Khởi tạo dữ liệu trước `VOLUME` là cách dễ hiểu nhất

Ưu tiên đặt các bước tạo thư mục, seed data, quyền file và nội dung khởi tạo **trước** `VOLUME`:

```dockerfile
FROM alpine:3.22
RUN mkdir -p /srv/state \
    && printf 'v1\n' > /srv/state/version.txt \
    && chown -R 10001:10001 /srv/state
VOLUME ["/srv/state"]
USER 10001:10001
CMD ["sh", "-c", "cat /srv/state/version.txt && sleep 600"]
```

Ví dụ cho thấy file seed có sẵn trong image trước khi Docker runtime tạo volume, đồng thời có ownership phù hợp với UID/GID dự kiến. Việc cấp quyền thành công trong container thật còn phụ thuộc filesystem, volume driver, rootless/user namespace và SELinux/AppArmor; phải kiểm tra trên môi trường đích.

### 10.2. Nếu sửa file sau khi đã khai báo `VOLUME` thì sao?

Một Dockerfile có thể có:

```dockerfile
FROM alpine:3.22
RUN mkdir -p /data && echo before > /data/file.txt
VOLUME ["/data"]
RUN echo after > /data/file.txt
```

**Sự khác biệt giữa các builder:**

- Với **legacy builder**, những thay đổi vào vùng `VOLUME` thực hiện trong các bước build sau khi khai báo có thể bị bỏ qua.
- Với **BuildKit**, các thay đổi đó được giữ trong kết quả build.

Do khác biệt lịch sử này, tránh xây dựng logic phụ thuộc vào việc sửa nội dung vùng volume sau khi khai báo khi bạn cần hỗ trợ nhiều môi trường builder. Để ý cả các thay đổi từ `RUN`, `COPY` hoặc thao tác khởi tạo dữ liệu sau `VOLUME`. Mẫu đơn giản, rõ ràng là **tạo seed, đặt quyền, rồi mới khai báo `VOLUME`**.

`VOLUME` là chỉ thị metadata, không phải một lệnh tự tạo backup hoặc một bước `RUN` ghi dữ liệu filesystem. Dùng `docker image inspect` để xem `.Config.Volumes`, thay vì đếm image layers rồi suy đoán.

### 10.3. `VOLUME` được kế thừa từ base image

Nếu `FROM some-base-image` và base image đã khai báo `VOLUME /data`, image con thường kế thừa metadata volume đó. Có thể phát hiện bằng:

```bash
docker image inspect <base-image:tag> \
  --format '{{json .Config.Volumes}}'
docker image inspect <child-image:tag> \
  --format '{{json .Config.Volumes}}'
```

Đừng cho rằng chỉ vì Dockerfile hiện tại không có dòng `VOLUME`, image sẽ không tạo volume khi chạy. Cần kiểm tra **image cuối cùng**, bao gồm metadata kế thừa.

Ở phiên bản tài liệu Dockerfile hiện hành, tính năng **`VOLUME --unset`** và `FROM --reset=volume` có thể dùng trong cú pháp frontend **thử nghiệm** `docker/dockerfile:1-labs` để gỡ metadata volumes được kế thừa. Đây **chưa phải cú pháp Dockerfile ổn định**; không đưa vào pipeline production mà chưa kiểm chứng mức hỗ trợ của BuildKit/frontend và rủi ro compatibility. Nếu không cần tính năng thử nghiệm, hãy chọn base image phù hợp hoặc thiết kế nguồn mount rõ ràng tại runtime.

### 10.4. Không nhầm `VOLUME` với BuildKit cache mounts

Ví dụ:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci --omit=dev
```

Ví dụ giả định build context có `package.json` và `package-lock.json`. `RUN --mount=type=cache` là mount **chỉ trong một bước build**, giúp các lần cài dependency có thể tái sử dụng cache npm. Nó không tự thêm `VOLUME` vào metadata của image cuối và không khai báo data volume tại runtime. Cache build có vòng đời và chính sách dọn khác với named volume chứa dữ liệu ứng dụng.

Các cú pháp mount của BuildKit, `VOLUME` trong image và `volumes:` trong Compose cần được phân biệt bởi **thời điểm hoạt động**: build, image metadata và container runtime.

## 11. Chọn dùng `VOLUME` hay để môi trường triển khai quyết định?

Không phải image nào cũng cần chỉ thị `VOLUME`. Việc khai báo có ý nghĩa với image muốn công bố điểm lưu dữ liệu chuẩn cho ứng dụng; tuy vậy nó cũng tạo những side effect mà người dùng image phải hiểu.

| Kịch bản | Có nên đưa `VOLUME` vào image? | Gợi ý |
| --- | --- | --- |
| Image database có data directory mặc định | Có thể hợp lý nếu muốn chỉ rõ điểm lưu dữ liệu | Người triển khai vẫn phải cung cấp named volume hoặc storage bền vững |
| Image API stateless chỉ cần file tạm | Thường không cần | Dùng writable layer hoặc `tmpfs` được cấu hình khi chạy |
| Công cụ CLI chạy một lần với `docker run --rm` | Cẩn trọng | Nếu image có `VOLUME`, anonymous volume có thể bị tự xóa khi job kết thúc |
| Image đã đóng file cấu hình mặc định ở `/etc/app` | Thường không nên `VOLUME` chỉ để sửa config bằng tay | Quản lý config bằng image, env, Compose configs hoặc bind mount read-only |
| Image thư viện được dùng bởi nhiều đội | Cân nhắc tác động kế thừa metadata | Ghi rõ mount paths, quyền, expected lifecycle trong tài liệu image |
| Ứng dụng dùng cloud object store / database ngoài | Không cần VOLUME chỉ để biểu thị “có dữ liệu” | Cấu hình connection/secret và quản lý storage ngoài |

**Nguyên tắc thiết kế:** Tác giả image quyết định **đường dẫn ứng dụng sử dụng**; nhà vận hành quyết định **loại storage, nguồn, quyền, sao lưu, khôi phục và vòng đời**. Mặc định nên mô tả storage ở Compose/orchestrator vì đó là nơi có đủ thông tin về từng môi trường.

## 12. Những rủi ro vận hành và bảo mật cần thiết kế riêng

### 12.1. Dữ liệu bền vững không đồng nghĩa dữ liệu an toàn

Khi named volume còn sau `docker rm`, điều đó chỉ nói rằng dữ liệu chưa bị lệnh này xóa. Volume local vẫn phụ thuộc vào ổ đĩa và host đang chứa nó; nếu host mất đĩa, filesystem hỏng, volume bị xóa hoặc dữ liệu bị ransomware sửa, việc giữ tên volume không cứu được dữ liệu.

Trước khi triển khai workload có trạng thái, cần xác định:

1. **Dữ liệu quan trọng nào?** Database, uploads, files, session state, cache hay dữ liệu có thể tái tạo?
2. **Nguồn lưu trữ nào?** Local volume, managed database, network storage, object storage hoặc volume driver bên ngoài?
3. **RPO/RTO là bao nhiêu?** Chấp nhận mất dữ liệu bao lâu, cần khôi phục trong thời gian nào?
4. **Backup có nhất quán không?** Với database, copy file thô khi DB đang ghi có thể không tạo bản backup dùng được; ưu tiên backup/snapshot theo cơ chế của engine cơ sở dữ liệu và chính sách application.
5. **Khôi phục đã được thử chưa?** Có quyền truy cập, khóa mã hóa, phiên bản schema và khả năng khởi chạy ứng dụng với dữ liệu phục hồi?
6. **Ai có quyền xóa?** Quy trình phê duyệt lệnh `docker volume rm`, `docker compose down -v`, retention và xóa dữ liệu có chủ đích?

Volume không tự đồng bộ giữa hai máy chạy cùng image. Nếu muốn chuyển dịch vụ sang host mới, phải chuyển hoặc khôi phục dữ liệu vào storage mà host mới truy cập được.

### 12.2. Khởi tạo ownership và user không đặc quyền

Image có thể chạy bằng:

```dockerfile
USER 10001:10001
VOLUME ["/var/lib/demo-data"]
```

Nhưng chỉ thị `VOLUME` **không tự chown** một named volume đã có dữ liệu thành `10001:10001`. Quyền file trên volume, bind mount và thư mục bên trong image phải phù hợp với UID/GID thực tế của ứng dụng. Khi sử dụng rootless Docker, user namespaces hoặc storage network, cách ánh xạ UID/GID còn chịu thêm ràng buộc của host và driver.

Khi gặp lỗi `Permission denied`, kiểm tra user, quyền và mount:

```bash
docker image inspect <image:tag> --format '{{.Config.User}}'
docker inspect --format '{{json .Mounts}}' <container-id>
docker exec <running-container-id> id
```

`docker exec` chỉ dùng khi container còn chạy và image có tiện ích `id`. Không chạy `chmod 777` hoặc `chown -R` trên mount production theo phản xạ: thao tác đó có thể thay đổi file thật trên host và tạo rủi ro cho ứng dụng khác.

### 12.3. `VOLUME` không bảo vệ secret khỏi image layers

Không dùng một Dockerfile như sau với bí mật thật:

```dockerfile
# KHÔNG khuyến nghị: credential có thể nằm trong image layer!
FROM alpine:3.22
COPY prod-password.txt /var/lib/demo-data/prod-password.txt
VOLUME ["/var/lib/demo-data"]
```

Việc Docker tạo volume lúc chạy không loại bí mật khỏi image đã build hoặc registry. Nếu credential đã được COPY vào layer, nó có thể bị trích xuất từ image; thậm chí xóa ở một layer sau chưa chắc loại bytes ở layer trước.

Thay vào đó, dùng BuildKit secret mounts **cho bí mật cần lúc build**, và secret manager/cơ chế runtime secrets **cho bí mật cần lúc chạy**. Kiểm tra quyền Docker socket, quyền truy cập volume và log chứa token. Không cho rằng việc dùng named volume làm dữ liệu được mã hóa hoặc chống đọc từ tài khoản root trên host.

### 12.4. Root filesystem chỉ đọc và volume ghi được

`docker run --read-only` đặt root filesystem container ở chế độ chỉ đọc theo cơ chế Docker; nó **không nhất thiết làm mọi volume được mount trở thành read-only**.

```bash
# Chỉ minh họa, image ứng dụng và volume phải có thật:
docker run --rm --read-only \
  --mount type=volume,source=volume10-persistent,target=/var/lib/demo-data \
  local/volume10:1.0 \
  sh -c 'echo writable-volume > /var/lib/demo-data/test.txt'
```

Ứng dụng vẫn có thể ghi ở volume được mount read-write, nếu UID/GID và policy cho phép. Để chỉ đọc nguồn dữ liệu:

```bash
docker run --rm --read-only \
  --mount type=volume,source=volume10-persistent,target=/var/lib/demo-data,readonly \
  local/volume10:1.0 \
  sh -c 'cat /var/lib/demo-data/seed.txt'
```

`volume10-persistent` trong ví dụ là tên demo có thể đã được xóa khi dọn lab; muốn chạy thật cần tạo volume tương ứng. Tác giả image không thể dùng `VOLUME` để ấn định chính sách read-only, host path hoặc backup cho mọi người dùng image.

## 13. Chẩn đoán sự cố liên quan đến `VOLUME`

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `docker run` không có `-v` mà `.Mounts` vẫn có volume | Image hoặc base image khai báo `VOLUME` | `docker image inspect ... .Config.Volumes` |
| Tên volume dài, khó nhận biết | Anonymous volume do Docker tự sinh | `docker inspect ... .Mounts`; dùng named volume có quản lý cho dữ liệu quan trọng |
| Recreate container rồi database “trống” | Container mới nhận volume khác hoặc storage không được tái sử dụng | Kiểm tra tên nguồn volume cũ/mới và project, **không vội ghi đè/xóa volume cũ** |
| `docker compose up` recreate nhưng dữ liệu vẫn còn | Compose giữ mounted volumes khi recreate | Đọc `compose.yaml`, xem `.Mounts`, tùy chọn `-V` |
| Sau `docker compose down` rồi `up` dữ liệu khác | Anonymous volume không có tên ổn định để tự gắn lại | Dùng named volume/bind mount và truy vết anonymous volume cũ |
| `docker compose down -v` làm mất database | Named/anonymous volumes của project bị xóa theo phạm vi cờ | Khôi phục từ backup; bổ sung chính sách xác nhận và quyền |
| File seed trong image không hiển thị | Mount chứa dữ liệu cũ che file image hoặc dùng `volume-nocopy` | Kiểm tra `.Mounts`, mount source, quy tắc khởi tạo |
| Image cập nhật seed nhưng ứng dụng thấy phiên bản cũ | Named volume đã tồn tại và không tự copy lại seed | Migration có kiểm soát, không xóa volume để ép nhận seed |
| Dữ liệu ghi trong container không thấy trong `docker diff` | Ghi qua volume/bind mount, ngoài writable layer | Kiểm tra `.Mounts`, vị trí lưu thật |
| App không ghi được vào mount | UID/GID, mount readonly, SELinux/AppArmor, quyền host | Kiểm tra user, `RW`, quyền và policy; không cấp `--privileged` bừa bãi |
| `docker volume rm` báo volume đang sử dụng | Vẫn có container tham chiếu, có thể đã dừng | `docker ps -a`, `docker inspect`, rà soát lifecycle trước khi dọn |
| Host đầy đĩa dù đã xóa container | Anonymous/named volumes, build cache, image/log còn tồn tại | `docker system df -v`, `docker volume ls`, `df -h`, `df -i` |
| Image con tạo volume dù Dockerfile không có `VOLUME` | Metadata kế thừa từ base image | Kiểm tra `.Config.Volumes` image base và image cuối |
| Seed data khác giữa hai máy build | Builder/cache hoặc Dockerfile ghi sau `VOLUME` | Kiểm tra BuildKit/legacy, chuyển bước seed trước `VOLUME` |

### 13.1. Quy trình xác minh trước khi sửa hoặc xóa dữ liệu

```mermaid
flowchart TD
    A["Ứng dụng không thấy dữ liệu"] --> B["Xác nhận host/context và container ID"]
    B --> C["docker image inspect .Config.Volumes"]
    C --> D["docker inspect .Mounts"]
    D --> E{"Đường dẫn đang mount gì?"}
    E -- "Anonymous volume" --> F["Ghi lại tên, so sánh volume cũ/mới"]
    E -- "Named volume" --> G["So sánh tên và project Compose"]
    E -- "Bind mount" --> H["Kiểm tra đường dẫn và quyền host"]
    E -- "Không có mount" --> I["Kiểm tra writable layer, Dockerfile"]
    F --> J["Backup/đánh giá dữ liệu trước thao tác"]
    G --> J
    H --> J
    I --> J
    J --> K["Sửa Compose/runtime config hoặc restore đúng nguồn"]
```

Đặc biệt, **không chạy `docker volume prune` ngay khi thấy volume ngẫu nhiên**. Nó có thể dọn nhiều volume không còn được gắn với container nhưng vẫn chứa dữ liệu cần khôi phục. Hãy xác định chủ sở hữu, kiểm kê backup và dùng nhãn/quy trình retention khi dọn.

### 13.2. Những lệnh đọc trạng thái nên dùng trước

```bash
docker context show
docker ps -a
docker image inspect <image:tag> --format '{{json .Config.Volumes}}'
docker inspect <container-id> --format '{{json .Mounts}}'
docker volume ls
docker volume ls --filter dangling=true
docker system df -v
docker logs --tail=100 <container-id>
```

`docker volume ls --filter dangling=true` giúp liệt kê volumes được Docker đánh giá là không còn được container tham chiếu, **không** chứng minh chúng vô giá trị về mặt nghiệp vụ. Không đọc/sửa trực tiếp thư mục nội bộ `/var/lib/docker/volumes/...` nếu đã có Docker API, công cụ backup và cơ chế dữ liệu thích hợp.

## 14. Bài tập tổng hợp và tiêu chí hoàn thành

### Tình huống A — Image khai báo dữ liệu nhưng người vận hành không biết tên volume

Một image chứa:

```dockerfile
FROM alpine:3.22
RUN mkdir -p /data && echo initialized > /data/seed.txt
VOLUME ["/data"]
CMD ["sleep", "600"]
```

Sau đó:

```bash
docker run -d --name app-a local/app:1.0
docker exec app-a sh -c 'echo order-123 > /data/order.txt'
docker stop app-a
docker rm app-a
docker run -d --name app-b local/app:1.0
```

Giả sử image `local/app:1.0` đã được build đúng từ Dockerfile trên. Hãy dự đoán:

1. Khi tạo `app-a`, Docker cấp loại volume nào cho `/data`?
2. Sau `docker rm app-a`, volume cũ có chắc chắn bị xóa không?
3. `app-b` có tự nhận `order.txt` của A không?
4. Nếu còn volume cũ, cần lấy bằng chứng nào và truyền tham số gì để đọc lại dữ liệu?
5. Tại sao dùng named volume `app-data` trong `--mount` hoặc Compose tránh được vấn đề nhận diện này?

**Gợi ý đáp án:** volume cấp mặc định là anonymous; `docker rm` thông thường không xóa anonymous volume; B thường nhận volume khác; phải biết **tên volume thực tế của A** và gắn rõ nguồn đó. Trong tình huống production, backup/migration và phân quyền luôn là yêu cầu riêng.

### Tình huống B — Dùng Compose nhưng vô tình xóa dữ liệu

Giả sử Compose có:

```yaml
services:
  db:
    image: example/database:1.0
    volumes:
      - dbdata:/var/lib/example-db

volumes:
  dbdata: {}
```

`example/database:1.0` chỉ là **image giả định**, không chạy nguyên mẫu này như database thật. Hãy đánh giá hậu quả của các lệnh sau:

- `docker compose restart db`
- `docker compose up -d --force-recreate db`
- `docker compose down`
- `docker compose down -v`

Phân biệt ID container và nội dung named volume, giải thích vì sao phải cấm thao tác `down -v` tự động trong pipeline khi database chứa dữ liệu nghiệp vụ.

### Tình huống C — File seed không đúng phiên bản

Image mới có `seed.txt = schema=2`, còn named volume đã có `seed.txt = schema=1`. Sau khi triển khai image mới, ứng dụng đọc `schema=1`.

Phân tích: đây có phải lỗi Docker không? `VOLUME` có tự đồng bộ file không? Vì sao xóa volume để “lấy seed mới” không phù hợp với database đã có dữ liệu? Hãy đề xuất migration theo phiên bản, backup trước thay đổi và thử restore.

### Bài thực hành kiểm chứng

Sử dụng image `local/volume10:1.0` theo mục 5 và thực hiện:

1. Chứng minh `.Config.Volumes` chỉ lưu đường dẫn, không có tên volume.
2. Tạo anonymous volume qua `docker run` không truyền mount, lưu tên từ `.Mounts`.
3. Chứng minh `docker rm` thường không tự xóa anonymous volume rồi đọc lại dữ liệu qua `source=<tên>`.
4. So sánh với `docker run --rm`: anonymous volume được dọn khi container kết thúc.
5. Gắn named volume ổn định vào đúng mount point, đọc dữ liệu qua container mới.
6. Chạy `volume-nocopy` trên volume rỗng và giải thích vì sao seed không xuất hiện.
7. Gắn bind mount tới thư mục host rỗng và chứng minh mount che seed của image.
8. Thực hiện cleanup **chỉ** với tài nguyên demo đã ghi nhận, không dùng `prune` toàn hệ thống.

| Tiêu chí đánh giá | Bằng chứng mong đợi |
| --- | --- |
| Hiểu `VOLUME` | Image inspect có `.Config.Volumes`, không nhầm với `.Mounts` |
| Hiểu anonymous volume | Có tên tự sinh khi không cung cấp mount source |
| Hiểu vòng đời | Phân biệt `docker rm`, `docker rm -v`, `docker run --rm` |
| Hiểu seed | Volume rỗng nhận dữ liệu mặc định; `volume-nocopy` ngăn copy |
| Hiểu nguồn dữ liệu | Named volume/bind mount che nội dung đường dẫn image khi cần |
| Hiểu Compose | Phân biệt recreate, down, down -v và renew-anon-volumes |
| An toàn vận hành | Có quy trình backup/restore, tránh xóa volume không rõ chủ |
| Kiểm soát image | Biết tác động metadata kế thừa và builder sau `VOLUME` |

## 15. Kết luận

`VOLUME` là một **tuyên bố về điểm lưu dữ liệu trong image**, không phải một giải pháp storage hoàn chỉnh. Nó có thể khiến Docker tự tạo anonymous volume, tự copy dữ liệu seed khi volume rỗng và che nội dung image khi mount vào đường dẫn đó. Các hành vi này rất hữu ích nếu được hiểu đúng, nhưng có thể gây rủi ro khi người vận hành không lưu tên volume hoặc nhầm việc container bị recreate với việc dữ liệu luôn được gắn lại.

Trong môi trường có yêu cầu độ bền, hãy **khai báo storage tường minh tại runtime**, ưu tiên named volume hoặc storage bên ngoài phù hợp, cùng backup/restore đã kiểm chứng. Tại tầng image, quản lý dữ liệu khởi tạo và quyền truy cập bằng Dockerfile/BuildKit, tránh đưa secret vào image layers. Tại tầng triển khai, dùng Compose/orchestrator và quan sát `.Mounts` để biết chính xác dữ liệu đang được đọc/ghi ở đâu.

## Tài liệu tham khảo

- [Docker Docs — Dockerfile `VOLUME`](https://docs.docker.com/reference/dockerfile/#volume): cú pháp JSON, metadata, khởi tạo dữ liệu, lưu ý khác biệt legacy builder/BuildKit và tùy chọn thử nghiệm `VOLUME --unset`.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): named/anonymous volumes, data propagation, `volume-nocopy`, vòng đời và backup.
- [Docker Docs — `docker container run`](https://docs.docker.com/reference/cli/docker/container/run/): `--mount`, `-v`, `--rm`, anonymous volumes và `--read-only`.
- [Docker Docs — `docker container rm`](https://docs.docker.com/reference/cli/docker/container/rm/): `-v` và loại anonymous volume khi xóa container.
- [Docker Docs — `docker image inspect`](https://docs.docker.com/reference/cli/docker/image/inspect/) và [`docker container inspect`](https://docs.docker.com/reference/cli/docker/container/inspect/): đọc metadata image và mount container.
- [Docker Docs — `docker volume`](https://docs.docker.com/reference/cli/docker/volume/): tạo, xem, inspect và quản lý volume.
- [Docker Docs — Compose `up`](https://docs.docker.com/reference/cli/docker/compose/up/): recreate, bảo toàn mount và `--renew-anon-volumes`.
- [Docker Docs — Compose `down`](https://docs.docker.com/reference/cli/docker/compose/down/): phạm vi xóa service containers, networks, anonymous/named volumes và `-v`.
- [Docker Docs — Compose `rm`](https://docs.docker.com/reference/cli/docker/compose/rm/): xóa service containers đã dừng và tùy chọn dọn anonymous volumes.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): đường dẫn host, mount che dữ liệu và giới hạn portability.
- [Docker Docs — BuildKit cache mounts](https://docs.docker.com/build/cache/optimize/) và [Build secrets](https://docs.docker.com/build/building/secrets/): phân biệt build-time mounts với runtime volumes, hạn chế lộ bí mật.
