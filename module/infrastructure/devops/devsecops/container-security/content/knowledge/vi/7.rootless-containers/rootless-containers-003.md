# Ánh xạ subordinate UID, GID và quyền trên host

## 1. Vì sao rootless container cần ánh xạ danh tính?

Container Linux dùng chung kernel với host. Nếu một tiến trình trong container có UID 0, điều đó **không nhất thiết** có nghĩa tiến trình mang UID 0 trong không gian danh tính của host. Linux **user namespace** cho phép một tiến trình nhìn thấy một tập UID/GID khác với các giá trị ở namespace cha. Đây là nền tảng của nhiều cơ chế **rootless container**: người dùng bình thường trên host có thể vận hành một phần môi trường container mà không cần daemon chạy bằng root và không nhất thiết trao toàn bộ đặc quyền host cho ứng dụng.

Ví dụ, người dùng `alice` có UID 1000 trên host. Trong một user namespace, tiến trình có thể nhìn thấy mình là `root` (UID 0), nhưng kernel ánh xạ danh tính đó sang UID 1000 của host. Các UID khác, chẳng hạn UID 10001 của ứng dụng trong container, có thể ánh xạ đến một **subordinate UID** đã được cấp phát cho `alice`, ví dụ UID 241072 trên host.

Nếu không hiểu ánh xạ này, nhóm vận hành dễ:

- Cho rằng `root` trong container luôn là root trên host.
- Cho rằng `USER 10001` trong image tự bảo đảm host không thấy UID đó.
- Dùng `chmod 777` hoặc chạy container với đặc quyền cao khi bind mount báo `Permission denied`.
- Cấp trùng các dải subordinate UID/GID cho nhiều người hoặc service.
- Đặt sai quyền file, ACL hoặc secret trên volume dùng chung.
- Nhầm giữa rootless daemon, user-namespace remapping và chạy ứng dụng bằng non-root.

Trong chương **Chạy rootless** của module **DEVSECOPS_CONTAINER_SECURITY**, bài học tập trung vào **ánh xạ subordinate UID, GID và quyền trên host**: cách kernel diễn giải danh tính, cách rootless runtime dùng danh tính được cấp, cách kiểm chứng giới hạn với filesystem/mount và những kiểm soát cần có khi thiết kế image, registry, Kubernetes workload, giám sát runtime và ứng phó sự cố.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt rootless container engine, user namespace, subordinate ID và non-root process.
2. Đọc `/etc/subuid`, `/etc/subgid`, `/proc/<pid>/uid_map` và `/proc/<pid>/gid_map`.
3. Tính UID/GID ở host từ bản đồ danh tính trong container với ví dụ số cụ thể.
4. Giải thích vai trò của `newuidmap`/`newgidmap` và hạn chế của việc ghi bản đồ không có quyền.
5. Phân tích quyền DAC/ACL, volume bind mount, shared storage, idmapped mounts và file ownership.
6. Kiểm tra cấu hình rootless Docker/Podman ở chế độ chỉ đọc và làm lab trên thư mục tạm riêng.
7. Xây threat model, checklist triển khai và quy trình chẩn đoán lỗi liên quan UID/GID trên host.

## 2. Phân biệt bốn khái niệm dễ nhầm

| Khái niệm | Điều gì thay đổi? | Điều gì **không** được đảm bảo? |
|---|---|---|
| **Ứng dụng non-root** (`USER 10001`, `runAsUser`) | Tiến trình dùng UID không phải 0 **trong namespace mà nó đang chạy** | Không tự tạo user namespace hoặc remap host UID |
| **User namespace** | Tạo phạm vi UID/GID và capability tương đối với namespace cha | Không tự giới hạn CPU/RAM, egress, secret, mount và mọi syscall |
| **Subordinate UID/GID allocation** | Quy định các dải ID ngoài host mà một người dùng được phép yêu cầu ánh xạ | Không tự tạo namespace, không tự cấp quyền filesystem và không tự khởi động container |
| **Rootless container engine** | Daemon/quy trình quản lý container chạy dưới tài khoản host không phải root, dùng user namespaces và các cơ chế liên quan | Không biến workload thành VM, không khiến mọi thao tác hoặc mount trở nên vô hại |

Ngoài ra còn có **Docker userns-remap**: Docker daemon có thể vẫn chạy với đặc quyền root, nhưng UID/GID của tiến trình trong container được ánh xạ sang dải ID khác trên host. Cơ chế này **khác** chế độ Docker Rootless, nơi cả daemon và container hoạt động với quyền của người dùng bình thường theo thiết kế và điều kiện hỗ trợ.

Ví dụ so sánh:

| Triển khai | Docker/Podman daemon hoặc công cụ quản lý | UID 0 trong container nhìn trên host | Ghi chú |
|---|---|---|---|
| Container rootful, không remap | Có đặc quyền host | Thường là UID 0 trên host | Vẫn chịu namespace, capabilities, seccomp, LSM và cấu hình runtime |
| Rootful daemon + userns-remap | Daemon vẫn có đặc quyền | Một UID không đặc quyền được remap | Bảo vệ tiến trình container tốt hơn nhưng daemon vẫn là tài sản đặc quyền |
| Rootless engine (cấu hình phổ biến) | User thường, không phải root | Thường ánh xạ đến UID của user chạy engine | Các UID khác có thể ánh xạ vào subordinate range |
| Non-root trong container nhưng **không** có user namespace | Phụ thuộc engine | UID trong container thường là chính UID số đó trong host namespace | Non-root không đồng nghĩa remap |

Không lấy bảng làm cam kết rằng mọi phiên bản/runtime có cùng bản đồ. Một rootless engine có thể chọn mapping khác, hoặc dùng tùy chọn như `--userns=keep-id` trong Podman. **Bằng chứng quyết định luôn là bản đồ UID/GID thực tế** và quyền của tiến trình đang chạy.

## 3. User namespace hoạt động như thế nào?

### 3.1. Góc nhìn của tiến trình và góc nhìn của kernel

Linux user namespace cho phép tiến trình có một tập định danh và một phạm vi capability trong namespace riêng. Các kernel API kiểm tra quyền dựa vào:

- UID/GID của tiến trình theo ánh xạ giữa namespace.
- Quyền của đối tượng, filesystem, ACL và các mount liên quan.
- Capability trong **user namespace sở hữu tài nguyên** hoặc ngữ cảnh kernel thích hợp.
- Các chính sách khác như seccomp, AppArmor/SELinux, device access và LSM.

**UID 0 trong user namespace riêng không tự có CAP_SYS_ADMIN hoặc quyền root của initial user namespace trên host.** Một số capability có thể được dùng với tài nguyên do user namespace đó sở hữu; nhiều tác vụ trên host vẫn bị từ chối.

### 3.2. Minh họa hai không gian danh tính

~~~mermaid
flowchart LR
    A["Host user alice<br/>UID 1000 / GID 1000"] --> E["Rootless engine / user namespace"]
    S["Host subordinate IDs<br/>UID 231072..296607<br/>GID 231072..296607"] --> E
    E --> C["Container"]
    C --> R["Container UID 0<br/>→ host UID 1000"]
    C --> N["Container UID 10001<br/>→ host UID 241072"]
    C --> G["Container GID 10001<br/>→ host GID 241072"]
    H["Host UID 0"] -.->|"Không nằm trong mapping ví dụ"| E
~~~

Giả sử user namespace có bản đồ:

~~~text
container ID  host/parent ID  số lượng
0             1000            1
1             231072          65536
~~~

Hàng đầu ánh xạ duy nhất container UID 0 sang host UID 1000. Hàng thứ hai ánh xạ:

- Container UID 1 → host UID 231072.
- Container UID 10001 → host UID 241072.
- Container UID 65536 → host UID 296607.

Con số 241072 xuất phát từ phép tính `231072 + (10001 - 1)`. Dải 65536 ID từ 231072 đến 296607 là dải **inclusive**.

**Lưu ý với namespace lồng nhau:** trường “outside” trong `uid_map` chỉ ID của **namespace cha trực tiếp**, không nhất thiết là ID thuộc initial user namespace của host. Nếu có nhiều cấp user namespace, cần ghép các ánh xạ qua từng cấp trước khi đưa ra kết luận về host ID.

### 3.3. Không ánh xạ có nghĩa gì?

Nếu một UID/GID không có dòng nào bao phủ trong bản đồ, kernel không thể chuyển đổi ID đó theo chiều tương ứng. Khi quan sát ownership ở namespace khác, giá trị **overflow ID** (thường được hiển thị là 65534, nhưng có thể cấu hình) có thể xuất hiện thay cho ID không ánh xạ. Một syscall yêu cầu ID không được ánh xạ cũng có thể thất bại tùy thao tác.

