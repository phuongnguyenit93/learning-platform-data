# Đánh dấu biến để truyền bằng export trong shell kiểu POSIX

> **Chương:** Biến môi trường  
> **Trọng tâm:** Dùng `export` trong shell kiểu POSIX để đưa một biến vào môi trường của chương trình được khởi chạy sau đó; phân biệt biến shell với biến môi trường, hiểu thời điểm kế thừa giá trị, ranh giới tiến trình, và cách kiểm tra một cách an toàn. Các ví dụ chính viết theo cú pháp POSIX `sh`; ghi chú riêng nêu điểm khác với Bash và PowerShell.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **shell variable**, **environment variable**, thuộc tính **exported**, **scope** và **lifetime**.
2. Dùng đúng các dạng POSIX `export NAME`, `export NAME=value` và phép gán `NAME=value command`.
3. Dự đoán một tiến trình con đọc được biến nào, giá trị tại thời điểm khởi chạy là gì, và vì sao biến của con không tự cập nhật ngược về cha.
4. Giải thích khác nhau giữa chạy một file bằng `sh file.sh` và nạp file bằng `. ./file.sh`.
5. Biết cách kiểm tra riêng biến shell và environment, xử lý giá trị chứa khoảng trắng, giá trị rỗng, biến chưa được đặt, và tránh in bí mật ra log.
6. Ứng dụng `export` cho cấu hình môi trường của script, PATH và lệnh con, đồng thời phân biệt cú pháp tương ứng trong PowerShell.

**Điều kiện học:** Bạn đã quen với tên lệnh, đối số, dấu nháy đơn/kép và đường dẫn tương đối. Tất cả bài thực hành đều dùng tên biến giả lập trong một subshell hoặc thư mục lab riêng; không cần quyền quản trị.

## 2. Ba khái niệm khác nhau nhưng thường bị gọi chung là “biến môi trường”

Một shell vừa là **trình thông dịch lệnh**, vừa là **một tiến trình** có environment riêng. Vì vậy cần phân biệt:

| Khái niệm | Nằm ở đâu? | Ai nhìn thấy? | Ví dụ |
|---|---|---|---|
| **Biến shell** | Trong trạng thái của shell hiện tại. | Các lệnh/bộ phận chạy trong shell đó theo quy tắc scope. | `topic='shell'`. |
| **Thuộc tính exported** | Một dấu đánh dấu trên tên biến của shell. | Shell dùng dấu này khi xây environment cho lệnh được thực thi. | `export topic`. |
| **Environment variable** | Cặp tên/giá trị truyền cho một tiến trình. | Tiến trình nhận nó và thường có thể truyền bản tương ứng cho con của mình. | `sh -c 'printf "%s\n" "$topic"'`. |

**Export không “gửi ngay” biến cho mọi chương trình đang chạy.** Nó đánh dấu biến trong **shell hiện tại** để giá trị được đưa vào environment của **lệnh được khởi chạy về sau**. Một tiến trình con đã được tạo từ trước không tự được cập nhật.

~~~text
Shell A đang chạy
  topic=local              (biến shell chưa export)
  export MODE=development  (biến shell được đánh dấu exported)
              |
              | Shell A khởi chạy chương trình / shell B
              v
Chương trình B nhận environment lúc bắt đầu
  MODE=development
  (thường không có topic)
              |
              +-- B có thể sửa MODE của chính B
              +-- A không tự nhận thay đổi từ B
~~~

Không phải mọi biến mà shell tự quản lý đều có thể được biểu diễn đầy đủ dưới dạng environment: environment thông dụng là các chuỗi tên/giá trị. Dữ liệu kiểu mảng, hàm, đối tượng, cấu trúc lồng nhau hoặc giá trị chứa byte NUL cần cách truyền khác; đừng coi `export` là cơ chế tuần tự hóa mọi dữ liệu.

## 3. Cú pháp `export` theo POSIX

### 3.1. Gán, đánh dấu và gán kèm đánh dấu

~~~sh
course='shell-basics'         # Tạo biến trong shell hiện tại.
export course                 # Đánh dấu course để truyền cho lệnh con.

export APP_MODE='development' # Gán và đánh dấu trong một lệnh.
APP_MODE='testing'            # Gán lại; thuộc tính exported vẫn còn.
~~~

Ba quy tắc quan trọng:

- `NAME=value` là phép gán biến, **chưa tự bảo đảm** biến được đưa vào environment nếu tên chưa được export.
- `export NAME` đánh dấu tên biến để xuất khi shell khởi chạy lệnh kế tiếp. Nếu đã gán giá trị trước đó, giá trị hiện có được dùng.
- `export NAME=value` vừa gán vừa đánh dấu. Sau đó gán lại `NAME=another` không xóa thuộc tính exported.

Một tên biến shell POSIX thông thường gồm chữ cái, chữ số và dấu gạch dưới, không bắt đầu bằng chữ số. Dùng tên như `APP_MODE` hoặc `PROJECT_ROOT` để dễ đọc; tránh tên có dấu cách, dấu trừ hoặc dấu chấm. Tên biến môi trường thường phân biệt hoa/thường trên hệ thống Unix; `APP_MODE` và `app_mode` thường là hai tên khác nhau.

