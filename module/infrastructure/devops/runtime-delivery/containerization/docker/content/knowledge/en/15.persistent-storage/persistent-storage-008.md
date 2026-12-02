# Quyền sở hữu, UID/GID và quyền đọc ghi dữ liệu

Một ứng dụng chạy bình thường khi ghi vào thư mục tạm trong container, nhưng sau khi gắn volume vào đường dẫn `/data`, ứng dụng báo `Permission denied`. Bạn đổi Dockerfile sang `USER 10001` mà lỗi vẫn còn; chạy lại bằng root thì ghi được, nhưng các file mới trên bind mount lại thuộc sở hữu một tài khoản không mong muốn ở máy host. Trong môi trường khác, ứng dụng đọc được file nhưng không tạo hoặc xóa được file mới trong cùng thư mục.

Để giải quyết các tình huống này, cần hiểu rằng **Docker không thay thế cơ chế kiểm tra quyền của filesystem**. Trên Linux, kernel kiểm tra định danh tiến trình, **UID** (user ID), **GID** (group ID), nhóm bổ sung, mode bits, ACL, các mount và cơ chế bảo mật khác. Container cung cấp môi trường cách ly, còn volume/bind mount đưa dữ liệu có vòng đời riêng vào môi trường ấy. Một thay đổi `USER` trong image không tự đổi chủ sở hữu của dữ liệu đã nằm trên volume.

Bài thuộc chương **Dữ liệu bền vững** của module Docker. Mục tiêu là kiểm soát quyền sở hữu, quyền đọc/ghi và khả năng chia sẻ dữ liệu an toàn khi dùng Docker Engine, Dockerfile và Compose, đặc biệt khi triển khai hoặc thay thế container.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đọc và giải thích UID/GID, các quyền `rwx`, owner/group/others, `umask`, quyền trên thư mục và nhóm bổ sung.
2. Hiểu quan hệ giữa `USER` trong Dockerfile, `docker run --user`, Compose `user` và chủ sở hữu file trên mount.
3. Phân biệt quyền của file ở image layer, writable layer, named volume và bind mount.
4. Chuẩn bị một named volume để container không đặc quyền có thể ghi dữ liệu, đồng thời hạn chế quyền truy cập của user không liên quan.
5. Sử dụng `chown`, `chmod`, `--chown`, `--group-add`, setgid directory và, khi cần, POSIX ACL một cách có kiểm soát.
6. Nhận biết tác động của Docker Desktop, rootless mode, `userns-remap`, SELinux và remote/NFS storage đối với quyền truy cập.
7. Điều tra `Permission denied`, `Read-only file system` và các lỗi liên quan mà không vội dùng root hoặc `chmod -R 777`.
8. Thiết kế cách khôi phục dữ liệu mà vẫn giữ UID/GID và quyền cần thiết sau backup hoặc migration.

## 1. UID/GID là định danh số, tên chỉ giúp con người đọc

Linux gắn mỗi tiến trình với danh tính bảo mật gồm **UID**, **GID chính** và có thể có **các GID bổ sung**. File và thư mục trong filesystem thường có UID/GID sở hữu cùng mode bits và, tùy filesystem, ACL hoặc metadata bảo mật.

Ví dụ lệnh trong một Linux container:

```bash
id
id -u
id -g
id -G
ls -ln /data
stat -c '%u:%g %a %n' /data
```

Ý nghĩa:

| Lệnh | Bạn kiểm tra được gì? |
| --- | --- |
| `id` | UID, GID chính và các nhóm bổ sung của tiến trình |
| `id -u` | UID đang có hiệu lực trong ngữ cảnh lệnh |
| `id -g` | GID chính |
| `id -G` | Các GID thuộc nhóm của tiến trình |
| `ls -l` | Quyền và tên owner/group nếu tra cứu được |
| `ls -ln` | Quyền và **UID/GID bằng số**, tránh nhầm tên |
| `stat -c '%u:%g %a %n'` | UID, GID và mode dạng số trên Linux/GNU hoặc công cụ hỗ trợ |

Tên như `appuser`, `postgres` hoặc `www-data` được tra cứu từ thông tin người dùng của môi trường đang xem; hai hệ thống có thể dùng **cùng UID nhưng khác tên**, hoặc cùng tên nhưng khác UID. Khi kernel áp dụng quyền Unix thông thường, **giá trị số và các mapping namespace** quan trọng hơn tên được hiển thị.

### Ví dụ UID không khớp

Trên máy host Linux, thư mục `/srv/app-data` thuộc `1000:1000` và có mode `0750`. Một container chạy bằng `10001:10001`, mount thư mục này vào `/data`, thường không thể ghi vào đó nếu không có nhóm bổ sung/ACL hay quyền phù hợp. Tạo user tên `appuser` bên trong image **không khiến host tự chuyển chủ sở hữu file** sang UID 10001.

Ngược lại, khi hai container độc lập dùng cùng volume và cùng UID 10001, chúng có thể truy cập dữ liệu như cùng một danh tính Unix, dù tên user trong mỗi image khác nhau. Điều đó phải được cân nhắc khi chia sẻ volume giữa những service cần tách quyền.

```mermaid
flowchart TB
    P["Tiến trình trong container<br/>UID + GID + nhóm bổ sung"] --> K["Kernel và cơ chế kiểm soát truy cập"]
    M["Đường dẫn /data/file.txt<br/>owner UID, group GID, mode, ACL"] --> K
    N["Mount: volume/bind/ro<br/>mapping namespace, SELinux..."] --> K
    K --> D{"Được phép thao tác?"}
    D -->|"Có"| W["read / write / create / delete"]
    D -->|"Không"| E["EACCES / EPERM / EROFS ..."]
```

## 2. Quyền `rwx` trên file khác với quyền `rwx` trên thư mục

Một đối tượng filesystem có ba nhóm quyền truyền thống:

- **Owner (`u`)**: quyền của người sở hữu file.
- **Group (`g`)**: quyền áp dụng nếu tiến trình thuộc nhóm sở hữu file, tùy các quy tắc ACL liên quan.
- **Others (`o`)**: quyền của những tiến trình không thuộc hai nhóm trên.

Với file thông thường:

