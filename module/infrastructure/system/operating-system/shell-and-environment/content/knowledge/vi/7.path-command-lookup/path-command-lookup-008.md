# Bổ sung thư mục mà không làm mất giá trị hiện có

`PATH` là biến môi trường mà shell và nhiều chương trình sử dụng để tìm file thực thi khi người dùng gõ một **tên lệnh không chứa đường dẫn rõ ràng**. Khi cài thêm công cụ dòng lệnh, tự tạo script trong `~/bin` hoặc chuyển phiên bản công cụ, bạn thường cần thêm thư mục mới vào `PATH`. Nếu gán sai, các thư mục hệ thống sẵn có có thể biến mất khỏi danh sách tìm lệnh; kết quả là những lệnh vốn chạy bình thường bỗng báo *command not found* hoặc tìm thấy một chương trình khác.

Bài này thuộc chương **PATH và tìm lệnh** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là bổ sung thư mục vào `PATH` **mà vẫn giữ giá trị đang có**, hiểu sự khác nhau giữa đặt trước và đặt sau, kiểm tra thứ tự tìm lệnh, tránh phần tử rỗng/trùng lặp và biết cách cấu hình bền vững trong **Bash, POSIX shell, PowerShell và Windows**.

## 1. PATH chứa gì và vì sao thứ tự quan trọng?

Trên Linux và macOS, `PATH` thường là danh sách thư mục được phân cách bằng dấu hai chấm (`:`):

~~~text
/usr/local/bin:/usr/bin:/bin
~~~

Trên Windows, các thành phần thông thường được phân cách bằng dấu chấm phẩy (`;`):

~~~text
C:\Program Files\PowerShell\7;C:\Windows\System32;C:\Windows
~~~

Mỗi thành phần là một **thư mục**, không phải đường dẫn tới từng executable. Khi cần gọi `python3`, một shell Unix-like thường xét các thư mục trong `PATH` theo thứ tự, tìm file mang tên `python3` có thể thực thi và chọn kết quả phù hợp. Trên Windows, quá trình tìm chương trình còn phụ thuộc loại shell, phần mở rộng và quy tắc như `PATHEXT`.

Ví dụ:

~~~text
PATH=/home/learner/bin:/usr/local/bin:/usr/bin:/bin

Lệnh nhập: helper
             |
             +--> /home/learner/bin/helper  (kiểm tra trước)
             +--> /usr/local/bin/helper
             +--> /usr/bin/helper
             +--> /bin/helper
~~~

Điều này dẫn đến hai quyết định khác nhau:

- **Thêm vào đầu** (*prepend*): công cụ trong thư mục mới có cơ hội được chọn trước công cụ trùng tên ở các thư mục sau.
- **Thêm vào cuối** (*append*): giữ mức ưu tiên của các thư mục hiện có; công cụ mới chủ yếu được dùng khi chưa tìm thấy tên lệnh ở những thư mục trước.

`PATH` không điều khiển mọi cách shell xử lý tên lệnh. **Alias, function, builtin, từ khóa và cơ chế ghi nhớ vị trí lệnh** cũng có thể tham gia trước hoặc bên cạnh việc tìm file theo `PATH`. Vì vậy phải kiểm tra **lệnh thực sự được chọn**, không chỉ xem giá trị biến.

## 2. Lỗi nền tảng: ghi đè thay vì bổ sung

Lệnh sau **thay thế** toàn bộ giá trị cũ trong Bash:

~~~bash
PATH="$HOME/bin"
export PATH
~~~

Nếu `HOME/bin` chỉ chứa một số script riêng, các chương trình ở `/usr/bin` hoặc `/bin` có thể không còn được tìm thấy bằng tên. Shell builtin như `cd` vẫn có thể chạy vì không cần tìm executable ngoài, khiến lỗi trở nên khó nhận biết.

Cách bổ sung thường dùng:

~~~bash
# Thêm vào đầu: ưu tiên công cụ trong thư mục mới.
export PATH="$HOME/bin:$PATH"

# Hoặc thêm vào cuối: giữ ưu tiên của thư mục cũ.
export PATH="$PATH:$HOME/bin"
~~~

Tuy nhiên, hai dạng ngắn này giả định `PATH` ban đầu **không rỗng**, `HOME` có giá trị hợp lệ và thư mục mới phù hợp. Nếu `PATH` rỗng, phép nối dấu `:` ở đầu/cuối có thể tạo **phần tử rỗng**. Trên một số shell/tiện ích Unix-like, phần tử rỗng trong `PATH` có thể được hiểu là **thư mục hiện tại**, không phù hợp cho nhiều môi trường bảo mật.

Dạng có điều kiện an toàn hơn với `PATH` rỗng hoặc chưa được đặt:

~~~bash
new_dir="$HOME/bin"

# Thêm vào đầu; chỉ thêm dấu : nếu PATH trước đó không rỗng.
PATH="$new_dir${PATH:+:$PATH}"
export PATH
~~~

Trong POSIX shell, mở rộng `${PATH:+:$PATH}` tạo chuỗi `:$PATH` khi `PATH` đã có giá trị **khác rỗng**, ngược lại tạo chuỗi rỗng. Lệnh vẫn cần kiểm tra `new_dir` và thư mục tương ứng trước khi dùng trong thực tế.

Muốn thêm vào cuối:

~~~bash
new_dir="$HOME/bin"

# Giữ PATH trước đó và chỉ thêm dấu : nếu PATH không rỗng.
PATH="${PATH:+$PATH:}$new_dir"
export PATH
~~~

