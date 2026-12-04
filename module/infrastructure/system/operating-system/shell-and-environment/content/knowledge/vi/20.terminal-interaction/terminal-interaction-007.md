# Prompt và thông tin trạng thái phiên

Trong một terminal, dòng chữ như `alice@devbox:~/project$` có vẻ chỉ là lời mời gõ lệnh. Trên thực tế, **prompt** là nơi shell có thể hiển thị một số thông tin về **phiên đang hoạt động**: người dùng, máy chủ, thư mục hiện tại, nhánh Git, môi trường Python, mã thoát lệnh trước hoặc dấu hiệu đang ở máy từ xa. Một prompt được thiết kế tốt giúp người vận hành biết **mình đang ở đâu và lệnh tiếp theo sẽ chạy trong ngữ cảnh nào**; một prompt thiết kế kém có thể hiển thị sai, làm lộ bí mật, tốn thời gian hoặc khiến lệnh bị hiểu nhầm.

Bài thuộc chương **Tương tác terminal** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là đọc và cấu hình prompt trong Bash và PowerShell, phân biệt prompt với shell, terminal và trạng thái phiên, nhận biết giới hạn của thông tin hiển thị, đồng thời tạo cấu hình dễ kiểm tra cho việc dùng đường dẫn, `PATH`, môi trường và tự động hóa an toàn. Bài cũng chỉ rõ những điểm không tương đương ở POSIX `sh`, Zsh, Fish và CMD.

> **Nguyên tắc:** Prompt là **giao diện phản ánh trạng thái**, không phải nguồn chân lý bảo mật. Dòng `prod`, `root` hay `git:main` trên màn hình không tự chứng minh quyền, môi trường, tài khoản hoặc phiên bản đang đúng; khi thao tác quan trọng, hãy kiểm tra trực tiếp bằng công cụ có thẩm quyền.

## 1. Prompt là gì? Ai tạo ra nó?

Hãy tách các thành phần trong một buổi làm việc dòng lệnh:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Terminal / terminal emulator** | Hiển thị ký tự, màu sắc; nhận phím bấm; có thể quản lý tab và PTY | GNOME Terminal, Windows Terminal, iTerm2 |
| **Shell** | Phân tích lệnh, mở rộng biến, thực thi chương trình và thường tạo prompt | Bash, Zsh, Fish, PowerShell |
| **Prompt** | Nội dung shell in ra để mời người dùng nhập lệnh | `user@host:~$`, `PS C:\Work>` |
| **Current working directory** | Thư mục hiện tại làm cơ sở cho đường dẫn tương đối | `/home/user/project`, `C:\Work` |
| **Environment/session state** | Biến, tùy chọn shell, trạng thái gần nhất, context của công cụ | `PATH`, `VIRTUAL_ENV`, exit status |
| **Ứng dụng được gọi** | Chạy công việc và ghi stdout/stderr; có thể có prompt riêng | `ssh`, `python`, `psql` |

Prompt thông thường được **shell tương tác** quyết định. Terminal emulator hiển thị ký tự do shell gửi tới, có thể diễn giải **escape sequence** để đổi màu, đổi tiêu đề tab hoặc di chuyển con trỏ. Một prompt có màu trong terminal không có nghĩa terminal đang hiểu Bash; nó chỉ đang hiển thị lệnh điều khiển terminal mà shell/plugin gửi tới.

### 1.1. Phân tích một ví dụ

```text
alice@build-01:~/repo (main) [exit:0] $
│     │          │     │      │      └── ký hiệu prompt
│     │          │     │      └───────── trạng thái lệnh gần trước
│     │          │     └──────────────── nhánh Git (nếu cấu hình có)
│     │          └────────────────────── thư mục đang làm việc
│     └───────────────────────────────── tên máy hiển thị
└─────────────────────────────────────── tên người dùng hiển thị
```

Đây là **ví dụ minh họa**, không phải cú pháp chung của mọi shell. Mỗi phần có thể do shell, profile hoặc chương trình tạo prompt dựng lên. Dấu `$` thường biểu thị phiên người dùng thông thường trong nhiều prompt Unix, nhưng **không phải một phép xác minh quyền**.

### 1.2. Prompt không nhất thiết có mặt trong mọi shell

Shell thường hiển thị prompt khi chạy **tương tác**. Một script chạy từ cron/CI/container hoặc khi stdout không gắn terminal thường không cần prompt. Những trường hợp:

```bash
bash ./build.sh
bash -c 'printf "hello\n"'
cat ./commands.txt | bash
```

không phải phiên gõ lệnh tương tác thông thường. Việc ép prompt in ra trong pipeline/log có thể làm hỏng dữ liệu mà chương trình khác cần đọc.

## 2. Prompt có thể phản ánh những gì của phiên?

Các thành phần thường có ích:

| Thông tin | Giá trị thực tế | Giới hạn |
| --- | --- | --- |
| Người dùng | Nhắc bạn đang thao tác bằng tài khoản nào | Tên trong prompt có thể hardcode hoặc giả mạo |
| Hostname | Giảm nhầm lẫn giữa máy local/remote | Hostname không xác thực máy chủ |
| Thư mục hiện tại | Nhận biết nơi path tương đối được giải quyết | Có thể rút gọn hoặc bị che |
| Git branch | Biết checkout/repository hiện hành | Có thể detached, stale hoặc repository không tin cậy |
| Virtual environment | Nhắc Python/Conda env đang kích hoạt | Tên env không bảo đảm executable sẽ được chọn |
| Context cloud/Kubernetes | Giảm nguy cơ thao tác nhầm môi trường | Context text không xác nhận tài khoản/quyền thực |
| Exit status | Phát hiện lệnh trước trả nonzero | Một command phụ của prompt có thể làm sai thông tin nếu viết không đúng |
| Time/duration | Theo dõi thời điểm hoặc lệnh lâu | Chạy tính toán ở mỗi prompt có overhead |
| Shell mode | Nhận biết SSH, container, root, vi-mode | Heuristic và biến môi trường có thể sai |

**Chọn tối thiểu những thông tin phục vụ quyết định tiếp theo.** Prompt rất dài dễ làm mất tập trung, chiếm nhiều cột và làm khả năng đọc câu lệnh suy giảm. Với môi trường production, dấu hiệu cảnh báo rõ có giá trị, nhưng vẫn cần **xác thực context bằng lệnh thực** trước hành động nguy hiểm.

## 3. “Trạng thái phiên” không phải một biến duy nhất

Một phiên shell là tổng hợp nhiều lớp:

- **Trạng thái shell:** biến không export, hàm, alias, tùy chọn shell, history, job.
- **Environment của process:** `PATH`, locale, các biến export cho chương trình con.
- **Thông tin hệ thống:** user hiệu lực, nhóm, hostname, quyền, mount.
- **Trạng thái ứng dụng:** working tree Git, active venv, Kubernetes context, AWS profile.
- **Trạng thái terminal:** kích thước, khả năng màu, tab/title, chế độ input.

Một prompt có thể hiển thị giá trị từ **nhiều lớp**, nhưng không phải các giá trị đó luôn nhất quán. Ví dụ nhãn `(venv)` còn trên prompt sau khi `PATH` bị đổi, hoặc nhánh Git thay khi ứng dụng khác checkout.

### 3.1. Thông tin cần đối chiếu bằng lệnh

Trên Bash/Linux/macOS, tùy hệ thống:

```bash
id
pwd
printf 'PWD=%s\n' "$PWD"
printf 'PATH=%s\n' "$PATH"
command -v python
git status --short --branch
```

`git status` chỉ có ý nghĩa khi đang trong Git repository; các lệnh khác cũng có thể báo lỗi theo môi trường. Trên PowerShell:

```powershell
whoami
Get-Location
$env:PATH
Get-Command python -ErrorAction SilentlyContinue
```

Khi prompt và kết quả kiểm tra mâu thuẫn, **điều tra context đang dùng** thay vì chỉ sửa nhãn để chúng trông khớp.

## 4. Bash: các biến prompt cơ bản

Bash cung cấp một số biến/điểm mở rộng liên quan prompt:

| Biến / cơ chế | Dùng khi nào? | Mô tả |
| --- | --- | --- |
| `PS1` | Prompt chính của shell tương tác | Hiển thị trước mỗi lệnh khi shell sẵn sàng nhập |
| `PS2` | Prompt phụ khi cần tiếp tục câu lệnh | Ví dụ sau dấu nháy chưa đóng hoặc cấu trúc chưa hoàn tất |
| `PS3` | Prompt cho builtin `select` của Bash | Thường dùng để hỏi lựa chọn |
| `PS4` | Prefix khi shell in trace `set -x` | Không phải prompt nhập lệnh bình thường |
| `PROMPT_COMMAND` | Chạy lệnh trước khi Bash hiển thị prompt chính | Có thể thu trạng thái, cập nhật nhãn hoặc tạo tác động phụ |
| `promptvars` (`shopt`) | Điều khiển mở rộng tham số/lệnh trong prompt | Ảnh hưởng cách một `PS1` động được tính |

Những tên biến này **không bảo đảm cùng hành vi trên mọi shell**. Chẳng hạn cú pháp `\u` hay `\w` dưới đây là cách Bash diễn giải prompt escape, không phải quy ước bắt buộc của POSIX `sh`.

### 4.1. Kiểm tra nhanh trong Bash tương tác

```bash
printf 'PS1=%q\n' "$PS1"
printf 'PS2=%q\n' "$PS2"
printf 'PS3=%q\n' "$PS3"
printf 'PS4=%q\n' "$PS4"
shopt promptvars
```

`%q` là format thuộc Bash, dùng để hiển thị một biểu diễn có escape thuận tiện khi debug; không phải lệnh mã hóa dữ liệu cho mọi loại shell. Nếu một biến chưa được đặt, phép mở rộng trực tiếp dưới `set -u` có thể cần dạng mặc định như `"${PS1-}"`.

### 4.2. Đổi prompt tạm trong đúng phiên hiện tại

```bash
PS1='demo:\w\$ '
```

Khi thực thi trong **Bash tương tác**, prompt tiếp theo thường hiển thị thư mục theo quy tắc `\w` và ký hiệu prompt `\$`. Nếu chạy đoạn này bằng `bash script.sh`, thay đổi xảy ra trong Bash con rồi mất khi script kết thúc; nó không tự cập nhật terminal đang chờ của shell cha.

