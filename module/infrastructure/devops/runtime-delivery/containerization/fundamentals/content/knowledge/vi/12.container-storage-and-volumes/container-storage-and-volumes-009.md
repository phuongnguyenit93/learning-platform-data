# Quyền đọc ghi, UID hoặc GID và lỗi permission denied với mount

Trong chương **Lưu trữ dữ liệu với volume, bind mount và tmpfs**, container thường chạy bằng user không đặc quyền và ghi dữ liệu vào các mount do host hoặc Docker quản lý. Một mount có thể đã được gắn đúng đường dẫn nhưng ứng dụng vẫn gặp lỗi **Permission denied** vì UID/GID của tiến trình không khớp với owner/group của dữ liệu, mode bits không cho phép thao tác hoặc chính sách bảo mật của host chặn truy cập.

Với module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài học tập trung vào cách Linux kiểm tra quyền truy cập, cách UID/GID bên trong container liên hệ với host, và cách chẩn đoán lỗi khi dùng bind mount, named volume hoặc tmpfs.

Sau bài học, người học có thể:

- Giải thích UID, GID, owner, group và mode bits trong kiểm soát quyền truy cập.
- Phân biệt quyền trên thư mục với quyền trên file.
- Hiểu vì sao username trong container không quyết định quyền trên host.
- Chẩn đoán lỗi permission denied với bind mount, named volume và tmpfs.
- Nhận biết ảnh hưởng của rootless Docker, user namespace remapping và Docker Desktop.
- Sử dụng chown, chmod, ACL và các tùy chọn mount có chủ đích.
- Thiết kế cách khởi tạo quyền cho volume mà không cấp quyền root rộng hơn cần thiết.

## 1. Vì sao mount thành công nhưng ứng dụng vẫn không ghi được?

Mount giải quyết việc đưa một filesystem hoặc đường dẫn từ host vào namespace của container. Nó không tự động cấp quyền đọc/ghi cho user chạy ứng dụng.

Ví dụ, host có thư mục:

~~~bash
mkdir -p /srv/app-data
sudo chown root:root /srv/app-data
sudo chmod 0755 /srv/app-data
~~~

Container chạy bằng UID 10001:

~~~bash
docker run --rm --user 10001:10001 --mount type=bind,src=/srv/app-data,dst=/data alpine:3.20 sh -c 'touch /data/test.txt'
~~~

Mount có thể được tạo thành công, nhưng thao tác touch thất bại vì thư mục thuộc root và chỉ owner có quyền ghi. Group và others chỉ có quyền đọc/đi xuyên thư mục.

Điểm cần nhớ: **Docker mount không đồng nghĩa với việc Docker thay đổi owner hoặc permission của dữ liệu nguồn**. Kernel vẫn áp dụng quyền truy cập của filesystem và user namespace.

## 2. UID, GID và cách Linux kiểm tra quyền

Linux sử dụng số định danh thay vì tên user để kiểm soát quyền truy cập ở cấp kernel:

- **UID (User Identifier):** định danh user sở hữu tiến trình hoặc file.
- **GID (Group Identifier):** định danh group chính của tiến trình hoặc file.
- **Supplementary groups:** các group bổ sung mà tiến trình là thành viên.
- **Owner/group của file:** UID và GID được lưu trong metadata inode.

Tên như root, app, www-data hoặc postgres là cách hệ thống hiển thị số UID/GID qua cơ sở dữ liệu user/group, thường là /etc/passwd và /etc/group. Hai môi trường có thể dùng tên khác nhau nhưng cùng UID/GID; ngược lại, cùng tên user có thể mang UID khác nhau.

Ví dụ:

~~~bash
id
id app
id 10001
~~~

Lệnh id cho biết UID, GID chính và các group bổ sung của user hiện tại hoặc user được chỉ định.

Trong container:

~~~bash
docker run --rm --user 10001:10002 alpine:3.20 id
~~~

Tiến trình được chạy với UID 10001 và GID chính 10002. Nếu image không có username tương ứng, kernel vẫn có thể áp dụng quyền theo số định danh; tuy nhiên, ứng dụng cần tra cứu username, home directory hoặc thông tin user có thể yêu cầu entry tương ứng trong /etc/passwd.

