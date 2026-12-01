# Ý nghĩa của down --volumes đối với dữ liệu

Một ứng dụng dùng Docker Compose có thể bị xóa sạch database chỉ bởi một thay đổi rất nhỏ trong lệnh vận hành:

```bash
docker compose down
# Khác biệt nguy hiểm:
docker compose down --volumes
```

Hai lệnh đều dừng và gỡ những container/network thuộc phạm vi Compose project, nhưng **`--volumes` (viết tắt `-v`) còn yêu cầu xóa những volume thuộc phạm vi mà Compose quản lý**. Nếu đó là volume chứa dữ liệu database, dữ liệu upload, trạng thái hàng đợi hoặc file người dùng, một lần dọn môi trường có thể trở thành sự cố mất dữ liệu.

Bài thuộc chương **Vận hành Compose** của mô-đun Docker về Docker Engine, image, container, mạng, volume và cách triển khai/vận hành an toàn. Trọng tâm là phân biệt dữ liệu **trong container writable layer**, **named volume của project**, **anonymous volume**, **external volume**, **bind mount** và **tmpfs** khi thực hiện `stop`, `down`, `up` hoặc `down --volumes`. Bài cung cấp môi trường thí nghiệm có thể tự tạo, quy trình backup/restore, cách kiểm chứng bằng Docker Engine và checklist giảm thiểu rủi ro trước khi xóa dữ liệu.

**Mục tiêu:** sau bài, bạn có thể giải thích chính xác `docker compose down -v` xóa gì, không xóa gì, vì sao `down` thông thường vẫn có thể làm một ứng dụng trông như “mất dữ liệu”, tại sao `external: true` khác `name:`, và làm thế nào bảo vệ dữ liệu thật bằng inventory, backup, restore test và quy trình review.

> **Cảnh báo:** các lệnh `down --volumes`, `docker volume rm` và `down -v` là thao tác **có khả năng xóa dữ liệu không thể khôi phục nếu không có bản sao lưu**. Chỉ thực hiện trên Compose project và volume thử nghiệm do bạn sở hữu; không sao chép nguyên các lệnh xóa vào môi trường production hoặc daemon dùng chung.

## 1. Một câu lệnh khác nhau ở đúng một tùy chọn

Theo hành vi Docker Compose CLI hiện hành:

- **`docker compose down`:** dừng rồi gỡ container của các service thuộc phạm vi project và network mà Compose quản lý. **Mặc định không xóa named volumes**; cũng **không xóa anonymous volumes** theo mặc định.
- **`docker compose down --volumes`:** làm các bước của `down`, đồng thời xóa **named volumes khai báo tại top-level `volumes:` của model** và **anonymous volumes gắn với các container được gỡ**.
- **Volumes/networks được khai báo `external: true`:** vòng đời do bên ngoài quản lý; Compose **không xóa** chúng khi `down` hoặc `down -v`.
- **Bind mount:** dữ liệu nằm ở file/thư mục host, không phải Docker volume do Compose xóa; `down -v` **không tự xóa thư mục nguồn**.
- **Dữ liệu chỉ nằm trong writable layer của container:** biến mất khi container bị remove, **ngay cả với `down` không có `-v`**.
- **Tmpfs:** dữ liệu tạm, không được lưu bền vững qua việc dừng/tháo mount, **không cần `-v` mới mất**.

```mermaid
flowchart TB
    START["docker compose down"]
    STOP["Dừng service containers"]
    REMOVE["Remove service containers và project networks"]
    D{"Có --volumes / -v?"}
    KEEP["Giữ named volumes và anonymous volumes<br/>nhưng anonymous không tự gắn lại ở up sau"]
    DELETE["Xóa named volumes khai báo<br/>và anonymous volumes đang gắn với containers được gỡ"]
    EXT["External volumes & bind host paths:<br/>không bị down -v tự xóa"]
    START --> STOP --> REMOVE --> D
    D -->|Không| KEEP
    D -->|Có| DELETE
    KEEP --> EXT
    DELETE --> EXT
```

### Bảng quyết định nhanh

| Nơi lưu dữ liệu | `stop` / `start` cùng container | `down` rồi `up` | `down --volumes` rồi `up` |
| --- | --- | --- | --- |
| **Writable layer** của service container | Thường còn khi chỉ stop/start | **Mất** do container cũ bị gỡ | **Mất** |
| **Named volume** khai báo top-level, Compose quản lý | Còn | **Còn, được gắn lại** nếu cùng tên/project | **Volume bị xóa**, lần `up` sau thường tạo mới rỗng |
| **Anonymous volume** | Còn với cùng container | Volume cũ có thể còn trong Engine nhưng **không tự gắn lại** vào container mới | Anonymous volume gắn với container đang gỡ **bị xóa** |
| **External volume** | Còn | Còn, gắn lại khi external resource tồn tại | **Còn**, Compose không xóa |
| **Bind mount** từ host | File host còn | File host còn | File host còn |
| **Tmpfs** | Dữ liệu tạm không bảo đảm còn sau stop/start | Mất | Mất |

Với named volume, câu “được gắn lại” giả định bạn vẫn dùng **cùng tên volume thực tế**, cùng Docker daemon/context, cùng cấu hình mount và không có bên khác xóa dữ liệu. Đổi `-p`, `name:`, volume source hoặc Docker context có thể làm ứng dụng trông như bắt đầu trên volume mới.

## 2. Vòng đời dữ liệu và vòng đời container không giống nhau

Một Docker container có filesystem từ image cộng writable layer. Khi tiến trình ghi một file vào writable layer, file đó thuộc **instance container**. Nếu container bị remove và tạo lại từ image, writable layer cũ không còn.

Trong khi đó, **Docker volume** là tài nguyên lưu trữ do Docker Engine/volume driver quản lý, có thể tồn tại độc lập với container. Nó được mount vào đường dẫn bên trong container. Một named volume có thể được tái sử dụng sau recreate/down-up; dữ liệu của nó **không tự mất chỉ vì container dừng**.

```mermaid
flowchart LR
    IMAGE["Image: read-only layers"] --> CONT["Container"]
    CONT --> W["Writable layer<br/>xóa khi remove container"]
    CONT --> N["Named volume<br/>project-managed"]
    CONT --> A["Anonymous volume<br/>engine-generated name"]
    CONT --> X["External volume<br/>vòng đời ngoài Compose"]
    CONT --> B["Bind source path<br/>host filesystem"]
    CONT --> T["Tmpfs<br/>dữ liệu tạm"]
    DOWN["down -v"] -->|remove| CONT
    DOWN -->|remove| N
    DOWN -->|remove nếu gắn với container| A
    DOWN -.->|không tự xóa| X
    DOWN -.->|không tự xóa| B
```

**Ghi chú:** named volume không mặc nhiên là “backup”. Nếu thao tác `down -v` xóa volume đó, bản dữ liệu trên volume cũng bị xóa. Một database chạy trong container có thể dùng WAL, checkpoint và nhiều file; việc tồn tại volume không tự bảo đảm có thể khôi phục dữ liệu nhất quán.

## 3. Named volume, anonymous volume, external volume và bind mount

### 3.1. Named volume: tên ổn định, nhưng không miễn nhiễm `-v`

```yaml
services:
  db:
    image: postgres:18-alpine
    volumes:
      - db-data:/var/lib/postgresql

volumes:
  db-data:
```

Ở ví dụ **minh họa cú pháp**, `db-data` là tên logic trong Compose model. Với project `shop` và volume không có tên toàn cục riêng, resource thực trong Engine thường có tên `shop_db-data`. Lệnh `docker compose down` giữ nó, còn `docker compose down -v` có thể **xóa volume đó và toàn bộ dữ liệu**. Ví dụ không cung cấp đủ cấu hình PostgreSQL để chạy như một bài lab database; cách chạy hoàn chỉnh dùng Alpine file data ở mục sau.

### 3.2. Anonymous volume: không có tên logic để gắn lại dễ dàng

```yaml
services:
  worker:
    image: alpine:3.23
    volumes:
      - /var/cache/worker
```

Khi Compose tạo container, Docker Engine cấp một tên volume ngẫu nhiên cho mount `/var/cache/worker`. Nó tồn tại riêng với writable layer nhưng **Compose không có tên nguồn ổn định để dùng lại sau một chu kỳ `down` rồi `up`**. Điều này giải thích một hiện tượng tưởng như mâu thuẫn: `down` không xóa volume cũ nhưng ứng dụng mới lại thấy một thư mục trắng.

**Không dùng anonymous volume làm nơi giữ dữ liệu nghiệp vụ dài hạn nếu yêu cầu khôi phục/tái sử dụng dự đoán được.**

### 3.3. External volume: Compose tham chiếu nhưng không sở hữu vòng đời

```yaml
services:
  archive:
    image: alpine:3.23
    volumes:
      - shared-data:/data

volumes:
  shared-data:
    external: true
    name: organization-shared-data
```

Docker Compose sẽ tìm resource **`organization-shared-data` đã tồn tại** ở daemon/volume driver. Nó **không tự tạo** external volume khi thiếu và **không xóa** khi `down --volumes`. Người quản trị vẫn có thể xóa resource bằng Docker CLI hoặc hệ thống quản lý lưu trữ khác, nên external **không phải chế độ bất khả xóa**.

