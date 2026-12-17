# Làm quen với terminal, console TTY và phiên đăng nhập

Người dùng Ubuntu có thể nhập lệnh trong cửa sổ đồ họa, trên một console toàn màn hình hoặc qua SSH từ máy trạm khác. Các môi trường này đều có thể cho một dấu nhắc shell tương tự nhau, nhưng khác đường nhập/xuất, cách đăng nhập và phạm vi máy đang được điều khiển.

Bài học thuộc chương Dòng lệnh. Mục tiêu là phân biệt terminal, shell, TTY và phiên đăng nhập; nhận diện đúng tài khoản/máy hiện tại; mở và rời các phiên cơ bản mà không nhầm với tắt hệ điều hành. Các thao tác chính chỉ quan sát hoặc dùng chương trình vô hại, phù hợp Ubuntu Desktop và Server trong môi trường lab.

## 1. Bốn khái niệm cần tách riêng

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| Terminal | Kênh tương tác văn bản: nhận phím, hiển thị đầu ra và xử lý các quy tắc terminal | Cửa sổ trình giả lập terminal; console text |
| Trình giả lập terminal | Ứng dụng cung cấp trải nghiệm terminal trong môi trường phần mềm | Một ứng dụng terminal trên Ubuntu Desktop hoặc máy trạm |
| Shell | Chương trình diễn giải lệnh và khởi chạy công việc | Bash, một shell thường gặp trên Ubuntu |
| Phiên đăng nhập | Ngữ cảnh người dùng được tạo qua một cơ chế đăng nhập | Đăng nhập console, phiên desktop, đăng nhập SSH |

**CLI** — giao diện dòng lệnh — là kiểu tương tác bằng lệnh văn bản. **TUI** — giao diện văn bản có bố cục tương tác — có thể có menu hoặc bảng, chẳng hạn trình cài Server dạng text. Cả CLI và TUI đều có thể được hiển thị qua terminal.

Một cửa sổ terminal không phải kernel. Bash cũng không phải toàn bộ hệ điều hành. Khi chạy lệnh, shell phân tích đầu vào rồi thực hiện lệnh nội tại hoặc gọi chương trình; các chương trình cần tài nguyên sẽ sử dụng giao diện hệ điều hành.

### Mô hình trên Desktop

```text
Người dùng
  -> ứng dụng terminal trong phiên desktop
  -> pseudo-terminal (PTY)
  -> shell như Bash
  -> lệnh nội tại hoặc chương trình được khởi chạy
  -> dịch vụ của kernel khi cần
```

### Mô hình qua SSH

```text
Máy trạm: terminal -> SSH client
                       |
                  kết nối SSH
                       |
Ubuntu server: SSH server -> PTY nếu được cấp -> shell/chương trình
```

Cửa sổ vẫn ở máy trạm, nhưng sau khi SSH thành công, lệnh thường được thực thi trên server. Không xác định máy đích bằng vị trí cửa sổ trên màn hình.

## 2. TTY, virtual console và PTY

### 2.1. TTY là một họ giao diện terminal

Tên TTY có nguồn gốc lịch sử từ thiết bị terminal văn bản. Trong Linux hiện đại, nó còn được dùng cho các giao diện terminal được kernel quản lý và các ngữ cảnh liên quan.

Những đường dẫn có thể gặp:

| Đường dẫn | Cách hiểu khái quát |
| --- | --- |
| `/dev/tty1`, `/dev/tty2`, ... | Các virtual console được hệ thống cung cấp theo cấu hình |
| `/dev/ttyS0` hoặc thiết bị serial tương ứng | Một đường console/terminal nối tiếp nếu được dùng |
| `/dev/pts/0`, `/dev/pts/1`, ... | Đầu terminal của pseudo-terminal, thường gặp với terminal đồ họa hoặc SSH tương tác |
| `/dev/tty` | Tham chiếu tới controlling terminal của tiến trình gọi, khi có |
| `/dev/console` | Thiết bị console hệ thống, không được coi là tên thay thế cho mọi TTY |