## 3. Owner, group và mode bits

Mỗi file hoặc thư mục có owner, group và tập quyền truy cập. Có thể xem bằng:

~~~bash
ls -ln /srv/app-data
stat -c '%u:%g %a %n' /srv/app-data
~~~

Tùy chọn -n hiển thị UID/GID dạng số. Đây là cách hữu ích để so sánh quyền giữa host và container mà không bị nhầm bởi tên user khác nhau.

### Ba nhóm quyền

Mode bits chia quyền thành ba nhóm:

- **u (user/owner):** owner của file.
- **g (group):** các tiến trình thuộc group của file.
- **o (others):** mọi user còn lại.

Mỗi nhóm có thể có:

- **r (read):** đọc nội dung file; với thư mục, liệt kê tên entry.
- **w (write):** sửa nội dung file; với thư mục, tạo, xóa hoặc đổi tên entry khi kết hợp quyền execute.
- **x (execute):** chạy file thực thi; với thư mục, đi xuyên qua và truy cập entry theo đường dẫn.

### Quyền trên thư mục khác quyền trên file

Với file:

- Có quyền đọc cho phép đọc nội dung.
- Có quyền ghi cho phép sửa nội dung.
- Có quyền execute cho phép thực thi file nếu định dạng và chính sách cho phép.

Với thư mục:

- Read cho phép liệt kê entry names.
- Write cho phép tạo hoặc xóa entry, nhưng thao tác truy cập thường cần thêm execute.
- Execute cho phép traverse thư mục và truy cập file bên trong nếu các quyền liên quan cho phép.

Vì vậy, muốn tạo file mới trong /data, tiến trình thường cần quyền write và execute trên thư mục /data. Muốn sửa một file đã tồn tại, tiến trình cần quyền phù hợp trên chính file đó; muốn xóa file, quyền trên thư mục cha là yếu tố quyết định, có thể chịu ảnh hưởng của sticky bit và ACL.

### Ví dụ mode thường gặp

| Mode | Ý nghĩa |
|---|---|
| 0755 | Owner đọc/ghi/thực thi; group và others đọc/thực thi |
| 0750 | Owner toàn quyền; group đọc/thực thi; others không có quyền |
| 0700 | Chỉ owner có toàn quyền |
| 0770 | Owner và group có toàn quyền |
| 0644 | Owner đọc/ghi; group và others chỉ đọc |
| 0660 | Owner và group đọc/ghi |
| 1777 | Mọi user có thể tạo file; sticky bit hạn chế xóa/đổi tên file của user khác |

Không nên dùng chmod 777 như cách xử lý mặc định. Nó cho mọi user quyền ghi và có thể khiến một tiến trình không liên quan sửa hoặc thay thế dữ liệu.

## 4. Umask và quyền của file mới

Khi chương trình tạo file hoặc thư mục, quyền được yêu cầu sẽ chịu ảnh hưởng của **umask**. Umask loại bỏ một số quyền khỏi mode được yêu cầu.

Kiểm tra umask:

~~~bash
umask
~~~

Ví dụ, với umask 0022, file thường được tạo từ mode cơ sở 0666 thành 0644; thư mục thường được tạo từ 0777 thành 0755. Kết quả thực tế còn phụ thuộc chương trình tạo file và mode mà chương trình truyền cho syscall.

Có thể đặt umask khi chạy command:

~~~bash
umask 0007
mkdir -p /data
touch /data/example.txt
~~~

Umask không sửa permission của file đã tồn tại và không thay owner/group. Nếu ứng dụng cần file có group chia sẻ, cần thiết kế owner, group, setgid directory hoặc ACL phù hợp.

## 5. Bind mount: quyền của host áp dụng cho tiến trình container

Bind mount ánh xạ một đường dẫn cụ thể từ host vào container:

~~~bash
docker run --rm --mount type=bind,src=/srv/app-data,dst=/data myapp:1.0
~~~

