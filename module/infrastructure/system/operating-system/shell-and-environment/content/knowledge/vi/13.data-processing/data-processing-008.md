# Đọc tệp theo luồng thay vì tải toàn bộ vào bộ nhớ

Một tệp log có vài trăm dòng có thể được đọc hết vào một biến hoặc mảng mà không gây khó khăn. Nhưng khi cùng chương trình phải xử lý **hàng chục gigabyte log, tệp CSV nhiều triệu bản ghi hoặc dữ liệu được ghi liên tục**, việc tải toàn bộ nội dung vào RAM có thể làm tiến trình tiêu thụ bộ nhớ quá lớn, chậm do cấp phát và thậm chí bị hệ điều hành kết thúc.

Trong chương **Xử lý dữ liệu** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này hướng dẫn cách **đọc tệp theo luồng (streaming)**: lấy từng dòng hoặc từng khối dữ liệu, xử lý rồi giải phóng phần không còn cần thiết. Trọng tâm là Bash/POSIX shell, các tiện ích dòng lệnh, PowerShell, pipeline và mã thoát, để tự động hóa công việc trên máy cá nhân, máy chủ hoặc CI/CD một cách **an toàn, có thể kiểm tra**.

> **Tư tưởng chính:** Đọc theo luồng không nhất thiết có nghĩa “không dùng bộ nhớ”. Nó có nghĩa **không giữ toàn bộ nội dung tệp trong bộ nhớ cùng lúc**. Lượng bộ nhớ thực tế còn phụ thuộc kích thước bản ghi, bộ đệm, cách ứng dụng xử lý dữ liệu và những bước tiếp theo trong pipeline.

## 1. Hai mô hình xử lý: nạp hết hay đọc dần

Giả sử tệp `events.log` chứa hàng triệu dòng:

```text
2026-12-01 INFO  Job started
2026-12-01 ERROR Missing configuration
2026-12-01 INFO  Job finished
...
```

Có hai chiến lược:

```text
NẠP TOÀN BỘ                       ĐỌC THEO LUỒNG

events.log                         events.log
    |                                  |
    v                                  v
[Đọc hết vào RAM]                 [Đọc một dòng/khối]
    |                                  |
    v                                  v
[Mảng/chuỗi lớn]                   [Xử lý ngay]
    |                                  |
    v                                  v
[Xử lý rồi ghi]                   [Ghi/đếm/lọc kết quả]
                                       |
                                       v
                                [Đọc dòng/khối tiếp]
```

| Tiêu chí | Nạp toàn bộ | Đọc theo luồng |
| --- | --- | --- |
| Bộ nhớ theo kích thước tệp | Thường tăng theo tổng dữ liệu `N` | Có thể gần với kích thước dòng/khối tối đa |
| Độ trễ trước kết quả đầu tiên | Phải đọc xong tệp trước khi xử lý | Có thể xử lý ngay khi nhận được dữ liệu |
| Khả năng xử lý tệp rất lớn | Bị giới hạn bởi bộ nhớ và cấu trúc dữ liệu | Phù hợp hơn nếu thuật toán xử lý tăng dần |
| Truy cập ngẫu nhiên nhiều lần | Thuận tiện | Khó hơn; có thể cần chỉ mục/file tạm |
| Tính đơn giản khi tính toán toàn cục | Có thể dễ viết | Có thể phải duy trì trạng thái hoặc nhiều lượt |
| Đọc file đang được ghi liên tục | Không phù hợp nếu cố “đọc hết” một luồng vô hạn | Có thể dùng công cụ theo dõi và xử lý dần |

Với một thuật toán chỉ cần một biến đếm và một dòng hiện tại, bộ nhớ bổ sung có thể gần **`O(L)`**, trong đó `L` là độ dài dòng lớn nhất, thay vì `O(N)` với `N` là tổng kích thước tệp. Với xử lý theo khối kích thước `B`, bộ nhớ đọc có thể gần `O(B)`, **nhưng chưa tính dữ liệu tích lũy bởi ứng dụng**.

### 1.1. Streaming không làm mất chi phí đọc dữ liệu

Để duyệt hết tệp, cả hai chiến lược thông thường vẫn phải đọc lượng dữ liệu gần `N`. Streaming chủ yếu giúp **giảm bộ nhớ đỉnh**, có thể bắt đầu xử lý sớm và kết nối nhiều chương trình bằng pipe.

Không nên tuyên bố streaming luôn nhanh hơn. Hiệu năng phụ thuộc filesystem, kích thước buffer, số lần gọi hệ thống, thuật toán, khả năng xử lý song song và hiệu quả của công cụ. Đọc từng byte bằng hàng triệu thao tác nhỏ có thể **chậm hơn** đọc theo các khối hợp lý.

## 2. Pipeline Unix vốn là một dạng xử lý luồng

Các tiện ích như `grep`, `sed`, `awk`, `head` và `wc` có thể đọc từ stdin hoặc tệp mà không yêu cầu shell giữ toàn bộ dữ liệu trong một biến.

Ví dụ:

```bash
grep ' ERROR ' ./events.log | wc -l
```

Mô hình thường là:

```text
events.log --> grep lọc theo dòng --> pipe --> wc -l đếm --> terminal
```

- `grep` đọc dữ liệu từ tệp theo cơ chế của chương trình và xuất những dòng phù hợp.
- Pipe chuyển dữ liệu sang `wc -l` mà không cần một file trung gian.
- `wc -l` đếm các ký tự newline được nhận, thay vì giữ mọi dòng trong RAM.
- Bash chỉ điều phối các tiến trình và kết nối luồng; **không phải Bash tự nạp hết tệp**.

Ví dụ đơn giản xử lý trực tiếp một tệp không cần `cat` trung gian:

```bash
awk '/ ERROR / { count++ } END { print count+0 }' ./events.log
```

`awk` thường xử lý từng record, rồi giữ **một biến đếm**. Đây là dạng streaming có trạng thái nhỏ. Ngược lại, nếu chương trình `awk` tự lưu tất cả dòng vào một mảng thì lượng bộ nhớ lại có thể tăng theo tệp.

### 2.1. Ở đâu có thể mất lợi ích streaming?

Một pipeline chỉ thật sự dùng bộ nhớ có kiểm soát nếu **mọi bước** đều dùng bộ nhớ có kiểm soát. Ví dụ:

```bash
grep ' ERROR ' ./events.log | sort | uniq -c
```

`sort` phải xử lý thứ tự của nhiều bản ghi. Các triển khai như GNU `sort` có thể dùng bộ nhớ và tệp tạm để sắp xếp ngoài RAM (*external sort*), nhưng không phải stage streaming một lượt với trạng thái cố định như `wc -l`. Nếu dữ liệu rất lớn, cần xét bộ nhớ, không gian tệp tạm và tùy chọn công cụ.

`uniq -c` chỉ đếm các nhóm **dòng bằng nhau nằm kề nhau**, vì vậy thường được kết hợp với `sort` khi muốn đếm toàn bộ các giá trị giống nhau. Không thể bỏ `sort` một cách tùy tiện mà vẫn giữ đúng ý nghĩa thống kê trên dữ liệu không được nhóm trước.

## 3. Bash: vòng lặp đọc từng dòng đúng cách

Mẫu phổ biến để đọc văn bản **theo từng dòng** trong Bash:

```bash
#!/usr/bin/env bash

input_file=${1:-./events.log}

if [[ ! -f "$input_file" || ! -r "$input_file" ]]; then
  printf 'ERROR: input file not readable: %s\n' "$input_file" >&2
  exit 2
fi

while IFS= read -r line || [[ -n "$line" ]]; do
  printf 'Read: %s\n' "$line"
done < "$input_file"
```

Từng thành phần:

| Cú pháp | Tác dụng |
| --- | --- |
| `while ...; do ... done` | Xử lý từng lần đọc |
| `IFS=` | Không để `read` tự bỏ khoảng trắng đầu/cuối của dòng |
| `read -r line` | Không coi dấu backslash trong dữ liệu là escape theo cơ chế mặc định của `read` |
| `|| [[ -n "$line" ]]` | Xử lý **dòng cuối có nội dung nhưng không kết thúc bằng newline** |
| `done < "$input_file"` | Chuyển tệp vào stdin của vòng lặp, không phải nạp tệp vào biến lớn |
| `"$line"` | Giữ nội dung dòng là một đối số khi sử dụng |

Với một tệp:

```text
  first line
C:\logs\file.txt
last line without newline
```

`IFS= read -r` giúp giữ **hai khoảng trắng đầu dòng** và dấu `\` trong đường dẫn giống dữ liệu gốc (ngoại trừ dấu newline cuối dòng không được giữ trong biến).

### 3.1. Vì sao cần vế `|| [[ -n "$line" ]]`?

`read` có thể trả trạng thái khác `0` khi gặp EOF trước một dấu newline. Nếu **dòng cuối có nội dung nhưng không có newline**, vế phụ vẫn cho phép vòng lặp xử lý giá trị `line` vừa đọc.

```bash
while IFS= read -r line || [[ -n "$line" ]]; do
  printf '<%s>\n' "$line"
done < "$input_file"
```

Nếu kết thúc file ngay sau một newline, vòng lặp dừng khi `read` không còn dữ liệu. Cách viết trên không tự thêm một dòng trống giả ở EOF.

**Lưu ý:** Nó đọc theo **dòng phân tách bằng newline**, không phải theo record CSV/JSON đầy đủ hay khối byte nhị phân. Một dòng cực lớn vẫn đòi hỏi biến `line` đủ lớn để chứa dòng đó.

### 3.2. Đừng bỏ các dấu nháy quanh đường dẫn

```bash
# Đúng:
done < "$input_file"
```

Việc quote rất quan trọng nếu đường dẫn có khoảng trắng hoặc ký tự đặc biệt. Tương tự, khi dùng biến chứa dòng vào chương trình:

```bash
printf '%s\n' "$line"
```

`printf '%s\n' "$line"` ít gây bất ngờ hơn dùng `echo "$line"` trong dữ liệu có dấu `-n` hoặc backslash, vì hành vi `echo` có thể khác giữa các shell.

## 4. Đọc từng dòng nhưng không cần in lại toàn bộ

Không phải bài toán nào cũng cần lưu từng dòng. Ví dụ kiểm đếm log:

```bash
#!/usr/bin/env bash

input_file=${1:-./events.log}
total=0
errors=0

if [[ ! -r "$input_file" || ! -f "$input_file" ]]; then
  printf 'ERROR: cannot read %s\n' "$input_file" >&2
  exit 2
fi

while IFS= read -r line || [[ -n "$line" ]]; do
  ((total += 1))

  case "$line" in
    *' ERROR '*) ((errors += 1)) ;;
  esac
done < "$input_file"

printf 'Total records: %d\n' "$total"
printf 'Error records: %d\n' "$errors"
```

Biến `line` được thay ở mỗi lượt; script chỉ giữ **hai bộ đếm**, không giữ mảng của toàn tệp.

### 4.1. Bẫy `set -e` với toán tử số học

Trong Bash, lệnh số học `(( expression ))` có trạng thái thành công khi biểu thức có giá trị **khác 0**, và thất bại khi kết quả là **0**. Vì vậy, mẫu:

```bash
# Cẩn trọng khi dùng cùng set -e:
# ((count++))
```

có thể trả mã khác `0` ở lần đầu khi giá trị cũ của `count` là `0`. Với `set -e` và ngữ cảnh phù hợp, script có thể dừng ngoài ý muốn.

Dùng `((count += 1))` như ví dụ nếu biến đã khởi tạo không âm, hoặc dùng phép gán `count=$((count + 1))` để tránh nhầm trạng thái phép tăng với lỗi của ứng dụng.

### 4.2. Kết quả đếm phụ thuộc định nghĩa “dòng”

Các công cụ có thể có quy tắc khác nhau:

- `wc -l` đếm **ký tự newline**, vì vậy dòng cuối không có newline có thể khiến số đếm nhỏ hơn số record bạn nhìn thấy.
- Vòng `read` với vế xử lý dòng cuối chưa có newline có thể đếm dòng đó.
- Một tệp có newline rỗng, CRLF hoặc dữ liệu nhị phân cần quy tắc xác định rõ.

Vì vậy, “số dòng” phải được hiểu theo **hợp đồng dữ liệu**, không chỉ tên biến `total`.

## 5. Vì sao `cat file | while read` có thể làm mất bộ đếm?

Cú pháp sau nhìn hợp lý:

```bash
count=0
cat ./events.log | while IFS= read -r line; do
  ((count += 1))
done

printf 'count=%s\n' "$count"
```

Trong Bash thông thường, từng stage của pipeline chạy trong **môi trường thực thi riêng** (thường là subshell). Do đó, phép tăng `count` xảy ra trong stage `while`, nhưng **biến ở shell cha không thay đổi**. Kết quả cuối có thể vẫn là `0` dù vòng lặp đã đọc nhiều dòng. Bash có tùy chọn `lastpipe` và điều kiện job control ảnh hưởng chi tiết này, vì vậy **không nên viết script phụ thuộc vào một cấu hình tình cờ**.

Mẫu dễ dự đoán hơn khi tệp đã tồn tại:

```bash
count=0

while IFS= read -r line || [[ -n "$line" ]]; do
  ((count += 1))
done < ./events.log

printf 'count=%s\n' "$count"
```

`done < file` chuyển stdin của cả vòng lặp vào file. Vòng `while` chạy trong ngữ cảnh hiện tại của script Bash, nên biến `count` vẫn dùng được sau vòng lặp.

### 5.1. Khi nguồn là một chương trình chứ không phải file

Đôi khi bạn nhận dữ liệu từ chương trình khác:

```bash
# Minh họa streaming qua pipeline, nhưng biến trong while không được
# giả định là còn tồn tại ở shell cha.
grep ' ERROR ' ./events.log |
while IFS= read -r line; do
  printf 'Matched: %s\n' "$line"
done
```

Điều này vẫn là một cách **streaming** hợp lý nếu mục tiêu chỉ là phát ra kết quả và không cần dùng trạng thái của vòng `while` sau pipeline. Nó không đòi hỏi Bash giữ toàn bộ stdout từ `grep` trong bộ nhớ.

Một mẫu Bash khác là **process substitution**:

```bash
matched=0
while IFS= read -r line; do
  ((matched += 1))
done < <(grep ' ERROR ' ./events.log)

printf 'matched=%d\n' "$matched"
```

Mẫu này giữ `matched` trong shell đang chạy vòng lặp, **nhưng có giới hạn quan trọng**: mã thoát của `grep` bên trong `<(...)` **không tự trở thành trạng thái** của câu `while`. Nếu `grep` không đọc được tệp, script có thể trả một số đếm mà không nhận ra lỗi nguồn. Khi yêu cầu phải phát hiện lỗi upstream, cần thiết kế riêng cách thu mã, hoặc dùng pipeline có `pipefail` và xử lý kết quả trực tiếp.

## 6. Đọc qua file descriptor riêng trong Bash

Thông thường `while ... done < "$file"` là đủ. Khi một script cần đồng thời đọc **nhiều nguồn**, có thể mở một file descriptor riêng (đặc tính của Bash):

```bash
#!/usr/bin/env bash

input_file=${1:-./events.log}

# Bash cấp phát descriptor còn trống và lưu số descriptor vào biến fd.
if ! exec {fd}< "$input_file"; then
  printf 'ERROR: cannot open %s\n' "$input_file" >&2
  exit 2
fi

count=0
while IFS= read -r -u "$fd" line || [[ -n "$line" ]]; do
  ((count += 1))
done

