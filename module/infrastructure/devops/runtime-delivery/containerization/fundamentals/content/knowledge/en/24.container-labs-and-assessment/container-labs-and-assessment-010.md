# Lab giảm quyền runtime và kiểm chứng đường dẫn chỉ đọc hoặc được phép ghi

Container nên chạy với quyền tối thiểu cần thiết cho ứng dụng. Nếu tiến trình chạy bằng root, có nhiều Linux capabilities hoặc có thể ghi tùy ý lên root filesystem, một lỗi trong ứng dụng có thể tạo ra tác động lớn hơn mức cần thiết. Docker cung cấp các tùy chọn runtime để giảm quyền, giới hạn tài nguyên và kiểm soát những đường dẫn có thể ghi.

Lab này tạo một container Linux chạy bằng UID/GID không đặc quyền, bật read-only root filesystem, loại bỏ Linux capabilities, bật no-new-privileges và đặt giới hạn process, CPU, memory. Người học sẽ kiểm chứng root filesystem không ghi được, tmpfs và named volume ghi được theo cấu hình, rồi xóa container và tạo lại để quan sát vòng đời dữ liệu. Một phần mở rộng dùng bind mount chỉ đọc để kiểm tra quyền truy cập theo từng mount.

Nội dung thuộc chương **Bài thực hành tổng hợp và đánh giá năng lực nền tảng** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý network, storage, tài nguyên, bảo mật và vòng đời triển khai.

## 1. Mục tiêu và kết quả cần đạt

Sau lab, người học có thể:

- Chạy container bằng UID/GID không đặc quyền.
- Phân biệt user bên trong container với user trên host.
- Bật read-only root filesystem bằng tùy chọn runtime.
- Chỉ định các vị trí ghi được bằng tmpfs và named volume.
- Gắn bind mount ở chế độ chỉ đọc.
- Loại bỏ capabilities không cần thiết và bật no-new-privileges.
- Giới hạn số process, CPU và memory.
- Dùng docker inspect để kiểm chứng cấu hình bảo mật thực tế.
- Dùng phép thử ghi thành công/thất bại để xác nhận policy của filesystem.
- Phân biệt dữ liệu tạm thời trong tmpfs với dữ liệu cần giữ trong volume.

Kết quả mong đợi:

| Đối tượng kiểm tra | Cấu hình | Kết quả mong đợi |
|---|---|---|
| Process chính | UID/GID 10001:10001 | Không chạy bằng root |
| Root filesystem | Read-only | Không ghi được vào /etc hoặc /usr |
| /tmp | tmpfs read-write | Ghi được; dữ liệu mất khi container bị xóa |
| /data | Named volume read-write | Ghi được; dữ liệu còn nếu volume được giữ và gắn lại |
| /config | Bind mount read-only (phần mở rộng) | Đọc được, không ghi được |
| Linux capabilities | Drop ALL | Process không nhận capabilities bị loại bỏ |
| Privilege escalation | no-new-privileges | Không tăng quyền qua setuid/file capabilities |
| Process/CPU/memory | Có giới hạn | Runtime áp dụng giới hạn đã cấu hình |

## 2. Kiến thức nền về giảm quyền runtime

Container không phải ranh giới bảo mật tuyệt đối. Container chia sẻ kernel host trong trường hợp Linux container, vì vậy quyền mà process nhận được và cấu hình runtime có ảnh hưởng trực tiếp đến mức độ tác động nếu ứng dụng bị khai thác.

Một cấu hình hardening thường kết hợp:

- Chạy bằng user không đặc quyền.
- Read-only root filesystem.
- Chỉ cấp writable mount tại những đường dẫn ứng dụng cần.
- Drop capabilities, sau đó chỉ thêm capability thực sự cần thiết.
- Bật no-new-privileges.
- Dùng seccomp và AppArmor/SELinux theo policy của host.
- Giới hạn CPU, memory, process và các tài nguyên liên quan.
- Không dùng privileged mode, host PID namespace hoặc Docker socket nếu workload không có yêu cầu rõ ràng.

Không có một flag đơn lẻ thay thế được việc thiết kế quyền của ứng dụng. Cần kiểm thử workload thực tế để biết nó cần ghi file nào, cần capability nào và có thể chạy bằng UID/GID nào.

### 2.1. User bên trong container

Docker có thể đặt user mặc định cho process bằng tùy chọn --user hoặc chỉ thị USER trong image. Ví dụ:

~~~dockerfile
USER 10001:10001
~~~

Khi runtime tạo container, process chính sẽ chạy bằng UID 10001 và GID 10001 bên trong user namespace của container. UID/GID này không nhất thiết tương ứng trực tiếp với cùng số trên host nếu Docker dùng user namespace remapping hoặc rootless mode.

