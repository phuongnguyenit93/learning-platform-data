# Quan hệ kế thừa giữa tiến trình cha và tiến trình con

Khi mở terminal, chạy một lệnh, khởi động script hay gọi chương trình khác, hệ điều hành phải cung cấp cho tiến trình mới một **môi trường thực thi** (*environment*). Môi trường gồm các cặp **tên–giá trị** như `PATH`, `HOME`, `LANG` và những biến do người dùng hoặc ứng dụng định nghĩa. Hiểu tiến trình **cha** (*parent process*) truyền môi trường cho tiến trình **con** (*child process*) như thế nào giúp giải thích vì sao một lệnh thấy biến còn lệnh khác không thấy, vì sao cấu hình PATH trong một tab không tự lan sang tab khác và cách viết script Bash/PowerShell dễ kiểm tra.

Trong chương **Biến môi trường**, nguyên tắc cần nhớ là:

> **Tiến trình con nhận môi trường ban đầu khi được khởi chạy. Sau đó môi trường của cha và con độc lập: sửa môi trường ở một bên không tự cập nhật bên còn lại.**

Cần phân biệt **biến nội bộ của shell**, **biến môi trường được truyền khi khởi chạy tiến trình**, và **các cơ chế truyền dữ liệu khác** như đối số, stdin/stdout, file hay IPC. Bài này minh họa bằng Bash, PowerShell, quy trình chạy script, lệnh `PATH`, pipeline và mã thoát.

## 1. Tiến trình cha, tiến trình con và môi trường

Một **tiến trình** là chương trình đang thực thi với tài nguyên và trạng thái riêng. Khi chương trình A tạo chương trình B, ta thường gọi A là **cha** và B là **con**. Một tiến trình con có PID riêng; cha có thể chờ con hoàn thành, nhận mã thoát hoặc trao đổi dữ liệu qua pipe, file, socket và các cơ chế khác.

Ví dụ mô hình thường gặp:

~~~text
Ứng dụng terminal
    └── Bash tương tác (process P)
          ├── git status          (process C1)
          ├── python3 worker.py   (process C2)
          └── bash build.sh       (process C3)

Môi trường ban đầu của C1, C2, C3:
được xây dựng từ môi trường được P truyền ở thời điểm tạo từng process.

Sau khi khởi chạy:
P sửa biến ──X──> C1, C2, C3 đang chạy
C2 sửa biến ──X──> P hoặc C1
~~~

Mũi tên `──X──>` thể hiện **không có cập nhật môi trường tự động** giữa các tiến trình đã chạy. Trên hệ thống POSIX, một lệnh bên ngoài thường được khởi chạy qua cơ chế `fork`/`exec` hoặc cơ chế tạo process tương đương; hệ điều hành chuyển danh sách biến môi trường cho ảnh tiến trình mới. Trên Windows, khi tạo process qua API như `CreateProcess`, tiến trình mới nhận **environment block** được cung cấp, thường xuất phát từ môi trường của tiến trình tạo nó.

Điểm quan trọng: cha **có thể chọn, sửa hoặc thay hẳn** môi trường được truyền khi tạo con. Vì vậy, “con luôn nhận tất cả biến từ cha” là cách nói quá đơn giản. Những công cụ như `env -i`, `sudo`, container runtime, service manager, shell profile và API tạo process có thể giới hạn hoặc tạo lại môi trường.

### 1.1. Biến môi trường có kiểu dữ liệu gì?

Về giao diện chương trình thông thường, biến môi trường là các **giá trị chuỗi** gắn với tên. Ở POSIX, môi trường truyền cho chương trình có dạng dãy chuỗi `NAME=value` kết thúc bằng NUL; tên không được chứa `=` và tên/giá trị không thể chứa byte NUL. Trên Windows, environment block dùng chuỗi theo quy ước Windows và có những chi tiết đặc thù về Unicode/case sensitivity.

Ví dụ:

~~~text
APP_MODE=development
LOG_LEVEL=info
APP_PORT=8080
PATH=/usr/local/bin:/usr/bin:/bin
~~~

Giá trị `APP_PORT=8080` vẫn là **chuỗi**, không tự biến thành số nguyên. Ứng dụng cần phân tích và xác thực giá trị trước khi sử dụng. Một biến có tên giống nhau nhưng giá trị khác nhau ở hai process là điều hoàn toàn bình thường.

## 2. Bash: biến shell khác biến được export

Bash quản lý các biến trong ngữ cảnh của nó. Khi gán một biến:

~~~bash
COURSE_MODE='practice'
printf 'Parent sees: %s\n' "$COURSE_MODE"
~~~

Shell hiện tại thấy biến `COURSE_MODE`. Nhưng biến chưa được đánh dấu `export` thì một **chương trình con được thực thi** thông thường không nhận biến ấy trong môi trường.

Kiểm tra:

~~~bash
COURSE_MODE='practice'

