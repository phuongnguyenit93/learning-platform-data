# Lỗi permission denied khi chạy hoặc ghi dữ liệu

## Mục tiêu và bối cảnh

Trong chương **Sự cố và chẩn đoán** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, người học vận dụng kiến thức Docker Engine, image, container, network, volumes, Dockerfile, BuildKit và Docker Compose để xử lý các lỗi xuất hiện khi triển khai và vận hành ứng dụng. Một triệu chứng rất phổ biến là **`permission denied`**. Tuy nhiên, thông điệp này **không tự chỉ ra nguyên nhân**:

- Docker CLI không kết nối được Docker daemon vì Unix socket không cho phép.
- Docker Engine tạo container nhưng process không chạy được `ENTRYPOINT`, script hoặc binary.
- Process đã chạy nhưng `open`, `mkdir`, `rename`, `chmod`, `chown`, bind port hay truy cập một resource bị hệ điều hành từ chối.
- Directory trong image có ownership đúng nhưng bị **bind mount hoặc volume che khuất**.
- Root filesystem bị đặt **read-only**, tmpfs hết quota, một secret mount không cho ghi, hoặc SELinux/AppArmor/seccomp/user namespace thay đổi quyền thực tế.
- Docker client chạy trên máy khác với Docker daemon; người vận hành đang kiểm tra quyền của **sai host path**.

**Một câu lỗi có thể xuất hiện ở nhiều tầng**, nên phản xạ đầu tiên phải là xác định **ai thực hiện thao tác, thao tác nào, trên tài nguyên nào và cơ chế nào từ chối**. Đổi `user: root`, cấp `--privileged`, `chmod -R 777` hoặc tắt SELinux chỉ để hết báo lỗi có thể tạo lỗ hổng lớn hơn lỗi ban đầu.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **`EACCES` (permission denied), `EPERM` (operation not permitted), `EROFS` (read-only file system), `ENOENT` (no such file), `ENOEXEC` (exec format error)** và những biểu hiện tương ứng trong Docker.
2. Sử dụng `docker context show`, `docker version`, `docker compose ps/logs/config`, `docker inspect` và các lệnh chẩn đoán chỉ đọc bên trong container để tìm **tầng lỗi**.
3. Xác định **UID/GID, group membership, file mode, execute bit, ACL, mount type, read-only flag và user namespace mapping**.
4. Khắc phục đúng lớp lỗi khi Docker CLI bị từ chối kết nối **Docker socket** mà không mở quyền daemon bừa bãi.
5. Chẩn đoán `exec ... permission denied` do file không có execute bit, parent directories, shebang/interpreter, CRLF, script entrypoint và `noexec` mounts.
6. Phân biệt lỗi ghi vào **container writable layer**, **named volume**, **bind mount**, **tmpfs**, **secret/config mount**.
7. Hiểu giới hạn `COPY --chown`, `COPY --chmod`, Dockerfile `USER`, Compose `user:`, `group_add`, `read_only: true` và BuildKit cache mounts.
8. Nhận biết tác động của **SELinux/AppArmor/seccomp**, Docker rootless, `userns-remap`, NFS root-squash, Docker Desktop và Windows ACL.
9. Thực hành tái hiện và sửa **lỗi giả lập, không có dữ liệu thật** bằng quyền tối thiểu, không cần chạy privileged container.
10. Xây quy trình kiểm thử, rollback, bảo vệ dữ liệu và quản lý sự cố để lỗi quyền không tái phát sau khi recreate/deploy.

> **Thông điệp xuyên suốt:** `permission denied` là một **kết quả của việc kiểm tra quyền tại một tầng nhất định**, không phải tên của một nguyên nhân duy nhất. Xác định đúng **đường đi của request và filesystem object** rồi mới sửa đúng quyền với phạm vi nhỏ nhất.

## 1. Bắt đầu bằng việc phân loại lỗi

### 1.1. Bốn câu hỏi giúp khoanh vùng nhanh

1. **Ai báo lỗi?** Docker CLI, Docker daemon, OCI runtime, shell/entrypoint, ứng dụng, database, BuildKit hay kernel?
2. **Lỗi xuất hiện lúc nào?** `docker build`, `docker compose up`, `docker run`, `docker exec`, lúc ứng dụng ghi file, lúc bind port, hay khi một cron/job chạy?
3. **Lệnh/tài nguyên nào bị từ chối?** Unix socket, executable path, bind source, volume destination, network port, process capability, device?
4. **Chạy với danh tính nào?** User ở client host, daemon (rootful/rootless), container process UID/GID, supplementary groups, storage owner và security policy?

Không kết luận “Docker không có quyền ghi thư mục” chỉ từ `Permission denied`: có thể lỗi ở **host socket trước khi container được tạo**, hoặc ở **script entrypoint** trước khi ứng dụng chạm tới dữ liệu.

### 1.2. Nhận diện theo thông điệp điển hình

| Thông điệp/hiện tượng | Lớp cần kiểm tra trước | Không nên suy ra |
| --- | --- | --- |
| `permission denied while trying to connect to the Docker daemon socket` | Docker client ↔ Unix socket của daemon | Không phải lỗi DB volume của container |
| `failed to create task ... exec: "...": permission denied` | OCI runtime, executable/file mode, interpreter, mount `noexec` | Không mặc định là Docker daemon đã hỏng |
| `sh: ./start.sh: Permission denied` | Execute bit, path access, parent dir permissions, mount flags | Không chỉ là thiếu `RUN chmod +x` |
| `open /app/data/report.csv: permission denied` | Process UID/GID, file/parent directory, ACL, security policy | Không chứng minh host source nằm ở `/app/data` |
| `mkdir /data/cache: read-only file system` | `read_only`, mount `RW`, volume/secret/config semantics | Không nên chown để sửa lỗi `EROFS` |
| `chown: Operation not permitted` | Ownership, capabilities, userns/rootless, NFS/root-squash, read-only mount | Không có nghĩa `chmod 777` sẽ hợp lệ |
| `exec format error` | Architecture, binary format, shebang/interpreter | Khác `EACCES` về nguyên nhân |
| `no such file or directory` khi chạy script có tồn tại | Interpreter path/shebang CRLF, missing dynamic loader, sai path | Không phải lúc nào script thật sự vắng mặt |
| `bind: permission denied` hoặc `operation not permitted` | Privileged port, capability, network namespace/policy | Không liên quan mặc định đến quyền file volume |
| `no pg_hba.conf entry`/`password authentication failed` | Database/network/authentication policy | Không phải quyền filesystem Docker |

Thông điệp trong bảng là **mẫu thường gặp**, không phải trích xuất từ một môi trường đã chạy. Từng image/OS/kernel/driver có thể trả text khác; lấy **log và context thực tế** làm bằng chứng.

### 1.3. Phân biệt error codes hệ điều hành

| Lỗi | Ý nghĩa gần đúng | Ví dụ minh họa |
| --- | --- | --- |
| `EACCES` | Chủ thể không có quyền truy cập được yêu cầu hoặc không thể đi qua directory | Non-root user mở file mode `0600` của UID khác |
| `EPERM` | Thao tác không được phép dù path có thể tồn tại; thường gắn với privilege/policy | Non-root process `chown` file không được phép |
| `EROFS` | Filesystem/mount chỉ đọc | Ghi vào rootfs khi container `--read-only` |
| `ENOENT` | Không tìm được path/entry trong quá trình giải quyết tên | Script có shebang tới interpreter không tồn tại |
| `ENOEXEC` | Không thực thi được định dạng file | Binary sai kiến trúc hoặc file không có executable format hợp lệ |
| `ENOSPC` | Hết dung lượng hoặc inode/quota ở storage đích | `No space left on device`, không phải ACL |

Lỗi cụ thể có thể khác theo **filesystem, kernel, syscall và runtime**. Mục tiêu là **không dùng một cách sửa permissions cho mọi loại lỗi**.

### 1.4. Sơ đồ quyết định đầu tiên

```mermaid
flowchart TD
    A["Gặp permission denied / cannot execute"] --> B{"Docker CLI có kết nối daemon không?"}
    B -- "Không" --> C["Context/Unix socket/SSH/TLS<br/>và client identity"]
    B -- "Có" --> D{"Container có tạo và<br/>process bắt đầu được không?"}
    D -- "Không" --> E["ENTRYPOINT, executable bit,<br/>shebang, file path, noexec"]
    D -- "Có" --> F{"Lỗi trên file/mount?"}
    F -- "Có" --> G["id, path mode/ACL, Mounts/RW,<br/>SELinux/AppArmor/userns"]
    F -- "Không" --> H["Port/capability/device,<br/>network hoặc application ACL"]
    C --> I["Thu bằng chứng, sửa scope nhỏ,<br/>kiểm lại và rollback nếu cần"]
    E --> I
    G --> I
    H --> I
```

## 2. Quy trình thu thập bằng chứng trước khi sửa

Với một môi trường Docker được phép quan sát, ưu tiên lệnh **chỉ đọc**, bắt đầu từ client và daemon:

```bash
docker context show
docker version
docker compose version
docker compose ps -a
docker compose logs --tail 80
```

Khi biết chính xác container bị lỗi:

```bash
# Thay CONTAINER_NAME_OR_ID bằng tên/ID của container được phép kiểm tra.
docker container inspect CONTAINER_NAME_OR_ID \
  --format 'State={{.State.Status}} ExitCode={{.State.ExitCode}} User={{.Config.User}}'

docker container inspect CONTAINER_NAME_OR_ID \
  --format 'ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'

docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .Mounts}}'

docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .HostConfig.SecurityOpt}}'
```

Các lệnh trên **không tự sửa runtime state**, nhưng output có thể chứa internal paths và metadata. `docker inspect` đầy đủ còn có thể lộ biến môi trường/secret references; khi chia sẻ ticket chỉ cung cấp trường thực sự cần và redaction.

Nếu process đã chạy và image có shell:

```bash
# Chỉ đọc identity và metadata; không chmod/chown trong bước chẩn đoán.
docker exec CONTAINER_NAME_OR_ID id
docker exec CONTAINER_NAME_OR_ID sh -c 'pwd; id; ls -ld / /app /data 2>&1'
```

**Chú ý:** `/app` hay `/data` có thể không tồn tại trong image; lỗi `No such file` ở bước quan sát **không phải bằng chứng permission denied**. Distroless images có thể không có `/bin/sh`, `id`, `ls` hay `stat`; dùng inspect từ host hoặc công cụ debug có quy trình được phê duyệt thay vì cài bừa package vào production container.

### 2.1. Đừng vô tình thay danh tính khi debug

Lệnh `docker exec` thông thường chạy theo user cấu hình trong container, nhưng có thể dùng `-u` để chọn user khác. Nếu chẩn đoán với `-u 0` trong khi app thật chạy UID 10001, một phép `touch` có thể thành công và che mất lỗi. Luôn ghi lại **identity của process thật** và test cùng UID/GID và đường dẫn thực.

Dockerfile `USER`, Compose `user:` và `docker exec --user` tác động ở **những thời điểm/đối tượng khác nhau**. Một lệnh debug chạy root thành công không chứng minh service production non-root có quyền.

### 2.2. Kiểm tra hiệu lực thay vì sửa rồi cầu may

Một vòng chẩn đoán chuẩn:

```text
Quan sát lỗi gốc (timestamp, syscall/path, process identity)
    ↓
Xác định image, Compose model và runtime mount mapping
    ↓
Tái hiện trên test daemon với dữ liệu giả
    ↓
Đề xuất nguyên nhân và sửa một yếu tố quyền tối thiểu
    ↓
Tạo lại process/container theo change plan
    ↓
Kiểm thử write/read hoặc startup + negative security tests
    ↓
Ghi nhận bằng chứng, rollback và cập nhật CI checks
```

Không xóa Docker volume, reset toàn bộ database hay chỉnh ACL host quan trọng **trước** khi xác định lỗi thật sự nằm ở đâu.

## 3. Docker CLI báo permission denied khi kết nối daemon

Một lỗi thường thấy **trước khi container chạy**:

```text
permission denied while trying to connect to the Docker daemon socket
at unix:///var/run/docker.sock
```

Lỗi này liên quan tới **Docker client → Docker Engine API endpoint**, không phải quyền ghi `/data` của container ứng dụng.

### 3.1. Cần biết Docker daemon đang ở đâu

```bash
docker context show
docker context ls
docker version

# Trên Linux host có rootful Docker socket ở vị trí mặc định:
if [ -S /var/run/docker.sock ]; then
  ls -l /var/run/docker.sock
  stat -Lc 'type=%F owner=%U group=%G mode=%a' /var/run/docker.sock
fi

id
id -nG
```

Với Docker Engine rootful trên Linux, Unix socket thường thuộc root và nhóm được phép điều khiển Docker daemon. **Quyền dùng Docker Engine trên host rootful là quyền đặc biệt cao, thường tương đương quyền quản trị host**. Vì vậy `permission denied` ở socket có thể chính là một **security boundary hoạt động đúng**.

Không mặc định mọi daemon ở `/var/run/docker.sock`: rootless Docker thường dùng `$XDG_RUNTIME_DIR/docker.sock`, Docker Desktop có lớp VM/forwarding, remote context có thể dùng SSH/TLS. Biến `DOCKER_HOST` hoặc `DOCKER_CONTEXT` và các CLI flags có thể thay endpoint; xác minh trên đúng môi trường.

### 3.2. Cách xử lý đúng quyền

- Nếu bạn không được phân quyền điều khiển Docker daemon, đề nghị operator cấp **một workflow được quản lý** (CI job/deployer/remote access) thay vì tự đổi quyền socket.
- Nếu một developer được phê duyệt làm Docker operator trên **máy cá nhân**, theo Docker Docs có thể có mô hình nhóm `docker`, nhưng phải hiểu mức đặc quyền và chính sách của máy. Không áp dụng cơ chế đó cho web app/CI runner chạy mã không tin cậy.
- Nếu nhu cầu chỉ build images, cân nhắc rootless builder/BuildKit hoặc runner cô lập thay vì quyền điều khiển rootful production daemon.
- Với remote daemon, sửa đúng SSH identity, TLS client certificate hoặc context qua quy trình quản trị; đừng mở unauthenticated Docker TCP API.
- Với rootless Docker, kiểm tra daemon của đúng user và `$XDG_RUNTIME_DIR` thay vì đòi quyền truy cập rootful socket.

### 3.3. Các “cách sửa” không chấp nhận được

```text
chmod 666 /var/run/docker.sock   # KHÔNG dùng để chữa lỗi quyền
docker run --privileged ...       # KHÔNG dùng chỉ vì client bị từ chối
mount socket vào mọi container   # KHÔNG
mở daemon TCP không xác thực      # KHÔNG
```

Các dòng trên chỉ là **anti-pattern để nhận diện**, không phải bài thực hành. Đặc biệt `:ro` khi bind mount Unix socket vào container **không biến Docker Engine API thành read-only**. Mount flag chỉ liên quan filesystem; tiến trình mở được socket vẫn có thể gửi yêu cầu API thay đổi trạng thái nếu không có authorization phù hợp.