Chạy process không phải root giúp hạn chế quyền truy cập file và thao tác đặc quyền. Tuy nhiên, UID không đặc quyền vẫn có thể gây hại trong phạm vi file, network và dịch vụ mà nó được cấp quyền.

### 2.2. Read-only root filesystem

Tùy chọn --read-only gắn root filesystem của container ở chế độ chỉ đọc. Process không thể sửa các file nằm trong image layer hoặc tạo file mới ở các thư mục rootfs thông thường.

Read-only root filesystem không tự làm mọi mount đều chỉ đọc. Một volume hoặc tmpfs được khai báo read-write vẫn có thể ghi được. Đây là cách chủ động giới hạn các vị trí ghi thay vì cho ứng dụng ghi trên toàn bộ root filesystem.

### 2.3. Tmpfs và named volume

Tmpfs là filesystem tạm thời thường được lưu trong memory của host/kernel. Dữ liệu trong tmpfs không được giữ như dữ liệu volume sau khi container bị xóa. Nó phù hợp với file tạm, socket hoặc dữ liệu runtime ngắn hạn.

Named volume có vòng đời độc lập với container. Nếu container bị xóa nhưng volume còn tồn tại, dữ liệu trong volume có thể được gắn lại vào container mới. Volume cần được quản lý quyền truy cập, backup, retention và cleanup riêng.

### 2.4. Bind mount chỉ đọc

Bind mount đưa một đường dẫn trên host vào container. Có thể gắn ở chế độ read-only để ứng dụng chỉ đọc cấu hình hoặc dữ liệu. Dù root filesystem container ở chế độ read-write, một mount riêng được khai báo readonly vẫn không cho process ghi qua mount đó.

### 2.5. Linux capabilities

Linux capabilities chia một số quyền đặc biệt của root thành các quyền nhỏ hơn. Ví dụ, CAP_NET_BIND_SERVICE cho phép bind port đặc quyền; CAP_CHOWN cho phép thay đổi ownership; CAP_SYS_ADMIN bao gồm nhiều thao tác quản trị rộng.

Container mặc định thường nhận một tập capabilities giới hạn tùy cấu hình runtime. Với workload không cần quyền đặc biệt, có thể drop tất cả bằng --cap-drop ALL. Nếu ứng dụng cần một capability cụ thể, chỉ thêm capability đó sau khi xác định lý do và đánh giá rủi ro.

### 2.6. no-new-privileges

Tùy chọn security-opt no-new-privileges:true ngăn process tăng quyền thông qua cơ chế như setuid executable hoặc file capabilities khi thực thi chương trình mới. Nó bổ sung cho việc chạy non-root và drop capabilities.

Tùy chọn này không thay thế user không đặc quyền, filesystem policy hoặc seccomp. Nó cũng không làm một process đang có quyền cao tự động mất các quyền hiện tại.

## 3. Chuẩn bị môi trường

Lab giả định:

- Docker Engine chạy Linux container.
- Docker CLI có quyền kết nối tới daemon.
- Có thể pull BusyBox image từ registry.
- Có thể tạo container, named volume và tmpfs mount.
- Shell điều khiển là Bash hoặc shell POSIX tương đương.

Các lệnh dưới đây dùng cú pháp Bash/Linux. Trên PowerShell hoặc Docker Desktop, cần điều chỉnh cú pháp đường dẫn và xác định nơi Docker daemon lưu bind mount. Không chạy các lệnh cleanup trên workload không thuộc lab.

### 3.1. Kiểm tra Docker daemon

~~~bash
docker version
docker info --format 'name={{.Name}} os={{.OSType}} arch={{.Architecture}}'
docker context show
~~~

Ghi lại Docker Engine version, OS, architecture và Docker context. Nếu CLI kết nối tới remote daemon, volume và bind mount được xử lý ở host của daemon, không nhất thiết là máy đang mở terminal.

### 3.2. Pull image thử nghiệm

BusyBox có shell và các tiện ích cơ bản để thực hiện phép thử:

~~~bash
docker pull busybox:1.36
~~~

Tag chỉ dùng để lấy image và tra cứu digest. Những lần tạo container trong lab phải dùng image reference theo digest để tránh tag thay đổi giữa các bước.

### 3.3. Lấy digest đầy đủ

~~~bash
docker image inspect --format '{{json .RepoDigests}}' busybox:1.36
~~~

Chọn repository digest đầy đủ do Docker/registry trả về, ví dụ dạng:

~~~text
busybox@sha256:FULL_DIGEST
~~~

FULL_DIGEST là placeholder; thay bằng giá trị thực tế. Không tự tạo digest hoặc chỉ dùng chuỗi tag. Nếu RepoDigests rỗng, truy vấn registry bằng công cụ OCI phù hợp hoặc nhận digest từ pipeline phát hành.

