# So sánh volume, bind mount và tmpfs theo vòng đời dữ liệu

Một ứng dụng Docker thường tạo ra nhiều loại dữ liệu có tuổi thọ khác nhau: bản ghi database phải sống qua các lần cập nhật container, mã nguồn hoặc tệp cấu hình cần được chỉnh từ máy phát triển, còn tệp tạm chỉ phục vụ một phiên xử lý. Nếu đưa tất cả vào cùng writable layer của container hoặc dùng một kiểu mount cho mọi thứ, bạn sẽ gặp ít nhất một trong các vấn đề: **mất dữ liệu khi recreate container, không đồng bộ file với host, làm lộ dữ liệu nhạy cảm hoặc tiêu thụ bộ nhớ ngoài dự kiến**.

Bài thực hành thuộc chương **Thực hành tổng hợp** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Nội dung kết nối Docker Engine, image và writable layer, Docker Compose, quyền trên filesystem, hiệu năng, giới hạn tài nguyên và an toàn vận hành để trả lời câu hỏi: **khi nào chọn Docker volume, bind mount hay tmpfs, và dữ liệu của từng loại tồn tại đến thời điểm nào?**

Chúng ta sẽ **tự tạo ba dấu mốc dữ liệu** trên một container, quan sát từ container thứ hai, sau đó lần lượt `stop`, `start`, `recreate`, `compose down` và `compose down -v`. Mỗi bước đều dự đoán trước kết quả và đọc lại dữ liệu. Cuối bài có bài tập sao lưu/khôi phục named volume, các tình huống lỗi và bảng quyết định cho database, source code, cấu hình và tệp tạm.

**Phạm vi an toàn:** chỉ chạy thí nghiệm trên Docker Engine được phép sử dụng và trong một **project Compose lab mới**, với tệp chứa các chuỗi kiểm tra giả. Không chạy `docker volume prune`, `docker system prune`, xóa volume production hoặc ghi password thật vào tệp ví dụ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa **image layer**, **container writable layer** và ba kiểu mount: `volume`, `bind`, `tmpfs`.
2. Xác định **ai sở hữu storage**: Docker daemon, filesystem của host hay bộ nhớ của Linux kernel.
3. Dự đoán điều gì xảy ra với dữ liệu khi container **stop**, **start**, **remove**, **recreate**, Compose `down` và `down -v`.
4. Phân biệt **named volume** với **anonymous volume** và hiểu khi nào một volume đủ điều kiện bị xóa.
5. Dùng Compose long syntax, `docker inspect` và `docker volume inspect` để xác minh mount type, source, destination và quyền đọc/ghi.
6. Chứng minh hai containers có thể cùng nhìn thấy một named volume/bind path, trong khi **tmpfs của mỗi container là riêng biệt**.
7. Giải thích vì sao mount có thể **che khuất dữ liệu có sẵn trong image**, và vì sao volume rỗng có thể nhận dữ liệu ban đầu từ image theo cơ chế copy-up.
8. Thực hiện backup/restore drill cho volume lab mà không truy cập trực tiếp đường dẫn quản lý nội bộ của Docker.
9. Đánh giá UID/GID, read-only mounts, remote Docker daemon, Docker Desktop, SELinux và giới hạn RAM/swap của tmpfs.
10. Thiết kế policy lưu dữ liệu cho ứng dụng nhiều container: bền, chia sẻ, chỉ đọc, tạm thời, backup, retention và cleanup.

## 1. Mô hình dữ liệu: container không đồng nghĩa ổ đĩa bền

Mỗi image được tạo bởi các layers về cơ bản là bất biến. Khi container chạy, Docker tạo **writable container layer** để ghi những thay đổi không nằm trong mount. Layer này đi theo **vòng đời container cụ thể**, không đi theo image tag hoặc Compose service name.

Nếu ứng dụng ghi `/app/results.json` vào writable layer:

- `docker stop` rồi `docker start` **cùng container**: dữ liệu trong writable layer thường còn.
- `docker rm` hoặc Compose **recreate** container: writable layer của container cũ bị hủy.
- `docker compose down`: các service containers bị xóa nên dữ liệu chỉ nằm trong writable layers mất theo.
- Image rebuild hoặc pull phiên bản mới không tự hợp nhất những thay đổi trong writable layer của container cũ vào image mới.

**Mount** cho phép một phần đường dẫn trong container trỏ ra storage khác, có lifecycle khác. Trong Linux container, ứng dụng vẫn thấy file tại một path bình thường, nhưng backend dữ liệu nằm ngoài writable layer.

~~~mermaid
flowchart TD
    A["Ứng dụng trong container"] --> P{"Ghi vào đường dẫn nào?"}
    P -->|"Không mount: /app/local.txt"| W["Container writable layer\nMất khi container bị xóa"]
    P -->|"/records"| V[("Named volume\nDocker-managed storage")]
    P -->|"/exchange"| B[("Bind mount\nHost directory/file")]
    P -->|"/scratch"| T[("tmpfs\nMemory-backed, per-container")]
    V --> VC["Còn sau remove/recreate\ncho đến khi volume bị xóa"]
    B --> BC["Theo host path\ncòn đến khi host/user xóa"]
    T --> TC["Mất khi container dừng\nkhông dùng làm backup"]
~~~

### 1.1. Cần tách bốn khái niệm

| Loại lưu trữ | Dữ liệu nằm ở đâu? | Ai quản lý chính? | Vòng đời chính |
| --- | --- | --- | --- |
| Writable container layer | Layer ghi của container trên Docker Engine | Docker Engine | **Một container cụ thể** |
| Named Docker volume | Volume backend của Docker daemon/driver | Docker + volume driver | **Volume object**, độc lập container |
| Bind mount | Đường dẫn trên filesystem của **Docker daemon host** | Host user/admin + container được cấp mount | **Host path**, độc lập container |
| tmpfs mount | Bộ nhớ của Linux kernel, gắn theo container mount | Kernel + Docker runtime | **Một phiên chạy/mount của container** |

Với Docker Desktop, daemon Linux chạy trong VM và có cơ chế chia sẻ đường dẫn từ Windows/macOS; với remote Docker daemon, bind source là đường dẫn **máy daemon**, không phải tự động là đường dẫn máy gõ CLI.

### 1.2. Dữ liệu bền không đồng nghĩa backup hoặc high availability

Named volume có thể giữ dữ liệu qua hàng chục lần recreate, nhưng vẫn mất khi volume bị xóa, disk hỏng hoặc host bị mất mà không có replication. Bind mount có thể là một thư mục chứa dữ liệu quan trọng, nhưng cũng có thể bị chỉnh trực tiếp ngoài Docker. **Cả hai đều cần backup và thử khôi phục** nếu dữ liệu có giá trị.

Ngược lại, tmpfs không phải giải pháp dữ liệu bền. Nó giảm việc ghi vào writable layer và hữu ích cho scratch data ngắn hạn; nội dung có thể đi vào swap tùy cấu hình kernel/host, nên **không cam kết bí mật tuyệt đối hoặc không bao giờ chạm disk**.

## 2. Bảng so sánh volume, bind mount và tmpfs

| Tiêu chí | Docker volume | Bind mount | tmpfs |
| --- | --- | --- | --- |
| Storage source | Docker quản lý volume object/driver | Path cụ thể trên daemon host | Memory-backed Linux filesystem |
| Dữ liệu sau `stop` | **Còn** | **Còn** | **Mất** |
| Dữ liệu sau `start` cùng container | **Còn** | **Còn** | Mount mới, trống |
| Sau `rm` / recreate container | **Còn**, nếu volume không bị xóa | **Còn**, nếu host file không bị xóa | **Mất** |
| Sau `docker compose down` | Named volume **còn** | Host path **còn** | **Mất** |
| Sau `docker compose down -v` | **Có thể bị xóa** nếu declared named volume/anonymous thuộc phạm vi | **Không bị Docker xóa path** | Đã mất khi dừng |
| Hai containers cùng đọc dữ liệu | Có thể mount chung volume | Có thể bind chung path | **Không** chia sẻ cùng một tmpfs mount |
| Host chỉnh file dễ dàng | Không nên chỉnh trực tiếp Docker mountpoint | **Có**, qua host path | Không như một host file bình thường |
| Dùng với remote daemon | Volume trên phía daemon/driver | Path thuộc **remote daemon host** | tmpfs của kernel trên runtime host |
| Tác động RAM | Chủ yếu disk/backend, có page cache | Chủ yếu disk/backend, có page cache | **Tính vào memory cgroup limit** |
| Permission | UID/GID/mode, volume ownership | UID/GID/mode/host policy, SELinux | Mode/UID/GID/mount options |
| Thích hợp | Database data, uploads, durable app state | Dev source, host-managed config, shared host files | Scratch, session intermediates, temp files |
| Nguy cơ chính | Xóa nhầm volume, host/node locality | Ghi nhầm host, path phụ thuộc máy | Mất dữ liệu, OOM, swap |

**Điểm dễ nhầm:** cụm từ “persistent mount” không có nghĩa một named volume có thể được truy cập từ **mọi Docker node**. Local driver thông thường gắn với một Docker host. Khi Swarm scheduler chuyển task sang node khác, cần chiến lược storage riêng, không chỉ đổi `driver: local` sang một tên đẹp hơn.

### 2.1. Ba câu hỏi chọn mount

1. Dữ liệu có **phải còn sau khi container bị xóa** không? Nếu có, không để trong writable layer hoặc tmpfs.
2. Dữ liệu có **phải được sửa/đọc trực tiếp từ host** không? Nếu có, bind mount thường phù hợp hơn volume.
3. Dữ liệu có **chắc chắn bỏ được khi dừng container** không? Nếu có và cần hạn chế disk I/O, cân nhắc tmpfs với size/quota phù hợp.

Sau ba câu hỏi đó còn phải xem bảo mật, backup, portability, phân tán, performance và quyền truy cập. Không có một kiểu mount “tốt nhất cho mọi đường dẫn”.

## 3. Cú pháp CLI và Compose: phân biệt source, target, type

### 3.1. docker run --mount: cú pháp rõ ràng

~~~bash
# Named volume: tự tạo nếu chưa có; source là tên volume
docker run --rm \
  --mount type=volume,source=example-data,target=/records \
  alpine:3.21 sh -c 'echo sample > /records/a.txt'

# Bind: source là đường dẫn tuyệt đối trên Docker daemon host
docker run --rm \
  --mount type=bind,source=/absolute/host/path,target=/exchange,readonly \
  alpine:3.21 ls /exchange

# tmpfs: không có source là tên volume hoặc path trên host
docker run --rm \
  --mount type=tmpfs,target=/scratch,tmpfs-size=16777216 \
  alpine:3.21 sh -c 'echo temp > /scratch/temp.txt; cat /scratch/temp.txt'
~~~

Ba lệnh dùng đường dẫn/tên **minh họa**; đừng chạy chúng như một nhóm vô điều kiện trên host dùng chung. Đặc biệt `/absolute/host/path` phải tồn tại trước khi bind bằng `--mount`; lệnh sẽ thất bại nếu source không tồn tại.

### 3.2. -v có ba nghĩa tùy phần source

~~~bash
# Named volume
docker run --rm -v example-data:/records alpine:3.21 ls /records

# Anonymous volume: không có tên source, chỉ khai báo container target
docker run --rm -v /records alpine:3.21 ls /records

# Bind mount: source là host path
docker run --rm -v /absolute/host/path:/exchange:ro alpine:3.21 ls /exchange
~~~

Với short syntax `--volume/-v`, một host path không tồn tại **có thể bị Docker tạo thành thư mục**; điều này dễ che khuất tệp mong đợi hoặc tạo nhầm path. Với long `--mount type=bind`, source không tồn tại thường gây lỗi rõ hơn.

**Không nhầm:** `docker run -v /records` là **anonymous volume**, không phải bind mount vào `/records` trên host. Trong khi `docker run -v example-data:/records` dùng named volume `example-data`.

### 3.3. Compose long syntax làm rõ quyền và tránh host path typo

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sleep", "86400"]
    volumes:
      - type: volume
        source: records
        target: /records
      - type: bind
        source: ./shared
        target: /exchange
        read_only: true
        bind:
          create_host_path: false
      - type: tmpfs
        target: /scratch
        tmpfs:
          size: 16777216

volumes:
  records:
~~~

`create_host_path: false` giúp tránh **tự tạo** thư mục host khi đường dẫn bind bị gõ sai. `read_only: true` chỉ ngăn container ghi qua mount này, không ngăn host/user khác sửa file nguồn. Long syntax được dùng trong lab chính bên dưới.

### 3.4. Bind mount và tmpfs không phải named volumes

