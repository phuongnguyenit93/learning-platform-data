# Thiết kế đường dẫn ghi dữ liệu và chạy bằng người dùng không phải root

Một API Python chạy bình thường bằng lệnh `python app.py` trên máy phát triển nhưng thất bại khi được đóng gói trong Docker. Log có thể báo `PermissionError: [Errno 13] Permission denied: '/data/counter.json'`. Người vận hành đổi `USER root` hoặc `chmod -R 777 /data` để ứng dụng hoạt động, nhưng vô tình mở rộng quyền ghi và làm suy yếu mức cô lập. Ở một môi trường khác, API ghi dữ liệu thành công trong container rồi “mất dữ liệu” khi container bị xóa và tạo lại, bởi trạng thái được ghi vào **writable layer của container**, không phải nơi lưu trữ bền vững.

Hai vấn đề ấy phải được giải quyết **cùng nhau**: **thiết kế rõ đường dẫn nào được ghi và dữ liệu có vòng đời ra sao**, đồng thời **cấp đúng quyền cho một tiến trình chạy bằng người dùng không phải root**. Đơn thuần thêm `USER 10001` vào Dockerfile là chưa đủ nếu cache, log, upload hoặc volume thực tế vẫn chỉ root có quyền ghi.

Bài thuộc chương **Container hóa ứng dụng** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Kiến thức kết nối Docker Engine, image/layers, Dockerfile, BuildKit, container lifecycle, volume, bind mount, tmpfs, Compose, quản lý tài nguyên và bảo mật vận hành. Sau bài này, người học cần thiết kế được image/application với **đường ghi dữ liệu có chủ đích, quyền tối thiểu, trạng thái lưu bền khi cần, root filesystem chỉ đọc khi khả thi và quy trình chẩn đoán lỗi `Permission denied` dựa trên bằng chứng**.

## 1. Ba câu hỏi trước khi viết Dockerfile

Với mỗi path mà ứng dụng có thể ghi, hãy trả lời:

1. **Dữ liệu này có cần tồn tại sau khi container bị thay không?** Ví dụ file upload và database khác với file tạm.
2. **Ai được quyền đọc, ghi, sửa, xóa?** Xác định UID/GID runtime, nhóm truy cập và quyền của host/volume.
3. **Dữ liệu phải nằm ở đâu?** Writable layer, named volume, bind mount, tmpfs hay external storage?

| Dữ liệu | Vòng đời mong muốn | Nơi lưu trữ nên cân nhắc | Lưu ý quyền |
| --- | --- | --- | --- |
| Mã nguồn, binary, thư viện | Bất biến trong một image release | Image layers, root filesystem readonly | Runtime user chỉ cần đọc/thực thi |
| File upload có giá trị nghiệp vụ | Phải tồn tại qua recreate | Managed object storage hoặc volume có backup | Chỉ service phù hợp được ghi |
| Database files | Phải tồn tại bền vững, nhất quán | Named volume/managed storage chuyên dụng | UID/GID của DB, WAL/backup/recovery |
| Session/cache tái tạo được | Có thể mất tùy mục tiêu | Redis/cache service, tmpfs hoặc volume | Có giới hạn kích thước và TTL |
| File tạm trong một request | Không cần lưu sau restart | `/tmp` trên writable layer hoặc tmpfs | Writable, tránh chia sẻ tùy tiện |
| PID/socket/runtime files | Chỉ tồn tại khi process chạy | `/run` hoặc thư mục runtime phù hợp | Owner của process hoặc nhóm được phép |
| Cấu hình triển khai | Thường chỉ cần đọc | Image config, readonly config mount | Tránh writable config không cần thiết |
| Secrets | Có cơ chế cấp phát/rotate riêng | Secret manager hoặc secret mount | Hạn chế đọc; tránh log và lưu vào image |
| Application logs | Cần thu thập, không cần ghi file trong image | stdout/stderr và logging driver/collector | Không ghi thông tin nhạy cảm |
| Crash dumps/profile | Có thể cần thu để phân tích | Artifact storage hoặc mount có kiểm soát | Quota, retention, không lộ dữ liệu |

**Không có một đường dẫn duy nhất phù hợp mọi ứng dụng.** Một API không lưu trạng thái có thể chỉ cần `/tmp`; một hệ thống upload cần storage bền; database còn đòi hỏi tính nhất quán, backup và cơ chế khôi phục.

## 2. Image layers và writable layer không phải ổ đĩa dữ liệu bền vững

Khi Docker tạo một container từ image, image layers cung cấp filesystem nền (thường được tổ chức theo các lớp bất biến). Container có thêm vùng ghi thích hợp với storage driver, thường gọi là **container writable layer**.

```mermaid
flowchart TB
    IMG["Docker image: code + thư viện + config mặc định"] --> C1["Container A"]
    IMG --> C2["Container B được tạo mới"]
    C1 --> W1["Writable layer A"]
    C2 --> W2["Writable layer B"]
    C1 --> V["Named volume: dữ liệu lưu bền"]
    C2 --> V
    C1 --> T1["tmpfs hoặc file tạm A"]
    C2 --> T2["tmpfs hoặc file tạm B"]
```

Giả sử một ứng dụng ghi:

```text
/app/state.json
```

mà `/app` không có mount riêng. File có thể nằm trong writable layer của **container hiện tại**. Dừng rồi khởi động lại **cùng container** không đồng nghĩa xóa lớp ghi đó, nhưng **xóa container và tạo mới** sẽ không tự mang lớp ghi cũ sang container mới.

Điều này giải thích vì sao:

```bash
docker restart api-container
```

và:

```bash
docker rm api-container
docker run ... IMAGE
```

có thể có kết quả rất khác nhau về file được ghi trong container.

### Điều gì thực sự được giữ lại?

| Thao tác | Writable layer của container cũ | Named volume được gắn | Tmpfs |
| --- | --- | --- | --- |
| Process tự restart trong cùng container | Thường vẫn còn | Vẫn còn | Thường còn khi container chưa bị dừng |
| `docker stop` rồi `docker start` cùng container | Thường vẫn còn | Vẫn còn | Dữ liệu tmpfs không được bảo đảm qua stop/start |
| Xóa container và tạo mới | **Không** tự chuyển sang container mới | **Có thể gắn lại** volume cũ | Không |
| `docker compose up` recreate container | Layer mới cho container mới | Volume được giữ khi không xóa theo policy | Mount mới, dữ liệu cũ không tồn tại |
| Xóa named volume | Không liên quan tới lớp ghi cũ | **Mất dữ liệu trong volume đó** nếu không có backup | Không liên quan |

Named volume **không bảo đảm ứng dụng ghi đúng đường dẫn**, không bảo đảm filesystem đã flush dữ liệu và không thay transaction/WAL hay backup. Vòng đời volume và sự nhất quán dữ liệu phải được thiết kế riêng.

## 3. Phân loại đường dẫn: readonly, persistent, ephemeral

Một container hóa tốt có thể chia filesystem thành ba vùng chính:

```text
/app             code và thư viện: chỉ đọc ở runtime
/etc/app         cấu hình: chỉ đọc, không chứa secret trong image
/data            dữ liệu cần lưu bền: mount volume có quyền ghi được kiểm soát
/tmp             dữ liệu tạm: writable, có quota, có thể là tmpfs
/run             socket/PID: writable nếu app cần, có vòng đời ngắn
```

Đây là **một thiết kế tham khảo**, không phải chuẩn bắt buộc. Nhiều ứng dụng dùng `/var/lib/app`, `/var/cache/app`, `/var/log/app` hoặc các path do framework quy định.

### Sơ đồ quyền

```mermaid
flowchart LR
    PROC["Application process UID 10001"] -->|"read + execute"| APP["/app"]
    PROC -->|"read"| CONF["/etc/app"]
    PROC -->|"read + write"| DATA["/data → named volume"]
    PROC -->|"read + write, ephemeral"| TMP["/tmp → tmpfs"]
    PROC -->|"stdout/stderr"| LOG["Docker logging driver"]
    PROC -. "Không cần ghi" .-> ROOT["Các path khác trong image"]
```

Trong thực tế, một thư mục có thể cần quyền **execute (`x`) để đi qua đường dẫn** chứ không chỉ quyền read. Với thư mục có owner/group/mode không phù hợp, `cat /data/file` có thể thất bại dù bản thân file có mode cho phép đọc.

### Tạo một “write path contract”

Trước khi build image, ghi thành một bảng kiểm như sau:

| Thành phần | Path đích | Có cần ghi? | User/GID | Storage | Backup/cleanup |
| --- | --- | --- | --- | --- | --- |
| API code | `/app` | Không | 10001:10001 chỉ đọc | Image | Rebuild/rollback |
| State counter | `/data/counter.json` | Có | 10001:10001 | Named volume | Có backup nếu dữ liệu thật |
| Atomic temp file | `/data/.counter-*` | Có | 10001:10001 | **Cùng filesystem với state** | Cleanup nếu lỗi |
| Thư viện tạm | `/tmp` | Có khi cần | App user | Tmpfs 16 MiB | Tự mất khi kết thúc |
| Logs | stdout/stderr | Không ghi file trong image | App user | Docker logs | Collector + retention |

Bảng này giúp phát hiện sớm việc runtime bắt buộc ghi vào `/root`, `/home`, `/var/log` hoặc `/usr/local/lib` mà image không chuẩn bị quyền.

## 4. Chọn named volume, bind mount hay tmpfs

Docker cung cấp nhiều kiểu mount phù hợp các nhu cầu khác nhau.

### Named volume

```bash
docker volume create app-state
```

```bash
docker run --mount type=volume,src=app-state,dst=/data IMAGE
```

Phù hợp cho **dữ liệu cần giữ qua lần tạo container khác** trên cùng hệ volume. Engine quản lý đường dẫn volume thực tế và lifecycle; Docker Desktop có thể đặt volume trong Linux VM. Named volume không tự đồng bộ giữa hai Docker hosts hay tạo backup.

### Bind mount

```bash
docker run \
  --mount type=bind,src=/srv/myapp/state,dst=/data \
  IMAGE
```

Phù hợp khi ứng dụng phải đọc/ghi một **đường dẫn cụ thể trên Docker host** do quản trị viên kiểm soát. Source path là của **host chạy Docker daemon**, không tự là thư mục trên laptop dùng remote Docker CLI. Nếu daemon không truy cập được đường dẫn, mount có thể lỗi.

Bind mount chịu ảnh hưởng của UID/GID, host ACL, filesystem, SELinux/AppArmor, namespace remapping và file-sharing của Docker Desktop. Không suy luận một volume và một bind mount có cùng hành vi quyền trên mọi hệ thống.

### Tmpfs

```bash
docker run \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  IMAGE
```

Tmpfs lưu dữ liệu trong bộ nhớ theo cơ chế Linux, phù hợp cho dữ liệu tạm không cần bền. Dung lượng tmpfs có thể đóng góp vào áp lực memory/cgroup; **không dùng nó để thay persistence hoặc làm kho lưu file upload dài hạn**.

### Khi nào dùng cái gì?

| Nhu cầu | Lựa chọn ưu tiên cân nhắc |
| --- | --- |
| Dữ liệu ứng dụng giữ qua recreate | Named volume hoặc managed storage |
| Cần path cụ thể trên Docker host | Bind mount |
| Muốn sửa source trực tiếp khi phát triển | Bind mount readonly/rw phù hợp, hot reload được kiểm soát |
| File tạm không nhạy cảm với mất dữ liệu | Tmpfs hoặc writable temp directory |
| Cấu hình tĩnh/CA certificate | Readonly image/config mount |
| Secret rotation/audit | Secret management theo nền tảng, không phải một image layer |
| Có nhiều replicas trên nhiều nodes | External shared storage/database/object storage thiết kế riêng |

**Không mount cả thư mục host nhạy cảm như `/`, `/etc`, `/var/run/docker.sock` chỉ để ứng dụng ghi một file.** Chọn source và target hẹp nhất.

## 5. `USER`: tiến trình trong container chạy với danh tính nào?

Trong Dockerfile, lệnh:

```dockerfile
USER 10001:10001
```

đặt **UID và GID mặc định** cho các chỉ thị tiếp theo có liên quan và tiến trình container khi không bị runtime override. Về mặt Linux, **quyền filesystem được thực thi theo UID/GID và các cơ chế quyền khác**, không theo việc tên user hiển thị đẹp hay không.

```dockerfile
FROM alpine:3.21

RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app

USER 10001:10001
CMD ["id"]
```

Container sẽ thực thi `id` với UID/GID được cấu hình, nếu image và Engine hỗ trợ.

### Những hiểu lầm phổ biến

- `USER app` **không tự đổi owner** của `/app`, `/data` hoặc file đã được `COPY`.
- `USER 10001` **không tạo tài khoản có tên** trong `/etc/passwd`; tên chỉ hữu ích khi ứng dụng/library yêu cầu lookup.
- `USER app` **không làm Docker Engine trở thành rootless**; daemon và host có cơ chế quyền riêng.
- Non-root user **không vô hiệu tất cả Linux capabilities, kernel vulnerabilities hay misconfigured mounts**.
- Container process có UID 10001 **không đảm bảo** bind-mounted directory trên Linux host thuộc 10001, vì đó là một filesystem khác với metadata riêng.
- `USER` trong Dockerfile có thể bị ghi đè khi chạy bằng `docker run --user` hoặc trường `user:` trong Compose; phải inspect runtime.

### Vì sao chọn UID/GID số rõ ràng?

Dùng UID/GID cố định như `10001:10001` giúp thiết kế ownership và kiểm soát file permission trong image rõ ràng. Trên host nhiều người dùng, cần chọn UID/GID theo chính sách tổ chức; không phải hệ thống nào cũng có cùng ID trống. UID 10001 **chỉ là giá trị minh họa**, không phải một chuẩn bắt buộc.

## 6. Chuẩn bị quyền trong Dockerfile: thứ tự thao tác rất quan trọng

Dockerfile thường cần thực hiện bước tạo thư mục/cấp ownership khi vẫn ở user có quyền phù hợp, rồi mới chuyển sang non-root.

```dockerfile
FROM python:3.12-alpine

RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app \
 && mkdir -p /app /data \
 && chown -R 10001:10001 /app /data

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

USER 10001:10001
CMD ["python", "-u", "/app/app.py"]
```

**Các ý chính:**

1. `RUN` ban đầu tạo group, user và những thư mục cần thiết.
2. `chown` cấp quyền sở hữu cho **đúng path**; không chown toàn bộ `/usr`, `/etc` hoặc root filesystem.
3. `COPY --chown=10001:10001` đặt owner của file được copy vào image, không phụ thuộc owner của file trong build context.
4. `USER` được đặt **sau** khi tạo và cấp ownership.
5. Runtime chỉ cần đọc code; quyền ghi trên `/app` có thể hạn chế thêm khi dùng root filesystem readonly.

Trong image có multi-stage build, cần đảm bảo **file cuối cùng được `COPY --from=...` cũng có owner/permissions phù hợp**. Việc build artifact bằng root trong build stage không bắt buộc runtime chạy bằng root.

### `COPY --chown` và `RUN chown` khác gì?

```dockerfile
COPY --chown=10001:10001 app.py /app/app.py
```

đặt ownership ngay tại bước copy vào layer tương ứng. Trong khi:

```dockerfile
COPY app.py /app/app.py
RUN chown 10001:10001 /app/app.py
```

có thể tạo thêm layer/metadata changes; với file lớn, thiết kế Dockerfile và cách layer được lưu có thể ảnh hưởng kích thước build. `COPY --chown` thường rõ ý định hơn khi file nguồn thuộc build context.

### Quyền đọc và quyền thực thi

File Python được interpreter đọc có thể chỉ cần quyền read. Một executable/binary phải có execute bit. Một thư mục chứa file cần quyền search/execute để truy cập nội dung. Không áp dụng `chmod +x` cho mọi file hoặc `chmod -R 777` để “đảm bảo chạy được”.

## 7. Quyền tối thiểu: owner, group và mode

Linux permissions ở mức cơ bản có ba nhóm **owner/group/other**:

```text
drwxr-x---  app  app  /data
-rw-r-----  app  app  /data/config.json
```

Đối với `/data`:

- Owner `app` có thể đọc/ghi/đi qua thư mục nếu có `rwx`.
- Group `app` có quyền `r-x` trong ví dụ, không thể tự tạo file mới.
- Other không có quyền.
- ACL, SELinux/AppArmor hoặc mount options có thể bổ sung điều kiện khác.

Một service chỉ có một writer thường nên có quyền **đúng owner**. Nếu cần nhiều tiến trình khác UID chia sẻ dữ liệu, có thể thiết kế **GID chung, setgid trên directory và umask/ACL phù hợp** thay vì làm directory world-writable.

### Ví dụ quyền cho thư mục dữ liệu

```bash
# Chỉ trên thư mục test do bạn sở hữu; không chạy trên dữ liệu host khác.
chmod 750 /data
```

Lệnh chỉ minh họa quyền; thực thi **bên trong container** chỉ có tác dụng nếu user được phép thay mode và mount cho phép. Với bind mount, thay mode trong container có thể thay cả metadata source ở host.

### Vì sao `chmod 777` không phải giải pháp mặc định?

```text
chmod -R 777 /data
```

