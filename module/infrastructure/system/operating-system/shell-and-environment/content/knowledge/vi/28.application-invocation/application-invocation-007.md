# Gửi đầu vào và đóng stdin đúng thời điểm

## 1. Tình huống: đã gửi dữ liệu nhưng chương trình con vẫn không kết thúc

Một ứng dụng khởi chạy chương trình khác, gửi vài dòng qua **stdin** và gọi hàm chờ kết thúc. Không có kết quả, dù chương trình con không báo lỗi. Ví dụ chương trình con đang đọc mọi byte đến **EOF** rồi mới tính toán; bên gọi gửi đủ nội dung nhưng vẫn giữ đầu ghi stdin mở.

```text
Ứng dụng cha                      Chương trình con
    |                                   |
    |---- "alpha\nbeta\n" ------------->| đọc dữ liệu
    |                                   | chờ byte tiếp theo hoặc EOF
    |---- wait(process)                 |
    |         chờ con thoát             | vẫn chờ EOF
    |                                   |
    +------ hai bên cùng chờ -----------+
```

Sửa đúng thường là **ghi đủ input → đóng đầu ghi stdin của process con → đồng thời thu stdout/stderr nếu được redirect → chờ trạng thái kết thúc**. Tuy nhiên, đó không phải quy tắc cho mọi chương trình: chương trình tương tác có thể cần nhiều vòng hỏi–đáp và không nên nhận EOF trước khi hội thoại hoàn tất.

Bài **“Gửi đầu vào và đóng stdin đúng thời điểm”** thuộc chương **Gọi từ ứng dụng** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module nghiên cứu môi trường shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, exit code, script và sự khác nhau giữa Bash với PowerShell; ở đây trọng tâm là cách **ứng dụng gọi chương trình khác an toàn và có thể kiểm chứng**, độc lập với một ngôn ngữ lập trình cụ thể.

Sau bài học, bạn có thể:

1. Phân biệt stdin, stdout, stderr, pipe, EOF, newline, flush và close.
2. Chọn phương thức cung cấp input: inheritance, file, pipe, chuỗi trong bộ nhớ hay protocol tương tác.
3. Biết khi nào phải **đóng stdin** và vì sao **flush không thay thế EOF**.
4. Tránh deadlock khi cả input lẫn stdout/stderr của process con đều là pipes.
5. Áp dụng đúng mẫu gọi process trong Python, .NET/C#, Node.js, Go và shell.
6. Xử lý input lớn bằng streaming/backpressure, timeout, hủy process và cleanup.
7. Chẩn đoán các lỗi hang, broken pipe, sai encoding và exit status.

## 2. Ba luồng chuẩn là ba kênh độc lập

Một process thường có ba luồng chuẩn:

| Luồng | File descriptor Unix thông dụng | Hướng theo góc nhìn process con | Mục đích |
|---|---:|---|---|
| **stdin** | `0` | Đi **vào** process | Nhận dữ liệu, lệnh hoặc phản hồi |
| **stdout** | `1` | Đi **ra** process | Kết quả, dữ liệu giao tiếp |
| **stderr** | `2` | Đi **ra** process | Lỗi và thông báo chẩn đoán |

Trên Windows, standard handles có mô hình tương tự, dù không phải mọi chương trình đều sử dụng POSIX file descriptors. Một chương trình có thể đọc stdin, hoặc bỏ qua stdin; có thể viết stdout, stderr hoặc file riêng.

**Đóng stdin của con không đồng nghĩa đóng stdout và stderr của con.** Cha có thể báo hết input qua stdin nhưng vẫn cần đọc kết quả và lỗi từ những đầu pipe khác.

## 3. Pipe nối đầu ghi của cha với đầu đọc của con

Khi ứng dụng tạo một child process với stdin dạng pipe:

```mermaid
flowchart LR
    A["Ứng dụng cha"] -->|"write bytes"| B["Pipe: đầu ghi phía cha"]
    B --> C["Pipe: đầu đọc phía con"]
    C --> D["stdin của chương trình con"]
    D --> E["Tính toán"]
    E -->|"stdout"| F["Cha đọc kết quả"]
    E -->|"stderr"| G["Cha đọc lỗi"]
```

Hệ điều hành quản lý pipe như một vùng đệm hữu hạn với những handles/file descriptors. Bên ghi có thể bị chặn khi bên đọc không tiêu thụ đủ nhanh. Bên đọc có thể bị chặn nếu chưa có dữ liệu mới **và** vẫn còn đầu ghi đang mở.

Đây là nguyên tắc nền tảng của mọi ví dụ ở bài này: **trạng thái đầu ghi của pipe ảnh hưởng trực tiếp tới khả năng bên đọc nhận EOF**.

## 4. EOF là điều kiện của luồng, không phải một byte đặc biệt

**EOF** (*end of file / end of stream*) có nghĩa bên đọc được thông báo **không còn dữ liệu nào tiếp theo** trong luồng theo cơ chế I/O tương ứng.

Trên một anonymous pipe thông thường, bên đọc nhận EOF khi **mọi đầu ghi còn tham chiếu tới pipe đó đã đóng** và dữ liệu đang đệm đã được đọc hết. Nếu một process khác vô tình kế thừa bản sao đầu ghi, EOF có thể chưa đến dù cha tưởng đã đóng rồi.

```text
Input bytes:    a l p h a \n b e t a \n
EOF event:      [không còn writer; đọc hết dữ liệu được đệm]
Không có byte:  0xFF, '\0' hoặc ký tự 'EOF' mang nghĩa phổ quát
```

API đọc thường biểu diễn EOF bằng số byte đọc bằng 0 hoặc một giá trị trả về đặc biệt; cách cụ thể phụ thuộc API. **Một chuỗi dữ liệu rỗng theo protocol không đồng nghĩa EOF của transport.**

## 5. Newline không phải EOF

Nếu chương trình con đọc từng dòng (ví dụ `readline()`), ký tự kết thúc dòng như LF `\n` có thể khiến một lần đọc trả về. Nhưng nếu chương trình đọc **tới EOF**, thêm một newline ở cuối vẫn không làm nó kết thúc.

```text
"alpha\n"  = một dòng có dấu kết thúc dòng
"\n"       = một dòng rỗng có newline
""         = không có byte dữ liệu mới tại thời điểm này
EOF        = bên ghi đã hoàn tất luồng
```

Tùy protocol, có chương trình dừng khi nhận dòng `quit\n`, có chương trình dừng khi nhận EOF, và có chương trình xử lý khối bytes theo độ dài cố định. **Phải đọc hợp đồng input của executable đích**, không tự giả định mọi công cụ chỉ cần một newline.

## 6. Flush khác close như thế nào?

Các thư viện stream có thể thêm bộ đệm **trong user space** trước khi bytes được chuyển vào pipe của hệ điều hành.

- **Write:** thêm dữ liệu vào stream/buffer; có thể chưa hiện ở phía con ngay.
- **Flush:** yêu cầu đẩy dữ liệu đã buffer xuống các lớp bên dưới theo API; **không tuyên bố hết luồng**.
- **Close/end:** kết thúc việc ghi, thường flush nội dung còn lại và giải phóng handle; khi không còn writer khác, con có thể nhận EOF.
- **Wait:** chờ child thoát; không tự đảm bảo stdin đã đóng trong mọi runtime/API.

Ví dụ tình huống: cha `write("hello\n")` rồi `flush()` có thể đủ để con nhận một **dòng lệnh tương tác** và trả lời, nhưng một công cụ `readAll()` vẫn cần EOF trước khi hoàn tất.

Một số APIs tách đóng stream khỏi đóng file descriptor nền; hãy xác định thư viện đang sử dụng có thực sự đóng đầu ghi pipe hay không.

## 7. Close stdin là tín hiệu kết thúc đầu vào, không phải yêu cầu kill process

Bên gọi thường sở hữu **đầu ghi** stdin pipe. Khi đóng đầu này:

1. Các bytes đã được ghi thành công vẫn có thể còn trong pipe và sẽ được con đọc tiếp.
2. Sau khi đọc hết bytes và không còn writer, con có thể nhận EOF.
3. Con có thể tính toán, ghi stdout/stderr, chạy cleanup hoặc trả exit status.
4. Cha tiếp tục đọc output và chờ process kết thúc.

**Không nhầm `close(stdin)` với `terminate(child)`.** Terminate hoặc kill process là hành động độc lập, có thể làm mất output, không flush state và gây cleanup khó kiểm soát.

## 8. Sơ đồ trình tự đúng cho chương trình đọc toàn bộ stdin

```mermaid
sequenceDiagram
    participant P as Ứng dụng cha
    participant C as Child process
    P->>C: Spawn với stdin pipe
    P->>C: Write input bytes
    P->>C: Close đầu ghi stdin
    Note over C: Đọc hết bytes, nhận EOF
    C-->>P: stdout/stderr
    C-->>P: Process exit
    P->>P: Drain output, kiểm tra exit code
```

Sơ đồ đơn giản phù hợp với input/output nhỏ. Nếu cả stdout và stderr được redirect, **cha nên đọc chúng đồng thời với việc ghi input**, không đợi đóng stdin mới bắt đầu đọc trong mọi trường hợp: child có thể ghi output trước khi tiêu thụ input và bị chặn bởi buffer đầy.

## 9. Hợp đồng giao tiếp nào thật sự yêu cầu EOF?

| Dạng chương trình | Điều kiện thường giúp tiến lên | Khi nào đóng stdin? |
|---|---|---|
| **Batch filter** đọc hết file/stream | Nhận hết bytes và EOF | Sau byte cuối |
| Chương trình đọc từng dòng | Newline đủ để xử lý từng dòng | Khi không gửi dòng nào nữa |
| Bộ giải mã length-prefixed | Nhận đủ số byte theo header | Theo protocol, có thể đóng sau thông điệp cuối |
| REPL/interactive tool | Prompt, command, sentinel hoặc exit instruction | Sau khi hội thoại hoàn tất |
| Process bỏ qua stdin | Không đọc stdin | Có thể không tạo pipe hoặc cung cấp EOF ngay |
| Network/server process | Socket/protocol riêng | Không đồng nhất với stdin pipe |
| Tool chờ input từ terminal TTY | Terminal control và đôi khi pseudo-terminal | Cần xác định interactive protocol; pipe không luôn đủ |

Chương trình có thể vừa đọc stdin vừa dùng tệp cấu hình hoặc argument. Việc “gửi đúng bytes” không đảm bảo hành vi nếu args, working directory, environment hoặc encoding sai.

## 10. Ví dụ shell: `printf` tạo input rồi tự đóng pipe

Trên shell Unix-like:

```bash
printf 'alpha\nbeta\n' | wc -l
```

Thông thường `wc -l` in `2`. Khi `printf` kết thúc, shell/process pipeline đóng những đầu ghi phù hợp, `wc` đọc EOF và tính kết quả. Không cần gửi ký tự `EOF` trong nội dung.

So sánh:

```bash
printf 'alpha\nbeta\n' | cat
```

`cat` thường in nội dung ngay khi đọc, nhưng cũng kết thúc sau khi nhận EOF từ pipe. Thứ tự chính xác của log/flush có thể khác khi stdout trỏ tới terminal, pipe hoặc file.

## 11. `printf` chính xác hơn `echo` khi chuẩn bị dữ liệu vào

`echo` có quy tắc không thống nhất giữa shell/implementation đối với `-n`, backslash escapes và chuỗi bắt đầu bằng dấu `-`.

```bash
printf '%s\n' 'alpha'
printf '%s' 'no-trailing-newline'
```

Hai lệnh tạo dữ liệu khác nhau ở byte newline cuối. Nếu downstream parser chỉ đọc tới LF, mẫu thứ hai có thể khiến nó **tiếp tục chờ** cho tới EOF; nhưng sau khi `printf` hoàn tất, pipe vẫn nhận EOF nên parser có thể xử lý một dòng cuối không hoàn chỉnh hoặc bỏ qua, tùy hợp đồng.

Khi giao tiếp từ ứng dụng, xác định rõ **encoding**, newline conventions, escaping và có/không có delimiter cuối; đừng dựa vào thói quen dùng `echo`.

## 12. Redirect từ file giúp stdin có EOF tự nhiên

Nếu toàn bộ input đã nằm trong một file tin cậy, shell có thể redirect stdin:

```bash
# Minh họa cấu trúc; chỉ chạy nếu file input thuộc phạm vi bạn quản lý:
# some-tool --mode batch < "input.txt"
```

Child đọc file tới cuối và nhận EOF mà không cần ứng dụng cha giữ một writer pipe mở. Đây có thể là lựa chọn phù hợp cho input lớn đã có trên disk và không cần sinh dần.

**Nhưng đừng tự tạo file tạm cố định để né việc đóng stdin.** Nếu phải tạo file trung gian, dùng file creation an toàn, quyền tối thiểu và cleanup; với dữ liệu nhạy cảm cần kiểm soát path/ACL.

## 13. Here-document là một cách gửi input qua shell

Bash/sh thường hỗ trợ *here-document*:

```bash
cat <<'END_INPUT'
first line
second line
END_INPUT
```

Shell cung cấp nội dung cho stdin của command rồi hoàn tất nguồn input. Dấu quote trong `<<'END_INPUT'` giúp phần nội dung không bị shell expansion trong nhiều shell POSIX-like.

**Marker `END_INPUT` là cú pháp của shell, không phải một token mà `cat` đợi trong stdin.** Khi ứng dụng gọi executable bằng process API không qua shell, không có cơ chế here-document; ứng dụng phải tự ghi bytes/close stream, hoặc tạo input file phù hợp.

## 14. Here-string, pipe và tệp đầu vào không giống argv

Công cụ native có thể nhận dữ liệu qua **đối số dòng lệnh** (argv) hoặc **stdin**, nhưng hai kênh có semantics khác nhau:

| Cơ chế | Nguồn dữ liệu | Rủi ro/giới hạn |
|---|---|---|
| Argument trực tiếp | `tool --name value` | Giới hạn độ dài command line; có thể lộ qua process listing |
| Input file | `tool < file` khi shell hỗ trợ | Cần path/quyền/cleanup; công cụ có thể đọc hết theo ý |
| Pipe stdin | `producer \| consumer` | EOF khi writer đóng; có backpressure |
| Here-document | `tool <<'MARKER'` | Là tính năng parser của shell |
| Here-string | Cú pháp tùy shell | Có thể thêm newline; không portable |
| Process API stdin pipe | Cha tự ghi bytes rồi đóng | Phải quản lý writer, output, timeout và errors |

**Không lấy chuỗi command line làm nơi truyền dữ liệu lớn, binary hoặc secret** chỉ vì chưa quen stdin. Một số chương trình chỉ nhận tên file hoặc options và không đọc stdin; cần xem tài liệu của đúng executable.

## 15. stdin có thể kế thừa terminal, file, pipe hoặc rỗng

Khi khởi chạy process, bên gọi thường chọn một trong các chính sách:

1. **Inherit:** child dùng nguồn stdin của parent/launcher; nếu là terminal, nó có thể chờ người nhập.
2. **Pipe:** parent sở hữu đầu ghi, có thể gửi dữ liệu theo chương trình rồi close.
3. **File:** child đọc từ file handle được mở trước hoặc qua redirect.
4. **Null/closed input:** child nhận EOF ngay hoặc một nguồn không có dữ liệu theo API.
5. **Pseudo-terminal:** child thấy thiết bị kiểu terminal với quy tắc line editing/echo/signals khác pipe.

Đây là một quyết định **độc lập** với việc stdout/stderr được kế thừa hay redirect. Với lệnh không cần input mà chạy trong background/CI, lựa chọn null input có thể ngăn việc vô tình chờ terminal. Tuy nhiên nếu tool cần xác thực tương tác, đừng giả null input là giải pháp hoàn tất workflow.

## 16. Kiểm tra liệu chương trình có đang đọc terminal không

Nhiều công cụ đổi hành vi dựa trên `isatty(stdin)` hoặc khả năng nhận keyboard input. Khi stdin từ pipe, chúng có thể:

- Tắt prompt hoặc trả lỗi “interactive terminal required”.
- Đổi chế độ hiển thị progress/echo.
- Bật cơ chế batch processing.
- Dừng chờ password hoặc từ chối đọc secrets từ pipe theo chính sách.
- Đọc dòng khác với chế độ raw terminal.

```bash
# Chỉ minh họa cách người ta quan sát terminal trong shell POSIX:
if [ -t 0 ]; then
    printf 'stdin is a terminal\n'
else
    printf 'stdin is not a terminal\n'
fi
```

Không ép chương trình dùng pseudo-terminal chỉ để qua cơ chế hạn chế interactive authentication. Hãy dùng **phương thức noninteractive được công cụ hỗ trợ**, chẳng hạn token qua secret manager, file descriptor riêng hoặc giao thức API.

## 17. Terminal EOF khác pipe EOF

Trong một terminal Unix với cấu hình dòng chuẩn, người dùng thường nhấn **Ctrl+D** để khiến một lần đọc trả EOF khi đang ở đầu dòng chưa có dữ liệu. Đây không phải một byte literal `0x04` được ghi vào file input theo mọi trường hợp.

Trong CMD/console Windows, **Ctrl+Z rồi Enter** có thể được một số chương trình text-mode diễn giải như kết thúc nhập, nhưng tùy chương trình/runtime. Đừng coi phím tắt console là API dành cho một child process được điều khiển tự động.

**Ứng dụng gọi process bằng pipe phải đóng đúng đầu ghi/stream**, không gửi chuỗi `"Ctrl+D"` hoặc ký tự `^Z` rồi hy vọng mọi executable nhận EOF.

## 18. Đọc một dòng khác đọc toàn bộ stdin

Hai chương trình con có thể được viết như sau trong Python:

```python
# Child A: chỉ lấy một dòng.
import sys
line = sys.stdin.readline()
print("first:", repr(line))
```

```python
# Child B: chờ tới EOF để đọc toàn bộ.
import sys
content = sys.stdin.read()
print("all:", repr(content))
```

Với input `alpha\nbeta\n` nhưng **chưa đóng writer**:

- Child A có thể đã đọc được `alpha\n` và in kết quả.
- Child B có thể tiếp tục chờ, vì chưa biết input đã hết.
- Khi parent đóng writer và không còn bản sao nào, Child B có thể nhận EOF và hoàn tất.

Không dùng “đã in ra một dòng” làm bằng chứng process đã xử lý toàn bộ input hoặc đã kết thúc.

## 19. Python `subprocess.run(input=...)`: đường đi đơn giản cho dữ liệu vừa phải

Một ví dụ **cross-platform**, dùng chính Python interpreter đang chạy làm child, không truy cập mạng và không sửa file:

```python
import subprocess
import sys

child_code = (
    "import sys\n"
    "data = sys.stdin.read()\n"
    "print('chars:', len(data))\n"
    "print('repr:', repr(data))\n"
)

result = subprocess.run(
    [sys.executable, "-c", child_code],
    input="alpha\nbeta\n",
    text=True,
    encoding="utf-8",
    capture_output=True,
    timeout=10,
    check=True,
)

print(result.stdout, end="")
```

**Kỳ vọng:** child đọc `alpha\nbeta\n`, in `chars: 11` và `repr: 'alpha\nbeta\n'` (dấu `\n` trong repr là cách hiển thị ký tự newline). Hàm `subprocess.run` nội bộ quản lý giao tiếp, chuyển input tới child và báo EOF phù hợp trước khi chờ kết thúc.

Với `input=...`, không đặt thêm `stdin=...` theo cách xung đột; `subprocess.run` có hợp đồng rõ về việc dùng pipe để cung cấp input. `timeout=10` là giới hạn thời gian chờ, không là lời hứa child phải hoàn thành đúng 10 giây.

## 20. Python `input`: text và bytes phải thống nhất encoding

`subprocess.run` chấp nhận text hoặc bytes tùy cấu hình:

```python
import subprocess
import sys

command = [sys.executable, "-c",
           "import sys; print(list(sys.stdin.buffer.read()))"]

r = subprocess.run(
    command,
    input=b"\x00\x01\xff",
    capture_output=True,
    timeout=10,
    check=True,
)
print(r.stdout.decode("ascii").strip())   # [0, 1, 255]
```

Dùng **bytes mode** khi giao thức yêu cầu dữ liệu nhị phân. Trong text mode, runtime encode/decode theo `encoding` và có thể xử lý newline theo cách được tài liệu hóa.

**Đừng tự áp UTF-8 cho mọi executable.** Một công cụ Windows cũ có thể dùng code page; một chương trình khác dùng UTF-16LE hoặc byte protocol. Phải xác định encoding **của cả input lẫn output**, vì chúng có thể khác nhau.

## 21. Python `Popen.communicate(input=...)` vừa cấp input vừa thu output

Với `Popen`, `communicate` thường là phương thức an toàn cho **một lượt input có kích thước vừa phải** khi stdout/stderr được redirect:

```python
import subprocess
import sys

child = subprocess.Popen(
    [sys.executable, "-c",
     "import sys; s=sys.stdin.read(); "
     "print('received', len(s)); print('diagnostic', file=sys.stderr)"],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    encoding="utf-8",
)

try:
    stdout_text, stderr_text = child.communicate(
        input="one\ntwo\n",
        timeout=10,
    )
except subprocess.TimeoutExpired:
    child.kill()
    stdout_text, stderr_text = child.communicate()
    raise

print("exit code:", child.returncode)
print("stdout:", stdout_text.strip())
print("stderr:", stderr_text.strip())
```

`communicate(input=...)` xử lý trao đổi dữ liệu và đóng stdin đúng lúc theo API, đồng thời đọc output để hạn chế deadlock do hai pipes. Sau khi hoàn tất, `returncode` cho biết exit status của child.

