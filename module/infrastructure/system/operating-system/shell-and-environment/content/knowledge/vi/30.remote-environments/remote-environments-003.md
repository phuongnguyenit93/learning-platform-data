# Trích dẫn qua nhiều lớp khi gửi lệnh từ xa

> **Chương:** Môi trường từ xa
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Một người quản trị muốn in đường dẫn thư mục home trên máy từ xa bằng SSH. Họ chạy `ssh server "printf '%s\n' '$HOME'"` từ Bash và ngạc nhiên vì kết quả lại là **home directory của máy cục bộ**. Một người khác đưa tên file do người dùng nhập vào lệnh `ssh server "tool --input '$file'"`; tên file có dấu nháy đơn, dấu xuống dòng hoặc ký tự điều khiển shell làm lệnh lỗi, thậm chí có thể bị diễn giải thành nhiều command. Vấn đề không đơn thuần là thiếu một dấu nháy: có **nhiều tầng phân tích cú pháp, mỗi tầng có luật riêng và thời điểm mở rộng biến riêng**.

Khi chạy một lệnh từ ứng dụng hoặc terminal qua SSH, thường có ít nhất ba ranh giới: **shell ở máy gọi**, **SSH client đóng gói yêu cầu thực thi**, và **shell ở máy nhận**. Nếu trong lệnh từ xa lại có `sh -c`, `bash -c`, `cmd.exe /c`, `powershell -Command`, `sudo sh -c` hoặc một wrapper script, mỗi tầng có thể tiếp tục phân tích lại chuỗi. Vì vậy, cách viết đúng một argument cho shell cục bộ chưa chắc truyền được **một argument nguyên vẹn** tới chương trình cuối cùng.

Bài học tập trung vào cách dự đoán *ai diễn giải phần nào* và chọn **giao diện truyền dữ liệu** thay vì cố thêm dấu nháy vô tận. Ví dụ chính dùng POSIX shell/Bash và OpenSSH; đồng thời chỉ ra khác biệt với PowerShell, CMD và Windows OpenSSH Server. Những lab bắt buộc là **mô phỏng offline**, không kết nối đến host thật. Ví dụ SSH thực tế chỉ nên thử trên host được cấp quyền, đã xác minh host key, bằng lệnh vô hại.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Vẽ đường đi của một lệnh qua shell cục bộ, SSH client, remote shell và chương trình đích.
2. Phân biệt **quote của shell cục bộ** với **quote được truyền nguyên văn cho shell từ xa**.
3. Dự đoán biến `$HOME`, `$PATH` hoặc `%USERPROFILE%` được mở rộng ở máy nào.
4. Hiểu vì sao nhiều arguments truyền cho `ssh` không tương đương một remote argument vector bảo toàn ranh giới.
5. Phân biệt shell code với dữ liệu cần gửi.
6. Nhận diện rủi ro injection khi ghép một path, branch name hoặc text vào remote command string.
7. Sử dụng command text **tĩnh** khi chỉ cần kiểm tra trạng thái từ xa.
8. Dùng `stdin` của SSH để truyền dữ liệu mà không đưa dữ liệu vào remote shell source.
9. Hiểu khác biệt giữa `ssh -T` và `ssh -n`.
10. Biết vì sao pseudo-terminal có thể làm biến đổi hoặc trộn các luồng dữ liệu.
11. Phân biệt gửi **script để thực thi** và gửi **file/text làm dữ liệu**.
12. Hiểu cách `scp`/`sftp` và công cụ copy file giảm nhu cầu trích dẫn remote shell, cùng giới hạn theo phiên bản.
13. Biết vì sao không thể lấy một cách escape của Bash áp cho CMD hay PowerShell.
14. Phân biệt remote POSIX shell với Windows OpenSSH server dùng shell khác.
15. Giải thích vì sao `sh -c` hoặc `cmd /c` lồng thêm làm bài toán khó hơn.
16. Dùng `printf '%s'` thay vì `echo` khi cần truyền text giữ chính xác hơn.
17. Phân biệt chuỗi rỗng, newline, quote, Unicode và byte dữ liệu khi đi qua SSH.
18. Kiểm soát executable, `PATH`, `cwd`, environment và remote account.
19. Hiểu SSH authentication/host-key verification khác quoting.
20. Thu exit code, stdout, stderr và lỗi kết nối đúng phạm vi.
21. Hiểu status `255` của `ssh` cần được chẩn đoán cẩn thận.
22. Không để pipeline cục bộ che lỗi remote command.
23. Nhận biết đường truyền stdin bị chiếm bởi lệnh khác hoặc SSH đọc nhầm dữ liệu.
24. Dùng API gọi SSH từ Python/Node mà không nhầm mảng argv cục bộ với argv từ xa.
25. Thiết kế giao diện remote execution dùng protocol hoặc remoting API có tham số.
26. Xây test matrix offline cho số tầng parse và các ký tự biên.
27. Tránh dùng `eval`, `Invoke-Expression`, `StrictHostKeyChecking=no` và command string động để “chữa” lỗi quote.
28. Viết checklist vận hành cho script gửi lệnh qua SSH an toàn, tái lập và kiểm tra được.

## 2. Vì sao có nhiều lớp?

Một lời gọi có thể đi qua:

```text
Bash cục bộ
    ↓ parse quote, biến, command substitution
argv cho ssh client
    ↓ chuyển các command arguments thành remote command request
OpenSSH server
    ↓ gọi shell của tài khoản từ xa với command
Remote shell
    ↓ parse command text và mở rộng biến từ xa
Executable đích
    ↓ parse options và input của chính nó
```

Ở bước đầu, Bash cục bộ **loại bỏ các dấu quote dùng để nhóm từ của chính nó**. Dấu quote nào phải tồn tại đến shell từ xa thì bạn phải truyền nó **như ký tự dữ liệu trong argument gửi cho SSH**, không phải chỉ viết quote để Bash hiểu.

Trong cấu hình phổ biến của OpenSSH, remote command được thực thi thông qua shell của tài khoản ở phía server; chi tiết có thể thay đổi do shell, cấu hình server, forced command, restricted account, subsystem hoặc môi trường Windows.

## 3. Sơ đồ các ranh giới parse

```mermaid
flowchart TD
    A["Input cục bộ\nfile name, biến, text"] --> B["Shell hoặc API trên client"]
    B --> C["argv local của ssh"]
    C --> D["SSH protocol: exec request\nremote command string"]
    D --> E["Remote shell / forced command\nphụ thuộc server"]
    E --> F["Executable cuối cùng\nargv và option parser"]
    G["Dữ liệu qua stdin của SSH"] --> H["Remote process stdin"]
    H --> F
    A -. "Không ghép data thành command text" .-> G
```

**Nguyên tắc:** Nếu muốn truyền văn bản tùy ý cho chương trình từ xa, ưu tiên kênh **data** như stdin, file qua SFTP hoặc API có tham số. Không đưa dữ liệu vào chỗ mà một shell tiếp theo sẽ hiểu là **source code**.

## 4. Phân biệt hai câu hỏi

Khi gặp lỗi quote, trước tiên trả lời:

1. **Lệnh cục bộ đang truyền gì cho `ssh`?** Sau shell parsing, biến cục bộ đã được mở rộng chưa? Dấu quote nào còn là ký tự thật?
2. **Máy từ xa diễn giải gì?** Remote shell là sh/Bash/Zsh, PowerShell hay CMD? Nó nhận một command string nào, có còn thêm parser nào không?

Ví dụ cùng một `$HOME` có thể mang ba nghĩa:

- Giá trị của **local `$HOME`** được mở rộng trước khi SSH chạy.
- Chuỗi literal `$HOME` được gửi đi rồi **remote shell** mở rộng.
- Chuỗi literal `$HOME` được chương trình đích nhận như **dữ liệu**, không shell nào mở rộng.

Đừng đoán nghĩa từ hình thức hiển thị sau cùng.

## 5. Ví dụ nền tảng: mở rộng biến từ xa

Ví dụ dành cho **terminal POSIX shell cục bộ**, giả định `lab-host` là một SSH host alias đã được cấu hình và bạn có quyền truy cập:

```sh
ssh -T lab-host 'printf "%s\n" "$HOME"'
```

Những việc xảy ra:

1. Local shell đọc cặp **single quotes** bao quanh remote command.
2. Vì local single quotes, `$HOME` **không** được local shell mở rộng.
3. Local quote characters bị loại khi local shell tạo argv cho `ssh`.
4. SSH chuyển nội dung `printf "%s\n" "$HOME"` thành remote command request.
5. Remote shell phân tích dấu nháy kép và mở rộng **remote `$HOME`**.
6. Remote `printf` in giá trị tương ứng.

Đây là lệnh **đọc/in thông tin**, không thay đổi file. Tuy nhiên, nếu không có host alias và quyền truy cập thì không chạy thử trên mạng.

## 6. Ví dụ ngược: mở rộng biến ở máy cục bộ

Trên POSIX shell:

```sh
ssh -T lab-host "printf '%s\n' '$HOME'"
```

Trong **local double quotes**, `$HOME` được local shell mở rộng trước khi `ssh` khởi chạy. Vì vậy, giá trị cục bộ bị nhúng vào **remote command string**, còn cặp single quotes bên trong là các ký tự sẽ được remote shell nhìn thấy.

### Vì sao không nên dùng mẫu này cho dữ liệu tùy ý?

Nếu local `$HOME` hoặc dữ liệu được nhúng có dấu single quote, nội dung remote command có thể bị thay đổi cú pháp. Một giá trị chứa các ký tự khác cũng có thể ảnh hưởng ngữ nghĩa ở tầng remote khi cách xây chuỗi không phù hợp.

**Dùng ví dụ này để hiểu thời điểm expansion, không dùng làm mẫu vận chuyển input không tin cậy.** Đừng cố sửa bằng cách thêm ngẫu nhiên một cặp quote nữa.

## 7. Bảng thời điểm mở rộng biến

| Chuỗi được nhập trong Bash cục bộ | Local shell làm gì? | Remote shell có thể làm gì? |
| --- | --- | --- |
| `'printf "%s\n" "$HOME"'` | Giữ literal `$HOME` trong argv. | Mở rộng remote `$HOME`. |
| `"printf '%s\n' '$HOME'"` | Mở rộng **local** `$HOME`. | Phân tích lại string có local value. |
| `'printf "%s\n" "plain text"'` | Giữ code tĩnh. | In literal `plain text`. |
| `printf '%s' "$data" \| ssh -T host 'wc -c'` | Truyền bytes dữ liệu qua pipe. | Chạy command tĩnh, nhận stdin. |

Hàng cuối chứa `\|` chỉ để bảng Markdown hiển thị dấu pipe trong cột; khi viết shell thật, dùng `|` bình thường.

**Quy tắc:** Một dấu quote được local shell dùng để nhóm từ thường **không còn** trong argv đến SSH. Muốn remote shell nhận quote phải đưa quote thành **ký tự literal** trong argv local.

## 8. Quote không tự di chuyển qua SSH

So sánh:

```sh
ssh lab-host printf '%s\n' "two words"
```

với mong đợi ngây thơ:

```text
Remote argv = ["printf", "%s\n", "two words"]
```

Trong cách dùng remote exec truyền thống của OpenSSH, phần command arguments phía client có thể được **ghép lại thành một remote command string**. Local double quotes đã bị loại trước bước đó. Vì vậy remote shell có thể nhìn thấy cấu trúc gần:

```text
printf %s\n two words
```

và diễn giải khác mong đợi.

### Kết luận quan trọng

**Một mảng argv ở phía client dành cho `ssh` không đồng nghĩa một mảng argv được truyền nguyên vẹn tới executable từ xa.** Đây là điểm khác biệt giữa việc gọi native executable trực tiếp và việc gọi qua giao thức SSH remote command.

Đừng áp dụng máy móc quy tắc “truyền list thay shell string” cho phần **sau SSH client**; phải xét cách SSH server thực thi yêu cầu.

## 9. SSH là transport, không phải giao thức argv tổng quát