Trên Docker Engine Linux thông thường, tiến trình trong container truy cập inode của đường dẫn host đã mount. Kernel kiểm tra UID/GID và permission theo danh tính hiệu lực của tiến trình sau khi xét user namespace mapping.

Tên user trong container không làm thay đổi owner trên host. Nếu container có user app với UID 10001, còn thư mục host thuộc UID 1000, kernel so sánh các ID và quyền thực tế, không so sánh chuỗi tên app với tên tài khoản trên host.

### Xem quyền ở cả hai phía

Trên host:

~~~bash
stat -c '%u:%g %a %n' /srv/app-data
~~~

Trong container:

~~~bash
docker run --rm --mount type=bind,src=/srv/app-data,dst=/data alpine:3.20 sh -c 'id; stat -c "%u:%g %a %n" /data'
~~~

Với Docker Engine Linux và không bật user namespace remapping, số UID/GID thường được nhìn thấy giống nhau ở hai phía. Khi bật rootless mode hoặc user namespace remapping, mapping có thể khiến ID bên trong container khác ID mà host nhìn thấy.

### Thư mục nguồn phải có quyền phù hợp

Nếu ứng dụng chạy UID 10001 và cần ghi vào bind mount, có thể chuẩn bị thư mục host theo UID/GID phù hợp:

~~~bash
sudo chown 10001:10001 /srv/app-data
sudo chmod 0750 /srv/app-data
~~~

Hoặc nếu nhiều tiến trình cùng group cần ghi:

~~~bash
sudo chown 10001:2000 /srv/app-data
sudo chmod 2770 /srv/app-data
~~~

Bit setgid trên thư mục khiến file/thư mục mới thường kế thừa group của thư mục cha trên hệ thống Linux thông thường. Ứng dụng và các tiến trình cộng tác vẫn cần group 2000 trong supplementary groups hoặc GID chính.

Không thay owner một thư mục host tùy tiện nếu nó chứa dữ liệu do user hoặc dịch vụ khác quản lý. Trước khi chown, xác minh đường dẫn nguồn, nội dung, chính sách backup và user thực sự cần quyền.

## 6. Named volume: dữ liệu do Docker quản lý nhưng quyền vẫn là quyền Linux

Named volume có vòng đời độc lập với container:

~~~bash
docker volume create app-data
docker run -d --name app --mount type=volume,src=app-data,dst=/var/lib/app myapp:1.0
~~~

Docker quản lý vị trí lưu volume, nhưng permission của file trong volume vẫn ảnh hưởng tới tiến trình container. Named volume không tự động làm cho mọi user có quyền ghi.

### Volume mới và nội dung trong image

Khi gắn một volume rỗng vào một thư mục đã có dữ liệu trong image, Docker mặc định có thể sao chép nội dung ban đầu của thư mục đó vào volume. Cơ chế này thường được gọi là copy-up. Có thể tắt hành vi sao chép bằng tùy chọn volume-nocopy trong các trường hợp phù hợp.

Ví dụ:

~~~bash
docker run --rm --mount type=volume,src=app-data,dst=/var/lib/app,volume-nocopy myapp:1.0
~~~

Không nên dựa vào copy-up để sửa quyền cho volume đã tồn tại. Volume có dữ liệu trước đó giữ metadata của dữ liệu đó; Docker không tự đổi owner mỗi lần container được tạo.

### Kiểm tra volume

~~~bash
docker volume inspect app-data
docker inspect --format '{{json .Mounts}}' app
~~~

Các lệnh này cho biết thông tin volume và mount của container. Đường dẫn mount thực tế có thể khác giữa Docker Engine Linux, Docker Desktop và các driver volume.

## 7. Tmpfs: quyền mount và quyền tiến trình

Tmpfs cung cấp filesystem tạm trong bộ nhớ của môi trường host hoặc VM. Có thể đặt owner, group và mode khi mount:

~~~bash
docker run --rm --user 10001:10001 --tmpfs /tmp/app:rw,nosuid,nodev,size=64m,uid=10001,gid=10001,mode=0700 myapp:1.0
~~~

Trong ví dụ:

- Tiến trình chạy bằng UID/GID 10001.
- Tmpfs được mount tại /tmp/app.
- Root của tmpfs có owner 10001:10001.
- Mode 0700 chỉ cho owner truy cập.
- Dung lượng được giới hạn ở 64 MiB.

Nếu tmpfs có owner root và mode 0700 nhưng tiến trình chạy UID 10001, ứng dụng không thể tạo file. Khi gặp lỗi, hãy kiểm tra cả mount options lẫn user chạy ứng dụng.

Tmpfs không phải nơi lưu dữ liệu bền vững. Dữ liệu biến mất khi mount hoặc container kết thúc theo vòng đời tương ứng. Ngoài ra, dữ liệu tmpfs tiêu thụ bộ nhớ của host/VM và có thể bị ảnh hưởng bởi giới hạn bộ nhớ container.

## 8. Chạy bằng user không đặc quyền và chuẩn bị quyền trong Dockerfile

Một Dockerfile nên tạo các thư mục ứng dụng cần ghi và đặt owner/mode trước khi chuyển sang user không đặc quyền:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY --chown=0:0 . /app

RUN install -d -o 10001 -g 10001 -m 0750 /var/lib/myapp && install -d -o 10001 -g 10001 -m 0700 /tmp/myapp

ENV HOME=/home/myapp
ENV TMPDIR=/tmp/myapp

RUN install -d -o 10001 -g 10001 -m 0750 /home/myapp

USER 10001:10001
CMD ["python", "app.py"]
~~~

Mã ứng dụng được giữ ở trạng thái chỉ đọc đối với user runtime, còn dữ liệu được ghi vào các thư mục riêng. Khi triển khai, có thể mount volume vào /var/lib/myapp và tmpfs vào /tmp/myapp.

Nếu image có user/group được đặt tên, có thể dùng:

~~~dockerfile
RUN groupadd --gid 10001 app && useradd --uid 10001 --gid 10001 --create-home app
USER app
~~~

Cú pháp tạo user phụ thuộc distro. Alpine dùng công cụ adduser/addgroup với tùy chọn khác Debian. Khi cần tính di động, có thể dùng UID/GID số trong USER, nhưng hãy kiểm tra ứng dụng có cần username hoặc home directory hay không.

## 9. Rootless Docker và user namespace remapping

Trong cấu hình Docker Engine Linux mặc định, UID/GID trong container có thể tương ứng trực tiếp với UID/GID trên host. Nhưng hai cơ chế sau thay đổi quan hệ đó.

### User namespace remapping

User namespace cho phép ánh xạ UID/GID bên trong container sang một dải ID khác trên host. Ví dụ một UID trong container có thể được ánh xạ sang subuid/subgid của tài khoản quản lý daemon.

Hệ quả:

- Tiến trình root trong container không nhất thiết là root trên host.
- File do container tạo trên bind mount có thể hiện owner là một UID lớn hoặc khác biệt trên host.
- Chown trên host cần dùng ID sau mapping, không chỉ ID hiển thị bên trong container.
- Một số thao tác ownership có thể bị giới hạn theo dải ID được cấp.

### Rootless Docker

Rootless Docker chạy daemon và container dưới user không đặc quyền. UID 0 bên trong container được ánh xạ tới user sở hữu rootless daemon; các UID khác thường ánh xạ qua dải subordinate IDs.

Do đó, không thể giả định chown hoặc chmod bên trong container sẽ tạo ra cùng owner như khi chạy Docker Engine rootful. Cần kiểm tra mapping và quyền của user sở hữu daemon.

### Cách kiểm tra mapping

Trong container:

~~~bash
id
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

Trên host Linux, có thể kiểm tra cấu hình subordinate IDs:

~~~bash
grep -E '^(root|appuser):' /etc/subuid /etc/subgid
~~~

Tên user trong ví dụ cần thay bằng tài khoản quản lý Docker daemon. Các file mapping có thể khác theo cấu hình hệ thống.

## 10. Docker Desktop và khác biệt filesystem host

