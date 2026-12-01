# Kiểm tra quyền sở hữu, UID, GID và quyền ghi của tiến trình

Trong chương **Volume và dữ liệu**, một sự cố Docker Compose điển hình là: container đã chạy, volume đã được mount, nhưng ứng dụng không ghi được log, không tạo được file hoặc báo `Permission denied` khi khởi tạo cơ sở dữ liệu. Nguyên nhân thường không nằm ở cú pháp `volumes` mà ở **danh tính của tiến trình (UID, GID, nhóm bổ sung) và quyền sở hữu/quyền truy cập thực tế của thư mục/tệp đang được mount**.

Đặc biệt khi chạy container dưới user không phải root để giảm đặc quyền, bạn cần trả lời được:

1. **Tiến trình thật đang chạy với UID/GID nào?**
2. **Đường dẫn mà ứng dụng ghi được mount từ đâu: image layer, named volume hay bind mount?**
3. **Tệp/thư mục hiện do UID/GID nào sở hữu, mode và ACL ra sao?**
4. **Tiến trình có quyền đi qua thư mục cha, tạo file, mở file cũ hoặc đổi tên/xóa file không?**
5. **Có lớp hạn chế bổ sung như mount read-only, user namespace, SELinux, NFS, chính sách host hay không?**

Bài học này tập trung vào việc **kiểm tra trước khi sửa quyền**, rồi dựng một lab Docker Compose với named volume và hai service: một service chuẩn bị quyền có kiểm soát, một service ghi dữ liệu bằng UID/GID không đặc quyền. Bạn sẽ chủ động chạy thử quyền theo user/group khác nhau, xem thông tin mount bằng Docker Engine và phân biệt sự cố trên named volume với bind mount. Các kỹ năng này rất hữu ích cho stack nhiều container có volume dữ liệu bền vững, secret, healthcheck và các bài kiểm thử tích hợp có thể tái tạo.

## 1. Quyền trên volume vẫn là quyền của hệ thống tệp

Docker volume không bỏ qua quyền truy cập của hệ điều hành. Với các container Linux, quyền đọc/ghi tệp thường được kiểm soát bởi cơ chế **discretionary access control (DAC)** dựa vào UID, GID, mode và có thể cả ACL, cộng với các cơ chế bảo vệ khác.

Một tiến trình ghi vào `/data/app/events.log` phải được phép **đi qua tất cả thư mục cha** và có quyền thích hợp trên tệp đích. Khi tệp chưa tồn tại, tiến trình cần quyền **ghi và đi qua** trên thư mục sẽ chứa tệp để tạo file mới.

~~~mermaid
flowchart TD
    P["Tiến trình trong container<br/>UID, GID, supplementary groups"]
    M["Docker mount<br/>named volume / bind mount"]
    F["Tệp hoặc thư mục trong mount<br/>owner UID:GID, mode, ACL"]
    P --> C{"Mount có read-only không?"}
    C -->|"Có"| RO["Không ghi được qua mount"]
    C -->|"Không"| D{"Quyền thư mục cha<br/>và quyền đối tượng?"}
    M --> F
    F --> D
    D -->|"Phù hợp"| W["Ghi được nếu không bị chặn bởi lớp khác"]
    D -->|"Không phù hợp"| E["Permission denied"]
~~~

**Phân biệt quyền tệp với quyền mount:** một thư mục hiển thị `drwxrwxrwx` vẫn không ghi được nếu mount được gắn `read_only`; ngược lại, mount `rw` cũng không cấp quyền ghi nếu DAC/ACL từ chối.

### Đừng chỉ nhìn tên user

Linux kiểm tra quyền chủ yếu theo **ID số**. Tên như `app`, `node`, `postgres` chỉ là ánh xạ trong `/etc/passwd`/`/etc/group` của môi trường đang xem. Hai container có thể cùng đặt tên `app` nhưng dùng UID khác nhau; hoặc cùng UID `10001` dù tên user khác nhau.

| Thuật ngữ | Ví dụ | Vai trò |
| --- | --- | --- |
| UID (*user ID*) | `10001` | Danh tính số của user sở hữu tiến trình/tệp. |
| GID (*group ID*) | `10001` | ID nhóm chính của tiến trình hoặc nhóm sở hữu tệp. |
| Nhóm bổ sung | `10001,2000` | Các nhóm khác mà tiến trình là thành viên, có thể cấp quyền qua group bits/ACL. |
| Owner của tệp | `10001:10001` | UID và GID ghi trong metadata hệ thống tệp. |
| Mode tệp | `664`, `644` | Quyền owner/group/other cho tệp. |
| Mode thư mục | `2770`, `755` | Quyền thư mục; bit setgid có ý nghĩa bổ sung khi tạo tệp bên trong. |
| User của service Compose | `user: "10001:10001"` | UID/GID dùng để khởi động tiến trình container; **không tự chown mount**. |

**Quy tắc quan trọng:** dòng `user: "10001:10001"` thay đổi *người chạy*, không tự thay đổi *người sở hữu* những file đã có trong named volume hay trên host.

## 2. Đọc `ls -l`, `stat`, `id` và các quyền r/w/x

Trên Linux, lệnh `ls -l` có thể in:

~~~text
drwxrws--- 2 10001 10001 4096 ... shared
-rw-rw-r-- 1 10001 10001   16 ... events.log
~~~

Khi dùng `ls -ln`, các cột owner/group thường hiển thị dạng **UID/GID số** thay vì tên. Với thư mục `shared`, chữ `s` ở vị trí execute của group thể hiện bit **setgid** đang bật; nó giúp các tệp/thư mục mới trong thư mục này thường kế thừa GID của thư mục.