# Bash cha thay thế biến trước khi chạy printf.
printf 'Parent shell: %s\n' "$COURSE_MODE"

# Một Bash mới nhận môi trường đã truyền từ cha.
bash -c 'printf "Child shell: %s\n" "${COURSE_MODE-<unset>}"'
~~~

Với điều kiện shell con không tự tạo biến cùng tên qua cấu hình khởi động, kết quả dự kiến:

~~~text
Parent shell: practice
Child shell: <unset>
~~~

Trong ví dụ, `${COURSE_MODE-<unset>}` là cú pháp Bash trả giá trị dự phòng `<unset>` khi biến chưa được định nghĩa. Dấu ngoặc nhọn giúp trình bày rõ tên biến và trường hợp không tồn tại.

Bây giờ đánh dấu biến cho môi trường con:

~~~bash
export COURSE_MODE='practice'

bash -c 'printf "Child shell: %s\n" "$COURSE_MODE"'
~~~

Kết quả dự kiến:

~~~text
Child shell: practice
~~~

`export` **không gửi thông điệp trực tiếp** tới các tiến trình con đã chạy. Nó đánh dấu biến để Bash đưa biến ấy vào môi trường của **những chương trình được khởi chạy về sau**.

Có hai cách tương đương để đánh dấu một biến Bash là export:

~~~bash
COURSE_MODE='practice'
export COURSE_MODE

# Hoặc gán và export trong cùng câu lệnh:
export COURSE_MODE='practice'
~~~

Không phải mọi biến shell đều là biến môi trường. Ngược lại, khi Bash khởi chạy từ một môi trường chứa biến hợp lệ, Bash thường nhập chúng thành biến shell với thuộc tính export tương ứng.

## 3. Tự kiểm chứng biến mà chương trình con thật sự nhận

Chỉ chạy `echo "$COURSE_MODE"` trong shell hiện tại **không chứng minh** chương trình con nhận được biến, vì shell cha tự mở rộng `$COURSE_MODE` trước khi gọi lệnh.

Hãy đặt phần đọc biến **bên trong shell con**:

~~~bash
COURSE_VISIBLE='yes'
COURSE_PRIVATE='only-parent'

export COURSE_VISIBLE

bash -c '
    printf "visible=%s\n" "${COURSE_VISIBLE-<unset>}"
    printf "private=%s\n" "${COURSE_PRIVATE-<unset>}"
'
~~~

Kết quả trong điều kiện bình thường:

~~~text
visible=yes
private=<unset>
~~~

Cũng có thể dùng `printenv` trên môi trường có công cụ này:

~~~bash
export COURSE_VISIBLE='yes'
printenv COURSE_VISIBLE

# Nếu chưa export, biến nội bộ của shell không xuất hiện trong
# environment truyền cho một tiến trình printenv mới.
COURSE_PRIVATE='only-parent'
printenv COURSE_PRIVATE
~~~

Một số lệnh trả mã thoát khác 0 khi không tìm thấy biến. Nếu cần kiểm tra ở script có `set -e`, hãy đặt thao tác trong điều kiện `if` thay vì để tình huống “biến không có” vô tình dừng toàn bộ script.

### 3.1. Xem ID tiến trình để hiểu quan hệ cha–con

Trong Bash:

~~~bash
printf 'Parent Bash PID: %s\n' "$BASHPID"

bash -c '
    printf "Child Bash PID: %s\n" "$BASHPID"
    printf "Child parent PID: %s\n" "$PPID"
'
~~~

Thông thường PID của hai Bash khác nhau, và `PPID` của shell con là PID tiến trình trực tiếp đã tạo nó. Tuy nhiên `PPID` có thể thay đổi ý nghĩa nếu quan hệ process bị điều chỉnh khi cha thoát; trình tạo process trung gian hoặc shell tối ưu câu lệnh cũng có thể làm cách quan sát khác dự kiến.

Trong Bash, `$$` thường biểu thị PID của shell chính nhưng có thể giữ nguyên trong một số *subshell*; `BASHPID` thể hiện tiến trình Bash thực thi hiện tại. PID giúp quan sát nhưng **một con số PID giống/khác không tự chứng minh mọi thuộc tính của môi trường**.

## 4. Thời điểm kế thừa: nhận bản môi trường ban đầu khi được tạo

Giả sử cha đặt `APP_MODE=before` rồi khởi chạy một process con. Sau khi con đã khởi chạy, cha đổi thành `APP_MODE=after`. Con vẫn giữ bản môi trường riêng được cung cấp lúc nó bắt đầu, trừ khi chính con có cơ chế riêng để nhận cấu hình cập nhật.

Thí nghiệm Bash:

~~~bash
export APP_MODE='before'

bash -c '
    sleep 1
    printf "Child APP_MODE=%s\n" "$APP_MODE"
' &
child_pid=$!

# Đổi môi trường của Bash cha sau khi đã khởi chạy con.
export APP_MODE='after'