### 3.4. Cần phân biệt socket ACL với daemon health

| Triệu chứng | Hướng xử lý |
| --- | --- |
| Socket tồn tại nhưng user không kết nối được | Kiểm tra Unix owner/group/ACL và chính sách cho phép |
| `Cannot connect to Docker daemon` không nói rõ permission | Daemon đang chạy chưa, context đúng chưa, endpoint có tồn tại không |
| TLS `unknown authority` hoặc hostname mismatch | CA/certificate trust, tên endpoint; **không tắt verify** |
| SSH `Permission denied (publickey)` | SSH user/key/server policy, không liên quan đến container file mode |
| Rootless Docker không có `/var/run/docker.sock` | Kiểm tra `$XDG_RUNTIME_DIR/docker.sock` và rootless context |
| Docker API proxy trả `403 Forbidden` | Policy authorization cấm operation, không phải Unix chmod |

**Tiêu chí kết luận:** Chỉ khi đã xác minh client identity, daemon/context và quyền thao tác hợp lệ, bạn mới có thể chuyển sang điều tra lỗi **bên trong** container.

## 4. Container không khởi động: `exec ... permission denied`

Lỗi xuất hiện ngay khi `docker run`/`docker compose up`:

```text
OCI runtime create failed: ... exec: "/app/start.sh": permission denied
```

Container có thể được **tạo** nhưng process PID 1 không bắt đầu; `docker exec` không giúp debug process đang không chạy. Cần kiểm tra artifact image, file mode, interpreter và mount behavior.

### 4.1. Execute bit và quyền đi qua parent directory

Trên Linux, để thực thi một file script/binary, process cần quyền thực thi theo **file mode/ACL** và quyền **search/execute** trên mỗi parent directory. Ví dụ:

```text
/app/start.sh         -rw-r--r--   (0644)  → thiếu execute bit
/app                 drwx------   (0700)  → non-owner không đi qua được
/app/start.sh         -rwxr-xr-x   (0755)  → có execute bit, nhưng còn cần interpreter, policy
```

`chmod +x` trên script **chỉ giải quyết một lớp vấn đề**: nếu parent `/app` không cho UID ứng dụng đi qua, hoặc mount có `noexec`, lỗi vẫn tồn tại. Nếu process chạy non-root và image được build để thư mục chỉ root truy cập, cần sửa ownership/mode của **đúng files/directories** trong Dockerfile hay artifact.

### 4.2. `ENTRYPOINT` và `CMD`: exec form không tự gọi shell

```dockerfile
# Exec form: container runtime phải thực thi trực tiếp /app/start.sh.
ENTRYPOINT ["/app/start.sh"]
```

Nếu script có mode `0644`, OCI runtime có thể báo permission denied. Nếu file có thể thực thi nhưng thiếu interpreter hợp lệ hoặc line ending không phù hợp, thông điệp có thể là `no such file or directory` hay `exec format error`. Đừng nhầm những lỗi này thành quyền volume.

Ví dụ script hợp lệ cho Linux:

```sh
#!/bin/sh
set -eu
exec /app/server
```

Ở đó `/bin/sh` phải **tồn tại trong image**, và `/app/server` cũng phải là binary tương thích hoặc executable script hợp lệ. Một distroless image không có `/bin/sh` nên không thể dùng shebang shell này nếu chưa chọn đúng runtime/base image.

### 4.3. CRLF, shebang và interpreter không tồn tại

File script được tạo trên Windows có thể chứa CRLF (`\r\n`). Shebang `#!/bin/sh\r` có thể khiến kernel tìm interpreter có `\r` trong tên, gây lỗi **không tìm thấy file** mặc dù script vẫn tồn tại. Những lỗi phổ biến khác:

- `#!/bin/bash` trong Alpine image nhưng image chỉ có `/bin/sh`.
- Binary có sai kiến trúc/ABI so với `--platform`.
- ELF dynamic loader cần thiết không tồn tại.
- Relative `ENTRYPOINT ["./start.sh"]` khi `WORKDIR` không như tác giả giả định.
- Mount `noexec` chặn thực thi kể cả file có executable bit.

**Cách sửa** dựa trên bằng chứng: kiểm tra file bytes/line endings trong source, image platform, Dockerfile `WORKDIR`, interpreter path, effective mounts và modes. Không chuyển tất cả scripts sang root hoặc privileged.

### 4.4. Bind mount có thể che script đã được `chmod` trong image

Dockerfile:

```dockerfile
COPY --chmod=0755 start.sh /app/start.sh
ENTRYPOINT ["/app/start.sh"]
```

Runtime Compose:

```yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - ./src:/app
```

Nếu host `./src/start.sh` có mode `0644` hoặc đường dẫn không tồn tại, bind mount `/app` sẽ **che file `/app/start.sh` từ image**. Dù Dockerfile đã `COPY --chmod=0755`, runtime đang thực thi **file của host bind source**, không phải file image nữa. Một số host filesystems/Windows Desktop không ánh xạ Unix execute bit theo cách Linux native; phải xem runtime behavior thực tế.

**Hướng sửa:** Trong production, tránh bind source tree đè lên entrypoint/binary đã build, hoặc đảm bảo source host có quyền và nội dung đúng; kiểm tra `docker inspect .Mounts`. Không cố thay image permissions khi lỗi đến từ host mount.

### 4.5. Cách debug container chưa thể `exec`

Quan sát bằng Docker API:

```bash
docker compose ps -a
docker compose logs --tail 80

docker container inspect CONTAINER_NAME_OR_ID \
  --format 'Image={{.Config.Image}} User={{.Config.User}}'

docker container inspect CONTAINER_NAME_OR_ID \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'

docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .Mounts}}'
```

Trên **daemon lab**, có thể chạy một phiên debug thay entrypoint bằng shell của image nếu image thật sự có shell và được phép làm vậy:

```bash
# Chỉ mẫu lệnh, thay IMAGE_NAME bằng image hợp lệ của bạn.
docker run --rm --entrypoint /bin/sh IMAGE_NAME \
  -c 'id; ls -ld /app; ls -l /app/start.sh'
```

Phép thử này **không mô phỏng bind mounts của container gốc** nếu không thêm cùng mounts, và thay entrypoint có thể bỏ qua nhiều initialization steps. Không dùng kết quả này để kết luận ngay lỗi trên production đã được sửa. Nếu image không có shell, inspect image contents qua build environment hoặc trusted debug tooling theo quy trình riêng.

### 4.6. `docker exec` có thể lỗi quyền ngay cả khi container đang chạy

```bash
docker exec CONTAINER_NAME_OR_ID /app/admin-tool
```

Nếu `/app/admin-tool` thiếu execute bit, bị policy chặn hoặc không có interpreter, `docker exec` cũng có thể báo permission denied. Điều đó **khác** việc `docker exec` gọi được shell nhưng ứng dụng bên trong không ghi được `/data`. Phân biệt **không khởi chạy được một executable** với **application syscall bị từ chối khi đã chạy**.

## 5. Container đã chạy nhưng không ghi được: UID/GID, mode và ACL

Trên Linux, kernel đánh giá file access dựa vào **process credentials**, thông tin permission của file/directory và security policies tại thời điểm syscall. Docker image username như `appuser` chỉ là ánh xạ thuận tiện; để phân tích kỹ cần biết **numeric UID/GID** thực tế.

### 5.1. Process identity là gì?

```bash
# Trong container có coreutils hoặc BusyBox:
id
id -u
id -g
id -G
```

Thông thường:

- **UID** là user ID của process, ví dụ `10001`.
- **Primary GID** là group ID chính, ví dụ `10001`.
- **Supplementary groups** có thể cho thêm quyền theo group bits/ACL.
- **Capabilities** là các đặc quyền kernel tách khỏi user/group IDs; không đồng nghĩa mọi UID 0 đều có tất cả capabilities trong container.
- **User namespaces** có thể ánh xạ container UID/GID sang các IDs khác trên host.
- **LSM policy** như SELinux/AppArmor có thể từ chối thao tác dù mode bits cho phép.

Không nên chỉ xem cột user trong `docker ps` rồi kết luận. Nếu process app đã khởi chạy, `docker exec id` theo user cấu hình có thể hỗ trợ, nhưng muốn chắc chắn cần quan sát đúng PID/user và supplementary groups của tiến trình thực tế.

### 5.2. Quyền trên file và quyền trên directory khác nhau

Ví dụ:

```text
drwxr-xr-x root root /app
-rw-r--r-- root root /app/config.yaml
drwx------ root root /root
drwxrwx--- 2000 3000 /data
```

Trên Linux:

- **File `r`:** đọc nội dung file khi không bị chính sách khác cấm.
- **File `w`:** sửa nội dung file (còn phụ thuộc flags và filesystem).
- **File `x`:** có thể thực thi theo những điều kiện hệ thống liên quan.
- **Directory `x`:** quyền *traverse/search* để đi qua directory và truy cập entry bằng tên.
- **Directory `r`:** liệt kê entries, khi kết hợp search permission phù hợp.
- **Directory `w` + `x`:** tạo/xóa/đổi tên entries; xóa file còn phụ thuộc sticky bit, mount và policy.

Một file có mode `0666` **không đủ** nếu parent directory không cho process **đi qua**. Tương tự, một file mode `0444` có thể bị xóa bởi owner có quyền `w+x` trên directory chứa nó (trong các điều kiện thường gặp), vì **xóa entry khác việc ghi nội dung file**.

### 5.3. Ví dụ user 10001 ghi vào thư mục root-owned

```text
Container process: UID=10001, GID=10001
Directory /app/data: owner=0, group=0, mode=0755
Application: open("/app/data/report.csv", O_CREAT|O_WRONLY)
```

UID 10001 không có quyền write trên directory `0755` do root sở hữu, nên tạo file mới có thể bị `EACCES`. Khắc phục đúng thường là **quản lý ownership/mode ở path dữ liệu cần ghi**, hoặc chọn volume/mount provisioning phù hợp, chứ không chạy toàn bộ API bằng root.

Khi directory có group `3000`, mode `2770` và process là thành viên group `3000`, app có thể ghi được theo DAC. `setgid` trên directory (`2` đầu) thường giúp **các entries mới kế thừa GID** của directory, hữu ích cho shared-writer workflows; phải thiết kế umask/default ACL phù hợp để đảm bảo quyền với file mới.

### 5.4. Dùng `stat`, `namei` và ACL để tìm điểm bị chặn

Trong một Linux container hoặc host có công cụ tương ứng:

```bash
id
ls -ld /app /app/data
stat -c 'owner=%u group=%g mode=%a type=%F' /app/data
test -w /app/data && echo writable || echo not-writable
```

Đây là các phép quan sát, **không ghi dữ liệu**. `test -w` giúp đánh giá quyền theo process hiện tại, nhưng không phải cam kết syscall ứng dụng chắc chắn thành công: read-only mount, quota, LSM, ACL, sticky bit, file locks và các tình huống khác còn ảnh hưởng.

Trên host Linux có `namei`:

```bash
namei -l /srv/app/data/reports
```

Nó cho biết ownership/mode từng thành phần đường dẫn, giúp tìm directory parent không có execute/search permission. Tuy nhiên **không nhất thiết** có `namei` trong container tối giản; đừng cài package vào production container chỉ để debug.

Khi ACL được dùng, có thể cần xem `getfacl` trên source host (nếu được phép), thay vì chỉ nhìn ba nhóm bits của `ls -l`. Một dấu `+` bên cạnh mode trong `ls` trên một số hệ thống cho biết ACL hoặc metadata mở rộng; phải dùng OS-specific tooling để xác nhận.

### 5.5. Dockerfile `USER` khác Compose `user:`

Dockerfile:

```dockerfile
FROM alpine:3.22
RUN addgroup -g 10001 app \
    && adduser -D -u 10001 -G app app
USER 10001:10001
WORKDIR /app
```

Compose:

```yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
```

`USER` xác định user mặc định của image cho một số giai đoạn build và runtime; `user:` trong Compose có thể **override runtime user** của image. Cả hai **không tự thay đổi** ownership của file trong image hay trên host volume. Nếu entrypoint của image cần chạy root để chuẩn bị directories rồi tự chuyển sang user ít quyền, override `user:` một cách máy móc có thể làm mất bước setup đó.

**Quy tắc:** Cần hiểu security contract của image. Chọn runtime UID/GID và chuẩn bị writable directories theo một cấu hình nhất quán, không chỉ thay `user:` để làm một scanner hết cảnh báo.

### 5.6. `group_add` có thể hữu ích nhưng không phải chmod toàn hệ thống

```yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    group_add:
      - "3000"
```

`group_add` bổ sung supplementary group cho process trong container khi runtime/platform hỗ trợ. Nếu host bind source directory thuộc GID 3000 và có group write/search permission phù hợp, app có thể ghi mà không cần root. Tuy nhiên:

- Group ID **phải tương ứng** theo user namespace mapping.
- Host filesystem/ACL/SELinux có thể vẫn cấm.
- Cấp group truy cập Docker socket hoặc thư mục chứa secrets của dự án khác sẽ **mở rộng quyền**, có thể không chấp nhận được.
- File mới tạo chịu **umask, setgid/default ACL và ownership logic**; không mặc định mọi file mới sẽ được mọi process khác đọc/ghi.

### 5.7. Không nên chữa bằng `chmod -R 777`

`0777` trao quyền đọc/ghi/thực thi cho mọi user trên một Linux filesystem thông thường; khi áp dụng đệ quy có thể làm lộ keys, secrets, files database và cho processes không liên quan sửa dữ liệu. `chmod -R 777` còn thay execute bit trên tất cả file và làm mất policy tối thiểu trước đó.

Ưu tiên:

1. Xác định **directory cần ghi** chính xác.
2. Xác định UID/GID/ACL được phép truy cập.
3. Thiết kế **owner hoặc group scope nhỏ** cho directory.
4. Chỉ cập nhật quyền trong **path có owner rõ ràng**, kiểm chứng trên lab/staging.
5. Duy trì chế độ read-only cho config/secrets và các paths không cần ghi.

## 6. Named volume và bind mount: container thấy một path, kernel kiểm quyền tại nguồn thật

Khi ứng dụng ghi `/data/events.json`, bước đầu tiên là xem `/data` được cấp bởi **mount nào**, không chỉ `ls -ld /data`:

```bash
docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .Mounts}}'
```

Các trường quan trọng:

| Trường | Ý nghĩa |
| --- | --- |
| `Type=volume` | Named/anonymous Docker volume do driver quản lý |
| `Type=bind` | File/directory source thuộc Docker daemon host hoặc Desktop file-sharing backend |
| `Type=tmpfs` | Filesystem tạm của container |
| `Source` | Nguồn ở daemon/volume driver; không nhất thiết là path máy client |
| `Destination` | Target path trong filesystem của container |
| `RW` | Mount cho ghi hay chỉ đọc **theo lớp mount**, không quyết định toàn bộ DAC/LSM |
| `Name`/`Driver` | Resource identity/volume driver khi có |

