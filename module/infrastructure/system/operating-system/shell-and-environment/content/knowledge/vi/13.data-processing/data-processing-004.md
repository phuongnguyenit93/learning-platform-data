# Vai trò grep, sed, awk và các công cụ tương ứng

Khi xem một tệp log dài, bạn muốn **chỉ giữ những dòng lỗi**, **ẩn một phần thông tin không cần thiết**, rồi **đếm lỗi theo dịch vụ**. Trên shell Unix, ba công cụ thường xuất hiện cùng nhau:

- **`grep`**: tìm và lọc những dòng thỏa mẫu.
- **`sed`**: biến đổi, thay thế hoặc chọn cách in những dòng văn bản.
- **`awk`**: đọc từng bản ghi, tách thành các trường, tính toán và tạo báo cáo.

Chúng có phần khả năng giao nhau, nhưng không có công cụ nào là “tốt nhất” cho mọi dạng dữ liệu. Chẳng hạn `grep` không thực sự hiểu cấu trúc JSON, `sed` không phải trình phân tích CSV đầy đủ, còn `awk -F,` không tự xử lý dấu phẩy nằm trong một trường CSV được quote.

Trong chương **Xử lý dữ liệu** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này xây dựng cách chọn công cụ theo nhiệm vụ, hiểu cú pháp và luồng vào/ra, kết hợp chúng với pipeline, quoting và mã thoát. Phần cuối đối chiếu với **PowerShell**, **CMD/Windows** và các công cụ chuyên biệt để việc tự động hóa an toàn, dễ kiểm tra và phù hợp môi trường chạy thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích sự khác nhau giữa **lọc dòng**, **biến đổi văn bản** và **xử lý trường/tổng hợp dữ liệu**.
- Dùng `grep` với mẫu cố định, biểu thức chính quy, lọc ngược, số dòng và kiểm tra có khớp hay không.
- Dùng `sed` để chọn dòng, thay thế một hoặc mọi lần xuất hiện, và kết hợp biểu thức mà không sửa tệp gốc ngoài ý muốn.
- Dùng `awk` để chọn bản ghi theo điều kiện, truy cập `$1`, `$2`, `$0`, `NF`, `NR`, tính tổng và đếm nhóm.
- Nhận ra khác biệt giữa **POSIX**, **GNU**, **BSD/macOS** và các phiên bản công cụ trong container.
- Kết hợp `grep | sed | awk` đúng mục đích, đồng thời biết khi nào chỉ một công cụ là đủ.
- Phân biệt pipeline byte/text của Unix với pipeline đối tượng của PowerShell, và chọn `Select-String`, `-replace`, `Where-Object`, `ForEach-Object`, `Group-Object`, `Import-Csv` phù hợp.
- Tránh các bẫy về regex, quoting, dấu phân cách, Unicode/locale, ghi đè tệp, mã thoát và dữ liệu có cấu trúc.

## 2. Mô hình tư duy: một luồng dữ liệu, ba kiểu xử lý

Giả sử mỗi dòng log có bốn trường, phân cách bằng **một dấu cách**:

```text
2026-12-01 INFO api started
2026-12-01 WARN worker retry
2026-12-02 ERROR api timeout
2026-12-02 ERROR worker disk
2026-12-03 INFO api ready
```

Một workflow có thể làm như sau:

```text
Tệp log / stdin
      |
      v
   grep
   Giữ dòng chứa ERROR
      |
      v
   sed
   Đổi nhãn ERROR thành FAIL
      |
      v
   awk
   Chọn trường dịch vụ, đếm/sắp thành báo cáo
      |
      v
   stdout / tệp báo cáo
```

**Phân biệt vai trò:**

| Công cụ | Câu hỏi chính | Đơn vị xử lý phổ biến | Ví dụ |
| --- | --- | --- | --- |
| `grep` | **Dòng nào** khớp điều kiện? | Dòng văn bản | Chỉ lấy log `ERROR` |
| `sed` | **Đổi gì** trong dòng hoặc in dòng nào? | Luồng văn bản, thường theo dòng | Thay `ERROR` thành `FAIL` |
| `awk` | **Trường nào**, tính toán thế nào, tổng hợp ra sao? | Bản ghi và trường | Lấy cột dịch vụ, đếm theo loại |

Đây là phân chia theo **mục đích điển hình**, không phải giới hạn cứng. `awk` có thể lọc hoặc thay thế chuỗi; `sed` cũng có thể lọc; `grep` có các tùy chọn in phần khớp. Khi bài toán chỉ cần một thao tác, một lệnh đơn thường **dễ đọc và dễ xử lý lỗi** hơn chuỗi ba chương trình.

### 2.1. Các lệnh trong ví dụ đọc từ đâu?

Trên Bash/POSIX `sh`, ba công cụ thường có thể đọc từ **stdin**:

```bash
printf '%s\n' 'ERROR api timeout' 'INFO api ready' |
  grep 'ERROR'
```

Ở đây `printf` tạo dữ liệu minh họa, `grep` đọc qua pipe và in dòng khớp lên stdout. Nếu có tệp `app.log`, nhiều phiên bản hỗ trợ:

```bash
grep 'ERROR' app.log
grep 'ERROR' < app.log
```

Lệnh đầu truyền **tên tệp** làm đối số cho `grep`; lệnh thứ hai để **shell mở tệp làm stdin**. Chúng có thể cho cùng các dòng khớp, nhưng tên file được truyền, định dạng thông báo và tình huống nhiều tệp có thể khác.

## 3. `grep`: giữ các dòng khớp mẫu

`grep` được dùng phổ biến để tìm **những dòng** thỏa một điều kiện tìm kiếm.

```bash
printf '%s\n' \
  'INFO api started' \
  'ERROR api timeout' \
  'ERROR worker disk' |
  grep 'ERROR'
```

Kết quả:

```text
ERROR api timeout
ERROR worker disk
```

Theo mặc định thông thường, `grep` đọc từng dòng, thử biểu thức với nội dung dòng và in **toàn bộ dòng** khi có khớp. Nếu mục tiêu là lọc đúng từ/cột, cần thiết kế mẫu rõ ràng; tìm chuỗi `ERROR` đơn thuần cũng có thể khớp một dòng như `ERROR_COUNT=5`.

### 3.1. Những tùy chọn `grep` thường dùng

| Tùy chọn | Công dụng | Lưu ý |
| --- | --- | --- |
| `-i` | Không phân biệt hoa/thường theo quy tắc locale/triển khai | Có thể có chi tiết Unicode khác nhau |
| `-n` | In số thứ tự dòng cùng kết quả | Số dòng tính trên từng nguồn |
| `-v` | In các dòng **không** khớp | Lọc ngược, không phải phủ định lệnh shell |
| `-c` | Đếm **số dòng khớp** | Không phải số lần mẫu xuất hiện |
| `-q` | Chế độ **kiểm tra có khớp**, không in dòng | Dùng mã thoát để điều khiển |
| `-F` | Diễn giải mẫu như **chuỗi cố định** | Phù hợp tìm dấu `.`, `[`, `*` nguyên văn |
| `-E` | Dùng **extended regular expression** (ERE) | Cho phép `|`, `+`, `?`, nhóm `(...)` theo ERE |
| `-e PATTERN` | Cung cấp mẫu rõ ràng, có thể lặp để dùng nhiều mẫu | Hữu ích khi mẫu bắt đầu bằng `-` |
| `-f FILE` | Đọc danh sách mẫu từ tệp | Tệp mẫu cần được kiểm soát |

Ví dụ:

```bash
printf '%s\n' 'INFO api ready' 'ERROR api timeout' 'error worker retry' |
  grep -in 'error'
```

Thường in các dòng 2 và 3, kèm chỉ số dòng đầu vào.

```bash
printf '%s\n' 'ERROR api' 'WARN worker' 'INFO api' |
  grep -v 'INFO'
```

Giữ `ERROR api` và `WARN worker`.

### 3.2. `grep -F`: tìm ký tự nguyên văn, không phải regex

```bash
printf '%s\n' 'api.v1' 'apiXv1' 'api-v1' |
  grep -F 'api.v1'
```

