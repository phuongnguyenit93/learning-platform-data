# Mount, hệ thống tệp ảo và phối hợp nhiều loại hệ thống tệp

## 1. Vì sao một hệ điều hành cần nhiều hệ thống tệp?

Một máy tính thường lưu nhiều loại dữ liệu với đặc tính khác nhau. Hệ điều hành có thể khởi động từ một filesystem cục bộ, gắn thêm volume dữ liệu, hiển thị thông tin tiến trình như tệp, cung cấp thiết bị qua các node trong `/dev`, truy cập thư mục dùng chung qua mạng và tạo filesystem tạm trong RAM.

Nếu mỗi loại filesystem buộc ứng dụng dùng một bộ API riêng, chương trình sẽ phải biết dữ liệu nằm trên ext4, XFS, NFS, tmpfs hay một nguồn khác. Linux và nhiều hệ điều hành giải quyết vấn đề này bằng một lớp trừu tượng thống nhất.

Trên Linux, **Virtual File System (VFS)** cung cấp giao diện chung cho thao tác tệp và thư mục. **Mount** gắn một filesystem vào cây thư mục mà tiến trình nhìn thấy. Nhờ đó, nhiều filesystem có thể cùng tồn tại trong một không gian tên đường dẫn.

Chủ đề thuộc chương Hệ thống tệp của Computer Science System Foundations. Nó kết nối filesystem, kernel, bộ nhớ, thiết bị, mạng và container để giải thích cách một đường dẫn được phân giải, dữ liệu đi qua VFS đến filesystem cụ thể, và vì sao mount namespace ảnh hưởng đến những gì mỗi tiến trình nhìn thấy.

## 2. Cây thư mục và mount point

Trong Unix-like OS, tiến trình truy cập dữ liệu qua một cây đường dẫn thống nhất bắt đầu từ `/`. Một filesystem có thể được gắn tại một thư mục trong cây này, gọi là **mount point**.

Ví dụ:

~~~text
/
├── bin
├── etc
├── home
│   └── users
├── proc
├── sys
├── dev
├── var
└── data       <- filesystem dữ liệu được mount tại đây
~~~

Giả sử phân vùng dữ liệu được mount vào `/data`. Khi ứng dụng mở `/data/report.csv`, kernel phân giải các thành phần đường dẫn từ `/`, đi đến mount point `/data`, rồi tiếp tục tra cứu trong filesystem đã gắn tại đó.

Mount point thường là một thư mục đã tồn tại. Khi filesystem được mount lên đó, nội dung trước đó của thư mục bị che khuất trong cây mount hiện tại; dữ liệu cũ không tự động bị xóa. Khi unmount filesystem, nội dung cũ của thư mục mount point lại xuất hiện.

### 2.1. Mount không phải là copy dữ liệu

Mount không sao chép toàn bộ dữ liệu vào thư mục đích. Nó gắn root của filesystem hoặc một cây thư mục hiện có vào vị trí trong namespace. Các thao tác đọc/ghi sau đó được chuyển đến filesystem tương ứng.

Ví dụ:

~~~bash
mount /dev/sdb1 /data
~~~

Lệnh này yêu cầu kernel gắn filesystem trên thiết bị `/dev/sdb1` tại `/data` theo loại filesystem và tùy chọn phù hợp. Nó không di chuyển các tệp cũ từ thư mục `/data` sang thiết bị mới.

### 2.2. Mount lồng nhau

Một mount point có thể nằm bên trong một filesystem đã mount:

~~~text
/
└── data              <- filesystem A
    ├── archive
    └── current       <- filesystem B được mount lồng
~~~

Đường dẫn `/data/archive` thuộc filesystem A, còn `/data/current` thuộc filesystem B. Cùng một cây đường dẫn có thể đi qua nhiều filesystem khác nhau.

## 3. Virtual File System (VFS)

VFS là lớp trừu tượng trong kernel giúp các syscall như `open()`, `read()`, `write()`, `mkdir()`, `stat()` và `rename()` làm việc với nhiều filesystem thông qua một mô hình thao tác chung.

~~~mermaid
flowchart TD
    A["Ứng dụng"] --> B["System calls: open/read/write/stat"]
    B --> C["VFS trong kernel"]
    C --> D["Filesystem driver"]
    D --> E["Block device / mạng / thiết bị / nguồn dữ liệu"]
    E --> F["Dữ liệu và metadata"]
~~~

Khi ứng dụng gọi `open("/data/a.txt")`, VFS tham gia phân giải đường dẫn, kiểm tra quyền và điều phối thao tác đến filesystem đang quản lý mount tương ứng. Filesystem cụ thể quyết định cách tìm metadata và đọc dữ liệu.

### 3.1. VFS không phải một filesystem lưu dữ liệu

VFS không tự định dạng phân vùng và không quy định một layout dữ liệu cụ thể trên đĩa. Nó là lớp giao tiếp trong kernel. ext4, XFS, Btrfs, NFS, procfs và tmpfs là những filesystem hoặc filesystem driver cụ thể có thể được VFS sử dụng.

### 3.2. Các đối tượng VFS quan trọng

Linux VFS dùng một số cấu trúc dữ liệu trung tâm:

- **Superblock**: đại diện cho một filesystem đã được gắn hoặc một instance filesystem; chứa thông tin và thao tác ở cấp filesystem.
- **Inode**: đại diện cho một đối tượng filesystem như tệp hoặc thư mục; chứa metadata và các thao tác liên quan. Inode trên đĩa và đối tượng inode trong RAM có liên hệ nhưng không phải cùng một thứ.
- **Dentry (directory entry)**: biểu diễn một thành phần tên trong quá trình tra cứu đường dẫn, liên kết tên với inode hoặc trạng thái chưa tồn tại. Dentry cache giúp tăng tốc path lookup.
- **File object (`struct file`)**: đại diện cho một lần mở tệp trong kernel, giữ trạng thái như vị trí đọc/ghi, cờ mở và các thao tác file.
- **Mount object**: liên kết một cây filesystem hoặc một phần của cây đó vào một vị trí trong mount namespace.

Các đối tượng này giúp kernel thống nhất cách xử lý đường dẫn và file descriptor dù dữ liệu nằm trên filesystem khác nhau.

### 3.3. Inode, dentry và file descriptor khác nhau

Ba khái niệm dễ bị nhầm:

1. Inode mô tả đối tượng filesystem và metadata của nó.
2. Dentry gắn một tên trong thư mục với inode trong quá trình tra cứu.
3. File object biểu diễn trạng thái của một lần mở tệp.

File descriptor là số nguyên trong bảng descriptor của tiến trình, tham chiếu đến file object trong kernel. Hai descriptor được tạo qua `dup()` có thể cùng tham chiếu một open file description và chia sẻ vị trí file offset. Hai lần `open()` riêng thường tạo trạng thái mở riêng dù cùng trỏ đến inode.

## 4. Đường đi của một thao tác mở tệp

Khi ứng dụng gọi:

~~~c
int fd = open("/data/report.txt", O_RDONLY);
~~~

Kernel thường thực hiện các bước khái quát:

1. Phân giải đường dẫn từ thư mục gốc hoặc thư mục làm việc hiện tại.
2. Đi qua các thành phần tên và kiểm tra mount point nếu gặp.
3. Tra cứu dentry cache hoặc yêu cầu filesystem tìm metadata.
4. Kiểm tra quyền truy cập và các quy tắc bảo mật liên quan.
5. Tạo file object cho lần mở và trả về file descriptor cho tiến trình.

Khi ứng dụng gọi `read(fd, ...)`, kernel dùng file object để tìm thao tác đọc phù hợp. Filesystem có thể lấy dữ liệu từ page cache hoặc yêu cầu thiết bị/network backend cung cấp dữ liệu.

~~~mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant Sys as System call
    participant VFS as VFS
    participant FS as Filesystem driver
    participant Dev as Thiết bị/backend
    App->>Sys: open("/data/report.txt")
    Sys->>VFS: Phân giải đường dẫn
    VFS->>FS: Tra cứu dentry/inode
    FS-->>VFS: Metadata và thao tác file
    VFS-->>Sys: File object
    Sys-->>App: File descriptor
    App->>Sys: read(fd)
    Sys->>VFS: Đọc qua file object
    VFS->>FS: Gọi thao tác đọc
    FS->>Dev: Lấy block nếu cache miss
    Dev-->>FS: Dữ liệu
    FS-->>VFS: Byte đã đọc
    VFS-->>App: Kết quả read()
~~~

Đây là mô hình khái quát. Đường đi cụ thể thay đổi theo cache, filesystem, direct I/O, network filesystem và các cơ chế kernel khác.

## 5. Mount một filesystem

Lệnh `mount` ở user space thường gọi system call tương ứng để yêu cầu kernel tạo mount. Trước khi mount, kernel cần nhận diện filesystem, thiết bị hoặc nguồn dữ liệu, và các tùy chọn.

Ví dụ:

~~~bash
mount -t ext4 /dev/sdb1 /data
~~~

- `-t ext4` chỉ rõ filesystem type.
- `/dev/sdb1` là thiết bị nguồn.
- `/data` là mount point.

Nếu kernel hỗ trợ tự nhận diện filesystem, có thể không cần chỉ rõ `-t`, nhưng khai báo rõ giúp cấu hình dễ kiểm tra hơn.

### 5.1. Mount theo UUID

Tên thiết bị như `/dev/sdb1` có thể thay đổi theo thứ tự phát hiện thiết bị. UUID của filesystem thường ổn định hơn:

~~~bash
blkid
mount UUID=1111-2222 /data
~~~

UUID trong ví dụ chỉ là giá trị minh họa. Cần dùng UUID thực tế của filesystem.

### 5.2. Cấu hình tự động qua /etc/fstab

`/etc/fstab` mô tả các filesystem và cách hệ thống mount chúng, thường trong quá trình boot hoặc khi quản trị viên yêu cầu.

Ví dụ:

~~~fstab
UUID=1111-2222  /data  ext4  defaults,noatime  0  2
~~~

Các trường thường gồm nguồn, mount point, filesystem type, mount options, dump flag và fsck pass number. Ý nghĩa chi tiết phụ thuộc công cụ và filesystem.

Trên hệ thống dùng systemd, các entry trong fstab có thể được chuyển thành mount unit; các tùy chọn như `nofail` hoặc `x-systemd.automount` thay đổi cách boot hoặc kích hoạt mount. Cần hiểu tác động của chúng trước khi áp dụng cho filesystem chứa dữ liệu quan trọng.

## 6. Mount options

Mount options điều chỉnh cách filesystem được sử dụng. Có tùy chọn áp dụng ở mức VFS, có tùy chọn riêng của filesystem hoặc driver.