Docker Desktop chạy Linux containers trong môi trường Linux được quản lý bởi Desktop. Bind mount từ macOS hoặc Windows đi qua lớp chia sẻ file của Desktop; hành vi owner, permission và hiệu năng có thể khác Docker Engine Linux thuần.

### macOS

macOS sử dụng filesystem và quyền POSIX nhưng ánh xạ qua lớp chia sẻ file của Docker Desktop. Một số metadata như UID/GID và file mode được chuyển đổi hoặc trình bày theo quy tắc của backend chia sẻ file.

Nếu gặp permission denied:

- Kiểm tra quyền thư mục trên macOS host.
- Kiểm tra thư mục có được Docker Desktop cấp quyền chia sẻ không.
- Kiểm tra user trong container và quyền truy cập mà backend cung cấp.
- Thử named volume nếu không cần truy cập trực tiếp dữ liệu từ host.

### Windows

Bind mount từ NTFS có thể chịu ảnh hưởng của ACL Windows và cơ chế chia sẻ file của Docker Desktop. UID/GID Linux bên trong container không nhất thiết tương ứng trực tiếp với owner hiển thị trong Explorer.

Khi ứng dụng cần semantics POSIX rõ ràng, named volume do môi trường Linux của Docker Desktop quản lý thường dễ dự đoán hơn bind mount từ một thư mục Windows. Nếu phải dùng bind mount, kiểm tra quyền NTFS, quyền chia sẻ và cách backend ánh xạ permission.

Không nên kết luận rằng mọi lỗi permission trên Docker Desktop có thể sửa bằng chown bên trong container. Nếu filesystem nguồn là Windows hoặc được chia sẻ qua backend, quyền thực tế còn phụ thuộc host filesystem và cơ chế chia sẻ.

## 11. ACL, setgid và chia sẻ thư mục giữa nhiều user

Mode bits chỉ biểu diễn owner, group và others. Khi cần chia sẻ thư mục cho nhiều user hoặc nhiều group với quyền khác nhau, Linux có thể dùng Access Control Lists (ACL).

Xem ACL:

~~~bash
getfacl /srv/app-data
~~~

Cấp quyền ghi cho một user cụ thể:

~~~bash
setfacl -m u:10001:rwx /srv/app-data
~~~

Cấp quyền mặc định cho file/thư mục mới được tạo bên trong:

~~~bash
setfacl -m d:u:10001:rwx /srv/app-data
~~~

ACL mặc định giúp quyền có thể được kế thừa bởi entry mới, nhưng kết quả cuối vẫn chịu ảnh hưởng của mode được chương trình yêu cầu và ACL mask. Cần kiểm tra bằng getfacl sau khi tạo file thử.

Với mô hình group chia sẻ, có thể dùng setgid directory:

~~~bash
chgrp 2000 /srv/app-data
chmod 2770 /srv/app-data
~~~

File mới thường kế thừa group 2000 từ thư mục cha. Tiến trình cần là thành viên của group này và umask phải cho phép quyền group tương ứng.

## 12. SELinux và các chính sách bảo mật bổ sung

Trên hệ thống bật SELinux, quyền Unix truyền thống có thể đúng nhưng truy cập vẫn bị từ chối do nhãn bảo mật. Bind mount có thể cần nhãn phù hợp với container.

Docker hỗ trợ các tùy chọn nhãn cho bind mount trên hệ thống tương thích:

- **z** dùng nhãn chia sẻ cho nhiều container.
- **Z** dùng nhãn riêng cho một container.

Ví dụ:

~~~bash
docker run --rm -v /srv/app-data:/data:Z myapp:1.0
~~~

Chỉ dùng tùy chọn này khi host thực sự dùng SELinux và chính sách triển khai cho phép. Việc relabel có thể thay đổi nhãn trên đường dẫn host; không áp dụng tùy tiện cho thư mục hệ thống hoặc dữ liệu dùng chung ngoài phạm vi dự kiến.

AppArmor, seccomp, ACL, NFS export policy và các chính sách bảo mật khác cũng có thể ảnh hưởng đến thao tác file. Nếu mode bits và UID/GID có vẻ đúng mà truy cập vẫn bị từ chối, kiểm tra audit log và chính sách bảo mật của host.

