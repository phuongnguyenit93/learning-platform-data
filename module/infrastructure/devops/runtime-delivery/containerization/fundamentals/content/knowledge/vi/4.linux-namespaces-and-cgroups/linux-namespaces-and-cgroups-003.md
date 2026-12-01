# Cơ chế cô lập bằng Linux namespaces và cgroups

## Mount namespace và cách container nhìn thấy cây filesystem riêng

Mount namespace là cơ chế của Linux cho phép một nhóm tiến trình có bảng mount riêng. Khi một mount namespace được tạo, tiến trình trong namespace đó có thể nhìn thấy một cây filesystem khác với tiến trình ở namespace khác. Các thao tác mount và unmount được thực hiện trong namespace có thể được giữ trong phạm vi namespace đó, tùy thuộc vào kiểu lan truyền (mount propagation) của các mount liên quan.

Đối với container, mount namespace giúp runtime dựng một góc nhìn filesystem riêng: gắn root filesystem được tạo từ image, mount `/proc`, `/dev`, các thư mục dữ liệu và những đường dẫn cần thiết khác. Tiến trình trong container nhìn thấy cây mount mà runtime đã chuẩn bị. Cơ chế này là một phần của kiến trúc cô lập Linux cùng với PID, network, user, IPC, UTS namespaces và cgroups.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói ứng dụng bằng image và layer, cách runtime khởi chạy tiến trình, cách namespaces cô lập góc nhìn tài nguyên và cách cgroups giới hạn mức sử dụng tài nguyên. Hiểu mount namespace giúp giải thích vì sao hai container có thể nhìn thấy các thư mục `/etc`, `/proc` hoặc `/data` khác nhau, cách bind mount đưa dữ liệu từ host vào container và vì sao cấu hình mount propagation có thể làm thay đổi hành vi giữa host với container.

### 1. Mount là gì và vì sao cần namespace riêng?

Trên Linux, filesystem được tổ chức thành một cây bắt đầu từ `/`. Một filesystem hoặc một thư mục có thể được gắn vào một vị trí trong cây đó bằng thao tác mount. Ví dụ, một phân vùng có thể được gắn tại `/data`, một filesystem `proc` tại `/proc`, hoặc một thư mục của host được bind mount vào một đường dẫn khác.

Bảng mount của tiến trình quyết định filesystem nào xuất hiện ở vị trí nào trong cây mà tiến trình nhìn thấy. Nếu mọi tiến trình trên host cùng dùng một bảng mount, một thao tác mount phục vụ container có thể ảnh hưởng đến góc nhìn của tiến trình khác. Mount namespace tạo một không gian mount riêng để runtime dựng cây filesystem cho container.

Khi tiến trình tạo mount namespace mới bằng `unshare(CLONE_NEWNS)` hoặc `clone(CLONE_NEWNS)`, kernel tạo một bản sao của danh sách mount hiện tại cho namespace mới. Sau đó, các thao tác mount/unmount trong namespace mới có thể được thực hiện độc lập, với điều kiện mount propagation không truyền sự kiện sang namespace khác. Việc tạo namespace không tự sao chép toàn bộ dữ liệu trên đĩa; các mount vẫn tham chiếu tới filesystem và đối tượng lưu trữ thực tế.

Ví dụ, host có `/srv/app/config.yml`. Runtime có thể bind mount file này vào `/etc/app/config.yml` trong container. Tiến trình container nhìn thấy file tại đường dẫn đích, trong khi cây filesystem của host vẫn có đường dẫn riêng. Nếu mount được đặt chỉ đọc, ứng dụng có thể đọc cấu hình nhưng không ghi thay đổi qua mount đó.

### 2. Mount namespace hoạt động như thế nào?

Mỗi tiến trình Linux thuộc về một mount namespace. Các tiến trình được tạo bằng `fork()` hoặc `clone()` thường kế thừa mount namespace của tiến trình cha, trừ khi việc tạo tiến trình yêu cầu namespace mới. Nhiều tiến trình có thể cùng tham gia một mount namespace. Có thể tạo namespace mới, hoặc chuyển một tiến trình vào namespace đã tồn tại nếu đáp ứng điều kiện quyền và kernel.

