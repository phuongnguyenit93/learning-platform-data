# Giữ dữ liệu qua việc xóa và tạo lại container

## Mục tiêu và phạm vi thực hành

Trong chương **Thực hành tổng hợp** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, bài này kết nối kiến thức Docker Engine, image và container lifecycle, Dockerfile, volume, bind mount, tmpfs, Compose, bảo mật quyền filesystem và các bước triển khai/khôi phục để trả lời một câu hỏi vận hành:

> Làm thế nào để **xóa container cũ, tạo container mới từ cùng image hoặc image đã cập nhật** mà dữ liệu quan trọng vẫn tồn tại, có thể đọc/ghi đúng cách và phục hồi được khi xảy ra lỗi?

Ví dụ một ứng dụng ghi đơn hàng vào `/data/orders.db`. Nếu `/data` nằm trong **writable layer của container**, việc `docker rm` xóa container khiến đường truy cập vào những thay đổi runtime đó không còn. Nếu `/data` là **named volume** hoặc **bind mount** được cấp quyền và quản lý đúng, một container khác có thể gắn lại **chính nguồn dữ liệu ấy**. Tuy nhiên, chỉ thấy file còn sau recreate chưa đủ chứng minh dữ liệu an toàn khi mất host, volume bị xóa, DB đang ghi, lỗi quyền truy cập hoặc migration schema không tương thích.

Bài này đi từ **minh chứng nhỏ, quan sát được** đến một ứng dụng HTTP + SQLite có Dockerfile/Compose tự chứa, sau đó phân tích backup, restore, quyền non-root và kịch bản triển khai/rollback.

### Kết quả học tập

Sau khi hoàn thành, bạn có thể:

1. Phân biệt **image read-only layers**, **container writable layer**, **named/anonymous volume**, **bind mount** và **tmpfs** qua vòng đời tạo, dừng, xóa và recreate container.
2. Giải thích chính xác sự khác biệt giữa `docker stop/start`, `docker rm`, `docker run --rm`, `docker compose down`, `docker compose down -v` và `docker volume rm`.
3. Tự chứng minh **dữ liệu mất khi chỉ ghi trong writable layer**, nhưng **giữ lại khi mount đúng named volume**.
4. Đọc `.Mounts` trong `docker inspect` để xác định `Type`, `Name`, `Source`, `Destination` và `RW`, thay vì suy từ container path.
5. Viết một Dockerfile đơn giản, chạy một ứng dụng **non-root**, cấu hình writable directory riêng và dùng **một named volume** cho SQLite.
6. Dùng Docker Compose để build một lần trên daemon lab, `up`, ghi dữ liệu qua API, `down` **không xóa volume**, rồi `up --no-build` và đọc lại dữ liệu.
7. Phân biệt **recreate trên cùng Docker host** với chuyển container sang Docker host khác: volume `local` **không tự đồng bộ giữa hosts**.
8. Nhận diện vấn đề `permission denied`, mount che nội dung image, image đổi nhưng data cũ còn, anonymous volumes và tên volume thay đổi theo Compose project.
9. Mô tả backup/restore theo **ứng dụng** và **storage lifecycle**, không coi `docker commit`, `docker export` hoặc copy nóng DB file là backup hợp lệ mặc định.
10. Thiết kế checklist kiểm tra dữ liệu, bảo mật, test phục hồi, quyền sở hữu và cleanup **không phá dữ liệu ngoài phạm vi lab**.

**Phạm vi thí nghiệm:** Các lệnh tạo container/volume và ghi **dữ liệu giả**, không yêu cầu production credentials, không dùng `--privileged`/Docker socket mounts, không phá dữ liệu thật. Các ví dụ chạy trên **Docker Engine Linux containers** có BusyBox/Python image phù hợp. Windows containers và remote/rootless daemons có các khác biệt riêng được chỉ rõ.

## 1. Mô hình: container có vòng đời riêng, dữ liệu cần vòng đời riêng

### 1.1. Điều gì nằm ở image, container và volume?

```mermaid
flowchart TD
  IM["Docker image<br/>code + runtime dependencies<br/>read-only layers"] --> C1["Container cũ<br/>writable layer A"]
  IM --> C2["Container mới<br/>writable layer B"]
  C1 -->|"Mount /data"| V[("Named volume<br/>dữ liệu ứng dụng")]
  C2 -->|"Mount lại /data"| V
  C1 -. "docker rm xóa container/layer A" .-> X["Không xóa V khi<br/>không yêu cầu xóa volume"]
```

Trong hình, container mới **không kế thừa writable layer A**, nhưng có thể truy cập dữ liệu đã được ghi vào volume V nếu cùng **Docker daemon/storage backend**, volume còn tồn tại và quyền/mount đúng.

Một số thuật ngữ:

| Thành phần | Vòng đời và vai trò |
| --- | --- |
| **Image** | Artifact dùng để tạo container; rebuild/pull image không tự chứa các ghi chép phát sinh từ container cũ |
| **Container writable layer** | Ghi chép vào filesystem không bị mount che; gắn với container instance; mất khả năng truy cập thông thường khi container bị xóa |
| **Named volume** | Đối tượng dữ liệu có tên riêng và lifecycle độc lập với container; có thể gắn vào container khác trên cùng daemon/backend |
| **Anonymous volume** | Volume do Docker tạo tên tự động; cũng độc lập với container nhưng khó tái gắn một cách có chủ đích |
| **Bind mount** | Ánh xạ host file/directory vào container; dữ liệu thuộc host path và phụ thuộc host filesystem/security |
| **tmpfs** | Linux memory-backed mount, dữ liệu tạm theo vòng đời mount/container; không dùng cho state cần giữ sau recreate |

### 1.2. Container path không đủ để kết luận

Hai container đều thấy `/data/notes.txt` **không chứng minh** chúng truy cập cùng dữ liệu. Cần xem **mount source**.

```text
Container A: /data  ---> named volume "demo-data"
Container B: /data  ---> named volume "demo-data"
      Hai container trên CÙNG Engine + local driver
      → có thể cùng nhìn volume instance "demo-data"

Container A: /data  ---> local volume "demo-data" ở node A
Container B: /data  ---> local volume "demo-data" ở node B
      Hai Engine hosts KHÁC NHAU
      → KHÔNG tự đồng bộ dữ liệu dù trùng tên
```

Muốn kết luận chắc chắn, kiểm tra `docker inspect CONTAINER --format '{{json .Mounts}}'`, `docker volume inspect NAME`, daemon context/host, driver và backend storage identity.

### 1.3. Các trạng thái không giống nhau

```mermaid
flowchart LR
  A["docker run<br/>container + writable layer"] --> B["docker stop<br/>container còn"]
  B --> C["docker start<br/>cùng container/layer"]
  B --> D["docker rm<br/>container/layer bị xóa"]
  D --> E["docker run mới<br/>layer mới"]
  V[("Named volume tồn tại độc lập")] --- A
  V --- E
```

Với `docker stop` rồi `docker start`, bạn thường chạy lại **chính container cũ** và writable layer của nó. Kết quả file vẫn còn ở bước này **không chứng minh** durability khi container bị xóa. Phải thực sự `docker rm` container lab, tạo **container khác**, rồi đọc lại đúng file từ volume để kiểm chứng yêu cầu bài.

### 1.4. Bền vững ở cấp container không phải bền vững ở cấp host

Named volume với driver `local` vẫn nằm dưới trách nhiệm lưu trữ của **Docker daemon/host**. Nó có thể tồn tại sau `docker rm` và `docker compose down`, nhưng vẫn có thể mất khi:

- Volume bị xóa nhầm (`docker volume rm`, `docker volume prune` hoặc Compose `down -v`).
- Disk/host/VM của Docker Engine hỏng hoặc bị xóa.
- Người vận hành trỏ sang Docker context/daemon khác với volume cùng tên nhưng khác dữ liệu.
- Storage permissions/backend driver thay đổi, volume không mount được.
- Database có lỗi logic, migration phá schema hoặc dữ liệu bị sửa/xóa từ ứng dụng.

Vì vậy bài thực hành phân biệt **persistence**, **backup**, **availability** và **disaster recovery**; chúng là các lớp bảo đảm khác nhau.

## 2. Ma trận dự đoán dữ liệu trước khi thực hành

| Hành động | Writable layer | Named volume (`local`) | Bind mount | tmpfs |
| --- | --- | --- | --- | --- |
| Process dừng, container vẫn tồn tại | Còn | Còn | Còn | Không coi là persistent; tùy lifecycle mount |
| `docker stop` rồi `docker start` cùng container | Còn trong cùng writable layer | Còn, mount lại | Còn, trỏ về host path | **Không được hứa giữ nội dung**; tmpfs dữ liệu tạm |
| `docker rm` sau khi stop | **Container/layer bị xóa** | **Thường còn** | Host source vẫn còn | Không còn mount/data |
| `docker run --rm` container kết thúc | Container bị xóa tự động | Named volume giữ nếu không bị xóa riêng | Host source giữ | Mất theo container |
| Tạo container mới, mount **cùng named volume** | Writable layer mới | **Đọc lại dữ liệu cũ** nếu volume còn/đúng backend | Không áp dụng nếu không mount bind |
| Tạo container mới, mount **cùng host path** | Writable layer mới | Không áp dụng nếu không mount volume | **Đọc lại dữ liệu ở host path** | Mất nếu là tmpfs mới |
| `docker compose down` (không `-v`) | Container bị xóa | Named volumes **giữ lại** | Host source giữ | Mất cùng container |
| `docker compose down -v` | Container bị xóa | **Xóa named volumes trong phạm vi Compose** theo semantics, cùng anonymous volumes gắn vào containers | Bind host source không bị xóa chỉ do down | Mất |
| `docker volume rm VOLUME` | Không liên quan | **Xóa volume có tên**, nếu không còn được sử dụng và thao tác được chấp nhận | Không liên quan | Không liên quan |
| Docker daemon chuyển sang host khác | Không tự chuyển | **Local driver không tự chuyển** | Host path không tự chuyển | Không |

**Cảnh báo:** `docker compose down -v` và `docker volume rm` là thao tác **xóa dữ liệu**, không phải cách tiêu chuẩn “làm sạch trước khi triển khai”. Với anonymous volumes, `--rm` và các chính sách cleanup có khác biệt: **anonymous volumes được tự động tạo khi chạy `docker run --rm` có thể bị xóa cùng container**, trong khi named volumes không bị xóa chỉ vì `--rm`. Đừng xem anonymous volume là nơi giữ data quan trọng nếu chưa quản lý tên/lifecycle.

### 2.1. Một nguyên tắc kiểm chứng

Trước và sau mỗi thay đổi:

```text
Tài nguyên nào?    Tên container, image ID, volume name, daemon context
File nào?          Path bên trong container /data/...
Mount nào?         Volume/bind/tmpfs, Source, Destination, RW
Giá trị nào?       Một marker an toàn có nội dung xác định
Xóa gì?            Chỉ xóa container lab, KHÔNG xóa volume cần thử
Tạo lại gì?        Container ID mới, mount lại cùng nguồn data
Pass?              Nội dung marker vẫn giống hệt, app đọc/ghi lại được
```

Một kết quả `docker ps` báo `Up` chỉ chứng minh process/container sống; **không** chứng minh dữ liệu đúng, quyền ghi hợp lệ hoặc backup phục hồi được.

## 3. Chuẩn bị lab an toàn và kiểm tra Docker context

### 3.1. Điều kiện

Phần command-line dùng cú pháp **POSIX shell** (Linux/WSL hoặc terminal hỗ trợ shell tương ứng). Nếu dùng PowerShell thuần trên Windows, cú pháp `$(pwd)`, `id -u`, quote của shell và path bind có thể cần điều chỉnh; các container trong bài là **Linux containers**, không phải Windows Server containers.

Cần:

- Docker Engine/CLI đã cài, Docker daemon **thử nghiệm mà bạn được phép điều khiển**.
- Image `busybox:1.36.1` có thể tải từ registry, hoặc đã được tải trước theo chính sách.
- Khi làm phần nâng cao, có Docker Compose plugin (`docker compose`) và `python:3.13-alpine` để build ứng dụng Python tiêu chuẩn.
- Không dùng thư mục dữ liệu sản xuất, secret thật, database thật hoặc hệ thống cluster đang phục vụ người dùng.
- Có quyền làm việc trong một **thư mục lab mới, trống** do mình sở hữu. Không tạo/xóa file trong `/var/lib/docker`, không chạy `sudo chown -R` trên host, không sử dụng `--privileged`.

### 3.2. Bắt buộc biết Docker client đang nói chuyện với daemon nào

```bash
docker context show
docker version
docker info --format 'Server={{.ServerVersion}} Root={{.DockerRootDir}}'
docker compose version
```

`DockerRootDir` cho biết data root của Engine tương ứng với Docker context; không phải lời mời thao tác trực tiếp vào thư mục nội bộ đó. Với Docker Desktop, storage thường nằm trong VM/backend; trên rootless/remote Engine, đường dẫn thực tế thuộc daemon khác với shell của người học.

**Nếu context trỏ tới production/shared remote daemon, không thực hành** cho đến khi chuyển sang một lab daemon được cấp quyền. Đừng dùng quyền Docker administrator đối với host sản xuất chỉ vì tên container có prefix “lab”.

### 3.3. Quy ước đặt tên

Trong các ví dụ, chỉ những tài nguyên có prefix `e2e06_` mới thuộc phạm vi thực hành:

```text
e2e06_layer           container viết writable layer
e2e06_layer_new       container thay thế để đối chứng
e2e06_writer          container ghi named volume
e2e06_tmpfs           container với tmpfs
e2e06_tmpfs_new       container mới với tmpfs mới
e2e06_bind_writer     container ghi bind source
e2e06_named_data      named volume của lab dòng lệnh
e2e06_notes_lab_data  named volume của ứng dụng SQLite/Compose
e2e06_notes_lab       Docker Compose project
```

**Tên cố định chỉ phù hợp với một người học trên một daemon lab.** Nếu tài nguyên cùng tên đã tồn tại, **dừng lại và chọn prefix khác** cho toàn bộ ví dụ; không xóa hay ghi đè tài nguyên mà bạn không chứng minh được thuộc sở hữu của mình.

### 3.4. Kiểm tra xung đột trước khi tạo

```bash
docker ps -a --filter 'name=^/e2e06_layer$'
docker ps -a --filter 'name=^/e2e06_layer_new$'
docker ps -a --filter 'name=^/e2e06_writer$'
docker ps -a --filter 'name=^/e2e06_tmpfs$'
docker ps -a --filter 'name=^/e2e06_tmpfs_new$'
docker ps -a --filter 'name=^/e2e06_bind_writer$'

docker volume ls --filter name=e2e06_named_data
docker volume ls --filter name=e2e06_notes_lab_data
docker compose ls --all
```

Các `docker ps` và `docker volume ls` là bước **inventory**, không tự bảo đảm tên chưa bị use bởi tài nguyên ẩn/cấu hình khác; xác minh lại chính xác khi tạo. Không dùng `docker volume rm` hay `docker container rm -f` để “giải phóng tên” nếu chưa xác nhận đó là lab của mình.

### 3.5. Dự báo kết quả trước khi chạy

Hãy tự điền bảng sau:

| Bài thực hành | Thay container cũ bằng container mới | Dự đoán marker còn? | Vì sao? |
| --- | --- | --- | --- |
| A: writable layer | Có | ? | Layer gắn với container |
| B: named volume | Có, mount đúng `e2e06_named_data` | ? | Volume còn qua `docker rm` |
| C: bind host path | Có, bind đúng source | ? | File nằm trên host source |
| D: tmpfs | Có, tmpfs mới | ? | Filesystem tạm không persist |
| E: Compose SQLite | Có, mount lại đúng named volume | ? | DB file nằm trong volume |

Sau khi chạy, so sánh **quan sát thực tế** với dự đoán. Khi thấy kết quả không giống kỳ vọng, điều tra `.Mounts` và daemon context trước khi thay permissions hoặc xóa volumes.

## 4. Lab A — Thấy rõ writable layer không sống qua `docker rm`

### 4.1. Tạo một container đang chạy

```bash
# Chỉ chạy trên daemon lab đã kiểm tra không xung đột tên.
docker run -d \
  --name e2e06_layer \
  busybox:1.36.1 sh -c 'sleep 3600'
```

Container dùng image BusyBox, không mount volume, không publish port, không cần Docker socket. Việc ghi `/work` dưới đây sẽ nằm trong container writable layer.

### 4.2. Ghi file marker trong container cũ

