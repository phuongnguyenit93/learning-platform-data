# Phân biệt kernel, shell, terminal và môi trường desktop

Khi mở cửa sổ Terminal trên Ubuntu và nhập một lệnh, bạn đang tương tác với nhiều thành phần khác nhau. Cửa sổ hiển thị văn bản không phải là shell; shell không phải là nhân Linux; và môi trường desktop cũng không đồng nghĩa với toàn bộ hệ điều hành. Phân biệt các thành phần này giúp bạn hiểu lệnh được thực thi như thế nào và xác định đúng lớp cần kiểm tra khi xảy ra lỗi.

Trong module **OPERATING_SYSTEM_LINUX**, Ubuntu là môi trường thực hành để học cài đặt, quản trị và chẩn đoán hệ thống trên máy trạm và máy chủ. Bài này thuộc phần **Tổng quan Linux**, cung cấp mô hình nền tảng để việc cài gói bằng APT hoặc Snap, cấu hình mạng với Netplan, quản lý nhân và nâng cấp Ubuntu LTS trở nên dễ hiểu hơn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Trình bày trách nhiệm của kernel, shell, terminal và môi trường desktop.
- Mô tả đường đi khái quát từ một dòng lệnh đến chương trình đang chạy.
- Phân biệt lệnh nội tại của shell với chương trình bên ngoài.
- Nhận diện shell đang dùng mà không nhầm với terminal hoặc shell đăng nhập được cấu hình.
- Dùng mô hình các thành phần để khoanh vùng một số tình huống lỗi thông thường.

## 2. Bức tranh tổng thể

Hệ thống Ubuntu gồm nhân Linux và nhiều thành phần không gian người dùng. Trong số đó, shell và terminal hỗ trợ cách tương tác qua văn bản; môi trường desktop cung cấp một không gian làm việc đồ họa.

| Thành phần | Câu hỏi mà thành phần đó trả lời | Trách nhiệm chính |
|---|---|---|
| Kernel, hay nhân | Chương trình sử dụng CPU, bộ nhớ và thiết bị bằng cách nào? | Quản lý tài nguyên, tiến trình, giao tiếp với thiết bị và cung cấp giao diện gọi hệ thống |
| Shell | Dòng lệnh của người dùng có nghĩa gì và cần thực hiện điều gì? | Phân tích cú pháp, mở rộng biểu thức, tổ chức thực thi lệnh và hỗ trợ lập trình kịch bản |
| Terminal | Văn bản đầu vào và đầu ra được trao đổi với chương trình như thế nào? | Cung cấp giao diện tương tác dạng văn bản, gồm terminal vật lý hoặc các hình thức mô phỏng |
| Môi trường desktop | Người dùng làm việc với cửa sổ và các chức năng đồ họa ra sao? | Tổ chức phiên làm việc đồ họa, cửa sổ, bảng điều khiển và nhiều tiện ích tích hợp |

Một cách biểu diễn giản lược khi làm việc trên máy trạm là:

```text
Người dùng
    |
Môi trường desktop
    |
Ứng dụng terminal emulator
    |
Shell
    |
Lệnh nội tại hoặc chương trình bên ngoài
    |
Giao diện gọi hệ thống
    |
Nhân Linux
    |
Phần cứng
```

Sơ đồ mô tả một tình huống tương tác phổ biến, không phải mọi quan hệ phụ thuộc của hệ thống. Một ứng dụng đồ họa có thể chạy mà người dùng không mở terminal. Một máy chủ có thể chạy dịch vụ mà không có desktop hoặc shell tương tác đang mở. Chương trình bên ngoài thực hiện các thao tác hệ thống qua thư viện và lời gọi hệ thống; không phải mọi thao tác đều phải đi qua shell.

## 3. Kernel: nền tảng quản lý tài nguyên

### 3.1. Kernel làm gì?

Nhân Linux điều phối các tài nguyên mà chương trình cần sử dụng:

- **Tiến trình và CPU:** quản lý tiến trình, luồng và việc lập lịch thực thi.
- **Bộ nhớ:** cung cấp không gian địa chỉ, ánh xạ bộ nhớ và các cơ chế bảo vệ liên quan.
- **Tệp và lưu trữ:** hỗ trợ các giao diện truy cập tệp và các hệ thống tệp.
- **Thiết bị:** làm việc với trình điều khiển để giao tiếp với phần cứng.
- **Mạng:** cung cấp các cơ chế xử lý giao thức và giao tiếp mạng.
- **Quyền truy cập:** thực thi nhiều kiểm tra và cơ chế bảo vệ khi chương trình yêu cầu tài nguyên.

Ví dụ, một chương trình muốn đọc tệp cần yêu cầu hệ điều hành mở và đọc tệp. Nhân kiểm tra những điều kiện liên quan, xử lý yêu cầu qua hệ thống tệp và thiết bị, rồi trả kết quả hoặc lỗi. Chương trình không được tùy ý đọc mọi vùng nhớ hay truy cập mọi thiết bị chỉ vì nó đang chạy.

### 3.2. Kernel không phải toàn bộ bản phân phối

Ubuntu cung cấp nhân Linux cùng thư viện, công cụ hệ thống, trình quản lý gói, cấu hình và nhiều chương trình khác. Những thành phần đó tạo thành môi trường sử dụng hoàn chỉnh hơn.

Bash là một shell thuộc không gian người dùng. Một ứng dụng terminal cũng là chương trình thuộc không gian người dùng. Cài thêm một shell hoặc đổi ứng dụng terminal không đồng nghĩa thay nhân Linux.

Có thể kiểm tra nhân đang chạy bằng:

```bash
uname -r
```

Để xem thông tin bản phân phối:

```bash
cat /etc/os-release
```

Hai lệnh trả lời hai câu hỏi khác nhau. Không nên dùng riêng chuỗi phiên bản nhân để suy ra chính xác bản phát hành Ubuntu. Sau khi cài nhân mới, kết quả `uname -r` vẫn phản ánh nhân đang chạy; hệ thống thường phải khởi động lại mới chạy nhân được chọn cho lần khởi động tiếp theo.

## 4. Shell: trình thông dịch lệnh

### 4.1. Shell nhận văn bản có cấu trúc

Shell nhận lệnh từ người dùng hoặc từ tệp kịch bản, phân tích cú pháp và tổ chức thực thi. Các shell quen thuộc gồm Bash, Zsh và nhiều triển khai của shell theo chuẩn POSIX. Không phải mọi shell đều có cú pháp và tính năng giống hệt nhau.

Ví dụ trong một phiên Bash:

```bash
printf '%s\n' "$HOME"
```

Ở đây, shell nhận diện các đối số và mở rộng biến `HOME` bên trong dấu nháy kép. Lệnh `printf` nhận các đối số sau khi shell xử lý dòng lệnh. Các dấu nháy có vai trò đối với cách shell phân tích; chúng không đơn thuần là ký tự trang trí.

So sánh:

```bash
printf '%s\n' "$HOME"
printf '%s\n' '$HOME'
```

Dòng đầu thường in giá trị biến `HOME`. Dòng thứ hai in nguyên chuỗi `$HOME` vì dấu nháy đơn ngăn việc mở rộng biến trong đoạn đó. Terminal hiển thị kết quả, còn shell quyết định ý nghĩa của dấu nháy và biểu thức biến.

### 4.2. Lệnh nội tại và chương trình bên ngoài

Một tên lệnh có thể được shell hiểu là alias, hàm, lệnh nội tại hoặc tên chương trình cần tìm. Vì vậy, nhìn một từ như `echo` chưa đủ để kết luận một tệp thực thi bên ngoài sẽ được chạy.

Trong Bash, có thể khảo sát cách một tên lệnh được phân giải bằng:

```bash
type cd
type printf
type ls
```

Kết quả phụ thuộc cấu hình phiên shell. Ví dụ, `ls` có thể được cấu hình thành alias, còn Bash thường có sẵn lệnh nội tại `printf` dù hệ thống cũng có thể cung cấp chương trình bên ngoài cùng tên.