Đừng khai báo một `tmpfs` như:

~~~yaml
volumes:
  scratch:
    driver: local
~~~

rồi nghĩ đây là RAM filesystem. Đó là một **Docker volume** sử dụng `local` driver trừ khi cấu hình driver options khác có chủ đích; không tự biến thành container tmpfs. Cách tường minh là khai báo `type: tmpfs` ở service mount hoặc `tmpfs:` của service.

**Không tạo database volume rồi chuyển sang tmpfs** chỉ vì muốn benchmark nhanh nếu dữ liệu cần tồn tại. Trường `type` quyết định trực tiếp vòng đời.

## 4. Chuẩn bị lab: hai containers, ba loại mount, một nguồn dữ liệu

Lab sử dụng hai service `primary` và `observer` trong cùng Compose project `storage-lab`:

- `primary` được ghi vào `/records` (named volume), `/exchange` (bind mount) và `/scratch` (tmpfs).
- `observer` đọc **cùng** named volume và host bind path ở chế độ **read-only**, nhưng có **tmpfs riêng**.
- Cả hai chạy `sleep` foreground để thao tác `docker compose exec` nhiều lần mà không phải rebuild image.
- Không publish port, không mount Docker socket, không dùng `--privileged` và không có credential thật.

**Giới hạn:** ví dụ dùng container `alpine:3.21` với user mặc định của image (root) để tập trung vào storage lifecycle; đây **không phải** cấu hình hardening cho production. Sau lab sẽ có mục riêng hướng dẫn non-root, ownership và mount options.

### 4.1. Kiểm tra môi trường trước khi tạo tài nguyên

Các lệnh shell trong lab dành cho **POSIX shell** (Linux, macOS Terminal hoặc Bash/WSL khi dùng Docker Desktop Windows). Trong PowerShell/cmd, cú pháp `$(pwd)`, quoting và `mkdir -p` cần điều chỉnh. Container vẫn chạy Linux Alpine dù CLI được gọi từ macOS/Windows.

~~~bash
docker context show
docker version
docker compose version
docker info --format '{{.OSType}}/{{.Architecture}}'
docker compose ls --all
docker volume ls --filter "label=com.docker.compose.project=storage-lab"
~~~

Chỉ chạy khi bạn biết chính xác **Docker daemon/context** đang kết nối là môi trường lab. Nếu project `storage-lab` hoặc volume có nhãn/tên tương ứng **đã tồn tại**, chọn một project name khác và thay đồng bộ trong toàn bài; **không xóa tài nguyên đang có** để lấy lại tên.

### 4.2. Tạo thư mục lab riêng trên host

~~~bash
mkdir -p storage-lifecycle-lab/shared storage-lifecycle-lab/backup
cd storage-lifecycle-lab
printf 'host-seed\n' > shared/from-host.txt
~~~

Cấu trúc:

~~~text
storage-lifecycle-lab/
├── compose.yaml
├── shared/
│   └── from-host.txt
└── backup/
~~~

**Điểm quan trọng:** thư mục `shared/` phải tồn tại trước vì ta dùng `bind.create_host_path: false`. Nếu Docker Engine là remote Linux host, bind source `./shared` được resolve thành host path của **daemon**; client không tự chuyển thư mục từ laptop sang remote daemon. Hãy dùng local Docker/ Docker Desktop lab cho ví dụ này.

### 4.3. File compose.yaml hoàn chỉnh

~~~yaml
services:
  primary:
    image: alpine:3.21
    command: ["sleep", "86400"]
    volumes:
      - type: volume
        source: records
        target: /records
      - type: bind
        source: ./shared
        target: /exchange
        bind:
          create_host_path: false
      - type: tmpfs
        target: /scratch
        tmpfs:
          size: 16777216

  observer:
    image: alpine:3.21
    command: ["sleep", "86400"]
    volumes:
      - type: volume
        source: records
        target: /records
        read_only: true
      - type: bind
        source: ./shared
        target: /exchange
        read_only: true
        bind:
          create_host_path: false
    tmpfs:
      - /scratch:size=16m

volumes:
  records:
    labels:
      lesson.storage: "lifecycle-lab"
~~~

**Giải thích cấu hình:**

1. Top-level `volumes.records` khai báo **named volume** thuộc Compose project, mặc định dùng Docker local driver nếu không khai báo khác.
2. `primary` và `observer` mount **cùng named volume** ở `/records`; `observer` chỉ được đọc.
3. `./shared` là thư mục tương đối với Compose project/file context, được mount vào `/exchange` của cả hai containers; `observer` nhận bind mount `read_only`.
4. `primary` có tmpfs long syntax `type: tmpfs` với giới hạn kích thước **16 MiB** (16777216 bytes).
5. `observer` có tmpfs theo service shorthand, cũng ở `/scratch` và giới hạn 16 MiB, nhưng đó là **tmpfs instance khác**.
6. Lệnh `sleep 86400` giúp container còn Running một thời gian để học viên điều khiển; **không dùng sleep để thay cho application process trong production**.
7. Không mount đường dẫn ngoài project như `/etc`, `/var/lib/docker` hoặc Docker socket vì không cần để chứng minh lifecycle.

### 4.4. Kiểm tra Compose đã parse đúng

~~~bash
docker compose -p storage-lab config --quiet
docker compose -p storage-lab config
~~~

Trong output, đối chiếu `type`, `source`, `target`, `read_only`, `create_host_path`, `tmpfs.size` và volume `records`. Với file ví dụ này không có secrets; ở dự án thật, `docker compose config` có thể in environment/secret values, nên chỉ thu thập/đính kèm output sau khi che dữ liệu nhạy cảm.

Nếu parser báo không hỗ trợ một tùy chọn tmpfs/long bind, kiểm tra `docker compose version` và tài liệu Compose tương ứng; không âm thầm bỏ `read_only` hay đổi sang một mount khác có vòng đời khác.

### 4.5. Khởi chạy hai containers

~~~bash
docker compose -p storage-lab up -d
docker compose -p storage-lab ps -a
docker compose -p storage-lab logs --tail 20
~~~

Kỳ vọng `primary` và `observer` ở trạng thái `running`. Lần đầu có thể Docker pull `alpine:3.21` từ registry. **Không chạy trên Engine chứa dữ liệu production chỉ vì image nhỏ**: hành vi bind/volume được thực thi trên daemon hiện kết nối.

Docker sẽ tạo volume với tên Compose-scoped (thường là `storage-lab_records`), nhưng đừng đoán khi project name thay đổi; hãy xem inventory:

~~~bash
docker volume ls --filter "label=com.docker.compose.project=storage-lab"
docker volume inspect storage-lab_records
~~~

Trong trường hợp đã chọn project name khác, thay `storage-lab_records` bằng tên volume thực tế được `docker volume ls` trả về.

### 4.6. Xác minh ba mounts từ container inspect

~~~bash
docker compose -p storage-lab ps -q primary
docker inspect --format '{{json .Mounts}}' \
  "$(docker compose -p storage-lab ps -q primary)"
~~~

Trong JSON inspect, tìm:

| Mount destination | Kiểu mong đợi | Điều cần lưu |
| --- | --- | --- |
| `/records` | `volume` | Volume name/source thuộc Engine |
| `/exchange` | `bind` | Host source path đã resolve |
| `/scratch` | `tmpfs` | Không có named volume/host source |

Tùy cách Docker/Compose biểu diễn tmpfs (HostConfig/inspect version), có thể cần xem thêm `.HostConfig.Tmpfs` hoặc `.HostConfig.Mounts`; **không** dùng chỉ một trường rồi kết luận tmpfs không tồn tại. Trường `Mounts` và thông tin HostConfig cho phép đối chiếu thực tế từ Engine.

**Chú ý:** `docker volume inspect` có thể cho biết một path nội bộ của Docker daemon. **Không chỉnh/xóa trực tiếp path đó** để học lifecycle; sử dụng volume API hoặc container mount.

## 5. Bước thử 1: ghi cùng lúc vào ba nơi

### 5.1. Tạo ba dấu mốc trong primary

~~~bash
docker compose -p storage-lab exec -T primary sh -c '
  set -eu
  printf "volume-alpha\n" > /records/persist.txt
  printf "bind-alpha\n" > /exchange/shared.txt
  printf "tmpfs-alpha\n" > /scratch/ephemeral.txt
  printf "layer-alpha\n" > /layer-only.txt
  echo "PRIMARY WRITE:"
  cat /records/persist.txt /exchange/shared.txt /scratch/ephemeral.txt /layer-only.txt
'
~~~

Bốn file kiểm tra:

| File trong container | Backend | Ý nghĩa |
| --- | --- | --- |
| `/records/persist.txt` | Named volume | Durable across container recreation |
| `/exchange/shared.txt` | Host bind path `./shared/shared.txt` | Host và containers khác thấy được |
| `/scratch/ephemeral.txt` | tmpfs riêng của primary | Mất khi primary dừng |
| `/layer-only.txt` | Writable container layer | Còn khi stop/start **cùng container**, mất khi recreate |

File thứ tư giúp thấy **writable layer khác tmpfs**. Cả hai đều không thích hợp làm nguồn dữ liệu bền qua recreate, nhưng chúng có hành vi khác nhau khi chỉ stop/start.

### 5.2. Kiểm tra host bind mount từ bên ngoài Docker

Ngay trong thư mục lab:

~~~bash
cat shared/from-host.txt
cat shared/shared.txt
printf 'host-second\n' > shared/edited-by-host.txt
~~~

File `shared.txt` do `primary` ghi phải hiện trên host (trong môi trường có bind sharing được cấu hình đúng). Sau đó đọc file host mới từ `primary`:

~~~bash
docker compose -p storage-lab exec -T primary \
  cat /exchange/edited-by-host.txt
~~~

Đây là thuộc tính quan trọng của **bind mount**: host và container truy cập cùng dữ liệu theo path được liên kết. Tính năng này rất tiện cho source code hot reload hay cấu hình dev, nhưng cũng đồng nghĩa app trong container có thể sửa/xóa tệp host nếu mount cho phép ghi.

### 5.3. Observer thấy volume và bind, nhưng không thấy tmpfs của primary

~~~bash
docker compose -p storage-lab exec -T observer sh -c '
  set -eu
  echo "SHARED VOLUME:"
  cat /records/persist.txt
  echo "SHARED HOST BIND:"
  cat /exchange/shared.txt /exchange/edited-by-host.txt
  if test -e /scratch/ephemeral.txt; then
    echo "UNEXPECTED: tmpfs from primary is visible"
    exit 1
  else
    echo "EXPECTED: observer tmpfs has no primary file"
  fi
'
~~~

Kỳ vọng observer đọc được `volume-alpha` và `bind-alpha` nhưng **không thấy** `/scratch/ephemeral.txt`. Hai containers đều có path `/scratch`, nhưng **cùng tên path không có nghĩa cùng memory filesystem**.

Thử tạo dấu mốc riêng trong observer:

~~~bash
docker compose -p storage-lab exec -T observer \
  sh -c 'printf "tmpfs-observer\n" > /scratch/observer-only.txt'

docker compose -p storage-lab exec -T primary \
  sh -c 'test ! -e /scratch/observer-only.txt && echo isolated'
~~~

Đây là phép chứng minh **isolation** của tmpfs, không chỉ là tmpfs mất sau khi container stop.

### 5.4. Read-only không có nghĩa dữ liệu không thay đổi



Observer mount volume và bind read-only nên **không thể ghi qua chính các mounts đó**, ví dụ:

~~~bash
# Dự kiến lỗi permission / read-only filesystem; chỉ thử trong lab.
docker compose -p storage-lab exec -T observer \
  sh -c 'printf "should-fail\n" > /records/deny.txt'
~~~

Lệnh dự kiến trả exit code khác 0; đó là **kết quả hợp lệ của bài thử**, không phải Docker hỏng. Tuy nhiên nếu `primary` hoặc host ghi vào source, observer vẫn có thể nhìn thấy **nội dung đã cập nhật**. `read_only` là giới hạn **quyền ghi theo mount**, không phải snapshot bất biến.

### 5.5. Quan sát bằng lệnh chỉ đọc

~~~bash
docker compose -p storage-lab ps -a
docker volume ls --filter "label=com.docker.compose.project=storage-lab"
docker system df -v
~~~

`docker system df -v` giúp thấy Docker-managed objects/storage, nhưng **không** đo đầy đủ host bind-mounted filesystems hoặc lượng dữ liệu tmpfs đang chiếm RAM theo cách bạn cộng trực tiếp với Docker volume sizes. Dùng thêm `docker stats` và công cụ OS nếu cần kiểm tra memory/disk thực.

