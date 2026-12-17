# Chạy lệnh với sudo và kiểm soát ngữ cảnh quyền quản trị

Trong quản trị Ubuntu, một tài khoản thường có thể đọc nhiều thông tin hệ thống nhưng không được tự ý sửa mọi cấu hình hoặc dữ liệu dịch vụ. `sudo` cho phép tài khoản đã được cấp quyền chạy một lệnh dưới danh tính khác, thường là `root`. Điểm quan trọng không chỉ là thêm chữ `sudo` vào đầu dòng, mà là xác định **tiến trình nào nhận quyền, chạy dưới tài khoản nào và xử lý đường dẫn, biến môi trường nào**.

Bài học dùng Ubuntu làm môi trường thực hành. Phần đầu gồm các lệnh quan sát; phần ghi dữ liệu chỉ thao tác trong một thư mục tạm riêng được tạo cho bài. Không cần bật đăng nhập root, cài gói hay sửa chính sách cấp quyền để hoàn thành bài.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt người gọi `sudo`, tài khoản đích và chính sách cho phép thực thi.
- Kiểm tra danh tính hiện tại và danh tính của lệnh được chạy qua `sudo`.
- Giải thích xác thực, bộ nhớ đệm xác thực và giới hạn của `sudo -k`.
- Phân tích phạm vi quyền trong lệnh đơn, pipeline, chuyển hướng và shell con.
- Nhận biết thay đổi về `HOME`, `PATH`, thư mục làm việc và thời điểm khai triển biến.
- Chọn giữa chạy một lệnh riêng và mở shell quản trị, rồi kết thúc đúng ngữ cảnh.

## 1. sudo là cơ chế chạy với danh tính khác

Cú pháp thường dùng:

```text
sudo [tuy_chon_cua_sudo] -- ten_lenh [doi_so_cua_lenh ...]
```

Dấu `--` đánh dấu kết thúc tùy chọn của `sudo`; phần sau là lệnh và các đối số của lệnh đó. Trong nhiều câu lệnh ngắn, bạn cũng thấy dạng không có `--`.

Ví dụ:

```bash
sudo -u root -- id
```

| Thành phần | Ý nghĩa |
|---|---|
| `sudo` | Kiểm tra chính sách, thực hiện xác thực nếu cần và thiết lập ngữ cảnh thực thi |
| `-u root` | Chọn tài khoản đích là `root` |
| `--` | Kết thúc danh sách tùy chọn của `sudo` |
| `id` | Chương trình được chạy dưới danh tính đích nếu được cho phép |

Mặc định phổ biến khi không có `-u` là chạy dưới tài khoản `root`, nhưng chính sách có thể thay đổi tài khoản mặc định. Viết rõ `-u root` hữu ích trong bài thực hành vì nêu tường minh ý định.

Có ba danh tính hoặc ngữ cảnh cần tách biệt:

1. **Người gọi:** tài khoản đang nhập lệnh và được kiểm tra quyền sử dụng `sudo`.
2. **Tài khoản đích:** tài khoản mà tiến trình mới sẽ sử dụng, chẳng hạn `root` hoặc một tài khoản dịch vụ.
3. **Shell hiện tại:** tiến trình nhận dòng lệnh của bạn; nó không tự đổi thành root sau một lệnh `sudo id`.

Trên Linux, UID `0` có vai trò đặc quyền của root. Khả năng thực tế còn chịu các giới hạn như container, namespace, chính sách bảo vệ bắt buộc hoặc chế độ chỉ đọc của hệ thống tệp. Vì vậy, ngay cả một tiến trình UID `0` cũng không làm mọi lỗi thao tác biến mất.

## 2. Nhận biết bản sudo đang dùng trên Ubuntu

Không nên mặc định mọi bản Ubuntu dùng cùng một triển khai `sudo`.

