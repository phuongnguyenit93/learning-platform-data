# Giới hạn tương tác khi chạy script tự động

> **Chương:** Tương tác terminal
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Một script chạy thành công khi bạn gõ lệnh tại terminal nhưng lại bị treo trong CI/CD, cron, systemd hoặc Windows Task Scheduler. Thủ phạm có thể chỉ là một dòng `read`, `Read-Host`, yêu cầu xác nhận ghi đè, lời nhắc mật khẩu của `sudo`, lần đầu kết nối SSH hoặc công cụ tự mở trình chỉnh sửa. Khi không có người ngồi trước bàn phím, một lời nhắc tương tác có thể **đợi mãi**, trả EOF, bị lỗi ngay hoặc làm hỏng luồng dữ liệu, tùy chương trình và môi trường.

Muốn tự động hóa đáng tin cậy, ta phải phân biệt **script không tương tác** với **script không có TTY**, phân biệt `stdin` có dữ liệu với terminal có thể nhập từ người dùng, rồi biến mọi quyết định vận hành thành **tham số, cấu hình hoặc dữ liệu đầu vào có hợp đồng rõ ràng**. Tự động hóa tốt không “giả vờ người dùng nhấn Yes” cho mọi câu hỏi; nó xác thực đầu vào, **từ chối an toàn** khi thiếu thông tin và kết thúc bằng mã thoát thích hợp.

Bài học tập trung vào POSIX `sh`, Bash và cách chạy headless trong pipeline/CI, đồng thời so sánh PowerShell, CMD, SSH và các chương trình cần quyền hoặc thông tin xác thực. Ví dụ thực hành mặc định chỉ in hoặc đọc dữ liệu mô phỏng, không cài phần mềm, gửi mật khẩu, ghi đè file quan trọng hay hủy tiến trình ngoài phạm vi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **interactive shell**, **non-interactive shell**, **TTY/controlling terminal** và các kênh chuẩn `stdin`, `stdout`, `stderr`.
2. Giải thích vì sao một script có thể treo dù đã redirect stdin hoặc đang chạy trong CI.
3. Sử dụng `[ -t 0 ]`, `[ -t 1 ]`, `[ -t 2 ]` để kiểm tra descriptor có gắn terminal hay không.
4. Dùng `$-` trong Bash để xác định interactive shell mà không suy luận sai từ biến môi trường `TERM` hay `CI`.
5. Viết CLI nhận **tham số bắt buộc** và báo lỗi khi thiếu, thay vì tự hỏi người dùng trong automation.
6. Thiết kế chế độ `--from-stdin` chỉ đọc dữ liệu khi người gọi đã yêu cầu rõ.
7. Xử lý EOF, dòng rỗng, newline cuối, timeout và lệnh đòi nhập mà không treo vô hạn.
8. Biết giới hạn của `read -t`, `timeout`, `yes`, here-document và pseudo-terminal.
9. Sử dụng `sudo -n`, SSH `BatchMode=yes` và chính sách thông tin xác thực phù hợp.
10. Phân biệt lỗi do thiếu TTY, thiếu quyền, thiếu secret, thiếu file và lỗi nghiệp vụ.
11. Xây script POSIX `sh` hoạt động ổn định trong cron, CI và terminal.
12. Dùng `pwsh -NoProfile -NonInteractive -File ...`, `param(...)`, `Read-Host` và `try/catch` đúng ngữ cảnh.
13. Hiểu vì sao `set /p`/`choice` của CMD không phải giải pháp mặc định cho batch chạy theo lịch.
14. Kiểm thử cả terminal có TTY, pipeline dữ liệu, stdin rỗng, không có TTY và input không hợp lệ.
15. Áp dụng nguyên tắc **fail fast, không bypass bảo mật, không tự động xác nhận thao tác nguy hiểm**.

## 2. “Không tương tác” có nhiều ý nghĩa

Xét bốn tình huống:

| Tình huống | Có người nhập bàn phím? | `stdin` có thể có dữ liệu? | Có TTY? |
| --- | --- | --- | --- |
| Gõ lệnh ở terminal thông thường | Thường có. | Có, từ terminal hoặc redirection. | Thường có. |
| `printf 'abc\n' \| ./tool` | Không cần người nhập. | **Có**, qua pipe. | `stdin` thường **không** là TTY. |
| Cron/CI headless | Thường không có người chờ prompt. | Có thể là file, pipe hoặc EOF. | Thường không có controlling TTY. |
| SSH chạy một command với pseudo-TTY | Có thể không có người tương tác. | Tùy cách gọi. | Có thể có TTY dù chạy tự động. |

Từ bảng thấy ngay: **không có TTY không đồng nghĩa không có input**, và **có TTY không chứng minh có người sẵn sàng trả lời**.

### Những câu hỏi phải trả lời khi thiết kế CLI

- Lệnh có **bao giờ** được phép hỏi người dùng không?
- Nếu được hỏi, chỉ trong trường hợp nào và hỏi qua kênh nào?
- Nếu không có đầu vào, phải dùng giá trị mặc định hay trả lỗi?
- Ai cung cấp credential: người dùng, secret store hay agent đã xác thực?
- Thời gian chờ tối đa là bao lâu?
- Có thao tác nào nguy hiểm đến mức **không thể tự động xác nhận bằng một flag chung** không?

Không nên trộn mọi tình huống thành quy tắc “nếu không thấy terminal thì cứ chấp nhận Yes”.

## 3. Mô hình ba luồng chuẩn

Một tiến trình thường có ba file descriptor chuẩn:

- **FD 0 — stdin:** dữ liệu đầu vào, có thể đến từ terminal, pipe, file hoặc `/dev/null`.
- **FD 1 — stdout:** kết quả, có thể đi vào terminal, pipe hoặc file artifact.
- **FD 2 — stderr:** chẩn đoán và thông báo lỗi, có thể đi vào terminal hoặc CI log.

```mermaid
flowchart LR
    A["Nguồn input\nTTY / pipe / file / EOF"] -->|"FD 0"| P["Script / chương trình"]
    P -->|"FD 1"| O["Dữ liệu stdout\nCLI / pipe / artifact"]
    P -->|"FD 2"| E["Chẩn đoán stderr\nLog / CI"]
    T["Controlling terminal\ncó thể không tồn tại"] -.-> P
```

**Điều cần nhớ:** Redirection của stdin chỉ thay đổi một kênh; nó không nhất thiết loại bỏ **controlling terminal**. Một chương trình có thể tìm cách mở `/dev/tty` để hỏi người dùng ngay cả khi FD 0 đã trỏ tới file.

Vì thế, “đã redirect stdin” và “đã làm chương trình hoạt động hoàn toàn không tương tác” là hai khẳng định khác nhau.

## 4. Phát hiện terminal với `[ -t FD ]`

Trong POSIX `sh`:

```sh
if [ -t 0 ]; then
    printf 'stdin is a terminal\n'
else
    printf 'stdin is not a terminal\n'
fi

if [ -t 1 ]; then
    printf 'stdout is a terminal\n'
else
    printf 'stdout is not a terminal\n'
fi

if [ -t 2 ]; then
    printf 'stderr is a terminal\n' >&2
else
    printf 'stderr is not a terminal\n' >&2
fi
```

Toán tử `-t` kiểm tra file descriptor có gắn với terminal hay không tại thời điểm thực thi.

### Vì sao phải kiểm tra từng descriptor?

Khi chạy:

```sh
./tool.sh > report.txt
```

stdin có thể vẫn là terminal, còn stdout không còn là terminal. Khi chạy:

```sh
printf 'data\n' | ./tool.sh
```

stdin là pipe; stdout có thể vẫn là terminal. Khi CI thu cả stdout và stderr, **cả ba** có thể không phải terminal.

Một câu `[ -t 0 ]` không thể thay toàn bộ ba phép kiểm tra. Cũng không nên in ANSI spinner chỉ vì stdin là terminal; nếu muốn hiển thị tiến độ, cần xét **stdout/stderr đích** và capability thực tế.

## 5. Interactive shell và TTY là hai thuộc tính khác nhau

Trong Bash, ký tự `i` trong biến shell `$-` thường cho biết **phiên Bash đang interactive**:

```bash
case $- in
    *i*)
        printf 'Interactive Bash\n'
        ;;
    *)
        printf 'Non-interactive Bash\n'
        ;;
esac
```

Bên trong một file script được chạy qua:

```sh
bash ./task.sh
```

Bash thực thi script thường **không tương tác**, kể cả khi người dùng khởi chạy nó từ một terminal có TTY. Do đó, `[ -t 0 ]` có thể đúng nhưng `$-` **không chứa `i`**.

### Ba phép kiểm tra thường bị nhầm

| Cách kiểm tra | Nó thực sự nói lên điều gì? | Không chứng minh điều gì? |
| --- | --- | --- |
| `[ -t 0 ]` | FD 0 là terminal. | Người dùng đang có mặt và muốn trả lời. |
| `case $- in *i*) ...` (Bash) | Shell Bash đang interactive. | Chương trình con có input phù hợp. |
| `[ -n "${CI:-}" ]` | Có biến `CI` không rỗng trong environment. | Mọi hệ thống CI đều đặt biến, hoặc shell không có TTY. |

**Đừng dùng `CI=true` như ranh giới bảo mật.** Nó là một quy ước của nhiều hệ thống, có thể thiếu, khác giá trị hoặc bị người gọi tự đặt.

## 6. Controlling terminal không phải stdin

Trên Unix-like, `/dev/tty` là thiết bị đại diện cho **controlling terminal** của tiến trình, nếu tồn tại.

Ví dụ một tool có thể làm:

```sh
printf 'Continue? ' > /dev/tty
IFS= read -r answer < /dev/tty
```

Đây là ví dụ mang tính khái niệm, **không nên dùng làm fallback tự động trong cron/CI**.

