# Quay lại kernel trước khi driver hoặc kernel mới gây lỗi

Một máy Ubuntu có thể mất hình, mất mạng hoặc dừng khởi động ngay sau khi cập nhật kernel. Mục tiêu cứu hộ đầu tiên là chạy lại bằng một kernel đã hoạt động tốt, kiểm tra dịch vụ và giữ được đường quay về. Chưa cần xóa kernel mới để làm việc đó.

Bài này thuộc phần **Cứu hộ hệ thống** của module **OPERATING_SYSTEM_LINUX**, tập trung vào quản trị và chẩn đoán Linux trên máy trạm, máy chủ Ubuntu. Ví dụ dùng **Ubuntu 24.04 LTS cài truyền thống, GRUB 2 và kernel từ kho Ubuntu**. Không áp dụng nguyên xi cho Ubuntu Core, WSL, container, máy dùng bootloader khác hoặc máy cloud có cơ chế chọn kernel riêng. Với bản phân phối khác, ý tưởng giữ kernel dự phòng vẫn có ích nhưng tên gói và công cụ quản lý boot có thể khác.

> Các lệnh bên dưới là hướng dẫn thực hành cho máy bạn có quyền quản trị. Không thực hiện reboot hoặc sửa cấu hình boot trên máy sản xuất nếu chưa có cửa sổ bảo trì và console cứu hộ. Bài tập cuối bài dùng VM dùng một lần, không yêu cầu tạo lỗi thật.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt kernel đang chạy với các kernel đã được cài trên đĩa.
- Chọn kernel trước đó trong GRUB mà không gỡ gói.
- Dùng recovery mode đúng lúc, thay vì coi recovery là một phiên bản kernel riêng.
- Kiểm chứng việc phục hồi bằng phiên bản kernel, thiết bị và dịch vụ.
- Giữ kernel tốt làm phương án tạm thời, rồi quay lại nhánh cập nhật được hỗ trợ sau khi xử lý nguyên nhân.

Một lần vào được màn hình đăng nhập chưa đủ để kết luận phục hồi thành công. Máy chủ cần phục hồi dịch vụ; máy trạm cần kiểm tra lại phần cứng và tác vụ từng bị lỗi.

## 2. Quay lại kernel thực sự thay đổi điều gì?

Chuỗi khởi động được giản lược như sau:

```text
Firmware → GRUB → kernel + initramfs tương ứng → root filesystem → systemd → dịch vụ
```

Kernel được nạp vào bộ nhớ khi khởi động. Cài thêm kernel không thay ngay kernel đang chạy. Khi chọn kernel cũ tại GRUB, máy khởi động lại bằng kernel đó nhưng vẫn sử dụng hệ thống tệp và phần lớn phần mềm hiện đang cài.

| Thao tác | Thứ thay đổi | Thứ không tự động được hoàn tác |
|---|---|---|
| Chọn kernel cũ ở GRUB | Kernel và initramfs được nạp cho lần boot đó | Gói driver, thư viện đồ họa, firmware, cấu hình, dữ liệu |
| Chọn mục recovery của kernel cũ | Kernel đã chọn chạy trong môi trường cứu hộ tối giản | Không tự gỡ kernel mới, không tự hạ phiên bản driver |
| Khôi phục snapshot VM | Trạng thái nằm trong phạm vi snapshot | Dữ liệu bên ngoài snapshot hoặc ghi sau thời điểm chụp |
| Hạ phiên bản gói driver | Một phần bộ phần mềm driver theo giao dịch APT | Không bảo đảm kernel, module và thư viện còn tương thích |

**Kernel cũ** nghĩa là một bản đã có bằng chứng hoạt động trên chính máy này, không đơn thuần là bản mang số nhỏ nhất. Chọn đúng loại kernel, chẳng hạn `generic`, `lowlatency` hoặc kernel dành cho cloud. Không chuyển GA sang HWE, đổi bản LTS hay cài mainline chỉ để thử cứu hộ nhanh.

Một driver bên ngoài cây mã nguồn kernel có thể phải được xây dựng riêng cho từng kernel. Vì vậy, kernel cũ vẫn có thể gặp lỗi nếu bản cập nhật driver vừa thay cả module lẫn thư viện của nó. Chọn kernel cũ là phép thử khoanh vùng, chưa phải bằng chứng chắc chắn kernel mới có lỗi.