Gọi:

```text
ssh client argv:
    ssh
    lab-host
    program
    argument1
    argument2
```

không bảo đảm remote application nhận đúng `["argument1","argument2"]` trong mọi tình huống. SSH protocol có thể chuyển một **command string** để remote shell thực hiện.

### Vì sao quan trọng?

- Khoảng trắng có thể bị remote shell tách.
- Dấu quote do local shell dùng đã không còn.
- Các ký tự `$`, `;`, `&`, `|`, backticks, newline có thể trở thành cú pháp remote.
- Cách ghép arguments có thể biến một input thành nhiều word.
- Shell được chọn từ xa có thể không giống local shell.
- Nếu remote command lại gọi `sh -c`, còn thêm một lượt parse.

**Muốn dữ liệu bất kỳ giữ nguyên qua ranh giới này, dùng giao diện dữ liệu**, không trông chờ remote command arguments tự giữ nguyên argv.

## 10. Shell từ xa không nhất thiết là Bash

Trên Unix-like, remote account có thể dùng:

- `/bin/sh` với implementation riêng.
- Bash.
- Zsh.
- Ksh.
- Csh/tcsh.
- Restricted shell hoặc forced command.

Do đó:

```sh
ssh lab-host '[[ -f "$HOME/file" ]]'
```

có thể không chạy nếu remote shell không hỗ trợ Bash/Zsh-style `[[ ... ]]`.

Đối với code shell tĩnh cần portable, dùng cú pháp POSIX phù hợp:

```sh
ssh -T lab-host 'test -f "$HOME/file"'
```

Nhưng **điều này vẫn giả định remote command được thực thi bằng một shell tương thích POSIX**, không đúng với mọi Windows server hoặc restricted environment.

## 11. Remote shell có thể khác interactive login shell

Một người đăng nhập bằng:

```sh
ssh lab-host
```

có thể nhận phiên interactive/login khác với:

```sh
ssh lab-host 'command'
```

Những khác biệt tiềm năng:

- File shell startup được đọc hoặc không.
- `PATH` khác.
- `HOME`, locale, timezone khác.
- Alias/function không có.
- Version manager shim không được kích hoạt.
- TTY không được cấp.
- Cwd mặc định do server/session quy định.
- Môi trường bị restricted policy giới hạn.

**Không suy từ terminal tương tác rằng automation sẽ dùng cùng executable và environment.** Đo ngay trong remote process thực hiện tác vụ.

## 12. Đo remote context bằng lệnh tĩnh

Trên một remote POSIX-like host đã được ủy quyền:

```sh
ssh -T lab-host 'id; pwd; command -v sh; command -v java'
```

Các command này chỉ quan sát trạng thái, nhưng output `id` có thể là thông tin nội bộ; không công bố rộng log nếu policy không cho phép.

### Cần ghi nhận

- Account/UID/GID nào đang chạy?
- Working directory ban đầu ở đâu?
- `PATH` có thể tìm executable cần thiết không?
- `java`/`python` có thể là shim hoặc symlink?
- Shell mặc định có tương thích với cú pháp bạn định gửi không?

**Không dùng lệnh này làm kiểm tra toàn bộ bảo mật.** Nó chỉ mô tả một phần context của process trong phiên SSH cụ thể.

## 13. Số lớp tăng nhanh khi dùng `sh -c`

Một chuỗi gọi:

```text
Bash cục bộ
  → ssh client
    → remote account shell -c
      → sh -c
        → chương trình đích
```

có hai parser shell **ở phía từ xa**.

Nếu đặt dữ liệu vào chuỗi dành cho `sh -c`, nó có thể bị phân tích lại lần nữa, kể cả khi đã qua quote của remote shell trước đó.

### Phản ví dụ về thiết kế

```text
local app builds:
  ssh host "sh -c '<command + untrusted input>'"
```

Muốn sửa, không nên hỏi “cần escape dữ liệu bao nhiêu lần?”. Hãy hỏi: “Vì sao phải đưa dữ liệu vào phần **command source** của `sh -c`?”. Nếu cần chạy native tool và truyền file/text, chọn **remote command tĩnh + stdin/file** hoặc một API remoting có tham số.

## 14. Phân biệt shell source và giá trị biến

Trong POSIX shell, khi một variable đã chứa dữ liệu:

```sh
data='A&B'
printf '%s\n' "$data"
```

dấu `&` trong giá trị **không tự trở thành toán tử background** chỉ vì được mở rộng bên trong argument đã quote.

Ngược lại:

```sh
eval "$data"
```

yêu cầu shell **phân tích nội dung data như mã**. Đây là một ranh giới bảo mật hoàn toàn khác.

### Áp dụng từ xa

Nếu remote process **đã nhận dữ liệu trong một biến thông qua kênh đáng tin**, dùng `"$variable"` giữ ranh giới word ở tầng shell đó. Rủi ro thường xuất hiện **trước đó**, khi local app ghép dữ liệu vào remote command string để tạo ra biến. Không đánh đồng hai bước.

## 15. Dấu nháy đơn có ích nhưng không phải “lá chắn”

POSIX single quotes giữ phần lớn ký tự literal trong **một lượt parsing**:

```sh
printf '%s\n' 'A&B;C'
```

Nhưng trong một chuỗi do người dùng cung cấp có dấu `'`, việc bọc trực tiếp:

```text
' + user_string + '
```

không đủ. Shell có thể coi dấu `'` trong data là kết thúc quote.

### Đúng cách suy nghĩ

- Trong source shell tĩnh, quote variables đúng vị trí.
- Không tạo source shell động từ input tùy ý.
- Nếu một giao thức đặc thù yêu cầu shell text, cần một **encoder đã kiểm chứng cho đúng parser, đúng một tầng**.
- Khi qua nhiều parser khác nhau, phải mã hóa **theo từng tầng và thứ tự**, khó bảo trì và vẫn có thể lỗi khi thay shell/version.
- Ưu tiên loại tầng parsing bằng API dữ liệu.

Không có cú pháp quote chung cho Bash, CMD, PowerShell, Windows native argv và remote shell.

## 16. Dấu nháy kép cũng có expansion

Trong POSIX shell:

```sh
printf '%s\n' "$HOME"
```

dấu nháy kép **không chặn variable expansion** của `$HOME`. Nó chủ yếu giữ kết quả mở rộng thành một word và tránh word splitting/globbing không cần thiết.

Các cấu trúc như `$(...)` hoặc backticks xuất hiện **trực tiếp trong shell source** có thể được shell thực thi trong double quotes. Đừng tạo source như:

```text
"echo " + user_input
```

rồi hy vọng toàn bộ user input là literal.

**Ngược lại**, chuỗi ký tự `$(...)` có sẵn **bên trong giá trị** được mở rộng bằng `"$var"` trong shell POSIX thông thường không tự bị parse lại thành command substitution, trừ khi dùng cơ chế tái đánh giá như `eval`.

## 17. Dấu escape thuộc về parser cụ thể

| Parser | Dấu/cơ chế thường dùng | Điều phải nhớ |
| --- | --- | --- |
| POSIX/Bash shell | `'...'`, `"..."`, `\` | Single/double quote khác nhau; local quote bị loại sau parsing. |
| CMD | `"..."`, caret `^`, `%VAR%`, `!VAR!` | Percent/delayed expansion và nhiều lượt parse có thể làm biến đổi text. |
| PowerShell | `'...'`, `"..."`, backtick, call operator `&` | Expression/variable interpolation khác Bash/CMD. |
| Windows native exe | Command line string → argv theo runtime/parser riêng | Không phải cú pháp shell duy nhất chung cho mọi executable. |
| SSH remote shell | Phụ thuộc account/server | Có thể không phải shell giống local. |

**Một escape có thể bị tiêu thụ ở tầng trước.** Ví dụ backslash bạn viết cho Bash cục bộ có thể không còn đến Bash từ xa nếu chưa đưa nó qua như ký tự literal.

## 18. Ví dụ chỉ quan sát command string định gửi

Trong Bash, thay vì kết nối mạng, quan sát một **remote command text giả lập**:

```bash
local_value="Annual report & notes.csv"

remote_text="printf '%s\n' '$local_value'"

printf 'Remote command text would be:\n%s\n' "$remote_text"
```

Lệnh này **không thực thi** `remote_text`; nó chỉ in string sau local expansion.

### Bài học

- Shell cục bộ đã thay `$local_value` bằng nội dung thực.
- Đoạn text `remote_text` đang chứa dữ liệu giữa cặp single quote.
- Nếu `local_value` có dấu `'`, remote command có thể bị phá quote.
- Không dùng `eval "$remote_text"` để “xem nó có chạy không”.
- Một chương trình in chuỗi nguyên văn không bảo đảm chuỗi sẽ giữ an toàn khi remote shell parse.

Dùng các lab mô phỏng để hiểu ranh giới, không cần thử trên host thật.

## 19. Bảo toàn dữ liệu: dùng stdin của SSH

Một cách hữu ích để gửi một text value từ Bash tới remote command **tĩnh**:

```sh
value='Annual report & notes.csv'

printf '%s' "$value" |
    ssh -T lab-host 'wc -c'
```

Nếu host có sẵn `wc` và bạn có quyền kết nối, output là **số byte** được gửi qua stdin, không phải nội dung lệnh mới.

### Vì sao cách này tốt?

- Local shell giữ `$value` như một argument của `printf`.
- `printf '%s'` không coi nội dung data là format string.
- Pipe đưa bytes qua stdin của SSH.
- Remote shell nhận command text tĩnh `'wc -c'`, không chứa `$value`.
- Remote `wc` đọc data qua stdin, không parse data như shell code.

**Lưu ý:** Ví dụ là hướng dẫn tham khảo; các lab bắt buộc vẫn offline. Không chạy với dữ liệu nhạy cảm trên host không tin cậy.

## 20. Không dùng `printf "$value"`

So sánh:

```sh
printf '%s' "$value"
```

với:

```sh
printf "$value"
```

Ở mẫu thứ hai, nội dung `$value` bị sử dụng làm **format string của printf**. Dấu `%`, backslash escapes hoặc cấu trúc format có thể ảnh hưởng output tùy implementation.

### Dữ liệu qua stdin

Nếu mục tiêu là bảo toàn text, dùng format cố định:

```sh
printf '%s' "$value"
```

Nếu cần thêm newline có chủ đích:

```sh
printf '%s\n' "$value"
```

Hai biểu thức này **khác nhau một byte newline** khi value không chứa newline cuối. Việc đếm byte hay tính checksum phải nêu rõ có thêm newline hay không.

## 21. `ssh -T` khác `ssh -n`

| Tùy chọn | Mục đích chính | Ảnh hưởng tới stdin |
| --- | --- | --- |
| `-T` | Không cấp pseudo-terminal (PTY). | Có thể vẫn truyền stdin bình thường. |
| `-n` | Redirect stdin của SSH từ nguồn null theo cách SSH hỗ trợ. | **Không** phù hợp nếu muốn pipe dữ liệu vào SSH. |
| `-t` | Yêu cầu cấp PTY. | Có thể chịu terminal line discipline, echo, signal processing. |
| `-tt` | Buộc thử cấp PTY mạnh hơn trong các tình huống. | Không nên dùng cho dữ liệu binary/protocol không được thiết kế cho terminal. |

Vì vậy, khi gửi payload qua stdin:

```sh
printf '%s' "$data" | ssh -T lab-host 'wc -c'
```

**không** thêm `-n`. Nếu bạn thêm `-n`, phần dữ liệu trên pipe có thể không tới process đích.

### Lúc nào dùng `-n`?

Khi remote command **không cần stdin**, ví dụ một job background không được phép đọc input từ terminal/pipeline. Cần kiểm tra behavior của từng command và SSH version.

## 22. PTY không phải kênh byte-stream trung tính

Một pseudo-terminal có thể:

- Echo input.
- Áp line discipline và biến đổi newline.
- Xử lý control characters.
- Trộn output/diagnostics theo cách client thấy khác.
- Thay hành vi buffering và signal.
- Khiến một chương trình nghĩ nó đang chạy tương tác.

