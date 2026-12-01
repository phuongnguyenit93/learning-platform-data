# Ngăn nâng quyền mới và áp dụng hệ thống tệp chỉ đọc

Một container API hoạt động bình thường với image đã được kiểm thử, nhưng một endpoint có lỗi cho phép thực thi lệnh ngoài ý muốn. Nếu tiến trình đó chạy với quyền rộng, có thể ghi đè file cấu hình, tạo script vào thư mục hệ thống hoặc lợi dụng chương trình có bit set-user-ID để cố tăng quyền. Nếu container có quyền ghi trên toàn root filesystem, kẻ tấn công còn có thêm chỗ để sửa chương trình, cài công cụ hoặc thay đổi trạng thái runtime.

Hai biện pháp hardening hữu ích trên Docker Linux là **ngăn tiến trình nhận đặc quyền mới khi thực thi chương trình** (`no-new-privileges`) và **chạy root filesystem ở chế độ chỉ đọc** (`--read-only` hoặc Compose `read_only: true`). Chúng giảm một số con đường leo thang và thay đổi filesystem, nhưng **không biến container thành sandbox tuyệt đối**. Tiến trình vẫn có thể sử dụng các quyền đã được cấp, truy cập mạng, khai thác lỗi ứng dụng và ghi vào những mount còn writable.

Bài thuộc chương **Bảo mật container** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, với mục tiêu hiểu Docker Engine, image/container, mạng, volume, Dockerfile/BuildKit/Compose, resource limits và bảo mật vận hành. Trọng tâm ở đây là **cơ chế, giới hạn, cấu hình thực thi, bằng chứng kiểm tra và cách kết hợp hai lớp bảo vệ với quyền tối thiểu**.

## 1. Xác định mối đe dọa và mục tiêu bảo vệ

Hãy xét một API trong container:

```text
Internet → reverse proxy → API container → database
                               |
                               +→ /data (volume)
                               +→ /tmp (temporary)
                               +→ image root filesystem
```

Sau một lỗi input validation hoặc remote code execution (RCE), tiến trình API có thể làm những việc **mà chính UID/GID, capabilities, mounts và mạng của nó cho phép**. Một số hoạt động cần hạn chế:

- Thực thi chương trình có setuid/setgid hoặc file capabilities để đạt quyền mạnh hơn tiến trình gốc.
- Sửa `/app`, `/etc`, `/usr`, cài script hoặc thay executable nếu filesystem và quyền cho phép.
- Lạm dụng thư mục tạm để lưu file độc hại, ghi dữ liệu vượt quota hoặc tăng áp lực memory.
- Đọc secret hoặc volume mà ứng dụng đang có quyền.
- Truy cập dịch vụ khác qua mạng nếu network policy và credentials cho phép.

Mục tiêu của hai cơ chế:

| Biện pháp | Đường tấn công được giảm | Không tự ngăn được |
| --- | --- | --- |
| `no-new-privileges` | Nhận thêm quyền qua một số cơ chế `execve`, đặc biệt setuid/setgid và file capabilities | Các quyền tiến trình **đã có**, lỗi kernel, ghi volume, request mạng |
| Root filesystem readonly | Ghi/sửa/xóa file thuộc rootfs image/container | Ghi vào volumes/tmpfs còn writable, ghi vào DB ngoài container |
| `USER` non-root | Giảm quyền filesystem và một số tác vụ mặc định | Lộ secret user đọc được, lỗi ứng dụng, mount cho quyền rộng |
| `--cap-drop` | Loại bỏ Linux capabilities không cần thiết | Quyền qua UID/file ACL và những nguồn đặc quyền khác |
| seccomp/LSM | Giảm các syscall/hoạt động mà policy cho phép | Cấu hình quyền logic ở tầng API/database |
| Giới hạn network | Giảm reachability tới endpoints không cần | Lỗi phân quyền trên endpoint vẫn được phép truy cập |

**Phòng vệ nhiều lớp** có giá trị vì một lớp có thể bị cấu hình sai hoặc không bao trùm toàn bộ đường tấn công.

## 2. `no_new_privs` là gì ở cấp Linux?

Linux có thuộc tính **`no_new_privs`** gắn với luồng thực thi (thread). Khi bật, kernel cam kết một lần `execve()` về sau sẽ **không cấp thêm đặc quyền mà tiến trình không thể có trước khi `execve()`** theo cơ chế được kernel hỗ trợ.

Các điểm quan trọng:

1. Giá trị được kế thừa qua fork/clone và qua `execve`.
2. Sau khi được bật cho thread, cờ này **không thể tự tắt** theo cơ chế Linux thông thường.
3. Một executable setuid/setgid không thể dùng việc exec để nâng effective UID/GID theo cách thường xảy ra nếu điều đó làm tăng đặc quyền.
4. File capabilities cũng không được dùng để cấp quyền mới qua exec theo cách trái với bảo đảm của `no_new_privs`.
5. Một số quy tắc của Linux Security Modules (LSM) cũng không được phép trở nên ít hạn chế hơn chỉ nhờ exec khi cờ này có hiệu lực.

Sơ đồ khái niệm:

```mermaid
flowchart TD
    P["Process hiện có với UID/GID và capabilities"] --> E["execve chương trình khác"]
    E --> N{"no_new_privs bật?"}
    N -->|Không| X["Kernel xét setuid/setgid, file capabilities và policy"]
    N -->|Có| B["Không được nhận thêm đặc quyền qua exec"]
    X --> O["Process mới theo cơ chế kernel"]
    B --> O
```

Điều kiện **“không có đặc quyền mới”** khác với **“không còn đặc quyền nào”**. Nếu process đã chạy với UID 0 hoặc đã sở hữu một capability mạnh, cờ này **không tự xóa** quyền hiện có.

### Vì sao tên có thể gây nhầm?

`no-new-privileges` không có nghĩa mọi syscall cần quyền đều bị cấm. Nó chỉ ràng buộc khả năng **tăng đặc quyền do thực thi chương trình**, không thay chính sách quyền đầy đủ cho toàn bộ vòng đời process. Đây là một lớp bảo vệ đặc biệt có ích khi ứng dụng bị dụ chạy một executable lạ hoặc một công cụ có setuid.

## 3. Cách bật no-new-privileges bằng Docker CLI

Với Linux containers trên Docker Engine hỗ trợ:

```bash
docker run --rm \
  --security-opt no-new-privileges:true \
  alpine:3.21 \
  sh -c 'echo "no-new-privileges requested"'
```

Cờ `--security-opt` truyền cấu hình bảo mật cho container. Dạng:

```text
no-new-privileges:true
```

yêu cầu OCI runtime/Linux áp dụng thuộc tính `no_new_privs` cho tiến trình container theo khả năng hỗ trợ.

Một số ví dụ tài liệu/lệnh dùng dạng không kèm giá trị:

```bash
--security-opt no-new-privileges
```

Khi chuẩn hóa runbook, nên chọn cú pháp tương thích với phiên bản Engine/CLI thực tế và **kiểm chứng hiệu lực** thay vì suy luận chỉ từ lệnh đã gõ.

### Xác minh cấu hình Engine nhận được

Với container **còn tồn tại**:

```bash
docker container inspect --format \
  '{{json .HostConfig.SecurityOpt}}' \
  CONTAINER_NAME
```

Kết quả được kỳ vọng có phần tử tương ứng với `no-new-privileges` theo cách Engine biểu diễn. Đây là bằng chứng **cấu hình đã được truyền**, chưa thay việc xác minh trạng thái kernel của process.

### Xác minh trên Linux qua `/proc`

Nếu container cho phép đọc procfs:

```bash
docker exec CONTAINER_NAME sh -c \
  "grep '^NoNewPrivs:' /proc/1/status"
```

Ví dụ khi có hiệu lực:

```text
NoNewPrivs:	1
```

`1` là cờ bật cho **thread/process được quan sát**; ở đây ta đọc tiến trình PID 1 trong container. `0` biểu thị không bật cho đối tượng đó. Cần kiểm tra đúng process; không dùng kết quả từ một process debug khác rồi tự suy ra mọi thread đều có trạng thái giống hệt.

**Lưu ý:** `/proc/1/status` không phải một API portable cho Windows containers. Với image distroless không có `sh`/`grep`, thu bằng chứng qua công cụ quan sát thích hợp hoặc một image lab khác; **không thêm shell vào production image** chỉ để chạy một lệnh.

## 4. Những gì no-new-privileges **không** thực hiện

### Không hạ UID root thành non-root

```bash
docker run --rm \
  --security-opt no-new-privileges:true \
  alpine:3.21 id
```

Nếu image mặc định chạy UID 0, `id` vẫn có thể báo `uid=0(root)`. Cờ bảo mật không tự đặt `USER`.

