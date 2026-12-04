# Xác minh đường dẫn trước thao tác thay đổi dữ liệu

Đường dẫn là cách shell và các chương trình xác định đối tượng cần đọc, ghi, sao chép, di chuyển, đổi quyền hoặc xóa. Một ký tự sai, thư mục hiện tại khác dự kiến, wildcard mở rộng ngoài ý muốn hay symbolic link dẫn đến nơi khác có thể khiến thao tác ảnh hưởng dữ liệu ngoài phạm vi. Vì vậy, **trước khi thay đổi dữ liệu, phải xác minh cả đường dẫn đầu vào, đối tượng thực tế và phạm vi lệnh sẽ tác động**.

Bài học thuộc chương **Đường dẫn** của module làm chủ shell và môi trường dòng lệnh. Các ví dụ kết hợp Bash, PowerShell, quoting, biến môi trường, `PATH`, luồng vào/ra, mã thoát và quy trình viết script an toàn, dễ kiểm tra. Nội dung cũng giải thích vì sao bước kiểm tra ban đầu chưa phải bảo đảm tuyệt đối trong môi trường có nhiều tiến trình cùng thay đổi filesystem.

> Những lệnh như `rm`, `mv`, `cp`, `chmod`, `Remove-Item`, `Move-Item` và `Set-Content` có thể làm thay đổi dữ liệu hoặc quyền. Ngay cả chuyển hướng `> file.txt` cũng có thể ghi đè nội dung file hiện có.

## 1. Xác minh đường dẫn là xác minh điều gì?

Cần phân biệt ba câu hỏi:

1. **Chuỗi đường dẫn được truyền đúng chưa?** Có nhầm dấu cách, dấu nháy, biến rỗng, wildcard, ký tự đặc biệt hay tham số của lệnh không?
2. **Chuỗi ấy hiện trỏ tới đối tượng nào?** Đường dẫn tương đối dựa vào thư mục làm việc nào? Có đi qua symlink, junction, mount point hoặc chia sẻ mạng không?
3. **Lệnh sẽ tác động thế nào?** Chỉ xem, tạo file mới, ghi đè, xóa đệ quy, đổi quyền hay thay đổi nhiều đối tượng? Đích đã tồn tại chưa và ai có quyền thay đổi nó?

Một phép kiểm tra như `-e` trong Bash hay `Test-Path` trong PowerShell chỉ trả lời được một phần các câu hỏi trên.

| Tình huống | Nguyên nhân dễ nhầm | Rủi ro |
| --- | --- | --- |
| `mv report.csv archive/` | `archive` phụ thuộc working directory | Di chuyển sang thư mục ngoài dự kiến |
| `cp input.csv output.csv` | Giả định output chưa tồn tại | Ghi đè dữ liệu nếu công cụ cho phép |
| `rm *.log` | Shell mở rộng glob thành nhiều tên | Xóa nhiều file hơn mong đợi |
| `rm $target` | Biến không được quote và xác thực | Tách thành nhiều đối số hoặc bị hiểu là option |
| `/srv/data/current` | Một thành phần là symlink | Tác động vào đường dẫn thực ở nơi khác |
| Lệnh chạy trong SSH, WSL, container | Nhầm môi trường thực thi | Thay đổi filesystem của máy khác hoặc volume được mount |
| Kiểm tra xong mới ghi | Đối tượng có thể bị thay giữa hai bước | Race condition, ghi sai đối tượng |

Mức độ kiểm tra cần tương xứng hậu quả: xem một file thường ít rủi ro hơn ghi đè, xóa hàng loạt hay đổi quyền với đặc quyền quản trị.

## 2. Đường dẫn tương đối, tuyệt đối và thư mục làm việc

### 2.1. Relative path phụ thuộc nơi thực thi

Giả sử shell đang ở `/home/learner/project`. Đường dẫn `./data/report.csv` trỏ tới file dưới thư mục đó. Nếu chạy script qua scheduler với working directory là `/home/learner`, cùng chuỗi đầu vào có thể trỏ đến file khác hoặc không tồn tại.

