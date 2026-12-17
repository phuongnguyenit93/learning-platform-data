# Khôi phục toàn bộ máy từ bản sao và kiểm tra tính toàn vẹn dữ liệu

## Mục tiêu và phạm vi

Trong chương **Cứu hộ hệ thống**, khôi phục toàn bộ máy không chỉ là chép lại dữ liệu. Người quản trị phải đưa hệ điều hành, cấu trúc lưu trữ, cấu hình và dịch vụ về một trạng thái đã biết, rồi chứng minh trạng thái đó sử dụng được.

Sau bài này, bạn có thể:

- Chọn đúng loại bản sao cho việc khôi phục cả máy.
- Xác định nguồn sao lưu, ổ đích và điểm khôi phục trước khi ghi dữ liệu.
- Phân biệt kiểm tra bản sao, filesystem, nội dung và nghiệm thu dịch vụ.
- Thực hiện một lần khôi phục có kiểm soát trong máy ảo Ubuntu và ghi lại bằng chứng.

> **Giới hạn thực hành:** chỉ dùng máy ảo dùng một lần và đĩa ảo được phép xóa. Không chuyển tiếp ổ vật lý, USB thật hoặc phân vùng máy chủ vào máy ảo. Khôi phục toàn đĩa sẽ ghi đè bảng phân vùng và dữ liệu trên ổ đích. Các lệnh trong bài dành cho phòng lab, không chạy trên máy đang làm việc.

## 1. “Toàn bộ máy” bao gồm những gì?

Một máy Linux có nhiều lớp trạng thái:

| Lớp | Những gì cần có hoặc cần dựng lại |
|---|---|
| Nền tảng | Kiến trúc CPU, RAM, BIOS/UEFI, bộ điều khiển đĩa |
| Khởi động | Bảng phân vùng, mã khởi động, GRUB; phân vùng EFI nếu dùng UEFI |
| Lưu trữ | Filesystem, UUID, LVM/RAID nếu có, cấu hình gắn kết |
| Hệ điều hành | Kernel, initramfs, gói đã cài, cấu hình trong /etc |
| Dữ liệu và quyền | Nội dung tệp, UID/GID, mode, ACL, xattr, liên kết |
| Ứng dụng | Cấu hình, dữ liệu nhất quán, thông tin xác thực và phụ thuộc |
| Trạng thái bên ngoài | DNS, lưu trữ ngoài, cấu hình hypervisor |

Ảnh đĩa không tự sao lưu cấu hình hypervisor hay biến khởi động trong UEFI NVRAM. Nó cũng không chứa dữ liệu nằm trên máy chủ cơ sở dữ liệu khác. Cần lập danh mục tài sản trước khi tuyên bố có khả năng khôi phục toàn máy.

### Chọn đúng dạng bản sao

| Dạng bản sao | Khả năng sử dụng khi cứu hộ | Phần cần bổ sung |
|---|---|---|
| Ảnh toàn đĩa | Đưa lại bố cục đĩa và nội dung các phân vùng đã chụp | Nền tảng tương thích, kiểm tra boot và ứng dụng |
| Bản sao mức tệp | Khôi phục các tệp đã chọn | Dựng phân vùng, filesystem, bootloader; giữ metadata |
| Bản xuất cơ sở dữ liệu | Khôi phục dữ liệu logic ứng dụng | Hệ điều hành, phiên bản phần mềm, cấu hình |
| Snapshot | Quay lại trạng thái tại một thời điểm | Bản sao độc lập nếu snapshot còn phụ thuộc kho đĩa gốc |

Không coi một thư mục /home đã sao chép là bản sao toàn máy. Cũng không coi snapshot còn nằm trên thiết bị hỏng là đường lui chắc chắn.