**Giới hạn:** `communicate` buffer stdout/stderr trong bộ nhớ của parent, và `input` thường đã nằm trong memory. Với input/output lớn, phải thiết kế streaming và backpressure riêng.

## 22. Vì sao `Popen.wait()` trước khi close stdin có thể treo?

Mẫu dễ sai:

```python
# MẪU SAI, KHÔNG CHẠY:
#
# child = subprocess.Popen(command, stdin=subprocess.PIPE)
# child.stdin.write(b"payload")
# child.wait()  # child đang đợi EOF, parent đang đợi exit!
```

Nếu child dùng `read()` tới EOF, chỉ ghi bytes chưa đủ. Cha vẫn giữ `stdin` writer, nên child không biết luồng đã kết thúc.

**Sửa theo đúng workflow:** dùng `communicate(input=...)` cho input vừa phải; nếu cần streaming thủ công, flush/close writer sau lần ghi cuối, đồng thời drain stdout/stderr và cuối cùng chờ exit status. Đừng gọi `wait()` sớm trong khi còn một luồng mà child cần hoàn tất.

## 23. Một lần close đúng chỗ có thể kết thúc deadlock đơn giản

Sơ đồ cho child chỉ đọc stdin rồi thoát:

```text
ĐÚNG:
parent spawn
parent write(payload)
parent close(child.stdin)    # nói rằng sẽ không ghi thêm
child reads payload + EOF
child exits
parent wait()

SAI:
parent spawn
parent write(payload)
parent wait()                # parent vẫn giữ đầu ghi
child waiting for EOF
```

Sơ đồ không áp dụng nguyên xi nếu child viết nhiều output trước khi đọc hết input, hoặc parent cần tiếp tục hội thoại. Khi stdout/stderr cũng là pipes, nên dùng API thu/đẩy **đồng thời** thay vì chỉ đặt các lệnh theo hàng dọc.

## 24. `stdin=DEVNULL`: khi chương trình không cần nhập liệu

Với một command không yêu cầu stdin, Python có thể cung cấp EOF ngay thay vì để nó kế thừa terminal:

```python
import subprocess
import sys

result = subprocess.run(
    [sys.executable, "-c", "print('no stdin needed')"],
    stdin=subprocess.DEVNULL,
    capture_output=True,
    text=True,
    check=True,
    timeout=10,
)
print(result.stdout, end="")
```

Cách này hữu ích cho worker không tương tác hoặc CI job: child không vô tình chiếm input của terminal. Tuy nhiên nếu tool thực sự cần password hoặc xác nhận, nó có thể thoát lỗi khi stdin rỗng. **Đó là lỗi giao thức cần xử lý**, không nên tự viết “yes” vô hạn vào stdin để vượt qua prompt.

## 25. `shell=False` bảo toàn ranh giới arguments và tránh parser không cần thiết

Khi gọi executable từ một ứng dụng, tốt nhất là chuyển executable và **mảng args riêng** nếu API hỗ trợ.

```python
import subprocess
import sys

# Args rõ ràng; không xây chuỗi lệnh để shell tự parse.
cmd = [sys.executable, "-c",
       "import sys; print(repr(sys.argv[1]))",
       "name with spaces & symbols"]

result = subprocess.run(
    cmd,
    stdin=subprocess.DEVNULL,
    capture_output=True,
    text=True,
    timeout=10,
    check=True,
)
print(result.stdout.strip())
```

`subprocess` của Python mặc định dùng `shell=False`. Điều này tránh chèn thêm một parser shell cho dữ liệu, nhưng **không tự kiểm định semantic của executable**. Một đối số vẫn có thể là path nguy hiểm hoặc tùy chọn mà chương trình đích tự giải thích.

Đối với stdin, lợi ích tương tự: cung cấp dữ liệu qua bytes/text stream, **không ghép raw input vào shell command string**.

## 26. stdout/stderr bị chặn cũng có thể làm cả hai bên chờ nhau

Một deadlock khác xảy ra ngay cả khi cha **đã có kế hoạch đóng stdin**:

```text
Cha:  đang write input lớn → stdin pipe đầy → chờ child đọc
Child: đang write stderr lớn → stderr pipe đầy → chờ cha đọc
Cha:  chưa đọc stderr vì còn bận write
=> cả hai bị chặn trước khi có cơ hội close stdin
```

Đây là lý do **đọc stdout và stderr đồng thời** khi tự quản lý redirected pipes. Một mô hình phổ biến là event loop/async I/O, hoặc những tasks/threads riêng có chính sách buffer, backpressure và hủy rõ ràng.

Không giải quyết bằng cách tăng vô hạn kích thước pipe hoặc bỏ qua stderr. Pipe capacity hữu hạn, tùy OS và không phải contract phục vụ tính đúng của ứng dụng.

## 27. Thu stdout và stderr riêng để không làm hỏng dữ liệu

Nếu child trả JSON trên stdout và diagnostic trên stderr, việc merge hai luồng có thể tạo JSON không hợp lệ.

```text
stdout: {"count":2}
stderr: warning: fallback configuration used
```

Trong Python, `capture_output=True` hoặc `stdout=PIPE, stderr=PIPE` giúp giữ riêng hai luồng. Nếu dùng `stderr=subprocess.STDOUT`, bạn cố ý merge chúng — thích hợp cho một số log text, nhưng không thích hợp khi downstream parser yêu cầu stdout thuần dữ liệu.

Một lỗi được viết lên stderr **không luôn** tương đương exit code khác 0. Hãy kiểm tra **exit status theo hợp đồng của tool**, không chỉ việc stderr có nội dung.

## 28. Dùng timeout không đồng nghĩa mọi process con đều được dọn

Một API có timeout thường chặn việc **chờ mãi**, nhưng bạn vẫn phải biết chuyện gì xảy ra khi hết thời gian:

- Child có bị kill tự động không?
- Có process grandchild nào tiếp tục chạy không?
- stdin/stdout/stderr streams có được đóng không?
- Có cần drain output còn lại không?
- Có file tạm hoặc lock nào bị bỏ lại không?
- Có cần trả mã lỗi phân biệt timeout, cancel và child exit != 0 không?

Trong Python, `subprocess.run(timeout=...)` có hành vi dừng process được tạo và chờ hoàn tất theo API; còn ví dụ `Popen.communicate(timeout=...)` cần code tự kill/communicate khi timeout như bên trên.

**Không coi `timeout` là một transaction rollback toàn hệ.** Cần xử lý process tree, resource lifecycle và idempotency theo nghiệp vụ.

## 29. .NET/C#: `ProcessStartInfo` kiểm soát việc redirect stdin

Trong .NET, việc gọi native executable thường dùng `System.Diagnostics.Process` và `ProcessStartInfo`. Để ứng dụng ghi được stdin của child, thông thường cần:

- `UseShellExecute = false`.
- `RedirectStandardInput = true`.
- Nếu cần thu output, `RedirectStandardOutput/RedirectStandardError = true`.
- Xác định executable, arguments, working directory và encoding theo hợp đồng ứng dụng.

Khi một executable **không đọc stdin**, đừng tạo pipe chỉ để cho đủ ba luồng. Cấu hình luồng nên phản ánh nhu cầu giao tiếp, giúp giảm số handles và cơ hội chờ không cần thiết.

## 30. .NET 6+: gửi input, đóng writer và thu cả hai output streams

Đoạn C# sau yêu cầu .NET 6+ và có executable `python3` trên `PATH`; nó **không ghi file, không dùng shell để parse input**:

```csharp
using System;
using System.Diagnostics;
using System.Text;
using System.Threading.Tasks;

var start = new ProcessStartInfo
{
    FileName = "python3",
    UseShellExecute = false,
    RedirectStandardInput = true,
    RedirectStandardOutput = true,
    RedirectStandardError = true,
    StandardInputEncoding = Encoding.UTF8,
    StandardOutputEncoding = Encoding.UTF8,
    StandardErrorEncoding = Encoding.UTF8
};

start.ArgumentList.Add("-c");
start.ArgumentList.Add(
    "import sys; data=sys.stdin.read(); print('chars:', len(data))");

using var child = Process.Start(start)
    ?? throw new InvalidOperationException("Process failed to start.");

Task<string> stdoutTask = child.StandardOutput.ReadToEndAsync();
Task<string> stderrTask = child.StandardError.ReadToEndAsync();

await child.StandardInput.WriteAsync("alpha\nbeta\n");
child.StandardInput.Close(); // Kết thúc đầu ghi: cho child nhận EOF.

await child.WaitForExitAsync();
string stdout = await stdoutTask;
string stderr = await stderrTask;

Console.WriteLine(stdout.Trim());
Console.Error.Write(stderr);
Console.WriteLine($"Exit: {child.ExitCode}");
```

Các bước quan trọng:

1. **Bắt đầu đọc** stdout và stderr trước khi chờ process, tránh chúng làm nghẽn pipeline.
2. Ghi input theo encoding đã chọn.
3. `Close()` trên `StandardInput` để báo hết dữ liệu, không chỉ gọi `Flush()`.
4. Chờ child thoát và các tasks đọc output hoàn tất.
5. Dựa vào `ExitCode` và hợp đồng tool để quyết định thành công.

Ví dụ không có timeout/kill policy; **ứng dụng production phải bổ sung** timeout, cancellation, xử lý write failure và cleanup process nếu chương trình đích không phản hồi. `ArgumentList` không hiện diện trong mọi phiên .NET Framework cũ; cần kiểm tra runtime đích.

## 31. `WaitForExitAsync` và cancellation không tự thay nghĩa EOF

Trong .NET hiện đại, `WaitForExitAsync(token)` chờ process kết thúc có thể bị hủy. Nhưng việc token bị hủy **không có nghĩa child đã bị terminate**, và cũng không đảm bảo stdin pipe đã đóng.

Một chiến lược timeout/cancellation cần định nghĩa:

1. Ngừng gửi input mới.
2. Đóng writer nếu không còn dùng để trao đổi.
3. Nếu protocol hỗ trợ, yêu cầu dừng có trật tự.
4. Nếu quá deadline, cân nhắc terminate theo chính sách cho phép; không làm mất file/data quan trọng.
5. Thu/drain output còn lại, giải phóng handles và chờ trạng thái con khi cần.
6. Báo caller biết **canceled/timeout** khác child tự trả nonzero.

Phương thức `Kill(entireProcessTree: true)` có khả năng/phạm vi phụ thuộc OS và .NET version; **không coi đây là rollback giao dịch hoặc bảo đảm mọi grandchild kết thúc**.

## 32. Node.js: `spawn` tạo stdio streams cho child

Trong Node.js, `child_process.spawn` cho phép cấu hình `stdio` riêng:

```javascript
const { spawn } = require("node:child_process");

const code =
  "let input=''; process.stdin.setEncoding('utf8');" +
  "process.stdin.on('data', x => input += x);" +
  "process.stdin.on('end', () => console.log(input.length));";

const child = spawn(process.execPath, ["-e", code], {
  stdio: ["pipe", "pipe", "pipe"],
});

const output = [];
const errors = [];

child.stdout.on("data", chunk => output.push(chunk));
child.stderr.on("data", chunk => errors.push(chunk));

child.stdin.on("error", err => {
  console.error("stdin write failed:", err.code);
});

child.on("error", err => {
  console.error("spawn failed:", err.message);
});

child.on("close", (code, signal) => {
  console.log("exit:", code, "signal:", signal);
  console.log("stdout:", Buffer.concat(output).toString("utf8").trim());
  console.error("stderr:", Buffer.concat(errors).toString("utf8").trim());
});

child.stdin.end("alpha\nbeta\n", "utf8");
```

`child.stdin.end(...)` gửi bytes cuối rồi kết thúc writable stream theo API; child thấy EOF khi các writer đã kết thúc. Nó **khác `child.kill()`**. Việc gắn listeners output trước khi gửi input giúp không bỏ lỡ dữ liệu sớm từ child.

Bài sử dụng dữ liệu ngắn. Với input lớn, không nên gom vô hạn chunks vào mảng; thiết kế streaming và giới hạn bộ nhớ.

## 33. Node.js: `write`, `drain` và `end`

Writable stream có **backpressure**. Với Node.js:

```javascript
// Cấu trúc ý tưởng:
// const ok = child.stdin.write(chunk);
// if (!ok) await once(child.stdin, "drain");
// ...
// child.stdin.end();  // chỉ gọi sau chunk cuối
```

`write(chunk)` có thể trả `false`: buffer của writable stream đã chạm ngưỡng backpressure, nên producer cần giảm/tạm dừng và chờ tín hiệu thích hợp. Bỏ qua nó với input lớn có thể làm tăng memory pressure dù OS pipe vẫn hữu hạn.

**Lưu ý:** khi child đóng stdin sớm, bên ghi có thể nhận `EPIPE` hoặc `ERR_STREAM_DESTROYED`. Một code production phải xử lý lỗi/cancel đúng lúc, không đợi `drain` vô hạn nếu stream đã đóng hoặc hỏng.

`end()` dùng khi **không còn chunk mới**, không phải sau từng chunk của một protocol hội thoại nhiều lượt.

## 34. Node `exec` khác `spawn` khi output lớn

Node.js `exec` và `execFile` thường có cơ chế buffer output cùng `maxBuffer`, khác `spawn` cho phép đọc streams. Chọn API theo nhu cầu:

| Trường hợp | API thường phù hợp | Cảnh báo |
|---|---|---|
| Command đơn giản, output nhỏ | `execFile` hoặc `spawn` | Xác định args và timeout |
| Child nhận input stream | `spawn` với `stdio: 'pipe'` | Tự `end()` writer đúng lúc |
| Cần shell syntax | `exec`/`spawn` với shell có chủ đích | Không ghép untrusted strings |
| Output rất lớn | `spawn` + stream consumer | Backpressure, lỗi và memory budget |
| Dữ liệu binary | `Buffer` streams | Không tự encode qua text |

Đừng đổi `spawn` thành `exec("tool " + userInput)` để tiện truyền stdin; hành động ấy vừa thay giao thức, vừa tạo rủi ro shell injection.

## 35. Go: `exec.Cmd.Stdin` từ một Reader đã có EOF tự nhiên

Trong Go, khi input đã nằm trong một `io.Reader` như `strings.Reader`, `os/exec` có thể copy đến stdin của child rồi đóng writer sau khi Reader trả EOF:

```go
package main

import (
    "bytes"
    "fmt"
    "os/exec"
    "strings"
)

func main() {
    cmd := exec.Command("python3", "-c",
        "import sys; print('chars:', len(sys.stdin.read()))")
    cmd.Stdin = strings.NewReader("alpha\nbeta\n")

    var out bytes.Buffer
    var diagnostics bytes.Buffer
    cmd.Stdout = &out
    cmd.Stderr = &diagnostics

    if err := cmd.Run(); err != nil {
        fmt.Println("child error:", err)
        fmt.Println("stderr:", diagnostics.String())
        return
    }
    fmt.Print(out.String())
}
```

Ví dụ yêu cầu `python3` có sẵn. Không cần viết `StdinPipe` thủ công vì Reader có kết thúc rõ ràng. `cmd.Run()` quản lý việc chuyển dữ liệu và đợi child; mô hình này tiện cho input có kích thước hợp lý.

`bytes.Buffer` thu output trong bộ nhớ, nên không dành cho data không giới hạn; muốn streaming phải chọn Writers/Readers với quota và concurrency thích hợp.

## 36. Go `StdinPipe()`: phải `Close()` khi gửi xong

Khi cần sinh input dần, `cmd.StdinPipe()` trả một `io.WriteCloser` cho đầu ghi stdin child. Mô hình thường là:

```go
// Minh họa chu trình, không phải chương trình Go độc lập:
// writer, err := cmd.StdinPipe()
// if err != nil { return err }
// // Đồng thời cấu hình stdout/stderr, bắt đầu đọc output an toàn.
// if err := cmd.Start(); err != nil { return err }
// _, writeErr := writer.Write(payload)
// closeErr := writer.Close() // Khi child chờ EOF.
// // Tiếp tục drain stdout/stderr và cmd.Wait() đúng thứ tự.
// // Xử lý writeErr, closeErr và exit status riêng.
```

Với output pipes lớn, không gọi `cmd.Wait()` trước khi đã có cơ chế đọc output. Tài liệu `os/exec` có lưu ý về thứ tự `StdoutPipe`/`StderrPipe` và `Wait`: `Wait` đóng pipes sau khi process kết thúc, nên readers phải được phối hợp đúng theo API.

Nếu input dài, việc `Write` có thể block do backpressure; phải cho output có đường tiêu thụ đồng thời.

## 37. Rust: `drop` writable handle cũng là dấu kết thúc stdin

Trong Rust `std::process::Command`, có thể chọn `Stdio::piped()` cho stdin, lấy `child.stdin.take()` để ghi, rồi **drop** handle sau byte cuối:

```rust
use std::io::Write;
use std::process::{Command, Stdio};

fn main() -> std::io::Result<()> {
    let mut child = Command::new("python3")
        .args(["-c", "import sys; print(len(sys.stdin.read()))"])
        .stdin(Stdio::piped())
        .stdout(Stdio::inherit())
        .stderr(Stdio::inherit())
        .spawn()?;

    if let Some(mut input) = child.stdin.take() {
        input.write_all(b"alpha\nbeta\n")?;
        // input bị drop cuối block → đóng đầu ghi.
    }

    let status = child.wait()?;
    println!("Exit status: {status}");
    Ok(())
}
```

Ví dụ yêu cầu `python3`; stdout/stderr kế thừa terminal nên tránh phải xử lý hai output pipes trong đoạn tối giản. Nếu bật `Stdio::piped()` cả hai output streams, phải drain để tránh deadlock giống các runtime khác.

`drop` writer trong Rust đóng handle khi không còn owner; điều kiện EOF vẫn phụ thuộc **không còn bản sao writer ở process khác**.

## 38. PowerShell: pipeline vào native executable có thể chuyển đổi text

PowerShell pipeline truyền **objects**, nhưng khi kết nối tới chương trình native, PowerShell thường chuyển các objects đầu vào thành **text lines** theo quy tắc của phiên bản và `$OutputEncoding`:

```powershell
# Nếu có Python trên PATH:
# @('alpha', 'beta') | python -c 'import sys; print(repr(sys.stdin.read()))'
```

PowerShell làm nhiệm vụ gửi dữ liệu và kết thúc nguồn pipeline khi producer hoàn tất. Nhưng không được suy rằng Python nhận đúng bytes y hệt một file hoặc một `byte[]`: có thể có newline được thêm giữa các objects và encoding có thể khác giữa Windows PowerShell 5.1 và PowerShell 7+.

**Khi cần binary/exact-byte protocol**, chọn API stdin bytes hoặc file/stream có encoding rõ. Không dùng PowerShell object pipeline để gửi một gói binary mà không kiểm chứng conversion.

## 39. PowerShell `Start-Process -RedirectStandardInput` nhận input file

`Start-Process` có tùy chọn redirect stdin **từ đường dẫn file**, không phải API viết từng byte từ một string vào `Process.StandardInput`.