```bash
docker exec e2e06_layer sh -c '
  mkdir -p /work
  printf "kept-only-while-container-exists\n" > /work/marker.txt
  cat /work/marker.txt
'

docker container inspect e2e06_layer \
  --format 'ContainerID={{.Id}} ImageID={{.Image}}'

docker container inspect e2e06_layer \
  --format '{{json .Mounts}}'
```

Nếu không mount gì, `.Mounts` thường là `[]`. File `/work/marker.txt` thuộc writable layer của container này.

### 4.3. Stop rồi start **cùng container**

```bash
docker stop e2e06_layer
docker start e2e06_layer
docker exec e2e06_layer cat /work/marker.txt
```

Kỳ vọng vẫn thấy `kept-only-while-container-exists`, bởi **container cũ chưa bị xóa**. Cần nhấn mạnh đây **không phải** bài kiểm thử persistence sau `docker rm`.

### 4.4. Xóa đúng container lab, tạo container mới

```bash
# Chỉ xóa container đã kiểm tra thuộc Lab A.
docker stop e2e06_layer
docker rm e2e06_layer

# Một container mới từ cùng BusyBox image:
docker run -d \
  --name e2e06_layer_new \
  busybox:1.36.1 sh -c 'sleep 3600'

docker exec e2e06_layer_new sh -c '
  if test -f /work/marker.txt; then
    echo "UNEXPECTED: inspect image and mounts before concluding"
  else
    echo "EXPECTED: marker from old writable layer is absent"
  fi
'
```

**Kết quả mong đợi:** Marker không còn ở container mới. `docker rm` không chuyển những thay đổi runtime từ layer cũ vào image BusyBox.

### 4.5. Dọn đúng container mới

```bash
docker stop e2e06_layer_new
docker rm e2e06_layer_new
```

Không cần xóa image BusyBox: đó là base image có thể dùng cho nhiều bài khác. Tránh `docker image prune -a` hoặc các lệnh prune toàn daemon.

### 4.6. Kết luận Lab A

`docker stop`/`start` có thể giữ file vì **cùng container instance và layer**, nhưng xóa container rồi chạy instance khác **không tự phục hồi** `/work/marker.txt`. Nếu ứng dụng ghi files quan trọng không có persistent mount, đây là lỗi thiết kế storage cần sửa trước khi triển khai.

## 5. Lab B — Named volume giữ file khi container ghi bị xóa

Đây là minh chứng trực tiếp cho tiêu đề bài: **xóa container cũ nhưng giữ volume và mount lại cho container mới**.

### 5.1. Tạo một named volume độc lập

Trên daemon lab đã xác minh tên chưa tồn tại:

```bash
docker volume create e2e06_named_data
docker volume inspect e2e06_named_data
```

Trên Linux với driver `local`, volume thường có `Mountpoint` ở filesystem do Docker quản lý. **Không cần truy cập trực tiếp mountpoint bằng host shell**, không đổi permissions hoặc tạo file trong `/var/lib/docker/volumes`. Dùng Docker API và containers làm giao diện truy cập.

### 5.2. Chạy container thứ nhất có mount volume

```bash
docker run -d \
  --name e2e06_writer \
  --mount type=volume,source=e2e06_named_data,target=/data \
  busybox:1.36.1 sh -c 'sleep 3600'

docker container inspect e2e06_writer \
  --format '{{json .Mounts}}'
```

Ở `.Mounts`, cần tìm `Type=volume`, `Name=e2e06_named_data`, `Destination=/data` và `RW=true` (nếu không yêu cầu read-only). File được tạo bên trong `/data` sẽ lưu **trên volume**, không phải trong writable layer ở path đó.

### 5.3. Ghi dữ liệu giả, kiểm tra từ đúng container

```bash
docker exec e2e06_writer sh -c '
  mkdir -p /data/archive
  printf "record-0001\n" > /data/archive/record.txt
  printf "writer-created-this-file\n" > /data/marker.txt
  cat /data/archive/record.txt
  cat /data/marker.txt
'
```

Marker phải xuất hiện. Có thể lấy thêm thời điểm/file metadata bằng `ls -l` trong container nếu cần, nhưng **không tự suy từ mtime** rằng nội dung đã được backup.

### 5.4. Xóa **chỉ container**, không xóa volume

```bash
docker stop e2e06_writer
docker rm e2e06_writer

# Volume còn sau khi container đã bị xóa:
docker volume inspect e2e06_named_data
```

Đây là ranh giới lifecycle quan trọng. `docker rm` xóa container/layer của writer; nó **không mặc nhiên xóa named volume** `e2e06_named_data`.

### 5.5. Đọc lại bằng một container khác, mount read-only

```bash
docker run --rm \
  --mount type=volume,source=e2e06_named_data,target=/data,readonly \
  busybox:1.36.1 sh -c '
    test -f /data/archive/record.txt
    test -f /data/marker.txt
    cat /data/archive/record.txt
    cat /data/marker.txt
  '
```

Kỳ vọng:

```text
record-0001
writer-created-this-file
```

Container reader được tạo mới và xóa tự động khi lệnh kết thúc vì `--rm`. Nó **chỉ đọc volume**, nên đây là minh chứng dữ liệu còn tồn tại sau khi writer bị xóa, không phải dữ liệu được writer mới tạo ra.

### 5.6. Kiểm thử tiếp tục ghi với container mới

```bash
docker run --rm \
  --mount type=volume,source=e2e06_named_data,target=/data \
  busybox:1.36.1 sh -c '
    printf "record-0002\n" >> /data/archive/record.txt
    cat /data/archive/record.txt
  '
```

Sau đó dùng một container **reader read-only mới** để kiểm tra:

```bash
docker run --rm \
  --mount type=volume,source=e2e06_named_data,target=/data,readonly \
  busybox:1.36.1 cat /data/archive/record.txt
```

Kỳ vọng có cả `record-0001` và `record-0002`. Đây là bài kiểm thử **persistence và continued write access**, không chỉ kiểm tra đọc lại một bản cũ.

### 5.7. Vì sao `--rm` không làm mất named volume ở đây?

Lệnh `docker run --rm ... --mount type=volume,source=e2e06_named_data,...` tạo container tạm rồi tự xóa container sau khi lệnh kết thúc. **Named volume được tham chiếu bằng tên không bị xóa chỉ vì container dùng `--rm`**. Điều này khác với anonymous volume được Docker tạo tự động và các flags xóa volume theo policy.

Khi cleanup, **không xóa** `e2e06_named_data` cho đến khi hoàn thành bài kiểm tra hoặc backup/restore. Các lệnh xóa named volume sẽ được nêu riêng ở phần cuối, kèm bước xác minh owner.

## 6. Lab C — Bind mount: file nằm ở host path, không ở layer

Named volume phù hợp khi Docker/volume driver quản lý filesystem state; **bind mount** phù hợp khi có một host directory cụ thể cần cung cấp cho container. Cả hai đều có thể giữ file sau `docker rm`, nhưng **quyền và trách nhiệm quản trị** khác nhau.

### 6.1. Giới hạn môi trường

Lab này dùng Linux/WSL2 với **Docker Engine local trên đúng host đang chạy shell**. Nếu Docker context trỏ tới remote daemon, hoặc bạn dùng Docker Desktop với file sharing/mapping khác Linux native, **không chạy nguyên ví dụ** mà chưa xác minh host source được chia sẻ như thế nào. Trên remote Docker Engine, bind source được giải quyết trên **daemon host**, không phải máy client.

Tạo thư mục mới ngay trong **một workspace lab do bạn sở hữu**:

```bash
mkdir -p ./e2e06_bind_source
HOST_BIND_DIR="$(pwd)/e2e06_bind_source"
printf 'host source is: %s\n' "$HOST_BIND_DIR"
ls -ld "$HOST_BIND_DIR"
```

Chỉ tiếp tục nếu thư mục là của bạn, không trỏ qua symlink vào dữ liệu thật và không chứa file cần bảo vệ. Mục đích của `--user "$(id -u):$(id -g)"` là chạy process với UID/GID của user trên Linux host **khi không có user namespace remapping gây lệch ID**. Trên rootless, NFS, Windows/Desktop hoặc ACL đặc biệt, cần kiểm tra mapping.

### 6.2. Mount host directory vào container

```bash
docker run -d \
  --name e2e06_bind_writer \
  --user "$(id -u):$(id -g)" \
  --mount "type=bind,source=$HOST_BIND_DIR,target=/data" \
  busybox:1.36.1 sh -c 'sleep 3600'

docker container inspect e2e06_bind_writer \
  --format '{{json .Mounts}}'
```

Trong `.Mounts`, tìm `Type=bind`, `Source=<host path>` và `Destination=/data`. Dù file được truy cập bằng container path `/data`, bytes thực nằm trên **source host path** đã cung cấp.

### 6.3. Ghi từ container, đọc từ host

```bash
docker exec e2e06_bind_writer sh -c '
  printf "bound-to-host-directory\n" > /data/source-marker.txt
  cat /data/source-marker.txt
'

# Trên host local:
cat "$HOST_BIND_DIR/source-marker.txt"
```

Kỳ vọng host đọc được `bound-to-host-directory`. Nếu container báo `permission denied`, đừng chuyển sang root/privileged ngay: xem UID/GID, owner/ACL của host source, SELinux labels, rootless namespace và file sharing backend.

### 6.4. Xóa container, kiểm tra host source và tạo mới

```bash
docker stop e2e06_bind_writer
docker rm e2e06_bind_writer

# Host file vẫn còn.
cat "$HOST_BIND_DIR/source-marker.txt"

# Một container reader hoàn toàn mới:
docker run --rm \
  --user "$(id -u):$(id -g)" \
  --mount "type=bind,source=$HOST_BIND_DIR,target=/data,readonly" \
  busybox:1.36.1 cat /data/source-marker.txt
```

Kỳ vọng hai lệnh đọc đều thành công. File tồn tại độc lập với container vì nó thuộc **host directory**. Mount read-only cho reader là một biện pháp hạn chế thao tác, không phải phép backup.

### 6.5. Không nên nhầm bind mount với một volume di động

Nếu tạo container mới **trên Docker host khác**, cùng `source=/some/path` có thể trỏ một directory khác hoặc không tồn tại. Một host path giống nhau **không đồng nghĩa** cùng backing storage. Trong Docker Swarm, task được reschedule sang worker khác **không tự chép** bind source từ node cũ sang node mới.

Nếu host source chứa database đang ghi, việc file còn sau `rm` không chứng minh DB có backup nhất quán. Bind mount cũng cần backup, quota, quyền file và kế hoạch khôi phục khi host mất disk.

### 6.6. Khi nào dùng bind mount?

Hợp lý cho:

- Local development: mount source code/config có kiểm soát.
- Host-managed directory có backup/permissions rõ, cần gắn vào container.
- Mount một **configuration file read-only**, không dùng cho dữ liệu app cần ghi.

Không phù hợp khi:

- Không xác minh được host source trên remote daemon.
- Triển khai nhiều nodes nhưng không có shared-storage strategy.
- Source chứa secrets/keys mà workload không cần.
- Chỉ muốn persistence mà không cần ràng buộc vào host path cụ thể; named volume thường đơn giản hơn.

## 7. Lab D — tmpfs cho dữ liệu tạm, không phải state cần phục hồi

### 7.1. Tạo container với tmpfs riêng

Trên Linux containers của daemon lab:

```bash
docker run -d \
  --name e2e06_tmpfs \
  --tmpfs /scratch:rw,size=16m,mode=1777 \
  busybox:1.36.1 sh -c 'sleep 3600'

docker exec e2e06_tmpfs sh -c '
  printf "temporary-secretless-data\n" > /scratch/temp.txt
  cat /scratch/temp.txt
'

docker container inspect e2e06_tmpfs \
  --format '{{json .HostConfig.Tmpfs}}'
```

Đây là file **giả, không nhạy cảm**. `mode=1777` minh họa sticky directory kiểu `/tmp` cho scratch files; không phải khuyến nghị mở `0777` trên database/volume/secrets.

### 7.2. Recreate container có tmpfs mới

```bash
docker stop e2e06_tmpfs
docker rm e2e06_tmpfs

docker run -d \
  --name e2e06_tmpfs_new \
  --tmpfs /scratch:rw,size=16m,mode=1777 \
  busybox:1.36.1 sh -c 'sleep 3600'

docker exec e2e06_tmpfs_new sh -c '
  if test -e /scratch/temp.txt; then
    echo "UNEXPECTED: inspect mounts/container identity"
  else
    echo "EXPECTED: tmpfs data did not survive recreation"
  fi
'
```

Nếu volume dữ liệu quan trọng bị gắn nhầm thành tmpfs, file có thể biến mất sau recreate/restart. **Dữ liệu tạm** cần bị mất theo yêu cầu bảo mật/hiệu năng; **dữ liệu nghiệp vụ** cần named volume hoặc backend bền vững.

### 7.3. Dọn đúng container thử nghiệm

```bash
docker stop e2e06_tmpfs_new
docker rm e2e06_tmpfs_new
```

Không có named volume nào được tạo bởi Lab D. Nó **không phải** cơ chế backup hay shared memory giữa containers khác nhau.

## 8. Named volume, anonymous volume và `VOLUME` trong Dockerfile

### 8.1. Vì sao ưu tiên named volume cho dữ liệu cần giữ?

Một named volume có tên ổn định, ví dụ `e2e06_named_data`. Sau khi container bị xóa, bạn có thể mount chính xác tên đó vào container mới và kiểm thử:

```bash
docker volume inspect e2e06_named_data
docker run --rm \
  --mount type=volume,source=e2e06_named_data,target=/data,readonly \
  busybox:1.36.1 ls -l /data
```

Một **anonymous volume** không có tên do người dùng gán; Docker tạo một tên ngẫu nhiên. Nó có thể còn sau khi container bị xóa (phụ thuộc cleanup flags), nhưng khó biết **volume nào cần gắn lại** và dễ tích tụ orphaned volumes. Nếu container mới tự tạo anonymous volume khác, data cũ có thể vẫn nằm ở volume orphan mà app không thấy.

### 8.2. `docker run --rm` có thể dọn anonymous volumes

Ví dụ phân tích:

```bash
# Một anonymous volume được Docker tự tạo; KHÔNG dùng cho dữ liệu nghiệp vụ.
docker run --rm \
  --mount type=volume,target=/data \
  busybox:1.36.1 sh -c 'echo scratch > /data/temporary.txt'
```

Docker có thể tự dọn anonymous volume được tạo cho container `--rm`. **Named volume** với `source=e2e06_named_data` vẫn giữ theo lifecycle volume. Vì vậy đừng kết luận “mọi volume đều giữ dữ liệu sau `--rm`”, hãy phân biệt **named vs anonymous** và cleanup semantics.

### 8.3. Dockerfile `VOLUME` không tự tạo một nơi lưu dữ liệu dùng chung

Một image có:

```dockerfile
VOLUME /var/lib/app
```

Khi tạo container và không cung cấp volume/bind source phù hợp, Docker có thể tạo **anonymous volume** cho path đó. Hệ quả là file có thể sống ngoài writable layer, nhưng container kế tiếp không mặc nhiên mount lại đúng anonymous volume cũ. `VOLUME` cũng có thể gây ngạc nhiên khi cần build/run với thay đổi ở directory ấy.

Đối với ứng dụng cần persistence có kiểm soát, hãy **chỉ định named volume/driver/source rõ trong deployment spec**, không phụ thuộc vào `VOLUME` của image để tạo cùng data source qua mọi lần recreate.

### 8.4. Volume mới có thể nhận nội dung từ image

Docker có hành vi **copy-up dữ liệu sẵn có trong image directory** vào một volume trống mới khi mount theo điều kiện hỗ trợ, trừ khi dùng `volume-nocopy`. Điều này tiện cho seed data nhưng có các rủi ro:

- Volume **đã tồn tại** không tự nhận file/permission mới sau image rebuild.
- Mount che dữ liệu gốc trong image khi container chạy.
- Initial seed khác **database migration/backup/restore**.
- Copy-up có thể khiến bạn nghĩ state trong volume là data mới được app tạo, trong khi nó đến từ image.

Không thiết kế persistence dựa vào “mỗi deploy Docker lại chép files mới vào volume”. Với database, có migration/versioning và provisioning riêng.

### 8.5. Mount che quyền và file trong image

Ví dụ:

```dockerfile
RUN mkdir -p /var/lib/app && chown 10001:10001 /var/lib/app
USER 10001:10001
```

Sau đó runtime bind-mount một host directory vào `/var/lib/app` có owner `root:root`/mode `0755`. Thư mục host **che** thư mục đã chown trong image, app UID 10001 có thể bị `permission denied` khi tạo file.

