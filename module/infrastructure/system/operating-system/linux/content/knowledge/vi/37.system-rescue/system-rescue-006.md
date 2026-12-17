# Xử lý /etc/fstab hoặc /etc/crypttab sai khiến máy không khởi động

## 1. Mục tiêu và giới hạn thực hành

Trong chương **Cứu hộ hệ thống** của module **OPERATING_SYSTEM_LINUX**, bài này tập trung vào lỗi cấu hình lưu trữ trên Ubuntu: tìm đúng dòng sai, khôi phục quan hệ giữa thiết bị mã hóa và hệ thống tệp, rồi xác minh máy khởi động lại được. Đây không phải quy trình cài lại hệ điều hành hay sửa mọi lỗi ổ đĩa.

Sau bài học, bạn cần làm được:

- Phân biệt lỗi mở thiết bị mã hóa với lỗi gắn hệ thống tệp.
- Đọc đúng UUID của LUKS, UUID của hệ thống tệp và tên mapping.
- Sửa tối thiểu `fstab` hoặc `crypttab`, có bản sao để quay lui.
- Biết khi nào phải cập nhật initramfs của **hệ điều hành đã cài**, không phải của USB Live.
- Kiểm tra cả cấu hình, trạng thái chạy và lần khởi động mới.

**Chỉ thực hành trên máy ảo dùng một lần do bạn sở hữu hoặc được phép quản trị.** Tạo snapshot khi máy đã tắt, giữ sẵn ISO Ubuntu Live và quyền truy cập console. Không dùng ổ thật của máy chủ, USB chứa dữ liệu cá nhân, shared folder hay thiết bị chuyển tiếp từ máy thật. Có thể ngắt mạng VM vì bài này không cần Internet.

Môi trường minh họa là Ubuntu 24.04 LTS cài đặt truyền thống, dùng systemd, initramfs-tools và ext4. Với root mã hóa, nhánh lệnh Live chỉ minh họa sơ đồ đơn giản **LUKS → ext4 trực tiếp**. Root nằm trong LVM, RAID, Btrfs subvolume, ZFS hoặc cơ chế mã hóa dựa trên TPM cần nhận diện thêm các tầng; không áp nguyên các lệnh mount của nhánh đơn giản.

Mọi thao tác mở LUKS đều yêu cầu passphrase, khóa hoặc phương thức khôi phục hợp lệ đã được cấp quyền. **Sửa crypttab không phá được mã hóa và không thay thế khóa bị mất.** Bài không hướng dẫn đặt lại mật khẩu, vượt kiểm soát truy cập, thay keyslot hay chỉnh header LUKS.

## 2. Hiểu chuỗi phụ thuộc trước khi sửa

Một hệ thống có dữ liệu mã hóa có thể đi qua chuỗi sau:

```text
Thiết bị chứa LUKS
  UUID_LUKS
      │ crypttab: xác định nguồn và cách mở khóa hợp lệ
      ▼
/dev/mapper/cryptdata
      │ bên trong là hệ thống tệp ext4 có UUID_FS
      │ fstab: xác định nguồn, điểm gắn và tùy chọn mount
      ▼
/srv/lab-secret
      ▼
Ứng dụng sử dụng dữ liệu
```

Nếu nguồn LUKS sai, mapping không xuất hiện; khi đó lỗi mount phía sau chỉ là hậu quả. Nếu mapping đã mở đúng nhưng `fstab` ghi sai UUID_FS, việc nhập lại passphrase không giải quyết được lỗi.

Với **root mã hóa**, bước mở khóa phải xảy ra đủ sớm trong initramfs để tìm được hệ thống tệp `/`. Với ổ dữ liệu không thiết yếu cho giai đoạn sớm, systemd trên root thật thường quản lý việc mở khóa và mount. Không nên đồng nhất hai giai đoạn này.

