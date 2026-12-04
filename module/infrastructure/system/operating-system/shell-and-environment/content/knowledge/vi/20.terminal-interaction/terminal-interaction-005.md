# Chỉnh sửa dòng lệnh và lịch sử lệnh

Bạn đang nhập một lệnh Bash dài gồm nhiều đường dẫn, dấu nháy và tùy chọn. Tới cuối dòng mới nhận ra một ký tự sai ở đầu lệnh. Cách thủ công là nhấn Backspace rất nhiều lần rồi gõ lại. Cách hiệu quả hơn là dùng **chỉnh sửa dòng lệnh** (*command-line editing*) để đưa con trỏ đến đúng vị trí, sửa một phần văn bản, xem lại lệnh trước đó hoặc tìm trong lịch sử — **trước khi nhấn Enter để thực thi**.

Một ví dụ thường gặp: hôm qua bạn đã chạy một lệnh lọc log đúng cú pháp. Hôm nay muốn đổi mẫu tìm kiếm nhưng giữ đường dẫn và các tùy chọn. Bash có thể cho tìm lại lệnh bằng **Ctrl+R**, sau đó sửa trực tiếp. Tuy nhiên, lịch sử cũng có mặt trái: một cú nhấn Enter quá sớm có thể chạy lại lệnh xóa file, triển khai dịch vụ hoặc chuyển tiền; câu lệnh chứa token/secret có thể được lưu trên đĩa.

Trong chương **Tương tác terminal** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này hướng dẫn các cơ chế chỉnh sửa dòng lệnh, tìm kiếm và quản lý lịch sử trong Bash, đồng thời phân biệt với **PSReadLine** của PowerShell và lịch sử trong **CMD**. Chủ đề nối với mục tiêu làm chủ shell, quoting, đường dẫn, biến môi trường, pipeline, mã thoát, viết script và kiểm soát tiến trình để tự động hóa công việc **an toàn, dễ kiểm tra**.

> **Phạm vi:** Phần lớn phím tắt dưới đây áp dụng cho **Bash đang chạy tương tác với GNU Readline ở chế độ Emacs mặc định**, trong terminal hỗ trợ. Việc nhấn phím có thể khác khi dùng chế độ Vi, Zsh, Fish, PowerShell, CMD, terminal tích hợp IDE, SSH/PTY hoặc phần mềm dùng giao diện toàn màn hình. **Không mặc định phím tắt của Bash là phím tắt phổ quát của hệ điều hành.**

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **terminal**, **shell**, **bộ chỉnh sửa dòng nhập** và **lịch sử lệnh**.
- Sử dụng phím tắt Readline để di chuyển con trỏ, xóa/khôi phục văn bản và tìm lại lệnh mà không cần nhập lại.
- Giải thích cách **Emacs editing mode** khác **Vi editing mode** trong Bash; xem và thay đổi chế độ khi phù hợp.
- Dùng `history`, `Ctrl+R`, `fc` và history expansion có nhận thức về rủi ro chạy lại lệnh.
- Hiểu `HISTFILE`, `HISTSIZE`, `HISTFILESIZE`, `HISTCONTROL`, `HISTIGNORE`, `histappend` và giới hạn đồng bộ giữa nhiều phiên.
- Phân biệt **lịch sử phiên Bash** với **lịch sử được lưu trên đĩa**, cùng các nguy cơ làm lộ bí mật trong arguments.
- Chọn đúng công cụ trên PowerShell: **PSReadLine**, `Get-History`, `Invoke-History` và lịch sử lưu riêng.
- Nhận diện chức năng chỉnh sửa/lịch sử của CMD (`doskey /history`, phím điều hướng), và vì sao không thể áp dụng toàn bộ quy tắc Bash.
- Kiểm tra một dòng lệnh phức tạp **trước khi thực thi**, nhất là khi có `sudo`, `rm`, `--force`, đường dẫn tuyệt đối hoặc redirection ghi đè.

## 2. Ai thực sự xử lý phím bạn nhấn?

Một phiên command line tương tác gồm nhiều thành phần:

```text
 Bàn phím
    |
    v
 Terminal / terminal emulator
 (Windows Terminal, xterm, terminal IDE...)
    |
    | gửi ký tự và chuỗi điều khiển qua console / PTY
    v
 Shell tương tác
 (Bash, Zsh, Fish, PowerShell, CMD...)
    |
    +--> Line editor: sửa câu lệnh CHƯA chạy
    |       - con trỏ, xóa, dán, gợi ý, tìm lịch sử
    |
    +--> Parser / expander của shell
    |       - quotes, biến, wildcard, history expansion...
    |
    +--> Command execution
            - chạy lệnh / pipeline và trả mã thoát
```

**Terminal** là nơi hiển thị và chuyển sự kiện nhập/xuất. **Shell** diễn giải cú pháp và quyết định chạy lệnh nào. **Line editor** hoạt động ở bước nhập **trước thực thi**; khi một chương trình như Vim, `less` hay giao diện terminal tương tác khác đang chiếm terminal, **chương trình đó có thể tự xử lý phím**, không phải Readline của Bash.

### 2.1. Phím tắt không phải cú pháp Bash

| Tình huống | Ai xử lý chủ yếu? | Ví dụ |
| --- | --- | --- |
| Đang ở dấu nhắc Bash và sửa dòng chưa chạy | GNU Readline / cấu hình Bash | Ctrl+A, Ctrl+E, Ctrl+R |
| Đã nhấn Enter và Bash phân tích lệnh | Bash parser và expansion | `"$@"`, `$(...)`, `!` lịch sử |
| Đang ở `vim` hoặc `less` | Ứng dụng tương tác đó | Phím có thể mang ý nghĩa khác |
| Đang ở PowerShell có PSReadLine | PSReadLine và PowerShell host | Key binding theo EditMode |
| Đang ở CMD trên Windows | Console input / command processor | Up/Down, F7, DOSKEY |
| Script nhận dữ liệu từ pipe, không có terminal | Chương trình đang đọc stdin | Thường **không có** chỉnh sửa dòng tương tác |

Không nên nhầm **dữ liệu stdin** với **những phím bạn đã bấm**. Sau khi nhấn Enter, shell xử lý dòng đã được line editor chấp nhận; phím chỉnh sửa thường không được truyền như tham số cho lệnh.

### 2.2. Cách xác nhận bạn đang dùng shell nào

Trong một Bash session:

```bash
printf 'BASH_VERSION=%s\n' "${BASH_VERSION-}"
printf 'SHELL=%s\n' "${SHELL-}"
```

`BASH_VERSION` là biến đặc trưng khi đang thực thi Bash. `$SHELL` thường là giá trị cấu hình shell đăng nhập hoặc môi trường truyền vào, **không bảo đảm nói đúng interpreter hiện tại**. Trong PowerShell, dùng `$PSVersionTable` thay vì chạy cú pháp Bash.

**Không tự suy từ giao diện tab:** một tab Windows Terminal có thể chạy PowerShell, CMD, WSL Bash hoặc môi trường SSH đến máy khác.

## 3. Phím di chuyển con trỏ trong Bash Readline (Emacs mode)

Trong Bash tương tác, chế độ chỉnh sửa kiểu Emacs rất phổ biến. Các phím dưới đây hoạt động trên **dòng đang nhập**, không trực tiếp sửa tệp trên đĩa.

| Phím | Thao tác thường dùng | Khi nào hữu ích? |
| --- | --- | --- |
| **Ctrl+A** | Đến **đầu dòng** | Thêm tiền tố, sửa tên chương trình |
| **Ctrl+E** | Đến **cuối dòng** | Quay lại nhập tiếp |
| **Ctrl+B** | Lùi **một ký tự** | Sửa gần vị trí hiện tại |
| **Ctrl+F** | Tiến **một ký tự** | Duyệt qua dấu nháy/tùy chọn |
| **Alt+B** / Meta+B | Lùi **một từ** | Di chuyển qua nhiều arguments |
| **Alt+F** / Meta+F | Tiến **một từ** | Nhảy tới đối số tiếp theo |
| **Home/End** | Thường về đầu/cuối dòng | Còn tùy terminal/key bindings |
| **Left/Right** | Di chuyển ký tự | Thông thường được terminal hỗ trợ |

`Alt` thường đóng vai trò **Meta**, nhưng trong một số terminal tổ hợp Meta được gửi bằng **Esc rồi phím tương ứng**. Nếu `Alt+B` kích hoạt menu của ứng dụng thay vì lùi một từ, hãy kiểm tra mapping của terminal hoặc thử `Esc`, sau đó `b` (không nhất thiết bấm đồng thời).

### 3.1. Ví dụ sửa tiền tố nhanh

Giả sử dòng chưa thực thi:

```bash
grep -F 'ERROR' ./logs/app.log
```

Bạn cần thêm `LC_ALL=C` trước lệnh để thay đổi quy tắc locale của lần gọi tìm kiếm đó. Thay vì dùng Home/Left nhiều lần:

1. Nhấn **Ctrl+A** để đến đầu dòng.
2. Nhập `LC_ALL=C ` (có khoảng trắng cuối).
3. Nhấn **Ctrl+E** để về cuối dòng hoặc tiếp tục sửa.
4. **Đọc lại toàn bộ dòng** trước khi nhấn Enter.

Dòng sau chỉnh sửa:

```bash
LC_ALL=C grep -F 'ERROR' ./logs/app.log
```

`LC_ALL=C` ở đầu lời gọi lệnh chỉ thay locale cho câu lệnh trong ngữ cảnh shell phù hợp, không đồng nghĩa bạn đã cấu hình vĩnh viễn locale cho mọi phiên.

### 3.2. Phím “từ” phụ thuộc cách Readline chia từ

Readline có các quy tắc nhận diện từ/ký tự phân tách; `Alt+B` không nhất thiết nhảy đúng một **đối số shell** hay một **đường dẫn**. Dòng:

```bash
printf '%s\n' '/tmp/project dir/data.txt'
```

chứa một đối số đường dẫn có dấu cách nằm trong dấu nháy, nhưng phím “lùi một từ” có thể dừng ở vị trí khác với ranh giới argument. Đừng dùng số lần nhấn phím như một phép phân tích quoting chính xác.

## 4. Xóa, cắt và dán lại phần của dòng lệnh

GNU Readline có khái niệm **kill ring**: đoạn văn bản bị “kill” được lưu để có thể **yank** (dán lại) trong phạm vi chỉnh sửa của line editor.

| Phím | Chức năng thường thấy trong Emacs mode |
| --- | --- |
| **Ctrl+K** | Xóa/cắt từ con trỏ đến cuối dòng |
| **Ctrl+U** | Xóa/cắt từ con trỏ về đầu dòng |
| **Ctrl+W** | Xóa/cắt một “từ” về phía trước con trỏ (thường theo whitespace) |
| **Alt+Backspace** | Xóa/cắt từ trước con trỏ theo định nghĩa từ của Readline |
| **Ctrl+Y** | Dán lại nội dung vừa kill từ kill ring |
| **Alt+Y** | Sau một yank phù hợp, thay nội dung vừa dán bằng mục kill ring khác |
| **Ctrl+T** | Hoán đổi ký tự gần con trỏ (transpose chars) |
| **Ctrl+_** | Hoàn tác một thao tác chỉnh sửa, theo binding Readline thông dụng |

**Chú ý:** các phím `Ctrl+U`, `Ctrl+W`, `Alt+Backspace` có thể khác giữa môi trường Emacs/Vi/PowerShell. Bảng là mặc định thường gặp của Readline, không phải cam kết trong mọi terminal.

### 4.1. Dùng Ctrl+K rồi Ctrl+Y để tái sử dụng đuôi lệnh

Giả sử bạn đang nhập:

```bash
grep -F 'WARN' ./logs/app.log | sort | uniq -c
```

Bạn muốn thử một đoạn lệnh khác nhưng giữ phần `| sort | uniq -c`:

1. Di chuyển con trỏ tới vị trí trước dấu `|` đầu tiên.
2. Nhấn **Ctrl+K** để “kill” phần đuôi.
3. Sửa tiền tố cần thiết.
4. Nhấn **Ctrl+Y** để dán lại phần đuôi.
5. Xác nhận vị trí khoảng trắng, dấu nháy và dấu pipe trước khi thực thi.

Một kill/yank diễn ra trong **bộ nhớ của line editor**, không phải copy/paste của hệ điều hành và không tự tạo tệp. Khi bạn chuyển sang ứng dụng khác, clipboard hệ điều hành và kill ring **không nhất thiết chia sẻ nội dung**.

### 4.2. Nếu bấm nhầm thao tác xóa

Nếu chỉ vừa kill nhầm phần văn bản, thử **Ctrl+Y** để khôi phục; nếu vừa sửa nhầm, thử **Ctrl+_** nếu keymap hiện tại hỗ trợ undo. Đừng nhấn Enter khi chưa xem lại nội dung vừa được sửa — nhất là với lệnh có redirection `>` hoặc thao tác xóa.

## 5. Hủy dòng nhập và làm sạch hiển thị

| Phím | Tác dụng thường gặp tại Bash prompt |
| --- | --- |
| **Ctrl+C** | Hủy dòng nhập hiện tại; nếu đang chạy foreground job, terminal thường gửi SIGINT |
| **Ctrl+L** | Yêu cầu Readline xóa/làm mới vùng hiển thị terminal |
| **Ctrl+D** | Khi dòng rỗng: thường báo EOF, có thể khiến Bash thoát; khi dòng có ký tự tại con trỏ: có thể xóa ký tự |
| **Ctrl+G** | Hủy thao tác tìm kiếm/lệnh Readline đang hoạt động |

Phân biệt **làm sạch màn hình** với **xóa lịch sử**:

- **Ctrl+L** thường chỉ làm mới/đẩy nội dung hiển thị; không xóa dòng lệnh đã nhập khỏi history file.
- `clear` là tiện ích terminal, cũng không xóa history.
- **Ctrl+C** tại prompt thường hủy lệnh **chưa thực thi**, không phải yêu cầu xóa lịch sử đã lưu.
- **Ctrl+D** ở prompt rỗng có thể khiến shell kết thúc; cài đặt như `IGNOREEOF` hoặc key bindings có thể thay đổi hành vi.

Với chương trình đang chạy ở foreground, Ctrl+C liên quan **signal và process group**, không chỉ sửa một dòng văn bản; đây là chủ đề riêng của quản lý tiến trình và cleanup.

## 6. Xem lại những lệnh vừa chạy bằng bàn phím

Trong Bash tương tác có history và keymap thường dùng:

| Phím | Tác dụng |
| --- | --- |
| **Up** hoặc **Ctrl+P** | Nạp mục trước đó từ history để xem/sửa |
| **Down** hoặc **Ctrl+N** | Đi tới mục mới hơn trong history |
| **Ctrl+R** | Tìm kiếm tăng dần theo chiều ngược trong history |
| **Ctrl+S** | Thường tìm theo chiều tiến nếu được bind; có thể bị terminal giữ cho flow control |
| **Ctrl+G** | Hủy tìm kiếm tăng dần |
| **Alt+.** | Thường chèn đối số cuối của lệnh lịch sử trước; cần kiểm tra binding |

Khi bấm Up, lệnh được **nạp lên dòng nhập** chứ chưa chạy. Bạn có thể dùng Ctrl+A/Ctrl+E/Left/Right để sửa. **Chỉ Enter mới chấp nhận dòng để shell xử lý**, trừ khi bạn sử dụng một phím/tác vụ được cấu hình đặc biệt có khả năng thực thi.

### 6.1. Chỉnh lại lệnh sau khi gọi bằng Up

Giả sử lịch sử có:

```bash
grep -F 'WARN' ./logs/app.log
```

Bạn muốn tìm `ERROR` trong cùng tệp:

1. Tại dấu nhắc mới, nhấn **Up** đến khi thấy đúng câu lệnh.
2. Di chuyển con trỏ đến chuỗi `'WARN'`.
3. Đổi thành `'ERROR'`.
4. Kiểm tra lại **đường dẫn**, tùy chọn và chỗ đặt dấu nháy.
5. Nhấn Enter khi chắc chắn.

Đừng coi “một lệnh từng thành công” là bảo đảm nó an toàn để chạy lần nữa. Môi trường, thư mục hiện tại, nội dung file hoặc trạng thái hệ thống có thể đã thay đổi.

## 7. Tìm lệnh đã gõ bằng Ctrl+R

**Reverse incremental search** của Readline giúp tìm từ các câu lệnh đã lưu mà không cần duyệt từng dòng bằng Up. Ví dụ bạn nhớ mình từng gọi `grep` với tùy chọn `-F`, nhưng không nhớ lệnh gần nhất là khi nào.

Quy trình trong **Bash + Readline Emacs mode**:

1. Đứng ở dấu nhắc Bash, không có chương trình foreground đang sử dụng terminal.
2. Nhấn **Ctrl+R**. Readline thường hiển thị prompt tương tự `(reverse-i-search)` hoặc một biến thể giao diện.
3. Gõ một phần chuỗi dễ nhận ra, ví dụ `grep -F`.
4. Readline tìm lịch sử từ mới về cũ và hiển thị một lệnh phù hợp.
5. Nhấn **Ctrl+R** tiếp để chuyển sang mục khớp **cũ hơn**; nếu không còn mục nào, có thể báo tìm kiếm không thành công.
6. Khi tìm đúng, **đọc lại trước khi chạy**. Trong keymap phổ biến, có thể dùng **Right** hoặc **Ctrl+E** để thoát search và đưa dòng được tìm về trạng thái chỉnh sửa; phím chính xác phụ thuộc binding.
7. Sửa đường dẫn, pattern hoặc tùy chọn nếu cần; chỉ nhấn **Enter** khi đã xác nhận lệnh.

**Quan trọng:** Enter khi đang ở giao diện tìm kiếm có thể **chấp nhận và thực thi ngay** dòng đã tìm. Đừng ấn Enter theo thói quen nếu mục lịch sử có `rm`, thao tác chuyển tiền, lệnh ghi đè `>` hoặc tùy chọn `--force`.

### 7.1. Hủy tìm kiếm mà không thực thi

Trong Readline, **Ctrl+G** thường hủy tìm kiếm đang hoạt động. Nó là lựa chọn tốt khi thấy lệnh không đúng và muốn quay lại nhập từ đầu. Đôi khi Esc hoặc các phím di chuyển cũng thoát chế độ tìm kiếm; kiểm tra đúng keymap đang dùng thay vì suy từ hướng dẫn của shell khác.

### 7.2. Nếu không tìm thấy lệnh

Có thể do:

- Câu lệnh chưa từng được ghi vào history của phiên hiện tại.
- Lịch sử đã được giới hạn bởi `HISTSIZE` hoặc chính sách lọc.
- Bạn đang ở **phiên Bash/host khác** không chia sẻ history ngay lập tức.
- Bạn thực hiện lệnh trong một **script noninteractive**, không phải nhập ở prompt.
- Shell đang chạy là **PowerShell, Zsh, Fish hoặc CMD**, có cơ chế tìm lịch sử riêng.

Đừng vội kết luận lệnh “chưa từng chạy” chỉ vì Ctrl+R không tìm được. History người dùng không phải hệ thống ghi nhận sự kiện đầy đủ như audit log.

### 7.3. Ctrl+S và vấn đề flow control

Một số keymap Readline có chức năng **forward-search-history** ở Ctrl+S. Nhưng terminal Unix có thể dùng Ctrl+S cho **XOFF**, khiến màn hình trông như bị đóng băng cho tới khi Ctrl+Q (**XON**) được gửi.