Lệnh `cd` là ví dụ quan trọng:

```bash
pwd
cd /tmp
pwd
```

`cd` thay đổi thư mục làm việc của shell hiện tại. Nếu chỉ chạy một chương trình con độc lập để đổi thư mục cho chính nó, thư mục làm việc của shell cha sẽ không tự thay đổi. Vì thế, thao tác chuyển thư mục dùng trong phiên shell được shell thực hiện bằng lệnh nội tại.

Ví dụ trên chỉ thay đổi thư mục hiện tại của phiên làm việc. Nếu cần quay lại thư mục trước đó trong Bash, có thể dùng `cd -`.

### 4.3. Shell tổ chức luồng dữ liệu

Shell cũng xử lý các ký hiệu như đường ống và chuyển hướng:

```bash
printf '%s\n' alpha beta gamma | wc -l
```

Shell hiểu `|` là cách nối đầu ra chuẩn của lệnh bên trái với đầu vào chuẩn của lệnh bên phải, sử dụng cơ chế đường ống do hệ điều hành cung cấp. `wc -l` đếm số ký tự xuống dòng trong dữ liệu nhận được; với dữ liệu trên, kết quả là `3`.

Điều cần phân biệt là:

1. Shell phân tích cấu trúc đường ống và thiết lập việc thực thi.
2. Các lệnh xử lý dữ liệu theo chức năng của chúng.
3. Nhân cung cấp các cơ chế tiến trình, đường ống và I/O cần thiết.
4. Terminal hiển thị đầu ra cuối cùng mà nó nhận được.

Dấu `|` không phải đối số được gửi nguyên vẹn cho `wc` trong trường hợp này. Nếu đặt nó trong một chuỗi được trích dẫn, ý nghĩa có thể khác vì nó trở thành dữ liệu.

## 5. Terminal: nơi trao đổi văn bản

### 5.1. Terminal và terminal emulator

Về lịch sử, terminal có thể là một thiết bị với bàn phím và màn hình để tương tác với máy tính. Trên máy trạm hiện nay, người dùng thường mở một **terminal emulator**: ứng dụng mô phỏng nhiều chức năng của terminal trong một cửa sổ đồ họa.

Terminal emulator xử lý việc nhập ký tự, hiển thị văn bản và các chuỗi điều khiển. Shell thường là chương trình bắt đầu chạy trong phiên terminal, nhưng terminal cũng có thể hiển thị một chương trình khác. Khi bạn chạy trình soạn thảo dạng văn bản, chương trình đó có thể tiếp nhận tương tác cho đến khi thoát và trả quyền điều khiển về shell.

Đổi terminal emulator chủ yếu thay đổi cách cửa sổ hiển thị, các phím tắt, tab và những tiện ích giao diện. Đổi shell có thể thay đổi cú pháp lệnh, cách nạp cấu hình và các khả năng tương tác. Đó là hai thay đổi độc lập.

### 5.2. Thiết bị terminal và phiên làm việc

Trong một terminal tương tác, có thể thử:

```bash
tty
```

Một kết quả có dạng `/dev/pts/2` thường chỉ một thiết bị terminal giả được cấp cho phiên đó. Số cụ thể có thể khác. Trong một tác vụ không có terminal gắn với đầu vào chuẩn, `tty` có thể báo `not a tty` và trả mã thoát khác không.

Kết quả này không cho biết tên shell hoặc tên ứng dụng terminal emulator. Nó trả lời câu hỏi về thiết bị terminal gắn với đầu vào chuẩn của tiến trình chạy lệnh.

Biến `TERM` cũng dễ bị hiểu nhầm:

```bash
printf '%s\n' "$TERM"
```

`TERM` mô tả kiểu terminal và những khả năng mà chương trình có thể tra cứu để điều khiển hiển thị. Giá trị của biến không phải bằng chứng chắc chắn về tên ứng dụng terminal emulator. Không nên tự đổi biến này chỉ để “đặt tên terminal”, vì một giá trị không phù hợp có thể khiến chương trình hiển thị sai.

