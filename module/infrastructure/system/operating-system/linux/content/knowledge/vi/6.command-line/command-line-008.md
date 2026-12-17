# Lịch sử lệnh, phím tắt, hoàn thành tự động và tìm lại lệnh

Khi quản trị Ubuntu, bạn thường phải chạy lại một lệnh kiểm tra, sửa một đường dẫn dài hoặc tìm câu lệnh đã dùng trong một phiên làm việc trước. Lịch sử lệnh và các khả năng chỉnh sửa của Bash giúp giảm thao tác gõ, nhưng hiệu quả nhất khi đi cùng một thói quen: **tìm lại, kiểm tra, chỉnh sửa rồi mới thực thi**.

Bài học dùng Bash tương tác với chế độ chỉnh sửa Emacs của Readline. Đây là chế độ thường gặp, nhưng ánh xạ phím có thể được người dùng, terminal hoặc công cụ trung gian thay đổi. Các phím trong bài được bấm khi Bash đang chờ nhập lệnh; một chương trình đang chạy như trình soạn thảo hay trình xem trang hướng dẫn có thể xử lý chúng theo cách khác.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt lịch sử trong phiên shell với tệp lịch sử trên đĩa.
- Xem và tìm lại một câu lệnh bằng `history`, phím mũi tên và `Ctrl+R`.
- Chỉnh sửa dòng nhập bằng các phím di chuyển, cắt và chèn lại văn bản.
- Dùng Tab để hoàn thành tên lệnh và đường dẫn, đồng thời xử lý trường hợp có nhiều lựa chọn.
- Phân biệt tìm lại để sửa với cú pháp lịch sử có thể thực thi ngay.
- Giải thích vì sao lệnh không xuất hiện trong lịch sử hoặc chưa xuất hiện ở cửa sổ terminal khác.

## 1. Shell, terminal và Readline không phải một thành phần

Terminal nhận thao tác bàn phím và hiển thị văn bản. Bash là shell phân tích, thực thi câu lệnh. Readline cung cấp nhiều thao tác chỉnh sửa dòng nhập, tìm lịch sử và hoàn thành văn bản cho Bash tương tác.

Phân biệt này giúp chẩn đoán phím không hoạt động:

- Terminal hoặc ứng dụng trung gian có thể giữ một tổ hợp phím trước khi Bash nhận được nó.
- Bash có thể đang ở chế độ `vi` thay vì `emacs`.
- Ánh xạ Readline có thể đã được tùy chỉnh.
- Bạn có thể đang nhập vào chương trình khác, không phải dấu nhắc Bash.

Có thể kiểm tra phiên hiện tại bằng:

```bash
printf 'Bash version: %s\n' "${BASH_VERSION:-khong-phai-Bash}"
printf 'Shell flags: %s\n' "$-"
set -o
```

Trong Bash, ký tự `i` trong `$-` cho biết shell đang tương tác. Kết quả `set -o` cho biết trạng thái các chế độ, trong đó có `emacs` và `vi`. Biến `$SHELL` thường mô tả shell đăng nhập được cấu hình, nên riêng giá trị đó không đủ chứng minh shell hiện đang nhận lệnh là Bash.

Nếu muốn thực hành đúng chế độ của bài trong một phiên thử nghiệm, có thể chạy `set -o emacs` trong phiên ấy. Không cần đổi shell đăng nhập hoặc sửa tệp cấu hình toàn hệ thống.

## 2. Lịch sử trong bộ nhớ và lịch sử trên đĩa

Bash duy trì danh sách lịch sử của phiên đang chạy. Khi khởi động, nó có thể nạp các mục từ tệp lịch sử; khi kết thúc bình thường, nó có thể ghi các mục trở lại tệp theo thiết lập hiện hành.

```text
Tệp lịch sử trên đĩa
        ↓ nạp khi mở shell
Danh sách lịch sử của phiên A
        ↓ ghi hoặc nối thêm khi được yêu cầu / khi thoát
Tệp lịch sử trên đĩa
        ↓ nạp hoặc nhập thêm
Danh sách lịch sử của phiên B
```

