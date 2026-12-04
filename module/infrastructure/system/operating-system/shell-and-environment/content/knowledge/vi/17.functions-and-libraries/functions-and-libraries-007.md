# Tác động phụ khi thư viện thay đổi biến, tùy chọn hoặc thư mục

Khi tái sử dụng một tệp chứa hàm shell bằng `source ./lib.sh`, mục tiêu thường là **lấy các hàm dùng chung** mà không phải sao chép mã. Tuy nhiên, `source` không chỉ “nhập khai báo hàm”: nó **đọc và thực thi mọi câu lệnh** trong chính shell hiện tại. Nếu thư viện đặt lại `PATH`, bật `set -e`, đổi thư mục bằng `cd` hoặc gắn `trap`, những thay đổi ấy có thể tiếp tục ảnh hưởng **toàn bộ phần script phía sau**. Đến khi lệnh của bạn chạy sai, nguồn gốc lỗi có khi nằm ở một thư viện đã được nạp từ trước.

Bài thuộc chương **Hàm và thư viện** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, tập trung vào cách tổ chức script, biến môi trường, tùy chọn shell, đường dẫn, luồng vào/ra và mã thoát. Bạn sẽ hiểu tác động phụ của thư viện Bash/POSIX shell, khác biệt với PowerShell và CMD, cách thiết kế API có phạm vi rõ ràng, cách cách ly bằng subshell, và các phép kiểm tra có thể đưa vào CI/CD mà không lạm dụng thay đổi môi trường người gọi.

> **Thông điệp chính:** Một thư viện được nạp vào shell là **mã đang chạy với quyền và trạng thái của shell đó**, không phải một tập tên hàm vô hại. Chỉ thay đổi trạng thái của caller khi hợp đồng API cho phép; nếu không, giữ trạng thái cục bộ hoặc thực thi trong môi trường cách ly.

## 1. “Tác động phụ” của thư viện shell là gì?

Một hàm tính toán thuần có thể nhận đối số rồi ghi ra kết quả mà không thay đổi trạng thái bên ngoài. Ngược lại, một thư viện shell có thể **tạo hoặc sửa trạng thái tồn tại sau lệnh gọi**, hoặc gây tác động ở bên ngoài tiến trình:

| Nhóm tác động | Ví dụ | Ảnh hưởng điển hình |
| --- | --- | --- |
| Biến shell | `MODE=prod`, `unset MODE` | Các lệnh/hàm chạy sau đọc giá trị mới hoặc mất biến |
| Biến môi trường | `export PATH=...` | Tiến trình con được khởi chạy sau đó nhận giá trị mới |
| Tùy chọn shell | `set -e`, `set -u`, `set -f` | Quy tắc lỗi, biến chưa đặt, glob thay đổi |
| Tùy chọn Bash `shopt` | `shopt -s nullglob` | Pattern không khớp biến mất khỏi danh sách đối số |
| Thư mục làm việc | `cd /some/dir` | Đường dẫn tương đối của caller đổi nghĩa |
| Umask và giới hạn tiến trình | `umask 077`, `ulimit` | Quyền mặc định hoặc giới hạn tài nguyên đổi |
| Trap | `trap '...' EXIT` | Handler tín hiệu/thoát của caller bị thay |
| Function/alias | `function deploy(){...;}` | Tên lệnh trong caller bị thay nghĩa |
| Tham số vị trí | `set -- ...` | `$1`, `$2`, `$@` của shell hiện tại có thể thay đổi |
| I/O và tiến trình | `exec > logfile`, `exit 1` | Đích stdout hoặc vòng đời shell thay đổi |
| File/hệ thống bên ngoài | `rm`, `mkdir`, ghi file | Tác động vẫn còn dù chạy trong subshell |

Điểm cuối rất quan trọng: **trạng thái nội bộ shell** khác với **tác động bên ngoài shell**. Subshell có thể cách ly biến hoặc `cd`, nhưng không tự hoàn tác việc xóa file, gửi HTTP request hay tạo tài khoản bên ngoài.

## 2. `source` và `.` khác chạy thư viện như một chương trình

Hai cách sau **không tương đương**:

```bash
# Nạp vào chính Bash đang chạy:
source ./lib.sh
. ./lib.sh

# Chạy Bash con để thực thi file:
bash ./lib.sh
```

Trong Bash, `source` và dấu chấm `.` thực hiện file trong **môi trường shell hiện tại**. Khi dùng `bash ./lib.sh`, một tiến trình Bash mới xử lý file; thay đổi biến, tùy chọn và thư mục trong Bash con thường **không truyền ngược** về Bash cha.

Hãy xét nội dung minh họa của `lib.sh`:

```bash
# Nội dung minh họa của lib.sh:
LIB_MODE='debug'
cd /tmp || return 1
```

Khi được **source**, `LIB_MODE` và current working directory của caller có thể đổi. Khi được chạy bằng `bash lib.sh`, hai thay đổi này nằm trong Bash con rồi mất khi nó kết thúc.

### 2.1. Sơ đồ phạm vi

```text
Script chính (Bash A)
  |
  +-- source lib.sh --------------> chạy trong Bash A
  |                                 biến / cd / set / trap có thể tồn tại
  |
  +-- bash lib.sh ----------------> Bash B (tiến trình khác)
  |                                 trạng thái nội bộ B không trở về A
  |
  +-- ( source lib.sh ) ----------> subshell của A
                                    biến / cd / set thường được cách ly
```

Một thư viện được `source` **không có sandbox**. Nó chạy với các quyền filesystem, biến môi trường và khả năng gọi chương trình mà caller đang có.

### 2.2. Một hàm được khai báo cũng có thể tạo tác động phụ khi gọi

```bash
# Nội dung thư viện:
choose_workspace() {
  cd -- "$1" || return
}
```

Nếu chỉ `source` file này, chức năng của thư viện **chưa đổi thư mục**. Nhưng khi caller thực thi `choose_workspace ./project`, câu `cd` trong hàm sẽ đổi working directory của caller. Vì vậy phải đánh giá **cả tác động lúc import và tác động lúc gọi từng API**.

## 3. Biến shell: namespace dùng chung dễ bị ghi đè

Tại mức top-level của file được `source`, phép gán:

```bash
APP_MODE='debug'
count=0
unset OLD_VALUE
```

thay đổi các biến của **shell gọi**. Một thư viện có thể vô tình ghi đè tên biến mà script chính đang dùng.

Ví dụ chỉ phân tích:

```bash
# main.sh
APP_MODE='production'
source ./common.sh
printf 'Mode: %s\n' "$APP_MODE"
```

Nếu `common.sh` có `APP_MODE='test'`, caller sẽ in `test`. Đây có thể là bug rất khó thấy khi các file được source qua nhiều lớp.

### 3.1. Các tên biến “phổ biến” nên tránh dùng trong thư viện

Những tên như `status`, `result`, `input`, `count`, `mode` hoặc `temp` dễ đụng nhau. Với thư viện Bash, nên dùng **tiền tố có ý nghĩa** cho biến nội bộ ở module scope:

```bash
# Tốt hơn là dùng tên mang namespace:
__acme_lib_initialized=1
ACME_LOG_LEVEL='info'
```

Tiền tố không làm biến trở thành private thật. Bash **không có namespace module biệt lập** như nhiều ngôn ngữ khác; đây chỉ là quy ước giảm va chạm.

### 3.2. Gán biến trong hàm và `local`

```bash
set_level() {
  level='debug'  # Nếu không có local phù hợp, có thể sửa biến ngoài.
}
```

Trong Bash, nếu không có khai báo cục bộ phù hợp, phép gán trong hàm có thể tạo/sửa biến ở phạm vi ngoài. Dùng `local` trong **hàm** để giữ trạng thái tạm:

```bash
format_level() {
  local level=$1
  printf 'level=%s\n' "$level"
}
```

`local` của Bash không phải từ khóa POSIX `sh` bắt buộc; và `local` ở top-level thông thường **không hợp lệ**. Không đặt `local temp=...` trực tiếp ở đầu file thư viện nếu thư viện sẽ được source tại top-level.

### 3.3. `readonly` còn khó hoàn tác hơn một phép gán

```bash
# Không nên đặt tại top-level của thư viện mà không có hợp đồng:
readonly APP_MODE='production'
```

Biến `readonly` không thể được gán lại hoặc unset trong cùng shell theo cách thông thường. Một thư viện source vào caller rồi đánh dấu một tên dùng chung là readonly có thể làm script chính **không thể phục hồi trạng thái**.

**Khuyến nghị:** chỉ dùng `readonly` cho tên được quản lý rõ ràng và được thỏa thuận; tránh coi nó là cơ chế “private variable” vì nó tác động lên namespace của caller.

## 4. `export`, `PATH` và rò rỉ cấu hình sang tiến trình con

Một biến shell và một biến **được export** không giống nhau:

```bash
LOCAL_MODE='debug'          # Thường chỉ nằm trong shell hiện tại
export EXPORTED_MODE='test'  # Tiến trình con nhận qua environment
```

Khi thư viện gọi `export`, mọi tiến trình con được tạo sau đó **có thể nhận giá trị mới**. Việc này có thể thay đổi cách công cụ bên ngoài hoạt động, dù script chính không trực tiếp đọc biến.

### 4.1. Thư viện sửa `PATH` là tác động nhạy cảm

```bash
# Mẫu có thể có trong thư viện, nhưng phải có hợp đồng rõ:
PATH="/opt/acme/bin:$PATH"
export PATH
```

Từ thời điểm đó, lệnh gọi bằng tên trần như `git`, `python`, `tar` hoặc `mytool` có thể phân giải sang executable khác vì thứ tự tìm kiếm đã đổi. Nếu một thư mục do người không đáng tin kiểm soát được thêm **vào đầu `PATH`**, đó là rủi ro thực thi nhầm chương trình.

| Cách thay PATH | Rủi ro hoặc chi phí |
| --- | --- |
| Thêm ở đầu `PATH` | Có thể ưu tiên executable mới thay vì chương trình hệ thống |
| Thêm ở cuối `PATH` | Có thể làm kết quả command lookup thay đổi khi tên chưa có trước đó |
| Thay toàn bộ `PATH` | Có thể khiến lệnh hệ thống không còn được tìm thấy |
| Thêm thư mục tương đối hoặc `.` | Phụ thuộc current directory, có rủi ro chạy chương trình không đáng tin |
| Gắn nhiều lần khi source lại | `PATH` lặp lại, khó kiểm tra và debug |