Ở phía systemd, generator chuyển cấu hình `crypttab` thành các instance `systemd-cryptsetup@.service`. Sửa tệp là sửa đầu vào, không phải chỉnh trực tiếp unit được sinh trong `/run`. [Tài liệu systemd-cryptsetup-generator 255](https://www.freedesktop.org/software/systemd/man/255/systemd-cryptsetup-generator.html).

### Ba định danh dễ nhầm

| Định danh | Đại diện cho | Cách đối chiếu trong bài |
|---|---|---|
| UUID LUKS | Container mã hóa bên ngoài | `cryptsetup luksUUID THIET_BI_LUKS` |
| UUID hệ thống tệp | ext4 bên trong mapping hoặc phân vùng không mã hóa | `blkid` trên thiết bị chứa hệ thống tệp |
| Tên mapping | Tên được chọn khi mở LUKS | Cột đầu `crypttab`, tạo đường dẫn dưới `/dev/mapper/` |

`PARTUUID` định danh phân vùng, không tự động đồng nghĩa với hai UUID trên. Đừng lấy một chuỗi có chữ “UUID” ở bất kỳ đâu rồi dán vào cấu hình.

Lệnh dưới đây **chỉ đọc UUID LUKS**, sau khi thay tên thiết bị bằng nguồn đã xác minh:

```bash
sudo cryptsetup luksUUID /dev/vdc1
```

Không thêm `--uuid`: tùy chọn đó có thể đổi UUID thay vì chỉ đọc. [Tài liệu cryptsetup-luksUUID của dự án cryptsetup, do Debian phân phối](https://manpages.debian.org/bookworm/cryptsetup-bin/cryptsetup-luksUUID.8.en.html).

## 3. Đọc đúng hai tệp cấu hình

### 3.1. /etc/fstab: gắn hệ thống tệp

Dạng điển hình:

```fstab
# nguồn               điểm_gắn         loại    tùy_chọn    dump  pass
UUID=UUID_FS_THUC_TE   /srv/lab-data    ext4    defaults    0     2
```

Các giá trị `UUID_FS_THUC_TE` trong bài là **chỗ cần thay**, không phải UUID có thể sử dụng.

Sáu trường lần lượt là nguồn, điểm gắn, loại hệ thống tệp, tùy chọn, cờ cho dump và thứ tự kiểm tra bằng fsck. Với ext4, root thường có trường cuối là `1`, hệ thống tệp khác là `2`; `0` bỏ qua việc kiểm tra theo trường này. Không sao chép quy ước ext4 sang mọi loại hệ thống tệp.

Dấu cách hoặc tab tách trường; tùy chọn trong cùng trường tách bằng dấu phẩy. Điểm gắn có khoảng trắng cần escape như `\040`, không chỉ thêm dấu nháy kiểu shell. Ưu tiên điểm gắn không có khoảng trắng trong bài thực hành. UUID/LABEL giúp tránh phụ thuộc thứ tự nhận diện ổ như `/dev/sdb`. [Ubuntu fstab(5)](https://manpages.ubuntu.com/manpages/noble/man5/fstab.5.html).

Ví dụ lỗi thường gặp:

```fstab
# Sai: hai tùy chọn bị tách thành hai trường
UUID=UUID_FS_THUC_TE /srv/lab-data ext4 defaults nofail 0 2

# Đúng về cấu trúc nếu ổ thực sự được phép vắng mặt
UUID=UUID_FS_THUC_TE /srv/lab-data ext4 defaults,nofail 0 2
```

“Đúng về cấu trúc” chưa có nghĩa “đúng về chính sách”: máy chủ có cơ sở dữ liệu trên ổ này có thể không được phép tiếp tục khi ổ vắng mặt.

### 3.2. /etc/crypttab: mở thiết bị mã hóa

Ví dụ cho ổ LUKS dữ liệu dùng passphrase trong VM:

```text
cryptdata UUID=UUID_LUKS_THUC_TE none luks
```

- `cryptdata`: tên mapping; kết quả mong đợi là `/dev/mapper/cryptdata`.
- `UUID=...`: UUID của container LUKS, không phải UUID ext4 bên trong.
- `none`: không chỉ định đường dẫn keyfile tại trường này.
- `luks`: chỉ định kiểu mở LUKS.

Trong lab không có token hoặc keyfile được cấu hình sẵn, người quản trị nhập passphrase khi được hỏi. Với systemd, `none` vẫn có thể đi cùng cơ chế tìm khóa mặc định, nên không suy ra rằng mọi máy chắc chắn sẽ hiện lời nhắc. `none` **không** có nghĩa “không cần khóa” hay “bỏ mã hóa”.

`crypttab` không có trường điểm gắn; không thêm `/srv/lab-secret` vào cuối dòng. [Tài liệu crypttab của systemd 255](https://www.freedesktop.org/software/systemd/man/255/crypttab.html).

Ubuntu có thể dùng triển khai crypttab của Debian trong initramfs và triển khai của systemd sau khi chuyển sang root thật. Ví dụ, tùy chọn `initramfs` thuộc phía script Debian; không coi nó là tùy chọn systemd phổ quát. Giữ các tùy chọn của bản cài đã hoạt động thay vì thay toàn bộ bằng một dòng mẫu trên mạng. [Ubuntu crypttab(5)](https://manpages.ubuntu.com/manpages/noble/man5/crypttab.5.html).

## 4. Thu thập bằng chứng và chọn đúng môi trường cứu hộ

### 4.1. Nhận diện màn hình hiện tại

| Dấu hiệu | Giả thuyết cần kiểm tra | Cách tiếp cận |
|---|---|---|
| `Timed out waiting for device` | UUID sai, thiết bị vắng mặt hoặc mapping chưa tạo | So sánh cấu hình với cây thiết bị |
| `Dependency failed for ...mount` | Một phụ thuộc phía trước thất bại | Tìm lỗi thiết bị/cryptsetup xuất hiện trước |
| `wrong fs type, bad option, bad superblock` | Sai loại, sai tùy chọn, sai tầng thiết bị hoặc hỏng thật | Kiểm tra TYPE và log, không format |
| Lời nhắc mở khóa lặp lại | Sai nguồn, sai phương thức khóa, bàn phím hoặc passphrase | Xác minh nguồn và thông tin hợp lệ |
| BusyBox `(initramfs)` | Chưa tìm/mở/gắn được root thật | Dùng ISO Live để sửa có kiểm soát |
| Emergency shell có systemd | Root thật có thể đã hoạt động | Chẩn đoán ngay tại console nếu đăng nhập hợp lệ |

Emergency mode không đồng nghĩa root chắc chắn chỉ đọc; trạng thái phụ thuộc đường đi vào chế độ này. Rescue mode còn cố đưa vào nhiều dịch vụ và mount cơ bản hơn, nên không phải lúc nào cũng vượt qua lỗi mount bắt buộc. [Tài liệu systemd.special 255](https://www.freedesktop.org/software/systemd/man/255/systemd.special.html).

Nếu shell cứu hộ yêu cầu tài khoản mà bạn không có quyền sử dụng, dừng lại và dùng phương án khôi phục đã được chủ hệ thống phê duyệt. Không đổi cơ chế xác thực để lấy shell.

### 4.2. Lệnh quan sát khi đã ở root thật

Các lệnh sau chỉ đọc trạng thái:

```bash
cat /etc/os-release
findmnt --mountpoint /
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS
sudo blkid
systemctl --failed
journalctl -b -p warning --no-pager
```

Tìm unit liên quan trước, rồi xem log cụ thể. Ví dụ với tên đơn giản của lab:

```bash
systemctl status srv-lab-secret.mount --no-pager
systemctl status systemd-cryptsetup@cryptdata.service --no-pager
journalctl -b -u srv-lab-secret.mount --no-pager
journalctl -b -u systemd-cryptsetup@cryptdata.service --no-pager
```

`-b` chọn lần boot hiện tại, `-u` lọc unit. Sau khi đã khởi động lại, log của lần lỗi có thể nằm ở `-b -1`, nhưng chỉ còn nếu journal của lần đó được lưu. [Tài liệu journalctl 255](https://www.freedesktop.org/software/systemd/man/255/journalctl.html).

Ghi lại: nguồn nào đang được chờ, mount nào thất bại và lỗi đầu tiên trong chuỗi. Không chỉ chụp dòng “dependency failed” cuối cùng.

Trong initramfs tối giản có thể không có `sudo`, `journalctl`, `nano` hoặc `systemctl`. Không cố áp nguyên khối lệnh của hệ thống đầy đủ; chuyển sang nhánh Live.

## 5. Quy trình A: sửa khi đã vào được hệ điều hành đã cài

### Bước 1: xác nhận root và tình trạng lưu trữ

Kiểm tra `findmnt --mountpoint /` và `/etc/os-release` để tránh sửa nhầm môi trường Live. Nếu log có lỗi I/O, thiết bị biến mất liên tục hoặc filesystem tự chuyển chỉ đọc vì lỗi, **không ép ghi tiếp**; khôi phục snapshot của lab hoặc chuyển sang quy trình cứu dữ liệu phù hợp.

Chỉ khi đã xác nhận lỗi cấu hình, root khỏe nhưng đang chỉ đọc:

```bash
sudo mount -o remount,rw /
findmnt --mountpoint / -o SOURCE,TARGET,FSTYPE,OPTIONS
```

Nếu remount thất bại, dừng nhánh này. Không lấy việc sửa quyền tệp làm cách chữa filesystem chỉ đọc.

### Bước 2: sao lưu trước khi chỉnh

```bash
STAMP=$(date +%Y%m%d-%H%M%S)
sudo cp -a /etc/fstab "/etc/fstab.before-rescue-$STAMP"
if [ -f /etc/crypttab ]; then
    sudo cp -a /etc/crypttab "/etc/crypttab.before-rescue-$STAMP"
fi
```

Giữ console đang mở cho đến khi đã kiểm tra xong. Không ghi passphrase hoặc nội dung keyfile vào ghi chú, lịch sử lệnh hay ảnh chụp.

### Bước 3: sửa tối thiểu theo bằng chứng

```bash
sudo nano /etc/fstab
# Chỉ mở tệp sau nếu sự cố liên quan crypttab:
sudo nano /etc/crypttab
```

Một số cách sửa đúng phạm vi:

- UUID trong dòng `/srv/lab-data` khác UUID ext4 thực tế: sửa UUID trong **dòng đó**.
- `crypttab` trỏ nhầm UUID_FS: thay bằng UUID_LUKS đã đọc từ đúng nguồn.
- Tên mapping bị gõ sai: khôi phục tên thiết kế, đồng bộ tham chiếu trong fstab nếu đang dùng đường dẫn mapper.
- Dòng dữ liệu không thiết yếu vừa thêm sai: có thể comment riêng dòng để khôi phục boot tạm thời, nhưng phải ghi rõ mount đó chưa được phục hồi.

Không comment root, `/usr`, ổ chứa dữ liệu dịch vụ bắt buộc hoặc tất cả các dòng “đáng ngờ”. Không đổi UUID trên thiết bị để ép khớp tệp sai.

Nếu keyfile bị ghi sai đường dẫn, khôi phục đúng đường dẫn và quyền truy cập theo thiết kế đã phê duyệt. Khóa phải sẵn sàng ở giai đoạn sử dụng nó: keyfile nằm trên chính volume còn khóa tạo ra phụ thuộc vòng. Không tự chép khóa vào `/boot` hoặc thay cơ chế TPM/token bằng khóa plaintext.

### Bước 4: kiểm tra fstab trước, rồi mới thực hiện mount

```bash
sudo findmnt --verify --verbose
```

`findmnt --verify` kiểm tra khả năng phân tích và sử dụng bảng mount; kết quả phụ thuộc cả các thiết bị có mặt trong môi trường đang kiểm tra. Nó không mở khóa LUKS và không bảo đảm lần boot tiếp theo thành công. [Tài liệu findmnt do Debian phân phối](https://manpages.debian.org/bookworm/util-linux/findmnt.8.en.html).

Sau khi sửa, ở **root thật đang chạy systemd**:

```bash
sudo systemctl daemon-reload
```

Lệnh này đọc lại unit, chạy lại generator và xây dựng lại cây phụ thuộc. Nó không tự remount mọi filesystem, không tự khởi động lại mọi mapping và không tạo lại initramfs. [Tài liệu systemctl 255](https://www.freedesktop.org/software/systemd/man/255/systemctl.html).

Với mount dữ liệu của lab **đang chưa được gắn**, có thể thử có mục tiêu:

```bash
sudo mount /srv/lab-data
findmnt --mountpoint /srv/lab-data -o SOURCE,TARGET,FSTYPE,OPTIONS
```

Dùng `--mountpoint` để xác nhận đây là điểm gắn thật; `findmnt --target /srv/lab-data` có thể chỉ trả filesystem cha nếu thư mục chưa được mount.

`mount -a` có thể thử nhiều dòng cùng lúc nhưng không phải phép kiểm tra cú pháp thuần túy. Nó thay đổi trạng thái, thường bỏ qua filesystem đã gắn và không kiểm thử đầy đủ swap hay crypttab. Không dùng nó như bằng chứng duy nhất. Trong lab, ưu tiên từng mount được giao; không chạy hàng loạt trên máy sản xuất. [Ubuntu mount(8)](https://manpages.ubuntu.com/manpages/noble/man8/mount.8.html).

### Bước 5: kiểm tra chuỗi mã hóa nếu là ổ dữ liệu

Nếu `cryptdata` **chưa mở**, nguồn đã xác minh, không có mount nào đang sử dụng mapping và dòng crypttab đã đúng:

```bash
sudo systemctl start systemd-cryptsetup@cryptdata.service
sudo cryptsetup status cryptdata
sudo mount /srv/lab-secret
findmnt --mountpoint /srv/lab-secret
```

Thực hiện tại console của VM để trả lời lời nhắc passphrase hợp lệ. Không đưa passphrase vào dòng lệnh.

Nếu mapping đã mở từ trước, kết quả `start` thành công không chứng minh crypttab mới có thể mở nó từ trạng thái tắt. **Không stop/restart mapping đang chứa root hoặc dữ liệu đang sử dụng để thử.** Giữ kết quả hiện tại và kiểm tra lần boot mới ở cuối bài.

### Bước 6: quyết định có cần cập nhật initramfs

Nếu sửa cấu hình của root mã hóa, thiết bị resume hoặc volume được xử lý sớm, thay đổi trên root thật có thể chưa đến bản cấu hình được đóng vào initramfs. Với hệ dùng initramfs-tools:

```bash
df -h /boot
sudo update-initramfs -u -k all
```

Chỉ tiếp tục khi `/boot` đúng đã được mount, đủ dung lượng và lệnh kết thúc thành công. `-u` cập nhật ảnh hiện có; `-k all` cập nhật các kernel đã có initramfs, không có nghĩa tự tạo ảnh thiếu cho mọi kernel. [Ubuntu update-initramfs(8)](https://manpages.ubuntu.com/manpages/jammy/man8/update-initramfs.8.html).

Sửa một dòng mount dữ liệu thông thường trong fstab không mặc nhiên cần dựng lại initramfs. Ngược lại, `daemon-reload` không thay thế bước này khi cấu hình được dùng ở giai đoạn sớm.

## 6. Quy trình B: sửa từ Ubuntu Live khi root thật không dùng được

### 6.1. Vào đúng VM và nhận diện thiết bị

Khởi động **chính VM dùng một lần** bằng ISO Ubuntu, chọn môi trường dùng thử, không chọn cài đặt. Không để cùng một đĩa được ghi đồng thời từ hai VM.

Mở terminal:

```bash
sudo -i
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS
blkid
```

Từ đây, dấu nhắc là root của **Live**. `/etc/fstab` ở đây thuộc Live, không phải bản cài cần sửa.

Đối chiếu dung lượng, loại filesystem, UUID và sơ đồ đĩa đã ghi trước khi thử lỗi. Không đoán theo “ổ thứ nhất”. Nếu thấy nhiều bản clone cùng UUID, tắt VM và tháo bản không liên quan trước khi tiếp tục.

### 6.2. Mở root LUKS bằng thông tin được cấp quyền, nếu cần

Bỏ qua bước này nếu root không mã hóa.

Ví dụ **chỉ khi đã xác minh `/dev/vda3` là container LUKS của root trong VM**, không phải một ổ dữ liệu khác:

```bash
cryptsetup luksUUID /dev/vda3
cryptsetup open --type luks /dev/vda3 rescue-root
lsblk -f
```

Nhập passphrase hợp lệ ở lời nhắc. Lệnh `open` tạo mapping sau khi xác thực thành công; nó không format lại container. Nếu báo không mở được, kiểm tra nguồn và thông tin khôi phục, không thử thay header hoặc tạo LUKS mới. [Tài liệu cryptsetup-open của dự án cryptsetup](https://manpages.debian.org/bookworm/cryptsetup-bin/cryptsetup-open.8.en.html).

Tên `rescue-root` chỉ phục vụ phiên cứu hộ, không phải tên mới để dán vào crypttab. Nếu bên trong là `LVM2_member` thay vì ext4, dừng nhánh lệnh đơn giản: cần xác định logical volume chứa root trước, không mount container LVM như ext4.

### 6.3. Mount root thật và xác minh trước khi ghi

Với sơ đồ LUKS → ext4 trực tiếp vừa xác nhận:

```bash
mkdir -p /mnt
mount -o ro /dev/mapper/rescue-root /mnt
findmnt --mountpoint /mnt
cat /mnt/etc/os-release
cat /mnt/etc/fstab
cat /mnt/etc/crypttab
```

Với root ext4 không mã hóa, thay nguồn mount bằng phân vùng root đã xác minh. Nếu bản cài không dùng mã hóa và không có crypttab thì không tự tạo tệp này.

Chế độ `ro` giúp hạn chế sửa nhầm, nhưng không phải bảo đảm bảo toàn chứng cứ tuyệt đối; một số filesystem có thể replay journal khi mount. Lab đã có snapshot. Nếu ổ thật có dấu hiệu hỏng vật lý hoặc cần giám định, không tiếp tục theo quy trình thực hành này. [Tài liệu mount(8), mục mount chỉ đọc](https://manpages.debian.org/bookworm/mount/mount.8.en.html).

Chỉ khi thấy đúng Ubuntu đã cài, đúng cấu trúc root và không có lỗi lưu trữ, mới cho phép ghi:

```bash
mount -o remount,rw /mnt
STAMP=$(date +%Y%m%d-%H%M%S)
cp -a /mnt/etc/fstab "/mnt/etc/fstab.before-rescue-$STAMP"
if [ -f /mnt/etc/crypttab ]; then
    cp -a /mnt/etc/crypttab "/mnt/etc/crypttab.before-rescue-$STAMP"
fi
nano /mnt/etc/fstab
# Chỉ khi cần sửa crypttab:
nano /mnt/etc/crypttab
```

Ở nhánh này, mọi chỉnh sửa bản cài phải có tiền tố `/mnt` cho đến khi vào chroot.

### 6.4. Chuẩn bị chroot nếu phải dựng lại initramfs

Nếu chỉ sửa dòng fstab của ổ dữ liệu, có thể không cần chroot. Nếu sửa root mã hóa hoặc cấu hình giai đoạn sớm, cần chạy công cụ của bản cài.

1. Đọc fstab của bản cài và đối chiếu thiết bị để biết `/boot` có riêng hay không.
2. Nếu có `/boot` riêng, mount **đúng filesystem đó** vào `/mnt/boot` trước khi cập nhật.
3. Nếu bản cài cần ESP tại `/boot/efi`, mount đúng ESP vào `/mnt/boot/efi` sau `/boot`.
4. Nếu có `/usr` riêng hoặc bố cục phức tạp, phải chuẩn bị đúng các mount cần thiết trước; không tiếp tục với một chroot thiếu thành phần.

Các lệnh mount `/boot` phụ thuộc thiết bị thực tế nên không có tên ổ cố định để sao chép. Dùng `findmnt --mountpoint /mnt/boot` để xác nhận mount riêng khi thiết kế yêu cầu.

Sau khi các filesystem của bản cài đã sẵn sàng:

```bash
for p in /dev /proc /sys /run; do
    mount --rbind "$p" "/mnt$p"
    mount --make-rslave "/mnt$p"
done
chroot /mnt /bin/bash
```

Bind mount đưa các cây thiết bị và thông tin kernel cần thiết vào chroot. `--make-rslave` hạn chế việc tháo mount phía chroot lan ngược sang Live.

**Trong chroot**, đường dẫn `/etc` và `/boot` giờ thuộc bản cài:

```bash
cat /etc/os-release
findmnt --verify --verbose
ls /lib/modules
df -h /boot
dpkg-query -W initramfs-tools cryptsetup-initramfs
update-initramfs -u -k all
```

Nếu công cụ/hook cần thiết bị thiếu hoặc dựng ảnh báo lỗi, dừng để khôi phục môi trường đúng. Không coi một dòng “Generating...” là chứng nhận thành công.

Lưu ý quan trọng:

- `uname -r` vẫn là kernel của Live; không lấy nó làm phiên bản kernel cần sửa của bản cài.
- Việc dùng tên tạm `rescue-root` có thể khiến kiểm tra nguồn theo tên mapper cũ xuất hiện cảnh báo; phải đối chiếu đúng thiết kế, không đổi cấu hình vĩnh viễn chỉ để khớp tên cứu hộ.
- Chroot không khởi động một systemd riêng. Không dùng `systemctl start` hoặc `daemon-reload` bên trong để “kiểm tra boot” của bản cài.
- Không chạy `mount -a` ngoài chroot với fstab của bản cài: điểm gắn như `/boot` có thể tác động môi trường Live.
- Sự cố của hai tệp này không tự động đòi hỏi cài lại GRUB. Nếu có bằng chứng tham số boot sai, đó là nhánh chẩn đoán khác.

Initramfs tìm thiết bị root trong userspace sớm; cập nhật phải ghi vào `/boot` của bản cài đích. [Tài liệu update-initramfs của initramfs-tools trên Debian](https://manpages.debian.org/bookworm/initramfs-tools/update-initramfs.8.en.html).

### 6.5. Thoát và tháo theo thứ tự

Ra khỏi chroot và trở lại Live:

```bash
exit
cd /
sync
umount -R /mnt
```

Nếu còn báo busy, kiểm tra terminal hoặc tiến trình đang sử dụng `/mnt`; không mặc định dùng force/lazy unmount. Sau khi toàn bộ mount bên dưới `/mnt` đã được tháo, chỉ đóng mapping do chính phiên này mở:

```bash
cryptsetup close rescue-root
```

Bỏ qua lệnh close nếu bạn không mở mapping này. Tắt hoặc reboot Live theo cách bình thường, tháo ISO khỏi VM rồi khởi động bản cài.

## 7. nofail và timeout: chính sách, không phải thuốc chữa mọi lỗi

Trong fstab, có thể dùng ví dụ sau cho **ổ dữ liệu phụ được phép vắng mặt**:

```fstab
UUID=UUID_FS_THUC_TE /srv/lab-data ext4 defaults,nofail,x-systemd.device-timeout=10s 0 2
```

`nofail` làm thay đổi quan hệ phụ thuộc với quá trình boot. `x-systemd.device-timeout=10s` giới hạn chờ thiết bị xuất hiện trong cấu hình fstab do systemd xử lý; nó không thay thế timeout cho thao tác mount hoặc nhập passphrase. [Tài liệu systemd.mount 255](https://www.freedesktop.org/software/systemd/man/255/systemd.mount.html).

Với ổ mã hóa phụ do systemd xử lý, chỉ thêm `nofail` vào crypttab mà giữ mount tương ứng là bắt buộc vẫn có thể khiến boot thất bại. Phải xét cả hai đầu của chuỗi phụ thuộc. Tùy chọn của systemd không mặc nhiên được script initramfs xử lý giống hệt. [Tài liệu crypttab 255, mục nofail](https://www.freedesktop.org/software/systemd/man/255/crypttab.html#nofail).

Trong bài thực hành lỗi, hãy khôi phục UUID đúng trước; không dùng nofail để che triệu chứng.

Ngay cả khi máy vào được màn hình đăng nhập, một thư mục như `/srv/lab-data` có thể chỉ là thư mục trống trên root vì mount đã bị bỏ qua. Ứng dụng ghi vào đó sẽ tạo dữ liệu sai chỗ, khiến hai tập dữ liệu chồng lên nhau khi mount lại. Do đó:

- Không coi “đăng nhập được” là “dữ liệu đã phục hồi”.
- Không cho ứng dụng ghi trước khi xác minh mount.
- Không dùng nofail cho root hay ổ dịch vụ bắt buộc chỉ để đạt boot xanh.
- Nếu ổ thật sự tùy chọn, cần chính sách dịch vụ rõ ràng khi nó vắng mặt.

## 8. Bài thực hành có kiểm soát

### 8.1. Chuẩn bị và dữ kiện

Dùng một VM độc lập đã cài Ubuntu và có cấu hình **đang hoạt động** sau:

| Thành phần | Trạng thái chuẩn |
|---|---|
| Root | ext4 không mã hóa, không nằm trên các ổ dữ liệu |
| Ổ dữ liệu A | Một phân vùng ext4 riêng, mount tại `/srv/lab-data` |
| Ổ dữ liệu B | Một container LUKS có ext4 trực tiếp bên trong, mapping `cryptdata`, mount tại `/srv/lab-secret` |
| Phương thức mở B | Passphrase hợp lệ do người học quản lý; không token/keyfile |
| Quan hệ boot | Hai mount dữ liệu là bắt buộc trong riêng lab, không `nofail` hoặc `noauto` |
| Phương tiện cứu hộ | ISO Live, console VM, snapshot máy đã tắt |

Việc tạo phân vùng và định dạng không thuộc bài này. Dùng các đĩa ảo rỗng đã được chuẩn bị cho lab; nếu chưa có, hoàn thành cấu hình lưu trữ cơ bản trước, không thử trên ổ thật.

Ghi vào bảng làm bài ba giá trị lấy từ VM: UUID_FS của A, UUID_LUKS của B và UUID_FS bên trong B. Không đưa passphrase vào bảng. Dùng tên thiết bị thực tế của VM thay cho ví dụ `/dev/vdc1`.

Hai dòng fstab tốt có dạng:

```fstab
UUID=UUID_FS_A /srv/lab-data ext4 defaults 0 2
UUID=UUID_FS_B /srv/lab-secret ext4 defaults 0 2
```

Dòng crypttab tốt có dạng:

```text
cryptdata UUID=UUID_LUKS_B none luks
```

Thay mọi chỗ giữ chỗ bằng giá trị thật, xác nhận hai mount và một lần boot bình thường, rồi tắt VM để tạo snapshot **baseline**.

### 8.2. Ca A: fstab trỏ đến UUID không tồn tại

1. Từ baseline đang hoạt động, sao lưu fstab.
2. Chỉ thay nguồn của dòng `/srv/lab-data` bằng `UUID=00000000-0000-0000-0000-000000000001`, sau khi xác nhận UUID đó không tồn tại trong lab.
3. Không đổi dòng root, crypttab hay dữ liệu trên ổ.
4. Chạy `findmnt --verify --verbose`, ghi nhận lỗi nguồn.
5. Chỉ trong VM dùng một lần, reboot có chủ đích để quan sát chờ thiết bị hoặc emergency mode.
6. Sửa lại đúng UUID bằng quy trình A nếu có shell quản trị hợp lệ; nếu không, dùng quy trình B.
7. Boot lại và xác nhận chính xác `/srv/lab-data` là mount riêng.

Kết quả cần nộp: dòng lỗi ban đầu, UUID thực tế, dòng đã sửa và kết quả `findmnt --mountpoint /srv/lab-data` sau reboot.

### 8.3. Ca B: crypttab trỏ sai UUID LUKS

**Khôi phục snapshot baseline trước khi bắt đầu. Không cộng dồn lỗi của ca A.**

1. Sao lưu crypttab.
2. Chỉ thay UUID nguồn của `cryptdata` bằng UUID không tồn tại nêu trên; giữ nguyên fstab.
3. Reboot VM để quan sát mapping không xuất hiện và mount phía sau không hoàn tất. Hành vi cụ thể có thể là chờ thiết bị hoặc vào chế độ cứu hộ tùy phụ thuộc của bản cài.
4. Dùng nguồn đã xác minh để đọc UUID_LUKS thực tế.
5. Khôi phục đúng UUID trong crypttab. Không lấy UUID_FS_B để thay.
6. Vì đây là ổ dữ liệu không được đưa vào giai đoạn initramfs của lab, kiểm tra bằng systemd sau khi sửa hoặc bằng boot mới. Không mặc định cần dựng lại initramfs.
7. Nhập passphrase hợp lệ khi boot, kiểm tra mapping rồi kiểm tra mount.

Kết quả cần nộp: sơ đồ nguồn LUKS → mapping → ext4 → điểm gắn, bằng chứng lỗi ở tầng nào và trạng thái cả hai tầng sau sửa.

### 8.4. Tình huống nâng cao, không gây lỗi trực tiếp trên root

Với một bản cài root mã hóa khác, hãy lập kế hoạch cứu hộ trên giấy:

- Làm sao nhận diện container LUKS và filesystem root?
- Đường dẫn nào của bản cài cần chỉnh từ Live?
- Có `/boot` riêng không, và làm sao xác minh đang ghi đúng nơi?
- Vì sao chỉ sửa crypttab rồi reboot có thể chưa đủ?
- Khi nào phải dừng vì thiếu khóa hợp lệ hoặc chưa hiểu tầng LVM?

Không cần sửa sai root để chứng minh hiểu quy trình.

## 9. Tiêu chí hoàn tất và cách quay lui

Một ca cứu hộ đạt yêu cầu khi:

- Dòng cấu hình đã sửa khớp với thiết bị và mục đích sử dụng thực tế.
- Các cảnh báo từ kiểm tra cấu hình được giải thích hoặc xử lý, không bỏ qua hàng loạt.
- Mapping cần thiết được mở bằng phương thức được phép.
- Mountpoint đúng tồn tại, nguồn đúng và tùy chọn phù hợp.
- Nếu có cập nhật initramfs, thao tác đã thành công trên bản cài đích.
- Sau boot mới, không còn lỗi unit liên quan và dữ liệu lab cũ vẫn truy cập được.
- Nếu chỉ vô hiệu hóa tạm một dòng phụ, kết quả phải ghi là “boot tạm, chưa phục hồi mount”, không phải hoàn tất toàn bộ.

Kiểm tra trên bản cài sau lần boot cuối:

```bash
systemctl --failed
sudo findmnt --verify --verbose
findmnt --mountpoint /srv/lab-data -o SOURCE,TARGET,FSTYPE,OPTIONS
sudo cryptsetup status cryptdata
findmnt --mountpoint /srv/lab-secret -o SOURCE,TARGET,FSTYPE,OPTIONS
journalctl -b -p warning --no-pager
```

Không xóa trạng thái failed trước khi đọc log chỉ để bảng kiểm trông sạch. Một lỗi dịch vụ không liên quan phải được tách khỏi sự cố đang xử lý, không bị che đi.

Nếu sửa nhầm, quay về snapshot baseline của lab. Hoặc từ shell quản trị/Live, chép lại đúng bản sao của fstab/crypttab vào **bản cài đích**, kiểm tra lại; nếu trước đó đã dựng initramfs chứa thay đổi sai, phải dựng lại ảnh sau khi phục hồi cấu hình. Không chỉ hoàn tác tệp trên root rồi để lại ảnh boot sai.

## 10. Tự kiểm tra

**Câu 1.** `blkid` trên phân vùng báo `TYPE="crypto_LUKS"`. Có nên ghi phân vùng đó thành nguồn ext4 trực tiếp trong fstab?

**Câu 2.** `findmnt --verify` thành công, nhưng sau reboot root mã hóa vẫn lỗi vì crypttab cũ. Vì sao?

**Câu 3.** Chạy `systemctl start` với mapping đã mở sẵn có chứng minh crypttab mới hoạt động không?

**Câu 4.** Trong Live, `/mnt/etc/fstab` đã sửa nhưng `update-initramfs` được chạy ngoài chroot. Có đủ bằng chứng bản cài đã được cập nhật không?

**Câu 5.** Đã thêm nofail và máy đăng nhập được nhưng `/srv/lab-data` không phải mountpoint. Có nên cho dịch vụ ghi vào thư mục đó?

### Gợi ý tự đối chiếu

1. Không. Phải mở container bằng thông tin hợp lệ, xác định filesystem bên trong rồi mount đúng tầng.
2. Công cụ kiểm tra fstab không kiểm tra toàn bộ crypttab hay nội dung ảnh initramfs; cấu hình dùng sớm có thể cần được đóng lại vào ảnh.
3. Không. Mapping hiện có có thể che lỗi cấu hình. Lần boot mới trong VM là bước kiểm tra quan trọng.
4. Không. Công cụ có thể đã tác động Live thay vì bản cài. Cần xác minh mount, chroot và ảnh trong `/boot` đích.
5. Không. Dịch vụ có thể ghi nhầm vào root, che giấu việc ổ dữ liệu chưa được gắn.

## 11. Nguyên tắc cần nhớ

**Xác định đúng tầng → sao lưu → sửa tối thiểu → kiểm tra có mục tiêu → cập nhật đúng ảnh boot khi cần → kiểm chứng qua boot mới.**

Không format để chữa UUID sai. Không đổi khóa để chữa đường dẫn sai. Không thêm nofail để che lỗi của dữ liệu bắt buộc. Và không nhầm sửa cấu hình khởi động với vượt qua mã hóa.

Các lệnh ở đây là hướng dẫn thực hành có điều kiện, không phải báo cáo rằng chúng đã được chạy thành công trên một VM cụ thể. Khi áp dụng cho Ubuntu khác phiên bản, đối chiếu thêm `man fstab`, `man crypttab` và tài liệu của các gói đang cài; đặc biệt chú ý khác biệt giữa script initramfs-tools và systemd.
