# exec và thay thế tiến trình trong môi trường Unix

> **Chương:** Tiến trình và tác vụ  
> **Phạm vi:** Hiểu đúng `exec` khi làm việc với shell và tiến trình Unix: thay thế chương trình đang chạy nhưng **không tạo PID mới**; phân biệt `exec` của shell với lời gọi hệ thống thuộc họ `exec`; truyền đối số, biến môi trường, file descriptor và tín hiệu; ứng dụng cho wrapper, launcher, pipeline, job và container. Các ví dụ mặc định dùng POSIX `sh`, phần riêng sẽ chỉ rõ tính năng Bash và đối chiếu PowerShell.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa **tiến trình (process)**, **chương trình (program)**, **PID** và **hình ảnh tiến trình (process image)**.
2. Mô tả `exec` thay thế chương trình của tiến trình đang chạy, không phải khởi tạo một tiến trình con mới.
3. Phân biệt lệnh chạy thông thường, `fork` rồi `exec`, gọi `exec` từ shell script và cách shell triển khai tối ưu có thể thay đổi.
4. Hiểu vì sao lệnh thành công sau `exec command` **không quay về** để chạy dòng tiếp theo trong shell cũ.
5. Dự đoán điều gì được giữ lại, điều gì bị thay đổi: PID/PPID, current directory, environment, argument vector, file descriptors, signal dispositions và biến shell không export.
6. Dùng `exec "$@"` trong wrapper có kiểm tra tham số/đầu vào để chuyển quyền điều khiển sang chương trình đích.
7. Phân biệt `exec command` và `exec >file` **không có command**; hiểu tác động của redirection đối với shell hiện tại.
8. Hiểu lý do dùng `exec` ở entrypoint của dịch vụ/container, nhưng không coi nó là giải pháp cho mọi vấn đề PID 1, signal và zombie.
9. Phân biệt shell POSIX, các tùy chọn mở rộng của Bash và cách gọi process bằng PowerShell.
10. Chạy lab an toàn trong **shell con** để không vô tình thay terminal tương tác.

**Kiến thức đầu vào:** Biết cách chạy lệnh, đường dẫn/PATH, quoting, environment variables, `$?`, stdin/stdout/stderr và script cơ bản. **Cảnh báo trọng tâm:** `exec` thay chính tiến trình shell đang gọi; không thử `exec` trực tiếp trong phiên terminal bạn đang dùng khi chưa hiểu kết quả.

## 2. Bức tranh tổng thể: một PID, hai chương trình kế tiếp

Khi người dùng chạy một chương trình từ shell, có thể xuất hiện một **process con** để thực thi lệnh. Khi shell gọi `exec` để thay chính nó, **process đang tồn tại** được nạp chương trình mới vào thay chỗ chương trình cũ.

~~~text
Trước exec                          Sau exec thành công

PID 4100: shell wrapper             PID 4100: application
  cwd=/app                              cwd=/app
  env={...}                             env={...} (được chọn để truyền)
  fd 0/1/2                              fd 0/1/2 (nếu không bị đóng/đổi)
  code của shell                        code của ứng dụng
         |                                     |
         +---------- exec app ----------------+

Không xuất hiện PID mới chỉ vì exec.
Ứng dụng tiếp quản PID và các tài nguyên được kế thừa của process đó.
~~~

Đây là mô hình khái niệm. PID `4100` chỉ là ví dụ, không phải kết quả thực của một máy cụ thể.

### 2.1. Những từ thường bị nhầm

| Khái niệm | Ý nghĩa |
|---|---|
| **Program** | Tệp thực thi/mã mà hệ điều hành có thể nạp. |
| **Process** | Thực thể chạy do kernel quản lý, có PID, trạng thái và tài nguyên. |
| **PID** | Mã định danh process trong không gian PID phù hợp. Có thể được tái sử dụng sau khi process kết thúc. |
| **PPID** | PID của parent process, khi hệ thống cung cấp thông tin này. |
| **Fork** | Tạo process mới dựa trên process hiện tại; parent và child có PID khác nhau. |
| **Exec** | Nạp chương trình mới để thay process image của **process đang gọi**. |
| **Exit** | Process kết thúc và để lại trạng thái cho parent/waiter theo cơ chế hệ thống. |
| **Job** | Khái niệm quản lý công việc của shell; một job có thể gồm **nhiều process** trong pipeline. |

**Điểm then chốt:** `exec` không đồng nghĩa với `fork`; hai cơ chế thường được dùng cạnh nhau nhưng có tác dụng khác nhau.

### 2.2. Dòng thời gian: chạy lệnh thông thường và exec

~~~text
Terminal shell (PID 100)
    |
    | command_name arg                 hoặc           exec command_name arg
    |
    +--> [thường] tạo child PID 101                  Không tạo child riêng bởi exec
              |                                       |
              +--> nạp command_name                  shell PID 100 được thay bằng command_name
              |                                       |
              +--> child kết thúc                    command_name kết thúc -> PID 100 kết thúc
    |                                                 (không trở lại shell cũ)
    +--> shell tiếp tục sau khi đợi child
~~~

Shell có thể tối ưu một số trường hợp, nên sơ đồ bên trái thể hiện **mô hình thường gặp**, không phải cam kết shell luôn gọi `fork` cho mọi lệnh. Builtin như `cd` thường chạy ngay trong shell, và một số lệnh ngoài ở vị trí cuối có thể được shell tối ưu bằng `exec`.

## 3. Lệnh `exec` trong POSIX sh

### 3.1. Hình thức cơ bản

~~~sh
exec command_name argument1 argument2
~~~

Lệnh builtin `exec` yêu cầu shell **thay chính nó** bằng `command_name` với các đối số đã cung cấp. Nếu thay thế thành công:

- Shell ban đầu không còn tồn tại như một chương trình đang chạy.
- Các câu lệnh nằm **sau** `exec` trong shell đó không được thực hiện.
- Process nhận chương trình mới nhưng **giữ PID** trong cùng không gian PID.
- Caller/parent sẽ quan sát trạng thái cuối của **chương trình mới** khi process kết thúc.

### 3.2. Thử an toàn trong shell con

~~~sh
sh -c '
    printf "%s\n" "before exec"
    exec printf "%s\n" "from replacement program"
    printf "%s\n" "never reached"
'
printf '%s\n' 'caller still running'
~~~

Kết quả dự kiến:

~~~text
before exec
from replacement program
caller still running
~~~

Vì `sh -c` tạo một process shell phục vụ ví dụ, `exec` chỉ thay **shell con** này. Shell tương tác của bạn, là process **cha**, vẫn tồn tại.

### 3.3. Vì sao dòng sau `exec` không chạy?

Khi exec thành công, không có đường trở về code shell cũ. Chương trình mới chạy cho tới khi tự kết thúc hoặc bị kết thúc. Không có bước “quay lại lệnh tiếp theo” như khi shell gọi một process con thông thường.

~~~sh
(
    printf '%s\n' 'A'
    exec printf '%s\n' 'B'
    printf '%s\n' 'C'
)
printf '%s\n' 'D'
~~~

Kết quả:

~~~text
A
B
D
~~~

Dấu `(...)` tạo subshell (một môi trường thực thi con). `exec` thay chương trình của subshell, không thay shell ở bên ngoài cặp ngoặc.

### 3.4. Khi không nên dùng exec

Nếu bạn muốn **chạy xong chương trình rồi tiếp tục công việc trong cùng shell**, không dùng `exec`:

~~~sh
printf '%s\n' 'step one'
printf '%s\n' 'step two'
~~~

Ví dụ này chỉ minh họa tính tuần tự. Trong workflow thực, có thể là `build` rồi `test`, hoặc kiểm tra file rồi phân tích kết quả. Nếu viết `exec build` ở bước đầu, code shell phía sau không có cơ hội chạy sau khi chương trình được thay thế thành công.

## 4. `exec` của shell và họ lời gọi hệ thống `exec*`

### 4.1. Hai tầng khác nhau

| Tầng | Ví dụ | Nhiệm vụ |
|---|---|---|
| Shell builtin | `exec /usr/bin/myprogram arg` | Shell phân tích cú pháp, mở rộng biến/đối số, rồi yêu cầu hệ điều hành thay process. |
| API hệ thống (POSIX/C) | `execve(path, argv, envp)` | Kernel thay process image theo executable, đối số và environment. |
| Thư viện C | `execvp(file, argv)` | Thực hiện tra cứu executable theo quy tắc PATH của API rồi gọi cơ chế exec thích hợp. |
| Khác | `execl`, `execv`, `execlp` | Các biến thể giao diện về cách cung cấp đối số hoặc tìm chương trình. |

Khi nói “gọi exec”, cần biết đang nói về **câu lệnh shell** hay **system call/library function**. Ở cấp C, một lệnh gọi `execve` thành công **không trả về cho caller**; khi thất bại mới trả về và đặt `errno`. Ở cấp shell, thông báo và mã thoát khi exec thất bại còn phụ thuộc quy tắc shell.

### 4.2. `argv` và `envp` là hai tập dữ liệu khác nhau

Ở mức khái niệm:

~~~text
argv = ["myprogram", "--mode", "safe"]
envp = ["PATH=/usr/bin:/bin", "APP_MODE=safe", ...]
~~~

- `argv` là danh sách **đối số** của chương trình, gồm một phần tử quy ước làm `argv[0]`.
- `envp` là danh sách **biến môi trường** mà process mới nhận.
- `cwd`, uid/gid, file descriptors, resource limits và các thuộc tính process khác không được “truyền qua argv”; chúng thuộc trạng thái process theo những quy tắc kế thừa riêng.

### 4.3. Tại sao `fork + exec` thường đi cùng nhau?

Một process cha có thể cần giữ hoạt động để tiếp tục công việc và đợi kết quả của chương trình con:

~~~text
parent process
    |
  fork
    |
    +----> child process (PID mới) ---> exec executable
    |                                      |
    |                                      v
    |                                chạy executable
    |
    +----> parent tiếp tục / wait child
~~~

`fork` tạo child; `exec` chỉ thay **child**. Cách kết hợp này khác việc parent `exec` trực tiếp. Các hệ thống hiện đại còn có thể dùng `posix_spawn` hoặc cơ chế tối ưu khác thay cho chuỗi lệnh gọi đúng theo sơ đồ; điều cần hiểu vẫn là **process nào được tạo và process nào được thay thế**.

## 5. PID, PPID và trạng thái kết thúc khi exec

### 5.1. PID giữ nguyên qua exec thành công

Giả sử chương trình shell trong PID `2050` gọi `exec myapp` thành công:

| Thuộc tính | Trước exec | Sau exec thành công |
|---|---|---|
| PID | `2050` | Vẫn `2050` |
| Chương trình đang chạy | Shell | `myapp` |
| Parent (PPID) | Ví dụ PID `2000` | Vẫn là parent tương ứng, trừ biến đổi do vòng đời process |
| Mã shell phía sau `exec` | Chưa chạy | Không còn nơi để chạy |
| Lệnh `wait` ở parent | Có thể đang chờ PID `2050` | Vẫn đợi PID đó kết thúc |

Nếu parent gọi `wait`, mã kết thúc mà nó nhận là **kết quả khi chương trình mới kết thúc** (hoặc bị signal), không phải một sự kiện “shell exec thành công thì trả 0 ngay”.

### 5.2. `$$` và việc quan sát PID trong shell

Trong nhiều POSIX shell, `$$` mở rộng tới PID của shell. Tuy nhiên trong các ngữ cảnh subshell hoặc tối ưu hóa, cách shell biểu diễn `$$` có thể **không phản ánh process đang thực thi đúng như trực giác**. Vì vậy đừng dùng việc in `$$` trong mọi loại subshell làm phép thử duy nhất để khẳng định PID thực của từng giai đoạn.

Muốn kiểm tra process thật, trên hệ thống hỗ trợ có thể dùng `ps` và các trường PID/PPID/command tương ứng. Cú pháp tùy chọn `ps` khác theo Unix/Linux/macOS, không lấy một output minh họa làm bảo đảm portable.

### 5.3. Exec không tách ứng dụng khỏi terminal hoặc job hiện tại

Do không tạo PID mới:

- Process mới thường vẫn trong **process group** và session tương ứng, trừ khi chương trình có hành động riêng.
- Nó thường vẫn kế thừa stdin/stdout/stderr và những terminal/file descriptor không bị thay/đóng.
- Shell quản lý job bên ngoài có thể tiếp tục theo dõi **chính process đó**.
- `exec` không đồng nghĩa daemonize, tạo session, bỏ terminal hay chạy background.

Nếu mục tiêu là tách daemon khỏi terminal hoặc quản lý một dịch vụ bền vững, hãy dùng service manager/entrypoint phù hợp; không coi mỗi `exec` là một công cụ quản lý tiến trình hoàn chỉnh.

## 6. Đối số, quoting và truyền argv an toàn

### 6.1. Giữ nguyên ranh giới đối số

Trong shell, dấu cách và ký tự đặc biệt có thể làm thay đổi cách tách đối số **trước** khi gọi exec. Ví dụ:

~~~sh
name='Quarterly Report'
sh -c 'printf "argument=<%s>\n" "$1"' sh "$name"
~~~

Kết quả:

~~~text
argument=<Quarterly Report>
~~~

`"$name"` giữ `Quarterly Report` thành **một đối số**. Nếu bỏ dấu quote, shell có thể chia nó thành hai đối số `Quarterly` và `Report`.

### 6.2. `exec "$@"`: mẫu wrapper quan trọng

Trong script shell, `"$@"` mở rộng thành các **đối số vị trí riêng biệt**, giữ đúng ranh giới từng đối số kể cả khoảng trắng hoặc đối số rỗng.

~~~sh
#!/bin/sh
# run-target.sh: wrapper tối giản

if [ "$#" -eq 0 ]; then
    printf 'Usage: %s PROGRAM [ARG...]\n' "$0" >&2
    exit 2
fi

exec "$@"
~~~

Nếu chạy bằng:

~~~sh
sh ./run-target.sh /bin/echo 'hello world'
~~~

wrapper chuyển quyền điều khiển sang `/bin/echo` với đúng một argument `hello world`. Với script sản xuất, nên giới hạn/kiểm tra command được phép chạy, không chấp nhận tùy ý executable do input không đáng tin nếu wrapper có quyền cao.

### 6.3. Vì sao `exec $*` và `exec $` không nên dùng

~~~sh
# Không dùng khi cần giữ nguyên từng argument:
# exec $*
# exec $@
~~~

Khi không quote, word splitting và pathname expansion có thể làm thay đổi số/giá trị đối số. Các cách gộp chuỗi rồi chạy qua `sh -c` hoặc `eval` còn có nguy cơ biến dữ liệu thành cú pháp shell.

**Quy tắc:** Với wrapper nhận positional arguments, dùng `exec "$@"`. Nếu cần gọi executable cố định rồi thêm đối số, viết ví dụ `exec /path/to/program --mode safe "$@"` với các tùy chọn đã xác định và được chương trình đích hỗ trợ.

### 6.4. Ký tự bắt đầu bằng dấu trừ và chương trình đích

Ngay cả khi shell giữ đúng đối số, chính chương trình nhận có thể diễn giải `-x` hoặc `--help` như option. Dùng `--` làm dấu kết thúc option **nếu ứng dụng đích hỗ trợ**, hoặc truyền đường dẫn theo dạng không mơ hồ. Không giả định mọi chương trình Unix đều hỗ trợ `--` giống nhau.

## 7. PATH và lựa chọn executable

`exec` của shell vẫn phải xác định chương trình cần nạp. Nếu cung cấp tên không chứa `/` như `myapp`, shell có thể tra cứu theo quy tắc `PATH` và cơ chế nhận diện command của nó. Nếu cung cấp đường dẫn cụ thể, tránh được việc tra cứu executable theo các thư mục tùy ý trong PATH.

### 7.1. Ví dụ dùng command có đường dẫn rõ ràng

~~~sh
sh -c '
    printf "%s\n" "starting"
    exec /bin/sh -c '"'"'printf "%s\n" "replaced shell is running"'"'"'
    printf "%s\n" "unreachable"
'
~~~

Ví dụ giả định hệ thống Unix có `/bin/sh`. Shell con thứ nhất in `starting`, rồi bị thay bằng shell `/bin/sh` thứ hai; dòng `unreachable` trong shell con thứ nhất không được chạy.

### 7.2. PATH có thể là bề mặt rủi ro

Nếu `PATH` bị thay để ưu tiên thư mục không đáng tin, một tên lệnh ngắn có thể tìm tới executable không mong muốn:

~~~sh
# Dành cho minh họa lý thuyết, không thay PATH của terminal:
# PATH=/untrusted/bin:/usr/bin:/bin
# exec myapp
~~~

Với launcher có quyền hoặc công việc nhạy cảm, nên xác định **đường dẫn tuyệt đối**, xác thực file/owner/quyền theo chính sách và dùng môi trường được kiểm soát. `exec` không tự bảo vệ khỏi PATH hijacking.

### 7.3. File executable và quyền chạy

Một file có nội dung chương trình nhưng không đủ quyền thực thi, hoặc một đường dẫn là thư mục/symlink hỏng, có thể khiến exec thất bại. Các mã `126` và `127` thường lần lượt gắn với **tìm được nhưng không thực thi được** và **không tìm được command** theo quy tắc shell; thông báo/mã cụ thể còn phụ thuộc shell và chương trình.

Không chỉ dùng `[ -x "$program" ]` như bảo đảm; quyền và trạng thái filesystem có thể thay đổi giữa kiểm tra và exec (TOCTOU), và việc nạp executable thực tế còn chịu ảnh hưởng của loader, định dạng file, mount, interpreter và chính sách hệ thống.

### 7.4. Shebang và interpreter

Một script có dòng:

~~~sh
#!/bin/sh
printf '%s\n' 'hello from script'
~~~

Khi được thực thi như file có quyền execute và kernel hỗ trợ shebang, chương trình interpreter được chọn theo dòng `#!`. Cơ chế chi tiết của shebang có tính nền tảng/hệ điều hành; không đồng nhất “exec script” với “kernel nạp script như mã máy”.

Không tự động tin rằng `#!/usr/bin/env bash` tồn tại trên mọi Unix, hoặc rằng PATH/biến môi trường tại runtime luôn giống terminal phát triển. Chọn interpreter có mặt trong môi trường đích và thử đúng cách deploy.

## 8. Biến môi trường được kế thừa, biến shell không export thì không

Khi exec thay chương trình của process, chương trình mới nhận **environment** đã được chuẩn bị để truyền. Không phải mọi biến nằm trong shell trước exec đều tự biến thành environment variable.

### 8.1. Phân biệt shell variable và exported variable

~~~sh
sh -c '
    unset PRIVATE_VALUE
    PRIVATE_VALUE="only in shell"
    export APP_MODE="training"

    exec sh -c '"'"'
        printf "APP_MODE=%s\n" "$APP_MODE"
        printf "PRIVATE_VALUE=<%s>\n" "$${PRIVATE_VALUE-}"
    '"'"'
'
~~~

Kết quả dự kiến:

~~~text
APP_MODE=training
PRIVATE_VALUE=<>
~~~

`APP_MODE` đã được đánh dấu export nên shell mới nhận trong environment. `PRIVATE_VALUE` chỉ là biến của shell cũ, không được truyền vào environment. Cú pháp `${PRIVATE_VALUE-}` bảo đảm biến chưa đặt mở rộng thành chuỗi rỗng.

