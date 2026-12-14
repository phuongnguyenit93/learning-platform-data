# Quyền volume và dữ liệu khi dùng rootless

## 1. Bài toán: rootless an toàn hơn nhưng dữ liệu vẫn cần quyền đúng

Một container chạy **rootless** không nhất thiết có quyền root trên host. Đây là lợi ích quan trọng khi giảm thiểu hậu quả của lỗi ứng dụng hoặc lỗ hổng runtime. Tuy nhiên, bảo mật dữ liệu không chỉ phụ thuộc vào việc daemon có chạy dưới UID 0 hay không. Một ứng dụng vẫn phải đọc cấu hình, ghi database, chia sẻ cache, lưu artifact và sử dụng persistent volume. Mỗi thao tác trên dữ liệu đi qua nhiều lớp: **UID/GID của process → user namespace → mount → filesystem/ACL/LSM → thiết bị hoặc storage backend**.

Một tình huống điển hình:

- Developer `alice` có UID 1000 trên host và chạy Docker/Podman rootless.
- Container dùng user namespace, trong đó UID 0 có thể ánh xạ thành host UID 1000; một UID 10001 có thể ánh xạ thành subordinate UID 241072.
- Thư mục `/home/alice/project-data` trên host thuộc UID 1000 với quyền `0700`.
- Ứng dụng chạy bằng container UID 10001 và được bind-mount thư mục đó.
- Ứng dụng báo `Permission denied` dù `alice` có thể đọc/ghi thư mục bình thường trên host.

Đây có thể là hành vi **đúng của cơ chế bảo vệ**, không phải lỗi rootless. Nếu giải quyết bằng `chmod -R 777`, mount toàn bộ home directory hoặc chuyển daemon thành rootful, đội vận hành có thể loại bỏ lớp bảo vệ đáng lẽ phải duy trì.

Trong chương **Chạy rootless** của **DEVSECOPS_CONTAINER_SECURITY**, bài học này đi sâu vào **quyền volume và dữ liệu khi dùng rootless**, gắn với mục tiêu bảo mật container xuyên suốt build image, phân phối qua registry, giới hạn đặc quyền Linux, cấu hình Pod/Kubernetes, bảo vệ secrets, giám sát runtime và ứng phó sự cố.

### Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

1. Giải thích tại sao “rootless”, “non-root”, “file owner” và “quyền truy cập volume” là các thuộc tính khác nhau.
2. Đọc UID/GID mapping và suy ra quyền trên backing filesystem của host.
3. Phân biệt bind mount, named volume, tmpfs, container writable layer, Kubernetes volume/PVC và storage từ xa.
4. Chẩn đoán lỗi owner, mode, ACL, supplementary groups, SELinux/AppArmor và mount read-only.
5. Lựa chọn cách cấp quyền tối thiểu mà không dùng `chmod 777` hoặc đặc quyền host.
6. Nhận diện khi nào idmapped mounts, Podman `keep-id`, `:U`, `:z/:Z`, Kubernetes `fsGroup` hoặc CSI driver thực sự có ích.
7. Thiết kế backup/restore và migration dữ liệu không làm hỏng ownership khi subordinate ranges hoặc host thay đổi.
8. Thực hành trên dữ liệu giả có phạm vi hẹp, ghi bằng chứng, đề xuất kiểm soát và quy trình ứng phó sự cố.

## 2. Mô hình quyền: process nhìn một UID, host có thể thấy UID khác

### 2.1. User namespace và subordinate ID

Rootless container engine thường dùng Linux **user namespaces** để ánh xạ danh tính. Linux lưu bản đồ này tại:

- `/proc/<pid>/uid_map`: chuyển đổi UID giữa user namespace của process và namespace cha.
- `/proc/<pid>/gid_map`: chuyển đổi GID theo cơ chế tương ứng.
- `/etc/subuid` và `/etc/subgid`: nguồn phân bổ các dải subordinate ID trên nhiều bản phân phối.

Ví dụ người dùng host có UID/GID 1000, được cấp subordinate IDs bắt đầu từ 231072:

~~~text
# Các dòng minh họa, không phải cấu hình của mọi runtime
/etc/subuid: alice:231072:65536
/etc/subgid: alice:231072:65536

# Nội dung mô phỏng /proc/self/uid_map và gid_map:
         0       1000          1
         1     231072      65536
~~~

Ba cột của mapping lần lượt là **ID bắt đầu bên trong**, **ID bắt đầu ở namespace cha** và **số lượng ID liên tiếp**. Với ví dụ này:

| ID trong container | ID tương ứng ở namespace cha/host trong ví dụ | Ý nghĩa |
|---:|---:|---|
| 0 | 1000 | Container root mang danh tính host user `alice` |
| 1 | 231072 | Bắt đầu subordinate range |
| 1000 | 232071 | 231072 + (1000 − 1) |
| 10001 | 241072 | 231072 + (10001 − 1) |
| 65536 | 296607 | Cuối đoạn subordinate 65536 ID |
| 65537 | Không được ánh xạ | Không thể suy ra một host ID bằng bảng này |

Để tính một ID nằm trong đoạn ánh xạ:

\[
\mathrm{outsideID}=\mathrm{outsideStart}
+(\mathrm{insideID}-\mathrm{insideStart})
\]

Nếu user namespace **lồng nhau**, cột “outside” trỏ tới namespace cha trực tiếp; muốn biết ID trong initial user namespace của host cần ghép nhiều lần ánh xạ. Không coi mọi bảng `uid_map` là quan hệ trực tiếp với host UID.

### 2.2. rootless engine khác non-root application

| Kiểu triển khai | Engine/daemon | UID/GID của application | Kết luận về volume |
|---|---|---|---|
| Rootless Docker/Podman, app UID 0 trong userns | User không đặc quyền trên host | Thường được ánh xạ về UID của user host, tùy cấu hình | Có thể đọc các file mà user host được phép đọc nếu volume được mount |
| Rootless engine, app UID 10001 trong userns | User không đặc quyền trên host | Có thể ánh xạ sang subordinate ID riêng | Quyền file host UID 1000 không tự áp cho host UID 241072 |
| Rootful engine, app `USER 10001`, không có remap | Engine có quyền host | UID có thể vẫn là 10001 trong host namespace | Non-root không tự có UID mapping |
| Rootful Docker với `userns-remap` | Daemon vẫn chạy đặc quyền | Process UID được remap | Khác rootless daemon, dù volume có thể chịu bài toán tương tự |
| Kubernetes Pod `runAsNonRoot: true` | Phụ thuộc kubelet/runtime | Non-root trong Pod | Không chứng minh đã bật Pod user namespace hay daemon rootless |

**Bài học quan trọng:** user namespace giảm một số đặc quyền host, nhưng nếu owner của một dữ liệu trên host đúng bằng host UID mà container process được ánh xạ đến, process có thể có quyền owner với dữ liệu đó. Rootless **không** tự bảo vệ file của chính người dùng đang vận hành engine.

### 2.3. Đọc bằng chứng trước khi sửa permission

~~~bash
# Trong container đang được kiểm tra:
id
cat /proc/self/uid_map
cat /proc/self/gid_map
grep -E '^(Cap(Prm|Eff|Bnd)|NoNewPrivs):' /proc/self/status
~~~

Các lệnh đọc đúng **process đang chạy shell**, không tự mô tả mọi process khác nếu image có nhiều daemon hoặc helper với UID/GID khác nhau. Với dịch vụ quan trọng, lấy thông tin process mục tiêu hoặc PID cụ thể và lưu container ID/image digest.

## 3. Ranh giới bảo vệ dữ liệu: có mount thì mới tiếp cận được đường dẫn

Một container rootless không tự nhìn thấy tất cả filesystem host. Runtime định nghĩa **mount namespace**, root filesystem của image và danh sách mounts cấp cho container. Khi host path được bind-mount, đường dẫn đó trở thành một tài sản mà tiến trình container có thể tiếp cận theo các cơ chế quyền còn lại.

~~~mermaid
flowchart TB
    U["Host user: UID 1000"] --> RT["Rootless runtime"]
    MAP["UID/GID mapping + user namespace"] --> PROC["Container process UID 0 / 10001"]
    RT --> PROC
    DATA["Host /home/alice/project-data"] --> M["Bind mount / volume mount"]
    PROC --> M
    M --> DAC["Owner/group/mode + ACL"]
    DAC --> LSM["SELinux/AppArmor + mount flags"]
    LSM --> FS["Backing filesystem / storage"]
    R["Read-only mount"] -.-> M
    B["Backup + encryption + audit"] -.-> FS
~~~

Một truy cập bị từ chối có thể do **bất kỳ lớp nào**. Sửa đúng một lớp không có nghĩa các lớp khác mất hiệu lực.

Các thành phần cần phân biệt:

- **Mount namespace:** container được trình bày những mount points nào?
- **User namespace:** process/mount nhìn ID và capabilities theo phạm vi nào?
- **DAC/ACL:** host filesystem cho phép UID/GID số thực hiện thao tác nào?
- **Mount options:** filesystem/mount có read-only, `noexec`, `nosuid` hoặc idmapped policy không?
- **LSM:** AppArmor/SELinux có chặn path/type/operation hay không?
- **Storage backend:** driver, NFS, SMB, CSI hoặc object storage có lớp xác thực/ACL riêng không?
- **Cgroups và quota:** dữ liệu có ghi được nhưng hết dung lượng hoặc inode không?