cấp quyền ghi cho nhiều chủ thể ngoài phạm vi cần thiết và thay đổi toàn bộ cây file, bao gồm những file có thể nhạy cảm. Nó có thể làm hệ thống “chạy được” trong lab nhưng phá vỡ bảo mật dữ liệu và masking lỗi ownership thực.

Đúng hơn là **xác định UID/GID của process, owner/mode của đường dẫn và cơ chế mount/namespace**, rồi sửa đúng phạm vi. Không dùng `chown -R` lên một volume production rất lớn khi chưa tính downtime, backup và quyền sở hữu.

## 8. Named volume: đường dẫn trong image và mount thực không phải một thứ

Khi gắn named volume vào `/data`, đường dẫn đó được overlay bởi nội dung volume tại runtime.

```dockerfile
RUN mkdir -p /data && chown -R 10001:10001 /data
```

Nếu image đã chuẩn bị `/data` nhưng **volume tồn tại từ trước** với owner `root:root` và mode không cho UID 10001 ghi, `USER 10001` vẫn có thể gặp `Permission denied`.

### Copy-up khi tạo volume mới

Với một **named volume mới, rỗng** được mount vào directory có dữ liệu trong image, Docker thường **sao chép nội dung ban đầu** từ image vào volume trừ khi cấu hình `volume-nocopy` hoặc cơ chế tương ứng. Metadata/ownership được xử lý theo hành vi của Docker storage backend; cần **kiểm tra trên Engine thực tế**, đặc biệt khi có user namespace remapping.

Vì thế:

- Chuẩn bị directory và ownership trong image giúp trường hợp volume mới.
- Không coi `chown` ở Dockerfile là phép sửa quyền của **volume đã tồn tại**.
- Không dựa vào copy-up để migrate dữ liệu production; nó không thay database migration.
- Nếu image có nhiều file ở mount target, mounting volume có thể che nội dung image ở đó.
- Trên bind mount, **host path** quyết định dữ liệu và ownership, không có cùng copy-up semantics như named volume.

### Chuẩn bị volume được tạo từ trước

Nếu xác định volume legacy sai owner, hãy sửa quyền bằng bước init/migration **được phê duyệt**, xác nhận đúng volume và backup trước khi thao tác.

Ví dụ **chỉ dành cho volume lab riêng**:

```bash
docker run --rm \
  --user 0:0 \
  --mount type=volume,src=app-state,dst=/data \
  --entrypoint sh \
  YOUR_LAB_IMAGE \
  -c 'chown 10001:10001 /data'
```

Lệnh chạy root **tạm thời trong container chuẩn bị dữ liệu** để sửa owner của đúng mount root `/data`, không phải mô hình chạy ứng dụng thường trực. `YOUR_LAB_IMAGE` là placeholder. Nếu directory chứa dữ liệu cũ với nhiều owners, một lệnh chown riêng mount root **không** tự sửa tất cả children và có thể không đủ; cần phân tích trước khi chọn phương án migration quyền.

**Không mặc định chạy một init container root trên host production.** Nếu tổ chức dùng Kubernetes/Swarm hoặc rootless Docker, có thể có các cơ chế group ownership, init job hoặc security context khác cần đánh giá.

## 9. Bind mount: UID/GID bên trong container và trên host

Bind mount đưa một thư mục/file của Docker host vào container, giữ lại các metadata/quyền theo cơ chế filesystem và namespace.

Giả sử trên Linux host:

```text
Host source: /srv/demo-data
Owner:       UID 1000, GID 1000
Mode:        0750

Container process:
UID 10001, GID 10001
```

Nếu không có ACL/group mapping cho phép, process UID 10001 **không thể tự ghi** chỉ vì Dockerfile đã dùng `USER 10001`.

### Kiểm tra từ hai phía

Trên Docker host Linux được phép:

```bash
stat -c '%u:%g %a %n' /srv/demo-data
```

Bên trong container đang chạy:

```bash
docker exec CONTAINER_NAME id
docker exec CONTAINER_NAME ls -ldn /data
```

Đối chiếu UID/GID dạng số, quyền `rwx`, các thư mục cha, mount mode và file cụ thể gặp lỗi. `CONTAINER_NAME` phải được thay bằng tên container thực.

### Các hướng xử lý đúng

1. **Ưu tiên named volume** nếu không cần một đường dẫn host cố định.
2. Nếu cần bind mount, **provision source path** với owner/GID/mode phù hợp trước khi deploy.
3. Dùng group được kiểm soát và quyền group nếu cần chia sẻ nhiều user, không dùng `777`.
4. Cân nhắc POSIX ACL hoặc cơ chế quyền của filesystem khi có yêu cầu phức tạp.
5. Với môi trường có user namespace remap/rootless, phải xét **mapped host IDs** chứ không chỉ so bằng mắt UID trong container.
6. Với Docker Desktop, cơ chế file sharing qua VM/host OS có thể khiến owner/mode hoặc hiệu năng khác Linux native.
7. Với SELinux, mount label/context cũng có thể gây `Permission denied` dù mode bits nhìn như đúng.

Không tự chạy `sudo chown -R 10001:10001 /srv` để sửa một path `/srv/demo-data`: điều đó có thể đổi quyền nhiều workload khác. Xác định **đúng subtree, backup và phạm vi tác động** trước khi sửa.

## 10. Non-root trong container, rootless Docker và user namespace là ba khái niệm khác

| Cơ chế | Điều thay đổi | Điều không tự bảo đảm |
| --- | --- | --- |
| `USER 10001:10001` trong Dockerfile | UID/GID mặc định của process bên trong container | Daemon chạy rootless |
| `docker run --user 10001:10001` | Override user runtime của container | File/volume có owner phù hợp |
| Compose `user: "10001:10001"` | User runtime theo model Compose | Mọi host bind mount ghi được |
| Rootless Docker Engine | Daemon/container được chạy dưới mô hình rootless/user namespaces phù hợp | Application process không phải root bên trong namespace |
| User namespace remapping | Ánh xạ UIDs/GIDs trong container ra dải khác ở host | Không có lỗi quyền bind mount |
| `--read-only` | Root filesystem không cho ghi qua mount rootfs | Các mounts writable cũng bị readonly |
| `no-new-privileges`/capability drop | Giảm khả năng tăng đặc quyền và capabilities | Mọi lỗ hổng runtime/kernel biến mất |

### Vì sao vẫn dùng non-root nếu Docker đã dùng namespaces?

Một tiến trình chạy bằng root trong container có thể có các quyền rộng **trong namespace** và gây thiệt hại đáng kể nếu được cấp mounts, capabilities hoặc bug trong runtime. Chạy non-root giảm phạm vi hành động mặc định và là lớp phòng vệ hữu ích.

Tuy nhiên non-root không thay thế:

- Cập nhật Docker Engine/kernel.
- Giới hạn Linux capabilities/seccomp/AppArmor/SELinux.
- Ngăn mount Docker socket/host filesystem nhạy cảm.
- Xác thực giữa services và secrets management.
- Resource limits, healthchecks, logging/monitoring.
- Image supply-chain controls.

**Không gọi một image “an toàn” chỉ vì `docker inspect` hiển thị `User=10001`**. Cần kiểm tra những mounts, capabilities, network và quyền dữ liệu thực.

## 11. Root filesystem readonly: nguyên tắc bất biến sau khi build

Một cách tăng độ cứng bảo mật (hardening) là chạy container với root filesystem **chỉ đọc**, chỉ cấp những điểm ghi thật sự cần thiết.

Docker CLI:

```bash
docker run --read-only IMAGE
```

Compose:

```yaml
services:
  app:
    image: example/app:1.0
    read_only: true
```

Trong cấu hình này, ghi trực tiếp vào đường dẫn nằm trên root filesystem (không có writable mount riêng) sẽ gặp lỗi dạng:

```text
Read-only file system
```

Mục tiêu không phải “cấm ứng dụng tạo bất kỳ file nào”, mà là làm cho **đường ghi được cho phép trở nên rõ ràng và có thể kiểm toán**.

### Tách các vùng writable

```text
Root filesystem: readonly
  /app       code, dependencies
  /etc       config
  /usr       runtime binaries/libraries

Mount writable:
  /data      named volume cho state
  /tmp       tmpfs cho file tạm
```

Nếu ứng dụng cần thêm `/run`, `/var/cache/app`, socket directory hoặc một thư mục tải file, hãy **xác định nhu cầu thật** rồi mount riêng hoặc đổi app config để dùng path phù hợp.

**Lưu ý:** `--read-only` không làm writable named volumes/bind mounts trở thành readonly. Để ngăn ghi ở một mount cụ thể, cấu hình mount `readonly`/`:ro` theo loại mount.

## 12. Thư mục tạm, cache và `/dev/shm` khi chạy readonly

Nhiều runtime/framework tạo file tạm mà tác giả ứng dụng không để ý:

- Python: `tempfile`, thư viện xử lý ảnh, một số bytecode caches.
- Java: temp directory qua `java.io.tmpdir`, heap dumps hoặc native libraries.
- Node.js: temp files, package cache, npm cache hoặc framework build output.
- Nginx: proxy buffering, pid file và cache tùy cấu hình.
- Trình duyệt headless: profile/cache, sockets, shared memory.
- SQLite: journal/WAL files đặt **bên cạnh database file** nếu dùng cơ chế tương ứng.

Với root filesystem readonly, hãy đặt các path writable vào mounts rõ ràng hoặc cấu hình runtime dùng path bên ngoài `/app`.

Ví dụ:

```bash
docker run \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  --mount type=volume,src=app-state,dst=/data \
  IMAGE
```

Ý nghĩa của một số tùy chọn tmpfs:

| Tùy chọn | Ý nghĩa |
| --- | --- |
| `size=16m` | Giới hạn dung lượng tmpfs theo cơ chế hỗ trợ |
| `mode=1777` | Thư mục kiểu `/tmp`: mọi user được tạo file theo quyền phù hợp, sticky bit hạn chế xóa file người khác |
| `noexec` | Hạn chế thực thi trực tiếp file trên mount |
| `nosuid` | Không sử dụng set-user-ID/set-group-ID bits trên mount |
| `nodev` | Không coi device nodes trong mount như thiết bị hoạt động theo chính sách tương ứng |

**Không dùng `noexec` bừa bãi** nếu ứng dụng hợp lệ thực sự cần thực thi file tạm hoặc native binaries từ `/tmp`; phải đánh giá nhu cầu. Tmpfs vẫn tiêu thụ tài nguyên bộ nhớ và chịu giới hạn cgroup, nên cần sizing và OOM monitoring.

### `PYTHONDONTWRITEBYTECODE` và các biến cache

Với ứng dụng Python thuần:

```dockerfile
ENV PYTHONDONTWRITEBYTECODE=1
```

giúp tránh ghi file `.pyc` khi import modules theo cơ chế Python thông thường. Nó **không** tự ngăn mọi thư viện Python tạo cache/temp files. Tương tự, `HOME`, `XDG_CACHE_HOME`, `TMPDIR`, `java.io.tmpdir` hoặc các biến runtime khác phải được đặt theo nhu cầu framework thực.

## 13. Logs và dữ liệu cấu hình: giảm nhu cầu ghi vào image

Trong Docker, một mô hình log phù hợp cho ứng dụng container là ghi ra:

```text
stdout → thông tin hoạt động
stderr → lỗi/chẩn đoán
```

Docker logging driver/collector thu thập stream theo cấu hình Engine. Ứng dụng không nhất thiết cần `/var/log/myapp/app.log` writable.

Ví dụ trong Python:

```python
import sys

print("service started", flush=True)
print("cannot write data directory", file=sys.stderr, flush=True)
```

Khi đó có thể đọc:

```bash
docker logs CONTAINER_NAME
```

**Không ghi credentials, access tokens, khóa riêng, toàn bộ request chứa PII hoặc dữ liệu nội bộ nhạy cảm** vào logs. Cần giới hạn retention, rotation và quyền đọc log.

### Cấu hình đọc, không ghi

Một file cấu hình app nên được đưa vào image hoặc mount readonly khi thích hợp:

```yaml
services:
  app:
    volumes:
      - type: bind
        source: ./config/app.yaml
        target: /etc/app/app.yaml
        read_only: true
```

Source path này phải tồn tại và được Docker daemon truy cập. Với remote Engine/Docker Desktop, cần hiểu nơi path được resolve và cơ chế sharing. Không đặt file secret plaintext trong repository và coi `read_only: true` là một secret manager.

## 14. Thiết kế đường ghi cho transaction và file atomic

Một ứng dụng có thể ghi file state bằng cách mở file đích và ghi đè trực tiếp. Nếu process bị OOM-kill, host crash hoặc storage bị gián đoạn giữa chừng, file có thể chỉ chứa một phần nội dung.

Một phương án cơ bản với file nhỏ là:

1. Tạo **file tạm trong cùng filesystem/volume** với file đích.
2. Ghi nội dung hoàn chỉnh.
3. Flush và `fsync` file nếu cần giảm rủi ro dữ liệu chưa được đẩy xuống storage.
4. Đổi tên file tạm thành file đích bằng một thao tác replace/rename.
5. Cân nhắc `fsync` directory, durability semantics của filesystem và backup khi cần độ bền nghiêm ngặt.

```text
/data/.counter-tmp-xyz
        ↓ write + fsync
/data/counter.json  ← os.replace (cùng filesystem)
```

**Vì sao không mặc định tạo temp file ở `/tmp`?** Nếu `/tmp` là tmpfs còn `/data` là volume khác filesystem, `rename`/`os.replace` giữa hai filesystem có thể thất bại với lỗi `EXDEV` hoặc không có tính nguyên tử như kỳ vọng. File tạm của thao tác cập nhật bền vững nên nằm **trong `/data`**.

Đây chỉ là một chiến lược file-level đơn giản. Với dữ liệu nghiệp vụ lớn, cập nhật đồng thời hoặc cần transaction/isolation, thường nên dùng database và cơ chế WAL/transaction phù hợp thay vì tự xây kho dữ liệu bằng JSON file.

## 15. Lab xuyên suốt: API Python non-root với state lưu trên volume

Ta xây một HTTP service nhỏ có ba endpoint:

```text
GET  /healthz    → 200 khi server đang xử lý request
GET  /counter    → đọc counter từ /data/counter.json
POST /increment  → tăng counter và ghi atomically vào /data
```

**Mục tiêu kiểm chứng:**

- Process chạy bằng UID/GID `10001:10001`.
- Code nằm trong image tại `/app` và không bị ghi trong runtime.
- `/data` là **named volume** và có thể ghi.
- `/tmp` là tmpfs có giới hạn.
- Khi xóa container rồi tạo container khác dùng cùng volume, counter được giữ.
- Nếu mount sai quyền, app báo lỗi rõ ràng thay vì bật root hoặc `chmod 777`.

### Điều kiện trước khi làm

- Docker Engine/Docker Desktop chạy **Linux containers**, CLI có quyền build/run/inspect.
- Có thể pull `python:3.12-alpine`.
- Dùng một thư mục hoàn toàn mới cho lab, không ghi đè source/data của người khác.
- Tên image `filelab:dev`, container `filelab-web`, volume `filelab-state` phải chưa được workload khác sử dụng.
- Cổng host `18103` còn trống; khi cần đổi, chỉ đổi **host port** bên trái mapping.
- Các ví dụ shell chủ yếu theo Bash/sh; trong PowerShell có thể dùng `curl.exe` và quoting tương ứng.
- Không chạy bài lab trên production host không được cấp phép; không xóa volume nếu chứa dữ liệu của người khác.

## 16. Tạo ứng dụng `app.py`

Cấu trúc thư mục:

```text
filelab/
├── Dockerfile
├── .dockerignore
└── app.py
```

Nội dung `app.py` dùng Python standard library, không cần package bên thứ ba:

```python
import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DATA_DIR = Path(os.environ.get("APP_DATA_DIR", "/data"))
COUNTER_FILE = DATA_DIR / "counter.json"
LOCK = threading.Lock()


def read_counter():
    try:
        with COUNTER_FILE.open("r", encoding="utf-8") as stream:
            return int(json.load(stream)["count"])
    except FileNotFoundError:
        return 0


def write_counter(value):
    temp_path = None
    try:
        fd, path = tempfile.mkstemp(prefix=".counter-", dir=DATA_DIR)
        temp_path = Path(path)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump({"count": value}, stream)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_path, COUNTER_FILE)
        temp_path = None
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def respond(handler, status, payload):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            respond(self, 200, {"status": "ok"})
        elif self.path == "/counter":
            try:
                with LOCK:
                    value = read_counter()
                respond(self, 200, {"count": value})
            except (OSError, ValueError, KeyError) as exc:
                print(f"counter read failed: {exc}", file=sys.stderr, flush=True)
                respond(self, 500, {"error": "storage unavailable"})
        else:
            respond(self, 404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/increment":
            respond(self, 404, {"error": "not found"})
            return
        try:
            with LOCK:
                value = read_counter() + 1
                write_counter(value)
            respond(self, 200, {"count": value})
        except (OSError, ValueError, KeyError) as exc:
            print(f"counter write failed: {exc}", file=sys.stderr, flush=True)
            respond(self, 500, {"error": "storage unavailable"})


def check_writable_storage():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryFile(dir=DATA_DIR) as stream:
        stream.write(b"write-probe")
        stream.flush()


if __name__ == "__main__":
    check_writable_storage()
    print(
        f"uid={os.getuid()} gid={os.getgid()} data={DATA_DIR}",
        flush=True,
    )
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    print("HTTP server listening on 0.0.0.0:8080", flush=True)
    server.serve_forever()
```