| Quyền | Ký hiệu | Ý nghĩa chủ yếu |
| --- | --- | --- |
| Read | `r` | Đọc nội dung file |
| Write | `w` | Ghi hoặc thay đổi nội dung file |
| Execute | `x` | Thực thi file khi định dạng và chính sách cho phép |

Với thư mục, cùng các ký hiệu lại có ý nghĩa khác:

| Quyền trên thư mục | Ý nghĩa chủ yếu |
| --- | --- |
| `r` | Liệt kê tên entry trong thư mục |
| `w` | Thêm, xóa, đổi tên entry; thường cần **`x` cùng lúc** |
| `x` | Đi xuyên qua thư mục/truy cập entry theo tên khi có quyền với entry |
| `r+x` | Liệt kê và truy cập entry theo tên |
| `w+x` | Tạo/xóa/đổi tên entry, nếu không bị ràng buộc khác như sticky bit |

Ví dụ:

```text
drwxr-x---  appuser appgroup  /data
-rw-r-----  appuser appgroup  /data/report.txt
```

- `/data` là thư mục mode `0750`: owner có quyền đầy đủ, group có đọc/đi xuyên, others không được vào.
- `report.txt` mode `0640`: owner đọc/ghi, group chỉ đọc, others không có quyền.
- User trong group có thể **đọc** file nhưng thường **không thể tạo file mới trong `/data`** vì group không có quyền `w` trên thư mục.
- Để đọc `/data/report.txt`, tiến trình cũng cần quyền đi xuyên (`x`) trên mọi thư mục cha liên quan.

### Vì sao xóa file lại cần quyền trên thư mục?

Giả sử file là `-rw-r--r--` nhưng thư mục cha là `drwx------` và chỉ owner được ghi. Một user khác có quyền đọc file **không thể xóa hoặc đổi tên file qua thư mục đó**. Ngược lại, user có quyền `w+x` trên thư mục có thể có khả năng xóa entry của file **dù không có quyền ghi nội dung file**, trừ khi có sticky bit hoặc cơ chế bảo vệ khác.

Khi debug, luôn kiểm tra **file, thư mục chứa file và các thư mục cha**, không chỉ dòng `ls -l` của file cuối cùng.

### Chuyển đổi mode dạng số

| Mode | Tác dụng điển hình |
| --- | --- |
| `0644` | File: owner đọc/ghi, group/others đọc |
| `0660` | File: owner và group đọc/ghi, others không quyền |
| `0755` | Thư mục/chương trình: owner đầy đủ, group/others đọc và đi xuyên/thực thi |
| `0750` | Thư mục: owner đầy đủ, group đọc/đi xuyên, others không quyền |
| `0770` | Thư mục: owner và group đầy đủ, others không quyền |
| `2770` | Như `0770`, thêm **setgid trên thư mục** để file mới thường kế thừa GID của thư mục |

Không sử dụng `0777` như một cách sửa lỗi mặc định: nó cấp quyền ghi cho mọi danh tính có thể truy cập đường dẫn, làm tăng nguy cơ sửa hoặc phá dữ liệu.

## 3. `USER` trong Dockerfile và `--user` khi chạy container

Dockerfile có thể chỉ định user mặc định cho các lệnh build phía sau và tiến trình runtime:

```dockerfile
FROM alpine:3.21

RUN addgroup -S -g 10001 appgroup \
    && adduser -S -D -H -u 10001 -G appgroup appuser

USER 10001:10001
CMD ["sh", "-c", "id && sleep 3600"]
```

`USER 10001:10001` có nghĩa các bước `RUN` phía sau và tiến trình mặc định khi chạy container được thực thi với danh tính đó, trừ khi có cấu hình khác ghi đè. Việc dùng UID/GID số giúp giảm sự phụ thuộc vào cách tên user được định nghĩa.

Có thể ghi đè user ở runtime:

```bash
docker run --rm --user 10002:10002 alpine:3.21 id
docker run --rm -u 10002:10002 alpine:3.21 id
```

Hai cách trên dùng UID/GID số tại thời điểm chạy; user số không nhất thiết có entry trong `/etc/passwd` của image để tiến trình khởi động, nhưng một số ứng dụng có thể cần tra cứu tên user, home directory hoặc shell và vì thế vẫn cần cấu hình account phù hợp.

**`--user` đổi định danh của tiến trình, không đổi ownership của những file đã nằm trên volume.** Nếu thư mục mount chỉ cho UID 10001 ghi, chạy bằng `10002:10002` sẽ không tự sửa được quyền đó.

### Nhóm bổ sung

Có tình huống tiến trình chạy bằng UID 10002 nhưng được phép ghi nhờ thuộc nhóm chia sẻ GID 10001:

```bash
docker run --rm --user 10002:10002 \
  --group-add 10001 alpine:3.21 id
```

Compose có thuộc tính `group_add` tương ứng. Việc đặt group bằng `USER uid:gid` hoặc `--user uid:gid` không đồng nghĩa tự có mọi nhóm bổ sung mong muốn. Hãy kiểm tra `id -G` thực tế thay vì chỉ dựa vào tên user.

### Root có phải luôn ghi được không?

Không thể kết luận tuyệt đối. Trong nhiều cấu hình Linux mặc định, tiến trình root của container có các quyền/capability cho phép vượt qua phần kiểm tra DAC thông thường; điều này giải thích vì sao chạy lại bằng root có thể che giấu lỗi quyền. Nhưng quyền root vẫn có thể bị giới hạn bởi **read-only mount**, user namespace, SELinux/AppArmor, filesystem remote, capability restrictions và cấu hình runtime.

Chạy ứng dụng bằng root chỉ để tránh `Permission denied` thường làm tăng rủi ro. Giải pháp bền vững là chuẩn bị quyền dữ liệu đúng cho user ứng dụng.

## 4. Quyền trên image layer, writable layer, named volume và bind mount

Docker ghép các lớp image chỉ đọc với writable container layer để trình bày một root filesystem thống nhất. Khi gắn volume/bind mount vào một đường dẫn, nội dung của mount được hiển thị tại đường dẫn đó và có vòng đời độc lập với writable layer.

