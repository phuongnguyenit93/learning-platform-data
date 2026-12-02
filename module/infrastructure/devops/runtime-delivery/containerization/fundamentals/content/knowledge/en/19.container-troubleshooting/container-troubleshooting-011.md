# Lỗi quyền volume do UID, GID hoặc chính sách truy cập của host

Container có thể khởi chạy bình thường nhưng ứng dụng vẫn gặp lỗi Permission denied khi đọc hoặc ghi volume. Nguyên nhân thường nằm ở sự khác nhau giữa UID/GID của tiến trình trong container và owner/group của file trên host. Ngoài quyền Unix truyền thống, truy cập còn có thể bị giới hạn bởi ACL, SELinux, AppArmor, user namespace, NFS hoặc cơ chế chia sẻ file của Docker Desktop. Muốn xử lý đúng, cần xác định loại mount, danh tính số của tiến trình, quyền trên từng thành phần đường dẫn và lớp chính sách nào đang từ chối thao tác.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này trình bày quy trình chẩn đoán lỗi quyền volume theo UID, GID và chính sách host, cách phân biệt bind mount với named volume, cách sửa ownership có phạm vi và cách giữ nguyên nguyên tắc quyền tối thiểu.

## 1. Nhận diện triệu chứng trước khi sửa

Các thông báo sau có thể trông giống nhau nhưng nguyên nhân khác nhau:

| Thông báo hoặc triệu chứng | Hướng kiểm tra ban đầu |
|---|---|
| Permission denied / EACCES | UID/GID, mode bits, ACL, SELinux/AppArmor hoặc quyền truy cập thiết bị |
| Operation not permitted / EPERM | Capability, LSM, user namespace, filesystem hoặc thao tác bị policy chặn |
| Read-only file system / EROFS | Mount read-only, root filesystem read-only hoặc filesystem host ở chế độ chỉ đọc |
| No such file or directory / ENOENT | Sai source/target path, file bị che bởi mount hoặc file chưa được tạo |
| File được tạo nhưng owner là root | Process chạy bằng UID 0 hoặc volume được khởi tạo với ownership khác mong muốn |
| Đọc được nhưng không ghi được | Quyền write, ACL, read-only mount, quota hoặc policy ghi |
| Chỉ một số thư mục con bị lỗi | Quyền trên thành phần đường dẫn, ACL kế thừa hoặc ownership không đồng nhất |

Ghi lại đầy đủ:

- Lệnh docker run hoặc cấu hình Compose.
- Đường dẫn host và đường dẫn mount trong container.
- Container ID, image digest và trạng thái.
- UID/GID của process thực tế.
- User/group owner dưới dạng số của file host.
- Thông báo lỗi, thời điểm và thao tác gây lỗi.

Không bắt đầu bằng chmod 777 hoặc privileged. Những thay đổi đó có thể che triệu chứng nhưng không xác định được lớp quyền đang gây lỗi.

## 2. UID và GID là danh tính số

Linux lưu owner và group của file dưới dạng số:

- **UID (User ID):** định danh người dùng sở hữu file và tiến trình.
- **GID (Group ID):** định danh nhóm sở hữu file và nhóm mà tiến trình tham gia.

Tên như app, www-data hoặc node chỉ là nhãn được tra cứu qua cơ sở dữ liệu user/group, thường là /etc/passwd và /etc/group. Kernel kiểm tra UID/GID số, không so sánh tên người dùng giữa host và container.

Ví dụ:

~~~text
Host:
  appuser  UID=1001
  appgroup GID=2001

Container:
  app       UID=10001
  app       GID=10001
~~~

Hai tài khoản có tên gần giống nhau nhưng UID/GID khác nhau vẫn là hai danh tính khác nhau đối với kiểm tra permission. Ngược lại, hai tài khoản có tên khác nhau nhưng cùng UID có thể được kernel xem là cùng user identity trong các phép kiểm tra DAC.

Đây là lý do một thư mục trên host thuộc UID 1001 có thể không ghi được bởi process chạy UID 10001 trong container, dù trong container process hiển thị tên app.

## 3. Container user không tự động khớp với host user

Dockerfile có thể đặt user:

~~~dockerfile
RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 --create-home app
USER 10001:10001
~~~

Hoặc image có thể chạy dưới user được chỉ định khi tạo container:

~~~bash
docker run --user 10001:10001 example/api:1.0
~~~

Khi bind mount một thư mục host, owner/group trên host vẫn được giữ nguyên về mặt metadata. Docker không tự đổi owner để khớp với username trong container.

Kiểm tra user trong image:

~~~bash
docker image inspect --format '{{.Config.User}}' example/api:1.0
~~~

