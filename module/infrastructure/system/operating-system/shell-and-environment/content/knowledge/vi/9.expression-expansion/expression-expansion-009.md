# Phân biệt glob và biểu thức chính quy

Hai mẫu `*.log` và `.*\.log$` trông giống nhau nhưng **không thuộc cùng một ngôn ngữ mẫu**. Mẫu thứ nhất thường là **glob** để chọn tên tệp; mẫu thứ hai là **biểu thức chính quy** (*regular expression*, regex) để kiểm tra chuỗi kết thúc bằng `.log`. Nếu nhầm lẫn, một script có thể đọc sai tệp, bỏ sót kết quả hoặc thất bại bất ngờ khi chuyển từ Bash sang PowerShell.

Bài thuộc chương **Mở rộng biểu thức** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là hiểu cách glob và regex hoạt động, xác định **ai đang thực hiện mở rộng mẫu**, phân biệt mẫu tên tệp với mẫu nội dung, áp dụng đúng quoting và xử lý kết quả không khớp, đồng thời viết lệnh tìm kiếm và pipeline Bash/PowerShell an toàn, dễ kiểm tra.

## 1. Glob và regex giải quyết hai việc khác nhau

**Glob** là mẫu dùng ký tự đại diện (*wildcard*) để so khớp **tên tệp, thành phần đường dẫn hoặc chuỗi**, tùy công cụ. Với Bash, glob không được quote trong một đối số thông thường có thể được **mở rộng thành nhiều đường dẫn thật trước khi chương trình chạy**. Đó là *pathname expansion*.

**Regex** là ngôn ngữ mô tả mẫu ký tự để kiểm tra **chuỗi văn bản**. Nó thường do chương trình `grep`, `sed`, `Select-String`, một thư viện regex hoặc toán tử `-match` xử lý. Việc có regex trên dòng lệnh không khiến Bash tự chọn tệp.

Ví dụ:

- Chọn các tệp có đuôi `.log` trong thư mục hiện hành: glob `*.log`.
- Tìm những dòng **bắt đầu** bằng chữ `ERROR`: regex `^ERROR`, dùng với `grep -E` hoặc một regex engine.
- Chọn các tệp `.log` rồi tìm dòng `ERROR` bên trong: kết hợp **cả glob và regex**, mỗi loại xử lý một phần khác nhau.

| Khía cạnh | Glob | Regex |
| --- | --- | --- |
| Mục đích điển hình | Chọn tên tệp/đường dẫn; wildcard matching cho chuỗi. | Tìm, kiểm tra hoặc trích xuất văn bản theo cấu trúc. |
| `*` | Thường đại diện cho **0 hoặc nhiều ký tự** trong phần được so khớp. | Lặp **0 hoặc nhiều lần biểu thức đứng trước**. |
| `?` | Thường đại diện **đúng một ký tự**. | Lặp **0 hoặc 1 lần biểu thức đứng trước** trong ERE/.NET. |
| `.` | Thường là dấu chấm **literal** trong glob. | Thường là **một ký tự bất kỳ**. |
| `[0-9]` | Một ký tự trong phạm vi chữ số. | Một ký tự trong phạm vi chữ số. |
| Phủ định bộ ký tự | `[!0-9]` trong glob Bash. | `[^0-9]` trong regex. |
| Đầu/cuối | Wildcard matching thường xét toàn bộ tên/chuỗi theo công cụ. | Có thể dùng `^` và `$` để neo đầu/cuối dòng hoặc chuỗi. |
| Thành phần xử lý | Shell, filesystem provider hoặc ứng dụng hỗ trợ glob. | Regex engine, ví dụ của `grep -E` hoặc `-match`. |

**Quan trọng:** regex không phải một ngôn ngữ duy nhất trên mọi nền tảng. `grep -E` dùng *extended regular expressions* (ERE); PowerShell `-match` dùng regex .NET; `grep -P` có các tính năng PCRE nếu bản `grep` hỗ trợ. Những ví dụ có `+`, `?`, `|` hoặc `\d` không thể chuyển nguyên xi giữa mọi engine.

## 2. Những ký hiệu glob thường gặp trong Bash