Trong Bash:

~~~bash
pwd
pwd -P
printf 'PWD variable: %s\n' "$PWD"
~~~

`pwd -P` cho biết đường dẫn vật lý của thư mục hiện tại trên hệ thống hỗ trợ. `PWD` là biến của shell, có thể khác do cách shell theo dõi symlink hoặc bị sửa; không nên dùng nó như bằng chứng bảo mật duy nhất.

Trong PowerShell:

~~~powershell
Get-Location
(Get-Location).Path
~~~

PowerShell có nhiều provider; vị trí hiện tại không nhất thiết là filesystem. Với công việc file, nên xác nhận đang ở đúng ổ đĩa và thư mục filesystem.

**Quy tắc:** trước thao tác thay đổi dữ liệu, xác định working directory hoặc xây đường dẫn từ thư mục gốc rõ ràng. Script chạy trong CI, cron, scheduled task hoặc IDE không nên ngầm phụ thuộc nơi người viết tình cờ đang đứng.

### 2.2. Absolute path giảm nhầm lẫn nhưng không đủ

`/srv/app/data/report.json` là đường dẫn tuyệt đối trên Unix-like. `C:\Work\Reports\report.json` là đường dẫn tuyệt đối có ổ đĩa trên Windows. Chúng không phụ thuộc working directory, nhưng **vẫn có thể chứa symlink, junction hoặc mount point** nên đối tượng thực không nằm ở nơi ta nghĩ.

Một số dạng Windows cần phân biệt:

| Dạng | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Absolute có ổ | `C:\Work\report.csv` | Có ổ và đường dẫn từ gốc ổ |
| Relative theo ổ | `C:Work\report.csv` | Dựa vào thư mục hiện tại gắn với ổ C, khác `C:\Work...` |
| Rooted theo ổ hiện tại | `\Work\report.csv` | Thiếu ký tự ổ đĩa |
| Relative | `.\report.csv` | Dựa vào vị trí hiện tại |
| UNC | `\\server\share\report.csv` | Tài nguyên ở máy chủ/chia sẻ mạng |

Trong WSL, container hoặc SSH, cùng tên đường dẫn có thể thuộc **namespace filesystem khác nhau**. Xác minh nơi chạy trước khi xác minh đối tượng.

## 3. Checklist trước mọi lệnh thay đổi

Quy trình thực dụng gồm các bước:

1. **Nhận diện môi trường:** host, tài khoản, shell, quyền đang dùng và thư mục hiện tại.
2. **Đặt phạm vi cho phép:** chọn đúng thư mục gốc được phép thao tác; tránh dùng root của filesystem hoặc thư mục quá rộng theo mặc định.
3. **Hiển thị nguồn/đích:** in đường dẫn từ các biến để đối chiếu, đặc biệt tên có dấu cách và ký tự đặc biệt.
4. **Kiểm tra đường dẫn và loại đối tượng:** file, thư mục, symlink, đích chưa tồn tại, thư mục cha.
5. **Kiểm tra phạm vi vật lý:** xử lý `.`, `..`, symlink và mount/reparse point phù hợp với OS.
6. **Xem trước tập kết quả:** liệt kê các file sẽ bị tác động, số lượng, kích thước, xung đột tên đích.
7. **Xác định chính sách dữ liệu:** có cho ghi đè không, có backup/rollback không, thao tác có idempotent không?
8. **Thực thi với cơ chế kiểm soát:** dùng dry-run hoặc `-WhatIf` nếu có, áp dụng quyền tối thiểu, kiểm tra mã thoát.
9. **Đối chiếu sau thực thi:** xác minh file/đích, ghi log kết quả và xử lý lỗi hoặc phần thao tác đã hoàn thành.

Đối với dữ liệu quan trọng hay thư mục có thể bị tiến trình khác thay đổi đồng thời, cần cơ chế filesystem mạnh hơn preflight shell thông thường.

## 4. Kiểm tra đường dẫn chỉ đọc bằng Bash

Bắt đầu bằng các lệnh không thay đổi dữ liệu:

~~~bash
target='./reports/summary 2026.csv'

printf 'Current directory: %s\n' "$(pwd -P)"
printf 'Target supplied: <%s>\n' "$target"

if [[ -L "$target" ]]; then
    printf 'Target is a symbolic link\n'
elif [[ -f "$target" ]]; then
    printf 'Target is a regular file\n'
elif [[ -d "$target" ]]; then
    printf 'Target is a directory\n'
elif [[ -e "$target" ]]; then
    printf 'Target exists, other type\n'
else
    printf 'Target absent or inaccessible\n'
fi
~~~

`[[ ... ]]` là cú pháp Bash; trong POSIX `sh` có thể dùng `[ ... ]` với cú pháp tương ứng. `-f` kiểm tra file thường, `-d` kiểm tra thư mục và `-L` kiểm tra symlink. `-e` có thể trả false nếu symlink bị hỏng; vì vậy `-L` được kiểm tra trước. Nếu thiếu quyền truy cập, kết quả kiểm tra có thể chưa phân biệt đầy đủ lý do thất bại.

Xem metadata trong môi trường GNU/Linux:

~~~bash
ls -ld -- "$target"
stat -- "$target"
~~~

`ls -ld` hiển thị chính mục tiêu thay vì liệt kê nội dung thư mục. `stat` hiển thị metadata nhưng tùy chọn/định dạng khác giữa GNU và BSD/macOS; `--` cũng tùy chương trình. Khi script chạy đa nền tảng, phải kiểm tra cú pháp công cụ ở môi trường đích.

Đối với việc tạo file mới, **không thể kiểm tra trực tiếp file chưa tồn tại như một đối tượng hiện có**. Thay vào đó, kiểm tra thư mục cha, quyền, chính sách trùng tên và cách tạo không ghi đè.

## 5. Quoting, wildcard và dấu trừ đầu tên file

### 5.1. Quote biến làm đường dẫn

~~~bash
report_file='./reports/annual summary.csv'

# Đúng: giữ cả chuỗi thành một đối số.
printf '%s\n' "$report_file"

# Sai nếu truyền vào lệnh cần một pathname:
# cp $report_file ./backup/
~~~

Trong Bash, double quote ngăn *word splitting* và *pathname expansion* cho giá trị biến. Nhưng `"$report_file"` vẫn có thể là chuỗi rỗng hoặc đường dẫn không hợp lệ: **quoting không thay thế xác thực**.

Dấu `~` cũng cần chú ý:

~~~bash
printf '%s\n' ~/Documents
printf '%s\n' "~/Documents"        # Literal ~, không phải HOME
printf '%s\n' "$HOME/Documents"
~~~

Nếu biến `HOME` bị cấu hình sai hoặc rỗng, đừng sử dụng nó làm root cho thao tác hàng loạt trước khi xác minh.

### 5.2. Globbing có thể mở rộng nhiều file