Một API an toàn hơn có thể **trả về đường dẫn executable** hoặc yêu cầu caller chủ động chọn PATH:

```bash
acme_tool_path() {
  printf '%s\n' '/opt/acme/bin/mytool'
}

# Caller quyết định có chạy hay không:
# tool=$(acme_tool_path) || exit
# "$tool" --version
```

Với đường dẫn/giá trị có thể chứa newline, command substitution còn có hạn chế (loại LF cuối). Khi cần giao thức truyền dữ liệu tổng quát, dùng API đối số hoặc cấu trúc dữ liệu rõ ràng, không chỉ in chuỗi tùy ý.

## 5. `IFS` và những biến môi trường có ảnh hưởng rộng

`IFS` quy định hành vi word splitting của shell trong những ngữ cảnh nhất định; `CDPATH` có thể ảnh hưởng cách `cd` tìm thư mục; `GLOBIGNORE`, `BASH_ENV` hoặc `ENV` có vai trò riêng tùy shell và chế độ chạy.

Một thư viện có thể viết:

```bash
# Không nên để thay đổi IFS ở module scope mà không cần thiết:
IFS=:
```

Rồi đoạn script phía sau dùng `read`, `for` hoặc mở rộng biến không được quote sẽ có kết quả khác trước.

### 5.1. Cô lập `IFS` cho đúng một thao tác

Đọc dữ liệu từng dòng trong Bash/POSIX shell:

```sh
while IFS= read -r line || [ -n "$line" ]; do
  printf '%s\n' "$line"
done < ./input.txt
```

`IFS=` trong mẫu này được áp dụng cho **lời gọi `read`**, không đòi thay đổi giá trị `IFS` cho cả thư viện/caller. Nó còn giúp giữ dấu cách đầu/cuối của nội dung dòng.

### 5.2. Không tự source cấu hình không tin cậy

```bash
# CỐ TÌNH KHÔNG KHUYẾN KHÍCH:
# source "$user_config"
```

Một file cấu hình được source là **mã shell**, có thể thay PATH, IFS, tạo trap hoặc chạy lệnh bất kỳ. Với cấu hình do người dùng tải lên/đối tác cung cấp, hãy đọc bằng parser dữ liệu (INI, TOML, JSON, YAML tùy hợp đồng), **không** biến file thành code bằng `source` hoặc `eval`.

## 6. `set`: một câu trong thư viện có thể đổi quy tắc lỗi của caller

Nhiều Bash script bắt đầu bằng:

```bash
set -euo pipefail
```

Đây là lựa chọn thiết kế **cho một script thực thi độc lập**, nhưng nếu đặt vô điều kiện ở đầu **thư viện được source**, nó có thể thay đổi cách **script gọi** xử lý lỗi từ thời điểm import.

| Lệnh | Tác động có thể tồn tại trong caller |
| --- | --- |
| `set -e` hoặc `set -o errexit` | Shell có thể thoát trong những ngữ cảnh lệnh trả lỗi |
| `set -u` hoặc `set -o nounset` | Tham chiếu biến chưa đặt có thể gây lỗi |
| `set -f` hoặc `set -o noglob` | Tắt pathname expansion |
| `set -o pipefail` | Pipeline lấy trạng thái khác 0 của stage thất bại bên phải nhất |
| `set -x` hoặc `set -o xtrace` | Lệnh có thể bị in ra stderr, có nguy cơ lộ secret |
| `set +e` | Tắt cơ chế `errexit` mà caller đã chủ động bật |
| `set +u` | Tắt phát hiện biến chưa gán của caller |

**Không có một chế độ “strict mode” nào hoàn toàn vô hại cho mọi caller.** Việc thay tùy chọn có thể đổi ý nghĩa của câu lệnh ở cách xa nơi thư viện được import.

### 6.1. Ví dụ `pipefail` thay đổi nhánh `&&`

Giả sử caller đang để `pipefail` tắt, sau đó source thư viện chứa:

```bash
# Nội dung giả định trong thư viện:
set -o pipefail
```

Lúc này:

```bash
false | true && printf 'Success\n'
```

không còn cùng hành vi như khi `pipefail` tắt: lệnh đầu `false` trả mã khác `0`, nên pipeline được coi là lỗi và vế `&&` không chạy.

Thử trong Bash con để không thay đổi terminal hiện tại:

```bash
bash -c '
  set +o pipefail
  false | true
  printf "before=%s\n" "$?"

  set -o pipefail
  false | true
  printf "after=%s\n" "$?"
'
```

Kết quả dự kiến: `before=0` và `after=1`.

### 6.2. `errexit` không phải “bắt mọi lỗi”

`set -e` có ngoại lệ khi lệnh được dùng làm điều kiện của `if`/`while`, trong danh sách `&&`/`||`, trong pipeline và các ngữ cảnh khác. Vì thế thư viện bật `-e` không chỉ khiến caller “an toàn hơn”; nó có thể làm caller **thoát đột ngột ở một số điểm nhưng không ở những điểm khác**.

Tránh đặt `set -e` hoặc `set +e` tại top-level thư viện dùng chung mà không có hợp đồng rõ. Mọi ví dụ thử nghiệm thay `-e` nên chạy trong **subshell/Bash con** để không đóng phiên tương tác.

### 6.3. `xtrace` còn có tác động bảo mật

Khi `set -x` được bật, shell thường ghi các lệnh sau khi mở rộng vào stderr. Một câu gọi công cụ có tham số bí mật có thể bị lộ trong log CI. Thư viện không nên tự ý bật xtrace cho toàn shell gọi; nếu cần debug, hãy dùng logging giới hạn phạm vi, không ghi secret và khôi phục trạng thái một cách đáng tin cậy.

## 7. `shopt`: các chế độ Bash thay đổi expansion và cách hiểu script

`shopt` là builtin của Bash dùng cho nhiều tùy chọn **không nằm trong nhóm `set -o` thông thường**.

Ví dụ:

```bash
shopt -s nullglob
```

Khi `nullglob` bật, pattern pathname không khớp **biến mất** khỏi kết quả expansion, thay vì giữ nguyên chuỗi mẫu như hành vi Bash mặc định.

### 7.1. Một thay đổi nhỏ gây sai số phần tử

Chạy trong subshell:

```bash
(
  shopt -u nullglob
  shopt -u failglob

  files=( *.unlikely-extension-demo )
  printf 'before=%d\n' "${#files[@]}"

  shopt -s nullglob
  files=( *.unlikely-extension-demo )
  printf 'after=%d\n' "${#files[@]}"
)
```

Nếu không có file đuôi minh họa, `before=1` (chuỗi mẫu literal) và `after=0` (mảng rỗng). Đây là khác biệt lớn với thư viện dùng glob để tìm file.

Một số tùy chọn đáng biết:

| Bash option | Ảnh hưởng |
| --- | --- |
| `nullglob` | Bỏ pattern pathname không khớp |
| `failglob` | Báo lỗi expansion nếu pattern không khớp |
| `dotglob` | Cho phép pattern dạng thông thường match tên bắt đầu bằng dấu chấm trong phạm vi áp dụng |
| `globstar` | Thay đổi ý nghĩa của `**` khi dùng pathname expansion |
| `nocaseglob` | Thay đổi so khớp hoa/thường của glob |
| `extglob` | Bật cú pháp extended pattern ở những ngữ cảnh Bash hỗ trợ |

Khi `failglob` và `nullglob` cùng bật, **`failglob` có ưu tiên** với unmatched glob trong Bash. Một thư viện tự bật các chế độ này có thể làm caller bỏ qua file hoặc báo lỗi ở những dòng mà trước đó vẫn chạy.

### 7.2. Kiểm tra trạng thái trước khi quyết định thay đổi

```bash
shopt nullglob failglob dotglob globstar
```

Dạng trên in thông tin, nhưng lưu ý `shopt -p option` có thể trả **nonzero khi option đang tắt**, nên trong script có `set -e` không được mặc định xem mọi lần kiểm tra đều thành công.

**Thực hành tốt:** Khi một API cần `nullglob`, đưa logic vào **hàm chạy trong subshell** hoặc phạm vi được cách ly, thay vì bật `shopt -s nullglob` cho tất cả caller.

## 8. `cd`: thư viện có thể âm thầm thay nghĩa mọi đường dẫn tương đối

Một dòng:

```bash
cd -- /tmp
```

khi chạy trong file được source hoặc trong một hàm Bash thông thường sẽ đổi **current working directory** của caller. Điều này có thể làm:

- `./config.json` trỏ sang file khác hoặc không còn tồn tại.
- Lệnh tạo output ghi vào thư mục ngoài dự kiến.
- Script dùng `./relative-tool` không tìm thấy executable.
- CI upload artifact từ thư mục sai.
- Những lệnh dùng path tương đối sau đó thất bại hoặc xử lý nhầm dữ liệu.

### 8.1. Đừng dùng `cd` chỉ để tìm thư mục chứa thư viện

Một thư viện có thể cần tham chiếu file dữ liệu bên cạnh chính nó. Cách xử lý **không nên** là:

```bash
# Không nên đặt ở top-level thư viện:
# cd "$(dirname -- "${BASH_SOURCE[0]}")"
```

Câu này đổi thư mục của toàn caller. Ngoài ra, `BASH_SOURCE` là tính năng Bash, không phải POSIX `sh`; xử lý đường dẫn có symlink và path tương đối còn cần một chính sách rõ.

Nếu chỉ cần chạy một tác vụ tại thư mục cụ thể:

```bash
acme_run_from_dir() (
  local target_dir=$1
  cd -- "$target_dir" || return 1
  printf 'Working in: %s\n' "$PWD"
  # Chỉ chạy những lệnh cần thiết tại đây.
)
```

Dấu `( ... )` sau tên hàm định nghĩa **thân hàm chạy trong subshell** khi được gọi. `cd` trong hàm này không làm đổi current directory của caller, nhưng **tác động lên filesystem** của những lệnh bên trong vẫn tồn tại.

### 8.2. `CDPATH` có thể tạo bất ngờ

Khi `CDPATH` được đặt, `cd` với một đường dẫn tương đối có thể tìm thư mục theo những quy tắc khác so với mong đợi và đôi khi **in đường dẫn mới lên stdout**. Nếu stdout của hàm là dữ liệu cho máy đọc, một dòng in ngoài ý muốn có thể làm hỏng định dạng.