## 13. Các nguyên nhân thường gặp của permission denied

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| Không tạo được file trong bind mount | UID/GID không có quyền ghi trên thư mục host | id, stat, ls -ln |
| Đọc được nhưng không ghi được | Mode chỉ cấp read/traverse | stat, namei -l |
| Thư mục có quyền nhưng vẫn không truy cập được | Thiếu execute trên một thư mục cha | namei -l /data/path |
| Chạy root trong container vẫn bị từ chối | User namespace mapping, SELinux, ACL hoặc NFS policy | uid_map, getfacl, audit log |
| Named volume cũ bị lỗi sau nâng cấp image | Volume giữ owner/mode từ lần chạy trước | docker volume inspect, kiểm tra metadata |
| Tmpfs không ghi được | uid/gid/mode mount không khớp user | findmnt, stat, id |
| Bind mount trên Docker Desktop lỗi | Host ACL hoặc file sharing backend | Kiểm tra quyền host và cấu hình Desktop |
| Tạo file được nhưng xóa không được | Quyền ghi/execute trên thư mục cha, sticky bit hoặc ACL | stat, getfacl |
| File mới có group không mong muốn | Primary/supplementary group, setgid hoặc umask | id, stat, umask |

Không nên sửa tất cả bằng cách chạy container dưới root hoặc đặt permission 777. Hãy xác định lớp quyền đang từ chối thao tác trước.

## 14. Quy trình chẩn đoán theo từng lớp

Khi ứng dụng báo Permission denied với mount, có thể làm theo thứ tự:

### Bước 1: Xác định đường dẫn và thao tác bị lỗi

Đọc log hoặc stack trace để biết file nào đang được mở, tạo, sửa, xóa hoặc đổi tên. Quyền cần thiết khác nhau theo thao tác.

### Bước 2: Xác định danh tính tiến trình

~~~bash
docker exec app id
docker inspect --format '{{.Config.User}}' app
~~~

Kiểm tra UID, GID chính và supplementary groups. Nếu container đã dừng, dùng inspect để đọc cấu hình user và chạy công cụ chẩn đoán trong môi trường phù hợp.

### Bước 3: Xác định loại mount

~~~bash
docker inspect --format '{{json .Mounts}}' app
~~~

Xác định mount là bind, volume hay tmpfs; source, destination và chế độ read-write/read-only.

### Bước 4: Kiểm tra owner và mode

Trong container:

~~~bash
ls -ldn /data
stat -c '%u:%g %a %n' /data
namei -l /data/subdir/file.txt
~~~

Trên host Linux, kiểm tra đường dẫn nguồn tương ứng. namei -l hữu ích để tìm một thư mục cha thiếu quyền execute.

### Bước 5: Kiểm tra user namespace và ACL

~~~bash
cat /proc/self/uid_map
cat /proc/self/gid_map
getfacl /data
~~~

Nếu host dùng SELinux, kiểm tra nhãn và audit log. Nếu volume nằm trên NFS hoặc filesystem mạng, kiểm tra export policy, root_squash và mapping user/group ở máy chủ lưu trữ.

### Bước 6: Sửa quyền tối thiểu và kiểm tra lại

Thay owner, group, ACL hoặc mount option đúng phạm vi. Sau đó chạy lại đúng thao tác gây lỗi bằng cùng UID/GID mà ứng dụng sử dụng. Xác nhận cả đọc, ghi, tạo, đổi tên và xóa nếu ứng dụng cần những thao tác đó.

## 15. Khởi tạo quyền cho volume

Một ứng dụng có thể cần volume mới có owner phù hợp. Có một số cách tổ chức:

### Chuẩn bị volume bằng init container hoặc init service

Một tiến trình khởi tạo có quyền phù hợp có thể tạo thư mục, đặt owner/group và permission trước khi ứng dụng chính chạy. Trong hệ thống điều phối, init container thường được dùng cho mục đích này.

Ví dụ minh họa trên Docker:

~~~bash
docker run --rm --user 0:0 --mount type=volume,src=app-data,dst=/data alpine:3.20 sh -c 'chown 10001:10001 /data && chmod 0750 /data'
~~~

Đây là thao tác quản trị có phạm vi trên volume được mount. Chỉ thực hiện khi đã xác minh đúng volume và hiểu quyền của runtime; không dùng root init như một cách mặc định cho mọi lần chạy.

### Dùng group thay vì chuyển owner toàn bộ dữ liệu

Nếu nhiều tiến trình cần chia sẻ dữ liệu, có thể chọn một group chung, đặt setgid trên thư mục và thêm group đó vào supplementary groups của container. Cách này tránh phải thay owner mỗi lần triển khai, nhưng cần thống nhất GID giữa các image và môi trường.

### Cẩn trọng với dữ liệu đã tồn tại

Không chạy chown -R trên volume lớn mà không đánh giá:

- Có thể mất nhiều thời gian và tạo I/O lớn.
- Có thể thay đổi quyền của file do hệ thống khác quản lý.
- Có thể làm gián đoạn ứng dụng đang sử dụng dữ liệu.
- Có thể không hoạt động như mong đợi trên NFS, rootless hoặc user namespace remapping.

Nên có migration hoặc bước chuẩn hóa quyền rõ ràng, có thể quan sát và chạy có kiểm soát.

## 16. Thực hành: bind mount và named volume

### Bài tập A: Tái hiện lỗi với bind mount

Trên Linux host:

~~~bash
sudo mkdir -p /srv/permission-lab
sudo chown root:root /srv/permission-lab
sudo chmod 0755 /srv/permission-lab
~~~

Chạy container không phải root:

~~~bash
docker run --rm --user 10001:10001 --mount type=bind,src=/srv/permission-lab,dst=/data alpine:3.20 sh -c 'id; touch /data/probe.txt'
~~~

Lệnh touch sẽ thất bại do UID 10001 không có quyền ghi vào thư mục root-owned mode 0755.

### Bài tập B: Cấp quyền tối thiểu

Trên host:

~~~bash
sudo chown 10001:10001 /srv/permission-lab
sudo chmod 0750 /srv/permission-lab
~~~

Chạy lại lệnh tạo file. Sau đó kiểm tra owner:

~~~bash
stat -c '%u:%g %a %n' /srv/permission-lab/probe.txt
~~~

File mới sẽ thuộc UID/GID mà tiến trình sử dụng, trừ khi có cơ chế group, ACL hoặc mapping khác tác động.

### Bài tập C: Named volume và user không đặc quyền

Tạo volume:

~~~bash
docker volume create permission-lab-data
~~~

Khởi tạo quyền:

~~~bash
docker run --rm --user 0:0 --mount type=volume,src=permission-lab-data,dst=/data alpine:3.20 sh -c 'chown 10001:10001 /data && chmod 0750 /data'
~~~

Chạy ứng dụng với UID/GID 10001:

~~~bash
docker run --rm --user 10001:10001 --mount type=volume,src=permission-lab-data,dst=/data alpine:3.20 sh -c 'id; touch /data/probe.txt; ls -ln /data'
~~~

Volume giữ dữ liệu và owner qua vòng đời container. Khi xóa container rồi mount lại cùng volume, quyền vẫn được giữ cho tới khi có thao tác thay đổi metadata.

### Bài tập D: Tmpfs với UID/GID

~~~bash
docker run --rm --user 10001:10001 --tmpfs /scratch:rw,nosuid,nodev,size=16m,uid=10001,gid=10001,mode=0700 alpine:3.20 sh -c 'touch /scratch/probe.txt && ls -ldn /scratch /scratch/probe.txt'
~~~

Thử bỏ uid/gid hoặc đổi mode để quan sát lỗi. So sánh kết quả với bind mount và named volume.

## 17. Những nhầm lẫn thường gặp

**“Tên user giống nhau nghĩa là quyền giống nhau.”** Kernel so sánh UID/GID và permission, không dựa trên tên hiển thị.

