# Biến môi trường, đối số, thư mục làm việc và luồng vào ra chuẩn

Khi hệ điều hành tạo một tiến trình, chương trình mới cần nhận thông tin để biết phải làm gì và tương tác với môi trường xung quanh ra sao. Thông tin đó thường được truyền qua **đối số dòng lệnh** (command-line arguments), **biến môi trường** (environment variables), **thư mục làm việc hiện tại** (current working directory) và ba luồng I/O chuẩn: **stdin**, **stdout**, **stderr**.

Bốn thành phần này giải thích nhiều hành vi quen thuộc: vì sao cùng một lệnh chạy được trong terminal nhưng thất bại khi chạy dưới service, vì sao đường dẫn tương đối trỏ tới file khác, vì sao output xuất hiện trong file log thay vì màn hình, hoặc vì sao một tiến trình con không nhận được biến mà tiến trình cha đang dùng. Chúng cũng là các ranh giới quan trọng khi xây dựng pipeline, launcher, container và hệ thống tự động hóa.

## 1. Bối cảnh khi một tiến trình được khởi chạy

Một chương trình thường được khởi chạy bởi shell, service manager, runtime hoặc một tiến trình khác. Bên gọi chuẩn bị executable, đối số, environment, working directory và các handle I/O; kernel tạo tiến trình hoặc thay thế image của một tiến trình hiện có theo API của hệ điều hành.

```mermaid
flowchart TD
    A[Shell / service manager / parent process] --> B[Prepare launch context]
    B --> C[Executable path]
    B --> D[Argument vector: argv]
    B --> E[Environment: envp]
    B --> F[Current working directory]
    B --> G[stdin / stdout / stderr handles]
    C --> H[Kernel creates process image]
    D --> H
    E --> H
    F --> H
    G --> H
    H --> I[Program starts and reads launch context]
```

Trên Unix/Linux, `execve()` nhận đường dẫn executable, mảng `argv` và mảng `envp`; process hiện tại được thay bằng chương trình mới. Trên Windows, `CreateProcess()` nhận thông tin executable, command-line string, environment block, current directory và các tùy chọn handle. Các hệ điều hành khác nhau về API, nhưng chương trình vẫn cần một ngữ cảnh khởi chạy rõ ràng.

## 2. Đối số dòng lệnh là gì?

Đối số dòng lệnh là dữ liệu mà bên gọi truyền cho chương trình khi khởi chạy. Ví dụ:

```bash
grep -n "network timeout" app.log
```

Ở cấp chương trình, các thành phần thường được biểu diễn như sau:

| Vị trí | Giá trị ví dụ | Ý nghĩa |
| --- | --- | --- |
| `argv[0]` | `grep` | Tên chương trình theo quy ước của bên gọi. |
| `argv[1]` | `-n` | Tùy chọn bật số dòng. |
| `argv[2]` | `network timeout` | Mẫu cần tìm; có khoảng trắng nhưng vẫn là một đối số. |
| `argv[3]` | `app.log` | Tệp đầu vào. |

Trong C/C++, hàm `main` thường nhận:

```c
int main(int argc, char *argv[])
{
    /* argc: số phần tử trong argv, không tính phần tử kết thúc NULL */
    /* argv: mảng con trỏ tới các chuỗi đối số */
}
```

- `argc` là số lượng đối số.
- `argv` là mảng các chuỗi C.
- `argv[argc]` được đặt bằng con trỏ null để đánh dấu kết thúc mảng.
- `argv[0]` thường chứa tên hoặc đường dẫn chương trình, nhưng không nên coi đây là bằng chứng bảo mật về executable thực tế: bên gọi có thể cung cấp giá trị khác.

Các đối số là chuỗi, còn ý nghĩa của chúng do chương trình tự định nghĩa. Chương trình có thể hiểu `-v` là verbose, `--port 8080` là cổng mạng hoặc coi một đối số là tên tệp.

## 3. Shell phân tích dòng lệnh trước khi chạy chương trình

Khi người dùng nhập lệnh trong shell, shell phân tích cú pháp trước khi gọi chương trình. Shell xử lý dấu nháy, escape, biến, glob, command substitution, pipe và redirection. Kernel không nhận nguyên văn dòng lệnh mà người dùng gõ vào terminal theo cách đó trên POSIX; nó nhận mảng đối số đã được shell tạo.

Ví dụ:

```bash
tool report.txt "quarter one" '*.csv'
```

Chương trình thường nhận ba đối số sau tên chương trình:

```text
argv[1] = report.txt
argv[2] = quarter one
argv[3] = *.csv
```

Dấu nháy đơn giữ `*.csv` nguyên văn, không cho shell mở rộng wildcard. Dấu nháy kép giữ khoảng trắng trong cùng một đối số nhưng vẫn cho phép một số phép mở rộng như `$HOME` trong nhiều shell.

So sánh:

```bash
printf '<%s>\n' one two
printf '<%s>\n' "one two"
```

Lệnh đầu truyền hai đối số; lệnh sau truyền một đối số chứa khoảng trắng.

### Shell builtin và external command

Một số lệnh như `cd`, `export`, `unset` hoặc `umask` thường là shell builtin. Chúng thay đổi trạng thái của chính shell. Các lệnh như `grep`, `ls` hoặc `curl` thường là external executable, được shell khởi chạy thành tiến trình con.

Điều này giải thích vì sao lệnh `cd /tmp` cần được thực hiện trong shell hiện tại. Nếu shell chạy một chương trình con chỉ để đổi thư mục, thư mục của tiến trình con thay đổi rồi mất khi tiến trình đó kết thúc; shell cha vẫn ở thư mục cũ.

## 4. Không nhầm shell parsing với argument parsing

Shell chỉ quyết định cách tạo đối số. Sau đó, chính chương trình phân tích các đối số theo quy ước của nó, ví dụ POSIX `getopt()` hoặc thư viện CLI riêng.

Ví dụ:

```bash
app --output result.txt --verbose input.dat
```

Shell chuyển các token thành chuỗi trong `argv`; chương trình quyết định `--output` nhận giá trị tiếp theo, `--verbose` là cờ và `input.dat` là input.

Không phải mọi chương trình đều dùng cùng một quy tắc:

- Một số chấp nhận `--key=value`.
- Một số chấp nhận `-abc` như nhóm nhiều cờ.
- Một số coi đối số sau `--` là dữ liệu, không phải option.
- Một số cho phép option xuất hiện trước hoặc sau tên tệp; số khác yêu cầu thứ tự nhất định.

Không nên giả định shell sẽ tự hiểu option của ứng dụng. Hãy đọc help hoặc tài liệu chương trình.

## 5. argv trên POSIX: mảng chuỗi thay vì một command string

API `execve()` trên POSIX nhận các đối số dưới dạng mảng chuỗi kết thúc bằng null. Ví dụ C:

```c
#include <unistd.h>
#include <stdio.h>

int main(void)
{
    char *const args[] = {
        "grep",
        "-n",
        "TODO item",
        "notes.txt",
        NULL
    };

    char *const env[] = {
        "PATH=/usr/bin:/bin",
        "LANG=C",
        NULL
    };

    execve("/usr/bin/grep", args, env);
    perror("execve"); /* Chỉ chạy nếu execve thất bại */
    return 127;
}
```

Chuỗi `TODO item` được giữ trong một đối số duy nhất vì chương trình gọi API với mảng đã tách sẵn. Không có shell nào tự phân tích dấu nháy trong chuỗi đó.

Khi `execve()` thành công, image chương trình hiện tại bị thay thế; lời gọi không quay về dòng tiếp theo. Nếu thất bại, nó trả về `-1` và đặt `errno`.

### execve, execvp và PATH

- `execve(path, argv, envp)` dùng đường dẫn executable cụ thể và environment được cung cấp.
- `execv(path, argv)` dùng environment hiện tại của tiến trình.
- `execvp(file, argv)` tìm executable theo `PATH` nếu tên không chứa dấu `/`, rồi thực hiện exec với environment hiện tại.
- Các biến thể `execl*` nhận đối số theo danh sách tham số thay vì mảng.

`PATH` là danh sách thư mục phân tách bằng dấu `:` trên POSIX. Khi dùng `execvp()`, chương trình được tìm lần lượt theo danh sách đó. Trong chương trình đặc quyền hoặc launcher nhạy cảm, không nên tin `PATH` không kiểm soát hoặc đưa thư mục hiện tại `.` vào đầu danh sách.

Một phần tử rỗng trong `PATH` cũng có thể được hiểu là thư mục hiện tại trên các môi trường POSIX phổ biến. Vì vậy, `PATH=:/usr/bin` hoặc `PATH=/usr/bin:` có thể khiến executable trong CWD được tìm thấy. Dùng danh sách thư mục tuyệt đối, đáng tin cậy trong launcher nhạy cảm.

## 6. Giới hạn đối số và chuỗi môi trường

Đối số và biến môi trường thường được truyền dưới dạng chuỗi kết thúc bằng byte NUL. Vì vậy, một chuỗi đối số hoặc giá trị environment không thể chứa byte NUL ở giữa theo mô hình POSIX `execve()`.

Hệ điều hành đặt giới hạn tổng kích thước đối số và environment khi exec. Trên POSIX, vượt giới hạn có thể làm `execve()` thất bại với `E2BIG`. Có thể xem giới hạn tổng gần đúng trên hệ thống bằng:

```bash
getconf ARG_MAX
```

Giá trị cụ thể và cách áp dụng phụ thuộc hệ điều hành/kernel. Environment quá lớn, chẳng hạn nhúng cả dữ liệu lớn vào một biến, có thể khiến khởi chạy thất bại. Dữ liệu lớn nên truyền qua tệp, pipe, socket hoặc cơ chế IPC phù hợp.

## 7. Biến môi trường là gì?

Environment là tập hợp các cặp tên-giá trị được cung cấp cho tiến trình. Ví dụ:

```text
HOME=/home/linh
PATH=/usr/local/bin:/usr/bin:/bin
LANG=vi_VN.UTF-8
APP_MODE=production
HTTP_PROXY=http://proxy.example.test:8080
```

Ứng dụng thường dùng environment để nhận cấu hình mà không phải thêm mọi thông tin vào đối số dòng lệnh. Một số biến có quy ước rộng, như `PATH`, `HOME`, `LANG`, `TMPDIR`; nhiều biến khác do ứng dụng hoặc framework tự định nghĩa.

Environment không phải cấu hình toàn cục của máy. Mỗi tiến trình có environment riêng tại thời điểm khởi chạy; hai tiến trình cùng chạy một executable có thể nhận các giá trị khác nhau.

### Đọc environment trong shell

```bash
printenv
printenv PATH
env
echo "$HOME"
```

- `printenv` in các biến môi trường.
- `printenv PATH` in một biến cụ thể.
- `env` không có đối số thường in environment; nó cũng có thể chạy chương trình với environment được sửa đổi.
- `echo "$HOME"` yêu cầu shell mở rộng biến trong môi trường shell hiện tại.

Không phải mọi biến shell đều là environment variable. Một biến shell chưa `export` thường không được truyền cho external command.

## 8. Shell variable và exported environment variable

Trong Bash:

```bash
APP_MODE=debug
./app
```

`APP_MODE` là biến shell nhưng chưa được export; external program `./app` thường không nhìn thấy nó trong environment.

Để truyền cho tiến trình con:

```bash
export APP_MODE=debug
./app
```

Hoặc chỉ đặt cho một lệnh:

```bash
APP_MODE=debug ./app
```

Ở dạng thứ hai, shell tạo environment có `APP_MODE=debug` cho lệnh đó. Giá trị không nhất thiết trở thành biến export lâu dài trong shell sau khi lệnh kết thúc.

Kiểm tra:

```bash
APP_MODE=debug
printenv APP_MODE       # thường không in vì chưa export

export APP_MODE
printenv APP_MODE       # in debug
```

`export` đánh dấu biến shell để được đưa vào environment của các tiến trình con được khởi chạy sau đó.

## 9. Environment được kế thừa qua fork và exec

Trên Unix/Linux, khi `fork()` tạo tiến trình con, tiến trình con nhận bản sao logic của không gian địa chỉ cha theo cơ chế copy-on-write; environment của child ban đầu giống parent. Sau đó hai tiến trình có thể sửa environment riêng.

Khi gọi `exec()`:

- `execve()` dùng chính `envp` mà bên gọi truyền vào.
- Các hàm như `execvp()` thường dùng environment hiện tại của tiến trình.
- Environment của tiến trình mới được khởi tạo từ mảng đó.
- Parent không tự động nhận các thay đổi environment mà child thực hiện.

```mermaid
flowchart TD
    P[Parent process: APP_MODE=prod] --> F[fork]
    F --> C[Child: bản sao environment ban đầu]
    C --> M[Child đổi APP_MODE=debug]
    M --> E[exec new program]
    E --> N[New program nhận envp của child]
    P --> U[Parent vẫn giữ APP_MODE=prod]
```

Environment là dữ liệu truyền theo chiều cha → con khi khởi chạy. Nó không phải kênh đồng bộ hai chiều. Nếu child cần báo cấu hình hoặc trạng thái về parent, dùng exit status, pipe, socket, shared memory hoặc IPC khác.

Environment thuộc về tiến trình, không phải một vùng cấu hình tự động đồng bộ giữa các tiến trình. Trong chương trình đa luồng, các thread cùng tiến trình quan sát cùng environment process-wide; thay đổi environment khi thread khác đồng thời đọc có thể gây vấn đề đồng bộ tùy API và runtime. Cách đơn giản là thiết lập environment trước khi tạo worker threads và tránh thay đổi nó đồng thời trong lúc chương trình đang chạy.

### Sửa environment trong chương trình C

Các hàm phổ biến:

- `getenv("NAME")`: đọc giá trị biến.
- `setenv("NAME", "value", overwrite)`: đặt biến.
- `unsetenv("NAME")`: xóa biến.
- `putenv()`: đưa chuỗi `NAME=value` vào environment; cần chú ý quyền sở hữu bộ nhớ của chuỗi theo quy tắc API.

Ví dụ:

```c
#include <stdio.h>
#include <stdlib.h>

int main(void)
{
    const char *mode = getenv("APP_MODE");
    printf("APP_MODE=%s\n", mode ? mode : "(unset)");

    if (setenv("APP_MODE", "test", 1) == -1) {
        perror("setenv");
        return 1;
    }

    printf("APP_MODE=%s\n", getenv("APP_MODE"));
    return 0;
}
```

Thay đổi environment chỉ tác động tiến trình hiện tại và các tiến trình con được tạo sau đó. Nó không thay đổi environment của shell cha hoặc các tiến trình đang chạy khác.

## 10. Một số biến môi trường thường gặp

| Biến | Mục đích thường dùng | Lưu ý |
| --- | --- | --- |
| `PATH` | Danh sách thư mục tìm executable | Có thể làm chạy nhầm chương trình nếu thư mục không tin cậy đứng trước. |
| `HOME` | Thư mục home theo quy ước | Không nên dùng thay cho xác thực danh tính hoặc quyền truy cập. |
| `USER`, `LOGNAME` | Tên user theo quy ước | Có thể không phản ánh credentials kernel hiện tại; dùng UID/GID khi cần kiểm tra quyền. |
| `PWD` | Thư mục hiện tại theo shell convention | Không phải trạng thái working directory authoritative của kernel. |
| `SHELL` | Shell được khai báo cho user | Không chứng minh tiến trình hiện tại đang chạy shell đó. |
| `LANG`, `LC_*` | Locale, encoding, quy tắc định dạng | Có thể ảnh hưởng thông báo, sort order và parsing. |
| `TMPDIR` | Thư mục tạm theo quy ước | Ứng dụng cần kiểm tra quyền và cách tạo tên tệp an toàn. |
| `TZ` | Time zone cho thư viện thời gian | Ảnh hưởng cách hiển thị thời gian, không thay đổi đồng hồ kernel. |
| `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` | Cấu hình proxy cho một số client | Hỗ trợ và quy tắc viết hoa/thường tùy ứng dụng. |
| `LD_LIBRARY_PATH` | Tìm shared library trong một số dynamic loader | Có thể thay đổi thư viện được nạp; nguy hiểm trong ngữ cảnh đặc quyền. |
| `PYTHONPATH`, `NODE_OPTIONS` | Điều chỉnh runtime Python/Node | Có thể thay đổi module hoặc hành vi khởi chạy của ứng dụng. |

Environment variable là giao diện cấu hình theo quy ước, không phải API bắt buộc mọi ứng dụng đều phải hỗ trợ. Ví dụ, `HTTP_PROXY` không tự động cấu hình proxy cho mọi chương trình.

## 11. Environment và cấu hình service/container

Ứng dụng chạy trong service manager hoặc container thường nhận environment khác với shell tương tác.

Ví dụ systemd unit có thể khai báo:

```ini
[Service]
WorkingDirectory=/srv/catalog
Environment=APP_MODE=production
Environment=LOG_LEVEL=info
EnvironmentFile=/etc/catalog/catalog.env
ExecStart=/usr/local/bin/catalog-server --port 8080
```

- `WorkingDirectory=` đặt current working directory cho service.
- `Environment=` thêm biến môi trường cho tiến trình service.
- `EnvironmentFile=` đọc các cặp biến từ file theo cú pháp systemd.
- `ExecStart=` xác định chương trình và đối số được chạy.

Không nên giả định service tự nhận các biến đã export trong terminal của quản trị viên. Service manager thường tạo environment theo cấu hình và môi trường của chính manager.

Container image/runtime cũng có thể đặt `ENV`, `WORKDIR`, `ENTRYPOINT` hoặc `CMD`. Những giá trị này góp phần hình thành launch context của tiến trình đầu tiên trong container; runtime/orchestrator có thể ghi đè hoặc bổ sung chúng.

## 12. Current working directory là gì?

**Current working directory (CWD)** là thư mục mà tiến trình dùng làm điểm bắt đầu khi phân giải pathname tương đối.

Ví dụ, nếu tiến trình có CWD là `/srv/app` và mở:

```c
open("config/settings.json", O_RDONLY);
```

kernel phân giải đường dẫn tương đối từ `/srv/app`, nên đối tượng được tìm là `/srv/app/config/settings.json` theo namespace hiện hành.

CWD là trạng thái của tiến trình được kernel quản lý, không đơn thuần là chuỗi `PWD` trong environment. Mỗi tiến trình có thể có CWD riêng.

### Đổi thư mục làm việc

