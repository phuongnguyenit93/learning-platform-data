# Giữ kernel dự phòng, chọn kernel trong GRUB và hoàn tác

Một bản cập nhật kernel có thể làm máy không vào được giao diện, mất driver mạng hoặc gặp lỗi với phần cứng cụ thể. Nếu còn một kernel đã hoạt động tốt, bạn có thể chọn lại kernel đó để khôi phục khả năng vận hành và tiếp tục chẩn đoán.

Khả năng hoàn tác cần được chuẩn bị trước khi xảy ra lỗi: giữ đủ gói và tệp của kernel dự phòng, xác nhận nó có trong menu khởi động, biết cách truy cập console và kiểm tra lại sau khi boot. Chỉ có một tên kernel cũ trong cơ sở dữ liệu gói chưa tạo thành phương án phục hồi đã được kiểm chứng.

Bài học dùng Ubuntu cài theo cách thông thường với GRUB 2, lấy Ubuntu 24.04 LTS làm môi trường minh họa. Các release như `6.8.0-90-generic` và `6.8.0-91-generic` là số liệu học tập, không phải phiên bản cần cài trên máy thật.

## 1. Mục tiêu và điều kiện thực hành

Sau bài học, bạn có thể:

- Chọn một kernel đã kiểm chứng làm phương án dự phòng.
- Bảo vệ các gói cần giữ trước thao tác tự dọn dẹp bằng APT.
- Chọn kernel cụ thể trong menu GRUB và xác nhận release thật sự đang chạy.
- Phân biệt chọn thủ công, đổi mặc định lâu dài và chọn cho một lần boot.
- Hoàn tác cấu hình chọn kernel và lập kế hoạch quay lại dòng kernel được cập nhật.

Thực hành thay đổi boot trên máy ảo có console và snapshot là lựa chọn phù hợp. Nếu làm trên máy trạm thật, lưu công việc đang mở và chuẩn bị phương tiện phục hồi. Nếu làm trên máy chủ, cần cửa sổ bảo trì và đường truy cập console như console của nền tảng ảo hóa hoặc quản trị ngoài băng. Một phiên SSH đang hoạt động không cho phép bạn tương tác với GRUB sau khi hệ điều hành dừng.

Không áp dụng máy móc bài này cho container, chroot, WSL hoặc hệ thống dùng chuỗi khởi động khác. Container không chọn kernel riêng qua GRUB; WSL thường nhận kernel từ môi trường WSL. Một số máy cloud hoặc thiết bị chuyên dụng có quy trình chọn kernel do nền tảng quản lý.

Các lệnh `sudo` ở phần thay đổi cấu hình làm biến đổi trạng thái máy thực hành. Chỉ thực hiện nhánh cần dùng; không chạy tuần tự mọi ví dụ chỉ vì chúng xuất hiện trong bài.

## 2. Hoàn tác kernel thực sự thay đổi những gì?

Phân biệt ba thao tác:

| Thao tác | Kết quả | Giới hạn |
|---|---|---|
| Boot vào kernel cũ đã cài | Thay kernel thực thi ở lần khởi động đó. | Không tự hạ cấp mọi gói hay phục hồi dữ liệu ứng dụng. |
| Đổi lựa chọn mặc định trong GRUB | Thay mục sẽ được ưu tiên khi boot theo cấu hình GRUB đó. | Không lập tức thay kernel đang chạy. |
| Khôi phục snapshot hoặc bản sao lưu | Phục hồi những thành phần mà công cụ sao lưu thực sự bao phủ. | Phạm vi phụ thuộc loại snapshot, ổ đĩa và dữ liệu được chọn. |

Ví dụ, máy có hai ảnh kernel, release `90` đã kiểm chứng và release `91` vừa cập nhật. Chọn release `90` có thể giúp tránh lỗi hồi quy ở release `91`, nhưng các gói thư viện, firmware và cấu hình đã cập nhật vẫn có thể giữ nguyên. Nếu nguyên nhân nằm ở phần dùng chung đó, boot kernel cũ chưa chắc khắc phục được.

Kernel dự phòng cũng không đồng nghĩa với kernel an toàn để dùng vô thời hạn. Nó là cầu nối phục hồi trong lúc xác định nguyên nhân và chuẩn bị bản sửa thích hợp.

## 3. Chuẩn bị một kernel dự phòng có thể sử dụng

### 3.1. Chọn theo bằng chứng hoạt động

Một ứng viên tốt đáp ứng các điều kiện:

1. Đã boot thành công trên chính máy hoặc cấu hình tương đương.
2. Nhận được ổ đĩa gốc và các filesystem cần thiết.
3. Có driver mạng, lưu trữ và phần cứng quan trọng.
4. Có ảnh kernel, initramfs và cây module tương ứng.
5. Có mục khởi động phù hợp trong GRUB.
6. Có thông tin ghi nhận lần kiểm chứng gần nhất.

Giữ một kernel mới để thử và ít nhất một kernel đã kiểm chứng là chính sách thực hành hợp lý. Số lượng giữ thực tế còn phụ thuộc dung lượng `/boot`, yêu cầu hỗ trợ và quy định vận hành. Không chọn ngẫu nhiên “bản cũ nhất còn nhìn thấy”.

### 3.2. Thu thập thông tin trước thay đổi

```bash
date -Is
uname -r
cat /etc/os-release
findmnt --target /boot
df -h /boot
df -i /boot
```

`findmnt` cho biết filesystem đang chứa `/boot`; kết quả có thể là filesystem gốc nếu `/boot` không được mount riêng. So sánh với sơ đồ cài đặt thật trước khi ghi cấu hình boot. `df -h` quan sát dung lượng, còn `df -i` quan sát inode.

Liệt kê ảnh kernel và trạng thái gói:

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Abbrev}\t${db:Status-Status}\n' |
  awk -F '\t' '$4 == "installed" && $1 ~ /^linux-image(-unsigned)?-[0-9]/'
