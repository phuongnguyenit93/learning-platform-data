# Ctrl-C, Ctrl-D, Ctrl-Z và ý nghĩa theo môi trường

## 1. Ba tổ hợp phím giống nhau về hình thức nhưng khác bản chất

Khi học dòng lệnh, người dùng thường ghi nhớ nhanh: **Ctrl+C để dừng, Ctrl+D để thoát, Ctrl+Z để tạm dừng**. Quy tắc này có ích khi bắt đầu với terminal Unix tương tác, nhưng không phải hợp đồng đúng trong mọi môi trường. Ba tổ hợp có cơ chế nền tảng khác nhau:

- **Ctrl+C** thường là ký tự *interrupt* do terminal Unix nhận diện rồi tạo **SIGINT** cho nhóm tiến trình foreground. Nó không đơn giản là “đóng cửa sổ” hoặc “luôn giết tiến trình”.
- **Ctrl+D** thường là ký tự *end-of-file* trong chế độ nhập dòng của terminal Unix. Nó tác động lên **thao tác đọc**, không phải tín hiệu hệ điều hành mang tên “SIGEOF”.
- **Ctrl+Z** thường là ký tự *suspend* trên terminal Unix có chế độ tín hiệu phù hợp: terminal gửi **SIGTSTP** đến foreground process group. Nhưng trên Windows `cmd.exe`, Ctrl+Z lại thường được dùng như **dấu kết thúc nhập liệu** trong một số ngữ cảnh, không phải lệnh đưa job xuống nền.

Bài thuộc chương **Tương tác terminal**, module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**: làm chủ shell, quoting, đường dẫn, biến môi trường, luồng vào/ra, pipeline, mã thoát và tiến trình; phân biệt Bash với PowerShell để tự động hóa an toàn, có thể kiểm tra. Mục tiêu ở đây không chỉ nhớ phím, mà còn xác định **ai đang nhận phím, chế độ terminal nào đang hoạt động và tác động có tới dữ liệu hay tiến trình**.

### 1.1. Bảng đối chiếu ban đầu

| Tổ hợp | Terminal Unix ở chế độ thường gặp | Loại sự kiện | Ảnh hưởng điển hình |
| --- | --- | --- | --- |
| **Ctrl+C** | Ký tự `intr`, thường là `^C` | Tín hiệu **SIGINT** khi `ISIG` bật | Yêu cầu ngắt foreground process group |
| **Ctrl+D** | Ký tự `eof`, thường là `^D` | Điều khiển **đọc stdin** khi `ICANON` bật | Kết thúc một lần đọc; có thể khiến ứng dụng thấy EOF |
| **Ctrl+Z** | Ký tự `susp`, thường là `^Z` | Tín hiệu **SIGTSTP** khi `ISIG` bật | Yêu cầu dừng foreground process group |

Bảng mô tả **cấu hình terminal Unix thông dụng**, không phải luật cho mọi terminal emulator, mọi ứng dụng full-screen, shell Windows hay chương trình đã tự thay đổi chế độ nhập. Người dùng có thể đổi cách ánh xạ các ký tự điều khiển.

### 1.2. Cần phân biệt năm lớp

```mermaid
flowchart TD
    K["Bàn phím: Ctrl+C / Ctrl+D / Ctrl+Z"] --> E["Terminal emulator / giao diện đầu cuối"]
    E --> T{"Thiết bị terminal / pty và termios"}
    T -->|"ISIG, ký tự điều khiển"| S["Tín hiệu đến foreground process group"]
    T -->|"ICANON, VEOF"| R["Trạng thái của read(stdin)"]
    T -->|"Raw mode hoặc chế độ khác"| B["Byte / chuỗi phím do chương trình xử lý"]
    S --> P["Shell và tiến trình đang foreground"]
    R --> P
    B --> P
    P --> O["Kết quả: tiếp tục, dừng, kết thúc, hoặc xử lý riêng"]
```

Lớp **ứng dụng** vẫn quyết định cách nó xử lý dữ liệu/tín hiệu: một shell có thể hiện prompt mới, một trình soạn thảo có thể thực hiện lệnh riêng, còn một ứng dụng có handler SIGINT có thể chọn dọn dẹp rồi tiếp tục chạy.

## 2. Phân biệt terminal, shell, ứng dụng và stdin

**Terminal emulator** (ví dụ cửa sổ terminal đồ họa) cung cấp giao diện nhập/xuất. Trên Unix, một phiên tương tác thường sử dụng **pseudo-terminal (pty)**, với terminal driver ở kernel có các thiết lập *line discipline*. **Shell** (Bash, zsh, dash...) là chương trình đọc lệnh; nó chỉ là một trong những chương trình có thể đứng ở foreground.

**stdin** (*standard input*, file descriptor 0 theo thông lệ Unix) có thể đến từ terminal, tệp hoặc pipe. Một phím bạn nhấn trong cửa sổ terminal **không tự đi vào stdin** của chương trình đang đọc một tệp:

```sh
# Trong lệnh này, stdin của cat đến từ tệp, không từ bàn phím:
cat < 'notes.txt'
```

Nếu tệp không tồn tại, lệnh sẽ báo lỗi. Ngược lại:

```sh
# Khi không có chuyển hướng, cat thường kế thừa stdin của shell:
cat
```

Trong terminal Unix tương tác ở chế độ nhập dòng, bạn có thể nhập chữ rồi Enter, nhấn Ctrl+D trên dòng trống để kết thúc đầu vào của `cat`. Nếu `cat` chạy từ một pipe, EOF lại đến từ **đầu ghi pipe được đóng**, không phải do người dùng bấm một tổ hợp phím.

### 2.1. Foreground process group: ai nhận Ctrl+C và Ctrl+Z?

Trong shell có *job control*, mỗi pipeline foreground thường thuộc một **process group** riêng. Thiết bị terminal có một **foreground process group ID (TPGID)**. Khi terminal tạo SIGINT/SIGTSTP, mục tiêu thường là **nhóm foreground**, không phải PID của riêng lệnh cuối.

```mermaid
flowchart LR
    T["Controlling terminal"] -->|"SIGINT / SIGTSTP"| G["Foreground PGID"]
    G --> P1["Pipeline stage A"]
    G --> P2["Pipeline stage B"]
    G --> P3["Pipeline stage C"]
    H["Interactive shell"] -.->|"Chuyển foreground / thu trạng thái"| G
```

Nếu các công đoạn trong cùng nhóm, một lần Ctrl+C có thể làm nhiều tiến trình cùng nhận SIGINT. Nhưng ứng dụng có thể tự cài handler, đổi process group/session hoặc sinh thêm tiến trình, vì vậy **không cam kết Ctrl+C sẽ dừng mọi tiến trình con/cháu** của một workflow.

### 2.2. Prompt đang chờ lệnh khác ứng dụng đang chạy

Tại prompt Bash, shell thường trực tiếp xử lý Ctrl+C bằng cách bỏ dòng lệnh đang soạn hoặc quay về prompt mới. Khi một công việc foreground chạy, shell thường giao quyền foreground cho nhóm của công việc, và SIGINT nhắm nhóm đó.

**Ví dụ:**

```text
$ sleep 30
^C
$
```

Đây là mô phỏng một phiên terminal Unix, không phải output cố định của mọi hệ. `^C` có thể được hiển thị hoặc không tùy thiết lập echo; `sleep` có thể kết thúc bằng hành vi mặc định khi nhận SIGINT.

### 2.3. Ứng dụng có thể đọc phím trực tiếp

Các chương trình như trình chỉnh sửa toàn màn hình, shell line editor hoặc terminal UI có thể đưa thiết bị vào chế độ **không chuẩn tắc (*noncanonical*)** hoặc *raw mode*, hoặc tự cài handler phím/tín hiệu. Trong các ngữ cảnh này:

- Ctrl+D có thể mang nghĩa **xóa ký tự**, **chuyển màn hình**, **thoát ứng dụng** hoặc dữ liệu literal tùy ứng dụng.
- Ctrl+Z có thể được ứng dụng xử lý hoặc vẫn gây tín hiệu dừng nếu chế độ `ISIG` còn bật.
- Ctrl+C có thể bị chặn để thực hiện cleanup, hủy tác vụ nội bộ hoặc được diễn giải khác.

Vì thế trước khi thử tổ hợp phím, xác định bạn đang ở **shell prompt, chương trình foreground hay một terminal UI riêng**.

## 3. Ctrl+C trong Unix: SIGINT là một yêu cầu ngắt

Khi một thiết bị terminal Unix được cấu hình để nhận `^C` làm ký tự `intr` và chế độ phát tín hiệu `ISIG` bật, terminal driver thường gửi **SIGINT** đến foreground process group.