Nếu cần truyền JSON, CSV, binary hoặc stream qua stdin, **đừng buộc PTY** trừ khi protocol đích yêu cầu và bạn hiểu biến đổi của terminal.

`ssh -T` giúp tắt PTY allocation phía SSH client trong bối cảnh phù hợp; **không tự biến mọi chương trình thành binary-safe** nếu chương trình đích vẫn xử lý text/encoding theo quy tắc riêng.

## 23. stdin bị chiếm khi chạy script qua SSH

Một cách gửi **script tin cậy** từ máy cục bộ:

```sh
ssh -T lab-host 'sh -s' < trusted-script.sh
```

Ở đây stdin của SSH chứa **shell source code** cho `sh -s`, **không phải data file** cho một lệnh đọc stdin bên trong script.

### Hệ quả

- Nếu script con chạy lệnh `cat`/`read` không giới hạn, nó có thể đọc những dòng còn lại của **script source** hoặc nhận EOF tùy cách shell đọc trước.
- Không thể mặc định đồng thời dùng cùng một stdin độc lập cho **script source** và **payload** mà không có giao thức/framing rõ.
- `trusted-script.sh` phải là script do người dùng có quyền sở hữu/review; không send user-controlled file vào `sh -s`.
- `sh -s` yêu cầu remote POSIX shell; không phù hợp Windows PowerShell/CMD mặc định.
- Không chạy thử bằng một script có thao tác ghi/xóa trên host lạ.

**Phân biệt truyền code có chủ đích với truyền data:** cả hai có thể dùng stdin, nhưng chương trình đọc stdin quyết định liệu bytes được thực thi hay chỉ xử lý.

## 24. Tại sao không đưa dữ liệu vào `sh -s` như script?

Một cách nguy hiểm về mặt thiết kế:

```text
User uploads text
    ↓
ssh remote 'sh -s'
    ↓
remote shell interprets uploaded text as commands
```

Đây là **thực thi mã từ user**, không phải truyền tài liệu.

### Hướng thay thế

- Nếu user gửi JSON → remote JSON parser.
- Nếu user gửi file → SFTP/SCP tới vị trí được phê duyệt, rồi tool đọc file.
- Nếu user gửi text → remote process đọc stdin với protocol text.
- Nếu thực sự cung cấp tính năng remote code execution → dùng sandbox/role/authorization riêng và công khai rõ đây là quyền thực thi, không đánh đồng với upload dữ liệu.

**Không có thao tác quote nào biến `sh -s` thành một JSON/text parser an toàn**.

## 25. Tách kênh script và payload

Khi remote workflow thật sự cần cả script tin cậy lẫn dữ liệu tùy ý, chọn kiến trúc phù hợp:

1. Triển khai script đã review ở remote host trước bằng cơ chế phân phối tin cậy.
2. Gọi script bằng remote command **tĩnh**, ví dụ tên script cố định trong directory tin cậy.
3. Gửi payload qua stdin hoặc file dữ liệu riêng.
4. Script parse payload theo format chính thức, không `eval` hoặc `source` nó.
5. Trả exit code và output có cấu trúc.
6. Giới hạn quyền/secret của remote account.

Có thể thiết kế framing trên một stream duy nhất, nhưng framing phải được chứng minh đúng với binary/text, độ dài và encoding. **Đừng ghép “script + newline + payload” rồi hy vọng shell biết ranh giới**.

## 26. File transfer thường dễ hơn remote quoting

Nếu mục tiêu là gửi file qua máy khác, cân nhắc:

- `sftp` với đường dẫn và protocol thích hợp.
- `scp` theo phiên bản OpenSSH và mode đang dùng.
- `rsync` khi cần đồng bộ theo hợp đồng rõ.
- Một storage API được cấp quyền.
- Thư viện SSH/SFTP của runtime nếu cần structured request.

### Vì sao không ghép command?

Một mẫu như:

```text
ssh host "cat > " + remotePath
```

đưa **remotePath** vào remote shell source, dễ lỗi với quote, space, newline và có thể nguy hiểm nếu path không tin cậy.

Dùng API file transfer có **đường dẫn như dữ liệu** sẽ giảm tầng shell parsing, dù vẫn phải xác nhận authorization, overwrite policy và cách client/protocol xử lý tên file.

## 27. `scp` hiện đại và legacy protocol

Các bản OpenSSH hiện đại đã chuyển **mặc định sang SFTP protocol** cho `scp` từ OpenSSH 9.0. Một số tình huống tương thích dùng chế độ **legacy SCP protocol** thông qua option `-O` nếu phiên bản hỗ trợ.

### Tại sao điều này liên quan quoting?

- Ở legacy mode, remote path và pattern có thể chịu cách diễn giải shell từ xa.
- Ở SFTP mode, đường đi qua SFTP protocol thay đổi semantics của shell expansions/globbing và quoting.
- Các phiên bản OpenSSH khác nhau có thể xử lý path metacharacters khác nhau.
- Path có dấu `:` ở đầu hoặc một phần có thể bị CLI hiểu theo remote-spec grammar; cần theo docs client.
- Không dùng `-O` chỉ để “sửa quote” khi chưa hiểu chế độ protocol và yêu cầu tương thích.

**Đừng sao chép quy tắc quoting SCP từ một bài viết cũ mà không kiểm tra OpenSSH version và mode thực tế.**

## 28. `sftp` không dùng remote shell để chạy command như SSH exec

SFTP là giao thức thao tác file; client gửi request về file path/handle thay vì ghép một remote command như `sh -c "..."` cho từng thao tác.

### Nhưng vẫn có parser phía client

Interactive SFTP client và batch file có cú pháp riêng cho:

- Tên lệnh `put`, `get`, `cd`, `ls`.
- Quote/escaping của đường dẫn theo SFTP client version.
- Chuyển wildcard hoặc pattern.
- Phân biệt local path và remote path.
- Lỗi transfer và overwrite policy.

Vì vậy, **“không có remote shell parse” không đồng nghĩa tên file bất kỳ có thể nối thẳng vào SFTP batch command text**. Khi input tùy ý, dùng API SFTP có path dưới dạng dữ liệu hoặc encoder của đúng client.

## 29. `rsync` qua SSH cũng có ranh giới riêng

`rsync` thường chạy một remote rsync process qua SSH. Khi file names hoặc remote path chứa metacharacters, behavior phụ thuộc rsync version, remote shell và cách truyền arguments.

Một số phiên bản hỗ trợ `-s`/`--secluded-args` (tên lịch sử `--protect-args`) để chuyển một số filenames qua rsync protocol thay vì để remote shell mở rộng.

### Không suy quá mức

- Phải kiểm tra **cả local và remote rsync versions**.
- Không phải mọi remote option được bảo vệ theo cùng cách.
- Không tự chọn `--delete` hoặc sync mirror production khi chưa duyệt.
- `-s` không phải cơ chế authorization và không ngăn path traversal vào destination sai.
- Khi remote shell dùng Windows CMD/PowerShell, behavior có thể khác.

**Giải quyết quoting không thay thế xem trước side effects của đồng bộ file.**

## 30. Quy tắc chuyển remote path là một phần của công cụ

Một path có thể được parse tại nhiều tầng:

```text
Local shell
  → scp/rsync CLI grammar
    → SSH / SFTP transport
      → remote subsystem / shell
        → filesystem
```

Ví dụ về rủi ro:

- Path có space.
- Path có newline.
- Path bắt đầu `-` hoặc chứa `:`.
- Path có wildcard.
- Path là symlink.
- Path được hiểu tương đối theo home/cwd khác.
- Remote user không có quyền directory cha.
- Path khác filesystem encoding giữa client/server.

Khi thao tác nhạy cảm, **dùng absolute path có kiểm soát** hoặc directory root được ứng dụng xác nhận và kiểm tra path theo từng thành phần, không dựa vào một mẹo quote duy nhất.

## 31. Remote path không tự nằm trong cwd bạn nghĩ

Với:

```sh
ssh lab-host 'pwd'
```

có thể nhận remote home directory, nhưng không phải cam kết cho tất cả server.

Một remote command:

```sh
ssh lab-host 'cat report.txt'
```

có thể đọc file theo cwd remote process, **không phải thư mục nơi bạn đang đứng ở local**.

### Cách làm rõ

- Cấp path remote tuyệt đối khi được phép.
- Sử dụng command tĩnh `cd` tới **remote directory đã xác minh** khi cần.
- Tránh chuyển remote path động qua shell command source.
- Nếu tool hỗ trợ `-C`/`--directory`, xem contract của tool.
- Không suy `HOME`/`PWD` từ session interactive sang noninteractive exec.
- Đo `pwd` ở đúng remote invocation để debug.

Đặt cwd và dữ liệu file path là **hai quyết định khác nhau**.

## 32. Remote environment không giống local environment

Giả sử local Bash có:

```sh
export APP_MODE=development
```

Lệnh:

```sh
ssh lab-host 'printf "%s\n" "$APP_MODE"'
```

không tự nhận giá trị biến local. Remote shell đọc environment do SSH server/session cung cấp, trừ khi hệ thống đã có cơ chế forward/thiết lập biến phù hợp.

### Đừng “sửa” bằng cách ghép

```text
ssh host "APP_MODE=" + localValue + " tool"
```

vì `localValue` đang bị nhúng vào remote shell source.

### Hướng tốt hơn

- Cấu hình environment cho remote service theo policy.
- Dùng `SendEnv`/`AcceptEnv` của SSH khi cả client/server cho phép và phù hợp bảo mật.
- Truyền dữ liệu qua stdin/file rồi remote program đọc như data.
- Dùng job runner/remoting API hỗ trợ environment map và parameters riêng.

**Environment forwarding là một chính sách, không phải thuộc tính tự động của SSH.**

## 33. `SendEnv`/`AcceptEnv` có giới hạn chính sách

OpenSSH có các thiết lập như:

```text
SendEnv
AcceptEnv
SetEnv
```

tùy phía client/server và phiên bản cấu hình. Việc client muốn gửi một biến không bảo đảm server chấp nhận.

### Vì sao cần thận trọng?

- Server có thể chỉ chấp nhận một danh sách tên biến.
- Biến như `PATH` hoặc library/runtime options có ảnh hưởng bảo mật.
- Gửi secret qua environment có thể làm secret tới process/child không dự kiến.
- Một biến có thể không tồn tại dù local đã export.
- Một giá trị được server chấp nhận vẫn là **dữ liệu environment**, không tự biến thành shell source; nhưng script sử dụng `eval` hoặc ghép command string từ đó có thể tạo rủi ro.

Đừng tự sửa `sshd_config` hoặc cho phép mọi biến chỉ để hoàn thành lab. Việc quản trị environment policy phải được kiểm soát.

## 34. Không dùng `ssh host "export VAR=...; command"` với input bất kỳ

Một đoạn remote command:

```text
export NAME=<untrusted>; do_work
```

là shell source và có thể chịu word splitting, quotes, expansions hoặc command separators.

Ngay cả khi ứng dụng bọc value trong single quotes, dữ liệu có dấu `'` có thể phá cấu trúc. Với các parser lồng nhau, thuật toán quote càng khó bảo trì.

### Nếu environment là nhu cầu thực

- Dùng remote program có **argument/data protocol** để đọc giá trị qua stdin/file.
- Dùng SSH environment request được policy cho phép khi thích hợp.
- Chọn config file do ứng dụng sở hữu và parse bằng thư viện.
- Giữ remote command tĩnh, giới hạn executable.
- Không đưa dữ liệu thành code qua `eval`, `source`, `sh -c`.

Trong một script đáng tin **đã chạy ở remote**, bạn vẫn có thể `export VAR="$value"` từ giá trị đã nhận qua kênh data, nếu contract yêu cầu.

## 35. `PATH` khác khi remote command chạy không tương tác

Trên remote host, `java`, `python3`, `node`, `git` có thể tìm ra bản khác so với interactive terminal.

