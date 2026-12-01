# Điều tra volume không có dữ liệu hoặc ứng dụng bị từ chối quyền ghi

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt tình huống **volume thực sự rỗng**, **ứng dụng ghi sai đường dẫn**, **dữ liệu bị mount che khuất**, **Compose chọn nhầm volume/project/daemon**, **không có persistence** và **ứng dụng không đủ quyền ghi**.
- Hiểu sự khác nhau giữa **named volume**, **anonymous volume**, **bind mount**, **tmpfs** và writable layer của container, đặc biệt khi container được recreate.
- Đọc mô hình sau nội suy bằng `docker compose config`, liệt kê container và volumes đúng project, rồi kiểm tra `Type`, `Source`, `Destination`, `RW` trong `docker inspect .Mounts` để xác nhận mount **thực tế**.
- Dùng `docker compose logs`, `ps`, `exec`, `id`, `ls -ldn`, `stat` khi có và phép thử ghi **không phá dữ liệu** để phân biệt `EACCES`, `EPERM`, `EROFS`, `ENOSPC`, `EDQUOT`.
- Điều tra **UID/GID**, nhóm bổ sung, mode bits, quyền đi qua thư mục cha, ACL, SELinux, rootless Docker, `userns-remap`, quyền host/VM và chế độ mount chỉ đọc.
- Tái hiện ba tình huống trong lab Alpine + Docker Compose: named volume lưu dữ liệu qua recreate, user không được ghi thư mục sở hữu bởi root, và bind mount `read_only` không thể ghi.
- Sửa lỗi đúng phạm vi: sửa mount target/source, khai báo named volume ổn định, chuẩn bị thư mục ứng dụng có owner phù hợp, phân quyền tối thiểu và khởi động lại/recreate khi cấu hình thay đổi.
- Áp dụng runbook bảo toàn dữ liệu: xác định project/context, thu thập bằng chứng, backup trước khi thay mount/owner, thử sửa trên môi trường cô lập, xác minh và chuẩn bị rollback.
- Nhận biết những trường hợp đặc thù với PostgreSQL, Redis, Docker Desktop/WSL 2 và Docker daemon từ xa, không áp dụng một lệnh `chown` hoặc `down -v` cho mọi tình huống.

Bài thuộc chương **Quan sát và chẩn đoán**, module **DEVOPS_DOCKER_COMPOSE**. Module hướng dẫn dùng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo, xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố runtime.

Với dữ liệu bền vững, một chẩn đoán sai có thể nguy hiểm hơn lỗi ban đầu. Nếu ứng dụng báo “không thấy dữ liệu”, **đừng vội chạy `down -v` để tạo lại database**; nếu báo “Permission denied”, **đừng vội `chmod -R 777` hoặc chạy container `privileged`**. Hãy xác minh đang nhìn đúng nguồn dữ liệu và đúng danh tính tiến trình trước.

## 1. Bắt đầu bằng phân loại triệu chứng

Hai câu báo lỗi có vẻ giống nhau nhưng dẫn tới những nhánh điều tra khác nhau:

```text
"Tôi không thấy dữ liệu / thư mục trống"
          |
          +-- Docker có mount không?
          |        |
          |        +-- Không -> dữ liệu có thể nằm trong writable layer
          |        |
          |        +-- Có -> kiểm tra Type, Source, Destination, project, context
          |
          +-- App có thật sự ghi vào mount target không?
          |
          +-- Named volume nào đang được gắn? Có đổi project name không?
          |
          +-- Bind source có đúng thư mục host không?
          |
          +-- Data bị che bởi mount, chưa được flush, hay ở volume khác?


"Không ghi được / Permission denied / Read-only file system"
          |
          +-- Mount có read_only=true / RW=false không?
          |
          +-- User process là UID:GID nào?
          |
          +-- Owner, group, mode, ACL, SELinux của target?
          |
          +-- User namespace, rootless, Docker Desktop, remote host?
          |
          +-- Disk/inodes/quota đã đầy chưa?
          |
          +-- App đang viết vào mount hay vào root filesystem chỉ đọc?
```

### 1.1. Bảng nhận diện lỗi ban đầu

| Biểu hiện | Không được suy luận vội | Bằng chứng cần tìm |
| --- | --- | --- |
| `ls /data` cho thư mục rỗng | “Docker đã xóa dữ liệu.” | Source và target có đúng; volume có tên gì; data nằm ở volume/project cũ không. |
| Sau `up --force-recreate` mất file | “Volume mất persistence.” | File nằm trong mount hay writable layer; có anonymous volume hay không. |
| `Permission denied` khi tạo file | “Cứ chạy container root là được.” | UID/GID, directory mode/ACL, security labels, ownership của host source. |
| `Read-only file system` | “Owner chưa đúng.” | `Mounts[].RW=false`, `read_only: true` ở service, rootfs policy. |
| `No space left on device` | “Ứng dụng chưa được cấp quyền.” | Host/VM disk free, inodes, volume quota, writable layer/logs. |
| Có file trong image nhưng mount xong mất file | “Build image không copy file.” | Mount đã che các file tại đúng target; named volume có copy-up hay `nocopy`. |
| Dữ liệu xuất hiện trong container nhưng không thấy ở host | “Docker sync bị lỗi.” | Named volume nằm trong Docker-managed storage, không phải `./data`; hoặc app ghi sai path. |
| PostgreSQL/Redis start với database trống | “Hệ quản trị tự reset.” | Image version, `PGDATA`/Redis `dir`, project volume, init/bootstrap semantics. |

**Quy tắc:** thu thập bằng chứng theo hướng **read-only trước**, sau đó mới chọn bước sửa. Nếu dữ liệu production có giá trị, cần biết cách backup/snapshot trước mọi thử nghiệm có thể thay đổi nội dung hoặc ownership.

### 1.2. Các lớp có thể gây ra cùng một triệu chứng

```text
Compose YAML / profile / -f / project name
                  |
                  v
Docker Engine & container runtime
   |              |               |
   v              v               v
Mount metadata   UID/GID         Read-only / userns / LSM
   |              |               |
   +--------------+---------------+
                  |
                  v
Filesystem (host path / Docker volume / tmpfs)
                  |
                  v
Ứng dụng: thật sự ghi path nào? flush/commit lúc nào?
```

Một `docker compose config --quiet` thành công chỉ chứng minh mô hình cấu hình có thể được Compose resolve và validate ở mức tĩnh. Nó **không chứng minh** file trong volume có tồn tại, process có quyền ghi, storage còn chỗ, SELinux cho phép hay database đã commit dữ liệu.

## 2. Năm nơi một file có thể đang tồn tại

Trước khi tìm file “bị mất”, phải xác định **kiểu lưu trữ**.

| Kiểu | Cú pháp Compose ví dụ | File ở đâu? | Vòng đời/đặc trưng |
| --- | --- | --- | --- |
| **Named volume** | `app_data:/data` | Volume Docker quản lý, thường có tên project-scoped. | Bền qua recreate/`down` thông thường; cần đúng volume name/daemon. |
| **Anonymous volume** | `- /data` | Docker volume có ID/tên phát sinh. | Có thể còn sau remove; nhưng không có tên ổn định để `up` mới tự gắn lại. |
| **Bind mount** | `./host-data:/data` | Thư mục/tệp trên **Docker daemon host**. | Phụ thuộc host path, permission và platform sharing. |
| **tmpfs** | `type: tmpfs; target: /run/cache` | Memory-backed mount trong runtime hỗ trợ. | Tạm thời, không dùng để giữ dữ liệu sau stop/recreate. |
| **Writable layer** | Không mount tại path ghi. | Lớp filesystem ghi của **container hiện tại**. | Tồn tại khi container đó tồn tại; mất khi container được xóa/recreate. |

### 2.1. Named volume không phải thư mục `./data`

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - app_data:/data

volumes:
  app_data:
```

`app_data` là **logical volume name** trong Compose. Trên Docker Engine thông thường, tên thực tế có thể giống `tenproject_app_data`, trừ khi dùng `name`/`external` để điều khiển. Nó **không** tạo thư mục `./app_data` hay `./data` trong repository.

Muốn lưu tại host path của repository, cần **bind mount**:

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - type: bind
        source: ./host-data
        target: /data
        bind:
          create_host_path: false
```

Hai cấu hình có thể cho ứng dụng thấy cùng path `/data` **nhưng dữ liệu nằm ở hai nguồn hoàn toàn khác nhau**.

### 2.2. Anonymous volume dễ gây hiểu nhầm

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - /data
```

Không có phần source trước `:/data`. Docker tạo một **anonymous volume** và container có thể ghi dữ liệu vào đó.

Khi chạy `docker compose down`, anonymous volumes mặc định **không bị xóa** nhưng cũng **không được tự động nối lại** khi `up` tạo container mới. Vì thế ứng dụng nhìn như “mất dữ liệu” trong khi dữ liệu cũ có thể vẫn còn trong một volume không có tên ổn định.

**Không chạy `docker volume prune` ngay lúc này.** Trước tiên kiểm tra mounts/volumes của container cũ nếu còn, xem tên volume qua `docker volume ls` và metadata/backup. Với dữ liệu cần bền vững, chuyển sang named volume hoặc bind mount có đường dẫn rõ ràng theo kế hoạch di chuyển dữ liệu.

### 2.3. Writable layer không bền qua recreate

Nếu ứng dụng ghi `/app/uploads/image.png` nhưng bạn mount volume ở `/data`, dữ liệu thực tế đang nằm trong writable layer **ngoài mount**. `docker compose restart` container cũ có thể giữ file, nhưng `docker compose up --force-recreate` tạo container mới có writable layer mới và file biến mất.

Cách sửa là đổi đường dẫn ứng dụng để ghi trong mount **hoặc** gắn volume đúng tại đường dẫn ứng dụng sử dụng. **Trước khi đổi mount target, phải sao lưu dữ liệu còn ở writable layer/container cũ**, nếu không việc mount mới có thể che file cũ, và khi remove container thì mất luôn.

### 2.4. tmpfs và secrets/configs không phải nơi lưu dữ liệu bền vững

`tmpfs` chỉ dùng cho dữ liệu tạm như cache hoặc file runtime không cần tồn tại sau container lifecycle. Mount file qua Compose `secrets` hoặc `configs` phục vụ **cấp dữ liệu cấu hình/bí mật**, không được coi như một volume dữ liệu ứng dụng có thể cập nhật tùy ý; file secret/config thường xuất hiện read-only và có giới hạn quyền/UID/GID tùy platform.

Nếu ứng dụng cố ghi “session” vào `/run/secrets` hoặc “database.sqlite” vào thư mục config đã mount chỉ đọc, lỗi quyền là hành vi kỳ vọng; sửa **đường dẫn ghi** hoặc thiết kế storage khác, không cấp quyền ghi cho secret.

## 3. Mount masking và copy-up: file không tự biến mất

### 3.1. Bind mount che dữ liệu của image

Giả sử image có:

```text
/app/
├── app.py
├── config.yaml
└── static/
    └── index.html