**Điểm cốt lõi:** mỗi lần gán `PATH` mới phải có cách **giữ lại nội dung cũ**, trừ khi bạn chủ động xây môi trường hoàn toàn mới với danh sách thư mục đã được duyệt.

## 3. Quy trình bổ sung PATH trong một phiên shell

Một quy trình có thể kiểm tra và khôi phục:

1. **Xác định shell, hệ điều hành và môi trường thực thi**: Bash, zsh, POSIX `sh`, PowerShell; local, WSL, SSH, container hay CI.
2. **Xem giá trị hiện tại** và lưu bản trong ngữ cảnh thực hành nếu cần khôi phục.
3. **Kiểm tra thư mục dự kiến thêm**: có tồn tại, đúng quyền, đúng OS, có ký tự phân cách PATH không, có chứa executable mong muốn không.
4. **Chọn thứ tự ưu tiên**: prepend nếu cố ý ưu tiên bản công cụ mới; append nếu muốn giữ công cụ hiện có được chọn trước.
5. **Ghép danh sách đúng dấu phân cách** và tránh thêm mục trùng, đặc biệt khi file cấu hình được nạp nhiều lần.
6. **Kiểm tra lại quá trình tìm lệnh** bằng `command -v`, `type`, `Get-Command` hoặc công cụ tương ứng.
7. **Chỉ sau khi đã thử thành công**, đưa thay đổi vào startup file hoặc cấu hình môi trường có phạm vi phù hợp.

Trước khi sửa cấu hình vĩnh viễn, nên thử trong một **shell riêng** hoặc ghi nhận giá trị cũ để có thể khôi phục nếu việc tìm lệnh bị ảnh hưởng.

## 4. Bash: kiểm tra giá trị cũ và đường dẫn mới

Quan sát mà chưa thay đổi:

~~~bash
printf 'Current PATH: %s\n' "$PATH"
printf 'Shell: %s\n' "$0"
pwd -P
~~~

Các thành phần trong `PATH` có thể chứa dấu cách; không được tự tách bằng khoảng trắng. Khi cần hiển thị từng thành phần để kiểm tra, trên Bash có thể sử dụng:

~~~bash
# Chỉ để xem, không sửa PATH.
printf '%s\n' "$PATH" | tr ':' '\n'
~~~

Cách này phù hợp khi các thành phần không chứa newline; nếu tên thư mục chứa newline, đầu ra trở nên khó đọc. `tr` là một executable ngoài và chỉ chạy được nếu được tìm thấy hoặc gọi bằng đường dẫn phù hợp.

Xác minh thư mục thực tế trước khi thêm:

~~~bash
new_dir="$HOME/.local/bin"

if [[ ! -d "$new_dir" ]]; then
    printf 'Directory does not exist: %s\n' "$new_dir" >&2
else
    printf 'Ready to add: %s\n' "$new_dir"
fi
~~~

`[[ ... ]]` là cú pháp Bash. Với POSIX `sh`, dùng `[ -d "$new_dir" ]`. Nếu thư mục chưa được tạo, phải quyết định tạo nó hay chọn đường dẫn khác; **không tự tạo hoặc thêm đường dẫn sai mà không kiểm tra**.

Khi thao tác với đường dẫn chứa dấu cách, dùng double quote:

~~~bash
new_dir="$HOME/My Tools/bin"

# Chuỗi new_dir vẫn được giữ nguyên một thành phần PATH.
PATH="$new_dir${PATH:+:$PATH}"
export PATH
~~~

Dấu `:` mới là dấu phân cách các thư mục PATH trên Unix-like. Dấu cách **có thể** là một phần hợp lệ của tên thư mục khi giá trị được quote đúng cách. Ngược lại, nếu tên thư mục chứa dấu hai chấm, PATH dạng chuỗi không có cơ chế escape thống nhất để biểu diễn một thành phần như vậy trên hệ Unix-like; cần đổi vị trí thư mục hoặc phương án gọi lệnh.

## 5. Bash/POSIX shell: hàm thêm đầu PATH tránh trùng

Nếu chạy một lệnh export nhiều lần, ví dụ mỗi khi nạp `~/.bashrc`, giá trị `PATH` có thể tích lũy cùng thư mục nhiều lần. Một hàm nhỏ giúp kiểm tra sự tồn tại trước khi thêm.

~~~bash
# Dùng cú pháp POSIX sh; gọi với đúng một thư mục.
path_prepend_once() {
    new_dir=$1

    # Không đưa thành phần rỗng hoặc ký tự phân cách vào PATH.
    if [ -z "$new_dir" ]; then
        printf 'Cannot add an empty PATH entry\n' >&2
        return 2
    fi

    case $new_dir in
        *:*)
            printf 'Directory contains PATH separator (:): %s\n' "$new_dir" >&2
            return 2
            ;;
    esac

    if [ ! -d "$new_dir" ]; then
        printf 'Directory does not exist: %s\n' "$new_dir" >&2
        return 1
    fi

    # Dấu : ở hai đầu giúp so sánh nguyên thành phần.
    # Quote biến để các ký tự glob trong tên không biến thành pattern.
    case ":${PATH-}:" in
        *:"$new_dir":*)
            return 0
            ;;
    esac

    # Chỉ thêm : khi PATH cũ có giá trị.
    PATH="$new_dir${PATH:+:$PATH}"
    export PATH
}

path_prepend_once "$HOME/.local/bin"
~~~

Cú pháp `case ":${PATH-}:" in *:"$new_dir":*)` nhận diện **nguyên thành phần** và tránh lỗi so sánh tiền tố đơn giản: `/opt/tool` không bị nhầm với `/opt/tool-old`. Việc đặt `"$new_dir"` trong pattern còn giúp tránh ký tự `*`/`?` trong đường dẫn bị diễn giải thành wildcard khi đối chiếu.

