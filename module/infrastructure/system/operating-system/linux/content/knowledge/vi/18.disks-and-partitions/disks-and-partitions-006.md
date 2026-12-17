# Mount, umount và kiểm tra thiết bị đang được sử dụng

Mount gắn một filesystem vào cây thư mục của Linux; umount tách một mount khỏi cây đó. Khi lệnh tháo báo `target is busy`, việc cần làm tiếp là xác định ai hoặc thành phần nào còn sử dụng filesystem, rồi giải phóng đúng quan hệ sử dụng.

Bài học dùng Ubuntu để xây dựng quy trình quan sát, mount và umount có kiểm chứng. Phần bắt buộc chỉ đọc trạng thái hiện tại. Phần thay đổi tùy chọn dùng một `tmpfs` nhỏ tại thư mục mới trong máy ảo, không format đĩa hay sửa cấu hình boot.

## 1. Mục tiêu và phạm vi

Sau bài học, bạn có thể:

- Phân biệt nguồn, filesystem, mount point và thiết bị vật lý.
- Dùng `findmnt` để trả lời đúng câu hỏi về mount của một đường dẫn.
- Đọc thông tin block device, mount options và cấu hình `fstab`.
- Dùng `fuser`, `lsof` và cây mount để điều tra lỗi busy.
- Tháo mount bình thường, xác nhận kết quả và phân biệt với lazy/force.
- Nhận biết giới hạn của namespace, automount và các lớp lưu trữ.
- Thực hiện bài thử mount–busy–umount mà không dùng partition dữ liệu thật.

Không thử trên `/`, `/home`, filesystem của database, ổ backup đang hoạt động hoặc tài nguyên người khác đang dùng. Không cần kill tiến trình, sửa quyền rộng hay tháo mọi filesystem để hoàn thành bài.

## 2. Mount là nối filesystem với một đường dẫn

Một sơ đồ đơn giản:

~~~text
Nguồn có filesystem
        │ mount
        ▼
/mnt/data
        │
        └── các file được truy cập qua /mnt/data/...
~~~

Nguồn có thể là một partition, logical volume, filesystem mạng hoặc filesystem ảo. Vì thế, không phải mọi mount đều tương ứng với một đĩa vật lý.

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| Đĩa | `/dev/nvme0n1` | Thiết bị cung cấp block |
| Partition | `/dev/nvme0n1p3` | Một vùng của đĩa |
| Logical volume | Một đường `/dev/mapper/...` | Block device qua lớp quản lý volume |
| Filesystem | ext4, XFS, vfat, tmpfs, NFS | Cách cung cấp không gian tên và dữ liệu |
| Mount point | `/srv/data` | Nơi filesystem được gắn vào cây |
| Mount instance | Một quan hệ gắn cụ thể | Cùng nguồn có thể có nhiều quan hệ gắn |

Không đồng nhất “mount filesystem”, “mở khóa LUKS”, “kích hoạt LV” và “cắm đĩa”. Đó là các bước ở các lớp khác nhau. Umount một filesystem không tự đóng mọi lớp phía dưới.