### Đọc thiết kế trước khi chạy

- `APP_DATA_DIR=/data` là **contract** đường ghi dữ liệu của ứng dụng.
- `check_writable_storage()` thử ghi file tạm **khi khởi động**; nếu mount readonly hoặc owner sai, process thất bại rõ ràng.
- `LOCK` tránh hai threads trong **cùng process** cùng đọc rồi ghi counter; nó **không** đồng bộ nhiều container/host.
- `tempfile.mkstemp(dir=DATA_DIR)` tạo file tạm **trong cùng volume** với file đích; `os.replace` không đòi hỏi đổi tên xuyên filesystem.
- `flush`/`fsync` file giúp tăng mức tin cậy khi ghi; đối với durability nghiêm ngặt vẫn cần kiểm tra filesystem, `fsync` directory và backup.
- `/healthz` chỉ kiểm tra khả năng xử lý HTTP tại thời điểm gọi; **không chứng minh storage còn writable về sau**.
- Lệnh `print` ghi ra stdout; lỗi ghi dữ liệu được ghi ra stderr.

**Giới hạn bảo mật và tính đúng đắn:** ứng dụng này dành cho lab, không có authentication/TLS/rate limiting và không phải database đa replica. Không publish nó ra LAN/Internet thật hoặc dùng lưu dữ liệu nghiệp vụ.

## 17. Dockerfile: tạo user, chuẩn bị thư mục và chuyển quyền

Nội dung `Dockerfile`:

```dockerfile
FROM python:3.12-alpine

RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app \
 && mkdir -p /app /data \
 && printf 'seed\n' > /data/.volume-seed \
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

### Phân tích từng lựa chọn

1. **`python:3.12-alpine`** là base runtime có Python. Production nên khóa digest và có kế hoạch cập nhật lỗ hổng.
2. **`addgroup`/`adduser`** tạo principal có danh tính rõ ràng trong image; quyền sử dụng UID/GID có thể được inspect.
3. **`/app`** là directory chứa code; runtime không phải ghi source.
4. **`/data`** là directory sẽ được mount một volume ở runtime. File `.volume-seed` chỉ để minh họa trường hợp copy-up của volume mới, không có giá trị nghiệp vụ.
5. **`COPY --chown`** làm owner của code là UID/GID ứng dụng, nhưng quyền ghi runtime sẽ còn được giới hạn bằng `--read-only`.
6. **`PYTHONDONTWRITEBYTECODE=1`** giảm nhu cầu ghi bytecode cache.
7. **`TMPDIR=/tmp`** chỉ dẫn thư viện tempfile trong những trường hợp phù hợp; atomic file của app vẫn ở `/data`.
8. **`USER 10001:10001`** đặt non-root process mặc định.
9. **`EXPOSE 8080`** là metadata, không tự mở host port.
10. **Exec-form `CMD`** không cần shell cho tiến trình chính.

### `.dockerignore`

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

Đừng copy dữ liệu production hoặc credentials vào image. `.dockerignore` hỗ trợ thu nhỏ context nhưng **không phải secret manager**; code/build scripts vẫn phải được review.

**Không khai báo `VOLUME /data` trong Dockerfile của lab.** Mount được quyết định rõ tại `docker run`/Compose, tránh có anonymous volume phát sinh không chủ ý khi quên cấu hình storage. `VOLUME` cũng không tự bảo đảm backup hoặc quyền đúng.

## 18. Build image và kiểm tra danh tính mặc định

Từ thư mục có `Dockerfile` và `app.py`:

```bash
docker build --pull -t filelab:dev .
```

Lệnh build tạo image; nó **không tự chạy** container hoặc gắn named volume. `--pull` yêu cầu builder kiểm tra base image mới theo tag, nhưng không thay quá trình pin digest/scan/provenance của release.

Quan sát image config:

```bash
docker image inspect filelab:dev --format \
  'user={{.Config.User}} cmd={{json .Config.Cmd}}'
```

Giá trị kỳ vọng:

```text
user=10001:10001 cmd=["python","-u","/app/app.py"]
```

Một lượt kiểm tra process user đơn giản:

```bash
docker run --rm --entrypoint id filelab:dev
```

Kết quả sẽ hiển thị UID/GID non-root nếu image và Engine thực thi như cấu hình. Không lấy kết quả này làm bằng chứng mọi writable mount thực tế đã cấp quyền đúng, vì ở đây chưa mount `/data`.

## 19. Chạy với named volume và root filesystem readonly

### 19.1. Tạo volume đúng tên của lab

```bash
docker volume create filelab-state
docker volume inspect filelab-state
```

Đừng tự suy luận đường dẫn volume từ máy laptop; trên Docker Desktop volume thường nằm trong Linux VM. Khi Docker context trỏ tới daemon từ xa, volume cũng thuộc **daemon đó**.

### 19.2. Tạo container từ image đã build

```bash
docker run -d \
  --name filelab-web \
  --user 10001:10001 \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  --mount type=volume,src=filelab-state,dst=/data \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  --pids-limit=64 \
  --memory=128m \
  -p 127.0.0.1:18103:8080 \
  filelab:dev
```

Ý nghĩa:

| Cờ | Vai trò |
| --- | --- |
| `--user 10001:10001` | Xác nhận non-root runtime, đồng nhất với `USER` trong image |
| `--read-only` | Không ghi vào root filesystem |
| `--tmpfs /tmp:...` | Chỉ cho dữ liệu tạm ghi vào `/tmp` có quota và mount options |
| `--mount type=volume,...` | Cho dữ liệu state ghi bền vào `/data` |
| `--cap-drop=ALL` | Giảm Linux capabilities không cần thiết cho API mẫu |
| `no-new-privileges:true` | Hạn chế một số cách tăng đặc quyền khi thực thi tiến trình |
| `--pids-limit=64` | Giới hạn số tasks/processes theo môi trường hỗ trợ |
| `--memory=128m` | Giới hạn memory cgroup nếu Engine/kernel hỗ trợ |
| `-p 127.0.0.1:18103:8080` | Bind host port vào loopback cho lab, không mở mọi interface |

Các cờ hardening/resource giới hạn có thể khác về mức hỗ trợ giữa Linux Engine, rootless Docker và Docker Desktop. **Hãy inspect kết quả và chạy thử trên đúng môi trường**, không kết luận hiệu lực từ chuỗi lệnh.

### 19.3. Kiểm tra container đã khởi động

```bash
docker ps --filter name=filelab-web
docker logs filelab-web
```

Dòng log kỳ vọng gần giống:

```text
uid=10001 gid=10001 data=/data
HTTP server listening on 0.0.0.0:8080
```

Nếu container đã thoát:

```bash
docker ps -a --filter name=filelab-web
docker logs filelab-web
```

Lỗi `Permission denied` ngay trong `check_writable_storage()` là **tín hiệu quyền volume cần kiểm tra**. Không đổi ngay sang `--user 0` hoặc `chmod 777`; xem UID/GID/owner/mode và chính sách mount trước.

## 20. Gọi API và xác minh dữ liệu thực sự được ghi

Trên **Docker host** hoặc môi trường Docker Desktop có port forwarding phù hợp:

```bash
curl --fail --show-error http://127.0.0.1:18103/healthz
curl --fail --show-error http://127.0.0.1:18103/counter
curl --fail --show-error -X POST http://127.0.0.1:18103/increment
curl --fail --show-error -X POST http://127.0.0.1:18103/increment
curl --fail --show-error http://127.0.0.1:18103/counter
```

Giả định đây là volume mới và không có lượt cập nhật trước đó, các response tương đương:

```json
{"status":"ok"}
{"count":0}
{"count":1}
{"count":2}
{"count":2}
```

Lệnh `curl` chạy trên host **không tự truy cập `127.0.0.1` của remote daemon**. Nếu Docker CLI dùng remote context, phải xác định host/SSH tunnel hoặc đường routing phù hợp và được phê duyệt.

### Quan sát user, mount và đường ghi

```bash
docker exec filelab-web id
docker exec filelab-web ls -ldn /app /data /tmp
docker exec filelab-web ls -ln /data
```

Kết quả cần chứng minh:

- Process/exec mặc định chạy UID/GID 10001.
- `/data` có quyền tạo file cho process đó.
- Có file `/data/counter.json` thuộc phạm vi volume.
- `/app` chứa code nhưng không cần là nơi ghi runtime.

Quan sát mount/readonly config qua Engine:

```bash
docker inspect filelab-web --format \
  'user={{.Config.User}} readonly={{.HostConfig.ReadonlyRootfs}} mounts={{json .Mounts}}'