**SIGINT** có hành động mặc định là kết thúc tiến trình theo cơ chế Unix thường gặp. Tuy nhiên, ứng dụng có thể cài xử lý tín hiệu, chặn hoặc bỏ qua SIGINT khi được phép. Vì vậy:

- Ctrl+C **không phải nút “force kill”** tương đương SIGKILL.
- Ctrl+C **không tự xóa dữ liệu hoặc rollback** mọi thay đổi đã thực hiện.
- Một tiến trình có thể đã ghi dữ liệu một phần trước khi bị ngắt.
- Mã thoát mà caller nhìn thấy phụ thuộc shell, trạng thái tiến trình và cách ứng dụng kết thúc.

### 3.1. Thử an toàn với một lệnh nhẹ

Trong terminal Unix/Bash thử nghiệm:

```bash
sleep 30
```

Nhấn **Ctrl+C** khi `sleep` đang foreground. Thông thường, `sleep` kết thúc và shell hiện lại prompt. Nếu ngay sau đó bạn nhập:

```bash
status=$?
printf 'Status cua lenh vua ket thuc: %s\n' "$status"
```

trong Bash, kết quả thường là **130** (theo quy ước shell hay dùng `128 + số tín hiệu SIGINT=2`). Nhưng **đừng biến con số 130 thành hợp đồng tuyệt đối cho mọi shell, mọi hệ Unix hoặc mọi ứng dụng**. Nếu một ứng dụng bắt SIGINT và tự gọi `exit 7`, caller có thể nhận mã 7.

**Quan trọng:** phải lưu `$?` ngay sau lệnh cần quan sát; bất kỳ `printf` hoặc lệnh khác nào chạy xen giữa có thể thay nó.

### 3.2. Ctrl+C với pipeline

```bash
yes demo | head -n 5
```

Đây chỉ là ví dụ về một pipeline ngắn, tự kết thúc khi `head` nhận đủ dòng. Nếu consumer đóng pipe sớm, producer có thể nhận **SIGPIPE**, không nhất thiết là SIGINT. Không nên suy rằng mọi pipeline kết thúc sớm đều do người dùng bấm Ctrl+C.

Với một pipeline chạy dài trong terminal có job control, Ctrl+C thường được gửi tới **nhóm foreground**, trong khi trạng thái **toàn pipeline** mặc định trong POSIX sh thường lấy của công đoạn cuối. Bash hỗ trợ `PIPESTATUS` và `pipefail` để quan sát thêm, nhưng không phải tính năng bắt buộc của mọi `/bin/sh`.

### 3.3. Ctrl+C có thể chỉ ngắt một thao tác của chương trình

Một số ứng dụng hoặc shell tương tác dùng SIGINT để **hủy thao tác đang làm**, giữ tiến trình sống và trở về prompt riêng. Ví dụ một trình thông dịch đang đọc lệnh có thể báo “Interrupted” rồi tiếp tục chờ lệnh mới. Người dùng không thể kết luận PID đã biến mất chỉ vì thấy ký hiệu `^C`.

Nếu tác vụ liên quan ghi file hoặc cơ sở dữ liệu, cần kiểm tra trạng thái công việc và tính đầy đủ của kết quả, không dựa vào cảm giác “đã ngắt nên an toàn”.

### 3.4. Ctrl+C khác lệnh `kill` nhắm PID

Một lệnh Unix như:

```sh
# Chi minh hoa: khong gui den PID bat ky khi chua xac minh
# kill -s INT "$known_pid"
```

gửi SIGINT đến **một PID cụ thể** (nếu tồn tại và được phép), không phải một lần nhập phím tại controlling terminal. Ctrl+C từ terminal có thể nhắm **toàn foreground process group**. Nếu muốn dừng một job chính xác, phải phân biệt process ID, group ID và công cụ quản lý job của shell hiện tại.

## 4. Ctrl+D trong Unix: EOF không phải tín hiệu

Điểm khác biệt nền tảng: khi terminal ở chế độ **canonical input** (`ICANON` bật) và ký tự `VEOF` được gán cho `^D`, Ctrl+D được terminal driver xử lý như **dấu kết thúc đầu vào**. Nó **không gửi SIGINT, SIGTERM hay một tín hiệu mang tên EOF** tới tiến trình.

Trong lập trình, **EOF (*end-of-file*)** là điều kiện mà thao tác đọc có thể gặp khi không còn dữ liệu đầu vào. Một chương trình gọi `read()` có thể nhận kết quả **0 byte** để biểu thị EOF trong những điều kiện tương ứng. Một chương trình cấp cao như `cat`, `read` hoặc shell sẽ tự quyết định có tiếp tục, đóng file hay thoát khi gặp trạng thái ấy.

### 4.1. Ctrl+D khi dòng nhập đang trống

Trong terminal Unix ở chế độ nhập dòng thông thường:

```bash
cat
```

Ngay tại đầu một dòng nhập **chưa có ký tự**, nhấn **Ctrl+D**. `cat` thường quan sát EOF từ stdin và kết thúc, đưa bạn về shell. Tác động này khác hẳn Ctrl+C: chương trình có thể kết thúc theo đường đi **bình thường vì hết dữ liệu**, không phải vì SIGINT.

Ví dụ `cat` thường tự kết thúc mã **0** khi đọc hết stdin mà không xảy ra lỗi. Trong khi đó, nếu nhấn Ctrl+C để ngắt nó, shell thường quan sát trạng thái liên quan SIGINT. Cả hai có thể làm shell hiện lại prompt, nhưng **ý nghĩa thành công/thất bại và cơ chế khác nhau**.

### 4.2. Ctrl+D khi đã có ký tự chưa Enter

Giả sử bạn mở `cat` rồi gõ:

```text
hello
```

nhưng **chưa nhấn Enter**. Trong chế độ canonical, nếu bạn nhấn Ctrl+D sau các ký tự đã gõ, terminal có thể **chuyển các byte đang chờ tới chương trình đọc ngay**, dù không có newline; chương trình không nhất thiết nhận EOF ngay ở lần đọc đó. Nếu bạn nhấn Ctrl+D lần nữa trên dòng trống, chương trình mới có thể thấy EOF.

Đó là lý do Ctrl+D **không phải cách “thoát cưỡng bức”**. Nó là một dấu điều khiển đầu vào, và chương trình có quyền tiếp tục đọc dữ liệu sau lần đọc đã nhận.

### 4.3. Vì sao không có byte `0x04` được gửi như dữ liệu?

Trong chế độ canonical với `VEOF` hoạt động, terminal driver **nhận diện ký tự điều khiển** và dùng nó để quyết định lúc nào hoàn tất việc đọc. Ứng dụng không nhất thiết nhận byte EOT `0x04` trong dữ liệu trả về.

Trong *raw mode* hoặc thiết lập khác, Ctrl+D có thể được ứng dụng nhận như **byte điều khiển hoặc một sự kiện phím**; khi đó hành vi tùy chương trình. Nói “Ctrl+D luôn gửi EOF tới mọi ứng dụng” là không đúng.

### 4.4. EOF không phải sự kiện vật lý “tệp đã bị xóa”

Các trường hợp đều có thể tạo điều kiện EOF nhưng khác nguồn gốc:

| Nguồn stdin | Khi nào chương trình thường quan sát EOF? |
| --- | --- |
| Terminal canonical | `VEOF` được kích hoạt tại ranh giới nhập thích hợp |
| Tệp thường | Đã đọc hết dữ liệu tại vị trí file hiện tại |
| Pipe | Không còn byte để đọc và **mọi đầu ghi có liên quan đã đóng** |
| FIFO | Tùy trạng thái các đầu mở/đóng, đặc biệt phía ghi |
| Socket/stream | Đối tác đóng nửa ghi hoặc có cơ chế chấm dứt luồng tương ứng |

Không có nghĩa EOF tự phát một tín hiệu tới chương trình. **Đầu đọc quyết định** cách phản ứng khi lần đọc không còn dữ liệu.

## 5. Ctrl+D ở shell prompt và trong script dùng `read`

Trong Bash tương tác, khi prompt đang chờ một lệnh mới và **dòng lệnh trống**, Ctrl+D thường được shell line editor hiểu là **EOF**, khiến shell có thể kết thúc phiên hiện tại. Tuy nhiên, hành vi còn phụ thuộc các tùy chọn shell và cách editor xử lý phím.

### 5.1. Tùy chọn `ignoreeof` của Bash

Bash có tùy chọn `ignoreeof`. Trong một số cấu hình, nhấn Ctrl+D tại prompt rỗng không làm Bash thoát ngay mà hiển thị nhắc nhở hoặc yêu cầu thoát có chủ đích.

Trong **một phiên Bash thử nghiệm**, có thể xem:

```bash
shopt -p ignoreeof
```

Lệnh này chỉ **quan sát** thiết lập. Không phải shell nào cũng hỗ trợ `shopt`: đó là builtin của Bash. Để chủ động kết thúc một shell tương tác, có thể nhập `exit` hoặc dùng thao tác thoát của ứng dụng đang chạy theo tài liệu của nó, thay vì dựa mù quáng vào một phím duy nhất.

**Phân biệt:** Ctrl+D ở **shell prompt** có thể làm shell kết thúc; Ctrl+D trong một chương trình đang **đọc stdin** thường chỉ tác động tới chương trình đó. Không có quy tắc rằng một lần Ctrl+D luôn đóng cả terminal emulator.

### 5.2. Lệnh `read` trong POSIX sh

Hãy đặt đoạn sau vào tệp `read-once.sh`:

```sh
#!/bin/sh

printf 'Nhap mot dong (Ctrl+D tren dong trong de bao EOF): ' >&2
if IFS= read -r line; then
    printf 'DATA=<%s>\n' "$line"
    exit 0
else
    read_status=$?
    printf 'Khong doc duoc dong day du; read status=%s\n' "$read_status" >&2
    exit "$read_status"
fi
```

Trong terminal tương tác:

```sh
sh ./read-once.sh
```

Nếu nhập `hello` rồi Enter, `read` thường thành công và in `DATA=<hello>`. Nếu gửi EOF ngay khi chưa nhập ký tự, `read` trả trạng thái khác 0 và script đi vào nhánh xử lý EOF/lỗi.

**Lưu ý quan trọng:** một `read` thất bại không mặc nhiên chứng minh “không có dữ liệu”. Chẳng hạn dòng cuối của một tệp có thể chứa dữ liệu nhưng **không có newline**, khiến `read` đã gán một phần hoặc toàn bộ giá trị vào biến rồi trả trạng thái EOF. Nếu cần giữ dòng cuối, phải có chính sách rõ.

### 5.3. Duyệt dòng cuối không có newline

Mẫu shell POSIX phổ biến:

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf 'LINE=<%s>\n' "$line"
done < 'input.txt'
```

Giải thích:

- `IFS=` giữ khoảng trắng đầu/cuối khi đọc.
- `read -r` không dùng backslash làm ký tự escape của `read`.
- Vế `[ -n "$line" ]` xử lý trường hợp cuối tệp có dữ liệu nhưng chưa có newline.
- `< 'input.txt'` cung cấp stdin từ **tệp**, nên Ctrl+D tại bàn phím không quyết định EOF của vòng lặp.

Nếu tệp trống hoặc không có dòng nào, vòng lặp không in dữ liệu. Nếu dòng cuối là chuỗi rỗng không có newline thì không có byte nào để biểu thị một dòng dữ liệu riêng biệt; điều đó là giới hạn định dạng, không phải lỗi do Ctrl+D.

### 5.4. `Ctrl+D` không đóng đầu ghi của một pipe tùy ý

```sh
printf 'one\ntwo\n' | cat
```

Trong ví dụ này, `cat` nhận stdin từ **pipe**; EOF đến khi producer `printf` hoàn thành, các đầu ghi pipe đóng và dữ liệu đã được đọc hết. Nhấn Ctrl+D ở cửa sổ terminal không gửi một “thông điệp EOF” qua pipe tới `cat`.

Nếu chương trình foreground **tự mở controlling terminal** hoặc có giao diện nhập riêng, đó là một quan hệ khác cần phân tích theo file descriptor thực, không thể suy từ stdin của pipeline.

## 6. Ctrl+Z trong Unix: SIGTSTP và một tiến trình bị *stopped*

Khi terminal có `ISIG` bật và ký tự `susp` thường được đặt thành `^Z`, Ctrl+Z yêu cầu gửi **SIGTSTP** tới foreground process group. Khác SIGINT với hành động mặc định kết thúc, SIGTSTP thường **dừng tạm thời** tiến trình.

Một tiến trình *stopped* không tiếp tục thực thi mã ứng dụng như đang running, nhưng **nó chưa kết thúc**. Nó có thể còn giữ bộ nhớ, file descriptor, lock, socket hoặc các tài nguyên khác. Bởi vậy:

- Ctrl+Z **không xóa job**.
- Ctrl+Z **không “chạy nền” job theo nghĩa chạy tiếp**; nó thường **tạm dừng** job foreground.
- Cần `bg` hoặc `fg` (hay SIGCONT phù hợp) để job tiếp tục.
- Một job bị dừng không phải là một job đã trả **mã thoát hoàn tất**.

### 6.1. Ví dụ tương tác có kiểm soát

Trong **terminal Bash thử nghiệm** với job control:

```bash
sleep 60
```

Khi `sleep` đang chạy foreground, nhấn **Ctrl+Z**. Bash có thể in dạng:

```text
[1]+  Stopped                 sleep 60
```

Lúc này shell đã lấy lại foreground và có thể nhận lệnh. Kiểm tra:

```bash
jobs
jobs -l
```

Nếu bạn muốn `sleep` tiếp tục chạy trong nền:

```bash
bg %1
```

Nếu muốn mang job trở lại foreground:

```bash
fg %1
```

Sau khi trở lại foreground, bạn có thể nhấn **Ctrl+C** để kết thúc tiến trình thử nghiệm. Chỉ dùng job number `%1` khi `jobs` trong **chính shell ấy** xác nhận nó là `sleep` do bạn tạo; số job khác có thể thuộc tác vụ quan trọng.

### 6.2. `bg` không giống `&`

- `sleep 60 &` **khởi chạy** một job ở background ngay từ đầu.

- `Ctrl+Z` với `sleep 60` đang foreground thường **dừng** job.

- `bg %1` yêu cầu **tiếp tục job đang dừng trong background**; job lúc này có thể đang chạy lại.

- `fg %1` đưa job về foreground và thường yêu cầu tiếp tục nếu nó đang dừng.

Ba thao tác này khác nhau về thời điểm, trạng thái running/stopped và quyền sử dụng controlling terminal.

### 6.3. SIGTSTP khác SIGSTOP

**SIGTSTP** là tín hiệu dừng kiểu job control có thể được một chương trình xử lý hoặc bỏ qua theo những điều kiện cho phép. **SIGSTOP** là tín hiệu buộc dừng không thể bắt, bỏ qua hoặc chặn theo quy tắc POSIX. Ctrl+Z thông thường liên quan **SIGTSTP**, không phải SIGSTOP.

Khi một chương trình tương tác có lý do cần lưu trạng thái giao diện trước lúc dừng, nó có thể xử lý tín hiệu phù hợp. Nhưng không phải mọi ứng dụng đều làm như vậy; đừng xem Ctrl+Z là cơ chế lưu dữ liệu.

### 6.4. Job background có thể bị dừng khi cố đọc terminal

Một job thuộc background process group cố đọc từ controlling terminal có thể nhận **SIGTTIN** và bị dừng. Vì vậy:

```bash
# Chi minh hoa, khong can chay khi chua biet lenh doc gi:
# interactive_program &
```

chưa chắc là cách chạy an toàn một chương trình đòi người dùng nhập mật khẩu, xác nhận hoặc chỉnh sửa file. Hãy cung cấp đầu vào có cấu trúc hoặc dùng một phiên foreground thích hợp.

**Kết luận nhỏ:** Ctrl+Z liên quan **trạng thái process/job trên terminal Unix**, không phải một lệnh dùng cho mọi chương trình bất đồng bộ trên mọi hệ điều hành.

## 7. Cấu hình terminal với stty

Trên Unix, `stty` cho phép quan sát hoặc thay đổi các thiết lập terminal theo cơ chế `termios`. Để **chỉ quan sát** trong terminal bài tập:

```sh
stty -a
```

Kết quả minh họa thường chứa các tên `intr`, `eof`, `susp`, `isig`, `icanon` và `echo`. Tên, thứ tự, giá trị và các tính năng được hỗ trợ có thể khác giữa Linux, BSD/macOS hoặc bản cấu hình cụ thể.

| Thuộc tính | Ý nghĩa phổ biến |
| --- | --- |
| `ISIG` | Cho phép các ký tự điều khiển tạo tín hiệu như SIGINT/SIGTSTP |
| `ICANON` | Cho phép xử lý nhập liệu theo dòng |
| `ECHO` | Quy định việc terminal echo ký tự nhập |
| `VINTR` | Ký tự interrupt, thường `^C` |
| `VEOF` | Ký tự end-of-file khi canonical, thường `^D` |
| `VSUSP` | Ký tự suspend trên hệ hỗ trợ, thường `^Z` |

Vì `ISIG` và `ICANON` là các chế độ **khác nhau**, một chương trình có thể nhận dữ liệu từng ký tự nhưng terminal vẫn tạo tín hiệu, hoặc ngược lại, tự nhận ký tự điều khiển khi chế độ phát tín hiệu đã được tắt. Không thể suy hành vi một phím chỉ từ việc giao diện đang hiển thị văn bản hay xử lý nhập liệu theo từng ký tự.

### 7.1. Không thử thay phím interrupt trên phiên đang làm việc

Một ứng dụng có thể tạm thay ký tự `intr` hoặc tắt `echo`. Ví dụ dưới đây **chỉ minh họa cú pháp, không khuyến khích chạy**:

```sh
# KHONG CHAY trong terminal dang lam viec:
# stty intr ^X
```

Thay `stty` sai có thể khiến terminal không hiện chữ hoặc không nhận phím quen thuộc. `stty sane` đôi khi giúp khôi phục các thiết lập thông dụng nhưng không bảo đảm trả về **mọi giá trị ban đầu**. Một chương trình tương tác nên lưu thiết lập cũ rồi khôi phục khi kết thúc hoặc khi nhận tín hiệu mà nó xử lý được.

### 7.2. Trước khi gọi `stty`, kiểm tra có terminal không

```sh
if [ -t 0 ]; then
    printf 'stdin is a terminal\n'