wait "$child_pid"
printf 'Parent APP_MODE=%s\n' "$APP_MODE"
~~~

Kết quả thường là:

~~~text
Child APP_MODE=before
Parent APP_MODE=after
~~~

`sleep 1` chỉ trì hoãn việc **đọc và in** của con; nó không làm con “nhận lại” môi trường từ cha khi thức dậy. `wait` đợi tiến trình đã khởi chạy hoàn thành và trả trạng thái của nó. Thứ tự các thông báo được kiểm soát ở đây bằng `wait`; trong chương trình bất đồng bộ thực tế, thứ tự log có thể khác tùy cách đồng bộ.

**Chiều ngược lại cũng không tự xảy ra:** nếu con gọi `export APP_MODE=child-value`, giá trị trong cha vẫn không đổi.

## 5. Con không thể tự sửa biến môi trường của cha

Thí nghiệm Bash:

~~~bash
export APP_MODE='parent'

bash -c '
    export APP_MODE="child"
    printf "Inside child: %s\n" "$APP_MODE"
'

printf 'Back in parent: %s\n' "$APP_MODE"
~~~

Kết quả:

~~~text
Inside child: child
Back in parent: parent
~~~

Khi Bash con thay đổi môi trường của nó, thay đổi đó thuộc về tiến trình con và những tiến trình do con tạo **sau đó**. Nó không được đồng bộ ngược về Bash cha.

Nếu thật sự cần **nhận dữ liệu từ chương trình con**, hãy dùng một kênh rõ ràng:

- **stdout** hoặc pipeline cho dữ liệu kết quả;
- **mã thoát** cho trạng thái thành công/thất bại;
- **file** hoặc database cho dữ liệu cần lưu/chia sẻ;
- **socket, pipe, IPC** cho giao tiếp giữa tiến trình dài hạn;
- **giao thức cấu hình** rõ ràng, nếu hệ thống cần cập nhật trạng thái khi đang chạy.

Ví dụ cha nhận kết quả từ stdout của con:

~~~bash
result=$(bash -c 'printf "computed-value"')
printf 'Parent received via stdout: %s\n' "$result"
~~~

`result=$(...)` lưu đầu ra chuẩn của lệnh vào biến trong shell cha. Đây là **truyền dữ liệu qua stdout**, không phải tiến trình con trực tiếp sửa biến môi trường cha. Command substitution loại bỏ các ký tự xuống dòng ở cuối đầu ra; không dùng cách này cho dữ liệu nhị phân tùy ý.

Để lấy trạng thái thất bại rõ ràng:

~~~bash
if bash -c 'exit 7'; then
    printf 'Command succeeded\n'
else
    code=$?
    printf 'Command failed, code=%s\n' "$code" >&2
fi
~~~

Mã thoát `7` là tín hiệu trạng thái, không phải biến môi trường. Cách phân biệt này quan trọng khi viết pipeline và script tự động hóa.

## 6. Một process con được tạo sau khi cha đổi biến thì sao?

Nếu Bash cha sửa một biến export **trước** khi khởi chạy con thứ hai, con thứ hai có thể nhận giá trị mới:

~~~bash
export LOG_LEVEL='info'
bash -c 'printf "First child: %s\n" "$LOG_LEVEL"'

export LOG_LEVEL='debug'
bash -c 'printf "Second child: %s\n" "$LOG_LEVEL"'
~~~

Kết quả dự kiến:

~~~text
First child: info
Second child: debug
~~~

Điểm khác biệt giữa hai child là **thời điểm tạo**. Không phải hai tiến trình tự trao đổi biến với nhau.

Khi một terminal emulator tạo tab mới, tab đó thường được khởi chạy từ **ứng dụng terminal**, không phải từ Bash đang chạy trong tab cũ. Do đó, việc bạn export `LOG_LEVEL` trong tab A **không mặc nhiên truyền** biến sang tab B. Thay đổi một file profile và mở shell mới cũng không tự bảo đảm ứng dụng terminal hoặc service manager đang chạy đã nhận biến môi trường mới ở cấp hệ điều hành.

## 7. Biến dùng cho một lệnh mà không sửa môi trường shell cha

Trong Bash, một phép gán đứng trước một lệnh bên ngoài có thể dùng để thiết lập môi trường cho **lần gọi đó**:

~~~bash
# Giả định APP_MODE chưa có trước đoạn minh họa.
APP_MODE='test' bash -c 'printf "Child sees: %s\n" "$APP_MODE"'

printf 'Parent afterward: %s\n' "${APP_MODE-<unset>}"
~~~

Với điều kiện ban đầu `APP_MODE` chưa tồn tại, cha vẫn báo `<unset>`. Cú pháp này rất hữu ích khi muốn thử một chương trình với cấu hình riêng mà không thay đổi cấu hình của cả shell.

Một cách rõ ràng khác trên nhiều hệ Unix-like là dùng công cụ `env`:

~~~bash
env APP_MODE='test' LOG_LEVEL='debug' \
  bash -c 'printf "%s / %s\n" "$APP_MODE" "$LOG_LEVEL"'
~~~

Lệnh `env` tạo môi trường phù hợp để khởi chạy chương trình con. Nó không sửa môi trường shell tương tác đã gọi `env`. Trong Bash, cú pháp gán biến trước **builtin/function** có một số quy tắc phạm vi riêng và có thể khác giữa shell/POSIX mode; khi học kế thừa process, hãy dùng **lệnh ngoài** hoặc `bash -c` để quan sát rõ ràng.

### 7.1. Khi cần loại bỏ một biến khỏi môi trường con

Trên hệ có `env -u`:

~~~bash
export LOG_LEVEL='debug'

env -u LOG_LEVEL bash -c \
  'printf "Child LOG_LEVEL=<%s>\n" "${LOG_LEVEL-<unset>}"'

printf 'Parent LOG_LEVEL=%s\n' "$LOG_LEVEL"
~~~

Kết quả dự kiến cho thấy con không nhận `LOG_LEVEL`, còn cha vẫn giữ `debug`. Tùy chọn `-u` là khả năng của các triển khai `env` phổ biến, không nên mặc định mọi hệ có cùng bộ tùy chọn.

Với môi trường sạch hơn:

~~~bash
# Ví dụ giới hạn: chỉ truyền PATH và APP_MODE cho child.
env -i PATH='/usr/bin:/bin' APP_MODE='test' \
  bash -c 'printf "%s\n" "$APP_MODE"'
~~~

`env -i` bỏ các biến thừa kế mặc định. Lệnh này chỉ là ví dụ trong môi trường thử nghiệm: đường dẫn `bash`, `PATH`, cấu hình ngôn ngữ hoặc các biến thiết yếu khác có thể khác trên hệ thống thực tế, khiến ứng dụng không hoạt động như mong đợi.

## 8. Phân biệt subshell, script chạy riêng và source

Trong Bash, các cơ chế trông giống “chạy lệnh khác” nhưng có cách chia sẻ trạng thái khác nhau.

| Cách chạy | Tiến trình/đặc điểm | Ảnh hưởng tới biến shell cha |
| --- | --- | --- |
| `bash script.sh` | Chạy một Bash mới bằng tiến trình riêng | Chỉ nhận biến môi trường được truyền; sửa trong script không phản hồi ngược |
| `./script.sh` | Chạy script như chương trình, dùng interpreter theo shebang nếu áp dụng | Không tự sửa biến của shell gọi |
| `source script.sh` hoặc `. script.sh` | Thực thi nội dung script trong ngữ cảnh shell hiện tại | Có thể sửa biến, hàm, cwd, option của shell gọi |
| `( commands )` | Subshell environment của shell hiện tại | Có thể thấy biến shell đang có; sửa trong subshell không phản hồi ngược |
| `{ commands; }` | Nhóm lệnh trong ngữ cảnh shell hiện tại | Sửa biến có thể tồn tại sau nhóm |
| `exec program ...` | Thay chương trình đang chạy trong process hiện tại, không tạo child theo nghĩa thông thường | Shell trước đó không còn để nhận kết quả |

### 8.1. Subshell thấy cả biến chưa export

Trong Bash:

~~~bash
local_only='visible-in-subshell'

(
    printf 'Subshell sees: %s\n' "$local_only"
    local_only='changed-inside-subshell'
)

printf 'Parent still sees: %s\n' "$local_only"
~~~

Kết quả dự kiến:

~~~text
Subshell sees: visible-in-subshell
Parent still sees: visible-in-subshell
~~~

Điều này **không mâu thuẫn** với quy tắc `export`. Một Bash subshell tạo từ chính shell đang chạy có trạng thái shell được sao chép/phân nhánh, nên có thể thấy biến chưa export. Nhưng một **chương trình ngoài mới** như `bash -c` hoặc `python3` chỉ nhận các biến môi trường được cung cấp khi thực thi.

`$(...)` thường chạy trong ngữ cảnh subshell và không làm phép gán bên trong thay đổi shell cha. Pipeline cũng có thể đặt một số lệnh ở subshell; Bash có tùy chọn `lastpipe` ảnh hưởng cách chạy phần tử cuối, nên đừng dựa vào phép gán biến ở pipeline để cập nhật shell cha khi yêu cầu tính di động.

### 8.2. Source là thực thi trong cùng shell, cần thận trọng

Ví dụ giả sử file `settings.sh` chứa:

~~~bash
COURSE_MODE='practice'
export COURSE_MODE
~~~

Nếu gọi:

~~~bash
source ./settings.sh
printf '%s\n' "$COURSE_MODE"
~~~

