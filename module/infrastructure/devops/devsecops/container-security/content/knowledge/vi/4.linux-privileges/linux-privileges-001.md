# UID, GID và quyền truy cập tệp trong container

> **Phạm vi bài học:** Chương **Đặc quyền Linux** của mô-đun **DEVSECOPS_CONTAINER_SECURITY**. Trong hành trình bảo mật container từ build, phân phối image, quét lỗ hổng, SBOM và registry đến vận hành Kubernetes, người học cần hiểu **tiến trình thực sự chạy với danh tính nào** và **kernel quyết định quyền truy cập dữ liệu ra sao**. Đây là cơ sở để giới hạn đặc quyền Linux, bảo vệ secret/volume, áp dụng chính sách Pod và điều tra hành vi runtime.

Một ứng dụng có thể được quét image thành công nhưng vẫn mất dữ liệu nếu tiến trình chạy với quyền quá rộng. Ngược lại, sau khi chuyển sang `USER 10001` để giảm đặc quyền, ứng dụng có thể không ghi được log, cache hoặc volume và trả lỗi `Permission denied`. Hai tình huống này đều yêu cầu hiểu **UID, GID, quyền file, quyền thư mục, nhóm bổ sung và cơ chế mount** — thay vì giải quyết bằng `chmod -R 777` hay bật `privileged`.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích sự khác biệt giữa **username**, **UID**, **primary GID**, **supplementary groups** và quyền hiệu lực của một tiến trình.
2. Đọc và tính toán quyền `rwx`, các mode `0640`, `0750`, `2770`, `1777`, quyền truy cập thư mục và ảnh hưởng của `umask`.
3. Phân biệt ownership trong **filesystem image** với ownership tại **bind mount, Docker volume và Kubernetes volume**.
4. Cấu hình `USER`/`COPY --chown` trong Dockerfile, `--user` khi chạy container, cùng `runAsUser`, `runAsGroup`, `fsGroup` trong Kubernetes.
5. Chẩn đoán lỗi truy cập tệp theo nguyên nhân, đánh giá quyền của secret và triển khai nguyên tắc **least privilege** mà không phá vỡ chức năng ứng dụng.

## 2. Tình huống mở đầu: ứng dụng chạy được khi là root, lỗi khi chuyển sang non-root

Một nhóm có container xử lý đơn hàng. Ứng dụng ghi trạng thái vào `/var/lib/orders`, nhận cấu hình qua secret và chạy dưới Kubernetes. Bản image trước đây không khai báo `USER` nên tiến trình chạy với UID 0 trong container. Nhóm sửa thành UID 10001, sau đó Pod khởi động nhưng log xuất hiện:

~~~text
PermissionError: [Errno 13] Permission denied: '/var/lib/orders/state.json'
~~~

Các khả năng bao gồm:

- `/var/lib/orders` được tạo lúc build với owner UID 0, mode `0755`; UID 10001 có thể đi vào thư mục nhưng **không được tạo file** trong đó.
- `/var/lib/orders` nằm trên một volume ghi đè nội dung/metadata thư mục của image; `chown` trong Dockerfile không thay đổi quyền của mount xuất hiện khi chạy.
- Tiến trình có UID 10001 nhưng primary GID không đúng, không thuộc nhóm sở hữu dữ liệu hoặc file được tạo với `umask` quá chặt.
- Root filesystem bị đặt chỉ đọc, mount có chế độ `readOnly` hoặc volume driver không hỗ trợ cách thay ownership kỳ vọng.
- Quyền POSIX hiển thị có vẻ hợp lệ nhưng vẫn bị từ chối bởi ACL, SELinux/AppArmor, user namespace hoặc chính sách filesystem.

Trước khi sửa, phải xác định **đối tượng bị từ chối, UID/GID đang chạy, owner/mode của từng thành phần đường dẫn và loại mount**. Bài học sẽ xây dựng quy trình đó.

## 3. Danh tính của tiến trình: UID khác username, GID khác UID

### 3.1. UID là gì?

**UID (User ID)** là mã số đại diện cho danh tính người dùng trong kiểm tra quyền của Linux. Các tên như `root`, `app`, `www-data` chỉ là ánh xạ thuận tiện trong cơ sở dữ liệu người dùng (ví dụ `/etc/passwd`). Kernel chủ yếu dùng **ID số** để thực thi quyền.

~~~text
/etc/passwd (minh họa):
root:x:0:0:root:/root:/bin/sh
app:x:10001:10001:Orders App:/home/app:/usr/sbin/nologin
~~~

Nếu image A gọi UID 10001 là `app` và image B không có username tương ứng, tiến trình UID 10001 vẫn có thể chạy trong image B. Việc thiếu tên làm một số tiện ích tra cứu username, home directory hoặc thư viện ứng dụng hoạt động khác, **không tự biến UID đó thành root**.

**UID 0** là root trong user namespace tương ứng. Trong container không cấu hình user namespace riêng, UID 0 vẫn có thể sở hữu quyền mạnh trong bối cảnh filesystem/kernel và các capability được cấp; khả năng tác động lên host còn phụ thuộc namespace, capabilities, mount, runtime và chính sách bảo vệ khác. Khi dùng user namespace hoặc rootless container, UID 0 **bên trong container có thể được ánh xạ thành một UID không đặc quyền trên host**. Vì vậy, “root trong container” và “root trên host” không luôn đồng nghĩa.

### 3.2. GID là gì?

**GID (Group ID)** đại diện cho nhóm. Một tiến trình thường có:

- **Primary GID**: nhóm chính của tiến trình, thường ảnh hưởng group ownership của file mới tạo.
- **Supplementary groups**: các nhóm bổ sung có thể giúp đọc/ghi những file mà group owner trùng với một trong các nhóm đó.
- **Effective UID/GID và filesystem UID/GID**: các giá trị kernel sử dụng khi đánh giá quyền trong từng tình huống. Trong container ứng dụng thông thường, xem `id` để hiểu danh tính và nhóm quan sát được, nhưng trường hợp setuid/capability phức tạp cần xem chi tiết credential thực tế.

Ví dụ:

~~~text
$ id
uid=10001(app) gid=10001(app) groups=10001(app),20001(shared)
~~~

Tiến trình có UID 10001, primary GID 10001 và thuộc thêm nhóm 20001. File do root sở hữu nhưng có group 20001 vẫn **có thể** cho tiến trình này đọc hoặc ghi nếu mode/ACL và các điều kiện khác cho phép.

> **Điểm mấu chốt:** Thêm nhóm `20001` không tự làm file trở thành group `20001`. Danh tính tiến trình và ownership của file là **hai phía độc lập** của phép kiểm tra.

### 3.3. Phân biệt các giá trị thường bị nhầm

| Giá trị | Nằm ở đâu? | Được dùng để làm gì? | Ngộ nhận thường gặp |
|---|---|---|---|
| Username `app` | `/etc/passwd` hoặc nguồn NSS | Tra tên ra UID, thông tin home/shell | Tên phải tồn tại thì kernel mới áp quyền đúng |
| UID 10001 | Credential tiến trình; metadata file | So owner UID với UID hiệu lực | Chỉ UID khác 0 đã đủ để cô lập dữ liệu |
| Primary GID 10001 | Credential tiến trình | Nhóm chính của tiến trình, tạo file | GID luôn tự trùng với UID |
| Supplementary GID 20001 | Danh sách nhóm tiến trình | Có thể cấp quyền qua group bits/ACL | Thêm group tự đổi owner của mọi file |
| File owner UID/GID | Metadata inode/filesystem | Xác định nhánh owner/group khi check | Tên hiển thị trên host luôn giống bên trong container |
| `fsGroup` (Kubernetes) | Pod security context | Thêm nhóm phục vụ quyền truy cập volume được hỗ trợ; có thể điều chỉnh ownership/permissions trên mount | Nó `chown` mọi thư mục trong image và mọi loại volume |