Không đặt những khóa cấu hình tạo volume như `driver` hoặc `driver_opts` bên cạnh `external: true` theo ý thích; external volume do bên ngoài quản lý và các thuộc tính khác ngoài `name` không thuộc cấu hình hợp lệ cho kiểu external theo Compose Specification.

### 3.4. `name:` không đồng nghĩa `external: true`

```yaml
volumes:
  db-data:
    name: shared-looking-volume
```

Đây là **Compose-managed named volume với tên resource cố định** `shared-looking-volume`, không phải external volume. Dù resource name không được thêm prefix project, Compose vẫn có thể **xóa nó khi `down -v`**. Tên toàn cục khiến nguy cơ **nhiều project cùng tham chiếu** tăng; không dùng `name:` như một cách “bảo vệ database khỏi xóa”.

Nếu muốn dùng một resource đã có và bảo vệ vòng đời khỏi `down -v` của project, khai báo rõ `external: true` (và quyền/trách nhiệm quản lý ngoài Compose). Với bất kỳ resource quan trọng nào, vẫn phải có backup và chính sách phân quyền.

### 3.5. Bind mount, tmpfs và writable layer

| Loại | Ví dụ khai báo | Khi `down -v` | Điểm cần lưu ý |
| --- | --- | --- | --- |
| Bind mount | `./uploads:/uploads` | File/thư mục nguồn host **vẫn còn** | Có thể bị ghi/xóa **trước** khi down bởi app hoặc lệnh vận hành |
| Tmpfs | `tmpfs: ["/run/cache"]` | Không có dữ liệu bền vững | Mất khi mount bị tháo/container dừng |
| Writable layer | Không khai báo mount | Mất khi service container bị gỡ | Dữ liệu **mất cả với `down` thường** |

Bind mount không phải là lời hứa an toàn tuyệt đối. Nếu ứng dụng có quyền ghi đường dẫn bind, nó có thể xóa dữ liệu host ngay khi container còn chạy; `down -v` chỉ **không trực tiếp xóa nguồn bind**.

## 4. Các lệnh Compose dễ nhầm về ảnh hưởng dữ liệu

| Lệnh | Dừng process? | Remove container? | Xóa Compose-managed named volumes? | Ghi chú |
| --- | --- | --- | --- | --- |
| `docker compose stop` | Có | **Không** | Không | `start` có thể khởi động lại cùng container |
| `docker compose start` | Khởi động container đã có | Không | Không | Không tạo service chưa từng có |
| `docker compose restart` | Restart process/service container | Không theo nghĩa recreate | Không | Không tự áp hết env/port/mount mới trong YAML |
| `docker compose up -d` | Tạo/start, có thể recreate | Có thể thay container cũ nếu config/image đổi | Không mặc định | Có logic tái dùng anonymous volume khi recreate trong một số trường hợp |
| `docker compose up -d -V` | Tạo/start, renew anonymous mounts khi cần | Có thể recreate | Không xóa named volumes thông thường | `-V` là **`--renew-anon-volumes`**, không phải `down -v` |
| `docker compose down` | Có | **Có** | **Không** | Gỡ project networks, giữ named volumes |
| `docker compose down -v` | Có | **Có** | **Có** | Còn xóa anonymous volumes attached tới containers được gỡ |
| `docker compose rm -v` | Nếu cần phải stop theo tùy chọn | Remove stopped service containers | **Không theo ý nghĩa `down -v`** | `-v` của `rm` tập trung vào anonymous volumes của containers |
| `docker volume rm VOLUME` | Không tự quản lý service lifecycle | Không | Xóa đúng volume được chỉ định nếu Engine cho phép | Không nên chạy khi chưa inventory/backup |
| `docker volume prune` | Không | Không | Có thể xóa **các unused volumes thuộc phạm vi daemon** theo options | Không phải lệnh dọn riêng một Compose project |

**Điểm cần nhớ:** ký hiệu `-v` không mang cùng nghĩa cho mọi subcommand. `down -v` có thể xóa named volumes, `rm -v` gỡ anonymous volumes của stopped containers, còn `up -V` renew anonymous volumes. Không phỏng đoán dựa trên tên flag.

### Còn image và network thì sao?

`down` mặc định gỡ network do project quản lý, nhưng không xóa external networks; image nói chung **không bị xóa nếu không thêm `--rmi`**, và `--volumes` **không đồng nghĩa xóa image**. Những images được build/pull vẫn có thể nằm trong image store sau `down -v`.

## 5. Trước khi chạy một lệnh phá hủy: xác định đúng phạm vi

Compose dựa vào **file model, project name, Docker context và các options CLI** để xác định những resource mà nó quản lý. Hai terminal cùng hiển thị `docker compose down -v` nhưng trỏ tới project hoặc daemon khác có thể gây hậu quả hoàn toàn khác.

### Bước kiểm tra chỉ đọc

```bash
docker context show
docker compose version
docker compose config --services
docker compose config --volumes
docker compose ps -a
docker volume ls
```

`docker compose config --volumes` cho biết **tên volume logic trong model đã xử lý**, không phải giấy chứng nhận toàn bộ resource Engine sẽ bị xóa hoặc rằng có backup. Cần xem **resource thực**:

```bash
# Dùng container ID cụ thể do bạn xác minh:
docker inspect --format '{{json .Mounts}}' CONTAINER_ID

# Dùng tên volume Engine thực tế từ Mounts[].Name:
docker volume inspect VOLUME_NAME
```

### Ba nguồn dễ làm thao tác nhầm project

1. **`-p` hoặc `COMPOSE_PROJECT_NAME`:** đổi tên project, có thể tạo tập named volume có tiền tố khác.
2. **`-f`/working directory:** Compose đọc file khác, dẫn tới tập service/volume khác.
3. **Docker context:** CLI gọi daemon local, Docker Desktop hoặc remote server khác; cùng tên volume trên hai daemon là hai resource riêng.

Nếu có nhiều Compose files, profiles hoặc service targets, cần kiểm tra **model và phạm vi thao tác thực** của chính lượt lệnh dự định dùng. Không tin vào thói quen “mình vẫn chạy lệnh này mỗi ngày”.

### Nhận diện rủi ro khi named volume được dùng chung

Một named volume có thể được nhiều containers cùng mount. Nếu Compose `down -v` yêu cầu xóa volume nhưng một container khác vẫn sử dụng, Docker Engine có thể từ chối vì resource còn được tham chiếu. **Không dựa vào lỗi “volume is in use” như cơ chế bảo vệ dữ liệu**: khi container kia dừng/gỡ, thao tác xóa có thể thành công.

## 6. Chuẩn bị lab: sáu vùng lưu trữ trong một container

Ta dùng một container Alpine để tạo file ở sáu vị trí:

| Đường dẫn trong container | Loại | Điều cần chứng minh |
| --- | --- | --- |
| `/data/named` | Compose-managed named volume | Giữ qua `down`, bị xóa bởi `down -v` |
| `/data/anonymous` | Anonymous volume | Không tự gắn lại khi `down` rồi `up`; volume đang gắn bị xóa bởi `down -v` |
| `/data/external` | External named volume | Không bị Compose xóa bởi `down -v` |
| `/data/bind` | Bind mount thư mục host | Dữ liệu host còn sau `down -v` |
| `/run/scratch` | Tmpfs | File tạm bị mất khi dừng/tháo mount |
| `/work/layer` | Writable layer (không mount) | Mất khi container bị remove, kể cả `down` không có `-v` |

**Yêu cầu:** Docker Compose v2, Docker Engine chạy Linux containers, quyền tải `alpine:3.23` và một Docker daemon mà bạn được phép tạo/xóa **tài nguyên lab riêng**. Không chạy với các tên sau nếu trên daemon đã có resource cùng tên của người khác.

### 6.1. Tạo thư mục và xác minh daemon

```bash
# Cú pháp Bash/POSIX shell; trên PowerShell có thể tạo thư mục bằng editor.
mkdir -p ps008-volume-lab/bind-data ps008-volume-lab/backups
cd ps008-volume-lab

docker context show
docker compose version
docker ps -a --filter 'label=com.docker.compose.project=ps008-volume-lab'
docker volume ls --filter name=ps008
```

Nếu đã tồn tại project/volume cùng tên có dữ liệu cần bảo vệ, **dừng lab và đổi tên project, external volume, các lệnh inspect cho nhất quán**. Không xóa resource có sẵn để giành tên.

### 6.2. Tạo volume độc lập cho thử nghiệm external

```bash
# Chỉ chạy khi tên này chưa tồn tại và bạn được phép tạo volume.
docker volume create ps008-external-keep
docker volume inspect ps008-external-keep
```

External volume được tạo bởi Docker Engine **trước khi** Compose chạy. Nếu thiếu, Compose không tự tạo vì `external: true`.

### 6.3. Tạo file `compose.yaml`

```yaml
name: ps008-volume-lab

services:
  writer:
    image: alpine:3.23
    command: ["sh", "-c", "while :; do sleep 3600; done"]
    volumes:
      - type: volume
        source: app-data
        target: /data/named

      # Chỉ có target -> anonymous volume.
      - /data/anonymous

      - type: volume
        source: shared-data
        target: /data/external

      - type: bind
        source: ./bind-data
        target: /data/bind
        bind:
          create_host_path: false

    tmpfs:
      - /run/scratch

volumes:
  app-data:
  shared-data:
    external: true
    name: ps008-external-keep
```