Nếu `.Mounts` có `Destination=/data`, dữ liệu không nhất thiết ở container writable layer. Nếu không có mount `/data` hoặc parent path phù hợp, có thể file thuộc image/writable layer, còn tùy các mount chồng lấp khác.

### 6.1. Bind mount source có owner/mode từ host

Compose:

```yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    volumes:
      - type: bind
        source: ./data
        target: /app/data
```

`./data` được Compose giải quyết theo project/file context, rồi Docker daemon sử dụng **source host path**. Nếu directory đó thuộc root, mode `0755`, UID 10001 không nhất thiết có quyền tạo file trong đó. Cần xác nhận **source path đã giải quyết trên daemon host**, không chown `/app/data` trên laptop khi daemon chạy ở remote server khác.

### 6.2. Bind mount `:ro` và lỗi `read-only file system`

```yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - ./config:/etc/myapp:ro
```

Một ứng dụng cố ghi `/etc/myapp/config.yaml` sẽ bị từ chối theo read-only mount semantics, cho dù file source thuộc chính user đó. **Không giải quyết được bằng `chown`/`chmod` bên trong container**.

Nếu app cần cache/state, đặt chúng ở **một directory writable riêng** như `/var/lib/myapp` gắn volume; giữ cấu hình `/etc/myapp` read-only. Không bỏ `:ro` trên toàn bộ source chỉ vì app có một file temporary cần tạo.

### 6.3. File mode ở image có thể bị mount che

Dockerfile:

```dockerfile
RUN mkdir -p /app/data && chown 10001:10001 /app/data
USER 10001:10001
```

Runtime:

```yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - ./data:/app/data
```

Ownership `/app/data` được sửa ở image layer **không còn điều khiển directory đó** khi `./data` từ host được bind mount che lên. Nếu chỉ sửa Dockerfile rồi build lại mà host source vẫn `root:root 0755`, lỗi có thể không đổi.

Tương tự, một named volume đã có dữ liệu sẽ có ownership/modes của **chính nội dung volume**. Rebuild image mới với `RUN chown /data` không tự chown toàn bộ volume hiện có, vì mount được gắn khi container chạy.

### 6.4. `--mount` và `-v` khác nhau khi source chưa tồn tại

Với bind mount:

```bash
# --mount thường báo lỗi nếu source host path không tồn tại.
docker run --mount \
  type=bind,source=/srv/demo/data,target=/data \
  example/app:1.0

# Dạng -v có thể tạo source host directory nếu thiếu, tùy use case.
docker run -v /srv/demo/data:/data example/app:1.0
```

**Chỉ là minh họa; đừng chạy trên production host.** Directory được tạo tự động có thể mang UID/GID/mode không như kỳ vọng, khiến non-root app báo permission denied. Một bug nhìn như lỗi volume thực chất bắt đầu từ **source path sai và Docker tạo nhầm directory**.

Khi cần kiểm soát source, ưu tiên long syntax và preflight path/owner; tránh khắc phục bằng cách recursively chown một directory bạn chưa xác nhận đó là dữ liệu nào.

## 7. Named volume: ownership lúc tạo và khi gắn lại

Một named volume **có vòng đời riêng** với container và image. Nếu volume mới trống được mount vào directory có dữ liệu trong image, Docker có thể copy nội dung image vào volume theo điều kiện hỗ trợ, trừ khi tắt populate bằng `volume-nocopy`. Nếu volume đã có dữ liệu, mount sẽ cung cấp **dữ liệu/ownership tồn tại trong volume**, không tự đồng bộ file mode mới từ image.

### 7.1. Tại sao `chown` trong Dockerfile không sửa volume cũ?

```dockerfile
# Build-time chỉ thay file/directory trong image.
RUN mkdir -p /var/lib/myapp && chown 10001:10001 /var/lib/myapp
USER 10001:10001
```

Nếu runtime:

```yaml
services:
  api:
    image: example/api:2.0
    volumes:
      - appdata:/var/lib/myapp

volumes:
  appdata: {}
```

thì ownership của `/var/lib/myapp` **khi container đang chạy** phụ thuộc nội dung volume `appdata`, các mount/provisioning semantics và host/user namespace. Một volume từ bản deploy trước có thể được tạo khi app chạy UID khác. Đổi image tag và recreate container **không tự thay owner toàn volume**.

### 7.2. Chọn chiến lược provision permissions

| Chiến lược | Khi nào hợp lý? | Cảnh báo |
| --- | --- | --- |
| Image thiết kế thư mục app với `COPY --chown` và `USER` nhất quán | Writable path ở image layer; volume mới được populate phù hợp | Không sửa volume đã tồn tại hoặc bind host source |
| Provision volume bằng **một init job được tin cậy** | Cần chuẩn hóa ownership của **volume dành riêng** trước khi app chạy | Không chạy `chown -R` trên shared/prod data nếu chưa inventory, backup |
| Dùng shared group với directory setgid/default ACL | Nhiều processes cần ghi chung | GID mapping/ACL/umask phải được kiểm chứng |
| Storage driver/platform cấp ownership đúng | Rootless/multi-node/managed storage | Phụ thuộc khả năng driver và chính sách |
| Đổi runtime UID theo image contract | Image chính thức có entrypoint tự sửa quyền/chuyển user | Không ép image chạy UID khác nếu làm mất init behavior |

Một init helper chạy với quyền phù hợp **trên volume lab do bạn sở hữu** có thể sửa owner một directory. Nhưng **đây vẫn là một thao tác ghi filesystem**, phải xác minh source, owner và không lạm dụng làm “công thức chữa quyền cho mọi volume”.

### 7.3. Database images thường có entrypoint chuyên biệt

Docker Official PostgreSQL/MySQL/Redis images có các yêu cầu riêng về data directory, ownership, startup user và quyền. Một số entrypoint ban đầu chạy với quyền đủ để chuẩn bị data directory rồi chuyển sang user database. Nếu Compose ép `user: "10001:10001"` mà image không hỗ trợ workflow đó, initialization có thể thất bại.

**Không sửa dữ liệu database bằng cách chown toàn Docker data-root.** Kiểm tra image documentation, `PGDATA` hoặc tương đương, named volume mount path, owner thực tế và bootstrap behavior trước khi điều chỉnh. Database data dir còn đòi **durability/backup consistency**, không chỉ `chmod` cho hết lỗi.

### 7.4. Project name khiến bạn chẩn đoán nhầm volume

Compose mặc định thường tạo volume tên dạng `<project>_<volume-key>`. Thay `-p`/top-level `name:` làm app có thể dùng volume mới. Một volume mới có ownership khác volume cũ, khiến lỗi permission thay đổi bất ngờ.

```bash
docker compose ls --all
docker volume ls
docker volume inspect VOLUME_NAME
docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .Mounts}}'
```

Không xóa/prune volume cũ để “reset quyền” trước khi kiểm tra liệu nó có chứa dữ liệu thật. Không gắn **cùng một database data directory** vào hai database processes độc lập.

## 8. Root filesystem chỉ đọc, tmpfs, secrets và configs

Nhiều hệ thống hardening container đặt root filesystem read-only, chỉ mở writable locations khi thật sự cần. Đây là thiết kế tốt nếu ứng dụng được chuẩn bị, nhưng có thể làm startup thất bại nếu code vẫn cố ghi `/app`, `/etc`, `/var/run` hoặc `/tmp`.

### 8.1. `read_only: true` khác file mode `0444`

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
```

`read_only: true` làm root filesystem view của container read-only theo Docker runtime semantics. Ghi một file mới ở directory không có writable mount có thể báo **`Read-only file system` / `EROFS`**, ngay cả process UID 0. Đó không phải lỗi thiếu `chown`.

Nếu app cần scratch data:

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
    tmpfs:
      - /tmp
    volumes:
      - appdata:/var/lib/myapp

volumes:
  appdata: {}
```

Lúc này `/tmp` và `/var/lib/myapp` có **mount riêng**, có thể ghi nếu quyền filesystem, quota và policy cho phép. `read_only: true` **không biến mọi mounted volume thành read-only**, cũng không bắt app phải luôn chạy root.

### 8.2. Secret/config mounts thường cố ý chỉ đọc

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api-token.txt
```

Với Compose local Linux, secret file thường được gắn ở `/run/secrets/api_token` bằng **single-file read-only mount**. Ứng dụng cần **đọc** secret, không ghi cập nhật credential vào chính file mount đó. Một thao tác `chmod /run/secrets/api_token` hoặc `echo ... > /run/secrets/api_token` có thể bị từ chối theo semantics của mount.

Từ khóa `secrets:` không đồng nghĩa source host file đã được mã hóa at rest. Nếu app cần rotate, hãy thay/rotate secret tại issuer/manager, có versioning và cơ chế refresh/recreate có kiểm soát. Không sửa permission bằng cách mở rộng tất cả users đọc secrets.

### 8.3. Long syntax `uid`, `gid`, `mode` có giới hạn của Compose local

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - source: api_token
        target: api_token
        uid: "10001"
        gid: "10001"
        mode: 0o400
```

Theo Docker Docs, với source `file:` chạy dưới Docker Compose local, các thuộc tính `uid`, `gid`, `mode` **không được bảo đảm áp dụng như mong muốn** vì Compose sử dụng bind mount file nguồn. Không xem một dòng `uid: "10001"` trong YAML là bằng chứng runtime non-root thực sự đọc được file.

Kiểm tra mode/owner thực tế theo source, user mappings và mount metadata; chọn delivery mechanism phù hợp với bảo mật. Đừng sửa bằng `chmod 777` cho private key hoặc ép app chạy root.

### 8.4. tmpfs permissions và quota cũng có thể gây lỗi

Một tmpfs mount là filesystem tạm trên Linux; nó có quyền/mode/size riêng theo cách triển khai. Nếu app dùng `/tmp` và tmpfs nhỏ, lỗi có thể là **`No space left on device`** hoặc không có quyền ghi theo UID, không phải writable layer permission.

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
```

Đây là ví dụ ý tưởng hardening cho Linux; options hỗ trợ có thể khác theo Docker/Compose/OS. Nếu app cố **thực thi** script vừa ghi vào `/tmp` được mount `noexec`, lỗi có thể xuất hiện ở giai đoạn exec, mặc dù file đã ghi thành công.

### 8.5. Build cache, app cache và logs cần phân biệt

Ứng dụng có thể cần ghi cache ở `/root/.cache`, `/tmp`, `/var/cache/myapp` hoặc runtime state ở `/var/lib/myapp`. Khi chuyển sang `USER 10001` + readonly rootfs, default cache path dưới `/root` có thể không còn phù hợp.

Thay vì mở toàn rootfs để ghi, cấu hình:

- `HOME`/`XDG_CACHE_HOME` và **directory writable** đúng user.
- tmpfs cho cache/scratch không cần persist.
- named volume cho dữ liệu có trạng thái cần giữ.
- stdout/stderr cho logs được logging driver quản lý, không ghi logs vào directory image chỉ đọc.
- quotas/rotation và không cache secrets vô thời hạn.

Nên chạy app với một **file layout contract rõ ràng**: config paths read-only, cache/scratch tạm, state paths persistent. Việc quyền ghi khác nhau giữa các path là **chủ ý thiết kế**, không phải một bug Docker.

## 9. SELinux, AppArmor, seccomp, rootless và user namespaces

Unix owner/mode là **một lớp** trong quyết định truy cập. Linux còn có các cơ chế bảo mật bổ sung; một process đúng UID/GID và có permission bits vẫn có thể bị từ chối bởi policy.

### 9.1. SELinux labels trên bind mount

Trên những host bật SELinux enforcing, mỗi process và file có thể mang **security context**. Một file host có mode `0770` và owner/group hợp lệ vẫn có thể bị từ chối nếu label không được phép cho container process.

Trên **host Linux có SELinux**, các phép quan sát thường dùng:

```bash
# Chỉ đọc trạng thái và metadata, trên host được phép vận hành.
getenforce
ls -Zd /srv/myapp /srv/myapp/data
```

Lệnh có thể không tồn tại trên OS khác. Để điều tra denial, kiểm tra audit logs/AVC events theo công cụ đã cấu hình và chính sách bảo mật của host; không giả định mọi permission denied đều do SELinux chỉ vì `getenforce` trả `Enforcing`.

Docker hỗ trợ các tùy chọn **relabel bind mount** trên những môi trường SELinux phù hợp:

```yaml
# Ví dụ có điều kiện trên Linux SELinux; KHÔNG copy vào production vô điều kiện.
services:
  api:
    image: example/api:1.0
    volumes:
      - /srv/myapp/data:/data:z