Vì vậy một lỗi ghi có thể xuất phát từ `Read-only file system`, `Permission denied`, `No space left on device` hoặc giới hạn backend; những lỗi này không nên bị gộp thành “container thiếu root”.

## 4. Quyền Linux DAC: mode, nhóm, ACL và thư mục cha

### 4.1. File permission khác directory permission

Trong Linux DAC truyền thống, `rwx` của file và directory mang ý nghĩa khác nhau:

| Loại đối tượng | `r` | `w` | `x` |
|---|---|---|---|
| File | Đọc nội dung | Sửa nội dung nếu các điều kiện khác cho phép | Thực thi theo chính sách áp dụng |
| Thư mục | Liệt kê tên entry | Tạo/xóa/đổi tên entry khi kết hợp quyền phù hợp | Traverse/search để tới entry |

Một file `0644` nằm trong directory `0700` vẫn có thể **không đọc được** bởi process thiếu quyền đi qua thư mục cha. Chỉ kiểm tra `ls -l file.txt` là chưa đủ; cần kiểm tra từng thành phần của đường dẫn.

Ví dụ:

~~~bash
stat -c '%u:%g %a %n' /path/to/data
namei -l /path/to/data/config.json
getfacl /path/to/data/config.json
~~~

Các công cụ `namei`/`getfacl` có thể chưa được cài; không thêm package vào production image chỉ để chạy những lệnh này. Đội platform có thể thu kết quả từ môi trường debug được phê duyệt. Cần tránh in nội dung secrets khi chỉ định kiểm tra metadata.

### 4.2. Supplementary groups và ACL

Process có primary GID và có thể có **supplementary groups**. Nếu một volume thuộc group cho phép đọc/ghi, ứng dụng có thể truy cập nhờ group membership mà không cần đổi toàn bộ owner.

POSIX ACL hỗ trợ cấp quyền riêng cho một UID/GID cụ thể. Ví dụ, trên thư mục lab do người dùng sở hữu:

~~~bash
setfacl -m u:241072:rx /path/to/lab-data
setfacl -m u:241072:r-- /path/to/lab-data/note.txt
getfacl /path/to/lab-data/note.txt
~~~

UID `241072` là ID từ **mapping giả định** ở phần trước, **không phải** UID phù hợp với mọi rootless runtime. ACL thực tế phụ thuộc ACL mask, hệ thống tệp, mount và các chính sách khác. Phải tính ID host từ mapping thật trước khi cấp quyền.

Không cấp ACL vào file thuộc một người dùng khác, không tự đổi quyền dữ liệu production và không dùng ACL cho một dải subordinate ID nếu không có inventory để bảo đảm nó không bị cấp lại cho principal khác.

### 4.3. Các mode đặc biệt

- **setgid trên directory:** có thể giúp entry mới kế thừa GID của directory, hữu ích cho hợp tác theo nhóm, nhưng vẫn cần mapping GID và quyền thực tế phù hợp.
- **sticky bit:** thường xuất hiện ở thư mục chung như `/tmp`; ảnh hưởng việc xóa/đổi tên entry, không đồng nghĩa mọi user có quyền đọc file của nhau.
- **umask:** ảnh hưởng permission mặc định của file/directory mới, không sửa owner và không tạo thêm quyền trong ACL/mount.
- **setuid/setgid executable:** liên quan thay đổi effective identity khi thực thi theo điều kiện kernel; không phải công cụ sửa lỗi volume. Với rootless và no-new-privileges, ngữ nghĩa còn chịu nhiều hạn chế.

Không suy luận rằng một process có `CAP_CHOWN` trong user namespace có thể đổi owner thành bất kỳ host UID nào. Capability phải được kiểm tra trong phạm vi user namespace thích hợp, và ID đích phải ánh xạ hợp lệ.

## 5. Các loại dữ liệu và cách lưu khi chạy rootless

| Loại lưu trữ | Đặc trưng | Vòng đời và quyền | Lưu ý bảo mật |
|---|---|---|---|
| **Image layers** | Nội dung image gần như bất biến khi container chạy, thường qua overlay/snapshotter | Rootless storage quản lý mapping/xattr/driver | Không nhúng secret hoặc dữ liệu cần ghi vào image |
| **Writable container layer** | Thay đổi do container tạo trên rootfs | Thường mất khi container bị xóa; không là persistent store tin cậy | Không đặt database quan trọng ở đây |
| **Bind mount** | Host path được đưa vào container | Owner/mode/ACL/LSM của host tiếp tục quan trọng | Dễ lộ host files nếu mount quá rộng |
| **Named volume** | Runtime quản lý một vùng dữ liệu độc lập khỏi container | Dữ liệu có thể tồn tại khi container bị xóa; ownership phụ thuộc engine/mapping | Cần backup/retention, không coi tự động được mã hóa |
| **tmpfs** | File tạm trong bộ nhớ/được quản lý theo mount | Dữ liệu không phải bền vững, chịu memory/quota policies | Phù hợp scratch/secrets ở điều kiện thích hợp |
| **Kubernetes emptyDir** | Volume sống theo vòng đời Pod | Có thể tồn tại qua container restart nhưng mất khi Pod bị loại bỏ | Cần sizeLimit/resource quản trị; không là PVC |
| **Kubernetes PVC/CSI** | Storage do cluster/driver cung cấp | Tùy StorageClass, access mode, driver và policy | `fsGroup`/userns/SELinux/idmap không phải luôn tương đương |
| **NFS/SMB/remote storage** | Permission còn do server/credential quyết định | Mapping số UID/GID hoặc identity của backend có thể không khớp | Có thể có root_squash, ACL và semantic khác local filesystem |

Không nên dùng cùng một giải pháp permission cho mọi loại volume. Rootless Docker named volume, NFS export và Kubernetes Secret projection có cơ chế hoàn toàn khác nhau.

## 6. Bind mount rootless: hiểu chính xác kết quả Permission denied

### 6.1. Ví dụ với UID/GID mapping

Giả sử:

~~~text
Host: user alice = 1000:1000
Container UID 0   -> host UID 1000
Container UID 10001 -> host UID 241072
Host directory: owner 1000:1000, mode 0700
Host file:      owner 1000:1000, mode 0600
Mount: readonly
~~~

Khi bind-mount thư mục vào `/data`:

- Process container UID 0 được ánh xạ về host UID 1000: theo DAC có quyền owner để đọc file `0600`, nếu các lớp mount/LSM không chặn.
- Process container UID 10001 được ánh xạ thành host UID 241072: không có quyền traverse directory `0700` của UID 1000 và không được đọc file `0600`.
- Nếu mount **read-only**, ngay cả process có quyền owner trên host cũng không được ghi qua mount đó.
- Nếu SELinux/AppArmor chặn đọc, mapping UID/GID đúng vẫn chưa đủ.

Nhìn từ host, không có sự kiện “container root trở thành host root”. Process chỉ truy cập theo danh tính được ánh xạ và những quyền được cấp.

### 6.2. Bind mount read-only giảm khả năng sửa, không che dữ liệu

Ví dụ Docker:

~~~bash
docker run --rm --network none \
  --mount "type=bind,src=$LAB_DIR,dst=/data,readonly" \
  --cap-drop ALL --security-opt no-new-privileges \
  alpine:3.20 sh -c 'id; ls -ln /data; cat /data/note.txt'
~~~

Đoạn này chỉ dùng khi `LAB_DIR` đã được tạo trong **lab riêng**; không mount đường dẫn tùy ý lấy từ input không tin cậy. Tùy image/runtime, file có thể đọc được hoặc bị từ chối theo mapping đã mô tả.

Read-only mount ngăn ghi lên backing directory qua mount đó theo semantics hệ thống, nhưng process **vẫn có thể đọc và gửi dữ liệu ra ngoài** nếu được phép mạng. Bảo vệ secret cần giảm khả năng mount, hạn chế quyền đọc và egress, không chỉ đặt `readonly`.

### 6.3. Tránh mount nguyên home directory

Một lệnh như bind-mount toàn bộ `$HOME` vào container không tin cậy có thể vô tình cấp quyền truy cập:

- SSH keys hoặc credential helpers.
- Kubernetes kubeconfig, cloud credentials và API tokens.
- Mã nguồn, config kết nối database, cache chứa secret.
- Socket runtime hoặc tệp cấu hình nhạy cảm.

Nguyên tắc là chỉ mount **đúng directory hoặc tệp nghiệp vụ**, với quyền read-only khi có thể; giữ secrets tách biệt, không dùng rootless như biện pháp thay thế data minimization.

## 7. Cấp quyền tối thiểu: chọn đúng giải pháp

Khi ứng dụng non-root không ghi được vào bind mount, hãy ưu tiên các hướng theo thứ tự:

1. **Xác nhận yêu cầu ghi có cần thiết:** chuyển log sang stdout/stderr, cache sang tmpfs hoặc dùng scratch volume riêng.
2. **Chỉ định directory riêng cho ứng dụng:** dữ liệu của một workload không nên nằm chung với home/credential directory của người vận hành.
3. **Dùng UID/GID và group membership đúng:** tính host ID thực, cấp ownership/group/ACL phù hợp cho path được phép.
4. **Sử dụng volume do runtime quản lý:** khi không cần truy cập trực tiếp từ host hoặc dữ liệu độc lập với workspace.
5. **Dùng mount ID mapping nếu hỗ trợ:** cho phép trình bày ownership phù hợp mà không `chown` hàng loạt.
6. **Kiểm tra LSM và storage backend:** sửa SELinux label/AppArmor policy hoặc CSI ownership hợp lệ.
7. **Đánh giá lại thiết kế:** khi hai workload không tin cậy đòi cùng một vùng ghi, nên tách bằng API/object storage thay vì chia sẻ filesystem thô.

Những giải pháp cần tránh:

- `chmod -R 777` trên thư mục quan trọng.
- `chown -R` lên dữ liệu dùng chung mà chưa xác định range/mount.
- Chạy daemon rootful hoặc container `--privileged` để chữa lỗi file permission.
- Tắt SELinux/AppArmor ở node.
- Cho application container điều khiển rootless Docker/Podman socket.
- Bật writable hostPath chứa file cấu hình hoặc runtime state không cần thiết.

### 7.1. Phân tích quyền bằng một bảng quyết định

| Mục tiêu | Giải pháp ưu tiên | Khi nào cần thêm review? |
|---|---|---|
| Đọc file config tĩnh | Bind mount đúng file, `readonly`, owner/group đủ quyền | Nếu file chứa credential hoặc nhiều tenant |
| Ghi log | stdout/stderr và centralized logging | Nếu app cũ chỉ ghi file, cần volume scratch và quota |
| Lưu database lâu dài | Named volume/PVC có backup, quota và encryption policy | Khi di chuyển host hoặc dùng network filesystem |
| Dùng cache ngắn hạn | tmpfs/emptyDir hoặc named volume tùy yêu cầu | Nếu dữ liệu nhạy cảm hoặc bộ nhớ lớn |
| Chia sẻ dữ liệu giữa nhiều user host | API, object storage hoặc ACL/group quản lý tập trung | Nếu subordinate ranges khác nhau hoặc có tenant không tin cậy |
| Cho app đọc secret | Secret manager/volume có permission hẹp và vòng đời rõ | Nếu mounted file có thể bị lộ qua logging/backup |

## 8. Named volume: thuận tiện nhưng không tự giải mọi bài toán quyền

Named volume do engine quản lý, thường có vòng đời độc lập với một container cụ thể. Với rootless runtime, dữ liệu volume được lưu dưới phạm vi storage của user vận hành engine hoặc plugin được cấu hình, không đồng nghĩa mọi file có owner là UID/GID mà ứng dụng dự kiến.

### 8.1. Kiểm tra bằng Docker

~~~bash
docker volume create rootless-data-demo
docker volume inspect rootless-data-demo
docker run --rm --network none --cap-drop ALL \
  --mount type=volume,source=rootless-data-demo,target=/data \
  alpine:3.20 sh -c 'id; ls -ldn /data; touch /data/probe.txt; ls -ln /data'
~~~

Lệnh tạo dữ liệu giả trong **volume lab mới**. Kết quả ghi thành công phụ thuộc volume driver, ownership khởi tạo, user namespace và policies. Nếu thất bại, **không dùng sudo/chmod 777 ngay**; ghi lại lỗi và phân tích mapping/owner.

Container chạy bằng UID 0 trong rootless user namespace thường khác container cố tình chạy bằng non-root UID 10001. Nếu volume root directory thuộc container UID 0 và mode không cho nhóm/other ghi, process UID 10001 có thể không tạo được file.

### 8.2. Chuẩn bị volume cho tiến trình non-root

Các hướng quản trị phù hợp có thể là:

- Image tạo directory ứng dụng với owner/mode hợp lý; cần hiểu volume mount có thể **che khuất** ownership của directory nằm trong image.
- Một bước init được kiểm soát chuẩn bị directory riêng, có giới hạn quyền và chỉ chạy trong phạm vi volume được phép.
- Dùng ACL/group và mapping phù hợp trên backing filesystem.
- Dùng driver/idmapped mounts được hỗ trợ thay vì đổi owner đệ quy.

Không nên đưa một init container `privileged` hay host root vào toàn bộ luồng triển khai chỉ để điều chỉnh một directory.

### 8.3. Vòng đời và dữ liệu còn lại

Xóa container **không nhất thiết xóa named volume**. Cần tách:

1. Container lifecycle.
2. Volume lifecycle.
3. Retention/backup lifecycle.
4. Dữ liệu cần hủy theo chính sách.

Khi xóa volume, dữ liệu có thể mất. `docker volume rm` chỉ được thực hiện với tên volume lab được xác minh, sau khi đã kiểm tra dữ liệu không cần giữ. Không dùng `docker volume prune` trên môi trường có dữ liệu quan trọng để “dọn nhanh” khi gặp lỗi ownership.

## 9. Podman rootless: keep-id, :U và SELinux :Z/:z

Podman có các tùy chọn có thể hỗ trợ bài toán owner khi dùng bind mount. Không coi các tùy chọn này là các tên viết khác của cùng một cơ chế.

### 9.1. userns keep-id

Ở những phiên bản và cấu hình hỗ trợ, `--userns=keep-id` điều chỉnh ánh xạ để giữ danh tính user host theo cách phù hợp với mô hình Podman. Điều này hữu ích trong workflow developer muốn container ghi tệp workspace mà host user vẫn quản lý được.

~~~bash
# Quan sát trên hệ thống rootless Podman đã được cấu hình:
podman unshare cat /proc/self/uid_map
podman unshare cat /proc/self/gid_map

# Thử trên volume lab chỉ đọc để quan sát, không thay owner host:
podman run --rm --network none --userns=keep-id \
  --mount "type=bind,src=$LAB_DIR,dst=/data,readonly" \
  docker.io/library/alpine:3.20 \
  sh -c 'id; cat /proc/self/uid_map; ls -ln /data'
~~~

`keep-id` có phạm vi/semantics phụ thuộc phiên bản Podman và cấu hình runtime; đừng khẳng định mọi container sẽ ánh xạ toàn bộ dải 1:1. **Luôn đọc mapping thực tế** và kiểm tra quyền. Docker không nhất thiết hỗ trợ cùng cú pháp.

### 9.2. Tùy chọn :U có thể thay đổi dữ liệu thực

Ở các bản Podman hỗ trợ, hậu tố volume `:U` có thể tự **chown đệ quy** nguồn volume để phù hợp UID/GID của container. Đây không chỉ là một “view” ảo của owner: nó có thể thay đổi ownership thật của nhiều inode và tốn thời gian với directory lớn.

Chỉ xem `:U` là lựa chọn khi đã:

- Kiểm kê rõ source path và mọi file bên trong.
- Có backup và quyền thực hiện chown đúng phạm vi.
- Chắc chắn không có workload khác dùng chung ownership khác.
- Đo chi phí I/O và tác động đến backup, ACL, SELinux và khả năng rollback.

**Không thử `:U` trên `$HOME`, shared workspace, NFS production hoặc thư mục không thuộc sở hữu riêng của lab.**

### 9.3. Tùy chọn :z và :Z liên quan SELinux

Trên hệ thống bật SELinux, Podman thường hỗ trợ:

- `:z`: relabel nội dung nguồn để có thể **chia sẻ** giữa các container theo mô hình SELinux phù hợp.
- `:Z`: relabel cho **sử dụng riêng** của container theo cách runtime quản lý.

Những tùy chọn này liên quan **SELinux labeling**, không tự sửa UID/GID, ACL hay read-only flags. Relabel có thể thay đổi metadata bảo mật trên backing host path, gây ảnh hưởng ứng dụng khác và có thể không được hỗ trợ ở một số filesystem.

Không áp `:z/:Z` cho directory hệ thống hoặc dữ liệu nhạy cảm khi chưa có đánh giá. Với lab, chỉ thử trên directory tạm do mình tạo và xác minh trạng thái SELinux.

### 9.4. Tương tác nhiều cơ chế

Một file có thể:

1. Mang host owner UID 241072.
2. Được map thành container UID 10001.
3. Có POSIX ACL chỉ cho nhóm khác quyền đọc.
4. Bị SELinux từ chối ghi vì label không phù hợp.
5. Nằm trên mount `readonly`.

Đổi UID/GID mapping chỉ sửa vấn đề ở bước (2); không tự làm mất các hạn chế ở (3)–(5). Điều tra phải kiểm tra từng lớp.

## 10. Idmapped mounts: giải pháp thay đổi góc nhìn ownership

Một **idmapped mount** cho phép áp một phép ánh xạ UID/GID ở **phạm vi mount**, tách khỏi việc đổi owner vật lý của toàn bộ dữ liệu trên backing filesystem. Khi được kernel/filesystem/runtime hỗ trợ, điều này có thể giúp container non-root truy cập volume có ownership khác mà không phải chạy `chown -R` tốn kém.

Ví dụ mang tính khái niệm:

~~~text
Backing filesystem:
  file owner UID 1000, GID 1000

Container process:
  UID 10001, GID 10001

Mount idmapping (giả định được hỗ trợ và cấu hình đúng):
  file được nhìn và đánh giá theo ID mapping của mount

Không thay đổi owner vật lý của mọi inode bằng chown đệ quy.
~~~

Điều kiện quan trọng:

- Kernel, filesystem và container runtime phải hỗ trợ kiểu idmapped mount cụ thể.
- Không phải mọi bind mount, overlay, NFS, CSI hay remote filesystem đều có cùng khả năng.
- Quyền thiết lập mount, user namespace sở hữu mount và policy LSM vẫn được kiểm tra.
- Idmapped mount **không đồng nghĩa một process được đặc quyền host**.
- Việc hiển thị `stat` có thể khác giữa host, mount gốc và mount idmapped; phải chỉ rõ góc nhìn trong báo cáo.

Khi một runtime quảng bá hỗ trợ `idmap`, cần đọc tài liệu **đúng phiên bản** và kiểm tra kết quả; không tự đoán cú pháp option giữa Docker, Podman và Kubernetes.

## 11. Rootless với storage từ xa: NFS, SMB, CSI và phân tán dữ liệu

### 11.1. NFS và quyền numeric ID

NFS có thể dựa vào UID/GID số hoặc cơ chế danh tính theo phiên bản/giao thức, và server có thể thực thi ACL, `root_squash` cùng những chính sách riêng. Rootless container không có quyền yêu cầu server cho phép host UID không được cấp quyền chỉ vì bên trong container process là UID 0.

Các vấn đề điển hình:

- Host A cấp subordinate range khác Host B; cùng container UID 10001 ánh xạ ra hai host UIDs khác nhau.
- File do container trên Host A tạo được mount ở Host B nhưng app nhận `Permission denied`.
- NFS export root-squash hoặc server ACL từ chối thao tác owner/chown.
- Metadata cache hoặc tính nhất quán phân tán làm kết quả kiểm tra khác với local filesystem.

Không khắc phục NFS bằng thay toàn bộ export sang world-writable. Nên xác định danh tính server nhìn thấy, thiết kế mapping/ACL nhất quán và kiểm thử với cùng storage type trong môi trường staging.

### 11.2. SMB/CIFS và credential của mount

Với SMB, quyền có thể chịu kiểm soát từ tài khoản xác thực ở phía server, mount options và ACL của backend; UID/GID được trình bày cho Linux client có thể không phản ánh toàn bộ mô hình quyền server. `stat` ở container chưa đủ để kết luận tài khoản SMB có thể ghi.

Các câu hỏi cần xác minh: mount do ai thực hiện, dùng credential nào, có quyền ghi ở share hay không, server-side ACL ra sao, credential có bị lộ qua mount config hay log không?

### 11.3. Kubernetes CSI/PVC

Một PVC có thể được cung cấp bởi CSI driver tùy chỉnh và có logic mount/ownership riêng. Với Pod user namespaces hoặc rootless-style workloads, phải xác minh driver hỗ trợ mapping kiểu gì, volume type nào và cách xử lý `fsGroup`/SELinux.

Không phải mọi CSI driver có hỗ trợ idmapped mounts; cũng không phải mọi khối lưu trữ có thể chuyển giữa node với subordinate range khác mà vẫn giữ quyền đúng. Thiết kế persistent data là quyết định hạ tầng, không chỉ manifest securityContext.

## 12. Kubernetes: runAsUser, fsGroup và user namespaces

### 12.1. Ba lớp danh tính ở Kubernetes

1. **Image metadata:** `USER` trong Dockerfile/OCI image, có thể bị override.
2. **Pod/container securityContext:** `runAsUser`, `runAsGroup`, `fsGroup`, `supplementalGroups` và `runAsNonRoot`.
3. **Kubelet/runtime/host:** user namespace mapping, mount idmapping, CSI driver và filesystem host.

Một Pod chạy `runAsUser: 10001` **không tự đồng nghĩa** UID này được map sang subordinate UID trên host. Nếu không có user namespace cho Pod, UID 10001 có thể là chính numeric UID 10001 của host. Không dùng từ “rootless Pod” thay cho mọi Pod chạy non-root.

### 12.2. fsGroup giúp gì và không giúp gì?

Ví dụ phần security context:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
  fsGroup: 2000
  fsGroupChangePolicy: OnRootMismatch
~~~

Tùy loại volume và driver, kubelet hoặc CSI driver có thể cấp/điều chỉnh group ownership/permissions khi mount. `fsGroupChangePolicy: OnRootMismatch` có thể giúp giảm việc kiểm tra/đổi quyền đệ quy trên volume được kubelet quản lý, nhưng **không áp dụng giống nhau với mọi volume type hoặc CSI driver**, và không phải cơ chế gắn riêng với rootless mapping.

Những điểm cần nhớ:

- `fsGroup` là nhóm filesystem, không thay thế `runAsUser` hoặc user namespace.
- Không bảo đảm tự chown mọi remote volume.
- Chown đệ quy volume lớn có thể làm startup chậm nếu được áp.
- Phải xem `CSIDriver.spec.fsGroupPolicy`/khả năng driver và phiên bản cluster.
- SELinux labeling, access modes, ACL, server permissions vẫn là lớp độc lập.
- Dùng `fsGroup` trên một secret volume không đồng nghĩa đảm bảo secret luôn bí mật với mọi container trong cùng Pod.

### 12.3. Pod user namespaces và hostUsers

Ở các phiên bản/nền tảng Kubernetes hỗ trợ Pod user namespaces, `spec.hostUsers: false` được dùng để yêu cầu Pod không dùng host user namespace. Nhưng hỗ trợ còn phụ thuộc kernel, CRI/runtime, kubelet configuration, storage và admission policy.

~~~yaml
# Trích đoạn chỉ dùng trên cluster đã xác minh hỗ trợ:
spec:
  hostUsers: false
~~~

**Không tự thêm trường này vào production manifest** khi chưa biết cluster có chấp nhận, storage có hỗ trợ hay runtime xử lý UID/GID mapping thế nào. User namespace cho Pod cũng không chứng minh toàn bộ kubelet/container runtime daemon chạy rootless.

### 12.4. Mẫu Pod non-root có writable scratch volume

Ví dụ dưới đây **không cần hostPath và không tự tuyên bố Pod dùng user namespace**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: volume-permission-demo
  namespace: rootless-volume-lab
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: alpine:3.20
      command: ["/bin/sh", "-c"]
      args:
        - 'id; stat -c "%u:%g %a %n" /data; echo lab-only > /data/check.txt; cat /data/check.txt; sleep 45'
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "20m"
          memory: "16Mi"
          ephemeral-storage: "8Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
          ephemeral-storage: "64Mi"
      volumeMounts:
        - name: scratch
          mountPath: /data
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 32Mi
~~~

Với Linux cluster hỗ trợ và cấu hình thường gặp, volume `emptyDir` có thể được chuẩn bị để process sử dụng group quyền phù hợp. Nếu lab báo `Permission denied`, cần kiểm tra thực tế của group/mount/LSM; không chốt rằng mọi cluster đều hoạt động đồng nhất.

Image `alpine:3.20` là minh họa; ở môi trường chính thức hãy dùng artifact đã được phê duyệt và pin theo digest, không mặc định tag mutable đáp ứng yêu cầu supply-chain.

### 12.5. Khả năng chia sẻ giữa container cùng Pod

Nhiều container trong cùng Pod có thể cùng mount một volume nhưng **không nhất thiết có UID/GID giống nhau**. Việc một sidecar viết được không chứng minh container chính đọc được. Thiết kế chia sẻ cần:

- Sở hữu file/group rõ ràng, mode/ACL đã được test.
- Không dùng cùng volume để truyền secret giữa các thành phần có mức tin cậy khác nhau.
- Xem xét mount read-only cho consumer, writable chỉ cho producer nếu quy trình cho phép.
- Chống ghi đè file bằng tên đoán trước, xử lý symlink/rename đúng theo API an toàn.
- Giới hạn quota, kiểm soát crash consistency và quyền xóa dữ liệu.

## 13. SELinux, AppArmor và mount flags khi dùng rootless

Lỗi `Permission denied` không phải lúc nào cũng đến từ UID/GID mapping:

| Cơ chế | Ví dụ hành vi | Nơi xác minh |
|---|---|---|
| POSIX DAC | UID/GID không thuộc owner/group và mode không đủ | `id`, `stat`, `namei` |
| POSIX ACL | ACL hoặc ACL mask hạn chế quyền | `getfacl` |
| SELinux | Label/type hoặc MCS không cho process truy cập path | AVC audit logs, `ls -Z`, security context |
| AppArmor | Profile từ chối truy cập path hoặc operation | AppArmor audit/denial, profile attachment |
| Read-only mount | Ghi vào path bị chặn dù owner đủ quyền | `findmnt`, `/proc/self/mountinfo` |
| `noexec` | Không thực thi executable trực tiếp từ mount | Mount options, lỗi exec |
| Quota/inode | Không tạo thêm file vì quota/disk/inode đầy | `df -h`, `df -i`, storage metrics |
| NFS/SMB/CSI | Backend áp ACL/credential/idmapping riêng | Driver/server audit và mount details |

Nếu cần đổi SELinux label, làm theo cơ chế của runtime/đội platform và chỉ đúng thư mục hợp lệ. Không tắt SELinux toàn node để giải quyết một mount. Với Podman `:z/:Z`, tránh relabel host home/system directories và kiểm tra volume có được dùng chung không.

### 13.1. Read-only không tương đương immutable dữ liệu