| Nơi dữ liệu nằm | Ownership/mode đến từ đâu? | Hệ quả khi container bị xóa |
| --- | --- | --- |
| File đóng gói trong image | Dockerfile, `COPY --chown`, `RUN chown/chmod`, base image | Image vẫn có file gốc, không chứa runtime changes |
| File mới trong writable container layer | User tiến trình tạo file, mode/umask và filesystem | Thường mất khi xóa container |
| **Named volume** | Nội dung volume đã có, driver, thao tác khởi tạo và thay đổi sau đó | Volume độc lập, có thể gắn cho container khác |
| **Bind mount** | Filesystem và metadata của đường dẫn **trên host Docker daemon** | Dữ liệu còn theo đường dẫn host, không theo container |
| **tmpfs** | Quyền/tùy chọn mount và tiến trình ghi | Dữ liệu không bền sau khi mount bị tháo/dừng container |

### Named volume mới có thể nhận dữ liệu có sẵn trong image

Với volume Docker quản lý, nếu gắn **volume rỗng** lên một thư mục trong image đã có file/thư mục, Docker thường **sao chép nội dung có sẵn vào volume** theo mặc định. Nếu volume đã có dữ liệu, nội dung đó sẽ che các file ở đường dẫn image phía dưới.

Tùy chọn `volume-nocopy` có thể ngăn việc tự sao chép nội dung khởi tạo vào volume. Điều đó hữu ích khi bạn muốn volume bắt đầu trống, nhưng phải tự chuẩn bị nội dung và quyền trước khi ứng dụng dùng nó.

**Hệ quả:** sửa `RUN chown -R 10001:10001 /data` trong Dockerfile rồi build image mới **không tự sửa ownership của một named volume cũ** đã có dữ liệu. Volume vẫn mang metadata của chính nó. Một bind mount lên `/data` cũng che thư mục `/data` đã chuẩn bị trong image.

### Mount không phải lớp ghi của container

Bạn có thể tạo lại container để cập nhật image mà vẫn gắn cùng named volume chứa file. Việc recreate không có nghĩa owner/group của file tự được cập nhật theo `USER` hoặc phiên bản image mới. Đây là lý do nên quản lý **quyền dữ liệu như một phần của quy trình triển khai và migration**, thay vì chỉ điều chỉnh Dockerfile.

## 5. Thực hành an toàn: hai UID chia sẻ một named volume theo GID

Bài thực hành sử dụng **named volume**, không yêu cầu `chown` bất kỳ thư mục hệ thống nào trên host. Bạn cần Docker Engine hoặc Docker Desktop chạy Linux container và khả năng tải `alpine:3.21` nếu chưa có. Các lệnh được viết theo Bash/WSL; trên PowerShell có thể nhập các lệnh thành một dòng.

**Phạm vi:** chỉ tạo volume `uid-gid-lab` và container tạm từ Alpine. Nếu volume cùng tên đã tồn tại và chứa dữ liệu cần giữ, hãy đổi sang một tên thử nghiệm khác **trong tất cả lệnh**. Các lệnh chỉ mô phỏng quyền trên Unix filesystem của volume local; kết quả ở volume driver/NFS có chính sách đặc biệt có thể khác.

### Bước 1 – Tạo volume và thư mục chia sẻ

```bash
docker volume create uid-gid-lab

docker run --rm \
  --mount type=volume,source=uid-gid-lab,target=/data \
  alpine:3.21 sh -c '
    mkdir -p /data/shared
    chown 10001:10001 /data/shared
    chmod 2770 /data/shared
    ls -ldn /data/shared
  '
```

Ở đây container mặc định chạy bằng root để **chuẩn bị quyền** trong môi trường lab, không phải để vận hành ứng dụng hàng ngày. Kết quả hiển thị có thể gần như:

```text
drwxrws---    2 10001    10001 ... /data/shared
```

`2770` cho phép owner và group đọc/ghi/đi xuyên; các user khác không vào thư mục. Chữ `s` ở vị trí group cho biết **setgid bit** trên thư mục.

### Bước 2 – UID 10001 ghi file với GID 10001

```bash
docker run --rm --user 10001:10001 \
  --mount type=volume,source=uid-gid-lab,target=/data \
  alpine:3.21 sh -c '
    umask 0002
    printf "created by uid=10001\n" > /data/shared/message.txt
    id
    ls -ln /data/shared/message.txt
  '
```

Ứng dụng chạy không phải root vẫn ghi được, vì nó là owner của thư mục. Với `umask 0002`, file thông thường do tiến trình tạo theo cơ chế mặc định có thể có quyền `0664` (trừ ràng buộc khác), cho phép group cùng ghi.

### Bước 3 – UID khác nhưng cùng GID chia sẻ

```bash
docker run --rm --user 10002:10001 \
  --mount type=volume,source=uid-gid-lab,target=/data \
  alpine:3.21 sh -c '
    umask 0002
    cat /data/shared/message.txt
    printf "created by uid=10002\n" > /data/shared/second.txt
    ls -ln /data/shared
  '
```

Mặc dù tiến trình có UID 10002, nó thuộc GID 10001 nên có quyền group trên `/data/shared`. File mới thường kế thừa GID 10001 nhờ setgid directory. **Setgid không tự bảo đảm file mới có quyền group-write:** `umask` hoặc ACL vẫn ảnh hưởng mode được tạo.

### Bước 4 – UID/GID không liên quan bị từ chối

```bash
docker run --rm --user 10003:10003 \
  --mount type=volume,source=uid-gid-lab,target=/data \
  alpine:3.21 sh -c '
    if printf "should fail\n" > /data/shared/denied.txt; then
      echo "UNEXPECTED: write succeeded"
      exit 1
    else
      echo "Expected: no write permission for uid=10003"
    fi
  '
```

Với volume driver và mode hoạt động theo Unix DAC như dự kiến, tiến trình không nằm trong owner/group sẽ bị từ chối. Dòng lỗi shell `Permission denied` có thể xuất hiện trước thông báo `Expected`; đó là dữ kiện của thí nghiệm, không phải lỗi phải “sửa” bằng `chmod 777`.

### Bước 5 – Dữ liệu còn sau khi xóa các container tạm

Các container ở bốn bước trên dùng `--rm` nên đã được xóa, nhưng **named volume** vẫn tồn tại. Kiểm chứng:

```bash
docker run --rm --user 10001:10001 \
  --mount type=volume,source=uid-gid-lab,target=/data \
  alpine:3.21 sh -c 'cat /data/shared/message.txt; cat /data/shared/second.txt'

docker volume inspect uid-gid-lab
```

