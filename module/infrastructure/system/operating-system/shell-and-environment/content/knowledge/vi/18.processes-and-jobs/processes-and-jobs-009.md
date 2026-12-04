# Tác vụ nền và hành vi khi shell kết thúc

Bạn chạy một phép tính dài bằng `command &` trong terminal, nhận lại dấu nhắc rồi đóng cửa sổ. Liệu chương trình vẫn tiếp tục? Có thể **có**, cũng có thể **không**: điều đó phụ thuộc vào cách shell kết thúc, tín hiệu `SIGHUP`, quan hệ giữa tiến trình và terminal, các file descriptor đang mở, chính sách phiên đăng nhập và môi trường thực thi. **Dấu `&` chỉ yêu cầu chạy bất đồng bộ; nó không phải cam kết công việc sẽ sống sau khi shell kết thúc.**

Bài thuộc chương **Tiến trình và tác vụ** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Trọng tâm là phân biệt *background job*, *child process*, *job control*, *session* và *terminal*; hiểu Bash `&`, `$!`, `wait`, `jobs`, `disown`, `nohup`, `SIGHUP`, `huponexit`, `setsid`; quản lý stdin/stdout/stderr và trạng thái kết thúc; đối chiếu PowerShell và CMD. Mục tiêu thực hành là viết script chạy nền **có chủ sở hữu, quan sát được, có cleanup và không giả định sai về vòng đời**.

## 1. Ba câu hỏi phải tách riêng

Khi nói “job nền có sống sau khi shell thoát không?”, thực ra có **ba câu hỏi độc lập**:

1. **Shell có đang đợi job không?** Đây là chuyện đồng bộ/bất đồng bộ (`command` so với `command &`).
2. **Process có nhận tín hiệu hoặc bị hệ thống chấm dứt khi phiên kết thúc không?** Đây là chuyện job control, session, terminal, `SIGHUP`, logind/runner/container và chính sách quản lý tiến trình.
3. **Nếu process vẫn sống, nó còn làm việc đúng được không?** Đây là chuyện stdin, stdout, stderr, đường dẫn, biến môi trường, credential, tài nguyên và cách thu kết quả.

| Việc bạn làm | Điều có thể suy ra | Điều **không** được suy ra |
| --- | --- | --- |
| `sleep 5 &` | Shell khởi chạy một lệnh bất đồng bộ. | `sleep` chắc chắn sống sau logout hoặc đã thành công. |
| `wait "$pid"` | Shell gọi đợi một child/job phù hợp và nhận status khi thông tin còn có hiệu lực. | Job được tự khởi động lại nếu lỗi. |
| `nohup command &` | Chương trình được khởi chạy với hành vi bỏ qua `SIGHUP` theo cơ chế `nohup`. | Chống được `SIGTERM`, `SIGKILL`, giới hạn phiên hoặc lỗi I/O. |
| `disown -h %1` | Bash không chủ động gửi `SIGHUP` đến job được đánh dấu theo cơ chế tương ứng. | Process không thể nhận HUP từ nguồn khác. |
| Đóng cửa sổ terminal | Phiên điều khiển/đầu I/O có thể bị mất. | Chắc chắn mọi child đều bị giết hoặc chắc chắn mọi child đều sống. |
| Job không còn trong `jobs` | Shell hiện tại không còn liệt kê job đó. | Process không còn tồn tại trên hệ điều hành. |

**Tư duy đúng:** quản lý vòng đời phải bao gồm **khởi chạy, quyền sở hữu, quan sát, trạng thái hoàn thành, xử lý tín hiệu, dọn tài nguyên và chính sách tồn tại sau phiên**.

## 2. Foreground, background, process, job và shell

Trong Bash trên Unix-like:

- **Foreground job:** công việc đang được terminal dành quyền tương tác ở foreground. Shell tương tác thường chờ công việc ấy dừng hoặc kết thúc trước khi hiện prompt.
- **Background job:** công việc chạy bất đồng bộ, thường được khởi chạy bằng `&`; shell có thể tiếp tục nhận lệnh.
- **Process:** tiến trình hệ điều hành có PID, environment, bảng descriptor và trạng thái riêng.
- **Job:** đơn vị do shell theo dõi, có thể bao gồm **một hoặc nhiều process** của một pipeline.
- **Parent/child:** quan hệ tạo tiến trình; không đồng nghĩa với sự quản lý bền vững về nghiệp vụ.
- **Session và process group:** cơ chế Unix để liên kết tiến trình, job control và controlling terminal.

```mermaid
flowchart TD
    T["Terminal"] --> S["Bash tương tác"]
    S -->|"foreground"| F["Nhóm process foreground"]
    S -->|"command &"| B["Job nền: một hoặc nhiều process"]
    S -->|"exit / nhận SIGHUP"| E{"Shell kết thúc"}
    E -->|"có thể gửi SIGHUP"| B
    T -->|"ngắt kết nối / đóng"| H["Hangup, I/O lỗi hoặc chính sách phiên"]
    H --> B
    B -->|"có thể tiếp tục hoặc chấm dứt"| R["Trạng thái phụ thuộc môi trường"]
```

Sơ đồ minh họa **các quan hệ có thể xảy ra**, không khẳng định mọi hệ gửi tín hiệu theo đúng một đường đi.

### 2.1. Dấu `&` là toán tử của shell

```bash
sleep 2 &
pid=$!

printf 'Da khoi chay PID=%s\n' "$pid"
printf 'Shell tiep tuc thuc thi\n'

if wait "$pid"; then
  printf 'Child hoan thanh thanh cong\n'
else
  status=$?
  printf 'Child that bai: %s\n' "$status" >&2
fi
```

- `sleep 2 &` chạy bất đồng bộ.
- `$!` lưu PID liên quan tới tác vụ bất đồng bộ gần nhất; với một lệnh đơn `sleep`, đó thường là PID của `sleep`.
- `wait "$pid"` là chỗ shell **đợi và thu trạng thái thật**, khi child thuộc phạm vi có thể đợi.
- `pid=$!` phải đặt ngay sau launch, trước những lời gọi nền khác làm `$!` thay đổi.

Dấu `&` không tự đặt process vào một hệ thống hàng đợi tin cậy, không tự ghi log và không tự thực hiện retry.

### 2.2. Process nền không nhất thiết là “daemon”

Một *daemon/service* có thiết kế vòng đời dài hạn có thể được quản lý bởi service manager, dùng cơ chế startup/stop, health check, logging và restart. Một lệnh `script.sh &` thường chỉ là **job của shell đang chạy**. Hai khái niệm có thể giao nhau nhưng không đồng nhất.

Một process nền cũng có thể tự tạo nhiều process con. **Lưu một PID không mặc nhiên quản lý được toàn bộ cây tiến trình** do nó tạo ra.

## 3. Ba kiểu kết thúc thường bị gộp thành “đóng shell”

### 3.1. Người dùng nhập `exit` hoặc `logout`

`exit` yêu cầu shell kết thúc theo ngữ nghĩa của nó. Với Bash tương tác, có thể có logic job control liên quan những job đang chạy hoặc bị dừng. `logout` chủ yếu dùng trong ngữ cảnh login shell phù hợp. Việc shell **tự kết thúc bình thường** không đồng nghĩa hệ điều hành luôn gửi `SIGHUP` đến mọi background process.

Đối với Bash, tùy chọn `huponexit` có thể làm **interactive login shell** gửi `SIGHUP` đến jobs khi nó thoát bình thường. Nếu không có điều kiện đó, nhiều background job có thể tiếp tục sau một lần `exit` thường, nhưng không được coi đây là tính năng bảo đảm portable.

### 3.2. Terminal hoặc kết nối SSH bị ngắt

