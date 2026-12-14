# Mount namespace và giới hạn của hệ thống tệp riêng

Khi mở terminal trong một Linux container, ta thường thấy một hệ thống thư mục bắt đầu từ `/`, có `/etc`, `/usr`, `/var` và `/tmp` như thể đó là một máy Linux độc lập. Cảm giác “hệ thống tệp riêng” chủ yếu đến từ **mount namespace**, cách container runtime thiết lập **root filesystem** cùng các mount và cơ chế cách ly khác. Tuy nhiên, **nhìn thấy một cây thư mục riêng không có nghĩa dữ liệu, nhân Linux hoặc quyền truy cập đã được tách riêng tuyệt đối**.

Trong học phần **DEVSECOPS_CONTAINER_SECURITY**, bài thuộc chương **Cách ly tiến trình** này giải thích cơ chế mount namespace, mối quan hệ với image/layer, bind mount và volume, cùng các giới hạn bảo mật khi vận hành workload. Kiến thức là cơ sở để bảo vệ image từ giai đoạn build, đặt chính sách Pod/Kubernetes, quản lý secrets, giới hạn đặc quyền Linux, giám sát runtime và xác định phạm vi ảnh hưởng khi xảy ra sự cố.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích mount namespace cách ly **cái nhìn về bảng/cây mount** như thế nào; phân biệt nó với filesystem, inode, mount point và dữ liệu thật.
2. Mô tả vai trò của rootfs, OverlayFS, bind mount, `pivot_root` và `chroot` khi chạy container.
3. Phân biệt các chế độ **mount propagation** (`private`, `shared`, `slave`, `unbindable`), đánh giá sự lan truyền sự kiện mount giữa host và container.
4. Nhận diện các giới hạn của filesystem “riêng”: volume dùng chung, quyền ghi lên dữ liệu host, các file descriptor đã mở, `/proc`, `/sys`, thiết bị, runtime socket và quyền kernel.
5. Đọc metadata mount của tiến trình, rà soát cấu hình Pod/Kubernetes mà không xuất giá trị secret, và lựa chọn biện pháp giảm bề mặt tấn công theo nhu cầu ứng dụng.

## 1. Những khái niệm nền tảng: “filesystem riêng” đang riêng ở đâu?

### 1.1. Filesystem, mount và namespace là ba khái niệm khác nhau

Một **filesystem** (ví dụ ext4, XFS, tmpfs, OverlayFS) quy định cách tổ chức file, thư mục và metadata trên một thiết bị hoặc nguồn dữ liệu. Linux truy cập chúng thông qua **Virtual Filesystem Switch (VFS)**: tiến trình thao tác đường dẫn, inode, quyền file, file descriptor; nhân hệ điều hành kết nối thao tác đó với filesystem tương ứng.

**Mount** gắn một filesystem hoặc một cây con đã tồn tại vào một đường dẫn trong không gian tên, gọi là **mount point**. Ví dụ, gắn một volume tại `/data` khiến nội dung volume xuất hiện ở `/data` đối với tiến trình có thể nhìn thấy mount đó. Việc mount không đồng nghĩa sao chép dữ liệu.

**Mount namespace** là một không gian tên Linux lưu **cái nhìn về các mount** của nhóm tiến trình. Một tiến trình thấy một tập mount và các đường dẫn tương ứng; tiến trình ở namespace khác có thể thấy tập mount khác. Các namespace có thể chia sẻ một số mount hoặc được cấu hình để không lan truyền các sự kiện gắn/tháo mount.

| Thứ được xét | Mount namespace kiểm soát trực tiếp? | Điều vẫn cần cơ chế khác |
| --- | --- | --- |
| Mount nào xuất hiện ở đường dẫn nào | **Có**, trong phạm vi namespace và quy tắc propagation | Phân quyền ai được tạo/thay đổi mount |
| Nội dung file của một filesystem dùng chung | **Không tự sao chép hay cô lập dữ liệu** | Quyền VFS, mount read-only, MAC, storage encryption, phân tách volume |
| UID/GID và quyền của tiến trình | **Không** | User namespace, credentials, Linux capabilities, DAC/LSM |
| Danh sách PID, thông tin process | **Không** | PID namespace và cách mount procfs |
| Network và cổng kết nối | **Không** | Network namespace, firewall/NetworkPolicy |
| Khả năng gọi syscall | **Không** | Seccomp, LSM, thiết kế API/kernel |
| Tài nguyên CPU/bộ nhớ | **Không** | Cgroups, giới hạn workload |
| Khả năng đọc mọi thứ trên host | **Không mặc định**, nhưng có thể mở ra qua mount/quyền khác | Kiểm soát mount, hostPath, đặc quyền và ranh giới host |

Đây là **ranh giới về cách nhìn các mount**, không phải một bản sao độc lập của toàn bộ hệ thống tệp.

### 1.2. Ví dụ: hai đường dẫn, một dữ liệu

Giả sử host có thư mục `/srv/shared-reports`. Một container được bind-mount thư mục ấy vào `/reports` với quyền ghi. Đối với container, đó là đường dẫn `/reports`; đối với host, vẫn là `/srv/shared-reports`. Hai đường dẫn có thể trỏ đến **cùng dữ liệu bên dưới**. Nếu container tạo `/reports/new.txt` và quyền cho phép, file tương ứng xuất hiện dưới thư mục nguồn trên host.

Ngược lại, hai tiến trình có mount namespace khác nhau có thể cùng đọc một filesystem nguồn mà không thấy những mount point riêng của nhau. Vì thế cần phân biệt:

- **Cách ly tên đường dẫn/mount topology:** tiến trình nhìn thấy gì tại một vị trí.
- **Cách ly nội dung:** các tiến trình có truy cập cùng dữ liệu hay không.
- **Cách ly quyền:** một tiến trình có thực sự được phép đọc/ghi nội dung đó hay không.

### 1.3. Sơ đồ hai góc nhìn mount

~~~mermaid
flowchart TB
    STORE[("Host storage: /srv/shared-reports")]
    HOST["Host mount namespace"]
    CONT["Container mount namespace"]
    HOST --> H1["/srv/shared-reports"]
    CONT --> C1["/reports (bind mount)"]
    H1 --> STORE
    C1 --> STORE
    CONT --> ROOT["/ (container rootfs)"]
    ROOT --> LOWER["Image lower layers + writable upper layer"]
~~~

Sơ đồ nhấn mạnh rằng **hai cây mount khác nhau vẫn có thể truy cập một nơi lưu trữ**. Kiểm soát bảo mật phải xét cả **đích mount**, **quyền trên nguồn**, **chế độ read-only/read-write** và **quyền thực tế của tiến trình**.

## 2. Mount namespace được tạo và kế thừa như thế nào?

Trên Linux, mount namespace là một trong các loại namespace mà tiến trình có thể tham gia. Khi runtime tạo container, nó thiết lập những namespace cần thiết, mount rootfs/volume và chạy tiến trình ứng dụng trong không gian đã chuẩn bị.

- **`clone()` / `clone3()`:** tạo tiến trình hoặc luồng; cờ `CLONE_NEWNS` yêu cầu tạo mount namespace mới trong điều kiện quyền cho phép.
- **`unshare(CLONE_NEWNS)`:** tách mount namespace của tiến trình khỏi namespace đang chia sẻ, khi đáp ứng yêu cầu về quyền và tổ chức luồng.
- **`setns()`:** cho phép tiến trình tham gia namespace đã tồn tại nếu đáp ứng điều kiện về quyền; thường cần quyền phù hợp với namespace người dùng liên quan.
- **`/proc/<pid>/ns/mnt`:** liên kết tượng trưng đại diện cho định danh mount namespace của tiến trình. Hai tiến trình có cùng định danh namespace đang chia sẻ *không gian tên mount* tại thời điểm quan sát.
- **`/proc/<pid>/mountinfo`:** mô tả các mount mà tiến trình quan sát được, gồm mount ID, parent, mount point, tùy chọn, thông tin nguồn và trường propagation nếu có.

Ví dụ, tiến trình A và B có thể có mount namespace khác nhau, trong khi cả hai đều thấy `/usr`. Điều đó không khẳng định nội dung `/usr` là hai bản sao độc lập: chúng có thể trỏ đến cùng lớp image, cùng mount nguồn hoặc hai nguồn khác nhau.

### 2.1. Không gian tên mới ban đầu không “rỗng”