**Thực hành:** Đừng vội ghi đè `PS1` trong `~/.bashrc` của phiên đang dùng để làm việc quan trọng. Thử mẫu trong shell tương tác dùng để thực hành, ghi lại `PS1` cũ trước khi thay và hiểu có framework prompt nào đang quản lý nó hay không.

## 5. Bash: ký hiệu escape phổ biến trong `PS1`

Bash phân tích các **prompt escape** bắt đầu bằng dấu backslash khi hiển thị `PS1`. Một số escape hữu ích:

| Ký hiệu Bash | Nội dung thường hiển thị |
| --- | --- |
| `\u` | Tên user hiện hành |
| `\h` | Hostname tới dấu chấm đầu tiên |
| `\H` | Hostname đầy đủ theo Bash |
| `\w` | Current working directory; phần HOME có thể được biểu diễn bằng `~` |
| `\W` | Thành phần cuối của current working directory |
| `\s` | Tên shell cơ sở |
| `\v` | Phiên bản Bash dạng rút gọn |
| `\V` | Phiên bản Bash có thêm cấp phát hành |
| `\t` | Giờ theo định dạng 24 giờ `HH:MM:SS` |
| `\T` | Giờ theo định dạng 12 giờ `HH:MM:SS` |
| `\A` | Giờ dạng `HH:MM` |
| `\@` | Giờ dạng 12 giờ với AM/PM |
| `\d` | Ngày theo dạng mà Bash quy định |
| `\D{format}` | Thời gian qua format áp dụng bởi `strftime`, trên hệ/Bash hỗ trợ |
| `\n` | Newline trong prompt |
| `\r` | Carriage return |
| `\j` | Số job shell hiện quản lý |
| `\!` | Số thứ tự history của lệnh |
| `\#` | Số thứ tự lệnh của phiên shell |
| `\$` | Thường hiện `#` nếu effective UID là 0; khác đi hiện `$` |
| `\\` | Một dấu backslash literal |
| `\e` | Ký tự ESC, dùng cho ANSI escape trên terminal hỗ trợ |
| `\[` và `\]` | Đánh dấu bắt đầu/kết thúc đoạn **không chiếm cột hiển thị** cho readline Bash |

Một vài ký hiệu nhạy với shell version, hệ điều hành và chế độ tương tác; không dùng bảng này làm tiêu chuẩn chung cho Zsh, Fish hay PowerShell.

### 5.1. Mẫu prompt một dòng tối giản

```bash
PS1='[\u@\h \w]\$ '
```

Ví dụ nếu user là `alice`, host `build01` và PWD là `/home/alice/project`:

```text
[alice@build01 ~/project]$␠
```

Ký hiệu `␠` trong hình minh họa đại diện cho **một dấu cách cuối prompt** để tách nhãn khỏi lệnh người dùng gõ; bản thân ký hiệu `␠` không phải một phần của prompt thực tế. Mã trên đặt **hằng chuỗi `PS1`** bằng dấu nháy đơn để Bash không mở rộng biến hoặc command substitution **ngay lúc gán**.

### 5.2. Mẫu gọn hơn cho màn hình hẹp

```bash
PS1='\u:\W\$ '
```

`\W` chỉ hiển thị basename của thư mục. Điều này tiết kiệm cột nhưng có thể tạo **hai prompt trông giống nhau ở những repo khác nhau có cùng tên thư mục**. Khi thao tác quan trọng, kiểm tra đầy đủ bằng `pwd`.

### 5.3. Prompt hai dòng để lệnh dễ đọc

```bash
PS1='\u@\h:\w\n\$ '
```

Kết quả minh họa:

```text
alice@build01:~/project
$ whoami
alice
```

Prompt hai dòng giúp câu lệnh dài có nhiều không gian, nhưng trong màn hình log hoặc ảnh chụp, nên nhớ nhãn và lệnh **nằm ở hai dòng khác nhau**.

## 6. Vì sao quote khi cấu hình `PS1` rất quan trọng?

Câu gán:

```bash
PS1='[\u@\h \w]\$ '
```

khác rõ rệt với:

```bash
PS1="[$USER@$HOSTNAME $PWD]$ "
```

Dạng dùng nháy kép có thể làm `$USER`, `$HOSTNAME`, `$PWD` được mở rộng **ngay khi thực hiện phép gán**, khiến prompt bị “đóng băng” ở giá trị lúc đó. Sau một lệnh `cd`, nhãn thư mục có thể không đổi.

Ngược lại, chuỗi literal có `\w` được Bash diễn giải **mỗi khi render prompt**, vì vậy thường cập nhật theo PWD mới.

### 6.1. Phân biệt ba thời điểm

1. **Thời điểm gán:** Shell phân tích câu lệnh `PS1=...` và áp dụng quoting.
2. **Thời điểm in prompt:** Bash xử lý các escape như `\w`, `\u`, `\n`.
3. **Thời điểm mở rộng thứ cấp:** Nếu `promptvars` bật, Bash có thể mở rộng tham số, command substitution và arithmetic expansion trên chuỗi prompt đã xử lý theo quy tắc của Bash.

Sự tồn tại của bước thứ ba làm cho `PS1` động rất linh hoạt, nhưng cũng là nguồn **lỗi hiệu năng và an toàn**, nhất là khi bạn ghép dữ liệu chưa tin cậy thành **mã prompt**.

### 6.2. `$PWD` và `\w` không hoàn toàn giống nhau

`$PWD` là giá trị biến shell hiện tại; `\w` được Bash dựng cho prompt theo cơ chế riêng, thường có quy tắc rút gọn HOME thành `~`. Nếu bạn đặt `PS1` bằng nháy kép rồi dùng `$PWD`, nó thường là **snapshot**, không còn cập nhật.

Không xem giá trị PWD in trên prompt là bằng chứng filesystem không đổi giữa lúc nhìn prompt và khi câu lệnh chạy. Một chương trình, hook hoặc automation có thể thay directory sau khi prompt được hiển thị.

## 7. `PS2`: prompt tiếp tục câu lệnh chưa hoàn chỉnh

Nếu người dùng gõ một câu lệnh còn thiếu dấu nháy hoặc cấu trúc, Bash thường hiển thị **secondary prompt**, do `PS2` quyết định.

Ví dụ:

```bash
PS2='continue> '
```

Trong phiên tương tác, người học gõ:

```text
$ printf '%s\n' "hello
continue> world"
hello
world
```

Trong ví dụ, newline là **một phần chuỗi bên trong dấu nháy**, không phải hai lệnh độc lập; Bash chỉ hoàn tất phân tích khi dấu nháy được đóng. Một `PS2` rõ ràng giúp phân biệt “shell đang đợi phần tiếp theo” với “lệnh đã thực thi xong”.

### 7.1. Các tình huống làm xuất hiện `PS2`

- Chuỗi có dấu `'` hoặc `"` chưa đóng.
- Cấu trúc `if ... then`, `for ... do` hoặc khối lệnh còn thiếu `fi`/`done`.
- Dấu nối dòng hoặc biểu thức pipeline chưa đầy đủ.
- Đầu vào multiline đang cần thêm cú pháp để hoàn tất.

**Nếu bất ngờ mắc kẹt ở `PS2`**, kiểm tra lệnh đang gõ; thường có thể dùng Ctrl+C để hủy dòng lệnh hiện tại trong shell tương tác. Đừng vội gõ một lệnh quản trị mới ở secondary prompt: nó có thể bị ghép thành **một phần của lệnh trước chưa hoàn tất**.

## 8. `PS3` cho `select` và `PS4` cho trace

`PS3` không phải prompt chính. Trong Bash, builtin `select` thường dùng nó để yêu cầu người dùng chọn phần tử.

```bash
PS3='Chọn môi trường demo (số): '

select option in dev stage quit; do
  printf 'Selected: %s\n' "$option"
  break
done
```

Nếu chạy trong shell tương tác, hãy dùng dữ liệu thử nghiệm. `select` có thể đọc stdin và chờ người dùng; không nên nhúng trực tiếp vào pipeline/CI không tương tác nếu chưa có chiến lược cung cấp input.

### 8.1. `PS4` và `set -x`

Trong Bash:

```bash
PS4='+trace: '
set -x
printf 'example\n'
set +x
```

Khi `set -x` bật, trace thường xuất hiện trên stderr với prefix từ `PS4`. Đây **không** phải prompt yêu cầu nhập tiếp, mà là nhãn chẩn đoán lệnh đang được chạy.

**Bảo mật:** Trace có thể in các biến, đường dẫn, token hoặc đối số đã được mở rộng. Đừng bật xtrace dài hạn trong CI với secret. Với script dùng cho người khác, cần biết `PS4` của Bash còn có hành vi expansion và có thể được đánh giá khi xtrace chạy; không đưa dữ liệu chưa tin cậy vào biểu thức `PS4`.

## 9. ANSI escape và màu sắc trong prompt

Một terminal emulator có thể hiểu **ANSI SGR sequences** để đổi màu chữ/nền. Mẫu Bash:

```bash
PS1='\[\e[32m\]\u@\h\[\e[0m\]:\w\$ '
```

Ở đây:

- `\e[32m`: yêu cầu màu chữ xanh lá theo cách diễn giải SGR phổ biến.
- `\e[0m`: yêu cầu reset thuộc tính hiển thị.
- `\[` và `\]`: đánh dấu đoạn điều khiển **không chiếm chiều rộng** với Bash Readline.
- `\u@\h` và `\w`: phần văn bản hữu hình có số cột hiển thị.

### 9.1. Tại sao thiếu `\[ ... \]` có thể làm hỏng dòng nhập?

Readline cần tính đúng **chiều rộng prompt** để biết nơi con trỏ đang ở. Nếu các byte điều khiển màu bị tính nhầm như ký tự hữu hình, bạn có thể gặp:

- Con trỏ nhảy sang sai cột khi dùng phím mũi tên.
- Lệnh dài tự xuống dòng sai vị trí.
- Xóa/ghi lại lệnh không đúng sau khi cuộn lịch sử.
- Nội dung cũ còn sót trên màn hình.

Vì thế, đối với Bash prompt, các chuỗi escape **không hiển thị** phải được đánh dấu chính xác bằng `\[$...\]` theo quy tắc shell (đúng cú pháp là `\[.. \]` với nội dung bên trong), không phải chỉ thêm mã ANSI rồi hy vọng terminal xử lý.

### 9.2. Dấu cách, Unicode và độ rộng ký tự