Nếu bị “đóng băng” ngay sau Ctrl+S, trong terminal tương ứng có thể thử **Ctrl+Q**. Không tự sửa cấu hình terminal `stty -ixon` trên môi trường không hiểu rõ: nó thay đổi cách terminal xử lý flow control và có thể ảnh hưởng những chương trình khác trong cùng phiên.

## 8. Lệnh `history`: xem danh sách lịch sử của Bash

Bash cung cấp builtin `history` để làm việc với **history list của phiên shell**:

```bash
history
```

Lệnh có thể in các mục đánh số. Nếu history chứa rất nhiều lệnh, có thể xem một số mục gần đây:

```bash
history 10
```

**Lưu ý quyền riêng tư:** lịch sử có thể chứa token, tên file nhạy cảm, đường dẫn cá nhân và câu lệnh vận hành. Chỉ xem hoặc chia sẻ lịch sử trong phạm vi phù hợp; không chụp màn hình/dán toàn bộ history vào ticket công khai khi chưa rà soát.

### 8.1. Số thứ tự history không phải PID hay số dòng file

Ví dụ minh họa:

```text
  108  pwd
  109  ls -A
  110  grep -F 'ERROR' ./logs/app.log
```

Các số `108`, `109`, `110` là **event numbers** của history list theo phiên. Chúng không phải PID, không phải exit code và không nhất thiết tương ứng dòng vật lý trong `~/.bash_history` (file có thể chứa metadata timestamp, nhiều dòng hoặc đã được ghi lại theo chính sách).

### 8.2. `history` trong script không đồng nghĩa nhật ký thực thi

Một script được chạy bằng `bash script.sh` thông thường là **Bash noninteractive** và không tự lưu mỗi câu lệnh trong script vào history tương tác của người gọi. Tương tự, một lệnh chạy qua API/daemon mà không có shell tương tác có thể không xuất hiện ở history cá nhân.

History là tiện ích **để thao tác với những lệnh bạn đã nhập tại shell**, không phải nguồn dữ liệu hoàn chỉnh cho kiểm toán bảo mật, đo hiệu năng hay quản lý sự cố.

### 8.3. Dùng `fc` để xem lệnh cũ mà chưa chạy lại

Bash hỗ trợ builtin **`fc`** (*fix command*) để liệt kê, chỉnh sửa hoặc thực thi lại history theo các chế độ:

```bash
# Liệt kê một vài mục lịch sử gần đây; kết quả phụ thuộc phiên.
fc -l -5

# Liệt kê mà không in event number (Bash).
fc -ln -5
```

**Không đánh đồng** `fc -l` (liệt kê) với các dạng `fc` được thiết kế để **mở editor rồi thực thi lệnh** hoặc `fc -s` để thực thi lại. Khi chỉ muốn quan sát, ưu tiên chế độ **list** và không dùng chế độ re-execute một cách vô ý.

### 8.4. Chỉnh sửa lệnh dài bằng editor ngoài

Trong Bash có Readline, lệnh chỉnh sửa được bind phổ biến ở **Ctrl+X rồi Ctrl+E** (`edit-and-execute-command`). Nó có thể mở chương trình được chọn từ biến `FCEDIT`, `EDITOR` hoặc editor mặc định, cho phép sửa một dòng dài rồi **thực thi nội dung** khi bạn lưu và thoát editor.

Điểm cần nhớ:

- Đây là **chức năng chỉnh sửa để chạy**, không phải một “preview chỉ đọc”.
- Đừng lưu rồi thoát editor khi nội dung có lệnh bạn chưa xác minh.
- Nó có thể dùng một file tạm nội bộ và gọi editor được chỉ định, nên khác với chỉnh sửa thuần ở prompt.
- Phím được bind và editor được gọi phụ thuộc Bash/Readline và môi trường.

Với lệnh phức tạp cần xem xét nhiều lần, thường tốt hơn chuyển nó thành **script có phiên bản và test**, thay vì giữ một chuỗi nhiều dòng chỉ trong history.

## 9. History expansion: viết tắt mạnh nhưng dễ chạy nhầm

**History expansion** trong Bash tương tác có bật tính năng này có thể thay chuỗi bắt đầu bằng `!` bằng nội dung lịch sử **trước khi câu lệnh được chạy**.

| Biểu thức thường dùng | Ý nghĩa trong Bash khi history expansion đang bật |
| --- | --- |
| `!!` | Sự kiện lệnh ngay trước |
| `!42` | Sự kiện có số thứ tự history `42` (nếu tồn tại) |
| `!grep` | Sự kiện mới nhất bắt đầu bằng `grep` |
| `!?ERROR?` | Sự kiện mới nhất chứa `ERROR` |
| `!$` | Từ/đối số cuối của sự kiện trước |
| `!*` | Các từ sau tên lệnh trong sự kiện trước, theo word designators |
| `^old^new^` | Thay một lần chuỗi `old` thành `new` trong sự kiện trước |
| `!!:p` | Mở rộng để **in** câu lệnh thay vì thực thi nó trong cơ chế history expansion |

**Không nên thử những biểu thức này bằng cách bấm Enter trên một history thật chưa biết nội dung.** Ví dụ, `!!` có thể gọi lại một lệnh đã xóa dữ liệu, `sudo ...`, upload file hoặc chỉnh cấu hình.

### 9.1. Ví dụ `!!` với lệnh vô hại

Trong **một Bash tương tác thử nghiệm** đã xác minh `histexpand` bật, gõ riêng từng dòng:

```bash
printf 'demo only\n'
!!
```

Thông thường dòng thứ hai được mở rộng thành `printf 'demo only\n'` và lệnh in lại thông báo. **Không sao chép `!!` vào một phiên đang có lịch sử nhạy cảm** và không dùng nó trong script như một cách gọi hàm hay lấy giá trị.

### 9.2. In bản mở rộng để kiểm tra thay vì chạy ngay

Trên Bash hỗ trợ history expansion, có thể dùng **modifier `:p`**:

```text
!!:p
```

Với chế độ history expansion phù hợp, Bash hiển thị câu lệnh được mở rộng **mà không thực thi** nó. Nhưng nó vẫn **lộ nội dung lệnh** ra màn hình, có thể bao gồm secrets; không dùng trong môi trường log/stream công khai.

Một cách khác là builtin:

```bash
history -p '!!'
```

Với Bash có history list thích hợp, `history -p` thực hiện history substitution trên đối số rồi **in kết quả** thay vì chạy kết quả như câu lệnh. **Dấu nháy đơn** ở đây giữ `!!` nguyên vẹn tại thời điểm shell đọc lệnh `history -p`, để builtin nhận đúng pattern cần preview; bản thân lệnh `history -p` có thể thất bại nếu không có sự kiện tương ứng.

### 9.3. Dấu nháy và `!` có thể gây bất ngờ

Trong Bash tương tác với history expansion bật, dấu `!` không phải luôn là văn bản bình thường. Ví dụ:

```bash
printf '%s\n' 'Hello!'
```

Dấu nháy **đơn** giúp Bash không thực hiện history expansion bên trong chuỗi đó. Dấu nháy **kép** trong Bash tương tác không phải hàng rào bảo đảm chặn history expansion trong mọi chế độ; POSIX mode và phiên bản Bash có những khác biệt.

Đừng áp dụng mẹo “thêm một dấu backslash trước `!` trong double quotes” mà không kiểm tra kết quả thực tế: quy tắc giữ/bỏ backslash có thể khác với kỳ vọng. Khi cần in literal có dấu `!`, dùng dấu nháy đơn nếu biểu thức cho phép, hoặc kiểm tra chế độ history expansion.

### 9.4. `!$` và `!*` không hiểu đầy đủ ý định của bạn

History expansion dựa trên **word designators của shell**, không phải parser an toàn cho tham số của ứng dụng. Với đường dẫn có khoảng trắng, lệnh nhiều tầng, quoting hoặc nhiều redirection, “từ cuối” không nhất thiết là file/argument bạn muốn dùng.

Ví dụ nếu lệnh trước là một thao tác với đường dẫn thật và bạn gõ lại `some_command !$`, nội dung được thay có thể khác ranh giới bạn dự kiến. Hãy **xem trước, quote phù hợp và kiểm tra đích** trước khi chạy; tuyệt đối không dùng history expansion để chọn tệp cần xóa chỉ dựa trên suy đoán.

### 9.5. Cấu hình history expansion trong Bash

Trong phiên Bash, có thể xem trạng thái hiện tại:

```bash
set -o | grep histexpand
```

Trong Bash, `set +H` (**tắt**) và `set -H` (**bật**) điều chỉnh tính năng history expansion cho shell hiện tại. Mặc định thường bật ở Bash **tương tác**, còn Bash noninteractive thông thường không bật.

Bạn cũng có thể cân nhắc trong Bash tương tác:

```bash
shopt -s histverify
```

Khi có Readline và history expansion, `histverify` giúp **đưa bản mở rộng trở lại dòng chỉnh sửa** để kiểm tra, thay vì tự thực thi ngay sau lần chấp nhận đầu tiên. Đây là biện pháp **giảm thao tác nhầm**, không phải sandbox; người dùng vẫn có thể nhấn Enter để chạy nội dung.

## 10. Lịch sử Bash được lưu ở đâu và lúc nào?

Bash thường quản lý **hai nơi có liên quan nhưng không giống nhau**:

```text
       Bash tương tác hiện tại
                 |
                 v
       History list trong bộ nhớ
       (history, Ctrl+P, Ctrl+R)
                 |
            ghi/đọc theo
         chính sách cấu hình
                 |
                 v
       History file trên đĩa
       (thường ~/.bash_history)
```

**Không bảo đảm** mỗi lệnh vừa nhập lập tức được ghi xuống `~/.bash_history`: Bash thường nạp history khi khởi động phiên tương tác và ghi khi phiên kết thúc hoặc khi có cấu hình/lệnh đồng bộ. Giữa nhiều tab đang mở, một mục mới ở tab A **không nhất thiết xuất hiện ngay** trong Ctrl+R của tab B.