Khi lỗi xuất hiện sau recreate, kiểm tra **`docker inspect .Mounts`**, không chỉ Dockerfile `RUN chown`. Đừng chữa bằng `chmod -R 777` hoặc `--privileged`.

## 9. Quan sát đúng nguồn dữ liệu trước khi thay container

### 9.1. Ba lớp thông tin cần kết hợp

| Lớp | Công cụ quan sát | Câu hỏi |
| --- | --- | --- |
| Container | `docker container inspect` | User, image, writable layer, mounts, runtime flags |
| Docker volumes | `docker volume inspect` | Volume name, driver, mountpoint, labels, scope |
| Application | HTTP/DB/file read-write tests | Dữ liệu thực có đúng version và nội dung không? |

Một `.Mounts` hợp lệ chưa đủ chứng minh SQLite schema đúng hay backup đã được tạo. Ngược lại, ứng dụng có thể đọc file đúng nhưng file nằm trong writable layer sẽ mất khi recreate.

### 9.2. Lệnh inspect tập trung, hạn chế rò rỉ thông tin

```bash
# Với container thực tế đã xác định, thay CONTAINER_ID_OR_NAME:
docker container inspect CONTAINER_ID_OR_NAME \
  --format 'Image={{.Config.Image}} LocalImageID={{.Image}} User={{.Config.User}}'

docker container inspect CONTAINER_ID_OR_NAME \
  --format '{{json .Mounts}}'

docker container inspect CONTAINER_ID_OR_NAME \
  --format 'ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'

# Với named volume thực đã xác minh:
docker volume inspect VOLUME_NAME
```

Không tự đăng toàn bộ `docker inspect`/`docker compose config` vào ticket công khai: metadata có thể chứa internal host paths, environment và secret references. Với image tối giản không có `sh`, có thể inspect qua Docker API mà không cài debug tools vào container production.

### 9.3. Khẳng định durability bằng phép thử nào?

Một phép thử đạt cần:

1. Ghi **marker có giá trị biết trước** vào đúng path/mount.
2. Ghi nhận container ID cũ và volume/source identity.
3. Xóa **container cũ**, giữ named volume/host source.
4. Tạo **container mới** và mount cùng source.
5. Đọc lại marker nguyên vẹn.
6. Thử viết marker thứ hai bằng **user sẽ chạy thực tế**.
7. Re-check volume identity, error logs và security controls.

Nếu không dám thực hiện trên production vì dữ liệu thật, hãy làm trên lab/staging, giữ backup và **không sử dụng database production để minh họa phép xóa**.

## 10. Bài thực hành end-to-end: ứng dụng HTTP lưu ghi chú bằng SQLite

Các lab trước dùng file text để tách storage lifecycle. Bây giờ ta thực hành gần với ứng dụng thật hơn: **một API HTTP viết Python standard library**, dùng SQLite lưu ghi chú vào named volume, build từ Dockerfile, chạy non-root bằng Compose, rồi **xóa/recreate container mà vẫn đọc được records**.

### 10.1. Tại sao chọn SQLite?

SQLite được tích hợp trong Python standard library qua `sqlite3`; không cần cài package thêm. Nó phù hợp cho **bài thực hành một API process trên một Docker host**, có transaction, schema và database file thật. Tuy nhiên:

- **Không** dùng cấu hình demo này làm PostgreSQL/MySQL HA hoặc production service.
- SQLite cần filesystem locking/durability semantics phù hợp; không tự xem NFS/multi-host shared mounts an toàn.
- Không chạy nhiều API replicas ghi cùng file SQLite khi chưa thiết kế, kiểm thử concurrency và storage behavior.
- Backup SQLite khi ứng dụng còn ghi **phải dùng API backup/transaction-consistent snapshot** phù hợp, không chỉ `cp` file DB tùy ý.
- App demo **không có authentication, authorization, rate limiting hoặc TLS termination**; vì vậy host port sẽ chỉ bind **loopback `127.0.0.1`**.

Mục đích là quan sát **file-based business state survives container deletion**, không phải dựng dịch vụ internet-facing.

### 10.2. Sơ đồ lab

```mermaid
flowchart TD
  CLIENT["curl trên Docker host lab<br/>127.0.0.1:18086"] --> API["Compose service api<br/>image e2e06-notes:lab<br/>USER 10001:10001"]
  API --> DB[("SQLite /data/notes/notes.db")]
  V[("Named volume<br/>e2e06_notes_lab_data")] --- DB
  INIT["Compose init-data one-shot<br/>chỉ chuẩn bị /notes ownership"] --> V
  API -. "compose down: xóa container" .-> NEW["compose up --no-build:<br/>container mới"]
  NEW --> V
```

`init-data` là một **one-shot helper có quyền root trong container lab** để tạo đúng **một thư mục con** thuộc UID/GID 10001 trên **named volume mới**. `api` chạy **UID 10001**, root filesystem read-only, chỉ `/tmp` và `/data/notes` writable. Helper **không có host bind mounts, Docker socket hay privileged access**.

Không biến `init-data` thành startup script `chown -R` trên mọi volume production. Trong hệ thống thật, initialization/provisioning có owner, backup, rollback và driver-specific semantics.

### 10.3. Cấu trúc thư mục nguồn

Tạo một thư mục mới `e2e06-notes-app/` do bạn sở hữu:

```text
e2e06-notes-app/
├── app.py
├── Dockerfile
└── compose.yaml
```

Chỉ tạo ba file sau trong **môi trường của người học**. Worker không yêu cầu tạo files này trong repository module; nội dung Markdown là hướng dẫn tự thực hành.

### 10.4. Giao ước API

| Method | Path | Kỳ vọng |
| --- | --- | --- |
| `GET` | `/health/live` | 200 nếu HTTP process đang phục vụ |
| `GET` | `/health/ready` | 200 nếu có thể mở và query SQLite, 503 nếu chưa thể |
| `GET` | `/notes` | 200 với JSON array các ghi chú đã lưu |
| `POST` | `/notes` | 201, thêm ghi chú JSON `{"text":"..."}` vào SQLite |
| Khác | Path khác | 404 |

API giới hạn text tối đa 200 ký tự và request body tối đa 4096 bytes cho mục đích demo, sử dụng SQL parameter binding để không nối trực tiếp input vào câu lệnh SQL. Nó không xử lý authentication/pagination; chỉ chạy **loopback trên máy lab**.

## 11. Viết `app.py`: API và SQLite với dữ liệu nằm ngoài container layer

Tạo file `app.py` trong thư mục `e2e06-notes-app/`:

```python
import json
import os
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


DB_PATH = os.environ.get("DB_PATH", "/data/notes/notes.db")
PORT = int(os.environ.get("PORT", "8080"))


def connect():
    return sqlite3.connect(DB_PATH, timeout=5)


def initialize_database():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with closing(connect()) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/health/live":
            self.respond(200, {"status": "live"})
            return

        if path == "/health/ready":
            try:
                with closing(connect()) as conn:
                    conn.execute("SELECT 1").fetchone()
                self.respond(200, {"status": "ready"})
            except (sqlite3.Error, OSError):
                self.respond(503, {"status": "not-ready"})
            return

        if path == "/notes":
            try:
                with closing(connect()) as conn:
                    rows = conn.execute(
                        "SELECT id, text, created_at FROM notes ORDER BY id"
                    ).fetchall()
                items = [
                    {"id": row[0], "text": row[1], "created_at": row[2]}
                    for row in rows
                ]
                self.respond(200, {"notes": items})
            except (sqlite3.Error, OSError):
                self.respond(503, {"error": "database-unavailable"})
            return

        self.respond(404, {"error": "not-found"})

    def do_POST(self):
        if urlsplit(self.path).path != "/notes":
            self.respond(404, {"error": "not-found"})
            return

        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 1 <= size <= 4096:
                self.respond(413, {"error": "invalid-body-size"})
                return
            payload = json.loads(self.rfile.read(size).decode("utf-8"))
        except (ValueError, UnicodeError):
            self.respond(400, {"error": "invalid-json"})
            return

        if not isinstance(payload, dict):
            self.respond(400, {"error": "expected-object"})
            return

        value = payload.get("text")
        if not isinstance(value, str) or not 1 <= len(value.strip()) <= 200:
            self.respond(400, {"error": "text-required-max-200"})
            return

        try:
            with closing(connect()) as conn:
                with conn:
                    cursor = conn.execute(
                        "INSERT INTO notes(text) VALUES (?)",
                        (value.strip(),),
                    )
                    note_id = cursor.lastrowid
            self.respond(201, {"id": note_id, "text": value.strip()})
        except (sqlite3.Error, OSError):
            self.respond(503, {"error": "database-unavailable"})


if __name__ == "__main__":
    initialize_database()
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"HTTP listening on port {PORT}, DB={DB_PATH}", flush=True)
    server.serve_forever()
```

### 11.1. Phân tích những dòng quan trọng

1. **`DB_PATH`** được truyền khi container chạy. Image không chứa các ghi chú; database file sẽ được tạo trong `/data/notes`, path được mount từ named volume.
2. **`initialize_database`** chỉ tạo bảng khi chưa có; không xóa dữ liệu cũ. Đây là bootstrap demo, không thay hệ thống database migrations có versioning.
3. **`with closing(connect())`** đóng SQLite connection sau thao tác; `with conn` bảo đảm transaction INSERT được commit/rollback theo success/failure.
4. **`INSERT ... VALUES (?)`** dùng parameterized SQL, không ghép input user vào SQL.
5. **`GET /health/ready`** kiểm tra SQLite mở/query được; trong hệ thống thật phải kiểm tra sâu hơn (schema/data identity và quyền ghi) nếu cần.
6. **`ThreadingHTTPServer`** thích hợp minh họa HTTP với Python stdlib nhưng **không có TLS/auth/rate limiting**, không được quảng bá là production server.
7. Request body chỉ có dữ liệu giả; không gửi credentials hoặc thông tin người dùng thật tới API demo.

### 11.2. Dữ liệu có thực sự nằm ở volume?

Đường dẫn SQLite trong process là:

```text
/data/notes/notes.db
```

Compose sẽ mount named volume vào `/data`, nên `notes.db` được ghi vào **nội dung volume**. Nếu bạn quên mount `/data`, DB có thể vẫn được tạo trong container writable layer (nếu có quyền) và **mất khi recreate**. Vì vậy khi app chạy, cần inspect `.Mounts` để chứng minh `Destination=/data` có đúng source.

### 11.3. Khi nào SQLite báo lỗi?

`sqlite3.OperationalError: unable to open database file` có thể xuất hiện khi:

- `/data/notes` không tồn tại hoặc không writable đối với UID 10001.
- Named volume/bind source bị mount read-only.
- Disk/quota/inode hết, driver I/O error hoặc database bị hỏng.
- User namespace, ACL/SELinux/AppArmor trên host chặn truy cập.
- File locks/transactions bị tranh chấp hoặc filesystem không đáp ứng SQLite semantics.

**Không chữa bằng `chmod -R 777` hoặc cho app chạy root.** Trước hết xem `.Mounts`, UID/GID, owner/mode và logs để tìm đúng lớp lỗi.

## 12. Viết Dockerfile và Compose: non-root app, init job, named volume

### 12.1. Dockerfile của ứng dụng

Tạo file `Dockerfile` ở thư mục `e2e06-notes-app/`:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-alpine

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

USER 10001:10001
EXPOSE 8080

CMD ["python", "-u", "/app/app.py"]
```

Ý nghĩa:

- Image chỉ chứa **runtime và `app.py`**, không chứa business records; DB không được `COPY` vào image.
- `USER 10001:10001` bảo đảm process app **không chạy root**.
- `PYTHONDONTWRITEBYTECODE=1` tránh tạo `__pycache__` trong readonly rootfs; app không cần sửa code directory.
- `EXPOSE 8080` là metadata, **không tự publish port** ra host.
- `CMD` dùng exec form để signal/exit behavior đơn giản hơn shell form; đây là lab app, không có orchestrated graceful shutdown logic hoàn chỉnh.

Trong production cần pin base image theo digest, scan image, áp supply-chain verification, resource limits và có runtime compatibility tests. Ở đây dùng tag `python:3.13-alpine` cho **lab có thể học theo**; tag không bảo đảm bất biến qua thời gian.

### 12.2. Compose file hoàn chỉnh

Tạo `compose.yaml` trong cùng thư mục:

```yaml
name: e2e06_notes_lab

services:
  init-data:
    image: busybox:1.36.1
    user: "0:0"
    restart: "no"
    entrypoint: ["sh", "-ec"]
    command:
      - "mkdir -p /state/notes && chown 10001:10001 /state/notes && chmod 0700 /state/notes"
    volumes:
      - type: volume
        source: notes-data
        target: /state

  api:
    image: e2e06-notes:lab
    build:
      context: .
    user: "10001:10001"
    read_only: true
    tmpfs:
      - /tmp:rw,size=32m,mode=1777
    environment:
      PORT: "8080"
      DB_PATH: /data/notes/notes.db
    ports:
      - "127.0.0.1:18086:8080"
    volumes:
      - type: volume
        source: notes-data
        target: /data
    depends_on:
      init-data:
        condition: service_completed_successfully
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health/ready', timeout=2).read()"
      interval: 10s
      timeout: 3s
      retries: 5
      start_period: 5s

volumes:
  notes-data:
    name: e2e06_notes_lab_data
```

### 12.3. Tại sao có `init-data`?

Khi một named volume trống mới được tạo, **root directory của volume không luôn writable cho UID 10001**. Thay vì chạy toàn API bằng root hoặc `chmod 777`, helper `init-data`:

1. Chỉ mount đúng named volume **lab** vào `/state`.
2. Chỉ tạo **thư mục con `/state/notes`**.
3. Đặt owner của thư mục con là `10001:10001`.
4. Đặt mode **`0700`**, không mở quyền cho users khác.
5. Kết thúc với exit code 0; API chỉ start khi helper hoàn thành thành công.

**Không** dùng `chown -R` trên toàn volume hay host path. Nếu volume đã có dữ liệu thuộc workload khác hoặc storage plugin không hỗ trợ `chown`, dừng kiểm tra owner/backend thay vì cấp quyền quá rộng. `user: "0:0"` trong helper là **quyền giới hạn cho một bước provisioning trên volume lab**, không phải quyền mặc định của API.

### 12.4. Tại sao `depends_on: service_completed_successfully`?

Compose dạng `depends_on` dài với `condition: service_completed_successfully` giúp API đợi **one-shot init-data job** kết thúc thành công trước khi khởi động, với Compose plugin hỗ trợ điều kiện này.

Điều đó **không** có nghĩa:

- App tự động chờ DB service bên ngoài có sẵn mà chưa có retry/readiness.
- `init-data` được đảm bảo chạy lại trước **mọi lần process restart** nếu runtime chỉ restart container.
- Có transactional migration/fencing/replication database.
- Có thể scale API nhiều replicas ghi cùng SQLite file an toàn.

Trong production, provisioning nên là một công đoạn deploy/recovery rõ ràng, có version, audit và scope. Với một service thực cần migrations phức tạp, dùng migration tooling thay vì nhét mọi thay đổi schema/permissions vào entrypoint.

### 12.5. Named volume có tên explicit

```yaml
volumes:
  notes-data:
    name: e2e06_notes_lab_data