Tránh dựa vào `CDPATH` không rõ giá trị. Dùng đường dẫn xác định, truyền đối số rõ ràng hoặc đặt `CDPATH` riêng cho logic thay đổi thư mục khi cần. Đừng sửa `CDPATH` của caller ở top-level thư viện nếu không có hợp đồng.

## 9. `umask`, `ulimit` và các trạng thái tiến trình khác

`umask` tác động đến **bit quyền bị loại khi tiến trình tạo file/thư mục mới**. Ví dụ một thư viện source vào caller rồi chạy:

```bash
umask 077
```

sẽ làm những file caller tạo về sau có thể có quyền mặc định hạn chế hơn. Điều đó đôi khi tốt cho an toàn, nhưng cũng có thể khiến đồng nghiệp hoặc service group **không đọc được artifact** dự định chia sẻ.

### 9.1. Đọc và thay `umask` đúng phạm vi

```bash
umask
```

Một tác vụ tạo file riêng tư có thể dùng subshell:

```bash
acme_create_private_output() (
  local output_file=$1
  umask 077
  printf '%s\n' 'sample private content' > "$output_file"
)
```

Bộ `umask` thay đổi trong subshell **không làm đổi `umask` của caller**, nhưng file được tạo ngoài filesystem **vẫn tồn tại**. Ví dụ **tạo hoặc ghi đè** file đầu ra; người học chỉ nên dùng với đường dẫn thử nghiệm của mình.

### 9.2. `ulimit` và resource limits

Một thư viện có thể gọi `ulimit` để thay giới hạn tài nguyên của shell và các tiến trình con sau đó. Không phải giới hạn nào cũng có thể **nâng trở lại** bởi user thông thường (ví dụ giới hạn cứng), và cách hỗ trợ phụ thuộc hệ điều hành/shell.

Vì vậy, **đừng coi mọi trạng thái có thể khôi phục bằng một phép gán**. Với các tác vụ cần giới hạn riêng, chạy trong process/subshell có biên rõ; tránh đặt `ulimit` ở top-level thư viện dùng chung.

## 10. `trap`: thư viện có thể thay handler thoát của caller

Trong Bash/POSIX shell, `trap` cho phép shell thực thi handler khi có tín hiệu hoặc lúc shell thoát theo các quy tắc hỗ trợ. Ví dụ:

```bash
trap 'printf "cleanup from library\n" >&2' EXIT
```

Nếu lệnh này chạy trong file được `source`, nó có thể **thay trap EXIT hiện có của caller**. Hệ quả:

- Cleanup của caller có thể không được gọi.
- File tạm/tài nguyên không được dọn đúng lúc.
- Lệnh cleanup thư viện chạy ở một thời điểm không dự kiến.
- Một trap mới có thể thay đổi mã thoát quan sát được nếu xử lý không đúng.

### 10.1. Quan sát trap mà không thay đổi

```bash
trap -p EXIT
```

Trong Bash, `trap -p` có thể hiển thị biểu diễn handler hiện tại. Đừng sao chép đoạn biểu diễn đó thành mã để `eval` với input không tin cậy. Việc “nối trap” một cách tổng quát **không đơn giản** vì phải bảo toàn quoting, thứ tự, mã lỗi, reentrancy và hành vi tín hiệu.

### 10.2. Đặt trap bên trong tác vụ cách ly

```bash
acme_task() (
  trap 'printf "acme task cleanup\n" >&2' EXIT
  printf 'Task is running\n'
)
```

Ở đây trap thuộc **subshell của lời gọi hàm**, không tự ghi đè trap EXIT của caller. Tuy vậy, nếu handler còn xóa file, gửi lệnh ra ngoài hoặc đóng tài nguyên dùng chung, các tác động ấy **không được subshell hoàn tác**.

**Nguyên tắc:** Thư viện nên cung cấp `acme_cleanup` để caller **chủ động gắn trap** theo cách phù hợp, thay vì tự giành quyền sở hữu trap ở module scope.

## 11. Function và alias cũng là trạng thái của shell

Một file được source có thể định nghĩa hoặc ghi đè function:

```bash
deploy() {
  printf 'Deployment from library\n'
}
```

Nếu caller đã có hàm cùng tên, định nghĩa mới có thể **thay nghĩa lệnh `deploy`** sau lúc import. Việc này khó thấy hơn xung đột biến vì lệnh trông vẫn hợp lệ.

### 11.1. Dùng namespace cho tên hàm

```bash
acme_log_info() {
  printf 'INFO: %s\n' "$*" >&2
}

acme_validate_path() {
  [[ -e "$1" ]]
}
```

Tên có tiền tố giảm nguy cơ va chạm; nó không tạo quyền riêng tư thật. Hàm khi được nạp vẫn tồn tại trong môi trường caller, và caller có thể gọi hoặc định nghĩa lại.

**Lưu ý:** `"$*"` ghép tất cả đối số thành một chuỗi theo ký tự phân tách phù hợp; nếu yêu cầu bảo toàn **ranh giới từng đối số**, dùng `"$@"` thay vì `"$*"`.

### 11.2. Alias và command lookup

```bash
alias ll='ls -l'
```

Alias là cơ chế thay thế tên lệnh theo quy tắc của shell; Bash tương tác và không tương tác có thể **khác cách mở rộng alias**. Import alias có thể tạo side effect, nhưng không nên xem alias là cơ chế API đáng tin cho script automation.

Nếu cần chức năng tái sử dụng, ưu tiên **hàm có tên rõ ràng**. Khi debug một tên lệnh được resolve thành gì:

```bash
type -a mytool
command -v mytool
```

`type` là builtin Bash và có thể báo function, alias, executable theo `PATH`. `command -v` có ngữ nghĩa riêng tùy shell. Không giả định hai công cụ trả cùng định dạng văn bản.

## 12. Tham số vị trí, `return`, `exit` và `exec`

Bên cạnh biến thường, shell có các tham số đặc biệt:

- `$0`: tên chương trình/shell theo ngữ cảnh.
- `$1`, `$2`, …: các tham số vị trí.
- `"$@"`: danh sách đối số giữ nguyên ranh giới.
- `$#`: số tham số vị trí.
- `$?`: trạng thái hoàn tất lệnh/pipeline vừa thực thi.

Một thư viện có thể tác động đến những giá trị này khi được source, đặc biệt nếu sử dụng `set --` hoặc gọi các lệnh làm cập nhật `$?`.

### 12.1. `set --` không phải gán biến cục bộ bình thường

```bash
# CỐ TÌNH chỉ để minh họa, không đặt bừa ở top-level thư viện:
set -- apple banana
```

Trong một shell, `set --` thay danh sách tham số vị trí của ngữ cảnh hiện hành. Nếu nguồn được `source` **không kèm đối số**, thư viện tự gọi `set --` có thể thay `$@` của caller. Trong Bash, khi `source file arg1 arg2` được gọi với đối số rõ ràng, các tham số vị trí của file được source được thiết lập tạm cho quá trình đó rồi khôi phục theo quy tắc Bash; đừng dựa vào chi tiết này để xem mọi thao tác `set --` là vô hại trong mọi shell.

**Thiết kế tốt:** Hàm thư viện nên nhận đối số qua `"$@"` của **lời gọi hàm**, không tự đổi tham số vị trí ở module scope.

```bash
acme_print_args() {
  local item
  for item in "$@"; do
    printf 'arg=<%s>\n' "$item"
  done
}
```

Dùng `"$@"` thay vì `$*` hoặc `$@` không quote khi cần giữ đối số có dấu cách hoặc ký tự glob.

### 12.2. `return` và `exit` tác động khác nhau

Trong file được source, `return N` thường kết thúc **việc đọc file nguồn** và trả trạng thái `N` cho caller. `exit N` thì có thể kết thúc **chính shell gọi**, vì file nguồn đang được thực thi trong shell đó.

```bash
# Trong file được source, khi muốn báo lỗi import:
if ! command -v some_dependency >/dev/null 2>&1; then
  printf 'ERROR: dependency unavailable\n' >&2
  return 2
fi
```

`some_dependency` là tên minh họa. Đoạn này phù hợp với file **có hợp đồng chỉ được source**; nếu chạy như script độc lập, `return` ở top-level có thể gây lỗi. Do đó phải xác định rõ file là **thư viện để source** hay **chương trình có entrypoint**.

Không đặt `exit` tại top-level thư viện dùng chung để báo lỗi import nếu còn muốn caller có cơ hội xử lý.

### 12.3. `exec` còn có thể thay vòng đời shell

```bash
# Không đặt vô điều kiện ở top-level thư viện:
# exec some_program
```

`exec some_program` có thể **thay thế tiến trình shell hiện tại** bằng chương trình khác, nên script gọi không còn tiếp tục chạy các dòng sau. Các dạng `exec >file` hoặc `exec 2>file` không thay tiến trình nhưng có thể **đổi lâu dài descriptor I/O** của caller.

Trong thư viện, tránh `exec` ở module scope trừ khi đây là phần **hợp đồng API công khai và có chủ đích** (ví dụ một hàm chuyển hẳn sang chương trình đích).

## 13. `local` của Bash có phạm vi động, không phải namespace cô lập

Nhiều người nghĩ biến khai báo `local` trong Bash chỉ được nhìn thấy bởi **một hàm duy nhất**. Nhưng Bash dùng **dynamic scoping** cho biến cục bộ trong hàm: những hàm được gọi bên trong có thể thấy và thậm chí sửa biến local của **hàm gọi** nếu không tự tạo binding riêng.

Thử hoàn toàn trong Bash con:

```bash
bash -c '
  state=global

  library_helper() {
    state=changed-by-helper
  }

  caller() {
    local state=caller-local
    library_helper
    printf "inside caller: %s\n" "$state"
  }

  caller
  printf "outside caller: %s\n" "$state"
'
```

Kết quả:

```text
inside caller: changed-by-helper
outside caller: global
```

Hàm `library_helper` không khai báo `local state`; nó đã sửa **binding đang có hiệu lực gần nhất** trong chuỗi gọi, ở đây là `state` cục bộ của `caller`. Sau khi caller trả về, biến global không đổi.

### 13.1. Dùng `local` bên trong mỗi hàm cho trạng thái riêng của nó

```bash
library_helper() {
  local state='helper-only'
  printf 'helper: %s\n' "$state"
}
```