| Ký tự/bít | Với tệp thông thường | Với thư mục |
| --- | --- | --- |
| `r` | Đọc nội dung tệp | Liệt kê tên các mục trong thư mục (thường cần thêm `x` để xem chi tiết). |
| `w` | Sửa/ghi nội dung tệp nếu có thể mở ghi | Thêm/xóa/đổi tên entry trong thư mục khi đi kèm quyền `x` phù hợp. |
| `x` | Thực thi tệp nếu nội dung/định dạng hợp lệ | **Đi qua/traverse** thư mục và truy cập entry bên trong theo quyền của entry. |
| Owner | Áp dụng khi UID hiệu lực trùng UID sở hữu | Áp dụng tương tự. |
| Group | Áp dụng khi GID chính hoặc nhóm bổ sung phù hợp | Áp dụng tương tự. |
| Other | Áp dụng khi không thuộc owner hay group tương ứng | Áp dụng tương tự. |

Ví dụ:

- `644` với file: owner được đọc/ghi, group và other chỉ đọc.
- `664` với file: owner và group được đọc/ghi, other chỉ đọc.
- `755` với directory: owner được đọc/ghi/đi qua, group và other chỉ đọc/liệt kê/đi qua; **không** được tạo file mới.
- `770` với directory: owner và group được đọc/ghi/đi qua, other không có quyền.
- `2770` với directory: giống `770` cộng **setgid bit**, hữu ích cho dữ liệu cần giữ GID chung.

Một file `events.log` đang có mode `644` có thể từ chối **append** bởi thành viên cùng group dù thư mục chứa file là `2770`. Quyền ghi trên thư mục **không thay thế** quyền ghi trên file đã tồn tại. Ngược lại, xóa/đổi tên file thường được quyết định bởi quyền ở thư mục chứa entry, không chỉ mode của bản thân file; các cờ như sticky bit và ACL còn có thể ảnh hưởng.

### Các lệnh quan sát cần nắm

Trong container đang chạy:

~~~bash
id
id -u
id -g
id -G
umask
ls -ldn /data /data/shared
ls -ln /data/shared
stat -c '%u:%g %a %n' /data/shared
~~~

Giải thích:

- `id` cho biết UID, GID chính và các nhóm bổ sung của tiến trình đang chạy lệnh.
- `id -u`, `id -g` và `id -G` cho giá trị số; ít phụ thuộc tên user/group trong image.
- `umask` cho biết mặt nạ quyền mặc định khi tiến trình tạo file/directory.
- `ls -ldn` xem quyền của **chính thư mục**, không liệt kê nội dung; `ls -ln` giúp so owner/group số của các file bên trong.
- `stat -c` xem UID:GID, mode và đường dẫn; dạng tùy chọn có thể khác giữa image tối giản và công cụ GNU, nên có thể dùng `ls -ln` nếu image không hỗ trợ `stat` mong muốn.

Lưu ý: `docker compose exec service id` chạy một **tiến trình exec mới** trong container. Thông thường nó dùng user mặc định của container, nhưng nếu ứng dụng bên trong chủ động chuyển user sau khi khởi động thì danh tính của tiến trình ứng dụng có thể khác. Khi chẩn đoán, cần kiểm tra cả **tiến trình thật đang ghi**, không chỉ user của shell kiểm tra.

## 3. Named volume, bind mount và writable layer có ownership khác nhau

Trong Compose, ba cách lưu dữ liệu thường thấy:

~~~yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - app_data:/data
      - ./config:/app/config:ro

volumes:
  app_data: {}
~~~

`app_data:/data` là named volume do Docker quản lý; `./config:/app/config:ro` là bind mount trỏ đến đường dẫn trên host và chỉ đọc. Dù cả hai cùng xuất hiện dưới `volumes` của service, cách quản lý quyền và đường dẫn nguồn khác nhau.

| Nơi dữ liệu tồn tại | Ai quản lý đường dẫn nguồn? | Quyền cần kiểm tra | Tác động khi tạo lại container |
| --- | --- | --- | --- |
| Writable layer trong container | Docker/container filesystem | File owner/mode trong filesystem của container | Có thể mất khi container bị xóa/tạo lại. |
| Named volume `app_data` | Docker Engine (trên host/VM của daemon) | UID/GID và mode thực trong volume | Thường được giữ và gắn lại khi `up` tạo container mới. |
| Bind mount `./host-data:/data` | Đường dẫn host do người vận hành quản lý | Quyền/ACL trên host, ánh xạ UID/GID với container | Dữ liệu host vẫn còn khi container bị tạo lại. |
| Volume hoặc bind mount `:ro` | Theo nguồn tương ứng, nhưng mount read-only ở container | Xem `RW`/mount options trước DAC | Không ghi qua mount ngay cả khi owner/mode cho phép. |

### Vì sao image có `RUN chown` rồi vẫn “Permission denied”?

Nếu Dockerfile có:

~~~dockerfile
RUN mkdir -p /data && chown -R 10001:10001 /data
USER 10001:10001
~~~

rồi runtime mount một volume hoặc bind mount lên `/data`, nội dung và metadata của đường dẫn từ image **có thể bị che bởi nội dung/metadata của mount**. Đặc biệt, bind mount sử dụng tệp/thư mục trên host, không được tự chown chỉ vì image đã chown `/data`.

Với **named volume mới và rỗng**, Docker có thể sao chép nội dung/metadata ban đầu từ đường dẫn mount trong image vào volume trong một số trường hợp; cơ chế này còn chịu ảnh hưởng bởi `volume.nocopy` và cách tạo volume. Không nên dựa vào sự sao chép ngầm để bảo đảm quyền chính xác trong mọi lần chạy hoặc sau khi volume đã có dữ liệu. Hãy **inspect và chủ động khởi tạo quyền**, nhất là khi đổi image/UID.

## 4. Lab: named volume với bước chuẩn bị quyền và worker không đặc quyền