Ngay cả khi đánh dấu escape màu đúng, những ký tự như emoji, combining marks hoặc ký tự có **độ rộng 2 cột** có thể được render khác nhau theo terminal, font và locale. Nếu bạn gặp lỗi con trỏ trên terminal cũ/SSH, thử **prompt không màu bằng ASCII** trước để cô lập nguyên nhân.

Terminal `dumb`, log không có TTY và một số console không hỗ trợ đầy đủ ANSI. Không in mã màu bừa bãi vào pipeline có máy đọc kết quả; kiểm tra điều kiện tương tác và khả năng terminal khi bật theme phức tạp.

### 9.3. Màu sắc không thay thế nhãn văn bản

Ví dụ nên có cả chữ `PROD` hoặc `STAGE` thay vì chỉ đổi màu đỏ/xanh. Màu có thể bị vô hiệu hóa, người xem có khả năng phân biệt màu khác nhau hoặc nội dung được sao chép sang log không còn màu. Nhãn rõ giúp giảm phụ thuộc vào giao diện đồ họa.

## 10. Prompt báo trạng thái lệnh trước: vì sao `$?` rất dễ bị ghi đè?

Trong Bash, `$?` giữ **mã hoàn tất của lệnh hoặc pipeline gần nhất** theo quy tắc shell. Ví dụ:

```bash
false
printf 'Last status: %s\n' "$?"
```

Ở đây `false` thường trả `1` và `printf` in `1`. Tuy nhiên sau khi `printf` chạy thành công, `$?` lại thường là `0`. Đây là lý do một prompt muốn báo “lệnh trước thất bại” phải **thu trạng thái đúng thời điểm**, trước khi chạy các lệnh phụ phục vụ prompt.

### 10.1. `PROMPT_COMMAND` chạy trước khi Bash hiển thị `PS1`

Trong Bash tương tác, `PROMPT_COMMAND` có thể chứa một lệnh hoặc danh sách lệnh Bash được thực thi **trước khi prompt chính được hiển thị**. Với Bash hỗ trợ mảng `PROMPT_COMMAND`, các phần tử cũng có thể được thực thi lần lượt theo quy tắc phiên bản.

Mẫu thử tối giản **trong một Bash tương tác riêng**, không dùng cho phiên đã có framework prompt:

```bash
PROMPT_COMMAND='__demo_last_status=$?'
PS1='[exit:${__demo_last_status}] \u@\h:\W\$ '
```

Để các tham chiếu như `${__demo_last_status}` trong `PS1` được mở rộng lúc render, Bash cần cơ chế `promptvars` phù hợp; trên nhiều phiên tương tác Bash nó bật mặc định. Bạn có thể kiểm tra bằng:

```bash
shopt promptvars
```

Giải thích thứ tự:

1. Người dùng chạy `false`, shell có status `1`.
2. Bash chuẩn bị prompt và chạy `PROMPT_COMMAND`.
3. Lệnh gán đầu tiên ghi status thành `__demo_last_status`.
4. Khi Bash hiển thị `PS1` và mở rộng biến theo cấu hình, prompt có thể hiện `exit:1`.
5. Nếu `PROMPT_COMMAND` chạy `git`, `date` hoặc `printf` **trước khi thu `$?`**, status được hiển thị có thể thuộc **lệnh phụ**, không phải lệnh của người dùng.

**Cảnh báo:** Gán `PROMPT_COMMAND` như trên sẽ **thay thế** cấu hình đã có. Nó chỉ là bài thực hành trong shell demo. Ở máy đang dùng prompt framework, hãy tìm điểm mở rộng được framework hỗ trợ thay vì ghi đè hook tùy ý.

### 10.2. Mẫu không phụ thuộc vào `promptvars` để hiển thị status

Có thể dựng lại phần prompt trong hook, chèn **mã số đã thu** tại thời điểm cập nhật:

```bash
__demo_before_prompt() {
  __demo_last_status=$?
  PS1="[exit:${__demo_last_status}]"'\u@\h:\W\$ '
}

PROMPT_COMMAND=__demo_before_prompt
```

`PS1` kết hợp một đoạn được mở rộng khi gán (mã số) với một đoạn single-quoted chứa các **Bash prompt escapes**. Cách này không yêu cầu đưa tên biến `__demo_last_status` vào bản prompt để mở rộng thứ cấp, nhưng vẫn có thể xung đột với hook khác và vẫn dùng `\W` trong prompt.

**Chỉ dùng như demo**: nếu `PROMPT_COMMAND` trước đó chứa công việc khác, việc thay nó có thể mất cập nhật history, cwd, framework hoặc telemetry. Trong môi trường production, nên tổ chức hook theo cấu trúc do framework/shell phiên bản đích hỗ trợ và xác định thứ tự thu exit status.

### 10.3. Mã thoát cuối pipeline không phải trạng thái của mọi stage

```bash
false | true
printf 'pipeline_status=%s\n' "$?"
```

Theo Bash mặc định, mã pipeline thường là mã của stage cuối, nên có thể in `0` dù `false` thất bại. Nếu `set -o pipefail` bật, quy tắc khác. Prompt báo “exit:0” chỉ phản ánh **mã mà shell lưu cho lệnh/pipeline vừa chạy**, không tự phân tích kết quả từng stage.

Nếu muốn chẩn đoán pipeline trong script, dùng `PIPESTATUS` của Bash hoặc quản lý mã các chương trình theo yêu cầu. Prompt thông thường không phải nơi đủ thông tin cho mọi bước nội bộ.

## 11. `PROMPT_COMMAND` không phải nơi thích hợp cho tác vụ nặng

Hook prompt được gọi **thường xuyên**, ngay cả khi người dùng chỉ vừa chạy `pwd` hoặc nhấn Enter. Nếu nó thực thi nhiều process hoặc quét repository lớn, mỗi lần prompt xuất hiện đều bị chậm.

Những thao tác có thể tốn chi phí:

- `git status` trong repo lớn, có nhiều file hoặc trên network filesystem.
- Truy vấn cloud credential, Kubernetes API hoặc network.
- Đọc dữ liệu cấu hình lớn ở mỗi dòng lệnh.
- Khởi động Python/Node chỉ để lấy một nhãn.
- Thực thi hook phụ có lock hoặc timeout lâu.

### 11.1. Một phép đo đơn giản

Trong Bash:

```bash
time git status --short
```

Thời gian của một lần gọi chỉ là **mẫu thử**: filesystem cache, số file, tình trạng repo và mạng có thể thay đổi. Nếu một công cụ prompt gọi phép tính này mỗi lần, độ trễ nhỏ cũng tích lũy thành trải nghiệm chậm.

### 11.2. Mẫu thiết kế giúp prompt đáp ứng nhanh

1. Bắt đầu từ `\u`, `\h`, `\W` hoặc dữ liệu đã sẵn có trong shell.
2. Chỉ tính trạng thái Git **khi thật sự ở trong repository**, không quét toàn bộ filesystem.
3. Dùng cache có invalidation hợp lý khi cần hiển thị thông tin nặng.
4. Tắt truy vấn network hoặc đặt timeout.
5. Không in log/progress của hook vào stdout của prompt.
6. Khi hook lỗi, hiển thị nhãn ngắn như `?` hoặc bỏ nhãn, **không khóa terminal**.
7. Dùng công cụ prompt phổ biến nếu phù hợp, nhưng hiểu nó đang chạy lệnh gì và với quyền nào.

**Nguyên tắc:** Prompt nên đủ nhanh để người dùng không phải đợi sau mỗi câu lệnh. Thông tin chưa thể tính an toàn thì thà **không hiển thị** còn hơn gây trễ hoặc cung cấp nhãn sai.

## 12. Git branch trong prompt: dữ liệu bổ sung chứ không phải định danh tin cậy

Một nhánh Git giúp giảm thao tác nhầm giữa các nhánh, nhưng repo có thể:

- Không tồn tại tại current directory.
- Ở trạng thái **detached HEAD**.
- Có tên branch dài hoặc chứa ký tự khó hiển thị.
- Thay đổi branch từ một terminal/process khác.
- Có worktree hoặc repository đặt trên filesystem chậm.
- Chứa metadata không đáng tin đối với lệnh prompt tự chạy.

### 12.1. Lấy tên branch để quan sát

Trong repo Git:

```bash
git symbolic-ref --quiet --short HEAD
```

Nếu HEAD trỏ tới một branch, lệnh thường in tên ngắn. Nếu HEAD detached, nó có thể trả mã nonzero. Một nhãn branch không xác nhận working tree sạch hay commit có được push chưa.

### 12.2. Hàm minh họa hiển thị branch khi có

```bash
__demo_git_segment() {
  local branch
  branch=$(git symbolic-ref --quiet --short HEAD 2>/dev/null) || return 0
  printf ' git:%s' "$branch"
}

PS1='[\u@\h \W]$(__demo_git_segment)\$ '
```

Mẫu yêu cầu **Bash tương tác với `promptvars` bật** để command substitution trong `PS1` được thực thi. Nếu không ở trên branch, hàm bỏ qua nhãn. `git` vẫn chạy khi prompt render, nên **có overhead**. Hàm không tự kiểm tra branch có chứa control characters hoặc chuỗi lạ; **không coi đây là bộ render hardened cho repository chưa tin cậy**.

### 12.3. Tại sao không ghép thẳng dữ liệu Git vào chuỗi mã `PS1`?

Tránh mẫu:

```bash
# KHÔNG KHUYẾN KHÍCH với branch name không tin cậy:
# branch=$(git symbolic-ref --short HEAD)
# PS1="($branch) \w\$ "
```

Với Bash có mở rộng thứ cấp trên prompt, dữ liệu ngoại lai như tên nhánh hoặc tên thư mục **có thể tương tác với cú pháp expansion của prompt** nếu được đưa vào chuỗi prompt theo cách không an toàn. Dữ liệu cũng có thể chứa ký tự điều khiển làm thay đổi hiển thị terminal.

Không dùng `eval` hoặc nối dữ liệu Git vào một snippet shell phải thực thi. Ưu tiên giao diện prompt có xử lý **data vs code** rõ ràng, escape ký tự điều khiển và có cơ chế không cho dữ liệu chưa tin cậy trở thành biểu thức shell.

## 13. Tên thư mục, branch và text của người khác là đầu vào chưa tin cậy

Ngay cả khi không dùng Git, current directory có thể được đặt tên bởi người khác. Ví dụ một repository download về có thư mục chứa dấu `$`, dấu ngoặc hoặc ký tự điều khiển.

Một prompt có chức năng:

```bash
PS1='\w\$ '
```

thường rất tiện, nhưng khi Bash làm bước **giải mã prompt escape rồi mở rộng tham số/lệnh** theo tùy chọn `promptvars`, việc dữ liệu từ đường dẫn được đưa qua các bước phân tích có thể tạo rủi ro injection trong những cấu hình/phiên bản nhất định.

### 13.1. Tách hiển thị khỏi thực thi

- Đừng tạo mã shell bằng cách nối tên directory hoặc branch vào `PROMPT_COMMAND`.
- Không `eval` giá trị được dựng từ repo, hostname, SSH metadata hoặc output một chương trình bên ngoài.
- Đừng giả định chuỗi có dấu quote khi in ra terminal đã được “làm sạch” các ký tự điều khiển.
- Với prompt nhạy cảm, cân nhắc **tắt `promptvars` trong Bash** nếu thiết kế không cần mở rộng thứ cấp, và giữ dynamic data trong API xử lý dữ liệu đúng cách.
- Tránh chạy script/hook của repository chưa tin cậy chỉ để lấy nhãn.
- Với plugin prompt bên ngoài, xem chính sách thực thi, version và cấu hình của nó trước khi dùng.

`shopt -u promptvars` thay đổi cách mở rộng `PS1`, vì vậy **cũng có thể vô hiệu hóa các đoạn `$()`/`${var}` mà theme đang dựa vào**. Đừng áp dụng bừa bãi trên shell đang dùng; thử trong phiên demo rồi kiểm tra cả tính đúng lẫn hiệu năng.

### 13.2. Ký tự điều khiển trong prompt có thể gây hiểu nhầm

Ngoài màu ANSI, terminal còn có những escape sequence điều khiển title, clipboard hoặc trình bày khác tùy emulator. Nếu một nhãn không tin cậy được in thẳng không lọc, nó có thể **làm thay đổi hiển thị** hoặc gây khó khăn khi copy log. Một prompt bảo mật cần **sanitize/encode dữ liệu hiển thị**, không chỉ quote tham số shell.

**Điểm cần nhớ:** Prompt là phần code chạy tự động nhiều lần với **quyền của người dùng shell**. Xem cấu hình prompt giống như mã ứng dụng thật, nhất là khi kết hợp network, Git và môi trường nhiều tài khoản.

## 14. PowerShell: prompt là một hàm, không phải `PS1` của Bash

Trong PowerShell, nội dung prompt thường được tạo bởi **hàm `prompt`** trong session. Đây là khác biệt quan trọng: không thể lấy một chuỗi `PS1='\\u@\\h...'` của Bash rồi gán thẳng sang PowerShell để kỳ vọng cùng kết quả.

Xem định nghĩa prompt hiện có:

```powershell
Get-Command prompt -CommandType Function
(Get-Command prompt -CommandType Function).Definition
```

Nếu chưa có hàm do người dùng tùy biến, PowerShell/host có thể dùng prompt mặc định; mô hình host và cấu hình profile còn ảnh hưởng những gì xuất hiện.

### 14.1. Một hàm prompt tối giản

Trong **một phiên PowerShell thử nghiệm**:

```powershell
function prompt {
    $locationText = (Get-Location).Path
    return "PS $locationText> "
}
```

PowerShell gọi hàm `prompt` khi chuẩn bị hiển thị prompt của nó. Kết quả trả về thường là chuỗi cần hiển thị. Nếu bạn gọi lệnh `Set-Location` sang thư mục khác, lần render sau sẽ lấy địa điểm mới.

### 14.2. `Get-Location` không luôn tương đương filesystem path

PowerShell có khái niệm **provider**. Một location có thể là filesystem (`C:\Work`) hoặc một provider path như registry (`HKCU:\...` trên Windows). Vì vậy:

```powershell
$location = Get-Location
$location.Path
$location.Provider.Name
```

giúp hiểu context PowerShell đang sử dụng. Đừng giả định mọi `$PWD.Path` là một đường dẫn file có thể dùng trực tiếp cho ứng dụng native. Nếu cần filesystem path thực sự, xác minh provider và cách chuyển đổi đường dẫn.

### 14.3. Nhận trạng thái lệnh trước trong PowerShell

PowerShell có:

- `$?`: giá trị Boolean biểu thị thành công/thất bại của phép thao tác gần nhất theo ngữ nghĩa PowerShell.
- `$LASTEXITCODE`: mã thoát của **chương trình native** gần đây nhất được PowerShell ghi nhận; có thể không đổi sau khi một cmdlet chạy thành công.

Khi thiết kế prompt, thu `$?` **ngay đầu hàm**:

```powershell
function prompt {
    $previousSucceeded = $?

    $state = if ($previousSucceeded) { 'OK' } else { 'ERR' }
    $locationText = (Get-Location).Path

    return "[$state] PS $locationText> "
}
```

Nếu gọi `Get-Location` trước rồi mới đọc `$?`, giá trị có thể phản ánh việc lấy location, không phải lệnh người dùng vừa chạy.

**Không dùng `$LASTEXITCODE` như phép thay thế cho `$?` trong mọi trường hợp**: cmdlet và function PowerShell không nhất thiết đặt nó; giá trị có thể cũ. Ví dụ `Get-Item` thất bại rồi một lệnh native trước đó vẫn còn `$LASTEXITCODE=0` thì prompt chỉ nhìn mã native sẽ gây hiểu nhầm.

### 14.4. So sánh với Bash

| Mục tiêu | Bash | PowerShell |
| --- | --- | --- |
| Nội dung prompt chính | Biến `PS1` và các escape của Bash | Hàm `prompt` |
| Cập nhật trước prompt | `PROMPT_COMMAND`, framework hook | Mã trong hàm `prompt`, framework integration |
| Thư mục | `\w`/`\W` hoặc `$PWD` | `Get-Location`, `$PWD` |
| Kết quả thao tác trước | `$?` là mã số theo shell | `$?` là Boolean success |
| Mã chương trình native | Thường có trong `$?` nếu vừa chạy native | `$LASTEXITCODE` |
| Chỉnh màu | ANSI SGR với marker của Readline | Host/VT sequences, `$PSStyle` trên phiên hỗ trợ |
| Sửa giao diện nhập | Readline/Bash config | PSReadLine, host config |

## 15. PowerShell prompt không phải nơi gọi lệnh tùy ý từ dữ liệu

Một hàm prompt có thể thực hiện bất kỳ lệnh PowerShell nào theo quyền của session đó:

```powershell
function prompt {
    # Ví dụ tốt: chỉ lấy thông tin cần thiết.
    $name = (Get-Location).Path
    "PS $name> "
}
```

Nhưng nếu thay phần thân bằng `Invoke-RestMethod` gọi network ở mỗi prompt hoặc `Invoke-Expression` trên tên nhánh Git, bạn đã biến **mỗi lần người dùng nhập lệnh** thành một lần có thể thực thi mã và gây tác động bên ngoài.

### 15.1. Không dùng `Invoke-Expression` để render label

```powershell
# CỐ TÌNH KHÔNG CHẠY:
# Invoke-Expression $repositoryName
```

`Invoke-Expression` phân tích chuỗi thành mã PowerShell; một tên repo/context nên là **dữ liệu hiển thị**, không phải script. Dùng phép ghép chuỗi hoặc format an toàn rồi xử lý ký tự điều khiển trước khi in.

### 15.2. Mẫu prefix trạng thái đơn giản

```powershell
function prompt {
    $worked = $?
    $symbol = if ($worked) { 'OK' } else { 'ERR' }
    $path = (Get-Location).Path

    '[{0}] PS {1}> ' -f $symbol, $path
}
```

Nếu framework hoặc profile đã định nghĩa `prompt`, việc định nghĩa mới có thể **ghi đè** và bỏ những chức năng trước đó. Giống `PROMPT_COMMAND` của Bash, hãy nạp cấu hình qua API của framework khi đang dùng một hệ prompt có tích hợp.

## 16. `PSReadLine`, PowerShell profile và theme không phải một thứ

Trên nhiều phiên PowerShell tương tác, **PSReadLine** quản lý việc nhập lệnh: keybindings, tô màu syntax, lịch sử, prediction và các tính năng editor khác. Nó không tự đồng nghĩa với **nội dung chuỗi do hàm `prompt` trả về**.

Kiểm tra module và cấu hình khi có:

```powershell
Get-Module PSReadLine
Get-PSReadLineOption
```

Một số host không tải PSReadLine, hoặc module/phiên bản khác nhau hỗ trợ những option khác nhau. Lỗi “cmdlet không tồn tại” không nhất thiết có nghĩa PowerShell hỏng; có thể đó là console/host không dùng module ấy.

### 16.1. PowerShell profiles và thứ tự cấu hình

`$PROFILE` là một biến PowerShell liên quan đến đường dẫn profile script; trên các host/nền tảng khác nhau có nhiều phạm vi profile. Có thể quan sát:

```powershell
$PROFILE
$PROFILE.CurrentUserCurrentHost
Test-Path -LiteralPath $PROFILE
```

Profile có thể định nghĩa hàm `prompt`, import module theme hoặc sửa environment. **Đừng chỉnh profile của người khác hoặc dot-source file chưa tin cậy** chỉ vì muốn thử màu prompt. Script chạy trong CI thường dùng `-NoProfile` để hành vi bớt phụ thuộc cấu hình cá nhân.

### 16.2. PowerShell theme engines

Các chương trình như **Oh My Posh** có thể giúp hiển thị branch, context, thời gian hoặc icon theo theme. Chúng có thể cần executable, config, shell integration và font phù hợp. Đây là **phụ thuộc bổ sung**:

- Phải kiểm tra công cụ/version có sẵn trong đúng host.
- Chú ý việc theme chạy command hoặc đọc dữ liệu từ repo ở mỗi prompt.
- Không lấy cấu hình từ nguồn chưa tin cậy rồi tự động thực thi.
- Có fallback text prompt khi remote terminal không hỗ trợ font/màu.
- Theme không thay xác minh cloud, Kubernetes hay tài khoản production.

Bài học tập trung **cơ chế prompt**, không yêu cầu cài theme để hiểu hoặc giải quyết vấn đề.

## 17. POSIX `sh`, Zsh, Fish và CMD: cùng mục đích, khác cú pháp