Ví dụ các tình huống:

- Version manager kích hoạt trong `.bashrc` khi interactive.
- Noninteractive shell không nạp same startup file.
- Remote account khác với local username.
- Login shell khác non-login.
- SSH forced command hoặc service wrapper đặt PATH tối thiểu.
- Remote cwd và HOME khác.
- `sudo` ở remote áp secure_path hoặc env reset theo policy.

### Khuyến nghị

Khi version quan trọng, dùng executable path đã được quản lý rõ hoặc kiểm tra `command -v`/version trong cùng remote process. Không mặc định `which java` ở máy local nói lên executable remote.

## 36. SSH host identity và executable identity là hai chuyện

Giả sử đã kết nối đúng server nhưng remote `PATH` tìm executable không tin cậy; hoặc ngược lại, command hoàn toàn tĩnh nhưng SSH kết nối nhầm host.

Hai lớp bảo mật:

1. **Host authentication:** SSH host key có đúng host dự kiến không?
2. **Remote executable selection:** Remote process chạy đúng binary và user/permissions mong muốn không?

### Tránh lối tắt nguy hiểm

Không dùng tùy tiện:

```text
StrictHostKeyChecking=no
```

để bỏ xác minh host key. Đó là thay đổi chính sách trust của SSH, **không giải quyết quote** và có thể khiến dữ liệu/lệnh được gửi tới máy không đáng tin.

Dùng host alias, `known_hosts`, host-key verification và quy trình quản trị khóa theo chính sách tổ chức.

## 37. SSH host alias nên đến từ cấu hình tin cậy

Một hệ thống có thể nhận:

```text
target = userInput
```

rồi thực thi:

```text
ssh target 'fixed-command'
```

Ngay cả khi remote command cố định, việc cho user tùy chọn host có thể trở thành vấn đề **authorization và routing**: ứng dụng có thể kết nối tới máy không được cấp phép.

### Hướng tốt hơn

- Ánh xạ lựa chọn của user (`dev`, `test`, `prod`) sang host alias trong allowlist.
- Xác định account, port và host key policy ở config đáng tin.
- Không cho user tùy ý truyền ssh options (`-o`, `-F`, `-p`, `ProxyCommand`) qua input.
- Kiểm tra host alias không bị hiểu thành CLI option.
- Không dựa vào việc quote local string để xử lý toàn bộ security boundary.
- Giới hạn khả năng mạng của worker nếu cần.

**SSH injection không chỉ là metacharacters của remote shell; chọn sai host/account cũng rất nghiêm trọng.**

## 38. `ssh -T` không phải cơ chế “an toàn tuyệt đối”

`ssh -T` chỉ ngăn cấp pseudo-terminal. Nó không tự:

- Tắt remote shell parsing.
- Kiểm tra nội dung remote command.
- Bảo đảm host key đúng.
- Ngăn `sudo` hoặc executable chạy với quyền cao.
- Chặn network access từ remote process.
- Loại PATH hijacking.
- Bảo toàn mọi kiểu dữ liệu binary của chương trình đích.
- Giới hạn thời gian hoặc resource của remote job.

Khi remote automation xử lý dữ liệu không tin cậy, cần **tách kênh data**, kiểm soát quyền, host identity, resource limits và error handling.

## 39. Kết nối SSH noninteractive và prompt

Trong automation, các prompt có thể xuất phát từ:

- SSH key passphrase hoặc authentication.
- Host-key acceptance.
- OTP/MFA.
- Remote `sudo`.
- Một lệnh `read` ở remote.
- Tool cần TTY.
- External dependency hỏi xác nhận.

### Công cụ hỗ trợ

Ví dụ một command chỉ đọc trên host đã có authorization:

```sh
ssh -o BatchMode=yes -o ConnectTimeout=10 -T lab-host 'pwd'
```

`BatchMode=yes` giúp hạn chế tương tác authentication/password prompts theo SSH client policy; `ConnectTimeout=10` giới hạn thời gian kết nối ở những trường hợp thích hợp. Nó **không** biến mọi prompt ở **chương trình remote** thành noninteractive và không bảo đảm timeout cho toàn bộ tác vụ.

**Không tự tắt host-key checking** để biến job chạy “êm”.

## 40. Phân biệt `-n` và input gửi sang process từ xa

Một remote command chỉ cần xác minh trạng thái:

```sh
ssh -n -T lab-host 'test -d "$HOME"'
```

có thể tránh chiếm stdin của job cha.

Nhưng khi truyền data:

```sh
printf '%s' "$payload" | ssh -T lab-host 'wc -c'
```

**không dùng `-n`**.

### Bài học về pipeline

SSH client có thể đọc stdin nếu không được hướng dẫn khác. Nếu bạn chạy SSH trong một loop đang đọc dữ liệu từ stdin, SSH có thể tiêu thụ các dòng mà loop cha định xử lý. Trường hợp remote command không cần stdin, `-n` hoặc redirect stdin phù hợp có thể giúp tránh lỗi.

Đừng áp dụng một flag bất kể mục đích truyền dữ liệu.

## 41. Ví dụ loop stdin bị SSH tiêu thụ

Một script POSIX kiểu:

```sh
while IFS= read -r host; do
    ssh "$host" 'pwd'
done < hosts.txt
```

có thể phát sinh tình huống `ssh` đọc stdin từ `hosts.txt`, làm loop mất các dòng tiếp theo.

### Nếu remote command không cần stdin

```sh
while IFS= read -r host; do
    # Chỉ dùng nếu host đã được validate/allowlist và ssh config an toàn.
    ssh -n -T "$host" 'pwd'
done < hosts.txt
```

Ví dụ chỉ để hiểu **quan hệ stdin giữa loop và child**; không tạo `hosts.txt`, không kết nối bất kỳ host nào trong bài lab offline.

### Rủi ro khác

Nếu host lấy từ file tùy ý, phải kiểm tra giá trị không bị diễn giải thành option/host ngoài policy. Trong automation nghiêm ngặt, dùng alias cố định được mapping từ một ID đã validate.

## 42. Mở rộng path và glob xảy ra ở máy nào?

Nhìn các lệnh:

```sh
ssh lab-host 'ls "$HOME"'
```

và:

```sh
ssh lab-host 'ls "$HOME"/reports'
```

Ở cả hai, `$HOME` được remote shell mở rộng nếu nó nhận POSIX-compatible command text.

Nếu viết wildcard:

```sh
ssh lab-host 'ls *.txt'
```

shell từ xa có thể thực hiện **filename globbing** theo **remote cwd**, không phải cwd local.

### Không mặc định glob luôn đúng

- Không match file nào có thể giữ literal hoặc báo lỗi tùy shell.
- Tên file có newline/space làm output theo dòng khó parse.
- Directory có quyền giới hạn.
- Shell khác nhau có glob options khác nhau.
- Nếu file path lấy từ user, đừng đưa path như glob source.

Muốn danh sách file máy từ xa dùng trong chương trình, ưu tiên protocol/data API có thể bảo toàn tên file, thay vì parse `ls`.

## 43. Local glob và remote glob khác nhau

Trong POSIX shell:

```sh
ssh lab-host ls *.txt
```

local shell có thể mở rộng `*.txt` **theo local cwd trước khi SSH chạy**. Nếu có nhiều local matches, chúng trở thành nhiều local argv và sau đó SSH có thể ghép chúng vào remote command string.

Ngược lại:

```sh
ssh lab-host 'ls *.txt'
```

giữ literal `*.txt` qua local parsing, để remote shell quyết định glob.

### Kết luận

**Một mẫu `*.txt` có thể được mở rộng ở local hoặc remote tùy quote ở local**, và kết quả có thể khác hẳn. Đây là lỗi logic ngay cả khi không có input độc hại.

Để bảo đảm tính tái lập, chọn rõ bên nào liệt kê files và dùng API/command có output format đáng tin.

## 44. Tên file có khoảng trắng và quote

Giả sử remote file:

```text
Monthly report (final).csv
```

Nếu ghép file name vào remote command text, shell từ xa có thể chia nó thành nhiều words nếu quote bị mất tại tầng trước.

### Các lựa chọn

- Truyền file bằng SFTP/API file path.
- Cấu hình remote process đọc tên file từ stdin theo protocol rõ.
- Dùng một **remote command tĩnh** hoạt động trong directory và có file name được xác định trong remote config đáng tin.
- Nếu bắt buộc dùng một CLI remote nhận filename, thiết kế endpoint/wrapper có tham số dữ liệu thay vì gọi `ssh host "tool <dynamic>"`.

**Không tự viết bộ escape một lần rồi sử dụng cho mọi remote shell**, đặc biệt khi file name có cả quote và newline.

## 45. Newline và NUL khi truyền dữ liệu

Trên Unix-like, tên file có thể chứa newline (nhưng không chứa NUL byte trong thành phần tên POSIX). Một text value có thể có tab/newline và Unicode.

### Hệ quả

- Giao thức “mỗi dòng là một file name” không bảo toàn mọi tên file.
- `printf '%s\n'` thêm newline, `printf '%s'` không.
- `read` của shell thường đọc đến newline và cần cách xử lý EOF/trailing newline riêng.
- Một số công cụ hỗ trợ **NUL-delimited** records, nhưng shell variables thường không giữ được NUL byte.
- Với data binary, dùng file/byte stream API thay vì chuyển qua shell string.
- Encoding UTF-8 giữa local và remote cần được định nghĩa theo protocol.

**Đừng dùng SSH command-line quoting để cố lưu bytes NUL trong argument shell**.

## 46. Base64 không phải giải pháp bảo mật quoting

Có người đề xuất:

```text
encode input bằng Base64
nhúng Base64 vào remote command
decode ở remote
```

Base64 có thể giúp biểu diễn binary thành text theo một giao thức cụ thể, nhưng:

- Nó **không xác thực nguồn**.
- Không ngăn tool đích thực thi nội dung đã decode như script/code.
- Không thay thế authorization.
- Các lớp shell vẫn parse chuỗi command chứa decoder/wrapper.
- Có nguy cơ lỗi newline, encoding, giới hạn command length.
- Không bảo đảm dữ liệu không bị log hoặc lộ.
- Thêm parser và cleanup nếu phải tạo file tạm.

**Nếu có stdin/file transfer, thường không cần nhúng payload Base64 vào command source.**

## 47. Remote command và `sudo` tạo thêm ngữ cảnh

Một lệnh như:

```text
ssh host 'sudo sh -c "..."'
```

có thể gồm remote shell, sudo policy, shell đặc quyền và executable cuối.

### Rủi ro

- Thêm một lượt command string parsing.
- `PATH`, `HOME` hoặc `env_reset` khác.
- Quyền cao làm hậu quả của quote lỗi lớn hơn.
- Sudo có thể hỏi password qua terminal.
- Lệnh cho phép trong sudoers có thể khác mong đợi.
- User data có thể bị chuyển thành command source ở shell đặc quyền.

### Cách an toàn hơn

- Thiết kế privileged helper nhận dữ liệu qua stdin/file/API đã kiểm soát.
- Hạn chế sudoers theo **command cụ thể** và args cho phép.
- Không cho người dùng điều khiển đoạn `sh -c`.
- Trong automation đã được ủy quyền, dùng `sudo -n` nếu policy phù hợp để tránh prompt tương tác.
- Xác minh identity/permissions ở remote process thật.
- Không dùng `sudo` chỉ để vượt lỗi quoting hoặc path.

**Nâng quyền không phải công cụ sửa quote.**

## 48. PowerShell làm local shell: quote và variable expansion khác Bash

Trên PowerShell cục bộ:

```powershell
$target = 'lab-host'
$localValue = 'A&B'

# Chỉ minh họa một remote POSIX command tĩnh:
ssh -T $target 'printf "%s\n" "$HOME"'
```

PowerShell single-quoted string thường giữ `$HOME` như text cục bộ, để remote POSIX shell có thể xử lý. Nhưng cách PowerShell truyền native arguments tới `ssh` còn phụ thuộc phiên bản/chế độ argument passing, đặc biệt ở Windows PowerShell 5.1 so với PowerShell 7.3+.