Hàm này tránh **trùng đúng cùng chuỗi đường dẫn**. Nó không tự khử mọi trường hợp đường dẫn tương đương như `/opt/tool` và `/opt/tool/`, `~/bin` sau mở rộng, symlink hoặc khác biệt hoa/thường theo filesystem. Muốn chuẩn hóa, cần xác định rõ chính sách và tính di động trước khi dùng `realpath` hay API khác.

**Đặc điểm quan trọng:** nếu thư mục đã có ở cuối PATH, hàm **giữ nguyên vị trí cũ** và không di chuyển nó lên đầu. Vì vậy tên `path_prepend_once` ở đây mang nghĩa “chỉ thêm vào đầu khi chưa có”. Nếu nhiệm vụ là *bắt buộc ưu tiên thư mục này*, cần quy trình loại bản ghi cũ và đặt lại ở đầu, có kiểm soát mọi thành phần.

### 5.1. Bổ sung vào cuối không làm thay đổi ưu tiên cũ

Một hàm tương tự:

~~~bash
path_append_once() {
    new_dir=$1

    [ -n "$new_dir" ] || return 2
    [ -d "$new_dir" ] || return 1

    case $new_dir in *:*) return 2 ;; esac

    case ":${PATH-}:" in
        *:"$new_dir":*) return 0 ;;
    esac

    PATH="${PATH:+$PATH:}$new_dir"
    export PATH
}

path_append_once "$HOME/.local/bin"
~~~

Việc đặt thư mục sau những mục đã có đặc biệt hữu ích khi muốn thêm công cụ cá nhân nhưng **giữ nguyên** thứ tự ưu tiên của hệ thống. Nếu nhiều bản executable có cùng tên, bản cũ thường vẫn được chọn trước.

## 6. Không đặt dấu phân cách đầu/cuối một cách vô ý

Với PATH Unix-like, cách ghép dưới đây có thể tạo thành phần rỗng:

~~~bash
# Giả sử PATH đang rỗng:
PATH=''
PATH="$PATH:/opt/tools/bin"
printf '<%s>\n' "$PATH"
# </opt/tools/bin> với một dấu : ở đầu
~~~

Khi có dấu `:` ở đầu, giữa hai dấu `::` hoặc cuối chuỗi, một số cơ chế tìm lệnh xem thành phần rỗng như **working directory**. Điều này khiến người dùng vô tình chạy executable trong thư mục hiện tại khi gõ tên lệnh.

Để tránh việc đó, chỉ thêm dấu phân cách khi có thành phần cũ:

~~~bash
# Khi PATH rỗng, kết quả chỉ là /opt/tools/bin.
PATH="${PATH:+$PATH:}/opt/tools/bin"
export PATH
~~~

Nếu `PATH` ban đầu **đã có** thành phần rỗng, việc thêm một thư mục mới **không tự sửa** những thành phần đó. Hãy nhận diện và xử lý dữ liệu cũ theo chính sách của môi trường thay vì lặng lẽ biến đổi hệ thống ngoài phạm vi yêu cầu.

Một điểm tương tự: trên Windows, dấu phân cách PATH thường là `;` và các thành phần rỗng/quote có quy tắc riêng của runtime. Đừng tự dùng dấu `:` để nối PATH Windows; nó là một phần của đường dẫn ổ đĩa như `C:\Tools`.

## 7. Đặt trước hay đặt sau: quyết định theo mục đích

| Mục đích | Vị trí hợp lý | Lý do |
| --- | --- | --- |
| Chạy phiên bản công cụ mới trong `~/tools/bin` để thử nghiệm | Thêm đầu trong **shell thử nghiệm** | Chủ động ưu tiên bản mới |
| Có script tự viết tên riêng và không cần ghi đè chương trình hệ thống | Thêm cuối | Giữ ưu tiên các thư mục cũ |
| Yêu cầu build dùng compiler/toolchain cố định | Dùng PATH có kiểm soát hoặc đường dẫn executable đầy đủ | Giảm phụ thuộc máy và thứ tự cấu hình |
| Quản lý nhiều phiên bản runtime bằng tool chuyên dụng | Theo hướng dẫn của version manager | Tránh sửa PATH nhiều nơi gây xung đột |
| Chạy script có đặc quyền | Dùng PATH chặt chẽ/đường dẫn tuyệt đối sau kiểm tra | Giảm nguy cơ thực thi nhầm executable |
| Thêm công cụ tạm cho một lần gọi | Chỉ đặt PATH cho child | Không ảnh hưởng shell tương tác |

Ví dụ muốn **chỉ một lần gọi** dùng thư mục mới trong Bash:

~~~bash
tool_dir="$HOME/.local/bin"

# Chương trình bash con có PATH được bổ sung; shell cha giữ nguyên.
PATH="$tool_dir${PATH:+:$PATH}" \
    bash -c 'printf "Child PATH: %s\n" "$PATH"'
~~~

Phép gán `PATH=... command` trước một chương trình ngoài đặt môi trường cho lần gọi đó. Trong Bash/POSIX shell, hành vi đối với function và special builtin có những khác biệt về scope; ví dụ này dùng `bash -c` để ranh giới process rõ ràng.

Một cách khác với công cụ `env`:

~~~bash
env PATH="$HOME/.local/bin:$PATH" \
    bash -c 'command -v mytool || true'
~~~