```

Khi có `name:` explicit, Compose sử dụng **tên volume đã cho** thay vì tự prefix theo project name. Điều này làm lab dễ theo dõi, nhưng cũng tạo **một tên tài nguyên có phạm vi daemon**: nếu một project khác đã dùng `e2e06_notes_lab_data`, có nguy cơ mount nhầm dữ liệu.

Vì vậy phải kiểm tra **volume chưa tồn tại trước lần đầu thực hành**. Với production, nên quản lý volume name/owner qua IaC, labels, environment isolation và backups; không tùy tiện đổi volume name khi đang deploy.

### 12.6. Những bảo vệ có trong ví dụ, và giới hạn

| Cơ chế | Có trong lab | Giới hạn |
| --- | --- | --- |
| App chạy UID/GID 10001 | Có | Không tự cấp quyền trên volume nếu init chưa chạy |
| Root filesystem read-only | Có | `/data` và tmpfs có mount writable riêng |
| `tmpfs /tmp` | Có | File trong tmpfs không persist |
| Port loopback 127.0.0.1 | Có | Không thay TLS/auth nếu expose ra network |
| Healthcheck query SQLite | Có | Chưa kiểm schema/data identity và quyền ghi |
| Named volume | Có | Không tự bảo vệ khỏi mất host/volume deletion |
| API dùng prepared SQL | Có | Không thay toàn bộ input validation/auth/rate limits |
| Database migration có version | Chưa | `CREATE TABLE IF NOT EXISTS` chỉ là bootstrap demo |
| Backup/restore tự động | Chưa | Sẽ thực hành cold backup/restore riêng |
| Scale/HA | Không | SQLite demo một process, single-node |

Không mặc định đem nguyên file Compose demo lên internet hoặc production. Bài tập mô tả **storage lifecycle**, không phải triển khai một hệ thống đa người dùng hoàn chỉnh.

## 13. Khởi chạy lần đầu và xác minh dữ liệu được ghi vào volume

### 13.1. Preflight trước build

Trong thư mục `e2e06-notes-app/` có đúng `app.py`, `Dockerfile`, `compose.yaml` vừa tạo:

```bash
docker context show
docker compose version
docker volume ls --filter name=e2e06_notes_lab_data
docker ps -a --filter label=com.docker.compose.project=e2e06_notes_lab
docker image ls e2e06-notes
docker compose -p e2e06_notes_lab -f compose.yaml config --services
```

Nếu project/volume/image cùng tên thuộc người khác, **không tiếp tục**. Chọn prefix mới và chỉnh tất cả tài nguyên tương ứng. Nếu port host 18086 đã được sử dụng, đổi sang một **loopback port** chưa chiếm; không bind `0.0.0.0` để “cho tiện”.

Lệnh `docker compose config` đầy đủ có thể lộ environment/host paths trong dự án thật; ở lab này không có secrets, nhưng thói quen vận hành nên giới hạn output được chia sẻ.

### 13.2. Build một lần trong lab

```bash
docker compose -p e2e06_notes_lab -f compose.yaml build api
docker image inspect e2e06-notes:lab \
  --format 'ImageID={{.Id}}'
```

Ghi lại **local image ID** để so sánh trước/sau container recreation. Trong lab chưa push registry nên đây không phải manifest digest để dùng cho production promotion. Chỉ build một lần, trừ khi bạn **cố ý tạo một release mới**.

### 13.3. Start API từ image đã build

```bash
docker compose -p e2e06_notes_lab -f compose.yaml up -d --no-build

docker compose -p e2e06_notes_lab -f compose.yaml ps -a
docker compose -p e2e06_notes_lab -f compose.yaml logs --tail 80
```

Kỳ vọng:

- `init-data` chạy one-shot rồi **exited (0)**.
- `api` đang running, sau khi kiểm tra SQLite thì health status trở thành `healthy` nếu nền tảng hỗ trợ và probe thành công.
- Named volume `e2e06_notes_lab_data` được tạo và gắn vào `/data`.

Nếu Compose plugin/Engine báo không hỗ trợ `condition: service_completed_successfully` hoặc cú pháp mount/healthcheck, **dừng và xác minh phiên bản**. Không xóa điều kiện init rồi mặc kệ `api` chạy với volume chưa được chuẩn bị.

### 13.4. Xác minh mount và user của container

```bash
docker compose -p e2e06_notes_lab -f compose.yaml exec api id

docker compose -p e2e06_notes_lab -f compose.yaml exec api \
  sh -c 'ls -ld /data /data/notes; ls -l /data/notes'

docker volume inspect e2e06_notes_lab_data
```

Để xem mount trực tiếp từ Docker API:

```bash
# POSIX shell:
API_ID="$(docker compose -p e2e06_notes_lab -f compose.yaml ps -q api)"
docker container inspect "$API_ID" --format '{{json .Mounts}}'
docker container inspect "$API_ID" \
  --format 'User={{.Config.User}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'
```

Kỳ vọng volume entry có `Destination=/data`, `Name=e2e06_notes_lab_data`, `RW=true`. API user phải là `10001:10001`, root filesystem chỉ đọc. Nếu mount target hoặc owner khác dự kiến, **không tiếp tục gửi API writes** trước khi xác minh.

### 13.5. Kiểm tra API và ghi ghi chú đầu tiên

Từ **Docker host lab**, dùng `curl`:

```bash
curl -fsS http://127.0.0.1:18086/health/live
curl -fsS http://127.0.0.1:18086/health/ready
curl -fsS http://127.0.0.1:18086/notes

curl -fsS \
  -X POST \
  -H 'Content-Type: application/json' \
  -d '{"text":"ghi-chu-truoc-khi-xoa-container"}' \
  http://127.0.0.1:18086/notes

curl -fsS http://127.0.0.1:18086/notes
```

`POST` trả HTTP 201 và JSON có `id`/`text`. `GET /notes` sau đó phải chứa `ghi-chu-truoc-khi-xoa-container`. Chuỗi thử nghiệm **không chứa dữ liệu thật**. Nếu `curl -f` trả lỗi, kiểm `docker compose logs`, `.Mounts`, owner và healthcheck, không tự chuyển API sang root.

### 13.6. Ghi lại container ID để chứng minh việc tạo lại

```bash
OLD_API_ID="$(docker compose -p e2e06_notes_lab -f compose.yaml ps -q api)"
printf 'Old container ID: %s\n' "$OLD_API_ID"

docker image inspect e2e06-notes:lab --format 'ImageID={{.Id}}'
```

Ở bước kế tiếp, **container ID phải đổi**, trong khi **image ID không đổi** vì không build lại; dữ liệu SQLite vẫn đọc được do gắn lại **cùng named volume**.

## 14. Phép thử quyết định — `docker compose down` rồi `up --no-build`

### 14.1. Ghi nhận trạng thái trước khi xóa

Trước khi xóa container lab, xác minh ghi chú đã lưu:

```bash
curl -fsS http://127.0.0.1:18086/notes

docker compose -p e2e06_notes_lab -f compose.yaml ps -a
docker volume inspect e2e06_notes_lab_data

OLD_API_ID="$(docker compose -p e2e06_notes_lab -f compose.yaml ps -q api)"
printf 'Before container ID: %s\n' "$OLD_API_ID"
docker image inspect e2e06-notes:lab --format 'ImageID={{.Id}}'
```

**Điều kiện trước khi tiếp tục:** Ghi chú có text `ghi-chu-truoc-khi-xoa-container`, volume đúng tên và API đang mount volume tại `/data`. Nếu không đủ evidence, dừng lab và chẩn đoán trước.

### 14.2. Xóa các containers của Compose project, giữ volume

```bash
# Chỉ trên project e2e06_notes_lab do bạn tạo:
docker compose -p e2e06_notes_lab -f compose.yaml down
```

`docker compose down` thường dừng và xóa containers/networks của project; **named volume không bị xóa** khi không dùng `-v`/`--volumes`. Lệnh có side effects nên chỉ chạy trên lab project có owner rõ ràng. Không thêm `-v`, không chạy `docker volume prune`.

Quan sát:

```bash
docker compose -p e2e06_notes_lab -f compose.yaml ps -a
docker volume inspect e2e06_notes_lab_data
docker image inspect e2e06-notes:lab --format 'ImageID={{.Id}}'
```

Kỳ vọng các containers project không còn, nhưng **volume vẫn tồn tại**. Image local cũng vẫn có thể tồn tại; `down` không biến dữ liệu volume thành image layer.

### 14.3. Tạo containers mới từ **cùng image**, không rebuild

```bash
docker compose -p e2e06_notes_lab -f compose.yaml up -d --no-build

docker compose -p e2e06_notes_lab -f compose.yaml ps -a
docker compose -p e2e06_notes_lab -f compose.yaml logs --tail 80
```

Vì Compose spec vẫn có job `init-data`, nó có thể chạy lại để bảo đảm thư mục `/state/notes` tồn tại với owner dự kiến. Job **không xóa hoặc khởi tạo lại DB file**, vì chỉ dùng `mkdir -p`, `chown` và `chmod` trên **đúng directory con**. `api` sẽ mở `/data/notes/notes.db` đã tồn tại; `CREATE TABLE IF NOT EXISTS` **không xóa records cũ**.

### 14.4. Chứng minh **container mới** đang dùng **volume cũ**

```bash
NEW_API_ID="$(docker compose -p e2e06_notes_lab -f compose.yaml ps -q api)"
printf 'Old container ID: %s\n' "$OLD_API_ID"
printf 'New container ID: %s\n' "$NEW_API_ID"

test "$OLD_API_ID" != "$NEW_API_ID" \
  && echo "PASS: a new container was created"

docker container inspect "$NEW_API_ID" \
  --format '{{json .Mounts}}'

docker volume inspect e2e06_notes_lab_data
docker image inspect e2e06-notes:lab --format 'ImageID={{.Id}}'
```

Nếu biến `OLD_API_ID` không còn vì bạn dùng terminal mới, dùng ID đã ghi trước đó trong release notes. **Đừng** gán một giá trị giả rồi tuyên bố hai containers khác nhau. Quan sát `.Mounts.Name=e2e06_notes_lab_data` và `Destination=/data` là bằng chứng data source đúng.

### 14.5. Đọc lại record từ SQLite qua HTTP

```bash
curl -fsS http://127.0.0.1:18086/health/ready
curl -fsS http://127.0.0.1:18086/notes
```

Kỳ vọng `/notes` vẫn chứa text:

```text
ghi-chu-truoc-khi-xoa-container
```

Nếu API đã trở lại `healthy` nhưng `/notes` rỗng, cần kiểm `.Mounts`, volume name, project name và ứng dụng có thực sự dùng `DB_PATH=/data/notes/notes.db` không. **Không mặc định records đã bị mất vĩnh viễn** trước khi kiểm tra volume/host cũ.

### 14.6. Kiểm tra khả năng ghi **sau** recreate

```bash
curl -fsS \
  -X POST \
  -H 'Content-Type: application/json' \
  -d '{"text":"ghi-chu-sau-khi-tao-container-moi"}' \
  http://127.0.0.1:18086/notes

curl -fsS http://127.0.0.1:18086/notes
```

Kỳ vọng danh sách chứa **cả hai** ghi chú trước/sau. Đây là kiểm chứng mạnh hơn chỉ có file `.db` tồn tại: SQLite **đọc được data cũ và commit được transaction mới** bằng non-root process.

### 14.7. Kết luận bài thực hành tổng hợp

| Bằng chứng | Kỳ vọng |
| --- | --- |
| `OLD_API_ID` và `NEW_API_ID` | Khác nhau |
| Image `e2e06-notes:lab` ID | Giống nhau (không rebuild) |
| Volume `e2e06_notes_lab_data` | Cùng một named volume, không bị xóa |
| `.Mounts.Destination` | `/data` |
| `.Mounts.RW` | `true` cho volume |
| Runtime UID/GID | `10001:10001` |
| Readonly rootfs | `true` |
| `GET /notes` sau recreate | Chứa ghi chú cũ |
| `POST /notes` sau recreate | Thành công, thêm ghi chú mới |
| API network exposure | Chỉ publish host loopback 127.0.0.1:18086 |

Không gọi đây là bài chứng minh zero data loss khi mất disk/host, vì **chưa có backup/replication**. Nó chứng minh dữ liệu bền vững **qua container deletion và recreation trên cùng Docker daemon với đúng volume**.

## 15. Điều gì xảy ra khi image thay đổi?

### 15.1. Image, container và volume có lifecycle độc lập

Giả sử API release `v1` và `v2` đều mount cùng named volume:

```text
Release v1 image   ──> Container 1 ──> /data → volume X
                              (docker rm)
Release v2 image   ──> Container 2 ──> /data → volume X
```

**Code và dependencies** có thể đổi giữa hai releases, nhưng **SQLite DB trong volume X không tự bị xóa** chỉ vì image mới được pull/build. Đây là cơ sở cho image rollout/rollback có dữ liệu.

### 15.2. Không phải mọi image update đều có thể đọc data cũ

Thay image có thể kéo theo:

- Schema migration từ version 1 sang 2.
- Đổi user UID/GID, quyền volume không còn phù hợp.
- Đổi đường dẫn ứng dụng từ `/data/notes/notes.db` sang `/app/data.sqlite`.
- Đổi SQLite/library/runtime version hoặc database file format expectations.
- Thay đổi cách xử lý transactions, storage locks, cache directory.
- Thay đổi Compose project/volume name ngoài ý muốn.

Vì vậy:

1. Xác định **image digest/release identity** mới.
2. Giữ **volume source** đúng và ghi lại identity.
3. Dùng migrations có version/compatibility và backup trước khi thay state.
4. Kiểm business read/write sau rollout.
5. Có rollback/restore plan; **rollback image không tự rollback SQLite DB file**.

### 15.3. Vì sao không dùng `docker commit` để lưu state?

`docker commit` tạo image từ thay đổi filesystem của container trong phạm vi cơ chế được hỗ trợ, nhưng **không sao chép dữ liệu từ mounted volumes** vào image theo semantics thông thường. Nó không tạo backup transaction-consistent cho DB file trên named volume. Đóng gói user data vào image cũng làm mờ boundaries code/data, tăng size, leak PII/secrets và khó rollback.

Nếu muốn đưa cùng release image qua nhiều môi trường, hãy dùng **registry repo@digest** đã test/duyệt; để volume/DB data và environment config đi qua các workflow riêng.

### 15.4. `docker export` và `docker cp` không phải chiến lược DR mặc định

`docker export` xuất container filesystem, không dùng làm công cụ backup volume. `docker cp` có thể sao chép file theo path từ/đến container, nhưng với DB đang hoạt động **copy file đơn lẻ không bảo đảm transaction consistency**.

Để backup data volumes cần công cụ hỗ trợ backend và ứng dụng; dữ liệu của một SQLite/PostgreSQL database phải được backup/restore theo contract của database, không dựa trên file copy nóng tùy tiện.

## 16. Những lệnh xóa dữ liệu phải được phân biệt rõ

### 16.1. Xóa container không phải xóa volume

| Lệnh | Phạm vi xóa chủ yếu | Cảnh báo |
| --- | --- | --- |
| `docker stop NAME` | Dừng process, không xóa container | Có thể ảnh hưởng transaction đang chạy |
| `docker rm NAME` | Xóa container đã dừng | Không tự xóa named volume |
| `docker rm -v NAME` | Xóa container + anonymous volumes gắn với nó trong các điều kiện phù hợp | Named volumes được quản lý riêng |
| `docker run --rm ...` | Xóa container tự động khi kết thúc | Anonymous volumes do container tạo có thể được dọn; named volumes giữ |
| `docker compose down` | Dừng/xóa project containers và networks | Named volumes giữ lại nếu không chỉ định `-v` |
| `docker compose down -v` | Xóa cả volumes thuộc phạm vi Compose theo semantics | **Nguy cơ mất dữ liệu**, không thực hành trên app có data |
| `docker volume rm NAME` | Xóa đúng named volume nếu không bị sử dụng và thao tác hợp lệ | **Data destructive** |
| `docker volume prune` | Xóa volumes không được sử dụng theo CLI options/version | “Không được sử dụng” không có nghĩa “không cần giữ” |
| `docker system prune --volumes` | Dọn tài nguyên Engine rộng, có thể gồm volumes theo options | **Không dùng để cleanup một bài lab** |

Các commands có thể có những option và phạm vi khác nhau theo CLI/Engine version. Đọc `--help` và kiểm volume names/owner trước thao tác thật. Bài chỉ minh họa **xóa đúng lab containers**, không đề nghị xóa dữ liệu production.

### 16.2. Đặc biệt: `docker compose down -v`

Khi Compose file khai báo:

```yaml
volumes:
  notes-data:
    name: e2e06_notes_lab_data