Giả sử một thư mục có nội dung:

```text
.
├── app.log
├── error.log
├── .hidden.log
├── notes.txt
├── file1.txt
├── file2.txt
├── report-2025.csv
├── report-2026.csv
└── archive/
    └── old.log
```

Với Bash ở cấu hình glob thường gặp:

| Mẫu glob | Khớp tên minh họa | Lý do |
| --- | --- | --- |
| `*.log` | `app.log`, `error.log` | `*` đại diện 0 hoặc nhiều ký tự trong một thành phần đường dẫn. |
| `file?.txt` | `file1.txt`, `file2.txt` | `?` đại diện một ký tự. |
| `report-20??.csv` | Hai file `report-2025.csv` và `report-2026.csv` | Hai dấu `?` tương ứng hai ký tự. |
| `report-202[56].csv` | Hai file `report-2025.csv` và `report-2026.csv` | `[56]` cho phép `5` hoặc `6`. |
| `file[!2].txt` | `file1.txt` | Ký tự tại vị trí này khác `2`. |
| `archive/*.log` | `archive/old.log` | Dò các tên trực tiếp trong thư mục `archive`. |

Trong **pathname expansion Bash**, wildcard thông thường của một thành phần đường dẫn **không vượt dấu `/`**. Vì vậy, `*.log` không tìm `archive/old.log`. Ngoài ra, Bash mặc định không đưa tệp có tên bắt đầu bằng dấu chấm (như `.hidden.log`) vào kết quả của `*.log`.

### 2.1. Quan sát shell mở rộng glob trước khi thực thi

Nếu thư mục hiện tại có những file `.log`:

```bash
printf 'File: [%s]\n' ./*.log
```

Bash mở rộng `./*.log` thành **các đối số tên tệp**, rồi mới gọi builtin `printf`. Không phải `printf` tự tìm tệp.

Đối chiếu:

```bash
printf 'Pattern literal: [%s]\n' './*.log'
printf 'Pattern literal: [%s]\n' "./*.log"
```

Nháy đơn hoặc nháy kép khiến Bash **giữ nguyên `*`**, không thực hiện pathname expansion ở vị trí này. Đây là quy tắc trọng tâm: **quote glob khi muốn chương trình nhận nguyên mẫu; không quote glob khi cố ý muốn shell thay nó bằng tên tệp**.

### 2.2. File ẩn và tùy chọn `dotglob`

Muốn thử chọn những tên tệp ẩn, có thể dùng mẫu bắt đầu bằng dấu chấm:

```bash
printf '%s\n' ./.*.log
```

Nếu cần Bash cho `*.log` khớp cả tên bắt đầu bằng dấu chấm, có thể dùng `dotglob`:

```bash
(
  shopt -s dotglob
  printf '%s\n' ./*.log
)
```

Cặp ngoặc tạo **subshell**, giúp thay đổi `dotglob` không ảnh hưởng Bash cha. Những shell khác (POSIX `sh`, Zsh, Fish, PowerShell) có quy tắc tệp ẩn và tùy chọn khác nhau.

### 2.3. Không có tệp khớp: `nullglob` và `failglob`

Một điểm dễ gây lỗi: Bash **mặc định giữ nguyên mẫu** nếu glob không tìm thấy tên phù hợp.

```bash
printf '[%s]\n' ./definitely-no-match-*.unlikely
```

Kết quả thường chứa chuỗi `./definitely-no-match-*.unlikely` — không phải danh sách rỗng.

| Cấu hình Bash | Khi glob không khớp |
| --- | --- |
| Mặc định | Giữ nguyên từ chứa glob. |
| `shopt -s nullglob` | Bỏ từ chứa mẫu không khớp, không truyền đối số tên tệp từ mẫu đó. |
| `shopt -s failglob` | Báo lỗi mở rộng; không thực thi lệnh có mẫu đó theo cách thông thường. |

Có thể tự kiểm tra bằng một mảng trong **Bash**:

```bash
(
  shopt -s nullglob
  files=(./definitely-no-match-*.unlikely)
  printf 'So file: %s\n' "${#files[@]}"
)
```