| Môi trường | Cơ chế prompt thường gặp | Điều không nên làm |
| --- | --- | --- |
| POSIX `sh` | Biến `PS1`, `PS2` với hành vi theo shell | Không giả định hỗ trợ toàn bộ Bash `\u`/`\w` |
| Bash | `PS1`, `PROMPT_COMMAND`, `shopt promptvars` | Không coi cấu hình Bash là POSIX portable |
| Zsh | `PROMPT`/`PS1`, `RPROMPT`, prompt escapes và hook | Không copy nguyên ký hiệu Bash sang Zsh |
| Fish | Function `fish_prompt`, có thể có `fish_right_prompt` | Không dùng gán `PS1='...'` như Bash |
| PowerShell | Function `prompt`, host/PSReadLine | Không dùng Bash prompt escapes làm format |
| CMD | Lệnh `PROMPT` và biến prompt tương ứng | Không coi chuỗi CMD là PS1/Bash |

### 17.1. POSIX `sh`

`PS1` và `PS2` xuất hiện trong môi trường shell POSIX, nhưng **mẫu escape phong phú của Bash** không phải giao thức portable chung. Một prompt POSIX đơn giản:

```sh
PS1='$ '
PS2='> '
```

Điều này chủ yếu phù hợp với shell tương tác; khi script chạy không tương tác, tránh phụ thuộc vào prompt để điều phối công việc.

### 17.2. Zsh

Zsh thường sử dụng những escape như:

```zsh
PROMPT='%n@%m:%~%# '
```

Ở nhiều cấu hình Zsh, `%n` là username, `%m` là hostname rút gọn, `%~` là thư mục theo dạng rút gọn và `%#` tạo ký hiệu prompt theo đặc quyền. Đây **không** phải ký hiệu `\u@\h:\w\$` của Bash. Zsh còn có prompt bên phải, hỗ trợ tùy chọn, hook như `precmd` và chức năng theme riêng.

Nếu Zsh bật những tùy chọn cho phép nội suy bổ sung trong prompt (như `PROMPT_SUBST`), hãy đánh giá **hiệu năng và an toàn** của command substitution tương tự như với Bash.

### 17.3. Fish

Fish thường cung cấp function:

```fish
function fish_prompt
    printf '%s> ' (prompt_pwd)
end
```

`prompt_pwd` là tiện ích Fish để biểu diễn working directory cho prompt; cú pháp command substitution bằng ngoặc đơn của Fish **không** tương đương với `$(...)` của Bash. Fish còn có `fish_right_prompt` và cơ chế event/config riêng, nên không sao chép script Bash sang Fish.

### 17.4. CMD

Trong Command Prompt:

```bat
prompt $P$G
```

`$P` thường biểu thị ổ đĩa + đường dẫn hiện tại và `$G` là dấu `>`. Đây là **mã định dạng prompt của CMD**, không phải cú pháp biến `$P` trong Bash hoặc PowerShell.

Nếu cần xem chuỗi cấu hình CMD:

```bat
echo %PROMPT%
```

Trong batch, dấu `%` có quy tắc expansion riêng. `PROMPT` CMD không có cùng hợp đồng như hàm `prompt` PowerShell.

## 18. SSH, container và cloud context: hiển thị để giảm nhầm lẫn

Prompt hữu ích nhất khi người vận hành đổi qua lại giữa nhiều phiên:

```text
LOCAL devbox ~/repo $
REMOTE staging-api ~/app $
REMOTE prod-db /srv/db #
```

Dòng này chỉ mô tả những nhãn minh họa, không phải bằng chứng tài khoản, host hoặc quyền. Khi triển khai hệ thống nhạy cảm, **không quyết định bằng màu hoặc chuỗi prefix đơn lẻ**.

### 18.1. Trạng thái SSH không chỉ là biến môi trường

Trong Bash khi chạy qua SSH, các biến như `SSH_CONNECTION` hoặc `SSH_TTY` đôi khi có mặt:

```bash
printf 'SSH_CONNECTION=%s\n' "${SSH_CONNECTION-}"
printf 'SSH_TTY=%s\n' "${SSH_TTY-}"
```

Nhưng chúng **không phải chứng thực phiên từ xa**, có thể vắng mặt trong một số workflow và có thể được đặt bởi chương trình khác. Nếu cần xác minh server, kiểm tra kênh kết nối, host key, tài khoản, lệnh hệ thống và quyền qua cơ chế được tin cậy.

### 18.2. Context Kubernetes/cloud không chỉ là nhãn prompt

Prompt có thể hiển thị Kubernetes context, AWS profile hoặc subscription, nhưng:

- Một context chỉ là cấu hình lựa chọn endpoint/credential của công cụ.
- Credential có thể hết hạn, bị đổi hoặc có quyền khác với tên profile.
- Repo/theme có thể cache nhãn cũ.
- Prompt có thể được giả lập bởi một file cấu hình không đáng tin.
- Trên nhiều terminal, phiên nào đang kết nối tới cluster nào cần được xác minh riêng.

Trước lệnh ảnh hưởng production, kiểm tra bằng **CLI của nền tảng** và chính sách quyền hiện hành, không chỉ nhìn text `prod` trên prompt.

### 18.3. Không hiển thị secret trong prompt

Không nên hiển thị nguyên token, password, access key, cookie hoặc đầy đủ URL có thông tin xác thực. Prompt thường xuất hiện trong:

- Ảnh chụp màn hình và chia sẻ màn hình.
- Bản ghi terminal/session.
- Log debug hoặc crash report.
- Lịch sử sao chép, tài liệu hướng dẫn và demo.
- Chế độ remote pair-programming.

Nếu cần nhắc context, chỉ hiển thị **nhãn không nhạy cảm** đã được chọn, không hiển thị biến bí mật.

## 19. Phiên tương tác, login shell và nơi đặt cấu hình prompt

Không phải mỗi lần Bash chạy đều đọc cùng một file cấu hình.

### 19.1. Các nhóm trường hợp thường gặp

| Kiểu Bash | Ví dụ | Liên quan prompt |
| --- | --- | --- |
| Interactive login shell | Đăng nhập qua terminal/SSH theo cấu hình hệ thống | Có prompt; đọc profile/login config theo quy tắc Bash |
| Interactive non-login shell | Mở một terminal tab chạy Bash không phải login shell | Có prompt; thường đọc `~/.bashrc` |
| Non-interactive script | `bash ./script.sh` | Thường không hiển thị prompt chính |
| Non-interactive command | `bash -c '...'` | Không phải chu trình prompt tương tác bình thường |
| Interactive shell ép bằng `-i` | `bash -i` | Có prompt, nhưng có thể nhận stdin không phải TTY |
| PowerShell chạy file | `pwsh -NoProfile -File build.ps1` | Không nên dựa vào prompt hay profile tương tác |

Trong Bash, login shell thường đọc các file profile theo thứ tự được quy định, trong khi interactive non-login shell thường đọc `~/.bashrc`. Một số distro/terminal có cấu hình riêng, và profile có thể chủ động source `~/.bashrc`.

Vì vậy, một thay đổi prompt trong `~/.bashrc` có thể có tác dụng ở terminal tab nhưng không xuất hiện trong SSH login shell nếu profile không kết nối chúng; hoặc ngược lại. **Không sao chép danh sách dotfiles theo một hệ duy nhất** rồi cho rằng mọi macOS/Linux đều giống nhau.

### 19.2. Kiểm tra chế độ tương tác của Bash

```bash
case $- in
  *i*) printf 'Interactive Bash\n' ;;
  *)   printf 'Non-interactive Bash\n' ;;
esac
```

Dấu `i` trong `$-` thường cho biết Bash đang ở interactive mode. Đây không đồng nghĩa stdout chắc chắn gắn terminal hoặc lệnh có thể đọc input từ người dùng.

### 19.3. Kiểm tra file descriptor gắn TTY không

```bash
if [ -t 1 ]; then
  printf 'stdout is a terminal\n'
else
  printf 'stdout is not a terminal\n'
fi
```

`[ -t 1 ]` kiểm tra descriptor stdout có gắn terminal theo cơ chế shell/test. Một script có thể chạy interactive nhưng redirect stdout sang file; hoặc có TTY nhưng đang được automation điều phối. **Kiểm tra TTY không thay thế logic xác định interactive shell**, và cũng không bảo đảm terminal có hỗ trợ màu hay một font nào đó.

### 19.4. Dùng `TERM` như gợi ý, không phải phép thử tuyệt đối

```bash
printf 'TERM=%s\n' "${TERM-}"
printf 'COLORTERM=%s\n' "${COLORTERM-}"
```

`TERM` và `COLORTERM` có thể gợi ý khả năng terminal, nhưng chúng là biến môi trường và có thể sai, thiếu hoặc không phản ánh chính xác terminal thật. Với ứng dụng yêu cầu khả năng màu/di chuyển con trỏ, dùng cơ chế kiểm tra capability phù hợp; với prompt cơ bản, fallback text ASCII thường đủ.

## 20. Prompt trong SSH, tmux, screen và terminal multiplexer

Một terminal có thể có nhiều **lớp phiên**:

```text
Terminal emulator ở máy local
    |
    +-- shell local
          |
          +-- ssh remote-host
                 |
                 +-- tmux session
                       |
                       +-- window/pane: shell remote
```

Prompt bên trong `tmux` thường được shell của **pane** hiển thị, không nhất thiết do shell local. Tên tab/window của emulator hoặc status bar của tmux là **những giao diện riêng**, có thể hiển thị thông tin khác với prompt.

### 20.1. Trạng thái có thể không khớp vì các lớp khác nhau

Ví dụ title bar ghi `local-terminal` nhưng prompt đang ở `remote-prod`; hoặc tmux status bar hiển thị session `staging` trong khi pane đã SSH sang máy khác. Không dùng một trong hai nhãn để thay **xác minh địa điểm thực thi lệnh**.

Lệnh chẩn đoán đơn giản trên Linux/Unix:

```bash
hostname
id -un
pwd
tty
```

`tty` có thể báo không phải TTY trong pipeline hoặc CI, dù một terminal emulator đang mở ở nơi khác. Với hệ cần xác thực host, hostname hiển thị **không chứng minh danh tính máy chủ**, phải dựa vào giao thức/kênh tin cậy.

### 20.2. Cập nhật title/tab là tác động riêng

Một số prompt gửi **OSC escape sequence** để đổi tiêu đề tab. Điều này không đồng nghĩa việc in text `user@host` vào dòng prompt. Trên một số terminal, các control sequence khác còn có khả năng tác động clipboard hoặc giao diện.