Gán reference:

~~~bash
IMAGE_REF='busybox@sha256:FULL_DIGEST'
docker pull "$IMAGE_REF"
docker image inspect --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}} repo_digests={{json .RepoDigests}}' "$IMAGE_REF"
~~~

Ghi image ID và platform. Nếu digest là OCI image index đa nền tảng, dùng cùng daemon và platform trong suốt lab để so sánh image ID.

### 3.4. Kiểm tra image mặc định chạy bằng user nào

~~~bash
docker run --rm "$IMAGE_REF" id
~~~

BusyBox image thường chạy mặc định bằng root nếu không có cấu hình USER khác. Kiểm tra output thực tế thay vì giả định. Kết quả này làm baseline để so sánh với container được harden.

## 4. Chuẩn bị named volume có quyền ghi phù hợp

Container runtime sẽ chạy bằng UID/GID 10001:10001. Named volume cần có ownership hoặc permission cho user này ghi dữ liệu.

### 4.1. Chọn tên volume riêng cho lab

Kiểm tra volume có tồn tại:

~~~bash
docker volume inspect runtime-lab-data
~~~

Nếu volume đã tồn tại, không thay đổi ownership hoặc xóa dữ liệu của nó. Hãy chọn một tên riêng khác cho lần thực hành, ví dụ runtime-lab-data-01, rồi dùng thống nhất tên đó trong các lệnh sau.

Nếu chưa tồn tại:

~~~bash
docker volume create runtime-lab-data
docker volume inspect runtime-lab-data
~~~

### 4.2. Khởi tạo ownership cho volume

Volume mới có thể được tạo với ownership root. Dùng một container helper tạm thời để chuẩn bị thư mục:

~~~bash
docker run --rm \
  --user 0:0 \
  --mount type=volume,source=runtime-lab-data,target=/data \
  "$IMAGE_REF" \
  sh -c 'chown 10001:10001 /data && chmod 0750 /data'
~~~

Đây là bước setup có chủ đích chạy helper bằng root để đặt ownership ban đầu. Container ứng dụng trong phần tiếp theo vẫn chạy bằng UID/GID không đặc quyền. Nếu host dùng rootless Docker hoặc user namespace remapping, phép chown có thể chịu ảnh hưởng mapping UID/GID; điều chỉnh ownership theo cơ chế của môi trường và xác minh bằng phép thử ghi thực tế.

Không chạy lệnh này trên volume có dữ liệu hiện hữu nếu chưa hiểu ownership và chính sách dữ liệu của volume.

## 5. Tạo container với quyền tối thiểu

Tạo container có root filesystem chỉ đọc, user không đặc quyền và các vị trí ghi được khai báo rõ:

~~~bash
docker run -d \
  --name runtime-hardening-lab \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --pids-limit 64 \
  --memory 128m \
  --cpus 0.5 \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=16m,mode=1777,uid=10001,gid=10001 \
  --mount type=volume,source=runtime-lab-data,target=/data \
  "$IMAGE_REF" \
  sh -c 'while true; do sleep 3600; done'
~~~

Các tham số:

| Tham số | Tác dụng |
|---|---|
| --user 10001:10001 | Chạy process bằng UID/GID không đặc quyền |
| --read-only | Gắn root filesystem ở chế độ chỉ đọc |
| --cap-drop ALL | Loại bỏ Linux capabilities khỏi container process |
| --security-opt no-new-privileges:true | Ngăn tăng quyền qua executable setuid/file capabilities |
| --pids-limit 64 | Giới hạn số process/task theo hỗ trợ của daemon |
| --memory 128m | Đặt giới hạn memory container |
| --cpus 0.5 | Giới hạn mức CPU theo cấu hình Docker/cgroup |
| --tmpfs ... /tmp | Tạo đường dẫn ghi tạm trong memory với các mount option đã chỉ định |
| --mount type=volume ... /data | Gắn named volume read-write vào /data |

BusyBox shell chạy vòng lặp để giữ container hoạt động. Đây là workload thử nghiệm; ứng dụng thực tế cần command, port, environment và dependency riêng.

### 5.1. Vì sao drop ALL?

Lab dùng drop ALL để dễ quan sát trạng thái quyền tối thiểu. Một ứng dụng web thông thường chạy port không đặc quyền và không cần thao tác kernel đặc biệt có thể không cần capability nào. Nếu ứng dụng cần bind port dưới 1024, quản lý network hoặc thay đổi ownership, đánh giá capability tương ứng và chỉ thêm quyền cần thiết.

Không thêm CAP_SYS_ADMIN như cách sửa lỗi chung. Capability này có phạm vi rất rộng và có thể làm suy yếu ranh giới cô lập.