## 3. Chuẩn bị đường thoát trước khi khởi động lại

Trước khi thao tác:

1. Xác nhận có quyền quản trị và được phép gián đoạn máy.
2. Sao lưu dữ liệu quan trọng. Với VM, tạo snapshot có thể phục hồi; snapshot không thay thế bản sao lưu dữ liệu độc lập.
3. Có console VM, console vật lý hoặc console ngoài băng của máy chủ. Chỉ có SSH thì chưa đủ khi kernel thử nghiệm có thể làm mất mạng.
4. Chuẩn bị khóa mở ổ mã hóa theo quy trình của hệ thống nếu có. Không giả định recovery mode bỏ qua mã hóa.
5. Ghi lại kernel tốt, kernel nghi lỗi và hiện tượng ban đầu. Không chạy nhiều sửa chữa cùng lúc.
6. Chưa chạy `apt autoremove`, chưa xóa thủ công trong `/boot` hoặc `/lib/modules`.

Nếu thấy lỗi I/O, ổ đĩa biến mất, filesystem bị buộc read-only hoặc dữ liệu hỏng, dừng các thao tác ghi không cần thiết và ưu tiên bảo vệ dữ liệu. Rollback kernel không thay thế chẩn đoán lưu trữ.

Nếu GRUB không xuất hiện, máy dừng ngay ở firmware, hoặc có thông báo `grub rescue>`, sự cố có thể nằm trước giai đoạn nạp kernel. Đó không phải tình huống chỉ cần đổi lựa chọn kernel trong menu.

## 4. Thu thập thông tin khi còn vào được shell

Các lệnh trong phần này chủ yếu đọc trạng thái. Có thể chạy từ kernel mới nếu máy vẫn dùng được, hoặc từ kernel cũ sau khi cứu hộ.

### 4.1. Xác định kernel và các bộ tệp đã cài

```bash
uname -r
cat /etc/os-release

dpkg -l 'linux-image-[0-9]*' 'linux-modules-[0-9]*' 'linux-modules-extra-[0-9]*'
ls -lh /boot/vmlinuz-* /boot/initrd.img-*
df -h / /boot
```

Cách đọc:

- `uname -r`: kernel **đang chạy**, không phải kernel mới nhất đã tải về.
- Trong `dpkg -l`, trạng thái `ii` là gói được cài; `rc` không chứng minh còn kernel dùng được.
- `vmlinuz-VERSION` và `initrd.img-VERSION` phải khớp phiên bản dự định boot.
- Module tương ứng thường nằm ở `/lib/modules/VERSION/`. Có tệp image nhưng thiếu module hoặc initramfs vẫn có thể không boot được.
- Nếu `/boot` là phân vùng riêng, phải kiểm tra đúng phân vùng đó đã được mount trước khi sửa các tệp boot.

Ví dụ giả định:

```text
Kernel đang chạy:       6.8.0-53-generic
Kernel từng chạy tốt:   6.8.0-52-generic
Kernel vừa cài:         6.8.0-53-generic
```

Các số này chỉ minh họa cách ghi chép, không phải thông báo rằng một bản kernel cụ thể có lỗi hoặc đề nghị cài bản đó.

### 4.2. Đối chiếu lần boot và giao dịch cập nhật

```bash
sudo journalctl --list-boots
sudo journalctl -k -b 0 --no-pager
sudo journalctl -k -b -1 --no-pager
sudo less /var/log/apt/history.log
sudo less /var/log/dpkg.log
```