**Chú ý cú pháp:** Phép gán trong POSIX shell không có khoảng trắng quanh dấu `=`:

~~~sh
APP_MODE='dev'       # Phép gán.
export APP_MODE

# Không phải phép gán biến:
# APP_MODE = 'dev'
~~~

### 3.2. Kiểm tra giá trị mà không in cả environment

~~~sh
course='shell-basics'
export course

printf 'Trong shell: <%s>\n' "$course"
sh -c 'printf "Trong shell con: <%s>\n" "$course"'
~~~

Cả hai vị trí đều in `shell-basics`. Dấu nháy **đơn** bao đoạn lệnh được đưa cho `sh -c` giúp tránh việc shell cha mở rộng `$course` trước khi lệnh con chạy.

Để xem các tên được đánh dấu exported trong shell POSIX, có thể dùng:

~~~sh
export -p
~~~

Đầu ra và cách quote của `export -p` có thể khác giữa các shell. **Không in toàn bộ environment hoặc danh sách export vào log công khai**, vì có thể chứa token hay thông tin nhạy cảm. Khi cần kiểm chứng một tên cụ thể, ưu tiên thử nó bằng một tiến trình con như các ví dụ trên.

### 3.3. Một tên đã export khác một tên chỉ có trong shell

~~~sh
(
    unset LAB_LOCAL LAB_EXPORTED
    LAB_LOCAL='visible-here'
    LAB_EXPORTED='visible-to-child'
    export LAB_EXPORTED

    printf 'parent: local=%s exported=%s\n' "$LAB_LOCAL" "$LAB_EXPORTED"
    sh -c 'printf "child: local=<%s> exported=<%s>\n" "${LAB_LOCAL-unset}" "${LAB_EXPORTED-unset}"'
)
~~~

Kết quả dự kiến:

~~~text
parent: local=visible-here exported=visible-to-child
child: local=<unset> exported=<visible-to-child>
~~~

Trong shell con, cách viết `${LAB_LOCAL-unset}` nghĩa là “nếu biến chưa được đặt, dùng chữ `unset`”. Điều này giúp phân biệt **biến không có trong environment** với một biến có giá trị **chuỗi rỗng**.

Ở ví dụ trên, `unset` chạy **bên trong subshell bao ngoài**, nên không xóa các biến cùng tên nếu chúng tồn tại ở phiên shell tương tác. Các tên `LAB_*` được chọn riêng để giảm xung đột.

## 4. Cơ chế truyền biến cho tiến trình con

### 4.1. Shell tạo environment tại thời điểm gọi lệnh

~~~sh
(
    export LAB_STAGE='first'
    sh -c 'printf "child A: %s\n" "$LAB_STAGE"'

    LAB_STAGE='second'
    sh -c 'printf "child B: %s\n" "$LAB_STAGE"'
)
~~~

Kết quả:

~~~text
child A: first
child B: second
~~~

`export` đánh dấu biến; mỗi khi một lệnh con được khởi chạy, environment của nó được xây từ các giá trị **hiện hành**. Vì thế không cần gọi `export` lại sau từng phép gán.

### 4.2. Con thay đổi environment của nó, cha không tự đổi theo

~~~sh
(
    export LAB_STAGE='parent'
    sh -c 'LAB_STAGE=child; printf "in child: %s\n" "$LAB_STAGE"'
    printf 'in parent: %s\n' "$LAB_STAGE"
)
~~~

Kết quả:

~~~text
in child: child
in parent: parent
~~~

Environment không phải bộ nhớ được đồng bộ hai chiều. Khi tiến trình con sửa một biến, đó là trạng thái của chính nó và những tiến trình tiếp theo mà **nó** khởi chạy. Tiến trình cha không tự được cập nhật chỉ nhờ phép gán trong con.

### 4.3. Biến đã được export vẫn chỉ tồn tại trong vòng đời phù hợp

Thay đổi `export` trong một terminal thường không tự tồn tại ở terminal mới hay lần đăng nhập sau. Một cửa sổ terminal khác đã mở trước đó là một tiến trình/phiên độc lập, không tự “nghe” biến được chỉnh trong cửa sổ hiện tại.

Muốn đặt cấu hình khi khởi động phiên mới, cần nghiên cứu **startup file/profile** phù hợp và cách shell được mở. Chẳng hạn Bash có các file khởi động khác nhau tùy interactive/login; POSIX `sh` có quy tắc riêng. Không áp dụng máy móc `~/.bashrc` cho mọi shell hoặc mọi môi trường chạy lệnh.

## 5. Gán môi trường tạm thời cho một lệnh

Không phải cấu hình nào cũng cần lưu trong shell hiện tại. Với lệnh ngoài, POSIX shell cho phép đặt phép gán **ngay trước tên lệnh**:

~~~sh
(
    LAB_MODE='normal'
    printf 'parent before: %s\n' "$LAB_MODE"
    LAB_MODE='special' sh -c 'printf "child: %s\n" "$LAB_MODE"'
    printf 'parent after: %s\n' "$LAB_MODE"
)
~~~

Kết quả:

~~~text
parent before: normal
child: special
parent after: normal
~~~

Trong trường hợp này, `LAB_MODE=special` được đưa vào environment của **một lệnh `sh`**; nó không làm giá trị `LAB_MODE` trong shell cha đổi lâu dài. Cách này đặc biệt hữu ích khi chạy thử ứng dụng với `APP_MODE=test` mà không sửa cấu hình phần còn lại của phiên.

**Phạm vi hiệu lực phụ thuộc loại lệnh:** theo POSIX, assignment đứng trước một **special builtin** có quy tắc tồn tại khác assignment đứng trước một chương trình ngoài. Khi dạy cú pháp “chỉ một lệnh”, dùng chương trình ngoài như `sh -c` để tránh suy diễn sai rằng mọi builtin đều cư xử giống nhau.

Ngoài ra có tiện ích `env` để dựng environment cho một lệnh:

~~~sh
env LAB_MODE='temporary value' sh -c 'printf "mode=<%s>\n" "$LAB_MODE"'
~~~

`env` hữu ích khi muốn cung cấp một hoặc nhiều cặp tên/giá trị. Các tùy chọn cụ thể cần xem theo môi trường hệ điều hành. Tránh dùng `env` không kèm bộ lọc để dump toàn bộ environment lên console hoặc vào log nếu trong đó có thông tin bí mật.

## 6. Export, shell scope và cơ chế nạp script

### 6.1. Hàm shell chạy trong cùng shell

~~~sh
(
    LAB_MODE='outer'

    set_mode() {
        LAB_MODE='from-function'
        export LAB_MODE
    }

    set_mode
    printf 'after function: %s\n' "$LAB_MODE"
    sh -c 'printf "child: %s\n" "$LAB_MODE"'
)
~~~

Kết quả:

~~~text
after function: from-function
child: from-function
~~~

Trong POSIX shell, gọi function thông thường không tự tạo một tiến trình độc lập; do đó phép gán biến và `export` trong function có thể thay đổi trạng thái của shell đang gọi nó. POSIX không yêu cầu `local`; `local` có trong Bash và một số shell khác nhưng **không phải cú pháp portable POSIX sh**.

Nếu function cần làm việc với dữ liệu tạm, ưu tiên tham số và output rõ ràng; nếu cần cô lập mọi thay đổi biến, có thể chạy phần việc trong subshell `(...)`.

### 6.2. Subshell: có trạng thái ban đầu nhưng không ghi ngược

~~~sh
(
    export LAB_MODE='outer'
    (
        LAB_MODE='inner'
        export LAB_ONLY_INNER='inside'
        sh -c 'printf "child of inner: %s / %s\n" "$LAB_MODE" "$LAB_ONLY_INNER"'
    )
    printf 'outer again: %s / <%s>\n' "$LAB_MODE" "${LAB_ONLY_INNER-unset}"
)
~~~

Kết quả:

~~~text
child of inner: inner / inside
outer again: outer / <unset>
~~~

Ngoặc tròn `(...)` tạo môi trường subshell theo quy tắc shell. Phép gán và dấu export thay đổi **bên trong subshell**, không tự áp dụng lên shell bao ngoài khi subshell kết thúc.

Trong một số shell, pipeline cũng tạo subshell cho các phần tử của nó. Vì vậy không nên mặc định rằng `export` hoặc phép gán trong một vòng `while` nằm ở cuối pipeline sẽ còn thấy được sau pipeline. Chi tiết có thể khác giữa Bash, dash, ksh và tùy chọn của shell.

### 6.3. Chạy file bằng `sh` khác nạp file bằng dấu chấm

Giả sử file `settings.sh` chứa:

~~~sh
LAB_MODE='configured'
export LAB_MODE
~~~

Trong terminal:

~~~sh
LAB_MODE='before'
export LAB_MODE

sh ./settings.sh           # Một tiến trình sh mới.
printf '%s\n' "$LAB_MODE"

. ./settings.sh            # Nạp file vào shell hiện tại.
printf '%s\n' "$LAB_MODE"
~~~

Kết quả ở hai dòng `printf` lần lượt là `before` và `configured`.

| Cách dùng | Mã chạy ở đâu? | Export bên trong tác động tới ai? |
|---|---|---|
| `sh ./settings.sh` | Tiến trình shell riêng. | Bản thân tiến trình script và các lệnh con của nó. |
| `. ./settings.sh` | Shell hiện tại. | Shell đang chạy và các lệnh được khởi chạy từ nó về sau. |
| `( . ./settings.sh )` | Subshell tạm. | Subshell và các con của nó; shell cha không bị sửa. |