Khi không có controlling TTY, mở `/dev/tty` thường thất bại. Khi có TTY, chương trình vẫn có thể hỏi dù stdin đã redirect từ pipe. Đó là lý do một command nhận dữ liệu qua `stdin` chưa chắc ngừng đòi tương tác.

### Thiết kế an toàn

- Dữ liệu theo giao thức: đọc **FD 0** hoặc file đã chỉ định.
- Hỏi con người: chỉ khi người gọi **chủ động bật chế độ tương tác** và điều kiện terminal phù hợp.
- Headless: không tự mở `/dev/tty` để vượt qua hợp đồng không tương tác.
- Nếu TTY là yêu cầu kỹ thuật bắt buộc, báo lỗi kèm nguyên nhân và mã thoát; đừng treo.

## 7. `TERM` và màu sắc không tạo ra terminal

Biến `TERM` thường mô tả loại terminal và khả năng hiển thị:

```sh
printf 'TERM=%s\n' "${TERM:-<unset>}"
```

Có `TERM=xterm-256color` **không** có nghĩa FD 0/1/2 thực sự kết nối TTY. Environment có thể được kế thừa từ process khác hoặc được đặt sẵn trong container.

Tương tự, việc có `COLUMNS`, `LINES`, locale hoặc ANSI color support không chứng minh tương tác bàn phím. Để quyết định prompt, dùng **hợp đồng CLI rõ ràng** và kiểm tra kênh liên quan.

Nếu một script tạo output cho máy đọc, thường nên tắt progress animation và escape sequences. Có thể xem xét quy ước `NO_COLOR` hoặc tùy chọn `--no-color` **nếu chính công cụ hỗ trợ**, không tự suy rằng mọi chương trình đều hiểu biến đó.

## 8. Vì sao lời nhắc làm automation treo?

Giả sử script chứa:

```sh
printf 'Enter project name: ' >&2
IFS= read -r project
```

Trong terminal tương tác, người dùng có thể nhập tên. Trong cron/CI:

1. FD 0 có thể là `/dev/null`, khiến `read` gặp EOF ngay.
2. FD 0 có thể là pipe đang mở nhưng chưa có dữ liệu, khiến `read` **chờ**.
3. Một chương trình con có thể mở `/dev/tty` và không nhận được terminal phù hợp.
4. Một tool mở trình duyệt, editor hoặc dialog khác để hỏi.
5. Script không kiểm tra status `read`, dẫn đến biến rỗng và thực hiện công việc sai.

**Không phải mọi prompt đều treo**; có prompt lỗi ngay vì EOF/thiếu TTY. Nhưng automation đúng phải xử lý **cả treo lẫn lỗi ngay**.

## 9. Nguyên tắc: input rõ, thiếu input thì lỗi rõ

Một công cụ chạy tự động nên công bố giao diện như:

```text
tool --project PROJECT_PATH --mode verify
tool --config CONFIG_FILE
tool --from-stdin
```

Các nguồn input nên có thứ tự và chính sách được ghi trong tài liệu:

1. **Tham số CLI** được người gọi chỉ định rõ.
2. **File cấu hình** từ đường dẫn đã kiểm soát.
3. **Environment variable** thích hợp cho cấu hình không bí mật, hoặc secrets được inject theo chính sách.
4. **stdin** chỉ khi công cụ được thiết kế nhận stream hoặc người dùng yêu cầu.
5. **Prompt** chỉ trong interactive mode được bật rõ và có terminal phù hợp.

Nếu một tham số **bắt buộc** chưa được cung cấp, trả mã lỗi như `2` và một dòng hướng dẫn trên stderr:

```sh
printf 'Missing required --project argument\n' >&2
exit 2
```

Không tự chuyển sang “dùng project hiện tại” khi điều đó có thể vô tình thao tác trên thư mục khác.

## 10. `read` trong POSIX shell: kiểm tra EOF và dữ liệu rỗng

Cú pháp đọc một dòng văn bản:

```sh
if IFS= read -r value; then
    printf 'Got a line: <%s>\n' "$value"
else
    printf 'No complete line was read\n' >&2
fi
```

- `IFS=` tránh loại khoảng trắng đầu/cuối.
- `-r` giữ backslash literal.
- `read` thành công khi đọc được dòng theo quy tắc; ở EOF trước delimiter kết thúc dòng, nó có thể trả nonzero.
- Không được mặc định `read` luôn thành công khi chạy dưới CI.

### Dòng cuối thiếu newline

Nếu người gọi cấp dữ liệu không có newline cuối:

```sh
printf 'Mai' | some_reader
```

thì tùy cách viết reader, dữ liệu cuối có thể bị bỏ sót. Mẫu cho **một dòng text**:

```sh
value=

if IFS= read -r value || [ -n "$value" ]; then
    printf 'Value=<%s>\n' "$value"
else
    printf 'No input\n' >&2
    exit 2
fi
```

Mẫu này chỉ giúp giữ **phần dữ liệu còn lại khi thiếu newline**; không phải bộ phân biệt hoàn chỉnh mọi lỗi I/O, không dùng cho dữ liệu binary và không tự xác thực nội dung.

## 11. `while read` và kết thúc tự nhiên theo EOF

Đối với file text:

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf 'Line=<%s>\n' "$line"
done < 'input.txt'
```

Khi đến EOF bình thường, vòng kết thúc. Một script tốt không coi **EOF dự kiến** là lỗi chương trình nếu hợp đồng là đọc hết file.

### Không bắt đọc vô hạn nếu input không kết thúc

Nếu nguồn là socket, FIFO hoặc producer giữ pipe mở mãi, `read` có thể chờ rất lâu. Một script có deadline phải có cơ chế timeout/cancellation thích hợp, không chỉ dùng vòng `while read` rồi mong EOF tự tới.

### Tránh một lệnh trong thân nuốt stdin của vòng

```sh
while IFS= read -r line; do
    some_command
done < 'input.txt'
```

Nếu `some_command` cũng đọc stdin, nó có thể tiêu thụ dữ liệu của vòng. Cách sửa thường dùng là dành file descriptor khác cho `read`, hoặc redirect stdin của command con rõ ràng. Không mặc định các command bên trong vòng **không** đọc đầu vào.

## 12. Bash `read -p`, `read -s`, `read -t` không phải POSIX sh

Bash có các tùy chọn mở rộng:

```bash
read -r -p 'Name: ' name
```

```bash
read -r -s -p 'Secret: ' secret
```

```bash
read -r -t 5 name
```

- `-p` hiển thị prompt **khi input đọc từ terminal** theo quy tắc Bash.
- `-s` có thể tắt echo ký tự khi input đến từ terminal.
- `-t 5` giới hạn thời gian chờ đọc trong **terminal/pipe/special file** được Bash hỗ trợ; **không có tác dụng timeout cho regular file** theo tài liệu Bash.

**Không đưa các option này vào script có shebang `#!/bin/sh`** rồi xem là portable. `read -s` cũng không biến việc giữ mật khẩu trong biến shell thành một cơ chế lưu trữ bí mật an toàn cho mọi trường hợp.

Nếu công việc cần chạy headless, **timeout cho prompt chỉ là phương án dự phòng**, không phải thay thế việc định nghĩa input bắt buộc.

## 13. Timeout không giải quyết mọi loại chờ

Có nhiều “đồng hồ” khác nhau:

| Giới hạn | Bảo vệ điều gì? | Ví dụ |
| --- | --- | --- |
| **Input timeout** | Đợi một dòng người dùng/stream. | Bash `read -t` khi hỗ trợ. |
| **Per-command timeout** | Một chương trình bên ngoài chạy quá lâu. | GNU `timeout` khi có sẵn. |
| **Network timeout** | Kết nối hoặc request chờ quá lâu. | Tùy chọn chính thức của client/network library. |
| **Overall job deadline** | Toàn bộ tác vụ gồm retry và cleanup vượt thời gian. | Runner/scheduler hoặc bộ điều phối riêng. |
| **Retry limit** | Số lần thử vượt giới hạn. | Bộ đếm vòng lặp. |

GNU `timeout` phổ biến trên Linux nhưng **không phải command POSIX bắt buộc**, và cú pháp/semantics không đồng nhất với Windows CMD `timeout` (vốn thường là lệnh đợi khoảng thời gian).

Một command có thể bỏ qua tín hiệu hủy, tạo child process hoặc đang ghi dữ liệu khi hết hạn. Cần quy định rõ **hủy và cleanup**; không coi timeout chỉ là một lệnh “sửa mọi trường hợp treo”.

## 14. Đừng dùng `yes |` như câu trả lời cho mọi prompt

Ví dụ gây nguy hiểm:

```sh
# Không dùng như mẫu chung:
# yes | program-that-may-change-data
```

`yes` liên tục in câu trả lời vào stdin. Nó có thể:

- Xác nhận mọi yêu cầu, kể cả yêu cầu xóa/ghi đè không lường trước.
- Không giúp được chương trình đang đọc từ `/dev/tty`.
- Không giải quyết xác thực sudo/SSH có bảo vệ riêng.
- Tạo pipe vô hạn hoặc làm công cụ bị kẹt nếu giao thức nhập thay đổi.
- Che ranh giới giữa thao tác đã được người dùng phê duyệt với thao tác không được phê duyệt.

### Nếu công cụ thật sự hỗ trợ non-interactive flag

Hãy đọc **giao diện chính thức** của công cụ. Một flag như `--yes` hoặc `--assume-yes` chỉ nên dùng trong bối cảnh **tập hành động cụ thể đã được xác định, review và cho phép**. Không đồng nhất “tự động” với “bỏ mọi xác nhận an toàn”.

Đối với thao tác destructive hoặc thay đổi bên ngoài, tốt hơn tách **plan/dry-run** khỏi **apply**, giới hạn phạm vi và kiểm tra trạng thái trước khi thực thi.

## 15. Here-document: truyền input hữu hạn một cách tường minh