**Không hiểu nhầm:** `exec` không “xóa tất cả environment”. Những biến đã export được truyền theo quy tắc environment của lệnh. Nhưng chính chương trình mới có thể sửa hoặc lọc environment của nó.

### 8.2. Biến chỉ áp dụng cho một lệnh

Trong POSIX shell, có thể cung cấp biến môi trường riêng cho command mà không cần export biến đó vĩnh viễn trong shell cha:

~~~sh
sh -c '
    APP_MODE=training exec sh -c '"'"'printf "mode=%s\n" "$APP_MODE"'"'"'
'
~~~

Kết quả:

~~~text
mode=training
~~~

Đây là mẫu truyền environment khi exec; giá trị `APP_MODE` chỉ thuộc ngữ cảnh command được gọi, không tự cập nhật terminal cha.

### 8.3. Khi cần môi trường “sạch”

Nếu launcher phải kiểm soát chặt environment, có thể dùng công cụ `env` hỗ trợ môi trường rỗng ở các hệ thống phù hợp (thường dùng `env -i`, không mặc định là tính năng portable trên mọi nơi):

~~~sh
# Ví dụ khái niệm, đòi hỏi env hỗ trợ -i:
# exec env -i PATH=/usr/bin:/bin APP_MODE=training /path/to/program
~~~

Thao tác làm sạch environment có thể loại bỏ những biến mà application cần (locale, HOME, SSL configuration, credential provider). Chỉ dùng khi đã lập danh sách tối thiểu, kiểm thử và bảo đảm không vô tình xóa cấu hình bảo mật cần thiết.

### 8.4. Các tài nguyên khác thường được kế thừa

Ngoài environment, nhiều trạng thái process thường được giữ qua exec theo quy tắc hệ thống: current working directory, file mode creation mask (`umask`), resource limits, process group/session, user/group credentials (trừ các thay đổi có chủ đích bởi executable/cơ chế bảo mật), và các file descriptors không mang cờ close-on-exec.

**Không** giả định rằng mọi thuộc tính đều giữ nguyên: bộ nhớ tiến trình, code/data, các signal handler được cài riêng, các thread khác và nhiều trạng thái liên quan đến image cũ bị thay đổi/đặt lại. Chi tiết chính xác thuộc hợp đồng POSIX/kernel và thư viện.

## 9. Redirection với exec: hai hành vi hoàn toàn khác nhau

### 9.1. `exec command >file`: thay process và cấu hình stdout của chương trình mới

~~~sh
sh -c '
    exec sh -c '"'"'printf "%s\n" "saved output"'"'"' > "./demo-output.txt"
'
~~~

Chương trình mới ghi stdout vào `./demo-output.txt`, thay vì terminal. **File được tạo/ghi đè** bởi redirection trước exec; chỉ thử trong thư mục lab mới được tạo hoặc với file bạn đã kiểm tra.

### 9.2. `exec >file` không có command: shell vẫn sống

Nếu `exec` **không có tên lệnh**, phần redirection được áp dụng **trên shell hiện tại**:

~~~sh
sh -c '
    exec > "./demo-log.txt"
    printf "%s\n" "line one"
    printf "%s\n" "line two"
'
~~~

Trong ví dụ này không có process image mới được nạp tại dòng `exec >`; shell vẫn chạy và hai lệnh `printf` ghi vào file.

| Câu lệnh | Ảnh hưởng |
|---|---|
| `exec myapp` | Thay chương trình hiện tại bằng `myapp`. |
| `exec myapp >out.log` | Thay chương trình và chuyển stdout của nó vào file. |
| `exec >out.log` | Giữ shell hiện tại nhưng chuyển stdout của **shell và lệnh sau** vào file. |
| `exec 2>errors.log` | Giữ shell hiện tại, chuyển stderr của shell sang file. |
| `exec 3<config.txt` | Giữ shell hiện tại, mở file để đọc qua descriptor 3. |

Mọi redirection ghi vào file có thể làm **trống file cũ** với `>`. Không dùng mẫu này trực tiếp trên file thực mà chưa kiểm tra path và kế hoạch ghi đè.

### 9.3. Thứ tự redirection quyết định kết quả

~~~sh
sh -c '
    exec > "./combined.log" 2>&1
    printf "%s\n" "stdout message"
    printf "%s\n" "stderr message" >&2
'
~~~

Ở đây shell mở `combined.log` làm stdout, sau đó `2>&1` khiến stderr trỏ tới cùng điểm đích như stdout ở thời điểm đó. Cả hai thông điệp được ghi vào file lab.

Đảo thứ tự thành `exec 2>&1 >combined.log` không có cùng nghĩa: stderr được nối với **stdout cũ** trước, rồi stdout mới được chuyển sang file. Nhìn vào kết quả ngoài terminal dễ nhầm nếu bỏ qua thứ tự.

### 9.4. Lưu và khôi phục stdout trong cùng shell

Trong POSIX sh, có thể dùng descriptor bổ sung:

~~~sh
sh -c '
    exec 3>&1
    exec > "./temporary-stdout.log"
    printf "%s\n" "goes to file"
    exec 1>&3
    exec 3>&-
    printf "%s\n" "goes to original stdout"
'
~~~

`3>&1` sao chép tham chiếu stdout hiện tại sang descriptor 3; `1>&3` khôi phục stdout; `3>&-` đóng descriptor 3. **Đường dẫn file phải thuộc workspace riêng** vì `>` có thể ghi đè file.

Đây là kỹ thuật quản lý fd, không phải phép thay chương trình. Nếu shell bị kết thúc trước đoạn restore, stdout sẽ không “tự động” quay lại terminal cũ trong process đó.

## 10. File descriptors kế thừa và cờ close-on-exec

### 10.1. Từ file descriptor đến tài nguyên đang mở

Một process có bảng **file descriptor (fd)** trỏ đến các mô tả file đang mở, socket, pipe và những đối tượng I/O tương ứng:

~~~text
Process PID 300                       Process PID 300 sau exec
  fd 0 ---> stdin                       fd 0 ---> stdin
  fd 1 ---> output.log                  fd 1 ---> output.log
  fd 2 ---> stderr                      fd 2 ---> stderr
  fd 3 ---> config.txt                  fd 3 ---> config.txt (nếu không CLOEXEC)
  fd 4 ---> socket                      fd 4 ---> (đóng nếu có CLOEXEC)

    exec program ----> process image mới, nhưng fd mở vẫn theo quy tắc kế thừa
~~~

`exec` không tự động đóng mọi fd. Những descriptor **không được đánh dấu close-on-exec** có thể tồn tại trong chương trình mới, giữ cả con trỏ vị trí file hoặc các socket/pipe đang dùng theo cơ chế open file description của Unix.

### 10.2. `FD_CLOEXEC` là gì?

Ở mức API POSIX, cờ `FD_CLOEXEC` trên một file descriptor yêu cầu kernel **đóng descriptor đó khi exec thành công**. Chương trình C có thể cấu hình qua `fcntl`; nhiều API mở fd hiện đại có dạng atomic close-on-exec để tránh race giữa các thread.

Đây là cờ **của descriptor**, không phải quyền đọc/ghi của file. Shell thường có các file descriptor nội bộ phục vụ redirection, pipeline và job control; không tự giả định một descriptor mở bằng `exec 3<...` sẽ được đóng hay giữ ở mọi shell, nếu tài liệu triển khai không xác nhận.

### 10.3. Tại sao kế thừa fd có thể nguy hiểm?

Nếu wrapper vô tình mở một credential file, socket quản trị hoặc fd giữ lock, chương trình thay thế có thể thừa hưởng quyền truy cập tài nguyên không cần thiết. Hệ quả có thể là:

- Rò rỉ dữ liệu hoặc khả năng truy cập qua fd không mong muốn.
- Pipe không nhận EOF vì vẫn còn đầu ghi được giữ mở.
- Lock hoặc resource được giữ lâu hơn dự tính.
- File bị ghi ở offset không mong muốn do open file description được chia sẻ.

**Quy tắc:** Hạn chế fd mở trước exec; đóng hoặc đặt close-on-exec cho descriptor không cần thiết, và kiểm thử cách ứng dụng đích xử lý stdin/stdout/stderr.

### 10.4. Redirection vẫn có thể ảnh hưởng chương trình mới

~~~sh
sh -c '
    exec sh -c '"'"'printf "%s\n" "hello via stderr" >&2'"'"' 2>&1
'
~~~

Chương trình mới được nạp sau khi redirection áp dụng; thông điệp stderr được chuyển tới nơi stdout đang trỏ. Điều này minh họa rằng việc nạp chương trình mới **không đồng nghĩa tạo bộ stdin/stdout/stderr hoàn toàn mới**.

## 11. Signal, trap và process group sau exec

### 11.1. Exec không “chuyển tiếp” signal; nó loại bỏ lớp process trung gian

Giả sử một wrapper khởi chạy child rồi đứng đợi, giữa supervisor và ứng dụng có thể tồn tại một **process wrapper** cần xử lý tín hiệu. Nếu wrapper gọi `exec app` thành công, process wrapper không còn chương trình shell riêng; ứng dụng **tiếp quản cùng PID**.

~~~text
Không exec:                         Có exec:
Supervisor                          Supervisor
    |                                   |
Wrapper PID 20                     Application PID 20
    |
Application PID 21
~~~

Với exec, không có PID 21 chỉ do bước chạy ứng dụng. Signal gửi trực tiếp đến PID 20 sẽ đến **ứng dụng mới**. Nhưng việc terminal gửi signal theo process group, supervisor dùng chính sách nào và ứng dụng xử lý signal ra sao vẫn phải được phân tích riêng.

### 11.2. Điều gì xảy ra với signal handlers?

Khi exec thành công:

- Những signal disposition được đặt bằng **custom handler** trong chương trình cũ thường được đặt lại về default theo quy tắc POSIX.
- Những signal đang được **ignore** thường tiếp tục được ignore, với một số điểm tùy chuẩn/hệ thống (chẳng hạn cách xử lý `SIGCHLD` cần xem môi trường).
- Signal mask của process có những quy tắc kế thừa riêng và có thể vẫn giữ tín hiệu bị chặn.
- Shell trap của wrapper **không tiếp tục chạy như code shell** trong ứng dụng mới.

Vì vậy nếu wrapper đăng ký `trap 'cleanup' EXIT`, rồi `exec app` thành công, **không nên mong đợi** trap đó chạy khi `app` kết thúc; shell wrapper đã bị thay.

### 11.3. Cleanup trước hay sau exec?

Nếu công việc bắt buộc phải thực hiện cleanup **sau khi ứng dụng kết thúc**, có thể cần một wrapper còn sống để đợi child và xử lý trạng thái. Điều đó là lựa chọn kiến trúc **khác với exec**:

| Yêu cầu | Gợi ý |
|---|---|
| Ứng dụng nhận PID của wrapper và signal trực tiếp | `exec app` có thể phù hợp. |
| Wrapper cần dọn/thu thập kết quả **sau khi app thoát** | Không thay wrapper bằng exec; chạy child, `wait` và cleanup rõ ràng. |
| Cần cả signal forwarding, timeout và cleanup | Dùng process supervisor phù hợp, không trông chờ một dòng `exec` giải quyết hết. |
| Cần dọn tài nguyên **trước** khi chuyển điều khiển | Hoàn thành cleanup rồi mới gọi `exec`. |

### 11.4. Không dùng exec như lệnh tắt process

`exec` không gửi SIGTERM, không dừng job khác và không kết thúc tất cả child do wrapper đã tạo. Nếu có tiến trình con còn sống, chúng tiếp tục tồn tại theo quan hệ process/nhóm và chính sách hệ thống. Muốn quản lý toàn bộ cây process phải dùng quy trình signal/wait/supervision riêng.

## 12. Exec trong subshell, function, pipeline và background job

### 12.1. Trong function: thay **shell hiện tại**, không chỉ thoát function

~~~sh
(
    launch() {
        printf '%s\n' 'inside function'
        exec sh -c 'printf "%s\n" "replacement launched"'
        printf '%s\n' 'not reached'
    }

    launch
    printf '%s\n' 'not reached in subshell'
)
printf '%s\n' 'outer caller survives'
~~~

Kết quả:

~~~text
inside function
replacement launched
outer caller survives
~~~

Gọi `exec` trong function **không** tương đương `return`. Nó thay chương trình của toàn process shell nơi function đang chạy. Ở đây dấu `(...)` bảo vệ terminal cha.

### 12.2. Trong subshell: chỉ thay process subshell

~~~sh
(
    printf '%s\n' 'child before'
    exec sh -c 'printf "%s\n" "child replacement"'
)
printf '%s\n' 'parent after'
~~~

Kết quả:

~~~text
child before
child replacement
parent after
~~~

Từ parent, đây là một công việc con kết thúc. Bên trong subshell, chương trình trước đó đã được thay bằng chương trình mới.

### 12.3. Trong pipeline: không giả định mọi đoạn chạy trong cùng shell

~~~sh
printf '%s\n' alpha beta | sh -c '
    exec grep alpha
'
~~~

Ở đây `sh -c` là một thành phần pipeline; `exec grep alpha` thay **thành phần đó**, không thay terminal shell của người dùng. Các shell có thể tổ chức thành phần pipeline trong process/subshell khác nhau; không dùng exec trong pipeline để suy rằng một biến shell ở bước trước sẽ sửa biến của caller.

### 12.4. Chạy nền và job control

~~~sh
(
    exec sh -c 'printf "%s\n" "background example"'
) &
job_pid=$!
wait "$job_pid"
printf 'job completed with status=%s\n' "$?"
~~~

Ví dụ chỉ in một dòng; `&` đặt công việc trong background, `$!` cung cấp PID liên quan đến job gần nhất theo quy tắc shell. `wait` đợi công việc đó kết thúc.

**Phân biệt rõ:**

- `&`: thay đổi cách shell khởi chạy/quản lý job.
- `exec`: thay thế process đang thực thi khi gọi.
- `wait`: đợi child/job và lấy trạng thái.
- `jobs`, `fg`, `bg`: tính năng quản lý job của shell tương tác, không phải API của exec.

Không tự giả định `$!` luôn bằng “PID chương trình cuối cùng” trong mọi pipeline/background tùy shell; hãy kiểm tra mô hình process cụ thể nếu automation phụ thuộc đúng PID.

## 13. Exec trong service launcher và container entrypoint

### 13.1. Bài toán wrapper làm process trung gian

Một script entrypoint thường cần chuẩn bị cấu hình rồi chạy chương trình chính:

~~~sh
#!/bin/sh
# Mẫu kiến trúc: ứng dụng đích phải tồn tại ở hệ thống thực.

if [ -z "${APP_MODE-}" ]; then
    APP_MODE=production
fi
export APP_MODE

# Ở đây có thể validate config, kiểm tra input và tạo thư mục riêng.
exec /opt/example/bin/service --mode "$APP_MODE"
~~~

Nếu wrapper không cần làm việc sau khi service thoát, `exec` giúp tránh để một shell không cần thiết đứng giữa supervisor và service. **Đường dẫn `/opt/example/bin/service` chỉ là placeholder kiến trúc**, không phải command người học có sẵn để chạy.

### 13.2. Vì sao PID 1 đặc biệt trong container Linux?

Trong một PID namespace Linux, process có PID 1 thường nhận trách nhiệm đặc biệt khi các process con kết thúc, và cách kernel xử lý một số signal với PID 1 khác process bình thường. Nếu shell là PID 1 rồi gọi `exec service`:

- Service **tiếp quản PID 1** trong namespace đó nếu exec thành công.
- Không còn shell wrapper đứng giữa process manager của container và service.
- Nhưng service phải **tự xử lý signal và vòng đời child** phù hợp hoặc dựa vào init/supervisor nhẹ được thiết kế cho việc này.

`exec` **không** tự sửa lỗi zombie, không biến ứng dụng thành init đầy đủ, và không buộc app xử lý SIGTERM đúng. Nếu service tạo child mà không reap/wait, cần thiết kế hoặc một init process thích hợp.

### 13.3. Hai hình thức ENTRYPOINT dễ nhầm

Ví dụ Dockerfile (dùng để đọc, không yêu cầu chạy container):

~~~dockerfile
# Exec form: Docker chạy binary trực tiếp, không cần shell để thay thế.
ENTRYPOINT ["/opt/example/bin/service", "--foreground"]
~~~

Nếu entrypoint cần shell script:

~~~dockerfile
ENTRYPOINT ["/bin/sh", "/opt/example/entrypoint.sh"]
~~~

Và `entrypoint.sh` kết thúc bằng:

~~~sh
exec /opt/example/bin/service --foreground
~~~

Trong trường hợp thứ hai, `exec` là điều người viết **shell script** gọi để nhường PID cho chương trình cuối. Đừng hiểu nhầm Dockerfile **exec form** chính là lệnh `exec` của shell; đó là hai tầng giao diện khác nhau.

### 13.4. Khi nào không exec ngay?

Nếu entrypoint phải quản lý nhiều tiến trình, đợi tất cả child, thu thập exit status của từng child hoặc thực hiện hậu xử lý sau khi ứng dụng dừng, một dòng `exec` đơn giản có thể **không đáp ứng yêu cầu**. Nên dùng init/supervisor thích hợp hoặc kiến trúc tách dịch vụ, thay vì cố giữ shell bọc app mà không xử lý signal và wait đúng.

## 14. Wrapper an toàn: kiểm tra trước, rồi exec đúng một lần

### 14.1. Nguyên tắc launcher tối thiểu

Một wrapper tốt nên:

1. Validate tham số và biến môi trường **trước** khi gọi exec.
2. Chuẩn bị CWD, đường dẫn và file descriptor cần thiết.
3. Giới hạn executable được phép; không ghép dữ liệu người dùng thành lệnh shell.
4. Báo lỗi với status nonzero khi thiếu đầu vào bắt buộc.
5. Chỉ gọi `exec` khi không còn công việc phải làm **sau** ứng dụng đích.

### 14.2. Ví dụ shell script có executable cố định

~~~sh
#!/bin/sh
# safe-launcher.sh: Ví dụ khung launcher cho /bin/sh.

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s MODE\n' "$0" >&2
    exit 2
fi

case $1 in
    preview|check)
        mode=$1
        ;;
    *)
        printf '%s\n' 'ERROR: MODE must be preview or check' >&2
        exit 2
        ;;
esac

APP_MODE=$mode
export APP_MODE
exec /bin/sh -c 'printf "launched with APP_MODE=%s\n" "$APP_MODE"'
~~~

Ví dụ dùng `/bin/sh` thật làm **chương trình thay thế** (để lab không cần cài ứng dụng khác). Wrapper không gọi `eval`, không nhận command tùy ý và không chạy chuỗi input như code.

### 14.3. Cách gọi an toàn

Nếu lưu file trên ở thư mục lab:

~~~sh
sh ./safe-launcher.sh preview
sh ./safe-launcher.sh check
~~~

Mỗi lần gọi khởi tạo **một shell con** qua `sh script`. Trong process con, `exec` nạp chương trình `/bin/sh` tiếp theo. Terminal cha vẫn sống.

### 14.4. Vì sao không dùng `eval` trong wrapper?

~~~sh
# Mẫu không an toàn nếu dữ liệu đầu vào không đáng tin:
# eval "exec $user_supplied_command"
~~~