`app-data` là **named volume thuộc project**, dự kiến được Engine đặt tên `ps008-volume-lab_app-data`. `shared-data` chỉ là tên logic trỏ đến **external volume** có tên thật `ps008-external-keep`. Dòng `- /data/anonymous` yêu cầu Docker tạo một anonymous volume với tên ngẫu nhiên. `./bind-data` đã tồn tại, vì `create_host_path: false` không cho tự tạo source nếu thiếu.

### 6.4. Kiểm tra Compose model

```bash
docker compose config -q
docker compose config --services
docker compose config --volumes
docker compose config
```

Kết quả dự kiến có một service `writer`, hai top-level volume keys `app-data` và `shared-data`, trong đó `shared-data.external: true`. `docker compose config` **không tạo volume hay container**; phải chạy `up` để Engine tạo resources. File lab không chứa secret, nhưng Compose config ở dự án thật có thể in biến/đường dẫn nhạy cảm.

## 7. Lab 1 — Ghi dữ liệu và ghi nhận danh tính volume

### Bước 1. Tạo container

```bash
docker compose up -d
docker compose ps
docker volume ls --filter name=ps008
```

Docker Engine dự kiến tạo named volume `ps008-volume-lab_app-data`, một anonymous volume tên ngẫu nhiên, network mặc định và container `writer`; nó **dùng lại** `ps008-external-keep` đã tạo sẵn.

### Bước 2. Ghi một file vào từng vùng

```bash
docker compose exec writer sh -c '
  mkdir -p /work/layer
  printf "named-v1\n" > /data/named/record.txt
  printf "anonymous-v1\n" > /data/anonymous/record.txt
  printf "external-v1\n" > /data/external/record.txt
  printf "bind-v1\n" > /data/bind/record.txt
  printf "layer-v1\n" > /work/layer/record.txt
  printf "tmpfs-v1\n" > /run/scratch/record.txt
'
```

Xác minh ngay:

```bash
docker compose exec writer sh -c '
  for path in \
    /data/named/record.txt \
    /data/anonymous/record.txt \
    /data/external/record.txt \
    /data/bind/record.txt \
    /work/layer/record.txt \
    /run/scratch/record.txt
  do
    printf "%s => " "$path"
    cat "$path"
  done
'

cat bind-data/record.txt
```

Trong container, mỗi file trả chuỗi `*-v1` tương ứng. Trên host, `bind-data/record.txt` cũng có `bind-v1`.

### Bước 3. Xác định những mount thực tế qua Engine

```bash
WRITER_ID="$(docker compose ps -q writer)"
docker inspect --format '{{json .Mounts}}' "$WRITER_ID"
```

Đọc các trường `Type`, `Name`, `Source` và `Destination`. Dự kiến:

| Destination | Type | Nguồn |
| --- | --- | --- |
| `/data/named` | `volume` | `ps008-volume-lab_app-data` |
| `/data/anonymous` | `volume` | Name ngẫu nhiên |
| `/data/external` | `volume` | `ps008-external-keep` |
| `/data/bind` | `bind` | Đường dẫn host tương ứng |
| `/run/scratch` | `tmpfs` | Không có tên Docker volume |

`/work/layer` **không** xuất hiện như một mount entry riêng vì nó nằm trong writable layer của container.

### Bước 4. Lưu chính xác ID anonymous volume

```bash
ANON_BEFORE="$(docker inspect --format \
  '{{range .Mounts}}{{if eq .Destination "/data/anonymous"}}{{.Name}}{{end}}{{end}}' \
  "$WRITER_ID")"

printf 'Anonymous volume trước down: %s\n' "$ANON_BEFORE"
docker volume inspect "$ANON_BEFORE"
docker volume inspect ps008-volume-lab_app-data
docker volume inspect ps008-external-keep
```

Giữ biến `ANON_BEFORE` trong **cùng phiên Bash** cho những bước sau; đừng thay nó bằng một volume ngẫu nhiên khác từ `docker volume ls`. Nhãn `com.docker.compose.project` và `com.docker.compose.volume` (nếu có) là manh mối, nhưng **mount Name của đúng container** mới xác định anonymous volume vừa tạo.

## 8. Lab 2 — `stop` / `start`: vẫn là container cũ

```bash
docker compose stop
docker compose ps -a
docker compose start
docker compose ps
```

Đọc lại dữ liệu:

```bash
docker compose exec writer sh -c '
  for path in \
    /data/named/record.txt \
    /data/anonymous/record.txt \
    /data/external/record.txt \
    /data/bind/record.txt \
    /work/layer/record.txt
  do
    printf "%s => " "$path"
    cat "$path"
  done
  if test -e /run/scratch/record.txt; then
    echo "tmpfs file unexpectedly still present: inspect mount behavior"
  else
    echo "tmpfs file no longer present after stop/start"
  fi
'
```

Kỳ vọng named, anonymous, external, bind và writable layer **vẫn có file** vì container cũ chưa bị remove; file trong tmpfs không được lưu bền qua stop/start. `docker compose ps -q writer` vẫn thường trả cùng container ID. Đây là điểm phân biệt **stop** với **down**.

## 9. Lab 3 — `down` không `-v`: volume còn, nhưng ứng dụng không thấy anonymous cũ

### Bước 1. Gỡ project theo cách mặc định

```bash
WRITER_BEFORE="$(docker compose ps -q writer)"
printf 'Container trước down: %s\n' "$WRITER_BEFORE"
printf 'Anonymous volume cũ: %s\n' "$ANON_BEFORE"

docker compose down
```

Sau khi lệnh thành công:

```bash
docker volume inspect ps008-volume-lab_app-data
docker volume inspect ps008-external-keep
docker volume inspect "$ANON_BEFORE"
cat bind-data/record.txt
```

Kỳ vọng cả **named**, **external**, **anonymous volume cũ** và file bind source **vẫn tồn tại**. Nhưng container đã bị remove, nên `/work/layer/record.txt` thuộc writable layer cũ không còn. Đây là cách phân biệt **dữ liệu file** với **dữ liệu volume**.

### Bước 2. Tạo container mới bằng `up`

```bash
docker compose up -d
WRITER_AFTER="$(docker compose ps -q writer)"
ANON_AFTER="$(docker inspect --format \
  '{{range .Mounts}}{{if eq .Destination "/data/anonymous"}}{{.Name}}{{end}}{{end}}' \
  "$WRITER_AFTER")"

printf 'Container mới: %s\n' "$WRITER_AFTER"
printf 'Anonymous mới: %s\n' "$ANON_AFTER"
```

`WRITER_AFTER` dự kiến khác `WRITER_BEFORE`, và `ANON_AFTER` dự kiến khác `ANON_BEFORE`. Anonymous volume trước đó **không được Compose tự gắn lại** vì không có nguồn ổn định trong model.

### Bước 3. Đọc nội dung sau `down` rồi `up`

```bash
docker compose exec writer sh -c '
  for path in \
    /data/named/record.txt \
    /data/external/record.txt \
    /data/bind/record.txt
  do
    printf "%s => " "$path"
    cat "$path"
  done
  for path in \
    /data/anonymous/record.txt \
    /work/layer/record.txt \
    /run/scratch/record.txt
  do
    if test -e "$path"; then
      printf "Unexpected existing file: %s\n" "$path"
    else
      printf "No file after down/up: %s\n" "$path"
    fi
  done
'
```

Kết quả dự kiến: `named-v1`, `external-v1` và `bind-v1` còn; ba vị trí còn lại **không có file**. **Không phải Docker đã xóa anonymous volume cũ**: `docker volume inspect "$ANON_BEFORE"` vẫn có thể truy cập, trong khi container mới đang gắn `ANON_AFTER`.

### Bước 4. Ghi dữ liệu vào anonymous volume mới

```bash
docker compose exec writer sh -c \
  'printf "anonymous-v2\n" > /data/anonymous/record.txt'

docker volume inspect "$ANON_BEFORE"
docker volume inspect "$ANON_AFTER"
```

Giữ lại cả hai tên để kiểm chứng `down -v`. **Không xóa `ANON_BEFORE` ngay**, vì còn một bài học quan trọng: một anonymous volume cũ đã không còn được container hiện tại gắn thì lượt `down -v` sau không mặc nhiên dọn nó.

## 10. Lab 4 — Sao lưu named volume trước khi xóa

**Bắt buộc thực hiện phần này nếu bạn muốn có thể khôi phục file `named-v1` sau lab `down -v`.** Với dữ liệu quan trọng, sao lưu phải có chiến lược nhất quán ứng dụng, vị trí lưu trữ độc lập và kiểm thử restore. File text lab có thể backup bằng `tar` sau khi dừng writer; với PostgreSQL/MySQL/Redis hoặc ứng dụng có giao dịch, cần công cụ backup/snapshot và quy trình quiesce tương ứng.

### Bước 1. Xác nhận đúng volume, dừng tiến trình ghi

```bash
docker compose ps
docker volume inspect ps008-volume-lab_app-data
docker compose stop writer
```