Biến có thể được đặt trong Bash **đang chạy**, vì `source` không tạo một Bash process con mới. Đây là cách có chủ đích để nạp cấu hình shell. Không source file không tin cậy: file được thực thi như code, có quyền truy cập và khả năng sửa trạng thái của shell hiện tại.

## 9. PowerShell: biến thường và biến môi trường

PowerShell có **biến PowerShell** và **biến trong environment provider**:

~~~powershell
# Biến trong ngữ cảnh PowerShell.
$localValue = 'only-this-session'

# Biến môi trường process.
$env:COURSE_MODE = 'practice'

"PowerShell local value: $localValue"
"Environment value: $env:COURSE_MODE"
~~~

Chương trình con nhận `COURSE_MODE` qua environment block, nhưng **không tự nhận** biến PowerShell `$localValue`.

Nếu có PowerShell 7 (lệnh `pwsh`), thử:

~~~powershell
$localValue = 'only-parent'
$env:COURSE_MODE = 'practice'

pwsh -NoProfile -Command 'Write-Output $env:COURSE_MODE'
pwsh -NoProfile -Command 'Write-Output $localValue'
~~~

Ở PowerShell con, dòng đầu thường in `practice`. Dòng thứ hai không in giá trị `only-parent` vì biến `$localValue` không phải biến môi trường và PowerShell con không chia sẻ biến nội bộ với process cha. Trong môi trường chỉ có **Windows PowerShell 5.1**, có thể chạy executable `powershell.exe` phù hợp thay cho `pwsh`; startup profile, cách xử lý native command và version có thể khác.

Kiểm tra process:

~~~powershell
"Parent PowerShell PID: $PID"
pwsh -NoProfile -Command 'Write-Output "Child PID: $PID"'
~~~

`$PID` là biến tự động của PowerShell. Process mới thường có PID khác; thay đổi `$env:COURSE_MODE` trong con không tự sửa môi trường PowerShell cha.

### 9.1. Một số lưu ý về scope và nền tảng

- **`$variable`** là biến PowerShell. Scope của function/script/runspace và scope của **process** không giống nhau.
- **`$env:NAME`** truy cập biến môi trường của process PowerShell hiện tại thông qua environment provider.
- Trên **Windows**, tên biến môi trường thường được xử lý không phân biệt hoa/thường; trên Linux/macOS, tên biến phân biệt hoa/thường theo quy tắc nền tảng.
- PowerShell có thể truy cập `Env:` qua `Get-ChildItem Env:`, nhưng lệnh liệt kê toàn bộ môi trường có thể làm lộ token và cấu hình nhạy cảm trên màn hình/log.
- `$env:PATH` thay đổi trong một PowerShell process không tự cập nhật tab PowerShell khác hay process con đã chạy.

Có thể xóa biến môi trường trong process PowerShell hiện tại bằng cách thao tác environment provider; cần cân nhắc version nếu đặt giá trị `$null` hoặc chuỗi rỗng vì cách xử lý đã thay đổi giữa các phiên bản PowerShell. Với script đa phiên bản, kiểm thử rõ hành vi *unset* và *empty* theo runtime đích.

## 10. PATH cũng tuân theo quy tắc kế thừa

`PATH` là biến môi trường quan trọng cho **tìm executable theo tên lệnh**. Trong Bash, các thư mục thường được phân tách bằng dấu hai chấm (`:`). Trong Windows, dấu phân tách thông thường là chấm phẩy (`;`).

Một ví dụ Bash:

~~~bash
printf 'Parent PATH: %s\n' "$PATH"

# Chỉ child nhận PATH bổ sung qua env.
env PATH="$HOME/tools:$PATH" \
  bash -c 'printf "Child PATH: %s\n" "$PATH"'

printf 'Parent PATH after child: %s\n' "$PATH"
~~~

Nếu `HOME` và thư mục `tools` phù hợp môi trường, con nhìn thấy PATH có thêm thư mục; cha giữ nguyên PATH ban đầu. Việc thay đổi PATH giúp child tìm lệnh ở các thư mục khác nhưng **không cài đặt** chương trình và không chứng minh một executable chắc chắn tồn tại.

Trong PowerShell:

~~~powershell
$originalPath = $env:PATH

# Thay đổi chỉ trong process PowerShell hiện tại.
$env:PATH = "$HOME\tools$([System.IO.Path]::PathSeparator)$env:PATH"

# Kiểm tra nơi tìm thấy lệnh.
Get-Command git -ErrorAction SilentlyContinue

# Khôi phục giá trị của process hiện tại.
$env:PATH = $originalPath
~~~

`[System.IO.Path]::PathSeparator` lấy dấu phân tách theo nền tảng. Đường dẫn `$HOME\tools` ở đây minh họa cú pháp PowerShell, cần kiểm tra thực tế trên OS đang dùng.

Hai tab terminal có thể dùng cùng file profile hoặc environment block khởi đầu nên PATH giống nhau, nhưng thay đổi PATH ở một tab **không tự lan** sang tab kia. Nếu một job CI, service, IDE hoặc terminal đã mở từ trước không tìm thấy lệnh mới, hãy xem môi trường của **process khởi chạy job** và cách hệ điều hành/service manager tạo process.