Với chương trình **được thiết kế** để đọc dữ liệu văn bản từ stdin, here-document có thể hữu ích:

```sh
cat <<'DATA'
first line
second line
DATA
```

Delimiter `'DATA'` được quote nên nội dung here-document **không bị shell mở rộng biến và command substitution**.

Còn:

```sh
cat <<DATA
value=$HOME
DATA
```

có thể mở rộng `$HOME`, phù hợp khi **cố ý** tạo dữ liệu từ môi trường, nhưng dễ gây bất ngờ với text vốn cần giữ literal.

### Không giả định mọi chương trình nhận menu qua stdin

Một số tool đọc input từ `/dev/tty` hoặc dùng API console riêng. Here-document chỉ cấp **stdin**, không tự tạo terminal/GUI. Nếu chương trình không hỗ trợ chế độ nhập theo stream, cần API hoặc CLI noninteractive chính thức thay vì bắt nó đọc một kịch bản phím bấm.

## 16. Đầu vào pipe và command substitution

Ví dụ truyền một dòng:

```sh
printf 'Mai\n' | sh './name-tool.sh' --from-stdin
```

Điều này phù hợp khi `name-tool.sh` có **hợp đồng nhận một dòng qua stdin**. Nếu script không công bố chế độ đó, pipe có thể bị hiểu nhầm thành một chuỗi phản hồi cho prompt bất ngờ.

Đối với giá trị được tạo từ command substitution:

```sh
value=$(generate_value)
rc=$?
```

cần lưu status của generator ngay; không đánh đồng “có stdout” với “generator đã thành công”. Command substitution có quy tắc loại newline cuối và không phải kênh phù hợp với byte binary tùy ý.

**Tách kênh dữ liệu và điều khiển:** Nếu lệnh tạo giá trị thành công, nó xuất dữ liệu qua stdout; nếu thất bại, nó báo lỗi trên stderr và trả nonzero. Đừng bắt caller parse câu “please enter password” từ stdout rồi đoán đây là loại lỗi nào.

## 17. Mẫu CLI: chỉ hỏi khi người dùng bật `--ask`

Một script phục vụ **cả terminal lẫn automation** nên có chế độ rõ ràng:

```text
name-tool.sh --name Mai
name-tool.sh --from-stdin
name-tool.sh --ask
```

Chế độ mặc định là **không tự hỏi**. Nếu dùng `--ask`, script sẽ kiểm tra stdin/stderr là terminal trước khi hiển thị prompt. Nếu không có TTY phù hợp, nó **báo lỗi và kết thúc**, không cố đọc vô hạn.

### Vì sao `--ask` tốt hơn tự đoán?

Một terminal có thể được mở bởi pipeline automation có pseudo-TTY nhưng không có người ngồi đó. Một lệnh từ CI có thể được chạy với TTY để hiển thị màu. Vì vậy, **TTY là điều kiện kỹ thuật, không phải sự đồng ý tương tác**. Người gọi phải **chủ động yêu cầu** prompt.

## 18. Script POSIX hoàn chỉnh: ba nguồn input, không treo ngầm

Lưu thành `name-tool.sh`. Ví dụ chỉ in chuỗi chào, **không ghi file**:

```sh
#!/bin/sh

usage() {
    printf 'Usage:\n' >&2
    printf '  sh %s --name NAME\n' "$0" >&2
    printf '  sh %s --from-stdin\n' "$0" >&2
    printf '  sh %s --ask\n' "$0" >&2
}

if [ "$#" -eq 2 ] && [ "$1" = '--name' ]; then
    mode=argument
    name=$2
elif [ "$#" -eq 1 ] && [ "$1" = '--from-stdin' ]; then
    mode=stdin
    name=
elif [ "$#" -eq 1 ] && [ "$1" = '--ask' ]; then
    mode=ask
    name=
else
    usage
    exit 2
fi

case $mode in
    stdin)
        # Chỉ đọc khi người dùng yêu cầu --from-stdin.
        if IFS= read -r name || [ -n "$name" ]; then
            :
        else
            printf 'No input provided on stdin\n' >&2
            exit 3
        fi
        ;;
    ask)
        # TTY là điều kiện cần, không thay thế --ask.
        if [ ! -t 0 ] || [ ! -t 2 ]; then
            printf 'Interactive mode requires terminal stdin/stderr\n' >&2
            exit 4
        fi

        printf 'Enter a public display name: ' >&2

        if IFS= read -r name || [ -n "$name" ]; then
            :
        else
            printf 'Input cancelled or EOF\n' >&2
            exit 3
        fi
        ;;
esac

if [ -z "$name" ]; then
    printf 'Name must not be empty\n' >&2
    exit 2
fi

printf 'Hello, %s\n' "$name"
exit 0
```

### Hợp đồng exit code

| Mã | Ý nghĩa |
| ---: | --- |
| `0` | Có tên hợp lệ theo quy tắc ví dụ, in thành công. |
| `2` | Sai tham số hoặc tên rỗng. |
| `3` | Nguồn stdin không có dòng hợp lệ/EOF theo hợp đồng. |
| `4` | Người dùng yêu cầu `--ask` nhưng không có terminal phù hợp. |

**Phạm vi ví dụ:** Đây là công cụ nhận **tên hiển thị công khai**, không dành cho mật khẩu hoặc bí mật. Quy tắc `-z` mới loại chuỗi rỗng; validation production có thể cần giới hạn ký tự, độ dài, encoding và cách escape dữ liệu cho hệ thống đích.

## 19. Thử script ở terminal và trong pipe

Sau khi lưu đúng file demo vào thư mục bạn kiểm soát:

```sh
sh './name-tool.sh' --name 'Mai Nguyen'
```

Kết quả:

```text
Hello, Mai Nguyen
```

Thử bằng pipe:

```sh
printf 'Lan\n' | sh './name-tool.sh' --from-stdin
```

Kết quả:

```text
Hello, Lan
```

Thử một dòng **không có newline cuối**:

```sh
printf 'An' | sh './name-tool.sh' --from-stdin
```

Kết quả:

```text
Hello, An
```

### Thử stdin rỗng

```sh
sh './name-tool.sh' --from-stdin < /dev/null
rc=$?
printf 'Exit=%s\n' "$rc"
```

Kỳ vọng `rc=3`, không treo. Lỗi được in trên stderr.

### Thử yêu cầu prompt khi không có TTY

```sh
sh './name-tool.sh' --ask < /dev/null
rc=$?
printf 'Exit=%s\n' "$rc"
```

Kỳ vọng `rc=4`. Script **không** cố mở `/dev/tty` hoặc tự dùng default im lặng.

## 20. Thử `--ask` chỉ trong phiên có người dùng

Trong terminal thật, gọi:

```sh
sh './name-tool.sh' --ask
```

Nếu stdin và stderr đều là terminal, script in:

```text
Enter a public display name:
```

Bạn nhập tên rồi nhấn Enter. Đây là **tình huống duy nhất** ví dụ chủ động hỏi người dùng.

Nếu gọi cùng câu lệnh trong CI có một pseudo-TTY, vẫn có rủi ro không ai đáp; vì vậy chạy automation phải sử dụng `--name` hoặc `--from-stdin`, **không dùng `--ask`**. Điều kiện `[ -t ... ]` giúp từ chối nhiều trường hợp headless, nhưng **không phải bằng chứng có người thực**.

### Nếu có một bước xác nhận destructive?

Đừng chỉ thêm `--ask` và `read y/n`. Thao tác xóa/ghi đè cần một hợp đồng phê duyệt cụ thể, ví dụ đường dẫn đích được xác nhận trước, dry-run và quyền truy cập rõ ràng. Trong automation, việc có TTY không làm cho hành động chưa được cấp phép trở nên hợp lệ.

## 21. Dùng stdin từ `/dev/null` để phát hiện prompt ẩn

Trên hệ Unix-like, có thể kiểm thử một chương trình **được kỳ vọng không cần stdin** bằng:

```sh
some-readonly-command < /dev/null
```

Lệnh cần được thay bằng command **thực sự không cần input**, không phải một công cụ đang xử lý stream theo thiết kế. Nếu chương trình vô tình gọi `read` trên FD 0, nó có thể gặp EOF ngay; bài kiểm tra giúp phát hiện phụ thuộc nhập liệu.

**Nhưng đây không phải bảo đảm loại bỏ mọi prompt** vì chương trình vẫn có thể dùng `/dev/tty`, console API, GUI hoặc agent ngoài tiến trình.

Không redirect stdin sang `/dev/null` cho một command **được thiết kế** nhận dữ liệu qua stdin; nếu làm vậy, bạn đã thay đổi đầu vào nghiệp vụ.

## 22. Tách quyền xác nhận khỏi đầu vào dữ liệu

Một lỗi thiết kế thường gặp là chương trình nhận dữ liệu qua stdin rồi cũng yêu cầu người dùng trả lời `y/n` trên cùng kênh:

```text
file contents -> stdin
                    |
               chương trình lại đọc "Continue? [y/N]"
```

Khi dữ liệu hợp lệ chứa dòng `y`, chương trình có thể vô tình coi dòng đó là **phê duyệt**. Đó là lỗi trộn **data plane** với **control plane**.

Thiết kế tốt hơn:

- Dữ liệu từ file/pipe chỉ là dữ liệu.
- Chế độ thao tác được cấp qua flag hoặc cấu hình **do caller kiểm soát**.
- Bước phê duyệt nhạy cảm thuộc workflow riêng, không lấy từ dữ liệu không tin cậy.
- Nếu cần xác nhận của con người, thực hiện ở giao diện chủ động, có danh tính, phạm vi và audit theo yêu cầu.
- Không dùng chuỗi chứa trong file input như lệnh shell; tránh `eval` và command injection.

## 23. `sudo -n`: từ chối prompt thay vì chờ mật khẩu