Lab dùng hai service:

- `init-permissions` chạy một lần ở trạng thái root **chỉ để chuẩn bị thư mục con trong named volume**: tạo `/data/shared`, chown `10001:10001` và chmod `2770`. Service này không giữ tiến trình chạy lâu dài.
- `writer` chạy với `user: "10001:10001"`, ghi vào file `/data/shared/events.log`, rồi duy trì container running để thực hành `exec`. Dữ liệu nằm trong named volume `app_data`.

Mục tiêu là **chỉ cấp quyền tại đường dẫn cần ghi**, không biến toàn bộ volume hoặc host thành `777`. Bài lab sử dụng Docker Engine với container Linux và Docker Compose CLI v2.

### 4.1. Tạo cấu hình

Tạo một thư mục trống, ví dụ `compose-permissions-lab`, chứa `compose.yaml`:

~~~yaml
name: permissions-lab

services:
  init-permissions:
    image: alpine:3.20
    user: "0:0"
    command:
      - sh
      - -c
      - |
        mkdir -p /data/shared
        chown 10001:10001 /data/shared
        chmod 2770 /data/shared
        echo "permissions initialized"
    volumes:
      - app_data:/data
    restart: "no"

  writer:
    image: alpine:3.20
    user: "10001:10001"
    depends_on:
      init-permissions:
        condition: service_completed_successfully
    command:
      - sh
      - -c
      - |
        umask 0002
        echo "writer ready" >> /data/shared/events.log
        exec tail -f /dev/null
    volumes:
      - app_data:/data

volumes:
  app_data: {}
~~~

`depends_on.condition: service_completed_successfully` yêu cầu bước chuẩn bị quyền kết thúc thành công trước khi khởi động `writer`, trên phiên bản Compose hỗ trợ điều kiện này. Với image Alpine, các lệnh `mkdir`, `chown`, `chmod`, `id` và `ls` có thể dùng từ BusyBox. `tail -f /dev/null` giữ tiến trình thử nghiệm hoạt động; đây không phải một ứng dụng nghiệp vụ production.

**Chủ đích quyền:**

| Đường dẫn/đối tượng | UID:GID | Mode | Giải thích |
| --- | --- | --- | --- |
| `/data` (root của named volume) | Có thể là `0:0` tùy trạng thái volume | Có thể là `755` | Writer chỉ cần đi qua để tới thư mục con. |
| `/data/shared` | `10001:10001` | `2770` | Owner và thành viên group có thể tạo tệp; other không thể đi qua. |
| `events.log` mới do writer tạo | `10001:10001` | Thường `664` với `umask 0002` | Owner và group có thể append, other không ghi. |

Kết quả phụ thuộc dữ liệu có sẵn, default ACL/mount policy và nền tảng. Bởi vậy bước tiếp theo sẽ **đọc trạng thái thật**, không chỉ dự đoán từ YAML.

### 4.2. Chạy và đọc trạng thái ban đầu

Trong thư mục lab:

~~~bash
docker compose version
docker compose config -q
docker compose config
docker compose up -d writer
docker compose ps -a
docker compose logs --tail=30 init-permissions
docker compose logs --tail=30 writer
~~~

`up -d writer` kéo theo service phụ thuộc `init-permissions`, đợi init hoàn tất với exit code 0 trước khi chạy writer. Kết quả `ps -a` dự kiến cho thấy `init-permissions` đã thoát thành công và `writer` đang running. Nếu init thất bại, kiểm tra log trước; không khởi động writer với mount chưa được chuẩn bị rồi sửa lỗi bằng `chmod 777`.

`docker compose config` chỉ phân tích mô hình, **chưa** chứng minh quyền trên hệ thống tệp. Nếu dùng project name khác qua `-p` hoặc `COMPOSE_PROJECT_NAME`, tên named volume cũng thay đổi; hãy xác minh project đang thao tác trước khi xóa hoặc chown dữ liệu.

### 4.3. Xem user của tiến trình, owner và mode trong mount

~~~bash
docker compose exec writer id
docker compose exec writer id -u
docker compose exec writer id -g
docker compose exec writer id -G
docker compose exec writer sh -c 'ls -ldn /data /data/shared; ls -ln /data/shared; stat -c "%u:%g %a %n" /data/shared /data/shared/events.log'
~~~

Trong cấu hình lab mới, kết quả dự kiến:

- `id -u` là `10001`, `id -g` là `10001`.
- `/data/shared` thuộc `10001:10001`, mode `2770`.
- `events.log` thuộc `10001:10001`; mode thường `664` sau khi tiến trình đặt `umask 0002`.
- `/data` có thể do root sở hữu, nhưng writer vẫn đi qua được nếu các quyền thực tế cho phép.

**Điều cần đối chiếu:** UID/GID của **tiến trình** so với owner/group của **tệp và từng thư mục cha**. Nếu chỉ chạy `ls -l /data`, bạn có thể thấy danh sách file bên trong nhưng bỏ qua quyền của chính thư mục `/data`; dùng `ls -ldn` để nhìn đúng đối tượng.

### 4.4. Thử ghi bằng đúng UID/GID

~~~bash
docker compose exec writer sh -c 'echo "write by owner" >> /data/shared/events.log'
docker compose exec writer sh -c 'cat /data/shared/events.log'
~~~

Với thư mục và file có quyền phù hợp, lệnh append thành công. Đây là **phép thử ghi thực sự**; đáng tin cậy hơn chỉ chạy `test -w` hoặc nhìn ký tự `w` mà không xét quyền thư mục cha, ACL hay mount read-only.

Một ứng dụng có thể có quyền append file hiện có nhưng không tạo được file mới, hoặc tạo được file mới nhưng không ghi được file cũ. Cần kiểm tra đúng **kiểu thao tác mà ứng dụng thực hiện**: tạo file, mở ghi, append, truncate, rename, delete hay tạo thư mục.