## 11. Startup file, terminal profile và cấu hình lâu dài

Một điều thường gây nhầm là **môi trường được kế thừa khi tạo process** khác với **cấu hình được đọc bởi shell lúc khởi động**.

Ví dụ với Bash:

- Bash **interactive non-login** thường đọc `~/.bashrc`.
- Bash **interactive login** đọc file profile tương ứng như `/etc/profile` và file profile người dùng theo thứ tự quy định.
- Bash **non-interactive** không đơn giản đọc `~/.bashrc` như interactive Bash; có cơ chế riêng như `BASH_ENV` trong điều kiện áp dụng.

Khi một shell mới khởi động, startup file có thể **tạo hoặc ghi đè** biến mà process vừa nhận từ cha. Vì vậy, hai Bash process có cùng môi trường được truyền ban đầu chưa chắc có trạng thái cuối giống nhau nếu dùng các chế độ khởi động khác.

PowerShell cũng có profile như `$PROFILE` và khả năng chạy `-NoProfile`. Một terminal profile có thể chỉ định executable, arguments, thư mục khởi đầu và biến môi trường riêng.

Trên Windows, thay đổi biến ở mức user/machine bằng GUI hoặc công cụ như `setx` thường nhằm tác động đến **process sẽ được tạo sau này**, chứ không làm cập nhật tức thì mọi chương trình đang chạy. Ứng dụng terminal đang mở có thể vẫn dùng environment block cũ khi tạo tab mới; cách hoạt động cụ thể còn tùy launcher và cấu hình. Không dùng `setx` để tùy tiện nối PATH trong script nếu chưa hiểu hành vi lưu trữ và giới hạn của công cụ.

**Cách kiểm chứng đúng:** đo trực tiếp ở process nhận môi trường, thay vì suy luận từ việc đã sửa một file cấu hình hoặc cửa sổ giao diện.

## 12. Môi trường không phải kênh dữ liệu hai chiều

Các thành phần dưới đây liên quan đến process, nhưng không đồng nghĩa biến môi trường:

| Cơ chế | Dòng thông tin chính | Dùng khi nào |
| --- | --- | --- |
| Environment | Giá trị ban đầu cha/caller truyền lúc tạo process | Cấu hình runtime, PATH, chế độ chạy |
| Command-line arguments | Caller truyền tham số cho lệnh | Tên file, option, tham số cho một lần gọi |
| stdin | Luồng dữ liệu đưa vào process | Nội dung cần xử lý, dữ liệu pipeline |
| stdout | Luồng kết quả từ process | Kết quả máy đọc được, ghép pipeline |
| stderr | Luồng chẩn đoán/lỗi | Ghi log lỗi tách với dữ liệu chính |
| Exit status | Process thông báo kết quả kết thúc | Quyết định bước tiếp theo của script |
| File/database | Dữ liệu có thể tồn tại ngoài vòng đời process | Cấu hình, state, trao đổi dữ liệu bền vững |
| IPC/socket | Kênh giao tiếp giữa process | Trạng thái động hoặc tương tác lâu dài |

Trong Bash, pipeline:

~~~bash
printf 'one\ntwo\n' | grep 'two'
~~~

truyền **byte qua stdout/stdin** giữa các lệnh, không truyền thay đổi biến môi trường của lệnh bên trái sang lệnh bên phải. Ở PowerShell, pipeline cmdlet có thể truyền **object** trong process/runspace phù hợp, còn native executable vẫn sử dụng giao diện process của nó. Không nên suy rằng pipeline đồng nghĩa với “cùng môi trường đã cập nhật”.

Thư mục hiện tại (`pwd`/`Get-Location`) cũng là trạng thái process/shell; khi gọi process con, thư mục làm việc thường có thể được kế thừa hoặc chỉ định riêng, nhưng **nó không phải biến môi trường `PWD` đáng tin cậy trong mọi chương trình**. Trên Unix-like, kernel quản lý working directory; `PWD` chỉ là cách shell biểu diễn vị trí logic.

## 13. Trường hợp đặc biệt: sudo, SSH, container và CI

Quy tắc cha–con vẫn là điểm xuất phát, nhưng cách khởi chạy có thể **lọc, thêm, sửa hoặc tạo lại môi trường**:

### 13.1. sudo và thay đổi danh tính

Trên hệ Unix-like, `sudo` thường áp dụng chính sách bảo mật với environment, chẳng hạn giữ lại một số biến và bỏ những biến khác. Việc cha đã `export` biến không chứng minh chương trình chạy dưới `sudo` chắc chắn thấy biến đó. Cách giữ/chuyển biến phụ thuộc chính sách `sudoers` và cấu hình máy.