Khi terminal đóng hoặc kết nối điều khiển mất, có thể phát sinh **hangup**, shell có thể nhận `SIGHUP`, và các process khác có thể nhận tín hiệu theo quy tắc terminal/session. Một job vẫn sống nhưng tiếp tục ghi vào terminal/pipe đã biến mất có thể gặp **lỗi I/O** hoặc `SIGPIPE`.

Đóng cửa sổ terminal và gõ `exit` trong một phiên đang hoạt động **không nhất thiết có cùng đường tín hiệu**. Đối với SSH, việc đầu ra đi qua một pipe/kết nối bị đóng cũng có thể làm lệnh thất bại dù nó bỏ qua `SIGHUP`.

### 3.3. Hệ quản lý phiên hoặc môi trường giết tiến trình

Một CI runner, container runtime, service manager hoặc cơ chế quản lý phiên người dùng có thể yêu cầu kết thúc **toàn bộ nhóm process/cgroup/job object** khi job, phiên hoặc container kết thúc.

Trong trường hợp đó, `nohup`, `&` hay `disown` thường **không tạo quyền miễn trừ**. Chương trình có thể bị gửi `SIGTERM`, sau đó `SIGKILL`, hoặc bị môi trường thu hồi tài nguyên. Muốn tác vụ tiếp tục cần một **owner khác** được nền tảng cho phép: scheduler, job queue, service manager hoặc dịch vụ độc lập.

## 4. `SIGHUP` và vòng đời terminal

Trên Unix-like, `SIGHUP` (*hangup*) có nguồn gốc từ việc mất kết nối terminal. Theo hành vi mặc định của nhiều chương trình, tín hiệu này có thể làm tiến trình kết thúc, trừ khi được bỏ qua hoặc xử lý bằng handler phù hợp.

Nhưng cần phân biệt:

- **Shell nhận `SIGHUP`:** shell có thể quyết định gửi lại `SIGHUP` đến jobs mà nó quản lý.
- **Hệ điều hành/terminal tạo `SIGHUP`:** phạm vi process nhận tín hiệu phụ thuộc session, foreground group và quy tắc hệ.
- **Một chương trình chủ động gửi `SIGHUP`:** ví dụ công cụ quản trị gửi tín hiệu tới PID hợp lệ; điều này không bị `disown` ngăn từ phía shell khác.
- **Ứng dụng tự sử dụng `SIGHUP`:** nhiều daemon coi `SIGHUP` là yêu cầu reload cấu hình, không phải yêu cầu thoát.

Vì vậy, **không đồng nhất `SIGHUP` với “đã đóng terminal”** và cũng không đồng nhất “bỏ qua `SIGHUP`” với “không thể bị kết thúc”.

### 4.1. Phân biệt các tín hiệu thường gặp

| Tín hiệu Unix | Nguồn/tác dụng thường gặp | Có bị `nohup` chặn mặc định không? |
| --- | --- | --- |
| `SIGHUP` | Hangup; shell gửi tới job; ứng dụng có thể dùng để reload. | `nohup` làm lệnh được gọi bỏ qua SIGHUP theo thiết kế của tiện ích. |
| `SIGINT` | `Ctrl+C` từ terminal tới foreground process group. | Không. |
| `SIGTSTP` | `Ctrl+Z` yêu cầu tạm dừng job foreground. | Không. |
| `SIGCONT` | Tiếp tục process bị dừng. | Không. |
| `SIGTERM` | Yêu cầu kết thúc có thể được xử lý. | Không. |
| `SIGKILL` | Kernel buộc chấm dứt, process không bắt/chặn được. | Không. |
| `SIGPIPE` | Ghi vào pipe không còn người đọc trong những điều kiện tương ứng. | Không. |

**Không thử gửi tín hiệu tới PID tùy ý của máy dùng chung.** Nếu cần học về tín hiệu, tạo một process thử ngắn và chỉ gửi tín hiệu tới chính nó hoặc child được kiểm soát.

### 4.2. Gửi tín hiệu chưa phải xác nhận kết thúc

Lệnh minh họa:

```bash
kill -TERM "$pid"
```

Chỉ dùng khi `pid` đã được lưu từ **job do chính bạn sở hữu và còn kiểm soát**. Việc gửi tín hiệu có thể thất bại vì PID không còn tồn tại hoặc không đủ quyền; nếu thành công, tiến trình còn có thể mất thời gian cleanup.

Trong script quản lý child, một thao tác dừng đúng thường cần **đặt deadline, chờ bằng `wait`**, và xử lý khi child không dừng. PID là số có thể tái sử dụng, nên một PID lưu từ phiên cũ **không đủ** để xác thực mục tiêu lúc gửi `kill`.

## 5. Bash: nhận `SIGHUP`, `huponexit` và job bị dừng

Đây là phần cần hiểu chính xác, vì hai phiên Bash khác nhau có thể xử lý job nền khác nhau.

### 5.1. Khi Bash tương tác nhận `SIGHUP`

Theo hành vi Bash, một shell tương tác nhận `SIGHUP` thường kết thúc theo tín hiệu đó; **trước khi thoát, nó gửi lại `SIGHUP` tới các job** còn được nó theo dõi, đang chạy hoặc đã bị tạm dừng. Job đang dừng còn có thể được gửi **`SIGCONT`** để nó có cơ hội nhận `SIGHUP`.

Đó là một đường tín hiệu có thể khiến background job chết khi terminal/SSH ngắt. Tùy cách khởi chạy, cấu hình và môi trường, còn có những đường khác khiến job chấm dứt.

### 5.2. `huponexit` áp dụng cho trường hợp nào?

Trong Bash:

```bash
shopt huponexit
```

lệnh trên hiển thị trạng thái option. Nếu bật:

```bash
shopt -s huponexit
```

Bash gửi `SIGHUP` tới jobs khi **interactive login shell** thoát theo cơ chế phù hợp. Muốn tắt:

```bash
shopt -u huponexit
```

**Không bật/tắt tùy chọn này tùy tiện trong terminal đang có job quan trọng.** Nó là cấu hình của Bash đang chạy và tác động đến hành vi khi phiên kết thúc. Đặc biệt:

- `huponexit` không có nghĩa mọi shell Bash không tương tác đều gửi HUP khi bình thường kết thúc.
- `huponexit` không giải thích mọi tín hiệu khi terminal đóng: **shell nhận HUP** là một tình huống khác với **shell thoát bình thường**.
- POSIX `sh`, `zsh`, `fish` và các phiên bản shell khác có cấu hình/job control riêng; không bê một kết luận Bash sang toàn bộ shell.

Có thể xem Bash đang ở chế độ login trong ngữ cảnh tương ứng:

```bash
shopt login_shell
```

`login_shell` là thông tin về cách Bash được khởi tạo, không phải bằng chứng toàn bộ process con sẽ sống hay chết sau logout.

### 5.3. Job đang `Stopped` khác job `Running`

Khi bạn nhấn `Ctrl+Z` trong terminal có job control, công việc foreground có thể nhận `SIGTSTP` và chuyển sang trạng thái **Stopped**. Nó **chưa kết thúc**, chỉ không thực thi tiếp cho đến khi được tiếp tục bằng tín hiệu thích hợp như `SIGCONT`.

Trong Bash tương tác:

```bash
jobs -l
```

có thể liệt kê trạng thái `Running`, `Stopped` hoặc `Done` của các job shell đang quản lý. Khi cố `exit` với job bị dừng, Bash có thể **cảnh báo** về stopped jobs; hành vi lần thoát tiếp theo và chính sách gửi tín hiệu cần được hiểu theo phiên bản/cấu hình.