```

`z` dùng cho nội dung chia sẻ giữa nhiều containers trong mô hình tương thích, `Z` thường biểu đạt **private/unshared labeling**. Đây là thay đổi security label của **host files**; Docker Docs cảnh báo relabel có thể tác động tới host path và không được dùng bất cẩn với system directories như `/home` hoặc `/usr`.

Ngoài ra, hành vi hỗ trợ `:z/:Z` phụ thuộc Docker Engine, Compose/Swarm service mode, OS, mount syntax và policy; trong một số Swarm service paths các options có thể bị bỏ qua. **Chỉ áp dụng sau khi xác minh context, ownership, isolation và compatibility**, không dùng nó như cách chữa chung cho mọi bind mount.

### 9.2. AppArmor khác file owner/mode

AppArmor profile có thể giới hạn path access, capabilities và các hoạt động process trên host hỗ trợ. Docker thường có default security profile cho Linux containers; một ứng dụng có thể bị denial ngay cả khi permissions của file nhìn qua `ls -l` cho phép.

Phương pháp điều tra:

1. Xác nhận lỗi từ đúng container và path.
2. Kiểm tra `docker inspect .HostConfig.SecurityOpt` và profile áp dụng.
3. Xem kernel/audit logs theo quyền được cấp và OS tooling.
4. Chỉnh policy phạm vi **tối thiểu cần thiết**, có test chức năng và bảo mật.

**Không mặc định tắt AppArmor** hay chạy container `--privileged` để một phép ghi thành công.

### 9.3. Seccomp, capabilities và `Operation not permitted`

Seccomp giới hạn syscalls; Docker sử dụng một seccomp profile mặc định trong nhiều Linux setups. Nếu một syscall bị chặn, ứng dụng có thể thấy `EPERM` hoặc failure tương ứng, **không nhất thiết** là lỗi mở file thông thường. Linux capabilities có thể ảnh hưởng một số hành động như binding privileged ports, ownership hoặc system calls đặc quyền.

`cap_add: [ALL]` hay `seccomp=unconfined` không phải cách kiểm tra đầu tiên. Trước hết xác định syscall/chức năng nào cần thiết, policy nào từ chối và liệu ứng dụng có thiết kế được để **không yêu cầu** đặc quyền đó hay không.

### 9.4. Rootless Docker và `userns-remap`

Trong **rootless mode**, Docker daemon và containers vận hành trong mô hình user namespace với daemon không chạy root trên host. Trong **`userns-remap`**, daemon có thể vẫn rootful, nhưng UID/GID của container được ánh xạ sang IDs khác trên host.

Điểm dễ nhầm:

```text
Container sees UID 0       ≠ host always sees UID 0
Container sees UID 10001   ≠ host bind source is automatically owned by mapped UID
```

Một source host thuộc UID 10001 không mặc nhiên cho user 10001 trong userns container quyền tương ứng. Cần kiểm tra UID/GID maps, subuid/subgid, filesystem support và source ownership. Thử `chown 10001:10001` trên host theo trực giác có thể **không đúng** nếu container UID được remap.

Với user namespace, xem **phạm vi rootless/userns setup thực tế** trước khi chỉnh host directory. Cần runbook ownership migration hoặc mount/idmapped mount support phù hợp, không chown toàn Docker data-root.

### 9.5. `root` trong container không bảo đảm quyền trên host/NFS

Ngay cả process UID 0 có thể bị từ chối nếu:

- Bind mount read-only hoặc rootfs read-only.
- Host source nằm trên NFS với **root-squash**, map quyền root từ client sang anonymous identity.
- Kernel/LSM policy cấm hành động.
- Userns remap/rootless mapping không cho owner tương ứng.
- Storage driver/plugin hoặc remote service áp ACL/IAM riêng.
- Host filesystem không hỗ trợ syscall/ownership mode mong muốn.

Nếu `chown` trong container báo `Operation not permitted`, hãy kiểm tra **storage backend và effective identity**. Không tìm cách “thắng” bằng cách cấp `--privileged`/host user namespace cho production app.

## 10. Docker Desktop, remote Engine, Windows và shared storage

Không phải mọi permission model giống Linux native. Cùng một Compose file có thể chạy được trên máy Linux nhưng thất bại khi chuyển sang Docker Desktop Windows/macOS hoặc remote daemon.

### 10.1. Docker Desktop có lớp file sharing

Trên macOS và Windows chạy Linux containers, Docker Desktop sử dụng Linux VM/backend và chia sẻ những host paths được cho phép. File modes/ownership được trình bày trong Linux container có thể chịu ảnh hưởng **file-sharing implementation, filesystem type và OS ACL**.

Ví dụ developer sửa source tree từ macOS/Windows rồi mount vào `/app`. Linux process cần execute bit hoặc owner như ứng dụng production, nhưng cơ chế file sharing có thể **không ánh xạ hoàn toàn** Unix ownership theo mong đợi.

Kiểm tra:

- Docker Desktop backend, Settings file sharing, disk image và Docker context.
- Source thực tế nằm trên host/WSL filesystem nào.
- Owner/mode **nhìn từ container** và ACL ở host.
- Có cần copy file vào image thay vì bind mount source tree khi triển khai production hay không.

Không khuyên dùng `chmod -R 777` trên host source để “cho Windows/macOS tương thích Docker”. Đặc biệt nếu source chứa secrets hoặc SSH keys, việc mở permission có thể gây rò rỉ và không giải quyết nguyên nhân ACL.

### 10.2. Docker daemon remote: path thuộc daemon host

```text
Developer laptop: ~/project/data
Docker CLI/context: ssh://server
Docker daemon host: /srv/app/data
Container target: /data
```

Nếu Compose/CLI tạo bind mount với **host source path**, path được dùng ở phía daemon và phải tồn tại/phù hợp trên máy đó. Một kết quả `ls -ld ./data` ở laptop không chứng minh `/srv/app/data` trên remote server có quyền phù hợp.

`docker compose config` giải quyết config theo client/project, nhưng container mount được thực hiện bởi daemon; một path đã normalize **không đồng nghĩa nguồn hợp lệ ở remote host**. Không truyền trực tiếp local-only absolute paths sang remote daemon rồi sửa quyền bằng thử-sai.

### 10.3. Windows containers dùng Windows ACL

Windows containers, Windows filesystem, named pipes và process identity có mô hình ACL riêng; Docker Engine Windows có đường dẫn/config và isolation khác Linux containers. **Không sao chép nguyên văn** `chmod 755`, `id -u`, `chown 10001:10001` để chữa lỗi trên Windows Server containers.

Cần kiểm tra Windows effective identity, access control entries, volume mount type và phiên bản Windows/container isolation. Windows **named pipe** cấp quyền Docker API là đối tượng đặc quyền khác với Unix socket; không mở pipe permissions toàn hệ thống.

### 10.4. NFS, SMB, cloud volumes và root-squash

Remote/network filesystems có thể kiểm soát quyền bằng server ACL, UID/GID mapping, export options, root-squash, credentials hoặc mount configuration. Một directory mode `0777` nhìn từ container **không bảo đảm** server cho phép ghi. `chown` có thể không được hỗ trợ hoặc bị từ chối theo server policy.

Với network storage:

1. Xác định backend/volume driver và server-side permissions.
2. Kiểm tra process identity và mapping trên cả container host lẫn storage service.
3. Xem thông điệp lỗi từ server/storage logs và mount options.
4. Thực hiện thay đổi ACL/export permissions qua owner của storage, với test/rollback.
5. Với database, kiểm tra tính tương thích **fsync/locking/durability** trước khi đặt data directory trên network FS.

Không dùng shared volume cho hai database primaries độc lập chỉ để “tránh copy dữ liệu”; đó là nguy cơ data corruption chứ không phải giải pháp permissions.

## 11. Lỗi permission denied trong Dockerfile/BuildKit

Khi lỗi xảy ra trong `docker build` thay vì `docker run`, **build user, build context, build mounts, BuildKit cache và output permissions** mới là trọng tâm. Không mặc định runtime Compose `user:` ảnh hưởng đến tất cả build steps.

### 11.1. Thứ tự Dockerfile `USER`, `RUN`, `COPY` quan trọng

Ví dụ dễ lỗi:

```dockerfile
FROM alpine:3.22
RUN addgroup -g 10001 app && adduser -D -u 10001 -G app app
USER 10001:10001
RUN mkdir -p /opt/myapp/cache
```

Nếu parent `/opt/myapp` chưa có quyền cho UID 10001 tạo directory, `RUN mkdir` có thể bị `Permission denied` **ngay lúc build**. Lỗi không liên quan đến runtime volume, vì container sản xuất còn chưa tồn tại.

Một pattern đúng hơn:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22

RUN addgroup -g 10001 app \
    && adduser -D -u 10001 -G app app \
    && mkdir -p /opt/myapp/cache \
    && chown -R 10001:10001 /opt/myapp

USER 10001:10001
WORKDIR /opt/myapp
CMD ["sh", "-c", "id; test -w /opt/myapp/cache"]
```

Ví dụ dùng shell có sẵn trong Alpine và chỉ test quyền; không phải Dockerfile ứng dụng production hoàn chỉnh. `chown -R` ở đây chỉ tác động tới **một directory do image build tạo và sở hữu**, khác hẳn chạy `chown -R /var/lib/docker` trên host hay shared data volume.

### 11.2. `COPY --chown` và `COPY --chmod`

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22
RUN addgroup -g 10001 app && adduser -D -u 10001 -G app app

WORKDIR /opt/myapp
COPY --chown=10001:10001 --chmod=0755 entrypoint.sh ./entrypoint.sh
COPY --chown=10001:10001 app/ ./app/

USER 10001:10001
ENTRYPOINT ["/opt/myapp/entrypoint.sh"]
```

`COPY --chown` kiểm soát ownership trong **image layer**, và `--chmod=0755` áp mode cho file được copy trong image khi Dockerfile frontend hỗ trợ. Những thuộc tính này **không tự truyền** sang bind source host hoặc volume đã có dữ liệu tại runtime.

Một `entrypoint.sh` vẫn có thể không chạy nếu shebang trỏ tới interpreter không tồn tại, có CRLF, hoặc bị bind mount `noexec`/security policy chặn. **Không biến Dockerfile chmod thành bằng chứng mọi môi trường runtime đã đúng quyền.**

### 11.3. BuildKit cache mount có UID/GID/mode riêng

BuildKit hỗ trợ cache mount cho một số bước build:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22
RUN addgroup -g 10001 app && adduser -D -u 10001 -G app app
USER 10001:10001
RUN --mount=type=cache,target=/home/app/.cache,uid=10001,gid=10001,mode=0755 \
    sh -c 'mkdir -p /home/app/.cache/build && echo ok > /home/app/.cache/build/status'
```

Đây là **ví dụ về cú pháp BuildKit**, không phải benchmark hay kiểm chứng đã chạy. UID/GID/mode của cache directory mới có thể được cấu hình, nhưng với cache đã tồn tại hoặc source/stage khác, cần xác minh quyền thực tế. Nếu `/home/app` chưa tồn tại hoặc user không thể traverse path cha, cần chuẩn bị parent directory đúng trong image. Đừng sửa bằng cách mở quyền toàn filesystem.

### 11.4. BuildKit secret mount không phải writable application state

Một build secret:

```dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=secret,id=package_token,required=true \
    sh -c 'test -r /run/secrets/package_token && echo "secret provided"'
```

Nó cấp secret tạm cho bước build; thường không nhằm để process ghi lại secret. Nếu lệnh build cố `chmod`/`chown`/ghi vào file secret mount, có thể bị từ chối. Nên **đọc secret và dùng đúng phạm vi**, không đưa vào `ARG`/`ENV`/image layers.

### 11.5. Build context và host permissions

Nếu `COPY` source báo không thể truy cập file, cần kiểm tra:

- File thực sự nằm trong build context hay bị `.dockerignore` loại?
- Build client/builder có quyền đọc source trên OS host?
- BuildKit/builder đang ở daemon/container/remote instance nào?
- Symlink hoặc path ngoài context có bị từ chối không?
- File source là directory hay file? Thư mục cha có search permission?

**Không chown toàn source repository** hoặc đưa secrets vào build context để né lỗi. Thiết kế một context nhỏ, reproducible, quyền đọc phù hợp và build secret delivery riêng.

## 12. Compose, ứng dụng đa service và những trường hợp không phải file permission

Một Compose project có thể chứa API, database, queue, reverse proxy và job workers. Mỗi service có **runtime user**, image, mounts, networks và policies riêng. Khi log API báo `permission denied`, cần biết đó là thao tác **filesystem trong API**, truy cập database **bị ACL từ chối**, hay Docker daemon **không được phép publish host port**.

### 12.1. Compose model đầy đủ khác file YAML gốc

Compose có thể merge nhiều `-f` files, áp environment interpolation và profiles, nên một `compose.yaml` đơn lẻ không chứng minh runtime đang dùng user/mounts nào:

```bash
# Chỉ trên Compose project đã được cấp quyền xem.
docker compose -p permission07_lab -f compose.yaml config
docker compose -p permission07_lab -f compose.yaml ps -a
docker compose -p permission07_lab -f compose.yaml logs --tail 80
```

Trong dự án thật, thay bằng project name và file set **đã xác minh**. `docker compose config` có thể hiện source paths và environment values; **không công bố nguyên output** nếu có credentials hoặc thông tin nội bộ.

### 12.2. Một ví dụ Compose có writable path tách biệt

```yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    read_only: true
    cap_drop: [ALL]
    security_opt:
      - no-new-privileges:true
    volumes:
      - appdata:/var/lib/myapp
      - ./config:/etc/myapp:ro
    tmpfs:
      - /tmp
    environment:
      APP_STATE_DIR: /var/lib/myapp
      APP_CONFIG_FILE: /etc/myapp/config.yaml

volumes:
  appdata: {}
```

Image `example/api:1.0` là placeholder. Cấu hình nêu **ý định**: đọc config, ghi state vào volume, tạo temporary files trong tmpfs. Nhưng để chạy được, phải đảm bảo `appdata` thực sự writable đối với UID 10001 và image dùng đúng paths. Một container hardening tốt **không tự sửa** ownership của named volume cũ.

### 12.3. Database trả `permission denied` không nhất thiết là Docker filesystem

Ví dụ PostgreSQL:

```text
ERROR: permission denied for table orders
ERROR: permission denied for schema public
```

Đây là lỗi **database privileges/role grants**, không phải Linux file mode trên volume (trừ khi PostgreSQL server logs còn báo lỗi đọc/ghi data files riêng). Sửa bằng **DB role/migration/grants** theo owner, không `chmod 777 /var/lib/postgresql/data`.

Tương tự, HTTP `403 Forbidden` từ object storage/S3/registry là **application/IAM authorization**, khác `EACCES` của kernel. Một hướng chẩn đoán đúng phải đi theo **thành phần phát ra lỗi**.

### 12.4. Host port 80 và port container 8080

Ứng dụng non-root muốn bind TCP port dưới ngưỡng privileged port của **network namespace** có thể cần `CAP_NET_BIND_SERVICE` hoặc cấu hình kernel phù hợp (tùy OS/network settings). Một giải pháp thường đơn giản hơn là cho app lắng nghe cổng không đặc quyền như `8080`, rồi publish qua Docker:

```yaml
services:
  web:
    image: example/web:1.0
    ports:
      - "127.0.0.1:8088:8080"
```

Phần trên minh họa host port **8088**, container port **8080**. Việc Docker daemon publish một host port là thao tác khác với process trong container bind port. Trên **rootless Docker**, publish host privileged ports có những yêu cầu riêng về rootless networking/host capability/sysctl; không mặc định thêm capability trong container là sửa được.

Ngoài ra, `bind: address already in use` khác `permission denied`; nếu host port đã bị service khác chiếm, cần chọn port/scheduler phù hợp, không chỉnh file mode.

### 12.5. Container không ghi được Docker socket là vấn đề control plane

Một process muốn gọi Docker API từ bên trong container có thể bị từ chối vì **không được cấp socket/credentials**. Đây thường là **biện pháp bảo vệ host** cần giữ, không phải lỗi ứng dụng. Nếu container chỉ cần logs/metadata/service discovery, dùng exporter, application API hoặc trusted control-plane agent với policy.

**Không mount raw rootful Docker socket, thêm `group_add` vào Docker group hoặc chạy privileged** chỉ để một application request thành công.

## 13. Bài thực hành A — Tái hiện EACCES và EROFS không dùng host mounts

Lab này tạo các **containers tạm, không lưu dữ liệu thật**, giúp phân biệt lỗi theo **user permissions** với lỗi theo **read-only filesystem**.

### 13.1. Điều kiện và phạm vi

- Docker Engine chạy Linux containers, image `busybox:1.36` có thể pull.
- Chỉ chạy trên Docker daemon **thử nghiệm đã được phép**; xem `docker context show`.
- Không có bind mounts, Docker socket mounts, `--privileged` hoặc yêu cầu sửa host ownership.
- Các lệnh dùng Bash/sh nhưng không phụ thuộc Python/Node trong image.

Preflight:

```bash
docker context show
docker version
docker image ls busybox
```

Đừng chạy trên daemon production hay shared host ngoài phạm vi phê duyệt chỉ vì các container là tạm.

### 13.2. EACCES: non-root process cố ghi vào `/root`

```bash
docker run --rm --user 10001:10001 busybox:1.36 sh -c '
  id
  if (printf "demo\n" > /root/denied.txt) 2>/dev/null; then
    echo "UNEXPECTED: non-root write succeeded; inspect permissions"
  else
    echo "EXPECTED: no write permission in /root"
  fi
'
```