**Không tiếp tục nếu `docker volume inspect` báo volume không tồn tại**: Docker có thể tự tạo một volume rỗng khi được yêu cầu mount bằng một số cú pháp. Nếu backup một volume được tự tạo rỗng do sai tên, bản backup không chứa dữ liệu bạn định giữ.

### Bước 2. Chạy container backup chỉ đọc dữ liệu nguồn

```bash
# Thư mục backups đã được tạo ở Lab chuẩn bị.
docker run --rm \
  --mount type=volume,source=ps008-volume-lab_app-data,target=/source,readonly \
  --mount type=bind,source="$(pwd)/backups",target=/backups \
  alpine:3.23 sh -c 'cd /source && tar -czf /backups/app-data.tgz .'
```

Ở lệnh này:

- `/source` là **named volume của lab ở chế độ đọc-only** đối với container backup.
- `/backups` là **bind mount ra thư mục host**, không nằm trong named volume sẽ bị xóa.
- Archive `app-data.tgz` được tạo trên host, nên **`down -v` không tự xóa nó**.
- `docker run --rm` xóa container backup sau khi kết thúc; không xóa named volume `ps008-volume-lab_app-data`.

**Không dùng một directory bên trong volume cần xóa làm đích backup.** Nếu backup nằm cùng volume, `down -v` có thể xóa luôn cả dữ liệu lẫn “bản sao lưu”.

### Bước 3. Kiểm tra backup thực sự chứa file

```bash
docker run --rm \
  --mount type=bind,source="$(pwd)/backups",target=/backups,readonly \
  alpine:3.23 tar -tzf /backups/app-data.tgz
```

Kỳ vọng archive chứa `./record.txt`. Đây là một mức xác minh tối thiểu; **liệt kê được tên file chưa chứng minh phục hồi ứng dụng thành công**. Với dữ liệu quan trọng, phục hồi thử lên một volume/container cách ly, kiểm tra nội dung và thực hiện consistency checks trước khi xóa nguồn.

### Dữ liệu sống và rủi ro backup không nhất quán

Nếu writer còn đang cập nhật nhiều file hoặc database đang ghi transaction, archive có thể thu một tập file tại các thời điểm khác nhau. `docker compose stop` trong lab giảm vấn đề vì writer chỉ là một container ghi file đơn giản. Với database production, cần quy trình backup do hệ quản trị cơ sở dữ liệu hỗ trợ, checkpoint/WAL hoặc snapshot nhất quán, không dùng `tar` nóng trên data directory một cách máy móc.

## 11. Lab 5 — Chạy `down --volumes` trên project lab và đối chiếu từng loại dữ liệu

**Chỉ tiếp tục nếu đã kiểm tra đúng Docker context/project, hoàn thành backup và xác nhận tất cả volume/containers thuộc lab.** Đây là **bước xóa dữ liệu có chủ đích**, không phải thao tác thường ngày.

### Bước 1. Ghi tên đối tượng trước khi xóa

```bash
printf 'Named: %s\n' 'ps008-volume-lab_app-data'
printf 'Anonymous cũ: %s\n' "$ANON_BEFORE"
printf 'Anonymous đang gắn: %s\n' "$ANON_AFTER"
printf 'External: %s\n' 'ps008-external-keep'

docker compose config --volumes
docker compose ps -a
docker volume inspect ps008-volume-lab_app-data
docker volume inspect "$ANON_AFTER"
docker volume inspect ps008-external-keep
```

Nếu những tên đang kiểm tra không còn khớp mount Name trong `docker inspect` hoặc bạn thay project/context giữa chừng, **dừng lại**. Đừng chạy lệnh xóa chỉ dựa vào một biến shell còn lưu từ ngày hôm trước.

### Bước 2. Thực hiện teardown có xóa volume

```bash
# PHÁ HỦY DỮ LIỆU LAB: chỉ được dùng trên project riêng đã backup.
docker compose down --volumes

# Cú pháp ngắn TƯƠNG ĐƯƠNG (không cần chạy lần thứ hai):
# docker compose down -v
```

Khi lệnh hoàn tất, Engine gỡ container/network của project, đồng thời Compose yêu cầu gỡ named volume `ps008-volume-lab_app-data` và anonymous volume `ANON_AFTER` gắn với container vừa được remove.

### Bước 3. Xác minh named/anonymous hiện tại đã mất

Đối với các lệnh kiểm tra dưới đây, **lỗi “No such volume” là kết quả được mong đợi**, không cần sửa bằng cách tạo lại volume ngay lập tức:

```bash
if docker volume inspect ps008-volume-lab_app-data >/dev/null 2>&1; then
  echo "Named volume vẫn còn - điều tra trạng thái down/volume sử dụng"
else
  echo "Named volume đã không còn"
fi

if docker volume inspect "$ANON_AFTER" >/dev/null 2>&1; then
  echo "Anonymous đang gắn trước down -v vẫn còn - kiểm tra lỗi"
else
  echo "Anonymous được gỡ cùng container đã không còn"
fi
```

Nếu một volume còn tồn tại, không kết luận ngay Compose sai: lệnh `down -v` có thể thất bại một phần, còn container khác sử dụng volume hoặc scope project/model không như bạn dự kiến. Xem exit status, messages và resource metadata trước khi xử lý.

### Bước 4. Chứng minh external và bind mount vẫn còn

```bash
docker volume inspect ps008-external-keep
cat bind-data/record.txt
```

External volume vẫn tồn tại vì `external: true`. File host bind vẫn chứa `bind-v1`. Để kiểm tra **nội dung** external volume sau khi writer đã bị xóa, có thể mount nó read-only vào container ngắn hạn:

```bash
docker run --rm \
  --mount type=volume,source=ps008-external-keep,target=/data,readonly \
  alpine:3.23 cat /data/record.txt
```

Kỳ vọng `external-v1`. Chỉ chạy sau khi `docker volume inspect ps008-external-keep` đã xác nhận resource tồn tại và thuộc lab; không dùng lệnh này với dữ liệu người khác.

### Bước 5. Bẫy anonymous volume mồ côi

```bash
docker volume inspect "$ANON_BEFORE"
```

Nếu không có công cụ dọn nền nào can thiệp, **anonymous volume từ lượt `down` không `-v` trước đó vẫn tồn tại**: nó đã không còn gắn với container hiện hành khi bạn chạy `down -v`. Vì vậy `down -v` **không tương đương lệnh xóa mọi unused volume trên Docker daemon**.

Không vội dùng `docker volume prune` để xử lý: thao tác đó có phạm vi lớn hơn project lab và cách lọc named/anonymous còn phụ thuộc option/Engine version. Nếu muốn gỡ chính xác anonymous volume cũ **đã xác minh thuộc lab**, dùng `docker volume inspect "$ANON_BEFORE"` rồi chọn `docker volume rm "$ANON_BEFORE"` khi thật sự không còn cần dữ liệu (xem phần dọn tài nguyên).

## 12. Lab 6 — `up` sau `down -v` và khôi phục dữ liệu từ backup

### 12.1. Nếu chỉ `up` lại mà không restore

```bash
docker compose up -d
docker volume inspect ps008-volume-lab_app-data

docker compose exec writer sh -c '
  if test -f /data/named/record.txt; then
    cat /data/named/record.txt
  else
    echo "Named volume mới không còn record.txt"
  fi
'
```

Kỳ vọng: Docker đã **tạo named volume mới** cùng tên logic/Engine name, nhưng `record.txt` của `named-v1` **không có** vì volume cũ đã bị xóa. Cùng tên mới **không** bảo đảm cùng dữ liệu.

Điểm này giải thích sự cố thực tế: một lệnh `docker compose up` chạy thành công và database container vẫn healthy có thể che giấu việc database đã **khởi tạo một data directory trắng**.

### 12.2. Dừng và gỡ container, nhưng giữ named volume mới

```bash
# Ghi lại anonymous volume sẽ bị bỏ rời sau lần down này;
# chỉ dùng biến này để kiểm tra/dọn đúng dữ liệu lab về sau.
TEMP_WRITER_ID="$(docker compose ps -q writer)"
ANON_TEMP="$(docker inspect --format \
  '{{range .Mounts}}{{if eq .Destination "/data/anonymous"}}{{.Name}}{{end}}{{end}}' \
  "$TEMP_WRITER_ID")"

docker compose down
docker volume inspect ps008-volume-lab_app-data
```

Ta dùng `down` **không có `-v`** để giữ volume đang tồn tại. Ở thời điểm này writer không chạy; có thể khôi phục dữ liệu từ archive một cách nhất quán hơn.

### 12.3. Restore vào named volume hiện tại

**Không chạy bước restore trên volume production đang có dữ liệu**; giải nén archive sẽ có thể ghi đè file. Chỉ áp dụng cho volume lab trống hoặc volume đích cách ly đã được xác minh.

```bash
docker volume inspect ps008-volume-lab_app-data

docker run --rm \
  --mount type=volume,source=ps008-volume-lab_app-data,target=/restore \
  --mount type=bind,source="$(pwd)/backups",target=/backups,readonly \
  alpine:3.23 sh -c \
  'cd /restore && tar -xzf /backups/app-data.tgz'
```