### 5.2. Vì sao /tmp có noexec, nosuid và nodev?

- noexec hạn chế thực thi binary trực tiếp từ filesystem tạm.
- nosuid vô hiệu hóa tác dụng setuid/setgid trên mount.
- nodev không diễn giải device node trên mount.
- size giới hạn dung lượng tmpfs.
- uid/gid và mode xác định ownership/quyền ban đầu của thư mục.

Các tùy chọn này bổ sung kiểm soát cho dữ liệu tạm. Nếu ứng dụng cần thực thi file tạm hoặc dùng một loại mount khác, đánh giá yêu cầu và chỉ nới quyền trong phạm vi cần thiết.

## 6. Kiểm tra cấu hình runtime thực tế

Đọc thông tin container:

~~~bash
docker inspect --format 'id={{.Id}} image={{.Image}} user={{.Config.User}} readonly={{.HostConfig.ReadonlyRootfs}} cap_drop={{json .HostConfig.CapDrop}} security_opt={{json .HostConfig.SecurityOpt}} pids_limit={{.HostConfig.PidsLimit}} memory={{.HostConfig.Memory}} nano_cpus={{.HostConfig.NanoCpus}}' runtime-hardening-lab
~~~

Kết quả cần xác nhận:

- Config.User là 10001:10001.
- ReadonlyRootfs là true.
- CapDrop chứa ALL.
- SecurityOpt có no-new-privileges:true.
- PidsLimit, Memory và NanoCpus phản ánh giá trị đã cấu hình.

Tên field hoặc output có thể phụ thuộc Docker Engine version. Nếu một trường không có trong phiên bản đang dùng, kiểm tra HostConfig đầy đủ nhưng bảo vệ output vì inspect có thể chứa dữ liệu nhạy cảm.

### 6.1. Kiểm tra mounts

~~~bash
docker inspect --format '{{json .Mounts}}' runtime-hardening-lab
~~~

Xác nhận:

- /data là volume mount và RW là true.
- /tmp là tmpfs mount; thông tin mount có thể được thể hiện trong HostConfig.Tmpfs thay vì cùng cấu trúc Mounts tùy phiên bản.
- Không có mount ngoài dự kiến che khuất các đường dẫn cần kiểm tra.

Có thể xem cấu hình tmpfs:

~~~bash
docker inspect --format '{{json .HostConfig.Tmpfs}}' runtime-hardening-lab
~~~

### 6.2. Kiểm tra user của process

~~~bash
docker exec runtime-hardening-lab id
docker exec runtime-hardening-lab sh -c 'id -u && id -g'
~~~

Kết quả mong đợi là UID 10001 và GID 10001. Đây là identity bên trong container. Khi dùng user namespace remapping hoặc rootless mode, UID/GID host tương ứng có thể khác.

## 7. Kiểm chứng root filesystem chỉ đọc

Process ứng dụng chạy bằng UID 10001. Để tách phép thử read-only khỏi lỗi permission thông thường, có thể dùng docker exec với user root trong container lab và thử ghi vào rootfs. Thao tác này chỉ dành cho người điều khiển lab có quyền Docker daemon; không phải quyền được cấp cho ứng dụng.

~~~bash
if docker exec --user 0:0 runtime-hardening-lab sh -c 'printf "must fail\n" > /etc/runtime-lab-denied'; then
  echo "FAIL: root filesystem accepted a write"
  exit 1
else
  echo "PASS: root filesystem is read-only"
fi
~~~

Kết quả mong đợi là phép ghi thất bại vì root filesystem được gắn chỉ đọc. Docker daemon vẫn có quyền quản lý container; việc dùng docker exec --user 0:0 trong lab không có nghĩa process ứng dụng được chạy bằng root.

### 7.1. Kiểm tra đường dẫn khác

Thử ghi vào một thư mục thuộc image layer:

~~~bash
if docker exec --user 0:0 runtime-hardening-lab sh -c 'printf "must fail\n" > /usr/runtime-lab-denied'; then
  echo "FAIL: /usr accepted a write"
  exit 1
else
  echo "PASS: /usr is read-only"
fi
~~~

Chọn đường dẫn chưa tồn tại và thuộc root filesystem. Nếu thư mục không tồn tại, lỗi có thể do thiếu thư mục thay vì read-only; dùng một thư mục chắc chắn có trong image như /etc hoặc /usr và kiểm tra thông báo lỗi.

### 7.2. Phân biệt lỗi read-only với permission denied

Nếu thử ghi với UID 10001 vào /etc, lệnh có thể thất bại do quyền Unix của thư mục ngay cả khi rootfs đang read-write. Vì vậy, phép thử với user root trong container giúp xác nhận mount read-only. Sau đó dùng UID ứng dụng để kiểm tra quyền truy cập bình thường.