Với mẫu không khớp, kết quả là `0`. `nullglob`, `shopt` và mảng là tính năng Bash, không phải cú pháp di động của POSIX `sh`.

Nếu không bật `nullglob`, một vòng lặp an toàn hơn nên kiểm tra tệp trước khi sử dụng:

```bash
for file in ./*.log; do
  [ -f "$file" ] || continue
  printf 'Found: %s\n' "$file"
done
```

Quoting `"$file"` giữ nguyên tên có dấu cách. `-f` chỉ chọn regular file (thường gồm symlink tới regular file); điều kiện cần thay nếu muốn xử lý thư mục hoặc loại đối tượng khác.

### 2.4. Tìm đệ quy

Glob `*.log` không tự tìm toàn bộ cây thư mục. Bash có tính năng `globstar`:

```bash
(
  shopt -s globstar nullglob
  printf '%s\n' ./**/*.log
)
```

Khi bật `globstar`, `**` ở vị trí hợp lệ có thể khớp **0 hoặc nhiều cấp thư mục**. Việc xử lý tệp ẩn, symbolic link và những chi tiết khác phụ thuộc cấu hình.

Nếu muốn script dễ chuyển giữa nhiều môi trường Unix-like và kiểm soát rõ việc tìm tệp, `find` có thể phù hợp hơn:

```bash
find . -type f -name '*.log' -print
```

Trong câu lệnh này, **`find`**, không phải Bash, xử lý mẫu `*.log`; nháy đơn là chủ đích.

## 3. Regex: `.` và `*` không có nghĩa như glob

Trong regex ERE:

- `.` đại diện một ký tự bất kỳ theo quy tắc engine.
- `*` lặp 0 hoặc nhiều lần biểu thức đứng trước nó.
- `.*` là 0 hoặc nhiều ký tự bất kỳ.
- `\.` đại diện dấu chấm thật.
- `^` và `$` neo đầu/cuối dòng hoặc chuỗi trong ngữ cảnh tương ứng.

Do đó:

```text
Glob:  *.log
Regex: ^.*\.log$
```

Glob khớp các tên kết thúc bằng đuôi `.log` theo quy tắc wildcard của công cụ; regex `^.*\.log$` diễn đạt toàn dòng/chuỗi kết thúc bằng `.log`.

Không viết regex `*.log` để bắt chước glob: `*` trong regex cần có biểu thức đứng trước để lặp và mẫu này có thể bị engine coi là không hợp lệ.

### 3.1. Những mẫu regex cơ bản với `grep -E`

| Regex ERE | Ý nghĩa | Ví dụ chuỗi phù hợp |
| --- | --- | --- |
| `ERROR` | Chuỗi `ERROR` ở bất kỳ vị trí nào trên dòng. | `[time] ERROR disk` |
| `^ERROR` | Dòng bắt đầu bằng `ERROR`. | `ERROR: disk full` |
| `ERROR$` | Dòng kết thúc bằng `ERROR`. | `status=ERROR` |
| `^ERROR$` | Toàn dòng là `ERROR`. | `ERROR` |
| `[0-9]{4}` | Đúng bốn chữ số liên tiếp. | `2026` |
| `(ERROR|WARN)` | `ERROR` hoặc `WARN`. | `WARN: retry` |
| `colou?r` | Chữ `u` tùy chọn. | `color`, `colour` |
| `\.log$` | Có đuôi `.log` tại cuối dòng. | `app.log` |

Trong regex, `(ERROR|WARN)` là nhóm lựa chọn. **Dấu `|` của regex cần nằm trong vùng quote** khi truyền cho `grep` để Bash không hiểu nó là toán tử pipeline.

### 3.2. Dùng `grep -E` tìm nội dung

```bash
printf '%s\n' \
  'ERROR: connection lost' \
  'INFO: completed' \
  'WARN: retry' |
  grep -E '^(ERROR|WARN):'
```

Lệnh in hai dòng đầu bằng `ERROR:` hoặc `WARN:`. Trong đoạn này:

1. `printf` tạo dữ liệu nhiều dòng.
2. `|` **ngoài quote** là pipeline do Bash xử lý.
3. `'^(ERROR|WARN):'` **trong nháy đơn** là regex truyền nguyên vẹn cho `grep -E`.
4. `grep -E` thực hiện regex trên **nội dung từng dòng**.