Không nên mặc định truyền toàn bộ môi trường vào chương trình đặc quyền vì có thể vô tình chuyển PATH hoặc giá trị nhạy cảm vào ngữ cảnh có quyền cao.

### 13.2. SSH

Lệnh:

~~~bash
ssh learner@server.example.com 'printenv APP_MODE'
~~~

chạy trên **máy từ xa**. Biến `APP_MODE` ở shell cục bộ không mặc định được gửi qua SSH; cơ chế chuyển biến có thể yêu cầu cấu hình phía client (`SendEnv`) và server (`AcceptEnv`), và còn có thể bị điều chỉnh bởi shell/profile trên máy đích.

### 13.3. Container

Container runtime có thể tạo môi trường riêng, ví dụ người vận hành chỉ định biến qua cấu hình container hoặc tham số `-e` của một số CLI. Không nên giả định container nhận toàn bộ biến của shell host. Tương tự, biến trong một process container không tự cập nhật môi trường của process khác.

### 13.4. CI, scheduler và service manager

CI runner, cron, Windows Task Scheduler, systemd hoặc một IDE có thể là **bên tạo process thực tế**. Môi trường job thường được xây từ cấu hình runtime và tham số triển khai, không nhất thiết giống terminal tương tác nơi developer thử lệnh. Khi debug lỗi `command not found` hay thiếu `API_URL`, cần đo ở chính process/job thất bại.

## 14. Bảo mật khi kế thừa môi trường

Môi trường phù hợp cho nhiều cấu hình không bí mật, nhưng **không mặc định là kho lưu bí mật an toàn**. Trên một số hệ thống, môi trường có thể bị ghi ra log, báo cáo chẩn đoán, công cụ quan sát process hoặc vô tình truyền cho những child không cần biết giá trị.

Nguyên tắc sử dụng:

1. **Chỉ truyền biến cần thiết** cho child, đặc biệt khi gọi chương trình ngoài từ môi trường có token.
2. **Không in toàn bộ môi trường** vào log CI hay output hỗ trợ kỹ thuật nếu chưa rà soát secret.
3. **Không đặt dữ liệu không tin cậy vào chuỗi lệnh để dùng `eval`**; truyền qua đối số hoặc stdin như dữ liệu, quote pathname đúng cách.
4. **Không coi environment là dữ liệu đã xác thực:** child phải kiểm tra kiểu, miền giá trị, đường dẫn và quyền hạn trước khi dùng.
5. **Hiểu sự khác nhau giữa secret manager, file bảo vệ và biến môi trường:** lựa chọn phương thức theo khả năng của nền tảng, vòng đời secret và mô hình đe dọa.
6. **Dọn môi trường cho subprocess khi phù hợp**, nhưng không vô tình xóa các biến hệ thống cần thiết như PATH, HOME, locale hoặc cấu hình runtime.

Ví dụ: một chương trình gọi công cụ bên ngoài có thể dùng API tạo process với danh sách biến môi trường riêng để tránh chuyển toàn bộ secret của parent. API thực tế khác nhau theo Python, Java, Go, .NET và hệ điều hành.

## 15. Các lỗi thường gặp và cách xác minh

| Hiện tượng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| Shell in được biến, child không nhận | Biến chỉ tồn tại trong shell, chưa export | Dùng `bash -c`/`printenv` để kiểm tra ở child |
| Tab A thấy biến nhưng tab B không | Tab B không phải child của Bash A | Kiểm tra process khởi chạy tab B và startup profile |
| Đổi biến ở cha nhưng child đang chạy vẫn thấy cũ | Môi trường của child được tạo từ trước | Khởi chạy child mới hoặc dùng kênh cấu hình động |
| Script đặt biến nhưng terminal gọi script không đổi | Script chạy process riêng | Trả dữ liệu qua stdout/file hoặc source script được tin cậy khi thật sự cần |
| Script chạy qua CI không tìm thấy lệnh | PATH của runner khác terminal tương tác | In PATH có kiểm soát và kiểm tra `command -v`/`Get-Command` |
| Bash subshell thấy biến chưa export | Subshell sao chép trạng thái shell | Phân biệt `( ... )` với `bash -c` |
| Lệnh chạy qua `sudo`/SSH không nhận biến | Chính sách môi trường ở ranh giới bảo mật | Kiểm tra cấu hình chuyển biến tại điểm khởi chạy |
| Child trả trạng thái lỗi nhưng `$?` trong cha đổi | Đã chạy lệnh khác trước khi đọc mã thoát | Kiểm tra mã thoát ngay hoặc dùng `if command` |
| Hai child có PATH khác nhau | Được tạo tại thời điểm/cấu hình khác nhau | Đo PATH bên trong từng child |
| PowerShell không thấy `$variable` trong `pwsh` mới | Biến PowerShell không tự chuyển thành environment | Dùng `$env:VARIABLE` nếu phù hợp |

### Quy trình chẩn đoán ngắn

