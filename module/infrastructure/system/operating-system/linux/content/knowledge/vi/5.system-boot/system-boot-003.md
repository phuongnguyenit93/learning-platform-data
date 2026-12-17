# Cấu trúc GRUB, menu khởi động và lựa chọn hệ điều hành

Khi máy có nhiều kernel hoặc nhiều hệ điều hành, GRUB cung cấp một điểm lựa chọn trước khi kernel bắt đầu chạy. Hiểu menu thôi chưa đủ: người quản trị cần biết menu được tạo từ đâu, mục nào nạp kernel Linux và mục nào chuyển điều khiển sang bootloader khác.

Bài học thuộc chương Khởi động hệ thống, lấy Ubuntu cài theo cách thông thường có GRUB làm môi trường. Mục tiêu là đọc cấu trúc, chọn mục khởi động đúng và thực hiện một thay đổi menu nhỏ có thể kiểm chứng trên VM lab. Các môi trường dùng bootloader khác, container hoặc một số ảnh cloud có đường boot riêng không được mặc định có cùng cấu trúc.

## 1. GRUB nằm ở đâu trong quá trình boot?

GRUB là bootloader và boot manager: nó tìm thành phần cần khởi động, nhận lựa chọn hoặc sử dụng lựa chọn mặc định, rồi nạp kernel hoặc chuyển điều khiển sang một bootloader khác.

### UEFI với chuỗi Ubuntu phổ biến

```text
Firmware UEFI
    -> boot entry trỏ đến tệp trên EFI System Partition
    -> shim trong cấu hình Ubuntu thường dùng
    -> GRUB
    -> kernel Linux cùng initramfs
    -> môi trường khởi tạo và hệ thống Ubuntu
```