exec {fd}<&-
printf 'read %d lines\n' "$count"
```

`read -u "$fd"` đọc từ descriptor được mở, thay vì stdin mặc định. `exec {fd}<&-` đóng descriptor sau khi sử dụng.

**Không áp dụng nguyên xi cho POSIX `sh`:** dạng cấp phát descriptor động `{fd}` và `read -u` là tính năng của Bash. Với nhiều file không quá phức tạp, hai vòng `while ... done < file` riêng có thể dễ đọc hơn quản lý descriptor.

### 6.1. Cách dùng descriptor không làm thay đổi kích thước record

Ngay cả khi đọc qua một descriptor khác, `read` vẫn tạo một biến chứa **nguyên dòng hiện tại**. Đối với dữ liệu không có newline hàng trăm megabyte, đây chưa phải mô hình bộ nhớ được khống chế chặt theo kích thước khối.

## 7. POSIX `sh`: đọc dòng mà không cần tính năng Bash

Nếu phải hỗ trợ `/bin/sh` (không chỉ Bash), có thể dùng:

```sh
#!/bin/sh

input_file=${1:-./events.log}

if [ ! -f "$input_file" ] || [ ! -r "$input_file" ]; then
  printf 'ERROR: input not readable: %s\n' "$input_file" >&2
  exit 2
fi

count=0

while IFS= read -r line || [ -n "$line" ]; do
  count=$((count + 1))
done < "$input_file"

printf 'Read records: %s\n' "$count"
```

Các điểm chính:

- `IFS= read -r` giữ nguyên dấu cách quan trọng và backslash trong dữ liệu.
- `[ -n "$line" ]` xử lý dòng cuối thiếu newline, theo cú pháp kiểm tra POSIX.
- `done < "$input_file"` giúp tránh bẫy biến trong vòng lặp thuộc một stage của pipeline.
- `count=$((count + 1))` là phép gán số học, không dùng `(( ... ))` vốn là lệnh số học Bash/Ksh đặc thù.
- Không dùng `[[ ... ]]`, `read -d`, `read -u` hay `PIPESTATUS` khi mục tiêu là POSIX `sh`.

**Giới hạn:** Shell có thể không phù hợp để thao tác phức tạp trên từng byte hoặc tệp chứa nhiều dữ liệu nhị phân. Đọc line-based hợp nhất với dữ liệu văn bản hợp lệ trong encoding dự kiến.

## 8. Dùng công cụ streaming thay vòng lặp Bash khi có thể

Mỗi lần lặp trong Bash có chi phí diễn giải lệnh. Nếu bài toán là **lọc, chọn trường hoặc tổng hợp**, các tiện ích được viết bằng ngôn ngữ biên dịch thường tiện và hiệu quả hơn.

### 8.1. `grep` lọc trực tiếp từ file

```bash
grep ' ERROR ' ./events.log
```

Nó thường xử lý dữ liệu dần, in những dòng khớp, không cần shell nạp mọi dòng vào mảng. Khi nối qua pipeline:

```bash
grep ' ERROR ' ./events.log | wc -l
```

hãy nhớ `grep` thường trả `1` khi không có dòng nào khớp. Nếu Bash bật `pipefail`, toàn pipeline có thể nhận trạng thái `1` dù kết quả đếm `0` là bình thường. Cần hiểu chính sách lỗi của chương trình, không tắt `pipefail` một cách máy móc.

### 8.2. `awk` đếm và xử lý record trong một lượt

```bash
awk '/ ERROR / { error_count++ }
     END { printf "Errors: %d\n", error_count+0 }' ./events.log
```

`awk` đọc từng record và giữ một biến đếm. Với xử lý tách trường đơn giản:

```bash
awk '{ print $1, $2 }' ./events.log
```

Ở lớp shell, chương trình nhận một biểu thức `awk` cố định và một tên file. Trong `awk`, `$1` và `$2` là **trường của dòng hiện tại**, không phải biến Bash. Cách tách trường mặc định của `awk` dựa trên whitespace và **không đủ để parse CSV có quoting**.

### 8.3. `sed` và `cut`

```bash
# Chỉ in các dòng có nhãn ERROR rồi bỏ phần tiền tố minh họa:
sed -n '/ ERROR /p' ./events.log

# Trích một trường từ dữ liệu TSV:
cut -f 2 ./metrics.tsv
```

`cut -f 2` phù hợp khi dữ liệu thực sự dùng tab làm delimiter và không có yêu cầu escape/phân tích record phức tạp. Nó không biết rằng một dấu tab có thể nằm bên trong một trường được quote theo quy ước khác.

### 8.4. `wc -l` không giữ toàn tệp, nhưng cách đếm có quy tắc riêng

```bash
wc -l < ./events.log
```

`wc -l` đếm ký tự newline trong luồng đầu vào. Nó có thể xử lý một file lớn với bộ nhớ nhỏ, nhưng **không nhất thiết đếm dòng cuối thiếu newline như một record**. Nếu hợp đồng bài toán là đếm bản ghi được ngăn bởi newline với record cuối được phép thiếu dấu kết thúc, hãy chọn phương pháp phù hợp thay vì chỉ tin tên lệnh.

## 9. PowerShell: `Get-Content` không giống `Get-Content -Raw`

Trong PowerShell, `Get-Content` có thể phát từng dòng ra pipeline, trong khi `-Raw` tạo một chuỗi lớn chứa toàn bộ văn bản của tệp.

```powershell
# Đọc và xử lý từng dòng:
Get-Content -LiteralPath '.\events.log' |
    ForEach-Object {
        if ($_ -like '* ERROR *') {
            Write-Output $_
        }
    }

# Cẩn trọng với file lớn: giữ toàn bộ vào một chuỗi.
$allText = Get-Content -LiteralPath '.\events.log' -Raw
```

`ForEach-Object` nhận đối tượng dòng hiện tại bằng `$_`, cho phép lọc hoặc biến đổi dần. Ngược lại, `-Raw` thường có RAM tăng theo kích thước văn bản đã giải mã.

Một bẫy khác là **gom kết quả pipeline vào mảng**:

```powershell
# Có thể chiếm RAM lớn do giữ tất cả dòng:
$allLines = @(Get-Content -LiteralPath '.\events.log')

# Thu thống kê gọn hơn:
$stats = Get-Content -LiteralPath '.\events.log' |
    Where-Object { $_ -like '* ERROR *' } |
    Measure-Object

Write-Output ("Matching lines: {0}" -f $stats.Count)
```

`Measure-Object` nhận dần các dòng khớp rồi tạo đối tượng thống kê; không phải giữ mọi dòng. **Tính streaming của bước đọc không bảo đảm mọi stage sau đó cũng dùng RAM thấp**: `Sort-Object`, `Group-Object` hoặc phép gán vào mảng lớn có thể cần gom dữ liệu.

### 9.1. Chú ý encoding

`Get-Content` giải mã byte thành ký tự. PowerShell 7 và Windows PowerShell 5.1 có **khác biệt về mặc định encoding** cho tệp không có BOM. Khi biết chắc file UTF-8, có thể chỉ định:

```powershell
Get-Content -LiteralPath '.\events.log' -Encoding UTF8 |
    ForEach-Object { $_ }
```

Đừng coi đây là giải pháp chung cho mọi tệp: nếu file dùng encoding khác, phải biết encoding thực tế để tránh biến dạng dữ liệu.

## 10. `Get-Content -ReadCount`: đọc theo nhóm để cân bằng overhead

Trong PowerShell, `-ReadCount` chỉ định số dòng được đọc thành một nhóm trước khi chuyển xuống pipeline. Theo mặc định, xử lý từng dòng rất dễ hiểu nhưng có thể tạo nhiều lần gọi xử lý PowerShell.

```powershell
$total = 0
$errors = 0

Get-Content -LiteralPath '.\events.log' -ReadCount 500 -Encoding UTF8 |
    ForEach-Object {
        # Mỗi nhóm chứa các dòng từ Get-Content.
        foreach ($line in $_) {
            $total++
            if ($line -like '* ERROR *') {
                $errors++
            }
        }
    }

