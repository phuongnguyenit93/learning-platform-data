# Khôi phục initramfs khi kernel không tìm được phân vùng gốc

## 1. Mục tiêu và phạm vi

Bài học thuộc chương **Cứu hộ hệ thống** của module **OPERATING_SYSTEM_LINUX**. Môi trường tham chiếu là Ubuntu dùng GRUB và **initramfs-tools**, phù hợp cho việc quản trị, chẩn đoán máy trạm và máy chủ Linux.

Sau bài học, bạn cần phân biệt được ba câu hỏi:

1. Kernel đã thấy ổ đĩa và phân vùng chưa?
2. Thiết bị chứa hệ thống tệp gốc đã được giải mã, lắp ghép hoặc kích hoạt đầy đủ chưa?
3. Initramfs có đủ thành phần để tìm và mount đúng hệ thống tệp đó không?

**Không phải mọi lần rơi vào dấu nhắc (initramfs) đều do ảnh initramfs bị hỏng.** Tạo lại ảnh chỉ có ích khi nguyên nhân nằm ở ảnh hoặc cấu hình tạo ảnh. Nó không sửa được ổ đĩa bị tháo khỏi máy ảo, UUID sai hay hư hỏng hệ thống tệp.

> Phạm vi an toàn: phần thực hành là một tình huống minh họa trên **máy ảo dùng một lần**, đã có snapshot và không gắn ổ dữ liệu thật. Các lệnh dưới đây là tài liệu hướng dẫn, không phải biên bản đã thực thi hoặc kết quả kiểm thử thực tế. Không áp dụng nguyên xi đường dẫn thiết bị lên máy đang vận hành.

Bài không áp dụng trực tiếp cho hệ thống dùng dracut, ảnh UKI, root ZFS, RAID hay root qua mạng. Trước khi cứu hộ phải xác định công cụ và cách bố trí lưu trữ thực tế, thay vì suy từ tên bản phân phối.

## 2. Initramfs nằm ở đâu trong chuỗi khởi động?

Sơ đồ giản lược của hệ thống Ubuntu trong bài:

~~~text
Firmware
  -> GRUB nạp kernel và initrd.img tương ứng
     -> Kernel giải nén initramfs, chạy /init
        -> Nạp driver, tạo thiết bị, chuẩn bị các lớp lưu trữ
           -> Tìm thiết bị theo root=...
              -> Mount hệ thống tệp gốc
                 -> Chuyển sang hệ thống đã cài, chạy init/systemd
~~~