Kiểm tra user của container:

~~~bash
docker inspect --format '{{.Config.User}}' api
docker exec api id
~~~

Nếu process chính không phản ánh đúng user mà lệnh exec đang dùng, kiểm tra process:

~~~bash
docker top api
~~~

Lệnh docker exec mặc định tạo process theo user được cấu hình của container, trừ khi chỉ định --user. Một số image có entrypoint khởi đầu bằng root rồi tự drop privilege; khi đó cần xác minh UID/GID của process ứng dụng sau khi khởi tạo.

## 4. Kiểm tra UID/GID và quyền trên host

Trên Linux host, xem owner/group dưới dạng số:

~~~bash
ls -ln /srv/app/data
stat -c 'uid=%u gid=%g mode=%a path=%n' /srv/app/data
~~~

Xem danh tính của user hiện tại:

~~~bash
id
id appuser
getent passwd appuser
getent group appgroup
~~~

Trong container:

~~~bash
docker exec api id
docker exec api sh -c 'stat -c "uid=%u gid=%g mode=%a path=%n" /data'
~~~

So sánh số UID/GID giữa hai phía. Không chỉ so sánh tên hiển thị bằng ls -l vì tên user/group trong container có thể khác hoặc không tồn tại.

Nếu image không có shell hoặc stat, dùng công cụ debug phù hợp hoặc xem metadata từ host. Không cần cài package vào image production chỉ để chẩn đoán một lần.

## 5. Quyền Unix: owner, group và other

Mode bits của file/thư mục gồm ba nhóm quyền:

- **Owner:** quyền của UID sở hữu.
- **Group:** quyền của các tiến trình thuộc GID hoặc supplementary group phù hợp.
- **Other:** quyền của mọi danh tính còn lại.

Ba quyền cơ bản:

- **r:** đọc nội dung file; với thư mục, liệt kê tên entry.
- **w:** sửa nội dung file; với thư mục, tạo/xóa/đổi tên entry khi các điều kiện khác cho phép.
- **x:** thực thi file; với thư mục, traverse/search để truy cập entry bên trong.

Ví dụ:

~~~text
drwxrwx---  app  data  /srv/app/data
      770
~~~

UID owner có rwx; group có rwx; other không có quyền. Một process có GID hoặc supplementary group là data có thể truy cập theo quyền group.

Đối với thư mục, quyền x rất quan trọng. Process có thể biết tên file nhưng không traverse được thư mục cha nếu thiếu execute permission. Để tạo hoặc xóa file trong thư mục, thông thường cần cả write và execute trên thư mục.

Kiểm tra cả đường dẫn:

~~~bash
namei -l /srv/app/data/report.db
~~~

Một thư mục con có quyền phù hợp vẫn không truy cập được nếu một thư mục cha thiếu x cho process.

## 6. Supplementary groups và quyền group

Một process có primary GID và có thể có nhiều supplementary groups. Nếu volume thuộc group 2001, process có thể được cấp thêm group đó mà không cần đổi UID:

~~~bash
docker run --rm \
  --user 10001:10001 \
  --group-add 2001 \
  --mount type=bind,source=/srv/app/data,target=/data \
  example/api:1.0
~~~

Trong Compose:

~~~yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    group_add:
      - "2001"
    volumes:
      - /srv/app/data:/data
~~~

Xác minh group thực tế:

~~~bash
docker exec api id
~~~

Group bổ sung chỉ giúp khi file hoặc thư mục có group phù hợp và group mode cho phép thao tác. Nếu group owner của volume khác 2001, việc thêm group này không giải quyết được.

Không thêm một danh sách group lớn tùy tiện. Chỉ cấp group cần cho dữ liệu mà ứng dụng phải truy cập.

## 7. Bind mount và named volume khác nhau ở đâu?

### Bind mount

Bind mount ánh xạ một đường dẫn cụ thể trên host vào container:

~~~bash
docker run --mount \
  type=bind,source=/srv/app/data,target=/data \
  example/api:1.0
~~~

Quyền owner, group, mode và ACL của source path trên host trực tiếp ảnh hưởng process trong container. Sửa quyền thường cần thực hiện trên source path hoặc điều chỉnh UID/GID/group của process.

### Named volume

Named volume do Docker quản lý:

~~~bash
docker volume create app-data
docker run -d --name api \
  --mount source=app-data,target=/data \
  example/api:1.0
~~~

Kiểm tra metadata volume:

~~~bash
docker volume inspect app-data
~~~

Named volume local vẫn được lưu trên filesystem của host, nhưng Docker quản lý vòng đời và vị trí mount. Volume driver bên ngoài có thể có quy tắc ownership/permission riêng.