Trên POSIX:

- `chdir(path)` đổi CWD của tiến trình gọi.
- `fchdir(fd)` đổi CWD dựa trên một file descriptor tham chiếu tới thư mục.
- `getcwd(buffer, size)` lấy pathname hiện tại nếu kernel/thư viện có thể xác định và buffer đủ lớn.

Ví dụ shell:

```bash
pwd
cd /var/log
pwd
```

`cd` thường là shell builtin nên đổi CWD của shell hiện tại. Các lệnh external chạy sau đó kế thừa CWD mới.

### CWD được kế thừa thế nào?

- `fork()` tạo child có CWD ban đầu giống parent.
- Parent và child sau đó có thể gọi `chdir()` độc lập.
- `exec()` thay image chương trình nhưng giữ CWD của tiến trình.
- Tiến trình con mới không tự quay về thư mục chứa executable; CWD vẫn do bên gọi chuẩn bị.

Điều này giải thích vì sao một chương trình chạy từ hai thư mục khác nhau có thể đọc hai file `config.json` khác nhau dù cùng executable và cùng đối số.

## 13. PWD không phải CWD authoritative

Shell thường duy trì biến `PWD` để hiển thị đường dẫn hiện tại và có thể giữ cách biểu diễn logical path, ví dụ có symbolic link. Kernel duy trì CWD bằng tham chiếu tới thư mục, không dựa vào giá trị environment `PWD` để phân giải pathname.

Do đó:

- Một chương trình có thể thay đổi CWD bằng `chdir()` mà không cập nhật `PWD`.
- Một tiến trình có thể nhận `PWD` không chính xác từ bên gọi.
- `pwd -L` trong shell có thể hiển thị logical path; `pwd -P` yêu cầu đường dẫn vật lý đã phân giải symbolic link.
- Khi cần xác minh CWD của process khác trên Linux, có thể xem `/proc/<pid>/cwd` nếu đủ quyền.

Lệnh:

```bash
pwd
pwd -P
readlink /proc/1234/cwd
```

`1234` là PID ví dụ. Không nên dùng `echo "$PWD"` như bằng chứng duy nhất về CWD thực của một tiến trình khác.

## 14. Đường dẫn tương đối, tuyệt đối và openat

Đường dẫn tuyệt đối bắt đầu từ root của namespace hiện hành; đường dẫn tương đối bắt đầu từ CWD hoặc từ một directory FD nếu dùng API như `openat()`.

```c
int dirfd = open("/srv/app/config", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
int fd = openat(dirfd, "settings.json", O_RDONLY | O_CLOEXEC);
```

`openat()` giúp chương trình neo thao tác vào thư mục đã mở thay vì phụ thuộc CWD có thể thay đổi. Nó hữu ích cho daemon đa luồng hoặc ứng dụng xử lý nhiều cây thư mục cùng lúc.

### Lỗi do relative path

Một service có thể báo không tìm thấy `config/settings.json` dù file tồn tại. Các nguyên nhân thường gặp:

- Service có `WorkingDirectory` khác thư mục dự kiến.
- Service manager chạy từ `/` hoặc một thư mục mặc định.
- Container dùng `WORKDIR` khác.
- Tiến trình gọi `chdir()` trước khi mở file.
- Đường dẫn nằm trong mount namespace khác.

Giải pháp bền vững cho cấu hình quan trọng là dùng đường dẫn tuyệt đối hoặc directory FD được quản lý rõ ràng; không phụ thuộc CWD ngầm nếu không cần.

## 15. Ba luồng vào ra chuẩn

Trên Unix/Linux, mỗi tiến trình thường bắt đầu với ba file descriptor chuẩn:

| FD | Tên | Hướng | Mục đích |
| ---: | --- | --- | --- |
| `0` | `stdin` | Input | Đọc dữ liệu đầu vào. |
| `1` | `stdout` | Output | Ghi kết quả thông thường. |
| `2` | `stderr` | Output | Ghi lỗi và thông tin chẩn đoán. |

Các descriptor này là quy ước phổ biến, không phải lúc nào cũng trỏ tới terminal. Bên gọi có thể nối chúng tới file, pipe, socket hoặc thiết bị khác trước khi chương trình chạy.

```mermaid
flowchart LR
    IN[Keyboard / input file / pipe] -->|FD 0| P[Process]
    P -->|FD 1| OUT[Terminal / output file / pipe]
    P -->|FD 2| ERR[Terminal / error file / pipe]
```

Trên POSIX, `read(0, ...)` đọc stdin; `write(1, ...)` ghi stdout; `write(2, ...)` ghi stderr. Trong C stdio, các stream tương ứng thường là `stdin`, `stdout`, `stderr`.

## 16. Vì sao tách stdout và stderr?

Tách hai luồng cho phép pipeline xử lý kết quả mà vẫn giữ lỗi riêng.

Ví dụ:

```bash
tool --format json >result.json 2>tool-errors.log
```

- Kết quả được ghi vào `result.json`.
- Thông báo lỗi được ghi vào `tool-errors.log`.

Nếu chương trình ghi cả kết quả lẫn thông báo debug vào stdout, dữ liệu JSON/CSV hoặc output máy đọc có thể bị hỏng. Quy ước ghi kết quả vào stdout và chẩn đoán vào stderr giúp công cụ dễ kết hợp.

Không nên coi stderr chỉ dành cho lỗi nghiêm trọng; nó có thể chứa warning, progress hoặc diagnostic. Exit status mới là một tín hiệu riêng để biểu thị kết quả thực thi.

## 17. Redirection của shell

Shell có thể thay đổi nơi stdin/stdout/stderr trỏ tới trước khi chạy chương trình.

| Cú pháp | Tác dụng |
| --- | --- |
| `command < input.txt` | Đọc stdin từ file. |
| `command > output.txt` | Ghi stdout vào file, ghi đè file theo semantics shell. |
| `command >> output.txt` | Nối stdout vào cuối file. |
| `command 2> error.txt` | Ghi stderr vào file. |
| `command >out.txt 2>err.txt` | Tách stdout và stderr. |
| `command >/dev/null 2>&1` | Bỏ cả stdout và stderr trên hệ thống Unix có `/dev/null`. |

### Thứ tự redirection quan trọng