Vì vậy, với workload không cần root, hãy kết hợp:

```bash
--user 10001:10001
--security-opt no-new-privileges:true
```

và chuẩn bị filesystem/mount permissions để tiến trình non-root vẫn hoạt động.

### Không xóa capabilities đã có

Ví dụ `CAP_NET_ADMIN` hoặc `CAP_SYS_ADMIN` được cấp do cấu hình runtime không bị loại bỏ chỉ vì bật no-new-privileges. Muốn giới hạn capabilities phải dùng cơ chế capability set:

```bash
--cap-drop=ALL
```

sau đó chỉ bổ sung capability thực sự cần, qua quy trình đánh giá bảo mật.

### Không chặn đọc secret, kết nối mạng hoặc ghi volume

Một process có sẵn quyền đọc token trong `/run/secrets`, gửi HTTP tới API nội bộ hoặc ghi vào `/data` vẫn có thể làm như vậy nếu các kiểm soát khác cho phép. `no-new-privileges` không thực hiện:

- Authentication/authorization của HTTP API.
- Mã hóa dữ liệu hay TLS/mTLS.
- Cách ly network service-to-service.
- Readonly filesystem.
- Giới hạn CPU/RAM/I/O.
- Quản lý quyền Docker socket.

### Không chặn mọi kỹ thuật leo thang

Một lỗi kernel, container runtime hoặc cấu hình daemon đặc quyền có thể tạo các đường tác động không bị kiểm soát chỉ bởi thuộc tính `no_new_privs`. Cần security patching, seccomp, LSM, namespace isolation, runtime rights, network restrictions và audit.

**Đặc biệt:** không gắn `/var/run/docker.sock` vào container không tin cậy chỉ vì đã bật `no-new-privileges`. Quyền gửi lệnh tới Docker API có thể dẫn tới các thao tác rất mạnh trên Engine/host.

## 5. Quan hệ với setuid, setgid, file capabilities và `sudo`

Các chương trình trên Linux có thể được cấu hình để thực hiện một số thao tác với quyền khác người gọi:

- **setuid bit:** có thể khiến executable chạy với effective UID của chủ file.
- **setgid bit:** tương tự ở phạm vi group.
- **File capabilities:** cấp một tập quyền kernel cụ thể khi chạy executable theo các quy tắc capability.
- **`sudo`/`su`:** thường dựa vào các cơ chế quyền, policy và cấu hình hệ thống để chuyển danh tính hoặc thực thi lệnh đặc quyền.

Khi bật `no_new_privs`, một tiến trình không có đặc quyền **không thể trông cậy vào việc exec một binary setuid-root để nhận thêm quyền root**. Vì vậy một số workflow dựa trên `sudo` hoặc privileged helper có thể lỗi hoặc không còn có hiệu quả nâng quyền như trước.

Đây là hành vi bảo vệ **đúng mục đích**, không phải lỗi phải sửa bằng cách tắt cờ trên mọi container. Nếu ứng dụng thực sự cần một privileged operation:

1. Đánh giá xem nó có thể thực hiện ở **build time** hoặc init job được kiểm soát thay vì runtime không.
2. Đặt helper ở service riêng, có quyền/khả năng truy cập được giới hạn và xác thực.
3. Tránh cấp `--privileged` cho toàn ứng dụng.
4. Nếu phải có ngoại lệ, ghi lại threat model, phạm vi và kiểm thử.

Không cần tự tạo một setuid-root shell trong lab để chứng minh bảo vệ: có thể **quan sát trực tiếp `NoNewPrivs: 1`** và kết hợp với các kiểm thử âm tính về filesystem/UID.

## 6. `--read-only`: Docker đặt root filesystem ở trạng thái nào?

Với Linux containers:

```bash
docker run --rm --read-only alpine:3.21 \
  sh -c 'echo "root filesystem requested readonly"'
```

Docker cấu hình root filesystem của container ở chế độ **không cho ghi**. Trong cấu hình storage driver thông dụng, code/binary/config trong image và phần rootfs không còn là chỗ ghi tự do cho process.

Ví dụ một tiến trình cố tạo file:

```sh
touch /etc/should-not-exist
```

khi rootfs readonly thường nhận lỗi:

```text
Read-only file system
```

Trạng thái readonly này giúp ngăn sửa một số file trong root filesystem khi runtime bị chiếm quyền hoặc có bug ghi nhầm đường dẫn. Nó cũng làm các yêu cầu ghi **không được dự kiến trước** lộ ra sớm thay vì âm thầm tạo file.

### Readonly rootfs không đồng nghĩa mọi path readonly

Docker có thể gắn các mount khác **lên trên các path của root filesystem**:

```text
/                 ← root filesystem readonly
├── /app          ← code trong image, readonly
├── /etc          ← config trong image, readonly
├── /data         ← named volume writable nếu được cấu hình như vậy
├── /tmp          ← tmpfs writable nếu được cấu hình như vậy
└── /run/secrets  ← mount bí mật, quyền theo cơ chế cấp secret
```

Điều này là thiết kế có chủ đích: một ứng dụng vẫn cần có thể ghi dữ liệu tạm hoặc trạng thái bền **ở đúng những vị trí được cho phép**.

## 7. Vì sao filesystem readonly làm giảm rủi ro?

Một root filesystem writable có thể cho phép process đủ quyền:

- Thay đổi file config runtime.
- Ghi đè script/module thuộc đường dẫn tìm kiếm.
- Tạo file thực thi hoặc công cụ trong hệ thống file.
- Cài package, sửa cron/service files hoặc để lại dấu vết bám trụ ở writable layer.
- Vô tình ghi log/cache hoặc file download lên layer không bền.

Khi rootfs readonly, các thao tác ghi kiểu đó vào rootfs bị chặn, **kể cả khi file có permission mode trông cho phép ghi**. Đây là một ranh giới mount-level, khác với quyền owner/group/mode của từng file.

### Những giới hạn phải nhớ

- Process vẫn có thể ghi vào **writable named volumes, bind mounts, tmpfs**.
- Rootfs readonly **không khiến mã độc không thể chạy** nếu process đã có quyền thực thi code/binary có sẵn hoặc nạp mã từ nơi khác.
- Linux kernel, mạng, IPC, process memory, secrets và Docker API nằm ngoài phạm vi bảo vệ trực tiếp của rootfs readonly.
- Dữ liệu cần lưu trong volume vẫn có nguy cơ bị xóa/ghi đè nếu application credentials cho phép.
- Một bind mount từ host có thể mở đường chỉnh dữ liệu quan trọng của host nếu source và quyền quá rộng.

**Kết luận đúng:** `--read-only` giảm **bề mặt ghi vào filesystem gốc**, không phải chế độ “mọi hành động của process đều chỉ đọc”.

## 8. Phân biệt filesystem readonly với `:ro` trên volume

So sánh ba cấu hình:

```bash
docker run --read-only IMAGE
```

```bash
docker run --mount type=volume,src=app-data,dst=/data,readonly IMAGE
```

```bash
docker run --mount type=bind,src=/srv/config,dst=/etc/app,readonly IMAGE
```

| Cấu hình | Bảo vệ chính | Có thể vẫn ghi nơi nào? |
| --- | --- | --- |
| `--read-only` | Root filesystem | Writable mounts đã cấp |
| Named volume `readonly` | Volume được mount tại target | Rootfs nếu không bật `--read-only`, các mounts khác |
| Bind mount `readonly` | Host path được gắn vào container ở chế độ chỉ đọc | Những path ngoài mount nếu được cấp ghi |
| `--tmpfs /tmp` | Tạo một vùng ghi tạm phù hợp | `/tmp` vẫn writable dù rootfs readonly |
| `USER 10001` | Giới hạn quyền qua UID/GID | Các path user sở hữu hoặc group cho phép |

Với cấu hình an toàn, có thể kết hợp **rootfs readonly + config/secret mounts readonly + data mount writable có giới hạn + tmpfs phù hợp**.

Không cho rằng `readonly` mount làm dữ liệu bất biến với **mọi** chủ thể: host administrator hoặc một container khác được mount writable vẫn có thể sửa nguồn dữ liệu đó theo quyền hợp lệ.

## 9. Thiết kế hợp đồng đường dẫn ghi (write-path contract)

Trước khi bật readonly rootfs, cần xác định ứng dụng và thư viện sẽ ghi ở đâu.