Không mặc định named volume luôn thuộc root hoặc bind mount luôn thuộc user host. Kiểm tra owner/group thực tế và cách volume được khởi tạo.

## 8. Mount che nội dung và ownership được tạo trong image

Dockerfile có thể tạo thư mục dữ liệu với owner đúng:

~~~dockerfile
RUN install -d -o 10001 -g 10001 -m 0750 /var/lib/app
USER 10001:10001
~~~

Nhưng khi mount một volume vào /var/lib/app, nội dung tại đường dẫn mount sẽ che nội dung ở image layer. Quyền truy cập lúc runtime phụ thuộc vào filesystem được mount, không chỉ metadata của thư mục trong image.

Điều này thường gây nhầm lẫn: image inspect cho thấy thư mục thuộc UID 10001, nhưng bind mount vào đó lại là thư mục host thuộc UID 1000 và mode 0750. Process UID 10001 có thể không ghi được.

Với named volume mới, Docker thường khởi tạo volume bằng cách copy dữ liệu sẵn có từ thư mục trong image vào volume, giữ metadata phù hợp, trừ khi dùng tùy chọn không copy. Hành vi khởi tạo này không áp dụng giống nhau cho bind mount hoặc volume đã có dữ liệu.

Không coi Dockerfile chown là giải pháp đủ cho mọi loại mount. Phải kiểm tra filesystem thực tế sau khi container được tạo.

## 9. Thiết kế ownership trong Dockerfile

Nên tạo user và thư mục dữ liệu với UID/GID rõ ràng:

~~~dockerfile
FROM alpine:3.20

RUN addgroup -g 10001 app \
    && adduser -D -H -u 10001 -G app app \
    && install -d -o 10001 -g 10001 -m 0750 /var/lib/app

WORKDIR /app
COPY --chown=10001:10001 . /app
USER 10001:10001

CMD ["./server"]
~~~

COPY --chown đặt ownership cho file được copy vào image. USER xác định user mặc định của process. Hai thiết lập này giúp filesystem bên trong image nhất quán, nhưng không thay quyền của bind mount host.

Tránh chạy toàn bộ ứng dụng bằng root chỉ để có thể ghi volume. Nếu chỉ một tác vụ khởi tạo cần quyền cao, tách bước init có phạm vi hẹp rồi chạy process chính bằng user không đặc quyền.

## 10. Chọn cách khớp UID/GID

Có nhiều chiến lược, tùy cách tổ chức host và workload:

| Cách làm | Khi phù hợp | Điểm cần lưu ý |
|---|---|---|
| Chạy container bằng UID/GID host | Workload cá nhân hoặc host Linux kiểm soát được user | UID/GID có thể khác giữa các máy |
| Chuẩn hóa UID/GID ứng dụng | Hệ thống triển khai có quy ước user cố định | Cần chuẩn hóa owner của volume |
| Dùng supplementary group | Cần chia sẻ dữ liệu qua group | Phải quản lý group ID và quyền group |
| Named volume được khởi tạo có chủ đích | Docker quản lý dữ liệu và lifecycle | Cần kiểm tra ownership lúc tạo volume |
| User namespace remapping/rootless | Cần giảm quyền host của root trong container | UID/GID được ánh xạ, có thể cần điều chỉnh ownership |

### Chạy bằng UID/GID của user hiện tại

Trên Linux shell:

~~~bash
docker run --rm \
  --user "$(id -u):$(id -g)" \
  --mount type=bind,source="$PWD/data",target=/data \
  example/tool:1.0
~~~

Cách này hữu ích khi container cần thao tác file trong workspace của user đang chạy lệnh. Process trong container có UID/GID số khớp với user host đó, trong môi trường không có user namespace remapping làm thay đổi mapping.

Trên PowerShell hoặc môi trường không có id command, lấy UID/GID từ hệ thống tương ứng và truyền số cụ thể. Không giả định cú pháp POSIX command substitution chạy trên mọi shell.

### Dùng UID/GID cố định

Với service triển khai lặp lại, có thể chuẩn hóa:

~~~bash
install -d -o 10001 -g 10001 -m 0750 /srv/app/data
docker run -d --name api \
  --user 10001:10001 \
  --mount type=bind,source=/srv/app/data,target=/data \
  example/api:1.0
~~~

Chỉ thực hiện chown/chmod trên đường dẫn dữ liệu đã xác định. Không đổi ownership toàn bộ thư mục cha hoặc filesystem nếu không cần.

## 11. Chẩn đoán bằng stat, ls, namei và getfacl

Bộ lệnh hữu ích trên Linux host:

~~~bash
id
ls -ldn /srv /srv/app /srv/app/data
stat -c '%A %a %u:%g %n' /srv/app/data
namei -l /srv/app/data/file.db
getfacl -p /srv/app/data
findmnt -T /srv/app/data
~~~

Ý nghĩa:

- id: UID, primary GID và supplementary groups của user hiện tại.
- ls -ldn: owner/group dạng số và mode của các thư mục.
- stat: metadata chính xác của path.
- namei -l: quyền traverse trên từng thành phần đường dẫn.
- getfacl: ACL mở rộng và default ACL.
- findmnt: filesystem và mount options chứa đường dẫn.

Trong container:

~~~bash
docker exec api sh -c 'id; ls -ldn /data; stat -c "%A %a %u:%g %n" /data'
~~~

Nếu container không có shell hoặc công cụ, chạy container debug với cùng user, cùng mount và cùng security context khi có thể. Việc debug phải tái tạo được chính sách truy cập của workload đang lỗi.

## 12. Sửa quyền bằng chown và chmod có phạm vi

Nếu source path thuộc sai UID/GID và ứng dụng cần sở hữu dữ liệu, có thể đổi owner:

~~~bash
sudo chown -R 10001:10001 /srv/app/data
~~~

Chỉ chạy sau khi xác nhận:

- Đúng source path được mount.
- Dữ liệu thuộc ứng dụng này.
- UID/GID đích là danh tính mong muốn trên host.
- Việc đổi owner không phá vỡ quyền của user/service khác.

Đặt mode thư mục theo nhu cầu:

~~~bash
sudo chmod 0750 /srv/app/data
~~~

Đặt mode file riêng nếu cần:

~~~bash
sudo find /srv/app/data -type d -exec chmod 0750 {} +
sudo find /srv/app/data -type f -exec chmod 0640 {} +
~~~

Không áp một mode duy nhất cho mọi loại file nếu ứng dụng có executable, socket hoặc file cần quyền đặc biệt. Không dùng chmod -R 777 để vượt qua lỗi.

## 13. Dùng setgid directory để chia sẻ group

Khi nhiều container hoặc process cần ghi cùng một thư mục qua group, có thể dùng setgid bit trên thư mục:

~~~bash
sudo chgrp -R appdata /srv/app/shared
sudo chmod 2770 /srv/app/shared
~~~

Thư mục có setgid thường khiến file/subdirectory mới kế thừa group của thư mục cha trên filesystem hỗ trợ. Tuy nhiên, mode tạo file còn phụ thuộc umask và ứng dụng.

Ví dụ process chạy với group appdata:

~~~bash
docker run -d --name writer \
  --user 10001:10001 \
  --group-add 2001 \
  --mount type=bind,source=/srv/app/shared,target=/shared \
  example/writer:1.0
~~~

Trong ví dụ, GID 2001 phải là group appdata trên host và container process phải có group bổ sung tương ứng. Xác minh bằng id và stat sau khi tạo file.

## 14. ACL khi mode bits không đủ linh hoạt

POSIX ACL cho phép cấp quyền cho user/group cụ thể ngoài owner/group/other truyền thống.

Xem ACL:

~~~bash
getfacl -p /srv/app/data
~~~

Cấp quyền đọc/ghi/traverse cho UID 10001:

~~~bash
sudo setfacl -m u:10001:rwx /srv/app/data
~~~

Để các file/thư mục mới bên trong kế thừa ACL mặc định:

~~~bash
sudo setfacl -m d:u:10001:rwx /srv/app/data
~~~

ACL mask có thể giới hạn quyền hiệu lực của các entry named user/group. Nếu getfacl hiển thị dấu cộng hoặc mask thấp hơn quyền entry, cần đọc effective permissions thay vì chỉ nhìn một dòng ACL.

Xóa ACL cụ thể khi không còn cần:

~~~bash
sudo setfacl -x u:10001 /srv/app/data
~~~

ACL hỗ trợ chia sẻ quyền có chọn lọc nhưng cần quản lý và audit. Không thêm ACL rộng trên thư mục cha nếu ứng dụng chỉ cần một thư mục con.

## 15. SELinux có thể chặn dù UID/GID và mode đã đúng

Trên host bật SELinux ở chế độ enforcing, truy cập file còn chịu label và policy. Một bind mount có owner đúng và mode 0770 vẫn có thể bị từ chối nếu container domain không được phép truy cập label của host path.

Kiểm tra trạng thái:

~~~bash
getenforce
ls -Zd /srv/app/data
ps -eZ
~~~

Xem denial nếu hệ thống có audit tools:

~~~bash
sudo ausearch -m AVC -ts recent
~~~

Với Docker trên Linux có SELinux, có thể dùng volume label option:

~~~bash
docker run -d --name api \
  -v /srv/app/data:/data:Z \
  example/api:1.0
~~~

Hai tùy chọn thường gặp:

- **z:** gắn nhãn chia sẻ cho nội dung được nhiều container cùng truy cập.
- **Z:** gắn nhãn riêng cho một container, nhằm cô lập nội dung mount.

Việc relabel có thể thay đổi SELinux label trên source path host. Không dùng Z cho thư mục cần được nhiều container hoặc service host cùng truy cập nếu policy yêu cầu label dùng chung. Chọn z hay Z dựa trên mô hình chia sẻ dữ liệu.

Không tắt SELinux hoặc chuyển sang permissive như cách sửa lâu dài. Kiểm tra AVC denial, xác nhận đúng path và chọn label/policy phù hợp. Một số filesystem từ xa không hỗ trợ relabel theo cách Docker mong đợi.

## 16. AppArmor và các chính sách truy cập khác

AppArmor áp dụng policy theo profile của process. Dù mode bits và UID/GID cho phép, profile vẫn có thể chặn thao tác trên một path hoặc loại tài nguyên.

Kiểm tra profile:

~~~bash
docker inspect --format '{{json .HostConfig.SecurityOpt}}' api
~~~

Trên host Ubuntu/Debian có AppArmor:

~~~bash
sudo aa-status
sudo journalctl -k --since "10 minutes ago"
~~~

Tìm log denial liên quan profile và path. Không chuyển profile sang unconfined chỉ để bỏ qua lỗi. Nếu cần ngoại lệ, giới hạn vào đúng đường dẫn và thao tác.

Ngoài AppArmor/SELinux, còn có thể có:

- Seccomp chặn system call cần thiết.
- Device cgroup hạn chế thiết bị.
- Mount read-only.
- Filesystem export option hoặc policy của storage server.
- Chính sách bảo mật của nền tảng orchestration.

Phải phân biệt lỗi filesystem DAC với lỗi policy kernel/host.

## 17. User namespace remapping thay đổi UID/GID nhìn từ host

Với user namespace, UID/GID bên trong container có thể được ánh xạ sang dải ID khác trên host. Root trong container vì vậy không nhất thiết là UID 0 trên host.

Ví dụ minh họa:

~~~text
Container UID range: 0-65535
Host mapped range:   231072-296607

Container UID 0     -> Host UID 231072
Container UID 10001 -> Host UID 241073
~~~

Các giá trị trên chỉ minh họa phép ánh xạ tuyến tính; mapping thực tế phụ thuộc cấu hình daemon và subordinate ID của host.

Kiểm tra mapping của process container trên Linux:

~~~bash
cat /proc/CONTAINER_PID/uid_map
cat /proc/CONTAINER_PID/gid_map
~~~

Thay CONTAINER_PID bằng PID của process container trên host. Có thể xem cấu hình Docker:

~~~bash
docker info
~~~

Tìm thông tin user namespace remapping hoặc rootless mode trong cấu hình daemon và trạng thái runtime. Không giả định chown từ container root sẽ tạo owner là root host khi user namespace remapping đang bật.

## 18. Rootless Docker và quyền volume

Rootless Docker chạy daemon và container trong user namespace không đặc quyền của user host. Điều này giảm quyền quản trị trực tiếp của daemon trên host, nhưng ảnh hưởng tới cách UID/GID được ánh xạ và truy cập filesystem.

Các điểm cần kiểm tra:

- User host đang chạy rootless daemon.
- Dải subordinate UID/GID được cấp.
- Bind mount source có cho phép user host truy cập không.
- Process UID/GID trong container được ánh xạ ra sao.
- Volume driver có hỗ trợ rootless mode không.
- File được tạo có owner nào khi nhìn từ host.

Nếu một container rootless không ghi được bind mount, hãy kiểm tra quyền của user host chạy daemon trước, sau đó mới xét UID/GID bên trong container. Chạy container với UID 0 không tự cấp quyền root trên host.

Không chuyển sang rootful daemon chỉ để tránh sửa ownership. Cần đánh giá yêu cầu và rủi ro trước khi thay đổi mô hình runtime.

## 19. NFS root_squash và UID/GID trên storage server

Với NFS, server thường kiểm tra UID/GID số do client gửi. Tùy export, **root_squash** ánh xạ request từ UID 0 của client thành anonymous UID/GID trên server. Vì vậy, root trong container hoặc host có thể không chown được file trên NFS.

Kiểm tra mount và export policy:

~~~bash
findmnt -T /mnt/nfs/app
nfsstat -m
~~~

Trên máy chủ NFS, quản trị viên cần kiểm tra export options và owner/group thực tế của thư mục export.

Hướng xử lý thường an toàn hơn:

- Tạo UID/GID ứng dụng thống nhất giữa client và NFS server.
- Cấp group hoặc ACL trên server cho workload.
- Chạy container bằng UID/GID phù hợp.
- Để quản trị viên storage thay đổi ownership tại server nếu cần.

Không tắt root_squash bằng no_root_squash chỉ để một container chown được dữ liệu. Điều đó có thể trao quyền root client rộng lên filesystem export và ảnh hưởng các client khác.

## 20. CIFS/SMB và filesystem từ xa

Với CIFS/SMB, UID/GID và mode nhìn thấy ở Linux có thể được tổng hợp từ mount options như uid, gid, file_mode, dir_mode hoặc ACL do server quản lý.

Kiểm tra:

~~~bash
findmnt -T /mnt/share
mount | grep cifs
~~~

Một số mount có thể trình bày mọi file với cùng UID/GID hoặc mode tổng hợp. Khi đó chown bên trong container có thể không có tác dụng hoặc bị server từ chối.

Quyền cuối cùng có thể phụ thuộc tài khoản SMB, share permission và NTFS/ACL trên máy chủ. Sửa ở đúng lớp server hoặc mount configuration; không cố khắc phục bằng chmod/chown lặp đi lặp lại trong container.

## 21. Docker Desktop, Windows và macOS

Trên Docker Desktop, Docker Engine thường chạy trong Linux VM hoặc môi trường Linux được quản lý. Bind mount từ Windows/macOS đi qua lớp chia sẻ file giữa host và Linux environment.

Vì vậy:

- UID/GID trong container có thể không ánh xạ trực tiếp như Linux native.
- chmod/chown có thể bị giới hạn hoặc mô phỏng theo cơ chế file sharing.
- Hiệu năng và semantics permission có thể khác giữa thư mục Windows host, macOS host và filesystem Linux trong WSL2.
- Đường dẫn source phải nằm trong vùng được Docker Desktop chia sẻ.

Trên Windows với WSL2, thao tác file trong filesystem Linux của distribution thường có semantics Linux đầy đủ hơn so với thao tác trên đường dẫn mount từ Windows, tùy cấu hình metadata của DrvFS.

Kiểm tra:

- Source path có được chia sẻ với Docker Desktop không.
- Docker context đang trỏ tới Docker Desktop hay daemon khác.
- File nằm trong filesystem Linux của WSL hay Windows-mounted path.
- Cấu hình WSL metadata và ACL của Windows.
- Container có đang chạy dưới user phù hợp không.

Không áp dụng máy móc lệnh chown của Linux native lên volume được chia sẻ từ Windows/macOS. Xác định filesystem backing và cơ chế file sharing trước khi thay đổi.

## 22. Mount read-only và root filesystem read-only

Lỗi ghi có thể do mount được khai báo read-only:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/app/config,target=/config,readonly \
  example/api:1.0
~~~

Trong trường hợp này, kể cả UID/GID và mode bits cho phép ghi, container vẫn không thể ghi qua mount đó.

Kiểm tra:

~~~bash
docker inspect --format '{{json .Mounts}}' api
~~~

Đồng thời kiểm tra root filesystem:

~~~bash
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' api
~~~

Nếu ứng dụng cần ghi dữ liệu, mount một thư mục hoặc volume riêng với quyền ghi cần thiết. Giữ config, binary và phần còn lại của root filesystem ở chế độ read-only khi phù hợp.

## 23. Khởi tạo quyền cho named volume

Có thể tạo ownership mong muốn ngay trong image:

~~~dockerfile
FROM alpine:3.20

RUN addgroup -g 10001 app \
    && adduser -D -H -u 10001 -G app app \
    && install -d -o 10001 -g 10001 -m 0750 /var/lib/app

VOLUME ["/var/lib/app"]
USER 10001:10001
~~~

Khi Docker tạo named volume mới tại đường dẫn có dữ liệu trong image, Docker thường copy dữ liệu ban đầu vào volume và giữ metadata. Khi volume đã tồn tại, dữ liệu/ownership cũ tiếp tục được sử dụng; thay đổi Dockerfile không tự sửa volume hiện có.

Nếu cần bỏ bước copy dữ liệu ban đầu, Docker hỗ trợ volume-nocopy trong các cú pháp mount phù hợp. Khi dùng tùy chọn này, phải tự chuẩn bị nội dung và ownership.

Kiểm tra volume:

~~~bash
docker volume inspect app-data
docker run --rm --mount source=app-data,target=/data alpine:3.20 \
  stat -c '%u:%g %a %n' /data
~~~

Lệnh kiểm tra dùng image Alpine có stat và chỉ đọc metadata. Với volume quan trọng, không mount vào container tùy tiện nếu chưa hiểu ứng dụng có thể sửa dữ liệu khi khởi động.

## 24. Quy trình khoanh vùng lỗi volume từng bước

Thực hiện theo thứ tự:

1. Xác nhận lỗi xảy ra khi đọc, ghi, tạo file, xóa file hay traverse thư mục.
2. Xác định mount type: bind, named volume, tmpfs hay volume driver.
3. Dùng docker inspect xem source, destination và read/write mode.
4. Xác định UID/GID thực tế của process ứng dụng.
5. Xem owner/group/mode dạng số của path trên host.
6. Kiểm tra mọi thành phần đường dẫn bằng namei.
7. Kiểm tra ACL bằng getfacl.
8. Kiểm tra SELinux/AppArmor và log denial.
9. Kiểm tra user namespace mapping, rootless mode hoặc storage server policy.
10. Kiểm tra mount read-only và filesystem state.
11. Thay đổi đúng một lớp quyền cần thiết.
12. Thử lại thao tác bằng đúng user, mount và security context của ứng dụng.

Không dùng một container debug chạy root với quyền rộng rồi kết luận ứng dụng sẽ truy cập được. Bài kiểm tra phải dùng UID/GID và policy tương đương process thật.

## 25. Ví dụ: bind mount không ghi được vì UID khác nhau

Giả sử host có thư mục:

~~~bash
sudo install -d -o 1000 -g 1000 -m 0750 /srv/api/data
~~~

Container chạy UID/GID 10001:

~~~bash
docker run --rm \
  --user 10001:10001 \
  --mount type=bind,source=/srv/api/data,target=/data \
  alpine:3.20 \
  sh -c 'touch /data/test.txt'
~~~

Process không phải owner, không thuộc group 1000 và other không có quyền ghi. Kết quả có thể là Permission denied.

Nếu ứng dụng có thể chạy bằng UID/GID 1000, chọn:

~~~bash
docker run --rm \
  --user 1000:1000 \
  --mount type=bind,source=/srv/api/data,target=/data \
  alpine:3.20 \
  sh -c 'touch /data/test.txt'
~~~

Hoặc giữ UID 10001 và cấp group/ACL phù hợp. Ví dụ đổi owner nếu dữ liệu thuộc riêng ứng dụng:

~~~bash
sudo chown 10001:10001 /srv/api/data
sudo chmod 0750 /srv/api/data
~~~

Chọn phương án theo mô hình sở hữu dữ liệu và các process khác đang dùng thư mục.

## 26. Ví dụ: supplementary group cho thư mục dùng chung

Giả sử thư mục host thuộc group GID 2001 và mode 2770:

~~~bash
sudo chgrp -R 2001 /srv/shared
sudo chmod 2770 /srv/shared
~~~

Chạy container bằng UID 10001 và thêm GID 2001:

~~~bash
docker run --rm \
  --user 10001:10001 \
  --group-add 2001 \
  --mount type=bind,source=/srv/shared,target=/shared \
  alpine:3.20 \
  sh -c 'id; touch /shared/from-container.txt'
~~~

Kiểm tra file trên host:

~~~bash
stat -c '%u:%g %a %n' /srv/shared/from-container.txt
~~~

File mới thường kế thừa group của thư mục setgid nếu filesystem hỗ trợ. Mode cuối cùng còn phụ thuộc umask và ứng dụng tạo file.

## 27. Ví dụ: quyền đúng nhưng SELinux từ chối

Triệu chứng:

- UID/GID của container khớp owner host.
- Mode bits cho phép ghi.
- Process vẫn nhận Permission denied.
- Host bật SELinux enforcing và có AVC denial tương ứng.

Thử xác minh bằng cách kiểm tra label:

~~~bash
getenforce
ls -Zd /srv/api/data
sudo ausearch -m AVC -ts recent
~~~

Nếu đây là thư mục chỉ dành riêng cho container, có thể cấu hình bind mount với private label:

~~~bash
docker run -d --name api \
  -v /srv/api/data:/data:Z \
  example/api:1.0
~~~

Nếu nhiều container cần chia sẻ cùng dữ liệu, đánh giá shared label phù hợp thay vì dùng private label cho từng container. Sau khi đổi label, xác minh cả truy cập của container lẫn các service host khác cần dùng thư mục.

## 28. Ví dụ: root trong container không chown được NFS volume