Ví dụ đơn giản giả định PATH cũ không rỗng. Khi viết script tổng quát, dùng cách ghép có điều kiện ở trên. `|| true` trong ví dụ chỉ phục vụ kiểm tra và có thể che mã thoát “không tìm thấy”; không áp dụng máy móc khi kiểm chứng build/deploy.

## 8. Xác minh lệnh thực sự được tìm thấy

Việc in PATH chưa trả lời đầy đủ “gõ tên này sẽ chạy chương trình nào?”.

Với Bash:

~~~bash
printf 'PATH=%s\n' "$PATH"

# Kiểm tra đường dẫn được tìm thấy qua tên lệnh.
command -v git

# Xem cách Bash phân loại: alias, function, builtin hoặc file.
type git

# Liệt kê nhiều kết quả phù hợp nếu Bash hỗ trợ.
type -a git
~~~

`command -v` và `type` là lựa chọn hữu ích vì `which` thường là chương trình ngoài, có thể không phản ánh hoàn toàn cơ chế alias/function của shell đang dùng. Trong các shell khác, `type -a` và cú pháp kiểm tra có thể khác; xác định shell đang chạy trước khi dùng.

Ví dụ kiểm tra bản công cụ:

~~~bash
command -v python3
python3 --version
~~~

Nếu `python3` không tìm thấy, mã thoát của `command -v python3` thường khác 0. Trong script có `set -e`, dùng điều kiện rõ ràng:

~~~bash
if command -v python3 >/dev/null 2>&1; then
    python3 --version
else
    printf 'python3 is not available on PATH\n' >&2
    exit 1
fi
~~~

Một số shell ghi nhớ vị trí executable sau lần tìm trước để tăng tốc. Trong Bash, khi nghi kết quả lookup bị giữ cũ, có thể dùng:

~~~bash
hash -r
command -v mytool
~~~

`hash -r` xóa bảng ghi nhớ của Bash; nó **không sửa** PATH và không bảo đảm sẽ có executable nếu thư mục hoặc quyền sai. Bash thường đã xử lý trạng thái cache khi `PATH` được gán mới, nhưng dùng lệnh kiểm tra giúp chẩn đoán khi cần.

### 8.1. Alias và function có thể được chọn trước PATH

~~~bash
# Bash: tạo function trùng tên một công cụ.
demo() {
    printf 'Shell function was called\n'
}

type demo
command -v demo
~~~

Dù có executable `demo` trong PATH, shell có thể gọi function cùng tên tùy ngữ cảnh. Muốn kiểm tra executable bên ngoài chính xác, dùng đường dẫn đầy đủ sau khi xác minh.

Nếu chạy `./mytool` hoặc `/opt/tools/bin/mytool`, tên đã chứa đường dẫn, nên shell không dùng PATH như trong lookup theo tên trần. Điều này cũng có nghĩa thư mục hiện tại **không tự được tìm theo PATH** trừ khi PATH chứa thành phần cho phép hoặc bạn gọi `./mytool` trực tiếp.

## 9. PowerShell: giữ giá trị có sẵn khi thêm thư mục

Trong PowerShell, giá trị môi trường của process được truy cập bằng `$env:PATH`. Trên Windows, đường dẫn PATH thường phân cách bằng `;`; trên PowerShell chạy Linux/macOS thường là `:`. Dùng `[System.IO.Path]::PathSeparator` để lấy ký tự của nền tảng:

~~~powershell
$separator = [System.IO.Path]::PathSeparator
$separator
$env:PATH
~~~

Một ví dụ đơn giản thêm đầu PATH cho process PowerShell hiện tại:

~~~powershell
$newDir = Join-Path $HOME 'bin'
$separator = [System.IO.Path]::PathSeparator

if (-not (Test-Path -LiteralPath $newDir -PathType Container)) {
    throw "Directory does not exist: $newDir"
}

if ([string]::IsNullOrEmpty($env:PATH)) {
    $env:PATH = $newDir
}
else {
    $env:PATH = '{0}{1}{2}' -f $newDir, $separator, $env:PATH
}
~~~

Cách nối bằng `-f` làm rõ ba phần **thư mục mới + dấu phân cách + giá trị cũ**, tránh các tình huống cú pháp nội suy chuỗi phức tạp. Vì đây là gán `$env:PATH`, thay đổi chỉ áp dụng trong **process PowerShell hiện tại** và các chương trình con được nó khởi chạy về sau.

Ví dụ thêm cuối:

~~~powershell
$separator = [System.IO.Path]::PathSeparator

if ([string]::IsNullOrEmpty($env:PATH)) {
    $env:PATH = $newDir
}
else {
    $env:PATH = '{0}{1}{2}' -f $env:PATH, $separator, $newDir
}
~~~

Đoạn thứ hai giả định `$newDir` đã được kiểm tra là thư mục hợp lệ và không chứa ký tự phân cách PATH.

### 9.1. Tránh trùng PATH trong PowerShell

Một hàm gọn hơn cho việc thêm đầu **nếu chưa có**:

~~~powershell
function Add-DirectoryToPathFront {
    param(
        [Parameter(Mandatory)]
        [string] $Directory
    )

    $separator = [System.IO.Path]::PathSeparator

    if ([string]::IsNullOrWhiteSpace($Directory)) {
        throw 'PATH directory cannot be empty'
    }

    if ($Directory.Contains([string]$separator)) {
        throw "Directory contains PATH separator: $Directory"
    }

    if (-not (Test-Path -LiteralPath $Directory -PathType Container)) {
        throw "Directory does not exist: $Directory"
    }

    # Windows thường so sánh đường dẫn không phân biệt hoa/thường.
    # Trên Unix-like, dùng so sánh chuỗi phân biệt hoa/thường.
    $onWindows = [System.IO.Path]::DirectorySeparatorChar -eq '\'
    $comparison = if ($onWindows) {
        [System.StringComparison]::OrdinalIgnoreCase
    }
    else {
        [System.StringComparison]::Ordinal
    }

    $entries = @($env:PATH -split [regex]::Escape([string]$separator))
    foreach ($entry in $entries) {
        if ([string]::Equals($entry, $Directory, $comparison)) {
            return
        }
    }

    if ([string]::IsNullOrEmpty($env:PATH)) {
        $env:PATH = $Directory
    }
    else {
        $env:PATH = '{0}{1}{2}' -f $Directory, $separator, $env:PATH
    }
}

Add-DirectoryToPathFront (Join-Path $HOME 'bin')
~~~

Hàm tránh **trùng đúng cùng chuỗi** theo cách so sánh tên phù hợp với nhiều trường hợp Windows/Unix-like, không tự chuẩn hóa alias, symbolic link, dấu phân cách cuối hay các đường dẫn tương đương khác. Nếu đường dẫn chưa tồn tại, hàm báo lỗi thay vì tự chèn một giá trị không thể kiểm chứng.

Trên Windows, cú pháp đường dẫn ổ đĩa và dấu chấm phẩy khiến cần kiểm tra đúng từng thành phần. Không dùng phép thay thế chuỗi toàn cục để xóa một đoạn tùy ý khỏi `PATH`: đường dẫn khác có thể chứa cùng phần chữ.

### 9.2. Xem chương trình PowerShell chọn

~~~powershell
$env:PATH

# Kiểm tra command trùng tên được resolve thế nào.
Get-Command git
Get-Command git -All

# Xem đường dẫn thực của executable nếu tìm thấy theo kiểu Application.
Get-Command git -CommandType Application -All |
    Select-Object Name, Source, Definition
~~~

PowerShell cũng có alias, function, cmdlet và external application, nên `Get-Command -All` giúp giải thích trường hợp một tên lệnh được xử lý theo cách khác dự đoán. Trên Windows, `PATHEXT` và phần mở rộng của executable có thể ảnh hưởng việc tìm chương trình; trên Unix-like, quyền thực thi của file cũng quan trọng.

## 10. Windows: bổ sung tạm trong PowerShell khác sửa PATH lưu lâu dài

Các mức cấu hình cần tách biệt:

| Mức | Phạm vi tác dụng | Thay đổi process đang chạy? |
| --- | --- | --- |
| `$env:PATH = ...` | Process PowerShell hiện tại và child được tạo sau đó | Có, trong process hiện tại; không cập nhật process khác |
| User environment | Cấu hình của tài khoản Windows, cho process khởi tạo sau khi cấu hình được nhận | Thường không cập nhật trực tiếp các process cũ |
| Machine environment | Cấu hình toàn hệ thống, có thể yêu cầu quyền quản trị | Thường không cập nhật trực tiếp các process cũ |
| PATH của launcher/IDE/CI | Môi trường riêng của ứng dụng hoặc job | Phụ thuộc launcher và thời điểm spawn |
| PATH gán trong một script | Process script và các child của nó | Không tự sửa terminal cha nếu script chạy process riêng |

**Lỗi phổ biến:** lấy toàn bộ `$env:PATH` của process hiện tại (có thể đã bao gồm phần Machine + User và các thay đổi phiên) rồi ghi nó nguyên vẹn thành **User PATH**. Kết quả có thể nhân bản các thư mục của hệ thống hoặc giữ nhầm giá trị tạm thời.

Nếu cần chỉnh PATH lưu lâu dài trên Windows, có thể dùng giao diện **Environment Variables** của hệ điều hành để xem từng phần tử và giữ lại toàn bộ mục đang có. Với PowerShell, dùng API đọc đúng **User scope** trước khi cập nhật; ví dụ minh họa sau chỉ thực hiện khi bạn chủ đích thay đổi cấu hình user và đã kiểm tra đường dẫn:

~~~powershell
# Windows: ví dụ minh họa, KHÔNG chạy trên máy dùng chung
# nếu chưa xác minh phạm vi và yêu cầu thay đổi cấu hình.
$newDir = 'C:\Tools\bin'
$userPath = [Environment]::GetEnvironmentVariable('Path', 'User')

if (-not (Test-Path -LiteralPath $newDir -PathType Container)) {
    throw "Missing directory: $newDir"
}

$entries = @($userPath -split ';')
if ($entries -notcontains $newDir) {
    $updatedUserPath = if ([string]::IsNullOrEmpty($userPath)) {
        $newDir
    }
    else {
        '{0};{1}' -f $userPath, $newDir
    }

    # Chỉ sửa User PATH trên Windows khi đã có chủ đích.
    [Environment]::SetEnvironmentVariable(
        'Path', $updatedUserPath, 'User'
    )
}
~~~

Ví dụ này dùng phép so sánh PowerShell mặc định không phân biệt hoa/thường, phù hợp với nhiều đường dẫn Windows nhưng chưa chuẩn hóa mọi trường hợp đường dẫn tương đương. Khi cập nhật đồng thời từ nhiều công cụ, vẫn có thể xảy ra ghi đè do thao tác đọc–sửa–ghi không nguyên tử. Với cấu hình thật, cần xét quyền, sao lưu giá trị cũ, chính sách công ty và các biến mở rộng trong registry.