```

`docker compose down -v` có thể xóa **named volume được định nghĩa trong Compose model** dù đó là nơi chứa SQLite records. **Không chạy dòng này trong bài demo đang cần giữ dữ liệu**:

```bash
# ANTI-PATTERN cho dữ liệu muốn giữ:
# docker compose -p e2e06_notes_lab -f compose.yaml down -v
```

Đối với volumes khai báo `external: true`, Compose có lifecycle không do project quản lý; các thao tác `down -v` không được mặc định coi có quyền xóa chúng. Nhưng **external volume cũng không tự backup** và vẫn có thể bị xóa bằng Docker/storage API nếu operator có đủ quyền.

### 16.3. Khi Docker daemon đổi host hoặc node

Nếu Docker context mới trỏ sang Engine khác, cả hai đều có thể tồn tại volume name `e2e06_notes_lab_data` với datasets khác nhau. Local volume chỉ ở host cũ; Compose `up` trên host mới có thể tạo **một volume mới rỗng**.

Điều này không mâu thuẫn Lab E: chúng ta đã kiểm chứng persistence **trên cùng Docker daemon**. Chuyển dữ liệu giữa hosts cần backup/restore, network storage hoặc database replication được thiết kế; Swarm task rescheduling **không tự chép** local volume.

## 17. Lab backup — Tạo cold backup SQLite từ named volume đã ngừng ghi

**Giữ dữ liệu qua container recreation không phải backup**. Để kiểm chứng khả năng phục hồi, ta tạo một bản sao dữ liệu ở **thư mục host lab riêng** khi API đã dừng, sau đó restore vào **một named volume lab mới**. Không thực hiện backup này khi database production còn ghi.

### 17.1. Những giới hạn quan trọng trước khi làm

- Chỉ dùng **SQLite database demo** và volume `e2e06_notes_lab_data` do bạn vừa tạo.
- **Không** dùng `tar` trực tiếp trên production database đang hoạt động; PostgreSQL/MySQL/SQLite cần công cụ backup nhất quán theo application contract.
- Lab chọn **cold backup sau khi API ngừng** để giảm rủi ro transaction inconsistency. Trên production, còn cần graceful shutdown/quiesce writes, database recovery logs/snapshots và policy backup riêng.
- `backup` nên đặt ở **failure domain khác** với source trong production. Ở lab, backup thư mục host chỉ minh họa thao tác, **không chứng minh DR** nếu host hỏng.
- Với Docker Desktop/remote daemon, bind source có cơ chế file-sharing khác; ví dụ bên dưới dành cho local Linux/WSL daemon đã được cấp quyền.
- Tên volume `e2e06_restore_data` và thư mục `e2e06-backup` cần **chưa tồn tại** hoặc bạn đã xác nhận chúng do chính bạn tạo và không chứa dữ liệu thật.

### 17.2. Ghi nhận dữ liệu và dừng API

Trước backup:

```bash
curl -fsS http://127.0.0.1:18086/notes

# Ngừng đúng API thuộc project lab trước khi tạo cold backup.
docker compose -p e2e06_notes_lab -f compose.yaml stop api

docker compose -p e2e06_notes_lab -f compose.yaml ps -a
docker volume inspect e2e06_notes_lab_data
```

**Quan trọng:** Docker stop gửi tín hiệu tới process và chờ theo timeout rồi có thể buộc dừng; lab server chưa có graceful shutdown đầy đủ. Với database thật, phải có quy trình **quiesce/checkpoint/consistent backup** thích hợp. Một file SQLite journal chưa được replay sau crash có thể yêu cầu recovery trước khi xác nhận bản backup. Không đánh đồng “container đã stop” với “mọi database đã backup nhất quán” trong mọi hoàn cảnh.

### 17.3. Chuẩn bị thư mục backup riêng

Trong thư mục workspace lab, không phải `/var/lib/docker`:

```bash
mkdir -p ./e2e06-backup
chmod 0700 ./e2e06-backup
BACKUP_DIR="$(pwd)/e2e06-backup"
ls -ld "$BACKUP_DIR"
```

Nếu đã có file `notes-cold.tar.gz` thuộc người khác, **không ghi đè**; chọn tên backup mới. File backup là dữ liệu ứng dụng, dù ví dụ chỉ có dummy data vẫn nên quản lý owner/mode cẩn thận.

### 17.4. Tạo archive từ volume, không mở daemon data-root

```bash
docker run --rm \
  --mount type=volume,source=e2e06_notes_lab_data,target=/source,readonly \
  --mount "type=bind,source=$BACKUP_DIR,target=/backup" \
  busybox:1.36.1 sh -c '
    cd /source
    tar -czf /backup/notes-cold.tar.gz notes
  '
```

Lưu ý:

- Source volume được **mount read-only** vào helper container.
- Tại thời điểm copy, API writer đã dừng theo lab; không có một writer khác được phép ghi volume.
- Archive chứa directory `notes/`, bao gồm SQLite database và metadata/files liên quan.
- Bind mount `/backup` ghi file vào **thư mục lab trên local host**. Với rootless/userns, owner/permissions host có thể khác; kiểm tra thay vì thêm `--privileged`.
- Không tạo hoặc sửa file trực tiếp dưới `/var/lib/docker/volumes` vì đó là data-root nội bộ của Engine.

Kiểm tra trên host:

```bash
ls -l "$BACKUP_DIR/notes-cold.tar.gz"
tar -tzf "$BACKUP_DIR/notes-cold.tar.gz"
```

Archive listing xác nhận file có cấu trúc dự kiến, nhưng **không đủ** chứng minh SQLite dữ liệu có thể đọc được hay backup nhất quán. Cần restore test.

### 17.5. Cho ứng dụng lab hoạt động lại

```bash
docker compose -p e2e06_notes_lab -f compose.yaml start api
curl -fsS http://127.0.0.1:18086/health/ready
curl -fsS http://127.0.0.1:18086/notes
```

Nếu không thể start vì Compose/plugin state đã thay đổi, kiểm `ps -a`/logs và đưa service trở lại theo đúng deployment spec; không xóa volume gốc. Bản backup sẽ chỉ chứa dữ liệu **tới thời điểm tạo archive**, không tự đồng bộ các writes xảy ra sau đó.

## 18. Lab restore — Phục hồi vào một named volume khác và kiểm tra nội dung

Một backup chưa được restore thử **chưa đủ** để coi là có recovery plan. Bài này phục hồi vào volume mới để **không ghi đè database gốc**.

### 18.1. Preflight target restore

```bash
docker context show
docker volume ls --filter name=e2e06_restore_data
ls -l "$BACKUP_DIR/notes-cold.tar.gz"
```

Nếu `e2e06_restore_data` đã tồn tại, **không dùng lại hay xóa nó** khi chưa xác minh ownership. Chọn một tên hoàn toàn mới cho restore test. Khi thử file archive từ nguồn khác, phải có kiểm tra checksum/signature, cấu trúc file, path traversal và trust policy; bài này chỉ dùng **archive do chính lab tạo**.

### 18.2. Tạo target named volume

```bash
docker volume create e2e06_restore_data
docker volume inspect e2e06_restore_data
```

Volume này có lifecycle riêng với `e2e06_notes_lab_data`, không bị Compose API mount. Việc tạo target riêng cho phép **đối chiếu backup** mà không thay đổi volume source gốc.

### 18.3. Restore archive đúng một directory lab

```bash
docker run --rm \
  --mount type=volume,source=e2e06_restore_data,target=/restore \
  --mount "type=bind,source=$BACKUP_DIR,target=/backup,readonly" \
  busybox:1.36.1 sh -ec '
    test ! -e /restore/notes
    tar -xzf /backup/notes-cold.tar.gz -C /restore
    chown -R 10001:10001 /restore/notes
    chmod 0700 /restore/notes
    ls -ld /restore/notes
    ls -l /restore/notes
  '
```

Tại đây `chown -R` **chỉ tác động `/restore/notes` trong volume restore mới, chỉ chứa dummy data của lab**. Đây không phải một runbook cho database production: không chạy `chown -R` trên Docker data-root, shared NFS hoặc một volume chưa xác minh nội dung/owner. Một storage plugin/rootless setup có thể không cho thay ownership; phải xem backend semantics nếu bị từ chối.

### 18.4. Kiểm tra SQLite qua một container reader non-root

Không cần tạo API thứ hai hoặc mở host port:

```bash
docker run --rm \
  --user 10001:10001 \
  --mount type=volume,source=e2e06_restore_data,target=/restore,readonly \
  python:3.13-alpine \
  python -c '
import sqlite3
conn = sqlite3.connect(
    "file:/restore/notes/notes.db?mode=ro", uri=True
)
rows = conn.execute(
    "SELECT id, text, created_at FROM notes ORDER BY id"
).fetchall()
print(rows)
conn.close()
'
```

Kỳ vọng thấy các ghi chú đã được tạo **trước thời điểm backup**. Nếu có thêm ghi chú sau thời điểm backup, nó **không phải** có mặt trong bản restore đó; đây là minh họa **recovery point**.

Điểm quan trọng:

- Chỉ mount `e2e06_restore_data` **read-only** cho reader, để phép kiểm không vô tình thay dữ liệu.
- User 10001 đọc được directory/files đã phục hồi nếu ownership đúng.
- `mode=ro` của SQLite yêu cầu không ghi database file; đây chỉ là test read, **không thay thế integrity check** hoặc business verification.
- Với backup thật, cần xem `PRAGMA integrity_check`, application invariants, metadata/schema và restore vào môi trường cô lập theo policy.

### 18.5. Không đánh đồng một file archive với một backup strategy

Thí nghiệm đã chứng minh:

1. Data trong named volume có thể được **xuất ra một archive** trong điều kiện đã kiểm soát writes.
2. Archive có thể **import vào một volume khác**.
3. Container reader mới đọc được DB đã restore.

Nó **không** chứng minh backup tự động, encryption, off-site redundancy, RPO/RTO, retention, PITR, khả năng recover sau host failure hoặc dữ liệu vẫn consistent nếu copy khi SQLite/DB còn live. Các yêu cầu đó cần thiết kế hệ thống riêng.

## 19. Từ bài lab đến một chiến lược dữ liệu bền vững trong vận hành

### 19.1. Dữ liệu bền vững có nhiều cấp bảo đảm

| Mức độ | Phép thử | Công nghệ/điều kiện |
| --- | --- | --- |
| **Qua restart process** | `docker stop` rồi `start`, app đọc lại records | Container và writable layer có thể vẫn tồn tại |
| **Qua container recreation** | `docker rm`, container mới mount cùng source | Named volume/bind mount đúng daemon/backend |
| **Qua image update** | Deploy image mới, data vẫn đúng | Tách image và volume; schema/UID path compatibility |
| **Qua Docker host failure** | Restore/reattach trên host khác | Backup/off-host shared or replicated storage |
| **Qua disk corruption hoặc operator deletion** | Restore từ bản đã kiểm chứng | Backup versioning, retention, integrity, immutable copies |
| **Qua zone/region failure** | DR site khôi phục dữ liệu/dịch vụ | Independent failure domains, replication/off-site backups |
| **Qua application/data bug** | PITR/replay/reconciliation | DB-aware backup + transaction/event log, audit |

Lab A/B/Compose đã chứng minh **cấp container recreation**. Lab backup/restore minh họa bước đầu của recovery, nhưng không tự đạt DR cấp host/zone. Một kiến trúc thật cần xác định **RPO/RTO** và loại lỗi cần chịu.

### 19.2. RPO và RTO giải thích khác biệt giữa “volume còn” và “dịch vụ phục hồi”

- **RPO (Recovery Point Objective)** là mức mất dữ liệu tối đa chấp nhận được, ví dụ 15 phút. Một backup mỗi đêm có thể mất gần 24 giờ dữ liệu nếu host hỏng ngay trước lần backup kế tiếp, không đáp ứng RPO 15 phút.
- **RTO (Recovery Time Objective)** là thời gian phục hồi mục tiêu, ví dụ 1 giờ. Có backup ở nơi xa nhưng restore mất 6 giờ thì không đáp ứng RTO 1 giờ.
- **Consistency** nói về transactions/commits/invariants được bảo toàn đến mức nào; không suy ra chỉ từ file size hoặc số dòng kết quả của một `ls`.
- **Availability** nói về tỷ lệ/thời điểm dịch vụ phục vụ được requests; named volume single-host vẫn có single point of failure.

**Data còn qua `docker rm` ≠ đã có backup ≠ có HA ≠ có disaster recovery.**

### 19.3. Vì sao không `tar` một database đang ghi một cách tùy tiện?

Một database đang thực hiện transactions có thể thay đổi nhiều files, journals hoặc WAL. Copy file tại nhiều thời điểm không nhất quán có thể tạo archive không restore được hoặc thiếu những commits đã xác nhận. Ví dụ:

```text
Database đang ghi:
  orders.db      đang thay đổi
  orders.db-wal  có transactions chưa checkpoint (khi dùng WAL mode)
  orders.db-shm  shared memory/index phụ trợ

Copy nóng từng file không có application consistency contract
      ≠ một snapshot transaction-consistent
```

Các lựa chọn đúng phụ thuộc DB:

- **SQLite:** Dùng **SQLite Online Backup API**, `VACUUM INTO` khi thích hợp, hoặc cold backup khi không còn writers theo điều kiện SQLite hỗ trợ; kiểm `PRAGMA integrity_check` khi restore.
- **PostgreSQL:** `pg_dump` cho logical backup; `pg_basebackup`/WAL archiving/PITR hoặc công cụ hỗ trợ physical backups theo phiên bản và policies.
- **MySQL/MariaDB:** Logical/physical backup tools phù hợp và thiết kế transaction/replication consistency theo engine.
- **Object storage:** Versioning/retention/replication và IAM, không cần đưa blob data vào container layer.

Không đưa một lệnh `tar -czf` ví dụ dành cho **lab đã dừng** thành hướng dẫn backup production mặc định.

### 19.4. Chỉ phục hồi bản dữ liệu cùng ứng dụng, đừng trộn schemas

Giả sử image `notes:v1` dùng schema 1. Image `notes:v2` nâng schema 2, tạo cột mới và ghi theo format khác. Sau rollback image về `v1`, named volume vẫn chứa schema 2. Bản code `v1` có thể không đọc được và không nên tự động drop cột mới.

Ứng dụng thực cần:

1. Migration files có version và tracking.
2. Compatibility matrix image/schema.
3. Backward-compatible **expand–migrate–contract** khi rolling/rollback.
4. Data backup hoặc PITR checkpoint trước breaking migrations.
5. Cơ chế xác minh dữ liệu sau rollout và rollback/forward-fix có owner.

Trong lab, `CREATE TABLE IF NOT EXISTS` chỉ để tránh xóa bảng khi app start lại. Nó không cung cấp migrations versioned.

### 19.5. Data và image là hai luồng quản trị độc lập

```mermaid
flowchart TD
  SOURCE["Source + Dockerfile"] --> CI["CI Build/Scan/Test"]
  CI --> IMAGE["Immutable image digest"]
  IMAGE --> RUN1["Container cũ"]
  IMAGE --> RUN2["Container thay thế"]
  RUN1 --> VOL[("Persistent volume / external DB")]
  RUN2 --> VOL
  VOL --> BACKUP["DB-aware backup / snapshots"]
  BACKUP --> RESTORE[("Restore volume/site khác")]
```

Khi promote cùng image từ staging sang production, **không chuyển staging volume sang production** trừ khi có quy trình dữ liệu riêng được cấp phép. Một image digest giống nhau có thể dùng cho nhiều environments, mỗi environment có dataset và secrets độc lập.

## 20. Docker Compose và Swarm: phạm vi của named volume là gì?

### 20.1. Compose single-host

`docker compose up` tạo containers trên **Docker daemon/context hiện tại**; named volumes với driver `local` được quản lý tại daemon đó. `down`/`up` trên cùng host và **cùng volume identity** là bài lab thành công.

Một điểm dễ gây nhầm:

```yaml
volumes:
  data: {}