Khi tạo mount namespace mới theo cơ chế thông thường, nhân cung cấp bản sao cấu trúc các mount hiện hữu cho không gian mới. Sau đó runtime mới thay root, thêm các mount đặc thù và áp dụng các quy tắc propagation. **Bản sao của cấu trúc mount không đồng nghĩa bản sao nội dung từng file**.

Nếu các mount được cấu hình **shared**, một số sự kiện mount/unmount có thể tiếp tục truyền qua các namespace liên quan. Vì vậy chỉ tạo mount namespace mới mà không xét propagation chưa đủ để biết thay đổi nào thực sự bị tách.

### 2.2. Kiểm tra namespace ID và mountinfo

Trong container hoặc một VM Linux được phép thực hành, các lệnh đọc sau có thể giúp quan sát:

~~~bash
# In định danh mount namespace của chính tiến trình shell.
readlink /proc/self/ns/mnt

# Xem các mount từ góc nhìn tiến trình hiện tại.
head -n 20 /proc/self/mountinfo

# Nếu công cụ có sẵn, hiển thị cây mount dễ đọc.
findmnt -o TARGET,SOURCE,FSTYPE,OPTIONS,PROPAGATION

# Xem inode/định danh namespace của một PID được phép đọc.
readlink /proc/1234/ns/mnt
~~~

**Cách diễn giải:** chuỗi dạng `mnt:[402653xxxx]` cho biết định danh mount namespace, **không cho biết nó an toàn đến đâu**. Hai tiến trình khác namespace vẫn có thể cùng sử dụng host path được bind-mount; hai tiến trình cùng namespace cũng có thể bị phân quyền khác nhau theo UID/GID/capabilities.

`mountinfo` cung cấp metadata có thể tiết lộ tên volume, đường dẫn nội bộ hoặc cấu trúc node. Chỉ đọc và lưu thông tin trong phạm vi được phép; không đưa nguyên đường dẫn bí mật vào tài liệu chia sẻ công khai. Lệnh `findmnt` không có sẵn trong mọi image tối giản.

### 2.3. Ai có thể thay đổi mount?

Gắn/tháo mount thường cần đặc quyền kernel, nổi bật là `CAP_SYS_ADMIN` trong user namespace phù hợp. Đây là quyền rộng; container production thường **không** được cấp chỉ để chạy ứng dụng.

User namespace có thể cho phép một tiến trình có quyền quản trị *bên trong* namespace đó thực hiện một số thao tác mount đối với loại filesystem và quan hệ namespace được kernel hỗ trợ. Điều này **không có nghĩa nó được tùy ý mount hay ghi mọi đường dẫn trên host**; chính sách kernel, LSM, seccomp, quyền user namespace và cấu hình runtime vẫn áp dụng.

Trong Kubernetes, người tạo/sửa Pod có thể yêu cầu runtime thiết lập mount thông qua Pod spec **mà không cần tự chạy lệnh mount từ trong container**. Vì thế quyền chỉnh Pod/Deployment/volume cũng là phần quan trọng của mô hình đe dọa: một Pod không có `CAP_SYS_ADMIN` vẫn có thể nhận quyền truy cập dữ liệu nhạy cảm nếu được phép cấu hình volume nguy hiểm.

## 3. Root filesystem: image, writable layer và volume

Container runtime chuẩn bị một **root filesystem (rootfs)** cho tiến trình. Nó thường được tạo từ các layer chỉ đọc của image cộng với một lớp cho phép ghi trong vòng đời container, hoặc bằng cơ chế filesystem/storage driver tương đương tùy runtime.

### 3.1. Image layer và OverlayFS

Trong mô hình OverlayFS phổ biến:

- **Lower layer:** các lớp filesystem nền (thường từ image), được dùng ở chế độ chỉ đọc trong lúc container chạy.
- **Upper layer:** nơi lưu các thay đổi từ filesystem của container khi hoạt động, nếu rootfs được phép ghi.
- **Merged view:** cây thư mục mà tiến trình trong container nhìn thấy, kết hợp lower và upper.
- **Whiteout/copy-up:** cơ chế OverlayFS biểu diễn xóa/ghi đè nội dung từ lower trong giao diện merged; thay đổi ở upper không xóa nguyên bản lớp image bên dưới.

~~~mermaid
flowchart TB
    APP["Process nhìn /etc /usr /app /tmp"]
    MERGED["Merged root filesystem"]
    APP --> MERGED
    MERGED --> UP["Writable upper layer"]
    MERGED --> LO["Read-only image layers"]
    VOL["Volume /data"] --> SRC["Nguồn riêng: PVC, tmpfs hoặc host path"]
    APP --> VOL
~~~

**Ví dụ:** image có file `/app/config.json`. Nếu rootfs cho ghi và process sửa file, runtime có thể tạo bản thay đổi ở upper; lớp image gốc vẫn còn. Nếu một file secret từng bị đưa vào image ở giai đoạn build rồi xóa ở layer sau, **nội dung của layer trước có thể còn tồn tại trong artifact**. Đây là rủi ro bảo mật image/build, không được giải quyết bằng mount namespace.

### 3.2. Root filesystem “riêng” có thể không bền vững

Các thay đổi trong writable layer của container thường chỉ gắn với vòng đời container tương ứng; khi Pod/container bị thay mới, không nên coi layer đó là nơi lưu trữ bền vững. Ứng dụng cần dữ liệu bền vững phải sử dụng storage được thiết kế cho mục đích đó, ví dụ PersistentVolume.

Không đồng nhất **ephemeral** với **bí mật**: file tạm, cache hoặc dữ liệu có thể khôi phục vẫn cần kiểm soát, bởi nó có thể chứa token, PII hoặc bằng chứng sự cố. Việc container bị xóa không đồng nghĩa mọi bản sao dữ liệu đều bị xóa ngay: image layer, CI cache, volume, snapshot, log và backup có vòng đời riêng.

### 3.3. Mount volume có thể che khuất nội dung sẵn có

Nếu mount volume lên `/app/config`, nội dung sẵn có tại đường dẫn đó trong rootfs có thể bị **che khuất khỏi cái nhìn của tiến trình** trong lúc mount còn hiệu lực. Điều này không xóa các file ở lớp filesystem bên dưới; tháo mount hoặc nhìn từ nơi khác có thể lại thấy chúng.

Hệ quả bảo mật:

1. Một mount được cấu hình sai có thể thay thế file cấu hình/binary mà ứng dụng tưởng lấy từ image.
2. Mount read-write vào vị trí nhạy cảm có thể cho phép sửa dữ liệu mà image bình thường không sửa được.
3. Việc file không còn hiển thị dưới đường dẫn sau khi mount **không chứng minh dữ liệu đã bị xóa**.
4. Một thư mục từ host có thể chứa symlink, file hoặc quyền khác với giả định của image; cần kiểm tra nguồn thực tế.

### 3.4. `readOnlyRootFilesystem` giới hạn phần nào?

Trên Kubernetes, `securityContext.readOnlyRootFilesystem: true` yêu cầu filesystem gốc của container ở chế độ chỉ đọc. Nó là biện pháp hữu ích để hạn chế process sửa các đường dẫn của rootfs.

**Nó không tự biến mọi mount thành chỉ đọc.** Những volume được mount riêng, chẳng hạn `emptyDir`, PVC hay một bind mount được cấp quyền ghi, vẫn có thể ghi nếu cấu hình và quyền cho phép. Nó cũng không ngăn các thao tác mạng, ghi database, gọi API hoặc ghi vào thư mục mà runtime cấu hình riêng.

Ứng dụng có thể cần thư mục ghi để chạy (ví dụ `/tmp`). Cách an toàn hơn là giữ rootfs chỉ đọc và cấp **mount ghi nhỏ nhất cần thiết**, đồng thời giới hạn dung lượng, phân quyền và theo dõi dữ liệu nhạy cảm tại mount đó.

## 4. Bind mount và volume: điểm nối trực tiếp đến dữ liệu bên ngoài

**Bind mount** gắn một cây thư mục/file đã tồn tại vào vị trí khác trong một mount namespace. Chẳng hạn container được cấp `/data` trỏ tới thư mục host. Việc này giúp chia sẻ dữ liệu và cấu hình, nhưng đồng thời có thể mở đường ra ngoài rootfs container.

### 4.1. Bind mount không tạo bản sao cách ly