```

Bộ lọc lấy các tên ảnh theo phiên bản thường gặp trên Ubuntu. Trạng thái `installed` bao gồm cả gói đang được hold; dòng `rc` chỉ còn cấu hình không được tính là ảnh đã cài. Headers và metapackage như `linux-image-generic` không được tính thêm một ảnh kernel. Các trường trạng thái có trong [tài liệu dpkg-query](https://manpages.debian.org/bookworm/dpkg/dpkg-query.1.en.html).

### 3.3. Kiểm tra bộ tệp của ứng viên

Sau khi chọn đúng release thực tế, gán biến trong Bash. Ví dụ sau chỉ dùng khi release minh họa đúng với máy của bạn:

```bash
fallback_release='6.8.0-90-generic'
printf 'Kernel dự phòng dự kiến: %s\n' "$fallback_release"
ls -l -- "/boot/vmlinuz-$fallback_release"
ls -l -- "/boot/initrd.img-$fallback_release"
ls -ld -- "/lib/modules/$fallback_release"
dpkg-query -S "/boot/vmlinuz-$fallback_release"
```

Một tệp tồn tại không chứng minh toàn bộ bộ khởi động hợp lệ. Kết quả này là bước chuẩn bị, còn boot và kiểm tra chức năng mới xác nhận được phương án dự phòng.

Trên Ubuntu cài thông thường, ảnh và module thuộc các gói kernel theo release. Initramfs thường được công cụ hệ thống sinh ra nên không nhất thiết có ánh xạ sở hữu bằng dpkg. Cách chia module thành `linux-modules` và `linux-modules-extra` phụ thuộc bản Ubuntu và flavor; không yêu cầu cùng một danh sách gói cho mọi bản phát hành. Xem [cách đóng gói kernel Ubuntu](https://ubuntu.com/kernel/docs/reference/ubuntu-kernel-source-packaging/).

Nếu dùng DKMS, cần xác nhận module ngoài cây nguồn đã được xây dựng cho kernel dự phòng. Công cụ sau, khi có sẵn, giúp quan sát trạng thái:

```bash
dkms status
```

Headers chỉ hỗ trợ việc xây module; chúng không thay thế ảnh kernel hoặc chứng minh module đã xây thành công. Với Secure Boot, khả năng xác minh chữ ký ảnh và module cũng có ảnh hưởng. Không coi việc tắt Secure Boot là bước mặc định khi hoàn tác kernel.

### 3.4. Giữ gói cần thiết trước khi dọn tự động

APT phân biệt gói được đánh dấu cài thủ công và gói được cài tự động theo phụ thuộc. Gói tự động không còn được cần đến có thể trở thành ứng viên autoremove. Đánh dấu manual giúp giữ gói khỏi việc loại bỏ vì không còn phụ thuộc; nó không ngăn một lệnh gỡ trực tiếp. Xem [tài liệu apt-mark](https://manpages.debian.org/bookworm/apt/apt-mark.8.en.html).

Trước tiên, xác định chính xác các gói của kernel dự phòng. Với một máy Ubuntu 24.04 sử dụng cách chia gói tương ứng, danh sách có thể là:

```bash
fallback_packages=(
  linux-image-6.8.0-90-generic
  linux-modules-6.8.0-90-generic
  linux-modules-extra-6.8.0-90-generic
)
dpkg-query -W -f='${binary:Package}\t${db:Status-Status}\n' "${fallback_packages[@]}"
apt-mark showmanual "${fallback_packages[@]}"
apt-mark showauto "${fallback_packages[@]}"
```

Đây là mảng Bash chứa tên gói cụ thể, không phải mẫu cho mọi máy. Thay bằng tên thật đã xác nhận; nếu ảnh do gói unsigned quản lý hoặc không có gói modules-extra, sửa danh sách cho đúng. Nếu đầu ra báo thiếu gói hoặc trạng thái chưa hoàn tất, điều tra trước khi tiếp tục.

Khi đã xác nhận danh sách cần giữ:

```bash
sudo apt-mark manual "${fallback_packages[@]}"
apt-mark showmanual "${fallback_packages[@]}"
```

Nếu thiết bị cần module ngoài cây nguồn hoặc gói driver riêng, xác định thêm các gói phải giữ cho phương án đó; không giả định ba gói ví dụ đã bao phủ mọi driver. Giữ headers phù hợp khi quy trình DKMS cần chúng.

Xem trước tác động của việc dọn gói mà không thực hiện:

```bash
apt-get -s autoremove
```

Nếu danh sách mô phỏng chứa thành phần của kernel dự phòng, chưa thực hiện dọn dẹp. Đối chiếu lại trạng thái và phụ thuộc; đừng mặc định một chính sách tự giữ kernel của hệ thống sẽ thay thế kiểm tra này. Ý nghĩa chế độ mô phỏng được mô tả trong [tài liệu apt-get](https://manpages.debian.org/bookworm/apt/apt-get.8).

`apt-mark manual` khác `apt-mark hold`. Giữ một ảnh theo phiên bản không đòi hỏi đóng băng toàn bộ metapackage cập nhật kernel. Không gỡ metapackage hoặc giữ nó vô thời hạn chỉ để duy trì phương án dự phòng, vì điều đó có thể ảnh hưởng đường cập nhật về sau. Ghi lại những gói đã đổi từ auto sang manual để có thể trả lại đúng trạng thái sau khi kết thúc nhu cầu giữ.

## 4. Chọn kernel cũ trực tiếp trong GRUB

Đây là cách dễ quan sát nhất khi máy còn hiện menu GRUB.

1. Mở console của máy rồi khởi động lại trong thời gian đã chuẩn bị.
2. Nếu menu bị ẩn, trên nhiều máy BIOS có thể giữ Shift sau giai đoạn firmware; trên UEFI có thể nhấn Esc đúng thời điểm. Thời điểm và cách firmware xử lý bàn phím có thể khác nhau.
3. Chọn mục tương tự **Advanced options for Ubuntu**.
4. Chọn dòng có đúng release dự phòng, ví dụ **Ubuntu, with Linux 6.8.0-90-generic**.
5. Chọn dòng boot bình thường trước; không chọn dòng có **(recovery mode)** nếu mục tiêu là kiểm tra vận hành đầy đủ.
6. Nhấn Enter và quan sát quá trình khởi động.

Cách vào menu và phân biệt các mục recovery được mô tả trong [hướng dẫn Recovery mode của Ubuntu](https://wiki.ubuntu.com/Recovery_mode). Tên menu thực tế có thể khác do bản phân phối, ngôn ngữ hoặc tùy biến.

Không nhầm **Advanced options** với trình shell `grub>`. Nếu bấm Esc nhiều lần làm rời menu vào shell hoặc máy rơi vào `grub rescue>`, đó là trạng thái khác, cần chẩn đoán chuỗi khởi động. Không nhập các lệnh sửa đĩa ngẫu nhiên.

Việc chọn thủ công thông thường chỉ áp dụng cho lần khởi động đó. Tuy nhiên, nếu cấu hình đã bật `GRUB_SAVEDEFAULT=true` cùng cơ chế saved default, lựa chọn có thể được lưu lại. Vì thế, sau khi vào được hệ thống, kiểm tra cấu hình trước khi cho rằng lần boot sau sẽ quay về như cũ.

### Sau khi vào hệ điều hành

```bash
uname -r
findmnt --target /
ip -brief address
systemctl --failed --no-pager
```

Release phải đúng ứng viên đã chọn. Sau đó kiểm tra chức năng liên quan tới lỗi ban đầu: ví dụ card mạng có địa chỉ phù hợp, kết nối quản trị trở lại, driver đồ họa hoạt động hoặc dịch vụ lưu trữ nhận đủ thiết bị.

Một giao diện đăng nhập xuất hiện chưa đủ chứng minh khôi phục hoàn tất. Lệnh `systemctl --failed` không có unit lỗi cũng không chứng minh mọi dịch vụ nghiệp vụ đều hoạt động; thực hiện phép kiểm tra chức năng của chính ứng dụng cần vận hành.

## 5. Làm rõ đường đi của cấu hình GRUB

Trên Ubuntu dùng GRUB theo cách thông thường:

```text
/etc/default/grub + các script /etc/grub.d/
                       |
                 sudo update-grub
                       |
                /boot/grub/grub.cfg
                       |
                 GRUB khi khởi động