Bài dùng **ảnh toàn đĩa Clonezilla** cho VM có bố cục đơn giản. Clonezilla làm việc ngoại tuyến; không dùng nó để chụp filesystem đang được hệ điều hành gốc sử dụng. Đích lab có cùng dung lượng và kích thước sector với nguồn, tránh bài toán thu nhỏ hay mở rộng phân vùng. Xem [giới hạn chính thức của Clonezilla](https://clonezilla.org/?pubDate=20251129).

## 2. Đặt tiêu chí thành công trước khi khôi phục

### 2.1. Điểm và thời gian khôi phục

- **RPO** là mức mất dữ liệu tối đa chấp nhận được, thường biểu diễn bằng thời gian. Cần biết dữ liệu trong bản sao dừng ở thời điểm nào.
- **RTO** là thời gian gián đoạn tối đa chấp nhận được. Kiểm tra bản sao, khôi phục, kiểm thử và chuyển dịch vụ đều thuộc thời gian xử lý, không chỉ thời gian ghi ảnh.

Ghi thời điểm bắt đầu và kết thúc từng giai đoạn. Một lần diễn tập đo được thời gian thực tế có giá trị hơn việc ước lượng chỉ từ dung lượng đĩa.

Với bản sao gia tăng hoặc bản sao cơ sở dữ liệu theo chuỗi, phải có đủ thành phần và đúng thứ tự. Thiếu một mắt xích có thể làm điểm khôi phục mong muốn không đạt được.

### 2.2. Bốn lớp kiểm tra độc lập

| Lớp | Câu hỏi cần trả lời | Điều chưa được chứng minh |
|---|---|---|
| Bản sao | Các tệp ảnh có khớp manifest tin cậy và đọc được không? | Máy có boot được không |
| Filesystem | Cấu trúc ext4 có lỗi chưa sửa không? | Nội dung nghiệp vụ có đúng không |
| Tệp và metadata | Đủ tệp, nội dung đúng, quyền và liên kết còn đúng không? | Ứng dụng có phục vụ đúng không |
| Hệ thống và ứng dụng | Boot, đăng nhập, dịch vụ, phép thử nghiệp vụ có đạt không? | Dữ liệu mới hơn thời điểm sao lưu đã tồn tại |

**Hash đúng không có nghĩa dữ liệu ban đầu đúng.** Hash chỉ so sánh các byte với giá trị tham chiếu. Nếu tạo manifest sau khi dữ liệu đã hỏng, bạn sẽ xác nhận lại chính dữ liệu hỏng đó.

Manifest nằm cạnh ảnh cũng có thể bị sửa cùng ảnh. Muốn chống sửa đổi có chủ ý, cần neo giá trị hash ở nơi độc lập đáng tin cậy hoặc dùng chữ ký số với khóa xác minh đã được tin cậy từ trước.

## 3. Runbook an toàn trước khi ghi đĩa

Trước thao tác phá hủy, xác nhận đủ:

1. **Quyền thực hiện:** VM nào được phép xóa và ai đã cho phép.
2. **Nguồn:** tên bộ sao lưu, thời điểm tạo, phạm vi, kết quả kiểm tra, khóa giải mã nếu cần.
3. **Đích:** tên VM, serial đĩa ảo, dung lượng tính bằng byte, sector và vai trò từng ổ.
4. **Cách ly:** tháo NIC hoặc ngắt liên kết từ hypervisor. Không chỉ dựa vào firewall bên trong máy sắp phục hồi.
5. **Đường lui:** giữ bản sao gốc không sửa đổi và ổ nguồn ngoại tuyến; dùng bản sao làm việc trong diễn tập.
6. **Nghiệm thu:** xác định trước dữ liệu, quyền, dịch vụ và phép thử cần đạt.
7. **Điều kiện dừng:** sai thiết bị, sai dung lượng, thiếu khóa, checksum lỗi, lỗi I/O hoặc không rõ phạm vi bản sao.

Tên /dev/sda hay /dev/vda có thể thay đổi giữa các lần boot. Không dùng tên đó làm bằng chứng duy nhất. Đối chiếu ít nhất serial, dung lượng và sơ đồ kết nối của hypervisor.

Bản phục hồi có thể mang hostname, IP tĩnh, khóa SSH, cron và thông tin xác thực giống máy nguồn. Bật mạng quá sớm có thể khiến nó gửi thư, chạy tác vụ hoặc ghi vào hệ thống thật. Chỉ cho kết nối sau quyết định chuyển dịch vụ riêng.

## 4. Tình huống thực hành duy nhất: phục hồi máy Ubuntu thử nghiệm

### 4.1. Thiết kế phòng lab

Đây là dữ kiện người vận hành chuẩn bị cho bài, không phải bố cục mặc định của mọi bộ cài Ubuntu:

| Thành phần | Cấu hình |
|---|---|
| VM nguồn | lab-linux-source, Ubuntu 24.04 LTS amd64, BIOS legacy |
| Đĩa nguồn | 32 GiB, 34.359.738.368 byte, sector logic 512 byte, serial LAB_SYSTEM |
| Bố cục nguồn | MBR, một phân vùng ext4 số 1 gắn tại /; không LVM, RAID hoặc mã hóa |
| Kho sao lưu | Đĩa ảo ext4 riêng, serial LAB_REPO, còn đủ chỗ cho ảnh và baseline |
| VM đích | lab-linux-restore, cùng firmware và bộ điều khiển, chỉ dùng diễn tập |
| Đĩa đích | Đĩa ảo mới được phép xóa, cùng số byte/sector với nguồn, serial LAB_RESTORE |
| Kho làm việc | Bản sao độc lập của kho sao lưu, serial LAB_REPO_WORK |
| Media cứu hộ | Clonezilla Live và Ubuntu Live có sẵn công cụ cần dùng |
| Mạng | Ngắt NIC trước khi chụp ảnh và giữ ngắt suốt khôi phục, nghiệm thu |

Máy nguồn có tài khoản thực hành UID/GID 1000:1000. Ubuntu Live cần có e2fsck, sha256sum, find, sort, xargs, cmp, getfacl và getfattr; hai công cụ cuối thuộc gói acl và attr. Chuẩn bị media hoặc công cụ trước giai đoạn cách ly.

Bài dùng BIOS/MBR để tập trung vào quy trình và kiểm chứng. Không áp nguyên đường dẫn phân vùng này sang UEFI, LUKS, LVM hay RAID.

~~~text
Chuẩn bị dữ liệu và dịch vụ trên VM nguồn
    ↓ tắt sạch, không boot lại hệ điều hành nguồn
Tạo baseline ngoại tuyến → tạo ảnh toàn đĩa → niêm phong manifest
    ↓ giữ kho gốc và đĩa nguồn ngoại tuyến
Kiểm tra bản sao làm việc → restoredisk vào đĩa ảo mới
    ↓ chưa boot hệ điều hành đã phục hồi
Kiểm tra ext4 + tệp + metadata ngoại tuyến
    ↓ tháo kho sao lưu, vẫn ngắt NIC
Boot Ubuntu đã phục hồi → kiểm tra dịch vụ tại localhost
~~~

### 4.2. Chuẩn bị dữ liệu kiểm chứng trên VM nguồn

Chỉ chạy phần này trong **Ubuntu đã cài của VM nguồn dùng một lần**, trước khi tắt máy và sao lưu. Đây là giai đoạn chuẩn bị có thể dùng mạng để cài gói:

~~~bash
sudo apt update
sudo apt install acl attr nginx curl

sudo install -d -m 0755 /srv/rescue-lab
printf 'backup=lab-linux-01\nrecord=0001\n' |
  sudo tee /srv/rescue-lab/record.txt >/dev/null

sudo chown 1000:1000 /srv/rescue-lab/record.txt
sudo chmod 0640 /srv/rescue-lab/record.txt
sudo ln /srv/rescue-lab/record.txt /srv/rescue-lab/record.hard
sudo ln -s record.txt /srv/rescue-lab/latest

sudo setfacl -m u:65534:r-- /srv/rescue-lab/record.txt
sudo setfattr -n user.restore_tag -v lab-linux-01 \
  /srv/rescue-lab/record.txt

printf 'rescue-lab=lab-linux-01\n' |
  sudo tee /var/www/html/index.html >/dev/null
sudo systemctl enable --now nginx

systemctl is-active nginx
curl --fail --silent http://127.0.0.1/
~~~

Kỳ vọng: dịch vụ báo active, HTTP trả rescue-lab=lab-linux-01. Thư mục thực hành phải mới; nếu liên kết đã tồn tại từ lần trước, dừng và dùng VM sạch thay vì bỏ qua lỗi.

Tệp mẫu cho phép kiểm tra nội dung, UID/GID, mode, hard link, symbolic link, ACL và xattr. Đọc metadata bằng [getfacl](https://manpages.ubuntu.com/manpages/jammy/man1/getfacl.1.html) và [getfattr](https://manpages.ubuntu.com/manpages/jammy/man1/getfattr.1.html); hash nội dung không thay thế các phép kiểm tra đó.

Ghi nhận kết quả rồi tắt Ubuntu sạch:

~~~bash
sudo systemctl poweroff
~~~

Ngắt NIC tại hypervisor. Từ đây đến khi tạo xong ảnh, **không khởi động lại Ubuntu trên đĩa nguồn**. Boot media cứu hộ không đồng nghĩa boot hệ điều hành nguồn.

### 4.3. Nhận diện thiết bị trong Ubuntu Live

Boot Ubuntu Live trên VM nguồn; đĩa nguồn và kho là hai đĩa ảo duy nhất được gắn. Không mở chúng bằng trình quản lý tệp để tránh tự động mount.

Đường dẫn by-id trong bài chỉ có khi hypervisor cung cấp đúng serial qua thiết bị virtio. Nếu lab không có chúng, dừng để thiết lập lại nhận diện; không thay tùy tiện bằng /dev/sda.

~~~bash
sudo -i

lsblk -b -e 7 -o NAME,PATH,TYPE,SIZE,LOG-SEC,MODEL,SERIAL,FSTYPE,MOUNTPOINTS
ls -l /dev/disk/by-id/
~~~

Đối chiếu bảng cấu hình lab. Kiểm tra mọi mountpoint và trạng thái swap; nếu phân vùng nguồn đang được dùng thì dừng, bỏ sử dụng nó rồi mới tiếp tục. lsblk có thể hiển thị nhiều mountpoint cho một thiết bị; xem [tài liệu Ubuntu về lsblk](https://manpages.ubuntu.com/manpages/noble/man8/lsblk.8.html).

Các đoạn sau chạy bằng Bash trong root shell của **Ubuntu Live**. Tùy chọn set -euo pipefail giúp dừng khi một lệnh hoặc thành phần pipeline lỗi; nếu shell dừng, đọc lỗi và xử lý nguyên nhân, không chạy tiếp các bước sau.

### 4.4. Tạo baseline ngoại tuyến trước khi chụp ảnh

Baseline là dữ liệu đối chiếu đã lập khi nguồn ổn định. Nó nằm trên kho riêng, không nằm trong cây thư mục nguồn.

Chỉ tiếp tục khi phân vùng nguồn chưa mount và đã tắt sạch:

~~~bash
set -euo pipefail

SRC=/dev/disk/by-id/virtio-LAB_SYSTEM-part1
REPO=/dev/disk/by-id/virtio-LAB_REPO-part1

test -b "$SRC"
test -b "$REPO"
e2fsck -fn "$SRC"

mkdir -p /mnt/source /mnt/repo
mount -t ext4 -o ro,noload "$SRC" /mnt/source
mount -t ext4 "$REPO" /mnt/repo
mkdir -p /mnt/repo/baseline /mnt/repo/images

cd /mnt/source
find . -xdev -type f -print0 |
  LC_ALL=C sort -z > /mnt/repo/baseline/root.files0

xargs -0 -r sha256sum -- \
  < /mnt/repo/baseline/root.files0 \
  > /mnt/repo/baseline/root.sha256

find . -xdev -type l -printf '%p -> %l\0' |
  LC_ALL=C sort -z > /mnt/repo/baseline/root.links0

stat -c '%a %u %g %h %s %n' \
  srv/rescue-lab/record.txt srv/rescue-lab/record.hard \
  > /mnt/repo/baseline/probe.stat

getfacl -n srv/rescue-lab/record.txt \
  > /mnt/repo/baseline/probe.acl
getfattr -d -m- -e hex srv/rescue-lab/record.txt \
  > /mnt/repo/baseline/probe.xattr

lsblk -b -o NAME,TYPE,SIZE,LOG-SEC,SERIAL,FSTYPE,UUID \
  > /mnt/repo/baseline/storage.txt
sfdisk --dump /dev/disk/by-id/virtio-LAB_SYSTEM \
  > /mnt/repo/baseline/partition-table.txt

cd /
umount /mnt/source
sync
umount /mnt/repo
~~~

Giải thích:

- e2fsck -f -n kiểm tra ext4 mà không chấp thuận sửa. Lab chỉ đi tiếp khi mã thoát là 0; nếu khác 0, điều tra trước, không thêm -y để ép sửa. Không kiểm tra filesystem đang mount. Xem [e2fsck của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/e2fsck.8.html).
- Với ext4, chỉ mount ro vẫn có thể ghi do phát lại journal. ro,noload ngăn việc đó. Nếu nguồn chưa tắt sạch, không bỏ journal để giả vờ dữ liệu nhất quán. Xem [tài liệu kernel về ext4](https://www.kernel.org/doc/html/latest/admin-guide/ext4.html).
- Danh sách tệp dùng dấu NUL để không nhầm tên có khoảng trắng hoặc xuống dòng; find không đi sang filesystem khác với -xdev. Xem [find của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man1/find.1.html).
- Danh sách regular file phát hiện tệp thừa; hash phát hiện tệp thiếu hoặc đổi nội dung. Danh sách symbolic link kiểm tra đích liên kết.
- Metadata được đối chiếu trên tệp mẫu, không phải kiểm toán ACL/xattr toàn máy. Hệ thống thật cần mở rộng inventory cho mọi vùng dữ liệu quan trọng.

Lab chỉ có một filesystem gốc. Nếu /home, /var hoặc /boot là filesystem riêng, phải có bản sao và baseline riêng; không cho rằng -xdev đã bao phủ chúng.

### 4.5. Tạo ảnh toàn đĩa và niêm phong bộ sao lưu

Boot Clonezilla Live, không boot Ubuntu nguồn. Dùng luồng:

~~~text
device-image → local_dev → phân vùng kho LAB_REPO → thư mục /images
→ Beginner → savedisk → tên lab-linux-01 → toàn đĩa LAB_SYSTEM
~~~

Chọn kiểm tra ảnh sau khi lưu. Không chọn ổ kho làm nguồn, không tự bật sửa filesystem vì baseline được lập trên nguồn sạch. Hoàn tất rồi tắt máy. Đối chiếu màn hình với [hướng dẫn lưu ảnh chính thức của Clonezilla](https://clonezilla.org/show-live-doc-content.php?topic=clonezilla-live%2Fdoc%2F01_Save_disk_image).

Sau khi lưu thành công, boot Ubuntu Live để tạo manifest của **các tệp ảnh**, chỉ mount kho; không mount ghi đĩa nguồn:

~~~bash
sudo -i
set -euo pipefail

mkdir -p /mnt/repo
mount -t ext4 /dev/disk/by-id/virtio-LAB_REPO-part1 /mnt/repo
cd /mnt/repo

test -d images/lab-linux-01
test -n "$(find images/lab-linux-01 -type f -print -quit)"

find images/lab-linux-01 -type f -print0 |
  LC_ALL=C sort -z |
  xargs -0 -r sha256sum -- > baseline/image.sha256

find baseline -maxdepth 1 -type f ! -name BASELINE.SHA256 -print0 |
  LC_ALL=C sort -z |
  xargs -0 -r sha256sum -- > baseline/BASELINE.SHA256

sha256sum baseline/BASELINE.SHA256
cd /
sync
umount /mnt/repo
~~~

Ghi **hash cuối cùng** ở nơi độc lập với kho đĩa, cùng tên bộ sao lưu, thời điểm, phiên bản công cụ và kết quả kiểm tra ảnh. Manifest BASELINE.SHA256 bảo vệ cả manifest ảnh lẫn dữ liệu baseline; không tự chứa hash của chính nó.

Tắt VM. Giữ đĩa nguồn và kho gốc ngoại tuyến. Tạo bản sao kho làm việc bằng hypervisor, đặt serial LAB_REPO_WORK, không ghi đè kho gốc. Có thêm bản sao trong cùng máy chủ vẫn không thay thế chính sách sao lưu độc lập chống mất máy chủ.

### 4.6. Kiểm tra kho làm việc trước khi phục hồi

VM đích chỉ được gắn:

- Đĩa ảo mới LAB_RESTORE được phép xóa.
- Kho làm việc LAB_REPO_WORK.
- Media cứu hộ; NIC vẫn ngắt.

Không gắn đĩa nguồn cùng VM đích. Ảnh phục hồi có thể mang UUID giống nguồn; để cả hai xuất hiện khiến chọn hoặc mount theo UUID trở nên mơ hồ.

Boot Ubuntu Live, kiểm tra lại serial, byte và sector, rồi mount kho làm việc chỉ đọc:

~~~bash
sudo -i
set -euo pipefail

lsblk -b -e 7 -o NAME,PATH,TYPE,SIZE,LOG-SEC,SERIAL,FSTYPE,MOUNTPOINTS

mkdir -p /mnt/repo
mount -t ext4 -o ro,noload \
  /dev/disk/by-id/virtio-LAB_REPO_WORK-part1 /mnt/repo

cd /mnt/repo
sha256sum baseline/BASELINE.SHA256
~~~

Trước hết so hash này với giá trị **đã ghi độc lập**, không phải một bản chép khác trên chính kho làm việc. Chỉ khi khớp mới chạy:

~~~bash
sha256sum --check --strict baseline/BASELINE.SHA256
sha256sum --check --strict baseline/image.sha256

cd /
umount /mnt/repo
~~~

Yêu cầu mọi mục báo OK và lệnh thoát thành công. Không dùng --ignore-missing: thiếu một mảnh ảnh là lỗi cần xử lý. sha256sum --check kiểm tra các tệp được liệt kê; --strict còn báo lỗi định dạng dòng manifest. Xem [sha256sum của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man1/sha256sum.1.html).

Nếu checksum lỗi, dừng và kiểm tra bản gốc, đường truyền hoặc nơi lưu trữ. Không tạo lại manifest trên dữ liệu nghi hỏng rồi coi là đạt.

### 4.7. Khôi phục vào đúng ổ ảo mới

Boot Clonezilla Live trên VM đích. Chọn:

~~~text
device-image → local_dev → phân vùng LAB_REPO_WORK → thư mục /images
→ Beginner → restoredisk → lab-linux-01 → toàn đĩa LAB_RESTORE
~~~

Tên thực tế có thể là vda hoặc tên khác. Trước xác nhận, mở shell nếu cần để đối chiếu serial với hypervisor; không suy rằng “ổ đầu tiên” luôn là đích.

Tại màn hình xác nhận:

1. Đọc lại tên ảnh, ổ đích và dung lượng.
2. Bảo đảm đích là LAB_RESTORE, không phải LAB_REPO_WORK.
3. Giữ bước kiểm tra ảnh, không dùng tùy chọn bỏ kiểm tra kích thước.
4. Chỉ xác nhận khi đúng đĩa và đã được phép xóa.
5. Chờ hoàn tất không lỗi; chọn tắt máy, chưa boot Ubuntu đã phục hồi.

Bài dùng restoredisk, không phải restoreparts, vì cần cả bố cục đĩa. Tham khảo [quy trình phục hồi ảnh của Clonezilla](https://clonezilla.org/show-live-doc-content.php?topic=clonezilla-live%2Fdoc%2F02_Restore_disk_image). Không chép câu lệnh ocs-sr có tên ổ từ máy khác sang lab.

### 4.8. Kiểm tra ngoại tuyến sau khi ghi, trước boot đầu

Boot lại Ubuntu Live. Nhận diện lại thiết bị vì tên kernel có thể thay đổi. Phân vùng đích phải chưa mount và không dùng làm swap.

~~~bash
sudo -i
set -euo pipefail

DST=/dev/disk/by-id/virtio-LAB_RESTORE-part1
REPO=/dev/disk/by-id/virtio-LAB_REPO_WORK-part1

lsblk -b -o NAME,PATH,TYPE,SIZE,LOG-SEC,SERIAL,FSTYPE,UUID,MOUNTPOINTS
test -b "$DST"
test -b "$REPO"

e2fsck -fn "$DST"

mkdir -p /mnt/restored /mnt/repo
mount -t ext4 -o ro,noload "$DST" /mnt/restored
mount -t ext4 -o ro,noload "$REPO" /mnt/repo

cd /mnt/restored

find . -xdev -type f -print0 |
  LC_ALL=C sort -z > /tmp/restore-root.files0
cmp /mnt/repo/baseline/root.files0 /tmp/restore-root.files0

sha256sum --check --strict /mnt/repo/baseline/root.sha256

find . -xdev -type l -printf '%p -> %l\0' |
  LC_ALL=C sort -z > /tmp/restore-root.links0
cmp /mnt/repo/baseline/root.links0 /tmp/restore-root.links0

stat -c '%a %u %g %h %s %n' \
  srv/rescue-lab/record.txt srv/rescue-lab/record.hard \
  > /tmp/restore-probe.stat
cmp /mnt/repo/baseline/probe.stat /tmp/restore-probe.stat

getfacl -n srv/rescue-lab/record.txt > /tmp/restore-probe.acl
cmp /mnt/repo/baseline/probe.acl /tmp/restore-probe.acl

getfattr -d -m- -e hex srv/rescue-lab/record.txt \
  > /tmp/restore-probe.xattr
cmp /mnt/repo/baseline/probe.xattr /tmp/restore-probe.xattr

test "$(stat -c '%d:%i' srv/rescue-lab/record.txt)" = \
     "$(stat -c '%d:%i' srv/rescue-lab/record.hard)"

printf 'PASS: kiem tra tep va metadata mau\n'

cd /
umount /mnt/restored
umount /mnt/repo
~~~

cmp không in gì khi hai đầu vào giống nhau. Dòng PASS chỉ xuất hiện nếu các kiểm tra trước đều thành công.

Ngoài các lệnh, đối chiếu bố cục thực tế với partition-table.txt và storage.txt: loại bảng phân vùng, số phân vùng, điểm bắt đầu/kết thúc và UUID. Không so tên thiết bị nguồn với đích theo chuỗi vì tên và serial được chủ động thay đổi.

Kết quả cần đạt:

- e2fsck thoát 0, không lỗi I/O hoặc lỗi filesystem.
- Danh sách regular file giống baseline, mọi hash khớp.
- Danh sách symbolic link không đổi.
- UID/GID, mode, số hard link và kích thước tệp mẫu khớp.
- Hai tên hard link trỏ cùng inode trên cùng filesystem.
- ACL và xattr mẫu khớp baseline.

Không hash toàn bộ thiết bị đích rồi yêu cầu giống tệp ảnh Clonezilla. Ảnh có thể nén, chia mảnh và chỉ lưu khối đang dùng; nó không phải tệp raw đại diện mọi byte của ổ.

**So sánh trước boot đầu rất quan trọng.** Khi Ubuntu boot, log, random seed, lease và tệp trạng thái có thể thay đổi hợp lệ. So toàn bộ cây tệp sau thời điểm đó sẽ sinh nhiều sai khác không phải lỗi phục hồi.

### 4.9. Boot và nghiệm thu trong vùng cách ly

Tắt Ubuntu Live, tháo ISO và kho làm việc khỏi VM đích. Chỉ giữ đĩa LAB_RESTORE; NIC vẫn ngắt. Boot Ubuntu đã phục hồi và đăng nhập bằng tài khoản thực hành.

~~~bash
findmnt /
lsblk -f
ip -br address

systemctl --failed
sudo journalctl -b -p err --no-pager

systemctl is-enabled nginx
systemctl is-active nginx
curl --fail --silent http://127.0.0.1/ |
  grep -Fx 'rescue-lab=lab-linux-01'

cat /srv/rescue-lab/record.txt
readlink /srv/rescue-lab/latest
~~~

Nghiệm thu khi:

- Máy boot từ đĩa phục hồi, đăng nhập được, / nằm trên đúng ổ.
- Không có đơn vị systemd thất bại bất thường hoặc lỗi boot chưa giải thích.
- Nginx tự khởi động và đang hoạt động.
- HTTP loopback trả đúng nội dung.
- Tệp mẫu và liên kết đọc được như thiết kế.
- VM không có kết nối tới mạng thật.

Kiểm tra localhost chứng minh dịch vụ đơn giản trong lab hoạt động, **không chứng minh** DNS, TLS, cân bằng tải hay kết nối bên ngoài đúng.

Với cơ sở dữ liệu, cần kiểm thử bằng công cụ của chính cơ sở dữ liệu, kiểm tra mốc giao dịch và ràng buộc nghiệp vụ. Filesystem sạch hoặc trang HTTP trả 200 không thay thế nghiệm thu dữ liệu ứng dụng.

## 5. Chẩn đoán theo lớp, không sửa ngẫu nhiên

| Hiện tượng | Cách khoanh vùng đầu tiên | Không nên làm |
|---|---|---|
| Không thấy ảnh trong menu | Kiểm tra kho và thư mục cha chứa lab-linux-01 | Đổi tên hoặc sửa mảnh ảnh tùy ý |
| Hash sai hoặc thiếu mảnh | Đối chiếu manifest tin cậy, bản gốc, lỗi lưu trữ | Tạo manifest mới để bỏ lỗi |
| Báo đĩa quá nhỏ | So byte, sector và bố cục nguồn/đích | Bỏ kiểm tra kích thước để ép ghi |
| Không có thiết bị boot | Kiểm tra firmware, thứ tự boot, controller, bố cục | Kết luận mất dữ liệu chỉ từ lỗi firmware |
| Initramfs không tìm root | So UUID, /etc/fstab, driver lưu trữ, cấu hình boot | Đổi UUID hàng loạt khi chưa rõ nguyên nhân |
| ext4 còn lỗi | Giữ bản gốc; điều tra trên đích dùng một lần | fsck -y trên nguồn hoặc filesystem đang mount |
| Sai quyền | So UID/GID dạng số, mode, ACL, xattr | chmod -R 777 để che lỗi |
| Dịch vụ chạy, dữ liệu sai | Kiểm tra điểm khôi phục và phép thử nghiệp vụ | Coi active là đủ |
| Netplan không khớp NIC | So tên giao diện, MAC, cấu hình ngoại tuyến | Bật mạng thật khi danh tính còn trùng |

Nếu phải sửa bootloader hoặc filesystem, coi là nhánh xử lý riêng: lưu bằng chứng lỗi, xác nhận phạm vi sửa và thực hiện trên đĩa đích. Không sửa bản sao lưu gốc để làm bài kiểm tra “đạt”.

Không kết hợp nâng cấp LTS, cập nhật kernel hay đổi cấu trúc lưu trữ với lần phục hồi đầu. Trước hết chứng minh trạng thái sao lưu phục hồi được; thay đổi tiếp theo cần mốc và đường lui riêng.

## 6. Đóng lần diễn tập và quyết định chuyển dịch vụ

Biên bản cần có:

- Người thực hiện, quyền xóa đĩa lab, tên VM, serial đích.
- Tên bản sao, điểm dữ liệu, phạm vi và thành phần không được sao lưu.
- Hash tin cậy, kết quả kiểm tra ảnh, filesystem.
- Kết quả nội dung, metadata, boot và dịch vụ.
- Thời gian từng giai đoạn, RPO/RTO thực tế, lỗi gặp phải.
- Việc còn thiếu, người nghiệm thu, quyết định đạt/chưa đạt.

Trong bài, kết thúc hợp lệ là **VM đích đã nghiệm thu nhưng vẫn cách ly**. Không tự đưa nó lên mạng thật. Tắt và xóa VM/đĩa thử nghiệm theo quy định lab sau khi lưu kết quả; đừng để bản sao chứa khóa và cấu hình nhạy cảm chạy quên.

Ở môi trường vận hành, chuyển dịch vụ cần quyết định riêng: xử lý danh tính mạng, tác vụ định kỳ, khóa truy cập, điều phối máy cũ và kế hoạch quay lui. Nếu nghi bản sao có mã độc hoặc thông tin xác thực đã lộ, không kết nối bản phục hồi vào sản xuất chỉ vì hash đúng.

## 7. Tự đối chiếu kiến thức

1. **Ảnh qua checksum nhưng Ubuntu không boot, có mâu thuẫn không?**  
   Không. Toàn vẹn tệp ảnh và khả năng boot là hai lớp kiểm tra khác nhau.

2. **Tại sao không chỉ kiểm tra số lượng và tổng dung lượng tệp?**  
   Hai tập dữ liệu có thể cùng số lượng, kích thước nhưng khác nội dung. Cần hash và danh sách đường dẫn.

3. **Tại sao lập baseline ngoại tuyến trước ảnh nhưng so lại trước boot đầu?**  
   Để dữ liệu không thay đổi giữa hai mốc, tránh nhầm thay đổi hợp lệ với hỏng dữ liệu.

4. **Hash có xác nhận ACL, owner và hard link không?**  
   Không. Cần kiểm tra metadata và quan hệ liên kết riêng.

5. **Tại sao giữ VM phục hồi ngắt NIC dù chỉ là diễn tập?**  
   Bản sao có thể mang danh tính, khóa và tác vụ giống nguồn, tác động lên hệ thống thật.

## Kết luận

Khôi phục toàn máy chỉ hoàn tất khi **đúng bản sao, đúng đích, dữ liệu kiểm chứng được và hệ thống sử dụng được**. Giữ nguồn nguyên vẹn, khôi phục trong vùng cách ly, kiểm tra ngoại tuyến trước boot rồi nghiệm thu dịch vụ bằng tiêu chí đặt từ đầu.