Write-Output ("Total={0}; Errors={1}" -f $total, $errors)
```

Giá trị `500` chỉ là ví dụ để bắt đầu thử nghiệm. Nhóm lớn có thể giảm overhead pipeline nhưng đồng thời yêu cầu nhiều bộ nhớ hơn, nhất là khi có dòng rất dài.

| Cách dùng | Tính chất | Hệ quả |
| --- | --- | --- |
| `Get-Content path` | Phát dòng vào pipeline | Dễ lọc và biến đổi tăng dần |
| `Get-Content -ReadCount 500` | Chia thành nhóm 500 dòng | Cân bằng kích thước nhóm và overhead |
| `Get-Content -ReadCount 0` | Đọc tất cả dòng thành một nhóm | Không phù hợp khi mục tiêu tránh giữ file lớn |
| `Get-Content -Raw` | Một chuỗi chứa toàn bộ file | Cần RAM tỷ lệ với nội dung |
| `@(Get-Content path)` | Thu mọi kết quả vào mảng | Bước thu kết quả có thể tiêu tốn nhiều RAM |

Không có kích thước nhóm “đúng” cho mọi trường hợp. Cần đo với phiên bản PowerShell, loại ổ đĩa, encoding và dữ liệu thật.

## 11. .NET `StreamReader` và `File.ReadLines`

Khi cần quản lý rõ thời điểm mở/đóng tệp hoặc tránh overhead xử lý quá nhiều đối tượng pipeline, PowerShell có thể dùng `System.IO.StreamReader` của .NET.

```powershell
$inputPath = '.\events.log'

if (-not (Test-Path -LiteralPath $inputPath -PathType Leaf)) {
    throw "File not found: $inputPath"
}

$reader = [System.IO.StreamReader]::new($inputPath)
$total = 0
$errors = 0

try {
    while ($null -ne ($line = $reader.ReadLine())) {
        $total++
        if ($line.Contains(' ERROR ')) {
            $errors++
        }
    }
}
finally {
    $reader.Dispose()
}

Write-Output ("Total={0}; Errors={1}" -f $total, $errors)
```

`ReadLine()` trả một chuỗi không có newline, hoặc `$null` khi EOF. **Dòng rỗng** trả `''`, khác `$null`, nên điều kiện trên không bỏ qua dòng trống. `finally` giải phóng handle ngay cả khi xử lý giữa chừng thất bại.

`StreamReader` giải mã dữ liệu byte thành văn bản. Nếu cần encoding cụ thể:

```powershell
$utf8 = [System.Text.Encoding]::UTF8
$reader = [System.IO.StreamReader]::new($inputPath, $utf8)

try {
    while ($null -ne ($line = $reader.ReadLine())) {
        if ($line.Contains(' ERROR ')) {
            Write-Output $line
        }
    }
}
finally {
    $reader.Dispose()
}
```

Ví dụ chỉ phát những dòng khớp, không giữ toàn file. Tuy nhiên, **nếu downstream gom mọi dòng phát ra thành mảng, lợi ích bộ nhớ có thể mất**.

### 11.1. `ReadLines` là lazy, `ReadAllLines` là eager

```powershell
$count = 0

foreach ($line in [System.IO.File]::ReadLines('.\events.log')) {
    if ($line.Contains(' ERROR ')) {
        $count++
    }
}

Write-Output ("Error count: {0}" -f $count)
```

`File.ReadLines` trả một enumerable đọc dần khi vòng lặp duyệt qua. Ngược lại, `File.ReadAllLines` tạo **một mảng dòng đầy đủ** trước khi trả kết quả.

Cần phân biệt **`foreach` trên một lazy enumerable .NET** với `foreach` trên một mảng đã được tạo bằng `@(Get-Content ...)`. Cú pháp vòng lặp trông giống nhau, nhưng **nguồn dữ liệu đã được gom hay chưa** mới quyết định mức RAM.

## 12. Khi file là dữ liệu nhị phân: đọc theo khối byte

`read` trong Bash và `Get-Content` trong PowerShell thuận tiện cho **văn bản có ngắt dòng**. Nhưng một archive, ảnh, file nén hoặc giao thức nhị phân có thể chứa byte NUL và newline tùy ý. Nếu cứ đọc theo dòng, chương trình có thể giữ một bản ghi khổng lồ hoặc **làm thay đổi ý nghĩa byte** qua quá trình giải mã.

Khi cần xử lý byte chính xác, hãy dùng một API đọc **khối cố định**. Ví dụ PowerShell/.NET, chỉ đọc và đếm byte, không thay đổi file:

```powershell
$path = '.\archive.bin'

$stream = [System.IO.File]::OpenRead($path)
[byte[]] $buffer = [byte[]]::new(65536)
[long] $totalBytes = 0

try {
    while (($count = $stream.Read($buffer, 0, $buffer.Length)) -gt 0) {
        $totalBytes += $count
        # Chỉ $count byte đầu của $buffer là dữ liệu mới đọc.
    }
}
finally {
    $stream.Dispose()
}

Write-Output ("Total bytes read: {0}" -f $totalBytes)
```

Giải thích:

- `buffer` có kích thước cố định **65.536 byte (64 KiB)**; không tăng theo dung lượng file.
- Một lượt `Read` có thể trả **ít hơn** chiều dài buffer ngay cả khi chưa EOF. Phải lặp tiếp đến khi `Read` trả `0`.
- Khi xử lý chunk vừa đọc, chỉ dùng **`count` byte đầu tiên**; phần sau của buffer có thể còn dữ liệu từ lần đọc trước.
- Nếu định dạng dữ liệu có record **vắt qua hai chunk**, phải giữ phần record chưa hoàn chỉnh và nối với chunk sau.
- `finally` đóng file dù bước xử lý thất bại.

Ví dụ đếm byte này chủ yếu minh họa API streaming. Nếu chỉ muốn **kích thước file**, đọc metadata `(Get-Item -LiteralPath $path).Length` thường thích hợp hơn đọc hết file để đếm.

### 12.1. Bash và byte NUL

Bash không biểu diễn được byte NUL bên trong một biến chuỗi shell theo cách bảo toàn dữ liệu nhị phân. Vì vậy, tránh mẫu `data=$(cat archive.bin)` hoặc xử lý file nhị phân bằng `while read` rồi ghi lại. Để copy nguyên byte, dùng công cụ hoặc API nhị phân phù hợp, ví dụ `cp` khi mục tiêu chỉ là sao chép file.

Khi cần tự parse một giao thức nhị phân, dùng môi trường lập trình có **byte buffer** và thư viện định dạng rõ ràng, không cố gắng chuyển mọi byte thành một “dòng” văn bản.

## 13. Streaming theo dòng chỉ đúng khi **định dạng dữ liệu** phù hợp

Một tệp văn bản trông giống nhiều dòng không có nghĩa rằng **mỗi dòng tương đương một bản ghi nghiệp vụ**.

| Định dạng | Có thể xử lý mỗi dòng như một record? | Lưu ý |
| --- | --- | --- |
| Plain log: một sự kiện mỗi dòng | Thường có | Phải xem quy tắc multiline stack trace |
| JSON Lines / NDJSON | Có, theo hợp đồng mỗi dòng là một JSON value | Cần parser JSON kiểm tra từng record |
| CSV đúng chuẩn | **Không luôn** | Trường được quote có thể chứa newline |
| JSON array khổng lồ | **Không đơn giản** | Một object/array có thể trải trên nhiều dòng |
| XML | Không thể chỉ dựa vào newline | Cần parser kiểu event/SAX khi file lớn |
| TSV đơn giản | Có nếu hợp đồng cấm tab/newline trong field | Không áp dụng cho mọi biến thể TSV |
| File nhị phân / nén | Không | Phải dùng byte/chunk và parser phù hợp |

### 13.1. JSON Lines: xử lý từng record

Ví dụ file `events.jsonl`:

```json
{"level":"INFO","message":"started"}
{"level":"ERROR","message":"connection failed"}
{"level":"INFO","message":"finished"}
```

Với `jq` có sẵn:

```bash
jq -c 'select(.level == "ERROR")' ./events.jsonl
```

`jq` có thể đọc các JSON value liên tiếp, lọc và in từng object khớp. Cần lưu ý **mỗi value JSON riêng** vẫn có thể lớn, nên streaming theo document không đồng nghĩa bộ nhớ cố định nếu một dòng chứa object quá lớn.

Với một **JSON array lớn duy nhất**, có thể cần chế độ parsing streaming như `jq --stream` hoặc một parser incremental của ngôn ngữ lập trình. Đừng chia dữ liệu JSON bằng newline rồi giả định mỗi dòng là một object hợp lệ.

### 13.2. CSV: đừng tách đơn giản bằng dấu phẩy

CSV có thể chứa:

```csv
id,note
1,"hello, world"
2,"first line
second line"
```

Dòng `2` của ví dụ nằm trên **hai dòng vật lý**. Mẫu Bash:

```bash
# KHÔNG phải parser CSV tổng quát:
while IFS=, read -r id note; do
  printf 'id=%s note=%s\n' "$id" "$note"