[Linux manual về tty](https://www.man7.org/linux/man-pages/man4/tty.4.html) và [pty](https://www.man7.org/linux/man-pages/man7/pty.7.html) giải thích giao diện terminal cùng pseudo-terminal. Đường dẫn ở bảng là thiết bị/giao diện, không phải tệp văn bản để mở rồi ghi tùy ý.

### 2.2. Virtual console là các màn hình làm việc khác nhau

Trên một Ubuntu cài đầy đủ, hệ thống có thể cung cấp các virtual console text. Một chương trình như getty chuẩn bị terminal đăng nhập; sau xác thực, shell của người dùng được chạy theo cấu hình.

Chuyển từ màn hình đồ họa sang TTY text không tự tắt desktop hoặc đăng xuất người dùng đồ họa. Nó chuyển màn hình/terminal đang được quan sát. Các phiên khác có thể vẫn hoạt động phía sau.

VM có console do hypervisor cung cấp để xem màn hình và gửi phím. Cửa sổ đó có thể đang hiển thị firmware, GRUB, TTY hoặc desktop ở từng thời điểm; “console VM” không luôn đồng nghĩa `/dev/tty1`.

### 2.3. PTY giúp ứng dụng cung cấp terminal bằng phần mềm

Một terminal đồ họa thường tạo một PTY cho shell. SSH tương tác cũng có thể cấp PTY ở máy đích, nên lệnh `tty` có thể trả `/dev/pts/N` ở cả hai trường hợp.

Do đó, `/dev/pts/0` không chứng minh phiên là SSH hoặc đang ở máy khác. Số `0` chỉ là định danh trong môi trường đang quan sát; hai máy có thể cùng có `/dev/pts/0` mà không có quan hệ với nhau.

Không phải mọi lệnh SSH đều có PTY. Chạy một lệnh từ xa không tương tác hoặc dùng công cụ tự động có thể không cấp terminal; khi đó `tty` có thể báo không phải TTY. Đây chưa phải lỗi của server.

## 3. Mở terminal trên Ubuntu Desktop

Có thể mở ứng dụng terminal từ trình tìm kiếm ứng dụng. Trên nhiều cấu hình Ubuntu Desktop, Ctrl+Alt+T mở terminal; phím tắt và tên ứng dụng có thể khác theo desktop hoặc phiên bản. [Hướng dẫn dòng lệnh của Ubuntu Desktop](https://ubuntu.com/desktop/docs/en/latest/tutorial/the-linux-command-line-for-beginners/) mô tả cách bắt đầu này.

Mở một cửa sổ, rồi một tab/cửa sổ thứ hai nếu ứng dụng hỗ trợ. Hai nơi có thể cùng hiện một tên người dùng và hostname, nhưng thường có tiến trình shell riêng.

Không cần khởi chạy ứng dụng terminal bằng quyền root. Tài khoản thường là môi trường mặc định; chỉ dùng `sudo` cho thao tác cụ thể cần quyền quản trị ở các bài sau.

### Đọc dấu nhắc shell

Ví dụ:

```text
labadmin@ubuntu-lab-01:~$
```

Có thể hiểu theo cấu hình thường gặp:

- `labadmin`: tên người dùng được prompt hiển thị.
- `ubuntu-lab-01`: hostname được hiển thị.
- `~`: thư mục cá nhân của người dùng hiện tại trong ngữ cảnh shell.
- `$`: dấu nhắc thường dùng cho người dùng không phải root.

Một prompt có thể được sửa để hiện nội dung tùy ý. Dấu `#` thường được dùng cho shell root, nhưng **không phải bằng chứng quyền đáng tin cậy**. Dùng `id` và các lệnh nhận diện ở phần sau.

Trong tài liệu, `$` hoặc `#` đôi khi được in trước lệnh để biểu thị prompt. Nếu code block chỉ có `pwd`, nhập `pwd`; không thêm `$`. Cũng không copy dòng kết quả trở lại shell như một lệnh mới.

## 4. Đăng nhập trên console TTY

### 4.1. Chuẩn bị đường quay lại

Thực hiện trên VM hoặc máy lab có bàn phím/console được phép dùng. Lưu công việc đang mở và xác định cách gửi tổ hợp phím qua hypervisor nếu cần.

Trên nhiều hệ, Ctrl+Alt+F3 có thể chuyển sang một TTY text. Một số bàn phím cần thêm phím Fn, hoặc host/hypervisor chặn tổ hợp và cần menu Send Key. Không giả định mọi hệ có màn hình đồ họa ở F1/F2 hoặc TTY text ở F3.

Nếu không có virtual console theo cấu hình hiện tại, ghi không áp dụng thay vì tự bật thêm getty hoặc thay target của cả hệ.

### 4.2. Đăng nhập bằng tài khoản thường

Một màn hình text có thể hiện:

```text
ubuntu-lab-01 login:
```

Nhập username của Ubuntu guest, Enter, rồi mật khẩu theo lời nhắc. Username phân biệt hoa/thường theo quy tắc tài khoản của hệ; không dùng tên tài khoản Windows host trừ khi đó cũng là tài khoản đã tạo trong guest.

Khi nhập mật khẩu, thường **không có ký tự hoặc dấu sao được hiển thị**. Nhập bình thường rồi Enter. Nếu đăng nhập thất bại, kiểm tra layout bàn phím, Caps Lock và tài khoản đúng trước khi thử lại có chủ đích; không liên tục đoán mật khẩu.

Nếu không có tài khoản hợp lệ hoặc không biết mật khẩu console, không dùng bài làm quen terminal để thay đổi cơ chế xác thực. Dùng tài khoản lab đã được chuẩn bị hoặc xác minh phần này bằng phiên phù hợp.

### 4.3. Chuyển TTY khác với logout

Sau đăng nhập, đổi sang một virtual console khác hoặc quay lại desktop theo cách môi trường hỗ trợ. Phiên text trước thường vẫn đăng nhập; đổi màn hình không khóa hoặc kết thúc nó.

Khi đã quay lại đúng TTY text và muốn kết thúc phiên, dùng `exit`. Mục tiêu là thấy lại lời nhắc `login:` của TTY đó. Không để một console quản trị còn đăng nhập rồi chỉ chuyển sang màn hình khác và coi đã logout.

Trên Server không có desktop, việc quay về “giao diện đồ họa” không áp dụng. Console text chính là một phương thức sử dụng bình thường, không phải bằng chứng hệ đang ở chế độ cứu hộ.

## 5. Nhận diện mình đang ở đâu bằng dữ kiện thật

Chạy trong một shell Bash của môi trường Ubuntu cần quan sát:

```bash
whoami
id
hostname
pwd
tty
```

| Lệnh | Dữ kiện chính | Giới hạn |
| --- | --- | --- |
| `whoami` | Tên tương ứng effective user hiện tại | Không tự cho biết máy nào hoặc phiên được tạo ra sao |
| `id` | UID, GID và các nhóm của ngữ cảnh gọi | Cần phân biệt tài khoản thường với một lệnh đổi quyền |
| `hostname` | Tên máy được hệ đang chạy báo cáo | Có thể trùng tên máy khác |
| `pwd` | Thư mục làm việc hiện tại | Không phải luôn thư mục cá nhân |
| `tty` | Terminal gắn với standard input nếu có | Không tự phân biệt SSH với terminal local |

Nếu đang làm việc với nhiều VM, kết hợp hostname, endpoint SSH và hồ sơ VM. Một prompt giống nhau ở hai máy không phải lý do gộp chúng thành cùng hệ.

### Nhận diện shell đang chạy

Trong Bash có thể dùng:

```bash
ps -p $$ -o pid,ppid,tty,comm,args
printf 'Configured login shell: %s\n' "$SHELL"
```

`$$` là tham số của Bash được mở rộng thành PID shell theo ngữ cảnh tương ứng; dùng ở shell tương tác cấp hiện tại trong bài. Lệnh `ps` cho chương trình và đối số thật của tiến trình đó.

`$SHELL` thường phản ánh shell đăng nhập được cấu hình/inherit, **không bảo đảm chính là shell đang chạy**. Nếu người dùng mở một Bash con hoặc chạy shell khác, biến này có thể vẫn giữ giá trị trước.

Chỉ dùng cú pháp Bash của bài khi đang ở Bash. Không copy nguyên các lệnh có `$$` hoặc `$SHELL` vào PowerShell rồi mong cùng ý nghĩa; terminal host có thể chạy một ngôn ngữ shell khác.

### Nếu có SSH

```bash
printf 'SSH_CONNECTION=%s\n' "$SSH_CONNECTION"
printf 'SSH_TTY=%s\n' "$SSH_TTY"
```

Các biến thường hỗ trợ nhận diện ngữ cảnh SSH và PTY, nhưng biến môi trường có thể thiếu, được kế thừa hoặc thay đổi. Phối hợp với tiến trình, endpoint và hồ sơ máy thay vì coi một biến là bằng chứng duy nhất.

## 6. Phiên đăng nhập, tiến trình shell và cửa sổ không có quan hệ một-một

Một lần đăng nhập desktop có thể chứa nhiều cửa sổ terminal. Mỗi cửa sổ có thể có một shell riêng, nhưng chúng không nhất thiết tạo một phiên logind mới cho mỗi tab.

Ngược lại, đăng nhập một TTY rồi mở một kết nối SSH có thể tạo các ngữ cảnh đăng nhập khác nhau, dù cùng username. Một người dùng có thể có nhiều phiên đồng thời trên cùng máy.

### Các cách dùng từ “session” cần phân biệt

| Ngữ cảnh | Ý nghĩa trong bài |
| --- | --- |
| Phiên desktop/console/SSH | Ngữ cảnh đăng nhập người dùng theo cơ chế truy cập |
| Session do systemd-logind quản lý | Đối tượng phiên có ID, loại và trạng thái của logind |
| Session ID trong quản lý tiến trình Linux | SID liên quan nhóm tiến trình và controlling terminal |
| Shell hiện tại | Một tiến trình diễn giải lệnh; có thể nằm trong các phiên nói trên |
| Tab/cửa sổ terminal | Đối tượng giao diện của ứng dụng terminal |

Không suy ID logind là PID hoặc SID của kernel. Chúng là các không gian định danh phục vụ những chức năng khác nhau.

### Quan sát phiên trên hệ có systemd-logind

```bash
who
loginctl list-sessions
```

Chọn một ID thật từ danh sách rồi đọc:

```bash
loginctl session-status ID_THAT
```

Thay `ID_THAT`, không giữ nguyên chữ mẫu. Có thể xem phiên của chính lời gọi khi được môi trường ghi nhận:

```bash
loginctl session-status
```

[Tài liệu loginctl](https://www.freedesktop.org/software/systemd/man/255/loginctl.html) phân biệt danh sách phiên với trạng thái từng phiên. Kết quả `who` và `loginctl` có thể khác phạm vi ghi nhận; không dùng một bảng làm kiểm kê đầy đủ mọi tiến trình hoặc mọi người dùng ứng dụng.

Trong container, một số WSL hoặc môi trường tối giản, logind có thể không tồn tại hoặc không ghi phiên theo cách của Ubuntu cài đầy đủ. Đó là giới hạn môi trường; không cài hay restart hệ thống quản lý phiên chỉ để làm bảng giống ví dụ.

Không thử các lệnh terminate/kill-session trong bài quan sát. Chúng có thể kết thúc các tiến trình và công việc thuộc phiên được chọn.

## 7. Login shell và interactive shell

Bash phân biệt ít nhất hai đặc điểm độc lập:

- **Interactive:** shell tương tác với người dùng theo các điều kiện/cách gọi của nó.
- **Login shell:** shell được gọi trong chế độ login, ảnh hưởng các file khởi tạo/thoát được đọc.

Một shell có thể tương tác nhưng không phải login shell. Ví dụ terminal đồ họa thường mở interactive non-login shell; đăng nhập TTY thường có login shell. Cấu hình ứng dụng có thể đổi cách gọi, nên đây là mô hình thường gặp, không phải quy tắc cho mọi terminal.

Trong Bash:

```bash
printf 'Shell flags: %s\n' "$-"
if shopt -q login_shell; then
    printf '%s\n' 'This Bash is a login shell'
else
    printf '%s\n' 'This Bash is not a login shell'
fi
```

Ký tự `i` trong `$-` cho biết Bash interactive. `shopt -q login_shell` kiểm tra thuộc tính login của Bash. Các tên này nói về cách gọi shell, không tự nói rằng người dùng có quyền root hoặc đang ở một phiên mạng.

[Bash Reference Manual](https://www.gnu.org/software/bash/manual/bash.pdf) giải thích các loại shell và startup file. Ở bài làm quen, chỉ cần nhận ra vì sao hai shell có thể khởi tạo biến hoặc prompt khác nhau; chưa cần sửa `.profile`, `.bashrc` hoặc các file khởi tạo.

Một lệnh `sudo` thường chạy một chương trình với quyền theo chính sách; nó không tự đưa người dùng sang một máy khác. Những cách mở shell với quyền cao là chủ đề riêng, không cần cho thực hành quan sát này.

## 8. Nhập lệnh, đọc kết quả và điều khiển tương tác cơ bản

### 8.1. Một dòng lệnh thường gồm gì?

```bash
printf '%s\n' 'Xin chao Ubuntu'
```

- `printf` là lệnh.
- `'%s\n'` là chuỗi định dạng.
- `'Xin chao Ubuntu'` là dữ liệu cần in.

Dấu nháy giúp giữ một đối số có dấu cách và kiểm soát cách shell diễn giải nội dung. Không thay dấu nháy thẳng trong code bằng dấu nháy cong do trình soạn thảo văn bản tạo.

Gõ lệnh rồi Enter để gửi. Khi chương trình kết thúc, shell thường hiện prompt trở lại. Nếu chưa thấy prompt, có thể chương trình vẫn chạy hoặc đang chờ đầu vào; không mặc định terminal treo.

### 8.2. Các phím nên biết

| Phím | Hành vi thường gặp | Giới hạn |
| --- | --- | --- |
| Tab | Hoàn thành lệnh hoặc tên đường dẫn theo shell | Có thể cần nhiều ký tự hơn hoặc hiện nhiều lựa chọn |
| Mũi tên lên/xuống | Duyệt lịch sử lệnh trong shell tương tác | Xem lại nội dung trước Enter, nhất là lệnh có tác động |
| Ctrl+C | Yêu cầu ngắt công việc foreground trong terminal theo cấu hình | Chương trình có thể xử lý signal theo cách riêng |
| Ctrl+D ở dòng nhập shell rỗng | Gửi dấu hiệu EOF; thường làm shell thoát nếu không cấu hình bỏ qua | Không phải lệnh tắt máy; trong chương trình khác có ý nghĩa khác |
| Ctrl+L | Làm sạch/căn lại vùng hiển thị theo hỗ trợ shell/terminal | Không phải xóa lịch sử hoặc bảo vệ dữ liệu đã hiển thị |
| Ctrl+Z | Thường tạm dừng foreground job | Không đồng nghĩa hủy hoặc hoàn tất chương trình |

Nếu tạm dừng một chương trình vô tình và nó thuộc shell hiện tại, có thể xem `jobs` rồi dùng `fg` cho công việc thích hợp. Không bấm Ctrl+Z để rời một giao dịch cài đặt rồi bỏ mặc công việc bị dừng.

Với một terminal có bật software flow control, Ctrl+S có thể tạm dừng đầu ra và Ctrl+Q có thể tiếp tục. Hành vi này tùy cấu hình; không kết luận mọi màn hình không đổi đều do flow control.

### 8.3. Bài thử ngắt vô hại

Chạy:

```bash
sleep 30
```

Trong lúc chưa có prompt, bấm Ctrl+C. Với cấu hình terminal/Bash thông thường, lệnh sleep bị ngắt và prompt trở lại. Không dùng một lệnh ghi đĩa hoặc cài gói để luyện phím ngắt.

### 8.4. Bài thử chương trình chờ đầu vào

Chạy:

```bash
cat
```

Gõ một dòng văn bản vô hại rồi Enter. `cat` không có tên tệp sẽ đọc standard input và ghi standard output, nên có thể thấy dòng nhập được echo bởi terminal rồi xuất lại bởi chương trình.

Ở đầu một dòng trống, bấm Ctrl+D để báo EOF; `cat` kết thúc và shell hiện prompt. Nếu bấm Ctrl+D khi dòng còn ký tự chưa gửi, hành vi có thể khác việc đóng đầu vào ngay. Bài thử giúp hiểu rằng một chương trình chờ dữ liệu không phải terminal hỏng.

Không paste bí mật hoặc lệnh hệ thống vào phần thử này. Mục tiêu chỉ là nhìn luồng nhập/xuất.

## 9. Sao chép và dán trong terminal

Trong nhiều terminal đồ họa, copy/paste dùng Ctrl+Shift+C và Ctrl+Shift+V, khác Ctrl+C để ngắt chương trình. Menu chuột hoặc cách chọn văn bản cũng tùy ứng dụng. Console text thường không có cùng clipboard như ứng dụng desktop.

Qua SSH, clipboard thuộc ứng dụng terminal ở máy trạm; text được dán đi qua kết nối tới chương trình đang nhận đầu vào trên server. Điều này không yêu cầu guest tools của VM làm clipboard hoạt động.

### Thói quen nhập có kiểm tra

- Đọc đoạn lệnh trước khi dán, nhận diện máy đích và tác dụng.
- Không copy cả prompt, kết quả đầu ra hoặc dấu chỉ dẫn không thuộc lệnh.
- Dán từng đoạn ngắn khi mới học, xem lại rồi mới Enter.
- Với nhiều dòng, hiểu rằng terminal/shell có thể xử lý và chạy theo khả năng của chúng; không dựa hoàn toàn vào một cơ chế bảo vệ paste.
- Không đưa mật khẩu, token hoặc private key vào lệnh chỉ để thử hiển thị vì chúng có thể hiện trong terminal, log hoặc lịch sử.

Nếu đang ở lời nhắc mật khẩu, việc paste có thể đưa dữ liệu trực tiếp vào trường xác thực không echo. Nếu đang ở shell, cùng dữ liệu có thể được diễn giải như lệnh. Trước khi dán, nhìn đúng chương trình đang chờ đầu vào.

Gõ lệnh sai như `pwdd` thường chỉ cho thông báo không tìm thấy lệnh, không có nghĩa toàn terminal ngừng hoạt động. Kiểm tra chính tả, hoa/thường và ngữ cảnh shell thay vì thêm `sudo` vào mọi lỗi.

## 10. Mỗi shell có trạng thái riêng

Mở hai terminal/tab A và B trong cùng phiên desktop. Ở cả hai:

```bash
pwd
ps -p $$ -o pid,ppid,tty,comm
```

Sau đó chỉ ở A:

```bash
cd /tmp
pwd
```

Ở B chạy lại:

```bash
pwd
```

Thư mục hiện tại của B thường không đổi theo A. Mỗi shell có thư mục làm việc và biến của riêng nó. Điều này giúp giải thích vì sao đặt một biến hoặc `cd` ở cửa sổ này không tự đổi cửa sổ khác.

Tuy nhiên, hai shell không có filesystem riêng chỉ vì ở hai tab. Nếu cùng máy và quyền cho phép, chúng có thể đọc cùng tệp trên đĩa. Không dùng bài “trạng thái shell riêng” để suy rằng xóa tệp ở tab A sẽ không ảnh hưởng tab B.

### Quan sát shell con mà không đổi hệ thống

Trong một terminal Bash, ghi PID hiện tại:

```bash
printf 'Before child shell: %s\n' "$$"
bash
```

Bây giờ đang ở một Bash con, thường prompt vẫn gần giống. Chạy:

```bash
printf 'Inside child shell: %s\n' "$$"
ps -p $$ -o pid,ppid,tty,comm
```

Dùng:

```bash
exit
```

Sau đó in lại PID để thấy trở về shell cha. Đây không phải đăng nhập sang một máy khác và không nhất thiết tạo phiên logind mới. Nó minh họa một lần `exit` thường rời lớp shell đang dùng, không đóng mọi lớp cùng lúc.

Không thực hiện chuỗi mở shell con nhiều lần rồi dùng Ctrl+D lặp mà không quan sát; dễ thoát thêm một lớp SSH hoặc login shell khi tưởng còn ở lớp con.

## 11. Phân biệt thoát shell, logout, khóa màn hình và tắt máy

| Hành động | Tác động thường gặp | Điều không được suy ra |
| --- | --- | --- |
| `exit` trong shell con | Rời shell con, trở lại cha | Không tự logout mọi phiên |
| `exit` trong terminal đồ họa | Shell kết thúc; tab/cửa sổ có thể đóng theo cấu hình | Không tự kết thúc toàn desktop |
| `exit` trong login shell TTY | Kết thúc phiên text tương ứng | Không tắt hệ điều hành |
| `exit` ở shell remote qua SSH | Kết thúc shell remote và thường trở lại shell client | Không tự shutdown server |
| Khóa màn hình | Giữ phiên đang chạy nhưng yêu cầu mở khóa để tiếp tục | Không đảm bảo các TTY khác đều đã logout |
| Logout desktop | Kết thúc phiên desktop theo quy trình | Không đồng nghĩa những phiên SSH/TTY khác đều không còn |
| Poweroff/reboot | Tác động cả hệ thống theo quy trình quản trị | Không dùng thay thao tác rời một terminal |

Trong Bash, `logout` dùng cho login shell; ở non-login shell nó có thể báo không phải login shell. `exit` là cách rõ ràng để rời shell hiện tại trong các bài cơ bản. Ctrl+D ở prompt rỗng thường tương đương yêu cầu kết thúc đầu vào, nhưng còn tùy cấu hình Bash như việc bỏ qua EOF.

Đóng cứng cửa sổ terminal hoặc mất mạng có thể tác động tới các tiến trình liên quan theo cách của shell, terminal và service/session manager. Không bảo đảm một job sẽ tiếp tục chạy chỉ vì nó đã được đưa nền bằng `&`.

Các công việc dài cần công cụ quản lý phù hợp như service hoặc terminal multiplexer theo mục tiêu. Bài này không khởi chạy tác vụ quan trọng rồi đóng phiên để thử tính bền vững của nó.

## 12. Khi màn hình hoặc phiên có vẻ bất thường

| Hiện tượng | Có thể là | Kiểm tra đầu tiên |
| --- | --- | --- |
| Không thấy ký tự khi nhập mật khẩu | Terminal tắt echo cho xác thực | Đọc đúng lời nhắc, kiểm tra bàn phím |
| Không có prompt sau chạy lệnh | Chương trình còn chạy/chờ input hoặc shell đang chờ cú pháp hoàn chỉnh | Xem dòng lệnh vừa nhập và lời nhắc hiện tại |
| Thấy prompt phụ như `>` | Bash đang chờ phần tiếp theo, ví dụ thiếu dấu nháy | Với lệnh lab vô hại có thể Ctrl+C để bỏ dòng rồi nhập lại đúng |
| `tty` báo không phải TTY | Không có terminal trên standard input | Ngữ cảnh script, pipeline hoặc SSH không tương tác |
| TTY text không có clipboard desktop | Hai kênh hiển thị/phiên khác nhau | Dùng gõ ngắn hoặc phương thức chuyển dữ liệu thích hợp |
| Chuyển TTY không được | Phím bị host giữ, khác mapping hoặc không có console tương ứng | Menu gửi phím và cấu hình lab |
| Thấy `grub>` hoặc `(initramfs)` | Chặng boot khác shell Ubuntu thông thường | Xác định môi trường trước khi nhập lệnh quản trị |
| Gõ không hiện hoặc đầu ra đứng yên | Chương trình/cấu hình terminal, kết nối hoặc flow control | Phân biệt phiên còn sống với mạng bị mất |
| `loginctl` không dùng được | Môi trường không có logind hoặc không ghi phiên tương ứng | PID 1 và loại môi trường, không tự restart cả hệ |

Không bắt đầu bằng reboot hoặc tắt console quản trị khi chưa biết chương trình nào đang chạy. Với VM, console từ hypervisor và SSH là hai đường độc lập có thể hỗ trợ đối chiếu. Một đường mất kết nối chưa chứng minh đường kia cũng mất.

Nếu phải khôi phục hiển thị terminal bằng các lệnh như `reset`, đọc tác động của lệnh và ngữ cảnh trước. Không paste hàng loạt “lệnh cứu terminal” trong một shell đang mở câu lệnh dang dở hoặc một ứng dụng không phải shell.

## 13. Bài thực hành so sánh ba môi trường

### Điều kiện

- Có một Ubuntu lab và tài khoản thường hợp lệ.
- Có terminal Desktop nếu dùng Desktop; có console TTY do lab cung cấp nếu muốn thử nhánh đó.
- Chỉ thử SSH khi đường kết nối đã được chuẩn bị và danh tính server đã xác minh theo quy trình truy cập.
- Không cần cài GUI, bật thêm SSH hoặc thay systemd target chỉ để có đủ ba môi trường.

### Đề bài

Với mỗi môi trường áp dụng được, thực hiện:

```bash
whoami
id
hostname
pwd
tty
ps -p $$ -o pid,ppid,tty,comm,args
```

Ghi kết quả. Trong Bash, kiểm tra interactive/login shell theo phần trước. Nếu có systemd-logind, xem danh sách phiên và ghi cách nó liên hệ với terminal đang dùng.

Sau đó:

1. Thử `printf`, `sleep 30` rồi Ctrl+C và `cat` rồi EOF trên dữ liệu vô hại.
2. Mở hai terminal để so PID/TTY và trạng thái `pwd`.
3. Nếu có TTY text, đăng nhập, chuyển đi rồi quay lại để thấy chuyển màn hình không tự logout; kết thúc bằng `exit` và kiểm tra lời nhắc login.
4. Nếu có SSH, đăng nhập, xác minh hostname/user rồi `exit` để thấy trở lại môi trường máy trạm.
5. Rời các phiên được tạo thêm, giữ trạng thái máy theo cấu hình ban đầu.

### Mẫu ghi chép

| Môi trường | Hostname/user | TTY | PID shell | Interactive/login | Cách thoát và nơi trở về |
| --- | --- | --- | --- | --- | --- |
| Terminal Desktop | Tự điền | Tự điền | Tự điền | Tự điền | Tự điền |
| Console TTY | Tự điền hoặc N/A | Tự điền | Tự điền | Tự điền | Tự điền |
| SSH từ máy trạm | Tự điền hoặc N/A | Tự điền | Tự điền | Tự điền | Tự điền |

Không có một bộ PID/TTY cố định để chép theo. Hai lần mở terminal có thể cho số khác, còn cùng một kiểu đường dẫn `/dev/pts/N` có thể xuất hiện ở cả local và remote. Điều cần đạt là giải thích nguồn gốc, phạm vi và giới hạn của từng dữ kiện.

### Tiêu chí đạt

- Phân biệt được ứng dụng terminal với shell đang chạy bên trong.
- Biết prompt chỉ là hiển thị và có thể tự nhận diện máy/tài khoản bằng lệnh.
- Giải thích được vì sao nhiều terminal có shell riêng mà vẫn dùng chung filesystem.
- Không nhầm đổi TTY với đăng xuất, hoặc `exit` với shutdown.
- Hiểu thao tác Ctrl+C/Ctrl+D phụ thuộc chương trình/ngữ cảnh nhận đầu vào.
- Nếu dùng SSH, xác định được lệnh chạy local hay remote trước khi thực hiện.
- Các phiên tạo thêm được kết thúc có chủ đích, không để console còn đăng nhập mà tưởng đã logout.

## 14. Tự kiểm tra kiến thức

1. **Hai tab terminal trong desktop có nhất thiết là hai phiên logind khác nhau không?** Không; chúng có thể là các shell/PTY khác trong cùng ngữ cảnh đăng nhập desktop.
2. **`/dev/pts/0` có chứng minh đang SSH tới một máy khác không?** Không; terminal local cũng có thể dùng PTY.
3. **Prompt kết thúc bằng `#` có đủ chứng minh quyền root không?** Không; prompt tùy chỉnh được, cần xem định danh hiệu lực.
4. **Biến `$SHELL` có luôn là chương trình shell hiện chạy không?** Không; nó thường cho cấu hình/inherit, nên cần quan sát tiến trình thật.
5. **Chuyển sang TTY khác có tự ngừng phiên trước không?** Thông thường không; phải logout đúng phiên nếu muốn kết thúc.
6. **Ctrl+D luôn hủy một chương trình phải không?** Không; nó liên quan EOF theo ngữ cảnh, không phải signal hủy chung.
7. **`exit` khỏi SSH có tắt Ubuntu Server không?** Không; nó thường rời phiên remote và trả về client.
8. **Mở Bash con có tạo kernel hoặc filesystem mới không?** Không; đó là một tiến trình shell trong môi trường hiện tại.

Khi hiểu terminal là kênh tương tác, shell là chương trình diễn giải và session là ngữ cảnh truy cập cần nhận diện, người học có thể dùng dòng lệnh Ubuntu một cách rõ ràng. Thói quen kiểm tra đúng máy, đúng tài khoản và đúng lớp shell sẽ tiếp tục có giá trị khi quản lý gói, kernel, mạng và các phiên quản trị từ xa.