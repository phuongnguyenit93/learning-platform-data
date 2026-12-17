# Phân biệt Xorg, Wayland và chẩn đoán lỗi phiên đồ họa

## 1. Mục tiêu và môi trường thực hành

Sau bài này, bạn có thể nhận diện loại phiên đồ họa, phân biệt lỗi ứng dụng với lỗi phiên đăng nhập, đọc đúng nhật ký và chọn phép kiểm tra ít rủi ro.

Môi trường thực hành là **Ubuntu Desktop 24.04 LTS dùng GNOME và GDM**, với tài khoản thông thường. Máy chủ Ubuntu không cài desktop không cần Xorg hoặc Wayland để chạy dịch vụ; không cài thêm desktop lên máy chủ chỉ để làm bài.

Không áp dụng máy móc hướng dẫn đổi phiên cho mọi bản Ubuntu. Ubuntu đã bỏ phiên GNOME trên Xorg từ **25.10**. Điều đó không đồng nghĩa ứng dụng X11 đều ngừng chạy. Trên bản khác, kiểm tra phiên thực tế và ghi chú phát hành trước khi thao tác. [Thông báo của Ubuntu về thay đổi từ 25.10](https://discourse.ubuntu.com/t/ubuntu-25-10-drops-support-for-gnome-on-xorg/62538).

> Trình tự an toàn: nhận diện phiên → khoanh vùng triệu chứng → đọc log đúng thời điểm → kiểm tra một giả thuyết. Không bắt đầu bằng việc gỡ driver, xóa cấu hình hoặc restart dịch vụ đăng nhập.

## 2. Các thành phần và vai trò

### 2.1. X11 và Xorg

**X11** là giao thức của hệ thống cửa sổ X. **Xorg** là một triển khai máy chủ X, phục vụ ứng dụng X11. Trong một phiên Xorg, cần phân biệt máy chủ X với trình quản lý cửa sổ và bộ tổng hợp hình ảnh. Nói “ứng dụng dùng X11” chưa cho biết desktop đang chạy Xorg hay ứng dụng đó đang đi qua Xwayland. [Tài liệu Xorg](https://xorg.freedesktop.org/archive/X11R7.5/doc/man/man1/Xorg.1.html).

### 2.2. Wayland và compositor

**Wayland** là giao thức giữa ứng dụng và compositor, không phải tên của một desktop. **Compositor** ghép nội dung cửa sổ thành hình ảnh cuối và định tuyến sự kiện nhập đến ứng dụng. Trong kiến trúc Wayland, compositor đồng thời là display server. Ứng dụng kết xuất vào bộ đệm rồi thông báo nội dung cập nhật cho compositor. Đây là mô hình khái quát, không có nghĩa toàn bộ hệ thống đồ họa chỉ còn một thành phần. [Kiến trúc Wayland](https://wayland.freedesktop.org/docs/book/Architecture.html).

### 2.3. GNOME Shell, Mutter, GDM và driver

- **GNOME Shell** cung cấp giao diện desktop như thanh trên cùng và tổng quan cửa sổ.
- **Mutter** là thư viện compositor/display server được GNOME Shell sử dụng; nó tham gia quản lý cửa sổ, tiêu điểm, không gian làm việc và màn hình.
- **GDM** quản lý đăng nhập đồ họa. Màn hình hỏi mật khẩu không phải chính phiên desktop cá nhân sau khi đăng nhập.
- **Kernel và driver GPU** nằm dưới tầng desktop. Cả Xorg lẫn compositor Wayland vẫn cần phần cứng và driver hoạt động đúng.

Vai trò Mutter được mô tả trong [tài liệu GNOME](https://gnome.pages.gitlab.gnome.org/mutter/); vai trò GDM và lựa chọn phiên có trong [kế hoạch kiểm thử GDM của Ubuntu](https://ubuntu.com/project/docs/maintainers/test-plans/desktop-team/GDM/).

Sơ đồ sau thể hiện quan hệ khái niệm, không phải toàn bộ luồng kết xuất GPU:

```text
Phiên Xorg:
  Ứng dụng X11 <-> Xorg + quản lý cửa sổ/compositor -> màn hình

Phiên Wayland, ứng dụng native:
  Ứng dụng Wayland <-> compositor Wayland -> màn hình

Phiên Wayland, ứng dụng X11:
  Ứng dụng X11 <-> Xwayland <-> compositor Wayland -> màn hình

  Kernel, driver GPU và thiết bị nhập hỗ trợ các tầng phía trên.
```

## 3. Xwayland và ý nghĩa vận hành

**Xwayland là máy chủ X chạy như một client Wayland**. Nó giúp ứng dụng X11 xuất hiện cùng ứng dụng Wayland trong phiên Wayland, nhưng không biến cả phiên thành Xorg. Khả năng tương thích không tuyệt đối, nhất là công cụ muốn quản lý cửa sổ hoặc truy cập cửa sổ khác theo cách X11 cũ. [Tài liệu Xwayland](https://wayland.freedesktop.org/docs/book/Xwayland.html).

Cần tách hai câu hỏi:

1. **Phiên đăng nhập dùng loại nào?** Kiểm tra thông tin phiên của hệ thống.
2. **Ứng dụng lỗi dùng backend nào?** Kiểm tra chức năng chẩn đoán của chính ứng dụng theo đúng phiên bản.

Nếu chỉ một nhóm ứng dụng X11 lỗi còn phần desktop khác hoạt động, Xwayland và backend ứng dụng là các nhánh cần điều tra. Một ứng dụng Wayland mở được chưa chứng minh đường tương thích X11 hoạt động tốt.

| Khía cạnh | Phiên Xorg/X11 | Phiên Wayland |
|---|---|---|
| Vai trò display server | Máy chủ X, tách về vai trò với quản lý/tổng hợp cửa sổ | Compositor đồng thời là display server |
| Ứng dụng X11 | Có thể kết nối trực tiếp máy chủ X | Có thể chạy qua Xwayland |
| Công cụ chỉ hiểu X11 | Quan sát thế giới X11 | Không xem kết quả là mô tả đầy đủ mọi cửa sổ Wayland |
| Một ứng dụng không vẽ được | Ưu tiên điều tra ứng dụng | Điều tra thêm backend native/Xwayland |
| Toàn desktop đứng | Phân biệt máy chủ X, desktop, driver | Phân biệt compositor, phiên người dùng, driver |

Đây là bảng định hướng điều tra, không phải bảng xếp hạng hiệu năng. Không kết luận “Wayland luôn nhanh hơn” hoặc “Xorg luôn ổn định hơn” khi chưa biết phiên bản, phần cứng và tác vụ.

## 4. Nhận diện đúng phiên

### 4.1. Kiểm tra trong terminal của desktop

Mở terminal trực tiếp trong desktop cần điều tra, không dùng `sudo`:

```bash
printf 'Session type: %s\n' "${XDG_SESSION_TYPE:-unset}"
printf 'Desktop: %s\n' "${XDG_CURRENT_DESKTOP:-unset}"
printf 'DISPLAY: %s\n' "${DISPLAY:-unset}"
printf 'WAYLAND_DISPLAY: %s\n' "${WAYLAND_DISPLAY:-unset}"
loginctl show-session self -p Name -p Type -p Class -p Desktop -p Remote -p State -p VTNr
```

`Type=wayland` và `Type=x11` là hai kết quả cần phân biệt. `Class=user` giúp tách phiên người dùng khỏi màn hình chào. `Remote` và `VTNr` bổ sung bối cảnh, không thay thế `Type`. [Các loại và lớp phiên trong systemd](https://www.freedesktop.org/software/systemd/man/255/sd_session_get_type.html).

Các biến môi trường chỉ là dấu hiệu hỗ trợ:

- Có `DISPLAY` không chứng minh đang dùng phiên Xorg; phiên Wayland có thể cung cấp nó cho ứng dụng X11.
- Terminal SSH, TTY, container hoặc mở qua dịch vụ người dùng có thể không thuộc phiên đồ họa cần điều tra.
- Tự đặt `XDG_SESSION_TYPE=wayland` chỉ đổi một chuỗi môi trường, không chuyển phiên hoặc khởi tạo compositor.

Xem [môi trường phiên của pam_systemd](https://www.freedesktop.org/software/systemd/man/255/pam_systemd.html) và [quan hệ ứng dụng X11 với Xwayland](https://wayland.freedesktop.org/docs/book/Xwayland.html).

### 4.2. Khi `self` không nhận diện được phiên cần tìm

Liệt kê các phiên:

```bash
loginctl list-sessions
```

Tìm phiên của đúng tài khoản và seat. Trong lệnh dưới, **thay `3` bằng ID thực** vừa tìm được:

```bash
loginctl show-session 3 -p Name -p Type -p Class -p Desktop -p Remote -p State -p VTNr
```

Đối chiếu `Name`, `Class` và `Type`. Không lấy phiên `greeter`, SSH hoặc TTY làm bằng chứng về desktop cá nhân. Khi có nhiều phiên cùng tài khoản, ghi rõ ID đã kiểm tra. `list-sessions` và `show-session` là lệnh quan sát; không dùng các lệnh `terminate-*` để nhận diện phiên. [Hướng dẫn loginctl](https://www.freedesktop.org/software/systemd/man/255/loginctl.html).

## 5. Khoanh vùng triệu chứng trước khi sửa

Ghi thời điểm lỗi, thao tác ngay trước đó và những gì vẫn hoạt động. “Màn hình đen” chưa đủ: còn con trỏ không, thấy màn hình đăng nhập không, chỉ màn hình ngoài đen hay cả hai, terminal có mở được không?

| Quan sát | Nhánh ưu tiên kiểm tra | Điều chưa thể kết luận |
|---|---|---|
| Chưa có màn hình đăng nhập | Display manager, kernel/driver, thiết bị hiển thị | Chưa biết phiên cá nhân có khởi động được không |
| Nhập mật khẩu rồi quay về màn hình đăng nhập | Quá trình khởi tạo phiên và log người dùng | Không mặc định mật khẩu sai hoặc GPU hỏng |
| Chỉ một ứng dụng không vẽ cửa sổ | Ứng dụng, backend, nguồn cài đặt | Không mặc định toàn bộ Wayland/Xorg lỗi |
| Mọi cửa sổ hoặc desktop đứng | Compositor, tài nguyên, kernel/driver | Không lấy một cảnh báo rời rạc làm nguyên nhân |
| Chỉ chia sẻ màn hình lỗi | Ứng dụng, chọn nguồn, portal/PipeWire | Không đồng nghĩa desktop không thể dùng Wayland |
| Chỉ một màn hình/cổng lỗi | Cáp, dock, cấu hình hiển thị, driver | Không đổi hàng loạt gói để thử vận may |

Bảng này là thứ tự điều tra đề xuất; từng nhánh vẫn cần dữ liệu thực tế.

Ghi bản Ubuntu, kernel và GNOME:

```bash
cat /etc/os-release
uname -r
gnome-shell --version
```

Nếu máy đã có `lspci`, đọc GPU PCI và driver kernel:

```bash
lspci -nnk | grep -A3 -Ei 'VGA|3D|Display'
```

Đọc `Kernel driver in use`, không nhầm với danh sách `Kernel modules` có khả năng hỗ trợ thiết bị. Lệnh này không chứng minh ứng dụng đang kết xuất bằng GPU nào. Với máy nhiều GPU, giữ thông tin của tất cả thiết bị liên quan. Nếu thiếu công cụ, ghi nhận điều đó thay vì cài gói giữa quá trình thu bằng chứng. [Tài liệu lspci của pciutils](https://github.com/pciutils/pciutils/blob/master/lspci.man).

## 6. Đọc nhật ký theo từng tầng

### 6.1. Display manager

```bash
systemctl status display-manager.service --no-pager --full
systemctl show display-manager.service -p Id --value
```

Lệnh thứ hai trả về tên unit thực tế. `active (running)` chỉ cho biết dịch vụ đang chạy, không chứng minh mọi phiên đăng nhập đều khỏe. `status` có thể trả mã khác 0 khi unit không hoạt động; hãy đọc kết quả trước khi coi công cụ bị hỏng. [Hướng dẫn systemctl](https://www.freedesktop.org/software/systemd/man/255/systemctl.html).

Nếu tên thực tế là `gdm.service`, đọc log như sau; nếu khác, dùng đúng tên đã nhận:

```bash
sudo journalctl -b -u gdm.service --since "-10 min" --no-pager
```

### 6.2. Tài khoản người dùng và kernel

```bash
journalctl -b --since "-10 min" "_UID=$(id -u)" --no-pager
sudo journalctl -b -k --since "-10 min" --no-pager
```

- `-b`: lần khởi động hiện tại.
- `--since`: mốc thời gian; điều chỉnh cho khớp lúc lỗi.
- `_UID=...`: bản ghi theo UID của người chạy lệnh.
- `-k`: thông điệp kernel.
- `--no-pager`: in trực tiếp, không mở trình phân trang.

Quyền đọc phụ thuộc cấu hình; chỉ dùng `sudo` khi được phép quản trị. `--user` là bộ lọc khác, hữu ích cho dịch vụ người dùng nhưng không nên hiểu là chứa mọi thông điệp của desktop. Log rỗng có thể do quyền, thời gian lưu hoặc bộ lọc. Nếu lỗi xảy ra trước reboot, dùng `journalctl --list-boots` để xem có log boot cũ không rồi chọn đúng boot, thay vì suy luận từ boot hiện tại. [Hướng dẫn journalctl](https://www.freedesktop.org/software/systemd/man/255/journalctl.html).

### 6.3. Đọc chuỗi sự kiện, không săn một từ khóa

Với mỗi đoạn log, đặt bốn câu hỏi:

1. Thông điệp có đúng thời điểm triệu chứng xuất hiện không?
2. Tiến trình/unit nào phát thông điệp đầu tiên liên quan?
3. Sau đó chỉ ứng dụng thoát, cả phiên kết thúc hay có GPU reset?
4. Điều kiện tái hiện là mọi lần đăng nhập hay chỉ một chức năng?

Một dòng chứa `failed` chưa tự chứng minh nguyên nhân. Không chỉ lọc mức `error`: thông điệp thông tin ngay trước đó có thể giải thích thiết bị vừa ngắt hoặc thứ tự khởi động. Giữ các dòng trước/sau và tách “đã quan sát” khỏi “đang nghi ngờ”.

Không giả định mọi máy có `/var/log/Xorg.0.log`. Xorg có cơ chế log riêng và vị trí phụ thuộc cách khởi chạy. Desktop Wayland không tạo log Xorg chỉ vì đang hiển thị hình ảnh. Bắt đầu bằng journal và đúng thành phần đang hoạt động; đừng tạo hoặc chép `xorg.conf` chỉ vì thiếu một file log. [Tùy chọn log của Xorg](https://xorg.freedesktop.org/archive/X11R7.5/doc/man/man1/Xorg.1.html).

## 7. Chọn bước kiểm tra không phá phiên

### 7.1. Chỉ ứng dụng bị lỗi

Ghi tên, phiên bản, nguồn cài đặt APT/Snap hoặc nguồn khác và thao tác gây lỗi. Xác định backend qua chức năng chẩn đoán được ứng dụng hỗ trợ. Khi so sánh, giữ các yếu tố khác nguyên trạng. Nếu vừa đổi backend, vừa đổi phiên bản ứng dụng, vừa đổi driver thì không biết thay đổi nào tạo khác biệt.

Không đặt biến ép backend trong cấu hình đăng nhập toàn cục để “sửa mọi ứng dụng”. Nếu tài liệu ứng dụng cho phép thử một backend khác, giới hạn phép thử vào ứng dụng đó và ghi cách hoàn tác. Không mở ứng dụng đồ họa bằng `sudo` để thử quyền; không tắt kiểm soát truy cập display cho mọi người để né lỗi kết nối từ SSH hoặc TTY.

### 7.2. Chỉ chia sẻ màn hình bị lỗi

Với đường chia sẻ dùng **ScreenCast portal**, ứng dụng tạo yêu cầu, chọn nguồn và nhận các luồng PipeWire khi thành công. Vì vậy có thể lỗi ở ứng dụng, backend portal hoặc đường truyền luồng dù desktop vẫn vẽ bình thường. Không mặc định mọi ứng dụng đều sử dụng cùng một đường chia sẻ. [Tài liệu ScreenCast portal](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.ScreenCast.html).

Ghi có xuất hiện hộp chọn màn hình/cửa sổ không và lỗi xảy ra trước hay sau khi chọn. Chỉ dùng nội dung thử không nhạy cảm; không cần chia sẻ desktop thật ra ngoài để kiểm tra. Không vô hiệu hóa cơ chế chọn nguồn hoặc quyền truy cập để né lỗi.

### 7.3. So sánh phiên Xorg với Wayland nếu máy còn cung cấp

1. Lưu công việc và kết thúc tác vụ quan trọng.
2. Đăng xuất bằng menu desktop, không chỉ khóa màn hình.
3. Tại GDM, chọn tài khoản rồi mở nút bánh răng để xem các phiên.
4. Chọn phiên cần thử, đăng nhập và xác nhận lại `Type`.
5. Lặp đúng thao tác, ghi kết quả rồi trở về lựa chọn ban đầu nếu cần.

Tên hiển thị phụ thuộc bản và phần cứng; đừng suy ra `Ubuntu` luôn là Wayland. Thiếu lựa chọn Xorg trên GNOME từ Ubuntu 25.10 là thay đổi thiết kế, không tự nó là lỗi GDM. [Kiểm thử lựa chọn phiên của Ubuntu](https://ubuntu.com/project/docs/maintainers/test-plans/desktop-team/GDM/), [thay đổi từ Ubuntu 25.10](https://discourse.ubuntu.com/t/ubuntu-25-10-drops-support-for-gnome-on-xorg/62538).

Nếu lỗi chỉ xuất hiện trên một loại phiên, bạn đã khoanh vùng đường đồ họa/tương thích, chưa xác định duy nhất một gói hoặc driver có lỗi. Phiên còn hoạt động có thể là giải pháp tạm thời, không phải bằng chứng đã sửa nguyên nhân gốc.

### 7.4. Khi desktop không phản hồi

Trên máy có bàn phím cục bộ, có thể thử `Ctrl`+`Alt`+`F3` để vào console văn bản; một số bàn phím cần thêm `Fn`. Đăng nhập rồi đọc phiên và log. Console này là một phiên `tty`, không chứng minh desktop đã chuyển sang X11. Dùng `VTNr` của phiên đồ họa để biết console cần quay về, không mặc định mọi máy dùng cùng phím F.

Nếu phiên đồ họa đã chết, nó có thể không còn trong danh sách. Console cũng có thể không truy cập được khi hệ thống treo sâu. Chuyển console chỉ là đường tiếp cận để quan sát, không phải cách sửa compositor.

Không thực hành restart GDM, giết GNOME Shell, kết thúc phiên hoặc reboot trên desktop có dữ liệu chưa lưu. Những thao tác đó có thể đóng ứng dụng. Trong Wayland, compositor là display server, nên cưỡng bức giết/thay thế nó không phải “làm mới giao diện” vô hại.

## 8. Thực hành tập trung trên Ubuntu: khoanh vùng lỗi chia sẻ màn hình

### 8.1. Tình huống và giới hạn

Máy Ubuntu Desktop 24.04 LTS dùng GNOME đăng nhập bình thường; cửa sổ, bàn phím và chuột hoạt động. Khi yêu cầu chia sẻ màn hình từ ứng dụng hỗ trợ ScreenCast portal, hộp chọn nguồn không xuất hiện. Bạn chưa được phép thay driver hoặc cấu hình GDM.

**Bài này chỉ thu thập dữ liệu và phân tích.** Không cần tham gia cuộc họp, chia sẻ màn hình ra ngoài, cài gói hoặc dừng dịch vụ. Nếu máy không có triệu chứng này, dùng dữ liệu mô phỏng bên dưới; không cố tạo lỗi.

### 8.2. Nhiệm vụ

1. Nhận diện phiên cá nhân theo phần 4.
2. Đọc trạng thái display manager theo phần 6.
3. Trong terminal của desktop, đọc các dịch vụ liên quan nếu có:

```bash
systemctl --user status xdg-desktop-portal.service xdg-desktop-portal-gnome.service pipewire.service --no-pager --full
journalctl --user -b -u xdg-desktop-portal.service -u xdg-desktop-portal-gnome.service -u pipewire.service --since "-10 min" --no-pager
```

Các tên unit dành cho Ubuntu GNOME của bài. Nếu báo không tìm thấy unit, ghi nguyên thông báo và xác định lại môi trường, không cài hàng loạt backend portal. Nếu log `--user` rỗng, đối chiếu truy vấn theo UID ở phần 6 và khả năng lưu log. Các lệnh trên chỉ quan sát, không restart dịch vụ. Cách kiểm tra trạng thái và đọc log dịch vụ được mô tả trong [tài liệu systemctl](https://www.freedesktop.org/software/systemd/man/255/systemctl.html) và [hướng dẫn ghi log Ubuntu](https://ubuntu.com/os/docs/latest/how-to/system-management/system-services/system-logging/).

4. Viết ba dòng: điều xác nhận được, giả thuyết ưu tiên và thông tin còn thiếu.

### 8.3. Dữ liệu mô phỏng để phân tích

Đây không phải kết quả đã chạy trên máy của bạn:

```text
Phiên cá nhân: Type=wayland, Class=user, Remote=no
DISPLAY và WAYLAND_DISPLAY đều có giá trị
Display manager: active (running)
Desktop và các cửa sổ thông thường: hoạt động
xdg-desktop-portal.service: active (running)
xdg-desktop-portal-gnome.service: failed
pipewire.service: active (running)
Backend portal chuyển failed đúng thời điểm yêu cầu chia sẻ bị lỗi
```

### 8.4. Tự đối chiếu

- **Đã xác nhận:** đây là phiên Wayland. Có `DISPLAY` không mâu thuẫn với điều đó. Phạm vi lỗi là chia sẻ màn hình, chưa phải toàn desktop.
- **Giả thuyết ưu tiên:** điều tra backend portal GNOME vì trạng thái lỗi trùng lúc yêu cầu. Chưa biết vì sao backend thất bại.
- **Chưa được kết luận:** GPU hỏng, Wayland không hỗ trợ chia sẻ, PipeWire chắc chắn truyền được hình hoặc đổi sang Xorg sẽ sửa tận gốc. `active` không phải phép thử chức năng đầu cuối.
- **Bước tiếp theo:** đọc log trước/sau thời điểm thất bại, ghi phiên bản và nguồn cài ứng dụng, rồi chọn bước sửa theo thông báo cụ thể. Chưa có thông báo thì chưa đề xuất lệnh thay hệ thống.

Bài hoàn thành khi bạn có ghi nhận ngắn, có căn cứ và không làm gián đoạn phiên. Mục tiêu là chẩn đoán đúng tầng, không tìm một “lệnh sửa mọi lỗi”.

## 9. Hồ sơ sự cố và tiêu chí kết thúc

Một hồ sơ hữu ích có:

- Bản Ubuntu, kernel, GNOME và phần cứng hiển thị liên quan.
- Loại phiên, ID và bối cảnh local/remote.
- Triệu chứng, thời điểm và cách tái hiện ngắn nhất.
- Phần vẫn hoạt động và phạm vi ứng dụng bị ảnh hưởng.
- Log đúng thời gian, đúng tiến trình/unit.
- Mỗi phép thử, kết quả và cách hoàn tác nếu có thay đổi.

Trước khi gửi log, xem lại tên tài khoản, hostname, đường dẫn tài liệu, tiêu đề cửa sổ và dữ liệu nhạy cảm. Chia sẻ đoạn cần thiết, không mặc định gửi toàn bộ journal hoặc crash dump.

Chỉ coi phương án sửa đã được kiểm chứng khi tác vụ ban đầu hoạt động trở lại trong điều kiện từng gây lỗi, chức năng liên quan không bị hỏng và không phải duy trì quyền truy cập quá rộng. Nếu chỉ đổi phiên để làm việc tiếp, ghi rõ đó là giải pháp tạm thời.

## 10. Ghi nhớ

- X11 là giao thức; Xorg là máy chủ X; Wayland có compositor đóng vai display server.
- Xwayland cho ứng dụng X11 chạy trong phiên Wayland, không biến phiên thành Xorg.
- Kiểm tra phiên và backend ứng dụng là hai việc khác nhau.
- GDM đang chạy không chứng minh phiên cá nhân hay chức năng chia sẻ đang khỏe.
- Đọc đúng phiên, đúng boot, đúng thời điểm trước khi thay cấu hình.
- Ưu tiên quan sát, phép thử có kiểm soát và bảo vệ dữ liệu chưa lưu.