### 5.3. Terminal không phụ thuộc bắt buộc vào desktop

Linux có thể cung cấp các phiên console văn bản mà không cần desktop. Khi kết nối SSH tới máy chủ, người dùng cũng thường làm việc với shell thông qua một phiên terminal từ xa.

Trong phiên SSH tương tác có cấp terminal giả, mô hình giản lược là:

```text
Terminal trên máy cá nhân
          |
       SSH client
          |
    Kết nối mạng mã hóa
          |
       SSH server
          |
Shell trên máy chủ từ xa
```

Các lệnh được nhập trong shell từ xa thường tác động lên máy chủ từ xa. Ví dụ, `uname -r` phản ánh nhân của hệ thống từ xa trong phiên đó, không phải nhân của máy đang hiển thị cửa sổ terminal. SSH cũng có thể chạy lệnh không tương tác mà không cấp terminal giả, nên không phải mọi kết nối SSH đều có một thiết bị `/dev/pts/...`.

## 6. Môi trường desktop: không gian làm việc đồ họa

Môi trường desktop thường kết hợp nhiều thành phần: màn hình làm việc, bảng điều khiển, trình quản lý tệp, công cụ thiết lập và những thành phần quản lý hoặc phối hợp cửa sổ. GNOME, KDE Plasma và Xfce là các ví dụ về môi trường desktop.

Các thành phần trong phiên đồ họa phối hợp với hệ thống hiển thị và nhiều dịch vụ nền. Vì thế, desktop không phải một chương trình đơn lẻ bao trùm mọi hoạt động của hệ điều hành.

Trên một máy Ubuntu có desktop, bạn có thể:

- Mở một ứng dụng trực tiếp từ menu hoặc biểu tượng.
- Mở terminal rồi dùng shell để khởi chạy chương trình.
- Thay đổi một số thiết lập bằng công cụ đồ họa.
- Làm việc với các dịch vụ đã chạy từ trước mà không liên quan đến cửa sổ terminal hiện tại.

Một máy Ubuntu Server có thể cung cấp dịch vụ web, cơ sở dữ liệu hoặc SSH mà không cài desktop. Thiếu giao diện đồ họa không có nghĩa hệ điều hành chưa đầy đủ cho vai trò máy chủ. Ngược lại, một máy có desktop vẫn có thể chạy các dịch vụ máy chủ.

Cũng cần phân biệt **môi trường desktop** với **trình quản lý cửa sổ**: trình quản lý cửa sổ phụ trách các hành vi liên quan đến cửa sổ, còn môi trường desktop thường bao gồm một tập hợp rộng hơn các ứng dụng và chức năng tích hợp. Chi tiết tổ chức tùy môi trường đồ họa cụ thể.

## 7. Điều gì xảy ra khi nhập một lệnh?

Xét lệnh sau trong một phiên Bash thông thường:

```bash
ls -l /etc
```

Một luồng thực thi giản lược có thể được mô tả như sau:

1. Terminal chuyển dữ liệu nhập vào phiên đang tương tác.
2. Bash đọc dòng lệnh và phân tích thành tên lệnh cùng các đối số.
3. Bash phân giải `ls`. Nếu đó là chương trình bên ngoài, shell tìm tệp thực thi theo quy tắc của nó, thường có liên quan đến biến `PATH`.
4. Shell tạo và khởi chạy tiến trình theo cơ chế phù hợp. Chương trình `ls` yêu cầu đọc thông tin thư mục thông qua các giao diện hệ thống.
5. Nhân xử lý các yêu cầu tài nguyên cần thiết và trả kết quả hoặc lỗi cho chương trình.
6. Chương trình ghi dữ liệu ra đầu ra chuẩn; terminal nhận dữ liệu và hiển thị.
7. Khi lệnh kết thúc, shell tiếp tục và hiển thị dấu nhắc nếu phù hợp.