Đừng nhầm **Stopped** với “đã chạy xong” hoặc “đã an toàn để đóng shell”. Nếu job giữ file lock, pipe hoặc dữ liệu chưa flush, việc dừng nó có thể ảnh hưởng các process khác.

## 6. `jobs`, `fg`, `bg` và giới hạn bảng job của shell

Trong Bash tương tác có job control:

| Cú pháp | Ý nghĩa |
| --- | --- |
| `jobs` | Liệt kê các job mà **shell hiện tại** theo dõi. |
| `jobs -l` | Hiển thị thông tin bổ sung như PID liên quan. |
| `fg %n` | Đưa job số `n` về foreground. |
| `bg %n` | Tiếp tục một job bị dừng ở background. |
| `disown %n` | Gỡ job khỏi bảng job của Bash. |
| `disown -h %n` | Giữ job trong bảng nhưng đánh dấu tránh Bash gửi HUP theo cơ chế của `disown -h`. |

Ký hiệu `%n` là **job spec**, không phải PID. Phải xem `jobs` để biết số thật, không mặc định job đầu tiên còn là `%1`.

Một pipeline như:

```bash
printf 'data\n' | cat > /dev/null &
```

có thể là **một job với nhiều process**. Job ID chỉ có ý nghĩa trong bảng của Bash theo dõi nó; không phải ID chung cho mọi session.

### 6.1. Bảng `jobs` không phải danh sách toàn hệ thống

Sau khi shell thoát, bảng job của shell cũng không còn được thao tác theo cách cũ. Một process vẫn sống có thể:

- Đã được reparent cho process khác theo chính sách hệ điều hành.
- Không xuất hiện trong `jobs` của shell mới.
- Có PPID khác, trong khi vẫn giữ PID của chính nó nếu chưa kết thúc.
- Không thể được `wait` bởi shell mới chỉ vì người dùng biết số PID.

Các công cụ như `ps`/`pgrep` trên Unix-like hoặc `Get-Process` trên PowerShell tra cứu **process hệ điều hành**, có phạm vi khác `jobs`. Thấy process ở bảng này cũng không có nghĩa bạn có quyền quản lý nó hoặc thu mã thoát của nó.

## 7. `nohup`: bỏ qua SIGHUP cho chương trình được gọi

Tiện ích **`nohup`** (*no hangup*) trên nhiều hệ Unix-like chạy một lệnh với hành vi **bỏ qua `SIGHUP`**. Kết hợp thường thấy:

```bash
nohup long_command < /dev/null > ./run.log 2>&1 &
pid=$!
```

Trong đây, `long_command` là **placeholder**, không phải một chương trình có sẵn. Đừng chạy nguyên mẫu khi chưa có executable thật và log path hợp lệ.

Từng thành phần có trách nhiệm riêng:

1. `nohup`: làm chương trình đích bỏ qua `SIGHUP` theo cơ chế tiện ích.
2. `< /dev/null`: cung cấp EOF cho stdin, tránh phụ thuộc bàn phím.
3. `> ./run.log`: ghi stdout vào file; **tạo hoặc ghi đè file** nếu đủ quyền.
4. `2>&1`: ghi stderr cùng đích đang có của stdout.
5. `&`: để shell gọi **không đợi ngay**.
6. `pid=$!`: lưu PID của tiến trình liên quan đến lời gọi nền.

**Không có thành phần nào trong mẫu trên tự kiểm tra kết quả nghiệp vụ, khởi động lại tiến trình hoặc bảo đảm log được ghi bền vững.**

### 7.1. Vì sao nên chuyển hướng rõ stdin/stdout/stderr?

Khi terminal đóng, chương trình có thể vẫn sống nhưng:

- `read` từ stdin terminal không còn hợp lệ hoặc bị chặn/tạm dừng trong một số trạng thái job.
- `printf`, logger hoặc runtime tiếp tục ghi vào stdout/stderr nối với terminal/SSH pipe đã đóng và nhận lỗi.
- Một process con kế thừa đầu ghi pipe giữ kết nối ở trạng thái chưa EOF; việc debug trở nên khó.
- Nếu output không được thu riêng, log của job có thể bị xen vào prompt hoặc hoàn toàn mất.

Các bản `nohup` thông dụng có hành vi tự redirect **một số stream khi chúng là terminal**, chẳng hạn dùng `nohup.out`. Nhưng **không nên phụ thuộc vào tên file mặc định, vị trí, quyền hoặc quy tắc cụ thể giữa GNU/BSD/minimal implementations**. Viết chuyển hướng rõ ràng để người bảo trì biết dữ liệu đi đâu.

### 7.2. `nohup` không làm chương trình thành daemon/service

`nohup` **không** tự:

- Tạo hàng đợi job hay giới hạn concurrency.
- Theo dõi tiến trình để tự restart sau crash.
- Phát hiện ứng dụng không còn đáp ứng.
- Quản lý tài nguyên bằng cgroup/job object.
- Ghi structured log, rotate, retention hoặc audit.
- Giữ lại secret/credential khi phiên bị hủy.
- Chống `SIGTERM`, `SIGKILL`, OOM, shutdown, container termination hoặc chính sách hủy job CI.

Một chương trình còn có thể tự cài lại signal handler khiến hành vi đối với `SIGHUP` thay đổi. Vì thế nói “có `nohup` thì không bao giờ chết” là sai.

### 7.3. Không thêm `nohup` chỉ để chạy một script rồi đợi nó

Nếu bước tiếp theo phụ thuộc kết quả:

```bash
if bash ./task.sh; then
  printf 'Task succeeded\n'
else
  status=$?
  printf 'Task failed: %s\n' "$status" >&2
fi
```

chạy foreground như trên thường **đơn giản và đáng tin hơn**. Nếu cố dùng background để thực hiện việc khác đồng thời, vẫn phải có chỗ thu kết quả cuối. **Cố tình để job sống sau logout** là một yêu cầu vận hành riêng, không phải lựa chọn mặc định của mọi script.

## 8. Bash `disown`: không gửi HUP từ shell và không giữ job table vĩnh viễn

Bash có builtin `disown` dùng trong ngữ cảnh job control.

### 8.1. `disown -h %job`

Giả sử trong terminal Bash tương tác đã xác nhận đúng job:

```bash
jobs -l
disown -h %1
```

Dòng thứ hai chỉ là **ví dụ cú pháp cho job số 1**; phải đổi `%1` theo kết quả thực. `-h` đánh dấu job để **Bash không gửi `SIGHUP` đến nó** khi Bash tự gửi HUP tới jobs theo các tình huống tương ứng.

`disown -h` **không**:

- Cài đặt `SIG_IGN` cho chương trình đích như `nohup`.
- Ngăn hệ điều hành, service manager hoặc một process khác gửi tín hiệu.
- Thay đổi các file descriptor đã kế thừa từ terminal.
- Tạo service, scheduler hoặc watchdog.

Điểm khác căn bản là **ai thay đổi hành vi**: `nohup` thay đổi cách process đích xử lý `SIGHUP` tại lúc khởi chạy; `disown -h` tác động đến việc **Bash chủ động gửi HUP tới job**.

### 8.2. `disown %job` gỡ job khỏi bảng Bash

```bash
jobs -l
disown %1
```

Sau khi gỡ, job không còn được Bash quản lý qua cùng job spec. Có thể không còn dùng `fg %1`, `bg %1` hoặc các thao tác theo job table như trước. Đừng xóa job khỏi bảng nếu workflow **còn cần kiểm tra completion bằng `wait`** và thu status.

Việc gỡ job khỏi bảng cũng không tự chuyển process vào một session mới hoặc giải phóng tài nguyên nó đang mở.

### 8.3. So sánh `nohup` và `disown`