## 4. Linux quyết định quyền truy cập một file như thế nào?

Trong mô hình quyền cơ bản **Discretionary Access Control (DAC)**, một inode có owner UID, owner GID và ba nhóm bit quyền:

~~~text
-rw-r-----  1 app  shared  1024 state.json
^ ^^^ ^^^ ^^^
|  |   |   |
|  |   |   +--- others: --- (không quyền)
|  |   +------- group: r-- (chỉ đọc)
|  +----------- owner: rw- (đọc, ghi)
+-------------- loại: '-' là file thường; 'd' là thư mục
~~~

Đối với một file thông thường:

| Bit | Ký hiệu | Ý nghĩa |
|---|---|---|
| 4 | `r` | Đọc nội dung file |
| 2 | `w` | Sửa/truncate nội dung file; **xóa file phụ thuộc quyền thư mục cha** |
| 1 | `x` | Thực thi file nếu định dạng và chính sách hệ thống cho phép |

Các tổ hợp mode phổ biến:

| Mode | Owner | Group | Others | Mục đích minh họa |
|---|---|---|---|---|
| `0600` | `rw-` | `---` | `---` | Dữ liệu riêng/credential của một UID |
| `0640` | `rw-` | `r--` | `---` | Ứng dụng ghi, nhóm giám sát chỉ đọc |
| `0644` | `rw-` | `r--` | `r--` | File không nhạy cảm có thể cho mọi user đọc |
| `0700` | `rwx` | `---` | `---` | Thư mục riêng cho một UID |
| `0750` | `rwx` | `r-x` | `---` | Thư mục do owner ghi, group truy cập/đọc |
| `0755` | `rwx` | `r-x` | `r-x` | Thư mục có thể đi qua và liệt kê bởi mọi user |
| `0777` | `rwx` | `rwx` | `rwx` | Mọi user có quyền; thường quá rộng với dữ liệu ứng dụng |

Trong notation bát phân, `0750` = owner `7 = 4+2+1`, group `5 = 4+1`, others `0`. Số `0` đầu là tiền tố thường dùng để nhấn mạnh đây là mode bát phân, không phải hệ thập phân.

### 4.1. Quy tắc chọn quyền owner/group/others

Giả sử file `/srv/orders/state.json` thuộc UID 10001, GID 20001, mode `0640`. Trong điều kiện kiểm tra DAC cơ bản (không tính ACL đặc biệt và capability vượt quyền):

| Tiến trình | Phép so khớp | Đọc? | Ghi? | Lý do |
|---|---|---|---|---|
| UID 10001, GID 10001 | Owner UID trùng | Có | Có | Dùng `rw-` của owner |
| UID 10002, thuộc group 20001 | Group trùng | Có | Không | Dùng `r--` của group |
| UID 10002, không thuộc group 20001 | Others | Không | Không | Dùng `---` |
| UID 10001, bổ sung group 20001 | Owner UID trùng | Có | Có | Owner bits được xét theo điều kiện owner; không “cộng” tùy ý tất cả nhánh |

Trong UNIX permissions thông thường, **không cộng** `r` của owner với `w` của group để tạo quyền mới. Khi owner UID khớp, nhánh owner được dùng cho phép kiểm tra mode cơ bản. ACL POSIX có thêm quy tắc riêng (entry, mask), cần kiểm tra bằng công cụ phù hợp nếu hệ thống dùng ACL.

### 4.2. Quyền trên thư mục khác quyền trên file

Với **thư mục**:

| Bit | Tác dụng |
|---|---|
| `r` | Liệt kê tên entry (ví dụ `ls`) khi có điều kiện tra cứu cần thiết |
| `w` | Tạo, đổi tên hoặc xóa entry **khi kết hợp với quyền tìm kiếm/traverse `x`** |
| `x` | Đi xuyên qua thư mục và tra cứu entry theo tên đã biết |

Một file có mode `0644` vẫn **không đọc được theo đường dẫn** nếu một thư mục tổ tiên không cho tiến trình quyền `x`. Để tạo `/var/lib/orders/state.json`, tiến trình cần `x` trên từng thư mục tổ tiên và `w+x` trên thư mục `/var/lib/orders`.

**Quyền xóa:** Xóa một file phụ thuộc chủ yếu vào quyền `w+x` trên **thư mục cha**, không phụ thuộc trực tiếp vào bit `w` của file. Ngoại lệ quan trọng là thư mục có **sticky bit** và các chính sách bổ sung. Do đó “file chỉ đọc” không đồng nghĩa “không thể bị xóa” khi thư mục cha cho phép xóa entry.

### 4.3. Sticky bit, setgid directory và setuid

Ba bit đặc biệt hay gặp:

- **Sticky bit** trên thư mục (ví dụ `1777`) giúp hạn chế xóa/đổi tên entry trong thư mục chia sẻ theo quy tắc về owner file/thư mục và đặc quyền. `/tmp` thường có mode này, nhưng nó không thay thế cách ly giữa workload hoặc bảo vệ tuyệt đối khỏi mọi người dùng.
- **Setgid trên thư mục** (ví dụ `2770`) thường làm file/thư mục con được tạo thừa hưởng **group owner của thư mục cha**. Cần phối hợp với `umask`/default ACL để group thực sự có quyền ghi.
- **Setuid/setgid trên file thực thi** có thể thay đổi effective UID/GID khi chạy, tùy filesystem, mount flags và chính sách hệ thống. Trong container, giảm khả năng nâng quyền bằng `allowPrivilegeEscalation: false`, loại bỏ capability thừa và kiểm soát binary. Không dùng setuid để “chữa” vấn đề quyền ghi dữ liệu thông thường.

### 4.4. Umask: quyền mặc định khi tạo file

`umask` là mặt nạ loại bỏ một số bit quyền khi tiến trình tạo đối tượng. Đối với file thường với mode yêu cầu tối đa phổ biến `0666` và thư mục `0777`:

| Umask | File mới thường thấy | Thư mục mới thường thấy | Đặc điểm |
|---|---|---|---|
| `0022` | `0644` | `0755` | Group/others có thể đọc file, đi vào thư mục |
| `0027` | `0640` | `0750` | Others không có quyền |
| `0077` | `0600` | `0700` | Chỉ owner truy cập theo mode cơ bản |
| `0002` | `0664` | `0775` | Hữu ích cho nhóm làm việc chung nếu group owner đúng |

Đây là giá trị **thường thấy**, phụ thuộc mode mà chương trình yêu cầu, default ACL và hành vi filesystem. Một chương trình có thể tạo file `0600` bất kể umask. `umask 0027` không biến file đang tồn tại thành `0640` và không đổi owner của file.

Thao tác minh họa trong môi trường thử nghiệm:

~~~bash
umask 027
mkdir -p /tmp/mode-lab
touch /tmp/mode-lab/check.txt
stat -c '%a %u:%g %n' /tmp/mode-lab/check.txt
~~~