Do đó, `ls -ln` trong container hiển thị UID 65534 không tự chứng minh file thực sự thuộc user `nobody` trên host. Phải so sánh mapping với ownership thực ở host và mount semantics.

## 4. Subordinate UID/GID là gì?

**Subordinate user/group IDs** là các dải ID được quản lý để một tài khoản có thể dùng trong ánh xạ user namespace. Trên nhiều bản phân phối Linux, thông tin cấp phát nằm trong:

- `/etc/subuid` — các dải subordinate **user IDs**.
- `/etc/subgid` — các dải subordinate **group IDs**.

Ví dụ minh họa:

~~~text
# /etc/subuid
alice:231072:65536
bob:296608:65536

# /etc/subgid
alice:231072:65536
bob:296608:65536
~~~

Mỗi dòng theo dạng:

~~~text
owner:start_id:count
~~~

Ở ví dụ trên, `alice` được cấp 65536 UID bắt đầu từ 231072 và 65536 GID bắt đầu từ 231072. `bob` dùng dải khác, không chồng lấn. **UID và GID là hai không gian đánh số riêng**, nên giá trị số giống nhau trong hai tệp không biến một UID thành GID.

Các tệp có thể có nhiều dòng cho một owner; cơ chế lookup có thể phụ thuộc cấu hình hệ thống/nguồn danh tính. Phải xem chính sách tổ chức và công cụ quản trị tài khoản của nền tảng, không tự giả định mọi host có một dải duy nhất cho mỗi user.

### 4.1. Một cấp phát subordinate ID không phải một tài khoản root

Dải 231072–296607 là các **ID số ở host**, không phải hàng chục nghìn người dùng đăng nhập có mật khẩu và cũng không mang đặc quyền đặc biệt chỉ vì tên là subordinate. Trong phép kiểm tra filesystem ở host, chúng vẫn là các UID/GID được kernel dùng để đánh giá quyền và sở hữu.

Một file trên host có owner UID 241072 có thể thuộc về tiến trình chạy với container UID 10001 theo mapping ví dụ. Trên host, `ls -ln` sẽ hiển thị owner số 241072; trên container, nếu mount và user namespace phù hợp, file có thể hiện là UID 10001.

### 4.2. Vì sao phải quản lý dải và chống trùng?

Nếu nhiều dịch vụ được cấp chồng các subordinate ranges, những tiến trình vốn được thiết kế ở các miền tin cậy riêng có thể cùng ánh xạ đến một UID/GID host. Điều này làm phức tạp ranh giới quyền trên filesystem, nhận diện trong audit và xử lý dữ liệu dùng chung.

Các nguyên tắc cấp phát:

1. Cấp dải từ một nguồn quản trị đáng tin, có inventory và ownership rõ ràng.
2. Tránh dải chồng lấn giữa các principal theo chính sách cô lập của tổ chức.
3. Tránh cấp trùng với UID/GID thực dùng cho dịch vụ, dữ liệu hoặc tài khoản khác trên host.
4. Cấp đủ số ID cho workload và runtime đã chọn; không mở dải lớn vô hạn chỉ để xử lý lỗi.
5. Ghi rõ lifecycle khi tạo/xóa/di chuyển user, nhất là dữ liệu volume còn owner ID cũ.
6. Trong môi trường nhiều host, xác định chiến lược đồng nhất ID nếu chia sẻ lưu trữ; dải số ở host A không tự đồng nhất với host B.

Một số hướng dẫn Docker Rootless sử dụng **ít nhất 65.536 subordinate UIDs và GIDs** cho thiết lập phổ biến. Yêu cầu cụ thể phải xác minh theo engine, phiên bản và phương án cấu hình; không áp ngưỡng này như quy tắc chung cho mọi user namespace hoặc runtime.

### 4.3. Đọc cấu hình mà không chỉnh host

Trên Linux host lab có quyền đọc:

~~~bash
id
id -u
id -g

# Chỉ xem dòng của tài khoản đang đăng nhập:
grep "^$(id -un):" /etc/subuid
grep "^$(id -un):" /etc/subgid
~~~

Nếu không có dòng phù hợp, có thể tài khoản chưa được cấp subordinate ranges hoặc hệ thống dùng nguồn quản lý khác. Không tạo/sửa `/etc/subuid` và `/etc/subgid` thủ công trên node production khi chưa có quyền quản trị và quy trình cấp phát.

## 5. Giải mã uid_map và gid_map trong /proc

Các tệp quan trọng:

- `/proc/<pid>/uid_map` — ánh xạ UID cho user namespace của tiến trình.
- `/proc/<pid>/gid_map` — ánh xạ GID cho user namespace của tiến trình.
- `/proc/<pid>/setgroups` — trạng thái kiểm soát khả năng gọi `setgroups(2)` trong user namespace, khi tệp có mặt.
- `/proc/<pid>/ns/user` — liên kết đại diện cho user namespace của tiến trình.

### 5.1. Định dạng ba cột

Ví dụ:

~~~text
$ cat /proc/self/uid_map
         0       1000          1
         1     231072      65536

$ cat /proc/self/gid_map
         0       1000          1
         1     231072      65536
~~~

Ba cột theo thứ tự:

1. **ID bắt đầu bên trong** user namespace hiện tại.
2. **ID bắt đầu bên ngoài** (namespace cha trực tiếp).
3. **Số lượng ID liên tiếp** trong đoạn ánh xạ.

Với một dòng `inside_start outside_start length`, khi `inside_id` nằm trong đoạn hợp lệ:

\[
\operatorname{outside\_id}
=\operatorname{outside\_start}
+(\operatorname{inside\_id}-\operatorname{inside\_start})
\]

Điều kiện là:

\[
\operatorname{inside\_start}\le\operatorname{inside\_id}
<\operatorname{inside\_start}+\operatorname{length}
\]

Trong ví dụ, container UID 10001 thuộc đoạn bắt đầu ở 1, nên ánh xạ ra 231072 + 10000 = **241072**. UID 0 thuộc dòng đầu nên ánh xạ ra host UID **1000**, không phải 231071.

Lưu ý định dạng: các số là **giá trị thập phân**, các hàng không cần phải sắp đúng như ví dụ, và một user namespace có thể có nhiều đoạn không liên tục tùy mapping được thiết lập.

### 5.2. GID mapping không thể suy ra từ UID mapping

Ngay cả khi các tệp `uid_map` và `gid_map` có vẻ tương tự, chúng điều khiển hai không gian danh tính độc lập. Nếu container chạy:

~~~bash
id -u
id -g
id -G
~~~

`id -G` còn liệt kê các **supplementary groups** mà tiến trình thuộc về. Đây là yếu tố quan trọng khi đánh giá quyền nhóm trên bind mount. Không chỉ nhìn UID owner mà bỏ qua GID, mode, ACL và supplementary groups.

### 5.3. Vai trò của /proc/<pid>/setgroups

Việc thay đổi GID map của một user namespace không có quyền rộng còn liên quan đến các quy tắc an toàn chống việc tạo đặc quyền thông qua supplementary groups. Trên Linux, có cơ chế đặt `setgroups` thành `deny` trong các tình huống thích hợp trước khi ghi GID map.

Các công cụ và runtime có thể xử lý chi tiết này thay ứng dụng. **Không tự ghi vào `/proc/<pid>/gid_map` hoặc `setgroups` của tiến trình production** để “sửa permission”; quy tắc kernel khá chặt chẽ và thao tác sai có thể làm môi trường không hoạt động.

### 5.4. Đọc namespace, không suy đoán từ id

~~~bash
id
readlink /proc/self/ns/user
cat /proc/self/uid_map
cat /proc/self/gid_map
cat /proc/self/setgroups
~~~

Tệp `setgroups` có thể không có sẵn hoặc hiển thị khác theo môi trường. Nếu lệnh `id` in `uid=0(root)` nhưng `uid_map` ánh xạ 0 → 1000, kết luận đúng là **UID 0 trong namespace đó tương ứng UID 1000 ở namespace cha**, không phải root toàn bộ host.

## 6. newuidmap, newgidmap và kiểm soát việc tạo ánh xạ

Một tiến trình không đặc quyền không được tự ý vẽ ánh xạ mọi UID/GID host tùy thích. Kernel giới hạn việc ghi mapping; trên nhiều bản phân phối, rootless runtime dùng hai helper:

- `newuidmap`: hỗ trợ thiết lập user ID mapping theo quyền được cấp.
- `newgidmap`: hỗ trợ thiết lập group ID mapping theo quyền được cấp.