`grep` không tự biến regex thành danh sách tệp. Muốn tìm trong file, cung cấp tên tệp làm đối số hoặc chuyển nội dung qua stdin.

### 3.3. Regex engine khác nhau

`grep` mặc định có thể dùng *basic regular expressions* (BRE), còn `grep -E` dùng ERE. Các tính năng như `\d` hay lookahead không phải cú pháp chuẩn của ERE. `grep -P` không có ở mọi bản `grep`. PowerShell `-match` sử dụng regex của .NET, vì vậy tính năng và một số quy tắc có thể khác.

Khi viết script đa nền tảng, hãy chọn cú pháp theo **công cụ thực tế**, không giả định mọi thứ gọi là “regex” đều dùng chung một bộ ký hiệu.

## 4. Khi nào Bash mở rộng mẫu, khi nào chương trình xử lý?

Bảng sau cho thấy **mẫu tương tự nhau nhưng được xử lý bởi thành phần khác nhau**:

| Lệnh | Ai xử lý mẫu? | Mục đích |
| --- | --- | --- |
| `printf '%s\n' ./*.log` | Bash mở rộng glob. | Liệt kê tên tệp khớp. |
| `printf '%s\n' './*.log'` | Không mở rộng glob, in nguyên mẫu. | Quan sát literal. |
| `grep -E 'ERROR' ./*.log` | Bash mở rộng danh sách file; `grep` xử lý regex `ERROR`. | Tìm nội dung trong các file log. |
| `find . -name '*.log'` | `find` nhận glob dưới dạng chuỗi. | Duyệt và tìm theo tên file. |
| `[[ $name == *.log ]]` | Bash so khớp chuỗi theo wildcard trong `[[ ... ]]`. | Kiểm tra tên mà không cần tệp tồn tại. |
| `[[ $name =~ \.log$ ]]` | Bash dùng ERE trong toán tử `=~`. | Kiểm tra chuỗi theo regex. |

Quy tắc **quote hay không quote** phụ thuộc vị trí:

- **Bash phải chọn tên tệp:** glob `./*.log` thường không quote.
- **`find -name` phải tự xử lý mẫu:** quote `'*.log'`.
- **`grep -E` phải tự xử lý regex:** quote `'^(ERROR|WARN):'`.
- **Một biến đã chứa đường dẫn tệp:** quote `"$file"` để giữ nguyên một đối số.
- **Trong `[[ ... ]]` của Bash:** phía phải của `==` và `=~` có quy tắc mẫu riêng, không giống mở rộng đối số bình thường.

### 4.1. Bẫy với `find -name`

Cú pháp đúng:

```bash
find . -type f -name '*.log' -print
```

Dấu nháy bảo vệ `*.log` để `find` nhận **một mẫu**, rồi tự so khớp khi duyệt.

Nếu bỏ quote:

```bash
find . -type f -name *.log -print
```

Bash có thể mở rộng `*.log` thành nhiều tệp ngay tại thư mục hiện tại. Khi `find` nhận nhiều đối số không đúng cấu trúc, câu lệnh có thể lỗi. Khi không có tệp khớp, Bash lại có thể giữ nguyên mẫu, làm script “lúc được lúc không”.

Một chi tiết: quy tắc với tệp bắt đầu bằng dấu chấm trong `find -name` do **`find`** quyết định; không mặc định nó giống cách Bash xử lý `dotglob`.

### 4.2. Kết hợp glob tệp và regex nội dung

```bash
grep -E '^(ERROR|WARN):' ./*.log
```

Ở đây `'^(ERROR|WARN):'` là regex được quote; `./*.log` là glob không quote mà Bash mở rộng. Với Bash mặc định nếu không có file log, glob có thể được giữ nguyên thành một đường dẫn không tồn tại và `grep` báo lỗi. Xử lý điều này bằng `nullglob`, kiểm tra danh sách tệp, hoặc dùng `find`.

## 5. Hai kiểu so khớp ngay trong điều kiện Bash