```

Và Compose:

```yaml
services:
  web:
    image: example/web:dev
    volumes:
      - ./empty-static:/app/static
```

Nếu `./empty-static` trên host rỗng, container sẽ nhìn thấy `/app/static` **rỗng** mặc dù image đã chứa `index.html` tại path đó. Nội dung image bị **che bởi bind mount**. Không có thao tác sao chép mặc định từ image sang bind source.

Hình dung:

```text
Image layer:
  /app/static/index.html     <- có file

Bind source host:
  ./empty-static/            <- rỗng

Container sau mount:
  /app/static/               <- nhìn thấy host directory rỗng
  /app/static/index.html     <- không thấy qua path đang mount
```

**Khắc phục:** dùng đúng host source có data, hoặc không mount phủ thư mục chứa file cần dùng; nếu cần khôi phục file từ image, tạo **container riêng không có mount** rồi kiểm tra/sao chép có kiểm soát trước khi thay cấu hình. Không xóa volume/host directory chỉ để “hiện lại” file image.

### 3.2. Named volume rỗng có cơ chế copy-up mặc định

Khác bind mount: nếu Docker mount một **named volume rỗng** lên một thư mục trong image đã có dữ liệu, Docker thường **sao chép nội dung thư mục image vào volume** lúc tạo/gắn ban đầu.

```yaml
services:
  web:
    image: example/web:dev
    volumes:
      - type: volume
        source: web_assets
        target: /app/static

volumes:
  web_assets:
```

Tuy nhiên:

- **Volume không rỗng** sẽ che dữ liệu image ở target; Docker không tự đồng bộ thay đổi mới từ image.
- Cơ chế sao chép chỉ áp dụng khi khởi tạo volume rỗng theo semantics volume, **không phải migration/versioning**.
- Nếu source image tại target cũng không có dữ liệu, volume vẫn có thể rỗng.
- Nếu khai báo `volume.nocopy: true`, Docker **không** sao chép dữ liệu image sang empty volume lúc mount.

Ví dụ long syntax:

```yaml
services:
  web:
    image: example/web:dev
    volumes:
      - type: volume
        source: web_assets
        target: /app/static
        volume:
          nocopy: true

volumes:
  web_assets:
```

Không sử dụng `nocopy` khi đang mong copy dữ liệu mặc định từ image. Đồng thời **không dựa vào copy-up** để cập nhật data khi triển khai image mới lên volume đã có dữ liệu.

### 3.3. Không sửa lỗi bằng cách xóa named volume

Nếu image v2 có `/app/static/new.html` nhưng volume `web_assets` vẫn chứa file v1, xóa volume rồi chạy lại có thể khiến v2 file xuất hiện — **nhưng cũng làm mất dữ liệu người dùng** trong volume.

Cách đúng là xác định file nào **read-only image assets** và file nào **user-generated**, sau đó:

1. Backup volume hiện tại.
2. Xem diff giữa image mới và data đang có.
3. Di chuyển dữ liệu qua quy trình migration/sync có kiểm soát, với quyền ghi phù hợp.
4. Không mount user-data volume phủ thư mục static assets của image nếu hai nguồn không có cùng lifecycle.

Nguồn: [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) và [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/).

## 4. Một runbook chỉ-đọc trước khi thay đổi dữ liệu

### 4.1. Xác nhận Docker daemon, project và bộ file

Trong thư mục chứa Compose project:

```bash
docker context show
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --volumes
docker compose ps -a
```

Ghi chú:

- `docker context show` cho biết đang điều khiển **Docker daemon nào**.
- `docker compose config` cho thấy model sau khi merge các file `-f`, nội suy biến và chuẩn hóa cấu hình.
- `docker compose ps -a` cho thấy containers đang chạy/đã dừng của project hiện tại.
- `docker compose config --volumes` liệt kê logical volume names, **không** bảo đảm volumes có dữ liệu hay được app ghi đúng.
- Nếu dùng `-p`, `-f`, `--env-file`, profile hoặc `COMPOSE_PROJECT_NAME`, phải **dùng cùng bộ đầu vào ở mọi lệnh điều tra**.

Lỗi phổ biến: developer chạy `docker compose -p app-dev up`, nhưng khi kiểm tra lại gọi `docker compose ps` không có `-p`. Compose đang nhìn một **project khác**; volume có thể không hề mất.

### 4.2. Đọc logs trước để xác định lỗi thật

```bash
docker compose logs --no-color --tail=100 app
docker compose ps -a
```

`app` là tên service minh họa; thay bằng tên thực trong project của bạn.

Tìm tín hiệu:

- `Permission denied`, `EACCES`, `EPERM`.
- `Read-only file system`, `EROFS`.
- `No space left on device`, `ENOSPC`; quota `EDQUOT`.
- `Cannot create directory`, `open() failed`, `mkdir failed`.
- `Database directory is not empty` hoặc `initdb`/permission failure.
- Ứng dụng thông báo đường dẫn thực mà nó muốn ghi, ví dụ `/srv/app/uploads` trong khi Compose chỉ mount `/data`.

**Không công bố log chứa password, connection strings hoặc PII.** Với production, lưu bằng chứng theo quyền truy cập/retention của tổ chức và lọc/redact trước khi chia sẻ.

### 4.3. Đọc mount thực tế từ một container

Trên Bash Linux/macOS/WSL, với service `app` **chỉ có một container đang chạy**:

```bash
cid="$(docker compose ps -q app)"

docker inspect \
  --format '{{range .Mounts}}{{printf "%s  %s -> %s  RW=%t\n" .Type .Source .Destination .RW}}{{end}}' \
  "$cid"
```

Ý nghĩa:

- `Type=volume`: Docker-managed named/anonymous volume.
- `Type=bind`: source host path.
- `Type=tmpfs`: dữ liệu tạm.
- `Source`: nguồn thực Docker Engine gắn (đường dẫn host hoặc storage path); với named volume, xem thêm `Name` nếu cần.
- `Destination`: target trong container — **ứng dụng phải ghi vào chính path hoặc thư mục con của nó**.
- `RW=true/false`: mount có được gắn read-write không; **RW=true chưa chứng minh process đủ quyền Unix/ACL/SELinux**.

Lệnh trên chỉ phù hợp singleton vì nếu `app` có nhiều replicas, `docker compose ps -q app` có thể trả **nhiều ID**. Phải lặp/inspect từng container thay vì ghép danh sách thành một ID duy nhất. Trên Windows PowerShell, có thể lưu ID riêng:

```powershell
$cid = docker compose ps -q app
docker inspect --format '{{json .Mounts}}' $cid
```

Không chỉnh `Mountpoint` trực tiếp dưới Docker root directory. Metadata giúp bạn xác định nguồn; thao tác sửa dữ liệu nên dùng container/volume driver và quy trình backup phù hợp.

### 4.4. Kiểm tra đúng tên named volume

```bash
docker compose volumes
docker volume ls
```

Trên một Docker Engine thông thường, nếu project tên `myapp` và logical volume `db_data`, Docker có thể tạo tên thực `myapp_db_data`. Nhưng nếu YAML có:

```yaml
volumes:
  db_data:
    name: shared-database-data
```

thì tên thực là `shared-database-data`, không có prefix project. Hoặc nếu:

```yaml
volumes:
  db_data:
    external: true
```

thì Docker Compose tìm volume đã tồn tại; **không** tự tạo external volume bị thiếu. External volume cũng **không bị Compose xóa bằng `down -v`** theo semantics external.

Dùng tên thực vừa xác nhận:

```bash
docker volume inspect <TEN_VOLUME_THUC_TE>
```

Trong ví dụ trên, `<TEN_VOLUME_THUC_TE>` là placeholder để người học thay bằng tên từ `docker compose volumes`, **không** nhập nguyên dấu `< >` vào shell. Kiểm tra `Name`, `Driver`, `Labels`, `Mountpoint` và các mount options nếu có. `docker volume inspect` **không** trả lại danh sách file đang tồn tại bên trong volume.

### 4.5. Kiểm tra container từ bên trong mà không ghi file

Nếu image có shell:

```bash
docker compose exec -T app sh -c 'id; umask; ls -ldn /data; ls -la /data'
```

Với Linux image có công cụ `stat`:

```bash
docker compose exec -T app sh -c 'stat -c "%u:%g %a %n" /data'
```

Ghi nhận:

- UID, primary GID, supplementary groups của **process được exec**.
- Owner UID/GID/mode của target và **các thư mục cha**.
- App có thật sự ghi vào `/data` không, hay dùng path khác qua biến môi trường?
- File có nhìn thấy trong container khác cùng volume không?

**Cẩn trọng:** `docker compose exec` mặc định chạy với user được cấu hình cho container, nhưng application process có thể tự drop privileges sau startup. Vì vậy `id` của một shell debug chưa chắc là UID của process thực đang ghi file. Nếu nghi ngờ, đọc `/proc/<pid>/status` khi có quyền hoặc xem process tree/entrypoint.

Các image `distroless` có thể không có `sh`, `ls` hay `stat`. Khi đó không nên sửa image production chỉ để thêm shell; sử dụng `docker inspect`, ứng dụng diagnostic endpoint hoặc **helper container đọc volume trên môi trường đã được cho phép**.

### 4.6. Kiểm tra đường dẫn thực mà ứng dụng ghi

Ví dụ Compose:

```yaml
services:
  api:
    image: example/api:1.0
    environment:
      UPLOAD_DIR: /srv/app/uploads
    volumes:
      - uploads:/data