### 10.1. Những biến cấu hình chính

| Tên trong Bash | Vai trò |
| --- | --- |
| `HISTFILE` | Vị trí file lịch sử để đọc/ghi, nếu được cấu hình |
| `HISTSIZE` | Giới hạn số mục trong history list của shell |
| `HISTFILESIZE` | Giới hạn kích thước lịch sử lưu ở file theo cơ chế Bash |
| `HISTCONTROL` | Lọc một số mục như trùng lặp hoặc bắt đầu bằng khoảng trắng |
| `HISTIGNORE` | Danh sách pattern được bỏ qua khi xem xét lưu vào history |
| `HISTTIMEFORMAT` | Format hiển thị timestamp trong `history`; ảnh hưởng cách Bash ghi metadata thời gian theo cấu hình |
| `histappend` | Shell option để ghi **nối tiếp** history thay vì ghi đè khi thoát |

Để quan sát cấu hình **mà không thay đổi file**:

```bash
printf 'HISTSIZE=%s\n' "${HISTSIZE-}"
printf 'HISTFILESIZE=%s\n' "${HISTFILESIZE-}"
printf 'HISTFILE=%s\n' "${HISTFILE-}"
printf 'HISTCONTROL=%s\n' "${HISTCONTROL-}"
printf 'HISTIGNORE=%s\n' "${HISTIGNORE-}"
shopt -p histappend
```

**Lưu ý:** hiển thị `HISTFILE` có thể để lộ đường dẫn home hoặc thông tin môi trường cá nhân trong ảnh chụp/log. Không công khai đầu ra nếu không cần. Các biến này phản ánh **môi trường Bash hiện tại**, không phải cấu hình chung của mọi shell.

### 10.2. `HISTSIZE` khác `HISTFILESIZE`

Ví dụ giả định:

```bash
HISTSIZE=500
HISTFILESIZE=2000
```

Điều này thường có nghĩa history list của phiên bị giới hạn khoảng 500 mục, còn file lịch sử chịu giới hạn khoảng 2.000 dòng/mục theo cơ chế Bash. Cách lưu **lệnh nhiều dòng và timestamp** khiến không nên suy chính xác số “lệnh nghiệp vụ” chỉ từ kích thước file.

Hai giới hạn này không quyết định hoàn toàn việc lệnh có được ghi hay không: `HISTCONTROL`, `HISTIGNORE`, trạng thái history và cách phiên được khởi chạy cũng có thể ảnh hưởng.

### 10.3. `HISTCONTROL`: `ignorespace`, `ignoredups`, `erasedups`

Trong Bash có những giá trị:

- `ignorespace`: thường không lưu **dòng lệnh bắt đầu bằng khoảng trắng** vào history.
- `ignoredups`: thường không lưu một dòng **giống hệt mục ngay trước đó**.
- `erasedups`: trước khi lưu dòng mới, loại các mục khớp đã có trong history list theo quy tắc Bash.
- `ignoreboth`: viết tắt cho `ignorespace:ignoredups`.

Ví dụ cấu hình tại **phiên thử nghiệm**:

```bash
HISTCONTROL=ignoreboth
```

**Đây không phải biện pháp bảo vệ bí mật đáng tin cậy.** Một dòng có nhiều lệnh, thao tác qua ứng dụng khác, logging của terminal/IDE, process arguments, audit log, stdout/stderr hoặc file lịch sử đã ghi trước đó vẫn có thể chứa dữ liệu nhạy cảm. Không khuyến nghị dựa vào việc thêm dấu cách trước lệnh để che password hoặc token.

### 10.4. `HISTIGNORE`: danh sách mẫu, không phải chính sách bảo mật

Một ví dụ lọc một số lệnh ít giá trị:

```bash
HISTIGNORE='pwd:history:ls'
```

Các pattern được ngăn cách bằng dấu `:` trong cơ chế Bash. Điều này có thể giúp lịch sử bớt nhiễu nhưng **không có nghĩa** lịch sử sẽ bỏ mọi biến thể của `ls` có tham số hay bất kỳ lệnh chứa secret. Pattern matching của history có quy tắc riêng; muốn triển khai cần kiểm tra chính xác.

Không dùng history filtering làm biện pháp duy nhất ngăn bí mật bị lưu. Cơ chế phù hợp hơn là **không truyền secret trực tiếp trong dòng lệnh** và dùng credential management được thiết kế cho mục đích đó.

### 10.5. Timestamp và giới hạn khi truy cứu

Trong một Bash phiên có quyền phù hợp, có thể thiết lập cách hiển thị thời gian:

```bash
HISTTIMEFORMAT='%F %T '
history 5
```

`%F` là ngày, `%T` là thời gian theo định dạng `strftime` mà Bash sử dụng. Việc đặt `HISTTIMEFORMAT` có thể khiến Bash lưu thêm thông tin timestamp vào history file cho các mục về sau. **Không thể suy ra timestamp lịch sử chính xác cho các mục cũ không có metadata thời gian**.

Thời gian hiển thị cũng chịu ảnh hưởng timezone/hệ thống; Bash history không thay thế audit trail đáng tin cậy.

## 11. Nhiều phiên Bash: lịch sử có thể thiếu hoặc ghi đè

Giả sử bạn mở đồng thời hai tab cùng dùng một `HISTFILE`:

```text
       Tab A                         Tab B
       -----                         -----
   History trong RAM A          History trong RAM B
      |    |                        |    |
      |    +--- Lệnh mới A          |    +--- Lệnh mới B
      |                             |
      +----------> History file <----+
                    dùng chung
```

Nếu hai phiên không đồng bộ history phù hợp, việc ghi lúc thoát có thể làm mất một số mục, lặp mục hoặc ghi theo thứ tự khó dự đoán. **Đừng dựa vào một tab để chứng minh đầy đủ hành động của mọi tab khác.**

### 11.1. `histappend` làm gì?

Trong Bash, có thể bật:

```bash
shopt -s histappend
```

Khi dùng chính sách ghi history lúc shell thoát, `histappend` giúp **append** vào history file thay vì thay thế nội dung file theo cách ghi thông thường của Bash. Tuy nhiên, nó **không tự đồng bộ ngay lập tức** giữa các phiên đang mở và không giải quyết mọi vấn đề concurrency/trùng lặp.

Nếu xem cấu hình, dùng:

```bash
shopt -p histappend
```

Lệnh xem có thể trả mã khác `0` khi tùy chọn đang tắt; điều này không nhất thiết biểu thị lỗi hệ thống.

### 11.2. Phân biệt các chế độ đọc/ghi bằng `history`

Một số lựa chọn builtin Bash:

| Lệnh | Tác dụng thường dùng | Cảnh báo |
| --- | --- | --- |
| `history -a` | Ghi các mục mới chưa được append của phiên vào history file | **Có thay đổi file** |
| `history -n` | Nạp các dòng lịch sử **chưa đọc** từ file vào list hiện tại | Có thể đưa nội dung từ phiên khác vào memory |
| `history -r` | Nạp toàn bộ nội dung file vào history list | Có thể gây trùng lặp nếu sử dụng không phù hợp |
| `history -w` | Ghi history list hiện tại ra file | **Có thể ghi lại/ghi đè**, cần đặc biệt cẩn thận |
| `history -c` | Xóa history list trong bộ nhớ của shell hiện tại | **Không bảo đảm xóa các bản đã lưu/ghi log khác** |

Bảng trên nhằm **giải thích ý nghĩa**, không yêu cầu người học chạy mọi lệnh. `history -w`, `-c` hoặc `-d` có thể phá lịch sử cần dùng để điều tra sự cố hoặc bị chính sách tổ chức hạn chế. Không thực hiện trên phiên làm việc thật chỉ để “thử”.

### 11.3. Tự động đồng bộ history mỗi khi hiện prompt

Một số người đặt `PROMPT_COMMAND` để gọi `history -a`/`history -n` sau mỗi lệnh. Điều đó có thể giúp lịch sử hiện nhanh hơn giữa các tab, nhưng **không nên sao chép một công thức chung vào cấu hình** khi chưa kiểm tra:

- Cấu hình prompt hiện có đã làm gì?
- Lệnh nhiều dòng/timestamp được ghi và đọc lại ra sao?
- Có tạo bản ghi trùng hoặc mất thứ tự không?
- File history có nằm trên filesystem mạng hoặc vùng chia sẻ không?
- Có yêu cầu bảo mật, hiệu năng và quyền file gì?

Nếu tổ chức đã có quy trình quản lý shell history, hãy dùng chính sách đó. Bài này **không chỉnh sửa `.bashrc`, `.bash_history` hay file profile nào**.

## 12. Bảo mật và quyền riêng tư khi dùng command history

History giúp tăng năng suất, nhưng **câu lệnh có thể chứa dữ liệu nhạy cảm**:

```text
curl ... -H 'Authorization: Bearer <TOKEN>'
tool --password <SECRET>
database-cli --connection '...credential...'
```

Đây là những **mẫu placeholder để cảnh báo**, không phải lời gọi cần chạy. Đừng truyền password/token thật trực tiếp vào shell line nếu công cụ có cách an toàn hơn như credential store, token file được bảo vệ hoặc secret injection theo chính sách.

### 12.1. Những nơi có thể lưu lại thông tin ngoài Bash history

- File history của shell hoặc lịch sử của editor/terminal.
- Log của CI/job scheduler, ghi lại lệnh triển khai.
- Ảnh chụp màn hình, nội dung clipboard hoặc bản ghi phiên hỗ trợ kỹ thuật.
- Danh sách arguments của tiến trình mà cơ chế giám sát có thể quan sát.
- Audit log quản trị, cơ sở dữ liệu sự kiện hoặc công cụ quản lý phiên.
- File trace/debug khi dùng `set -x` hay các tùy chọn ghi lệnh tương đương.