| Cấu hình | Tiến trình nhìn thấy | Giới hạn quan trọng |
| --- | --- | --- |
| Bind mount **read-write** | Cùng dữ liệu nguồn, có thể ghi theo quyền | Thay đổi có thể ảnh hưởng host/Pod khác dùng chung nguồn |
| Bind mount **read-only** | Nguồn hiện hữu, cấm ghi qua mount tương ứng | Không mã hóa, không ngăn việc đọc dữ liệu nhạy cảm; cần xem submount và đường truy cập khác |
| PVC/volume dùng chung | Dữ liệu từ backend lưu trữ theo chế độ cấp quyền | Không mặc định cô lập giữa các Pod chỉ vì chúng khác mount namespace |
| `emptyDir` | Thư mục gắn với vòng đời Pod, có thể dùng chung trong Pod | Có thể được nhiều container trong cùng Pod đọc/ghi; không phải lưu trữ bền vững |
| `tmpfs` | Dữ liệu được giữ theo cơ chế bộ nhớ của kernel | Có thể lộ qua quyền truy cập/memory dump và bị giới hạn bởi tài nguyên |
| Secret/ConfigMap volume | Tập file do kubelet/projected volume cung cấp | Secret cần bảo vệ quyền đọc; ConfigMap không phải kho bí mật |

**Read-only là thuộc tính của đường truy cập qua mount, không phải cam kết tài sản nguồn không thể thay đổi ở mọi nơi.** Một tiến trình khác có quyền ghi qua mount khác vẫn có thể sửa dữ liệu. Ngoài ra cần phân biệt mount chỉ đọc với filesystem/source được mount ở mức chỉ đọc.

### 4.2. HostPath trong Kubernetes

Volume kiểu `hostPath` cung cấp cho Pod đường dẫn trên **node nơi Pod được đặt**. Nó hữu ích trong một số workload hệ thống (ví dụ node agent thực sự cần file host), nhưng là điểm mở rộng bề mặt tấn công vì:

- Một Pod có thể tiếp cận nội dung host ngoài các layer image.
- Phạm vi tác động phụ thuộc **đường dẫn**, **kiểu mount**, **readOnly**, **UID/GID**, **capabilities** và **bảo vệ của host**.
- Mount socket quản lý container hoặc thư mục chứa credential có thể đem lại khả năng điều khiển lớn hơn việc đọc file thông thường.
- Pod đổi node có thể thấy dữ liệu khác hoặc đường dẫn không tồn tại; đây cũng là rủi ro vận hành.

**Không suy luận rằng mọi hostPath đều cho phép chiếm host.** Cần xác minh mount trỏ đến đâu và quyền thực tế. Tuy nhiên, tránh dùng hostPath cho ứng dụng thông thường khi cơ chế volume khác đáp ứng được nhu cầu; giới hạn ngoại lệ bằng chính sách Admission và người phê duyệt.

### 4.3. Volume chung giữa các container trong Pod

Các container trong cùng Kubernetes Pod thường có **mount namespace riêng** do runtime tạo, nhưng có thể được cấu hình mount **cùng volume** tại các đường dẫn khác nhau. Vì vậy không nên hiểu rằng “cùng Pod” đồng nghĩa “tự động dùng chung mọi mount” hoặc “khác container” đồng nghĩa “không có dữ liệu chung”.

Ví dụ một init container tạo file vào `emptyDir` và container chính đọc file đó. Dữ liệu chia sẻ được là do **volume được mount vào cả hai container**, không cần chúng cùng một mount namespace.

### 4.4. Các đường đặc biệt cần rà soát

| Đường / nhóm | Vì sao đáng chú ý |
| --- | --- |
| `/var/run/docker.sock` hoặc endpoint CRI | Một socket có thể cho phép thao tác với daemon/runtime, tùy quyền và API; không xem như file dữ liệu thông thường |
| `/proc` | Tập tin ảo phản ánh thông tin kernel/tiến trình; phạm vi phụ thuộc PID namespace, cách mount procfs và quyền |
| `/sys`, `/sys/fs/cgroup` | Giao diện kernel, thiết bị và cgroups; khả năng ghi nguy hiểm nếu quyền/mount cho phép |
| `/dev`, device mount | Có thể tương tác trực tiếp với thiết bị hoặc giao diện kernel, phụ thuộc thiết bị và quyền |
| `/etc` hoặc `/var/lib` từ host | Có thể chứa cấu hình, khóa hoặc dữ liệu hoạt động của node |
| `/run/secrets`, đường mount Secret | Chứa credentials cần giới hạn tiến trình nào được đọc |

**Không nên mount toàn bộ thư mục hệ thống chỉ để lấy một file.** Ưu tiên mount chính xác file/volume cần thiết, đặt quyền hạn phù hợp và giới hạn nơi Pod được chạy.

## 5. Mount propagation: thay đổi nào đi qua ranh giới?

Tạo một mount namespace mới không nhất thiết cô lập toàn bộ thao tác mount. Linux có các kiểu **mount propagation** quyết định liệu sự kiện mount/unmount tại các mount liên quan có truyền sang phía khác không.

### 5.1. Bốn kiểu propagation trong Linux

| Kiểu | Ý nghĩa | Mối liên hệ an toàn |
| --- | --- | --- |
| **`private`** | Không nhận và không phát tán các sự kiện mount từ/sang nhóm liên quan | Thường phù hợp khi muốn hạn chế ảnh hưởng qua ranh giới |
| **`shared`** | Mount thuộc một peer group; sự kiện mount/unmount có thể lan sang các peer liên quan | Hữu ích cho hệ thống cần truyền mount, nhưng có thể làm thay đổi mount tree ở bên khác |
| **`slave`** | Nhận sự kiện từ master, không phát ngược lên master | Dùng khi container cần nhìn thấy một số mount mới từ host mà không được truyền ngược |
| **`unbindable`** | Giống private về propagation, đồng thời không thể bind-mount trực tiếp mount này | Giảm khả năng tạo bind mount từ mount đó; không thay phân quyền dữ liệu |

Các thao tác dạng **recursive** như `rprivate`, `rshared` hay `rslave` áp dụng cho một cây mount và các submount thích hợp. Nếu chỉ thay propagation ở mount gốc nhưng bỏ sót submount, kết quả có thể khác mong đợi. Hành vi cụ thể cần xem trên **mount thực tế**, vì các mount có thể có master/peer group khác nhau.

### 5.2. Ví dụ trực quan

~~~mermaid
flowchart LR
    HOST["Host /plugins"]
    A["Container A: rprivate"]
    B["Container B: rslave"]
    C["Container C: rshared"]
    HOST -->|"không tự lan"| A
    HOST -->|"có thể lan một chiều"| B
    HOST <-->|"có thể lan hai chiều"| C
~~~

Sơ đồ minh họa quan hệ propagation **khi các mount nguồn/đích đã được cấu hình thành quan hệ phù hợp**. Chỉ gán tên chế độ mà không xét nhóm peer/master, mount nguồn và các submount không đủ để kết luận có lan truyền thực tế.

### 5.3. Mount propagation trong Kubernetes

Ở `volumeMount.mountPropagation`, Kubernetes có các giá trị thường gặp:

| Kubernetes | Diễn giải gần đúng trên Linux | Hành vi |
| --- | --- | --- |
| `None` (mặc định) | Thường tương ứng private/`rprivate` đối với volume mount | Không chủ ý truyền các submount mới giữa host và container |
| `HostToContainer` | `rslave` | Container có thể thấy các mount phát sinh ở phía host liên quan, không phát ngược theo quan hệ master |
| `Bidirectional` | `rshared` | Các sự kiện mount có thể truyền hai chiều; quyền rộng, cần đặc biệt hạn chế |

`Bidirectional` thường dành cho workload hạ tầng thật sự quản lý mount, chẳng hạn một số thành phần lưu trữ; Kubernetes yêu cầu container được cấp đặc quyền phù hợp và chỉ nên dùng trong môi trường được tin cậy. **Nó có thể ảnh hưởng đến mount của host** nếu được cấu hình đúng quan hệ. Thao tác xóa/thay mount từ một Pod đặc quyền có thể gây tác động ngoài Pod.

Lưu ý nền tảng: việc thiết lập propagation có thể phụ thuộc cách runtime và host mount nguồn, tính năng hỗ trợ và cấu hình node. Không suy ra đảm bảo an toàn chỉ từ trường YAML; hãy **kiểm tra mountinfo/điều kiện thực thi** trên môi trường có quyền.

### 5.4. Propagation khác với quyền đọc/ghi