Shell xử lý các redirection theo thứ tự từ trái sang phải. Hai lệnh sau không tương đương:

```bash
command >out.log 2>&1
command 2>&1 >out.log
```

Ở lệnh thứ nhất:

1. FD 1 được chuyển tới `out.log`.
2. FD 2 được duplicate từ FD 1 hiện tại.
3. Cả stdout và stderr đều ghi vào `out.log`.

Ở lệnh thứ hai:

1. FD 2 được duplicate từ FD 1 ban đầu, thường là terminal.
2. FD 1 được chuyển tới `out.log`.
3. stdout vào file, stderr vẫn đi tới nơi stdout đã trỏ trước redirection.

Đây là lý do phải hiểu descriptor đang trỏ tới đâu tại từng thời điểm, không chỉ nhìn các ký hiệu redirection.

## 18. Pipe nối stdout của tiến trình này tới stdin của tiến trình khác

Pipe cho phép hai tiến trình trao đổi luồng byte mà không cần tạo file trung gian.

```bash
cat access.log | grep ' 500 ' | sort
```

Shell tạo các pipe và sắp xếp descriptor:

```mermaid
flowchart LR
    A[cat] -->|stdout / pipe 1| B[grep]
    B -->|stdout / pipe 2| C[sort]
    C -->|stdout| T[Terminal]
```

- stdout của `cat` nối tới đầu ghi pipe 1.
- stdin của `grep` nối tới đầu đọc pipe 1.
- stdout của `grep` nối tới pipe 2.
- stdin của `sort` nối tới đầu đọc pipe 2.

Pipe là luồng byte, không giữ ranh giới record hoặc message như message queue. Nếu ứng dụng cần framing, nó phải tự định nghĩa delimiter, length prefix hoặc cấu trúc dữ liệu.

### EOF và đóng đầu pipe không dùng

Reader nhận EOF khi mọi file descriptor tham chiếu tới đầu ghi của pipe đã được đóng và dữ liệu còn lại đã được đọc hết. Nếu parent hoặc child giữ thừa một bản sao đầu ghi, reader có thể chờ mãi dù tiến trình producer chính đã kết thúc.

Vì vậy, chương trình dùng `pipe()` và `fork()` phải đóng các đầu pipe không dùng trong cả parent và child. Đây là lỗi phổ biến gây pipeline treo.

### stderr trong pipeline

Trong Bash, `|` mặc định nối stdout của lệnh trước tới stdin của lệnh sau. `2>&1` có thể nối stderr vào cùng luồng trước khi pipe được thiết lập:

```bash
command 2>&1 | tee combined.log
```

Bash cũng hỗ trợ `|&` để nối cả stdout và stderr của lệnh trước vào pipe; cú pháp và hành vi chi tiết phụ thuộc shell.

## 19. File descriptor, fork và exec

Trên POSIX, `fork()` tạo child với các descriptor tương ứng với parent. Các descriptor trong parent và child thường tham chiếu cùng open file description, nên file offset và file status flags có thể được chia sẻ.

Khi child gọi `exec()`:

- FD thường vẫn mở qua exec.
- FD có `FD_CLOEXEC` được đóng khi exec thành công.
- Các descriptor chuẩn 0, 1, 2 thường được giữ lại để chương trình mới tiếp tục dùng stdin/stdout/stderr.

Điều này cho phép shell chuẩn bị redirection trước rồi exec chương trình. Chương trình mới không cần biết shell đã nối stdout tới terminal, file hay pipe; nó chỉ ghi vào FD 1.

### Tạo pipe trong C

Ví dụ khái niệm:

```c
#include <stdio.h>
#include <stdlib.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

int main(void)
{
    int p[2];
    if (pipe(p) == -1) {
        perror("pipe");
        return 1;
    }

    pid_t pid = fork();
    if (pid == -1) {
        perror("fork");
        close(p[0]);
        close(p[1]);
        return 1;
    }

    if (pid == 0) {
        /* Child: đọc từ pipe */
        close(p[1]);
        if (p[0] != STDIN_FILENO) {
            if (dup2(p[0], STDIN_FILENO) == -1) {
                perror("dup2");
                _exit(127);
            }
            close(p[0]);
        }
        execlp("wc", "wc", "-l", (char *)NULL);
        perror("execlp");
        _exit(127);
    }

    /* Parent: ghi vào pipe */
    close(p[0]);
    write(p[1], "one\ntwo\n", 8);
    close(p[1]);
    waitpid(pid, NULL, 0);
    return 0;
}
```

Ví dụ minh họa luồng descriptor; chương trình thực tế cần kiểm tra giá trị trả về của `dup2()`, `write()` và các system call khác, xử lý partial write và lỗi `EINTR`. Parent đóng đầu ghi để child nhận EOF sau khi đọc hết dữ liệu.

## 20. Buffering trong stdio

`printf()` và `fprintf()` thường ghi qua buffer do thư viện C quản lý, không nhất thiết gọi `write()` cho mỗi lần in.

Các chế độ buffering phổ biến:

- **Unbuffered:** dữ liệu được chuyển đi gần như ngay lập tức qua thao tác output của stream.
- **Line-buffered:** buffer được flush khi gặp newline trong các điều kiện tương ứng.
- **Fully-buffered:** dữ liệu được giữ tới khi buffer đầy, được flush rõ ràng hoặc stream đóng.

Theo quy ước C phổ biến, `stdout` thường line-buffered khi gắn với terminal tương tác và fully-buffered khi chuyển hướng sang file/pipe; `stderr` không được fully-buffered. Cấu hình cụ thể có thể được thay đổi bằng `setvbuf()` hoặc thư viện.

Ví dụ:

```c
printf("processing...");
/* Có thể chưa thấy output ngay nếu stdout đang fully-buffered. */
fflush(stdout);
```

`fflush(stdout)` yêu cầu đẩy dữ liệu trong buffer của stream ra lớp I/O bên dưới. Nó không đồng nghĩa dữ liệu đã được ghi bền vững xuống ổ đĩa; durability cần cơ chế như `fsync()` và semantics của filesystem/storage khi phù hợp.

### Vì sao output bị trễ khi chạy qua pipe?