Kết quả chỉ có `api.v1`. Nếu dùng `grep 'api.v1'`, dấu `.` trong regex thường khớp **một ký tự bất kỳ**, nên có thể khớp cả `apiXv1` hoặc `api-v1`.

Khi dữ liệu cần tìm **đến từ biến hoặc người dùng**, và yêu cầu là tìm chuỗi đúng nguyên văn, thường nên dùng `grep -F -- "$literal"` khi tiện ích hỗ trợ dấu `--`, hoặc dùng `grep -F -e "$literal"` để mẫu bắt đầu bằng `-` không bị hiểu thành tùy chọn.

```bash
literal='-ERROR'
printf '%s\n' '-ERROR api' 'ERROR api' |
  grep -F -e "$literal"
```

`-e` là cú pháp hữu ích vì không cần dựa vào việc công cụ chấp nhận `--` ở vị trí mẫu.

### 3.3. `grep -E`: lọc bằng biểu thức chính quy

```bash
printf '%s\n' 'INFO api' 'WARN worker' 'ERROR api' |
  grep -E '^(WARN|ERROR) '
```

Kết quả gồm các dòng bắt đầu bằng `WARN ` hoặc `ERROR `. Trong ERE:

- `^` neo **đầu dòng**.
- `$` neo **cuối dòng**.
- `.` khớp ký tự theo quy tắc regex.
- `[...]` là một lớp ký tự.
- `(...)` nhóm biểu thức.
- `|` là phép hoặc.
- `*`, `+`, `?` là các lượng từ theo cú pháp ERE.

Ví dụ tìm **mã trạng thái** từ `500` đến `599` trong một dữ liệu đã được chuẩn hóa:

```bash
printf '%s\n' \
  'status=200' 'status=404' 'status=503' 'status=599' |
  grep -E '^status=5[0-9][0-9]$'
```

Chỉ khớp `status=503` và `status=599`. Regex không tự phân tích schema, nên hãy thêm dấu neo/ranh giới cần thiết để tránh khớp dữ liệu không mong muốn.

### 3.4. Dùng `grep -q` để đưa ra quyết định

```bash
if printf '%s\n' 'WARN api' 'ERROR worker' | grep -q 'ERROR'; then
  printf 'Có ít nhất một lỗi\n'
else
  printf 'Không thấy lỗi, hoặc đã xảy ra vấn đề khi tìm\n'
fi
```

Với các triển khai `grep` thông dụng, mã thoát thường là:

| Mã | Ý nghĩa |
| --- | --- |
| `0` | Có ít nhất một dòng khớp |
| `1` | Không có dòng nào khớp |
| `2` hoặc mã khác `1` | Có lỗi ở quá trình tìm hoặc I/O, tùy triển khai |

Vì vậy, `if grep ...; then ... else ... fi` **gộp “không tìm thấy” với “lỗi”** trong nhánh `else`. Nếu kết quả liên quan quyết định quan trọng, hãy tách riêng:

```bash
printf '%s\n' 'INFO api ready' | grep -q 'ERROR'
status=$?

case "$status" in
  0) printf 'Đã tìm thấy\n' ;;
  1) printf 'Không tìm thấy\n' ;;
  *) printf 'Lỗi khi tìm: mã %s\n' "$status" >&2 ;;
esac
```

**Chú ý với `set -e`:** phép `grep` dự kiến trả `1` có thể làm script thoát trước khi kịp đọc `$?` nếu nó không nằm trong ngữ cảnh kiểm tra thích hợp. Trong script bật `set -e`, đặt `grep` trong cấu trúc `if` hoặc một nhánh có xử lý trạng thái rõ ràng.

Ngoài ra, với GNU `grep -q`, một kết quả khớp có thể làm lệnh trả thành công **ngay cả khi sau đó/tại một nguồn khác có lỗi đọc**. Nếu bắt buộc phát hiện mọi lỗi I/O, đừng dựa duy nhất vào `-q`.

## 4. `sed`: đọc, biến đổi và in dòng trong luồng văn bản

`sed` (*stream editor*) áp dụng một chương trình chỉnh sửa nhỏ lên các dòng dữ liệu, sau đó thường in kết quả ra **stdout**. Ví dụ:

```bash
printf '%s\n' 'ERROR api timeout' 'INFO api ready' |
  sed 's/ERROR/FAIL/'
```

Kết quả:

```text
FAIL api timeout
INFO api ready
```

Lệnh `s/ERROR/FAIL/` có nghĩa “thay **lần xuất hiện đầu tiên** của `ERROR` bằng `FAIL` trên mỗi dòng được xử lý”.

**Điểm quan trọng:** khi chạy `sed 's/.../.../' input.txt` theo cách thông thường, `sed` in kết quả đã biến đổi ra stdout; **không tự sửa tệp gốc**. Nếu thêm `> output.txt`, shell ghi kết quả sang tệp đích. Việc sửa tệp tại chỗ là một tính năng/tùy chọn riêng và có rủi ro khác.

### 4.1. `sed` mặc định in kết quả; `-n` tắt in tự động

```bash
printf '%s\n' 'một' 'hai' 'ba' |
  sed -n '2p'
```

Kết quả là `hai`, vì `-n` tắt cơ chế tự động in từng dòng và lệnh `2p` chỉ in dòng thứ hai.

Không có `-n`:

```bash
printf '%s\n' 'một' 'hai' 'ba' |
  sed '2p'
```

Khi đó dòng thứ hai được in **hai lần**: một lần do `p`, một lần do hành vi in tự động.

Một mẫu lọc khác:

```bash
printf '%s\n' 'INFO api' 'ERROR worker' 'ERROR api' |
  sed -n '/ERROR/p'
```

Lệnh này chỉ in những dòng khớp `/ERROR/`, có hiệu quả tương tự một lời gọi `grep 'ERROR'` đơn giản. Nếu chỉ cần lọc dòng, dùng `grep` thường bộc lộ ý định rõ hơn.

### 4.2. Thay tất cả các lần khớp trên mỗi dòng bằng `g`

```bash
printf '%s\n' 'red red blue' |
  sed 's/red/green/'
```

In `green red blue` — chỉ thay lần đầu.

```bash
printf '%s\n' 'red red blue' |
  sed 's/red/green/g'
```

In `green green blue` — cờ `g` (*global*) áp dụng cho tất cả các lần khớp **trên mỗi dòng**. Nó không có nghĩa “thay tất cả các tệp trên máy”.

### 4.3. Chọn ký tự phân cách phù hợp

`sed` thường dùng dấu `/` trong biểu thức thay thế:

```bash
printf '%s\n' '/srv/old/config' |
  sed 's|/srv/old|/srv/new|'
```

Đổi dấu phân cách thành `|` giúp khỏi phải escape nhiều dấu `/` trong đường dẫn. Tuy nhiên, dấu `|` lúc này có ý nghĩa riêng trong lệnh `s`; nếu dữ liệu chứa nó, bạn vẫn cần escape hoặc dùng một dấu phân cách khác phù hợp.

**Đừng ghép dữ liệu không đáng tin trực tiếp thành chương trình `sed`**. Trong phần regex và replacement, ký tự như `&`, `\`, dấu phân cách và nhóm tham chiếu có nghĩa đặc biệt. Khi chỉ cần thay **chuỗi cố định** nhận từ người dùng, hãy chọn API thay thế literal phù hợp hoặc escape theo đúng ngữ cảnh, không đánh giá lại dữ liệu thành cú pháp.

### 4.4. Chỉ thay trên những dòng khớp điều kiện

```bash
printf '%s\n' \
  'INFO api ready' \
  'ERROR api timeout' \
  'ERROR worker disk' |
  sed '/^ERROR /s/ERROR/FAIL/'
```

Chỉ những dòng bắt đầu bằng `ERROR ` mới được đổi nhãn. Phần `/^ERROR /` là **địa chỉ/chọn dòng** của `sed`, còn `s/.../.../` là thao tác thay thế.

### 4.5. `sed` có thể xử lý nhiều lệnh chỉnh sửa

```bash
printf '%s\n' 'ERROR api timeout' |
  sed -e 's/ERROR/FAIL/' -e 's/timeout/slow-response/'