Vì archive được tạo bằng `cd /source && tar ... .`, file `record.txt` sẽ được giải nén trong volume tại `/restore/record.txt`. Chỉ giải nén **archive bạn tạo/đã tin cậy**; file tar từ nguồn không đáng tin có thể chứa đường dẫn nguy hiểm, symlinks hoặc metadata không phù hợp.

### 12.4. Xác minh sau restore

```bash
docker compose up -d
docker compose exec writer cat /data/named/record.txt
```

Kỳ vọng in `named-v1`, chứng minh một vòng **backup → xóa volume → tạo volume mới → restore → chạy lại** thành công cho file text của lab. Anonymous và writable layer vẫn là đối tượng mới, external/bind vẫn giữ dữ liệu riêng.

**Không coi kết quả một file text tương đương kiểm thử khôi phục database production.** Với ứng dụng thật, còn phải kiểm tra schema, transaction consistency, ownership/permissions, ứng dụng có khởi động đúng không và dữ liệu nghiệp vụ có đầy đủ không.

## 13. Vì sao database có thể mất dữ liệu khi `down -v`?

Giả sử có ứng dụng web và PostgreSQL:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      - db

  db:
    image: postgres:18-alpine
    environment:
      POSTGRES_PASSWORD: "ONLY_FOR_ILLUSTRATION"
    volumes:
      - pg-data:/var/lib/postgresql

volumes:
  pg-data:
```

Đây là **minh họa vị trí data volume cho PostgreSQL 18**, không phải manifest production hoàn chỉnh; secret trong `environment` ở đây chỉ là chuỗi giả và không nên áp dụng vào môi trường thật. Khi chạy với version PostgreSQL khác, đường dẫn data directory có thể khác; phải kiểm tra tài liệu của **đúng image tag**.

Trong mô hình này:

1. Khi `up` lần đầu, Compose tạo named volume `pg-data` theo project.
2. PostgreSQL tạo cấu trúc database và ghi dữ liệu vào volume.
3. `docker compose down` dừng/gỡ containers nhưng giữ volume; lần `up` sau có thể dùng lại database.
4. `docker compose down -v` **xóa volume `pg-data`** do project quản lý.
5. Lần `up` sau có thể tạo một volume **cùng tên nhưng mới**, để PostgreSQL khởi tạo một cụm database trống. Healthcheck vẫn có thể báo healthy.

```mermaid
flowchart LR
    OLD["DB data trên named volume<br/>pg-data (bản cũ)"] --> DOWN["down --volumes"]
    DOWN --> GONE["Volume bị remove<br/>dữ liệu cũ không còn"]
    GONE --> UP["up"]
    UP --> NEW["Named volume được tạo mới"]
    NEW --> INIT["DB khởi tạo lần đầu<br/>có thể healthy nhưng thiếu dữ liệu cũ"]
```

**Điều nguy hiểm:** trạng thái container `Up`, port mở, migrations chạy và HTTP 200 **không chứng minh dữ liệu lịch sử đã được khôi phục**. Sau một sự cố, cần kiểm tra business records, schema, WAL/replication state và backup status.

### External volume có bảo đảm không mất database?

Không. `external: true` chỉ giúp **Compose không sở hữu hành động create/remove** volume trong vòng đời project. Một script khác, người quản trị hoặc hạ tầng storage vẫn có thể xóa resource, volume có thể hỏng, hoặc cấu hình volume name có thể trỏ sai nơi.

### Nếu dữ liệu nằm trong bind mount?

`down -v` không trực tiếp xóa thư mục bind source. Nhưng nếu script deploy có bước `rm -rf ./data`, nếu app ghi đè trước khi dừng, hoặc nếu đổi đường dẫn host, dữ liệu vẫn có thể mất/không được tìm thấy. **Phân tích toàn bộ pipeline**, không chỉ một flag.

## 14. Thay tên project/volume: tưởng mất dữ liệu dù volume cũ vẫn còn

Compose thường tạo tên volume theo dạng `<project>_<volume-key>`, ví dụ:

```text
shop_db-data
shop-staging_db-data
```

Nếu ban đầu chạy:

```bash
docker compose -p shop up -d
```

nhưng lần sau chạy:

```bash
docker compose -p shop-staging up -d
```

Compose có thể tạo **volume mới cho project mới**, dù vẫn dùng cùng YAML. Người vận hành nhìn database trống rồi kết luận `down` đã xóa dữ liệu; trong khi volume `shop_db-data` vẫn nằm ở Engine khác tên.

### Các biến số làm thay đổi danh tính volume

| Thay đổi | Hệ quả có thể xảy ra |
| --- | --- |
| Đổi `-p`/`COMPOSE_PROJECT_NAME` | Prefix của named volume được quản lý thay đổi |
| Đổi top-level `name:` của project | Đổi namespace mặc định của các resource |
| Đổi key `db-data` thành `postgres-data` | Resource mới, không tự di chuyển dữ liệu cũ |
| Dùng volume `name: fixed-name` | Tên thực không có project prefix; có thể dùng chung ngoài ý muốn |
| Dùng `external: true` trỏ tên khác | Project tìm volume khác hoặc lỗi nếu resource không tồn tại |
| Đổi `docker context` | Resource được tìm ở **daemon khác** |
| Đổi `volume driver` hoặc host | Physical backing store, mount semantics và dữ liệu khả dụng có thể khác |

### Quy trình kiểm tra trước khi kết luận mất dữ liệu

```bash
docker context show
docker compose config --volumes
docker compose ps -a
docker volume ls

# Đọc volume đang gắn với container cụ thể:
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
```

Đối với volume bị nghi là “mất”, kiểm tra **tên thật**, label, driver, scope, mountpoint và nơi chứa dữ liệu. **Không chạy `docker volume prune` trước khi xác định rõ**; lệnh prune có thể xóa chính volume cũ mà bạn đang muốn cứu.

## 15. Các chiến lược backup trước khi xóa một Compose project

Không có một lệnh tar duy nhất phù hợp cho mọi dữ liệu. Chọn kỹ thuật theo ứng dụng:

| Dữ liệu | Cách sao lưu nên cân nhắc | Kiểm tra restore |
| --- | --- | --- |
| File tĩnh trong named volume | Container backup mount volume read-only, tar/snapshot khi quiescent | Giải nén ra volume mới, so checksum/nội dung |
| PostgreSQL | `pg_dump`, physical backup/WAL theo yêu cầu RPO/RTO | Restore sang cluster cách ly, kiểm tra schema/queries |
| MySQL/MariaDB | Logical dump hoặc công cụ hot backup nhất quán | Restore transaction/schema và chạy kiểm thử |
| Redis | RDB/AOF và quy trình snapshot phù hợp | Nạp dữ liệu trên instance thử, kiểm tra key/TTL |
| User uploads | Object storage/snapshot/volume backup có versioning | Phục hồi file, metadata và quyền truy cập |
| Bind-mounted directories | Backup filesystem host ở nguồn phù hợp | Kiểm tra restore trên host/volume cách ly |
| Tmpfs hoặc writable layer | Không nên coi là kho dữ liệu dài hạn | Thiết kế lại nơi lưu thay vì chỉ dựa vào backup |

### Dùng backup ngoài project không có nghĩa đã an toàn

Một archive `./backups/app-data.tgz` nằm trên cùng host với database vẫn có thể bị mất khi ổ đĩa hỏng, ransomware hoặc người vận hành xóa thư mục workspace. Với production, cần:

- **Bản sao độc lập** với volume/source và với host khi phù hợp.
- **Retention, versioning, mã hóa và quyền truy cập** tương ứng độ nhạy.
- **RPO (Recovery Point Objective):** chấp nhận mất tối đa bao nhiêu dữ liệu gần thời điểm lỗi.
- **RTO (Recovery Time Objective):** hệ thống cần khôi phục sau bao lâu.
- **Khôi phục thử định kỳ:** chứng minh backup có thể dùng được, không chỉ lệnh backup exit 0.
- **Định danh resource rõ ràng:** project, container/image revision, tên volume, driver, schema/version lúc backup.

### Không archive live database một cách tùy tiện

Một data directory database có thể chứa các file liên quan đang thay đổi cùng lúc. Tạo tar khi database đang ghi có thể thu một trạng thái không đồng bộ dù archive đọc được. Backup logic/hot backup/snapshot phải tuân thủ tài liệu của hệ quản trị và có kế hoạch xử lý WAL/binlog, replication và recovery.

## 16. Quy trình phê duyệt `down --volumes` trong vận hành thật

Đối với một project có dữ liệu người dùng, lệnh `down -v` phải được xem như thao tác phá hủy có điều kiện. Quy trình tối thiểu:

1. **Xác định mục tiêu:** tại sao phải xóa volumes thay vì chỉ `stop`, `down` hoặc recreate service?
2. **Xác định daemon/context:** local, remote hay Docker Desktop VM; không chạy từ terminal đang trỏ sai context.
3. **Xác định project/model:** đường dẫn Compose file, `-f`, project name `-p`/`name` và profiles/service scope.
4. **Kiểm kê volumes:** names thật từ `docker inspect .Mounts`, top-level volumes, external flags, drivers, labels và những container khác đang dùng.
5. **Phân loại dữ liệu:** database/uploads/queue/cache/test artifacts; xác định owner và tính quan trọng.
6. **Dừng luồng ghi có kiểm soát:** bảo đảm application quiescence hoặc snapshot/backup nhất quán.
7. **Backup và restore thử:** bằng chứng file/DB/business records khôi phục được, bản sao ở nơi không bị xóa bởi teardown.
8. **Xác nhận quyền và window:** phê duyệt người sở hữu dữ liệu, kế hoạch gián đoạn, thông báo liên quan và rollback.
9. **Chạy lệnh một lần ở đúng scope:** không mở rộng sang `docker system prune` hoặc xóa thêm volumes theo cảm tính.
10. **Kiểm tra hậu quả:** container/network status, volumes còn/mất, log, dữ liệu phục hồi, migration, health và SLO.

**Không có chế độ an toàn chỉ nhờ một flag.** Nếu bản Compose CLI hỗ trợ global `--dry-run`, bạn có thể xem trước những thao tác dự kiến:

```bash
# Kiểm tra phiên bản Docker Compose và tài nguyên trước.
docker compose --dry-run down --volumes
```

Nhưng **dry-run không thay thế inventory/backup/approval** và không bảo đảm phát hiện mọi thao tác ngoài Compose hoặc mọi thay đổi giữa thời điểm xem trước và thực thi. Nếu phiên bản CLI không hỗ trợ `--dry-run`, dùng quy trình kiểm kê và kế hoạch dựa trên resource inspect; không cài bản CLI lạ trên host sản xuất chỉ để có một tiện ích.

### Lệnh thường phù hợp hơn nếu chỉ muốn restart

```bash
# Dừng nhưng không remove container:
docker compose stop

