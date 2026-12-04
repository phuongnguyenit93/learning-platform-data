# Giá trị mặc định, giá trị bắt buộc và thao tác chuỗi

## 1. Vì sao cần mở rộng biểu thức?

Khi viết script, nhiều thao tác xảy ra ngay trước lúc thực thi chương trình: chọn giá trị mặc định cho biến cấu hình, dừng nếu thiếu đầu vào, ghép đường dẫn, lấy tên file hoặc biến đổi một nhãn thành chuỗi dùng được. Bash gọi một nhóm thao tác này là **parameter expansion** — mở rộng tham số.

Ví dụ, một tác vụ có thể dùng `${REPORT_DIR:-./reports}` để nhận thư mục mặc định, `${INPUT_FILE:?Thiếu INPUT_FILE}` để yêu cầu đầu vào và `${filename%.csv}` để bỏ hậu tố. Các biểu thức này được Bash xử lý khi xây dựng đối số, **trước khi chương trình đích chạy**.

Bài thuộc chương **Mở rộng biểu thức** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, gắn với việc làm chủ shell, đường dẫn, quoting, biến môi trường, stdin/stdout, pipeline, mã thoát và script Bash/PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Sau bài học, bạn có thể:

- Phân biệt biến chưa được đặt (*unset*), biến được đặt nhưng rỗng (*empty*) và biến chỉ có khoảng trắng.
- Dùng đúng tám dạng Bash `-`, `:-`, `=`, `:=`, `?`, `:?`, `+`, `:+`.
- Hiểu toán tử nào **chỉ chọn** một giá trị và toán tử nào **thay đổi biến**.
- Lấy độ dài, cắt chuỗi, bỏ tiền tố/hậu tố và thay thế chuỗi bằng Bash.
- Chuyển ý định xử lý sang PowerShell với `??`, `??=`, điều kiện, validation và phương thức chuỗi.
- Tránh lỗi từ quoting, glob, regex, đường dẫn, khác biệt phiên bản và dữ liệu không tin cậy.

## 2. Ba trạng thái đầu vào không giống nhau

Hãy xem các giá trị Bash:

```bash
unset LP_MODE
LP_EMPTY=''
LP_SPACES='   '
LP_DEFINED='production'

printf 'Chưa đặt: <%s>\n' "${LP_MODE-<unset>}"
printf 'Đã đặt nhưng rỗng: <%s>\n' "$LP_EMPTY"
printf 'Chỉ có khoảng trắng: <%s>\n' "$LP_SPACES"
printf 'Có giá trị: <%s>\n' "$LP_DEFINED"
```

| Trạng thái | Ví dụ | Ý nghĩa |
|---|---|---|
| Chưa đặt | `unset LP_MODE` | Không có phép gán giá trị hiện hành |
| Đã đặt nhưng rỗng | `LP_MODE=''` | Giá trị có độ dài bằng 0 |
| Chỉ có khoảng trắng | `LP_MODE='   '` | Có ba dấu cách; không phải chuỗi rỗng |
| Khác rỗng | `LP_MODE='production'` | Có nội dung để xử lý |

**Chưa đặt** và **rỗng** khác nhau về mặt kỹ thuật. Nhưng có những tính năng nghiệp vụ muốn coi cả hai là “thiếu cấu hình”, còn tính năng khác phải giữ chuỗi rỗng vì đó là ý định có chủ đích. Các toán tử Bash có dấu hai chấm và không có dấu hai chấm giúp thể hiện sự khác biệt đó.

```mermaid
flowchart TD
    A["Cần giá trị cấu hình"] --> B{"Biến có tồn tại?"}
    B -->|"Không"| C["Fallback / lỗi bắt buộc"]
    B -->|"Có"| D{"Chuỗi có rỗng?"}
    D -->|"Có"| E["Quyết định: giữ rỗng hay fallback / lỗi"]
    D -->|"Không"| F{"Chỉ có whitespace?"}
    F -->|"Có"| G["Kiểm tra theo quy tắc nghiệp vụ"]
    F -->|"Không"| H["Dùng giá trị hợp lệ"]
```

PowerShell còn có `$null` khác chuỗi `''`; do vậy, các phép kiểm tra trong PowerShell cần được chọn theo **chính sách giá trị** chứ không chỉ theo tên toán tử.

## 3. Bash: giá trị mặc định với `-` và `:-`

Hai dạng mở rộng thường gặp nhất:

```bash
${variable-word}   # fallback chỉ khi unset
${variable:-word}  # fallback khi unset hoặc rỗng
```

Bash sử dụng `word` khi điều kiện tương ứng đúng. Hai dạng này **không tự gán** giá trị mới vào biến.

```bash
unset mode
printf 'unset, -  : <%s>\n' "${mode-default}"
printf 'unset, :- : <%s>\n' "${mode:-default}"

mode=''
printf 'empty, -  : <%s>\n' "${mode-default}"
printf 'empty, :- : <%s>\n' "${mode:-default}"

mode='release'
printf 'value, -  : <%s>\n' "${mode-default}"
printf 'value, :- : <%s>\n' "${mode:-default}"
```

Kết quả theo trạng thái:

| Giá trị `mode` | `${mode-default}` | `${mode:-default}` |
|---|---|---|
| Unset | `default` | `default` |
| Chuỗi rỗng `''` | Chuỗi rỗng | `default` |
| `'release'` | `release` | `release` |
| Ba dấu cách | Ba dấu cách | Ba dấu cách |

Ví dụ dùng cho cấu hình:

```bash
unset REPORT_DIR
chosen_dir=${REPORT_DIR:-./reports}
printf 'Dùng đường dẫn: %s\n' "$chosen_dir"
printf 'REPORT_DIR vẫn là: <%s>\n' "${REPORT_DIR-<chưa đặt>}"
```

`chosen_dir` có giá trị `./reports`, nhưng `REPORT_DIR` vẫn chưa được đặt. Điều này giúp chọn giá trị cho một tác vụ mà không thay đổi cấu hình của cả phiên shell.

**Lưu ý:** `:-` không nhận ra một chuỗi chứa toàn dấu cách là thiếu. Nếu ứng dụng không cho phép whitespace-only, cần thêm validation riêng.

## 4. Bash: gán mặc định với `=` và `:=`

Bash cũng có dạng **gán biến nếu cần**:

| Dạng | Khi nào dùng `word`? | Có gán vào biến? |
|---|---|---|
| `${v=word}` | Chỉ khi unset | Có |
| `${v:=word}` | Khi unset hoặc rỗng | Có |
| `${v-word}` | Chỉ khi unset | Không |
| `${v:-word}` | Khi unset hoặc rỗng | Không |

Ví dụ:

```bash
unset target_dir
: "${target_dir:=./output}"
printf 'Đường dẫn đã được gán: %s\n' "$target_dir"

target_dir=''
: "${target_dir=./fallback}"
printf 'Vẫn rỗng: <%s>\n' "$target_dir"
```

Builtin `:` không làm gì với giá trị đối số, nhưng Bash vẫn mở rộng biểu thức phía sau, nên toán tử `:=` có thể gán giá trị. Dấu nháy kép tránh những sự cố khi kết quả mở rộng chứa dấu cách hoặc ký tự đặc biệt.

Một trường hợp thực tế:

```bash
(
  unset LP_OUTPUT
  : "${LP_OUTPUT:=./result.txt}"
  printf 'Trong subshell: <%s>\n' "$LP_OUTPUT"
)
printf 'Shell cha: <%s>\n' "${LP_OUTPUT-<chưa đặt>}"
```

Subshell `(...)` giúp việc thử gán mặc định không làm thay đổi biến trong shell cha.

### Không được gán vào mọi loại tham số

Những tham số vị trí như `$1` không phải biến thường có thể gán bằng `:=`. Nếu muốn lấy giá trị mặc định từ tham số script, hãy lưu vào một biến riêng:

```bash
input_file=${1:-./input.csv}
```

Tránh sử dụng `:=` bừa bãi trên `PATH`, `IFS` hoặc biến môi trường quan trọng: phép gán có thể ảnh hưởng hành vi các lệnh kế tiếp trong phiên.

## 5. Bash: yêu cầu giá trị bắt buộc với `?` và `:?`

Khi cấu hình bắt buộc phải có, Bash hỗ trợ:

```bash
: "${INPUT_FILE:?Thiếu biến INPUT_FILE}"
```

- `${v?message}`: báo lỗi nếu `v` **chưa đặt**.
- `${v:?message}`: báo lỗi nếu `v` **chưa đặt hoặc rỗng**.

| Giá trị của `v` | `${v?message}` | `${v:?message}` |
|---|---|---|
| Unset | Lỗi | Lỗi |
| Rỗng | Cho kết quả rỗng | Lỗi |
| Khác rỗng | Cho giá trị `v` | Cho giá trị `v` |

Trong script Bash không tương tác, một phép mở rộng `:?` thất bại thường ghi thông báo ra stderr và kết thúc shell. Trong phiên tương tác, shell có thể vẫn tiếp tục nhận lệnh mới; đừng dùng khác biệt đó làm giả định về xử lý lỗi của script chạy nền.

Ví dụ yêu cầu tham số đầu tiên:

```bash
#!/usr/bin/env bash
input_file=${1:?Cách dùng: script.sh INPUT_FILE}
printf 'Đã nhận input: <%s>\n' "$input_file"
```

Câu lệnh chỉ xác nhận **có chuỗi đầu vào**, chưa đảm bảo file tồn tại hay có quyền đọc. Sau khi xác minh biến, script nên kiểm tra tiếp đường dẫn và kiểu file.

### `set -u` không tương đương yêu cầu không rỗng

```bash
(
  set -u
  mode=''
  printf 'Chuỗi rỗng vẫn có thể tồn tại: <%s>\n' "$mode"
  printf 'Fallback: <%s>\n' "${MISSING_VALUE:-default}"
)
```

`set -u` (*nounset*) giúp phát hiện nhiều trường hợp truy cập biến chưa đặt, nhưng không xem chuỗi rỗng là lỗi. Toán tử `:?` cho phép đặt thông báo cụ thể theo yêu cầu ứng dụng.

## 6. Bash: mở rộng có điều kiện với `+` và `:+`

Hai dạng còn lại:

- `${v+word}`: trả `word` nếu `v` **đã được đặt**, kể cả rỗng; nếu unset thì trả rỗng.
- `${v:+word}`: trả `word` nếu `v` **đã đặt và khác rỗng**; nếu unset/rỗng thì trả rỗng.

```bash
unset feature
printf 'Unset: <%s>\n' "${feature+enabled}"

feature=''
printf 'Đã đặt nhưng rỗng / +: <%s>\n' "${feature+enabled}"
printf 'Đã đặt nhưng rỗng / :+: <%s>\n' "${feature:+enabled}"

feature='0'
printf 'Khác rỗng: <%s>\n' "${feature:+enabled}"
```

Chuỗi `'0'` hay `'false'` vẫn là một giá trị **khác rỗng**. Các toán tử này không tự hiểu Boolean theo ngữ nghĩa ứng dụng.

Ví dụ để thêm tùy chọn chỉ khi cấu hình có nội dung:

```bash
args=(--format text)
if [[ -n ${REPORT_LABEL-} ]]; then
  args+=(--label "$REPORT_LABEL")
fi
printf 'Đối số: <%s>\n' "${args[@]}"
```

Mảng đối số thường dễ kiểm tra hơn việc ghép chuỗi command line bằng các phép thay thế văn bản.

## 7. Bảng ghi nhớ tám toán tử mặc định và kiểm tra

Giả sử `word` là `fallback`:

| Dạng | Unset | Rỗng | Khác rỗng | Có gán hoặc báo lỗi? |
|---|---|---|---|---|
| `${v-word}` | `fallback` | Rỗng | Giá trị `v` | Không |
| `${v:-word}` | `fallback` | `fallback` | Giá trị `v` | Không |
| `${v=word}` | Gán `fallback` | Giữ rỗng | Giữ `v` | Có thể gán |
| `${v:=word}` | Gán `fallback` | Gán `fallback` | Giữ `v` | Có thể gán |
| `${v?word}` | Báo lỗi | Giữ rỗng | Giá trị `v` | Có thể dừng |
| `${v:?word}` | Báo lỗi | Báo lỗi | Giá trị `v` | Có thể dừng |
| `${v+word}` | Rỗng | `fallback` | `fallback` | Không |
| `${v:+word}` | Rỗng | Rỗng | `fallback` | Không |

Mẹo: trong bốn cặp này, **có dấu `:`** thường nghĩa là xét thêm trường hợp **rỗng**, còn không có dấu `:` chỉ xét **unset**.

Phần `word` có thể tự chứa những phép mở rộng Bash khác. Ví dụ:

```bash
fallback=${HOME}/reports
output_dir=${OUTPUT_DIR:-$fallback}
printf 'output_dir=<%s>\n' "$output_dir"
```

Nếu người viết đặt command substitution trong `word`, shell có thể thực thi nó khi nhánh mở rộng được chọn. Vì vậy, dùng giá trị dự phòng **đã kiểm soát**, không tạo mã shell động từ dữ liệu không tin cậy.

## 8. Bash: độ dài chuỗi và độ dài mảng

Độ dài của chuỗi:

```bash
name='report-2026'
printf 'Độ dài: %s\n' "${#name}"
```

`${#name}` có thể đếm ký tự theo locale hiện tại; với UTF-8, kết quả không nhất thiết bằng số **byte**. Kiểm tra riêng số byte:

```bash
name='Tiếng Việt'
printf 'Độ dài shell: %s\n' "${#name}"
printf 'Số byte: '
printf '%s' "$name" | wc -c
```

Không đồng nhất số byte, số Unicode code point và số **grapheme cluster** (cụm ký tự hiển thị) trong mọi trường hợp, đặc biệt với emoji và dấu combining.

Với mảng:

```bash
items=('report 2026.csv' 'notes.txt')
printf 'Số phần tử: %s\n' "${#items[@]}"
printf 'Độ dài phần tử đầu: %s\n' "${#items[0]}"
```

`${#items[@]}` là số phần tử mảng đang được gán, không phải độ dài chuỗi; tham số đặc biệt `$#` lại là **số đối số vị trí** của script hoặc hàm.

## 9. Bash: cắt chuỗi theo vị trí và độ dài

Cú pháp:

```text
${parameter:offset}
${parameter:offset:length}
```

Với chuỗi thông thường, offset bắt đầu từ 0.

```bash
code='ABC-2026-XYZ'

printf 'Từ vị trí 4: <%s>\n' "${code:4}"      # 2026-XYZ
printf 'Bốn ký tự: <%s>\n' "${code:4:4}"    # 2026
printf 'Ba ký tự cuối: <%s>\n' "${code: -3}" # XYZ
```

**Khoảng trắng ở `${code: -3}` rất quan trọng.**

- `${code: -3}`: lấy ba ký tự cuối bằng offset âm.
- `${code:-3}`: **toán tử mặc định `:-`**, nghĩa là dùng chuỗi `3` nếu biến unset/rỗng.

Có thể dùng offset âm trong ngoặc số học:

```bash
printf 'Ba ký tự cuối: <%s>\n' "${code:(-3)}"
```

