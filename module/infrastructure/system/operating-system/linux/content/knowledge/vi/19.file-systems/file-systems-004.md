# Kiểm tra, sửa lỗi hệ thống tệp và điều kiện unmount

## 1. Mục tiêu và giới hạn thực hành

Kiểm tra filesystem là đọc và đánh giá cấu trúc dữ liệu; sửa lỗi là thay đổi cấu trúc đó để đưa nó về trạng thái nhất quán có thể sử dụng. Một phép sửa thành công không bảo đảm mọi nội dung tệp còn nguyên hoặc ứng dụng đã phục hồi đúng nghiệp vụ.

Sau bài này, bạn có thể:

- Nhận diện đúng filesystem và block device trước khi chọn công cụ.
- Giải thích vì sao kiểm tra offline cần unmount và vì sao remount read-only chưa tương đương.
- Tìm nguyên nhân target busy mà không giết hàng loạt tiến trình.
- Kiểm tra ext4 không ghi, đọc mã thoát và quyết định khi nào được chuyển sang sửa.
- Phân biệt quy trình ext4, XFS, Btrfs, FAT và exFAT.
- Xác minh sau sửa và báo cáo phạm vi đã kiểm chứng.

Môi trường minh họa là Ubuntu 24.04 LTS trong VM có console và quyền sudo. Cần một **filesystem ext4 phụ đã được chuẩn bị sẵn**, không thuộc root, /boot, /home, swap, dữ liệu dịch vụ hoặc bất kỳ nguồn nào đang cần giữ hoạt động. Có bản backup độc lập hoặc dữ liệu thử được phép tạo lại.

Bài không tạo phân vùng, không format, không cố ý gây hỏng dữ liệu và không yêu cầu reboot. Một volume sạch có thể không cần sửa; đây vẫn là kết quả thực hành hợp lệ. Không tạo lỗi bằng cách cắt điện, ghi đè sector hoặc phá superblock chỉ để có thông báo.

Các khối lệnh chạy trong Bash trên VM Ubuntu, từng bước sau khi đọc kết quả. Placeholder phải được thay bằng giá trị đã xác minh. Không chép cả bài thành script tự động.

## 2. Phân biệt lỗi filesystem với các vấn đề khác

Các triệu chứng như không ghi được, không mount được hoặc ứng dụng báo thiếu tệp chưa đủ kết luận filesystem hỏng.

| Triệu chứng | Những nguyên nhân cần phân biệt |
|---|---|
| No space left on device | Hết byte, hết inode, quota, metadata hoặc cấp phát riêng của filesystem. |
| Permission denied | Ownership, mode, ACL, chính sách bảo mật hoặc mount option. |
| Read-only file system | Mount chủ ý read-only, thiết bị chống ghi hoặc filesystem chuyển read-only sau lỗi. |
| Không tìm được UUID | Sai cấu hình, nguồn chưa được cung cấp, chưa mở khóa hoặc sai lớp định danh. |
| Bad superblock hoặc wrong fs type | Nhầm nguồn/kiểu, feature chưa được hỗ trợ, metadata hỏng hoặc lỗi đọc. |
| Input/output error | Thiết bị, đường truyền, controller, tầng ảo hóa hoặc nội dung không đọc được. |
| Mountpoint rỗng | Mount chưa tồn tại, gắn nhầm target hoặc đang nhìn thư mục nền. |
| Tệp không còn đúng | Ghi của ứng dụng, lỗi nội dung, xóa nhầm hoặc lỗi storage; cần bằng chứng. |

Fsck không cấp lại dung lượng cho một đĩa đầy theo nghĩa quản trị thông thường, không sửa quyền ứng dụng và không tự mở LUKS.

Nếu có I/O error lặp lại, thiết bị mất kết nối hoặc nguồn có dấu hiệu đang hỏng vật lý, ưu tiên bảo toàn dữ liệu và xử lý tầng lưu trữ. Quét/sửa nhiều lượt có thể tạo thêm I/O lên nguồn yếu. Một kế hoạch thu ảnh hoặc phục hồi trên bản sao cần công cụ và chuyên môn phù hợp; không bắt đầu bằng repair lên bản duy nhất.

## 3. Nhận diện đúng lớp trước khi kiểm tra

Một hệ thống có thể có chuỗi:

```text
đĩa → phân vùng → RAID/LUKS/LVM theo thiết kế
                         |
              block device chứa filesystem
                         |
                 mountpoint → ứng dụng
```

Công cụ kiểm tra ext4 phải nhắm vào lớp **thực sự chứa ext4**. Nếu phân vùng chứa crypto_LUKS và ext4 ở trong /dev/mapper, không chạy e2fsck trực tiếp trên container mã hóa. Nếu nguồn là LVM PV hoặc thành viên RAID, nó cũng chưa phải filesystem cần kiểm tra.

Bắt đầu bằng quan sát:

```bash
cat /etc/os-release
uname -r
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,FSVER,UUID,MOUNTPOINTS
findmnt -o SOURCE,TARGET,FSTYPE,OPTIONS
swapon --show
```

Ghi lại nguồn phụ được phép làm bài: đường dẫn, dung lượng, UUID, kiểu và vị trí trong cây. Không chọn nguồn chỉ dựa vào “thường đĩa thứ hai là sdb”.

Tên thiết bị có thể đổi; UUID có thể trùng sau clone; cả hai đều cần đối chiếu với hồ sơ VM và cấu trúc thực. Khi chưa chắc nguồn nào thuộc bài, dừng phần tác động và chỉ tiếp tục thu thập thông tin.

### 3.1. Đường dẫn nằm trên filesystem khác với mountpoint riêng

Với một đường dẫn hiện có:

```bash
findmnt --target /var -o SOURCE,TARGET,FSTYPE,OPTIONS
findmnt --mountpoint /var -o SOURCE,TARGET,FSTYPE,OPTIONS
```