**Chú ý:** dấu `.` (dot command) là cú pháp chuẩn POSIX để nạp file vào phiên. Từ khóa `source` phổ biến trong Bash nhưng không được POSIX yêu cầu. Chỉ dot-source file đáng tin: nội dung được thực thi trong phiên hiện tại, có thể thay đổi biến, PATH, CWD và các trạng thái shell khác.

## 7. `export` và `PATH`: ứng dụng thường gặp nhưng cần thận trọng

`PATH` là biến môi trường liệt kê những thư mục mà shell và nhiều chương trình dùng khi phân giải tên lệnh. Trong môi trường Unix/POSIX, các phần tử thường phân cách bằng dấu hai chấm `:`.

~~~sh
printf 'PATH=<%s>\n' "$PATH"
command -v sh
~~~

Nếu một chương trình nằm trong thư mục đáng tin `/opt/example/bin`, có thể bổ sung thư mục đó vào PATH trong phiên:

~~~sh
PATH="/opt/example/bin:$PATH"
export PATH
command -v example-tool
~~~

Đoạn trên chỉ minh họa: thư mục và chương trình có thể không tồn tại trên máy của bạn. Khi viết script, nên kiểm tra trước thư mục có thực sự hợp lệ, không thuộc quyền sửa của người không đáng tin và lệnh cần chạy đã được phân giải tới đúng file.

### 7.1. Đổi PATH trong phiên khác với cấu hình toàn hệ thống

`export PATH` chỉ bảo đảm `PATH` trong environment phù hợp của tiến trình được tạo về sau. Nó **không tự ghi** vào file cấu hình hệ điều hành, không sửa PATH của tiến trình đang tồn tại, và không bảo đảm thay đổi còn khi mở terminal mới.

### 7.2. Không đưa thư mục hiện tại vào PATH như giải pháp mặc định

Trong PATH kiểu POSIX, thành phần rỗng và dấu `.` có thể dẫn tới việc tìm chương trình ở CWD. Điều này có rủi ro: ở một thư mục không đáng tin, tên lệnh quen thuộc có thể trỏ tới chương trình khác.

Ví dụ:

~~~sh
# Chỉ là minh họa về điều nên xem xét, KHÔNG chạy như cấu hình khuyến nghị:
# PATH=".:$PATH"
~~~

Ưu tiên gọi chương trình theo **đường dẫn đã biết**, kiểm tra bằng `command -v` và chỉ thêm thư mục đáng tin vào PATH. Khi cần chạy file trong CWD, dùng đường dẫn tường minh như `./tool` thay vì làm thay đổi nguyên tắc tìm lệnh của toàn phiên.

## 8. Quoting và loại dữ liệu khi export

### 8.1. Giá trị chứa khoảng trắng

~~~sh
(
    export LAB_CONFIG_DIR="$HOME/my projects"
    sh -c 'printf "config=<%s>\n" "$LAB_CONFIG_DIR"'
)
~~~

Kết quả là một chuỗi đường dẫn có khoảng trắng (nếu `$HOME` được thiết lập). Dấu nháy kép bảo vệ giá trị và cho phép `$HOME` được mở rộng; vì vậy cách viết trên tạo một giá trị gắn với tên `LAB_CONFIG_DIR`.

Trong POSIX shell, nên quote phép đọc biến trong đối số thông thường:

~~~sh
printf '<%s>\n' "$LAB_CONFIG_DIR"
~~~

Nếu bỏ quote khi dùng biến làm đối số cho lệnh khác, shell có thể tách giá trị theo `IFS` và mở rộng wildcard. Đây là lỗi **khi sử dụng biến**, không có nghĩa export đã làm mất khoảng trắng.

### 8.2. Phân biệt chưa đặt và chuỗi rỗng

~~~sh
(
    unset LAB_OPTION
    export LAB_OPTION
    sh -c 'printf "unset or empty? <%s>\n" "${LAB_OPTION-unset}"'

    LAB_OPTION=''
    export LAB_OPTION
    sh -c 'printf "value=<%s>; is set=<%s>\n" "$LAB_OPTION" "${LAB_OPTION+yes}"'
)
~~~

Với shell POSIX thông dụng, phần đầu cho giá trị thay thế `unset`, còn phần sau cho `value=<>; is set=<yes>`. Biến rỗng và biến không có giá trị là hai trường hợp cần phân biệt khi thiết kế cấu hình. POSIX parameter expansion có các dạng:

| Cú pháp | Dùng để hỏi |
|---|---|
| `${NAME-word}` | Dùng `word` nếu biến **chưa được đặt**. |
| `${NAME:-word}` | Dùng `word` nếu biến **chưa đặt hoặc rỗng**. |
| `${NAME+word}` | Dùng `word` nếu biến **đã được đặt**, kể cả rỗng. |
| `${NAME:+word}` | Dùng `word` chỉ khi biến **đã đặt và khác rỗng**. |

Các cú pháp này giúp kiểm tra dữ liệu đầu vào của script mà không cần in toàn bộ environment.

### 8.3. Biến environment không phải kho chứa dữ liệu tùy ý