Khi dùng `/tmp`, mode cuối cùng có thể chịu thêm default ACL và trạng thái tồn tại trước của đường dẫn. Trong thực tế, nên tạo thư mục lab riêng và đọc lại metadata thay vì giả định lệnh chạy đúng trong mọi image.

## 5. Điều gì làm quyền file trong container khác trên host?

Container dùng Linux kernel của host; quyền truy cập file cuối cùng được quyết định dựa trên **credential của tiến trình trong ngữ cảnh namespace/mount** và metadata filesystem mà kernel nhìn thấy.

### 5.1. Image filesystem và layer

Khi build image, mỗi file có owner/mode trong các layer. Nếu thực hiện:

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . /app
USER 10001
CMD ["python", "app.py"]
~~~

...thì việc đổi sang `USER 10001` **không tự đổi owner** của `/app` hay những file đã được `COPY` khi build. Với build context thông thường và không khai báo `--chown`, các file từ `COPY` thường vào image với UID/GID 0. Một UID không đặc quyền có thể đọc file `0644` nhưng không được ghi file/thư mục root-owned khi mode không cho phép.

Lưu ý thêm:

- `USER` trong Dockerfile đặt danh tính mặc định cho các chỉ thị `RUN` tiếp theo và cho tiến trình khi chạy image, trừ khi runtime ghi đè.
- `COPY --chown` quyết định owner tại thời điểm sao chép vào image; có thể dùng **UID:GID số** để không phụ thuộc ánh xạ tên người dùng.
- Mode và owner vẫn cần kiểm tra ở **image kết quả**. Multi-stage build có thể mang theo file do một stage khác tạo.
- File của ứng dụng nên được cấp đúng quyền đọc/thực thi cần thiết; không phải mọi thư mục phải cho app quyền ghi.

### 5.2. Bind mount

Giả sử mount thư mục host `/srv/orders-data` vào container tại `/var/lib/orders`. Metadata và quyền đến từ **filesystem được mount**, không phải từ thư mục `/var/lib/orders` đã chuẩn bị trong image.

~~~text
Trong image:
  /var/lib/orders  owner=10001:10001, mode=0750

Host (thư mục được bind mount):
  /srv/orders-data owner=0:0, mode=0755

Container sau mount:
  /var/lib/orders -> nhìn thấy dữ liệu và metadata của /srv/orders-data
~~~

Với cấu hình Linux thông thường không remap user namespace, UID 10001 trong container không có quyền tạo file trên thư mục host root-owned `0755`. Nếu dùng Docker Desktop, rootless Docker, userns-remap, idmapped mount hoặc filesystem/network volume, cách ánh xạ danh tính có thể khác; luôn xem cấu hình thực tế và kiểm tra từ cả hai phía khi cần.

**Cảnh báo:** Dùng `chmod 777` trên thư mục host để “sửa nhanh” có thể trao quyền ghi cho tiến trình không liên quan. Cần chọn owner/group hoặc ACL phù hợp và giới hạn mount theo đúng nhu cầu.

### 5.3. Docker-managed volume

Docker-managed volume là đối tượng lưu trữ do Docker quản lý. Khi một volume mới, rỗng được mount vào đường dẫn có dữ liệu trong image, Docker có thể **sao chép nội dung ban đầu của image vào volume theo cơ chế khởi tạo mặc định**; điều này khác với bind mount. Tùy cách tạo/mount, copy-up có thể bị vô hiệu hóa (ví dụ tùy chọn `volume-nocopy`) và dữ liệu đã tồn tại giữ metadata hiện có.

Vì vậy không nên suy luận rằng mọi volume đều có owner từ Dockerfile hoặc luôn mặc định root. Cần xác minh trạng thái thực tế bằng `stat`, mount information và loại driver.

### 5.4. Kubernetes volume

Kubernetes có nhiều loại volume: `emptyDir`, PersistentVolume (PVC/CSI), Secret, ConfigMap, projected, hostPath... Khả năng thay đổi ownership/mode khác nhau tùy loại volume và driver. Đặc biệt:

- `fsGroup` có thể giúp truy cập một số volume dưới dạng nhóm bổ sung và, với các loại volume được hỗ trợ, Kubernetes/CSI áp ownership/permission thích hợp khi mount.
- `fsGroup` **không phải lệnh `chown -R` phổ quát** cho root filesystem trong image, bind mount tùy ý hoặc mọi storage backend.
- Các projected Secret/ConfigMap thường được mount **chỉ đọc** và có cách quản lý file mode riêng. Đừng xây quy trình đòi sửa `chmod/chown` trực tiếp trên những mount ấy.
- Với PVC do CSI driver xử lý, phải kiểm tra `fsGroupPolicy`, cơ chế delegate ownership và trạng thái driver trước khi kỳ vọng thay đổi ownership.

## 6. Kiến trúc quyền theo nguyên tắc tối thiểu

Một chiến lược tốt phân loại **những gì ứng dụng cần đọc** và **những gì nó cần ghi**, rồi cấp quyền chính xác:

| Đối tượng | Nhu cầu điển hình | Thiết kế gợi ý |
|---|---|---|
| Code, binary, dependency | Đọc/chạy, không sửa lúc runtime | Root-owned hoặc owner build, mode đọc/thực thi thích hợp, root filesystem read-only |
| Thư mục dữ liệu ứng dụng | Đọc/ghi bởi tiến trình ứng dụng | Owner UID ứng dụng hoặc nhóm được cấp có kiểm soát, mode hạn chế |
| Thư mục tạm | Ghi trong phạm vi cần thiết | Volume tạm riêng như `emptyDir` với quota/giới hạn phù hợp |
| Secret | Chỉ tiến trình nhận secret được đọc | Mount/identity tối thiểu, mode `0400`/`0440` tùy owner và nhóm; không nhúng vào image |
| Log | Ưu tiên stdout/stderr; chỉ ghi file nếu bắt buộc | Không mở quyền ghi toàn bộ image chỉ để có file log |
| Shared data giữa các tiến trình | Nhóm được phép cùng truy cập | GID dùng chung, mode `2770`/`0660` hoặc ACL đã được quản lý |
| Host path/host socket | Đa số ứng dụng không cần | Tránh mount; nếu bắt buộc cần threat model riêng và giới hạn chặt |

**Nguyên tắc:** Tách các quyền *read code*, *write state*, *read secret*, *execute binary*, *call Kubernetes API* và *connect network*. Một UID non-root có thể bị xâm phạm; việc hạn chế những quyền này giúp giới hạn hậu quả.

### 6.1. Ưu tiên UID/GID ổn định và nhất quán

Trong ứng dụng cần ghi dữ liệu bền vững, nên chọn một UID/GID rõ ràng, giữ nhất quán giữa Dockerfile và manifest hoặc dùng cơ chế quản lý quyền volume chính thức. Không nên phụ thuộc tên `app`/`www-data` trên host hoặc trong các image khác nhau vì chúng có thể ánh xạ sang số khác.

Không có UID “bảo mật tuyệt đối” như 1000 hay 10001. Chọn UID không phải 0 tránh quyền root mặc định trong namespace tương ứng; **sự bảo mật thật đến từ quyền file/volume, isolation và các lớp kiểm soát kết hợp**.

### 6.2. Tách thư mục chạy và thư mục ghi