# Start lại container đã có:
docker compose start

# Tái tạo service theo model mới, giữ named volumes:
docker compose up -d --force-recreate SERVICE
```

`SERVICE` là placeholder; thay bằng service thật. Khi chỉ đổi environment hoặc image, recreate có thể cần thiết, **nhưng không cần `down -v`**. Đừng dùng xóa dữ liệu như cách giải quyết chung cho mọi lỗi build/dependency.

## 17. CI/test: khi nào `down -v` là hợp lý?

Trong CI, mỗi job có thể cần một database/container dữ liệu **hoàn toàn tạm thời**, không lưu dữ liệu người dùng. Nếu project name duy nhất, volumes chỉ thuộc job đó và đã được kiểm tra, `down -v` có thể là lựa chọn tốt để **giải phóng dung lượng sau test**.

### Mẫu cleanup có kiểm soát

```bash
#!/usr/bin/env bash
set -eu

# CI bắt buộc cấp ID riêng cho từng job, chỉ gồm ký tự hợp lệ
# sau khi đã chuẩn hóa; không dùng tên chung cho nhiều jobs.
: "${CI_JOB_ID:?CI_JOB_ID is required for isolated cleanup}"
PROJECT="ci-vol-${CI_JOB_ID}"

cleanup() {
  # CHỈ áp dụng khi job có dữ liệu HOÀN TOÀN tạm thời,
  # không dùng external/production volumes.
  docker compose -p "$PROJECT" down --volumes
}
trap cleanup EXIT

docker compose -p "$PROJECT" config -q
docker compose -p "$PROJECT" up -d

# Chạy kiểm thử ở đây, xác nhận exit code/log/health.
docker compose -p "$PROJECT" ps
```

Đây là **khung minh họa**, không phải pipeline hoàn chỉnh; `PROJECT` phải được tạo duy nhất từ ID job đã được chuẩn hóa và file Compose phù hợp không chứa volume dữ liệu cần giữ. Trong môi trường nhiều jobs, còn cần tránh **host ports trùng nhau**, context sai, cache/registry credentials lộ và trường hợp cleanup thất bại.

Nếu job thất bại, cần **thu log/test artifact trước khi cleanup** bằng bước `always`/`finally` hoặc cơ chế tương đương của CI. `trap EXIT` chỉ hoạt động khi shell có cơ hội thực thi; mất máy/runner cứng có thể để lại volumes mồ côi, cần một chính sách dọn tài nguyên **có phạm vi và retention rõ ràng**, không dùng prune toàn daemon một cách bừa bãi.

### Khi không được dùng trong CI

**Không dùng `down -v` cho project CI nếu job đang trỏ tới database staging/prod, external volume dùng chung, shared host path hoặc volume chứa artifact cần giữ.** Tên project “ci” không tự chứng minh dữ liệu tạm và không có giá trị với người khác.

## 18. Docker Desktop, rootless và volume drivers

### Docker Desktop

Với Linux containers trên Docker Desktop, Docker volumes thường nằm **trong VM/backend storage** của Desktop. `docker volume inspect .Mountpoint` có thể chỉ một đường dẫn Linux trong VM, không phải thư mục Windows/macOS mà bạn có thể duyệt như thư mục project.

`down -v` xóa volume thông qua Docker Engine backend đó. **Không dùng File Explorer/Finder xóa trực tiếp dữ liệu trong Docker VM** nhằm “khôi phục dung lượng”, vì có thể gây hỏng storage hoặc mất dữ liệu của project khác.

### Remote Docker context

Hai daemon có thể đều có volume tên `mydb_data` nhưng lưu dữ liệu khác nhau. `docker compose down -v` tác động đến **daemon trong context hiện tại**, không phải mọi host và cũng không phải volume trên laptop nếu bạn đang kết nối remote Engine.

Kiểm tra:

```bash
docker context show
docker version
docker volume ls
```

### Volume driver khác `local`

Một named volume có thể dùng plugin/driver lưu trữ ngoài host, NFS hoặc hạ tầng cloud. `down -v` yêu cầu Engine/driver **remove volume resource**; hành vi dữ liệu vật lý bị xóa, còn tồn tại trong backend, được snapshot hay bị từ chối phụ thuộc **driver và chính sách hạ tầng**.

**Không suy ra** một volume plugin được “bảo vệ” chỉ vì data thực nằm ngoài máy chủ. Cần đọc tài liệu driver, permissions, retention và backup/snapshot policy. Ngược lại, **không suy ra** xóa resource logic luôn có nghĩa đã secure erase mọi byte trong hệ thống lưu trữ bên dưới.

### Rootless Docker

Rootless Docker có nơi lưu volume, socket và quyền quản lý khác Docker daemon rootful. `docker volume ls` ở một context rootless không bao quát volume của daemon rootful (và ngược lại). Luôn xác định **đúng Engine/context** trước khi kết luận tài nguyên tồn tại hay đã bị xóa.

## 19. Phân biệt mất dữ liệu thật với không thấy dữ liệu

Khi ứng dụng trông như mất dữ liệu sau một lần `down`, hãy điều tra trước khi chạy thêm lệnh xóa. Các nguyên nhân có thể khác nhau hoàn toàn:

| Triệu chứng | Giả thuyết | Cách kiểm tra không phá hủy |
| --- | --- | --- |
| `down` xong, `up` thấy database trống | Đổi project name/volume name, mount nhầm | `docker context show`, `docker volume ls/inspect`, `inspect .Mounts` |
| `down -v` báo xóa named volume | Volume thực sự đã bị xóa | Đọc output, `docker volume inspect`, backup/restore inventory |
| Named volume vẫn có nhưng app đọc dữ liệu cũ/sai | Gắn volume khác, app dùng directory khác | `.Mounts[].Destination` và cấu hình data directory trong image |
| Anonymous volume cũ còn nhưng app mới không thấy file | `down` không xóa nhưng `up` cấp anonymous mới | So sánh `ANON_BEFORE` và `ANON_AFTER`, mount lại volume cũ chỉ đọc |
| Dữ liệu `/app/cache` mất sau `down` | File nằm trong writable layer | Xem mount list và đường dẫn ghi của ứng dụng |
| File tmpfs mất sau restart | Bản chất tmpfs không bền vững | Kiểm tra `tmpfs` mount, lifecycle và logs |
| Bind mount file không còn | File host bị xóa/sửa, không phải `down -v` tự xóa | Kiểm tra chính đường dẫn source host, backup, audit |
| `down -v` thất bại khi remove volume | Một container khác còn sử dụng volume hoặc driver lỗi | `docker ps -a`, volume inspect, daemon logs, driver status |
| `down -v` không xóa external volume | `external: true` được cấu hình đúng | `docker compose config`, resource name, mount metadata |
| Dùng `name: db-data` nhưng `down -v` vẫn xóa | Có `name` nhưng không có `external: true` | Xem top-level volume definition; phân biệt tên với ownership |
| `docker volume ls` có nhiều volume ID ngẫu nhiên | Anonymous volumes mồ côi | Kiểm kê mount history, containers tham chiếu và ownership |
| Database vừa `up` đã healthy nhưng không có record cũ | Khởi tạo data directory mới | Kiểm tra database/schema/data, không chỉ health status |
| Chạy local thấy volume, CI không thấy | Sai Docker context/daemon | `docker context show` ở cả hai nơi |
| `docker volume prune` dọn xong phát hiện không có backup | Dọn vượt phạm vi project | Dừng thay đổi, tìm backup/snapshot; không tạo thêm dữ liệu lên thiết bị gốc |

### Đừng chỉ dựa vào tên container

Compose có thể recreate container khi image/config thay đổi. Container ID và IP thay đổi là bình thường; named volume có thể được gắn lại hoặc không tùy model. Phải so sánh **Docker context → project → container ID → `Mounts[].Name` / `Destination` → nội dung trên volume**, rồi mới kết luận mất dữ liệu.

### Không coi `docker volume inspect` là công cụ đọc nội dung

`docker volume inspect` hiển thị metadata như Name, Driver, Mountpoint, Labels, Scope; nó **không liệt kê file bên trong volume**. Để kiểm tra nội dung, mount volume vào container đọc-only được phép, như:

```bash
# Chỉ với named volume đã xác minh là của lab:
docker run --rm \
  --mount type=volume,source=ps008-external-keep,target=/data,readonly \
  alpine:3.23 ls -la /data