**Mount propagation** kiểm soát sự lan truyền *sự kiện mount*, trong khi **readOnly** kiểm soát hoạt động ghi qua một mount. Một mount có thể `rprivate` nhưng vẫn read-write vào dữ liệu host; hoặc `rshared` mà read-only tại một số đường truy cập. Muốn bảo vệ dữ liệu phải đánh giá **cả hai trục** và quyền của tiến trình.

Ví dụ về nhận định đúng:

> “Pod được cấu hình `HostToContainer` để thấy submount host xuất hiện sau khi Pod chạy; mount lại cho phép ghi vào những dữ liệu mà tiến trình có quyền. Vì thế vẫn cần kiểm tra đường nguồn, quyền ghi, chính sách admission và owner.”

Nhận định sai: “Chọn `None` thì container không thể đụng tới dữ liệu host.” `None` chỉ nói tới propagation, không xóa bind mount/hostPath đã cấp.

## 6. `chroot`, `pivot_root` và giới hạn của đường dẫn nhìn thấy

Để khởi chạy một container, runtime cần khiến tiến trình nhìn một thư mục mong muốn như gốc `/`. Hai cơ chế Linux thường được nhắc đến là `chroot` và `pivot_root`. Cần phân biệt **thay đổi gốc đường dẫn** với **tạo mount namespace mới**.

### 6.1. `chroot` thay đổi điểm gốc của thao tác phân giải đường dẫn

`chroot()` thay đổi root directory được dùng khi phân giải một số đường dẫn của tiến trình; nó **không tự tạo mount namespace**, không hạ đặc quyền, không cô lập network và không tạo PID namespace. Linux không thiết kế `chroot` đơn lẻ như một ranh giới an toàn mạnh cho tiến trình có đặc quyền.

Những yếu tố đáng đánh giá:

- **Working directory:** việc đổi root không luôn tự xử lý mọi trạng thái thư mục làm việc. Một thiết lập sai có thể giữ tham chiếu đến khu vực bên ngoài root mới.
- **File descriptor đã mở:** một tiến trình có thể vẫn giữ quyền truy cập vào file/thư mục đã mở trước khi root hoặc mount view thay đổi; cơ chế thay root không tự thu hồi tất cả descriptor.
- **Quyền của tiến trình:** nếu có đặc quyền đủ cao, tiến trình có thể tương tác với kernel và mount theo những cơ chế khác; `chroot` không thay thế capability drop, LSM hay seccomp.
- **Đường vào khác:** socket, API, volume hoặc mount đã được cấp có thể dẫn tới tài nguyên nằm ngoài khu vực mà người quản trị tưởng ứng dụng chỉ nhìn thấy.

Không nên dựa vào `chroot` đơn độc để cách ly workload đối kháng. Runtime hiện đại thường kết hợp nhiều namespace, rootfs, mount setup, user/capability controls, cgroups và các lớp chính sách khác.

### 6.2. `pivot_root` thay đổi vị trí mount root

`pivot_root()` thao tác với cấu trúc mount để chuyển root filesystem đang dùng sang root mới và đặt root cũ vào một vị trí thích hợp dưới root mới, theo điều kiện kernel quy định. Runtime có thể thực hiện bước xử lý tiếp theo để tách root cũ khỏi góc nhìn tiến trình.

**Điểm mấu chốt:** `pivot_root` không tự tạo ranh giới bảo mật cho dữ liệu đã được bind-mount vào root mới và không sửa quyền của các tài nguyên mà tiến trình đã mở. Các mount đặc biệt và file descriptor vẫn phải được cấu hình/giới hạn có chủ đích.

### 6.3. Vấn đề không thể đánh giá chỉ qua đường dẫn

Giả sử shell của container không nhìn thấy `/var/lib/kubelet` trong cây rootfs thông thường. Điều đó **chưa đủ** để kết luận không có khả năng đọc dữ liệu trên host:

1. Pod có thể được mount một cây con nhạy cảm của host tại đường dẫn khác.
2. Container có thể được cấp một socket/API thao tác trên node.
3. Một tiến trình có thể giữ file descriptor trỏ tới tài nguyên đã mở.
4. Container có thể có quyền quá rộng để thao tác mount hoặc tài nguyên kernel nếu runtime/policy cho phép.
5. Lỗi ứng dụng hoặc một dịch vụ khác có quyền cao có thể tạo đường truy cập gián tiếp tới dữ liệu.

**Kết luận kỹ thuật:** cần kiểm kê **nguồn thật của mount, quyền tiến trình, file descriptor và kênh IPC/API**, thay vì chỉ nhìn tên đường dẫn hay việc có `/` riêng.

## 7. Các giới hạn bảo mật quan trọng của filesystem riêng

### 7.1. Chia sẻ kernel và các filesystem ảo

Mount namespace không làm container có kernel riêng. Các mount như `procfs`, `sysfs`, `cgroupfs` và `devtmpfs` hoặc các tập device node cung cấp giao diện tới kernel/trạng thái hệ thống. Mức dữ liệu được thấy và quyền thao tác phụ thuộc **PID namespace, mount setup, user namespace, capability, LSM, seccomp và cấu hình runtime**.

Ví dụ, `/proc` hiển thị thông tin tiến trình theo quan hệ PID namespace và cách một instance procfs được mount. Một Pod chạy với `hostPID: true` (nếu được phép) làm thay đổi phạm vi tiến trình mà container có thể quan sát. Đây là tác động riêng của **PID namespace**, nhưng cần kiểm tra nó song song với cách mount `/proc`.

Tương tự, `/sys` hoặc device nodes có thể là giao diện nhạy cảm. Mount chúng ở chế độ read-only có tác dụng hạn chế một số thao tác ghi, nhưng không tự ngăn mọi syscall hay truy cập đến cùng tài nguyên qua giao diện khác.

### 7.2. Quyền truy cập của filesystem vẫn là yếu tố quyết định

VFS áp dụng các cơ chế phân quyền của Linux như DAC (UID/GID, mode bits, ACL), khả năng vượt kiểm tra dựa trên capabilities và MAC (SELinux/AppArmor). Một thư mục bind-mount read-write **không đồng nghĩa ai cũng có quyền ghi**: process vẫn phải đáp ứng quyền truy cập tương ứng, trừ khi có cơ chế cho phép vượt qua.

Nhưng cũng không được đánh giá quyền chỉ bằng tên `root`/`non-root` bên trong container:

- Khi dùng **user namespace**, UID trong container có thể ánh xạ tới UID khác trên host.
- Khi **không** dùng user namespace, nhiều kiểm tra quyền đối với bind mount phụ thuộc UID/GID thực tế mà kernel nhìn thấy; process có UID 0 với capabilities thích hợp có thể có quyền rộng hơn mong đợi.
- **`fsGroup`** trong Kubernetes có thể tác động tới nhóm quyền của các volume được hỗ trợ; việc áp dụng phụ thuộc loại volume, CSI và policy liên quan.
- Chế độ read-only của một mount **không** thay thế việc giới hạn quyền đọc đối với secrets/PII.

Nếu nhiều Pod cùng truy cập một volume, phải xem xét phân quyền tại backend storage và việc mapping danh tính, không mặc định mỗi mount namespace tương đương một “két dữ liệu riêng”.

### 7.3. Volume và secrets là dữ liệu thật, không phải lớp cấu hình “vô hại”

Kubernetes Secret có thể được cấp qua environment hoặc file trong volume; ConfigMap có thể được cấp tương tự với mục đích cấu hình không bí mật. Dù Kubernetes tổ chức resource riêng, **giá trị secret đã được đưa vào Pod vẫn có thể bị process có quyền trong Pod đọc**. Mount namespace không tự tách dữ liệu nhạy cảm khỏi ứng dụng được cấp nó.

Những điều cần ghi vào threat model:

| Câu hỏi | Lý do |
| --- | --- |
| Secret được mount vào **container nào** của Pod? | Các container cùng Pod không mặc định phải nhận cùng secrets |
| Giá trị cần được đọc trong bao lâu? | Hạn chế thời gian/diện truy cập và thiết kế rotate/revoke |
| File/đường mount có quyền đọc ra sao? | Process khác trong cùng container có thể tiếp cận nếu quyền cho phép |
| Có mount cả cây Secret thay vì một key cần thiết? | Mở rộng số lượng bí mật mà một process có thể đọc |
| Secret có thể bị ghi vào log, trace, dump không? | Dữ liệu có thể rời khỏi mount sang hệ thống khác |
| Ứng dụng dùng `subPath` hoặc environment? | Cơ chế cập nhật khi Secret thay đổi có thể khác so với volume mount thông thường |