| Tùy chọn | Ý nghĩa khái quát |
|---|---|
| `ro` | Mount chỉ đọc |
| `rw` | Cho phép đọc/ghi |
| `nosuid` | Không áp dụng hiệu lực set-user-ID/set-group-ID từ tệp trên mount đó |
| `nodev` | Không diễn giải device node trên mount đó như thiết bị |
| `noexec` | Không cho thực thi trực tiếp chương trình từ filesystem đó theo quy tắc mount |
| `noatime` | Không cập nhật access time khi đọc theo chính sách này |
| `relatime` | Cập nhật access time theo điều kiện giảm số lần ghi metadata |
| `sync` | Yêu cầu ghi đồng bộ theo ngữ nghĩa của filesystem/mount |
| `async` | Cho phép ghi bất đồng bộ theo mặc định của filesystem |

Không phải mọi tùy chọn đều có cùng ý nghĩa hoặc hỗ trợ trên mọi filesystem. Một số tùy chọn như `uid=`, `gid=`, `credentials=` chỉ phù hợp với một số filesystem hoặc network mount.

### 6.1. Tùy chọn bảo mật

Các tùy chọn `nosuid`, `nodev` và `noexec` thường hữu ích cho mount chứa dữ liệu người dùng hoặc nội dung không đáng tin cậy.

Ví dụ:

~~~bash
mount -o nosuid,nodev,noexec /dev/sdc1 /srv/uploads
~~~

Những tùy chọn này giảm một số cách khai thác, nhưng không thay thế quyền Unix, ACL, SELinux/AppArmor, sandbox hoặc kiểm soát quyền của tiến trình. `noexec` cũng không ngăn một interpreter đọc và diễn giải tệp script như dữ liệu nếu tiến trình có quyền đọc.

### 6.2. Remount

Có thể thay đổi một số tùy chọn bằng thao tác remount:

~~~bash
mount -o remount,ro /data
~~~

Khả năng remount và tập tùy chọn thay đổi được phụ thuộc filesystem và trạng thái mount. Trước khi chuyển sang read-only, cần kiểm tra ứng dụng ghi dữ liệu và xử lý các file đang mở.

## 7. Bind mount

**Bind mount** gắn một thư mục hoặc cây thư mục đã tồn tại vào một vị trí khác trong mount namespace. Nó không tạo filesystem mới và không sao chép dữ liệu.

~~~bash
mount --bind /srv/app/config /etc/myapp
~~~

Sau thao tác này, hai đường dẫn cùng truy cập một cây dữ liệu. Thay đổi qua đường dẫn này có thể nhìn thấy qua đường dẫn kia, tùy quyền và trạng thái mount.

### 7.1. Bind mount và symbolic link

| Bind mount | Symbolic link |
|---|---|
| Là quan hệ trong mount tree của kernel | Là một tệp chứa đường dẫn đích |
| Path lookup đi vào cây được gắn | Path lookup đọc và theo đuổi nội dung symlink |
| Có thể giới hạn trong mount namespace | Là đối tượng filesystem có thể được chia sẻ |
| Có thể áp dụng mount flags cho mount | Không có mount flags riêng |
| Không cần đổi đường dẫn ứng dụng nhìn thấy | Ứng dụng vẫn có thể thấy thành phần symlink trong đường dẫn |

### 7.2. Recursive bind mount

`--bind` gắn cây thư mục được chỉ định; `--rbind` hoặc `-R` kết hợp `--bind` có thể bao gồm cả các mount con bên dưới cây nguồn.

Điều này quan trọng khi một thư mục nguồn có mount lồng nhau. Nếu chỉ bind mount không đệ quy, các mount con có thể không xuất hiện như mong đợi ở vị trí đích.

### 7.3. Bind mount không tự tạo bản sao độc lập

Hai vị trí bind mount thường cùng nhìn thấy dữ liệu underlying. Nếu mục tiêu là snapshot hoặc bản sao độc lập, cần dùng cơ chế snapshot, copy hoặc clone của filesystem/storage phù hợp.

## 8. Overlay filesystem

Overlay filesystem kết hợp nhiều cây thư mục thành một góc nhìn hợp nhất. Nó thường được dùng trong container image và writable layer.

Một cấu hình điển hình:

- **Lower layer**: các lớp chỉ đọc, chứa nội dung image cơ sở.
- **Upper layer**: lớp có thể ghi, chứa thay đổi của container.
- **Work directory**: thư mục làm việc nội bộ của overlayfs, thường phải nằm trên cùng filesystem với upperdir.
- **Merged directory**: mount point hiển thị cây hợp nhất cho ứng dụng.

~~~mermaid
flowchart TD
    A["Ứng dụng nhìn thấy merged"] --> B["OverlayFS"]
    B --> C["Upper layer: thay đổi có thể ghi"]
    B --> D["Lower layers: image chỉ đọc"]
    C --> E["Filesystem lưu trữ"]
    D --> E
~~~

### 8.1. Copy-up

Khi ứng dụng sửa một tệp chỉ có trong lower layer, OverlayFS có thể sao chép tệp đó lên upper layer rồi áp dụng thay đổi tại upper. Cơ chế này gọi là **copy-up**.

Sau copy-up, ứng dụng nhìn thấy phiên bản trong upper. Dữ liệu gốc ở lower vẫn không đổi.

### 8.2. Whiteout

Khi ứng dụng xóa một tệp tồn tại ở lower layer, overlay cần ghi nhận rằng tệp đó phải bị ẩn trong merged view. Nó dùng một đối tượng đặc biệt gọi là **whiteout** để che tệp ở lower.

Vì vậy, xóa tệp trong container không nhất thiết xóa dữ liệu khỏi image layer gốc.

### 8.3. Đánh đổi của overlay