Bài học: quyền truy cập và dữ liệu theo **volume**, không theo vòng đời của một container tạm. Chỉ thay UID runtime không khiến file mới trở thành dữ liệu của image.

### Bước 6 – Dọn volume thí nghiệm có chủ đích

Chỉ khi chắc chắn đã hoàn tất lab và không cần các file đã tạo:

```bash
docker volume rm uid-gid-lab
```

Nếu volume đang được container khác sử dụng, Docker có thể từ chối xóa. Không dùng `docker volume prune` hay `docker compose down -v` để dọn toàn cục khi chưa kiểm tra dữ liệu cần giữ. **Xóa volume là thao tác xóa dữ liệu**, không giống chỉ dừng container.

## 6. Bind mount: UID/GID của host và container gặp nhau

Bind mount ánh xạ một thư mục/file có sẵn **trên máy chạy Docker daemon** vào container. Trên Docker Engine Linux thông thường **không có user namespace remapping**, UID/GID tiến trình có liên hệ trực tiếp với UID/GID của file trên host, nên một container chạy bằng UID 10001 có thể tạo file mà host hiển thị owner bằng số 10001.

### Thực hành riêng trên Linux/WSL

Giả sử bạn đang chạy Docker Engine Linux trực tiếp, có quyền ghi thư mục làm việc và hiểu cách host mount dữ liệu. Tạo **thư mục lab mới**:

```bash
mkdir -p ./bind-ownership-lab

docker run --rm \
  --user "$(id -u):$(id -g)" \
  --mount "type=bind,source=$(pwd)/bind-ownership-lab,target=/data" \
  alpine:3.21 sh -c '
    id
    printf "bind mount example\n" > /data/from-container.txt
    ls -ln /data/from-container.txt
  '

ls -ln ./bind-ownership-lab/from-container.txt
```

Đối với Docker Engine Linux native, không remap và đường dẫn host có quyền phù hợp, việc truyền `$(id -u):$(id -g)` thường giúp file tạo ra thuộc user/group đang chạy terminal trên host.

**Không bảo đảm phép thử trên hoạt động giống hệt ở mọi nền tảng:**

- Với Docker Desktop trên macOS/Windows, filesystem host được chia sẻ qua lớp ảo hóa/file sharing; quyền được trình bày có thể khác Linux native.
- Với Docker daemon từ xa, `$(pwd)` là đường dẫn máy **chạy CLI**, nhưng bind mount cần đường dẫn tồn tại trên **host chạy daemon**. Hai nơi không nhất thiết có cùng filesystem.
- Với Docker rootless hoặc `userns-remap`, UID/GID được **ánh xạ** giữa container và host. Dùng UID hiện tại của host theo cách trên có thể không tạo ra đúng ownership mà bạn mong đợi.
- Trên filesystem NFS, SMB hoặc volume plugin, chính sách server/driver có thể chi phối kết quả; các thao tác `chown` có thể bị hạn chế.

Khi dùng PowerShell, cần điều chỉnh cú pháp `$(id -u)`/`$(pwd)` và cách diễn giải đường dẫn cho môi trường tương ứng. Nên thử bằng named volume ở mục 5 trước khi thao tác trên dữ liệu host.

### Thư mục host không nên được sửa quyền tùy tiện

Nếu host có `/srv/database-data`, lệnh:

```bash
sudo chown -R 10001:10001 /srv/database-data
```

**không phải bước khắc phục mặc định**. Nó thay đổi ownership toàn bộ cây dữ liệu thật, có thể ảnh hưởng dịch vụ khác, mất thời gian trên ổ lớn, xung đột với ACL hoặc mapping của filesystem mạng. Chỉ thực hiện sau khi có kế hoạch migration, backup, xác nhận UID/GID đúng và phạm vi chính xác.

Trên môi trường phát triển, giải pháp hợp lý có thể là chạy container với UID/GID host, dùng ACL/nhóm chia sẻ hoặc để dữ liệu stateful trong named volume thay vì bind mount.

## 7. Chuẩn bị ownership ngay trong Dockerfile: đúng nhưng chưa đủ

Đặt user không đặc quyền ngay từ image là một biện pháp tốt để giảm bề mặt rủi ro. Ví dụ:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN addgroup -S -g 10001 appgroup \
    && adduser -S -D -H -u 10001 -G appgroup appuser \
    && mkdir -p /var/lib/app \
    && chown 10001:10001 /var/lib/app \
    && chmod 0750 /var/lib/app

WORKDIR /app
COPY --chown=10001:10001 --chmod=0555 app.sh /usr/local/bin/app.sh

USER 10001:10001
CMD ["/usr/local/bin/app.sh"]
```

Đây là ví dụ cho Alpine Linux, yêu cầu có file `app.sh` trong build context và script có thể chạy được. Giải thích:

- `addgroup`/`adduser` tạo thông tin account cho môi trường Linux trong image.
- `chown` và `chmod` chuẩn bị thư mục **nằm trong filesystem image**.
- `COPY --chown` đặt UID/GID cho file được copy; `--chmod` đặt mode theo Dockerfile frontend hỗ trợ.
- `USER` khiến tiến trình mặc định chạy bằng UID/GID 10001, không phải root.

Nhưng khi triển khai:

```bash
docker run --rm \
  --mount type=volume,source=production-data,target=/var/lib/app \
  app-image:version