--target có thể trả filesystem root chứa /var. --mountpoint chỉ tìm chính /var là điểm mount. Không lấy kết quả --target rồi mặc định /var là volume độc lập. Ý nghĩa truy vấn được mô tả trong [findmnt](https://man7.org/linux/man-pages/man8/findmnt.8.html).

Trong bài, mount_dir phải là **điểm mount thật đã được xác minh của nguồn phụ**, nếu nguồn đang mount. Nó không phải thư mục tùy ý bên trong nguồn.

### 3.2. Kiểm tra chữ ký trên đúng nguồn

Đặt biến sau khi đã đối chiếu:

```bash
# Thay placeholder bang block device thuc su chua ext4 phu.
source_node='<BLOCK_DEVICE_EXT4_PHU_DA_XAC_NHAN>'
test -b "$source_node"
readlink -f -- "$source_node"
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS "$source_node"
sudo blkid -p "$source_node"
```

Nếu test -b không đạt hoặc blkid không nhận diện ext4 đúng dự kiến, dừng. Không dùng tùy chọn ép kiểu để làm nguồn “hợp lệ”.

Ví dụ /dev/sdb1 chỉ có thể dùng nếu kết quả trên chính VM chứng minh đó là nguồn ext4 phụ của bạn. Không thay placeholder bằng ví dụ một cách máy móc.

## 4. Thu bằng chứng và giữ đường phục hồi

Trước khi sửa, cần biết điều gì đã xảy ra và có thể quay lại đâu.

### 4.1. Đọc log liên quan

```bash
sudo journalctl -k -b --no-pager
```

Tìm thông báo tại thời điểm có triệu chứng: tên thiết bị, ext4/XFS/Btrfs, lỗi I/O, mất kết nối, chuyển read-only hoặc journal. Không kết luận từ một dòng bị cắt mất phần nguồn/thời điểm.

Trong môi trường không có journal lưu từ lần boot trước, không tìm thấy log cũ chưa chứng minh chưa từng có lỗi. Ghi giới hạn nguồn dữ liệu.

Không cần chép toàn bộ log máy vào báo cáo công khai. Chọn phần liên quan, giữ bản gốc nội bộ và che thông tin riêng khi chia sẻ.

### 4.2. Backup và snapshot khác với phép sửa

Một phép sửa có thể nối lại cấu trúc bằng cách bỏ tham chiếu hỏng, cắt tệp hoặc đưa đối tượng vào khu vực phục hồi. Cấu trúc nhất quán sau sửa không đồng nghĩa dữ liệu không mất.

Cần có bản backup độc lập có thể đọc/khôi phục, hoặc chấp nhận rõ dữ liệu thử được phép mất. Snapshot cùng nguồn có thể hữu ích theo thiết kế nhưng không bảo vệ khỏi mất toàn bộ nguồn hoặc lỗi các block dùng chung.

Nếu chỉ còn một nguồn có dữ liệu quan trọng và chưa có phương án bảo toàn, dừng nhánh repair. Thu thông tin, xác định chuyên môn cần thiết và lập kế hoạch phục hồi trước.

### 4.3. Nơi lưu báo cáo phải ở ngoài nguồn sắp unmount

Trong VM, tạo thư mục báo cáo riêng:

```bash
umask 077
report_dir=$(mktemp -d /var/tmp/fs-check.XXXXXX)
printf 'Bao cao: %s\n' "$report_dir"
findmnt --target "$report_dir" -o SOURCE,TARGET,FSTYPE
```

Đọc kết quả và bảo đảm thư mục báo cáo không nằm trên filesystem phụ đang kiểm tra. Nếu /var/tmp thuộc chính nguồn đó, chọn nơi khác đã xác minh. Một file log đang mở trên nguồn là lý do nó có thể busy.

Ghi lại đường dẫn thật. Biến shell mất sau khi đóng phiên; không đoán thư mục có tên gần giống để đọc/ghi đè.

## 5. Fsck là bộ điều phối, không phải một thuật toán cho mọi kiểu

Fsck thông thường tìm và gọi checker theo kiểu filesystem. Nó không cung cấp một phương pháp sửa chung cho ext4, XFS, Btrfs và FAT.

| Kiểu đã xác minh | Công cụ/chức năng cần hiểu |
|---|---|
| ext2/ext3/ext4 | E2fsck kiểm tra và sửa cấu trúc của họ ext. |
| XFS | Xfs_repair là công cụ offline; replay log có vai trò riêng. |
| Btrfs | Btrfs check kiểm tra cấu trúc; scrub kiểm tra checksum trên filesystem đang mount. |
| FAT12/16/32 | Fsck.fat, theo bộ dosfstools. |
| exFAT | Fsck.exfat, theo bộ exfatprogs. |

Không chạy fsck không có đối số trong bài: nó có thể dựa vào fstab để xử lý nhiều nguồn. Cũng không dùng fsck -A như bước mặc định. Có thể xem kế hoạch của front-end với mục tiêu cụ thể:

```bash
sudo fsck -N "$source_node"
```

-N chỉ hiển thị lệnh dự kiến, **không thực hiện kiểm tra**. Tương tự, fsck -M có thể bỏ qua nguồn đang mount và trả thành công; mã 0 trong trường hợp đó không chứng minh đã quét nguồn. Xem [fsck](https://man7.org/linux/man-pages/man8/fsck.8.html).

Tùy chọn chữ hoa/chữ thường có thể khác hoàn toàn: fsck -N không phải cùng chức năng với e2fsck -n. Trước khi dùng chế độ không ghi, đọc tài liệu đúng công cụ và phiên bản.

## 6. Vì sao phải unmount cho kiểm tra và sửa offline?

Filesystem đang mount có thể có trạng thái trong cache kernel, giao dịch chưa hoàn tất và tiến trình đang cập nhật cấu trúc. Checker đọc thiết bị trực tiếp đồng thời với các thay đổi đó có thể nhìn một trạng thái không nhất quán theo thời điểm; repair còn có thể xung đột với kernel đang quản lý cùng metadata.

Với ext4 trong bài, yêu cầu là **unmount hoàn toàn trước khi chạy checker offline**, kể cả phép kiểm tra -n dùng để quyết định sửa. Tài liệu e2fsck nêu ngoại lệ đọc không ghi rất hẹp, nhưng kết quả trên filesystem đang mount vẫn không có giá trị như kiểm tra offline. Không dùng ngoại lệ đó để chẩn đoán volume đang phục vụ. Xem [e2fsck](https://man7.org/linux/man-pages/man8/e2fsck.8.html).

### 6.1. Những trạng thái chưa đủ

| Trạng thái | Vì sao chưa chứng minh đủ điều kiện offline? |
|---|---|
| Ứng dụng “không làm gì” | Có thể còn tiến trình nền, cache và người dùng khác. |
| Chạy sync | Yêu cầu đẩy ghi không ngăn lần ghi mới và không unmount. |
| Remount read-only | Filesystem vẫn được kernel mount; quy trình offline vẫn cần unmount. |
| Freeze filesystem | Khóa ghi tạm phục vụ tác vụ chuyên biệt, không tự thay điều kiện checker offline. |
| Không thấy mountpoint cũ | Có thể còn bind mount, mount khác hoặc namespace khác. |
| Lazy unmount | Gỡ khỏi cây tên hiện tại trước, nhưng tham chiếu có thể còn dùng. |
| Checker không cảnh báo | Công cụ có thể không nhìn thấy đầy đủ trạng thái hoặc bị dùng sai cách. |

Bài không dùng umount -l hoặc -f để “đủ điều kiện” chạy repair. Lazy unmount chờ dọn tham chiếu về sau; force có tình huống riêng như nguồn mạng mất kết nối, không là cách biến nguồn local đang sử dụng thành offline an toàn. Xem [umount](https://man7.org/linux/man-pages/man8/umount.8.html).

### 6.2. Root và nguồn hệ thống cần môi trường khác

Không cố unmount / của hệ điều hành đang vận hành rồi chạy checker từ chính nó. Với root hoặc nguồn thiết yếu, cần môi trường phục hồi/Live phù hợp, kiểm soát automount và xác định đúng hệ điều hành được sửa.

Một shell tên recovery chưa tự chứng minh root mục tiêu chưa mount. Nhiều môi trường có thể mount read-only hoặc chuyển sang ghi; phải kiểm tra trạng thái thực.

Bài thực hành chỉ dùng nguồn phụ nên không cần chuyển root, đổi initramfs, sửa GRUB hoặc buộc kiểm tra toàn bộ khi boot.

## 7. Target busy: tìm người sử dụng trước khi hành động

### 7.1. Xác nhận đúng mountpoint và các mount con

Đặt đường dẫn thật của mount nguồn phụ nếu nó đang mount:

```bash
mount_dir='<MOUNTPOINT_THAT_CUA_EXT4_PHU>'
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,OPTIONS
findmnt --submounts --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE
```

Nếu không tìm thấy đúng mountpoint, không tiếp tục dùng nó cho truy vấn tiến trình theo filesystem. Đối chiếu lại với cây mount.

Mount con, bind mount và nhiều điểm mount cùng nguồn cần được xử lý có kế hoạch. Bài không dùng recursive/all-targets unmount để tự tháo mọi thứ.

### 7.2. Đọc tiến trình liên quan, không gửi tín hiệu hàng loạt

Rời thư mục đó trong shell hiện tại và xem người dùng nguồn:

```bash
cd /
sudo fuser --verbose --mount --ismountpoint "$mount_dir"
```

Lệnh không có --kill; chỉ giúp nhận diện. Các dấu truy cập có thể chỉ working directory, file đang mở, executable hoặc vùng mmap. Tùy chọn --ismountpoint giới hạn truy vấn vào một mountpoint thật, theo [fuser](https://man7.org/linux/man-pages/man1/fuser.1.html).

Những tác nhân thường gặp:

- Shell khác đang cd vào volume.
- Trình soạn thảo, trình quản lý tệp hoặc terminal đang giữ file/thư mục.
- Backup/indexer/antivirus hoặc dịch vụ ứng dụng.
- Container, bind mount hoặc mount namespace riêng.
- Swapfile nằm trên filesystem.
- Mount con chưa được xử lý.

Dừng dịch vụ bằng cơ chế quản lý của nó và theo kế hoạch của chủ sở hữu; đóng tệp và shell có liên quan. Không tự kill mọi PID, không thêm fuser -k, không tắt toàn bộ container chỉ vì một lệnh busy.

Không có PID từ fuser chưa đủ kết luận nguồn không dùng: quyền và namespace có thể giới hạn điều công cụ thấy. Nguồn phục vụ container hoặc mount namespace khác cần người quản trị host xác minh và cô lập đúng phạm vi; bài không coi một truy vấn trong container là bằng chứng toàn host.

Nếu nguồn chứa swapfile đang active, phải có kế hoạch dừng/chuyển swap phù hợp với tài nguyên trước khi unmount. Bài yêu cầu nguồn phụ không dùng swap, nên phát hiện trường hợp này là điều kiện dừng diễn tập, không là yêu cầu chạy swapoff hàng loạt.

## 8. Thực hiện và xác minh unmount

### 8.1. Dừng người dùng nguồn và ngăn tự mount lại

Chỉ tiếp tục khi nguồn là filesystem phụ của bài, các hoạt động liên quan đã dừng và không có mount con/bind mount ngoài kế hoạch. Đóng trình quản lý tệp có thể tự truy cập ổ; nếu nguồn do automount hoặc dịch vụ quản lý, phải có cách giữ nó offline trong cả thời gian kiểm tra.

Nếu không thể kiểm soát việc nguồn bị mount trở lại, chưa chạy checker. Không có một khoảng thời gian ngắn “vừa unmount xong” đủ thay việc cô lập nguồn.

Trước thao tác, ghi lại thông tin nhận diện:

```bash
expected_uuid=$(sudo blkid -p -s UUID -o value "$source_node")
source_id=$(lsblk -dn -o MAJ:MIN "$source_node")
printf 'Nguon: %s\nUUID: %s\nMAJ:MIN: %s\n'   "$source_node" "$expected_uuid" "$source_id"

findmnt --source "$source_node" -o SOURCE,TARGET,FSTYPE,OPTIONS
findmnt --source "$source_id" -o SOURCE,TARGET,FSTYPE,OPTIONS
```

UUID và MAJ:MIN không được rỗng. Đối chiếu với ghi nhận ban đầu. MAJ:MIN nhận diện block device ở phiên hiện tại, không phải tên bền vững qua reboot hay tháo/gắn lại.

Một filesystem có thể gắn nhiều nơi. Nếu có nhiều dòng, cần xử lý từng điểm mount theo kế hoạch thay vì chỉ tháo mount_dir rồi mặc định xong.

### 8.2. Unmount đúng target

Với nguồn chỉ mount ở điểm thực hành đã xác minh:

```bash
sudo umount "$mount_dir"
umount_rc=$?
printf 'umount rc=%s\n' "$umount_rc"
```

Chỉ đi tiếp khi thao tác thành công. Nếu busy, quay về đọc người dùng và phụ thuộc; không thêm -l, -f hoặc -a. Nếu lệnh báo không mount, đọc trạng thái lại thay vì coi đó là một lần unmount thành công đã được kiểm chứng.

Nếu nguồn đã offline từ đầu, không cần mount lên chỉ để unmount. Bỏ qua thao tác trên nhưng vẫn thực hiện các bước xác minh tiếp theo.

### 8.3. Xác minh cả target lẫn source

```bash
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,OPTIONS
findmnt --source "$source_node" -o SOURCE,TARGET,FSTYPE,OPTIONS
findmnt --source "$source_id" -o SOURCE,TARGET,FSTYPE,OPTIONS
lsblk -o NAME,PATH,TYPE,FSTYPE,UUID,MOUNTPOINTS "$source_node"
```

Các truy vấn mount không được còn chỉ ra filesystem mục tiêu đang mount. Nếu nguồn offline từ đầu và chưa đặt mount_dir, bỏ truy vấn target, nhưng vẫn đọc toàn bộ các mount từ source và cây thiết bị.

Findmnt có thể trả mã khác 0 khi không tìm thấy; phải phân biệt với lỗi cú pháp, thiếu quyền hoặc lỗi truy vấn bằng thông báo. Đọc thêm bảng đầy đủ nếu kết quả chưa rõ:

```bash
findmnt -o MAJ:MIN,SOURCE,TARGET,FSTYPE,OPTIONS
```

Trong phạm vi VM đơn giản của bài, xác nhận không còn mount nào của nguồn và không có người dùng block device trực tiếp. Trong môi trường namespace/container phức tạp, kết quả hiện tại chỉ mô tả phạm vi bạn nhìn thấy; cần xác minh ở host và các namespace liên quan trước khi tuyên bố nguồn offline.

Không suy ra offline toàn hệ thống từ việc một thư mục trống hoặc một đường mount biến mất.

### 8.4. Đọc lại định danh ngay trước checker

```bash
sudo blkid -p "$source_node"
current_uuid=$(sudo blkid -p -s UUID -o value "$source_node")
printf 'Du kien: %s\nHien tai: %s\n' "$expected_uuid" "$current_uuid"
test "$current_uuid" = "$expected_uuid"
```

Đồng thời đối chiếu kiểu vẫn là ext4 và nguồn không bị thay đổi thiết bị. Nếu khác, dừng. Không chọn checker dựa vào biến cũ đã mất liên hệ với trạng thái thật.

## 9. Kiểm tra ext4 không ghi trước

### 9.1. Chọn công cụ và ghi toàn bộ kết quả

Kiểm tra công cụ:

```bash
command -v e2fsck
e2fsck -V
```

Cần phiên bản hiểu các feature của filesystem. Nếu báo unsupported feature, đây là lý do tìm môi trường/công cụ tương thích, không phải lý do tắt feature hoặc ép sửa.

Sau khi tất cả điều kiện offline đạt, tạo log riêng ở report_dir ngoài nguồn:

```bash
check_log="$report_dir/e2fsck-check.txt"
test ! -e "$check_log"

sudo e2fsck -f -n "$source_node" >"$check_log" 2>&1
check_rc=$?
printf 'e2fsck check rc=%s\n' "$check_rc"
cat -- "$check_log"
```

Chỉ chạy lệnh kiểm tra khi test cho thấy log chưa tồn tại, report_dir đúng và không nằm trên nguồn. Không ghi đè log cũ; chọn tên mới cho lần tiếp theo.

-f yêu cầu kiểm tra cả khi filesystem có vẻ clean; -n mở theo chế độ chỉ đọc và trả lời không với các đề nghị sửa. Không thêm -c, -l hoặc -L vào phép thử này. Các lựa chọn của e2fsck được mô tả trong [man page e2fsprogs](https://manpages.debian.org/bookworm/e2fsprogs/e2fsck.8.en.html).

Lưu mã ngay sau checker, trước cat hoặc printf khác. Nếu dùng pipeline qua tee, mã mặc định có thể là của tee; ví dụ trên tránh pipeline để người học không báo nhầm.

Mã trả về phải đi kèm đầu ra chứng minh checker thực sự chạy. Lỗi sudo, đường dẫn log không ghi được hoặc chương trình không tồn tại không phải kết quả kiểm tra filesystem.

### 9.2. Hiểu điều đã quan sát

Đọc banner nguồn, các pass kiểm tra, cảnh báo và dòng kết luận. Với ext4 sạch đã chuẩn bị đúng, kết quả không có lỗi và mã 0 là điều mong đợi; không cần chạy repair.

Nếu phát hiện lỗi mà -n từ chối sửa, lỗi còn lại là kết quả đúng của nhánh kiểm tra không ghi. Không đổi thành “không thể sửa” chỉ vì checker chưa được phép ghi.

Nếu nguồn có journal cần recovery, chế độ không ghi có thể không replay được journal và đưa ra cảnh báo hoặc trạng thái chưa phản ánh kết quả sau replay. Đây là dữ kiện cần phân tích trong kế hoạch xử lý, không phải lý do tự động chuyển sang -y.

Một lượt metadata check không kiểm tra nội dung nghiệp vụ của mọi tệp và không chứng nhận thiết bị vật lý khỏe mạnh. Không chạy thêm badblocks hoặc stress ghi như bước mặc định.

## 10. Đọc mã thoát ext4 theo bit điều kiện

Mã e2fsck có thể kết hợp các điều kiện. Đọc thông báo cùng mã, không chỉ thử xem “khác 0 hay không”.

| Giá trị bit | Ý nghĩa được tài liệu nêu | Cách xử lý trong bài |
|---|---|---|
| 0 | Không phát hiện lỗi theo phép kiểm tra đã thực hiện. | Ghi nhận phạm vi; chưa chứng minh mọi nội dung tệp đúng. |
| 1 | Đã sửa lỗi filesystem. | Cần xác minh sau sửa; không nhầm với thất bại chỉ vì khác 0. |
| 2 | Đã sửa, hệ thống cần reboot. | Dừng bước mount/khôi phục dịch vụ và xử lý theo kế hoạch phục hồi; không tự reboot máy. |
| 4 | Vẫn còn lỗi chưa sửa. | Chưa đưa nguồn vào phục vụ; đọc log và chọn bước tiếp có căn cứ. |
| 8 | Lỗi vận hành công cụ. | Kiểm tra I/O, nguồn và môi trường; không kết luận cấu trúc đã sạch. |
| 16 | Sai cách gọi hoặc cú pháp. | Sửa cách gọi có kiểm soát; chưa có kết quả kiểm tra hợp lệ. |
| 32 | Người dùng hủy kiểm tra. | Ghi chưa hoàn tất; không báo đạt. |
| 128 | Lỗi thư viện dùng chung. | Sửa môi trường công cụ, không sửa filesystem theo suy đoán. |

Ví dụ 5 là 1+4: có sửa nhưng còn lỗi. Ví dụ 3 gồm 1+2: không được hiểu là “lỗi số 3 không biết”. Ý nghĩa mã được mô tả trong [e2fsck — Exit code](https://man7.org/linux/man-pages/man8/e2fsck.8.html).

Trong nhánh -n, không mong đợi sửa thật. Nếu log hoặc mã cho thấy điều trái với lệnh dự kiến, xem lại đúng công cụ, tham số và đường log; không bỏ qua vì chỉ muốn có mã đẹp.

Không áp bảng e2fsck cho mọi checker. Xfs_repair, btrfs check, fsck.fat và fsck.exfat có quy tắc riêng; cùng số 2 có thể mang ý nghĩa khác.

## 11. Sửa ext4 tương tác khi thật sự cần

### 11.1. Điều kiện trước khi cho ghi

Chỉ chọn nhánh này nếu nguồn ext4 phụ có lỗi cần xử lý, đã giữ backup/dữ liệu thử, không có nghi vấn I/O chưa giải quyết và vẫn offline hoàn toàn.

Trước repair, kiểm tra lại:

1. Đúng UUID, kiểu, dung lượng và block device.
2. Không còn mount, swapfile hay tiến trình/lớp trên dùng nguồn.
3. Không có tác vụ có thể tự mount lại.
4. Bản ghi kiểm tra ban đầu còn giữ ở ngoài nguồn.
5. Có đủ thời gian, nguồn điện và môi trường công cụ tương thích.
6. Người thực hiện hiểu phạm vi thay đổi được đề nghị, có quyền bảo trì nguồn đó.

Với nguồn sạch, bỏ qua repair. Không cần thao tác ghi chỉ để chứng minh rằng bạn biết lệnh.

### 11.2. Thực hiện một lần có kiểm soát

Lệnh dành cho nhánh repair đã đáp ứng các điều kiện trên:

```bash
sudo e2fsck -f "$source_node"
repair_rc=$?
printf 'e2fsck repair rc=%s\n' "$repair_rc"
```

Chạy trực tiếp ở terminal để đọc prompt. Ghi lại các đề nghị và câu trả lời theo cách bảo toàn bằng chứng của môi trường. Đừng chuyển prompt tương tác vào log khiến bạn không thấy câu hỏi.

Lệnh không có -n nên có thể ghi. Chọn câu trả lời theo thông báo cụ thể; Enter có thể chọn mặc định được trình bày, không phải lúc nào cũng đồng nghĩa không sửa. Nếu không hiểu một đề nghị, dừng nhánh xử lý và giữ dữ liệu để phân tích thay vì trả lời yes hàng loạt.

-p là chế độ tự sửa các trường hợp công cụ xem là có thể xử lý tự động; nó vẫn ghi và có thể dừng với lỗi cần người quản trị. -y trả lời yes cho mọi câu hỏi, không làm phép sửa an toàn hơn. Bài không dùng các chế độ này làm mặc định.

Không chạy đồng thời nhiều checker lên cùng nguồn, không mount nguồn để xem tệp trong lúc repair và không sửa tầng phân vùng/LVM khi checker đang chạy.

### 11.3. Lỗi nặng không được xử lý bằng cách thử mọi tùy chọn

Nếu báo superblock hỏng, không đoán một số superblock dự phòng từ hướng dẫn khác. Vị trí phụ thuộc layout thật. Nếu công cụ không nhận dạng được filesystem, kiểm tra nhầm lớp và lỗi đọc trước khi quy kết metadata.

Undo file của công cụ không phải backup toàn bộ dữ liệu hoặc bảo hiểm mất điện. Không thêm một tùy chọn tạo undo rồi bỏ điều kiện backup/offline.

Nếu mất kết nối, mất điện hoặc checker bị hủy, giữ nguồn offline và ghi nhận công việc chưa hoàn tất. Không đưa dịch vụ chạy lại vì một phần đầu ra từng có chữ corrected.

## 12. Xác minh sau sửa trước khi dùng lại

### 12.1. Kiểm tra cấu trúc lần nữa khi nguồn vẫn offline

Sau repair hoàn tất, đọc mã và mọi cảnh báo. Nếu có bit lỗi còn lại, lỗi vận hành hoặc yêu cầu reboot, chưa chuyển sang mount theo bài.

Với kết quả cho phép tiếp tục theo kế hoạch, xác minh nguồn vẫn không mount rồi chạy một lần kiểm tra không ghi:

```bash
verify_log="$report_dir/e2fsck-after.txt"
test ! -e "$verify_log"

sudo e2fsck -f -n "$source_node" >"$verify_log" 2>&1
verify_rc=$?
printf 'e2fsck after rc=%s\n' "$verify_rc"
cat -- "$verify_log"
```

Không lặp repair vô hạn nếu lỗi vẫn xuất hiện. So hai log và xem nguyên nhân ở storage hoặc cấu trúc chưa được xử lý; chuyển sang phục hồi trên bản sao hoặc khôi phục backup khi phù hợp.

### 12.2. Mount kiểm chứng trong phạm vi phụ đã kiểm soát

Chỉ sau khi nguồn đạt tiêu chí cấu trúc, không có I/O error chưa giải quyết và kế hoạch cho phép truy cập, tạo một target mới rỗng ngoài các mount khác:

```bash
validation_dir="$report_dir/validation-mount"
test ! -e "$validation_dir"
mkdir -- "$validation_dir"
```

Tiếp tục khi thư mục mới đúng vị trí, rỗng và chưa mount. Phép mount này dành cho nguồn thử đã kiểm tra, không phải nguồn cần bảo toàn tuyệt đối nguyên trạng:

```bash
sudo mount -t ext4 -o ro "$source_node" "$validation_dir"
findmnt --mountpoint "$validation_dir" -o SOURCE,TARGET,FSTYPE,UUID,OPTIONS
```

Đối chiếu source, UUID và tùy chọn ro. Không chỉ nhìn thư mục tồn tại.

**Read-only mount không bảo đảm tuyệt đối không có ghi nền trên nguồn**: ext4 có thể cần replay journal tùy trạng thái và tùy chọn. Noload/norecovery có hành vi riêng và bỏ replay có thể để cấu trúc chưa nhất quán. Vì vậy không đưa một lệnh mount chung vào quy trình bảo toàn chứng cứ hoặc nguồn đang hỏng; phải dùng môi trường/phương án chuyên biệt. Xem [tùy chọn recovery của ext4](https://man7.org/linux/man-pages/man5/ext4.5.html).

### 12.3. Xác minh dữ liệu và ứng dụng

Trong mount kiểm chứng, kiểm tra những tệp đã biết:

- Tệp cần thiết có còn không và đọc được không?
- Kích thước, checksum hoặc bản đối chiếu tin cậy có khớp không?
- Ownership, mode, ACL và liên kết có đúng nhu cầu không?
- Có đối tượng được phục hồi vào lost+found cần nhận diện không?
- Ứng dụng có bước kiểm tra/khôi phục riêng nào trước khi cho ghi lại?

Không xóa lost+found hoặc tệp không nhận ra để làm cây dữ liệu “gọn”. Một đối tượng tìm lại được tên không có nghĩa nội dung đã nguyên vẹn.

Sau kiểm chứng, dừng truy cập rồi:

```bash
sudo umount "$validation_dir"
findmnt --mountpoint "$validation_dir"
```

Nếu kết thúc bài với nguồn offline, ghi rõ trạng thái đó. Nếu đưa nguồn về mount vận hành, phải dùng cấu hình đã được xác minh và chỉ khởi động lại dịch vụ khi dữ liệu/ứng dụng đạt yêu cầu. Bài không tự sửa fstab hoặc khởi động mọi dịch vụ.

Phân biệt ba kết luận: checker không còn lỗi cấu trúc; tệp đã đối chiếu đọc đúng; ứng dụng vượt kiểm tra nghiệp vụ. Một kết luận không tự bao gồm hai kết luận còn lại.

## 13. XFS: phân biệt kiểm tra offline và replay log

Các lệnh trong phần này là nhánh thay thế, chỉ dành cho nguồn **đã được xác minh là XFS**, không chạy lên ext4 của bài.

### 13.1. Fsck trả 0 chưa chứng minh đã quét XFS

Trong quy trình phổ biến, fsck.xfs có thể chỉ thoát thành công vì XFS thực hiện recovery log khi mount; công cụ kiểm tra/sửa cấu trúc offline là xfs_repair. Hành vi tích hợp boot có thể thay đổi theo phiên bản hoặc cấu hình, nên phải đọc công cụ đang cài và log thật. Xem [fsck.xfs](https://manpages.debian.org/bookworm/xfsprogs/fsck.xfs.8.en.html).

Không ghi báo cáo “XFS đã kiểm tra đầy đủ” chỉ vì gọi front-end fsck và nhận mã 0.

### 13.2. Kiểm tra không sửa vẫn cần nguồn offline

Với nguồn XFS đã unmount, không còn người dùng và có phương án bảo toàn:

```bash
xfs_node='<BLOCK_DEVICE_CHUA_XFS_DA_XAC_NHAN>'
sudo xfs_repair -n "$xfs_node"
xfs_check_rc=$?
printf 'xfs_repair -n rc=%s\n' "$xfs_check_rc"
```

-n là no-modify, đọc và báo các việc dự kiến sửa. Không dùng các tùy chọn bỏ qua điều kiện mount. Nguồn có external log hoặc realtime device cần nhận diện đầy đủ các thành phần, không chỉ một thiết bị nhìn giống phân vùng dữ liệu.

Nếu kế hoạch cho phép sửa XFS sau chẩn đoán, lệnh cơ bản là xfs_repair trên đúng nguồn offline không có -n. Đây là một thao tác ghi, cần backup và đọc toàn bộ kết quả; không phải bước bắt buộc sau mọi lần -n.

Các điều kiện và giới hạn được nêu trong [xfs_repair](https://manpages.debian.org/bookworm/xfsprogs/xfs_repair.8.en.html). Không dùng bảng mã e2fsck để giải nghĩa mã của XFS.

### 13.3. Dirty log không được “chữa” bằng tùy chọn xóa log mặc định

Xfs_repair không replay dirty log như kernel. Công cụ có thể yêu cầu mount rồi unmount để replay, nhưng mount recovery là thao tác có thể ghi thay đổi và chỉ được làm sau khi đã bảo toàn nguồn, xử lý lỗi storage và xác định đúng quy trình.

Không chuyển trực tiếp từ “dirty log” sang xfs_repair -L. -L xóa log và có thể làm mất các thay đổi metadata/tệp; đây không phải tùy chọn “sửa mạnh hơn” dùng thử. Nếu log không replay được, cần quyết định phục hồi có căn cứ. Xem [cảnh báo dirty log của xfs_repair](https://man7.org/linux/man-pages/man8/xfs_repair.8.html).

Với XFS hỏng trên nguồn duy nhất, không lặp mount/repair/xóa log theo các hướng dẫn rời rạc. Giữ nguồn, log và thông tin công cụ để chọn kế hoạch phục hồi trên bản sao khi phù hợp.

## 14. Btrfs: check cấu trúc khác scrub checksum

### 14.1. Btrfs check là nhánh offline có phạm vi toàn filesystem

Với filesystem Btrfs đã xác định đúng các thiết bị thành viên và đã unmount ở mọi nơi liên quan:

```bash
btrfs_member='<THIET_BI_THANH_VIEN_BTRFS_DA_XAC_NHAN>'
sudo btrfs check --readonly "$btrfs_member"
btrfs_check_rc=$?
printf 'btrfs check rc=%s\n' "$btrfs_check_rc"
```

--readonly nêu rõ không cho phép repair. Btrfs check có thể tìm các thành viên khác thuộc cùng filesystem; không coi đối số một device là giới hạn kiểm tra một phần độc lập.

Không thêm --force để vượt trạng thái mount. Kiểm tra cấu trúc có thể cần nhiều RAM và thời gian, nên phải chuẩn bị tài nguyên trước. Không chạy đồng thời với balance/replace đang thay đổi nguồn.

Btrfs check --repair không phải bước tiếp theo tự động khi thấy lỗi. Tài liệu yêu cầu chỉ dùng với hướng dẫn của người có kinh nghiệm phù hợp; một phép sửa không xử lý được mọi dạng hỏng. Xem [btrfs-check](https://btrfs.readthedocs.io/en/latest/btrfs-check.html).

### 14.2. Scrub là một loại kiểm tra online khác

Scrub thực hiện trên Btrfs đang mount để đọc dữ liệu/metadata và xác minh checksum trong phạm vi được hỗ trợ. Khi có bản sao đúng theo profile phù hợp, scrub đọc/ghi có thể sửa bằng bản sao đó. Nếu chỉ có một bản data hỏng, checksum không tự tái tạo dữ liệu.

Đọc trạng thái scrub hiện có, nếu môi trường đã tổ chức tác vụ đó:

```bash
btrfs_mount='<MOUNTPOINT_BTRFS_DA_XAC_NHAN>'
sudo btrfs scrub status "$btrfs_mount"
```

Lệnh status chỉ đọc trạng thái, không bắt đầu scrub mới. Nếu chưa từng chạy scrub, chưa có kết quả để báo đạt.

Bắt đầu scrub là tác vụ bảo trì tạo I/O đáng kể và có thể sửa dữ liệu từ bản sao; cần lịch và phạm vi riêng. Đừng gọi nó là “fsck không ghi”. Ngay cả chế độ scrub read-only trên filesystem mount read-write cũng có thể phát sinh một số ghi nội bộ theo cơ chế triển khai. Dữ liệu NOCOW/NODATASUM có giới hạn bảo vệ checksum. Các điểm này được nêu trong [btrfs-scrub](https://btrfs.readthedocs.io/en/latest/btrfs-scrub.html).

Phân biệt:

| Nhu cầu | Công cụ/phạm vi |
|---|---|
| Đọc trạng thái scrub đã có | Scrub status; không khởi chạy quét. |
| Kiểm tra checksum khi volume đang phục vụ | Scrub theo kế hoạch online và profile thực. |
| Kiểm tra quan hệ/cấu trúc filesystem | Btrfs check trong điều kiện offline của bài. |
| Phục hồi cấu trúc hỏng | Quy trình chuyên biệt; không tự thêm --repair. |

Scrub không thay thế mọi kiểm tra cấu trúc; check thông thường cũng không đồng nghĩa mọi nội dung tệp được checksum. Báo đúng công cụ, tùy chọn và điều đã kiểm chứng.

## 15. FAT và exFAT: dùng đúng checker trên nguồn đã unmount

Desktop có thể tự mount lại USB khi bạn mở trình quản lý tệp. Trước checker, giữ thiết bị offline và đối chiếu đúng phân vùng chứa filesystem, không chọn cả đĩa chỉ vì nó cùng tên.

### 15.1. FAT12/FAT16/FAT32

Sau khi xác minh nguồn FAT và unmount:

```bash
fat_node='<BLOCK_DEVICE_CHUA_FAT_DA_XAC_NHAN>'
sudo fsck.fat -n "$fat_node"
fat_rc=$?
printf 'fsck.fat -n rc=%s\n' "$fat_rc"
```

-n kiểm tra không ghi. Nếu cần repair, chế độ tương tác -r là nhánh riêng sau backup và đọc kết quả; đừng bỏ -n rồi coi đó vẫn là phép kiểm tra chỉ đọc. Việc sửa có thể thay chuỗi cluster, cắt tệp hoặc xử lý các tham chiếu hỏng, theo [fsck.fat](https://man7.org/linux/man-pages/man8/fsck.fat.8.html).

Không mang ý nghĩa -r của e2fsck sang fsck.fat. Các tùy chọn cùng chữ không bảo đảm cùng hành vi.

### 15.2. ExFAT

Với nguồn exFAT và công cụ exfatprogs tương thích:

```bash
exfat_node='<BLOCK_DEVICE_CHUA_EXFAT_DA_XAC_NHAN>'
sudo fsck.exfat -n "$exfat_node"
exfat_rc=$?
printf 'fsck.exfat -n rc=%s\n' "$exfat_rc"
```

-n kiểm tra mà không thử sửa; -r là chế độ sửa tương tác trong phiên bản hỗ trợ. Chỉ chuyển nhánh sau khi đã bảo toàn dữ liệu và hiểu ảnh hưởng có thể có lên directory entry, bitmap và chuỗi cluster. Xem [fsck.exfat](https://manpages.debian.org/bookworm/exfatprogs/fsck.exfat.8.en.html).

Không chạy fsck.fat lên exFAT vì cùng có chữ FAT. Không format lại USB khi mục tiêu là khôi phục dữ liệu; format tạo cấu trúc mới, không phải repair bảo toàn dữ liệu cũ.

### 15.3. Kiểm tra sau sửa

Vẫn cần chạy phép kiểm tra sau theo đúng công cụ, đọc lại tệp quan trọng, đối chiếu checksum/backup và tháo thiết bị thành công trước khi rút. Một directory entry hợp lệ không chứng minh video hoặc archive bên trong giải nén được.

Nếu nguồn còn báo lỗi sau khi sửa hoặc liên tục mất kết nối, dừng việc dùng lại và xử lý tầng thiết bị. Không dùng số lần chạy fsck như một cách thay thế xác định nguyên nhân.

## 16. Root, boot và môi trường phục hồi

### 16.1. Khi không thể giữ nguồn offline trong hệ đang chạy

Nguồn root, /usr, volume ứng dụng quan trọng hoặc filesystem được nhiều namespace sử dụng có thể không phù hợp bảo trì ngay trong phiên hiện tại. Cần một cửa sổ bảo trì và môi trường cho phép mọi lớp phía trên ngừng sử dụng.

Với Live/recovery:

1. Xác định đúng máy/VM và hệ điều hành được sửa.
2. Đọc cây thiết bị, UUID, kiểu và lớp mã hóa/LVM/RAID.
3. Kiểm tra môi trường có tự mount target hay không.
4. Bảo toàn dữ liệu và xác định công cụ hiểu feature nguồn.
5. Giữ target unmount trong toàn thời gian checker offline.
6. Xác minh dữ liệu và kế hoạch boot trước khi cho hệ thống trở lại.

Filesystem / của môi trường Live khác root của hệ điều hành đã cài. Không lấy /dev/sda1 mặc định hoặc sửa /etc/fstab của Live rồi cho rằng đã sửa hệ được cài.

Nếu phải mở LUKS hoặc kích hoạt LVM, việc đó chỉ cung cấp lớp block; không bắt buộc mount filesystem để chạy checker offline. Đừng đóng nhầm mapping hoặc volume group của môi trường đang dùng.

### 16.2. Kiểm tra lúc boot có cơ chế điều phối riêng

Trên Ubuntu dùng systemd, các unit fsck và checker cụ thể phối hợp với fstab/initramfs. Trường passno dương có vai trò trong việc chọn kiểm tra các nguồn được mount lúc boot; checker vẫn quyết định cần quét hay chỉ recovery theo trạng thái/kiểu.

Lỗi chưa sửa hoặc yêu cầu reboot có thể khiến boot chuyển trạng thái phục hồi tùy loại nguồn và dependency. Không sửa passno thành 0 chỉ để làm máy bỏ qua lỗi, và không thay policy nofail để che một lỗi dữ liệu chưa xử lý. Xem [systemd-fsck 255](https://www.freedesktop.org/software/systemd/man/255/systemd-fsck@.service.html).

Bài không yêu cầu tạo /forcefsck hoặc thêm tham số kernel để buộc mọi filesystem được xử lý. Lựa chọn kiểm tra nguồn nào, bằng công cụ nào và ở giai đoạn nào phải gắn với kế hoạch phục hồi cụ thể.

## 17. Bảng dừng và bước tiếp theo

| Quan sát | Việc cần làm trước khi tiếp tục |
|---|---|
| Nguồn/UUID/kiểu khác dự kiến | Đối chiếu lại, chưa chạy checker sửa. |
| Source vẫn có một mount khác | Xác định người dùng và tháo theo kế hoạch; chưa offline. |
| Target biến mất sau lazy unmount | Chưa coi đủ điều kiện; tham chiếu có thể còn sống. |
| Fuser không in PID nhưng umount vẫn busy | Xem mount con, swapfile, namespace, quyền và tác vụ hệ thống. |
| E2fsck -n báo lỗi trên nguồn đang mount | Kết quả không thay phép kiểm tra offline; sửa điều kiện trước. |
| E2fsck -n cảnh báo journal cần recovery | Phân tích log và kế hoạch replay/sửa sau bảo toàn; không tự dùng -y. |
| E2fsck trả 1 sau sửa | Ghi đã sửa, rồi xác minh cấu trúc và dữ liệu. |
| E2fsck trả 5 | Có sửa nhưng còn lỗi; chưa cho phục vụ. |
| Công cụ không hỗ trợ feature | Tìm môi trường tương thích; không tắt feature theo suy đoán. |
| XFS dirty log | Xử lý replay/phục hồi theo kế hoạch, không xóa log mặc định. |
| Btrfs check thấy lỗi | Giữ nguồn, log và dữ liệu; không thêm --repair máy móc. |
| I/O error tiếp tục xuất hiện | Ưu tiên bảo toàn nguồn và xử lý storage trước nhiều lượt repair. |
| Checker sạch nhưng ứng dụng lỗi | Kiểm tra nội dung/nghiệp vụ, quyền và phục hồi ứng dụng. |
| Repair bị gián đoạn | Giữ nguồn offline, ghi chưa hoàn tất và đánh giá lại. |

Không có một tùy chọn ép sửa chung xử lý tất cả các hàng trong bảng. Tiêu chí dừng là một phần của kỹ năng chẩn đoán, không phải thất bại của bài.

## 18. Mẫu báo cáo thực hành

```text
Môi trường:
- Ubuntu/kernel/công cụ và phiên bản:
- Console/phương án phục hồi:
- Nguồn là dữ liệu thử hay có backup độc lập:
- Nơi giữ log ngoài nguồn:

Nhận diện:
- Block device thực chứa filesystem:
- Các lớp cha/con:
- Kiểu, UUID, dung lượng:
- Mountpoint trước bảo trì:
- Các mount/bind/namespace liên quan đã xác minh:

Offline:
- Người sử dụng/phụ thuộc đã dừng:
- Lệnh unmount và mã trả về:
- Bằng chứng không còn mount từ source/MAJ:MIN:
- Cách ngăn tự mount lại:
- Giới hạn quan sát nếu có:

Kiểm tra/sửa:
- Lệnh kiểm tra ban đầu và log:
- Mã trả về, thông báo chính:
- Đã repair hay bỏ qua vì nguồn sạch:
- Nếu repair: lệnh, câu trả lời/chỉnh sửa quan trọng, mã:
- Kiểm tra offline sau sửa:
- Lỗi/cảnh báo còn lại:

Xác minh và kết thúc:
- Đã mount kiểm chứng hay vẫn để offline:
- Nguồn/UUID/tùy chọn thực tế:
- Tệp/checksum/quyền/ứng dụng đã đối chiếu:
- Điều chưa thử:
- Trạng thái cuối của mount và dịch vụ:
- Người chịu trách nhiệm bước tiếp:
```

Ví dụ kết luận có phạm vi:

> Ext4 phụ được xác định bằng UUID và cây thiết bị. Sau unmount bình thường, không còn mount từ nguồn trong phạm vi VM đã kiểm soát. E2fsck -f -n hoàn tất với mã 0, không thực hiện repair. Chưa kiểm thử khôi phục backup hoặc tính đúng nghiệp vụ của mọi tệp. Nguồn được giữ offline khi kết thúc.

Chỉ dùng kết luận này nếu đúng thao tác và kết quả thật. Nếu chưa có nguồn phù hợp, có thể hoàn thành phần phân tích tình huống nhưng phải ghi phần thực hành checker chưa thực hiện; không dùng đầu ra giả.

## 19. Bài tập tự kiểm tra

Các dữ kiện sau độc lập, không phải lệnh phải chạy trên máy của bạn.

1. /dev/sdb1 được nhận diện crypto_LUKS; /dev/mapper/data_secure chứa ext4. Cần kiểm tra ext4 thì nhắm checker vào đâu? Vì sao không chạy trên sdb1?
2. /srv/data được remount read-only nhưng vẫn xuất hiện trong findmnt. Có đủ điều kiện chạy repair ext4 offline chưa?
3. Bạn unmount /mnt/a thành công nhưng cùng source còn bind mount tại /srv/export. Có thể chạy e2fsck ngay không?
4. Umount báo busy; fuser cho thấy một shell có working directory trong volume. Nêu cách xử lý có phạm vi, không dùng kill hàng loạt.
5. Một người dùng umount -l; target không còn trong cây mount của shell. Vì sao chưa đủ để kết luận filesystem không còn được sử dụng?
6. E2fsck -f -n chạy khi nguồn còn mount và báo lỗi. Vì sao không nên dùng kết quả đó để quyết định các câu trả lời repair?
7. Nhánh repair ext4 trả mã 1, nhánh khác trả 5. Hai trường hợp khác nhau thế nào và cần bước gì tiếp?
8. Fsck -N in một lệnh e2fsck rồi trả thành công. Điều gì đã được kiểm chứng, điều gì chưa?
9. Fsck.xfs thoát 0 trong quy trình thông thường. Có thể ghi XFS đã được quét cấu trúc đầy đủ không? Công cụ nào cần hiểu?
10. Xfs_repair báo dirty log. Vì sao không tự thêm -L?
11. Btrfs một bản data không có bản sao đúng bị lỗi checksum. Scrub có chắc sửa được không? Vì sao khác btrfs check?
12. Sau khi e2fsck không còn lỗi cấu trúc, một archive vẫn không giải nén được. Đây có mâu thuẫn không? Nêu bước xác minh còn thiếu.
13. VM liên tục báo I/O error trong lúc đọc. Có nên lặp repair đến khi mã về 0 không?
14. Live USB có root ở /, còn hệ Ubuntu cần sửa nằm trên một volume khác và đang được desktop automount. Những điều kiện nào phải xác minh trước checker?

## 20. Gợi ý tự đối chiếu

1. Nhắm vào block device chứa ext4 đã mở khóa, sau khi chính filesystem đó offline. Sdb1 là lớp container mã hóa; checker ext4 không sửa metadata LUKS hoặc giải mã dữ liệu để tự tìm ext4.
2. Chưa. Read-only vẫn là mount đang do kernel quản lý; quy trình offline của bài yêu cầu unmount thật và không còn người dùng/phụ thuộc.
3. Chưa. Một điểm mount biến mất không có nghĩa mọi tham chiếu/mount của source đã hết. Phải xử lý bind mount và các namespace liên quan trong kế hoạch.
4. Cho shell đó cd ra ngoài hoặc đóng sau khi lưu công việc, dừng đúng tác vụ có liên quan rồi thử unmount bình thường. Xác minh không còn mount trước checker.
5. Lazy unmount gỡ khỏi cây tên ngay nhưng dọn tham chiếu về sau. Tiến trình còn có thể giữ nguồn; không dùng nó làm điều kiện repair offline.
6. Checker đọc thiết bị có thể thấy trạng thái đang thay đổi/cached của kernel; tài liệu không coi kết quả đó hợp lệ như quét offline. Cần sửa điều kiện chạy trước, chưa kết luận metadata thật phải sửa theo mọi dòng báo.
7. Mã 1 báo có sửa; vẫn cần kiểm tra sau và đối chiếu dữ liệu. Mã 5 gồm bit 1 và 4, tức đã sửa một phần nhưng còn lỗi; chưa đưa nguồn vào phục vụ.
8. Chỉ biết kế hoạch gọi công cụ mà front-end hiển thị. -N không thực hiện kiểm tra dữ liệu/cấu trúc; chưa có bằng chứng filesystem sạch.
9. Không. Fsck.xfs có thể là đường thoát thành công không quét; cần đọc quy trình xfs_repair, trạng thái log và phiên bản/cấu hình tích hợp thực tế.
10. -L xóa log và có thể bỏ các thay đổi chưa được replay, gây mất dữ liệu. Cần bảo toàn nguồn và chọn quy trình replay/phục hồi phù hợp thay vì ép xóa.
11. Không chắc; checksum không tạo lại bản data đúng khi không có bản sao. Scrub kiểm tra checksum online theo profile; check kiểm tra quan hệ cấu trúc offline trong quy trình của bài. Hai phép không thay thế nhau.
12. Không mâu thuẫn. Metadata nhất quán không chứng minh byte nội dung archive đúng. Cần so checksum/bản backup và kiểm tra ứng dụng; khôi phục nội dung nếu cần.
13. Không. Lỗi I/O là lý do ưu tiên bảo toàn nguồn, xác định tầng storage và phục hồi có kế hoạch; lặp sửa có thể làm tăng tác động lên thiết bị yếu.
14. Phải xác định đúng root/volume mục tiêu, kiểu và các lớp; kiểm soát automount, giữ target unmount, chuẩn bị backup và công cụ tương thích. Root của Live không phải root hệ được cài, và tên thiết bị không được đoán.

## 21. Tiêu chí hoàn thành

Bạn hoàn thành bài khi có thể:

- Nhận diện đúng lớp filesystem, source và phạm vi thiết bị.
- Loại trừ các nguyên nhân cấu hình/quyền/dung lượng trước khi quy lỗi cấu trúc.
- Giải thích và chứng minh điều kiện offline cho công cụ đã chọn.
- Xử lý busy bằng cách tìm phụ thuộc và dừng đúng phạm vi.
- Phân biệt kiểm tra không ghi, repair và phép xác minh sau.
- Đọc mã e2fsck kết hợp với log, không áp cùng bảng cho mọi checker.
- Biết khi nào phải dừng vì lỗi I/O, metadata chưa rõ hoặc cần phục hồi chuyên biệt.
- Báo rõ nguồn cuối cùng đang offline hay đã mount, dữ liệu nào đã kiểm chứng và phần nào chưa thử.

Kết quả mong muốn là một filesystem được xử lý đúng phạm vi và một báo cáo có bằng chứng. Không cần tạo lỗi hoặc chạy repair lên nguồn sạch để hoàn thành mục tiêu học tập.