| Loại dữ liệu | Đường dẫn mẫu | Vòng đời | Thiết kế |
| --- | --- | --- | --- |
| Code, runtime libraries | `/app`, `/usr` | Bất biến theo image | Rootfs readonly |
| Cấu hình tĩnh | `/etc/app` | Theo release/deployment | Readonly config mount |
| State cần lưu bền | `/data` | Qua container recreate | Named volume hoặc managed storage |
| Upload | `/data/uploads` | Theo chính sách nghiệp vụ | Volume/object storage có backup |
| File tạm | `/tmp` | Mất khi container dừng/thay | Tmpfs có giới hạn |
| PID/socket runtime | `/run/app` | Tạm thời | Tmpfs hoặc đường ghi có kiểm soát |
| Cache tái tạo được | `/var/cache/app` | Có thể mất | Tmpfs/volume tùy quy mô |
| Logs | stdout/stderr | Hệ thu thập log | Không cần `/var/log` writable |
| Secrets | Secret mount | Cấp phát/rotate riêng | Quyền đọc tối thiểu, không ghi vào image |
| Migration/report output | Artifact directory | Theo pipeline | Mount/remote storage được quản lý |

**Bước bắt buộc:** chạy thử ứng dụng trên rootfs readonly và xem log lỗi thực tế. Một biến môi trường như `TMPDIR=/tmp`, `HOME=/tmp` hoặc `XDG_CACHE_HOME=/tmp/cache` có thể cần được đặt, nhưng không nên sửa tùy tiện vì một số framework còn có cách quản lý path riêng.

### Thận trọng với file đích và file tạm khi ghi atomically

Nếu ứng dụng ghi `/data/state.json` bằng cách tạo temp file rồi `rename`, hãy tạo file tạm **cùng filesystem/volume `/data`**. Việc tạo ở `/tmp` (tmpfs) rồi `rename` sang `/data` (volume khác) có thể lỗi `EXDEV` vì đổi tên xuyên filesystem.

Đối với dữ liệu quan trọng, cần flush/fsync, transaction/WAL hoặc database phù hợp; readonly rootfs không tự bảo đảm tính nhất quán dữ liệu.

## 10. Non-root và readonly phải được thiết kế cùng Dockerfile

Ví dụ Dockerfile chuẩn bị user và các đường dẫn:

```dockerfile
FROM python:3.12-alpine

RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app \
 && mkdir -p /app /data \
 && chown 10001:10001 /data

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TMPDIR=/tmp

USER 10001:10001

CMD ["python", "-u", "/app/app.py"]
```

Ý định:

1. Dùng root **trong quá trình build** để tạo user, group và directory cần thiết.
2. Ứng dụng **chạy non-root ở runtime**, không cần root cho HTTP port 8080.
3. Code trong `/app` không cần ghi khi thực thi.
4. `/data` là vùng dữ liệu được mount riêng ở runtime.
5. `/tmp` được tạo writable bằng tmpfs tại `docker run`/Compose.
6. `PYTHONDONTWRITEBYTECODE=1` giảm nhu cầu ghi `.pyc`, nhưng không thay kiểm thử các thư viện khác.

### `USER` chưa đủ

`USER 10001:10001` **không tự đổi owner** của mọi file được copy vào image hoặc các named volumes/bind mounts đã tồn tại. Nếu `/data` root-owned với mode 0755 và không có ACL phù hợp, tiến trình non-root không thể ghi chỉ vì Dockerfile có `USER`.

### `--read-only` không tự nằm trong image metadata qua Dockerfile

Dockerfile không có chỉ thị `READ_ONLY_ROOTFS` tương đương cờ runtime `--read-only`. Trong workflow Docker/Compose thông dụng, chính **runtime deployment config** quyết định bật rootfs readonly:

```bash
docker run --read-only IMAGE
```

hoặc:

```yaml
services:
  app:
    read_only: true
```

Vì vậy, **build thành công không chứng minh app có thể chạy với rootfs readonly**. Phải kiểm thử trên cấu hình runtime thật.

## 11. Kết hợp capability drop, seccomp và giới hạn đặc quyền

Một tập hardening tham khảo cho ứng dụng HTTP không cần Linux capabilities đặc biệt:

```bash
docker run \
  --user 10001:10001 \
  --security-opt no-new-privileges:true \
  --cap-drop=ALL \
  --read-only \
  IMAGE
```

Đây là một **khung ý định**, không phải lệnh hoàn chỉnh cho mọi ứng dụng. App vẫn có thể cần data volume, tmpfs, network, memory/CPU limits và service credentials.

| Lớp | Ví dụ Docker | Vai trò |
| --- | --- | --- |
| Danh tính | `--user 10001:10001` | Không khởi chạy PID 1 bằng root |
| Đặc quyền mới | `--security-opt no-new-privileges:true` | Chặn một số tăng quyền qua exec |
| Capabilities | `--cap-drop=ALL` | Gỡ capabilities Linux không cần |
| Rootfs | `--read-only` | Chặn ghi vào filesystem gốc |
| System calls | Seccomp default hoặc policy được quản lý | Giảm những syscalls không cần |
| LSM | AppArmor/SELinux khi có | Áp các chính sách truy cập bổ sung |
| Storage | Volume/secret mount với quyền phù hợp | Chỉ mở đúng những nơi cần |
| Network | Network segmentation, ingress/egress controls | Giảm reachability ngoài nhu cầu |
| Resources | Memory/CPU/PID limits | Hạn chế tác động lên host và availability |
| Docker API | Không mount socket tùy tiện | Ngăn đường điều khiển Engine đặc quyền |

Không thêm `--privileged`, `--cap-add SYS_ADMIN` hoặc tắt seccomp chỉ để một lỗi ghi `/tmp` biến mất. Lỗi cần giải quyết ở **write paths và ownership**, không bằng cách nới quyền kernel.

### Chế độ `privileged` có làm mất ý nghĩa hardening?

`--privileged` mở rộng quyền và khả năng tiếp cận tài nguyên của container theo cơ chế Docker Linux; nó tạo một threat model khác và có thể làm suy yếu nhiều lớp cô lập. Không nên kết hợp `--privileged` với vài cờ hardening rồi cho rằng đã đạt mức bảo vệ như workload ít quyền. Cần loại bỏ nhu cầu privileged trước, nếu khả thi.

## 12. Lab A: xác minh `NoNewPrivs` và rootfs readonly mà không tạo setuid binary

Bài lab đầu tiên chỉ dùng image `alpine:3.21`. Nó kiểm chứng bằng chứng kernel và một phép thử ghi **được phép** so với **bị cấm**, không can thiệp binary setuid hay đặc quyền host.

### Điều kiện

- Docker Engine/Docker Desktop đang chạy **Linux containers**.
- Có quyền pull `alpine:3.21`.
- Chỉ dùng một môi trường thử nghiệm không chia sẻ dữ liệu production.
- Không chạy lệnh `chmod`, `chown` hay sửa system files trên host.
- Lệnh shell minh họa dành cho Bash/sh; `docker run` có thể gọi từ terminal khác sau khi điều chỉnh quoting.

### 12.1. Kiểm chứng cờ `NoNewPrivs` trên PID 1

```bash
docker run --rm \
  --name secfs-verify \
  --user 10001:10001 \
  --security-opt no-new-privileges:true \
  --cap-drop=ALL \
  alpine:3.21 \
  sh -c 'id; grep "^NoNewPrivs:" /proc/1/status'
```

Kết quả được kỳ vọng tương tự:

```text
uid=10001 gid=10001
NoNewPrivs:	1
```

Vì `sh` là process chính của container thử nghiệm, đọc `/proc/1/status` giúp quan sát cờ của tiến trình PID 1. Nếu không tìm thấy trường, cần kiểm tra procfs, Linux kernel/Engine, quyền và loại container thay vì tự kết luận cờ đã bật.

### 12.2. Kiểm thử root filesystem readonly

```bash
docker run --rm \
  --name secfs-readonly \
  --user 10001:10001 \
  --security-opt no-new-privileges:true \
  --cap-drop=ALL \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  alpine:3.21 \
  sh -ec '
    echo "== Identity =="
    id
    grep "^NoNewPrivs:" /proc/1/status

    echo "== Writable tmpfs =="
    touch /tmp/allowed.txt
    test -f /tmp/allowed.txt
    echo "PASS: /tmp writable"

    echo "== Rootfs deny test =="
    if touch /etc/should-not-write.txt 2>/dev/null; then
      echo "FAIL: unexpected write into /etc"
      exit 1
    else
      echo "PASS: /etc remains readonly"
    fi
  '
```

Mẫu kiểm tra có hai phần:

- **Positive case:** user non-root tạo file trong `/tmp` vì đây là tmpfs writable được cấp rõ ràng.
- **Negative case:** cố tạo file trong `/etc` của readonly rootfs; phải thất bại.

Khi chạy đúng, container in hai thông báo `PASS`. Trong phần thử âm tính, lệnh `touch` lỗi là **kết quả mong đợi**; toàn bộ script vẫn trả exit code 0 nếu điều kiện kiểm thử đạt.