Bash hỗ trợ cả glob pattern và regex khi kiểm tra **chuỗi**, không cần thực sự đọc filesystem.

### 5.1. `[[ $name == pattern ]]` dùng glob-style matching

```bash
name='report-2026.csv'

if [[ $name == report-*.csv ]]; then
  printf 'Khop glob\n'
fi
```

Phần `report-*.csv` là wildcard pattern cho toán tử `==` trong `[[ ... ]]`. Bash **không** mở rộng nó thành danh sách đường dẫn tại vị trí này, và file `report-2026.csv` không cần tồn tại.

Nếu quote toàn bộ pattern:

```bash
if [[ $name == 'report-*.csv' ]]; then
  printf 'Khop chuoi literal\n'
fi
```

Các ký tự được quote trong phần pattern được đối chiếu literal, nên tên `report-2026.csv` không khớp chuỗi literal có dấu `*`. **Đây là một vị trí có quy tắc quote riêng**: không áp dụng máy móc lời khuyên “mọi biến và pattern phải quote” khi chủ đích đang dùng `==` để so khớp wildcard.

### 5.2. `[[ $name =~ regex ]]` dùng regular expression

```bash
name='report-2026.csv'
regex='^report-[0-9]{4}\.csv$'

if [[ $name =~ $regex ]]; then
  printf 'Khop regex\n'
fi
```

Đặt regex trong một biến giúp giảm sự mơ hồ của escape trong câu lệnh Bash. **Không quote `$regex`** ở phía phải của `=~` nếu chủ đích muốn các ký tự regex có tác dụng, vì những phần đã quote có thể được đối chiếu như literal. Quy tắc này dành riêng cho toán tử `=~`, không áp dụng cho các đối số lệnh thông thường.

### 5.3. Match toàn tên và match một phần

`[[ $name == *.csv ]]` kiểm tra pattern wildcard trên **toàn chuỗi**. Trong khi `[[ $name =~ csv ]]` có thể đúng nếu `csv` nằm ở **bất kỳ vị trí nào** của chuỗi. Muốn regex chỉ khớp tên kết thúc `.csv`, dùng `\.csv$`. Muốn tên tuân toàn bộ định dạng, dùng cả `^` và `$`.

## 6. PowerShell: wildcard `-like` khác regex `-match`

PowerShell cung cấp toán tử so khớp **wildcard** `-like` và toán tử **regex .NET** `-match`. Hai toán tử này dùng để kiểm tra **chuỗi**, không tự đi tìm tệp.

```powershell
$name = 'report-2026.csv'
$name -like 'report-*.csv'
$name -match '^report-[0-9]{4}\.csv$'
```

Cả hai thường cho `True`. Nhưng ý nghĩa `*` khác nhau:

| Yêu cầu | Wildcard `-like` | Regex `-match` |
| --- | --- | --- |
| Bắt đầu bằng `report-` | `'report-*'` | `'^report-'` |
| Kết thúc bằng `.csv` | `'*.csv'` | `'\.csv$'` |
| Có chữ `ERROR` ở vị trí bất kỳ | `'*ERROR*'` | `'ERROR'` |
| Bốn chữ số sau `report-` | `'report-[0-9][0-9][0-9][0-9].csv'` | `'^report-[0-9]{4}\.csv$'` |
| Một ký tự tùy ý | `?` | `.` |

`-like` thường đối chiếu **toàn chuỗi**, trong khi `-match` có thể đúng nếu regex khớp một đoạn. Ví dụ `'PREFIX ERROR SUFFIX' -match 'ERROR'` là đúng, còn `-like 'ERROR'` là sai; để wildcard tìm `ERROR` ở giữa, dùng `-like '*ERROR*'`.

Mặc định, `-like` và `-match` trong PowerShell thường **không phân biệt hoa/thường**. Dùng `-clike` và `-cmatch` nếu cần phân biệt:

```powershell
'Error.log' -like '*.LOG'
'Error.log' -clike '*.LOG'
'Error.log' -match '\.LOG$'
'Error.log' -cmatch '\.LOG$'
```

Cặp toán tử không phân biệt hoa/thường thường trả `True`; hai toán tử có `c` trả `False` với ví dụ trên.