done < ./sample.csv
```

không hiểu đầy đủ dấu nháy CSV, dấu phẩy trong field hoặc record nhiều dòng.

Trên PowerShell, dùng parser CSV chuyên dụng:

```powershell
Import-Csv -LiteralPath '.\sample.csv' |
    ForEach-Object {
        Write-Output ("id={0}; note={1}" -f $_.id, $_.note)
    }
```

`Import-Csv` hiểu cấu trúc CSV theo định dạng được cmdlet hỗ trợ và phát object qua pipeline. Tuy nhiên, hãy kiểm tra encoding, delimiter và hành vi với record phức tạp trong phiên PowerShell đích. Nếu xử lý CSV đặc thù hoặc cực lớn, cân nhắc parser streaming chuyên dụng với giới hạn bộ nhớ và record rõ ràng.

### 13.3. Unicode, CRLF và dòng không kết thúc bằng newline

Trong Bash, `read -r` chia dòng theo LF (`\n`); với file CRLF, ký tự CR (`\r`) có thể còn **ở cuối giá trị `line`**. Khi biết chắc file có CRLF và muốn loại bỏ một CR cuối mỗi dòng:

```bash
while IFS= read -r line || [[ -n "$line" ]]; do
  # Chỉ loại một CR ở cuối, nếu có:
  line=${line%$'\r'}
  printf '%s\n' "$line"
done < ./windows-lines.txt
```

Đây là **quyết định biến đổi dữ liệu**, không phải bước bắt buộc cho mọi file. Nếu dấu CR cuối là dữ liệu có ý nghĩa, không được tự cắt nó.

Đối với file UTF-8, PowerShell và .NET cần giải mã theo encoding thích hợp. Nếu byte đầu là BOM, công cụ có thể xử lý đặc biệt; nếu file dùng encoding khác với giả định, đầu ra có thể hỏng dù thuật toán streaming hoàn toàn đúng.

## 14. File được ghi liên tục: `tail -f`, `tail -F`, `-Wait`

Streaming còn hữu ích khi nguồn không phải tệp “đọc đến EOF là xong”, mà là **log đang được ghi thêm**.

Trên Unix:

```bash
tail -f ./service.log
```

`tail -f` in nội dung cuối và theo dõi dữ liệu mới; nó thường **tiếp tục chạy** cho đến khi bị dừng, không tự kết thúc ở EOF như việc đọc file thông thường.

Trên hệ có GNU `tail`:

```bash
tail -F ./service.log
```

`-F` thường giúp theo dõi file theo tên qua các tình huống log rotation / file được thay thế; đây **không phải tùy chọn POSIX bắt buộc** trên mọi hệ Unix.

Trong PowerShell:

```powershell
Get-Content -LiteralPath '.\service.log' -Tail 20 -Wait
```

`-Tail 20` lấy một số dòng cuối, `-Wait` tiếp tục theo dõi dữ liệu thêm vào khi provider và phiên PowerShell hỗ trợ.

**Đừng dùng các lệnh theo dõi vô hạn như trên trong job CI cần kết thúc** mà không có điều kiện dừng, timeout hoặc điều phối tiến trình rõ ràng. Với dữ liệu đang được ghi, phải tính đến file rotation, việc producer ghi chưa xong một record và tính nhất quán của nội dung đang đọc.

## 15. Buffering và backpressure: vì sao streaming vẫn có độ trễ?

Một pipeline streaming không bắt buộc phải hiển thị **ngay** sau mỗi ký tự được producer ghi.

```text
Tệp -> Producer -> Buffer -> Pipe -> Consumer -> Output
                         <----- backpressure -----
```

- **Buffering:** chương trình có thể gom nhiều byte hoặc nhiều dòng trước khi flush. Khi stdout đi vào pipe/file thay vì terminal, một số runtime thay đổi chế độ buffering.
- **Backpressure:** nếu consumer xử lý chậm, pipe đầy và producer có thể bị chặn chờ; đó là cơ chế giúp không cần đệm vô hạn chỉ trong pipe.
- **Tốc độ tổng thể:** thường bị giới hạn bởi bước chậm nhất khi các stage phụ thuộc trực tiếp vào nhau.
- **Giới hạn record:** dù pipe có dung lượng hữu hạn, một chương trình có thể đọc toàn bộ dữ liệu vào bộ nhớ bên trong, làm mất giới hạn RAM của hệ thống tổng thể.

Ví dụ `grep ... | sort ...` có thể chưa in gì cho tới khi `sort` xử lý đủ dữ liệu cần sắp xếp. Không phải lỗi của pipe; đó là đòi hỏi của thuật toán sắp xếp.

Các tùy chọn buffering như `stdbuf` (GNU coreutils) hoặc cơ chế flush riêng của chương trình có thể giúp xử lý độ trễ trên một số hệ thống. Nhưng **không phải công cụ nào cũng dùng stdio**, nên đừng giả định `stdbuf` hoạt động cho mọi chương trình, và không đặt nó vào script đa nền tảng nếu chưa xác minh.

## 16. Mẫu Bash streaming có kiểm soát lỗi cho CI/CD

Ví dụ một job cần **đếm dòng lỗi và lưu kết quả**, không được đưa một file đầu ra chưa hoàn chỉnh thành kết quả đã xác nhận.

Khi chỉ cần số dòng có nhãn ` ERROR `, tránh tải file vào mảng:

```bash
#!/usr/bin/env bash
set -o pipefail

input_file=${1:-./events.log}
output_file='./error-summary.txt'
error_file='./error-summary.stderr.log'

if [[ ! -f "$input_file" || ! -r "$input_file" ]]; then
  printf 'ERROR: missing or unreadable input: %s\n' "$input_file" >&2
  exit 2
fi

# Mỗi file đầu ra sẽ được tạo hoặc ghi đè.
if awk '
    / ERROR / { errors++ }
    END { printf "Error records: %d\n", errors+0 }
' "$input_file" > "$output_file" 2> "$error_file"; then
  printf 'Summary saved: %s\n' "$output_file"
else
  status=$?
  printf 'ERROR: streaming job failed (status=%d)\n' "$status" >&2
  printf 'Diagnostics: %s\n' "$error_file" >&2
  exit "$status"