- Tiết kiệm dung lượng khi nhiều container chia sẻ các layer chỉ đọc.
- Tạo môi trường writable riêng cho mỗi container.
- Copy-up có thể làm thao tác ghi lần đầu tốn chi phí.
- Hiệu năng phụ thuộc filesystem backing và workload.
- Xóa/đổi tên, hard link, xattr và metadata có một số quy tắc riêng của overlay.

Không nên xem merged view như một filesystem độc lập không có nguồn gốc layer. Khi chẩn đoán dung lượng, cần phân biệt image layers, writable layer và volume mount.

## 9. Pseudo filesystem

Một số filesystem không lưu dữ liệu người dùng theo cách filesystem đĩa thông thường. Chúng cung cấp giao diện cho thông tin kernel, thiết bị hoặc bộ nhớ tạm.

| Filesystem | Mount point thường gặp | Vai trò |
|---|---|---|
| procfs | `/proc` | Thông tin tiến trình và một số trạng thái kernel |
| sysfs | `/sys` | Mô hình thiết bị, driver và đối tượng kernel |
| devtmpfs | `/dev` | Device node được kernel quản lý |
| tmpfs | `/run`, `/dev/shm` và mount tạm | Lưu dữ liệu tạm trong bộ nhớ, có thể dùng swap |
| cgroup2 | `/sys/fs/cgroup` | Giao diện quản lý và quan sát tài nguyên nhóm tiến trình |

### 9.1. procfs

`/proc` hiển thị thông tin về tiến trình và kernel qua các đường dẫn như `/proc/<pid>/status`, `/proc/meminfo` hoặc `/proc/cpuinfo`.

Nội dung thường được tạo động khi đọc. Không nên hiểu các tệp này là bản sao cố định trên ổ đĩa.

### 9.2. sysfs

`/sys` biểu diễn các đối tượng thiết bị, bus, driver và thuộc tính kernel. Một số tệp cho phép ghi để yêu cầu thay đổi cấu hình thiết bị hoặc kernel; vì vậy cần tuân thủ tài liệu và quyền truy cập.

### 9.3. devtmpfs

`/dev` chứa device node để tiến trình truy cập thiết bị theo cơ chế file interface. Device node không chứa dữ liệu thiết bị; nó là điểm truy cập được kernel và driver diễn giải.

### 9.4. tmpfs

tmpfs lưu nội dung trong bộ nhớ ảo của kernel và có thể bị swap ra thiết bị khi hệ thống cho phép. Nó có thể bị giới hạn kích thước và inode. Dữ liệu thường mất khi unmount hoặc reboot.

tmpfs khác ramfs: tmpfs hỗ trợ giới hạn kích thước và có thể swap, còn ramfs không có cùng cơ chế giới hạn/swap thông thường.

## 10. Filesystem cục bộ

Filesystem cục bộ thường quản lý block trên thiết bị hoặc volume mà kernel truy cập như block device.

Một số ví dụ:

| Filesystem | Đặc điểm khái quát |
|---|---|
| ext4 | Phổ biến trên Linux, journaling, cân bằng giữa hiệu năng và tính đơn giản |
| XFS | Phù hợp nhiều workload lớn và song song; hỗ trợ filesystem dung lượng lớn |
| Btrfs | Copy-on-write, checksum, snapshot và subvolume |
| FAT/exFAT | Tương thích rộng với thiết bị di động và hệ thống khác, metadata/permission khác Unix filesystem |
| NTFS | Filesystem chính của Windows, hỗ trợ ACL và metadata phong phú |

Mỗi filesystem có đặc tính về journaling, copy-on-write, checksum, snapshot, quota, case sensitivity, giới hạn kích thước và công cụ phục hồi riêng.

### 10.1. Không phải filesystem nào cũng hỗ trợ cùng tính năng

VFS cung cấp giao diện chung nhưng không làm mọi filesystem có cùng khả năng. Ví dụ:

- Snapshot có thể có ở Btrfs hoặc tầng volume nhưng không có cùng cách dùng trên mọi filesystem.
- ACL, xattr, case sensitivity và quota có thể khác nhau.
- Một filesystem có thể hỗ trợ hard link; một filesystem hoặc giao thức khác có giới hạn riêng.
- Tính bền vững sau `fsync()` còn phụ thuộc filesystem, driver, thiết bị và backend.

Ứng dụng cần kiểm tra capability thay vì giả định mọi mount đều hỗ trợ mọi thao tác.

## 11. Network filesystem

Network filesystem cho phép tiến trình truy cập dữ liệu ở máy khác qua giao thức mạng. VFS vẫn cung cấp giao diện đường dẫn quen thuộc, nhưng filesystem driver phải gửi request đến server hoặc storage cluster.

### 11.1. NFS

Network File System (NFS) thường được dùng để chia sẻ thư mục giữa các máy Unix/Linux. Client mount export từ server và truy cập qua đường dẫn cục bộ.

Đặc điểm cần lưu ý:

- Độ trễ phụ thuộc mạng và server.
- Client có thể cache dữ liệu và metadata.
- Locking và cache consistency phụ thuộc phiên bản, cấu hình và ứng dụng.
- Mất kết nối có thể làm syscall bị chậm hoặc lỗi tùy mount options và trạng thái.

### 11.2. SMB/CIFS

SMB thường được dùng để chia sẻ tệp trong môi trường Windows và mạng hỗn hợp. Linux có thể mount share qua CIFS client để truy cập bằng đường dẫn thông thường.

Quyền truy cập, identity mapping, credential, locking và cache semantics cần được cấu hình phù hợp giữa client và server.

### 11.3. Network filesystem không giống local disk

Một lời gọi `read()` trên network filesystem có thể phải chờ mạng, server, cache hoặc lock. Một số lỗi chỉ xuất hiện khi mất kết nối hoặc server failover.