Khi Secure Boot được dùng, các chặng có cơ chế xác minh tương ứng. Không nên mô tả việc chọn một mục GRUB là tự vượt qua các kiểm tra chữ ký. [Tài liệu UEFI Secure Boot của Ubuntu](https://documentation.ubuntu.com/security/security-features/platform-protections/secure-boot/) giải thích vai trò shim, GRUB và kernel.

### Legacy BIOS

Firmware chuyển điều khiển qua mã khởi động trên thiết bị đã chọn, rồi các thành phần GRUB tiếp tục tìm cấu hình và nạp hệ thống. Vị trí mã khởi động khác UEFI; không cài một gói hoặc chạy một lệnh cài bootloader mà bỏ qua boot mode thật.

Trong cả hai mô hình, khi kernel đã nhận điều khiển thì các lỗi về mount root, initramfs hay service thuộc những chặng tiếp theo. GRUB là một phần chuỗi, không phải tên chung cho mọi lỗi lúc bật máy.

## 2. Menu firmware khác menu GRUB

| Thành phần | Lựa chọn điển hình | Quyết định |
| --- | --- | --- |
| Firmware boot menu | Ổ đĩa, USB, `ubuntu`, Windows Boot Manager | Firmware sẽ khởi động chương trình hoặc thiết bị nào |
| GRUB menu | Ubuntu, Advanced options, một hệ điều hành khác | GRUB nạp kernel/entry nào hoặc chainload bootloader nào |
| Menu recovery của Ubuntu | Các thao tác phục hồi sau khi kernel/recovery khởi động | Công việc ở một môi trường phục hồi, không còn là menu GRUB chính |
| Màn hình đăng nhập | Tài khoản người dùng | Phiên sử dụng sau boot |

Máy boot thẳng Windows có thể là firmware chọn Windows Boot Manager trước, chứ chưa chứng minh GRUB không có mục Windows. Ngược lại, mở được GRUB rồi không thấy Windows là một câu hỏi về menu/phát hiện mục, không nhất thiết về thứ tự boot firmware.

Tên boot entry UEFI và tên menuentry trong GRUB là hai danh sách khác nhau. Không xóa boot entry firmware chỉ vì muốn rút ngắn menu GRUB.

## 3. Các thành phần tạo nên GRUB trên Ubuntu

| Thành phần | Vai trò | Cách quản trị phù hợp |
| --- | --- | --- |
| `/etc/default/grub` | Giá trị đầu vào như default entry, timeout, tham số kernel | Sửa có mục tiêu rồi sinh lại cấu hình |
| `/etc/default/grub.d/*.cfg`, nếu hệ có dùng | Các phần cấu hình bổ sung có thể ảnh hưởng giá trị hiệu lực | Đọc để phát hiện giá trị được đặt lại; không mặc định thư mục luôn giống nhau |
| `/etc/grub.d/` | Các script góp phần tạo menu và cấu hình | Đọc nguồn tương ứng; thay đổi tùy chỉnh cần quản lý rõ |
| `/boot/grub/grub.cfg` | Cấu hình được sinh, chứa menuentry/submenu và lệnh boot | Đọc để kiểm tra; không sửa trực tiếp như cách cấu hình bền vững thông thường |
| `/boot/grub/grubenv` | Environment block cho một số trạng thái/lựa chọn lưu lại | Dùng công cụ hỗ trợ; không sửa như văn bản tùy ý |
| Các tệp GRUB và mô-đun theo nền tảng | Mã giúp GRUB đọc filesystem và cung cấp chức năng | Do gói và quy trình cài/cập nhật quản lý |
| Tệp EFI trên ESP ở hệ UEFI | Điểm firmware/shim/GRUB tìm thấy khi boot | Phân biệt với cấu hình lớn trong `/boot/grub` |

[Tài liệu About GRUB2 của Ubuntu](https://ubuntu.com/os/docs/latest/explanation/system-management/boot-process/about-grub2/) mô tả việc sinh `grub.cfg` từ các đầu vào của bản phân phối.

Một số bố cục UEFI có một `grub.cfg` nhỏ trên ESP chỉ để định vị cấu hình chính. Không suy rằng mọi tệp tên `grub.cfg` có cùng vai trò hoặc chỉ cần sửa một tệp tìm thấy đầu tiên.

### Vì sao không sửa trực tiếp cấu hình được sinh?

Cập nhật kernel, package GRUB hoặc chạy công cụ sinh menu có thể thay nội dung `grub.cfg`. Một sửa tay trong tệp đó có thể bị ghi đè và không được ghi nhận ở nguồn cấu hình.

Ngoài ra, cú pháp `grub.cfg` là ngôn ngữ lệnh GRUB, còn `/etc/default/grub` được công cụ sinh đọc theo quy tắc shell. Chúng không phải hai tệp có thể hoán đổi nguyên nội dung.

### Hai công việc khác nhau

| Công việc | Công cụ thường gặp trên Ubuntu | Ý nghĩa |
| --- | --- | --- |
| Sinh lại menu/cấu hình | `update-grub` | Cập nhật cấu hình từ nguồn và các thành phần được tìm thấy |
| Cài các thành phần bootloader vào đích boot | `grub-install` trong những quy trình phù hợp | Thay thành phần boot theo nền tảng/đĩa/ESP được chỉ định |

Không chạy `grub-install /dev/sda` chỉ vì menu thiếu một kernel. Lệnh cài bootloader cần biết đĩa, boot mode và đích thật; trong nhiều trường hợp cấu hình menu chỉ cần kiểm tra nguồn, gói kernel và `update-grub`.

## 4. Cấu trúc menuentry và submenu

Một menu Ubuntu có thể có dạng:

```text
Ubuntu
Advanced options for Ubuntu
    Ubuntu, with Linux <kernel-moi>
    Ubuntu, with Linux <kernel-moi> (recovery mode)
    Ubuntu, with Linux <kernel-cu>
    Ubuntu, with Linux <kernel-cu> (recovery mode)
Windows Boot Manager
UEFI Firmware Settings
```

Đây là ví dụ, không phải danh sách bắt buộc. Một máy chỉ có Ubuntu có thể không có mục Windows; một máy chưa có nhiều kernel cũng không có đủ các dòng minh họa. Tên có thể được dịch hoặc thay theo cấu hình.

- `menuentry` định nghĩa một mục có lệnh thực thi khi chọn.
- `submenu` chứa một nhóm mục khác.
- Mục Ubuntu cấp đầu thường trỏ đến kernel mà logic sinh cấu hình chọn làm mặc định cho bản cài.
- Advanced options cho phép chọn một kernel cụ thể hoặc đường recovery nếu chúng tồn tại.

Giữ kernel cũ sau cập nhật có thể cung cấp lựa chọn chẩn đoán. Chọn nó trong menu không gỡ kernel mới và không đổi toàn bộ Ubuntu về phiên bản trước.

### Tên hiển thị, thứ tự và ID

Mỗi mục có thể có tên hiển thị và ID. Thứ tự có thể thay khi cài/gỡ kernel hoặc khi thêm hệ điều hành. Vì vậy, một lựa chọn bằng số dễ mất đúng nghĩa sau thay đổi menu.

GRUB đánh số menu từ **0** ở mỗi cấp. Mục trong submenu cần đường dẫn qua các cấp; chẳng hạn `1>2` nghĩa mục số 1 của menu ngoài, rồi mục số 2 ở bên trong submenu đó trong cấu hình tương ứng. Nó không có nghĩa “kernel thứ hai” trên mọi máy.

Theo [GNU GRUB về biến default](https://www.gnu.org/software/grub/manual/grub/html_node/default.html), các cấp submenu được phân tách bằng `>`, và có thể dùng ID để định danh. Không sao chép số thứ tự từ ảnh chụp của máy khác.

## 5. Đọc một mục boot Linux ở mức khái niệm

Khối dưới đây là **mã minh họa rút gọn, không dùng để chép vào máy**:

```grub
menuentry 'Ubuntu lab - kernel minh hoa' --id 'ubuntu-lab-demo' {
    search --no-floppy --fs-uuid --set=root UUID_FILESYSTEM_BOOT
    linux /boot/vmlinuz-PHIEN_BAN root=UUID=UUID_FILESYSTEM_ROOT ro
    initrd /boot/initrd.img-PHIEN_BAN
}
```

Các chữ viết hoa là placeholder, không phải lệnh hợp lệ có sẵn. Cấu hình thật có thể thêm module, kiểm tra thiết bị và các nhánh điều kiện.

### Ba đối tượng dễ nhầm

1. **`root` của GRUB:** thiết bị/filesystem mà GRUB dùng làm ngữ cảnh tìm đường dẫn theo cấu hình.
2. **`root=` truyền cho kernel:** chỉ filesystem/thiết bị mà Linux sẽ dùng làm gốc theo quy trình khởi động.
3. **`/` của hệ Linux đang chạy:** vị trí gắn filesystem gốc sau khi kernel và môi trường khởi tạo hoàn thành bước tương ứng.

Chúng có thể liên quan cùng một thiết bị nhưng không luôn là một. Nếu `/boot` là filesystem riêng, đường dẫn kernel trong GRUB có thể bắt đầu bằng `/vmlinuz-...` trên filesystem đó, trong khi từ Linux lại thấy nó dưới `/boot/vmlinuz-...`.

Không sửa đường dẫn chỉ vì nó khác cách `ls /boot` hiển thị trong Ubuntu. Phải hiểu filesystem mà GRUB đang đọc.

### Ký hiệu thiết bị GRUB không phải tên Linux

Có thể gặp `(hd0,gpt1)`: đĩa được GRUB đánh số từ 0 và partition GPT trong ký hiệu này bắt đầu từ 1. Không suy `hd0` luôn là `/dev/sda`; thứ tự nhìn từ firmware/GRUB và Linux có thể khác.

Dùng UUID giúp cấu hình bớt phụ thuộc thứ tự thiết bị, nhưng UUID cũng phải đúng và filesystem phải truy cập được. Đổi hoặc format filesystem có thể làm tham chiếu cũ không còn phù hợp.

## 6. Nạp hệ điều hành khác bằng chainloading

Để khởi động một hệ khác, GRUB có thể chuyển điều khiển sang bootloader của hệ đó. Ví dụ trên UEFI, mục Windows thường liên quan tệp Windows Boot Manager trên ESP; GRUB không khởi động Windows bằng cách dùng lệnh nạp kernel Linux.

Điều kiện phụ thuộc hệ thật:

- Bootloader của hệ kia còn tồn tại và đường dẫn đúng.
- GRUB có thể truy cập thiết bị/ESP cần thiết.
- Chế độ boot phù hợp; không mặc định GRUB UEFI khởi chạy một hệ chỉ được cài kiểu BIOS như cùng một mục EFI.
- Các chính sách chữ ký/firmware cho phép chuỗi được chọn.

Một mục thiếu trong GRUB không có nghĩa dữ liệu của hệ đó đã bị xóa. Trước hết kiểm tra firmware boot menu, ESP và cấu hình phát hiện, không phân vùng lại đĩa để “tìm hệ điều hành”.

### os-prober và phát hiện hệ khác

Trên những cấu hình có `os-prober`, logic tạo menu có thể dùng công cụ này để phát hiện hệ khác. Việc có chạy hay không phụ thuộc package, phiên bản và cấu hình. Không khẳng định nó mặc định luôn bật hoặc luôn tắt trên mọi Ubuntu.

Biến `GRUB_DISABLE_OS_PROBER` có thể tham gia chính sách đó. Chỉ cân nhắc thay đổi trong môi trường có các ổ/hệ điều hành đã biết và có mục tiêu dual boot rõ. Không bật quét tự động các thiết bị không rõ nguồn chỉ để lấy thêm một dòng menu.

Nếu không có mục hệ khác, vẫn có thể chọn bootloader tương ứng qua firmware khi nó được cài đúng. Bài này không tự tạo một mục chainloader cứng với UUID/đường dẫn suy đoán.

## 7. Thao tác trên menu GRUB

### 7.1. Hiện menu và nhận diện đúng chặng

Nếu menu bị ẩn, thời điểm và phím gọi menu phụ thuộc firmware, cấu hình GRUB và khả năng nhận bàn phím. Trên nhiều cài đặt Ubuntu, có thể dùng Esc trong đường UEFI hoặc Shift trong một số đường BIOS; không xem đó là quy tắc tuyệt đối.

Trong VM, bảo đảm console đang nhận bàn phím trước khi thử. Bấm nhiều Esc không đúng thời điểm có thể đưa vào menu firmware hoặc giao diện khác. Nhìn tên màn hình và lời nhắc, không suy rằng mọi màn hình chữ đều là GRUB.

Nếu không có console từ xa, SSH chỉ xuất hiện sau khi kernel và dịch vụ mạng đã lên; không dùng một phiên SSH thông thường để quan sát menu GRUB của lần reboot đang diễn ra.

### 7.2. Những phím thường gặp

| Phím | Hành vi thông thường trong menu phù hợp |
| --- | --- |
| Mũi tên lên/xuống | Đổi mục đang chọn |
| Enter | Khởi động mục đang chọn hoặc mở submenu |
| Esc | Quay lại cấp trước trong những giao diện tương ứng |
| `e` | Mở phần chỉnh lệnh của mục đang chọn nếu quyền cấu hình cho phép |
| `c` | Vào command line nếu được cho phép |
| Ctrl+X hoặc F10 ở màn hình chỉnh mục | Boot với nội dung đang chỉnh theo hướng dẫn trên màn hình |

Đọc trợ giúp ở cuối màn hình thật. Nếu máy có chính sách xác thực GRUB, một số thao tác chỉnh hoặc command line có thể yêu cầu tài khoản GRUB riêng; không phải mật khẩu Ubuntu nào cũng tự có quyền đó.

### 7.3. Chỉnh một lần khác chỉnh bền vững

Chỉnh bằng `e` thường chỉ ảnh hưởng mục dùng trong lần boot đó, không sửa nguồn trên đĩa. Đây là công cụ chẩn đoán có mục tiêu, không phải cách đặt cấu hình lâu dài.

Không thêm tham số như bỏ xác thực, thay init hoặc vô hiệu hóa chính sách theo một ví dụ không rõ mục đích. Trong bài này, phần thử chỉnh một lần chỉ quan sát lệnh và thoát về menu; không yêu cầu thay tham số kernel.

Sau khi boot, có thể xem những tham số kernel thực sự nhận:

```bash
cat /proc/cmdline
```

Không thấy một sửa tạm ở `/etc/default/grub` là điều dự kiến. Muốn kiểm tra trạng thái hiệu lực của một lần boot, xem kernel đang chạy và command line của nó.

## 8. Các biến chọn mặc định và thời gian chờ

| Biến | Ý nghĩa khái quát | Điểm cần lưu ý |
| --- | --- | --- |
| `GRUB_DEFAULT` | Mục mặc định theo số, ID hoặc trạng thái saved được hỗ trợ | Số thứ tự có thể đổi; submenu cần đường dẫn đầy đủ |
| `GRUB_TIMEOUT_STYLE` | Cách hiển thị/chờ như menu, hidden hoặc countdown | Tác động có thể chịu thêm logic của bản phân phối |
| `GRUB_TIMEOUT` | Thời gian chờ theo cơ chế hiện dùng | `0` thường bỏ chờ; `-1` thường chờ người chọn |
| `GRUB_SAVEDEFAULT` | Cho phép lưu lựa chọn trong cấu hình dùng saved tương ứng | Chọn một kernel cũ có thể ảnh hưởng mặc định sau này |
| `GRUB_CMDLINE_LINUX` và biến default liên quan | Tham số kernel do công cụ sinh cấu hình đưa vào các mục phù hợp | Không phải tên menu hoặc danh sách OS |

`GRUB_DEFAULT=saved` cần cơ chế environment block hoạt động. Không mặc định mọi nền lưu trữ và bố cục đều hỗ trợ hành vi lưu lựa chọn như nhau. Các mục và phạm vi biến được giải thích trong [GNU GRUB Manual](https://www.gnu.org/software/grub/manual/grub/grub.pdf).

Cũng phân biệt các công cụ:

- `grub-set-default`: phục vụ lựa chọn mặc định lưu lại trong cấu hình hỗ trợ saved.
- `grub-reboot`: yêu cầu một mục cho lần khởi động tiếp theo trong cấu hình/cơ chế hỗ trợ.
- Chọn bằng mũi tên/Enter ở menu: quyết định tương tác cho lần boot đó, nhưng có thể được lưu nếu máy đã bật chính sách save-default.

Không dùng `grub-reboot` lên server không có console phục hồi chỉ vì muốn thử kernel. “Một lần” không bảo đảm hệ sẽ tự quay về mục cũ khi lần boot thử bị treo trước khi cơ chế cần thiết cập nhật trạng thái.

## 9. Quan sát cấu hình trên Ubuntu đang chạy

Thực hiện trên VM Ubuntu lab có GRUB. Các lệnh ở phần này chỉ đọc.

### 9.1. Boot mode và kernel

```bash
if [ -d /sys/firmware/efi ]; then
    printf '%s\n' 'Current boot: UEFI'
else
    printf '%s\n' 'No UEFI runtime directory detected'
fi
uname -r
cat /proc/cmdline
```

Ghi boot mode hiện tại, kernel và các tham số. Kernel đang chạy có thể khác một kernel khác đang được giữ trong `/boot`.

### 9.2. Nguồn cấu hình và cấu hình đã sinh

```bash
sudo less /etc/default/grub
ls -l /etc/grub.d
sudo less /boot/grub/grub.cfg
```

Nếu hệ có các file `.cfg` dưới `/etc/default/grub.d`, đọc những file liên quan để biết giá trị có bị đặt lại không. Không dùng một dòng grep duy nhất trong file chính làm kết luận mọi thiết lập hiệu lực.

Tìm nhanh các định nghĩa menu:

```bash
sudo grep -nE '^[[:space:]]*(menuentry|submenu)[[:space:]]' /boot/grub/grub.cfg
```

Lệnh giúp định vị dòng, không phải parser đầy đủ và không tự tính đúng đường submenu cho mọi cấu hình. Đọc cả khối liên quan khi cần hiểu mục thực thi gì.

### 9.3. Phân biệt filesystem chứa boot

```bash
findmnt --target /boot
findmnt --target /boot/efi
ls -lh /boot/vmlinuz-* /boot/initrd.img-*
```

Ở hệ không có `/boot/efi` hoặc dùng BIOS, bước tương ứng có thể không áp dụng. `findmnt --target` cho filesystem chứa đường dẫn; nếu `/boot` là thư mục của `/`, nó không trở thành partition riêng chỉ vì lệnh có kết quả.

Nếu các file kernel/initramfs thật không tồn tại theo mẫu, đọc bố cục của hệ trước khi kết luận. Không tự tạo một initramfs trống hoặc copy kernel khác vào `/boot` để làm cho tên file khớp menu.

## 10. Thực hành thay thời gian hiển thị menu trên VM lab

Phần này chỉ thay cách thấy menu, giữ lựa chọn kernel/OS mặc định hiện có. Điều kiện: VM thuộc lab, có console, có cách khôi phục và không có giao dịch gói đang chạy.

### Bước 1 — Ghi trạng thái ban đầu và sao lưu nguồn sẽ sửa

Đọc các file nguồn và ghi giá trị timeout hiện tại. Trên Bash có thể dùng tên backup riêng theo thời điểm:

```bash
grubMenuBackup="/etc/default/grub.before-menu-lab.$(date +%Y%m%d-%H%M%S)"
sudo cp -a -- /etc/default/grub "$grubMenuBackup"
printf '%s\n' "$grubMenuBackup"
```

Ghi lại đường dẫn được in để có thể dùng sau một phiên shell/reboot khác. Bản sao file nguồn không thay một phương án khôi phục toàn bộ boot nếu các thành phần khác bị thay đổi.

### Bước 2 — Sửa đúng biến trong file nguồn

```bash
sudoedit /etc/default/grub
```

Đặt hoặc sửa các dòng tương ứng, tránh giữ nhiều định nghĩa không rõ thứ tự:

```sh
GRUB_TIMEOUT_STYLE=menu
GRUB_TIMEOUT=5
```

Không thêm đè `GRUB_DEFAULT` hoặc tham số kernel trong lần thử này. Nếu một file bổ sung đang quản lý timeout, cần xác định nguồn sở hữu và cách ghi đè được hỗ trợ; không tiếp tục thêm nhiều dòng vào file chính rồi mong kết quả cuối khác đi.

Có thể kiểm tra cú pháp shell của file nguồn:

```bash
sh -n /etc/default/grub
```

Lệnh parse cú pháp, không thực thi file để áp cấu hình và không chứng minh mọi giá trị đều có ý nghĩa đúng. Không chạy `source /etc/default/grub` như một phép kiểm tra an toàn đối với nội dung chưa được xem xét.

### Bước 3 — Sinh lại cấu hình

```bash
sudo update-grub
```

Đọc toàn bộ thông báo, không chỉ tìm dòng “done”. Nếu có lỗi, giữ console và giải quyết nguồn cấu hình trước khi reboot. Công cụ này sinh menu; nó không chứng minh firmware đã trỏ tới đúng bản GRUB trên đúng đĩa.

Nếu công cụ có sẵn, kiểm tra cú pháp cấu hình sinh:

```bash
sudo grub-script-check /boot/grub/grub.cfg
```

Không có lỗi cú pháp không bảo đảm kernel, initramfs và filesystem đích đều đọc được lúc boot. Đối chiếu các menuentry và đường dẫn thật.

### Bước 4 — Reboot có quan sát

Lưu công việc, mở console VM rồi reboot lab theo kế hoạch. Kiểm tra menu xuất hiện, thời gian chờ hợp lý và mục mặc định khởi động được.

Sau đăng nhập:

```bash
uname -r
cat /proc/cmdline
```

Ghi kết quả. Logic khác như recordfail hoặc cấu hình quản lý tập trung có thể khiến menu/timeout khác dự kiến; kiểm tra các nguồn và trạng thái thay vì sửa trực tiếp `grub.cfg`.

### Bước 5 — Giữ hoặc khôi phục thay đổi

Nếu muốn khôi phục, dùng đúng đường dẫn backup đã ghi. Khi biến shell vẫn còn đúng trong cùng phiên:

```bash
sudo cp -a -- "$grubMenuBackup" /etc/default/grub
sudo update-grub
```

Sau reboot hoặc mở shell khác, biến có thể không còn; cần điền lại đúng đường dẫn backup đã ghi, không chạy lệnh với biến rỗng. Chỉ khôi phục file nếu không có thay đổi hợp lệ khác cần giữ sau mốc backup; nếu có, áp lại riêng những dòng timeout ban đầu thay vì ghi đè toàn file.

## 11. Thực hành chọn kernel hoặc hệ điều hành

### Chọn một kernel đã có

Nếu VM đang giữ nhiều kernel:

1. Ghi `uname -r` trước thử.
2. Reboot vào console GRUB.
3. Vào Advanced options và đọc tên phiên bản.
4. Chọn một kernel có đủ kernel/initramfs tương ứng và đã được chuẩn bị để thử trong lab.
5. Sau boot, chạy `uname -r` để xác nhận lựa chọn hiệu lực.
6. Ghi tác động tới thiết bị/dịch vụ cần kiểm tra nếu mục tiêu là chẩn đoán.

Không cài hoặc gỡ kernel chỉ để tạo thêm mục cho bài menu. Nếu chỉ có một kernel, quan sát cấu trúc hiện có và ghi giới hạn. Chọn kernel cũ có thể dùng cấu hình user space hiện tại, nên không tương đương rollback gói hoặc rollback dữ liệu.

Recovery mode là một đường khởi động có mục tiêu phục hồi, không có nghĩa mọi lỗi sẽ được sửa tự động. Không chọn thao tác sửa filesystem hoặc bật mạng trong recovery chỉ để làm quen menu khi không có mục tiêu cụ thể.

### Chọn hệ điều hành khác

Chỉ thực hiện nếu máy lab đã có hệ khác và quy trình dual boot được chuẩn bị. Đọc tên mục, bootloader đích và kiểm tra hệ khởi động đúng. Không cài Windows hoặc đổi partition chỉ để đáp ứng phần tùy chọn này.

Nếu mục hệ khác không hiện, ghi việc nó có hay không trong firmware menu và các cấu hình liên quan. Không tạo một entry giả trỏ tới một ESP đoán trước.

## 12. Khoanh vùng lỗi theo màn hình quan sát

| Hiện tượng | Lớp cần xem | Bằng chứng tiếp theo |
| --- | --- | --- |
| Firmware boot thẳng một hệ khác | Boot order/entry firmware | Entry được chọn và ổ/ESP tương ứng |
| GRUB không hiện nhưng Ubuntu vẫn vào được | Chính sách ẩn menu/timeout | Nguồn timeout, cách nhận bàn phím và cấu hình sinh |
| Có menu nhưng thiếu kernel đã mong đợi | Gói/file kernel và logic sinh menu | `/boot`, gói đã cài, output `update-grub` |
| Có mục nhưng báo không tìm thấy file | Đường dẫn và filesystem mà GRUB đọc | UUID, vị trí `/boot`, kernel/initramfs thật |
| Xuất hiện `grub>` | GRUB đã vào command line | Cấu hình/đường dẫn và chặng tải menu, không coi là shell Ubuntu |
| Xuất hiện `grub rescue>` | Môi trường GRUB hạn chế hơn | Thiết bị/filesystem/module và đường boot cần phục hồi |
| Kernel bắt đầu rồi vào initramfs shell | Đã qua bước nạp kernel | Tham số root, lưu trữ, mã hóa và initramfs |
| Đã tới systemd rồi service lỗi | User space/ứng dụng | Unit và journal, không mặc định cài lại GRUB |

Lời nhắc GRUB không nhận `apt`, `systemctl` hay shell Linux thông thường. Không nhập các lệnh cài bootloader dành cho Ubuntu vào đó.

Nếu phải phục hồi thực tế, cần quy trình nhận diện đĩa, mount hệ đích và boot mode đúng. Bài này xây dựng mô hình quan sát và chọn menu; không thay một hướng dẫn cứu boot cụ thể bằng danh sách lệnh `grub-install` áp dụng mọi máy.

## 13. Bài thực hành tổng hợp và tự đối chiếu

### Đề bài

Trên VM Ubuntu có GRUB và console:

1. Ghi boot mode, kernel hiện chạy và filesystem chứa `/boot`.
2. Đọc nguồn cấu hình, xác định default và timeout được cấu hình ở đâu.
3. Liệt kê các mục cùng submenu hiện có, phân biệt Ubuntu/kernel/recovery/hệ khác nếu áp dụng.
4. Mở một mục bằng `e`, quan sát kernel/initramfs cùng tham số root rồi thoát không sửa.
5. Nếu được chuẩn bị để thay menu, đặt thời gian hiện menu 5 giây theo phần lab, sinh cấu hình và boot lại.
6. Nếu có nhiều kernel, thử chọn một mục đã có và đối chiếu `uname -r` sau boot; nếu không, ghi không áp dụng.

### Tiêu chí đạt

| Nội dung | Kết quả cần giải thích |
| --- | --- |
| Firmware/GRUB | Biết đang nhìn menu nào và nó chọn đối tượng gì |
| Nguồn cấu hình | Phân biệt đầu vào với `grub.cfg` được sinh |
| Menu | Nhận diện menuentry/submenu, không coi chỉ số là cố định |
| Root | Phân biệt GRUB root với `root=` của kernel |
| Thay đổi | Biết sửa tạm một lần khác sửa bền vững |
| Xác minh | Kết quả menu cùng kernel sau boot khớp thao tác |
| Khôi phục | Có console và biết nguồn nào phải khôi phục/sinh lại |

### Câu hỏi tự kiểm tra

1. **Sửa trực tiếp `grub.cfg` có phải cách bền vững thông thường trên Ubuntu không?** Không; cấu hình sinh có thể bị thay, cần quản lý nguồn và sinh lại.
2. **`update-grub` và `grub-install` có cùng công việc không?** Không; một lệnh sinh menu, một quy trình cài thành phần bootloader vào đích phù hợp.
3. **Mục số 1 luôn là kernel cũ phải không?** Không; chỉ số đếm từ 0 theo từng cấp menu và cấu trúc có thể đổi.
4. **Chọn kernel cũ có đưa ứng dụng về phiên bản cũ không?** Không; nó chọn kernel cho lần boot, còn user space và dữ liệu vẫn thuộc hệ hiện tại.
5. **`root` của GRUB luôn trùng filesystem `/` của Linux không?** Không; `/boot` có thể nằm trên filesystem riêng và đường dẫn được nhìn theo ngữ cảnh đó.
6. **Không có mục Windows có chứng minh Windows đã bị xóa không?** Không; cần kiểm tra bootloader, chế độ boot và logic phát hiện trước khi kết luận.
7. **Cú pháp GRUB hợp lệ có bảo đảm boot thành công không?** Không; còn file, thiết bị, chữ ký và các chặng kernel/initramfs.

Khi đọc được nguồn cấu hình, mục menu và thành phần được nạp, người quản trị có thể chọn kernel hoặc hệ điều hành một cách có căn cứ. Đó cũng là nền để phân biệt lỗi GRUB với lỗi kernel, filesystem và dịch vụ trong các bước chẩn đoán tiếp theo.