Thay đổi User PATH **không bảo đảm** cửa sổ PowerShell, terminal, IDE hay service đang mở sẽ nhận ngay. Thường cần mở phiên/process mới từ môi trường đã cập nhật hoặc khởi động lại launcher tương ứng.

Không nên dùng `setx PATH "%PATH%;..."` tùy tiện để sửa PATH: `setx` có những giới hạn, cơ chế lưu và mở rộng biến khác cách gán trong process, có thể làm mất biểu diễn biến tham chiếu hoặc cắt ngắn dữ liệu tùy trường hợp/phiên bản. Khi cần thao tác bền vững, ưu tiên công cụ quản lý PATH chuyên biệt, GUI hoặc API được kiểm soát.

## 11. Windows CMD: cú pháp khác Bash/PowerShell

Trong `cmd.exe`, cú pháp gán process PATH thường là:

~~~bat
set "PATH=C:\Tools\bin;%PATH%"
~~~

Hai dấu nháy ngoài là cú pháp an toàn thông dụng cho lệnh `set`, giúp hạn chế dấu cách ngoài ý muốn trong giá trị gán. Kết quả áp dụng cho **process CMD hiện tại** và child của nó; không tự thay đổi User/Machine PATH bền vững.

Xác minh:

~~~bat
echo %PATH%
where.exe git
~~~

`where.exe` tìm chương trình theo quy tắc Windows, nhưng không phản ánh alias/function của PowerShell. Khi chạy trong PowerShell, `where` còn có thể là alias cho `Where-Object`; dùng rõ `where.exe` nếu cần chương trình ngoài. Cú pháp `%PATH%` không dùng thay cho `$env:PATH` trong PowerShell, và cú pháp `$PATH` Bash không dùng trong CMD.

## 12. Thay đổi PATH trong startup file Bash: nơi nào là đúng?

Đối với cấu hình dài hạn trong Bash, nên biết cách shell khởi động:

- **Interactive Bash non-login** thường đọc `~/.bashrc`.
- **Interactive Bash login** đọc các file profile phù hợp, như `~/.bash_profile`, `~/.bash_login` hoặc `~/.profile` theo thứ tự Bash quy định, cùng file hệ thống.
- **Non-interactive Bash** không đơn giản đọc `~/.bashrc` như interactive Bash; quy tắc có thể liên quan `BASH_ENV`.
- **zsh, fish, POSIX sh** có cách đọc startup file và cú pháp khác Bash.

Ví dụ đoạn cấu hình Bash mang tính idempotent:

~~~bash
# Đặt trong startup file mà Bash thực sự đọc.
# Giả định $HOME/.local/bin là thư mục được quản lý đáng tin cậy.
if [[ -d "$HOME/.local/bin" ]]; then
    case ":${PATH-}:" in
        *:"$HOME/.local/bin":*) ;;
        *)
            PATH="$HOME/.local/bin${PATH:+:$PATH}"
            export PATH
            ;;
    esac
fi
~~~

Đoạn này **không tạo thư mục**. Nó thêm khi có thư mục hợp lệ và PATH chưa chứa chính chuỗi đường dẫn đó. Nếu cần thay đổi ưu tiên công cụ đã có ở vị trí khác, phải xác định rõ liệu muốn **chỉ thêm** hay **di chuyển** phần tử.

Để thấy thay đổi trong **shell hiện tại**, bạn có thể nạp lại một file cấu hình đã tin cậy khi hiểu tác dụng phụ của nó:

~~~bash
# Bash: chỉ source file mà bạn kiểm soát và hiểu nội dung.
source "$HOME/.bashrc"
~~~

`source` thực thi toàn bộ file trong shell hiện tại; không dùng trên file không tin cậy và không giả định một startup file chỉ thay đổi PATH. Khi muốn một shell mới nhận cấu hình, mở shell/tab mới theo đúng chế độ khởi động thường rõ ràng hơn.

### 12.1. Lỗi thường gặp trong CI, cron và systemd

Một script chạy tốt khi nhập tay nhưng job tự động báo `command not found` thường do **môi trường process tạo job khác terminal tương tác**. Ví dụ cron hoặc systemd có thể không đọc `~/.bashrc`. CI runner có thể cung cấp PATH riêng theo image, shell executor hoặc bước thiết lập môi trường.

Với job tự động, nên cấu hình PATH **rõ ràng tại môi trường tạo process** hoặc dùng đường dẫn executable đầy đủ khi cần tính tái lập. Đừng sửa startup file của người dùng rồi mặc định scheduler sẽ đọc nó.

## 13. PATH được kế thừa theo tiến trình, không tự đồng bộ giữa các tab

Trong Bash tab A:

~~~bash
export PATH="$HOME/.local/bin${PATH:+:$PATH}"
bash -c 'printf "Child PATH=%s\n" "$PATH"'
~~~

Shell con chạy bằng `bash -c` nhận PATH đã được export. Nhưng nếu dùng menu terminal mở tab B, shell B thường được tạo bởi **ứng dụng terminal**, không phải process con trực tiếp của Bash A. Vì thế thay đổi PATH trong A **không tự chuyển** sang B đang chạy hoặc B mới mở từ launcher có môi trường khác.

Trong PowerShell cũng vậy:

~~~powershell
$env:PATH = 'C:\Tools\bin;{0}' -f $env:PATH

# Chương trình con do PowerShell này khởi chạy có thể nhận PATH mới.
# Tab PowerShell khác không tự đồng bộ PATH với process hiện tại.
~~~

Ví dụ PowerShell giả định Windows và PATH cũ không rỗng; hãy dùng cách nối có điều kiện ở phần trên nếu viết script tổng quát. Mục đích là hiểu quan hệ **cha → con** khi truyền môi trường.