Secret volume được kubelet quản lý theo cơ chế riêng trên node; trên Linux, Kubernetes thường dùng `tmpfs` để lưu nội dung Secret volume. Đây **không phải** đảm bảo tự động rằng token không xuất hiện trong log, memory dump, backup, hệ thống quan sát hoặc cấu hình sai khác. **ConfigMap không dành cho secret**. Dữ liệu base64 trong API/YAML không được coi là mã hóa bảo mật.

### 7.4. `subPath` và chuyện “mount đúng thư mục” vẫn cần kiểm tra

`volumeMount.subPath` cho phép mount một file/thư mục con của volume vào đường dẫn cụ thể. Nó hữu ích khi không muốn che khuất cả thư mục đích, nhưng tăng độ phức tạp của thao tác phân giải đường dẫn và quản lý mount. Các lỗ hổng liên quan xử lý đường dẫn/symlink trong những phiên bản phần mềm cũ là lý do cần cập nhật runtime/kubelet và tuân theo chính sách kiểm tra nguồn mount.

Ngoài ra, Secret/ConfigMap được mount bằng `subPath` **không nhận cập nhật tự động theo cơ chế volume project thông thường**. Nếu cần rotate secret, phải hiểu rõ cách ứng dụng nạp lại và cách Pod được triển khai lại. Đừng giả định một file hiện diện qua `subPath` luôn chứa nội dung mới nhất.

### 7.5. Read-only không cản được đọc trái phép

Việc tắt ghi lên rootfs làm giảm khả năng sửa file/image trong lúc chạy, nhưng một process bị xâm nhập vẫn có thể:

- Đọc file cấu hình hoặc secret được mount nếu quyền cho phép.
- Gửi dữ liệu ra network endpoint được phép truy cập.
- Sử dụng token để gọi Kubernetes/cloud API nếu identity có quyền.
- Ghi lên volume/tạm nhớ nếu được cấp riêng.
- Tương tác với một service có quyền ghi dữ liệu thay nó.

Do đó **`readOnlyRootFilesystem: true` là một kiểm soát toàn vẹn/giảm bề mặt**, không phải công cụ chống rò rỉ dữ liệu toàn diện.

### 7.6. Mount namespace không tự giải quyết các vấn đề này

| Mục tiêu | Cơ chế cần xem thêm |
| --- | --- |
| Giới hạn quyền chạy process | `runAsNonRoot`, UID/GID, capabilities, user namespace, `allowPrivilegeEscalation` |
| Giảm số syscall có thể gọi | Seccomp và cập nhật kernel/runtime |
| Ngăn truy cập file theo chính sách bắt buộc | SELinux/AppArmor và profile được thực thi |
| Giới hạn mạng tới hệ thống nội bộ/ngoài | NetworkPolicy/CNI, host firewall, egress policy |
| Hạn chế gọi Kubernetes API | ServiceAccount, RBAC, token lifecycle |
| Giảm rủi ro image chứa file/secret | Hardening build, `.dockerignore`, secret handling, scan, SBOM và kiểm chứng artifact |
| Bảo vệ node dùng chung | Pod Security Admission, kiểm soát hostPath/socket, hardening host, giám sát runtime |
| Giảm mất dữ liệu | Backup, snapshot, retention, access policy, cơ chế khôi phục |

**Không biện pháp đơn lẻ nào thay thế được ranh giới bảo mật end-to-end.** Một image tốt vẫn có thể bị mount sai volume; một Pod dùng rootfs chỉ đọc vẫn có thể bị lộ token; một mount namespace riêng vẫn có thể dẫn tới filesystem dùng chung.

## 8. Kubernetes: thiết kế Pod giảm bề mặt filesystem

### 8.1. Ví dụ manifest dùng rootfs chỉ đọc và mount ghi tối thiểu

Ví dụ sau dành cho bài thực hành, **chưa phải cấu hình đầy đủ để chạy production**. Giả sử ứng dụng chỉ cần ghi file tạm vào `/tmp`, không cần gọi Kubernetes API và không cần mount dữ liệu host.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: isolated-fs-demo
  namespace: lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.test/training/isolated-fs-demo:v1
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: scratch
          mountPath: /tmp
          readOnly: false
      resources:
        requests:
          cpu: 100m
          memory: 64Mi
        limits:
          cpu: 500m
          memory: 256Mi
  volumes:
    - name: scratch
      emptyDir:
        medium: Memory
        sizeLimit: 32Mi
~~~

**Giải thích quan trọng:**

1. `readOnlyRootFilesystem: true` yêu cầu root filesystem ở chế độ chỉ đọc.
2. `emptyDir` cung cấp chỗ ghi riêng có chủ đích tại `/tmp`, dùng chung trong Pod nếu được mount vào thêm container khác. Chọn `medium: Memory` khiến volume dùng `tmpfs`; dữ liệu và việc sử dụng bộ nhớ vẫn cần quản lý.
3. `sizeLimit` giúp hạn chế dung lượng volume theo cơ chế hỗ trợ, nhưng **không thay thế** đánh giá memory limit, hành vi khi hết bộ nhớ và các giới hạn tài nguyên ở node.
4. `automountServiceAccountToken: false` tránh tự mount API token khi workload không cần; không ảnh hưởng đến các secret khác được khai báo rõ ràng.
5. Drop capabilities, `allowPrivilegeEscalation: false` và seccomp giảm một số cách tiến trình có thể tác động vào kernel; các biện pháp này bổ trợ mount namespace.
6. Image reference trong ví dụ chỉ là placeholder thuộc miền minh họa, không thể pull như một artifact thực. Khi triển khai thật cần dùng nguồn được phép, pin digest/kiểm chứng nguồn gốc theo chính sách, và kiểm thử ứng dụng có cần thêm CA, dữ liệu cấu hình hoặc đường ghi nào khác.

Manifest trên **không có hostPath, không có `Bidirectional`, không dùng privileged**, nhưng vẫn cần quy trình kiểm thử workload: ứng dụng có thể cố ghi vào `/var/log`, `/app` hoặc cache của thư viện và thất bại khi rootfs chỉ đọc.

### 8.2. Ví dụ tham chiếu Secret qua volume có giới hạn

Nếu ứng dụng cần một khóa được cấp từ secret, có thể cấu hình volume và mount cụ thể như sau. Đây là **đoạn trích**, cần ghép đúng vị trí `spec.containers[].volumeMounts` và `spec.volumes` trong Pod:

~~~yaml
# Trong phần volumeMounts của container:
- name: api-credential
  mountPath: /var/run/app-credential
  readOnly: true

# Trong phần volumes của Pod:
- name: api-credential
  secret:
    secretName: app-credential
    items:
      - key: token
        path: token
    defaultMode: 0400
~~~

Nội dung secret **không xuất hiện trong manifest mẫu**. `defaultMode` quy định mode file mặc định cho key được project; lưu ý **mode `0400` gắn với chủ sở hữu file**, thường là root theo cách mount được thiết lập. Nếu process chạy UID 10001, cần **kiểm tra khả năng đọc thực tế** và cách runtime/volume hỗ trợ quyền; đừng mặc định non-root đọc được file `0400`.

Tùy nhu cầu, có thể dùng nhóm quyền phù hợp hoặc cách cấp secret khác đã được kiểm chứng, tránh mở đọc rộng (`world-readable`). Không đưa secret thật vào tài liệu đào tạo hoặc output điều tra. Mục tiêu của ví dụ là nhận diện điểm cần ra quyết định, **không khẳng định cấu hình này hoạt động nguyên trạng cho mọi Pod**.

### 8.3. Những kiểm soát nên gắn với admission

Khi tổ chức quản lý nhiều workload, kiểm tra thủ công mỗi manifest là chưa đủ. Có thể áp dụng:

- **Pod Security Standards / Pod Security Admission** ở mức phù hợp (ví dụ `Restricted` cho workload thông thường) để ngăn các đặc quyền nguy hiểm theo bộ quy tắc và phiên bản áp dụng.
- Chính sách admission bổ sung để giới hạn `hostPath`, mount propagation `Bidirectional`, quyền privileged, cho phép volume theo danh sách và yêu cầu `readOnlyRootFilesystem` trong nhóm ứng dụng phù hợp.
- **RBAC** cho quyền tạo/sửa Pod, Deployment, DaemonSet và các workload có khả năng nhận mount nhạy cảm; người được sửa Pod có thể tạo ảnh hưởng khác với người chỉ được xem Pod.
- **Phân tách node pool** và quản lý ngoại lệ cho các daemon hệ thống cần mount hoặc thao tác host.
- **Audit** thay đổi Pod spec và cảnh báo khi xuất hiện hostPath, quyền privileged, socket mount hoặc propagation hai chiều trái dự kiến.