### 6.1. `-Filter`, `-like` và `-match` áp dụng ở đâu?

```powershell
Get-ChildItem -File -Filter '*.log'
Get-ChildItem -File | Where-Object Name -like '*.log'
Get-ChildItem -File | Where-Object Name -match '^app-[0-9]{4}\.log$'
```

- `-Filter '*.log'`: provider của `Get-ChildItem` nhận mẫu lọc; trên FileSystem provider thường là cách lọc tên hiệu quả.
- `Where-Object Name -like`: wildcard so khớp thuộc tính `Name` của từng đối tượng file.
- `Where-Object Name -match`: regex .NET so khớp thuộc tính `Name`.
- Kết quả rỗng nếu không có tên khớp; các lệnh chỉ đọc dữ liệu.

Đừng mặc định `-Filter` của mọi provider có cùng cú pháp và ý nghĩa với regex. Khi cần kiểm tra tên một file chứa dấu `[` hoặc `]`, `-LiteralPath` rất quan trọng:

```powershell
Get-Item -LiteralPath '.\report[final].txt'
```

Ví dụ chỉ hoạt động nếu tệp có tên như vậy thực sự tồn tại. `-LiteralPath` yêu cầu PowerShell hiểu đường dẫn **nguyên văn**, không diễn giải wildcard tại vị trí đó.

### 6.2. Tìm nội dung bằng regex trong PowerShell

```powershell
Get-ChildItem -File -Filter '*.log' |
    ForEach-Object {
        Select-String -LiteralPath $_.FullName -Pattern '^(ERROR|WARN)\b'
    }
```

`Get-ChildItem` chọn **file theo wildcard**, `Select-String` dùng **regex** để tìm **nội dung**. `-LiteralPath` ngăn tên file được hiểu lại như wildcard trong giai đoạn đọc nội dung.

Đối với một chuỗi đơn, `-match` trả boolean và có thể cập nhật `$Matches`. Khi vế trái là một collection, `-match` có thể trả các phần tử khớp thay vì một boolean; cần biết kiểu dữ liệu đầu vào khi kiểm tra điều kiện.

## 7. Windows CMD và các chương trình khác

Trong `cmd.exe`, lệnh nội tại như `dir` có thể tự xử lý wildcard:

```bat
dir /b *.log
dir /b report-????.csv
```

Tuy nhiên, CMD **không mở rộng glob thành nhiều đối số cho mọi chương trình ngoài theo cách Bash làm**. Một executable có thể nhận nguyên chuỗi `*.log` và tự quyết định xử lý wildcard hoặc không. Vì vậy, không thể từ hành vi của `dir *.log` suy ra chắc chắn một chương trình bất kỳ sẽ đọc được danh sách file tương tự.

CMD không có một regex operator tích hợp chung giống `-match` của PowerShell. Công cụ `findstr /R` hỗ trợ một **tập cú pháp regex riêng, hạn chế hơn ERE/.NET**:

```bat
findstr /R "^ERROR" app.log
```

Lệnh tìm dòng bắt đầu bằng `ERROR` trong `app.log` khi tệp tồn tại. Không lấy nguyên regex PCRE hoặc .NET rồi giả định `findstr` hỗ trợ.

## 8. Những lỗi thực tế khi nhầm glob với regex

### Lỗi 1 — Dùng glob như regex

`grep -E '*.log' file.txt` không diễn đạt đúng “dòng kết thúc bằng .log”. `*` trong regex không có biểu thức hợp lệ đứng trước để lặp. Thay bằng:

```bash
grep -E '\.log$' file.txt
```

Mẫu `\.log$` yêu cầu dấu chấm literal và `log` ở cuối dòng.

### Lỗi 2 — Không quote regex chứa `|`

```bash
grep -E '^(ERROR|WARN):' app.log
```

Nháy đơn đảm bảo `|` và ngoặc được truyền cho `grep`, không bị shell coi là cú pháp pipeline hoặc nhóm lệnh.

### Lỗi 3 — Quote glob khi muốn Bash chọn file

```bash
printf '%s\n' '*.log'
```