Các helper thường thuộc gói phần mềm quản lý tài khoản (như shadow utilities) và có thể được cài với cơ chế đặc quyền có giới hạn để thực hiện thao tác kernel được ủy quyền. Chúng kiểm tra mapping dựa trên quyền và subordinate ranges được cấp phát, thay vì cho caller ánh xạ tùy ý UID 0 của host.

### 6.1. Chuỗi hoạt động ở mức khái niệm

~~~mermaid
sequenceDiagram
    participant U as User thường trên host
    participant R as Rootless runtime
    participant H as newuidmap/newgidmap
    participant K as Linux kernel
    participant F as /etc/subuid và /etc/subgid
    U->>R: Yêu cầu chạy container
    R->>K: Tạo user namespace
    R->>H: Yêu cầu thiết lập mapping phù hợp
    H->>F: Kiểm tra dải ID được ủy quyền
    H->>K: Ghi mapping theo điều kiện kernel
    K-->>R: Namespace có bản đồ UID/GID
    R->>K: Khởi tạo process, mount, network theo quyền
    K-->>U: Container chạy với host privileges giới hạn
~~~

Sơ đồ rút gọn. Thứ tự và công cụ thực tế phụ thuộc Docker Rootless, Podman hoặc runtime khác, kernel, user namespaces và phương án thiết lập.

### 6.2. Những lỗi không nên “sửa nhanh” bằng đặc quyền

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `newuidmap: command not found` | Thiếu helper/phần mềm cần thiết | Nhờ platform team cài theo package quản lý và policy |
| Mapping báo `Operation not permitted` | User namespace bị hạn chế, không có subordinate range, helper thiếu quyền hoặc rule không hợp lệ | Kiểm tra kernel policy, config dải, helper và logs |
| Không ánh xạ được UID trong image | Dải ID quá hẹp hoặc userns config không tương thích | Đánh giá số ID cần dùng, thay mapping có quản trị |
| Group mapping thất bại | Chưa có `subgid` hợp lệ, quy tắc `setgroups` hoặc helper sai | Kiểm tra nguyên nhân, không dùng `chmod 777` để né lỗi |
| Host file hiển thị UID lạ | File owner là subordinate ID hoặc không được ánh xạ | Đối chiếu cả host và container, kiểm tra mount |

Không tự sửa bit setuid của `newuidmap`/`newgidmap`, vô hiệu hóa userns restrictions hoặc dùng `sudo docker` như lối thoát không kiểm soát. Những thao tác đó thay đổi mô hình an toàn và cần review.

## 7. Quyền trên host: ai thực sự có thể đọc, ghi hoặc chown?

### 7.1. Quyền DAC dựa trên UID/GID đã ánh xạ

Linux kiểm tra quyền filesystem bằng các định danh kernel của tiến trình và object, kết hợp mode, ACL, supplementary groups, mount flags, LSM và các điều kiện khác.

Giả sử trên host:

~~~text
Host user alice có UID 1000, GID 1000.
/home/alice/private.txt có owner 1000:1000, mode 0600.
Container UID 0 → host UID 1000.
Container UID 10001 → host UID 241072.
~~~

Với bind mount cho phép đọc:

- Process container UID 0 thường có thể đọc `private.txt` vì map sang **host UID 1000**, là owner của file; vẫn phụ thuộc mount và LSM.
- Process container UID 10001 **không có quyền owner** đối với file host UID 1000 chỉ vì nó chạy trong cùng container. Nếu không được cho phép qua group/ACL/other, việc đọc sẽ thất bại.
- Không có “quyền root trên host” được suy ra từ tên `root` trong container. Quyền truy cập ở ví dụ đến từ UID 1000 của chính người dùng host.

Đây là một lý do rootless không đồng nghĩa “container không thể đọc file của user chạy engine”. Nếu người dùng bind-mount thư mục chứa mã nguồn, credentials, SSH keys hoặc cloud config, container rootless được cấp khả năng truy cập mount đó có thể thao tác trên những file mà host user của nó được phép truy cập.

### 7.2. File owner nhìn từ hai phía

Với mapping ví dụ:

| Owner thực trên host | Owner nhìn trong container | Giải thích |
|---:|---:|---|
| 1000 | 0 | Ánh xạ trực tiếp dòng 0 → 1000 |
| 231072 | 1 | Bắt đầu subordinate range |
| 241072 | 10001 | Container UID 10001 trong dải thứ hai |
| 296607 | 65536 | ID cuối được ánh xạ trong ví dụ |
| 0 | Có thể thành overflow ID | Host root UID không được ánh xạ bởi mapping mẫu |

Khác biệt hiển thị cũng phụ thuộc mount idmapping, filesystem và các namespace lồng nhau. Không dùng bảng này như khẳng định về một Podman container có `--userns=keep-id` hoặc về mọi bản Linux.

### 7.3. Chown từ bên trong không đồng nghĩa chown thành root host

Nếu process container có quyền phù hợp để gọi `chown` trên một file, owner mới phải được ánh xạ qua user namespace và được kernel cho phép thay đổi. Ví dụ một lệnh đổi owner thành container UID 10001 có thể khiến host thấy file có owner UID 241072, **không phải** 10001 hay root host.

Tuy nhiên, quyền gọi `chown` không tự có: mode, capabilities trong đúng user namespace, mount, filesystem/LSM và ownership thực tế vẫn có thể chặn. Tránh cấp quyền `CAP_CHOWN` rộng hoặc chạy privileged chỉ để sửa lỗi permission trên volume.

### 7.4. Nhận diện số không đồng nghĩa với danh tính doanh nghiệp

Host có thể không có tên người dùng tương ứng UID 241072; `ls -l` có thể hiển thị số. Điều này bình thường khi một subordinate UID được dùng cho file owner. Để truy vết, cần bản đồ quản trị user namespaces và subordinate ranges, không chỉ tra `/etc/passwd`.

Trong incident response, log nên ghi **UID/GID số**, process/container ID, namespace identifiers và mapping thực tế tại thời điểm thu thập. Một tên `root` bên trong container dễ gây hiểu sai phạm vi đặc quyền.

## 8. Bind mount, named volume và vấn đề owner không khớp

### 8.1. Vì sao permission denied xảy ra?

Ví dụ ứng dụng trong image dùng:

~~~dockerfile
FROM alpine:3.20
RUN addgroup -S app && adduser -S -G app -u 10001 app
USER 10001:10001
WORKDIR /app
CMD ["sh", "-c", "id; sleep 3600"]
~~~

Nếu runtime ánh xạ UID 10001 → host UID 241072, nhưng thư mục bind mount có owner host UID 1000, mode `0700`, process trong container có thể không truy cập được thư mục. Thay `USER 10001` bằng `USER root` có thể khiến quyền hoạt động trong một mapping cụ thể (vì container UID 0 → host UID 1000), nhưng đây **không phải cách xử lý chuẩn** cho mọi service.

Các phương án thích hợp hơn:

1. Cấp đúng quyền nhóm/ACL cho owner thực trên host theo nguyên tắc least privilege.
2. Dùng volume do runtime quản lý, kiểm tra cách ID được ánh xạ trên volume đó.
3. Dùng cơ chế idmapped mounts hoặc tùy chọn volume mapping có hỗ trợ, sau khi đánh giá semantics và quyền.
4. Chọn thiết kế workload non-root và volume ownership nhất quán ngay từ build/deploy.
5. Tránh mount các thư mục home/secret không cần thiết; chỉ mount chính xác dữ liệu ứng dụng cần.

Không dùng `chmod -R 777`, `chown -R` một cách mù quáng trên data directory dùng chung hoặc mount NFS. Những thao tác này có thể mở rộng quyền hoặc phá ownership đối với workload khác.

### 8.2. Bind mount khác named volume

| Cơ chế | Đặc điểm | Rủi ro/câu hỏi |
|---|---|---|
| **Bind mount** | Đưa đường dẫn host có sẵn vào container | Owner/mode/ACL/SELinux và mapping giữa hai phía có khớp không? |
| **Named volume** | Runtime quản lý nơi lưu và lifecycle | Runtime khởi tạo/chown dữ liệu thế nào; volume có được dùng lại giữa mapping khác không? |
| **Tmpfs** | Dữ liệu tạm trên bộ nhớ theo mount policy | Dung lượng, quyền, memory pressure và tính mất dữ liệu sau dừng |
| **CSI/PVC trên Kubernetes** | Storage do CSI/cluster cung cấp | fsGroup, NFS root_squash, SELinux, CSI driver, idmap support |

Không cho rằng named volume luôn tự sửa mọi lỗi UID/GID; dữ liệu đã được tạo ở phiên bản trước hoặc khi mapping thay đổi có thể vẫn mang owner cũ.