Một chương trình có thể hiển thị progress tức thời khi chạy trực tiếp trong terminal nhưng output bị gom lại khi chạy qua pipe. Nguyên nhân thường là stdout chuyển từ line-buffered sang fully-buffered. Có thể thêm newline, gọi `fflush()`, hoặc cấu hình buffering phù hợp nếu chương trình hỗ trợ.

Không nên dùng `stdbuf` như giải pháp phổ quát: nó phụ thuộc dynamic library/preload và không điều khiển được mọi chương trình, đặc biệt chương trình tự quản lý I/O hoặc dùng runtime khác.

## 21. Tránh lỗi buffering khi fork

Nếu tiến trình có dữ liệu trong stdio buffer rồi gọi `fork()`, child nhận bản sao buffer trong không gian địa chỉ của mình. Nếu cả parent và child cùng flush buffer đó, output có thể xuất hiện hai lần.

Ví dụ:

```c
printf("ready"); /* chưa có newline, có thể còn trong buffer */
fork();
```

Nếu cả hai tiến trình kết thúc bình thường và flush cùng bản sao buffer, chuỗi `ready` có thể được ghi hai lần. Cách xử lý thường là `fflush(NULL)` trước fork nếu cần flush mọi output stream, hoặc thiết kế child không flush buffer kế thừa ngoài ý muốn. Sau fork trong child, nếu exec thất bại, dùng `_exit()` trong đường lỗi để tránh flush lại buffer của parent.

## 22. Exit status khác stdout/stderr

Output mô tả điều chương trình ghi ra; **exit status** biểu thị kết quả kết thúc của tiến trình theo quy ước của hệ điều hành/shell.

Trong shell POSIX:

```bash
command
status=$?
printf 'exit status: %s\n' "$status"
```

Thông thường:

- `0` biểu thị thành công.
- Giá trị khác `0` biểu thị lỗi hoặc trạng thái đặc biệt do chương trình định nghĩa.
- Khi tiến trình kết thúc do signal, parent có thể quan sát thông tin termination riêng; shell thường biểu diễn thành status quy ước như `128 + signal number`.

Một chương trình có thể in lỗi ra stderr nhưng trả exit status 0 do bug; ngược lại, chương trình có thể không in gì nhưng trả status khác 0. Script tự động hóa nên kiểm tra exit status, không chỉ tìm từ “error” trong output.

Với pipeline, shell có quy tắc riêng về status tổng thể. Nhiều shell mặc định lấy status của lệnh cuối cùng trong pipeline; trong Bash có thể bật `set -o pipefail` để pipeline trả về status khác 0 của lệnh phải nhất bị lỗi (hoặc 0 nếu tất cả thành công). Điều này hữu ích khi script cần phát hiện lỗi ở một bước giữa pipeline.

## 23. CWD, environment và stdio trong service

Service manager thường khởi chạy tiến trình mà không có terminal tương tác. Vì vậy:

- stdin có thể là `/dev/null` hoặc một pipe/socket theo cấu hình.
- stdout/stderr có thể được chuyển vào journal hoặc file log.
- CWD có thể là `/`, thư mục service hoặc một thư mục được cấu hình.
- Environment chỉ gồm các biến được manager, unit file, environment file và cơ chế runtime cung cấp.

Trên POSIX, CWD là trạng thái của tiến trình và được các thread trong cùng process chia sẻ. Nếu một thread gọi `chdir()`, các thread khác cũng chịu ảnh hưởng khi phân giải pathname tương đối. Ứng dụng đa luồng thường nên tránh thay đổi CWD sau khi khởi tạo hoặc dùng directory FD/`openat()` để thao tác với thư mục xác định.

Nếu chương trình hoạt động khi chạy tay nhưng thất bại dưới systemd, kiểm tra:

```bash
systemctl show example.service -p Environment -p WorkingDirectory -p StandardInput -p StandardOutput -p StandardError
systemctl cat example.service
journalctl -u example.service -b
```

Các property hiển thị mô tả cấu hình unit; chúng không nhất thiết là bản dump đầy đủ mọi biến thực tế trong environment của process, nhất là biến được manager/runtime kế thừa hoặc bổ sung ở nơi khác. Output cũng có thể bị giới hạn hoặc che giá trị nhạy cảm tùy phiên bản/cấu hình. Tránh đưa secret vào output chia sẻ.

Trong container, kiểm tra `WORKDIR`, `ENV`, entrypoint, command và cách runtime nối stdin/stdout/stderr. Một ứng dụng ghi log vào file nội bộ có thể không xuất hiện trong log collector nếu container platform chỉ thu stdout/stderr.

`EnvironmentFile=` của systemd là file khai báo các phép gán biến theo cú pháp systemd; không nên coi nó là shell script có thể chạy lệnh, command substitution hoặc mọi cú pháp Bash. Hãy kiểm tra quy tắc quoting/escaping trong tài liệu systemd của phiên bản đang dùng.

## 24. Windows: command line, environment và current directory

Windows có mô hình khởi chạy khác POSIX ở một số điểm quan trọng:

- `CreateProcessW()` thường nhận command line dưới dạng một chuỗi Unicode, không phải mảng `argv` trực tiếp.
- Chương trình con hoặc runtime C/C++ phân tích chuỗi command line thành `argc/argv` theo quy tắc của runtime; chương trình có thể dùng parser khác.
- Environment được truyền dưới dạng environment block, thường là các chuỗi `NAME=value` kết thúc bằng NUL kép.
- `lpCurrentDirectory` trong `CreateProcessW()` có thể đặt working directory cho child; nếu không cung cấp, child thường kế thừa current directory của caller.
- Standard handles có thể được kế thừa hoặc chuyển hướng thông qua startup information và handle inheritance.

### Xem environment và thư mục trong PowerShell

```powershell
Get-ChildItem Env:
$env:PATH
Get-Location
```

Đặt biến cho process PowerShell hiện tại và tiến trình con:

```powershell
$env:APP_MODE = "test"
.\app.exe --verbose
```

Thay đổi `$env:APP_MODE` ảnh hưởng environment của PowerShell và các tiến trình con được khởi chạy sau đó; nó không thay đổi environment của các process độc lập khác.

Đổi thư mục:

```powershell
Set-Location C:\Services\Catalog
Get-Location
```

### Standard handles trên Windows