volumes:
  uploads:
```

Nếu code dùng `UPLOAD_DIR=/srv/app/uploads`, file được ghi **ngoài mount** `/data`. Đây là lỗi đường dẫn, không phải lỗi volume chưa cấp quyền.

Hai hướng khắc phục tương đương về mục tiêu nhưng khác vận hành:

1. Đổi `UPLOAD_DIR=/data`, nếu ứng dụng cho phép.
2. Hoặc mount `uploads` đúng tại `/srv/app/uploads`.

**Trước khi đổi mount**, kiểm tra và backup file trong container cũ nếu đã phát sinh data; mount mới có thể che file và recreate có thể xóa writable layer cũ.

## 5. Điều tra quyền ghi: đừng chỉ nhìn `chmod`

Khi `Mounts[].RW=true` mà ứng dụng vẫn nhận `Permission denied`, filesystem có thể đang áp dụng nhiều lớp kiểm soát khác nhau.

### 5.1. UID, GID và quyền đi qua thư mục

Trên Linux, file ownership được lưu bằng **UID/GID dạng số**, không phải bằng username hiển thị trong `/etc/passwd` của container. Ví dụ:

```text
Process app:
  uid=10001 gid=10001

Volume mount /data:
  drwxr-xr-x root root

Quyền tại /data:
  owner(root): rwx
  group(root): r-x
  other:       r-x

UID 10001 không thuộc root -> có thể đọc/liệt kê nếu được phép,
nhưng không được tạo file mới trực tiếp trong /data.
```

Ba nhóm permission của thư mục:

- `r`: đọc danh sách tên entries trong directory, tùy quyền traverse.
- `w`: tạo/xóa/đổi tên entries trong directory **khi đồng thời có quyền `x` thích hợp**.
- `x`: đi vào/traverse thư mục; nếu thiếu `x` ở **bất kỳ thư mục cha nào**, mở một file bên dưới vẫn có thể thất bại.
- **Quyền của file đã có** khác quyền tạo file mới trong directory: mở để ghi một file cần write permission phù hợp trên file, còn tạo file mới cần quyền trên parent directory.

Một file có mode `0666` nhưng parent directory không có `x` phù hợp vẫn có thể không mở được. Ngược lại, thư mục `0777` là cấu hình quá rộng trong phần lớn môi trường; không dùng làm giải pháp mặc định.

### 5.2. Xem user trong Compose, Docker Engine và process

Trong Compose:

```yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    volumes:
      - app_data:/data

volumes:
  app_data:
```

Trước tiên:

```bash
docker compose config
docker compose ps -a
```

Nếu container có shell:

```bash
docker compose exec -T api sh -c 'id; ls -ldn / /data; umask'
```

Nếu cần xem thông tin Linux process chính:

```bash
docker compose exec -T api sh -c 'grep -E "^(Name|Uid|Gid|Groups):" /proc/1/status'
```

**Giới hạn:** PID 1 có thể là init wrapper, supervisor hoặc parent process chạy với UID khác process ghi file. Ứng dụng cũng có thể drop privileges sau khi start. Khi nghi ngờ, xác định PID thực từ `docker compose top` hoặc process instrumentation rồi kiểm tra UID/GID của **đúng tiến trình**.

Trên host Linux native, kiểm tra host source:

```bash
ls -ldn ./host-data
stat -c '%u:%g %a %n' ./host-data
```

`stat -c` là cú pháp GNU/Linux; trên macOS/BSD dùng cú pháp phù hợp hệ điều hành hoặc `ls -ldn`. Với Docker Desktop, host uid/gid/mode báo từ filesystem có thể không ánh xạ 1:1 sang Linux VM.

### 5.3. Kiểm tra từng thư mục cha

Giả sử ứng dụng muốn tạo:

```text
/data/uploads/2026/11/photo.jpg
```

Cần phân biệt:

- `/data` có phải mount target thật không?
- `uploads` và các thư mục con có tồn tại không?
- Tiến trình có quyền traverse các directory `/data`, `/data/uploads`, `.../2026`, `.../11` không?
- Có quyền tạo entry ở **thư mục cha chứa file** không?
- File đích đã có nhưng thuộc UID/GID khác và không cho ghi hay chưa?

Trên image có công cụ phù hợp:

```bash
docker compose exec -T api sh -c '
  id
  ls -ldn /data /data/uploads /data/uploads/2026 2>&1
'
```

Không thể kết luận chỉ từ mode của `/data` nếu lỗi xảy ra trong một thư mục con có owner khác. Trên Linux có `namei -l`, nó có thể hiển thị quyền của từng thành phần path; không giả định image tối giản đã cài công cụ này.

### 5.4. ACL có thể thay đổi kết quả dù mode bits có vẻ đúng

Nếu filesystem host dùng POSIX ACL, các quyền được cấp qua ACL và ACL mask có thể ảnh hưởng quyền effective của user/group. Trên Linux host có công cụ:

```bash
getfacl -p ./host-data
```

Chỉ chạy khi đã có `getfacl` và có quyền đọc metadata. Nếu chưa cài, không nên thay quyền/tắt ACL chỉ để thực hiện chẩn đoán. Với NFS/CIFS/SMB, quyền còn phụ thuộc server ACL, mount options và identity mapping.

### 5.5. SELinux: có quyền Unix vẫn bị từ chối

Trên Linux host có SELinux enforcing, bind mount có thể không truy cập được vì **nhãn bảo mật (security context)** không phù hợp, ngay cả khi mode `0775` và UID/GID trông đúng.

Trong Compose short syntax có tùy chọn:

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - "./host-data:/data:z"
```

- `:z`: relabel nội dung bind source theo cách cho phép **chia sẻ** giữa nhiều container theo semantics SELinux tương ứng.
- `:Z`: nhãn **private** dành cho container trong phạm vi hỗ trợ, có thể khiến container khác không còn truy cập được cùng dữ liệu.
- Với long syntax trên Compose hỗ trợ, có thể dùng `bind.selinux: z` hoặc `Z`.

**Cảnh báo:** relabel thay đổi nhãn trên **host path**. Không dùng `:Z`/`:z` bừa bãi cho thư mục hệ thống, home directory, shared production data hoặc những file ứng dụng host cũng cần truy cập. Kiểm tra SELinux audit logs/`ls -Z` và chính sách tổ chức trước khi áp dụng. Tùy chọn này không có ý nghĩa khi platform không dùng SELinux và có các giới hạn theo Docker backend.

### 5.6. Rootless Docker và `userns-remap`

Một UID hiển thị là `0` hay `10001` trong container **không nhất thiết trùng** UID trên Docker host.

- `userns-remap` có thể ánh xạ UID 0 trong container thành một UID cao trong dải subordinate của host.
- Rootless Docker có cơ chế ánh xạ khác: container UID 0 thường tương ứng host user chạy rootless daemon, các UID không phải 0 có thể ánh xạ sang subordinate IDs.
- Quyền trên bind source phải được đánh giá theo **mapping thực tế**, không chỉ chạy `chown 10001:10001` trên host theo trực giác.
- Docker Desktop/WSL 2 có thêm lớp filesystem sharing và NTFS/VM semantics.

Chạy `chown -R` trên một thư mục host khi chưa biết UID mapping có thể làm **hỏng quyền của ứng dụng khác** hoặc ảnh hưởng hàng triệu file. Với hệ thống có user namespace/remote volume driver, hãy dùng quy trình provisioning quyền được thiết kế riêng cho backend.