Do đó, `HISTCONTROL=ignorespace`, `history -c` hoặc tắt history expansion **không xóa được mọi vết của dữ liệu bí mật**. Nếu lỡ lộ secret, cần thực hiện **rotate/revoke** theo quy trình bảo mật và báo cáo phù hợp; xóa một mục history không phải cách xử lý đầy đủ.

### 12.2. Không “dọn history” để che hoạt động

Lịch sử cá nhân có thể phục vụ năng suất, nhưng trong môi trường doanh nghiệp còn có yêu cầu kiểm toán và lưu giữ. Không tự động xóa hoặc ghi đè file history khi không hiểu chính sách vận hành. Khi cần bảo vệ quyền riêng tư, ưu tiên **ngăn secret xuất hiện ngay từ đầu**, giới hạn quyền truy cập file và dùng chính sách lưu trữ phù hợp.

### 12.3. Lịch sử có thể chứa những lệnh nguy hiểm đã cũ

Trước khi chạy lại một lệnh tìm được:

1. Xác định **shell và môi trường** hiện tại có đúng với lần trước không.
2. Kiểm tra `pwd`, đường dẫn, symbolic link và các biến được sử dụng.
3. Xem dòng có **`sudo`, `rm`, `--force`, `-r`, `>`, `>>` hoặc thông số hệ thống** không.
4. Kiểm tra dấu nháy và ranh giới arguments; giá trị rỗng hoặc khoảng trắng dễ làm thay đổi đích.
5. Nếu là tác vụ có side effects, **xem tài liệu hoặc dry-run khi công cụ thật sự hỗ trợ**, không tự giả định mọi chương trình có cờ dry-run.
6. Chỉ thực thi sau khi xác minh phạm vi và quyền.

Mục tiêu của history là **giảm công nhập lại**, không phải bỏ qua bước xem xét tác dụng phụ.

## 13. Chế độ Emacs và Vi của Bash Readline

GNU Readline hỗ trợ nhiều **keymap**. Bash thường dùng **Emacs mode** mặc định, nhưng người dùng có thể chọn **Vi mode** để chỉnh sửa dòng nhập theo tư duy của trình soạn thảo Vi.

### 13.1. Xem hoặc chọn chế độ trong Bash

```bash
# Xem trạng thái hiện tại của các tùy chọn shell.
set -o

# Trong một Bash tương tác thử nghiệm, chuyển sang Vi mode.
set -o vi

# Quay lại Emacs mode.
set -o emacs
```

Các lệnh trên là **shell options**, không tự đổi cấu hình của PowerShell/CMD hoặc file `.bashrc`. Chúng tác động tới shell hiện tại; nếu đang thao tác trên phiên làm việc thật, hãy nhớ bạn có thể phải quay lại mode cũ sau khi thử.

### 13.2. Vi mode có hai trạng thái nhập khác nhau

Trong Vi mode phổ biến của Readline:

1. **Insert mode:** gõ ký tự để thêm vào dòng lệnh.
2. **Command mode:** nhấn **Esc** để điều khiển con trỏ/chỉnh sửa bằng lệnh Vi.

Một số phím thường gặp trong command mode:

| Phím | Hành động |
| --- | --- |
| `0` | Đến đầu dòng |
| `$` | Đến cuối dòng |
| `h` / `l` | Lùi / tiến một ký tự |
| `w` / `b` | Tiến / lùi một từ theo phân loại Vi |
| `x` | Xóa ký tự ở con trỏ |
| `i` | Vào insert mode tại con trỏ |
| `a` | Vào insert mode sau con trỏ |
| **Enter** | Chấp nhận dòng lệnh để shell xử lý |

Ví dụ, đang ở Vi command mode, bạn có thể nhấn `0`, `i` để thêm một tiền tố trước câu lệnh. Sau khi sửa, **kiểm tra toàn bộ nội dung** rồi mới Enter.

**Không trộn keymap:** trong Vi command mode, bấm chữ `d`, `w`, `x` có thể sửa/xóa văn bản thay vì nhập những chữ đó như dữ liệu. Đây là nguyên nhân thường gặp khi người dùng vô tình bật `set -o vi` nhưng vẫn thao tác theo thói quen Emacs.

### 13.3. Chọn mode nào?

| Người dùng / nhu cầu | Gợi ý |
| --- | --- |
| Chủ yếu dùng Ctrl+A, Ctrl+E, Ctrl+R | Emacs mode phù hợp thói quen |
| Đã quen Vi/Vim với command/insert mode | Vi mode có thể tự nhiên hơn |
| Thường làm việc qua nhiều terminal/SSH | Chọn một mode và kiểm tra mapping từng môi trường |
| Chia sẻ tài liệu cho nhiều người | Ghi rõ **mode và shell** của các phím tắt |

Không có mode nào “đúng” cho mọi người. Điều quan trọng là hiểu **bạn đang ở mode nào** khi sửa một lệnh có tác dụng phụ.

## 14. Xem key bindings và cấu hình Readline

Nếu tổ hợp phím không làm điều được mô tả, thay vì đoán, hãy xem các binding thực tế mà **Bash hiện tại** đang sử dụng.

```bash
# Bash builtin: liệt kê các binding theo cách Readline biểu diễn.
bind -P

# Hỏi một chức năng cụ thể được bind vào những phím nào.
bind -q reverse-search-history

# Xem các tổ hợp phím đã được cấu hình theo dạng có thể tái sử dụng.
bind -p
```

`bind` là builtin đặc trưng cho **Bash sử dụng Readline**; không coi đây là cú pháp chuẩn có sẵn trên Zsh, Fish hoặc CMD. Một số lệnh in nhiều dòng; chỉ chạy khi bạn chấp nhận hiển thị cấu hình hiện tại.

### 14.1. Readline và file cấu hình người dùng

Nhiều ứng dụng sử dụng GNU Readline có thể nhận cấu hình từ file như `~/.inputrc`. Một mẫu cấu hình **minh họa**:

```text
set editing-mode emacs
"\C-r": reverse-search-history
```

Hai dòng này biểu diễn cách chọn mode và một binding trong cú pháp inputrc, **không phải dòng lệnh Bash để gõ trực tiếp tại prompt**. Việc file có được đọc, đọc lúc nào và có bị ghi đè bởi cấu hình riêng của ứng dụng không phụ thuộc chỉ vào tên file; cần xem tài liệu của runtime.

Trước khi sửa cấu hình:

- Kiểm tra tên command Readline, cú pháp escape và keymap đang áp dụng.
- Không ghi đè cấu hình người dùng nếu chưa sao lưu/được phép.
- Nhớ rằng cấu hình Readline có thể ảnh hưởng **nhiều ứng dụng khác** sử dụng nó.
- Nếu muốn thay đổi **tạm thời**, ưu tiên thử trong một Bash session riêng trước.

### 14.2. Terminal hoặc multiplexer có thể chặn phím

Một số tổ hợp không đến được Readline:

- Trong **tmux**, tổ hợp tiền tố mặc định thường là **Ctrl+B**, nên chức năng lùi một ký tự của Bash có thể va chạm nếu tmux đang chờ phím tiếp theo.
- Trong **GNU Screen**, prefix mặc định thường là **Ctrl+A**, trùng chức năng về đầu dòng của Readline.
- Terminal tích hợp IDE có thể gắn phím vào chức năng ứng dụng như tìm kiếm, command palette hoặc tab switching.
- Trên macOS, phím **Option** không phải lúc nào cũng gửi Meta; cấu hình terminal quyết định.
- Qua SSH hoặc một terminal hỗ trợ hạn chế, chuỗi escape phím mũi tên/Alt có thể khác.

Khi cần gỡ lỗi, xác định **tầng nào nhận phím trước**: hệ điều hành, terminal, multiplexer, chương trình foreground rồi mới đến shell/Readline. Thay key binding của Bash không giải quyết được phím đã bị tầng ngoài giữ lại.

### 14.3. Dán đoạn nhiều dòng và bracketed paste

Một số terminal và line editor hỗ trợ **bracketed paste**: terminal đánh dấu lúc bắt đầu/kết thúc thao tác dán để line editor có thể xử lý văn bản nhiều dòng khác với các phím gõ trực tiếp.

Tuy nhiên, không được coi bracketed paste là **cơ chế bảo mật ngăn thực thi**. Hành vi khi dán newline phụ thuộc phiên bản Readline, chế độ shell, cấu hình và terminal. Đặc biệt, dán các đoạn chứa nhiều dòng lệnh có thể dẫn đến thực thi sớm nếu môi trường không xử lý như bạn mong muốn.

**Thực hành an toàn:** xem trước nội dung trong editor, dùng file script đã kiểm tra hoặc môi trường thử riêng, thay vì dán một đoạn shell code dài và mặc định mọi dòng sẽ chỉ nằm ở vùng nhập chờ bạn xác nhận.

## 15. PowerShell: PSReadLine và lịch sử của PowerShell

Trong nhiều phiên PowerShell tương tác, **PSReadLine** đảm nhiệm chỉnh sửa dòng, gợi ý và tìm lịch sử. Nhưng PowerShell còn có cmdlet **`Get-History`** quản lý lịch sử phiên của engine. **Hai cơ chế này có thể không cùng tập lệnh, không cùng thời điểm lưu và không cùng cách xóa.**

```text
                 PowerShell host
                       |
             +---------+-----------+
             |                     |
        PSReadLine              PowerShell
        line editor             session engine
             |                     |
   phím tắt / tìm lịch sử      Get-History
   lịch sử lưu riêng           Invoke-History
   theo cấu hình               Clear-History
```

Trên máy không cài/nạp PSReadLine, hoặc host không hỗ trợ tính năng tương tác, những phím tắt dự kiến có thể không hoạt động.

### 15.1. Kiểm tra PowerShell hiện tại

Trong PowerShell:

```powershell
$PSVersionTable.PSVersion
Get-Module PSReadLine
Get-Command Get-PSReadLineOption -ErrorAction SilentlyContinue
```

`Get-Module PSReadLine` cho biết module đang nạp hay không; nếu không có kết quả, không tự kết luận máy chưa cài — nó có thể chưa được import trong phiên đó. `$PSVersionTable` mô tả PowerShell đang chạy, không phải phiên bản Windows.

### 15.2. Xem cài đặt và phím tắt PSReadLine

Khi PSReadLine đang sẵn có:

```powershell
Get-PSReadLineOption |
    Select-Object EditMode, HistorySaveStyle, HistorySavePath

Get-PSReadLineKeyHandler
```

Các tên như `EditMode`, `HistorySaveStyle`, `HistorySavePath` là những thuộc tính/cấu hình thường gặp ở PSReadLine, nhưng **phiên bản module có thể khác nhau**. `Get-PSReadLineKeyHandler` cho biết những key bindings hiện có; đó là nguồn chính xác hơn việc giả định Ctrl+R/Up hoạt động giống Bash.

PSReadLine có thể hỗ trợ những mode như `Windows`, `Emacs`, `Vi` tùy phiên bản. Để đổi mode **trong phiên tương tác đang dùng**, khi cmdlet hỗ trợ:

```powershell
Set-PSReadLineOption -EditMode Emacs
```

Đây là **lệnh thay cấu hình phiên**, không chỉ xem trạng thái. Không chạy tùy tiện trên terminal của người khác; sau khi thử cần khôi phục mode ban đầu nếu muốn.

### 15.3. Tìm trong lịch sử bằng phím

Các bản PSReadLine phổ biến có phím đi lên/đi xuống lịch sử và tính năng tìm kiếm theo chuỗi, thường được liên kết tới **Ctrl+R** trong một số mode. Nhưng binding chịu ảnh hưởng của:

- `EditMode` (`Windows`, `Emacs`, `Vi`) và keymap đang hoạt động.
- Phiên bản PSReadLine/PowerShell.
- Host như Windows Terminal, console hoặc terminal IDE.
- Key bindings đã được người dùng/profiles tùy chỉnh.

Khi một tổ hợp phím không hoạt động, kiểm tra `Get-PSReadLineKeyHandler` thay vì cố dùng cấu hình `bind` của Bash.

### 15.4. `Get-History` và `Invoke-History` không giống nhau

Xem một số mục lịch sử của **PowerShell session engine**:

```powershell
Get-History | Select-Object -Last 5
```

Để thực thi lại mục lịch sử, PowerShell có **`Invoke-History`**. **Không thử `Invoke-History` bừa bãi** với một lịch sử chưa kiểm tra: lệnh cũ có thể xóa file, tác động dịch vụ hoặc xuất dữ liệu nhạy cảm. `Get-History` chỉ hiển thị; `Invoke-History` có thể **chạy lại**.

PSReadLine có thể lưu lịch sử riêng trên đĩa để dùng qua nhiều phiên, trong khi `Get-History` theo dõi lịch sử lệnh trong session engine. Việc một câu lệnh xuất hiện ở PSReadLine search **không bảo đảm** nó sẽ có cùng mục và ID trong `Get-History`.

### 15.5. `Clear-History` không xóa hết lịch sử PSReadLine

`Clear-History` tác động tới **session history** mà PowerShell quản lý, không nên hiểu là xóa toàn bộ dữ liệu mà PSReadLine đã lưu trên đĩa. Ngược lại, thay đổi `HistorySaveStyle` của PSReadLine không tự xóa log/audit records mà hệ thống khác đã thu thập.

Khi có vấn đề về secret, hãy xử lý theo quy trình bảo mật phù hợp; **không xem thao tác xóa lịch sử như cách thu hồi token**.

### 15.6. PowerShell có đường xử lý tham số khác Bash

Ví dụ:

```powershell
Get-ChildItem -LiteralPath '.'
```

là **cú pháp PowerShell**. Trong Bash, `Get-ChildItem` không mặc nhiên là lệnh có sẵn và `$?` cũng không cùng kiểu dữ liệu: `$?` trong Bash là trạng thái số, còn `$?` trong PowerShell là Boolean của lệnh/pipeline gần nhất. Vì thế ngay cả khi tìm lại lệnh bằng phím giống nhau, **nội dung được thực thi vẫn tuân theo shell hiện tại**.

## 16. CMD trên Windows: lịch sử từ DOSKEY và console

Trong **Command Prompt (`cmd.exe`)** tương tác, các phím Up/Down có thể duyệt các lệnh đã nhập. Trên những console/host có hỗ trợ, các phím chức năng phổ biến gồm:

| Phím/tính năng | Hành vi thường được ghi nhận trong CMD cổ điển |
| --- | --- |
| **Up/Down** | Duyệt các lệnh trong bộ nhớ history của console |
| **F7** | Hiện danh sách lịch sử dưới dạng menu/pop-up của console, nếu host hỗ trợ |
| **F8** | Tìm lệnh trong history khớp **tiền tố** đang gõ, theo cơ chế console tương ứng |
| **F9** | Chọn mục lệnh theo số thứ tự history ở host hỗ trợ |
| **F3** | Thường lấy phần còn lại của lệnh gần nhất theo cách console xử lý |
| **Left/Right/Home/End** | Chỉnh con trỏ khi dòng chưa thực thi |

Không bảo đảm các phím này giống nhau trong **Windows Terminal, terminal tích hợp IDE, phiên SSH, ConPTY** hoặc khi ứng dụng khác chiếm vùng nhập. Nếu bạn không thấy F7 menu, trước hết xác nhận **tab đang chạy CMD và host có hỗ trợ**, không tìm option `set -o emacs` của Bash.

### 16.1. `doskey /history` chỉ xem lịch sử command line phù hợp

Trong **CMD tương tác**:

```bat
doskey /history
```

Lệnh liệt kê các câu lệnh được cơ chế DOSKEY/console history ghi nhận ở phiên tương ứng. Việc hiển thị và phạm vi phụ thuộc console; không nên coi đây là **nhật ký mọi lần `.cmd` được chạy** hoặc audit log hệ thống.

### 16.2. DOSKEY macro là tính năng khác command history

Trong CMD tương tác có hỗ trợ:

```bat
doskey ll=dir /b $*
```

Macro `ll` là **cách viết tắt khi nhập lệnh**; `$*` là placeholder đối số của DOSKEY. Nó khác lịch sử lệnh: macro biến đổi câu lệnh sắp chạy, còn history lưu hoặc cho tìm lại câu lệnh đã nhập. Không kỳ vọng macro DOSKEY sẽ được mở rộng như function bên trong mọi file `.bat`/`.cmd`.

### 16.3. CMD thường không có history file vĩnh viễn kiểu Bash theo mặc định

Trong nhiều phiên CMD, lịch sử được quản lý trong bộ nhớ của phiên console và **không tự ghi một file bền vững** giống cách Bash có thể sử dụng `HISTFILE`. Khi đóng phiên, bạn không nên giả định lịch sử còn đó để truy cứu vào ngày hôm sau.

Tuy nhiên, terminal host, công cụ quản trị, log hệ thống hoặc phần mềm của tổ chức **vẫn có thể lưu lệnh nơi khác**. “CMD không tự có history file Bash” **không đồng nghĩa không có log nào**.

### 16.4. Dấu `!` trong CMD khác history expansion của Bash

Trong Bash tương tác, `!` có thể liên quan history expansion. Trong CMD, `!VAR!` có thể liên quan **delayed environment-variable expansion** khi tính năng đó bật. Hai cơ chế khác nhau:

```text
Bash interactive:   !!       có thể lấy lệnh trước
CMD delayed expand: !PATH!   có thể mở rộng giá trị biến PATH
```

Đừng sao chép ví dụ `!!`, `!$` hoặc `history -p` sang CMD rồi mong có cùng hiệu quả.

## 17. Zsh, Fish, SSH và môi trường terminal không giống Bash

Ngoài Bash:

- **Zsh** có cơ chế chỉnh sửa dòng riêng **ZLE** (*Zsh Line Editor*) và có thể dùng `bindkey` để xem/chỉnh bindings. Nhiều phím nhìn giống Bash nhưng không dùng GNU Readline theo đúng cách Bash sử dụng.
- **Fish** có bộ nhập lệnh, autosuggestion và history riêng. Các tổ hợp phím, cơ chế gợi ý và cú pháp shell khác Bash.
- **PowerShell** thường dùng PSReadLine khi tương tác, xử lý history của engine và của line editor theo các lớp khác nhau.
- **CMD** phụ thuộc console input và DOSKEY history; không dùng Bash `HISTFILE` hoặc `Ctrl+R` theo cùng hợp đồng.
- **`sh` tối giản** như Dash có thể không cung cấp chỉnh sửa dòng bằng GNU Readline hoặc các builtin history tương tự Bash.

### 17.1. Bảng nhận diện nhanh

| Mục đích | Bash tương tác | PowerShell + PSReadLine | CMD |
| --- | --- | --- | --- |
| Xem những lệnh của phiên | `history` | `Get-History` | `doskey /history` |
| Tìm bằng phím | Ctrl+R trong Readline keymap phù hợp | Tra `Get-PSReadLineKeyHandler`; có search theo binding | Up/Down, F7/F8 trên host hỗ trợ |
| Xem bindings | `bind -P`, `bind -q ...` | `Get-PSReadLineKeyHandler` | Không có một builtin tương đương toàn diện |
| Chọn Emacs/Vi mode | `set -o emacs`, `set -o vi` | `Set-PSReadLineOption -EditMode ...` nếu hỗ trợ | Không áp dụng |
| Lưu qua nhiều phiên | `HISTFILE` và chính sách Bash | PSReadLine có file và cách lưu riêng nếu cấu hình | Không tự có history file Bash theo mặc định |
| Chạy lại lịch sử | `!!`, `fc`... **cần cảnh giác** | `Invoke-History` **cần cảnh giác** | Chọn/gọi mục đã nạp ở console |
| Xóa hiển thị | Ctrl+L/`clear` tùy terminal | `Clear-Host` / phím của host | `cls` |

