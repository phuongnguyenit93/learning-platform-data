# Bảo vệ tài khoản cá nhân, khóa màn hình và sao lưu dữ liệu làm việc

## Mục tiêu và phạm vi

Máy trạm Ubuntu thường giữ cả dữ liệu công việc lẫn thông tin đăng nhập dịch vụ. Bảo vệ máy không chỉ là đặt mật khẩu: cần ngăn người khác dùng phiên đang mở và vẫn lấy lại được dữ liệu khi ổ đĩa hỏng hoặc thao tác nhầm.

Sau bài học, bạn có thể:

- Chọn cách sử dụng tài khoản và quyền quản trị phù hợp.
- Thiết lập, kiểm tra khóa màn hình thay vì chỉ tắt màn hình.
- Lập kế hoạch sao lưu có phiên bản, có nơi lưu độc lập và có thử khôi phục.
- Khôi phục một tệp mẫu mà không xóa hay ghi đè dữ liệu gốc.

Bài thuộc phần **Máy trạm Ubuntu** của nội dung cài đặt, quản trị và chẩn đoán Linux. Các thao tác giao diện hướng tới Ubuntu Desktop dùng GNOME. Tên mục có thể khác giữa bản Ubuntu, ngôn ngữ và phiên bản ứng dụng; hãy tìm trong Settings bằng các từ khóa *Users*, *Screen Lock* hoặc *Privacy*. Với máy do tổ chức quản lý, tuân thủ chính sách tài khoản, nơi lưu dữ liệu và thời hạn lưu trữ của tổ chức.

## 1. Các lớp bảo vệ không thay thế nhau

| Tình huống | Biện pháp chính | Điều không được giải quyết chỉ bằng biện pháp này |
| --- | --- | --- |
| Người khác biết mật khẩu đăng nhập | Mật khẩu riêng, khó đoán; xử lý khi nghi lộ | Lấy lại dữ liệu đã mất |
| Bạn rời bàn khi phiên vẫn mở | Khóa màn hình, xác thực khi quay lại | Mã hóa dữ liệu trên ổ |
| Máy hoặc ổ lưu trữ bị mất | Mã hóa dữ liệu khi lưu trữ, giữ khóa khôi phục an toàn | Khôi phục dữ liệu nếu không còn bản sao |
| Xóa nhầm hoặc lưu đè tài liệu | Sao lưu có nhiều thời điểm khôi phục | Ngăn người khác dùng tài khoản |
| Ổ đĩa vật lý hỏng | Bản sao trên thiết bị hoặc hệ thống độc lập | Bảo mật tài khoản |
| Sự cố tác động cả máy và bản sao đang kết nối | Bản sao tách biệt, không luôn cho máy ghi vào | Kiểm tra bản sao có dùng được không |