`eval` bắt shell **phân tích lại** chuỗi như source code. Ký tự đặc biệt từ người dùng có thể thay đổi cú pháp thực thi. Thay vào đó, chọn executable đã được kiểm soát và giữ tham số thành **các argument riêng biệt** qua `"$@"`.

### 14.5. Không tự thêm `exec` vào mọi script

Một script như:

~~~sh
# Pseudocode; ba tên bên dưới là hàm đại diện, không chạy trực tiếp:
validate_input
run_task
write_summary
~~~

có ba bước và cần tiếp tục sau `run_task`. Nếu thay `run_task` bằng `exec run_task`, bước `write_summary` sẽ không chạy sau khi exec thành công. Muốn ghi tổng kết sau tác vụ, giữ shell wrapper sống hoặc giao trách nhiệm đó cho process khác.

## 15. POSIX sh và Bash: những khác biệt cần nhận diện

### 15.1. Cú pháp portable

POSIX shell hỗ trợ ý tưởng `exec command [arg...]` và redirection với `exec` không có command. Đối với script `#!/bin/sh`, hãy chỉ dùng cú pháp đã được POSIX/target shell hỗ trợ:

~~~sh
#!/bin/sh
if [ "$#" -lt 1 ]; then
    printf '%s\n' 'ERROR: missing program' >&2
    exit 2
fi
exec "$@"
~~~

Lưu ý mẫu nhận executable từ đối số vẫn cần kiểm soát **độ tin cậy của caller**, vì nó có thể chạy một chương trình khác với dự kiến.

### 15.2. Bash có tùy chọn riêng của builtin exec

Trong Bash, `help exec` sẽ mô tả một số tùy chọn mở rộng, ví dụ:

| Bash extension | Tác dụng khái quát | Có portable POSIX sh không? |
|---|---|---|
| `exec -c command` | Chạy command với environment rỗng theo ngữ nghĩa Bash. | Không. |
| `exec -a name command` | Đặt giá trị truyền làm `argv[0]`, không đổi PID hoặc executable thực. | Không. |
| `exec -l command` | Tạo cách gọi với argv[0] đánh dấu dạng login shell theo quy tắc Bash. | Không. |
| `shopt -s execfail` | Điều chỉnh hành vi Bash **không tương tác** khi exec thất bại. | Không. |

Đừng lấy `exec -a custom-name` làm bảo đảm thay **tên process** trong tất cả công cụ quan sát: `argv[0]` chỉ là một phần dữ liệu caller truyền cho chương trình; kernel, `ps`, process title và executable path có những cơ chế riêng.

### 15.3. Bash `execfail` không giúp exec thành công quay lại

`execfail` chỉ ảnh hưởng xử lý **thất bại** của builtin exec trong các ngữ cảnh Bash thích hợp. Khi exec **thành công**, code Bash phía sau vẫn không bao giờ được chạy, bất kể option này.

### 15.4. Không nhầm exec với source hoặc dot

| Lệnh | Có thay process image không? | Hệ quả |
|---|---|---|
| `. ./config.sh` / Bash `source ./config.sh` | Không | Thực thi nội dung file trong môi trường shell gọi, có thể sửa biến/CWD. |
| `sh ./script.sh` | Không thay shell cha | Chạy script trong process con, shell cha có thể tiếp tục. |
| `exec ./program` | Có khi thành công | Thay process shell gọi bằng chương trình đích. |
| `( commands )` | Tạo subshell context | Các thay đổi chỉ trong subshell, exec ở đó không thay parent. |

**Cực kỳ thận trọng:** Nếu một file **được source** chứa `exec myapp`, lệnh đó có thể thay **shell đang source**, kể cả shell tương tác. Luôn xem nội dung script đáng tin trước khi source.

## 16. PowerShell: tương đương mục tiêu, không có cùng cú pháp shell builtin

PowerShell chạy chương trình native, truyền tham số và có thể dùng đối tượng Process của .NET, nhưng **không có builtin `exec` giống POSIX sh** để trực tiếp thay image của process PowerShell đang chạy.

### 16.1. Gọi chương trình ngoài bằng `&`

~~~powershell
& pwsh -NoProfile -Command 'Write-Output "child output"'
Write-Output 'PowerShell caller continues'
~~~

Kết quả dự kiến ở hệ thống có `pwsh`:

~~~text
child output
PowerShell caller continues
~~~

Khi gọi `pwsh` như một native child, process PowerShell cha vẫn tiếp tục sau khi child kết thúc. Đây **không phải exec replacement**. Ở Windows PowerShell 5.1, `pwsh` có thể chưa cài; nếu cần ví dụ tương tự phải chọn executable có mặt trong môi trường.

### 16.2. Đọc status sau process ngoài

~~~powershell
# Mẫu: chạy executable native có thật rồi chụp mã ngay.
# & $program @arguments
# $code = $LASTEXITCODE
# if ($code -ne 0) {
#     throw "Child program failed with code $code"
# }
~~~

`$LASTEXITCODE` trong PowerShell ghi mã thoát của native executable/script phù hợp; chạy một cmdlet mới có thể không cập nhật giá trị này. Tránh chuyển nguyên `$?` kiểu Bash sang PowerShell: ở PowerShell `$?` là Boolean trạng thái gần nhất, không phải số exit status theo POSIX.

### 16.3. Khi không cần wrapper PowerShell nữa

Nếu mục tiêu chỉ là gọi chương trình chính của một dịch vụ, cấu hình **service manager/launcher** chạy thẳng executable, thay vì giả lập `exec` bằng `Start-Process` rồi thoát PowerShell. `Start-Process` tạo **process mới**, không thay PID của PowerShell; `-Wait` và `-PassThru` hỗ trợ theo dõi nhưng không làm nó tương đương exec.

### 16.4. So sánh nhanh

| Mục tiêu | POSIX sh/Bash | PowerShell |
|---|---|---|
| Chạy child rồi tiếp tục | `command arg` | `& program arg` |
| Thay shell đang chạy bằng chương trình khác | `exec command arg` | Không có builtin tương đương trực tiếp. |
| Chạy không thông qua shell wrapper | `exec command` từ wrapper | Cấu hình launcher/service chạy executable trực tiếp. |
| Kiểm tra status native | `$?` ngay sau command | `$LASTEXITCODE` ngay sau command |
| Redirection tồn tại sau khi đổi command | `exec >file` tác động tới shell hiện tại | Redirection PowerShell có ngữ nghĩa riêng; không có cú pháp exec tương ứng. |
| Đợi child | `wait` với child/job tương ứng | `Start-Process -Wait` hoặc cơ chế đợi tương ứng. |

**Không dịch máy móc** `exec "$@"` thành `Start-Process`. Hãy nêu rõ mục tiêu cần là thay PID, chạy và đợi, không đợi, hay quản lý nhiều child; sau đó chọn công cụ của nền tảng.

## 17. Lỗi khi exec và cách báo trạng thái trung thực

### 17.1. Exec thành công không trả về

~~~sh
sh -c '
    exec sh -c '"'"'printf "%s\n" "new program"; exit 7'"'"'
    printf "%s\n" "old shell resumed"
'
rc=$?
printf 'caller saw exit=%s\n' "$rc"
~~~

Kết quả:

~~~text
new program
caller saw exit=7
~~~

Shell cha quan sát mã `7` do **chương trình thay thế** trả về. Việc exec nạp thành công không đồng nghĩa “lệnh wrapper thành công 0”; trạng thái cuối vẫn phải phản ánh kết quả chương trình đích.

### 17.2. Exec thất bại thì có thể không đến được code xử lý phía sau

Ví dụ thử trong shell con:

~~~sh
sh -c '
    exec ./program-that-does-not-exist
    printf "%s\n" "might not run after exec failure"
'
rc=$?
printf 'child exited with status=%s\n' "$rc"
~~~

Trên các POSIX shell thông thường, việc không tìm thấy command có thể dẫn tới status `127` và thông báo trên stderr. Shell **không tương tác** có thể thoát ngay khi exec thất bại vì `exec` là special builtin; đừng thiết kế logic phụ thuộc dòng phía sau exec luôn chạy.

**Điểm cần nhớ:** Gọi một command không tồn tại theo cách thông thường có thể cho phép shell tiếp tục sau status nonzero; nhưng builtin `exec` có quy tắc đặc biệt. Hãy xử lý các lỗi tiền điều kiện **trước exec** và để caller nhận mã khác 0 nếu không thể nạp chương trình.

### 17.3. Phân biệt lỗi tìm command, lỗi quyền và lỗi loader

| Tình huống | Biểu hiện thường gặp | Cách tiếp cận |
|---|---|---|
| Tên command không tồn tại trong PATH | Thường status `127` | Xem PATH và vị trí executable, không tự sửa PATH toàn cục để “thử”. |
| File tìm thấy nhưng không thể exec | Thường status `126` | Kiểm tra quyền, loại file, mount, interpreter/loader. |
| Shebang trỏ đến interpreter không tồn tại | Có thể báo không tìm thấy dù file script có thật | Kiểm tra đường dẫn interpreter và môi trường đích. |
| File đang được dùng/không đúng định dạng | Mã và thông báo tùy hệ thống | Kiểm tra loại executable và hợp đồng của hệ điều hành. |
| Chương trình nạp được rồi tự trả nonzero | Caller thấy status của **chương trình mới** | Điều tra lỗi ứng dụng, không coi là thất bại của syscall exec. |

Mã `126` / `127` là quy ước shell phổ biến, không phải chẩn đoán đầy đủ. Không lấy một status làm bằng chứng duy nhất cho nguyên nhân, đặc biệt khi loader, interpreter và filesystem có thể tham gia.

### 17.4. Kiểm tra trước exec giúp báo lỗi dễ hiểu nhưng không bảo đảm

~~~sh
#!/bin/sh
target='/usr/local/bin/myapp'

if [ ! -f "$target" ]; then
    printf '%s\n' 'ERROR: application binary is missing' >&2
    exit 127