Hàm có biến local riêng sẽ tránh ghi đè `state` của caller trong ví dụ trên. Tuy nhiên:

- `local` chỉ có phạm vi **hàm**; nó không tạo namespace an toàn cho cả tệp thư viện.
- Một hàm có thể cố ý cập nhật biến ngoài hoặc dùng `declare -g` (Bash) để đặt giá trị global.
- Các biến đặc biệt như `IFS`, `PATH` hoặc `OPTIND` có thể chịu ảnh hưởng tương tác với hàm, vòng lặp và lệnh bên ngoài.
- Thư viện có nhiều hàm gọi lẫn nhau vẫn cần quy tắc đặt tên và hợp đồng tránh va chạm.

### 13.2. Các kỹ thuật “trông có vẻ local” nhưng không luôn an toàn

Trong Bash, cách viết:

```bash
local value=$(some_program)
```

có thể khiến **trạng thái của builtin `local`** che mất mã lỗi từ command substitution. Khi cần kiểm tra mã:

```bash
acme_collect_value() {
  local value

  if value=$(some_program); then
    printf '%s\n' "$value"
  else
    local code=$?
    printf 'ERROR: source failed (%d)\n' "$code" >&2
    return "$code"
  fi
}
```

`some_program` là chương trình giữ chỗ; ví dụ minh họa **cấu trúc kiểm tra trạng thái**, không phải lệnh có thể chạy nguyên xi. Ngoài ra, command substitution thường cắt các newline ở cuối output, vì vậy không dùng nó làm API bảo toàn dữ liệu nhị phân hoặc văn bản tùy ý.

**Bài học:** `local` giúp giới hạn **tác động của từng hàm** nhưng không làm việc import một tệp tự động vô hại.

## 14. Tác động khi import và tác động khi gọi API phải được tách riêng

Một tệp thư viện tốt nên có giai đoạn import **ít hành động nhất**, ví dụ chỉ định nghĩa hàm và những hằng số có tên riêng, thay vì tự chọn thư mục hay tự chạy tác vụ.

So sánh:

```bash
# Cách dễ tạo tác động phụ NGAY KHI IMPORT:
cd /opt/acme/project || return 1
umask 077
set -o pipefail

acme_run() {
  printf 'run\n'
}
```

với:

```bash
# Cách rõ hơn: chỉ định nghĩa API khi import.
acme_run() (
  local project_dir=$1
  cd -- "$project_dir" || return 1

  umask 077
  set -o pipefail

  printf 'run in %s\n' "$PWD"
)
```

Ở phiên bản thứ hai:

- `source` chỉ thêm định nghĩa hàm vào caller.
- `cd`, `umask` và `pipefail` chỉ thay trong **subshell của lời gọi `acme_run`**.
- Caller phải chủ động truyền `project_dir`.
- Những file hoặc hành động bên ngoài được thực hiện **bên trong hàm** vẫn có tác động thật; subshell không tự đảo ngược chúng.

### 14.1. Khi một API *được thiết kế* để thay đổi thư mục

Đôi khi người gọi **muốn** một hàm đổi working directory:

```bash
acme_enter_project() {
  local target=$1
  cd -- "$target" || return 1
}
```

Đây không nhất thiết là thiết kế sai. Vấn đề là **tác động phụ phải được công khai**: tên hàm và tài liệu phải nói rõ nó đổi `PWD` của caller, mô tả trường hợp thất bại và cho phép caller quyết định khi nào gọi.

Một cách đặt tên như `acme_enter_project` truyền đạt ý định tốt hơn tên mơ hồ `acme_init` nếu API thật sự đổi `PWD`.

## 15. Khuyến nghị mặc định: dùng subshell để cách ly trạng thái nội bộ

Khi một thư viện chỉ cần thực hiện một công việc và trả dữ liệu, thân hàm subshell là một biện pháp đơn giản:

```bash
acme_scan_project() (
  local target=$1
  cd -- "$target" || return 1

  set -o pipefail
  shopt -s nullglob
  umask 077

  local f
  for f in ./*.txt; do
    printf '%s\n' "$f"
  done
)
```

Mọi biến `local`, `cd`, `set`, `shopt` và `umask` ở đây nằm trong **môi trường subshell**. Sau lời gọi, những trạng thái đó không bị áp thẳng lên caller.

**Nhưng cần hiểu chính xác giới hạn:**

| Hành động trong subshell | Có thường ảnh hưởng caller sau khi subshell kết thúc? |
| --- | --- |
| Gán biến shell | Không |
| `cd` | Không |
| `set -o pipefail`, `shopt -s nullglob` | Không |
| `umask` | Không |
| Gắn `trap` cho subshell | Không tự thay trap caller |
| Ghi/xóa file trong thư mục chung | **Có**, filesystem đã bị thay |
| Gọi API mạng hoặc database | **Có**, kết quả bên ngoài vẫn tồn tại |
| Khởi chạy tiến trình nền | Có thể còn tác động ngoài vòng đời subshell |
| In dữ liệu ra stdout | **Có thể được caller/pipe nhận** |

Ví dụ `acme_scan_project` chỉ in danh sách file. Khi không có match, mảng file có thể rỗng do `nullglob`, không làm caller phải bật cùng chế độ.

### 15.1. Subshell khác vòng lặp qua pipe

Cả `( ... )` và một số stage của pipeline có thể chạy trong môi trường riêng, nhưng **mục đích** khác nhau. Dùng subshell rõ ràng là cách chủ động tạo ranh giới trạng thái; đừng dựa vào việc Bash tình cờ chạy một vòng `while` trong pipeline như một cách “cô lập cho an toàn”, vì chi tiết còn liên quan `lastpipe` và chế độ job control.

### 15.2. Dùng stdout cho dữ liệu, stderr cho chẩn đoán

```bash
acme_get_name() (
  local name='project-a'
  printf '%s\n' "$name"
)

if project_name=$(acme_get_name); then
  printf 'Chosen: %s\n' "$project_name"
else
  code=$?
  printf 'ERROR: library failed (%d)\n' "$code" >&2
  exit "$code"
fi
```

Với API trả về tên đơn giản, output qua stdout dễ kết nối. Nhưng phải bảo đảm **stdout không bị lẫn log**. Hàm nên in thông báo tiến độ/lỗi vào stderr. Khi dữ liệu trả về có newline hoặc NUL, command substitution không còn là giao thức truyền dữ liệu tổng quát; khi đó cần lựa chọn API khác.

## 16. Muốn thay đổi caller: cần hợp đồng rõ về trạng thái được phép đổi

Không phải mọi API đều phải “thuần”. Các tác vụ như `activate_environment` hoặc `enter_repository` tồn tại chính vì caller muốn thay đổi môi trường.

Một hợp đồng thư viện nên viết rõ:

| Câu hỏi | Điều cần mô tả |
| --- | --- |
| Khi source có thay đổi `PWD` không? | Nên là **không**, trừ khi có lý do đặc biệt |
| Khi gọi hàm nào thay đổi `PWD`? | Nêu chính xác tên hàm và đường dẫn đích |
| Có thay `PATH` hoặc export biến không? | Nêu tên biến, giá trị, thứ tự và phạm vi |
| Có đổi `set`/`shopt` không? | Nêu option, trạng thái trước/sau và cách khôi phục |
| Có thay `umask` hoặc `trap` không? | Nêu chính sách và trách nhiệm cleanup |
| Hàm in gì ra stdout? | Chỉ dữ liệu hay cả tiến độ/log |
| Mã thoát và lỗi là gì? | `0` khi nào, mã khác `0` khi nào, stderr dùng ra sao |
| Có thể source lại nhiều lần không? | Có idempotent không, có nhân đôi PATH/trap không |
| Hỗ trợ shell nào? | Bash bản nào, POSIX `sh`, PowerShell bản nào |
| Có tác động bên ngoài không? | Tệp được tạo/ghi đè, network, tiến trình con |

**Quy tắc thực dụng:** trạng thái **thay đổi theo yêu cầu** khác trạng thái **bị thay đổi ngoài ý muốn**. Nhiệm vụ của thư viện là làm tác động phụ có thể hiểu, kiểm thử, và chỉ xuất hiện khi caller lựa chọn.

## 17. Khi không dùng được subshell: lưu và khôi phục trạng thái một cách có kiểm soát

Có những API buộc phải thay đổi **shell gọi** tạm thời, ví dụ khi một hàm muốn xử lý nhiều lệnh dưới working directory khác nhưng vẫn cần trả về các biến trong cùng shell. Khi đó, có thể lưu trạng thái cần thiết, chạy tác vụ rồi khôi phục.

**Tuy nhiên, khôi phục từng biến không tương đương tạo sandbox.** Các trạng thái có thể có thuộc tính khó đảo (readonly, export flag, trap phức tạp, hard resource limits, hàm/alias bị overwrite), và lỗi giữa chừng có thể khiến cleanup không chạy.

### 17.1. Mẫu thay thư mục rồi khôi phục

```bash
acme_inspect_directory() {
  local target=$1
  local original_dir=$PWD
  local status

  if ! cd -- "$target"; then
    printf 'ERROR: cannot enter directory: %s\n' "$target" >&2
    return 2
  fi

  # Một tác vụ đơn giản tại thư mục mới.
  if printf 'Directory: %s\n' "$PWD"; then
    status=0
  else
    status=$?
  fi

  # Khôi phục kể cả khi tác vụ trả nonzero.
  if ! cd -- "$original_dir"; then
    printf 'ERROR: cannot restore directory\n' >&2
    return 3
  fi

  return "$status"
}
```

Mẫu minh họa cách tách **mã của tác vụ** và **mã của bước khôi phục**. Nhưng nếu tác vụ gọi `exit`, bị tín hiệu kết thúc hoặc thay đổi chính thư mục cũ, phần khôi phục có thể không chạy hoặc thất bại. Khi có thể, phiên bản **subshell** ở mục 15 vẫn là lựa chọn ít rủi ro hơn.

### 17.2. Tạm thời thay biến môi trường cho đúng một lệnh

Thay vì:

```bash
export ACME_MODE=debug
mytool
# Nếu quên unset, những lệnh sau vẫn nhận ACME_MODE=debug.
```

trong Bash/POSIX shell, nhiều trường hợp có thể gắn biến chỉ cho **một lệnh được gọi**:

```sh
ACME_MODE=debug mytool
```