else
    printf 'stdin is not a terminal\n'
fi
```

Lệnh `[ -t 0 ]` kiểm tra **fd 0**, không có nghĩa mọi file descriptor đều gắn terminal, hoặc ứng dụng chắc chắn có controlling terminal thích hợp. Các chương trình *full-screen* có thể chuyển sang **noncanonical/raw mode**, giữ phím cho riêng ứng dụng. Nếu chương trình crash trước khi phục hồi chế độ terminal, người dùng có thể gặp màn hình nhập liệu khác thường.

## 8. SSH, terminal tích hợp và terminal multiplexer

Một lần nhấn phím có thể đi qua nhiều lớp: bàn phím máy bạn, terminal emulator, cửa sổ IDE, SSH client, pseudo-terminal ở máy xa và chương trình đang foreground. Không phải lớp nào cũng chuyển nguyên tổ hợp phím tới lớp tiếp theo.

### 8.1. SSH có cấp pseudo-terminal

Khi SSH mở phiên tương tác có **pty**, Ctrl+C/D/Z thường hành xử tương tự terminal Unix thông thường ở **máy xa**, nếu client không giữ lại phím và các chế độ terminal được thiết lập phù hợp.

```sh
# Minh hoa, khong can ket noi khi doc bai:
# ssh user@example-host
```

Nếu gõ `sleep 30` tại shell remote rồi nhấn Ctrl+C, tín hiệu thường được terminal **ở đầu remote** tạo ra cho foreground process group của phiên remote. Các PID/PGID remote **không** phải PID/PGID của SSH client local.

### 8.2. SSH không cấp pseudo-terminal

```sh
# Minh hoa mot lenh remote khong dung tty:
# ssh -T user@example-host 'some-command'
```

Ở trường hợp này, stdin/stdout thường truyền qua kênh dữ liệu thay vì controlling terminal ở phía remote. Ctrl+D của terminal local không tự trở thành **VEOF tại một terminal remote không tồn tại**: EOF mà chương trình remote nhìn thấy phụ thuộc cách SSH client đóng hoặc chuyển tiếp stdin.

Tương tự, Ctrl+C có thể được client xử lý theo cơ chế riêng thay vì bảo đảm gửi SIGINT tới một foreground process group ở remote. Tự động hóa nghiêm túc cần giao thức yêu cầu hủy, timeout hoặc supervisor thích hợp.

### 8.3. Terminal tích hợp trong IDE/web

Terminal tích hợp có thể cung cấp pty thật cho shell, nhưng giao diện có thể **chặn phím tắt trước khi terminal nhận**. Ctrl+C đôi khi dùng để sao chép một vùng văn bản được chọn; Ctrl+D hoặc Ctrl+Z cũng có thể có nghĩa riêng trong phần mềm hoặc hệ điều hành.

Khi một tổ hợp phím “không có tác dụng”, kiểm tra **focus bàn phím**, vùng chọn, chế độ copy, có pty hay chỉ có bảng log, và chương trình nào đang foreground. Không phán đoán chỉ theo hình thức một cửa sổ trông giống terminal.

### 8.4. tmux/screen không đồng nghĩa job control

Một terminal multiplexer như `tmux` hay `screen` tạo và quản lý nhiều pseudo-terminal. Nó có thể giữ một số tổ hợp phím cho lệnh riêng; các phím còn lại chuyển tới chương trình trong pane theo cấu hình.

**Detach** khỏi phiên multiplexer khác **Ctrl+Z**: detach tách giao diện người dùng khỏi phiên vẫn có thể tiếp tục chạy, còn Ctrl+Z trên terminal Unix thường yêu cầu **dừng** foreground process group.

Tương tự, Ctrl+D tại prompt shell trong một pane có thể làm shell ấy gặp EOF và thoát; điều đó **không** có nghĩa mọi pane hay server multiplexer phải chấm dứt.

## 9. Tệp, pipe và stdin: Ctrl+D không phải “đóng mọi luồng”

Một chương trình đọc từ file descriptor 0 (stdin) có thể nhận dữ liệu từ terminal, tệp hoặc pipe. **EOF do nguồn đọc quyết định**, không phải do con người nhấn Ctrl+D ở bất kỳ đâu.

### 9.1. Chuyển hướng stdin từ tệp

```sh
cat < 'input.txt'
```

- `cat` đọc stdin từ **tệp**, không phải bàn phím. Nếu tệp không tồn tại, shell có thể thất bại ngay khi thiết lập chuyển hướng.

- Ctrl+D trong terminal không tự làm `cat` thấy EOF; EOF đến khi đọc hết dữ liệu ở tệp.

- Nếu lệnh foreground vẫn thuộc process group của terminal điều khiển, Ctrl+C có thể **vẫn tạo SIGINT tới group** dù stdin của chương trình đến từ tệp.

Chính sự khác nhau giữa **nguồn dữ liệu** và **cơ chế tín hiệu terminal** giải thích vì sao Ctrl+C và Ctrl+D không thể dùng thay nhau.

### 9.2. Producer kết thúc sẽ tạo EOF ở consumer khi thích hợp

```sh
printf 'one\ntwo\n' | cat
```

Đầu đọc `cat` thấy EOF khi dữ liệu trong pipe đã được đọc hết và **không còn đầu ghi pipe còn mở**. Nếu một tiến trình khác giữ đầu ghi mở, consumer có thể tiếp tục chờ dù producer chính đã xong.

Ctrl+D ở bàn phím không tự chèn ký tự VEOF vào mọi pipe. Đây là vấn đề file descriptor và vòng đời producer, không phải phím tắt.

### 9.3. Pipeline dài và lỗi đầu đọc đóng sớm

```sh
yes demo | head -n 3
```

Lệnh này in một số dòng rồi thường kết thúc khi `head` có đủ dữ liệu. `yes` có thể gặp **SIGPIPE** khi đầu đọc đã đóng; đó không phải bằng chứng rằng người dùng đã nhấn Ctrl+C.

Trong shell POSIX, trạng thái pipeline thường phản ánh công đoạn cuối. Nếu cần biết producer thành công hay không, phải có chiến lược kiểm tra từng công đoạn phù hợp. Bash có `pipefail` và `PIPESTATUS`, nhưng không được mặc định chúng có trong mọi `/bin/sh`.

### 9.4. Job background không thể tùy ý đọc terminal

Trong Unix job control, một background process group cố đọc controlling terminal có thể nhận SIGTTIN và **bị dừng**. Người dùng nhấn Ctrl+D tại prompt shell không “cấp EOF” cho tiến trình background đang chờ.

Nếu chương trình cần đọc từ người dùng, hãy đưa nó về foreground khi thích hợp hoặc thiết kế đầu vào qua **tham số, tệp, pipe hoặc giao thức điều khiển**.

## 10. Script không tương tác, CI và service: phím tắt không phải API

Trong script chạy từ cron, CI, service manager hoặc container không cấp TTY, **không có người gõ Ctrl+C/D/Z vào controlling terminal** theo mô hình shell tương tác.

- Một script có stdin từ **/dev/null** có thể nhận EOF ngay lần đọc đầu, dù không ai nhấn Ctrl+D.
- Một script đọc từ pipe chỉ thấy EOF khi phía ghi đóng tương ứng.
- Bộ chạy CI hoặc service manager có thể gửi **SIGTERM** tới PID hoặc nhóm/tập hợp tiến trình do nó quản lý, thay vì “giả lập Ctrl+C”.
- Job control như `fg`/`bg` thường không hoạt động trong shell không tương tác như khi có terminal.
- Một tác vụ có thể bị timeout và kết thúc cưỡng bức; trap cleanup không được bảo đảm chạy trong mọi trường hợp.

### 10.1. Thiết kế script không phụ thuộc người nhập phím

```sh
#!/bin/sh

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s INPUT_FILE\n' "$0" >&2
    exit 2