## 6. Bước thử 2: stop và start **cùng container**

### 6.1. Dự đoán trước

Nếu bạn chỉ dừng `primary` rồi khởi động **cùng container** (chưa xóa/recreate):

| Dấu mốc | Dự đoán sau stop/start |
| --- | --- |
| `/records/persist.txt` | **Còn**, vì nằm trên named volume |
| `/exchange/shared.txt` | **Còn**, vì là host bind path |
| `/scratch/ephemeral.txt` | **Mất**, vì tmpfs được tháo khi container dừng |
| `/layer-only.txt` | **Còn**, vì writable layer của **cùng container** vẫn tồn tại |
| `observer:/scratch/observer-only.txt` | **Còn** nếu observer vẫn Running và không bị recreate |

Sự khác biệt giữa `/scratch` và `/layer-only.txt` là mục tiêu của bước này: **tmpfs khác writable layer**, dù cả hai đều không sống qua việc xóa container.

### 6.2. Ghi nhận container ID trước khi stop

~~~bash
docker compose -p storage-lab ps -q primary
docker compose -p storage-lab ps -q observer
~~~

Ghi lại ID của `primary`. Sau đó:

~~~bash
docker compose -p storage-lab stop primary
docker compose -p storage-lab ps -a
docker compose -p storage-lab start primary
docker compose -p storage-lab ps -a
docker compose -p storage-lab ps -q primary
~~~

Kỳ vọng ID của `primary` **không đổi**: `start` khởi động lại container đã tồn tại. Trong lab, `sleep` sẽ chạy lại; ở ứng dụng thật, điều này cũng chạy lại startup logic/initializers nên phải đánh giá side effects.

### 6.3. Đọc lại cả bốn dấu mốc

~~~bash
docker compose -p storage-lab exec -T primary sh -c '
  set -eu
  echo "volume:"; cat /records/persist.txt
  echo "bind:"; cat /exchange/shared.txt
  echo "writable layer:"; cat /layer-only.txt
  if test -e /scratch/ephemeral.txt; then
    echo "UNEXPECTED: old tmpfs marker survived stop/start"
    exit 1
  else
    echo "EXPECTED: tmpfs marker was lost"
  fi
'
~~~

Kiểm tra thêm:

~~~bash
docker compose -p storage-lab exec -T observer \
  cat /scratch/observer-only.txt
~~~

Observer chưa bị stop/recreate nên tmpfs **của observer** vẫn có nội dung. Điều này chứng minh tmpfs là dữ liệu **gắn với một phiên container**, không phải tài nguyên chung của project.

### 6.4. Khi nào kết quả có thể khác?

Nếu container bị thay thế ngoài ý muốn bởi Compose do config thay đổi, ID có thể khác; hãy kiểm tra `docker compose ps -q` để xác định bạn đang thật sự test **start cùng container** hay recreate. Nếu ứng dụng chính chủ động xóa file lúc startup, dữ liệu bị xóa do **logic ứng dụng**, không phải bản thân volume/bind mount không bền.

**Kết luận bước 2:** `stop/start` giữ writable layer và mounts bền, nhưng reset tmpfs. Đừng nói chung chung “mọi dữ liệu ngoài volume mất khi restart” — writable layer có thể còn trên **cùng container**, nhưng không đáng tin cho deploy/recreate.

## 7. Bước thử 3: recreate container **không xóa volume**

### 7.1. Recreate khác restart

`docker compose up --force-recreate` yêu cầu Compose tạo lại container, trong khi `docker compose restart` chỉ restart các containers hiện có. Recreate có thể xảy ra khi:

- Image/tag mới được pull hoặc build.
- Compose thay đổi command/environment/mounts.
- Operator yêu cầu `--force-recreate`.
- Một orchestration system thay task/pod/container do rollout/failure.

**Phép thử này xóa writable layer của primary**. Chỉ làm với container lab, không dùng trên service có dữ liệu chưa chuyển vào mount bền.

### 7.2. Ghi nhận ID trước khi recreate

~~~bash
docker compose -p storage-lab ps -q primary
docker compose -p storage-lab up -d --force-recreate primary
docker compose -p storage-lab ps -q primary
~~~

Kỳ vọng ID của `primary` **thay đổi**. Named volume `records` vẫn được mount vào container mới; bind path `./shared` vẫn trỏ tới cùng host directory; tmpfs mới được tạo trống. Observer không cần bị recreate trong ví dụ.

### 7.3. Đọc kết quả sau recreate

~~~bash
docker compose -p storage-lab exec -T primary sh -c '
  set -eu
  cat /records/persist.txt
  cat /exchange/shared.txt

  if test -e /scratch/ephemeral.txt; then
    echo "UNEXPECTED: old tmpfs marker exists"
    exit 1
  fi
  if test -e /layer-only.txt; then
    echo "UNEXPECTED: old writable layer marker exists"
    exit 1
  fi
  echo "EXPECTED: volume and bind survived; tmpfs and writable layer did not"
'
~~~

| Vị trí | Sau recreate primary |
| --- | --- |
| Named volume | **Còn dữ liệu** |
| Bind mount | **Còn dữ liệu** |
| tmpfs | **Không còn dữ liệu cũ** |
| Writable layer | **Không còn dữ liệu cũ** |

Trong ứng dụng có Dockerfile, file có sẵn trong **image gốc** vẫn có thể xuất hiện trong container mới; chúng không phải dữ liệu cũ của writable layer. Đừng nhầm một `COPY config.yaml` nằm trong image với một tệp application đã tạo rồi bị xóa theo container cũ.

### 7.4. Một biến thể: container bị crash và Docker tạo task mới

Trong Docker Swarm hoặc orchestration khác, khi task được schedule lại sang node khác, named volume `local` **không tự di chuyển dữ liệu** theo task. Lab Compose này chạy trên **một Engine**, nên kết quả “volume còn sau recreate” không chứng minh data portability/HA trên nhiều nodes.

Nếu ứng dụng chạy trên nhiều hosts, cần kiểm tra storage driver, replication, access modes, database design và backup/restore, không dựa đơn giản vào chữ `volumes:`.

## 8. Bước thử 4: docker compose down, rồi up

### 8.1. Down mặc định xóa những gì?

Với project này:

~~~bash
docker compose -p storage-lab down
~~~

Theo Docker Compose CLI, `down` mặc định dừng và remove service containers cùng các networks phù hợp của project. **Named volumes khai báo trong top-level `volumes:` không bị xóa mặc định.** Anonymous volumes cũng không được xóa mặc định, nhưng vì thiếu stable name nên lần `up` tiếp theo không tự gắn lại volume cũ theo cách dự đoán được.

Bind host path `./shared` không bị Compose xóa. tmpfs biến mất ngay khi containers bị dừng. Writable layers của các containers bị xóa.

### 8.2. Kiểm tra sau down khi không có container

~~~bash
docker compose -p storage-lab ps -a
docker volume ls --filter "label=com.docker.compose.project=storage-lab"
docker volume inspect storage-lab_records
cat shared/shared.txt
~~~

Expected:

- Không còn hai service containers `primary`/`observer` của project.
- Volume `storage-lab_records` vẫn tồn tại, chứa `persist.txt`.
- File `shared/shared.txt` trên host vẫn tồn tại.
- Không thể `docker compose exec primary` nữa vì container đã bị remove.
- Không có `tmpfs` của containers cũ để xem lại.

Không cần truy cập thẳng volume mountpoint của Docker để xác minh data; khi `up` lại, container mới sẽ đọc được.

### 8.3. Up lại và đọc dữ liệu

~~~bash
docker compose -p storage-lab up -d
docker compose -p storage-lab exec -T primary sh -c '
  set -eu
  cat /records/persist.txt
  cat /exchange/shared.txt
  test ! -e /scratch/ephemeral.txt
  test ! -e /layer-only.txt
  echo "EXPECTED after down/up"
'
~~~

**Điểm đã chứng minh:** named volume sống qua **xóa toàn bộ containers** trong Compose project, còn bind data sống vì file thuộc host filesystem, không thuộc project object. tmpfs và writable layer không thể khôi phục từ việc `up` lại.

### 8.4. Down có thể không xóa external resources

Trong Compose, resource đánh dấu `external: true` (ví dụ một named volume được tạo/sở hữu bởi hệ thống khác) **không** bị `docker compose down` hoặc `down -v` xóa theo cơ chế đó. Nhưng bạn phải kiểm tra ownership/scope và không trông cậy chỉ vào một flag để bảo vệ dữ liệu thật.

Ví dụ khái niệm:

~~~yaml
volumes:
  production_data:
    external: true
    name: managed-by-platform
~~~

Đây **không phải** file lab. Cấu hình external nghĩa Compose dùng volume có sẵn, không tự tạo hoặc chịu trách nhiệm lifecycle của nó. **External không thay cho backup/ACL/access management**; người có quyền Docker volume rm vẫn có thể thao tác ở ngoài Compose.

## 9. Bảng sự kiện vòng đời dữ liệu đã kiểm chứng

Giả sử file đã được tạo một lần và application **không tự sửa/xóa** file khi khởi động:

| Sự kiện | Writable layer | Named volume | Bind mount | tmpfs |
| --- | --- | --- | --- | --- |
| Process tiếp tục chạy | Còn | Còn | Còn | Còn |
| `docker stop` | Còn trong container đã dừng | Còn | Còn | **Mất** |
| `docker start` cùng container | Còn | Còn | Còn | Mount trống mới |
| `docker restart` cùng container | Còn | Còn | Còn | Mount trống mới |
| `docker rm` container, không xóa volume | **Mất** | Còn | Còn | Mất |
| `docker compose up --force-recreate` | **Mất** | Còn | Còn | Mất |
| `docker compose down` | **Mất** | Còn | Còn | Mất |
| `docker compose down -v` | Mất | **Named volume declared có thể bị xóa** | Còn | Mất |
| `docker volume rm NAME` khi unused | Không liên quan | **Bị xóa** | Không liên quan | Không liên quan |
| Host user xóa thư mục bind | Không liên quan | Không liên quan | **Mất** | Không liên quan |
| Host reboot | Không có container chạy; dữ liệu layer tùy container còn tồn tại sau khởi động lại | Còn nếu disk/driver còn | Còn nếu filesystem còn | **Mất** |
| Disk/host hỏng hoàn toàn | Có thể mất | **Có thể mất** | **Có thể mất** | Mất |

**Chữ “còn” không cam kết database consistent** nếu đang ghi khi mất điện, host bị lỗi filesystem hoặc ứng dụng flush không đúng. Một file còn hiện diện sau restart khác với bảo đảm transactional durability.

### 9.1. Vòng đời là hàm của đối tượng sở hữu

~~~text
Writable layer: container ID
Named volume:   volume name/ID + driver + host/backend
Bind mount:     host path + host filesystem
tmpfs:          container mount instance / runtime session
~~~

Nếu muốn dự đoán có mất data hay không, hãy hỏi **“đối tượng sở hữu thực sự có bị xóa/mất không?”** chứ không hỏi mỗi câu “container còn running không?”.

## 10. Bước thử 5: backup named volume và thực hiện restore drill

### 10.1. Vì sao phải backup trước khi minh họa down -v?

Named volume là storage bền nhưng **không phải backup**. Nếu xóa volume, dữ liệu trong volume không có nút Undo của Docker. Trước khi học viên chạy thử một lệnh xóa volume, ta tạo một archive của **volume lab** và **thử restore sang một volume khác**, rồi mới xác định có đủ điều kiện thực hiện bước phá hủy.

Không backup dữ liệu database thật bằng cách tar volume trong khi database vẫn đang ghi: archive có thể chứa snapshot không nhất quán. Với PostgreSQL/MySQL/SQLite hoặc hệ quản trị khác, dùng phương pháp **database-aware backup/snapshot** và thử khôi phục đúng nghiệp vụ.

### 10.2. Đảm bảo không ai đang ghi volume lab

~~~bash
docker compose -p storage-lab ps -a
docker compose -p storage-lab stop
docker volume inspect storage-lab_records
~~~

Trong lab, cả hai containers chỉ `sleep` và ta đã ghi file hoàn tất, nên dừng chúng trước khi tạo archive cho thấy quy trình lấy snapshot đơn giản. Một volume có thể bị **những containers khác** sử dụng ngoài Compose project; trong tình huống đó cần xác minh mọi writer đã dừng/đồng bộ, không chỉ gọi `compose stop`.

### 10.3. Tạo archive qua một helper container read-only

Thư mục `backup/` đã được tạo ở bước đầu. Trên shell POSIX, tại **đúng thư mục lab**, dùng:

~~~bash
docker run --rm \
  --mount type=volume,source=storage-lab_records,target=/source,readonly \
  --mount type=bind,source="$(pwd)/backup",target=/backup \
  alpine:3.21 \
  sh -c 'tar -C /source -czf /backup/records.tar.gz .'

ls -lh backup/records.tar.gz
~~~

**Những gì xảy ra:**

- Helper container mount source named volume dưới dạng **read-only** ở `/source`, tránh ghi nhầm.
- `/backup` là bind mount tới thư mục backup **trên host**, nên archive còn sau khi helper container `--rm`.
- `tar` đóng gói files, bao gồm `persist.txt` trong volume lab.
- Helper chỉ tồn tại trong thời gian chạy lệnh, không cần Docker socket mount hoặc quyền privileged.

Nếu gặp lỗi “invalid mount config for type bind”, kiểm tra `$(pwd)` đang trỏ đúng thư mục lab, daemon có chạy local/ Docker Desktop file sharing, và host backup path tồn tại. Không sửa bằng cách mount toàn bộ root filesystem vào container.

### 10.4. Khôi phục thử vào **volume mới**, không ghi đè volume đang dùng

Trước tiên kiểm tra chưa có volume tên `storage-lab-restorecheck`:

~~~bash
docker volume ls --filter "name=storage-lab-restorecheck"
~~~

Nếu đã tồn tại, chọn tên khác; không tái sử dụng/xóa volume chưa xác định owner. Nếu tên còn trống:

~~~bash
docker volume create storage-lab-restorecheck

docker run --rm \
  --mount type=volume,source=storage-lab-restorecheck,target=/restore \
  --mount type=bind,source="$(pwd)/backup",target=/backup,readonly \
  alpine:3.21 \
  sh -c 'set -eu; tar -C /restore -xzf /backup/records.tar.gz; \
         grep -Fx "volume-alpha" /restore/persist.txt'
~~~

Kỳ vọng lệnh `grep` tìm đúng `volume-alpha` và trả exit code 0. Đây là một **restore drill** tối thiểu cho một file: nó chứng minh archive có nội dung mong đợi và mount được trong volume khác. Với dữ liệu thật, còn phải có checksums, kiểm tra ACL/ownership, consistency và kiểm thử ứng dụng khởi động với dữ liệu restore.

### 10.5. Dọn volume chỉ dùng cho restore test

Sau khi helper container đã tự xóa và xác minh đúng volume thử nghiệm:

~~~bash
docker volume inspect storage-lab-restorecheck
docker volume rm storage-lab-restorecheck
~~~

**Chỉ xóa volume restorecheck mới tạo**, không xóa `storage-lab_records`. Lệnh `volume rm` không phải thao tác “dọn tất cả volumes”; nó nhắm tới **một object đích danh**.

### 10.6. Nối lại containers lab sau backup

~~~bash
docker compose -p storage-lab start
docker compose -p storage-lab exec -T primary \
  cat /records/persist.txt
~~~

Kỳ vọng file vẫn có `volume-alpha`. Chỉ khi đã thấy backup archive và restore drill thành công, mới nên chuyển sang bước tiếp theo là **xóa volume có chủ đích** trong môi trường lab.

**Không coi archive tar đã được tạo là bảo vệ đủ dữ liệu quan trọng** nếu chưa sao lưu ra thiết bị/tài khoản/vùng lỗi độc lập. Trong lab này, archive nằm cùng host chỉ để thực hành.

## 11. Bước thử 6: dùng docker compose down -v một cách có kiểm soát

### 11.1. Xác định đúng tên project và volume sẽ bị xóa

**Đây là phần phá hủy có chủ đích.** `docker compose down -v` không chỉ dừng service containers mà còn xóa **named volumes khai báo ở top-level `volumes:`** và anonymous volumes gắn với containers của project, trong phạm vi mà Compose quản lý. Nếu named volume chứa database/uploads, dữ liệu có thể **mất vĩnh viễn nếu không có backup**.

Trước khi tiếp tục, xác nhận:

~~~bash
docker context show
docker compose -p storage-lab ps -a
docker volume inspect storage-lab_records
ls -lh backup/records.tar.gz
~~~

Nếu context/project/name không đúng hoặc volume không phải volume lab, **dừng tại đây**. Không thực hiện thử trên production hoặc một Compose project được chia sẻ với nhóm khác.

### 11.2. Down -v và quan sát sự biến mất của volume

~~~bash
# CHỈ thực hiện với project storage-lab đã tạo và đã backup/restore-check.
docker compose -p storage-lab down -v

docker compose -p storage-lab ps -a
docker volume ls --filter "label=com.docker.compose.project=storage-lab"
docker volume inspect storage-lab_records
cat shared/shared.txt
~~~

Kết quả mong đợi:

- Containers `primary`/`observer` bị remove.
- Named volume `storage-lab_records` **không còn**; `docker volume inspect` báo không tìm thấy (exit khác 0 là kết quả dự kiến).
- File `shared/shared.txt` **vẫn còn trên host**.
- tmpfs của cả hai containers đã mất lúc chúng dừng.
- Archive `backup/records.tar.gz` vẫn nằm trong host `backup/` vì Docker không xóa host bind source.

**Đọc kỹ:** `down -v` không xóa bind-mounted host directory. Nhưng điều đó không đảm bảo nội dung host path bất biến; container/user có thể đã sửa/xóa file trước đó.

### 11.3. Up lại sẽ có **named volume mới trống**

~~~bash
docker compose -p storage-lab up -d

docker compose -p storage-lab exec -T primary sh -c '
  set -eu
  if test -e /records/persist.txt; then
    echo "UNEXPECTED: old named volume marker survived down -v"
    exit 1
  else
    echo "EXPECTED: named volume was recreated empty"
  fi
  cat /exchange/shared.txt
  test ! -e /scratch/ephemeral.txt
'
~~~

Docker tạo một volume object mới theo tên project để đáp ứng cấu hình `volumes.records`. Tên có thể **giống hệt tên cũ** `storage-lab_records`, nhưng **dữ liệu không còn**. Vì vậy kiểm tra **tên volume tồn tại** chưa đủ để kết luận restore data thành công.

### 11.4. Khôi phục archive trở lại volume mới — chỉ trong lab

~~~bash
docker compose -p storage-lab stop

docker run --rm \
  --mount type=volume,source=storage-lab_records,target=/restore \
  --mount type=bind,source="$(pwd)/backup",target=/backup,readonly \
  alpine:3.21 \
  sh -c 'set -eu; tar -C /restore -xzf /backup/records.tar.gz; \
         grep -Fx "volume-alpha" /restore/persist.txt'

docker compose -p storage-lab start
docker compose -p storage-lab exec -T primary \
  cat /records/persist.txt
~~~

Điều này minh họa rằng **dữ liệu không tự quay lại sau `down -v`**. Nó chỉ xuất hiện vì bạn **đã chủ động restore** từ archive.

Trong production, không restore bằng cách untar lên một database volume đang chạy/đã có data. Phải có quy trình application/database-aware, quyết định overwrite/merge, kiểm tra consistency và change approval.

### 11.5. Dọn các đối tượng Docker chỉ thuộc lab

Khi đã hoàn thành bài, xác nhận đúng project và không cần giữ named volume thử nghiệm:

~~~bash
docker compose -p storage-lab ps -a
docker compose -p storage-lab down -v
docker volume ls --filter "label=com.docker.compose.project=storage-lab"
~~~

**Không** chạy `docker system prune` hoặc `docker volume prune --all` để “dọn lab”; những lệnh đó có phạm vi toàn Docker Engine và có thể ảnh hưởng dự án khác.

Hai thư mục host `shared/` và `backup/` **vẫn tồn tại**. Người học có thể giữ chúng làm bằng chứng; chỉ tự xóa đúng thư mục lab sau khi đã kiểm tra không có dữ liệu cần giữ. Bài không hướng dẫn `rm -rf` theo tên thư mục suy đoán để tránh xóa nhầm workspace.

## 12. Named volume và anonymous volume không giống nhau

### 12.1. Named volume là đối tượng có thể tìm lại bằng tên

Ví dụ:

~~~bash
docker volume create storage-lab-named-demo
docker volume inspect storage-lab-named-demo
~~~

Một named volume có danh tính ổn định trong một Docker daemon/driver. Bạn có thể mount nó vào container A rồi sau đó container B bằng đúng tên, miễn không vi phạm concurrency/driver constraints. Nó **không tự mất** chỉ vì container A đã dừng.

**Chỉ khi đã kiểm tra volume này đúng là volume thử nghiệm chưa ai sử dụng**:

~~~bash
docker volume rm storage-lab-named-demo
~~~

Nếu có volume trùng tên từ trước, không tạo/không xóa. Chọn tên mới riêng.

### 12.2. Anonymous volume không có stable human-chosen name

~~~bash
# Dự kiến tạo một anonymous volume gắn vào /anonymous.
docker run --name storage-lab-anonymous \
  -v /anonymous \
  alpine:3.21 sh -c 'echo anonymous-value > /anonymous/value.txt'

docker inspect --format '{{json .Mounts}}' storage-lab-anonymous
~~~

Container hoàn tất, nhưng anonymous volume có thể vẫn tồn tại **sau khi container dừng**. Docker tự cấp một tên ngẫu nhiên cho volume đó; nó **không phải tmpfs** và **không biến mất ngay khi container kết thúc** chỉ vì tên không rõ ràng.

Nếu muốn dọn anonymous volume **cùng container thử nghiệm**:

~~~bash
docker rm -v storage-lab-anonymous
~~~

Lệnh `docker rm -v` có thể xóa anonymous volume liên quan, nhưng **không xóa named volume** chỉ vì container dùng nó. Hãy dùng đúng option và hiểu dữ liệu có thể quan trọng ngay cả khi volume là anonymous.

### 12.3. --rm với anonymous volume

~~~bash
docker run --rm -v /anonymous \
  alpine:3.21 sh -c 'echo temporary-anon > /anonymous/value.txt'
~~~

Khi container hoàn tất và được tự remove bởi `--rm`, anonymous volume được tạo cho container cũng được Docker xử lý theo lifecycle auto-remove (trừ trường hợp có references/conditions khác được Docker quy định). Đó là khác biệt quan trọng với container không có `--rm`.

**Không suy:** vì anonymous volume có thể được xóa theo `--rm` thì named volume cũng tự mất. Named volume có lifecycle riêng.

### 12.4. Compose anonymous volume sau down/up

Theo Docker docs, `docker compose down` mặc định **không xóa anonymous volumes**, nhưng do không có stable source name trong manifest, lần `up` sau **không tự mount lại** anonymous volume cũ. Điều này dễ tạo cảm giác “dữ liệu đã mất”, trong khi có thể volume cũ vẫn chiếm disk và không còn được service sử dụng.

**Định hướng:** với dữ liệu cần được nhận dạng/khôi phục, dùng **named volume có owner/backup policy**. Không chọn anonymous volume chỉ vì YAML ngắn hơn.

## 13. Bài thử thêm: mount che dữ liệu image và quy tắc copy-up của volume

### 13.1. Một mount có thể che file vốn có trong image

Ví dụ một image có:

~~~text
/etc/passwd
/etc/profile
/etc/alpine-release
~~~

Nếu gắn bind mount hoặc tmpfs **lên `/etc`**, những file gốc bên dưới bị **che** trong container. Chúng không bị Docker xóa khỏi image layer, nhưng process không thấy chúng tại path đó trong lúc mount còn hiệu lực.

Đây là nguyên nhân thường gặp khi người mới:

- Bind mount cả `./src` vào `/app` làm che dependencies đã được `COPY` vào image.
- Mount một thư mục trống lên path chứa binary/config entrypoint.
- Gắn tmpfs lên thư mục app cần đọc cấu hình tĩnh.

**Khắc phục:** mount **đúng thư mục dữ liệu cần ghi/chia sẻ**, không đè lên thư mục chứa executables hoặc readonly config của image nếu không có chủ đích.

### 13.2. Volume rỗng thường được copy dữ liệu image ban đầu

Theo Docker Engine semantics, nếu tạo **một volume rỗng** rồi mount vào một container directory **đã có files**, Docker thường **copy các files sẵn có từ image directory vào volume** trong lần đầu sử dụng (trừ khi đặt `volume-nocopy`).

Thí nghiệm trên môi trường lab:

~~~bash
# Trước hết chọn tên riêng, tránh ghi đè volume có sẵn.
docker volume ls --filter "name=storage-lab-copyup"
docker volume create storage-lab-copyup

docker run --rm \
  --mount type=volume,source=storage-lab-copyup,target=/etc \
  alpine:3.21 \
  sh -c 'test -f /etc/passwd && echo "copy-up observed"'

