# Cập nhật kernel, kiểm thử driver và quay lại kernel dự phòng

## Mục tiêu và phạm vi

Bài thực hành tổng hợp này rèn một quy trình bảo trì Linux có thể kiểm chứng: ghi nhận trạng thái ban đầu, cài bản cập nhật kernel Ubuntu, thử driver và chức năng liên quan, rồi chủ động khởi động lại kernel dự phòng. Cài gói thành công chưa đủ để kết luận kernel mới chạy tốt.

Sau bài này, người học cần:

- Phân biệt kernel **đang chạy**, kernel **đã cài trên đĩa** và phiên bản gói **APT đang đề xuất**.
- Xác định đúng nhánh kernel và giữ nguyên nhánh đó khi cập nhật.
- Lưu bằng chứng driver trước và sau thay đổi, thay vì chỉ nhìn vào số phiên bản.
- Chọn chính xác kernel mới hoặc kernel đã biết hoạt động tốt trong GRUB.
- Phân biệt quay lại kernel cũ với khôi phục toàn bộ máy ảo.

### Môi trường bắt buộc

Các lệnh minh họa dành cho **Ubuntu 24.04 LTS amd64, bản cài thông thường dùng APT, kernel generic và GRUB**, chạy trong máy ảo có thể bỏ đi. Không áp dụng nguyên xi cho Ubuntu Core, WSL, container, máy cloud dùng bootloader do nhà cung cấp quản lý, kernel OEM, kernel cloud, real-time hoặc máy dùng cơ chế khởi động đặc biệt.

Chuẩn bị:

| Thành phần | Điều kiện |
| --- | --- |
| Máy ảo | Có dữ liệu thử nghiệm, không chứa dữ liệu duy nhất hay dịch vụ sản xuất |
| Quyền truy cập | Có sudo và mở được console của trình ảo hóa, không chỉ SSH |
| Đường cứu hộ | Có snapshot khi VM đã tắt sạch và biết cách khôi phục snapshot |
| Kernel dự phòng | Đã trực tiếp boot và kiểm thử thành công trong chính VM này |
| Công cụ | Có sẵn pciutils, ethtool, curl; có mokutil nếu kiểm tra UEFI Secure Boot |
| Kho gói | Dùng kho Ubuntu phù hợp với bản phát hành; không thêm PPA hoặc kernel mainline |
| Cấu hình cố định | Không đồng thời đổi loại card mạng ảo, firmware VM, Netplan, driver hoặc bản Ubuntu |

> Đây là hướng dẫn để người học thực hiện trong VM được phép quản trị, không phải thông báo rằng các lệnh đã được chạy. Không thực hiện bài trên máy làm việc chính hoặc máy chủ chỉ có đường SSH. Không tạo lỗi bằng cách xóa kernel, sửa initramfs, gỡ driver mạng hay tắt Secure Boot.

Công cụ còn thiếu nên được người hướng dẫn chuẩn bị trước khi lấy mốc ban đầu. Việc cài thêm công cụ giữa hai lần đo phải được ghi lại vì nó cũng là một thay đổi hệ thống.

## 1. Các trạng thái phải tách biệt

### 1.1. Đang chạy, đã cài và có thể cài

| Câu hỏi | Bằng chứng cần xem | Điều chưa được chứng minh |
| --- | --- | --- |
| Kernel nào đang điều khiển hệ thống? | `uname -r` | Không liệt kê tất cả kernel trên đĩa |
| Kernel nào đã được cài? | Trạng thái gói từ dpkg, tệp trong /boot và cây /lib/modules | Có gói không đồng nghĩa đã boot được |
| APT sẽ chọn gói nào? | `apt-cache policy` và kế hoạch cài mô phỏng | Candidate không phải kernel đang chạy |
| Kernel nào là dự phòng tốt? | Nhật ký boot và kiểm thử chức năng trên kernel đó | Số phiên bản nhỏ hơn chưa đủ để gọi là tốt |
| Driver nào gắn với thiết bị? | ethtool, lspci và thông tin sysfs phù hợp | Module tồn tại trên đĩa chưa chứng minh thiết bị hoạt động |

Ví dụ: sau khi APT cài thêm kernel B nhưng trước reboot, `uname -r` vẫn có thể trả kernel A. Sau khi chọn A trong GRUB, B vẫn còn trên đĩa. Cả hai trạng thái này đều bình thường.

### 1.2. Metapackage và nhánh kernel

Metapackage như `linux-generic` theo dõi các gói kernel và headers của một nhánh. Nó không phải chính tệp kernel có thể khởi động. Gói image có phiên bản cụ thể cung cấp kernel; các gói modules cung cấp module đi kèm; headers dùng khi biên dịch module ngoài cây kernel.

Với Ubuntu 24.04, bài này chấp nhận một trong hai nhánh sau, nhưng **không chuyển nhánh trong cùng lượt thử**:

| Nhánh đã xác nhận | Metapackage theo dõi |
| --- | --- |
| GA generic | `linux-generic` |
| HWE generic của 24.04 | `linux-generic-hwe-24.04` |