fi

if [ ! -r "$1" ]; then
    printf 'Cannot read input: %s\n' "$1" >&2
    exit 3
fi

if cat < "$1"; then
    exit 0
else
    status=$?
    printf 'Read failed: %s\n' "$status" >&2
    exit "$status"
fi
```

Đây là một script mẫu đọc dữ liệu từ file được truyền bằng đối số, không yêu cầu người dùng bấm Ctrl+D. Nó kiểm tra mã lỗi khi đọc, nhưng phép kiểm tra quyền `-r` trước đó không bảo đảm thao tác sau luôn thành công (tệp có thể bị đổi hoặc xóa).

### 10.2. Để chương trình tự xử lý graceful shutdown

Với các job chạy lâu, nên quy định cơ chế hủy rõ ràng: nhận tín hiệu từ supervisor, dừng nhận việc mới, chờ/thu hồi tiến trình con phù hợp, dọn tệp tạm và trả **mã thoát phản ánh kết quả**. Không mô tả “bấm Ctrl+C” là bước bắt buộc trong runbook của một service không có terminal.

## 11. Trên Windows `cmd.exe`: Ctrl+Z không phải SIGTSTP

Windows có hệ thống **Console API**, sự kiện điều khiển console và cách quản lý tiến trình khác mô hình POSIX process group/session. Một cửa sổ Windows Terminal có thể chạy `cmd.exe`, PowerShell, WSL hoặc SSH; **hệ điều hành máy hiển thị không đủ để biết hành vi của phím**. Phải biết shell và runtime **bên trong tab**.

### 11.1. Ctrl+C trong Windows console

Trong các chương trình console Windows thông thường, Ctrl+C có thể tạo **console control event** như `CTRL_C_EVENT` để ứng dụng hoặc console handler xử lý. Điều đó **không đồng nhất** với Unix SIGINT do termios phát sinh ở controlling terminal.

Một số chương trình Windows kết thúc; một số bắt sự kiện và yêu cầu xác nhận hoặc tiếp tục. Trong `cmd.exe`, đôi khi bạn có thể thấy lời nhắc kiểu “Terminate batch job (Y/N)?” khi ngắt một batch file, tùy môi trường và cách chạy.

Mã thoát mà caller nhận được **không nên được suy ra từ quy ước Bash 130**. Trên Windows có những mã NTSTATUS và mã thoát chương trình riêng; hãy kiểm tra hợp đồng công cụ và quan sát thực tế.

### 11.2. Ctrl+Z có lịch sử là ký tự kết thúc nhập

Trong Windows console và các công cụ tương thích theo truyền thống, Ctrl+Z có thể được coi là dấu **end-of-input** (ký tự `SUB`, mã `0x1A`) trong một số ngữ cảnh đọc văn bản. Ví dụ khi dùng lệnh `copy con` để nhập nội dung:

```bat
rem Chi minh hoa, KHONG chay neu khong muon tao file:
rem copy con demo.txt
rem Nhap van ban...
rem Ctrl+Z, sau do Enter (theo cach cong cu xu ly).
```

Đây **không** phải cơ chế SIGTSTP của Unix, không tạo job stopped để dùng `fg`/`bg` trong `cmd.exe`. Cũng không đúng rằng mọi ứng dụng Windows nhận Ctrl+Z đều coi đó là EOF; chương trình có thể dùng phím cho Undo hoặc xử lý tùy ý.

### 11.3. Ctrl+D trong `cmd.exe`

Ctrl+D không có hợp đồng POSIX `VEOF` chung cho `cmd.exe`. Trong một số chương trình, nó có thể không có tác dụng, bị hiểu như ký tự điều khiển hoặc được lớp giao diện xử lý thành một lệnh khác. Muốn kết thúc phiên `cmd.exe`, lệnh tường minh thường là:

```bat
rem Chi go trong phien cmd ma ban muon dong:
rem exit
```

Nếu bạn đang đọc dữ liệu từ file hay pipe trong một chương trình Windows, EOF thường phát sinh theo **API đọc luồng, việc đóng handle và chế độ xử lý văn bản của ứng dụng**, không có một quy tắc bàn phím duy nhất cho mọi chương trình.

### 11.4. Windows Terminal không phải Windows shell

Windows Terminal là **ứng dụng terminal** có thể mở nhiều profile; một tab `pwsh`, một tab `cmd` và một tab `wsl` có thể có nghĩa khác nhau cho cùng phím. WSL chạy tiến trình Linux có cơ chế TTY/POSIX bên trong môi trường Linux; `cmd.exe` chạy Windows Console API; PowerShell tùy hệ điều hành, phiên bản và phần mềm chỉnh sửa dòng lệnh.

Đừng kết luận “Windows Terminal hỗ trợ Ctrl+Z kiểu Unix” chỉ vì bạn đang ở cửa sổ Windows Terminal: điều quyết định thường là **chương trình và thiết bị terminal ở bên trong**.

## 12. PowerShell: phím tắt còn phụ thuộc PSReadLine và host

PowerShell hỗ trợ cả Windows và Unix. Khi tương tác tại prompt, nhiều phiên dùng **PSReadLine** để chỉnh sửa dòng lệnh. Nó có các *key bindings* với chế độ chỉnh sửa (*EditMode*) khác nhau, nên ý nghĩa Ctrl+C/D/Z **không phải quy tắc cố định cho mọi bản PowerShell**.

### 12.1. Ctrl+C thường hủy thao tác hiện tại

Trong một phiên PowerShell tương tác, Ctrl+C thường dùng để hủy dòng lệnh đang soạn hoặc yêu cầu dừng pipeline/command foreground. Trên Windows, cơ chế bên dưới có thể liên quan console control events; trên Unix, nó có thể liên quan tín hiệu terminal và host PowerShell.

Một lệnh native được gọi từ PowerShell không tự biến thành cmdlet: nó có mã thoát native và có thể xử lý Ctrl+C theo quy tắc ứng dụng. Đừng suy rằng sau Ctrl+C, `$LASTEXITCODE` luôn mang một số cố định giống Bash.

### 12.2. Ctrl+D và Ctrl+Z tại prompt có thể là lệnh của editor

Tùy hệ điều hành, PSReadLine EditMode và cấu hình key bindings:

- Ctrl+D có thể thực hiện tác vụ **xóa ký tự dưới con trỏ** hoặc **thoát khi dòng đang trống** trong một số kiểu chỉnh sửa.
- Ctrl+Z có thể được gán cho **Undo** trong editor, thay vì dừng tiến trình theo SIGTSTP.
- Một terminal emulator hay phần mềm remote có thể chặn phím trước khi PowerShell nhận được.

Những hành vi này không phải “PowerShell tạo một signal EOF” hay “PowerShell có job-control Ctrl+Z giống Bash”. Chúng là **lựa chọn ánh xạ phím ở giao diện nhập liệu**.

### 12.3. Cách xem binding thay vì đoán

Khi module PSReadLine có sẵn trong phiên hiện tại:

```powershell
Get-PSReadLineOption |
    Select-Object EditMode

Get-PSReadLineKeyHandler
```

Từ kết quả, tìm những tổ hợp phím và chức năng đang được gán trong phiên. Lệnh có thể báo không tồn tại nếu PSReadLine chưa được cài, chưa nạp hoặc host không sử dụng; khi đó dùng tài liệu của **host** và trình chỉnh sửa dòng lệnh thực tế.

Có thể chỉnh binding qua `Set-PSReadLineKeyHandler` trong các phiên bản hỗ trợ, nhưng không nên thay keymap của phiên làm việc chính chỉ để thử nghiệm. Với ứng dụng cần trải nghiệm đồng nhất, cần cung cấp hướng dẫn theo **phiên bản PowerShell, host, hệ điều hành và cấu hình EditMode**.

### 12.4. PowerShell jobs không phải Unix process groups

PowerShell có `Start-Job`, `Get-Job`, `Stop-Job`, `Wait-Job` và `Receive-Job` để quản lý **PowerShell jobs**. Job ID của PowerShell không đồng nghĩa PGID Unix. Ví dụ:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 2
    'Job finished'
}

Wait-Job -Job $job | Out-Null
Receive-Job -Job $job
Remove-Job -Job $job
```