```

Trên Docker Desktop, đừng tìm cách sửa trực tiếp thư mục Mountpoint nội bộ trong VM để “kiểm tra nhanh”. Việc mount volume đọc-only vào container chẩn đoán phù hợp hơn.

## 20. Quy trình ứng cứu sau khi ai đó lỡ chạy `down -v`

Nếu phát hiện `down -v` đã chạy nhầm trên hệ thống có dữ liệu quan trọng, ưu tiên **ngăn gây mất mát thêm và xác định trạng thái**, không cố gắng khôi phục bằng lệnh ngẫu nhiên.

1. **Dừng các thao tác ghi/xóa tiếp theo** trên daemon/storage liên quan. Không chạy `up` liên tục tạo dữ liệu mới vào volume trống nếu có thể ảnh hưởng điều tra/khôi phục.
2. **Ghi lại evidence**: command đã chạy, thời điểm, terminal/CI job, Docker context, Compose files, project name, stdout/stderr và volume names.
3. **Kiểm tra resource còn tồn tại** bằng `docker volume ls`, `inspect` và danh sách containers, nhưng không dùng prune.
4. **Tìm external/bind/anonymous data còn lại**, đối chiếu đúng đường dẫn hoặc tên volume cũ. Chỉ mount readonly khi cần điều tra.
5. **Liên hệ người quản trị storage/DB** để kiểm tra snapshots, WAL, PITR, replication và backup. Nếu có data retention ở backend, tránh thay đổi có thể làm mất cơ hội phục hồi.
6. **Khôi phục sang môi trường cách ly** trước, xác minh tính nhất quán và mốc thời gian phục hồi; lựa chọn RPO/RTO được chấp nhận.
7. **Đưa ứng dụng trở lại hoạt động theo runbook**, kiểm tra record nghiệp vụ, schema, quyền, health/latency và cảnh báo.
8. **Sửa phòng ngừa tái diễn**: giới hạn quyền, quy trình duyệt, backup test, tách môi trường CI/prod và lint policy đối với các lệnh phá hủy.

### Một cơ hội cứu dữ liệu từ anonymous volume cũ

Nếu vấn đề chỉ là dữ liệu ở anonymous volume **không được gắn lại sau `down` thường**, resource `ANON_BEFORE` có thể vẫn chứa dữ liệu. Sau khi đã xác minh đúng tên theo mount trước đó:

```bash
docker volume inspect "$ANON_BEFORE"

# Đọc thử file cũ, KHÔNG ghi vào volume:
docker run --rm \
  --mount type=volume,source="$ANON_BEFORE",target=/recovery,readonly \
  alpine:3.23 cat /recovery/record.txt
```

Kỳ vọng in `anonymous-v1` nếu volume tồn tại như trong lab. Khi cần chuyển dữ liệu sang nơi khác, thực hiện **backup/copy có kiểm soát** trước khi xóa volume gốc. Lệnh trên chỉ an toàn khi resource name đến từ inventory đã xác minh, không lấy ngẫu nhiên một volume không rõ sở hữu.

**Nếu named volume đã thật sự bị xóa bởi Engine**, không có lệnh `docker compose up`, `docker volume create` hoặc `docker volume inspect` nào tự mang lại bytes cũ. Tạo một volume trống cùng tên **không phải phục hồi dữ liệu**; cần bản sao lưu/snapshot hoặc quy trình hỗ trợ từ storage backend.

## 21. Dọn tài nguyên lab mà không xóa nhầm dữ liệu người khác

Sau khi khôi phục ở Lab 6, project `ps008-volume-lab` đang chạy và có:

- Named volume `ps008-volume-lab_app-data` chứa file restore `named-v1`.
- External volume `ps008-external-keep` chứa `external-v1`.
- File bind source `bind-data/record.txt` nằm trên host.
- Anonymous volumes đã tạo ở nhiều lượt, có một số có thể **mồ côi** sau `down` không `-v`.
- File backup `backups/app-data.tgz` nằm trên host.

### Lựa chọn A — Giữ dữ liệu để học tiếp

```bash
docker compose down
docker volume inspect ps008-volume-lab_app-data
docker volume inspect ps008-external-keep
```

Lựa chọn này dừng và gỡ service/network, **giữ dữ liệu trong named/external volumes và thư mục host**. Nếu muốn kiểm thử restore thêm, đây thường là lựa chọn ít phá hủy.

### Lựa chọn B — Xóa có chủ đích dữ liệu tạm của lab

Chỉ sau khi **xác nhận tất cả tên thuộc riêng lab, đã giữ backup cần thiết và không có container khác dùng volumes**, có thể thực hiện:

```bash
# CHỈ KHI container project lab còn chạy và bạn muốn XÓA named volume:
docker compose down --volumes

# Lệnh này không xóa external volume ps008-external-keep
# hoặc thư mục host bind-data/backups.
```

Nếu bạn đã chạy `docker compose down` trước đó và containers không còn, đừng dựa vào `down -v` như một thao tác quét sạch mọi anonymous volume cũ. Hãy dùng `docker volume ls`, container history và các tên đã ghi để xác định cụ thể resource nào còn.

### Dọn đúng anonymous volume cũ

Nếu `ANON_BEFORE` vẫn là volume **đã xác minh chỉ thuộc lab** và không cần giữ dữ liệu:

```bash
docker volume inspect "$ANON_BEFORE"

# PHÁ HỦY dữ liệu trong anonymous volume cụ thể:
docker volume rm "$ANON_BEFORE"
```

Lệnh chỉ nhắm **một tên volume đã ghi lại**. Lab có thể tạo thêm anonymous volumes khác ở những lần `up/down`; ví dụ `ANON_TEMP` đã lưu trước khi restore. Chỉ dùng `docker volume inspect "$ANON_TEMP"` và `docker volume rm "$ANON_TEMP"` **nếu đã chứng minh đó là volume mồ côi riêng của lab, không cần lưu dữ liệu**. Nếu biến không có mặt trong phiên shell hiện tại hoặc tên không rõ, **đừng đoán tên để xóa**. Không dùng `docker volume prune` trên daemon chia sẻ để thay cho việc theo dõi lifecycle/ownership.

### Xử lý external volume khi kết thúc lab

Ngay cả khi external volume được tạo riêng cho lab, **Compose sẽ không tự xóa**. Nếu thực sự muốn loại bỏ nó và đã xác nhận resource này **do chính bạn tạo, không được ai khác dùng và không còn dữ liệu cần giữ**:

```bash
docker volume inspect ps008-external-keep

