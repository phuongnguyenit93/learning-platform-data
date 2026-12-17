# Thiết lập bàn phím, bộ gõ tiếng Việt và ngôn ngữ hệ thống

## Mục tiêu và môi trường thực hành

Sau bài này, bạn có thể thiết lập một máy trạm Ubuntu để gõ tiếng Việt có dấu, giữ bố cục phím phù hợp với bàn phím thật, chọn ngôn ngữ giao diện và kiểm tra định dạng vùng. Bạn cũng biết phân biệt lỗi bộ gõ với lỗi locale để tránh sửa nhầm toàn bộ hệ thống.

Ví dụ sử dụng **Ubuntu Desktop 24.04 LTS với GNOME**, tài khoản người dùng thông thường có quyền `sudo` khi cài gói. Không áp dụng nguyên xi đường dẫn giao diện cho Kubuntu, Xubuntu hoặc máy chủ không có desktop. Tên và vị trí một số nút có thể khác giữa các bản Ubuntu; có thể tìm trực tiếp tên bảng thiết lập trong Activities.

Các lệnh bên dưới dành cho máy thực hành bạn được phép quản trị. Bài viết không yêu cầu đổi kernel, cấu hình mạng, thêm PPA hay thay đổi trình quản lý đăng nhập.

## 1. Phân biệt các lớp cấu hình

Một máy có menu tiếng Anh vẫn gõ tiếng Việt bình thường. Ngược lại, đổi menu sang tiếng Việt chưa chắc đã có bộ gõ Telex.

| Lớp | Vai trò | Lựa chọn trong ví dụ |
|---|---|---|
| Bàn phím vật lý | Hình dạng và ký hiệu in trên phím | Bàn phím QWERTY US |
| Keyboard layout | Ánh xạ phím sang ký tự | English (US) |
| Input method framework | Kết nối ứng dụng với bộ máy xử lý chuỗi gõ | IBus |
| Input method engine | Biến chuỗi phím thành chữ tiếng Việt | Unikey, kiểu gõ Telex |
| Ngôn ngữ giao diện | Ngôn ngữ menu, thông báo, trợ giúp | Giữ English |
| Định dạng vùng | Cách trình bày ngày, số, tiền tệ | Vietnamese / Vietnam |
| Mã hóa văn bản | Cách biểu diễn ký tự thành byte trong tệp | UTF-8 |