### Không làm

```powershell
# Anti-pattern: ghép data vào remote command source.
$command = "printf '%s\n' '$localValue'"
# ssh $target $command
```

Nếu data có quote, remote parser có thể nhận code khác mong muốn. **Dùng stdin** cho data không tin cậy.

## 49. PowerShell: tránh `Invoke-Expression` để “sửa” SSH quoting

Một mẫu cần tránh:

```powershell
# Không chạy input tùy ý:
# Invoke-Expression ("ssh " + $target + " " + $command)
```

`Invoke-Expression` làm **PowerShell local** phân tích thêm một lượt. Sau đó SSH còn chuyển remote command string cho **remote shell** phân tích tiếp.

### Hướng tốt

```powershell
$exe = (Get-Command ssh -CommandType Application).Source
& $exe '-T' 'lab-host' 'pwd'
$rc = $LASTEXITCODE
```

Đây là lệnh tĩnh minh họa; `Get-Command` chỉ tìm executable theo environment hiện tại, **không chứng minh file được tìm là tin cậy**. Trong automation nghiêm ngặt, xác định executable SSH chính thức và host alias đáng tin.

Với dữ liệu, dùng pipeline/input stream hoặc một API remoting hỗ trợ parameterization.

## 50. PowerShell native argument passing theo phiên bản

PowerShell 7.3+ có preference như:

```powershell
$PSNativeCommandArgumentPassing
```

với các chế độ `Legacy`, `Standard`, `Windows` tùy nền tảng. Windows PowerShell 5.1 có hành vi legacy khác.

### Hệ quả khi gọi SSH

- Một PowerShell string không tự là một remote argv object.
- Nếu local native argument passing làm thay quote characters, remote string có thể khác.
- `Start-Process -ArgumentList` của PowerShell **không bảo đảm tương đương** .NET `ProcessStartInfo.ArgumentList`.
- Những tên file có embedded quotes/empty strings cần kiểm thử trên phiên bản thật.
- `--%` stop-parsing không tắt remote shell parser.
- Nếu gọi `cmd.exe /c ssh ...`, còn thêm CMD parser trước SSH.

Không sửa preference toàn phiên như “công tắc an toàn SSH”; chỉ rõ protocol và test đúng path được triển khai.

## 51. CMD ở local: `%VAR%` và caret là thêm một tầng

Một workflow trên Windows có thể gọi:

```text
cmd.exe /c
    → ssh.exe
        → remote POSIX shell
```

CMD có các quy tắc riêng cho `%NAME%`, delayed `!NAME!`, caret `^`, quote, `&`, `|` và các block. Những ký tự này có thể bị xử lý **trước khi SSH thấy arguments**.

### Vấn đề thực tế

- `%PATH%` mở rộng ở CMD local.
- Dấu `^` có thể bị tiêu thụ khi parse.
- Lệnh trong batch có thể chịu thêm lượt mở rộng qua `call`.
- `cmd /c` lồng nhau cần hiểu từng tầng.
- Một remote quote dành cho sh có thể bị CMD giữ hoặc loại khác kỳ vọng.

**Không cố tạo một command string động hỗn hợp CMD + SSH + Bash cho file name tùy ý.** Dùng PowerShell/.NET API và SSH stdin/SFTP hoặc một ứng dụng SSH library có structured channels.

## 52. Windows OpenSSH Server có thể dùng PowerShell/CMD

Trên Windows, OpenSSH Server có thể được cấu hình dùng **default shell** khác nhau; PowerShell hoặc CMD có cú pháp khác POSIX sh. Cấu hình `DefaultShell` của Windows OpenSSH là một ví dụ về lựa chọn shell phía server theo tài liệu Microsoft.

Vì vậy:

```sh
ssh win-host 'printf "%s\n" "$HOME"'
```

**không phải** command portable cho mọi Windows host.

### Cách thiết kế

- Xác nhận remote OS và shell do server cấu hình.
- Với Windows remote PowerShell, sử dụng syntax PowerShell **tĩnh**, không cú pháp Bash.
- Với Windows CMD, chú ý `%VAR%`, `!VAR!`, quote/caret.
- Cân nhắc PowerShell Remoting, WinRM/SSH transport hoặc API quản trị có tham số.
- Nếu workflow đa nền tảng, cung cấp adapter rõ cho từng remote target.

Không đoán remote shell chỉ từ việc client đang chạy Bash hoặc PowerShell.

## 53. Remote PowerShell: biến môi trường khác POSIX

Trong PowerShell:

```powershell
$env:USERNAME
$env:USERPROFILE
```

khác cú pháp POSIX:

```sh
$HOME
```

Nếu ứng dụng gửi remote command tĩnh, nó phải dùng đúng syntax của **remote shell**.

### Lưu ý về quote

PowerShell single quotes thường cho literal string, double quotes thường hỗ trợ variable interpolation; nhưng khi PowerShell text đi qua SSH từ Bash/CMD, **local parser** vẫn có thể làm mất quote trước khi remote PowerShell thấy nó.

**Dấu quote ở remote PowerShell chỉ có hiệu lực nếu thực sự đến remote parser dưới dạng ký tự quote**.

## 54. PowerShell Remoting có tham số riêng

Trong hệ Windows/PowerShell đã thiết lập remoting và được phép quản trị, có thể dùng một cơ chế **parameterized script block** thay vì ghép command string:

```powershell
$value = 'Annual report & notes.csv'

Invoke-Command -ComputerName 'authorized-server' `
    -ScriptBlock {
        param($Text)
        Write-Output $Text
    } `
    -ArgumentList $value
```

### Ý nghĩa

- `$value` được truyền là **tham số** của script block, không thành source PowerShell do ghép chuỗi.
- Script block do tác giả kiểm soát.
- `Invoke-Command` sử dụng PowerShell Remoting, **không phải lời gọi `ssh remote "..."` thông thường**.
- Transport, authentication, session configuration, serialization và quyền phụ thuộc setup.
- `-ComputerName` theo bối cảnh WinRM; các phiên bản PowerShell hỗ trợ transport SSH có option như `-HostName` với giới hạn tương ứng.
- Remote cmdlets vẫn có parser/options của chính chúng; phải validate nghiệp vụ.

**Không triển khai remoting chỉ để làm lab**. Mục tiêu là nhận biết giao diện nhận parameters **tách code/data**.

## 55. Python subprocess gọi SSH: một giới hạn dễ bỏ qua

Python khuyến khích:

```python
subprocess.run([executable, arg1, arg2], shell=False)
```

để tránh shell local khi gọi native binary trực tiếp. Điều này đúng ở **phía local**, nhưng nếu executable là `ssh`, các arguments sau destination có thể bị SSH **ghép thành remote command string**.

Ví dụ mô hình:

```python
subprocess.run([
    "ssh", "lab-host",
    "printf", "%s", user_value
])
```

**không đủ để bảo đảm `user_value` trở thành đúng một remote argv**, vì ranh giới arguments có thể mất ở bước SSH/remote shell.

### Sửa ở protocol

Giữ remote command tĩnh, đưa data qua stdin:

```python
subprocess.run(
    ["ssh", "-T", "lab-host", "wc -c"],
    input=user_value,
    text=True,
    capture_output=True,
    check=True,
)
```

Đây là mẫu minh họa, chỉ dùng host đã được ủy quyền. `input=` khiến Python ghi data vào stdin của SSH, chứ **không** đưa data vào remote shell source.

## 56. Python: mẫu remote call chỉ với command tĩnh và timeout

Một mẫu có thêm xử lý:

```python
import subprocess

host = "lab-host"  # Host alias tĩnh đã được phê duyệt.
payload = "A&B; 'quoted'\nSecond line"

try:
    result = subprocess.run(
        [
            "ssh",
            "-o", "BatchMode=yes",
            "-o", "ConnectTimeout=10",
            "-T",
            host,
            "wc -c",
        ],
        input=payload,
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )
except FileNotFoundError:
    print("ssh executable not found")
except subprocess.TimeoutExpired:
    print("Remote invocation exceeded timeout")
else:
    print("ssh exit:", result.returncode)
    if result.returncode == 0:
        print("remote byte count:", result.stdout.strip())
```

### Giới hạn

- Để tính **bytes** chính xác, dùng `input=payload.encode("utf-8")` ở binary mode và không phụ thuộc text encoding mặc định.
- Một lần timeout không chứng minh remote process chưa làm side effect.
- `ssh` có thể cần `known_hosts`, key agent và policy đã chuẩn bị trước.
- Không log payload nếu chứa secret.
- `wc -c` là remote program; ví dụ chỉ hoạt động nếu host có tool phù hợp.

**Không khởi chạy ví dụ này tự động trong bài học**.

## 57. Python: truyền bytes không qua text re-encoding

Khi phải giữ dữ liệu byte-for-byte:

```python
import subprocess

payload = b"A&B\n\x00C"

result = subprocess.run(
    ["ssh", "-T", "lab-host", "wc -c"],
    input=payload,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    check=False,
    timeout=30,
)

if result.returncode == 0:
    print(result.stdout.decode("ascii", errors="replace"))
```

Điều kiện: host/tài khoản hợp lệ, remote `wc -c` có sẵn; dữ liệu được đưa qua **stdin pipe**. NUL byte trong payload **không thể** chuyển nguyên vẹn qua một shell variable thông thường, nhưng byte stream có thể mang nó.

Đây là ví dụ giáo dục về byte protocol, không phải hướng dẫn gửi secret cho host tùy ý.

## 58. Node.js: `spawn` không triệt tiêu remote shell

Trong Node.js:

```javascript
const { spawn } = require("node:child_process");

const host = "lab-host"; // Host alias tin cậy.
const child = spawn(
  "ssh",
  ["-T", host, "wc -c"],
  { shell: false, stdio: ["pipe", "pipe", "pipe"] }
);

child.stdout.on("data", chunk => process.stdout.write(chunk));
child.stderr.on("data", chunk => process.stderr.write(chunk));

child.on("error", err => {
  console.error("SSH launch failed:", err.message);
});

child.on("close", (code, signal) => {
  console.log("SSH ended:", { code, signal });
});

child.stdin.end(Buffer.from("A&B\n", "utf8"));
```

### Điều cần hiểu

- `shell:false` tránh **local shell layer** do Node thêm vào.
- SSH vẫn có remote command semantics riêng.
- `host` phải được xác thực/allowlist.
- `stdin.end()` gửi dữ liệu tới remote program rồi đóng stream.
- Production code cần xử lý stream errors, backpressure, timeout và cancellation.
- Nếu remote program không đọc stdin, dữ liệu có thể bị từ chối/trả lỗi.
- Cần kiểm tra exit code và không xem sự kiện `close` là thành công tự động.

**Không ghép user input thành `"ssh host " + dynamicCommand`**.

## 59. Go/Java/.NET cũng gặp cùng ranh giới

Các runtime như Go `os/exec`, Java `ProcessBuilder` và .NET `ProcessStartInfo.ArgumentList` đều có thể gọi `ssh` bằng **argv đúng ở phía local**. Nhưng SSH client vẫn có thể tạo một **remote command string**.

### Mô hình

```text
Go exec.Command("ssh", host, command, userValue)
        ↓
local argv đúng
        ↓
SSH creates remote command text
        ↓
remote shell parse
        ↓
userValue có thể mất ranh giới
```

### Giải pháp chung

- Executable local được chọn từ cấu hình tin cậy.
- Remote command **tĩnh**.
- Truyền data qua `stdin`/file transfer.
- Nếu cần nhiều fields, định nghĩa JSON/binary protocol có framing và validation.
- Giới hạn host/account/authorization.
- Phân biệt lỗi spawn, SSH transport và lỗi remote command.
- Không coi `ArgumentList` local là bằng chứng **argv cuối cùng** bảo toàn.

Bài toán này thuộc **giao thức remote execution**, không phải lỗi riêng của Python hay Node.js.

## 60. SSH exit status: tránh khẳng định quá mức