BusyBox image mặc định có directory `/root` được bảo vệ khỏi user khác theo cấu hình thông thường; phép ghi dự kiến thất bại. Đoạn script chủ động **không in stderr** của thao tác thất bại để tránh làm bài tập khó đọc, nhưng bạn có thể xem message trong test container do mình quản lý nếu cần.

Giải thích: process UID 10001 không có quyền phù hợp trên `/root`; đây là tình huống permission check do **ownership/mode/traversal**, không phải Docker daemon socket.

### 13.3. EROFS: root filesystem read-only

```bash
docker run --rm --read-only busybox:1.36 sh -c '
  id
  if (printf "demo\n" > /etc/blocked.txt) 2>/dev/null; then
    echo "UNEXPECTED: rootfs write succeeded"
  else
    echo "EXPECTED: rootfs is read-only"
  fi
'
```

Ở đây Docker container mặc định có thể chạy UID 0, nhưng **rootfs được mount read-only**; quyền UID root không làm filesystem cho ghi được. Đây là khác biệt so với việc chỉ chown/chmod.

### 13.4. Khắc phục đúng bằng tmpfs writable cho file tạm

```bash
docker run --rm --user 10001:10001 --read-only \
  --tmpfs /tmp:rw,mode=1777 \
  busybox:1.36 sh -c '
    id
    printf "demo\n" > /tmp/allowed.txt
    test -s /tmp/allowed.txt && echo "PASS: writable scratch on tmpfs"
  '
```

`mode=1777` ở đây là một **tmpfs scratch directory dành cho file tạm** có sticky bit kiểu `/tmp`, **không phải lời khuyên mở 0777 trên database volume hoặc secret directory**. Cú pháp/khả năng mount flags cần tương thích môi trường Linux và Docker Engine cụ thể.

Vì `--rm` được sử dụng, container bị xóa khi lệnh hoàn tất. File tmpfs cũng không persist. Không dùng cách này để lưu uploads, database hay dữ liệu nghiệp vụ.

### 13.5. Kết luận của lab A

| Thử nghiệm | Loại nguyên nhân | Sửa đúng |
| --- | --- | --- |
| UID 10001 ghi `/root/denied.txt` | Path DAC/ownership/parent traversal | Chọn writable app directory đúng user |
| UID 0 ghi `/etc/blocked.txt` với `--read-only` | Read-only rootfs/mount | Mở **một target writable hợp lệ**, không bỏ toàn bộ hardening |
| UID 10001 ghi `/tmp/allowed.txt` trên tmpfs được cấu hình | Hoạt động nếu tmpfs permission cho phép | Chỉ dùng cho temporary state |

Một test thành công trong lab không thay thế việc kiểm tra **volume mount, userns/SELinux và filesystem backend** của production.

## 14. Bài thực hành B — Named volume cần ownership phù hợp với runtime user

Mục tiêu: tự quan sát một **named volume mới** có permissions chưa phù hợp với UID ứng dụng, sau đó cấp quyền cho **một thư mục demo cụ thể** và kiểm tra persistence. Không chown data-root, không đụng tới volume của service khác.

### 14.1. Preflight và xác minh tên

Chỉ dùng Docker daemon lab. Các tên cố định `permission07_data` và `permission07_probe` chỉ được dùng nếu chưa tồn tại:

```bash
docker context show
docker ps -a --filter 'name=^/permission07_probe$'
docker volume ls --filter 'name=^permission07_data$'
```

Nếu có resource cùng tên, dừng và chọn prefix khác. Không xóa resource hiện có để lấy lại tên.

### 14.2. Tạo volume và thử ghi với UID 10001

```bash
docker volume create permission07_data
docker volume inspect permission07_data

docker run --rm --user 10001:10001 \
  --mount type=volume,source=permission07_data,target=/data \
  busybox:1.36 sh -c '
    id
    ls -ld /data
    if (printf "demo\n" > /data/unauthorized.txt) 2>/dev/null; then
      echo "WRITE SUCCEEDED: check volume ownership and backend"
    else
      echo "EXPECTED ON COMMON NEW LOCAL VOLUME: no write permission at /data root"
    fi
  '
```

Trên Linux Docker volume local mới, root directory thường được cấp ownership/mode khiến UID 10001 không có quyền tạo file trực tiếp. Nhưng **không coi failure là bắt buộc trên mọi backend**: rootless/volume plugin/initial image content có thể cung cấp ownership khác. Ghi nhận kết quả thực tế.

### 14.3. Tạo riêng thư mục demo có owner tối thiểu

Chỉ với **volume lab mới tạo và đã xác minh**:

```bash
# Đây là bước thay đổi filesystem CHỈ TRONG VOLUME LAB.
# Helper chạy root trong một container tạm, KHÔNG privileged.
docker run --rm --user 0:0 \
  --mount type=volume,source=permission07_data,target=/data \
  busybox:1.36 sh -c '
    mkdir -p /data/app-owned
    chown 10001:10001 /data/app-owned
    chmod 0750 /data/app-owned
    ls -ld /data/app-owned
  '
```

Đây là **provisioning step có chủ đích** cho **một directory trong volume của lab**, không phải lời khuyên chạy ứng dụng production bằng UID 0. Với rootless/userns/network storage, `chown` vẫn có thể bị từ chối; khi đó cần xem mapping/backend policy thay vì thêm `--privileged` hoặc đổi mode thành `0777`.

### 14.4. Process non-root ghi được vào thư mục đã cấp

```bash
docker run --rm --user 10001:10001 \
  --mount type=volume,source=permission07_data,target=/data \
  busybox:1.36 sh -c '
    id
    printf "persisted-demo\n" > /data/app-owned/report.txt
    test -s /data/app-owned/report.txt
    echo "PASS: non-root writer uses dedicated writable directory"
  '
```

Chạy container **mới** để xác minh file còn ở volume:

```bash
docker run --rm --user 10001:10001 \
  --mount type=volume,source=permission07_data,target=/data \
  busybox:1.36 sh -c '
    test -r /data/app-owned/report.txt
    cat /data/app-owned/report.txt
  '
```

Vì file chỉ chứa chuỗi demo vô hại, việc hiển thị nội dung ở đây được chấp nhận. Với database/token thật, không in dữ liệu nhạy cảm vào terminal để “chứng minh có quyền”.

### 14.5. Điều đã chứng minh và điều chưa chứng minh

Thực hành chứng minh **một user non-root có thể ghi vào một named volume được provision đúng owner** và dữ liệu còn sau khi container tạm bị xóa. Nó **không** chứng minh:

- Named volume đã được backup hoặc encrypted at rest.
- `chown` hoạt động trên mọi volume plugin/remote NFS.
- Chạy UID 0 là cần thiết trong mọi production container.
- Có thể thay ownership của database volume đang hoạt động mà không gây hỏng dữ liệu.
- Dữ liệu sẽ tự theo volume sang Docker daemon/host khác.

### 14.6. Cleanup an toàn

Nếu muốn xóa **volume lab** sau khi kiểm tra owner và không còn dữ liệu cần giữ, tham khảo lệnh được để dưới dạng comment:

```bash
# CHỈ sau khi xác nhận đúng volume thuộc bài lab:
# docker volume rm permission07_data
```

Không dùng `docker volume prune` hoặc `docker system prune --volumes` trên shared daemon. Một volume không có container đang sử dụng **không đồng nghĩa** nó là dữ liệu rác.

## 15. Bài thực hành C — Sửa execute bit ở giai đoạn build, không cấp root

Lab minh họa thông điệp `exec ... permission denied` do executable bit của script và sửa bằng Dockerfile `COPY --chmod`. Chỉ dùng image BusyBox, source code giả, không host mounts nhạy cảm.

### 15.1. Chuẩn bị Dockerfile và script trong thư mục mới

Trong một thư mục **mới** `permission07-entrypoint/` do bạn sở hữu, tạo file `start.sh`:

```sh
#!/bin/sh
set -eu
echo "started as:"
id
```

Đảm bảo source dùng **LF** thay vì CRLF. Trên Linux, thiết lập mode nguồn cố ý **không có execute bit**:

```bash
chmod 0644 start.sh
ls -l start.sh
```

Tạo Dockerfile đầu tiên:

```dockerfile
FROM busybox:1.36
COPY start.sh /start.sh
USER 10001:10001
ENTRYPOINT ["/start.sh"]
```

`COPY` không đặt `--chmod` ở bước này, nhằm quan sát mode được đóng gói từ build context. Docker builder/host platform có thể chuẩn hóa file modes khác nhau; vì vậy **phải xem mode thực tế của file trong image** nếu kết quả không giống kỳ vọng.

### 15.2. Build và quan sát lỗi có kiểm soát

```bash
docker context show
docker build -t permission07-entrypoint:broken .

# Chỉ trên daemon lab; lỗi ở đây là CHỦ ĐÍCH.
docker run --rm permission07-entrypoint:broken
```

Trên Linux khi script trong image có mode `0644`, container có thể báo `permission denied` khi thực thi `/start.sh`. Không cần tắt security profiles hay đổi runtime UID thành root để khắc phục. Nếu output là `exec format error` hoặc `no such file`, kiểm tra thêm shebang/interpreter/CRLF thay vì ép kết luận chỉ thiếu execute bit.

### 15.3. Sửa bằng `COPY --chmod=0755`

Đổi **chỉ dòng COPY** thành:

```dockerfile
# syntax=docker/dockerfile:1
FROM busybox:1.36
COPY --chmod=0755 start.sh /start.sh
USER 10001:10001
ENTRYPOINT ["/start.sh"]
```

Build một tag mới để không nhầm bản trước:

```bash
docker build -t permission07-entrypoint:fixed .
docker run --rm permission07-entrypoint:fixed
```

Kỳ vọng process in `started as:` cùng UID/GID `10001`, **không cần root**. Tùy Dockerfile frontend/BuildKit version, `COPY --chmod` phải được hỗ trợ; nếu không, chọn quy trình build phù hợp có kiểm chứng thay vì bỏ execute bit.

### 15.4. Bài học về mount che executable

Ngay cả khi image `:fixed` đã đúng, nếu runtime thêm một bind mount của host directory vào `/` hoặc target chứa `/start.sh` (ví dụ mount `/scripts` vào path tương ứng), file được nhìn thấy có thể là **host source với mode khác**, không còn file image. Với một lỗi chỉ phát sinh ở Compose runtime, phải xem `.Mounts` trước khi quay lại sửa Dockerfile.

Không cố mount host `/` hoặc Docker socket vào container để minh họa điều đó. Phần mount obscuring đã có thể được hiểu bằng metadata và các thử nghiệm filesystem bình thường.

### 15.5. Cleanup có chủ đích

Sau bài, hai image tags có thể còn trên daemon lab. Chỉ khi xác minh chúng thuộc bài và không cần làm evidence:

```bash
# Các lệnh xóa được giữ dạng comment:
# docker image rm permission07-entrypoint:broken
# docker image rm permission07-entrypoint:fixed
```

Không dùng `docker system prune -a` chỉ để dọn hai images test, và không xóa build cache của các jobs khác nếu chưa biết owner.

## 16. Những tình huống thực tế: triệu chứng giống nhau, cách sửa khác nhau

### 16.1. Case A — `Permission denied` ngay khi gọi `docker ps`

**Bối cảnh:** Developer chạy `docker ps` trên Linux terminal, nhận:

```text
permission denied while trying to connect to the Docker daemon socket
```

**Nhận định đúng:** Chưa có bằng chứng container app hay volume bị lỗi. Client không được phép kết nối Unix socket hoặc đang nhắm sai endpoint.

**Điều tra:** `docker context show`, `docker version`, `stat /var/run/docker.sock`, `id -nG`, daemon mode rootful/rootless. Nếu dùng remote, xem SSH/TLS identity. **Không** chạy `chmod 666` hoặc thêm tất cả users vào Docker group.

**Phương án phù hợp:** Dùng Docker client identity/runner được quản trị, hoặc môi trường build/deploy cô lập có permission hợp lệ. Cần ghi rõ sự phân quyền Docker daemon vốn là ranh giới đặc quyền host.

### 16.2. Case B — `COPY --chown` đúng nhưng app vẫn không ghi `/app/uploads`

**Bối cảnh:** Dockerfile dùng:

```dockerfile
COPY --chown=10001:10001 . /app
USER 10001:10001
```

Compose:

```yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - ./uploads:/app/uploads
```

**Nguyên nhân có thể:** Bind mount `./uploads` trên host **che path `/app/uploads` trong image**. Directory host thuộc root `0755` hoặc có ACL/SELinux không cho UID 10001 ghi. `COPY --chown` **không sửa** host directory.

**Bằng chứng cần lấy:** Effective `docker compose config`, container `.Mounts`, `id` của API process, `stat` host source và mode nhìn từ container. Nếu source đang ở remote daemon, kiểm tra **host remote**, không phải laptop.

**Khắc phục:** Cấp ownership/group/ACL **đúng source và phạm vi hẹp**, hoặc chuyển sang named volume được provision phù hợp, giữ least privilege. Không đổi toàn service thành root chỉ vì test `touch` không thành công.

### 16.3. Case C — PostgreSQL khởi tạo được trên laptop, `permission denied` ở server

**Bối cảnh:** Docker Official Image PostgreSQL dùng named volume ở laptop, sau đó deploy lên server với **bind mount host**:

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - /srv/postgres/data:/var/lib/postgresql/data
```

**Nguyên nhân có thể:** Source `/srv/postgres/data` có owner/mode, SELinux context, filesystem semantics hoặc UID mapping khác. DB entrypoint có thể cần chuẩn bị directories theo image contract. Trên NFS, root-squash có thể khiến `chown` thất bại.

**Điều tra:** DB logs, `.Mounts`, image major version và PGDATA path, host source metadata/ACL/SELinux, rootless/userns mode. **Không** tự xóa data directory hay chạy `chown -R` trên một cluster production đang hoạt động.

**Khắc phục:** Chuẩn hóa storage/permissions theo tài liệu image và backend, migration/backup/quy trình maintenance window, test restore. Một database data directory còn cần durability/consistency, không chỉ khả năng ghi file.

### 16.4. Case D — Image có script mode 0755 nhưng Compose báo không chạy được

**Bối cảnh:** Image build đúng, chạy `docker run` đơn giản hoạt động, nhưng `docker compose up` fail ở `/app/start.sh`.

**Nguyên nhân có thể:** Compose override bind-mount `./src:/app`, khiến `/app/start.sh` trong container lấy từ host source có mode 0644 hoặc line endings CRLF; rootfs/mount `noexec`; `user:` thay đổi identity; `working_dir`/interpreter mismatch.

**Điều tra:** So sánh `docker image inspect`, effective Compose model, container inspect `.Mounts/.Config.User/.Config.Entrypoint`, file mode ở source host và bytes của shebang. Nếu thiếu `/bin/bash`, đổi shebang hoặc base image phù hợp.

**Không nên làm:** `chmod -R 777 /app`, `privileged: true` hoặc xóa Linux security profiles.

### 16.5. Case E — App ghi `/tmp` thất bại sau khi bật `read_only: true`

**Bối cảnh:** API trước đây tạo temporary uploads trong `/tmp`, sau một đợt hardening:

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
```