## 5. Lab mở rộng: khác UID, cùng GID và khác hoàn toàn

Để phân biệt quyền owner/group/other, ta tạo **container tác vụ một lần** từ service `writer` nhưng override user. Lệnh `docker compose run --rm --no-deps` không thay UID/GID của container writer đang chạy; nó tạo một container riêng, dùng cùng volume theo cấu hình service rồi xóa container tác vụ sau khi kết thúc.

### 5.1. UID và GID khác owner/group: dự kiến bị từ chối

~~~bash
docker compose run --rm --no-deps --user "10002:10002" writer sh -c 'id; echo "outsider write" >> /data/shared/events.log'
~~~

Đây là **thử nghiệm cố ý thất bại**. UID `10002` không khớp owner `10001`, GID `10002` không khớp group `10001` và mode thư mục `2770` không cho other đi qua. Vì vậy shell có thể trả `Permission denied` và exit code khác 0.

Không khắc phục bằng cách đổi toàn bộ thư mục thành `777`; lỗi này minh họa cơ chế cấp quyền theo danh tính. Trước khi sửa quyền trong một ứng dụng thật, hãy kiểm tra ứng dụng có cần truy cập thư mục này hay không.

### 5.2. UID khác nhưng GID đúng: có thể ghi qua quyền group

~~~bash
docker compose run --rm --no-deps --user "10002:10001" writer sh -c 'id; echo "group write" >> /data/shared/events.log'
~~~

Với thư mục `2770` và file `events.log` mode `664` như dự kiến, UID `10002` có GID chính `10001` sẽ được phép đi qua thư mục và ghi file nhờ **quyền group**. Nếu lệnh này vẫn thất bại, **đừng vội tin mode dự đoán**: kiểm tra `stat` trên file có thực sự là `664` không, có ACL hay mount policy bổ sung không, và init có hoàn thành hay chưa.

Đọc lại dữ liệu từ worker:

~~~bash
docker compose exec writer sh -c 'ls -ln /data/shared/events.log; cat /data/shared/events.log'
~~~

### 5.3. Phân biệt quyền thư mục và quyền file

Giả sử file cũ vô tình có mode `644`, nhưng directory vẫn là `2770`. Thành viên group `10001` có thể **tạo file mới** trong thư mục nhưng không có quyền **append file cũ**. Bạn có thể thử trong lab:

~~~bash
docker compose exec writer chmod 644 /data/shared/events.log
docker compose run --rm --no-deps --user "10002:10001" writer sh -c 'echo "group create" > /data/shared/group-created.txt'
docker compose run --rm --no-deps --user "10002:10001" writer sh -c 'echo "group append" >> /data/shared/events.log'
~~~

Lệnh tạo file mới dự kiến thành công; lệnh append file `events.log` mode `644` dự kiến bị từ chối. Điều này chứng minh **chỉ chown/chmod thư mục chưa chắc giải quyết được quyền ghi của file dữ liệu đã tồn tại**.

Hoàn nguyên mode của file cho các bài thử tiếp theo:

~~~bash
docker compose exec writer chmod 664 /data/shared/events.log
~~~

**Lưu ý về setgid:** bit `2` ở `2770` giúp file mới thường kế thừa **GID của thư mục**; nó **không tự đảm bảo file mới có group-write**. Umask/default ACL vẫn quyết định mode tạo file. Ở lệnh `run` riêng, nếu user `10002:10001` tạo file với umask mặc định `0022`, file có thể là `644`, dù thuộc group `10001`. Muốn chia sẻ quyền ghi giữa nhiều tiến trình, cần thiết kế đồng bộ **group ownership, umask và quyền trên các file hiện có**.

## 6. Quan sát named volume ở cấp Docker Engine

Bước trên kiểm tra trong container; giờ cần xác nhận đường dẫn `/data` thực sự là **named volume** và không phải writable layer của image.

~~~bash
docker volume ls --filter "label=com.docker.compose.project=permissions-lab"
docker volume inspect permissions-lab_app_data
docker compose ps -q writer
~~~

Nếu không override tên project, Compose thường đặt tên volume `permissions-lab_app_data`. Trong `docker volume inspect`, tìm `Name`, `Driver`, `Mountpoint` và `Labels`. Với Docker Desktop, `Mountpoint` có thể nằm trong Linux VM; không nên chỉnh file của volume qua đường dẫn host tưởng tượng.

Dùng container ID thật do `docker compose ps -q writer` trả về:

~~~bash
docker container inspect <WRITER_CONTAINER_ID>
~~~

Trong JSON inspect, xem:

| Trường | Ý nghĩa |
| --- | --- |
| `Config.User` | User khai báo để tạo container, ví dụ `10001:10001`. |
| `Mounts[].Type` | `volume` hay `bind`. |
| `Mounts[].Name` | Tên Docker named volume khi `Type=volume`. |
| `Mounts[].Source` | Nguồn mount mà daemon sử dụng. |
| `Mounts[].Destination` | Điểm mount bên trong container, ví dụ `/data`. |
| `Mounts[].RW` | Mount có được gắn với quyền ghi từ góc nhìn Docker không. |
| `HostConfig.Binds` hoặc `HostConfig.Mounts` | Thông tin cấu hình bind/mount tùy cách tạo container. |

`<WRITER_CONTAINER_ID>` là **chỗ giữ chỗ**: thay bằng ID thật từ lệnh `ps -q`, không dán nguyên vào shell. `RW: true` chỉ cho biết mount **không bị gắn read-only ở lớp Docker**; nó không bảo đảm UID/GID của ứng dụng có thể ghi tệp bên trong.

### Vì sao nên dùng label/project khi kiểm tra volume?