```powershell
# Cấu trúc minh họa; chỉ chạy khi file đã kiểm chứng và tool tin cậy:
# Start-Process -FilePath 'some-tool.exe' `
#     -RedirectStandardInput 'C:\data\input.txt' `
#     -NoNewWindow -Wait
```

Cách này không cần cha tự close writer pipe cho mỗi byte vì nguồn là file handle theo launcher, nhưng cần quản lý path, quyền và lifecycle. `Start-Process` flags/behavior khác giữa Windows và Unix, không mặc định mọi môi trường có `-NoNewWindow` hữu ích như nhau.

Để **ghi stdin theo thời gian thực** từ PowerShell, dùng `[System.Diagnostics.Process]` với `RedirectStandardInput` như API .NET và xử lý output streams đồng thời.

## 40. CMD/batch: `type file | tool` khác một app tự write stdin

Trong CMD trên Windows, có thể dùng `type` để đẩy nội dung file vào pipe:

```bat
@echo off
REM Chỉ minh họa nếu có file đầu vào do user quản lý:
REM type "input.txt" | some-tool.exe
```

CMD điều phối pipeline và đóng đầu ghi khi producer kết thúc. Nhưng `type` có đặc tính của công cụ text/console; không nhất thiết là cách đúng để truyền **binary** nguyên vẹn. Với binary phải dùng file input hoặc API bytes phù hợp.

Khi batch dùng `echo payload | tool`, `echo` thường thêm newline và quoting/metacharacters có thể làm thay đổi nội dung. Đừng dùng command text ghép từ untrusted input để mô phỏng pipe từ ứng dụng.

## 41. Shell pipeline tự quản lý close, nhưng exit code còn cần hiểu

Trong Bash:

```bash
printf '%s\n' 'alpha' 'beta' | wc -l
```

Shell thường thiết lập các pipe ends và đóng handles không dùng ở từng process. Producer kết thúc thì consumer có thể nhận EOF khi tất cả writers đã đóng.

**Nhưng exit status của pipeline không luôn là tập hợp trạng thái mọi stage.** Bash mặc định thường lấy status của stage cuối; `set -o pipefail` có thể thay cách tính. Nếu stage đầu bị broken pipe hoặc lỗi encoding, `wc` vẫn có thể in một con số nhưng pipeline nên bị coi là không đáng tin tùy nghiệp vụ.

Bài tập chương trình gọi process phải phân biệt: **gửi input thành công**, **consumer nhận EOF**, **consumer trả kết quả**, và **toàn pipeline thành công** là bốn điều kiện khác nhau.

## 42. Prompt interactive có thể đi qua stderr và không có newline

Một chương trình tương tác có thể viết:

```text
stderr: Password:
stdin:  [đợi người dùng gõ]
```

Prompt có thể không chứa `\n`, nên cha gọi `ReadLine()` chờ newline có thể chặn vô thời hạn dù prompt đã xuất hiện. Một số công cụ cố tình đọc từ terminal/device riêng thay vì stdin, đặc biệt với mật khẩu hoặc xác thực.

**Không tự động hóa login bằng cách đọc prompt và gửi password vào pipe khi công cụ không hỗ trợ workflow đó.** Dùng API/token/secret store hoặc noninteractive mode được tài liệu hóa. Nếu chương trình thực sự yêu cầu terminal interaction có chủ đích, phải dùng pseudo-terminal với thiết kế protocol an toàn, không chỉ bật một cờ redirect.

## 43. Giao thức phải xác định ranh giới thông điệp

Một pipe stdin đơn thuần cung cấp **dòng bytes có thứ tự**, không tự tách thành “message 1”, “message 2”. Child phải có quy tắc framing, ví dụ:

| Phương pháp framing | Child nhận biết kết thúc một message | Ưu/nhược điểm |
|---|---|---|
| **EOF-delimited** | Toàn bộ luồng kết thúc | Đơn giản cho một yêu cầu/batch; không hỗ trợ trao đổi nhiều lượt trên cùng stdin |
| **Newline-delimited** | Thấy LF hoặc quy tắc dòng | Dễ debug; phải escape hoặc cấm LF trong payload |
| **Length-prefix** | Đọc đủ N bytes theo header | Hỗ trợ binary, nhưng phải validate N và chống input khổng lồ |
| **Delimiter/sentinel** | Thấy token kết thúc hợp lệ | Phải escape hoặc bảo đảm token không xuất hiện trong dữ liệu |
| **Incremental parser** | Có đủ cấu trúc JSON/CSV/formats theo grammar | Phải xử lý encoding và dữ liệu chưa hoàn chỉnh |

**EOF là kết thúc stream, không phải giải pháp phân chia nhiều request độc lập** nếu còn muốn ghi tiếp vào stdin. Khi protocol cần nhiều vòng yêu cầu–phản hồi, dùng framing tường minh hoặc lập một process mới cho mỗi yêu cầu.

## 44. Không đóng stdin quá sớm đối với giao thức hội thoại

Một chương trình có thể đợi:

```text
child -> stdout: READY\n
parent -> stdin: OPEN session-1\n
child -> stdout: OK\n
parent -> stdin: DATA hello\n
child -> stdout: ACCEPTED\n
parent -> stdin: QUIT\n
child -> stdout: BYE\n
```

Nếu parent đóng stdin ngay sau `OPEN`, child có thể báo protocol error hoặc hiểu đó là client disconnect. Thứ tự đúng phụ thuộc **bản đặc tả protocol**: đọc prompt, gửi message hợp lệ, chờ response, gửi `QUIT` hoặc đóng khi hoàn tất.

Đừng dùng `ReadLine` trên stdout mà không biết child có newline; đừng dựa vào delay cố định `sleep 1` làm tín hiệu “child sẵn sàng”. Cần event, framing, timeout và state machine.

## 45. Không đóng stdin quá muộn đối với chương trình chờ EOF

Ngược lại, một bộ xử lý batch có thể đọc:

```python
# Child batch example:
import sys
data = sys.stdin.buffer.read()
print(len(data))
```

Nó không có cách biết bạn đã “ghi xong” nếu pipe vẫn có writer. Cha cần close hoặc kết thúc nguồn theo API. Một lời gọi `flush()` chỉ chuyển bytes đã buffer, không phát tín hiệu EOF.

**Đặt ranh giới chính xác:** “Tôi không còn message nào nữa” trong protocol cần được biểu diễn bằng `close stdin` hoặc một sentinel/length được protocol định nghĩa, tùy chương trình.

## 46. Nhiều writer/handle vô tình được kế thừa khiến EOF bị trì hoãn

Một lỗi khó thấy là cha đã đóng đầu ghi nhưng một process khác vẫn giữ **bản sao handle**:

```text
parent writer ----+
                  +----> pipe stdin của child A
helper writer ----+
                  |
             còn một writer mở
             → child A chưa thấy EOF
```

Trên Unix, descriptors có thể bị duplicate qua `dup` hoặc inherited qua `fork/exec` nếu close-on-exec/pipe setup sai. Trên Windows, khả năng handle inheritance và duplicate cũng cần được quản lý.

**Cách ngăn:** dùng thư viện spawn/process với handle inheritance được kiểm soát, đóng những bản sao không dùng và xác minh process tree. Đừng chỉ log “đã gọi close()” rồi kết luận pipe chắc đã có EOF.

## 47. Buffered input và output là hai hướng khác nhau

Một child có thể nhận đủ input nhưng output chưa xuất hiện vì chương trình con **buffer stdout** khi stdout là pipe thay vì terminal. Những điều cần phân biệt:

- Parent `Flush()` trên stdin: đẩy dữ liệu cha đã buffer.
- Child có buffer riêng trên stdout: có thể chưa gửi kết quả tới pipe.
- Child đang đợi EOF hoặc message delimiter: chưa bắt đầu xử lý.
- Parent chỉ đọc theo dòng: có thể đang chờ `\n` dù bytes output đã có.

Không tự chữa mọi trường hợp “output chậm” bằng cách đóng stdin; với protocol nhiều lượt, đóng sớm có thể phá phiên. Dùng chẩn đoán **chiều luồng nào đang chờ, bộ đệm ở đâu, và chương trình trông đợi sự kiện gì**.

## 48. Khi input lớn, streaming phải phối hợp backpressure

Nếu input hàng gigabyte, `communicate(input=huge_bytes)` hoặc `subprocess.run(input=huge_string)` không phải giải pháp tiết kiệm bộ nhớ. Một kiến trúc streaming thường cần:

1. Producer đọc/sinh từng chunk có kích thước giới hạn.
2. Ghi chunk vào stdin theo khả năng tiếp nhận của child.
3. Đồng thời drain stdout/stderr để child không bị tắc ở đầu ra.
4. Dừng producer khi child thoát, pipeline bị hủy hoặc write báo lỗi.
5. Close writer khi input **thật sự kết thúc**, không theo ngưỡng bộ đệm.
6. Đợi child, readers, tasks và cleanup theo một state machine rõ ràng.

Điểm mấu chốt: **backpressure không phải lỗi**; nó là cơ chế kiểm soát tốc độ. Lỗi xuất hiện khi producer bỏ qua backpressure, giữ vô hạn dữ liệu trong memory, hoặc khi hai bên cùng chờ mà không ai drain luồng còn lại.

## 49. Đừng đợi `ReadToEnd` của stdout rồi mới gửi stdin

Mẫu dễ deadlock:

```text
parent:
  spawn child, redirect stdin/stdout
  read stdout to EOF        # đang chờ child kết thúc/đóng stdout
  write stdin               # chưa bao giờ tới
  close stdin

child:
  read stdin to EOF         # đang đợi parent gửi input và close
  write stdout
```

Sai ở chỗ **thứ tự phụ thuộc lẫn nhau**. Cần bắt đầu I/O theo các luồng/task đồng thời hoặc dùng một API tổng hợp như Python `communicate` khi data vừa phải.

Ngoài deadlock, thứ tự này còn có thể khiến parent hiểu nhầm output rỗng là child lỗi, trong khi child chưa nhận được một byte input nào.

## 50. Đừng đọc stdout rồi bỏ mặc stderr

Một chương trình có thể ghi vài kilobytes stdout nhưng rất nhiều stderr. Nếu parent chờ `stdout.ReadToEnd()` còn stderr pipe đầy, child bị block và không thể đóng stdout → parent không nhận EOF trên stdout.

Vì vậy khi **cả hai output đều redirect**, cần drain cả hai cùng lúc hoặc dùng giải pháp thu output của runtime. Với API như `Process.BeginOutputReadLine`/`BeginErrorReadLine`, phải hiểu giới hạn line-oriented và phối hợp events/process exit đúng.

Không redirect stderr sang một file public hoặc ghi toàn bộ error records vào logs nếu có tokens, paths hoặc thông tin nhạy cảm.

## 51. Broken pipe: child kết thúc trước khi parent ghi xong

Khi child ngừng đọc/đóng đầu đọc stdin, parent tiếp tục ghi có thể gặp lỗi như:

- Unix-like: `EPIPE` hoặc `SIGPIPE` theo API/signal handling.
- Python: `BrokenPipeError` trong những thao tác ghi.
- Node.js: `EPIPE` hoặc stream error.
- Windows/.NET: lỗi pipe bị đóng/disposed hoặc I/O exception theo API.

Ví dụ một công cụ chỉ cần 10 bytes đầu rồi thoát thành công; parent đang cố gửi 1 MB. Lỗi ghi **không nhất thiết** có nghĩa child thất bại nghiệp vụ, mà có thể là hợp đồng “đọc tới đủ rồi dừng”.

Tuy nhiên phải quan sát **exit status và hợp đồng tool**; đừng nuốt mọi broken-pipe exception rồi báo thành công khi dữ liệu thật sự bị mất.

## 52. EOF trên stdin không xác nhận input đã được xử lý thành công

Ba việc khác nhau:

1. Parent ghi bytes thành công vào pipe.
2. Child đọc được và hiểu bytes theo protocol.
3. Child hoàn thành xử lý và trả exit status/response thành công.

`close(stdin)` chỉ nói parent không gửi thêm nữa; nó **không phải ACK**. Khi cần độ tin cậy, chương trình phải có response, exit status, checksum hoặc một giao thức xác nhận rõ ràng.

Nếu dữ liệu có tính chất giao dịch, còn cần idempotency, transaction và xác nhận persistent state. Một pipe được đóng đúng kỹ thuật không bảo đảm database đã commit.

## 53. UTF-8, code page và newline ảnh hưởng nội dung child nhận

Ví dụ text “Tiếng Việt” khi encode UTF-8 tạo nhiều bytes hơn số ký tự. Child đọc `N` bytes không giống child đọc `N` characters.

Vấn đề thường gặp:

- Parent encode UTF-8, child đoán một legacy code page.
- Parent dùng `\r\n` còn parser chỉ phân tách bằng `\n`.
- Một `TextWriter`/`StreamWriter` có `NewLine` theo OS/runtime.
- Child đọc binary nhưng parent vô tình thêm BOM hoặc chuyển đổi newline.
- Parent ghi một JSON object nhưng quên delimiter mà protocol yêu cầu.

**Giải pháp:** định nghĩa bytes/wire format và encoding trong hợp đồng; kiểm thử chuỗi Unicode, dữ liệu rỗng, newline cuối và bytes `0x00`. Với protocol binary, dùng byte APIs thay text writers.

## 54. Encoding của stdout có thể khác encoding stdin

Cấu hình `StandardInputEncoding` không tự làm child chọn cùng encoding cho stdout. Bên gửi và nhận phải thỏa thuận riêng cho **cả hai chiều**.

Ví dụ một chương trình có thể nhận UTF-8 từ stdin, nhưng diagnostic ra stderr theo code page của console Windows cũ. Decode stdout/stderr sai có thể sinh ký tự `�` hoặc lỗi giải mã; không nên “sửa” bằng cách đổi bytes input ngẫu nhiên.

Trong log, xác định **binary hay text**, encoding, newline và cách xử lý invalid byte sequences. Không lấy kết quả `repr` đã escape làm bằng chứng content bytes hoàn toàn không biến đổi.

## 55. Timeout, cancellation và kill phải có chính sách trạng thái

Một workflow có thể có những trạng thái:

```mermaid
flowchart TD
    A["Created"] --> B["Spawned"]
    B --> C["Sending input"]
    C --> D["Input complete / stdin closed"]
    D --> E["Draining outputs"]
    E --> F["Exited + outputs complete"]
    B --> G["Spawn failure"]
    C --> H["Write error / child closed pipe"]
    C --> I["Timeout/cancel"]
    E --> I
    I --> J["Request graceful stop if supported"]
    J --> K["Escalate terminate according to policy"]
    K --> L["Reap child and release handles"]
    G --> L
    H --> L