Muốn kiểm tra PATH của chương trình con:

~~~bash
# Bash
env | grep '^PATH='
~~~

Cách này chỉ hiển thị PATH của process con `env`/`grep` và giả định giá trị không có newline lạ. Với yêu cầu kiểm thử chặt chẽ hoặc dữ liệu nhạy cảm, dùng chương trình nhận biến rồi chỉ in thông tin cần thiết.

## 14. Tránh rủi ro bảo mật khi ưu tiên PATH

Thêm đầu PATH thay đổi **thứ tự thực thi chương trình trùng tên**. Nếu thư mục mới cho phép người khác ghi, một executable có tên giống công cụ hệ thống có thể được chọn thay. Điều này quan trọng với script tự động, nhiệm vụ chạy đặc quyền và môi trường build.

Trước khi thêm:

~~~bash
new_dir="$HOME/.local/bin"

# Xem thư mục và quyền trên Unix-like (công cụ tùy hệ thống).
ls -ld -- "$new_dir"

# Kiểm tra executable cụ thể nếu đã biết tên.
ls -l -- "$new_dir/mytool"
~~~

Trên Linux và macOS, ý nghĩa quyền, ACL và ownership có thể khác nhau; `ls` chỉ là bước xem thông tin, không thay thế phân tích quyền thực tế. Với Windows, có thể kiểm tra ACL bằng `Get-Acl` và xem ứng dụng có thể thực thi file từ thư mục đó hay không.

Các nguyên tắc cơ bản:

1. **Không thêm thư mục không tin cậy vào đầu PATH**, đặc biệt khi lệnh được chạy với quyền cao.
2. **Không đưa phần tử rỗng hoặc ký hiệu thư mục hiện tại vào PATH** nếu workflow không thực sự cần.
3. **Không thay toàn bộ PATH hệ thống** chỉ để thêm một công cụ.
4. **Không thêm lặp vô hạn cùng thư mục** qua startup script được nạp nhiều lần.
5. **Xác định executable thực tế** trước khi chạy tác vụ quan trọng.
6. Với automation cần độ tin cậy cao, cân nhắc **đường dẫn tuyệt đối** tới công cụ hoặc môi trường build đã khóa phiên bản.
7. Không sửa PATH ở mức Machine/User trên hệ thống dùng chung khi chưa hiểu ảnh hưởng đến ứng dụng khác.

Một số runtime/công cụ có cơ chế tìm lệnh riêng, hoặc dùng thư mục hiện tại/đường dẫn mặc định theo quy tắc của OS. PATH là yếu tố quan trọng, nhưng **không phải yếu tố duy nhất** quyết định executable được gọi.

## 15. Xử lý khi sửa PATH làm mất lệnh

Nếu vừa gán đè PATH và lệnh như `ls`, `grep` hay `python3` không còn tìm thấy, hãy kiểm tra biến trong chính shell gặp lỗi.

Trên Bash:

~~~bash
printf 'PATH=%s\n' "$PATH"
type printf
command -v bash
command -v ls
~~~

`printf` và `type` thường là builtin của Bash, nên vẫn hữu ích khi PATH hỏng. Nếu có bản PATH cũ đã lưu:

~~~bash
# Khôi phục từ bản sao đã chuẩn bị trong cùng shell:
PATH="$original_path"
export PATH
hash -r
~~~

Không dùng `original_path` nếu chưa được tạo trong shell hiện tại. Khi không có bản sao, một lựa chọn là **mở một shell/terminal mới từ cấu hình đã biết hợp lệ**, xem lại file startup gây lỗi, hoặc đặt PATH tối thiểu theo đúng OS/môi trường đã kiểm tra. Không đoán một chuỗi PATH “chuẩn” rồi dùng cho mọi máy: hệ điều hành, shell, Homebrew, Nix, Conda, WSL, Java, Node và tổ chức có thể dùng đường dẫn khác nhau.

Với PowerShell:

~~~powershell
$env:PATH

# Nếu đã lưu bản trước đó:
$env:PATH = $oldPath
Get-Command git -ErrorAction SilentlyContinue
~~~

Đối với cấu hình User/Machine của Windows, khi cần khôi phục nên dùng **bản giá trị cũ đúng phạm vi** hoặc công cụ cấu hình hệ thống; tránh ghi đè cấu hình Machine bằng một chuỗi PATH tạm lấy từ process.

### 15.1. Bảng chẩn đoán nhanh

| Hiện tượng | Nguyên nhân hay gặp | Cách kiểm tra |
| --- | --- | --- |
| Vừa sửa PATH thì lệnh hệ thống biến mất | Gán đè toàn bộ PATH | In PATH, khôi phục giá trị cũ hoặc mở phiên mới |
| Thêm thư mục nhưng công cụ không được tìm thấy | Sai thư mục hoặc file không thực thi | Kiểm tra `-d`, tên executable, quyền và `command -v` |
| Lệnh tìm thấy bản không mong muốn | Thứ tự PATH, alias/function, tool manager | `type -a` hoặc `Get-Command -All` |
| PATH có nhiều bản của cùng một thư mục | Startup file thêm lặp | Kiểm tra cấu hình và dùng hàm “once” |
| PowerShell chạy còn CI không chạy | PATH của process/job khác | Quan sát môi trường CI và launcher |
| PATH thay ở tab A, tab B không đổi | Process độc lập | Kiểm tra cha/con, profile và thời điểm spawn |
| PATH Windows dài bất thường | Nối lặp hoặc lưu User PATH chứa Machine PATH | Kiểm tra từng scope trước khi sửa |
| Công cụ thất bại với `Permission denied` | File có thể tìm thấy nhưng không được phép thực thi | Kiểm tra quyền, mount policy và hệ điều hành |
| Mở shell mới lại mất cấu hình | Thay đổi chỉ trong process hiện tại | Cấu hình đúng startup/profile/scope |