`sudo` có thể yêu cầu mật khẩu khi cần nâng quyền. Trong script headless, dùng tùy chọn **non-interactive**:

```sh
sudo -n id -u
```

Đây là ví dụ đọc UID, không sửa dữ liệu. `-n` yêu cầu sudo **không hỏi người dùng**; nếu xác thực hoặc policy không cho phép, nó trả lỗi thay vì chờ nhập.

### Không nhầm `-n` là cấp quyền

`sudo -n` **không**:

- Bỏ qua chính sách `sudoers`.
- Cấp quyền root cho người dùng chưa được cho phép.
- Tự cung cấp mật khẩu.
- Bảo đảm command được chạy thành công.
- Giải quyết chính sách MFA hoặc authorization của ứng dụng khác.

Một script có thể xử lý:

```sh
if sudo -n id -u > /dev/null; then
    printf 'Allowed by current sudo policy\n'
else
    printf 'No non-interactive sudo authorization\n' >&2
    exit 3
fi
```

Khi triển khai, quyền phải được cấu hình theo **nguyên tắc tối thiểu**. Không tự sửa `sudoers`, tắt bảo vệ hoặc đưa mật khẩu vào pipe để “sửa lỗi CI treo”.

## 24. Vì sao không dùng `echo password | sudo -S` như mẫu chung?

Một số công cụ có khả năng đọc mật khẩu qua stdin, nhưng đặt mật khẩu trong script hoặc command line tạo rủi ro:

- Secret bị lưu trong repository, history, log hoặc command tracing.
- Dữ liệu có thể lộ qua process/environment/dump tùy cách truyền.
- Cấp quyền quá rộng để tránh prompt.
- Dùng cùng stdin cho password và dữ liệu nghiệp vụ có thể phá giao thức.
- Một số hệ yêu cầu MFA hoặc bảo vệ khác không thể hợp pháp tự động vượt qua.

**Hướng đúng:** Chạy job dưới danh tính/service account được cấp quyền phù hợp, dùng credential provider/secret store của hạ tầng, cấu hình quyền tối thiểu và làm cho việc thiếu quyền trở thành **lỗi rõ ràng**, không phải vòng hỏi mật khẩu vô hạn.

## 25. SSH headless: `BatchMode=yes` và xác minh host key

Khi script SSH tới máy khác, có thể có prompt mật khẩu, passphrase hoặc xác nhận host key. OpenSSH hỗ trợ:

```sh
ssh -o BatchMode=yes -o ConnectTimeout=10 \
    user@example.invalid 'printf "remote ready\n"'
```

`example.invalid` là hostname minh họa, **không phải đích để chạy thật**.

- `BatchMode=yes` tắt nhiều tương tác như password prompt và xác nhận host key, giúp automation **thất bại rõ** khi chưa có điều kiện xác thực.
- `ConnectTimeout=10` giới hạn thời gian liên quan đến giai đoạn kết nối theo cơ chế OpenSSH.
- Command từ xa được truyền như một đối số có quoting phù hợp với shell.
- Người gọi vẫn phải kiểm tra **exit status của SSH và command từ xa**.

### Không tắt kiểm tra danh tính máy chủ cho tiện

Không dùng `StrictHostKeyChecking=no` như giải pháp mặc định để lướt qua lời nhắc host key. Cần quản lý **known_hosts** hoặc host CA/fingerprint tin cậy từ nguồn đã xác minh. `BatchMode=yes` không tự tạo một chuỗi tin cậy mới, chỉ giúp chặn tương tác ngoài ý muốn.

### `ssh -T` khác `BatchMode=yes`

`ssh -T` tắt yêu cầu cấp pseudo-terminal. Nó **không** đồng nghĩa tự tắt mọi prompt xác thực. Nếu job không cần terminal từ xa, `-T` phù hợp; nếu cần thực thi không tương tác, còn phải xét `BatchMode=yes`, credential và policy.

## 26. Cấp pseudo-terminal không đồng nghĩa đã giải quyết bài toán

Có thể thấy lời khuyên dùng:

```sh
ssh -tt host command
```

để “sửa lỗi cần TTY”. Việc ép cấp pseudo-TTY có thể làm một chương trình hoạt động qua kiểm tra terminal, nhưng **không có nghĩa có người đang sẵn sàng nhập**. Nó cũng có thể thay đổi newline, buffering, echo, tín hiệu và cách stdin/stdout được trộn.

Đối với automation:

1. Xác định tại sao công cụ cần TTY.
2. Tìm **API hoặc batch mode chính thức**.
3. Chỉ cấp pseudo-TTY nếu giao thức thật sự yêu cầu và có cách quản lý input/output an toàn.
4. Không dùng pseudo-TTY để đi vòng xác nhận bảo mật chưa được phê duyệt.
5. Thu mã lỗi và đặt deadline.

Một chương trình dựa vào interactive terminal để đảm bảo an toàn có thể **không thích hợp** để biến thành automation bằng một flag giả TTY.

## 27. Git, credential helpers và editor ngoài ý muốn

Các thao tác Git đôi khi khởi tạo tương tác:

- Fetch/push tới remote cần authentication.
- Lần đầu SSH gặp host key chưa được tin cậy.
- Commit/merge/rebase mở editor.
- Credential helper gọi dialog GUI hoặc agent.
- Tool hỏi khi có xung đột.

Git có biến môi trường:

```sh
GIT_TERMINAL_PROMPT=0 git ls-remote "$remote"
```

để tắt **terminal prompt của Git** theo cơ chế hỗ trợ. `$remote` phải là remote đáng tin do caller cung cấp. Biến này **không chứng minh** mọi credential helper/SSH/GUI sẽ không hỏi người dùng; cần quản lý từng thành phần.

### Cấu hình không tương tác đúng hướng

- Cung cấp thông tin xác thực qua CI credential helper/secret store.
- Chuẩn bị SSH known_hosts tin cậy.
- Dùng `git -c ...` hoặc tùy chọn command để chỉ định editor/behavior khi chính thao tác hỗ trợ.
- Tránh các workflow cần giải quyết conflict bằng tay trong job không có người.
- Từ chối thao tác khi trạng thái repository không phù hợp thay vì tự merge tùy tiện.

Không đưa token vào remote URL được in ra log và không dùng biến môi trường chung chứa credential lâu hơn phạm vi cần thiết.

## 28. Installer và package manager: noninteractive không phải auto-approve

Một package manager có thể có tùy chọn giảm prompt, nhưng ngữ nghĩa thay đổi tùy công cụ:

- Một số tool có `--yes`, `-y` hoặc `--assume-yes` cho **những câu hỏi nhất định**.
- Một số dependency có script cấu hình riêng vẫn có thể hỏi.
- Có thể cần chấp nhận license hoặc chọn nguồn package theo quy trình của tổ chức.
- Dù không hỏi, một thao tác vẫn có thể thất bại vì quyền, lock, network hoặc signature.
- Một số thao tác phá hủy từ chối chạy dù đã dùng flag xác nhận.

Ví dụ trên hệ dùng Debian/Ubuntu:

```sh
# Chỉ minh họa biến môi trường, KHÔNG phải lệnh cài đặt.
printf 'DEBIAN_FRONTEND can be scoped to a single command\n'
```

`DEBIAN_FRONTEND=noninteractive` là cơ chế của Debconf và các thành phần tuân theo nó, **không phải công tắc tắt mọi prompt của tất cả phần mềm**. Khi cần chạy installer headless, hãy xác định đầy đủ các quyền, repository, license, flag, môi trường và chiến lược rollback trước khi thực thi.

## 29. Script không tương tác phải có timeout và đường thất bại

Một automation lý tưởng có những đường kết thúc rõ:

```mermaid
flowchart TD
    START["Bắt đầu job"] --> IN{"Đủ input & quyền?"}
    IN -->|Không| ERR["Báo lỗi stderr, exit nonzero"]
    IN -->|Có| CALL["Chạy công việc có giới hạn"]
    CALL --> RES{"Kết quả?"}
    RES -->|Thành công| OK["exit 0"]
    RES -->|Lỗi vĩnh viễn| ERR
    RES -->|Lỗi tạm thời| RE{"Còn lượt retry / deadline?"}
    RE -->|Có| BACK["Backoff, retry"]
    BACK --> CALL
    RE -->|Không| ERR
```

Các nguyên tắc:

- Không có trạng thái “đợi người dùng vô hạn” trong đường chạy tự động.
- Lỗi cấu hình hoặc quyền thường **fail fast**.
- Lỗi tạm thời có thể retry với số lượt/độ trễ có giới hạn.
- Một request timeout không tự làm tất cả child process dừng sạch; cần thiết kế cleanup.
- Cuối cùng phải có **mã thoát và thông điệp đủ điều tra**.

Trong CI, một job chạy mãi tới khi runner kill không phải một chiến lược xử lý lỗi tốt; deadline ở tầng runner chỉ là hàng rào cuối cùng.

## 30. Mã thoát cho các nhóm lỗi đầu vào

Một CLI có thể định nghĩa:

| Mã ví dụ | Loại kết quả |
| ---: | --- |
| `0` | Thành công. |
| `2` | Sai cú pháp/tham số đầu vào. |
| `3` | Thiếu file/config/input mà job cần. |
| `4` | Người gọi yêu cầu interactive mode nhưng không có TTY. |
| `5` | Không có credential/permission phù hợp. |
| `6` | Timeout/deadline exceeded. |
| `7` | Lỗi công việc nghiệp vụ. |

Đây là **hợp đồng minh họa do ứng dụng quy định**, không phải bảng exit code bắt buộc của POSIX hay PowerShell.

### Tránh thông báo “Prompt failed” rồi exit 0

```sh
if ! some_check; then
    printf 'Cannot proceed\n' >&2
fi
printf 'Done\n'
```