Một Docker Engine có thể chứa volume từ nhiều stack cùng tên logic `app_data`. Prefix project và các label Compose giúp biết đang xem đúng tài nguyên. Nếu đổi `name:`, `-p` hoặc `COMPOSE_PROJECT_NAME`, Compose có thể dùng volume tên khác và ứng dụng trông như “mất dữ liệu”. Hãy xác minh tên volume thực tế trước khi xóa, đổi owner hoặc khôi phục dữ liệu.

## 7. Bind mount: cùng UID/GID số nhưng quyền host có thể khác

Chuyển từ named volume sang bind mount là một thay đổi đáng kể. Ví dụ một service có:

~~~yaml
services:
  writer:
    image: alpine:3.20
    user: "10001:10001"
    volumes:
      - type: bind
        source: ./host-data
        target: /data
~~~

Trong biến thể này, `./host-data` là đường dẫn trên **máy chạy Docker daemon/host tương ứng** (hoặc được Docker Desktop ánh xạ từ máy người dùng), không còn là named volume do Docker Engine quản lý.

### Linux Engine: UID số trên host thường rất quan trọng

Giả sử trên Linux, thư mục host có:

~~~text
drwxr-xr-x 2 root root ... host-data
~~~

Tiến trình UID `10001` trong container thường không thể tạo file trong thư mục owner root, mode `755`, vì chỉ owner được ghi. Dòng `user: "10001:10001"` không tự làm host path đổi owner.

Quan sát host và container riêng:

~~~bash
ls -ldn ./host-data
~~~

~~~bash
docker compose exec writer sh -c 'id; ls -ldn /data; stat -c "%u:%g %a %n" /data'
~~~

**Không chạy lệnh này trên một thư mục hệ thống hoặc thư mục có dữ liệu thật mà bạn chưa kiểm tra.** Trên host Linux, nếu là **thư mục lab chuyên dụng** và chính sách cho phép, một phương án có kiểm soát là điều chỉnh owner/group/mode *đúng thư mục cần ghi* theo user đã chọn, ví dụ `chown 10001:10001` và `chmod 2770`. Lệnh `chown` trên host thường cần quyền quản trị và có thể ảnh hưởng người dùng/ứng dụng khác đang dùng file. Không tùy tiện chạy `chown -R` trên toàn repository hoặc trên dữ liệu DB đang chạy.

### Docker Desktop, Windows, macOS, rootless và user namespaces

Không nên suy luận rằng mọi nền tảng thể hiện owner/mode giống Linux Engine trực tiếp:

- **Docker Desktop trên macOS/Windows**: bind mount đi qua lớp chia sẻ file giữa OS host và môi trường Linux của Docker. `chown`/`chmod` trong container có thể được mô phỏng, ánh xạ hoặc có hành vi hạn chế tùy filesystem và cấu hình; quyền chia sẻ file host vẫn là yếu tố quan trọng.
- **Docker Engine rootless**: daemon và container dùng mô hình user namespace; UID hiển thị trong container có thể không bằng UID trên host.
- **User namespace remapping**: UID container được ánh xạ sang UID host khác; owner `10001` trong container không nhất thiết tương ứng UID `10001` ở filesystem host.
- **SELinux** (trên một số Linux distribution): mount có thể bị từ chối ngay cả khi chmod/chown nhìn đúng, vì còn nhãn bảo mật. Một số cách bind mount hỗ trợ hậu tố `:z`/`:Z` để điều chỉnh labeling trong ngữ cảnh phù hợp; **không tự áp dụng bừa bãi** lên thư mục dùng chung hoặc dữ liệu hệ thống.
- **NFS/CIFS và remote mounts**: quyền còn chịu ảnh hưởng bởi server-side ACL, mapping, `root_squash`, options và danh tính được remote server công nhận.

Nếu nghi ngờ mapping UID/GID hoặc SELinux, cần kiểm tra Docker context, loại filesystem, mount và chính sách host/daemon thay vì chỉ đổi mode file.

## 8. `user`, `group_add`, Dockerfile `USER` và nhóm bổ sung

Dòng trong Compose:

~~~yaml
services:
  writer:
    image: example/app:1.0
    user: "10001:10001"
~~~

đặt user cho tiến trình của service. Nó có thể ghi đè `USER` được khai báo trong Dockerfile của image. Nếu bỏ `user` khỏi Compose, image có thể chỉ định user không đặc quyền riêng; nếu image không chỉ định, container thông thường chạy root theo mặc định trong namespace container.

**`group_add`** hữu ích nếu tiến trình cần quyền nhờ một **nhóm bổ sung**:

~~~yaml
services:
  writer:
    image: example/app:1.0
    user: "10002:10002"
    group_add:
      - "10001"
~~~

Ở đây UID `10002`, GID chính `10002`, nhưng tiến trình còn là thành viên group `10001`. Nếu thư mục `/data/shared` có group owner `10001` và group permissions phù hợp, tiến trình có thể ghi dù UID của nó khác owner.

Có thể kiểm tra `id -G` trong container để xác nhận nhóm bổ sung. Nhưng **group_add không chown/chmod tệp**, không sửa mount read-only và không bỏ qua ACL hay chính sách host. Đối với thư mục chia sẻ, cần có thiết kế quyền đồng bộ giữa mọi service được phép ghi.

### Vì sao không sửa bằng `user: "0:0"` lâu dài?

Chạy service như root có thể giúp vượt qua một số hạn chế DAC khi tiến trình có capability phù hợp, nhưng không giải quyết nguyên nhân quyền sở hữu sai, không vượt qua mọi lớp như read-only mount, NFS `root_squash` hoặc SELinux, và làm tăng rủi ro bảo mật nếu ứng dụng bị khai thác.

Với ứng dụng thật:

1. Chọn UID/GID không đặc quyền ổn định cho tiến trình.
2. Chỉ định đường dẫn **thực sự cần ghi** và cấp ownership/ACL phù hợp.
3. Dùng bước khởi tạo/migration quyền có giới hạn khi cần, thay vì cho tiến trình chính chạy root mãi mãi.
4. Đọc lại danh tính, owner và mode trên chính môi trường triển khai.
5. Giữ volume/secret không cần ghi ở chế độ read-only khi có thể.

## 9. Umask, setgid và file cũ quyết định khả năng ghi lâu dài

Lab dùng `chmod 2770 /data/shared` và `umask 0002` có chủ ý:

~~~text
Directory /data/shared: owner=10001, group=10001, mode=2770
File mới:              owner=UID của tiến trình tạo, group thường=10001,
                       mode thường=0664 nếu tiến trình tạo với 0666 và umask=0002
~~~

Cần phân biệt ba yếu tố:

- **Ownership** (UID/GID) quyết định owner/group bits nào áp dụng.
- **Mode/ACL** quyết định quyền r/w/x.
- **Umask** chỉ hạn chế quyền mặc định tại thời điểm tạo file/directory; nó **không tự sửa những file đã tồn tại**.

Một tiến trình có thể thay umask riêng, còn một ứng dụng có thể chủ động tạo file mode `0600` bất kể umask. Vì vậy, nếu muốn hai service cùng ghi một file, chỉ đặt group chung chưa đủ: còn phải kiểm tra mode file được ứng dụng tạo. Với dữ liệu như database, việc cho hai tiến trình bất kỳ cùng ghi một thư mục không nhất thiết an toàn; quyền có thể đúng nhưng **đồng thời ghi** vẫn làm hỏng dữ liệu nếu ứng dụng không hỗ trợ.

### Vì sao init chỉ `chown` thư mục, không chạy `chown -R`?

Trong lab, `init-permissions` chỉ thay owner/mode của `/data/shared`. Điều này đủ để writer tạo file mới trên volume trống; về sau nếu volume chứa file cũ với owner sai, sửa riêng directory sẽ **không thay owner của file đã tồn tại**.

Đối với volume đã có dữ liệu:

1. Liệt kê file/thư mục và UID/GID số thực tế.
2. Đọc tài liệu của image về user mặc định, cách migration dữ liệu và yêu cầu quyền.
3. Nếu cần đổi ownership, lập kế hoạch dừng ứng dụng/sao lưu và thay đổi có phạm vi chính xác.
4. Tránh `chmod -R 777` hoặc `chown -R` vô điều kiện trên dữ liệu production; chúng có thể làm lộ file nhạy cảm, thay đổi ownership cần thiết của service khác hoặc gây gián đoạn.
5. Sau sửa, chạy lại phép thử ghi **bằng danh tính ứng dụng thật**, không chỉ bằng root.

## 10. Phân biệt lỗi `Permission denied` với `Read-only file system`

Cấu hình này:

~~~yaml
services:
  viewer:
    image: alpine:3.20
    volumes:
      - app_data:/data:ro

volumes:
  app_data: {}
~~~

mount named volume `app_data` vào `/data` ở chế độ **read-only**. Dù file có owner/mode cấp ghi cho UID của tiến trình, lệnh ghi qua mount vẫn có thể thất bại với `Read-only file system` hoặc thông báo tương đương.

Tương tự:

~~~yaml
services:
  app:
    image: example/app:1.0
    read_only: true
    volumes:
      - app_data:/data
volumes:
  app_data: {}
~~~

`read_only: true` chủ yếu yêu cầu root filesystem của container ở chế độ read-only; **mount riêng** `app_data:/data` vẫn có thể là vùng ghi được nếu không thêm `:ro` và quyền filesystem cho phép. Đây là một pattern hữu ích cho container chạy ít đặc quyền: root filesystem read-only, còn một vài đường dẫn cần ghi được mount tường minh.

| Lỗi/kết quả | Nguyên nhân đáng kiểm tra đầu tiên |
| --- | --- |
| `Permission denied` / `EACCES` | UID/GID, mode, quyền thư mục cha, ACL, SELinux, host mapping. |
| `Read-only file system` / `EROFS` | Mount `:ro`, `read_only` hoặc filesystem nguồn đang read-only. |
| `No such file or directory` | Đường dẫn đích hoặc thư mục cha không tồn tại; mount sai. |
| `No space left on device` | Dung lượng hoặc inode/quota hết, không phải lỗi DAC. |
| `Operation not permitted` | Chế độ owner/capability/user namespace/LSM/mount policy cấm thao tác cụ thể. |

**Không dùng `chmod 777` như phản xạ đầu tiên.** Mode `777` không sửa được read-only mount, SELinux label, quyền server NFS, sai đường dẫn hoặc disk full; đồng thời nó có thể cấp truy cập quá rộng.

## 11. Secrets, cấu hình và healthcheck không đồng nghĩa dữ liệu ghi được

Một stack thực tế có thể gắn:

- **Named volume** cho dữ liệu DB/cache cần lưu và ghi.
- **Bind mount read-only** cho file cấu hình.
- **Secrets** cho token/mật khẩu được cấp dưới dạng file.
- **Healthcheck** để quan sát tiến trình ứng dụng có hoạt động hay không.

Ví dụ minh họa cấu trúc:

~~~yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: app_db
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$$POSTGRES_USER\" -d \"$$POSTGRES_DB\""]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Đây là **ví dụ minh họa** về các loại dữ liệu, không phải phần bổ sung của lab Alpine bên trên. PostgreSQL official image có cơ chế khởi tạo dữ liệu/UID riêng, và cần giữ đúng hướng dẫn của image về quyền thư mục dữ liệu. Không chown tùy tiện `/var/lib/postgresql/data` bằng UID `10001` chỉ vì bài lab đã dùng UID đó; UID/GID đúng phải được xác định theo **tiến trình database thực tế** và chính sách của image/nền tảng.