```

Kiểm tra `Type=volume`, `Destination=/data`, `RW=true`. Thuộc tính `ReadonlyRootfs=true` cho biết rootfs được yêu cầu readonly, **không làm `/data` readonly**.

### Thử ghi sai đường dẫn

Lệnh sau là **bài thử âm tính có chủ đích**:

```bash
docker exec filelab-web \
  sh -c 'echo should-fail > /app/forbidden.txt'
```

Khi root filesystem thực sự readonly, dự kiến lỗi `Read-only file system`. Đây là kết quả **mong muốn**: code directory không được ghi ở runtime.

Đừng coi việc nhận lỗi này là dấu hiệu container hỏng; ứng dụng được thiết kế chỉ ghi `/data` và `/tmp`.

## 21. Kiểm thử persistence sau khi thay container

Đầu tiên đọc counter để lưu baseline:

```bash
curl --fail http://127.0.0.1:18103/counter
```

Sau đó dừng và xóa **đúng container lab**:

```bash
docker stop filelab-web
docker rm filelab-web
```

Tạo container **mới** dùng lại **cùng volume `filelab-state`**:

```bash
docker run -d \
  --name filelab-web \
  --user 10001:10001 \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  --mount type=volume,src=filelab-state,dst=/data \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  --memory=128m \
  -p 127.0.0.1:18103:8080 \
  filelab:dev
```

Đọc lại:

```bash
curl --fail --show-error http://127.0.0.1:18103/counter
```

Giá trị mong đợi **vẫn như trước khi xóa container**. Đó là bằng chứng dữ liệu đang được đọc từ volume được gắn lại, không chỉ từ writable layer đã mất.

### Khi nào phép thử này không đạt?

- Container mới dùng **volume khác tên** hoặc sai Docker context.
- Counter trước đó thực ra được ghi trong writable layer thay vì `/data`.
- Volume cũ bị xóa hoặc `docker compose down -v` đã chạy.
- Volume còn dữ liệu nhưng owner/mode không phù hợp UID/GID runtime mới.
- Application thay đổi định dạng/file path hoặc đọc sai environment.
- Storage driver/host gặp lỗi I/O hoặc application chưa hoàn tất flush dữ liệu.

Không sửa bằng cách recreate volume mới ngay: điều đó có thể **làm mất cơ hội khôi phục dữ liệu gốc**. Kiểm tra đúng đối tượng và backup trước.

## 22. Compose: khai báo user, readonly, tmpfs và volume nhất quán

Sau khi hiểu CLI, có thể dùng Compose để mô tả cấu hình runtime một cách kiểm tra được.

Để dùng đúng cấu trúc lab trên, tạo **một file `compose.yaml` trong thư mục `filelab/`**, cùng cấp với `Dockerfile` và `app.py`:

```yaml
name: filelab-compose

services:
  app:
    build:
      context: .
      dockerfile: Dockerfile
    user: "10001:10001"
    environment:
      APP_DATA_DIR: /data
      PYTHONDONTWRITEBYTECODE: "1"
      TMPDIR: /tmp
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777
    volumes:
      - type: volume
        source: app-state
        target: /data
    ports:
      - "127.0.0.1:18104:8080"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    pids_limit: 64
    mem_limit: 128m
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
  app-state:
```

**Lưu ý:** Compose project `filelab-compose` tạo named volume có tên quản lý theo project, thường tương đương `filelab-compose_app-state`. Đây **không tự là** volume `filelab-state` được tạo ở lab Docker CLI. Muốn dùng lại chính volume CLI, cần khai báo volume `external`/`name` phù hợp và xác minh, không nên dựa vào tên rút gọn.

### Kiểm tra Compose trước khi chạy

```bash
docker compose version
docker compose config
docker compose up -d --build
docker compose ps
```

Sau khi app chạy:

```bash
curl --fail http://127.0.0.1:18104/counter
curl --fail -X POST http://127.0.0.1:18104/increment
docker compose logs --tail=50 app
```

Một Compose service có healthcheck không có nghĩa tự phục hồi nếu app bị unhealthy. Docker Engine và chính sách orchestrator quyết định hành động; healthcheck ở đây chủ yếu giúp quan sát service và readiness cơ bản.

### Đọc config thực của container

```bash
docker compose ps -q app
```

Thay `CONTAINER_ID` bằng output thực của lệnh trước:

```bash
docker container inspect CONTAINER_ID --format \
  'user={{.Config.User}} readonly={{.HostConfig.ReadonlyRootfs}} memory={{.HostConfig.Memory}} mounts={{json .Mounts}}'
```

`docker compose config` xác minh **model mong muốn**. `docker inspect` xác minh **container thực** đã được Engine tạo với cấu hình nào. Nếu kernel/Engine không hỗ trợ một hạn mức, cần thêm telemetry/cgroup checks.

### Kiểm thử persistence với Compose

```bash
docker compose down
docker compose up -d
curl --fail http://127.0.0.1:18104/counter
```

Theo cấu hình thông dụng, **named volume vẫn được giữ** qua `down` không có `-v`, nên counter được duy trì. Trước khi làm, bảo đảm project name và file set đúng, không nhầm với project khác.

**Cảnh báo:** `docker compose down -v` có thể xóa named volumes của project, gồm dữ liệu counter. Không sử dụng cờ này trên deployment có dữ liệu cần giữ nếu chưa được phép và có backup phù hợp.

## 23. Thực hành bind mount: mô phỏng và chẩn đoán lỗi UID/GID

Bài này chỉ nên thực hiện trên **Linux host hoặc môi trường có cơ chế bind mounts rõ ràng**, với một thư mục thử nghiệm do người học sở hữu. Không chạy với path production.

### Chuẩn bị đường dẫn nguồn

Trên Docker host Linux:

```bash
mkdir -p ./filelab-host-state
stat -c '%u:%g %a %n' ./filelab-host-state
```

Giả sử source directory thuộc UID/GID của người dùng host, chẳng hạn `1000:1000`, mode `0755`. Container process UID 10001 có thể đọc/traverse nhưng **không ghi được** vào directory nếu không có ACL phù hợp.

Chạy một lần thử **không xóa dữ liệu**:

```bash
docker run --rm \
  --user 10001:10001 \
  --mount "type=bind,src=$(pwd)/filelab-host-state,dst=/data" \
  --entrypoint sh \
  filelab:dev \
  -c 'id; ls -ldn /data; touch /data/probe.txt'