Trên nhiều hệ thống, environment của tiến trình là các chuỗi ký tự, không hỗ trợ byte NUL ở bên trong giá trị; dung lượng còn bị giới hạn theo nền tảng, đặc biệt khi khởi chạy tiến trình. Một số dữ liệu có xuống dòng có thể truyền được nhưng khó đọc khi xuất vào log hoặc khi các công cụ tách dòng. Với cấu hình phức tạp, hãy cân nhắc file cấu hình hoặc truyền tham số có cấu trúc.

## 9. Export, mã thoát và lỗi trong script

### 9.1. Đừng đánh đồng trạng thái gán biến với trạng thái lệnh con

Trong một số shell, lệnh:

~~~sh
export LAB_VALUE="$(some_command)"
~~~

có thể khiến bạn mất khả năng nhận biết mã thoát không thành công của `some_command` nếu chỉ kiểm tra trạng thái của lệnh `export`. Hãy tách riêng bước tạo giá trị và bước đánh dấu:

~~~sh
value=$(printf '%s' 'generated') || {
    printf '%s\n' 'Failed to obtain value' >&2
    exit 1
}
export value
~~~

Ví dụ dùng `printf` để có thể chạy ở nhiều môi trường; trong thực tế, `printf` có thể được thay bằng lệnh lấy dữ liệu hoặc đọc cấu hình. Việc kiểm tra mã thoát riêng giúp script không báo “thành công” giả khi bước sinh giá trị thất bại.

### 9.2. Kiểm tra tên biến và giá trị bắt buộc trước khi chạy chương trình

~~~sh
if [ -z "${APP_CONFIG-}" ]; then
    printf '%s\n' 'APP_CONFIG must be set and non-empty' >&2
    exit 2
fi

export APP_CONFIG
~~~

Ở đây `[ -z ... ]` kiểm tra giá trị rỗng sau khi đã dùng parameter expansion an toàn khi biến chưa được đặt. Chỉ export khi đạt điều kiện cấu hình. Một số trường hợp cần phân biệt “chưa đặt” và “đặt rỗng”; khi đó dùng các dạng expansion trong mục 8.2.

### 9.3. `unset` khác “bỏ dấu exported”

~~~sh
unset LAB_MODE
~~~

`unset` xóa biến/định nghĩa trong shell hiện tại theo quy tắc áp dụng; tiến trình con được tạo sau đó không còn nhận giá trị đó từ shell thông qua tên biến này. Trong **Bash**, `export -n NAME` có thể bỏ thuộc tính export nhưng giữ biến shell; **`export -n` không phải cú pháp POSIX portable**, nên không dùng trong script yêu cầu chạy trên `/bin/sh` đa nền tảng.

Lệnh `set -a` (allexport) là cơ chế POSIX khác: trong chế độ này, shell tự đánh dấu exported cho các biến được gán/tạo trong lúc chế độ bật; `set +a` tắt hành vi đó cho các phép gán tiếp theo. Tắt chế độ không tự xóa dấu exported đã có. Đây là công cụ mạnh và dễ đưa nhầm biến không mong muốn vào environment, nên ưu tiên `export` tường minh khi có thể.

## 10. Bash, dash và PowerShell: giống mục tiêu, khác cơ chế

### 10.1. Phần portable của POSIX sh

Các cú pháp được thiết kế để dùng trong shell tuân POSIX:

~~~sh
APP_MODE='test'
export APP_MODE
export APP_ROOT='/srv/app'
APP_MODE='once' sh -c 'printf "%s\n" "$APP_MODE"'
. ./config.sh
( export APP_MODE='isolated' )
~~~

Nếu bài tập hay dự án yêu cầu tương thích `/bin/sh`, tránh phụ thuộc những tính năng chỉ có trong Bash. Ví dụ `local`, `[[ ... ]]`, mảng Bash, `source`, `export -f` và `export -n` không thuộc tập tính năng POSIX bắt buộc.

Bash có hỗ trợ `export -f function_name` cho hàm Bash trong một số tình huống, nhưng **không phải cơ chế export environment thông thường của POSIX** và không nên dùng để truyền hàm qua nhiều shell khác loại. Để chia sẻ công cụ, dùng script hoặc giao diện tham số rõ ràng.

### 10.2. So sánh với PowerShell

Trong PowerShell, biến thường và biến môi trường nằm ở các namespace khác nhau:

~~~powershell
$mode = 'test'            # Biến PowerShell thông thường.
$env:APP_MODE = 'test'    # Biến environment của PowerShell process.

Write-Output $mode
Write-Output $env:APP_MODE
~~~

Không có lệnh `export` kiểu POSIX cần thiết để đưa `$mode` sang environment. Thay vào đó phải đặt `$env:APP_MODE` hoặc dùng API/lựa chọn tạo process thích hợp.