Read-only bind mount chỉ giới hạn thao tác qua mount đó. Nếu cùng dữ liệu được truy cập qua một mount khác có quyền ghi, nó vẫn có thể bị thay đổi từ bên ngoài. Ứng dụng cần cơ chế kiểm tra integrity của config/artifact nếu yêu cầu bất biến mạnh hơn.

### 13.2. Chú ý symlink và path traversal

Không nhận đường dẫn bind mount từ input người dùng mà không xác minh. Một symlink hoặc thay đổi đường dẫn trong quá trình tạo mount có thể dẫn đến đưa nhầm dữ liệu không mong muốn vào container. Tổ chức nên kiểm soát danh sách host paths cho phép, quyền người tạo workload, policy admission và môi trường runtime.

## 14. Secrets, credential và dữ liệu nhạy cảm

Một chiến lược rootless đúng cần hạn chế cả **quyền truy cập dữ liệu được cố ý cấp**:

- Không nhúng secret vào image layers hoặc Dockerfile; scan image và SBOM/provenance theo quy trình.
- Dùng secret manager hoặc cơ chế cung cấp secret phù hợp, phân quyền và rotation.
- Khi mount secret dạng file, kiểm tra UID/GID, mode, SELinux, mount read-only và khả năng các container trong cùng Pod đọc được.
- Tắt tự động mount service-account token nếu workload không dùng Kubernetes API: `automountServiceAccountToken: false`.
- Nếu có token, giới hạn RBAC, audience và vòng đời; cân nhắc rủi ro log/backup.
- Không bind-mount `~/.ssh`, kubeconfig, cloud credentials hay runtime socket vào image/ứng dụng không tin cậy.
- Tránh dùng world-readable files để “chia sẻ dễ hơn”; ưu tiên group/ACL hoặc API với authentication.
- Mã hóa dữ liệu tại rest/in transit tùy loại storage và yêu cầu, quản lý khóa độc lập.

**Rootless không thay đổi tính nhạy cảm của secret mà ứng dụng đã được phép đọc.** Nếu container bị RCE, attacker có thể tiếp cận file secret mà process có quyền đọc, dù container không có root host.

## 15. Lưu dữ liệu có trạng thái: consistency, backup và migration

### 15.1. Dữ liệu của container không chỉ là directory

Với database, message broker hay service tạo durable state, cần thêm:

- Backup/restore nhất quán ứng dụng, không chỉ sao chép live files.
- Cơ chế snapshot hỗ trợ filesystem/backend; kiểm tra transaction/crash consistency.
- Encryption key và secret dependency được lưu/khôi phục đúng vòng đời.
- Backup quyền owner/mode/ACL/xattrs nếu format/backend cần.
- Phiên bản schema ứng dụng và image digest tương thích dữ liệu.
- Quota/disk pressure, mount options, fsync semantics và durability của storage.

Một bản backup chứa đúng file bytes nhưng restore về owner UID/GID sai có thể làm service **không thể khởi động**. Ngược lại, phục hồi với quyền quá rộng có thể làm lộ dữ liệu.

### 15.2. Subordinate range đổi khi chuyển host

Giả sử:

~~~text
Host A: container UID 10001 -> host UID 241072
Host B: container UID 10001 -> host UID 365536

Volume backup từ host A chứa file owner UID 241072.
~~~

Nếu khôi phục nguyên metadata số sang Host B mà không có idmapping/translation tương ứng, container UID 10001 trên Host B có thể không nhận quyền owner của file cũ. **Không suy ra UID 365536 từ cấu hình thực tế** nếu chưa đọc mapping của Host B; đây chỉ là ví dụ.

Quy trình migration:

1. Inventory dải `subuid/subgid` và mapping thực tế của tiến trình nguồn.
2. Liệt kê owner/group/ACL/xattrs của dữ liệu cần chuyển, xác định dữ liệu nào không thuộc volume.
3. Chọn chiến lược: giữ mapping đồng nhất giữa các host, dùng cơ chế idmapped mount hoặc chuyển ownership có kiểm soát.
4. Backup dữ liệu và thử restore ở staging với engine/storage thực tế.
5. Kiểm tra quyền đọc/ghi cho user hợp lệ và **kiểm tra không được truy cập** cho user trái quyền.
6. Cập nhật inventory, chính sách dữ liệu và kế hoạch rollback.
7. Chỉ chuyển production sau khi xác nhận tính nhất quán ứng dụng và phạm vi bảo mật.

Tránh `chown -R` lên shared volume khi chưa hiểu tất cả consumer; thao tác đó có thể gây downtime, thay nhiều inode, phá chính sách ACL hoặc làm workload khác mất quyền.

### 15.3. Thu hồi rootless account

Khi xóa một host user hoặc rootless runtime:

- Dừng hoặc di chuyển các container/daemon theo thủ tục.
- Kiểm kê named volumes, bind mounts, image storage và data directories còn tồn tại.
- Xác định file nào mang subordinate IDs của user cũ.
- Quyết định giữ, chuyển giao, xóa hoặc lưu trữ dữ liệu theo chính sách.
- Thu hồi socket, runtime credentials và quyền truy cập host user.
- Không tái cấp subordinate range cho principal khác trước khi xử lý các file cũ; nếu không, owner mới có thể nhận quyền trên dữ liệu chưa được dọn.

## 16. Multi-tenant và chia sẻ dữ liệu giữa các ứng dụng

Một host có hai rootless users `alice` và `bob`:

~~~text
alice host UID 1000; subuid 231072:65536
bob   host UID 1001; subuid 296608:65536
~~~

Nếu mỗi người chạy một engine riêng, container UID 10001 của họ được ánh xạ đến host IDs khác nhau theo dải được cấp. Đây là cơ hội giảm nguy cơ hai ứng dụng cùng được coi là owner của file, **nhưng không tự tạo isolation hoàn chỉnh**:

- Dữ liệu world-readable vẫn có thể đọc nếu mount và LSM cho phép.
- Một shared directory với group/ACL quá rộng có thể phá ranh giới.
- Một service có quyền điều khiển runtime socket của user khác có thể thao tác theo quyền của user đó.
- Network, kernel, device access, resource quotas và credential vẫn cần kiểm soát.

### 16.1. Khi nên dùng API thay shared writable filesystem?

Nếu các thành phần có mức độ tin cậy khác nhau cần ghi vào cùng dữ liệu, ưu tiên:

- API có authentication, authorization và audit rõ ràng.
- Object storage có bucket/prefix policy phù hợp.
- Message queue hoặc database với tài khoản tách quyền.

Chia sẻ writable directory thô có thể tạo rủi ro file overwrite, race condition, symlink và khó truy nguồn actor. Rootless không tự giải quyết vấn đề này.

### 16.2. Quota và DoS

Mỗi volume nên có ngân sách dung lượng/inode/I/O phù hợp. Rootless app không cần quyền root host để **làm đầy disk/quota mà nó được phép ghi**. Khi nhiều app cùng dùng một filesystem, việc một tenant tạo vô số file có thể ảnh hưởng tenant khác.

Thiết kế cần có volume quota khi được backend hỗ trợ, monitor disk space/inodes, ephemeral-storage limits, log rotation, backup và cleanup policy có kiểm soát.

## 17. Thực hành A — Quan sát quyền bind mount trên rootless Docker

Thực hành này **chỉ** dành cho Linux lab hoặc môi trường phát triển mà bạn đã được phép chạy Docker **Rootless**. Nếu Docker context kết nối đến rootful daemon, **không thực hiện** thí nghiệm này với file host cá nhân và không dùng `sudo` để ép chạy.

### 17.1. Kiểm tra điều kiện

~~~bash
id
grep "^$(id -un):" /etc/subuid
grep "^$(id -un):" /etc/subgid
docker context ls
docker info --format '{{json .SecurityOptions}}'
~~~

Xác minh daemon được sử dụng thực sự là rootless, không chỉ CLI được phép gọi mà không cần `sudo`. Người thuộc nhóm `docker` có thể điều khiển **rootful daemon** và việc đó không tương đương rootless.

### 17.2. Tạo thư mục giả riêng

~~~bash
LAB_DIR="$(mktemp -d)"
chmod 700 "$LAB_DIR"
printf 'rootless-volume-lab-only\n' > "$LAB_DIR/note.txt"
chmod 600 "$LAB_DIR/note.txt"
stat -c '%u:%g %a %n' "$LAB_DIR" "$LAB_DIR/note.txt"
~~~

Không đặt `LAB_DIR` là `$HOME`, không dùng thư mục có secret và không sửa ownership hay labels của dữ liệu khác.

### 17.3. Chạy container với mount chỉ đọc

~~~bash
docker run --rm --network none --cap-drop ALL \
  --security-opt no-new-privileges --read-only \
  --mount "type=bind,src=$LAB_DIR,dst=/work,readonly" \
  alpine:3.20 \
  sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map; ls -ln /work; cat /work/note.txt'
~~~

Ghi nhận mapping, UID/GID process và lệnh `cat` thành công hay thất bại. Với mapping container UID 0 → host UID của user sở hữu file, trường hợp phổ biến là đọc được, miễn LSM/mount/backend cho phép.

### 17.4. Thử với non-root UID