Hành vi với array/positional parameters và offset âm có các quy tắc riêng; ví dụ trên tập trung vào **chuỗi**. Với Unicode, cắt theo đơn vị mà Bash đếm không bảo đảm giữ nguyên một grapheme cluster; nếu cần cắt theo ký tự người dùng nhìn thấy, sử dụng thư viện Unicode chuyên dụng.

## 10. Bash: bỏ tiền tố và hậu tố bằng pattern

Bash có bốn cú pháp thường dùng:

| Cú pháp | Phần bị loại bỏ |
|---|---|
| `${v#pattern}` | Tiền tố khớp **ngắn nhất** |
| `${v##pattern}` | Tiền tố khớp **dài nhất** |
| `${v%pattern}` | Hậu tố khớp **ngắn nhất** |
| `${v%%pattern}` | Hậu tố khớp **dài nhất** |

`pattern` là **glob pattern của Bash**, không phải regex. Ví dụ:

```bash
path='/srv/app/archive/report.2026.csv'
printf 'Tên file: <%s>\n' "${path##*/}"     # report.2026.csv
printf 'Thư mục: <%s>\n' "${path%/*}"    # /srv/app/archive

filename='report.2026.csv'
printf 'Bỏ đuôi cuối: <%s>\n' "${filename%.*}"   # report.2026
printf 'Bỏ từ dấu chấm đầu: <%s>\n' "${filename%%.*}" # report
```

Một ví dụ làm rõ **ngắn nhất** và **dài nhất**:

```bash
value='a:b:c:d'
printf '#  : <%s>\n' "${value#*:}"   # b:c:d
printf '## : <%s>\n' "${value##*:}"  # d
printf '%% (một): <%s>\n' "${value%:*}"   # a:b:c
printf '%% (hai): <%s>\n' "${value%%:*}" # a
```

Khi pattern không khớp, Bash thường giữ nguyên giá trị, ví dụ `${filename%.csv}` trên `'notes.txt'` trả `notes.txt`. Nếu đầu vào bắt buộc phải có hậu tố, cần thêm kiểm tra điều kiện.

Với đường dẫn Windows hoặc URL, không mặc định cách tách `/` bằng string pattern là tương đương API path. Nếu cần hỗ trợ nhiều nền tảng, chọn API theo loại đường dẫn.

## 11. Bash: thay thế một lần hoặc tất cả

Các dạng thông dụng:

```text
${parameter/pattern/replacement}   # thay lần khớp đầu
${parameter//pattern/replacement}  # thay mọi lần khớp
```

Ví dụ:

```bash
message='red red blue'
printf 'Thay lần đầu: <%s>\n' "${message/red/green}"
printf 'Thay tất cả: <%s>\n' "${message//red/green}"

filename='report 2026.csv'
label=${filename// /_}
printf 'Nhãn: <%s>\n' "$label"
```

Cảnh báo: `pattern` của Bash dùng **glob matching**, không dùng regex. Chẳng hạn `*` khớp một dãy ký tự; dấu `.` không mang nghĩa “một ký tự bất kỳ” như trong regex.

Nếu `pattern` lấy từ người dùng, các ký tự `*`, `?` hoặc `[...]` có thể làm phạm vi khớp rộng hơn dự kiến. Khi cần thay thế một chuỗi literal tùy ý, cân nhắc API thay thế literal trong ngôn ngữ lập trình hoặc escape pattern đúng quy tắc Bash.

Ví dụ loại hậu tố cố định:

```bash
filename='invoice.csv'
stem=${filename%.csv}
printf 'Tên gốc: %s\n' "$stem"
```

Đây chỉ là **biến đổi chuỗi**, không sửa tên file thật trên ổ đĩa.

## 12. Bash: chuyển chữ hoa/thường và giới hạn của các phép chuỗi

Bash 4+ hỗ trợ một số toán tử đổi kiểu chữ:

```bash
value='Release-ABC'
printf 'Thường: %s\n' "${value,,}"
printf 'Hoa: %s\n' "${value^^}"
```

Những toán tử này phụ thuộc phiên bản Bash và locale. Bash 3.2 có trên một số máy macOS cũ **không hỗ trợ** `,,`/`^^`; không sao chép chúng vào POSIX `sh`. Với Unicode phức tạp, đổi kiểu chữ bằng shell không thay thế được thư viện Unicode chuyên dụng.

Một ví dụ biến khoảng trắng ASCII thành dấu `-`:

```bash
label='My Report 2026'
label=${label// /-}
printf 'Nhãn: %s\n' "$label"
```

Đây **không phải thuật toán tạo slug hoặc tên file an toàn hoàn chỉnh**: tab, LF, dấu câu, ký tự Unicode tương đương và nhiều quy tắc tên file vẫn cần xử lý. Không sử dụng phép thay thế đơn giản làm biện pháp xác thực đầu vào duy nhất.

## 13. Quoting và ranh giới đối số sau khi mở rộng

Một biểu thức mở rộng cho ra **giá trị**, nhưng cách truyền giá trị ấy cho lệnh khác vẫn quyết định script có an toàn hay không.

```bash
file='report 2026.csv'

# Không nên vì word splitting và pathname expansion:
# wc -c $file

# Đúng một đối số là tên file:
wc -c -- "$file"
```