```

Khi cancel, không được tự tuyên bố “đã hoàn tất”. Hãy ghi lại input đã gửi tới đâu (nếu có thể biết), child status và liệu output đã drain trọn. Dừng một process có thể để lại file trung gian; việc dọn chúng phải nằm trong phạm vi resource mà job sở hữu.

## 56. Thực hành A — Bash pipeline nhận EOF khi producer kết thúc

Nếu máy có Bash hoặc một shell Unix-like và `wc`:

```bash
printf '%s\n' 'alpha' 'beta' | wc -l
```

Kỳ vọng: `2` (có thể có khoảng trắng đầu trong output tùy `wc`). `printf` viết hai dòng, kết thúc, và đầu ghi của pipeline được đóng; `wc -l` đọc tới EOF rồi báo số newline.

Câu hỏi: nếu thay `printf` bằng một producer **không bao giờ đóng stdout và không gửi thêm bytes**, `wc` có thể kết thúc không? Thông thường **không**, vì vẫn có writer mở và consumer đang chờ EOF.

## 57. Thực hành B — Python nhận chuỗi có hoặc không có newline

Chương trình con dưới đây đọc **toàn bộ stdin**, không đòi dòng cuối có `\n`:

```python
import subprocess
import sys

code = "import sys; data=sys.stdin.read(); print(repr(data))"

for payload in ["hello", "hello\n", ""]:
    completed = subprocess.run(
        [sys.executable, "-c", code],
        input=payload,
        text=True,
        encoding="utf-8",
        capture_output=True,
        timeout=10,
        check=True,
    )
    print("Result:", completed.stdout.strip())
```

Kỳ vọng lần lượt là `'hello'`, `'hello\n'` và `''` trong `repr`; cả ba lần đều **hoàn tất** vì `subprocess.run` kết thúc stdin sau khi gửi nội dung.

**Bài học:** byte newline và EOF là hai sự kiện khác nhau. `input=""` không phải chương trình con “chưa được gửi input”; API vẫn báo hết input trong workflow này.

## 58. Thực hành C — đọc bytes nguyên vẹn, bao gồm byte NUL

```python
import subprocess
import sys

code = "import sys; print(list(sys.stdin.buffer.read()))"

completed = subprocess.run(
    [sys.executable, "-c", code],
    input=b"\x00\xff\n",
    capture_output=True,
    timeout=10,
    check=True,
)

print(completed.stdout.decode("ascii").strip())
```

Kỳ vọng:

```text
[0, 255, 10]
```

Nếu dùng text pipeline với một chương trình tự giải mã UTF-8, byte `0xFF` riêng lẻ là byte không hợp lệ theo UTF-8 và có thể bị thay thế hoặc gây lỗi. **Binary input phải giữ dạng bytes**, không ép nó qua string tùy ý.

## 59. Thực hành D — tách stdout và stderr khi gọi ứng dụng

```python
import subprocess
import sys

script = (
    "import sys\n"
    "print('RESULT')\n"
    "print('DIAGNOSTIC', file=sys.stderr)\n"
)

done = subprocess.run(
    [sys.executable, "-c", script],
    input="",
    text=True,
    capture_output=True,
    timeout=10,
    check=True,
)

print("stdout:", done.stdout.strip())
print("stderr:", done.stderr.strip())
print("status:", done.returncode)
```

Kỳ vọng `stdout: RESULT`, `stderr: DIAGNOSTIC`, `status: 0`. Vì code trả thành công dù có diagnostic, bài chứng minh **có dữ liệu trên stderr không tự là lỗi exit code**.

Nhiệm vụ: giải thích vì sao không nên merge stderr vào stdout nếu stdout được downstream xử lý như một JSON/CSV payload.

## 60. Thực hành E — exit code khác 0 không phải EOF

```python
import subprocess
import sys

done = subprocess.run(
    [sys.executable, "-c", "import sys; sys.exit(7)"],
    input="hello",
    text=True,
    capture_output=True,
    timeout=10,
    check=False,
)

print("exit:", done.returncode)
print("stdout:", repr(done.stdout))
```

Kỳ vọng `exit: 7` và `stdout: ''`. Child đã nhận một **input stream được kết thúc theo API**, nhưng tự trả mã 7 theo logic. **EOF đúng không chứng minh chương trình thành công**.

Trong ứng dụng thực, nếu dùng `check=True`, Python có thể raise `CalledProcessError` với status khác 0; bắt đúng loại exception nếu cần phân biệt lỗi nghiệp vụ, timeout và spawn failure.

## 61. Thực hành F — timeout là một kết quả riêng

```python
import subprocess
import sys

try:
    subprocess.run(
        [sys.executable, "-c", "import time; time.sleep(2)"],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=0.2,
        check=True,
    )
except subprocess.TimeoutExpired:
    print("Child did not finish within the timeout.")
```

Đây là demo không có mạng hoặc side effects ngoài một child Python ngủ tạm thời. `subprocess.run` xử lý child theo timeout contract rồi báo `TimeoutExpired`; không coi nó như child tự trả exit code 1.

Trên máy cực kỳ tải hoặc runtime lạ, timeout có thể không chính xác tuyệt đối ở mức mili giây. Mục tiêu là thiết kế nhánh xử lý timeout, không đo benchmark.

## 62. Thực hành G — Node.js `end()` báo EOF cho chương trình con

Nếu có Node.js:

```javascript
const { spawn } = require("node:child_process");
const child = spawn(
  process.execPath,
  ["-e", "let s='';process.stdin.setEncoding('utf8');" +
         "process.stdin.on('data', x => s += x);" +
         "process.stdin.on('end', () => console.log(s.length));"],
  { stdio: ["pipe", "pipe", "pipe"] }
);

let out = "";
let err = "";
child.stdout.setEncoding("utf8");
child.stderr.setEncoding("utf8");
child.stdout.on("data", x => out += x);
child.stderr.on("data", x => err += x);

child.on("error", e => console.error("spawn error:", e.message));
child.stdin.on("error", e => console.error("input error:", e.code));
child.on("close", code => {
  console.log("exit:", code);
  console.log("output:", out.trim());
  if (err) console.error("diagnostics:", err.trim());
});