`mytool` ở đây là chương trình minh họa. Với **chương trình ngoài**, `ACME_MODE` được đưa vào environment của lời gọi này mà không cần sửa global export state của caller như một thao tác riêng.

**Cẩn trọng:** semantics của phép gán trước **special builtins hoặc shell functions** có khác biệt theo POSIX và shell, nên đừng đưa ra bảo đảm “luôn tạm thời” cho **mọi** loại lệnh. Khi cần ranh giới chắc chắn cho một nhóm thao tác, dùng subshell:

```bash
(
  export ACME_MODE=debug
  mytool
)
```

### 17.3. Lưu/khôi phục riêng `umask`

```bash
acme_write_private_demo() {
  local output_file=$1
  local old_umask
  local code

  old_umask=$(umask) || return 1
  umask 077 || return 1

  if printf '%s\n' 'private example' > "$output_file"; then
    code=0
  else
    code=$?
  fi

  umask "$old_umask" || return 3
  return "$code"
}
```

Đây là cách xử lý có chủ đích cho một trạng thái nhỏ. Nó vẫn **tạo/ghi đè file** và không bảo đảm cleanup trước mọi tín hiệu, `exit` hoặc trạng thái không thể phục hồi. Không dùng mã trên như thư viện sản xuất có mức bảo mật cao mà thiếu yêu cầu cụ thể, kiểm thử và thiết kế xử lý gián đoạn.

## 18. Vì sao “snapshot toàn bộ shell rồi restore” khó hơn tưởng tượng?

Bash không có một lệnh tiêu chuẩn “save everything, source library, restore everything” bảo toàn hoàn hảo mọi trạng thái.

| Trạng thái | Có thể lưu/khôi phục theo cách nào? | Vấn đề cần tính |
| --- | --- | --- |
| `PWD` | Lưu `$PWD`, `cd` quay lại | Thư mục có thể bị xóa; symlink/logical path |
| Biến thường | Lưu giá trị và trạng thái đã tồn tại | Phải phân biệt unset với rỗng; array/attributes |
| `export` flag | Cần theo dõi thuộc tính biến | Khôi phục giá trị không tự khôi phục mọi attribute |
| `readonly` | Thường **không thể bỏ** trong cùng shell | Biến khó/không thể restore |
| `set` options | Có cơ chế in trạng thái/tùy chọn | Parse/eval và `errexit` có ngữ nghĩa nhạy cảm |
| `shopt` options | Có cơ chế truy vấn `shopt` | Một số truy vấn trả mã nonzero khi tắt |
| `trap` | `trap -p`/quy tắc shell | Quoting, tín hiệu, cleanup và thứ tự gọi |
| Function và alias | `declare -f`, `alias` trong Bash | Xung đột tên, thể loại lệnh, portability |
| File descriptor và redirection | Cần lưu/dup descriptor | Rò rỉ hoặc đóng nhầm luồng dữ liệu |
| File tạo/xóa, request mạng | Không tự restore được | Cần giao dịch/compensation riêng |

### 18.1. Giá trị rỗng và biến chưa đặt là hai trạng thái khác nhau

Trong Bash:

```bash
unset ACME_TOKEN
printf 'set? %s\n' "${ACME_TOKEN+x}"  # Chuỗi rỗng vì chưa đặt.

ACME_TOKEN=''
printf 'set? %s\n' "${ACME_TOKEN+x}"  # In x vì biến đã đặt.
```

Khi khôi phục, nếu biến trước đó **chưa đặt**, phép `ACME_TOKEN=''` không trả nó về trạng thái cũ; cần `unset ACME_TOKEN` theo hợp đồng. Với biến readonly, array hoặc attribute khác, việc khôi phục còn phức tạp hơn.

### 18.2. Không dựa vào `eval "$(set ...)"` như công thức phổ quát

Có thể thấy các mẫu dựa vào `set +o` hoặc `shopt -p` để in ra lệnh khôi phục; một số dạng **hữu ích khi thực hiện có kiểm soát trong Bash**, nhưng chúng có khác biệt giữa phiên bản, ngữ cảnh command substitution, `errexit` và định dạng kết quả. Khi thư viện có thể thay nhiều trạng thái, giải pháp tốt hơn thường là:

1. Thiết kế import **không đổi trạng thái** ngay từ đầu.
2. Đặt những thao tác cần tùy chọn riêng trong **subshell**.
3. Nếu caller phải đổi trạng thái, API yêu cầu **đồng ý rõ** và tài liệu hóa giá trị cần phục hồi.
4. Thử những ca thất bại giữa chừng, không chỉ happy path.

**Không source rồi eval kết quả từ một file chưa tin cậy** với hy vọng “restore” có thể loại bỏ các tác động. Mã độc đã được chạy có thể tác động filesystem và network trước bước restore.

## 19. POSIX `sh`: `.`, biến global và giới hạn tính di động

Trong shell POSIX, dấu chấm:

```sh
. ./library.sh
```

đọc và thực thi các lệnh từ file trong **môi trường shell hiện tại**. Đây là cơ chế tương ứng với `source` của Bash, nhưng **`source` không phải cú pháp POSIX bắt buộc**.

Một file thư viện portable không nên mặc định sử dụng:

- `[[ ... ]]` hoặc mảng Bash.
- `shopt`, `PIPESTATUS` hay `BASH_SOURCE`.
- Cú pháp cấp phát descriptor Bash `{fd}`.
- `local` như tính năng bắt buộc của mọi `/bin/sh`.
- `set -o pipefail` như tùy chọn chắc chắn tồn tại ở mọi `sh`.

Trong nhiều POSIX shell, biến gán trong function **có thể ảnh hưởng shell gọi** trừ khi shell hỗ trợ một cơ chế local riêng. Vì vậy cách đặt tên riêng, hàm dùng subshell và thiết kế API bằng đối số/stdout là những kỹ thuật quan trọng.

### 19.1. Hàm POSIX có subshell body

```sh
acme_print_dir() (
  target_dir=$1
  cd "$target_dir" || return 1
  printf 'Current: %s\n' "$PWD"
)
```

Cú pháp `name() ( ... )` tạo một hàm có **subshell compound command** làm thân trong các shell hỗ trợ cấu trúc POSIX này. `target_dir` và `cd` được cách ly trong quá trình gọi, không làm caller đổi directory.

**Cẩn trọng:** Những lệnh ghi file, gửi network hoặc sửa hệ thống bên ngoài vẫn tác động thật. Subshell chỉ cách ly môi trường shell, không phải sandbox dữ liệu.

### 19.2. File được source phải nêu rõ shell mục tiêu

Nếu thư viện dùng Bash-only code, đặt yêu cầu **Bash** và source nó trong Bash; đừng cố làm file chạy dưới `sh` bằng cách sửa chút cú pháp mà không kiểm tra mọi hành vi. Một helper dự kiến hỗ trợ POSIX `sh` cần được kiểm tra với những interpreter thực tế trong CI, đặc biệt khi dùng biến cục bộ, trap hoặc option không chuẩn.

## 20. PowerShell: dot sourcing cũng có thể thay trạng thái caller

Trong PowerShell, cú pháp:

```powershell
. .\common.ps1
```

gồm dấu chấm **toán tử dot-sourcing** rồi đến đường dẫn script. Nó thực thi script trong **scope hiện tại**, khiến những hàm và biến được khai báo/gán có thể tồn tại trong caller.

Đừng nhầm với:

```powershell
& .\common.ps1
```

`&` (call operator) thực thi script theo quy tắc phạm vi riêng cho script, không có ý định nhập các khai báo bình thường vào scope caller như dot sourcing.

### 20.1. Cú pháp phải phân biệt khoảng trắng

```powershell
. .\common.ps1  # Dot source: dấu chấm, khoảng trắng, đường dẫn
.\common.ps1    # Gọi script, không dùng dot-sourcing operator
```

Nếu một thư viện `common.ps1` có:

```powershell
$Mode = 'test'

function Get-AcmeStatus {
    'ready'
}
```

thì dot-source có thể làm biến `$Mode` và hàm `Get-AcmeStatus` xuất hiện trong scope hiện tại. Gọi script thông thường lại có quy tắc scope khác, nên không thể coi hai thao tác là tương đương.

### 20.2. PowerShell preferences, môi trường và working directory

Một file dot-sourced có thể đổi:

```powershell
$ErrorActionPreference = 'Stop'
$VerbosePreference = 'Continue'
$env:PATH = 'C:\Tools;' + $env:PATH
Set-Location -LiteralPath 'C:\Work'
```

Đây là những ví dụ **có tác động**; không khuyến khích chạy chúng nguyên xi vì đường dẫn có thể không tồn tại và PATH bị thay đổi.

- `$ErrorActionPreference` ảnh hưởng hành vi lỗi của cmdlet trong scope áp dụng.
- `$VerbosePreference` ảnh hưởng việc hiển thị thông tin verbose.
- `$env:PATH` thay environment của tiến trình PowerShell, tác động đến command lookup cho chương trình con.
- `Set-Location` có thể thay current location của session/runspace, ảnh hưởng đường dẫn tương đối.

Vì vậy nguyên tắc **“import thư viện chỉ khai báo API”** cũng hữu ích trong PowerShell. Không dùng dot sourcing như cách nhập một file cấu hình không tin cậy.

## 21. `Import-Module` tốt hơn dot source ở đâu, và giới hạn là gì?

Một PowerShell module (`.psm1`) thường có **module session state** để chứa các thành viên nội bộ, đồng thời có cơ chế **export** hàm/cmdlet/biến theo giao diện công khai.

```powershell
Import-Module -Name '.\AcmeTools.psm1'
Get-Command -Module AcmeTools
```

Ví dụ yêu cầu module thật đã tồn tại. Import module giúp **tổ chức namespace và kiểm soát thành viên công khai** tốt hơn dot source mọi khai báo vào scope hiện tại.

Tuy nhiên, **module không phải sandbox**:

- Mã ở module scope vẫn được thực thi khi import.
- Một module có thể truy cập `$global:`, `$env:` và tài nguyên ngoài process.
- Module có thể gọi `Set-Location`, ghi file, chỉnh registry, khởi chạy chương trình hoặc gửi request.
- Những tác động bên ngoài không tự được hoàn tác khi `Remove-Module`.
- Thành viên được export vẫn có thể gây side effects khi caller gọi.

### 21.1. Tách import và entrypoint trong module