### 8.3. Idmapped mounts

Một số kernel/filesystem/runtime hỗ trợ **idmapped mounts**, cho phép trình bày ownership của file khác đi **trên một mount cụ thể** mà không phải `chown` đệ quy tất cả inode. Cơ chế này có thể hữu ích khi kết hợp rootless/userns với volume.

Nhưng:

- Hỗ trợ phụ thuộc kernel, filesystem, runtime và loại mount.
- Idmapped mount thay đổi góc nhìn quyền theo mount, không có nghĩa ID thực trên backing filesystem đã đổi.
- Cần kiểm tra tương tác với SELinux, ACL, NFS/remote storage và những thiết kế chia sẻ dữ liệu.
- Không tự triển khai idmapped mount trên production chỉ vì lab có thể chạy; cần threat model và xác nhận hỗ trợ.

### 8.4. Mức độ hỗ trợ filesystem

Rootless runtime có thể dùng OverlayFS khi kernel hỗ trợ hoặc cơ chế như `fuse-overlayfs` trong một số môi trường. Remote filesystem như NFS có thể có giới hạn riêng về user namespaces, xattrs, ownership, root squashing và các thao tác mount.

Do đó, một image chạy được trên local ext4/xfs không bảo đảm hoạt động tương tự trên NFS, CIFS hoặc CSI volume. Với persistent data, cần thử trên **loại storage thực tế** của môi trường triển khai.

## 9. Rootless Docker: kiểm chứng engine và mapping

### 9.1. Rootless daemon khác rootful daemon

Docker Rootless mode vận hành Docker daemon và các container bằng tài khoản thường trên host theo mô hình hỗ trợ của Docker. Trên một thiết lập phổ biến:

- User có subordinate UID/GID phù hợp.
- Hệ thống có user namespace support và helper được cấu hình.
- Daemon/socket thuộc phiên người dùng, không phải daemon rootful mặc định.
- Kết nối mạng, storage và cgroup management dùng những cơ chế thích hợp với quyền của user.

Docker Rootless mode không giống rootful Docker với `userns-remap` và cũng không giống việc đặt `USER 10001` trong Dockerfile.

### 9.2. Lệnh kiểm tra không thay đổi host

~~~bash
docker context ls
docker info --format '{{json .SecurityOptions}}'
docker info --format '{{.DockerRootDir}}'

# Chỉ để quan sát thông tin container; thay ID bằng container lab hợp lệ:
docker ps
~~~

Một số phiên bản có thể báo tùy chọn security liên quan `rootless` trong `SecurityOptions`. Hãy đối chiếu context và daemon socket/identity thực tế; **không chỉ dựa vào việc CLI chạy không cần sudo** để kết luận daemon rootless. User có thể truy cập rootful daemon qua nhóm `docker`, và quyền kiểm soát socket rootful thường có rủi ro tương đương quyền quản trị host.

### 9.3. Đọc mapping của một container lab

Khi đã **xác nhận Docker daemon rootless**, dùng một container thử nghiệm không nối mạng:

~~~bash
docker run --rm --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges \
  alpine:3.20 sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map'
~~~

Lệnh chỉ in thông tin process, không tạo thay đổi trên host ngoài lifecycle container. Docker có thể cần pull image qua daemon trước khi chạy. Nếu máy chưa có môi trường rootless hợp lệ, **không chuyển sang sudo/rootful Docker chỉ để có kết quả giống ví dụ**.

Kết quả UID 0 → host UID của user cùng với subordinate range là một kiểu mapping phổ biến; kết quả khác có thể do cấu hình engine/runtime hoặc user namespace lồng nhau. Ghi lại output thật và kiểm tra tài liệu phiên bản đang dùng.

### 9.4. Rootless socket vẫn là tài sản nhạy cảm

Rootless Docker thường dùng socket trong runtime directory của user, ví dụ `$XDG_RUNTIME_DIR/docker.sock`; đường dẫn và context cần được xác minh trên host thực tế.

Ai điều khiển socket của engine có thể:

- Tạo container/process với quyền của user vận hành engine.
- Mount các file/thư mục mà user có quyền truy cập theo cấu hình engine.
- Dùng CPU/disk/network và có thể đọc/ghi dữ liệu thuộc phạm vi user đó.

Đây là rủi ro đáng kể ngay cả khi không tương đương root host. Không bind-mount Docker socket vào application container, không expose Docker API qua TCP không kiểm soát và không cấp quyền truy cập socket cho user không tin cậy.

## 10. Rootless Podman: ánh xạ có thể khác Docker

Podman hỗ trợ chạy không cần root; cách tổ chức service, container và mapping phụ thuộc tùy chọn rootless, phiên bản, storage driver và user namespace mode. Một số lệnh tham khảo khi **đã có Podman được cài hợp lệ**:

~~~bash
podman info --format '{{.Host.Security.Rootless}}'
podman unshare cat /proc/self/uid_map
podman unshare cat /proc/self/gid_map
~~~

`podman unshare` chạy lệnh trong môi trường user namespace được Podman dùng cho rootless storage/operation. Đây là điểm quan sát hữu ích, nhưng **không thay việc đọc mapping của container cụ thể**, đặc biệt nếu container sử dụng tùy chọn khác.

Ví dụ lab kiểm tra container:

~~~bash
podman run --rm --network none --read-only \
  --cap-drop ALL \
  docker.io/library/alpine:3.20 \
  sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map'
~~~

Podman hỗ trợ các chế độ namespace như `keep-id` hoặc `auto` ở những phiên bản/cấu hình nhất định. Các chế độ này có thể ảnh hưởng danh tính nhìn từ container và quyền trên volume. Không copy tùy chọn của Podman sang Docker hay Kubernetes mà không kiểm tra engine có hỗ trợ và semantics có tương đương không.

### 10.1. Khi nào keep-id hữu ích?

Một số workflow phát triển muốn container process có UID/GID tương thích với tài khoản host để sửa file trong working directory mà không làm dữ liệu bị sở hữu bởi subordinate ID lạ. Chế độ như `--userns=keep-id` của Podman có thể phục vụ mục tiêu này trong các điều kiện hỗ trợ.

Tuy nhiên:

- Không kết luận tất cả các UID trong container đều mapping 1:1.
- Không dùng keep-id như cách né kiểm soát quyền của volume nhạy cảm.
- Kiểm tra quyền file thực tế và mapping bằng `uid_map/gid_map`, không suy luận từ tên mode.

## 11. Lab A — Tính ánh xạ từ dữ liệu mẫu

**Mục tiêu:** hiểu cách các đoạn mapping chuyển UID/GID và giải thích ownership mà không chạy daemon đặc quyền.

### 11.1. Dữ liệu

Giả sử user `alice` trên host có UID/GID 1000; subordinate ranges:

~~~text
/etc/subuid: alice:231072:65536
/etc/subgid: alice:231072:65536
~~~

Mapping giả định:

~~~text
uid_map:
0 1000 1
1 231072 65536

gid_map:
0 1000 1
1 231072 65536
~~~

Tính host identity cho các ID:

| Container ID | Host ID | Lập luận |
|---:|---:|---|
| 0 | 1000 | Hàng ánh xạ riêng |
| 1 | 231072 | Đầu dải subordinate |
| 100 | 231171 | 231072 + (100 − 1) |
| 10001 | 241072 | 231072 + (10001 − 1) |
| 65536 | 296607 | ID cuối trong đoạn |
| 65537 | Không có ánh xạ trong ví dụ | Nằm ngoài cả hai đoạn |

Hai file UID và GID mapping trong ví dụ giống nhau, nhưng tính toán phải được thực hiện **riêng**. Nếu GID 10001 ánh xạ khác UID 10001, các kiểm tra group/ACL trên host cũng sẽ khác.

### 11.2. Bài tập ứng dụng

1. Host file `config.yml` có owner `1000:1000` và mode `0600`. Process container UID/GID 0:0 có thể đọc khi mount chỉ đọc và LSM cho phép không?
2. Process container UID/GID 10001:10001 có thể đọc file đó với mode `0600` không?
3. Một file do container UID 10001 tạo thành công trong một volume phù hợp có thể mang owner UID số nào trên host?
4. Host file có owner UID 0, mode `0644`. Process container non-root có thể đọc theo quyền `other` không? Có thể ghi không?
5. Tại sao `root` trong container không mặc nhiên chown file host thuộc UID 0?

**Gợi ý:**