Đây là cách quản lý job bằng **API PowerShell**, không cần người dùng bấm Ctrl+Z. Nó không bảo đảm dừng mọi tiến trình native cháu mà một job có thể tạo, hoặc bảo đảm mọi bước thành công chỉ vì `Wait-Job` đã trả về.

Khi có yêu cầu hủy một tác vụ dài hạn, thiết kế các đường đi rõ ràng qua cmdlet, job object, process handle và cơ chế cleanup, không dựa vào phím tắt editor.

## 13. Bảng quyết định nhanh theo môi trường

Một câu hỏi như “Ctrl+Z sao không dừng?” chỉ có đáp án đúng khi biết **ứng dụng nhận phím** và **nguồn stdin**. Bảng sau đặt những môi trường thường gặp cạnh nhau:

| Môi trường | Ctrl+C | Ctrl+D | Ctrl+Z |
| --- | --- | --- | --- |
| Bash tương tác trên Unix, TTY canonical | Thường tạo SIGINT hoặc hủy dòng tại prompt | Thường là VEOF/EOF; shell có thể thoát ở prompt trống | Thường tạo SIGTSTP cho foreground job |
| Chương trình đọc stdin từ tệp/pipe | Có thể vẫn tác động qua controlling terminal nếu foreground | Không quyết định EOF của tệp/pipe | Có thể dừng foreground group nếu terminal tạo tín hiệu |
| Chương trình full-screen/raw mode | Do ứng dụng và `ISIG` quyết định | Do chế độ nhập/ứng dụng quyết định | Do ứng dụng và `ISIG` quyết định |
| Shell không tương tác/CI không TTY | Không có phím terminal điều khiển trực tiếp; manager dùng tín hiệu/API | EOF đến từ stream đóng hoặc dữ liệu hết | Không có job control bàn phím như shell tương tác |
| SSH tương tác có pty | Thường tác động tới foreground ở đầu remote | Thường điều khiển input phía remote | Thường dừng job ở remote nếu có job control |
| SSH chạy lệnh không pty | Phụ thuộc client và cơ chế dừng remote | Theo kênh stdin/việc đóng stream | Không mặc nhiên có foreground TTY group remote |
| Windows `cmd.exe` | Console control event theo môi trường | Không có quy tắc POSIX VEOF chung | Có thể là ký tự kết thúc nhập văn bản trong một số công cụ |
| PowerShell với PSReadLine | Thường hủy dòng/pipeline theo host | Key binding tùy EditMode, có thể delete/exit | Key binding tùy editor, có thể là Undo |
| App trong tmux/screen | Đi qua multiplexer hoặc bị giữ lại | Phụ thuộc pane, shell và phím tắt multiplexer | Phụ thuộc pane và cơ chế terminal bên trong |

Bảng chỉ mô tả **điển hình**, không phải cam kết tuyệt đối. Điều kiện quan trọng nhất là chương trình đang đọc từ đâu, terminal có pty/controlling terminal không, ứng dụng có điều chỉnh termios hay keymap không.

### 13.1. Năm câu hỏi chẩn đoán trước khi nhấn lại

1. **Chương trình nào đang có focus?** Shell prompt, editor, menu, IDE, SSH client hay ứng dụng khác?
2. **Có terminal thật không?** Terminal Unix/pty, Console API Windows, bảng log hay stdin từ tệp/pipe?
3. **Bạn muốn điều gì?** Ngắt công việc, báo hết dữ liệu, dừng tạm thời hay thoát hoàn toàn?
4. **Đối tượng nào đang foreground?** Một shell, một job, một pipeline hay một UI riêng?
5. **Có dữ liệu chưa lưu hoặc tác vụ đang sửa tài nguyên không?** Nếu có, chọn đường thoát/cleanup của ứng dụng trước khi thử ngắt.

## 14. Phân biệt “dừng”, “kết thúc” và “hết dữ liệu” trong script

Một script phải nhìn sự kiện bằng giao diện mà nó thực sự nhận, không dựa vào danh sách phím người dùng có thể bấm.

```mermaid
flowchart TD
    A["Chương trình đang chạy"] --> B{"Sự kiện được quan sát"}
    B -->|"SIGINT/SIGTERM"| C["Xử lý hủy, cleanup, mã thoát"]
    B -->|"read nhận EOF"| D["Kết thúc luồng nhập / xử lý dữ liệu cuối"]
    B -->|"SIGTSTP"| E["Trạng thái stopped; chờ SIGCONT"]
    B -->|"Lỗi I/O"| F["Kiểm tra mã lỗi / log"]
    C --> G["Caller đánh giá trạng thái"]
    D --> G
    E --> H["Job chưa hoàn tất"]
    F --> G
```

Một vòng lặp đọc stdin có thể kết thúc **thành công khi EOF**, trong khi một tác vụ bắt buộc có thể thất bại khi **mất dữ liệu đầu vào quá sớm**. Hai ứng dụng có thể dùng cùng Ctrl+D tại terminal nhưng trả mã khác nhau vì hợp đồng nghiệp vụ khác nhau.

### 14.1. Mẫu script POSIX nhận dữ liệu đến EOF

```sh
#!/bin/sh

printf 'Nhap cac dong; EOF ket thuc du lieu\n' >&2

line_count=0
while IFS= read -r line || [ -n "$line" ]; do
    line_count=$((line_count + 1))
    printf 'LINE %s: <%s>\n' "$line_count" "$line"
done

printf 'Received %s lines\n' "$line_count" >&2
exit 0
```

Nếu chạy script với stdin từ **terminal canonical**, Ctrl+D ở dòng trống có thể làm vòng lặp kết thúc. Nếu chạy với stdin từ tệp, vòng lặp kết thúc khi **tệp hết dữ liệu**. Nếu chạy qua pipe, EOF theo việc đóng phía ghi. Code không cần biết người dùng đã bấm phím nào.

Mẫu này là bài tập xử lý văn bản. Nếu phải phân biệt **EOF bình thường** với **lỗi đọc I/O**, cần bổ sung cơ chế kiểm tra lỗi thích hợp; một vòng `read` kết thúc không tự chứng minh mọi byte của luồng đã được đọc thành công theo hợp đồng dữ liệu.

### 14.2. Ctrl+C cần một đường xử lý hủy riêng

Trong một script chạy dài, có thể đăng ký handler ở shell để log, giải phóng tài nguyên và trả mã phù hợp khi nhận một số tín hiệu:

```sh
#!/bin/sh

on_exit() {
    code=$1
    trap - 0
    printf 'Cleanup, status=%s\n' "$code" >&2
    exit "$code"
}

trap 'on_exit "$?"' 0
trap 'exit 130' INT
trap 'exit 143' TERM

printf 'Demo completed\n'
```

Đây là đoạn **minh họa cơ chế cleanup**, không tự khởi chạy công việc dài hạn. Các mã **130/143** là quy ước thường gặp trong môi trường Unix/Linux cho SIGINT/SIGTERM; không phải mọi hệ thống đều dùng cùng quy tắc hoặc diễn giải chúng thành “tiến trình đã thật sự bị tín hiệu kết thúc”.

Không kỳ vọng handler shell chạy khi SIGKILL, mất điện hoặc crash làm tiến trình không thể xử lý tiếp. Với chương trình con, script còn phải quản lý PID, việc dừng con và `wait` theo thiết kế.

### 14.3. Ctrl+Z không phải lời gọi cleanup

Khi job bị SIGTSTP và vào trạng thái *stopped*, nó có thể **không chạy handler cleanup ở thời điểm ấy**; các tài nguyên vẫn có thể được giữ. Trong chương trình dùng lock, việc nhấn Ctrl+Z có thể khiến người dùng khác phải chờ lâu hơn.

Nếu muốn tác vụ tiếp tục, dùng `fg`/`bg` trong shell tương tác hỗ trợ hoặc cơ chế SIGCONT có quản lý; nếu muốn tác vụ kết thúc, sử dụng đường dừng của ứng dụng thay vì để job stopped mãi.

## 15. Phòng thực hành an toàn: chỉ dùng tiến trình của chính bạn

Các bước dưới đây dành cho **terminal Bash tương tác trên Unix có pty và job control**. Không cần root, không gửi tín hiệu cho tiến trình của người khác, không thay đổi cấu hình terminal và không sửa dữ liệu quan trọng.

### Bước A — Phân biệt Ctrl+C với Ctrl+D bằng `cat`

Trong terminal thử nghiệm:

```bash
cat
```

Nhập một dòng `hello` rồi Enter để thấy nội dung được echo lại. Nếu nhấn Ctrl+D tại **dòng đang trống**, `cat` thường kết thúc bình thường. Thử lại `cat` rồi nhấn **Ctrl+C**: chương trình thường bị ngắt vì SIGINT.