`-k` chọn thông điệp kernel; `-b 0` chọn lần boot hiện tại; `-b -1` chọn lần boot trước đó có trong journal. Khi đã khởi động lại nhiều lần, hãy chọn đúng boot ID trong `--list-boots`, đừng mặc định `-1` luôn là lần gặp lỗi. Journal không lưu bền hoặc máy treo quá sớm có thể khiến log lần lỗi không còn. Không có log không đồng nghĩa không có lỗi. Xem [journalctl trong Ubuntu Manpages](https://manpages.ubuntu.com/manpages/noble/man1/journalctl.1.html).

Trong lịch sử APT, tìm giao dịch đã cài kernel, driver hoặc firmware. Hãy ghi riêng quan sát và suy luận:

- **Quan sát:** sau giao dịch cập nhật, kernel B không nhận card mạng; kernel A nhận lại.
- **Suy luận:** đường kernel/module/firmware có liên quan, cần kiểm tra thêm.
- **Chưa thể kết luận:** mọi máy chạy kernel B đều có lỗi hoặc Netplan chắc chắn không liên quan.

## 5. Khởi động thử kernel trước đó bằng GRUB

Đây là nhánh ưu tiên nếu kernel cũ còn đủ tệp và đã từng chạy tốt.

1. Lưu công việc, dừng tác vụ theo quy trình rồi khởi động lại.
2. Mở menu GRUB. Trên máy BIOS thường giữ **Shift** sau màn hình firmware; trên UEFI thường nhấn **Esc** đúng giai đoạn chuyển sang GRUB. Với VM, console phải có focus bàn phím.
3. Chọn **Advanced options for Ubuntu**.
4. Chọn dòng kernel tốt **không có** hậu tố `(recovery mode)`.
5. Boot và đăng nhập bình thường.

Ví dụ menu rút gọn:

```text
Advanced options for Ubuntu
  Ubuntu, with Linux 6.8.0-53-generic
  Ubuntu, with Linux 6.8.0-53-generic (recovery mode)
  Ubuntu, with Linux 6.8.0-52-generic
  Ubuntu, with Linux 6.8.0-52-generic (recovery mode)
```

Trong ví dụ, chọn dòng `6.8.0-52-generic` thông thường, không phải recovery của `6.8.0-53-generic`. Cách gọi mục có thể khác theo bản cài và ngôn ngữ; luôn đọc toàn bộ phiên bản hiển thị. Cách mở menu theo firmware được mô tả trong [Ubuntu Wiki: Recovery mode](https://wiki.ubuntu.com/Recovery_mode).

Chọn tay trong menu **không phải một thao tác hạ phiên bản APT**. Nếu cấu hình GRUB dùng cơ chế lưu lựa chọn, hành vi boot tiếp theo còn phụ thuộc cấu hình đó. Vì vậy, sau khi kiểm chứng kernel tốt, vẫn cần kiểm tra và chủ động quyết định mặc định cho những lần khởi động sau.

### Nếu không thấy kernel cũ

Không đoán tên phiên bản rồi tải gói từ website lạ. Có thể kernel trước đã bị gỡ, menu chưa được tái tạo hoặc `/boot` không đầy đủ. Nếu còn một kernel hoạt động được, kiểm tra gói và phân vùng boot trước. Nếu không còn đường boot tốt, dùng snapshot hoặc môi trường cứu hộ chính thức để đánh giá việc khôi phục bộ gói đúng bản Ubuntu, kiến trúc và loại kernel. Đừng biến việc rollback thành thử ngẫu nhiên nhiều kernel.

## 6. Khi nào cần recovery mode?

Dùng recovery mode khi cần môi trường tối giản để kiểm tra hoặc sửa cấu hình, chẳng hạn kernel cũ khởi động được nhưng giao diện đồ họa không hoạt động. Hãy chọn **recovery của kernel dự định dùng**, sau đó chọn mục **root / Drop to root shell prompt**. Đây là quy trình recovery chuẩn được mô tả trong [tài liệu Canonical về vào recovery mode](https://ubuntu.com/docs/authd/stable-docs/howto/enter-recovery-mode/).

Recovery không bảo đảm mạng đã hoạt động và không phải phiên làm việc bình thường. Bắt đầu bằng kiểm tra:

```bash
uname -r
findmnt /
findmnt /boot
df -h / /boot
```

Trong root shell, không cần thêm `sudo`. Nếu một thay đổi đã được xác định cần ghi vào root filesystem, filesystem khỏe và đang read-only, quy trình recovery Ubuntu có thể cần:

```bash
mount -o remount,rw /
```

Chỉ thực hiện bước này khi có lý do sửa cụ thể. Không remount để cố ghi lên filesystem đang báo lỗi. Nếu `/boot` riêng, xác minh và mount đúng phân vùng theo `/etc/fstab` trước khi cập nhật cấu hình boot; không đoán tên ổ đĩa. Hoàn tất sửa chữa rồi reboot bình thường và kiểm chứng lại, thay vì coi trạng thái trong recovery là kết quả cuối cùng.

Không chọn hàng loạt các mục “sửa chữa” chỉ vì chúng có trong menu. Mỗi thay đổi làm mất khả năng biết bước nào thực sự giải quyết lỗi.

## 7. Kiểm chứng sau khi vào được kernel cũ

Ngay sau khi boot bình thường:

```bash
uname -r
systemctl --failed
sudo journalctl -k -b 0 -p warning --no-pager
ip -br link
ip -br address
```

Sau đó kiểm tra đúng triệu chứng:

| Triệu chứng trước đó | Kiểm tra sau rollback |
|---|---|
| Mất card mạng | Interface xuất hiện, có địa chỉ, route và DNS hoạt động; truy cập được đích nội bộ cần thiết |
| Màn hình đen | Đăng nhập được, driver đúng được nạp, độ phân giải và tác vụ đồ họa chính hoạt động |
| Không thấy ổ dữ liệu | Thiết bị và mount cần thiết có mặt, không phát sinh lỗi I/O; thử thao tác phù hợp với quy trình bảo vệ dữ liệu |
| Máy chủ mất dịch vụ | Unit quan trọng hoạt động và phép kiểm tra từ client thành công |
| Treo khi tải | Lặp lại tác vụ đại diện trong phạm vi an toàn, theo dõi log và thời gian ổn định |

Đừng dùng riêng `ping` để xác nhận DNS hoặc dịch vụ ứng dụng. Một card mạng có link nhưng chưa có địa chỉ vẫn chưa phải mạng đã phục hồi.

Lập bảng so sánh ngắn:

```text
Kernel B: không có interface dự kiến, dịch vụ không truy cập được.
Kernel A: uname đúng A, interface có địa chỉ, client kiểm tra dịch vụ thành công.
Thay đổi khác giữa hai lần thử: ghi rõ, hoặc “không chủ động thay đổi”.
```

Nếu cả A và B đều lỗi, dừng giả thuyết “chỉ do kernel mới”. Kiểm tra giao dịch driver, firmware, cấu hình và phần cứng. Không liên tục gỡ thêm kernel để tìm may mắn.

## 8. Đặt kernel tốt làm mặc định tạm thời

Chỉ làm sau khi kernel tốt đã boot bình thường và vượt qua kiểm tra cần thiết. Nhánh dưới dùng tên đầy đủ của mục GRUB, không dùng chỉ số như `1>2`, vì vị trí có thể đổi khi cài thêm kernel.

### 8.1. Xem tên mục và lưu cấu hình gốc

```bash
sudo grep -E '^[[:space:]]*(submenu|menuentry) ' /boot/grub/grub.cfg

sudo cp -a /etc/default/grub /etc/default/grub.before-kernel-rollback
sudoedit /etc/default/grub
```

Chọn tên **submenu** và tên **menuentry** đúng từ máy đang sửa. Chỉ tạo bản sao trên một lần; không ghi đè bản gốc đã giữ bằng cấu hình đang thử.

Ví dụ, sửa dòng đang tồn tại thành:

```ini
GRUB_DEFAULT="Advanced options for Ubuntu>Ubuntu, with Linux 6.8.0-52-generic"
```

Đây là ví dụ, phải thay bằng tên và phiên bản thực tế. Dấu `>` nối submenu với mục con, không có khoảng trắng thêm quanh dấu phân cách. Dùng mục boot bình thường. GNU GRUB cho phép xác định mục theo số, tên hoặc ID và mô tả đường dẫn submenu tại [biến default của GRUB](https://www.gnu.org/software/grub/manual/grub/html_node/default.html).

Không thêm nhiều dòng `GRUB_DEFAULT` mâu thuẫn. Kiểm tra cả cấu hình bổ sung trong `/etc/default/grub.d/` nếu có, vì bản cài hoặc nhà cung cấp có thể ghi đè giá trị. Với hệ thống đang dùng `GRUB_DEFAULT=saved` và chính sách quản lý boot riêng, cần thống nhất với chính sách đó thay vì ghép tùy tiện hai cơ chế.

### 8.2. Tạo lại menu rồi kiểm tra

```bash
sudo update-grub
sudo grub-script-check /boot/grub/grub.cfg
```

Đọc kết quả `update-grub` để xác nhận có kernel mục tiêu, và không tiếp tục reboot nếu xuất hiện lỗi. Không sửa trực tiếp `/boot/grub/grub.cfg`: đó là tệp được sinh lại. Vai trò của `update-grub` được giải thích trong [tài liệu Ubuntu về GRUB 2](https://ubuntu.com/os/docs/latest/explanation/system-management/boot-process/about-grub2/).

`grub-script-check` kiểm tra cú pháp, không xác nhận đường dẫn mục tiêu đúng hay bảo đảm máy sẽ boot. Xem [manual của grub-script-check](https://manpages.ubuntu.com/manpages/noble/man1/grub-script-check.1.html).

Khởi động lại trong cửa sổ bảo trì, không chọn tay để kiểm tra mặc định mới; sau đó chạy `uname -r` và kiểm tra dịch vụ lần nữa. Luôn giữ console sẵn sàng.

## 9. Giữ đường cập nhật và xử lý nguyên nhân

### 9.1. Bảo vệ kernel tốt, không đóng băng cả hệ thống

Gói có số phiên bản như `linux-image-6.8.0-52-generic` khác với metapackage như `linux-generic`. Metapackage theo dõi kernel của nhánh đã chọn; gỡ nó có thể làm mất đường nhận kernel mới qua cập nhật thông thường. Xem [Ubuntu: Metapackages](https://ubuntu.com/project/docs/how-ubuntu-is-made/concepts/metapackages/).

Nếu cần bảo vệ kernel dự phòng khỏi việc dọn gói tự động, có thể đánh dấu **manual** các gói image/module của đúng kernel tốt đã cài. Ví dụ sau chỉ dành cho máy thực sự có các gói tương ứng:

```bash
sudo apt-mark manual linux-image-6.8.0-52-generic linux-modules-6.8.0-52-generic
```

Nếu kernel đó có `linux-modules-extra-VERSION`, giữ cả gói đó. Nếu dùng DKMS, giữ header tương ứng cùng các phụ thuộc cần thiết. Không đoán rằng mọi loại kernel đều có cùng bộ tên gói.

`manual` giúp giữ gói khỏi bị xem là phụ thuộc không còn cần; nó không đổi lựa chọn boot. `hold` chặn thay đổi gói theo cơ chế khác và cũng không chọn kernel trong GRUB. Không dùng `apt-mark hold 'linux-*'` hoặc tắt toàn bộ cập nhật như giải pháp lâu dài. Ý nghĩa `manual`, `hold`, `unhold` được mô tả tại [apt-mark](https://manpages.ubuntu.com/manpages/noble/man8/apt-mark.8.html).

Giữ mặc định kernel cũ phải có người phụ trách và thời điểm kiểm tra lại: kernel mới có thể được cài thành công nhưng vẫn không được sử dụng khi mặc định còn ghim vào kernel cũ.

### 9.2. Phân biệt lỗi module với lỗi kernel

Nếu có DKMS trên máy:

```bash
dkms status
```

Đối chiếu tên module, phiên bản driver và **kernel đích**. Trạng thái `installed` cho kernel A không chứng minh module đã có cho kernel B. Nếu build lỗi, đọc log dưới `/var/lib/dkms/` của đúng module và phiên bản, kiểm tra header đúng kernel. Không mặc định chạy lại build cho mọi kernel. DKMS quản lý module theo kernel và cung cấp trạng thái tương ứng; xem [manual DKMS của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/dkms.8.html).

Với hệ thống UEFI Secure Boot, nếu đã có `mokutil`:

```bash
mokutil --sb-state
```

Thông báo về chữ ký module hoặc khóa chưa được chấp nhận cần được đối chiếu với quy trình ký/enroll MOK được phép của hệ thống. Module build thành công chưa bảo đảm được kernel chấp nhận. Không mặc định tắt Secure Boot để làm mất thông báo lỗi. Cơ chế xác thực module được Canonical giải thích trong [UEFI Secure Boot](https://documentation.ubuntu.com/security/security-features/platform-protections/secure-boot/).

Với driver có thành phần userspace, cần xử lý một bộ phiên bản tương thích bằng công cụ đóng gói của Ubuntu. Không trộn bộ cài driver thủ công với APT trong lúc cứu hộ.

### 9.3. Chỉ sửa initramfs khi có bằng chứng liên quan

Không cần tạo lại initramfs chỉ để chọn một kernel cũ còn nguyên vẹn. Nếu đã xác định initramfs của một kernel cần được cập nhật, trên môi trường Ubuntu dùng `initramfs-tools` có cú pháp:

```bash
# Thay VERSION bằng phiên bản đầy đủ đã kiểm tra, không chạy nguyên văn.
sudo update-initramfs -u -k VERSION
```

`-u` cập nhật ảnh đã tồn tại, `-k` chỉ định kernel đích. Cần đủ dung lượng và mount đúng `/boot`; phải kiểm tra kết quả trước reboot. Không tùy tiện tạo lại toàn bộ ảnh và làm thay đổi luôn phương án dự phòng. Xem [manual update-initramfs](https://manpages.ubuntu.com/manpages/jammy/man8/update-initramfs.8.html); trên bản Ubuntu dùng công cụ tạo initramfs khác, theo tài liệu đúng bản đó.

### 9.4. Không coi gỡ kernel mới là bước bắt buộc

Có thể để kernel nghi lỗi trên đĩa để điều tra, trong khi boot kernel tốt. Nếu thật sự phải gỡ để giải phóng dung lượng hoặc theo quyết định quản trị, cần kiểm tra:

- Không gỡ kernel đang chạy hoặc kernel dự phòng đã kiểm chứng.
- Dùng tên gói chính xác từ `dpkg`, không dùng wildcard rộng hay xóa tệp trực tiếp.
- Mô phỏng giao dịch trước, đọc kỹ các gói phụ thuộc và metapackage bị ảnh hưởng.

Ví dụ **chỉ mô phỏng**, thay tên gói bằng đúng gói nghi lỗi đã xác minh:

```bash
sudo apt-get -s remove linux-image-6.8.0-53-generic
```

`-s` mô phỏng, không thực hiện giao dịch. Đây không phải hướng dẫn tiếp tục bỏ `-s`: nếu mô phỏng định gỡ cả metapackage hoặc thành phần thiết yếu, dừng và điều chỉnh kế hoạch. Xem [apt-get](https://manpages.ubuntu.com/manpages/noble/man8/apt-get.8.html). Không cần thực hành gỡ kernel trong bài tập dưới đây.

## 10. Thực hành tập trung trên VM dùng một lần

### Đề bài

Dùng một VM Ubuntu 24.04 LTS truyền thống, có GRUB, console VM và quyền `sudo`. Không dùng máy đang phục vụ dữ liệu thật. Chuẩn bị VM đã có **hai kernel đầy đủ từ kho Ubuntu**, trong cùng loại kernel; nếu chỉ có một, chưa đủ điều kiện làm bài này.

Không cài kernel cũ hết hỗ trợ để cố khớp số ví dụ. Dùng hai phiên bản thực có trên VM. Không cố gây panic, xóa module, làm hỏng initramfs hoặc thay driver để tạo sự cố.

Giả định học tập: kernel mới B bị nghi gây mất mạng. Bài thực hành chỉ mô phỏng quyết định chuyển về A, không chứng minh B có lỗi thật.

| Dữ kiện cần tự ghi | Giá trị |
|---|---|
| Bản Ubuntu và loại kernel | Lấy từ VM |
| A | Kernel trước đó, đủ image/initramfs/module |
| B | Kernel mới hơn trong cùng loại |
| Snapshot ban đầu | Tên snapshot của VM |
| Phép kiểm tra ứng dụng | Một dịch vụ hoặc tác vụ nhỏ đã biết hoạt động |

Thực hiện:

1. Tạo snapshot ban đầu. Ghi `uname -r`, danh sách gói kernel và mục GRUB.
2. Nếu chưa kiểm chứng A, chọn A bằng tay trong GRUB, boot bình thường và kiểm tra tác vụ đại diện. Nếu A lỗi, dừng bài, không ghim A.
3. Boot B bình thường để ghi trạng thái ban đầu. Không cần tạo lỗi.
4. Từ console, reboot và chọn A bằng tay. Xác nhận `uname -r` đúng A; kiểm tra mạng và tác vụ đã chọn.
5. Trên A, sao lưu `/etc/default/grub`, đặt A làm mặc định bằng tên mục đầy đủ, chạy `update-grub` và kiểm tra cú pháp.
6. Reboot mà không chọn tay. Xác nhận máy tự boot A và tác vụ hoạt động.
7. Khôi phục cấu hình GRUB gốc đã lưu trong bài, sau đó tạo lại menu:

```bash
sudo cp -a /etc/default/grub.before-kernel-rollback /etc/default/grub
sudo update-grub
sudo grub-script-check /boot/grub/grub.cfg
```

8. Trên VM này, giả định B vẫn hoạt động và cấu hình gốc chọn B. Reboot để kiểm tra `uname -r` và tác vụ. Nếu cấu hình gốc chọn mục khác, đối chiếu với giá trị ban đầu thay vì kết luận thất bại chỉ vì không thấy B.
9. Kết thúc bằng phục hồi snapshot ban đầu hoặc xóa VM dùng một lần.

Không thực hiện bước 7 trên máy có thay đổi cấu hình hợp lệ phát sinh sau bản sao lưu: khi đó chỉ hoàn tác đúng dòng đã sửa. Trong sự cố thật, chỉ bỏ mặc định A sau khi đã có kernel thay thế và kiểm chứng nó, không tự quay lại B đang hỏng.

### Tự đối chiếu kết quả

Bài đạt khi bạn có đủ bằng chứng:

- A và B được phân biệt bằng phiên bản thực tế, không bằng vị trí dòng trong menu.
- Lần chọn tay chạy A nhưng không gỡ B.
- Lần boot không can thiệp chạy đúng mặc định A đã đặt.
- Khôi phục cấu hình trả lại hành vi boot ban đầu của VM.
- Không mất kernel dự phòng, không tắt Secure Boot, không sửa driver hoặc xóa dữ liệu để tạo lỗi.

Nhật ký mẫu, không phải kết quả đã chạy:

```text
Trước thử nghiệm: B, tác vụ đạt.
Chọn tay A: uname = A, mạng đạt, tác vụ đạt.
Ghim mặc định A: reboot không chọn tay, uname = A, tác vụ đạt.
Hoàn tác cấu hình: uname khớp mặc định ban đầu, tác vụ đạt.
```

## 11. Cây quyết định ngắn khi gặp sự cố thật

```text
Còn vào được GRUB?
├─ Không → kiểm tra firmware/bootloader hoặc dùng môi trường cứu hộ.
└─ Có
   ├─ Không còn kernel tốt đầy đủ → snapshot hoặc khôi phục gói có kiểm soát.
   └─ Có kernel tốt
      ├─ Boot thường được → xác nhận thiết bị/dịch vụ, rồi chọn mặc định tạm.
      └─ Không boot thường được
         ├─ Recovery của kernel đó vào được → kiểm tra cấu hình/log có mục tiêu.
         └─ Recovery cũng lỗi → mở rộng chẩn đoán lưu trữ/driver/phần cứng.
```

## 12. Tiêu chí đóng sự cố

Việc khôi phục tạm thời và việc sửa dứt điểm cần được ghi riêng:

- **Khôi phục tạm thời:** kernel tốt đang chạy, thiết bị và dịch vụ hoạt động, mặc định boot đã được kiểm chứng, vẫn có đường cứu hộ.
- **Sửa dứt điểm:** nguyên nhân được xử lý hoặc có bản sửa được kiểm chứng; hệ thống trở lại kernel phù hợp đang được hỗ trợ; cấu hình ghim/hold tạm được rà soát; dọn gói được thực hiện sau cùng.
- **Hồ sơ tối thiểu:** kernel trước/sau, giao dịch liên quan, triệu chứng, kết quả kiểm tra, cấu hình đã đổi và cách hoàn tác.

Điểm cốt lõi là **boot kernel tốt trước, xác minh sau, chỉ sửa hoặc gỡ gói khi đã biết cần làm gì**. Một phương án cứu hộ tốt phải phục hồi được công việc mà vẫn giữ đường cập nhật bảo mật và đường quay về.