docker volume inspect storage-lab-copyup
~~~

Kỳ vọng `/etc/passwd` xuất hiện trong volume vì `/etc` trong Alpine image chứa file và volume ban đầu rỗng. Đây chỉ là **lab minh họa copy-up**; không dùng đường dẫn `/etc` của một ứng dụng thật làm nơi lưu data.

### 13.3. volume-nocopy: volume trống che dữ liệu gốc

Tạo một **volume mới khác**, sau khi xác minh tên chưa có:

~~~bash
docker volume ls --filter "name=storage-lab-nocopy"
docker volume create storage-lab-nocopy

docker run --rm \
  --mount type=volume,source=storage-lab-nocopy,target=/etc,volume-nocopy \
  alpine:3.21 \
  sh -c 'test ! -e /etc/passwd && echo "empty volume obscures image /etc"'
~~~

Kỳ vọng copy-up bị vô hiệu, nên volume mới **không nhận `/etc/passwd` từ image**. Đây là minh họa vì sao cùng loại volume mount nhưng **tùy `nocopy`** mà nội dung ban đầu khác nhau.

Sau khi đã xác minh **đúng hai volumes lab**:

~~~bash
docker volume rm storage-lab-copyup storage-lab-nocopy
~~~

**Cảnh báo:** trong ứng dụng thật, đặt volume rỗng lên `/etc` có thể phá cơ chế đọc user/cert/config của process. Các lệnh chỉ dùng Alpine một lần và không chạy service production.

### 13.4. Bind mount và tmpfs không có copy-up tương tự

Khi bind một thư mục host rỗng vào một path image có files, nội dung image bị che; Docker **không copy tự động** toàn bộ image files vào host path giống cơ chế empty-volume population. Tmpfs cũng che nội dung bên dưới và bắt đầu bằng filesystem tạm theo phiên.

Đó là lý do một Dockerfile `COPY` thành công **không bảo đảm** file sẽ nhìn thấy khi runtime đã mount thêm filesystem lên cùng destination.

## 14. Phân quyền và an toàn: cùng một mount nhưng hậu quả khác nhau

### 14.1. Bind mount có thể sửa trực tiếp filesystem của host

Trong lab, `primary` có quyền ghi vào `./shared`. Nếu container hoặc ứng dụng bị compromise, nó có thể **sửa/xóa file trong thư mục bind** theo quyền mà Engine và host filesystem cho phép. Đây không phải lỗi Docker: việc cho phép host ↔ container cùng đọc/ghi vốn là mục đích của bind mount.

Các biện pháp:

- Chỉ bind **đúng thư mục/file cần thiết**, không mount rộng `/`, `/etc`, `$HOME` hoặc repository có credentials.
- Dùng `read_only: true` nếu ứng dụng chỉ cần đọc cấu hình/tài sản.
- Tạo host path rõ ràng, kiểm tra tồn tại trước, dùng `bind.create_host_path: false` để tránh gõ nhầm.
- Đánh giá UID/GID, SELinux/AppArmor và user namespace/rootless Engine.
- Giữ source có thể khôi phục (Git, backup), có kiểm soát file permissions và secret scanning.

Ví dụ bind file cấu hình chỉ đọc:

~~~yaml
services:
  api:
    image: example/api:1
    volumes:
      - type: bind
        source: ./config/app.yaml
        target: /etc/myapp/app.yaml
        read_only: true
        bind:
          create_host_path: false
~~~

Đây là mẫu kiến trúc, `example/api:1` không phải image được bảo đảm tồn tại. File `./config/app.yaml` **phải có sẵn** trên Docker daemon host theo cơ chế bind. Nếu file không tồn tại nhưng short `./config/app.yaml:/etc/...` tự tạo thư mục, runtime có thể báo “not a directory” hoặc không đọc được config.

### 14.2. Volume vẫn cần thiết kế quyền sở hữu

Một named volume không đồng nghĩa “mọi containers được an toàn chia sẻ ghi”. Nếu `primary` và một worker khác cùng mount volume ở chế độ write, chúng có thể **ghi đè hoặc làm hỏng dữ liệu của nhau** nếu ứng dụng không có locking/transaction semantics.

Chọn cơ chế phù hợp:

| Nhu cầu | Gợi ý |
| --- | --- |
| Một database process ghi | Volume bền dành riêng cho DB process, DB-aware backup |
| App chỉ đọc dữ liệu chia sẻ | Volume mount `read_only` cho reader |
| Nhiều writers | Cần protocol/locking/transaction/driver hỗ trợ concurrent access |
| Container chạy non-root | Provision owner/mode/ACL cho UID/GID tương ứng |
| Swarm đa node | Shared/replicated storage hoặc data service có HA, không dựa vào local driver |
| Dữ liệu quan trọng | Backup, restore drills, retention, access control và audit |

### 14.3. Non-root và mount ownership

Trong container có:

~~~dockerfile
FROM alpine:3.21
RUN mkdir -p /records /scratch && \
    chown 10001:10001 /records /scratch
USER 10001:10001
CMD ["sleep", "86400"]
~~~

Ứng dụng sẽ chạy với UID/GID 10001. Tuy nhiên khi gắn volume/bind/tmpfs lên các path đó, **mount có ownership/mode của storage được mount**, có thể khác các quyền đã đặt trong image. Một named volume mới có thể có dữ liệu/metadata khởi tạo theo cơ chế copy-up, nhưng một bind mount sử dụng **quyền của host path thực tế**; không mặc định `chown` trong Dockerfile sẽ đổi quyền host bind source.

Với tmpfs, có thể khai báo mount options nếu Compose/Engine hỗ trợ:

~~~yaml
services:
  api:
    image: example/api:1
    user: "10001:10001"
    tmpfs:
      - /scratch:mode=0700,uid=10001,gid=10001,size=16m
~~~

Các options trên hướng đến Linux tmpfs; quyền thực tế còn phụ thuộc runtime/kernel và Compose version. **Kiểm tra bằng `id` và `stat` trên đúng container**, không chỉ nhìn YAML. Không sửa permission bằng `chmod -R 777` hoặc `--privileged`.

### 14.4. SELinux và nhãn bind mount

Trên Linux host dùng SELinux enforcing, bind mount có thể báo `permission denied` dù các mode bits bình thường. Docker có một số cơ chế relabel theo `:z` (chia sẻ) hoặc `:Z` (riêng) khi phù hợp, nhưng **không dùng bừa trên thư mục hệ thống/host nhạy cảm** vì relabel có thể ảnh hưởng tiến trình host và containers khác.

Với Compose, cơ chế SELinux relabel phải được hỗ trợ bởi form/tool/version đã dùng; xem tài liệu hiện hành và kiểm tra policy. **Không tắt toàn bộ SELinux** để khắc phục một bind mount cấu hình sai.

### 14.5. Writable layer không phải chỗ lưu “tạm thì cũng được mãi”

`/layer-only.txt` trong lab cho thấy writable layer còn qua `stop/start`, nhưng sẽ mất khi recreate. Lưu job result, DB file hoặc user uploads vào writable layer khiến dữ liệu phụ thuộc ID của container cụ thể, khó backup/restore.

Hướng xử lý:

- Dữ liệu cần bền → named volume/managed storage.
- Source code dev hoặc config cần host quản lý → bind (ưu tiên readonly khi có thể).
- Scratch có thể bỏ ngay khi dừng → tmpfs, giới hạn size.
- Logs → stdout/stderr + logging pipeline/retention; không phụ thuộc container writable layer làm kho log dài hạn.

### 14.6. Docker volume driver có thể thay đổi backend

`type: volume` mô tả **giao diện Docker-managed volume**, nhưng backend có thể là `local`, plugin hoặc loại storage khác. Hiệu năng, locality, backup và multi-node behavior phụ thuộc volume driver cụ thể.

**Không viết tiêu chí “volume luôn local disk” như một chân lý tuyệt đối**; Docker default local driver là phổ biến, còn dùng driver khác cần đọc tài liệu và thử consistency. Nếu storage backend có latency cao, ứng dụng database có thể có yêu cầu fsync/locking riêng.

## 15. tmpfs: nhanh và tạm thời nhưng không phải “RAM vô hạn”

### 15.1. tmpfs dữ liệu trong memory-backed filesystem

Docker tmpfs mounts trên Linux dùng cơ chế kernel tmpfs. Chúng không dùng writable layer, và mất nội dung khi container dừng. Điều này hữu ích cho:

- Tệp tạm một request/job có thể tạo lại.
- Intermediate data của pipeline không cần lưu sau khi process kết thúc.
- Scratch cho decompression/transcoding có thể bỏ.
- Một số ứng dụng cần filesystem tạm khi root filesystem read-only.

Nhưng **không phù hợp** cho database cần durable writes, uploads của khách hàng hoặc artifacts là kết quả duy nhất chưa đẩy ra storage bền.

### 15.2. tmpfs-size giới hạn filesystem, không tăng RAM container

Trong lab:

~~~yaml
- type: tmpfs
  target: /scratch
  tmpfs:
    size: 16777216
~~~

Giới hạn 16 MiB là quota cho tmpfs filesystem, **không phải** 16 MiB RAM cấp thêm ngoài memory cgroup của container. Docker docs xác nhận tmpfs usage **tính vào container memory limit**; nếu app ghi nhiều vào tmpfs và heap/process memory vẫn lớn, container có thể hết RAM/OOM.

Ví dụ tính budget khái niệm:

~~~text
Container memory limit:       256 MiB
App heap/native allocations: 200 MiB
tmpfs writes:                 48 MiB
Other memory/overhead:        24 MiB
Demand total (minh họa):     272 MiB > 256 MiB
~~~

Số liệu **minh họa**; reclaimable cache và kernel accounting thực có chi tiết khác. Mục tiêu là chứng minh `tmpfs-size=64m` **không** có nghĩa bạn có 64 MiB không tính vào cgroup.

### 15.3. Tác động của swap: không khẳng định tuyệt đối “không bao giờ vào disk”

Theo Docker docs, tmpfs **có thể** bị kernel đưa vào swap, và khi đó nội dung có thể tồn tại trên disk ở tầng swap. Vì vậy dùng tmpfs là giảm thời gian sống và độ bền thông thường của dữ liệu, **không tự là cơ chế đảm bảo xóa bí mật khỏi mọi dạng storage**.

Khi xử lý credential/session secret:

- Dùng Docker secrets hoặc hệ quản lý secrets phù hợp.
- Kiểm tra swap/encryption/host hardening, core dumps và logging.
- Không in secret vào stdout, command line, image layers, CI artifacts.
- Đặt TTL, rotation, ownership và least privilege.
- Xác định rõ threat model (host admin, compromised container, memory dump).

### 15.4. tmpfs không chia sẻ được qua container boundaries như volume

Nếu bạn mount `/scratch` ở ba containers, mỗi container có **filesystem tmpfs của riêng nó**. Không thể dùng generic tmpfs mount như shared queue/file exchange giữa containers.

Nếu hai containers phải trao đổi dữ liệu:

- Named volume có thể cho cả hai mount (cần concurrency/ACL).
- Bind mount có thể cho cả hai cùng truy cập host directory (cần bảo vệ host).
- Network/queue/API/object storage thường phù hợp hơn để trao đổi dữ liệu giữa workloads, đặc biệt trên nhiều nodes.

### 15.5. Tính năng tmpfs phụ thuộc Linux runtime

Docker tmpfs mount theo tài liệu Engine chỉ dành cho **Linux containers**. Docker Desktop macOS/Windows có thể chạy Linux Engine trong VM để dùng tmpfs; điều đó **không** biến tmpfs thành thư mục RAM được host macOS/Windows nhìn thấy qua một bind path.

Không áp nguyên command `--tmpfs` cho **Windows containers** rồi coi là portable. Nếu cần hỗ trợ Windows Engine, chọn storage strategy tương ứng platform và kiểm tra đúng tài liệu.

### 15.6. tmpfs và healthcheck/read-only root filesystem

Một ứng dụng đặt:

~~~yaml
services:
  api:
    image: example/api:1
    read_only: true
    tmpfs:
      - /tmp:size=16m
~~~

cho phép ứng dụng sử dụng `/tmp` như writable scratch trong khi root filesystem read-only. Nhưng nếu app vẫn ghi vào `/var/cache`, `/var/run` hoặc thư mục home, cần thiết kế thêm mounts hợp lý; không mở `read_only: false` cho toàn bộ filesystem chỉ vì thiếu một temp path.

**Cẩn trọng:** healthcheck/test script có thể viết temp files; một số runtime cần `/tmp` có mode `1777`. Kiểm tra UID/mode trên image thực, không giả định tệp tạm luôn tạo được.