| Mục tiêu | POSIX sh / Bash | PowerShell |
|---|---|---|
| Biến thường | `mode='test'` | `$mode = 'test'` |
| Biến được truyền cho process con | `export MODE='test'` | `$env:MODE = 'test'` |
| Cấp giá trị tạm cho một lệnh | `MODE=test command` | Dùng cơ chế của PowerShell để lưu/đặt/khôi phục `$env:MODE` hoặc cấu hình process con; không sao chép nguyên cú pháp shell POSIX. |
| Lấy giá trị biến môi trường | `"$MODE"` | `$env:MODE` |
| Nạp file trong shell/phiên hiện tại | `. ./config.sh` | `. './config.ps1'` |
| Chạy file trong process mới | `sh ./script.sh` | `pwsh -File ./script.ps1` (nếu có `pwsh`). |

**Lưu ý PowerShell:** function hoặc file `.ps1` được gọi bằng `&` có thể chạy trong scope con **cùng process**, vì vậy gán `$env:APP_MODE` vẫn có thể thấy khi quay về caller. Chỉ khởi tạo process PowerShell mới mới tạo ranh giới environment độc lập theo nghĩa tiến trình.

## 11. Lab thực hành an toàn với POSIX sh

Lab sau vừa cho thấy những biến được truyền cho con, vừa phân biệt chạy file và dot-source. Bạn có thể chạy nguyên khối trong shell hỗ trợ cú pháp POSIX. **Chuẩn bị:** chọn thư mục có quyền ghi và xác nhận chưa có thư mục `export-lab`. Lab tạo mới thư mục đó và file `config.sh` bên trong. Toàn bộ lab được đặt trong subshell để không sửa các biến của phiên terminal cha.

~~~sh
(
    mkdir export-lab || exit 1
    cd export-lab || exit 1

    unset LAB_ONLY_SHELL LAB_EXPORTED LAB_FROM_FILE
    LAB_ONLY_SHELL='shell-only'
    LAB_EXPORTED='initial'
    export LAB_EXPORTED

    printf 'parent: local=%s exported=%s\n' "$LAB_ONLY_SHELL" "$LAB_EXPORTED"

    sh -c 'printf "child: local=<%s> exported=<%s>\n" "${LAB_ONLY_SHELL-unset}" "$LAB_EXPORTED"'

    LAB_EXPORTED='updated'
    sh -c 'printf "child after reassignment: %s\n" "$LAB_EXPORTED"'

    LAB_EXPORTED='temporary' sh -c 'printf "one command: %s\n" "$LAB_EXPORTED"'
    printf 'parent after one command: %s\n' "$LAB_EXPORTED"

    cat > ./config.sh <<'SH'
LAB_FROM_FILE='configured'
export LAB_FROM_FILE
printf 'script sees: %s\n' "$LAB_FROM_FILE"
SH

    sh ./config.sh
    printf 'after sh: <%s>\n' "${LAB_FROM_FILE-unset}"

    . ./config.sh
    printf 'after dot-source: %s\n' "$LAB_FROM_FILE"

    sh -c 'printf "child after dot-source: %s\n" "$LAB_FROM_FILE"'
)
~~~

### 11.1. Kết quả dự kiến

~~~text
parent: local=shell-only exported=initial
child: local=<unset> exported=<initial>
child after reassignment: updated
one command: temporary
parent after one command: updated
script sees: configured
after sh: <unset>
script sees: configured
after dot-source: configured
child after dot-source: configured
~~~

**Vì sao?**

- `LAB_ONLY_SHELL` không được export, nên không xuất hiện trong environment con.
- `LAB_EXPORTED` được đánh dấu exported; sau khi gán lại thành `updated`, tiến trình con mới nhìn thấy giá trị mới.
- Assignment prefix `LAB_EXPORTED='temporary' sh -c ...` chỉ thay đổi environment của lệnh con đó.
- `sh ./config.sh` chạy trong tiến trình mới, nên `LAB_FROM_FILE` không xuất hiện ở cha khi script kết thúc.
- `. ./config.sh` chạy trong shell của lab, nên `LAB_FROM_FILE` tồn tại ở đó và tiếp tục được truyền sang lệnh con sau cùng.
- Subshell `(...)` bao toàn lab cô lập thay đổi của nó khỏi terminal đã gọi.

### 11.2. Thử thay đổi một chi tiết

Hãy thử dự đoán trước khi chạy trong **một subshell khác**:

~~~sh
(
    unset LAB_TEST
    LAB_TEST='alpha'
    export LAB_TEST

    LAB_TEST='beta'
    sh -c 'printf "first child=%s\n" "$LAB_TEST"'

    unset LAB_TEST
    sh -c 'printf "second child=<%s>\n" "${LAB_TEST-unset}"'
)
~~~

Bạn sẽ nhận `first child=beta` và `second child=<unset>`. Điều cần nhớ là thuộc tính exported vẫn có hiệu lực sau một phép gán mới, nhưng biến bị `unset` không còn giá trị để truyền theo tên đó.

## 12. Mẫu script nhận cấu hình từ environment

Một chương trình thường nhận cấu hình từ environment vì caller (terminal, CI, launcher hoặc service) có thể đặt giá trị trước khi khởi chạy. Script sau yêu cầu `APP_MODE` khác rỗng; có giá trị thì in thông tin đã được kiểm tra:

~~~sh
#!/bin/sh
# run-app.sh: chỉ là mẫu minh họa, không ghi file hay gọi dịch vụ ngoài.

if [ -z "${APP_MODE-}" ]; then
    printf '%s\n' 'APP_MODE is required' >&2
    exit 2
fi

case "$APP_MODE" in
    development|testing|production)
        printf 'Starting with APP_MODE=%s\n' "$APP_MODE"
        ;;
    *)
        printf 'Unsupported APP_MODE\n' >&2
        exit 2
        ;;
esac

exit 0
~~~

Có thể chạy script bằng:

~~~sh
APP_MODE=testing sh ./run-app.sh
~~~

Hoặc:

~~~sh
export APP_MODE=testing
sh ./run-app.sh
~~~

Trong cả hai cách, tiến trình thực thi `run-app.sh` nhận `APP_MODE` trong environment và trả mã thoát `0` khi cấu hình hợp lệ. Nếu không có giá trị hoặc giá trị ngoài tập cho phép, trả mã thoát `2` và báo lỗi qua stderr.

### 12.1. Khi nào nên chọn tham số thay cho environment?

Chọn **tham số command-line** nếu giá trị gắn với một lần gọi riêng và cần được thể hiện rõ trong cách chạy. Chọn **environment** nếu giá trị đóng vai trò cấu hình phụ thuộc môi trường chạy như stage hoặc đường dẫn chung. Với dữ liệu phức tạp hoặc bí mật, cần cân nhắc file cấu hình được bảo vệ hoặc cơ chế secret chuyên dụng. Cả tham số và environment đều có khả năng bị ghi vào log, lịch sử lệnh hoặc công cụ quan sát tiến trình tùy nền tảng; không giả định chúng là nơi cất giữ bí mật an toàn.

## 13. Các lỗi thường gặp

### 13.1. “Đã gán rồi mà shell con không thấy”

~~~sh
LAB_VAR='hello'
sh -c 'printf "<%s>\n" "${LAB_VAR-unset}"'
~~~

Kiểm tra xem biến có được export chưa. Nếu caller là shell kiểu POSIX, `export LAB_VAR` trước khi khởi chạy con sẽ đưa giá trị vào environment của nó.

### 13.2. “Đã export ở script nhưng quay lại terminal vẫn không có”

`sh ./set-env.sh` chạy trong tiến trình khác; export chỉ tác động đến shell chạy script và các con của nó. Nếu muốn sửa shell hiện tại, cần nạp file bằng `. ./set-env.sh`, với điều kiện file đáng tin và bạn chấp nhận tác động đến trạng thái phiên.

### 13.3. “Export một lần rồi gán lại có cần export nữa?”

Không, trong cùng shell, dấu export được gắn với **tên biến** và tiếp tục có hiệu lực khi gán lại. Tuy nhiên nếu bạn `unset` biến rồi tạo lại, phải kiểm tra/đặt lại thuộc tính exported theo trạng thái mới.

### 13.4. “`export -n` hoạt động trong Bash nhưng lỗi trên `/bin/sh`”

`export -n` là tiện ích của Bash, không được POSIX yêu cầu. Đối với script portable, ưu tiên thao tác tường minh với việc gán/export/unset; không dựa vào tùy chọn riêng của shell khác.

### 13.5. “Lệnh `export VAR=$(...)` trông thành công dù công cụ lấy dữ liệu đã lỗi”

Tách phép gán với command substitution và `export`, kiểm tra mã thoát của bước lấy giá trị, rồi mới đánh dấu biến.

### 13.6. “Giá trị có dấu cách hoặc wildcard bị chia thành nhiều đối số”

Export không tự chia giá trị. Lỗi xảy ra khi dùng `$VAR` không được quote trong ngữ cảnh có word splitting và pathname expansion. Khi truyền đường dẫn hoặc chuỗi làm đối số, dùng `"$VAR"`.

### 13.7. “Đổi PATH xong lệnh vẫn không chạy”

Kiểm tra `command -v tool`, thư mục trong PATH có chứa file thực thi phù hợp không, quyền và tên chương trình có đúng không, shell/script chạy ở environment nào, và bạn đã export `PATH` nếu cần cho process con hay chưa. Không tự thêm `.` vào đầu PATH để chữa lỗi.

### 13.8. “Export biến rồi tự động có ở cron, CI, service hoặc terminal khác”

Mỗi môi trường chạy có quy tắc cung cấp environment khi tạo process. Một lệnh export trong terminal cá nhân không phải cấu hình chung cho mọi job. Hãy cấu hình tại đúng nơi khởi chạy và kiểm tra trong process đích bằng cách chỉ in **tên không nhạy cảm** cần xác minh.

### 13.9. “Biến environment là cách bảo vệ secret”

Không. Environment có thể xuất hiện trong dump, nhật ký chẩn đoán, công cụ quan sát tiến trình, báo lỗi hoặc file core tùy hệ điều hành và quyền. Không in cả environment vào log, không commit file chứa secret, và dùng dịch vụ quản lý secret khi cần.