`"$file"` bảo toàn ranh giới đối số, còn `--` yêu cầu `wc` kết thúc việc phân tích tùy chọn, tránh trường hợp tên file bắt đầu bằng dấu `-`. Đây là hai lớp xử lý khác nhau.

Chuyển tiếp danh sách đối số bằng mảng:

```bash
files=('report 2026.csv' '-notes.txt')
printf 'Tên file: <%s>\n' "${files[@]}"
```

`"${files[@]}"` tạo từng đối số riêng, giữ dấu cách, tab hoặc LF trong mỗi phần tử. Nếu ghép mọi đối số thành một chuỗi rồi gọi `eval`, dữ liệu có thể bị shell phân tích lại thành cú pháp lệnh và tạo rủi ro injection.

Một ví dụ dựng danh sách tham số có điều kiện:

```bash
args=(--format csv)
if [[ -n ${REPORT_LABEL-} ]]; then
  args+=(--label "$REPORT_LABEL")
fi
printf 'Đối số: <%s>\n' "${args[@]}"
```

Ví dụ chỉ in đối số; không yêu cầu cài hoặc chạy một công cụ ngoài nào.

## 14. PowerShell 7+: `??` và `??=` chỉ xét null

PowerShell 7+ hỗ trợ toán tử **null-coalescing**:

```powershell
$mode = $null
$chosen = $mode ?? 'development'
Write-Output $chosen
```

Kết quả `development` vì vế trái bằng `$null`. Nhưng:

```powershell
$mode = ''
$chosen = $mode ?? 'development'
Write-Output "Kết quả: <$chosen>"
```

Chuỗi rỗng **không bằng null**; `??` giữ nguyên giá trị rỗng. Nếu cần fallback cho cả null và rỗng, dùng kiểm tra riêng.

```powershell
$mode = ''
if ([string]::IsNullOrEmpty($mode)) {
    $mode = 'development'
}
Write-Output $mode
```

`??=` chỉ gán vế phải khi giá trị bên trái là `$null`:

```powershell
$mode = $null
$mode ??= 'development'
Write-Output $mode
```

Không nhầm `??=` của PowerShell với `${v:=default}` của Bash: Bash xét cả unset/rỗng, trong khi PowerShell xét null. Hai toán tử `??`/`??=` **không được Windows PowerShell 5.1 hỗ trợ**.

## 15. PowerShell 5.1 và 7+: fallback tương thích rộng

Nếu script cần chạy được trên Windows PowerShell 5.1, dùng cấu trúc `if` thay cho `??`:

```powershell
$rawMode = $env:APP_MODE

if ([string]::IsNullOrWhiteSpace($rawMode)) {
    $mode = 'development'
}
else {
    $mode = $rawMode
}

Write-Output "Mode: $mode"
```

`IsNullOrWhiteSpace` coi `$null`, chuỗi rỗng và chuỗi chỉ có khoảng trắng đều là thiếu. Nếu muốn giữ giá trị whitespace như dữ liệu hợp lệ nhưng vẫn fallback cho chuỗi rỗng, dùng `[string]::IsNullOrEmpty`.

Chỉ kiểm tra null:

```powershell
$value = $null
if ($null -eq $value) {
    $value = 'fallback'
}
```

Trong PowerShell, khi so sánh với `$null` nên đặt `$null` ở bên trái; một số toán tử so sánh có hành vi đặc biệt khi giá trị bên trái là tập hợp.

### Giá trị mặc định của tham số hàm và ý định người gọi

```powershell
function Show-Config {
    param([string]$Mode = 'development')

    [pscustomobject]@{
        Mode = $Mode
        Supplied = $PSBoundParameters.ContainsKey('Mode')
    }
}

Show-Config
Show-Config -Mode ''
Remove-Item Function:Show-Config
```

Lần đầu `Supplied` là `False` dù `Mode` có giá trị mặc định. Lần sau `Supplied` là `True` vì người gọi truyền tham số, dù chuỗi rỗng có thể không thỏa điều kiện nghiệp vụ. `$PSBoundParameters` giúp phân biệt “đã truyền tường minh” với “đang dùng mặc định”.

## 16. PowerShell: bắt buộc tham số và thông báo lỗi

Khi biến môi trường bắt buộc không được rỗng:

```powershell
$inputPath = $env:INPUT_FILE
if ([string]::IsNullOrWhiteSpace($inputPath)) {
    throw 'Cần cung cấp biến môi trường INPUT_FILE.'
}
Write-Output "Đã nhận đầu vào: $inputPath"
```

`throw` tạo lỗi kết thúc (*terminating error*) để tác vụ dừng hoặc để một `try/catch` xử lý. Nó tương đương về **ý định nghiệp vụ** với Bash `${var:?message}`, không giống về cú pháp hoặc toàn bộ ngữ nghĩa xử lý lỗi.

Trong hàm:

```powershell
function Show-RequiredPath {
    param(
        [Parameter(Mandatory = $true)]
        [ValidateNotNullOrEmpty()]
        [string]$InputPath
    )
    Write-Output "Nhận: $InputPath"
}

Show-RequiredPath -InputPath './input.csv'
Remove-Item Function:Show-RequiredPath
```

