# Tạo, giám sát và khôi phục software RAID bằng mdadm

## 1. Mục tiêu và phạm vi thực hành

Linux MD ghép các thiết bị khối thành một array; mdadm là công cụ quản lý metadata, thành viên và trạng thái của array đó. Filesystem được đặt trên thiết bị MD hoặc các lớp phía trên nó, thay vì được quản lý độc lập trên từng thành viên.

Sau bài này, bạn có thể:

- Phân biệt tạo array mới với assemble một array đã có dữ liệu.
- Tạo RAID1 thử, xác minh thành viên và đợi đồng bộ hoàn tất.
- Đọc trạng thái degraded, recovery và in-sync bằng nhiều nguồn bằng chứng.
- Mô phỏng lỗi một thành viên trong lab, thay bằng nguồn mới và kiểm chứng rebuild.
- Dừng/assemble lại array thử từ metadata còn nguyên.
- Nêu giới hạn của RAID, cảnh báo và quy trình phục hồi khi nguồn thật có sự cố.

Môi trường là Ubuntu 24.04 LTS trong VM có sudo, console và kernel hỗ trợ MD/loop. Thực hành dùng **ba tệp mới 1 GiB** gắn thành ba loop device:

- A và B là hai thành viên RAID1 ban đầu.
- C giữ ngoài array đến khi được dùng thay B.
- Toàn bộ nội dung thử được phép tạo lại.

Không thay các biến member bằng đĩa thật, phân vùng hệ thống, PV LVM, swap hoặc nguồn đang có dữ liệu. Không chạy lệnh mô phỏng lỗi lên array production.

Ba tệp có thể nằm trên cùng filesystem/ổ vật lý của VM, nên không cung cấp khả năng chịu lỗi phần cứng độc lập. Chúng giúp học thứ tự và cách đọc trạng thái; không chứng minh hệ thống thật chịu được mất một ổ.

Bài không cấu hình boot từ RAID, không reshape RAID5/6, không ép assemble nguồn hỏng và không dùng create để cứu dữ liệu. Các khối lệnh chạy trong Bash từng bước sau khi đọc kết quả, không ghép cả bài thành script.

## 2. Ba lớp: thành viên, array và filesystem

```text
member A ─┐
          ├── MD RAID1 ── ext4 ── mountpoint ── tệp thử
member B ─┘

member C: chưa dùng, chuẩn bị thay một thành viên trong lab
```

Thiết bị thành viên giữ dữ liệu/metadata theo bố trí MD. Array trình bày một block device để lớp phía trên sử dụng.

Trong bài:

| Lớp | Nhận diện | Thao tác đúng phạm vi |
|---|---|---|
| Tệp backing | Member-a.img, member-b.img, member-c.img trong thư mục lab mới. | Tạo riêng và giữ không bị ghi từ bên ngoài khi loop/array sử dụng. |
| Thành viên | Loop device A/B/C đã đối chiếu backing file. | Examine metadata; fail/remove/add theo kế hoạch. |
| Array | Device MD với Array UUID. | Detail, theo dõi trạng thái, stop hoặc assemble. |
| Filesystem | Ext4 trên device MD, có UUID riêng. | Mount, đọc dữ liệu và kiểm tra theo điều kiện filesystem. |
| Mountpoint | Thư mục lab riêng, rỗng trước khi mount. | Xác minh source trước khi ghi/đọc proof. |

Mkfs chỉ được dùng một lần trên **array mới** của lab. Không format trực tiếp một thành viên sau khi array đã dùng nó, không chạy fsck trên một RAID member chỉ vì thấy dữ liệu giống ext4.

Một tên /dev/md0 hoặc /dev/md127 không phải bản sắc bền vững của dữ liệu. Phải ghi Array UUID, metadata, mức RAID, danh sách thành viên và hồ sơ nguồn.

Array UUID khác filesystem UUID. Fstab dùng định danh filesystem khi mount; cấu hình assemble/nhận diện array dùng định danh MD phù hợp. Đừng đảo hai lớp.

## 3. Vì sao chọn RAID1 cho diễn tập?

RAID1 có hai bản sao trong mô hình hai thành viên của bài. Khi một thành viên bị loại và thành viên còn lại lành mạnh, array có thể tiếp tục cung cấp dữ liệu ở trạng thái degraded theo cơ chế hỗ trợ.

Dung lượng dùng được gần phạm vi của thành viên nhỏ hơn sau các phần metadata/căn chỉnh, không phải tổng A+B. Không cam kết array đúng 1.073.741.824 byte chỉ vì mỗi tệp backing có kích thước đó.

RAID0 ưu tiên ghép/striping không có dự phòng thành viên như RAID1. RAID5/6 dùng parity và có các điều kiện phục hồi/reshape riêng, không thể thay level trong lệnh mẫu rồi áp toàn bài.

Mục tiêu là học quá trình quản lý nguồn đã có dự phòng đơn giản, không lựa chọn mức RAID cho một máy chủ thực. Vai trò MD và các chế độ được mô tả trong [mdadm Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man8/mdadm.8.html).

### RAID không thay backup

Xóa nhầm, mã độc hoặc ứng dụng ghi dữ liệu sai có thể được phản ánh lên các bản sao đang hoạt động. Rebuild sao chép lại nội dung theo trạng thái array, không biết tệp nào “đúng nghiệp vụ”.

RAID cũng không tách lỗi controller, nguồn điện, máy chủ, tài khoản quản trị hoặc cùng thiết bị vật lý. Cần backup độc lập và phép thử restore theo phạm vi sự cố cần bảo vệ.

Không giữ bản backup duy nhất trong chính array rồi gọi đó là bảo vệ khi array không thể truy cập.

## 4. Nhận diện chế độ mdadm trước khi dùng

| Chế độ/tác vụ | Mục tiêu | Sai lầm cần tránh |
|---|---|---|
| Create | Khởi tạo array mới trên nguồn được phép ghi. | Dùng create lên thành viên dữ liệu cũ để “làm nó xuất hiện”. |
| Assemble | Ghép lại array đã có metadata phù hợp. | Ép ghép thành viên khác lịch sử vì tên/dung lượng giống nhau. |
| Detail | Đọc array đang hoạt động. | Chỉ dựa vào mã 0 để khẳng định array không degraded. |
| Examine | Đọc metadata từ thiết bị thành viên. | Nhầm nó với kiểm tra toàn bộ nội dung filesystem. |
| Manage | Thay trạng thái/thành viên theo kế hoạch. | Fail/remove nhầm bản còn tốt. |
| Stop | Ngừng array sau khi mọi người dùng phía trên đã dừng. | Xem stop là xóa array hoặc tháo khi filesystem còn dùng. |
| Monitor | Theo dõi sự kiện theo cơ chế được cấu hình. | Có một process monitor nhưng không có nơi nhận/xử lý cảnh báo. |

Cú pháp cùng mdadm nhưng tác động khác nhau. Trước một lệnh ghi, phải chỉ ra được nguồn nào thay đổi và trạng thái nào mong đợi sau đó.

Không thêm --force, --assume-clean, --run hoặc xóa superblock để vượt một thông báo chưa hiểu. Một array đang không assemble có thể đang bảo vệ bạn khỏi chọn lịch sử thành viên sai.

## 5. Chuẩn bị Ubuntu và inventory

### 5.1. Công cụ và môi trường

```bash
cat /etc/os-release
uname -r
command -v mdadm losetup lsblk findmnt blkid fallocate mkfs.ext4
```

Nếu VM thực hành chưa có mdadm:

```bash
sudo apt update
sudo apt install mdadm
```

Đọc phần thay đổi gói và các câu hỏi cấu hình theo môi trường. Không cần Snap cho bài này. Việc cài gói có thể thêm thành phần tích hợp hệ thống; không chọn một máy production chỉ để thử.

Kiểm tra nguồn hiện tại:

```bash
cat /proc/mdstat
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS
findmnt -o SOURCE,TARGET,FSTYPE,OPTIONS
swapon --show
sudo mdadm --detail --scan
df -h /var/tmp
```

Các lệnh trên đọc trạng thái. Không chạy stop --scan, assemble --scan hoặc manage lên các array đang có.

Cần đủ chỗ cho ba tệp 1 GiB cùng report/overhead và phần trống vận hành VM. Không tạo image sát mức đầy filesystem cha.

### 5.2. Đặt tên array không xung đột

Bài dùng tên minh họa:

```bash
array_name='mdadm_lab'
array="/dev/md/$array_name"
test ! -e "$array"
```

Đọc /proc/mdstat và detail --scan để chắc không có array hiện hữu cùng danh tính/tên dự kiến. Device path chưa tồn tại không tự chứng minh không có metadata cũ; nguồn lab mới và inventory phải cùng khớp.

Nếu tên đang dùng, chọn một tên lab khác và cập nhật cả array_name/array. Không dừng array khác để lấy tên, không tự dùng /dev/md0 vì nó “thường còn trống”.

Nếu kernel/mdadm của môi trường không cung cấp đường device như dự kiến sau create, dùng thông báo và cây thiết bị để xác định mapping thật; không đoán md127 là array vừa tạo.

## 6. Tạo ba backing file mới và loop device

### 6.1. Tệp mới trong thư mục riêng

Trong cùng phiên Bash:

```bash
umask 077
lab_dir=$(mktemp -d /var/tmp/mdadm-lab.XXXXXX)
printf 'Thu muc lab: %s\n' "$lab_dir"

image_a="$lab_dir/member-a.img"
image_b="$lab_dir/member-b.img"
image_c="$lab_dir/member-c.img"
mount_dir="$lab_dir/mnt"
```

Chỉ tiếp tục khi mktemp thành công, lab_dir là thư mục mới đúng dưới /var/tmp. Ghi đường dẫn để không đoán nếu mất biến shell.

```bash
test -d "$lab_dir"
test ! -e "$image_a"
test ! -e "$image_b"
test ! -e "$image_c"

fallocate --length 1G "$image_a"
fallocate --length 1G "$image_b"
fallocate --length 1G "$image_c"
mkdir -- "$mount_dir"

stat --format='%n %s bytes' "$image_a" "$image_b" "$image_c"
```

Mọi phép test phải đạt trước bước tạo. Mỗi image dự kiến dài 1.073.741.824 byte. Nếu không đủ chỗ hoặc fallocate không hỗ trợ, dừng; không chuyển sang đĩa thật.

### 6.2. Gắn từng file một lần

```bash
member_a=$(sudo losetup --find --show --nooverlap "$image_a")
member_b=$(sudo losetup --find --show --nooverlap "$image_b")
member_c=$(sudo losetup --find --show --nooverlap "$image_c")

printf 'A=%s\nB=%s\nC=%s\n' "$member_a" "$member_b" "$member_c"
sudo losetup --list --output NAME,BACK-FILE
```

Nếu một lần cấp loop thất bại, dừng để đọc association đang tồn tại; không lặp toàn khối rồi quên các loop đã được cấp.

Đối chiếu từng cặp, không chỉ tin tên biến:

```bash
back_a=$(sudo losetup --noheadings --raw --output BACK-FILE "$member_a")
back_b=$(sudo losetup --noheadings --raw --output BACK-FILE "$member_b")
back_c=$(sudo losetup --noheadings --raw --output BACK-FILE "$member_c")

test "$back_a" = "$image_a"
test "$back_b" = "$image_b"
test "$back_c" = "$image_c"
test "$member_a" != "$member_b"
test "$member_a" != "$member_c"
test "$member_b" != "$member_c"
```