Mã hóa toàn đĩa bảo vệ dữ liệu **ở trạng thái lưu trữ**. Nó không có nghĩa mọi tệp đều không thể đọc được khi hệ thống đã mở khóa và người dùng đang làm việc. Khóa màn hình cũng không tự tạo bản sao dữ liệu. Xem phạm vi bảo vệ trong [tài liệu mã hóa toàn đĩa của Ubuntu](https://documentation.ubuntu.com/security/security-features/storage/encryption-full-disk/).

> Tính bí mật và khả năng khôi phục là hai yêu cầu riêng: bản sao không mã hóa có thể làm lộ dữ liệu, còn bản sao mã hóa bị mất mật khẩu có thể không dùng để khôi phục được.

## 2. Bảo vệ tài khoản cá nhân

### 2.1. Mỗi người dùng một tài khoản

Không chia sẻ mật khẩu tài khoản chính để người khác dùng máy. Nếu cần dùng chung máy, tạo tài khoản riêng và chỉ cấp quyền cần thiết. Không nên trao cả phiên trình duyệt, tệp cá nhân và các ứng dụng đã đăng nhập chỉ để người khác thực hiện một việc nhỏ.

Phân biệt:

- **Tài khoản thông thường:** dùng ứng dụng, làm việc với các tệp mà mình có quyền truy cập.
- **Tài khoản có quyền quản trị:** có thể được yêu cầu xác thực để thay đổi thành phần quan trọng của hệ thống.
- **Quyền quản trị tạm thời:** không đồng nghĩa mọi chương trình mở từ tài khoản quản trị đều luôn chạy với quyền cao nhất.

Ubuntu có cơ chế xác thực khi tác vụ cần quyền quản trị; không nên làm mọi việc bằng quyền cao. Chỉ đồng ý với yêu cầu xác thực khi bạn hiểu thao tác đang thực hiện. [Ubuntu: Cách quyền quản trị hoạt động](https://help.ubuntu.com/stable/ubuntu-help/user-admin-explain.html).

Trong Settings, tìm **Users**, mở khóa phần quản lý khi được yêu cầu, rồi kiểm tra loại tài khoản. Không tự bỏ quyền quản trị của tài khoản quản trị duy nhất trước khi có phương án quản trị thay thế đã kiểm tra. Không cấp Administrator chỉ để giải quyết một lỗi truy cập tệp. [Ubuntu: Thay đổi quyền quản trị](https://help.ubuntu.com/stable/ubuntu-help/user-admin-change.html).

### 2.2. Không dùng lẫn các bí mật

Đặt mật khẩu dài, khó đoán và không dùng lại mật khẩu của email hay dịch vụ trực tuyến. Có thể dùng một cụm từ dài gồm các từ không liên quan; không chép nguyên ví dụ mật khẩu trong tài liệu học. Dùng trình quản lý mật khẩu để giữ các bí mật khác nhau.

Khi nghi mật khẩu bị lộ, thay đổi mật khẩu qua phần tài khoản của Settings và xem lại các tài khoản dịch vụ có thể liên quan. Không gửi mật khẩu qua tin nhắn hoặc đưa vào ảnh chụp hỗ trợ. Ubuntu có hướng dẫn [chọn mật khẩu an toàn](https://help.ubuntu.com/stable/ubuntu-help/user-goodpassword.html.en) và [đổi mật khẩu đăng nhập](https://help.ubuntu.com/stable/ubuntu-help/user-changepassword.html).

| Bí mật | Mục đích |
| --- | --- |
| Mật khẩu đăng nhập Ubuntu | Xác thực tài khoản, mở lại phiên theo cấu hình |
| Mật khẩu hoặc khóa khôi phục mã hóa ổ | Truy cập dữ liệu được mã hóa trên ổ |
| Mật khẩu mã hóa bản sao lưu | Giải mã dữ liệu trong kho sao lưu |

Đổi mật khẩu đăng nhập không có nghĩa các mật khẩu còn lại cũng đã đổi. Giữ thông tin khôi phục ở nơi an toàn có thể truy cập khi máy chính không còn dùng được; không để bản duy nhất trên chính máy đó.

### 2.3. Kiểm tra đăng nhập tự động

Với máy cá nhân mang đi hoặc đặt ở nơi có người khác tiếp cận, nên tắt **Automatic Login**. Trong Settings, tìm **Users**, chọn đúng tài khoản và kiểm tra tùy chọn này. Lưu công việc trước khi đăng xuất để xác nhận lần đăng nhập tiếp theo có yêu cầu xác thực. Xem [Ubuntu: Đăng nhập tự động](https://help.ubuntu.com/stable/ubuntu-help/user-autologin.html.en).

Đăng nhập tự động và tự khóa màn hình là hai thiết lập khác nhau. Tắt đăng nhập tự động chưa chứng minh phiên đã mở sẽ tự khóa khi bạn rời bàn.

## 3. Khóa màn hình đúng cách

### 3.1. Khóa thủ công trước khi rời máy

Trên Ubuntu Desktop GNOME với phím tắt mặc định, nhấn **Super + L** để khóa màn hình. Phím Super thường là phím có biểu tượng Windows. Nếu đã đổi phím tắt, kiểm tra lại phần Keyboard trong Settings. [Ubuntu: Phím tắt hữu ích](https://help.ubuntu.com/stable/ubuntu-help/shell-keyboard-shortcuts.html).

Sau khi khóa, thử đưa màn hình trở lại: phải xác thực trước khi dùng phiên làm việc. Chỉ thấy màn hình đen chưa đủ, vì tắt màn hình để tiết kiệm điện không đồng nghĩa khóa phiên.

### 3.2. Tự khóa là lớp dự phòng

Trong Settings, tìm **Screen Lock** ở phần Privacy hoặc Privacy & Security:

1. Bật **Automatic Screen Lock**.
2. Chọn độ trễ khóa ngắn, phù hợp môi trường làm việc.
3. Tắt thông báo trên màn hình khóa nếu nội dung có thể làm lộ tin nhắn hoặc công việc.

Ứng dụng và tiến trình vẫn có thể tiếp tục chạy khi màn hình đã khóa. Xem [Ubuntu: Tự động khóa màn hình](https://help.ubuntu.com/stable/ubuntu-help/privacy-screen-lock.html).

Đừng nhầm thời gian màn hình tắt với thời gian chờ khóa sau đó. Hãy thử thực tế: lưu công việc, để máy không hoạt động, chờ qua khoảng thời gian đã chọn rồi đánh thức màn hình và kiểm tra yêu cầu xác thực.

### 3.3. Kiểm tra đường sử dụng thường ngày

Thử cả sau khi máy ngủ rồi thức dậy và sau khi đóng, mở nắp laptop nếu đó là cách bạn thường dùng. Hành vi phụ thuộc cấu hình nguồn và thiết bị; không kết luận máy đã khóa chỉ vì nắp đã đóng.

Nếu khóa không hoạt động, trước mắt không để phiên mở ở nơi có người khác tiếp cận. Lưu công việc rồi đăng xuất khi cần rời máy; sau đó kiểm tra cấu hình và thành phần mở rộng giao diện đã cài. Đừng xử lý bằng cách vô hiệu hóa xác thực.

## 4. Xác định đúng dữ liệu cần sao lưu

Bắt đầu bằng câu hỏi: **“Nếu mất máy hôm nay, dữ liệu nào không thể tạo lại?”**

| Nhóm dữ liệu | Cách quyết định |
| --- | --- |
| Tài liệu, ảnh, báo cáo, dữ liệu nghiên cứu | Ưu tiên cao nếu là bản duy nhất |
| Mã nguồn | Giữ cả thay đổi chưa commit và tệp chưa được quản lý phiên bản theo dõi |
| Hồ sơ ứng dụng và cấu hình cá nhân | Chọn theo ứng dụng; có thể nằm trong thư mục ẩn |
| Khóa, chứng chỉ, thông tin khôi phục | Cần bảo vệ bí mật và có cách truy cập độc lập |
| Tệp tải lại được, bộ nhớ đệm, sản phẩm biên dịch | Có thể loại trừ nếu chắc chắn tạo lại được |
| Cơ sở dữ liệu hoặc dữ liệu ứng dụng đang ghi | Dùng chức năng xuất/sao lưu phù hợp; bản chép tệp đang mở có thể không nhất quán |

Home là điểm bắt đầu, nhưng dữ liệu có thể nằm ở ổ gắn ngoài hoặc vị trí do ứng dụng chọn. Trong Files, hiển thị tệp ẩn để rà soát cấu hình cần giữ; đừng tự động đưa mọi tệp bí mật lên đám mây. Ubuntu khuyến nghị ưu tiên dữ liệu khó thay thế hơn các thành phần có thể cài lại. [Ubuntu: Những gì cần sao lưu](https://help.ubuntu.com/stable/ubuntu-help/backup-what.html.tr).

Những điểm dễ bỏ sót:

- Kho Git từ xa không chứa thay đổi bạn chưa đẩy lên và có thể không chứa tệp bị bỏ qua.
- Tệp chỉ tồn tại trực tuyến có thể chưa có nội dung đầy đủ trên máy để công cụ sao lưu cục bộ đọc.
- Đồng bộ hai chiều có thể lan truyền việc xóa hoặc ghi đè. Chỉ coi đó là một phần kế hoạch khôi phục khi đã kiểm tra lịch sử phiên bản, thời hạn giữ và cách lấy lại dữ liệu.
- Khôi phục dữ liệu công việc không đồng nghĩa khôi phục nguyên trạng hệ điều hành. Sau hỏng ổ, bạn có thể cần cài lại Ubuntu và ứng dụng trước.

## 5. Lập kế hoạch sao lưu có thể thực hiện được

### 5.1. Tách bản sao khỏi nơi phát sinh sự cố

Quy tắc **3-2-1** là điểm khởi đầu:

- **3 bản dữ liệu:** bản đang làm việc và hai bản sao lưu.
- **2 loại phương tiện lưu trữ:** tránh phụ thuộc một loại phương tiện duy nhất.
- **1 bản ngoài địa điểm chính:** giảm nguy cơ cùng mất vì sự cố tại chỗ.

Đây là khuyến nghị trong [CISA: Data Backup Options](https://www.cisa.gov/sites/default/files/publications/data_backup_options.pdf), không phải bảo đảm mọi sự cố đều khôi phục được.

Một thư mục hoặc phân vùng khác trên cùng ổ vật lý không bảo vệ bạn khi ổ đó hỏng. Với ổ ngoài, nên ngắt kết nối an toàn khi sao lưu hoàn tất và không cần truy cập; bản sao luôn gắn với máy vẫn có thể bị thao tác nhầm hoặc bị phần mềm có quyền truy cập làm hỏng.

Với dữ liệu nhạy cảm, mã hóa bản sao trước khi lưu trên phương tiện dễ mất hoặc dịch vụ bên ngoài. Phải được phép sử dụng nơi lưu đó, đặc biệt với dữ liệu công việc.

### 5.2. Đặt mục tiêu thay vì chỉ bật lịch

| Yếu tố | Câu hỏi cần trả lời |
| --- | --- |
| Tần suất | Chấp nhận mất tối đa bao nhiêu giờ công việc? |
| Thời gian giữ | Khi phát hiện lỗi muộn, còn phiên bản trước lỗi không? |
| Khả năng truy cập | Nếu mất máy, còn thiết bị, tài khoản và khóa để mở bản sao không? |
| Thời gian khôi phục | Bao lâu mới mở lại được các tài liệu cần làm việc? |

Ví dụ mục tiêu tự đặt: “không mất quá một ngày thay đổi; lấy lại tài liệu ưu tiên trong một giờ”. Đây là mục tiêu để thử nghiệm, không phải cam kết của công cụ. Nếu đặt lịch mỗi ngày nhưng nhiều ngày không cắm ổ ngoài, mục tiêu mất tối đa một ngày đã không còn đạt.

Đừng nhầm nhiều **phiên bản** trong một kho với nhiều **bản sao độc lập**. Nhiều thời điểm khôi phục giúp xử lý lỗi phát hiện muộn; một kho độc lập khác giúp xử lý mất toàn bộ kho thứ nhất.

## 6. Dùng Backups/Déjà Dup trên máy trạm

Ubuntu giới thiệu Déjà Dup như một lựa chọn sao lưu dữ liệu cá nhân. Nếu chưa có, cài từ nguồn phần mềm đáng tin cậy theo quy trình quản lý gói của hệ thống, không tải script ngẫu nhiên rồi chạy bằng quyền quản trị. [Ubuntu: Cách sao lưu](https://help.ubuntu.com/stable/ubuntu-help/backup-how.html.en).

Trước lần sao lưu đầu tiên, xác định:

1. Thư mục cần đưa vào và danh sách loại trừ.
2. Nơi lưu thực sự nằm trên thiết bị hoặc hệ thống nào.
3. Mật khẩu mã hóa và cách giữ mật khẩu.
4. Lịch chạy, thời gian giữ và dung lượng còn trống.

Déjà Dup hỗ trợ thiết lập phạm vi thư mục, vị trí lưu và lịch tự động. Kiểm tra danh sách loại trừ thay vì mặc định “Home” nghĩa là mọi thứ đều được giữ. Đối chiếu phiên bản đang dùng với [GNOME: Creating Backups](https://help.gnome.org/deja-dup/prefs.html).

Giao diện và định dạng kho có thể khác theo phiên bản. Khi lấy lại dữ liệu, chọn kho và thời điểm cần dùng, rồi khôi phục sang **thư mục riêng** trước. Một số phiên bản có trình duyệt khôi phục trong ứng dụng; phiên bản mới có thể mở bản sao qua trình quản lý tệp. Xem [GNOME: Restoring](https://help.gnome.org/deja-dup/restore-full.html). Không sửa thủ công hoặc xóa các tệp bên trong kho sao lưu.

## 7. Thực hành tập trung: lấy lại bản cũ mà không mất bản mới

### 7.1. Chuẩn bị và giới hạn an toàn

Chỉ dùng dữ liệu giả, tài khoản cá nhân và một nơi lưu đã được phép sử dụng. Bài này không cần quyền quản trị để xử lý tệp và không yêu cầu xóa, định dạng ổ hay thay đổi phân vùng.

Tạo một thư mục mới, rỗng, chẳng hạn **Thuc-hanh-sao-luu-01** trong Home. Nếu tên đã tồn tại, chọn tên khác; không tái sử dụng thư mục có dữ liệu thật.

Tạo trong đó tệp văn bản **ghi-chu.txt**:

```text
Phien ban 1
Du kien nop ban nhap vao thu Sau.
```

Lưu tệp và đóng trình soạn thảo để nội dung được ghi ra đĩa.

### 7.2. Tạo mốc sao lưu đầu tiên

Trong Backups/Déjà Dup:

1. Dùng cấu hình hoặc kho thực hành riêng, không thay đổi kế hoạch sao lưu công việc đang dùng.
2. Chọn thư mục mẫu làm phạm vi; kiểm tra nó không bị loại trừ.
3. Chọn thư mục dành riêng cho bài trên ổ ngoài hoặc nơi lưu được phép. Không đặt kho trong chính thư mục nguồn.
4. Thiết lập mã hóa nếu ứng dụng hỗ trợ và yêu cầu; cất mật khẩu theo phương án đã chọn.
5. Chạy sao lưu thủ công, chờ báo hoàn tất và ghi lại thời điểm mốc này.

Nếu công cụ đang phục vụ kế hoạch quan trọng và không hỗ trợ cấu hình thực hành riêng thuận tiện, làm bài trong tài khoản hoặc máy ảo thực hành thay vì sửa kế hoạch đó.

### 7.3. Tạo khác biệt để kiểm chứng

Mở tệp nguồn, đổi nội dung thành:

```text
Phien ban 2
Du kien nop ban nhap vao thu Hai.
```

Lưu và đóng tệp, không xóa nó. Nếu có lần sao lưu mới diễn ra sau đó, dùng ghi chép thời điểm để chọn đúng mốc chứa phiên bản 1.

### 7.4. Khôi phục sang nơi khác

Tạo thư mục mới, rỗng, chẳng hạn **Khoi-phuc-thu-01**, nằm ngoài thư mục nguồn. Duyệt mốc sao lưu đầu tiên rồi lấy lại tệp mẫu vào thư mục mới này.

Tùy phiên bản, dùng hộp thoại chọn nơi khôi phục hoặc sao chép tệp từ cửa sổ duyệt bản sao sang thư mục thử. Không chọn ghi đè tệp nguồn. Công cụ có thể giữ thêm cấu trúc thư mục gốc; tìm tệp trong cấu trúc vừa khôi phục.

### 7.5. Tự đối chiếu

Bài thực hành đạt khi tất cả điều sau đúng:

- Tệp nguồn vẫn chứa **Phien ban 2** và lịch nộp vào **thu Hai**.
- Tệp khôi phục chứa **Phien ban 1** và lịch nộp vào **thu Sau**.
- Tệp được lấy từ kho sao lưu, không phải từ bản chép tạm trong Home.
- Bạn biết nơi lưu kho và tìm được mật khẩu mà không phụ thuộc duy nhất vào máy chính.
- Bạn ghi được thời điểm bản sao, thời điểm thử khôi phục và thời gian thực hiện.

Với tệp văn bản nhỏ, mở và so sánh nội dung là phép thử trực tiếp. Trong sử dụng thật, cần thử thêm loại tệp quan trọng bằng ứng dụng tương ứng. Một lần khôi phục thành công không chứng minh mọi thư mục đã được bao phủ. Ubuntu cũng yêu cầu [kiểm tra kết quả sao lưu](https://help.ubuntu.com/stable/ubuntu-help/backup-check.html.en).

Giữ kết quả để kiểm tra lại. Nếu chưa có nơi lưu độc lập, có thể thử thao tác với dữ liệu giả trong một thư mục cục bộ khác, nhưng phải ghi rõ đây **chỉ là thử quy trình**, không phải dự phòng khi ổ máy hỏng.

## 8. Xử lý dấu hiệu không đạt

| Dấu hiệu | Kiểm tra trước | Cách xử lý an toàn |
| --- | --- | --- |
| Màn hình tắt nhưng trở lại không cần xác thực | Tự khóa, độ trễ, phím tắt | Bật và thử lại khóa; không coi màn hình đen là đã bảo vệ |
| Bản sao lâu không cập nhật | Lần thành công gần nhất, nguồn điện, đích có sẵn | Kết nối đúng đích, chạy thủ công và kiểm tra |
| Thiếu thư mục quan trọng | Phạm vi, loại trừ, dữ liệu chỉ trực tuyến | Điều chỉnh có chủ đích rồi tạo bản sao mới |
| Không mở được kho mã hóa | Đúng kho, mật khẩu, phiên bản công cụ | Giữ nguyên kho; không xóa hoặc khởi tạo đè |
| Ổ sao lưu gần đầy | Thời gian giữ, mức tăng dữ liệu | Mở rộng chỗ lưu hoặc dùng chức năng quản lý của công cụ |
| Khôi phục ra bản không mong muốn | Thời điểm bản sao | Chọn lại mốc, vẫn khôi phục sang thư mục riêng |

Khi mất dữ liệu thật, hạn chế ghi lên nơi bị mất và giữ nguyên các bản sao hiện có. Không “dọn cho sạch” kho sao lưu trước khi hiểu lỗi. Nếu nghi máy bị xâm nhập, đừng nối mọi thiết bị sao lưu vào máy đó để thử; dùng môi trường đáng tin cậy và quy trình xử lý sự cố phù hợp.

## 9. Checklist vận hành cá nhân

- [ ] Mỗi người có tài khoản riêng; quyền quản trị không cấp tràn lan.
- [ ] Mật khẩu đăng nhập không dùng lại; Automatic Login phù hợp với rủi ro.
- [ ] Khóa thủ công và tự khóa đã được thử, kể cả sau khi máy ngủ.
- [ ] Thông báo màn hình khóa không làm lộ nội dung không cần thiết.
- [ ] Dữ liệu không thể tạo lại đã nằm trong phạm vi sao lưu.
- [ ] Có bản sao tách khỏi ổ vật lý của máy và phương án ngoài địa điểm chính.
- [ ] Mật khẩu, khóa khôi phục được giữ an toàn, truy cập được khi mất máy.
- [ ] Biết lần sao lưu thành công gần nhất, không chỉ biết đã bật lịch.
- [ ] Đã thử lấy dữ liệu sang thư mục riêng và mở được bằng ứng dụng cần dùng.

**Điểm cần nhớ:** mật khẩu bảo vệ lối vào, khóa màn hình bảo vệ phiên đang mở, mã hóa bảo vệ dữ liệu lưu trữ, còn sao lưu có kiểm chứng giúp lấy lại công việc. Máy trạm đáng tin cậy cần phối hợp các lớp này.