Để xem trạng thái ngay sau lệnh:

```bash
status=$?
printf 'Last status=%s\n' "$status"
```

Kết quả điển hình là **0 cho EOF bình thường** và **130 sau SIGINT** trong Bash. Con số SIGINT chỉ là quy ước thường thấy; điều quan trọng là **đường kết thúc khác nhau**, không phải mọi chương trình đều trả cùng mã.

### Bước B — Kiểm tra Ctrl+D khi dòng còn dữ liệu

Chạy lại `cat`, gõ `abc` nhưng **chưa Enter**, sau đó nhấn Ctrl+D. Với terminal canonical điển hình, `cat` có thể nhận và in nội dung đã gõ; nó **không nhất thiết kết thúc ngay**. Thử thêm một lần Ctrl+D khi dòng đã trống để kết thúc.

Quan sát này minh họa `VEOF` là **điều khiển một lần đọc**, không phải lệnh “kill ứng dụng”. Nếu kết quả khác, kiểm tra cấu hình `stty -a` và chế độ của ứng dụng.

### Bước C — Dừng, chạy nền và đưa trở lại foreground

Trong terminal Bash thử nghiệm:

```bash
sleep 60
```

Nhấn **Ctrl+Z**. Sau khi thấy prompt, quan sát:

```bash
jobs
jobs -l
```

Nếu shell xác nhận job `sleep` là `%1`:

```bash
bg %1
jobs
fg %1
```

Khi `sleep` trở lại foreground, dùng **Ctrl+C** để kết thúc **đúng job thực hành**. Nếu `sleep` đã tự hết thời gian, `fg`/`bg` có thể báo job không tồn tại.

Không sao chép số `%1` rồi thực hiện trên terminal đang chạy tác vụ quan trọng: **job number chỉ có ý nghĩa trong job table của shell hiện tại**.

### Bước D — Kiểm tra stdin có là terminal

```bash
if [ -t 0 ]; then
    printf 'TTY stdin\n'
else
    printf 'Non-TTY stdin\n'
fi
```

Với shell tương tác không chuyển hướng, kết quả thường là `TTY stdin`. Sau đó thử:

```bash
printf 'sample\n' |
if [ -t 0 ]; then
    printf 'TTY stdin\n'
else
    printf 'Non-TTY stdin\n'
fi
```

Ở phần bên phải pipeline, stdin là pipe nên thường hiện `Non-TTY stdin`. Điều này không nhất thiết có nghĩa tiến trình không còn bất kỳ quan hệ nào với controlling terminal; đó chỉ là đặc tính của **file descriptor 0**.

### Bước E — Quan sát foreground group trên Linux

Nếu hệ Linux có `ps` kiểu procps hỗ trợ các tên cột bên dưới:

```bash
ps -o pid,ppid,pgid,sid,tty,tpgid,stat,comm -p "$$"
```

**PGID** là nhóm của tiến trình; **TPGID** là nhóm foreground của controlling terminal nếu có. Khi shell đang ở prompt, hai giá trị có thể giống nhau. Trên macOS/BSD, tùy chọn và tên cột của `ps` có thể khác; hãy xem tài liệu của bản `ps` trên máy đích.

Đừng dùng PID/PGID quan sát được để gửi tín hiệu hàng loạt. Chỉ cần **đọc bảng** là đủ để hiểu quan hệ giữa shell, nhóm và terminal.

## 16. Bảng chẩn đoán khi phím “không hoạt động”

| Biểu hiện | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Ctrl+C không dừng ứng dụng | Ứng dụng tự bắt/bỏ qua tín hiệu, phím bị chặn hoặc không ở foreground | Xem focus, chế độ terminal và cơ chế hủy của ứng dụng |
| Ctrl+C đóng một tác vụ nhưng để lại file tạm | Chương trình đã sửa tài nguyên trước khi ngắt, cleanup thiếu | Kiểm tra log, mã thoát, tệp tạm và hợp đồng phục hồi |
| Ctrl+D không thoát `cat` ngay | Dòng hiện có dữ liệu; VEOF khiến lần đọc nhận dữ liệu | Thử từ dòng trống trong terminal canonical |
| Ctrl+D không có tác dụng với lệnh đọc file | stdin là tệp hoặc pipe, không phải terminal | Kiểm tra chuyển hướng và `[ -t 0 ]` |
| Ctrl+D tại prompt Bash không thoát | Tùy chọn `ignoreeof` hoặc line editor có binding khác | Quan sát cấu hình; dùng `exit` khi cần |
| Ctrl+Z không đưa job xuống nền chạy tiếp | SIGTSTP thường **dừng** job, không tự chạy tiếp | Kiểm tra `jobs`; dùng `bg` nếu muốn tiếp tục |
| Ctrl+Z không dừng ở Windows `cmd.exe` | Không có Unix SIGTSTP/job control theo cách Bash | Dùng cơ chế quản lý tiến trình Windows thích hợp |
| Ctrl+Z thực hiện Undo tại PowerShell prompt | Key binding của PSReadLine/host | Xem `Get-PSReadLineKeyHandler` và EditMode |
| `jobs` không thấy tiến trình | Job thuộc shell khác, đã xong hoặc không do shell này quản lý | Xem đúng shell; phân biệt shell job với PID |
| Lệnh chạy nền bị `Stopped` | Job có thể cố đọc controlling terminal, nhận SIGTTIN | Thiết kế stdin phù hợp hoặc đưa về foreground |
| SSH remote không phản ứng như local | Không cấp pty, client giữ phím hoặc khác foreground | Kiểm tra chế độ SSH và đầu nhận phím |
| CI không xử lý Ctrl+C | Không có bàn phím/controlling terminal kiểu tương tác | Dùng API cancel, timeout và cơ chế signal của runner |
| Terminal không echo ký tự sau khi ứng dụng lỗi | Ứng dụng chưa phục hồi termios | Thử khôi phục an toàn trong phiên riêng; kiểm tra `stty` |
| Ctrl+C cho mã thoát không phải 130 | Ứng dụng bắt tín hiệu hoặc runtime có hợp đồng riêng | Xác định mã từ tiến trình gọi và tài liệu ứng dụng |

### 16.1. Trình tự điều tra gọn

1. Xác nhận **môi trường**: Unix TTY, SSH pty, Windows Console, PowerShell host hay CI.
2. Xác nhận **đối tượng nhận phím** và **focus**.
3. Xác định phím đang làm việc với **stdin**, **tín hiệu** hay **key binding của ứng dụng**.
4. Nếu là terminal Unix, quan sát `stty -a` và trạng thái foreground/job khi phù hợp.
5. Nếu là PowerShell, xem PSReadLine bindings trong đúng phiên.
6. Kiểm tra **mã thoát, stderr và trạng thái tài nguyên** trước khi kết luận tác vụ hoàn thành hoặc bị hủy.

## 17. Bài tập tự kiểm tra có đáp án

### Bài tập A — Tín hiệu hay EOF?

**Câu hỏi:** trong một terminal Unix canonical điển hình, Ctrl+C và Ctrl+D có cùng cơ chế tác động tới chương trình `cat` không?

**Đáp án:** không. Ctrl+C thường tạo **SIGINT** cho foreground process group khi `ISIG` bật; Ctrl+D thường kích hoạt **VEOF** trong quá trình xử lý đầu vào canonical. `cat` có thể kết thúc bởi tín hiệu ở trường hợp thứ nhất, và kết thúc bình thường vì hết stdin ở trường hợp thứ hai.

### Bài tập B — Vì sao Ctrl+D lần đầu chưa thoát?

Trong terminal Unix canonical, người dùng chạy `cat`, gõ `hello` nhưng không Enter, rồi nhấn Ctrl+D một lần. `cat` vẫn chưa thoát.

**Đáp án:** VEOF có thể làm terminal giao dữ liệu `hello` đang chờ cho lần đọc hiện tại, **chưa phải trả EOF ngay**. Nhấn Ctrl+D khi dòng nhập trống mới thường khiến lần đọc trả 0 byte. Đây là lý do Ctrl+D không phải “kill app”.

### Bài tập C — Ctrl+D trong pipeline

```sh
printf 'x\ny\n' | cat
```

**Câu hỏi:** việc `cat` thấy EOF có phải do người dùng bấm Ctrl+D không?

**Đáp án:** không. `cat` đọc stdin từ **pipe**, nên EOF phát sinh sau khi dữ liệu đã được đọc hết và các đầu ghi pipe đóng. Ctrl+D ở terminal không chèn EOF vào pipe ấy.

### Bài tập D — Ctrl+C khi stdin đã chuyển hướng

Một lệnh đang đọc file bằng `< input.txt`, nhưng nó vẫn thuộc foreground process group của terminal Unix. Nếu người dùng nhấn Ctrl+C, có thể xảy ra điều gì?