- Câu 1: với mapping này, UID container 0 tương ứng host UID 1000, nên xét owner access; vẫn phụ thuộc mount/LSM.
- Câu 2: không, trừ khi có cơ chế quyền bổ sung phù hợp hoặc mount mapping khác.
- Câu 3: thường host UID 241072 theo mapping đã nêu.
- Câu 4: quyền `other read` có thể cho đọc, nhưng không được ghi khi không có quyền khác.
- Câu 5: capability/UID 0 có phạm vi user namespace; host UID 0 không được mapping và còn nhiều kiểm tra quyền.

## 12. Lab B — Quan sát an toàn trên rootless runtime

Lab này chỉ thực hiện khi đã có rootless Docker hoặc Podman hợp lệ trên **máy Linux phát triển/lab**, không thay chính sách tài khoản của host và không dùng `sudo` để cưỡng ép chạy engine.

### 12.1. Kiểm tra hệ thống trước

Chạy trên host:

~~~bash
id -u
id -g
grep "^$(id -un):" /etc/subuid
grep "^$(id -un):" /etc/subgid
~~~

Sau đó chọn **một** runtime rootless được cài và được phép dùng; không chạy cả Docker lẫn Podman nếu không cần.

Với Docker Rootless:

~~~bash
docker info --format '{{json .SecurityOptions}}'
docker run --rm --network none --read-only --cap-drop ALL \
  alpine:3.20 \
  sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map'
~~~

Với Podman rootless:

~~~bash
podman info --format '{{.Host.Security.Rootless}}'
podman run --rm --network none --read-only --cap-drop ALL \
  docker.io/library/alpine:3.20 \
  sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map'
~~~

Image Alpine là ví dụ để quan sát; trong môi trường tổ chức phải dùng image được phép và pin digest khi triển khai thật. Các lệnh không yêu cầu mạng từ container nhưng engine có thể truy cập registry để tải image trước khi chạy.

### 12.2. Kiểm tra bind mount bằng file giả không nhạy cảm

Thực hành tiếp theo **chỉ** trên thư mục tạm mới tạo bằng tài khoản của bạn. Không mount `$HOME` nguyên thư mục, `~/.ssh`, Docker socket, Kubernetes credentials hoặc thư mục secret.

~~~bash
LAB_DIR="$(mktemp -d)"
chmod 700 "$LAB_DIR"
printf 'lab-data-only\n' > "$LAB_DIR/note.txt"
chmod 600 "$LAB_DIR/note.txt"
stat -c '%u:%g %a %n' "$LAB_DIR" "$LAB_DIR/note.txt"
~~~

Với Docker Rootless:

~~~bash
docker run --rm --network none --cap-drop ALL \
  --mount "type=bind,src=$LAB_DIR,dst=/work,readonly" \
  alpine:3.20 \
  sh -c 'id; ls -ln /work; cat /work/note.txt; cat /proc/self/uid_map'
~~~

Nếu rootless engine có ánh xạ container UID 0 → host UID hiện tại, process container UID 0 thường có thể đọc file host mode `0600` thuộc user đó, miễn là bind mount và LSM cho phép. **Không suy rộng kết luận này cho mọi mapping hoặc storage backend.**

Thử dùng process UID không phải 0, vẫn mount **chỉ đọc**:

~~~bash
docker run --rm --network none --cap-drop ALL \
  --user 10001:10001 \
  --mount "type=bind,src=$LAB_DIR,dst=/work,readonly" \
  alpine:3.20 \
  sh -c 'id; ls -ln /work; cat /work/note.txt; cat /proc/self/uid_map'
~~~

Theo mapping và mode `0700`/`0600` của ví dụ, process UID 10001 được ánh xạ thành subordinate UID khác host owner và **có thể nhận Permission denied**. Đây là quan sát có chủ đích, **không phải dấu hiệu rootless hỏng**. Một số hệ thống có idmapped mounts, SELinux restrictions hoặc mapping khác sẽ cho kết quả khác; ghi lại bối cảnh.

**Nếu dùng Podman:** thay phần `docker run` bằng lệnh `podman run` tương đương và mount `-v "$LAB_DIR:/work:ro"` nếu đó là cú pháp hỗ trợ của phiên bản đang dùng. Với SELinux, mount labeling có thể cần cấu hình khác; không tự ý nới SELinux hay sửa label của thư mục chứa dữ liệu thật để làm lab thành công.

### 12.3. Dọn lab đúng phạm vi

Trước khi xóa, xác minh biến còn trỏ đến đúng thư mục được tạo bằng `mktemp`:

~~~bash
printf 'Lab directory: %s\n' "$LAB_DIR"
ls -la "$LAB_DIR"
~~~

Chỉ khi đã xác nhận đây là thư mục tạm riêng của lab và chứa duy nhất file giả:

~~~bash
rm -f -- "$LAB_DIR/note.txt"
rmdir -- "$LAB_DIR"
~~~

Không chạy lệnh xóa nếu biến `LAB_DIR` rỗng, bị thay đổi hoặc trỏ đến thư mục khác. Trong môi trường có dữ liệu quan trọng, thao tác mount/dọn dẹp phải được review để bảo đảm không đụng bất kỳ file ngoài lab.

### 12.4. Báo cáo quan sát

Ghi lại một bảng nhỏ:

| Đối tượng | UID/GID trong container | UID/GID host tương ứng | Có đọc file mode 0600? |
|---|---|---|---|
| Runtime rootless và host user | Theo `id` | Theo host `id` | Không áp dụng |
| Container mặc định | Theo `id`, `uid_map`, `gid_map` | Tính từ mapping | Ghi kết quả thật |
| Container `--user 10001:10001` | 10001:10001 | Tính từ mapping | Ghi kết quả thật |

Không thay kết quả đo bằng con số ví dụ; kết luận phải dựa trên runtime mà bạn vừa kiểm tra.

## 13. Lab C — User namespace tối thiểu không cần container engine

Khi hệ thống Linux cho phép tạo unprivileged user namespace, có thể thử lệnh **chỉ quan sát**, không cần Docker/Podman:

~~~bash
unshare --user --map-root-user sh -c \
  'id; cat /proc/self/uid_map; cat /proc/self/gid_map; readlink /proc/self/ns/user'
~~~

`--map-root-user` ánh xạ user hiện tại sang UID/GID 0 trong namespace mới theo cơ chế mà `unshare` hỗ trợ, không yêu cầu tự sửa `/etc/subuid`. Đây thường là **mapping một ID**, khác với mapping có nhiều subordinate IDs của rootless engine.

Nếu kernel hoặc policy cấm unprivileged user namespaces, lệnh có thể báo `Operation not permitted`. Không vô hiệu hóa chính sách kernel/userns ở host để ép lab chạy. Việc bị từ chối cũng là kết quả học tập: khả năng tạo namespace chịu chính sách của hệ thống.

Không dùng lệnh này để thao tác mount, thiết bị hay file host; mục tiêu chỉ là so sánh `id` với `uid_map/gid_map`.

## 14. Kubernetes: runAsUser không đồng nghĩa rootless

Trong Kubernetes, có ít nhất ba lớp quyết định danh tính:

1. **Image:** `USER` trong Dockerfile/OCI image metadata.
2. **Pod/Container security context:** `runAsUser`, `runAsGroup`, `runAsNonRoot`, `fsGroup` và các điều kiện khác.
3. **Kubelet/container runtime và host:** user namespace mapping, storage/mount ID mapping và cách triển khai node.

Ví dụ workload non-root:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: id-observer
  namespace: rootless-lab
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: observer
      image: alpine:3.20
      command: ["/bin/sh", "-c"]
      args:
        - 'id; cat /proc/self/uid_map; cat /proc/self/gid_map; sleep 30'
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "20m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
~~~

**Đây là Pod non-root, chưa tự khẳng định chạy trong user namespace riêng.** Nếu runtime không bật user namespace cho Pod, UID 10001 trong container thường tương ứng UID số 10001 trong host user namespace, chứ không phải subordinate UID do PodSpec này tự tạo.

Kubernetes có hỗ trợ chạy Pod với user namespaces ở các phiên bản/nền tảng đáp ứng điều kiện. Những triển khai hỗ trợ field `spec.hostUsers: false` có thể yêu cầu user namespace cho Pod, nhưng khả năng hoạt động phụ thuộc **phiên bản Kubernetes, feature support, kernel, CRI/runtime, volume và policy node**. Không sao chép field này sang cluster chưa hỗ trợ rồi coi đó là cách kích hoạt rootless Docker daemon.

Ví dụ phần cấu hình **chỉ áp dụng sau khi đã xác minh cluster hỗ trợ**:

~~~yaml
spec:
  hostUsers: false
~~~