`Mandatory` có thể làm PowerShell hỏi người dùng khi thiếu tham số trong một số tình huống tương tác. Khi chạy CI/service, hãy truyền rõ đầu vào và xử lý lỗi ràng buộc; việc có tham số không đồng nghĩa file thực tế tồn tại, đúng định dạng hoặc đủ quyền truy cập.

Với điều kiện không chấp nhận whitespace, có thể dùng kiểm tra `IsNullOrWhiteSpace` trong phần thân hàm trước khi thực hiện bất kỳ thao tác có tác dụng phụ.

## 17. PowerShell: độ dài, cắt chuỗi và thay thế

PowerShell dùng `System.String` và phương thức .NET:

```powershell
$text = 'report-2026.csv'

Write-Output $text.Length
Write-Output $text.Substring(7, 4)       # 2026
Write-Output $text.Replace('-', '_')    # report_2026.csv
Write-Output $text.ToUpperInvariant()
```

**Độ dài `$text.Length` được đo bằng đơn vị mã UTF-16**, không nhất thiết là số Unicode code point hoặc số ký tự hiển thị. Bash `${#text}` có quy tắc liên quan locale khác; không giả định hai kết quả luôn bằng nhau với Unicode.

### `.Replace()` khác `-replace`

`.Replace(old, new)` thay **chuỗi literal**. Toán tử `-replace` dùng **regex**:

```powershell
$text = 'report  2026.csv'
Write-Output $text.Replace(' ', '_')    # report__2026.csv
Write-Output ($text -replace '\s+', '_') # report_2026.csv
```

Trong regex, `\s+` khớp một hoặc nhiều ký tự khoảng trắng; nó không tương đương việc thay dấu cách ASCII trong Bash `${v// /_}`.

PowerShell `-replace` thông thường không phân biệt hoa/thường theo mặc định; dùng `-creplace` khi cần phân biệt. Nếu dữ liệu người dùng là **chuỗi literal**, đừng đặt nó trực tiếp ở vị trí regex mà không escape; chọn `.Replace()` hoặc `[regex]::Escape(...)` theo nhu cầu.

### Kiểm tra độ dài trước khi cắt

```powershell
$code = 'ABC-2026-XYZ'
if ($code.Length -ge 3) {
    $tail = $code.Substring($code.Length - 3)
    Write-Output $tail
}
```

`Substring` sẽ ném lỗi nếu offset hoặc length vượt giới hạn; khác với một số cách cắt của Bash. Với emoji và Unicode kết hợp, cắt theo UTF-16 có thể chia đôi một đơn vị biểu diễn; dùng API Unicode phù hợp nếu cần giữ nguyên grapheme.

## 18. PowerShell: split, join, trim và đường dẫn

```powershell
$parts = 'alpha,beta,gamma' -split ','
Write-Output ($parts -join ' | ')

$raw = '  some value  '
Write-Output ('<' + $raw.Trim() + '>')
```

`-split` có quy tắc regex, khác với phương thức literal `.Split()` trong nhiều trường hợp. Khi delimiter chứa dấu `.`, `|` hoặc `?`, cần hiểu/escape regex đúng cách.

`Trim()` xóa khoảng trắng ở hai đầu chuỗi theo quy tắc .NET. Đừng dùng nếu khoảng trắng đầu/cuối có ý nghĩa nghiệp vụ, ví dụ giá trị văn bản cần giữ nguyên.

Đối với đường dẫn, ưu tiên API path:

```powershell
$path = Join-Path -Path './reports' -ChildPath 'report 2026.csv'
$leaf = Split-Path -Path $path -Leaf
$parent = Split-Path -Path $path -Parent

Write-Output "Tên file: $leaf"
Write-Output "Thư mục: $parent"
```

Trên Windows và Unix, dấu phân cách đường dẫn và cơ chế provider có thể khác. Các cmdlet thao tác file hỗ trợ `-LiteralPath` giúp tránh wildcard được diễn giải khi tên file chứa ký tự đặc biệt.

## 19. Bảng đối chiếu nhanh giữa Bash và PowerShell

| Mục tiêu | Bash | PowerShell |
|---|---|---|
| Fallback chỉ khi unset | `${v-default}` | Kiểm tra sự tồn tại/nguồn rồi dùng `if` |
| Fallback khi unset hoặc rỗng | `${v:-default}` | `IsNullOrEmpty` với `if` |
| Fallback khi null | Không có kiểu `$null` hoàn toàn tương đương | `$v ?? 'default'` (PS7+) |
| Gán mặc định khi unset/rỗng | `${v:=default}` | `if` + gán |
| Gán mặc định khi null | Khác mô hình | `$v ??= 'default'` (PS7+) |
| Yêu cầu không rỗng | `${v:?message}` | `throw`/validation |
| Độ dài | `${#v}` | `$v.Length` |
| Cắt chuỗi | `${v:offset:length}` | `$v.Substring(offset,length)` |
| Bỏ đuôi file theo pattern | `${v%pattern}` | Kiểm tra `EndsWith`, `Substring` hoặc API path |
| Thay theo Bash glob | `${v//pattern/repl}` | Không tương đương trực tiếp |
| Thay chuỗi literal | Cần lưu ý pattern Bash | `$v.Replace(old,new)` |
| Thay theo regex | Không phải parameter expansion cơ bản | `-replace` |
| Đổi case | `${v,,}` / `${v^^}` (Bash 4+) | `ToLowerInvariant` / `ToUpperInvariant` |

