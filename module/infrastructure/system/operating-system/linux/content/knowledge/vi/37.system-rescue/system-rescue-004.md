# Khôi phục GRUB và mục khởi động UEFI

## Mục tiêu và phạm vi

Sau bài học, bạn có thể phân biệt lỗi firmware, tệp EFI và cấu hình GRUB; nhận diện đúng root, `/boot` và EFI System Partition (ESP); khôi phục bộ nạp Ubuntu có chữ ký; tạo lại mục UEFI khi cần; kiểm chứng hệ thống khởi động mà không làm yếu Secure Boot.

Bài thực hành dùng **Ubuntu 24.04 LTS amd64, UEFI/GPT trong máy ảo dùng một lần**, root ext4 không mã hóa và không có `/boot` riêng. Đây là bài cứu hộ trong module OPERATING_SYSTEM_LINUX, không phải hướng dẫn cài lại hệ điều hành hay nâng cấp bản LTS.

> Chỉ thực hiện trên hệ thống bạn sở hữu hoặc được giao quyền cứu hộ. Không thay mật khẩu, vượt xác thực GRUB/firmware, phá mã hóa, tắt Secure Boot hay xóa khóa tin cậy. Nếu cần mật khẩu quản trị hoặc khóa khôi phục mà bạn không có, dừng và liên hệ chủ hệ thống.

## 1. Hiểu ba lớp cần khôi phục

Một máy Ubuntu UEFI thông thường có chuỗi:

~~~text
Firmware UEFI
    |
    | mục Boot#### trong NVRAM trỏ tới tệp trên ESP
    v
EFI/ubuntu/shimx64.efi
    |
    v
EFI/ubuntu/grubx64.efi
    |
    | tìm cấu hình, kernel và initramfs
    v
/boot/grub/grub.cfg -> vmlinuz + initrd.img -> Linux
~~~