OpenSSH `ssh` thường trả **exit status của remote command**; nếu có lỗi client/connection, thường dùng `255`. Nhưng không nên dựa duy nhất vào số `255` để suy ra chắc chắn nguyên nhân nào: một remote program cũng có thể trả mã đó hoặc đường thực thi đặc biệt có thể làm status khó phân biệt.

### Cần quan sát

- Exit status local của `ssh`.
- Stderr SSH client về auth/host-key/connection.
- Stderr của remote program (có thể chuyển chung stream theo channel).
- Remote command có thật sự bắt đầu không.
- Lỗi có xảy ra giữa quá trình gửi data không.
- Remote side effect có thể đã xảy ra chưa.

**Đừng mặc định `ssh` timeout hoặc nonzero đồng nghĩa máy từ xa không làm gì.** Trước retry thao tác ghi/triển khai, đối soát trạng thái remote.

## 61. Pipeline có thể che lỗi SSH

Ví dụ:

```sh
ssh lab-host 'some-readonly-command' | grep pattern
```

Trong nhiều POSIX shells, status pipeline mặc định phản ánh command cuối (`grep`), không tự hiển thị đầy đủ status của `ssh`.

### Trong Bash, nếu policy cho phép

```bash
set -o pipefail
ssh -T lab-host 'some-readonly-command' | grep pattern
rc=$?
```

Ở đây `$?` phản ánh **pipeline theo pipefail**, không tự chứa từng status cụ thể. Nếu cần phân biệt SSH transport error với grep “không có dòng nào match”, dùng cơ chế thu riêng từng status hoặc chia pipeline thành từng bước có kiểm soát.

**Không để `tee`, `cat`, `grep` hoặc logger che nonzero SSH status trong CI**.

## 62. Command substitution cũng có thể che lỗi

Một script Bash:

```bash
output=$(ssh -T lab-host 'pwd')
```

có thể dùng output remote như dữ liệu cục bộ. Cần kiểm tra status của SSH:

```bash
if output=$(ssh -T lab-host 'pwd'); then
    printf 'Remote cwd captured\n'
else
    rc=$?
    printf 'SSH failed (rc=%s)\n' "$rc" >&2
    exit "$rc"
fi
```

### Chú ý

- Command substitution thường loại **trailing newline** khỏi output.
- Shell variables không thể giữ NUL bytes.
- Cần tránh log output chứa secret.
- Không dùng `eval "$output"` hoặc `sh -c "$output"` nếu output là dữ liệu.
- `pwd` là command đọc, nhưng `lab-host` phải là host được ủy quyền.

Không lấy một remote string rồi thực thi như shell code chỉ vì nó đến từ một máy được biết tên.

## 63. SSH client options khác remote command options

Lệnh:

```text
ssh [ssh-options] destination [remote-command]
```

có ít nhất hai parser option:

1. SSH client parse các option như `-o`, `-p`, `-T`, `-n`.
2. Chương trình đích parse arguments/flags của nó sau remote shell.

Một user input trông như `-o ...` ở vị trí host/SSH options có thể thay hành vi client nếu giao diện ghép argv sai. Một input trông như `--delete` tại remote `rsync` có thể ảnh hưởng ứng dụng đích nếu không được ràng buộc.

### Biện pháp

- Sử dụng **host allowlist** và options được code định nghĩa.
- Không nhận raw SSH options từ user.
- Giữ executable và command tĩnh.
- Kiểm tra option injection tại ứng dụng đích.
- Khi API hỗ trợ `--` kết thúc options, dùng đúng vị trí và chỉ theo contract; không giả định mọi client/remote command hỗ trợ giống nhau.
- Không dùng user path làm shell source.

**Shell injection và option injection là hai loại rủi ro khác nhau.**

## 64. Quoting không thay kiểm soát quyền remote

Dù command text được quote đúng, remote process vẫn có thể truy cập tài nguyên với quyền của remote account.

Điều cần xem:

- Remote user/account được phép làm gì?
- `sudo`, capabilities hoặc Windows token có đặc quyền nào?
- Remote cwd và filesystem permissions đúng không?
- Tác vụ có đi ra ngoài workspace bằng `..` hoặc symlink không?
- Remote API có đọc configuration khác theo HOME/PATH không?
- Network policy có hạn chế destination không?
- Dữ liệu có bị log ở client, server, shell history hay application không?

**Quoting đúng không phải sandbox, không chứng minh remote host tin cậy và không cấp authorization.**

## 65. Lỗi quoting và lỗi truyền dữ liệu cần phân biệt

| Triệu chứng | Có thể đang xảy ra ở tầng nào? | Cách kiểm tra |
| --- | --- | --- |
| `$HOME` in ra path local. | Local shell expansion. | So single/double quoting ở local; in local argv bằng lab. |
| `$HOME` in nguyên chữ. | Không có remote expansion hoặc remote không phải POSIX shell. | Kiểm tra remote shell/command tĩnh. |
| Tên file có space bị chia. | Quote bị tiêu thụ trước remote shell. | Dừng ghép string; dùng stdin/file/API. |
| Input chứa `'` làm vỡ command. | Local data được nhúng vào remote single-quoted source. | Xác định ranh giới code/data. |
| `*.txt` match file local. | Local globbing trước SSH. | Xem quoting phía local. |
| `*.txt` match file remote. | Remote globbing. | Xem remote cwd và shell. |
| `ssh -n` không gửi payload. | stdin SSH bị redirect từ null. | Dùng `-T` mà không `-n` cho pipe. |
| JSON/binary bị biến dạng. | PTY/newline/encoding/text parser. | Dùng byte stream không PTY và protocol rõ. |
| Code in local `sh -c` đúng nhưng remote sai. | Có thêm remote shell parse. | Vẽ toàn bộ lớp và kiểm tra data channel. |
| PowerShell local literal nhưng remote Bash mở rộng. | Hai shell có expansion ở hai thời điểm. | Ghi rõ parser và dấu quote tới mỗi tầng. |
| CMD `%VAR%` biến đổi trước SSH. | Percent expansion của CMD local. | Không đi qua CMD command string động. |
| Windows remote không hiểu `$HOME`. | Remote shell là PowerShell/CMD. | Xác nhận DefaultShell/OS. |
| `ssh` trả `255`. | Có thể lỗi kết nối/client hoặc status remote. | Kiểm tra stderr, host auth và lifecycle. |
| Job báo `0` dù SSH lỗi. | Pipeline/logger che status. | Thu status SSH trước xử lý output. |
| Remote `java` khác interactive. | PATH/startup context khác. | `command -v` và version trong remote invocation. |
| `scp` quoting khác tài liệu cũ. | SFTP vs legacy SCP mode. | Kiểm tra OpenSSH version và protocol mode. |
| `sudo` qua SSH hỏi password. | Remote authentication/policy. | Dùng quyền/command được ủy quyền; không tự vô hiệu xác thực. |
| Đúng host nhưng tool sai. | PATH/symlink/remote executable lookup. | Pin executable và xác minh nguồn tin cậy. |
| Retry sau timeout làm trùng thao tác. | Không có idempotency/reconciliation. | Kiểm tra remote state trước retry. |
| Text từ remote trở thành command local. | Dùng `eval`/`sh -c` trên remote output. | Parse output như dữ liệu, không thực thi. |

## 66. Lab 1 — Mô phỏng hai tầng shell hoàn toàn offline

Trên POSIX shell cục bộ:

```sh
payload="A&B; 'quoted'"

sh -c 'printf "child received: <%s>\n" "$1"' local-simulation "$payload"
```

### Giải thích

- Shell cha chuyển `$payload` như một argument.
- Shell con nhận script **tĩnh** qua `-c`.
- Trong script con, `$1` là **giá trị dữ liệu**.
- `"$1"` giữ nguyên một argument cho `printf`.
- Dấu `&`, `;`, quote không trở thành command separator vì chúng **không nằm trong shell source của child**.

**Đây là mô hình giao diện tham số**, không có SSH client. Nó minh họa điều mà một structured remoting API làm tốt; **không được suy SSH remote command hỗ trợ nguyên vẹn `$1` theo cách tương tự chỉ vì local `ssh` có nhiều argv**.

## 67. Lab 2 — In một command text, không thực thi

Trong Bash:

```bash
data="O'Reilly & team"

remote_text="printf '%s\n' '$data'"

printf 'Constructed text:\n%s\n' "$remote_text"
```

### Câu hỏi

- Tại sao chuỗi này không phải remote command an toàn?
- Lệnh trên có thực thi bất cứ text nào ngoài hai lời gọi printf tĩnh không?
- Cách xử lý đúng nếu muốn gửi `data` cho remote program?

**Đáp án:** Quote trong `data` làm remote source mất ranh giới; ví dụ chỉ **in string** và không thực thi string đó. Khi phải gửi dữ liệu, dùng stdin/file/protocol. Không dùng `eval "$remote_text"` hoặc `ssh host "$remote_text"` với input tùy ý.

## 68. Lab 3 — Giữ nguyên bytes qua pipe cục bộ

Không có network:

```sh
value="A&B; 'quoted'"
printf '%s' "$value" | wc -c
```

So với:

```sh
printf '%s\n' "$value" | wc -c
```

### Kỳ vọng

Lệnh thứ hai thường đếm **nhiều hơn một byte**, vì thêm newline. Số byte chính xác còn phụ thuộc encoding với text Unicode.

### Bài học

SSH có thể dùng chính loại byte stream này nếu remote program đọc stdin. Quoting của shell **không nhất thiết tham gia** vào xử lý bytes trong stdin.

## 69. Lab 4 — Local và child variable expansion

Trong POSIX shell:

```sh
HOME_FOR_LAB='/local/fake-home'
export HOME_FOR_LAB

sh -c 'printf "child env: <%s>\n" "$HOME_FOR_LAB"'

sh -c 'printf "literal: <%s>\n" "$1"' demo '$HOME_FOR_LAB'
```

Lệnh đầu in giá trị biến đã được child kế thừa trong environment. Lệnh sau in **literal `$HOME_FOR_LAB`** vì chuỗi đó được đưa vào `$1` như dữ liệu.

### Suy luận tương đương

SSH remote có thể nhận một command text chứa literal `$HOME` rồi tự mở rộng theo remote environment. Nhưng nếu local shell mở rộng `$HOME` trước, remote shell không còn cơ hội chọn giá trị của nó từ biến đó.

Không cần kết nối host thật để hiểu nguyên tắc.

## 70. Lab 5 — Nhận diện parse layer trong bảng

Phân tích các lệnh **chỉ trên giấy**, giả sử local Bash và remote POSIX shell:

| Ví dụ | Mở rộng quan trọng ở đâu? |
| --- | --- |
| `ssh host 'printf "%s\n" "$HOME"'` | Remote `$HOME`. |
| `ssh host "printf '%s\n' '$HOME'"` | Local `$HOME`, sau đó remote parse command string. |
| `ssh host 'ls *.txt'` | Remote globbing. |
| `ssh host ls *.txt` | Local globbing nếu có match trước SSH; sau đó remote có thể parse text. |
| `printf '%s' "$x" \| ssh -T host 'wc -c'` | Local expands x như data cho printf; remote `wc` đọc bytes. |
| `ssh -n host 'wc -c' < input.txt` | `-n` khiến stdin của SSH không truyền file như mong đợi. |

**Bài học:** Đọc dấu quote ở từng parser, không gắn nhãn chung là “đã escape”.

## 71. Lab 6 — Thử ký tự biên offline bằng argv observer

Với một máy có Python, đây là **mã minh họa để hiểu direct argv**, không cần SSH:

```python
import json
import subprocess
import sys

values = [
    "",
    "two words",
    "O'Reilly",
    'double "quote"',
    "A&B;C",
    "$HOME",
    "%PATH%",
    "Tên tệp tiếng Việt",
    "line1\nline2",
]

probe = "import sys,json; print(json.dumps(sys.argv[1:],ensure_ascii=False))"

result = subprocess.run(
    [sys.executable, "-c", probe, *values],
    capture_output=True,
    text=True,
    check=True,
    shell=False,
)

print(result.stdout)
```