child.stdin.end("a\nb\n");
```

Kỳ vọng output `4` cho số **ký tự JavaScript** trong `a\nb\n`. Nếu bỏ `end()` và chỉ gọi `write()`, child có thể chờ `end` event của `process.stdin` nên không kết thúc.

Không dùng ví dụ này để gửi dữ liệu gigabyte; cả `out`/`err` được nối string vào memory.

## 63. Thực hành H — PowerShell pipeline text không thay stdin binary API

Trên PowerShell có Python:

```powershell
# Chỉ chạy nếu python được nhận diện trong PowerShell:
@('a', 'b') | python -c 'import sys; print(repr(sys.stdin.read()))'
```

Hãy quan sát `repr` thay vì tự khẳng định byte chính xác, vì PowerShell có cơ chế biến các objects thành text lines và encoding theo version. Chạy tương ứng trên Windows PowerShell 5.1/PowerShell 7+ có thể gặp khác biệt.

**Câu hỏi:** nếu cần gửi `b"\x00\xff"`, có nên dùng object pipeline như ví dụ này không? **Không nên** nếu chưa xác minh byte conversion; dùng process API nhận bytes hoặc input file nhị phân.

## 64. Thực hành I — phân loại ba thời điểm “đã xong”

Xét luồng sự kiện:

```text
T1: parent wrote all payload bytes into pipe
T2: parent closed stdin writer
T3: child printed "DONE" to stdout
T4: child exited with code 0
T5: parent drained all stdout/stderr and observed exit
```

Trả lời:

1. Thời điểm nào khiến child có thể nhận EOF sau khi tiêu thụ bytes? **T2**, nếu không có writer khác.
2. T1 có chứng minh child đã xử lý payload không? **Không**.
3. T3 có chứng minh child đã thoát không? **Không**.
4. T4 có chứng minh parent đã thu hết output chưa? **Chưa**.
5. Khi nào parent có đủ bằng chứng giao tiếp kết thúc theo mục tiêu? Thường **T5**, kết hợp exit status, output và hợp đồng ứng dụng.

Bài không chạy command; nó luyện tách **transport events** và **application-level success**.

## 65. Thực hành J — phân tích deadlock hai chiều không cần chạy code

Giả sử:

```text
parent: write 2 MiB vào stdin pipe; chưa đọc stderr.
child:  ghi 2 MiB diagnostics ra stderr; chưa đọc stdin.
OS:     hai pipe đều có sức chứa hữu hạn.
```

Parent và child có thể cùng chặn ở `write` như thế nào? Vì mỗi bên lấp đầy buffer mà bên kia chưa đọc. **Giải pháp:** drain stderr/stdout trong khi gửi input, tuân backpressure, đồng thời đặt timeout/cancel policy.

Không thử tạo lỗi deadlock thật trong shell của người học nếu chưa có cơ chế hủy; phân tích sơ đồ đủ để xác định nguyên nhân.

## 66. Bảng chẩn đoán khi stdin hoặc process không kết thúc

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Child đọc dữ liệu nhưng vẫn treo | Parent chưa close stdin, child chờ EOF | Xem trạng thái đầu ghi và API close |
| Đã `flush()` nhưng child vẫn chờ | Flush không phát EOF | Close/end writer khi input thật sự kết thúc |
| Đã close nhưng vẫn không có EOF | Một writer/handle khác còn mở | Kiểm tra duplicate/inherited handles |
| Thêm `\n` thì một response xuất hiện | Child đọc theo dòng | Xác nhận protocol framing/newline |
| Đã gửi `\n` nhưng child không thoát | Child đọc tới EOF hoặc chờ message khác | Kiểm tra readAll/sentinel/QUIT |
| Đóng stdin làm phiên chat chết | Child cần nhiều request/response rounds | Không end trước khi trao đổi hoàn tất |
| Child chờ input dù parent đã wait | Parent gọi `wait()` quá sớm | Gửi, close và drain trước khi wait |
| Parent write lớn bị block | stdin pipe đầy, child đọc chậm | Tôn trọng backpressure |
| Child không đọc thêm stdin | Child bị block khi ghi stdout/stderr | Drain cả hai output streams |
| Parent đợi `stdout.ReadToEnd` mãi | Child còn chờ stdin hoặc bị block bởi stderr | Sắp xếp concurrent I/O |
| Chỉ đọc stdout, process vẫn treo | stderr pipe đầy | Thu stderr đồng thời |
| Có output nhưng không có newline | `ReadLine` đang chờ delimiter | Dùng byte/char read hoặc protocol rõ |
| Output trễ khi stdin là pipe | Child buffer stdout khi non-TTY | Xem flush của child và chế độ buffer |
| Chương trình báo cần terminal | Tool yêu cầu TTY hoặc authentication riêng | Dùng API/noninteractive mode được hỗ trợ |
| Ctrl+D string không kết thúc | EOF không phải literal text | Close handle, không gửi tên phím |
| Python `Popen.wait` không về | Writer còn mở hoặc output pipe đầy | Dùng `communicate` hoặc concurrent drain |
| Python `communicate` hết bộ nhớ | Input/output quá lớn được buffer | Streaming với bounded buffers |
| Node `child.stdin.write` trả false | Writable backpressure | Pause producer, chờ drain/error |
| Node `EPIPE` | Child đã đóng input pipe | Xem exit/protocol; không retry mù |
| Go `StdinPipe` không về EOF | Chưa gọi `Close` | Close writer sau chunk cuối |
| Rust child chờ EOF | `ChildStdin` vẫn có owner | Drop/close handle khi xong |
| PowerShell pipe có newline lạ | Object-to-text conversion | Xác minh wire bytes/`$OutputEncoding` |
| CMD `echo` làm thừa newline | Echo thêm CRLF và parser shell | Dùng input file/API thích hợp |
| Input bị mojibake | Parent/child khác encoding | Đặt/kiểm tra encoding hai chiều |
| Child thoát 0 nhưng dữ liệu thiếu | Protocol/validation không kiểm tra input completeness | Xác nhận checksum/ACK/số bytes |
| Child thoát 7 dù EOF đúng | Lỗi nghiệp vụ theo hợp đồng executable | Phân tích exit code, stderr và response |
| Timeout nhưng process còn chạy | Timeout chỉ hủy wait | Áp stop/kill/reap policy |
| Output bị cắt khi kill | Chưa drain/flush hoặc signal ngắt xử lý | Dùng graceful stop nếu hỗ trợ |
| Process zombie/handles còn giữ | Không reap/Dispose đúng đường lỗi | Quản lý lifecycle và cleanup |
| CI treo nhưng terminal chạy tốt | stdin được kế thừa hoặc TTY khác | Dùng DEVNULL/pipe theo nhu cầu |
| Tool đọc file thay vì stdin | Hợp đồng tool dùng path argument | Kiểm tra docs, lựa chọn input channel |

**Câu hỏi đầu tiên khi debug:** child đang chờ **bytes, newline, EOF, prompt response, chỗ trống trên stdout/stderr hay một tài nguyên ngoài stdin**? Phân biệt đúng trạng thái chờ sẽ tránh việc thêm `sleep` hoặc kill process theo cảm tính.

## 67. Quy trình quyết định cách cấp stdin cho ứng dụng

```mermaid
flowchart TD
    A["Chuẩn bị gọi process"] --> B{"Child có thực sự đọc stdin?"}
    B -->|"Không"| C["Inherit có chủ đích hoặc DEVNULL"]
    B -->|"Có"| D{"Input đã là file lớn?"}
    D -->|"Có"| E["Redirect file và quyền phù hợp"]
    D -->|"Không"| F{"Một lượt, data vừa phải?"}
    F -->|"Có"| G["API communicate(input) hoặc tương đương"]
    F -->|"Không"| H["Streaming/interactive protocol"]
    G --> I["API gửi rồi close stdin"]
    H --> J["Framing, backpressure, concurrent output readers"]
    J --> K{"Đã gửi message cuối?"}
    K -->|"Chưa"| J
    K -->|"Rồi"| L["Close/end writer nếu protocol yêu cầu"]
    I --> M["Drain stdout/stderr"]
    L --> M
    E --> M
    C --> M
    M --> N["Observe exit status + output + error"]
    N --> O["Cleanup và phản hồi caller"]
```

Khi không biết child có cần input hay không, **đọc tài liệu công cụ hoặc tạo một test nhỏ có timeout**. Đừng giả định mọi command sẽ đọc hết stdin; một số tools bỏ qua hoặc đọc rất ít rồi thoát.

## 68. Quan sát đúng dữ liệu khi chẩn đoán mà không lộ secret

Khi cần ghi log của một process invocation, những thông tin hữu ích là:

- Executable ID/version, không nhất thiết toàn bộ command line nếu chứa secrets.
- Arguments **đã được phân loại**; che/redact token, URL credentials và paths nhạy cảm.
- stdin mode: inherit, DEVNULL, file, pipe hay pseudo-terminal.
- Đã ghi bao nhiêu **bytes được API xác nhận**, không suy child đã xử lý hết.
- Đã flush và **đóng writer lúc nào**, trạng thái của các writer khác nếu biết.
- Số bytes stdout/stderr đã thu, có bị truncate vì quota không.
- Exit code, signal, timeout/cancel/exception và thời điểm cleanup.
- Encoding/wire format và request ID để ghép các sự kiện đúng process.

Một mẫu log **minh họa**, không ghi payload:

```text
job=lesson-123 stdin_mode=pipe sent_bytes=11 writer_closed=true
job=lesson-123 stdout_bytes=13 stderr_bytes=0 exit_code=0 timeout=false
```

Trong hệ phân tán, timestamp nên dùng UTC rõ ràng và correlation ID. **Không log nguyên stdin** nếu chứa password, token, dữ liệu cá nhân hoặc tài liệu nhạy cảm; cả stdout/stderr cũng cần lọc.

## 69. Bảo mật khi dùng stdin: những điều nó giải quyết và không giải quyết

Đưa dữ liệu qua stdin thường tốt hơn đưa secret trực tiếp vào command-line arguments, nhưng không tạo ra kênh bí mật tuyệt đối:

- Process có quyền xem process memory, debug trace hoặc pipe handles vẫn có thể gây rủi ro.
- Child được gọi dưới identity không phù hợp có thể lạm dụng dữ liệu nhận.
- Log diagnostics của child có thể vô tình echo input ra stdout/stderr.
- Pipe descriptors/handles kế thừa không kiểm soát có thể truyền dữ liệu sang process khác.
- Một chương trình nhận input có thể tự tạo file tạm, dump core hoặc lưu request trên disk.
- Một shell trung gian có thể ghi text input vào history/log theo cách không mong muốn.

**Nguyên tắc:** truyền dữ liệu theo giao thức được công cụ hỗ trợ, dùng executable và args tin cậy, giới hạn privileges, không dùng shell evaluation cho input và quản lý secret lifecycle. Đóng stdin đúng lúc giúp **liveness và resource cleanup**, không thay authentication, authorization hoặc mã hóa dữ liệu.

## 70. Checklist thiết kế một process invocation có stdin

1. **Xác định child có cần stdin không**; nếu không, không tạo pipe thừa.
2. **Xác định input format**: bytes hay text, encoding, newline, framing.
3. **Phân biệt input args với stdin**; không dùng shell command text làm kênh data chung.
4. **Chọn executable và args riêng**, tránh shell parser trừ khi thực sự cần.
5. **Chọn input source rõ:** inherit, DEVNULL, file, pipe hoặc TTY.
6. **Nếu dùng pipe, xác định bên nào sở hữu writer** và trách nhiệm đóng nó.
7. **Không chờ child exit trước khi gửi xong input** của chương trình read-to-EOF.
8. **Đừng nhầm flush với EOF**.
9. **Đừng nhầm newline với EOF**.
10. **Đừng gửi `"EOF"` literal như một tín hiệu đóng stream**.
11. **Không close sau từng message** nếu protocol cần nhiều vòng giao tiếp.
12. **Close/end sau message cuối** khi workflow yêu cầu EOF.
13. **Đảm bảo không còn writer bị duplicate/inherited** ngoài ý muốn.
14. **Đọc stdout/stderr đồng thời** nếu đã redirect cả hai.
15. **Không gọi `ReadToEnd` trên output trước khi bắt đầu gửi input** khi child cần stdin.
16. **Không bỏ qua stderr pipe** chỉ vì ứng dụng muốn stdout thuần JSON.
17. **Tôn trọng backpressure** khi gửi input lớn.
18. **Giới hạn bộ nhớ** nếu dùng APIs buffer toàn bộ input/output.
19. **Không dùng `communicate` cho streams vô hạn** mà không có quota.
20. **Kiểm tra encoding cả input và output**, không chỉ phía cha.
21. **Phân biệt CRLF, LF và input không có trailing newline**.
22. **Không giả định PowerShell object pipeline bảo toàn arbitrary bytes**.
23. **Dùng `-LiteralPath`/quoting đúng** khi input source là file path.
24. **Không cho giá trị chưa tin cậy trở thành shell source** qua `eval`/`Invoke-Expression`/`cmd /c`.
25. **Xử lý broken pipe và child-exit-early** như một trạng thái riêng.
26. **Đặt timeout/cancellation có phạm vi** cho lời gọi có thể bị block.
27. **Không coi hủy `WaitForExitAsync` là đã kill child**.
28. **Có phương án graceful termination** trước khi cưỡng bức nếu protocol cho phép.
29. **Reap/Dispose process và đóng tất cả handles** sau khi hoàn tất/lỗi.
30. **Xác nhận exit code theo hợp đồng tool**, không chỉ thấy stdout.
31. **Không xem close stdin là ACK xử lý thành công**.
32. **Giới hạn log**, che input/output và command-line secrets.
33. **Đảm bảo temp input file có quyền/cleanup phù hợp** nếu dùng file thay pipe.
34. **Kiểm thử child không đọc input**, child đọc một phần, child chờ EOF và child ghi output lớn.
35. **Kiểm thử input rỗng, Unicode, NUL bytes, newline cuối, payload lớn**.
36. **Kiểm thử dưới CI và non-TTY** để tránh phụ thuộc terminal cá nhân.
37. **Ghi rõ environment/working directory** để ứng dụng chạy tái lập.
38. **Không tự chuyển sang PTY để vượt chính sách xác thực**.
39. **Phân biệt timeout, cancel, spawn failure, write failure và nonzero exit** trong error reporting.
40. **Xác nhận tài nguyên được cleanup đúng scope** ngay cả khi quá trình bị hủy.

## 71. Java `ProcessBuilder`: đóng `getOutputStream()` để child thấy EOF

Trong Java, `ProcessBuilder` tạo process con và `Process.getOutputStream()` trả stream mà **Java parent ghi vào stdin của child**. Tên gọi `OutputStream` ở đây theo góc nhìn parent, dễ gây nhầm với **stdout của child**.

```java
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