Các thao tác liên quan thường gặp:

- `unshare(CLONE_NEWNS)` tạo mount namespace mới cho tiến trình gọi.
- `clone(CLONE_NEWNS, ...)` tạo tiến trình mới trong mount namespace mới.
- `setns(fd, CLONE_NEWNS)` đưa tiến trình vào mount namespace được tham chiếu bởi file descriptor.
- `mount()` và `umount2()` thay đổi cây mount mà tiến trình hiện tại nhìn thấy, theo quy tắc propagation.

Sơ đồ dưới đây minh họa hai namespace có cây mount riêng. Cả hai có thể tham chiếu đến cùng dữ liệu trên host, nhưng vị trí mount và các mount bổ sung có thể khác nhau.

```mermaid
flowchart TB
    K[Linux kernel]
    K --> H[Mount namespace của host]
    K --> C[Mount namespace của container]
    H --> HR[Cây mount của host]
    HR --> H1[/ /]
    H1 --> H2[/srv/app]
    H1 --> H3[/var/log]
    C --> CR[Cây mount của container]
    CR --> C1[/ / từ rootfs]
    C1 --> C2[/etc/app từ bind mount]
    C1 --> C3[/proc từ procfs]
    C1 --> C4[/data từ volume]
```

Namespace cô lập **cây mount nhìn thấy**, còn quyền đọc/ghi thực tế vẫn chịu ảnh hưởng của quyền Unix, ACL, mount options, user namespace, LSM như SELinux/AppArmor và chính sách của runtime. Một đường dẫn không xuất hiện trong cây mount của container thì tiến trình thường không thể truy cập nó bằng đường dẫn đó; ngược lại, nếu host directory được bind mount vào container, dữ liệu nguồn vẫn là dữ liệu thật và có thể bị đọc hoặc sửa theo quyền của mount.

### 3. Mount tree và root filesystem của container

Mount namespace không chỉ là danh sách các đường dẫn độc lập. Kernel quản lý các mount như một cây có quan hệ cha/con. Mỗi mount có điểm gắn, nguồn filesystem, mount options và có thể có các mount con. Một mount mới có thể che khuất nội dung trước đó tại cùng điểm gắn trong cây nhìn thấy của tiến trình.

Container thường bắt đầu với root filesystem được chuẩn bị từ image. Image gồm nhiều layer; engine hợp nhất các layer thành một filesystem có thể dùng làm rootfs, thường qua storage driver như OverlayFS. Runtime nhận đường dẫn rootfs trong bundle, thiết lập mount namespace và gắn root filesystem đó làm `/` mà tiến trình container nhìn thấy.

Quy trình khái quát:

1. Engine tải image và chuẩn bị các layer.
2. Storage driver tạo filesystem hợp nhất cho container.
3. Runtime tạo mount namespace và thiết lập propagation phù hợp.
4. Runtime gắn rootfs, các filesystem hệ thống như `/proc`, `/dev`, `/sys` theo cấu hình, cùng các bind mount, volume hoặc tmpfs.
5. Runtime chuyển root của tiến trình sang rootfs container, dọn mount cũ theo quy trình của runtime rồi khởi chạy chương trình.

Trong OCI Runtime Specification, trường `root.path` trỏ tới root filesystem của bundle; trường `root.readonly` có thể yêu cầu root filesystem ở chế độ chỉ đọc. Mảng `mounts` mô tả các mount cần thiết, bao gồm `destination`, `type`, `source` và `options`. Runtime sử dụng các thông tin này để dựng cây filesystem trước khi chạy tiến trình.

Ví dụ một container có thể nhìn thấy:

| Đường dẫn trong container | Nguồn thường gặp | Mục đích |
|---|---|---|
| `/` | Rootfs hợp nhất từ image | Chương trình và thư viện của ứng dụng |
| `/proc` | procfs trong PID/mount namespace | Thông tin tiến trình và kernel được cho phép hiển thị |
| `/dev` | tmpfs hoặc thiết bị được runtime cấp | Các device node cần thiết |
| `/etc/app` | Bind mount từ host hoặc cấu hình được cung cấp | Cấu hình ứng dụng |
| `/var/lib/app` | Volume hoặc bind mount | Dữ liệu cần tồn tại qua vòng đời container |
| `/tmp` | Rootfs hoặc tmpfs | Dữ liệu tạm |

Mount namespace và rootfs bổ trợ nhau: rootfs cung cấp nội dung nền; mount namespace xác định cách các filesystem và thư mục được gắn vào cây nhìn thấy của tiến trình.

### 4. Phân biệt mount namespace với `chroot` và `pivot_root`

`chroot()` thay đổi thư mục được xem là `/` khi phân giải đường dẫn của một tiến trình. Nó không tạo mount namespace mới, không cô lập bảng mount và không phải ranh giới bảo mật hoàn chỉnh. Tiến trình có quyền thích hợp hoặc giữ file descriptor tới vị trí bên ngoài có thể vượt ra khỏi góc nhìn mà `chroot` tạo ra trong một số tình huống.

`pivot_root()` thay đổi root filesystem của một mount namespace: root mới trở thành `/`, còn root cũ được chuyển tới một vị trí bên dưới root mới để có thể unmount. Runtime container thường dùng `pivot_root` hoặc một cơ chế tương đương để chuyển tiến trình sang rootfs container, rồi detach root cũ. Lệnh này thao tác trên mount tree và có các điều kiện về mount point, thư mục đích và quyền.

| Cơ chế | Tác động chính | Có tạo mount namespace mới không? |
|---|---|---|
| `chroot()` | Thay đổi root directory dùng khi phân giải đường dẫn | Không |
| `unshare(CLONE_NEWNS)` | Tạo mount namespace mới với cây mount ban đầu được sao chép | Có |
| `pivot_root()` | Hoán đổi root mount của mount namespace hiện tại | Không |
| `setns()` | Tham gia một namespace đã tồn tại | Không tạo mới; chuyển tiến trình sang namespace được chọn |

Do đó, `chroot` không thay thế mount namespace. Một container thông thường kết hợp namespace với rootfs riêng, mount được kiểm soát, user/capability hạn chế và các cơ chế bảo vệ khác.

### 5. Mount propagation: sự kiện mount có lan sang namespace khác không?

Mount namespace tạo cây mount riêng, nhưng Linux còn có cơ chế *shared subtrees* để điều khiển việc truyền sự kiện mount và unmount giữa các mount có quan hệ propagation. Cơ chế này rất quan trọng khi host và container cần chia sẻ một phần thay đổi mount, ví dụ thiết bị hoặc filesystem được gắn động.

Có bốn kiểu propagation cơ bản:

| Kiểu | Hành vi | Trường hợp sử dụng |
|---|---|---|
| `shared` | Sự kiện mount/unmount lan tới các peer mount trong cùng shared peer group; có thể lan hai chiều giữa các peer | Khi các namespace cần cùng nhận thay đổi mount |
| `slave` | Nhận sự kiện từ master nhưng không truyền ngược về master | Khi container cần thấy mount mới từ host nhưng không được tác động ngược lên host |
| `private` | Không truyền sự kiện mount/unmount tới hoặc từ mount khác | Khi cần tách biệt thay đổi mount |
| `unbindable` | Không truyền sự kiện và không cho bind mount mount này | Khi cần ngăn mount cây này được bind mount tiếp |

Các tiền tố `r` trong lệnh như `rshared`, `rslave`, `rprivate` và `runbindable` biểu thị thao tác đệ quy (recursive) trên mount và các mount con bên dưới. Nếu dùng dạng không có `r`, thao tác áp dụng cho mount được chỉ định; các mount con có thể giữ trạng thái propagation riêng.

Sơ đồ đơn giản về hướng lan truyền:

```mermaid
flowchart LR
    subgraph Shared[Shared peer group]
      A[Mount A] <--> B[Mount B]
    end
    M[Master mount] --> S[Slave mount]
    P[Private mount]
    U[Unbindable mount]
```

Trong sơ đồ, sự kiện trên A có thể được truyền tới B và ngược lại; sự kiện trên master có thể đến slave, nhưng sự kiện từ slave không truyền ngược về master. Private và unbindable không tham gia propagation. Đây là mô hình khái niệm; quan hệ thực tế có thể gồm nhiều peer group và mount lồng nhau.

#### 5.1. Kiểm tra propagation trên Linux

Lệnh `findmnt` giúp xem cây mount và các thuộc tính liên quan:

```bash
# Xem cây mount của tiến trình hiện tại
findmnt -o TARGET,SOURCE,FSTYPE,OPTIONS,PROPAGATION

# Xem các mount của tiến trình hiện tại từ procfs
cat /proc/self/mountinfo

# Xem mount namespace của các tiến trình
lsns -t mnt
```

Có thể thay đổi propagation của một mount bằng lệnh `mount` (thường cần quyền quản trị trong namespace tương ứng):

```bash
# Đặt mount và các mount con thành private
mount --make-rprivate /mnt/work

# Đặt mount và các mount con thành shared
mount --make-rshared /mnt/work

# Đặt mount và các mount con thành slave
mount --make-rslave /mnt/work

# Đặt mount và các mount con thành unbindable
mount --make-runbindable /mnt/work
```

Các lệnh trên thay đổi propagation của mount trong namespace hiện tại. Trước khi chạy trên host thật, cần hiểu mount nào đang được chia sẻ và tác động đến workload khác. Nhiều runtime chủ động chuyển một số mount sang private hoặc slave để hạn chế việc thay đổi từ container lan ra host.

#### 5.2. Bind mount và propagation trong Docker

Docker hỗ trợ các tùy chọn bind propagation trên Linux. Ví dụ:

```bash
# Gắn thư mục cấu hình từ host vào container ở chế độ chỉ đọc
docker run --rm \
  --mount type=bind,src=/srv/app-config,dst=/etc/app,readonly \
  nginx:alpine

# Gắn thư mục host với propagation rslave
docker run --rm \
  --mount type=bind,src=/mnt/devices,dst=/mnt/devices,bind-propagation=rslave \
  alpine:latest \
  sh -c 'findmnt /mnt/devices; sleep 60'
```

Ví dụ thứ hai giả định host đã chuẩn bị `/mnt/devices` và có mount cần truyền vào container. `rslave` cho phép container nhận các mount event từ phía master theo quan hệ propagation, nhưng không truyền thay đổi ngược về master. Giá trị propagation phải phù hợp với trạng thái mount phía host; chỉ đặt tùy chọn ở phía container không tự biến một mount private phía host thành shared.

Các giá trị thường dùng là `private`, `rprivate`, `shared`, `rshared`, `slave` và `rslave`. Trên Docker, bind propagation áp dụng cho bind mount trên Linux; không nên giả định hành vi tương tự trên mọi hệ điều hành hoặc mọi backend container.

### 6. Quan sát mount namespace qua `/proc`

Linux cung cấp thông tin namespace và mount của tiến trình qua procfs:

- `/proc/<pid>/ns/mnt` là một magic link đại diện mount namespace của tiến trình.
- `/proc/<pid>/mountinfo` mô tả các mount trong mount namespace của tiến trình đó.
- `/proc/self/ns/mnt` và `/proc/self/mountinfo` tham chiếu namespace và mount table của tiến trình đang đọc.

Ví dụ:

```bash
# Xem định danh mount namespace của shell hiện tại
readlink /proc/self/ns/mnt

# So sánh namespace của hai tiến trình
readlink /proc/1/ns/mnt
readlink /proc/$$/ns/mnt

# Xem mount table của PID 1
cat /proc/1/mountinfo

# Xem mount table của tiến trình hiện tại theo dạng dễ đọc hơn
findmnt -R /
```