1. Xác định **process nào** đang đọc biến và process nào đã khởi tạo nó.
2. Xác định giá trị đến từ **environment lúc tạo process** hay từ startup script/profile.
3. Kiểm tra biến ngay **bên trong child** thay vì chỉ quan sát shell cha.
4. So sánh **thời điểm khởi chạy**, danh tính, PATH và cấu hình shell.
5. Xác định có ranh giới như `sudo`, SSH, container, CI hay service manager không.
6. Phân biệt đường truyền **environment, stdout, mã thoát, đối số và file**.

## 16. Bài tập thực hành

### Bài tập A — Biến shell và export

Trong Bash, đặt `STUDY_TOPIC=environment` mà chưa export. Chạy một Bash con để in biến, sau đó export và chạy lại.

~~~bash
STUDY_TOPIC='environment'
bash -c 'printf "Child A: %s\n" "${STUDY_TOPIC-<unset>}"'

export STUDY_TOPIC
bash -c 'printf "Child B: %s\n" "$STUDY_TOPIC"'
~~~

**Dự đoán:** child A thường không thấy biến, child B thấy `environment`. Giải thích vì sao `echo "$STUDY_TOPIC"` trong cha không kiểm tra được cơ chế kế thừa.

### Bài tập B — Thời điểm tạo process

Đặt `STUDY_LEVEL=basic` rồi chạy child có trì hoãn trước khi in. Sau khi khởi chạy child, cha đổi thành `advanced`. Hãy dự đoán giá trị ở mỗi process và giải thích bằng mô hình bản môi trường lúc spawn.

**Kỳ vọng:** child đã được tạo giữ giá trị ban đầu, parent giữ giá trị mới.

### Bài tập C — Child đổi biến nhưng parent không đổi

~~~bash
export STUDY_STATUS='parent'
bash -c 'export STUDY_STATUS=child; printf "child=%s\n" "$STUDY_STATUS"'
printf 'parent=%s\n' "$STUDY_STATUS"
~~~

**Kỳ vọng:** con in `child`, cha in `parent`. Hãy đề xuất cách để con gửi dữ liệu về cha mà không cần thay đổi trực tiếp môi trường của cha.

### Bài tập D — Subshell khác Bash mới

~~~bash
STUDY_PRIVATE='shell-only'

( printf 'subshell=%s\n' "$STUDY_PRIVATE" )
bash -c 'printf "new bash=%s\n" "${STUDY_PRIVATE-<unset>}"'
~~~

**Kỳ vọng:** subshell trong dấu ngoặc tròn thấy biến, Bash mới không thấy biến chưa export. Giải thích tại sao đây không phải hai quy tắc mâu thuẫn.

### Bài tập E — PowerShell

Trong PowerShell 7, tạo `$studyLocal='private'` và `$env:STUDY_PUBLIC='exported'`. Gọi một `pwsh -NoProfile` mới và thử đọc cả hai.

**Kỳ vọng:** PowerShell mới nhận `STUDY_PUBLIC` qua môi trường, không tự nhận `$studyLocal`. Kiểm tra PID để xác định đó là process khác.

### Bài tập F — Debug PATH trong script

Một công cụ chạy bình thường trong terminal tương tác nhưng CI báo không tìm thấy. Hãy giải thích cách xác định PATH của process CI và điều tra xem runner/profile có cung cấp đúng thư mục chứa executable không. Không mặc định rằng việc thêm PATH vào một tab đang mở sẽ sửa môi trường của CI runner.

## 17. Tóm tắt kiến thức cốt lõi

- **Cha tạo con với một môi trường ban đầu**; các biến được truyền phụ thuộc shell và cách khởi chạy.
- **Export trong Bash** đưa một biến vào môi trường của chương trình được chạy về sau; gán biến thường chỉ tạo biến trong shell hiện tại.
- **`$env:NAME` trong PowerShell** thao tác biến môi trường của process; biến PowerShell thường như `$name` không mặc nhiên truyền cho process mới.
- **Môi trường không tự đồng bộ:** đổi ở cha sau khi con đã chạy hoặc đổi ở con không trực tiếp thay đổi bên kia.
- **Subshell, source, script con và exec** là các cơ chế thực thi khác nhau; cần hiểu chúng trước khi suy luận về trạng thái.
- **PATH, tab mới, CI, SSH, sudo và container** đều cần xác minh process nào tạo process nào và môi trường nào thực sự được cấp.
- **Đối số, stdout, stderr, pipeline và mã thoát** là những kênh truyền thông tin khác môi trường, nên dùng đúng mục đích.

Khi tự động hóa công việc với Bash hoặc PowerShell, hãy chủ động quy định biến nào được truyền cho tiến trình con, kiểm tra giá trị ngay trong tiến trình sử dụng chúng và xử lý dữ liệu trả về bằng kênh rõ ràng. Cách đó giúp script dễ dự đoán, bảo trì và kiểm thử hơn.