### 12.3. Vì sao không dùng `touch /etc` đơn độc để chứng minh readonly?

Một container non-root **ngay cả khi rootfs writable** cũng thường không thể tạo file trong `/etc` vì permissions `root:root`. Do đó, phép thử trên có ý nghĩa **khi kết hợp** việc kiểm tra `--read-only` thực sự được cấu hình và quan sát mount.

Để tách nguyên nhân ở môi trường lab, có thể dùng một directory do UID 10001 sở hữu **trong image** rồi so sánh có/không có `--read-only`; lab B bên dưới thực hiện đúng điều này với `/app` và các mounts. Không dùng một lỗi `Permission denied` làm bằng chứng độc lập cho `Read-only file system`.

### 12.4. Chưa chứng minh được gì?

- Chưa chứng minh không có RCE/vulnerability.
- Chưa chứng minh network egress bị chặn.
- Chưa chứng minh dữ liệu trong volume an toàn.
- Chưa chứng minh container không có file chứa secrets mà UID 10001 đọc được.
- Chưa chứng minh mọi Linux capabilities, seccomp và LSM đều phù hợp.
- Chưa xác minh startup/health của một ứng dụng thật.

Bài lab chỉ xác nhận **một số lớp hardening** được yêu cầu và quan sát hiệu lực cơ bản của chúng.

## 13. Lab B: ứng dụng Python cần writable volume nhưng rootfs readonly

Ứng dụng mẫu dùng Python standard library, không cần cài thêm package. Nó cung cấp:

```text
GET  /healthz     → trả 200 nếu HTTP server xử lý request
GET  /counter     → đọc trạng thái đã ghi vào volume
POST /increment   → tăng giá trị và ghi state theo cách có kiểm soát
```

Thiết kế runtime:

```text
/app/app.py      ← file thuộc image; không cần ghi lúc chạy
/data/count.txt  ← file lưu bền qua container recreate (named volume)
/tmp             ← tmpfs, không lưu dữ liệu nghiệp vụ
```

**Bảo mật lab:** không có authentication, TLS hoặc rate limiting. Chỉ publish loopback Docker host; không triển khai service mẫu này lên mạng công khai.

### Điều kiện

- Docker Engine ở Linux containers mode, có thể pull `python:3.12-alpine`.
- Có quyền Docker CLI, build, create volume và inspect.
- Dùng thư mục mới `secfs-lab/` chưa có dữ liệu của người khác.
- Tên image `secfs-app:lab`, container `secfs-app`, volume `secfs-data` chưa được workload khác sử dụng.
- Cổng host `18106` còn trống. Nếu đã có service dùng cổng này, đổi **host port** trái mapping.
- Không dùng dữ liệu nghiệp vụ thật hoặc secrets thật trong lab.

## 14. Tạo `app.py`: mã nguồn và vị trí ghi dữ liệu

Tạo thư mục:

```text
secfs-lab/
├── app.py
├── Dockerfile
└── .dockerignore
```

Nội dung `app.py`:

```python
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DATA_DIR = Path(os.environ.get("APP_DATA_DIR", "/data"))
COUNT_FILE = DATA_DIR / "count.txt"
LOCK = threading.Lock()


def get_count():
    try:
        return int(COUNT_FILE.read_text(encoding="utf-8").strip())
    except FileNotFoundError:
        return 0


def save_count(value):
    # File tạm cùng filesystem với file đích để os.replace hoạt động.
    fd, path = tempfile.mkstemp(prefix=".count-", dir=DATA_DIR)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(str(value) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(path, COUNT_FILE)
    finally:
        if os.path.exists(path):
            os.unlink(path)


def send_text(handler, status, text):
    body = text.encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "text/plain; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            send_text(self, 200, "ok\n")
        elif self.path == "/counter":
            try:
                with LOCK:
                    count = get_count()
                send_text(self, 200, f"{count}\n")
            except (OSError, ValueError) as exc:
                print(f"storage read error: {exc}", file=sys.stderr, flush=True)
                send_text(self, 500, "storage error\n")
        else:
            send_text(self, 404, "not found\n")

    def do_POST(self):
        if self.path != "/increment":
            send_text(self, 404, "not found\n")
            return
        try:
            with LOCK:
                new_value = get_count() + 1
                save_count(new_value)
            send_text(self, 200, f"{new_value}\n")
        except (OSError, ValueError) as exc:
            print(f"storage write error: {exc}", file=sys.stderr, flush=True)
            send_text(self, 500, "storage error\n")


def startup_check():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryFile(dir=DATA_DIR) as stream:
        stream.write(b"test")
        stream.flush()


if __name__ == "__main__":
    startup_check()
    print(
        f"uid={os.getuid()} gid={os.getgid()} data={DATA_DIR}",
        flush=True,
    )
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    print("listening on :8080", flush=True)
    server.serve_forever()
```

### Đặc điểm thiết kế

- `startup_check()` kiểm tra `/data` writable khi app bắt đầu; nếu mount sai quyền, app **fail rõ ràng** thay vì âm thầm ghi ở một path khác.
- `tempfile.mkstemp(dir=DATA_DIR)` tạo file tạm trong **cùng volume** với `count.txt` để `os.replace` không bị lỗi đổi tên xuyên filesystem.
- `LOCK` tránh lost updates giữa các threads **trong một process**, không bảo đảm an toàn khi có nhiều container/replicas cùng sửa file.
- `fsync` file giúp giảm một số rủi ro ghi dở; không thay filesystem durability policy, database transactions hoặc backup.
- `/healthz` ở đây là phép kiểm liveness đơn giản, **không liên tục xác minh storage vẫn ghi được** sau startup.
- Log app ra stdout/stderr để không cần writable `/var/log`.

Nếu app phải chạy đa replica hoặc lưu dữ liệu có giá trị nghiệp vụ, dùng database/storage hỗ trợ concurrency và transactions phù hợp.

## 15. Dockerfile: đóng gói app mà không yêu cầu root lúc chạy

Nội dung `Dockerfile`:

```dockerfile
FROM python:3.12-alpine

RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app \
 && mkdir -p /app /data \
 && chown -R 10001:10001 /app /data

WORKDIR /app

COPY --chown=10001:10001 app.py /app/app.py

ENV APP_DATA_DIR=/data \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TMPDIR=/tmp

USER 10001:10001

EXPOSE 8080
CMD ["python", "-u", "/app/app.py"]
```

Bước tạo group/user và `chown` thực hiện ở **build time**. Process HTTP chạy với UID/GID 10001; không cần quyền bind một port đặc biệt vì listener là 8080.

Thêm `.dockerignore`:

```dockerignore
.git
.venv
__pycache__
*.pyc
.env
.env.*
*.pem
*.key
*.log
data/
```

**Lưu ý:** `COPY --chown` đặt ownership của file trong image nhưng không đổi ownership của một named volume **đã tồn tại** được mount lên `/data`. Với volume cũ, cần đánh giá UID/GID, backup và migration quyền riêng.

### Build image

Từ thư mục `secfs-lab/`:

```bash
docker build --pull -t secfs-app:lab .
```

Kiểm tra cấu hình user:

```bash
docker image inspect secfs-app:lab --format \
  'user={{.Config.User}} cmd={{json .Config.Cmd}}'
```

Kết quả kỳ vọng:

```text
user=10001:10001 cmd=["python","-u","/app/app.py"]
```

`--pull` yêu cầu builder cân nhắc kéo base image từ tag, không phải chính sách pin digest/provenance hoàn chỉnh. Khi đưa vào production, cần review image, scan, SBOM và quản lý dependency/base theo chuẩn dự án.

## 16. Chuẩn bị named volume với quyền chính xác

Để bài lab **không phụ thuộc** vào việc một Docker Engine có copy-up ownership của volume mới đúng ý định hay không, ta tạo volume **riêng** và cấp quyền cho UID/GID 10001 ở một bước init ngắn có chủ đích.

### 16.1. Tạo volume

```bash
docker volume create secfs-data
docker volume inspect secfs-data
```

Lệnh tạo volume không tự gắn nó với container ứng dụng. Đảm bảo tên `secfs-data` không bị một workload khác dùng.

### 16.2. Chuẩn bị owner trong một container init chỉ thuộc lab

```bash
docker run --rm \
  --user 0:0 \
  --mount type=volume,src=secfs-data,dst=/data \
  alpine:3.21 \
  sh -c 'chown 10001:10001 /data && chmod 0750 /data'
```

Lệnh này:

- Dùng root **tạm thời trong container init** để sửa owner/mode của **mount root `/data`**.
- Không cần `--privileged` hay Docker socket mount.
- Không chạy process ứng dụng dài hạn bằng root.
- Chỉ áp dụng **trên volume lab mới và không có dữ liệu quan trọng**.