ESP là phân vùng hệ thống EFI, thường dùng FAT và được gắn tại `/boot/efi`. Còn `/boot` chứa kernel, initramfs và cấu hình GRUB; nó có thể nằm trong root hoặc trên phân vùng riêng. **ESP và `/boot` không phải một thứ.** Ubuntu dùng `/etc/default/grub` và các script trong `/etc/grub.d/` để tạo `/boot/grub/grub.cfg`; không sửa trực tiếp tệp sinh ra này. Xem [cấu trúc GRUB2 của Ubuntu](https://ubuntu.com/os/docs/latest/explanation/system-management/boot-process/about-grub2/).

Với Secure Boot, firmware xác minh shim, shim xác minh GRUB và GRUB xác minh kernel theo chuỗi tin cậy. Trên amd64, Ubuntu cung cấp `shim-signed` và `grub-efi-amd64-signed`. Tạo một mục UEFI đúng đường dẫn không làm cho tệp không hợp lệ trở thành đáng tin cậy. Xem [UEFI Secure Boot của Ubuntu](https://documentation.ubuntu.com/security/security-features/platform-protections/secure-boot/).

Ba lớp cần phân biệt:

| Lớp | Dữ liệu chính | Công việc sửa chữa |
|---|---|---|
| Firmware | `Boot####`, `BootOrder`, `BootNext` | Kiểm tra đường dẫn, thử mục đúng, tạo mục còn thiếu |
| ESP | Các tệp `EFI/ubuntu/*.efi` | Khôi phục bằng gói Ubuntu có chữ ký |
| GRUB và hệ điều hành | `/boot/grub/grub.cfg`, kernel, initramfs | Sinh lại menu; xử lý lỗi kernel riêng nếu có |

Vì vậy, `update-grub` không thay thế việc sửa mục firmware; tạo lại `Boot####` cũng không khôi phục một ESP đã mất.

## 2. Chọn nhánh sửa theo bằng chứng

Bảng dưới là khung suy luận, không phải kết luận chỉ dựa trên một dòng lỗi.

| Hiện tượng | Cần kiểm tra trước | Không nên làm ngay |
|---|---|---|
| Firmware báo không có thiết bị khởi động | Đĩa có được nhận không; mục UEFI và ESP | Định dạng ESP hoặc cài lại Ubuntu |
| Máy vào hệ điều hành khác | BootOrder và mục Ubuntu có còn không | Xóa mục của hệ điều hành kia |
| Hiện `grub>` | Cấu hình có được tìm thấy không | Kết luận đĩa hỏng |
| Hiện `grub rescue>` | Đường dẫn module và phân vùng chứa GRUB | Gõ các tên đĩa đoán mò |
| Báo lỗi chữ ký hoặc `Security Violation` | Live ISO, shim/GRUB có chữ ký và thông báo firmware | Tắt xác minh để bỏ qua lỗi |
| Menu GRUB hiện, sau đó vào `(initramfs)` | UUID root, khả năng đọc root, initramfs | Lặp lại cài GRUB nhiều lần |
| Ubuntu khởi động nhưng thiếu hệ điều hành khác trong menu | Mục UEFI độc lập, chính sách phát hiện hệ điều hành | Tự động bật quét mọi phân vùng |

Nếu thiết bị biến mất hoặc có lỗi I/O, ưu tiên bảo toàn dữ liệu và chẩn đoán lưu trữ. Không cài đè bootloader lên đĩa nghi hỏng. Nếu filesystem hoặc bảng phân vùng sai, bài này không phải quy trình sửa chúng.

## 3. Chuẩn bị môi trường cứu hộ an toàn

### Máy ảo thực hành

Chuẩn bị trước:

- Một VM UEFI amd64 đã cài Ubuntu 24.04 LTS với Secure Boot hoạt động, một đĩa ảo khoảng 30 GiB.
- Một ESP FAT32 và một root ext4; ghi lại sơ đồ thực tế sau cài đặt.
- ISO Ubuntu chính thức, cùng kiến trúc và phù hợp bản cài; có thể vào phiên **Try Ubuntu**.
- Một bản sao đĩa ảo và bản sao trạng thái firmware/NVRAM của VM khi VM đã tắt. Không mặc định snapshot đĩa luôn bao gồm biến UEFI.
- Mạng NAT để lấy gói từ kho Ubuntu được xác thực; không cần mở cổng ra Internet.

**Không gắn raw disk, physical disk passthrough, ổ USB thật hay thư mục dữ liệu nhạy cảm của máy chủ vào VM.** Thực hiện trong console của VM, không trong terminal máy chủ. Không dùng WSL, container hoặc chroot trên máy chủ thay cho VM: thao tác UEFI phải thuộc firmware của chính VM.

Bài không yêu cầu tự phá ESP hoặc xóa mục firmware để tạo lỗi. Giảng viên có thể cấp bản sao VM lỗi. Nếu không có bản lỗi, luyện nhận diện, sao lưu, sinh lại cấu hình và thử mục khởi động hiện hữu vẫn có giá trị.

### Phiếu trước thay đổi

Ghi lại:

1. Quyền được cứu hộ và tài sản được phép sửa.
2. VM/đĩa đích, kiểu firmware, kiến trúc, bản Ubuntu.
3. Ảnh lỗi, các thay đổi gần nhất và tình trạng backup.
4. UUID root, UUID ESP, PARTUUID ESP, vị trí `/boot`.
5. BootOrder và đường dẫn loader trước sửa.
6. Điều kiện dừng và phương án trở lại bản sao tốt.

Trên máy thật, cần thêm cửa sổ bảo trì, bản sao dữ liệu đã kiểm chứng và thông tin khôi phục mã hóa do chủ máy giữ. Thay đổi chuỗi khởi động có thể khiến hệ thống yêu cầu khóa khôi phục. Không đưa khóa hoặc mật khẩu vào báo cáo.

## 4. Khởi động Live đúng chế độ

Trong menu firmware của VM, chọn thiết bị ISO theo nhánh UEFI rồi chọn Try Ubuntu. Không chọn trình cài đặt và không đổi sang Legacy/CSM.

Trong terminal **phiên Live**:

~~~bash
test -d /sys/firmware/efi && echo "Live dang o UEFI"
uname -m
sudo efibootmgr -v
mokutil --sb-state
~~~

Kỳ vọng kiến trúc `x86_64`, có thư mục EFI và đọc được các mục firmware. `mokutil --sb-state` chỉ hiển thị trạng thái Secure Boot; không dùng các chức năng thay đổi khóa hoặc chính sách trong bài này. Xem [tài liệu mokutil](https://manpages.ubuntu.com/manpages/resolute/man1/mokutil.1.html).

Nếu thư mục EFI không tồn tại, dừng nhánh UEFI và boot lại ISO đúng chế độ. Nếu `efibootmgr` báo không hỗ trợ EFI variables, kiểm tra chế độ boot và quyền truy cập biến, không coi đó là bằng chứng ESP hỏng. Công cụ cần quyền truy cập EFI variables của kernel đang chạy. Xem [efibootmgr trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/efibootmgr.8.html).

> Mọi lệnh bên dưới được chạy lần lượt. Một bước lỗi thì dừng để đọc thông báo, không dán tiếp toàn bộ quy trình.

## 5. Nhận diện đúng đĩa và phân vùng

Từ phiên Live:

~~~bash
lsblk -o NAME,PATH,SIZE,TYPE,FSTYPE,LABEL,UUID,PARTUUID,PARTTYPE,MOUNTPOINTS
sudo blkid
sudo efibootmgr -v
~~~

Trong bài giả định, **sau khi đã đối chiếu** bạn xác nhận:

| Đối tượng | Giá trị minh họa |
|---|---|
| Đĩa ảo đích | `/dev/vda` |
| ESP, phân vùng số 1 | `/dev/vda1`, FAT32 |
| Root, phân vùng số 2 | `/dev/vda2`, ext4 |
| `/boot` riêng | Không có |
| Kiến trúc của bản cài | amd64 |

Tên thực tế có thể là `/dev/sda` hoặc `/dev/nvme0n1`. Không suy rằng thiết bị đầu tiên là Ubuntu. ESP trên GPT có PARTTYPE `c12a7328-f81f-11d2-ba4b-00a0c93ec93b`; một phân vùng FAT đơn thuần chưa đủ chứng minh đó là ESP đúng.

UUID filesystem khác PARTUUID của phân vùng. Cần đối chiếu `/etc/fstab` với dữ liệu thiết bị; không thay chúng cho nhau. Các định danh này được giải thích trong [tài liệu findfs](https://manpages.ubuntu.com/manpages/resolute/man8/findfs.8.html).

Các lệnh ví dụ sau **chỉ hợp lệ khi sơ đồ VM đúng như bảng**. Nếu khác, lập bảng mới trước khi thay thiết bị trong lệnh; không chạy thử trên từng đĩa để tìm đĩa đúng.

### Kiểm tra root trước khi cho phép ghi

Với root ext4 của bài lab, gắn chỉ đọc và không phát lại journal:

~~~bash
sudo mkdir -p /mnt
sudo mount -t ext4 -o ro,noload /dev/vda2 /mnt
cat /mnt/etc/os-release
cat /mnt/etc/fstab
ls /mnt/boot
~~~

`noload` dành cho ext4 trong ví dụ, không phải tùy chọn chung cho mọi filesystem. Root chưa tắt sạch có thể cho góc nhìn chưa đầy đủ khi bỏ journal; gặp bất thường thì dừng để xử lý filesystem theo quy trình riêng. Xem [tùy chọn mount](https://manpages.ubuntu.com/manpages/noble/man8/mount.8.html).

Đối chiếu root trong fstab, ESP gắn tại `/boot/efi` và các tệp kernel trong `/boot`. Nếu fstab có `/boot` riêng, không dùng nguyên nhánh lab: phải xác định và gắn nó trước ESP. Nếu gặp LUKS, LVM, RAID, Btrfs subvolume, ZFS hoặc nhiều ESP, dừng ở bước nhận diện và dùng quy trình phù hợp. Chỉ mở dữ liệu mã hóa bằng khóa được chủ máy cấp, không tìm cách vượt mã hóa.

## 6. Sao lưu bằng chứng và cấu hình

Thực hiện sao lưu khi root vẫn ở chế độ chỉ đọc. Gắn ESP đúng vào dưới cây root:

~~~bash
sudo mount -o ro /dev/vda1 /mnt/boot/efi
findmnt -R /mnt
ls /mnt/boot/efi/EFI
ls /mnt/boot/efi/EFI/ubuntu
~~~

Nếu thư mục gắn không tồn tại, chưa tạo vội: kiểm tra lại đã chọn đúng root và cấu trúc fstab chưa. Trên một bản cài lab bình thường, `/boot/efi` có sẵn.

Trong phiên Live, lưu bản ghi tạm:

~~~bash
mkdir -p "$HOME/rescue-evidence"
sudo efibootmgr -v > "$HOME/rescue-evidence/efibootmgr-before.txt"
sudo blkid > "$HOME/rescue-evidence/blkid-before.txt"
sudo tar -C /mnt/boot/efi -cpf "$HOME/rescue-evidence/esp-before.tar" .
sudo tar -C /mnt -cpf "$HOME/rescue-evidence/grub-before.tar" \
  etc/default/grub etc/grub.d boot/grub
~~~

Đây là bản sao tệp và bản ghi, **không phải bản sao đầy đủ phân vùng, bảng phân vùng hoặc NVRAM**. Nếu một đường dẫn bị thiếu, ghi nhận lỗi và sao lưu những phần còn đọc được, không tuyên bố backup đầy đủ.

Dữ liệu trong `$HOME` của Live thường mất sau reboot. Trước khi sửa, xuất bộ bằng chứng ra nơi backup riêng của phòng lab, chẳng hạn đĩa ảo backup chuyên dụng được xác nhận, đồng thời giữ bản sao VM đã tắt. Không thêm một ổ thật chỉ để hoàn thành bài tập. Khi không có nơi lưu an toàn, dừng phần ghi.

## 7. Dựng cây gắn để sửa bản Ubuntu đã cài

Sau khi có bản sao, tháo hai mount chỉ đọc và gắn lại cho phép ghi:

~~~bash
sudo umount /mnt/boot/efi
sudo umount /mnt
sudo mount /dev/vda2 /mnt
sudo mount /dev/vda1 /mnt/boot/efi
findmnt -R /mnt
~~~

Nếu có `/boot` riêng, thứ tự phải là **root → /boot → ESP**. Gắn ESP vào một thư mục rỗng mà quên gắn `/boot` riêng có thể làm công cụ ghi cấu hình vào sai filesystem.

Để các công cụ trong bản cài thấy thiết bị và giao diện kernel, gắn đệ quy các cây hệ thống, rồi chuyển bản gắn thành slave:

~~~bash
for d in dev proc sys run; do
  sudo mount --rbind "/$d" "/mnt/$d" || break
  sudo mount --make-rslave "/mnt/$d" || break
done
findmnt -R /mnt
~~~

Kiểm tra đủ bốn cây trước khi tiếp tục. `--rbind` bao gồm mount con như `/dev/pts`; `--make-rslave` hạn chế việc tháo mount trong cây cứu hộ lan ngược ra phiên Live. Không tháo `/dev`, `/sys` hoặc `/run` gốc của Live. Xem [mount: bind và propagation](https://manpages.ubuntu.com/manpages/noble/man8/mount.8.html).

Vào bản cài:

~~~bash
sudo chroot /mnt /bin/bash
~~~

Từ đây đến lệnh `exit` là **bên trong chroot**, chạy với root, không thêm `sudo`:

~~~bash
cat /etc/os-release
dpkg --print-architecture
findmnt /boot/efi
test -d /sys/firmware/efi && echo "EFI interface present"
ls /boot
~~~

Chỉ tiếp tục nếu đúng Ubuntu 24.04, amd64 và ESP đã xác nhận. Chroot đổi gốc đường dẫn cho tiến trình, **không khởi động kernel của bản cài**. Do đó `uname -r` vẫn là kernel Live, không dùng nó để chọn kernel cần sửa. Xem [chroot](https://manpages.ubuntu.com/manpages/noble/man8/chroot.8.html).

## 8. Sửa cấu hình trước nếu tệp EFI vẫn tốt

Nếu Ubuntu đã vào được GRUB và vấn đề chỉ là cấu hình menu thiếu hoặc lỗi, có thể chỉ cần:

~~~bash
update-grub
grub-script-check /boot/grub/grub.cfg
~~~

`update-grub` tạo lại menu của bản cài đang chroot. Đọc log để biết có tìm thấy kernel và initramfs phù hợp hay không. Không ghi cấu hình chính vào `/boot/efi/EFI/ubuntu/grub.cfg`: tệp nhỏ tại ESP, nếu có, có vai trò dẫn đến cấu hình chính, không thay cho nó.

`grub-script-check` chỉ kiểm tra cú pháp. Kết quả tốt không chứng minh UUID đúng, kernel đọc được hay firmware sẽ chọn đúng mục. Xem [grub-script-check](https://manpages.ubuntu.com/manpages/noble/man1/grub-script-check.1.html).

Nếu kernel hoặc initramfs mất, đừng tạo một menu trỏ tới tên tệp tưởng tượng. Chuyển sang chẩn đoán gói kernel/initramfs đúng bản Ubuntu. Không nâng cấp toàn hệ thống, cài Snap hoặc thay Netplan chỉ vì đang trong phiên cứu hộ boot.

## 9. Khôi phục bộ nạp EFI bằng gói Ubuntu có chữ ký

Nhánh này dành cho tệp EFI mất/hỏng hoặc bộ cài GRUB cần khôi phục, không bắt buộc khi lỗi chỉ nằm ở BootOrder.

Vẫn trong chroot, kiểm tra mạng và dung lượng:

~~~bash
getent hosts archive.ubuntu.com
df -h / /boot /boot/efi
df -i / /boot
apt-cache policy shim-signed grub-efi-amd64-signed grub-efi-amd64-bin grub2-common
~~~

Nếu DNS không hoạt động, sửa kết nối của Live và kiểm tra `/etc/resolv.conf` trong chroot cùng cây `/run` đã bind. Không ghi đè mù một symlink và không vô hiệu hóa kiểm tra kho gói. Khi chưa có kết nối hoặc bộ gói offline được xác thực đúng bản, dừng bước cài lại.

~~~bash
apt-get update
apt-get -s --no-remove install --reinstall \
  shim-signed grub-efi-amd64-signed grub-efi-amd64-bin grub2-common
~~~

Đọc phương án mô phỏng. Nếu nó đòi gỡ gói, đổi sang kiến trúc khác hoặc lấy gói từ nguồn ngoài dự kiến, dừng. Sau khi xác nhận:

~~~bash
apt-get --no-remove install --reinstall \
  shim-signed grub-efi-amd64-signed grub-efi-amd64-bin grub2-common
~~~

`--reinstall` cài lại gói; `-s` mô phỏng; `--no-remove` chặn phương án cần gỡ gói. Không dùng `-y` để bỏ qua việc đọc thay đổi. Xem [apt-get](https://manpages.ubuntu.com/manpages/noble/man8/apt-get.8.html).

Script cấu hình gói có thể đã triển khai tệp EFI và tác động mục firmware. Kiểm tra kết quả, không mặc định phải tạo thêm một mục nữa:

~~~bash
ls -l /boot/efi/EFI/ubuntu/
efibootmgr -v
~~~

Nếu vẫn cần triển khai lại rõ ràng trong đúng VM này, kiểm tra `grub-install --help` có hỗ trợ tùy chọn dưới đây, rồi chạy:

~~~bash
grub-install --target=x86_64-efi \
  --efi-directory=/boot/efi \
  --bootloader-id=ubuntu \
  --uefi-secure-boot
update-grub
grub-script-check /boot/grub/grub.cfg
~~~

Lệnh chỉ rõ nền tảng EFI, gốc ESP và yêu cầu ảnh dùng được với Secure Boot của Ubuntu. Nó có thể cập nhật cả tệp lẫn NVRAM. Nếu không hỗ trợ tùy chọn, thiếu ảnh đã ký, hoặc công cụ từ chối, **dừng và giữ log**; không thêm `--force`, đổi sang ảnh unsigned hay bỏ xác minh. Xem [grub-install của Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man8/grub-install.8.html).

Trên arm64, tên gói và tên loader khác; trên BIOS, cơ chế cài khác. Không thay một vài chữ rồi áp nguyên lệnh amd64. Các bản phân phối khác cũng có cách đóng gói GRUB riêng.

## 10. Khôi phục mục firmware khi tệp đã đúng

Bước này thực hiện **ngoài chroot**, trong Live, sau:

~~~bash
exit
sudo efibootmgr -v
~~~

Đầu ra minh họa, không phải mã mục dùng chung:

~~~text
BootCurrent: 0005
BootOrder: 0005,0001,0003
Boot0001* Other OS ...
Boot0003* ubuntu HD(1,GPT,<PARTUUID-ESP>,...)/File(\EFI\ubuntu\shimx64.efi)
Boot0005* UEFI Virtual CDROM ...
~~~

Đối chiếu GUID trong `HD(...,GPT,...)` với PARTUUID ESP, không phải UUID FAT. Nhãn `ubuntu` giống nhau chưa chứng minh mục đúng.

### Nếu mục Ubuntu đã tồn tại và trỏ đúng

Không tạo mới. Có thể thử một lần bằng mục đang có:

~~~bash
# Chi dung 0003 neu dau ra thuc te xac nhan do la muc Ubuntu dung.
sudo efibootmgr --bootnext 0003
sudo efibootmgr -v
~~~

`BootNext` ưu tiên một lần, khác `BootOrder` lâu dài. Để hủy lựa chọn thử trước khi reboot, dùng `sudo efibootmgr --delete-bootnext`. Ý nghĩa các biến được mô tả trong [efibootmgr](https://manpages.ubuntu.com/manpages/noble/man8/efibootmgr.8.html).

### Nếu không có mục đúng nhưng tệp shim đã được khôi phục

Chỉ trong VM có **đĩa /dev/vda, ESP số 1 đã xác minh**, kiểm tra tệp rồi tạo mục:

~~~bash
sudo test -f /mnt/boot/efi/EFI/ubuntu/shimx64.efi
sudo efibootmgr --create \
  --disk /dev/vda --part 1 \
  --label ubuntu \
  --loader '\EFI\ubuntu\shimx64.efi'
sudo efibootmgr -v
~~~

Nếu kiểm tra tệp thất bại, không chạy lệnh tạo mục. Lệnh create có thể đưa mục mới vào BootOrder; ghi lại thay đổi. Chọn mã vừa tạo từ đầu ra để thử bằng BootNext, không đoán mã kế tiếp. Tham số loader là đường dẫn **tương đối từ gốc ESP theo cú pháp EFI**, không phải `/mnt/boot/efi/...`. Xem [các tùy chọn efibootmgr](https://manpages.ubuntu.com/manpages/jammy/man8/efibootmgr.8.html).

Không xóa mục cũ chỉ vì trùng nhãn. Không xóa biến EFI hàng loạt. Nếu firmware không cho ghi NVRAM hoặc dung lượng biến đầy, dừng để xử lý đúng firmware/VM; không tự chuyển sang ghi đường dẫn fallback.

### Chỉ đổi BootOrder sau khi đã boot thử thành công

Trong Ubuntu đã khởi động từ đĩa ảo, đọc lại toàn bộ danh sách. Ví dụ **chỉ nếu** các mã thực tế đúng như đầu ra ở trên:

~~~bash
sudo efibootmgr --bootorder 0003,0001,0005
sudo efibootmgr -v
~~~

Lệnh đặt cả danh sách, không có nghĩa đơn giản là “đưa Ubuntu lên đầu và tự giữ mọi mục khác”. Giữ lại các mục hợp lệ theo chính sách máy; nếu danh sách thực tế có thêm mục thì không dùng nguyên ví dụ.

## 11. Trường hợp chỉ còn dấu nhắc GRUB

Nhánh này chỉ giúp vào menu tạm khi GRUB còn đọc được phân vùng. Nếu GRUB yêu cầu xác thực, dùng thông tin được cấp; không chỉnh cấu hình để bỏ khóa.

Trong console GRUB, không phải Bash:

~~~text
set
ls
ls (hd0,gpt2)/
ls (hd0,gpt2)/boot/grub/
~~~

Tên `(hd0,gpt2)` chỉ minh họa. GRUB không bảo đảm đánh số giống `/dev/vda` của Linux. Chỉ khi đã nhìn thấy thư mục GRUB đúng trong root của VM:

~~~text
set root=(hd0,gpt2)
set prefix=(hd0,gpt2)/boot/grub
insmod normal
normal
~~~

Nếu `/boot` là phân vùng riêng, đường dẫn trên phân vùng đó thường là `/grub`, không phải `/boot/grub`. Nếu module mất, filesystem không đọc được, hoặc lệnh bị chính sách chặn, dừng và dùng Live; không ép nạp mã không tin cậy.

Đây là thay đổi tạm trong bộ nhớ, không sửa bền vững. Sau khi vào được Ubuntu, kiểm tra bản cài rồi mới sửa đúng lớp lỗi. GNU giải thích cơ chế `prefix` và module `normal` trong [mục GRUB chỉ mở rescue shell](https://www.gnu.org/software/grub/manual/grub/grub.pdf#page=137).

## 12. Dọn phiên cứu hộ và xác nhận kết quả

Nếu đang ở chroot, thoát trước. Trong Live:

~~~bash
cd /
sudo sync
sudo umount -R /mnt
findmnt -R /mnt
~~~

Không dùng `umount -l` hoặc force để che lỗi “target is busy”. Đóng terminal hoặc trình quản lý tệp đang giữ thư mục bên dưới `/mnt`, xác định tiến trình giữ mount rồi thử lại. Chỉ reboot khi cây cứu hộ đã tháo sạch.

Tháo ISO khỏi ổ quang ảo theo thao tác của hypervisor, giữ nguyên đĩa ảo và trạng thái Secure Boot. Khởi động lại, đăng nhập bằng tài khoản được cấp, rồi kiểm tra:

~~~bash
cat /etc/os-release
findmnt /
findmnt /boot/efi
sudo efibootmgr -v
mokutil --sb-state
systemctl --failed
~~~

Tiêu chí nghiệm thu:

- Boot từ đĩa ảo, không phụ thuộc ISO và không cần sửa tay tại dấu nhắc.
- Root và ESP đúng UUID/PARTUUID đã ghi.
- BootCurrent tương ứng mục đã dự kiến, đường dẫn tới loader đúng ESP.
- Secure Boot vẫn bật theo cấu hình ban đầu, không xuất hiện cảnh báo chính sách bị hạ.
- Kernel/initramfs tải được; đăng nhập bình thường; các dịch vụ quan trọng được kiểm tra riêng.
- Thử thêm một lần khởi động bình thường sau khi BootNext đã được tiêu thụ, để xác nhận BootOrder lâu dài.
- Nếu máy đa hệ điều hành, kiểm tra hệ điều hành kia theo phương án được chủ máy cho phép.

Lưu log trước/sau và kết quả vào báo cáo. Việc lệnh kết thúc với mã 0 chưa bằng việc máy khởi động thành công.

## 13. Lỗi thường gặp và hướng xử lý

| Thông báo hoặc kết quả | Suy luận cần kiểm chứng | Hành động an toàn |
|---|---|---|
| `cannot find EFI directory` | ESP chưa mount, mount sai hoặc sai cây chroot | Xem fstab và findmnt, không tạo ESP mới |
| `EFI variables are not supported` | Live boot Legacy hoặc không truy cập được giao diện EFI | Kiểm tra `/sys/firmware/efi`, boot lại đúng mode |
| Không tìm thấy thiết bị GRUB | Thiếu bind /dev, sai root hoặc layout ngoài phạm vi | Kiểm tra mount và sơ đồ; không dùng force |
| Cài gói được nhưng tệp EFI không đổi | ESP có thể không được mount lúc cấu hình gói | Kiểm tra mount thực tế trước khi chạy lại |
| Mục UEFI tồn tại nhưng boot thất bại | PARTUUID/loader sai hoặc tệp bị từ chối | So sánh cả phân vùng, đường dẫn và thông báo chữ ký |
| Mất mục sau khi tắt VM | Trạng thái NVRAM không được lưu bền | Kiểm tra cấu hình firmware của VM |
| `No space left on device` | Có thể đầy ESP, root hoặc kho biến firmware | Xác định lớp đầy; không xóa thư mục EFI khác |
| `update-grub` không thấy kernel | Sai /boot, thiếu kernel hoặc lỗi gói | Kiểm tra /boot trước; không tạo entry giả |
| Boot vào initramfs sau menu | GRUB đã qua nhưng root chưa sẵn sàng | Chẩn đoán root/initramfs thay vì cài lặp GRUB |

Cần phân biệt `grub-install` triển khai bootloader, `update-grub` sinh menu và `efibootmgr` sửa firmware. Dùng đúng công cụ cho đúng lớp giúp giảm phạm vi thay đổi.

## 14. Những cách làm không thuộc quy trình này

- Không format ESP, không tạo lại bảng GPT và không ghi MBR trên máy UEFI chỉ để “thử sửa”.
- Không dùng `grub-install /dev/sda` kiểu BIOS cho sơ đồ lab UEFI.
- Không sao chép một tệp EFI ngẫu nhiên từ máy khác hoặc tải script cứu hộ rồi chạy với root.
- Không ghi đè `EFI/Microsoft`, `EFI/BOOT` hay thư mục bootloader khác.
- Không mặc định dùng `--removable`: đường dẫn fallback không tương đương một mục NVRAM và có thể ảnh hưởng loader khác.
- Không thay kho APT sang bản LTS khác khi mục tiêu là khôi phục boot.
- Không tắt Secure Boot, bỏ kiểm tra chữ ký gói hoặc dùng quyền cứu hộ để bỏ xác thực.

Khác biệt giữa cài BIOS và EFI, cùng cơ chế cài vào ESP, được trình bày trong [GNU GRUB: cài đặt](https://www.gnu.org/software/grub/manual/grub/grub.pdf#page=21). Những cơ chế fallback đặc biệt cần kế hoạch riêng, không phải lối thoát tự động khi chưa hiểu lỗi.

## 15. Bài thực hành và tự đối chiếu

### Đề bài

Bạn được giao cứu hộ một bản sao VM phòng lab, có quyền quản trị hợp lệ. VM dùng Ubuntu 24.04 LTS amd64, Secure Boot bật, một đĩa ảo, root ext4 và ESP FAT32, không mã hóa. Không có dữ liệu thật. Có bản sao khi VM tắt của cả đĩa và trạng thái UEFI.

Tình huống A: VM vào menu firmware. Trong Live, `EFI/ubuntu/shimx64.efi` và `grubx64.efi` vẫn tồn tại; mục Ubuntu đúng PARTUUID cũng còn nhưng đứng sau thiết bị khác.

Tình huống B độc lập: VM còn các tệp EFI có chữ ký và mục UEFI đúng, nhưng cấu hình chính `/boot/grub/grub.cfg` bị thiếu. Kernel và initramfs vẫn tồn tại.

Với mỗi tình huống:

1. Thu bằng chứng đủ để xác nhận layout, không dựa vào tên thiết bị mẫu.
2. Chọn thay đổi nhỏ nhất, nêu dữ liệu nào sẽ bị sửa.
3. Nêu cách thử và cách trở lại trước sửa.
4. Chỉ đánh dấu hoàn tất sau khi đăng nhập và thử boot bình thường không dùng ISO.
5. Báo rõ nếu chưa thực hiện được một bước; không ghi nhận kết quả giả.

Không cộng hai ca thành một sự cố và không xóa tệp hoặc mục firmware để tạo lại tình huống trên VM đang chạy tốt.

### Tự đối chiếu

- **Ca A:** ưu tiên thử mục Ubuntu hiện hữu qua BootNext; sau khi thành công mới điều chỉnh BootOrder được phép. Không có bằng chứng cần cài lại gói.
- **Ca B:** gắn đúng root và ESP, dựng chroot, chạy update-grub rồi kiểm tra cú pháp và tệp kernel. Không tạo thêm mục firmware khi mục đúng đã có.
- **Quay lui:** dùng bản sao VM bao gồm trạng thái firmware; riêng đổi BootOrder có thể khôi phục danh sách đã ghi nếu các mục gốc còn nguyên. Bản ghi efibootmgr không tự khôi phục NVRAM.
- **Nếu xuất hiện lỗi chữ ký:** dừng nhánh tương ứng, dùng bộ Ubuntu chính thức và giữ chính sách xác minh, không đổi tiêu chí thành “boot được bằng mọi cách”.

## Tóm tắt

Khôi phục boot an toàn theo trình tự: **xác nhận quyền → bảo toàn dữ liệu → boot Live đúng UEFI → nhận diện root/boot/ESP → xác định lớp hỏng → sửa tối thiểu bằng công cụ Ubuntu phù hợp → thử boot và xác nhận Secure Boot**. Chỉ cài lại GRUB khi bằng chứng yêu cầu; không nhầm menu GRUB với mục firmware và không đánh đổi cơ chế bảo vệ lấy một lần khởi động.