Pod Security Admission không bao gồm mọi chính sách bảo mật filesystem mong muốn và không tự kiểm chứng image, dữ liệu trên volume hay quyền ứng dụng. Các chính sách tùy chỉnh cần được đánh giá độc lập với khả năng hỗ trợ của cluster.

## 9. Phòng thực hành A: quan sát một rootfs chỉ đọc trên Docker

**Mục tiêu:** chứng minh rằng đường thuộc rootfs không ghi được, trong khi một mount `tmpfs` riêng vẫn có thể ghi. Bài thực hành chạy trên máy lab/VM có Docker đã được cho phép; không sử dụng thông tin production, không mount host path, không cần cấp `--privileged` hay `CAP_SYS_ADMIN`.

**Điều kiện:** image minh họa `busybox:1.36` phải có sẵn hoặc được kéo từ nguồn được tổ chức cho phép. Trong môi trường production, nên pin digest và kiểm chứng image theo chính sách. Đoạn lệnh không phụ thuộc một registry nội bộ cụ thể.

~~~bash
docker run --rm \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m \
  busybox:1.36 \
  sh -c '
    echo "Mount namespace:"
    readlink /proc/self/ns/mnt
    echo "Try writing under rootfs:"
    if touch /etc/should-fail 2>/dev/null; then
      echo "UNEXPECTED: /etc is writable"
    else
      echo "EXPECTED: rootfs is read-only"
    fi
    echo "Try writing under /tmp:"
    touch /tmp/works && echo "EXPECTED: tmpfs is writable"
    echo "Read a few mount records:"
    head -n 8 /proc/self/mountinfo
  '
~~~

**Dự kiến quan sát:**

- Lệnh `touch /etc/should-fail` thất bại vì không có quyền ghi lên rootfs (giả sử không có mount ghi riêng tại `/etc`).
- Lệnh `touch /tmp/works` thành công, bởi `/tmp` được cấp một mount tmpfs read-write.
- `/proc/self/mountinfo` thể hiện mount root và các mount phụ từ góc nhìn container, nhưng thứ tự/nguồn mount phụ thuộc engine và kernel; không yêu cầu output phải khớp từng dòng.
- Không có dữ liệu bền vững được chủ động chia sẻ ra host; `--rm` yêu cầu dọn container khi kết thúc. Điều này không phải chứng minh mọi dữ liệu được xóa tức thời khỏi mọi nơi trên máy.

**Nhận xét bảo mật:** `--read-only` giảm vùng ghi trong rootfs, nhưng vẫn không cản đọc các file vốn được phép đọc hoặc gửi dữ liệu ra các kênh khác. Bài lab đã tắt mạng (`--network none`) để tập trung quan sát filesystem.

### 9.1. Câu hỏi sau thực hành

1. Vì sao `/tmp` ghi được dù container có `--read-only`? Nêu rõ mount point và nguồn dữ liệu.
2. Nếu thay `tmpfs` bằng bind mount đến một thư mục host được cấp ghi, những file nào có thể bị ảnh hưởng ngoài container?
3. Nếu một secret được mount read-only vào `/run/secret`, một process có quyền đọc secret có thể gửi nó đi nơi khác không? Kiểm soát nào cần thêm?
4. Vì sao đọc `mountinfo` chỉ là quan sát cấu hình, chưa chứng minh container không thể vượt ranh giới?

## 10. Phòng thực hành B: kiểm kê mount trên Kubernetes

**Bối cảnh giả định:** nhóm sở hữu namespace `lab` muốn xác định Pod nào có thể ghi filesystem host hoặc sử dụng mount propagation khác mặc định. Chỉ thực hiện trong môi trường được cấp quyền. Ưu tiên **đọc cấu hình Pod và metadata mount**; không cần in giá trị `Secret.data`.

### 10.1. Các lệnh quan sát an toàn

~~~bash
# Liệt kê Pod và node, giúp xác định nơi volume hostPath sẽ trỏ tới.
kubectl -n lab get pods -o wide

# Xem tên container và danh sách image đang khai báo.
kubectl -n lab get pods \
  -o custom-columns='POD:.metadata.name,IMAGES:.spec.containers[*].image'

# Nếu được phép xem YAML, cần rà soát kỹ output trước khi chia sẻ:
# Pod spec có thể chứa environment variables ghi giá trị rõ.
# Chỉ lấy một trường đã định, ví dụ danh sách volume của một Pod:
kubectl -n lab get pod isolated-fs-demo \
  -o jsonpath='{range .spec.volumes[*]}{.name}{"\t"}{.emptyDir}{"\n"}{end}'

# Kiểm tra Pod dùng ServiceAccount nào; không lấy token.
kubectl -n lab get pod isolated-fs-demo \
  -o jsonpath='{.spec.serviceAccountName}'
~~~

**Giới hạn:** lệnh JSONPath ở ví dụ in tên volume và thông tin `emptyDir`; với volume khác, cần chọn **trường metadata cụ thể**, tránh xuất toàn bộ Secret/projected value hoặc biến môi trường. Một số giá trị `jsonpath` rỗng do trường không được khai báo; giá trị mặc định phải được diễn giải theo API và policy thực tế.

Nếu cần quan sát namespace bên trong container và được phép dùng `exec`, có thể chạy lệnh chỉ đọc:

~~~bash
# Chỉ thực hiện trên Pod lab và container có các lệnh cần thiết.
kubectl -n lab exec isolated-fs-demo -c app -- \
  readlink /proc/self/ns/mnt

kubectl -n lab exec isolated-fs-demo -c app -- \
  cat /proc/self/mountinfo
~~~

`kubectl exec` yêu cầu quyền `pods/exec`, tạo hoạt động audit, và image tối giản có thể không có `readlink` hoặc `cat`. Nếu chính sách cấm exec, **không tìm cách vượt chính sách**; dùng Pod spec, dữ liệu runtime được phép truy cập hoặc môi trường lab thay thế. Metadata mount có thể tiết lộ cấu trúc hạ tầng.

### 10.2. Thu thập bằng chứng theo bảng

| Trường cần ghi | Ví dụ dạng metadata | Câu hỏi cần trả lời |
| --- | --- | --- |
| Pod / container / node | `orders-api` / `app` / `worker-01` | Nguồn mount thực sự nằm trên node nào? |
| Rootfs write mode | `readOnlyRootFilesystem: true` | Có volume nào được ghi ngoài rootfs không? |
| Volume type | `emptyDir`, PVC, Secret, `hostPath` | Dữ liệu nằm ở đâu và ai có quyền quản trị? |
| Mount path | `/tmp`, `/data`, `/run/secrets` | Đường này có che khuất file image không? |
| Read-only | `volumeMount.readOnly: true` | Quyền thực tế và submount có phù hợp không? |
| Propagation | `None` / `HostToContainer` / `Bidirectional` | Sự kiện mount từ host có thể truyền vào/ra không? |
| Identity | UID/GID, ServiceAccount, capabilities | Quyền đọc/ghi dữ liệu và đổi mount thuộc về ai? |
| Policy và owner | Admission, tên nhóm duyệt ngoại lệ | Ai phê duyệt, theo dõi và thu hồi quyền? |

**Đầu ra:** một bảng ít nhất 5 mount/nguồn dữ liệu với nhận xét về quyền truy cập, ít nhất 2 giả thuyết rủi ro có điều kiện và 2 đề xuất kiểm soát gắn với bằng chứng. Không cần thực hiện thử nghiệm ghi lên volume thật hoặc nút production để chứng minh nguy cơ.

## 11. Phân tích các kịch bản đe dọa có điều kiện

Khi mô hình hóa hệ thống tệp của container, cần xác định **đầu vào, ranh giới, quyền và tài sản** thay vì chỉ đánh dấu “mount namespace đang bật”.

### Kịch bản 1 — Bind mount có quyền ghi vào dữ liệu host

**Giả định:** ứng dụng chạy trong Pod có thể nhận dữ liệu từ mạng; Pod được cấp một `hostPath` read-write trỏ tới thư mục host chứa cấu hình của agent.