```

Kết quả: `FAIL api slow-response`. Dùng nhiều `-e` có thể dễ đọc và kiểm thử hơn một biểu thức dài.

`sed` mạnh với các phép biến đổi văn bản theo mẫu/dòng. Tuy nhiên, khi cần tính tổng, nhóm theo trường hoặc điều kiện trên nhiều cột, `awk` thường phù hợp hơn.

## 5. `awk`: ngôn ngữ xử lý bản ghi và trường

`awk` đọc dữ liệu thành các **bản ghi** (thông thường là dòng), rồi tách mỗi bản ghi thành các **trường** dựa trên dấu phân cách.

Ví dụ:

```bash
printf '%s\n' \
  '2026-12-01 INFO api started' \
  '2026-12-02 ERROR api timeout' \
  '2026-12-02 ERROR worker disk' |
  awk '$2 == "ERROR" { print $1, $3, $4 }'
```

Kết quả:

```text
2026-12-02 api timeout
2026-12-02 worker disk
```

Trong ví dụ, `awk` phân tách các trường bằng khoảng trắng theo giá trị mặc định thường gặp:

- `$0`: cả bản ghi.
- `$1`: trường thứ nhất, ở đây là ngày.
- `$2`: mức log.
- `$3`: dịch vụ.
- `$4`: thông điệp đơn giản một từ.
- `NF`: số trường của bản ghi đang xét.
- `NR`: số bản ghi đã xử lý tính từ đầu tất cả các nguồn.
- `FNR`: số bản ghi trong tệp hiện tại.

Nếu thông điệp chứa nhiều từ, `$4` chỉ là **từ đầu tiên của thông điệp** trong cấu trúc minh họa. Không coi cách chia whitespace là parser đáng tin cho mọi định dạng log.

### 5.1. Cú pháp `pattern { action }`

```awk
pattern { action }
```

Với mỗi bản ghi, `awk` kiểm tra điều kiện và thực thi hành động nếu thỏa. Ví dụ:

```bash
printf '%s\n' 'INFO api' 'ERROR api' 'ERROR worker' |
  awk '$1 == "ERROR" { print $2 }'
```

Kết quả:

```text
api
worker
```

`$1 == "ERROR"` là **so sánh trường**, không phải tìm chuỗi `ERROR` ở bất kỳ vị trí nào trên dòng.

Nếu muốn biểu thức chính quy:

```bash
printf '%s\n' 'INFO api' 'ERROR api' 'WARN worker' |
  awk '$0 ~ /^(ERROR|WARN) / { print $0 }'
```

`~` kiểm tra một chuỗi có khớp regex hay không, còn `!~` là không khớp. Với POSIX `awk`, regex theo nhóm **ERE**; khi dùng escape phức tạp hay Unicode, cần kiểm tra biến thể awk và locale.

### 5.2. Chọn dấu phân cách trường với `-F`

Nếu các trường phân cách bằng dấu `:` như dữ liệu đơn giản:

```text
api:ERROR:2
worker:WARN:1
api:ERROR:3
```

ta có thể dùng:

```bash
printf '%s\n' \
  'api:ERROR:2' 'worker:WARN:1' 'api:ERROR:3' |
  awk -F ':' '$2 == "ERROR" { print $1, $3 }'
```

Kết quả:

```text
api 2
api 3
```

`-F ':'` thiết lập **FS** (*input field separator*). Dấu phân cách này thường là một biểu thức theo quy tắc awk; đừng giả định mọi dấu phân cách phức tạp được hiểu là chuỗi literal.

**Phân biệt `FS` và `OFS`:**

```bash
printf '%s\n' 'api:ERROR:2' |
  awk -F ':' 'BEGIN { OFS = "," } { print $1, $2, $3 }'
```

Kết quả là `api,ERROR,2`: `FS` điều khiển **cách đọc các trường**, còn `OFS` điều khiển **ký tự ngăn trường khi in bằng `print` với nhiều đối số**.

### 5.3. Dùng `BEGIN`, `END`, `NR`, `NF`

```bash
printf '%s\n' \
  'api:2' \
  'worker:5' \
  'api:3' |
  awk -F ':' '
    BEGIN { sum = 0; count = 0 }
    NF == 2 {
      sum += $2
      count++
    }
    END { printf "count=%d sum=%g\n", count, sum }
  '
```

Kết quả:

```text
count=3 sum=10
```

`BEGIN` chạy trước khi xử lý bản ghi đầu tiên; `END` chạy sau khi kết thúc đọc nguồn. `NF == 2` chỉ xử lý dòng đã chia thành đúng hai trường. Phép `$2` trong biểu thức số học cần dữ liệu dạng số hợp lệ — với dữ liệu thực, cần **kiểm tra định dạng** trước khi cộng để tránh giá trị sai bị chuyển thành số không mong muốn.

### 5.4. Đếm theo nhóm bằng mảng kết hợp

```bash
printf '%s\n' \
  'ERROR api' \
  'WARN worker' \
  'ERROR api' \
  'ERROR worker' |
  awk '$1 == "ERROR" { count[$2]++ }
       END {
         for (service in count)
           printf "%s %d\n", service, count[service]
       }'
```

Kết quả gồm hai nhóm:

```text
api 2
worker 1
```

**Thứ tự in từ `for (key in array)` không được POSIX `awk` bảo đảm.** Có thể nhận `worker 1` trước `api 2`. Nếu cần kết quả ổn định để so sánh trong test, hãy sắp xếp đầu ra có chủ đích:

```bash
printf '%s\n' \
  'ERROR api' 'ERROR worker' 'ERROR api' |
  awk '$1 == "ERROR" { count[$2]++ }
       END { for (name in count) print name, count[name] }' |
  sort
```

Ở đây `sort` dùng **thứ tự từ điển theo locale**. Nếu cần so sánh byte ổn định giữa nhiều máy và công cụ hỗ trợ, cân nhắc `LC_ALL=C` cho riêng giai đoạn sắp xếp; tránh áp đặt locale C nếu nghiệp vụ cần thứ tự ngôn ngữ tự nhiên.

### 5.5. Tính giá trị trung bình có kiểm tra chia 0

```bash
printf '%s\n' 'api:120' 'worker:240' 'api:180' |
  awk -F ':' '
    NF == 2 {
      total += $2
      count++
    }
    END {
      if (count > 0)
        printf "avg=%.2f\n", total / count
      else
        print "Không có bản ghi hợp lệ"
    }
  '
```

Ví dụ tính trung bình `180.00` cho ba giá trị mẫu. Với dữ liệu thật, phép `NF == 2` chưa chứng minh trường thứ hai là số: bạn cần thêm ràng buộc theo định dạng đầu vào và chính sách với giá trị trống/sai kiểu.

## 6. So sánh ba công cụ bằng một bộ dữ liệu log

Giả sử log là:

```text
2026-12-01 INFO api started
2026-12-01 WARN worker retry
2026-12-02 ERROR api timeout
2026-12-02 ERROR worker disk
2026-12-03 INFO api ready
```

### 6.1. Chỉ lấy các dòng lỗi: chọn `grep`

```bash
printf '%s\n' \
  '2026-12-01 INFO api started' \
  '2026-12-01 WARN worker retry' \
  '2026-12-02 ERROR api timeout' \
  '2026-12-02 ERROR worker disk' \
  '2026-12-03 INFO api ready' |
  grep -F ' ERROR '
```

Kết quả:

```text
2026-12-02 ERROR api timeout
2026-12-02 ERROR worker disk
```

Đây là **lọc dòng**. `grep -F` phù hợp khi tìm chuỗi cố định có khoảng trắng bao quanh để giảm khớp nhầm, dù định dạng thực tế vẫn cần được kiểm tra.

### 6.2. Đổi tên mức lỗi: chọn `sed`

```bash
printf '%s\n' \
  'ERROR api timeout' \
  'INFO api ready' |
  sed 's/^ERROR /FAIL /'
