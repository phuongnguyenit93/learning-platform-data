# Quản lý đĩa mã hóa LUKS với cryptsetup

## 1. Mục tiêu và phạm vi thực hành

LUKS giúp quản lý lớp mã hóa cho thiết bị khối trên Linux. Trên Ubuntu, cryptsetup là công cụ dòng lệnh để tạo container LUKS, quản lý cách mở khóa và tạo hoặc đóng mapping dm-crypt.

Sau bài này, bạn có thể:

- Phân biệt thiết bị chứa LUKS, mapping đã mở khóa và filesystem bên trong.
- Tạo một container LUKS2 mới trong môi trường thử, mở khóa, tạo ext4 và kiểm tra dữ liệu sau khi đóng/mở lại.
- Đọc metadata, quản lý nhiều passphrase bằng keyslot và kiểm tra khóa mới trước khi bỏ khóa cũ.
- Sao lưu header, giải thích giới hạn phục hồi và nhận diện rủi ro của bản sao header cũ.
- Hiểu vai trò khác nhau của crypttab và fstab khi triển khai volume dữ liệu mã hóa.

Môi trường minh họa là Ubuntu 24.04 LTS trong VM có quyền sudo, console và đủ RAM để cryptsetup chạy cơ chế dẫn xuất khóa. Các tùy chọn cần được đối chiếu với `cryptsetup --version` và man page trên máy thực hành.

Bài dùng **tệp thử mới 512 MiB gắn qua loop device**, không chọn một phân vùng thật trên máy. Dữ liệu trong tệp được phép tạo lại. Không thay biến loop_dev bằng ổ gốc, phân vùng /home, swap, thành viên RAID, volume LVM hoặc đĩa đang chứa dữ liệu.

Hai thao tác tạo mới trong bài có tác động ghi:

- luksFormat khởi tạo metadata LUKS trên nguồn.
- mkfs.ext4 tạo filesystem mới trên mapping đã mở khóa.