Nếu hai tiến trình hiển thị cùng định danh namespace (cùng inode trong biểu diễn `mnt:[...]`), chúng đang tham gia cùng mount namespace tại thời điểm kiểm tra. Nếu khác nhau, mỗi tiến trình có mount namespace riêng. Quyền đọc `/proc/<pid>` có thể bị giới hạn bởi user namespace, quyền hệ thống hoặc chính sách bảo mật.

Một dòng trong `/proc/<pid>/mountinfo` có cấu trúc khái quát:

```text
mount-id parent-id major:minor root mount-point mount-options optional-fields - fs-type mount-source super-options
```

Trong đó:

- `mount-id` và `parent-id` mô tả quan hệ mount trong namespace.
- `major:minor` xác định thiết bị hoặc nguồn filesystem theo cách kernel biểu diễn.
- `root` cho biết thư mục gốc của mount bên trong filesystem nguồn.
- `mount-point` là vị trí mount trong cây filesystem của tiến trình.
- `mount-options` gồm các tùy chọn như `ro`, `rw`, `nosuid`, `nodev`.
- `optional-fields` có thể chứa `shared:X`, `master:X`, `propagate_from:X` hoặc `unbindable` để biểu thị quan hệ propagation.
- Sau dấu phân cách `-` là filesystem type, mount source và superblock options.

Thông tin này hữu ích khi container không thấy một mount mới, nhìn thấy một mount không mong muốn hoặc có sự khác biệt giữa host và container. Hãy so sánh `mountinfo` của đúng PID và đúng thời điểm, đồng thời kiểm tra propagation của các mount cha.

### 7. Thực hành: tạo mount namespace riêng

Trên một máy Linux thử nghiệm có hỗ trợ user namespace/mount namespace và công cụ `util-linux`, có thể dùng `unshare` để tạo namespace mới. Ví dụ sau yêu cầu quyền phù hợp để thực hiện mount:

```bash
# Tạo mount namespace mới và mở shell bên trong namespace đó
sudo unshare --mount --fork bash

# Bên trong shell mới: ngăn thay đổi mount lan ra namespace bên ngoài
mount --make-rprivate /

# Tạo thư mục thử nghiệm trong namespace mới
mkdir -p /tmp/mnt-lab/source /tmp/mnt-lab/target
printf 'file created in the mount namespace\n' > /tmp/mnt-lab/source/example.txt

# Bind mount thư mục source lên target
mount --bind /tmp/mnt-lab/source /tmp/mnt-lab/target

# Kiểm tra nội dung qua đường dẫn đích
cat /tmp/mnt-lab/target/example.txt
findmnt /tmp/mnt-lab/target

# Thoát shell để kết thúc tiến trình trong namespace
exit
```

Sau khi thoát, mount bind chỉ tồn tại trong mount namespace thử nghiệm và được kernel dọn khi không còn tiến trình hay tham chiếu giữ namespace. Thư mục và file tạo trên filesystem dùng chung vẫn có thể còn trên host; mount namespace cô lập cách gắn filesystem, không tự tạo bản sao dữ liệu. Có thể xóa thư mục thử nghiệm sau khi chắc chắn không còn mount đang sử dụng.

Nếu muốn quan sát namespace đang hoạt động, mở shell `unshare` ở một terminal và dùng terminal khác tìm PID của shell đó, sau đó so sánh `/proc/<pid>/ns/mnt` và `/proc/<pid>/mountinfo` với tiến trình host. Một số môi trường container hoặc máy ảo bị giới hạn `CAP_SYS_ADMIN`, user namespace hoặc mount syscall; trong trường hợp đó, thực hành cần máy Linux có quyền phù hợp.

### 8. Tham gia mount namespace của tiến trình khác

`nsenter` cho phép chạy một chương trình trong namespace đã tồn tại. Ví dụ, để xem cây mount của một container đang chạy trên host Linux, trước hết xác định PID tiến trình container trên host bằng công cụ quản lý container, sau đó:

```bash
# Thay <PID> bằng PID host của tiến trình container
sudo nsenter --target <PID> --mount -- findmnt -R /

# Đọc mountinfo của namespace đó
sudo cat /proc/<PID>/mountinfo
```

`nsenter` cần quyền thích hợp để tham gia namespace của tiến trình đích. Việc vào namespace không đồng nghĩa đã chuyển sang đúng root filesystem của container; nếu cần chạy lệnh với root directory của container, phải cân nhắc thêm `--root` hoặc `--wd` theo nhu cầu và phiên bản `nsenter`, đồng thời hiểu rõ tác động của lệnh được chạy.

### 9. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Mount namespace tạo bản sao dữ liệu | Namespace tạo góc nhìn và bảng mount riêng; filesystem nguồn có thể vẫn được chia sẻ |
| Có mount namespace là không thể truy cập host | Host path được bind mount vào container vẫn có thể truy cập theo quyền mount và quyền file |
| `chroot` tương đương mount namespace | `chroot` đổi root directory của tiến trình, không tạo bảng mount riêng |
| Mọi mount event đều bị chặn giữa namespace | Shared/slave propagation có thể truyền sự kiện mount theo quan hệ đã thiết lập |
| `rprivate` và `private` giống nhau | `rprivate` áp dụng đệ quy cho mount con; `private` áp dụng cho mount được chọn |
| Bind mount chỉ chia sẻ file tĩnh | Nếu mount có quyền ghi, thay đổi nội dung có thể ảnh hưởng trực tiếp dữ liệu nguồn trên host |
| `readonly` bảo vệ toàn bộ container | Read-only chỉ áp dụng mount được chỉ định; mount khác vẫn có thể ghi nếu được cấp quyền |
| Volume và mount namespace là cùng một khái niệm | Volume là cơ chế quản lý/lưu trữ dữ liệu; mount namespace quyết định cách mount đó xuất hiện trong cây filesystem của tiến trình |

### 10. Bảo mật và vận hành mount namespace

Mount namespace là một lớp cô lập quan trọng nhưng cần kết hợp với các biện pháp khác:

- Chỉ bind mount các thư mục host mà ứng dụng thực sự cần; tránh mount `/`, `/etc`, `/var/run` hoặc socket quản trị của host nếu không có lý do và kiểm soát rõ ràng.
- Dùng mount chỉ đọc cho cấu hình và dữ liệu tham chiếu; chỉ cấp quyền ghi cho thư mục dữ liệu cần thiết.
- Kết hợp `nosuid`, `nodev` và `noexec` khi phù hợp với loại dữ liệu và yêu cầu ứng dụng.
- Chọn propagation `rprivate` làm mặc định an toàn khi không cần chia sẻ mount event; chỉ dùng `rshared` hoặc `rslave` khi có yêu cầu cụ thể và đã hiểu hướng lan truyền.
- Hạn chế `CAP_SYS_ADMIN`, vì quyền này bao gồm nhiều thao tác quản trị kernel, trong đó có mount; không chạy container privileged nếu workload không cần.
- Kết hợp user namespace, UID/GID không đặc quyền, seccomp và SELinux/AppArmor để giảm tác động khi ứng dụng bị xâm nhập.
- Theo dõi mount table, thay đổi bind mount và quyền truy cập volume; đưa các đường dẫn mount vào quy trình review cấu hình triển khai.
- Kiểm tra hành vi mount khi container được restart, recreate hoặc chuyển host; dữ liệu cần tồn tại phải nằm trên volume hoặc storage được quản lý phù hợp.

Một mount namespace được cấu hình tốt giúp tiến trình container chỉ nhìn thấy cây filesystem cần thiết cho workload. Tuy vậy, mức cô lập thực tế phụ thuộc vào rootfs, mount được cấp, propagation, quyền file và các cơ chế kernel khác. Khi hiểu rõ quan hệ giữa mount tree của host và container, người vận hành có thể thiết kế bind mount, volume, filesystem chỉ đọc và propagation có chủ đích, đồng thời tránh vô tình đưa tài nguyên nhạy cảm của host vào container.