Thực tế có thể khác nếu `ls` là alias hoặc hàm, nếu lệnh được đưa vào đường ống, hay nếu có chuyển hướng. Mô hình trên giúp xác định trách nhiệm, không thay thế toàn bộ chi tiết thực thi của một shell.

Ví dụ, lỗi `command not found` thường là dấu hiệu shell không phân giải được tên lệnh theo ngữ cảnh hiện tại. Nó khác với lỗi `Permission denied` khi truy cập một tài nguyên, hoặc việc cửa sổ terminal không vẽ lại đúng. Mỗi dấu hiệu gợi ý một nhánh điều tra khác.

## 8. Thực hành nhận diện các thành phần

Thực hành trong một phiên Bash trên Ubuntu. Các lệnh sau chủ yếu đọc thông tin; chúng không cài gói, sửa mạng hoặc thay đổi cấu hình hệ thống.

### Bước 1: Nhận diện kernel và bản phân phối

```bash
uname -r
cat /etc/os-release
```

Ghi riêng hai kết quả: phiên bản nhân đang chạy và thông tin Ubuntu. Không gộp chúng thành một tên phiên bản duy nhất.

### Bước 2: Quan sát shell đang chạy

```bash
printf '%s\n' "$SHELL"
ps -p "$$" -o pid=,comm=,args=
```

Trong Bash tương tác, `$$` là PID của shell theo ngữ nghĩa của Bash; lệnh `ps` trên giúp quan sát tiến trình tương ứng. Bài thực hành sử dụng shell tương tác thông thường, không dùng trường hợp shell con có ngữ nghĩa PID đặc biệt.

`SHELL` thường chứa đường dẫn shell đăng nhập được thiết lập trong môi trường. Nó có thể giữ nguyên khi bạn khởi chạy một shell khác bên trong phiên hiện tại. Vì vậy, `printf '%s\n' "$SHELL"` không đủ để chứng minh shell hiện tại là chương trình nào.

Tên và dòng lệnh do `ps` trình bày cũng cần được đọc trong ngữ cảnh. Mục tiêu ở đây là kiểm chứng bằng thông tin tiến trình thay vì suy luận từ giao diện của terminal hoặc dấu nhắc.

### Bước 3: Quan sát terminal

```bash
tty
printf '%s\n' "$TERM"
```

Ghi lại hai câu trả lời khác nhau: thiết bị terminal nào gắn với đầu vào chuẩn, và kiểu terminal nào được công bố trong biến môi trường. Chưa thể suy ra tên terminal emulator chỉ từ hai giá trị này.

### Bước 4: Quan sát thông tin phiên desktop

```bash
printf '%s\n' "${XDG_CURRENT_DESKTOP:-không có giá trị}"
```

Biến này có thể cung cấp thông tin về môi trường desktop cho phiên đồ họa. Trong SSH, console hoặc một môi trường được thiết lập khác, nó có thể trống hoặc không phản ánh trực tiếp phiên đang quan sát. Đây là manh mối, không phải một phép thử chắc chắn để xác định mọi môi trường.

### Bước 5: Phân biệt xử lý của shell và dữ liệu

```bash
printf '%s\n' "$HOME"
printf '%s\n' '$HOME'
type cd
type printf
printf '%s\n' one two three | wc -l
```

Giải thích bằng lời: phần nào do shell phân tích, phần nào do lệnh xử lý, và phần nào được terminal hiển thị. Không cần ghi nhớ số PID, số terminal hay chuỗi phiên bản của máy khác; các giá trị đó không phải đáp án cố định.

## 9. Áp dụng vào chẩn đoán