Initramfs là môi trường người dùng rất sớm, trước khi root thật trên đĩa sẵn sàng. Nó có thể mang driver dạng module, chương trình hỗ trợ và script chuẩn bị root. Ubuntu vẫn thường đặt tên tệp là **/boot/initrd.img-&lt;phiên-bản-kernel&gt;** dù nội dung dùng cơ chế initramfs. Tài liệu kernel phân biệt archive cpio của initramfs với ảnh hệ thống tệp kiểu initrd cũ. [Tài liệu Linux kernel về initramfs](https://docs.kernel.org/filesystems/ramfs-rootfs-initramfs.html).

Một bộ thành phần cần khớp nhau:

| Thành phần | Vai trò |
|---|---|
| /boot/vmlinuz-K | Kernel được chọn trong menu khởi động |
| /lib/modules/K | Module dành cho đúng kernel K |
| /boot/initrd.img-K | Môi trường khởi động sớm cho kernel K |
| Tham số root=... | Đích root được truyền cho lần khởi động |
| Cấu hình lưu trữ | Thông tin cần thiết để tạo thiết bị root |

K là **toàn bộ chuỗi phiên bản**, kể cả hậu tố như generic. Module của kernel khác không phải bản thay thế hợp lệ chỉ vì cùng nhánh 6.x.

Lỗi có thể xuất hiện ở các tầng khác nhau:

- GRUB báo không tìm thấy tệp kernel/initrd: chưa tới bước initramfs tìm root.
- Có BusyBox và dấu nhắc (initramfs): đã vào được một môi trường khởi động sớm, nhưng chưa hoàn tất chuyển sang root thật.
- Kernel panic với thông báo không mount được root: phải xem các dòng trước đó, không kết luận chỉ từ dòng cuối.
- Đã vào emergency mode của systemd: có thể root đã được mount, còn một mục khác trong fstab bị lỗi.

Vì vậy, luôn ghi lại **toàn bộ thông báo ngay trước khi dừng**, kernel đang được chọn và thay đổi gần nhất.

## 3. Đọc bằng chứng trước khi chọn cách sửa

### 3.1. UUID nào đang được nhắc tới?

Một hệ thống nhiều lớp có thể có chuỗi sau:

~~~text
Ổ đĩa -> phân vùng -> LUKS -> LVM -> logical volume -> hệ thống tệp gốc
~~~

UUID của container LUKS, PARTUUID của phân vùng và UUID của hệ thống tệp bên trong là các định danh khác nhau. Thiết bị chứa root có thể là logical volume, không phải phân vùng vật lý nhìn thấy đầu tiên.

Trong initramfs-tools, **root=UUID=...** dùng UUID của hệ thống tệp để chọn root. Không thay UUID của hệ thống tệp chỉ để làm nó trùng một thông báo lỗi. [Tham số root trong initramfs-tools](https://manpages.ubuntu.com/manpages/noble/man7/initramfs-tools.7.html).

Tên như /dev/sda2 hay /dev/vda2 có thể thay đổi theo bộ điều khiển và thứ tự phát hiện. UUID cũng có thể bị trùng nếu cùng gắn cả đĩa gốc lẫn bản clone. Luôn đối chiếu thêm kích thước, kiểu hệ thống tệp, cấu trúc phân vùng và nội dung nhận diện hệ điều hành. [Định danh thiết bị và lưu ý về UUID trong mount(8)](https://manpages.debian.org/bookworm/mount/mount.8.en.html).

### 3.2. Bảng định hướng

Bảng dưới là **suy luận chẩn đoán**, không phải quy tắc kết luận tự động từ một thông báo.

| Bằng chứng | Hướng điều tra trước | Vì sao chưa nên tạo lại ảnh ngay? |
|---|---|---|
| Không thấy cả ổ đĩa trong môi trường lỗi lẫn Live ISO | Ổ ảo có được gắn không, trạng thái hạ tầng lưu trữ, lỗi I/O | Chưa có thiết bị cho phần mềm sử dụng |
| Live ISO thấy đĩa, kernel lỗi không thấy | Driver bộ điều khiển, module trong ảnh, thay đổi phần cứng ảo | Cần chứng minh thiếu thành phần nào |
| Có phân vùng nhưng UUID mong đợi không xuất hiện | root=..., bản clone, phân vùng chọn nhầm, lớp mã hóa chưa mở | Ảnh mới vẫn không tìm được UUID sai |
| Có container LUKS nhưng chưa có thiết bị bên trong | Cơ chế mở khóa, cấu hình crypttab, công cụ trong initramfs | Container không phải hệ thống tệp ext4 để mount trực tiếp |
| Có physical volume nhưng chưa có logical volume root | Trạng thái LVM và thành phần hỗ trợ khởi động sớm | Cần đưa đúng logical volume ra trước |
| Thiết bị root tồn tại nhưng mount báo lỗi hệ thống tệp | Log kernel, loại hệ thống tệp, tính nhất quán metadata | Đóng gói lại ảnh không sửa metadata trên đĩa |
| Chỉ kernel mới lỗi, kernel cũ khởi động được | Sự khác biệt ảnh, module, cấu hình hoặc hồi quy kernel | Kernel cũ là đường cứu hộ và mốc so sánh |
| Tạo ảnh báo hết dung lượng hoặc hook thất bại | /boot, inode, /tmp, gói/cấu hình gây lỗi | Lệnh đã chạy không có nghĩa ảnh đã tạo thành công |

Nếu có lỗi đọc đĩa lặp lại hoặc nghi ngờ mất dữ liệu, dừng thao tác ghi và ưu tiên bảo toàn dữ liệu. Không dùng hàng loạt lệnh sửa chữa như một phép thử.

### 3.3. Thứ tự lựa chọn môi trường cứu hộ

1. Nếu có kernel cũ đã biết hoạt động tốt, thử chọn nó trong **Advanced options for Ubuntu** của GRUB. Giữ nguyên kernel đó trong suốt quá trình sửa.
2. Nếu không vào được hệ thống đã cài, dùng Ubuntu Live ISO cùng kiến trúc để quan sát và chroot.
3. Chỉ chuyển sang sửa có ghi sau khi xác định đúng hệ thống cần sửa và đã có đường quay lui.

Khi khởi động bằng kernel cũ, uname -r là kernel cũ. Khi dùng Live ISO, uname -r là kernel của ISO. Ngay cả bên trong chroot, lệnh này **vẫn trả về kernel đang chạy của Live ISO**, vì chroot không khởi động một kernel mới.

## 4. Một tình huống thực hành trên máy ảo dùng một lần

### 4.1. Dữ kiện giả định

Chỉ dùng **một VM thực hành**, không có ổ host được truyền thẳng vào VM, không có thư mục dữ liệu thật cần bảo vệ. Chụp snapshot khi VM đã tắt, trước khi thực hành.

| Thuộc tính | Dữ kiện của tình huống |
|---|---|
| Hệ điều hành đã cài | Ubuntu 24.04 LTS amd64, GRUB, initramfs-tools |
| Đĩa hệ thống | Một đĩa ảo dùng VirtIO Block, xuất hiện là /dev/vda trong Live ISO |
| /dev/vda1 | EFI System Partition; không sửa trong bài |
| /dev/vda2 | ext4, chứa / và cả thư mục /boot |
| Bố trí khác | Không LUKS, không LVM, không RAID, không /usr riêng |
| UUID ext4 giả định | a781018a-2bd8-4eb4-87f8-7380aa2062bb |
| Kernel cần khôi phục | 6.8.0-31-generic, đã có sẵn trong VM của tình huống |
| Thay đổi trước lỗi | Tạo ảnh với MODULES=list nhưng danh sách module cần thiết bị bỏ trống |
| Biểu hiện giả định | Đợi root rồi rơi vào (initramfs); không thấy vda trong /proc/partitions |
| Đường cứu hộ | Ubuntu Live ISO cùng kiến trúc thấy được /dev/vda2 |

Phiên bản kernel và UUID trên là **dữ kiện minh họa**, không phải phiên bản mới nhất hay giá trị để sao chép sang máy khác. Không cần cố ý làm hỏng một VM đang hoạt động để đọc bài này.

Giả thuyết cần kiểm chứng: ảnh của kernel đích thiếu driver cần cho đĩa VirtIO và có thể thiếu hỗ trợ ext4. Giữ nguyên cấu hình bộ điều khiển của VM để không thay đổi nhiều biến cùng lúc.

### 4.2. Thu thập dấu vết tại dấu nhắc initramfs

Các lệnh sau chạy trong shell khởi động sớm của **VM lỗi**, không phải terminal Live ISO:

~~~sh
cat /proc/cmdline
uname -r
cat /proc/partitions
blkid
dmesg | tail -n 80
~~~

Ghi lại:

- Chuỗi kernel lỗi.
- Giá trị root=... từ /proc/cmdline.
- Có ổ đĩa và phân vùng nào.
- Các dòng lỗi liên quan lưu trữ hoặc nạp module.

BusyBox có tập công cụ hạn chế. Nếu thiếu một lệnh, dùng phần thông tin còn lại rồi kiểm tra tiếp từ Live ISO; không giả định lsblk, APT hoặc systemctl luôn có ở đây.

Trong dữ kiện minh họa, root=UUID=... đúng UUID dự kiến nhưng không có vda. Điều này **gợi ý thiếu đường truy cập thiết bị**, chưa chứng minh rằng UUID đã sai. Không sửa fstab theo phỏng đoán này.

### 4.3. Nhận diện root từ Live ISO

Khởi động ISO vào phiên dùng thử, không chạy trình cài đặt. Đóng trình quản lý tệp để tránh tự mount phân vùng đang kiểm tra.

Các lệnh dưới đây chạy trong terminal **Live ISO của VM**:

~~~bash
lsblk -o NAME,SIZE,TYPE,FSTYPE,UUID,MOUNTPOINTS
sudo blkid
findmnt
~~~

Chỉ tiếp tục nếu kết quả khớp bố trí của tình huống. Nếu có mount tự động của /dev/vda2, unmount đúng điểm mount đó trước; không mount chồng lên rồi bỏ qua cảnh báo.

Để kiểm tra ban đầu với ext4 mà không phát lại journal:

~~~bash
sudo mkdir -p /mnt
sudo mount -t ext4 -o ro,noload /dev/vda2 /mnt
cat /mnt/etc/os-release
cat /mnt/etc/fstab
ls -lh /mnt/boot/vmlinuz-* /mnt/boot/initrd.img-*
ls /mnt/lib/modules
findmnt -T /mnt/boot
~~~

**ro,noload** là lựa chọn kiểm tra dành cho ext4 trong ca này, không phải tùy chọn chung cho mọi hệ thống tệp. Mount chỉ với ro vẫn có thể phát lại journal trên ext4; noload ngăn hành vi đó, nhưng dữ liệu nhìn thấy có thể chưa phản ánh các giao dịch chưa được áp dụng. Không dùng nó làm cách chữa lỗi hệ thống tệp. [Tùy chọn mount và hệ thống tệp](https://manpages.debian.org/bookworm/mount/mount.8.en.html).

Phải xác nhận đủ các điểm sau:

- os-release là Ubuntu đã cài trong VM, không phải một phân vùng dữ liệu.
- Dòng / trong fstab phù hợp UUID ext4 đã đọc bằng blkid.
- Có vmlinuz-6.8.0-31-generic và thư mục module tương ứng.
- /boot thuộc chính /dev/vda2; không có mục /boot riêng trong fstab.
- Không có lỗi I/O hay dấu hiệu hệ thống tệp hỏng khiến việc ghi trở nên không phù hợp.

Đối với máy có **/boot riêng**, phải mount đúng phân vùng đó vào /mnt/boot trước khi thao tác ảnh. Nếu bỏ sót, bạn có thể ghi vào thư mục /boot nằm dưới root, trong khi GRUB vẫn đọc ảnh cũ trên phân vùng khác. /boot/efi không đồng nghĩa với /boot.

Nếu có /usr riêng hoặc bố trí khác dữ kiện, dừng quy trình mẫu và lập lại sơ đồ mount phù hợp. Không dùng mount -a một cách mù quáng để lấp chỗ thiếu.

### 4.4. Chuẩn bị chroot để sửa hệ thống đã cài

Chỉ làm phần này sau khi đã có snapshot, xác minh đúng root và không có dấu hiệu hỏng hệ thống tệp. Trong Live ISO:

~~~bash
sudo umount /mnt
sudo mount -t ext4 /dev/vda2 /mnt

sudo mount --rbind /dev /mnt/dev
sudo mount --make-rslave /mnt/dev
sudo mount --rbind /proc /mnt/proc
sudo mount --make-rslave /mnt/proc
sudo mount --rbind /sys /mnt/sys
sudo mount --make-rslave /mnt/sys
sudo mount --rbind /run /mnt/run
sudo mount --make-rslave /mnt/run

findmnt -R /mnt
sudo chroot /mnt /bin/bash
~~~

Chạy từng lệnh và **dừng nếu có lỗi**, không dán tiếp toàn bộ phần còn lại. --rbind đưa cả các mount con cần thiết vào cây cứu hộ; --make-rslave hạn chế việc unmount trong cây này lan ngược về môi trường Live. [Bind mount và propagation trong mount(8)](https://manpages.debian.org/bookworm/mount/mount.8.en.html).

Từ đây, các đường dẫn /etc và /boot là của **Ubuntu đã cài trong VM**. Tuy vậy, chroot không phải VM thứ hai hay ranh giới cách ly an toàn: /dev đang cho phép truy cập thiết bị thật mà VM nhìn thấy.

Ca này chỉ sửa ảnh và cấu hình GRUB trên /dev/vda2, không cài lại bootloader và không ghi EFI System Partition. Không mount hoặc sửa ESP chỉ vì thấy máy dùng UEFI. Với hệ thống có hook/kiểu khởi động đòi hỏi ESP hoặc cách lưu ảnh khác, phải kiểm tra quy trình riêng trước.

### 4.5. Kiểm tra thành phần của kernel đích

Trong shell **chroot**:

~~~bash
K='6.8.0-31-generic'

cat /etc/os-release
ls -lh "/boot/vmlinuz-$K" "/boot/initrd.img-$K"
ls "/lib/modules/$K"
df -h /boot /tmp
df -i /boot /tmp
dpkg --audit

modinfo -k "$K" virtio_pci
modinfo -k "$K" virtio_blk
modinfo -k "$K" ext4
~~~

Không thay K bằng kết quả uname -r từ Live ISO. Tùy chọn -k của modinfo cho phép xem module của một kernel không phải kernel đang chạy. [Ubuntu modinfo(8)](https://manpages.ubuntu.com/manpages/noble/man8/modinfo.8.html).

Trong ca minh họa, ba module có trên đĩa của kernel đích, dung lượng và inode còn đủ, dpkg không báo cấu hình gói dở dang. Nếu kết quả khác:

- Thiếu cả vmlinuz hoặc /lib/modules/K: phải xử lý bộ gói kernel tương ứng trước.
- modinfo không tìm thấy module: kiểm tra kernel, gói cung cấp module và cấu hình built-in, không chép module từ kernel khác.
- Hết chỗ: chưa tạo lại ảnh; giữ kernel cứu hộ hoạt động và giải quyết dung lượng theo chính sách quản lý gói.
- Có lỗi dpkg hoặc hook: đọc và giải quyết lỗi cụ thể trước khi tiếp tục.

Một driver được **biên dịch trực tiếp vào kernel** không cần xuất hiện dưới dạng tệp .ko trong initramfs. Đối chiếu /boot/config-K và /lib/modules/K/modules.builtin trước khi kết luận mọi tệp .ko vắng mặt đều là lỗi.

Đọc nội dung ảnh hiện tại mà không bung đè lên root:

~~~bash
lsinitramfs "/boot/initrd.img-$K" > /tmp/initramfs-before.txt
grep -E '/(virtio_pci|virtio_blk|ext4)\.ko(\.(zst|xz|gz))?$' /tmp/initramfs-before.txt
~~~

Kiểm tra lệnh lsinitramfs thành công trước khi đọc kết quả grep. Không có kết quả grep chỉ nói rằng các đường dẫn phù hợp mẫu không xuất hiện; phải kết hợp với thông tin built-in và dữ kiện phần cứng. lsinitramfs là công cụ liệt kê nội dung ảnh, không phải phép thử khả năng boot. [lsinitramfs(8)](https://manpages.debian.org/bookworm/initramfs-tools-core/lsinitramfs.8.en.html).

### 4.6. Sửa cấu hình tạo ảnh, rồi mới tạo lại

Sao lưu cấu hình và ảnh lỗi để so sánh. Các tên sao lưu dưới đây phải chưa tồn tại:

~~~bash
cp -a /etc/initramfs-tools /root/initramfs-tools.before-rescue
cp -a "/boot/initrd.img-$K" "/root/initrd.img-$K.before-rescue"

grep -n '^[[:space:]]*MODULES=' /etc/initramfs-tools/initramfs.conf
grep -R -n '^[[:space:]]*MODULES=' /etc/initramfs-tools/conf.d
cat /etc/initramfs-tools/modules
~~~

Không có kết quả grep trong conf.d có thể chỉ là không có cấu hình ghi đè. Đọc và xác định cấu hình nào đang quyết định MODULES; không xem một dòng đơn lẻ là toàn bộ cấu hình hiệu lực.

Trong ca này:

1. Bỏ cấu hình giới hạn MODULES=list không phù hợp.
2. Dùng MODULES=most cho VM thực hành.
3. Ghi rõ các module cần nạp sớm trong /etc/initramfs-tools/modules.

Có thể dùng trình soạn thảo để tạo snippet /etc/initramfs-tools/conf.d/zz-rescue-modules với nội dung:

~~~sh
MODULES=most
~~~

Sau đó thêm, mỗi tên một dòng, vào **danh sách hiện có** trong /etc/initramfs-tools/modules, không xóa các dòng khác:

~~~text
virtio_pci
virtio_blk
ext4
~~~

Không thêm lặp nếu các dòng đã tồn tại. Kiểm tra không còn snippet đọc sau ghi đè lại giá trị. MODULES=most là lựa chọn rộng hơn; MODULES=dep suy đoán nhu cầu từ môi trường máy đang chạy, còn MODULES=list giới hạn theo danh sách. Các snippet conf.d được đọc sau tệp cấu hình chính. [Ubuntu initramfs.conf(5)](https://manpages.ubuntu.com/manpages/noble/man5/initramfs.conf.5.html).

Đây là lựa chọn theo **VirtIO Block của ca thực hành**, không phải bộ module bắt buộc cho mọi máy Ubuntu. Máy NVMe, SATA hay VirtIO SCSI cần được nhận diện theo phần cứng tương ứng.

Tạo lại đúng ảnh đang có:

~~~bash
update-initramfs -u -k "$K"
~~~

Đợi lệnh kết thúc và kiểm tra mã thoát, cùng toàn bộ lỗi/cảnh báo. Nếu hook thất bại hoặc ghi ảnh không hoàn tất, **không reboot để thử vận may**.

Phân biệt các chế độ:

| Chế độ | Mục đích |
|---|---|
| -u -k K | Cập nhật ảnh đã tồn tại của K |
| -c -k K | Tạo ảnh khi ảnh của K chưa tồn tại, bộ kernel/module phải đầy đủ |
| -d -k K | Xóa ảnh; không phải lệnh sửa chữa |
| -u -k all | Cập nhật các ảnh đã có; không nên là bước đầu khi cần giữ một ảnh cứu hộ |

Việc chỉ định K tránh sửa nhầm kernel mới nhất theo mặc định. [update-initramfs(8) của dự án Debian](https://manpages.debian.org/bookworm/initramfs-tools/update-initramfs.8.en.html).

### 4.7. Xác minh trước khi rời cứu hộ

Trong chroot, sau khi tạo ảnh thành công:

~~~bash
ls -lh "/boot/initrd.img-$K"
lsinitramfs "/boot/initrd.img-$K" > /tmp/initramfs-after.txt
grep -E '/(virtio_pci|virtio_blk|ext4)\.ko(\.(zst|xz|gz))?$' /tmp/initramfs-after.txt
~~~

Đối chiếu danh sách trước/sau. Ở ca này, cần thấy các module rời phù hợp với kernel đích và các phụ thuộc của chúng. Kích thước khác trước chỉ là dấu hiệu phụ, không phải tiêu chí thành công.

Nếu giữ nguyên tên ảnh và menu đang trỏ đúng, tạo lại initramfs không nhất thiết đòi hỏi thay đổi menu. Trong tình huống thực hành này, có thể tái sinh và kiểm tra menu:

~~~bash
update-grub
grep -n -E '^[[:space:]]*(linux|initrd)[[:space:]]' /boot/grub/grub.cfg
~~~

Phải kiểm tra stanza của **đúng kernel K** có kernel, initrd và root phù hợp. update-grub sinh lại /boot/grub/grub.cfg; nó không phải thao tác cài lại GRUB vào đĩa hoặc firmware. [update-grub(8)](https://manpages.debian.org/bookworm/grub2-common/update-grub.8.en.html).

Không sửa tay grub.cfg như cách lưu cấu hình lâu dài. Nếu root=... sai do tham số cấu hình tùy chỉnh, sửa nguồn cấu hình phù hợp rồi tái sinh menu; không để giá trị sai tiếp tục được sinh lại. [GNU GRUB: cách tạo cấu hình](https://www.gnu.org/software/grub/manual/grub/grub.pdf#page=31).

Rời chroot và tháo các mount từ Live ISO:

~~~bash
exit
cd /
sync
findmnt -R /mnt
sudo umount -R /mnt
~~~

Nếu báo busy, tìm shell hoặc tiến trình đang dùng điểm mount, đóng chúng rồi thử lại. Không dùng tùy chọn force hoặc lazy để che một cây mount chưa hiểu rõ. Chỉ khởi động lại VM sau khi tháo mount thành công; ngắt ISO hoặc chọn boot từ đĩa hệ thống của VM.

### 4.8. Tiêu chí sau khi boot lại

Chọn đúng kernel đã khôi phục, rồi kiểm tra trong **Ubuntu đã cài**:

~~~bash
uname -r
cat /proc/cmdline
findmnt -T /
lsblk -o NAME,TYPE,FSTYPE,UUID,MOUNTPOINTS
sudo journalctl -b -k --no-pager
~~~

Chỉ xem ca cứu hộ đạt khi:

- uname -r đúng K đã sửa, không phải vô tình boot kernel cũ.
- Root đang nằm trên hệ thống tệp và UUID dự kiến.
- Không còn lỗi chờ root hay lỗi I/O liên quan trong lần boot này.
- Có thể khởi động thêm một lần mà không cần sửa tham số tạm thời.
- Kernel/ảnh dự phòng vẫn còn để quay lui.

Các kết quả trên là **tiêu chí cần quan sát**, không phải kết quả đã đo sẵn. Nếu vẫn lỗi, quay lại snapshot hoặc đường cứu hộ và so sánh bằng chứng mới; không đồng thời đổi UUID, driver và bộ điều khiển.

## 5. Những nhánh không được xử lý bằng “tạo lại ảnh cho chắc”

### UUID hoặc tham số root sai

So sánh root=... của lần lỗi với blkid của root đã xác minh. Kiểm tra thêm fstab và nguồn cấu hình GRUB. Sửa đúng nguồn tham chiếu bị sai, không tạo hệ thống tệp mới và không thay UUID tùy tiện. Đặc biệt không đánh đồng UUID của ESP với UUID root.

### Hệ thống tệp ext4 bị lỗi

Nếu root tồn tại nhưng mount báo lỗi metadata, đây là nhánh chẩn đoán hệ thống tệp. Bảo toàn dữ liệu trước; chỉ kiểm tra/sửa bằng công cụ đúng loại khi hệ thống tệp đã unmount. Không chạy lệnh sửa tự động hàng loạt trên một root đang được mount.

e2fsck là công cụ cho ext2/ext3/ext4, không phải cho XFS, LUKS hay LVM physical volume. Tài liệu cảnh báo kết quả kiểm tra trên hệ thống tệp đang mount không hợp lệ ngay cả trong trường hợp chỉ đọc được cho phép. [Ubuntu e2fsck(8)](https://manpages.ubuntu.com/manpages/noble/man8/e2fsck.8.html).

### Thiếu thành phần LUKS, LVM hoặc RAID

Phải xác định lớp nào chưa tạo được thiết bị tiếp theo. Chỉ khi root bên trong đã hiện ra mới có thể đối chiếu UUID hệ thống tệp và chọn điểm mount. Cấu hình, khóa, hook và gói hỗ trợ khởi động sớm cần phù hợp với cách cài đặt đó. Không áp dụng lệnh mount /dev/vda2 của ca ext4 trực tiếp lên container mã hóa.

### Thiếu module trên đĩa hoặc lỗi gói

Tạo lại initramfs không thể đóng gói một module không tồn tại. Kiểm tra bộ gói cho đúng K và nguồn gói Ubuntu tương ứng; việc dùng APT để sửa gói cần có mạng, nguồn tin cậy và chọn đúng gói, không dựa vào phiên bản của Live ISO. Snap không phải công cụ thay thế việc phục hồi bộ kernel/module này.

### Chỉ thất bại với kernel mới

Khôi phục initramfs là một giả thuyết, không loại trừ hồi quy kernel hay lỗi driver. Giữ kernel hoạt động, ghi lại phiên bản và cấu hình khác biệt. Không nâng cấp toàn bộ bản LTS trong lúc đang cố cô lập một lỗi khởi động.

## 6. Phòng ngừa và bản ghi cứu hộ

Sau khi hệ thống ổn định:

- Giữ một kernel và initramfs đã xác nhận hoạt động.
- Theo dõi dung lượng và inode của /boot trước khi cài/nâng cấp kernel.
- Đọc kết quả tạo initramfs sau giao dịch APT, không bỏ qua lỗi hook.
- Trước khi đổi bộ điều khiển đĩa ảo hoặc chuyển VM, kiểm tra driver có trong kernel/ảnh phù hợp.
- Lưu sơ đồ root, /boot, ESP và các lớp lưu trữ; không đưa khóa giải mã hay dữ liệu bí mật vào báo cáo.
- Bảo vệ bản sao initramfs vì tùy cách cấu hình, ảnh có thể chứa dữ liệu nhạy cảm phục vụ khởi động.

Một bản ghi ngắn nên chứa: triệu chứng ban đầu, kernel lỗi, root=..., thiết bị/UUID đã xác minh, nguyên nhân có bằng chứng, cấu hình đã đổi, ảnh đã tạo lại và kết quả boot xác nhận.

**Nguyên tắc cốt lõi:** tìm đúng root, hiểu đúng lớp đang thiếu, sửa đúng cấu hình, tạo ảnh cho đúng kernel, rồi xác nhận bằng một lần khởi động thật. Lệnh update-initramfs thành công mới chỉ hoàn thành bước tạo ảnh.