fi
```

Ý nghĩa:

1. `awk` đọc record và giữ một biến đếm; bộ nhớ không tăng theo **tổng số dòng** vì tác vụ này không lưu toàn bộ record.
2. `> "$output_file"` chỉ lưu stdout tổng kết, còn `2> "$error_file"` lưu stderr chẩn đoán.
3. `if ...; then ... else status=$?` giữ mã thoát của bước xử lý. Không dùng `if ! command; then status=$?` để lấy mã gốc, vì `!` đã đảo trạng thái.
4. Nếu lệnh đọc dữ liệu thất bại, file output có thể đã được tạo hoặc có dữ liệu một phần. Mẫu phát thông báo rõ để CI không coi file đó là sản phẩm đã duyệt.
5. `set -o pipefail` sẵn sàng cho trường hợp job có pipeline; riêng mẫu `awk` này không có pipe nên tùy chọn đó **không trực tiếp làm thay đổi mã thoát của `awk`**.

Trong hệ thống có yêu cầu xuất bản dữ liệu đáng tin, cân nhắc **tên file tạm được tạo an toàn**, validate nội dung, rồi chỉ chuyển sang đường dẫn phát hành sau khi thành công. Không nên ghép `output_file` từ dữ liệu người dùng tùy ý mà không kiểm soát vị trí và quyền.

### 16.1. Khi thật sự có pipeline, cần chú ý `pipefail`

```bash
(
  set -o pipefail

  if grep ' ERROR ' ./events.log | awk 'END { print "Completed filter" }'; then
    printf 'Pipeline reported success\n'
  else
    code=$?
    printf 'Pipeline failed with status %s\n' "$code" >&2
  fi
)
```

Đây là **mẫu để minh họa mã thoát**, không phải cách tốt nhất để đếm lỗi. `grep` thường trả `1` nếu không có match, nên `pipefail` có thể làm pipeline báo lỗi dù “không có dòng lỗi” là trạng thái bình thường. Đối với bài toán đếm, dùng **một stage `awk`** như trên thường đơn giản hơn.

### 16.2. Không dùng `cat` và command substitution để nạp file lớn

Mẫu có thể gây bộ nhớ tăng theo file:

```bash
# Tránh với file lớn:
# all_text=$(cat "$input_file")
# mapfile -t all_lines < "$input_file"
# readarray -t all_lines < "$input_file"
```

`$(cat ...)` tạo một chuỗi lớn, và `mapfile`/`readarray` không kèm thiết kế chunk sẽ thu nhiều dòng vào mảng. Chúng không sai về cú pháp, nhưng **không phù hợp với mục tiêu tránh nạp toàn tệp**.

Một số lệnh tính toán toàn cục như `sort` cũng có thể dùng nhiều bộ nhớ hoặc tệp tạm. Cần nhìn **toàn pipeline**, không chỉ câu lệnh đầu.

## 17. Khi xử lý tên file, đừng nhầm “dòng dữ liệu” với “tên đường dẫn”

Nếu bài toán là **duyệt nhiều file**, việc lấy đầu ra `ls` rồi đọc từng dòng thường không an toàn. Tên tệp Unix có thể chứa khoảng trắng và cả newline; một file có tên chứa newline dễ bị chia thành nhiều “dòng tên file” giả.

Ví dụ **không nên**:

```bash
# Không dùng output ls làm giao thức tên file:
# ls ./archive | while IFS= read -r name; do ...; done
```

Với Bash và công cụ `find` hỗ trợ `-print0`, có thể dùng byte NUL để phân tách tên file:

```bash
find ./archive -type f -print0 |
while IFS= read -r -d '' path; do
  printf 'File: %s\n' "$path"