## 16. Docker Desktop, remote daemon và môi trường đa node

### 16.1. Docker Desktop không làm bind path trở thành volume

Trên Windows/macOS, Docker Desktop chia sẻ một số host paths vào Linux VM. Khi bind `./shared:/exchange`:

- File vẫn thuộc thư mục project trên host Windows/macOS theo cơ chế file sharing của Desktop.
- Performance và filesystem event semantics (file watching, metadata) có thể khác local Linux ext4.
- UID/GID/permission mapping cần được kiểm thử; không mặc định Windows ACL và Linux mode bits tương đương.
- Docker Engine volume `local` thường nằm trong Docker Desktop VM-managed storage, **không** là cùng thư mục `./shared` trên host.

Vì vậy nếu mục tiêu là **hot reload khi sửa source trên host**, bind mount có thể hợp lý hơn named volume. Nếu mục tiêu là **database có nhiều small random writes**, named volume có thể có hiệu năng tốt hơn bind mount xuyên VM, nhưng phải benchmark đúng workload/platform.

### 16.2. Remote Docker Engine: bind source ở daemon host

Giả sử máy laptop A có `/home/user/project/shared`, Docker CLI lại kết nối tới daemon trên server B. Khi tạo:

~~~bash
docker run --mount type=bind,source=/home/user/project/shared,target=/exchange ...
~~~

Engine kiểm tra path trên **server B**, không tự tải file từ laptop A. Nếu path không tồn tại ở B, lệnh bind long syntax sẽ lỗi; nếu vô tình có path cùng tên nhưng dữ liệu khác, app có thể đọc **sai dataset**.

**Cách an toàn:** xác nhận `docker context show`, storage source, topology; dùng registry, Docker volumes, config/secrets hoặc cơ chế đồng bộ dữ liệu có chủ đích. Không “sửa” bằng cách bật Docker TCP API không TLS ra Internet.

### 16.3. Swarm service tasks có thể chuyển node

| Mount type | Nếu task chuyển từ Node A sang Node B |
| --- | --- |
| Local named volume | Node B có thể có **volume khác cùng tên** nhưng dữ liệu rỗng |
| Bind mount | Path phải tồn tại trên B, có thể là dữ liệu khác hoặc không được phép |
| tmpfs | Task mới bắt đầu với tmpfs trống, không nhận dữ liệu của task cũ |
| External shared/replicated storage | Phụ thuộc driver/protocol/consistency và ứng dụng |

Điều này giải thích vì sao “volume bền qua recreate ở một host” **không** là bằng chứng ứng dụng có HA khi chạy trên Swarm cluster.

### 16.4. Bind mounts và CI/CD runner

Trong CI:

- Source code/build context thường nằm trong workspace runner.
- BuildKit `RUN --mount=type=cache` dùng **build cache**, không phải runtime named volume của Compose.
- Runtime bind mount của test container trỏ đến filesystem của Docker daemon mà runner kết nối.
- Self-hosted runner có thể để lại host files sau job; cleanup phải đúng path/owner, không xóa toàn workspace dùng chung.

Nếu image được publish để chạy trên máy khác, đừng phụ thuộc vào bind source `./src` chỉ có trên runner. Source/artifact cần được **COPY vào final image** hoặc cung cấp qua deployment storage/config có chủ đích.

### 16.5. Tính đúng trước tối ưu hiệu năng

Một số dữ liệu cần bền nhưng team muốn dùng tmpfs để giảm I/O. Thay vì đổi database sang tmpfs, hãy xem:

- Chỉ đặt **scratch/temp** ở tmpfs, giữ dữ liệu bền trên volume/database.
- Dùng database transaction/logging/checkpoints phù hợp.
- Đo disk latency, batch size, memory pressure và swap thực.
- Dùng external durable storage nếu cần chia sẻ liên host.
- Có backup/restore và thử failure/restart trước khi tuyên bố tối ưu an toàn.

**Một benchmark nhanh không chứng minh lựa chọn storage đúng theo vòng đời dữ liệu.**

## 17. Chẩn đoán lỗi storage theo triệu chứng

### 17.1. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["Container lỗi I/O hoặc mất dữ liệu?"] --> B["Inspect Mounts + Compose config + Docker context"]
    B --> C{"Đường dẫn thuộc loại nào?"}
    C -->|Volume| D["Kiểm tra name/driver/labels/owner/refs"]
    C -->|Bind| E["Kiểm tra host source path/ACL/UID/SELinux"]
    C -->|tmpfs| F["Kiểm tra session, size, memory/swap"]
    C -->|Không mount| G["Có phải writable layer?"]
    D --> H{"Dữ liệu mất sau recreate/down?"}
    H -->|Có| I["Đổi project/volume name? down -v? khác node?"]
    E --> J{"File không thấy/không ghi được?"}
    J -->|Có| K["Source không có, mount che file, read-only/permissions"]
    F --> L{"Temp mất/OOM?"}
    L -->|Có| M["Đúng lifecycle tmpfs? memory cgroup + workload"]
    G --> N["Chuyển dữ liệu cần bền sang storage có owner"]
    I --> O["Khắc phục đúng object, kiểm tra backup/restore"]
    K --> O
    M --> O
    N --> O
~~~

### 17.2. Ma trận lỗi nhanh

| Hiện tượng | Giả thuyết | Lệnh/phép thử đầu tiên |
| --- | --- | --- |
| `invalid mount config for type "bind"` | Host path không tồn tại/sai cú pháp | `docker context show`, `ls -ld ./shared` |
| `not a directory` khi mount config | Nguồn host là directory nhưng target/file mong file | Inspect path types, long bind syntax |
| `permission denied` ghi bind | UID/GID/ACL/SELinux/noexec hoặc ro | `id`/`stat`, inspect mount RW |
| `Read-only file system` | `read_only` mount hoặc root fs | Inspect `Mounts`/`ReadonlyRootfs` |
| File image không thấy sau mount | Bind/tmpfs/volume đã che path | Inspect target và nội dung source |
| Volume rỗng sau `docker compose up` | Đổi `-p`, down -v trước đó, khác volume/host | Volume list/labels/project/context |
| Volume rỗng khi Swarm move node | Dùng `local` driver không replicate | Node/task placement + volume driver |
| Không tìm thấy volume sau `down -v` | Named volume đã bị xóa có chủ đích | Backup/restore record |
| Anonymous volume vẫn chiếm disk | `down` không remove anonymous mặc định | `docker volume ls`, owner inventory |
| Tmpfs file mất sau restart | **Hành vi đúng** theo lifecycle | Xem event/container ID; đổi storage nếu cần bền |
| Tmpfs báo `No space left on device` | Vượt `tmpfs.size`/inode giới hạn | `df -h /scratch` trong container |
| Container OOM khi tmpfs lớn | Memory cgroup limit + app allocations | `docker stats`, OOMKilled/memory metrics |
| File host còn sau `down -v` | Bind host path không bị Compose xóa | Kiểm tra host path; hành vi đúng |
| chmod Dockerfile không sửa quyền volume | Mount dùng permissions của source | Inspect uid/gid/mode, provision storage |
| Mac/Windows bind có hành vi khác Linux | Docker Desktop file sharing/UID mapping | Docker Desktop settings, host/VM |
| Helper backup không thấy host archive | Bind source ở remote daemon hoặc sai cwd | Context + absolute host path |
| `volume is in use` | Container running/stopped còn tham chiếu | `docker ps -a --filter volume=NAME` |
| Dung lượng ổ đĩa không giảm sau xóa container | Data nằm ở named volumes/host bind | `docker system df -v` + host disk metrics |

Những thông báo trong bảng là ví dụ thường gặp; Docker Engine/Compose/OS khác nhau có thể diễn đạt lỗi khác. **Đừng chữa lỗi dựa duy nhất vào một từ trong stderr** mà không xác định source và target của mount.

### 17.3. Bộ lệnh “chỉ xem” trước khi thay đổi storage

~~~bash
docker context show
docker compose -p storage-lab config
docker compose -p storage-lab ps -a
docker volume ls
docker volume inspect storage-lab_records
docker system df -v
~~~

Đối với container đang chạy:

~~~bash
docker inspect --format '{{json .Mounts}}' CONTAINER_NAME
docker inspect --format '{{json .HostConfig}}' CONTAINER_NAME
~~~

`CONTAINER_NAME` là placeholder. Inspect HostConfig có thể chứa environment, paths và config nhạy cảm; **không in nguyên output vào log công khai**. Chỉ chia sẻ trường liên quan sau khi che dữ liệu.

### 17.4. Kiểm tra quyền bằng đúng UID của process

Trong image có công cụ POSIX:

~~~bash
docker compose -p storage-lab exec -T primary sh -c '
  id
  ls -ld /records /exchange /scratch
  ls -l /records /exchange
'
~~~

Với ứng dụng non-root, hãy kiểm tra **ID mà process thật sử dụng** qua `docker inspect .Config.User` và bên trong container. Một `permission denied` có thể xuất hiện vì:

- Host bind directory có owner/mode không tương thích.
- Named volume được init bởi root.
- Target path/mount là read-only.
- SELinux policy từ chối dù mode cho phép.
- Rootless/user namespace remapping làm UID không trùng kỳ vọng.
- tmpfs có `mode`/`uid`/`gid` khác runtime user.

Không tự `chmod -R 777` cho data production; quản lý quyền theo owner và nguyên tắc tối thiểu.

### 17.5. Database không lên sau khi đổi mount

Ví dụ PostgreSQL báo init mới hoặc permission issue. Đừng làm theo chuỗi:

~~~text
DB fails -> docker compose down -v -> up -> "database is fresh"
~~~

Vì `down -v` **có thể xóa named database volume chứa dữ liệu thật**. Cần:

1. Dừng ghi/đưa service về trạng thái an toàn.
2. Xác định Docker context/project/volume source thực tế.
3. Đọc logs của DB và kiểm tra ownership/version/schema.
4. Đối chiếu volume object trước và sau deploy.
5. Thử backup/restore trong môi trường riêng, không ghi đè volume gốc.
6. Khôi phục dịch vụ theo DB-specific runbook và rollback plan.

### 17.6. tmpfs hoạt động nhưng ứng dụng vẫn đầy ổ đĩa

Không phải mọi file tạm đều đi vào mount `/scratch`. Ứng dụng hoặc dependency có thể ghi `/tmp`, `/var/tmp`, `/root/.cache`, user home hoặc log file ở writable layer.

**Cách điều tra:** xác định đường dẫn thực qua config/logs và metrics, xem `Mounts`, `docker system df -v` và host disk usage. Chỉ mount tmpfs lên **đúng path mà application được thiết kế để ghi**, không mount cả root filesystem hoặc thư mục chứa binary để “bắt mọi dữ liệu tạm”.

## 18. Các tình huống thiết kế cho ứng dụng thật

### Tình huống 1 — Database PostgreSQL cần sống qua nâng phiên bản image

Yêu cầu: DB data không được mất khi đổi image/container, có backup/restore, chỉ DB service được ghi.

**Lựa chọn:** named volume hoặc storage backend bền/managed DB phù hợp. Ví dụ một Compose service DB thường mount path PGDATA theo image version và document chính thức. **Không** đặt database directory lên tmpfs; bind mount chỉ phù hợp khi host path, permissions và backup được quản trị thật rõ.

Rủi ro: `docker compose down -v`, đổi Compose project name, path PGDATA sai, chuyển node với local volume, migration DB không tương thích. Không coi `volumes:` là giải pháp đầy đủ cho HA.

### Tình huống 2 — Source code được sửa trên laptop, container hot reload

Yêu cầu: sửa file ở IDE host và thấy hiệu lực trong dev container; file nằm trong Git repository.

**Lựa chọn:** bind mount phần source cần sửa:

~~~yaml
services:
  dev:
    image: example/dev:1
    volumes:
      - type: bind
        source: ./src
        target: /workspace/src
        bind:
          create_host_path: false
~~~

Rủi ro: bind chồng lên `node_modules`/`venv`/artifacts có trong image, file watching trên Docker Desktop, UID/GID/permissions. **Production** nên build immutable image từ source, không phụ thuộc laptop bind mount.

### Tình huống 3 — File cấu hình Nginx do host quản lý

Yêu cầu: host admin quản lý `nginx.conf`; container chỉ cần đọc, không được ghi file đó.

**Lựa chọn:** bind **một file cụ thể** theo `read_only: true`, có quy trình reload/recreate. Nếu chạy Swarm multi-node, cân nhắc **Docker config** hoặc hệ thống config distribution thay vì bắt mọi nodes có cùng host path.