# TÙY CHỌN, PHÁ HỦY DỮ LIỆU EXTERNAL; KHÔNG CHẠY THEO MẶC ĐỊNH:
# docker volume rm ps008-external-keep
```

Hai thư mục `bind-data/` và `backups/` tồn tại trên host; không bị `docker compose down -v` xóa. Chỉ dọn file host riêng nếu chắc chắn backup không cần và phạm vi đường dẫn chính xác; **không chạy lệnh xóa đệ quy thiếu kiểm tra**.

## 22. Checklist trước khi thực thi `docker compose down --volumes`

- **Có thật sự cần xóa data không?** Nếu chỉ muốn khởi động lại, chọn `restart`, `stop/start` hoặc `up` phù hợp.
- **Đúng Docker context/daemon chưa?** Local, Desktop VM, remote/CI?
- **Đúng project name chưa?** Kiểm tra `-p`, `name:` và `COMPOSE_PROJECT_NAME`.
- **Đúng file Compose đã merge chưa?** Có `-f` hoặc profiles/service targets nào làm thay đổi scope?
- **Đã liệt kê named volumes thật chưa?** Dùng `docker compose config --volumes` và `docker volume inspect`.
- **Đã inspect `Mounts` của containers chưa?** Biết loại mount, Name/Source và Destination.
- **Có volume dùng chung hoặc external không?** Kiểm tra `external: true`, driver và bên sở hữu.
- **Có bind source trên host không?** Dữ liệu host không bị `-v` tự xóa nhưng có thể bị quy trình khác xóa.
- **Có anonymous volumes cũ không?** `down` thường giữ chúng nhưng không tự gắn lại; `down -v` sau không dọn tất cả volume mồ côi.
- **Có dữ liệu trong writable layer không?** `down` không `-v` vẫn xóa layer này.
- **Dữ liệu có thuộc database không?** Dừng ghi/backup nhất quán theo hướng dẫn DB, không tar nóng tùy tiện.
- **Đã có backup ngoài phạm vi xóa chưa?** Không backup vào cùng volume dự định xóa.
- **Backup đã được restore thử chưa?** Kiểm tra nội dung, schema, quyền và business records.
- **Có RPO/RTO/rollback và người phê duyệt chưa?** Áp dụng cho dữ liệu thật.
- **Có cần thu logs/artifacts trước khi cleanup CI không?** Đảm bảo cleanup khi job lỗi.
- **Đã tính tới volume driver/host storage policy chưa?** Lệnh xóa resource logic có thể khác physical retention.
- **Có chắc project không chạy chung với người khác?** Không prune toàn daemon hoặc xóa theo tiền tố mà không inspect.
- **Sau thao tác sẽ kiểm chứng gì?** Volume tồn tại hay không, mount đúng, dữ liệu nghiệp vụ và trạng thái ứng dụng.

## 23. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Hai lệnh `docker compose down` và `docker compose down --volumes` khác nhau về dữ liệu ra sao?

**Câu 2.** Trong Compose, `--volumes` và `-v` sau `down` có cùng ý nghĩa không?

**Câu 3.** Một service dùng named volume `db-data` khai báo tại top-level `volumes:`. Nếu `down -v` thành công, điều gì xảy ra với database files?

**Câu 4.** Một service dùng bind mount `./uploads:/uploads`. `down -v` có tự xóa thư mục `./uploads` trên host không? Liệu dữ liệu ở đó có tuyệt đối an toàn không?

**Câu 5.** Vì sao file nằm ở `/tmp/report.txt` trong writable layer có thể mất sau `down` bình thường dù không dùng `--volumes`?

**Câu 6.** Tại sao anonymous volume cũ có thể vẫn tồn tại sau `down` nhưng service được `up` lại không nhìn thấy file cũ?

**Câu 7.** Nếu dùng `down -v` sau một lần `down` rồi `up`, anonymous volume từ container **trước lần `down` đầu tiên** có chắc bị xóa không?

**Câu 8.** Hai khai báo sau có cùng hành vi xóa dữ liệu không? (A) `volumes: { data: { name: global-data } }` và (B) `volumes: { data: { external: true, name: global-data } }`.

**Câu 9.** `external: true` có bảo đảm volume không bị ai xóa hoặc không thể hỏng không?

**Câu 10.** `docker compose down -v` có tự xóa image đã build, external network và toàn bộ unused Docker volumes trên daemon không?

**Câu 11.** Vì sao một project mới dùng `-p demo-v2` có thể “mất” database từ project `-p demo-v1` dù chưa ai chạy `down -v`?

**Câu 12.** Lệnh `docker volume inspect` có hiển thị nội dung file của volume không? Muốn đọc file thì làm cách nào?

**Câu 13.** Vì sao cần dừng writer hoặc dùng snapshot/DB-aware backup trước khi archive một data directory?

**Câu 14.** Nếu backup file nằm trong chính named volume sắp bị xóa, sao lưu đó giúp gì sau `down -v`?

**Câu 15.** Nếu chạy `docker compose up` sau `down -v` và thấy named volume được tạo lại với **cùng tên**, có chắc bytes dữ liệu cũ đã trở lại không?

**Câu 16.** Vì sao `docker volume prune` nguy hiểm hơn việc xóa một anonymous volume đã xác minh đúng tên trên daemon dùng chung?

**Câu 17.** Khi nào `down -v` có thể chấp nhận được trong một CI job? Điều kiện với project name, volume scope và artifacts là gì?

**Câu 18.** Lệnh `docker compose rm -v` có cùng phạm vi xóa named volume với `docker compose down -v` không?

**Câu 19.** Nếu lệnh `down -v` thất bại vì volume đang được container khác dùng, ta có thể coi dữ liệu đã được bảo vệ vĩnh viễn không?

**Câu 20.** Một database trở nên healthy sau `up` nhưng mất toàn bộ records. Hãy nêu ít nhất năm bước điều tra và phục hồi ít phá hủy.

### Gợi ý đáp án

1. `down` thường giữ named và anonymous volumes; `down --volumes` còn yêu cầu xóa **named volumes khai báo trong Compose** và **anonymous volumes gắn với những container bị gỡ**.
2. Có. Trong ngữ cảnh `docker compose down`, `-v` là tên viết tắt của `--volumes`.
3. Volume bị xóa và dữ liệu lưu trong đó mất trừ khi có cơ chế backup/snapshot/phục hồi bên ngoài.
4. Không tự xóa host bind path. Nhưng ứng dụng, người vận hành, script khác hoặc sự cố filesystem vẫn có thể sửa/xóa nội dung.
5. `down` remove service container, mà writable layer thuộc vòng đời container, không phải named volume.
6. Anonymous volume có tên ngẫu nhiên; container mới thường được cấp anonymous volume khác thay vì tự nối lại volume cũ.
7. Không. Volume cũ có thể đã là orphan không gắn với container bị gỡ ở lượt `down -v` sau.
8. Không. (A) vẫn là Compose-managed volume dù có tên cố định; (B) external, Compose không xóa nó qua `down -v`.
9. Không. `external` chỉ nói về ownership lifecycle đối với Compose; administrator/storage backend vẫn có thể thay đổi hoặc xóa resource.
10. Không. `--volumes` không phải `--rmi` hay `docker volume prune`, external resources không bị xóa theo cơ chế `down`.
11. Named volume mặc định được namespace theo project name; hai project có thể tạo/gắn hai volumes khác nhau.
12. Không. `inspect` chỉ đưa metadata; muốn đọc file, mount volume vào container được phép, ưu tiên `readonly` khi điều tra.
13. Nếu ứng dụng đang ghi nhiều file/transaction, tar có thể chứa snapshot không nhất quán; cần quiesce, backup tool hoặc snapshot phù hợp.
14. Không giúp phục hồi nếu backup cùng volume bị xóa; backup phải ở nơi độc lập với phạm vi xóa.
15. Không. Cùng tên chỉ là danh tính resource, không bảo đảm dữ liệu; volume mới tạo có thể trống.
16. Prune có phạm vi daemon, có thể xóa những volumes khác không dùng ở thời điểm đó nhưng thuộc dự án cần phục hồi sau này.
17. Khi dữ liệu **hoàn toàn tạm**, project name duy nhất, không trỏ volume shared/prod, thu artifacts/logs trước, cleanup đúng scope và được phép xóa.
18. Không. `rm -v` tập trung vào anonymous volumes gắn với stopped containers, không có hành vi xóa named volumes khai báo top-level như `down -v`.
19. Không. Engine chỉ từ chối khi còn tham chiếu phù hợp; sau khi container kia biến mất, volume có thể bị xóa.
20. Dừng ghi/xóa; ghi nhận command/context/project; kiểm tra `volume ls/inspect` và mount Name; tìm volume cũ/external/bind/backup; restore sang môi trường cách ly; kiểm tra schema/records trước khi chạy lại.

## Tài liệu tham khảo chính thức

- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): `-v/--volumes`, mặc định xóa container/network, external resources và anonymous volumes.
- [Docker Docs — Define and manage volumes in Compose](https://docs.docker.com/reference/compose-file/volumes/): top-level `volumes`, `external`, `name` và cơ chế ownership.
- [Docker Docs — Docker volumes](https://docs.docker.com/engine/storage/volumes/): lifecycle, named/anonymous, mount, backup và xóa dữ liệu.
- [Docker Docs — Storage overview](https://docs.docker.com/engine/storage/): writable layers, volumes, bind mounts, tmpfs và mục đích dùng.
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): recreate, giữ/tái tạo anonymous volumes và `--renew-anon-volumes`.
- [Docker Docs — docker compose rm](https://docs.docker.com/reference/cli/docker/compose/rm/): gỡ stopped containers và ý nghĩa `-v` khác `down -v`.
- [Docker Docs — Compose quickstart: named volumes](https://docs.docker.com/compose/gettingstarted/): ví dụ dữ liệu còn sau `down/up` và reset qua `down -v`.
- [Docker Docs — docker volume rm](https://docs.docker.com/reference/cli/docker/volume/rm/): xóa một hay nhiều volumes đã xác định.
- [Docker Docs — docker volume prune](https://docs.docker.com/reference/cli/docker/volume/prune/): phạm vi xóa unused volumes và các tùy chọn nguy hiểm.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): chọn đúng local/remote daemon.
- [Docker Docs — Docker Compose CLI reference](https://docs.docker.com/reference/cli/docker/compose/): global options và kiểm tra model/đối tượng.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): parse, merge, interpolation và volume listing trước khi chạy.

**Kết luận:** `docker compose down --volumes` không phải một biến thể vô hại của `down`. Nó **gỡ container/network và xóa những Compose-managed named volumes cùng anonymous volumes gắn với container đang được gỡ**, trong khi external volume và bind host path không bị Compose xóa trực tiếp. **`down` thông thường vẫn có thể khiến ứng dụng mất dữ liệu trong writable layer hoặc không thấy anonymous volume cũ**. Luôn xác minh context, project, tên volume thực, loại mount và backup trước bất kỳ thao tác phá hủy nào; chỉ dùng `-v` khi việc hủy dữ liệu đã được quyết định có chủ đích và có kế hoạch phục hồi.