```

Với named volume Compose mặc định, tên thực thường có **project prefix** như `project_data`. Đổi `-p` hoặc top-level `name` có thể tạo volume mới; service thấy một directory trống và app bootstrap dữ liệu mới. Nếu muốn share một volume cụ thể có chủ đích giữa Compose projects, dùng `external`/explicit name đúng owner/policy, nhưng không xem sharing mặc định là an toàn.

### 20.2. Docker context remote

Khi Docker CLI trên laptop điều khiển remote Docker Engine:

- Named volume thuộc **remote daemon**.
- `docker volume inspect` qua context đó quan sát volume remote.
- Host path cho bind mount được giải quyết theo **daemon host**, không phải laptop.
- Tạo container mới trên local Engine sẽ không tự nhìn volume remote dù đặt cùng tên.

Một lỗi “dữ liệu mất sau deploy” có thể chỉ là **trỏ sai Docker context**. Trước khi sửa DB hoặc tạo volume mới, kiểm `docker context show`, container `.Mounts` và volume identity trên đúng daemon.

### 20.3. Docker Desktop và filesystem sharing

Docker Desktop cho Linux containers thường dùng Linux VM/backend; Windows/macOS host files được chia sẻ theo cơ chế platform-specific. `docker volume inspect` có thể chỉ ra mountpoint trong VM, không phải một host folder có thể thao tác trực tiếp từ Finder/Explorer.

Docker Desktop reset, xóa disk image, thay VM backend hoặc thay storage settings có thể ảnh hưởng volumes. **Named volume không tự là bản backup nằm ngoài VM**. Muốn bảo vệ data thật, cần export/database-aware backup tới nơi phù hợp; không chỉnh các files dưới VM disk image một cách thủ công.

### 20.4. Docker Swarm rescheduling không tự sao chép local volume

Trong Swarm, service task có thể chạy trên node A rồi được thay bằng task trên node B. Nếu mount:

```text
source=notes-data, driver=local, target=/data
```

thì local volume `notes-data` trên A và trên B là **hai resources node-local** nếu không được cấu hình backend shared. Node B có thể tạo volume mới rỗng và app SQLite khởi tạo DB khác. Manager Raft replication quản lý cluster state, **không copy files của application volume**.

Với stateful workloads multi-node, cần:

- Managed/replicated database và object storage bên ngoài tasks.
- Shared/cluster volume driver **có kiểm chứng attach, consistency, writer exclusivity và backup**.
- DB-native replication/failover/fencing nếu app cần transactional HA.
- Hoặc node placement constraint để tạm giới hạn task vào nơi có local data, **chấp nhận node outage** và có restore plan.

Không scale nhiều SQLite writers trên cùng shared file hoặc đặt nhiều PostgreSQL primaries lên cùng data directory rồi gọi đó là HA.

### 20.5. Backup của Swarm manager khác backup data ứng dụng

Raft managers giữ control-plane metadata như service definitions và cluster state. Các file trong volume ứng dụng trên workers không tự được lưu trong manager Raft. Khi phục hồi Swarm cluster, cần **restore data tier riêng** với DB/application consistency, registry image digests và secrets/configs tương ứng.

## 21. Tình huống lỗi thường gặp khi xóa và tạo lại container

### 21.1. Case A — `docker stop`/`start` thấy dữ liệu, `rm` rồi `run` thì mất

**Nguyên nhân:** App ghi vào writable layer. `stop/start` giữ container cũ; `rm/run` tạo layer mới. **Sửa:** Chọn volume/bind/external DB phù hợp trước khi deploy, ghi đúng data path, kiểm `.Mounts` và thử recreate trong staging.

### 21.2. Case B — Named volume tồn tại nhưng app không nhìn thấy file cũ

**Nguyên nhân có thể:** Container mới mount **tên volume khác**, project name thay, target path khác, Docker context chuyển host, hoặc app đổi `DB_PATH`. **Điều tra:** `docker volume ls/inspect`, `.Mounts`, `DB_PATH`, Compose effective config và container/daemon identity. **Không xóa volume cũ** trước khi biết dataset nào là source of truth.

### 21.3. Case C — Compose `down -v` xóa mất volume

**Nguyên nhân:** Lệnh có `--volumes` yêu cầu xóa data volumes trong phạm vi Compose theo semantics; không chỉ xóa containers. **Ứng phó:** Dừng các thao tác tạo/ghi dữ liệu mới lên cùng storage nếu có nguy cơ phục hồi, xác định backup/snapshots/volume driver recovery; không hứa có thể khôi phục dễ dàng từ Docker sau `volume rm`.

### 21.4. Case D — Dùng anonymous volume nhưng không biết tên

**Triệu chứng:** Mỗi container mới có một volume dài ngẫu nhiên; dữ liệu cũ có thể còn ở orphan volume. **Sửa:** Inventory mounts/volumes trên đúng daemon; chuyển sang **named volume rõ ràng** bằng migration/backup có kiểm soát. Tránh `volume prune` trước khi xác minh anonymous volumes không chứa business data.

### 21.5. Case E — `Permission denied` sau khi chuyển sang UID 10001

**Nguyên nhân:** Directory của named volume hoặc bind source thuộc root/UID khác, mode/ACL không cho ghi, hoặc user namespace/SELinux chặn. **Sửa:** Provision **đúng directory ứng dụng** cho UID/GID/ACL dự kiến; không đổi toàn service sang root, không `chmod -R 777`, không chown toàn daemon data-root.

### 21.6. Case F — `Read-only file system`

**Nguyên nhân:** App đang ghi vào readonly rootfs hoặc readonly bind mount thay vì writable volume/tmpfs. **Sửa:** Tách state vào `/data` được mount writable, config/secrets giữ read-only. Chỉnh đường dẫn app hoặc mount theo contract thay vì tắt hardening toàn bộ.

### 21.7. Case G — SQLite báo `database is locked`

**Nguyên nhân có thể:** Nhiều connections/transactions tranh chấp writer, app giữ transaction quá lâu, DB đang khôi phục journal hoặc backend filesystem không đáp ứng locking. **Sửa:** Xem query/transaction handling, timeout, WAL/locking contract, số replicas, storage driver. **Không scale nhiều API replicas ghi một SQLite file trên NFS** để “tăng throughput”.

### 21.8. Case H — API `healthy` nhưng ghi chú rỗng sau recreate

**Nguyên nhân:** Healthcheck chỉ kiểm process/query `SELECT 1`, không xác nhận đúng dataset. API có thể tạo DB mới ở volume khác. **Sửa:** Kiểm volume `Name/Source`, DB file identity, schema/generation/application markers, dữ liệu trước/sau. Với production, triển khai **dataset ID/readiness gate** tránh phục vụ database trống ngoài ý muốn.

### 21.9. Case I — Container mới dùng image khác, app không đọc được DB cũ

**Nguyên nhân:** App path, UID, DB driver hoặc schema migration thay đổi; rollback image không rollback DB. **Sửa:** Release-by-digest, compatibility matrix, expand–contract migrations, backup/PITR và business verification.

### 21.10. Case J — `docker volume inspect` trả `no such volume`

**Nguyên nhân có thể:** Lệnh đang hỏi **daemon khác**, tên volume thực bị prefix Compose, volume bị xóa, hoặc typo tên. **Điều tra:** `docker context show`, `docker compose config`, `docker volume ls` trên đúng host. Không mặc định Docker volume “đã mất” trước khi xác minh source/host identity.

### 21.11. Case K — Volume còn nhưng không thể backup bằng helper

**Triệu chứng:** `tar` trong helper trả `Permission denied` hoặc không ghi được archive vào bind source. **Nguyên nhân:** Source volume ACL, user namespace/rootless, backup host directory readonly, SELinux labels hoặc path trỏ sai daemon.

**Xử lý:** Kiểm `.Mounts`, permissions của volume và backup source, UID/GID, storage driver. Không mount Docker socket hoặc dùng `--privileged` để vượt qua backend policy. Với database thật, sử dụng backup tool và credentials được cấp đúng scope.

### 21.12. Case L — SQLite restore mở được file nhưng dữ liệu sai

**Nguyên nhân có thể:** Archive được tạo **trước** những writes mới, app đã dùng database khác, backup bị hỏng hoặc schema khác. **Xử lý:** Xác định backup timestamp/recovery point, source volume/dataset ID, `PRAGMA integrity_check`, application record IDs và last committed transaction. Không tự merge các file DB bằng `cp` khi có nhiều phiên bản diverged.

### 21.13. Case M — Named volume mới có files lạ trước khi app chạy

**Nguyên nhân có thể:** Docker copy-up dữ liệu seed từ image directory vào volume trống khi mount; hoặc volume name trùng một dataset cũ. **Xử lý:** Kiểm volume đã tồn tại chưa, `.Mounts.Name`, source image files và copy-up/nocopy behavior. Không giả định mọi file có trong volume đều do app đã ghi.

### 21.14. Case N — Có hai containers cùng ghi vào một DB directory

**Nguyên nhân:** Service scale lên nhiều replicas cùng mount một local/shared data directory. SQLite/PostgreSQL không được mặc định hỗ trợ kiểu multi-writer độc lập này. **Khắc phục:** Chọn kiến trúc database có concurrency/replication protocol rõ ràng, tách app stateless khỏi data tier. **Không** thay `replicas=1` thành 3 mà bỏ qua locking/leader election.

### 21.15. Case O — Docker Desktop reset làm volume biến mất

**Nguyên nhân:** Volume local nằm trong storage backend/VM của Desktop; reset hoặc xóa disk image có thể làm mất data. **Khắc phục:** Có backup ngoài failure domain, kiểm registry/image/config/data restore; không coi Docker Desktop volume là nơi lưu độc nhất cho business records.

### 21.16. Case P — Cùng source path trên hai Swarm nodes nhưng dữ liệu khác nhau

**Nguyên nhân:** Bind mount `/srv/app/data` trên node A/B thực sự là hai host directories độc lập; hoặc mỗi node có local volume cùng tên. **Khắc phục:** Kiểm node placement, backend storage identity, shared/replicated storage hoặc database-native replication; không giả định Swarm routing mesh đồng bộ filesystem.

### 21.17. Case Q — App tiếp tục được nhưng backup host path không còn

**Nguyên nhân:** Docker daemon được chuyển sang remote host, `--mount type=bind,source=...` giờ được giải quyết trên remote daemon; thư mục từ shell laptop không xuất hiện ở đó. **Khắc phục:** Chọn backup exporter/object storage hoặc chạy đúng backup tooling trên host đã được cấp quyền; không mount host `/` hay mở Docker daemon TCP API để làm shortcut.

### 21.18. Case R — Cleanup sai khiến file test hoặc backup bị xóa

**Nguyên nhân:** Dùng `docker system prune --volumes`, `docker volume prune` hoặc `rm -rf` với path không xác minh. **Phòng ngừa:** Scope resources bằng owner/labels/tên riêng, inventory trước xóa, chỉ dọn chính xác containers đã tạo và giữ các volumes/backups theo retention. Một data volume không được mount hiện tại vẫn có thể là **nguồn phục hồi quan trọng**.

## 22. Bảng chẩn đoán nhanh theo triệu chứng

| Hiện tượng | Tầng cần xem | Phép kiểm an toàn đầu tiên |
| --- | --- | --- |
| `stop/start` còn marker, `rm/run` mất | Container writable layer | Inspect `.Mounts` trước khi xóa |
| File có trong host nhưng container không thấy | Bind source/target | Inspect `Source`, `Destination`, daemon context |
| File ở volume cũ, container mới đọc directory trống | Volume name/project/backend | `docker volume inspect`, container `.Mounts` |
| Volume khác nhau giữa hai Docker hosts | Node-scoped `local` driver | Context, node, volume driver/backend |
| Anonymous volume rời rạc | Volume lifecycle | `docker volume ls` và anonymous mount name |
| `Permission denied` trong `/data` | UID/GID/ACL/LSM | `id`, owner/mode, `.Mounts.RW`, labels |
| `Read-only file system` | Rootfs/mount readonly | `ReadonlyRootfs`, mount `RW`, app path |
| App khởi động nhưng SQLite rỗng | Wrong DB path/source | `DB_PATH`, volume name, file presence |
| `sqlite3.OperationalError` | DB/permissions/storage | Logs, filesystem, SQLite error |
| Port 18086 không bind được | Host port collision/network | Port use/Compose ports, loopback setting |
| `init-data` fail | Volume preparation | `compose ps -a`/logs, UID/driver |
| API container unhealthy | Startup/app DB access | Healthcheck logs, `/health/ready`, DB path |
| `down` vẫn còn volume | Expected named-volume lifecycle | `docker volume inspect` |
| `down -v` làm biến mất volume | Destructive cleanup | Backups/snapshots, incident containment |
| Backup archive có nhưng restore thất bại | Consistency/archive/permissions | Archive listing, source timestamp, restore to new volume |
| Restore thấy records cũ nhưng thiếu records mới | Recovery point | Compare backup timestamp và writes timeline |
| Runtime image ID khác nhưng volume đúng | Image release change | Image digest, schema compatibility, new UID |
| Chuyển máy khác mất file | Host-local storage | Storage/DB replication hoặc restore strategy |
| Registry pull hoạt động nhưng DB không vào được | External DB/config/ACL | Endpoint, secret issuer, schema, mounts |
| `docker ps` Up nhưng request lỗi | App readiness/logic | Smoke test, DB read/write, metrics |

### 22.1. Decision tree điều tra

```mermaid
flowchart TD
  A["Sau recreate, dữ liệu thiếu hoặc ghi lỗi"] --> B{"Container mới mount đúng source?"}
  B -- "Không" --> C["Kiểm context, project, volume/bind<br/>name + Source/Destination"]
  B -- "Có" --> D{"Source có files/DB expected?"}
  D -- "Không" --> E["Volume mới/rỗng, sai backend,<br/>writable layer trước đây?"]
  D -- "Có" --> F{"Process UID/GID có quyền<br/>và mount writable?"}
  F -- "Không" --> G["Owner/ACL/LSM/rootless/readonly"]
  F -- "Có" --> H{"DB có schema + records<br/>và transaction integrity?"}
  H -- "Không" --> I["Migration/backup/restore<br/>dataset identity & consistency"]
  H -- "Có" --> J["Test app read + write + health,<br/>recreate again in staging"]
  C --> K["Sửa đúng lớp và kiểm rollback"]
  E --> K
  G --> K
  I --> K
```

### 22.2. Thu bằng chứng trước khi thay permissions hoặc dọn volume

```bash
docker context show
docker compose -p e2e06_notes_lab -f compose.yaml config --images
docker compose -p e2e06_notes_lab -f compose.yaml ps -a
docker compose -p e2e06_notes_lab -f compose.yaml logs --tail 100

docker volume inspect e2e06_notes_lab_data

API_ID="$(docker compose -p e2e06_notes_lab -f compose.yaml ps -q api)"
docker container inspect "$API_ID" --format '{{json .Mounts}}'
docker container inspect "$API_ID" \
  --format 'User={{.Config.User}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'
```

`API_ID` chỉ hợp lệ nếu API container đang tồn tại; lệnh inspect sẽ thất bại nếu `ps -q` rỗng. Đừng vội sửa lỗi bằng cách `docker compose down -v` rồi dựng lại: việc đó có thể **xóa mất chứng cứ và dữ liệu còn có thể phục hồi**.

## 23. Bảo mật khi thiết kế và vận hành persistent data

### 23.1. Image bất biến, runtime chỉ ghi vào các path cần thiết

Một thiết kế an toàn nên tránh để ứng dụng vừa có quyền ghi code/executable paths vừa có quyền điều khiển Docker daemon. Với app có trạng thái:

```text
/app                     code và binaries (read-only ở runtime)
/etc/myapp               config (read-only; phân quyền)
/run/secrets             secrets (read-only theo delivery mechanism)
/tmp                     scratch (tmpfs, size/mode phù hợp)
/data/notes              application state (writable named volume)
/var/run/docker.sock     không được mount vào app
```

Ví dụ Compose đã dùng `read_only: true`, app UID 10001 và chỉ một named volume writable. Mục tiêu là giới hạn **vị trí ứng dụng có thể tạo/sửa file**, không phải mở quyền ghi toàn filesystem.

### 23.2. Chọn UID/GID và ACL nhất quán

Với persistent volume, khi app đổi UID giữa releases, dữ liệu cũ có thể bị từ chối. Các lựa chọn có thể gồm:

- Giữ UID/GID runtime cố định theo image contract.
- Provision **đúng thư mục ứng dụng** trên volume trước khi app chạy.
- Dùng group ownership/ACL và `group_add` khi có nhiều trusted processes cần cùng truy cập.
- Kiểm tra user namespace remapping/rootless Docker và host UID mapping.
- Với bind mounts, xác minh **owner và ACL trên daemon host**, không chỉ inside container.

**Không** dùng `chmod -R 777 /var/lib/docker` hoặc `--privileged` để chữa `permission denied`. Lệnh chown ở `init-data` chỉ tác động **một directory của volume lab mới** và phải được thay bằng provisioning có kiểm soát ở production.

### 23.3. Không để Docker socket thành “phương án backup”

Ứng dụng thường không cần quyền điều khiển Docker Engine. Mount `/var/run/docker.sock` từ host rootful vào app có thể trao quyền tác động rất rộng tới containers, volumes, files và host. **Readonly bind mount của Unix socket không làm API thành read-only**, vì process vẫn có thể gửi yêu cầu tới daemon nếu được kết nối.

Một backup/recovery workflow nên chạy qua **trusted operator/CI/backup system** với scoped credentials, tách khỏi HTTP API internet-facing. Không mount host `/` hoặc Docker data-root vào app để “tự sao chép volume”.

### 23.4. Bảo vệ dữ liệu trong backups

Khi dữ liệu thật chứa personal information/credentials/business records:

- Backup phải có **quyền truy cập hạn chế**, mã hóa khi lưu trữ/truyền theo chính sách, và kiểm tra restore identity.
- Không in toàn SQLite rows, private keys, plaintext tokens hoặc `docker inspect` đầy đủ vào CI logs/ticket.
- Có retention, versioning/immutability phù hợp và quy trình xóa backup có audit.
- Tách failure domain: backup nằm trên **cùng disk** không bảo vệ khỏi disk loss.
- Có kiểm tra checksum/integrity, và **rehearsal restore vào môi trường cô lập**.
- Khi một secret đã bị lộ, rotate/revoke tại issuer; xóa container hoặc chown lại volume **không thu hồi** secret đã bị sao chép.

### 23.5. Read-only mount cho người chỉ xem data

Trong Lab B và restore test, helper readers dùng:

```bash
--mount type=volume,source=e2e06_named_data,target=/data,readonly
```

Nó giảm khả năng vô tình ghi file qua mount đó, nhưng không thay cho application IAM, host daemon permissions, backup encryption hay database read-only roles. Với DB production, chỉ mount filesystem readonly không đảm bảo một data copy **transaction-consistent**, nhất là nếu primary vẫn ghi.

### 23.6. Positive và negative tests

Sau khi cấu hình permissions:

| Test | Kết quả mong đợi |
| --- | --- |
| API non-root ghi `/data/notes/notes.db` | Thành công |
| API đọc lại ghi chú sau recreate | Thành công |
| API ghi vào `/app` khi rootfs read-only | Bị từ chối theo policy |
| Container đọc config/secret theo quyền được cấp | Chỉ đọc cần thiết, không ghi hoặc lộ plaintext |
| Helper reader mount volume `readonly` | Đọc được, không được ghi |
| Untrusted service không được mount volume/secret | Quyền IAM/daemon policy từ chối |
| API không có raw Docker socket | Không thể điều khiển Docker Engine bằng socket |
| Volume không bị xóa bởi routine deploy | Data giữ sau `compose down` không `-v` |

Không cần thực thi destructive negative tests trên production. Chúng nên được thử trong lab/staging hoặc phân tích bằng policy/config verification.

## 24. Runbook thay container mà vẫn giữ dữ liệu

### 24.1. Preflight trước khi thực hiện thao tác

1. **Xác định Docker context/daemon** và owner của app/container/volume.
2. **Liệt kê containers và service config** hiện dùng, ghi lại image digest/release revision.
3. **Xác định data paths** và `.Mounts.Type/Source/Destination/RW`.
4. **Xác nhận volume identity** (name, driver, backend) và data identity ở tầng ứng dụng.
5. **Ghi nhận schema/version** của database, kiểm compatibility với image mới.
6. **Đánh giá writers**: còn process/job nào đang ghi volume ngoài container định xóa không?
7. **Có application-consistent backup** hoặc snapshot/restore point và rollback owner.
8. **Chuẩn bị target**: image đã được pull/verify, UID/GID, permissions, secrets, network, ports, quotas.
9. **Lập kế hoạch downtime/rolling update** và health/readiness/business verification.
10. **Xác minh không có `down -v`, `volume rm`, prune** trong release/cleanup scripts.

### 24.2. Thực hiện có kiểm soát

```text
Lấy bằng chứng dữ liệu trước thay đổi
    ↓