Một container chạy UID 0 nhưng lệnh chown trên NFS trả Operation not permitted. Nguyên nhân có thể là root_squash trên NFS server, không phải Docker thiếu privileged.

Quy trình:

1. Xác nhận mount là NFS bằng findmnt.
2. Kiểm tra export options trên NFS server.
3. Xác nhận UID/GID và ownership trên server.
4. Tạo user/group thống nhất hoặc ACL trên server.
5. Chạy container với UID/GID được cấp.
6. Thử đọc/ghi trên thư mục dữ liệu thử nghiệm.

Không bật no_root_squash như giải pháp mặc định. Nếu thay đổi export policy, cần đánh giá toàn bộ client có quyền truy cập export.

## 29. Những cách sửa quyền cần tránh

- chmod -R 777 trên thư mục dữ liệu hoặc filesystem host.
- Chạy ứng dụng bằng root chỉ để vượt qua permission.
- Bật privileged để xử lý lỗi ghi volume.
- Tắt SELinux/AppArmor hoặc dùng unconfined làm cấu hình lâu dài.
- Tắt root_squash trên NFS mà không đánh giá ảnh hưởng.
- Chown -R toàn bộ thư mục cha hoặc volume chứa dữ liệu của nhiều service.
- Sửa trực tiếp đường dẫn nội bộ trong Docker data root khi volume do Docker quản lý.
- Giả định container UID 0 luôn là root host.
- Giả định username giống nhau đồng nghĩa UID/GID giống nhau.
- Cấp supplementary groups rộng hơn nhu cầu.

Các thao tác trên có thể mở rộng quyền ngoài phạm vi ứng dụng, phá ownership của workload khác hoặc làm suy yếu ranh giới bảo mật.

## 30. Ghi nhận và xác minh thay đổi

Sau khi sửa, lưu lại:

- Source path và mount target.
- Mount type và read/write mode.
- UID/GID process.
- UID/GID owner cùng mode của thư mục/file.
- ACL hoặc SELinux label đã thay đổi.
- User namespace/rootless mapping nếu có.
- Lệnh hoặc cấu hình triển khai mới.
- Kết quả thử đọc, ghi, tạo, đổi tên và xóa file bằng đúng process user.

Kiểm tra sau triển khai:

~~~bash
docker inspect --format '{{json .Mounts}}' api
docker exec api id
docker exec api sh -c 'stat -c "%u:%g %a %n" /data; touch /data/permission-check'
~~~

Sau khi kiểm tra, xóa file thử nếu không cần giữ. Với dữ liệu production, thử trên thư mục kiểm tra riêng hoặc thao tác không phá hủy trước.

## 31. Checklist xử lý lỗi quyền volume

Trước khi đóng sự cố, xác nhận:

- Đã xác định chính xác thao tác và path gây lỗi.
- Đã phân biệt bind mount, named volume, tmpfs và volume driver.
- Đã xác minh mount source/target và chế độ read-only/read-write.
- Đã kiểm tra UID/GID số của process, owner và group trên host.
- Đã kiểm tra primary và supplementary groups.
- Đã kiểm tra mode bits trên mọi thành phần đường dẫn.
- Đã đọc ACL và ACL mask nếu filesystem hỗ trợ.
- Đã kiểm tra SELinux/AppArmor denial khi host bật policy.
- Đã xác minh user namespace mapping hoặc rootless mode.
- Đã kiểm tra NFS/CIFS/server-side permission nếu dùng storage từ xa.
- Đã xác định ownership của named volume và trạng thái khởi tạo.
- Đã sửa đúng phạm vi, không mở quyền rộng không cần thiết.
- Đã kiểm thử bằng đúng UID/GID và security context của ứng dụng.
- Đã xác nhận ứng dụng đọc/ghi được và workload khác không bị ảnh hưởng.
- Đã ghi lại thay đổi và cách rollback.

## Kết luận

Lỗi quyền volume thường xuất phát từ việc UID/GID số của process trong container không khớp với owner/group của dữ liệu trên host, nhưng mode bits chỉ là một lớp trong quyết định truy cập. Bind mount kế thừa quyền của source path; named volume có lifecycle và cơ chế khởi tạo riêng; user namespace/rootless có thể ánh xạ ID sang dải khác; ACL, SELinux, AppArmor, NFS root_squash, CIFS và mount read-only cũng có thể từ chối thao tác. Quy trình đáng tin cậy là kiểm tra đúng mount, danh tính process, owner/group, đường dẫn, ACL và policy host, rồi cấp đúng UID/GID hoặc quyền cần thiết trong phạm vi nhỏ nhất.