~~~bash
docker run --rm --network none --cap-drop ALL \
  --security-opt no-new-privileges --read-only \
  --user 10001:10001 \
  --mount "type=bind,src=$LAB_DIR,dst=/work,readonly" \
  alpine:3.20 \
  sh -c 'id; cat /proc/self/uid_map; ls -ln /work; cat /work/note.txt'
~~~

Với thư mục `0700` và file `0600` ở trên, non-root container user được ánh xạ sang subordinate UID khác host owner thường sẽ **không đọc được**. Đây là kết quả có ích: mapping và DAC đang thực thi chính sách. Nếu thành công, ghi lại lý do khả dĩ như mapping mode khác, ACL bổ sung hoặc mount idmapping; đừng sửa kết quả cho giống hướng dẫn.

### 17.5. Dọn an toàn

Sau khi xác nhận biến là thư mục do lab vừa tạo:

~~~bash
printf 'Lab directory: %s\n' "$LAB_DIR"
ls -la "$LAB_DIR"
# Chỉ khi đó mới xóa đúng hai đối tượng lab:
rm -f -- "$LAB_DIR/note.txt"
rmdir -- "$LAB_DIR"
~~~

Nếu biến `LAB_DIR` bị mất, bị sửa hoặc trỏ đến thư mục khác, **không chạy các lệnh xóa**. Lab không yêu cầu thay đổi UID/GID ranges, cấu hình kernel, SELinux hoặc quyền host ngoài thư mục tạm này.

## 18. Thực hành B — ACL tối thiểu cho UID đã được ánh xạ

Bài lab này sử dụng chính directory mới tạo riêng như phần trước và được thực hiện **chỉ khi** bạn có môi trường Linux hỗ trợ POSIX ACL, đã xác minh mapping của rootless runtime. Không thực hiện trên dữ liệu thật.

### 18.1. Xác định host UID chính xác

Ví dụ output `uid_map` giả định:

~~~text
0 1000 1
1 231072 65536
~~~

Suy ra container UID 10001 → host UID **241072**. Con số này là **ví dụ**; nếu lab của bạn có mapping khác, tự tính lại từ output thật. Nếu chưa xác minh, **không chạy bước cấp ACL**.

### 18.2. Tạo directory khác để thử quyền

~~~bash
ACL_LAB="$(mktemp -d)"
chmod 700 "$ACL_LAB"
printf 'non-sensitive lab document\n' > "$ACL_LAB/note.txt"
chmod 600 "$ACL_LAB/note.txt"
~~~

Trong môi trường giả định host UID thật là 241072 và directory thuộc sở hữu của bạn:

~~~bash
# Chỉ sau khi xác minh UID 241072 được tính đúng cho lab hiện tại:
setfacl -m u:241072:--x "$ACL_LAB"
setfacl -m u:241072:r-- "$ACL_LAB/note.txt"
getfacl "$ACL_LAB"
getfacl "$ACL_LAB/note.txt"
~~~

`--x` trên directory cho phép traverse/search, không tự cấp quyền liệt kê mọi entry; `r--` trên file cấp quyền đọc file đó. ACL mask và LSM vẫn có thể hạn chế hiệu lực.

### 18.3. Kiểm tra quyền thực tế

~~~bash
docker run --rm --network none --cap-drop ALL \
  --user 10001:10001 \
  --mount "type=bind,src=$ACL_LAB,dst=/data,readonly" \
  alpine:3.20 \
  sh -c 'id; cat /proc/self/uid_map; cat /data/note.txt'
~~~

Nếu ACL và mapping được áp như giả định, lệnh có thể đọc đúng một file lab. Nếu không, kiểm tra owner/mapping, quyền traverse của directory cha, SELinux/AppArmor và ACL mask.

Đừng diễn giải lab này thành quy tắc “luôn cấp ACL cho subordinate UID số 241072”. Khi range được tái cấp hoặc container thay mapping, ACL cần được xem xét lại. Với production, cân nhắc cơ chế quản trị ownership tập trung hoặc mount idmapping phù hợp thay vì ACL tùy biến theo người dùng.

### 18.4. Dọn và kiểm chứng

~~~bash
printf 'ACL lab directory: %s\n' "$ACL_LAB"
ls -la "$ACL_LAB"
# Chỉ xóa nếu đã xác minh đây là thư mục tạm chỉ chứa dữ liệu lab:
rm -f -- "$ACL_LAB/note.txt"
rmdir -- "$ACL_LAB"
~~~

Việc xóa tệp và thư mục lab cũng xóa ACL gắn với inode tương ứng. Không dùng lệnh `setfacl -b -R` trên host thật để “khôi phục” vì có thể phá ACL hợp lệ của ứng dụng khác.

## 19. Thực hành C — Kiểm tra vòng đời named volume

Thực hiện trên engine rootless đã được kiểm chứng, với tên volume **riêng**, không trùng volume đang chứa dữ liệu thật.

### 19.1. Tạo và ghi dữ liệu giả

~~~bash
docker volume create rootless-volume-lab-006
docker volume inspect rootless-volume-lab-006

docker run --rm --network none --cap-drop ALL \
  --mount type=volume,source=rootless-volume-lab-006,target=/data \
  alpine:3.20 \
  sh -c 'id; ls -ldn /data; printf "volume-persistent-lab\n" > /data/check.txt; cat /data/check.txt'
~~~

Nếu ghi bị từ chối, đó là thông tin cho bài học; **không đổi runtime sang privileged**. Kiểm tra owner/volume driver/mapping trước khi làm bước khác.

### 19.2. Tạo container khác đọc lại

~~~bash
docker run --rm --network none --cap-drop ALL \
  --mount type=volume,source=rootless-volume-lab-006,target=/data,readonly \
  alpine:3.20 \
  sh -c 'id; ls -ln /data; cat /data/check.txt'
~~~

Nếu dữ liệu vẫn tồn tại, đó là bằng chứng named volume **không bị xóa cùng container** trong môi trường này. Tình huống này chưa chứng minh volume đã có backup hoặc đủ chống hỏng đĩa.

### 19.3. Dọn đúng volume của lab

~~~bash
docker volume inspect rootless-volume-lab-006
# Chỉ khi xác minh đây là volume lab và dữ liệu không còn cần:
docker volume rm rootless-volume-lab-006
~~~

Xóa volume làm mất dữ liệu trong volume đó. Không dùng `docker volume prune` thay thế; nó có thể ảnh hưởng nhiều volume ngoài phạm vi bài thực hành.

## 20. Thực hành D — Kubernetes emptyDir và quyền nhóm

Lab này dùng cluster Kubernetes **được phép quản trị**, không tạo hostPath, không bắt buộc hỗ trợ Pod user namespaces. Nó minh họa volume ownership cho **non-root Pod**, vốn là một bài toán có liên quan nhưng **không đồng nhất với rootless engine**.

### 20.1. Chuẩn bị namespace riêng

Lưu manifest ở mục 12.4 vào `volume-permission-demo.yaml` trên **máy lab**, chỉ sau khi xác nhận namespace được tạo riêng cho mục đích này:

~~~bash
kubectl create namespace rootless-volume-lab
kubectl apply -f volume-permission-demo.yaml
kubectl -n rootless-volume-lab get pod volume-permission-demo -o wide
kubectl -n rootless-volume-lab logs volume-permission-demo
kubectl -n rootless-volume-lab describe pod volume-permission-demo
~~~

Pod chạy công việc ngắn và `restartPolicy: Never`; xem log khi đối tượng còn tồn tại. Kiểm tra `id`, owner/group/mode `/data` và việc tạo `check.txt`. Nếu thất bại, xem Pod Events, volume mount, `fsGroup`, storage và LSM.

Không thêm `hostUsers: false` một cách mù quáng: đó là bài kiểm tra riêng đòi cluster hỗ trợ user namespaces và storage tương thích.

### 20.2. Dọn lab Kubernetes

~~~bash
kubectl -n rootless-volume-lab delete pod volume-permission-demo
# Chỉ xóa namespace nếu chính bạn đã tạo riêng và xác minh không có workload khác:
kubectl delete namespace rootless-volume-lab
~~~

Không chạy lệnh xóa namespace nếu nó được dùng chung. `emptyDir` bị hủy theo vòng đời Pod; không dùng mẫu này để lưu dữ liệu cần tồn tại sau khi Pod bị loại bỏ.

## 21. Cây chẩn đoán lỗi ghi dữ liệu

~~~mermaid
flowchart TD
    A["Ứng dụng không đọc/ghi được volume"] --> B{"Thông báo lỗi cụ thể?"}
    B -->|"Read-only filesystem"| RO["Kiểm tra mount ro/rw và rootfs readOnly"]
    B -->|"No space left on device"| Q["Disk/quota/inode/ephemeral storage"]
    B -->|"Permission denied / EPERM"| C["id + uid_map/gid_map"]
    C --> D["stat/namei/ACL của backing path"]
    D --> E{"DAC/ACL đã đủ?"}
    E -->|"Chưa"| F["Owner/group/ACL hoặc idmapped mount đúng phạm vi"]
    E -->|"Đủ"| G["Kiểm tra SELinux/AppArmor, mount flags, backend"]
    RO --> H["Sửa chính sách mount theo nhu cầu hợp lệ"]
    Q --> I["Quota/cleanup/storage capacity có kiểm soát"]
    F --> T["Negative/positive test + ghi nhận"]
    G --> T
    H --> T
    I --> T