Rủi ro: host path sai thành directory, image default config bị che, cấu hình bị chỉnh ngoài change process. Một read-only bind không biến file thành immutable: host vẫn sửa được.

### Tình huống 4 — Scratch xử lý ảnh/video theo request

Yêu cầu: intermediate files có thể tạo lại, muốn giảm disk I/O, không cần giữ sau khi worker dừng.

**Lựa chọn:** tmpfs có size quota và memory budget; persistent output phải **đẩy về volume/object storage** trước khi đánh dấu job thành công.

Rủi ro: file lớn vượt size, memory OOM, swap exposure, mất intermediate khi restart. Nếu job cần resume, cần checkpoint ở storage bền, không dựa vào tmpfs.

### Tình huống 5 — Uploads của khách hàng qua nhiều replicas

Yêu cầu: người dùng upload một ảnh tới API replica A, sau đó request đọc được phục vụ ở replica B/host khác.

**Không đủ:** tmpfs hoặc local named volume riêng của từng node. Một bind mount vào path host trên Node A cũng không tự hiển thị ở Node B.

**Lựa chọn:** object storage, shared storage có consistency semantics phù hợp hoặc service chuyên quản dữ liệu; metadata transaction, access controls và backup theo yêu cầu.

### Tình huống 6 — Temporary cache có thể tái tạo nhưng lớn

Yêu cầu: cache 20 GiB, dữ liệu có thể tái tạo, container có memory limit 1 GiB.

**Không nên:** tmpfs size 20 GiB vì cache đầy có thể gây OOM; tmpfs quota không tăng RAM cgroup.

**Lựa chọn:** cache directory trên volume hoặc storage phù hợp với disk budget, eviction TTL, quota/GC, hoặc giảm kích thước cache. Dữ liệu “không cần bền” chưa chắc phải nằm trên tmpfs nếu quá lớn.

### Tình huống 7 — Session key hoặc token tạm

Yêu cầu: thông tin nhạy cảm chỉ cần trong thời gian app chạy.

**Có thể dùng:** cơ chế secret manager/Swarm secrets/Kubernetes Secrets với mount file thích hợp, và tmpfs scratch trong phạm vi threat model khi cần. Không chỉ dựa vào `tmpfs` để đảm bảo không tồn tại trên disk: swap, logs, memory dumps hoặc host-level access vẫn cần được kiểm soát.

### Tình huống 8 — CI runner sinh test reports và artifacts

Yêu cầu: test trong container nhưng reports phải được CI runner lấy để upload sau khi container thoát.

**Lựa chọn:** bind mount một artifact output directory **trên daemon/runner host** và đặt permission phù hợp, hoặc dùng `docker cp`/artifact exporter. Nếu dùng tmpfs, reports mất khi container dừng; nếu dùng unnamed writable layer, `--rm` có thể xóa output trước khi CI thu thập.

### Tình huống 9 — Log files của ứng dụng production

Yêu cầu: tập trung logs, retention và truy vết container đã bị recreate.

**Ưu tiên:** ứng dụng ghi stdout/stderr, Docker logging pipeline/central collector phù hợp. Nếu ứng dụng bắt buộc ghi file log, phải có mount, rotation và permission policy; tránh để log trong writable layer đến khi disk đầy.

### Tình huống 10 — Cấu hình Docker Desktop trên Windows

Yêu cầu: Windows IDE sửa file, Linux container đọc và ghi dev source.

**Lựa chọn:** bind path qua Docker Desktop file sharing/WSL2 theo hướng dẫn tương ứng. Phải phân biệt Docker Linux VM volume với Windows host directory; không copy nguyên đường dẫn Linux `/home/user/...` sang PowerShell mà chưa xác định path đang thuộc filesystem nào.

### Tình huống 11 — Cần backup nhưng volume đang được ghi liên tục

Yêu cầu: không mất database transactions.

**Không đủ:** tar trực tiếp `/var/lib/docker/volumes/...` hoặc mount volume ro trong helper trong lúc DB đang ghi. Backup có thể không consistent.

**Lựa chọn:** DB-native dump, filesystem snapshot có quiesce/WAL strategy, restore tests và point-in-time recovery theo RPO/RTO.

### Tình huống 12 — Một thư mục image bị “trống” sau khi thêm mount

Yêu cầu: app cần tệp cấu hình được `COPY` vào `/app/config`.

**Nguyên nhân:** Compose bind `./config:/app/config` với host `./config` rỗng che nội dung image. Hoặc `volume.nocopy` vào path đó tạo volume rỗng.

**Sửa:** quyết định nguồn dữ liệu là host hay image; bỏ mount sai, mount file riêng hoặc copy/init chính xác. Không sửa bằng lệnh `docker volume prune`.

## 19. Thiết kế kết hợp: một container dùng cả ba mount

Một ứng dụng triển khai thật có thể cần **đồng thời** volume, bind và tmpfs:

~~~yaml
services:
  app:
    image: registry.example.com/team/app:1.2.3
    user: "10001:10001"
    read_only: true
    volumes:
      - type: volume
        source: app-data
        target: /var/lib/app
      - type: bind
        source: ./config/app.yaml
        target: /etc/app/app.yaml
        read_only: true
        bind:
          create_host_path: false
      - type: tmpfs
        target: /tmp
        tmpfs:
          size: 67108864
    environment:
      APP_DATA_DIR: /var/lib/app
      APP_CONFIG_FILE: /etc/app/app.yaml
      TMPDIR: /tmp

volumes:
  app-data:
~~~

Đây là **mẫu kiến trúc**, image/registry chưa có sẵn, thiếu healthcheck/network/secrets/deployment policy nên không phải production stack hoàn chỉnh. Runtime UID 10001 cần quyền ghi `/var/lib/app` và `/tmp`; host phải có `./config/app.yaml` trước deploy.

| Path | Mount | Yêu cầu vòng đời |
| --- | --- | --- |
| `/var/lib/app` | Named volume | Dữ liệu cần bền qua rollout |
| `/etc/app/app.yaml` | Read-only bind | Host/config delivery quản lý |
| `/tmp` | tmpfs | Scratch mất khi container dừng |
| Các path khác | Read-only root filesystem | Hạn chế ghi ngoài vùng được phép |

**Không có một mount “thắng” các mount còn lại**: ứng dụng cần phân loại từng path theo nghiệp vụ, owner, thời gian tồn tại, security và backup. Khi thay đổi image/Compose, phải xác minh không có mount nào che executable/config.

## 20. Bài tập thực hành và kiểm tra hiểu

### Bài A — Dự đoán dữ liệu trước khi chạy

Giả sử một container có:

~~~text
/app/session.log        writable layer
/records/orders.db      named volume
/exchange/site.txt      bind mount
/scratch/work.bin       tmpfs
~~~

Hãy dự đoán file nào còn sau:

1. `docker stop`, sau đó `docker start` cùng container.
2. `docker restart` cùng container.
3. `docker rm` rồi tạo lại container với **cùng named volume và bind source**.
4. `docker compose down` rồi `up` với **cùng project name**.
5. `docker compose down -v` rồi `up` với named volume mới trống.
6. Host xóa đường dẫn bind source.
7. Host bị mất vĩnh viễn, không có backup.

**Yêu cầu:** giải thích theo **đối tượng sở hữu storage**, không chỉ trả lời “còn/mất”.

### Bài B — Đọc Compose YAML và phân loại type

~~~yaml
services:
  app:
    image: alpine:3.21
    volumes:
      - cache-data:/var/lib/app
      - ./src:/workspace/src:ro
      - type: tmpfs
        target: /tmp
        tmpfs:
          size: 33554432

volumes:
  cache-data:
~~~

Trả lời:

1. Mục nào là named volume?
2. Mục nào là bind mount, host nào thực sự chứa `./src`?
3. Mục nào dùng tmpfs 32 MiB?
4. `:ro` ngăn ai ghi, có ngăn host IDE sửa code không?
5. Những thứ nào sống qua `down`? Có gì thay đổi với `down -v`?
6. Nếu CI dùng remote daemon, bind source `./src` có đúng là thư mục repository trên runner không?

### Bài C — Lab hai containers chung source

Thực hiện phần 4–5 trên Engine lab:

1. Tạo `./shared` trước khi `docker compose up`.
2. Ghi ba dấu mốc từ `primary`.
3. Chứng minh `observer` đọc được named volume/bind path.
4. Chứng minh `observer` không đọc được file trong `primary` tmpfs.
5. Viết file riêng trong observer tmpfs và chứng minh primary không thấy.
6. Xác minh observer không thể ghi vào `read_only` mount.
7. Dùng `docker inspect` lưu bảng mount type/source/target/RW.

**Tiêu chí:** báo cáo phải có **container ID**, path thực, expected/observed, và kết luận về **sharing**, không chỉ đưa screenshot `docker ps`.

### Bài D — Phân biệt stop/start với recreate

Theo lab:

1. Ghi marker `/layer-only.txt` và `/scratch/ephemeral.txt`.
2. Dừng `primary`, khởi động lại **cùng container**, so sánh bốn file.
3. Ghi nhận container ID, `docker compose up --force-recreate primary`, so sánh lại.
4. Giải thích tại sao `/layer-only.txt` sống qua bước 2 nhưng mất ở bước 3.
5. Giải thích vì sao volume/bind sống qua cả hai.
6. Chỉ ra điều kiện ngoại lệ khi application startup tự xóa file.

### Bài E — Down và down -v khác nhau thế nào?

Cho:

~~~yaml
services:
  db:
    image: postgres:17
    volumes:
      - db-data:/var/lib/postgresql/data
      - ./config:/etc/app-config:ro
volumes:
  db-data:
~~~

Không chạy cấu hình này lên DB thật. Hãy dự đoán:

1. Sau `docker compose down`, `db-data` có còn?
2. Sau `docker compose down -v`, `db-data` có thể bị xóa không?
3. Thư mục `./config` có bị Compose xóa không?
4. Nếu `db-data` được khai báo `external: true`, vòng đời thay đổi thế nào?
5. Vì sao không nên chạy `-v` để “reset” khi chưa kiểm kê backup?
6. Trong hệ thống đa node, volume local có tự đồng bộ không?

### Bài F — Backup và restore drill

Với named volume **lab đã được xác minh đúng tên**:

1. Dừng writers để dữ liệu không đổi trong lúc backup.
2. Tạo `backup/records.tar.gz` qua helper container read-only.
3. Khôi phục sang một **volume thử nghiệm mới**.
4. So sánh nội dung marker trước/sau.
5. Chỉ khi restore drill thành công, thử `down -v` trên **project lab**.
6. Xác minh named volume mới trống, rồi restore archive vào volume mới.
7. Giải thích vì sao tar một database đang có writes không phải consistent backup.

**Tiêu chí:** người học không đụng trực tiếp `/var/lib/docker/volumes` và không dùng global volume prune.

### Bài G — Named và anonymous volumes

Giải thích hành vi của:

~~~bash
docker run --name anon-example -v /data alpine:3.21 true
docker run --rm -v /data alpine:3.21 true
docker run --name named-example -v example-data:/data alpine:3.21 true
~~~

Đây là các lệnh mô tả, **đừng chạy nếu tên đã thuộc người khác**. Hãy trả lời:

- Lệnh nào tạo anonymous volume?
- Lệnh nào tạo named volume?
- Khi container dừng mà chưa bị xóa, data nào còn?
- `docker rm -v anon-example` có phạm vi nào?
- `docker rm -v named-example` có tự xóa named volume `example-data` không?
- Vì sao một anonymous volume vẫn có thể chứa dữ liệu cần backup?

### Bài H — Mount che file image

Dockerfile:

~~~dockerfile
FROM alpine:3.21
RUN mkdir -p /app/config && \
    echo 'mode=stable' > /app/config/default.conf
CMD ["cat", "/app/config/default.conf"]
~~~

Compose mount:

~~~yaml
services:
  app:
    image: example/app:1
    volumes:
      - ./config:/app/config
~~~

Giả sử `./config` rỗng. Vì sao `default.conf` không thấy ở runtime dù Dockerfile `RUN` đã tạo file? Điều gì khác giữa:

- Bind một thư mục host rỗng.
- Mount một **named volume rỗng** với cơ chế copy-up mặc định.
- Mount named volume rỗng có `volume.nocopy: true`.
- Mount tmpfs vào cùng path?

Đề xuất cấu hình đúng khi host chỉ cần override **một file config**, không che cả directory.

### Bài I — Non-root và filesystem permissions

Một image chạy `USER 10001:10001`, mount:

~~~yaml
volumes:
  - type: bind
    source: ./data
    target: /data
  - type: tmpfs
    target: /tmp
    tmpfs:
      size: 16777216