Đoạn trên có thể kết thúc với `0` vì `printf 'Done'` thành công. Nếu thiếu input hoặc quyền khiến công việc không thể tiếp tục, hãy `exit` với mã thích hợp hoặc lưu trạng thái rồi trả nó sau cleanup.

## 31. `set -e` không phải bộ chống treo

Trong POSIX shell/Bash, `set -e` có thể làm shell rời khỏi một số ngữ cảnh khi command trả nonzero. Nó **không**:

- Đặt thời gian chờ cho `read` hoặc network.
- Bảo đảm command dùng prompt không treo.
- Bắt mọi lỗi trong mọi `if`, `while`, `&&`, `||` hay pipeline.
- Phân biệt EOF bình thường với lỗi dữ liệu.
- Tự thực hiện cleanup an toàn hoặc thu status mọi background child.

Với script noninteractive, ưu tiên các nhánh lỗi tường minh:

```sh
if command_that_might_fail; then
    printf 'Operation succeeded\n'
else
    rc=$?
    printf 'Operation failed: %s\n' "$rc" >&2
    exit "$rc"
fi
```

Ở đây `command_that_might_fail` là placeholder. Mọi công việc thật phải xác định rõ mã lỗi của lệnh và liệu nó có được phép nhận input từ người dùng không.

## 32. Không để pipeline che lỗi ở bước đầu

Một pipeline kiểu:

```sh
producer | consumer
```

thường trả status của lệnh **cuối** trong POSIX shell. Nếu `producer` thất bại vì thiếu credential nhưng `consumer` hoàn tất, script có thể báo thành công nếu không kiểm tra đúng.

Trong Bash:

```bash
set -o pipefail
producer | consumer
rc=$?
```

có thể dùng `pipefail` để pipeline trả nonzero khi một thành phần thất bại theo quy tắc Bash. Trong script POSIX thuần, cần thiết kế kênh status hoặc tách các bước để kiểm tra lần lượt.

**Gắn lỗi với đúng nguồn:** Một CLI noninteractive không chỉ cần “không hỏi”, mà còn phải **không che lỗi của producer** hoặc báo thành công khi nhận dữ liệu thiếu.

## 33. Job nền và stdin: quản lý rõ kênh nhận dữ liệu

Với script tự động khởi chạy child:

```sh
some_noninteractive_worker < /dev/null &
pid=$!

if wait "$pid"; then
    printf 'Worker completed\n'
else
    rc=$?
    printf 'Worker failed: %s\n' "$rc" >&2
    exit "$rc"
fi
```

`some_noninteractive_worker` là placeholder cho **công cụ không cần stdin**. Redirection `/dev/null` giúp ngăn worker vô tình tiêu thụ dữ liệu thuộc vòng lặp cha, nhưng không thay thế việc đảm bảo chương trình không tự mở TTY.

### Vì sao phải `wait`?

Một command nền có thể thất bại **sau khi** shell đã in prompt hoặc chạy lệnh khác. Nếu script không thu status bằng `wait "$pid"` theo hợp đồng, CI có thể báo thành công dù worker thất bại.

### Nếu job thật sự cần stream stdin?

Không redirect `/dev/null`. Hãy cấp dữ liệu bằng file/pipe/descriptor rõ ràng và thiết kế kết thúc EOF, timeout, mã lỗi. Một luồng input là **API dữ liệu**, không phải lời mời cho job hỏi người dùng.

## 34. Cron: thiếu profile, PATH và terminal

Các cron job thường chạy không có phiên terminal tương tác. Môi trường của chúng có thể khác terminal đăng nhập:

- `PATH` khác, có thể thiếu thư mục cài tool.
- CWD không được cấu hình thành project root.
- Locale, biến môi trường và credential agent có thể vắng mặt.
- `stdin` không phải nguồn nhập bàn phím tương tác.
- Output có thể được hệ thống cron gửi mail hoặc ghi log theo cấu hình.

Ví dụ khái niệm:

```sh
#!/bin/sh

project_root='/srv/report-app'

cd "$project_root" || {
    printf 'Cannot enter project root\n' >&2
    exit 3
}

exec /bin/sh './scripts/report.sh' --config './config/report.conf'
```

**Điều kiện:** Các đường dẫn chỉ minh họa, không mặc định có thật. Một script dùng trong cron nên nhận file config rõ ràng, tránh prompt và kiểm tra quyền/đường dẫn. `exec` thay thế process shell hiện tại bằng chương trình đích khi thành công, do đó không còn bước cleanup sau `exec` trong shell cũ; cần hiểu điều này trước khi dùng.

## 35. systemd: cấu hình working directory và stdin

Với một systemd service trên Linux, các directive có thể xác định môi trường:

```ini
[Service]
Type=oneshot
WorkingDirectory=/srv/report-app
ExecStart=/bin/sh /srv/report-app/scripts/report.sh --config /srv/report-app/config/report.conf
```

Đây chỉ là phần minh họa; file unit đầy đủ còn có danh tính chạy, quyền, environment, dependency và chính sách an toàn cần thiết.

### Điều quan trọng

- Không dựa vào terminal tương tác của quản trị viên.
- Không hỏi mật khẩu qua `read`/`sudo` trong service.
- Không mặc định biến HOME/PATH giống terminal login.
- Khi thiếu credential, service nên báo lỗi theo hợp đồng và để hệ quản lý xử lý restart/alert theo policy.
- Nếu muốn cung cấp stdin, dùng cơ chế chính thức của service manager, không giả định có bàn phím.
- Nếu một command bị treo, cần timeout ở cấp dịch vụ/tác vụ phù hợp.

**Không dùng `StandardInput=tty` chỉ để làm prompt “chạy được”** khi hệ thống không có người vận hành trực tiếp. Mục tiêu của service là không tương tác.

## 36. CI/CD: chạy command, không mở hội thoại

Trong pipeline CI, nên truyền thông tin bằng biến/secret của runner và tham số được kiểm soát:

```sh
#!/bin/sh

: "${REPORT_CONFIG:?REPORT_CONFIG is required}"

if [ ! -f "$REPORT_CONFIG" ]; then
    printf 'Missing config file: %s\n' "$REPORT_CONFIG" >&2
    exit 3
fi

sh './scripts/report.sh' --config "$REPORT_CONFIG"
rc=$?
exit "$rc"
```

Cú pháp `${VAR:?message}` khiến shell báo lỗi nếu biến chưa được đặt hoặc rỗng. Nó tiện cho cấu hình bắt buộc, nhưng **không tự kiểm tra tính đúng hoặc quyền truy cập của nội dung**.

### Tránh ba lỗi phổ biến

1. **Chỉ dựa vào environment cá nhân:** profile trên laptop có secret, runner không có.
2. **Che mã lỗi:** script in “Done” sau khi worker lỗi, rồi trả `0`.
3. **Bật mọi xác nhận:** dùng một flag `--yes` cho cả thao tác destructive chưa review.

Nếu công việc cần người phê duyệt, nên đưa approval vào **workflow của hệ thống CI** thay vì giả lập nhập `y` trong stdin của command.

## 37. Container và headless processes

Trong Docker/container, `-i` và `-t` liên quan tới stdin và pseudo-TTY ở runtime container. Có thể chạy container **không TTY** để kiểm tra một CLI headless, nhưng:

- Có TTY không đồng nghĩa có người dùng.
- Container có thể bị dừng theo vòng đời của runtime/cgroup.
- Process có thể treo chờ input, dù hệ thống còn CPU.
- STDIN đóng không chứng minh mọi prompt sẽ thất bại ngay.
- Một service trong container cần xử lý tín hiệu, timeout và PID 1 có chủ đích.

### Không dùng `docker run -it` như cách chữa chung

Việc cấp stdin/TTY chỉ thay đổi môi trường terminal, có thể làm một lời nhắc **bị treo lâu hơn** thay vì báo lỗi. Khi chạy batch, ưu tiên entrypoint có CLI/config rõ, không cần input tương tác và có health/readiness/status phù hợp.

## 38. Windows Task Scheduler: không giả định có desktop

Task Scheduler có thể chạy command trong một session không có desktop tương tác theo kiểu người dùng đang ngồi trước màn hình. Trong trạng thái đó:

- `Read-Host` có thể không nhận input hoặc gây lỗi/tạm ngưng theo host.
- Batch `set /p` có thể gặp EOF hoặc trả về ngay thay vì được người nhập.
- App GUI bật dialog không có ai xử lý.
- CWD có thể khác thư mục script.
- Mapped drive, credential hoặc user profile có thể khác terminal đang đăng nhập.

Thay vì dựa vào **Start in** mặc định, hãy cấu hình thư mục phù hợp hoặc tính script directory tường minh. Với PowerShell dùng `$PSScriptRoot`; với batch dùng `%~dp0` theo ngữ cảnh file batch.

**Đừng cố đưa một script vốn đòi click GUI vào Task Scheduler rồi tin rằng nó tự động an toàn.** Cần API/CLI không tương tác hoặc một quá trình phê duyệt ở nơi có con người.

## 39. PowerShell: `Read-Host` là lời nhắc tương tác

Trong PowerShell:

```powershell
$name = Read-Host 'Enter name'
```

đòi hỏi host có cơ chế nhận input. Trong phiên PowerShell bình thường, điều này thuận tiện. Trong automation headless, nó có thể **thất bại** hoặc không có chỗ nhập phù hợp tùy host và cấu hình.

### `pwsh -NonInteractive`

PowerShell 7 hỗ trợ:

```powershell
pwsh -NoProfile -NonInteractive -File './Report.ps1'
```

Theo tài liệu PowerShell, `-NonInteractive` dành cho script không cần user input; các thao tác tương tác như `Read-Host` hoặc confirmation prompt sẽ gây lỗi thay vì chờ tương tác. `-NoProfile` tránh phụ thuộc profile của người dùng.

Trên Windows PowerShell, có thể dùng `powershell.exe -NoProfile -NonInteractive -File ...` nếu runtime đó cần hỗ trợ.