Thay vì làm việc thật ngay ở top-level module, nên export hàm có tên và hợp đồng rõ:

```powershell
function Invoke-AcmeReport {
    param([Parameter(Mandatory)] [string] $Path)

    Get-Content -LiteralPath $Path -ErrorAction Stop |
        Measure-Object -Line
}

Export-ModuleMember -Function Invoke-AcmeReport
```

Mẫu `.psm1` trên khai báo hàm và export một API; nó **không tự đọc tệp** lúc import. Việc đọc chỉ xảy ra khi caller gọi `Invoke-AcmeReport -Path ...`.

Các phiên bản PowerShell và module manifest có thêm cơ chế export/visibility; nội dung trên là mô hình cơ bản, không thay thế tài liệu hợp đồng cho một module lớn.

## 22. PowerShell: khôi phục vị trí và preference bằng `try/finally`

Khi một hàm cần đổi thư mục tạm, PowerShell cung cấp `Push-Location`/`Pop-Location`:

```powershell
function Invoke-AcmeInspection {
    param([Parameter(Mandatory)] [string] $Path)

    Push-Location -LiteralPath $Path -ErrorAction Stop
    try {
        Get-ChildItem -LiteralPath '.' -File -ErrorAction Stop
    }
    finally {
        Pop-Location
    }
}
```

`try/finally` giúp `Pop-Location` được gọi khi lệnh trong thân phát exception có thể xử lý. Nếu `Push-Location` thất bại, `try` chưa bắt đầu; caller nhận lỗi và cần xử lý phù hợp.

### 22.1. Tạm đổi biến môi trường trong một tác vụ

```powershell
function Invoke-AcmeWithPath {
    param([Parameter(Mandatory)] [string] $ToolDir)

    $oldPath = $env:PATH
    try {
        $env:PATH = "$ToolDir$([System.IO.Path]::PathSeparator)$oldPath"
        # Chỉ thực thi các lệnh đã được caller chấp thuận.
        Get-Command -Name 'git' -ErrorAction SilentlyContinue
    }
    finally {
        $env:PATH = $oldPath
    }
}
```

Đây là mẫu minh họa việc khôi phục PATH khi logic trong thân hoàn tất hoặc phát exception. Nó vẫn không phải sandbox tuyệt đối: các tiến trình con được tạo trong khối `try` **đã nhận PATH tạm**, và tác động bên ngoài của chúng không thể undo bằng việc gán lại PATH. Nếu PATH ban đầu cần phân biệt unset và rỗng, phải xử lý trạng thái hiện diện của biến theo yêu cầu của môi trường.

### 22.2. `$global:`, `$script:` và biến preference

Trong PowerShell, qualifier scope có thể khiến lệnh ghi vào nơi khác với dự kiến:

```powershell
# CỐ TÌNH chỉ minh họa, không dùng làm hidden side effect:
$global:AcmeMode = 'debug'
```

Một module có thể dùng `$script:` cho trạng thái thuộc module/script theo ngữ cảnh; `$global:` tác động scope toàn cục. Vì vậy việc đánh giá tác động phụ phải xem **scope cụ thể** của assignment, không chỉ tên biến.

Khi cần thay `$ErrorActionPreference` hoặc các preference khác, ưu tiên **tham số của cmdlet** như `-ErrorAction Stop` tại nơi sử dụng, thay vì ghi đè preference của caller ở top-level module. Khi thực sự cần thay một preference, ghi rõ phạm vi và khôi phục trong `finally` nếu việc thay đổi có thể thoát ra khỏi scope của tác vụ.

## 23. CMD: `CALL`, `SETLOCAL` và thư mục làm việc

Trong Command Prompt, tệp batch `.cmd`/`.bat` có thể được gọi từ batch khác bằng `CALL`:

```bat
@echo off
call "%~dp0common.cmd"
echo Mode after call: %ACME_MODE%
```

`%~dp0` thường mở rộng thành thư mục chứa **batch hiện tại**. Nếu `common.cmd` có `set "ACME_MODE=debug"`, thay đổi môi trường đó có thể tồn tại trong cùng phiên CMD sau khi `CALL` trở về.

### 23.1. `SETLOCAL` và `ENDLOCAL`

```bat
@echo off
set "ACME_MODE=caller"

setlocal
set "ACME_MODE=inside"
echo Inside: %ACME_MODE%
endlocal

echo Outside: %ACME_MODE%
```

`SETLOCAL` tạo phạm vi cục bộ cho những thay đổi environment trong batch; `ENDLOCAL` đưa environment của scope trước trở lại theo quy tắc CMD. Đây **không phải sandbox**, không hoàn tác file đã sửa hoặc request đã gửi.

**Dễ nhầm:** Trong khối ngoặc của CMD, các tham chiếu dạng `%VAR%` có **thời điểm expansion** riêng. Delayed expansion với dấu `!` có thể thay đổi nội dung dữ liệu có `!`. Không dùng mô hình quoting Bash để suy về CMD.

### 23.2. `PUSHD` và `POPD`

```bat
@echo off
pushd "C:\Work"
if errorlevel 1 (
  echo Cannot enter directory 1>&2
  exit /b 2
)

rem Commands that need C:\Work go here.

popd
```

`PUSHD` ghi nhớ vị trí để `POPD` khôi phục. Nếu batch thoát trước khi chạy `POPD`, vị trí có thể không được phục hồi. Việc truy cập UNC, ổ đĩa và quyền đường dẫn còn phụ thuộc môi trường Windows.

`exit /b` thường kết thúc batch context, trong khi `exit` có thể kết thúc phiên CMD. Không tự ý gọi `exit` trong thư viện batch được caller sử dụng.

## 24. Quy trình chẩn đoán side effect sau khi import

Khi hành vi script thay đổi sau khi nạp thư viện:

1. **Xác định cách nạp:** Bash `source`/`.`, PowerShell dot source hoặc `Import-Module`, CMD `CALL`.
2. **Xác định thời điểm:** Thay đổi ngay khi import hay chỉ khi gọi một API?
3. **So sánh trạng thái trước và sau:** `PWD`, `PATH`, `IFS`, `umask`, `set`, `shopt`, trap, function/alias và preferences.
4. **Xác định scope:** Caller, subshell, tiến trình con hay module session state?
5. **Kiểm tra mã thoát/stdout/stderr:** Lỗi có bị che bởi `||`, pipe hoặc lệnh log? Import có in thêm dữ liệu ngoài hợp đồng không?
6. **Kiểm tra tác động bên ngoài:** File, tiến trình, quyền, network, tài nguyên dùng chung.
7. **Thử import lặp:** PATH/trap có bị nhân đôi, biến bị ghi lại không?
8. **Tái hiện an toàn:** Dùng môi trường thử có quyền tối thiểu và dữ liệu không nhạy cảm.

### 24.1. Quan sát Bash trong một tiến trình con

Chỉ chạy với **thư viện tin cậy** mà bạn có quyền kiểm thử:

```bash
bash -c '
  printf "Before PWD=%s\n" "$PWD"
  printf "Before PATH=%s\n" "$PATH"
  printf "Before IFS=%q\n" "$IFS"
  printf "Before umask=%s\n" "$(umask)"
  set -o | grep -E "^(errexit|nounset|noglob|pipefail)[[:space:]]"
  shopt nullglob failglob
  trap -p EXIT

  source "$1"

  printf "After PWD=%s\n" "$PWD"
  printf "After PATH=%s\n" "$PATH"
  printf "After IFS=%q\n" "$IFS"
  printf "After umask=%s\n" "$(umask)"
  set -o | grep -E "^(errexit|nounset|noglob|pipefail)[[:space:]]"
  shopt nullglob failglob
  trap -p EXIT
' bash ./trusted-lib.sh
```

`trusted-lib.sh` là tên file ví dụ. `%q` của `printf` thuộc Bash, không phải POSIX `sh` bắt buộc; `shopt` có thể trả nonzero khi option đang tắt. Nếu thư viện gọi `exit` hoặc bật `set -e` và sau đó gặp lỗi, Bash con có thể dừng **trước khi in phần After**.

**Lưu ý:** Bash con cách ly biến, `cd` và shell option khỏi terminal cha, nhưng **không cách ly filesystem hoặc network**. Chạy thư viện chưa tin cậy trong sandbox thật có quyền tối thiểu, không chỉ trong subshell.

### 24.2. Kiểm tra biến có tồn tại, không chỉ kiểm tra chuỗi rỗng

```bash
unset ACME_MODE
printf 'Before: %s\n' "${ACME_MODE+x}"

ACME_MODE=''
printf 'After: %s\n' "${ACME_MODE+x}"
```

`Before` là chuỗi rỗng, `After` là `x`. Khi khôi phục một biến, phải phân biệt **biến chưa đặt** với **biến đã đặt chuỗi rỗng**. Khôi phục thuộc tính `export`, readonly và kiểu array còn khó hơn.

Trên PowerShell, bạn có thể quan sát trạng thái bằng:

```powershell
Get-Location
Get-Item Env:PATH
Get-Variable ErrorActionPreference,VerbosePreference
Get-Module
```

Những lệnh này chỉ giúp quan sát **một phần trạng thái**. `Get-Module` không chứng minh module không có tác động ra file hoặc mạng.

## 25. Mẫu thư viện Bash ít tác động phụ

Một thiết kế mẫu gồm **import chỉ khai báo API** và **lời gọi mới làm công việc thật**:

```bash
# acme-lib.sh — chỉ hỗ trợ Bash.
# Không cd, set -e, shopt, umask hay thay PATH ở top-level.

acme_log_error() {
  printf 'ERROR: %s\n' "$*" >&2
}

acme_count_records() (
  local input_file=$1

  if [[ ! -f "$input_file" || ! -r "$input_file" ]]; then
    acme_log_error "Cannot read input: $input_file"
    return 2
  fi

  awk 'END { print NR }' "$input_file"
)

acme_run_in_directory() (
  local target_dir=$1
  shift

  cd -- "$target_dir" || return 2
  "$@"
)
```

Ví dụ caller, chỉ chạy khi thư viện và input thật sự tồn tại:

```bash
#!/usr/bin/env bash

source ./acme-lib.sh || exit 2

if count=$(acme_count_records ./events.log); then
  printf 'Records: %s\n' "$count"
else
  code=$?
  acme_log_error "Counting failed with code $code"
  exit "$code"
fi
```