Nguồn: [Docker Docs — User namespace remapping](https://docs.docker.com/engine/security/userns-remap/) và [Rootless UID/GID mapping](https://docs.docker.com/engine/security/rootless/uid-gid-mapping).

### 5.7. `read_only` của mount khác `read_only` của root filesystem

Hai cấu hình nhìn giống nhưng phạm vi khác nhau.

**A. Mount riêng bị read-only:**

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - type: volume
        source: app_data
        target: /data
        read_only: true

volumes:
  app_data:
```

`/data` không thể ghi qua mount này, dù container process là root. `docker inspect` thường cho `Mounts[].RW=false`.

**B. Root filesystem của container bị read-only:**

```yaml
services:
  app:
    image: alpine:3.20
    read_only: true
    volumes:
      - type: volume
        source: app_data
        target: /data
        read_only: false

volumes:
  app_data:
```

Ở B, writable layer/rootfs của container bị đặt read-only, **nhưng mount `/data` có thể vẫn ghi được** nếu được cấu hình read-write và permissions cho phép. Do đó phải đọc **cả** `HostConfig.ReadonlyRootfs` **và** `Mounts[].RW`, không suy từ một field ra toàn bộ.

### 5.8. Phân biệt errno trước khi sửa

| Tín hiệu thường gặp | Nghĩa chính | Nhánh xử lý ưu tiên |
| --- | --- | --- |
| `EACCES` / `Permission denied` | Quyền truy cập file/directory không cho phép, có thể do mode/ACL/LSM. | UID/GID, parent traverse, ACL, SELinux. |
| `EPERM` / `Operation not permitted` | Thao tác bị cấm bởi policy/capability/immutable flags/mapping, tùy syscall. | Xem thao tác cụ thể, capabilities, security context, filesystem. |
| `EROFS` / `Read-only file system` | Target đang thuộc filesystem/mount chỉ đọc. | `read_only`, `Mounts[].RW`, rootfs, storage backend. |
| `ENOSPC` / `No space left on device` | Hết blocks hoặc inodes, tùy filesystem. | Disk free/inodes, Docker VM/host/volume, logs. |
| `EDQUOT` / `Disk quota exceeded` | Quota người dùng/project/filesystem đã chạm giới hạn. | Quota của storage backend, không `chmod`. |
| `ENOENT` / `No such file or directory` | Parent path hoặc mount source/target kỳ vọng không tồn tại. | Đường dẫn, type file/directory, path resolution, startup. |

Thông điệp lỗi có thể được ứng dụng gói lại; hãy lấy **path, syscall, errno và thời điểm** nếu log có. Một lỗi `EROFS` không thể chữa bằng `chown`; một lỗi `ENOSPC` không được chữa bằng `chmod 777`.

## 6. Bài thực hành: ba service để phân biệt persistence và quyền ghi

Lab dùng `alpine:3.20` và hai named volumes **chỉ phục vụ học tập**. Không có database, credential, network port hoặc mount hệ thống nhạy cảm. Ba services:

1. `named_probe`: ghi file trong named volume và file tạm ngoài mount, rồi recreate container để kiểm tra persistence.
2. `uid_probe`: chạy UID `10001` với named volume có directory thuộc root; thử ghi và chuẩn bị một thư mục con có ownership thích hợp.
3. `readonly_probe`: bind mount một thư mục host với `read_only: true`, chứng minh lỗi ghi khác với Unix permissions.

### 6.1. Điều kiện và cấu trúc

- Docker Engine/Desktop chạy Linux containers, Compose plugin hoạt động.
- Có thể tải `alpine:3.20`.
- Thực hiện trong thư mục riêng, trên Docker context dành cho **lab**, không phải host dữ liệu thật.
- Không dùng `docker volume prune`, `system prune` hoặc thay ownership của Docker root directory.

```text
storage-diagnostics-lab/
├── compose.yaml
└── host-data/
    └── reference.txt
```

Tạo thư mục và một file mẫu không nhạy cảm trên Bash:

```bash
mkdir -p host-data
printf '%s\n' 'read-only sample' > host-data/reference.txt
```

Trên Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force host-data | Out-Null
Set-Content -Path host-data/reference.txt -Value 'read-only sample'
```

### 6.2. Tệp `compose.yaml` của lab

```yaml
name: storage-diagnostics-lab

services:
  named_probe:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - evidence_data:/data

  uid_probe:
    image: alpine:3.20
    user: "10001:10001"
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - restricted_data:/work

  readonly_probe:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - type: bind
        source: ./host-data
        target: /mnt/input
        read_only: true
        bind:
          create_host_path: false

volumes:
  evidence_data:
  restricted_data:
```

**Vì sao chọn như vậy?**

- `named_probe` và `uid_probe` có **hai named volumes khác nhau**, không đụng nhau.
- `uid_probe` chạy non-root (`10001:10001`), là tình huống phổ biến ở image ứng dụng hiện đại.
- `readonly_probe` không thể ghi vào bind mount, kể cả khi chạy root, vì mount **read-only**.
- `create_host_path: false` khiến Compose fail sớm nếu `./host-data` bị thiếu; không âm thầm tạo thư mục nhầm.
- `sleep 3600` chỉ giữ process hoạt động để học dùng `exec`. Hết thời gian này container có thể exit; nếu vậy dùng `docker compose up -d` để bắt đầu lại phiên lab.
- Không dùng `container_name` hay các đường dẫn host như `/var/lib/docker`; lab không can thiệp dữ liệu các project khác.

**Caveat về UID:** Docker-managed volume mới tạo trong lab Linux thông thường có root directory không cho UID `10001` ghi trực tiếp. Trên một backend/volume driver đã được tùy biến quyền hoặc có copy-up từ image khác, kết quả có thể khác; **hãy đọc `id`/`ls -ldn` trước khi kết luận**, không giả định quyền luôn giống nhau trên mọi platform.

### 6.3. Bước 1 — Kiểm tra mô hình và chạy lab

Trong thư mục `storage-diagnostics-lab`:

```bash
docker context show
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --volumes

docker compose up -d
docker compose ps
```

Kỳ vọng có ba services `named_probe`, `uid_probe` và `readonly_probe` cùng hai named volumes `evidence_data`, `restricted_data`.

Với lỗi khi start, dùng `docker compose logs --tail=60 <service>` và `docker compose ps -a`. Không chạy `down -v` để “reset” trước khi hiểu lỗi mount.

### 6.4. Bước 2 — Xem mount metadata trước mọi thử nghiệm ghi

Đối với singleton `named_probe`:

```bash
named_id="$(docker compose ps -q named_probe)"

docker inspect \
  --format '{{range .Mounts}}{{printf "%s  %s -> %s  RW=%t\n" .Type .Source .Destination .RW}}{{end}}' \
  "$named_id"
```

Kỳ vọng một `volume` tại `Destination=/data` và `RW=true`.

Đối với `readonly_probe`:

```bash
readonly_id="$(docker compose ps -q readonly_probe)"

docker inspect \
  --format '{{range .Mounts}}{{printf "%s  %s -> %s  RW=%t\n" .Type .Source .Destination .RW}}{{end}}' \
  "$readonly_id"
```

Kỳ vọng `Type=bind`, `Destination=/mnt/input` và `RW=false`. `Source` trỏ tới thư mục `host-data` đã resolve trên Docker host/backend, không phải named volume.

### 6.5. Bước 3 — Một file bền vững và một file không bền

Chỉ với lab disposable:

```bash
docker compose exec -T named_probe sh -c '
  printf "data-in-volume\n" > /data/persist.txt
  printf "data-in-container-layer\n" > /tmp/ephemeral.txt
  ls -l /data/persist.txt /tmp/ephemeral.txt
'
```

Kỳ vọng cả hai file tồn tại **trong container hiện tại**. Nhưng nguồn lưu khác nhau:

- `/data/persist.txt` nằm trong named volume `evidence_data`.
- `/tmp/ephemeral.txt` nằm trong writable layer của container `named_probe` (không có mount cho `/tmp` trong lab).

Bây giờ recreate **chỉ** `named_probe`:

```bash
docker compose up -d --force-recreate named_probe
```

Đọc lại:

```bash
docker compose exec -T named_probe sh -c '
  if test -f /data/persist.txt; then
    echo "VOLUME_PERSISTED"
  else
    echo "VOLUME_MISSING"
  fi

  if test -e /tmp/ephemeral.txt; then
    echo "EPHEMERAL_STILL_PRESENT"
  else
    echo "EPHEMERAL_GONE"
  fi
'
```

Kỳ vọng:

```text
VOLUME_PERSISTED
EPHEMERAL_GONE
```

Kết quả minh họa: **không phải mọi dữ liệu “trong container” đều được lưu vào volume**. `restart` trên container cũ và `recreate` có semantics khác về writable layer. Không dùng `--force-recreate` trên project dữ liệu thật nếu chưa hiểu việc dữ liệu nằm ngoài mounts.

### 6.6. Bước 4 — Tái hiện lỗi UID/GID

Trong lab Linux thông thường, thử:

```bash
docker compose exec -T uid_probe sh -c '
  id
  ls -ldn /work
  printf "hello\n" > /work/blocked.txt
'
```

Kỳ vọng UID `10001` và lỗi ghi vào `/work` vì thư mục root của named volume không thuộc UID này và không có quyền write cho group/other.

**Nếu test ghi thành công**, backend của bạn có permission khác mặc định; hãy kiểm tra owner/mode và không ghi nhận sai rằng test bắt buộc phải thất bại. Mục tiêu học là dùng `id` + `ls -ldn` + mount metadata để **giải thích kết quả thật**.

### 6.7. Bước 5 — Chuẩn bị thư mục con có quyền tối thiểu

Với **đúng volume mới của lab**, có thể thực hiện một lần bằng user root **chỉ trong container lab**:

```bash
docker compose exec -T -u 0:0 uid_probe sh -c '
  mkdir -p /work/app
  chown 10001:10001 /work/app
  chmod 0750 /work/app
  ls -ldn /work/app
'
```

Sau đó chạy lại bằng user ứng dụng `10001`:

```bash
docker compose exec -T uid_probe sh -c '
  id
  printf "write-ok\n" > /work/app/ok.txt
  cat /work/app/ok.txt
'
```

Kỳ vọng:

```text
write-ok
```

Tại sao chuẩn bị **thư mục con `/work/app`** thay vì `chmod 777 /work`?

- Chỉ trao quyền ở **đúng đường dẫn ứng dụng cần ghi**.
- Không mở quyền cho mọi user/container.
- Không thay ownership hàng loạt của mọi file hiện có.
- Dễ kiểm tra và rollback trên một lab/volume có phạm vi rõ.

**Không mang nguyên `chown 10001:10001` sang production** nếu chưa xác định UID/GID, image behavior, backup, volume driver, namespace mapping và những process khác dùng cùng volume. Trên rootless/userns/remote volume driver, cả lệnh chạy dưới container root có thể không đủ quyền hoặc có semantics khác.

### 6.8. Bước 6 — Tái hiện mount read-only

Thử đọc trước:

```bash
docker compose exec -T readonly_probe sh -c '
  id
  ls -ldn /mnt/input
  cat /mnt/input/reference.txt
'
```

Kỳ vọng thấy dòng `read-only sample`.

Sau đó cố gắng ghi **một file mới chỉ trong lab**:

```bash
docker compose exec -T readonly_probe sh -c '
  printf "should-fail\n" > /mnt/input/blocked.txt
'
```

Kỳ vọng command **trả exit code khác 0**, thông điệp có thể là `Read-only file system`. Đây là hiệu ứng của `read_only: true` ở mount; `chown` hay `chmod` không thể biến mount read-only thành read-write.

**Cách sửa đúng** nếu app thật sự cần tạo data là thiết kế một **writable target khác** hoặc thay mount policy theo quy trình phê duyệt. Trong lab, có thể sửa `read_only: true` thành `false` rồi `docker compose up -d --force-recreate readonly_probe`, nhưng chỉ làm khi host source đúng và chính sách cho phép app ghi lên host.

### 6.9. Bước 7 — Kiểm tra named volume thực tế

```bash
docker compose volumes
docker volume ls
```

Chú ý tên thực `storage-diagnostics-lab_evidence_data` và `storage-diagnostics-lab_restricted_data` theo cách đặt tên mặc định thông thường; nếu environment/override dùng `name`/`external`, hãy lấy **tên thực** từ output thay vì hardcode.

Để xem metadata volume:

```bash
docker volume inspect storage-diagnostics-lab_evidence_data
```

**Lệnh cuối chỉ đúng với Compose project name mặc định và volume chưa bị custom name.** Nếu tên khác, thay bằng tên thực. Dữ liệu `persist.txt` phải được xác minh trong container `named_probe` tại `/data`; `docker volume inspect` không liệt kê file contents.

### 6.10. Bước 8 — Dọn lab có kiểm soát

Giữ dữ liệu lab để quay lại học:

```bash
docker compose down
```

`down` mặc định giữ named volumes; lần `up` sau có thể đọc lại `/data/persist.txt`, nếu project/context/volume name không đổi.

**Chỉ khi chủ động muốn xóa dữ liệu của đúng lab disposable**, sau khi xác minh không dùng chung Docker context/project với dữ liệu cần giữ:

```bash
# CẢNH BÁO: xóa named volumes của project lab.
docker compose down -v
```

Đây là bước **xóa dữ liệu** không phải bước chẩn đoán. Tuyệt đối không dùng `down -v`, `docker volume prune` hoặc `docker system prune --volumes` trên Docker daemon chứa dữ liệu quan trọng mà chưa được xác định rõ phạm vi và có phương án backup.

## 7. Bind mount “rỗng”: kiểm tra source path, type và host thực

### 7.1. Hai cú pháp trông giống nhau nhưng khác semantics

```yaml
services:
  # Named volume — Docker quản lý:
  app_named:
    image: alpine:3.20
    volumes:
      - app_data:/data

  # Bind mount — path tương đối trên host:
  app_bind:
    image: alpine:3.20
    volumes:
      - ./app-data:/data

volumes:
  app_data:
```

Trong ví dụ:

- `app_data:/data` là named volume.
- `./app-data:/data` là bind mount.
- Thêm `./` trước tên source làm thay đổi **loại mount**, không phải đổi tên một volume.

Trên Compose với local runtime, relative host paths được resolve theo quy tắc Compose file/project directory và bộ file `-f` đang dùng. Với nhiều file override, cần kiểm tra model được resolve thay vì suy ra từ vị trí của terminal hiện tại.

### 7.2. Đừng để Compose tự tạo source path sai kiểu

Cú pháp ngắn có hành vi tương thích cũ: khi bind source host path chưa tồn tại, Docker Compose có thể tự tạo **thư mục**. Ví dụ:

```yaml
volumes:
  - ./config/app.conf:/etc/app/app.conf
```

Nếu `./config/app.conf` chưa tồn tại, một **directory tên `app.conf`** có thể được tạo trên host, khiến mount file-to-file thất bại với lỗi kiểu `not a directory` hoặc app đọc path không đúng.

Dùng long syntax để fail-fast:

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - type: bind
        source: ./config/app.conf
        target: /etc/app/app.conf
        read_only: true
        bind:
          create_host_path: false
```

**Yêu cầu:** host source phải có đúng kiểu (file nếu target file, directory nếu target directory) và tồn tại trước khi `up`. Bổ sung `create_host_path: false` không sửa ownership hoặc tự cấp file content; nó chỉ tránh tạo thư mục ngoài ý muốn.

### 7.3. Remote Docker daemon và Docker Desktop/WSL

- **Remote Docker Engine**: bind source thuộc filesystem của **máy chạy daemon**, không tự sao chép từ laptop đang dùng CLI.
- **Docker Desktop**: Engine chạy trong Linux VM/backend và Desktop có cơ chế chia sẻ host paths; host file permissions và đồng bộ có thể khác native Linux.
- **WSL 2**: đường dẫn trong Linux distro so với `/mnt/c/...` có semantics quyền và performance khác nhau; xem backend và vị trí chạy Compose CLI.
- **Rootless/userns-remap**: UID/GID ánh xạ từ container sang host, nên không suy luận theo UID ở laptop nếu daemon và host khác.
- **Network filesystem (NFS/SMB/CIFS)**: có thể chịu server-side ACL, mount options, UID mapping và quyền từ remote storage; sửa mode trong container có thể không hiệu lực.

Nếu code dùng bind mount để phát triển, một số editor save bằng **atomic rename** có thể làm container gắn single-file mount tiếp tục nhìn thấy inode cũ. Đây không phải volume mất dữ liệu; phải kiểm tra source/target và lifecycle mount, rồi recreate service nếu cần theo kế hoạch.

## 8. Khi dữ liệu PostgreSQL hoặc Redis có vẻ “biến mất”

Với database thật, không nên dừng ở việc `ls` thấy thư mục trống. Phải kiểm tra **đường dẫn dữ liệu của ứng dụng**, version image, cơ chế persistence, trạng thái schema và Docker volume thực.

### 8.1. PostgreSQL: chọn đúng `PGDATA` và image major version

Ví dụ PostgreSQL Official Image **tag 16**:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: app
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data

volumes:
  pg_data:

secrets:
  db_password:
    file: ./secrets/db-password.txt
```

Đây là **mẫu cấu hình**, cần tạo secret file thực theo chính sách của môi trường trước khi chạy. Với tag PostgreSQL 16, `/var/lib/postgresql/data` là đường dẫn dữ liệu mặc định thường dùng. **Không suy luận rằng mọi major version image PostgreSQL có cùng layout `PGDATA`**; kiểm tra tài liệu của tag đang chạy trước khi đổi mount.

Khi project start lên với database trống, điều tra theo thứ tự:

1. Xác nhận Docker context, project name và top-level `volumes.pg_data` có giống lượt chạy trước.
2. Xác nhận `Destination` mount từ `docker inspect .Mounts` trùng thư mục `PGDATA` **thực tế**.
3. Kiểm tra `docker compose logs --tail=100 db`: có log khởi tạo cluster mới (`initdb`) hay log mở cluster cũ?
4. Dùng client SQL có xác thực phù hợp để kiểm tra **đúng database/schema**, không chỉ nhìn filesystem. Có thể ứng dụng đang kết nối một DB name khác trên cùng cluster.
5. Xem có đổi image major version, `PGDATA`, `user`, volume driver hoặc mount target hay không.
6. Nếu nghi startup đã init cluster mới trên volume khác, **không chép đè hoặc xóa cluster cũ**; xác định volume cũ và lập phương án backup/restore/upgrade nhất quán.

**Điểm cần nhớ:** Các script trong `/docker-entrypoint-initdb.d` của official PostgreSQL image chỉ chạy khi data directory **chưa được khởi tạo**. Đổi một file `init.sql` rồi gọi `docker compose restart db` không phải migration. Ngược lại, thấy entrypoint thực thi init scripts lần nữa là tín hiệu cần kiểm tra **có phải đang gắn một data directory mới/trống hay không**.

### 8.2. PostgreSQL: permission denied có thể do owner và thư mục dữ liệu

Nếu log PostgreSQL báo không thể tạo/đọc `PG_VERSION`, tạo WAL hoặc mở data directory:

- Kiểm tra `HostConfig.User`/entrypoint: image official có thể khởi động ban đầu với root rồi drop privileges sang user `postgres`; đừng giả định PID 1 UID phản ánh toàn bộ thời gian runtime.
- Kiểm tra quyền của chính `PGDATA`, các thư mục cha và mount metadata.
- Nếu dùng bind mount vào thư mục host do root hoặc user khác sở hữu, cần điều phối owner/mode theo UID/GID của process PostgreSQL **và user namespace thực tế**.
- Nếu mount `read_only: true`, PostgreSQL không thể ghi WAL/data; cần mount writable đúng thiết kế.
- Nếu Docker Desktop/remote driver hoặc SELinux có policy riêng, không tự `chown -R` khi chưa backup và xác định mapping.

**Không tự sửa data directory bằng `chmod -R 777`, `rm -rf`, `chown -R` hoặc copy file cluster giữa máy trong lúc PostgreSQL đang chạy**. Database cần phương án backup/snapshot/restore nhất quán, và filesystem permission là một phần của an toàn dữ liệu.

### 8.3. Redis: mount đúng `dir` chưa đủ bảo đảm persistence

Ví dụ:

```yaml
services:
  cache:
    image: redis:7-alpine
    command:
      - redis-server
      - --appendonly
      - "yes"
      - --dir
      - /data
    volumes:
      - redis_data:/data

volumes:
  redis_data:
```

Với cấu hình này, Redis AOF được bật và dữ liệu persistence dùng thư mục `/data` theo tham số nêu rõ. Nhưng nếu Redis chạy:

```text
redis-server --save "" --appendonly no
```

thì bạn đã **tắt RDB snapshot và AOF persistence**; Redis có thể chấp nhận `SET`, trả `GET` trong RAM, nhưng không có gì bảo đảm key tồn tại sau restart/recreate, dù volume `/data` được gắn đúng.

Điều tra:

```bash
docker compose exec -T cache redis-cli PING
docker compose exec -T cache redis-cli CONFIG GET dir
docker compose exec -T cache redis-cli CONFIG GET appendonly
docker compose exec -T cache redis-cli CONFIG GET save
docker compose logs --tail=100 cache
```

`CONFIG GET` có thể bị hạn chế quyền bởi Redis ACL trong môi trường thật. `PING` thành công **không chứng minh persistence**. Cần xem lỗi ghi RDB/AOF, trạng thái persistence thích hợp và kiểm tra sau restart/recreate trên bản dữ liệu thử nghiệm.

**Không đổi `appendonly`, `save` hoặc data directory của Redis production mà chưa đánh giá format, recovery, disk, backup và sự nhất quán.**

### 8.4. Một lưu ý về hai container cùng volume

Docker cho phép mount một volume vào nhiều containers, nhưng điều đó **không** có nghĩa nhiều tiến trình database độc lập có thể ghi cùng data directory một cách an toàn.

- Hai ứng dụng chỉ đọc chung assets có thể có nhu cầu chia sẻ volume hợp lý.
- Hai PostgreSQL instances độc lập cùng ghi một data directory là thiết kế **nguy hiểm**.
- Hai writers tạo file trùng tên có thể race/lost updates nếu ứng dụng không có khóa/quy trình đồng bộ.
- Nếu service dùng `--scale`, mỗi replica có thể nhận cùng named volume; cần xác minh model dữ liệu trước khi scale.

Lỗi dữ liệu “lúc thấy lúc không” đôi khi là **race/replication/consistency** của ứng dụng, không phải Docker mount biến mất.

## 9. Kiểm tra disk, inodes, quota và trạng thái filesystem

Không phải mọi lỗi tạo file đều là `EACCES`. Một container có quyền ghi đúng vẫn có thể thất bại nếu storage hết chỗ.

### 9.1. `ENOSPC` khác `EACCES`

| Error | Điều thường xảy ra | Cần kiểm tra |
| --- | --- | --- |
| `EACCES` | User/group/ACL/SELinux từ chối truy cập. | UID/GID, mode/ACL/label. |
| `EROFS` | Mount/filesystem đang read-only. | Mount `RW`, rootfs policy, tình trạng remount do lỗi I/O. |
| `ENOSPC` | Không còn block hoặc inode phù hợp. | `df -h`, `df -i` ở filesystem đích; Docker VM/host disk. |
| `EDQUOT` | Vượt quota filesystem/user/project. | Storage driver/quota/user, không phải chmod. |
| `EIO` | Lỗi I/O storage. | Host/daemon/volume driver/kernel logs và backup. |

Trên container Linux có lệnh tương ứng:

```bash
docker compose exec -T app sh -c '
  df -h /data
  df -i /data
'
```

Các image tối giản có thể thiếu `df` hoặc không cung cấp thống kê inode đầy đủ. Với bind mounts, filesystem có thể là host NFS/CIFS/SMB. Với Docker Desktop, Docker VM disk image có thể đầy dù hệ điều hành host báo còn dung lượng ở một volume khác.

### 9.2. Không dùng `docker system df` làm báo cáo dung lượng riêng một volume

```bash
docker system df
docker system df -v
docker compose volumes
```

- `docker system df -v` báo dung lượng Docker-managed assets của **toàn daemon**, không phải tất cả dữ liệu riêng của project.
- Image layers có thể được chia sẻ giữa nhiều containers/projects.
- Bind mount nằm ở host source path; không mặc định được tính như Docker-managed named volume.
- Database WAL, AOF, logs, bind mount files và tmpfs có lifecycle/quota khác nhau.

`docker volume inspect` cho metadata như volume name, driver, labels và mountpoint; không tự thống kê số file/dung lượng logic. Dung lượng phải được đo qua filesystem/driver phù hợp, có quyền và tránh thao tác có thể gây tải I/O quá lớn trên production.

### 9.3. Read-only sau lỗi filesystem

Một số filesystem có thể bị remount **read-only** khi gặp lỗi I/O hoặc policy của host. Khi đó file permission trước đây hợp lệ vẫn không giúp process ghi được. Trong môi trường được phép, kiểm tra host/kernel log và mount state theo quy trình vận hành.

**Không cố ép remount writeable hay tiếp tục ghi lên storage đang lỗi** nếu chưa đánh giá nguy cơ mất dữ liệu. Ưu tiên backup, cô lập lỗi và làm việc với quản trị host/storage.

## 10. Runbook khắc phục an toàn cho môi trường đang có dữ liệu

Mục tiêu không chỉ là làm lệnh `touch` thành công, mà là **khôi phục ứng dụng sử dụng đúng dữ liệu, đúng quyền và không làm mất dữ liệu cũ**.

### Giai đoạn A — Giữ hiện trạng và thu thập bằng chứng

1. Ghi Docker context, project, Compose files/profiles và thời điểm lỗi.
2. Xác định service, container ID, image digest/tag, UID/GID và mount metadata.
3. Chụp `docker compose ps -a`, `logs --tail` có redaction và `config` liên quan (cẩn thận biến môi trường nhạy cảm).
4. Liệt kê logical/physical volumes và đọc `docker volume inspect`.
5. Xem app path/DB name/Redis `dir` và content tại target chỉ theo cách **read-only**.
6. Xác định dữ liệu nào thực sự còn trong old volume, bind source hoặc writable layer.

**Đừng xóa/recreate container cũ trước khi đã quyết định cần thu hồi dữ liệu trong writable layer hay không.** Đừng đổi Docker context giữa các bước rồi suy luận có cùng nguồn.

### Giai đoạn B — Bảo vệ dữ liệu trước khi sửa

Nếu cần đổi mount target, owner, data directory hoặc image version:

- Xác định kiểu dữ liệu và yêu cầu consistency.
- Với PostgreSQL, ưu tiên logical/physical backup hợp lệ (`pg_dump`/`pg_basebackup` hoặc snapshot đã được phối hợp với DB), không mặc định `tar` data directory của database **đang hoạt động** rồi coi đó là backup nhất quán.
- Với Redis, đánh giá RDB/AOF, lệnh tạo snapshot và cơ chế backup theo policy, không sao chép nóng thư mục AOF bất kỳ mà không bảo đảm consistency.
- Với file uploads/assets, lập bản sao có ACL, owner và metadata theo yêu cầu; cân nhắc dừng writer trong thời gian copy.
- Thử restore trên môi trường tách biệt trước khi thay production.
- Nếu volume đang chứa dữ liệu của nhiều services, phối hợp owner để tránh ảnh hưởng chéo.

Một lệnh sao chép có thể hữu ích **trước khi container cũ bị xóa**, ví dụ dạng minh họa:

```bash
docker cp <CONTAINER_ID>:/app/uploads ./recovery/uploads
```

**Cẩn trọng:** câu trên chỉ đúng nếu target thực sự còn dữ liệu tại path và đích `./recovery` đủ dung lượng/quyền, và không bảo đảm tính nhất quán của database đang ghi. `<CONTAINER_ID>` là placeholder, không nhập nguyên dấu `< >`; tuyệt đối tránh xuất dữ liệu nhạy cảm vào thư mục không được bảo vệ.

### Giai đoạn C — Chọn sửa lỗi nhỏ nhất

| Nguyên nhân đã xác minh | Sửa theo hướng | Không làm |
| --- | --- | --- |
| App ghi sai path | Đổi cấu hình app hoặc target mount cho khớp. | Đổi mount khi chưa sao lưu writable layer cũ. |
| Nhầm Compose project/volume | Chọn lại đúng context/project/volume, hoặc migration có kiểm soát. | Xóa volume “rỗng” vì tưởng cái cũ đã mất. |
| Bind source sai/không tồn tại | Tạo đúng file/dir nguồn, dùng long syntax `create_host_path: false`. | Để short syntax tự tạo directory sai kiểu. |
| App UID không sở hữu path cần ghi | Provision thư mục app với owner/mode tối thiểu đúng mapping. | `chmod -R 777` hoặc `chown -R` toàn volume khi chưa backup. |
| Read-only mount nhưng app cần write | Đổi đúng mount policy và recreate sau review, hoặc dùng writable data path riêng. | Cấp `privileged: true` để “vượt quyền”. |
| SELinux deny | Kiểm tra audit/labels, dùng relabel/policy đúng host path sau review. | `:Z` lên host system/shared data không kiểm soát. |
| Rootless/userns mapping | Dựa trên mapping thật và volume driver, chuẩn bị quyền đúng backend. | Đoán host UID bằng UID trong container. |
| Disk/inode/quota đầy | Xác định dung lượng và ownership, mở rộng hoặc cleanup đã được phê duyệt. | `docker system prune --volumes` bừa bãi. |
| DB init trên volume mới | Xác định old cluster, backup/restore/upgrade theo DB. | Copy đè file DB sống hoặc reset volume. |
| Redis không bật persistence | Thiết kế/áp dụng persistence + backup theo Redis. | Kết luận Docker volume mất data chỉ từ `GET` sau restart. |

### Giai đoạn D — Kiểm chứng và rollback

Sau sửa:

1. `docker compose config --quiet` với đúng bộ `-f`/`-p`/context.
2. `docker compose up -d` để áp dụng cấu hình; nếu thay mount cần container recreate.
3. Kiểm tra `docker inspect .Mounts` và `ReadOnlyRootfs` trên container **mới**.
4. Kiểm tra user process thực, parent directory ownership/ACL/SELinux.
5. Dùng một phép thử ghi **không phá dữ liệu** vào thư mục được phép; tránh đè file tên thật.
6. Xác minh app-level read-back, DB query hoặc Redis persistence theo thiết kế.
7. Kiểm tra logs, healthcheck và restart loops.
8. Đối chiếu số lượng/độ nguyên vẹn của dữ liệu với backup/kỳ vọng.
9. Ghi lại config change, người phê duyệt, cách rollback và tiêu chí đóng incident.

Nếu thất bại, rollback **cấu hình và quyền có kiểm soát** dựa trên bản sao/backup, không tự tạo lại volume đang chứa dữ liệu quan trọng.

## 11. Những lỗi vận hành dễ làm mất dấu vết

### 11.1. `down -v` không phải lệnh “làm mới container”

Theo Docker Docs, `docker compose down` mặc định dừng/gỡ containers và networks của project, **giữ named volumes**. `docker compose down -v` có thể **xóa named volumes khai báo trong Compose và anonymous volumes gắn với containers**. External volumes không do Compose quản lý nên không bị xóa theo logic external.

Với dữ liệu bền vững:

- `restart`: restart process/container cũ, không thay volume mapping.
- `up --force-recreate`: tạo container mới theo cấu hình, giữ named volumes trừ khi có thao tác xóa/đổi mapping, nhưng **writable layer cũ bị mất khi container cũ bị gỡ**.
- `down` rồi `up`: named volume được giữ nếu cùng tên/project/context; anonymous volume cũ không tự gắn lại như named volume.
- `down -v`: hành động có thể **xóa dữ liệu**, không phải debug vô hại.

### 11.2. `docker volume prune` không biết dữ liệu nào quan trọng

`docker volume prune` là lệnh thu gom volume không còn được container sử dụng theo policy/version/options. Nó **không hiểu** rằng một database volume đang được giữ để restore vào ngày mai. Các tùy chọn như `--all` có thể thay đổi phạm vi volumes bị xóa.

Vì vậy khi đang điều tra “volume rỗng”, lệnh prune có thể phá mất chính nguồn cũ bạn muốn tìm. Chỉ cleanup sau khi xác định **ownership, backup và retention policy**, không sử dụng prune để che lỗi cấu hình.

### 11.3. `docker compose run` và container one-off

Một `docker compose run --rm app` tạo **one-off container**; nó kế thừa cấu hình volumes của service nhưng có vòng đời riêng. Nếu ứng dụng ghi vào writable layer của one-off rồi container bị gỡ bởi `--rm`, file biến mất. Nếu ghi vào named volume được mount, dữ liệu còn theo volume lifecycle.

Khi điều tra, phải biết file được tạo trong container service `up`, một container `run`, hay một container khác trên Docker daemon; không chỉ tìm theo tên service.

### 11.4. Không dùng privileged/root như bước khắc phục đầu tiên

Nếu app chỉ cần ghi một thư mục `/data/uploads`, chạy `privileged: true` hoặc `user: "0:0"` dài hạn để tránh lỗi quyền làm tăng quyền truy cập và có thể che nguyên nhân: mount wrong target, SELinux deny, rootless mapping hoặc storage read-only.

Dùng user không đặc quyền và thư mục đúng owner/mode. Với database image có entrypoint xử lý permission, tìm hiểu cơ chế chính thức của **image đang dùng**; thay `user` có thể khiến startup script không thể điều chỉnh quyền hoặc chạy sai.

## 12. Bảng chẩn đoán tổng hợp

| Triệu chứng | Nguyên nhân hay gặp | Bằng chứng ưu tiên | Hướng xử lý |
| --- | --- | --- | --- |
| Sau recreate file trong `/tmp` biến mất | File nằm writable layer, không có mount. | `inspect .Mounts` không có target `/tmp`. | Dùng named volume/bind đúng path nếu cần persistence. |
| `/data` trống dù container image có file | Bind mount che image contents. | `Mounts[].Type=bind`, host source rỗng. | Kiểm tra đúng source; không mount đè image assets cần dùng. |
| Volume mới không copy file từ image | `volume.nocopy: true` hoặc image target vốn rỗng. | Resolved config và nội dung image. | Dùng copy-up/migration phù hợp, không xóa data tùy tiện. |
| Image mới có config/assets nhưng volume vẫn giữ bản cũ | Nonempty volume che files từ image mới. | Volume có data cũ, mount target trùng image path. | Migration/update có backup, tách user data khỏi image assets. |
| Data “mất” sau đổi `-p` | Compose tạo project-scoped volume khác. | `docker compose volumes` và Docker context/project name. | Trở lại project cũ hoặc migrate data có kiểm soát. |
| Data “mất” sau đổi Docker context | CLI đang nhìn daemon khác. | `docker context show` và `docker volume ls`. | Chọn đúng daemon, không tạo/xóa dữ liệu nhầm. |
| Data không còn sau `down`/`up` với `- /data` | Anonymous volume cũ không được tự gắn lại. | `Mounts[].Name` cũ, list volumes. | Xác định old volume, chuyển sang named volume trước. |
| Host `./data` rỗng dù app có data | App dùng named volume hoặc ghi path khác. | `Mounts Type/Source/Destination`. | Dùng đúng loại mount, kiểm tra app write path. |
| App báo `Permission denied`, RW=true | UID/GID/ACL/SELinux/parent permissions từ chối. | `id`, `ls -ldn`, ACL/labels. | Sửa quyền nhỏ nhất theo user mapping thực. |
| App báo `Read-only file system` | Mount/rootfs read-only hoặc filesystem bị remount RO. | `Mounts[].RW`, `ReadonlyRootfs`, host logs. | Chọn writable target hoặc sửa root cause storage. |
| App chạy root vẫn bị EACCES trên bind | Rootless/userns, ACL/SELinux/remote storage policy. | Docker security info, host mapping, audit logs. | Sửa mapping/host policy theo backend, không privileged bừa. |
| App ghi sai file vì thiếu source config | Short syntax tạo **directory** ở path tên `.conf`. | `ls -ld` source trên host, `docker inspect` lỗi mount. | Tạo đúng file, dùng `create_host_path: false`. |
| App báo `ENOSPC` | Hết disk/inodes tại filesystem, VM disk hoặc quota. | `df -h`, `df -i`, storage driver metrics. | Dọn/expand theo policy; không chmod. |
| PostgreSQL start với cluster mới | Sai `PGDATA`/mount/project hoặc volume mới. | DB logs initdb, mount target, actual PGDATA. | Tìm old volume, backup/restore/upgrade. |
| PostgreSQL `Permission denied` tạo WAL | PGDATA owner/permissions/read-only/SELinux. | Logs, UID postgres, mount target, ACL. | Theo quy trình image và DB backup, không `chown -R` tùy tiện. |
| Redis `SET` thành công nhưng restart mất key | RDB/AOF không bật hoặc chưa ghi bền vững. | `CONFIG GET save/appendonly/dir`, logs. | Thiết kế persistence, verify sau restart. |
| Hai replicas ghi cùng directory bị hỏng data | Không có concurrency protocol, scale stateful sai. | Mounts cùng source, app/database logs. | Cô lập writes hoặc dùng replication/locking đúng loại DB. |
| Docker Desktop ghi được nhưng Linux CI bị EACCES | Host/VM filesharing, UID/GID, SELinux/mount khác. | So sánh backend, process UID, host dir perms. | Provision quyền portable, không hardcode host UID. |
| Chạy `config --quiet` thành công nhưng app vẫn lỗi | Static model validation không chứng minh runtime/permissions. | `docker inspect`, `exec`, logs, app-level check. | Tiếp tục điều tra runtime, không dừng ở syntax. |
| `docker system df` có dung lượng lớn nhưng không thấy trong project | Daemon-wide images/volumes/build cache/logs. | `docker system df -v`, ownership/labels. | Tách project resources, không dọn đại trà. |

## 13. Tình huống thực tế: suy luận từ bằng chứng

### 13.1. Case A — Ảnh upload biến mất sau deploy

**Bối cảnh:** service `api` nhận upload vào `/srv/app/uploads`. Compose khai báo `uploads:/data`. Sau build image mới và `up -d`, file không còn.

**Giả thuyết đúng:** file có thể đã được ghi trong writable layer tại `/srv/app/uploads`, không nằm trong mount `/data`. Recreate container xóa layer cũ.

**Cách điều tra:** đọc app config/write path, `docker inspect .Mounts` của container hiện có và còn lưu bằng chứng của container cũ hay không.

**Sửa:** backup uploads từ container cũ nếu còn, rồi đổi write path hoặc mount target. Kiểm thử một file upload giả, recreate, xác minh lại. Đừng xóa volume `uploads` vì đó không phải nguồn gây mất file.

### 13.2. Case B — PostgreSQL “trống” sau đổi branch

**Bối cảnh:** developer từng dùng `docker compose -p app-v1 up`, sang branch khác chạy `docker compose -p app-v2 up` và chỉ thấy database mới.

**Giả thuyết:** hai project names tạo named volumes khác nhau, ví dụ `app-v1_pg_data` và `app-v2_pg_data`. Volume cũ **có thể vẫn còn**.

**Cách điều tra:** `docker context show`, `docker compose -p app-v1 volumes`, `docker compose -p app-v2 volumes` và `docker volume ls`; kiểm tra Docker logs của DB mới có initdb.

**Sửa:** chọn đúng project hoặc plan chuyển/restore database. Không đổi volume name trỏ tới cluster cũ nếu đang chạy đồng thời hoặc chưa đánh giá version/schema.

### 13.3. Case C — Non-root app không thể ghi named volume

**Bối cảnh:** service dùng `user: "10001:10001"`, mount `cache_data:/var/cache/app`, log `EACCES` khi tạo file.

**Giả thuyết:** thư mục root của volume thuộc root với mode không cho UID10001 ghi. `RW=true` chỉ cho biết mount được phép ghi ở mức mount, không phải Linux process được quyền.

**Cách điều tra:** `id` của process, `ls -ldn` trên mount và parent dirs, inspect mount. Kiểm tra rootless/SELinux nếu mode phù hợp nhưng vẫn denied.

**Sửa:** provision một thư mục `/var/cache/app/runtime` có owner và mode phù hợp trong volume, đặt app dùng đúng path; kiểm tra lại bằng non-root. Không chạy container với `privileged`.

### 13.4. Case D — Nginx thấy thư mục static trống

**Bối cảnh:** image đã chứa `/usr/share/nginx/html/index.html`; Compose lại bind `./site:/usr/share/nginx/html` với `./site` rỗng.

**Giả thuyết:** bind mount che file static của image.

**Cách điều tra:** đọc `Mounts[].Type=bind`/`Source` và directory host, kiểm tra image từ container **không có bind** trên môi trường thử nếu cần.

**Sửa:** đưa đúng static assets vào `./site`, hoặc bỏ bind mount nếu muốn dùng assets từ image. Không xóa thư mục host vì nghĩ Docker “cache sai” khi chưa biết nguồn dữ liệu.

### 13.5. Case E — Redis còn volume nhưng không lưu key

**Bối cảnh:** Redis có named volume `redis_data:/data` nhưng command chạy `--save "" --appendonly no`. Sau recreate, key biến mất.

**Giả thuyết:** Redis chỉ giữ dữ liệu trong RAM; volume tồn tại nhưng Redis không cấu hình ghi RDB/AOF.

**Cách điều tra:** xem `CONFIG GET save`, `appendonly`, `dir`, logs, kiểm tra target mount.

**Sửa:** chọn persistence phù hợp với RPO/RTO, kiểm thử backup/restore và load, không coi `volumes` tự khiến mọi ứng dụng tự ghi disk.

## 14. Bài tập tự đánh giá

### Câu 1 — Vì sao không thấy file trong thư mục host?

Compose có:

```yaml
volumes:
  - uploads:/data

volumes:
  uploads:
```

Bạn kiểm tra `./uploads` trên host và thấy trống.

**Đáp án:** Đây là **named volume** tên logic `uploads`, không phải bind mount thư mục `./uploads`. Kiểm tra `docker compose volumes` và `docker inspect .Mounts` để biết volume thực tế nằm ở đâu. Nếu muốn host folder, dùng source dạng `./uploads` có kiểm soát.

### Câu 2 — Recreate container và mất file

Ứng dụng ghi `/app/cache/state.json`. Compose chỉ mount `app_data:/data`. Sau `up --force-recreate`, file biến mất.

**Đáp án:** File nằm ngoài `/data`, có thể ở writable layer của container cũ. Recreate thay layer, nên file không còn trong container mới. Cần backup nếu container cũ còn, sau đó sửa path ứng dụng hoặc target mount; không xóa volume `app_data`.

### Câu 3 — Named volume rỗng có luôn rỗng không?

Image có sẵn `/app/static/index.html`. Mount một named volume hoàn toàn mới vào `/app/static`.

**Đáp án:** Mặc định Docker **có thể sao chép nội dung sẵn có trong image vào empty volume** lúc mount. Với bind mount, không có copy-up như vậy. Nếu `volume.nocopy: true`, hoặc image target không có file, volume có thể rỗng. Nonempty volume che nội dung image.

### Câu 4 — Vì sao image mới không làm volume có file mới?

Image v2 thêm `new.html` dưới `/app/static`, nhưng mounted named volume có các file cũ của v1.

**Đáp án:** Docker không tự đồng bộ image với **nonempty volume**. Mount che nội dung image; cần migration/sync có backup và phân định image assets với user data, không xóa volume tùy tiện.

### Câu 5 — `RW=true` nhưng non-root ghi thất bại

`docker inspect` cho `RW=true` trên `/data`; app chạy `uid=10001`, target có `drwxr-xr-x root root`.

**Đáp án:** `RW=true` chỉ cho phép ghi ở mức mount. UID10001 không phải owner/group có write permission trên directory, nên không thể tạo file. Chuẩn bị đúng owner/mode cho thư mục ứng dụng; kiểm tra user namespaces nếu cần. Không dùng `chmod 777` làm mặc định.

### Câu 6 — Root vẫn bị `Read-only file system`

Service chạy `user: "0:0"`, mount data có `read_only: true`. App không ghi được.

**Đáp án:** Read-only mount tạo `EROFS` độc lập với Linux owner. Cần sửa cấu hình mount/writable target đúng chính sách và recreate; không thể giải quyết bằng `chown`.

### Câu 7 — Lệnh `down` nào có thể làm mất database?

Bạn muốn dừng stack PostgreSQL rồi chạy lại giữ named volume.

**Đáp án:** `docker compose down` mặc định giữ named volume; `docker compose down -v` **có thể xóa** named volumes của project và anonymous volumes gắn với containers. Dùng cùng context/project/volume và tuyệt đối không dùng `-v` nếu dữ liệu cần giữ.

### Câu 8 — Database trống sau đổi project name

Lần trước chạy `-p shop-dev`, lần này chạy `-p shop-test`; PostgreSQL tạo database mới.

**Đáp án:** Project-scoped volumes thường có tên khác nhau, ví dụ `shop-dev_pg_data` và `shop-test_pg_data`. Database cũ có thể vẫn tồn tại. Điều tra `docker volume ls`/`docker compose volumes` đúng project và context; không chạy prune.

### Câu 9 — File `.conf` trở thành thư mục

Bạn mount `./config/app.conf:/etc/app/app.conf` bằng short syntax, nhưng host source `app.conf` chưa tồn tại.

**Đáp án:** Short syntax có thể tự tạo một **directory** tên `app.conf`, gây lỗi file-to-file mount hoặc ứng dụng đọc sai. Tạo file thật trước và dùng long syntax `bind.create_host_path: false` để fail-fast.

### Câu 10 — Chọn lỗi để kiểm tra

Log chứa `No space left on device` trong khi UID/GID/mode đều đúng.

**Đáp án:** Ưu tiên kiểm tra disk blocks, inodes, quota và Docker VM/host filesystem tại mount target; không `chmod`. Chỉ cleanup data đã được xác nhận ownership và có backup.

### Câu 11 — Redis có volume nhưng mất dữ liệu

Redis chạy `--save "" --appendonly no` và volume `redis_data:/data`, sau recreate key không còn.

**Đáp án:** Redis không bật cơ chế lưu RDB/AOF, nên key có thể chỉ tồn tại trong RAM. Volume đúng không đủ: cần app tự ghi dữ liệu vào mount theo cơ chế persistence phù hợp.

### Câu 12 — SELinux và user namespace

Trên Linux host SELinux enforcing, app có đúng UID/GID và mode nhưng `EACCES`. Một hệ khác chạy rootless Docker cũng có lỗi tương tự.

**Đáp án:** Điều tra **security label** và `userns/rootless UID mapping` trước khi đổi owner. Với SELinux, xem audit/labels và chính sách `:z`/`:Z` nếu phù hợp; với userns, UID trong container không nhất thiết là host UID. Không áp dụng một `chown -R` chung cho mọi host.

### Câu 13 — Chọn giải pháp đúng cho API upload

API cần ghi `/srv/app/uploads`, image có file static trong `/srv/app/static`. Developer định mount cùng một empty bind directory lên `/srv/app` để “cho app ghi được”.

**Đáp án:** Mount đè `/srv/app` sẽ che code/static files của image, có thể khiến ứng dụng không khởi động. Chỉ mount đúng thư mục writable `/srv/app/uploads` và chuẩn bị quyền riêng; tránh mount phủ cả codebase khi không cần.

### Câu 14 — Kiểm tra sau khi sửa

Sau khi đổi Compose YAML từ `read_only: true` thành `false`, bạn gọi `docker compose restart api` rồi thấy mount vẫn `RW=false`.

**Đáp án:** `restart` khởi động lại container hiện có và không bảo đảm áp dụng thay đổi cấu hình mount. Dùng `docker compose up -d` để Compose recreate khi phát hiện cấu hình đổi hoặc recreate có chủ đích trên môi trường phù hợp, rồi kiểm tra `docker inspect .Mounts` của container mới.

### Câu 15 — Một named volume được nhiều database replicas dùng chung

Bạn scale `db` lên ba container, cả ba mount `pg_data:/var/lib/postgresql/data` để “tăng hiệu năng”.

**Đáp án:** Cách này có thể phá tính nhất quán database. Named volume có thể được mount ở nhiều containers nhưng **không** cung cấp cơ chế multi-writer an toàn cho PostgreSQL. Cần kiến trúc replication/leader và dữ liệu riêng đúng theo database, không scale stateful bằng cách đơn thuần tăng replicas.

### Checklist hoàn thành bài

- Tôi biết file nằm trong **named, anonymous, bind, tmpfs** hay writable layer.
- Tôi xác nhận Docker context, project name và các file Compose trước khi kiểm tra dữ liệu.
- Tôi hiểu mount có thể **che file trong image**, và empty named volume có copy-up mặc định trong điều kiện phù hợp.
- Tôi biết dùng `docker compose config`, `ps`, `logs`, `volumes`, `docker volume inspect` và `docker inspect .Mounts`.
- Tôi xác định chính xác app đang viết **đường dẫn nào**, không đoán theo tên volume.
- Tôi phân biệt `RW=true` với quyền **UID/GID, groups, mode, ACL, SELinux** của process.
- Tôi nhận ra `read_only` của mount khác `read_only` của root filesystem.
- Tôi biết rootless Docker và `userns-remap` có thể làm UID bên trong khác host.
- Tôi biết xử lý `EACCES`, `EPERM`, `EROFS`, `ENOSPC` và `EDQUOT` theo nguyên nhân khác nhau.
- Tôi đã hiểu lab ba service và cách tạo permission chỉ trên **thư mục con cần ghi**.
- Tôi biết với PostgreSQL/Redis cần kiểm tra **data directory, image tag và persistence của ứng dụng**, không chỉ mount.
- Tôi không chạy `down -v`, `volume prune`, `chmod 777`, `chown -R` tùy tiện.
- Tôi luôn ưu tiên **bằng chứng, backup, kiểm tra lại và rollback** trước mọi thao tác có nguy cơ mất dữ liệu.

## 15. Tài liệu tham khảo

- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) — bind mount che dữ liệu image, read-only, remote daemon host path và autocreate thư mục.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/) — copy-up empty volume, `volume-nocopy`, named/anonymous volume và persistence.
- [Docker Docs — Compose container specification: volumes](https://docs.docker.com/reference/compose-file/container-spec/#volumes) — short/long syntax, `read_only`, `bind.create_host_path`, `bind.selinux`, `volume.nocopy` và `subpath`.
- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/) — top-level names, `external`, labels và volume scope.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — mô hình đã resolve khi dùng `-f`, project/env inputs.
- [Docker Docs — docker compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/) — trạng thái container theo project.
- [Docker Docs — docker compose logs](https://docs.docker.com/reference/cli/docker/compose/logs/) — logs theo service/replica để tìm đường dẫn và errno.
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/) — runtime `Mounts`, `HostConfig` và trạng thái.
- [Docker Docs — docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/) — volume metadata, driver, labels, mountpoint.
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/) — khác nhau giữa `down`, `down -v` và external volumes.
- [Docker Docs — Pruning unused objects](https://docs.docker.com/engine/manage-resources/pruning/) — rủi ro của lệnh `volume prune` và phạm vi cleanup.
- [Docker Docs — User namespace remapping](https://docs.docker.com/engine/security/userns-remap/) — UID/GID ánh xạ và permission của host mounts.
- [Docker Docs — Rootless UID/GID mapping](https://docs.docker.com/engine/security/rootless/uid-gid-mapping/) — mapping trong rootless vs `userns-remap`.
- [Docker Docs — Storage drivers and filesystem](https://docs.docker.com/engine/storage/drivers/) — writable layer, image layers và storage backends.
- [Docker Docs — PostgreSQL guide](https://docs.docker.com/guides/postgresql/) và [PostgreSQL Docker Official Image](https://hub.docker.com/_/postgres) — PGDATA, init scripts và named volume đúng đường dẫn image.
- [Redis — Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) — RDB/AOF, restore và giới hạn của chỉ lưu dữ liệu trong RAM.
- [Docker Docs — Docker Desktop File Sharing](https://docs.docker.com/desktop/settings-and-maintenance/settings/) — chia sẻ host filesystem vào Linux VM/backend và cấu hình Desktop.