```

thì **volume được mount lên đường dẫn `/var/lib/app` sẽ che nội dung ở image**. Nếu volume `production-data` đã tồn tại với owner/mode khác, việc đổi `chown` trong Dockerfile và build lại **không sửa ownership của volume cũ**.

Vì vậy cần tách rõ hai khâu:

1. **Xây image an toàn:** tạo user, thiết lập quyền cho những đường dẫn và artifact thuộc image.
2. **Provision dữ liệu runtime:** tạo/khởi tạo volume hoặc đường dẫn host với UID/GID, mode, ACL phù hợp và kiểm chứng trước khi ứng dụng ghi.

Không dùng `USER root` vĩnh viễn chỉ để vượt qua vấn đề provision dữ liệu.

## 8. Docker Compose: một bước chuẩn bị volume rồi chạy ứng dụng không đặc quyền

Trong Compose, thuộc tính `user` định danh user chạy service và `group_add` có thể bổ sung group. Volume được khai báo riêng và tồn tại ngoài vòng đời container nếu không bị xóa.

Ví dụ `compose.yaml` **dành cho lab**, sử dụng một service chuẩn bị quyền trước khi service ứng dụng ghi vào named volume:

```yaml
services:
  prepare-storage:
    image: alpine:3.21
    user: "0:0"
    command:
      - sh
      - -c
      - |
        mkdir -p /data/work
        chown 10001:10001 /data/work
        chmod 2770 /data/work
    volumes:
      - app-data:/data

  app:
    image: alpine:3.21
    user: "10001:10001"
    depends_on:
      prepare-storage:
        condition: service_completed_successfully
    command:
      - sh
      - -c
      - |
        umask 0002
        printf 'application started\n' >> /data/work/events.log
        cat /data/work/events.log
    volumes:
      - app-data:/data

volumes:
  app-data:
```

Với Docker Compose phiên bản hỗ trợ `service_completed_successfully`:

```bash
docker compose config
docker compose up app
docker compose logs app
```

- `prepare-storage` chạy bằng root **một lần trong chuỗi khởi tạo** để tạo thư mục và đặt quyền. Trong production, nên điều phối việc provision phù hợp với hạ tầng, thay vì mặc định để một service thường xuyên có khả năng sửa ownership dữ liệu.
- `app` chạy UID/GID 10001 và ghi vào thư mục đã chuẩn bị.
- `depends_on.condition: service_completed_successfully` giúp yêu cầu job chuẩn bị hoàn tất thành công trước khi service phụ thuộc được khởi chạy, trên những phiên bản Compose hỗ trợ.
- Volume `app-data` được Docker quản lý; việc tạo lại container app không tự xóa dữ liệu trong volume.

Khi kết thúc lab:

```bash
docker compose down
```

Không thêm `-v` nếu muốn giữ volume. `docker compose down -v` có thể xóa những named volume khai báo cho dự án cùng dữ liệu bên trong. Hãy xác nhận đúng project/context trước khi dọn tài nguyên.

### Vì sao không khởi động app bằng root rồi `chown -R` mọi lần?

Trong production, việc `chown -R` trên hàng triệu file có thể chậm, thay đổi metadata trên diện rộng, gây race condition giữa các replica và làm hỏng quyền của những dữ liệu chủ ý thuộc user khác. Một job migration/provision quyền **có phạm vi kiểm soát** thường an toàn hơn.

Nếu ứng dụng thực sự cần nâng quyền lúc khởi tạo, nên giới hạn hành động, sau đó hạ quyền xuống user không đặc quyền. Cần kiểm tra kỹ entrypoint, tín hiệu shutdown và quyền còn giữ lại; không coi script chạy root mặc định là giải pháp tối ưu.

## 9. Chia sẻ dữ liệu qua group: setgid, umask và ACL

Khi hai service có UID khác nhau nhưng cần cùng đọc/ghi dữ liệu, cấp quyền qua **GID chung** thường phù hợp hơn `chmod 777`.

Ví dụ thư mục:

```bash
chown 10001:2000 /data/shared
chmod 2770 /data/shared
```

Ý nghĩa:

- UID 10001 sở hữu thư mục.
- Group 2000 có quyền đọc/ghi/đi xuyên.
- Setgid trên thư mục giúp các file/thư mục mới trong đó thường kế thừa GID 2000.
- Mọi tiến trình cần ghi theo group phải thuộc GID 2000, bằng group chính hoặc group bổ sung.

Tại container runtime:

```bash
docker run --rm --user 10002:10002 \
  --group-add 2000 \
  --mount type=volume,source=shared-data,target=/data \
  alpine:3.21 id
```

Lệnh minh họa chỉ xem danh tính; để ghi thực tế, volume `shared-data` cần tồn tại và có ownership/mode phù hợp. Không tự động cho rằng tên `shared-data` tạo ra sẽ có mode `2770`.

### `umask` và file mới

Khi tiến trình tạo file với mode thông thường `0666` hoặc thư mục với `0777`, `umask` có thể loại bớt các quyền đó:

| `umask` | File mới thường thấy | Thư mục mới thường thấy |
| --- | --- | --- |
| `0022` | `0644` | `0755` |
| `0002` | `0664` | `0775` |
| `0077` | `0600` | `0700` |

Đây là mô hình thường gặp cho file/thư mục thông thường; chương trình có thể truyền mode hạn chế hơn, filesystem/ACL có thể thay đổi kết quả. **Setgid directory quyết định GID kế thừa chứ không tự cấp bit ghi cho group**. Muốn nhiều user cùng ghi file, cần cả group phù hợp và mode/ACL cấp quyền ghi.

Nếu có POSIX ACL, có thể cấu hình **default ACL** cho thư mục để các entry mới nhận quyền phù hợp. Công cụ như `getfacl`/`setfacl` không nhất thiết có sẵn trong image Alpine tối giản; ACL còn phụ thuộc filesystem và cách mount. Khi debug, dùng `getfacl` nếu host hỗ trợ và quan sát dấu `+` trong `ls -l` (nếu được hiển thị).

### Tránh cấp quyền rộng trên dữ liệu nhạy cảm

Không dùng group chia sẻ chung giữa các service không tin cậy nhau nếu không thật sự cần. Một GID dùng chung là một **miền tin cậy cho quyền truy cập dữ liệu**, không phải hàng rào cách ly. Hãy tách volumes/paths và áp dụng quyền tối thiểu theo service.

## 10. Các lớp bảo vệ khác: read-only mount, SELinux và user namespace

Quyền Unix không phải cơ chế quyết định duy nhất. Một user có quyền `w` theo mode vẫn có thể gặp lỗi vì mount hoặc chính sách bảo mật.

### Read-only mount khác `chmod`

```bash
docker run --rm \
  --mount type=volume,source=uid-gid-lab,target=/data,readonly \
  alpine:3.21 sh -c 'echo test > /data/new.txt'
