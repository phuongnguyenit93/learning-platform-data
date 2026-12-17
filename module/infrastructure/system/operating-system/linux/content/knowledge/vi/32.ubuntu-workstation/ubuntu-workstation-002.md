# Quản lý màn hình, độ phân giải, nhiều màn hình và DPI

## 1. Mục tiêu và phạm vi thực hành

Trong chương **Máy trạm Ubuntu**, cấu hình hiển thị là một công việc quản trị: phải chọn đúng chế độ, giữ khả năng khôi phục và phân biệt lỗi kết nối với lỗi giao diện. Mục tiêu không chỉ là “có hình”, mà là hình rõ, chữ dễ đọc, chuột di chuyển đúng hướng và cấu hình vẫn phù hợp khi tháo, cắm lại màn hình.

Sau bài học, bạn có thể:

- Phân biệt độ phân giải, mật độ điểm ảnh, tỷ lệ giao diện và tần số quét.
- Bố trí màn hình mở rộng, nhân bản hoặc chỉ sử dụng một màn hình.
- Chọn cách phóng to phù hợp mà không hạ độ phân giải một cách không cần thiết.
- Nhận biết giới hạn của công cụ X11 khi đang làm việc trong phiên Wayland.
- Thu thập bằng chứng trước khi quy lỗi cho trình điều khiển đồ họa.