done
```

- `-print0` xuất mỗi tên file với dấu NUL ngăn cách, không phải newline.
- `read -r -d ''` của Bash dùng NUL làm delimiter.
- `"$path"` giữ nguyên tên file có dấu cách, wildcard hoặc newline khi truyền vào lệnh tiếp.
- Đây là **Bash + tiện ích find có `-print0`**, không phải script POSIX `sh` hoàn toàn.
- Vòng `while` nằm sau pipe thường chạy trong subshell của Bash, nên biến bộ đếm được sửa bên trong không được giả định có mặt ngoài vòng.

**Lưu ý về logging:** `printf 'File: %s\n' "$path"` sẽ in newline thật nếu tên tệp chứa newline; log là văn bản dễ đọc nhưng **không còn là định dạng có thể parse ngược tên file chính xác**. Khi cần serializing đường dẫn để xử lý tự động, tiếp tục dùng định dạng phân tách an toàn hoặc một format có cấu trúc với escaping rõ ràng.

## 18. Các trường hợp đọc theo dòng có thể thất bại về mặt thiết kế

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Script hết RAM dù có `while read` | Một dòng quá lớn hoặc dữ liệu tích lũy trong mảng | Giới hạn kích thước record, chuyển sang chunk/parser phù hợp |
| Bash biến mất sau vòng `cat file \| while` | Vòng lặp chạy trong stage/subshell | Dùng `done < file` nếu đọc trực tiếp từ file |
| Dòng cuối bị mất | Không có newline cuối file | Dùng điều kiện `read ... \|\| [[ -n "$line" ]]` |
| Dấu cách đầu/cuối bị thay đổi | Không dùng `IFS=` hoặc mở rộng biến không quote | Dùng `IFS= read -r` và `"$line"` |
| Backslash thay đổi | Thiếu `-r` | Dùng `read -r` |
| Đếm sai record | `wc -l` đếm newline, không phải mọi record | Xác định quy tắc record và dòng cuối |
| Chương trình xử lý sai CSV | Có field chứa dấu phẩy/newline và quoting | Dùng CSV parser đúng chuẩn |
| JSON parse lỗi | File không phải JSONL, hoặc một object nhiều dòng | Dùng parser JSON streaming thích hợp |
| PowerShell vẫn tốn RAM | Dùng `-Raw`, `ReadCount 0`, `@(...)`, `Sort-Object` hoặc gom kết quả | Bỏ bước gom khi có thể, chọn batch có giới hạn |
| PowerShell bị lỗi ký tự | Encoding không khớp | Xác định BOM/encoding và chỉ định rõ |
| Producer lỗi nhưng pipeline trả 0 | Mã pipeline mặc định thuộc lệnh cuối | Dùng `pipefail` và xử lý mã từng stage |
| `head` làm pipeline với `pipefail` lỗi | Producer nhận SIGPIPE vì consumer đóng sớm | Xác định việc dừng sớm có chủ đích và chính sách lỗi |
| Đọc nhị phân làm mất byte | Dùng API văn bản cho file có NUL/byte tùy ý | Đọc bằng byte buffer và parser nhị phân |
| Theo dõi log mãi không kết thúc | `tail -f` hoặc `-Wait` chờ dữ liệu mới | Bổ sung điều kiện dừng/timeout |
| Không có dữ liệu output trong một thời gian | Buffering hoặc consumer cần dữ liệu toàn cục | Quan sát từng stage và cơ chế flush |

### 18.1. Đọc theo luồng không bảo vệ khỏi mọi race condition

Một file có thể bị **thay đổi, truncate, rotate hoặc xóa** sau khi script kiểm tra quyền nhưng trước hoặc trong lúc đọc. Khi tệp là nguồn dữ liệu quan trọng:

- Chạy trên snapshot hoặc bản đầu vào có vòng đời kiểm soát.
- Phân biệt EOF thật với việc nguồn ngừng ghi tạm thời.
- Kiểm tra lỗi I/O chứ không chỉ “đọc đến hết vòng lặp”.
- Nếu cần tính toàn vẹn, xác minh digest/metadata đáng tin hoặc giao thức có checksum theo yêu cầu.
- Không coi “đã đọc hết” là bằng chứng nội dung không bị thay đổi trong khi đọc.

Trong các hệ có yêu cầu dữ liệu nhất quán mạnh, cần cơ chế snapshot hoặc giao dịch phù hợp với nguồn dữ liệu; vòng lặp shell đơn thuần không tạo được tính nhất quán đó.

## 19. Đo hiệu quả streaming như thế nào?

Đừng chỉ đánh giá bằng cảm giác “chạy nhanh” hoặc dựa trên kích thước file. Khi so sánh các cách đọc:

1. Dùng **cùng một tập dữ liệu** và cùng kết quả nghiệp vụ.
2. Đo **thời gian tổng**, mức sử dụng CPU, bộ nhớ đỉnh và I/O khi có công cụ phù hợp.
3. Chạy nhiều lần trong điều kiện tương đương; bộ nhớ đệm filesystem có thể khiến lượt sau nhanh hơn.
4. Kiểm tra tệp có những dòng cực dài, ký tự Unicode, dòng rỗng và dòng cuối không có newline.
5. Xác nhận phần xử lý thực sự **tiêu thụ toàn bộ dữ liệu**; một lệnh dừng sớm có thể nhanh nhưng không đáp ứng yêu cầu.
6. Đặt **giới hạn dữ liệu và tài nguyên** nếu luồng có thể kéo dài hoặc record không có giới hạn độ dài.

Trên Bash/Unix, có thể bắt đầu bằng công cụ `time` để xem thời gian xử lý:

```bash
time awk '/ ERROR / { n++ } END { print n+0 }' ./events.log
```

`time` cho thông tin thời gian theo shell/công cụ được sử dụng; nó không tự đo đầy đủ **bộ nhớ đỉnh**. Trên PowerShell:

```powershell
Measure-Command {
    Get-Content -LiteralPath '.\events.log' |
        Where-Object { $_ -like '* ERROR *' } |
        Measure-Object |
        Out-Null
}
```

`Measure-Command` đo khoảng thời gian thực thi của khối, **không phải RAM đỉnh**. Trong hệ CI, có thể kết hợp công cụ giám sát tiến trình của nền tảng để xem bộ nhớ thực, CPU và lượng đọc từ đĩa.

### 19.1. Không phải trường hợp nào streaming cũng là lựa chọn tối ưu

Nạp toàn bộ đôi khi hợp lý nếu file nhỏ, cần truy cập ngẫu nhiên nhiều lần hoặc tính toán toàn cục như sắp xếp theo dữ liệu đầy đủ. Streaming phù hợp khi xử lý mỗi record tương đối độc lập, cần phản hồi sớm hoặc kích thước file lớn/không xác định.

Một tiêu chí thiết kế hữu ích: **chọn cấu trúc lưu trong RAM theo kết quả bạn cần**, không theo kích thước file nguồn. Chỉ cần đếm thì giữ bộ đếm; cần top 10 thì giữ cấu trúc top 10; cần sort toàn cục thì có thể phải dùng thuật toán/file tạm bên ngoài bộ nhớ.

## 20. CMD trên Windows: lựa chọn và giới hạn

Trong Command Prompt, `type` có thể đưa nội dung file ra stdout:

```bat
type "C:\Logs\events.log"
```

Ví dụ gọi lọc bằng `findstr`:

```bat
findstr /C:" ERROR " "C:\Logs\events.log"
```

Những lệnh này có thể hoạt động theo luồng cho tác vụ hiển thị/lọc đơn giản, nhưng **CMD không có cùng cú pháp `while IFS= read -r` của Bash**.

Trong batch, `for /f` có thể đọc văn bản theo dòng:

```bat
@echo off
for /f "usebackq delims=" %%L in ("C:\Logs\events.log") do (
  echo(%%L
)
```

**Giới hạn quan trọng:** `for /f` thông thường bỏ qua dòng trống và có cơ chế bỏ dòng bắt đầu bằng ký tự `eol`; thêm vào đó còn có giới hạn chiều dài dòng, encoding và cách mở rộng biến. Vì vậy, không nên xem nó là parser **bảo toàn nguyên vẹn mọi dòng** hoặc công cụ phù hợp cho mọi file lớn.

Với xử lý văn bản đa dạng trên Windows, PowerShell và API .NET cung cấp khả năng kiểm soát record, encoding và lỗi rõ hơn. Nếu chuyển script Bash sang CMD, cần **thiết kế lại** chứ không thay máy móc cú pháp.

## 21. Bài thực hành an toàn và đáp án

Các ví dụ sau giả định bạn có file dữ liệu thử nghiệm tại đường dẫn nêu trong lệnh. Chúng **không tự sửa dữ liệu đầu vào**; với file rất lớn, hãy tránh in mọi dòng ra terminal để tiết kiệm thời gian.

### Bài A — Tìm điểm gây nạp toàn bộ

```bash
all_text=$(cat ./events.log)
printf 'length=%s\n' "${#all_text}"
```

**Câu hỏi:** Đây có phải streaming không?

**Đáp án:** Không. `$(cat ...)` giữ toàn bộ stdout trong một biến shell; bộ nhớ có thể tăng theo tệp. Với mục đích đếm lỗi, nên chuyển sang `awk` hoặc xử lý tăng dần.

### Bài B — Đọc đúng dòng cuối thiếu newline

```bash
while IFS= read -r line || [[ -n "$line" ]]; do
  printf '<%s>\n' "$line"
done < ./events.log
```

**Đáp án:** vế `|| [[ -n "$line" ]]` cho phép xử lý dòng cuối có nội dung nhưng thiếu newline. `IFS=` giữ khoảng trắng và `-r` giữ backslash.

### Bài C — Vì sao bộ đếm không thay đổi sau vòng lặp?

```bash
count=0
cat ./events.log | while IFS= read -r line; do
  ((count += 1))
done
printf 'count=%s\n' "$count"
```

**Đáp án:** Trong Bash thông thường, `while` là một stage của pipeline chạy trong môi trường/subshell riêng; biến `count` ở shell cha có thể vẫn là `0`. Dùng `done < ./events.log` khi đọc trực tiếp từ file.

### Bài D — Đếm lỗi mà không tạo mảng

```bash
awk '/ ERROR / { n++ } END { print n+0 }' ./events.log
```

**Đáp án:** `awk` duyệt record và duy trì biến `n`, không cần giữ mọi dòng. Nếu file không đọc được, cần kiểm tra mã thoát chứ không chỉ giá trị in ra.

### Bài E — PowerShell: phân biệt `-Raw`

```powershell
Get-Content -LiteralPath '.\events.log' |
    Where-Object { $_ -like '* ERROR *' } |
    Measure-Object
```

**Đáp án:** pipeline có thể xử lý dần và giữ thống kê. Thêm `-Raw` sẽ làm `Get-Content` tạo một chuỗi lớn, thay đổi đơn vị dữ liệu và nhu cầu bộ nhớ.

### Bài F — PowerShell: lazy enumeration

```powershell
foreach ($line in [System.IO.File]::ReadLines('.\events.log')) {
    if ($line.Contains(' ERROR ')) {
        Write-Output $line
    }
}
```

**Đáp án:** `ReadLines` cho phép duyệt từng dòng; khác `ReadAllLines` vốn gom toàn bộ dòng trước. Kết quả phát ra vẫn có thể bị gom bởi chương trình gọi sau này.

### Bài G — Vì sao đọc khối cần dùng `count`?

```powershell
$count = $stream.Read($buffer, 0, $buffer.Length)
```

**Đáp án:** lần đọc có thể trả số byte **ít hơn** chiều dài buffer; chỉ `count` byte đầu là dữ liệu vừa đọc. Phần còn lại của buffer không được dùng như dữ liệu mới. Đoạn này chỉ minh họa ý nghĩa khi `stream` và `buffer` đã được tạo.

### Bài H — File CSV có một record trải trên hai dòng

```csv
id,note
1,"hello"
2,"line one
line two"
```

**Đáp án:** đếm số dòng vật lý không đồng nghĩa đếm số record CSV. Dùng parser CSV hiểu quoted field và newline nội bộ.

### Bài I — File đang được ghi có EOF cố định không?

```bash
tail -f ./service.log
```

**Đáp án:** `tail -f` có thể chờ dòng mới liên tục, không tự kết thúc sau khi đã đọc dữ liệu hiện có. Cần cơ chế dừng riêng nếu chạy trong CI.

### Bài J — Pipeline có streaming toàn bộ không?

```bash
grep ' ERROR ' ./events.log | sort | uniq -c
```

**Đáp án:** dữ liệu đi qua pipe, nhưng `sort` có thể cần bộ nhớ hoặc file tạm để thực hiện sắp xếp toàn cục. Cần kiểm tra **mọi stage** trước khi kết luận RAM đỉnh nhỏ.

### Bài K — Tên file chứa newline

```bash
find ./archive -type f -print0 |
while IFS= read -r -d '' path; do
  printf '%s\n' "$path"
done
```

**Đáp án:** `-print0` và `read -d ''` phân tách tên file bằng NUL thay vì newline. Nhưng `printf` ở ví dụ lại in tên ra văn bản, nên không thể parse ngược chính xác nếu tên có newline. Với dữ liệu cho máy, dùng giao thức có phân cách/escaping rõ ràng.

## 22. Câu hỏi tự kiểm tra

1. **Streaming khác đọc toàn bộ ở điểm nào?** Nó xử lý dữ liệu dần, không giữ cả tệp trong RAM cùng lúc.
2. **Có thể khẳng định streaming luôn nhanh hơn không?** Không; nó chủ yếu kiểm soát RAM và độ trễ, còn tốc độ phụ thuộc I/O, overhead và thuật toán.
3. **Trong Bash, vì sao dùng `IFS= read -r`?** Để giữ khoảng trắng đầu/cuối của dòng và không để backslash bị `read` diễn giải như escape.
4. **Dòng cuối không có newline được xử lý ra sao?** Dùng điều kiện `read -r line || [[ -n "$line" ]]` trong Bash.
5. **Tại sao `cat file | while read` có thể làm mất biến đếm sau vòng?** Vòng `while` thường chạy trong stage/subshell của pipeline.
6. **Khi đã có file cần đọc, cách nào đơn giản để giữ biến sau vòng?** `while ...; do ...; done < "$file"`.
7. **`wc -l` có đếm mọi dòng cuối thiếu newline không?** Nó đếm ký tự newline, nên có thể không tính dòng cuối không có newline.
8. **`mapfile -t all < file` có luôn ít RAM không?** Không; nếu thu toàn file vào mảng, RAM thường tăng theo dữ liệu.
9. **Một pipeline có `sort` chắc chắn dùng bộ nhớ cố định không?** Không; sắp xếp toàn cục có thể cần RAM và file tạm.
10. **`grep` không khớp có thể trả mã nào?** Thông thường mã `1`; khi dùng `pipefail` cần hiểu đó có thể là trường hợp bình thường.
11. **PowerShell `Get-Content -Raw` tạo dạng dữ liệu gì?** Thường là một chuỗi chứa toàn bộ văn bản tệp.
12. **`Get-Content -ReadCount 500` có tác dụng gì?** Chuyển dữ liệu theo nhóm dòng để cân bằng overhead và bộ nhớ.
13. **Trong PowerShell, `$rows = @(Get-Content ...)` còn là streaming thuần không?** Không; kết quả được gom vào mảng.
14. **`File.ReadLines` khác `ReadAllLines` thế nào?** `ReadLines` lười/đọc dần, `ReadAllLines` trả toàn mảng dòng.
15. **`StreamReader.ReadLine()` trả gì tại EOF?** `$null`; dòng rỗng là chuỗi rỗng, không phải `$null`.
16. **Vì sao phải có `finally` khi mở file qua .NET?** Để giải phóng handle kể cả khi xử lý ném exception.
17. **Khi đọc chunk, có thể dùng toàn bộ buffer như dữ liệu vừa nhận không?** Không; chỉ có số byte do `Read` trả về là mới.
18. **File nhị phân có nên đọc qua biến Bash không?** Không nên; byte NUL và encoding làm mô hình biến chuỗi không an toàn cho dữ liệu nhị phân.
19. **JSONL và JSON array lớn có cùng cách xử lý theo dòng không?** Không; JSONL thường một JSON value mỗi dòng, còn array là một cấu trúc lớn có thể trải trên nhiều dòng.
20. **CSV có chắc một record bằng một dòng vật lý?** Không; field có thể chứa newline được quote.
21. **`tail -f` có tự kết thúc tại EOF hiện tại không?** Không; nó chờ dữ liệu mới cho tới khi dừng.
22. **Backpressure là gì?** Consumer xử lý chậm có thể làm producer chờ khi buffer/pipe đầy, hạn chế việc đệm vô hạn ở pipe.
23. **Sự xuất hiện của file output có chứng minh job thành công?** Không; chương trình có thể ghi dữ liệu một phần trước khi lỗi.
24. **Khi debug file lớn, nên kiểm tra gì ngoài thời gian?** RAM đỉnh, CPU, I/O, mã thoát, tính đúng của record và các trường hợp biên.

## 23. Checklist triển khai vào script thật

- [ ] Đã xác định dữ liệu là **text line-based, JSONL, CSV, JSON array, XML hay binary**?
- [ ] Đã quyết định kích thước **dòng/record/chunk tối đa** và cách xử lý record quá lớn?
- [ ] Có thể dùng công cụ streaming như `grep`/`awk`/`sed`/`wc` thay vì lưu toàn file vào biến?
- [ ] Trong Bash, vòng đọc có `IFS= read -r` và xử lý đúng dòng cuối thiếu newline?
- [ ] Đã quote đường dẫn, giữ nguyên whitespace/backslash và tránh vô tình mở rộng glob?
- [ ] Đã tránh bẫy biến trong vòng `while` nằm ở stage của pipeline?
- [ ] Nếu dùng POSIX `sh`, đã tránh cú pháp chỉ thuộc Bash?
- [ ] Với PowerShell, đã tránh `-Raw`, `ReadCount 0` và `@(...)` khi không cần giữ toàn file?
- [ ] Khi dùng `StreamReader`/`FileStream`, đã giải phóng file handle bằng `finally`/`Dispose`?
- [ ] Đã xác định encoding, BOM, CRLF và quy tắc newline cuối file?
- [ ] Nếu là CSV/JSON/XML phức tạp, đã dùng parser đúng ngôn ngữ thay vì chia dòng thủ công?
- [ ] Đã xét các stage **gom dữ liệu** như `sort`, `Group-Object` hoặc biến mảng lớn?
- [ ] Đã xét buffering, backpressure, độ trễ và cơ chế dừng của luồng vô hạn?
- [ ] Khi dùng pipeline trong Bash, đã kiểm tra `pipefail` và mã thoát đúng hợp đồng công cụ?
- [ ] Đã tách stdout dữ liệu khỏi stderr lỗi khi tạo output cho máy đọc?
- [ ] Đã bảo vệ file log, đường dẫn output, secret và xử lý file dở dang khi thất bại?
- [ ] Đã kiểm tra quyền truy cập, file thay đổi trong lúc đọc và tính nhất quán nếu dữ liệu quan trọng?
- [ ] Đã thử bằng dữ liệu đủ lớn, record đặc biệt và đúng CI runner/container/PowerShell/Bash đích?

**Ghi nhớ:** Đọc tệp theo luồng giúp xử lý dữ liệu lớn bằng cách **đọc một phần, xử lý rồi tiến sang phần tiếp theo**, thay vì giữ toàn bộ file trong bộ nhớ. Với Bash, ưu tiên `while IFS= read -r line ... done < "$file"` hoặc công cụ như `awk`/`grep` cho bài toán line-based; với PowerShell, dùng pipeline `Get-Content`, `-ReadCount` phù hợp, `StreamReader` hay byte buffer theo định dạng. Streaming chỉ thật sự tiết kiệm RAM khi **cả chuỗi xử lý** không tự gom hết dữ liệu, và chỉ thật sự an toàn khi bạn kiểm soát **encoding, ranh giới bản ghi, lỗi I/O, mã thoát và đầu ra một phần**.