Không nên suy luận rằng thao tác file có latency thấp hay tính nhất quán giống hệt local filesystem chỉ vì ứng dụng dùng cùng API POSIX.

## 12. FUSE và filesystem ở user space

**FUSE (Filesystem in Userspace)** cho phép triển khai filesystem logic trong tiến trình user space thông qua giao diện kernel FUSE.

~~~mermaid
flowchart TD
    A["Ứng dụng: open/read/write"] --> B["VFS"]
    B --> C["Kernel FUSE"]
    C --> D["Tiến trình filesystem user space"]
    D --> E["Backend: local, network, object storage..."]
    E --> D
    D --> C
    C --> B
~~~

FUSE giúp phát triển filesystem mà không cần viết toàn bộ filesystem driver trong kernel. Ví dụ, một filesystem user space có thể ánh xạ dữ liệu từ nguồn từ xa hoặc định dạng riêng vào cây thư mục.

Đánh đổi:

- Có chuyển tiếp giữa kernel và user space, tạo overhead.
- Tiến trình FUSE bị dừng hoặc lỗi có thể làm thao tác file bị treo hoặc thất bại.
- Quyền truy cập và danh tính người dùng cần được kiểm tra ở cả lớp kernel và daemon.
- Semantics của cache, locking và lỗi backend phụ thuộc implementation.

FUSE không có nghĩa mọi dữ liệu được lưu trong RAM; backend có thể là ổ đĩa, mạng hoặc dịch vụ khác.

## 13. Mount namespace

**Mount namespace** cho phép một nhóm tiến trình có góc nhìn riêng về mount tree. Hai tiến trình có thể dùng cùng một đường dẫn như `/data` nhưng nhìn thấy filesystem khác nhau nếu chúng ở mount namespace khác nhau.

Ví dụ:

~~~text
Host namespace:
    /data -> /dev/sdb1

Container namespace:
    /data -> volume của container
~~~

Mount namespace là một thành phần quan trọng của container. Runtime có thể tạo namespace mới, mount root filesystem riêng, bind mount các thư mục cần thiết và ẩn những mount không nên xuất hiện trong container.

### 13.1. Namespace không tự sao chép dữ liệu

Tạo mount namespace mới tạo góc nhìn mount riêng; nó không tự sao chép toàn bộ dữ liệu filesystem. Mount có thể được chia sẻ hoặc lan truyền giữa namespace tùy propagation type.

### 13.2. Quan sát mount namespace

Các lệnh:

~~~bash
findmnt
cat /proc/self/mountinfo
lsns -t mnt
~~~

- `findmnt` hiển thị mount tree theo dạng dễ đọc.
- `/proc/self/mountinfo` mô tả mount trong namespace của tiến trình hiện tại.
- `lsns -t mnt` liệt kê mount namespace mà người dùng có quyền quan sát.

`/proc/mounts` cũng hiển thị thông tin mount nhưng `mountinfo` có thêm quan hệ parent, mount ID và thông tin propagation.

## 14. Mount propagation

Mount propagation quy định sự kiện mount/unmount có lan từ mount này sang mount khác hoặc giữa các namespace không.

Linux có các kiểu chính:

- **shared**: sự kiện mount có thể lan truyền giữa các mount cùng shared peer group.
- **private**: không lan truyền mount event theo hướng chia sẻ.
- **slave**: nhận sự kiện từ master nhưng không truyền ngược lại master.
- **unbindable**: không cho bind mount cây đó.

~~~mermaid
flowchart TD
    A["Mount namespace host"]
    B["Mount namespace container"]
    A -->|"shared propagation"| B
    C["Private mount"]
    D["Slave mount"]
    A -->|"master event"| D
    D -. "không truyền ngược" .-> A
~~~

### 14.1. Vì sao propagation quan trọng?

Giả sử host mount một volume mới dưới `/mnt/shared`. Nếu mount tương ứng nằm trong shared propagation group, namespace container có thể nhìn thấy mount mới. Nếu mount private, sự kiện đó không tự lan sang namespace khác.

Propagation ảnh hưởng cách runtime container, systemd và công cụ quản lý volume tổ chức mount tree. Cấu hình sai có thể làm mount ngoài ý muốn lọt vào container hoặc mount cần thiết không xuất hiện.

### 14.2. Kiểm tra propagation

`findmnt -o TARGET,PROPAGATION` hoặc đọc `/proc/self/mountinfo` giúp xem propagation state. Cần kiểm tra cả namespace nguồn và đích khi điều tra mount event không lan như mong đợi.

## 15. Phối hợp nhiều filesystem trong một máy

Một máy chủ có thể kết hợp filesystem theo mục đích:

~~~text
/
├── /                 ext4: hệ điều hành
├── /var/lib/app      XFS: dữ liệu ứng dụng
├── /home             NFS: thư mục người dùng dùng chung
├── /run              tmpfs: trạng thái runtime
├── /proc             procfs: thông tin tiến trình
├── /sys              sysfs: thiết bị và kernel
├── /dev              devtmpfs: device node
└── /mnt/archive      NFS hoặc filesystem lưu trữ dài hạn
~~~

VFS cho phép ứng dụng dùng đường dẫn thống nhất. Tuy nhiên, mỗi mount vẫn có giới hạn, độ trễ, quyền, cache và semantics riêng.

### 15.1. Thiết kế mount theo mục đích

Khi phân chia filesystem:

- Tách dữ liệu ứng dụng có tốc độ tăng trưởng lớn khỏi root filesystem để tránh làm đầy hệ điều hành.
- Dùng filesystem tạm cho dữ liệu có thể tái tạo và không cần tồn tại sau reboot.
- Dùng network filesystem khi cần chia sẻ dữ liệu giữa máy, nhưng đánh giá latency và failure mode.
- Dùng mount chỉ đọc cho dữ liệu bất biến hoặc image layer.
- Dùng mount flags bảo mật phù hợp cho thư mục upload và dữ liệu không đáng tin cậy.
- Theo dõi quota, inode và dung lượng ở từng mount riêng.

Không nên tách mount chỉ vì muốn có nhiều phân vùng. Mỗi filesystem bổ sung tạo thêm yêu cầu về capacity planning, backup, giám sát và xử lý sự cố.

### 15.2. Ví dụ: máy chủ web

Một máy chủ web có thể dùng:

- Root filesystem cho OS và package.
- `/var/lib/web` cho nội dung ứng dụng.
- `/var/log` cho log, có quota hoặc chính sách rotation.
- `/srv/uploads` cho tệp người dùng, mount `nosuid,nodev,noexec` nếu phù hợp.
- `/run` cho socket và trạng thái tạm.
- NFS mount cho thư viện nội dung chia sẻ giữa nhiều web node.

Khi `/srv/uploads` đầy, root filesystem vẫn có thể còn dung lượng. Ngược lại, nếu `/var/log` nằm chung filesystem với `/`, log tăng nhanh có thể làm hệ điều hành không ghi được metadata hoặc cập nhật package.

## 16. Phối hợp filesystem trong container

Container runtime thường kết hợp nhiều cơ chế mount:

1. Overlay filesystem cho root filesystem của container.
2. Bind mount cho thư mục cấu hình hoặc source code.
3. tmpfs cho thư mục tạm hoặc dữ liệu nhạy cảm cần ở RAM.
4. Volume mount cho dữ liệu cần tồn tại ngoài vòng đời container.
5. Pseudo filesystem như `/proc`, `/sys` và `/dev` với phạm vi được giới hạn.

~~~mermaid
flowchart TD
    A["Container process"] --> B["Mount namespace riêng"]
    B --> C["Overlay root filesystem"]
    B --> D["Bind mount: config"]
    B --> E["Volume: persistent data"]
    B --> F["tmpfs: temporary data"]
    B --> G["procfs / sysfs / devtmpfs"]
    C --> H["Kernel host và VFS"]
    D --> H
    E --> H
    F --> H
    G --> H
~~~

Container không có kernel filesystem độc lập. Các mount được tạo trong namespace riêng nhưng cuối cùng vẫn đi qua kernel host.

### 16.1. Volume và writable layer

Tệp ghi vào writable layer của overlay thường gắn với vòng đời container. Khi container bị xóa, lớp ghi có thể bị xóa theo. Volume được mount riêng có vòng đời độc lập hơn và thường dùng cho dữ liệu cần giữ lại.

Đường dẫn bên trong container không đủ để xác định dữ liệu đang nằm ở đâu. Cần xem mount table và cấu hình runtime để phân biệt overlay, bind mount, volume và tmpfs.

## 17. Khác biệt khi thao tác qua ranh giới filesystem

VFS thống nhất syscall nhưng không xóa các ranh giới giữa filesystem.

### 17.1. rename và EXDEV

`rename()` thường có tính nguyên tử khi đổi tên trong cùng filesystem theo các điều kiện của filesystem. Nếu nguồn và đích nằm trên hai filesystem khác nhau, thao tác có thể thất bại với lỗi `EXDEV` (cross-device link).

Ứng dụng cần xử lý bằng cách copy dữ liệu sang đích rồi xóa nguồn sau khi xác minh. Copy rồi delete không tương đương rename nguyên tử; tiến trình khác có thể quan sát trạng thái trung gian.

### 17.2. Hard link không đi qua filesystem

Hard link tạo thêm một tên tham chiếu đến cùng inode. Vì inode thuộc một filesystem, hard link thông thường không thể nối hai filesystem khác nhau. Symlink có thể trỏ qua filesystem khác vì nó lưu đường dẫn.

### 17.3. inode number không duy nhất toàn hệ thống

Giá trị inode chỉ có ý nghĩa trong phạm vi filesystem/device tương ứng. Khi so sánh file identity, thường cần kết hợp `st_dev` và `st_ino`; chỉ so inode number có thể nhầm hai tệp ở hai filesystem khác nhau.

### 17.4. Copy metadata

Khi copy giữa filesystem, không phải mọi thuộc tính đều được giữ nguyên:

- Owner/group có thể thay đổi theo quyền và mapping.
- ACL và extended attributes có thể không được filesystem đích hỗ trợ giống nhau.
- Timestamp, sparse layout, hard link và file capabilities có thể cần tùy chọn riêng.
- Permission semantics có thể khác trên filesystem không hỗ trợ Unix mode đầy đủ.

Với dữ liệu cần bảo toàn metadata, chọn công cụ và tùy chọn phù hợp, rồi kiểm tra kết quả trên filesystem đích.

## 18. Unmount và filesystem đang bận

Unmount gỡ một mount khỏi mount tree hiện tại:

~~~bash
umount /data
~~~

Unmount có thể thất bại với thông báo filesystem đang bận nếu còn tiến trình dùng thư mục làm current working directory, còn file descriptor mở, hoặc có mount con.

Điều tra:

~~~bash
findmnt -R /data
fuser -vm /data
lsof +D /data
~~~

- `findmnt -R` hiển thị mount lồng bên dưới.
- `fuser` giúp xác định tiến trình đang sử dụng mount.
- `lsof` có thể liệt kê file đang mở; quét thư mục lớn có thể tốn thời gian.