Ứng dụng báo `read-only file system` khi ghi file tạm.

**Nguyên nhân:** Rootfs intentionally read-only, không phải owner của `/tmp` sai. **Cách đúng:** Cấp tmpfs với size/mode phù hợp cho `/tmp`, hoặc chuyển temporary state sang một writable mount cụ thể, có quota. Không vô hiệu toàn bộ readonly policy nếu chỉ có một writable path cần thiết.

### 16.6. Case F — `chown: Operation not permitted` trên NFS volume

**Bối cảnh:** Một startup script chạy UID 0 và cố `chown` remote NFS directory nhưng thất bại.

**Nguyên nhân có thể:** NFS server root-squash, UID mapping, export ACL hoặc driver không hỗ trợ thao tác owner mà process yêu cầu. Container UID 0 **không phải quyền root trên NFS server**.

**Cách đúng:** Phối hợp storage administrator tạo directory với UID/GID/ACL dự kiến, dùng image/user mapping phù hợp và kiểm tra filesystem compatibility. Không mở quyền volume 0777 hoặc dùng `--privileged` để ép server NFS chấp nhận.

### 16.7. Case G — SELinux enforcing, mode đúng nhưng vẫn không ghi được

**Bối cảnh:** Source bind directory là `0770`, GID của app đúng, nhưng trên server bật SELinux container bị từ chối; laptop không có SELinux nên chạy được.

**Điều tra:** `getenforce`, audit AVC events, `ls -Zd` trên **đúng host**, mount label options, security context. Đồng thời xác minh owner/mode thực tế; không mặc định mọi denial là SELinux.

**Khắc phục:** Chọn labeling/policy cho **đúng source**, hiểu `:z` shared và `:Z` private semantics, các giới hạn Docker Compose/Swarm; tránh relabel toàn `/home`, `/usr` hoặc disable SELinux toàn host.

### 16.8. Case H — BuildKit cache mount có owner không phù hợp sau đổi `USER`

**Bối cảnh:** Pipeline chuyển Dockerfile sang `USER 10001`, bước build dùng cache `/home/app/.cache`, khi build báo `Permission denied`.

**Nguyên nhân có thể:** Directory cha thiếu quyền traverse, cache mount đang có ownership từ build trước, cache options `uid/gid/mode` không phù hợp, hoặc builder/backend khác mong đợi.

**Điều tra:** Dockerfile order `RUN/USER`, BuildKit syntax, cache mount target, parent directories, cache identifier/builder instance. Không sửa runtime Compose `user:` vì lỗi nằm **ở build stage**.

**Khắc phục:** Chuẩn bị parent paths đúng user, dùng cache mount uid/gid/mode theo BuildKit semantics, kiểm soát version builder và thử một build cô lập. Không xóa toàn cache dùng chung vì có thể ảnh hưởng CI jobs khác.

### 16.9. Case I — `permission denied` khi ứng dụng bind TCP port

**Bối cảnh:** Process chạy UID 10001 cố listen port 80 **bên trong container**, gặp lỗi từ network stack.

**Nguyên nhân có thể:** Port thấp dưới ngưỡng không đặc quyền trong namespace, thiếu capability hoặc platform policy. **Khắc phục ưu tiên** thường là chạy app port 8080, dùng Docker port mapping/ingress ở host. Nếu rootless daemon không publish được host port 80, đó còn là **quyền network trên host/rootless networking**.

**Không nhầm với:** `address already in use`, firewall drops hoặc `permission denied for table` từ database.

### 16.10. Case J — Compose secret file không đọc được bởi process non-root

**Bối cảnh:** Service dùng `secrets: file:` từ host file mode `0600` thuộc một UID khác, runtime chạy UID 10001. App báo không mở được `/run/secrets/api_token`.

**Nguyên nhân có thể:** Local Compose mount file nguồn read-only; `uid/gid/mode` khai báo trong Compose long syntax **không bảo đảm hiệu lực với file-based secrets**. User thực tế không đủ quyền đọc.

**Khắc phục:** Thiết kế secret provisioning/delivery có ownership phù hợp, user/group truy cập hạn chế hoặc dùng secret manager/agent hỗ trợ non-root, không mở `0444` cho private key nếu threat model không cho phép. Không in plaintext ra logs để debug.

### 16.11. Case K — Ghi file trên host thành công nhưng container khác bị từ chối

**Bối cảnh:** Service A tạo file mode `0600` trong shared volume, Service B chạy UID/GID khác và không đọc được.

**Nguyên nhân:** File owner/mode/umask hoặc default ACL không cho B truy cập. Hai containers mount chung volume **không tự chia sẻ danh tính filesystem**.

**Khắc phục:** Xác định nhu cầu chia sẻ thật, dùng group ACL/mode cho đúng directory hoặc chuyển giao dữ liệu qua API/queue, thay vì cho hai services cùng chạy root. Với dữ liệu database, không để hai DB processes cùng ghi data directory.

### 16.12. Case L — Một người “đã sửa quyền” nhưng sau recreate lỗi quay lại

**Bối cảnh:** Operator chạy `docker exec` rồi `chown` một directory **trong writable layer**, thấy app ghi được. Sau redeploy/recreate, file mode cũ quay về.

**Nguyên nhân:** Thay đổi thủ công chỉ tồn tại trong **container writable layer của instance cũ**, không nằm trong image hoặc volume persist. **Khắc phục:** Encode ownership/writable paths vào Dockerfile, init/migration hoặc provisioning pipeline (đúng scope); không phụ thuộc sửa tay một container production.

**Nếu thư mục là named volume**, thay đổi file metadata có thể còn qua recreate; vì vậy phải kiểm tra `.Mounts` thay vì khẳng định mọi lệnh `docker exec chown` đều mất.

## 17. Bảng tra nhanh từ triệu chứng đến phép thử phù hợp

Mỗi dòng ưu tiên **kiểm chứng không phá dữ liệu** rồi mới thay đổi cấu hình. Một lệnh “chữa mọi lỗi” như `chmod -R 777` không có chỗ trong bảng.

| Lỗi quan sát | Tầng cần điều tra | Bằng chứng ưu tiên | Hành động đúng về nguyên tắc |
| --- | --- | --- | --- |
| Docker CLI bị chặn ở `/var/run/docker.sock` | Client/daemon API endpoint | Context, `stat` socket, `id` | Dùng identity có quyền theo policy; không mở socket thế giới |
| Docker context nhắm daemon remote và thiếu quyền | SSH/TLS/remote endpoint | Context, certificate/SSH error | Sửa danh tính/endpoint đã được phê duyệt |
| `ENTRYPOINT /app/start.sh: permission denied` | Execute bit/parent traversal/noexec | Dockerfile, image mode, `.Mounts`, shebang | Sửa artifact/mount phù hợp, không chuyển root |
| `exec format error` | Binary format/platform/interpreter | Image architecture, `file`/build metadata | Build đúng platform/interpreter |
| Script tồn tại nhưng shell nói không tìm thấy | CRLF shebang, interpreter, dynamic loader | Bytes header, image contents | Dùng LF/shebang/interpreter đúng |
| Non-root tạo file trong `/root` không được | DAC directory | `id`, `stat`, parent permissions | Chọn app-owned path |
| App tạo file `/app/data` thất bại với bind source | Host source owner/ACL/mapping | `.Mounts`, daemon path, host `stat` | Chỉnh đúng source/group ACL hoặc dùng volume phù hợp |
| Thư mục đã `chown` trong Dockerfile nhưng vẫn lỗi | Mount che image path | Effective `.Mounts` và source | Provision mount source, không sửa image bừa |
| Named volume mới chưa writable | Volume ownership | `volume inspect`, runtime `id`, directory mode | Init/provision thư mục dành riêng |
| Volume cũ không nhận quyền mới sau rebuild | Existing volume metadata | Volume owner/history, `.Mounts` | Migration quyền có backup/change window |
| `read-only file system` khi ghi `/etc` | Readonly rootfs | `.HostConfig.ReadonlyRootfs` | Dùng writable app dir hoặc tmpfs |
| `read-only file system` ở `/etc/myapp` | Readonly bind/config | `.Mounts.RW=false` | Giữ config ro, tách state |
| `Permission denied` đọc `/run/secrets/token` | Secret delivery + UID/GID | Secret mount source, runtime user | Cấp read quyền tối thiểu theo cơ chế hỗ trợ |
| tmpfs không ghi được hoặc hết chỗ | tmpfs mode/size/quota | Runtime mounts, `df` trong container | Chọn size/mode/scratch policy phù hợp |
| Rootless bind mount không ghi được | Userns mapping | Rootless setup, UID map, host owner | Provision source theo mapped identity |
| `chown` trên NFS trả `Operation not permitted` | NFS root-squash/ACL | Storage export config, server audit | Sửa server-side mapping/ACL với owner |
| SELinux enforcing từ chối dù mode đúng | LSM/labels | AVC audit, `ls -Z` và source path | Chỉnh labels/policy đúng scope |
| AppArmor profile từ chối file/path | LSM | Profile/audit logs | Sửa profile có kiểm chứng |
| Seccomp/privileged syscall bị từ chối | Syscall/privilege | Audit logs, runtime profile | Giảm nhu cầu syscall hoặc policy tối thiểu |
| BuildKit `RUN mkdir` bị chặn | Build USER + parent mode | Dockerfile thứ tự, build logs | Tạo directory trước USER, đặt owner |
| BuildKit cache không writable | Cache mount permissions | Mount uid/gid/mode, parent dirs | Cấp đúng cache directory |
| App bind low TCP port bị từ chối | Capability/network namespace | Port, UID, kernel/runtime policy | App dùng port không đặc quyền; publish riêng |
| `password authentication failed` từ DB | DB auth | Role/secret version/DB logs | Chỉnh issuer/role, không chmod volume |
| `permission denied for table` từ SQL | DB grants | Role/schema/table grants | Quản lý DB authorization |
| App lỗi chỉ sau Compose override | User/mount override | `docker compose config`, `.Mounts` | Sửa effective config, không chỉ base YAML |
| App lỗi chỉ trên Docker Desktop | File sharing/OS ACL | Backend/context/source ownership | Chọn compatible mount/file sharing |
| App lỗi sau đổi Compose project | Volume name/source thay đổi | `compose ls`, `volume ls`, `.Mounts` | Dùng lại đúng volume và owner, không prune |

### 17.1. Bằng chứng tối thiểu cho một ticket

Một báo cáo đủ khả năng tái hiện nên có:

```text
Environment: Engine version + OS/backend + rootless/rootful
Docker context: loại endpoint, daemon host đã redacted
Operation: build / up / run / exec / app write / port bind
Error: nguyên văn lỗi + thời điểm, không kèm credential
Service/container: tên/ID thuộc owner; image tag/digest phù hợp
Effective user: UID/GID + supplementary groups
Target path/operation: open create/read/execute/chown/listen...
Mount: Type, Source (redacted), Destination, RW
File metadata: owner UID/GID, mode, ACL/label khi cần
Security controls: readonly rootfs, SELinux/AppArmor/seccomp/userns
Change history: image/Compose/volume/host permissions vừa thay đổi?
Hypothesis: nguyên nhân kiểm chứng được
Test result: trước/sau trên môi trường có phép
Rollback/owner: rõ ràng
```

Không gửi **Docker inspect toàn bộ**, `.env`/secret file, private keys, full application logs hoặc database contents nếu chưa lọc dữ liệu nhạy cảm.

### 17.2. Những lệnh chỉ đọc hay được dùng

```bash
# Docker API/context:
docker context show
docker version
docker compose ps -a
docker compose logs --tail 80

# Container metadata:
docker container inspect CONTAINER_NAME_OR_ID \
  --format 'User={{.Config.User}} Readonly={{.HostConfig.ReadonlyRootfs}}'
docker container inspect CONTAINER_NAME_OR_ID \
  --format '{{json .Mounts}}'

# Named volume identity:
docker volume inspect VOLUME_NAME

# Với container có shell và có quyền quan sát:
docker exec CONTAINER_NAME_OR_ID id
docker exec CONTAINER_NAME_OR_ID sh -c 'ls -ld /data; test -w /data'
```

Một lệnh `test -w` có thể trả exit code khác 0 mà **không in message**; cần diễn giải cùng quyền thực tế, mount policy và application syscall. Cũng cần phân biệt việc không có `/bin/sh` (distroless) với lỗi app không chạy được.

## 18. Runbook khắc phục có kiểm soát trong môi trường vận hành

### 18.1. Trước thay đổi: xác minh scope và tác động

1. Xác định **đúng Docker daemon/context** và owner của workload.
2. Thu **lỗi gốc nguyên văn**, exit code, thời điểm và operation thất bại.
3. Phân biệt lỗi trước container, lúc exec hay trong application.
4. Kiểm tra **image digest/version**, Compose config sau merge, `.Mounts` và runtime user.
5. Xác định target có phải **writable layer/volume/bind/tmpfs/secret/config**.
6. Lấy file metadata, ACL và LSM denies cần thiết từ **đúng daemon host**.
7. Xác nhận có **business data** hoặc secrets trong source trước khi thay đổi quyền.
8. Có backup/restore hoặc rollback phù hợp, nhất là database volume và production filesystem.

### 18.2. Chọn thay đổi theo loại nguyên nhân

| Nguyên nhân đã xác minh | Thay đổi ưu tiên | Cần tránh |
| --- | --- | --- |
| Thiếu execute bit trong image | `COPY --chmod`/build pipeline chỉnh mode đúng | Chuyển runtime root hoặc privileged |
| Shebang/interpreter/CRLF | Sửa source/line endings/base image | Mở file permissions không liên quan |
| Parent directory không cho UID app ghi | App-owned dedicated directory hoặc group ACL đúng | `chmod -R 777` cả application root |
| Bind host source sai owner | Provision path/ACL đúng trên daemon host | Chown source chưa xác minh owner |
| Existing volume UID lệch | Data migration/init job có backup, hạn chế path | Reset/delete volume production |
| Rootfs readonly nhưng cần scratch | tmpfs/writable submount, sửa path app | Tắt toàn bộ hardening vô điều kiện |
| SELinux/AppArmor denial | Policy/labeling đúng source/action | `--security-opt label=disable` tùy tiện |
| Rootless/userns ID mapping | Provision theo mapped identity hoặc backend hỗ trợ | Chown data-root hay cấp host root |
| BuildKit cache mount | Tạo parent đúng, đặt cache uid/gid/mode | Xóa toàn builder data |
| Secret file read denied | Secret delivery/provisioning đúng user | In secret hoặc mở world-readable vô điều kiện |
| Docker socket denied | Trusted client/runner/host authorization | Chmod socket world writable |
| DB grants denied | Role grants/migrations theo DB owner | Chỉnh Linux file permission |

### 18.3. Kiểm chứng sau thay đổi

Trong staging hoặc một daemon test:

- **Positive test:** Đúng process identity mở/ghi/thực thi **đúng đường dẫn** thành công.
- **Negative test:** Một user/service **không được cấp quyền** tiếp tục bị từ chối; không vô tình mở quyền trên tất cả files/containers.
- **Persistence test:** Recreate container vẫn hoạt động nếu writable path là named volume hoặc nguồn được provision; không phụ thuộc sửa tay layer.
- **Hardening test:** Read-only config, secrets, rootfs và SELinux/AppArmor/seccomp vẫn bật theo thiết kế.
- **Application test:** Healthcheck, API requests, DB transactions và logging vẫn đúng; không chỉ nhìn `docker compose ps` báo `Up`.
- **Rollback test:** Có phương án trở lại image/config/permissions trước nếu lỗi mới xuất hiện.

Khi sửa permissions cho app non-root, “ghi được bằng UID 0” **không phải positive test**. Phải chạy với **cùng UID/GID/namespace và mount source** như process thực sự.

### 18.4. Khôi phục khi đã thay permissions sai

Nếu đã lỡ dùng `chmod -R`/`chown -R` trên volume hoặc source host:

1. Ngừng mở rộng thay đổi; xác định **phạm vi thật sự** đã chạm tới.
2. Không tự tiếp tục lệnh khác để “đảo ngược” nếu chưa biết permissions gốc.
3. Dùng infrastructure config, filesystem metadata backup, audit trail hoặc backup/snapshot có kiểm chứng để khôi phục ACL/owner/mode.
4. Giữ evidence liên quan nếu có nguy cơ rò rỉ dữ liệu hoặc xâm phạm security boundary.
5. Test application và các services **khác** cùng dùng nguồn sau khi khôi phục.

Một phép `chmod -R 755` để “đảo lại 777” có thể khiến **secret files** trở thành executable/readable hoặc làm mất group permissions cần thiết; không phải rollback an toàn theo mặc định.

### 18.5. Không bỏ qua availability và dữ liệu có trạng thái

Nếu sửa quyền trên database volume đang chạy, app có thể gặp lỗi I/O, transaction failures hoặc data corruption nếu change không tương thích. Với production:

- Xem **maintenance window**, owner và incident severity.
- Thực hiện database-aware backup/restore test trước.
- Không chown toàn data dir trong khi DB vẫn đang ghi nếu không có runbook DB/storage rõ ràng.
- Kiểm chứng image major version, PGDATA path và user startup contract.
- Tách lỗi auth/DB grants khỏi lỗi filesystem.

**Một hệ thống hết báo `permission denied` nhưng mất dữ liệu hoặc mở lộ secrets không phải là sửa thành công.**

## 19. Security checklist: sửa lỗi quyền không biến thành cấp quyền quá mức

Khi sửa `permission denied`, rất dễ nhầm giữa **làm cho chương trình chạy** và **duy trì ranh giới tin cậy**. Một thay đổi mở quyền trên host source, Docker socket hoặc secret file có thể khiến những containers/users khác truy cập dữ liệu không thuộc phạm vi họ.

### 19.1. Thiết kế filesystem theo nguyên tắc tối thiểu

| Directory/file | Mục đích | Chính sách nên xem xét |
| --- | --- | --- |
| `/app` hoặc `/usr/local/bin` | Code và executable | Thường không ghi ở runtime, file executable chỉ khi cần |
| `/etc/myapp` | Cấu hình | Read-only mount/file, thay đổi qua deploy pipeline |
| `/run/secrets/...` | Credentials | Read-only, chỉ đúng workload/user được đọc |
| `/tmp` | Scratch files | Writable tmpfs có quota/mode phù hợp nếu cần |
| `/var/lib/myapp` | Application persistent state | Named volume/storage với owner/grants cụ thể |
| `/var/log/myapp` | App-managed log file nếu bắt buộc | Chỉ mở path cần thiết và có rotation/retention |
| stdout/stderr | Container logging | Không cần cấp ghi vào Docker internal log paths |
| `/var/run/docker.sock` | Docker daemon control plane | **Không cấp cho ứng dụng thông thường** |
| Host `/srv/...` bind source | Data do host quản lý | ACL/owner theo owner, không mở chung tràn lan |
| Docker daemon `data-root` | Engine metadata/volumes/image state | Chỉ trusted operators/daemon quản lý |

Đối với app container nên thiết kế:

- **Một runtime UID/GID ít đặc quyền** ổn định theo image contract.
- Các app-writable directories tách khỏi executable/config directories.
- Thư mục state có **volume/storage lifecycle** và backup riêng.
- Secrets và config tách khỏi writable state, không ghi plaintext credentials vào logs.
- Nếu hai services cần chia sẻ data, ưu tiên application API/queue hoặc ACL/group scope nhỏ thay vì dùng chung UID 0.
- Health probes và startup scripts không cần sửa permissions cho cả host.

### 19.2. Kiểm thử “không mở rộng quyền” sau remediation

Giả sử trước đây Service A không đọc được `/data/shared/report.txt` nên bạn cấp thêm group 3000. Kiểm tra:

1. Service A giờ đọc được đúng file/dir cần thiết.
2. Service B không được phép vẫn **không** đọc được sensitive data.
3. Private key/token config vẫn có mode/ACL theo chính sách.
4. Các thư mục khác trên cùng host source **không** bị chown/chmod ngoài ý muốn.
5. Containers khác dùng chung volume không bị thay behavior/UID bất ngờ.
6. Recreate/pull image mới không phá permissions provisioning.
7. Rootless/userns/SELinux không bị disable chỉ để test qua.

Một positive test duy nhất như `touch /data/test` không chứng minh policy còn an toàn; **negative tests** giúp ngăn lỗi cấp quyền rộng.

### 19.3. Lỗi quyền liên quan secrets có thể là dấu hiệu cần điều tra bảo mật

Nếu operator giải quyết lỗi secret bằng cách in plaintext file, gửi output `docker inspect` đầy đủ lên ticket hoặc công khai host path, secrets có thể bị lộ qua:

- Terminal history/session recording và CI logs.
- Docker image layers/build cache khi dùng `ARG`/`ENV` không phù hợp.
- Docker container metadata/environment variables.
- Backup/snapshot của host source hay volume.
- Logging platform/issue tracker/screenshot.

Khi phát hiện secret thật có khả năng bị lộ, quy trình đúng là **xác định scope, rotate/revoke tại issuer, audit access và sửa con đường rò rỉ**; chỉ `chmod` lại file không thu hồi secret đã phát tán.

### 19.4. Phân biệt file permissions với đặc quyền Docker daemon

Nếu một workload có Docker socket rootful, giới hạn UID/GID bên trong container **không đủ** nếu user thực tế vẫn được phép kết nối socket và API chưa bị policy thu hẹp. Daemon có quyền quản lý nhiều host resources.

Vì vậy “chạy Docker CLI trong container sau khi thêm `group_add`” có thể là **cấp quyền hạ tầng**, không phải sửa một lỗi filesystem thuần túy. Không gửi Docker API credentials, SSH private keys hoặc rootful socket đến container internet-facing hoặc CI chạy PR không tin cậy.

### 19.5. Khi nào nên dùng temporary root setup?

Một số images/databases cần **one-time provisioning** để tạo directories với owner đúng, có thể có init container/job được tin cậy thực hiện trước khi workload non-root chạy. Đây là cách tổ chức vận hành khác với **chạy app suốt đời bằng root**.

Chỉ chấp nhận khi:

- Target volume/path **được xác minh sở hữu rõ ràng**.
- Có backup/rollback với stateful data.
- Operations là tối thiểu, có idempotency và không chown bừa toàn volume/host.
- Setup không yêu cầu `--privileged`, host PID, Docker socket hoặc tắt security policies.
- Runtime app sau đó chạy với UID/GID ít quyền và có verification.

Với nhiều môi trường cloud, storage CSI/driver/managed volume có cơ chế cấp permissions riêng; nên ưu tiên khả năng supported thay vì thêm root helper tùy tiện.

## 20. Bài tập vận dụng và tự đánh giá

### Bài tập A — Chọn đúng tầng lỗi

Phân loại các câu sau thành **daemon socket**, **runtime executable**, **filesystem DAC**, **mount read-only**, **LSM/security policy**, **database auth/ACL** hoặc **khác**:

1. `permission denied while trying to connect to Docker daemon socket`.
2. `exec: "/app/start.sh": permission denied`.
3. `mkdir: cannot create directory '/data/x': Read-only file system`.
4. `ERROR: permission denied for table invoices`.
5. `psql: FATAL: password authentication failed`.
6. `chown: /mnt/nfs/data: Operation not permitted`.
7. `exec format error`.
8. `permission denied` khi mở file trên SELinux-enforcing host dù mode cho phép.

**Gợi ý:** (1) daemon, (2) runtime executable, (3) readonly mount, (4–5) DB authorization, (6) remote storage/userns privilege, (7) binary/interpreter, (8) LSM sau khi loại trừ DAC.

### Bài tập B — Sửa permissions của image nhưng không sửa host source

Image có:

```dockerfile
RUN mkdir -p /app/cache && chown 10001:10001 /app/cache
USER 10001:10001
```

Compose có:

```yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - ./cache:/app/cache
```

Trên Linux host, `./cache` thuộc UID 0, mode `0755`. API vẫn không ghi được. Vì sao? Nêu **từng bước quan sát** trước khi sửa và hai phương án remediation ít quyền hơn chạy root. Đường dẫn `./cache` thuộc máy nào khi Docker context remote?

### Bài tập C — Execute bit và CRLF

Một file `start.sh` có mode `0644` và dòng đầu `#!/bin/sh`. Dockerfile dùng:

```dockerfile
COPY start.sh /app/start.sh
ENTRYPOINT ["/app/start.sh"]
```

1. Lỗi nào có thể xảy ra?
2. `COPY --chmod=0755` giải quyết phần nào?
3. Nếu file có CRLF hoặc image thiếu `/bin/sh`, cần kiểm tra thêm gì?
4. Nếu Compose bind mount `/app` từ host, Dockerfile `--chmod` còn kiểm soát file runtime không?
5. Vì sao không nên dùng privileged container để giải quyết?

### Bài tập D — Xác định non-root UID/GID phù hợp

Container process UID 10001/GID 10001 cần ghi vào `/shared` thuộc UID 2000/GID 3000, mode `2770`. Cần thiết kế supplementary group nào? Kiểm tra `id -G`, user namespaces, ACL và umask ra sao? Nếu service khác cũng là group 3000, phải giới hạn quyền truy cập những directory nào?

### Bài tập E — Named volume tồn tại qua recreate

Service đã chạy trước đó với UID 1000, volume `appdata` chứa files thuộc UID 1000. Bản release mới chuyển sang UID 10001. Service báo không ghi được.

Hãy lập kế hoạch migrate ownership có backup/maintenance window; phân biệt sửa ownership **ở image** với **nội dung volume hiện có**. Vì sao không xóa volume và không chạy `chown -R` trên daemon data-root?

### Bài tập F — Read-only rootfs vẫn cần file tạm

Một API cần ghi `/tmp/upload.tmp`, trong khi rootfs `read_only: true`. Thiết kế một tmpfs mount giới hạn size/mode phù hợp và giải thích khác biệt `EROFS` với `EACCES`. Nếu file cần tồn tại qua restart, vì sao tmpfs không phải lựa chọn đúng?

### Bài tập G — `permission denied` với Compose secret

Service dùng:

```yaml
services:
  worker:
    image: example/worker:1.0
    user: "10001:10001"
    secrets: [api_key]
secrets:
  api_key:
    file: ./secrets/api_key.txt
```

Host file mode `0600`, thuộc user khác. Worker không đọc được `/run/secrets/api_key`. Hãy mô tả giới hạn của `uid/gid/mode` với Compose local `file:` source, cách kiểm tra không in plaintext, và một chiến lược secret provisioning hỗ trợ non-root user với IAM/ACL phù hợp.

### Bài tập H — SELinux và NFS không giống nhau

Hai host đều có bind directory mode `0770`; một host dùng SELinux ext4, host kia dùng NFS root-squash. App không ghi được ở cả hai.

Những phép thử **khác nhau** nào cần làm? Vì sao `:Z`/`:z` không phải thuốc chữa NFS root-squash, và `chown` root trong container không chắc được server NFS chấp nhận?

### Bài tập I — Quyền trên Docker socket

Developer muốn dùng Docker CLI trong CI job nhận PR không tin cậy. CI job bị từ chối ở `/var/run/docker.sock`, operator đề xuất `chmod 666`.

Phân tích trust boundary và nguy cơ đối với rootful daemon. Đề xuất isolated runner, rootless builder hoặc trusted deploy pipeline thay thế. Tại sao `:ro` khi mount socket vẫn có thể cấp quyền Docker API vượt quá mong muốn?

### Bài tập J — Docker Desktop và remote Docker

Một developer thấy thư mục `./uploads` trên laptop thuộc mình nhưng container trên remote Linux host báo permission denied khi ghi `/app/uploads`.

Phân biệt client working directory, effective Compose bind source và daemon host path. Cần xem Docker context, `docker compose config`, `.Mounts` và metadata ở đâu? Vì sao kiểm tra `ls -l ./uploads` trên laptop không đủ?

### Bài tập K — BuildKit cache và `USER`

Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22
RUN addgroup -g 10001 app && adduser -D -u 10001 -G app app
USER 10001:10001
RUN --mount=type=cache,target=/home/app/.cache \
    sh -c 'echo cached > /home/app/.cache/file'