```

Các tệp bổ sung trong `/etc/default/grub.d/` cũng có thể cung cấp hoặc ghi đè giá trị trên một số bản cài. Khi thay đổi không có hiệu lực, kiểm tra cả cấu hình bổ sung và công cụ quản lý cấu hình đang áp dụng trên máy.

`update-grub` tạo lại cấu hình GRUB, thông thường thông qua `grub-mkconfig -o /boot/grub/grub.cfg`. Nó không cài lại kernel và không tự reboot. Xem [tài liệu update-grub](https://manpages.debian.org/bookworm-backports/grub2-common/update-grub.8.en.html).

Không sửa trực tiếp `/boot/grub/grub.cfg` để duy trì lựa chọn mặc định: tệp sinh ra có thể bị ghi lại ở lần cập nhật tiếp theo. Không dùng `grub-install` như một bước đổi kernel mặc định; cài lại bootloader là một tác vụ khác.

### 5.1. Sao lưu và ghi lại trạng thái trước sửa

Trên máy thực hành, tạo thư mục ghi nhận riêng:

```bash
backup_dir="$HOME/kernel-rollback-$(date +%Y%m%d-%H%M%S)"
mkdir -p -- "$backup_dir"
sudo cp -a /etc/default/grub "$backup_dir/grub.default.before"
sudo cp -a /boot/grub/grub.cfg "$backup_dir/grub.cfg.before"
printf 'Thư mục ghi nhận: %s\n' "$backup_dir"
sudo grub-editenv /boot/grub/grubenv list
```

Ghi đường dẫn thư mục và đầu ra grub-editenv vào ghi chú bảo trì, đặc biệt các biến `saved_entry` và `next_entry` nếu có. `grub.cfg.before` dùng đối chiếu; cách hoàn tác cấu hình thông thường là phục hồi đầu vào rồi sinh lại cấu hình.

Biến Bash `backup_dir` không tự tồn tại sau khi reboot hoặc mở phiên shell mới. Phần hoàn tác phải dùng lại đúng đường dẫn đã ghi, không đoán tên thư mục.

Nếu `grubenv` không có ở đường dẫn này hoặc công cụ báo không đọc được, dừng nhánh sử dụng saved/one-time và xác định cấu hình thực tế. Không tạo lại grubenv hoặc xóa nó chỉ để hết thông báo lỗi. Cú pháp `list`, `set`, `unset` thuộc [công cụ grub-editenv](https://manpages.debian.org/unstable/grub2-common/grub-editenv.1.en.html).

### 5.2. Cho menu đủ thời gian xuất hiện

Nếu cần menu hiện rõ trên console, mở:

```bash
sudoedit /etc/default/grub
```

Chỉnh các dòng tương ứng, tránh để nhiều khai báo mâu thuẫn:

```text
GRUB_TIMEOUT_STYLE=menu
GRUB_TIMEOUT=10
```

Giữ các cấu hình không liên quan. Các giá trị này yêu cầu hiển thị menu và chờ theo số giây đã đặt trong cấu hình được tạo. Ý nghĩa tùy chọn timeout và saved default có trong [GNU GRUB Manual, phần cấu hình đơn giản](https://www.gnu.org/software/grub/manual/grub/grub.pdf#page=32).

Kiểm tra cú pháp tệp đầu vào rồi sinh cấu hình:

```bash
sudo sh -n /etc/default/grub
sudo update-grub
sudo grub-script-check /boot/grub/grub.cfg
```

Nếu một bước lỗi, không tiếp tục sang reboot theo giả định thay đổi đã hoàn tất. Đọc thông báo và khôi phục đầu vào nếu cần. `grub-script-check` chỉ kiểm tra cú pháp script GRUB, không kiểm chứng ổ đĩa, initramfs hay khả năng boot thực tế; xem [tài liệu grub-script-check](https://manpages.debian.org/unstable/grub-common/grub-script-check.1.en.html).

## 6. Nhận diện đúng mục kernel trong menu

Đọc các dòng khai báo menu trong cấu hình đã sinh:

```bash
sudo awk '/^[[:space:]]*(submenu|menuentry) / { print }' /boot/grub/grub.cfg
```

Đây là cách hiển thị dòng để đọc thủ công, không phải trình phân tích đầy đủ cấu trúc GRUB. Không chạy đầu ra như lệnh shell.

Thông thường bạn sẽ gặp một mục cấp cao cho Ubuntu, một submenu Advanced options và các mục từng release bên trong. Với mục nằm trong submenu, cần biểu diễn cả đường đi:

```text
TÊN_SUBMENU>TÊN_MỤC_KERNEL
```

Ví dụ đường đi theo tiêu đề:

```text
Advanced options for Ubuntu>Ubuntu, with Linux 6.8.0-90-generic
```

GRUB còn chấp nhận đường đi theo ID. Dạng minh họa:

```text
ID_SUBMENU_THỰC_TẾ>ID_MỤC_KERNEL_THỰC_TẾ
```

Chép nguyên ID từ cấu hình của chính máy; không dùng UUID hoặc ID của máy khác. ID thường phù hợp hơn tiêu đề khi tiêu đề có thể đổi, nhưng ID của một release đã bị gỡ cũng không còn là đích hợp lệ.

Các phần được nối bằng `>`, không tự thêm khoảng trắng quanh dấu phân cách. Nếu tiêu đề gốc có khoảng trắng, vẫn giữ nguyên khoảng trắng bên trong tiêu đề. Cơ chế nhận diện theo chỉ số, tiêu đề, ID và đường dẫn submenu được mô tả trong [GNU GRUB Manual, biến default](https://www.gnu.org/software/grub/manual/grub/html_node/default.html).

Tránh chọn mặc định bằng vị trí như `1>2` trong quy trình bảo trì dài hạn: thứ tự có thể đổi khi thêm hoặc gỡ kernel. Đừng nhầm mục boot bình thường với mục recovery của cùng release.

## 7. Đặt kernel dự phòng làm mặc định trong thời gian xử lý lỗi

Chỉ làm sau khi kernel dự phòng đã boot thành công và kiểm tra được các chức năng cần thiết. Đây là thay đổi có hiệu lực qua nhiều lần boot, cho tới khi bạn đổi lại hoặc đích không còn tồn tại.

Có hai cách cấu hình. Chọn một cách phù hợp, không trộn giá trị fixed và saved rồi kỳ vọng cả hai cùng điều khiển mặc định.

### Cách A — Đặt đường đi cố định trong /etc/default/grub

Trong tệp đã sao lưu, dùng đường đi đúng của máy. Ví dụ theo tiêu đề:

```text
GRUB_DEFAULT="Advanced options for Ubuntu>Ubuntu, with Linux 6.8.0-90-generic"
GRUB_SAVEDEFAULT=false
```

Có thể thay chuỗi trong dấu nháy bằng đường đi theo ID đã xác nhận. Sau khi lưu, chạy lại:

```bash
sudo sh -n /etc/default/grub
sudo update-grub
sudo grub-script-check /boot/grub/grub.cfg
```

Đọc lại các dòng menu để chắc đích vẫn tồn tại. Kiểm tra grubenv; nếu có `next_entry` từ một thử nghiệm trước, nó có thể chi phối lần boot tới. Chỉ khi bạn muốn hủy lựa chọn một lần đó, thực hiện thao tác hủy ở mục 8.

Cách A thuận tiện khi muốn nhìn trực tiếp kernel mặc định trong tệp cấu hình, nhưng phải sửa và sinh lại cấu hình khi đổi đích.

### Cách B — Dùng saved default

Trong `/etc/default/grub`, cấu hình:

```text
GRUB_DEFAULT=saved
GRUB_SAVEDEFAULT=false
```

Sau đó kiểm tra cú pháp và chạy `sudo update-grub` như trên. `GRUB_SAVEDEFAULT=false` ở quy trình này nhằm tránh tự động đổi mặc định mỗi khi ai đó chọn một mục khác.

Gán đường đi thật đã đối chiếu. Ví dụ theo tiêu đề:

```bash
fallback_entry='Advanced options for Ubuntu>Ubuntu, with Linux 6.8.0-90-generic'
sudo grub-set-default "$fallback_entry"
sudo grub-editenv /boot/grub/grubenv list
```

Bạn cần thấy `saved_entry` khớp đích mong muốn. `grub-set-default` ghi lựa chọn đã lưu và yêu cầu `GRUB_DEFAULT=saved` trong cấu hình; xem [tài liệu grub-set-default](https://manpages.debian.org/bookworm/grub2-common/grub-set-default.8.en.html).

Lệnh không khởi động lại máy và không thay kernel đang thực thi. Sau khi đã cập nhật cấu hình cho chế độ saved, thay saved entry bằng công cụ này không phải là cài lại kernel. Dù vậy, vẫn phải xác nhận mục đó còn tồn tại trong cấu hình đang được GRUB sử dụng.

Không bật `GRUB_SAVEDEFAULT=true` như một điều kiện bắt buộc cho saved default. Tùy chọn tự lưu lựa chọn và thao tác chủ động `grub-set-default` giải quyết hai nhu cầu khác nhau.

Với cả hai cách, chỉ reboot khi đã xác nhận console và bộ tệp boot. Sau khi vào hệ thống, chạy `uname -r` và kiểm tra chức năng như mục 4.

## 8. Thử một kernel cho lần boot kế tiếp

Nhánh này phù hợp khi đã có kernel tốt làm mặc định theo cách B, và muốn thử kernel khác mà không đổi mặc định đã lưu.

### 8.1. Chuẩn bị đích thử

Trước khi thực hiện, cần:

- `GRUB_DEFAULT=saved` đã được áp dụng vào cấu hình sinh ra.
- `saved_entry` đang trỏ tới kernel dự phòng đã kiểm chứng.
- Mục thử tồn tại, có đủ bộ tệp và đúng flavor.
- Console truy cập được; có kế hoạch nếu máy không quay lại mạng.
- Khả năng dùng environment block của GRUB đã được xác minh cho cấu hình lưu trữ này.

Ví dụ kernel dự phòng là release `90`, kernel thử là release `91`:

```bash
trial_entry='Advanced options for Ubuntu>Ubuntu, with Linux 6.8.0-91-generic'
sudo grub-reboot "$trial_entry"
sudo grub-editenv /boot/grub/grubenv list
```

Đối chiếu `next_entry` với đích thử và `saved_entry` với đích dự phòng. Nếu dùng ID, biến phải chứa đường đi theo ID thật. Dấu nháy quanh biến giữ cả chuỗi làm một đối số và tránh để shell hiểu `>` thành chuyển hướng đầu ra.

`grub-reboot` đặt đích cho lần boot tới; nó không tự reboot. Cơ chế này có giới hạn khi GRUB không ghi được environment block lúc boot, chẳng hạn một số bố trí LVM hoặc MDRAID: đích dự kiến dùng một lần có thể còn được giữ cho những lần sau. Xem [tài liệu grub-reboot](https://manpages.debian.org/bookworm-backports/grub2-common/grub-reboot.8.en.html).

Sau khi mọi kiểm tra đã đạt và tới thời gian thử:

```bash
sudo reboot
```

Sau khi máy lên, chạy:

```bash
uname -r
sudo grub-editenv /boot/grub/grubenv list
systemctl --failed --no-pager
```

Ngoài việc kernel đúng release thử, kiểm tra các chức năng cần thiết. Với cơ chế one-time hoạt động bình thường, `next_entry` đã được tiêu thụ, còn mặc định lưu vẫn là kernel dự phòng. Nếu biến vẫn còn hoặc có lỗi environment block, chưa coi nhánh thử một lần đã vận hành đúng.

### 8.2. Hủy đích thử trước khi reboot

Nếu chưa reboot và quyết định hủy lần thử đã đặt:

```bash
sudo grub-editenv /boot/grub/grubenv unset next_entry
sudo grub-editenv /boot/grub/grubenv list
```

Chỉ xóa biến lựa chọn một lần của lần thử này, không xóa toàn bộ grubenv. Nếu có quy trình khác cũng quản lý đích boot, đối chiếu ghi nhận trước đó trước khi thay đổi.

### 8.3. One-time không phải cơ chế tự cứu khi máy treo

Không có bảo đảm tự động reboot chỉ vì kernel thử treo hoặc mất mạng. Cơ chế chọn một lần xử lý lựa chọn menu, không kiểm tra sức khỏe ứng dụng. Một máy treo có thể vẫn cần thao tác qua console hoặc nguồn theo quy trình vận hành.

Khả năng ghi environment block phụ thuộc bố trí lưu trữ và cách GRUB truy cập đĩa; không chỉ phụ thuộc việc lệnh trên hệ điều hành trả thành công. Xem phần [environment block trong GNU GRUB Manual](https://www.gnu.org/software/grub/manual/grub/grub.pdf#page=80). Nếu chưa xác minh được, ưu tiên chọn thủ công trên console thay vì dựa vào giả định tự quay về.

## 9. Quy trình hoàn tác khi kernel mới gặp lỗi

### 9.1. Khôi phục khả năng vận hành

Nếu kernel thử không boot được hoặc mất chức năng cần thiết:

1. Dùng console để ghi nhận thông báo lỗi và release đang được thử nếu nhìn thấy.
2. Khởi động lại theo quy trình của môi trường, vào Advanced options.
3. Chọn kernel dự phòng ở chế độ bình thường.
4. Sau khi đăng nhập, xác nhận bằng `uname -r`.
5. Kiểm tra mạng, lưu trữ, driver và ứng dụng liên quan.
6. Xem trạng thái GRUB; hủy `next_entry` còn sót của lần thử nếu cần.
7. Nếu lỗi chưa xử lý xong, đặt kernel đã kiểm chứng làm mặc định bằng một trong hai cách ở mục 7.

Không gỡ ngay kernel mới trong lúc đang phục hồi. Giữ nó để đối chiếu thông tin và điều tra, trừ khi có kế hoạch xử lý riêng đã xác nhận. Việc chọn kernel dự phòng không đòi hỏi xóa kernel lỗi.

Nếu cả kernel dự phòng cũng lỗi, xem lại phần dùng chung như firmware, cấu hình, initramfs, driver ngoài cây nguồn hoặc filesystem. Không tiếp tục chọn ngẫu nhiên nhiều mục rồi coi mọi lỗi đều do release mới.

### 9.2. Thu thập bằng chứng sau khi phục hồi

```bash
uname -r
journalctl --list-boots
journalctl -k -b --no-pager -p warning
```

Nếu journal có lưu lần boot thử, chọn đúng lần đó từ danh sách để đọc. Chẳng hạn:

```bash
journalctl -k -b -1 --no-pager
```

`-1` chỉ có nghĩa lần boot trước lần hiện tại trong journal, không tự động có nghĩa “lần kernel mới bị lỗi”. Đối chiếu thời điểm và dòng nhận diện kernel. Một lần boot thất bại rất sớm có thể chưa ghi được journal; không có log không chứng minh không có lỗi.

Ghi lại triệu chứng có thể tái hiện: driver nào không hoạt động, thiết bị nào không được nhận, dịch vụ nào bị ảnh hưởng, và khác biệt khi boot kernel dự phòng. Cách ghi này giúp phân biệt hồi quy kernel với một thay đổi diễn ra đồng thời.

### 9.3. Khi không vào được menu hoặc không có kernel dự phòng

Nếu GRUB không tải được cấu hình, không hiện kernel cần dùng hoặc cả hai kernel đều không khởi động, quy trình chọn kernel thông thường đã không còn đủ. Chuyển sang phương tiện cứu hộ hoặc quy trình phục hồi của nền tảng, giữ nguyên dữ liệu để xác định đúng đĩa và mount trước khi sửa.

Không lấy bài này làm hướng dẫn cài lại GRUB, sửa phân vùng, giải mã ổ hoặc khôi phục filesystem. Đó là các nhánh xử lý cần dữ kiện riêng. Việc chuẩn bị console, bản sao lưu và kernel dự phòng trước bảo trì giúp giảm khả năng phải đi tới nhánh này.

## 10. Hoàn tác thay đổi cấu hình và kết thúc giai đoạn dự phòng

Có hai thời điểm khác nhau: quay về kernel tốt để vận hành, và quay lại chính sách cập nhật bình thường sau khi lỗi đã được giải quyết.

### 10.1. Phục hồi cấu hình chọn kernel trước bài thực hành

Trước hết đọc lại bản ghi để biết bạn đã đổi gì: timeout, `GRUB_DEFAULT`, `GRUB_SAVEDEFAULT`, saved entry và dấu manual của gói.

Nếu chỉ có thay đổi của bài này từ lúc sao lưu, có thể phục hồi tệp đầu vào. Gán lại `backup_dir` bằng đường dẫn thật đã lưu, rồi:

```bash
sudo diff -u "$backup_dir/grub.default.before" /etc/default/grub
sudo cp -a "$backup_dir/grub.default.before" /etc/default/grub
sudo sh -n /etc/default/grub
sudo update-grub
sudo grub-script-check /boot/grub/grub.cfg
```

`diff` trả mã khác 0 khi có khác biệt là bình thường; đọc khác biệt trước khi chép lại. Nếu có thay đổi hợp lệ của người khác kể từ lúc sao lưu, dùng `sudoedit` để hoàn tác riêng các dòng của mình, không ghi đè toàn bộ tệp.

Phục hồi `/etc/default/grub` không tự hoàn tác các biến đã ghi vào grubenv:

- Hủy `next_entry` do lần thử này đặt nếu vẫn còn.
- Nếu cấu hình trước đó dùng saved default, khôi phục `saved_entry` bằng đường đi trước đó đã ghi và còn tồn tại, thông qua `grub-set-default`.
- Không chép đè hoặc xóa toàn bộ grubenv để xử lý một biến, vì trong đó có thể còn trạng thái khác.

Nếu chính sách cũ chọn mục đầu bằng `GRUB_DEFAULT=0`, việc phục hồi chính sách đó không bảo đảm mục đầu luôn là một release cụ thể trong tương lai. Đọc lại cấu hình sinh ra và kiểm chứng bằng lần boot có giám sát.

### 10.2. Trả dấu manual về đúng phạm vi ban đầu

Không phải mọi gói trong danh sách giữ đều vốn là auto. Chỉ trả về auto những gói bạn đã ghi nhận là auto trước bài và hiện không còn cần giữ cố định.

Ví dụ cú pháp cho một gói đã được xác nhận:

```bash
sudo apt-mark auto TEN_GOI_DA_XAC_NHAN
apt-get -s autoremove
```

`TEN_GOI_DA_XAC_NHAN` là chỗ cần thay bằng tên thật, không phải tên gói để chạy nguyên văn. Nếu kernel đó vẫn là phương án dự phòng đang cần, tiếp tục giữ nó. Sau khi bỏ manual, kiểm tra lại mô phỏng; gói có thể trở thành ứng viên bị dọn.

Bài này không yêu cầu thực hiện autoremove hoặc purge kernel. Việc dọn thật cần chính sách lưu giữ và danh sách gói cụ thể, không dùng wildcard rộng để gỡ hàng loạt.

### 10.3. Quay lại kernel đã được sửa và tiếp tục cập nhật

Khi có ứng viên phù hợp từ nguồn hỗ trợ của Ubuntu hoặc nền tảng đang sử dụng:

1. Xác nhận gói và bộ tệp của ứng viên hoàn chỉnh.
2. Giữ nguyên kernel dự phòng đã kiểm chứng.
3. Thử ứng viên qua console hoặc cơ chế một lần đã xác minh.
4. Kiểm tra chức năng và thời gian vận hành cần thiết.
5. Sau khi đạt yêu cầu, đổi mặc định về chính sách mong muốn.
6. Cập nhật ghi nhận kernel nào đang làm phương án dự phòng.

Đặt một kernel cũ làm mặc định lâu dài có thể khiến máy tiếp tục chạy bản cũ dù các ảnh mới vẫn được cài. Theo dõi riêng trạng thái “đã cài” và “đang chạy”; đừng dùng sự thành công của APT để kết luận kernel mới đã phục vụ máy.

## 11. Bài thực hành có giám sát trên máy ảo

### Dữ kiện và yêu cầu

Máy ảo Ubuntu dùng GRUB, có console và hai kernel hoàn chỉnh:

- **A**: kernel đã kiểm chứng, dùng làm dự phòng.
- **B**: kernel cần thử, có release khác A.

Ghi release thực tế thay cho A/B; không cài các số phiên bản minh họa chỉ để khớp bài. Nếu mới có một kernel, hoàn thành phần kiểm kê và chuẩn bị; chưa thực hiện chuỗi thử hai kernel.

Mục tiêu là chứng minh được đường quay về, không tạo ra lỗi. Không cố tình xóa initramfs, sửa UUID hoặc làm hỏng một kernel để thử phục hồi.

### Trình tự

1. Chụp snapshot theo công cụ của máy ảo, kiểm tra phạm vi các đĩa được bao phủ, mở console và ghi đường phục hồi.
2. Thu thập release hiện tại, gói ảnh, tệp boot, cây module, mount và dung lượng.
3. Xác nhận gói cần giữ cho A, ghi trạng thái auto/manual rồi đánh dấu manual đúng phạm vi.
4. Boot thủ công vào A; xác nhận `uname -r` và chức năng cần dùng.
5. Sao lưu cấu hình; thiết lập saved default rõ ràng, không tự lưu mọi lựa chọn; đặt saved entry là A.
6. Đặt one-time entry là B, đọc lại trạng thái, rồi reboot có giám sát.
7. Nếu B hoạt động, ghi release và kết quả kiểm tra; kiểm tra next entry đã được xử lý. Nếu B lỗi, dùng console chọn A và ghi lại nhánh phục hồi.
8. Khi cơ chế một lần đã được xác minh hoạt động, một lần reboot có giám sát tiếp theo phải quay về A theo saved default. Xác nhận lại release thực tế.
9. Hủy mọi lựa chọn một lần còn sót, phục hồi cấu hình của bài nếu mục tiêu chỉ là diễn tập; giữ hoặc trả dấu manual theo kế hoạch.
10. Ghi nhận trạng thái cuối cùng và kernel mặc định mong muốn.

Nếu gặp lỗi ở bước nào, dừng ở trạng thái có thể khôi phục và ghi lại bằng chứng. Không tiếp tục nhánh reboot tự động chỉ để hoàn thành đủ số bước.

### Mẫu ghi nhận

| Mốc | Release thực tế từ uname | Lựa chọn GRUB đã đặt | Kiểm tra chức năng | Kết quả |
|---|---|---|---|---|
| Trước diễn tập | Điền từ máy | Ghi chính sách ban đầu | Mạng, đĩa, dịch vụ cần thiết | Đạt/chưa đạt |
| Boot thủ công vào A | Điền từ máy | Chọn A trên console | Cùng bộ kiểm tra | Đạt/chưa đạt |
| Thử một lần B | Điền từ máy | saved=A, next=B trước reboot | Cùng bộ kiểm tra | Đạt/lỗi và triệu chứng |
| Quay về A | Điền từ máy | Xác nhận saved entry và next entry | Cùng bộ kiểm tra | Đạt/chưa đạt |
| Kết thúc | Điền từ máy | Ghi cấu hình cuối cùng | Kiểm tra cần thiết | Còn việc gì chưa xử lý |

Không ghi “A” hoặc “B” thay cho release trong báo cáo cuối. Mỗi dòng phải phản ánh một lần quan sát thật, không điền sẵn rằng sẽ đạt.

## 12. Tình huống chẩn đoán

### Tình huống 1 — Kernel mới đã cài nhưng máy vẫn chạy kernel cũ

```text
uname -r                         6.8.0-90-generic
dpkg: linux-image-6.8.0-91-generic installed
GRUB menu: có mục 90 và 91
```

Kết luận: ảnh 91 đã được dpkg ghi nhận và có mục menu, nhưng kernel đang chạy vẫn là 90. Kiểm tra có thể chưa reboot, menu mặc định vẫn chọn 90 hoặc lần boot trước đã chọn mục cũ. Không gỡ 90 chỉ vì 91 có số lớn hơn.

### Tình huống 2 — Chỉ còn headers của kernel cũ

Headers giúp biên dịch module nhưng không phải ảnh boot. Nếu thiếu `linux-image`, `initrd` hoặc cây module của release, chưa coi đó là kernel dự phòng. Kiểm tra lại gói ảnh và tệp trước khi đưa vào chính sách giữ.

### Tình huống 3 — Gói kernel dự phòng bị đánh dấu auto

`apt-mark showauto` hiển thị gói ảnh hoặc modules của kernel dự phòng. Đây là tín hiệu cần xem xét, không phải bằng chứng APT sẽ gỡ ngay. Xác nhận phụ thuộc và đánh dấu manual đúng gói cần giữ; sau đó dùng `apt-get -s autoremove` để xem tác động. Không chạy autoremove trong lúc chỉ đang phân tích.

### Tình huống 4 — Đặt `GRUB_DEFAULT=saved` nhưng lần boot vẫn vào kernel khác

Các khả năng gồm chưa chạy `update-grub`, đích saved không khớp menu hiện tại, còn `next_entry` từ một thử nghiệm cũ, GRUB đang đọc filesystem hoặc cấu hình khác, environment block không ghi được, hoặc máy không dùng GRUB làm bootloader thực tế. Đọc lại `/etc/default/grub`, `/boot/grub/grub.cfg`, `grub-editenv list` và cấu hình firmware trong phạm vi được phép. Không đặt lại liên tục nhiều lệnh khiến trạng thái khó truy vết.

### Tình huống 5 — `grub-reboot` đặt mục một lần nhưng vẫn lặp lại ở lần sau

GRUB có thể không ghi được environment block hoặc entry được chỉ định không được tiêu thụ như dự kiến. Đọc `next_entry` sau boot, xem thông báo lệnh trước và kiểm tra giới hạn bố trí lưu trữ. Nếu cần phục hồi an toàn, chọn thủ công kernel dự phòng từ console. Không xóa toàn bộ grubenv để “đặt lại”.

### Tình huống 6 — Boot kernel cũ nhưng lỗi vẫn còn

Nếu kernel cũ vẫn lỗi, nguyên nhân có thể nằm ở firmware, cấu hình chung, initramfs, driver DKMS dùng chung, filesystem, dữ liệu ứng dụng hoặc thay đổi không liên quan kernel. So sánh log và trạng thái dịch vụ giữa hai lần boot; không quy lỗi cho kernel chỉ vì nó là thay đổi gần đây.

### Tình huống 7 — Kernel dự phòng biến mất khỏi menu

Có thể gói ảnh hoặc initramfs đã bị dọn, `/boot` chưa mount đúng, cấu hình GRUB chưa được sinh lại, hoặc script lọc menu đang ẩn mục. Kiểm tra trạng thái gói, tệp `/boot`, `findmnt --target /boot`, cấu hình GRUB và đầu ra `update-grub` ở chế độ đọc nhật ký. Không tự tạo menuentry trỏ tới tệp chưa kiểm chứng.

## 13. Bài tập và đáp án

### Bài 1 — Phân biệt ba thao tác

Máy đang chạy release 91. Người quản trị đặt `GRUB_DEFAULT=saved`, chạy `update-grub` thành công rồi dùng `grub-set-default` tới release 90, nhưng chưa reboot.

Điều gì đã thay đổi? Điều gì chưa thay đổi?

**Đáp án:** Cấu hình đã chuyển sang dùng mặc định được lưu; `grub-set-default` ghi lựa chọn mặc định đó là release 90. Kernel đang thực thi vẫn là release 91 cho tới khi reboot thành công vào 90. Không có gói nào tự bị hạ cấp và không có dữ liệu ứng dụng nào tự phục hồi.

### Bài 2 — One-time entry

`saved_entry` là release A. Trước reboot, `grub-editenv list` cho thấy `next_entry` là release B. Sau reboot, `uname -r` là B nhưng `next_entry` vẫn còn B.

Nêu hai khả năng và cách xử lý.

**Đáp án:** Có thể environment block không ghi hoặc không được tiêu thụ do giới hạn bố trí lưu trữ; cũng có thể entry/configuration không đi qua cơ chế one-time như giả định. Xác nhận đầu ra và lỗi của grub-reboot, đọc cấu hình và chọn A thủ công qua console nếu cần. Chỉ hủy `next_entry` sau khi xác định nó thuộc thử nghiệm này; không xóa cả grubenv.

### Bài 3 — Bảo vệ gói

Gói ảnh dự phòng đang ở trạng thái installed và auto. Một đồng nghiệp đề nghị chạy `apt-mark hold linux-image-...` rồi `apt autoremove`.

Tại sao trình tự này chưa đủ an toàn?

**Đáp án:** Hold ngăn một số hành động APT tự động nhưng không thay thế kiểm tra bộ tệp, phụ thuộc và chính sách giữ kernel. `autoremove` vẫn là hành động thay đổi có thể loại bỏ thành phần khác; cần mô phỏng bằng `apt-get -s autoremove`, xác nhận danh sách và không chạy trong bài kiểm kê. Nếu mục tiêu chỉ là tránh dọn do thiếu phụ thuộc, đánh dấu manual đúng phạm vi có thể phù hợp hơn, nhưng vẫn ghi trạng thái ban đầu.

### Bài 4 — Không có tệp vmlinuz

`uname -r` là release A, nhưng `/boot/vmlinuz-A` không tồn tại. Nêu ba khả năng và bước đầu tiên.

**Đáp án:** `/boot` riêng có thể chưa mount; kernel có thể do host, WSL hoặc cách đóng gói ngoài dpkg cung cấp; ảnh có thể bị gỡ sau khi kernel đã được nạp vào bộ nhớ. Kiểm tra `findmnt --target /boot`, gán `running_release=$(uname -r)` rồi truy vấn `dpkg-query -S "/boot/vmlinuz-$running_release"`, đồng thời xác định môi trường trước khi sửa hoặc reboot.

### Bài 5 — Mặc định và Candidate

APT Candidate của metapackage trỏ tới kernel 92, `saved_entry` trỏ kernel 90, `uname -r` là 91.

Có thể kết luận gì?

**Đáp án:** Candidate là lựa chọn của cache APT; saved entry là trạng thái GRUB đã lưu; uname là kernel đang chạy. Ba giá trị ở ba lớp khác nhau. Chưa biết kernel nào sẽ boot tiếp nếu còn `next_entry`, cấu hình khác, firmware hoặc thao tác thủ công; cần kiểm tra menu và grubenv đầy đủ.

### Bài 6 — Hoàn tác riêng thay đổi của mình

Bạn đã thêm `GRUB_TIMEOUT=10`, nhưng đồng nghiệp sau đó thêm biến timeout khác và cập nhật cấu hình. Bản sao lưu cũ có giá trị ban đầu.

Bạn nên làm gì?

**Đáp án:** Dùng `diff` để xem thay đổi, xác định dòng do mình thêm và hoàn tác riêng dòng đó bằng `sudoedit`. Không chép đè cả tệp sao lưu lên tệp hiện tại vì có thể xóa thay đổi hợp lệ của đồng nghiệp. Sinh lại cấu hình, kiểm tra cú pháp và ghi lại kết quả.

## 14. Tiêu chí hoàn thành

Bạn hoàn thành bài khi có thể:

- Chọn một kernel dự phòng dựa trên bằng chứng boot và chức năng, không chỉ dựa vào số phiên bản.
- Xác nhận ảnh, initramfs, cây module, gói và mount `/boot` của kernel dự phòng.
- Phân biệt trạng thái auto/manual/hold của gói và xem trước tác động của autoremove.
- Vào menu Advanced options và chọn đúng mục kernel bình thường.
- Xác nhận release sau boot bằng `uname -r` và kiểm tra chức năng thiết yếu.
- Giải thích vai trò của `GRUB_DEFAULT`, `GRUB_SAVEDEFAULT`, `saved_entry` và `next_entry`.
- Dùng `grub-set-default` cho mặc định đã lưu và `grub-reboot` cho một lần thử, đồng thời biết giới hạn environment block.
- Kiểm tra `grub.cfg` bằng `grub-script-check` sau khi sinh cấu hình.
- Hủy one-time entry có mục tiêu, khôi phục cấu hình của mình mà không ghi đè thay đổi của người khác.
- Sau khi hoàn tác, phân biệt kernel đang chạy, kernel mặc định và gói còn cài.
- Ghi bằng chứng, triệu chứng và giới hạn truy cập cho từng lần boot.

Bản ghi cuối nên nêu rõ release đang chạy, mục GRUB đã chọn, trạng thái `saved_entry/next_entry`, kết quả chức năng, gói dự phòng đã giữ và việc còn lại. Không gọi một kernel là “đã hoàn tác hoàn toàn” nếu chỉ mới chọn lại mục boot.