```

Lệnh này có thể báo `Read-only file system` nếu volume tồn tại và mount chỉ đọc. Dù owner là root hay mode `0777`, mount `readonly` vẫn ngăn ghi qua mount đó.

Một root filesystem container cũng có thể được chạy với `--read-only`, nhưng các volume/tmpfs được gắn riêng vẫn có thể ghi nếu cấu hình cho phép:

```bash
docker run --rm --read-only --tmpfs /tmp \
  alpine:3.21 sh -c 'echo transient > /tmp/note.txt; cat /tmp/note.txt'
```

Dữ liệu tmpfs ở ví dụ không phải dữ liệu bền vững. `--read-only` là lựa chọn hardening tốt nhưng phải thiết kế các đường dẫn ghi hợp lệ.

### SELinux/AppArmor và labels

Trên host Linux dùng SELinux, bind mount có thể cần **security label** phù hợp ngoài UID/GID/mode. Một số cấu hình Docker dùng ký hiệu `:z` (chia sẻ) hoặc `:Z` (riêng) cho bind mount trong cú pháp hỗ trợ. Việc relabel có thể làm thay đổi nhãn trên đường dẫn host, nên **không thử relabel thư mục hệ thống hoặc dữ liệu production tùy tiện**.

AppArmor và các chính sách LSM khác cũng có thể hạn chế hành vi mà mode bits cho phép. Nếu quyền Unix trông đúng nhưng vẫn bị từ chối, hãy kiểm tra các sự kiện audit/bảo mật của host theo quy trình được phép, thay vì liên tục mở rộng `chmod`.

### Rootless và `userns-remap`

Với **`userns-remap`**, UID/GID bên trong container được ánh xạ sang một dải ID trên host. Với **rootless Docker**, daemon và container chạy trong một thiết lập không cần daemon root, có quy tắc ánh xạ UID/GID khác `userns-remap`.

Hệ quả: UID 0 hoặc UID 10001 nhìn từ container **không nhất thiết là cùng UID số trên host**. Một bind mount thuộc user host có thể hiển thị owner khác khi nhìn trong container. Điều đó đặc biệt quan trọng khi sửa quyền trên host hoặc di chuyển volume giữa các daemon.

**Không tắt user namespace, không chạy `--privileged` hoặc mount Docker socket chỉ để thử khắc phục quyền file**. Trước tiên cần hiểu mapping đang áp dụng. Trên Linux, administrator có thể kiểm tra `/proc/self/uid_map` và `gid_map` trong môi trường được phép để hiểu quan hệ mapping.

## 11. Chẩn đoán `Permission denied` theo từng lớp

Khi ứng dụng không ghi được dữ liệu, quy trình hữu ích là **xác định chính xác ai ghi, vào đâu và bị chặn bởi cơ chế nào**.

```mermaid
flowchart TD
    A["Ứng dụng không đọc/ghi được /data/..."] --> B["Xác định container, path và lệnh gây lỗi"]
    B --> C["docker inspect: user + mount"]
    C --> D{"Mount readonly?"}
    D -->|"Có"| E["Sửa cấu hình mount nếu được phép"]
    D -->|"Không"| F["id, ls -ln, stat, quyền các thư mục cha"]
    F --> G{"UID/GID/group và mode/ACL phù hợp?"}
    G -->|"Không"| H["Provision ownership/ACL hoặc điều chỉnh runtime user có kiểm soát"]
    G -->|"Có"| I["Kiểm tra SELinux, userns, NFS/SMB, quota, disk"]
    H --> J["Thử ghi file nhỏ bằng đúng user ứng dụng"]
    I --> J
    J --> K["Kiểm tra dữ liệu và quyền sau khi recreate"]
```

### Bước 1 – Xem cấu hình container và mount

```bash
docker ps -a

docker inspect CONTAINER \
  --format 'user={{.Config.User}}'

docker inspect CONTAINER \
  --format '{{json .Mounts}}'
```

Tìm đường dẫn `Destination` (trong container), `Source` (host/volume), `Type` và `RW`. Đặc biệt quan trọng khi cùng một đường dẫn `/data` có thể đang là named volume, bind mount hoặc không được mount như bạn tưởng.

### Bước 2 – Xem danh tính và quyền tại đúng đường dẫn

Nếu container đang chạy và có shell thích hợp:

```bash
docker exec CONTAINER id

docker exec CONTAINER sh -c '
  ls -ldn /data
  ls -ldn /data/work
  ls -ln /data/work 2>/dev/null || true
'
```

Để kiểm tra một process thật sự, cần nhớ `docker exec` có thể dùng user mặc định được cấu hình cho container, trong khi ứng dụng có thể đã tự drop privileges sang UID khác. Khi cần, đọc trạng thái tiến trình bằng công cụ hợp lệ trong môi trường. Đừng suy luận một cách máy móc rằng `docker exec id` luôn chính là UID của mọi worker con.

Nếu có quyền và cần thử đúng UID:

```bash
docker exec --user 10001:10001 CONTAINER \
  sh -c 'id; test -w /data/work && echo writable'