**“Mount thành công nghĩa là có quyền ghi.”** Mount chỉ gắn filesystem hoặc đường dẫn. Quyền truy cập vẫn do owner, group, mode, ACL và chính sách bảo mật quyết định.

**“Root trong container luôn là root của host.”** User namespace remapping và rootless Docker có thể ánh xạ UID 0 trong container sang UID không đặc quyền trên host.

**“Chown trong Dockerfile sửa được bind mount trên host.”** Chown trong image chỉ thay metadata của filesystem image. Khi mount bind vào đường dẫn đó, nội dung và quyền của nguồn host sẽ được nhìn thấy.

**“Named volume luôn tự sửa owner theo USER.”** Volume đã có dữ liệu giữ owner/mode của nó. Cần quy trình khởi tạo hoặc migration quyền riêng.

**“chmod 777 là cách sửa lỗi nhanh an toàn.”** Cách này mở quyền ghi cho mọi user và có thể tạo lỗ hổng hoặc hỏng dữ liệu.

**“Nếu UID/GID đúng thì không thể còn lỗi permission.”** ACL, SELinux, AppArmor, NFS root_squash, mount read-only hoặc user namespace mapping vẫn có thể từ chối thao tác.

**“Chỉ cần quyền write trên thư mục là đủ.”** Nhiều thao tác trên thư mục còn cần execute; truy cập theo đường dẫn cũng cần execute trên từng thư mục cha.

## 18. Kiểm tra mức độ hiểu bài

Hãy giải thích hoặc thực hiện các tình huống sau:

1. Container chạy bằng UID 10001 nhưng bind mount có owner root:root và mode 0755. Vì sao không tạo được file?
2. Vì sao cùng một username app trong hai image có thể không có cùng quyền khi truy cập một bind mount?
3. Phân biệt quyền write trên file với quyền write và execute trên thư mục.
4. Một volume đã có dữ liệu từ phiên bản trước với owner 1000:1000. Image mới chạy bằng 10001:10001. Cần kiểm tra và chuẩn bị gì trước khi triển khai?
5. Vì sao chown trong Dockerfile không đảm bảo bind mount từ host có owner tương ứng?
6. Khi bật rootless Docker, vì sao file do container tạo có thể xuất hiện trên host với UID khác?
7. Một thư mục có mode 0770 nhưng tiến trình vẫn bị từ chối. Hãy nêu các lớp quyền bổ sung cần kiểm tra.
8. Khi nào nên dùng ACL hoặc setgid directory thay vì đổi owner toàn bộ volume?
9. Một tmpfs được mount với owner root và mode 0700, trong khi ứng dụng chạy UID 10001. Cách sửa phù hợp là gì?
10. Vì sao không nên chạy chown -R trên volume production mỗi lần khởi động container?

## 19. Ghi nhớ

- Linux kiểm soát quyền bằng UID/GID, owner, group, mode bits và các chính sách bổ sung; tên user chỉ là cách biểu diễn số định danh.
- Bind mount giữ quyền của filesystem nguồn. Mount thành công không có nghĩa tiến trình container được phép đọc hoặc ghi.
- Quyền trên thư mục cần được hiểu riêng: tạo/xóa entry thường cần write và execute; đi xuyên đường dẫn cần execute trên các thư mục cha.
- Named volume có vòng đời riêng nhưng vẫn giữ owner/mode của dữ liệu. Volume cũ không tự đổi quyền theo USER trong image mới.
- Tmpfs cần owner, group và mode phù hợp với UID/GID của tiến trình, đồng thời phải tính giới hạn bộ nhớ.
- Rootless Docker và user namespace remapping thay đổi ánh xạ UID/GID giữa container và host.
- ACL, setgid, SELinux, AppArmor và chính sách filesystem mạng có thể ảnh hưởng đến kết quả truy cập.
- Chẩn đoán theo thứ tự: xác định đường dẫn và thao tác, kiểm tra danh tính tiến trình, loại mount, owner/mode, mapping và chính sách bảo mật.
- Cấp quyền tối thiểu và chuẩn hóa volume có kiểm soát; tránh dùng root hoặc chmod 777 như giải pháp mặc định.