IBus là framework; `ibus-unikey` là gói engine tiếng Việt dùng Unikey. Đây là gói có trong kho Ubuntu 24.04 LTS, không phải chương trình UniKey cho Windows chạy qua Wine. Xem [thông tin gói ibus-unikey của Ubuntu](https://packages.ubuntu.com/noble/ibus-unikey).

**Nguồn nhập (Input Source)** trong GNOME có thể là layout thuần hoặc engine của IBus. Một mục chỉ mang tên “Vietnamese” không nhất thiết cung cấp cách gõ Telex mà bạn đang cần.

## 2. Tình huống xuyên suốt

Bạn chuẩn bị máy làm việc cho một người viết tài liệu tiếng Việt và dùng công cụ kỹ thuật có giao diện tiếng Anh.

Yêu cầu:

- Bàn phím US gõ đúng các ký hiệu như `@`, `:`, `/` khi dùng nguồn English (US).
- Có thể chuyển sang Unikey và gõ “Tôi đang học Ubuntu.”
- Menu Ubuntu vẫn bằng tiếng Anh.
- Định dạng vùng được đặt theo Việt Nam.
- Thiết lập còn dùng được sau khi đăng xuất rồi đăng nhập lại.
- Không thay đổi ngôn ngữ của tài khoản khác hoặc màn hình đăng nhập.

Ta sẽ thay đổi từng lớp, kiểm tra ngay sau mỗi bước. Không cài đồng thời nhiều framework để thử vận may.

### Chuẩn bị và ghi lại trạng thái ban đầu

Lưu tài liệu đang mở vì có bước đăng xuất. Ghi lại hoặc chụp lại danh sách Input Sources, ngôn ngữ và Formats hiện tại để có thể hoàn nguyên.

Mở Terminal **ngay trong phiên desktop đang sử dụng**, không phải một phiên SSH rồi suy luận cho desktop:

```bash
cat /etc/os-release
printf 'Desktop: %s\nSession: %s\n' "$XDG_CURRENT_DESKTOP" "$XDG_SESSION_TYPE"
locale
locale -a
```

- `/etc/os-release` giúp xác định đúng bản Ubuntu trước khi tra tài liệu.
- `XDG_SESSION_TYPE` thường giúp phân biệt phiên Wayland với X11.
- `locale` phản ánh môi trường của tiến trình hiện tại; `locale -a` liệt kê locale đã có trên máy. Hai kết quả trả lời hai câu hỏi khác nhau. Xem [hướng dẫn locale(1) trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man1/locale.1.html).

Đừng đổi một biến chỉ vì nó khác máy của người khác. Một máy dùng giao diện tiếng Anh và định dạng Việt Nam có thể có nhiều giá trị `LC_*` khác nhau một cách hợp lệ.

## 3. Bước 1: Chốt bố cục bàn phím trước

Trong Activities, tìm **Keyboard** để mở bảng thiết lập bàn phím. Ở **Input Sources**, giữ hoặc thêm **English (US)**, phù hợp với bàn phím của tình huống.

Mở trình soạn thảo văn bản, chọn nguồn English (US) rồi kiểm tra:

```text
qwerty
1234567890
@ : / [ ] { }
```

Nếu phím in `@` cho ra ký tự khác, hãy sửa layout trước khi xử lý dấu tiếng Việt. Dùng lựa chọn xem sơ đồ bàn phím để đối chiếu. Giữ một nguồn Latin quen thuộc làm đường lui, nhất là khi cần nhập lệnh hoặc mật khẩu.

Đổi nguồn bằng `Super+Space`; chiều ngược lại thường là `Shift+Super+Space`. Nếu phím tắt không hoạt động, xem mục **Typing** trong phần tùy chỉnh Keyboard Shortcuts thay vì tự giả định `Ctrl+Shift`. Tham khảo [hướng dẫn nguồn nhập và phím tắt của Ubuntu](https://help.ubuntu.com/stable/ubuntu-help/keyboard-layouts.html).

> Không dùng thao tác đăng nhập thật để thử ký hiệu phím. Hãy thử trong văn bản không nhạy cảm; tuyệt đối không ghi mật khẩu vào tài liệu kiểm tra.

## 4. Bước 2: Cài engine tiếng Việt từ kho Ubuntu

Trong Terminal:

```bash
sudo apt update
apt policy ibus-unikey
sudo apt install ibus-unikey
```

Đọc phần tóm tắt của APT trước khi xác nhận. `apt update` cập nhật danh mục gói, không phải lệnh tự nâng cấp toàn bộ máy. `apt policy` cho biết bản đã cài, bản ứng viên và nguồn cung cấp.

Nếu APT báo không tìm thấy gói hoặc không có bản ứng viên, kiểm tra phiên bản Ubuntu, kết nối và nguồn APT trước. Không khắc phục bằng cách chép ngẫu nhiên lệnh thêm PPA từ một hướng dẫn khác.

Sau khi cài xong, **đăng xuất rồi đăng nhập lại** để phiên mới nhận engine. Không cần khởi động lại cả máy chỉ để làm mới phiên người dùng.

GNOME thông thường sử dụng IBus và kích hoạt engine qua Input Sources. Với cấu hình mặc định phù hợp, không cần chạy `im-config` để thay framework. Đây là điểm được nêu trong [hướng dẫn im-config của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/im-config.8.html).

Tránh các thao tác sau trong luồng cài đặt thông thường:

- Chạy `sudo ibus-setup` hoặc khởi chạy daemon IBus bằng root.
- Cài thêm Fcitx chỉ vì engine vừa cài chưa xuất hiện trong phiên cũ.
- Chép đồng loạt `GTK_IM_MODULE`, `QT_IM_MODULE`, `XMODIFIERS` vào tệp môi trường.
- Dùng `setxkbmap` để thay cho việc cấu hình nguồn nhập của phiên GNOME.

Các thao tác này chạm vào những lớp khác nhau và có thể làm việc chẩn đoán khó hơn.

## 5. Bước 3: Thêm Unikey và chọn cách gõ

Mở lại Keyboard, thêm nguồn nhập thuộc ngôn ngữ **Vietnamese**, rồi chọn engine **Vietnamese (Unikey)**. Tên có thể được dịch; cần nhận diện phần **Unikey**, không chỉ chọn layout Vietnamese thuần.

Đích cuối cùng là có hai nguồn:

```text
English (US)
Vietnamese (Unikey)
```

Chọn Unikey từ chỉ báo nguồn nhập trên thanh trên cùng. Trong phần tùy chọn của engine, đặt:

| Tùy chọn | Giá trị thực hành | Lý do |
|---|---|---|
| Kiểu gõ | Telex | Dùng quy tắc phím chữ trong ví dụ |
| Bảng mã đầu ra | Unicode | Phù hợp văn bản Unicode hiện đại |
| Chế độ tiếng Việt | Bật | Tránh nhầm engine đang ở chế độ tiếng Anh |

Không chọn bảng mã cũ như TCVN3 hay VNI Windows cho tài liệu UTF-8 mới. “VNI” trong **kiểu gõ** là quy tắc nhập bằng số; nó khác với “VNI Windows” trong **bảng mã**. Chọn kiểu gõ và chọn bảng mã là hai quyết định riêng.

### Thử một đoạn ngắn có thể đối chiếu

Mở trình soạn thảo văn bản bình thường, không dùng ô mật khẩu. Chọn nguồn Unikey và gõ lần lượt theo Telex:

| Chuỗi phím | Kết quả mong đợi |
|---|---|
| `aa` | â |
| `aw` | ă |
| `dd` | đ |
| `as` | á |
| `Tooi ddang hocj Ubuntu.` | Tôi đang học Ubuntu. |

Trong câu cuối, `oo` tạo ô, `dd` tạo đ và `j` đặt dấu nặng cho “học”. Nhấn khoảng trắng hoặc dấu câu để kết thúc từ trước khi đánh giá kết quả.

Sau đó chuyển về English (US), gõ lại `aa dd as`. Chúng phải còn là các chữ Latin như đã gõ. Phép thử này chứng minh bạn kiểm soát được việc chuyển nguồn nhập, thay vì chỉ thấy một câu có dấu nhờ tính năng của riêng ứng dụng.

Lưu một tệp thử dưới dạng UTF-8, đóng rồi mở lại. Nếu tệp mở lại vẫn có dấu đúng, bạn đã kiểm tra thêm đường đi từ nhập liệu đến lưu trữ.

## 6. Bước 4: Cài hỗ trợ ngôn ngữ và chọn định dạng vùng

**Language pack không thay thế engine Unikey.** Các thành phần dịch giao diện và engine nhập liệu phục vụ mục đích khác nhau.

Nếu máy chưa có hỗ trợ tiếng Việt, tìm **Language Support** trong Activities, hoặc mở **Region & Language → Manage Installed Languages** nếu giao diện cung cấp nút này. Trong **Install / Remove Languages**, chọn Vietnamese rồi áp dụng. Việc tải gói cần quyền quản trị và kết nối tới kho phần mềm. Xem [hướng dẫn cài ngôn ngữ của Ubuntu](https://help.ubuntu.com/stable/ubuntu-help/prefs-language-install.html.en).

Với yêu cầu giữ menu tiếng Anh:

1. Mở bảng **Region & Language** bằng ô tìm kiếm trong Activities.
2. Giữ **Language** của tài khoản là English.
3. Đặt **Formats** thành Vietnamese / Vietnam.
4. Lưu, rồi đăng xuất và đăng nhập lại khi được yêu cầu.

Ngôn ngữ hiển thị và định dạng vùng được chọn riêng. Xem phần xem trước để biết ngày và số được trình bày ra sao, thay vì đoán chỉ từ tên quốc gia. Tham khảo [hướng dẫn định dạng vùng của Ubuntu](https://help.ubuntu.com/stable/ubuntu-help/session-formats.html.en).

Formats không thay thế thiết lập múi giờ. Muốn đồng hồ theo giờ Việt Nam, cần kiểm tra Date & Time riêng; không suy ra múi giờ chỉ từ locale.

### Nếu muốn giao diện cũng bằng tiếng Việt

Đây là lựa chọn khác với yêu cầu chính của tình huống:

- Sau khi cài hỗ trợ ngôn ngữ, đổi **Language** của tài khoản sang Vietnamese.
- Nếu bản Ubuntu dùng danh sách ưu tiên trong Language Support, đặt tiếng Việt ở vị trí ưu tiên phù hợp.
- Đăng xuất rồi đăng nhập lại; ứng dụng thiếu bản dịch có thể vẫn hiển thị tiếng Anh.

Khi được hỏi có đổi tên thư mục cá nhân theo ngôn ngữ mới không, hãy cân nhắc các đường dẫn mà script hoặc công cụ đang dùng. Giữ tên cũ là lựa chọn ít xáo trộn cho máy đã có nhiều cấu hình. Xem [hướng dẫn đổi ngôn ngữ giao diện của Ubuntu](https://help.ubuntu.com/stable/ubuntu-help/session-language.html.en).

### Tài khoản hiện tại khác với mặc định của cả máy

Không sử dụng **Apply System-Wide** hoặc phần **Login Screen** chỉ để phục vụ một người dùng. Những tùy chọn đó liên quan đến mặc định ngoài phạm vi phiên cá nhân, trong khi tài khoản khác có thể giữ lựa chọn riêng.

Tương tự, không cần sửa `/etc/default/locale` hay chạy `sudo update-locale` để sửa lỗi Telex của một ứng dụng. Trên máy chủ, console văn bản và phiên SSH, việc nhập liệu còn phụ thuộc thiết bị đầu cuối; thêm nguồn IBus cho desktop không thiết lập bộ gõ cho mọi phiên trên máy.

## 7. Hiểu locale đủ để kiểm tra đúng

Locale là tập quy tắc ngôn ngữ và vùng mà nhiều chương trình sử dụng. Những biến thường gặp:

| Biến | Ý nghĩa khi chẩn đoán |
|---|---|
| `LANG` | Giá trị mặc định cho các nhóm locale chưa có ghi đè riêng |
| `LC_MESSAGES` | Nhóm liên quan thông báo có bản địa hóa |
| `LC_TIME` | Nhóm liên quan cách trình bày ngày và giờ |
| `LC_NUMERIC` | Nhóm liên quan cách trình bày số |
| `LC_CTYPE` | Nhóm xử lý/phân loại ký tự |
| `LC_ALL` | Ghi đè mọi nhóm; thích hợp cho phép thử ngắn, không nên đặt thường trực để chữa mọi lỗi |

Với từng nhóm, thứ tự ưu tiên là `LC_ALL` khác rỗng, rồi biến `LC_*` tương ứng, rồi `LANG`. Do đó đặt `LANG=vi_VN.UTF-8` chưa chắc có tác dụng nếu `LC_ALL` đang ghi đè. Xem [mô tả locale(7) trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man7/locale.7.html).

Sau khi đăng nhập lại, mở **Terminal mới**:

```bash
locale
locale charmap
locale -a | grep -i '^vi_VN\.'
```

Kỳ vọng `locale charmap` báo UTF-8 trong môi trường thực hành. `locale -a` có thể viết phần mã hóa là `utf8`, không nhất thiết đúng chữ `UTF-8` như trong tên bạn nhập.

Nếu locale Việt Nam đã có, có thể thử riêng một tiến trình:

```bash
LC_ALL=vi_VN.UTF-8 date '+%A, %d/%m/%Y'
```

Đây là phép thử dùng ngày hiện tại, không có một ngày cố định để sao chép làm đáp án. Gán biến ngay trước lệnh chỉ áp dụng cho lệnh đó; nó không đổi menu desktop, không bật Telex và không lưu cấu hình lâu dài.

Đừng dùng kết quả của một Terminal đã mở trước lúc đổi ngôn ngữ làm bằng chứng rằng thiết lập mới thất bại. Tiến trình cũ có thể giữ môi trường cũ; một số ứng dụng cũng có lựa chọn ngôn ngữ riêng.

## 8. Khoanh vùng khi chưa gõ được

Dùng thứ tự **phím → nguồn nhập → engine → ứng dụng → locale**. Chỉ sửa lớp mà phép thử chỉ ra.

| Triệu chứng | Kiểm tra đầu tiên | Cách xử lý có giới hạn |
|---|---|---|
| Ký hiệu US sai dù chưa bật Unikey | Nguồn đang chọn và sơ đồ layout | Chọn lại layout đúng với bàn phím thật |
| Chỉ có mục Vietnamese, không thấy Unikey | `apt policy ibus-unikey`; đã đăng nhập lại chưa | Cài gói nếu thiếu, tạo phiên mới rồi thêm đúng engine |
| `aa` vẫn là `aa` | Unikey có được chọn; Telex và chế độ tiếng Việt có bật | Sửa tùy chọn engine, thử lại trong trình soạn thảo |
| Có dấu ở ứng dụng A nhưng không ở B | Thử cùng câu, cùng nguồn nhập ở hai ứng dụng | Ghi nhận ứng dụng và cách cài; không đổi locale toàn máy |
| Chuyển cửa sổ thì nguồn nhập đổi | Chính sách nguồn nhập theo cửa sổ | Chọn chính sách phù hợp trong Keyboard |
| Chữ có dấu thành ô vuông | Tệp có đúng nội dung Unicode không; phông đang dùng | Thử phông khác có tiếng Việt, tránh cài lại engine trước |
| Chữ biến thành chuỗi như `Tiáº¿ng` | Mã hóa khi đọc hoặc ghi tệp | Sửa đường đi mã hóa; đổi layout không sửa được tệp lỗi |
| `locale` báo “Cannot set LC_*” | Giá trị biến và danh sách `locale -a` | Chọn locale đã có hoặc cài hỗ trợ còn thiếu |
| Menu còn tiếng Anh | Có bản dịch; ngôn ngữ phiên mới; tùy chọn riêng của ứng dụng | Kiểm tra đúng lớp hiển thị, không cài thêm bộ gõ |

Nếu máy đã từng cài nhiều framework, có thể đọc trạng thái bằng:

```bash
im-config -m
```

Đầu ra có nhiều dòng cấu hình hệ thống, người dùng và lựa chọn tự động; không đọc một dòng riêng lẻ như bằng chứng rằng engine đã được kích hoạt. `im-config` lựa chọn framework, còn thêm engine vẫn là việc riêng của Input Sources.

Khi chỉ một ứng dụng lỗi, ghi tối thiểu: bản Ubuntu, Wayland hay X11, tên/phiên bản ứng dụng, cách cài APT/Snap hoặc nguồn khác, nguồn nhập được chọn và câu thử. Nếu gửi log hỗ trợ, chỉ chia sẻ đoạn cần thiết và bỏ dữ liệu cá nhân.

## 9. Hoàn nguyên an toàn

Nếu cấu hình mới gây bất tiện:

1. Chọn lại English (US) để nhập liệu ổn định.
2. Khôi phục Language và Formats đã ghi ở đầu bài, rồi đăng nhập lại.
3. Xóa nguồn Unikey khỏi danh sách nếu không muốn dùng; không cần gỡ ngay gói phần mềm.
4. Nếu đã thêm biến môi trường theo hướng dẫn khác, xác định đúng dòng do mình thêm trước khi bỏ; không xóa hàng loạt tệp cấu hình cá nhân.
5. Với màn hình đăng nhập hoặc tài khoản khác, kiểm tra riêng phạm vi đó nếu trước đây đã áp dụng thay đổi toàn máy.

Giữ lại gói `ibus-unikey` nhưng không chọn nguồn Unikey không đồng nghĩa với việc mọi thao tác gõ đều bị chuyển thành tiếng Việt.

## 10. Tự thực hành và đối chiếu

### Đề bài

Trên tài khoản thực hành, thực hiện đúng tình huống ở mục 2. Tự ghi lại:

- Hai nguồn nhập cuối cùng và phím tắt chuyển giữa chúng.
- Một câu tiếng Việt đã gõ, lưu UTF-8 và mở lại.
- Giá trị Language, Formats sau khi đăng nhập lại.
- Kết quả `locale charmap` và sự có mặt của locale Việt Nam.
- Một thay đổi bạn đã chủ động **không** áp dụng toàn máy và lý do.

Không đưa mật khẩu hoặc nội dung tài liệu thật vào bằng chứng.

### Tiêu chí tự đối chiếu

| Tiêu chí | Đạt khi |
|---|---|
| Layout | Nguồn English (US) cho ký hiệu đúng với bàn phím của tình huống |
| Engine | Gõ được “Tôi đang học Ubuntu.” bằng Telex trong trình soạn thảo |
| Chuyển chế độ | Quay về English (US) và gõ chữ Latin nguyên dạng |
| Lưu trữ | Tệp thử UTF-8 mở lại không mất dấu |
| Ngôn ngữ/vùng | Menu vẫn tiếng Anh; Formats chọn Việt Nam |
| Tính bền vững | Đăng xuất rồi đăng nhập lại vẫn dùng được các nguồn nhập |
| Phạm vi | Không đổi màn hình đăng nhập hoặc cấu hình tài khoản khác |

**Điểm cần nhớ:** layout quyết định ký tự cơ bản; engine xử lý quy tắc gõ; ngôn ngữ giao diện quyết định phần dịch; locale điều khiển quy tắc vùng cho chương trình. Kiểm tra riêng từng lớp sẽ nhanh và ít rủi ro hơn thay đổi toàn bộ cấu hình cùng lúc.