```

Trên Bash/sh ở Linux, `$(pwd)` trả đường dẫn thư mục hiện tại. Trong PowerShell, cú pháp nội suy đường dẫn khác; không copy nguyên mẫu này sang Windows mà không điều chỉnh. Nếu Engine là remote, path nguồn phải có trên daemon host.

Nếu nhận `Permission denied`, hãy **đối chiếu UID/GID thực của source và container**. Không sửa nguyên nhân bằng cách cấp quyền `777` toàn directory.

### Cấp quyền đúng trong môi trường lab

Nếu thực sự được phép thay owner **chỉ của thư mục lab mới tạo**, một ví dụ Linux host:

```bash
# Chỉ trên thư mục thử nghiệm không có dữ liệu quan trọng.
sudo chown 10001:10001 ./filelab-host-state
chmod 750 ./filelab-host-state
```

Việc này cần quyền quản trị host và không phù hợp với mọi rootless/userns/ACL/SELinux configuration. Nếu tổ chức không cho phép thay owner, dùng group/ACL được cấp phép hoặc named volume, thay vì thử tìm cách vượt bảo mật host.

Thử lại lệnh chẩn đoán ở trên. Nếu vẫn lỗi, cần xem quyền **các thư mục cha**, mount readonly, SELinux labels, filesystem capability, Docker context và UID remapping.

### Với Docker Desktop hoặc remote Engine

- Docker Desktop có cơ chế VM + host file sharing riêng; UID/GID hiển thị trong container không nhất thiết ánh xạ như Linux native host.
- Remote Docker CLI không tự mang thư mục của laptop vào remote daemon bằng `--mount type=bind`.
- Nếu source không tồn tại hoặc không được share tới Engine, bind mount có thể thất bại ngay khi tạo container.
- Không tự động sửa bằng cách bật toàn bộ file sharing hoặc mount host home directory; chỉ cấp đúng path cần thiết.

## 24. Secrets, quyền filesystem và dữ liệu nhạy cảm

Chạy non-root là một lớp bảo vệ, nhưng ứng dụng còn cần truy cập credentials, khóa ký, token hoặc chứng chỉ.

**Không** đưa secret vào Dockerfile:

```dockerfile
# Không làm như thế này trong image phát hành.
ENV API_TOKEN=plaintext-secret
```

Một giá trị được gắn vào image metadata/layers có thể lộ qua build logs, image inspection hoặc artifact distribution. Tương tự, không truyền token qua `ARG` với kỳ vọng chắc chắn nó biến mất khỏi history/provenance.

### Phân biệt cấu hình và secret

| Loại | Cách xử lý khuyến nghị |
| --- | --- |
| Cổng, feature flags, log level | Runtime env/config thông thường |
| TLS trust bundle public | Readonly image hoặc config mount |
| Token/DB password/private key | Secret manager hoặc secret mount được phê duyệt |
| File chứa dữ liệu người dùng | Volume/object storage có encryption/ACL/backup |
| Crash dumps/profiles | Giới hạn truy cập, retention và nơi lưu |
| HTTP logs | Redact secret/PII, dùng stdout/stderr và logging policy |

### Non-root và secret mounts

Khi secret được mount thành file, cần đảm bảo UID/GID runtime **có quyền đọc**, nhưng không cấp quyền rộng cho tất cả người dùng. Tùy nền tảng Compose, Swarm, Kubernetes hoặc secret manager, cách map owner/mode của secret file có thể khác. Không giả định `uid`, `gid`, `mode` trong một Compose cấu hình sẽ luôn được thực thi giống nhau với mọi backend.

Nếu một service chạy UID 10001 không đọc được secret, hãy kiểm tra **quyền mount** và cơ chế cấp secret thay vì chuyển cả ứng dụng sang root. Không ghi nội dung secret vào log để “chẩn đoán”.

## 25. Giới hạn tài nguyên và ảnh hưởng tới đường ghi dữ liệu

Thiết kế đường ghi không tách khỏi giới hạn RAM, CPU, I/O và đĩa.

### Tmpfs và memory cgroup

Một tmpfs lớn cho `/tmp` hoặc `/run` có thể gây tăng áp lực bộ nhớ. Nếu container dùng:

```bash
--memory=128m
```

và một request tạo file tạm 200 MiB trong tmpfs, ứng dụng có thể gặp lỗi không còn chỗ trong tmpfs, memory pressure hoặc OOM tùy cơ chế mount/cgroup/host.

### Named volume và disk capacity

Named volume không tự có quota đĩa chỉ vì container bị giới hạn RAM. Upload không giới hạn hoặc logs ghi file vào volume có thể làm đầy filesystem của Docker host/VM. Cần cân nhắc:

- Quota/retention và object storage lifecycle.
- Chặn file upload quá lớn và giới hạn request body.
- Streaming thay vì buffer toàn bộ vào RAM/tmpfs.
- Theo dõi disk usage, inode usage, I/O latency và error rates.
- Backup, restore drills và dự báo dung lượng.
- Không lạm dụng bind mount rộng ra host root để “tăng chỗ trống”.

### Resource limits không thay filesystem permissions

`--memory`, `--cpus`, `--pids-limit` hạn chế tài nguyên theo cơ chế tương ứng. Chúng **không cấp quyền ghi** vào `/data`; cũng không bảo vệ dữ liệu nếu user có quyền đọc/ghi quá rộng. Phải kết hợp resource limits, filesystem ownership và application access controls.

## 26. Lỗi thường gặp và cách tìm nguyên nhân

| Hiện tượng | Nguyên nhân có thể | Điều cần kiểm tra |
| --- | --- | --- |
| App non-root báo `Permission denied` tại `/data` | Owner/mode volume không cho UID/GID ghi | `id`, `ls -ldn /data`, mount info |
| Dockerfile đã `chown /data` nhưng volume cũ vẫn lỗi | Mount che directory image; volume có metadata riêng | `docker inspect .Mounts`, volume ownership |
| Bind mount trên Linux không ghi được | Host owner 1000 nhưng container UID 10001 | Host `stat`, group/ACL, UID mapping |
| Cùng Compose file nhưng Docker Desktop có quyền khác Linux | VM/file-sharing backend khác | Docker context, host filesystem và Desktop settings |
| Đã dùng `--read-only`, app fail ở `/tmp` | Chưa tạo writable tmpfs | Xem `--tmpfs`, `TMPDIR`, runtime temp path |
| Rootfs readonly nhưng app vẫn ghi được `/data` | `/data` là writable mount riêng | Đúng theo thiết kế; inspect mounts |
| App fail khi ghi SQLite WAL | DB path writable nhưng parent/journal path không đúng | Mount, owner, journal/WAL cùng directory |
| `os.replace` báo `EXDEV` | Temp file và file đích khác filesystem | Tạo temp file **trong volume đích** |
| Ghi log vào `/var/log/app.log` thất bại | Root filesystem readonly | Đổi sang stdout/stderr hoặc mount riêng |
| App ghi vào `/home/app/.cache` nhưng path không có | User không có home hoặc readonly home | Cấp HOME/XDG cache dir có chủ đích |
| Python tạo `__pycache__` thất bại | Code directory readonly | `PYTHONDONTWRITEBYTECODE`, xem thư viện khác |
| `USER app` nhưng file vẫn root-owned | `COPY` mặc định không đổi owner | `COPY --chown`, tạo dir/chown trước `USER` |
| `chmod 777` làm app chạy nhưng vi phạm policy | Đã mở quyền cho mọi user | Thiết kế owner/GID/ACL tối thiểu |
| `id` báo non-root nhưng có thể sửa host data | Bind mount cho quyền ghi host nhạy cảm | Giảm phạm vi mount, ACL/LSM, không suy luận USER đủ |
| `docker exec -u 0` chạy được nhưng process chính lỗi | Debug user khác runtime user | Kiểm tra lại dưới user thực của PID 1 |
| Restart container vẫn có file, recreate thì mất | File ở writable layer | Gắn volume đúng target |
| Sau `down -v`, state biến mất | Named volume đã bị xóa | Backup/restore, tránh `-v` với dữ liệu thật |
| Compose tạo volume khác dự kiến | Project name thay đổi | `docker compose config`, `docker volume ls`, inspect mounts |
| File trong image bị “mất” khi mount volume | Mount che nội dung image ở target | Review volume copy-up và path thiết kế |
| `read_only: true` có trong YAML nhưng app vẫn ghi vào `/tmp` | Tmpfs writable riêng | Đúng thiết kế; kiểm tra mount readonly/size |
| Chỉ `/dev/shm` hết chỗ | Shared memory mount có giới hạn riêng | `--shm-size`, workload và memory usage |
| Healthcheck vẫn healthy trong khi `/data` hỏng | Probe chỉ kiểm tra HTTP liveness | Bổ sung readiness/telemetry phù hợp, không ghi nặng |
| Ghi file thành công nhưng dữ liệu corrupt sau crash | Không flush/fsync, consistency model không đủ | Atomic replace, WAL/DB, crash tests/backup |
| Running user khác image config | Compose `user:` hoặc Docker `--user` override | `.Config.User`, Compose model, `id` trong container |
| Rootless Docker vẫn bị lỗi permission | User namespace mapping và mount metadata | Daemon/userns config, host mapping và ACL |
| `noexec` trên tmpfs làm tool thất bại | Chương trình cần thực thi file từ temp | Review tool behavior và mount options |
| App fail khi port 80 mà đã drop capabilities | Privileged port rules/platform khác nhau | Dùng high port hoặc thiết kế capability phù hợp |
| OOM khi app xử lý file lớn | Buffer nhiều trong RAM/tmpfs | Streaming, quota, memory cgroup và peak usage |
| Image có `VOLUME` sinh mount ngoài ý muốn | Anonymous volume từ image metadata | Inspect mounts, đặt explicit Compose volumes |

### Trình tự điều tra

1. Xác minh **Docker context**, container ID và image được dùng.
2. Xem `docker inspect` với `.Config.User`, `.HostConfig.ReadonlyRootfs` và `.Mounts`.
3. Đọc application logs để xác định **đường dẫn chính xác** và syscall bị từ chối.
4. Kiểm tra UID/GID của process runtime, ownership/mode/ACL của file và mọi parent directories.
5. Xác định mount type: overlay writable layer, named volume, bind hay tmpfs.
6. Kiểm tra `RW`, mount options, SELinux/AppArmor, user namespace/rootless mapping.
7. Đối chiếu ý định dữ liệu: cần persistent hay chỉ là temp/cache?
8. Sửa **đúng path/quyền**, không mở quyền toàn rootfs và không xóa volume.
9. Recreate/test lại trên image, runtime user, kernel/Engine và host storage thật.
10. Kiểm chứng **tính bền sau recreate**, lỗi âm tính khi ghi sai path và quan sát resource usage.

## 27. Các phép kiểm bảo mật và hồi quy trong CI

Một pipeline tốt cần kiểm tra không chỉ “app chạy được” mà còn **đường ghi không mong muốn bị từ chối**.

### Kiểm tra tĩnh

- Dockerfile có `USER` non-root sau các bước yêu cầu quyền build.
- Không có secret/credential plaintext trong `ARG`, `ENV`, build context hoặc committed files.
- `COPY`/`WORKDIR`/owner của code rõ ràng; không có `chmod -R 777`.
- Không đặt dữ liệu ứng dụng trong `/app` hoặc writable layer nếu cần bền.
- Compose có volume mount tại đúng target và không dùng host bind path quá rộng.
- `read_only`, capabilities, `no-new-privileges`, resource limits được cấu hình theo policy.
- App logs viết ra stdout/stderr, không bắt buộc writable `/var/log`.

### Kiểm tra runtime

```bash
docker image inspect filelab:dev --format '{{.Config.User}}'
docker container inspect filelab-web --format \
  'user={{.Config.User}} readonly={{.HostConfig.ReadonlyRootfs}}'