Cơ chế gắn và che nội dung mount point được giải thích trong [mount(8)](https://man7.org/linux/man-pages/man8/mount.8.html).

### 2.1. Nội dung cũ của mount point bị che

Giả sử `/mnt/data` có một file trên root filesystem. Khi gắn filesystem khác lên `/mnt/data`, file cũ không bị xóa; nó tạm bị che bởi nội dung filesystem vừa gắn.

Sau umount, thư mục và nội dung nền xuất hiện lại. Điều đó có hai hệ quả:

1. Thấy một thư mục tồn tại không chứng minh mount mong muốn đang hoạt động.
2. Nếu mount mong muốn vắng mặt, ứng dụng vẫn có thể ghi vào thư mục nền và làm đầy filesystem khác.

Vì vậy, trước khi copy, backup hoặc xóa dữ liệu theo đường dẫn, cần xác nhận đường dẫn đang nằm trên đúng nguồn.

### 2.2. Mount không tạo filesystem

Mount không phải format. Một block device chưa có filesystem phù hợp không được “sửa” bằng cách tự gọi `mkfs` chỉ vì mount thất bại.

Cũng không thử mount trực tiếp một partition đang là LUKS container hoặc LVM physical volume như thể đó là ext4. Đọc cây lưu trữ và lớp nào thực sự cung cấp filesystem trước.

## 3. Đọc hiện trạng bằng ba góc nhìn

### 3.1. Block device và metadata

~~~bash
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,LABEL,UUID,MOUNTPOINTS
~~~

Chỉ định cột giúp đọc nhất quán hơn output mặc định. Nếu bản công cụ không có một cột, xem `lsblk --help` và ghi giới hạn.

Cây có thể gồm disk, partition, crypt và lvm. Không cộng mọi kích thước trong cây như những dung lượng độc lập; các dòng có thể là nhiều lớp của cùng vùng dữ liệu.

Để đọc metadata một block device đã xác định, mẫu là:

~~~text
sudo blkid /dev/THIET_BI_DA_XAC_DINH
~~~

Không chạy nguyên chỗ giữ chỗ. `blkid` là truy vấn metadata, không phải xác minh tình trạng toàn bộ filesystem. Nếu không đủ quyền hoặc metadata mâu thuẫn, ghi lỗi; không format để làm cho kết quả đơn giản hơn.

### 3.2. Mount đang có trong namespace hiện tại

~~~bash
findmnt -o TARGET,SOURCE,FSTYPE,OPTIONS
~~~

Bốn cột trả lời: gắn ở đâu, từ nguồn nào, loại gì và options gì được công cụ đọc. Những option chỉ có ý nghĩa ở user-space hoặc do helper xử lý có thể không được thể hiện giống nhau trong view kernel và cấu hình tĩnh.

Không lọc bỏ mọi pseudo filesystem nếu câu hỏi đang xét `tmpfs`, `proc` hay một mount ảo. “Không phải đĩa” không có nghĩa “không phải mount”.

### 3.3. Dung lượng filesystem chứa đường dẫn

~~~bash
df -hT /
df -hT /var
~~~

`df` đọc dung lượng của filesystem đang cung cấp đường dẫn. Nó không phải danh sách partition chưa mount hoặc bản đồ mọi người đang dùng thiết bị.

Một root filesystem còn chỗ không bảo đảm volume dữ liệu riêng còn chỗ. Một thư mục có tên “data” cũng không tự có filesystem riêng.

## 4. findmnt: phân biệt --target và --mountpoint

Đây là khác biệt quan trọng khi kiểm chứng umount.

| Truy vấn | Câu hỏi |
|---|---|
| `findmnt --target PATH` | Filesystem nào hiện cung cấp đường dẫn này? |
| `findmnt --mountpoint PATH` | Có mount đúng tại điểm PATH này không? |
| `findmnt --source SOURCE` | Có mount nào tương ứng nguồn này trong view đang xét không? |
| `findmnt --submounts --mountpoint PATH` | Cây mount tại điểm này và các mount con là gì? |

Ví dụ, `/var/log` có thể chỉ là thư mục trong `/`:

~~~bash
findmnt --target /var/log -o TARGET,SOURCE,FSTYPE,OPTIONS
findmnt --mountpoint /var/log -o TARGET,SOURCE,FSTYPE,OPTIONS
~~~

Lệnh đầu có thể trả dòng của `/`. Lệnh thứ hai không tìm thấy mount riêng nếu `/var/log` không phải mount point.

Sau khi umount `/mnt/lab`, `findmnt --target /mnt/lab` vẫn có thể trả filesystem nền của thư mục. Đó không phải bằng chứng filesystem vừa tháo vẫn được mount. Để kiểm tra đúng điểm, dùng `--mountpoint` và đọc thông báo/mã thoát.

`findmnt` trả mã khác `0` khi không có kết quả hoặc có lỗi. Vì vậy, một mã khác `0` đơn lẻ không đủ để kết luận “không mount”: phải kiểm tra đối số, đường dẫn tồn tại và lỗi truy vấn. Xem [findmnt(8)](https://man7.org/linux/man-pages/man8/findmnt.8.html).

### 4.1. Nguồn có thể hiện theo nhiều cách

Một filesystem có thể được hiển thị bằng node mapper, thiết bị, UUID hoặc dạng nguồn kèm một đường con. Bind mount và subvolume có thể khiến cách đọc nguồn khác ví dụ partition đơn giản.

Dùng dữ liệu bổ sung từ `lsblk`, loại filesystem và cấu hình liên quan để nối đúng nguồn. Không khẳng định hai mount độc lập chỉ vì chuỗi SOURCE khác hình thức.

### 4.2. Điểm mount qua symlink

Nếu người dùng truy cập qua symlink, xác định đường thật trước thao tác. Tên ngắn, path chứa khoảng trắng và đường tương đối đều có thể làm nhầm phạm vi.

Trong lệnh thực hành, luôn quote biến path. Không ghép một chuỗi lệnh từ tên đường dẫn hoặc chạy output của công cụ như shell code.

## 5. Mount namespace và giới hạn kết luận

Mỗi process có thể ở một mount namespace khác. Container hoặc dịch vụ được cô lập có thể thấy cây mount khác shell quản trị.

Có thể đọc namespace của shell hiện tại:

~~~bash
readlink /proc/self/ns/mnt
~~~

Với PID đã xác định và quyền đọc phù hợp:

~~~text
readlink /proc/PID_DA_XAC_DINH/ns/mnt
~~~

Tên namespace giúp so sánh ngữ cảnh; chưa tự liệt kê hoặc giải thích mọi quan hệ propagation.

Dữ liệu mount của `/proc/self/mountinfo` thuộc view hiện tại. Khi một công cụ host và một process trong container cho kết quả khác, kiểm tra view trước khi kết luận lỗi. Cơ chế cô lập và propagation được mô tả trong [mount_namespaces(7)](https://man7.org/linux/man-pages/man7/mount_namespaces.7.html).

Bài này không chuyển namespace hoặc thay propagation. Không làm container privileged chỉ để thử mount. Nếu thiếu môi trường phù hợp, hoàn thành phần đọc và bài tập.

### 5.1. Kiểm tra một mount khác với xác nhận thiết bị không còn dùng

Một target đã tháo trong namespace hiện tại chưa chứng minh:

- cùng filesystem không còn mount ở target khác;
- không còn view/bind mount trong namespace khác;
- không còn swap, LV, mã hóa hoặc lớp quản lý khác dùng thiết bị;
- ổ có thể rút điện ngay.

Mục tiêu của `umount` là tách mount được chỉ định. Khi mục tiêu cuối là tháo thiết bị vật lý, cần quy trình kiểm tra cả hệ thống và các lớp liên quan.
## 6. Mount thủ công: nguồn, đích và options

Cú pháp tổng quát, không chạy nguyên chữ giữ chỗ:

~~~text
sudo mount -t LOAI_FILESYSTEM -o CAC_OPTIONS NGUON DICH
~~~

Trước thao tác, cần biết:

| Thành phần | Điều phải xác nhận |
|---|---|
| Nguồn | Đúng filesystem, không phải lớp chứa ở phía dưới |
| Đích | Thư mục đúng, chưa có mount không thuộc công việc |
| Loại | Được kernel/helper hỗ trợ và phù hợp nguồn |
| Options | Đúng mục tiêu truy cập và yêu cầu ứng dụng |
| Người sử dụng | Không tạo xung đột với mount/chính sách đang hoạt động |
| Kiểm chứng | Lệnh đọc nào xác nhận nguồn, đích và trạng thái cuối |
| Hoàn tác | Khi nào và bằng cách nào tháo mount này |

Lệnh mount thường cần quyền quản trị. Các mount của phiên desktop, FUSE hoặc cấu hình cho user có thể đi qua cơ chế quyền riêng; không coi mọi mount đều phải tạo lại bằng `sudo`.

### 6.1. Lệnh một đối số có thể đọc fstab

Ví dụ:

~~~text
sudo mount /srv/data
~~~

Lệnh có thể tra cấu hình `fstab` để lấy phần còn thiếu. Nó không tự đoán một partition dữ liệu đúng với ý định của người dùng.

Trong công việc có nguồn và đích cụ thể, ghi cả hai để người xem hiểu thao tác. Nếu dùng cấu hình đã quản lý, đọc dòng đó trước và kiểm tra kết quả sau. Không dùng lệnh một đối số như cách bỏ qua bước nhận diện nguồn.

### 6.2. Options thường gặp

| Option | Tác động cần hiểu |
|---|---|
| `ro` | Hạn chế ghi qua filesystem theo cơ chế tương ứng |
| `rw` | Cho phép ghi nếu các lớp và quyền khác cho phép |
| `nodev` | Không diễn giải device node theo quyền của mount này |
| `nosuid` | Không áp dụng cơ chế suid/sgid và file capability theo policy tương ứng |
| `noexec` | Hạn chế thực thi trực tiếp từ mount; không phải hộp cát cho nội dung |
| `noauto` | Không tự chọn bởi `mount -a` theo cấu hình |
| `user` hoặc `users` | Cho phép một số thao tác user mount/umount theo ngữ nghĩa cụ thể |
| `defaults` | Dùng tập mặc định của môi trường; không phải lựa chọn phù hợp mọi workload |

Mount `rw` không tự làm người dùng có quyền ghi mọi file. Quyền file, ACL, nhãn bảo mật và quyền của filesystem đích vẫn cần được xét.

Ngược lại, `noexec` không có nghĩa nội dung không thể được một chương trình khác đọc hoặc diễn giải. Không dùng mount options như bảo đảm duy nhất cho việc xử lý dữ liệu không tin cậy.

### 6.3. Mount chỉ đọc chưa chắc thiết bị không bị ghi

Một filesystem ext4 cần phục hồi journal có thể thực hiện ghi phục vụ recovery ngay cả khi yêu cầu mount chỉ đọc. Việc bảo đảm không ghi lên nguồn là mục tiêu khác, cần quy trình theo filesystem và lớp block.

Với dữ liệu cần bảo toàn hoặc nguồn có dấu hiệu hỏng, không lấy `mount -o ro` làm một quy trình điều tra bảo đảm không thay đổi. Các lựa chọn như bỏ replay có giới hạn và hệ quả riêng; không áp hàng loạt cho mọi filesystem. Chi tiết này được nêu trong phần `--read-only` của [mount(8)](https://man7.org/linux/man-pages/man8/mount.8.html).

Bài thực hành tránh nguồn dữ liệu thật bằng cách dùng một filesystem tạm mới.

## 7. Cấu hình lâu dài và mount hiện tại là hai nguồn thông tin

Có thể đọc cấu hình tĩnh:

~~~bash
findmnt --fstab -o TARGET,SOURCE,FSTYPE,OPTIONS
~~~

So sánh với view hiện tại:

~~~bash
findmnt -o TARGET,SOURCE,FSTYPE,OPTIONS
~~~

Một dòng có trong `fstab` chưa chứng minh đang mount. Một mount đang có chưa chắc được tạo từ `fstab`: nó có thể do desktop, unit, container hoặc lệnh thủ công.

### 7.1. Nhận diện filesystem bằng tag

Tên `/dev/sdb1` có thể đổi khi thứ tự nhận diện phần cứng thay đổi. UUID hoặc LABEL giúp tránh phụ thuộc một tên node trong một lần boot, nhưng vẫn cần kiểm tra đúng đối tượng.

Bản clone có thể mang UUID giống bản gốc. Label cũng có thể trùng. Không coi chuỗi “UUID” tự bảo đảm duy nhất trong mọi tình huống.

UUID filesystem khác PARTUUID của partition; chọn tag theo lớp cần tham chiếu, không tráo một giá trị vào chỗ giữ chỗ của giá trị khác.

### 7.2. Đọc một dòng fstab

Ví dụ **chỉ để giải thích**, không ghi vào máy:

~~~fstab
UUID=UUID_DA_XAC_MINH /srv/data ext4 defaults 0 2
~~~

Sáu trường là nguồn, đích, loại filesystem, options, trường dump và thứ tự kiểm tra filesystem khi áp dụng. Tên giữ chỗ không phải UUID hợp lệ.

Khoảng trắng trong một trường fstab cần escape theo định dạng của fstab; quote Bash không thay thế quy tắc đó. Trên systemd, sau thay đổi cấu hình còn có bước nạp lại dữ liệu unit phù hợp. Xem [fstab(5)](https://man7.org/linux/man-pages/man5/fstab.5.html).

Bài này không sửa `/etc/fstab`. Nếu đang xây cấu hình trong nhiệm vụ riêng, kiểm tra bằng `findmnt --verify --verbose` và tài liệu phiên bản, rồi kiểm chứng mount cụ thể. Kết quả verify đạt không chứng minh ứng dụng, mật khẩu mạng, boot hoặc khôi phục đều tốt.

### 7.3. mount -a có thay đổi

`mount -a` có thể xử lý nhiều mục trong cấu hình. Nó không phải một phép đọc hoặc một lần thử không tác dụng phụ.

Tương tự, `umount -a` tác động rộng. Không dùng hai lệnh này để thử một mount mới trong bài cơ bản.

### 7.4. systemd và automount

Một mount có thể do unit `.mount` giám sát, hoặc được kích hoạt khi truy cập qua `.automount`. Desktop cũng có thể tự mount thiết bị rời theo chính sách phiên.

Vì thế, khi mount xuất hiện lại sau tháo, cần tìm thành phần quản lý hoặc truy cập kích hoạt. Đừng liên tục umount rồi gọi đó là “kernel không chịu tháo”.

Chỉ truy cập thư mục để liệt kê nội dung cũng có thể kích hoạt automount. Nếu điều tra trường hợp này, ghi loại mount, unit và mốc truy cập thay vì vô tình thay trạng thái rồi suy luận từ một ảnh chụp.

systemd có thể quan sát cả mount tạo thủ công ở runtime. Một unit xuất hiện không tự nói mount đó được cấu hình lâu dài. Tham khảo [systemd.mount](https://www.freedesktop.org/software/systemd/man/latest/systemd.mount.html).

## 8. Vì sao filesystem bận?

Các ví dụ thường gặp:

| Quan hệ đang tồn tại | Ví dụ |
|---|---|
| Thư mục hiện hành | Một terminal đang `cd` vào trong mount |
| File đang mở | Trình soạn thảo, ứng dụng, bộ sao lưu |
| Executable/thư viện/mmap | Process đang dùng mã hoặc dữ liệu trong filesystem |
| Root directory của process | Chroot hoặc môi trường riêng |
| Mount con | Filesystem khác gắn phía dưới target |
| Swapfile đang hoạt động | Swap nằm trong filesystem cần tháo |
| Kernel/dịch vụ khác giữ quan hệ | Export, loop hoặc lớp liên quan tùy bố trí |

Không cần ứng dụng đang “ghi liên tục” thì mới busy. Một shell đứng yên trong thư mục cũng đủ giữ quan hệ.

Những quan hệ được đọc là ảnh chụp tại một thời điểm. Không thấy người dùng ở lần kiểm tra trước không bảo đảm không ai mở file ngay sau đó.

### 8.1. Quy trình trước umount thật

1. Xác nhận exact mount point bằng `findmnt --mountpoint`.
2. Đọc nguồn, loại và options.
3. Xem cây mount con.
4. Xác định chủ sở hữu dịch vụ và cửa sổ thao tác.
5. Đọc process đang dùng khi phù hợp.
6. Yêu cầu ứng dụng đóng file hoặc dừng đúng công việc theo quy trình.
7. Thực hiện normal umount và kiểm chứng.

Không gỡ mount của người khác chỉ vì bạn có sudo. Nếu chưa rõ ứng dụng phụ thuộc, phần việc được phép là thu thập bằng chứng và dừng trước thay đổi.

## 9. Tìm process bằng fuser

Với mount point thật đã xác nhận, mẫu:

~~~text
sudo fuser -v -m -M /DUONG_MOUNT_DA_XAC_DINH
~~~

- `-v`: hiển thị thông tin gồm PID, user, command và loại truy cập.
- `-m`: chọn theo filesystem, không chỉ một file.
- `-M`: chỉ thực hiện truy vấn nếu đối số là mount point.

Luôn giữ `-M` khi mục tiêu là một mount point cụ thể. Nếu dùng `-m` với một thư mục bình thường trong root, phạm vi có thể trở thành toàn filesystem root.

Các ký hiệu thường thấy:

| Ký hiệu | Ý nghĩa |
|---|---|
| `c` | Current directory |
| `r` | Root directory của process |
| `e` | Executable |
| `f` / `F` | File mở, hoặc mở để ghi trong output phù hợp |
| `m` | Mapped file/shared library |

Đọc output thực tế, không yêu cầu mọi phiên bản trình bày giống nhau. Có thể có dòng `kernel` cho quan hệ không phải một PID người dùng.

`fuser` chỉ thấy thông tin mà nó có quyền đọc; namespace khác có thể giới hạn việc nối thiết bị. Mã khác `0` có thể nghĩa không tìm thấy access hoặc có lỗi. Nó không phải giấy chứng nhận thiết bị không còn được dùng. Xem [fuser(1)](https://man7.org/linux/man-pages/man1/fuser.1.html).

### 9.1. Không thêm -k vào truy vấn

`-k` là gửi tín hiệu tới process, không phải “hiển thị kỹ hơn”. Không đưa PID từ output thẳng vào lệnh kill hàng loạt.

Nếu process là shell của chính bạn, có thể chuyển thư mục ra ngoài. Nếu là trình soạn thảo, lưu và đóng theo cách của ứng dụng. Nếu là dịch vụ, cần quy trình dừng có kiểm soát và hiểu dữ liệu đang ghi.

Khi process đã thoát, kiểm tra lại trước thao tác; PID cũng là dữ liệu theo thời gian, không phải định danh vĩnh viễn.

## 10. Dùng lsof để đọc file/reference cụ thể

Với exact mount point đã xác định:

~~~text
sudo lsof +f -- /DUONG_MOUNT_DA_XAC_DINH
~~~

`+f` yêu cầu coi đối số theo filesystem. Đọc command, PID, user, FD và tên đối tượng. Một dòng `cwd` chỉ thư mục hiện hành, không tự nói có file dữ liệu bị hỏng.

Đối với một cây nhỏ đã biết, có thể dùng:

~~~text
sudo lsof +D /CAY_THU_MUC_NHO_DA_XAC_DINH
~~~

`+D` duyệt cây đệ quy, có thể chậm trên dữ liệu lớn. Nó cũng không thay thế đọc mount con hoặc namespace. Không chạy quét đệ quy toàn server để chẩn đoán một target nhỏ.

Danh sách file mở, phạm vi lựa chọn và các giới hạn của công cụ được mô tả trong [lsof(8)](https://man7.org/linux/man-pages/man8/lsof.8.html).

### 10.1. File đã xóa nhưng process vẫn mở

Một file đã xóa có thể còn được process giữ; dung lượng chưa được giải phóng cho tới khi quan hệ phù hợp kết thúc. Output có thể nêu `(deleted)`.

Đây là đầu mối cho cả dung lượng và sử dụng filesystem. Không tiếp tục xóa dữ liệu khác hoặc truncate file descriptor theo ví dụ internet. Xác định process và cách ứng dụng đóng đúng.

### 10.2. Không có output chưa đủ kết luận

Các khả năng gồm:

- không còn access phù hợp ở thời điểm đọc;
- quyền bị giới hạn;
- sai đối tượng/phạm vi;
- process ở ngữ cảnh khác;
- lệnh gặp lỗi hoặc nguồn mạng đang treo.

Giữ stderr và mã thoát. Không dùng `2>/dev/null` để làm bài trông sạch rồi viết “không có ai dùng”.
## 11. Tháo bằng umount bình thường và kiểm chứng

Tên lệnh là `umount`, không phải `unmount`.

Mẫu cho một target đã xác nhận, không chạy nguyên chỗ giữ chỗ:

~~~text
sudo umount /DUONG_MOUNT_DA_XAC_DINH
~~~

Lấy mã thoát ngay sau lệnh; `$?` luôn thuộc lệnh mới nhất, không thuộc một lệnh xa hơn trong lịch sử.

Sau đó kiểm tra **đúng điểm mount**:

~~~text
findmnt --mountpoint /DUONG_MOUNT_DA_XAC_DINH -o TARGET,SOURCE,FSTYPE,OPTIONS
~~~

Nếu target không còn trong view hiện tại, có thể đã tháo mount này. Vẫn cần đọc lỗi truy vấn và kiểm tra nguồn/target khác nếu mục tiêu là giải phóng toàn filesystem hoặc thiết bị.

Lệnh umount theo target thường rõ hơn theo device khi một filesystem gắn ở nhiều nơi. Các nguyên nhân busy và ngữ nghĩa tháo được định nghĩa trong [umount(8)](https://man7.org/linux/man-pages/man8/umount.8.html).

### 11.1. Mount con phải được xét trước

Ví dụ:

~~~text
/mnt/data            filesystem A
└── /mnt/data/cache  filesystem B
~~~

Không coi B là một thư mục dữ liệu bình thường của A. Đọc cây bằng:

~~~text
findmnt --submounts --mountpoint /mnt/data -o TARGET,SOURCE,FSTYPE,OPTIONS
~~~

Nếu được phép tháo cả hai, xử lý người sử dụng của B rồi tháo B trước, sau đó xét A. Không dùng recursive unmount để thay cho quyết định phạm vi.

Bài này không dùng `umount -R` hoặc `--all-targets`. Chúng có thể hợp lý trong công việc riêng nhưng tác động rộng hơn một target.

### 11.2. Đồng bộ không đóng file

`sync` có vai trò yêu cầu đồng bộ dữ liệu theo ngữ nghĩa hệ thống; nó không tự đóng file descriptor hoặc chuyển current directory của process.

Vì vậy, chạy sync không chữa một mount busy do shell hoặc ứng dụng vẫn sử dụng. Cũng không dùng nó như bằng chứng đủ để rút ổ khi chưa tháo các filesystem và kiểm tra các lớp còn lại.

### 11.3. Umount không xóa file và không nhất thiết đóng lớp dưới

Với filesystem trên đĩa, dữ liệu không bị xóa chỉ vì tháo mount bình thường. Nhưng filesystem tạm như tmpfs có vòng đời dữ liệu khác, được giải thích trong lab.

Với một volume qua mã hóa/LVM, umount chưa có nghĩa đã đóng mapper hoặc bỏ sử dụng thiết bị vật lý. Với loop, cơ chế tự dọn phụ thuộc cách loop được tạo; cần kiểm tra association nếu đang quản lý image.

Không detach mọi loop device bằng một lệnh toàn cục. Các mount Snap hoặc image của ứng dụng khác cũng có thể dùng loop; chỉ xử lý đối tượng do công việc của mình tạo và đã xác minh.

## 12. Lazy và force không thay thế điều tra

### 12.1. Lazy unmount

Lazy unmount tách mount khỏi cây ngay, còn việc dọn các tham chiếu được hoãn cho tới khi phù hợp. Các process giữ tham chiếu vẫn là điều cần xem xét.

Do đó, “không thấy target nữa” sau lazy không đồng nghĩa mọi người đã ngừng sử dụng hoặc thiết bị an toàn để rút. Một path được sử dụng lại cũng có thể làm ứng dụng mới ghi sang filesystem nền trong khi process cũ còn giữ dữ liệu ở mount đã detach.

Lazy có các ca quản trị riêng, chẳng hạn tránh treo do một share mạng không truy cập được trong quá trình shutdown. Không dùng nó để làm bài busy có vẻ thành công.

### 12.2. Force unmount

Force có ngữ cảnh hỗ trợ riêng, thường được nhắc tới với filesystem mạng không truy cập được. Nó không phải thao tác ép tháo chuẩn cho mọi ext4/XFS local và không bảo đảm lệnh không treo.

Nếu storage/network đang lỗi, cần xem cả ứng dụng, kernel log, tính toàn vẹn và kế hoạch khôi phục. Không lặp tùy chọn force chỉ vì normal umount chưa thành công.

### 12.3. Không chuyển sang kill hàng loạt

Một PID đang dùng filesystem có thể là database, backup hoặc phiên làm việc quan trọng. Lệnh giết toàn bộ process theo filesystem có thể gây mất công việc và làm rộng sự cố.

Bài thực hành giải phóng holder của chính mình bằng thay đổi current directory. Với ứng dụng thật, cách đóng hoặc dừng phải phù hợp ứng dụng và được nằm trong phạm vi công việc.

## 13. Thực hành A — khảo sát một đường dẫn, không đổi mount

### 13.1. Chọn đối tượng

Chọn một thư mục bạn được phép quan sát, ví dụ thư mục làm việc hiện tại. Không cần nó là mount point riêng.

Ghi:

~~~bash
pwd -P
uname -r
findmnt --target "$PWD" -o TARGET,SOURCE,FSTYPE,OPTIONS
findmnt --mountpoint "$PWD" -o TARGET,SOURCE,FSTYPE,OPTIONS
~~~

Giải thích vì sao hai truy vấn có thể khác nhau. Nếu shell đang ở symlink, so sánh với đường vật lý đã đọc; không chuyển ngay thành một thao tác tháo.

### 13.2. Nối nguồn với các lớp

Đọc `lsblk` khi nguồn là block device, hoặc mô tả nguồn mạng/ảo theo dữ liệu thật. Ghi filesystem chứa path, nguồn và mount point thực tế.

Nếu path chỉ nằm trong root filesystem, kết luận đúng là “đường này được root filesystem cung cấp”. Chưa có một mount riêng để tháo theo ý định của bài.

### 13.3. So sánh cấu hình

Đọc `findmnt --fstab` để biết có cấu hình tương ứng không. Nếu mount không có trong fstab, ghi chưa biết hoặc xác định cơ chế quản lý khác từ dữ liệu hiện có.

Không thêm một dòng fstab chỉ vì chưa thấy mount trong bảng cấu hình. Mount runtime và cấu hình boot là hai mục tiêu.

### 13.4. Khảo sát người sử dụng khi phù hợp

Chỉ khi đã xác nhận một exact mount point và có phạm vi quan sát phù hợp, dùng truy vấn `fuser -v -m -M`. Nếu có `lsof` và nhu cầu, đọc thêm để biết loại reference.

Không cần liệt kê mọi file/process trên root filesystem để đạt bài. Nếu chỉ có một root mount dùng chung, giải thích vì sao truy vấn toàn bộ sẽ quá rộng và dùng lab B để học busy có kiểm soát.

Sản phẩm A gồm môi trường, hai kết quả findmnt, nguồn/loại, cấu hình liên quan và các giới hạn. Chưa thực hiện mount hoặc umount.

## 14. Thực hành B — tmpfs riêng trên máy ảo

### 14.1. Vì sao chọn tmpfs?

`tmpfs` là filesystem dùng bộ nhớ ảo; có thể dùng RAM và swap theo cấu hình. Nó cấp tài nguyên theo dữ liệu thực sử dụng tới giới hạn đã đặt.

Khi unmount, dữ liệu của tmpfs bị loại bỏ. Đây là hành vi chủ ý của lab, không phải mô hình lưu bền của ext4 trên đĩa. Tham khảo [tmpfs(5)](https://man7.org/linux/man-pages/man5/tmpfs.5.html).

Lab đặt giới hạn 32 MiB và chỉ ghi vài dòng. Không điền đầy filesystem hoặc thử hết RAM. Giới hạn kích thước là trần, không phải yêu cầu cấp ngay toàn bộ 32 MiB RAM.

Điều kiện:

- VM Ubuntu riêng cho học, có quyền quản trị và công cụ cần thiết.
- Không phải container phải thêm quyền chỉ để làm bài.
- Thư mục làm việc bình thường, thuộc quyền người học.
- Không có process tự động theo dõi, dùng hoặc ghi vào target mới của lab.
- Chỉ dùng các file do lab tạo; không đưa dữ liệu cần giữ vào tmpfs.

Nếu một điều kiện không đạt, hoàn thành A và bài tập trên giấy. Không thay target bằng mount hệ thống đã có.

### 14.2. Bước B1 — tạo vùng làm việc mới

Tại thư mục làm việc đã chọn, dùng Bash:

~~~bash
lab_root=$(mktemp -d "$PWD/mount-lab.XXXXXX")
mount_dir="$lab_root/mnt"
mkdir "$mount_dir"
lab_uid=$(id -u)
lab_gid=$(id -g)

printf 'Thư mục lab: %s\n' "$lab_root"
printf 'Target dự kiến: %s\n' "$mount_dir"
ls -ld "$lab_root" "$mount_dir"
~~~

Nếu bất kỳ bước nào lỗi, dừng trước mount. Không tiếp tục với biến rỗng hoặc tự đoán lại path.

Giữ một terminal này cho chuỗi thao tác. Nếu mở terminal mới, phải đặt lại biến bằng đúng path đã tạo, không tạo một thư mục lab khác rồi trộn kết quả.

Kiểm tra chưa có mount tại target:

~~~bash
findmnt --mountpoint "$mount_dir" -o TARGET,SOURCE,FSTYPE,OPTIONS
~~~

Ở nhánh đúng, không có dòng mount và không có lỗi bất thường; thư mục vừa tạo vẫn tồn tại. Nếu có mount, dừng vì target không còn đúng giả định.

### 14.3. Bước B2 — tạo một file nền để học nội dung bị che

Chỉ trong target vừa tạo của lab:

~~~bash
printf 'File nằm trong thư mục nền của lab\n' > "$mount_dir/underlying.txt"
ls -la "$mount_dir"
findmnt --target "$mount_dir" -o TARGET,SOURCE,FSTYPE,OPTIONS
~~~

File nền này do bài tạo để quan sát. Đây là ngoại lệ có chủ đích với một thư mục mới, không phải khuyến nghị mount lên thư mục dữ liệu có sẵn.

Ghi filesystem đang chứa thư mục nền. Sau mount, `underlying.txt` sẽ bị che; không xóa hay di chuyển nó để mô phỏng.

### 14.4. Bước B3 — mount tmpfs

Khi đã xác nhận target và điều kiện:

~~~bash
sudo mount -t tmpfs \
    -o "size=32M,mode=0700,uid=$lab_uid,gid=$lab_gid,nodev,nosuid,noexec" \
    tmpfs "$mount_dir"
mount_rc=$?
printf 'Mã thoát mount: %s\n' "$mount_rc"
~~~

Nếu mã khác `0`, dừng phần ghi file và đọc trạng thái. Không tiếp tục tạo marker vì nó có thể rơi vào filesystem nền.

Options `uid`, `gid`, `mode` đặt chủ sở hữu và quyền thư mục gốc của tmpfs theo tài khoản học tập; không mở quyền cho mọi người. Các options khác thu hẹp chức năng không cần cho lab, không biến mount thành hộp cát đầy đủ.

Đọc lại:

~~~bash
findmnt --mountpoint "$mount_dir" -o TARGET,SOURCE,FSTYPE,OPTIONS
df -hT "$mount_dir"
ls -la "$mount_dir"
~~~

Chỉ tiếp tục khi exact target là tmpfs như kế hoạch. File nền không hiện trong view mới; nó chưa bị xóa.

### 14.5. Bước B4 — tạo một marker tạm

Chỉ sau khi xác nhận mount:

~~~bash
printf 'Dữ liệu tạm bên trong tmpfs của lab\n' > "$mount_dir/temporary.txt"
cat "$mount_dir/temporary.txt"
~~~

Không copy file cá nhân, database hoặc thông tin bí mật vào lab. Đừng dùng marker này làm phép thử lưu bền vì dữ liệu sẽ mất khi umount.

### 14.6. Bước B5 — tạo busy bằng chính shell

Trong **cùng terminal**, chuyển vào tmpfs:

~~~bash
cd "$mount_dir"
printf 'PID shell: %s\n' "$$"
pwd -P
~~~

Thử tháo đúng target:

~~~bash
sudo umount "$mount_dir"
busy_rc=$?
printf 'Mã thoát khi còn cwd bên trong: %s\n' "$busy_rc"
~~~

Dự kiến normal umount báo busy và mã khác `0` vì shell còn đứng trong filesystem. Nếu kết quả khác, ghi nhận và kiểm tra trạng thái; không tiếp tục các bước dựa trên giả định mount vẫn tồn tại.

Xác nhận mount còn tại target:

~~~bash
findmnt --mountpoint "$mount_dir" -o TARGET,SOURCE,FSTYPE,OPTIONS
~~~

Khi đúng là còn mount, điều tra:

~~~bash
sudo fuser -v -m -M "$mount_dir"
~~~

Nếu `lsof` đã có:

~~~bash
sudo lsof +f -- "$mount_dir"
~~~

Tìm PID shell và quan hệ `c`/`cwd`. Có thể có thêm dòng process/công cụ tạm thời; không cần output giống một ảnh mẫu. Không thêm `-k` và không kill shell.

### 14.7. Bước B6 — ra ngoài và normal umount

Chuyển về thư mục cha do lab quản lý, nằm ngoài tmpfs:

~~~bash
cd "$lab_root"
pwd -P
~~~

Kiểm tra lại exact mount và người dùng nếu cần:

~~~bash
findmnt --mountpoint "$mount_dir" -o TARGET,SOURCE,FSTYPE,OPTIONS
sudo fuser -v -m -M "$mount_dir"
~~~

Nếu có người dùng ngoài dự kiến, dừng để xác định. Không dừng process lạ chỉ để dọn lab.

Khi không còn điều kiện cản trở đã biết:

~~~bash
sudo umount "$mount_dir"
unmount_rc=$?
printf 'Mã thoát tháo bình thường: %s\n' "$unmount_rc"
~~~

Nếu lỗi, giữ lab và chẩn đoán; không lazy/force. Chưa được xóa thư mục khi chưa xác nhận mount đã tháo.

### 14.8. Bước B7 — kiểm chứng sau tháo

~~~bash
findmnt --mountpoint "$mount_dir" -o TARGET,SOURCE,FSTYPE,OPTIONS
findmnt --target "$mount_dir" -o TARGET,SOURCE,FSTYPE,OPTIONS
ls -la "$mount_dir"
cat "$mount_dir/underlying.txt"
~~~

Kết quả dự kiến:

- Không còn exact mount tại `mount_dir` trong view hiện tại.
- `--target` trở lại filesystem nền của thư mục.
- File `underlying.txt` xuất hiện lại.
- File `temporary.txt` của tmpfs không còn trong view.

Ở tmpfs, dữ liệu tạm bị loại bỏ khi tháo; đừng mô tả nó như dữ liệu được cất trên đĩa chờ mount lại. Nếu mount một tmpfs mới ở cùng target, đó là instance mới, không phục hồi marker cũ.

### 14.9. Bước B8 — dọn đúng file lab sau khi đã tháo

Có thể giữ thư mục và phiếu làm bằng chứng. Nếu muốn dọn, trước hết đối chiếu path tuyệt đối đã ghi, xác nhận exact mount vắng mặt và chỉ có file do bài tạo.

Khi đúng tất cả điều kiện đó:

~~~bash
rm -- "$mount_dir/underlying.txt"
rmdir -- "$mount_dir"
cd ..
rmdir -- "$lab_root"
~~~

`rmdir` yêu cầu thư mục rỗng, giúp tránh xóa cả cây có dữ liệu phát sinh. Nếu báo không rỗng hoặc bận, dừng và kiểm tra; không thay bằng recursive delete.

Nếu bạn lưu log/phiếu trong `lab_root`, hãy giữ thư mục hoặc xử lý riêng từng file đã biết. Không xóa để buộc kết quả dọn dẹp thành công.

## 15. Tiêu chí hoàn thành thực hành

Chọn trạng thái phản ánh bằng chứng:

| Trạng thái | Ý nghĩa |
|---|---|
| `CHI_DOC` | Đã khảo sát, chưa tạo mount |
| `LAB_HOAN_TAT` | Đã mount tmpfs, quan sát busy, giải phóng cwd và xác nhận tháo bình thường |
| `BO_QUA_CO_LY_DO` | Không đủ điều kiện cho lab thay đổi |
| `CHUA_THAO_XONG` | Đã tạo mount nhưng chưa xác nhận tháo hoàn tất |

Có thể hoàn thành kiến thức mà chưa làm lab B. Nếu đang ở `CHUA_THAO_XONG`, báo exact target, nguồn, lỗi và holder đã đọc; giữ nguyên trạng thái để xử lý tiếp, không ghi “đã dọn” chỉ từ một lần thử.
## 16. Đọc lỗi theo đúng lớp

| Dấu hiệu | Điều cần kiểm tra | Chưa có cơ sở làm ngay |
|---|---|---|
| Target không tồn tại | Path, biến, spelling và kế hoạch tạo thư mục | Mount vào một thư mục khác có sẵn |
| Target đã có mount | Nguồn đang dùng và người quản lý | Mount chồng lên để che trạng thái cũ |
| Không nhận loại filesystem | Loại thật, kernel/helper và thông tin gói | Format lại device |
| Lỗi superblock hoặc định dạng | Đúng nguồn/lớp chưa, log kernel, tình trạng dữ liệu | Chạy sửa chữa ghi hoặc tạo filesystem mới |
| Permission denied | Quyền thao tác mount, policy, namespace và quyền file | chmod toàn cây hoặc bật privileged |
| Read-only filesystem | Options, trạng thái thiết bị và lỗi kernel | Ép remount rw không điều tra |
| Target is busy | Process, cwd, submount, swap và phạm vi namespace | Lazy/force/kill hàng loạt |
| Not mounted | Target thật, namespace, automount và trạng thái hiện tại | Lặp umount theo tên device khác |
| Mount trở lại | Unit/desktop/automount hoặc process kích hoạt | Xóa mount point hoặc cấu hình hệ thống |
| Lệnh mạng bị treo | Trạng thái server/network và helper | Chạy thêm hàng loạt lệnh truy cập cùng share |

Thông báo có thể khác theo phiên bản và ngôn ngữ. Ghi nguyên văn lỗi và mã thoát, rồi đọc log theo thời điểm.

### 16.1. Log và kiểm tra phạm vi

Ví dụ:

~~~bash
journalctl -k -b --since "10 minutes ago" --no-pager
~~~

Nếu thao tác liên quan unit, đọc thêm log của đúng unit theo quyền được cấp. Không cần dump toàn bộ server cho một target nhỏ.

Với network filesystem không phản hồi, ngay cả các thao tác đọc path như `stat`, `df` hoặc canonicalize cũng có thể chờ I/O. Đừng dùng một truy vấn tưởng là đọc như bằng chứng nó luôn nhanh và vô hại với mọi share.

Nếu lỗi liên quan dữ liệu thật hoặc dấu hiệu hỏng, giữ nguyên trạng thái và chuyển sang quy trình chẩn đoán/phục hồi phù hợp. Mount/umount không thay thế fsck hoặc kiểm tra phần cứng, và bài này không thực hiện các bước sửa đó.

### 16.2. Kiểm tra “thiết bị đang dùng” theo mục tiêu cuối

Cần nói rõ đang muốn làm gì:

| Mục tiêu | Phạm vi tối thiểu cần biết |
|---|---|
| Tháo một target riêng | Exact target, submount, holder và namespace |
| Giải phóng một filesystem | Mọi mount/bind liên quan trong phạm vi hệ thống cần quản lý |
| Đóng lớp mã hóa | Filesystem và các lớp dùng mapper đã dừng phù hợp |
| Tháo thiết bị rời | Mọi partition/filesystem, swap và lớp sử dụng trên thiết bị; cơ chế eject của môi trường |
| Bảo trì một đĩa nền | Toàn bộ cây lưu trữ và ứng dụng phụ thuộc |

Một mount đã tháo không tự tháo các filesystem khác trên cùng USB disk. Đĩa còn một partition mount hoặc một swap device hoạt động vẫn có người sử dụng.

Có thể đọc thêm trạng thái swap:

~~~bash
swapon --show
~~~

Không `swapoff` chỉ để làm output trống. Thay đổi swap cần biết tình trạng bộ nhớ và tác động tới hệ thống.

### 16.3. Thiết bị rời và chức năng eject của desktop

Umount tách filesystem. Power-off/eject là chức năng khác ở lớp thiết bị và môi trường quản lý.

Trên desktop có quản lý removable media, dùng chức năng “Safely Remove” hoặc “Eject” phù hợp quy trình của môi trường sau khi công việc ghi đã kết thúc. Không dùng việc một cửa sổ file manager đã đóng làm bằng chứng mọi filesystem của thiết bị đã tháo.

Với block device thật, xác nhận model/serial/kích thước và cây partition trước khi quyết định đối tượng. Tên `sdb` hôm trước có thể là thiết bị khác hôm nay.

## 17. Những câu kết luận cần viết chính xác

| Quan sát | Kết luận vừa đủ | Kết luận vượt dữ liệu |
|---|---|---|
| Exact target không còn trong namespace hiện tại | Mount ở target đó không được thấy trong view này | Toàn bộ đĩa không còn được dùng |
| fuser không in PID | Không tìm được PID theo truy vấn/quyền này | Không có ai dùng thiết bị |
| umount báo busy | Còn quan hệ cản normal umount theo trạng thái đó | Filesystem chắc chắn bị hỏng |
| File nền trở lại sau umount | Nội dung từng bị mount che đã hiện lại | File trong filesystem đĩa vừa tháo đã bị xóa |
| tmpfs marker không còn sau tháo | Instance tạm không còn cung cấp dữ liệu đó | Mọi filesystem đều mất dữ liệu khi umount |
| Có dòng fstab | Có cấu hình tĩnh tương ứng | Mount hiện đang hoạt động |
| mount thành công và options đúng | Quan hệ mount đạt bước kiểm tra | Ứng dụng và quyền mọi file đều tốt |
| Lazy không còn hiện target | Mount đã detach khỏi cây theo cơ chế lazy | Mọi tham chiếu đã đóng và thiết bị an toàn để rút |

Cách diễn đạt giới hạn không làm báo cáo yếu đi. Nó giúp người tiếp theo biết câu hỏi nào còn phải giải quyết.

## 18. Bài tập tự giải

Các đường `/mnt/example` và tên nguồn trong bài tập là giả định; không dùng để thao tác trên máy thật. Trả lời trước khi đọc hướng dẫn.

### Bài 1 — thư mục không phải mount point

`findmnt --target /srv/reports` trả dòng root filesystem. `findmnt --mountpoint /srv/reports` không có dòng; thư mục tồn tại và truy vấn không báo lỗi bất thường.

1. Đường này có filesystem cung cấp không?
2. Có bằng chứng nó là mount point riêng không?
3. Vì sao dùng `--target` sau umount có thể gây hiểu nhầm?

### Bài 2 — nội dung bị che

Một thư mục có `old.txt`. Sau mount, không thấy file đó, thay vào đó có `new.txt` của filesystem vừa gắn. Sau normal umount một filesystem đĩa, `old.txt` trở lại.

1. `old.txt` đã bị mount xóa chưa?
2. `new.txt` có bị umount xóa khỏi filesystem đĩa không?
3. Cần xác nhận gì trước khi ứng dụng ghi tiếp vào thư mục sau tháo?

### Bài 3 — cwd gây busy

Terminal có current directory trong `/mnt/example`. Không có tác vụ ghi rõ ràng nhưng umount vẫn busy.

1. Có cần hoạt động ghi mới gây busy không?
2. fuser/lsof có thể nêu loại reference nào?
3. Cách giải phóng phù hợp với shell của chính bạn là gì?

### Bài 4 — fuser sai phạm vi

`/srv/reports` chỉ là thư mục trong root. Một người chạy truy vấn `fuser -m` với path đó và thấy rất nhiều process.

1. Vì sao phạm vi rộng?
2. `-M` giúp kiểm tra điều kiện nào?
3. Có nên dùng tùy chọn kill để “dọn mount” không?

### Bài 5 — root và container khác nhau

Host không còn thấy mount tại một target, nhưng một ứng dụng container vẫn truy cập được một view liên quan.

1. Có bắt buộc một phía bị lỗi không?
2. Phải kiểm tra ngữ cảnh nào?
3. Umount trên host có chứng minh mọi mount instance/namespace đều đã ngừng dùng nguồn không?

### Bài 6 — mount con

Cây có mount A tại `/mnt/example` và B tại `/mnt/example/cache`.

1. B có phải chỉ là thư mục thông thường bên trong A không?
2. Nếu được phép tháo cả hai, thứ tự điều tra/tháo ra sao?
3. Vì sao recursive unmount không thay thế quyết định phạm vi?

### Bài 7 — fstab và hiện trạng

Có một dòng cấu hình cho `/srv/archive`, nhưng view kernel chưa có mount tương ứng.

1. Có thể ghi đã mount chỉ vì thấy fstab không?
2. Lệnh một đối số `mount /srv/archive` có thể lấy dữ liệu từ đâu?
3. `mount -a` có phải lệnh kiểm tra chỉ đọc không?

### Bài 8 — chỉ đọc và journal

Một nguồn ext4 cần bảo toàn dữ liệu. Người học định mount `ro` rồi khẳng định không có bất kỳ ghi nào lên thiết bị.

1. Điều khẳng định có bảo đảm từ một option này không?
2. Cần phân biệt mục tiêu hạn chế ghi ở filesystem với mục tiêu nào?
3. Có nên thử các option recovery ngẫu nhiên trên bản gốc không?

### Bài 9 — lazy làm target biến mất

Normal umount busy, sau lazy target không còn trong findmnt của shell. Một process cũ vẫn có reference.

1. Có thể tuyên bố mọi người đã ngừng dùng chưa?
2. Vì sao không dùng kết quả này làm bằng chứng đủ để rút đĩa?
3. Trong bài tmpfs, có cần lazy không?

### Bài 10 — query không có PID

Không dùng quyền đọc phù hợp, fuser không in PID và trả mã khác `0`.

1. Những khả năng nào cần xét?
2. Có thể xem đó là bằng chứng mount chắc chắn rảnh không?
3. Ngoài process, quan hệ nào còn cần xem?

### Bài 11 — tmpfs và dữ liệu đĩa

Lab tmpfs được tháo bình thường, marker tạm không còn. Người học kết luận “umount xóa dữ liệu”.

1. Vì sao kết luận quá rộng?
2. Điều gì đặc trưng cho vòng đời tmpfs?
3. Dữ liệu trong thư mục nền của lab có cùng vòng đời đó không?

### Bài 12 — rút USB sau một lần umount

Một USB disk có hai partition đang mount và một partition dùng làm swap. Người dùng chỉ tháo một target rồi muốn rút.

1. Còn những quan hệ nào cần biết?
2. Tại sao umount một target không đáp ứng toàn bộ mục tiêu?
3. Có nên swapoff ngay mà không kiểm tra bộ nhớ không?

### Bài 13 — busy và ứng dụng dịch vụ

fuser cho biết process database đang dùng filesystem cần bảo trì. Người quản trị có sudo nhưng chưa có cửa sổ dừng.

1. Bằng chứng đã xác nhận điều gì?
2. Bước được làm ngay trong phạm vi đọc là gì?
3. Vì sao kill hàng loạt không phải bước tiếp theo thích hợp?

### Bài 14 — mount trở lại

Một target biến mất sau normal umount rồi xuất hiện khi ứng dụng truy cập đường dẫn. Có automount được cấu hình.

1. Có thể gọi đây là umount thất bại chỉ từ trạng thái sau cùng không?
2. Cần ghi lại mốc và cơ chế nào?
3. Có nên xóa thư mục mount point để chặn không?

## 19. Hướng dẫn trả lời và tự đối chiếu

### Bài 1

Có filesystem chứa đường dẫn, nhưng chưa có mount riêng đúng tại `/srv/reports`. Nó có thể là một thư mục bình thường của root.

`--target` tìm filesystem cung cấp path và có thể trả mount cha. Dùng `--mountpoint` khi muốn hỏi exact target, đồng thời đọc lỗi/mã thoát và sự tồn tại của path.

### Bài 2

Mount chỉ che `old.txt`. Sau tháo, thư mục nền lại hiện.

Với filesystem đĩa bình thường, umount không xóa `new.txt` khỏi nguồn; file không còn được truy cập qua target đó. Trước khi ghi tiếp cần biết đường dẫn hiện thuộc filesystem nào để tránh ghi nhầm vào root/nền.

### Bài 3

Không cần hoạt động ghi. Current directory là một reference có thể cản normal umount.

Tìm `c` hoặc `cwd` cùng PID shell. Chuyển chính shell ra một thư mục bên ngoài bằng `cd` rồi kiểm tra lại. Không cần kill shell để giải quyết quan hệ này.

### Bài 4

`-m` chọn theo filesystem chứa đối số, nên có thể mở rộng thành root filesystem. `-M` yêu cầu đối số là mount point, giúp phát hiện nhầm lẫn đó.

Không dùng kill. Trước hết xác định đúng target và mục tiêu; chưa có mount riêng để “dọn” theo ý định.

### Bài 5

Không bắt buộc có lỗi. Namespace hoặc bind/view khác có thể giải thích khác biệt.

Cần biết process ở namespace nào, mount instance nào và propagation/lớp quản lý liên quan. Một kết quả của host không đủ xác nhận mọi ngữ cảnh đều ngừng sử dụng cùng nguồn.

### Bài 6

B là một mount riêng phía dưới A. Nếu được phép, xác định holder và tháo B trước, xác minh, rồi xét A.

Recursive unmount có thể tháo nhiều đối tượng vượt dự định. Nó không xác định giúp bạn ai đang sử dụng hay liệu dịch vụ có được phép dừng.

### Bài 7

Fstab là cấu hình, không phải ảnh chụp runtime. Lệnh một đối số có thể tra fstab để lấy source/type/options.

`mount -a` có thể mount nhiều mục, nên không phải phép kiểm tra chỉ đọc. Dùng các truy vấn và parser phù hợp, rồi thao tác target cụ thể trong kế hoạch.

### Bài 8

Không được bảo đảm chỉ từ `ro`. Recovery journal có thể liên quan ghi ở một số filesystem/trạng thái.

Mục tiêu không ghi lên nguồn cần quy trình bảo toàn phù hợp, có thể liên quan lớp block/bản sao và cách xử lý filesystem. Không thử lựa chọn recovery ngẫu nhiên trên dữ liệu gốc cần giữ.

### Bài 9

Lazy detach không chứng minh mọi reference đã đóng. Process cũ có thể tiếp tục giữ quan hệ trong khi target không còn ở cây quan sát.

Rút thiết bị cần biết toàn bộ sử dụng liên quan, không chỉ một target vắng mặt. Lab giải quyết cwd của chính mình và dùng normal umount, không cần lazy.

### Bài 10

Có thể không có access khớp, thiếu quyền, sai path/phạm vi, namespace khác hoặc lệnh lỗi. Cần đọc thông báo chứ không chỉ mã.

Còn phải xét mount con, swap hoặc quan hệ kernel/lớp khác. Một công cụ không in PID không xác nhận thiết bị hoàn toàn rảnh.

### Bài 11

Tmpfs có dữ liệu tạm theo vòng đời của instance; khi unmount, nội dung bị loại bỏ. Không suy ra filesystem đĩa cũng như vậy.

File nền thuộc filesystem chứa thư mục trước mount, nên chỉ bị che và xuất hiện lại sau tháo; nó không trở thành file tmpfs chỉ vì nằm dưới cùng path văn bản.

### Bài 12

Cần biết partition mount thứ hai, swap, mọi view khác và lớp quản lý liên quan. Một lệnh tháo chỉ xử lý mục tiêu được chỉ định.

Không swapoff theo phản xạ: phải biết bộ nhớ và tác động. Mục tiêu rút thiết bị cần một kế hoạch giải phóng toàn bộ sử dụng và cơ chế eject phù hợp.

### Bài 13

Đã xác định một người dùng có ý nghĩa vận hành của filesystem. Có thể thu log/trạng thái, xác định đúng unit và trao đổi kế hoạch dừng theo quyền quản lý.

Kill hàng loạt có thể làm mất công việc hoặc tính nhất quán ứng dụng. Có sudo không thay thế cửa sổ dừng và quy trình database.

### Bài 14

Chưa thể kết luận lệnh trước thất bại; có thể tháo thành công rồi được kích hoạt lại.

Ghi thời điểm umount, truy vấn ngay sau đó, truy cập ứng dụng và hoạt động automount. Không xóa mount point để chữa; phải xử lý cơ chế quản lý trong một thay đổi có phạm vi.

## 20. Mẫu phiếu khảo sát và thao tác

~~~text
Mục tiêu:
- Chỉ đọc / tháo target / giải phóng filesystem / tháo thiết bị:
- Chủ sở hữu và phạm vi được phép:
- Dữ liệu cần bảo vệ:

Ngữ cảnh:
- Máy và kernel:
- Host/VM/container:
- User/process/namespace đang quan sát:
- Công cụ hoặc quyền bị giới hạn:

Mount:
- Path người dùng:
- Exact target:
- Source/type/options:
- Các lớp block liên quan:
- Mount con:
- Target khác/bind/namespace liên quan:
- Fstab/unit/desktop/automount:

Người sử dụng:
- Lệnh truy vấn:
- PID/user/command:
- Loại reference:
- Swap hoặc quan hệ kernel:
- Điều chưa kiểm tra:

Thao tác:
- Lệnh chính xác:
- Mã thoát:
- Lỗi/log và thời điểm:
- Cách giải phóng reference:
- Kiểm chứng exact target sau:
- Kiểm chứng nguồn/lớp dưới theo mục tiêu:
- Trạng thái cuối và việc còn thiếu:
~~~

Với lab, ghi thêm `lab_root`, `mount_dir`, marker nền, marker tmpfs và kết quả sau tháo. Đừng ghi các lệnh như đã thực hiện nếu mới đọc ví dụ.

Một kết luận phù hợp:

> Đã xác nhận normal umount bị cản bởi cwd của shell trong tmpfs riêng. Sau khi chuyển shell ra ngoài, normal umount thành công. Không còn exact mount tại target trong namespace hiện tại; filesystem nền và marker nền hiện lại. Không tác động block device thật.

Hoặc, với quan sát hệ thống:

> Đã tìm được filesystem và dịch vụ đang giữ reference. Chưa tháo vì chưa có kế hoạch dừng dịch vụ. Không đủ bằng chứng xác nhận thiết bị rảnh.

## 21. Tự kiểm tra cuối bài

- Tôi phân biệt được filesystem chứa một path với mount đúng tại path đó.
- Tôi nối được target với source và các lớp lưu trữ liên quan.
- Tôi không coi fstab hoặc thư mục tồn tại là bằng chứng mount runtime.
- Tôi kiểm tra cwd, file mở, submount và swap trước khi kết luận busy.
- Tôi đọc giới hạn quyền/namespace của fuser và lsof.
- Tôi dùng normal umount và không coi lazy là đồng nghĩa đã hết reference.
- Tôi biết umount một target chưa chứng minh toàn bộ thiết bị đã rảnh.
- Tôi kiểm chứng trạng thái cuối thay vì chỉ ghi lệnh đã thử.
- Tôi phân biệt dữ liệu tạm của tmpfs với dữ liệu lưu bền trên đĩa.
- Tôi giữ phạm vi thay đổi đủ nhỏ để có thể giải thích và hoàn tác.

Khi dùng trên môi trường thật, đối chiếu `man mount`, `man umount`, `man findmnt`, `man fuser` và `man lsof` của bản cài. Mỗi thao tác cần có source, target, người sử dụng và bằng chứng trạng thái cuối rõ ràng.