Windows cung cấp `GetStdHandle()` để lấy standard input/output/error handle. Khi tạo process, caller có thể dùng `STARTUPINFO` hoặc `STARTUPINFOEX` để chỉ định handle và cấu hình inheritance. Việc kế thừa handle cần được bật và giới hạn rõ ràng; không nên cho child kế thừa mọi handle đang mở nếu không cần.

## 25. Bảo mật: environment và command line có thể lộ dữ liệu

Environment và argv rất tiện nhưng không phải kho bí mật. Giá trị có thể xuất hiện trong:

- Danh sách process hoặc công cụ giám sát.
- `/proc/<pid>/environ`, `/proc/<pid>/cmdline` trên Linux trong phạm vi quyền cho phép.
- Log khởi chạy, crash report, telemetry hoặc debug output.
- Environment được kế thừa bởi tiến trình con không cần biết secret.
- Dump bộ nhớ hoặc hệ thống chẩn đoán.

Không nên truyền password, private key hoặc token dài hạn qua command line nếu có lựa chọn an toàn hơn. Environment cũng có thể bị đọc bởi tiến trình cùng user hoặc root tùy OS và quyền. Dùng secret manager, credential store, file được bảo vệ, socket/FD hoặc cơ chế cấp credential chuyên dụng khi phù hợp.

### Environment injection

Một số biến có thể thay đổi cách chương trình hoặc runtime hoạt động:

- `PATH`: quyết định executable nào được tìm thấy.
- `LD_PRELOAD`, `LD_LIBRARY_PATH`: ảnh hưởng dynamic loader trên một số hệ thống.
- `PYTHONPATH`: ảnh hưởng module Python được import.
- `NODE_OPTIONS`: thêm tùy chọn cho Node.js.
- `IFS` và biến shell khác: có thể ảnh hưởng script nếu xử lý không an toàn.
- Proxy variables: có thể chuyển traffic sang proxy khác.

Nếu chương trình chạy với quyền cao hoặc xử lý input không tin cậy, không nên kế thừa environment tùy tiện từ caller. Hãy tạo environment allowlist, đặt `PATH` an toàn, bỏ biến không cần thiết và dùng API exec trực tiếp thay vì ghép chuỗi lệnh qua shell.

### Tránh command injection

Khi ứng dụng gọi chương trình ngoài, truyền executable và argument array qua API như `execve()` hoặc API process tương đương sẽ tránh một lớp shell parsing. Nếu dùng `system()` hoặc tạo command string chạy qua shell, dữ liệu có ký tự shell như `;`, `$()`, backtick hoặc `&&` có thể bị diễn giải thành lệnh.

Không giải quyết command injection chỉ bằng cách thêm dấu nháy thủ công. Ưu tiên API nhận mảng đối số, xác thực input theo ngữ cảnh và tránh shell khi không cần tính năng shell.

## 26. Công cụ quan sát trên Linux

### Environment của shell hiện tại

```bash
env -i PATH=/usr/bin:/bin LANG=C ./app
env
printenv PATH
declare -p APP_MODE
```

`env -i` chạy chương trình với environment ban đầu rỗng rồi thêm các biến được nêu; hữu ích để kiểm tra phụ thuộc environment ẩn. `declare -p` là lệnh Bash để xem thuộc tính biến shell, bao gồm việc biến có được export hay không. Shell khác có công cụ tương ứng khác nhau.

### CWD và file descriptor của process

```bash
readlink /proc/1234/cwd
tr '\0' '\n' < /proc/1234/environ
tr '\0' ' ' < /proc/1234/cmdline
ls -l /proc/1234/fd
```

Các lệnh dùng PID ví dụ `1234`. Quyền đọc phụ thuộc user, ptrace access checks và cấu hình hệ thống. `/proc/<pid>/environ` phản ánh vùng environment ban đầu theo cách Linux cung cấp; việc chương trình sửa environment lúc chạy có thể không được thể hiện như một bản dump hoàn chỉnh hiện tại. Không dùng output đó làm nguồn xác thực duy nhất.

### Theo dõi lời gọi exec

```bash
strace -f -e trace=execve -s 200 -p 1234
```

`strace` có thể giúp quan sát tiến trình gọi executable nào và các đối số/environment được truyền trong lời gọi exec, nếu quyền và cấu hình cho phép. Trace có thể làm lộ secret; giới hạn thời gian, quyền truy cập và nơi lưu output.

## 27. Các lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Chạy tay được, chạy service không được | Environment khác, CWD khác, quyền khác, stdin không phải terminal | Kiểm tra unit, `WorkingDirectory`, `Environment`, journal và user service. |
| Không tìm thấy executable | `PATH` khác hoặc executable không có quyền | Dùng đường dẫn tuyệt đối, `command -v`, kiểm tra permission. |
| Không tìm thấy file cấu hình | Relative path được phân giải từ CWD khác | Kiểm tra `pwd`, `/proc/<pid>/cwd`, dùng absolute path hoặc `openat`. |
| Ứng dụng không thấy biến | Biến shell chưa export hoặc child được truyền envp khác | `printenv`, `env`, kiểm tra launcher/exec API. |
| Output bị trễ | stdout fully-buffered khi nối pipe/file | Kiểm tra terminal/pipe, newline, `fflush()` và buffering. |
| Pipeline không kết thúc | Một tiến trình còn giữ đầu ghi pipe | Kiểm tra FD và đóng các đầu pipe không dùng. |
| Error log trộn với output | Redirection `2>&1` đặt sai thứ tự | Kiểm tra thứ tự redirection từ trái sang phải. |
| Process con nhận secret không cần thiết | Environment/handle kế thừa quá rộng | Dùng environment allowlist, close-on-exec và handle inheritance có chọn lọc. |
| Lệnh bị lỗi `E2BIG` | argv và environment vượt giới hạn exec | Giảm dữ liệu truyền qua argv/env, dùng file hoặc IPC. |
| Service đọc nhầm file cùng tên | CWD hoặc mount namespace khác | Xác minh CWD, namespace và đường dẫn tuyệt đối. |

## 28. Quy trình chẩn đoán một tiến trình khởi chạy sai

Khi một chương trình chạy sai trong service hoặc pipeline, hãy thu thập các thuộc tính theo thứ tự:

1. **Executable:** đường dẫn thực tế nào được chạy? Có bị `PATH` chọn nhầm binary không?
2. **Arguments:** chương trình nhận bao nhiêu đối số và nội dung từng đối số là gì? Có bị shell tách khoảng trắng hoặc glob không?
3. **Environment:** biến bắt buộc có tồn tại, đúng giá trị và được export/truyền không?
4. **Working directory:** process bắt đầu ở thư mục nào? Relative path được phân giải ra đâu?
5. **stdin:** chương trình đọc từ terminal, file, pipe hay `/dev/null`? Có bị chờ input vô hạn không?
6. **stdout/stderr:** output được nối tới đâu? Có buffering hoặc redirection làm mất dấu lỗi không?
7. **Exit status:** process kết thúc với status nào? Có bị signal không?
8. **Inheritance:** child có nhận FD, handle hoặc environment không cần thiết không?
9. **Permissions/identity:** UID/GID, token hoặc quyền truy cập file/socket có giống khi chạy tay không?
10. **Runtime context:** service manager, container hoặc shell có thiết lập namespace, resource limit hay security policy khác không?

Ghi lại context thực tế của process, không chỉ command mà người vận hành nghĩ rằng đã chạy. Với lỗi khó tái hiện, log launcher arguments, CWD và các biến không nhạy cảm tại thời điểm start.

## 29. Bài tập tự kiểm tra

### Bài 1: Biến shell chưa export

Trong Bash, người dùng chạy:

```bash
APP_MODE=debug
./server
```

Vì sao `server` có thể không đọc được `APP_MODE`?

**Lời giải:** Biến chỉ tồn tại trong shell, chưa được export vào environment. Dùng `export APP_MODE` hoặc `APP_MODE=debug ./server` để truyền cho tiến trình con.

### Bài 2: Hai đối số hay một?

Shell chạy:

```bash
tool alpha "beta gamma"
```

Chương trình nhận bao nhiêu đối số ngoài `argv[0]`?

**Lời giải:** Hai đối số: `alpha` và `beta gamma`. Dấu nháy kép giữ khoảng trắng trong cùng một đối số.

### Bài 3: Environment có truyền ngược về parent không?

Child gọi `setenv("MODE", "test", 1)`. Parent có tự thấy `MODE=test` không?

**Lời giải:** Không. Environment của parent và child là các bản riêng sau fork; thay đổi của child không tự truyền ngược. Cần IPC nếu muốn báo dữ liệu về parent.

### Bài 4: Relative path trong service

Ứng dụng mở `config.json` thành công khi chạy từ `/srv/app`, nhưng thất bại khi chạy dưới systemd. Một nguyên nhân cần kiểm tra là gì?

**Lời giải:** CWD của service có thể khác `/srv/app`. Kiểm tra `WorkingDirectory=` và CWD thực tế; dùng đường dẫn tuyệt đối nếu phù hợp.

### Bài 5: Redirection thứ tự

Hai lệnh `cmd >out.log 2>&1` và `cmd 2>&1 >out.log` có cùng đưa stderr vào file không?

**Lời giải:** Không. Lệnh đầu chuyển stdout vào file rồi duplicate stderr theo stdout mới nên cả hai vào file. Lệnh sau duplicate stderr theo stdout cũ trước khi stdout được chuyển vào file.

### Bài 6: Pipe không nhận EOF

Consumer đọc pipe nhưng không bao giờ nhận EOF dù producer đã kết thúc. Một nguyên nhân phổ biến là gì?

**Lời giải:** Một tiến trình khác vẫn giữ file descriptor của đầu ghi pipe mở. Đóng mọi bản sao đầu ghi không dùng để reader nhận EOF sau khi dữ liệu được đọc hết.

### Bài 7: Output bị trễ

Một chương trình in progress ra stdout. Khi chạy trực tiếp thì thấy ngay, khi nối pipe thì output xuất hiện theo từng khối lớn. Vì sao?

**Lời giải:** stdout có thể chuyển từ line-buffered khi gắn terminal sang fully-buffered khi nối pipe. Thêm newline hoặc flush/configure buffering phù hợp.

### Bài 8: Chọn API chạy chương trình

Ứng dụng nhận tên tệp do người dùng cung cấp và cần gọi `grep` trên tệp đó. Vì sao truyền argument array qua `execve()` thường an toàn hơn ghép command string qua shell?

**Lời giải:** Argument array giữ dữ liệu người dùng trong một đối số theo ý định và không yêu cầu shell diễn giải ký tự điều khiển như `;`, `$()` hoặc `&&`. Vẫn cần kiểm tra input và đường dẫn theo chính sách ứng dụng.

## Ghi nhớ

- `argv` là mảng đối số mà chương trình nhận; shell phân tích dòng lệnh trước khi tạo mảng đó trên POSIX.
- `argv[0]` là quy ước do bên gọi cung cấp, không phải bằng chứng tuyệt đối về executable thực tế.
- Environment là các cặp `NAME=value` riêng cho mỗi tiến trình; biến shell chưa export thường không được truyền cho external command.
- `fork()` tạo child với environment ban đầu và CWD giống parent; `exec()` thay image nhưng dùng environment được cung cấp và giữ CWD hiện tại.
- `PATH` điều khiển tìm executable ở các API như `execvp()`; launcher nhạy cảm nên dùng đường dẫn và environment có kiểm soát.
- CWD do kernel quản lý; `PWD` chỉ là biến theo quy ước shell. Relative path được phân giải từ CWD hoặc directory FD.
- FD `0`, `1`, `2` lần lượt là stdin, stdout và stderr theo quy ước Unix; chúng có thể trỏ tới terminal, file, pipe hoặc thiết bị khác.
- Redirection được shell xử lý trước khi exec; thứ tự `2>&1` và `>` ảnh hưởng nơi stderr được gửi.
- Pipe là luồng byte; reader chỉ nhận EOF khi mọi đầu ghi đã đóng và dữ liệu còn lại đã đọc hết.
- Buffering có thể làm output bị trễ khi stdout chuyển từ terminal sang pipe/file; dùng newline, `fflush()` hoặc cấu hình phù hợp.
- Exit status độc lập với stdout/stderr; script cần kiểm tra mã thoát thay vì chỉ đọc nội dung output.
- Environment, argv và inherited handles có thể làm lộ secret; dùng allowlist, quyền tối thiểu và API process không qua shell khi có thể.