```

Build thất bại vì cache directory không writable. Nêu cách kiểm tra parent paths và cache ownership, dùng các tùy chọn `uid`, `gid`, `mode` phù hợp; giải thích tại sao sửa `services.api.user` trong Compose không ảnh hưởng Dockerfile `RUN`. Nếu cache đã được tạo bởi build khác, cần kiểm tra những yếu tố gì trước khi reset?

### Bài tập L — Privileged port là lớp quyền nào?

Một server trong container chạy UID 10001 cần lắng nghe port 80. Hệ thống báo `bind: permission denied`. Một developer cho rằng cần `chmod 777 /var/run`. Hãy phản biện và đề xuất dùng port 8080 bên trong container, publish/ingress ở host khi phù hợp; phân biệt quyền bind low port, rootless host port publishing và `address already in use`.

### Bài tập M — SQL permission khác Linux file permission

Ứng dụng kết nối được PostgreSQL nhưng truy vấn `SELECT * FROM invoices` báo:

```text
ERROR: permission denied for table invoices
```

Cần điều tra ở **database role/schema/table grants**, không phải chmod PostgreSQL volume. Một sửa lỗi ít quyền sẽ cấp những privileges nào và cách kiểm tra như thế nào? Vì sao không cho runtime app superuser chỉ để SELECT thành công?

### Bài tập N — Khả năng phục hồi sau recreate

Operator `docker exec` vào container đang chạy rồi sửa mode `/app/data` và thấy app hoạt động. Sau `docker compose down`/`up`, lỗi quay lại.

Hãy kiểm tra `/app/data` thuộc writable layer, named volume hay bind source. Với từng trường hợp, thay đổi permissions sẽ có lifecycle khác nhau thế nào? Đề xuất phương án **đưa remediation vào Dockerfile, provisioning hoặc infrastructure config** thay vì sửa tay trên instance.

### Bài tập O — Kiểm tra negative access

Team sửa permission cho API `reader` có thể ghi vào `/shared` nhưng vô tình làm token file `/shared/keys/private.pem` đọc được bởi mọi container.

Thiết kế positive/negative tests: đúng UID/GID/service được quyền ghi một directory, service khác bị từ chối đọc private key, config vẫn read-only, runtime không có Docker socket. Cần log/backup gì để chứng minh phạm vi ACL đã được sửa đúng?

### Bài tập P — Viết runbook 10 bước

Một production API trên Docker Compose đột ngột báo `permission denied` khi ghi `/var/lib/myapp/state.db`, trước đó đã chạy bình thường.

Hãy trình bày đầy đủ:

1. Context/daemon/owner của project.
2. Bằng chứng lỗi gốc, logs và thời điểm.
3. Runtime user và supplementary groups.
4. Effective Compose model, image digest và thay đổi gần nhất.
5. `.Mounts`: `Type`, `Source`, `Destination`, `RW`.
6. Metadata host/volume ACL/SELinux/userns/driver.
7. Storage quota, read-only state và lỗi `EROFS`/`ENOSPC` nếu liên quan.
8. Backup, scope và change approval trước khi sửa.
9. Một thay đổi **nhỏ nhất có thể** trên đúng owner/path.
10. Positive + negative tests, recreate test, rollback và tài liệu hóa.

Nêu vì sao `chmod -R 777`, `--privileged`, rootful Docker socket hoặc xóa volume không phải bước chẩn đoán phù hợp.

### Bài tập Q — Phân loại đúng/sai

| Nhận định | Đánh giá |
| --- | --- |
| “`permission denied` luôn do container chạy non-root.” | **Sai** |
| “Docker client bị chặn socket là lỗi xảy ra trước runtime filesystem của app.” | **Đúng** |
| “Một file script mode `0644` có thể thất bại khi được dùng làm exec-form ENTRYPOINT.” | **Đúng** |
| “`COPY --chown` sửa ownership của mọi host bind mount lúc chạy.” | **Sai** |
| “`--read-only` có thể khiến UID 0 cũng không ghi được vào rootfs.” | **Đúng** |
| “Named volume cũ tự đồng bộ permissions mới từ image sau mỗi deploy.” | **Sai** |
| “Directory write permission khác file write permission.” | **Đúng** |
| “`group_add` có thể cấp supplementary group, nhưng không thay SELinux/ACL/userns mapping.” | **Đúng** |
| “`chmod 777` là best practice khi API không ghi được DB volume.” | **Sai** |
| “AppArmor/SELinux có thể từ chối dù mode bits trông hợp lệ.” | **Đúng** |
| “Root trong container luôn là root trên NFS server.” | **Sai** |
| “Một Docker Compose secret lấy từ file host được tự mã hóa at rest.” | **Sai** |
| “`read_only: true` tự làm tất cả volumes chỉ đọc.” | **Sai** |
| “Có Docker socket mount `:ro` thì API chỉ nhận HTTP GET.” | **Sai** |
| “`exec format error` phải được giải quyết bằng chmod.” | **Sai** |
| “DB `permission denied for table` là lỗi SQL privileges.” | **Đúng** |
| “Phải kiểm tra cả positive và negative tests sau sửa quyền.” | **Đúng** |

### Rubric tự đánh giá

| Năng lực | Bằng chứng đạt |
| --- | --- |
| Phân loại lỗi | Tách socket, runtime exec, filesystem, policy, DB ACL |
| Error codes | Nhận diện EACCES/EPERM/EROFS/ENOENT/ENOEXEC/ENOSPC |
| Docker context | Biết lệnh Docker đang điều khiển daemon nào |
| Identity | Hiểu UID/GID, supplementary groups, ACL và parent search |
| Build/runtime | Phân biệt Dockerfile `USER`/`COPY --chown` với Compose `user` |
| Mount semantics | Đọc `.Mounts.Type/Source/Destination/RW` |
| Storage lifecycle | Biết writable layer, volume và bind source có owner/lifecycle riêng |
| Read-only policies | Biết đặt writable paths hẹp mà giữ hardening |
| LSM/userns | Không chữa SELinux/rootless/NFS bằng chmod đại trà |
| Scripts | Phân tích execute bit, shebang, CRLF, noexec, image platform |
| CI/BuildKit | Khắc phục build-time errors ở build stage |
| Security | Không cấp privileged/socket/root quá mức để chữa lỗi |
| Thực hành | Hoàn thành ba lab dùng dummy data, không chạm production |
| Operations | Có runbook, rollback, positive/negative tests và data backup |

## 21. Checklist trước khi đánh dấu lỗi đã khắc phục

Đây là checklist dùng trong code review, change request và incident ticket. Một mục chỉ nên được đánh dấu PASS khi có **bằng chứng từ đúng daemon, process, mount và backend**.

| Nhóm kiểm tra | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| Context | CLI đã nhắm đúng Docker daemon/host? | `docker context show`, Engine info |
| Lớp lỗi | Lỗi từ client, daemon, runtime, app hay backend ngoài? | Logs, exact error, operation |
| Errno | EACCES, EPERM, EROFS, ENOENT, ENOEXEC hay ENOSPC? | Error string/syscall/timestamp |
| Image | Có thay Dockerfile/ENTRYPOINT/architecture? | Image digest, build logs |
| Entrypoint | Execute bit, shebang, interpreter, CRLF/noexec hợp lệ? | Source/image inspection |
| Effective user | Process thật dùng UID/GID/supplementary groups nào? | `id`, process metadata |
| Parent paths | Mọi directory cần đi qua có search permission? | `stat`, `namei`, ACL |
| Mount type | Path là volume, bind, tmpfs, secret/config hay writable layer? | `docker inspect .Mounts` |
| Mount RW | Rootfs hay target được mount read-only? | Inspect readonly rootfs và `RW` |
| Owner | Source thuộc ai và người nào có quyền thay đổi? | Host/volume owner metadata |
| SELinux | Có AVC denial/context mismatch không? | SELinux policy + audit |
| AppArmor/seccomp | Security profiles có chặn hành động không? | Runtime config + audit |
| Rootless/userns | Container UID ánh xạ ra host thế nào? | Daemon mode, ID mappings |
| Remote backend | Docker Desktop/NFS/SMB/cloud storage có ACL khác không? | Storage/OS/driver evidence |
| BuildKit | Lỗi build cache/source/secret hay runtime? | Builder logs, Dockerfile order |
| DB/application ACL | Error có thực sự từ SQL/HTTP/registry auth không? | Dependency logs/status |
| Scope | Chỉ path/volume/service cần thiết được sửa? | Change diff và owner |
| Durability | Không phá dữ liệu thật và có backup/rollback? | Backup/restore report |
| Positive test | Đúng process được phép thao tác thành công? | Test dưới đúng UID/GID |
| Negative test | Workloads không được cấp quyền vẫn bị từ chối? | Access-denial checks |
| Recreate test | Permissions còn đúng sau recreate/restart? | Deploy rehearsal |
| Secrets | Không ghi plaintext vào image/logs/ticket? | Redaction/scanning |
| Incident audit | Có log nguyên nhân và remediation để ngăn tái phát? | Ticket, policy, CI regression test |

### 21.1. Một checklist thực hành rút gọn

```text
[ ] Lỗi xảy ra ở lớp nào?
[ ] Docker client đang trỏ đúng daemon?
[ ] Process thực thi có UID/GID nào?
[ ] Path có thuộc mount không? Type/Source/Destination/RW?
[ ] Parent execute/search bits, owner/group/ACL đúng chưa?
[ ] Rootfs/mount có read-only, tmpfs/noexec/quota không?
[ ] SELinux/AppArmor/seccomp/rootless/userns/NFS có liên quan không?
[ ] Buildtime image permission khác runtime bind/volume không?
[ ] Thay đổi nhỏ nhất và rollback đã được phê duyệt?
[ ] Positive/negative tests với dữ liệu giả hoặc staging đạt?
[ ] Dữ liệu, secrets, volume và host vẫn an toàn?
[ ] Sửa lỗi đã được encode vào image/Compose/provisioning, không chỉ docker exec?
```

### 21.2. Bốn điều kiện của một remediation hoàn chỉnh

Một sửa lỗi nên đạt đồng thời:

1. **Functionality:** tác vụ cần thiết chạy/ghi thành công.
2. **Least privilege:** không mở thêm quyền cho users/services không có nhu cầu.
3. **Persistence:** remediation còn hiệu lực sau recreate/redeploy, phù hợp lifecycle của image/volume/bind.
4. **Recoverability:** có backup/audit/rollback, không đánh đổi an toàn dữ liệu hoặc secrets.

Nếu chỉ đạt điều (1) bằng cách cấp `--privileged`, root hoặc `0777`, bản chất nguyên nhân và ranh giới bảo mật có thể chưa được giải quyết.

## 22. Kết luận

Trong Docker, **`permission denied` không phải một lỗi duy nhất**. Docker CLI có thể bị chặn ở **daemon API socket**; OCI runtime có thể không thực thi được entrypoint; process non-root có thể không ghi được một directory; bind mount có thể **che quyền của file trong image**; volume cũ có thể giữ ownership khác sau deploy; `read_only: true` có thể làm rootfs từ chối ghi; SELinux/AppArmor/seccomp, rootless/userns, NFS ACL hay Docker Desktop file-sharing còn bổ sung những ranh giới khác.

Phương pháp chẩn đoán đáng tin là:

```text
Xác định nơi phát lỗi và errno
    ↓
Kiểm tra Docker daemon/context và container state
    ↓
Xác định UID/GID + file/parent ACL + mounts + security policy
    ↓
Tái hiện với dummy data trên môi trường được phép
    ↓
Sửa đúng artifact, path hoặc policy với quyền tối thiểu
    ↓
Kiểm chứng positive + negative + recreate + backup/rollback
```

**Đừng dùng `--privileged`, chmod 777, rootful Docker socket hay xóa volume như phương án chữa lỗi quyền mặc định.** Một sửa lỗi thành công phải giúp ứng dụng thực hiện đúng công việc, **không mở lộ credentials hoặc dữ liệu của service khác**, không làm hỏng database và tiếp tục có hiệu lực khi container được tạo lại.

Ở lớp Dockerfile, chuẩn bị `USER`, `COPY --chown`/`--chmod`, parent directories và entrypoint chính xác. Ở lớp runtime, kiểm tra **`docker inspect .Mounts`** và quyền thực tế của named volume/bind source thay vì đoán từ path trong container. Ở lớp hệ điều hành, xác minh SELinux/AppArmor/userns/NFS/Windows semantics. Ở lớp ứng dụng, đừng nhầm SQL/HTTP authorization với Linux filesystem permissions. Sau cùng, đưa remediation vào **image, Compose/provisioning và CI regression tests**, không dựa trên những thao tác `docker exec chmod` thủ công không bền vững.

## Tài liệu tham khảo

Các liên kết dưới đây dùng để kiểm chứng hành vi theo Docker Engine, Compose, Dockerfile frontend, OS và storage driver **đang triển khai**. Khi nâng cấp phiên bản, cần kiểm tra tài liệu tương ứng trước khi áp dụng một cách sửa quyền.

- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): quyền của Docker daemon, rootful control plane và bảo vệ Docker API.
- [Docker Docs — Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): Unix socket, SSH, TLS, remote daemon access và quyền client.
- [Docker Docs — Linux post-installation steps](https://docs.docker.com/engine/install/linux-postinstall/): nhóm Docker và hệ quả đặc quyền khi cho người dùng kết nối daemon rootful.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `USER`, `WORKDIR`, `ENTRYPOINT`, `COPY --chown`, `COPY --chmod` và build-time filesystem.
- [Docker Docs — Docker run reference](https://docs.docker.com/reference/cli/docker/container/run/): `--user`, mounts, `--read-only`, capabilities và options runtime.
- [Docker Docs — Docker exec reference](https://docs.docker.com/reference/cli/docker/container/exec/): thực thi chương trình trong container và chọn user.
- [Docker Docs — Docker inspect reference](https://docs.docker.com/reference/cli/docker/inspect/): `Mounts`, `Config.User`, `HostConfig`, `State` và runtime metadata.
- [Docker Docs — Docker container diff](https://docs.docker.com/reference/cli/docker/container/diff/): những thay đổi ở container filesystem so với image.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host source, container target, `readonly`, SELinux `z`/`Z`, mount obscuring và remote daemon.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): named/anonymous volumes, permissions, mount behavior và lifecycle.
- [Docker Docs — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): scratch filesystem, size/mode và lifetime.
- [Docker Docs — Compose services reference](https://docs.docker.com/reference/compose-file/services/): `user`, `group_add`, `read_only`, `security_opt`, `cap_drop`, `volumes`, `tmpfs`, `secrets`.
- [Docker Docs — Compose volumes reference](https://docs.docker.com/reference/compose-file/volumes/): top-level volume resources, driver, project scope và `external`.
- [Docker Docs — Compose secrets reference](https://docs.docker.com/reference/compose-file/secrets/): top-level secret sources `file`, `environment`, `external`.
- [Docker Docs — Manage secrets securely in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/): secret file mounts, `/_FILE` convention và bảo vệ thông tin nhạy cảm.
- [Docker Docs — Compose config](https://docs.docker.com/reference/cli/docker/compose/config/): cấu hình sau merge, interpolation và việc giải quyết relative paths.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): daemon/user namespaces và các giới hạn về permissions, resource/network.
- [Docker Docs — User namespace remapping](https://docs.docker.com/engine/security/userns-remap/): UID/GID host mapping và tác động lên bind source/ownership.
- [Docker Docs — AppArmor security profiles](https://docs.docker.com/engine/security/apparmor/): profile/denial và quan sát policy trên Linux.
- [Docker Docs — Seccomp security profiles](https://docs.docker.com/engine/security/seccomp/): giới hạn syscalls và nguyên tắc không tắt profile tùy tiện.
- [Docker Docs — BuildKit cache mounts](https://docs.docker.com/build/cache/optimize/): `RUN --mount=type=cache`, cache lifecycle và tối ưu build.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): `RUN --mount=type=secret` và phân biệt build-time/runtime secrets.
- [Docker Docs — Docker Desktop Settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/): filesystem/file sharing, backend và giới hạn platform.
- [Docker Docs — Docker Engine storage overview](https://docs.docker.com/engine/storage/): image layers, container writable layer, mount types và persistence.
- [OWASP — Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html): least privilege, non-root containers, Docker socket và hardening.
- [Linux man-pages — chmod(2)](https://man7.org/linux/man-pages/man2/chmod.2.html): file mode/permission semantics.
- [Linux man-pages — credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html): Linux UID/GID, supplementary groups và process credentials.
- [Linux man-pages — path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html): directory search/traversal permission trong đường dẫn.
- [Linux man-pages — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): giới hạn đặc quyền theo Linux capabilities.