Secret file thường cần đọc, không nên bị ứng dụng sửa. Nếu ứng dụng đọc secret thất bại, cần kiểm tra đường dẫn, quyền đọc và cơ chế cấp secret, **không sửa quyền ghi của volume database để giải quyết nhầm lỗi**. Healthcheck báo healthy cũng chỉ phản ánh phép thử đã chọn; một `pg_isready` thành công không chứng minh mọi đường dẫn backup/log/upload của ứng dụng đều ghi được.

Với Compose, `$$POSTGRES_USER` trong healthcheck để dấu `$` được chuyển tới shell trong container, tránh bị nội suy bởi môi trường host. Việc escape biến cũng khác vấn đề quyền của file mount.

## 12. Vòng đời container và vòng đời quyền/dữ liệu trong volume

Khi writer trong lab đã ghi dữ liệu:

~~~bash
docker compose exec writer sh -c 'cat /data/shared/events.log'
docker compose down
docker volume ls --filter "label=com.docker.compose.project=permissions-lab"
docker compose up -d writer
docker compose exec writer sh -c 'ls -ln /data/shared; cat /data/shared/events.log'
~~~

`docker compose down` thông thường xóa container và network do project quản lý, nhưng **giữ named volume** `app_data`. Vì vậy, dữ liệu và ownership/mode trong volume vẫn tồn tại. Lần `up` sau tạo container mới (container ID đổi), nhưng volume cũ có thể được gắn lại.

Cũng cần nhớ:

- `docker compose stop` dừng container nhưng vẫn giữ container và volume.
- `docker compose start` khởi động lại container đã có, không tạo một volume mới.
- `docker compose up` có thể tạo lại container để áp dụng thay đổi image/config, nhưng không tự reset named volume.
- `docker compose down --volumes` **xóa named volume khai báo cùng anonymous volume liên quan**; đây là thao tác có thể làm mất dữ liệu không thể khôi phục.
- `docker compose rm` chỉ tác động container theo lựa chọn; không đồng nghĩa dọn toàn bộ dữ liệu.
- Đổi tên project hoặc volume có thể làm ứng dụng trỏ sang **volume khác**, dù volume cũ vẫn còn trên Engine.
- Root ownership hoặc mode sai **vẫn tồn tại sau khi container được tạo lại**, vì quyền nằm trên dữ liệu volume, không phải trong tên container.

**Bài học vận hành:** khi xảy ra lỗi quyền sau nâng phiên bản image, đừng vội `down --volumes` để “làm sạch”. Hãy xác định UID/GID của image mới, cấu trúc dữ liệu trên volume, yêu cầu migration và phương án backup/rollback.

## 13. Quy trình chẩn đoán thực tế

Một trình tự giúp khoanh đúng nguyên nhân mà không sửa quyền bừa bãi:

~~~bash
docker compose config
docker compose ps -a
docker compose logs --tail=100 writer
docker compose exec writer id
docker compose exec writer sh -c 'ls -ldn /data /data/shared; ls -ln /data/shared'
docker volume ls --filter "label=com.docker.compose.project=permissions-lab"
docker volume inspect permissions-lab_app_data
~~~

Sau đó thực hiện phép thử ghi **đúng đường dẫn mà ứng dụng cần** bằng user giống tiến trình ứng dụng. Nếu ứng dụng ghi tại `/data/shared/events.log`, thử append trên file đó thay vì chỉ thử tạo file ở `/tmp`.

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Service dùng `user: "10001:10001"` nhưng không tạo được file | Directory thuộc root và mode `755`; user không có quyền ghi | Xem `id`, `ls -ldn`, `stat`; chuẩn bị đúng owner/mode ở thư mục cần ghi. |
| Tạo file mới được nhưng không append file cũ | File cũ mode `644`/owner khác | Xem quyền trên **file**, không chỉ directory; cân nhắc group/ACL. |
| User khác UID nhưng cùng GID vẫn không ghi được | File thiếu group-write hoặc thư mục thiếu group-x | Xem mode file và từng thư mục cha; kiểm tra `id -G`. |
| Một service ghi được, service khác không | UID/GID hoặc supplementary groups khác nhau | So `user`, `group_add`, image `USER` và metadata volume. |
| Chạy root vẫn không ghi được | Mount `:ro`, filesystem RO, SELinux, NFS root_squash hoặc chính sách khác | Xem `Mounts[].RW`, filesystem, labels và logs. |
| Lúc build đã `chown` nhưng chạy vẫn lỗi | Volume/bind mount che đường dẫn trong image | `docker container inspect` để thấy nguồn mount; kiểm tra owner tại runtime. |
| Bind mount lỗi trên Linux nhưng named volume chạy | Quyền host không tương thích UID container | Xem `ls -ldn` host, userns/rootless và mode/ACL. |
| Bind mount có quyền khác giữa Linux và Docker Desktop | Lớp chia sẻ file/UID mapping của host/VM | Kiểm tra nền tảng và cấu hình Docker; tránh áp dụng lệnh Linux một cách máy móc. |
| Sau nâng image, database bị lỗi quyền | UID/GID tiến trình hoặc cách khởi động trong image thay đổi | Đối chiếu yêu cầu image mới; backup và lập kế hoạch migration quyền. |
| Container mới vẫn lỗi như cũ | Dữ liệu/ownership volume được giữ lại | Xem volume đang mount và file owner cũ; tạo lại container không tự chown volume. |
| Dữ liệu “mất” sau đổi `-p` | Đang mount volume project mới | So tên volume, labels và cấu hình Compose; không xóa volume cũ. |
| `Read-only file system` dù file `777` | Mount đã gắn `:ro` hoặc root filesystem read-only | Kiểm tra Compose, `docker inspect` và đường dẫn mount. |
| `No space left on device` | Disk/inode/quota hết | Kiểm tra storage; chmod không giải quyết. |
| Không đọc được secret | Quyền đọc hoặc mount secret không phù hợp | Kiểm tra secret path/mode theo cơ chế cấp secret; không in nội dung bí mật. |