## 16. Thực hành có kiểm soát

### Bài tập A — Prepend không làm mất giá trị cũ

Trong một Bash thử nghiệm, lưu giá trị ban đầu rồi thêm một thư mục đã tồn tại:

~~~bash
original_path=$PATH
new_dir="$HOME/.local/bin"

if [ -d "$new_dir" ]; then
    PATH="$new_dir${PATH:+:$PATH}"
    export PATH
fi

printf 'Before: %s\n' "$original_path"
printf 'After : %s\n' "$PATH"
~~~

Giải thích thành phần nào được thêm và vì sao các mục trước đó vẫn còn. Đoạn này không kiểm tra trùng; thực hiện một lần để quan sát rồi dùng hàm ở phần 5 khi cần lặp.

### Bài tập B — So sánh prepend và append

Giả sử `/opt/tool-v1/bin` và `/opt/tool-v2/bin` đều có file thực thi `tool`, và PATH ban đầu ưu tiên bản v1. Hãy dự đoán khi thêm v2 **đầu** và **cuối** PATH sẽ chạy bản nào. Dùng `command -v tool` và `type -a tool` trong môi trường mẫu để xác minh.

**Định hướng:** thêm đầu có thể thay phiên bản được chọn; thêm cuối giữ ưu tiên bản hiện có, trừ khi các cơ chế lookup khác can thiệp.

### Bài tập C — PATH rỗng

Giả sử shell thử nghiệm có PATH rỗng:

~~~bash
saved_path=$PATH
PATH=''

new_dir='/opt/learn/bin'
PATH="${PATH:+$PATH:}$new_dir"

printf 'Result: <%s>\n' "$PATH"

# Khôi phục bằng builtin của Bash.
PATH=$saved_path
export PATH
~~~

Giải thích vì sao kết quả không có dấu `:` thừa ở đầu. Không thực hiện bài này trong một shell đang xử lý công việc quan trọng hoặc thiếu cách khôi phục PATH.

### Bài tập D — Phát hiện mục trùng

Gọi `path_prepend_once` hai lần với cùng thư mục hợp lệ. So sánh PATH trước và sau lần thứ hai. Hàm có phát hiện `/opt/bin` và `/opt/bin/` là tương đương không? Nếu cần tránh dạng trùng này, cần thêm chính sách chuẩn hóa nào?

**Định hướng:** hàm so sánh đúng chuỗi thành phần; chuẩn hóa đường dẫn là yêu cầu riêng.

### Bài tập E — PowerShell trên hai nền tảng

Trong PowerShell trên Windows và trên Linux (nếu có), in:

~~~powershell
[System.IO.Path]::PathSeparator
$env:PATH
Get-Command python -All -ErrorAction SilentlyContinue
~~~

Giải thích vì sao không thể dùng một dấu phân cách cố định cho cả hai môi trường. Đối với Windows, phân biệt `Get-Command` và `where.exe`.

### Bài tập F — Kiểm tra PATH của CI

Một script chạy tốt trong terminal Bash nhưng thất bại khi chạy qua job CI. Hãy lập danh sách những thông tin cần kiểm tra: executable trong image/runner, PATH bên trong job, thứ tự các mục, chế độ login/non-login, shell, user, quyền và cấu hình job.

**Định hướng:** chỉnh PATH trong terminal tương tác không tự sửa process CI; phải cấu hình ở nơi runner/job lấy môi trường.

## 17. Ghi nhớ

- `PATH` là danh sách **thư mục** theo thứ tự; trên Unix-like thường ngăn cách bằng `:`, trên Windows thường dùng `;`.
- **Gán `PATH=new_dir` sẽ làm mất danh sách cũ**. Để bổ sung, phải nối cùng giá trị hiện có, chẳng hạn Bash `PATH="$new_dir${PATH:+:$PATH}"` hoặc PowerShell dùng `$env:PATH` và `PathSeparator`.
- **Prepend** có thể thay executable được ưu tiên; **append** thường giữ các kết quả cũ khi có trùng tên.
- **Kiểm tra thư mục, dấu phân cách, thành phần rỗng và trùng** trước khi thay đổi. Khi đặt vào startup file, hãy bảo đảm có thể chạy lại mà không nhân bản PATH vô hạn.
- `PATH` thuộc **môi trường của process**; sửa một tab, một shell hoặc một script con không tự sửa các process khác.
- Dùng `command -v`, `type -a`, `Get-Command -All` để xác minh **lệnh thực sự được tìm thấy**; đừng chỉ nhìn chuỗi PATH.
- Khi cần cấu hình lâu dài, chọn **đúng startup file hoặc User/Machine scope** và giữ nguyên các mục đã có; với CI/service, chỉnh tại cấu hình khởi chạy.
- Trong tự động hóa quan trọng, thứ tự PATH là quyết định có ảnh hưởng bảo mật. Dùng thư mục tin cậy và kiểm soát phiên bản executable.

Bổ sung PATH là thao tác nhỏ nhưng ảnh hưởng trực tiếp đến cách shell tìm và chạy chương trình. Kỹ năng quan trọng nhất là **giữ nguyên danh sách hiện có, thay đổi có chủ đích một mục, rồi xác minh kết quả ngay trong process sẽ sử dụng PATH ấy**.