### 18.1. Lazy unmount

`umount -l` tách mount khỏi namespace ngay, nhưng các tham chiếu đang sử dụng có thể tiếp tục tồn tại cho đến khi được giải phóng. Đây không phải cách làm cho dữ liệu đang bận tự đóng hoặc tự đồng bộ.

### 18.2. Force unmount

`umount -f` chỉ phù hợp với một số filesystem, đặc biệt một số network filesystem. Ép unmount có thể làm ứng dụng nhận lỗi I/O. Không dùng như bước dọn dẹp mặc định khi chưa hiểu tác động.

### 18.3. Thứ tự unmount

Nếu có mount lồng nhau, thường phải unmount mount con trước rồi mới đến mount cha. Một mount namespace khác vẫn có thể giữ mount sống sau khi namespace hiện tại unmount.

## 19. Consistency, cache và độ tin cậy

Filesystem khác nhau có thể cung cấp semantics khác nhau về cache, locking, durability và lỗi.

### 19.1. Page cache

VFS và filesystem thường phối hợp với page cache để giữ dữ liệu tệp trong RAM. Nhiều lần đọc có thể được phục vụ từ cache; ghi có thể được buffer trước khi writeback.

Với network filesystem, còn có thể có cache ở client và server. Cache giúp hiệu năng nhưng cần quy tắc invalidation và consistency để các client nhìn thấy thay đổi đúng thời điểm.

### 19.2. fsync và durability

`write()` thành công không nhất thiết có nghĩa dữ liệu đã bền vững trên thiết bị. `fsync()` yêu cầu đồng bộ dữ liệu và metadata cần thiết của file theo semantics filesystem; `fdatasync()` tập trung vào dữ liệu và metadata cần cho việc truy xuất dữ liệu.

Tuy nhiên, bảo đảm cuối cùng còn phụ thuộc filesystem, driver, thiết bị, controller cache và backend. Network filesystem có thể có semantics riêng. Ứng dụng cần hiểu hợp đồng của storage stack mà nó dùng.

### 19.3. Locking

Locking trên local filesystem và network filesystem có thể khác nhau về phạm vi, độ bền và xử lý khi client mất kết nối. Không nên giả định một lock trong ứng dụng tự động bảo vệ dữ liệu trước mọi client khác hoặc mọi lỗi mạng.

## 20. Kiểm tra và quan sát mount

Các lệnh hữu ích:

~~~bash
findmnt
findmnt -T /var/lib/app
findmnt -o TARGET,SOURCE,FSTYPE,OPTIONS,PROPAGATION
mount
df -hT
lsblk -f
cat /proc/self/mountinfo
~~~

Mỗi lệnh trả lời một câu hỏi:

| Lệnh | Câu hỏi |
|---|---|
| `findmnt` | Mount tree hiện tại gồm những gì? |
| `findmnt -T path` | Đường dẫn này thuộc mount nào? |
| `mount` | Các mount đang hiển thị có nguồn và tùy chọn gì? |
| `df -hT` | Dung lượng và filesystem type của từng mount? |
| `lsblk -f` | Thiết bị block, partition và filesystem liên hệ ra sao? |
| `/proc/self/mountinfo` | Kernel mô tả mount ID, parent và propagation thế nào? |

Khi một đường dẫn không truy cập được, cần kiểm tra mount namespace của chính tiến trình gặp lỗi. Chạy `findmnt` trong shell host không đảm bảo phản ánh mount tree của container hoặc service ở namespace khác.

## 21. Quy trình chẩn đoán sự cố mount

Một trình tự điều tra:

1. Ghi nhận đường dẫn và tiến trình gặp lỗi.
2. Xác định mount namespace của tiến trình.
3. Dùng `findmnt -T <path>` trong đúng namespace để xác định mount.
4. Kiểm tra source, filesystem type, mount options và propagation.
5. Kiểm tra mount point có bị mount khác che khuất hay không.
6. Kiểm tra dung lượng block, inode, quota và trạng thái thiết bị.
7. Nếu là network filesystem, kiểm tra DNS, route, kết nối server, latency và trạng thái backend.
8. Nếu là FUSE, kiểm tra daemon user space và log của nó.
9. Nếu unmount thất bại, tìm tiến trình, file descriptor và mount con đang giữ mount.
10. Chỉ thay đổi mount hoặc restart service sau khi hiểu ảnh hưởng đến dữ liệu đang mở.

### 21.1. Ví dụ: thư mục trống bất ngờ

Nếu `/data` đột nhiên trống:

- Kiểm tra `findmnt -T /data` xem filesystem có còn được mount không.
- Kiểm tra mount point có bị mount khác che lên không.
- Xác định namespace đang quan sát.
- Nếu mount bị mất, nội dung cũ có thể vẫn nằm trên filesystem gốc bên dưới mount point.
- Tránh ghi dữ liệu mới vào mount point trước khi xác định filesystem đúng, vì có thể ghi vào filesystem gốc và làm phức tạp việc khôi phục.

## 22. Những lỗi hiểu nhầm thường gặp