### Kiểm tra đúng tiến trình ứng dụng, không chỉ shell `exec`

Một ứng dụng có thể chuyển user sau khi start hoặc spawn worker subprocess chạy bằng UID khác. Khi `docker compose exec app id` trả UID A nhưng log báo lỗi từ process UID B, việc chown theo UID A có thể không giải quyết lỗi.

Trên container Linux có công cụ phù hợp, hãy quan sát tiến trình và PID bằng `ps` hoặc công cụ giám sát có sẵn trong image, và đối chiếu danh tính process thực sự mở đường dẫn. Với image rất tối giản, có thể dùng container debug hoặc công cụ thích hợp được cho phép, nhưng tránh cài thêm gói vào container production chỉ để chẩn đoán nếu có phương án quan sát an toàn hơn.

## 14. Bài tập thực hành và tự đánh giá

**Bài 1 — Đọc quyền bằng số.** Trong lab, sau `up -d writer`, dùng `id`, `ls -ldn` và `stat` để ghi UID/GID của worker, owner/group của `/data/shared` và `events.log`, cùng mode của chúng. Giải thích tại sao phải xem UID/GID **số**, không chỉ tên user.

**Bài 2 — Owner ghi, other bị từ chối.** Chạy một phép append từ writer UID `10001` và một phép append bằng container tác vụ UID:GID `10002:10002`. Dự đoán kết quả trước khi chạy, sau đó đối chiếu với mode `2770` và `664`.

**Bài 3 — Group-write.** Chạy phép append bằng UID:GID `10002:10001`. Vì sao user có UID khác owner vẫn ghi được? Thử đổi mode file thành `644`, tạo file mới bằng group, rồi append file cũ. Sự khác biệt đến từ quyền của directory hay file?

**Bài 4 — Umask và setgid.** Thư mục `shared` có mode `2770`, nhưng một file mới có mode `644`. Hãy giải thích vai trò độc lập của setgid và umask. Cách nào giúp các tiến trình thuộc cùng group cộng tác mà không cần mở quyền other?

**Bài 5 — Named volume và bind mount.** Thay volume logic của writer bằng bind mount tới một thư mục lab trên host. Trước khi thử, kiểm tra owner/mode của thư mục host. Vì sao `user: "10001:10001"` không đảm bảo đường dẫn có thể ghi? Nêu khác biệt giữa Linux Engine và Docker Desktop.

**Bài 6 — Read-only.** Thêm một service đọc cùng named volume với `:ro`. Dự đoán điều gì xảy ra khi thử `echo x > /data/shared/new.txt` dù UID/GID và mode trên file system có vẻ đủ. Vì sao kết quả không thể sửa bằng `chmod 777`?

**Bài 7 — Trường hợp production.** Một image PostgreSQL mới chạy bằng UID khác trước. Volume chứa dữ liệu quan trọng từ bản cũ; container mới báo permission denied. Hãy đề xuất thứ tự kiểm tra và kế hoạch thay đổi có sao lưu, tránh đưa ra `chown -R` mù quáng hoặc `down --volumes`.

**Bài 8 — Tạo lại container.** Dùng `docker compose down` rồi `docker compose up -d writer`. So nội dung `events.log` và owner/mode trước/sau; giải thích vì sao chúng có thể giữ nguyên khi container ID đã thay đổi.

**Bài 9 — Bảo mật và bổ sung group.** So hai cách sửa lỗi: cho ứng dụng chạy root hoặc thêm supplementary group `10001` bằng `group_add` và cấp group permissions tối thiểu. Khi nào group access đúng hơn? Những giới hạn nào của `group_add` vẫn còn?

**Bài 10 — Phân loại lỗi.** Với ba thông báo `Permission denied`, `Read-only file system` và `No space left on device`, hãy liệt kê trường/thuộc tính cần kiểm tra trước. Tại sao không nên dùng cùng một lệnh sửa quyền cho cả ba?

**Tiêu chí đạt:** bạn biết lấy UID/GID/nhóm thực của tiến trình; đọc ownership/mode của file và directory; phân biệt quyền tạo, append và traverse; cấu hình `user`, `group_add` và bước init phù hợp; kiểm tra named volume/bind mount cùng `Mounts[].RW`; không dùng quyền root hay mode `777` làm phương án mặc định; và bảo toàn dữ liệu khi thay image hoặc tạo lại container.

## Ghi nhớ

**Quyền ghi trên Docker volume phụ thuộc vào danh tính của tiến trình, owner UID:GID, mode/ACL và trạng thái mount — không chỉ vào việc đã khai báo `volumes` trong Compose.** Khi service không ghi được dữ liệu, hãy kiểm tra **`id` của tiến trình, `ls -ldn`/`stat` của đường dẫn, loại mount và cờ read-only**, rồi thực hiện một phép thử ghi đúng kiểu ứng dụng cần. Với named volume, quyền và dữ liệu có thể tồn tại qua nhiều lần tạo lại container; với bind mount, quyền host và ánh xạ UID/GID còn quan trọng hơn. Cách làm bền vững là dùng UID/GID ổn định, cấp quyền tối thiểu ở đúng thư mục, lưu dữ liệu bền vững an toàn và chỉ sửa ownership sau khi hiểu đầy đủ tác động đến ứng dụng cùng các service chia sẻ dữ liệu.