Các phiên không mặc định chia sẻ cùng một danh sách trong bộ nhớ. Việc bạn vừa chạy một lệnh ở cửa sổ A không bảo đảm cửa sổ B có thể tìm thấy ngay bằng `Ctrl+R`.

### 2.1. Các biến và tùy chọn quan trọng

| Thành phần | Vai trò |
|---|---|
| `HISTFILE` | Tệp dùng để lưu lịch sử; giá trị thông thường là `~/.bash_history` |
| `HISTSIZE` | Giới hạn số mục lệnh được giữ trong danh sách lịch sử của shell |
| `HISTFILESIZE` | Điều khiển giới hạn lưu trong tệp; mô tả chi tiết phụ thuộc phiên bản Bash, không nên coi là cùng một khái niệm với `HISTSIZE` |
| `HISTCONTROL` | Các quy tắc như bỏ lệnh bắt đầu bằng dấu cách hoặc bỏ mục lặp |
| `HISTIGNORE` | Các mẫu lọc dòng lệnh khỏi danh sách lịch sử |
| `histappend` | Tùy chọn shell chọn nối thêm thay vì ghi đè tệp khi lưu lịch sử lúc thoát |

Xem các giá trị được khai báo và tùy chọn đang dùng:

```bash
declare -p HISTFILE HISTSIZE HISTFILESIZE HISTCONTROL HISTIGNORE
shopt histappend
```