Thiết kế thường dễ bảo vệ hơn nếu:

~~~text
/opt/orders/             code/binary, chỉ đọc
/var/lib/orders/         dữ liệu bền vững, volume riêng được ghi
/tmp/orders/             dữ liệu tạm, volume có giới hạn
/run/secrets/...         secret mount, chỉ đọc, hạn chế ai đọc
~~~

Tránh một `WORKDIR` chứa cả code, file credential, log và dữ liệu runtime rồi cấp `0777` toàn bộ vì lỗi ghi file.

## 7. Ví dụ Dockerfile: tạo user/group và phân quyền từ build

Giả định ứng dụng Python có `app.py` và `requirements.txt`, cung cấp API ở cổng 8080, không cần ghi vào source tree.

### 7.1. Mẫu có vấn đề cần nhận diện

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
RUN chmod -R 777 /app
CMD ["python", "app.py"]
~~~

Lỗi thiết kế:

1. Không đặt `USER`; nếu image nền không thay đổi danh tính, runtime có thể chạy UID 0.
2. `COPY . .` dễ đưa thêm file từ build context nếu không cấu hình `.dockerignore`.
3. `chmod -R 777` cho mọi tiến trình quyền ghi code/config, tạo cơ hội sửa nội dung khi workload bị xâm nhập.
4. Image chứa code có quyền ghi rộng nhưng lại không bảo đảm quyền trên **volume được mount ở runtime**.
5. Không có kế hoạch phân biệt đường dẫn chỉ đọc và đường dẫn ứng dụng cần ghi.

### 7.2. Mẫu cải thiện

~~~dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 \
       --create-home --home-dir /home/app --shell /usr/sbin/nologin app

WORKDIR /opt/orders
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt \
    && rm -f /tmp/requirements.txt \
    && install -d -o 10001 -g 10001 -m 0750 /var/lib/orders

COPY --chown=0:0 app.py /opt/orders/app.py
RUN chmod 0644 /opt/orders/app.py \
    && chmod 0755 /opt/orders

USER 10001:10001
EXPOSE 8080
CMD ["python", "/opt/orders/app.py"]
~~~

Giải thích:

- `groupadd`/`useradd` tạo ánh xạ tên tiện cho ứng dụng và công cụ, UID/GID số được khai báo tường minh.
- Python dependencies được cài khi còn quyền build phù hợp; ứng dụng chạy với UID/GID 10001.
- Code thuộc root, mode cho phép app đọc nhưng không ghi bằng quyền thường. Việc code root-owned **không cản** tiến trình UID 10001 đọc file `0644` khi các thư mục trên đường dẫn cho phép.
- `/var/lib/orders` thuộc 10001:10001, mode `0750`, dành cho dữ liệu runtime. Nếu được thay bằng volume, quyền trên mount phải được xử lý riêng.
- `USER 10001:10001` giúp bản image có danh tính mặc định rõ ràng; Kubernetes vẫn có thể ghi đè.

**Đặc điểm của mẫu:** Đây là ví dụ học quyền file, chưa phải Dockerfile production đầy đủ. Trong môi trường thật phải pin base image bằng digest đã kiểm chứng, quản lý dependency lock và hash, quét image/SBOM, tối ưu build context và bảo vệ registry. Các lệnh `groupadd`/`useradd` phụ thuộc base image; với `distroless`/`scratch` có thể chạy UID số mà không có các tiện ích đó, miễn runtime/ứng dụng tương thích.

### 7.3. Xác minh image ở môi trường Docker

~~~bash
docker build -t orders-permissions:lab .

# Không cần có username "app" để dùng UID/GID số
docker run --rm --entrypoint id orders-permissions:lab

# Kiểm tra metadata nếu image có lệnh stat và shell
docker run --rm --entrypoint sh orders-permissions:lab \
  -c "id; stat -c '%a %u:%g %n' /opt/orders /opt/orders/app.py /var/lib/orders"
~~~

Kỳ vọng: tiến trình chạy UID/GID 10001, code thuộc UID/GID 0 và `/var/lib/orders` thuộc 10001:10001. Nếu image tối giản không có `sh`, `id`, `stat`, không có nghĩa nó không có UID/GID; dùng công cụ debug thích hợp trong môi trường lab hoặc kiểm tra metadata image/Pod mà không sửa production container tùy tiện.

### 7.4. Runtime ghi đè USER của image

Docker có thể ghi đè user mặc định:

~~~bash
docker run --rm --user 12001:12001 --entrypoint id orders-permissions:lab
~~~

Lệnh trên yêu cầu tiến trình chạy bằng UID/GID 12001, **không tự chown** `/var/lib/orders` đã thuộc 10001. Kết quả dễ xảy ra: chương trình không còn quyền ghi dữ liệu nếu không có group/ACL phù hợp. Quyền thực tế phải xem cùng quyền của mount, không chỉ nhìn tham số `--user`.

## 8. Thực hành với volume: khi ownership tại runtime làm sai kỳ vọng

### 8.1. Bind mount và lỗi ghi file

Ví dụ với Linux host, thư mục thử nghiệm đã được tạo sẵn tại `$PWD/lab-data`. Thư mục thực tế có thể được tạo bằng UID/GID của developer; metadata phụ thuộc hệ điều hành và cơ chế ánh xạ.

~~~bash
mkdir -p lab-data

docker run --rm --user 10001:10001 \
  --mount "type=bind,src=$PWD/lab-data,dst=/var/lib/orders" \
  --entrypoint sh orders-permissions:lab \
  -c 'id; stat -c "%a %u:%g %n" /var/lib/orders; touch /var/lib/orders/test.txt'
~~~

Nếu thấy `Permission denied`, trước tiên kiểm tra owner/mode trên host và trong container. Tùy nền tảng Docker Desktop và user namespaces, số UID/GID có thể được ánh xạ; không suy luận chỉ từ tên người dùng hiển thị.

Một **hướng xử lý** ở môi trường lab là cấp ownership phù hợp cho thư mục dùng riêng bởi ứng dụng:

~~~bash
# Ví dụ chỉ dùng với thư mục lab-data do bạn chủ động tạo,
# trên Linux host mà bạn có quyền quản trị thư mục này.
sudo chown 10001:10001 lab-data
sudo chmod 0750 lab-data
~~~

**Không áp dụng đại trà** `chown -R`/`chmod -R` trên thư mục dữ liệu production, đặc biệt với hostPath, NFS hoặc PVC đang phục vụ nhiều Pod. Thao tác có thể đổi quyền ngoài ý muốn, gây downtime hoặc làm mất quyền truy cập của thành phần khác. Với volume chia sẻ, xem xét group/ACL hoặc cơ chế provisioning của storage.

### 8.2. Chia sẻ bằng GID thay vì mở quyền cho mọi người

Giả sử hai tiến trình cần cùng ghi thư mục `/shared`. Một thiết kế là:

~~~bash
# Minh họa cho thư mục do người thực hành sở hữu trong lab
chgrp 20001 shared
chmod 2770 shared
~~~

Mode `2770` cấp owner và group quyền `rwx`, chặn others, và đặt **setgid directory** để các entry mới thường thừa hưởng group `20001`. Nhưng nếu file mới được tạo với `umask 0077` thì group vẫn không có quyền đọc/ghi; cần xét `umask`, default ACL và hành vi ứng dụng. Group 20001 phải thực sự nằm trong các nhóm của tiến trình.