- Các bản Ubuntu trước 25.10 thường dùng triển khai gốc, được tài liệu Ubuntu gọi là `sudo.ws`.
- Từ Ubuntu 25.10, `sudo-rs` trở thành triển khai mặc định; `sudo.ws` vẫn được hỗ trợ trong Ubuntu 26.04 LTS.
- Hệ thống nâng cấp, ảnh máy chủ hoặc cấu hình tùy chỉnh có thể có lựa chọn khác. Kiểm tra máy đang thao tác thay vì suy luận chỉ từ một hướng dẫn cũ.

Thông tin chuyển đổi này được nêu trong [tài liệu quản lý người dùng Ubuntu](https://ubuntu.com/os/docs/latest/how-to/security/user-management/) và [tham chiếu thay thế tiện ích hệ thống](https://ubuntu.com/os/docs/latest/reference/system-utilities/sudo-rs/).

Các lệnh quan sát:

```bash
type -a sudo
sudo -V
sudo --help
man sudo
```

`type -a` giúp phát hiện alias, hàm hoặc nhiều đường dẫn cùng tên. `sudo -V` cho biết thông tin phiên bản. Trang hướng dẫn và trợ giúp của bản đang cài là nơi cần kiểm tra trước khi sử dụng tùy chọn nâng cao.

Bài tập trung vào các thao tác phổ biến như `-u`, `-l`, `-k`, `-n` và `-i`. Không phải mọi tùy chọn của `sudo.ws` đều được `sudo-rs` hỗ trợ. Chẳng hạn, dự án `sudo-rs` nêu rằng `sudo -E` không nằm trong các chức năng được hỗ trợ ở tài liệu hiện hành; việc giữ môi trường cũng có khác biệt. Không đổi triển khai chỉ để sao chép một câu lệnh chưa hiểu. Tham khảo [các khác biệt của sudo-rs](https://github.com/trifectatechfoundation/sudo-rs#differences-from-original-sudo).

## 3. Quyền được cấp bởi chính sách, không phải bởi mật khẩu đúng

Trên Ubuntu cài đặt theo quy trình thông thường, tài khoản ban đầu thường được cấp quyền quản trị qua nhóm `sudo`. Nhưng một tài khoản khác có thể không được cấp, chỉ được chạy một số lệnh hoặc chỉ được chuyển sang một tài khoản đích nhất định.

Xem danh tính và nhóm của phiên hiện tại:

```bash
id
id -u
id -un
```

Các lệnh này không cần `sudo` để xem chính bạn. Sau đó xem quyền mà chính sách công bố cho người gọi:

```bash
sudo -l
```

Tùy cấu hình, thao tác liệt kê có thể yêu cầu xác thực. Kết quả có thể thể hiện tài khoản đích, nhóm đích, các lệnh được phép và các thiết lập liên quan. Hãy đọc đúng những gì được cấp thay vì suy ra “có trong nhóm sudo” nghĩa là luôn có quyền trên mọi máy.

Ví dụ một dòng chính sách dạng:

```text
(ALL : ALL) ALL
```

thể hiện phạm vi rất rộng trong ngữ cảnh liệt kê thông thường: có thể chạy mọi lệnh với các tài khoản và nhóm đích được phép bởi quy tắc đó. Một danh sách chỉ chứa một chương trình cụ thể có phạm vi khác hẳn. Các thiết lập khác và quy tắc phủ định vẫn cần được xét cùng nhau; `sudo -l` không phải lý do bỏ qua phần còn lại của chính sách.

Phân biệt hai câu hỏi:

- **Xác thực:** có xác minh được danh tính theo cơ chế được yêu cầu không?
- **Ủy quyền:** danh tính này có được thực hiện đúng lệnh với đúng tài khoản đích không?

Mật khẩu đúng không tự cấp một quyền chưa tồn tại. `NOPASSWD` trong một quy tắc có nghĩa quy tắc ấy không yêu cầu mật khẩu theo cách tương ứng; nó không có nghĩa mọi lệnh đều được phép.

Bài học không yêu cầu tự thêm quyền vào `/etc/sudoers` hoặc `/etc/sudoers.d/`. Khi công việc quản trị thực sự cần sửa chính sách, công cụ thích hợp là `visudo` và cơ chế kiểm tra cú pháp của nó, cùng quy trình kiểm tra quyền được cấp. Một quy tắc cho phép chạy shell hoặc chương trình có khả năng gọi lệnh khác có thể trao phạm vi lớn hơn tên chương trình gợi ra.

## 4. Xác thực và thời gian ghi nhớ phiên

### 4.1. Mật khẩu của ai?

Trong cấu hình Ubuntu thông thường, người gọi dùng mật khẩu của chính mình để xác thực với `sudo`, thay vì nhập mật khẩu của root. Tài khoản root có thể bị khóa đăng nhập bằng mật khẩu mà người dùng có quyền vẫn thực hiện được `sudo`.

Đó là cấu hình thông thường, không phải quy tắc không thể thay đổi: chính sách và PAM có thể yêu cầu một cơ chế xác thực khác. Đọc lời nhắc thực tế. Khi nhập mật khẩu, terminal có thể không hiển thị ký tự, hoặc hiển thị phản hồi theo bản triển khai và thiết lập; sự vắng mặt ký tự không có nghĩa bàn phím không nhận.

Không đưa mật khẩu vào đối số, biến môi trường hoặc một đoạn `echo mat-khau | sudo ...` để tránh nhập tương tác. Nếu cần tự động hóa, phải có cơ chế cấp quyền phù hợp cho tác vụ và tài khoản thực thi.

### 4.2. Các thao tác với trạng thái xác thực

| Lệnh hoặc tùy chọn | Tác dụng cần hiểu |
|---|---|
| `sudo -v` | Xác thực hoặc làm mới trạng thái phiên nếu được chính sách cho phép; không chạy một tác vụ quản trị riêng |
| `sudo -k` | Khi dùng riêng, làm mất hiệu lực bản ghi xác thực áp dụng cho phiên hiện tại theo cơ chế của bản đang dùng |
| `sudo -K` | Loại bỏ rộng hơn các bản ghi xác thực được triển khai quản lý cho người dùng; có thể ảnh hưởng nhiều phiên |
| `sudo -n ...` | Không hỏi tương tác; nếu cần nhập xác thực mà không thể thực hiện, lệnh thất bại |

Thời hạn và phạm vi ghi nhớ do chính sách quyết định. Không ghi nhớ một số phút như hằng số của mọi Ubuntu. Được ghi nhớ xác thực cũng không bỏ qua bước kiểm tra quyền của lệnh tiếp theo. Các thao tác phiên và tùy chọn cơ bản được mô tả trong [hướng dẫn sudo-rs](https://manpages.debian.org/unstable/sudo-rs/sudo-rs.8.en.html).

Một kiểm tra không ghi dữ liệu hệ thống:

```bash
sudo -n -u root -- id -u
ma_thoat=$?
printf 'Ma thoat: %d\n' "$ma_thoat"
```

Nếu được phép và không cần tương tác, kết quả danh tính đích là `0`. Nếu thất bại, đọc thông báo: có thể cần xác thực, không được cấp lệnh hoặc có vấn đề khác. Mã khác `0` không đủ để kết luận tài khoản hoàn toàn không có quyền sudo.

`sudo -k` không thay đổi chính sách, không xóa quyền thành viên nhóm và không kết thúc một shell root đã mở. Muốn kết thúc shell quản trị, phải thoát shell đó; làm mất hiệu lực bộ nhớ đệm là một việc riêng.

## 5. Kiểm tra danh tính trước và sau sudo

Thực hiện từng lệnh:

```bash
id -u
sudo -u root -- id -u
id -u
```

Với tài khoản thường có UID minh họa là `1000`, kết quả có thể là:

```text
1000
0
1000
```

UID thực của người học có thể khác `1000`. Điểm cần quan sát là lệnh giữa chạy bằng root, còn lệnh cuối trở lại danh tính của shell ban đầu. Shell cha không được nâng quyền vĩnh viễn.

Có thể dùng `sudo -u` với tài khoản khác root nếu chính sách cho phép. Ví dụ khái niệm:

```text
sudo -u tai-khoan-dich -- id
```

`tai-khoan-dich` không phải tài khoản có sẵn để sao chép nguyên văn; cần dùng đúng tài khoản tồn tại và được cấp quyền. Khi kiểm tra ứng dụng, chạy dưới chính tài khoản dịch vụ có thể hữu ích hơn chạy bằng root, vì mục tiêu là tái hiện quyền đọc, ghi thực của ứng dụng.

Dấu nhắc kết thúc bằng `$` hoặc `#` chỉ là cách trình bày có thể tùy chỉnh. Khi cần xác nhận danh tính, dùng `id`, không dựa riêng vào ký tự dấu nhắc.

## 6. Phạm vi sudo trong chuỗi lệnh và pipeline

Một chữ `sudo` không áp dụng cho toàn bộ văn bản còn lại của dòng nhập. Bash vẫn phân tích các toán tử điều khiển và pipeline.

### 6.1. Hai lệnh nối bằng `&&`

```bash
sudo -u root -- id -u && id -u
```

Lệnh `id` bên trái chạy qua `sudo`. Lệnh bên phải do shell hiện tại chạy, nên vẫn mang danh tính người dùng thường. `&&` chỉ quy định lệnh phải chạy khi lệnh trái thành công; nó không truyền đặc quyền từ tiến trình trái sang tiến trình phải.

### 6.2. Pipeline có nhiều tiến trình

Ví dụ minh họa với một đường dẫn được giả định tồn tại:

```text
sudo cat /duong-dan-duoc-bao-ve/nhat-ky.txt | grep -F -- 'error'
```

`cat` chạy với quyền đích của `sudo`; `grep` chạy với quyền của shell người gọi. Dữ liệu đã được `cat` đọc có thể đi qua ống tới `grep` mà không yêu cầu `grep` tự mở tệp gốc.

Ngược lại:

```text
printf '%s\n' 'du lieu' | sudo tee /duong-dan-duoc-bao-ve/ket-qua.txt
```

`printf` là phía tạo dữ liệu với quyền người gọi; `tee` là phía mở tệp đích với quyền được `sudo` cấp. Chính tiến trình phải thực hiện thao tác được bảo vệ mới cần quyền phù hợp.

Các đường dẫn trên là chỗ minh họa, không phải tệp hệ thống cần tạo. Phần thực hành sau sẽ dùng đường dẫn tạm thật.

### 6.3. Gọi một shell quản trị để thực hiện nhiều bước

Có thể đặt nhiều thao tác trong một shell chạy qua `sudo`, nhưng khi đó shell ấy có khả năng thực thi cả đoạn mã. Chính sách phải cho phép thao tác đó, và phạm vi quyền rộng hơn một lệnh đọc riêng.

Một ví dụ chỉ quan sát:

```bash
sudo -u root -- sh -c 'id -u; pwd'
```

Cả `id` và `pwd` nằm trong shell con với danh tính root. Chúng không làm shell bên ngoài đổi danh tính hoặc thư mục. Không dùng việc bọc trong shell như cách lách một chính sách chỉ cho phép một số lệnh giới hạn.

Lệnh `cd` còn minh họa trạng thái thuộc shell: `sudo cd ...` không phải cách đổi thư mục của phiên hiện tại. `cd` thường là builtin; ngay cả việc đổi thư mục trong shell con cũng không đổi thư mục shell cha. Dùng đường dẫn tuyệt đối khi có thể, hoặc mở đúng ngữ cảnh shell khi thực sự cần nhiều bước liên quan.

## 7. Vì sao sudo echo không giải quyết lỗi chuyển hướng?

Xét một câu lệnh có dạng:

```text
sudo echo 'enabled=yes' > /duong-dan-duoc-bao-ve/demo.conf
```

Dấu `>` được **shell hiện tại** xử lý trước khi chạy chương trình. Shell của người dùng thường cố mở tệp đích; nếu không có quyền, việc mở thất bại. `echo` chưa phải tiến trình mở tệp, nên thêm `sudo` trước `echo` không giải quyết nguyên nhân.

```text
Shell người dùng mở tệp cho dấu >
             ↓ nếu bị từ chối
Không khởi chạy được câu lệnh theo dự định
```

Với tác vụ ghi văn bản, `tee` có thể là chương trình mở tệp dưới danh tính quản trị:

```text
printf '%s\n' 'enabled=yes' | sudo tee /duong-dan-duoc-bao-ve/demo.conf
```

Theo cách dùng thông thường, `tee` ghi lại nội dung tệp; `tee -a` nối thêm. `tee` còn in dữ liệu ra stdout; có thể thêm `> /dev/null` ở ngoài để bỏ phần hiển thị đó. Việc shell mở `/dev/null` không cần quyền quản trị đặc biệt.

Không áp dụng ví dụ ghi đè này lên cấu hình thật chỉ để thử quyền. Sửa cấu hình hệ thống cần hiểu định dạng và cách kiểm tra của dịch vụ, không chỉ mở được tệp. Với chỉnh sửa tương tác, tìm hiểu `sudoedit` nếu bản đang dùng hỗ trợ và chính sách cho phép; nó có mô hình khác với việc chạy cả trình soạn thảo bằng root.

Cơ chế xử lý chuyển hướng trước thực thi được trình bày trong [Bash Reference Manual, phần Redirections](https://www.gnu.org/software/bash/manual/bash.pdf#page=47).

## 8. Biến, đường dẫn và môi trường không tự chuyển sang root

### 8.1. Thời điểm khai triển biến

```bash
sudo -u root -- printf 'Gia tri duoc truyen: %s\n' "$HOME"
```

`$HOME` trong dòng này được shell người gọi khai triển trước. `printf` có thể chạy bằng root nhưng nhận đường dẫn home của người gọi như một đối số đã xác định.

So sánh với:

```bash
sudo -u root -- sh -c 'printf "HOME ben trong: %s\n" "$HOME"'
```

Dấu nháy đơn giữ văn bản khỏi bị shell bên ngoài khai triển. `$HOME` được shell bên trong đọc từ môi trường do `sudo` thiết lập. Giá trị cụ thể phụ thuộc chính sách và triển khai; không dùng một tên biến để suy ra chắc chắn danh tính. Kiểm tra bằng `id`.

Mẫu glob cũng thường được shell bên ngoài xử lý trước. Vì thế, thêm `sudo` trước một lệnh không khiến shell người gọi tự có quyền đi vào thư mục bị bảo vệ để khai triển `*.log`.

### 8.2. Những thành phần nên quan sát

| Thành phần | Câu hỏi cần đặt ra |
|---|---|
| UID và nhóm | Tiến trình đang chạy dưới tài khoản nào? |
| Thư mục làm việc | Một đường dẫn tương đối sẽ trỏ đến đâu? |
| `HOME` | Công cụ sẽ tìm cấu hình hoặc dữ liệu người dùng ở đâu? |
| `PATH` | Tên lệnh ngắn được tra trong các thư mục nào? |
| `USER`, `LOGNAME` | Các biến được thiết lập theo chính sách ra sao? |
| `SUDO_USER` | Có ghi lại người gọi ban đầu trong ngữ cảnh sudo này không? |

Một lệnh quan sát có giới hạn, không in toàn bộ môi trường:

```bash
sudo -u root -- sh -c '
    id
    pwd
    printf "HOME=%s\n" "$HOME"
    printf "PATH=%s\n" "$PATH"
    printf "SUDO_USER=%s\n" "${SUDO_USER-}"
'
```

`SUDO_USER` là thông tin ngữ cảnh, không phải cơ chế chứng minh danh tính độc lập cho mọi ứng dụng. Biến môi trường nói chung có thể được thay đổi hoặc được kế thừa trong các ngữ cảnh khác.

Chính sách thường lọc môi trường và có thể đặt `secure_path`. Do đó, một chương trình tìm thấy ở tài khoản thường có thể không được tìm thấy dưới `sudo`, hoặc có đường dẫn khác. Không khắc phục mặc định bằng việc giữ toàn bộ môi trường; xác định đúng chương trình và biến thực sự cần thiết. Xem [sudoers, phần môi trường và secure_path](https://man7.org/linux/man-pages/man5/sudoers.5.html).

Tránh dùng `sudo` cho tác vụ phát triển trong thư mục cá nhân chỉ để vượt qua một lỗi chưa rõ: các tệp tạo mới có thể thuộc root, làm những lần chạy sau bằng tài khoản thường tiếp tục gặp lỗi quyền. Cần xác định tác vụ nào thực sự là quản trị hệ thống, tác vụ nào chỉ cần sửa quyền hoặc vị trí dữ liệu của ứng dụng.

## 9. Một lệnh riêng, sudo -i và sudo -s

| Cách dùng | Ngữ cảnh chính |
|---|---|
| `sudo lenh ...` | Chạy một lệnh riêng, thường dễ xác định phạm vi và kết thúc |
| `sudo -i` | Mở shell đăng nhập của tài khoản đích, mặc định phổ biến là root; môi trường và thư mục được thiết lập theo chế độ đăng nhập |
| `sudo -s` | Mở shell theo cơ chế chọn shell của tùy chọn này; không tương đương hoàn toàn với chế độ đăng nhập `-i` |

`sudo -i` hữu ích khi cần một chuỗi thao tác quản trị liên quan. Nhưng mọi lệnh tiếp theo trong shell đó đều tiếp tục chạy với quyền đích cho tới khi bạn thoát hoặc đổi ngữ cảnh. Chỉ có chữ `sudo` ở dòng mở shell không có nghĩa chỉ một lệnh con bên trong có đặc quyền.

Nếu được chính sách cho phép và muốn quan sát, thực hiện từng bước:

```bash
sudo -i
```

Sau khi đã vào shell mới:

```bash
id -u
pwd
```

Kết thúc ngay sau khi quan sát:

```bash
exit
```

Rồi ở shell ban đầu:

```bash
id -u
sudo -k
```

`exit` đóng shell quản trị. `sudo -k` xử lý trạng thái xác thực cho các lần gọi `sudo` sau. Hai thao tác không thay thế cho nhau. Nếu có nhiều lớp shell lồng nhau, kiểm tra lại `id -u` sau mỗi lần thoát thay vì dựa vào một dấu nhắc quen thuộc.

Cách chọn shell, môi trường và thư mục của `-i` và `-s` được mô tả trong [trang hướng dẫn sudo](https://man7.org/linux/man-pages/man8/sudo.8.html). Đối chiếu thêm hướng dẫn của provider đang cài vì các tùy chọn không hoàn toàn đồng nhất.

## 10. Thực hành: xác định đúng phía cần quyền

### 10.1. Điều kiện và phạm vi

Dùng một máy Ubuntu thực hành bằng tài khoản thường đã được cấp quyền quản trị cho các lệnh trong bài. Nếu `sudo -l` không cho phép tác vụ, dừng ở phần quan sát và dùng môi trường thực hành được cấp quyền; không sửa chính sách để buộc bài chạy.

Bài tạo một thư mục ngẫu nhiên dưới `/var/tmp` bằng root. Thư mục có quyền riêng do `mktemp -d` thiết lập; tài khoản thường không tự truy cập được bên trong theo quyền thông thường. Không dùng `/etc`, dữ liệu dịch vụ hoặc thư mục có sẵn làm đích thử nghiệm.

### 10.2. So sánh danh tính

```bash
id -u
sudo -u root -- id -u
id -u
```

Ghi lại ba kết quả. Nếu kết quả đầu đã là `0`, bạn đang không ở điều kiện tài khoản thường của bài; hãy trở về tài khoản thực hành trước khi tiếp tục.

### 10.3. Tạo thư mục đích riêng

```bash
if thu_muc_lab=$(sudo -u root -- mktemp -d /var/tmp/linux-sudo-lab.XXXXXX); then
    printf 'Thu muc thuc hanh: %s\n' "$thu_muc_lab"
else
    printf '%s\n' 'Khong tao duoc thu muc thuc hanh' >&2
fi
```

Chỉ tiếp tục nếu lệnh thành công và biến chứa đúng đường dẫn mới được in. Giữ nguyên phiên shell để không mất biến. Có thể quan sát thông tin thư mục:

```bash
sudo -u root -- ls -ld -- "$thu_muc_lab"
```

Thư mục do root tạo thường hiện chủ sở hữu root và quyền dạng `drwx------`. Nếu quyền hoặc chính sách truy cập của môi trường khác điều kiện này, hãy ghi lại trước khi dự đoán bước tiếp theo.

### 10.4. Dự đoán thao tác bị từ chối

Chạy đúng đường dẫn của bài:

```bash
sudo -u root -- printf '%s\n' 'enabled=yes' > "$thu_muc_lab/demo.conf"
ma_thoat=$?
printf 'Ma thao tac chuyen huong: %d\n' "$ma_thoat"
```

Trong điều kiện đã nêu, shell của tài khoản thường bị từ chối khi mở tệp trong thư mục root riêng. Mã khác `0` phản ánh thất bại của câu lệnh do bước chuyển hướng. Điều này không có nghĩa `sudo` đã chạy `printf` rồi làm mất quyền giữa chừng.

### 10.5. Đưa quyền đến tiến trình mở tệp

```bash
printf '%s\n' 'enabled=yes' | sudo -u root -- tee "$thu_muc_lab/demo.conf" > /dev/null
ma_thoat=$?
printf 'Ma pipeline: %d\n' "$ma_thoat"
```

Ở đây `tee` mở tệp bằng root. Với pipeline này, `tee` là lệnh cuối; nếu shell chưa bật `pipefail`, mã pipeline cũng là mã lệnh cuối. Khi kiểm tra pipeline tổng quát, cần xét thêm trạng thái các thành phần phía trước.

Đọc lại dữ liệu bằng một lệnh được cấp quyền:

```bash
sudo -u root -- cat -- "$thu_muc_lab/demo.conf"
```

Kết quả mong đợi:

```text
enabled=yes
```

Nối thêm một dòng thay vì ghi đè:

```bash
printf '%s\n' 'mode=lab' | sudo -u root -- tee -a "$thu_muc_lab/demo.conf" > /dev/null
sudo -u root -- cat -- "$thu_muc_lab/demo.conf"
```

Nếu hai lần ghi thành công, kết quả là hai dòng theo đúng thứ tự:

```text
enabled=yes
mode=lab
```

### 10.6. Đối chiếu và dọn dẹp

Tự trả lời trước khi đọc phần đối chiếu:

1. Tiến trình nào mở tệp trong thử nghiệm thất bại?
2. Tiến trình nào mở tệp trong thử nghiệm thành công?
3. Sau các lệnh này, shell hiện tại có thành root không?
4. Vì sao `tee -a` khác với `tee` không có `-a`?

Đối chiếu:

- Thử nghiệm đầu: shell người gọi mở tệp cho `>`, nên không có quyền đi qua thư mục root riêng.
- Thử nghiệm sau: `tee` chạy bằng root và trực tiếp mở đích; phần tạo chuỗi không cần đặc quyền.
- Mỗi `sudo` chỉ thiết lập ngữ cảnh cho lệnh được gọi. Shell cha vẫn là tài khoản thường.
- `-a` yêu cầu nối thêm; không có nó, nội dung cũ của tệp đích có thể bị thay thế.

Sau khi xác nhận biến vẫn chứa đúng đường dẫn tạm được tạo cho bài, xóa đúng tệp và bỏ thư mục rỗng:

```bash
sudo -u root -- rm -- "$thu_muc_lab/demo.conf"
sudo -u root -- rmdir -- "$thu_muc_lab"
sudo -k
```

Không cần xóa đệ quy. Nếu thư mục chứa thêm dữ liệu, `rmdir` sẽ không loại bỏ nó; khi đó kiểm tra dữ liệu còn lại thay vì mở rộng phạm vi xóa.

## 11. Chẩn đoán một lỗi sudo theo đúng lớp

| Hiện tượng | Hướng kiểm tra đầu tiên |
|---|---|
| Không tìm thấy `sudo` | Môi trường có cung cấp công cụ không, `PATH` và ảnh hệ thống đang dùng |
| Xác thực thất bại | Lời nhắc yêu cầu cơ chế gì, tài khoản có hợp lệ không, có lỗi PAM được báo không |
| Đúng mật khẩu nhưng lệnh bị từ chối | Chính sách cho đúng người gọi, tài khoản đích, chương trình và đối số |
| `sudo -n` thất bại | Có cần tương tác hoặc có bị từ chối bởi chính sách không; đọc thông báo cụ thể |
| `sudo echo ... > tep` vẫn bị từ chối | Shell nào đang mở tệp cho chuyển hướng |
| Lệnh dùng đường dẫn tương đối xử lý sai nơi | Thư mục làm việc của tiến trình được gọi |
| Lệnh qua sudo không tìm được tiện ích | Đường dẫn thực của chương trình và `PATH` trong ngữ cảnh đích |
| Chạy root vẫn gặp lỗi | Hệ thống tệp chỉ đọc, ràng buộc container, chính sách bảo vệ, dữ liệu đầu vào hoặc lỗi ứng dụng |
| Sau `sudo -k` vẫn đang ở root | Có còn shell quản trị hoặc tiến trình đặc quyền đã mở trước đó không |

Khi một lệnh chạy được nhưng tác vụ thất bại, mã thoát thường có thể đến từ chính chương trình đích. Khi `sudo` không thể xác thực, ủy quyền hoặc khởi chạy, cũng có mã lỗi. Cần giữ thông báo chẩn đoán cùng mã thoát; không diễn giải mọi giá trị khác `0` thành cùng một nguyên nhân.

Tùy bản triển khai và cấu hình, lời gọi sudo có thể để lại nhật ký hệ thống; việc ghi các lần bị từ chối hoặc toàn bộ đầu vào, đầu ra không phải khả năng luôn được bật. Đặc biệt, mở một shell root không bảo đảm mọi lệnh bên trong được ghi thành từng lời gọi sudo riêng. Khi cần truy vết, phải biết nguồn nhật ký và chính sách ghi nhận thực tế.

Trước một thao tác quản trị, hãy xác định người gọi, tài khoản đích, lệnh thực thi và đường dẫn tác động. Sau thao tác, kiểm tra kết quả của chương trình rồi kết thúc shell quản trị nếu đã mở. Khi kiểm soát được những ngữ cảnh đó, `sudo` trở thành một công cụ cấp quyền có phạm vi rõ ràng trong công việc quản trị Linux.