Ở môi trường rootless, user namespace, external volume driver hoặc filesystem đặc biệt, `chown` có thể không được hỗ trợ theo cách dự kiến. Hãy điều tra và dùng cơ chế provisioning của storage backend; **không làm `chown -R` dữ liệu production** khi chưa có backup và kế hoạch.

### 16.3. Kiểm tra quyền đã chuẩn bị

```bash
docker run --rm \
  --user 10001:10001 \
  --mount type=volume,src=secfs-data,dst=/data \
  alpine:3.21 \
  sh -c 'id; ls -ldn /data; touch /data/write-test; rm /data/write-test'
```

Nếu thành công, UID 10001 có quyền tạo/xóa file trong volume. Điều này là **preflight storage**, không chứng minh image API đã chạy được.

## 17. Chạy API với cả hai biện pháp hardening

```bash
docker run -d \
  --name secfs-app \
  --user 10001:10001 \
  --security-opt no-new-privileges:true \
  --cap-drop=ALL \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  --mount type=volume,src=secfs-data,dst=/data \
  --memory=128m \
  --pids-limit=64 \
  -p 127.0.0.1:18106:8080 \
  secfs-app:lab
```

Bảng giải thích:

| Cờ | Tác dụng trong lab |
| --- | --- |
| `--user 10001:10001` | Non-root process |
| `--security-opt no-new-privileges:true` | Ngăn nhận đặc quyền mới qua exec |
| `--cap-drop=ALL` | Gỡ các Linux capabilities được cấp có thể không cần |
| `--read-only` | Root filesystem không writable |
| `--tmpfs /tmp...` | Tạo riêng một vùng tạm writable có quota |
| `--mount type=volume...` | Cho phép ghi state tại `/data` |
| `--memory=128m` | Đặt giới hạn bộ nhớ trong môi trường hỗ trợ cgroups |
| `--pids-limit=64` | Giới hạn số tasks/PIDs của container theo runtime hỗ trợ |
| `-p 127.0.0.1:18106:8080` | Chỉ publish trên loopback Docker host ở lab |

**Không có cờ nào tự bật TLS/authentication** cho API. Tài khoản non-root và rootfs readonly không ngăn request HTTP không xác thực nếu endpoint được publish và network policy cho phép. Đây là lý do lab chỉ mở ở loopback host.

### Kiểm tra khởi động

```bash
docker ps -a --filter name=secfs-app
docker logs secfs-app
```

Kết quả thành công thường có:

```text
uid=10001 gid=10001 data=/data
listening on :8080
```

Nếu container thoát vì `Permission denied`, kiểm tra storage preflight, volume name, UID/GID và mounts. **Không bỏ `--read-only`/`--security-opt` ngay** mà chưa xác định syscall/path gây lỗi.

## 18. Kiểm chứng hardening theo cả cấu hình và trạng thái thực

### 18.1. Docker inspect

```bash
docker container inspect secfs-app --format \
  'user={{.Config.User}} readOnly={{.HostConfig.ReadonlyRootfs}} securityOpt={{json .HostConfig.SecurityOpt}} capDrop={{json .HostConfig.CapDrop}}'
```

Dự kiến thấy:

```text
user=10001:10001
readOnly=true
securityOpt=...no-new-privileges...
capDrop=...ALL...
```

Đây là dữ liệu **cấu hình runtime Engine lưu**, hữu ích cho audit và CI. Phải đối chiếu thực tế process/mount khi cần đảm bảo hiệu lực.

### 18.2. Process UID và NoNewPrivs

```bash
docker exec secfs-app id
docker exec secfs-app sh -c 'grep "^NoNewPrivs:" /proc/1/status'
```

Kỳ vọng UID/GID của process exec theo cấu hình và:

```text
NoNewPrivs:	1
```

Việc đọc PID 1 giúp quan sát tiến trình app chính đang chạy, không chỉ một lệnh tạm. Một số image minimal không có shell/grep; dùng các nguồn quan sát khác khi cần.

### 18.3. Kiểm tra mounts

```bash
docker container inspect secfs-app --format \
  '{{json .Mounts}}'
```

Cần xác minh:

- `/data` là `Type=volume`, `RW=true`.
- Rootfs readonly được báo trong `HostConfig`.
- `/tmp` là tmpfs được cấu hình theo runtime.
- Không có Docker socket mount hoặc bind mount thư mục host nhạy cảm.
- Host port chỉ publish theo phạm vi đã định.

Trên một số Engine, tmpfs xuất hiện trong `HostConfig.Tmpfs` hoặc mount info thay vì có hình dạng giống named volume trong `.Mounts`. Không suy luận `tmpfs` đã biến mất chỉ vì đọc một trường inspect không liệt kê nó.

## 19. Kiểm thử hành vi: được ghi đúng chỗ, không được ghi sai chỗ

### 19.1. Kiểm tra endpoint và trạng thái ban đầu

Từ **Docker host** hoặc Docker Desktop có forwarding tương ứng:

```bash
curl --fail --show-error http://127.0.0.1:18106/healthz
curl --fail --show-error http://127.0.0.1:18106/counter
```

Với volume mới, API trả:

```text
ok
0
```

Nếu Docker CLI đang trỏ tới daemon từ xa, `127.0.0.1` của laptop không tự là `127.0.0.1` của Docker host. Hãy kiểm tra từ đúng host hoặc dùng đường truy cập bảo mật được phê duyệt.

### 19.2. Kiểm tra state được ghi vào volume

```bash
curl --fail --show-error -X POST \
  http://127.0.0.1:18106/increment

curl --fail --show-error -X POST \
  http://127.0.0.1:18106/increment

curl --fail --show-error \
  http://127.0.0.1:18106/counter
```

Trong trường hợp không có cập nhật khác, giá trị lần lượt tăng tới 1 và 2. Ứng dụng ghi `/data/count.txt`, **không** ghi vào image hoặc writable rootfs.

### 19.3. Positive test cho `/tmp`

```bash
docker exec secfs-app sh -c \
  'touch /tmp/allowed && test -f /tmp/allowed && echo "PASS tmpfs write"'
```

Khi tmpfs đã mount đúng, lệnh thành công với UID non-root. Điều này không mâu thuẫn với `--read-only` vì `/tmp` là **mount riêng**.

### 19.4. Negative test ở root filesystem

Trong Dockerfile, file app nằm trong `/app` với ownership của UID 10001. Khi runtime rootfs readonly, thử tạo file khác trong `/app`:

```bash
docker exec secfs-app sh -c \
  'if touch /app/should-not-write 2>/dev/null; then
     echo "FAIL: rootfs unexpectedly writable"
     exit 1
   else
     echo "PASS: rootfs write denied"
   fi'
```

Kết quả mong muốn:

```text
PASS: rootfs write denied
```

Đây là phép thử có giá trị hơn thử ở `/etc` vì `/app` trong Dockerfile đã được tạo và cấp ownership cho user 10001; khi mount rootfs **không readonly** thì UID đó có thể có quyền ghi. Phải vẫn kiểm tra `readOnly=true` trong `docker inspect`, bởi lỗi ghi có thể còn do LSM, mount settings hoặc filesystem error khác.

### 19.5. Tách lỗi permissions khỏi lỗi readonly

| Kết quả | Diễn giải nên kiểm tra |
| --- | --- |
| `/app` ghi thất bại, `ReadonlyRootfs=true` | Phù hợp mong đợi rootfs readonly |
| `/data` ghi thành công, rootfs readonly | Mount writable đã được cấp đúng |
| `/data` ghi thất bại với `Permission denied` | UID/GID, owner, ACL, SELinux, mount mode |
| `/tmp` ghi thất bại với `Read-only file system` | Thiếu tmpfs/writable mount hoặc mount sai |
| `/app` ghi thành công khi `ReadonlyRootfs=true` | Có thể `/app` bị một writable mount khác che; cần inspect |
| `NoNewPrivs: 0` khi Engine báo đã bật | Cần điều tra đúng PID, runtime/platform/cấu hình |

**Đọc lỗi cụ thể và mount thật** trước khi thay chính sách bảo mật.

## 20. Kiểm thử dữ liệu vẫn tồn tại sau khi container được thay

Lưu giá trị `/counter`, sau đó dừng và xóa **đúng container lab**:

```bash
docker stop secfs-app
docker rm secfs-app
```

Tạo **container mới** từ image cũ, dùng lại **volume `secfs-data`**:

```bash
docker run -d \
  --name secfs-app \
  --user 10001:10001 \
  --security-opt no-new-privileges:true \
  --cap-drop=ALL \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  --mount type=volume,src=secfs-data,dst=/data \
  --memory=128m \
  --pids-limit=64 \
  -p 127.0.0.1:18106:8080 \
  secfs-app:lab
```