Đây không phải quy trình mã hóa tại chỗ một filesystem đang có dữ liệu. Không dùng luksFormat như một cách “bật mã hóa” cho phân vùng hiện hữu; thao tác đó có thể làm mất khả năng truy cập dữ liệu cũ. Cảnh báo của lệnh được nêu trong [cryptsetup-luksFormat](https://manpages.ubuntu.com/manpages/noble/man8/cryptsetup-luksFormat.8.html).

Các khối lệnh là ví dụ cho **Bash trong VM Ubuntu**. Chạy từng bước, đọc kết quả và dừng khi điều kiện không đạt; không ghép cả bài thành script tự động. Không có yêu cầu reboot, chỉnh root mã hóa, reencryption, resize hoặc thử phá header.

## 2. Ba lớp phải luôn nhận diện đúng

```text
container.img                 Tệp mới dùng làm nguồn thử
     |
/dev/loopN                    Thiết bị khối chứa header và dữ liệu mã hóa
     | cryptsetup open
/dev/mapper/luks_lab_demo      Mapping dm-crypt, giao diện khối đã giải mã
     | filesystem ext4
thư mục mount                 Nơi ứng dụng nhìn thấy tệp và thư mục
```

LUKS là định dạng quản lý metadata và vật liệu mở khóa. Dm-crypt trong kernel thực hiện mã hóa/giải mã I/O của thiết bị khối; ext4 nằm bên trên mapping. Thao tác ghi qua mapping được mã hóa trước khi xuống nguồn. Vai trò dm-crypt được mô tả trong [tài liệu kernel](https://www.kernel.org/doc/html/latest/admin-guide/device-mapper/dm-crypt.html).

| Thành phần | Ví dụ trong bài | Thao tác phù hợp |
|---|---|---|
| Nguồn chứa LUKS | loop_dev đã đối chiếu với container.img | luksDump, luksUUID, luksAddKey, sao lưu header. |
| Tên mapping | luks_lab_demo | cryptsetup status và close. |
| Thiết bị đã mở khóa | /dev/mapper/luks_lab_demo | Tạo/đọc filesystem, mount và kiểm tra UUID ext4. |
| Thư mục mount | Thư mục mnt riêng của bài | Đọc tệp sau khi xác minh mount đúng nguồn. |

LuksFormat trên nguồn và mkfs trên mapping là hai bước khác nhau. Mkfs trực tiếp lên loop_dev sau khi đã tạo LUKS có thể phá header; luksFormat lên mapping đã giải mã cũng là nhầm lớp.

Một mapping active chỉ chứng minh lớp khối đã mở, chưa chứng minh ext4 đã mount. Một thư mục tồn tại chưa chứng minh filesystem cần dùng đang được gắn vào đó.

## 3. Passphrase, volume key và keyslot

Passphrase là bí mật người dùng nhập để mở một keyslot. Cơ chế PBKDF làm tăng chi phí thử passphrase; keyslot lưu vật liệu bảo vệ khóa volume. Khi mở khóa hợp lệ, cryptsetup thiết lập mapping để kernel sử dụng khóa volume.

Nhiều passphrase thông thường có thể mở cùng một volume thông qua các keyslot khác nhau. Chúng không tạo nhiều bản ext4 độc lập và không phân quyền theo tài khoản Linux. Ai mở được volume và có quyền truy cập hệ thống phù hợp vẫn tiếp cận cùng dữ liệu.

LUKS1 có tối đa 8 keyslot; LUKS2 hỗ trợ tối đa 32, phụ thuộc dung lượng vùng keyslot và tham số. Không mặc định mọi container luôn còn chỗ để thêm khóa. Xem trạng thái thực bằng luksDump; giới hạn được mô tả trong [cryptsetup-open](https://manpages.ubuntu.com/manpages/noble/man8/cryptsetup-open.8.html).

Bài chọn rõ LUKS2 khi tạo mới, giữ các tham số thuật toán/PBKDF mặc định phù hợp của bản cryptsetup cài đặt. Không giảm chi phí PBKDF để lệnh chạy nhanh hơn, không vô hiệu hóa cơ chế khóa metadata và không chọn cipher theo một câu lệnh cũ trên mạng.

Đổi passphrase thông thường không đồng nghĩa mã hóa lại toàn bộ dữ liệu bằng volume key mới. Nếu khóa volume đã lộ, thay passphrase không giải quyết được sự cố đó. Lệnh dump volume key có thể xuất bí mật đủ để bỏ qua passphrase, nên bài chỉ dùng luksDump thông thường, không thêm tùy chọn xuất volume key. Xem [cryptsetup-luksDump](https://manpages.ubuntu.com/manpages/noble/man8/cryptsetup-luksDump.8.html).

### Giới hạn bảo vệ cần hiểu

Mục tiêu chính của cấu hình trong bài là bảo mật dữ liệu lưu trữ khi nguồn chưa được mở khóa. Nó không ngăn người có quyền cao đọc dữ liệu từ mapping đang mở, không thay thế quyền truy cập ext4 và không thay thế backup dữ liệu.

Chế độ mã hóa đĩa thông thường cũng không mặc nhiên cung cấp tính toàn vẹn có xác thực cho từng sector. Không kết luận “LUKS2 phát hiện mọi sửa đổi độc hại” chỉ dựa vào phiên bản định dạng. Cấu hình integrity là chủ đề riêng.

Giữ passphrase trong nơi quản lý bí mật phù hợp. Không ghi vào lệnh, biến môi trường, lịch sử shell, bài nộp, ảnh màn hình hoặc tệp ghi log terminal. Không bật shell tracing trong phiên nhập bí mật.

## 4. Chuẩn bị công cụ và ghi bối cảnh

Kiểm tra công cụ có sẵn:

```bash
cat /etc/os-release
cryptsetup --version
command -v cryptsetup losetup lsblk blkid findmnt mkfs.ext4 fallocate
```

Nếu VM thực hành chưa có cryptsetup, cài từ kho APT đã cấu hình:

```bash
sudo apt update
sudo apt install cryptsetup
```

Đọc phần xác nhận cài gói. Không cần Snap cho bài này. Các lệnh losetup, lsblk, findmnt thường đến từ bộ util-linux; mkfs.ext4 thuộc e2fsprogs. Nếu công cụ thiếu hoặc VM không cho tạo mapping, xử lý môi trường trước khi tiếp tục.

Trước khi tạo tệp, xem dung lượng filesystem chứa /var/tmp:

```bash
df -h /var/tmp
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS
```

Cần đủ chỗ cho image 512 MiB, metadata và các tệp báo cáo/header. Image thực hành không phải đĩa riêng bảo vệ được khi filesystem của VM hết chỗ.

Nếu đang trong container hoặc WSL với điều kiện thiết bị/quyền khác, kết quả có thể khác VM Linux đầy đủ. Không tự thêm quyền rộng hoặc thay thiết bị chỉ để vượt qua lỗi.

## 5. Tạo nguồn thử và đối chiếu loop device

### 5.1. Tạo thư mục riêng và image mới

Trong cùng một phiên Bash:

```bash
umask 077
lab_dir=$(mktemp -d /var/tmp/luks-lab.XXXXXX)
printf 'Thu muc thuc hanh: %s\n' "$lab_dir"
```

Chỉ tiếp tục khi mktemp thành công và lab_dir là thư mục mới đúng dưới /var/tmp. Ghi lại đường dẫn; nếu mất phiên shell, cần khôi phục biến từ bản ghi có căn cứ, không đoán loopN.

```bash
image="$lab_dir/container.img"
mount_dir="$lab_dir/mnt"
map_name="luks_lab_demo"
mapped_dev="/dev/mapper/$map_name"

test -d "$lab_dir"
test ! -e "$image"
test ! -e "$mapped_dev"
```

Cả ba phép test phải đạt. Nếu tên mapping đã tồn tại, dừng để kiểm tra chủ sở hữu; không đóng mapping đó nhằm lấy tên. Có thể chọn một tên mới chưa tồn tại rồi cập nhật mapped_dev tương ứng.

```bash
fallocate --length 512M "$image"
mkdir -- "$mount_dir"
ls -ld -- "$lab_dir" "$mount_dir"
ls -lh -- "$image"
```

Nếu fallocate không được hỗ trợ hoặc báo hết chỗ, dừng. Không dùng lại một image có sẵn hoặc tự đổi sang phân vùng thật. Thư mục mnt vừa tạo phải rỗng và chưa mount.

### 5.2. Gắn tệp vào một loop device

```bash
loop_dev=$(sudo losetup --find --show --nooverlap "$image")
printf 'Loop device: %s\n' "$loop_dev"
sudo losetup --list --output NAME,BACK-FILE "$loop_dev"
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,MOUNTPOINTS "$loop_dev"
```

Đọc kết quả để xác nhận:

- loop_dev là thiết bị loop, dung lượng đúng image mới.
- BACK-FILE là đường dẫn tuyệt đối chính xác của container.img vừa tạo.
- Chưa có filesystem hay mapping con đang sử dụng nguồn.
- Không có mount ngoài dự kiến.

Tùy chọn --nooverlap giúp tránh tạo nhiều loop mapping độc lập cho cùng backing file; không dùng nó làm lý do bỏ bước đối chiếu. Việc quản lý loop device được mô tả trong [losetup](https://manpages.ubuntu.com/manpages/noble/man8/losetup.8.html).

Có thể kiểm tra lại tên tệp nguồn bằng:

```bash
backing_file=$(sudo losetup --noheadings --raw --output BACK-FILE "$loop_dev")
printf 'Image:   %s\nBacking: %s\n' "$image" "$backing_file"
test "$backing_file" = "$image"
```

Nếu test không đạt, dừng trước mọi thao tác tạo mới. Tên /dev/loopN tự nó không chứng minh nguồn thuộc bài này.

### 5.3. Kiểm tra dấu vết trước bước ghi

```bash
sudo wipefs --no-act "$loop_dev"
findmnt --source "$loop_dev"
```

Với image mới của bài, không mong đợi chữ ký filesystem/LUKS cũ hoặc mount đang dùng nguồn. Findmnt không tìm thấy mount có thể trả mã khác 0; đây là truy vấn, không phải lỗi cần “sửa” bằng cách mount nguồn.

Wipefs ở đây chỉ đọc dấu vết với --no-act. Không đổi thành tùy chọn xóa. Nếu nhìn thấy nội dung không phù hợp với image mới, quay lại nhận diện nguồn; không xóa chữ ký để làm kết quả khớp mong muốn.

## 6. Khởi tạo LUKS2 trên nguồn mới

Đây là bước tạo container, chỉ dành cho loop_dev vừa được đối chiếu với image mới và chưa sử dụng. Đọc lại BACK-FILE ngay trước khi chạy:

```bash
sudo losetup --list --output NAME,BACK-FILE "$loop_dev"
sudo cryptsetup luksFormat --type luks2 "$loop_dev"
```

Cryptsetup yêu cầu xác nhận thao tác và nhập passphrase ban đầu. Trong bài gọi passphrase này là **A**, không phải chuỗi cần nhập nguyên văn. Chọn bí mật đủ mạnh và có cách giữ lại cho thời gian thực hành. Nhập trực tiếp tại prompt, xác nhận lại theo yêu cầu.

Không dùng --batch-mode, không tự động trả lời YES và không đưa passphrase qua echo. Nếu đường dẫn nguồn trong thông báo không đúng, hủy thao tác.

Ngay sau khi lệnh kết thúc, có thể ghi mã trả về:

```bash
format_rc=$?
printf 'luksFormat rc=%s\n' "$format_rc"
```

Chỉ đi tiếp khi lệnh thành công. Nếu đã tạo thành công rồi, **không chạy lại luksFormat** để thử xem kết quả có giống không.

Kiểm tra nhận diện:

```bash
sudo cryptsetup isLuks "$loop_dev"
sudo cryptsetup luksDump "$loop_dev"
sudo cryptsetup luksUUID "$loop_dev"
sudo blkid -p "$loop_dev"
```

Mong đợi định dạng LUKS2, một UUID LUKS và keyslot ban đầu đang được dùng. Ghi phiên bản, UUID và số slot theo đầu ra thật. Blkid trên lớp này thường nhận diện crypto_LUKS, chưa phải ext4.

Lệnh luksUUID không có tùy chọn đặt UUID chỉ đọc định danh. Không đổi UUID như một bước dọn lỗi thông thường; ý nghĩa lệnh được mô tả trong [cryptsetup-luksUUID](https://manpages.ubuntu.com/manpages/noble/man8/cryptsetup-luksUUID.8.html).

## 7. Mở khóa rồi tạo filesystem trên mapping

### 7.1. Mở mapping mới

Xác nhận mapped_dev chưa tồn tại, rồi nhập A khi được hỏi:

```bash
test ! -e "$mapped_dev"
sudo cryptsetup open --type luks "$loop_dev" "$map_name"
sudo cryptsetup status "$map_name"
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS "$loop_dev"
```

Status phải cho thấy mapping active và thiết bị nền đúng loop_dev. Thiết bị /dev/mapper tương ứng phải tồn tại. Không tiếp tục nếu open thất bại, tên bị chiếm hoặc device nền khác dự kiến.

Open tạo mapping, không tạo filesystem và không tự mount. Status báo tình trạng mapping theo [cryptsetup-status](https://manpages.ubuntu.com/manpages/noble/man8/cryptsetup-status.8.html).

### 7.2. Tạo ext4 đúng lớp

Chỉ bước đầu tiên trên **mapping mới, rỗng của bài** mới được tạo filesystem:

```bash
sudo cryptsetup status "$map_name"
sudo mkfs.ext4 -L LUKS_LAB "$mapped_dev"
```

Đọc lại đích /dev/mapper trước khi xác nhận. Không thêm -F để vượt cảnh báo và không thay mapped_dev bằng loop_dev. Nếu thấy chữ ký/dữ liệu không mong đợi, dừng để xác định nguyên nhân.

Mkfs.ext4 tạo cấu trúc ext4 và phá cấu trúc dữ liệu trước đó trên đích; công cụ không phải thao tác mở khóa. Xem [mke2fs/mkfs.ext4](https://manpages.ubuntu.com/manpages/noble/man8/mkfs.ext4.8.html).

Sau khi tạo thành công:

```bash
sudo blkid -p "$mapped_dev"
lsblk -o NAME,PATH,TYPE,FSTYPE,UUID,MOUNTPOINTS "$loop_dev"
```

Bây giờ cây thiết bị có hai định danh khác nhau: UUID LUKS ở loop_dev và UUID ext4 ở mapped_dev. Ghi rõ nhãn lớp trong báo cáo để không đảo chúng.

## 8. Mount, ghi dữ liệu thử và đóng đúng thứ tự

### 8.1. Gắn ext4 vào thư mục rỗng

Xác nhận mount_dir là thư mục mới của bài, chưa mount và chưa chứa dữ liệu:

```bash
findmnt --mountpoint "$mount_dir"
ls -la -- "$mount_dir"
```

Nếu target đã có mount hoặc nội dung ngoài dự kiến, dừng. Khi các điều kiện đúng:

```bash
sudo mount "$mapped_dev" "$mount_dir"
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,UUID,OPTIONS
```

Đối chiếu nguồn là mapping đúng, fstype ext4 và UUID filesystem vừa ghi nhận. Chỉ sau bước này mới ghi tệp thử:

```bash
printf '%s\n' 'Du lieu thu nghiem LUKS, khong chua bi mat.' |
  sudo tee "$mount_dir/proof.txt" >/dev/null

sudo cat -- "$mount_dir/proof.txt"
proof_hash=$(sudo sha256sum "$mount_dir/proof.txt" | awk '{print $1}')
printf 'SHA256 proof.txt: %s\n' "$proof_hash"
```

Không cần chown hoặc chmod toàn bộ filesystem để làm bài. Tệp kiểm chứng không chứa passphrase. Root ghi tệp ở đây là lựa chọn có phạm vi cho thư mục thử; quyền dữ liệu của ứng dụng thật cần được thiết kế riêng.

Đừng dùng df hoặc việc nhìn thấy tên thư mục làm bằng chứng duy nhất. Findmnt --mountpoint kiểm tra chính target; --target có thể trả về filesystem cha chứa đường dẫn khi mount mong đợi chưa tồn tại.

### 8.2. Gỡ filesystem rồi đóng mapping

Không để shell có working directory bên trong mount_dir; dừng mọi tiến trình thử đang dùng nó. Xác minh đúng nguồn trước khi gỡ:

```bash
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,UUID
sudo umount "$mount_dir"
```

Kiểm tra mã trả về ngay và truy vấn lại target. Chỉ đóng mapping sau khi umount thành công, không còn mount tại đó:

```bash
findmnt --mountpoint "$mount_dir"
sudo cryptsetup close "$map_name"
sudo cryptsetup status "$map_name"
test ! -e "$mapped_dev"
```

Kết quả mong đợi là mapping inactive, mapped_dev không còn tồn tại; status cho mapping inactive có thể trả mã khác 0. Close không xóa dữ liệu trong image. Nó gỡ mapping và xóa khóa tương ứng khỏi bộ nhớ kernel theo [cryptsetup-close](https://manpages.ubuntu.com/manpages/noble/man8/cryptsetup-close.8.html).

Nếu umount báo busy, chưa chạy close để ép vượt qua. Xác định shell/tiến trình dùng mount và dừng chúng theo quyền hạn. Không dùng force, lazy unmount, deferred close hoặc detach loop để che một trạng thái còn đang sử dụng.

Đóng mapping không thu hồi các bản sao plaintext đã được sao chép ra ngoài, log ứng dụng hoặc dữ liệu đã đi vào nơi lưu trữ khác. Phạm vi bảo vệ phải tính cả dữ liệu phát sinh trong lúc volume mở.

### 8.3. Mở lại và xác minh dữ liệu

Giữ loop_dev gắn với đúng image. Mở bằng A, mount lại và đọc dữ liệu:

```bash
sudo cryptsetup open --type luks "$loop_dev" "$map_name"
sudo cryptsetup status "$map_name"
sudo mount "$mapped_dev" "$mount_dir"
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,UUID

reopened_hash=$(sudo sha256sum "$mount_dir/proof.txt" | awk '{print $1}')
printf 'Truoc: %s\nSau:   %s\n' "$proof_hash" "$reopened_hash"
test "$reopened_hash" = "$proof_hash"
sudo cat -- "$mount_dir/proof.txt"
```

Chỉ tính là đạt khi mapping đúng nguồn, mount đúng ext4 và hash khớp. Hash trong bài xác nhận tệp thử đọc lại giống trước; đây không phải bằng chứng toàn bộ volume có tính toàn vẹn mật mã.

Sau phép thử, lặp lại đúng trình tự umount, xác nhận target không còn mount, close và xác nhận mapping inactive. Phần quản lý khóa tiếp theo thực hiện khi mapping của bài đã đóng; loop device vẫn gắn với image.

Không chạy lại mkfs.ext4 khi mở lại một container đã có filesystem. Lệnh cần cho lần dùng sau là open rồi mount, không phải tạo lại dữ liệu.

## 9. Sao lưu header và quản lý khả năng phục hồi

### 9.1. Header backup chứa gì?

Header lưu thông tin cần thiết để sử dụng container, gồm cấu hình và vùng keyslot. Bản sao header nhị phân giúp phục hồi metadata trong điều kiện phù hợp, nhưng không chứa bản sao toàn bộ các tệp trong ext4.

Cần phân biệt ba thứ:

| Thành phần giữ lại | Giúp giải quyết | Không thay thế |
|---|---|---|
| Passphrase hoặc keyfile hợp lệ | Cung cấp bí mật mở khóa. | Header bị mất và backup dữ liệu. |
| Header backup phù hợp | Khôi phục metadata/keyslot cho đúng volume. | Passphrase hợp lệ và phần dữ liệu bị hỏng hoặc bị ghi đè. |
| Backup dữ liệu có thể phục hồi | Khôi phục tệp sau xóa nhầm, lỗi filesystem hoặc mất volume. | Kế hoạch bảo vệ khóa và kiểm thử khôi phục. |

Passphrase mạnh không tái tạo được header đã mất. Header còn nguyên cũng không tự tìm lại passphrase đã quên.

### 9.2. Tạo bản sao trước khi đổi khóa

Image và header backup đặt cạnh nhau trong bài chỉ để quan sát quy trình. Với dữ liệu thật, cần bản sao được bảo vệ độc lập và có thể truy cập khi volume nguồn không mở được; lưu duy nhất bên trong chính volume đó tạo vòng phụ thuộc phục hồi.

```bash
header_before="$lab_dir/header.before-keys.bin"
test ! -e "$header_before"
sudo cryptsetup luksHeaderBackup "$loop_dev" --header-backup-file "$header_before"
sudo chmod 600 -- "$header_before"
sudo ls -l -- "$header_before"
sudo sha256sum "$header_before"
```

Chỉ chạy backup khi đường dẫn đích chưa tồn tại và nguồn đã được đối chiếu. Ghi lại UUID LUKS, thời điểm, trạng thái keyslot, đường dẫn backup và checksum trong bản ghi riêng không chứa bí mật.

Có thể kiểm tra file backup được nhận diện và đọc metadata:

```bash
sudo cryptsetup luksDump "$header_before"
```

Đối chiếu định dạng và UUID với nguồn. Việc đọc được metadata/checksum không tương đương đã thử khôi phục dữ liệu. Không phá header nguồn để thử ngay trong bài.

### 9.3. Bản sao cũ là một phần của chính sách thu hồi khóa

Ai có bản sao header và một passphrase hợp lệ **ở thời điểm sao lưu** có thể dùng chúng để giải mã vùng dữ liệu tương ứng, kể cả khi passphrase đó đã bị đổi hoặc bỏ khỏi header hiện tại. Vì vậy header backup cần kiểm soát truy cập như vật liệu nhạy cảm; cảnh báo này được nêu trong [cryptsetup-luksHeaderBackup](https://manpages.ubuntu.com/manpages/noble/man8/cryptsetup-luksHeaderBackup.8.html).

Xóa keyslot hiện tại không tự cập nhật mọi backup, snapshot hoặc clone cũ. Khi thay đổi khóa, phải ghi nhận phiên bản backup và chính sách giữ/hủy của môi trường. Nếu không kiểm soát các bản sao cũ, không được tuyên bố rằng bí mật cũ đã bị thu hồi ở mọi nơi.

Chmod chỉ thay quyền truy cập file theo hệ thống đang chạy; nó không mã hóa file backup và không thu hồi các bản đã bị sao chép. Checksum giúp phát hiện khác biệt khi có giá trị đối chiếu tin cậy, không xác thực được nguồn gốc nếu cả file lẫn bản ghi đã bị thay.

## 10. Thêm passphrase mới và kiểm tra độc lập

### 10.1. Chọn slot còn trống

Đọc lại:

```bash
sudo cryptsetup luksDump "$loop_dev"
```

Trong container mới tạo của bài, slot 0 thường là slot ban đầu; bạn phải xác nhận đầu ra thật. Ví dụ tiếp theo chỉ chọn slot 1 khi nó còn trống và không có thay đổi khác:

```bash
new_slot=1
sudo cryptsetup luksAddKey --new-key-slot "$new_slot" "$loop_dev"
```

Với cryptsetup trên Ubuntu 24.04 đang dùng tùy chọn --new-key-slot, nó chỉ rõ slot mới. Nếu bản cài đặt không có tùy chọn đó, đọc man page phiên bản đang chạy và điều chỉnh có căn cứ; không thử tùy chọn gần giống khi chưa hiểu ý nghĩa.

Prompt sẽ yêu cầu passphrase hiện hữu để mở khóa volume key, sau đó nhập và xác nhận passphrase mới. Nhập A cho khóa hiện tại; gọi bí mật mới là **B**. A và B là nhãn để theo dõi, không phải nội dung passphrase.

Thao tác thêm một keyslot thông thường giữ quyền mở khóa của A và bổ sung B. Nó không tạo bản dữ liệu mới. Cú pháp và ý nghĩa tùy chọn được mô tả trong [cryptsetup-luksAddKey](https://manpages.ubuntu.com/manpages/noble/man8/cryptsetup-luksAddKey.8.html).

### 10.2. Test đúng slot mới, không kích hoạt mapping

Sau khi add thành công:

```bash
sudo cryptsetup luksDump "$loop_dev"
sudo cryptsetup open --type luks --test-passphrase   --key-slot "$new_slot" "$loop_dev"

new_key_rc=$?
printf 'Test slot moi rc=%s\n' "$new_key_rc"
```

Nhập B. Kết quả phải thành công ở chính slot mới. --test-passphrase kiểm tra passphrase mà không kích hoạt thiết bị; --key-slot giới hạn slot được kiểm tra. Điều này tránh việc vô tình thử A thành công ở một slot khác rồi nghĩ B đã được xác minh.

Test không tạo mapping, vì vậy việc không xuất hiện mapped_dev sau lệnh là bình thường. Không dùng test-passphrase như bằng chứng rằng filesystem đã mount.

### 10.3. Mở thật bằng B rồi đọc tệp thử

Khi không có mapping cùng tên:

```bash
sudo cryptsetup open --type luks --key-slot "$new_slot" "$loop_dev" "$map_name"
sudo cryptsetup status "$map_name"
sudo mount "$mapped_dev" "$mount_dir"
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,UUID

new_key_hash=$(sudo sha256sum "$mount_dir/proof.txt" | awk '{print $1}')
test "$new_key_hash" = "$proof_hash"
```

Nhập B. Kiểm tra nguồn, UUID ext4 và hash như trước. Sau khi đạt, umount, xác nhận target hết mount, rồi close mapping. Bây giờ có bằng chứng B mở được đúng volume và dữ liệu thử còn đọc được.

Nếu test hoặc open bằng B thất bại, **giữ A** và dừng bước bỏ khóa. Đọc lỗi, kiểm tra đúng thiết bị/slot và cách nhập; không chạy lại luksFormat hoặc ghi đè header để “làm sạch”.

## 11. Bỏ hoặc đổi passphrase có kiểm soát

### 11.1. Chỉ bỏ A sau khi B đã được thử

Đây là nhánh tùy chọn của bài. Có thể kết thúc việc quản lý khóa với cả A và B còn hợp lệ.

Nếu muốn diễn tập thu hồi A trên container thử: bảo đảm B vừa được test đúng slot, mở thật và đọc dữ liệu đạt; giữ bí mật B ở nơi phù hợp. Kiểm tra trạng thái keyslot trước thao tác:

```bash
sudo cryptsetup luksDump "$loop_dev"
sudo cryptsetup luksRemoveKey "$loop_dev"
```

LuksRemoveKey yêu cầu **passphrase cần bỏ**. Nhập A, không nhập B. Đọc kỹ prompt; thao tác này khác với việc nhập một passphrase còn giữ để xác nhận xóa slot theo số. Cách hoạt động được mô tả trong [cryptsetup-luksRemoveKey](https://manpages.ubuntu.com/manpages/noble/man8/cryptsetup-luksRemoveKey.8.html).

Không truyền passphrase qua stdin, không dùng batch mode và không bỏ khóa cuối cùng. Trong bài chỉ có A ở một slot riêng và B ở một slot riêng; nếu cùng một passphrase đã được dùng nhiều lần hoặc có token/keyslot ngoài dự kiến, dừng để xác định thay vì giả định lệnh đã thu hồi hết mọi đường mở khóa.

Sau thao tác, đọc luksDump và thử B lại bằng --test-passphrase --key-slot "$new_slot". Có thể test A qua --test-passphrase không chỉ định slot để ghi nhận nó không còn được chấp nhận trong container hiện tại. Mã khác 0 phải được đối chiếu với thông báo; lỗi thiết bị hoặc lỗi đọc header không phải bằng chứng A bị từ chối đúng lý do.

Kết luận có phạm vi: A đã bị bỏ khỏi header hiện tại theo bằng chứng kiểm tra. Không kết luận các header backup/snapshot cũ cũng đã đổi.

### 11.2. Vì sao không dùng luksKillSlot theo số đoán?

LuksKillSlot xóa keyslot theo ID. Xóa sai slot có thể bỏ chính khóa dự phòng; bỏ slot cuối có thể làm container không truy cập được. Batch mode hoặc stdin còn có thể làm mất cảnh báo tương tác quan trọng. Bài không yêu cầu thực hành lệnh này; trước khi dùng trong công việc thật phải có bản đồ slot và bằng chứng khóa còn giữ được kiểm tra độc lập. Xem [cryptsetup-luksKillSlot](https://manpages.ubuntu.com/manpages/noble/man8/cryptsetup-luksKillSlot.8.html).

Đừng hiểu một slot active là “tài khoản của người A”. Metadata không tự chứng minh ai đang giữ passphrase; quản lý người giữ bí mật cần bản ghi có kiểm soát.

### 11.3. Đổi trực tiếp bằng luksChangeKey

LuksChangeKey thay passphrase hiện hữu. Cách dùng tương tác trên container đúng lớp là:

```bash
# Vi du tham khao, khong chay them neu da chon quy trinh add-test-remove
sudo cryptsetup luksChangeKey "$loop_dev"
```

Đọc yêu cầu nhập khóa cũ và khóa mới. Cơ chế có thể sử dụng chỗ trống trước khi bỏ vật liệu cũ; nếu không có chỗ, rủi ro lỗi ghi cần được tính đến. Hành vi và cảnh báo được mô tả trong [cryptsetup-luksChangeKey](https://manpages.ubuntu.com/manpages/noble/man8/cryptsetup-luksChangeKey.8.html).

Trong diễn tập, add → test đúng slot → mở thật → remove giúp người học quan sát rõ từng mốc. Hai quy trình là lựa chọn thay thế; không chạy nối tiếp tất cả để “đủ lệnh”.

Sau bất kỳ thay đổi khóa nào, xác minh lại đường mở khóa còn giữ và lập bản sao header mới với tên khác:

```bash
header_after="$lab_dir/header.after-keys.bin"
test ! -e "$header_after"
sudo cryptsetup luksHeaderBackup "$loop_dev" --header-backup-file "$header_after"
sudo chmod 600 -- "$header_after"
sudo sha256sum "$header_after"
```

Không ghi đè âm thầm bản trước. Gắn bản ghi này với trạng thái cuối: còn A+B hay chỉ B, slot nào đã được kiểm tra, thời điểm và UUID.

## 12. Khôi phục header là tác vụ phục hồi riêng

LuksHeaderRestore thay header và vùng keyslot hiện tại bằng bản sao. Sau đó các passphrase hợp lệ là những passphrase trong bản sao đó. Khôi phục bản cũ có thể làm B không còn dùng được và làm A hoạt động lại, tùy thời điểm sao lưu. Xem [cryptsetup-luksHeaderRestore](https://manpages.ubuntu.com/manpages/noble/man8/cryptsetup-luksHeaderRestore.8.html).

Quy trình phục hồi cần xác định:

1. Nguồn chính xác và phần dữ liệu mã hóa còn phù hợp.
2. Bản sao header thuộc đúng volume, đúng giai đoạn và có bản ghi đối chiếu.
3. Mapping/filesystem và các lớp trên đã ngừng sử dụng theo kế hoạch.
4. Có passphrase hợp lệ với bản sao và phương án giữ nguyên chứng cứ khi nguồn hỏng.
5. Có phép thử trên bản sao làm việc hoặc môi trường phục hồi trước khi tác động nguồn duy nhất.

Không phục hồi header vào một thiết bị chỉ vì dung lượng bằng nhau hoặc UUID được chép vào tên file. Kiểm tra cú pháp có thể không chứng minh đó là cùng dữ liệu.

Bài không yêu cầu chạy restore, phá header hoặc đoán offset. Nếu header đã hỏng, ưu tiên bảo toàn nguồn và tìm quy trình phục hồi phù hợp. Nếu vùng ciphertext cũng bị ghi đè, header backup không tự tạo lại các tệp đã mất.

## 13. Quản lý volume đã có dữ liệu

Khi tiếp nhận một volume LUKS có sẵn, không lặp lại toàn bộ quy trình tạo mới. Tách rõ tác vụ cần làm:

| Nhu cầu | Thao tác dự kiến | Điều cần xác minh |
|---|---|---|
| Xem metadata | isLuks, luksDump, luksUUID trên nguồn chứa LUKS. | Đúng nguồn, quyền đọc và phiên bản hỗ trợ. |
| Dùng dữ liệu hiện có | Open → xác minh mapping → nhận diện filesystem → mount theo kế hoạch. | Kiểu và cấu trúc bên trong có thể khác ext4 trực tiếp. |
| Thêm người/đường mở khóa | LuksAddKey hoặc cơ chế token đã thiết kế. | Khóa hiện hữu, slot, backup và phép thử khóa mới. |
| Bỏ passphrase | RemoveKey hoặc thao tác slot có kiểm soát. | Khóa còn giữ đã được kiểm tra và bản sao cũ được quản lý. |
| Ngừng truy cập | Unmount/dừng lớp trên → close. | Không còn tiến trình hoặc lớp thiết bị phụ thuộc. |
| Tạo volume mới | LuksFormat và tạo cấu trúc phía trong. | Nguồn được phép khởi tạo; dữ liệu cũ đã xử lý theo kế hoạch. |

Nếu mở xong mà blkid không nhận diện ext4, chưa được kết luận phải mkfs. Bên trong có thể là LVM, một bảng phân vùng, kiểu filesystem khác hoặc dữ liệu bị lỗi. Nhận diện cấu trúc thật trước.

Với hệ thống dùng LVM bên trong LUKS, thứ tự mở có thể là LUKS → LVM → filesystem; thứ tự đóng phải đi ngược sau khi dừng người dùng. Bài không đưa lệnh vô hiệu hóa toàn bộ volume group vì có thể ảnh hưởng volume khác.

Một tên mapping quen thuộc hoặc cùng dung lượng chưa đủ nhận diện nguồn. Dùng cây thiết bị, UUID, đường dẫn ổn định và hồ sơ máy để đối chiếu trước các thao tác ghi metadata.

## 14. Crypttab và fstab: mở khóa khác với mount

### 14.1. Hai tệp cấu hình giải quyết hai bước

Trong triển khai volume dữ liệu được cung cấp ổn định qua boot:

- /etc/crypttab mô tả nguồn mã hóa và cách tạo thiết bị đã mở khóa.
- /etc/fstab mô tả filesystem cần mount từ thiết bị đã sẵn sàng.

Một dòng crypttab thông thường có bốn trường:

```text
ten-mapping    nguon-ma-hoa    khoa-hoac-none    tuy-chon
```

Tên mapping là tên đơn, không phải toàn bộ đường dẫn /dev/mapper. Trường nguồn có thể dùng UUID của **LUKS**. Filesystem ext4 ở phía trong có UUID **khác**, dùng cho bước mount. Định dạng được mô tả trong [crypttab của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man5/crypttab.5.html).

Mẫu dưới là **khuôn để phân tích**, chưa có định danh thật và không được chép vào tệp hệ thống:

```text
# /etc/crypttab: thay <UUID_LUKS> bang UUID cua container
data_secure UUID=<UUID_LUKS> none luks

# /etc/fstab: thay <UUID_EXT4> bang UUID cua filesystem da mo khoa
UUID=<UUID_EXT4> /srv/secure-data ext4 defaults 0 2
```

Trường none thường hướng đến hỏi passphrase khi không có nguồn khóa tự động khác. Với systemd, còn có quy tắc tìm keyfile mặc định và xử lý token; không kết luận none luôn buộc prompt trong mọi cấu hình. Hành vi cụ thể cần đối chiếu [crypttab của systemd 255](https://www.freedesktop.org/software/systemd/man/255/crypttab.html).

Sai UUID theo lớp gây lỗi khác nhau:

- Crypttab dùng UUID ext4: nguồn đó thường chưa xuất hiện trước khi mở LUKS.
- Fstab dùng UUID LUKS: nguồn nhận diện được là lớp mã hóa, không phải ext4 để mount.
- Chỉ thêm fstab: chưa có cơ chế tự mở khóa container.
- Chỉ thêm crypttab: có thể có mapping nhưng chưa có filesystem tại mountpoint mong đợi.

### 14.2. Không đưa image loop của bài vào cấu hình boot

Loop_dev của bài được cấp trong phiên hiện tại và có thể đổi tên sau khi gắn lại. UUID LUKS không tự tạo lại loop mapping từ container.img.

Vì vậy bài thực hành **không sửa crypttab/fstab** để tự khởi động image này và không reboot để kiểm tra nó. Cấu hình tự động cho image cần thiết kế cách cung cấp nguồn và dependency riêng. Không dùng /dev/loopN như tên thiết bị bền vững.

Muốn triển khai ổ dữ liệu mã hóa thật, trước hết phải có volume phụ được cấp ổn định, bản ghi nhận diện và quy trình thay đổi có console/phục hồi. Không dùng đĩa chứa hệ điều hành làm phép thử đầu tiên.

### 14.3. Chính sách bắt buộc, tùy chọn và thủ công

Trong môi trường systemd, chọn chính sách đồng thời ở cả lớp mở khóa và lớp mount:

| Chính sách mong muốn | Câu hỏi cần giải quyết |
|---|---|
| Dữ liệu bắt buộc | Nếu không mở được khóa hoặc mount lỗi, hệ thống và ứng dụng phải dừng/chờ theo cách nào? |
| Volume tùy chọn | Có cho boot tiếp không; ứng dụng nào phải bị chặn khi dữ liệu vắng? |
| Chỉ mở khi được gọi | Có unit, mount hoặc ứng dụng nào vẫn kéo nguồn vào tự động không? |

Nofail trong crypttab không tự làm mọi mount phụ thuộc trở thành tùy chọn. Với systemd, phải xét cả fstab và các dependency khác. Tương tự, noauto ở crypttab không bảo đảm không mở lúc boot nếu mount vẫn kéo thiết bị vào; cần xét cả noauto của mount. Các chi tiết này được nêu trong [crypttab systemd](https://www.freedesktop.org/software/systemd/man/255/crypttab.html).

Nếu boot tiếp khi dữ liệu vắng, ứng dụng có thể ghi vào thư mục nền trên filesystem cha. Cần kiểm tra mount đúng nguồn và thiết kế dependency ứng dụng; việc thư mục tồn tại không đủ làm điều kiện “sẵn sàng”.

Timeout chờ thiết bị, timeout chờ nhập passphrase và thời gian PBKDF là các nguyên nhân chờ khác nhau. Không sửa mọi lỗi bằng một giá trị timeout hoặc hạ chi phí PBKDF.

### 14.4. Daemon-reload không thay toàn bộ quy trình initramfs

Systemd có thể sinh unit từ crypttab/fstab; sau thay đổi cần đọc lại cấu hình và kiểm tra unit tương ứng. Nhưng những volume liên quan root, resume hoặc được xử lý trong initramfs có cơ chế và bản sao cấu hình sớm riêng.

Ubuntu có khác biệt giữa phần xử lý crypttab của các công cụ Debian/Ubuntu và của systemd. Một số tùy chọn đặc thù không được mọi bộ đọc hỗ trợ, như tài liệu [crypttab Ubuntu](https://manpages.ubuntu.com/manpages/noble/man5/crypttab.5.html) đã phân biệt.

Không coi systemctl daemon-reload là đủ cho mọi thay đổi khóa/cấu hình của root mã hóa. Ngược lại, không chạy update-initramfs một cách máy móc cho image thử chưa được đưa vào boot. Khi thay đổi hệ thống thật, xác định bộ initramfs, gói hỗ trợ, mục bị ảnh hưởng và quy trình cập nhật/kiểm tra đúng môi trường.

Quản lý root mã hóa, TPM, FIDO2, remote unlock và tích hợp initramfs cần bài triển khai riêng có phương án phục hồi. Không chuyển root của máy đang vận hành sang mã hóa bằng các lệnh tạo mới của bài này.

## 15. Keyfile và tự động mở khóa

Keyfile là tệp chứa byte dùng làm bí mật mở khóa. Đây không phải bản sao header và không phải volume key đã xuất thô. Cách đọc từ file có thể giữ cả ký tự xuống dòng; tạo một file văn bản từ cùng chữ nhìn thấy không bảo đảm tương đương với nhập passphrase trực tiếp.

Một số nguyên tắc vận hành:

- Tạo bí mật bằng nguồn ngẫu nhiên phù hợp và bảo vệ quyền truy cập.
- Xác định nơi file tồn tại vào đúng thời điểm mở khóa.
- Giữ đường phục hồi độc lập, kiểm tra trước khi bỏ passphrase.
- Không đặt bản keyfile duy nhất bên trong chính volume cần mở.
- Tính cả backup, snapshot và initramfs nếu chúng chứa bản keyfile.
- Không thêm keyfile tự động chỉ để bỏ prompt trong một bài thực hành.

Nếu ổ mã hóa và keyfile có thể bị lấy cùng nhau từ một hệ thống không được bảo vệ tương ứng, mức bảo vệ khi mất thiết bị có thể không đạt mục tiêu. Chọn cơ chế tự động mở theo mô hình đe dọa và yêu cầu vận hành; quyền 600 là một lớp kiểm soát, không phải đáp án duy nhất.

Với luksAddKey, tùy chọn cho khóa hiện hữu và khóa mới có vai trò khác nhau; đừng đoán rằng --key-file luôn có nghĩa “thêm file này làm khóa mới”. Bài dùng prompt tương tác để tập trung vào việc phân biệt đó mà không tạo thêm bản bí mật trên filesystem.

Không dùng tùy chọn dump volume key để làm “bản recovery tiện hơn”. Volume key thô có khả năng giải mã trực tiếp và cần được xử lý như một bí mật đặc biệt nhạy cảm.

## 16. Chẩn đoán lỗi theo đúng lớp

Ghi thông báo nguyên văn và mã trả về của lệnh cần đánh giá ngay sau khi nó chạy. Đừng để một lệnh truy vấn sau ghi đè mất mã lỗi rồi báo thành công.

| Hiện tượng | Khả năng cần phân biệt | Bước kiểm tra/hướng xử lý |
|---|---|---|
| IsLuks không nhận diện nguồn | Nhầm thiết bị, nguồn không phải LUKS, hoặc header hỏng. | Đối chiếu losetup/lsblk và hồ sơ; không chạy luksFormat để làm nguồn “trở thành hợp lệ”. |
| Open không chấp nhận passphrase | Sai bí mật, layout bàn phím, sai slot/nguồn hoặc metadata có vấn đề. | Kiểm tra đúng lớp, dùng đường mở đã biết; chưa bỏ khóa cũ hoặc khôi phục header theo phỏng đoán. |
| Open báo mapping đã tồn tại | Tên đã được dùng bởi bài trước hoặc volume khác. | Đọc status và nguồn của mapping; không close một mapping chưa xác định chủ sở hữu. |
| Mapping active nhưng chưa thấy tệp | Chưa mount, mount sai nơi hoặc cấu trúc phía trong khác dự kiến. | Đọc blkid trên mapping và findmnt đúng target; không mkfs volume hiện hữu. |
| Mount báo sai filesystem | Nhầm lớp nguồn, sai kiểu hoặc lỗi filesystem. | Kiểm tra đang mount /dev/mapper đúng volume và kiểu thực; không mount crypto_LUKS như ext4. |
| Test B thành công nhưng chưa biết slot | Không giới hạn slot có thể kiểm tra một đường mở khác. | Test lại đúng slot mới trong quy trình đã xác nhận. |
| AddKey báo không còn chỗ | Keyslot hoặc vùng chứa vật liệu khóa đã hết chỗ. | Đọc luksDump và kế hoạch quản lý slot; không xóa một slot ngẫu nhiên để lấy chỗ. |
| Unlock chậm hoặc thiếu RAM | PBKDF cần tài nguyên; môi trường VM có thể bị giới hạn. | Xem thông báo và tài nguyên VM; không vô hiệu hóa bảo vệ để hoàn thành bài. |
| Umount/close báo busy | Còn người dùng, mount, tiến trình hoặc lớp thiết bị phía trên. | Dừng hoạt động đã nhận diện và đóng theo thứ tự ngược; không detach loop trước. |
| Đóng rồi mở lại nhưng hash khác | Đọc nhầm nguồn/tệp, thao tác ghi khác hoặc lỗi dữ liệu. | Giữ bằng chứng và đối chiếu source, UUID, nội dung; không tạo lại filesystem để che lỗi. |
| Lệnh thành công nhưng boot vẫn không có dữ liệu | Chưa thiết kế nguồn qua boot hoặc phụ thuộc mở khóa/mount không đúng. | Tách bằng chứng phiên hiện tại với cấu hình boot; kiểm tra đúng bộ đọc cấu hình. |
| Có header backup nhưng vẫn không mở | Bản sao không đúng thời điểm/volume, thiếu bí mật hoặc phần dữ liệu có vấn đề. | Bảo toàn nguồn và bản sao; phục hồi theo kế hoạch, không thử lần lượt các header lên nguồn duy nhất. |

Nếu cần log, chỉ thu phần liên quan đến thời điểm và tác vụ lỗi. Không xuất passphrase, keyfile, volume key hoặc dữ liệu riêng để gửi hỗ trợ. LuksDump thông thường hiển thị metadata; việc chia sẻ cả metadata cũng phải theo chính sách của môi trường.

Lỗi filesystem sau mở khóa không mặc nhiên là lỗi LUKS. Không chạy fsck sửa chữa khi filesystem còn mount hoặc khi chưa xác định đúng lớp; phục hồi filesystem là tác vụ riêng.

## 17. Thu dọn mà vẫn bảo toàn dữ liệu thử

Trạng thái kết thúc phải được mô tả rõ: mapping đang mở hay đóng, loop còn gắn hay đã detach, image và header được giữ ở đâu.

### 17.1. Bỏ các phụ thuộc từ trên xuống

Nếu mapping đang active và target đang mount đúng nguồn, dừng sử dụng rồi:

```bash
findmnt --mountpoint "$mount_dir" -o SOURCE,TARGET,FSTYPE,UUID
sudo umount "$mount_dir"
```

Xác nhận umount thành công và target không còn mount. Khi mapping vẫn active nhưng không còn lớp phía trên dùng nó:

```bash
sudo cryptsetup status "$map_name"
sudo cryptsetup close "$map_name"
sudo cryptsetup status "$map_name"
test ! -e "$mapped_dev"
```

Nếu đã đóng từ phần trước, không cần lặp lại close. Dùng status để đọc tình trạng, không coi thông báo inactive là lý do phải mở lại chỉ để đóng thêm một lần.

### 17.2. Detach đúng loop của image

Chỉ sau khi mapping của bài đã đóng và không còn người dùng nguồn:

```bash
sudo losetup --list --output NAME,BACK-FILE "$loop_dev"
sudo losetup --associated "$image"
```

Đối chiếu rằng thiết bị chuẩn bị detach vẫn thuộc image. Sau đó:

```bash
sudo losetup --detach "$loop_dev"
sudo udevadm settle
sudo losetup --associated "$image"
```

Không còn loop association là trạng thái mong đợi. Không dùng --detach-all vì VM có thể có loop device của phần mềm hoặc bài khác.

Losetup có thể đánh dấu tháo trễ khi thiết bị còn được dùng; việc lệnh detach trả về không tự chứng minh mọi phụ thuộc đã biến mất. Bởi vậy phải đóng đúng thứ tự và truy vấn lại; cơ chế này được mô tả trong [losetup](https://manpages.ubuntu.com/manpages/noble/man8/losetup.8.html).

### 17.3. Giữ hoặc xóa tài nguyên theo mục tiêu

Sau khi target không còn mount, có thể bỏ riêng thư mục mnt rỗng do bài tạo:

```bash
rmdir -- "$mount_dir"
```

Giữ image, các header backup và bản ghi nếu còn cần đối chiếu; lưu đường dẫn tuyệt đối. Muốn mở lại ở phiên sau, xác nhận image đúng rồi cấp loop mới bằng losetup và đối chiếu lại. Không gán lại loop_dev bằng tên cũ trong trí nhớ.

Nếu bỏ toàn bộ diễn tập, trước khi xóa phải xác nhận các đường dẫn cụ thể đều thuộc đúng thư mục bài, không còn association/mapping/mount và không chứa dữ liệu cần giữ. Bài không yêu cầu xóa tự động cả thư mục.

Xóa file hoặc header trên filesystem của VM không có nghĩa đã xóa an toàn mọi bản trong snapshot, backup, cache hoặc tầng lưu trữ phía dưới. Không dùng bài này để chứng nhận tiêu hủy dữ liệu.

## 18. Báo cáo thực hành

Báo cáo cần ghi bằng chứng đủ để người khác xác định đúng các lớp, không cần chứa bí mật.

```text
Môi trường:
- Phiên bản Ubuntu, cryptsetup:
- Đường dẫn thư mục/image thử:
- Dung lượng image:
- Đối chiếu loop và backing file:

Nhận diện:
- UUID LUKS:
- Tên mapping và nguồn từ status:
- Kiểu/UUID filesystem phía trong:
- Target mount và kết quả findmnt:

Dữ liệu:
- Hash proof.txt trước đóng:
- Hash sau mở lại bằng A:
- Hash sau mở thật bằng B:
- Các kết quả khớp hay lỗi chưa giải quyết:

Quản lý khóa:
- Slot ban đầu và slot mới theo luksDump:
- Test đúng slot B: mã trả về:
- A còn giữ hay đã bỏ:
- B kiểm tra lại sau thay đổi:
- Không ghi nội dung passphrase/keyfile vào đây.

Phục hồi và kết thúc:
- Đường dẫn/phiên bản header backup, checksum:
- Đã đọc lại metadata backup:
- Chưa thử restore hay đã có bài phục hồi riêng:
- Mapping/loop/mount cuối cùng:
- Image và backup được giữ ở đâu:
- Chưa cấu hình boot và chưa thử reboot:
```

Phân biệt câu “test-passphrase đạt” với “mở thật và đọc dữ liệu đạt”. Cũng phân biệt “backup header được tạo và đọc metadata được” với “đã thử khôi phục trên bản sao và đọc dữ liệu được”.

Một báo cáo đạt có thể ghi rõ giới hạn. Không đổi “chưa thử” thành “đạt” chỉ vì các bước trước không báo lỗi.

## 19. Bài tập tự kiểm tra

Không dùng định danh hay đường dẫn giả định của đề để thao tác trên máy thật.

1. Bạn có /dev/loop7 chứa LUKS và /dev/mapper/luks_lab_demo chứa ext4. Lệnh tạo ext4 trong bài phải nhắm vào lớp nào? Với một volume đã có dữ liệu thì có chạy lại lệnh đó không?
2. Sau khi open thành công, thư mục mnt vẫn rỗng. Nêu ít nhất hai khả năng cần kiểm tra trước khi kết luận dữ liệu đã mất.
3. LuksDump cho thấy slot 0 đang dùng và slot 1 trống. Bạn thêm B vào slot 1. Vì sao test-passphrase nên chỉ định slot 1 trước khi bỏ A?
4. Sau khi thêm B, mapping cũ vẫn hoạt động bình thường. Điều đó đã chứng minh B đúng chưa? Phép thử bổ sung là gì?
5. Bạn bỏ A khỏi header hiện tại nhưng còn header backup tạo trước khi thêm B. Một người có bản backup đó và A có thể còn đọc dữ liệu không? Vì sao?
6. Bạn có header backup nhưng mất hết passphrase hợp lệ với nó. Bản sao header có tự giải mã dữ liệu không? Ngược lại, nhớ passphrase nhưng mất header thì sao?
7. Bạn chuẩn bị đưa UUID ext4 vào trường nguồn crypttab và UUID LUKS vào fstab. Hãy sửa lại vai trò hai định danh.
8. Container image mở được qua /dev/loop7 hôm nay. Vì sao không nên thêm /dev/loop7 vào cấu hình boot rồi cho rằng UUID sẽ tự bảo đảm nguồn tồn tại?
9. Umount báo busy. Bạn định detach loop trước rồi close mapping sau. Phân tích vấn đề và thứ tự đúng.
10. Có hai passphrase mở cùng volume. Chúng có tương đương hai tài khoản với quyền tệp riêng không?
11. Đổi passphrase có đủ xử lý việc volume key thô đã lộ không? Nêu điều phải thay đổi trong cách đánh giá sự cố.
12. Crypttab dùng nofail nhưng fstab và ứng dụng coi dữ liệu là bắt buộc. Có thể kết luận boot và ứng dụng sẽ tiếp tục an toàn không?

## 20. Gợi ý tự đối chiếu

1. Tạo ext4 trên mapping /dev/mapper đã mở khóa đúng nguồn, chỉ khi đó là mapping mới rỗng được phép tạo lại. Không mkfs nguồn chứa LUKS và không mkfs lại volume hiện hữu để sử dụng dữ liệu.
2. Mapping có thể chưa được mount; target có thể đang trỏ tới filesystem cha hoặc bạn đang xem nhầm đường dẫn. Cũng cần kiểm tra cấu trúc thật phía trong. Dùng status, blkid và findmnt đúng target trước mọi thao tác ghi.
3. Test không giới hạn slot có thể thành công vì một passphrase hợp lệ ở slot khác. Chỉ định slot mới giúp chứng minh B hoạt động ở chính slot vừa thêm; chưa được bỏ A khi chưa kiểm tra độc lập.
4. Mapping cũ đã có khóa trong kernel nên không chứng minh B mở được từ trạng thái đóng. Test B đúng slot, rồi mở mới bằng B và xác minh filesystem/tệp thử; thực hiện sau khi dừng người dùng và đóng an toàn.
5. Có thể, nếu bản backup và ciphertext còn phù hợp. Header cũ giữ đường mở bằng A của thời điểm sao lưu; thao tác thu hồi trên header hiện tại không sửa các bản sao cũ.
6. Header backup vẫn cần bí mật hợp lệ tương ứng, không phải khóa giải mã không điều kiện. Passphrase cũng không tự tái tạo header bị mất; cần vật liệu phục hồi phù hợp và phần dữ liệu còn nguyên.
7. Crypttab dùng UUID LUKS để tìm container cần mở. Fstab mount ext4 từ mapping đã sẵn sàng, có thể dùng UUID ext4. Hai lớp có định danh và thời điểm xuất hiện khác nhau.
8. Loop mapping được cấp thủ công trong phiên và tên có thể đổi hoặc không tồn tại sau boot. UUID nhận diện nội dung khi nguồn được cung cấp, không tự tạo loop mapping từ tệp.
9. Detach trước làm khó kiểm soát trạng thái còn sử dụng và có thể chỉ bị đánh dấu tháo trễ. Dừng tiến trình/lớp trên, unmount đúng filesystem, close mapping, xác nhận đã đóng rồi detach đúng loop và kiểm tra lại.
10. Không. Hai passphrase thông thường cung cấp các đường mở cùng volume. Quyền tệp do filesystem và chính sách hệ điều hành quyết định; LUKS không tự chia dữ liệu theo người giữ passphrase.
11. Không đủ. Đổi passphrase thông thường không đổi volume key. Sự cố phải được đánh giá theo việc khóa giải mã dữ liệu đã lộ, cùng các bản sao dữ liệu/khóa; cần kế hoạch thay khóa volume hoặc chuyển dữ liệu sang volume mới theo quy trình phù hợp.
12. Không. Chính sách phải nhất quán qua lớp mở khóa, mount và ứng dụng. Một lớp tùy chọn không tự chuyển mọi phụ thuộc thành tùy chọn; boot tiếp còn có nguy cơ ứng dụng ghi vào thư mục nền khi mount vắng.

## 21. Tiêu chí hoàn thành

Bạn hoàn thành bài khi có thể:

- Chỉ ra đúng nguồn LUKS, mapping, filesystem và target từ bằng chứng thực tế.
- Tạo mới trong phạm vi image thử, mở khóa và mount đúng lớp.
- Đóng/mở lại và đối chiếu được dữ liệu thử mà không chạy lại format/mkfs.
- Thêm B vào slot đã xác nhận, test đúng slot và mở thật trước khi cân nhắc bỏ A.
- Giải thích điều header backup phục hồi được và lý do phải bảo vệ các bản sao cũ.
- Phân biệt quản lý khóa với đổi volume key, quyền filesystem và backup dữ liệu.
- Giải thích crypttab mở khóa, fstab mount và vì sao loop thử chưa phải nguồn bền vững qua boot.
- Kết thúc với trạng thái mount/mapping/loop rõ ràng, không ảnh hưởng tài nguyên khác và không để bí mật trong báo cáo.

Không cần đổi cấu hình boot hoặc khởi động lại để đạt các mục tiêu này. Giá trị của diễn tập nằm ở khả năng nhận diện đúng lớp, kiểm chứng độc lập và giữ đường phục hồi trước mỗi thay đổi khóa.