### 8.3. Không đồng nhất quyền mount với quyền ứng dụng

Một mount có thể từ chối ghi vì:

- Filesystem/mount là **read-only**, kể cả khi `ls -l` cho thấy `rwx`.
- ACL/SELinux/AppArmor hoặc export policy của NFS chặn thao tác.
- UID/GID bị remap khác dự đoán.
- Root filesystem cho phép ghi, nhưng path mount đến từ storage backend có chính sách riêng.
- Storage full, quota, inode hết cũng làm ghi thất bại, thường có **mã lỗi khác** `EACCES`.

Đừng dùng một giải pháp duy nhất cho mọi lỗi.

## 9. Kubernetes: runAsUser, runAsGroup, fsGroup và securityContext

Kubernetes cho phép cấu hình danh tính ở **Pod** và **container**. Các trường `runAsUser`/`runAsGroup` đặt ở container có thể ghi đè giá trị tương ứng tại Pod khi có cả hai. `fsGroup` là trường tại **Pod securityContext**, dành cho nhu cầu quyền volume.

| Trường | Vị trí điển hình | Ý nghĩa | Điều không tự thực hiện |
|---|---|---|---|
| `runAsNonRoot: true` | Pod hoặc container `securityContext` | Yêu cầu runtime không chạy tiến trình dưới UID 0 | Không tự tạo user, đổi owner file hoặc thu hẹp RBAC/network |
| `runAsUser: 10001` | Pod hoặc container | Đặt UID khi chạy tiến trình | Không tự thiết lập primary GID 10001 |
| `runAsGroup: 10001` | Pod hoặc container | Đặt primary GID khi chạy tiến trình | Không tự thay group owner của toàn bộ volume |
| `supplementalGroups: [20001]` | Pod | Bổ sung group cho tiến trình trong Pod | Không bảo đảm file/volume thuộc group đó |
| `fsGroup: 20001` | Pod | Dùng group cho truy cập volume, có thể áp ownership/permission ở volume được hỗ trợ | Không sửa toàn bộ filesystem image, không áp được cho mọi driver |
| `fsGroupChangePolicy: OnRootMismatch` | Pod | Có thể giảm chi phí đổi ownership trong một số trường hợp volume hỗ trợ | Không bảo đảm mọi CSI driver thực hiện `chown` theo cách kubelet |

### 9.1. Manifest Pod mẫu cho ứng dụng non-root

Giả sử image đã được build phù hợp với UID/GID 10001 và ứng dụng ghi dữ liệu vào `/var/lib/orders`. Đây là cấu hình **minh họa**; thay placeholder bằng digest được duyệt trước khi triển khai:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api-lab
  namespace: demo
  labels:
    app: orders-api
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.org/team/orders-api@sha256:<digest-duoc-duyet>
      ports:
        - containerPort: 8080
      securityContext:
        allowPrivilegeEscalation: false
        privileged: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: state
          mountPath: /var/lib/orders
        - name: temporary
          mountPath: /tmp
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 256Mi
  volumes:
    - name: state
      emptyDir:
        sizeLimit: 128Mi
    - name: temporary
      emptyDir:
        sizeLimit: 64Mi
~~~

**Đọc chính xác ý nghĩa cấu hình:**

1. `runAsUser`/`runAsGroup` đặt UID và primary GID của tiến trình. Khai báo `runAsNonRoot` giúp thể hiện và kiểm tra yêu cầu không dùng UID 0.
2. `fsGroup: 20001` cung cấp nhóm bổ sung và hỗ trợ quyền truy cập các volume phù hợp. Với `emptyDir` thông thường, Kubernetes hỗ trợ quyền volume; vẫn cần đọc lại metadata trong môi trường thực.
3. Ví dụ dùng `emptyDir` nên không khai báo `fsGroupChangePolicy`. Trường này **không có hiệu lực với các ephemeral volume như Secret, ConfigMap và emptyDir**. Với một số volume bền vững được kubelet quản lý ownership, có thể xét `fsGroupChangePolicy: OnRootMismatch` như một cách giảm chi phí xử lý quyền; hành vi CSI có thể khác.
4. Root filesystem chỉ đọc, còn hai `emptyDir` được dùng cho state và temporary data. `emptyDir` **không bền vững** sau khi Pod bị loại bỏ; không dùng cho dữ liệu cần lưu lâu dài.
5. `drop: ["ALL"]`, `allowPrivilegeEscalation: false` và `seccompProfile: RuntimeDefault` hỗ trợ giảm tác động nếu image chứa mã không được tin.
6. Ví dụ không mount service account token vì ứng dụng giả định không cần gọi Kubernetes API. Trong ứng dụng thực, nếu cần API thì phải cấu hình danh tính/RBAC tối thiểu.

### 9.2. Khác biệt quan trọng: runAsGroup và fsGroup

Giả sử trong container:

~~~text
id                 -> uid=10001 gid=10001 groups=10001,20001
file A             -> owner=0:10001  mode=0660
file B (volume)    -> owner=0:20001  mode=0660
file C             -> owner=0:0      mode=0600
~~~

Theo DAC cơ bản, tiến trình có thể đọc/ghi A qua primary group, B qua `fsGroup`/supplementary group và **không** đọc C nếu không có quyền bổ sung hoặc capability vượt DAC. `fsGroup` không khiến tiến trình “trở thành root”; nó cũng không vượt qua `0600` root-owned.

Đừng chỉ đặt `runAsUser` rồi giả định primary GID sẽ là cùng con số. Nếu không khai báo `runAsGroup`, trong một số cấu hình primary GID có thể còn là 0. Điều này làm tăng quyền đọc file thuộc group root khi mode cho phép; vì thế cần quan sát `id` **thực tế** và đặt primary group rõ ràng.

### 9.3. Supplemental groups có thể đến từ image

Kubernetes có thể kết hợp các supplementary group được khai báo trong Pod với nhóm lấy từ `/etc/group` trong image, tùy cơ chế và phiên bản cấu hình group policy. Điều này có thể làm danh sách nhóm của tiến trình **rộng hơn kỳ vọng từ YAML**.

Hãy kiểm tra nhóm thực chạy và, khi cluster hỗ trợ, cân nhắc chính sách supplemental groups hạn chế kiểu hợp nhất không mong muốn. Không nên suy luận toàn bộ nhóm chỉ từ `fsGroup`/`supplementalGroups` trong Pod spec.

### 9.4. PVC/CSI và fsGroupChangePolicy

Trên volume bền vững lớn, việc thay quyền đệ quy khi mount có thể tốn thời gian. `fsGroupChangePolicy: OnRootMismatch` yêu cầu kubelet cân nhắc đổi quyền khi metadata của thư mục root volume không khớp điều kiện kỳ vọng, **với loại volume mà kubelet phụ trách đổi ownership**. Trường này không có tác dụng với các ephemeral volume như `emptyDir`, Secret và ConfigMap.

Tuy nhiên:

- Một số CSI driver xử lý quyền tại mount, sử dụng cấu hình `fsGroupPolicy` hoặc tự áp dụng `fsGroup`; khi việc áp group đã được delegate cho driver, `fsGroupChangePolicy` không điều khiển chuỗi `chown` như trường hợp kubelet thực hiện.
- Với NFS hoặc storage có cơ chế quyền riêng, server/export policy và quy tắc mapping UID/GID có thể quyết định khả năng truy cập; có thể cần hướng dẫn của nhà cung cấp storage.
- Không ép `chown -R` trên một PVC dùng chung trong lúc nhiều Pod đang hoạt động. Thay đổi ownership có thể gây gián đoạn hoặc tạo race condition.
- Cần đo thời gian mount, quyền file mới tạo và hiệu ứng sau restart/migration của Pod, chứ không chỉ xác nhận YAML hợp lệ.

## 10. Secrets, ConfigMaps và quyền đọc trong container

Bảo mật secret không kết thúc ở việc dữ liệu nằm trong Kubernetes Secret hay external secret manager. Nếu tiến trình có quyền đọc file secret, **mã chạy dưới cùng danh tính của tiến trình đó cũng có thể đọc**. Do đó, ngay cả với `runAsNonRoot: true`, ứng dụng bị chiếm quyền vẫn có thể lấy secret cần cho hoạt động.

Các nguyên tắc:

- Không đưa credential vào `COPY`, layer, image history, Dockerfile `ARG`/`ENV` hoặc log build. Secret đã nằm trong layer không được loại bỏ an toàn chỉ bằng cách `rm` ở layer sau.
- Secret mount thường **read-only**; mode hiển thị phải phù hợp user/group đọc file. Trường `defaultMode` trong Secret volume đặt mode mặc định cho file được tạo, có thể ghi `0400` hoặc `0440` trong YAML (chú ý cú pháp bát phân), nhưng vẫn cần kiểm tra owner/group thực tế.
- `defaultMode: 0400` không bảo đảm tiến trình UID 10001 đọc được nếu file thuộc root và không có cơ chế ownership tương ứng.
- Không làm secret dễ đọc bằng `0644` chỉ để bỏ lỗi; hãy thiết kế file ownership, group và cơ chế mount đúng.
- `automountServiceAccountToken: false` nên dùng với Pod không cần gọi Kubernetes API; nếu phải dùng, giới hạn RBAC và vòng đời token.
- Cân nhắc thời hạn, rotation, quyền service account, phát hiện lộ secret và khả năng thu hồi.

Ví dụ ý tưởng về Secret volume (không chứa giá trị secret thật):

~~~yaml
volumes:
  - name: credentials
    secret:
      secretName: orders-client-credentials
      defaultMode: 0440
containers:
  - name: api
    volumeMounts:
      - name: credentials
        mountPath: /run/orders-secrets
        readOnly: true
~~~

Đây là **đoạn YAML minh họa**, không phải manifest Pod hoàn chỉnh. Việc ứng dụng UID 10001 có đọc được file hay không phụ thuộc ownership/group/`fsGroup` và xử lý volume trên cluster; phải kiểm tra thực tế. Trong trường hợp không phù hợp, xem xét cơ chế cấp phát secret được hỗ trợ thay vì bật đặc quyền hoặc mở quyền cho others.

## 11. Cơ chế kiểm soát ngoài bit rwx

Quyền theo mode là nền tảng nhưng chưa thể đại diện mọi quyết định của kernel:

| Cơ chế | Ảnh hưởng đến truy cập | Cần kiểm tra khi nào |
|---|---|---|
| POSIX ACL | Cấp quyền chi tiết ngoài owner/group/others; ACL mask có thể giảm quyền hiệu lực | `ls -l` có dấu `+`; mode trông phù hợp nhưng bị từ chối |
| Linux capabilities | Ví dụ `CAP_DAC_OVERRIDE` hoặc `CAP_DAC_READ_SEARCH` có thể vượt qua kiểm tra DAC tương ứng nếu được cấp và có hiệu lực | Chạy root/privileged hoặc container có capability bổ sung |
| SELinux/AppArmor | Chính sách MAC hạn chế hành vi ngay cả khi mode/owner cho phép | Có log denial từ LSM, đặc biệt trên host có SELinux enforcing |
| Mount flags | `ro`, `noexec`, `nosuid` và các tùy chọn khác giới hạn thao tác | File executable không chạy, filesystem có mode cho ghi nhưng mount read-only |
| User namespace/idmapped mount | Ánh xạ UID/GID khác nhau giữa container và host | Rootless runtime, userns-remap, container thấy owner “lạ” |
| Network filesystem | Quyền còn chịu ảnh hưởng server/export và identity mapping | PVC NFS hoặc driver remote storage từ chối `chown`/write |
| Kubernetes policy | Admission, Pod Security Standards hoặc runtime policy có thể chặn cấu hình privilege | Pod không được tạo hoặc bị policy từ chối trước khi chạy |

**Ví dụ quan trọng:** UID 0 với `CAP_DAC_OVERRIDE` có thể bỏ qua nhiều kiểm tra quyền DAC trong namespace/phạm vi tương ứng. Điều đó giải thích vì sao ứng dụng chạy root có thể “hết lỗi” dù file owner/mode vẫn sai — nhưng cách sửa ấy làm tăng rủi ro, đặc biệt nếu mount chứa dữ liệu nhạy cảm.

## 12. Quy trình chẩn đoán lỗi quyền theo bằng chứng

### Bước 1 — Xác định thao tác và mã lỗi

Từ log ứng dụng, cần ghi chính xác path, operation (open/read/write/create/rename/delete/execute) và lỗi:

| Dấu hiệu | Giả thuyết đầu tiên | Không được kết luận vội |
|---|---|---|
| `EACCES` / `Permission denied` | Thiếu quyền DAC/ACL/traverse hoặc bị chính sách bảo vệ từ chối | Không mặc định do thiếu `chmod 777` |
| `EPERM` / `Operation not permitted` | Hành động không cho phép bởi capability, ownership, policy hoặc filesystem | Không tự suy ra phải chạy `privileged` |
| `EROFS` / `Read-only file system` | Root filesystem/volume/mount được đặt chỉ đọc | `chown/chmod` sẽ giải quyết |
| `ENOENT` / `No such file or directory` | File/đường dẫn không tồn tại, lỗi symlink hoặc đường dẫn khác trong container | Luôn là lỗi quyền |
| `ENOSPC` / `No space left on device` | Dung lượng, quota hoặc inode đã hết | Lỗi UID/GID |

### Bước 2 — Xác định danh tính đang chạy

Nếu container có các tiện ích POSIX phù hợp và bạn có quyền kiểm tra:

~~~bash
id
umask
cat /proc/self/status
~~~

Trong `/proc/self/status`, chú ý các trường `Uid:`, `Gid:`, `Groups:` và `CapEff:`. Đây là thông tin của **tiến trình thực thi lệnh kiểm tra**; nếu ứng dụng có nhiều process hoặc tự đổi UID/GID, cần xem credential của đúng process gặp lỗi.

Ở Kubernetes, kiểm tra cấu hình trên API server (chỉ đọc):

~~~bash
kubectl get pod orders-api-lab -n demo -o yaml
kubectl describe pod orders-api-lab -n demo
kubectl exec -n demo orders-api-lab -c api -- id
~~~

`kubectl exec` cần quyền RBAC và tiện ích `id` có trong image. Với image tối giản không có lệnh, dùng log, process metadata và công cụ debug được tổ chức cho phép. Tránh gắn shell/root vào workload production chỉ để kiểm thử.

### Bước 3 — Xem owner/mode của file và tất cả thư mục tổ tiên