Khi xây dựng prompt framework, không cho phép tên repo/branch hay dữ liệu không tin cậy trở thành **chuỗi điều khiển terminal** chưa được lọc.

## 21. Một cách thử Bash prompt mà không phá phiên chính

Thay đổi `PS1`, `PROMPT_COMMAND`, `shopt`, alias, theme hoặc profile trong terminal làm việc có thể làm mất cấu hình cũ. Cách học an toàn là mở **một Bash tương tác riêng**, dùng nó làm sandbox **trạng thái shell**.

Nếu hệ đã có Bash:

```bash
bash --noprofile --norc -i
```

Trong Bash mới, thử:

```bash
PS1='[demo \u@\h \W]\$ '
false
printf 'Last status was: %s\n' "$?"
pwd
cd /tmp
pwd
```

Quan sát `\W` đổi theo thư mục. Khi xong:

```bash
exit
```

Bạn quay về shell cha. Những thay đổi `PS1`, `PROMPT_COMMAND` hoặc tùy chọn shell trong Bash con thông thường không truyền ngược lên cha.

**Giới hạn an toàn:** Bash con **không phải sandbox filesystem**. Nếu bạn thực thi `rm`, tải và chạy mã hoặc ghi file trong Bash con, các tác động ấy vẫn tồn tại. Khi cần thử theme chưa tin cậy, dùng container/VM có quyền tối thiểu và không mang credential production.

### 21.1. Nếu shell demo vẫn đọc file cấu hình khác

`--noprofile --norc` yêu cầu Bash bỏ qua những profile/rc thông thường được liệt kê trong tùy chọn, nhưng **environment kế thừa** (như `PATH`, một số biến Bash đặc biệt và thư viện được runtime dùng) vẫn có thể ảnh hưởng hành vi. Shell mới không nhất thiết “sạch tuyệt đối”.

### 21.2. Khôi phục thủ công trong cùng phiên Bash

Nếu bạn chỉ muốn thử trong terminal hiện tại và prompt không có hook phức tạp:

```bash
old_ps1=$PS1
PS1='demo:\w\$ '

# Sau khi đã quan sát:
PS1=$old_ps1
unset old_ps1
```

Đây chỉ khôi phục **giá trị chuỗi PS1**, không tự khôi phục `PROMPT_COMMAND`, `shopt promptvars`, functions, shell options hoặc terminal title mà bạn đã sửa riêng. Khi dùng framework prompt, tránh override thủ công trừ khi biết cách restore **toàn bộ** cấu hình liên quan.

## 22. Cấu hình PowerShell trong một phiên thử nghiệm

PowerShell có thể chạy một process mới không nạp profile:

```powershell
pwsh -NoProfile
```

Lệnh giả định `pwsh` được cài. Trên máy chỉ có Windows PowerShell 5.1, có thể dùng `powershell.exe -NoProfile` theo môi trường.

Trong phiên mới:

```powershell
function prompt {
    $worked = $?
    $mark = if ($worked) { 'OK' } else { 'ERR' }
    $path = (Get-Location).Path
    "[$mark] PS $path> "
}

Set-Location -LiteralPath .
Get-Location
```

Khi xong, dùng `exit` để kết thúc **chỉ process PowerShell demo**. Việc tạo child shell không tự cách ly hành động ghi/xóa file; không dùng ví dụ này để chạy script chưa tin cậy.

### 22.1. Kiểm tra một theme có ảnh hưởng đến lệnh hay không

Khi đổi theme, thử các trường hợp:

1. Chạy một cmdlet thành công và xem nhãn `OK`.
2. Chạy một lệnh được phép thử nhưng thất bại có kiểm soát rồi xem nhãn `ERR`.
3. Chạy một ứng dụng native trả exit code nonzero và phân biệt `$?` với `$LASTEXITCODE`.
4. Đổi location trong filesystem rồi sang provider khác (nếu môi trường hỗ trợ).
5. Mở một phiên `-NoProfile` để so sánh prompt trước và sau nạp profile.
6. Kiểm tra Unicode/màu trong terminal emulator thật.
7. Không cho nội dung từ branch hoặc environment có ký tự điều khiển làm sai hiển thị.

Nếu prompt lỗi, kiểm tra function `prompt`, profile/theme và host trước khi chỉnh hàng loạt file cấu hình.

## 23. Troubleshooting: prompt hiển thị sai hoặc khiến terminal chậm

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| PWD trên prompt không đổi sau `cd` | `$PWD` bị mở rộng lúc gán `PS1` | Dùng Bash `\w`/`\W` hoặc hàm render lại |
| Prompt đứng im một lúc sau mỗi lệnh | `PROMPT_COMMAND`/theme truy vấn Git/network chậm | Bỏ bước nặng, cache, timeout, profile chi phí |
| Con trỏ nhảy sai khi dòng dài | ANSI escape không đánh dấu bằng `\[…\]` trong Bash | Đánh dấu đoạn nonprinting, thử prompt ASCII |
| Ký tự màu hiện thành chữ lạ | Terminal không hỗ trợ/`TERM` sai | Tắt màu, kiểm tra capability |
| Nhãn mã thoát luôn `0` | Hook chạy lệnh khác trước khi đọc `$?` | Thu status **đầu tiên** |
| Prompt không hiện nhãn biến `${x}` | `promptvars` tắt hoặc quoting/cấu hình khác | Kiểm tra `shopt promptvars`, chọn thiết kế không phụ thuộc |
| Lệnh ở `PS1` gây lỗi mỗi lần | Command substitution chạy lại ở mỗi prompt | Xem dữ liệu và mã `PS1`, bỏ lệnh không cần |
| `PS2` xuất hiện bất ngờ | Dấu quote/cấu trúc chưa đóng | Kiểm tra lệnh đang gõ; Ctrl+C để hủy |
| CMD hiển thị ký hiệu lạ của Bash | Copy cấu hình `PS1` vào CMD | Dùng `PROMPT` syntax của CMD |
| PowerShell vẫn hiển thị prompt cũ | Profile, function `prompt` khác scope hoặc theme override | Xem `Get-Command prompt`, profiles và host |
| Prompt hiện nhánh Git cũ | Cache, detached HEAD, cwd không như nghĩ | Xem repo thực tế bằng `git status` |
| Prompt `prod` nhưng CLI thao tác staging | Nhãn context stale/hardcode | Xác minh config và quyền bằng CLI thực tế |
| Secret xuất hiện trong ảnh terminal | Theme hiển thị giá trị env nhạy cảm | Bỏ ngay trường hiển thị, xử lý log/credential theo chính sách |
| CI log chứa ANSI/control sequence | Prompt/theme chạy ngoài TTY | Chỉ bật UI tương tác khi phù hợp, dùng stdout data-only |

### 23.1. Điều tra theo lớp, không sửa ngẫu nhiên

Khi prompt sai:

1. Xác định đang chạy shell nào: Bash, Zsh, Fish, PowerShell hay CMD.
2. Xác định shell có tương tác và stdout có TTY không.
3. Kiểm tra file/profile/theme đang cấu hình prompt.
4. Thử **prompt text tối giản** trong một phiên shell riêng.
5. Thêm lại từng thành phần: user/host → PWD → trạng thái → Git → màu.
6. Đo overhead nếu có code chạy trước mỗi prompt.
7. Với context quan trọng, đối chiếu CLI thay vì tin UI.
8. Nếu có dữ liệu chưa tin cậy, xử lý **escape, injection và điều khiển terminal** trước khi mở rộng theme.

### 23.2. Không giải quyết lỗi bằng cách “tắt kiểm tra” vô điều kiện

Nếu plugin prompt báo lỗi Git, đừng tự động bỏ kiểm tra quyền repository hoặc chạy mọi lệnh dưới `sudo`/Administrator. Đôi khi lỗi là repo không tồn tại, đường dẫn không đọc được hoặc plugin cần cấu hình lại. Prompt chỉ là giao diện; cấp đặc quyền rộng để làm đẹp nó không tương xứng với rủi ro.

## 24. Thiết kế prompt cho nhóm vận hành

Một prompt nhóm thường cần **nhất quán mà không chiếm toàn bộ terminal**. Ví dụ cấu trúc:

```text
[USER@HOST] [PATH] [ENV] [STATUS]
$ command...
```

Đề xuất cách biểu diễn:

| Trường | Hiển thị khi nào | Lý do |
| --- | --- | --- |
| User + host | Luôn hoặc khi SSH | Phân biệt phiên |
| Đường dẫn rút gọn | Luôn | Giảm nhầm lẫn thao tác tương đối |
| Env `dev/stage/prod` | Khi đã xác thực nguồn cấu hình | Tránh thao tác nhầm môi trường |
| Git branch | Khi trong repo và truy vấn đủ nhanh | Nhắc context code |
| Exit status | Khi khác 0 hoặc luôn nếu đội cần | Phát hiện lỗi nhanh |
| Thời gian | Nếu vận hành/điều tra log cần | Tăng khả năng đối chiếu thời điểm |
| Màu/biểu tượng | Tùy terminal hỗ trợ | Tăng khả năng quét mắt, không thay text |

### 24.1. Chú ý khả năng tiếp cận

- Có **nhãn chữ** ngoài màu.
- Tránh quá nhiều emoji hoặc glyph yêu cầu font đặc biệt.
- Giữ nhãn đủ ngắn và không có control sequence chưa xử lý.
- Thử terminal hẹp, SSH, tmux, console cũ và chế độ tương phản khác nhau.
- Không để prompt chiếm quá nhiều dòng trước mỗi lệnh.

### 24.2. Đừng làm việc quản trị quan trọng chỉ dựa vào nhãn UI

Dù prompt hiển thị `PROD`, việc thay đổi firewall, xóa dữ liệu hoặc deploy phải có **kiểm tra context và quyền tại bước thực thi**. Trong hệ thống có rủi ro cao, dùng guard/confirmation của CLI hoặc pipeline, không trông chờ người vận hành nhìn đúng màu.

## 25. Bài thực hành có đáp án — Bash và terminal

Các bài sau dùng **phiên thử nghiệm**, không yêu cầu thay profile vĩnh viễn. Nếu đang ở shell khác Bash, không chạy cú pháp Bash rồi suy kết quả cho shell đó. Những kết quả có user/hostname/PWD chỉ là minh họa.

### Bài A — Tách terminal emulator khỏi shell

Bạn mở Windows Terminal, trong tab thứ nhất chạy PowerShell, tab thứ hai chạy WSL Bash.