**Quan trọng:** `-NonInteractive` không tự điền tham số, cung cấp credential, chấp nhận xác nhận destructive hay chuyển một ứng dụng GUI bên ngoài thành ứng dụng headless. Nó là **hàng rào phát hiện lời nhắc của PowerShell host**, không phải toàn bộ giải pháp automation.

## 40. PowerShell: dùng `param(...)` thay cho prompt

Một file `Hello.ps1` có thể nhận tham số bắt buộc:

```powershell
param(
    [Parameter(Mandatory)]
    [ValidateNotNullOrEmpty()]
    [string] $Name
)

Write-Output "Hello, $Name"
```

Gọi tự động:

```powershell
pwsh -NoProfile -NonInteractive -File './Hello.ps1' -Name 'Mai Nguyen'
```

### Một điểm dễ bỏ sót

`[Parameter(Mandatory)]` giúp validation, nhưng nếu thiếu tham số, PowerShell có thể yêu cầu người dùng **nhập tham số bắt buộc** ở một số host khi chạy tương tác. Với `-NonInteractive`, lời nhắc đó có thể trở thành lỗi, đúng với mục tiêu headless.

Nếu cần error message và mã thoát có chủ đích, có thể làm tham số tùy chọn ở lớp binding rồi **tự kiểm tra ngay đầu script**:

```powershell
param([string] $Name)

if ([string]::IsNullOrWhiteSpace($Name)) {
    [Console]::Error.WriteLine('Missing -Name')
    exit 2
}

Write-Output "Hello, $Name"
```

Cách này phù hợp cho CLI cần hợp đồng exit code rõ, nhưng không nhất thiết tốt hơn attribute binding trong mọi module/function. Chọn nhất quán theo thiết kế ứng dụng.

## 41. PowerShell: `$Host`, `[Console]` và khả năng tương tác

Một số script kiểm tra:

```powershell
$Host.Name
[Console]::IsInputRedirected
[Console]::IsOutputRedirected
```

Chúng cung cấp thông tin hữu ích về host/console hoặc redirection trong bối cảnh có console phù hợp, nhưng **không bảo đảm** có người đang ngồi ở bàn phím.

- Một host GUI/IDE/remoting không nhất thiết có console thông thường.
- Một CI runner có thể cung cấp terminal giả.
- `Read-Host` có thể được host implement khác nhau.
- `[Console]` có thể không hoạt động như mong đợi trong mọi loại host.
- Biến `$Host.Name` chỉ là danh tính host, không phải cơ chế cấp quyền.

**Cách đáng tin hơn:** Dùng **hợp đồng CLI explicit** cho automation (`-Name`, `-Config`, `-NonInteractive`), chỉ hỏi khi người gọi yêu cầu rõ và có host UI phù hợp; xử lý thất bại theo `try/catch` thay vì treo hoặc tự suy đoán.

## 42. PowerShell: `-Confirm` và `-WhatIf`

Một số **advanced functions/cmdlets có hỗ trợ ShouldProcess** cung cấp common parameters:

```powershell
# Cú pháp minh họa; chỉ có ý nghĩa với lệnh hỗ trợ ShouldProcess.
Some-ShouldProcessCommand -WhatIf
```

```powershell
# Tắt confirmation prompt cho một lệnh cụ thể khi thao tác đã được phê duyệt.
Some-ShouldProcessCommand -Confirm:$false
```

- `-WhatIf` thường mô phỏng tác động của command hỗ trợ cơ chế này.
- `-Confirm:$false` kiểm soát confirmation của những command có hỗ trợ.
- Không phải **mọi** chương trình native hoặc cmdlet đều có `-WhatIf`/`-Confirm`.
- `-Confirm:$false` không thay quyền filesystem, authentication hay phê duyệt tổ chức.
- Đừng áp dụng `-Confirm:$false` hàng loạt cho thao tác destructive không được duyệt.

### Thiết kế function rõ ràng với `SupportsShouldProcess`

Một function có thể viết:

```powershell
function Invoke-LabPlan {
    [CmdletBinding(SupportsShouldProcess = $true)]
    param([string] $Target)

    if ($PSCmdlet.ShouldProcess($Target, 'Simulate action')) {
        Write-Output "Would operate on: $Target"
    }
}
```

Đoạn này chỉ in thông báo, không sửa tài nguyên thật. Nếu sau này chuyển thành function có side effect, cần kiểm tra quyền, scope, input và contract của action, không chỉ dựa vào `ShouldProcess`.

## 43. PowerShell: `try/catch`, mã lỗi và stdout/stderr

Một script tự động nên để lỗi có trạng thái rõ:

```powershell
param([string] $Name)

try {
    if ([string]::IsNullOrWhiteSpace($Name)) {
        throw 'Missing -Name'
    }

    Write-Output "Hello, $Name"
    exit 0
}
catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 2
}
```

Mẫu trên minh họa `exit` tường minh cho một **script ứng dụng**; không chép nguyên vào module định dùng trong phiên tương tác, vì `exit` có thể kết thúc scope/process theo cách không mong muốn.

### `$?` không phải `$LASTEXITCODE`

Khi PowerShell chạy chương trình native:

```powershell
& some-native-tool --check
$code = $LASTEXITCODE
```

`$LASTEXITCODE` là mã số từ native command; `$?` là Boolean phản ánh thành công của lệnh/câu lệnh gần nhất theo quy tắc PowerShell. Nếu script gọi nhiều command, lưu `$LASTEXITCODE` **ngay sau native command** để tránh nhầm với status của lệnh khác.

Trong `finally`/cleanup, không để một lệnh log thành công làm script trả `0` khi tác vụ chính đã thất bại.

## 44. CMD/batch: `set /p` không phù hợp cho automation mặc định

Trong CMD batch:

```bat
@echo off
set /p "NAME=Enter a name: "
echo Name=%NAME%
```

`set /p` là cơ chế đọc input; khi Task Scheduler hoặc CI không có input tương tác, nó có thể gặp EOF hoặc hành vi khác tùy console/redirect. **Không nên để toàn bộ job phụ thuộc vào việc có ai nhập ở prompt.**

Thay bằng tham số:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

if "%~1"=="" (
    echo Missing NAME argument. 1>&2
    endlocal & exit /b 2
)

echo Name=%~1
endlocal & exit /b 0
```

Ví dụ chỉ dành cho **tên công khai, đơn giản**; trong CMD, dữ liệu tham số chứa dấu `%`, `!`, `&`, dấu quote hoặc ký tự đặc biệt có nhiều quy tắc parsing và expansion. Đối với input tùy ý không tin cậy, PowerShell hoặc một công cụ nhận dữ liệu qua API an toàn thường phù hợp hơn việc ghép chuỗi CMD.

## 45. CMD `choice` và timeout không làm thành automation an toàn

CMD có thể cung cấp tiện ích `choice` với cách lựa chọn và timeout:

```cmd
choice /C YN /N /T 5 /D N /M "Continue?"
```

Ví dụ chọn mặc định `N` sau khoảng thời gian định trước **khi tiện ích có hỗ trợ**. Nhưng:

- Đây vẫn là một **quyết định nghiệp vụ** cần hợp đồng.
- Nó không bảo đảm an toàn với thao tác destructive.
- Có thể khác hành vi khi không có console/input.
- Nếu dùng trong script, cần kiểm tra **mã ERRORLEVEL ngay sau lệnh**.
- Một timeout cho `choice` không đặt deadline cho chương trình chính sau khi chọn.

Khi mục tiêu là job không tương tác, tốt hơn **không đặt câu hỏi**: kiểm tra điều kiện, dùng flag được phê duyệt hoặc trả lỗi khi thiếu quyết định cần thiết.

### `ERRORLEVEL` trong batch

Một native command có thể trả mã vào `ERRORLEVEL`. Chụp ngay sau bước quan trọng:

```bat
cmd /d /c exit /b 7
set "WORK_RC=%ERRORLEVEL%"