fi

if [ ! -x "$target" ]; then
    printf '%s\n' 'ERROR: application is not executable' >&2
    exit 126
fi

exec "$target"
~~~

Đây là **mẫu để nghiên cứu**, không chạy nếu không có `myapp` ở đường dẫn minh họa. Kiểm tra ban đầu giúp chẩn đoán, nhưng trạng thái file và quyền có thể đổi giữa lúc test và lúc exec; code sau exec không phải fallback tin cậy trên mọi shell.

### 17.5. Mã thoát và CI

Trong một pipeline CI:

1. Wrapper bắt đầu thành công, chuẩn bị môi trường.
2. Wrapper gọi `exec app`.
3. Ứng dụng trả `0` hoặc nonzero.
4. CI nhận status của **process hiện tại**, giờ đang chạy chương trình mới.

Vì vậy, `exec` giúp trạng thái của app không bị che bởi một wrapper chỉ in log xong trả `0`. Nhưng nếu ứng dụng tự báo `0` dù công việc chưa đúng, `exec` không thể tự sửa hợp đồng mã thoát đó.

### 17.6. Log, secret và đường dẫn

Đừng in toàn bộ environment hoặc command-line chứa secret chỉ để chứng minh exec thành công. Các argument dòng lệnh có thể xuất hiện trong công cụ quản lý process/log tùy hệ thống; môi trường cũng có thể bị đọc bởi những bên có quyền. Ưu tiên API secret hoặc phương thức truyền phù hợp, và log **tên bước/mã lỗi** thay vì giá trị nhạy cảm.

## 18. Lab POSIX sh: PID không đổi, argv và exit code được truyền

**Mục tiêu:** Quan sát shell wrapper bị thay bằng một chương trình mới trong **cùng process**, đối số chứa khoảng trắng không bị tách, biến export được kế thừa và caller nhận được mã thoát từ chương trình mới.

**An toàn:** Lab chỉ tạo thư mục `exec-process-lab` và hai file văn bản bên trong workspace bạn đang làm việc. Không thay terminal tương tác vì wrapper luôn được gọi qua `sh ./replacer.sh`. Bảo đảm chưa có thư mục cùng tên; nếu có, chọn workspace khác thay vì xóa dữ liệu cũ.

### 18.1. Tạo wrapper và thực hiện hai trường hợp

~~~sh
(
    if [ -e './exec-process-lab' ]; then
        printf '%s\n' 'ERROR: exec-process-lab already exists' >&2
        exit 1
    fi

    mkdir './exec-process-lab' || exit 1
    cd './exec-process-lab' || exit 1

    cat > './replacer.sh' <<'SCRIPT'
#!/bin/sh

if [ "$#" -ne 2 ]; then
    printf 'Usage: %s ok|fail PAYLOAD\n' "$0" >&2
    exit 2
fi

case $1 in
    ok)
        LAB_MODE=ok
        target_status=0
        ;;
    fail)
        LAB_MODE=fail
        target_status=7
        ;;
    *)
        printf '%s\n' 'ERROR: unsupported mode' >&2
        exit 2
        ;;
esac

export LAB_MODE
printf 'wrapper pid=%s\n' "$$"

exec /bin/sh -c '
    printf "target pid=%s\n" "$$"
    printf "mode=%s\n" "$LAB_MODE"
    printf "payload=<%s>\n" "$1"
    exit "$2"
' replacement "$2" "$target_status"

printf '%s\n' 'unreachable after successful exec'
SCRIPT

    printf '%s\n' '--- success case ---'
    sh './replacer.sh' ok 'two words'
    rc=$?
    printf 'caller status=%s\n' "$rc"

    printf '%s\n' '--- failure case ---'
    sh './replacer.sh' fail 'different value'
    rc=$?
    printf 'caller status=%s\n' "$rc"

    printf '%s\n' 'caller still alive'
)
~~~

### 18.2. Kết quả dự kiến

~~~text
--- success case ---
wrapper pid=<PID_A>
target pid=<PID_A>
mode=ok
payload=<two words>
caller status=0
--- failure case ---
wrapper pid=<PID_B>
target pid=<PID_B>
mode=fail
payload=<different value>
caller status=7
caller still alive
~~~

`<PID_A>` và `<PID_B>` là **giá trị minh họa**, không phải chuỗi được in nguyên văn. Trong **mỗi lượt** PID wrapper và PID target phải khớp vì exec thay chương trình trong cùng process. Hai lượt là hai process khác nhau, PID thường khác nhưng không nên dựa vào điều đó làm định danh bền vững.

### 18.3. Phân tích kết quả

1. `sh ./replacer.sh` tạo môi trường process con để chạy script; terminal cha vẫn sống.
2. `printf 'wrapper pid...'` chạy trước exec và quan sát PID shell hiện tại.
3. `exec /bin/sh -c ...` nạp shell mới vào **chính process đó**.
4. Target in lại `$$`, nên có cùng PID với wrapper trước khi thay.
5. `LAB_MODE` được `export` nên shell mới nhận; payload đi qua một đối số `"$2"` dù có khoảng trắng.
6. `exit "$2"` trong target tạo mã `0` hoặc `7` cho caller. Dòng `unreachable` không chạy.

### 18.4. Bài tự thay đổi

1. Xóa `export LAB_MODE` (chỉ trong file lab). Target có còn nhận `LAB_MODE` không? Giải thích bằng environment inheritance.
2. Thay `"$2"` ở lời gọi exec bằng `$2` không quote. Payload `two words` có còn là một argument không?
3. Thêm `printf` ngay sau exec. Khi exec thành công, dòng đó có chạy không?
4. Đổi `target_status=7` thành `target_status=5`. Caller sẽ thấy mã nào?
5. Đổi executable sang đường dẫn không tồn tại **chỉ trong bản sao lab**. Kiểm tra status và hành vi shell khi exec thất bại, nhưng không suy rằng mọi shell đều xử lý lỗi y hệt.

**Tiêu chí đạt:** Giải thích vì sao cùng một process có hai chương trình nối tiếp, vì sao PID không đổi, và vì sao caller nhận kết quả của chương trình được nạp sau exec thay vì một mã “exec đã chạy” riêng biệt.

## 19. Lab POSIX sh: exec không có command, file descriptor và stdout/stderr

**Mục tiêu:** Phân biệt `exec >file` (thay đổi redirection của shell nhưng shell vẫn sống) với `exec command >file` (nạp chương trình mới); quan sát một file descriptor bổ sung qua exec.

**An toàn:** Chỉ chạy trong workspace có quyền ghi và chưa có `exec-fd-lab`. Lab tạo các file **mới trong thư mục này**, không sửa stdout của terminal cha vì mọi phép `exec` nằm trong shell con.

### 19.1. Chạy nguyên khối

~~~sh
(
    if [ -e './exec-fd-lab' ]; then
        printf '%s\n' 'ERROR: exec-fd-lab already exists' >&2
        exit 1
    fi
    mkdir './exec-fd-lab' || exit 1
    cd './exec-fd-lab' || exit 1

    printf '%s\n' '--- exec without command ---'
    sh -c '
        exec 3>&1
        exec > "./stdout-only.log"
        printf "%s\n" "written to the log"
        exec 1>&3
        exec 3>&-
        printf "%s\n" "stdout restored in child"
    '
    cat './stdout-only.log'

    printf '%s\n' '--- exec with command ---'
    sh -c '
        exec > "./replacement.log" 2>&1
        exec /bin/sh -c '"'"'
            printf "%s\n" "new program stdout"
            printf "%s\n" "new program stderr" >&2
        '"'"'
    '
    cat './replacement.log'

    printf '%s\n' '--- extra file descriptor ---'
    printf '%s\n' 'sample input' > './input.txt'
    sh -c '
        exec 3< "./input.txt"
        exec /bin/sh -c '"'"'
            IFS= read -r line <&3
            printf "fd3=<%s>\n" "$line"
        '"'"'
    '

    printf '%s\n' 'outer caller still active'
)
~~~

### 19.2. Kết quả dự kiến

~~~text
--- exec without command ---
stdout restored in child
written to the log
--- exec with command ---
new program stdout
new program stderr
--- extra file descriptor ---
fd3=<sample input>
outer caller still active
~~~

### 19.3. Giải thích

1. Trong phần đầu, `exec 3>&1` lưu stdout vào fd3, `exec >stdout-only.log` chuyển stdout sang file, rồi `exec 1>&3` khôi phục. Không có bước thay chương trình.
2. Trong phần hai, `exec >replacement.log 2>&1` thay đổi luồng của shell con; `exec /bin/sh -c ...` kế tiếp **thay shell đó**. Chương trình mới vẫn ghi vào file vì kế thừa fd 1 và 2.
3. Trong phần ba, fd3 được mở để đọc `input.txt`. Chương trình mới được exec tiếp tục có thể đọc từ fd3 bởi descriptor này không bị đóng trước exec trong ngữ cảnh lab.
4. Các lệnh `cat` nằm trong subshell ngoài cùng, **không** phải shell con đã được nạp lại; vì vậy chúng vẫn chạy được và in kết quả.

### 19.4. Tự thay đổi có kiểm soát

1. Đảo `exec >replacement.log 2>&1` thành `exec 2>&1 >replacement.log`. Dự đoán thông điệp stderr sẽ đi về đâu.
2. Thêm `exec 3<&-` trước khi gọi chương trình mới ở phần ba. Đọc từ fd3 sau exec có còn thành công không?
3. Bỏ bước restore stdout trong phần đầu. `printf` sau đó in ra đâu?
4. Đổi `exec /bin/sh -c ...` thành lời gọi `/bin/sh -c ...` không có exec. Sau khi child hoàn thành, shell wrapper còn cơ hội chạy lệnh tiếp theo không?
5. Ghi thêm một file dữ liệu không chứa bí mật, rồi thử phân biệt việc **fd còn mở** với biến shell đã `export`.