| Thuộc tính | `nohup command ... &` | `disown -h %job` | `disown %job` |
| --- | --- | --- | --- |
| Dùng khi nào? | **Trước khi** khởi chạy chương trình. | **Sau khi** Bash đang theo dõi job. | Sau khi Bash đang theo dõi job. |
| Tác động chính | Chạy đích với `SIGHUP` bị bỏ qua. | Ngăn **Bash** gửi HUP tới job được đánh dấu. | Gỡ job khỏi bảng Bash. |
| Có cần job table? | Không phải để chạy tiện ích. | Có. | Có. |
| Xử lý stdout/stderr tự động đầy đủ? | Không nên giả định. | Không. | Không. |
| Chống session manager giết process? | Không đảm bảo. | Không. | Không. |
| Giữ được exit status sau khi shell biến mất? | Không tự động. | Không tự động. | Không tự động. |

Khi lệnh đã khởi chạy bình thường nhưng bạn muốn tiếp tục nó mà không để Bash chủ động gửi HUP, `disown -h` có thể hữu ích. Tuy nhiên, với **job dài hạn và quan trọng**, chọn service manager/job scheduler vẫn là cách rõ ràng hơn.

## 9. `setsid`: tạo session mới, nhưng không phải “chống mọi sự cố”

Trên một số hệ Linux có tiện ích `setsid` (ví dụ bản util-linux), có thể khởi chạy chương trình trong **session mới**, tách quan hệ controlling terminal theo ngữ nghĩa Unix phù hợp.

Mẫu kiến trúc:

```bash
setsid long_command < /dev/null > ./run.log 2>&1 &
```

`setsid` **không phải lệnh POSIX có mặt trên mọi máy** và có các chi tiết về fork/PID phụ thuộc cách gọi, bản tiện ích và môi trường. Nếu cần theo dõi PID chuẩn xác, kiểm tra API/thực thi thật; **không giả định `$!` luôn là PID cuối của ứng dụng** trong mọi biến thể `setsid`.

Quan trọng hơn, session mới **không** có nghĩa là nằm ngoài chính sách tài khoản, quyền, cgroup, container, CI runner hoặc kết thúc phiên. `setsid` giải quyết **một phần quan hệ terminal/session**, chứ không thay thế systemd hay một supervisor.

### 9.1. `nohup`, `disown`, `setsid` giải quyết ba lớp khác nhau

```mermaid
flowchart TD
    G["Muốn job tiếp tục khi rời terminal?"] --> A["Bỏ phụ thuộc stdin/stdout/stderr terminal"]
    A --> B["Xử lý tín hiệu SIGHUP"]
    B --> C["Xử lý quan hệ session/process group"]
    C --> D["Chuyển quyền sở hữu lifecycle cho manager"]
    D --> E["Thu status, log, restart, cleanup có chính sách"]
```

- Redirection giải quyết **đầu I/O**.
- `nohup` giải quyết **một tín hiệu** ở chương trình đích.
- `disown` giải quyết **việc Bash gửi HUP và/hoặc bảng job**.
- `setsid` giải quyết **ranh giới session**.
- Service manager/scheduler giải quyết **quyền sở hữu vòng đời và giám sát**.

Không có lệnh duy nhất trong các cách trên tự đảm bảo mọi lớp.

## 10. Vì sao job vẫn lỗi dù “không bị SIGHUP”?

Một process có thể tiếp tục chạy sau khi shell biến mất nhưng không hoàn thành công việc.

### 10.1. Stdout/stderr vào pipe đã đóng

Khi lệnh chạy qua SSH, terminal hoặc một tool runner, stdout/stderr có thể nối tới **pipe/socket** chứ không phải file. Sau khi client đóng kết nối, đầu đọc biến mất. Nếu child viết tiếp, nó có thể nhận `EPIPE` hoặc `SIGPIPE`, hoặc ghi thất bại theo runtime.

`nohup` **không bỏ qua `SIGPIPE`**. Vì vậy cần chuyển stdout/stderr sang kênh tồn tại độc lập, và xử lý lỗi ghi theo mức độ quan trọng.

### 10.2. File log không ghi được

Ngay cả khi log đã được chuyển hướng:

- Đường dẫn có thể sai do CWD khác dự kiến.
- File đã có dữ liệu quan trọng có thể bị **truncate** bởi `>`.
- Ổ đĩa đầy, permission thay đổi, file bị thay thế hoặc endpoint log không còn truy cập được.
- Nhiều job ghi vào cùng một file có thể làm dữ liệu xen kẽ.
- File tồn tại không chứng minh **mọi byte** đã được lưu hay ứng dụng đã thành công.

Trong script có dữ liệu quan trọng, **lỗi của công việc** và **lỗi của công đoạn ghi log** cần được theo dõi độc lập nếu có thể.

### 10.3. Biến môi trường, đường dẫn và credential hết hiệu lực

Job có thể kế thừa `PATH`, biến môi trường, file descriptor và working directory ban đầu, nhưng vẫn phụ thuộc tài nguyên có **vòng đời gắn với phiên**:

- Token hết hạn hoặc secret được thu hồi.
- Mount network chỉ tồn tại khi phiên đăng nhập hoạt động.
- Directory tạm bị runner/manager dọn.
- Process ngoài bị tắt khi phiên hoặc container bị hủy.
- Một helper server do shell/terminal sở hữu đã ngừng hoạt động.

Vì vậy, một task cần tồn tại sau phiên phải được thiết kế **độc lập với tài nguyên phiên** chứ không chỉ được đặt dấu `&`.

## 11. `wait` chỉ dùng được khi shell còn quản lý child

Lệnh `wait` trong Bash/POSIX shell thu status của tiến trình/job mà **shell gọi có quan hệ chờ phù hợp**.

```bash
bash -c 'exit 7' &
pid=$!

if wait "$pid"; then
  printf 'Child succeeded\n'
else
  status=$?
  printf 'Child failed with status %s\n' "$status" >&2
fi
```

Status `7` của child được thu ở `wait`, không phải ngay khi có dấu `&`. `set -e` không tự biến “background child đã lỗi” thành lỗi của mọi lệnh chạy sau nếu bạn chưa `wait`.

### 11.1. Sau khi shell cha thoát, một shell mới thường không thể `wait` PID cũ

Giả sử một script cũ in PID `12345`, rồi kết thúc. Bạn mở terminal mới và chạy:

```bash
wait 12345
```

Lệnh này **không** có khả năng chờ tùy ý mọi process hệ điều hành: shell mới thường không phải parent của process đó, nên không có thông tin child exit status cần thiết; `wait` có thể trả `127` hoặc lỗi thích hợp.

Đừng coi việc giữ số PID trong file là một cơ chế thu exit code. Nếu cần kết quả sau khi launcher kết thúc, hãy tổ chức **kênh kết quả bền vững**, dùng scheduler/manager hoặc ứng dụng worker tự ghi status có kiểm tra.

### 11.2. PID có thể được tái sử dụng

PID không phải định danh vĩnh viễn. Khi tiến trình chết và PID được giải phóng, hệ điều hành có thể dùng số đó cho process khác. Không lấy một PID từ log cũ rồi gửi `kill` hoặc quyết định “job của tôi còn sống” mà không xác minh danh tính.

Có thể quan sát process trên Unix-like bằng lệnh `ps` phù hợp, ví dụ:

```bash
ps -p "$pid" -o pid,ppid,stat,command
```

Đây chỉ là **ví dụ tra cứu khi `pid` đã được xác định**; cú pháp/field của `ps` thay đổi giữa hệ, và kết quả có thể thay đổi ngay sau lúc kiểm tra. Process tồn tại cũng có thể đã thành **zombie** hoặc đang bị dừng, không đồng nghĩa thực hiện công việc thành công.