~~~bash
# Shell mở rộng *.log thành nhiều đường dẫn trước khi chạy ls.
ls ./logs/*.log

# find nhận pattern nguyên vẹn để tự so khớp.
find ./logs -type f -name '*.log' -print
~~~

Hành vi khi glob không khớp có thể khác giữa Bash, zsh và cấu hình shell. Đừng đánh giá phạm vi chỉ bằng cách nhìn câu lệnh; hãy **xem danh sách kết quả thực tế**.

Để duyệt nhiều file, tránh:

~~~bash
# Sai với tên có khoảng trắng, tab hoặc xuống dòng.
for file in $(find ./logs -type f); do
    printf '%s\n' "$file"
done
~~~

Trong Bash và `find` hỗ trợ NUL, dùng `-print0`/`read -d ''` hoặc truyền trực tiếp qua `find -exec ... {} +` khi phù hợp. Đối với danh sách tự động, newline không phải dấu phân cách tên file an toàn trên Unix-like.

### 5.3. Tên file bắt đầu bằng dấu trừ

~~~bash
# Với công cụ hỗ trợ --, chỉ rõ điểm kết thúc các option.
ls -l -- './-notes.txt'
~~~

Cơ chế `--` được nhiều công cụ hỗ trợ, nhưng không phải tất cả CLI. Tiền tố `./` cũng giúp phân biệt tên tương đối bắt đầu bằng `-` với option trong một số trường hợp. Kiểm tra quy ước của công cụ đang gọi.

Không xây câu lệnh từ dữ liệu người dùng rồi chạy bằng `eval`:

~~~bash
# Không an toàn với đường dẫn không tin cậy:
# eval "rm $untrusted_path"
~~~

Dùng đối số được quote và API subprocess nhận danh sách đối số khi thích hợp, để dữ liệu không bị phân tích lại thành cú pháp shell.

## 6. Symlink, canonical path và ranh giới thư mục

Giả sử:

~~~text
/srv/app/reports/current -> /mnt/archive/2026

Đường dẫn logic:
    /srv/app/reports/current/summary.csv
Đường dẫn có thể được giải quyết:
    /mnt/archive/2026/summary.csv
~~~

Chuỗi đường dẫn nhìn như nằm trong `/srv/app/reports` nhưng thực tế có thể tác động dữ liệu ở `/mnt/archive`. Kiểm tra `startswith("/srv/app/reports")` vì thế không đủ.

Trong môi trường có `realpath`:

~~~bash
# Ví dụ, dùng với file tồn tại và realpath phù hợp môi trường.
realpath '/srv/app/reports/current/summary.csv'
~~~

Công cụ `realpath` và cờ của nó khác nhau theo nền tảng; không nên giả định `realpath -m`, `readlink -f` hoặc `--` luôn có ở macOS/BSD/POSIX `sh`. Một số chế độ yêu cầu đối tượng tồn tại; một số chế độ cho phép thành phần chưa tồn tại.

Cũng phải xét **ranh giới thư mục**: `/safe/report-old` có cùng tiền tố chuỗi với `/safe/report` nhưng không phải con của nó. Khi so sánh sau chuẩn hóa, cần ranh giới dấu phân cách và hiểu quy tắc hoa/thường của filesystem.

| Cơ chế | Tác động tới xác minh |
| --- | --- |
| Symbolic link | Tên chuyển hướng sang đường dẫn khác, có thể nằm ngoài root cho phép |
| Hard link | Hai tên cùng chỉ một inode; ghi qua một tên có thể thay đổi dữ liệu nhìn từ tên kia |
| Mount point | Thư mục có thể là điểm gắn filesystem khác |
| Windows junction/reparse point | Có thể chuyển hướng đường dẫn ở cấp hệ điều hành |
| UNC/network share | Phụ thuộc máy chủ, kết nối và quyền truy cập |
| Case sensitivity | Quy tắc khác theo hệ điều hành/volume/directory |

Đối với file đích **chưa tồn tại**, cần kiểm tra **thư mục cha thực**, xác thực basename, chính sách ghi đè và khả năng tiến trình khác tạo file cùng tên.

## 7. Ví dụ Bash: chỉ kiểm tra file trong thư mục cho phép

Script sau **không xóa, không ghi đè**. Nó nhận thư mục được phép và file cần xem xét, giải quyết đường dẫn hiện tại bằng `realpath` rồi in kết quả. Chạy trên Bash có `realpath` tương thích; các phép kiểm tra giả định đường dẫn hiện có và cấu trúc thư mục không bị đối thủ chủ động thay đổi trong thời gian kiểm tra.

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if (( $# != 2 )); then
    printf 'Usage: %s ALLOWED_DIR TARGET_FILE\n' "$0" >&2
    exit 2
fi

allowed_input=$1
target_input=$2

if [[ ! -d "$allowed_input" ]]; then
    printf 'Allowed directory unavailable: %s\n' "$allowed_input" >&2
    exit 1
fi

if [[ -L "$target_input" ]]; then
    printf 'Refusing symlink target: %s\n' "$target_input" >&2
    exit 1
fi

if [[ ! -f "$target_input" ]]; then
    printf 'Target must be a regular file: %s\n' "$target_input" >&2
    exit 1
fi

allowed_real=$(realpath "$allowed_input")
target_real=$(realpath "$target_input")

if [[ "$allowed_real" == '/' ]]; then
    printf 'Refusing filesystem root as allowed area\n' >&2
    exit 1
fi

# Phải có dấu / sau root để tránh nhận nhầm /safe-old.
case "$target_real" in
    "$allowed_real"/*) ;;
    *)
        printf 'Target outside allowed directory\n' >&2
        exit 1
        ;;
esac

printf 'Allowed root: %s\n' "$allowed_real"
printf 'Target file : %s\n' "$target_real"
printf 'Preflight passed; no file was modified\n'
~~~

Chạy với đường dẫn trong thư mục thực hành đã chuẩn bị:

~~~bash
bash check_path.sh './practice-data' './practice-data/report.txt'
~~~

Những giới hạn cần hiểu:

- `-L` phát hiện symlink ở thành phần cuối của đầu vào; thành phần cha cũng có thể là symlink, vì vậy `realpath` được dùng để kiểm tra đường dẫn đã giải quyết.
- `case "$target_real" in "$allowed_real"/*)` yêu cầu file ở **dưới** root đã kiểm tra, tránh lỗi tiền tố chuỗi.
- `-f` và `realpath` hoạt động tại **thời điểm gọi**. Một tiến trình khác có thể đổi đường dẫn ngay sau khi kiểm tra.
- Script chỉ in kết quả; **không thể coi preflight này là ranh giới bảo mật chống mọi race condition**. Nếu thật sự thay đổi dữ liệu nhạy cảm, cần API filesystem với cơ chế phù hợp để ràng buộc đối tượng được mở.
- `set -euo pipefail` hỗ trợ một số kiểm tra lỗi Bash nhưng có ngoại lệ ngữ nghĩa; không thay cho xác thực và xử lý lỗi rõ ràng.

## 8. PowerShell: LiteralPath, Resolve-Path và WhatIf

PowerShell có cơ chế wildcard riêng:

- `-Path` có thể diễn giải wildcard như `*`, `?` và `[a-z]`.
- `-LiteralPath` coi chuỗi là tên đường dẫn literal ở cmdlet hỗ trợ; hữu ích khi tên chứa dấu ngoặc vuông.
- `Resolve-Path` tìm đường dẫn qua provider. Kết quả không phải bảo đảm chống mọi symlink, junction hay thay đổi giữa kiểm tra và dùng.
- `-WhatIf` hiển thị tác động mô phỏng đối với cmdlet hỗ trợ `ShouldProcess`; không phải transaction hoặc cam kết kết quả trong tương lai.

Ví dụ chỉ đọc:

~~~powershell
$path = '.\reports\summary[final].csv'

if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
    throw "Target is absent or not a file: $path"
}

$item = Get-Item -LiteralPath $path -Force -ErrorAction Stop

$item | Select-Object FullName, Length, LastWriteTime, Attributes
Resolve-Path -LiteralPath $path
~~~

Với file có ký tự `[`, `]`, dùng `-LiteralPath` tránh việc tên bị xem như pattern. Nếu đích mới chưa tồn tại, hãy kiểm tra thư mục cha và quy tắc tạo file thay vì gọi `Resolve-Path` trên file chưa có.

Xem trước hành động:

~~~powershell
# Chỉ hiển thị tác động dự kiến, chưa xóa.
Remove-Item -LiteralPath $item.FullName -WhatIf

# Chỉ mô phỏng việc di chuyển.
Move-Item -LiteralPath $item.FullName -Destination '.\reviewed\summary[final].csv' -WhatIf
~~~

Trong workflow thật, cân nhắc `-ErrorAction Stop` để bắt lỗi cmdlet và `-Confirm` khi cần xác nhận. Không phải mọi lệnh ngoài PowerShell đều hỗ trợ `-WhatIf`.

**Cảnh báo về ranh giới:** so sánh chuỗi `$path.StartsWith($root)` có thể chấp nhận nhầm `C:\Work\Project2` là con của `C:\Work\Project`. Ngoài ra, Windows junction/reparse point có thể khiến đường dẫn nhìn đúng nhưng đi đến nơi khác. Với thư mục có thể bị đối thủ thay đổi, chỉ dùng `Resolve-Path` và so sánh chuỗi chưa đủ làm cơ chế bảo vệ.

## 9. Xem trước tập file trước thao tác hàng loạt

Với tác vụ dọn file `.tmp`, trước tiên hãy **xem** danh sách:

~~~bash
# Bash/GNU-like find: chỉ đọc.
root='./practice-logs'
find "$root" -type f -name '*.tmp' -print
~~~

Nếu mong đợi 5 file nhưng lệnh hiện 500 file, phải xem lại root và điều kiện lọc. Với tên chứa newline, `-print` khó phân biệt các bản ghi; chương trình tự động cần cơ chế phân tách NUL hoặc API đọc thư mục.

Trong PowerShell:

~~~powershell
$root = '.\practice-logs'

Get-ChildItem -LiteralPath $root -File -Recurse |
    Where-Object { $_.Extension -eq '.tmp' } |
    Select-Object FullName, Length, LastWriteTime
~~~

Nếu muốn mô phỏng:

~~~powershell
Get-ChildItem -LiteralPath $root -File -Recurse |
    Where-Object { $_.Extension -eq '.tmp' } |
    Remove-Item -WhatIf
~~~

Việc duyệt đệ quy có cách xử lý symlink/junction khác nhau tùy PowerShell version, filesystem và công cụ. Cần xác minh ở môi trường mục tiêu. **Dry-run không khóa tập file:** một tiến trình có thể tạo hoặc đổi tên file sau bước preview.

## 10. Xác minh cả nguồn lẫn đích khi copy/move

Chỉ kiểm tra nguồn là chưa đủ. Phải biết đích là file, thư mục, symlink hay tên chưa tồn tại; có trùng tên với dữ liệu quan trọng không; có đúng quyền và nơi lưu không.

Ví dụ preflight Bash cho việc copy:

~~~bash
src='./data/input.csv'
dst='./output/input.csv'

printf 'Source: <%s>\n' "$src"
printf 'Destination: <%s>\n' "$dst"

if [[ ! -f "$src" ]]; then
    printf 'Source must be a regular file\n' >&2
    exit 1
fi

# Xét cả symlink bị hỏng ở đích.
if [[ -e "$dst" || -L "$dst" ]]; then
    printf 'Destination already exists; stop for review\n' >&2
    exit 1
fi

if [[ ! -d "$(dirname "$dst")" ]]; then
    printf 'Destination parent unavailable\n' >&2
    exit 1
fi

printf 'Preflight only; no file copied\n'
~~~

Đây mới là bước kiểm tra tại thời điểm chạy, chưa kiểm tra đầy đủ symlink ở các thư mục cha hoặc race. Trong tác vụ cần bảo đảm không ghi đè, dùng **API tạo file độc quyền** hoặc cơ chế transaction phù hợp, thay vì chỉ chạy `Test-Path`/`-e` rồi thao tác.

Cũng cần quyết định trước việc ghi đè, tạo phiên bản, backup, hash/checksum, dung lượng đĩa và khả năng thao tác thất bại một phần.

## 11. Mã thoát và xử lý lỗi của phép kiểm tra

Trong Bash:

~~~bash
if [[ -f "$target" ]]; then
    printf 'Target is a file\n'
else
    printf 'Target does not meet the expected condition\n' >&2
    exit 1
fi
~~~

`$?` lưu trạng thái của lệnh gần nhất và bị thay ngay sau khi chạy lệnh khác. Với pipeline, mặc định mã thoát phản ánh lệnh cuối; `pipefail` hỗ trợ Bash và một số shell, không phải tính năng POSIX `sh` phổ quát.

Trong PowerShell, dùng lỗi có thể bắt khi cần:

~~~powershell
try {
    $item = Get-Item -LiteralPath $path -ErrorAction Stop
    "Found: $($item.FullName)"
}
catch {
    Write-Error "Path inspection failed: $_"
    throw
}
~~~

`-ErrorAction Stop` chuyển nhiều lỗi không kết thúc của cmdlet thành lỗi có thể bắt. Khi gọi native executable, kiểm tra `$LASTEXITCODE` theo quy ước mã thoát của chương trình; không đánh đồng mọi mã khác zero với một nguyên nhân.

Log phục vụ kiểm tra nên ghi host/môi trường, người thực hiện, đường dẫn nguồn và đích, phạm vi, số lượng file, chính sách ghi đè và kết quả. Cần bảo vệ log nếu đường dẫn chứa thông tin nhạy cảm.

## 12. Giới hạn quan trọng: TOCTOU

**Time-of-check to time-of-use (TOCTOU)** là lỗi khi đối tượng thay đổi giữa lúc kiểm tra và lúc sử dụng:

~~~text
T1: Script kiểm tra /safe/data/file.txt là file thường.
T2: Process khác đổi thành phần đường dẫn thành symlink.
T3: Script mở /safe/data/file.txt để ghi dữ liệu.
~~~

Kết quả kiểm tra ở T1 **không bảo đảm** T3 truy cập đúng đối tượng cũ. Thậm chí một đường dẫn đã qua `realpath` vẫn có thể bị thay ở bước sau.

Với bài toán đòi hỏi an toàn trước thay đổi cạnh tranh:

- Dùng API thao tác với **file descriptor/handle** gắn với đối tượng đã mở.
- Khi tạo file không được ghi đè, dùng mở/tạo **độc quyền** nếu API hỗ trợ.
- Khi bắt buộc giới hạn trong directory cụ thể, dùng API dựa trên **directory handle** và chính sách không đi theo symlink thích hợp.
- Sử dụng locking, snapshot, transaction hoặc phiên bản hóa khi thao tác nhiều đối tượng và hệ thống hỗ trợ.
- Chạy với quyền tối thiểu để hạn chế hậu quả.

Preflight và xem trước vẫn hữu ích trong vận hành; chúng giúp phát hiện sai sót thông thường nhưng **không tự tạo ra thao tác nguyên tử**.

## 13. Nhận diện đúng host, shell và quyền

Đường dẫn có ý nghĩa trong môi trường thực thi cụ thể. Cùng `/app/data` có thể là file của host, container filesystem, một volume mount hoặc máy SSH từ xa tùy ngữ cảnh.

Trong Bash:

~~~bash
hostname
id
pwd -P
~~~

Trong PowerShell Windows:

~~~powershell
$env:COMPUTERNAME
[System.Security.Principal.WindowsIdentity]::GetCurrent().Name
Get-Location
~~~

`WindowsIdentity` chỉ phù hợp Windows. Trên PowerShell Linux/macOS dùng cách xác định user của nền tảng. Khi xử lý WSL, container, remote SSH hoặc UNC, phải kiểm tra ánh xạ mount/share và tài khoản thực thi. Một shell tab mới hoặc biến môi trường `PATH` khác nhau cũng có thể khiến lệnh được gọi là một executable khác; dùng `command -v` hoặc `Get-Command` để xác định công cụ thực đang chạy.

## 14. Sai lầm cần tránh

| Sai lầm | Cách khắc phục |
| --- | --- |
| Dùng biến rỗng/chưa xác thực làm root cho lệnh đệ quy | Kiểm tra đầy đủ input, giới hạn thư mục và in phạm vi |
| Chỉ nhìn đường dẫn tương đối | Xác minh working directory nơi thực thi |
| Bỏ quote pathname Bash | Quote biến và kiểm tra cả wildcard/tên có dấu trừ |
| Chỉ so sánh tiền tố chuỗi với thư mục cho phép | Xét canonical path, ranh giới thư mục, symlink và race |
| Dùng PowerShell `-Path` cho tên chứa `[]` | Ưu tiên `-LiteralPath` ở cmdlet hỗ trợ |
| Tin rằng `-WhatIf` bảo đảm thao tác thật | Xem preview là bước kiểm tra, không phải cam kết nguyên tử |
| Chỉ kiểm tra file nguồn | Xác minh đích, parent, chính sách ghi đè và quyền |
| Dùng `eval` để ghép đường dẫn vào câu lệnh | Truyền giá trị qua đối số, tránh phân tích cú pháp thêm lần nữa |
| Quên máy/container/SSH hiện tại | Xác định host, user, namespace và mount |
| Không kiểm tra sau thao tác | Đối chiếu dữ liệu, mã thoát và ghi log |

## 15. Tình huống tự luyện

**Tình huống A — Báo cáo có khoảng trắng.** Bạn cần copy `./reports/annual summary.csv` sang `./backup/annual summary.csv`. Hãy viết các bước kiểm tra thư mục hiện tại, nguồn, đích, quoting và chính sách không ghi đè. Vì sao chỉ `-f` trên file nguồn chưa đủ?

*Gợi ý:* cần kiểm tra thư mục cha đích, file trùng tên, symlink, quyền, và dùng quote cho đường dẫn có dấu cách.

**Tình huống B — Dọn file tạm.** Một script dùng `find ./logs -name '*.tmp'` khi chạy trong terminal thì đúng, nhưng khi chạy theo lịch lại duyệt nhầm thư mục. Phải thay đổi cách định vị root thế nào?

*Gợi ý:* không phụ thuộc working directory ngầm; truyền/cấu hình root rõ ràng, kiểm tra và in danh sách trước khi tác động.

**Tình huống C — Symlink đi ra ngoài root.** Có `/srv/safe/reports/latest -> /mnt/private` và file `/srv/safe/reports/latest/summary.csv`. Tại sao phép kiểm tra chuỗi bắt đầu bằng `/srv/safe/reports` là chưa đủ?

*Gợi ý:* đường dẫn vật lý có thể đi qua symlink tới `/mnt/private`; cần kiểm tra đối tượng thực và khả năng thay đổi cạnh tranh.

**Tình huống D — PowerShell tên chứa ngoặc vuông.** Có file `report[approved].csv`. Tại sao một số lệnh với `-Path` có thể chọn sai? Dùng tùy chọn nào để nhắm đúng file?

*Gợi ý:* `-LiteralPath` tránh wildcard interpretation.

**Tình huống E — Đích được tạo giữa hai bước.** Script kiểm tra file đích chưa tồn tại, nhưng một tiến trình khác tạo file trước lệnh ghi. Phép kiểm tra trước có bảo vệ dữ liệu mới tạo không?

*Gợi ý:* không; đây là TOCTOU, cần cơ chế tạo file độc quyền hoặc đồng bộ phù hợp.

## 16. Checklist ngắn trước khi nhấn Enter

- [ ] Xác nhận đúng **host, user, shell, working directory**.
- [ ] Đọc lại **nguồn, đích, giá trị biến và các wildcard**.
- [ ] Kiểm tra **loại file, thư mục cha, sự tồn tại và quyền**.
- [ ] Xét **symlink, junction, mount, phạm vi đệ quy và ranh giới root**.
- [ ] Xem trước **đúng tập đối tượng** và hiểu lệnh có ghi đè hay xóa không.
- [ ] Có **chính sách sao lưu, phục hồi, ghi log và kiểm tra mã thoát** khi cần.
- [ ] Với dữ liệu nhạy cảm, đã xem xét **TOCTOU** và API filesystem phù hợp.

**Kết luận:** một pathname chỉ là cách tham chiếu đối tượng tại một thời điểm. Shell giúp kiểm tra và điều phối thao tác rất hiệu quả, nhưng sự an toàn phụ thuộc vào việc xác minh đúng môi trường, đường dẫn, đối tượng, phạm vi và cơ chế thực thi. Với thao tác quan trọng, đặc biệt trong môi trường nhiều tiến trình, hãy kết hợp preflight rõ ràng với API và quyền truy cập được thiết kế phù hợp.