Thông báo như Read-only file system là bằng chứng trực tiếp cho mount policy. Permission denied có thể xuất phát từ mode/ownership, ACL, SELinux/AppArmor hoặc policy khác; không kết luận chỉ từ mã lỗi.

## 8. Kiểm chứng đường dẫn tạm được phép ghi

Thử ghi file trong /tmp bằng user ứng dụng:

~~~bash
docker exec runtime-hardening-lab sh -c 'printf "temporary runtime data\n" > /tmp/runtime-proof.txt && cat /tmp/runtime-proof.txt'
~~~

Kết quả mong đợi là ghi và đọc thành công. /tmp được mount bằng tmpfs read-write và ownership/mode cho phép UID 10001 ghi.

### 8.1. Xác nhận file không nằm trong root writable layer

Mount tmpfs che khuất đường dẫn /tmp của root filesystem. File trong tmpfs thuộc mount tạm, không phải thay đổi của writable layer gốc. docker diff thường không liệt kê nội dung bên trong mount như thay đổi rootfs của container.

Kiểm tra mount và file:

~~~bash
docker exec runtime-hardening-lab sh -c 'ls -ld /tmp && ls -l /tmp/runtime-proof.txt'
docker inspect --format '{{json .HostConfig.Tmpfs}}' runtime-hardening-lab
~~~

### 8.2. Tmpfs không phải nơi lưu dữ liệu lâu dài

Tmpfs gắn với vòng đời container/mount. Khi container bị xóa, nội dung tmpfs không được giữ như named volume. Dùng tmpfs cho dữ liệu tạm có thể tái tạo, không dùng cho database, upload hoặc file cần phục hồi sau recreate.

## 9. Kiểm chứng named volume được phép ghi

Ghi dữ liệu vào /data:

~~~bash
docker exec runtime-hardening-lab sh -c 'printf "persistent volume data\n" > /data/volume-proof.txt && cat /data/volume-proof.txt'
~~~

Kết quả mong đợi là thành công vì named volume được gắn read-write và ownership đã được chuẩn bị cho UID/GID 10001.

Kiểm tra ownership:

~~~bash
docker exec runtime-hardening-lab sh -c 'id && ls -ld /data && ls -l /data/volume-proof.txt'
~~~

Nếu ghi thất bại, kiểm tra:

- Volume có đúng tên đã tạo không.
- Mount target có phải /data không.
- Mount có RW hay bị readonly không.
- Ownership và mode của thư mục có cho UID 10001 ghi không.
- Rootless/user namespace mapping có ảnh hưởng không.
- SELinux label hoặc host policy có chặn mount không.

Không sửa bằng cách chạy toàn bộ ứng dụng bằng root. Điều chỉnh ownership hoặc ACL của volume theo yêu cầu thật và xác minh lại.

## 10. Chứng minh root filesystem không ghi được nhưng mount vẫn ghi được

Ở thời điểm này, cùng một container phải cho ba kết quả:

| Đường dẫn | Loại filesystem | Phép thử | Kết quả |
|---|---|---|---|
| /etc | Root filesystem read-only | Ghi với user root trong container | Thất bại |
| /tmp | Tmpfs read-write | Ghi bằng UID 10001 | Thành công |
| /data | Named volume read-write | Ghi bằng UID 10001 | Thành công |

Điểm quan trọng là --read-only chỉ khóa root filesystem. Mount được khai báo riêng có thể giữ quyền ghi nếu đó là yêu cầu của ứng dụng. Vì vậy, cần kiểm kê toàn bộ mounts và chỉ cấp writable mount tại các vị trí cần thiết.

### 10.1. Kiểm tra file không bị tạo nhầm ở nơi khác

~~~bash
docker exec runtime-hardening-lab sh -c 'test -f /tmp/runtime-proof.txt && test -f /data/volume-proof.txt'
~~~

Ghi nhận nội dung và thời điểm kiểm tra. Không đưa dữ liệu nhạy cảm thật vào file lab.

## 11. Phần mở rộng: bind mount chỉ đọc

Bind mount phù hợp khi ứng dụng cần đọc file cấu hình do host hoặc deployment system quản lý. Tạo thư mục cấu hình trên Docker host:

~~~bash
mkdir -p ./runtime-lab-config
printf "mode=lab\n" > ./runtime-lab-config/app.conf
~~~

Gắn thư mục đó vào container ở chế độ read-only:

~~~bash
docker run -d \
  --name runtime-bind-ro-lab \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --mount type=bind,source="$(pwd)/runtime-lab-config",target=/config,readonly \
  "$IMAGE_REF" \
  sh -c 'while true; do sleep 3600; done'
~~~

Đọc file:

~~~bash
docker exec runtime-bind-ro-lab cat /config/app.conf
~~~

Thử ghi bằng root trong container:

~~~bash
if docker exec --user 0:0 runtime-bind-ro-lab sh -c 'printf "blocked\n" > /config/should-not-exist'; then
  echo "FAIL: bind mount accepted a write"
  exit 1
else
  echo "PASS: bind mount is read-only"
fi
~~~

Kiểm tra Mounts:

~~~bash
docker inspect --format '{{json .Mounts}}' runtime-bind-ro-lab
~~~

Trường RW của bind mount phải là false. Bind mount chỉ đọc giúp container đọc cấu hình mà không sửa nội dung trên host. Nếu dùng remote daemon, source path phải tồn tại trên Docker host hoặc được Docker Desktop chia sẻ theo cấu hình của nó.

## 12. Kiểm tra capabilities và no-new-privileges

### 12.1. Xem capabilities

Có thể xem trạng thái capabilities của process từ /proc nếu image có công cụ phù hợp hoặc dùng một debug image tương thích. Trong lab, inspect xác nhận cấu hình Docker:

~~~bash
docker inspect --format '{{json .HostConfig.CapDrop}}' runtime-hardening-lab
docker inspect --format '{{json .HostConfig.CapAdd}}' runtime-hardening-lab
~~~

Kết quả mong đợi: CapDrop có ALL và CapAdd rỗng nếu không thêm capability. Nếu cần xác minh kernel process status, đọc CapEff trong /proc/<pid>/status từ host hoặc container debug được cấp quyền phù hợp.

### 12.2. Kiểm tra no-new-privileges

~~~bash
docker inspect --format '{{json .HostConfig.SecurityOpt}}' runtime-hardening-lab
~~~

Output cần có no-new-privileges:true. Tùy phiên bản Docker, có thể kiểm tra thêm trạng thái NoNewPrivs trong /proc/<pid>/status. Không dùng một executable setuid tùy tiện để thử trên host; nếu cần bài kiểm tra chuyên sâu, dùng image lab được kiểm soát và không chứa dữ liệu nhạy cảm.

### 12.3. Khi ứng dụng cần capability

Nếu ứng dụng cần bind port 80 trực tiếp, lựa chọn ưu tiên có thể là để proxy publish port 80 rồi chuyển traffic tới port không đặc quyền của container. Nếu vẫn cần CAP_NET_BIND_SERVICE, chỉ thêm capability đó:

~~~bash
--cap-drop ALL --cap-add NET_BIND_SERVICE
~~~

Đánh giá lý do, phạm vi và test lại. Không thêm một nhóm capability rộng chỉ để khắc phục lỗi chưa được chẩn đoán.

## 13. Kiểm tra giới hạn tài nguyên

Lab đặt giới hạn PID, memory và CPU:

~~~bash
docker inspect --format 'pids={{.HostConfig.PidsLimit}} memory={{.HostConfig.Memory}} nano_cpus={{.HostConfig.NanoCpus}}' runtime-hardening-lab
~~~

Giá trị cần phản ánh cấu hình đã dùng. Trên Linux, Docker áp dụng các giới hạn thông qua cgroups theo khả năng của host và cgroup version.

### 13.1. Quan sát tài nguyên

~~~bash
docker stats --no-stream runtime-hardening-lab
docker top runtime-hardening-lab
~~~

docker stats cho biết mức sử dụng tại thời điểm quan sát; docker top hiển thị process. Chúng không tự chứng minh mọi giới hạn hoạt động đúng, nhưng giúp kiểm tra container đang chạy và quan sát baseline.

### 13.2. Giới hạn PID

PidsLimit giới hạn số task/process mà container có thể tạo. Với ứng dụng tạo nhiều worker hoặc child process, đặt limit quá thấp có thể làm ứng dụng không khởi động hoặc không tạo được worker mới. Chọn theo tải và đo thực tế.

### 13.3. Memory và CPU

Memory limit có thể khiến container bị OOM kill nếu vượt ngưỡng. CPU quota có thể gây throttling khi ứng dụng cần nhiều CPU. Hardening cần cân bằng giữa giảm tác động và duy trì khả năng phục vụ; theo dõi restart, OOM event, latency và throttling.

Nếu host không hỗ trợ hoặc không bật cgroup controller cần thiết, Docker có thể từ chối cấu hình hoặc không áp dụng trường theo cách mong muốn. Kiểm tra daemon và host thay vì giả định mọi Linux host giống nhau.

## 14. Kiểm tra restart và recreate

Tạo bằng chứng trước khi xóa container:

~~~bash
docker inspect --format 'id={{.Id}} image={{.Image}} user={{.Config.User}} readonly={{.HostConfig.ReadonlyRootfs}}' runtime-hardening-lab
docker exec runtime-hardening-lab sh -c 'cat /data/volume-proof.txt && cat /tmp/runtime-proof.txt'
~~~