**User namespace cho Pod không đồng nghĩa kubelet/container runtime daemon đang chạy rootless.** Một runtime do host quản trị vẫn có thể tạo Pod user namespace để giảm quyền của container. Cần xác minh cả hai khái niệm riêng.

### 14.1. fsGroup và quyền volume

`fsGroup` có thể hỗ trợ việc dùng quyền nhóm trên một số loại volume, tùy CSI driver, filesystem và chính sách của cluster:

~~~yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 2000
~~~

Điều đó **không bảo đảm** tất cả volume tự đổi owner/mode hoặc mọi filesystem đều cho write. Một số CSI driver quản lý quyền riêng; remote storage có thể có root_squash, ACL hoặc ID mapping khác. Nếu có user namespace, còn cần xét ID mapping giữa Pod và host/storage.

Trước khi thêm `fsGroup`, hỏi: volume là loại gì, group được phép truy cập ra sao, có secret/mount dùng chung không, ai kiểm soát file owner trên backing store?

### 14.2. Chẩn đoán trong Pod

~~~bash
kubectl -n <namespace> exec <pod> -c <container> -- id
kubectl -n <namespace> exec <pod> -c <container> -- cat /proc/self/uid_map
kubectl -n <namespace> exec <pod> -c <container> -- cat /proc/self/gid_map
kubectl -n <namespace> describe pod <pod>
kubectl -n <namespace> get pod <pod> -o yaml
~~~

Khi xem Pod YAML hoặc logs, tránh đưa secret, token và env nhạy cảm vào ticket không được kiểm soát. Đối chiếu output với policy của node/pod và kiểm tra backing storage qua đội platform nếu cần.

## 15. Rootless không thay thế các lớp bảo mật khác

~~~mermaid
flowchart TD
    SRC["Source / CI / SBOM"] --> IMG["Image đã được đánh giá + ký"]
    IMG --> REG["Registry với quyền và policy"]
    REG --> R["Rootless / user namespace"]
    R --> N["Non-root + capabilities + no_new_privs"]
    R --> F["Host UID/GID mapping + mount permissions"]
    R --> K["Seccomp / AppArmor / SELinux"]
    R --> C["Cgroups + network + secrets policy"]
    N --> O["Runtime monitoring / audit / ứng phó"]
    F --> O
    K --> O
    C --> O
~~~

Rootless có thể làm giảm hậu quả của một số kịch bản đòi quyền root host, nhưng không tự ngăn:

- Lỗ hổng RCE ở ứng dụng.
- Đọc secret vốn được mount/cấp cho process.
- Kết nối egress trái phép, gọi API bằng credential hiện có.
- Tấn công vào kernel shared giữa các container.
- Lạm dụng quyền socket rootless engine của host user.
- Lỗi resource exhaustion khi chưa giới hạn cgroups, PID, file descriptors, disk.
- Thay image độc hại trong chuỗi cung ứng nếu registry/CI chưa có policy.

**Rootless giảm đặc quyền; không tạo ranh giới bảo mật tương đương một máy ảo riêng kernel.** Khi cần mức cô lập mạnh hơn, cân nhắc sandboxed runtime/VM isolation cùng chính sách bảo mật thích hợp.

## 16. Threat modeling: subordinate IDs và filesystem

### 16.1. Tác nhân và tài sản

Tác nhân có thể là: kẻ tấn công RCE trong workload, developer chạy image không tin cậy, service nội bộ có quyền đọc rootless socket, người vận hành cấu hình dải ID trùng hoặc người dùng khác trên host.

Tài sản gồm: dữ liệu home directory của user chạy rootless engine, filesystem volume dùng chung, container image và storage, quyền host user, credentials CI/Kubernetes, subordinate ranges, mapping đã dùng và khả năng audit.

### 16.2. Bốn kịch bản trọng tâm

| Kịch bản | Tiền điều kiện | Hậu quả có thể | Kiểm soát |
|---|---|---|---|
| **Bind mount dữ liệu nhạy cảm** | Rootless container được mount một thư mục host user có quyền đọc | Ứng dụng bị xâm nhập có thể đọc file được cấp trên mount | Mount đúng thư mục, chỉ đọc khi có thể, không mount secrets/socket |
| **Subordinate ranges chồng lấn** | Hai principal được quản trị mapping trùng ID | Ranh giới ownership và audit trên host bị mơ hồ | Quản lý dải tập trung, kiểm tra overlap, inventory |
| **Lỗi owner sau di chuyển node** | Storage chứa file subordinate UID cũ, host mới dùng dải khác | Permission denied hoặc ownership không khớp | Chiến lược ID nhất quán, migration có kế hoạch, backup và kiểm thử |
| **Rootless socket bị lộ** | Process không tin cậy có thể điều khiển socket của engine | Tạo container/mount dữ liệu trong quyền host user; chiếm tài nguyên | Quyền socket tối thiểu, cô lập account, không mount socket vào app |

### 16.3. Câu hỏi phải trả lời khi review

1. User nào sở hữu rootless daemon/socket? User đó đọc được những thư mục host nào?
2. Container process chạy UID/GID nào **trong namespace**, ánh xạ ra host thế nào?
3. Có supplementary groups, ACL hoặc idmapped mounts làm thay đổi quyền thực tế không?
4. Có quyền bind mount hostPath, socket hoặc credential nào không cần thiết?
5. Subordinate range có bị trùng với tài khoản/service hoặc dải workload khác không?
6. Mapping có nhất quán giữa các host nếu volume di chuyển không?
7. Rootless engine có cgroups, network và storage phù hợp để hạn chế resource abuse không?
8. Có thể truy vết container ID → user namespace → host owner → image digest → CI release không?

## 17. Vấn đề thực tế: quyền socket, cổng mạng và cgroups

### 17.1. Socket và API runtime

Nguy cơ từ Docker socket rootful thường rất cao vì quyền điều khiển rootful daemon có thể dẫn đến quyền host. Rootless socket có phạm vi dưới host user nhưng vẫn cần bảo vệ chặt. Không để mọi user đọc socket, không chia sẻ qua một volume giữa các ứng dụng không tin cậy và không dùng nó như API công cộng.

### 17.2. Cổng đặc quyền

Rootless network stack có thể dùng proxy/forwarder hoặc cơ chế mạng khác. Bind port thấp trên host có thể bị hạn chế tùy kernel sysctl, daemon networking và quyền thích hợp. Cần kiểm tra kiến trúc thật, không bật privileged hoặc thay sysctl toàn host khi chỉ cần expose ứng dụng qua reverse proxy.

Ứng dụng trong container có thể nghe cổng 8080, còn ingress/load balancer xử lý 80/443. Điều này thường dễ bảo vệ và vận hành hơn ép rootless runtime trực tiếp bind host port đặc quyền.

### 17.3. Resource limits

Rootless engine có thể phụ thuộc **cgroup v2** và systemd delegation hoặc phương án tương đương để áp một số CPU/memory/PID limits. Khi thiếu quyền delegation, một số cơ chế giới hạn không hoạt động đúng như mong muốn dù lệnh tạo container thành công.

Hãy xác minh giới hạn thực tế (ví dụ `cpu.max`, `memory.max`, `pids.max` trên cgroup v2 khi có mount và quyền phù hợp) cùng runtime inspect và metrics. Không suy rằng vì daemon rootless nên một container không thể gây quá tải tài nguyên.

## 18. Chẩn đoán theo triệu chứng

| Triệu chứng | Khả năng nguyên nhân | Kiểm tra đầu tiên | Cách khắc phục ưu tiên |
|---|---|---|---|
| Docker Rootless không khởi động | Thiếu subuid/subgid, helpers, kernel userns, runtime directory | Engine logs, `id`, `/etc/subuid`, `/etc/subgid` | Sửa cấp phát và runtime theo hướng dẫn platform |
| Rootless container chạy như UID 0 | Root mapping hợp lệ vào host UID user | `uid_map`, `gid_map` | Hiểu đúng namespace; không coi đó là root host |
| UID 10001 không đọc được bind mount | UID host tương ứng là subordinate ID khác owner file | `stat` trên host, `ls -ln`/mapping trong container | ACL/group/volume idmap phù hợp, không `chmod 777` |
| File do container tạo hiện owner 241072 trên host | Mapping UID 10001 → 241072 | `stat -c '%u:%g'` và `uid_map` | Giữ mapping nhất quán, tránh đổi dải tùy tiện |
| `ls` hiển thị owner 65534 | ID bên ngoài không được ánh xạ | `uid_map`/`gid_map` và owner host | Sửa mapping/volume một cách có quản trị |
| `newgidmap` thất bại | Thiếu dải subgid, helper hoặc ràng buộc setgroups | Lỗi helper, `/proc/<pid>/setgroups` nếu phù hợp | Sửa cấu hình danh tính, không tắt policy |
| Volume NFS lỗi ownership | NFS root_squash/ACL/ID mapping/driver | Storage configuration, UID/GID thực | Thiết kế quyền backing storage với đội storage |
| Rootless container không bind host port 80 | Privileged ports/forwarder/sysctl | Network setup, port settings | Reverse proxy/host port cao |
| CPU limit không được áp | Cgroup delegation/controller chưa hỗ trợ | cgroup v2, runtime status, metrics | Cấu hình delegation hoặc môi trường hỗ trợ |
| Lỗi SELinux khi mount | Label/context không cho phép | Audit AVC, runtime mount options | Cấp label/volume đúng, không tắt SELinux |
| Pod K8s `runAsUser` không remap host UID | Pod chưa dùng user namespaces | `hostUsers` support, `uid_map`, node runtime | Dùng tính năng userns được cluster hỗ trợ, không suy đoán |