Quiesce/stop app writes theo contract (nếu cần)
    ↓
Backup/checkpoint có kiểm chứng
    ↓
Stop và xóa chỉ container/service instance cũ
    ↓
Giữ nguyên volume/backend dataset
    ↓
Tạo container mới bằng approved image/config
    ↓
Mount đúng source vào đúng destination, đúng quyền
    ↓
Chạy startup/schema compatibility checks
    ↓
Kiểm thử đọc dữ liệu cũ và ghi dữ liệu mới
    ↓
Theo dõi metrics/audit, giữ rollback path
```

**Không sao chép các bước này nguyên văn cho một PostgreSQL primary cluster hoặc multi-node Swarm**; cần runbook DB/storage với leader election/fencing, WAL/replication và maintenance policy riêng.

### 24.3. Validation sau khi recreate

| Bằng chứng | PASS khi |
| --- | --- |
| Container identity | Instance mới, ID khác instance cũ |
| Image identity | Đúng release digest/platform được duyệt |
| Mount identity | Cùng intended volume/source, không phải volume rỗng mới |
| Permissions | App UID/GID có quyền chính xác trên writable directory |
| Startup/readiness | App query được DB và không crash loop |
| Persistence | Marker/records từ trước vẫn có |
| Post-recreate writes | Tạo record mới, query lại thành công |
| Security | Không tắt readonly policy/LSM hoặc cấp root ngoài ý muốn |
| Backup | Bản backup và restore test còn hợp lệ |
| Cleanup | Không xóa old volume khi chưa có sign-off |

### 24.4. Nếu kết quả sai: dừng và thu bằng chứng trước khi sửa

Không chạy một loạt lệnh với hy vọng “có cái gì đó làm app hoạt động”. Quy trình:

```text
API mới không thấy dữ liệu
    → kiểm context, container image, mount source, volume name, DB_PATH

API mới thấy DB nhưng không ghi được
    → kiểm UID/GID, ACL, LSM, readonly mount, SQLite state

API mới báo schema error
    → kiểm image/config/data migration compatibility

API mới có data nhưng record thiếu
    → kiểm transaction timeline, backup point, đúng dataset hay không

Không tìm thấy volume gốc
    → kiểm host/driver, operator changes, backups, incident owner
```

Nếu có nguy cơ app mới đã ghi vào **database rỗng khác** trong khi volume cũ vẫn còn, phải xác định **source of truth** và record changes trước khi chuyển lại. Không dùng `rsync` giữa hai SQLite/PostgreSQL data directories đang có writes để tự “merge”.

### 24.5. Rollback khác restore

Một rollback image cũ **có thể** tạo container mới dùng cùng volume, nhưng chỉ an toàn khi code cũ vẫn tương thích data/schema hiện tại. Restore DB từ backup có thể **làm mất các transactions** được ghi sau recovery point. Chọn rollback/forward fix/restore dựa trên evidence và chính sách dữ liệu, không làm đồng thời cả ba một cách máy móc.

## 25. Cleanup lab theo phạm vi nhỏ nhất

Mục tiêu cleanup là **không phá dữ liệu và không ảnh hưởng tài nguyên khác**. Hãy quyết định có cần giữ bản backup/volume để đánh giá lại không trước khi xóa.

### 25.1. Inventory trước cleanup

```bash
docker context show

docker compose -p e2e06_notes_lab -f compose.yaml ps -a
docker volume inspect e2e06_named_data
docker volume inspect e2e06_notes_lab_data
docker volume inspect e2e06_restore_data

docker image inspect e2e06-notes:lab --format '{{.Id}}'
```

Nếu một volume không tồn tại vì bạn đã bỏ qua bài tương ứng, `inspect` trả lỗi là bình thường; **không tự tạo volume mới chỉ để dọn**. Nếu tên trùng resource không thuộc bạn, dừng cleanup và báo owner.

### 25.2. Chỉ xóa Compose containers/network, giữ named volume

```bash
# Chỉ project lab đã được xác minh:
docker compose -p e2e06_notes_lab -f compose.yaml down

# Data volume vẫn nên còn:
docker volume inspect e2e06_notes_lab_data
```

Sau lệnh này API không chạy, port loopback 18086 được giải phóng, nhưng named volume lưu notes vẫn tồn tại. Đây cũng là trạng thái hữu ích nếu bạn muốn **giữ evidence để chấm bài**.

### 25.3. Khi muốn xóa hẳn dữ liệu giả của lab

Chỉ sau khi đã xác nhận **đúng volume do bạn tạo**, có backup (nếu cần) và không còn containers nào sử dụng, có thể xem các lệnh dưới dạng comment:

```bash
# DATA-DESTRUCTIVE: không thực thi nếu cần giữ records/backup.
# docker volume rm e2e06_named_data
# docker volume rm e2e06_notes_lab_data
# docker volume rm e2e06_restore_data
#
# Chỉ xóa local image tag do lab tạo, sau khi project đã down:
# docker image rm e2e06-notes:lab
```

Không dùng `docker volume prune`, `docker system prune --volumes` hoặc `docker compose down -v` như một shortcut. Với host path lab `./e2e06_bind_source` và `./e2e06-backup`, kiểm **absolute path và file inventory** trước khi xóa bằng filesystem tools của host; không chạy một lệnh recursive delete trên một path được tính toán chưa xác minh. Giữ backup ngoài host theo retention nếu đây là dữ liệu thật.

### 25.4. Không nhầm dữ liệu cũ không dùng với dữ liệu rác

Một named volume có thể **không được container nào mount lúc này** nhưng vẫn là bản copy cần cho rollback, forensic recovery hoặc migration. `docker volume ls` không cho biết business retention policy. Các lệnh prune dựa vào Docker reference state, **không hiểu giá trị nghiệp vụ của dữ liệu**.

Đối với production, cần quản lý volume owner, labels, creation date, data classification, backup ID, retention và quy trình phê duyệt xóa. Một thao tác cleanup không có inventory có thể làm mất dữ liệu nhiều hơn cả việc recreate container.

## 26. Bài tập vận dụng và tự đánh giá

Các bài tập sau có thể làm bằng giấy, bằng lệnh trên **Docker daemon lab được cấp quyền** hoặc phân tích logs/metadata giả. **Không làm trên Docker production** để kiểm chứng những lệnh xóa.

### Bài tập A — Dự đoán kết quả một file trong writable layer

Một container `hello-old` tạo `/cache/report.txt` mà không có mount. Operator chạy:

```text
docker stop hello-old
docker start hello-old
docker stop hello-old
docker rm hello-old
docker run --name hello-new SAME_IMAGE ...
```

Hỏi: `/cache/report.txt` còn ở bước nào? Vì sao `stop/start` có thể giữ nó nhưng `rm/run` không? `docker image inspect` của hai container trỏ cùng image có giúp khôi phục file runtime cũ không?

### Bài tập B — Chuyển từ writable layer sang named volume

Ứng dụng trước đây ghi `/app/uploads` trong writable layer, giờ cần persistence. Thiết kế named volume, mount target, preflight data ownership và cách migrate **những uploads đã có** mà không xóa container trước khi backup. Cần đảm bảo dữ liệu gốc được đọc/ghi kiểm chứng **trước** khi gỡ instance cũ.

### Bài tập C — Named volume giữ dữ liệu sau `docker rm`

Hãy dựng một phép thử như Lab B bằng tên riêng:

1. Tạo volume mới, ghi marker A qua container writer.
2. Xác nhận `.Mounts.Type/Name/Destination`.
3. Stop và xóa chỉ writer.
4. Tạo container reader mới mount cùng volume read-only.
5. Kiểm tra marker A.
6. Ghi marker B bằng một writer mới; xác minh cả A+B.

Hãy ghi container IDs, volume name/driver và kết quả PASS/FAIL vào báo cáo.

### Bài tập D — `--rm` và anonymous volume

Phân biệt:

```bash
docker run --rm \
  --mount type=volume,target=/data \
  busybox:1.36.1 sh -c 'echo a > /data/a.txt'
```

với:

```bash
docker run --rm \
  --mount type=volume,source=stabledata,target=/data \
  busybox:1.36.1 sh -c 'echo b > /data/b.txt'
```

Vì sao anonymous volume không thích hợp làm nguồn dữ liệu cần được container mới gắn lại có chủ đích? Với named volume `stabledata`, khi nào lệnh `docker run --rm` không xóa data? **Không chạy ví dụ nếu `stabledata` là một volume đang có dữ liệu của người khác.**

### Bài tập E — Đổi tên Compose project và “mất” records

Compose file có:

```yaml
services:
  db:
    image: example/db:1.0
    volumes:
      - data:/var/lib/db
volumes:
  data: {}