```

Kết quả:

```text
FAIL api timeout
INFO api ready
```

Đây là **biến đổi văn bản**. Dấu `^` neo đầu dòng, tránh đổi chữ `ERROR` nằm giữa một thông điệp không phải mức log.

### 6.3. Đếm số lỗi theo dịch vụ: chọn `awk`

```bash
printf '%s\n' \
  '2026-12-01 INFO api started' \
  '2026-12-02 ERROR api timeout' \
  '2026-12-02 ERROR worker disk' |
  awk '$2 == "ERROR" { count[$3]++ }
       END { for (name in count) print name, count[name] }' |
  sort
```

Kết quả:

```text
api 1
worker 1
```

Chọn theo trường `$2`, nhóm theo `$3`. Đó là lý do `awk` phù hợp khi dữ liệu có **cột hoặc trường quy ước** và cần tổng hợp.

### 6.4. Có cần dùng cả ba cùng lúc không?

Không nhất thiết:

```bash
printf '%s\n' \
  '2026-12-02 ERROR api timeout' \
  '2026-12-02 ERROR worker disk' |
  awk '$2 == "ERROR" { count[$3]++ }
       END { for (name in count) print name, count[name] }'
```

Chỉ riêng `awk` đã có thể **lọc theo trường** và **tổng hợp**. Một pipeline `grep | sed | awk` chỉ đáng dùng khi từng công đoạn có vai trò rõ, giúp dễ đọc, dễ bảo trì hoặc tái sử dụng.

## 7. Regex không có một “ngôn ngữ duy nhất” cho mọi công cụ

Đây là nguồn lỗi rất phổ biến khi sao chép lệnh từ blog hoặc môi trường khác.

| Công cụ / chế độ | Họ biểu thức thường gặp | Điểm cần nhớ |
| --- | --- | --- |
| `grep` mặc định | POSIX **BRE** (*basic regular expressions*) | `(` và `|` có thể cần cách escape khác ERE |
| `grep -E` | POSIX **ERE** (*extended regular expressions*) | Hỗ trợ nhóm `(...)`, `|`, `+`, `?` theo ERE |
| `grep -F` | **Chuỗi cố định**, không phải regex | Dấu `.` hay `*` là văn bản |
| `sed` mặc định | Thường là POSIX **BRE** | Lệnh thay thế `s/regex/repl/` dùng quy tắc BRE |
| `sed -E` (nhiều bản hiện đại) | ERE | Kiểm tra phiên bản; tránh giả định mọi môi trường legacy đều có |
| `awk` | Thường dùng **ERE** | Có pattern/action và phép so khớp `~` |
| PowerShell `-match`, `Select-String`, `-replace` | Regex **.NET** | Có tính năng khác POSIX; mặc định có thể không phân biệt hoa/thường |
| CMD `findstr /R` | Cú pháp regex **hạn chế riêng** | Không tương đương đầy đủ với POSIX ERE hay .NET |

Ví dụ regex ERE:

```bash
printf '%s\n' 'cat' 'car' 'cab' |
  grep -E '^ca(t|r)$'
```

Khớp `cat` và `car`. Một biểu thức tương đương viết cho `sed` BRE, PowerShell .NET regex hoặc `findstr` có thể cần cú pháp khác. **Đừng chuyển nguyên regex phức tạp** giữa các công cụ mà không kiểm thử.

### 7.1. Escaping có nhiều lớp

Lệnh sau có ít nhất hai tầng phân tích:

```bash
grep -E '^api[0-9]+$' input.txt
```

1. **Bash** đọc dấu nháy đơn và giữ nguyên văn bản regex.
2. **`grep -E`** nhận regex `^api[0-9]+$` rồi diễn giải dấu `^`, `[]`, `+`, `$`.

Nếu bạn **không quote regex**, các ký tự như `*`, `?`, `[ ]`, `|`, `(` hoặc dấu cách có thể bị **shell** xử lý trước khi tới chương trình. Trong PowerShell, CMD và khi viết regex bên trong chuỗi của ngôn ngữ lập trình, tầng escape lại có quy tắc riêng.

Nếu nhu cầu chỉ là tìm văn bản literal, `grep -F` hoặc API thay thế/tìm kiếm literal phù hợp thường dễ an toàn hơn một regex tạo động.

### 7.2. Phân biệt chữ hoa/thường và locale

```bash
printf '%s\n' 'Error' 'ERROR' 'error' |
  grep -i 'error'
```

Thông thường cả ba dòng được chọn. Tuy nhiên, xử lý hoa/thường cho Unicode và lớp ký tự có thể phụ thuộc **locale**, thư viện regex và phiên bản công cụ.

`LC_ALL=C` thường giúp thao tác byte/ASCII có kết quả dễ lặp lại, nhưng có thể **không phù hợp khi xử lý tiếng Việt hoặc văn bản Unicode**. Khi kết quả phụ thuộc bộ chữ, hãy kiểm tra locale UTF-8 thực sự hiện diện trên hệ thống và chạy test dữ liệu đại diện.

## 8. Đầu vào chuẩn, nhiều tệp và cách giữ thông tin nguồn

`grep`, `sed`, `awk` đều có thể hoạt động theo mô hình **đọc stdin** hoặc đọc các tệp được nêu trong đối số, nhưng cách gắn thông tin nguồn không giống nhau.

```bash
# grep: tìm trong một tệp được chỉ định
grep -n 'ERROR' app.log

# sed: thay thế khi in ra stdout, không tự sửa app.log
sed 's/ERROR/FAIL/' app.log

# awk: in cột dịch vụ từ bản ghi có mức ERROR
awk '$2 == "ERROR" { print $3 }' app.log
```

Với nhiều tệp:

```bash
grep -n 'ERROR' first.log second.log
awk 'FNR == 1 { print "Nguồn:", FILENAME }
     $2 == "ERROR" { print FNR, $3 }' first.log second.log
```

Khi đọc nhiều tệp, `awk` có các biến:

- `NR`: tổng số bản ghi đã đọc qua các nguồn.
- `FNR`: số bản ghi trong **tệp hiện tại**, bắt đầu lại cho từng tệp.
- `FILENAME`: tên nguồn hiện tại theo quy tắc của awk.

`grep` thường có thể thêm tiền tố tên nguồn khi tìm nhiều tệp; cách in tiền tố có thể tùy số tệp và các option như `-H`/`-h` ở một số phiên bản. Nếu log là dữ liệu để máy đọc, hãy **định nghĩa schema rõ** thay vì parse đầu ra hiển thị mặc định chứa thêm tên file và dấu `:`.

### 8.1. Lọc cả thư mục: chú ý phạm vi và symlink

GNU/BSD `grep` thường cung cấp tùy chọn như `-r`/`-R` để tìm đệ quy, nhưng **chi tiết xử lý symlink, file ẩn, file nhị phân và file không đọc được** có thể khác nhau theo triển khai.

```bash
# Chỉ minh họa cú pháp khi grep trên máy hỗ trợ -r.
grep -r -n 'ERROR' ./logs
```

Không chạy tìm đệ quy trên thư mục cực lớn hoặc chứa dữ liệu nhạy cảm chỉ để thử. Với nhiều kho mã nguồn, **`rg` (ripgrep)** có thể hữu ích vì nhanh và có mặc định lọc theo ignore rules, nhưng nó **không tương đương chính xác với `grep -r`** (nhất là file ẩn, `.gitignore`, dữ liệu nhị phân). Hãy kiểm tra `command -v rg` và tài liệu trước khi thay công cụ trong CI.

## 9. Ghi kết quả ra tệp: phân biệt lọc và thao tác ghi

Ba lệnh `grep`, `sed`, `awk` thường in ra **stdout**. Chúng **không mặc nhiên ghi vào tệp đầu vào** khi dùng theo ví dụ cơ bản:

```bash
grep 'ERROR' app.log > errors.log
sed 's/ERROR/FAIL/' app.log > normalized.log
awk '$2 == "ERROR" { print $3 }' app.log > services.log
```

Ở đây `>` được **shell** xử lý, có thể **tạo hoặc cắt rỗng tệp đích**. Những tên như `errors.log` và `services.log` chỉ là ví dụ: hãy chọn đường dẫn riêng trước khi chạy, vì `>` có thể làm mất nội dung tệp cũ.

### 9.1. Không đọc và ghi đè cùng một tệp

```bash
# NGUY HIỂM, KHÔNG CHẠY với dữ liệu cần giữ:
grep 'ERROR' app.log > app.log
sed 's/ERROR/FAIL/' app.log > app.log
awk '$2 == "ERROR"' app.log > app.log
```

Shell có thể mở đích ghi và **cắt rỗng chính tệp mà công cụ chuẩn bị đọc**, khiến dữ liệu bị mất.

Quy trình an toàn hơn:

1. Ghi vào **một tệp khác** trong vùng thử nghiệm.
2. Kiểm tra mã thoát, stderr, số dòng và nội dung đầu ra.
3. Chỉ khi được phép, sử dụng quy trình backup/thay thế file phù hợp với quyền, symlink, encoding và yêu cầu nguyên tử của hệ thống.

### 9.2. `sed -i` không hoàn toàn portable

Một số phiên bản `sed` cho phép chỉnh **tại chỗ** với `-i`, nhưng cú pháp giữa GNU `sed` và BSD/macOS `sed` khác nhau, nhất là khi **không tạo bản sao lưu**.

Ví dụ về khác biệt cú pháp thường gặp:

```text
GNU sed:        sed -i 's/old/new/' file.txt
BSD/macOS sed:  sed -i '' 's/old/new/' file.txt
```

Đừng đưa một dạng `-i` vào script đa nền tảng rồi mặc định nó chạy đúng ở mọi nơi. Nếu file quan trọng, nên chủ động **ghi tệp mới + kiểm chứng** và quản lý backup theo chính sách thay vì dựa vào chỉnh tại chỗ.

## 10. Tạo một buổi thực hành an toàn bằng dữ liệu tự sinh

Để không ghi đè log thật, có thể tạo **thư mục tạm riêng** và thử ba công cụ:

```bash
(
  demo_dir="$(mktemp -d)" || exit 1
  trap 'rm -r -- "$demo_dir"' EXIT

  input="$demo_dir/app.log"
  output="$demo_dir/report.txt"

  printf '%s\n' \
    '2026-12-01 INFO api started' \
    '2026-12-02 ERROR api timeout' \
    '2026-12-02 ERROR worker disk' \
    '2026-12-03 WARN api retry' \
    '2026-12-04 ERROR api unavailable' > "$input"

  # 1. grep giữ dòng ERROR
  # 2. sed đổi nhãn ERROR thành FAIL
  # 3. awk lấy trường dịch vụ, rồi sort cho thứ tự ổn định
  grep -F ' ERROR ' "$input" |
    sed 's/ ERROR / FAIL /' |
    awk '{ print $3 }' |
    sort > "$output"

  printf 'Báo cáo dịch vụ có lỗi:\n'
  cat < "$output"
)
```

Kết quả:

```text
Báo cáo dịch vụ có lỗi:
api
api
worker
```

Giải thích:

1. `mktemp -d` tạo thư mục tạm mới; không ghi vào file thật.
2. `trap ... EXIT` dọn thư mục do ví dụ vừa tạo. Dấu `(...)` giới hạn trap và các biến trong **subshell**.
3. `grep` lọc hai/ba dòng phù hợp theo mẫu chuỗi cố định.
4. `sed` đổi nhãn `ERROR` thành `FAIL`, nhưng không đổi trường thứ ba.
5. `awk` lấy `$3`, tên dịch vụ.
6. `sort` ổn định thứ tự hiển thị theo quy tắc locale của máy.
7. `> "$output"` là **thao tác ghi đè tệp báo cáo trong thư mục tạm**, không phải tác dụng của chính `awk`.

Khi đưa workflow vào sản xuất, hãy xem lại việc cần giữ nhãn lỗi hay không. Nếu mục tiêu chỉ là lấy dịch vụ có lỗi, `sed` ở giữa **không đóng góp cho kết quả cuối** và có thể được bỏ để giảm công đoạn.

## 11. Khi dữ liệu là CSV, TSV, JSON hoặc nhị phân

Đừng dùng cùng một mẹo chia chuỗi cho mọi định dạng.

### 11.1. CSV có quoting không tương đương `awk -F,`

CSV có thể chứa:

```csv
service,message,count
api,"timeout, retry",3
worker,"disk, read error",2
```

Nếu dùng:

```bash
# Ví dụ minh họa hạn chế, KHÔNG phải parser CSV đầy đủ:
awk -F ',' '{ print $2 }' data.csv
```

trường `$2` của dòng `api,"timeout, retry",3` có thể chỉ là `"timeout`, vì `awk -F,` tách ở **mọi dấu phẩy**, kể cả dấu phẩy bên trong dấu nháy kép. Nó cũng không giải quyết chuẩn CSV về escape dấu nháy hoặc bản ghi nhiều dòng.

**Giải pháp:** dùng thư viện/parser CSV đúng chuẩn, hoặc `Import-Csv` trong PowerShell. `awk` vẫn phù hợp cho dữ liệu đã được đảm bảo là **text phân tách đơn giản**, khi dấu phân cách không xuất hiện trong giá trị.

### 11.2. JSON cần parser biết cấu trúc

```json
{"service":"api","level":"ERROR","message":"timeout"}
```

`grep '"level":"ERROR"'` chỉ khớp một **cách trình bày văn bản**, có thể thất bại khi có khoảng trắng, thay đổi thứ tự trường, escape hoặc dữ liệu JSON nhiều dòng.

Với JSON, dùng một công cụ hiểu cấu trúc như `jq` (nếu được cài), thư viện của ứng dụng hoặc `ConvertFrom-Json` trong PowerShell. Không dùng `sed` để sửa các trường JSON cần giữ đúng cú pháp nếu không có bước parse/serialize và xác minh.

### 11.3. Tệp nhị phân, NUL và encoding

Các công cụ text dựa trên dòng có giới hạn khác nhau với dữ liệu chứa **byte NUL**, newline lạ, CRLF và encoding không hợp lệ. Một số triển khai `grep` có chính sách đặc biệt với file nhị phân; `sed`/`awk` cũng phụ thuộc encoding, locale và runtime.

Không chuyển tệp nhị phân qua các lệnh text mà kỳ vọng **từng byte** được bảo toàn. Với dữ liệu nhị phân hoặc record delimiter đặc biệt, dùng công cụ/API thiết kế cho định dạng đó.

## 12. PowerShell: công cụ tương ứng cho lọc và biến đổi

PowerShell thường truyền **đối tượng** qua pipeline. Khi xử lý file text, bạn có thể dùng `Get-Content` để tạo các chuỗi theo dòng; khi cần báo cáo, PowerShell có thể làm việc trực tiếp với đối tượng có thuộc tính.

| Nhiệm vụ | Bash/Unix | PowerShell thường dùng |
| --- | --- | --- |
| Tìm dòng theo regex | `grep -E` | `Select-String -Pattern` |
| Lọc dòng theo điều kiện | `grep`, `awk` | `Where-Object`, `Select-String` |
| Đổi văn bản theo regex | `sed 's/.../.../'` | Toán tử `-replace` |
| Đổi chuỗi **literal** | Logic riêng, công cụ phù hợp | Phương thức `.Replace(old,new)` của `[string]` |
| Áp dụng biến đổi từng phần tử | `sed`, `awk` | `ForEach-Object` |
| Chọn thuộc tính của đối tượng | `awk '{print $2}'` cho text | `Select-Object -Property ...` |
| Đếm, nhóm theo thuộc tính | Mảng kết hợp `awk` | `Group-Object`, `Measure-Object` |
| Đọc dữ liệu CSV có cấu trúc | Parser CSV chuyên dụng | `Import-Csv` |
| Đọc dữ liệu JSON có cấu trúc | Parser JSON chuyên dụng | `ConvertFrom-Json` |

**Không có ánh xạ 1–1 tuyệt đối.** `Select-String` xuất đối tượng `MatchInfo` (có thuộc tính `Line`, `LineNumber`...), khác với `grep` thường in văn bản thuần. `Import-Csv` tạo đối tượng có thuộc tính cột, không phải một chuỗi mà `$1`, `$2` là trường.

### 12.1. Lọc dòng bằng `Select-String`

```powershell
@(
    'INFO api ready'
    'ERROR api timeout'
    'ERROR worker disk'
) | Select-String -Pattern '^ERROR '
```

`Select-String` nhận các chuỗi đầu vào và tìm theo **regex .NET**. Khi dùng với file:

```powershell
Select-String -LiteralPath './app.log' -Pattern 'ERROR' |
    Select-Object LineNumber, Line
```

Đối tượng `MatchInfo` chứa số dòng và nội dung dòng. Chọn `Line` khi cần **chuỗi thuần**:

```powershell
Select-String -LiteralPath './app.log' -Pattern 'ERROR' |
    ForEach-Object { $_.Line }
```

`Select-String` thường tìm **không phân biệt hoa/thường theo mặc định** trong PowerShell; khi cần phân biệt, dùng `-CaseSensitive`. Ngược lại, `grep` mặc định thường phân biệt hoa/thường và dùng `-i` để bỏ qua. Một phép chuyển đổi từ Bash sang PowerShell phải chú ý khác biệt này.

### 12.2. Dùng `Where-Object` khi đã có chuỗi hoặc đối tượng

```powershell
@(
    'INFO api ready'
    'ERROR api timeout'
    'WARN worker retry'
) | Where-Object { $_ -like 'ERROR *' }
```

Toán tử `-like` là **wildcard matching** của PowerShell, không phải regex. `-match` mới dùng regex:

```powershell
@('ERROR api', 'WARN worker') |
    Where-Object { $_ -match '^ERROR ' }
```

PowerShell có những toán tử phân biệt hoa/thường như `-cmatch`, `-clike` khi đó là yêu cầu dữ liệu. Không mặc định rằng `-like`, `-match`, `grep -E` hay `findstr` cùng một cú pháp mẫu.

### 12.3. Thay văn bản bằng `-replace` hoặc `.Replace()`

```powershell
'ERROR api ERROR worker' -replace 'ERROR', 'FAIL'
```

Thường tạo `FAIL api FAIL worker`. `-replace` của PowerShell dùng **regex .NET**, và theo mặc định thường **không phân biệt hoa/thường**; dùng `-creplace` khi cần phân biệt.

Khi muốn thay **chuỗi nguyên văn**, tránh regex:

```powershell
$text = 'api.v1'
$updated = $text.Replace('api.v1', 'api-v2')
$updated
```

Trong ví dụ trên, dấu `.` là ký tự bình thường của chuỗi đầu vào; `.Replace()` là phương thức literal của .NET, không coi `.` là wildcard như regex. Kết quả là `api-v2`.

Không truyền một mẫu regex do người dùng cung cấp vào `-replace` nếu yêu cầu chỉ là tìm chuỗi cố định, trừ khi bạn đã xác thực và escape đúng theo hợp đồng.

### 12.4. Nhóm và đếm bằng pipeline đối tượng

```powershell
$events = @(
    [pscustomobject]@{ Level = 'ERROR'; Service = 'api' }
    [pscustomobject]@{ Level = 'WARN';  Service = 'worker' }
    [pscustomobject]@{ Level = 'ERROR'; Service = 'api' }
    [pscustomobject]@{ Level = 'ERROR'; Service = 'worker' }
)

$events |
    Where-Object { $_.Level -eq 'ERROR' } |
    Group-Object -Property Service |
    Sort-Object -Property Name |
    Select-Object Name, Count
```

Kết quả có hai nhóm `api` (2) và `worker` (1). Đây là cách xử lý **dựa trên thuộc tính**, không phải tách dòng bằng dấu cách rồi dùng `$2` như `awk`.

### 12.5. CSV: dùng `Import-Csv` khi file thực sự là CSV

```powershell
# Giả sử dữ liệu có header Service,Level,Count
Import-Csv -LiteralPath './events.csv' |
    Where-Object { $_.Level -eq 'ERROR' } |
    Group-Object -Property Service |
    Select-Object Name, Count
```

`Import-Csv` có khả năng phân tích các trường **được quote theo cú pháp CSV**, phù hợp hơn `awk -F,` cho CSV thông thường. Tuy nhiên, tên cột, dấu phân cách, encoding và dữ liệu sai chuẩn vẫn cần kiểm tra; `Import-Csv` không có nghĩa mọi file có đuôi `.csv` đều hợp lệ.

### 12.6. Ghi file trong PowerShell không đồng nghĩa giữ nguyên byte

```powershell
Get-Content -LiteralPath './input.txt' |
    Where-Object { $_ -match 'ERROR' } |
    Set-Content -LiteralPath './errors.txt' -Encoding UTF8
```

Lệnh trên **ghi đè** file `errors.txt` theo quy tắc văn bản của PowerShell. Cách chọn UTF-8, BOM và newline **khác nhau giữa Windows PowerShell 5.1 và PowerShell 7+**. Nếu yêu cầu bảo toàn byte hoặc định dạng file chính xác, hãy chọn API/encoding thích hợp và xác minh dữ liệu đầu ra.

Tránh đọc và ghi **cùng một tệp** theo pipeline mà không có cơ chế tạo tệp tạm được kiểm soát.

## 13. CMD/Windows: `findstr`, `find`, `for /F` và giới hạn

Trên CMD, `grep`, `sed`, `awk` không phải các lệnh nội bộ tiêu chuẩn. Có thể có chúng nếu cài Git Bash, MSYS2, WSL hoặc một bộ công cụ ngoài, nhưng đừng mặc định máy Windows thuần có đủ ba lệnh.

| Nhu cầu | Công cụ CMD/Windows thường gặp | Giới hạn |
| --- | --- | --- |
| Tìm dòng chứa chuỗi | `find` | Tìm chuỗi đơn giản, không như regex POSIX |
| Tìm dòng theo mẫu | `findstr` | Hỗ trợ một tập regex riêng, không tương đương ERE/.NET |
| Xử lý từng dòng/tách token | `for /F` trong batch | Phụ thuộc quoting, dấu phân cách, loại bỏ dòng trống |
| Biến đổi chuỗi ngắn | Thay thế biến `%var:old=new%` trong CMD | Không phải stream editor tổng quát |
| Phân tích CSV/JSON có cấu trúc | PowerShell hoặc chương trình chuyên dụng | CMD không có parser dữ liệu cấu trúc đầy đủ |

### 13.1. Dùng `findstr` để lọc dòng

```bat
REM Tìm ERROR trong một tệp; /N in số dòng, /I không phân biệt chữ hoa.
findstr /N /I /C:"ERROR" "app.log"
```

`/C:"ERROR"` cung cấp mẫu một cách rõ ràng; khi cần tìm chuỗi **chứa dấu cách**, dạng `/C:"..."` hữu ích hơn cách viết nhiều từ không quote.

`findstr /R` bật chế độ regex theo cú pháp riêng của `findstr`, nhưng **không hỗ trợ đầy đủ nhóm, lượng từ và tính năng POSIX ERE hoặc .NET**. Không sao chép nguyên biểu thức `grep -E` phức tạp sang `findstr /R`.

### 13.2. `for /F` đọc dữ liệu theo quy tắc batch

Ví dụ trong **file `.cmd`/`.bat`**:

```bat
@echo off
for /F "usebackq tokens=1,2 delims=," %%A in ("events-simple.csv") do (
    echo Service=%%A Count=%%B
)
```

Đây là demo cho dữ liệu kiểu `api,3` **rất đơn giản**, không phải CSV parser:

- `for /F` có thể **bỏ qua dòng rỗng** và có quy tắc dòng chú thích (`eol`) tùy thiết lập.
- Dấu phân cách đặt trong `delims` khiến các trường được tách theo quy tắc token của CMD.
- Giá trị chứa dấu phẩy được quote như CSV **không được phân tích chính xác** chỉ nhờ `tokens`.
- Gõ lệnh `for` trực tiếp trong CMD tương tác thường dùng `%A` thay vì `%%A` trong batch.

Với dữ liệu quan trọng hoặc nhiều cột, **PowerShell + Import-Csv** hoặc một parser chuyên dụng thường đáng tin cậy hơn.

## 14. Chọn đúng công cụ theo dữ liệu và mục tiêu

| Tình huống | Lựa chọn thường phù hợp | Vì sao |
| --- | --- | --- |
| Lọc log có chứa một chuỗi cố định | `grep -F`, `Select-String -SimpleMatch` | Tránh diễn giải regex không cần thiết |
| Tìm nhiều mẫu regex ở file text | `grep -E`, `Select-String` | Mạnh về chọn dòng theo mẫu |
| Thay một từ/nhãn trong văn bản | `sed`, PowerShell `-replace` | Mạnh về biến đổi |
| Thay **literal** có ký tự regex đặc biệt | API literal (`.Replace` trong PowerShell) | Tránh sai do escape |
| Lấy cột từ text phân cách đơn giản | `awk -F ...` | Đọc trường và điều kiện trên trường |
| Đếm/tổng hợp theo nhóm trong text đơn giản | `awk` | Có biến, số học, mảng kết hợp |
| Lọc/nhóm theo thuộc tính đối tượng | `Where-Object`, `Group-Object` | Không cần tách text thành cột thủ công |
| CSV với quote/escape | `Import-Csv` hoặc thư viện CSV | Hiểu cấu trúc bản ghi CSV |
| JSON | `jq`, `ConvertFrom-Json`, thư viện JSON | Hiểu object/array thay vì khớp text |
| Tìm trong mã nguồn lớn | `rg` nếu có hoặc `grep` phù hợp | Hỗ trợ workflow tìm kiếm theo file |
| Chạy script trên POSIX `sh` tối giản | `grep`, `sed`, `awk` theo tính năng chuẩn | Tránh extension phụ thuộc GNU |
| CMD Windows chỉ có sẵn công cụ hệ thống | `findstr`, `for /F` cho tác vụ nhỏ | Hạn chế regex và parsing cần biết trước |

**Quy tắc lựa chọn nhanh:** nếu câu hỏi là **“dòng nào?”**, nghĩ đến `grep`; nếu là **“đổi đoạn nào?”**, nghĩ đến `sed`; nếu là **“trường nào, tính gì?”**, nghĩ đến `awk`. Khi dữ liệu đã có **schema**, hãy dùng parser đúng schema thay vì cưỡng ép mọi thứ thành grep/sed/awk.

## 15. Mã thoát, pipeline và phát hiện lỗi

Một pipeline:

```bash
grep 'ERROR' app.log | sed 's/ERROR/FAIL/' | awk '{ print $3 }'
```

có thể có vấn đề ngay cả khi không in lỗi ra màn hình:

- `grep` không tìm thấy dòng nào và trả `1` (đây có thể là **kết quả bình thường**, không phải lỗi nghiệp vụ).
- `grep` không mở được file; lỗi thường đi ra **stderr**.
- `sed` lỗi cú pháp.
- `awk` nhận dòng không đúng format.
- Consumer phía sau dừng sớm, có thể khiến producer gặp broken pipe.

Trong Bash, **mã thoát mặc định của pipeline** là trạng thái của **lệnh cuối**. Vì thế `awk` thành công có thể che trạng thái không thành công của `grep`.

### 15.1. Dùng `pipefail` khi phù hợp

```bash
(
  set -o pipefail
  printf '%s\n' 'ERROR api timeout' |
    grep 'ERROR' |
    sed 's/ERROR/FAIL/' |
    awk '{ print $2 }'

  status=$?
  printf 'Mã thoát pipeline: %s\n' "$status"
)
```

`pipefail` là tính năng **Bash**, không phải phần bắt buộc của POSIX `sh`. Khi bật, một lỗi ở stage trước có thể ảnh hưởng trạng thái chung. Tuy nhiên, **`grep` trả `1` vì không khớp** có thể khiến pipeline bị coi là lỗi dù nghiệp vụ chấp nhận “không có bản ghi”.

Do đó, quyết định **“không có dữ liệu có phải lỗi không?”** phải xuất phát từ hợp đồng của script. Đừng bật `pipefail` rồi kết luận mọi mã khác 0 là vấn đề hệ thống.

### 15.2. Kiểm tra từng stage bằng `PIPESTATUS` của Bash

```bash
(
  printf '%s\n' 'INFO api' |
    grep 'ERROR' |
    sed 's/ERROR/FAIL/' |
    awk '{ print $1 }'

  # Chụp ngay mảng trạng thái, trước bất kỳ lệnh nào khác:
  statuses=( "${PIPESTATUS[@]}" )
  printf 'Các mã thoát: %s\n' "${statuses[*]}"
)
```

Kết quả thường phản ánh **bốn stage**, với `grep` trả `1` vì không tìm thấy mẫu và các stage sau có thể trả `0` do chỉ nhận EOF. Với script chạy nghiêm ngặt, kiểm tra từng stage giúp phân biệt **không khớp, lỗi I/O, lỗi cú pháp và thành công thật**.

### 15.3. Tình huống `head` đóng sớm

```bash
# Producer có thể bị SIGPIPE nếu head ngừng đọc trước khi producer ghi xong.
grep 'ERROR' very-large.log | head -n 1
```

`head` chỉ cần một dòng rồi có thể đóng đầu đọc. Với `pipefail`, trạng thái pipeline có thể khác `0` do producer gặp `SIGPIPE`; không phải lúc nào điều đó là lỗi nghiệp vụ. Ngược lại, consumer đóng sớm **vì lỗi thật** cũng có thể khiến producer gặp broken pipe. Hãy xem trạng thái của từng stage và mục tiêu công việc, không bỏ qua mọi mã lỗi bằng `|| true`.

## 16. Một số lỗi phổ biến và cách sửa

| Hiện tượng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| `grep 'api.v1'` khớp cả `apiXv1` | `.` là wildcard trong regex | Dùng `grep -F 'api.v1'` khi tìm literal |
| Mẫu bắt đầu `-` bị coi là option | Parser của `grep` nhận diện tùy chọn | Dùng `grep -e "$pattern"` hoặc `--` khi hỗ trợ |
| `grep` không in gì và trả `1` | Không có dòng khớp | Xem đây là trạng thái dữ liệu hay lỗi theo nghiệp vụ |
| `grep` trả `0` nhưng báo lỗi đọc ở nguồn khác | Có thể dùng `-q` và đã tìm thấy kết quả | Kiểm tra I/O riêng nếu cần bảo đảm đọc hết |
| `sed '2p'` in dòng 2 hai lần | Quên `-n` | Dùng `sed -n '2p'` |
| `sed 's/x/y/'` chỉ thay một chỗ | Thiếu `g` | Dùng `s/x/y/g` nếu muốn mọi lần trong dòng |
| `sed -i` chạy trên Linux nhưng lỗi macOS | Tùy chọn GNU/BSD khác | Dùng cú pháp đúng phiên bản hoặc tệp mới |
| `awk -F,` tách sai CSV | Có dấu phẩy trong trường được quote | Dùng parser CSV đúng chuẩn |
| Kết quả nhóm của awk thay thứ tự | `for (key in array)` không bảo đảm thứ tự | Sắp xếp đầu ra một cách có chủ đích |
| Tổng bị sai khi có giá trị trống/sai kiểu | Phép cộng tự chuyển dữ liệu sang số | Validate schema và số trước khi cộng |
| PowerShell lọc khác `grep` về hoa/thường | `Select-String`/`-match` có mặc định khác | Dùng `-CaseSensitive`, `-cmatch` khi cần |
| Lệnh `-replace` thay sai ký tự đặc biệt | Regex .NET được dùng, không phải literal | Dùng `.Replace()` cho literal |
| `findstr` không hiểu regex sao chép từ `grep -E` | Regex dialect của CMD hạn chế | Viết lại mẫu hoặc dùng PowerShell/công cụ phù hợp |
| Tệp gốc bị rỗng sau pipeline | `> input.txt` cắt rỗng file đang đọc | Dùng tệp mới và xác minh trước khi thay thế |
| Log Unicode bị biến dạng | Locale/encoding/line ending không phù hợp | Đặt encoding có chủ đích, test dữ liệu tiếng Việt |
| CI thấy pipeline thành công dù bước đầu lỗi | Bash mặc định lấy mã stage cuối | Dùng `PIPESTATUS`, `pipefail` và chính sách mã lỗi |

## 17. Bài tập thực hành có lời giải

### Bài 1 — Chọn đúng công cụ

Bạn có tệp log dạng `ngày mức dịch_vụ thông_điệp`. Hãy chọn công cụ chính khi cần: (a) chỉ lấy dòng `ERROR`, (b) đổi `ERROR` thành `FAIL`, (c) đếm lỗi theo dịch vụ.

**Đáp án:** (a) `grep` cho lọc dòng; (b) `sed` cho phép thay text; (c) `awk` cho đọc trường mức/dịch vụ và tăng bộ đếm theo nhóm. PowerShell tương ứng là `Select-String`/`Where-Object`, `-replace`, và `Group-Object` khi dữ liệu đã thành đối tượng.

### Bài 2 — Literal khác regex

```bash
printf '%s\n' 'api.v1' 'apiXv1' |
  grep 'api.v1'
```

**Câu hỏi:** Tại sao cả hai dòng có thể khớp? Sửa lệnh thế nào nếu chỉ tìm đúng `api.v1`?

**Đáp án:** Trong regex, `.` khớp một ký tự bất kỳ. Dùng:

```bash
printf '%s\n' 'api.v1' 'apiXv1' |
  grep -F 'api.v1'
```

### Bài 3 — `grep -c` đếm gì?

```bash
printf '%s\n' 'ERROR ERROR' 'ERROR' 'INFO' | grep -c 'ERROR'
```

**Đáp án:** `2`, vì có **hai dòng khớp**, không phải ba lần xuất hiện của chữ `ERROR`.

### Bài 4 — `sed -n` và thay toàn bộ

```bash
printf '%s\n' 'red red' 'blue' | sed 's/red/green/'
```

**Câu hỏi:** Kết quả là gì? Làm sao thay cả hai chữ `red`?

**Đáp án:** Lệnh gốc in `green red` và `blue`. Dùng `sed 's/red/green/g'` để in `green green` và `blue`.

### Bài 5 — Vì sao `sed '2p'` cho kết quả lặp?

```bash
printf '%s\n' 'a' 'b' 'c' | sed '2p'
```

**Đáp án:** Vì `sed` mặc định tự in mỗi dòng; `2p` còn in dòng thứ hai thêm một lần. Dùng `sed -n '2p'` nếu chỉ muốn một dòng `b`.

### Bài 6 — Tách trường và chọn theo điều kiện

```bash
printf '%s\n' 'api:ERROR:2' 'worker:WARN:3' 'api:ERROR:4' |
  awk -F ':' '$2 == "ERROR" { print $1, $3 }'
```

**Đáp án:** Hai dòng `api 2` và `api 4`. `-F ':'` chia trường; `$2` là mức log, `$1` là dịch vụ, `$3` là số đếm.

### Bài 7 — Tính tổng và trung bình

Đầu vào:

```text
api:100
worker:200
api:300
```

**Yêu cầu:** In tổng và trung bình của trường thứ hai bằng `awk`, có xử lý trường hợp không có bản ghi.

**Đáp án gợi ý:**

```bash
printf '%s\n' 'api:100' 'worker:200' 'api:300' |
  awk -F ':' '
    NF == 2 { sum += $2; n++ }
    END {
      if (n > 0) printf "sum=%g avg=%.2f\n", sum, sum / n
      else print "Không có dữ liệu"
    }'
```

Kết quả `sum=600 avg=200.00`. Với dữ liệu thực, hãy thêm điều kiện xác thực giá trị số thay vì chỉ dựa vào `NF == 2`.

### Bài 8 — Thứ tự của mảng kết hợp awk

```awk
END { for (name in count) print name, count[name] }
```

**Câu hỏi:** Có thể dựa vào thứ tự xuất hiện của các nhóm để so sánh file output trong test không?

**Đáp án:** Không. Thứ tự duyệt khóa mảng không được chuẩn POSIX `awk` bảo đảm. Nếu cần ổn định, cho output qua `sort` với locale được lựa chọn phù hợp hoặc sắp xếp qua một quy trình đã định nghĩa.

### Bài 9 — CSV có dấu phẩy trong giá trị

```csv
api,"timeout, retry",3
```

**Câu hỏi:** Vì sao `awk -F, '{print $2}'` không lấy được trọn thông điệp?

**Đáp án:** `awk -F,` tách tại mọi dấu phẩy, kể cả dấu phẩy **bên trong dấu nháy**. Cần parser CSV đúng chuẩn, chẳng hạn PowerShell `Import-Csv` nếu có header/cấu hình phù hợp.

### Bài 10 — Chuyển sang PowerShell

**Yêu cầu:** Từ một array các chuỗi `'INFO api'`, `'ERROR api'`, `'ERROR worker'`, chỉ giữ chuỗi bắt đầu bằng `ERROR ` và đổi `ERROR` thành `FAIL`.

**Đáp án:**

```powershell
@('INFO api', 'ERROR api', 'ERROR worker') |
    Where-Object { $_ -cmatch '^ERROR ' } |
    ForEach-Object { $_ -creplace '^ERROR ', 'FAIL ' }
```

Đầu ra: `FAIL api` và `FAIL worker`. `-cmatch`/`-creplace` yêu cầu phân biệt hoa/thường, phù hợp với cách so sánh mặc định thường gặp của `grep` khi không bật `-i`.

### Bài 11 — Mã thoát của `grep` và pipeline

```bash
printf '%s\n' 'INFO only' | grep 'ERROR' | sed 's/ERROR/FAIL/'
```

**Câu hỏi:** Nếu không in gì và pipeline trả `0`, có chắc `grep` đã tìm được dòng khớp không?

**Đáp án:** Không. `grep` có thể trả `1` vì **không tìm thấy**, còn `sed` cuối pipeline đọc EOF rồi thành công, nên Bash mặc định lấy mã `0` của `sed`. Dùng `PIPESTATUS` để xem riêng trạng thái `grep` hoặc `pipefail` với chính sách “không khớp là lỗi” nếu đó là yêu cầu.

### Bài 12 — Có nên dùng cả ba lệnh không?

Bạn chỉ cần **đếm số dòng chứa `ERROR`** trong một tệp text đơn giản. Có cần `grep | sed | awk` không?

**Đáp án:** Không. Có thể dùng `grep -c 'ERROR' file.txt` nếu muốn **đếm số dòng khớp**, hoặc `awk '/ERROR/ {n++} END {print n+0}' file.txt` nếu tiện mở rộng điều kiện. Chọn một công cụ đủ đáp ứng giúp giảm số tiến trình và điểm lỗi.

## 18. Ghi nhớ

- **`grep` lọc/tìm dòng**, **`sed` biến đổi văn bản theo luồng**, **`awk` xử lý bản ghi, trường và tổng hợp**. Chọn theo mục tiêu thay vì luôn ghép ba công cụ.
- **Regex có nhiều dialect**: `grep -F` tìm chuỗi literal, `grep -E` dùng ERE, `sed` mặc định thường dùng BRE, `awk` dùng ERE; PowerShell dựa trên .NET regex và CMD `findstr` có cú pháp riêng.
- **Văn bản không có nghĩa là dữ liệu có cấu trúc chuẩn**. CSV có quoting, JSON, Unicode/encoding và nhị phân cần parser/công cụ phù hợp; `awk -F,` không phải CSV parser đầy đủ.
- **Các công cụ thường in stdout**, còn `>` là redirection của shell. Không đọc và ghi đè **cùng một tệp**; kiểm tra phiên bản trước khi dùng `sed -i`.
- **Mã thoát cần được diễn giải theo nghiệp vụ**: `grep` trả `1` khi không khớp, Bash pipeline mặc định lấy trạng thái lệnh cuối; `PIPESTATUS` và `pipefail` giúp nhìn lỗi từng stage nhưng không thay thế chính sách xử lý.
- **Trên PowerShell**, dùng `Select-String`, `Where-Object`, `ForEach-Object`, `Group-Object`, `Import-Csv` theo dạng dữ liệu; trên CMD, `findstr` và `for /F` chỉ đáp ứng một tập nhu cầu text giới hạn.
- Để tự động hóa an toàn, **quote mẫu và đường dẫn, chọn locale/encoding có chủ đích, kiểm thử với dữ liệu giả, quan sát stderr và mã thoát**, rồi mới áp dụng lên tệp thật hoặc pipeline CI.