Kiểm tra:

```bash
docker ps --filter name=secfs-app
curl --fail --show-error http://127.0.0.1:18106/counter
```

Giá trị **phải được giữ nguyên** so với trước khi xóa container nếu named volume thực sự được dùng lại và không có lỗi dữ liệu.

### Vì sao phép thử quan trọng?

Readonly rootfs làm write paths minh bạch hơn, nhưng **không tự làm dữ liệu persistent**. Named volume/external storage chịu trách nhiệm vòng đời lưu trữ. Nếu vô tình đổi tên volume, Docker context hoặc Compose project, ứng dụng có thể tạo một volume rỗng khác và tưởng dữ liệu đã mất.

Không xóa volume mới/cũ ngay khi thấy counter quay về 0; trước tiên inspect volume names, mounts và backup.

## 21. Docker Compose: chính sách hardening nhất quán

Dùng lại `Dockerfile`, `app.py`, `.dockerignore` ở thư mục lab. Tạo `compose.yaml`:

```yaml
name: secfs-compose-lab

services:
  app:
    build:
      context: .
      dockerfile: Dockerfile
    user: "10001:10001"
    read_only: true
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    tmpfs:
      - /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777
    volumes:
      - type: volume
        source: app-data
        target: /data
    environment:
      APP_DATA_DIR: /data
      PYTHONDONTWRITEBYTECODE: "1"
      TMPDIR: /tmp
    mem_limit: 128m
    pids_limit: 64
    ports:
      - "127.0.0.1:18107:8080"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=1).close()"
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 10s

volumes:
  app-data:
```

### Những điều Compose làm

- `read_only: true` yêu cầu readonly rootfs.
- `security_opt` yêu cầu no-new-privileges.
- `user` xác định non-root process.
- `cap_drop` giảm Linux capabilities.
- `tmpfs` cấp writable `/tmp` có giới hạn.
- `volumes` gắn named volume vào `/data`.
- `ports` chỉ công bố loopback host cho lab.
- `healthcheck` kiểm tra HTTP loopback **bên trong container**.

### Một lưu ý thực tế về quyền named volume mới

Compose sẽ tạo volume riêng theo project, thường có tên dạng `secfs-compose-lab_app-data`. **Không mặc định** đó là volume `secfs-data` ở bài Docker CLI. Tùy Engine và image directory metadata, volume mới có thể cần được cấp ownership trước khi app non-root ghi được.

Để tránh làm thử nghiệm phụ thuộc vào copy-up/permissions, trong **project lab mới** có thể tạo và chuẩn bị volume trước:

```bash
docker compose config
docker volume create secfs-compose-lab_app-data
```

```bash
docker run --rm \
  --user 0:0 \
  --mount type=volume,src=secfs-compose-lab_app-data,dst=/data \
  alpine:3.21 \
  sh -c 'chown 10001:10001 /data && chmod 0750 /data'
```

Đây là **bước khởi tạo được kiểm soát dành riêng lab**, không phải lời khuyên chạy root để sửa volumes production. Với Compose project name override, tên volume thực có thể khác; nên kiểm tra model đã resolve và tên volume thay vì copy nguyên trong mọi môi trường. Một giải pháp khác là khai báo explicit volume `name` để có tham chiếu ổn định, nhưng phải tránh trùng tài nguyên của project khác.

### Triển khai thử

```bash
docker compose config
docker compose up -d --build
docker compose ps
docker compose logs --tail=50 app
```

Kiểm tra:

```bash
curl --fail http://127.0.0.1:18107/healthz
curl --fail -X POST http://127.0.0.1:18107/increment
curl --fail http://127.0.0.1:18107/counter
```

Đối chiếu container thực:

```bash
docker compose ps -q app
```

Thay `CONTAINER_ID` bằng ID trả về:

```bash
docker container inspect CONTAINER_ID --format \
  'user={{.Config.User}} readOnly={{.HostConfig.ReadonlyRootfs}} sec={{json .HostConfig.SecurityOpt}}'
```

Với nhiều nền tảng, `docker compose config` chỉ xác nhận **cấu hình mong muốn**; cần `inspect`, `/proc` và positive/negative tests để chứng minh runtime đã áp dụng.

### Dọn Compose lab

```bash
docker compose down
```

Lệnh `down` thông thường giữ named volumes nếu không thêm `-v`. **Không dùng `down -v`** ở project có dữ liệu cần giữ, vì nó có thể xóa dữ liệu.

## 22. Phản ví dụ: lỗi startup khi bật rootfs readonly

Giả sử một ứng dụng Java cần tạo file tạm trong `/tmp`, một web server cần PID ở `/run`, hoặc một framework muốn ghi cache vào `~/.cache`.

Khi chỉ bật:

```bash
docker run --read-only IMAGE
```

ứng dụng có thể báo:

```text
Read-only file system
Permission denied
Failed to create temporary file
Cannot write PID file
```

### Cách xử lý có chủ đích

1. Đọc log, xác định **đúng path ứng dụng muốn ghi**.
2. Phân loại dữ liệu: persistent state, temporary, cache, socket, log hay file cấu hình.
3. Với dữ liệu tạm, tạo tmpfs hoặc cấu hình `TMPDIR`/cache directory thích hợp.
4. Với dữ liệu bền, mount volume có backup.
5. Với code/config, chuyển thao tác ghi về **build time** hoặc init step hợp lệ.
6. Với log file, cân nhắc stdout/stderr thay vì một file writable trong `/var/log`.
7. Kiểm tra UID/GID, owner/mode, các thư mục cha và LSM.
8. Kiểm thử lại với rootfs readonly, không bỏ bảo vệ chỉ vì một path chưa được khai báo.

### Ví dụ một service cần writable `/run`

```yaml
services:
  app:
    image: example/app:1.0
    read_only: true
    tmpfs:
      - /run:rw,nosuid,nodev,noexec,size=8m,mode=1777
```

Đây là **mẫu minh họa**; `example/app:1.0` không phải artifact được xác minh. Với production, nếu chỉ một UID nên ghi vào `/run`, thiết kế owner/mode hạn chế hơn `1777` bằng mount options hoặc init layout thích hợp.

**Không chown/chmod tràn lan trong entrypoint root** để xử lý mọi đường dẫn. Nó vừa đi ngược mục tiêu non-root vừa có thể tác động tới dữ liệu ở mount host/volume.

## 23. Phản ví dụ: bật NNP nhưng app vẫn có thể sửa state

Một quy trình kiểm tra nhầm lẫn có thể là:

```bash
docker run \
  --security-opt no-new-privileges:true \
  --mount type=volume,src=app-state,dst=/data \
  IMAGE
```

Nếu UID process đã có quyền ghi `/data`, nó vẫn có thể:

```text
create /data/new.txt
modify /data/existing.txt
delete /data/records.txt
```

theo filesystem permissions. **Không có mâu thuẫn** với `no_new_privs`: nó đang sử dụng quyền hiện có, không nhận đặc quyền mới qua exec.

Tương tự, thêm `--read-only` không biến `/data` thành readonly nếu mount được cấp writable. Để hạn chế tác động:

- Service đọc dữ liệu: gắn volume/bind mount `readonly` nếu không cần ghi.
- Service phải ghi: dùng UID/GID và ACL hẹp nhất, không dùng cùng secret/volume cho mọi service.
- Database: xác thực và authorization ở DB, transaction logs, backup.
- HTTP API: authn/authz, validation, rate limiting.
- Host: kiểm soát Docker socket và quyền quản trị daemon.

**Cấu hình filesystem readonly là một giới hạn về nơi ghi**, không thay thế quyền truy cập nghiệp vụ.

## 24. Các đường bypass và giới hạn cần đưa vào threat model