~~~

Ứng dụng báo `permission denied` tại `/data/cache`. Hãy:

1. Dùng `id`/`ls -ld`/inspect để tìm runtime UID và mount source.
2. Phân biệt mode/owner của image directory với source host directory.
3. Đưa ra cách provision UID/GID/ACL đúng.
4. Giải thích vì sao `chmod -R 777`/`--privileged` là phương án không phù hợp.
5. Nếu host dùng SELinux, cần điều tra thêm lớp policy nào?
6. Nếu ứng dụng chỉ cần scratch, nên dùng tmpfs ở path nào và cấp quyền ra sao?

### Bài J — Đánh giá tmpfs memory

Container có memory limit 512 MiB, app peak 420 MiB, tmpfs dự kiến ghi 180 MiB (các số **giả định**).

1. `tmpfs.size=256MiB` có cấp thêm memory ngoài cgroup không?
2. Rủi ro OOM và eviction là gì?
3. Nếu tệp scratch không cần giữ, bạn có nên bắt app tạo file dưới temp path khác không?
4. Dữ liệu tmpfs có thể đi vào swap không?
5. Nếu scratch có thể lên tới vài GiB, lựa chọn storage và quota nào phù hợp hơn?
6. Vì sao benchmark RAM/disk trên Docker Desktop cần xem thêm VM limits?

### Bài K — CI artifacts sau khi container bị xóa

Một pipeline dùng:

~~~bash
docker run --rm test-image sh -c 'run-tests && write-reports-to-/tmp'
~~~

Giả định lệnh nội bộ ghi report vào `/tmp`. Sau khi container kết thúc, CI không thấy report.

Hãy phân tích:

- Nếu report ở writable layer, điều gì xảy ra khi `--rm`?
- Nếu report ở tmpfs, điều gì xảy ra?
- Nếu mount host artifact directory vào `/reports` và test ghi vào đó thì sao?
- Nếu dùng named volume, làm thế nào helper/exporter lấy report ra?
- Quyền của CI runner và Docker daemon host ảnh hưởng thế nào?

### Bài L — Chọn storage cho hệ thống có nhiều nodes

Một ứng dụng có 3 API replicas, 2 workers, 1 database và object uploads. Mỗi replica có thể chuyển node.

Hãy lập bảng cho từng loại dữ liệu:

~~~text
API source/config
DB tables/WAL
User uploads
Worker scratch/temp
Application logs
Session tokens/credentials
Cache lớn có thể tái tạo
CI-generated release artifacts
~~~

Với mỗi dòng, chọn volume/bind/tmpfs/external database/object storage hoặc logging/secret service, đồng thời giải thích durability, access scope, consistency, permissions, backup và HA. **Không** dùng một local named volume duy nhất rồi tuyên bố đã đạt distributed storage.

### Bài M — Nhận diện thao tác nguy hiểm

Một người nói:

~~~text
Tắt container xong thì volume không dùng nữa.
Chạy docker volume prune --all để dọn sạch.
Nếu mất DB thì chạy docker compose up lại.
~~~

Hãy phân tích từng câu:

- Một stopped container còn có reference tới volume không?
- Một named volume không được container nào tham chiếu có thể vẫn chứa dữ liệu gì?
- `volume prune --all` có phạm vi nào so với `volume rm NAME`?
- `docker compose up` có khôi phục nội dung volume **đã bị xóa** không?
- Cần owner/backup/restore/approval nào trước cleanup?

**Tiêu chí:** phải từ chối dùng global prune làm bước xử lý mặc định cho một volume đã biết tên.

### Bài N — Báo cáo thí nghiệm hoàn chỉnh

Nộp một bảng:

| Sự kiện | Container ID | Volume marker | Bind marker | tmpfs marker | Layer marker | Kết luận |
| --- | --- | --- | --- | --- | --- | --- |
| Sau ghi lần đầu | ... | Có | Có | Có | Có | ... |
| Stop/start primary | ... | Có | Có | Không | Có | ... |
| Recreate primary | ID mới | Có | Có | Không | Không | ... |
| Down rồi up | ID mới | Có | Có | Không | Không | ... |
| Down -v rồi up | ID mới | Không | Có | Không | Không | ... |
| Restore từ archive | ID mới | Có | Có | Không | Không | ... |

Bảng là **kết quả dự kiến**, không phải bằng chứng đã chạy. Hãy điền thông tin thực tế từ môi trường lab của bạn, giải thích mọi khác biệt và chỉ ra điều kiện có thể gây sai lệch như project name/context, bind path, permission hoặc application startup behavior.

## 21. Checklist trước khi chọn hoặc xóa storage

| Hạng mục | Câu hỏi | Cách kiểm tra |
| --- | --- | --- |
| Data value | Dữ liệu có cần tồn tại sau remove/recreate không? | Data classification/business requirement |
| Owner | Ai sở hữu dữ liệu và cho phép xóa? | Project/team label, change request |
| Docker context | Daemon hiện tại là dev hay production? | `docker context show` |
| Mount type | `volume`, `bind`, `tmpfs` hay writable layer? | `docker inspect .Mounts` |
| Volume identity | Named/anonymous, đúng project name? | `docker volume ls/inspect` |
| Volume driver | Local hay external/shared storage? | Volume inspect + driver docs |
| Bind source | Đường dẫn thuộc host nào? | Absolute path trên daemon host |
| Bind creation | Có gõ sai path và bị tạo directory không? | `create_host_path: false`, host inspect |
| Host access | Container có thể sửa/xóa host files không? | `read_only`/permissions |
| tmpfs lifecycle | File có thể mất khi dừng không? | Data owner, restart test |
| tmpfs memory | Có vượt cgroup limit/size không? | Quota, `docker stats`, OS memory |
| tmpfs swap | Threat model có yêu cầu chống swap/dump không? | Host hardening/security policy |
| Sharing | Có cần nhiều containers truy cập cùng data? | Driver, volume/bind path, concurrency |
| Copy-up | Mount có che/copy file từ image không? | `nocopy`/bind/target inspection |
| Runtime user | UID/GID/ACL/mode đúng không? | `id`/`stat`/ownership |
| SELinux | Host có policy relabel/access đặc biệt không? | Host audit/security policy |
| State consistency | Có database writes, WAL, locks hay transactions? | App/DB-aware design |
| Backup | Có backup gần nhất và restore drill không? | Archive/dump/restore evidence |
| External state | Multi-node có volume data locality issue không? | Node/scheduler/storage topology |
| Compose teardown | Có ai định chạy `down -v` không? | Review flags/volumes |
| Anonymous volumes | Có volumes không còn gắn stable name? | Volume inventory |
| Cleanup | Có đang tính dùng global prune? | Hạn chế phạm vi, xóa đúng object |
| Security | Có vô tình mount Docker socket, host root, secrets không? | YAML/mount review |
| Audit | Có lưu trước/sau và người phê duyệt không? | Incident/change record |

### 21.1. Sơ đồ quyết định nhanh

~~~mermaid
flowchart TD
    A["Một path cần ghi dữ liệu"] --> B{"Cần tồn tại sau container remove?"}
    B -->|Không| C{"Dung lượng nhỏ và chấp nhận mất sau stop?"}
    C -->|Có| D["tmpfs\nsize + memory budget"]
    C -->|Không| E["Writability/runtime cache policy\ntránh dữ liệu nghiệp vụ ở layer"]
    B -->|Có| F{"Cần host chỉnh/đọc trực tiếp path?"}
    F -->|Có| G["Bind mount\nsource + owner + readonly policy"]
    F -->|Không| H{"Chạy đa node/chia sẻ/HA?"}
    H -->|Không| I["Named Docker volume\nbackup + restore"]
    H -->|Có| J["Shared/replicated storage,\nmanaged DB/object service"]
    D --> K["Kiểm tra quyền, security, metrics"]
    E --> K
    G --> K
    I --> K
    J --> K
~~~

## 22. Ghi nhớ: đúng/sai về vòng đời dữ liệu Docker

| Nhận định | Đúng hay sai? | Lý do |
| --- | --- | --- |
| `docker stop` xóa writable layer | **Sai** | Layer còn với container đã dừng |
| `docker start` cùng container giữ mọi dữ liệu tmpfs | **Sai** | tmpfs bị tháo khi stop |
| `docker rm` có thể làm mất dữ liệu writable layer | **Đúng** | Layer thuộc container bị xóa |
| Named volume vẫn còn sau `docker compose down` mặc định | **Đúng** | Named volume có lifecycle riêng |
| `docker compose down -v` luôn an toàn vì chỉ xóa cache | **Sai** | Có thể xóa named DB volumes |
| `down -v` xóa thư mục host của bind mount | **Sai** | Host path không bị Compose xóa như volume |
| Bind mount nguồn ở máy Docker CLI dù daemon ở remote | **Sai** | Source nằm ở daemon host |
| `read_only: true` ngăn host thay đổi file bind | **Sai** | Nó giới hạn ghi từ container qua mount |
| Hai containers có thể mount cùng named volume | **Đúng** | Nhưng cần concurrency/access policy |
| Hai containers có cùng path tmpfs nghĩa chúng chia sẻ file | **Sai** | Mỗi container có tmpfs riêng |
| Anonymous volume là tmpfs | **Sai** | Anonymous vẫn là Docker volume bền tới khi bị xóa |
| Volume local driver tự replicate khi Swarm task đổi node | **Sai** | Data locality theo node/backend |
| Volume rỗng có thể được copy dữ liệu từ image directory | **Đúng** | Default copy-up, trừ `nocopy` |
| Bind mount rỗng tự sao chép file image khi mount | **Sai** | Nó che nội dung sẵn có |
| tmpfs-size bổ sung RAM ngoài container memory limit | **Sai** | Memory usage được tính vào cgroup |
| tmpfs bảo đảm secret không bao giờ xuất hiện trên disk | **Sai** | Có thể swap/dumps/logs theo host |
| `docker volume rm` là bước backup | **Sai** | Đây là xóa volume, không tạo archive |
| Docker volume giữ dữ liệu là đủ chứng minh backup/HA | **Sai** | Phải có restore drills, storage topology |
| Không nên dọn volume trước khi biết owner và dữ liệu | **Đúng** | Tránh mất dữ liệu không thể khôi phục |

**Kết luận:** hãy phân loại dữ liệu theo **thời gian tồn tại, nơi cần truy cập, chủ sở hữu, bảo mật và khả năng khôi phục**. Named volume phù hợp khi cần dữ liệu bền độc lập vòng đời container nhưng vẫn cần backup; bind mount phù hợp khi host và container cần cùng nhìn thấy file nhưng mở ra rủi ro sửa host; tmpfs phù hợp với scratch data có thể bỏ khi container dừng và cần memory budget. Phân biệt thêm writable layer, anonymous volumes, copy-up/nocopy, Compose `down -v` và multi-node storage. **Quan trọng nhất:** chỉ thao tác xóa sau khi đã xác minh Docker context, object owner, backup và phạm vi lệnh.

### Tài liệu tham khảo chính thức

- [Docker: Storage overview — container layers, volumes, bind mounts, tmpfs](https://docs.docker.com/engine/storage/)
- [Docker: Volumes — lifecycle, copy-up, anonymous volumes, backup](https://docs.docker.com/engine/storage/volumes/)
- [Docker: Bind mounts — host paths, permissions, mount over existing files](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker: tmpfs mounts — lifecycle, swap, memory và limitations](https://docs.docker.com/engine/storage/tmpfs/)
- [Docker: Docker Compose volume top-level reference](https://docs.docker.com/reference/compose-file/volumes/)
- [Docker: Compose services — volumes và tmpfs syntax](https://docs.docker.com/reference/compose-file/services/)
- [Docker: docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker: docker compose stop](https://docs.docker.com/reference/cli/docker/compose/stop/)
- [Docker: docker compose down — --volumes](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker: docker compose rm — anonymous volumes](https://docs.docker.com/reference/cli/docker/compose/rm/)
- [Docker: docker container rm](https://docs.docker.com/reference/cli/docker/container/rm/)
- [Docker: docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/)
- [Docker: docker volume prune](https://docs.docker.com/reference/cli/docker/volume/prune/)
- [Docker: docker system df](https://docs.docker.com/reference/cli/docker/system/df/)
- [Docker: Docker Desktop settings and file sharing](https://docs.docker.com/desktop/settings-and-maintenance/settings/)
- [Docker: Swarm services và volume behavior](https://docs.docker.com/engine/swarm/services/)
- [Docker: Docker Engine storage drivers](https://docs.docker.com/engine/storage/drivers/)