**Đường đe dọa:** nếu ứng dụng bị chiếm và UID/permission cho phép sửa file trong mount, kẻ tấn công có thể thay nội dung cấu hình agent, ảnh hưởng node hoặc phần mềm vận hành. **Không cần giả định container tự thoát namespace**; quyền đã được cấp qua mount.

**Kiểm chứng:** danh sách `volumeMounts` và `volumes`, đường hostPath, readOnly flag, ACL/mode thực tế, UID/GID, capabilities và chức năng agent dùng thư mục đó.

**Giảm thiểu:** loại bỏ mount nếu không thật sự cần; chuyển sang volume chuyên dụng; sử dụng read-only khi chỉ cần đọc; giới hạn đường nguồn, UID, admission, giám sát thay đổi và owner của ngoại lệ.

### Kịch bản 2 — Mount propagation hai chiều

**Giả định:** một Pod đặc quyền quản lý mount dùng `mountPropagation: Bidirectional` để thao tác volume phục vụ ứng dụng.

**Đường đe dọa:** nếu process bị chiếm và quyền mount còn hiệu lực, các sự kiện mount có thể lan sang mount tree của host thông qua quan hệ shared thích hợp, ảnh hưởng các tiến trình hoặc workload khác.

**Kiểm chứng:** Pod privileged, mount source, propagation mode ở Pod và host, peer/master group trong `mountinfo`, nhiệm vụ thực sự của daemon và các chính sách bảo vệ.

**Giảm thiểu:** giới hạn chức năng cho system component được tin cậy, cô lập node pool, giảm đặc quyền/mount scope, kiểm soát thay đổi và theo dõi mount events. Không gắn `Bidirectional` cho ứng dụng web thông thường.

### Kịch bản 3 — Rootfs chỉ đọc nhưng secret vẫn bị lộ

**Giả định:** Pod có `readOnlyRootFilesystem: true`, song ứng dụng cần đọc API token từ Secret volume và có kết nối egress đến Internet.

**Đường đe dọa:** khi ứng dụng có lỗi cho phép đọc dữ liệu ngoài ý muốn hoặc chạy code dưới danh tính ứng dụng, token mà ứng dụng có quyền đọc vẫn có thể bị trích xuất qua kết nối được phép. Rootfs chỉ đọc không ngăn việc đọc token.

**Kiểm chứng:** loại và số lượng Secret được mount, file permissions, IAM/RBAC liên quan, egress path, log redaction và chu kỳ rotate.

**Giảm thiểu:** chỉ mount secret cần thiết, giảm quyền token, hạn chế egress, sửa lỗi ứng dụng, bổ sung quan sát runtime và quy trình rotate/revoke.

### Kịch bản 4 — Hai container tưởng riêng nhưng dùng chung dữ liệu

**Giả định:** init container ghi dữ liệu cấu hình vào `emptyDir`, app container dùng lại volume đó. Một bước xử lý kém tin cậy có thể ghi file mà app tin tưởng.

**Đường đe dọa:** nếu file do phía ít tin cậy có quyền ghi được app tải như cấu hình/mã hoặc dữ liệu cần toàn vẹn, đây có thể là điểm chuyển giao tin cậy dù hai container có mount namespace khác nhau.

**Kiểm chứng:** volumeMount của từng container, đường ghi, quyền ownership, cách app phân tích/tải file và quy trình phê duyệt nội dung.

**Giảm thiểu:** giảm quyền ghi, tách thư mục/tài nguyên, xác thực định dạng và nguồn dữ liệu trước sử dụng, tránh dùng file chia sẻ như kênh trao quyền mặc định.

### Kịch bản 5 — Image chứa secret trong layer ẩn

**Giả định:** trong Dockerfile cũ, build từng sao chép một file chứa credential rồi xóa file ở lệnh sau. Container runtime hiện tại không hiển thị file tại rootfs merge.

**Đường đe dọa:** nếu một bên có quyền pull và đọc layer image, dữ liệu có thể vẫn tồn tại trong artifact, bất chấp file đã bị che/xóa khỏi cái nhìn trong container.

**Kiểm chứng:** Dockerfile, lịch sử build, nội dung layer theo quy trình xử lý secret an toàn, quyền registry, vòng đời image/cache và thời điểm credential được thu hồi.

**Giảm thiểu:** không đưa secret vào build context hoặc layer, sử dụng build-secret mechanism thích hợp, phát hành artifact sạch và thu hồi/rotate credential đã lộ; kiểm soát quyền pull và lưu giữ artifact cũ.

**Bài học chung:** cùng một mount namespace có thể chứa dữ liệu ít quyền hoặc rất nhạy cảm tùy cách hệ thống cấu hình mount. Cần mô hình hóa **quyền nhận dữ liệu thực tế**, không chỉ cơ chế cách ly tên đường dẫn.

## 12. Giám sát runtime và ứng phó khi nghi ngờ ranh giới mount bị lạm dụng

Mount namespace còn liên quan tới công tác phát hiện sự cố. Không phải mọi mount mới đều đáng ngờ: một số agent, CSI driver hoặc workload hệ thống có thể cần tạo mount đúng quy trình. Điều cần theo dõi là **sự thay đổi bất thường so với quyền và chức năng đã phê duyệt**.

### 12.1. Những tín hiệu đáng điều tra

- Pod/DaemonSet mới có `hostPath` trỏ tới đường nhạy cảm của node, nhất là socket runtime hoặc thư mục credential.
- Container chuyển sang `privileged`, được thêm `CAP_SYS_ADMIN` hoặc thay đổi propagation sang `Bidirectional` ngoài ngoại lệ được duyệt.
- File nhạy cảm trên node bị đọc hoặc thay đổi bởi process/identity không có trong baseline.
- Sự kiện mount/unmount phát sinh bất thường trong node pool chạy workload ứng dụng thông thường.
- Image/workload bỗng xuất hiện đường mount mới, thay đổi rootfs mode hoặc quyền đọc secret sau một bản deploy.
- Egress tăng đột biến sau khi workload được cấp volume chứa dữ liệu nhạy cảm.
- Audit log thể hiện thay đổi Pod spec, RoleBinding hoặc chính sách admission liên quan mount và đặc quyền.

Không chỉ dựa vào **một** sự kiện syscall: các container và kernel có thể phát sinh thao tác hợp lệ tùy runtime. Cần liên hệ **thời gian, workload identity, tên node, Pod spec, user thực hiện và các hoạt động mạng/file** để quyết định có sự cố hay không.

### 12.2. Quy trình xử lý an toàn

1. **Xác minh phạm vi:** Pod/namespace/node nào bị ảnh hưởng, volume nguồn ở đâu, được mount read-write hay read-only, có propagating mount không và có workload nào dùng chung dữ liệu?
2. **Bảo toàn bằng chứng:** lưu metadata Pod/Deployment, sự kiện admission, audit Kubernetes, log registry/CI liên quan và telemetry runtime theo quy định; không xuất giá trị Secret hoặc làm thay đổi đường nguồn khi chưa có kế hoạch.
3. **Hạn chế ảnh hưởng:** phối hợp nhóm vận hành để thu hồi quyền tạo Pod nhạy cảm, chặn luồng không cần thiết, cô lập workload/node khi thích hợp và đánh giá hệ quả đối với dịch vụ.
4. **Khôi phục an toàn:** sửa manifest/policy, triển khai lại từ image đã kiểm chứng, xử lý dữ liệu có thể bị sửa, rotate/revoke credential bị phơi lộ và thay node nếu mức tin cậy của node không còn đảm bảo.
5. **Xác nhận kiểm soát:** chứng minh Pod mới không còn mount nguy hiểm, policy thực sự ngăn cấu hình cũ, audit và cảnh báo vận hành đúng.
6. **Cập nhật threat model:** bổ sung đường tấn công, owner, phạm vi ảnh hưởng, bằng chứng và bài học thay đổi quy trình phát hành.

Trong sự cố trên node, **không tùy tiện tháo mount (`umount`), xóa file nguồn hoặc sửa host trực tiếp** để “làm sạch” khi chưa xác định tác động: có thể làm gián đoạn volume của workload khác, mất dữ liệu hoặc phá hủy bằng chứng. Cần theo quy trình quản lý sự cố của tổ chức.

## 13. Sai lầm thường gặp và cách sửa