| Tình huống | Hai cơ chế có bảo vệ đầy đủ? | Kiểm soát bổ sung |
| --- | --- | --- |
| Tiến trình cố chạy setuid helper để nhận quyền mới | NNP giúp giảm đường tăng quyền qua exec | Non-root, cap drop, seccomp, LSM |
| Tiến trình cố sửa `/usr/bin` trong readonly rootfs | Rootfs readonly ngăn ghi trong cấu hình bình thường | Không mount writable chồng lên `/usr/bin` |
| App gửi secret đang đọc được ra Internet | **Không** | Secrets policy, egress controls, application hardening |
| App sửa dữ liệu trong `/data` writable | **Không** | File ACL, authz, data integrity, backups |
| Container được mount Docker socket có quyền cao | **Không đủ** | Không mount socket, giới hạn API access |
| Container được chạy `--privileged` | Có nguy cơ mất nhiều ranh giới bảo vệ | Loại bỏ đặc quyền hoặc tách service được kiểm soát |
| Kẻ tấn công khai thác kernel/runtime vulnerability | Không phải bảo vệ toàn diện | Patch kernel/Engine, LSM/seccomp, isolation |
| Ứng dụng bị SSRF | Không tự chặn request | URL allowlist, DNS+IP validation, egress policy |
| Ứng dụng OOM do file trong tmpfs | Không tự ngăn | Memory limit, tmpfs size, streaming, quotas |
| Có malware chỉ chạy trong memory | Rootfs readonly không tự phát hiện | EDR/observability, giảm quyền, process controls |
| Image có package độc hại trước khi deploy | Không làm sạch image | Scanning, SBOM, provenance, signature, admission |
| Một root user đã có quyền trước khi NNP bật | NNP không tự hạ quyền | `USER` non-root và privilege minimization |
| Container khác có volume writable chung | Rootfs readonly của app không ngăn container kia ghi | Least privilege và tách storage |
| Operator có quyền điều khiển Docker Engine | Có thể thay cấu hình hoặc tạo container khác | Phân quyền host/daemon, audit, separation of duties |

Nếu một tổ chức đặt mục tiêu “không có bất kỳ khả năng ghi dữ liệu nào”, một ứng dụng có state và writable volume không thể đạt mục tiêu ấy chỉ bằng `--read-only`. Cần **thiết kế lại luồng dữ liệu hoặc quyền của service**, chứ không chỉ thay cờ Docker.

## 25. Khác biệt môi trường Linux, Docker Desktop, rootless và Windows

### Docker Engine Linux

`no_new_privs`, `/proc/<pid>/status`, setuid/capabilities và readonly root filesystem là khái niệm gắn với Linux kernel/container runtime. Kết quả phụ thuộc cgroups, namespaces, security modules, Docker Engine và OCI runtime đang sử dụng.

### Docker Desktop

Trên macOS/Windows, Linux containers thường chạy trong Linux VM/WSL. Khi dùng Linux containers, hai kiểm soát vẫn được áp dụng trong **môi trường Linux của Docker Engine**, không có nghĩa host macOS/Windows có cùng procfs/capabilities.

Bind mounts, volumes, host ports và UID/GID mapping có thể khác Linux native. Hãy kiểm thử **trên Engine được chọn**, không suy luận từ quyền file của laptop một cách trực tiếp.

### Rootless Engine và user namespace remapping

Chạy Docker rootless hoặc remap UIDs giúp giảm một số quyền host, nhưng **không thay `USER` non-root của application process**, cũng không bảo đảm ownership của bind mounts sẽ trùng UID trong container.

Một volume có owner trên host không khớp user namespace có thể tạo `Permission denied`. Điều tra mapping và backend storage trước khi sửa; không cấp `777` để lách quyền.

### Windows containers

Cấu hình bảo mật của Windows containers có mô hình user, filesystem và runtime riêng. Không sao chép các lệnh Linux `grep /proc/1/status`, `--cap-drop=ALL`, `no-new-privileges` hoặc tmpfs và khẳng định chúng tương thích Windows containers. Với Windows, phải thiết kế và kiểm chứng trên runtime/API tương ứng.

## 26. Quan sát và phân loại khi ứng dụng thất bại sau hardening

### Bắt đầu từ đúng container và Docker context

```bash
docker context show
docker version
docker ps -a
```

Sau đó đọc cấu hình runtime:

```bash
docker container inspect CONTAINER_NAME --format \
  'user={{.Config.User}} readOnly={{.HostConfig.ReadonlyRootfs}} securityOpt={{json .HostConfig.SecurityOpt}}'
```

Và logs:

```bash
docker logs --timestamps --tail 200 CONTAINER_NAME
```

Đọc **đường dẫn bị từ chối** và thời điểm lỗi. Những lỗi có vẻ giống nhau có thể thuộc các lớp khác nhau:

| Dấu hiệu | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `Read-only file system` khi ghi `/app/cache` | Rootfs readonly | Đổi cache path sang tmpfs/volume hoặc loại nhu cầu ghi |
| `Permission denied` tại `/data` | Owner/mode/ACL/LSM không cho UID ghi | `id`, `ls -ldn`, inspect mounts, host ACL |
| Không chạy được `sudo`/setuid helper | NNP hạn chế nhận quyền mới qua exec | Bỏ nhu cầu nâng quyền runtime hoặc dùng helper được kiểm soát |
| Ghi được `/data` dù rootfs readonly | Volume/bind mount writable | Đây là hành vi bình thường, rà soát phạm vi ghi |
| Ghi được `/app` dù `readOnly=true` | Có thể mount writable đang che `/app` | Inspect `.Mounts`, `HostConfig.Tmpfs` |
| NoNewPrivs = 0 | Không áp dụng cờ cho process được đọc | Kiểm tra đúng container/PID, runtime config/platform |
| File tạm hết chỗ | Tmpfs size, inode/memory pressure | Điều chỉnh quota dựa trên telemetry, cleanup |
| OOM sau khi tăng tmpfs size | Tmpfs tiêu thụ RAM/cgroup | Memory limits, streaming và capacity |
| `touch /etc` fail khi non-root nhưng rootfs writable | File permissions, không phải readonly | Kiểm tra `readOnly` và path test do UID sở hữu |
| Healthcheck chuyển unhealthy | Tool probe thiếu hoặc không có writable temp | Đọc `.State.Health.Log`, cập nhật probe phù hợp |
| Service restart liên tục | App chưa chuẩn bị writable dirs hoặc startup dependencies | Chẩn đoán log/exit, storage init và startup |
| Build thành công nhưng runtime không ghi được | Build-time root khác runtime non-root | Dockerfile ownership và runtime mounts |
| Container chạy bằng root ngoài dự kiến | Compose `user`, `docker run --user`, image defaults | `docker inspect`, `id`, CI policy |
| Capability drop khiến thao tác đặc biệt lỗi | Ứng dụng đòi Linux capabilities | Tìm cách tránh hoặc cấp có kiểm soát |
| Rootfs readonly không chặn sửa dữ liệu DB | DB là external service hoặc volume writable | DB roles, app authz, backup |
| Policy chạy đúng ở dev nhưng không ở prod | Compose overrides, Engine/rootless/LSM khác | `docker compose config`, inspect target runtime |
| Dùng Windows containers mà `/proc` không có | Không phải Linux runtime | Dùng kiểm soát/diagnostics phù hợp OS |

### Trình tự điều tra

1. Ghi Docker context, container ID, image ID/digest và Compose project.
2. Kiểm tra `security_opt`, `read_only`, `user`, capabilities và mounts qua inspect.
3. Đọc logs, xác định lệnh/syscall/path bị từ chối.
4. Kiểm tra UID/GID thực và process `NoNewPrivs` ở môi trường Linux hỗ trợ.
5. Xác định filesystem đích: image rootfs, bind mount, named volume hay tmpfs.
6. Kiểm tra permissions, ACL/LSM, mount options và host/userns mapping.
7. Đối chiếu write-path contract và nhu cầu ứng dụng.
8. Sửa **đúng path/ownership hoặc cấu hình app**, tránh bỏ toàn bộ hardening.
9. Chạy lại positive/negative tests, healthchecks và resource metrics trên runtime đích.
10. Ghi nguyên nhân và ngoại lệ nếu một biện pháp không thể áp dụng.

## 27. Cách triển khai trong CI/CD và kiểm thử hồi quy

### Kiểm tra tĩnh

- Dockerfile có `USER` non-root ở final stage.
- Không có secret plaintext trong `ARG`, `ENV`, code hay image layers.
- `COPY --chown` và directory owner/mode phù hợp.
- Compose/CLI manifest có `read_only: true` và `no-new-privileges:true` đối với services áp dụng policy.
- Không có `privileged: true`, Docker socket mount hoặc host root bind mount ngoài ngoại lệ được phê duyệt.
- Named volumes và tmpfs chỉ ở đường dẫn cần viết.
- Build pipeline ghi image digest/platform và kiểm tra base vulnerabilities/provenance.
- Release không dùng một override dev làm mất hoặc thay bảo vệ production.

### Kiểm tra runtime

```bash
docker container inspect CONTAINER_NAME --format \
  'user={{.Config.User}} readonly={{.HostConfig.ReadonlyRootfs}} security={{json .HostConfig.SecurityOpt}}'
```

Kết hợp kiểm tra bên trong Linux container:

```bash
docker exec CONTAINER_NAME id
docker exec CONTAINER_NAME sh -c \
  'grep "^NoNewPrivs:" /proc/1/status'
```

Chỉ dùng khi image có công cụ shell/grep; với distroless hãy kiểm tra qua monitor hoặc lab/instrumentation phù hợp.

### Ba lớp kiểm thử cần có