```

`test -w` là kiểm tra nhanh, nhưng kết quả thực tế của thao tác tạo/ghi file còn phụ thuộc ACL, mount, quota và chính sách khác. Thử ghi một file tạm **trong đường dẫn được phép** rồi xóa an toàn nếu cần xác nhận.

### Bước 3 – Xác định lỗi và hướng xử lý

| Triệu chứng | Khả năng thường gặp | Kiểm tra/sửa đúng hướng |
| --- | --- | --- |
| `Permission denied` khi tạo file | Thiếu `w+x` trên thư mục đích hoặc một thư mục cha thiếu `x` | `id`, `ls -ldn`, `stat`, nhóm và ACL |
| Đọc được file nhưng không tạo được file mới | File có `r`, thư mục thiếu quyền ghi | Kiểm tra mode của **thư mục** |
| Tạo được file nhưng user khác không sửa được | File tạo với `umask 0022`, không có group-write | Group chung + `umask`/default ACL |
| File trong bind mount bị owner lạ | UID/GID host khác container, mapping rootless hoặc Docker Desktop | Xem UID số và cơ chế ánh xạ thực tế |
| Chạy root được nhưng non-root không được | Dữ liệu chưa provision cho UID/GID ứng dụng | Sửa ownership/mode có phạm vi, tránh chạy root lâu dài |
| `Read-only file system` | Mount hoặc rootfs chỉ đọc | `docker inspect .Mounts`, `--read-only`, filesystem state |
| `Operation not permitted` khi `chown` | Thiếu capability/quyền sở hữu, filesystem NFS root-squash, userns hay chính sách driver | Kiểm tra storage backend và quyền host |
| Mode `0770` vẫn không ghi được | GID thực tế sai, ACL/SELinux chặn, mapping hoặc mount readonly | `id -G`, ACL, audit log và mount options |
| Dữ liệu ghi được rồi mất sau deploy | Ghi vào writable layer thay vì volume, volume mới khác tên hoặc mount sai | `docker inspect .Mounts`, Compose project/volume và đường dẫn |
| `No space left on device` | Dung lượng/inode/quota hoặc giới hạn storage | Kiểm tra metrics/storage backend; không phải lỗi chmod |
| Chỉ một replica ghi được | Khác UID/GID, volume driver, host/node hoặc mount topology | Đối chiếu từng node và cách chia sẻ volume |

**Không tự động kết luận lỗi permission khi thấy ứng dụng không ghi được.** Nếu báo `ENOENT`, `ENOSPC`, `EROFS`, quota hoặc lỗi network filesystem, giải pháp sẽ khác.

## 12. Backup, restore và migration phải quan tâm ownership

Dữ liệu bền vững cần sống qua vòng đời container, nhưng chỉ copy byte file chưa đủ nếu ứng dụng còn yêu cầu ownership, permissions, ACL hoặc extended attributes cụ thể.

Một quy trình backup/restore cần trả lời:

1. **Nguồn dữ liệu nào?** Named volume, bind mount, database file, object storage hay dịch vụ bên ngoài?
2. **Cần consistency ra sao?** Database thường cần backup ứng dụng-native hoặc snapshot nhất quán thay vì tar trực tiếp khi còn ghi.
3. **UID/GID có giữ nguyên không?** Môi trường mới có thể dùng các numeric IDs khác, đặc biệt với user namespace/rootless.
4. **ACL, xattr, SELinux labels có được giữ/khôi phục phù hợp không?** Không phải mọi công cụ archive hoặc filesystem đích hỗ trợ giống nhau.
5. **Ai sẽ đọc/ghi sau restore?** Kiểm tra bằng đúng UID/GID của ứng dụng, không chỉ bằng root.
6. **Cách rollback?** Thay image về bản cũ không tự rollback schema/dữ liệu hoặc ownership đã được migration.

### Ví dụ kiểm tra sau restore

Giả sử volume `restored-data` đã được khôi phục theo quy trình riêng:

```bash
docker run --rm --user 10001:10001 \
  --mount type=volume,source=restored-data,target=/data \
  alpine:3.21 sh -c '
    id
    ls -ldn /data
    test -r /data && echo "directory readable"
  '