### Nhận xét bắt buộc

Lệnh trên có thể giữ arguments riêng cho **native Python process trực tiếp**. Nếu thay `sys.executable` bằng `ssh` rồi thêm remote command, không thể mặc định những boundaries đó còn nguyên ở remote shell.

**Đừng thử việc SSH remote argv bằng cách ghép payload thành source và thực thi trên máy lạ**.

## 72. Lab 7 — Thiết kế một giao thức stdin

Một ứng dụng cần gửi cho remote service các trường:

```text
report_id = "2026-12"
file_name = "Annual report & notes.csv"
mode = "validate"
```

### Thiết kế hợp lý

1. Chọn remote executable/service **cố định**.
2. Tạo JSON object đúng schema ở client bằng JSON serializer.
3. Chuyển bytes JSON qua stdin hoặc file upload.
4. Remote program parse JSON như data.
5. Validate `mode` từ enum, `report_id` đúng contract và path thuộc root được phép.
6. Trả JSON response có status; caller kiểm tra SSH/transport exit code riêng.
7. Không dùng JSON field để tạo `sh -c` động.
8. Đảm bảo giới hạn payload và encoding.

**Câu hỏi:** JSON object có được đặt nguyên vào `ssh host "tool '$json'"` không?

**Đáp án:** Không nên. Nó quay lại bài toán nested quote. JSON nên đi qua **data channel**.

## 73. Lab 8 — Kịch bản giả lập “lỗi SSH” và “lỗi remote”

Giả sử hệ thống quan sát:

```text
Attempt 1: ssh exit 255, connection message
Attempt 2: ssh exit 2, remote tool reports invalid input
Attempt 3: ssh exit 0, remote tool reports success
```

### Phân tích

- Attempt 1: cần chẩn đoán SSH/connection/command status; không chắc remote side effect chưa xảy ra nếu kết nối đứt giữa tác vụ.
- Attempt 2: có thể là remote application error; cần đọc contract tool, không tự retry input sai.
- Attempt 3: có status thành công, nhưng với thao tác ghi quan trọng vẫn nên xác nhận hậu điều kiện.

**Không mặc định retry tất cả các mã khác 0.** Remote execution có thể đã cập nhật trạng thái dù caller không nhận được response.

## 74. Lab 9 — Mô phỏng bảng parser POSIX/PowerShell/CMD

Cho data:

```text
A&B
O'Reilly
%PATH%
$HOME
line1<newline>line2
```

Hãy điền:

| Data | POSIX shell source | CMD source | PowerShell source |
| --- | --- | --- | --- |
| `A&B` | Có thể là toán tử nếu không được giữ là data. | `&` có thể phân cách commands. | `&` có vai trò cú pháp riêng. |
| `O'Reilly` | Dấu `'` có thể đóng/mở quote. | `'` thường không có cùng nghĩa quote như POSIX. | `'` có vai trò string delimiter. |
| `%PATH%` | Thường là text literal nếu source POSIX. | Có thể bị variable expansion. | Thường là literal text; không phải cú pháp `$env:Path`. |
| `$HOME` | Có thể là variable expansion. | Thường không dùng `$` để expand env. | `$HOME` là cú pháp variable của PowerShell. |
| Newline | Có thể kết thúc command. | Có semantics command text riêng. | Có thể là statement separator tùy context. |

**Kết luận:** Không có một hàm escape dùng chung cho ba parser. Khi có thể, không tạo source text từ data.

## 75. Lab 10 — Phân biệt việc gửi file và chạy command

Tình huống A: Bạn muốn gửi một file CSV chứa dấu nháy, dấu xuống dòng và dấu `&` cho ứng dụng xử lý từ xa.

**Hướng tốt:** SFTP/file transfer với path được kiểm soát, sau đó gọi remote command tĩnh đọc file từ path được server/application cấu hình hoặc chuyển bytes qua stdin.

Tình huống B: Bạn muốn thực thi một script deploy do nhóm đã review trên máy được ủy quyền.

**Hướng có thể phù hợp:** Triển khai script có kiểm soát và gọi executable/script path cố định; log version, host, status; nếu chuyển qua SSH stdin thì nhớ đó là **source code tin cậy**, không phải data.

Tình huống C: Bạn nhận một đoạn shell script bất kỳ do user gửi và muốn “kiểm tra cú pháp” trên server production.

**Không nên:** Cho user script chạy qua `ssh host 'sh -s'` trên production. Cần sandbox hoặc parser/static validation ở môi trường được thiết kế cho untrusted code.

## 76. Quy trình chẩn đoán lỗi quote

Một workflow có thể thực hiện theo thứ tự:

1. **Vẽ đủ các tầng**: local shell, tool launcher, SSH, remote shell, wrapper, executable.
2. Xác định **command source** của từng tầng, không chỉ string nguyên thủy ở app.
3. Xác định data bắt đầu từ đâu và có được nhúng vào source ở đâu.
4. Đo local argv của chương trình gọi bằng observer offline khi cần.
5. Xác nhận remote OS/default shell và forced-command/subsystem policy.
6. Nếu remote command cố định vẫn lỗi, kiểm tra auth, host key, PATH, cwd, identity.
7. Nếu chỉ input có quote/newline gây lỗi, **thay data channel** thay vì thêm nhiều backslash.
8. Đối với file copy, kiểm tra `scp` SFTP/legacy mode và path semantics.
9. Kiểm tra stdin, `-n`, `-T`, PTY, encoding và EOF.
10. Chụp SSH exit status **trước** logging/grep/cleanup.
11. Kiểm tra remote tool status và output contract riêng.
12. Với thao tác ghi, xác minh state trước khi retry.
13. Kiểm thử trên host được cấp quyền và dữ liệu vô hại.
14. Ghi lại các giả định về shell, client version và protocol.

**Không dùng `set -x` hoặc verbose logs với secret thật** chỉ để nhìn command line, vì chúng có thể in dữ liệu nhạy cảm.

## 77. Các sai lầm thường gặp

| Sai lầm | Vì sao sai | Thay thế |
| --- | --- | --- |
| Thấy local command đã quote thì kết luận remote argv đúng. | Quote cục bộ bị tiêu thụ, SSH có thể ghép remote string. | Tách data qua stdin/file/API. |
| Dùng local `$HOME` để mô tả remote path. | Biến được mở rộng ở máy không mong muốn. | Remote code tĩnh với biến remote hoặc config remote. |
| Ghép path có dấu cách vào SSH command. | Remote shell chia word hoặc parse metacharacters. | File transfer/data protocol. |
| Dùng single quote đơn giản quanh input bất kỳ. | Input có `'` phá quote. | Không nhúng input vào shell source. |
| Dùng Bash quoting trên Windows remote CMD. | Khác parser. | Xác nhận remote shell và API đúng platform. |
| Thêm `sh -c` để “fix quoting”. | Thêm một parser và injection surface. | Bỏ shell layer không cần. |
| Dùng `eval` để thực thi output remote. | Đổi dữ liệu thành code local. | Parse text/JSON như data. |
| Dùng `Invoke-Expression` cho câu lệnh SSH. | Local PowerShell parse thêm một lượt. | Direct native invocation + stdin. |
| Tin Python SSH argv list bảo toàn remote argv. | SSH remote exec có command string. | Remote command tĩnh. |
| Thêm `ssh -n` khi pipe payload. | SSH không đọc stdin đã được pipe. | Dùng `-T` không `-n` khi gửi payload. |
| Dùng `ssh -tt` cho JSON/binary. | PTY có thể biến đổi stream. | Không cấp PTY cho data protocol. |
| Dùng `sh -s` để gửi untrusted file. | Nội dung được thực thi như script. | Parser dữ liệu/file transfer. |
| Coi Base64 là cơ chế chống injection. | Decode rồi có thể bị eval; parser vẫn tồn tại. | Data channel và validation. |
| Dùng `StrictHostKeyChecking=no` khi SSH lỗi. | Bỏ bước xác thực host. | Cấu hình host key đáng tin. |
| Cho user nhập tùy ý SSH host/options. | Vượt authorization/routing policy. | Host alias allowlist. |
| Kết luận remote script không chạy vì SSH status 255. | Có thể lỗi connection sau side effect. | Đối soát remote state trước retry. |
| Parse `ls` để lấy file names tùy ý. | Không bảo toàn newline/escape và có glob khác. | SFTP hoặc file enumeration API. |
| Dùng `scp -O` vô điều kiện. | Chuyển sang legacy mode có parsing khác. | Xác nhận version/mode và mục đích. |
| Nghĩ remote PATH giống terminal local. | Shell startup/identity khác. | Đo remote process thực. |
| In toàn bộ environment remote vào CI log. | Lộ secret/internal data. | Chỉ log metadata đã redact. |
| Dùng `sudo sh -c` với dữ liệu động. | Parser đặc quyền thêm tầng nguy hiểm. | Helper ít quyền, code tĩnh, data riêng. |
| Dùng SSH quoting để bảo đảm quyền file. | Quoting không phải authorization/sandbox. | ACL/UID/sandbox và path validation. |

## 78. Bài tập tự kiểm tra

### Bài 1 — Số tầng

**Hỏi:** Một lời gọi `Bash → ssh → remote sh → program` thường có bao nhiêu tầng shell parsing?

**Đáp án:** Ít nhất **Bash cục bộ và remote sh**, chưa tính parser của program; nếu gọi thêm `sh -c` thì có thêm tầng shell.

### Bài 2 — Local quote

**Hỏi:** Dấu quote đơn ở lệnh `ssh host 'echo "$HOME"'` có đến remote host dưới dạng chính cặp quote ngoài không?

**Đáp án:** Không. Local shell dùng cặp quote ngoài để nhóm từ và loại chúng khi tạo argv. Nội dung remote command có `echo "$HOME"`.

### Bài 3 — Remote `$HOME`

**Hỏi:** Trong ví dụ trên, `$HOME` được mở rộng ở đâu?

**Đáp án:** Ở remote POSIX shell, nếu remote thực thi command text đó theo semantics POSIX.

### Bài 4 — Local `$HOME`

**Hỏi:** Trong `ssh host "echo '$HOME'"`, `$HOME` được mở rộng ở đâu khi gọi từ Bash?

**Đáp án:** Local Bash mở rộng `$HOME` bên trong local double quotes trước SSH, rồi remote shell parse string kết quả.

### Bài 5 — SSH argv

**Hỏi:** `subprocess.run(["ssh",host,tool,data],shell=False)` có bảo đảm data là đúng một remote argv không?

**Đáp án:** Không. Local argv có ranh giới, nhưng SSH có thể ghép remote command arguments thành một string để remote shell parse.

### Bài 6 — Stdin

**Hỏi:** Vì sao truyền data qua stdin hữu ích?

**Đáp án:** Data không bị nhúng vào remote shell source; remote process đọc bytes theo giao thức đã định.

### Bài 7 — `-T`

**Hỏi:** `ssh -T` dùng làm gì?

**Đáp án:** Vô hiệu PTY allocation theo SSH client; nó không tắt remote shell parsing.

### Bài 8 — `-n`

**Hỏi:** Có nên dùng `ssh -n` khi cần pipe một CSV qua stdin?

**Đáp án:** Không, vì `-n` làm SSH không đọc stdin từ pipe như mong muốn.

### Bài 9 — `printf`

**Hỏi:** Vì sao dùng `printf '%s' "$value"` thay `printf "$value"`?

**Đáp án:** Mẫu đầu giữ format string tĩnh, không cho data trở thành printf format.

### Bài 10 — `sh -s`

**Hỏi:** Gửi untrusted text vào `ssh host 'sh -s'` có phải cách truyền data an toàn?

**Đáp án:** Không. Remote `sh` đọc text như shell source code.

### Bài 11 — `scp`

**Hỏi:** Vì sao một ví dụ quote remote path của SCP cũ có thể không phù hợp OpenSSH mới?