~~~bash
stat -c '%F %a %u:%g %n' /var /var/lib /var/lib/orders
stat -c '%F %a %u:%g %n' /var/lib/orders/state.json
namei -l /var/lib/orders/state.json
~~~

Lệnh `namei` có thể không được cài sẵn. Nếu file chưa tồn tại do lỗi tạo file, kiểm tra **thư mục cha** trước; `stat` vào file chưa có sẽ báo `ENOENT` là hành vi bình thường.

Cần phân biệt:

- Không đi qua được thư mục tổ tiên vì thiếu `x`.
- Không tạo được file vì thư mục đích thiếu `w+x`.
- Không sửa được file đang có vì owner/group/others hoặc ACL không cấp `w`.
- Không xóa được file dù mode file có `w` vì thư mục cha thiếu `w+x` hoặc có sticky bit.

### Bước 4 — Xác định mount và bảo vệ bổ sung

Trong môi trường thử nghiệm, tùy image và quyền được cấp:

~~~bash
cat /proc/self/mountinfo
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

Với Linux host có công cụ phù hợp, xem ACL bằng `getfacl`; với hệ thống SELinux xem audit denial do host cung cấp. Không nên tự thay label của hostPath hoặc tắt SELinux/AppArmor để xử lý nhanh một lỗi quyền.

Ở Kubernetes, xem `volumes`, `volumeMounts`, `securityContext` và đặc tính PV/PVC/CSI; việc có `fsGroup` trong Pod spec không thay cho quan sát filesystem.

### Bước 5 — Chọn thay đổi nhỏ nhất và kiểm chứng

Ví dụ quyết định:

| Nguyên nhân xác minh được | Hướng giải quyết | Kiểm tra sau sửa |
|---|---|---|
| File trong image thuộc root, app cần **đọc** | Cấp mode `0644` hoặc group đọc phù hợp | App đọc được; không thể ghi code |
| Directory dữ liệu image root-owned, app cần ghi | Tạo/chown **đúng directory** ở build stage; mode `0750` hoặc tối thiểu cần thiết | App ghi được dữ liệu, code vẫn chỉ đọc |
| Bind mount host không trùng UID/GID | Điều chỉnh host ownership/ACL trong phạm vi riêng hoặc ánh xạ user phù hợp | Cả host và container truy cập theo đúng vai trò |
| Volume nhóm chia sẻ không đúng | Xác minh driver, dùng group/`fsGroup` hoặc provisioning phù hợp | Group có quyền cần thiết, others không được mở quyền |
| Root filesystem chỉ đọc nhưng app ghi cache | Cấp `emptyDir` chỉ tại path cache; giới hạn tài nguyên | App hoạt động, các path khác vẫn chỉ đọc |
| Secret file chỉ root đọc, app non-root cần dùng | Cấp theo nhóm/owner đúng cách và mode tối thiểu qua cơ chế mount | Đúng app đọc được, tiến trình khác không có quyền thừa |
| LSM hoặc ACL từ chối | Chỉnh đúng policy/ACL sau khi điều tra denial | Hết lỗi mà không bỏ bảo vệ hệ thống |

Sau sửa cần kiểm thử **hoạt động ứng dụng** cùng khả năng từ chối: UID không được cấp phải không đọc/ghi được những file bảo vệ. Một phép thử chỉ chứng minh “app chạy được” vẫn chưa đủ đánh giá least privilege.

## 13. Bài thực hành có hướng dẫn: từ lỗi quyền đến cấu hình đúng

Các bài lab chỉ thao tác trong môi trường dùng riêng và dữ liệu giả. Không mount host path nhạy cảm, không dùng production secret hoặc đổi quyền trên thư mục chia sẻ của người khác.

### Lab A — Dự đoán quyền theo mode

Giả sử:

~~~text
/srv/                         root:root       0755
/srv/orders/                  10001:20001     0750
/srv/orders/report.csv        10001:20001     0640
/srv/orders/inbox/            10001:20001     2770
~~~

Ba tiến trình:

- **P1:** UID 10001, GID 10001.
- **P2:** UID 10002, GID 30000, supplementary group 20001.
- **P3:** UID 10003, GID 30000, không có group 20001.

Trả lời:

1. P1 và P2 có đọc được `report.csv` không? P3 có biết file tồn tại nếu đã có đường dẫn không?
2. P2 có sửa được `report.csv` không? Có tạo được file mới trong `inbox` không?
3. P1 có xóa được `report.csv` nếu `/srv/orders` là `0750` không?
4. Nếu P2 tạo file trong `inbox` với `umask 0077`, P1 có chắc chắn đọc được file mới không?

**Gợi ý đáp án:** P1 đọc/ghi report theo owner; P2 chỉ đọc report theo group; P3 không có quyền `x` đi qua `/srv/orders` nên không truy cập theo đường dẫn này. P2 không sửa report `0640` nhưng có thể tạo entry trong `inbox` nhờ group `rwx`. P1 có quyền `w+x` trên `/srv/orders` nên có thể xóa entry report, giả sử không có ràng buộc bổ sung. File mới từ P2 có thể nhận group 20001 nhờ setgid, nhưng `umask 0077` thường làm file chỉ owner đọc/ghi, nên **P1 không chắc đọc được**.

### Lab B — Đọc trước khi sửa

Trong container lab có shell và stat:

~~~bash
id
umask
stat -c '%a %u:%g %n' /opt/orders /opt/orders/app.py /var/lib/orders
touch /var/lib/orders/probe.txt
stat -c '%a %u:%g %n' /var/lib/orders/probe.txt
~~~

Nếu `touch` thất bại, ghi lại lỗi và phân tích theo Bước 1–4 ở phần trước. Nếu thành công, xem group/mode của file mới có phù hợp chính sách chia sẻ không. Xóa file probe khi kết thúc lab và đảm bảo nó không chứa dữ liệu quan trọng.

### Lab C — So sánh ba cách cấu hình danh tính

So sánh ba phương án với cùng image:

| Phương án | Credential tiến trình | Kỳ vọng khi dữ liệu volume thuộc 10001:10001 mode `0750` |
|---|---|---|
| A — Dùng `USER 10001:10001` trong image | 10001:10001 | Có thể ghi nếu mount không thay đổi owner/mode và policy không chặn |
| B — Ghi đè `--user 12001:12001` | 12001:12001 | Không ghi được theo DAC cơ bản nếu không có group/ACL cho phép |
| C — Pod `runAsUser: 12001` + `fsGroup: 10001` | UID 12001, có thể thuộc group 10001 | Có thể qua group **nếu** directory cho group `w+x` và volume driver hỗ trợ; `0750` không cho group ghi |

**Điểm phân biệt:** Ở C, bổ sung group chỉ cho phép theo **group bits**, mà mode `0750` là `r-x` đối với group; do đó chỉ thêm `fsGroup` **vẫn chưa đủ quyền ghi**. Cần thiết kế lại owner/mode hoặc volume provisioning trong giới hạn nhỏ nhất.

### Lab D — Tư duy bảo mật khi đổi UID/GID

Đội phát triển đề xuất: “Để mọi Pod dùng root, vì CSI volume không cho UID 10001 ghi.” Hãy thiết kế cách xử lý thay thế với ít nhất ba phương án:

1. Chứng minh lỗi ở DAC hay driver; kiểm tra PV/PVC, `fsGroupPolicy`, ownership, mount.
2. Nếu storage hỗ trợ, dùng `fsGroup`, nhóm phối hợp và mode phù hợp; đánh giá ảnh hưởng lên workload hiện có.
3. Nếu backend yêu cầu provisioning riêng, chuẩn hóa việc tạo volume/owner bằng cơ chế quản trị được phê duyệt.
4. Nếu cần init container sửa quyền, giới hạn đúng volume/path, quyền và thời điểm, kiểm soát race, đo thời gian, không chạy root rộng cho ứng dụng chính.

Phương án được chấp nhận cần ghi rõ **thay đổi nào đã giúp ghi được** và **quyền nào còn được giới hạn sau sửa**.

## 14. Các lỗi tư duy thường gặp

| Nhận định sai | Phân tích đúng |
|---|---|
| “Username `app` giống nhau nên hai image có cùng quyền.” | Kernel dùng UID/GID số và các mapping namespace; tên có thể ánh xạ khác nhau. |
| “Đổi `USER` trong Dockerfile là các file sẽ tự thuộc user mới.” | `USER` thay danh tính lệnh/tiến trình; ownership file cũ không tự đổi. |
| “`runAsUser` là đủ, không cần nghĩ tới nhóm.” | Primary/supplementary groups có thể quyết định việc đọc/ghi; nên đặt và quan sát `runAsGroup`. |
| “`fsGroup` chữa được mọi lỗi volume.” | Hiệu lực phụ thuộc volume type, CSI và quyền thực tế; không sửa toàn bộ image filesystem. |
| “File mode `0644` thì app luôn đọc được.” | Thiếu `x` trên thư mục cha, ACL/LSM hoặc mount policy có thể từ chối. |
| “File `0444` không ai xóa được.” | Xóa entry phụ thuộc quyền thư mục cha và ràng buộc bổ sung. |
| “`chmod 777` an toàn nếu chạy trong container.” | Workload khác hoặc tiến trình bị chiếm quyền có thể ghi nội dung có giá trị trong mount chia sẻ. |
| “Không có UID 0 thì không thể bị lạm dụng.” | Secret, network, RBAC, Linux capabilities và đường ghi còn quyết định hậu quả. |
| “Read-only root filesystem có nghĩa không ghi được đâu cả.” | Volume/`emptyDir` được mount có thể vẫn ghi; điều này thường cần cho ứng dụng. |
| “Dockerfile đã `chown` nên PVC chắc chắn đúng owner.” | Metadata của volume được mount có thể che khuất directory đã chuẩn bị trong image. |
| “Chạy root hết `Permission denied` nên đó là cách sửa tốt nhất.” | Root/capability có thể vượt DAC trong một số tình huống, nhưng tăng blast radius và che giấu cấu hình sai. |

## 15. Checklist triển khai và đánh giá

- [ ] Xác định UID, primary GID, supplementary groups mà **process thật** sử dụng; không chỉ dựa vào tên user hoặc Dockerfile.
- [ ] Chạy ứng dụng non-root khi tương thích, tránh cấp `privileged` và capability không cần.
- [ ] Chỉ định rõ thư mục nào được đọc, thực thi, ghi; không mở quyền ghi lên code/config không cần thay đổi.
- [ ] Áp `COPY --chown`, `install -d -m -o -g` hoặc cơ chế build tương đương đúng nơi; bảo đảm cách viết không phụ thuộc username không tồn tại.
- [ ] Kiểm tra owner/mode và traverse `x` của **toàn bộ đường dẫn**, xét ACL và `umask` khi cần.
- [ ] Tách filesystem image và volume mount; xác minh metadata volume thực tế khi deploy.
- [ ] Với Kubernetes, khai báo `runAsNonRoot`, `runAsUser`, `runAsGroup`, `fsGroup` nếu phù hợp và hiểu giới hạn hỗ trợ của CSI.
- [ ] Secret chỉ được đọc bởi đúng identity/nhóm cần thiết; không nhúng secret vào image hay mở quyền `others` để sửa lỗi.
- [ ] Kết hợp `readOnlyRootFilesystem`, mount ghi tách biệt, seccomp, giảm capabilities, RBAC và network policy theo kiến trúc thực.
- [ ] Kiểm tra hành vi khi Pod restart, đổi node, thay image và mount PVC hiện có; tránh cấu hình chỉ hoạt động ở máy phát triển.
- [ ] Có log/telemetry để phát hiện hành vi đọc file nhạy cảm hoặc ghi file lạ sau khi workload bị xâm nhập.
- [ ] Khi gặp lỗi quyền, lưu **bằng chứng** (UID/GID, mode, mount, operation, errno) trước khi đề xuất thay đổi; thử nghiệm rằng quyền không cần thiết vẫn bị từ chối sau sửa.

## 16. Tổng kết

**UID/GID là danh tính số; ownership và mode là thuộc tính của file/thư mục; quyền hiệu lực là kết quả kiểm tra giữa hai phía ấy trong ngữ cảnh kernel, mount và chính sách hệ thống.** Đổi tiến trình sang non-root là bước giảm rủi ro quan trọng, nhưng nếu không thiết kế quyền file và volume đi cùng, ứng dụng có thể không vận hành được; nếu chữa lỗi bằng quyền quá rộng, mục tiêu bảo mật ban đầu bị phá vỡ.

Trong DevSecOps container security, quản lý quyền phải xuyên suốt **build image → phân phối image có thể kiểm chứng → triển khai Pod → gắn volume và secret → theo dõi runtime**. Cần khóa quyền theo **đúng đường dẫn và đúng danh tính**, kiểm tra trạng thái thực khi chạy và gắn các phát hiện bất thường với kế hoạch ứng phó sự cố. Đây là nền tảng để học tiếp Linux capabilities, seccomp, Pod Security Standards, secrets và bảo vệ workload nhiều lớp.

## Tài liệu tham khảo để đối chiếu khi thực hành

1. [Linux man-pages — credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html): real/effective/saved UID/GID, filesystem IDs và supplementary groups.
2. [Linux man-pages — inode(7)](https://man7.org/linux/man-pages/man7/inode.7.html): ownership, mode, permission bits và các bit đặc biệt của inode.
3. [Linux man-pages — path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html): cách kernel duyệt thành phần đường dẫn, quyền `x` trên thư mục.
4. [Linux man-pages — umask(2)](https://man7.org/linux/man-pages/man2/umask.2.html): nguyên lý tạo mode khi tạo file/thư mục.
5. [Dockerfile reference — USER và COPY](https://docs.docker.com/reference/dockerfile/): cách đặt user/group và owner file trong image.
6. [Docker — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): quan hệ host path và container filesystem, quyền khi mount.
7. [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsUser`, `runAsGroup`, `fsGroup`, quyền volume và security context.
8. [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): mô hình volume bền vững và tương tác CSI.
9. [Kubernetes — Distribute Credentials Securely Using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/): mount secret và quyền đọc file.
10. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): nguyên tắc giảm quyền và các lớp bảo vệ container.

> **Phạm vi kiểm chứng:** Lệnh thực hành được minh họa cho Linux/Docker/Kubernetes thông dụng. Hành vi ACL, user namespace, rootless runtime, CSI, hệ điều hành host, base image và Kubernetes version có thể khác nhau; xác minh bằng tài liệu và kết quả thực tế trên môi trường được phép sử dụng trước khi thay quyền trong sản xuất.
