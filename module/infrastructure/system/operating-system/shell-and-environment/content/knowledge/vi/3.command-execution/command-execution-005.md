# Tạo tiến trình và chuyển giao đối số

Khi bạn nhập `git status --short`, chạy một tệp script Bash hay gọi `subprocess.run` trong Python, hệ điều hành có thể tạo một **tiến trình mới** để thực thi chương trình. Một phần quan trọng của quá trình này là **chuyển giao đối số** từ bên gọi sang chương trình được chạy. Nếu không hiểu ranh giới giữa shell, tiến trình và đối số, bạn dễ gặp lỗi với đường dẫn chứa khoảng trắng, tùy chọn bắt đầu bằng dấu gạch ngang, dấu nháy, biến môi trường hoặc dữ liệu người dùng.

Trong chương **Thực thi lệnh** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`, bài này tập trung vào việc một chương trình được khởi chạy và nhận dữ liệu như thế nào. Kiến thức này là nền tảng để dùng shell, cấu hình `PATH`, xử lý mã thoát, pipeline và viết script tự động hóa an toàn, dễ kiểm tra trên Bash và PowerShell.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **dòng lệnh**, **tiến trình**, **chương trình thực thi** và **danh sách đối số**.
- Mô tả luồng từ shell phân tích lệnh đến hệ điều hành khởi chạy chương trình và chương trình đọc đối số.
- Giải thích vai trò của `argv`, `argv[0]`, dấu nháy, mở rộng biến và `PATH`.
- Phân biệt việc **tạo tiến trình con** với **thay thế tiến trình** bằng `exec` trong Bash.
- Truyền đối số chứa khoảng trắng và ký tự đặc biệt đúng cách trong Bash, PowerShell và Python.
- Nhận biết những khác biệt cơ bản giữa POSIX/Linux và Windows trong việc khởi chạy tiến trình.
- Tránh các lỗi do ghép chuỗi lệnh hoặc đưa đầu vào không tin cậy vào shell.

## 2. Từ một dòng lệnh đến chương trình đang chạy

Một **chương trình thực thi** là mã và dữ liệu đã được lưu thành tệp hay dạng thực thi mà hệ điều hành có thể nạp. **Tiến trình (process)** là một thực thể đang thực thi chương trình, có trạng thái riêng như PID, môi trường, thư mục làm việc, bộ nhớ, các luồng vào/ra và mã kết thúc.

**Dòng lệnh** là văn bản bạn nhập hoặc gửi cho shell. Dòng này có thể chứa nhiều thành phần **thuộc cú pháp shell**, không nhất thiết được chuyển nguyên văn cho chương trình. **Đối số (arguments)** là những giá trị riêng lẻ mà chương trình nhận được khi khởi chạy.

Ví dụ với Bash:

~~~bash
git -C "/home/lan/my project" status --short
~~~

Shell phải xác định chương trình `git`, giữ `/home/lan/my project` thành **một đối số**, rồi truyền các thành phần theo thứ tự cho Git. Các dấu nháy kép là cú pháp của shell; chúng không trở thành một phần của đường dẫn mà Git nhận.

Mô hình tổng quát:

~~~mermaid
flowchart TD
    A["Người dùng / script đưa ra lệnh"] --> B["Shell phân tích cú pháp và mở rộng"]
    B --> C["Xác định lệnh: builtin, function hay chương trình ngoài"]
    C -->|Builtin / function| D["Shell xử lý trong ngữ cảnh của nó"]
    C -->|Chương trình ngoài| E["Hệ điều hành khởi chạy chương trình"]
    E --> F["Tiến trình nhận đối số và môi trường"]
    F --> G["Tiến trình xử lý, ghi stdout / stderr"]
    G --> H["Tiến trình kết thúc, bên gọi nhận mã thoát"]
~~~

Sơ đồ mô tả trường hợp thông thường. Một ứng dụng như Python có thể khởi chạy chương trình **trực tiếp qua API hệ điều hành** mà không cần shell phân tích một dòng văn bản trung gian. Trong Bash, một số lệnh như `cd` và `export` là **builtin** và được xử lý trong chính shell, không tạo tiến trình chương trình bên ngoài theo cách như `git`.

## 3. Từng lớp chịu trách nhiệm gì?

Xét:

~~~bash
grep -n -- "$pattern" "$log_file" > matches.txt 2> errors.txt
~~~

| Thành phần | Bên xử lý | Tác động |
| --- | --- | --- |
| `grep` | Shell tìm và khởi chạy chương trình; sau đó `grep` xử lý tác vụ | Chọn chương trình cần chạy |
| `"$pattern"` | Shell mở rộng biến thành **một đối số** | Giá trị mẫu tìm kiếm |
| `"$log_file"` | Shell mở rộng biến thành **một đối số** | Tên tệp, kể cả khi chứa khoảng trắng |
| `-n`, `--` | `grep` | Tùy chọn in số dòng và kết thúc danh sách tùy chọn |
| `> matches.txt` | Shell thiết lập redirection | Chuyển stdout vào tệp |
| `2> errors.txt` | Shell thiết lập redirection | Chuyển stderr vào tệp |

Điều quan trọng là **hai kiểu phân tích khác nhau**:

1. Shell phân tích ngôn ngữ của **chính shell**: khoảng trắng phân tách từ, dấu nháy, mở rộng biến, thay thế lệnh, redirection, pipeline và các toán tử.
2. Chương trình được khởi chạy đọc **đối số đã được chuyển giao**, rồi tự quyết định chuỗi nào là tùy chọn, tên tệp, lệnh con hoặc dữ liệu.

Chẳng hạn, `--short` có ý nghĩa với `git status` nhưng không phải từ khóa của Bash. Tương tự, ký hiệu `|` thường là toán tử pipeline của shell, không tự động được thêm vào danh sách đối số của chương trình.

## 4. `argc`, `argv` và ranh giới đối số

Trên các hệ POSIX, chương trình viết bằng C thường nhận điểm vào dạng:

~~~c
int main(int argc, char *argv[])
{
    /* argc: số phần tử đối số.
       argv: mảng chuỗi, phần tử cuối argv[argc] là NULL. */
    return 0;
}
~~~

Theo quy ước phổ biến:

- `argc` là số phần tử của danh sách `argv`, **bao gồm cả phần tử `argv[0]`**.
- `argv[0]` thường là tên hoặc đường dẫn được bên gọi dùng để nhận diện chương trình; **không nên mặc định nó luôn là đường dẫn thực tuyệt đối**.
- `argv[1]`, `argv[2]`, ... là các đối số tiếp theo, theo đúng thứ tự bên gọi cung cấp.
- Đối số chứa khoảng trắng vẫn là **một phần tử duy nhất** nếu bên gọi đã truyền nó như một phần tử.
- Trên POSIX, các chuỗi đối số không chứa byte NUL vì NUL được dùng để kết thúc chuỗi.

Ví dụ:

~~~bash
python3 show_args.py alpha "two words" --mode=fast
~~~

Với `show_args.py` như sau:

~~~python
import sys

for index, value in enumerate(sys.argv):
    print(f"argv[{index}] = {value!r}")
~~~

Đầu ra dạng:

~~~text
argv[0] = 'show_args.py'
argv[1] = 'alpha'
argv[2] = 'two words'
argv[3] = '--mode=fast'
~~~

Ở đây `"two words"` là **một đối số**. Chương trình không tự cần biết người dùng đã dùng dấu nháy nào để giữ nó nguyên vẹn.

Trong một số môi trường, cách hình thành `argv[0]` phụ thuộc ngôn ngữ, trình khởi chạy hoặc nền tảng. Ví dụ trên là một chương trình Python được gọi trực tiếp theo kiểu thông dụng; đừng dùng `argv[0]` làm chứng cứ duy nhất cho đường dẫn thực của chương trình.

### Dấu nháy bảo vệ ranh giới, không nhất thiết được truyền đi

Trong Bash, nếu:

~~~bash
file="/tmp/log files/app.log"
python3 show_args.py "$file"
~~~

thì Python nhận một đối số `/tmp/log files/app.log`. Các dấu nháy kép được Bash dùng để ngăn phân tách từ và mở rộng tên tệp ngoài ý muốn, sau đó **bị loại bỏ** trong quá trình chuẩn bị đối số.

Nếu bỏ dấu nháy:

~~~bash
python3 show_args.py $file
~~~

Bash thường phân tách giá trị biến thành nhiều đối số ở những vị trí có ký tự phân tách theo `IFS`. Vì vậy đường dẫn `/tmp/log files/app.log` có thể trở thành hai phần tử. Đây là lỗi **chuẩn bị đối số ở shell**, không phải lỗi của chương trình Python.

## 5. Bash xử lý câu lệnh trước khi gọi chương trình

Ở mức khái quát, Bash thực hiện các bước như phân tích cú pháp, mở rộng từ, loại bỏ dấu nháy cú pháp và chuẩn bị redirection. Với một lệnh đơn giản, kết quả cuối cùng là tên lệnh cùng danh sách đối số dùng để thực thi.

Các cơ chế cần nhận biết:

| Cơ chế trong Bash | Ví dụ | Ý nghĩa đối với đối số |
| --- | --- | --- |
| Mở rộng biến | `"$dir"` | Truyền giá trị biến làm một đối số khi dùng dấu nháy kép |
| Thay thế lệnh | `"$(pwd)"` | Dùng đầu ra của lệnh để tạo giá trị; với dấu nháy kép tránh phân tách từ |
| Globbing | `*.log` | Mẫu có thể được shell mở rộng thành nhiều tên tệp |
| Word splitting | `$value` không có dấu nháy | Có thể làm một giá trị trở thành nhiều từ |
| Quote removal | `"a b"` | Truyền `a b` như một đối số, không kèm dấu nháy cú pháp |
| Redirection | `> out.txt` | Thiết lập luồng, không phải đối số thông thường |

Ví dụ:

~~~bash
printf '<%s>\n' "one two"
printf '<%s>\n' one two
~~~

Đầu ra:

~~~text
<one two>
<one>
<two>
~~~

Cùng là `printf` nhưng **số lượng đối số** khác nhau, nên kết quả khác nhau.

### Dấu nháy đơn và nháy kép

~~~bash
name="Lan Nguyen"

printf '%s\n' "$name"  # Mở rộng biến; giữ khoảng trắng.
printf '%s\n' '$name'  # In nguyên văn $name.
~~~

Trong Bash, dấu nháy đơn thường ngăn các phép mở rộng; dấu nháy kép cho phép một số phép mở rộng như biến nhưng bảo vệ ranh giới đối số. Quy tắc có ngoại lệ và chi tiết riêng theo ngữ cảnh; không nên suy rằng tất cả dấu nháy đều hoạt động giống nhau trên mọi shell.

### Truyền toàn bộ tham số của script bằng `"$@"`

Giả sử cần viết wrapper chuyển nguyên vẹn đối số cho Git:

~~~bash
#!/usr/bin/env bash
set -euo pipefail
exec git "$@"
~~~

Lưu thành `git-wrapper.sh` rồi gọi:

~~~bash
bash git-wrapper.sh -C "/home/lan/my project" status --short
~~~

Trong Bash:

- `"$@"` mở rộng thành **mỗi tham số vị trí là một đối số riêng biệt**, kể cả khi có khoảng trắng; nếu không có tham số thì không tạo đối số.
- `"$*"` bên trong dấu nháy kép thường ghép các tham số lại thành **một chuỗi**, nên không thay thế được `"$@"` khi cần chuyển giao nguyên các ranh giới.
- `$@` không có dấu nháy có thể khiến tham số bị phân tách từ và globbing thêm lần nữa.
- `exec` ở đây thay thế tiến trình shell bằng chương trình Git nếu việc khởi chạy thành công; sẽ được giải thích kỹ hơn ở mục 8.

**Nguyên tắc hữu ích:** wrapper Bash chuyển toàn bộ đối số cho một chương trình ngoài thường dùng `"$@"`, không dùng `$*`.

## 6. Hệ điều hành tạo tiến trình và nạp chương trình thế nào?

### POSIX/Linux: `fork`, `exec` và `posix_spawn`

Trên Unix/Linux, mô hình truyền thống thường gồm hai thao tác:

1. **`fork()`** tạo một tiến trình con từ tiến trình hiện tại; tiến trình cha và con tiếp tục thực thi từ vị trí tương ứng sau lời gọi. Hệ điều hành quản lý tài nguyên và quan hệ cha/con; chi tiết bộ nhớ thường được tối ưu bằng copy-on-write.
2. **`execve()`** hoặc một hàm cùng họ `exec` **thay ảnh chương trình đang chạy** của tiến trình gọi bằng ảnh chương trình mới. Đây không phải là “tạo thêm một PID mới”; khi thành công, lệnh cũ không tiếp tục sau `exec`.

Một số API cũng có **`posix_spawn()`** để khởi chạy chương trình mới theo quy cách khác; shell hoặc thư viện có thể dùng các kỹ thuật triển khai khác nhau. Vì vậy, nói “mỗi lệnh ngoài luôn gọi `fork` rồi `exec`” là một mô hình học tập hữu ích nhưng **không phải quy tắc bắt buộc của mọi shell, phiên bản hay hệ điều hành**.

~~~mermaid
flowchart TD
    A["Shell đang chạy (PID cha)"] --> B{"Cần chạy chương trình ngoài"}
    B --> C["Tạo ngữ cảnh tiến trình con / spawn"]
    C --> D["Chuẩn bị argv, env, cwd, luồng I/O"]
    D --> E["Nạp chương trình thực thi"]
    E --> F["Chạy main / entry point"]
    F --> G["Thoát với exit status"]
    G --> H["Shell có thể wait và đọc trạng thái"]
~~~

Trong mô hình POSIX, lời gọi thực thi có thể nhận **mảng đối số** `argv` và **môi trường** `envp`. Các luồng chuẩn và những file descriptor được phép kế thừa cũng là một phần của ngữ cảnh tiến trình. `execve` không tự tìm tên chương trình theo `PATH`; các hàm tiện ích như `execvp` hoặc lớp gọi của shell có thể thực hiện việc tìm kiếm này.

### Windows: khởi chạy tiến trình và dòng lệnh native

Trên Windows, API phổ biến để khởi chạy tiến trình là **`CreateProcessW`**. Khác với giao diện `execve` trên POSIX, API này có thể nhận **chuỗi command line** cho tiến trình mới. Chương trình đích hoặc runtime của nó quyết định cách phân tách chuỗi đó thành các đối số kiểu `argv`.

Điều này có hệ quả quan trọng:

- **Windows không quy định duy nhất một thuật toán `argv` cho tất cả chương trình native.** Nhiều chương trình C/C++ theo quy tắc của CRT, nhưng ứng dụng dùng runtime khác có thể phân tích khác.
- PowerShell phải chuyển dữ liệu mà người dùng nhập thành câu lệnh để truyền cho chương trình native; hành vi quoting/argument passing có sự khác biệt theo phiên bản PowerShell và chế độ tương thích.
- Một câu lệnh Bash đúng cú pháp **không tự động** chuyển sang PowerShell, `cmd.exe` hay một ứng dụng gọi `CreateProcessW` trực tiếp.

Mục tiêu khi viết script đa nền tảng là **giữ đúng ranh giới đối số** cho từng API/command host, không phụ thuộc vào việc sao chép nguyên một chuỗi lệnh văn bản qua các môi trường khác nhau.

## 7. Chương trình con kế thừa những gì?

Khi tạo một tiến trình mới, ngoài đường dẫn chương trình và danh sách đối số, bên gọi còn thiết lập hoặc cho kế thừa nhiều thành phần ngữ cảnh:

| Thành phần | Vai trò | Cách kiểm tra |
| --- | --- | --- |
| **PID, PPID** | Nhận diện tiến trình và quan hệ cha/con | `ps` trên Unix; `Get-Process` trên PowerShell |
| **Working directory (cwd)** | Nơi diễn giải đường dẫn tương đối | `pwd`; `Get-Location` |
| **Environment variables** | Thông tin cấu hình như `PATH`, `HOME`, locale | `env`; `$env:PATH` |
| **argv** | Các tham số vị trí và tùy chọn | `sys.argv` trong Python, tham số chương trình |
| **stdin/stdout/stderr** | Các kênh giao tiếp chuẩn | Redirection, pipeline |
| **Tài nguyên được phép kế thừa** | File descriptors/handles theo cấu hình | Tùy API tạo tiến trình |

Không phải **mọi biến shell** đều tự thành biến môi trường:

~~~bash
local_value="only-in-shell"
export shared_value="available-to-children"

bash -c 'printf "local=%s shared=%s\n" "$local_value" "$shared_value"'
~~~

Trong điều kiện không có cấu hình đặc biệt, giá trị `shared_value` được Bash con kế thừa qua môi trường, còn `local_value` chỉ là biến shell không được export.

Đối với `PATH`, cần nhớ hai vấn đề độc lập:

1. **Tìm chương trình:** khi gọi tên ngắn như `git`, shell hoặc thư viện tìm file thực thi theo quy tắc tương ứng, thường tham khảo `PATH`.
2. **Chuyển PATH cho chương trình:** khi `PATH` có mặt trong môi trường xuất ra, tiến trình con nhận một bản sao giá trị đó khi khởi chạy.

Cùng một script có thể hoạt động khi gọi từ terminal nhưng thất bại trong cron, CI hoặc service nếu những tiến trình cha cung cấp các giá trị môi trường và thư mục làm việc khác nhau. Giải pháp là xác định rõ environment/cwd cần thiết thay vì giả định mọi công cụ đọc cùng cấu hình shell tương tác.

## 8. Tạo tiến trình con và thay thế tiến trình với `exec`

Trong Bash, hai ví dụ sau nhìn giống nhau nhưng không cùng mô hình tiến trình:

~~~bash
# Chạy chương trình ngoài như một lệnh thông thường.
git status --short
printf 'Da quay lai Bash\n'
~~~

Shell thông thường khởi chạy/wait chương trình ngoài và sau khi lệnh hoàn tất sẽ tiếp tục `printf`.

~~~bash
# Thay thế chính Bash bằng Git.
exec git status --short
printf 'Dong nay khong chay neu exec thanh cong\n'
~~~

Khi `exec git ...` thành công, tiến trình Bash thực thi `exec` **bị thay thế** bằng Git; dòng `printf` sau đó không chạy. Nếu `exec` thất bại, Bash xử lý theo quy tắc của shell và các tùy chọn hiện hành, vì vậy không giả định nó luôn tiếp tục theo cùng cách.

**Vì sao nên dùng `exec` trong script wrapper?** Ví dụ một script chỉ chuẩn bị môi trường rồi khởi chạy ứng dụng chính:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

export APP_MODE=production
exec python3 app.py "$@"
~~~

Lệnh `exec` tránh giữ lại thêm một lớp Bash chờ phía ngoài khi ứng dụng chính có thể trực tiếp thay thế nó. Cách này thường hữu ích trong entrypoint của container hoặc tiến trình supervisor, nhưng script cần kiểm tra mọi thao tác chuẩn bị trước khi đến `exec`.

### Một số ngoại lệ cần biết

- `cd` là builtin Bash: đổi thư mục của **chính shell** nên không cần chạy một tiến trình `cd` ngoài.
- `( cd /tmp; pwd )` chạy trong **subshell environment**: thay đổi thư mục không ảnh hưởng shell cha; trên Bash, cách shell triển khai subshell có thể khác nhau theo tối ưu hóa.
- `source file.sh` hoặc `. file.sh` chạy nội dung trong **shell hiện tại** và có thể thay đổi biến, hàm, thư mục hiện hành.
- `bash file.sh` khởi chạy **một Bash riêng** để thực thi script, nên các thay đổi biến không tự quay lại shell cha.

Chạy lệnh trong subshell, chạy chương trình ngoài và thay thế tiến trình bằng `exec` là ba trường hợp cần phân biệt khi đọc script.

## 9. Truyền đối số an toàn từ Python

Khi chương trình Python cần gọi CLI, nên ưu tiên **danh sách đối số** với `subprocess.run`:

~~~python
import subprocess

repo_dir = "/home/lan/my project"

result = subprocess.run(
    ["git", "-C", repo_dir, "status", "--short"],
    check=True,
    capture_output=True,
    text=True,
)
print(result.stdout)
~~~

Các phần tử danh sách tương ứng với các đối số riêng biệt. Đường dẫn có khoảng trắng vẫn là **một phần tử**, không cần bao quanh bằng dấu nháy của shell trong giá trị Python. `check=True` làm Python ném `CalledProcessError` khi chương trình trả mã thoát khác 0; `capture_output=True` thu stdout/stderr để xử lý.

Nếu muốn kiểm soát nơi chạy và môi trường:

~~~python
import os
import subprocess

env = os.environ.copy()
env["APP_MODE"] = "test"

completed = subprocess.run(
    ["python3", "worker.py", "--file", "data file.csv"],
    cwd="/opt/project",
    env=env,
    check=False,
    capture_output=True,
    text=True,
)

print("returncode:", completed.returncode)
print("stdout:", completed.stdout)
print("stderr:", completed.stderr)
~~~

Ví dụ giả định máy có `python3`, thư mục `/opt/project` và `worker.py`; thay bằng các giá trị thực tế của môi trường.

**Tránh** ghép đầu vào người dùng thành chuỗi lệnh qua `shell=True`:

~~~python
# Mẫu dễ gặp lỗi hoặc injection: không dùng với dữ liệu đầu vào không tin cậy.
import subprocess

user_path = "data file.csv"
subprocess.run("cat " + user_path, shell=True)
~~~

Với cách ghép chuỗi, dấu cách làm sai ranh giới đối số; ký tự điều khiển shell như dấu chấm phẩy hoặc `$()` còn có thể bị diễn giải thành lệnh bổ sung. Dùng danh sách đối số cùng `shell=False` (mặc định) khi gọi chương trình ngoài là lựa chọn tốt cho hầu hết tác vụ.

Nếu thực sự cần pipeline hoặc wildcard của shell, hãy thiết kế việc gọi cẩn thận; nhiều pipeline có thể viết bằng các API xử lý dữ liệu hoặc nhiều tiến trình được nối rõ ràng mà không cần thực thi dữ liệu người dùng như mã shell.

## 10. Truyền đối số trong PowerShell

PowerShell có cú pháp gọi lệnh riêng. Để gọi chương trình ngoài bằng tên chương trình được lưu trong biến, dùng **toán tử gọi `&`**:

~~~powershell
$program = 'git'
$repo = 'C:\Work\my project'

& $program -C $repo status --short
$exitCode = $LASTEXITCODE
Write-Output "Git exit code: $exitCode"
~~~

`$repo` là một giá trị chuỗi, nên khoảng trắng bên trong đường dẫn không tự động tạo hai đối số PowerShell. Tuy nhiên, khi gọi các **ứng dụng native**, chi tiết ghép đối số và dấu nháy gửi sang process Windows có thể thay đổi theo phiên bản PowerShell. Trên các bản PowerShell hiện đại, cấu hình `$PSNativeCommandArgumentPassing` có ảnh hưởng tới việc truyền đối số native; Windows PowerShell 5.1 sử dụng cách xử lý cũ. Nên thử nghiệm những ca chứa dấu nháy lồng, chuỗi rỗng hoặc backslash cuối đường dẫn trên chính phiên bản triển khai.

### Chuyển tiếp danh sách đối số

PowerShell cũng hỗ trợ **mảng đối số**:

~~~powershell
$gitArgs = @('-C', 'C:\Work\my project', 'status', '--short')
& git @gitArgs
Write-Output "Exit code: $LASTEXITCODE"
~~~

Ở đây `@gitArgs` *splat* các phần tử của mảng làm đối số cho lệnh, giúp code dễ đọc và giữ danh sách có cấu trúc. Không nhầm với Bash `"$@"`: chúng thuộc **hai ngôn ngữ khác nhau**, dù cùng hướng tới việc giữ ranh giới đối số.

Lưu ý `Start-Process` có `-ArgumentList` nhưng cách nó tạo command-line cho ứng dụng native có những quy tắc riêng. Khi cần truyền phức tạp các giá trị chứa khoảng trắng/dấu nháy, phải hiểu cách `Start-Process` ghép tham số thay vì mặc định mọi phần tử `-ArgumentList` được bảo toàn y hệt POSIX `argv`. Trong nhiều trường hợp, gọi trực tiếp bằng `&` và mảng đối số dễ kiểm tra hơn.

### Mã thoát trong PowerShell

Sau **chương trình ngoài**, `$LASTEXITCODE` chứa mã thoát native gần nhất. `$?` là giá trị Boolean phản ánh thành công của pipeline gần nhất theo cơ chế của PowerShell, nên không thay thế trực tiếp `$LASTEXITCODE` khi cần biết mã nguyên từ CLI.

Với **cmdlet** (ví dụ `Get-ChildItem`), cơ chế báo lỗi của PowerShell khác chương trình native: cmdlet có thể phát sinh lỗi kết thúc hoặc không kết thúc, và `$LASTEXITCODE` không phải thước đo trạng thái cmdlet.

## 11. Vì sao dùng dấu nháy vẫn có thể sai?

Dấu nháy trong shell giúp **giữ ranh giới đối số**, nhưng chương trình đích vẫn có thể hiểu một chuỗi là **tùy chọn** thay vì dữ liệu.

Giả sử người dùng cung cấp một tên tệp bắt đầu bằng dấu `-`. Nếu CLI hỗ trợ quy ước `--` để kết thúc tùy chọn, có thể viết:

~~~bash
grep -n -- "$pattern" "$file"
~~~

`--` do **grep** nhận và xử lý, không phải toán tử của Bash. Một số CLI không hỗ trợ `--`, lúc đó phải dùng cú pháp do chương trình quy định hoặc thêm đường dẫn phù hợp để không bị nhầm với tùy chọn, chẳng hạn `./-filename` trên Unix.

### Các lỗi phổ biến và nguyên nhân

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/sửa |
| --- | --- | --- |
| Đường dẫn có khoảng trắng trở thành nhiều tham số | Dùng biến Bash không có dấu nháy | Dùng `"$path"`; kiểm tra số lượng đối số |
| Dấu `*` bị mở rộng thành nhiều tệp | Globbing của shell | Dùng dấu nháy khi muốn giữ nguyên ký tự `*` |
| CLI hiểu tên tệp `-a` thành tùy chọn | Cách CLI phân tích đối số | Sử dụng `--` nếu được hỗ trợ |
| Script chạy được trong terminal nhưng không trong CI | `PATH`, cwd, môi trường, quyền hoặc shell khác | Ghi nhận môi trường và trạng thái tiến trình |
| Bị chèn thêm lệnh ngoài dự kiến | Ghép chuỗi rồi thực thi qua shell | Dùng danh sách đối số, tránh `eval` và `shell=True` với dữ liệu không tin cậy |
| Truyền tham số qua PowerShell sang native CLI bị sai dấu nháy | Chế độ argument passing khác phiên bản | Xem `$PSVersionTable` và thử với chương trình in argv |
| Chương trình chạy rồi script không tiếp tục | Dùng `exec` thay thế tiến trình | Đọc lại mục đích của `exec`; bỏ `exec` nếu cần xử lý sau lệnh |
| Lỗi `command not found` | Shell không tìm thấy chương trình | Kiểm tra `PATH`, `command -v` và đường dẫn tuyệt đối |

**Không** dùng `eval` để “sửa” việc truyền tham số khi đã có sẵn danh sách đối số. Việc phân tích chuỗi thành mã shell lần thứ hai thường tạo thêm lỗi quoting và rủi ro injection.

## 12. Thực hành từng bước

### Bài A — Quan sát các ranh giới đối số

Tạo `show_args.py`:

~~~python
import sys

print("Số đối số sau tên script:", len(sys.argv) - 1)
for index, value in enumerate(sys.argv):
    print(index, repr(value))
~~~

Thực hiện trong Bash:

~~~bash
python3 show_args.py one "two words" "*.log"
python3 show_args.py one two words *.log
~~~

**Quan sát:** lệnh thứ nhất truyền chuỗi `two words` thành một phần tử và giữ `*.log` nguyên văn. Lệnh thứ hai tách `two` và `words`; `*.log` có thể được mở rộng thành tên tệp phù hợp nếu tồn tại, hoặc giữ nguyên tùy cấu hình globbing. Số đối số thực tế phụ thuộc tệp trong thư mục hiện tại.

Tiếp theo thử trong PowerShell:

~~~powershell
python show_args.py one 'two words' '*.log'
~~~

Cú pháp dấu nháy và mở rộng wildcard khi gọi native command trong PowerShell có quy tắc khác Bash. Hãy xem **đầu ra `sys.argv` thực tế** thay vì suy theo thói quen từ một shell khác.

### Bài B — Quan sát tiến trình cha/con

Trên Linux hoặc một hệ Unix hỗ trợ `ps`, thử:

~~~bash
printf 'Shell PID: %s\n' "$$"
bash -c 'printf "Child Bash PID: %s\n" "$$"; printf "Parent PID: %s\n" "$PPID"'
~~~

Giá trị PID có thể thay đổi giữa các lần chạy. Trên một số shell hoặc môi trường, cách tối ưu hóa quá trình thực thi có thể ảnh hưởng chi tiết tiến trình; bài tập chủ yếu giúp quan sát khái niệm **bên gọi** và **tiến trình được gọi**.

Trên PowerShell, có thể xem PID hiện tại:

~~~powershell
Write-Output "PowerShell PID: $PID"
Get-Process -Id $PID
~~~

Để khảo sát tiến trình con cụ thể trên Windows, có thể dùng các công cụ giám sát tiến trình hoặc API quản trị thích hợp thay vì suy quan hệ cha/con chỉ từ hai PID bất kỳ.

### Bài C — So sánh gọi chương trình và thay thế tiến trình

Trong Bash, thử từ **một tệp script riêng**:

~~~bash
#!/usr/bin/env bash

printf 'Before\n'
exec echo "Running replacement program"
printf 'After\n'
~~~

Kết quả mong đợi là có `Before` và `Running replacement program`, nhưng **không có** `After` nếu `exec` thành công.

Sau đó sửa thành:

~~~bash
#!/usr/bin/env bash

printf 'Before\n'
echo "Running ordinary command"
printf 'After\n'
~~~

Lần này thường có cả `After`. Đừng chạy `exec` trực tiếp trong shell tương tác đang dùng cho công việc quan trọng: thao tác này có thể **thay thế chính phiên shell**.

### Bài D — Bài toán tự động hóa an toàn

Bạn được cung cấp một đường dẫn từ người dùng: `/tmp/user data.txt`. Hãy viết Python gọi CLI ngoài và truyền đường dẫn này dưới dạng **một đối số** mà không ghép lệnh thành chuỗi.

Một hướng trả lời:

~~~python
import subprocess

input_path = "/tmp/user data.txt"

result = subprocess.run(
    ["wc", "-l", "--", input_path],
    check=True,
    capture_output=True,
    text=True,
)
print(result.stdout)
~~~

Ví dụ `wc`, tùy chọn `-l` và `--` phù hợp trên nhiều hệ Unix; không mặc định `wc` hiện diện trên mọi Windows. Trên hệ không có `wc`, thay chương trình bằng CLI thực tế hỗ trợ tham số thích hợp.

## 13. Ghi nhớ

Khi shell gọi một chương trình, **văn bản người dùng gõ không được chuyển nguyên xi**: shell phân tích và chuẩn bị tên chương trình, danh sách đối số, các luồng và môi trường theo ngữ pháp của nó. Chương trình mới tiếp tục **tự hiểu các đối số** đã nhận. Trên POSIX, API thường cung cấp `argv` như một mảng chuỗi; trên Windows, cơ chế truyền dòng lệnh native và cách runtime phân tách đối số có thể khác.

Để tự động hóa ổn định, hãy **giữ ranh giới đối số** (Bash: `"$@"`, biến có dấu nháy; Python: danh sách với `subprocess.run`; PowerShell: gọi trực tiếp và mảng tham số), xác định `PATH`/cwd/environment, kiểm tra mã thoát và chỉ dùng `exec` khi thật sự muốn thay thế tiến trình. Khi gặp lỗi, phân biệt **shell chuẩn bị đối số**, **hệ điều hành tạo tiến trình**, và **CLI diễn giải đối số** trước khi sửa.