### 11.3. Process bị orphan và zombie khác nhau

- **Orphan**: parent đã kết thúc trong khi child còn sống. Hệ điều hành sẽ xử lý quan hệ parent/reaping theo mô hình hệ (có thể thông qua init/subreaper). Orphan **không đồng nghĩa** tiến trình đã chết.
- **Zombie**: child đã kết thúc nhưng thông tin kết thúc chưa được parent/reaper thu dọn. Zombie **không còn thực hiện công việc**, dù có một entry process còn hiển thị trong bảng tiến trình.
- **Stopped**: tiến trình vẫn tồn tại nhưng tạm dừng do tín hiệu/trạng thái, chưa hoàn tất.

Nhìn thấy một PID trong `ps` sau khi shell thoát **không đủ** để kết luận job còn chạy hữu ích. Cần quan sát trạng thái, log tiến độ và kết quả công việc.

## 12. Thử nghiệm có giới hạn: quan sát shell thoát trước background child

Mục đích là quan sát một **trường hợp có thể xảy ra**, không chứng minh mọi terminal/runner đều giống nhau. Ví dụ Bash/Unix-like dưới đây tạo một thư mục tạm, chạy Bash con chỉ để khởi động một child ngắn rồi thoát, sau đó shell đang thử kiểm tra file kết quả.

```bash
(
  demo_dir=$(mktemp -d) || exit 1
  trap 'rm -f -- "$demo_dir/result.txt"; rmdir -- "$demo_dir"' EXIT

  bash -c '
    (
      sleep 1
      printf "child finished\n" > "$1"
    ) < /dev/null > /dev/null 2>&1 &
  ' _ "$demo_dir/result.txt"

  # Chi danh cho bai thu nghiem co gioi han.
  sleep 2

  if [[ -f $demo_dir/result.txt ]]; then
    printf 'Observed: '
    cat -- "$demo_dir/result.txt"
  else
    printf 'Khong quan sat thay ket qua; khong suy ra mot quy tac chung\n'
  fi
)
```

Cách đọc:

1. `bash -c ' ... '` tạo một **Bash con** có vòng đời ngắn.
2. `( sleep 1; ... ) &` là tác vụ nền bên trong Bash con.
3. Các stream chuẩn của job được chuyển khỏi terminal/pipe, tránh một số phụ thuộc I/O.
4. Bash con có thể thoát trước khi job nền ghi file.
5. Bash bao ngoài **không thể dùng `wait` để lấy status chính xác của child do Bash con đã tạo** chỉ từ số PID.
6. Nếu kết quả xuất hiện, đó chỉ là một **quan sát về môi trường thử nghiệm hiện tại**.
7. `trap` của subshell bao ngoài dọn hai đường dẫn thử nghiệm khi kết thúc thông thường.

**Giới hạn:** lịch tiến trình và tải hệ thống có thể làm child ghi muộn hơn `sleep 2`; một session manager cũng có thể chấm dứt child. Nếu kết quả không xuất hiện, **đừng suy ra chắc chắn shell đã gửi `SIGHUP`**. Ví dụ có cleanup sau thời gian chờ hữu hạn nên chỉ chạy trên hệ thử nghiệm không quan trọng; với chương trình thật, cần một owner có khả năng chờ/thu trạng thái trước khi dọn tài nguyên. `trap EXIT` không được bảo đảm chạy khi bị `SIGKILL` hoặc sự cố hệ thống.

### 12.1. Vì sao một thử nghiệm với `&` trên SSH có thể “treo”?

Giả sử một job background kế thừa stdout/stderr của phiên SSH. Dù shell chính đã thoát, **file descriptor của job còn giữ đầu ghi pipe/socket mở**, khiến client hoặc công cụ gọi SSH **chưa nhận EOF** và tiếp tục chờ.

Nếu thấy phiên không đóng, đó không nhất thiết là shell vẫn đang chạy; có thể có child giữ đầu ghi chưa đóng. Trong ví dụ này, redirection `< /dev/null > /dev/null 2>&1` giúp tách **ba luồng chuẩn** khỏi phiên, nhưng các descriptor bổ sung và tài nguyên khác vẫn có thể được kế thừa.

Không kết luận thành công chỉ vì SSH command đã trả về hoặc thất bại chỉ vì SSH client chờ lâu. Cần ghi kết quả và mã trạng thái theo giao thức rõ ràng.

## 13. Trap của shell: khi nào nên dừng child trước khi thoát?

Với script **sở hữu một job nền và cần quản lý nó**, chính sách phù hợp thường là **không để child chạy vô chủ**. Điều này khác với kịch bản cố ý chuyển job sang scheduler/service manager.

### 13.1. `trap EXIT` không tự chấm dứt child

Ví dụ khung:

```bash
#!/usr/bin/env bash
set -u

child_pid=

cleanup() {
  local original_status=$?

  trap - EXIT INT TERM HUP

  if [[ -n $child_pid ]]; then
    kill -TERM "$child_pid" 2>/dev/null || :
    wait "$child_pid" 2>/dev/null || :
  fi

  exit "$original_status"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP

sleep 2 < /dev/null > /dev/null 2>&1 &
child_pid=$!

printf 'Started child=%s\n' "$child_pid"

if wait "$child_pid"; then
  result=0
else
  result=$?
fi

child_pid=
printf 'Child result=%s\n' "$result"
exit "$result"
```

Cấu trúc này minh họa:

- **Owner** lưu PID ngay sau khi khởi chạy.
- Trong luồng bình thường, owner `wait` và thu status child.
- Khi script thoát sớm, `EXIT trap` cố gắng gửi `SIGTERM` đến **child mà nó tạo** và thu dọn.
- `trap - EXIT INT TERM HUP` tránh handler tái gọi chính nó trong khi cleanup.
- Giá trị `original_status` được lưu **trước** khi chạy các lệnh cleanup.
- `child_pid=` sau khi đã `wait` ngăn cleanup cố gửi tín hiệu tới child đã được thu trạng thái.

Đây là **mẫu học tập cho một child hữu hạn**, chưa phải process supervisor hoàn chỉnh. Nếu job tạo grandchildren, chỉ gửi TERM đến PID trực tiếp **không đảm bảo toàn bộ cây đã dừng**. `wait` có thể bị gián đoạn bởi tín hiệu; ứng dụng thật cần deadline, chiến lược nhóm process, tránh PID tái sử dụng, và xử lý khi cleanup thất bại.

### 13.2. Không xóa file tạm khi child còn ghi

Một lỗi phổ biến:

```bash
command > "$tmp/log.txt" 2>&1 &
rm -rf -- "$tmp"
```

Đây là **ví dụ sai, không chạy** với giá trị `tmp` không rõ. Parent có thể xóa thư mục khi child **chưa hoàn thành**, khiến dữ liệu mất hoặc chương trình con thất bại.

Quy tắc quản lý tài nguyên:

1. Xác định **ai sở hữu** job và file tạm.
2. Đợi job hoàn tất (`wait`) hoặc bàn giao trách nhiệm cho manager thực.
3. Đọc/kiểm tra kết quả và status trước khi dọn.
4. Không dọn thư mục chung theo một PID/đường dẫn không tin cậy.
5. Nếu process cố ý tiếp tục sau shell, phải có nơi lưu kết quả **không bị dọn theo shell**.

Không dùng `rm -rf` để “dọn job” khi chưa xác nhận phạm vi đường dẫn. Cleanup file khác cleanup process.

## 14. Chạy song song không đồng nghĩa thoát khỏi trách nhiệm

Một script CI có thể dùng background để chạy hai công việc **độc lập**:

```bash
bash -c 'sleep 1; exit 0' &
pid_a=$!

bash -c 'sleep 1; exit 7' &
pid_b=$!

if wait "$pid_a"; then
  status_a=0
else
  status_a=$?
fi

if wait "$pid_b"; then
  status_b=0
else
  status_b=$?
fi

printf 'A=%s B=%s\n' "$status_a" "$status_b"

if (( status_a != 0 || status_b != 0 )); then
  printf 'At least one background job failed\n' >&2
  exit 1
fi
```

Hai child có thể chạy đồng thời, nhưng script chỉ trả thành công nếu **cả hai** thành công. Nếu script thoát mà không `wait`, trạng thái cuối và tiến độ child có thể không được ghi nhận, trong khi runner có thể kết thúc child ngay khi step hoàn tất.

### 14.1. `wait` không có đối số không thay thế kiểm tra từng job

Trong Bash, `wait` không đối số có thể đợi các child/job nền còn liên quan, nhưng status tổng hợp **không đủ để kết luận mọi child thành công**; cách chạy thông dụng có thể trả `0` sau khi đợi dù có một job đã thất bại.

Do đó:

```bash
work_a &
work_b &
wait
printf 'All succeeded\n'
```

là **mẫu sai cho mục tiêu kiểm tra đầy đủ**. `work_a`/`work_b` là placeholder. Lưu từng `$!` và `wait` từng child, hoặc dùng API điều phối kết quả cụ thể.

### 14.2. Ranh giới concurrency, timeout và signal

Khi chạy nhiều job, hãy xác định:

- Có bao nhiêu job đồng thời là an toàn với CPU/RAM/I/O?
- Nếu job A thất bại, có cần hủy job B hay vẫn đợi B để thu kết quả?
- Mỗi job có timeout riêng không? Khi nó treo, ai gửi tín hiệu và xác nhận dừng?
- Những file/FD/pipe nào cần đóng để consumer nhận EOF?
- Nếu toàn bộ CI step bị hủy, runner sẽ gửi tín hiệu tới những process nào?
- Nếu cần chạy lại, các hành động có idempotent hay có nguy cơ tác động lặp không?

`set -e` không tự trả lời các câu hỏi trên, và `&` không tạo quan hệ phụ thuộc giữa các bước.

## 15. Khác biệt giữa shell tương tác, SSH, CI và container

| Môi trường | Vấn đề thường gặp sau khi shell kết thúc | Hướng quản lý |
| --- | --- | --- |
| Terminal Bash tương tác | `SIGHUP`, `huponexit`, job control, đầu I/O terminal đóng. | Có thể dùng `nohup`, `disown` cho tác vụ tạm; dùng manager nếu cần bền vững. |
| SSH phiên tương tác | Kết nối đứt, shell nhận HUP, session/I/O bị mất. | Redirect I/O, cân nhắc tmux/screen cho tương tác; manager cho tác vụ dài hạn. |
| SSH chạy lệnh không tương tác | Pipe/socket stdout/stderr vẫn do child giữ; client chờ EOF hoặc child gặp EPIPE. | Tách I/O có chủ đích, thu status qua giao thức/job manager. |
| CI runner | Hết job/step có thể hủy process còn lại và dọn workspace. | Giao việc cho runner/job scheduler thực, `wait` trước khi step hoàn thành. |
| Container | Process theo PID 1/cgroup; khi container dừng, child thường không sống ngoài container. | Service/job thuộc container orchestrator; quản lý signal và shutdown. |
| User login có session manager | Chính sách có thể dừng process của phiên/cgroup lúc logout. | Dùng service user/system hoặc scheduler được quản trị cho phép. |

**Không mặc định môi trường có `systemd`, `tmux`, `screen` hoặc cấu hình đăng nhập cụ thể.** Các công cụ này chỉ là lựa chọn khi thực sự được cài đặt và phù hợp quyền quản trị.

### 15.1. `tmux` và `screen` giữ phiên terminal theo cách khác `nohup`

Các terminal multiplexer như `tmux` hoặc GNU Screen tạo **server/session** có thể tiếp tục chạy khi client terminal **detach**. Người dùng có thể **attach lại** và tiếp tục làm việc với màn hình tương tác.

Đây là lựa chọn phù hợp khi:

- Công việc cần terminal tương tác, thay vì không cần stdin.
- Muốn quay lại xem output và nhập lệnh sau mất kết nối SSH.
- Session/server được phép tiếp tục chạy trên host.

Tuy vậy, nếu host tắt, session manager hủy process hoặc account bị thu hồi, multiplexer không cung cấp đảm bảo tuyệt đối. Nó không có nghĩa workflow đã được retry, giám sát sức khỏe hay ghi log bền vững.

### 15.2. Chuyển giao thực sự cho service manager

Nếu một chương trình phải **tiếp tục sau khi user logout**, có startup policy, health check, restart, log retention và stop có kiểm soát, nên dùng manager tương ứng, chẳng hạn:

- Một **service unit** do systemd quản lý trên hệ hỗ trợ.
- Job của **scheduler** hoặc hệ thống queue đã được vận hành.
- Service/Task Scheduler trên Windows.
- Job/container được nền tảng orchestration quản lý độc lập với phiên shell gọi.

Khi đó, **manager sở hữu lifecycle**, không phải shell terminal cũ. Thiết kế đúng cần trả lời ai nhận mã thoát, ai đọc log và ai chịu trách nhiệm cleanup khi job lỗi.

## 16. PowerShell: `Start-Job` và `Start-Process` khác vòng đời

PowerShell có nhiều cách chạy công việc bất đồng bộ. **Không dịch nguyên các cú pháp Bash `&`, `$!`, `jobs`, `disown`, `nohup` sang PowerShell.**

### 16.1. `Start-Job` gắn với PowerShell session

Ví dụ an toàn trong PowerShell:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 1
    'Background job finished'
}

$job | Wait-Job | Out-Null
Receive-Job -Job $job
"State: $($job.State)"
Remove-Job -Job $job
```

- `Start-Job` tạo một job object để shell theo dõi; thông thường công việc chạy trong **một PowerShell process khác**.
- `Wait-Job` đợi job hoàn thành/chuyển trạng thái theo quy tắc cmdlet.
- `Receive-Job` lấy output và thông tin lỗi đã ghi nhận.
- `Remove-Job` giải phóng bản ghi job khi không cần.
- `State = Completed` không mặc nhiên chứng minh **mọi chương trình native bên trong job trả `0`**; phải kiểm tra kết quả nghiệp vụ/exit code thích hợp.

**Quan trọng:** PowerShell background job thông thường vẫn được **session PowerShell sở hữu**; khi phiên cha kết thúc, không được mặc định job sống bền vững. Một job cần tiếp tục độc lập phải có owner khác hoặc process được quản lý ngoài session với chính sách phù hợp.

### 16.2. `Start-Process` tạo process, nhưng không bảo đảm sống sau logout

Trên Windows, ví dụ một lệnh hữu hạn trả status `7`:

```powershell
$process = Start-Process `
    -FilePath 'cmd.exe' `
    -ArgumentList '/d', '/c', 'exit /b 7' `
    -PassThru `
    -Wait