### 18.1. Trình tự điều tra lỗi Permission denied

1. **Xác định thao tác:** open/read/write/chown/mkdir/exec hay bind network?
2. **Đọc ID thực:** `id` của process trong container, cả UID/GID và supplementary groups.
3. **Đọc mapping:** `uid_map` và `gid_map` của đúng process/namespace.
4. **Đọc backing host object:** owner/mode/ACL của file và từng thư mục cha; không chỉ file cuối.
5. **Đọc mount policy:** ro/rw, filesystem, idmapped mount, NFS, SELinux/AppArmor.
6. **Kiểm tra capability/LSM:** `CapEff`, `NoNewPrivs`, policy denial nếu có.
7. **Chọn thay đổi tối thiểu:** group/ACL phù hợp, owner đúng, volume khác hoặc điều chỉnh thiết kế.
8. **Kiểm chứng:** thử cả đường hợp lệ và hành vi đáng bị từ chối, sau đó lưu evidence.

Không bật privileged, vô hiệu hóa SELinux hoặc chown đệ quy toàn bộ volume chỉ vì log có chữ `Permission denied`.

## 19. Quy trình vận hành subordinate ID trong tổ chức

### 19.1. Cấp phát lần đầu

Một quy trình chuẩn nên có:

- Chủ sở hữu tài khoản host/service sẽ chạy rootless engine.
- Môi trường và host pool được phép dùng rootless workloads.
- Dải UID/GID được phân bổ không trùng, inventory có thể tra cứu và công cụ quản lý.
- Chính sách volume/backup/snapshot, ACL và filesystem hỗ trợ.
- Cấu hình kernel/userns, runtime/helper đã được đánh giá.
- Test thực nghiệm với container chạy bằng UID0 và non-root ID.

Ghi mapping cùng chủ sở hữu dữ liệu; nếu sau này chuyển host hoặc xóa account, team biết ai sở hữu những file numeric IDs trên storage.

### 19.2. Thay đổi dải ID

Đổi subordinate range không chỉ là thay một dòng trong `/etc/subuid`. Dữ liệu trên volume hoặc cache runtime có thể vẫn mang owner thuộc range cũ. Quy trình nên:

1. Kiểm kê container/volume và file owner theo dải cũ.
2. Lập kế hoạch ngừng hoặc di chuyển workload phù hợp SLO.
3. Sao lưu dữ liệu và xác minh cơ chế phục hồi.
4. Thay mapping bằng công cụ quản trị được duyệt.
5. Di chuyển ownership một cách **có chọn lọc**, kiểm tra dữ liệu và ACL, tránh tác động ngoài phạm vi.
6. Khởi chạy lại môi trường và kiểm tra UID/GID mappings mới.
7. Xác minh ứng dụng đọc/ghi đúng và không có file quyền rộng bất thường.
8. Cập nhật inventory, rollback và audit.

Không tự động thực hiện `chown -R` trên thư mục dùng chung hoặc filesystem lớn trong production. Nó có thể gây downtime, thay owner ngoài phạm vi, ảnh hưởng snapshot và tạo cơ hội lộ dữ liệu.

### 19.3. Thu hồi khi user/service không còn sử dụng

Khi thu hồi tài khoản rootless:

- Xác định daemon, container, sockets và các session còn chạy.
- Thu hồi credential, dọn socket/data runtime theo quy trình.
- Xác minh volume và dữ liệu subordinate ownership nào cần lưu hoặc chuyển giao.
- Chỉ thu hồi và tái sử dụng range sau khi đã xử lý dữ liệu/ownership và khoảng lưu giữ cần thiết.
- Lưu dấu vết mapping trước đây để phục vụ audit/forensic.

Việc tái sử dụng một range số cho user khác khi dữ liệu cũ còn tồn tại có thể tạo ra đường truy cập ngoài ý muốn.

## 20. Giám sát và ứng phó sự cố rootless

### 20.1. Những tín hiệu cần giám sát

| Lớp | Tín hiệu | Mục đích |
|---|---|---|
| Host identity | Thay đổi `/etc/subuid`, `/etc/subgid`, user/group inventory | Phát hiện thay đổi range trái phép |
| Runtime daemon/socket | Daemon start/stop, socket permissions, connect attempts | Xem ai có quyền điều khiển engine |
| Container process | UID/GID, userns inode, `uid_map/gid_map`, process tree | Liên hệ danh tính bên trong với host |
| File/volume | Ownership chuyển range, permission/ACL changes, unexpected mounts | Phát hiện sửa quyền hoặc volume drift |
| Security policy | Capabilities, seccomp/LSM denials, privileged flags | Theo dõi việc giảm hoặc nới đặc quyền |
| Resources | CPU/RAM/PIDs, disk fill, network connections | Ngăn lạm dụng tài nguyên dù đã rootless |
| Supply chain | Image digest, provenance, registry pull, CI record | Xác minh artifact được chạy |

### 20.2. Khi nghi ngờ container bị xâm nhập

1. Ghi lại thời điểm, host user, container ID, user namespace inode, UID/GID maps, image digest và các mounts.
2. Thu logs, process/network telemetry và file access evidence từ nguồn độc lập khi có thể.
3. Kiểm tra có bind mount đến dữ liệu hoặc credential của host user không.
4. Kiểm tra socket rootless engine có bị truy cập hoặc lộ không.
5. Xác định những dữ liệu mà host UID/GID đã ánh xạ có thể truy cập, thay vì chỉ nhìn `id -u` trong container.
6. Cô lập workload/host theo mức nghiêm trọng, lưu bằng chứng và thu hồi credential liên quan.
7. Triển khai lại image từ nguồn tin cậy, chỉnh quyền mount/ID mapping nếu cần.
8. Xem xét thay đổi range hoặc host user chỉ khi có kế hoạch xử lý volume ownership và phục hồi.

**Không kết luận đã an toàn chỉ vì “rootless”**. Nếu process đã đọc token thuộc host user, cần ứng phó với token đó. Nếu kernel hoặc runtime có khả năng bị ảnh hưởng, xử lý theo runbook host compromise phù hợp.

## 21. Những ngộ nhận thường gặp

| Ngộ nhận | Thực tế |
|---|---|
| “Container rootless không bao giờ có root bên trong.” | Có thể là UID 0 trong namespace, nhưng ánh xạ đến user không đặc quyền trên host. |
| “UID 0 trong container là root host.” | Không đúng khi user namespace remapping đang áp; cần kiểm tra `uid_map`. |
| “`USER 10001` tự bật user namespace.” | `USER` chỉ chọn UID của process; runtime mới quyết định namespace/mapping. |
| “Có /etc/subuid là container tự được remap.” | Dải subordinate là nguồn cấp phát; engine phải thực sự tạo và thiết lập mapping. |
| “Subordinate UID là user có thể đăng nhập.” | Đó là các ID số được ủy quyền để mapping, không tự tạo login account. |
| “Rootless thì không thể đọc host home.” | User chạy engine vẫn có quyền đối với file của mình, nhất là khi bind mount được cấp. |
| “`chmod 777` là cách đúng để sửa mọi lỗi volume.” | Quyền quá rộng gây rò rỉ và không giải quyết LSM, NFS, idmapping hoặc read-only mount. |
| “Đổi subuid range không ảnh hưởng dữ liệu.” | Numeric file owner trên volume có thể thuộc range cũ và cần migration. |
| “Rootless Docker giống Docker userns-remap.” | Rootless daemon chạy không bằng root; rootful daemon với userns-remap vẫn khác. |
| “Pod `runAsNonRoot` nghĩa là kubelet/container runtime rootless.” | Đây là các lớp riêng, cần kiểm tra Pod user namespace và daemon trên node. |
| “Rootless giải quyết mọi container escape.” | Vẫn chung kernel, có các rủi ro từ runtime, LSM, network, mounts và image. |
| “Có thể dùng cùng một subuid range cho mọi account.” | Range overlap có thể phá phân tách quyền và gây nhầm ownership trên host. |