public class StdinExample {
    public static void main(String[] args) throws Exception {
        ProcessBuilder builder = new ProcessBuilder(
            "python3", "-c",
            "import sys; print(len(sys.stdin.read()))"
        );

        // Inherit output để ví dụ không cần tự drain hai output pipes.
        builder.inheritIO();
        // Khi inheritIO(), stdin cũng bị inherit; không thể dùng output stream
        // của parent để ghi. Vì vậy chọn riêng lại stdin pipe:
        builder.redirectInput(ProcessBuilder.Redirect.PIPE);

        Process child = builder.start();

        try (OutputStream input = child.getOutputStream()) {
            input.write("alpha\nbeta\n".getBytes(StandardCharsets.UTF_8));
        } // Close: nếu không còn writer khác, child nhận EOF.

        int code = child.waitFor();
        System.out.println("Child exit status: " + code);
    }
}
```

Ví dụ minh họa Java hiện đại và yêu cầu `python3`. `redirectInput(PIPE)` giữ stdin ở dạng parent writer, trong khi stdout/stderr inherit theo `inheritIO()`. Nhờ vậy không có pipes output riêng cần drain ở ví dụ nhỏ.

Nếu dùng `redirectOutput(PIPE)` và `redirectError(PIPE)`, parent phải đọc đồng thời các output streams khi có khả năng output nhiều. `Process.waitFor(timeout, unit)` trả trạng thái chờ theo thời hạn ở Java 8+, **không tự kill process** nếu hết hạn.

## 72. Một ca thực tế: chuyển đổi dữ liệu từ ứng dụng web qua chương trình native

Giả sử một backend nhận tài liệu text, gọi một chương trình chuyển đổi và trả về nội dung đã xử lý. Workflow an toàn cần ranh giới rõ:

```text
HTTP request
    → validate size, encoding và quyền truy cập
    → spawn executable đã xác minh với args tách biệt
    → bắt đầu thu stdout/stderr theo quota
    → stream request body thành stdin với backpressure
    → khi request body hoàn tất: close stdin
    → chờ child xử lý và trả exit status
    → validate output, giới hạn response size
    → response HTTP hoặc báo lỗi có phân loại
```

Điểm không được bỏ sót:

- Nếu HTTP client ngắt kết nối, backend phải **ngừng producer và hủy child theo policy**, không để process mồ côi đọc vô hạn.
- Nếu child xuất kết quả lớn, backend phải có giới hạn và chiến lược streaming để không giữ toàn bộ ở RAM.
- Nếu child trả status khác 0, không báo HTTP success chỉ vì đã gửi xong request.
- Nếu child bỏ qua stdin hoặc đóng sớm, backend phải xử lý broken pipe và xác định trạng thái đích.
- Không cho người dùng tùy ý chỉ định executable path hoặc arguments nhằm mở một shell.
- Không log nguyên tài liệu, tokens hoặc dữ liệu nhạy cảm; chỉ lưu metadata cần để debug.
- Nếu output được lưu bền, **ACK** chỉ sau khi workflow lưu trữ/kiểm tra đã thành công theo nghiệp vụ.

Thời điểm **đóng stdin** nằm ở cuối input stream thực sự, không phải khi HTTP handler vừa nhận header, và cũng không nên đợi process thoát rồi mới đóng.

## 73. Câu hỏi tự kiểm tra

1. stdin, stdout và stderr theo góc nhìn child khác nhau như thế nào?
2. Child nhận EOF khi pipe còn một writer handle mở không?
3. EOF có phải byte `0x04`, `0x1A` hoặc chuỗi `"EOF"` không?
4. Vì sao `write("hello\n")` không giống `close(stdin)`?
5. `flush()` có bảo đảm child thấy EOF không?
6. Child dùng `readline()` và child dùng `read()` chờ sự kiện nào?
7. Vì sao `printf` thường dễ dự đoán hơn `echo` khi tạo stdin?
8. Vì sao `wc -l` trong pipeline có thể chờ producer kết thúc?
9. Here-document marker thuộc shell hay protocol của child?
10. Khi nào nên dùng input file thay vì stdin pipe?
11. Khi nào nên dùng `stdin=DEVNULL`?
12. Vì sao việc child yêu cầu TTY không được giải quyết chỉ bằng pipe?
13. Ctrl+D tại terminal Unix có đồng nghĩa gửi một byte literal tới mọi child không?
14. Vì sao một chương trình tương tác có thể bị hỏng nếu close stdin sớm?
15. Giao thức EOF-delimited hỗ trợ bao nhiêu request độc lập trên một stream đã close?
16. Newline-delimited và length-prefixed framing khác nhau ở đâu?
17. Trong Python, `subprocess.run(input=...)` xử lý EOF như thế nào?
18. `Popen.communicate` giải quyết nguy cơ deadlock gì?
19. Vì sao `Popen.wait()` sớm có thể khiến parent và child cùng chờ?
20. Khi stdout và stderr đều redirect, có nên chỉ đọc stdout không?
21. Một chương trình có thể trả code 0 dù stderr có dữ liệu không?
22. Trong .NET, `RedirectStandardInput` cần kết hợp cấu hình nào của `UseShellExecute`?
23. Vì sao `StandardInput.Close()` là thao tác khác `WaitForExitAsync()`?
24. Hủy `WaitForExitAsync` có bảo đảm kill child không?
25. Trong Node.js, `child.stdin.end()` có nghĩa gì?
26. Khi Node.js `write` trả false, producer nên làm gì?
27. Sự kiện `close` của child process khác event `exit` ở góc độ stdio như thế nào?
28. Go `cmd.Stdin = strings.NewReader(data)` lấy EOF từ đâu?
29. Khi dùng Go `StdinPipe()`, ai phải đóng writer?
30. Rust `drop(child.stdin)` giúp child nhận EOF trong điều kiện nào?
31. PowerShell pipeline objects có luôn tạo bytes y như input file không?
32. `Start-Process -RedirectStandardInput` dùng file hay một writer tùy ý?
33. `cmd.exe` `echo text | tool` có thể thêm ký tự nào ngoài payload?
34. Vì sao stderr pipe đầy có thể khiến parent ghi stdin không tiến được?
35. Buffering của stdout ở phía child có làm kết quả hiển thị trễ dù input đã nhận không?
36. Vì sao prompt không có newline có thể làm `ReadLine` treo?
37. Broken pipe có luôn chứng minh child xử lý thất bại không?
38. Vì sao không thể lấy `close(stdin)` làm acknowledgment dữ liệu đã được commit?
39. Text encoding cho stdin có buộc stdout dùng cùng encoding không?
40. Tại sao truyền binary qua object pipeline có thể làm bytes bị đổi?
41. Có nên truyền password trực tiếp trong command-line args để tránh stdin phức tạp không?
42. Timeout khác child trả exit code 1 như thế nào?
43. Sau kill, cần kiểm tra những resources nào?
44. Nếu grandchild còn giữ stdin writer, EOF có thể đến trễ thế nào?
45. Vì sao một batch script chạy tốt ở terminal nhưng treo ở CI?
46. Khi streaming input lớn, cha phải xử lý backpressure và output thế nào?
47. Vì sao `getOutputStream()` của Java Process lại là đầu ghi cho stdin child?
48. Khi Java `inheritIO()` mà muốn ghi stdin, cần cấu hình lại stream nào?
49. Mã lỗi process, output dữ liệu và protocol acknowledgment có thay thế nhau không?
50. Nêu một trình tự an toàn từ spawn đến close stdin, drain outputs và kiểm tra status.

**Gợi ý đáp án:** (1) vào, ra kết quả, ra diagnostics; (2) không; (3) không; (4) newline kết thúc dòng, close báo hết stream; (5) không; (6) newline hoặc EOF vs EOF; (7) quy tắc escapes/newline rõ; (8) chưa có EOF; (9) shell; (10) input đã nằm trên disk/lớn và tool hỗ trợ; (11) child không cần đọc input; (12) TTY có terminal semantics khác; (13) không; (14) child cần thêm request; (15) một lượt kết thúc luồng; (16) ký tự phân tách vs số bytes; (17) gửi nội dung và kết thúc stdin theo API; (18) đọc outputs song song với cấp input; (19) child chờ EOF, parent chờ child exit; (20) không; (21) có; (22) `UseShellExecute=false`; (23) đóng writer vs chờ process; (24) không; (25) kết thúc writable stream; (26) pause/chờ drain hoặc xử lý lỗi; (27) close sau khi stdio streams đóng; (28) Reader trả EOF khi hết dữ liệu; (29) parent/caller sở hữu WriteCloser; (30) khi không còn writer khác; (31) không; (32) input file; (33) newline; (34) child block ở stderr, không đọc stdin; (35) có; (36) thiếu delimiter; (37) không nhất thiết; (38) EOF không xác nhận xử lý nghiệp vụ; (39) không; (40) object-to-text encoding; (41) không; (42) timeout là lỗi quản lý thời gian chờ; (43) child tree, pipe handles, file tạm, lock, outputs; (44) writer vẫn mở; (45) stdin inherit/TTY/protocol khác; (46) concurrent read và bounded writes; (47) parent ghi đến child; (48) redirectInput(PIPE); (49) không; (50) xác định contract → spawn với args rõ → đọc outputs đồng thời → write/close đúng protocol → chờ exit → verify → cleanup.

## 74. Kết luận

Khi ứng dụng gọi chương trình khác, **stdin là một luồng có vòng đời**, không phải một chuỗi văn bản cứ viết là xong. Parent cần biết child trông đợi newline, một message delimiter, số bytes xác định hay EOF. Với chương trình batch đọc toàn bộ stdin, thao tác quan trọng là **gửi đủ input rồi đóng đầu ghi** để child nhận EOF; với chương trình tương tác, phải giữ writer mở tới khi protocol thực sự hoàn tất.

**Flush không báo EOF, newline không báo EOF, và chờ process không tự thay thế việc đóng stdin.** Đồng thời, đóng stdin không bảo đảm child đã xử lý thành công: còn phải drain stdout/stderr, kiểm tra mã thoát hoặc ACK theo nghiệp vụ. Khi dữ liệu lớn, cần streaming và backpressure; khi timeout/cancel, cần cleanup đúng trách nhiệm; khi input nhạy cảm, phải quản lý identity, arguments và logging.

Trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, hãy luôn tách **ai sở hữu đầu ghi**, **bytes đã gửi đến đâu**, **khi nào stream kết thúc**, **chương trình con chờ điều kiện gì** và **kết quả đã được xác minh ra sao**. Tư duy ấy giúp cùng một workflow hoạt động dễ dự đoán trong Bash, PowerShell, Python, .NET, Node.js, Java, Go, Rust, service và CI.