Dừng rồi start lại cùng container:

~~~bash
docker stop runtime-hardening-lab
docker start runtime-hardening-lab
~~~

Kiểm tra:

~~~bash
docker exec runtime-hardening-lab sh -c 'cat /data/volume-proof.txt && cat /tmp/runtime-proof.txt'
~~~

Khi chỉ stop/start, container và các mount của nó vẫn được giữ, vì vậy dữ liệu tmpfs và volume có thể vẫn còn. Đây không phải phép thử recreate.

### 14.1. Xóa container và tạo lại

Ghi lại ID, sau đó xóa container:

~~~bash
docker inspect --format '{{.Id}}' runtime-hardening-lab
docker rm -f runtime-hardening-lab
~~~

Tạo lại từ cùng digest và gắn lại volume:

~~~bash
docker run -d \
  --name runtime-hardening-lab \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --pids-limit 64 \
  --memory 128m \
  --cpus 0.5 \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=16m,mode=1777,uid=10001,gid=10001 \
  --mount type=volume,source=runtime-lab-data,target=/data \
  "$IMAGE_REF" \
  sh -c 'while true; do sleep 3600; done'
~~~

Kiểm tra dữ liệu:

~~~bash
docker exec runtime-hardening-lab sh -c 'cat /data/volume-proof.txt'
docker exec runtime-hardening-lab sh -c 'if test -f /tmp/runtime-proof.txt; then echo "UNEXPECTED"; exit 1; else echo "PASS: tmpfs reset"; fi'
~~~

Kết quả mong đợi:

- File /data/volume-proof.txt còn vì named volume được giữ và gắn lại.
- File /tmp/runtime-proof.txt mất vì tmpfs mới được tạo.
- Container ID mới khác ID cũ.
- Image ID giữ nguyên trên cùng platform.
- Runtime security configuration vẫn được áp dụng vì lệnh tạo container khai báo lại các tùy chọn hardening.

### 14.2. Tạo lại container không tự giữ cấu hình runtime

Khi recreate, các tùy chọn --user, --read-only, --cap-drop, --security-opt, resource limits và mounts phải được khai báo lại trong Compose, deployment manifest hoặc lệnh tạo container. Image digest chỉ cố định nội dung image; nó không tự mang theo mọi cấu hình runtime của container trước.

Trong production, lưu cấu hình runtime trong source-controlled deployment manifest và kiểm tra sau rollout.

## 15. Phần mở rộng: kiểm tra user namespace

Tùy chọn --user đặt UID/GID bên trong container. User namespace remapping hoặc rootless Docker còn ánh xạ UID/GID container sang UID/GID khác trên host để tăng cách ly.

Phân biệt:

- Non-root container user: process chạy với UID khác 0 trong namespace hiện hành.
- User namespace remapping: UID/GID trong container được ánh xạ sang dải UID/GID không đặc quyền trên host.
- Rootless Docker: daemon và container được vận hành dưới user không đặc quyền của host, với các giới hạn của môi trường rootless.

Không thể suy ra host UID chỉ từ lệnh id bên trong container. Cần kiểm tra cấu hình daemon và mapping trong môi trường được quản trị. Không bật hoặc thay đổi userns-remap trên host production chỉ để hoàn thành lab; đó là thay đổi cấp daemon có ảnh hưởng tới ownership và volume.

## 16. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Ứng dụng không khởi động khi dùng --read-only | Ứng dụng cần ghi vào /var, /run hoặc thư mục khác | Xác định chính xác đường dẫn và cấp tmpfs/volume cần thiết |
| Ghi vào /data bị Permission denied | Volume ownership/mode không cho UID ứng dụng ghi | Chuẩn bị ownership/ACL đúng và xác minh user namespace |
| Ghi vào /tmp thất bại | Tmpfs thiếu quyền hoặc UID/GID không khớp | Kiểm tra mount options, mode, uid và gid |
| Process vẫn chạy bằng root | --user không được áp dụng hoặc image/entrypoint thay đổi user | Kiểm tra Config.User và id trong process |
| Container không bind được port thấp | Đã drop CAP_NET_BIND_SERVICE | Dùng proxy/port không đặc quyền hoặc thêm đúng capability sau đánh giá |
| Process không tạo được child | PidsLimit quá thấp | Đo nhu cầu và điều chỉnh giới hạn |
| Container bị OOM kill | Memory limit thấp hơn nhu cầu | Đo memory, đặt limit và request phù hợp |
| CPU throttling tăng | CPU quota thấp hoặc workload tăng | Đo CPU và điều chỉnh quota/capacity |
| File tmpfs còn sau docker stop/start | Container cũ vẫn tồn tại | Phân biệt restart với remove/recreate |
| File volume mất | Volume bị xóa hoặc không được gắn lại đúng | Kiểm tra volume identity và lifecycle |
| Bind mount vẫn ghi được | Mount chưa đặt readonly hoặc kiểm tra sai path | Kiểm tra HostConfig/Mounts và thử ghi đúng target |
| --read-only không khóa /data | Volume là mount riêng read-write | Đây là hành vi dự kiến; đặt volume readonly nếu ứng dụng chỉ cần đọc |