## 22. Câu hỏi ôn tập

**Câu 1.** User `alice` có UID host 1000, mapping `0 1000 1` và `1 231072 65536`. Container UID 10001 tương ứng host UID nào?

**Đáp án:** `231072 + (10001 - 1) = 241072`.

**Câu 2.** Vì sao container UID 0 có thể đọc file host owner UID 1000 mode `0600` khi được bind mount, dù daemon rootless?

**Đáp án:** Trong mapping ví dụ, container UID 0 tương ứng host UID 1000; quyền đọc có thể xuất phát từ quyền owner của user đó, không phải root host.

**Câu 3.** Container dùng `USER 10001` nhưng không có user namespace. UID nào thường được host nhìn thấy cho process?

**Đáp án:** Thường là UID số 10001 trong host user namespace, nếu runtime không remap. `USER` không tự chuyển sang subordinate UID.

**Câu 4.** Khi đọc `/proc/self/uid_map` của user namespace lồng nhau, cột ngoài có nhất thiết là initial host UID không?

**Đáp án:** Không. Đó là ID trong namespace cha trực tiếp; cần ghép mappings qua các cấp.

**Câu 5.** File hiển thị owner 65534 trong container có chứng minh host owner là 65534 không?

**Đáp án:** Không. Có thể là overflow ID do owner thật không nằm trong mapping; phải kiểm tra host stat và mapping.

**Câu 6.** Cách hợp lý đầu tiên khi non-root process không ghi được vào bind mount là gì?

**Đáp án:** Đọc UID/GID map, host owner, mode/ACL, mount policy và LSM; sửa quyền/dữ liệu đúng phạm vi, không tự ý privileged/chmod 777.

**Câu 7.** Rootless Docker socket có thể bị bỏ mặc vì daemon không chạy bằng root?

**Đáp án:** Không. Socket cho phép điều khiển runtime trong phạm vi user host và có thể truy cập dữ liệu/credentials mà user đó có quyền.

**Câu 8.** Có nên tái sử dụng một subordinate UID range vừa thu hồi nếu trên shared volume còn file mang các UID đó?

**Đáp án:** Không nên trước khi kiểm kê và xử lý ownership theo quy trình, vì người được cấp range mới có thể có đường truy cập ngoài ý muốn.

**Câu 9.** Kubernetes `runAsUser: 10001` có đảm bảo Pod dùng user namespace hay rootless engine không?

**Đáp án:** Không. Cần xem hỗ trợ user namespaces, Pod spec/runtime và mapping thực tế.

**Câu 10.** Rootless container có tránh được mọi lỗi kernel hoặc DoS không?

**Đáp án:** Không. Kernel vẫn dùng chung và phải có patching, capabilities, seccomp/LSM, cgroups, network, mount và monitoring.

## 23. Checklist trước khi dùng rootless trong môi trường thực

### Danh tính và subordinate ranges

- [ ] Xác định tài khoản host chạy daemon và phạm vi file mà tài khoản đó có thể truy cập.
- [ ] Xác minh user namespace support, helper, `/etc/subuid` và `/etc/subgid` phù hợp.
- [ ] Cấp dải UID/GID có inventory, owner và chính sách tránh overlap.
- [ ] Kiểm tra `uid_map`/`gid_map` của **container thực tế**, không chỉ file cấu hình.
- [ ] Lưu quy tắc mapping phục vụ audit và migration dữ liệu.

### Filesystem và quyền

- [ ] Inventory tất cả bind mounts, named volumes, PVCs, home directories và device mounts.
- [ ] Kiểm tra owner/mode/ACL/supplementary groups trên host và trong container.
- [ ] Không mount secrets, Docker socket hoặc nguyên home directory nếu không thật sự cần.
- [ ] Ưu tiên chỉ đọc cho mount không cần ghi; kiểm tra LSM/SELinux/AppArmor.
- [ ] Test NFS/CSI/idmapped mounts trên đúng filesystem dự kiến.
- [ ] Không sử dụng `chmod 777` hay `chown -R` hàng loạt để che lỗi mapping.

### Runtime và DevSecOps

- [ ] Phân biệt rootless engine, rootful userns-remap và container process non-root.
- [ ] Chạy ứng dụng non-root, giảm capabilities, bật no-new-privileges khi phù hợp.
- [ ] Áp seccomp, LSM, giới hạn CPU/RAM/PIDs và egress phù hợp.
- [ ] Bảo vệ rootless socket, định danh API và runtime data directory.
- [ ] Sử dụng image từ nguồn tin cậy, scan/SBOM, ký hoặc provenance theo policy, pin digest.
- [ ] Giám sát file ownership, UID/GID mapping changes, process execution và network behavior.
- [ ] Trên Kubernetes, xác minh userns/`hostUsers` support riêng với `runAsNonRoot`.

### Vòng đời và ứng phó

- [ ] Có quy trình cấp mới, thay đổi dải, migration và thu hồi subordinate IDs.
- [ ] Có backup/recovery cho volume, kiểm tra owner sau restore và khi chuyển node.
- [ ] Có runbook xử lý Permission denied, overflow ID, helper errors và rootless socket exposure.
- [ ] Khi điều tra, lưu host user, container ID, image digest, maps, namespace IDs và mounts.
- [ ] Không coi rootless là bằng chứng hoàn chỉnh rằng workload hoặc host đã an toàn.

## 24. Tài liệu tham khảo

Các nguồn chính thức nên đối chiếu theo kernel, runtime và bản phân phối thực tế:

1. [Linux man-pages — user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): cơ chế user namespace, mapping và capability scope.
2. [Linux man-pages — namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html): tổng quan các loại namespace và API.
3. [Linux man-pages — subuid(5)](https://man7.org/linux/man-pages/man5/subuid.5.html): định dạng cấp phát subordinate UIDs.
4. [Linux man-pages — subgid(5)](https://man7.org/linux/man-pages/man5/subgid.5.html): định dạng cấp phát subordinate GIDs.
5. [Linux man-pages — newuidmap(1)](https://man7.org/linux/man-pages/man1/newuidmap.1.html) và [newgidmap(1)](https://man7.org/linux/man-pages/man1/newgidmap.1.html): helper thiết lập ánh xạ có kiểm soát.
6. [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): điều kiện thiết lập, giới hạn và xác minh rootless Docker.
7. [Docker Docs — userns-remap](https://docs.docker.com/engine/security/userns-remap/): so sánh ánh xạ container IDs khi daemon vẫn chạy rootful.
8. [Podman Docs — podman-unshare](https://docs.podman.io/en/latest/markdown/podman-unshare.1.html): quan sát rootless user namespace.
9. [Kubernetes Docs — User Namespaces](https://kubernetes.io/docs/concepts/workloads/pods/user-namespaces/): hỗ trợ user namespaces cho Pod và điều kiện môi trường.
10. [Kubernetes Docs — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsUser`, `runAsGroup`, `fsGroup` và những giới hạn liên quan.

## 25. Tổng kết

**Subordinate UID/GID là nguồn ID được cấp phát để rootless/user-namespace runtime ánh xạ danh tính, không phải quyền root host và cũng không tự bảo vệ volume.** Điều quyết định là mapping thực tế của process, quan hệ giữa các namespace và quyền trên backing filesystem.

Ba điều cần luôn nhớ:

1. **UID 0 trong container có thể chỉ là UID 1000 trên host.** Đọc `uid_map/gid_map` và phân biệt không gian danh tính.
2. **Rootless không thay quyền filesystem bằng phép màu.** Nếu container có mount tới dữ liệu host mà user vận hành engine được quyền đọc, dữ liệu đó vẫn có thể bị truy cập; ngược lại non-root UID ánh xạ sang subordinate ID có thể bị từ chối với file host owner 1000.
3. **Quản lý subordinate ranges là một bài toán vòng đời và bảo mật dữ liệu.** Cấp phát không trùng, theo dõi owner thực, backup/migration có kiểm chứng và thu hồi cẩn thận để tránh mất dữ liệu hoặc mở đường truy cập trái phép.

Trong DevSecOps container security, hãy kết hợp **user namespace mapping + non-root application + capabilities/LSM/seccomp + mount minimization + resource limits + image provenance + runtime monitoring**. Rootless là một lớp quan trọng để giảm đặc quyền, nhưng chỉ khi danh tính, dữ liệu và khả năng điều tra được quản lý nhất quán từ host đến container.