```

Lần đầu chạy `docker compose -p project_a up -d`, lần sau chạy `-p project_b up -d`. Vì sao container mới có thể thấy **volume khác**? Cần dùng lệnh inspect nào để phân biệt `project_a_data` và `project_b_data`? Nếu muốn chủ động share, cần quản lý `external`/explicit name, nhưng vì sao vẫn phải xem isolation và DB concurrency?

### Bài tập F — `docker compose down -v`

Một script deploy có:

```text
docker compose down -v
docker compose up -d --build
```

Hãy chỉ ra hai rủi ro: mất named volume và build lại artifact không theo release digest. Thiết kế lại workflow `pull`/`up --no-build` hoặc release-by-digest với backup/migration compatibility; giải thích vì sao không dùng `down -v` trên project database.

### Bài tập G — Bind mount qua remote daemon

Developer dùng Docker CLI trên laptop, context trỏ tới server X, rồi cấu hình:

```yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - /srv/app/data:/data
```

Directory `/srv/app/data` **ở máy nào** cần tồn tại và có quyền phù hợp? Vì sao `ls -l /srv/app/data` trên laptop không chứng minh source trên server X? Khi chuyển context sang server Y, có tự giữ data X không?

### Bài tập H — UID/GID và quyền thư mục

Container API chạy UID/GID 10001. Named volume `/data` có directory root-owned mode `0755`; app cố tạo `/data/notes.db` và báo `Permission denied`.

Hãy phân tích owner, directory `w+x`, supplementary groups/ACL, user namespace. Đề xuất cấp quyền **một thư mục con** cho UID 10001 thay vì `chmod -R 777` và chạy toàn process bằng root. Vì sao helper `init-data` cần scope hẹp?

### Bài tập I — Root filesystem read-only

Compose khai báo `read_only: true` và tmpfs `/tmp`; app cố ghi `/app/cache.json` rồi thất bại. Hãy chuyển cache tạm sang `/tmp` với quota và persistent state sang `/data` có named volume. Vì sao `chown /app` không giải quyết lỗi readonly rootfs? Nếu `/tmp` quá nhỏ, error code nào có thể xuất hiện?

### Bài tập J — Cùng volume nhưng container khác image

Một app SQLite `v1` và `v2` dùng cùng named volume. `v2` nâng schema, xong `v1` được redeploy theo digest cũ.

1. Volume còn data sau recreate không?
2. Vì sao `v1` vẫn có thể lỗi?
3. Rollback image có rollback schema không?
4. Lập kế hoạch expand–contract migrations và data backup phù hợp.

### Bài tập K — Kiểm tra backup/restore chứ không chỉ có file tar

Một operator tạo `/backup/notes.tar.gz` khi app vẫn đang ghi, sau đó kiểm `ls -lh` thấy archive 5 MB và kết luận đã backup thành công.

Hãy phản biện: SQLite locking/journal/WAL/transaction consistency, checksum/backup timestamp, restore vào volume khác, SQLite integrity check và business record verification. Vì sao file archive còn không bảo đảm **RPO/RTO**?

### Bài tập L — Lab restore và quyền non-root

Bạn có volume `original` chứa data SQLite và một archive. Hãy viết kế hoạch:

1. Tạo **target volume mới chưa có dữ liệu**.
2. Restore archive từ nguồn đã xác minh.
3. Đặt ownership đúng với app UID/GID nếu backend cho phép.
4. Test đọc SQLite với `mode=ro` bằng container non-root.
5. Không thay đổi source volume.
6. Ghi backup ID, restore time và kết quả integrity/business checks.

Tại sao restore thẳng vào volume gốc đang được app dùng có nguy cơ mất dữ liệu và gây corruption?

### Bài tập M — Swarm chuyển task giữa hai nodes

Một Swarm service có `replicas=1`, source volume `orders-data` driver `local`. Task đầu chạy node A, sau outage được thay bằng task trên B. Cả hai nodes đều hiển thị volume name `orders-data`.

Giải thích vì sao volume names giống nhau **không** chứng minh data được copy. Đề xuất placement constraint, external DB/replication/shared volume driver có single-writer/fencing, backup/restore và cách đo RPO/RTO.

### Bài tập N — Same path không phải same volume

Hai containers có path `/var/lib/app/state.db`. Container A dùng anonymous volume, container B dùng bind mount `/srv/state`. Hãy nêu lệnh inspect nào giúp phân biệt chúng. Làm thế nào xác nhận B không vô tình đọc file cũ từ source host sai?

### Bài tập O — Vì sao `docker commit` không backup DB volume?

Một team định chạy `docker commit running-db mydb-backup:today` và xóa named volume vì “image mới đã có state”. Hãy phân tích giới hạn `docker commit` đối với mounted volume, app-consistency, dữ liệu nhạy cảm và vòng đời image. Đề xuất DB-aware backup và restore rehearsal.

### Bài tập P — Khả năng phục hồi khi Docker Desktop bị reset

Ứng dụng có named volume trên Docker Desktop, và file backup cũng chỉ được lưu trong cùng Docker Desktop VM disk. Sau reset, cả hai đều mất.

Xác định failure domain, đề xuất backup ngoài VM/host/zone theo yêu cầu, retention/encryption và một restore test có đo RTO/RPO.

### Bài tập Q — Phân loại đúng/sai

| Nhận định | Đáp án |
| --- | --- |
| “`docker stop` xóa container writable layer.” | **Sai** |
| “`docker rm` xóa container và writable layer của nó.” | **Đúng** |
| “Named volume có vòng đời riêng với container.” | **Đúng** |
| “Cùng container path `/data` luôn là cùng storage.” | **Sai** |
| “`docker run --rm` luôn xóa mọi named volumes mà container đã mount.” | **Sai** |
| “Anonymous volume mới mặc định có tên do Docker tạo, không phải tên cố định người học chọn.” | **Đúng** |
| “`docker compose down` không `-v` giữ lại named volumes theo semantics bình thường.” | **Đúng** |
| “`docker compose down -v` có thể xóa data volumes thuộc project.” | **Đúng** |
| “Rebuild image mới tự copy schema/data vào mọi volume cũ.” | **Sai** |
| “Bind source path nằm trên Docker daemon host.” | **Đúng** |
| “Một volume local cùng tên trên hai Docker hosts luôn có cùng files.” | **Sai** |
| “Root filesystem read-only có thể kết hợp một writable named volume.” | **Đúng** |
| “App non-root cần ownership/ACL phù hợp trên path dữ liệu.” | **Đúng** |
| “Một file backup tar luôn đảm bảo database consistency khi đang ghi.” | **Sai** |
| “SQLite API backup hoặc cold backup có kiểm soát là hướng tốt hơn copy nóng tùy ý.” | **Đúng** |
| “Restore vào volume riêng giúp kiểm chứng mà không ghi đè dữ liệu gốc.” | **Đúng** |
| “Swarm tự sao chép mọi local Docker volumes khi task chuyển node.” | **Sai** |
| “Có thể đo RPO/RTO chỉ từ kết quả `docker ps Up`.” | **Sai** |
| “Rollback image không tự rollback database migrations.” | **Đúng** |
| “`docker volume prune` hiểu volume nào quan trọng về nghiệp vụ.” | **Sai** |

### Bài tập R — Viết runbook triển khai ứng dụng có dữ liệu

Bạn được giao thay một API container trong production với yêu cầu **không mất dữ liệu** và RTO 15 phút. Hãy liệt kê:

1. Đúng context/daemon/owner.
2. Image digest cũ/mới.
3. Named volume identity, driver, data source.
4. Schema compatibility và quyền UID/GID.
5. Backup/restore point và điều kiện có thể rollback.
6. Quiesce writers hoặc migration strategy.
7. Cách recreate container mà không xóa named volume.
8. Cách kiểm data trước/sau và post-change writes.
9. Cách đánh giá RPO/RTO thực tế.
10. Cách tránh prune/host deletion và lưu audit evidence.

Nêu rõ trường hợp nào cần **forward fix hoặc DB restore**, chứ không tự động rollback image.

### Rubric tự đánh giá

| Năng lực | Bằng chứng đạt |
| --- | --- |
| Layer/lifecycle | Phân biệt image, container writable layer, named volume |
| Commands | Hiểu `stop/start`, `rm`, `--rm`, `compose down` và `down -v` |
| Lab A/B | Chứng minh layer mất qua rm, named volume còn |
| Bind/tmpfs | Nắm host path persistence và tmpfs lifetime |
| Mount identity | Đọc `.Mounts.Type/Name/Source/Destination/RW` |
| Dockerfile | Build image Python app không chứa user data |
| Compose | Dùng named volume explicit, one-shot init, app non-root |
| App/data | POST/GET SQLite records trước/sau recreate |
| Image lifecycle | Không build lại khi chỉ recreate service |
| Permissions | Biết cấp quyền đúng path, không chmod 777/privileged |
| Backup | Dừng writes, tạo archive riêng, hiểu consistency caveats |
| Restore | Khôi phục vào volume khác, query SQLite read-only |
| Multi-host | Không nhầm local volume node A/B với shared storage |
| Safety | Không dùng `down -v`/prune để cleanup data thật |
| Operations | Có RPO/RTO, preflight, readiness, rollback và audit |

## 27. Checklist nghiệm thu bài thực hành tổng hợp

Đây là checklist có thể đưa vào báo cáo lab hoặc pull request của một ứng dụng Docker có dữ liệu. Mỗi mục phải có **bằng chứng từ đúng Docker daemon và đúng nguồn dữ liệu**.

### 27.1. Preflight và bảo vệ dữ liệu

| Kiểm tra | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| Context | Docker CLI đang điều khiển daemon lab đúng không? | `docker context show` |
| Resource ownership | Container/volume/host path không đụng tài nguyên người khác? | Inventory, prefix/labels |
| Data classification | Chỉ dùng dummy data cho bài lab? | Input record không có secrets/PII |
| Backup scope | Backup directory và restore volume là mới, riêng? | File/volume inventory |
| Destructive operations | Không có `down -v`, `volume prune` hoặc xóa data-root ngoài ý muốn? | Command review |
| Platform | Đang chạy Linux containers và image supports architecture? | `docker version`, image inspect |
| Workspace | Files `app.py`, `Dockerfile`, `compose.yaml` nằm trong thư mục lab riêng? | File inventory |

### 27.2. Persistence bằng Docker CLI

| Kiểm tra | PASS khi |
| --- | --- |
| Lab A | Marker trong writable layer **không** xuất hiện ở container mới sau rm |
| Lab B | Named volume vẫn có `record.txt` khi writer bị xóa |
| Lab B | Reader mới mount read-only đọc được `record-0001` |
| Lab B | Writer mới append được `record-0002`, dữ liệu cũ không mất |
| Lab C | Bind marker xuất hiện ở đúng host source, còn sau container deletion |
| Lab D | Tmpfs marker không còn ở container mới |
| Mount inspection | Đúng `Type`, `Source/Name`, `Destination`, `RW` |

### 27.3. Persistence bằng Compose và SQLite

| Kiểm tra | PASS khi |
| --- | --- |
| Build | Image `e2e06-notes:lab` được build một lần, ID đã ghi nhận |
| Init job | `init-data` exit 0, `/data/notes` thuộc UID/GID 10001 |
| App | API non-root, readonly rootfs, writable volume tại `/data` |
| Network | Host bind `127.0.0.1:18086`, không mở demo ra mạng công cộng |
| Initial write | POST tạo record có text `ghi-chu-truoc-khi-xoa-container` |
| Pre-delete evidence | Ghi container ID cũ, image ID và volume identity |
| Delete | Chỉ chạy `docker compose down`, **không có `-v`** |
| Data source | `docker volume inspect e2e06_notes_lab_data` vẫn thành công |
| Recreate | `docker compose up -d --no-build` tạo container ID mới |
| Image identity | Image local ID giữ nguyên vì không build lại |
| Existing data | GET `/notes` vẫn có record trước khi xóa |
| Continued writes | POST thêm record sau recreate, GET trả cả hai |
| Health | Readiness và logs không có lỗi DB |

### 27.4. Backup/restore và bảo mật

| Kiểm tra | PASS khi |
| --- | --- |
| Backup consistency | App đã stop/quiesce writes theo lab trước cold copy |
| Backup storage | Archive được tạo ở đúng host lab directory, không trong Docker data-root |
| Restore isolation | Dùng **volume khác**, không overwrite source volume |
| Restore permissions | UID/GID reader đọc được dữ liệu đúng directory |
| Restore test | SQLite SELECT trả expected records từ recovery point |
| Data integrity | Có phương án kiểm tra `integrity_check`/schema/business invariants khi áp dụng thật |
| Security | Không thêm Docker socket, privileged, host root mounts |
| Data lifecycle | Không prune volume/backup chưa có retention decision |
| Recovery scope | Không nhầm single-host persistence với host/zone HA |

### 27.5. Mẫu biên bản kết quả

```text
Task ID:                 end-to-end-practice-006
Lab daemon/context:      ______________________________
Host/OS/architecture:    ______________________________
Image before ID:         ______________________________
Image after ID:          ______________________________
Container old ID:        ______________________________
Container new ID:        ______________________________
Named volume:            ______________________________
Volume driver/backend:   ______________________________
Container target:        ______________________________
API effective UID/GID:   ______________________________
Record before deletion:  ______________________________
Record after recreation: ______________________________
New record post-recreate:______________________________
Backup archive ID/time:  ______________________________
Restore target volume:   ______________________________
Restore SELECT result:   ______________________________
Security checks:         PASS / FAIL / NOT TESTED
Data persistence:        PASS / FAIL / NOT TESTED
Backup/restore:          PASS / FAIL / NOT TESTED
Cleanup ownership:       VERIFIED / NOT VERIFIED
```

Không điền “PASS” chỉ vì chương trình đã print một dòng. Chỉ đánh dấu khi có **observations thực tế từ daemon lab**, ghi thời điểm và context. Các lệnh trong tài liệu được cung cấp như ví dụ cho người học, **không được tuyên bố đã chạy** nếu chưa thực thi.

### 27.6. Kết quả tối thiểu của toàn bài

Một bài nộp đạt yêu cầu phải giải thích được hai kết luận độc lập:

1. **Writability/persistence:** Vì sao volume mount cho phép container mới đọc/ghi dữ liệu đã có sau khi container cũ bị xóa, trong khi writable layer không tự đi theo.
2. **Recoverability/security:** Vì sao named volume không tự là backup; phải có owner, permissions, schema compatibility, backup/restore rehearsal và lifecycle để tránh mất dữ liệu khi lỗi host/người vận hành.

Nếu chỉ chụp màn hình `docker volume ls` mà không thực hiện xóa/recreate container rồi kiểm tra dữ liệu thực, chưa chứng minh được mục tiêu học tập. Nếu chỉ thực hiện `docker compose down` mà không rõ có dùng `-v` hay không, phải đánh giá nguy cơ xóa data trước khi làm tiếp.

## 28. Kết luận

Để **giữ dữ liệu qua việc xóa và tạo lại container**, bước thiết kế quan trọng là **không phụ thuộc vào container writable layer cho những dữ liệu cần tồn tại**. Chọn named volume, bind mount hoặc external database/storage backend theo yêu cầu. Tách container/image lifecycle ra khỏi data lifecycle, và tạo lại container với **đúng mount source, đúng destination, đúng user permissions và schema tương thích**.

Bài lab đã dẫn bạn qua ba mức độ chứng minh:

1. **Đối chứng filesystem:** `stop/start` cùng container giữ writable layer nhưng `rm/run` không; named volume và bind source có lifecycle riêng; tmpfs chỉ dành cho data tạm.
2. **Ứng dụng end-to-end:** Build API Python + SQLite, ghi note qua HTTP, `docker compose down` không `-v`, `up --no-build`, quan sát container ID đổi và records vẫn còn trong **named volume**.
3. **Phục hồi:** Dừng writer để tạo cold backup có kiểm soát, restore vào **một volume khác**, kiểm tra SQLite bằng reader non-root, hiểu rõ giới hạn về consistency, RPO/RTO và failure domains.

Khi chuyển sang production, cần nâng chất lượng bảo đảm: immutable image release, application-consistent backups, restore tests, DB migrations có version, least privilege, registry/data retention, monitoring và một runbook vận hành. Nếu chạy trên Swarm/multi-host, **local volumes không tự chuyển cùng tasks**; cần shared/replicated storage hoặc database failover chuyên biệt.

Một luồng điều tra và thay container đáng tin:

```mermaid
flowchart TD
  A["Có dữ liệu ứng dụng cần giữ"] --> B["Xác định path và storage source thật"]
  B --> C["Named volume/bind/external DB<br/>với owner và backup rõ ràng"]
  C --> D["Ghi dữ liệu và thu bằng chứng trước"]
  D --> E["Stop/quiesce, kiểm backup khi cần"]
  E --> F["Xóa đúng container, KHÔNG xóa volume"]
  F --> G["Tạo container mới, mount CÙNG source"]
  G --> H["Verify UID/GID, app readiness,<br/>record cũ và writes mới"]
  H --> I["Audit + restore rehearsal + retention"]
```

**Chìa khóa không nằm ở việc một file còn tồn tại tình cờ trên Docker host, mà ở khả năng xác định, gắn lại, đọc/ghi và phục hồi đúng dataset một cách có kiểm soát — dù container được tạo lại bao nhiêu lần.**

## Tài liệu tham khảo

Các nguồn dưới đây để tra cứu khi thực hành trên Docker Engine/Compose và backend cụ thể. Docker CLI/Compose options, storage driver behavior, rootless/Windows/Desktop semantics có thể khác theo phiên bản; cần đối chiếu môi trường được phép sử dụng.

- [Docker Docs — Storage overview](https://docs.docker.com/engine/storage/): writable layers, volumes, bind mounts, tmpfs và vòng đời data.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): named/anonymous volumes, copy-up, `volume-nocopy`, mount behavior và persistence.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host source paths, Docker daemon locality, readonly và file permissions.
- [Docker Docs — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): tmpfs data lifetime, mode/size và hạn chế Linux.
- [Docker Docs — Docker run reference](https://docs.docker.com/reference/cli/docker/container/run/): `--mount`, `--tmpfs`, `--rm`, `--user` và container creation.
- [Docker Docs — Docker stop](https://docs.docker.com/reference/cli/docker/container/stop/): stop process và timeout semantics.
- [Docker Docs — Docker start](https://docs.docker.com/reference/cli/docker/container/start/): start lại một container đã tồn tại.
- [Docker Docs — Docker container rm](https://docs.docker.com/reference/cli/docker/container/rm/): xóa container và các tùy chọn volume.
- [Docker Docs — Docker inspect](https://docs.docker.com/reference/cli/docker/inspect/): container mount metadata, image ID và runtime config.
- [Docker Docs — Docker volume create](https://docs.docker.com/reference/cli/docker/volume/create/): quản lý named volume và volume driver options.
- [Docker Docs — Docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/): name/driver/mountpoint/scope và metadata.
- [Docker Docs — Docker volume rm](https://docs.docker.com/reference/cli/docker/volume/rm/): thao tác xóa volume có thể phá dữ liệu.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `FROM`, `COPY`, `USER`, `VOLUME`, `CMD` và image semantics.
- [Docker Docs — Docker Compose up](https://docs.docker.com/reference/cli/docker/compose/up/): tạo/recreate services, `--no-build` và Compose lifecycle.
- [Docker Docs — Docker Compose down](https://docs.docker.com/reference/cli/docker/compose/down/): khác biệt `down` với `down --volumes`.
- [Docker Docs — Compose volumes reference](https://docs.docker.com/reference/compose-file/volumes/): named volumes, explicit name/external, options.
- [Docker Docs — Compose services reference](https://docs.docker.com/reference/compose-file/services/): mounts, `user`, `read_only`, `tmpfs`, `depends_on`, `healthcheck`.
- [Docker Docs — Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on` và `service_completed_successfully`.
- [Docker Docs — Back up, restore or migrate data volumes](https://docs.docker.com/engine/storage/volumes/#back-up-restore-or-migrate-data-volumes): volume backup workflow và lưu ý backend.
- [Docker Docs — Docker rootless mode](https://docs.docker.com/engine/security/rootless/): UID mapping và quyền trên mounts.
- [Docker Docs — User namespace remapping](https://docs.docker.com/engine/security/userns-remap/): tương tác UID/GID mapping giữa container và host.
- [Docker Docs — Docker Swarm services](https://docs.docker.com/engine/swarm/services/): task rescheduling và local volumes trong multi-node.
- [Docker Docs — Docker Desktop settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/): data image/backend và file sharing.
- [Python Documentation — sqlite3](https://docs.python.org/3/library/sqlite3.html): connection/transactions, parameter substitution và backup API.
- [Python Documentation — http.server](https://docs.python.org/3/library/http.server.html): HTTP server tiêu chuẩn và cảnh báo không dùng trực tiếp cho production.
- [SQLite Documentation — Online Backup API](https://www.sqlite.org/backup.html): backup DB đang chạy theo API được SQLite cung cấp.
- [SQLite Documentation — PRAGMA integrity_check](https://www.sqlite.org/pragma.html#pragma_integrity_check): kiểm tra tính toàn vẹn SQLite.
- [SQLite Documentation — Transactions](https://www.sqlite.org/lang_transaction.html): consistency/locking và transaction behavior.
- [SQLite Documentation — Write-Ahead Logging](https://www.sqlite.org/wal.html): WAL files, checkpoint và filesystem constraints.
- [PostgreSQL Documentation — Backup and Restore](https://www.postgresql.org/docs/current/backup.html): ví dụ đối chiếu backup DB chuyên dụng cho production.