**Câu hỏi:** Prompt của hai tab nhất thiết có cùng cú pháp không?

**Đáp án:** Không. Terminal emulator là phần hiển thị/nhập; mỗi tab có shell riêng. Bash thường dùng `PS1`, PowerShell dùng hàm `prompt`. Hai prompt có thể giống nhau về vẻ ngoài nhưng được tạo bằng cơ chế khác nhau.

### Bài B — Hiển thị user, host và thư mục

```bash
PS1='[\u@\h:\w]\$ '
```

**Đáp án:** Bash sẽ xử lý `\u`, `\h`, `\w` và `\$` khi render prompt tương tác. Nếu `HOME` phù hợp, đường dẫn dưới HOME thường được rút gọn với dấu `~`. Đừng coi dấu `#` khi là root là một xác minh quyền đầy đủ.

### Bài C — `\w` và `\W` khác gì?

```bash
PS1='\w\$ '
# So với:
PS1='\W\$ '
```

**Đáp án:** `\w` thường hiển thị working directory theo dạng dài/rút gọn HOME, còn `\W` chỉ thành phần cuối. `\W` ngắn hơn nhưng hai thư mục khác nhau có cùng basename có thể nhìn giống nhau.

### Bài D — Vì sao nhãn PWD bị “đóng băng”?

```bash
PS1="$PWD$ "
```

**Đáp án:** Trong chuỗi nháy kép, `$PWD` có thể được mở rộng ngay lúc gán. Khi `cd` sau đó, prompt vẫn chứa giá trị cũ. Để cập nhật theo directory lúc hiển thị, dùng Bash `\w` hoặc hook/hàm được thiết kế cho cập nhật động.

### Bài E — Tạo prompt hai dòng

```bash
PS1='\u@\h:\w\n\$ '
```

**Đáp án:** `\n` trong `PS1` tạo một dòng mới trước ký hiệu nhập lệnh. Tác dụng chủ yếu là giúp đọc lệnh dài, đổi lại prompt tốn thêm không gian màn hình.

### Bài F — Prompt màu và lỗi vị trí con trỏ

```bash
PS1='\[\e[35m\]\u\[\e[0m\]:\W\$ '
```

**Đáp án:** `\e[35m` đặt màu chữ theo ANSI SGR phổ biến, `\e[0m` reset. `\[…]` đánh dấu đoạn không in để Readline không tính nhầm chiều rộng con trỏ. Trên terminal không hỗ trợ, nên dùng fallback text.

### Bài G — Vì sao `PS2` xuất hiện?

Bạn gõ trong Bash:

```text
$ echo "hello
> world"
```

**Đáp án:** Dấu nháy kép còn mở ở dòng đầu. Bash chờ phần tiếp theo và hiển thị secondary prompt `PS2`. Dòng tiếp theo vẫn thuộc cùng câu lệnh; không phải lệnh hoàn chỉnh độc lập.

### Bài H — `PS4` có phải prompt nhập lệnh?

```bash
PS4='+debug: '
set -x
printf 'test\n'
set +x
```

**Đáp án:** Không. `PS4` là prefix cho dòng trace khi `xtrace` bật, thường trên stderr. Nó có thể lộ thông tin nhạy cảm nếu lệnh có secret, nên chỉ bật trong phiên thử hoặc phạm vi được kiểm soát.

### Bài I — Mã thoát bị ghi đè

```bash
false
date
printf 'status=%s\n' "$?"
```

**Đáp án:** `status` thường là mã của `date`, không phải `false`, vì `date` đã chạy sau. Prompt cần thu mã của lệnh người dùng trước khi chạy hook tính thời gian hoặc Git.

### Bài J — Thu trạng thái đúng lúc

```bash
PROMPT_COMMAND='__demo_last=$?'
PS1='[exit:${__demo_last}]\$ '
```

**Đáp án:** Với Bash tương tác và `promptvars` bật, hook có thể thu status của lệnh ngay trước prompt rồi hiển thị. Đoạn này **ghi đè PROMPT_COMMAND hiện có**; chỉ thử ở shell demo, không áp dụng nguyên xi trong shell có framework/hook quan trọng.

### Bài K — `promptvars` tắt thì chuyện gì xảy ra?

```bash
shopt -u promptvars
PS1='[exit:${__demo_last}]\$ '
```

**Đáp án:** Dạng `${__demo_last}` có thể không được mở rộng thứ cấp trong `PS1`. Những prompt dựa vào tham số hoặc command substitution có thể hiển thị literal hoặc mất chức năng; các prompt escape như `\w` vẫn thuộc bước phân tích khác. Hãy thử trong shell riêng vì theme có thể phụ thuộc vào `promptvars`.

### Bài L — Git branch sau khi checkout

Một prompt hiển thị nhánh `main` rồi một tác vụ khác checkout sang `feature`.

**Đáp án:** Nếu theme có cache chưa invalidated, prompt có thể tạm hiển thị `main`. Kiểm tra `git symbolic-ref --quiet --short HEAD` hoặc `git status --short --branch` trước thao tác dựa trên nhánh. Prompt là thông tin hỗ trợ, không phải chứng thực branch.

### Bài M — Git detached HEAD

`git symbolic-ref --quiet --short HEAD` trả nonzero.

**Đáp án:** Một khả năng là repository ở trạng thái detached HEAD. Hàm prompt cần xử lý đây là trường hợp bình thường theo hợp đồng (ví dụ bỏ nhãn branch hoặc hiển thị `detached`), không để lệnh lỗi làm prompt ngừng hoạt động.

### Bài N — Cấu hình Git trong repo lạ

Một theme chạy command substitution từ dữ liệu tên branch hoặc repository.

**Đáp án:** Đây là rủi ro code/data injection. Tên branch và directory là dữ liệu không tin cậy; không `eval` hay ghép vào shell code/`PROMPT_COMMAND`. Khi cần hiển thị, escape ký tự điều khiển và dùng giao diện xử lý dữ liệu an toàn.

### Bài O — Prompt chậm sau mỗi lệnh

`PROMPT_COMMAND` chạy `git status`, gọi network và đọc nhiều file tại mọi lần in prompt.

**Đáp án:** Mỗi lần shell hiển thị prompt lại tốn chi phí. Đo latency, chỉ chạy khi cần, cache với invalidation, đặt timeout và loại bỏ network khỏi đường render nóng. Một nhãn không cập nhật tức thì có thể tốt hơn prompt đóng băng nhiều giây.

### Bài P — Vì sao prompt không xuất hiện trong script?

```bash
bash -c 'printf "done\n"'
```

**Đáp án:** Đây là lệnh Bash không tương tác thông thường; nó không chạy chu trình prompt chờ input của người dùng. Không dùng text prompt để điều phối script/CI.

### Bài Q — `[ -t 1 ]` kiểm tra điều gì?

```bash
if [ -t 1 ]; then
  printf 'terminal output\n'
fi
```

**Đáp án:** Nó kiểm tra stdout có gắn terminal theo cơ chế shell/test. Điều này **không đồng nghĩa** shell nhất thiết tương tác hoặc terminal có truecolor/emoji.

### Bài R — SSH label và hostname

Prompt hiện `REMOTE prod-api` nhưng `hostname` trả một tên khác.

**Đáp án:** Nhãn có thể do framework, cache hoặc tên được hardcode. Cần xác minh kết nối và máy đích qua kênh đáng tin; cả text của prompt lẫn output hostname đơn lẻ đều không thay kiểm tra danh tính host.

### Bài S — Virtual environment hiển thị nhưng executable sai

Prompt có nhãn `(venv)`; lệnh `python` lại trỏ ra Python hệ thống.

**Đáp án:** Nhãn không chứng minh interpreter đang được chọn. Kiểm tra `command -v python` và `PATH` (Bash), hoặc `Get-Command python` trong PowerShell; xem activation script và framework prompt có cập nhật đồng bộ hay không.

### Bài T — Prompt production có thể bỏ confirmation?

Một team hiển thị `[PROD]` màu đỏ rồi cho phép xóa dữ liệu không cần guard.

**Đáp án:** Không. Prompt dễ stale, sai hoặc bị giả mạo; việc xóa dữ liệu cần xác minh context, quyền và cơ chế bảo vệ ngay **tại thời điểm thao tác**. Màu chỉ là nhắc nhở bổ sung.

## 26. Bài thực hành có đáp án — PowerShell, CMD và phiên hỗn hợp

### Bài U — PowerShell lấy location động

```powershell
function prompt {
    "PS $((Get-Location).Path)> "
}
```

**Đáp án:** PowerShell gọi hàm `prompt` mỗi lần cần render prompt, nhờ đó lấy location mới. Location có thể là **provider path**, không nhất thiết là filesystem path.

### Bài V — Lấy `$?` quá muộn trong PowerShell

```powershell
function prompt {
    $path = Get-Location
    $status = $?
    "[$status] PS $path> "
}
```

**Đáp án:** `$status` có thể phản ánh kết quả `Get-Location`, không phải lệnh của người dùng trước prompt. Cần thu `$?` ở **câu lệnh đầu** của hàm.

### Bài W — `$LASTEXITCODE` và `$?`

Một công cụ native trả mã `7`, sau đó người dùng chạy thành công `Get-Location`.

**Đáp án:** `$LASTEXITCODE` có thể vẫn là `7`, còn `$?` có thể là `True` sau cmdlet thành công. Hai biến không phải tên khác nhau của cùng một trạng thái.

### Bài X — Dot-source theme chưa tin cậy?

```powershell
# Không chạy file không rõ nguồn:
# . .\downloaded-prompt.ps1
```

**Đáp án:** Dot sourcing **thực thi** code trong scope hiện tại, có thể thay function, environment hoặc sửa file. Phải xác minh nguồn/nội dung, không coi theme là dữ liệu vô hại.

### Bài Y — PSReadLine và prompt

Bạn đổi option PSReadLine nhưng nhãn `PS C:\...>` vẫn giữ nguyên.

**Đáp án:** PSReadLine chủ yếu quản lý trải nghiệm **nhập lệnh**, còn prompt text thường do hàm `prompt` hoặc theme integration cung cấp.

### Bài Z — CMD prompt

```bat
prompt $P$G
```

**Đáp án:** `$P` là drive/path và `$G` là dấu `>` theo quy tắc CMD; khác cơ chế Bash/PowerShell.

### Bài AA — Zsh và Bash có cùng cú pháp?

```bash
PS1='\u@\h:\w\$ '
```

