# Mở rộng hoặc thu nhỏ hệ thống tệp theo khả năng của từng loại

## 1. Mục tiêu và phạm vi

Resize filesystem là thay đổi phạm vi dung lượng mà filesystem quản lý. Nó khác với cấp thêm ổ, thay ranh giới phân vùng, tăng logical volume hoặc giảm kích thước tệp chứa image.

Sau bài này, bạn có thể:

- Phân biệt kích thước thiết bị nền với kích thước filesystem.
- Chọn quy trình grow/shrink phù hợp cho ext4, XFS và Btrfs.
- Giải thích thứ tự thay đổi các lớp và điều kiện online/offline.
- Thực hành tăng và thu nhỏ ext4 trên một image thử riêng.
- Kiểm chứng kích thước, mount và dữ liệu sau thay đổi.
- Nhận diện trường hợp nên di chuyển sang volume mới thay vì resize tại chỗ.

Môi trường minh họa là Ubuntu 24.04 LTS trong VM có console và quyền sudo. Tính năng thực tế phụ thuộc kernel, công cụ và feature đã bật trên filesystem. Tài liệu upstream mới hơn có thể mô tả khả năng chưa có trong bản Ubuntu đang chạy.

Thực hành dùng một **image mới được tạo riêng** với ext4, gắn qua loop device. Không thay biến loop_dev bằng đĩa thật, root, /home, swap, thành viên RAID hay volume đang có dữ liệu quan trọng.

Bài tạo filesystem chỉ trên image thử vừa nhận diện. Nó không format lại volume hiện hữu, không sửa bảng phân vùng, không chạy lvreduce và không thay kích thước root đang vận hành.

Các lệnh là ví dụ cho Bash trong VM, chạy từng bước sau khi đọc kết quả. Không ghép cả bài thành script và không thử mọi nhánh lên cùng một nguồn.

## 2. Hai kích thước và một bất biến

Gọi:

- **D** là số byte mà block device chứa filesystem cung cấp.
- **F** là phạm vi byte mà filesystem đang quản lý.
- **U** là dữ liệu/metadata đã được sử dụng theo cách tính của filesystem.

Trong mô hình một filesystem trên một block device đơn giản, cần giữ:

```text
F ≤ D
```

Dung lượng U thấp hơn mục tiêu không tự chứng minh có thể shrink đến đó. Metadata, phân bổ extent, vị trí dữ liệu, feature và phần cần để di chuyển cũng ảnh hưởng giới hạn thực.

Ví dụ một LV 100 GiB có ext4 80 GiB:

- Tăng LV lên 120 GiB chưa làm ext4 tự thành 120 GiB.
- Thu ext4 từ 80 xuống 60 GiB chưa làm LV tự còn 60 GiB.
- Giảm LV xuống 60 GiB trước khi ext4 được thu và kiểm chứng có thể cắt phần đang dùng.

Đây là mô hình đơn giản để hiểu thứ tự. Btrfs nhiều thiết bị, thin provisioning, LUKS, RAID và storage có thêm ràng buộc; không dùng một số tổng duy nhất để bỏ qua các lớp đó.

### 2.1. Công cụ đo khác nhau trả lời câu hỏi khác nhau

| Công cụ/nguồn thông tin | Chủ yếu cho biết |
|---|---|
| lsblk, blockdev --getsize64 | Block device mà kernel hiện thấy lớn bao nhiêu. |
| Công cụ của hypervisor/cloud | Đĩa/volume được nền tảng cấp bao nhiêu. |
| Công cụ phân vùng hoặc LVM | Phạm vi của lớp phân vùng/LV. |
| Dumpe2fs với ext4 offline | Block count, block size và feature của filesystem. |
| Xfs_info | Geometry/feature XFS theo nguồn đang được xem. |
| Btrfs filesystem show/usage | Thành viên, phần filesystem dùng và phân bổ data/metadata. |
| Df | Dung lượng filesystem đang mount được trình bày cho người dùng. |

Df không cho biết toàn bộ đĩa ngoài đã tăng hay chưa. Lsblk không tự chứng minh filesystem đã sử dụng phần dung lượng mới.

Dung lượng df có thể nhỏ hơn F vì metadata, phần dự trữ và cách tính. Không dùng kỳ vọng “df phải bằng đúng kích thước đĩa” để ép sửa khi thực tế các lớp đã phù hợp.

## 3. Thứ tự grow và shrink

### 3.1. Grow: cung cấp thêm chỗ trước, filesystem dùng sau

Với stack đơn giản:

```text
Tăng dung lượng đĩa/volume
          ↓
Tăng lớp phân vùng/LV/mapping liên quan
          ↓
Xác minh kernel thấy block device lớn hơn
          ↓
Grow filesystem bằng công cụ đúng loại
          ↓
Kiểm chứng mount, dung lượng và dữ liệu
```

Một lớp tăng thành công chưa có nghĩa lớp tiếp theo đã tăng. Nếu kernel vẫn thấy kích thước cũ, dừng để xử lý lớp đó; không lặp resize filesystem với tham số ép.

Trong image thực hành, các lớp tương ứng là image → loop device → ext4. Không có bảng phân vùng ở giữa, nên có thể quan sát riêng từng bước.

### 3.2. Shrink: filesystem nhường phần đuôi trước

```text
Backup, xác định khả năng và trạng thái cần thiết
          ↓
Shrink filesystem đến mục tiêu được hỗ trợ
          ↓
Kiểm chứng kích thước mới và dữ liệu
          ↓
Mới cân nhắc giảm lớp chứa theo kế hoạch riêng
          ↓
Kiểm chứng toàn bộ stack
```

Nếu filesystem không hỗ trợ shrink phù hợp, không giảm block device trước. Chuyển dữ liệu sang volume mới nhỏ hơn có thể là phương án đúng.

Trong thực hành, bài chỉ thu ext4; **giữ image và loop device ở kích thước lớn**. Điều đó hợp lệ vì F vẫn nhỏ hơn D, đồng thời giúp tách việc thu filesystem khỏi việc cắt nguồn chứa.

### 3.3. “Có thể mở rộng” không đồng nghĩa “có thể thu nhỏ”

Grow thường bổ sung không gian ở ngoài phạm vi cũ; shrink phải bảo đảm không còn cấu trúc/dữ liệu nằm ngoài ranh giới mới. Hai thao tác có điều kiện và mức rủi ro khác nhau.

Không dùng kinh nghiệm grow online của ext4 để suy ra shrink ext4 cũng online. Không đổi tên xfs_growfs thành một lệnh shrink tưởng tượng.

## 4. Bảng khả năng theo nền thực hành