Các công cụ **chỉ giống nhau về mục tiêu**, không nhất thiết giống cú pháp, cách lưu hoặc ý nghĩa phím.

### 17.2. SSH, tmux và terminal IDE

Trong SSH, bạn có thể đang dùng Bash **ở máy từ xa**. History, `HISTFILE`, phiên bản Readline và lệnh nằm ở **máy từ xa**, trong khi terminal emulator gửi phím từ máy cục bộ. Nếu tmux/Screen chặn Ctrl+B/Ctrl+A ở tầng multiplexer, Bash từ xa có thể không nhận được phím như mong muốn.

Vì vậy, để gỡ lỗi một phím:

1. Xác định **terminal host** nhận sự kiện đầu tiên.
2. Xem có **multiplexer** đang hoạt động không.
3. Xác định **shell/interpreter** của dấu nhắc hiện tại.
4. Xác định **line editor và mode** tương ứng.
5. Kiểm tra binding thực tế của chức năng, rồi mới thay đổi cấu hình nếu cần.

### 17.3. Không mang lịch sử lệnh sang shell khác mà không kiểm tra

Một dòng Bash:

```bash
PATH=/usr/local/bin:$PATH command_name
```

không có cùng cú pháp với PowerShell:

```powershell
$env:PATH = '/usr/local/bin:' + $env:PATH
```

Thậm chí cùng một tên tiện ích cũng có thể được phân giải thành **alias, function, cmdlet, builtin hoặc executable khác**. Khi mở một dòng history từ một phiên khác, kiểm tra **shell, working directory, quyền, quoting, PATH và exit-code handling** trước khi sử dụng lại.

## 18. Quy trình làm việc an toàn và bảng chẩn đoán

Một quy trình hợp lý để tái sử dụng câu lệnh dài:

1. **Nhớ mục đích**, không chỉ nhớ vài ký tự của lệnh cũ.
2. **Tìm** bằng Up/Ctrl+R hoặc trình xem lịch sử thích hợp cho shell.
3. **Nạp lại thành dòng đang chỉnh sửa**, không vội Enter.
4. **Đọc toàn bộ**: chương trình, options, dấu `--`, đường dẫn, biến, quoting, redirection, pipe.
5. **Cập nhật đầu vào và môi trường**: file có còn đúng không, `pwd`/`PATH` có đổi, token có hết hạn không?
6. **Xem tác dụng phụ**: tạo/xóa dữ liệu, gửi mạng, cập nhật service, thay trạng thái hệ thống.
7. Với lệnh nguy hiểm, dùng **tài liệu hoặc chế độ kiểm thử do công cụ thực sự hỗ trợ**, không đoán có `--dry-run`.
8. **Chỉ Enter khi xác nhận đúng đích**; nếu không chắc, Ctrl+G hoặc Ctrl+C để hủy hành động đang soạn.

### 18.1. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Ctrl+A không về đầu dòng | Vi mode, tmux/Screen dùng prefix hoặc terminal chặn | Kiểm tra mode/keymap và multiplexer |
| Alt+B mở menu ứng dụng | Alt không được gửi như Meta | Kiểm tra terminal hoặc thử Esc rồi B trong Readline |
| Up hiển thị ký tự lạ như `^[[A` | Terminal/keymap/TERM không khớp hoặc shell không có line editor phù hợp | Kiểm tra terminal và shell thay vì thêm quote |
| Ctrl+R không tìm được lệnh hôm qua | Phiên khác, history chưa đồng bộ, giới hạn/lọc, lệnh được gọi qua script | Xem cấu hình lịch sử và nguồn lệnh |
| Ctrl+R tìm được lệnh nguy hiểm | History là lệnh cũ, không phải bản đã kiểm định | Thoát search để sửa; không Enter ngay |
| Ctrl+S làm terminal ngừng cập nhật | XOFF flow control trên terminal phù hợp | Thử Ctrl+Q; xem terminal settings |
| Nhấn Enter trong tìm kiếm chạy luôn lệnh | Readline chấp nhận history match để thực thi | Dùng Ctrl+G hủy hoặc thoát search về dòng chỉnh sửa trước |
| `!!` báo event not found | History expansion không có sự kiện phù hợp hoặc tắt | Không đoán lệnh; xem `history` và mode |
| `!` trong văn bản bị Bash mở rộng | History expansion trong Bash tương tác | Quoting đúng, xem `histexpand` và `histverify` |
| `fc` mở editor hoặc chạy lệnh | Dùng dạng `fc` thay vì `fc -l` | Với mục đích xem, dùng `fc -l` |
| `history -c` rồi vẫn thấy lệnh cũ | Còn history file/PSReadLine/log ở nơi khác | Phân biệt bộ nhớ, file và audit; theo chính sách |
| Tab A có lệnh mới nhưng tab B không thấy | Hai history lists riêng, chưa đồng bộ | Hiểu `histappend`, `history -a/-n` và cấu hình |
| Terminal hiển thị lại lệnh sau Ctrl+L | Ctrl+L chỉ làm mới màn hình | Không nhầm xóa hiển thị với xóa history |
| Ctrl+D thoát shell | EOF khi prompt rỗng | Nhận diện khác Ctrl+C; kiểm tra `IGNOREEOF` nếu cần |
| `Get-History` thiếu lệnh tìm được bằng PSReadLine | PSReadLine và engine session history là hai lớp | Kiểm tra đúng nguồn history |
| CMD không có Ctrl+R Bash | CMD dùng console history/DOSKEY | Dùng Up/Down hoặc F7/F8 nếu host hỗ trợ |
| Dòng history chứa secret | Secret đã có thể xuất hiện ở nhiều nơi | Rotate/revoke và xử lý theo chính sách, không chỉ xóa dòng |

### 18.2. Bài thực hành an toàn không cần ghi file

Trong một **Bash tương tác thử nghiệm**, có thể thực hành với các lệnh chỉ in dữ liệu:

```bash
printf '%s\n' 'alpha beta'
printf '%s\n' 'gamma delta'
history 5
```

Các bước:

1. Dùng **Up** nạp lại `history 5`, nhấn Ctrl+A và Ctrl+E để tập điều khiển con trỏ.
2. Dùng **Ctrl+R** tìm `printf`, nhưng **đừng bấm Enter ngay**; thoát search về dòng chỉnh sửa rồi quan sát lệnh.
3. Sửa `'gamma delta'` thành `'gamma epsilon'`, kiểm tra rồi Enter.
4. Khi soạn dòng tiếp theo, thử **Ctrl+K/Ctrl+Y** để cắt/dán phần đuôi trong dòng chưa chạy.
5. Xem **`history 5`**, không thực hiện `history -c`, `-w`, `!!` hay `fc -s` trên phiên có lệnh thật nhạy cảm.

Bài này chủ ý **không yêu cầu tạo/xóa file**, thay đổi quyền, kill tiến trình hoặc thay cấu hình persistent. Nội dung đã nhập ở prompt vẫn có thể được thêm vào history của phiên tương tác theo cài đặt; nếu môi trường của tổ chức có quy tắc lưu lịch sử, hãy tuân thủ.

## 19. Bài tập thực hành có lời giải

### Bài 1 — Sửa từ đầu mà không xóa cả dòng

Bạn đang ở Bash Emacs mode, đã gõ:

```bash
grep -F 'ERROR' ./logs/app.log
```

Muốn thêm `LC_ALL=C ` vào đầu dòng nhưng giữ mọi phần phía sau.

**Đáp án:** Nhấn **Ctrl+A**, nhập `LC_ALL=C ` rồi xem lại. Muốn quay về cuối nhấn **Ctrl+E**. Đây là thao tác line editor, không tự thực thi cho đến khi chấp nhận dòng.

### Bài 2 — Giữ lại phần đuôi sau con trỏ

Một câu lệnh đang gõ có phần `| sort | uniq -c` ở cuối, bạn muốn tạm bỏ phần đó rồi khôi phục.

**Đáp án:** Trong Bash Readline Emacs mode, đưa con trỏ tới trước phần đuôi, nhấn **Ctrl+K** để kill đến cuối dòng, sau khi sửa có thể nhấn **Ctrl+Y** để yank lại. Không được nhầm kill ring của Readline với clipboard hệ điều hành.

### Bài 3 — Ctrl+U và Ctrl+K khác nhau thế nào?

**Đáp án:** Trong binding phổ biến của Readline Emacs mode, **Ctrl+U** kill phần từ con trỏ về **đầu dòng**, còn **Ctrl+K** kill phần từ con trỏ tới **cuối dòng**. Nếu đang ở giữa dòng, hai thao tác xóa hai phía khác nhau.

### Bài 4 — Ctrl+R và Enter có rủi ro gì?

Bạn tìm thấy một câu lệnh `rm` cũ bằng Ctrl+R.

**Đáp án:** Trong một số keymap Readline, nhấn Enter ngay khi thấy match có thể **chạy lại lệnh**. Cần thoát search về dòng có thể sửa (ví dụ Right/Ctrl+E nếu binding hỗ trợ), đọc lại đường dẫn và option rồi mới quyết định. Nếu không chắc, **Ctrl+G** để hủy tìm kiếm.

### Bài 5 — Ctrl+S khiến terminal không cập nhật

**Câu hỏi:** Bạn bấm Ctrl+S trong terminal Unix và màn hình dường như không phản hồi. Lỗi này luôn do Bash không tìm thấy history?

**Đáp án:** Không. Terminal có thể đang dùng **XOFF flow control**, khiến dữ liệu hiển thị bị tạm ngừng. Trong môi trường tương ứng, **Ctrl+Q** có thể khôi phục (XON). Không tự thay cấu hình `stty` khi chưa hiểu tác động của nó.