Dùng bảng để lựa chọn theo **ý định**, không cố chuyển đổi văn bản từng toán tử theo kiểu máy móc.

## 20. Bài thực hành Bash: kiểm tra ba trạng thái biến

Bài tập sau không thay đổi file hoặc profile; các biến được thao tác trong subshell:

```bash
(
  unset LP_REPORT_DIR
  LP_FORMAT=''

  report_dir=${LP_REPORT_DIR:-./reports}
  format_if_unset=${LP_FORMAT-text}
  format_if_empty=${LP_FORMAT:-text}

  printf 'report_dir=<%s>\n' "$report_dir"
  printf 'format-if-unset=<%s>\n' "$format_if_unset"
  printf 'format-if-empty=<%s>\n' "$format_if_empty"

  filename='report 2026.csv'
  stem=${filename%.csv}
  label=${stem// /_}
  printf 'label=<%s>\n' "$label"
)
```

Kết quả dự kiến:

```text
report_dir=<./reports>
format-if-unset=<>
format-if-empty=<text>
label=<report_2026>
```

Giải thích: `LP_REPORT_DIR` unset nên nhận mặc định; `LP_FORMAT` đã đặt nhưng rỗng, vì vậy `-` vẫn giữ rỗng còn `:-` chọn `text`.

Thử cơ chế biến bắt buộc trong **shell con**, tránh khiến shell đang làm việc kết thúc:

```bash
bash -c 'unset INPUT_FILE; : "${INPUT_FILE:?Thiếu INPUT_FILE}"'
child_status=$?
printf 'Bash con kết thúc với mã: %s\n' "$child_status"
```

Lệnh con được dự kiến báo thiếu `INPUT_FILE` và trả mã khác 0. Không cần có file đầu vào thật để thực hành lỗi này.

## 21. Bài thực hành PowerShell: fallback và xử lý tên đầu ra

Đoạn dưới dùng biến riêng của bài tập và không thay đổi môi trường hệ điều hành:

```powershell
$inputName = 'report 2026.csv'
$rawFormat = ''

if ([string]::IsNullOrEmpty($rawFormat)) {
    $format = 'text'
}
else {
    $format = $rawFormat
}

if ([string]::IsNullOrWhiteSpace($inputName)) {
    throw 'InputName không được rỗng.'
}

if ($inputName.EndsWith('.csv', [StringComparison]::OrdinalIgnoreCase)) {
    $stem = $inputName.Substring(0, $inputName.Length - 4)
}
else {
    $stem = $inputName
}

$label = $stem.Replace(' ', '_')
Write-Output "Format: $format"
Write-Output "Label: $label"
```

Kết quả dự kiến:

```text
Format: text
Label: report_2026
```

Đây là **biến đổi nhãn dạng chuỗi**, không phải việc đổi tên file thật. Nếu ứng dụng sẽ tạo file dựa vào nhãn, phải xác thực đường dẫn, quyền và quy tắc tên file của hệ điều hành trước khi ghi.

## 22. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân nên kiểm tra | Hướng xử lý |
|---|---|---|
| Biến rỗng không dùng mặc định | Chọn `-` thay vì `:-` | Xác định chính sách unset/empty |
| Biến bị sửa ngoài ý muốn | Dùng `:=` thay vì `:-` | Dùng biến kết quả riêng nếu chỉ muốn fallback |
| Script dừng vì thiếu biến | `:?` hoặc `set -u` | Kiểm tra trạng thái, thông báo và vị trí mở rộng |
| Chuỗi toàn dấu cách được chấp nhận | `:-` không tự trim whitespace | Thêm validation theo nghiệp vụ |
| Lấy ba ký tự cuối thất bại | Nhầm `${v: -3}` với `${v:-3}` | Thêm dấu cách hoặc dùng `${v:(-3)}` |
| Bỏ hậu tố bị cắt quá nhiều | Nhầm `%`/`%%` hoặc pattern quá rộng | Thử trên dữ liệu giả lập |
| Pattern từ regex không khớp trong Bash | Parameter expansion dùng glob | Viết lại pattern theo đúng ngữ pháp |
| Tên file có dấu cách bị tách | Thiếu quote sau mở rộng | Dùng `"$var"` và mảng |
| PowerShell `??` giữ giá trị rỗng | Toán tử xét null, không xét empty | Dùng `IsNullOrEmpty` |
| PowerShell 5.1 lỗi cú pháp `??` | Toán tử chỉ có trong 7+ | Dùng `if` tương thích |
| `Substring` ném ngoại lệ | Vị trí/độ dài không hợp lệ | Kiểm tra `Length` trước |
| Độ dài chuỗi Unicode khác nhau | Bash locale khác UTF-16 của .NET | Xác định đơn vị đo |
| Đường dẫn mặc định trỏ nhầm nơi | Working directory khác terminal/CI | Dùng thư mục gốc xác định rõ |
| Đầu vào bị phân tích thành lệnh | Ghép chuỗi rồi gọi `eval`/`Invoke-Expression` | Truyền dữ liệu như từng đối số |