## 17. Tiêu chí đánh giá lab

| Tiêu chí | Bằng chứng cần nộp | Đạt khi |
|---|---|---|
| Cố định image | Image reference có digest | Dùng cùng digest trong các lần tạo |
| User không đặc quyền | docker inspect và output id | Process chính chạy UID/GID đã chọn |
| Root filesystem readonly | Phép ghi kiểm tra bằng root thất bại | Có bằng chứng Read-only file system hoặc mount readonly |
| Tmpfs writable | Tạo/đọc file trong /tmp | Ghi thành công bằng UID ứng dụng |
| Volume writable | Tạo/đọc file trong /data | Ghi thành công theo ownership được cấp |
| Bind mount readonly | Inspect Mounts và phép ghi thất bại | RW=false và không ghi được qua mount |
| Capabilities | Inspect CapDrop/CapAdd | Drop ALL và chỉ thêm quyền nếu có lý do |
| no-new-privileges | Inspect SecurityOpt | Có cấu hình no-new-privileges:true |
| Resource limits | Inspect HostConfig | Pids, memory và CPU có giá trị dự kiến |
| Recreate | Container ID trước/sau và kiểm tra file | Tmpfs reset, volume còn khi được gắn lại |
| Báo cáo | Bảng kết quả và giải thích | Phân biệt được nguyên nhân permission và readonly |

## 18. Mẫu báo cáo kết quả

~~~text
LAB: Runtime privilege reduction
IMAGE_REF:
PLATFORM:
IMAGE_ID:

CONTAINER_ID:
CONFIG_USER:
READONLY_ROOTFS:
CAP_DROP:
SECURITY_OPT:
PIDS_LIMIT:
MEMORY_LIMIT:
CPU_LIMIT:

WRITE_ROOTFS_AS_ROOT:
WRITE_TMPFS_AS_APP_USER:
WRITE_VOLUME_AS_APP_USER:
WRITE_READONLY_BIND_AS_ROOT:

CONTAINER_ID_AFTER_RECREATE:
IMAGE_ID_AFTER_RECREATE:
TMPFS_FILE_AFTER_RECREATE:
VOLUME_FILE_AFTER_RECREATE:

CONCLUSION:
~~~

Điền output thật, không điền giá trị suy đoán. Nếu một lệnh không được host/runtime hỗ trợ, ghi rõ phiên bản và thông báo lỗi thay vì đánh dấu pass.

## 19. Cleanup

Sau khi đã lưu bằng chứng, xóa đúng container do lab tạo:

~~~bash
docker rm -f runtime-hardening-lab
docker rm -f runtime-bind-ro-lab
~~~

Chỉ xóa named volume nếu đó là volume mới do lab tạo và dữ liệu không còn cần:

~~~bash
docker volume rm runtime-lab-data
~~~

Nếu đã dùng tên volume khác, thay bằng đúng tên đã tạo. Xóa thư mục bind mount lab trên Docker host khi không còn cần:

~~~bash
rm -rf ./runtime-lab-config
~~~

Không chạy docker volume prune, docker system prune hoặc lệnh xóa diện rộng trên host dùng chung. Image có thể được giữ lại để dùng cho các bài thực hành khác.

## 20. Kết luận

Giảm quyền runtime cần kết hợp user không đặc quyền, root filesystem chỉ đọc, writable mounts có chủ đích, capabilities tối thiểu, no-new-privileges và giới hạn tài nguyên. Tùy chọn --read-only khóa root filesystem nhưng không tự khóa các volume/tmpfs mount riêng; vì vậy phải kiểm kê mount và xác minh quyền ghi theo từng đường dẫn.

Trong lab, process chạy bằng UID/GID 10001:10001, rootfs không ghi được, /tmp ghi được trên tmpfs và /data ghi được trên named volume. Khi xóa và tạo lại container từ cùng digest, tmpfs được tạo mới còn dữ liệu volume tiếp tục tồn tại nếu volume được giữ và gắn lại. Những phép thử này giúp xác định nơi ứng dụng thực sự cần quyền ghi, giảm quyền không cần thiết và lưu cấu hình runtime có thể tái lập qua mỗi lần triển khai.