### Bài 6 — Xem 10 lệnh gần nhất mà không chạy lại

**Yêu cầu:** Trên Bash, chỉ **liệt kê** một số mục history.

**Đáp án:**

```bash
history 10
```

Hoặc dùng `fc -l -5` để liệt kê một số mục gần đây. Tránh gọi `fc -s` hoặc `!!` chỉ để “xem”, vì các dạng đó có thể thực thi lại lệnh.

### Bài 7 — `!!` có nghĩa gì?

**Đáp án:** Trong Bash tương tác khi history expansion bật, `!!` được thay bằng **lệnh history trước đó**. Nó không phải cú pháp tiêu chuẩn của POSIX script, PowerShell hay CMD. Không thực thi `!!` trong phiên có lệnh nguy hiểm trước đó nếu chưa kiểm tra.

### Bài 8 — Xem bản mở rộng mà chưa chạy

**Yêu cầu:** Nêu một cách xem history expansion trong Bash mà không tự chạy nội dung được mở rộng.

**Đáp án gợi ý:** `history -p '!!'` có thể in bản mở rộng của sự kiện trước mà không chạy nội dung đó; hoặc cú pháp modifier `!!:p` của Bash history expansion có thể in thay vì thực thi. **Cả hai vẫn có thể hiển thị secrets**, và cần history list/setting phù hợp.

### Bài 9 — Vì sao dấu `!` trong chuỗi có thể báo event not found?

**Đáp án:** Bash tương tác có thể bật history expansion, và một chuỗi có `!` có thể được xem là yêu cầu tìm sự kiện lịch sử. Dùng dấu nháy đơn cho literal phù hợp, kiểm tra `histexpand`, hoặc thay cấu hình có chủ đích. Không tự giả định double quotes luôn ngăn history expansion.

### Bài 10 — `HISTSIZE` và `HISTFILESIZE` có giống nhau?

**Đáp án:** Không. `HISTSIZE` giới hạn history list trong **bộ nhớ phiên shell**, còn `HISTFILESIZE` quản lý giới hạn file lịch sử theo cơ chế Bash. Có thể có các chính sách lọc, ghi lúc thoát và timestamp nên số lệnh quan sát được không nhất thiết bằng một trong hai giá trị.

### Bài 11 — Hai tab Bash khác nhau không thấy lệnh mới

Tab A vừa gõ một lệnh, tab B không tìm thấy bằng Ctrl+R.

**Đáp án:** Mỗi tab có thể giữ history list riêng trong bộ nhớ; file chung chưa được ghi/đọc đồng bộ. `histappend` giúp cách ghi nối tiếp khi thoát, nhưng **không tự giải quyết cập nhật thời gian thực**. Cần xem cấu hình `HISTFILE`, chính sách `history -a/-n` và các hạn chế ghi lịch sử trước khi kết luận.

### Bài 12 — Dấu cách đầu dòng có bảo mật password?

Người dùng nghe rằng `HISTCONTROL=ignorespace` làm Bash không lưu lệnh bắt đầu bằng khoảng trắng và định nhập mật khẩu trực tiếp trong command line.

**Đáp án:** Không an toàn. Cơ chế lọc history không bảo vệ khỏi **process arguments, log CI, terminal recording, audit logs, shell trace** hoặc file lịch sử đã được ghi ở nơi khác. Không nhập secret trong command line nếu có cơ chế quản lý credentials phù hợp; nếu lỡ lộ, phải rotate/revoke theo chính sách.

### Bài 13 — `history -c` có xóa mọi dấu vết?

**Đáp án:** Không. Nó xóa history list trong bộ nhớ Bash hiện tại, **không bảo đảm xóa history file hay mọi bản log/audit khác**. Không dùng nó như cách thu hồi secret hoặc xóa dấu vết hoạt động; cần tuân thủ chính sách của hệ thống.

### Bài 14 — Emacs mode và Vi mode khác nhau ở đâu?

**Đáp án:** Emacs mode dùng các tổ hợp như **Ctrl+A/Ctrl+E** để điều khiển con trỏ. Vi mode có **insert mode** và **command mode**; sau Esc có thể dùng `0`, `$`, `h`, `l`, `i`, `a` theo Vi bindings. Trong Bash tương tác có thể chọn `set -o vi` và quay lại `set -o emacs`.

### Bài 15 — Ctrl+A bị chiếm khi dùng GNU Screen

**Đáp án:** Screen thường dùng **Ctrl+A** làm prefix mặc định, nên Bash Readline có thể không nhận được Ctrl+A như lệnh về đầu dòng. Kiểm tra multiplexer/terminal trước khi thay Readline binding; có thể dùng một phím thay thế đã được bind theo keymap thực tế.

### Bài 16 — PowerShell history có một hay hai lớp?

**Đáp án:** PowerShell session engine cung cấp `Get-History`, `Invoke-History`, `Clear-History`; **PSReadLine** là line editor và có thể duy trì lịch sử riêng trên đĩa. `Get-History` không nhất thiết liệt kê mọi mục PSReadLine tìm được từ phiên trước, và `Clear-History` không bảo đảm xóa file history PSReadLine.

### Bài 17 — Xem binding Ctrl+R trong PowerShell

**Yêu cầu:** Bạn cần biết phím tìm lịch sử hiện tại của PSReadLine, không muốn giả định nó giống Bash.

**Đáp án gợi ý:**

```powershell
Get-PSReadLineKeyHandler
Get-PSReadLineOption | Select-Object EditMode, HistorySaveStyle
```

Chỉ dùng khi PSReadLine và các cmdlet này có sẵn; kiểm tra mode/version/host. Những lệnh trên **xem** cấu hình, không gọi lại history command.

### Bài 18 — Lịch sử CMD có giống Bash history file không?

**Đáp án:** Không. CMD trong nhiều host hỗ trợ Up/Down, F7/F8 và `doskey /history` cho history của console, thường **không có** file lưu vĩnh viễn kiểu `~/.bash_history` theo mặc định. Nhưng hệ thống giám sát/terminal khác vẫn có thể ghi log, nên không được coi lịch sử CMD là hoàn toàn riêng tư.

### Bài 19 — Khi nào cần đưa lệnh dài thành script?

Một pipeline nhiều tầng thường phải sửa lại path, option, lệnh `sed` và `awk` trước khi dùng lại.

**Đáp án:** Nếu lệnh trở nên dài, có nhiều nhánh lỗi, cần kiểm thử/đánh giá thay đổi hoặc chạy trong CI, nên đưa thành **script có tham số, quoting, help và mã thoát rõ ràng**, rồi quản lý như code. History chỉ thích hợp để **nhớ và chỉnh sửa nhanh**, không thay thế review, version control hoặc test.

### Bài 20 — Đánh giá một lệnh lịch sử trước khi Enter

Bạn tìm được một lệnh cũ:

```bash
cp -r ./build ./release
```

Lệnh từng dùng trong thư mục khác; hôm nay bạn đang ở một working directory mới.

**Đáp án:** Không nhấn Enter ngay. Kiểm tra `pwd`, nội dung `./build`, trạng thái `./release`, quyền ghi, quy tắc ghi đè của tiện ích và ảnh hưởng khi đích đã tồn tại. Nếu cần thực hiện, cân nhắc đường dẫn tuyệt đối đã xác minh và một phương án kiểm thử an toàn theo chính công cụ đang dùng. Cú pháp nhìn giống cũ **không bảo đảm đích hiện tại giống cũ**.

## 20. Ghi nhớ

- **Chỉnh sửa dòng lệnh và thực thi lệnh là hai giai đoạn khác nhau.** Trong Bash/Readline Emacs mode, Ctrl+A/Ctrl+E di chuyển đầu/cuối; Ctrl+K/Ctrl+U xóa một phần; Ctrl+Y dán lại; Up/Down/Ctrl+R truy tìm history.
- **Phím tắt phụ thuộc shell, line editor và terminal.** Vi mode, tmux/Screen, IDE, SSH/PTY, PSReadLine và CMD có thể xử lý phím khác; kiểm tra bindings thực tế trước khi thay cấu hình.
- **Ctrl+R giúp tìm nhanh, nhưng Enter có thể chạy lại câu lệnh cũ.** Luôn xem lại lệnh, đường dẫn, quoting, redirection và các option có tác dụng phụ trước khi chấp nhận.
- **`history` và `fc -l` giúp quan sát**, còn `!!`, `!prefix`, `fc -s`, `Invoke-History` có thể thực thi lại. Dùng chế độ preview/đọc trước thay vì đoán nội dung một history event.
- **History expansion của Bash khác biến môi trường hay syntax của PowerShell/CMD.** Dấu `!` trong Bash tương tác có thể mang ý nghĩa đặc biệt; dấu nháy và cấu hình `histexpand` cần hiểu rõ.
- **History trong bộ nhớ khác history file.** `HISTFILE`, `HISTSIZE`, `HISTFILESIZE`, `HISTCONTROL`, `HISTIGNORE`, `histappend` và đồng bộ giữa nhiều phiên ảnh hưởng lệnh được lưu/tìm lại, nhưng không tạo audit log đầy đủ.
- **Command history không phải nơi an toàn cho secrets.** Lọc dấu cách đầu dòng hoặc xóa history list không loại bỏ mọi bản sao/log; ưu tiên tránh nhập secret trên command line và xử lý lộ lọt theo chính sách.
- **PowerShell có PSReadLine và `Get-History` riêng; CMD có DOSKEY/console history.** Không áp nguyên phím tắt, cú pháp history hoặc cơ chế lưu của Bash cho nền tảng khác.
- **Lệnh phức tạp cần review và test** hơn là chạy lại từ history vô điều kiện; khi trở thành quy trình lặp lại, đóng gói thành script có tham số, hợp đồng stdout/stderr và mã thoát rõ ràng.