Lệnh in literal `*.log` thay vì danh sách file. Ngược lại, muốn `find` tự xử lý mẫu thì phải quote `'*.log'`.

### Lỗi 4 — Không có file nhưng glob vẫn còn nguyên

```bash
for f in ./*.no-such-extension; do
  printf 'Candidate: %s\n' "$f"
done
```

Trong Bash mặc định, vòng lặp có thể vẫn chạy một lần với mẫu chưa khớp. Muốn không xử lý dữ liệu giả, hãy dùng `nullglob` hoặc kiểm tra tính tồn tại của tệp.

### Lỗi 5 — Tin rằng `*` tự tìm đệ quy

`*.log` trong Bash không tự duyệt toàn bộ thư mục con. Cần `globstar` đã bật, `find` hoặc `Get-ChildItem -Recurse` nếu muốn tìm nhiều cấp.

### Lỗi 6 — Không kiểm soát hoa/thường

Filename glob trên filesystem Linux thường phân biệt hoa/thường; PowerShell `-like` và `-match` mặc định thường không phân biệt. Cần phân biệt **quy tắc so khớp chuỗi** và **quy tắc của filesystem/provider**.

### Lỗi 7 — Dùng regex khi cần tìm literal

Nếu muốn tìm nguyên văn `a+b`, dùng chế độ tìm literal như `grep -F`:

```bash
printf '%s\n' 'a+b' 'aaab' | grep -F 'a+b'
```

Chỉ dòng `a+b` khớp. Trong PowerShell, `Select-String -SimpleMatch` cũng hỗ trợ tìm literal. Không đưa chuỗi người dùng vào regex một cách vô kiểm soát: regex sai engine hoặc quá phức tạp có thể tạo lỗi hoặc làm chương trình tiêu tốn tài nguyên.

## 9. Kết hợp hai loại mẫu trong một tác vụ thực tế

### 9.1. Tìm file log chứa chuỗi ERROR trên Unix-like

Dùng `find` lọc tên tệp theo glob, sau đó `grep` tìm nội dung:

```bash
find . -type f -name '*.log' -exec grep -Fl 'ERROR' -- {} +
```

Giải thích:

1. `find .` duyệt cây thư mục dưới CWD.
2. `-type f -name '*.log'` lọc regular file bằng **mẫu tên**.
3. `grep -Fl 'ERROR'` tìm **literal `ERROR` trong nội dung** và in đường dẫn tệp có kết quả.
4. `--` phân tách tùy chọn của `grep` khỏi tên tệp; `{} +` để `find` gom nhiều tên tệp vào một lần gọi khi có thể.

Nếu cần regex nội dung `^(ERROR|WARN):`, có thể đổi phần tìm kiếm thành `grep -El '^(ERROR|WARN):'`. Hai bước lọc **tên** và **nội dung** vẫn độc lập.

### 9.2. Kiểm tra chuỗi không cần file trên đĩa

```bash
name='backup-2026.tar.gz'

if [[ $name == backup-*.tar.gz ]]; then
  printf 'Wildcards matched\n'
fi

regex='^backup-[0-9]{4}\.tar\.gz$'
if [[ $name =~ $regex ]]; then
  printf 'Regex matched\n'
fi
```

Cả hai có thể đúng dù file không tồn tại. Regex hữu ích khi cần chính xác **bốn chữ số**, trong khi glob ngắn hơn khi chỉ cần một tiền tố/hậu tố.

### 9.3. Lọc file và nội dung trong PowerShell

```powershell
Get-ChildItem -File -Filter '*.log' |
    Where-Object Name -match '^service-' |
    ForEach-Object {
        Select-String -LiteralPath $_.FullName -Pattern '^(ERROR|WARN)\b'
    }
```

Bước 1 lọc tên theo wildcard của provider; bước 2 dùng regex lọc tên; bước 3 dùng regex tìm **nội dung**. Lệnh chỉ đọc dữ liệu.

## 10. Checklist chọn đúng công cụ

Khi gặp một mẫu có `*`, `?`, `.` hoặc `[0-9]`, hãy tự hỏi:

1. **Chọn tên tệp hay tìm nội dung?** Glob thường phù hợp chọn tên; regex hoặc chế độ tìm literal phù hợp nội dung.
2. **Thành phần nào sẽ xử lý mẫu?** Bash, `find -name`, `grep -E`, PowerShell `-like`, `-match` hay `-Filter`?
3. **Có muốn shell tự thay mẫu bằng danh sách tệp trước khi gọi lệnh không?** Nếu có, glob ở vị trí đối số thường không quote; nếu muốn chương trình nhận nguyên mẫu thì quote.
4. **Cần khớp toàn chuỗi hay một đoạn?** Với regex, dùng `^`/`$` khi cần neo; với wildcard, tìm hiểu quy tắc của toán tử.
5. **Có tệp ẩn, thư mục con hoặc không có kết quả không?** Kiểm soát `dotglob`, `globstar`, `nullglob` hoặc dùng lệnh duyệt thích hợp.
6. **Tên tệp có dấu cách hoặc ký tự đặc biệt không?** Quote biến đường dẫn và dùng `-LiteralPath` trong PowerShell khi cần.
7. **Có khác biệt hoa/thường, filesystem hoặc regex engine không?** Kiểm tra đúng môi trường chạy CI/terminal.
8. **Có thao tác xóa/ghi không?** Trước khi sử dụng kết quả glob cho lệnh nguy hiểm, in/kiểm tra danh sách và xử lý trường hợp rỗng. Không dùng `eval` để dựng lệnh từ dữ liệu không tin cậy.

## 11. Bài thực hành

### Bài A — Dự đoán glob từ cấu trúc thư mục

Dựa trên cây tệp ở phần 2, hãy dự đoán kết quả cho `*.log`, `file?.txt`, `report-20??.csv` và `archive/*.log`. Tại sao `.hidden.log` và `archive/old.log` không nằm trong kết quả của `*.log` mặc định?

### Bài B — Bash wildcard và literal

```bash
name='report-2026.csv'
[[ $name == report-*.csv ]]
printf 'Wildcard status: %s\n' "$?"

[[ $name == 'report-*.csv' ]]
printf 'Literal status: %s\n' "$?"
```

Giải thích vì sao điều kiện đầu đúng, điều kiện thứ hai sai. Thử đổi `name` thành `report-2026.txt` rồi quan sát.

### Bài C — Regex `grep -E`

```bash
printf '%s\n' \
  'ERROR: disk' \
  'INFO: ready' \
  'WARN: retry' \
  'prefix ERROR' |
  grep -E '^(ERROR|WARN):'
```

Hãy dự đoán các dòng được in. Bỏ dấu `^` trong regex và so sánh. Vì sao mẫu chứa `|` phải được quote trong lệnh Bash?

### Bài D — PowerShell `-like` và `-match`

```powershell
$name = 'Report-2026.csv'
$name -like 'report-*.csv'
$name -clike 'report-*.csv'
$name -match '^report-[0-9]{4}\.csv$'
$name -cmatch '^report-[0-9]{4}\.csv$'
```

Giải thích kết quả tương ứng với phân biệt hoa/thường. Nếu sửa tên thành `Report-ABCD.csv`, vì sao regex yêu cầu bốn chữ số không còn đúng?

### Bài E — Chẩn đoán script chỉ lỗi khi không có tệp

Một script Bash chạy:

```bash
grep -E 'ERROR' *.log
```

Khi thư mục có file `.log`, lệnh hoạt động. Khi không có file, `grep` có thể báo không tìm thấy tệp tên literal `*.log`. Hãy đề xuất cách kiểm soát **không có kết quả** bằng `nullglob`/mảng file, hoặc dùng `find`. Trong lời giải, hãy chỉ rõ: `ERROR` là **regex** trong `grep -E`, còn `*.log` là **glob tên tệp** của Bash.

**Kết quả cần đạt:** bạn phân biệt được glob và regex, biết **ai xử lý biểu thức và lúc nào**, kết hợp đúng mẫu tên với mẫu nội dung, đồng thời tránh lỗi do không có file khớp, file ẩn, đường dẫn chứa dấu cách và khác biệt giữa Bash, PowerShell với CMD.