Nếu một biến chưa được khai báo, `declare -p` có thể báo điều đó. Không cần tự tạo biến chỉ để làm biến mất thông báo. Các cấu hình mặc định của Bash, cấu hình do Ubuntu cung cấp và thiết lập cá nhân có thể khác nhau; ưu tiên kiểm tra phiên thực tế. Cơ chế nạp, giữ và lưu lịch sử được mô tả trong [Bash Reference Manual, phần Bash History Facilities](https://www.gnu.org/software/bash/manual/bash.pdf#page=174).

### 2.2. Lịch sử không chứng minh lệnh thành công

Một dòng có mặt trong lịch sử không cho biết:

- Lệnh đã trả mã thoát nào.
- Đầu ra của lệnh là gì.
- Khi đó thư mục làm việc hoặc giá trị biến là gì.
- Có bao nhiêu tệp khớp một mẫu glob.
- Sau đó tài nguyên hệ thống đã thay đổi thế nào.

Chẳng hạn, lịch sử có thể giữ văn bản `head -n 5 "$tep"`, chứ không phải bản chụp mọi giá trị của `$tep` ở thời điểm chạy. Chạy lại cùng văn bản trong môi trường khác có thể tạo kết quả khác.

Dùng lịch sử như công cụ nhớ thao tác. Với sự cố hệ thống cần điều tra, hãy đối chiếu nhật ký, mã thoát, dữ liệu đầu ra và ngữ cảnh thực tế; lịch sử shell không thay thế nhật ký kiểm toán đầy đủ.

## 3. Xem lịch sử bằng `history`

```bash
history
history 20
```

Lệnh đầu hiển thị danh sách đang có trong phiên. Lệnh sau chỉ hiển thị tối đa 20 mục cuối. Ví dụ minh họa:

```text
  412  pwd
  413  head -n 5 /etc/os-release
  414  systemctl --no-pager status ssh.service
```

Các số là chỉ mục lịch sử trong phiên; không phải PID, mã thoát hoặc số thứ tự cố định dùng được trên mọi máy. Chỉ mục có thể khác ở shell khác và thay đổi khi danh sách được chỉnh sửa.

Lọc các dòng có một đoạn văn bản:

```bash
history | grep -F -- 'os-release'
```

`grep -F` tìm chuỗi cố định, phù hợp khi bạn chỉ nhớ một phần đường dẫn hay tên lệnh và không cần biểu thức chính quy. Dòng tìm kiếm vừa nhập cũng có thể xuất hiện trong kết quả vì bản thân nó chứa `os-release` và có thể đã được thêm vào lịch sử. Điều đó không có nghĩa lệnh mục tiêu đã được chạy thêm lần nữa.

Cách lọc này chỉ hiển thị văn bản. Nó không thực thi các dòng tìm được. Khi cần dùng lại một mục, hãy đưa lệnh về dòng nhập bằng phương pháp tương tác rồi kiểm tra trước.

Trên hệ thống có lịch sử chứa đường dẫn hoặc dữ liệu riêng, cũng cần cân nhắc trước khi sao chép nguyên kết quả `history` vào vé hỗ trợ hay cuộc trò chuyện. Chỉ trích phần cần cho vấn đề đang xử lý.

## 4. Dùng phím mũi tên và tìm ngược bằng `Ctrl+R`

### 4.1. Mũi tên lên và xuống

Ở dấu nhắc Bash thông thường:

- Mũi tên lên đưa mục lịch sử trước đó lên dòng nhập.
- Mũi tên xuống đi về phía các mục mới hơn.
- Lệnh được đưa lên dòng nhập chưa chạy cho đến khi bạn chấp nhận dòng, thường bằng Enter.

Cách này phù hợp với vài lệnh gần nhất. Nếu lệnh cần tìm cách xa hàng trăm mục, tìm theo chuỗi thường nhanh hơn bấm mũi tên nhiều lần.

### 4.2. Tìm tăng dần bằng `Ctrl+R`

Quy trình thông thường trong chế độ Emacs:

1. Nhấn `Ctrl+R`.
2. Gõ một phần đủ đặc trưng của lệnh, chẳng hạn `os-release`.
3. Quan sát mục khớp được hiển thị.
4. Nhấn tiếp `Ctrl+R` để tìm mục khớp cũ hơn.
5. Nhấn một phím di chuyển như `Ctrl+E` để thoát tìm kiếm và đưa mục đang chọn về chế độ chỉnh sửa.
6. Đọc lại toàn bộ dòng; chỉnh sửa nếu cần rồi mới nhấn Enter.

Màn hình có thể có dạng:

```text
(reverse-i-search)`os-release': head -n 5 /etc/os-release
```

Dòng này biểu thị một kết quả tìm kiếm, không phải đầu ra của lệnh `head`.

| Phím trong lúc tìm | Hành vi thường gặp với ánh xạ mặc định |
|---|---|
| `Ctrl+R` | Tìm ngược thêm một mục khớp |
| `Ctrl+G` | Hủy tìm và khôi phục dòng nhập trước khi tìm |
| `Ctrl+E` hoặc một phím di chuyển | Kết thúc tìm, giữ mục đang chọn để sửa |
| Enter | Chấp nhận dòng và thực thi lệnh vừa tìm |

Vì Enter có thể thực thi ngay kết quả tìm, bước dùng `Ctrl+E` rất hữu ích khi lệnh chứa đường dẫn, chuyển hướng, thao tác ghi dữ liệu hoặc tên máy đích cần xem lại. Hành vi tìm tăng dần và kết thúc tìm được mô tả trong [Bash 5.2, phần Readline Interaction](https://durak.org/sean/pubs/software/bash-5.2/bashref_41.html).

Nếu tìm thất bại, hãy giảm độ dài chuỗi tìm hoặc dùng một thành phần khác. Bạn có thể nhớ mô tả công việc nhưng dòng lệnh thực tế lại chỉ chứa tên tiện ích và đường dẫn.

### 4.3. Tìm xuôi và tình huống terminal có vẻ đứng yên

Readline có ánh xạ tìm xuôi bằng `Ctrl+S`, nhưng trên terminal bật điều khiển luồng phần mềm, tổ hợp này có thể tạm dừng đầu ra. Khi đó `Ctrl+Q` thường tiếp tục đầu ra.

Không coi một màn hình tạm ngừng cập nhật sau `Ctrl+S` là bằng chứng máy chủ đã treo. Người mới có thể dùng `Ctrl+R` cho nhu cầu tìm lại cơ bản mà chưa cần đổi cấu hình điều khiển luồng của terminal.

## 5. Các phím chỉnh sửa dòng nhập nên nhớ trước

Ký hiệu `Ctrl+A` nghĩa là giữ Ctrl và nhấn A. Ký hiệu `Alt+B` nghĩa là giữ Alt và nhấn B; với nhiều terminal, có thể nhấn Esc rồi B nếu Alt không được chuyển tới shell. Việc này còn phụ thuộc cấu hình terminal và công cụ trung gian.

### 5.1. Di chuyển và chỉnh sửa

| Phím | Tác dụng thường gặp trong chế độ Emacs |
|---|---|
| `Ctrl+A` | Về đầu dòng nhập |
| `Ctrl+E` | Đến cuối dòng nhập |
| `Ctrl+B`, `Ctrl+F` | Lùi hoặc tiến một ký tự |
| `Alt+B`, `Alt+F` | Lùi hoặc tiến theo từ của Readline |
| Backspace | Xóa ký tự trước con trỏ |
| `Ctrl+W` | Cắt phần từ ngay trước con trỏ, dùng khoảng trắng làm ranh giới |
| `Ctrl+U` | Cắt từ con trỏ về đầu dòng |
| `Ctrl+K` | Cắt từ con trỏ đến cuối dòng |
| `Ctrl+Y` | Chèn lại phần văn bản đã cắt gần nhất từ bộ nhớ cắt của Readline |
| `Ctrl+_` | Hoàn tác một bước chỉnh sửa dòng nhập, với ánh xạ mặc định |

`Ctrl+U` không luôn xóa toàn bộ dòng: nếu con trỏ đang ở giữa, phần phía sau con trỏ vẫn còn. `Ctrl+K` cũng phụ thuộc vị trí con trỏ. Muốn cắt cả một dòng đơn, có thể về cuối bằng `Ctrl+E` rồi dùng `Ctrl+U`.

“Cắt” và “chèn lại” ở đây liên quan đến bộ nhớ của Readline, không phải cùng một cơ chế với clipboard đồ họa của máy tính. `Ctrl+Y` không bảo đảm sẽ dán nội dung bạn vừa sao chép từ trình duyệt. Các lệnh di chuyển, cắt và chèn lại được liệt kê trong [tài liệu Bash về Readline](https://manpages.debian.org/trixie/bash/bash.1.en.html).

### 5.2. Hủy dòng nhập, làm sạch màn hình và EOF

| Phím | Điều cần hiểu đúng |
|---|---|
| `Ctrl+C` | Ở dấu nhắc thông thường, hủy dòng đang nhập và hiện dấu nhắc mới; khi có tiến trình tiền cảnh, thường gửi tín hiệu ngắt cho tiến trình ấy |
| `Ctrl+L` | Làm sạch hoặc vẽ lại vùng hiển thị của terminal; không xóa lịch sử lệnh |
| `Ctrl+D` | Khi có văn bản, thường xóa ký tự tại con trỏ; ở dòng rỗng có thể phát EOF và làm shell thoát, tùy thiết lập |

Không dùng `Ctrl+D` như một phím “hủy” chung. Trong phiên SSH, thoát shell có thể đồng nghĩa kết thúc phiên kết nối. Khi một chương trình đang chạy, hãy xem phím đó mang ý nghĩa gì đối với chương trình thay vì áp dụng máy móc hành vi ở dấu nhắc Bash.

### 5.3. Xem ánh xạ phím thật của phiên

```bash
bind -P
```

Lệnh này liệt kê các hàm Readline và ánh xạ đang có. Có thể lọc một nhóm nhỏ:

```bash
bind -P | grep -E 'reverse-search-history|beginning-of-line|end-of-line|yank-last-arg'
```

`bind` dùng để xem hoặc cấu hình Readline trong Bash tương tác; nó không phải công cụ chung cho mọi shell. Nếu các phím trong bài không khớp hành vi thực tế, kiểm tra ánh xạ và chế độ trước khi sửa tệp cấu hình.

## 6. Hoàn thành tự động bằng Tab

Tab hoàn thành phần văn bản ở vị trí con trỏ. Trong Bash, nó có thể hoàn thành tên lệnh, tên tệp, thư mục hoặc dữ liệu chuyên biệt nếu có cơ chế completion phù hợp.

### 6.1. Hoàn thành một đường dẫn

Giả sử thư mục hiện tại chỉ có một tên bắt đầu bằng `cauhinh-d` là `cauhinh-demo.conf`. Khi gõ:

```text
cat cauhinh-d
```

rồi nhấn Tab, Bash thường hoàn thành tên còn lại. Nếu có nhiều tên chung một tiền tố, nó có thể chỉ thêm phần chung. Nhấn Tab thêm lần nữa thường cho phép xem các lựa chọn, tùy thiết lập Readline.

Quy trình thực tế:

1. Gõ một tiền tố đủ ngắn để bắt đầu.
2. Nhấn Tab để hoàn thành hoặc xác định phần chung.
3. Nếu còn mơ hồ, xem các ứng viên rồi gõ thêm một vài ký tự.
4. Kiểm tra tên cuối cùng trước khi Enter.

Với tên có khoảng trắng, cơ chế completion thường thêm cách bảo vệ phù hợp như dấu gạch chéo ngược. Đừng xóa ký tự bảo vệ chỉ vì nó làm đường dẫn trông khác tên trong trình quản lý tệp.

### 6.2. Hoàn thành lệnh và hoàn thành theo ngữ cảnh

Ở vị trí tên lệnh, Tab có thể tìm các lệnh phù hợp. Trong vị trí đối số, nó có thể tìm đường dẫn hoặc dùng hàm completion dành cho chương trình.

Ví dụ, một môi trường đã nạp completion tương ứng có thể gợi ý lệnh con cho `systemctl`, tùy chọn cho một tiện ích hoặc tên gói cho công cụ quản lý gói. Kết quả phụ thuộc các thành phần đã cài và đã nạp vào shell. Việc đường dẫn hoàn thành được không có nghĩa mọi tùy chọn chương trình cũng sẽ được gợi ý.

Bash có công cụ xem và cấu hình programmable completion, nhưng `complete -p` ở một thời điểm không nhất thiết liệt kê toàn bộ khả năng của hệ thống dùng cơ chế nạp lười. Đừng kết luận gói bị thiếu chỉ từ một lần xem danh sách trống. Cách Bash lựa chọn cơ chế hoàn thành được mô tả trong [Commands For Completion](https://www.gnu.org/software/bash/manual/html_node/Commands-For-Completion.html).

Tab thường không chấp nhận và chạy toàn bộ dòng lệnh, nhưng hàm completion có thể thực hiện công việc để thu thập gợi ý. Quan trọng hơn, một gợi ý chỉ giúp hoàn thiện văn bản; nó không xác nhận lệnh an toàn, không xác nhận bạn có quyền truy cập, cũng không bảo đảm tài nguyên sẽ còn tồn tại khi lệnh chạy.

### 6.3. Không phải mọi Bash đều có gợi ý mờ

Một số môi trường hiển thị phần lệnh dự đoán bằng chữ mờ hoặc có danh sách tìm kiếm trực quan. Đó có thể là chức năng được bổ sung bởi shell khác, plugin hoặc công cụ tùy biến. Bash cơ bản không cần có chúng để dùng `history`, `Ctrl+R` và Tab.

Nếu một máy chủ Ubuntu tối giản có ít gợi ý hơn máy trạm cá nhân, hãy bắt đầu với những thao tác cơ bản đã có. Không cần cài thêm phần mềm chỉ để hoàn thành bài học này.

## 7. Tìm lại và history expansion là hai cách sử dụng khác nhau

Bash tương tác thường hỗ trợ history expansion, dùng dấu `!` để tham chiếu các mục cũ. Các ví dụ sau là **cú pháp cần nhận biết**, không phải khối lệnh để chạy hàng loạt:

| Cú pháp | Ý nghĩa thông thường khi history expansion được bật |
|---|---|
| `!!` | Tham chiếu toàn bộ lệnh trước |
| `!N` | Tham chiếu mục có chỉ số N trong lịch sử hiện tại |
| `!prefix` | Tham chiếu mục gần đây nhất bắt đầu bằng tiền tố đó |
| `!$` | Tham chiếu từ cuối của lệnh trước |

Nhập `!!` rồi Enter có thể chạy lại lệnh trước ngay. Nó khác với dùng mũi tên lên để đặt văn bản vào dòng nhập và đọc lại trước. Nếu giữa hai thời điểm bạn đã chạy thêm một lệnh, đối tượng mà `!!` tham chiếu cũng thay đổi.

Có thể xem một tham chiếu sẽ khai triển thành gì mà không thực thi nội dung tìm được:

```bash
history -p '!!'
```

Dấu nháy đơn giữ `!!` khỏi bị shell khai triển trước khi `history -p` nhận được nó. Builtin này in kết quả khai triển, không chạy kết quả ấy. Tuy nhiên, nó có thể in cả dữ liệu riêng nếu mục lịch sử chứa dữ liệu đó.

Bash còn có tùy chọn `histverify` để đưa kết quả history expansion trở lại bộ đệm nhập thay vì chạy ngay, khi dùng Readline. Đây là khả năng tùy chọn; đừng giả định nó luôn bật. Người mới có thể dùng `Ctrl+R` rồi một phím di chuyển để thực hiện quy trình kiểm tra rõ ràng hơn. Các thao tác của builtin `history`, bao gồm `-p`, được mô tả trong [trang hướng dẫn Bash](https://man.archlinux.org/man/bash.1.en).

Dấu `!` trong chuỗi cũng có thể gây bất ngờ khi history expansion đang bật. Để truyền chuỗi nguyên văn có dấu này trong ví dụ đơn giản, dùng dấu nháy đơn phù hợp:

```bash
printf '%s\n' 'Thong bao!'
```

Không đưa `!!` vào sau `sudo` chỉ theo thói quen. Trước khi thay đổi đặc quyền, phải đọc lại chính xác lệnh, đối tượng và tác động của nó; khả năng chạy lại nhanh không thay thế kiểm tra đó.

## 8. Nhiều terminal và những lệnh không thấy trong lịch sử

### 8.1. Nối thêm và nhập các mục mới

Hai thao tác thường dùng với tệp lịch sử chung:

```bash
history -a
history -n
```

- `history -a` nối các dòng mới của phiên hiện tại chưa được nối trước đó vào tệp lịch sử.
- `history -n` đọc thêm các dòng mới từ tệp lịch sử mà phiên hiện tại chưa đọc.

Nếu cần đưa một lệnh vừa chạy từ phiên A sang phiên B, có thể dùng `history -a` ở A rồi `history -n` ở B. Các phiên phải dùng cùng tệp phù hợp và có quyền đọc, ghi tương ứng.

Đây không phải cơ chế đồng bộ hoàn hảo theo thời gian thực hay cơ chế ghép thứ tự của mọi lệnh trên mọi terminal. Dùng `histappend` giảm tình huống phiên thoát sau ghi đè nội dung tệp, nhưng không làm danh sách trong bộ nhớ của tất cả shell tự cập nhật tức thì.

Không thay toàn bộ `PROMPT_COMMAND` chỉ để tự động đồng bộ lịch sử nếu chưa hiểu thiết lập sẵn có: biến này có thể đang phục vụ các công việc khác. Trong bài nhập môn, đồng bộ thủ công đủ để quan sát và hiểu cơ chế.

### 8.2. Chẩn đoán theo nguyên nhân

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Mục mới có trong cửa sổ A nhưng chưa thấy ở B | Đã ghi ra tệp và nhập vào B chưa; hai shell có cùng `HISTFILE` không |
| Lệnh bắt đầu bằng dấu cách không được lưu | `HISTCONTROL` có `ignorespace` hoặc `ignoreboth` không |
| Hai lệnh giống nhau chỉ có một mục | Có quy tắc bỏ trùng như `ignoredups` không |
| Lệnh quá cũ biến mất | Giới hạn lịch sử, quy tắc lọc hoặc thao tác chỉnh sửa trước đó |
| Thoát rồi mở lại không thấy lịch sử mới | `HISTFILE`, khả năng ghi tệp, thiết lập lưu, cách phiên kết thúc |
| `Ctrl+R` không tìm ra từ nhớ được | Từ đó có thật trong văn bản câu lệnh không; bạn có đang ở đúng shell và đúng tài khoản không |

Không sửa quyền tệp bằng một lệnh rộng hoặc dùng `sudo` để khắc phục mọi trường hợp. Bắt đầu bằng kiểm tra tài khoản, biến cấu hình và thông báo lỗi cụ thể.

## 9. Dữ liệu nhạy cảm và giới hạn của việc lọc lịch sử

Tránh nhập mật khẩu, token hoặc khóa bí mật trực tiếp trong một đối số nếu chương trình có cách nhận phù hợp hơn, chẳng hạn dấu nhắc mật khẩu hoặc cơ chế đọc bí mật mà chương trình hỗ trợ. Lịch sử chỉ là một nơi dữ liệu dòng lệnh có thể xuất hiện; đối số còn có thể được quan sát qua tiến trình, công cụ ghi phiên hoặc nhật ký khác.

`HISTCONTROL=ignorespace` có thể bỏ qua một số dòng bắt đầu bằng dấu cách, nhưng đây là quy tắc tiện ích phụ thuộc cấu hình, không phải cơ chế bảo vệ bí mật. `HISTIGNORE` cũng không bảo đảm loại bỏ mọi biến thể của một lệnh chứa dữ liệu nhạy cảm. Không dùng các cơ chế này làm lý do để đặt bí mật vào dòng lệnh.

Nếu một mục cần được loại khỏi lịch sử cục bộ, Bash có thao tác `history -d` cho mục được chỉ định. Việc xóa khỏi danh sách của một phiên không đồng nghĩa đã xóa khỏi tệp, các phiên khác hay bản sao lưu. `history -w` còn có tác động ghi lại tệp lịch sử, nên cần hiểu phạm vi trước khi dùng trong môi trường có nhiều phiên. Bài thực hành không yêu cầu xóa lịch sử thật của bạn.

Nếu một thông tin xác thực thực sự đã bị lộ, xử lý thông tin xác thực đó theo quy trình đang áp dụng; chỉ xóa một dòng lịch sử không làm giá trị đã lộ trở nên an toàn trở lại.

## 10. Thực hành trong một phiên Bash riêng

### 10.1. Mở môi trường thử nghiệm

Từ terminal Linux, mở một Bash con không nạp các tệp khởi tạo thông thường và không lưu lịch sử thử nghiệm vào tệp lịch sử cá nhân:

```bash
env HISTFILE=/dev/null bash --noprofile --norc -i
```

Trong Bash con vừa mở, thiết lập:

```bash
set -o emacs
set -o history
HISTCONTROL=
HISTIGNORE=
HISTSIZE=200
PS1='lab-history$ '
```

Các thay đổi này nằm trong Bash con. Dòng mở Bash con có thể vẫn được lưu trong lịch sử của shell cha. `HISTFILE=/dev/null` chỉ hướng lịch sử của phiên thực hành tới thiết bị bỏ dữ liệu; nó không bảo đảm bí mật và không ngăn các cơ chế ghi phiên khác.

### 10.2. Tạo ba mục dễ tìm

Nhập từng dòng riêng và nhấn Enter sau mỗi dòng:

```bash
printf '%s\n' 'LINUX-HISTORY-DEMO alpha'
printf '%s\n' 'LINUX-HISTORY-DEMO beta'
pwd
```

Sau đó thực hiện các yêu cầu dưới đây theo thứ tự.

**A. Gọi lại mục gần nhất mà chưa chạy**

Nhấn mũi tên lên một lần. Dòng nhập phải trở thành `pwd`. Nhấn `Ctrl+C` để bỏ dòng đang nhập. Không nhấn Enter ở bước này.

**B. Tìm theo nội dung và chọn mục cũ hơn**

Nhấn `Ctrl+R`, gõ `LINUX-HISTORY-DEMO`. Quan sát kết quả gần nhất; nhấn thêm `Ctrl+R` để tìm mục có `alpha`. Dùng `Ctrl+E` để đưa mục đó về dòng chỉnh sửa. Đọc lại dòng rồi nhấn Enter.

**C. Cắt và chèn lại mà chưa thực thi**

Gõ dòng sau nhưng chưa nhấn Enter:

```text
printf '%s\n' 'dong thu nghiem'
```

Nhấn `Ctrl+A` để về đầu, `Ctrl+E` để tới cuối, `Ctrl+U` để cắt từ cuối về đầu rồi `Ctrl+Y` để chèn lại. Xác nhận văn bản được phục hồi. Cuối cùng dùng `Ctrl+C` để bỏ dòng nhập.

**D. Xem lịch sử vừa tạo**

```bash
history 15
history | grep -F -- 'LINUX-HISTORY-DEMO'
```

Giải thích vì sao số chỉ mục không cần giống ví dụ của người khác, và vì sao dòng `grep` có thể xuất hiện trong chính kết quả lọc.

### 10.3. Thực hành Tab với hai tệp có tiền tố chung

Vẫn trong Bash con, tạo dữ liệu riêng:

```bash
if thu_muc_lab=$(mktemp -d); then
    printf '%s\n' 'role=app' > "$thu_muc_lab/cauhinh-app.conf"
    printf '%s\n' 'role=db' > "$thu_muc_lab/cauhinh-db.conf"
    cd -- "$thu_muc_lab"
else
    printf '%s\n' 'Khong tao duoc thu muc thuc hanh' >&2
fi
```

Chỉ tiếp tục nếu tạo tệp và đổi thư mục thành công. Gõ `cat cau` nhưng chưa Enter, rồi nhấn Tab. Nếu còn mơ hồ, nhấn Tab lần nữa để xem hai tên. Thêm chữ `a` sau phần chung `cauhinh-`, nhấn Tab để hoàn thành `cauhinh-app.conf`, đọc lại rồi Enter.

Kết quả đọc tệp ứng dụng phải là:

```text
role=app
```

Nếu cấu hình completion của bạn hoàn thành hoặc liệt kê ở thời điểm khác, hãy tập trung vào kết quả cuối: chọn đúng một tên tệp, không phải ghi nhớ một số lần bấm Tab cố định.

### 10.4. Tự đối chiếu và kết thúc

Bạn hoàn thành phần thực hành khi có thể giải thích:

- Mũi tên lên và kết quả tìm kiếm đặt văn bản vào dòng nhập; thao tác chấp nhận dòng mới làm lệnh chạy.
- Sau khi tìm `alpha` và Enter, dòng `LINUX-HISTORY-DEMO alpha` được in thêm một lần.
- `Ctrl+U` và `Ctrl+Y` thao tác trên bộ đệm dòng nhập, không tạo đầu ra của chương trình và không sửa tệp.
- Tab giúp chọn đúng một trong hai tên có phần đầu giống nhau; nó không tự xác nhận nội dung của tệp.
- Kết quả `history` có thể chứa các lệnh kiểm tra lịch sử vừa nhập.

Có thể dọn đúng hai tệp đã tạo bằng các lệnh sau, khi biến vẫn trỏ tới thư mục thực hành:

```bash
cd -- /tmp
rm -- "$thu_muc_lab/cauhinh-app.conf" "$thu_muc_lab/cauhinh-db.conf"
rmdir -- "$thu_muc_lab"
```

Các lệnh không xóa đệ quy; nếu có dữ liệu khác trong thư mục, `rmdir` sẽ không loại bỏ thư mục đó. Sau khi dọn, gõ:

```bash
exit
```

Lệnh này thoát Bash con và trở lại shell cha. Phiên thực hành không ghi các mục thử nghiệm vào tệp lịch sử cá nhân vì `HISTFILE` của nó trỏ tới `/dev/null`.

## 11. Kết hợp các thao tác trong công việc hằng ngày

Khi cần chạy lại một lệnh kiểm tra Ubuntu, bắt đầu bằng một từ khóa đủ đặc trưng trong `Ctrl+R`. Đưa kết quả về chế độ chỉnh sửa, dùng `Ctrl+A`, `Ctrl+E` hoặc di chuyển theo từ để đến phần cần sửa. Với đường dẫn mới, dùng Tab để giảm lỗi gõ. Trước Enter, kiểm tra lại tên máy, thư mục hiện tại, toán hạng, chuyển hướng và mức đặc quyền của lệnh.

Khi cần giữ một quy trình để người khác lặp lại hoặc để chạy định kỳ, hãy chuyển các bước đã kiểm chứng thành tài liệu hoặc script có dữ liệu đầu vào và cách xử lý lỗi rõ ràng. Lịch sử giúp tìm lại thao tác; một quy trình có thể lặp lại còn cần thể hiện đầy đủ điều kiện và kết quả mong đợi.
