# Môi trường GNOME, phiên đồ họa và công cụ Settings

Ubuntu Desktop không chỉ là một cửa sổ Terminal có thêm hình nền. Môi trường đồ họa giúp người dùng mở ứng dụng, sắp xếp cửa sổ, kết nối thiết bị và điều chỉnh trải nghiệm làm việc. Với quản trị viên, hiểu các thành phần này còn giúp phân biệt lỗi của một ứng dụng, lỗi của phiên đăng nhập và lỗi cấu hình hệ thống.

Bài này thuộc phần **Máy trạm Ubuntu**, sử dụng **Ubuntu Desktop 26.04 LTS với GNOME 50** làm mốc thực hành. Ubuntu 24.04 LTS sử dụng GNOME 46; một số tên mục và lựa chọn phiên khác nhau giữa hai bản. Không áp dụng nguyên xi các đường dẫn giao diện này cho Ubuntu Server không cài desktop, Kubuntu hoặc Xubuntu. [Nguồn: tổng quan thay đổi của Ubuntu 26.04 LTS](https://documentation.ubuntu.com/release-notes/26.04/summary-for-lts-users/).

Sau bài học, bạn có thể:

- Nhận diện GNOME Shell, màn hình đăng nhập và ứng dụng Settings.
- Kiểm tra phiên hiện tại thay vì đoán Wayland hay Xorg qua hình thức desktop.
- Tìm đúng nhóm thiết lập và hiểu phạm vi ảnh hưởng của thay đổi.
- Cấu hình hai màn hình qua một quy trình có bước xác nhận, kiểm tra và hoàn tác.

## 1. GNOME nằm ở đâu trong hệ thống?

### 1.1. Bản phân phối, desktop và ứng dụng là những lớp khác nhau

**Ubuntu** là bản phân phối Linux. **GNOME** là môi trường desktop được Ubuntu Desktop sử dụng và tùy biến. **GNOME Shell** cung cấp các chức năng giao diện cốt lõi như mở ứng dụng và chuyển cửa sổ; nó không phải Bash hay một shell dòng lệnh. [Nguồn: Ubuntu Manpage về GNOME Shell](https://manpages.ubuntu.com/manpages/resolute/man1/gnome-shell.1.html).

Có thể hình dung quá trình làm việc như sau:

```text
Màn hình đăng nhập GDM
          |
          | Xác thực tài khoản, khởi tạo phiên
          v
Phiên đồ họa của người dùng
  + GNOME Shell: tổng quan, cửa sổ, menu hệ thống
  + Ứng dụng: Files, trình duyệt, Terminal...
  + Settings: điều chỉnh các thiết lập được hỗ trợ
          |
          | Log Out
          v
Kết thúc phiên, trở về màn hình đăng nhập
```

Sơ đồ diễn tả vòng đời sử dụng, không có nghĩa mọi tiến trình nền của tài khoản đều bắt buộc kết thúc giống nhau khi đăng xuất.

Ubuntu bổ sung các thành phần như **Ubuntu Dock**, biểu tượng desktop và giao diện Yaru. Vì vậy, ảnh chụp GNOME nguyên bản có thể khác Ubuntu dù cùng phiên bản GNOME. Đặc biệt, thanh ứng dụng bên trái của Ubuntu là Ubuntu Dock, không phải dấu hiệu máy đang dùng một môi trường desktop khác. [Nguồn: About GNOME on Ubuntu](https://help.ubuntu.com/stable/ubuntu-help/gnome-on-ubuntu.html.fa).

### 1.2. Những vùng giao diện cần nhận ra

| Thành phần | Dùng để làm gì? | Điểm cần phân biệt |
| --- | --- | --- |
| Activities overview, màn hình tổng quan | Tìm ứng dụng, xem và chọn cửa sổ, tổ chức không gian làm việc | Không phải một thư mục chứa chương trình |
| Ubuntu Dock | Truy cập ứng dụng yêu thích và ứng dụng đang chạy | Biểu tượng ghim vẫn có thể còn khi ứng dụng đã đóng |
| Thanh trên cùng | Truy cập lịch, thông báo và menu hệ thống | Nội dung xuất hiện tùy trạng thái thiết bị |
| Quick Settings, thiết lập nhanh | Chỉnh nhanh âm lượng, độ sáng hoặc kết nối; mở Settings | Không trình bày toàn bộ tùy chọn cấu hình |
| Cửa sổ ứng dụng | Làm việc với một chương trình cụ thể | Đóng một cửa sổ không đồng nghĩa đăng xuất |
| Workspace, không gian làm việc | Nhóm các cửa sổ để giảm chồng chéo | Không tạo tài khoản hoặc phiên đăng nhập mới |

Nhấn **Super** để mở tổng quan rồi nhập tên ứng dụng. Phím này thường có biểu tượng Windows trên bàn phím PC. Bấm vùng trạng thái ở góc trên bên phải để mở menu hệ thống. Bố cục và biểu tượng có thể đổi, nhưng hai điểm vào này giúp bạn không phải ghi nhớ vị trí của mọi nút. [Nguồn: Visual overview of GNOME](https://help.ubuntu.com/stable/ubuntu-help/shell-introduction.html.en).

Một nhóm phím tắt đủ dùng khi bắt đầu:

| Phím | Tác dụng |
| --- | --- |
| `Super` | Chuyển giữa desktop và tổng quan |
| `Super+A` | Mở danh sách ứng dụng |
| `Super+Tab` | Chuyển cửa sổ |
| `Super+Page Up` / `Super+Page Down` | Chuyển workspace |
| `Super+L` | Khóa màn hình |
| `Super+V` | Mở danh sách thông báo |

Đây là các phím mặc định trong tài liệu Ubuntu; thiết lập cá nhân hoặc phần mềm máy ảo có thể chặn hay thay đổi chúng. [Nguồn: Useful keyboard shortcuts](https://help.ubuntu.com/stable/ubuntu-help/shell-keyboard-shortcuts.html).

## 2. Hiểu đúng phiên đồ họa

### 2.1. Wayland, Xorg và XWayland

**Phiên đồ họa** là môi trường làm việc được khởi tạo khi người dùng đăng nhập, gồm desktop và các thành phần phục vụ ứng dụng đồ họa.

- **Wayland** là giao thức giao tiếp giữa ứng dụng và bộ tổng hợp hiển thị, thường gọi là compositor.
- **Xorg** là một triển khai máy chủ hiển thị X11. Trong một phiên Xorg, ứng dụng làm việc qua cơ chế X11.
- **XWayland** là lớp tương thích để ứng dụng X11 hoạt động bên trong một phiên Wayland. Một ứng dụng dùng XWayland không biến cả desktop thành phiên Xorg.

Phân biệt phiên desktop với cơ chế hiển thị của từng ứng dụng rất quan trọng khi chẩn đoán vấn đề chia sẻ màn hình hoặc chữ bị mờ. Không nên kết luận “Wayland bị lỗi” chỉ từ một ứng dụng có biểu hiện bất thường.

**Khác biệt theo bản Ubuntu:**

| Bản dùng để đối chiếu | Điều cần biết |
| --- | --- |
| Ubuntu Desktop 24.04 LTS | Có phiên Xorg; lựa chọn thực tế tại màn hình đăng nhập còn phụ thuộc cấu hình và các thành phần đã cài |
| Ubuntu Desktop 26.04 LTS | Phiên Ubuntu GNOME chỉ chạy trên Wayland; ứng dụng X11 vẫn có thể chạy qua XWayland |

Việc bỏ phiên **Ubuntu on Xorg** bắt đầu từ Ubuntu 25.10, không phải một lỗi Settings trên 26.04. Không suy rộng điều này thành “mọi desktop Linux đều bỏ X11”. [Nguồn: ghi chú Wayland của Ubuntu 25.10](https://documentation.ubuntu.com/release-notes/25.10/#wayland), [ghi chú phiên Wayland của Ubuntu 26.04 LTS](https://documentation.ubuntu.com/release-notes/26.04/summary-for-lts-users/#wayland-session), [ghi chú Ubuntu 24.04 LTS](https://documentation.ubuntu.com/release-notes/24.04/).

### 2.2. Kiểm tra phiên thay vì suy đoán

Mở **Terminal từ desktop đang sử dụng**, không chạy trong một kết nối SSH đến máy khác. Lệnh sau chỉ đọc các biến môi trường:

```bash
printf 'Session type: %s\nDesktop: %s\n' \
  "$XDG_SESSION_TYPE" "$XDG_CURRENT_DESKTOP"
```

Kết quả minh họa cho phiên Ubuntu GNOME trên Wayland:

```text
Session type: wayland
Desktop: ubuntu:GNOME
```

Cách đọc:

- `wayland`: môi trường Terminal đang thuộc loại phiên Wayland.
- `x11`: loại phiên X11.
- `tty` hoặc giá trị trống: cần kiểm tra lại bạn đang ở đâu; không tự kết luận desktop bị hỏng.
- `ubuntu:GNOME`: chuỗi định danh desktop thường gặp; không phải số phiên bản GNOME.

`XDG_SESSION_TYPE` là thông tin về loại phiên, được mô tả trong tài liệu `pam_systemd`. Đây là dữ kiện chẩn đoán, không phải công tắc cấu hình: gõ `export XDG_SESSION_TYPE=x11` sẽ không chuyển desktop sang Xorg. Nếu đã đổi người dùng trong Terminal hoặc chạy qua môi trường trung gian, hãy mở Terminal mới trực tiếp từ phiên cần kiểm tra. [Nguồn: Ubuntu Manpage về pam_systemd](https://manpages.ubuntu.com/manpages/resolute/man8/pam_systemd.8.html).

Bạn cũng có thể mở **Settings → System → About → System Details** để xem thông tin hệ điều hành và phiên bản GNOME. Tên trường có thể được dịch theo ngôn ngữ giao diện. Ghi cả bản Ubuntu lẫn phiên bản GNOME khi mô tả sự cố, không chỉ ghi “máy dùng Linux”. [Nguồn: Find information about your operating system](https://help.ubuntu.com/stable/ubuntu-help/about-os.html.en).

### 2.3. Khóa màn hình không phải đăng xuất

| Thao tác | Tác động chính |
| --- | --- |
| Lock | Ngăn truy cập desktop khi bạn rời máy; ứng dụng vẫn chạy |
| Switch User | Cho người khác đăng nhập mà vẫn giữ phiên của bạn |
| Log Out | Kết thúc phiên làm việc đồ họa; cần lưu tài liệu trước |
| Suspend | Đưa máy vào trạng thái tiết kiệm điện, giữ trạng thái trong bộ nhớ |
| Restart / Power Off | Khởi động lại hoặc tắt máy, ảnh hưởng các phiên đang hoạt động |

Để quay lại màn hình chọn phiên, cần **Log Out**, không chỉ khóa màn hình. Ở các bản còn cung cấp phiên Xorg, có thể chọn tài khoản rồi dùng nút bánh răng tại màn hình đăng nhập nếu lựa chọn phiên xuất hiện. Trên 26.04, không tìm cách “bật lại” phiên GNOME Xorg bằng cách sửa tùy tiện cấu hình GDM. [Nguồn: thao tác thoát phiên của Ubuntu](https://help.ubuntu.com/stable/ubuntu-help/shell-exit.html), [mô tả chọn Ubuntu on Xorg trong ghi chú Ubuntu 22.04](https://documentation.ubuntu.com/release-notes/22.04/).

## 3. Dùng Settings đúng phạm vi

### 3.1. Mở và tìm thiết lập

Có hai cách mở Settings:

1. Nhấn `Super`, nhập **Settings** hoặc tên tương ứng trong ngôn ngữ đang dùng, rồi mở ứng dụng.
2. Mở menu hệ thống ở góc trên bên phải và chọn nút Settings.

Có thể tìm trực tiếp một bảng như **Displays** từ tổng quan thay vì mở Settings rồi duyệt từng mục. Ứng dụng này còn có tên chương trình là `gnome-control-center`, nhưng không được thiết kế để hiển thị mọi tùy chọn có thể có của GNOME. Thiếu một tùy chọn trong Settings không tự động có nghĩa hệ điều hành không hỗ trợ tính năng đó. [Nguồn: Ubuntu Manpage về gnome-control-center](https://manpages.ubuntu.com/manpages/noble/man1/gnome-control-center.1.html).

Bản đồ định hướng:

| Nhu cầu | Nhóm nên tìm | Xác nhận trước khi thay đổi |
| --- | --- | --- |
| Độ phân giải, tỷ lệ hiển thị, bố trí màn hình | Displays | Đang chọn đúng màn hình nào? |
| Loa, tai nghe và micro | Sound | Thiết bị đầu ra và đầu vào có khác nhau không? |
| Bố cục bàn phím và phím tắt | Keyboard | Đang đổi cách nhập hay đổi ngôn ngữ hiển thị? |
| Tốc độ con trỏ, thao tác touchpad | Mouse & Touchpad | Thiết bị cần chỉnh đã được nhận chưa? |
| Tiết kiệm điện, thời gian ngủ | Power | Máy đang dùng pin hay nguồn điện? |
| Khóa màn hình và quyền riêng tư | Privacy & Security | Thay đổi có làm lộ thông tin trên màn hình khóa không? |
| Chữ lớn và công cụ hỗ trợ | Accessibility | Cần tăng chữ hay tăng cả kích thước giao diện? |
| Thông tin máy và hệ điều hành | System → About | Đang xem thông tin hay sửa thuộc tính máy? |

Tên và cách nhóm các bảng có thể thay đổi theo bản phát hành. Khi một hướng dẫn không khớp, hãy tìm theo chức năng trước khi cài thêm công cụ.

### 3.2. Không phải mọi thay đổi đều có cùng phạm vi

Có ba phạm vi cần phân biệt:

- **Trong ứng dụng:** phóng to một trang web thường chỉ tác động nội dung ứng dụng đó.
- **Theo tài khoản desktop:** hình nền, nhiều tùy chọn giao diện hoặc khả năng truy cập là thiết lập của người đang đăng nhập.
- **Ở mức hệ thống:** quản lý tài khoản, một số thiết lập mạng hoặc thay đổi thuộc tính máy có thể cần quyền quản trị.

Mở Settings bằng tài khoản thông thường. Nếu một thao tác cần xác thực, đọc nội dung hộp thoại trước khi cung cấp mật khẩu; nút **Unlock** không phải bước bắt buộc cho mọi bảng. Không chạy toàn bộ Settings bằng `sudo` chỉ để chỉnh kích thước giao diện.

Cũng không xem Settings là công cụ thay thế mọi tác vụ quản trị. Cài gói APT/Snap, sửa cấu hình Netplan hoặc nâng cấp bản LTS là các quy trình riêng. Bài này không yêu cầu thực hiện chúng.

### 3.3. Độ phân giải, Scale và Large Text không thay thế nhau

- **Resolution, độ phân giải:** số điểm ảnh được xuất theo chiều ngang và dọc. Với màn hình LCD, dùng độ phân giải gốc thường cho hình ảnh rõ hơn so với hạ độ phân giải.
- **Scale, tỷ lệ hiển thị:** tăng kích thước đối tượng giao diện để phù hợp mật độ điểm ảnh.
- **Large Text, chữ lớn:** tăng kích thước chữ, không tương đương việc phóng toàn bộ desktop.
- **Zoom trong ứng dụng:** phù hợp khi chỉ nội dung của ứng dụng đó quá nhỏ.

Đổi độ phân giải chỉ để làm chữ lớn hơn có thể khiến hình ảnh kém sắc nét. Trước hết hãy xác định cần tăng chữ, nội dung ứng dụng hay toàn bộ giao diện. [Nguồn: thiết lập độ phân giải và Scale](https://help.ubuntu.com/stable/ubuntu-help/look-resolution.html.te), [thiết lập Large Text](https://help.ubuntu.com/stable/ubuntu-help/a11y-font-size.html.en).

## 4. Ví dụ xuyên suốt: chuẩn bị bàn làm việc hai màn hình

### 4.1. Dữ kiện và mục tiêu

Đây là tình huống thực hành giả định, không phải kết quả đo trên một máy cụ thể:

| Thuộc tính | Dữ kiện |
| --- | --- |
| Hệ điều hành | Ubuntu Desktop 26.04 LTS, phiên Ubuntu GNOME |
| Màn hình laptop | 14 inch, độ phân giải gốc 3840 × 2160 |
| Màn hình ngoài | 24 inch, độ phân giải gốc 1920 × 1080, đặt bên phải laptop |
| Hiện trạng | Hai màn hình đã được nhận; chữ và nút trên laptop quá nhỏ ở Scale 100% |
| Nhu cầu | Mở rộng desktop, dùng màn hình ngoài làm màn hình chính |
| Ràng buộc | Giữ độ phân giải gốc, không cài gói và không sửa tệp cấu hình hệ thống |

Mục tiêu cấu hình:

- Laptop: **3840 × 2160, Scale 200%**.
- Màn hình ngoài: **1920 × 1080, Scale 100%**.
- Chế độ **Join Displays**, không dùng Mirror.
- Sơ đồ màn hình phản ánh laptop bên trái, màn hình ngoài bên phải.
- Giữ cơ chế khóa màn hình khi rời bàn.

Scale 200% được chọn để minh họa cách xử lý mật độ điểm ảnh cao, không phải quy tắc bắt buộc cho mọi màn hình 14 inch. Cần đánh giá độ dễ đọc tại khoảng cách sử dụng thực tế.

### 4.2. Bước 1: ghi nhận trước khi chỉnh

Lưu tài liệu đang mở. Vào **System → About → System Details**, xác nhận bản Ubuntu và GNOME. Sau đó mở Terminal từ desktop, dùng lệnh kiểm tra phiên ở mục 2.2 và ghi lại loại phiên.

Mở **Displays**, ghi độ phân giải và Scale hiện tại của từng màn hình. Khi bảng này hoạt động, các số nhận diện xuất hiện trên màn hình để đối chiếu với sơ đồ. Không dùng suy đoán “màn hình số 1 chắc chắn là laptop”. [Nguồn: cấu hình màn hình bổ sung](https://help.ubuntu.com/stable/ubuntu-help/display-dual-monitors.html).

Chỉ tiếp tục ví dụ khi thấy cả hai màn hình. Nếu màn hình ngoài chưa được nhận, xử lý kết nối trước; đừng chọn một độ phân giải ngẫu nhiên cho màn hình laptop để bù lại.

### 4.3. Bước 2: tăng Scale đúng màn hình

1. Chọn màn hình laptop trong Displays.
2. Giữ **Resolution = 3840 × 2160**.
3. Chọn **Scale = 200%**.
4. Bấm **Apply**.
5. Chỉ bấm **Keep Changes** khi hình ảnh rõ, còn thấy nút xác nhận và giao diện dùng được.

Nếu hình ảnh biến mất hoặc cấu hình không phù hợp, không xác nhận giữ thay đổi. Hộp thoại thử cấu hình hiển thị có thời gian chờ để tự quay về thiết lập cũ. Không cắt nguồn ngay khi màn hình vừa đổi chế độ. [Nguồn: áp dụng và hoàn tác thiết lập hiển thị](https://help.ubuntu.com/stable/ubuntu-help/look-resolution.html.te).

Tại Scale 200%, có thể hiểu gần đúng không gian làm việc theo tọa độ logic của laptop là:

```text
Chiều rộng logic: 3840 / 2 = 1920
Chiều cao logic:  2160 / 2 = 1080
```

Độ phân giải tín hiệu vẫn là **3840 × 2160**; bạn không vừa hạ màn hình xuống 1920 × 1080. Cách chia này giúp lý giải vì sao nút và chữ lớn lên trong khi màn hình vẫn dùng độ phân giải gốc. Không dùng phép tính đó để khẳng định mọi ứng dụng đều vẽ chữ giống hệt nhau.

### 4.4. Bước 3: mở rộng desktop và đặt màn hình chính

1. Chọn chế độ **Join Displays**.
2. Chọn màn hình ngoài, giữ **1920 × 1080** và **Scale 100%**.
3. Kéo các hình chữ nhật trên sơ đồ để laptop nằm bên trái và màn hình ngoài nằm bên phải.
4. Chọn màn hình ngoài làm **Primary Display**.
5. Áp dụng, kiểm tra rồi xác nhận giữ thay đổi.

**Join Displays** cho phép cửa sổ đi từ màn hình này sang màn hình kia. **Mirror** hiển thị cùng nội dung trên hai màn hình nên không đạt yêu cầu mở rộng bàn làm việc. Việc chọn màn hình chính không có nghĩa màn hình còn lại bị tắt. [Nguồn: chế độ nhiều màn hình của Ubuntu](https://help.ubuntu.com/stable/ubuntu-help/display-dual-monitors.html).

Nếu các tùy chọn Scale trên máy không giống bài, kiểm tra lại bản Ubuntu, loại phiên và màn hình đã chọn. Không bật tùy chọn thử nghiệm bằng lệnh lấy từ hướng dẫn của một bản khác chỉ để làm giao diện khớp ví dụ.

### 4.5. Bước 4: kiểm chứng bằng công việc thật

Thực hiện lần lượt:

- Di chuyển con trỏ qua cạnh phải laptop: nó phải sang màn hình ngoài theo đúng sơ đồ.
- Kéo một cửa sổ Files hoặc Settings qua lại: kiểm tra kích thước có dễ dùng trên cả hai màn hình.
- Đọc cùng một đoạn văn bản: xác định vấn đề nằm ở cả desktop hay chỉ một ứng dụng.
- Kiểm tra độ phân giải vẫn là độ phân giải gốc của từng màn hình.
- Nhấn `Super+L`, mở khóa và kiểm tra phiên vẫn còn các cửa sổ đang làm việc.

Nếu chỉ chữ cần lớn hơn sau khi bố trí đã hợp lý, cân nhắc **Accessibility → Seeing → Large Text**. Không bật đồng thời Large Text, đổi Scale và đổi zoom ứng dụng ngay từ đầu, vì sẽ khó biết thay đổi nào giải quyết được vấn đề. [Nguồn: Change text size on the screen](https://help.ubuntu.com/stable/ubuntu-help/a11y-font-size.html.en).

Trong **Privacy & Security → Screen Lock**, kiểm tra **Automatic Screen Lock** vẫn bật. Việc màn hình tối đi để tiết kiệm điện và việc yêu cầu mật khẩu khi quay lại là hai điều cần kiểm tra riêng; đừng tắt khóa chỉ để tránh thao tác mở khóa. [Nguồn: Automatically lock your screen](https://help.ubuntu.com/stable/ubuntu-help/privacy-screen-lock.html.en).

Sau khi lưu hết tài liệu, có thể đăng xuất rồi đăng nhập lại để xác nhận cấu hình còn phù hợp với cùng tài khoản và cùng kết nối màn hình. Không cần khởi động lại toàn máy chỉ để kiểm tra một thay đổi Scale.

### 4.6. Kết quả tự đối chiếu

Hoàn thành khi tất cả các điều kiện sau đều đúng:

- [ ] Đã ghi được bản Ubuntu, GNOME và loại phiên thực tế.
- [ ] Hai màn hình hoạt động theo chế độ mở rộng, không phản chiếu.
- [ ] Laptop dùng 3840 × 2160 ở 200%; màn hình ngoài dùng 1920 × 1080 ở 100%.
- [ ] Hướng di chuyển con trỏ khớp cách đặt màn hình trên bàn.
- [ ] Màn hình ngoài được chọn làm màn hình chính.
- [ ] Chữ và nút dễ sử dụng; nếu một ứng dụng còn mờ thì đã ghi riêng tên ứng dụng.
- [ ] Khóa và mở khóa không làm mất công việc.
- [ ] Không cài thêm desktop, không sửa GDM và không đặt lại toàn bộ thiết lập.

Cấu hình màn hình trong phiên người dùng không phải bằng chứng rằng màn hình đăng nhập GDM cũng đã đổi giống hệt. Đó là hai ngữ cảnh khác nhau; mục tiêu của ví dụ chỉ là bàn làm việc sau khi đăng nhập.

## 5. Chẩn đoán có giới hạn, không đặt lại mọi thứ

Áp dụng bảng này cho chính tình huống hai màn hình ở trên:

| Biểu hiện | Kiểm tra đầu tiên | Tránh làm ngay |
| --- | --- | --- |
| Không thấy màn hình ngoài trong Displays | Nguồn màn hình, ngõ vào đang chọn, cáp và dock | Ép độ phân giải của một màn hình chưa được nhận |
| Chữ trên laptop vẫn nhỏ | Đã chọn đúng màn hình và xác nhận Keep Changes chưa? | Hạ độ phân giải trước khi kiểm tra Scale |
| Con trỏ đi sai cạnh | Vị trí các hình chữ nhật trong sơ đồ | Đổi màn hình chính rồi cho rằng nó sửa được hướng di chuyển |
| Chỉ một ứng dụng bị mờ | Zoom, tùy chọn hiển thị và phiên bản của ứng dụng đó | Kết luận ngay lỗi kernel hoặc cả phiên Wayland |
| Lệnh báo `tty` hoặc không có loại phiên | Terminal có thực sự được mở trong desktop cần kiểm tra không? | Sửa biến môi trường để làm kết quả thành `wayland` |
| Không thấy Ubuntu on Xorg trên 26.04 | Đối chiếu giới hạn phiên theo bản phát hành | Coi đây là lỗi và sửa cấu hình đăng nhập toàn máy |

Nguyên tắc là **quan sát → thay đổi một yếu tố → kiểm tra → giữ hoặc hoàn tác**. Không xóa toàn bộ cấu hình GNOME để xử lý một tùy chọn hiển thị. Không khởi động lại trình quản lý đăng nhập khi còn tài liệu chưa lưu: thao tác đó có thể kết thúc phiên đồ họa.

Nếu cần chuyển vấn đề cho người hỗ trợ, cung cấp bản Ubuntu, GNOME, loại phiên, mẫu màn hình, kết nối đang dùng, cấu hình trước/sau và phạm vi ảnh hưởng. Ảnh chụp không nên chứa tài liệu hoặc thông báo riêng tư.

## 6. Câu hỏi củng cố

1. **Vì sao không hạ độ phân giải laptop xuống 1920 × 1080 ngay từ đầu?**  
   Nhu cầu là làm giao diện dễ đọc, không phải giảm số điểm ảnh xuất ra. Scale 200% cho phép thử tăng kích thước giao diện trong khi giữ độ phân giải gốc.

2. **Mở thêm workspace có tạo một phiên Wayland mới không?**  
   Không. Workspace là cách tổ chức cửa sổ trong phiên đang có.

3. **Có thể đổi sang Xorg bằng cách gán lại `XDG_SESSION_TYPE` không?**  
   Không. Biến đó mô tả môi trường, không khởi tạo một phiên đồ họa khác. Trên Ubuntu GNOME 26.04 cũng không còn lựa chọn phiên Xorg.

4. **Sau khi khóa màn hình, một cửa sổ vẫn còn khi mở khóa. Điều đó có bất thường không?**  
   Không. Khóa giữ phiên làm việc; đăng xuất mới là thao tác kết thúc phiên đồ họa.

5. **Nếu ứng dụng trên màn hình ngoài bị mờ nhưng Settings vẫn rõ, bước tiếp theo là gì?**  
   Thu hẹp kiểm tra vào ứng dụng đó và các thiết lập của nó. Đây chưa phải bằng chứng cần đổi toàn bộ desktop hoặc cài lại hệ điều hành.

## Tóm tắt

GNOME là môi trường làm việc; GNOME Shell cung cấp giao diện cốt lõi; Settings là một công cụ điều chỉnh, không phải toàn bộ hệ thống quản trị. Khi xử lý máy trạm Ubuntu, hãy xác định đúng bản phát hành, phiên đồ họa và phạm vi thay đổi trước. Với hiển thị, phân biệt độ phân giải, Scale và chữ lớn, rồi kiểm chứng bằng thao tác thực tế. Một thay đổi nhỏ có đường hoàn tác thường có giá trị hơn một lần đặt lại toàn bộ desktop.