HWE cung cấp kernel mới hơn cho bản LTS hiện có. Nhánh mặc định còn phụ thuộc loại bản cài; không suy ra GA hay HWE chỉ từ chữ Desktop, Server hoặc hậu tố generic. Tra nhánh và vòng hỗ trợ theo [tài liệu kernel lifecycle của Ubuntu](https://ubuntu.com/kernel/lifecycle). Không dùng gói edge để tạo ra một bản cập nhật cho bài tập.

Bài không cố định một số ABI là “mới nhất”. Candidate thực tế phụ thuộc thời điểm và kho gói của VM.

### 1.3. Driver đi kèm kernel và DKMS

- Driver trong cây kernel thường đến cùng các gói modules tương ứng.
- Driver tích hợp sẵn vào kernel có thể không xuất hiện trong `lsmod`.
- Driver ngoài cây có thể dùng DKMS để xây module cho từng kernel.
- Module đã xây cho kernel A không tự trở thành module dùng được cho kernel B.

DKMS phân biệt trạng thái added, built và installed theo module, phiên bản và kernel. Trạng thái installed vẫn chưa thay thế phép thử thiết bị sau reboot. Tham khảo [dkms(8) trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/dkms.8.html).

Trong VM không passthrough phần cứng, bài kiểm tra driver của **thiết bị ảo mà guest nhìn thấy**. Nó không kiểm định driver GPU, Wi-Fi hoặc ổ đĩa của máy host.

## 2. Đề bài và tiêu chí nghiệm thu

### Tình huống

Bạn phụ trách một VM Ubuntu 24.04 đang hoạt động tốt. Cần cập nhật kernel trong nhánh đã dùng mà không đánh mất khả năng quay lại trạng thái khởi động tốt.

Đặt tên các mốc:

- **GOOD**: kernel đã boot và vượt qua bộ kiểm thử ban đầu.
- **NEW**: kernel mục tiêu đã cài, sẽ được chọn để thử.
- **S0**: snapshot toàn VM trước thay đổi.
- **Baseline**: tập thông tin và kết quả đo trên GOOD.

GOOD và NEW là nhãn trong bài, không phải tên gói có sẵn. Nếu chưa có kernel mới hơn trong kho đang sử dụng, ghi nhận không có cập nhật phù hợp. Không tự thêm kho lạ, hạ cấp gói hay đổi sang HWE để “làm đủ bài”. Người hướng dẫn có thể chuẩn bị lại VM có bản cập nhật chính thức còn chờ cài.

### Sản phẩm cần nộp

1. Bảng kernel đang chạy, kernel đã cài, metapackage và candidate trước thay đổi.
2. Kế hoạch APT đã xem xét và danh sách gói thực sự được cài.
3. Kết quả kiểm thử trên GOOD, NEW và GOOD sau khi quay lại.
4. Bằng chứng `uname -r` của từng lượt, thông tin driver và log liên quan.
5. Kết luận: chấp nhận NEW, tạm dùng GOOD hay khôi phục S0, kèm giới hạn của phép thử.

Không bắt buộc gây ra một lỗi thật. Chủ động boot lại GOOD sau khi NEW chạy tốt cũng là một phép diễn tập quay lại hợp lệ.

## 3. Giai đoạn A: ghi nhận mốc ban đầu

Chạy từng khối trong Bash của **guest Ubuntu**, đọc kết quả trước khi sang khối tiếp theo. Không dán toàn bộ bài thành một script. Biến shell không tự tồn tại qua reboot; chỉ đọc lại các giá trị đã lưu ở các bước được chỉ rõ.

### 3.1. Kiểm tra đúng môi trường và sức khỏe gói

~~~bash
LAB="$HOME/kernel-lab"
mkdir -p "$LAB"

cat /etc/os-release | tee "$LAB/os-release.txt"
dpkg --print-architecture
uname -r | tee "$LAB/known-good-kernel.txt"

df -h / /boot
df -i / /boot
sudo dpkg --audit
sudo apt-get check
~~~

Chỉ tiếp tục khi đúng Ubuntu 24.04, kiến trúc amd64, kernel generic và không có lỗi gói chưa xử lý. Dung lượng cần cho phép giữ cả GOOD lẫn NEW, modules và initramfs; không dùng một ngưỡng MB cố định cho mọi VM. Nếu thiếu dung lượng hoặc inode, dừng để chuẩn bị lại VM. Không xóa tệp thủ công trong /boot để lấy chỗ.

Tên `known-good-kernel.txt` mới chỉ lưu một **ứng viên GOOD**. Chỉ coi nó là GOOD sau khi hoàn thành phép thử ban đầu và lần boot xác nhận ở giai đoạn B.

Liệt kê gói và tệp liên quan:

~~~bash
dpkg-query -W -f='${db:Status-Abbrev}\t${binary:Package}\t${Version}\n' \
  'linux-image-*' 'linux-modules-*' 'linux-headers-*' 'linux-generic*' \
  | tee "$LAB/kernel-packages-before.txt"

ls -lh /boot/vmlinuz-* /boot/initrd.img-*
apt-cache policy linux-generic linux-generic-hwe-24.04 \
  | tee "$LAB/meta-policy-before.txt"

apt-mark showhold | tee "$LAB/holds-before.txt"
apt-mark showmanual > "$LAB/manual-before.txt"
~~~

Đọc trạng thái gói: `ii` là đã cài và cấu hình; `rc` chỉ còn cấu hình, không được tính là kernel có thể dùng để boot. Đối chiếu đủ ba nguồn: dpkg, /boot và /lib/modules. Một tệp vmlinuz còn sót lại không đủ chứng minh bộ gói hoàn chỉnh.

Nếu metapackage bị hold, mất metapackage, có cả GA và HWE nhưng chưa rõ mục tiêu, hoặc xuất hiện kernel không thuộc phạm vi bài, dừng để làm rõ cấu hình. Không tự unhold và không đoán nhánh từ kernel có số lớn nhất.

### 3.2. Chọn thiết bị mạng để theo dõi

~~~bash
ip -br link
ip -br address
ip route
lspci -nnk
~~~

Chọn card mạng ảo có kết nối đang được sử dụng, không chọn loopback hoặc một interface bridge chỉ vì nó có địa chỉ. Ghi tên interface, MAC, thiết bị/địa chỉ bus và driver.

Ví dụ dưới đây chỉ hợp lệ **nếu kết quả thực tế đúng là enp1s0 và virtio_net**. Thay bằng giá trị thật trước khi chạy:

~~~bash
IFACE='enp1s0'
MODULE='virtio_net'

ethtool -i "$IFACE"
readlink -f "/sys/class/net/$IFACE/device/driver"
modinfo "$MODULE"
lsmod

printf '%s\n' "$IFACE" > "$LAB/interface.txt"
printf '%s\n' "$MODULE" > "$LAB/module.txt"
~~~

Nếu ethtool không hỗ trợ truy vấn trên thiết bị đã chọn, dùng lspci và sysfs để xác định thiết bị thật, hoặc chọn thiết bị phù hợp với VM do người hướng dẫn chuẩn bị. Không tự gán tên module theo ví dụ.

Lưu ý cách đọc:

- `ethtool -i` cho thông tin driver của interface được hỏi; xem [ethtool(8)](https://manpages.ubuntu.com/manpages/noble/man8/ethtool.8.html).
- Trong lspci, “Kernel driver in use” khác với “Kernel modules”: dòng thứ hai không chứng minh module đó đang phục vụ thiết bị.
- `lsmod` cho module đã nạp, nhưng không phải danh sách mọi driver đang hoạt động.
- Với virtio, driver bus PCI và driver của interface có thể là hai tên khác nhau; ghi lại đúng lớp đang kiểm tra.

### 3.3. Đo chức năng, không chỉ kiểm tra module

~~~bash
{
  uname -r
  ip -br address
  ip route
  ethtool -i "$IFACE"
  systemctl --failed --no-pager
} > "$LAB/baseline-summary.txt"

getent ahostsv4 ubuntu.com
curl --head --connect-timeout 10 --max-time 20 https://ubuntu.com/

findmnt /
lsblk -o NAME,TYPE,FSTYPE,MOUNTPOINTS

dd if=/dev/urandom of="$LAB/io-check.bin" \
  bs=1M count=1 conv=fsync status=none
sha256sum "$LAB/io-check.bin" > "$LAB/io-check.sha256"

sudo journalctl -k -b --no-pager > "$LAB/kernel-good-before.log"
sudo journalctl -k -b -p warning --no-pager
~~~

Lệnh dd chỉ ghi **tệp 1 MiB trong thư mục lab của tài khoản**, không ghi lên thiết bị khối. Không thay đích bằng /dev/sda, /dev/vda hoặc phân vùng.

Ghi kết quả DNS và HTTPS. Nếu mạng lab không ra Internet, chọn trước một dịch vụ kiểm thử nội bộ được phép truy cập và dùng cùng đích ở cả ba lượt. Một máy đích chặn ICMP hoặc HTTPS tạm lỗi không tự chứng minh driver hỏng.

Ghi lại các cảnh báo và unit lỗi đã có trước thay đổi. Nếu GOOD không vượt qua chức năng thiết yếu, chưa có baseline đủ tốt để bắt đầu cập nhật.

## 4. Giai đoạn B: chứng minh đường quay lại trước khi cập nhật

### 4.1. Tạo S0 và kiểm tra console

Sau khi lưu baseline, tắt VM sạch qua hệ điều hành rồi tạo snapshot S0 bằng trình ảo hóa. Ghi tên snapshot, thời điểm, trạng thái firmware và cấu hình thiết bị ảo. Sau đó bật VM lại.

Snapshot phục vụ bài thực hành, không thay thế kế hoạch sao lưu của hệ thống thật. Khôi phục S0 sẽ làm mất những thay đổi trong VM sau snapshot; cần lưu bằng chứng ra ngoài VM trước khi khôi phục nếu muốn giữ chúng.

Trước bước tiếp theo, kiểm tra rằng có thể điều khiển màn hình khởi động từ console. Nếu không mở được GRUB, không thử cập nhật với hy vọng SSH sẽ vẫn hoạt động.

### 4.2. Giữ các gói boot của GOOD

~~~bash
LAB="$HOME/kernel-lab"
GOOD="$(cat "$LAB/known-good-kernel.txt")"

dpkg-query -W -f='${db:Status-Abbrev}\t${binary:Package}\n' \
  "linux-image-$GOOD" "linux-modules-$GOOD"
~~~

Với VM generic chuẩn trong phạm vi bài, hai gói này phải đang ở trạng thái đã cài. Nếu khác, dừng để kiểm tra thay vì sửa tên gói theo phỏng đoán.

Đánh dấu thủ công những gói đã xác nhận:

~~~bash
sudo apt-mark manual "linux-image-$GOOD" "linux-modules-$GOOD"
~~~

Nếu danh sách trước đó có `linux-modules-extra-$GOOD` ở trạng thái ii, giữ cả gói đó bằng một lệnh tương ứng. Không gọi apt-mark cho một gói không tồn tại.

Đánh dấu manual giúp gói không bị coi là phụ thuộc tự động không còn cần thiết; nó **không** là lệnh chọn kernel khi boot và không phải hold metapackage. Xem [apt-mark(8)](https://manpages.ubuntu.com/manpages/noble/man8/apt-mark.8.html). Trong suốt bài, không chạy autoremove, không purge kernel và không xóa /lib/modules.

### 4.3. Hiện menu GRUB và thử chọn GOOD

Sao lưu cấu hình chính rồi sửa bằng trình soạn thảo có quyền:

~~~bash
sudo cp -a /etc/default/grub "$LAB/grub.before"
sudoedit /etc/default/grub
~~~

Trong cấu hình chính, đặt hoặc điều chỉnh các dòng sau, không thêm nhiều định nghĩa mâu thuẫn:

~~~text
GRUB_TIMEOUT_STYLE=menu
GRUB_TIMEOUT=10
~~~

Nếu /etc/default/grub.d/ có tệp ghi đè cùng biến, kiểm tra và ghi nhận chúng trước khi kết luận cấu hình chính có hiệu lực. Không sửa trực tiếp /boot/grub/grub.cfg vì đây là tệp được sinh.

~~~bash
sudo update-grub
sudo grub-script-check /boot/grub/grub.cfg
sudo grep -nE '^[[:space:]]*(submenu|menuentry)[[:space:]]' \
  /boot/grub/grub.cfg
~~~

GRUB hỗ trợ hiện menu theo `GRUB_TIMEOUT_STYLE` và thời gian chờ `GRUB_TIMEOUT`; tham khảo [GNU GRUB Manual, phần cấu hình](https://www.gnu.org/software/grub/manual/grub/grub.pdf). Nếu update-grub hoặc kiểm tra cú pháp lỗi, chưa reboot để thử kernel mới.

Reboot có kiểm soát:

~~~bash
sudo systemctl reboot
~~~

Trong console, chọn mục khởi động bình thường của GOOD. Khi đã có nhiều kernel, mục này thường ở **Advanced options for Ubuntu**; tên có thể khác theo ngôn ngữ. Không chọn recovery mode cho phép thử chuẩn. Nếu hiện chỉ có một kernel, chọn mục Ubuntu tương ứng và ghi nhận phiên bản sau boot.

Đăng nhập lại rồi xác minh:

~~~bash
LAB="$HOME/kernel-lab"
GOOD="$(cat "$LAB/known-good-kernel.txt")"

uname -r
test "$(uname -r)" = "$GOOD"
sha256sum -c "$LAB/io-check.sha256"
~~~

Chạy lại kiểm tra mạng và chức năng baseline. Chỉ khi đúng GOOD và chức năng đạt mới đánh dấu đường quay lại sẵn sàng. Reboot thử này cũng kiểm chứng rằng VM có thể khởi động lại trước khi thay đổi kernel.

## 5. Giai đoạn C: cập nhật trong đúng nhánh

### 5.1. Xem xét kế hoạch APT

Chọn **một** metapackage theo kết quả đã xác nhận. Khối sau minh họa nhánh GA:

~~~bash
LAB="$HOME/kernel-lab"
META='linux-generic'
~~~

Nếu VM đã được xác nhận dùng HWE 24.04, thay đúng dòng gán META bằng `META='linux-generic-hwe-24.04'`. Không cài cả hai chỉ vì cả hai đều có candidate.

~~~bash
sudo apt-get update
apt-cache policy "$META" | tee "$LAB/meta-policy-update.txt"
sudo apt-get -s --no-remove install "$META" \
  | tee "$LAB/apt-plan.txt"
~~~

Đọc toàn bộ kế hoạch, gồm các gói image, modules, headers và gói liên quan. Candidate của metapackage có thể dùng dạng phiên bản gói khác chuỗi mà uname hiển thị.

Điều kiện chấp nhận kế hoạch:

- Gói đến từ kho Ubuntu đúng bản phát hành, không đổi sang bản Ubuntu khác.
- Không xóa gói; GOOD vẫn được giữ.
- Không thay firmware hay nhánh kernel ngoài mục tiêu.
- Có đủ không gian và không có xung đột phụ thuộc.
- Nếu có DKMS, đã biết module nào phải sẵn sàng cho NEW.

Tùy chọn `-s` chỉ mô phỏng; `--no-remove` khiến apt-get từ chối kế hoạch cần gỡ gói. Mô phỏng không thay thế lần kiểm tra cuối khi cài thật. Xem [apt-get(8)](https://manpages.ubuntu.com/manpages/noble/man8/apt-get.8.html).

Nếu APT báo không có gì cần cập nhật, kiểm tra xem kernel mới đã cài nhưng chưa boot hay thực sự không có kernel mới. Không ghi “cập nhật thành công” chỉ vì lệnh kết thúc không lỗi.

### 5.2. Cài và kiểm tra trạng thái sau cài

Chỉ khi kế hoạch đạt yêu cầu:

~~~bash
sudo apt-get --no-remove install "$META"

sudo dpkg --audit
sudo apt-get check

dpkg-query -W -f='${db:Status-Abbrev}\t${binary:Package}\t${Version}\n' \
  'linux-image-*' 'linux-modules-*' 'linux-headers-*' 'linux-generic*' \
  | tee "$LAB/kernel-packages-after.txt"

ls -lh /boot/vmlinuz-* /boot/initrd.img-*
uname -r
~~~

Không dùng `-y` trong bài để bỏ qua việc đọc xác nhận. Nếu có câu hỏi hoặc kế hoạch khác dự tính, dừng tại đó. Nếu cài gói thất bại, không reboot sang bộ kernel chưa hoàn chỉnh.

Các hook đóng gói thường cập nhật initramfs và cấu hình boot. Phải đọc thông báo lỗi thay vì chỉ thấy có tệp mới. Không tự sửa initramfs hay chạy lệnh tái tạo hàng loạt để che một lỗi chưa hiểu.

Từ danh sách thực tế, xác định release của kernel mục tiêu, bỏ tiền tố vmlinuz- nếu đang đọc tên tệp. Gán NEW bằng chuỗi thật, ví dụ định dạng `6.x.0-N-generic`; ví dụ định dạng này **không phải một giá trị để dán chạy**.

~~~bash
GOOD="$(cat "$LAB/known-good-kernel.txt")"
NEW='THAY-BANG-RELEASE-KERNEL-MUC-TIEU'

test "$NEW" != "$GOOD"
test -f "/boot/vmlinuz-$NEW"
test -f "/boot/initrd.img-$NEW"
test -d "/lib/modules/$NEW"
dpkg-query -W -f='${Status}\n' "linux-image-$NEW"
~~~

Thay placeholder trước khi chạy. Các phép test phải thành công và trạng thái gói phải là `install ok installed`. Làm kiểm tra tương tự với GOOD để chứng minh đường dự phòng chưa bị mất. Nếu NEW bằng GOOD, chưa có hai kernel khác nhau để thực hiện đầy đủ lượt thử mới và quay lại.

Sau khi xác nhận:

~~~bash
printf '%s\n' "$NEW" > "$LAB/new-kernel.txt"

sudo update-grub
sudo grub-script-check /boot/grub/grub.cfg
~~~

Đọc kết quả update-grub, kiểm tra cả GOOD và NEW xuất hiện. **uname vẫn là GOOD lúc này là điều bình thường** nếu chưa reboot.

### 5.3. Kiểm tra module cho NEW khi NEW chưa chạy

~~~bash
MODULE="$(cat "$LAB/module.txt")"

modinfo -k "$NEW" "$MODULE"

if command -v dkms >/dev/null 2>&1; then
  dkms status
  dkms status -k "$NEW"
fi
~~~

`modinfo -k` kiểm tra cây module của kernel chỉ định, kể cả kernel chưa khởi động. Không có `-k`, người học dễ vô tình kiểm tra GOOD rồi kết luận nhầm cho NEW. Tham khảo [modinfo(8)](https://manpages.ubuntu.com/manpages/noble/man8/modinfo.8.html).

Đối chiếu filename, phụ thuộc và vermagic khi áp dụng. Không phải driver nào cũng có trường version riêng. Driver built-in phải được nhận diện theo cấu hình/thông tin built-in tương ứng, không ép nó xuất hiện như một tệp module rời.

Nếu VM không có DKMS, ghi **N/A: không có module DKMS trong phạm vi thử**, không cài một driver không cần thiết để tạo kết quả. Nếu có module DKMS thiết yếu, cần trạng thái installed cho đúng NEW; chỉ có trạng thái cho GOOD chưa đủ. Khi build lỗi, đọc log trong cây /var/lib/dkms của đúng module/phiên bản và dừng bước boot thử cho đến khi có hướng xử lý phù hợp.

### 5.4. Giữ nguyên Secure Boot

Với VM dùng UEFI và đã có mokutil:

~~~bash
mokutil --sb-state
~~~

Nếu VM dùng BIOS, lỗi không truy cập được biến EFI không được diễn giải thành “UEFI Secure Boot disabled”. Ghi đúng kiểu firmware đã chuẩn bị.

Ubuntu kiểm tra kernel và module trong chuỗi Secure Boot. Module DKMS có thể cần ký và đăng ký khóa MOK theo cơ chế hỗ trợ của Ubuntu. Có chữ ký trong metadata chưa chứng minh khóa đó được hệ thống tin cậy. Không tắt Secure Boot, bỏ kiểm tra chữ ký hoặc tự chép module của GOOD sang NEW để vượt bước này. Xem [tài liệu UEFI Secure Boot của Ubuntu](https://documentation.ubuntu.com/security/security-features/platform-protections/secure-boot/).

Bài cơ bản không yêu cầu thay khóa MOK hoặc cài driver bên thứ ba. Nếu phát sinh quy trình ký/đăng ký khóa ngoài phạm vi đã chuẩn bị, ghi blocker và giữ GOOD.

## 6. Giai đoạn D: boot NEW và kiểm thử hồi quy

### 6.1. Chọn kernel mới một cách tường minh

Reboot từ guest khi các điều kiện trước boot đã đạt. Trong menu GRUB, vào mục nâng cao nếu cần và chọn **đúng release NEW, chế độ bình thường**. Không suy luận rằng mục mặc định chắc chắn trỏ tới NEW.

Sau đăng nhập:

~~~bash
LAB="$HOME/kernel-lab"
GOOD="$(cat "$LAB/known-good-kernel.txt")"
NEW="$(cat "$LAB/new-kernel.txt")"

uname -r
test "$(uname -r)" = "$NEW"
cat /proc/cmdline
~~~

Nếu phép so sánh không đạt, chưa kiểm thử NEW. Kiểm tra lại mục vừa chọn và cấu hình boot, không thay tên NEW cho khớp với uname để báo đạt.

### 6.2. Lặp lại đúng bộ thử

~~~bash
IFACE="$(cat "$LAB/interface.txt")"
MODULE="$(cat "$LAB/module.txt")"

ip -br link
ip -br address
ip route
lspci -nnk
ethtool -i "$IFACE"
readlink -f "/sys/class/net/$IFACE/device/driver"
modinfo -k "$(uname -r)" "$MODULE"

getent ahostsv4 ubuntu.com
curl --head --connect-timeout 10 --max-time 20 https://ubuntu.com/

findmnt /
lsblk -o NAME,TYPE,FSTYPE,MOUNTPOINTS
sha256sum -c "$LAB/io-check.sha256"

dd if="$LAB/io-check.bin" of="$LAB/io-copy.bin" \
  bs=1M count=1 conv=fsync status=none
cmp "$LAB/io-check.bin" "$LAB/io-copy.bin"

systemctl --failed --no-pager
sudo journalctl -k -b -p warning --no-pager
sudo journalctl -k -b --no-pager > "$LAB/kernel-new.log"
~~~

Nếu interface đổi tên, đối chiếu MAC và thiết bị bus trước khi thử lại, ghi nhận thay đổi đó. Không coi “không tìm thấy enp1s0” là kết luận cuối về driver.

Nếu có dịch vụ thử nghiệm hoặc giao diện đồ họa trong baseline, kiểm tra lại cùng thao tác người dùng và lưu kết quả. Không thay cấu hình dịch vụ hoặc Netplan giữa hai lượt rồi quy toàn bộ khác biệt cho kernel.

Đánh giá theo ba lớp:

| Lớp | Bằng chứng | Giới hạn |
| --- | --- | --- |
| Khởi động | uname đúng NEW, đăng nhập được | Chưa chứng minh mọi thiết bị ổn định |
| Driver | Đúng thiết bị, driver gắn vào, module phù hợp nếu là module rời | Chưa chứng minh đường dữ liệu đạt |
| Chức năng | Mạng, DNS, HTTPS, đọc/ghi tệp, dịch vụ theo baseline | Chỉ bao phủ khối lượng và điều kiện đã thử |

Tệp kiểm tra 1 MiB là phép thử chức năng nhỏ, không phải chứng nhận độ bền lưu trữ hay benchmark hiệu năng. Một lần boot tốt không đủ để suy ra mọi phần cứng và workload sản xuất đều tương thích.

## 7. Giai đoạn E: quay lại GOOD và xác minh

### 7.1. Quay lại không cần gỡ NEW

Dù NEW đạt hay không, thực hiện một lượt diễn tập quay lại:

1. Lưu log và kết quả NEW trước khi reboot.
2. Nếu hệ điều hành còn phản hồi, reboot sạch bằng lệnh trong guest.
3. Trong GRUB, chọn release GOOD ở chế độ bình thường.
4. Sau đăng nhập, xác minh uname và chạy lại bộ thử baseline.

~~~bash
LAB="$HOME/kernel-lab"
GOOD="$(cat "$LAB/known-good-kernel.txt")"
NEW="$(cat "$LAB/new-kernel.txt")"

uname -r
test "$(uname -r)" = "$GOOD"

IFACE="$(cat "$LAB/interface.txt")"
ethtool -i "$IFACE"
ip -br address
ip route
getent ahostsv4 ubuntu.com
curl --head --connect-timeout 10 --max-time 20 https://ubuntu.com/
sha256sum -c "$LAB/io-check.sha256"
systemctl --failed --no-pager

sudo journalctl -k -b --no-pager > "$LAB/kernel-good-after.log"
test -f "/boot/vmlinuz-$NEW"
~~~

Kết quả mong đợi là hệ thống đang chạy GOOD trong khi NEW vẫn đã cài trên đĩa. Chọn kernel trong GRUB thay đổi kernel của lần boot đó; nó không hoàn tác các gói userspace, firmware, cấu hình hoặc dữ liệu đã thay đổi.

Nếu NEW không boot được, dùng console để chọn GOOD trong lần khởi động tiếp theo. Chỉ dùng reset từ trình ảo hóa khi guest thực sự không phản hồi và chấp nhận nguy cơ mất dữ liệu của VM thử nghiệm. Không lặp reset vô hạn, không thử gỡ driver mạng từ phiên SSH đang phụ thuộc vào nó.

### 7.2. Khi cần mặc định tạm thời về GOOD

Chọn GOOD trong menu **một lần** không đảm bảo các lần sau vẫn boot GOOD. Nếu đang xử lý lỗi NEW, có thể đặt mặc định tạm về đúng mục GOOD:

- Đọc các mục menu trong /boot/grub/grub.cfg để lấy **ID thực tế** của submenu và mục GOOD.
- Đặt GRUB_DEFAULT trong /etc/default/grub theo đường dẫn phân cấp.
- Kiểm tra các tệp ghi đè, chạy update-grub, kiểm tra cú pháp và thử reboot không chọn tay.

Mẫu cấu hình sau chỉ minh họa cấu trúc, phải thay cả hai ID bằng giá trị thật:

~~~text
GRUB_DEFAULT="ID_SUBMENU_THUC_TE>ID_ENTRY_GOOD_THUC_TE"
~~~

GRUB cho phép chỉ định mục con bằng chuỗi ID phân cấp, ngăn bằng dấu >; xem [GNU GRUB Manual, biến default](https://www.gnu.org/software/grub/manual/grub/html_node/default.html). Không dùng một vị trí như 1>2 từ VM khác vì thứ tự có thể thay đổi khi thêm kernel.

Sau reboot, `uname -r` phải vẫn đúng GOOD. Giữ metapackage để tiếp tục nhận các bản sửa chính thức. Đây là biện pháp tạm thời có ghi nhận, không phải quyết định bỏ cập nhật bảo mật vô thời hạn. Sau khi bản sửa thay thế được kiểm thử, bỏ thiết lập tạm hoặc đổi sang mục đã được chấp nhận.

### 7.3. Nếu GOOD cũng không cứu được

Ưu tiên khôi phục khả năng sử dụng VM:

- Nếu không vào được menu, không tìm thấy GOOD hoặc cả GOOD cũng không hoạt động, dừng thử thay đổi thêm.
- Lưu bằng chứng ra ngoài VM nếu còn truy cập được và được phép.
- Khôi phục snapshot S0 bằng trình ảo hóa.
- Xác minh lại release đang chạy và chức năng baseline sau khôi phục.

Khôi phục S0 không đồng nghĩa chẩn đoán đã tìm ra nguyên nhân. Báo rõ bước nào thất bại và dữ liệu nào bị quay về mốc snapshot.

## 8. Chẩn đoán có giới hạn, dựa trên bằng chứng

| Hiện tượng | Cần kiểm tra trước | Không nên làm |
| --- | --- | --- |
| APT nói kernel mới đã cài, uname vẫn cũ | Đã reboot chưa, đã chọn release nào trong GRUB | Cài lại nhiều lần chỉ để uname đổi |
| Không có kernel mới trong kế hoạch | Candidate, trạng thái metapackage, kho và nhánh đang dùng | Thêm kho mainline hoặc đổi nhánh tùy tiện |
| APT báo khóa đang được giữ | Có tiến trình cập nhật hợp lệ đang chạy không | Xóa tệp lock để ép chạy song song |
| /boot hoặc inode gần hết | Dung lượng, kích thước bộ gói, khả năng giữ GOOD | rm các tệp vmlinuz/initrd theo wildcard |
| Module not found | Đúng NEW chưa, gói modules có đầy đủ không | Chép tệp .ko từ release khác |
| Invalid module format | Log kernel, kiến trúc, vermagic và bộ gói/module đúng đích | Nạp cưỡng bức module không tương thích |
| Lỗi khóa hoặc chữ ký module | Trạng thái Secure Boot, module và khóa tin cậy | Tắt cơ chế xác minh chỉ để bài báo đạt |
| Driver gắn vào nhưng không có IP | Carrier, DHCP, cấu hình userspace và baseline | Kết luận driver hỏng chỉ từ thiếu địa chỉ |
| Có cảnh báo sau cập nhật | So sánh log GOOD và NEW, xem tác động chức năng | Coi mọi warning đều là hồi quy |
| Không đọc được log boot trước | Cơ chế lưu journal và các boot thật sự còn lưu | Kết luận boot trước không có lỗi |
| GOOD chạy lại được nhưng dịch vụ còn lỗi | Gói/config/userspace có thay đổi ngoài kernel không | Gọi việc chọn GOOD là rollback toàn hệ thống |

Đọc các lượt boot còn lưu:

~~~bash
sudo journalctl --list-boots
~~~

Chỉ dùng `journalctl -k -b -1` nếu đã xác nhận lượt trước chính là lượt cần điều tra và journal còn giữ nó. Sau nhiều lần reboot, -1 có thể không phải lượt NEW. Các tệp log đã lưu theo tên GOOD/NEW trong bài giúp tránh nhầm này.

Một kết quả “NEW lỗi, GOOD tốt trở lại trong điều kiện giống nhau” là bằng chứng hữu ích cho nghi vấn hồi quy, nhưng chưa tự xác định được dòng mã hay module gây lỗi. Không thay nhiều yếu tố trước khi lưu bằng chứng so sánh.

## 9. Tự đối chiếu và hoàn thiện biên bản

### 9.1. Bảng kết quả

Điền bằng dữ liệu thực tế, không dùng các nhãn GOOD/NEW thay cho release thật trong cột kết quả.

| Hạng mục | GOOD trước thay đổi | NEW | GOOD sau quay lại |
| --- | --- | --- | --- |
| Release từ uname -r |  |  |  |
| Có đúng mục boot dự kiến |  |  |  |
| Interface/MAC/driver |  |  |  |
| Địa chỉ và route phù hợp baseline |  |  |  |
| DNS và kết nối ứng dụng |  |  |  |
| Kiểm tra checksum tệp |  |  |  |
| Đọc/ghi tệp thử |  |  |  |
| Dịch vụ/giao diện trong phạm vi |  |  |  |
| Lỗi/cảnh báo mới có tác động |  |  |  |
| Module DKMS thiết yếu, nếu có |  |  |  |
| Vị trí bằng chứng đã lưu |  |  |  |

Nếu một phép thử không áp dụng, ghi N/A và lý do. Nếu chưa thực hiện, ghi “chưa thử”, không ghi đạt.

### 9.2. Điều kiện hoàn thành

- [ ] Đúng môi trường VM và có S0 khôi phục được.
- [ ] GOOD đã được boot và kiểm thử trước cập nhật.
- [ ] Nhánh metapackage được xác nhận, không bị đổi ngoài mục tiêu.
- [ ] Đã phân biệt candidate, gói đã cài và kernel đang chạy.
- [ ] Bộ gói GOOD còn tồn tại khi cài NEW.
- [ ] NEW khác GOOD, đã được chọn boot và uname xác nhận đúng NEW.
- [ ] Bộ kiểm thử chức năng được lặp lại với cùng điều kiện.
- [ ] Đã chủ động boot GOOD, uname và chức năng xác nhận quay lại thành công.
- [ ] Không gỡ kernel, nạp cưỡng bức module hoặc hạ cơ chế bảo mật để đạt bài.
- [ ] Kết luận nêu rõ kernel sẽ dùng, mặc định boot hiện tại và phần chưa kiểm thử.

Nếu chỉ có một kernel hoặc không có bản cập nhật phù hợp, biên bản phải ghi **chưa hoàn tất phép diễn tập hai kernel**, dù các bước khảo sát đã làm đúng.

### 9.3. Các suy luận cần tránh

**“Có /boot/vmlinuz-B nên máy đã chạy B.”**  
Chưa đúng. Cần uname sau khi chọn B và reboot.

**“DKMS báo installed nên thiết bị chắc chắn dùng được.”**  
Chưa đủ. Cần đúng kernel đích, khả năng nạp theo chính sách bảo mật và phép thử chức năng.

**“Chọn GOOD thì mọi thứ quay về như snapshot.”**  
Không đúng. Chỉ thay kernel và bộ module của lần boot; userspace và dữ liệu không tự quay lui.

**“NEW không lỗi trong một lần thử nên có thể triển khai đại trà.”**  
Chưa có cơ sở. Biên bản này chỉ xác nhận phạm vi VM và bộ thử đã ghi; triển khai thật cần quy trình thử tải, cửa sổ bảo trì và đường phục hồi riêng.

## 10. Kết luận

Một lượt cập nhật kernel đáng tin cậy có đủ ba bằng chứng: **đúng kernel đang chạy, chức năng thực sự được thử và đường quay lại đã được kiểm chứng**. Giữ kernel dự phòng không chỉ là để lại một tệp cũ trong /boot. Nó cần bộ gói còn nguyên, mục boot sử dụng được và kết quả hoạt động đã biết.

Trong bài này, kết thúc tốt có thể là chấp nhận NEW hoặc tạm dùng GOOD với một lỗi NEW đã được ghi nhận rõ. Điều không được làm là đánh dấu thành công khi chưa boot đúng kernel, chưa thử driver hoặc chưa biết cách quay lại.