| Hiện tượng | Câu hỏi kiểm tra ban đầu | Lớp cần xem xét trước |
|---|---|---|
| Nhập tên lệnh và nhận `command not found` | Có gõ đúng tên không? Lệnh đã có trong môi trường chưa? Cách phân giải tên và `PATH` ra sao? | Shell và môi trường chương trình |
| Một script chạy bằng Bash nhưng lỗi khi gọi bằng shell khác | Script dùng cú pháp nào? Được chạy bởi trình thông dịch nào? | Shell và cách thực thi script |
| Chữ hoặc màu hiển thị sai trong một chương trình văn bản | Kiểu terminal và cấu hình hiển thị có phù hợp không? | Terminal, biến môi trường và chương trình |
| Không mở được phiên đồ họa nhưng vẫn SSH được | Các thành phần đồ họa và nhật ký liên quan báo gì? | Phiên đồ họa; chưa đủ cơ sở kết luận nhân ngừng hoạt động |
| Một thiết bị không được nhận diện đúng | Thiết bị, trình điều khiển và thông báo hệ thống cho biết gì? | Phần cứng, kernel và cấu hình liên quan |

Bảng là điểm bắt đầu để thu thập bằng chứng. Không nên khẳng định nguyên nhân duy nhất chỉ từ một triệu chứng. Ví dụ, một ứng dụng có thể treo vì nhiều nguyên nhân; đóng cửa sổ terminal rồi mở lại không chứng minh lỗi nằm ở terminal.

Khi đóng terminal hoặc ngắt SSH, tiến trình đang chạy có thể bị ảnh hưởng tùy cách khởi chạy, tín hiệu và cơ chế quản lý phiên. Vì vậy, một dịch vụ cần hoạt động lâu dài nên được vận hành bằng cơ chế quản lý phù hợp, thay vì dựa vào việc giữ một cửa sổ shell mở liên tục.

## 10. Tình huống tự kiểm tra

Một học viên mở hai cửa sổ terminal trên cùng máy Ubuntu. Cửa sổ thứ nhất chạy Bash; trong cửa sổ thứ hai, học viên khởi chạy một shell khác. Sau đó, học viên dùng SSH từ cửa sổ thứ nhất đến một máy Ubuntu Server không cài desktop.

Hãy trả lời trước khi đọc phần đối chiếu:

1. Hai cửa sổ terminal có bắt buộc phải chạy cùng shell không?
2. Khởi chạy shell khác có thay đổi nhân Linux của máy không?
3. Sau khi kết nối SSH, `uname -r` trong phiên từ xa phản ánh hệ thống nào?
4. Máy chủ không có desktop có thể chạy dịch vụ web không?
5. Nếu biến `SHELL` vẫn ghi đường dẫn Bash trong shell vừa khởi chạy, có thể kết luận shell mới chưa chạy không?

### Tự đối chiếu

1. Không. Terminal emulator và shell là hai thành phần khác nhau; các phiên terminal có thể chạy những shell khác nhau.
2. Không. Shell là chương trình không gian người dùng; khởi chạy shell khác không thay nhân đang chạy.
3. Nhân của hệ thống từ xa nơi lệnh được thực thi, trong tình huống SSH thông thường của đề bài.
4. Có. Dịch vụ web không yêu cầu người quản trị phải mở phiên desktop.
5. Không. `SHELL` có thể được kế thừa từ môi trường. Cần xem tiến trình hoặc thông tin thích hợp của shell đang chạy để đối chiếu.

## 11. Ghi nhớ để tiếp tục học

Kernel quản lý tài nguyên và cung cấp các cơ chế hệ điều hành. Shell diễn giải lệnh và tổ chức thực thi. Terminal hỗ trợ tương tác văn bản. Môi trường desktop tổ chức công việc đồ họa. Chúng phối hợp với nhau nhưng có thể thay thế hoặc tồn tại độc lập ở nhiều mức độ khác nhau.

Khi học quản trị Ubuntu, hãy luôn xác định bạn đang thao tác ở lớp nào. Cài APT hoặc Snap package là công việc của các công cụ quản lý phần mềm; thay cấu hình Netplan là thay đổi cấu hình mạng được công cụ áp dụng; cập nhật nhân là thay đổi thành phần nền tảng của hệ điều hành. Biết thành phần chịu trách nhiệm giúp chọn đúng lệnh kiểm tra và hiểu vì sao cùng một thao tác có thể cho kết quả khác nhau giữa máy trạm, phiên SSH và môi trường thực hành tối giản.