```zsh
PROMPT='%n@%m:%~%# '
```

**Đáp án:** Hai chuỗi nhằm hiển thị thông tin tương tự nhưng cú pháp **shell-specific** khác nhau.

### Bài AB — Fish có dùng `PS1` không?

```fish
function fish_prompt
    printf '%s> ' (prompt_pwd)
end
```

**Đáp án:** Fish thường tạo prompt bằng `fish_prompt`, không dùng cơ chế gán Bash `PS1='...'`.

### Bài AC — Title bar, tmux status và prompt khác nhau

Title tab hiển thị `laptop`, tmux status hiển thị `staging`, prompt trong pane ghi `prod`.

**Đáp án:** Đây là các lớp hiển thị riêng; hãy xác minh nơi câu lệnh sẽ chạy qua kênh và công cụ đáng tin, không chọn một nhãn làm chứng cứ duy nhất.

### Bài AD — Mã màu lẫn vào log CI

Một pipeline xuất JSON nhưng shell startup in màu ANSI và nhãn prompt vào stdout.

**Đáp án:** Dữ liệu máy đọc bị ô nhiễm. Chỉ tạo UI cho phiên tương tác phù hợp, để stdout chứa dữ liệu theo hợp đồng và tách thông báo chẩn đoán.

## 27. Câu hỏi tự kiểm tra

1. **Prompt được tạo bởi terminal hay shell?** Thông thường shell tạo nội dung, terminal emulator hiển thị ký tự và điều khiển.
2. **Prompt có chứng minh quyền thật của người dùng không?** Không; nhãn user/root/prod có thể sai hoặc bị giả mạo.
3. **`PS1` của Bash dùng khi nào?** Khi Bash tương tác chuẩn bị hiển thị prompt chính.
4. **`PS2` làm gì?** Hiển thị prompt tiếp tục khi câu lệnh chưa hoàn chỉnh.
5. **`PS3` dùng ở đâu?** Thường cho lựa chọn `select` trong Bash.
6. **`PS4` liên quan gì?** Prefix trace khi xtrace chạy; không phải prompt nhập lệnh.
7. **Bash `\u` thể hiện gì?** Username theo cơ chế prompt Bash.
8. **`\h` khác `\H` thế nào?** Hostname rút gọn so với hostname đầy đủ theo Bash.
9. **`\w` khác `\W` thế nào?** Đường dẫn thư mục so với thành phần cuối của đường dẫn.
10. **`\$` luôn là dấu `$` không?** Không; nhiều cấu hình Bash hiện `#` nếu effective UID bằng 0.
11. **`\n` trong `PS1` dùng để làm gì?** Thêm newline, tạo prompt nhiều dòng.
12. **Tại sao nên dùng nháy đơn với `PS1` chứa escape động?** Giữ prompt escapes và tránh mở rộng biến/lệnh ngay lúc gán.
13. **`PS1="$PWD$ "` có thể sai ở đâu?** PWD được mở rộng lúc gán, nhãn sau `cd` có thể không cập nhật.
14. **`\e[32m` là gì?** ESC và chuỗi ANSI SGR dùng đổi màu trên terminal hỗ trợ.
15. **Vì sao Bash dùng `\[…\]` quanh ANSI nonprinting?** Giúp Readline tính đúng chiều rộng và vị trí con trỏ.
16. **Chỉ dùng màu đỏ để biểu thị production có đủ không?** Không; cần nhãn chữ và cơ chế xác minh context.
17. **`PROMPT_COMMAND` thường chạy lúc nào?** Trước khi Bash tương tác hiển thị prompt chính.
18. **Vì sao `$?` trong prompt dễ bị sai?** Các lệnh hook có thể ghi đè status trước khi lưu kết quả của người dùng.
19. **`$?` có tổng hợp trạng thái mọi stage của pipeline không?** Không; phụ thuộc quy tắc pipeline và `pipefail`.
20. **`promptvars` ảnh hưởng gì?** Quy tắc mở rộng tham số/lệnh sau bước phân tích prompt escapes trong Bash.
21. **Vì sao command substitution trong prompt cần kiểm soát?** Có thể chạy ở mỗi lần render, gây chậm hoặc side effects.
22. **Một tên nhánh Git có luôn đáng tin không?** Không; repo và path phải được xử lý như dữ liệu đầu vào.
23. **Detached HEAD ảnh hưởng tên branch thế nào?** `git symbolic-ref` có thể trả nonzero; prompt cần fallback.
24. **Prompt chỉ chứa `\W` có rủi ro gì?** Hai thư mục khác nhau có basename giống nhau dễ bị nhầm.
25. **`[ -t 1 ]` kiểm tra gì?** Stdout có gắn terminal, không chứng minh shell interactive hay có truecolor.
26. **Dấu `i` trong `$-` Bash gợi ý điều gì?** Bash đang ở chế độ interactive.
27. **Vì sao CI không nên phụ thuộc vào prompt?** Shell thường không tương tác; text/màu UI có thể làm hỏng stdout dữ liệu.
28. **PowerShell có dùng `PS1` Bash để tạo prompt không?** Không; thường dùng hàm `prompt`.
29. **Trong PowerShell nên đọc `$?` lúc nào trong `prompt`?** Ngay ở đầu hàm, trước những cmdlet phụ.
30. **`$LASTEXITCODE` có thay `$?` cho mọi lệnh không?** Không; chủ yếu là mã native command và có thể stale sau cmdlet.
31. **`Get-Location` có chỉ trả filesystem path không?** Không; PowerShell có các provider khác.
32. **PSReadLine có phải thành phần duy nhất tạo prompt không?** Không; nó chủ yếu hỗ trợ nhập và chỉnh sửa lệnh.
33. **`$PROFILE` PowerShell có vai trò gì?** Chỉ đường dẫn profile liên quan đến phiên/host để cấu hình khi khởi tạo.
34. **POSIX `sh` bắt buộc hiểu Bash `\u` và `\w` không?** Không.
35. **Zsh có dùng đúng mọi token prompt Bash không?** Không; Zsh có escape và hook riêng.
36. **Fish thường dùng gì để tạo prompt?** Function `fish_prompt`.
37. **CMD `prompt $P$G` có ý nghĩa gì?** Hiển thị drive/path và dấu `>` theo mã CMD.
38. **`SSH_CONNECTION` có chứng thực remote host không?** Không; chỉ là biến môi trường có thể sai hoặc bị đặt giả.
39. **Nhãn `prod` trên prompt có thể cũ không?** Có; nó không xác minh quyền hoặc context CLI thực.
40. **Nguyên tắc thiết kế prompt đáng tin là gì?** Ngắn, nhanh, có fallback, tránh secret/code injection và xác minh context khi thao tác thật.

## 28. Checklist cấu hình prompt và thông tin phiên

- [ ] Đã xác định đang chạy **Bash, POSIX `sh`, Zsh, Fish, PowerShell hay CMD**?
- [ ] Đã phân biệt terminal emulator, shell, prompt, profile và prompt bên trong ứng dụng?
- [ ] Đã kiểm tra shell tương tác trước khi thiết lập prompt?
- [ ] Đã tránh in prompt/theme vào stdout mà CI hoặc công cụ khác cần phân tích?
- [ ] Bash `PS1` có dùng escape đúng shell, không mở rộng nhầm lúc gán?
- [ ] Đã hiểu khác biệt `\w`/`\W` và chọn mức chi tiết path phù hợp?
- [ ] `PS2` có giúp người học nhận biết quote/khối lệnh chưa đóng?
- [ ] `PS3`/`PS4` chỉ dùng đúng mục đích, đặc biệt không xtrace secret?
- [ ] Đã đánh dấu đoạn ANSI không in bằng `\[…\]` đúng cú pháp Bash?
- [ ] Có fallback text cho terminal `dumb`, SSH, tmux hoặc font không hỗ trợ?
- [ ] Nhãn môi trường quan trọng có cả chữ, không phụ thuộc duy nhất vào màu?
- [ ] `PROMPT_COMMAND` thu `$?` đúng lúc nếu hiển thị exit status?
- [ ] Không ghi đè `PROMPT_COMMAND` hoặc function `prompt` của theme mà không có kế hoạch khôi phục?
- [ ] Đã kiểm tra `promptvars` và command substitution có thể chạy mã ngoài ý muốn?
- [ ] Không `eval`/`Invoke-Expression` tên repo, branch, directory hoặc cloud context?
- [ ] Đã lọc hoặc encode ký tự điều khiển của text chưa tin cậy khi in terminal?
- [ ] Đã đo thời gian Git/cloud/network được truy vấn mỗi lần prompt?
- [ ] Không để prompt chạy lệnh nặng, network không timeout hoặc thao tác file nguy hiểm?
- [ ] Đã xử lý Git detached HEAD, ngoài repo và truy vấn thất bại?
- [ ] Đã phân biệt “label từ biến môi trường” với “context thực đã xác minh”?
- [ ] Đã tránh hiển thị token, password, key hoặc URL chứa secret?
- [ ] Trên PowerShell, đã phân biệt `$?` với `$LASTEXITCODE` và đọc trạng thái đúng lúc?
- [ ] Đã kiểm tra location thuộc provider nào khi cần đường dẫn filesystem?
- [ ] Đã hiểu PSReadLine, PowerShell profile và theme là các lớp riêng?
- [ ] Đã thử trong **phiên shell riêng** trước khi sửa rc/profile vĩnh viễn?
- [ ] Đã biết tab title, tmux status bar và prompt có thể không cùng nguồn?
- [ ] Đã thử prompt trên màn hình hẹp, Unicode, remote và non-TTY?
- [ ] Đã xác minh CLI/context độc lập trước thao tác production rủi ro?
- [ ] Đã có cách quay về prompt tối giản nếu theme lỗi hoặc terminal bị chậm?

**Ghi nhớ:** Prompt là **giao diện của shell tương tác**, thường phản ánh user, host, thư mục, môi trường và trạng thái gần nhất. Bash dùng `PS1`/`PS2` và `PROMPT_COMMAND`; PowerShell thường dùng hàm `prompt`; Zsh, Fish và CMD có cú pháp riêng. Prompt động có thể **chạy mã, gây trễ, in ký tự điều khiển hoặc hiển thị dữ liệu đã cũ**. Hãy thiết kế prompt ngắn, dễ kiểm tra, không lộ secret, thử trong phiên riêng và **xác minh ngữ cảnh thực bằng công cụ có thẩm quyền** trước mọi thao tác quan trọng.