Môi trường tham chiếu là **Ubuntu Desktop 24.04 LTS, GNOME**, không phải Ubuntu Server chỉ có dòng lệnh. Ubuntu 24.04 tích hợp GNOME 46 theo [ghi chú phát hành chính thức của Canonical](https://documentation.ubuntu.com/release-notes/24.04/). Các tên tiếng Anh như **Displays**, **Scale** và **Join Displays** được giữ để dễ tìm; bản dịch hoặc cách bố trí mục có thể khác theo bản cập nhật. Không áp dụng nguyên xi đường dẫn giao diện này cho Kubuntu hay Xubuntu.

Các lệnh trong bài là lệnh đọc thông tin, chạy bằng tài khoản đang đăng nhập desktop. Không cần dùng quyền quản trị chỉ để thay đổi bố cục màn hình của chính mình.

## 2. Sáu khái niệm không nên đánh đồng

| Khái niệm | Ý nghĩa | Câu hỏi giúp nhận diện |
|---|---|---|
| Độ phân giải tín hiệu | Số điểm ảnh ngang × dọc của chế độ đang xuất hình | Máy đang gửi bao nhiêu điểm ảnh đến màn hình? |
| Độ phân giải gốc, native | Lưới điểm ảnh vật lý của tấm nền | Tấm nền thực sự có bao nhiêu điểm ảnh? |
| Tỷ lệ khung hình | Tỷ số chiều ngang và chiều dọc | Nội dung có bị kéo méo hay xuất hiện viền đen không? |
| Tần số quét, Hz | Số lần làm mới hình mỗi giây | Chuyển động có mượt và kết nối có ổn định không? |
| Mật độ điểm ảnh, PPI | Số điểm ảnh vật lý trên mỗi inch | Cùng một số pixel sẽ chiếm diện tích lớn hay nhỏ? |
| Tỷ lệ giao diện, scale | Mức phóng to của thành phần giao diện | Nút, chữ và cửa sổ có đủ lớn để sử dụng không? |

### 2.1. Ưu tiên độ phân giải gốc rồi mới chỉnh kích thước

Hạ độ phân giải và tăng scale đều có thể làm giao diện trông lớn hơn, nhưng không tương đương. Với màn hình LCD, tín hiệu không khớp lưới điểm ảnh thường phải nội suy, dễ làm chữ kém sắc nét. Tăng scale giữ nguyên độ phân giải đầu ra và yêu cầu giao diện được vẽ lớn hơn.

Vì vậy, điểm xuất phát là **độ phân giải gốc + scale phù hợp**, không phải “chữ nhỏ thì giảm Resolution”. Tài liệu [Ubuntu về độ phân giải và tỷ lệ hiển thị](https://help.ubuntu.com/stable/ubuntu-help/look-resolution.html) giải thích sự khác biệt giữa độ phân giải gốc, nội suy và Scale.

Tần số quét là một trục riêng: 60 Hz không có nghĩa là 60 DPI, và 200% không có nghĩa là 200 Hz. Tần số màn hình cũng không đảm bảo ứng dụng sẽ tạo được từng ấy khung hình mỗi giây.

### 2.2. DPI và PPI

Trong trao đổi về desktop, “DPI” thường được dùng rộng để chỉ mật độ hoặc thiết lập kích thước giao diện. Cần tách:

- **PPI vật lý:** phụ thuộc số pixel và kích thước tấm nền; không tăng lên khi đổi một thiết lập phần mềm.
- **DPI logic:** quy ước mà một số hệ thống và ứng dụng dùng khi chuyển kích thước chữ, đơn vị bố cục sang pixel.
- **Scale:** lựa chọn của desktop hoặc ứng dụng để điều chỉnh kích thước hiển thị.

Với điểm ảnh vuông, màn hình ngang có độ phân giải gốc `W × H` và đường chéo `D` inch:

```text
PPI = sqrt(W² + H²) / D
```

Đây là cách tính gần đúng từ kích thước danh định của vùng hiển thị, không phải từ kích thước cả vỏ màn hình.

### 2.3. Không gian làm việc logic

Để ước lượng diện tích đặt cửa sổ khi dùng tỷ lệ `s`:

```text
Chiều rộng logic ≈ W / s
Chiều cao logic ≈ H / s

100% → s = 1
150% → s = 1,5
200% → s = 2
```

Đó là mô hình tính toán để chọn cấu hình, không phải cam kết mọi ứng dụng đều báo đúng cùng một kích thước. Thanh hệ thống, dock, cách làm tròn và cách ứng dụng xử lý tỷ lệ có thể ảnh hưởng phần sử dụng thực tế. Đổi scale không làm tấm nền mất bớt pixel vật lý.

## 3. Kiểm tra phiên làm việc trước khi chọn công cụ

Mở Terminal ngay trong desktop cần cấu hình:

```bash
cat /etc/os-release
printf 'Desktop: %s\nSession: %s\n' "$XDG_CURRENT_DESKTOP" "$XDG_SESSION_TYPE"
```

Biến `XDG_SESSION_TYPE` có thể nhận giá trị `wayland` hoặc `x11`; xem [manpage pam_systemd dành cho Ubuntu Noble](https://manpages.ubuntu.com/manpages/noble/man8/pam_systemd.8.html). Nếu biến rỗng, đừng tự kết luận đó là X11: kiểm tra **Settings → System → About** và thông tin hệ thống, hoặc mở lại Terminal từ đúng desktop.

| Phiên | Công cụ ưu tiên | Điều cần tránh |
|---|---|---|
| Wayland | Settings → Displays | Dùng kết quả `xrandr` như danh sách có thẩm quyền của mọi cổng màn hình vật lý |
| X11/Xorg | Settings → Displays; `xrandr` để đọc thêm thông tin | Sao chép tên cổng và mode từ máy khác |
| SSH, TTY, desktop từ xa | Xác định phiên và màn hình mà mình đang điều khiển trước | Suy cấu hình màn hình tại máy từ một phiên khác |

Trong Wayland, bộ tổng hợp hình của desktop điều khiển các đầu ra. Ứng dụng X11 có thể chạy qua lớp tương thích XWayland, nhưng điều đó không biến toàn bộ desktop thành phiên Xorg. Vì vậy, một lệnh X11 chạy được chưa đủ chứng minh nó có thể đổi cấu hình phần cứng.

Không thay đổi loại phiên chỉ để thử một lệnh tìm thấy trên mạng. Nếu cần so sánh hai loại phiên mà máy cung cấp, lưu công việc trước khi đăng xuất và ghi lại phiên nào tạo ra từng kết quả. Không mặc định mọi phiên bản Ubuntu đều có cùng lựa chọn tại màn hình đăng nhập.

## 4. Quy trình cấu hình bằng Displays

### 4.1. Chuẩn bị để có đường quay lại

Trước khi đổi:

1. Lưu tài liệu đang làm, nhất là khi sắp tháo dock hoặc thay đổi phiên.
2. Ghi lại màn hình đang hoạt động, vị trí tương đối, độ phân giải, scale và Hz.
3. Bật nguồn màn hình ngoài và chọn đúng đầu vào trên menu vật lý của nó.
4. Giữ ít nhất một màn hình đã biết hoạt động; chưa tắt màn hình laptop ngay.
5. Nếu chưa xác định được nguyên nhân lỗi, đổi từng nhóm thông số thay vì đổi đồng thời tất cả.

Một cấu hình có thể hiển thị đúng nhưng vẫn bất tiện: màn hình chính ở sai phía, con trỏ chỉ đi qua một đoạn cạnh rất hẹp hoặc cửa sổ mới mở ở màn hình khó nhìn. Kiểm tra trải nghiệm làm việc, không chỉ xem màn hình có sáng.

### 4.2. Chọn chế độ theo công việc

Mở Activities, tìm **Displays** trong Settings.

- **Join Displays:** mở rộng desktop. Dùng khi muốn đặt các cửa sổ khác nhau trên từng màn hình.
- **Mirror:** cùng nội dung trên hai màn hình, phù hợp chia sẻ trực tiếp với người đối diện hoặc trình chiếu.
- **Chỉ một màn hình:** tắt đầu ra không cần dùng sau khi đã xác nhận đầu ra còn lại hoạt động.

Trong sơ đồ Displays, đối chiếu số nhận diện với thiết bị thật rồi kéo các hình chữ nhật cho đúng vị trí trên bàn. Chọn **Primary Display** cho màn hình làm việc chính. Hướng dẫn thao tác này nằm trong [tài liệu Ubuntu về kết nối màn hình bổ sung](https://help.ubuntu.com/stable/ubuntu-help/display-dual-monitors.html).

**Primary không có nghĩa là duy nhất.** Chọn một màn hình làm chính không đồng nghĩa tắt các màn hình còn lại. Cách dock và cửa sổ ứng dụng xuất hiện còn phụ thuộc thiết lập desktop và ứng dụng.

### 4.3. Chọn thông số và xác nhận

Chọn đúng màn hình trước khi sửa. Thứ tự thực hành nên là:

```text
Chế độ sử dụng → Bố cục → Độ phân giải → Hướng xoay → Hz → Scale
```

Dùng mode mà thiết bị và đường kết nối thực sự cung cấp. Với màn hình đặt dọc, đổi Orientation để khớp cách xoay vật lý; sau đó kiểm tra lại cạnh tiếp giáp với màn hình bên cạnh.

Nhấn **Apply**, quan sát cả hình ảnh lẫn vị trí chuột, rồi mới chọn **Keep Changes**. Nếu không nhìn thấy hoặc hình bị lỗi, không xác nhận mù; chờ hộp thoại tự hoàn tác. Tài liệu [Ubuntu Displays](https://help.ubuntu.com/stable/ubuntu-help/look-resolution.html) mô tả thời gian thử 20 giây; khi thao tác, luôn theo bộ đếm thực tế trên máy.

Cơ chế thử của Settings không phải bảo đảm khôi phục cho mọi lệnh dòng lệnh, sự cố treo máy hay lỗi trình điều khiển.

### 4.4. Hạn chế của Mirror

Hai màn hình có thể có độ phân giải gốc khác nhau. Khi Mirror dùng một độ phân giải chung, một hoặc cả hai tấm nền có thể phải nội suy. Join Displays cho phép chọn độ phân giải riêng để tránh sự đánh đổi này, theo [Ubuntu: hình ảnh bị mờ khi kết nối nhiều màn hình](https://help.ubuntu.com/stable/ubuntu-help/look-display-fuzzy.html.en).

Đừng chỉnh hỏng cấu hình mở rộng đang tốt chỉ để buộc mọi màn hình có cùng thông số. Khi trình chiếu, lựa chọn còn phụ thuộc người xem, tỷ lệ máy chiếu và nội dung. Đồng thời kiểm tra thông báo hoặc dữ liệu riêng trước khi nhân bản màn hình.

## 5. Chọn scale, cỡ chữ và tỷ lệ phân số

### 5.1. Chọn đúng lớp cần điều chỉnh

| Hiện tượng | Điều chỉnh nên thử trước |
|---|---|
| Cả nút, biểu tượng và chữ đều quá nhỏ | Scale của màn hình |
| Kích thước nút ổn nhưng chữ hệ thống khó đọc | Large Text hoặc thiết lập chữ |
| Chỉ một trang web, tài liệu hoặc Terminal quá nhỏ | Zoom hoặc cỡ chữ của ứng dụng đó |
| Mọi thứ bị nhòe sau khi hạ độ phân giải | Trở về độ phân giải gốc rồi đánh giá lại scale |
| Chỉ một ứng dụng bị mờ | Kiểm tra ứng dụng và cách nó xử lý hiển thị trước |

Trong **Accessibility**, tìm **Seeing → Large Text** để tăng cỡ chữ. Nhiều ứng dụng cũng cho phóng to bằng `Ctrl++` và thu nhỏ bằng `Ctrl+-`, nhưng cần kiểm tra phím tắt của từng ứng dụng. Đây là những lựa chọn được nêu trong [hướng dẫn Ubuntu về cỡ chữ](https://help.ubuntu.com/stable/ubuntu-help/a11y-font-size.html.en).

Không bật đồng thời nhiều lớp phóng to rồi đánh giá kết quả như thể chỉ có một lớp: scale toàn màn hình, Large Text và zoom ứng dụng có thể cùng tác động. Ghi lại từng thay đổi để quay về điểm xuất phát.

### 5.2. Scale nguyên và scale phân số

100% và 200% tương ứng hệ số nguyên 1 và 2. Các mức như 125%, 150% hoặc 175% là **fractional scaling**, hữu ích khi hai mức nguyên không phù hợp.

Ubuntu đã đưa công tắc fractional scaling vào giao diện Display Settings từ bản 20.04, theo [bài giới thiệu chính thức của Canonical](https://ubuntu.com/blog/whats-new-in-ubuntu-desktop-20-04-lts). Thông tin lịch sử này không có nghĩa mọi bản phát hành, GPU và loại phiên đều có hành vi giống nhau.

Trên máy thực hành:

1. Thử mức nguyên trước để có mốc so sánh.
2. Nếu **Fractional Scaling** có trong Displays và cần mức trung gian, bật rồi chọn trong các mức máy cung cấp.
3. Đọc cảnh báo tại chỗ; kiểm tra chữ, cuộn trang, kéo cửa sổ, phát video và mức tiêu thụ điện.
4. So sánh cùng một ứng dụng trên từng màn hình, không chỉ ảnh chụp desktop trống.
5. Nếu chất lượng hoặc hiệu năng không chấp nhận được, quay về mốc cũ và cân nhắc chỉnh chữ hoặc zoom ứng dụng.

Một ứng dụng cũ có thể bị phóng từ ảnh đã vẽ thay vì tự vẽ lại phù hợp với tỷ lệ mới, nên trông mờ trong khi ứng dụng khác vẫn rõ. Đây là một hướng chẩn đoán, không phải kết luận rằng mọi ứng dụng X11 đều mờ hoặc mọi ứng dụng Wayland đều hoàn hảo.

Không dùng hàng loạt lệnh `gsettings` để bật tính năng thử nghiệm khi chưa biết chính xác bản GNOME, loại phiên và giá trị hiện có. Cũng không coi một giá trị “DPI chuẩn” duy nhất là cách sửa cho mọi tổ hợp màn hình.

## 6. Một ví dụ xuyên suốt: laptop HiDPI và màn hình làm việc ngoài

### 6.1. Đề bài

Đây là dữ liệu giả định để tính toán và thực hành, không phải kết quả đo từ một máy thật.

Một máy chạy Ubuntu Desktop 24.04 LTS trong phiên Wayland có hai màn hình:

| Thuộc tính | Laptop | Màn hình ngoài |
|---|---|---|
| Đường chéo vùng hiển thị | 13,3 inch | 27 inch |
| Độ phân giải gốc | 3840 × 2160 | 3840 × 2160 |
| Chế độ đã xác nhận được hỗ trợ | 3840 × 2160, 60 Hz | 3840 × 2160, 60 Hz |
| Vị trí vật lý | Bên trái | Bên phải |
| Vai trò | Cửa sổ phụ | Màn hình làm việc chính |

Đường kết nối ngoài đã được kiểm tra hỗ trợ mode nêu trên. Laptop vẫn mở nắp. Người dùng cần desktop mở rộng, giữ hình sắc nét và muốn thành phần giao diện có kích thước vật lý gần nhau trên hai màn hình.

Hãy chọn cấu hình khởi đầu, giải thích bằng PPI và nêu cách kiểm tra trước khi giữ thay đổi.

### 6.2. Tính toán và lựa chọn

Đường chéo tính theo pixel của cả hai tấm nền bằng nhau:

```text
sqrt(3840² + 2160²) ≈ 4405,8 pixel

Laptop:        4405,8 / 13,3 ≈ 331,3 PPI
Màn hình ngoài: 4405,8 / 27 ≈ 163,2 PPI
Tỷ số mật độ: 331,3 / 163,2 ≈ 2,03
```

Với cùng 100%, một thành phần có cùng số pixel sẽ nhỏ hơn rõ rệt trên laptop. Chọn laptop **200%**, màn hình ngoài **100%** là cấu hình khởi đầu hợp lý cho mục tiêu đã đặt ra.

Ước lượng một thành phần rộng 100 đơn vị logic, nếu ứng dụng tuân theo scale:

```text
Laptop ở 200%:
100 × 2 / 331,3 × 25,4 ≈ 15,3 mm

Màn hình ngoài ở 100%:
100 × 1 / 163,2 × 25,4 ≈ 15,6 mm
```

Hai kích thước gần nhau nhưng không bằng hệt nhau. Khoảng cách ngồi và thị lực vẫn có thể khiến người dùng muốn chọn khác; PPI giúp chọn điểm xuất phát, không thay quyết định về sự thoải mái.

Không gian logic dự kiến:

| Màn hình | Scale | Kích thước logic xấp xỉ |
|---|---:|---:|
| Laptop | 200% | 1920 × 1080 |
| Ngoài | 100% | 3840 × 2160 |

Vì vậy, hai tấm nền có cùng độ phân giải vật lý nhưng không có cùng diện tích bố trí cửa sổ logic. Sơ đồ màn hình trong Settings không cần có cùng kích thước với tỷ lệ đường chéo thiết bị trên bàn.

### 6.3. Thực hiện và nghiệm thu

Áp dụng quy trình ở mục 4 với các giá trị:

- Chế độ **Join Displays**.
- Màn hình laptop bên trái, màn hình ngoài bên phải.
- Màn hình ngoài là **Primary Display**.
- Giữ 3840 × 2160 và 60 Hz trên cả hai.
- Laptop 200%, màn hình ngoài 100%, hướng ngang.

Đây là bài thực hành chọn mức nguyên nên không cần bật fractional scaling. Sau Apply, kiểm tra:

1. Chuột từ cạnh phải laptop có sang cạnh trái màn hình ngoài tại vùng hai màn hình tiếp giáp không?
2. Cùng một cửa sổ khi kéo qua lại có chữ và nút dễ đọc, kích thước vật lý tương đối gần nhau không?
3. Có giữ được hai cửa sổ với nội dung độc lập không? Nếu không, kiểm tra lại chế độ Mirror.
4. Màn hình ngoài có thực sự đang chạy đúng mode và Hz đã chọn không?
5. Chữ có rõ trong cả ứng dụng thường dùng lẫn thành phần hệ thống không?

Nếu đạt, giữ cấu hình. Sau đó thử tháo/cắm lại màn hình ngoài và thử sau lần đăng nhập tiếp theo. Ghi nhận cấu hình có được nhớ lại cho đúng tổ hợp thiết bị hay không.

**Tự đối chiếu:** không chọn Mirror vì yêu cầu là mở rộng; không hạ laptop xuống 1920 × 1080 để giả lập 200%; không đặt cùng 100% chỉ vì cả hai đều là màn hình 4K. Sự khác biệt cần giải quyết ở đây là mật độ và diện tích logic, không phải thiếu pixel đầu ra.

## 7. Đọc thông tin bằng xrandr khi đang ở X11

Mục này bổ sung cách quan sát trên **phiên X11**, không phải cách thay thế Settings cho ví dụ Wayland phía trên.

Nếu `XDG_SESSION_TYPE` là `x11` và công cụ đã có, chạy:

```bash
xrandr --query
xrandr --listmonitors
```

`--query` liệt kê trạng thái đầu ra và các mode; `--listmonitors` hiển thị những monitor mà X server báo cáo. Tên đầu ra thực tế có thể khác nhau theo GPU và kết nối. Lấy tên từ chính máy, không mặc định laptop luôn là `eDP-1` hoặc màn hình ngoài luôn là `HDMI-1`.

Khi đọc kết quả, tìm trạng thái kết nối, mode hiện tại, tần số quét và vị trí đầu ra. Có thể đọc trợ giúp tại máy:

```bash
man xrandr
```

Tham chiếu tương ứng bản thực hành là [manpage xrandr của Ubuntu Noble](https://manpages.ubuntu.com/manpages/noble/man1/xrandr.1.html).

Hai giới hạn quan trọng:

- Tham số `--dpi` thay đổi thông tin kích thước/DPI mà X server báo cáo, không thay mật độ vật lý của tấm nền và không phải công tắc scale phổ quát cho mọi ứng dụng.
- `--scale` là phép biến đổi hình đầu ra, không đồng nghĩa với Scale của GNOME. Không sao chép công thức từ hai cơ chế như thể chúng là một.

Bài học không yêu cầu chạy lệnh sửa đầu ra, thêm modeline hay tắt màn hình bằng dòng lệnh. Nếu Settings đã giải quyết đúng yêu cầu, thêm một cấu hình Xorg cố định chỉ làm tăng số nơi có thể mâu thuẫn.

## 8. Chẩn đoán theo triệu chứng, từ ít rủi ro đến sâu hơn

| Triệu chứng | Kiểm tra đầu tiên | Bước tiếp theo có mục tiêu |
|---|---|---|
| Màn hình ngoài báo không có tín hiệu | Nguồn, đầu vào, dây và đầu cắm | Bỏ dock/adapter, thử đường nối trực tiếp nếu có |
| Không thấy độ phân giải gốc | Màn hình được nhận diện đúng chưa? | Kiểm tra thông số cả cổng, dây, dock và màn hình |
| Có độ phân giải cao nhưng thiếu Hz mong muốn | Mode kết hợp độ phân giải + Hz | So sánh khả năng của toàn bộ đường tín hiệu, không chỉ màn hình |
| Toàn màn hình mờ | Độ phân giải gốc và chế độ Mirror | Giữ native, thử mức scale nguyên làm mốc |
| Chỉ một ứng dụng mờ | Cùng ứng dụng ở các mức scale | Kiểm tra phiên bản và hỗ trợ hiển thị của ứng dụng |
| Chuột đi sang sai phía | Sơ đồ bố cục | Sửa vị trí và cạnh tiếp giáp trong Displays |
| Giao diện quá lớn dù Scale hợp lý | Large Text và zoom ứng dụng | Bỏ từng lớp phóng to để xác định lớp gây ra |
| Lỗi sau khi cắm dock lại | So sánh trực tiếp và qua dock | Ghi lại tổ hợp thiết bị nào làm lỗi xuất hiện |

### 8.1. Vì sao thiếu mode không nhất thiết là lỗi Ubuntu?

Khả năng xuất hình là kết quả của cả chuỗi:

```text
GPU → cổng xuất → dây/adapter/dock → đầu vào màn hình → mode màn hình chấp nhận
```

Màn hình cung cấp dữ liệu nhận diện và các chế độ hỗ trợ, thường qua EDID. Nếu dữ liệu không được đọc đúng hoặc một mắt xích giới hạn đường truyền, danh sách mode có thể bị thu hẹp.

Đầu cắm USB-C cùng hình dạng không bảo đảm mọi cổng hay dây đều truyền video. Tương tự, dòng “hỗ trợ 4K” chưa nói đủ tần số quét, cấu hình nhiều màn hình và điều kiện kết nối. Đối chiếu tài liệu phần cứng cụ thể trước khi mua dây hoặc kết luận GPU hỏng.

Không bắt đầu bằng việc ép mode vượt thông số, chép EDID từ màn hình khác hay xóa cấu hình desktop. Một thử nghiệm có kiểm soát như nối trực tiếp giúp phân biệt đường truyền với thiết lập phần mềm tốt hơn.

### 8.2. Khi Apply làm mất hình

- Nếu vừa thay đổi trong Settings, chờ cơ chế hoàn tác, không bấm giữ thay đổi khi chưa nhìn rõ.
- Nếu lỗi chỉ ở màn hình ngoài, quay lại màn hình đang hoạt động; có thể tháo kết nối ngoài để trở về cấu hình đơn.
- Nếu đã giữ cấu hình nhưng vẫn có hình, mở lại Displays và phục hồi các giá trị đã ghi trước đó.
- Nếu toàn bộ desktop không khôi phục hoặc bị treo, chuyển sang quy trình xử lý phiên đồ họa; không ngắt nguồn ngay khi còn khả năng lưu dữ liệu.

Không khởi động lại display manager như một “lệnh thử vô hại”: hành động đó có thể kết thúc phiên và làm mất công việc chưa lưu.

### 8.3. Thông tin cần ghi trước khi chuyển hỗ trợ

Một báo cáo hữu ích gồm:

- Phiên bản Ubuntu, loại phiên Wayland/X11 và phiên bản desktop.
- GPU và trình điều khiển đang dùng, lấy từ thông tin hệ thống hoặc công cụ quản trị phần cứng.
- Màn hình, cổng, adapter/dock và cách nối thực tế.
- Native resolution; các mode đang được cung cấp; mode đã chọn.
- Scale trên từng màn hình và các lớp tăng chữ/zoom đã bật.
- Lỗi xảy ra ở mọi ứng dụng hay chỉ một ứng dụng.
- Kết quả thử nối trực tiếp, thay dây hoặc trở về cấu hình đơn.

Ảnh chụp màn hình không thể hiện đầy đủ độ nhòe do tấm nền nội suy, lỗi cáp hoặc kích thước vật lý của chữ. Khi cần ảnh chụp bằng điện thoại để bổ sung, tránh đưa nội dung riêng tư vào báo cáo.

## 9. Checklist hoàn thành

- [ ] Biết mình đang cấu hình đúng phiên desktop, không phải phiên từ xa khác.
- [ ] Giữ độ phân giải gốc khi có thể; chọn Hz trong khả năng thực tế.
- [ ] Chọn Join, Mirror hoặc một màn hình đúng với mục đích.
- [ ] Màn hình chính và bố cục khớp cách sử dụng trên bàn.
- [ ] Chữ đủ đọc; phân biệt được scale toàn màn hình và zoom ứng dụng.
- [ ] Hiểu hai màn hình cùng độ phân giải có thể cần scale khác nhau.
- [ ] Đã kiểm tra trước khi giữ thay đổi và biết cách quay lại.
- [ ] Đã thử tháo/cắm lại thiết bị và ghi nhận cấu hình sau đăng nhập.
- [ ] Khi còn lỗi, có bằng chứng cụ thể thay vì kết luận chung “Linux không hỗ trợ”.

**Nguyên tắc cốt lõi:** giữ hình đúng với khả năng thiết bị, chỉnh kích thước ở đúng lớp, dùng công cụ phù hợp với phiên và chỉ giữ cấu hình sau khi kiểm tra.