echo Cleanup log
exit /b %WORK_RC%
```

Đừng đọc `%ERRORLEVEL%` sau một loạt lệnh log/cleanup rồi đoán đó vẫn là mã công việc. Trong khối `(...)`, còn phải xét **mở rộng `%VAR%` khi parse** và delayed expansion nếu sử dụng.

## 46. Chế độ tương tác của ứng dụng và khả năng xác thực

Có những thao tác **bắt buộc** có người hoặc yếu tố bảo mật tương tác:

- Đăng nhập bằng MFA không có flow dành cho automation.
- Xác nhận giao dịch phá hủy ở một hệ thống yêu cầu phê duyệt trực tiếp.
- Chấp thuận quyền ứng dụng qua giao diện quản trị.
- Cắm thiết bị phần cứng/khóa bảo mật cần thao tác vật lý.
- Giải quyết conflict yêu cầu chuyên gia xác định ý nghĩa dữ liệu.

Đối với các thao tác này, **đừng làm giả tương tác** bằng cách cấp TTY, truyền `yes`, vô hiệu kiểm tra hoặc ghi lại mật khẩu vào script. Giải pháp phù hợp có thể là:

1. Tách bước cần con người thành một **approval gate** của workflow.
2. Dùng API/service principal/managed identity được cấp quyền và giám sát cho tác vụ được phép tự động.
3. Chờ người vận hành xử lý rồi mới tiếp tục khi được hệ thống xác nhận.
4. Nếu không có cách noninteractive hợp lệ, **báo blocker và kết thúc** thay vì cố vượt qua.

Tự động hóa có giới hạn tương tác rõ ràng **tăng** khả năng kiểm soát, không phải giảm bảo vệ.

## 47. Log và tiến độ trong môi trường không có terminal

Các hiệu ứng giao diện như spinner, progress bar, carriage return `\r`, color codes hoặc cập nhật cùng một dòng có thể làm CI log khó đọc.

Một CLI nên phân biệt:

| Loại output | Nơi gửi | Hợp đồng |
| --- | --- | --- |
| Dữ liệu JSON/CSV hoặc giá trị kết quả | stdout | Máy đọc được, không trộn prompt. |
| Chẩn đoán lỗi, warning, trạng thái ngắn | stderr | Có context để điều tra. |
| Tiến độ interactive | TTY khi người dùng yêu cầu | Không phải một phần API dữ liệu. |
| Structured logs | Tệp hoặc log collector | Gắn task ID, time, status theo policy. |

Ví dụ:

```sh
printf '{"count":3}\n'
printf 'Processed 3 records\n' >&2
```

Khi caller redirect stdout, dữ liệu JSON vẫn không bị lẫn dòng trạng thái.

### Đừng suy kết quả từ log

Một dòng `Done` không chứng minh exit status `0`. CI thường dùng mã thoát của process chính, nên phải trả code chính xác và tránh che lỗi bằng lệnh ghi log chạy sau cùng.

## 48. Buffering và thông báo “không thấy tiến độ”

Trong terminal, một chương trình có thể flush output theo dòng; khi stdout trở thành pipe/file, nó có thể dùng buffering khác. Một job headless có thể **đang xử lý bình thường nhưng log xuất hiện chậm**.

Không kết luận “script bị treo vì không thấy output” nếu chưa kiểm tra:

- Process còn đang chạy hay đã chết?
- Có request/IO đang chờ?
- Stdout/stderr bị redirect tới đâu?
- Tool có chế độ progress hoặc log phù hợp cho batch không?
- Buffering có thay đổi khi stdout không là TTY?
- Có timeout/deadline ứng dụng không?

Một số tool có flag line-buffered hoặc unbuffered, nhưng cú pháp không thống nhất. Tùy chọn như `stdbuf` là tiện ích theo nền tảng, **không phải lời giải portable cho mọi runtime**.

## 49. Môi trường, PATH và working directory

Script tương tác đôi khi “chạy được” vì người dùng có profile chứa alias, function, PATH và biến cấu hình. Trong automation:

- `PATH` có thể khác.
- Working directory có thể là HOME hoặc thư mục do runner chọn.
- Các alias/function chỉ tồn tại trong interactive shell không được nạp.
- Home directory và quyền file khác.
- SSH agent/keyring không hoạt động hoặc không được mở khóa.
- Locale và encoding ảnh hưởng dữ liệu được phân tích.

### Cách giảm phụ thuộc

- Dùng đường dẫn tuyệt đối hoặc root do caller cung cấp.
- Kiểm tra công cụ bắt buộc bằng `command -v` trong POSIX shell.
- Kiểm tra file config/read permission trước khi xử lý.
- Không yêu cầu `~/.bashrc` hoặc PowerShell profile là điều kiện tiên quyết âm thầm.
- Với cron/service, thiết lập environment cần thiết bằng cơ chế chính thức.
- Với PowerShell, dùng `$PSScriptRoot` và `Join-Path` thay vì đoán CWD.

Đây là **giới hạn tương tác của môi trường**: nhiều sự thuận tiện trong terminal cá nhân không tồn tại trong phiên chạy tự động.

## 50. Quy trình chuyển script tương tác thành script headless

Một chiến lược thực tế:

1. **Liệt kê mọi điểm có thể hỏi:** `read`, `select`, `Read-Host`, `set /p`, `choice`, `sudo`, SSH, Git, editor, installer, GUI, MFA.
2. **Xác định nguồn input:** CLI argument, config file, stdin có hợp đồng, secret store hoặc approval gate.
3. **Cấm fallback prompt ngầm** trong đường chạy batch.
4. **Phân biệt lỗi thiếu input và lỗi sai input**, trả mã/diagnostic riêng.
5. **Kiểm tra TTY** chỉ ở chế độ người dùng chủ động yêu cầu.
6. **Thiết lập timeout/deadline**, retry/backoff và cancellation cho các hoạt động có thể treo.
7. **Ghi output ổn định:** stdout cho dữ liệu, stderr cho chẩn đoán, không spinner trong pipeline.
8. **Chạy với environment tối giản**, không giả định profile hoặc agent cá nhân.
9. **Thử không có TTY**, stdin EOF, redirect và command con lỗi.
10. **Kiểm tra mã thoát ở caller/runner**, không chỉ thấy thông báo “Done”.
11. **Đánh giá bảo mật**: không bỏ xác thực/confirmation nguy hiểm để đạt mục tiêu “không hỏi”.
12. **Document contract** cho người chạy: flag bắt buộc, timeout, exit status, chỗ lấy log và quy trình phê duyệt.

## 51. Ma trận kiểm thử không tương tác

| Trường hợp | Cách thử minh họa | Kết quả mong muốn |
| --- | --- | --- |
| Có tham số bắt buộc | `sh name-tool.sh --name Mai` | Kết thúc `0`, in dữ liệu. |
| Nhận stream đúng hợp đồng | `printf 'Lan\n' \| sh name-tool.sh --from-stdin` | Đọc một dòng, kết thúc `0`. |
| Dòng cuối không có newline | `printf 'An' \| sh name-tool.sh --from-stdin` | Vẫn lấy `An`. |
| Stdin EOF | `sh name-tool.sh --from-stdin < /dev/null` | Trả `3`, không treo. |
| Thiếu tham số | `sh name-tool.sh` | Trả `2`, usage trên stderr. |
| Yêu cầu prompt nhưng không có TTY | `sh name-tool.sh --ask < /dev/null` | Trả `4`, không tự mở TTY. |
| Tên rỗng | `sh name-tool.sh --name ''` | Trả `2`. |
| Đường dẫn chứa dấu cách | CLI quote đúng `"path with spaces"` | Không bị tách tham số. |
| Chạy từ CWD khác | Gọi script bằng path đúng | Không phụ thuộc root ngẫu nhiên. |
| Tool cần sudo không có credential | `sudo -n ...` với quyền theo test | Thất bại rõ, không hỏi. |
| SSH không có credentials/host trust | `BatchMode=yes` trong test được kiểm soát | Lỗi có status thay vì prompt. |
| PowerShell gọi Read-Host | `pwsh -NonInteractive ...` | Báo lỗi tương tác thay vì treo. |
| Job con trả nonzero | Chạy worker mô phỏng | Wrapper giữ nonzero. |
| Output redirect | `> result.txt 2> errors.txt` trong workspace lab | Data và diagnostic tách biệt. |
| Lệnh bị treo/timeout | Harness có deadline an toàn | Có chính sách hủy/cleanup/status. |

**Không dùng công cụ cài đặt, xóa dữ liệu, đổi quyền hoặc SSH thật chỉ để “thử thiếu prompt”.** Dùng harness mô phỏng và môi trường kiểm thử được cấp quyền.

## 52. Trường hợp lỗi: câu hỏi Yes/No được trả lời bằng dữ liệu input

Giả sử một công cụ đọc CSV từ stdin rồi hỏi:

```text
Overwrite existing report? [y/N]
```

Nếu người gọi đang pipe dữ liệu, dòng tiếp theo của CSV có thể bị sử dụng làm câu trả lời. Đây là một vi phạm hợp đồng có thể gây **mất dữ liệu hoặc ra quyết định sai**.

### Sửa thiết kế

- Không hỏi confirmation qua cùng stdin dùng cho dữ liệu máy.
- Nếu target đã tồn tại, **trả lỗi có mã rõ** trừ khi người gọi cung cấp một lựa chọn cụ thể đã được phê duyệt.
- Đối với dữ liệu quan trọng, dùng dry-run/plan và bước apply được kiểm soát.
- Với kết quả tạo mới, sử dụng cơ chế tránh ghi đè ngoài ý muốn và đường dẫn do caller quản lý.
- Việc dữ liệu có chứa chữ `y` **không bao giờ là sự đồng ý của người vận hành**.

## 53. Bài tập tự kiểm tra

### Bài 1 — Noninteractive và TTY

**Hỏi:** Một script được gọi từ terminal nhưng chạy bằng `sh ./task.sh`. Có chắc nó là interactive shell không?

**Đáp án:** Không. Shell thực thi file script thường noninteractive, dù stdin có thể trỏ tới TTY. Phải phân biệt shell mode và tình trạng descriptor.

### Bài 2 — Kiểm tra stdin

**Hỏi:** POSIX shell dùng biểu thức nào để kiểm tra FD 0 có phải terminal?

**Đáp án:**

```sh
[ -t 0 ]
```

Nó không chứng minh người dùng đang hiện diện.

### Bài 3 — `TERM`

**Hỏi:** `TERM=xterm` có bảo đảm stdin là terminal không?

**Đáp án:** Không. `TERM` là biến mô tả/cấu hình terminal, không phải kết quả kiểm tra descriptor.

### Bài 4 — Stream không phải prompt

**Hỏi:** Trong `printf 'abc\n' | tool`, tại sao tool có thể có input dù stdin không phải TTY?

**Đáp án:** Vì FD 0 là **pipe** có dữ liệu, không cần terminal để truyền byte.

### Bài 5 — `/dev/tty`

**Hỏi:** Redirect `</dev/null` có loại bỏ được mọi prompt không?

**Đáp án:** Không. Một chương trình có thể mở `/dev/tty`, dùng GUI hoặc API khác. `/dev/null` chỉ thay đổi stdin được redirect.

### Bài 6 — EOF

**Hỏi:** Khi `read` gặp EOF trước khi có dòng hoàn chỉnh, script phải làm gì?

**Đáp án:** Kiểm tra status; coi EOF là hoàn tất bình thường nếu đang đọc stream đến hết, hoặc là lỗi thiếu input nếu một dòng bắt buộc chưa được cung cấp.

### Bài 7 — Dòng không có newline

**Hỏi:** Vì sao mẫu `IFS= read -r line || [ -n "$line" ]` được dùng?

**Đáp án:** Nó giữ phần dữ liệu cuối không có newline khi `read` trả nonzero do EOF; không phải cơ chế đọc binary hoàn chỉnh.

### Bài 8 — Bash `read -t`

**Hỏi:** Có thể dùng `read -t 5` trong mọi `/bin/sh` không, và nó có luôn timeout khi đọc regular file không?

**Đáp án:** Không. `-t` là tùy chọn Bash, không POSIX; theo tài liệu Bash nó không có tác dụng timeout cho regular file.

### Bài 9 — `--ask`

**Hỏi:** Vì sao script mẫu yêu cầu cả `--ask` và kiểm tra TTY, thay vì tự hỏi khi `[ -t 0 ]` đúng?

**Đáp án:** Vì có TTY không đồng nghĩa người gọi đồng ý hoặc có người nhập. `--ask` là yêu cầu tương tác **tường minh**.

### Bài 10 — `yes |`

**Hỏi:** Vì sao `yes | installer` không phải biện pháp chung an toàn?

**Đáp án:** Có thể xác nhận thao tác nguy hiểm ngoài dự tính, không giải quyết chương trình đọc `/dev/tty`/GUI và không cấp quyền/xác thực hợp lệ.

### Bài 11 — Sudo

**Hỏi:** `sudo -n` có tự cấp quyền root hoặc bỏ qua chính sách mật khẩu không?

**Đáp án:** Không. Nó ngăn hỏi tương tác; nếu thiếu quyền/credential, lệnh trả lỗi.

### Bài 12 — SSH

**Hỏi:** Tùy chọn OpenSSH nào thường dùng để tắt prompt trong automation?

**Đáp án:** `-o BatchMode=yes`. Cần song song quản lý known_hosts tin cậy, credential và exit status; `-T` chỉ giải quyết cấp pseudo-TTY.

### Bài 13 — Host key

**Hỏi:** Có nên đặt `StrictHostKeyChecking=no` đại trà để job SSH không hỏi lần đầu?

**Đáp án:** Không. Cần xác minh host key/CA qua nguồn tin cậy và cấu hình known_hosts đúng.

### Bài 14 — PowerShell

**Hỏi:** PowerShell 7 có tùy chọn nào để biến các prompt PowerShell thành lỗi thay vì chờ?

**Đáp án:** `pwsh -NonInteractive`, thường kết hợp `-NoProfile -File ...`.

### Bài 15 — Mandatory parameter

**Hỏi:** Vì sao `[Parameter(Mandatory)]` vẫn cần được kiểm thử trong PowerShell headless?

**Đáp án:** Vì thiếu tham số trong phiên tương tác có thể kích hoạt lời nhắc điền tham số; với `-NonInteractive` nó phải thất bại rõ, và script có thể cần mã lỗi/diagnostic riêng.

### Bài 16 — `-Confirm:$false`

**Hỏi:** Có nên thêm `-Confirm:$false` cho mọi lệnh destructive trong CI không?

**Đáp án:** Không. Chỉ dùng khi command hỗ trợ và hành động cụ thể đã được phê duyệt; nó không thay xác thực hay review an toàn.

### Bài 17 — CMD

**Hỏi:** Vì sao `set /p` không nên được dùng làm cách duy nhất lấy tên project trong batch Task Scheduler?

**Đáp án:** Có thể không có console/input tương tác, gặp EOF hoặc treo. Nên nhận tham số/config rõ.

### Bài 18 — Exit code

**Hỏi:** Một tool báo lỗi input trên stderr nhưng script cuối cùng in `Done` và trả `0`. CI có thể báo gì?

**Đáp án:** CI có thể báo thành công sai. Wrapper phải lưu/trả mã lỗi của tác vụ chính.

### Bài 19 — CI environment

**Hỏi:** Đặt `CI=true` có làm ứng dụng tự động không hỏi, không cần kiểm tra gì nữa không?

**Đáp án:** Không. Đây chỉ là một quy ước; từng tool có cơ chế prompt riêng và phải được cấu hình, kiểm thử.

### Bài 20 — Pseudo-TTY

**Hỏi:** `ssh -tt` có bảo đảm có con người trả lời lời nhắc không?

**Đáp án:** Không. Nó yêu cầu cấp pseudo-TTY, không tạo người vận hành hay phê duyệt.

### Bài 21 — Secret

**Hỏi:** Khi CI thiếu mật khẩu/credential, nên hard-code secret hoặc đưa nó vào command line để tránh prompt không?

**Đáp án:** Không. Dùng secret store/identity được cấp quyền; nếu thiếu credential hợp lệ, báo lỗi và dừng.

### Bài 22 — Timeout

**Hỏi:** Timeout cho một lệnh có tự dọn mọi child process, khóa và file tạm không?

**Đáp án:** Không. Cần chính sách hủy, cleanup, thu status và deadline cho những tài nguyên liên quan.

## 54. Checklist trước khi triển khai script tự động

- [ ] Đã liệt kê tất cả lệnh có thể yêu cầu input/confirmation/GUI?
- [ ] Có hợp đồng rõ về input từ CLI, config, environment và stdin?
- [ ] Trong đường CI/cron/service, script **không tự hỏi người dùng**?
- [ ] Nếu thiếu dữ liệu bắt buộc, script báo lỗi sớm và trả nonzero?
- [ ] Đã phân biệt shell interactive với stdin là TTY?
- [ ] Không dùng `TERM`, `CI=true` hoặc TTY làm bằng chứng có người phê duyệt?
- [ ] Dữ liệu qua stdin không bị lệnh prompt đọc như câu trả lời Yes/No?
- [ ] Nếu cần tương tác, người gọi phải bật mode rõ và có kênh nhập phù hợp?
- [ ] EOF, input rỗng và dòng cuối thiếu newline được xử lý theo hợp đồng?
- [ ] Không áp dụng tùy chọn `read -t` của Bash cho POSIX `/bin/sh`?
- [ ] Có timeout/deadline cho nguồn có thể chờ vô hạn?
- [ ] Có giới hạn retry/backoff và đường hủy an toàn?
- [ ] Không dùng `yes |`, `-Confirm:$false` hoặc `--yes` như bypass bảo mật đại trà?
- [ ] Nếu có sudo, dùng policy/identity phù hợp và tránh prompt không có người xử lý?
- [ ] Nếu có SSH, quản lý `BatchMode`, credential, host key và timeout?
- [ ] Nếu có Git/installer, đã kiểm tra editor, credential helper, license và prompt?
- [ ] Chạy trong cron/systemd/CI/container với PATH, CWD và environment rõ?
- [ ] PowerShell có thể chạy `-NoProfile -NonInteractive` khi phù hợp?
- [ ] CMD/Task Scheduler không dùng `set /p` làm dependency ngầm?
- [ ] stdout chỉ có dữ liệu hợp đồng, stderr có chẩn đoán?
- [ ] Status của lệnh con/pipeline được thu và truyền đúng lên runner?
- [ ] Đã thử input EOF, stdin pipe, stdout redirect và thiếu TTY?
- [ ] Có bước phê duyệt riêng nếu tác vụ thật sự cần người xác nhận?
- [ ] Không đưa secret vào source code, log hoặc command line ngoài chính sách an toàn?
- [ ] Không có hành động destructive ngoài phạm vi khi input bị thiếu/sai?

## 55. Tài liệu tham khảo chính thức

- [GNU Bash Reference Manual — Bash Builtins (`read`, bao gồm `-p`, `-s`, `-t`)](https://www.gnu.org/software/bash/manual/bash.html).
- [Microsoft Learn — `about_Pwsh`, tham số `-NonInteractive`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pwsh).
- [Microsoft Learn — `about_PowerShell_exe`, `-NonInteractive` cho Windows PowerShell](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_powershell_exe).
- [OpenBSD Manual — `ssh_config(5)`, `BatchMode`](https://man.openbsd.org/ssh_config.5).
- [Linux man-pages — `sudo(8)`, `-n`/`--non-interactive`](https://man7.org/linux/man-pages/man8/sudo.8.html).

Tài liệu và tùy chọn có thể thay đổi theo phiên bản shell/công cụ. Trước khi đưa vào production, kiểm tra `--help`/manual của **phiên bản thật đang chạy** và test trong môi trường có điều kiện tương đương runner.

## 56. Tổng kết

**Script chạy tự động không được âm thầm phụ thuộc người dùng trả lời prompt.** Một stdin không phải TTY vẫn có thể chứa dữ liệu; một phiên có TTY vẫn có thể không có người vận hành. `read`, `Read-Host`, `set /p`, `sudo`, SSH, editor và installer có thể gây lỗi hoặc treo theo những cách khác nhau. Vì thế, phải thiết kế CLI/config có **nguồn đầu vào, trạng thái lỗi và thời gian chờ rõ ràng**.

Trong POSIX `sh` và Bash, dùng `[ -t FD ]` để quan sát terminal của descriptor, `$-` trong Bash để biết interactive shell, và `IFS= read -r` khi **cố ý** đọc dữ liệu văn bản. Đừng dùng `yes |` để tự động phê duyệt mọi thao tác. Với sudo, **`-n` chỉ ngăn prompt**, còn với SSH, `BatchMode=yes` chỉ loại bỏ tương tác — quyền và sự tin cậy vẫn phải được cấu hình đúng.

Trong PowerShell, `-NoProfile -NonInteractive` giúp phát hiện prompt không phù hợp cho CI/Task Scheduler; nên dùng `param(...)`, `try/catch` và mã thoát tường minh. Trong CMD, tránh lấy `set /p` hoặc `choice` làm phụ thuộc của batch chạy theo lịch.

Một automation tốt **không giả lập sự có mặt của con người**: nó nhận những gì đã được phép và cấu hình, xử lý thiếu input bằng lỗi có thể kiểm tra, bảo vệ secret, dừng có giới hạn và cho caller biết chính xác công việc thành công hay thất bại.