1. **Configuration test:** runtime fields đúng với policy.
2. **Behavior test:** app chạy non-root, ghi được vào volume/tmpfs cần thiết và ghi vào rootfs bị từ chối.
3. **Recovery test:** state cần bền vẫn tồn tại sau recreate; app chịu được lỗi disk-full, permission denied và OOM theo yêu cầu.

Ví dụ một bài kiểm thử hành vi không gây thay đổi nghiệp vụ:

```bash
docker exec CONTAINER_NAME \
  sh -c 'test -w /data && test ! -w /app'
```

**Cảnh báo quan trọng:** `test -w` phụ thuộc UID, quyền file và cách kiểm tra accessibility; **không thay thế phép thử ghi thực** hoặc inspect mount. Với readonly rootfs, `test -w` đôi khi có thể cho kết quả không đủ để chứng minh mount `ro` vì permission bits riêng có thể báo writable. CI nên có phép thử tạo file an toàn trong thư mục test và kiểm tra lỗi như lab.

### Không chạy negative tests lên path có dữ liệu thật

Không xóa, ghi đè hoặc chmod file nhạy cảm để kiểm chứng hardening. Dùng thư mục/volume riêng, file marker được đặt tên rõ, và công cụ cleanup chỉ tác động những gì bài test đã tạo.

## 28. Checklist production

| Câu hỏi | Bằng chứng/điều kiện |
| --- | --- |
| Đã mô hình hóa threat và quyền runtime? | Danh sách data/mounts/capabilities/network |
| App có chạy non-root? | Dockerfile, runtime `User`, `id` |
| `no-new-privileges` đã bật? | `HostConfig.SecurityOpt`, Linux `NoNewPrivs: 1` |
| Rootfs readonly được áp dụng? | `ReadonlyRootfs=true` và negative write test |
| Các write paths đã được kiểm kê? | Data/temp/cache/PID/log/secret contract |
| Named volume có owner/mode đúng? | UID/GID, storage provisioning và test |
| Bind mounts có phạm vi hẹp? | Source paths, RW flags, host ACL/SELinux |
| Tmpfs có quota? | Size, memory budget và cleanup |
| Ứng dụng không cần ghi code? | `/app` readonly, runtime tests |
| Config/secret mounts readonly khi có thể? | Mount options và access policy |
| Secrets không nằm trong image hoặc logs? | Scan build/history/logging policy |
| Capabilities tối thiểu? | `cap_drop`, ngoại lệ có review |
| Không có privileged mode/socket mount? | Runtime manifest và security review |
| Seccomp/LSM còn hiệu lực? | Engine/security profile inspection |
| Network access theo least privilege? | Ingress/egress policy và negative tests |
| Resource limits không gây false OOM? | Peak usage và capacity planning |
| Healthcheck không yêu cầu ghi ngoài mount? | `.State.Health`, startup và latency |
| Dữ liệu được giữ qua recreate? | Persistence test với volume name thực |
| Data integrity khi crash? | Atomic file/WAL, backup/restore drills |
| Host/Engine/kernel được cập nhật? | Patch cadence, vulnerability management |
| CI có fail khi thiếu hai chính sách? | Policy gate cho Compose model + runtime |
| Multi-platform đã được test? | Linux AMD64/ARM64, rootless/Desktop nếu hỗ trợ |
| Có exception handling? | Threat assessment và chủ sở hữu ngoại lệ |
| Có runbook khi startup lỗi? | Logs, `id`, inspect mounts, path/permissions |
| Có kiểm tra sau rollout? | Image digest, security options, app health |
| Có rollback an toàn? | Artifact immutable, volume migrations/backups |

**Tiêu chí đạt:** app chạy với **user ít quyền**, trạng thái `NoNewPrivs: 1` được quan sát ở process thích hợp, rootfs readonly, những vùng ghi hợp lệ được khai báo rõ, dữ liệu bền được giữ sau recreate và các bài test âm tính không yêu cầu bỏ bảo vệ để đạt.

## 29. Câu hỏi tự kiểm tra

1. Vì sao `no-new-privileges` không tương đương `USER 10001`?
2. Thuộc tính `no_new_privs` giới hạn điều gì khi một process gọi `execve()`?
3. Khi đã bật, `no_new_privs` có bị chính process tắt lại được theo cơ chế Linux thông thường không?
4. Một binary setuid-root có tự nâng effective UID cho non-root process khi NNP bật không?
5. File capabilities chịu ảnh hưởng của `no_new_privs` như thế nào?
6. Nếu process đã có CAP_SYS_ADMIN, NNP có tự xóa capability đó không?
7. Vì sao no-new-privileges không thay authentication/authorization?
8. Lệnh Docker CLI nào bật no-new-privileges?
9. Trường `HostConfig.SecurityOpt` phản ánh điều gì? Nó có đủ chứng minh kernel đã áp dụng cho mọi process không?
10. Làm cách nào đọc `NoNewPrivs` của PID 1 trong Linux container?
11. Vì sao không lấy `NoNewPrivs` từ process debug rồi kết luận tất cả threads đều giống nhau?
12. `--read-only` chặn ghi ở phạm vi nào?
13. Vì sao app vẫn có thể ghi `/data` khi root filesystem readonly?
14. Rootfs readonly khác mount `:ro` của một bind mount thế nào?
15. Vì sao writable volume có thể làm mất hiệu lực kỳ vọng “mọi path đều không ghi được”?
16. Vì sao một lỗi `Permission denied` tại `/etc` không tự chứng minh rootfs đang readonly?
17. Những path nào nên để image readonly và path nào cần mount writable cho API?
18. Tại sao `/tmp` cần tmpfs riêng trong nhiều ứng dụng chạy rootfs readonly?
19. Các tùy chọn `nosuid`, `nodev`, `noexec`, `size`, `mode` trên tmpfs phục vụ điều gì?
20. Tmpfs lớn có thể ảnh hưởng OOM/memory cgroup như thế nào?
21. Vì sao file temp của thao tác `os.replace` nên ở cùng filesystem với file đích?
22. `COPY --chown` có tự sửa quyền một volume đã tồn tại không?
23. Tại sao cần dùng một bước init volume có kiểm soát trong lab?
24. Một ứng dụng dùng rootfs readonly có nên ghi application logs vào `/var/log` trong image không?
25. Vì sao `--cap-drop=ALL` và seccomp vẫn có giá trị khi đã bật NNP?
26. Khi không cần root, ưu tiên dùng cổng 8080 thay vì phụ thuộc quyền bind cổng đặc biệt có lợi gì?
27. Trong lab, vì sao tạo file `/app/should-not-write` phải thất bại?
28. Vì sao phép thử ghi `/tmp` thành công không chứng minh rootfs writable?
29. Vì sao counter vẫn còn sau khi xóa/tạo lại container dùng cùng named volume?
30. `docker compose down -v` có thể gây hậu quả gì với dữ liệu?
31. Nếu `docker inspect` báo rootfs readonly mà app vẫn sửa được `/app`, cần kiểm tra gì?
32. Docker Desktop và rootless Docker có thể thay đổi việc ánh xạ UID/GID hoặc mount path ra sao?
33. Tại sao không dùng các lệnh Linux `/proc` để kiểm thử Windows containers?
34. Nếu một ứng dụng thật sự cần privileged helper, những phương án thiết kế nào tốt hơn bỏ NNP cho toàn service?
35. Vì sao Docker socket mount là rủi ro ngay cả khi NNP và readonly rootfs đã bật?
36. Những bằng chứng nào chứng minh cả **cấu hình** lẫn **hành vi** của hai cơ chế trong CI?
37. Nếu healthcheck fail sau khi bật readonly, nên tìm nguyên nhân theo thứ tự nào?
38. Vì sao image được quét CVE và container chạy non-root vẫn cần runtime hardening?
39. Bài lab Python này có an toàn khi public trực tiếp lên Internet không? Vì sao?
40. Với workload cần lưu dữ liệu quan trọng, vì sao readonly rootfs không thay backup/transaction recovery?

**Ghi nhớ:** **`no-new-privileges` ngăn một số con đường nhận thêm đặc quyền qua `execve`**, nhưng **không thu hồi quyền đã có** và không thay `USER` non-root, capability drops hoặc seccomp/LSM. **`--read-only`/Compose `read_only: true` làm root filesystem không ghi được**, nhưng **các volumes/tmpfs writable vẫn là vùng ghi hợp lệ** và phải được kiểm soát bằng UID/GID, ACL, mount options, quota và backup. Thiết kế cần kết hợp **non-root + NNP + readonly rootfs + tối thiểu capabilities + write-path contract + security policy**, rồi **xác minh bằng Docker inspect, `/proc/1/status`, positive/negative write tests và persistence tests** trên đúng Engine/platform triển khai.