"Exit code: $($process.ExitCode)"
```

`Start-Process` khởi chạy executable; `-PassThru` trả process object để theo dõi, `-Wait` đợi hoàn tất và `.ExitCode` phản ánh mã của process đích. Không có `-Wait`, caller cần có cơ chế quan sát completion riêng trước khi kết luận thành công.

Nếu PowerShell host, remote session, console hoặc hệ quản lý tác vụ đóng, process được tạo **có thể** vẫn sống hoặc bị hủy tùy nền tảng và cơ chế sở hữu. **`Start-Process` không phải cơ chế lưu job bền vững**, đặc biệt với remote sessions hoặc runner có chính sách hủy process.

Để chạy lâu trên Windows, ưu tiên Scheduled Task/Windows Service hoặc manager được phép. Trong mọi trường hợp, phải quản lý đường dẫn thực thi, stdout/stderr, quyền truy cập và log.

### 16.3. Các phương thức PowerShell khác có lifecycle riêng

- `Start-ThreadJob` (khi module có sẵn) sử dụng thread/runspace và **không tách process theo cách `Start-Job` thường làm**.
- PowerShell hiện đại có cú pháp chạy nền cho pipeline ở những ngữ cảnh hỗ trợ; nó tạo job theo cơ chế PowerShell, **không có nghĩa là Bash `$!`/`disown`**.
- `Start-Process` quản lý process native; nó không tự cấp object kết quả PowerShell giống `Receive-Job`.

Hãy chọn theo yêu cầu: **output object và lỗi PowerShell**, **mã thoát native**, **thời gian sống sau phiên**, hay **dịch vụ được giám sát**.

## 17. Windows CMD: `start /b` cũng không bảo đảm tiến trình sống sau khi đóng shell

Trong CMD, ký hiệu `&` là **toán tử ghép lệnh**, không phải ký hiệu chạy nền Bash:

```bat
echo One & echo Two
```

Đây là hai lệnh CMD nối trên một dòng.

CMD có builtin `start`:

```bat
start "" cmd /d /c "echo Child started"
```

Cặp nháy kép đầu tiên `""` thường là **tiêu đề cửa sổ**, được đặt rỗng để tránh CMD hiểu nhầm path quoted thành tiêu đề.

### 17.1. `start /b` và `/wait`

| CMD | Ý nghĩa |
| --- | --- |
| `start "" program.exe` | Khởi chạy chương trình theo cơ chế `start` và cấu hình cửa sổ tương ứng. |
| `start "" /b program.exe` | Yêu cầu chạy không mở cửa sổ console CMD mới; thường chia sẻ console hiện có. |
| `start "" /wait program.exe` | Yêu cầu CMD đợi chương trình được start kết thúc. |
| `cmd /d /c "..."` | Khởi chạy CMD con chạy chuỗi lệnh rồi thoát; không phải toán tử nền mặc định. |

`/b` **không phải tương đương `nohup`**. Một process chia sẻ console có thể vẫn liên quan tới sự kiện đóng console, điều khiển `Ctrl+C`/`Ctrl+Break`, stdout/stderr và quyền phiên. Khi logoff hoặc hệ quản lý process chấm dứt job object, chương trình có thể bị kết thúc.

### 17.2. Không nhầm mã launch với mã child

Trong file batch, ví dụ:

```bat
@echo off
start "" /wait cmd /d /c "exit /b 7"
set "RC=%ERRORLEVEL%"

echo Result: %RC%
if not "%RC%"=="0" exit /b %RC%
```

Với `/wait`, ta đợi rồi thu trạng thái theo cơ chế CMD tương ứng. Không suy luận rằng một lời gọi `start` không có `/wait` đã thu được mã thoát cuối của child.

Với công việc thật, việc dùng nhiều lớp `cmd /c`, batch khác và `start` có quy tắc quoting/expansion phức tạp. Không ghép đường dẫn/đối số người dùng không tin cậy vào chuỗi `cmd /c` rồi tin rằng một lần quote là đủ.

## 18. Quyết định chọn công cụ theo yêu cầu vòng đời

| Mục tiêu | Lựa chọn thường phù hợp | Cần lưu ý |
| --- | --- | --- |
| Chạy một lệnh và cần ngay kết quả | Chạy foreground, kiểm tra exit status. | Đơn giản nhất nếu không cần concurrency. |
| Chạy hai việc độc lập song song trong một script | Bash `&`, lưu `$!`, `wait` từng PID. | Không cho script kết thúc trước khi thu kết quả. |
| Chạy một phép tính ngắn sau khi terminal rời đi | `nohup` + redirect hoặc lựa chọn tương đương khi môi trường cho phép. | Chỉ giảm một số phụ thuộc, vẫn có thể bị session manager hủy. |
| Đã có Bash job tương tác muốn tránh shell gửi HUP | `disown -h` sau khi xác nhận job spec. | Không chống tín hiệu từ nguồn khác, không đổi stdout/stderr. |
| Muốn tách session Unix | `setsid` nếu hệ có tiện ích và dùng đúng. | Không đảm bảo sống ngoài cgroup/session policy. |
| Muốn tiếp tục tương tác với terminal qua SSH | `tmux`/`screen` nếu có. | Multiplexer/server phải còn chạy. |
| Muốn chạy một dịch vụ dài hạn có restart/health | Service manager. | Cần unit/config, quyền và vận hành phù hợp. |
| Muốn job được đặt lịch và có retry | Scheduler/queue. | Cần hợp đồng idempotency, logging và status. |
| Chạy script PowerShell nền theo session | `Start-Job`, `Wait-Job`, `Receive-Job`. | Không phải bảo đảm tồn tại sau khi PowerShell session mất. |
| Chạy executable riêng từ PowerShell | `Start-Process` và process object. | Theo dõi ExitCode/lifecycle, remote session có thể kill. |
| Khởi chạy chương trình qua CMD | `start` với `/b`/`/wait` đúng mục đích. | Không tự tách khỏi user session hoặc console. |

**Ưu tiên giải quyết bài toán vòng đời trước khi chọn cú pháp.** Nếu yêu cầu là “chạy đến khi xong dù user đã đăng xuất”, cần **xác nhận chính sách hạ tầng**. Không nên trả lời bằng một câu lệnh duy nhất mà bỏ qua điều kiện vận hành.

## 19. Bảo mật, tài nguyên và chính sách dọn dẹp

Một background job sống lâu sau shell có thể trở thành **công việc vô chủ** nếu không có logging và quản lý tài nguyên.

1. **Không lưu bí mật ra log:** stdout/stderr có thể chứa token, biến môi trường, khóa API hoặc thông tin nội bộ; đặt quyền file và retention phù hợp.
2. **Cẩn thận `> logfile`:** nó có thể truncate file hiện có trước khi ứng dụng chạy; dùng path riêng có kiểm soát và tránh symlink ngoài ý muốn.
3. **Không để file descriptor mở vô thời hạn:** process nền có thể giữ pipe/FD, khiến consumer không nhận EOF hoặc SSH client không thoát.
4. **Giới hạn concurrency:** quá nhiều job gây cạn CPU, RAM, FD hoặc rate limit của dịch vụ.
5. **Không dùng PID cũ để `kill`:** PID tái sử dụng, có thể chạm nhầm process khác.
6. **Không dùng `kill -9` như cleanup mặc định:** process mất cơ hội ghi hoàn tất và dọn tài nguyên; có nguy cơ dữ liệu dở dang.
7. **Không coi `nohup` là sandbox:** chương trình vẫn có quyền đọc/ghi/mạng của tài khoản chạy.
8. **Không `eval` lệnh từ dữ liệu chưa tin cậy:** dấu `&`, `;`, `|` và redirection có ý nghĩa cú pháp shell; quote/mảng argv đúng cách.
9. **Xác định ai sở hữu cleanup:** shell cha còn sống, job tự dọn, hay manager chịu trách nhiệm; không để nhiều bên cùng xóa chung đường dẫn.
10. **Phải có kênh xác nhận hoàn thành:** status durable, artifact có xác thực hoặc kết quả từ job manager; không chỉ dựa vào việc PID từng tồn tại.
11. **Tôn trọng chính sách phiên và hạ tầng:** không cố “lách” cơ chế hủy process của runner hoặc hệ quản trị khi công việc cần được lên lịch chính thức.

## 20. Checklist chẩn đoán khi job biến mất sau khi đóng shell

Nếu công việc đang chạy bình thường rồi biến mất khi đóng terminal:

1. **Shell kết thúc theo đường nào?** `exit` bình thường, logout, SSH mất kết nối, terminal đóng hay job CI kết thúc?
2. **Có nhận `SIGHUP` không?** Kiểm tra log/signal handler nếu ứng dụng ghi nhận, không đoán chỉ từ PID biến mất.
3. **Bash có `huponexit` không?** Có phải interactive login shell?
4. **Job có `Stopped` không?** Xem `jobs -l` trước khi đóng phiên; không nhầm stopped với finished.
5. **Bạn dùng `nohup` hay `disown` đúng phạm vi không?** Một cái tác động signal handling, một cái tác động shell job/HUP.
6. **Stdout/stderr còn nối terminal/SSH pipe không?** Chuyển hướng đủ cả stdin, stdout, stderr và các FD khác nếu cần.
7. **Process có bị session manager/runner/container giết không?** `nohup` không miễn các cơ chế đó.
8. **PID còn đúng process không?** Kiểm tra tên process/trạng thái, tránh PID reuse.
9. **Có child/grandchild không?** Dừng một PID không chứng minh cả cây đã dừng.
10. **Kết quả ở đâu?** File log, status artifact, job manager hay hàng đợi công việc?
11. **Log có bị truncate, đầy đĩa hay mất quyền ghi không?** Đừng kết luận “job chết” khi chỉ log ngừng xuất hiện.
12. **Có deadline/retry/health check chưa?** Một process còn tồn tại nhưng bị treo cũng là lỗi vận hành.
13. **Có giải pháp ownership phù hợp chưa?** Với tác vụ quan trọng, hãy chọn scheduler hoặc service manager.

## 21. Bài thực hành tự kiểm chứng

### Bài A — `&` và `wait`

Trong Bash:

```bash
sleep 2 &
pid=$!
printf 'Caller continues\n'