| Nhầm lẫn hoặc thao tác sai | Hệ quả | Cách hiểu đúng |
|---|---|---|
| Nghĩ mount là copy dữ liệu | Không hiểu vì sao thư mục cũ bị che | Mount gắn filesystem vào mount tree |
| Nghĩ VFS là filesystem trên đĩa | Nhầm lớp giao diện với định dạng lưu trữ | VFS là abstraction trong kernel |
| Nhầm dentry, inode và file descriptor | Sai khi phân tích cache và trạng thái mở | Mỗi đối tượng có vai trò khác nhau |
| Nghĩ mọi namespace nhìn cùng mount tree | Container có thể không thấy mount của host | Kiểm tra mount namespace và propagation |
| Nghĩ bind mount tạo bản sao | Sửa một đường dẫn có thể ảnh hưởng đường dẫn kia | Bind mount cùng cây dữ liệu |
| Nghĩ xóa file trong overlay xóa layer gốc | Có thể hiểu sai vòng đời image | Overlay dùng whiteout và upper layer |
| Nghĩ tmpfs là RAM không giới hạn | Có thể gây áp lực bộ nhớ hoặc cạn inode | Theo dõi size, inode và memory pressure |
| Nghĩ network filesystem có semantics như local disk | Bỏ qua latency, cache và lỗi mạng | Kiểm tra giao thức và failure mode |
| Dùng lazy unmount để xử lý mọi lỗi busy | Tham chiếu cũ vẫn còn và ứng dụng có thể tiếp tục dùng | Tìm tiến trình và mount con trước |
| Nghĩ rename luôn nguyên tử qua mọi mount | Nhận lỗi EXDEV hoặc để lộ trạng thái copy trung gian | Atomic rename thường chỉ trong cùng filesystem |

## 23. Thiết kế và vận hành mount an toàn

Khi thiết kế cây mount:

- Chọn filesystem theo workload và tính năng cần dùng.
- Đặt mount point rõ ràng, tránh mount che dữ liệu ngoài ý muốn.
- Dùng UUID hoặc định danh ổn định thay cho tên thiết bị dễ thay đổi khi phù hợp.
- Chọn mount options theo yêu cầu bảo mật và hiệu năng.
- Xác định mount nào bắt buộc cho boot và mount nào có thể kích hoạt trễ.
- Dùng namespace và propagation có chủ đích trong container.
- Theo dõi dung lượng, inode, latency và tình trạng backend riêng cho từng mount.
- Kiểm thử restart, mất mạng, unmount và restore trong môi trường kiểm soát.
- Có quy trình backup và phục hồi phù hợp với từng filesystem.

Với network filesystem, cần xác định ứng dụng sẽ phản ứng thế nào khi server mất kết nối. Với tmpfs, cần tính giới hạn bộ nhớ. Với overlayfs, cần theo dõi dung lượng upper layer. Với FUSE, cần giám sát tiến trình daemon và backend.

## 24. Tự kiểm tra

1. Mount point là gì và nội dung cũ của thư mục mount point được xử lý thế nào?
2. VFS giúp ứng dụng làm việc với nhiều filesystem ra sao?
3. Superblock, inode, dentry và file object khác nhau như thế nào?
4. File descriptor liên hệ với file object ra sao?
5. Bind mount khác symbolic link như thế nào?
6. OverlayFS dùng lower layer, upper layer và whiteout để làm gì?
7. procfs, sysfs, devtmpfs và tmpfs cung cấp những loại dữ liệu nào?
8. Vì sao network filesystem có thể có semantics khác local filesystem?
9. FUSE cho phép triển khai filesystem ở đâu?
10. Mount namespace thay đổi góc nhìn của tiến trình như thế nào?
11. shared, private và slave propagation khác nhau ra sao?
12. Vì sao rename giữa hai filesystem có thể trả về EXDEV?
13. Tại sao hard link không thể đi qua filesystem thông thường?
14. Vì sao unmount có thể báo busy?
15. Cần kiểm tra gì khi một container không nhìn thấy mount của host?

**Gợi ý trả lời:** Mount point là vị trí gắn filesystem và nội dung cũ bị che cho đến khi unmount; VFS cung cấp giao diện chung; superblock đại diện filesystem, inode mô tả đối tượng, dentry gắn tên với inode, file object lưu trạng thái lần mở; descriptor là chỉ số tham chiếu file object; bind mount gắn cây thư mục còn symlink là tệp chứa đường dẫn; OverlayFS hợp nhất các lớp và whiteout che tệp lower đã xóa; procfs/sysfs/devtmpfs/tmpfs lần lượt cung cấp thông tin tiến trình/kernel, đối tượng thiết bị, device node và dữ liệu tạm; network filesystem phụ thuộc mạng/server/cache; FUSE chạy logic filesystem trong user space; mount namespace có cây mount riêng; shared lan truyền trong peer group, private không lan, slave nhận từ master nhưng không truyền ngược; rename xuyên filesystem có thể trả EXDEV; hard link tham chiếu inode trong một filesystem; mount busy do tiến trình hoặc mount con còn tham chiếu; cần kiểm tra namespace và propagation.

## 25. Kết luận

Mount tổ chức nhiều filesystem thành một cây đường dẫn thống nhất, còn VFS cung cấp giao diện kernel chung để ứng dụng truy cập tệp mà không cần biết mọi chi tiết của filesystem bên dưới. Superblock, inode, dentry, file object và mount object phối hợp để phân giải đường dẫn và quản lý trạng thái mở. Bind mount, OverlayFS, pseudo filesystem, network filesystem và FUSE mở rộng cách hệ điều hành kết hợp dữ liệu cục bộ, dữ liệu tạm, thiết bị và dịch vụ từ xa. Mount namespace cùng propagation quyết định tiến trình nào nhìn thấy mount nào, đặc biệt trong container. Dù API thống nhất, các filesystem vẫn khác nhau về cache, quyền, durability, locking và thao tác xuyên filesystem; vận hành an toàn cần kiểm tra mount tree trong đúng namespace và hiểu đặc tính của từng backend.