## 14. Câu hỏi tự kiểm tra

1. `NAME=value` và `export NAME=value` khác nhau thế nào trong POSIX shell?
2. Tại sao một shell con không tự đọc được mọi biến của shell cha?
3. `export NAME` có tạo kênh đồng bộ để chương trình đang chạy thấy mọi thay đổi tiếp theo không?
4. Nếu bạn `export NAME=one` rồi gán `NAME=two`, shell con được tạo sau đó nhận gì?
5. Vì sao `NAME=temporary sh -c '...'` thường không sửa giá trị `NAME` trong shell cha?
6. POSIX shell có yêu cầu hỗ trợ `export -n` và `source` không?
7. Hai cách `sh ./config.sh` và `. ./config.sh` khác nhau về process và biến nào được giữ lại?
8. Nếu đặt `export TOKEN=...`, có nên in `export -p` vào log công khai để kiểm tra không?
9. Vì sao `export PATH=".:$PATH"` có thể nguy hiểm?
10. Khi `export NAME="$(command)"`, cần chú ý điều gì về mã thoát?
11. Biến “chưa đặt” và biến “đã đặt với giá trị rỗng” có luôn giống nhau khi kiểm tra cấu hình không?
12. PowerShell dùng cú pháp nào tương đương mục tiêu “cung cấp MODE cho process con”?

### 14.1. Đáp án và giải thích

1. Phép gán tạo/cập nhật biến shell; `export` còn đánh dấu tên biến để truyền giá trị cho tiến trình con.
2. Tiến trình con nhận environment do cha truyền, không tự kế thừa mọi trạng thái biến thường và scope nội bộ của shell cha.
3. Không; environment thường được hình thành lúc tạo tiến trình, không tự đồng bộ hai chiều.
4. `two`, vì dấu exported vẫn còn khi tên biến được gán giá trị mới.
5. Assignment prefix được áp dụng cho lệnh con trong tình huống này, còn phép gán thường ở shell cha không bị thay đổi vĩnh viễn.
6. Không. Dấu `.` là cơ chế nạp file chuẩn POSIX, còn `source` và `export -n` là các mở rộng của một số shell.
7. `sh` mở process riêng; `.` chạy nội dung file trong shell hiện tại và có thể để lại gán/export/đổi thư mục.
8. Không; danh sách exported có thể chứa dữ liệu nhạy cảm. Chỉ kiểm tra từng tên giả lập/cần thiết.
9. Vì shell có thể ưu tiên chương trình nằm trong CWD, tạo nguy cơ gọi nhầm executable ở thư mục không đáng tin.
10. Nên kiểm tra riêng trạng thái của bước tạo giá trị, tránh cho trạng thái thành công của `export` che lỗi.
11. Không. Các dạng expansion `${NAME-word}` và `${NAME:-word}` thể hiện sự phân biệt này.
12. Đặt `$env:MODE = 'value'` trong PowerShell process hoặc cấu hình environment riêng của tiến trình được khởi chạy.

## 15. Bảng ghi nhớ trước khi dùng export trong công việc

| Muốn làm gì? | Cách tiếp cận |
|---|---|
| Đặt biến dùng trong shell hiện tại | `NAME=value`. |
| Đưa một biến đã có vào environment của lệnh con | `export NAME`. |
| Vừa gán vừa xuất | `export NAME=value`. |
| Chỉ đưa giá trị vào một lệnh ngoài | `NAME=value command` hoặc `env NAME=value command`. |
| Tránh lệnh con nhận một biến | Đừng export biến đó; nếu đã xuất và muốn xóa tên/giá trị, xem xét `unset NAME`. |
| Giữ thay đổi của file cấu hình trong phiên hiện tại | `. ./trusted-config.sh` khi đã xem và tin tưởng file. |
| Giữ thử nghiệm khỏi tác động đến shell cha | Bao trong subshell `( ... )` hoặc chạy một process mới. |
| Cần portable POSIX sh | Dùng `export`, `.`, `sh`; tránh `source`, `local`, `export -n` nếu shell đích chưa được xác nhận. |
| Thấy lỗi “không có biến trong job” | Kiểm tra environment tại **nơi khởi chạy job**, không chỉ tại terminal cá nhân. |
| Truyền dữ liệu nhạy cảm | Dùng cơ chế quản lý secret phù hợp, hạn chế log và quyền truy cập. |

**Ghi nhớ cuối bài:** Trong shell kiểu POSIX, `export` đánh dấu tên biến để shell đưa **giá trị hiện tại** của biến đó vào environment khi khởi chạy lệnh về sau. Muốn dự đoán đúng kết quả, phải biết code đang chạy trong cùng shell, subshell hay tiến trình riêng; biết biến đã được đánh dấu exported chưa; và biết thời điểm tiến trình con được tạo. Đây là nền tảng để truyền cấu hình cho script, kiểm soát PATH và tự động hóa công việc dễ kiểm tra.