| Nhận định sai | Diễn giải đúng |
| --- | --- |
| “Mount namespace tạo bản sao filesystem.” | Nó tách góc nhìn mount; nội dung có thể dùng chung hoặc được tổ chức bằng image layer/volume. |
| “Container nhìn thấy `/` riêng nghĩa là không thể đọc host.” | Bind mount, socket, namespace khác và đặc quyền vẫn có thể mở đường tới host. |
| “`chroot` là một sandbox bảo mật đầy đủ.” | `chroot` chỉ đổi gốc phân giải đường dẫn, không tự tách mount, quyền, kernel hoặc descriptor đã mở. |
| “Image file đã xóa ở layer sau thì không còn.” | Nội dung layer trước có thể vẫn nằm trong artifact và cache. |
| “`readOnlyRootFilesystem` làm tất cả file chỉ đọc.” | Mount/volume riêng vẫn có thể ghi; quyền đọc dữ liệu không biến mất. |
| “`rprivate` đồng nghĩa dữ liệu được bảo vệ.” | Nó giảm lan truyền sự kiện mount, không quyết định quyền ghi vào nguồn. |
| “Khác mount namespace nghĩa là không chia sẻ volume.” | Nhiều namespace có thể mount cùng filesystem nguồn. |
| “`hostPath` mặc định là lỗ hổng thoát container.” | Phải xét đường nguồn và quyền; đây là bề mặt rủi ro cần kiểm soát, không phải chứng cứ đã bị khai thác. |
| “Secret volume nằm trong Pod nên chỉ app chính đọc được.” | Cần xem volume mount ở container nào, UID/GID/mode, quyền tiến trình và các đường sao chép dữ liệu. |
| “`readOnly: true` bảo đảm người khác không sửa dữ liệu đó.” | Nó chặn ghi qua mount tương ứng; bên khác có đường ghi tới nguồn vẫn có thể sửa. |
| “Chỉ cần kiểm tra `kubectl get pods` là đủ.” | Phải xác minh cả source mount, policy, runtime, node, danh tính và đường dữ liệu. |

## 14. Câu hỏi tự kiểm tra và bài tập suy luận

**Câu 1.** Hai container thuộc hai mount namespace khác nhau nhưng đều gắn cùng một PVC read-write. Khi container A sửa file, container B có thể thấy thay đổi không?  
**Trả lời:** có thể, vì hai mount trỏ tới cùng nguồn dữ liệu; kết quả còn phụ thuộc cơ chế lưu trữ, đồng bộ và quyền. Mount namespace không tự nhân bản volume.

**Câu 2.** Vì sao tiến trình thấy một đường dẫn `/data` không cho biết dữ liệu được lưu ở đâu?  
**Trả lời:** đó có thể là thư mục trong writable layer, mount tmpfs, PVC, bind mount từ host hoặc nguồn khác. Phải đối chiếu `mountinfo`, Pod spec và backend storage.

**Câu 3.** Nếu một Pod đã có `readOnlyRootFilesystem: true` nhưng mount `emptyDir` read-write tại `/tmp`, có phải cấu hình bị mâu thuẫn?  
**Trả lời:** không. Root filesystem và volume mount là hai đường truy cập khác nhau; cần giới hạn dung lượng, quyền và dữ liệu tại `/tmp`.

**Câu 4.** Một volume có propagation `None` nhưng được mount read-write từ host. Tác nhân chạy trong container có thể sửa file host không?  
**Trả lời:** có thể, nếu quyền filesystem/LSM và cấu hình mount cho phép; `None` không ngăn thao tác ghi file, chỉ liên quan đến lan truyền sự kiện mount.

**Câu 5.** `HostToContainer` khác `Bidirectional` thế nào?  
**Trả lời:** trong quan hệ propagation phù hợp, `HostToContainer` cho phép truyền sự kiện mount từ host vào phía container mà không truyền ngược; `Bidirectional` có thể truyền hai chiều và cần kiểm soát rất chặt.

**Câu 6.** Nếu file secret không còn thấy trong container sau khi mount một volume khác lên cùng đường dẫn, có thể coi secret đã bị xóa vĩnh viễn không?  
**Trả lời:** không. Mount mới có thể che khuất đường dẫn trong namespace; nội dung ở filesystem bên dưới hoặc artifact/build layer có thể còn.

**Câu 7.** Khi thực hành trên production, có nên tạo một mount vào `/var/lib` của node để kiểm tra xem Pod có đọc được không?  
**Trả lời:** không cần và có thể gây rủi ro. Có thể đánh giá Pod spec, policy, quyền và metadata đã được cấp phép; thử nghiệm tác động đến node chỉ thực hiện theo quy trình/VM lab chuyên biệt.

**Câu 8.** Vì sao đặt `defaultMode: 0400` trên Secret volume không chắc giúp ứng dụng chạy UID 10001 đọc được?  
**Trả lời:** quyền file còn liên quan đến chủ sở hữu file thực tế, nhóm và cách volume được cấp; file thuộc root mode 0400 thường không cho UID 10001 đọc. Cần kiểm tra và thiết kế quyền cụ thể.

**Bài tập tình huống:** Pod A chạy ứng dụng web, mount hostPath `/srv/shared` read-write; Pod B trong namespace khác cũng mount nguồn đó read-only. Hãy trả lời: (1) namespace khác nhau có ngăn Pod B thấy file mà Pod A mới ghi không; (2) read-only ở Pod B có chặn Pod A sửa nguồn không; (3) cần bổ sung biện pháp nào nếu hai ứng dụng thuộc các nhóm tin cậy khác nhau?

**Gợi ý giải:** (1) Không mặc định ngăn, vì cùng nguồn và phụ thuộc backend storage; (2) Không, read-only chỉ giới hạn đường ghi của B; (3) ưu tiên tách volume/nguồn dữ liệu theo ranh giới tin cậy, least privilege, admission, UID/GID/LSM và kiểm soát truy cập ở backend.

## 15. Checklist áp dụng vào hệ thống thật

Trước khi coi thiết kế filesystem của container là phù hợp, cần có bằng chứng cho các mục sau:

- **Sơ đồ mount:** đã xác định rootfs, image layers, volume, mount point, nguồn host/backend, các nơi dữ liệu được chia sẻ.
- **Mount namespace:** biết Pod/container nào tham gia namespace nào, các trường hợp namespace host được dùng và lý do.
- **Rootfs và ghi dữ liệu:** rootfs chỉ đọc khi phù hợp; các đường ghi được cấp rõ ràng, kích thước và quyền hợp lý.
- **Volume:** không dùng hostPath/socket/device trừ trường hợp có owner, phê duyệt và giới hạn quyền; biết Pod nào cùng đọc/ghi một nguồn.
- **Propagation:** chế độ mặc định/ngoại lệ được hiểu rõ và đã xác minh trên runtime/host, đặc biệt với `HostToContainer` và `Bidirectional`.
- **Danh tính:** kiểm tra UID/GID, user namespace, capabilities, seccomp, LSM, ServiceAccount và quyền đọc file Secret.
- **Image/build:** không đóng gói secret trong image/layer/cache; image có nguồn gốc và thành phần được kiểm soát, có quy trình scan/SBOM phù hợp.
- **Admission:** chính sách Pod/Kubernetes hạn chế cấu hình nguy hiểm và được thực thi trên môi trường liên quan.
- **Quan sát:** có audit thay đổi Pod, cảnh báo mount bất thường và quy trình ứng phó khi node/volume mất độ tin cậy.
- **Bằng chứng:** các kết luận dựa trên cấu hình đang chạy, kiểm tra quyền và log được phép; các giả định chưa xác minh được ghi rõ.

### Ghi nhớ cốt lõi

**Mount namespace giúp một tiến trình có cây mount riêng, nhưng không biến những dữ liệu mà cây mount trỏ tới thành dữ liệu riêng.** Khả năng bảo vệ phụ thuộc vào **nguồn mount, chế độ truy cập, propagation, đặc quyền process, quyền của node và chính sách điều phối**. Khi đánh giá một workload, hãy hỏi: *“Container được cho nhìn thấy những gì, nó có thể đọc hoặc sửa nguồn nào, sự kiện mount có lan qua ranh giới không, và ai có quyền thay đổi những điều đó?”*

Từ các câu hỏi này, người làm DevSecOps có thể kết nối kiến thức cách ly tiến trình với hardening image, quản lý Kubernetes volumes/secrets, bảo vệ host và giám sát runtime, đồng thời tránh đánh giá sai mức độ an toàn chỉ vì container hiển thị một hệ thống thư mục riêng.