~~~

### 21.1. Trình tự thu thập bằng chứng

1. Xác định **container ID, image digest, host user, namespace, volume mount** của workload.
2. Lấy `id` và `uid_map/gid_map` của **process gặp lỗi**.
3. So sánh owner/group/mode file và **mọi thư mục cha** từ góc nhìn host, không chỉ `ls -l` bên trong container.
4. Đọc ACL mask, supplementary groups, mount flags, SELinux/AppArmor audit nếu có.
5. Kiểm tra quota, storage backend, CSI/NFS/SMB permission và inode.
6. Sửa **đúng lớp** với thay đổi nhỏ nhất; không nâng toàn bộ container lên rootful/privileged.
7. Test chức năng hợp lệ, test người dùng không được phép vẫn bị từ chối, lưu kết quả.

### 21.2. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra | Hướng xử lý |
|---|---|---|---|
| Rootless container UID 10001 không đọc được bind mount | Subordinate UID khác host owner, directory 0700 | `uid_map`, `stat` host, directory traversal | ACL/group, đổi thiết kế volume hoặc mount idmapping |
| Container UID 0 đọc được file host user | UID0 ánh xạ thành UID host user | `uid_map`, owner 0600, mount | Không mount credential/home không cần; tách rootless account |
| File mới có owner số lớn như 241072 | Container UID ánh xạ thành subordinate ID | `stat -c %u` host và `uid_map` | Ghi nhận mapping; không chown bừa |
| `ls` hiện `nobody`/65534 | Owner không map được hoặc overflow ID | Host owner, namespace mapping | Thiết kế mapping/ID translation phù hợp |
| Rootless named volume ghi được ở UID0, UID10001 không ghi | Volume root ownership không khớp process | Container `id`, `ls -ldn /data` | Khởi tạo volume ownership/ACL hợp lệ |
| Dùng `:Z` vẫn bị từ chối | SELinux có thể đã phù hợp nhưng DAC không đủ | AVC audit, mapping, mode/ACL | Sửa DAC đúng phạm vi, không tiếp tục relabel bừa |
| `:U` làm owner file host đổi ngoài ý muốn | Runtime chown đệ quy source | `stat`, volume path, audit | Khôi phục từ mapping/backup theo kế hoạch |
| NFS trên host khác mất quyền | Subordinate IDs không đồng nhất hoặc server ACL | NFS export, UID/GID backend | Chiến lược mapping/ACL đa host, test staging |
| Kubernetes `fsGroup` không sửa PVC permission | CSI/backend áp quyền riêng, policy không áp | Pod events, CSIDriver, storage logs | Dùng cơ chế driver hỗ trợ, không privileged init mặc định |
| Pod userns không start khi có volume | Runtime/kernel/volume support thiếu | Kubelet/CRI events, node info | Dùng storage/feature hỗ trợ hoặc thay kiến trúc |
| Ghi trả `Read-only file system` | Mount/rootfs bị đặt ro | `mountinfo`, volumeMounts | Cấp scratch path ghi riêng nếu cần |
| Ghi trả `No space left on device` | Dung lượng, inode hoặc quota | `df -h`, `df -i`, metrics | Kiểm soát usage/quota/retention |
| Permission denied dù owner đúng | ACL mask, directory cha, SELinux/AppArmor hoặc backend | `namei`, `getfacl`, audit logs | Sửa lớp đang chặn theo yêu cầu |

## 22. Threat model: quyền dữ liệu là ranh giới khác quyền kernel

### 22.1. Tài sản và đối thủ

Các tài sản nhạy cảm:

- Database files, file uploads, artifact đầu ra và bản backup.
- SSH keys, kubeconfig, API tokens, registry credentials.
- Rootless engine socket và runtime storage.
- Host user home, directories chia sẻ giữa teams, subordinate UID/GID inventory.
- Kubernetes PVC, CSI credentials, Secret mounts, image provenance.

Đối thủ có thể có một trong các khả năng: thực thi code trong container, đóng góp image không tin cậy, kiểm soát một tenant khác, truy cập nhầm rootless socket hoặc lợi dụng cấu hình quyền volume thiếu chặt chẽ.

### 22.2. Kịch bản và phòng thủ

| Kịch bản | Điều kiện | Hậu quả | Kiểm soát |
|---|---|---|---|
| Bind-mount home directory | App không tin cậy có đường dẫn đến credential user host | Lộ key/token có thể đọc được | Chỉ mount path tối thiểu, tài khoản host riêng, egress/RBAC |
| Chia sẻ ACL quá rộng | Nhiều tenant cùng group hoặc subordinate ID overlap | Truy cập dữ liệu khác tenant | Cấp dải ID không chồng lấn, ACL review, tách volume |
| Chown đệ quy ngoài phạm vi | Script init hoặc `:U` tác động shared source | Hỏng ownership, downtime, lộ dữ liệu | Guardrails path, backup, review, không auto-chown production |
| Mount có thể ghi chứa cấu hình host | App có quyền ghi path nhạy cảm của host user | Thay đổi công cụ/config hoặc persistence trong quyền user | Host mount allowlist, read-only, LSM, FIM |
| Named volume bị xóa nhầm | Không phân biệt container và volume lifecycle | Mất dữ liệu bền vững | Backup, retention, approval trước volume deletion |
| Di chuyển host khác range | Numeric IDs không được ánh xạ ở đích | Mất quyền đọc/ghi hoặc cấp quyền sai | Migration playbook, staging restore test, ID inventory |
| Rootless socket lộ | Workload có thể ra lệnh cho engine | Tạo container/mount dữ liệu trong quyền host user | Không mount socket, quyền truy cập socket, giám sát |
| NFS root_squash/ACL sai | Tưởng container root có quyền đặc biệt trên storage | App fail hoặc người vận hành nới quyền sai | Kiểm tra server identity/policy, không world-write |
| Container ghi dữ liệu quá mức | Không có quota/rotation | Lấp disk, ảnh hưởng node/tenant | Cgroup/ephemeral storage/quota và cảnh báo |

### 22.3. Rootless không chặn việc lộ dữ liệu vốn đã được cấp

Nếu application process có quyền đọc file secret trên volume, một lỗ hổng RCE trong application có thể sử dụng quyền đó. Vì vậy các lớp phòng thủ vẫn cần:

- Tối thiểu hóa dữ liệu và secret đưa vào container.
- Giới hạn API/RBAC và thời hạn credential.
- Read-only và riêng biệt hóa volume, mount policy phù hợp.
- Egress controls, monitoring hành vi và audit.
- Scan/SBOM, image signing/provenance và registry policy.
- Backup mã hóa và giới hạn quyền đọc bản sao.

## 23. Vận hành, giám sát và ứng phó sự cố

### 23.1. Telemetry nên có

| Nguồn | Trường tín hiệu | Câu hỏi |
|---|---|---|
| Runtime metadata | Container ID, image digest, rootless status | Đúng engine và artifact được phép không? |
| Process/user namespace | UID/GID, `uid_map`, `gid_map`, userns inode | Host identity thực tế là gì? |
| Volume inventory | Source/destination, ro/rw, driver, mount options | Dữ liệu nào được cấp vào container? |
| Filesystem | Owner/group/mode/ACL/xattrs, disk/inode/quota | Có drift hoặc nới quyền ngoài kế hoạch? |
| LSM audit | SELinux AVC/AppArmor denial | Có chính sách bảo vệ đang chặn hành vi không? |
| Kubernetes | PodSpec, PVC/CSI metadata, fsGroup, admission logs | Policy khai báo có khớp runtime? |
| Supply chain | Registry digest, CI build, scan/SBOM/provenance | Image chạy có đúng release đã phê duyệt? |
| Security incident | File access anomalies, credential use, socket access | Có dấu hiệu data exfiltration hoặc abuse? |

Không gửi nội dung file secret vào telemetry chỉ để debug ownership. Metadata, file path đã redacted, UID/GID số và audit event thường đủ cho bước phân loại ban đầu.

### 23.2. Khi phát hiện quyền volume bị nới bất thường

1. **Xác minh:** ai đổi owner/mode/ACL/mount, lúc nào, có change ticket không?
2. **Giữ bằng chứng:** ghi trạng thái mapping hiện tại, ACL, mountinfo, runtime config, container/image ID, logs.
3. **Đánh giá phạm vi:** directory/volume nào bị lộ, chứa token nào, container nào có thể đọc/ghi?
4. **Khoanh vùng:** nếu có dấu hiệu xâm nhập, hạn chế egress và thao tác runtime theo quy trình, không xóa ngay dữ liệu forensic cần thiết.
5. **Thu hồi credential:** rotate những secret có khả năng đã bị truy cập, kiểm tra log/API tương ứng.
6. **Khắc phục:** sửa mapping/ACL/mount/volume policy từ cấu hình được phê duyệt, không đổi rộng trên host.
7. **Phục hồi:** xác minh backup, rebuild/redeploy image tin cậy, kiểm tra integrity và hành vi ứng dụng.
8. **Theo dõi:** alert nếu permission drift tái diễn, cập nhật admission/IaC tests và runbook.

Nếu có nghi ngờ host user hoặc rootless daemon bị chiếm quyền, việc chỉ sửa file owner chưa đủ; phải xem xét rootless socket, host credentials, process và dữ liệu mà user đó có thể truy cập.