docker container inspect filelab-web --format '{{json .Mounts}}'
docker exec filelab-web id
```

Kết hợp với:

1. **Positive test:** ghi được vào `/data`, dữ liệu giữ qua recreate.
2. **Negative test:** không ghi được vào `/app` khi rootfs readonly.
3. **Wrong-owner test:** mount có owner sai tạo lỗi rõ ràng, không tự đổi quyền toàn host.
4. **Low-storage test:** quota/file size được xử lý có kiểm soát.
5. **Crash test:** thử kill/restart trên môi trường test, kiểm tra file consistency và recovery.
6. **Multi-platform test:** kiểm tra UID/GID/filesystem behavior trên Linux AMD64/ARM64 đích, Desktop/rootless nếu đó là mục tiêu hỗ trợ.
7. **Telemetry:** phát hiện permission errors, disk-full, OOM và health degradation.

**Không chạy destructive tests hoặc đổi permissions trên volume production.** Dùng dữ liệu giả và container/project cô lập.

## 28. Checklist triển khai production

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Mọi đường ghi đã được kiểm kê? | Write-path contract cho state/temp/cache/log |
| Dữ liệu quan trọng có storage bền? | Named volume/managed storage đúng target |
| App chạy non-root ở runtime thực? | `USER`, Compose `user`, `docker inspect`, `id` |
| Ownership và mode của mount đúng? | UID/GID, ACL/SELinux, host/volume inspection |
| Có cần ghi vào root filesystem? | Nếu không, `read_only: true` đã kiểm thử |
| `/tmp` và `/run` có đúng writable mount? | Tmpfs size/mode/noexec theo nhu cầu |
| Code và configs chỉ cần đọc? | File permissions, mount readonly, secret policy |
| Thư mục cha có quyền traverse? | `x` bits/ACL cho đường dẫn đầy đủ |
| App có ghi cache ẩn ở home? | HOME/XDG_CACHE_HOME/TMPDIR và runtime tests |
| Bind mount có đúng host daemon? | Local/remote Engine, Desktop sharing, context |
| Có tránh mở quyền `777` và root lâu dài? | Static checks và security review |
| Image build có `COPY --chown`? | Image file owner, multi-stage runtime paths |
| Named volume cũ có migration quyền? | Kế hoạch backup/init/ownership phù hợp |
| Có dữ liệu dùng chung giữa replicas? | Concurrency, locking, transactions, object storage |
| Có bảo vệ khi OOM/SIGKILL? | Atomic writes/WAL, backup, crash recovery |
| Tmpfs có memory quota và theo dõi? | cgroup/memory + file-size monitoring |
| Volume có dung lượng/quota/backup? | Capacity alerts và restore drills |
| App log có an toàn? | stdout/stderr, redaction, rotation và retention |
| Secrets có quyền đọc tối thiểu? | Secret manager, file ACL/rotation |
| Có hardening khác? | Cap drop, seccomp/LSM, no-new-privileges |
| Không mount Docker socket/host root? | Mount inventory, policy gate |
| Có kiểm thử persistence sau recreate? | Kết quả test image/Compose runtime |
| Có kiểm thử ghi sai đường dẫn? | Negative tests trong CI |
| Deploy đúng image/platform? | Digest, provenance và native runtime check |
| Có runbook khắc phục lỗi quyền? | Logs, id, owner/mode, mount type, remediation |

**Tiêu chí đạt:** ứng dụng **chạy được bằng user không phải root**, **chỉ ghi vào các mount/đường dẫn được cho phép**, **không mất dữ liệu cần lưu khi container được thay**, và **không cần nâng quyền toàn container hay chmod rộng** để hoạt động.

## 29. Câu hỏi tự kiểm tra

1. Vì sao ghi vào writable layer của container không thích hợp cho dữ liệu cần giữ qua recreate?
2. Dừng/khởi động lại cùng container và xóa/tạo container mới khác nhau ra sao về dữ liệu?
3. Các đường dẫn `/app`, `/data`, `/tmp` và `/run` nên có mục đích khác nhau như thế nào?
4. Khi nào dùng named volume, bind mount và tmpfs?
5. `USER 10001:10001` thay đổi điều gì? Nó có làm Docker daemon rootless không?
6. Vì sao cần phân biệt tên user và UID/GID thực trong Linux?
7. Tại sao `USER app` không tự chown các file đã COPY vào image?
8. `COPY --chown=10001:10001` giải quyết vấn đề gì?
9. Vì sao nên tạo directory và cấp quyền trước khi chuyển sang non-root trong Dockerfile?
10. Một thư mục có quyền read nhưng thiếu execute có thể gây lỗi gì?
11. Vì sao `chmod -R 777 /data` là cách sửa lỗi quyền không an toàn?
12. Điều gì xảy ra nếu named volume cũ được mount lên `/data` mà nó vẫn do root sở hữu?
13. Docker volume copy-up khác gì bind mount và writable layer?
14. Tại sao dữ liệu trong volume không tự mất khi `docker compose down` thông thường?
15. Vì sao `docker compose down -v` cần được kiểm soát đặc biệt?
16. `--read-only` có làm mọi named volumes trong container readonly không?
17. Vì sao chạy readonly có thể cần tạo writable `/tmp` riêng?
18. `mode=1777`, `noexec`, `nosuid`, `nodev` giúp gì trong một tmpfs?
19. Với Python, `PYTHONDONTWRITEBYTECODE=1` có chặn mọi cache/temp writes không?
20. Vì sao nên gửi application logs ra stdout/stderr?
21. Trong lab, vì sao file tạm cho `counter.json` phải nằm trong `/data` thay vì `/tmp`?
22. Việc `os.replace` và `fsync` file có đủ thay database transactions/backup không?
23. Có thể chạy cùng JSON counter app trên nhiều replicas và vẫn tránh lost update không? Vì sao?
24. Vì sao app non-root ghi được named volume nhưng không ghi được bind mount host khác owner?
25. Docker Desktop và remote Engine làm việc kiểm tra source path của bind mount khác Linux native như thế nào?
26. Rootless Docker và container chạy non-root khác nhau ở điểm nào?
27. Làm cách nào đọc UID/GID, readonly rootfs và mount ownership từ container/Engine?
28. Khi ứng dụng bị `Permission denied` ở `/data`, các bước chẩn đoán nào cần thực hiện trước khi đổi quyền?
29. Nếu service ghi dữ liệu vào `/app/state.json`, phải thay thiết kế thế nào để giữ qua recreate?
30. Vì sao healthcheck chỉ gọi `/healthz` chưa chắc phát hiện storage hết chỗ hoặc mất quyền ghi?
31. Khi `/tmp` là tmpfs, cách ứng dụng dùng nhiều file tạm tác động tới memory/OOM thế nào?
32. Một image đã được quét CVE và chạy non-root có an toàn nếu mount Docker socket không?
33. Làm thế nào kiểm thử bằng chứng root filesystem readonly mà không phá dữ liệu?
34. Trước khi dùng một init job chạy root để sửa volume cũ, cần kiểm tra những rủi ro nào?
35. Vì sao nên ghi rõ write-path contract cho mỗi service trước khi thiết kế Compose/Dockerfile?
36. Những phép thử CI nào chứng minh dữ liệu được giữ, quyền tối thiểu có hiệu lực và không cần writable rootfs?

**Ghi nhớ:** Container hóa an toàn bắt đầu từ **đường dẫn ghi dữ liệu**: giữ code/config trong image **chỉ đọc**, đưa state cần bền vào **named volume hoặc external storage**, đưa dữ liệu tạm vào **tmpfs hoặc thư mục tạm có giới hạn**, và chuyển logs ra **stdout/stderr**. Đặt **`USER` non-root**, chuẩn bị owner/mode bằng `COPY --chown`/`chown` có phạm vi, rồi kiểm chứng UID/GID và mounts **ở runtime thực**. **`--read-only` không cấm ghi trên writable volumes/tmpfs**; nó biến những đường ghi hợp lệ thành các ngoại lệ rõ ràng. Đừng dùng `chmod 777` hoặc root làm cách sửa mặc định; hãy chẩn đoán **path, owner/group, ACL, namespace, mount type và vòng đời dữ liệu**, rồi kiểm thử lại sau khi container được recreate.