if wait "$pid"; then
  printf 'Child finished successfully\n'
else
  status=$?
  printf 'Child failed: %s\n' "$status" >&2
fi
```

Giải thích vì sao lệnh `printf` đầu có thể chạy trước khi `sleep` hoàn tất, và vì sao chỉ `wait` mới là nơi thu exit status cuối của child này.

### Bài B — Ba tình huống thoát shell

Phân biệt:

1. Nhập `exit` trong interactive login Bash có `huponexit` bật.
2. Một Bash tương tác nhận `SIGHUP` do terminal/kết nối mất.
3. CI runner kết thúc job và hủy các process thuộc group/cgroup của bước.

Vì sao `command &` không bảo đảm sống trong ba tình huống? `nohup` giúp trường hợp nào, và trường hợp nào nó không giải quyết?

### Bài C — `nohup` và descriptor

Phân tích:

```bash
nohup worker < /dev/null > worker.log 2>&1 &
pid=$!
```

Chỉ ra vai trò từng redirect và `&`. Nếu stdout còn trỏ tới một SSH pipe đã đóng, những lỗi nào có thể xảy ra dù process bỏ qua `SIGHUP`? Vì sao không dùng `worker.log` đang chứa dữ liệu quan trọng để thử?

### Bài D — `disown -h` và `disown`

Trong terminal Bash có job control, giả sử `jobs` thật sự cho biết job số `2`. Hãy phân biệt:

```bash
disown -h %2
disown %2
```

Một lệnh thay đổi xử lý HUP của **shell**, lệnh còn lại thay **bảng job** như thế nào? Vì sao không nên dùng nhầm `%2` từ terminal khác?

### Bài E — Shell thoát và PID

Một Bash con in PID của background child rồi thoát. Bạn mở Bash mới có cùng tài khoản. Vì sao `wait <PID>` trong Bash mới thường **không lấy được** status child cũ? Tại sao việc `ps` thấy một PID cũng chưa chứng minh đó là đúng job hoặc job đang thực hiện tiến độ?

### Bài F — Thực nghiệm với đường dẫn tạm

Chạy bài thử hữu hạn ở phần 12 trong một môi trường thử nghiệm, không dùng file thật. Nếu `result.txt` xuất hiện, bạn đã quan sát được điều gì? Nếu không xuất hiện, bạn có thể kết luận **chắc chắn** Bash đã gửi `SIGHUP` không? Những biến số như tải máy, session policy, đầu I/O và thời điểm cleanup có thể ảnh hưởng ra sao?

### Bài G — Dọn child khi launcher kết thúc

Xem khung `cleanup` ở phần 13. Xác định:

- Khi nào `EXIT trap` có thể chạy, khi nào không?
- Vì sao cần giữ PID ngay sau launch?
- Vì sao cleanup phải kiểm tra `child_pid` trước khi gửi TERM?
- Vì sao chỉ kill child trực tiếp chưa đủ cho một process tree phức tạp?
- Nếu launcher cố ý bàn giao job cho scheduler, trách nhiệm cleanup thuộc ai?

### Bài H — CI cần status từng job

Viết Bash pseudocode chạy hai phép thử độc lập song song, lưu hai PID và `wait` từng PID, trả nonzero nếu bất kỳ job nào lỗi. Vì sao `wait` không đối số rồi in “all succeeded” là không đủ? Khi CI hủy step giữa chừng, script nên có chính sách gì cho các child đang chạy?

### Bài I — PowerShell và phiên kết thúc

Trong PowerShell, so sánh `Start-Job`/`Wait-Job`/`Receive-Job` với `Start-Process -PassThru -Wait`. Khi **PowerShell session đóng**, vì sao không thể mặc định `Start-Job` sẽ tồn tại bền vững? Một process do `Start-Process` tạo có chắc chắn sống sau khi remote session bị hủy không?

### Bài J — CMD và console

Phân biệt:

```bat
echo One & echo Two
start "" /b cmd /d /c "echo Background-ish"
start "" /wait cmd /d /c "exit /b 7"
```

Vì sao ký tự `&` trong CMD không có nghĩa chạy nền? `/b` và `/wait` có ý nghĩa gì, và vì sao `/b` không đồng nghĩa độc lập khỏi console hoặc phiên Windows?

### Bài K — Thiết kế tác vụ sống qua logout

Một phép tính báo cáo dự kiến chạy lâu và phải hoàn tất ngay cả khi người dùng ngắt SSH. Hãy viết bảng quyết định giữa `nohup`, `disown`, `tmux`, `setsid` và scheduler/service manager dựa trên:

- Có cần tương tác terminal sau khi kết nối lại không?
- Có cần auto-restart, health check, retry và log retention không?
- Job có được phép tiếp tục trong chính sách tài khoản/hạ tầng không?
- Kết quả cuối và mã lỗi sẽ được ai lưu?
- Ai quản lý quyền truy cập file/secret và cleanup khi host khởi động lại?

Đề xuất một phương án có owner rõ ràng. Không dùng một “lệnh thần kỳ” để thay mọi yêu cầu vận hành.

**Kết quả cần đạt:** người học hiểu **tác vụ nền không tự bảo đảm sống sau khi shell kết thúc**; phân biệt `exit`/hangup/session-manager shutdown, biết dùng Bash `&`, `$!`, `wait`, `jobs`, `SIGHUP`, `huponexit`, `nohup`, `disown`, `setsid` đúng phạm vi; quản lý stdin/stdout/stderr, status và cleanup; đồng thời chọn job/service manager khi cần độ bền và không nhầm các cơ chế PowerShell/CMD với Bash.