## 24. Câu hỏi và tình huống ôn tập

**Tình huống 1.** Container rootless UID 0 có thể đọc file host owner UID 1000 mode `0600`. Rootless có thất bại không?

**Gợi ý:** Không nhất thiết. Nếu UID 0 map sang host UID 1000 và file được mount, quyền owner của host user cho phép đọc. Kiểm soát cần cải thiện là phạm vi mount và dữ liệu được cấp.

**Tình huống 2.** App non-root UID 10001 bị từ chối khi ghi vào bind mount có host owner 1000 mode `0700`. Giải pháp nào phù hợp?

**Gợi ý:** Tính host UID thực từ `uid_map`, kiểm tra group/ACL và storage. Cấp quyền đúng directory hoặc dùng volume/idmapped mount được hỗ trợ; tránh `chmod 777`.

**Tình huống 3.** Pod dùng `runAsUser: 10001` và `fsGroup: 2000`. Có chắc process được map thành một subordinate UID trên host không?

**Gợi ý:** Không. Đó là security context của Pod; user namespace là cơ chế riêng của runtime/cluster. Phải đọc mapping thực tế.

**Tình huống 4.** Hai rootless users khác nhau muốn dùng cùng NFS volume. Tại sao cấp hai dải subordinate UID khác nhau có thể làm quyền phức tạp?

**Gợi ý:** Cùng container UID có thể tương ứng các numeric host IDs khác nhau; NFS server còn kiểm tra identity/ACL riêng. Cần thiết kế mô hình chia sẻ theo backend thay vì đoán mapping.

**Tình huống 5.** Team thử Podman `:U` trên shared directory và thấy một service khác mất quyền. Nguyên nhân hợp lý?

**Gợi ý:** `:U` có thể chown đệ quy backing directory; owner thật trên host bị đổi. Cần bảo toàn dữ liệu và khôi phục ownership theo kiểm kê/backup.

**Tình huống 6.** Dùng `:Z` mà Podman vẫn báo Permission denied với file owner sai. Có nên tắt SELinux?

**Gợi ý:** Không. SELinux label và DAC/UID mapping là hai lớp riêng. Kiểm tra owner/mapping, ACL, mount options và audit.

**Tình huống 7.** Container bị xóa, named volume vẫn tồn tại. Dữ liệu có mặc nhiên được backup và mã hóa không?

**Gợi ý:** Không. Persistence khác backup, encryption, retention và access control. Cần chính sách độc lập cho volume lifecycle.

**Tình huống 8.** Restore dữ liệu từ host A sang host B có subordinate range khác. Hash dữ liệu đúng nhưng app vẫn không mở được database file. Cần kiểm tra gì?

**Gợi ý:** UID/GID ownership, ACL/xattrs, mount ID mapping, storage backend và schema/consistency; không chạy chown hàng loạt khi chưa lập kế hoạch.

**Tình huống 9.** App ghi log trong rootfs read-only rồi bị lỗi. Có cần quyền `CAP_SYS_ADMIN`?

**Gợi ý:** Không. Chuyển log sang stdout/stderr hoặc writable scratch volume phù hợp. CAP_SYS_ADMIN không phải giải pháp hợp lệ cho nhu cầu này.

**Tình huống 10.** Một attacker kiểm soát rootless Docker socket nhưng không có root host. Vì sao vẫn nguy hiểm?

**Gợi ý:** Họ có thể thao tác runtime và mounts với các quyền của host user vận hành daemon, tiếp cận dữ liệu/credentials và chiếm tài nguyên trong phạm vi đó.

## 25. Checklist áp dụng vào pipeline và vận hành

### Thiết kế image và quyền process

- [ ] Chọn UID/GID non-root cho process; tạo đường dẫn ứng dụng và cấu hình owner/group hợp lý.
- [ ] Không lưu secret và dữ liệu bền vững trong image layers.
- [ ] Scan image, kiểm tra SBOM/provenance và pin digest theo chính sách.
- [ ] Drop capabilities không cần thiết, dùng no-new-privileges, seccomp/LSM và rootfs chỉ đọc khi phù hợp.
- [ ] Không dùng privileged hoặc rootful daemon chỉ vì lỗi volume ownership.

### Mount và quản trị dữ liệu

- [ ] Inventory mọi bind mount, named volume, tmpfs, PVC, NFS/SMB/CSI và hostPath.
- [ ] Đọc UID/GID mapping và xác định host identity của process thực tế.
- [ ] Kiểm tra owner/group/mode, ACL, supplementary groups và quyền traverse directory cha.
- [ ] Phân biệt lỗi DAC/ACL với SELinux/AppArmor, mount ro/rw và quota.
- [ ] Chỉ mount dữ liệu cần thiết; readonly với consumer khi có thể.
- [ ] Tránh mount credential/SSH keys/kubeconfig/rootless socket không cần thiết.
- [ ] Không dùng `chmod 777`, `chown -R` hoặc `:U` trên shared production data thiếu kế hoạch.
- [ ] Nếu dùng idmapped mounts/keep-id, đã xác minh hỗ trợ phiên bản runtime/kernel/filesystem.
- [ ] Nếu dùng `fsGroup`/PVC, đã kiểm tra CSI driver, volume type và namespace support.
- [ ] Có encryption, quota, backup/restore và dữ liệu được lưu đúng thời hạn.

### Đa host, vận hành và ứng phó

- [ ] Subordinate ranges có owner/inventory và không chồng lấn trái chính sách.
- [ ] Có kế hoạch khi dải UID/GID thay đổi hoặc rootless account bị thu hồi.
- [ ] Kiểm thử restore trên host khác, xác minh ownership/ACL/xattrs và nghiệp vụ.
- [ ] Bảo vệ runtime socket và truy cập API container engine.
- [ ] Log và monitor permission drift, host mounts, volume deletion, UID/GID map và file access bất thường.
- [ ] Runbook có bước thu thập bằng chứng mapping/owner, đánh giá rò rỉ secret và khôi phục sạch.

## 26. Tài liệu tham khảo để đối chiếu phiên bản

1. [Linux man-pages — user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): UID/GID mapping, user namespace permissions và phạm vi capability.
2. [Linux man-pages — mount_namespaces(7)](https://man7.org/linux/man-pages/man7/mount_namespaces.7.html): phạm vi mount của container.
3. [Linux man-pages — acl(5)](https://man7.org/linux/man-pages/man5/acl.5.html): quyền ACL và tương tác permission bits.
4. [Linux man-pages — subuid(5)](https://man7.org/linux/man-pages/man5/subuid.5.html), [subgid(5)](https://man7.org/linux/man-pages/man5/subgid.5.html): cấp phát subordinate IDs.
5. [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): điều kiện, cấu hình và giới hạn engine rootless.
6. [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): mount source paths, readonly và rủi ro.
7. [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): lifecycle và cách quản lý named volumes.
8. [Podman Docs — podman-run](https://docs.podman.io/en/latest/markdown/podman-run.1.html): rootless, user namespace và volume mount options.
9. [Linux kernel documentation — Idmapped mounts](https://docs.kernel.org/filesystems/idmappings.html): semantics ID mapping trong filesystem và mount.
10. [Kubernetes Docs — User Namespaces](https://kubernetes.io/docs/concepts/workloads/pods/user-namespaces/): điều kiện và hỗ trợ user namespaces cho Pod.
11. [Kubernetes Docs — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsUser`, `runAsGroup`, `fsGroup` và giới hạn volume.
12. [Kubernetes Docs — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): đặc điểm lifecycle của `emptyDir`, secrets và volume types.
13. [Kubernetes Docs — CSI](https://kubernetes.io/docs/concepts/storage/volumes/#csi): lưu ý với drivers và dữ liệu bền vững.

## 27. Kết luận

**Rootless giảm đặc quyền kernel/host, nhưng không tự chuyển dữ liệu thành an toàn và không bảo đảm ứng dụng có quyền trên mọi volume.** Kernel vẫn kiểm tra numeric UID/GID sau mapping, ACL, capabilities, mount flags, LSM và quyền của storage backend.

Ba quy tắc trọng tâm:

1. **Đọc mapping thực tế trước khi sửa quyền.** Container UID 0 có thể ánh xạ thành host user UID, còn container UID 10001 có thể ánh xạ thành một subordinate UID khác. Cùng một file host có thể cho một process đọc nhưng từ chối process còn lại.
2. **Cấp đúng phạm vi dữ liệu, không mở rộng đặc quyền.** Ưu tiên volume riêng, đường dẫn tối thiểu, readonly mounts, owner/group/ACL phù hợp, hoặc idmapped mounts khi được hỗ trợ. Không coi `chmod 777`, privileged hoặc tắt SELinux là giải pháp chuẩn.
3. **Quản trị cả vòng đời dữ liệu.** Named volumes, PVC, backup, restore, subordinate ranges và quyền runtime socket đều cần inventory, monitoring, chính sách lưu giữ và runbook khôi phục.

Khi kết hợp **image đã được đánh giá → rootless/user namespace → quyền volume tối thiểu → Kubernetes/LSM/cgroups → audit và ứng phó**, đội DevSecOps có thể giảm bề mặt tấn công mà vẫn giữ được quyền đọc/ghi chính xác, sự ổn định và khả năng khôi phục của dữ liệu ứng dụng.