**Hợp đồng mong muốn:**

- Chỉ import thì thêm ba hàm có tiền tố `acme_`, không thay `PWD`, `PATH`, `IFS` hay shell options.
- `acme_count_records` phát số lượng ra stdout khi thành công; thông báo lỗi đi stderr, trả status khác 0.
- `acme_run_in_directory` giữ nguyên ranh giới đối số bằng `"$@"` và không đổi `PWD` của caller.
- Các tác vụ thật vẫn có thể ghi file hoặc gọi network nếu API được thêm hành động đó; subshell không tự hoàn tác.
- `source ./acme-lib.sh` dùng đường dẫn tương đối **theo current directory của caller**, không tự tìm đúng file theo vị trí của script chính. Hệ thống thật cần resolve đường dẫn import rõ ràng và kiểm tra file đáng tin.

### 25.1. Import lặp lại và tính idempotent

Thư viện nên xác định liệu có thể `source` hai lần hay không. Nếu top-level chứa:

```bash
# Mẫu dễ gây lặp:
PATH="/opt/acme/bin:$PATH"
export PATH
```

thì sau hai lần import, thành phần `/opt/acme/bin` có thể xuất hiện hai lần. Việc kiểm tra PATH phải so khớp **từng thành phần**, không chỉ tìm substring (vì `/opt/tool` cũng nằm trong tên `/opt/tool-old`).

Nếu cần cơ chế “load once”, phải có **guard** được đặt tên rõ, cân nhắc tình huống phiên làm việc mới, reload module và biến guard bị caller sửa. Import chỉ khai báo API thường dễ idempotent hơn import có nhiều thao tác init.

## 26. Kiểm thử side effects trong CI/CD

Một smoke test có thể import thư viện **trong Bash con** và so sánh vài trạng thái mà hợp đồng cam kết giữ nguyên:

```bash
#!/usr/bin/env bash

library_path=${1:-./acme-lib.sh}

bash -c '
  # Kiểm tra trong tiến trình riêng để không đổi shell chạy test.
  set +o errexit
  set +o nounset
  set +o pipefail

  before_pwd=$PWD
  before_path=$PATH
  before_ifs=$IFS
  before_umask=$(umask)

  if source "$1"; then
    :
  else
    code=$?
    printf "FAIL: library import returned %d\n" "$code" >&2
    exit "$code"
  fi

  [[ "$PWD" == "$before_pwd" ]] || exit 10
  [[ "$PATH" == "$before_path" ]] || exit 11
  [[ "$IFS" == "$before_ifs" ]] || exit 12
  [[ "$(umask)" == "$before_umask" ]] || exit 13

  printf "PASS: selected caller state unchanged\n"
' bash "$library_path"
```

Đây là **kiểm thử có giới hạn**, không phải proof thư viện an toàn toàn diện:

- Chỉ kiểm tra bốn trạng thái, không kiểm tra toàn bộ `set`, `shopt`, trap, function, alias, descriptor, export attribute hoặc hệ thống bên ngoài.
- Nếu import gọi `exit`, Bash con kết thúc sớm; runner cần coi kết quả nonzero/thiếu dòng `PASS` theo quy tắc test.
- Nếu import vô tình `set +e` hoặc sửa các tùy chọn khác, script có thể không phát hiện; cần thêm test cho các thuộc tính mà thư viện cam kết không đổi.
- Nếu thư viện **cố ý** công khai một biến hoặc hàm, đó có thể là thay đổi mong muốn; phải so với **hợp đồng**, không coi mọi khác biệt là lỗi.
- Bash con không giới hạn quyền với file/network. Thử thư viện chưa tin cậy phải dùng **sandbox/container có quyền tối thiểu** và không dùng credential sản xuất.

### 26.1. Những ca nên đưa vào bộ test

- Caller đang bật `set -e`/`set -u` trước khi import.
- `nullglob`/`failglob` có cả hai trạng thái bật và tắt.
- `PWD` có dấu cách; thư viện không tự chuyển thư mục.
- `PATH` khác giữa laptop và runner CI; không ưu tiên executable lạ.
- Source hai lần không nhân đôi PATH hoặc thay lặp handler trap.
- Caller đã có function/alias tên gần giống tên API.
- Tác vụ được gọi với đường dẫn có dấu cách, ký tự glob, tên bắt đầu bằng dấu `-`.
- Một API trả nonzero giữa chừng; caller nhận đúng mã và stderr.
- File output không ghi được; không công bố output dở dang.
- Quyền, shell và phiên bản tại runtime khác máy phát triển.
- Thư viện không tự bật `set -x` khiến log có secret.

**Kết luận vận hành:** Mỗi kiểm thử phải trả lời một câu hỏi cụ thể về **tác động được phép và không được phép**. Đừng chỉ test rằng thư viện “source không báo lỗi”, vì lỗi khó nhất thường xuất hiện ở **những lệnh chạy sau import**.

## 27. Bài thực hành và đáp án

Những bài sau được chạy trong **Bash con/subshell** hoặc chỉ yêu cầu phân tích tình huống, tránh làm thay đổi phiên terminal. Chỉ dùng file thư viện được tin cậy và dữ liệu thử nghiệm.

### Bài A — Biến được gán ở cùng shell

```bash
bash -c '
  MODE=caller
  MODE=library
  printf "MODE=%s\n" "$MODE"
'
```

**Đáp án:** `MODE=library`. Khi thư viện được source vào cùng shell, phép gán top-level cũng có khả năng sửa giá trị của caller.

### Bài B — Tiến trình con có làm thay đổi biến của cha không?

```bash
bash -c '
  MODE=caller
  bash -c "MODE=library"
  printf "MODE=%s\n" "$MODE"
'
```

**Đáp án:** Giá trị ở shell cha vẫn là `caller`; Bash con không đưa những phép gán biến của nó ngược về shell cha.

### Bài C — Hàm có `cd` ảnh hưởng caller

```bash
bash -c '
  f() { cd / || return 1; }
  f
  printf "PWD=%s\n" "$PWD"
'
```

**Đáp án:** Bash con hiện tại đổi `PWD` sang `/` khi `cd` thành công. Nếu hàm tương tự được source rồi gọi trong script chính, script chính cũng bị đổi thư mục.

### Bài D — Hàm dùng subshell

```bash
bash -c '
  before=$PWD
  f() ( cd / || return 1; )
  f
  if [[ "$PWD" == "$before" ]]; then
    printf "PWD preserved\n"
  fi
'
```

**Đáp án:** `PWD preserved`. Biến và directory thay đổi bên trong `( ... )` không sửa `PWD` của Bash gọi.

### Bài E — `pipefail` thay đổi mã thoát

```bash
bash -c '
  set +o pipefail
  false | true
  printf "before=%s\n" "$?"

  set -o pipefail
  false | true
  printf "after=%s\n" "$?"
'
```

**Đáp án:** Thông thường `before=0` và `after=1`. Nếu thư viện bật `pipefail` tại import, các nhánh `&&`/`||` ở caller có thể đổi hành vi.

### Bài F — `nullglob` làm mất pattern không khớp

```bash
bash -c '
  shopt -u nullglob failglob
  a=( *.unlikely-ext-demo )
  printf "before=%d\n" "${#a[@]}"

  shopt -s nullglob
  a=( *.unlikely-ext-demo )
  printf "after=%d\n" "${#a[@]}"
'
```

**Đáp án:** Nếu không có file khớp, mảng `a` ban đầu thường có một phần tử literal, rồi trở thành mảng rỗng. Do đó `before=1` và `after=0`. Thay đổi ở Bash con không ảnh hưởng Bash cha.

### Bài G — Dynamic scoping của `local`

```bash
bash -c '
  change() { shared=changed; }
  outer() {
    local shared=original
    change
    printf "%s\n" "$shared"
  }
  outer
'
```

**Đáp án:** In `changed`. Hàm `change` không có binding riêng nên sửa `shared` local của hàm `outer` theo phạm vi động của Bash.

### Bài H — `readonly` không phải “private”

Một thư viện có dòng top-level:

```bash
# Nội dung giả định, không source trong shell thật:
# readonly MODE=production
```

**Đáp án:** Caller có thể không thể thay hoặc unset `MODE` trong shell đó. `readonly` không tạo namespace riêng của thư viện và khó hoàn tác.

### Bài I — `return` và `exit` khác nhau khi source

Một thư viện gọi `exit 7` để báo thiếu dependency. Điều gì xảy ra nếu script chính đã source file ấy?

**Đáp án:** `exit` có thể kết thúc **chính script đang source**, khiến caller không chạy những dòng tiếp theo. Với thư viện chỉ dành để source, `return 7` có thể kết thúc quá trình đọc thư viện và đưa trạng thái về caller cho caller xử lý; nhưng một file được chạy trực tiếp lại có ngữ cảnh `return` khác.

### Bài J — Vì sao `set -x` của thư viện có rủi ro?

Một thư viện bật `set -x` ở top-level, caller tiếp tục chạy chương trình có token trong đối số.

**Đáp án:** Xtrace có thể in các lệnh/đối số đã được mở rộng vào stderr, làm lộ token trong log CI. Thư viện không nên tự bật tracing toàn phiên mà không có hợp đồng bảo mật và phạm vi rõ ràng.

### Bài K — Import hai lần có thể nhân đôi PATH

Giả sử thư viện có:

```bash
# Ví dụ về tác động ở module scope:
# PATH="/opt/acme/bin:$PATH"
```

**Đáp án:** Sau hai lần `source`, thành phần `/opt/acme/bin` có thể xuất hiện hai lần. Thư viện cần quy tắc idempotency, tránh thay PATH ngoài ý muốn hoặc cung cấp một hàm init riêng.

### Bài L — Đưa `cd` vào subshell

Thư viện có:

```bash
scan() {
  cd "$1" || return 1
  printf 'Scanning: %s\n' "$PWD"
}
```

Viết lại:

```bash
scan() (
  cd "$1" || return 1
  printf 'Scanning: %s\n' "$PWD"
)
```

**Đáp án:** Phiên bản thứ hai không thay `PWD` của caller. Nếu thêm bước tạo/xóa file, những thay đổi đó **vẫn tồn tại** trên filesystem.

### Bài M — PowerShell dot source và call operator

```powershell
. .\common.ps1
& .\common.ps1
```