| Loại | Grow thông thường | Shrink trong phạm vi bài | Đối số cần phân biệt |
|---|---|---|---|
| ext4 | Online nếu kernel/feature hỗ trợ; cũng có quy trình offline. | Offline, sau kiểm tra filesystem và với mục tiêu khả thi. | Resize2fs thường nhận block device. |
| XFS | Grow filesystem đang mount, sau khi nguồn nền đã lớn hơn. | Không lập kế hoạch dựa vào shrink tại chỗ trên nền Ubuntu 24.04 của bài. | Xfs_growfs thường dùng mountpoint; kích thước -D là block. |
| Btrfs | Quy trình mounted filesystem được hỗ trợ trên nền bài. | Có thể shrink mounted filesystem theo khả năng và phân bổ thực. | Btrfs filesystem resize nhận path và có thể chỉ rõ devid. |
| FAT12/16/32 | Khả năng tùy công cụ chuyên biệt và layout. | Không có một lệnh resize chung của bộ mkfs/fsck FAT để áp tự động. | Đừng nhầm FAT32 với exFAT. |
| exFAT | Phải kiểm tra công cụ hỗ trợ cụ thể. | Bài ưu tiên di chuyển/backup-restore nếu không có quy trình resize được xác nhận. | Mkfs.exfat tạo mới; fsck.exfat kiểm tra/sửa, không thay cho resize. |