**Đáp án:** SCP hiện đại có thể dùng SFTP protocol mặc định, khác với legacy SCP mode có remote shell semantics.

### Bài 12 — `sftp`

**Hỏi:** SFTP loại bỏ mọi yêu cầu escape path ở phía client?

**Đáp án:** Không. SFTP client/batch command vẫn có parser riêng; API path-as-data giúp giảm lỗi.

### Bài 13 — Remote shell

**Hỏi:** Một SSH server Windows có chắc dùng Bash?

**Đáp án:** Không. Windows OpenSSH server có thể được cấu hình default shell là PowerShell/CMD hoặc chương trình khác.

### Bài 14 — PowerShell local

**Hỏi:** `Invoke-Expression` có phải cách sửa remote quote đúng không?

**Đáp án:** Không. Nó làm PowerShell local parse thêm, tăng rủi ro.

### Bài 15 — CMD

**Hỏi:** Vì sao `%PATH%` có thể bị biến đổi trước SSH khi gọi từ CMD?

**Đáp án:** CMD thực hiện percent-variable expansion ở tầng cục bộ.

### Bài 16 — Quoting

**Hỏi:** Có một hàm shell escape duy nhất áp được Bash, CMD, PowerShell và mọi SSH hop không?

**Đáp án:** Không. Mỗi parser khác nhau và có thể phân tích lại chuỗi ở nhiều thời điểm.

### Bài 17 — `eval`

**Hỏi:** Vì sao `eval "$remote_output"` nguy hiểm?

**Đáp án:** Nó biến output vốn là dữ liệu thành shell source tại máy local.

### Bài 18 — Globbing

**Hỏi:** `ssh host ls *.txt` có thể mở rộng wildcard ở đâu?

**Đáp án:** Ở local shell trước SSH, nếu glob match theo luật local shell; remote shell có thể xử lý tiếp command string kết quả.

### Bài 19 — Remote glob

**Hỏi:** `ssh host 'ls *.txt'` thường mở rộng wildcard ở đâu?

**Đáp án:** Ở remote shell trong remote cwd, nếu shell hỗ trợ globbing.

### Bài 20 — Environment

**Hỏi:** `export VAR=value` ở local có mặc định chuyển VAR tới remote command?

**Đáp án:** Không. Cần cơ chế cấu hình/forwarding được client/server cho phép hoặc data channel riêng.

### Bài 21 — PATH

**Hỏi:** Vì sao remote `java -version` có thể khác interactive SSH session?

**Đáp án:** Noninteractive shell có startup files/PATH/version manager behavior khác.

### Bài 22 — Host key

**Hỏi:** Tắt host-key checking có giúp remote quote đúng không?

**Đáp án:** Không. Nó làm giảm an toàn xác thực host, không thay parsing.

### Bài 23 — SSH status

**Hỏi:** `ssh` trả 255 có chứng minh remote không thay đổi dữ liệu không?

**Đáp án:** Không. Có thể là lỗi kết nối và không chắc side effect đã xảy ra hay chưa.

### Bài 24 — PowerShell Remoting

**Hỏi:** Lợi ích của `Invoke-Command -ScriptBlock {param($x)...} -ArgumentList $x` là gì?

**Đáp án:** Tách tham số data khỏi script block source theo giao diện remoting, không ghép data thành PowerShell command string.

### Bài 25 — Base64

**Hỏi:** Encode data bằng Base64 rồi chèn vào command string có tự bảo đảm an toàn không?

**Đáp án:** Không. Nó chỉ đổi biểu diễn data, không loại mọi parser, quyền và rủi ro eval sau decode.

### Bài 26 — `sudo sh -c`

**Hỏi:** Vì sao `ssh host 'sudo sh -c ...'` đáng chú ý?

**Đáp án:** Nó thêm shell parser ở ngữ cảnh có thể mang quyền cao; không nên đưa dữ liệu động vào source.

### Bài 27 — Multiple hops

**Hỏi:** Nếu lệnh đi qua `local Bash → ssh gateway → sh -c → ssh target → remote shell`, quote có đơn giản hơn không?

**Đáp án:** Không. Nhiều parser/hops hơn làm tăng khả năng mất ranh giới; cân nhắc `ProxyJump`/SSH config hoặc API truyền data thay vì lồng command strings.

### Bài 28 — Remote identity

**Hỏi:** Quote đúng có làm remote process bị giới hạn chỉ trong `$HOME` không?

**Đáp án:** Không. Quyền remote account/OS và path policy mới giới hạn truy cập.

## 79. Checklist trước khi gửi lệnh từ xa

- [ ] Đã xác nhận có quyền thao tác với host/account được chọn?
- [ ] Host identity được kiểm tra bằng SSH host key/known_hosts đáng tin?
- [ ] Có dùng host alias allowlist, không cho user tùy ý thêm `ssh -o` options?
- [ ] Đã vẽ đủ local shell, SSH client, remote shell, wrapper và executable cuối?
- [ ] Đã xác định remote OS và remote default shell?
- [ ] Có xác định forced-command/restricted-shell/subsystem policy?
- [ ] Đã biết local shell là Bash/Zsh/PowerShell/CMD?
- [ ] Đã phân biệt local quote bị tiêu thụ và literal quote gửi đi?
- [ ] Biến `$HOME`, `$PATH`, `%VAR%`, `$env:VAR` được mở rộng ở đúng máy?
- [ ] Có tránh ghép input không tin cậy vào remote command string?
- [ ] Remote command có thể giữ **tĩnh** không?
- [ ] Nếu cần data, có thể dùng SSH stdin/SFTP/API không?
- [ ] Nếu gửi script qua `sh -s`, script có được review/trust không?
- [ ] Có tránh trộn script source và payload trên cùng stdin mà thiếu framing?
- [ ] Nếu dùng `ssh -T`, có biết nó chỉ tắt PTY không?
- [ ] Nếu cần stdin payload, đã tránh `ssh -n`?
- [ ] Nếu không cần stdin, có ngăn SSH ăn input của loop cha không?
- [ ] Có tránh PTY khi truyền JSON/binary không?
- [ ] Có kiểm soát text encoding, newline, empty string và Unicode?
- [ ] Có tránh chuyển data chứa NUL qua shell variables?
- [ ] Có tránh `echo`/printf dynamic format làm biến đổi dữ liệu?
- [ ] Có chọn file transfer protocol đúng version nếu chỉ cần copy file?
- [ ] Với `scp`, đã xác minh SFTP/legacy mode?
- [ ] Với `sftp`, đã kiểm tra parser/path quoting phía client?
- [ ] Với `rsync`, đã kiểm tra versions và effect của options?
- [ ] Có tránh `eval`, `Invoke-Expression`, `sh -c` động, `cmd /c` động?
- [ ] Có loại tầng parser lồng nhau không cần thiết?
- [ ] Với Windows server, đã kiểm tra DefaultShell/PowerShell/CMD?
- [ ] Có kiểm tra PATH/cwd/version tool trong **remote invocation thực tế**?
- [ ] Nếu gửi environment, client/server có policy cho phép tên biến đó?
- [ ] Có giới hạn secret trong environment, argv và logs?
- [ ] Có dùng account và đặc quyền tối thiểu, không lạm dụng `sudo`?
- [ ] Có phân biệt SSH transport failure với remote exit status?
- [ ] Có thu status trước pipeline/tee/cleanup có thể che lỗi?
- [ ] Có timeout và không retry thao tác ghi trước khi đối soát state?
- [ ] Có kiểm tra test matrix cho space, quote, `%`, `!`, `$`, `&`, `|`, `;` và newline?
- [ ] Đã kiểm thử offline bằng argv observer/printf trước khi lên host?
- [ ] Không dùng host production để thử input chưa được kiểm soát?
- [ ] Có ghi rõ shell/client/server versions và protocol assumptions?

## 80. Tài liệu tham khảo

Tài liệu chính thức cần đối chiếu theo **đúng phiên bản và hệ điều hành**:

1. [OpenSSH manual — `ssh(1)`](https://man.openbsd.org/ssh): remote commands, `-n`, `-T`, `-t`, options và exit status.
2. [OpenSSH manual — `ssh_config(5)`](https://man.openbsd.org/ssh_config): client config, `SendEnv`, `SetEnv`, host aliases và trust policy.
3. [OpenSSH manual — `sshd_config(5)`](https://man.openbsd.org/sshd_config): server restrictions, `AcceptEnv`, forced commands và authentication policies.
4. [OpenSSH manual — `scp(1)`](https://man.openbsd.org/scp): SFTP default ở các bản hiện đại và legacy SCP mode.
5. [OpenSSH manual — `sftp(1)`](https://man.openbsd.org/sftp): SFTP commands, quoting và batch operation.
6. [OpenSSH manual — `sftp-server(8)`](https://man.openbsd.org/sftp-server): subsystem file transfer.
7. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): quoting, expansions, tokenization và command execution.
8. [GNU Bash Manual](https://www.gnu.org/software/bash/manual/): quoting, parameter expansion, pipelines và command substitution.
9. [Microsoft Learn — PowerShell `about_Parsing`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing): PowerShell parser và native argument passing.
10. [Microsoft Learn — Windows OpenSSH DefaultShell](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh-server-configuration): cấu hình server và lựa chọn shell.
11. [Microsoft Learn — `Invoke-Command`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/invoke-command): parameterized remoting script blocks.
12. [Python documentation — `subprocess`](https://docs.python.org/3/library/subprocess.html): local argv, stdin, stdout/stderr, timeout và status.
13. [Node.js documentation — `child_process`](https://nodejs.org/api/child_process.html): spawn, native args và streams.
14. [rsync manual](https://download.samba.org/pub/rsync/rsync.1): remote shell handling và `--secluded-args`.
15. [OWASP — OS Command Injection Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html): code/data separation và input safety.

**Giới hạn:** Đây là cách hiểu khái niệm cho OpenSSH và các shell phổ biến, không phải contract áp cho mọi SSH implementation, remote command wrapper, restricted shell, OS và version. Với file transfer, PowerShell remoting hoặc công cụ triển khai có giao thức riêng, cần ưu tiên tài liệu của chính công cụ đích. Không chạy lệnh kết nối hoặc thay đổi dữ liệu trên một máy từ xa nếu chưa có quyền và chưa xác định rõ host key, account và tác động.

## 81. Tổng kết

**Trích dẫn qua nhiều lớp là bài toán xác định ranh giới parser và thời điểm dữ liệu được chuyển thành cú pháp.** Local Bash, PowerShell hoặc CMD có thể mở rộng biến, bỏ dấu quote hoặc thay đổi chuỗi trước khi SSH được gọi. SSH client sau đó có thể đóng gói các remote command arguments thành một **command string**, còn remote shell lại phân tích nó theo luật và environment của **máy từ xa**. Nếu có `sh -c`, `cmd /c`, `sudo sh -c`, batch wrapper hoặc nhiều SSH hops, số tầng parsing tiếp tục tăng.

Một câu lệnh `ssh host 'printf "%s\n" "$HOME"'` minh họa việc giữ literal `$HOME` qua local shell để **remote** mở rộng; còn dùng local double quotes có thể khiến **local** mở rộng trước. Nhưng sự hiểu biết đó không có nghĩa nên nhúng **dữ liệu tùy ý** vào remote shell source rồi tự tính số dấu nháy cần escape. Đối với dữ liệu từ user, file name, CI hoặc API, cách bền vững hơn là **remote command tĩnh + stdin/file/SFTP hoặc remoting API có tham số**.

Khi triển khai automation, hãy phân biệt `ssh -T` với `ssh -n`, xác định remote shell và startup environment thật, kiểm tra host key, executable/path/permissions, thu exit status đúng trước pipeline, và đối soát trạng thái sau timeout trước khi retry. Hãy thử toàn bộ logic quoting bằng lab offline với dữ liệu vô hại trước, chỉ kết nối host được cấp quyền khi cần. **Càng ít lớp biến dữ liệu thành command source, workflow từ xa càng an toàn, dễ kiểm tra và dễ bảo trì.**