```

Phép kiểm tra nên tiếp tục với những file/thư mục thật sự cần và thao tác ghi ở vị trí an toàn. Đừng chạy `chown -R` trên volume restore ngay lập tức nếu còn cần bảo toàn ownership của nhiều service hoặc bằng chứng phục vụ điều tra.

### Rủi ro của việc di chuyển volume giữa các host

Trên host Linux trực tiếp, file có thể mang số UID 10001. Nhưng ở host khác với userns remapping, NFS hay ACL khác, cùng số đó có thể không tương ứng quyền mong muốn. Vì thế, thiết kế migration phải nêu rõ **quy tắc chuyển đổi danh tính** và kiểm tra quyền sau khôi phục.

## 13. Bảo mật và thực hành vận hành tốt

Quyền đọc/ghi dữ liệu không chỉ phục vụ sửa lỗi; đó là một phần của mô hình bảo mật container.

- **Chạy workload bằng user không đặc quyền** khi có thể. Không sử dụng root làm mặc định vì tiện chown dữ liệu.
- **Cấp quyền tối thiểu theo volume/path**: service chỉ cần đọc thì mount `readonly`; service ghi cần đúng thư mục đích, không phải toàn filesystem.
- **Ưu tiên nhóm chia sẻ có kiểm soát** cho các workload cần dùng chung dữ liệu; tách GID/volume cho các nhóm tin cậy khác nhau.
- **Tránh `chmod 777` và `chown -R` bừa bãi**. Chỉ sửa đúng file/thư mục, biết owner mong muốn và hậu quả lên host.
- **Không gắn Docker socket vào container ứng dụng** để “sửa permissions”; quyền điều khiển Docker daemon có phạm vi rất lớn.
- **Bảo vệ backup và volume** bằng cơ chế phân quyền, mã hóa, retention và kiểm thử restore phù hợp với độ nhạy cảm.
- **Đặt giới hạn tài nguyên và giám sát lỗi I/O**. Một lỗi ghi có thể do hết dung lượng/inode thay vì sai UID.
- **Kiểm soát thay đổi khi deploy**: user mới của image, GID runtime, volume name, mount path, SELinux label và user namespace đều có thể thay đổi kết quả.

Một cấu hình tốt thường phân tách **image chỉ đọc chứa chương trình**, **volume có quyền riêng chứa dữ liệu cần giữ** và **user runtime không đặc quyền**. Với Dockerfile/BuildKit, đặt ownership thích hợp cho file thuộc image; với Docker Compose, quản lý mount/user/group; với vận hành, provision, backup và restore dữ liệu độc lập.

## 14. Các hiểu nhầm thường gặp

| Nhận định | Đúng hay sai? | Lý do |
| --- | --- | --- |
| “Tên user trong container trùng tên host thì chắc chắn đọc được bind mount.” | **Sai** | Quyền dựa vào UID/GID/mapping và metadata, không chỉ tên |
| “`USER 10001` tự chown volume sang 10001.” | **Sai** | `USER` thay định danh tiến trình, không sửa ownership có sẵn |
| “`COPY --chown` sửa quyền dữ liệu trong named volume đã tồn tại.” | **Sai** | Nó đặt ownership của file được copy vào image lúc build |
| “Container dừng hoặc bị xóa thì named volume luôn bị xóa.” | **Sai** | Named volume có vòng đời độc lập, trừ khi bị xóa có chủ đích |
| “File có quyền ghi là đủ để tạo file mới trong thư mục.” | **Sai** | Tạo file phụ thuộc quyền thư mục đích và đường dẫn cha |
| “`chmod 2770` khiến mọi file mới tự có group-write.” | **Sai** | Setgid giúp kế thừa group; mode còn phụ thuộc `umask`/ACL |
| “Root trong container luôn có quyền sửa mọi bind mount.” | **Sai** | Mount, namespace, SELinux và backend có thể chặn |
| “`--read-only` cấm ghi vào mọi volume.” | **Sai** | Mount ghi riêng vẫn có thể được cấp quyền ghi |
| “Một UID/GID số luôn có cùng ánh xạ trên mọi Docker host.” | **Sai** | Rootless/userns và backend/OS có thể khác |
| “`docker compose down -v` chỉ xóa container.” | **Sai** | Có thể xóa cả volume và dữ liệu dự án |
| “Permission denied luôn được sửa bằng `chmod 777`.” | **Sai** | Lỗi có thể do mode, ACL, SELinux, mount, userns hay cấu hình backend |

## 15. Câu hỏi và bài tập tự kiểm tra

**Bài 1 – Quyền trên thư mục.** File `/data/report.txt` có mode `0664` và group 10001. Thư mục `/data` có mode `0750`, group 10001. Một tiến trình thuộc GID 10001 có đọc file được không? Nó có tạo `/data/new.txt` được không? Vì sao?

**Bài 2 – Dùng `USER`.** Dockerfile thiết lập `USER 10001:10001`. Volume cũ gắn vào `/data` thuộc `0:0` với mode `0755`. Ứng dụng không tạo được file. Nêu cách chuẩn bị quyền phù hợp mà không chuyển ứng dụng sang root.

**Bài 3 – Cùng group nhưng vẫn không ghi file.** Thư mục shared mode `2770` thuộc group 2000. User A tạo file với mode `0644`. User B thuộc group 2000 không chỉnh được file. Vì sao? Cách dùng `umask` hoặc ACL phù hợp là gì?

**Bài 4 – Bind mount host.** User laptop có UID 1000, container chạy UID 10001. Host directory chỉ owner UID 1000 có quyền ghi. Dự đoán kết quả trên Docker Engine Linux native không remap và nêu hai hướng khắc phục hợp lý.

**Bài 5 – Recreate container.** Service cũ chạy UID 1000 ghi dữ liệu vào named volume. Phiên bản image mới chạy UID 10001 và bị `Permission denied`. Vì sao build lại image với `COPY --chown=10001` chưa đủ? Quy trình migrate nên làm gì?

**Bài 6 – Đúng mode nhưng vẫn bị từ chối.** File và thư mục đều có mode cho phép ghi theo UID/GID, nhưng host bật SELinux và bind mount lấy từ một đường dẫn đặc biệt. Bạn sẽ kiểm tra thêm điều gì trước khi sửa chmod?

**Bài 7 – Dọn tài nguyên.** So sánh tác động lên dữ liệu giữa `docker rm`, `docker volume rm`, `docker compose down` và `docker compose down -v` đối với named volume.

**Bài 8 – Phân tích lỗi.** Một ứng dụng báo `Read-only file system` chứ không phải `Permission denied`. Tại sao `chown`/`chmod` không phải bước đầu tiên? Nên kiểm tra cấu hình Docker nào?

### Đáp án định hướng

1. Có thể đọc file nhờ group `r` và `x` trên thư mục; không thể tạo file mới vì group thiếu quyền `w` trên thư mục `0750`.
2. Provision volume: tạo thư mục con thuộc `10001:10001` với mode hạn chế phù hợp, hoặc dùng group/ACL được quản trị; kiểm tra trước khi app chạy.
3. Setgid kế thừa GID nhưng file `0644` không cấp group-write. Thiết lập `umask 0002` khi tạo file nếu phù hợp, hoặc dùng default ACL; không mở quyền cho others.
4. UID 10001 thường không ghi được thư mục `0755` do UID 1000 sở hữu. Có thể chạy theo UID host cho dev hoặc cấp nhóm/ACL/quyền có phạm vi cho service; xét userns/desktop nếu khác môi trường.
5. Quyền volume cũ tồn tại riêng với image. Cần backup, xác định mapping UID/GID, migration ownership/ACL có kiểm soát và kiểm tra sau deploy.
6. Kiểm tra SELinux labels/audit, context của mount và chính sách LSM; không relabel đường dẫn host bừa bãi.
7. Xóa container thường không xóa named volume; `volume rm` xóa volume; `compose down` giữ volume mặc định; `compose down -v` có thể xóa named volume được khai báo và anonymous volumes gắn với container.
8. Kiểm tra `.Mounts[].RW`, các mount `readonly`, `--read-only` hoặc tình trạng filesystem/storage backend; quyền mode không thể ghi đè chính sách mount chỉ đọc.

## Tài liệu tham khảo

- [Docker Docs – Volumes](https://docs.docker.com/engine/storage/volumes/): vòng đời volume, mount che file và khởi tạo dữ liệu trong volume rỗng.
- [Docker Docs – Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): bind mount và tương tác với filesystem host.
- [Docker Docs – Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `USER`, `COPY --chown`, `COPY --chmod`.
- [Docker Docs – UID/GID mapping](https://docs.docker.com/engine/security/rootless/uid-gid-mapping/): khác biệt ánh xạ trong rootless và `userns-remap`.
- [Docker Docs – Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/): `user`, `group_add` và cấu hình mounts.

## Kết luận

**Quyền sở hữu và quyền truy cập dữ liệu của container phụ thuộc vào định danh tiến trình, metadata filesystem và cách dữ liệu được mount**, không chỉ vào tên user hoặc một dòng `USER` trong Dockerfile. Với named volume, dữ liệu và ownership sống ngoài vòng đời container; với bind mount, chúng còn phụ thuộc host Docker daemon và cơ chế ánh xạ UID/GID.

Khi xử lý sự cố, hãy quan sát bằng `id`, `ls -ln`, `stat` và `docker inspect`, kiểm tra quyền trên cả thư mục lẫn file, rồi đánh giá mount, ACL, SELinux và user namespace. Chuẩn bị quyền theo UID/GID hoặc nhóm chia sẻ cần thiết, vận hành ứng dụng không đặc quyền, tránh `chmod 777` và kiểm chứng sau recreate/restore. Đó là nền tảng để Docker lưu dữ liệu bền vững một cách đúng đắn, an toàn và có thể vận hành lâu dài.