**Tiêu chí đạt:** Đọc đúng thứ tự redirection, phân biệt file descriptor với environment variable và giải thích vì sao các thao tác của shell con không thay đổi stdout của terminal cha.

## 20. Tự quan sát PID và trạng thái trong môi trường thật

### 20.1. Tại sao `ps` không phải bằng chứng duy nhất?

Trên một hệ Unix, bạn có thể dùng `ps` để xem PID, PPID và command. Nhưng cách hiện tên process có thể phản ánh executable, `argv[0]` hoặc thông tin nền tảng khác; một dòng trong `ps` không nhất thiết nói hết lịch sử đã có `exec` hay chưa.

Để quan sát hành vi đáng tin hơn, kết hợp:

- PID của wrapper **trước** exec.
- PID chương trình mới **sau** exec, như lab mục 18.
- Mã thoát caller nhận **sau khi** chương trình mới kết thúc.
- Quan hệ parent-child và file descriptors nếu được hệ điều hành hỗ trợ quan sát.

### 20.2. Đừng dùng PID để giữ identity lâu dài

Kernel có thể **tái sử dụng PID** sau khi process kết thúc. Nếu một script chỉ ghi nhớ con số PID mà không xác nhận nó vẫn đại diện cho process mong muốn, có nguy cơ kiểm tra/điều khiển nhầm process khác về sau. Những hệ thống quản lý tiến trình nghiêm túc dùng cơ chế theo dõi vòng đời ổn định hơn (process handle, pidfd ở Linux phù hợp hoặc giám sát bởi parent) thay vì chỉ lưu một con số.

### 20.3. PID trong container và trên host có thể khác

Khi process chạy trong PID namespace, cùng một process có thể có PID khác nhau khi quan sát từ host và từ bên trong container. Mệnh đề **“exec giữ PID”** phải hiểu trong cùng không gian PID quan sát; nó không có nghĩa mọi công cụ ở mọi namespace đều hiển thị một số duy nhất.

## 21. Những lỗi thường gặp và cách chẩn đoán

### 21.1. “Gõ exec xong terminal biến mất”

**Nguyên nhân:** Gọi `exec command` ngay trong shell tương tác nên chính process shell đó bị thay; khi chương trình mới kết thúc, không còn shell ban đầu. **Cách sửa:** Thử qua `sh -c 'exec ...'` hoặc subshell `( exec ... )`. Chỉ dùng exec trực tiếp ở terminal khi bạn chủ ý thay phiên shell.

### 21.2. “Dòng sau exec không chạy”

**Nguyên nhân:** Exec thành công không quay lại chương trình shell cũ. **Cách sửa:** Chạy command **không có exec** nếu cần shell tiếp tục, hoặc chuyển hậu xử lý sang parent/supervisor khác.

### 21.3. “Mình nghĩ exec tạo process con mới”

**Nguyên nhân:** Nhầm exec với fork/spawn. **Cách sửa:** Exec chỉ thay process đang gọi. Process con mới chỉ xuất hiện khi shell/ứng dụng thực hiện thao tác tạo process riêng, như khi gọi `sh -c` từ parent.

### 21.4. “PID không giống khi xem từ host và container”

**Nguyên nhân:** PID namespace khác nhau. **Cách sửa:** So sánh PID trong **cùng namespace**, cùng thời điểm và biết process nào đang được quan sát.

### 21.5. “Wrapper nhận payload có khoảng trắng bị tách làm hai”

**Nguyên nhân:** Dùng `$*` hoặc `$` không quote. **Cách sửa:** Dùng `"$@"` để giữ ranh giới argument; quote những biến cần truyền như một argument.

### 21.6. “Chương trình mới không thấy biến shell vừa gán”

**Nguyên nhân:** Biến chưa được `export` hoặc environment bị launcher lọc. **Cách sửa:** Đánh dấu export cho biến cần truyền, hoặc chỉ định environment có chủ đích. Không dump toàn bộ environment vì có thể chứa secret.

### 21.7. “Exec chạy nhầm chương trình”

**Nguyên nhân:** Tra cứu theo PATH bị thay đổi, tên executable trùng hoặc wrapper nhận tên command không đáng tin. **Cách sửa:** Dùng executable cố định/đường dẫn được xác minh; kiểm soát PATH và quyền file.

### 21.8. “File script tồn tại nhưng báo command not found”

**Nguyên nhân:** Interpreter trong shebang không tồn tại, script sai line endings ở shebang trên một số Unix hoặc executable/loader không được tìm thấy. **Cách sửa:** Kiểm tra interpreter và môi trường chạy, không chỉ kiểm tra tên file script.

### 21.9. “Exec trả 127 hoặc 126”

**Nguyên nhân:** Thường lần lượt command không tìm thấy hoặc không thể thực thi. **Cách sửa:** Kiểm tra đường dẫn, quyền, định dạng và loader; xem stderr. Đừng mặc định status đó chứng minh nguyên nhân duy nhất.

### 21.10. “Code sau exec không xử lý được lỗi exec”

**Nguyên nhân:** Trong một số shell không tương tác, exec thất bại có thể làm shell thoát ngay. **Cách sửa:** Validate điều kiện cần trước exec và dựa vào parent/caller để xử lý status cuối. Với Bash, nghiên cứu `execfail` nếu thực sự cần hành vi riêng, nhưng không dùng nó để thay thế error contract.

### 21.11. “exec >log khiến tất cả dòng sau biến mất khỏi terminal”

**Nguyên nhân:** `exec >log` đổi stdout của shell hiện tại, dù không có command. **Cách sửa:** Dùng redirection chỉ trên **lệnh cụ thể**, hoặc lưu/khôi phục fd nếu đã chủ ý đổi stdout shell.

### 21.12. “stderr không vào log”

**Nguyên nhân:** Chỉ chuyển stdout, hoặc đặt `2>&1` trước `>log` khiến stderr giữ nơi cũ. **Cách sửa:** Xác định thứ tự `>log 2>&1`; kiểm tra trên dữ liệu giả.

### 21.13. “Ứng dụng mới giữ socket/file mà wrapper đã mở”

**Nguyên nhân:** Fd mở không mang close-on-exec được kế thừa. **Cách sửa:** Đóng tài nguyên không cần thiết hoặc dùng `FD_CLOEXEC` trong API phù hợp. Kiểm tra cả việc fd bị giữ mở có làm pipe/lock không kết thúc hay không.

### 21.14. “Trap EXIT của wrapper không chạy khi ứng dụng thoát”

**Nguyên nhân:** Exec đã thay chương trình shell; không còn code trap của shell cũ để thực thi sau đó. **Cách sửa:** Cleanup trước exec, hoặc giữ wrapper sống khi cần cleanup sau chương trình.

### 21.15. “Container nhận SIGTERM nhưng không thoát đúng”

**Nguyên nhân:** Ứng dụng mới không xử lý signal hoặc đang là PID 1 với hành vi đặc biệt; exec không tự tạo signal handler. **Cách sửa:** Kiểm tra cách app xử lý TERM/INT, service manager và init/supervisor; không coi exec là đảm bảo shutdown an toàn.

### 21.16. “Có zombie dù entrypoint dùng exec”

**Nguyên nhân:** Chương trình PID 1 hoặc subreaper không thu hồi child đúng. **Cách sửa:** App phải wait/reap child hoặc chạy dưới init/supervisor phù hợp. Exec chỉ bỏ lớp shell trung gian.

### 21.17. “Ứng dụng trả nonzero, CI thất bại dù exec đã nạp thành công”

**Nguyên nhân:** Caller nhận exit status cuối của chương trình mới. **Cách sửa:** Đây thường là hành vi đúng; điều tra lỗi app. Không che status chỉ để job trông thành công.

### 21.18. “PowerShell Start-Process không giữ PID cũ”

**Nguyên nhân:** `Start-Process` tạo process mới, không phải exec replacement. **Cách sửa:** Nếu cần launcher không trung gian, cấu hình service manager gọi executable trực tiếp; nếu cần chạy/đợi child, dùng API process phù hợp và chấp nhận PID mới.

### 21.19. “Code xem như exec đã thành công nhưng dữ liệu vẫn sai”

**Nguyên nhân:** Exec chỉ nói việc chuyển image, không xác thực schema/input hoặc kết quả nghiệp vụ. **Cách sửa:** Validate trước và để chương trình đích tự trả status có ý nghĩa; caller kiểm tra postcondition nếu cần.

### 21.20. “Không thể xác định sau exec process nào đang chạy”

**Nguyên nhân:** Tool quan sát có thể hiển thị argv0, process title, executable path hoặc namespace khác nhau; PID tái sử dụng khi process kết thúc. **Cách sửa:** Dùng công cụ phù hợp và kiểm tra vòng đời process thay vì chỉ đọc một chuỗi tên.

## 22. Câu hỏi tự kiểm tra