**Đáp án:** Dấu chấm và khoảng trắng **dot-source** file vào scope hiện tại, còn `&` gọi script trong scope của nó theo quy tắc PowerShell. Cả hai đều có thể chạy mã tạo file hoặc gửi request; chỉ khác cách xử lý scope của biến/hàm thông thường.

### Bài N — PowerShell module có tự cách ly filesystem không?

Một `.psm1` chỉ export một hàm, nhưng code ở top-level gọi `Set-Location`, sửa `$env:PATH` và tạo file.

**Đáp án:** Không. Module session state giúp tổ chức tên và phạm vi, **không sandbox hóa** tác động bên ngoài. Import có thể đổi location/environment và đã ghi file.

### Bài O — CMD `SETLOCAL` có hoàn tác file đã bị xóa không?

```bat
@echo off
setlocal
set "MODE=temp"
rem Some other command modifies an external file.
endlocal
```

**Đáp án:** `ENDLOCAL` khôi phục environment của scope CMD phù hợp, **không hoàn tác** việc sửa/xóa file. Muốn giữ dữ liệu phải có backup, transaction hoặc kế hoạch rollback riêng.

### Bài P — Có thể restore hoàn toàn chỉ bằng việc gán lại PATH không?

Một thư viện đã ghi đè file, đặt biến `readonly`, thay `trap EXIT` và sửa `PATH`.

**Đáp án:** Không. Khôi phục PATH giải quyết **một** phần của trạng thái. File đã bị ghi đè cần cơ chế phục hồi dữ liệu; readonly thường không thể gỡ; trap cần quản lý đặc biệt. Thiết kế import ít tác động từ đầu dễ kiểm soát hơn việc cố sửa mọi thứ sau import.

## 28. Câu hỏi tự kiểm tra

1. **Vì sao `source lib.sh` không chỉ đơn giản là import tên hàm?** Vì nó thực thi mọi câu lệnh của file trong shell hiện tại.
2. **`bash lib.sh` khác `source lib.sh` ở điểm nào?** Bash con xử lý file trong tiến trình riêng, không tự đổi biến/`PWD`/option của caller.
3. **Một hàm định nghĩa lúc import đã tự đổi `PWD` chưa?** Chưa nếu chỉ khai báo; nhưng một lệnh `cd` bên trong sẽ đổi `PWD` khi hàm thông thường được gọi.
4. **Tại sao biến `status` ở module scope dễ gây lỗi?** Có thể ghi đè biến caller cùng tên.
5. **`local` của Bash có namespace tuyệt đối riêng cho một hàm không?** Không; biến local có dynamic scoping đối với những hàm được gọi bên trong.
6. **Đặt `readonly` ở top-level thư viện có thể gây gì?** Làm tên biến của caller không thể gán lại/unset bình thường.
7. **`export PATH=...` ảnh hưởng ai?** Shell hiện tại và environment của những tiến trình con được khởi chạy sau đó.
8. **Tại sao thêm một thư mục không tin cậy lên đầu PATH nguy hiểm?** Có thể ưu tiên executable của thư mục đó khi caller gọi bằng tên trần.
9. **`IFS` thay đổi điều gì?** Quy tắc tách từ/field trong những ngữ cảnh shell áp dụng IFS.
10. **`set -o pipefail` của thư viện có ảnh hưởng đoạn pipeline sau import không?** Có nếu chạy trong cùng Bash.
11. **`set -e` từ thư viện có bảo đảm bắt hết mọi lỗi không?** Không; errexit có nhiều ngoại lệ theo ngữ cảnh.
12. **Vì sao `set -x` cần kiểm soát?** Có thể làm lộ dữ liệu nhạy cảm qua trace trên stderr.
13. **`shopt -s nullglob` ảnh hưởng unmatched glob thế nào?** Pattern không khớp bị loại khỏi danh sách kết quả.
14. **`cd` trong hàm Bash thông thường có thể đổi directory của caller không?** Có.
15. **`umask 077` ở module scope có thể ảnh hưởng gì?** Quyền mặc định của file/thư mục được tạo sau đó.
16. **`trap ... EXIT` khi source có thể ghi đè handler caller không?** Có.
17. **`exit` khác `return` trong file được source thế nào?** Exit có thể kết thúc shell gọi, return kết thúc source/hàm theo ngữ cảnh.
18. **`set --` ở thư viện có thể ảnh hưởng tham số vị trí không?** Có, tùy ngữ cảnh và cách source.
19. **Hàm Bash có thân `( ... )` giúp gì?** Cách ly thay đổi trạng thái nội bộ như biến, `cd`, `set`, `shopt`.
20. **Subshell có tự hoàn tác file bị xóa không?** Không.
21. **Nếu cần thay đổi caller, API nên làm gì?** Công khai tên trạng thái bị đổi, thời điểm, phạm vi, mã lỗi và cách khôi phục.
22. **Vì sao snapshot toàn shell khó?** Một số trạng thái có attributes, trap, descriptor và resource limits khó hoặc không thể đảo.
23. **POSIX `sh` có bảo đảm `shopt`/`BASH_SOURCE`/`local` không?** Không.
24. **Dot sourcing trong PowerShell ảnh hưởng scope nào?** Scope hiện tại.
25. **PowerShell `Import-Module` có phải sandbox không?** Không, module code vẫn có tác động ra session và bên ngoài.
26. **`Push-Location`/`Pop-Location` dùng làm gì?** Quản lý khôi phục vị trí theo stack khi phải thay directory tạm.
27. **`SETLOCAL` trong CMD có phải rollback filesystem không?** Không; nó quản lý môi trường CMD.
28. **Nếu source hai lần và PATH lặp, nên làm gì?** Thiết kế import idempotent hoặc thay PATH trong một API được gọi có chủ đích.
29. **Trước khi source thư viện chưa tin cậy, có đủ dùng subshell không?** Không; subshell không ngăn file/network side effects.
30. **Tiêu chí chính để đánh giá thư viện có an toàn cho caller là gì?** Có hợp đồng rõ và kiểm thử xác nhận trạng thái chỉ thay đổi trong phạm vi được phép.

## 29. Checklist khi thiết kế, nạp hoặc gọi thư viện shell

- [ ] Đã xác định thư viện dùng **Bash**, POSIX `sh`, PowerShell hay CMD, và phiên bản tối thiểu?
- [ ] Đã phân biệt **import-time side effects** và **call-time side effects** của từng API?
- [ ] Khi import, file có chỉ khai báo hàm/API cần thiết, không tự chạy thao tác nghiệp vụ?
- [ ] Đã tránh ghi đè các biến tên chung như `status`, `mode`, `count` hay `result` ở module scope?
- [ ] Các biến nội bộ Bash đã dùng `local` trong hàm và được xem xét theo **dynamic scoping**?
- [ ] Đã tránh `readonly` trên tên biến có thể thuộc caller nếu không có hợp đồng?
- [ ] Đã xác định mọi thay đổi `PATH`, `IFS`, `CDPATH`, environment và thứ tự tìm executable?
- [ ] Đã tránh thêm `.` hoặc đường dẫn không tin cậy vào đầu `PATH`?
- [ ] Đã xác định `set -e`, `set -u`, `set -f`, `pipefail` và `set -x` có bị thư viện đổi không?
- [ ] Đã xác định `nullglob`, `failglob`, `dotglob` và những `shopt` khác có bị thay không?
- [ ] Đã tránh tự đổi `PWD` bằng `cd` ở top-level thư viện?
- [ ] Đã dùng subshell hoặc cơ chế khôi phục rõ ràng khi một tác vụ cần đổi directory tạm?
- [ ] Đã xác định `umask`, `ulimit` và resource limits có bị thay không?
- [ ] Đã tránh tự ghi đè `trap EXIT`/signal handler của caller?
- [ ] Đã tránh tên hàm/alias trùng với caller hoặc executable có sẵn?
- [ ] Đã phân biệt `return`, `exit` và `exec` trong file được source?
- [ ] Đã tránh thay `$@`/`$1` bằng `set --` ngoài hợp đồng?
- [ ] API có nhận đối số bằng `"$@"` và trả mã thoát rõ, không che lỗi bằng lệnh log?
- [ ] Stdout của API trả dữ liệu có được giữ sạch khỏi thông báo tiến độ và lỗi?
- [ ] Đã nêu rõ tác động **cố ý** mà caller phải đồng ý trước khi gọi?
- [ ] Đã biết rằng subshell **không rollback** việc ghi/xóa file, network hay tác động từ tiến trình con?
- [ ] Trên PowerShell, đã phân biệt dot sourcing, call operator, module scope, `$env:` và `$global:`?
- [ ] Trên PowerShell, đã dùng `try/finally`, `Push-Location`/`Pop-Location` hoặc cmdlet parameter khi cần?
- [ ] Trên CMD, đã hiểu `CALL`, `SETLOCAL`/`ENDLOCAL` và `PUSHD`/`POPD`?
- [ ] Đã xác định đường dẫn import không phụ thuộc vô tình vào current working directory?
- [ ] Đã kiểm tra hành vi **source nhiều lần** và tránh nhân đôi PATH, trap hoặc công việc init?
- [ ] Đã thử với caller bật/tắt những tùy chọn shell quan trọng và có function trùng tên?
- [ ] Đã thử xử lý lỗi giữa chừng, mất quyền truy cập, đường dẫn có khoảng trắng và output không ghi được?
- [ ] Đã chỉ chạy mã tin cậy, tách credential production khỏi thử nghiệm và kiểm tra quyền của file thư viện?
- [ ] Đã xác minh trong đúng **CI runner/container/PowerShell/Bash** nơi hệ thống thật sẽ vận hành?

**Ghi nhớ:** `source` và dot sourcing không phải chỉ “nhập tên hàm”: chúng **thực thi mã trong môi trường caller**, nên có thể thay đổi biến, environment, `PATH`, `IFS`, `set`/`shopt`, `PWD`, `umask`, trap, function và cả vòng đời shell. Thiết kế đáng tin bắt đầu bằng **import ít tác động**, hàm có tên và hợp đồng rõ ràng, phạm vi cục bộ/subshell cho thay đổi nội bộ và kiểm tra mã thoát. Khi một tác động phụ là mục tiêu của API, hãy làm nó **hiển thị, có chủ đích và kiểm thử được**. Và luôn phân biệt **cách ly trạng thái shell** với **khả năng sửa dữ liệu bên ngoài**: subshell không phải sandbox hoặc hệ thống rollback.