Chẩn đoán theo trình tự: **biến unset hay rỗng → chính sách fallback/required → toán tử có tác dụng phụ không → shell và phiên bản nào → chuỗi kết quả → quoting và chương trình nhận đối số → trạng thái kết thúc**.

## 23. Nguyên tắc viết script an toàn và dễ kiểm tra

1. **Xác định chính sách cho ba ca unset/empty/nonempty.** Bổ sung ca whitespace nếu ứng dụng không chấp nhận chuỗi toàn dấu cách.
2. **Không lạm dụng phép gán mặc định có tác dụng phụ.** Bash `:-` trả giá trị, còn `:=` có thể sửa biến; đừng dùng lẫn.
3. **Báo lỗi rõ trước khi thao tác tài nguyên.** Kiểm tra chuỗi bắt buộc rồi kiểm tra file tồn tại, loại file và quyền truy cập trước khi ghi/xóa/di chuyển.
4. **Giữ ranh giới đối số.** Với Bash, quote biến hoặc dùng mảng; với PowerShell, dùng tham số có tên và API phù hợp.
5. **Phân biệt glob với regex và literal replacement.** Những cơ chế này có ngữ nghĩa khác nhau ngay cả khi biểu thức trông tương tự.
6. **Dùng API path khi cần đa nền tảng.** Một phép cắt chuỗi theo dấu `/` không phải trình phân tích mọi loại đường dẫn.
7. **Không đưa secret vào default hiển thị trong log.** Tránh bật `set -x` khi xử lý khóa truy cập; giảm ghi log đối số nhạy cảm.
8. **Đừng đánh giá lại dữ liệu thành mã lệnh.** Không dùng `eval` hoặc `Invoke-Expression` để xử lý giá trị mặc định, đường dẫn hay chuỗi người dùng.
9. **Kiểm tra phiên bản.** Bash `,,`/`^^` yêu cầu Bash 4+; PowerShell `??`/`??=` yêu cầu PowerShell 7+.
10. **Kiểm thử bằng dữ liệu biên.** Dùng chuỗi rỗng, khoảng trắng, tên file có dấu cách, ký tự wildcard, Unicode, hậu tố thiếu và offset không hợp lệ.

## 24. Câu hỏi tự kiểm tra

1. `${x-default}` và `${x:-default}` khác nhau thế nào khi `x=''`?
2. Khi nào dùng `${x:=default}` thay vì `${x:-default}`?
3. `${x?Thiếu}` và `${x:?Thiếu}` khác nhau ở tình huống nào?
4. `${x:+word}` trả gì nếu `x='0'`? Vì sao?
5. Vì sao `set -u` chưa thay thế kiểm tra biến rỗng?
6. `${v: -3}` khác `${v:-3}` ở điểm nào?
7. Với `v='a:b:c'`, `${v#*:}` và `${v##*:}` trả gì?
8. `${filename%.csv}` dùng glob hay regex? Nếu không có hậu tố `.csv` thì sao?
9. `${text// /_}` có tự thay tab và khoảng trắng Unicode không?
10. Vì sao phải quote tên file sau khi dùng parameter expansion?
11. `$v ?? 'fallback'` trong PowerShell 7 có fallback khi `$v=''` không?
12. Làm sao viết fallback cho null/rỗng tương thích Windows PowerShell 5.1?
13. `$PSBoundParameters.ContainsKey('Mode')` cho biết điều gì ngoài việc đọc `$Mode`?
14. `.Replace(' ', '_')` và `-replace '\s+', '_'` khác nhau ở đâu?
15. `${#text}` của Bash và `$text.Length` của .NET có luôn đếm cùng đơn vị không?
16. Vì sao cần tránh `eval` và `Invoke-Expression` khi có dữ liệu chưa tin cậy?

**Gợi ý đáp án:** (1) dạng `-` giữ rỗng, `:-` chọn default; (2) khi muốn sửa chính biến; (3) với rỗng, `:?` báo lỗi còn `?` chấp nhận; (4) trả `word` vì khác rỗng; (5) `set -u` chủ yếu kiểm tra unset; (6) cắt ba ký tự cuối so với fallback; (7) `b:c` và `c`; (8) glob, không khớp thì giữ nguyên; (9) không, chỉ thay dấu cách ASCII; (10) tránh word splitting/globbing; (11) không, chỉ xét null; (12) `if` với `IsNullOrEmpty`; (13) người gọi có cung cấp tham số tường minh hay không; (14) thay literal so với regex; (15) không, Bash phụ thuộc locale còn .NET dùng đơn vị UTF-16; (16) có nguy cơ biến dữ liệu thành mã thực thi.

**Ghi nhớ:** giá trị mặc định, yêu cầu bắt buộc và thao tác chuỗi đều bắt đầu từ việc xác định **đúng trạng thái biến, đúng toán tử, đúng ngôn ngữ pattern và đúng ranh giới đối số**. Khi hiểu sự khác nhau giữa mở rộng của Bash và biểu thức của PowerShell, bạn có thể viết script ngắn gọn nhưng vẫn đáng tin cậy, dễ debug và an toàn trong môi trường tự động hóa.