1. `exec` trong POSIX shell tạo process con mới hay thay process hiện tại?
2. Sau `exec` thành công, PID có đổi không? PPID thông thường thay đổi ra sao?
3. Khác nhau giữa `fork` và `exec` là gì?
4. Vì sao code shell sau `exec /bin/sh` không chạy khi exec thành công?
5. Tại sao `sh -c 'exec ...'` thường an toàn hơn việc thử exec ngay ở terminal?
6. Trong function POSIX, `exec` có chỉ kết thúc function như `return` không?
7. `exec command` và `exec >output.log` khác nhau thế nào?
8. Nếu chỉ chuyển stdout bằng `>log`, stderr của lệnh mới có tự vào log không?
9. Vì sao `>log 2>&1` và `2>&1 >log` thường cho kết quả khác nhau?
10. File descriptor nào thường mang stdin, stdout và stderr?
11. `FD_CLOEXEC` làm gì với một descriptor?
12. Khi exec thành công, file descriptor không close-on-exec thường ra sao?
13. Vì sao shell variable chưa export có thể biến mất khỏi environment chương trình mới?
14. Điểm khác giữa `"$@"` và `$*` không quote trong một wrapper là gì?
15. Vì sao nhận một lệnh dưới dạng string rồi gọi `eval` có rủi ro?
16. Khi executable không có dấu `/` trong tên, PATH quan trọng như thế nào?
17. Các mã `126` và `127` thường gợi ý những lỗi gì?
18. Trạng thái caller nhận sau `exec app` thành công phản ánh sự kiện nào?
19. Nếu một script cần cleanup **sau khi app kết thúc**, có nên luôn exec app không?
20. Exec có tự chuyển tiếp tín hiệu từ PID wrapper cũ sang app mới không?
21. Khi exec thành công, những custom signal handler của chương trình cũ được xử lý ra sao?
22. Vì sao `exec` ở entrypoint không tự giải quyết zombie của child?
23. Trong pipeline, `exec` của một thành phần có thay shell cha tương tác không?
24. Bash `exec -a` dùng làm gì, và có thuộc POSIX sh không?
25. PowerShell `Start-Process` có tương đương POSIX shell `exec` không?
26. Vì sao file script có thể tồn tại mà exec vẫn báo không tìm thấy command?
27. Trong container, exec giữ PID theo không gian PID nào?
28. Tại sao `. ./script.sh` chứa exec có thể nguy hiểm hơn `sh ./script.sh`?
29. Nếu một wrapper gọi `exec` rồi ứng dụng trả mã `7`, CI thông thường sẽ thấy mã nào?
30. Khi nào không nên dùng `exec "$@"` nhận program do caller cung cấp?

### 22.1. Đáp án ngắn

1. Thay process image của process hiện tại; không tự tạo PID mới.
2. PID giữ nguyên; quan hệ với parent thường giữ theo process, trừ các biến đổi độc lập của vòng đời.
3. Fork tạo process mới; exec nạp chương trình mới vào process đang gọi.
4. Shell cũ đã bị thay và không còn code để thực thi tiếp.
5. Vì nó chỉ thay **shell con**; terminal shell vẫn tồn tại để người học quan sát.
6. Không; exec thay process đang chạy function, còn return chỉ kết thúc function.
7. Có command thì thay image; không command thì áp redirection lâu dài vào shell hiện tại.
8. Không; cần redirection stderr riêng hoặc gộp có chủ đích.
9. Vì redirection được áp dụng theo thứ tự; `2>&1` sao chép đích stdout **tại thời điểm được thực thi**.
10. Fd 0, 1, 2.
11. Đánh dấu descriptor sẽ bị đóng khi exec thành công.
12. Có thể được kế thừa bởi chương trình mới, theo các quy tắc hệ thống.
13. Exec chỉ truyền environment có hiệu lực; shell variables thường cần export.
14. `"$@"` giữ nguyên từng argument; dạng không quote có thể word-split/glob.
15. `eval` phân tích dữ liệu thành cú pháp shell, có rủi ro command injection.
16. PATH và cơ chế tra cứu command quyết định executable nào sẽ được chạy.
17. Thường là không thể thực thi (126), không tìm thấy (127), cần xem stderr và môi trường cụ thể.
18. Status khi chương trình **mới** kết thúc, không phải một status báo exec đã nạp xong.
19. Không; phải để wrapper/supervisor có cơ hội chờ app và làm cleanup hoặc đặt cleanup nơi khác.
20. Không có lớp chuyển tiếp shell riêng sau exec; app nhận signal với PID process hiện tại theo cơ chế hệ thống.
21. Nhiều custom handler bị reset về default theo POSIX; disposition ignore có các quy tắc riêng.
22. Vì việc reap/wait child cần app PID 1 hoặc init/supervisor thực hiện, exec không tự gọi wait cho chúng.
23. Thường không; thành phần pipeline chạy trong ngữ cảnh/process riêng, nhưng cần biết shell cụ thể.
24. Đặt argv[0] được truyền cho executable; đây là tùy chọn riêng của Bash.
25. Không; Start-Process tạo process mới, không thay process image/PID của PowerShell.
26. Shebang/interpreter/loader có thể không tồn tại hoặc không thể chạy dù file script hiện diện.
27. Cùng PID namespace đang xét; quan sát từ host/container có thể thấy các số khác nhau.
28. Dot/source chạy trong chính shell caller, nên exec ở đó có thể thay luôn shell caller.
29. Thông thường là `7`, mã của chương trình mới.
30. Khi caller/input không đáng tin hoặc wrapper có đặc quyền mà không giới hạn executable được phép.

## 23. Checklist trước khi đưa exec vào script thật

| Câu hỏi | Hành động kiểm tra |
|---|---|
| **Có cần code chạy sau chương trình đích?** | Nếu có, không exec trong cùng process shell; chạy child rồi đợi/kiểm tra. |
| **Muốn giữ PID hay tạo child?** | Exec giữ PID, fork/spawn tạo process mới; xác định yêu cầu theo supervisor. |
| **Đang ở shell tương tác?** | Không thử exec trực tiếp trừ khi có chủ đích thay phiên; dùng `sh -c` hoặc subshell để thực hành. |
| **Executable có đáng tin?** | Chọn đường dẫn và quyền phù hợp, không nhận tên lệnh tùy ý từ nguồn không tin cậy. |
| **PATH có được kiểm soát?** | Tránh ưu tiên thư mục không đáng tin; cân nhắc đường dẫn tuyệt đối. |
| **Đã validate argument chưa?** | Dùng `"$@"` hoặc quote đúng từng biến, không gộp vào string và `eval`. |
| **Environment đã rõ?** | Biến cần truyền phải export; không in secret ra log. |
| **File descriptors có cần giữ?** | Đóng fd thừa, hiểu `FD_CLOEXEC` và luồng 0/1/2. |
| **Có redirection với exec?** | Phân biệt `exec >file` không có command với `exec program >file`. |
| **Có khả năng ghi đè file?** | `>` có thể cắt ngắn file; thử trong thư mục riêng trước khi vận hành. |
| **Có trap/cleanup sau khi app kết thúc?** | Trap của shell cũ không chạy sau exec thành công; chuyển trách nhiệm đến app/supervisor. |
| **Signal/process group được xử lý đúng?** | Kiểm tra TERM/INT, shutdown, wait, timeout và vòng đời child. |
| **Có chạy trong container?** | Không nhầm Docker exec form với shell exec; kiểm tra PID 1 và zombie reaping. |
| **Shell đích là POSIX hay Bash?** | Không dùng `exec -a`, `exec -c`, `execfail` trong script POSIX portable. |
| **Exec thất bại sẽ báo thế nào?** | Xác thực trước bước gọi, xem 126/127 và để parent nhận nonzero; không dựa vào dòng sau exec. |
| **Status cuối có trung thực?** | Caller/CI cần nhận status của app mới, không bị wrapper che bởi một bước log thành công. |
| **Có đang so với PowerShell?** | `Start-Process` không thay PID; chọn launcher/service manager phù hợp. |
| **Đã thử bằng dữ liệu giả?** | Chạy hai lab trong shell con và kiểm tra PID, argv, fd, status, môi trường. |

### 23.1. Bảng quyết định nhanh

| Mục tiêu của bạn | Lựa chọn |
|---|---|
| Chạy command, đợi xong rồi xử lý kết quả trong shell | Gọi command **không có exec**, sau đó kiểm tra `$?`. |
| Script wrapper chỉ chuẩn bị môi trường rồi giao toàn bộ process cho app | `exec /path/to/app args` sau validation. |
| Cần giữ shell để cleanup, ghi summary sau app | Không exec; dùng cơ chế child/wait/trap được kiểm soát. |
| Chỉ muốn đổi stdout/stderr của shell hiện tại | `exec >file` / `exec 2>file` không có command, trong ngữ cảnh được phép. |
| Muốn khởi chạy process nền | `&`, service manager hoặc API tạo process; exec không đồng nghĩa background. |
| Muốn thay đổi argv[0] trên Bash | Có thể cân nhắc `exec -a` (Bash-only), không đồng nhất với tên executable. |
| Muốn shell khác trong cùng terminal process | `exec /bin/sh` hoặc shell được chọn, hiểu rằng shell trước bị thay. |
| Cần quản lý nhiều child và signal trong container | Dùng init/supervisor hoặc app tự hỗ trợ, không chỉ một dòng exec. |

## 24. Tổng kết

`exec` là một trong những thao tác quan trọng nhất để hiểu **vòng đời tiến trình Unix**: nó nạp chương trình mới vào **process hiện tại**, không tạo PID mới và không quay lại code shell cũ khi thành công. Một command chạy bình thường thường tạo child hoặc chạy builtin trong shell theo ngữ cảnh; `fork` và `exec` giải quyết hai bài toán khác nhau, dù thường được kết hợp.

Khi thiết kế wrapper, phải kiểm tra **đối số, export environment, PATH, file descriptors, redirection và chính sách signal** trước khi exec. Hãy nhớ `exec >file` không có command **không thay chương trình**, mà chỉ đổi các luồng của shell hiện tại. Trong container, `exec` giúp bỏ lớp shell trung gian nhưng không thay thế công việc quản lý PID 1, zombie hay shutdown của ứng dụng và supervisor.

**Ghi nhớ cuối bài:** Chỉ dùng `exec` khi bạn muốn **nhường hẳn process** cho chương trình tiếp theo. Nếu vẫn cần làm việc **sau khi chương trình đó kết thúc**, hãy giữ một process điều phối riêng, gọi chương trình như child và xử lý trạng thái/cleanup có chủ đích. Khi chưa chắc, hãy thử ví dụ trong `sh -c` hoặc subshell thay vì thay shell tương tác của mình.