**Đáp án:** terminal vẫn có thể gửi **SIGINT tới foreground process group** theo chế độ `ISIG`. Ctrl+C không cần stdin của lệnh phải gắn terminal, vì cơ chế phát tín hiệu và nguồn stdin là hai quan hệ độc lập.

### Bài tập E — Ctrl+Z có làm việc tiếp không?

Một người chạy `sleep 60` foreground, nhấn Ctrl+Z và thấy `Stopped`, rồi cho rằng job đã chuyển sang background và đang tiếp tục đếm thời gian theo cách bình thường.

**Đáp án:** không chính xác. Job đã bị **dừng** theo SIGTSTP; muốn nó chạy tiếp ở nền dùng `bg` trong shell hỗ trợ. Muốn đưa lại foreground dùng `fg`. Khi stopped, tiến trình chưa hoàn tất và có thể còn giữ tài nguyên.

### Bài tập F — Ctrl+Z và SIGSTOP

**Câu hỏi:** terminal Unix thông thường gửi SIGSTOP khi người dùng bấm Ctrl+Z đúng không?

**Đáp án:** thường **không**. Ký tự `susp` tạo **SIGTSTP** khi `ISIG` bật. SIGTSTP có thể được ứng dụng xử lý trong điều kiện phù hợp; SIGSTOP không thể được bắt, chặn hoặc bỏ qua theo POSIX.

### Bài tập G — Ctrl+C với pipeline gồm nhiều PID

Một foreground pipeline có ba PID riêng nhưng cùng PGID. Terminal đang đặt TPGID bằng PGID ấy. Ctrl+C có thể tác động tới mấy tiến trình?

**Đáp án:** terminal thường gửi SIGINT tới **foreground process group**, nên có thể tác động tới nhiều thành viên cùng lúc, không chỉ PID của công đoạn cuối. Việc từng chương trình có kết thúc hay không còn phụ thuộc handler và trạng thái của nó.

### Bài tập H — `stty -a` cho biết gì?

Bạn thấy `intr = ^C`, `eof = ^D`, `susp = ^Z` trong output `stty -a`. Điều đó có bảo đảm mọi ứng dụng trong terminal sẽ dùng ba phím ấy theo cùng cách không?

**Đáp án:** không. Các giá trị mô tả **thiết lập terminal hiện tại**, trong khi ứng dụng có thể đổi `ISIG`/`ICANON`, tự nhận phím hoặc dùng keymap riêng. Terminal emulator cũng có thể chặn phím.

### Bài tập I — SSH không pty

Một chương trình chạy qua `ssh -T` không có pseudo-terminal remote. Người dùng bấm Ctrl+D tại terminal local và mong kernel remote phát một sự kiện VEOF lên foreground group.

**Đáp án:** mong đợi đó sai. Không có controlling terminal remote theo mô hình đang giả định, nên EOF của chương trình remote phụ thuộc **đường truyền stdin/việc đóng kênh**, không phải một tín hiệu VEOF đi qua hệ thống Unix giữa hai máy.

### Bài tập J — Ctrl+Z trên Windows `cmd.exe`

Một người quen Bash bấm Ctrl+Z trong `cmd.exe` để dừng một lệnh, định sau đó dùng `fg %1`.

**Đáp án:** không thể áp dụng như vậy. `cmd.exe` không có cơ chế job control Bash/Unix đó. Ctrl+Z trong một số chương trình console Windows có thể liên quan **kết thúc nhập văn bản**, chứ không phải SIGTSTP. Cần cơ chế quản lý tác vụ Windows phù hợp.

### Bài tập K — PowerShell và Undo

Ở một PowerShell prompt, Ctrl+Z lại hoàn tác nội dung dòng lệnh thay vì dừng tác vụ. Điều đó có nhất thiết là lỗi không?

**Đáp án:** không. Đó có thể là **key binding** của PSReadLine hoặc host. Quan sát `Get-PSReadLineKeyHandler` và EditMode trong phiên, thay vì suy ra hành vi từ Bash.

### Bài tập L — Bash có thể thoát với Ctrl+D tại prompt không?

**Câu hỏi:** khi dòng prompt trống, Ctrl+D có thể khiến Bash thoát không? Có chắc luôn thoát ngay không?

**Đáp án:** có thể khiến Bash thấy EOF và thoát; nhưng không chắc luôn thoát vì có thiết lập `ignoreeof`, key bindings và môi trường khác nhau. Lệnh `exit` diễn đạt rõ ý định hơn khi cần kết thúc một shell có chủ đích.

### Bài tập M — Dòng cuối không có newline

Một tệp có nội dung `last-record` nhưng không có newline kết thúc. Vòng `while IFS= read -r line; do ...; done` có thể bỏ qua dòng đó?

**Đáp án:** có. `read` có thể gán dữ liệu vào `line` nhưng trả trạng thái EOF do thiếu newline. Một mẫu phù hợp cho văn bản dòng là:

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf '<%s>\n' "$line"
done < 'input.txt'
```

Điều này liên quan **định dạng dữ liệu**, không phải việc bấm Ctrl+D trên terminal.

### Bài tập N — Tại sao không bảo đảm cleanup bằng Ctrl+C?

Một script đã ghi một nửa báo cáo rồi nhận SIGINT. Người dùng cho rằng tệp báo cáo chắc chắn biến mất sau Ctrl+C.

**Đáp án:** không có bảo đảm đó. SIGINT thường là yêu cầu ngắt; chương trình có thể cài hoặc không cài handler, tiến trình có thể kết thúc giữa thao tác ghi. Script cần **staging, kiểm tra mã thoát, cleanup có giới hạn và cơ chế phục hồi** nếu tính nhất quán dữ liệu là bắt buộc.

### Bài tập O — Terminal multiplexer detach có phải Ctrl+Z?

Người dùng detach khỏi một pane `tmux` đang chạy một chương trình dài và nghĩ chương trình đã bị SIGTSTP.

**Đáp án:** không thể suy như vậy. Detach khỏi multiplexer là **tách giao diện**, trong khi Ctrl+Z trong Unix job control thường gửi SIGTSTP tới nhóm foreground. Chương trình trong pane có thể vẫn chạy; cần quan sát trạng thái thật.

## 18. Checklist trước khi dùng Ctrl+C, Ctrl+D, Ctrl+Z

- **Mục đích:** muốn ngắt công việc, kết thúc dữ liệu, tạm dừng job hay thoát chương trình?
- **Hệ thống:** đang ở Unix TTY, Windows Console, WSL, SSH hay PowerShell host?
- **Ứng dụng:** shell prompt, `cat`/`read`, chương trình full-screen, editor hay một process foreground riêng?
- **Focus:** phím có bị IDE, trình duyệt, multiplexer hoặc giao diện copy giữ lại không?
- **Ctrl+C:** có phải một tín hiệu tới foreground group, một console control event hay lệnh hủy nội bộ của ứng dụng?
- **Ctrl+D:** stdin thật sự đến từ terminal canonical, tệp, pipe hay socket? Dòng có đang trống không?
- **Ctrl+Z:** trong Unix đây thường là SIGTSTP; job đã bị dừng hay đang tiếp tục? Windows/PowerShell có binding gì?
- **`jobs/fg/bg`:** chỉ dùng trên shell có job control và với job do chính shell quản lý.
- **`stty`:** chỉ quan sát cấu hình trước; không tự ý sửa termios trên terminal quan trọng.
- **Tài nguyên:** dữ liệu đã lưu chưa, có tiến trình con/lock/tệp tạm còn tồn tại không?
- **Trạng thái:** đã kiểm tra mã thoát, stdout/stderr và tình trạng công việc sau thao tác chưa?
- **Tự động hóa:** có cơ chế signal/cancel/timeout và xử lý EOF rõ ràng thay vì phụ thuộc keypress không?

**Kết luận:** trên terminal Unix có cấu hình thông dụng, **Ctrl+C thường tạo SIGINT**, **Ctrl+D điều khiển EOF khi đọc input canonical**, còn **Ctrl+Z thường tạo SIGTSTP để dừng foreground job**. Ba tác động ấy không tương đương nhau về tín hiệu, dữ liệu, mã thoát hoặc vòng đời tiến trình. Khi chuyển sang Bash không tương tác, SSH không pty, PowerShell, `cmd.exe`, terminal tích hợp hay ứng dụng full-screen, **môi trường và chương trình nhận phím mới quyết định hành vi thực tế**. Hiểu rõ các lớp này giúp tránh dừng nhầm tiến trình, đọc nhầm dữ liệu và thiết kế script hoặc quy trình thao tác terminal an toàn, dễ kiểm chứng.