Bảng là điểm bắt đầu, không phải tuyên bố mọi phiên bản trong tương lai đều giống nhau. Với XFS, tài liệu mới có thể mô tả shrink giới hạn trong một allocation group cuối; không suy ra hỗ trợ thu nhỏ tùy ý trên kernel/xfsprogs cũ. Xem [xfs_growfs upstream](https://man7.org/linux/man-pages/man8/xfs_growfs.8.html).

Với ext4, khả năng online/offline và việc resize không tự chỉnh phân vùng được nêu trong [resize2fs Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man8/resize2fs.8.html). Với Btrfs, đọc [filesystem resize](https://manpages.debian.org/bookworm/btrfs-progs/btrfs-filesystem.8.en.html) cùng man page trên máy.

## 5. Chuẩn bị một thay đổi có thể kiểm chứng

### 5.1. Ghi rõ mục tiêu bằng đơn vị

Phân biệt:

- 1 GiB = 1.073.741.824 byte.
- 1 GB = 1.000.000.000 byte.
- 1 MiB = 1.048.576 byte.

Tùy công cụ, hậu tố và đơn vị mặc định khác nhau. Resize2fs không có hậu tố dùng số block filesystem; xfs_growfs -D cũng nhận block theo cú pháp riêng. Không đưa một con số lấy từ lệnh này sang lệnh kia mà chưa chuyển đổi.

Ghi cả mục tiêu và đơn vị trước khi thao tác. “Giảm còn 20” là yêu cầu chưa đủ rõ để thực hiện.

### 5.2. Nhận diện đúng stack và phạm vi

Quan sát:

```bash
cat /etc/os-release
uname -r
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,FSVER,UUID,MOUNTPOINTS
findmnt -o SOURCE,TARGET,FSTYPE,OPTIONS
swapon --show
```

Tách đĩa, phân vùng, LV, mapping mã hóa và filesystem. Chạy công cụ trên đúng lớp chứa filesystem, không phải lớp cha crypto_LUKS, LVM PV hoặc RAID member.

Nếu có LUKS, cryptsetup resize thay phạm vi mapping được trình bày, không tự tăng đĩa ngoài hoặc filesystem bên trong. Trừ phần header/offset cũng có thể ảnh hưởng kích thước có thể dùng. Xem [cryptsetup-resize Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/cryptsetup-resize.8.html).

Không đưa một chuỗi lệnh thay mọi lớp vào hệ thống chưa biết bố trí. Phải vẽ đúng stack rồi xác định thao tác nào cần cho từng lớp.

### 5.3. Điều kiện bảo trì

Trước resize dữ liệu thật cần:

- Backup độc lập và phép thử khôi phục phù hợp.
- Không có I/O error hoặc vấn đề nguồn chưa xử lý.
- Công cụ hiểu feature của filesystem.
- Có dung lượng, nguồn điện, thời gian và console/phương án phục hồi.
- Dừng hoặc kiểm soát ứng dụng theo yêu cầu của thao tác.
- Không chạy đồng thời resize, repair hoặc thay layout cùng nguồn.
- Ghi nhận số liệu trước/sau ở nơi ngoài nguồn đang tác động.

Online nghĩa là filesystem có thể vẫn mount trong thao tác được hỗ trợ; không nghĩa thao tác không tạo I/O, không tăng độ trễ hoặc không cần backup. Với shrink offline, read-only mount, sync hoặc lazy unmount đều không thay cho unmount hoàn toàn.

Root, /usr, /home hoặc volume đang phục vụ cần kế hoạch riêng; bài không chuyển các nguồn đó sang trạng thái bảo trì.

## 6. Thiết kế bài thực hành ext4 riêng

### 6.1. Các mốc dự kiến

Bài dùng ext4 block 4 KiB để dễ đối chiếu số block. Đây là lựa chọn của diễn tập, không là khuyến nghị mọi filesystem phải dùng cùng block size.

| Mốc | Image và loop device D | Ext4 F dự kiến | Trạng thái |
|---|---:|---:|---|
| Tạo mới | 512 MiB | 512 MiB | Mount để tạo tệp thử. |
| Chỉ tăng image/loop | 1 GiB | Vẫn 512 MiB | Chứng minh lớp chứa khác filesystem. |
| Grow ext4 | 1 GiB | 1 GiB | Online trong phạm vi được hỗ trợ. |
| Shrink ext4 | Vẫn 1 GiB | 384 MiB | Offline, sau check. |

Giá trị df không nhất thiết bằng nguyên các con số F vì overhead. Đọc block count × block size khi offline để đối chiếu geometry ext4.

Image 1 GiB cuối bài vẫn chiếm/phân bổ dung lượng theo filesystem chứa nó. Thu ext4 xuống 384 MiB không tự thu file image hoặc trả 640 MiB cho filesystem cha.

### 6.2. Kiểm tra công cụ và dung lượng

```bash
command -v fallocate losetup lsblk blkid blockdev   mkfs.ext4 e2fsck resize2fs dumpe2fs findmnt
df -h /var/tmp
```

Cần đủ chỗ cho image tăng đến 1 GiB, bản sao baseline 512 MiB, log và phần dự trữ vận hành VM. Không bắt đầu sát mức đầy. Nếu fallocate không được hỗ trợ ở filesystem chứa image, dừng để chọn môi trường phù hợp; không tự thay bằng thiết bị thật.

Các công cụ ext4 thuộc e2fsprogs; bộ util-linux cung cấp nhiều công cụ thiết bị/mount. Đọc man page và phiên bản công cụ trước khi làm; không cần cài mọi loại filesystem khác cho bài.

## 7. Tạo image và filesystem thử có phạm vi

### 7.1. Thư mục và tệp mới

Trong cùng phiên Bash:

```bash
umask 077
lab_dir=$(mktemp -d /var/tmp/fs-resize.XXXXXX)
printf 'Thu muc thuc hanh: %s\n' "$lab_dir"

image="$lab_dir/ext4.img"
mount_dir="$lab_dir/mnt"
```

Chỉ tiếp tục khi mktemp thành công, lab_dir là thư mục mới dưới /var/tmp. Ghi đường dẫn thật để khôi phục biến nếu mất phiên.

```bash
test -d "$lab_dir"
test ! -e "$image"
fallocate --length 512M "$image"
mkdir -- "$mount_dir"
stat --format='%n %s bytes' "$image"
```

Test phải đạt trước khi tạo image. Kích thước mong đợi là 536.870.912 byte. Thư mục mnt mới phải rỗng, chưa mount.

### 7.2. Gắn loop và nhận diện backing file

```bash
loop_dev=$(sudo losetup --find --show --nooverlap "$image")
printf 'Loop: %s\n' "$loop_dev"
sudo losetup --list --output NAME,BACK-FILE "$loop_dev"
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,MOUNTPOINTS "$loop_dev"
sudo blockdev --getsize64 "$loop_dev"
```

Đọc kỹ BACK-FILE phải là chính image vừa tạo, TYPE là loop và dung lượng đúng. Không mặc định /dev/loop0 hoặc dùng tên từ lần thực hành trước.

Có thể đối chiếu chính xác:

```bash
backing_file=$(sudo losetup --noheadings --raw --output BACK-FILE "$loop_dev")
test "$backing_file" = "$image"
```

Nếu test không đạt, dừng trước mkfs. --Nooverlap giúp tránh nhiều ánh xạ độc lập cho cùng tệp; vẫn cần xác minh. Việc cấp và cập nhật loop được mô tả trong [losetup Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/losetup.8.html).

### 7.3. Tạo ext4 chỉ trên nguồn mới này

Đây là thao tác tạo filesystem, có thể phá dữ liệu cũ trên đích. Chỉ dùng khi đã chứng minh loop trỏ image mới và không được sử dụng:

```bash
sudo mkfs.ext4 -b 4096 -L RESIZE_LAB "$loop_dev"
sudo blkid -p "$loop_dev"
sudo dumpe2fs -h "$loop_dev"
```

Không thêm -F để vượt cảnh báo. Nếu nguồn đã có nội dung không mong đợi, dừng để kiểm tra. Sau khi tạo thành công, không chạy mkfs lần nữa trong phần grow/shrink.

Ghi UUID, block size và block count ban đầu. Với image/block size của bài, block count dự kiến là 131.072; đối chiếu đầu ra thực, không dùng con số dự kiến thay cho đọc kết quả.

## 8. Tạo dữ liệu kiểm chứng và bản baseline offline

### 8.1. Mount đúng nguồn trước khi ghi tệp thử

Đọc mount_dir mới tạo, bảo đảm chưa mount và không có nội dung ngoài dự kiến:

```bash
findmnt --mountpoint "$mount_dir"
ls -la -- "$mount_dir"
sudo mount "$loop_dev" "$mount_dir"
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,UUID,OPTIONS
```

Kết quả phải là ext4 với UUID vừa ghi nhận, source đúng loop của bài. Sau đó ghi tệp nhỏ không chứa bí mật:

```bash
printf '%s\n' 'Du lieu kiem chung resize ext4.' |
  sudo tee "$mount_dir/proof.txt" >/dev/null

proof_hash=$(sudo sha256sum "$mount_dir/proof.txt" | awk '{print $1}')
expected_uuid=$(sudo blkid -p -s UUID -o value "$loop_dev")
printf 'UUID: %s\nSHA256 proof.txt: %s\n' "$expected_uuid" "$proof_hash"
df -B1 -T -- "$mount_dir"
```

Giữ hash ở ngoài filesystem thử, chẳng hạn bản ghi của phiên. Không để bản hash đối chiếu duy nhất trong cùng volume cần kiểm tra.

Không cần chown/chmod toàn bộ filesystem; sudo chỉ ghi tệp thử có phạm vi. Việc nhìn thấy tên thư mục chưa đủ; phải kiểm tra mount thật trước ghi.

### 8.2. Unmount bình thường trước khi sao chép image

Rời điểm mount, đóng mọi tác vụ dùng dữ liệu thử:

```bash
cd /
sudo umount "$mount_dir"
umount_rc=$?
printf 'umount rc=%s\n' "$umount_rc"
```

Chỉ tiếp tục khi thành công. Kiểm tra target và mọi mount từ nguồn:

```bash
findmnt --mountpoint "$mount_dir"
findmnt --source "$loop_dev" -o SOURCE,TARGET,FSTYPE
lsblk -o NAME,PATH,FSTYPE,UUID,MOUNTPOINTS "$loop_dev"
```

Trong VM của bài, không còn mount của loop đó. Nếu có bind mount hoặc namespace khác sử dụng, cần xử lý trước. Không dùng lazy/force unmount để làm bước này “đạt”.

### 8.3. Lưu bản baseline khi nguồn không đổi

Kiểm tra nguồn sạch không ghi:

```bash
sudo e2fsck -f -n "$loop_dev"
baseline_check_rc=$?
printf 'baseline check rc=%s\n' "$baseline_check_rc"
```

Với nguồn mới và unmount sạch, mong đợi mã 0 và không có lỗi. Nếu không đạt, dừng diễn tập để đọc nguyên nhân; chưa copy rồi tiếp tục resize như thể đã sạch.

Giữ image quiescent, không có ai mount/ghi trong lúc sao chép:

```bash
baseline="$lab_dir/ext4.baseline.img"
test ! -e "$baseline"
cp --reflink=never --sparse=never -- "$image" "$baseline"
cmp -- "$image" "$baseline"
sha256sum "$baseline"
```

Chỉ tạo bản sao khi đường dẫn đích chưa tồn tại; kiểm tra cp và cmp đều thành công. Bản baseline có cùng UUID với image nguồn, nên không gắn đồng thời cả hai rồi chọn bằng UUID. Giữ baseline không được ánh xạ trong phần thực hành.

Bản sao trên cùng filesystem của VM phục vụ đối chiếu/khôi phục diễn tập, không phải backup độc lập chống mất VM hoặc hỏng ổ chứa. Với dữ liệu thật vẫn cần lớp backup đáp ứng phạm vi sự cố mong muốn.

## 9. Grow ext4: từ 512 MiB lên 1 GiB

### 9.1. Mount lại và kiểm tra baseline dữ liệu

```bash
sudo mount "$loop_dev" "$mount_dir"
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,UUID,OPTIONS
sudo sha256sum "$mount_dir/proof.txt"
df -B1 -T -- "$mount_dir"
```

Đối chiếu UUID và hash trước khi resize. Nguồn ext4 trong bài đang mount read-write, không có ứng dụng ngoài tệp thử.

### 9.2. Chỉ tăng image, chưa tăng filesystem

Đối chiếu BACK-FILE và kích thước file trước thao tác:

```bash
sudo losetup --list --output NAME,BACK-FILE "$loop_dev"
stat --format='%n %s bytes' "$image"
test "$(stat --format='%s' "$image")" -eq 536870912
```

Chỉ tiếp tục khi image vẫn đúng tệp và đúng 512 MiB. Tăng bằng cấp thêm phần từ offset 512 MiB đến 1 GiB:

```bash
fallocate --offset 512M --length 512M "$image"
stat --format='%n %s bytes' "$image"
```

Mong đợi file dài 1.073.741.824 byte. Fallocate ở đây cấp thêm vùng ngoài kích thước cũ, không dùng các chế độ punch-hole, collapse-range hoặc zero-range. Các chế độ đó có ý nghĩa khác và có thể phá nội dung nếu dùng nhầm. Xem [fallocate](https://man7.org/linux/man-pages/man1/fallocate.1.html).

Nếu báo thiếu dung lượng hoặc không hỗ trợ, dừng; đọc kích thước thực và trạng thái nguồn. Không coi bước thất bại là đã cung cấp đủ chỗ.

### 9.3. Cho loop đọc lại dung lượng

Sau khi image đã tăng đúng:

```bash
sudo blockdev --getsize64 "$loop_dev"
sudo losetup --set-capacity "$loop_dev"
sudo blockdev --getsize64 "$loop_dev"
lsblk -b -o NAME,PATH,TYPE,SIZE,FSTYPE,MOUNTPOINTS "$loop_dev"
df -B1 -T -- "$mount_dir"
```

Block device sau --set-capacity phải là 1 GiB. Df vẫn có thể cho filesystem cỡ cũ vì chưa gọi resize2fs. Đây là mốc quan trọng: D đã tăng, F chưa tăng.

--Getsize64 đo số byte của block device, không phải tổng block ext4 hay dung lượng tệp người dùng. Xem [blockdev](https://man7.org/linux/man-pages/man8/blockdev.8.html).

Nếu loop vẫn có kích thước cũ, dừng ở bước này. Không yêu cầu resize2fs dùng 1 GiB khi kernel chưa cung cấp phạm vi đó.

### 9.4. Grow filesystem đang mount

Khi backing file, loop device và mount đã được đối chiếu:

```bash
sudo resize2fs "$loop_dev"
grow_rc=$?
printf 'resize2fs grow rc=%s\n' "$grow_rc"
```

Không truyền kích thước khiến công cụ sử dụng không gian device theo khả năng được hỗ trợ. Không thêm -f để ép vượt kiểm tra. Đọc thông báo resize online, số block mới và mã trả về.

Nếu công cụ báo không hỗ trợ online cho cấu hình hiện tại, chưa tự unmount nguồn sản xuất hoặc đổi feature. Trong VM, có thể dừng và lập nhánh grow offline phù hợp sau backup; ghi rõ phép thử online chưa đạt.

Sau thành công:

```bash
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,UUID,OPTIONS
df -B1 -T -- "$mount_dir"

grown_hash=$(sudo sha256sum "$mount_dir/proof.txt" | awk '{print $1}')
test "$grown_hash" = "$proof_hash"
sudo blkid -p "$loop_dev"
```

Xác nhận dung lượng filesystem đã tăng, UUID không đổi ngoài dự kiến và dữ liệu thử khớp. “Lệnh không báo lỗi” chưa thay cho các phép đối chiếu này.

## 10. Chuẩn bị shrink ext4 offline

### 10.1. Tại sao không chỉ nhìn df?

Dữ liệu thử rất ít nên mục tiêu 384 MiB của bài có khoảng trống lớn. Trên dữ liệu thật, U thấp không đủ chứng minh mọi metadata/extent có thể di chuyển vào mục tiêu.

Không tự chọn kích thước bằng “Used cộng một chút” rồi cắt LV. Công cụ có ước tính tối thiểu nhưng ước tính cũng có giới hạn theo layout/phiên bản; nên để dư và kiểm tra kết quả thật.

Thu nhỏ có thể cần di chuyển dữ liệu, mất thời gian và tạo nhiều I/O. Không hủy giữa chừng vì thanh tiến độ lâu hơn dự kiến nếu chưa có lý do cần can thiệp.

### 10.2. Unmount và kiểm tra nguồn vẫn đúng

Dừng sử dụng tệp thử, rời thư mục:

```bash
cd /
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,UUID
sudo umount "$mount_dir"
shrink_umount_rc=$?
printf 'umount before shrink rc=%s\n' "$shrink_umount_rc"
```

Sau khi thành công:

```bash
findmnt --mountpoint "$mount_dir"
findmnt --source "$loop_dev" -o SOURCE,TARGET,FSTYPE,OPTIONS
lsblk -o NAME,PATH,SIZE,FSTYPE,UUID,MOUNTPOINTS "$loop_dev"
sudo losetup --list --output NAME,BACK-FILE "$loop_dev"
sudo blkid -p "$loop_dev"
```

Không còn mount nào từ nguồn trong VM đã kiểm soát; UUID và backing file vẫn đúng. Remount read-only, sync và lazy unmount không đủ điều kiện offline của bài.

Nếu unmount báo busy, tìm shell/file/ứng dụng/mount phụ thuộc rồi dừng đúng phạm vi. Không giết hàng loạt tiến trình hoặc dùng force chỉ để chạy được resize.

### 10.3. Kiểm tra ext4 trước resize offline

Resize2fs có thể yêu cầu một lượt kiểm tra mới của e2fsck. Trong image thử đã backup, chạy tương tác:

```bash
sudo e2fsck -f "$loop_dev"
pre_shrink_rc=$?
printf 'e2fsck before shrink rc=%s\n' "$pre_shrink_rc"
```

Đây có thể là thao tác ghi nếu phát hiện và được chấp nhận sửa. Với nguồn sạch của bài mong đợi 0. Nếu có đề nghị sửa không hiểu, dừng để phân tích; không trả lời yes hàng loạt.

Mã 1 nghĩa là có sửa; cần kiểm tra lại trước khi đi tiếp. Mã có bit 2 yêu cầu reboot theo quy trình; bit 4 nghĩa còn lỗi; bit 8 là lỗi vận hành. Không shrink khi có lỗi chưa xử lý hoặc kết quả chưa được diễn giải. Điều kiện mounted và mã thoát được mô tả trong [e2fsck](https://man7.org/linux/man-pages/man8/e2fsck.8.html).

Sau khi có nguồn offline sạch, lưu geometry và xem ước tính:

```bash
sudo dumpe2fs -h "$loop_dev"
sudo resize2fs -P "$loop_dev"
```

-P in ước tính số block tối thiểu, không thực hiện shrink. Nó không phải số byte và không phải bảo đảm có thể cắt nguồn nền đúng tại con số đó. Không dùng -M tự thu đến tối thiểu trong bài; mục tiêu cố định có dư dễ kiểm chứng hơn.

## 11. Thu ext4 xuống 384 MiB, giữ nguyên image

### 11.1. Thay đổi filesystem trước

Chỉ khi nguồn offline, sạch, đúng UUID và mục tiêu phù hợp:

```bash
sudo resize2fs "$loop_dev" 384M
shrink_rc=$?
printf 'resize2fs shrink rc=%s\n' "$shrink_rc"
```

Trong cú pháp resize2fs, M ở đây là đơn vị nhị phân: mục tiêu 384 MiB. Với block 4.096 byte, block count dự kiến là:

```text
384 × 1.048.576 / 4.096 = 98.304 block
```

Đọc số block công cụ báo; chỉ dùng kết quả thực khi xác minh. Cú pháp kích thước và các lưu ý về giá trị tối thiểu được mô tả trong [resize2fs](https://manpages.debian.org/bookworm/e2fsprogs/resize2fs.8.en.html).

Nếu lệnh thất bại, **không giảm image hoặc loop device**. Giữ nguyên D, nguồn offline và log để phân tích. “Lệnh không hỗ trợ” là lý do dừng nhánh, không lý do thử kích thước nhỏ dần một cách vô hạn.

### 11.2. Kiểm tra lại khi vẫn unmount

```bash
sudo e2fsck -f -n "$loop_dev"
post_shrink_rc=$?
printf 'e2fsck after shrink rc=%s\n' "$post_shrink_rc"

sudo dumpe2fs -h "$loop_dev"
sudo blockdev --getsize64 "$loop_dev"
stat --format='%n %s bytes' "$image"
```

Mong đợi:

- Checker không còn lỗi, mã 0 trong phạm vi nguồn thử.
- Block size 4.096 và block count phù hợp mục tiêu.
- Block device và image **vẫn 1.073.741.824 byte**.

Dumpe2fs -h đọc superblock; nên đối chiếu geometry khi nguồn offline vì đọc lúc mount có thể cho thông tin cũ/chưa nhất quán. Xem [dumpe2fs](https://man7.org/linux/man-pages/man8/dumpe2fs.8.html).

Với số block dự kiến:

```text
F = 98.304 × 4.096 = 402.653.184 byte
D = 1.073.741.824 byte
Phần D ngoài F = 671.088.640 byte = 640 MiB
```

Khoảng đó nằm trong nguồn chứa nhưng ngoài phạm vi ext4 hiện tại. Bài không truncate/cắt image để thu nó.

### 11.3. Mount lại và đối chiếu dữ liệu

Sau khi kiểm tra đạt:

```bash
sudo mount "$loop_dev" "$mount_dir"
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,UUID,OPTIONS
df -B1 -T -- "$mount_dir"

shrunk_hash=$(sudo sha256sum "$mount_dir/proof.txt" | awk '{print $1}')
test "$shrunk_hash" = "$proof_hash"
sudo cat -- "$mount_dir/proof.txt"
```

Xác nhận nguồn/UUID đúng, dung lượng filesystem nhỏ hơn và tệp thử đọc khớp. Không dùng hash của một tệp để kết luận toàn bộ dữ liệu thật luôn an toàn sau mọi resize; đó là bằng chứng giới hạn của diễn tập.

Không gọi resize2fs không có kích thước thêm lần nữa ở mốc này nếu muốn giữ kết quả shrink. Vì D vẫn 1 GiB, lệnh grow theo toàn device có thể đưa F lớn trở lại.

## 12. Kết thúc hoặc phục hồi diễn tập

### 12.1. Kết thúc với nguồn offline

Rời target, dừng sử dụng rồi unmount bình thường. Kiểm tra không còn mount của loop. Chỉ sau đó đối chiếu backing file và detach đúng loop:

```bash
cd /
sudo umount "$mount_dir"
findmnt --source "$loop_dev" -o SOURCE,TARGET,FSTYPE

sudo losetup --list --output NAME,BACK-FILE "$loop_dev"
sudo losetup --detach "$loop_dev"
sudo udevadm settle
sudo losetup --associated "$image"
```

Chỉ chạy detach khi bước unmount thành công và không có người dùng/nhánh mount khác. Không dùng --detach-all vì VM có thể có loop của phần mềm khác.

Giữ image, baseline và ghi nhận nếu cần học tiếp. Chỉ rmdir điểm mount do bạn tạo khi đã chắc unmounted và rỗng. Không xóa tự động cả thư mục bằng rm -rf để làm sạch một trạng thái chưa hiểu.

### 12.2. Nếu cần quay lại baseline

Không chép baseline đè lên image đang được loop/mount sử dụng. Cũng không “hoàn tác grow” bằng cách cắt image về kích thước cũ khi ext4 vẫn lớn.

Một cách diễn tập phục hồi có phạm vi:

1. Dừng sử dụng và tháo hoàn toàn image đang thay đổi.
2. Giữ image lỗi và log nếu cần điều tra.
3. Tạo một file mới từ baseline, không ghi đè nguồn cũ.
4. Xác minh copy, cấp loop riêng sau khi tránh trùng UUID trong các nguồn đang gắn.
5. Kiểm tra offline rồi mount/đọc tệp đối chiếu.

Không cần thực hiện phục hồi nếu bài đã đạt. Một phương án quay lại có bản sao tốt rõ ràng hữu ích hơn chuỗi lệnh đảo thứ tự dựa trên trí nhớ.

Trạng thái sau shrink không phải byte-for-byte giống baseline: geometry filesystem và file image đã thay đổi. Dữ liệu kiểm chứng khớp không có nghĩa toàn image phải có checksum giống bản trước.

## 13. XFS: grow khi đang mount, không giả định shrink tùy ý

Phần này là nhánh thay thế cho nguồn **đã được xác minh là XFS**, không chạy lên image ext4.

### 13.1. Đo lớp nền trước

Trước grow, xác định source thật và mountpoint XFS, rồi đọc:

```bash
xfs_mount='<MOUNTPOINT_XFS_DA_XAC_NHAN>'
findmnt --mountpoint "$xfs_mount" -o SOURCE,TARGET,FSTYPE,UUID,OPTIONS
xfs_info "$xfs_mount"
```

Đọc kích thước block device nguồn bằng lsblk/blockdev trên đúng đường dẫn đã đối chiếu. Không cắt tự động chuỗi SOURCE có thêm thông tin rồi dùng làm đích thay đổi.

Nguồn nền phải đã được mở rộng qua các lớp liên quan; XFS đang mount theo trạng thái phù hợp và không có lỗi chưa xử lý.

### 13.2. Grow phần data trong phạm vi đã cung cấp

Có thể xem geometry/kiểm tra đối số mà chưa tăng:

```bash
sudo xfs_growfs -n "$xfs_mount"
```

-n không thực hiện grow và không chứng minh một thay đổi ghi thật đã thành công. Sau khi kế hoạch cho phép và lớp nền đúng:

```bash
sudo xfs_growfs -d "$xfs_mount"
xfs_grow_rc=$?
printf 'xfs_growfs rc=%s\n' "$xfs_grow_rc"
```

-d dùng khả năng tăng phần data đến phạm vi hiện có của thiết bị. Theo quy trình thông thường, filesystem phải đang mount; đây là điểm khác ext4 shrink. Xem [xfs_growfs](https://manpages.debian.org/bookworm/xfsprogs/xfs_growfs.8.en.html).

Sau lệnh, đọc xfs_info, df, source/UUID và dữ liệu đại diện. Nếu có external log hoặc realtime device, cần kế hoạch theo bố trí đó; không áp mẫu data section đơn giản cho mọi XFS.

Nếu dùng -D với số mục tiêu, phải chuyển đúng sang block filesystem. Không hiểu -D 20 là “20 GiB”.

### 13.3. Khi yêu cầu giảm XFS

Trên nền Ubuntu 24.04 của bài, phương án cần có căn cứ là tạo volume đích nhỏ hơn, sao chép/restore, kiểm tra rồi chuyển dịch vụ. Không giảm LV/phân vùng chỉ vì dữ liệu dùng ít.

Tài liệu và triển khai XFS mới có thể có shrink giới hạn; phải xem chính xác kernel, xfsprogs, allocation group và khả năng được hỗ trợ của tổ hợp đó. Không lấy một dòng cú pháp trong man page mới để cam kết shrink một volume cũ bất kỳ.

Đối với kế hoạch vận hành thông thường, nếu yêu cầu thu nhỏ không được hỗ trợ rõ ràng trên nguồn thực, chọn di chuyển dữ liệu thay vì thử ép.

## 14. Btrfs: resize theo device ID và phân bổ thực

### 14.1. Mounted filesystem và thiết bị thành viên

Với Btrfs đã nhận diện:

```bash
btrfs_mount='<MOUNTPOINT_BTRFS_DA_XAC_NHAN>'
findmnt --mountpoint "$btrfs_mount" -o SOURCE,TARGET,FSTYPE,UUID,OPTIONS
sudo btrfs filesystem show --raw "$btrfs_mount"
sudo btrfs filesystem usage -b "$btrfs_mount"
```

Btrfs có thể dùng nhiều thiết bị. Devid là định danh thành viên **bên trong filesystem**, không phải số thứ tự đĩa hoặc số phân vùng. Đừng giả định một thiết bị còn lại sau nhiều lần thay đổi luôn có devid 1.

Cần biết profile data/metadata, thiết bị missing, phần allocated/unallocated và các tác vụ đang chạy. Snapshot/subvolume dùng chung pool không phải mỗi cái có một block device độc lập để tùy ý shrink.

### 14.2. Grow một thành viên đến dung lượng nền hiện có

Sau khi đúng thành viên nền đã được tăng và kernel nhận kích thước mới, đặt devid theo đầu ra thật:

```bash
btrfs_devid='<DEVID_DA_XAC_NHAN>'
sudo btrfs filesystem resize "${btrfs_devid}:max" "$btrfs_mount"
btrfs_grow_rc=$?
printf 'btrfs grow rc=%s\n' "$btrfs_grow_rc"
```

Placeholder phải được thay trước khi chạy. Max tác động đến devid đã chỉ rõ, không tự mở rộng mọi thiết bị vật lý hoặc thay phân vùng/LV.

Bài dùng quy trình resize mounted phù hợp nền đã chọn. Tài liệu mới có thể bổ sung chế độ offline cho một số tình huống, nhưng không tự suy khả năng đó có trong btrfs-progs của Ubuntu 24.04.

### 14.3. Shrink cần nơi di chuyển extent

Cú pháp khái quát, không phải lệnh để chép nguyên:

```text
btrfs filesystem resize <devid>:<kich-thuoc-tuyet-doi> <mountpoint>
```

Có thể chỉ định thay đổi tương đối bằng dấu + hoặc -, nhưng một lệnh tương đối chạy hai lần sẽ thay đổi hai lần. Với kế hoạch cần đối chiếu, mục tiêu tuyệt đối có đơn vị rõ thường dễ kiểm soát hơn.

Khi giảm phạm vi của một device, Btrfs có thể phải di chuyển dữ liệu/metadata ra khỏi phần đuôi. Cần đủ khả năng phân bổ và không gian làm việc; df hiển thị còn trống không tự bảo đảm thành công. Snapshot có thể giữ extent, profile và metadata cũng ảnh hưởng.

Nếu shrink thất bại, không giảm thiết bị nền. Giữ nguyên D, đọc thông báo, kiểm tra trạng thái và chọn phương án có căn cứ; không chạy balance toàn bộ hoặc thay profile một cách máy móc để “ép cho vừa”.

Sau shrink, đọc lại size từng devid bằng filesystem show --raw và thống kê usage. Chỉ khi giá trị thực đã được kiểm chứng mới lập bước giảm lớp bên dưới. Các quy tắc về devid, đơn vị, max và không tự chỉnh phân vùng được mô tả trong [btrfs filesystem resize](https://btrfs.readthedocs.io/en/latest/btrfs-filesystem.html).

### 14.4. Đừng nhầm resize với xóa device

Thu nhỏ phần dùng trên một thành viên không tự loại thành viên đó khỏi filesystem. Xóa/replace device là thao tác quản lý khác, có điều kiện profile và khả năng phục hồi riêng.

Không dùng một quy trình một thiết bị để giảm tất cả thành viên RAID cùng lúc. Với filesystem nhiều thiết bị, phải có bản đồ từng lớp và tiêu chí kiểm chứng cho mỗi thành viên.

## 15. FAT/exFAT và phương án chuyển sang volume mới

FAT32 hoặc exFAT không sử dụng resize2fs/xfs_growfs/btrfs resize. Một số công cụ quản lý phân vùng có thể hỗ trợ một số thao tác trên một số định dạng, nhưng phải xác minh cả phiên bản, layout và giới hạn được hỗ trợ.

Mkfs tạo filesystem mới; fsck kiểm tra/sửa cấu trúc. Đừng xem chúng là lệnh resize bảo toàn dữ liệu.

Nếu không có quy trình resize được hỗ trợ rõ ràng, phương án dễ kiểm chứng là:

1. Chuẩn bị nơi lưu độc lập đủ dung lượng.
2. Sao lưu dữ liệu và metadata cần thiết theo khả năng nguồn/đích.
3. Kiểm thử đọc hoặc restore, không chỉ xem số tệp.
4. Tạo bố trí/filesystem đích mới theo yêu cầu thiết bị sử dụng.
5. Chép/restore, so checksum và thử ứng dụng/thiết bị nhận.
6. Giữ nguồn cũ đến khi đạt tiêu chí và hết thời gian giữ theo kế hoạch.

Nếu volume đích nhỏ hơn, phải vừa cả dữ liệu, overhead và khoảng trống vận hành. Nếu cần một tệp lớn hơn 4 GiB, giảm/tăng volume FAT32 không bỏ giới hạn một tệp của FAT32.

Ổ cần dùng trên TV, máy ảnh hoặc firmware còn có ràng buộc dung lượng, bảng phân vùng và định dạng. Một phép resize thành công ở Ubuntu chưa chứng minh thiết bị kia chấp nhận layout mới.

## 16. Nhiều lớp: chuyển quy tắc thành bản đồ thực tế

### 16.1. Ext4 trên LV

Đối với grow, LV phải cung cấp dung lượng mới trước khi ext4 sử dụng nó. Một tùy chọn LVM tự gọi helper resize có thể phối hợp nhiều bước, nhưng phải kiểm tra nó hỗ trợ đúng kiểu và thực sự đã hoàn tất cả phần filesystem.

Đối với shrink, filesystem phải được thu nhỏ offline và kiểm chứng trước bước giảm LV. Không chạy lvreduce chỉ vì df báo dùng ít. Metadata, đơn vị, extent size và phần dư cần được tính theo số liệu thật.

Bài không cung cấp lệnh cắt LV mẫu vì một tham số kích thước không gắn với layout có thể làm mất dữ liệu. Hãy tách rõ mốc F đã giảm và D được phép giảm, không ẩn chúng trong một chuỗi khó kiểm chứng.

### 16.2. Filesystem bên trong LUKS

Phạm vi filesystem ở trong mapping; mapping ở trong nguồn LUKS. Grow cần các lớp từ ngoài vào trong được cung cấp đủ. Shrink phải xử lý ngược, có tính phần offset/header và các lớp trung gian thật.

Không đồng nhất UUID LUKS với UUID filesystem, không chạy resize2fs lên crypto_LUKS và không dùng cryptsetup resize như lệnh resize ext4.

Header backup hỗ trợ phục hồi metadata mã hóa theo điều kiện, không thay backup dữ liệu. Thu nhỏ hoặc cắt sai nguồn chứa ciphertext có thể làm mất phần dữ liệu mà header backup không tái tạo được.

### 16.3. Đĩa ảo, thin volume và storage phía dưới

Một hypervisor có thể cho tăng đĩa nhưng không hỗ trợ giảm trực tiếp. Một thin LV có thể trình bày dung lượng logic lớn trong khi pool vật lý gần đầy. Grow filesystem không tạo dung lượng vật lý từ không khí.

Cần kiểm tra dung lượng cả ở host/storage pool và guest. Chỉ số “Avail” của guest không đủ mô tả khả năng cấp phát của toàn stack.

Discard/TRIM, giải phóng thin block và giảm kích thước danh nghĩa của filesystem là các tác vụ khác nhau. Xóa tệp hoặc shrink filesystem không tự làm tệp đĩa ảo trên host nhỏ lại trong mọi nền tảng.

### 16.4. Phân vùng cần giữ đúng điểm bắt đầu

Nếu resize liên quan phân vùng, thay đổi phạm vi cuối và việc kernel đọc lại bảng là tác vụ riêng. Giữ đúng điểm bắt đầu của dữ liệu là điều kiện thiết yếu; xóa/tạo lại phân vùng theo số đoán có thể làm mất truy cập filesystem.

Không dùng hướng dẫn grow một phân vùng cuối đĩa cho phân vùng bị chặn bởi phân vùng khác. Phải biết vùng liên tục còn trống và khả năng công cụ trước khi thay layout.

## 17. Đọc kết quả và dừng ở đúng lớp lỗi

| Hiện tượng | Cách hiểu/bước tiếp theo |
|---|---|
| Nền tảng báo volume tăng nhưng lsblk chưa đổi | Kiểm tra việc guest/kernel nhận dung lượng và các lớp trung gian. |
| Image tăng nhưng loop vẫn kích thước cũ | Đối chiếu backing file, cập nhật capacity; chưa grow ext4. |
| Block device tăng nhưng df không đổi | Có thể chưa grow filesystem; kiểm tra đúng loại và đúng mount. |
| Resize2fs báo nothing to do | Có thể F đã bằng D hoặc D chưa tăng; đọc geometry trước khi kết luận đạt. |
| Resize2fs từ chối shrink mounted | Đây là điều kiện dừng; unmount theo kế hoạch, không force. |
| Checker báo còn lỗi/I/O error | Xử lý tính nhất quán/storage trước resize. |
| Mục tiêu nhỏ hơn khả năng tối thiểu | Chọn mục tiêu khác, di chuyển dữ liệu hoặc volume mới; không cắt nền trước. |
| XFS không đáp ứng shrink mong muốn | Chọn migration thay vì giảm thiết bị chứa. |
| Btrfs shrink báo thiếu chỗ | Kiểm tra phân bổ, profile, metadata và tác vụ; không giảm nền. |
| Lệnh xong nhưng ứng dụng lỗi | Kiểm tra dữ liệu/nghiệp vụ, quyền, source và cấu hình; chưa coi toàn dịch vụ đạt. |
| Fs đã nhỏ nhưng ổ/LV chưa nhỏ | Đây có thể là trạng thái trung gian hợp lệ; chưa thu hồi dung lượng ngoài filesystem. |
| Resize bị gián đoạn | Giữ nguyên lớp chứa, bảo toàn nguồn/log và đánh giá trạng thái trước bước tiếp. |

Nếu nghi đã giảm lớp chứa quá sớm, không format, không ghi dữ liệu mới và không tiếp tục resize theo thử nghiệm. Ghi lại kích thước/range cũ và mới, giữ nguồn, tìm phương án phục hồi phù hợp. Khôi phục geometry chỉ có ý nghĩa nếu biết chính xác và dữ liệu đuôi chưa bị ghi đè; không có lệnh chung bảo đảm cứu được mọi trường hợp.

## 18. Báo cáo trước/sau

Một báo cáo resize cần chứng minh cả geometry và dữ liệu, không chỉ ảnh df.

```text
Môi trường và mục tiêu:
- Ubuntu/kernel/công cụ:
- Loại filesystem, feature liên quan:
- Nguồn và bản đồ các lớp:
- Grow hay shrink, mục tiêu tuyệt đối và đơn vị:
- Online/offline, người dùng nguồn đã kiểm soát:
- Backup/baseline và phép thử phục hồi:

Trước:
- UUID:
- Kích thước từng lớp:
- Geometry filesystem:
- Mount source/target/options:
- Dữ liệu/checksum đối chiếu:

Thay đổi:
- Mỗi lệnh tác động, mã trả về và thông báo:
- Mốc nào của D đã thay đổi:
- Mốc nào của F đã thay đổi:
- Các cảnh báo và cách xử lý:

Sau:
- Kích thước device/image/LV thực:
- Kích thước filesystem thực:
- Checker nếu được yêu cầu:
- Mount source/UUID:
- Dữ liệu và ứng dụng đã kiểm tra:
- Dung lượng chưa thu hồi ở lớp ngoài:
- Trạng thái cuối, giới hạn và phần chưa thử:
```

Với bài ext4, bảng kết quả có thể như sau nhưng phải điền từ máy thật:

| Mốc | Byte image | Byte loop | Block count ext4 offline hoặc thông báo resize | Hash proof.txt |
|---|---:|---:|---:|---|
| Baseline | Số đã đọc | Số đã đọc | Geometry ban đầu | Hash đã ghi |
| Sau tăng nền | Số đã đọc | Số đã đọc | Chưa thay F | So lại nếu cần |
| Sau grow | Số đã đọc | Số đã đọc | Số block công cụ báo | Khớp/không khớp |
| Sau shrink | Số đã đọc | Số đã đọc | Geometry offline cuối | Khớp/không khớp |

Không đặt các số kỳ vọng vào cột quan sát nếu chưa chạy phép đo. Nếu chỉ phân tích mà không có VM phù hợp, ghi “chưa thực hiện”, không tạo kết quả giả.

## 19. Bài tập tự kiểm tra

Các tình huống độc lập; số liệu là dữ kiện phân tích, không phải kích thước để áp lên volume của bạn.

1. LV có D = 100 GiB, ext4 có F = 80 GiB. Bạn tăng LV lên 120 GiB nhưng chưa chạy công cụ filesystem. F có tự thành 120 GiB không? Cần kiểm tra những gì?
2. Ext4 đang mount trên LV 100 GiB, chỉ dùng 10 GiB. Bạn muốn LV còn 30 GiB. Vì sao không được giảm LV trước, và vì sao 10 GiB Used chưa chứng minh mục tiêu khả thi?
3. Image thử đã tăng từ 512 MiB lên 1 GiB, nhưng blockdev vẫn báo 536.870.912 byte. Bạn có chạy resize2fs để dùng 1 GiB ngay không?
4. Image và loop cùng 1 GiB, ext4 còn 512 MiB. Điều này có nhất thiết là hỏng không? Nêu lớp nào đã đổi.
5. Ext4 block size 4.096 byte có block count 98.304 sau shrink. Tính F theo byte và MiB.
6. Ở câu 5, loop vẫn 1 GiB. Phần ngoài F là bao nhiêu MiB? Điều đó đã làm file image nhỏ đi trên filesystem cha chưa?
7. Bạn gọi resize2fs -P. Nó đã shrink thật chưa? Con số đầu ra có phải đơn vị byte không?
8. Bạn muốn thu nhỏ XFS trên nền Ubuntu 24.04. Một bài viết về kernel mới có shrink giới hạn. Có thể áp thẳng khả năng đó lên volume hiện tại không?
9. Btrfs có devid 1 và 2. Lệnh resize 1:max có tự tăng cả hai block device ngoài không?
10. Một lệnh Btrfs dùng thay đổi tương đối -2G bị chạy hai lần. Vì sao không được xem là cùng kết quả với một lần?
11. Filesystem đã thu nhỏ đúng nhưng nhóm vận hành yêu cầu thu hồi dung lượng storage pool. Còn những lớp/cơ chế nào cần xem xét?
12. Mã resize thành công và df đúng kích thước. Vì sao vẫn cần kiểm tra source/UUID, tệp và ứng dụng?

## 20. Gợi ý tự đối chiếu

1. Không tự thay. Đọc D mà kernel thấy ở đúng LV, xác minh ext4/mount rồi grow filesystem bằng công cụ phù hợp. Đối chiếu geometry/df và dữ liệu sau.
2. Giảm LV trước có thể cắt dữ liệu/metadata đang nằm ngoài 30 GiB. Used không mô tả đầy đủ layout và chỗ cần để di chuyển. Cần backup, unmount, check, shrink filesystem khả thi và xác minh trước khi giảm lớp chứa.
3. Chưa. Loop vẫn chỉ cung cấp 512 MiB cho filesystem; đối chiếu image và cập nhật/kiểm tra capacity trước.
4. Không nhất thiết hỏng. D đã tăng nhưng F chưa tăng; đây là trạng thái trung gian hợp lệ. Cần grow filesystem nếu mục tiêu là sử dụng thêm chỗ.
5. F = 98.304 × 4.096 = 402.653.184 byte = 384 MiB.
6. 1.024 - 384 = 640 MiB ngoài F nhưng vẫn trong D. Image không tự nhỏ lại; bài cố ý giữ lớp ngoài.
7. Chưa. -P chỉ in ước tính số block tối thiểu. Phải xét block size, giới hạn ước tính và thực hiện/kiểm chứng resize riêng.
8. Không. Phải đối chiếu kernel, xfsprogs, layout và phạm vi được hỗ trợ. Nếu không có quy trình shrink phù hợp đã xác nhận, chọn chuyển dữ liệu sang volume nhỏ hơn.
9. Không. Nó dùng phạm vi có sẵn của devid 1 trong filesystem. Không tăng thiết bị ngoài và không tự resize devid 2.
10. Mỗi lần yêu cầu giảm thêm 2 GiB; hai lần có thể giảm tổng 4 GiB nếu thành công. Lệnh tương đối không có tính lặp lại cùng kết quả như mục tiêu tuyệt đối đã đạt.
11. Cần xem LV/phân vùng, mapping mã hóa, thin pool, discard và chính sách đĩa ảo/storage. Các cơ chế thu hồi vật lý khác với kích thước danh nghĩa filesystem; không tự giảm mọi lớp.
12. Có thể thao tác trên nhầm nguồn hoặc dữ liệu/ứng dụng vẫn chưa đạt. Thành công geometry là một lớp bằng chứng; nội dung, metadata và nghiệp vụ cần phép kiểm tra tương ứng.

## 21. Tiêu chí hoàn thành

Bạn hoàn thành bài khi có thể:

- Vẽ đúng thứ tự lớp và giữ bất biến kích thước cho stack đang xét.
- Phân biệt grow nền với grow filesystem, shrink filesystem với giảm nền.
- Chọn đúng công cụ, đối số, đơn vị và trạng thái mount theo loại.
- Thực hành ext4 riêng với backing file được đối chiếu, có baseline và dữ liệu kiểm chứng.
- Chứng minh các mốc D/F bằng số đo thực thay vì chỉ một cột df.
- Giữ nguyên nền khi shrink thất bại và biết chọn migration khi khả năng không phù hợp.
- Mô tả giới hạn của phép thử, backup và phần dung lượng còn nằm ở lớp ngoài.

Resize được coi là hoàn tất khi kích thước, nguồn mount và dữ liệu đã được xác minh theo mục tiêu. Một công cụ trả thành công chỉ là một trong các bằng chứng cần có.