Mọi test phải đạt, từng biến là block device loop đúng file mới. Không gán lại biến bằng tên /dev/loopN nhớ từ trước. Tùy chọn --nooverlap hỗ trợ tránh nhiều mapping cho cùng file nhưng không thay phép đối chiếu, theo [losetup](https://man7.org/linux/man-pages/man8/losetup.8.html).

### 6.3. Kiểm tra chưa có chữ ký hay người dùng

```bash
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,MOUNTPOINTS "$member_a" "$member_b" "$member_c"
sudo wipefs --no-act "$member_a" "$member_b" "$member_c"
sudo mdadm --examine "$member_a" "$member_b" "$member_c"
```

Nguồn mới không mong đợi filesystem, metadata MD cũ hoặc mount. Examine báo không có superblock trên nguồn mới có thể trả mã khác 0; phân biệt với lỗi truy cập/đường dẫn.

Wipefs ở đây là --no-act, không xóa chữ ký. Nếu xuất hiện nội dung cũ, dừng để nhận diện; không đổi thành -a để ép nguồn khớp bài. Ý nghĩa xóa chữ ký khác xóa nội dung được nêu trong [wipefs](https://man7.org/linux/man-pages/man8/wipefs.8.html).

Không sửa file image bằng công cụ host sau khi loop/array sử dụng. Cả hai đường truy cập cùng nội dung có thể phá tính nhất quán.

## 7. Tạo RAID1 mới chỉ từ A và B

### 7.1. Đọc lại cặp nguồn trước thao tác ghi

Xác nhận array_name chưa xung đột, A/B là hai nguồn mới, C vẫn ngoài array và không có chữ ký/holder/mount ngoài dự kiến.

```bash
sudo losetup --list --output NAME,BACK-FILE "$member_a" "$member_b"
cat /proc/mdstat
```

Sau khi điều kiện đúng:

```bash
sudo mdadm --create "$array"   --metadata=1.2 --level=1 --raid-devices=2   --name="$array_name" "$member_a" "$member_b"

create_rc=$?
printf 'mdadm create rc=%s\n' "$create_rc"
```

Đây là thao tác khởi tạo có ghi metadata trên A/B. Đọc đích, mức RAID và thành viên trước khi chấp nhận prompt. Không thêm --assume-clean hoặc --force, không đưa C vào để biến nó thành spare ngoài kế hoạch.

Nếu lệnh lỗi hoặc kết nối gián đoạn, đọc /proc/mdstat, detail và examine trước khi lặp. Có thể array đã được tạo; create không là lệnh thử đi thử lại.

### 7.2. Định danh array vừa tạo

```bash
sudo udevadm settle
cat /proc/mdstat
sudo mdadm --detail "$array"
readlink -f -- "$array"
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS
```

Xác nhận đúng RAID1, metadata 1.2, hai raid devices, A/B và không có nguồn khác. Ghi Array UUID, Creation Time, số slot và trạng thái thành viên.

Đặt biến từ UUID thật đã đọc, không dùng filesystem UUID sau này:

```bash
array_uuid='<ARRAY_UUID_THAT_VUA_GHI_NHAN>'
```

Không cần thay Array UUID để tên device đẹp hơn. Mục tiêu là nhận diện đúng qua các mốc, không giữ một số mdN cố định.

### 7.3. Chờ đồng bộ ban đầu rồi mới tạo lỗi

Array có thể đang resync. Đọc tiến độ bằng /proc/mdstat và detail; chờ đến khi nguồn không còn resync/recovery, hai thành viên đều active sync và không degraded.

Có thể dùng lệnh chờ trên array đã xác minh:

```bash
sudo mdadm --wait "$array"
wait_rc=$?
printf 'mdadm wait rc=%s\n' "$wait_rc"
```

Lệnh có thể chờ lâu theo dung lượng/tải. Mã của --wait phụ thuộc việc có thật sự đợi tác vụ hay không; nếu đồng bộ đã kết thúc trước khi gọi, không suy một mã khác 0 thành hỏng array. Luôn đọc lại trạng thái thực.

```bash
cat /proc/mdstat
sudo mdadm --detail "$array"
```

Mục tiêu là hai bản in-sync, thường thấy [2/2] [UU] trong dòng RAID1 phù hợp, không còn progress hoạt động chưa hoàn tất. Đừng chỉ nhìn chữ active rồi mô phỏng lỗi khi bản còn lại chưa đồng bộ.

## 8. Tạo filesystem và dữ liệu kiểm chứng trên array

### 8.1. Chỉ tạo ext4 trên array mới đã đồng bộ

Sau khi array đúng UUID, hai thành viên in-sync và toàn bộ dữ liệu lab được phép khởi tạo:

```bash
sudo mdadm --detail "$array"
sudo mkfs.ext4 -L MDADM_LAB "$array"
sudo blkid -p "$array"
```

Đích phải là device MD vừa tạo, **không phải member_a, member_b hoặc member_c**. Không thêm -F để vượt cảnh báo bất thường. Nếu có dữ liệu/chữ ký không phù hợp với array mới, dừng để nhận diện.

Ghi filesystem UUID riêng với Array UUID. Sau bước này, những lần dùng lại hoặc assemble không cần mkfs.

### 8.2. Mount vào target mới rỗng và tạo proof

```bash
findmnt --mountpoint "$mount_dir"
ls -la -- "$mount_dir"

sudo mount "$array" "$mount_dir"
findmnt --mountpoint "$mount_dir" -o MAJ:MIN,SOURCE,TARGET,FSTYPE,UUID,OPTIONS
```

Đối chiếu source/major:minor với array thật và fstype ext4. Chỉ sau đó ghi tệp thử:

```bash
proof_file="$mount_dir/proof.txt"
sudo test ! -e "$proof_file"

printf '%s\n' 'Du lieu thu RAID1 truoc khi mo phong loi.' |
  sudo tee "$proof_file" >/dev/null

proof_hash=$(sudo sha256sum "$proof_file" | awk '{print $1}')
printf 'Proof hash: %s\n' "$proof_hash"
sudo cat -- "$proof_file"
df -hT -- "$mount_dir"
```

Chỉ ghi khi test chưa có file đạt. Hash không được rỗng; ghi giá trị vào bản báo cáo ngoài array.

Có thể giữ bản tệp kiểm chứng ở ngoài mount:

```bash
proof_copy="$lab_dir/proof.before.txt"
test ! -e "$proof_copy"
sudo cp -a -- "$proof_file" "$proof_copy"
sudo sha256sum "$proof_copy"
```

Bản này giúp so dữ liệu thử, không phải backup độc lập chống mất VM/ổ chứa cả lab. Với dữ liệu thật cần backup theo phạm vi sự cố được yêu cầu.

Không chown/chmod toàn array để làm bài. Sudo chỉ tạo một tệp thử có phạm vi, không thiết kế quyền ứng dụng.

### 8.3. Chốt mốc khỏe trước diễn tập

```bash
cat /proc/mdstat
sudo mdadm --detail "$array"
sudo mdadm --examine "$member_a" "$member_b"
```

Array UUID của thành viên phải phù hợp, hai thành viên active sync và không có progress chưa hoàn tất. Giữ log/ảnh trạng thái trước để so với degraded sau.

Một giá trị Events là dữ kiện lịch sử metadata, không là điểm số sức khỏe độc lập. Trong array đang hoạt động có thể có thay đổi giữa các lần đọc; cần đọc cùng trạng thái, thời gian và vai trò chứ không chỉ so một số.

## 9. Mô phỏng lỗi B trong RAID1 thử

### 9.1. Điều kiện dừng trước --fail

Phép này chủ ý làm mất một nhánh dự phòng của array lab. Chỉ tiếp tục khi:

- Array UUID đúng, đúng RAID1 hai thành viên A/B.
- A và B đều in-sync, không có resync/recovery đang chạy.
- Proof đã đọc đúng và có bản/hash ngoài array.
- Không có workload thật hoặc người dùng khác.
- Các biến A/B/C còn trỏ đúng backing file của bài.
- Thành viên được fail là **B**, không phải A hoặc array device.

Nếu A có lỗi đọc/I/O, trạng thái chưa khỏe hoặc mapping chưa chắc, dừng. Không mô phỏng thêm lỗi trên array đang degraded sẵn.

Đọc lại các nguồn ngay trước lệnh:

```bash
sudo mdadm --detail "$array"
sudo losetup --list --output NAME,BACK-FILE "$member_a" "$member_b" "$member_c"
```

### 9.2. Đánh dấu B faulty

```bash
sudo mdadm --manage "$array" --fail "$member_b"
fail_rc=$?
printf 'mdadm fail B rc=%s\n' "$fail_rc"
```

Đây là thay đổi trạng thái trong MD, không làm file backing B biến thành phần cứng hỏng. Không rút/xóa file image để mô phỏng vật lý theo cách khác trong bài.

Ngay sau đó đọc:

```bash
cat /proc/mdstat
sudo mdadm --detail "$array"
sudo cat -- "$proof_file"

degraded_hash=$(sudo sha256sum "$proof_file" | awk '{print $1}')
test "$degraded_hash" = "$proof_hash"
```

Mong đợi một thành viên hoạt động còn lại, array degraded và B faulty theo detail; /proc/mdstat thường thể hiện dạng [2/1] với một dấu gạch dưới, chẳng hạn [U_] hoặc [_U] theo slot.

Proof còn đọc khớp chứng minh nội dung đó đang được cung cấp qua array degraded. Nó không là phép chứng nhận mọi block còn lại đều đọc được hoặc đủ an toàn để tiếp tục vận hành lâu dài.

Nếu proof lỗi, có I/O error hoặc trạng thái khác dự kiến, dừng trước thao tác remove/add. Không fail A hoặc cố tạo lại array.

### 9.3. Remove đúng B sau khi đã fail

Chỉ khi detail xác nhận B là thành viên faulty của đúng array, A vẫn active sync:

```bash
sudo mdadm --manage "$array" --remove "$member_b"
remove_b_rc=$?
printf 'mdadm remove B rc=%s\n' "$remove_b_rc"

cat /proc/mdstat
sudo mdadm --detail "$array"
```

Fail là đánh dấu không dùng thành viên, còn remove bỏ nó khỏi tập thành viên đang quản lý theo thao tác này. Remove không xóa toàn bộ dữ liệu/metadata còn lưu trong file B.

Giữ B ngoài array để đối chiếu lịch sử, không mount trực tiếp hoặc viết lên nó. B có thể mang metadata cũ và dữ liệu không còn cập nhật sau mốc bị loại; không đưa lại vào assemble sau rebuild như một bản ngang hàng tùy ý.

Các tác vụ quản lý thành viên được mô tả trong [mdadm](https://man7.org/linux/man-pages/man8/mdadm.8.html). Trước thao tác ở máy thật, luôn dùng nhận diện thiết bị bền vững và hồ sơ slot/serial của đúng phần cứng.

## 10. Thêm C làm nguồn thay thế và theo dõi rebuild

### 10.1. Đối chiếu C chưa dùng và đủ kích thước

C là image mới 1 GiB đã tạo từ đầu, chưa được dùng như spare hay thành viên. Đọc lại:

```bash
sudo losetup --list --output NAME,BACK-FILE "$member_c"
lsblk -b -o NAME,PATH,TYPE,SIZE,FSTYPE,MOUNTPOINTS "$member_c"
sudo wipefs --no-act "$member_c"
sudo mdadm --examine "$member_c"
```

Không có mount, chữ ký cũ hoặc array khác dùng C. C phải đủ phần dung lượng component mà array yêu cầu; hai ổ cùng ghi “1 TB” ngoài nhãn không tự bảo đảm cùng số sector trong thực tế.

Trong lab, C và A được tạo cùng số byte nên có cơ sở kích thước phù hợp. Nếu công cụ vẫn báo không đủ, đọc metadata/range và trạng thái thật, không ép --force hoặc thay --size tùy ý.

Thêm thành viên sẽ ghi dữ liệu/metadata lên C. Không xem đây là thao tác “chỉ đăng ký” bảo toàn nội dung cũ.

### 10.2. Add C vào đúng array degraded

Sau khi A là bản còn tốt, B đã remove và array UUID đúng:

```bash
sudo mdadm --manage "$array" --add "$member_c"
add_c_rc=$?
printf 'mdadm add C rc=%s\n' "$add_c_rc"

cat /proc/mdstat
sudo mdadm --detail "$array"
```

C có thể xuất hiện dưới trạng thái spare/rebuilding/recovering trong giai đoạn đầu; add thành công không có nghĩa C đã là bản in-sync.

Recovery tạo I/O lên thành viên nguồn và thành viên mới. Trên hệ thống thật đang mất dự phòng, tải, khả năng đọc nguồn và backup cần được theo dõi đặc biệt. Lab không chỉnh tốc độ rebuild toàn hệ thống.

Không chạy lại add chỉ vì thanh tiến độ chưa tới 100%; đọc trạng thái trước. Không đưa B cũ vào để có “thêm một bản sao” khi chưa có kế hoạch.

### 10.3. Chờ và nghiệm thu sau rebuild

Dùng /proc/mdstat/detail để theo dõi. Có thể chờ bằng mdadm --wait trên array đã xác minh rồi đọc lại, với giới hạn mã chờ đã giải thích ở phần tạo.

Khi không còn recovery/resync và hai thành viên A/C đều active sync:

```bash
cat /proc/mdstat
sudo mdadm --detail "$array"
sudo mdadm --examine "$member_a" "$member_c"

rebuilt_hash=$(sudo sha256sum "$proof_file" | awk '{print $1}')
test "$rebuilt_hash" = "$proof_hash"
sudo cmp -- "$proof_file" "$proof_copy"
```

Tiêu chí đạt:

- Array UUID vẫn đúng, RAID1 có hai raid devices.
- A và C là thành viên active sync; B không còn thành viên đang dùng.
- Không degraded, không recovery/resync còn dang dở.
- Không có lỗi I/O chưa xử lý.
- Filesystem mount đúng source và proof khớp.
- Trạng thái được ghi sau khi đồng bộ, không chỉ ngay khi add.

Không chỉ nhìn chữ clean: phải đọc số active/sync và danh sách thành viên. Một trạng thái không còn tác vụ ghi chưa đủ làm bằng chứng đủ bản dự phòng nếu device count thiếu.

### 10.4. Rebuild không phục hồi dữ liệu bị xóa nhầm

Nếu ứng dụng đã xóa proof trước mốc fail, rebuild không tự lấy lại bản cũ như backup. Nó tái lập dự phòng theo nội dung/trạng thái nguồn được sử dụng.

Nếu hai bản có dữ liệu khác nhau hoặc không rõ bản nào mới/đúng, thêm một thiết bị rồi chờ rebuild không tự giải quyết câu hỏi chọn nguồn. Cần bảo toàn và phân tích trước tác vụ ghi.

Trong lab, ta biết A là nguồn còn active sync và dữ liệu đối chiếu khớp, nên có cơ sở để rebuild sang C. Trên nguồn thật bị hỏng không rõ lịch sử, không được giả định điều này.

## 11. Dừng và assemble lại array khỏe trong lab

Mục tiêu là phân biệt **assemble từ metadata có sẵn** với create mới. Chỉ thực hiện sau rebuild đạt, A/C là cặp hiện hành và B cũ được giữ ngoài.

### 11.1. Unmount và dừng đúng array

Rời mount, đóng mọi reader/writer của lab:

```bash
cd /
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,UUID
sudo umount "$mount_dir"
umount_rc=$?
printf 'umount before stop rc=%s\n' "$umount_rc"
```

Chỉ tiếp tục khi umount thành công; xác minh không còn mount/bind/namespace liên quan dùng array. Không dùng force/lazy unmount để đạt điều kiện.

```bash
array_device_id=$(lsblk -dn -o MAJ:MIN "$array")
findmnt --source "$array_device_id" -o SOURCE,TARGET,FSTYPE
sudo mdadm --detail "$array"
sudo mdadm --stop "$array"
stop_rc=$?
printf 'mdadm stop rc=%s\n' "$stop_rc"

cat /proc/mdstat
```

Stop giải phóng array đang hoạt động, không xóa superblock hoặc filesystem. A/B/C vẫn gắn loop theo backing file. Nếu array báo busy, tìm người dùng phía trên; không detach loop trước.

### 11.2. Đọc metadata của A/C trước assemble

```bash
sudo mdadm --examine "$member_a" "$member_c"
```

Đối chiếu Array UUID đã ghi, metadata, level, role và trạng thái/Events của cặp hiện hành sau rebuild. Không trộn B có metadata cũ vào lần assemble này.

Nếu có khác biệt không hiểu, dừng. Không chọn “Events lớn nhất chắc chắn đúng” như một quy tắc phục hồi chung, không đổi metadata để làm số khớp.

### 11.3. Assemble từ cặp hiện hành và UUID thật

Với array đã stop, không bị tự assemble ở tên khác, A/C vẫn đúng file và UUID đã thay placeholder:

```bash
sudo mdadm --assemble "$array" --uuid="$array_uuid" "$member_a" "$member_c"
assemble_rc=$?
printf 'mdadm assemble rc=%s\n' "$assemble_rc"

cat /proc/mdstat
sudo mdadm --detail "$array"
```

Không có --create, --force, --run hoặc scan toàn máy. Nếu udev/hệ thống đã assemble đúng array ở một đường khác, đọc inventory và UUID để nhận diện; không tạo array thứ hai để tranh cùng thành viên.

Assemble có thể cập nhật trạng thái theo cơ chế MD; đây không phải quy trình điều tra pháp chứng bảo đảm không ghi. Lab đã unmount sạch, array khỏe và có lịch sử rõ, nên không dùng mẫu này cho nguồn hỏng chưa biết đúng/sai.

### 11.4. Dùng filesystem hiện hữu, không mkfs lại

Sau khi array khỏe, đúng UUID/thành viên:

```bash
sudo blkid -p "$array"
sudo mount "$array" "$mount_dir"
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,UUID,OPTIONS

reassembled_hash=$(sudo sha256sum "$proof_file" | awk '{print $1}')
test "$reassembled_hash" = "$proof_hash"
sudo cmp -- "$proof_file" "$proof_copy"
```

Filesystem UUID và proof phải khớp mốc trước. Nếu mount thất bại, dừng để xác định lớp lỗi; không mkfs “để array dùng được”.

Phép assemble thử này chứng minh cặp A/C của lab được nhận diện và dữ liệu đã kiểm tra còn đọc được trong phiên hiện tại. Nó chưa chứng minh tự assemble sau reboot hoặc một quy trình phục hồi metadata hỏng.

## 12. Giám sát ba lớp: trạng thái array, thiết bị và dữ liệu

### 12.1. Đọc /proc/mdstat cùng detail

```bash
cat /proc/mdstat
sudo mdadm --detail "$array"
```

Proc/mdstat cho góc nhìn tổng quan của các MD device, số bản hiện hành và tác vụ đồng bộ. Detail bổ sung Array UUID, level, số device, role/slot và trạng thái từng thành viên.

Phải đọc cả hai thay vì chỉ tìm [UU]. Ví dụ cần phân biệt:

- Array active nhưng degraded.
- Hai device đã có mặt nhưng một device còn rebuilding.
- Có spare chưa trở thành active sync.
- Tác vụ resync/check/repair/reshape đang chạy.
- Tên device khác nhưng Array UUID vẫn là nguồn đã ghi.

Mã 0 thông thường của detail cho biết công cụ đã lấy được thông tin hữu ích; không tự là một chứng nhận array khỏe hoặc dữ liệu đúng.

Ghi thời gian các lần đọc. Trong lúc recovery, hai đầu ra lấy cách nhau có thể phản ánh các mốc tiến độ khác nhau.

### 12.2. Đọc sysfs đúng device kernel, không đoán md0

Sau khi đường array đã xác minh:

```bash
md_kernel=$(basename -- "$(readlink -f -- "$array")")
md_sys="/sys/block/$md_kernel/md"
printf 'Kernel device: %s\n' "$md_kernel"
test -d "$md_sys"

cat "$md_sys/array_state"
cat "$md_sys/degraded"
cat "$md_sys/sync_action"
```

Chỉ đọc khi test directory đạt và tên kernel trỏ đúng array. Không tự thay md_kernel thành md0 khi path không tồn tại.

Degraded thường là số lượng device thiếu so với cấu hình; sync_action cho biết công việc đồng bộ/kiểm tra hiện tại. Array_state cần đọc theo tài liệu, không coi mọi trạng thái ngoài chữ clean là lỗi dữ liệu.

Các thuộc tính còn có thể cho phép ghi để điều khiển MD. Bài **chỉ dùng cat**, không echo vào sysfs để ép state hoặc bắt đầu repair. Ý nghĩa trạng thái được giải thích trong [tài liệu kernel MD](https://docs.kernel.org/admin-guide/md.html).

### 12.3. Log và sức khỏe thành viên

```bash
sudo journalctl -k -b --no-pager
```

Chọn thông báo liên quan đúng array/thành viên và thời điểm. Một dòng lỗi mang tên loop hoặc sd khác không tự thuộc lab.

Trên phần cứng thật, cần kết hợp serial/WWN, slot vật lý, log controller và chỉ số sức khỏe theo giao thức phù hợp. Một thành viên bị MD đánh dấu faulty chưa mô tả nguyên nhân cuối: có thể thiết bị, cáp, controller, nguồn điện hoặc sự cố đường đi.

Không thay ổ theo tên /dev/sdb trong một phiên cũ. Trước thao tác vật lý phải đối chiếu nguồn bền vững với vị trí thật.

### 12.4. Array khỏe chưa chứng minh ứng dụng đúng

Các bản mirror in-sync có thể cùng chứa tệp bị xóa nhầm, nội dung sai do ứng dụng hoặc dữ liệu mà người dùng không muốn. RAID không biết giá trị đúng của nội dung.

Nghiệm thu cần có checksum/bản đối chiếu, kiểm tra metadata filesystem và kiểm tra ứng dụng theo mục tiêu. Với database còn phải xem recovery và tính nhất quán nghiệp vụ.

Lab chỉ đọc tệp proof, nên kết luận giới hạn ở dữ liệu thử đó; không ghi “toàn bộ dữ liệu không mất” khi chưa có căn cứ.

## 13. Giám sát tự động và người nhận cảnh báo

### 13.1. Có monitor không có nghĩa cảnh báo đã tới nơi

Một thiết kế monitoring cần nêu:

- Array nào được theo dõi, bao gồm degraded/rebuild/spare failure theo khả năng.
- Process/service nào thực hiện.
- Kênh nhận cảnh báo được cấu hình.
- Ai trực và thời gian phản ứng yêu cầu.
- Cách thử luồng cảnh báo trong môi trường được phép.
- Cách chứng minh cảnh báo đã tới người/hệ thống nhận.

Một service active với MAILADDR chưa kiểm chứng hoặc chương trình nhận lỗi có thể không tạo khả năng phản ứng thực tế.

Bài không gửi mail, gọi webhook hoặc tạo cảnh báo thử ra ngoài. Việc kiểm thử kênh liên lạc phải là tác vụ được cho phép, với người nhận biết đây là diễn tập.

### 13.2. Đọc thành phần được gói Ubuntu cung cấp

Không giả định mọi bản Ubuntu có cùng unit đang bật. Khảo sát:

```bash
systemctl list-unit-files 'md*'
systemctl list-timers --all 'md*'
```

Sau khi xác định đúng monitor unit thực có:

```bash
monitor_unit='<TEN_UNIT_MONITOR_THAT_DA_XAC_NHAN>'
systemctl cat "$monitor_unit"
systemctl status "$monitor_unit" --no-pager
sudo journalctl -u "$monitor_unit" --since "7 days ago" --no-pager
```

Thay placeholder bằng tên từ inventory; không khởi động unit chỉ để đọc status. Đọc ExecStart, cấu hình nó tham chiếu và điều kiện bỏ qua nếu có.

Nếu môi trường không dùng systemd/monitor unit, ghi nhận và xác định cơ chế thật. Không tự dựng daemon thứ hai song song chỉ để có process tên mdadm.

### 13.3. Cấu hình monitoring phải được rà đúng phạm vi

Ubuntu/Debian thường dùng /etc/mdadm/mdadm.conf. Các dòng ARRAY hỗ trợ nhận diện array; các lựa chọn monitor/đích cảnh báo có mục đích riêng. Một file cấu hình không tự tạo vòng phản ứng nếu dịch vụ/kênh nhận chưa hoạt động.

Không ghi đè toàn file bằng đầu ra scan và không chèn trùng dòng ARRAY sau mỗi lần chạy bài. Cấu hình cần được đối chiếu với UUID và các array đang quản lý, theo [mdadm.conf](https://manpages.debian.org/bookworm/mdadm/mdadm.conf.5.en.html).

Lab không sửa file này. Nếu có yêu cầu triển khai thật, trước hết tạo bản thay đổi cụ thể, backup cấu hình, kiểm tra xung đột và thử đúng môi trường.

### 13.4. Thử quy trình phản ứng cũng cần có mục tiêu

Diễn tập fail B trong bài giúp quan sát trạng thái, không tự chứng minh email/SMS/cảnh báo ngoài host. Báo rõ hai phép thử độc lập.

Quy trình phản ứng cần có người quyết định: xác minh nguồn còn tốt, bảo toàn dữ liệu, giảm tải khi cần, chuẩn bị thiết bị thay, theo dõi rebuild và khôi phục mức dự phòng. Chỉ nhận được một thông báo degraded mà không có hồ sơ thành viên/slot vẫn chưa đủ để thay đúng ổ.

## 14. Resync, recovery và kiểm tra định kỳ khác nhau

### 14.1. Đồng bộ không phải cùng một tác vụ ở mọi thời điểm

Trong bài:

- Đồng bộ ban đầu làm các bản của array mới đạt trạng thái tương ứng.
- Recovery/rebuild đưa thành viên thay thế C trở thành bản hiện hành.
- Assemble nhận diện và ghép lại từ metadata đã có.
- Kiểm tra định kỳ đối chiếu tính nhất quán theo cơ chế MD.
- Filesystem check xem cấu trúc filesystem, có điều kiện offline/online riêng.

Tên tiến trình/state thực có thể khác theo version, bitmap và hoàn cảnh. Đọc sync_action và detail để biết công việc đang diễn ra, không dùng từ rebuild cho mọi việc có thanh phần trăm.

### 14.2. Kiểm tra mirror/parity không xác định nội dung đúng nghiệp vụ

Một mismatch cho biết có khác biệt ở phạm vi được đối chiếu theo cơ chế kiểm tra. Nó không tự chỉ ra tệp nào đúng hoặc bên nào phải tin.

Đọc mismatch_cnt, nếu phù hợp với array/công việc đã được xác nhận, là đọc số liệu khối/sector theo cách kernel tính; không phải số file bị hỏng. Không chuyển một số mismatch thành lệnh repair hàng loạt mà chưa xem lỗi đọc, thời điểm và workload.

Bài không bắt đầu check/repair bằng sysfs. Lịch kiểm tra tạo I/O đáng kể cần được xem với tải và chính sách môi trường.

### 14.3. Write-intent bitmap có mục đích khác backup

Bitmap có thể giúp theo dõi vùng cần đồng bộ lại trong những trường hợp hỗ trợ. Nó không lưu lịch sử tệp để khôi phục xóa nhầm và không chứng minh dữ liệu ứng dụng nhất quán.

Đừng tắt/bật bitmap như cách chữa mọi rebuild chậm. Cần hiểu array, workload và phiên bản; việc thay cấu hình đó nằm ngoài lab.

Không bỏ chờ đồng bộ ban đầu chỉ vì có bitmap hoặc hai backing file đều mới. Điều kiện diễn tập lỗi vẫn là array đã đạt hai bản in-sync.

## 15. Triển khai bền qua boot là công việc riêng

### 15.1. Vì sao không đưa loop lab vào cấu hình hệ thống?

Loop device của bài được cấp từ các file trong phiên hiện tại. Sau reboot chúng có thể không tồn tại hoặc mang số khác; Array UUID không tự tạo lại loop association.

Vì vậy bài **không sửa mdadm.conf, fstab hoặc initramfs** cho lab và không yêu cầu reboot. Giữ file image không đồng nghĩa array đã có khả năng tự cung cấp qua boot.

Thêm một dòng ARRAY rồi mount bằng filesystem UUID không giải quyết lớp nguồn chưa tồn tại. Cần cơ chế cung cấp nguồn đúng thứ tự nếu thiết kế thật dùng image, nhưng đó là phạm vi khác.

### 15.2. Với thiết bị thật, cần hai định danh ở hai lớp

Một hồ sơ triển khai cần ghi:

- Các member được nhận diện bằng serial/WWN/đường ổn định và slot.
- Array UUID, metadata, level, số device và tên logic.
- Filesystem UUID/type và mountpoint.
- Cách assemble ở boot/udev hoặc giai đoạn sớm.
- Dependency ứng dụng và hành vi nếu array degraded/không có mặt.
- Monitoring, cảnh báo và backup độc lập.

Có thể xem một dòng cấu hình gợi ý cho **đúng array** bằng:

```bash
sudo mdadm --detail --brief "$array"
```

Đầu ra chỉ là dữ liệu để rà soát, không phải lệnh append vào cấu hình. Kiểm tra UUID, tên và các trường trước khi dùng trong nhiệm vụ triển khai thật.

### 15.3. Root trên RAID có điều kiện khác data array

Nếu array phục vụ root/boot hoặc phải xuất hiện trong initramfs, gói, metadata, bootloader và cấu hình giai đoạn sớm cần kế hoạch riêng. Dùng data array thành công trong một phiên không chứng minh boot được khi một ổ mất.

Không chạy update-initramfs hoặc cài bootloader lên các loop member để “hoàn thiện” lab. Với hệ thống thật, cập nhật phần boot theo quy trình đã xác định, có console và thử phục hồi phù hợp.

Fstab cho phép boot tiếp bằng một chính sách nào đó không tự làm ứng dụng an toàn khi nguồn vắng. Ứng dụng có thể ghi vào thư mục nền nếu mount không có; cần dependency và xác minh đúng source.

## 16. Khôi phục sự cố thật: nhận diện trước khi cho ghi

Diễn tập biết rõ A tốt, B bị đánh dấu lỗi có chủ ý và C mới. Một sự cố thật có thể không có sự chắc chắn đó.

### 16.1. Giữ bằng chứng và tránh tạo metadata mới

Trước hành động phục hồi, cần thu:

1. Topology thiết bị, serial/WWN/slot và dung lượng theo byte/sector.
2. Array UUID/metadata/level/role từ examine từng member.
3. Events, thời điểm và trạng thái ghi nhận được.
4. Log lỗi, các lần mất điện/thay ổ/thử lệnh trước đó.
5. Người dùng filesystem, LVM/mã hóa phía trên và trạng thái mount.
6. Backup hoặc bản bảo toàn nguồn trước tác vụ có thể ghi.

Không dùng create vì “array cũ không xuất hiện”. Không dùng --zero-superblock, wipefs -a hoặc mkfs để làm metadata sạch trước khi hiểu dữ liệu.

Nếu nhiều member khác lịch sử hoặc còn ít hơn số bản cần thiết, dừng để lập kế hoạch phục hồi với chuyên môn phù hợp. Một lệnh force có thể bỏ hàng rào đang giúp ngăn trộn dữ liệu không tương thích.

### 16.2. Không chọn thành viên theo tên hoặc một con số duy nhất

Tên /dev/sdX thay đổi, một ổ vừa thay có thể có metadata khác, một bản cũ có thể được gắn lại sau nhiều lần ghi mới. Cần đối chiếu cả lịch sử và vai trò.

Events cao/thấp là một phần bằng chứng; nó không thay kiến thức về dữ liệu đã ghi và các thao tác trước. Đừng xóa một member chỉ vì một ảnh chụp metadata nhìn “cũ hơn” khi chưa có bản bảo toàn.

Với lỗi đọc trên nguồn duy nhất còn lại, rebuild tạo tải đọc có thể đụng vào vùng chưa đọc được. Cần cân nhắc backup/thu ảnh/phục hồi thích hợp trước khi bắt đầu một tác vụ ghi kéo dài.

### 16.3. Mức RAID khác có giới hạn phục hồi khác

Không suy một RAID1 degraded đã đọc proof được thành quy trình cho RAID5/6 dirty và degraded. Parity, số thành viên thiếu và các lần ghi chưa hoàn tất tạo ràng buộc riêng.

Một reshape thay level/device count/layout có rủi ro và yêu cầu backup/metadata riêng. Thay B bằng C cùng phạm vi trong bài không là reshape tăng dung lượng.

Nếu mục tiêu thật là mở rộng array hoặc đổi mức RAID, tách thành nhiệm vụ khác; không thêm --grow vào chuỗi phục hồi thành viên chỉ để dùng ổ mới lớn hơn.

### 16.4. Phục hồi storage chưa kết thúc phục hồi ứng dụng

Sau khi assemble/rebuild, còn phải xác minh filesystem ở đúng lớp, dữ liệu/backup và recovery ứng dụng. Fsck sửa cấu trúc không tự tạo lại nội dung bị mất hoặc bảo đảm giao dịch database đúng.

Không chạy checker sửa trực tiếp lên member hoặc filesystem đang mount. Array có thể là nền của LVM/LUKS nên cần nhận diện đường đi tới filesystem thật trước.

Khi chưa có đủ căn cứ cho một lệnh ghi, báo rõ trạng thái và điểm thiếu. Dừng có lý do thường bảo toàn nhiều lựa chọn hơn thử mọi cách ép assemble.

## 17. Thu dọn lab từ trên xuống

### 17.1. Giữ log và trạng thái cuối

Trước khi dừng, ghi kết quả cuối: Array UUID, A/C active sync, B cũ ngoài array, filesystem UUID và hash proof. Giữ thông tin backing file của cả ba.

Đừng gọi một array còn degraded là đã phục hồi xong chỉ vì tệp đọc được. Nếu bài chưa đạt rebuild, báo đúng trạng thái trước khi thu dọn hoặc giữ nguồn để phân tích.

### 17.2. Unmount rồi stop riêng array

Khi không còn người dùng dữ liệu thử:

```bash
cd /
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,UUID
sudo umount "$mount_dir"
final_umount_rc=$?
printf 'final umount rc=%s\n' "$final_umount_rc"
```

Chỉ tiếp tục khi thành công và không còn mount/bind/namespace dùng array:

```bash
findmnt --source "$array_device_id" -o SOURCE,TARGET,FSTYPE
sudo mdadm --detail "$array"
sudo mdadm --stop "$array"
final_stop_rc=$?
printf 'final stop rc=%s\n' "$final_stop_rc"
cat /proc/mdstat
```

Nếu array_device_id đã đổi sau assemble, đọc lại bằng lsblk trước truy vấn; không dùng số major:minor cũ để tuyên bố nguồn mới offline.

Dừng **đúng array đã ghi UUID**, không dùng stop --scan. Nếu đã stop từ trước, không assemble lại chỉ để dừng thêm một lần; đọc trạng thái và thực hiện phần kiểm tra còn phù hợp.

### 17.3. Detach từng loop sau khi không còn holder

Đọc cây/association và chứng minh không còn MD/mount dùng ba loop:

```bash
lsblk -o NAME,PATH,TYPE,FSTYPE,MOUNTPOINTS "$member_a" "$member_b" "$member_c"
sudo losetup --list --output NAME,BACK-FILE "$member_a" "$member_b" "$member_c"
```

Đối chiếu A/B/C vẫn trỏ đúng các image của lab, không phải device mới được cấp lại. Sau đó:

```bash
sudo losetup --detach "$member_a"
sudo losetup --detach "$member_b"
sudo losetup --detach "$member_c"
sudo udevadm settle

sudo losetup --associated "$image_a"
sudo losetup --associated "$image_b"
sudo losetup --associated "$image_c"
```

Không còn association là kết quả mong đợi. Không dùng detach-all vì loop khác có thể thuộc Snap, phần mềm hoặc bài khác.

Detach không xóa superblock/dữ liệu trong image. Nếu gắn lại sau này, metadata có thể được hệ thống nhận diện/assemble; cần có kế hoạch rõ. B đã loại là bản cũ, phải được ghi nhãn theo vai trò, không đem ghép tùy ý với A/C.

### 17.4. Giữ hay xóa image là lựa chọn riêng

Có thể giữ ba image và report để đối chiếu. Muốn bỏ lab, trước hết chắc mọi path nằm trong thư mục lab thật, không còn association/holder/mount và không có dữ liệu cần giữ.

Bài không chạy xóa superblock hoặc xóa cả thư mục đệ quy. Những thao tác đó phá khả năng nhận diện/giữ nội dung và cần đúng mục tiêu loại bỏ dữ liệu.

Rmdir chỉ dùng cho mount_dir do bài tạo sau khi nó unmounted và rỗng. Không thay bằng rm -rf khi thư mục còn nội dung chưa hiểu.

Xóa file image không là chứng nhận tiêu hủy mọi bản trong snapshot/backup của VM. Tác vụ tiêu hủy an toàn có phạm vi riêng.

## 18. Bảng xử lý lỗi có phạm vi

| Quan sát | Cần làm rõ | Hành động trước bước tiếp |
|---|---|---|
| Nguồn mới có chữ ký cũ | Nhầm file/loop hoặc nguồn không thật sự mới. | Dừng create; đối chiếu backing, không wipe để ép khớp. |
| Tên MD đã dùng | Có array khác hoặc lab cũ. | Nhận diện UUID/trạng thái, không stop nguồn khác lấy tên. |
| Create thành công nhưng đang resync | Chưa đủ điều kiện hai bản in-sync. | Chờ và đọc lại trước mô phỏng fail. |
| Detail lấy được thông tin với mã 0 | Có thể vẫn degraded. | Đọc state, device counts và danh sách thành viên. |
| Sau fail B, array không đọc được proof | Nguồn còn lại hoặc mount có vấn đề. | Dừng remove/add, bảo toàn và đọc log/source. |
| Add C báo nhỏ hơn yêu cầu | Sector/range usable không đủ. | Đọc kích thước/component, không force. |
| Add C xong nhưng còn recovery | Thành viên mới chưa hoàn tất đồng bộ. | Theo dõi tới in-sync; chưa báo phục hồi xong. |
| Recovery chậm | Tải, thiết bị hoặc lỗi đọc có thể chi phối. | Đọc log/tải, không chỉnh tốc độ toàn máy máy móc. |
| Assemble báo UUID/member không phù hợp | Nguồn khác lịch sử hoặc chọn sai. | Giữ metadata/bằng chứng, không create/force. |
| Array xuất hiện ở mdN khác | Có thể tên kernel khác với bản ghi. | Nhận diện theo Array UUID và thành viên, không đoán. |
| Stop báo busy | Còn filesystem/LVM/reader/lớp khác. | Dừng đúng lớp trên; chưa detach loop. |
| Rebuild đạt nhưng ứng dụng lỗi | Dữ liệu/cấu trúc/nghiệp vụ chưa đạt. | Kiểm tra đúng lớp và restore khi cần. |
| Monitor active nhưng chưa nhận cảnh báo | Kênh nhận hoặc phạm vi chưa được thử. | Ghi giới hạn và lập phép thử được cho phép. |

Một giải pháp chẩn đoán tốt thu hẹp nguồn nghi vấn. Nó không thêm các tùy chọn bỏ kiểm tra chỉ để lệnh bớt báo lỗi.

## 19. Báo cáo thực hành

```text
Môi trường:
- Ubuntu/kernel/mdadm:
- VM và nơi chứa image:
- Phạm vi được phép tạo/làm lỗi:
- Giới hạn không có dự phòng vật lý độc lập:

Nguồn:
- Image A/B/C và kích thước:
- Loop/backing đối chiếu:
- Array path, Array UUID, metadata, level:
- Filesystem UUID và mountpoint:
- Hash/bản proof ngoài array:

Các mốc:
- Sau create và sau initial sync:
- Trước fail: hai thành viên active sync:
- Fail/remove đúng B: mã/trạng thái:
- Degraded: proof có khớp không:
- Add C và tiến độ recovery:
- Sau rebuild: A/C in-sync, B ngoài:
- Stop/assemble: cặp nguồn và UUID dùng:
- Proof sau assemble:

Monitoring:
- Proc/detail/sysfs/log đã đọc:
- Cơ chế tự động thực tế:
- Kênh cảnh báo đã thử hay chưa:
- Check/repair định kỳ đã chạy hay chỉ khảo sát:

Kết thúc:
- Trạng thái array và mount:
- Loop đã detach hay còn giữ:
- Image/metadata/report giữ ở đâu:
- Lỗi/cảnh báo chưa giải quyết:
- Chưa cấu hình boot, chưa thử phần cứng thật:
```

Kết luận phải tách việc tạo, rebuild và đọc dữ liệu. Ví dụ “add thành công, recovery đang chạy” là báo cáo trạng thái trung gian; chưa ghi “khôi phục dự phòng hoàn tất”.

Nếu chỉ phân tích vì không có VM hỗ trợ loop/MD, ghi phần thực hành chưa làm. Không đưa đầu ra mẫu vào cột quan sát như kết quả máy thật.

## 20. Bài tập tự kiểm tra

Các câu hỏi là tình huống độc lập, không yêu cầu chạy thêm lệnh lên nguồn của bạn.

1. Hai thành viên RAID1 mỗi cái là tệp 1 GiB trên cùng ổ VM. Có thể kết luận chịu mất một ổ vật lý không? Vì sao?
2. Sau create, array active nhưng còn resync. Có được fail B ngay để thử không? Điều kiện nào phải đạt trước?
3. Array có A/B; bạn muốn tạo ext4. Đích đúng là member A, member B hay MD device? Với array cũ cần assemble thì có chạy mkfs không?
4. Proc/mdstat cho một slot gạch dưới và detail báo degraded, nhưng proof đọc đúng. Điều gì đã được chứng minh và điều gì chưa?
5. Fail và remove khác nhau thế nào trong lab? Remove B có xóa sạch metadata cũ trên nó không?
6. Add C trả thành công; detail vẫn có spare rebuilding. Có thể báo đã đủ hai bản in-sync chưa?
7. B đã bị loại, sau đó A/C rebuild và có thêm cập nhật. Vì sao không assemble A/B/C như ba bản ngang hàng chỉ vì cùng Array UUID?
8. Sau stop, metadata A/C còn nguyên. Nên create hay assemble để dùng lại? Vì sao không dùng create làm cách chữa array không xuất hiện?
9. Có md127 sau một lần assemble. Làm sao xác định nó có phải array lab thay vì dựa vào số device?
10. Monitor service active nhưng chưa thử đích cảnh báo. Có thể báo quy trình cảnh báo hoàn tất chưa?
11. Một mismatch count khác 0 có tự chỉ ra tệp đúng và bản cần dùng không?
12. Rebuild hoàn tất nhưng một tài liệu đã bị xóa trước đó vẫn không có. Có phải rebuild lỗi không?
13. Loop image còn nguyên sau reboot. Vì sao chưa thể kết luận array tự assemble/mount được?
14. Stop báo busy; bạn định detach A/C trước. Vấn đề của thứ tự đó là gì?
15. Trên nguồn thật, examine cho các member có lịch sử/Events không rõ và log I/O error. Có nên --force assemble để xem có mount được không?

## 21. Gợi ý tự đối chiếu

1. Không. Các loop là nguồn logic cùng phụ thuộc một ổ/filesystem/VM; đây là mô phỏng quản lý thành viên, không là phạm vi lỗi vật lý độc lập.
2. Chưa. Cần initial sync hoàn tất, A/B active sync và không degraded/lỗi chưa xử lý, proof/backup và nhận diện nguồn đúng trước diễn tập.
3. Mkfs trên MD device mới đã xác minh, không trên từng member. Với array cũ, assemble/nhận diện và dùng filesystem hiện hữu; không mkfs để dùng lại dữ liệu.
4. Có bằng chứng array degraded còn cung cấp đúng tệp proof tại thời điểm đọc. Chưa chứng minh mọi block khỏe, dự phòng đã khôi phục hoặc an toàn khi mất thêm thành viên.
5. Fail đánh dấu thành viên không còn dùng như bản active theo thao tác; remove bỏ thành viên phù hợp khỏi array đang quản lý. Metadata/dữ liệu cũ có thể vẫn còn trên B.
6. Chưa. Phải chờ recovery xong, A/C active sync, không degraded/lỗi và dữ liệu đối chiếu đạt.
7. B có thể chứa lịch sử cũ sau mốc bị loại; cùng UUID chưa đồng nghĩa cùng phiên bản dữ liệu. Cần cặp hiện hành và hồ sơ rebuild, không ghép nguồn stale theo đoán.
8. Assemble từ metadata hiện hữu phù hợp. Create khởi tạo metadata mới, có thể phá điều kiện phục hồi và không biết lịch sử dữ liệu đúng.
9. Đọc Array UUID, level, metadata, thành viên/role và major:minor/source khi mount. Tên mdN có thể thay, không là bản sắc dữ liệu.
10. Chưa. Process hoạt động khác với cảnh báo tới đúng người/hệ thống và có phản ứng; cần phép thử kênh được cho phép, phạm vi và bằng chứng.
11. Không. Đó là số liệu đối chiếu mức khối/sector theo cơ chế, không bản đồ tệp đúng/sai. Cần phân tích và dữ liệu tin cậy/backup.
12. Không nhất thiết. RAID phản ánh trạng thái hiện tại và rebuild dự phòng, không là lịch sử phục hồi xóa nhầm. Cần backup/phiên bản độc lập.
13. Loop association có thể chưa được tạo, số loop khác và lớp nguồn chưa sẵn sàng. UUID array không tự dựng lại tệp thành device; lab không cấu hình boot.
14. Lớp MD/filesystem còn có thể dùng nguồn; detach trước làm mất kiểm soát/trì hoãn tháo mà chưa xử lý người dùng. Phải dừng lớp trên, stop array rồi detach đúng loop.
15. Không tự ép. Cần bảo toàn nguồn/metadata, xác định lịch sử và chọn kế hoạch phục hồi phù hợp. Force có thể trộn nguồn hoặc tạo ghi làm mất lựa chọn; một lần mount được chưa chứng minh dữ liệu đúng.

## 22. Tiêu chí hoàn thành

Bạn hoàn thành bài khi có thể:

- Chỉ ra đúng backing file, loop member, MD array và filesystem.
- Phân biệt create, examine, detail, manage, assemble và stop.
- Tạo RAID1 lab từ nguồn mới, chờ đủ bản in-sync trước làm lỗi.
- Fail/remove đúng B, đọc trạng thái degraded và giữ nguồn A đã xác minh.
- Add C, theo dõi recovery tới hoàn tất và đối chiếu dữ liệu.
- Stop/assemble lại từ cặp hiện hành, không format lại.
- Đọc monitoring và nêu giới hạn của cảnh báo chưa thử.
- Từ chối các suy luận không có căn cứ từ lab sang nguồn hỏng thật.
- Thu dọn từ trên xuống, giữ hồ sơ thành viên cũ và trạng thái cuối rõ ràng.

Kết quả cần đạt là một quy trình tạo, theo dõi và tái lập dự phòng có bằng chứng, đồng thời biết lúc nào phải dừng để bảo toàn dữ liệu trước khi chọn bước phục hồi tiếp.
