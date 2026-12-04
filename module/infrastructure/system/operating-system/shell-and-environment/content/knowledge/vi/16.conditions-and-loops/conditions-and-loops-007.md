# Đọc từng dòng mà không làm biến đổi dữ liệu ngoài ý muốn

Khi đọc một tệp cấu hình hoặc nhật ký bằng vòng lặp shell, bạn thường muốn **xử lý nội dung mỗi dòng đúng như đã được lưu**. Nhưng một đoạn tưởng chừng vô hại như `while read line; do echo $line; done` có thể làm mất khoảng trắng đầu/cuối, diễn giải dấu gạch chéo ngược, tách dòng thành nhiều đối số, mở rộng ký tự `*` thành tên tệp và tự thêm ký tự xuống dòng ở đầu ra. Với tệp cấu hình, dấu cách, dấu backslash và ranh giới bản ghi đôi khi là **dữ liệu có ý nghĩa**, không phải phần trang trí.

Bài này thuộc chương **Điều kiện và vòng lặp** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Bạn sẽ học cách viết vòng lặp đọc từng dòng trong Bash/POSIX `sh`, hiểu chính xác những phần vẫn bị thay đổi, phân biệt xử lý văn bản với bảo toàn byte, và áp dụng nguyên tắc tương ứng trong PowerShell, CMD, pipeline và tự động hóa CI/CD. Những ví dụ dùng tệp demo, có thể kiểm tra được, và ưu tiên phương pháp **không sửa dữ liệu gốc**.

> **Nguyên tắc chính:** Với văn bản được phân tách bằng newline trong Bash, hãy bắt đầu bằng `while IFS= read -r line || [ -n "$line" ]; do ...; done < "$file"`. Nếu cần **giữ nguyên từng byte**, đừng giả định một vòng lặp đọc dòng là phép sao chép byte trung thực: nó bỏ dấu kết thúc dòng, không lưu được NUL trong biến Bash và có thể làm thay đổi kết quả nếu ghi ra không đúng cách.

## 1. “Không biến đổi dữ liệu” có những mức độ nào?

Trước khi chọn cú pháp, cần trả lời **phần nào bắt buộc phải giữ nguyên**:

| Yêu cầu | Ví dụ | Kỹ thuật thường phù hợp |
| --- | --- | --- |
| Không mất khoảng trắng đầu/cuối mỗi dòng | `"  name  "` | `IFS= read -r` trong Bash/POSIX |
| Không diễn giải backslash | `C:\logs\app.txt` | `read -r` |
| Không tách thành nhiều từ hoặc glob lại | `*.csv`, `hello world` | Quote `"$line"` ở nơi dùng |
| Không bỏ dòng cuối thiếu LF | Tệp kết thúc ngay sau chữ `DONE` | Kiểm tra nội dung còn lại khi `read` trả nonzero |
| Giữ phân biệt LF với CRLF | `\n` so với `\r\n` | Xác định newline; tránh tự chuẩn hóa |
| Giữ nguyên newline cuối file | Có/không có một byte LF cuối | Phân biệt kết quả `read` thành công với EOF còn dữ liệu |
| Giữ mọi byte, kể cả NUL | Tệp nhị phân | Byte-stream copy hoặc API xử lý byte |
| Giữ cấu trúc bản ghi CSV/JSON | Trường CSV chứa newline | Parser có hiểu định dạng |

Một yêu cầu “đọc từng dòng” thường có nghĩa **trích nội dung giữa các dấu newline**. Phép đọc dòng vốn đã **tiêu thụ dấu phân cách**. Do đó, **nội dung biến `line` không giống toàn bộ dãy byte của dòng vật lý gốc**. Bạn phải xác định có cần tái tạo dấu kết thúc khi ghi ra không.

### 1.1. Ví dụ một file nhìn giống nhau nhưng byte khác nhau

```text
File A (có LF cuối):      hello\n
File B (không LF cuối):   hello
File C (CRLF):           hello\r\n
File D (có hai LF):      hello\n\n
```

Một vòng đọc và ghi `printf '%s\n' "$line"` có thể tạo nội dung **giống File A** từ File B, bởi nó luôn thêm LF sau nội dung. Tương tự, nếu trong mã bạn tự cắt CR cuối dòng, File C sẽ biến thành dạng LF. Những phép biến đổi có thể đúng khi **chuẩn hóa có chủ đích**, nhưng sai nếu yêu cầu là **bảo toàn dữ liệu**.

## 2. Vì sao `while read line; do echo $line; done` nguy hiểm?

Xem ví dụ **không nên dùng** với dữ liệu không kiểm soát:

```bash
# Ví dụ CỐ TÌNH SAI để phân tích, không áp dụng cho dữ liệu thật.
while read line; do
  echo $line
done < ./input.txt
```

Có ít nhất bốn rủi ro khác nhau:

1. `read` không có `-r` có thể xử lý dấu `\` như ký tự escape.
2. `read` không có `IFS=` có thể tách hoặc bỏ khoảng trắng đầu/cuối theo quy tắc `IFS`.
3. `$line` **không quote** nên có thể bị **word splitting** và **pathname expansion** khi đứng trong đối số lệnh.
4. `echo` có các khác biệt về hành vi với chuỗi `-n` hoặc backslash giữa các shell, và thường thêm newline.

Giả sử file chứa văn bản:

```text
␠␠one␠␠two␠␠
C:\temp\report.txt
*.log
-n hello
```

Trong minh họa, mỗi ký hiệu `␠` đại diện **một dấu cách thực tế** (kể cả hai dấu cách cuối dòng); bản thân ký hiệu này không phải ký tự của dữ liệu gốc.

Đoạn sai ở trên có thể tạo kết quả khác dữ liệu gốc: mất khoảng trắng, mất backslash, liệt kê tên file thay vì in literal `*.log`, hoặc xử lý `-n` như tùy chọn của `echo`.

**Đừng xử lý bốn lỗi trên bằng cách chỉ thay một từ.** Cần kết hợp cách đọc đúng và cách sử dụng biến đúng.

## 3. Mẫu Bash/POSIX `IFS= read -r`

Mẫu nền tảng:

```sh
while IFS= read -r line || [ -n "$line" ]; do
  printf '%s\n' "$line"
done < ./input.txt
```

Trong Bash, có thể dùng `[[ -n "$line" ]]` thay cho `[ -n "$line" ]`, nhưng dạng `[ ... ]` trên đây dễ dùng với POSIX `sh`.

| Thành phần | Vai trò | Nếu bỏ đi |
| --- | --- | --- |
| `IFS=` | Đặt IFS rỗng **cho chính lệnh `read`** | Các khoảng trắng rìa có thể bị cắt |
| `read -r` | Không coi backslash là escape | `\` có thể mất hoặc thay đổi cách kết hợp dòng |
| `line` | Biến giữ nội dung của lần đọc hiện tại | Nếu đọc vào nhiều biến, có thể xảy ra tách trường |
| `|| [ -n "$line" ]` | Chấp nhận dòng cuối có nội dung nhưng thiếu LF | Có thể bỏ mất dòng cuối |
| `done < ./input.txt` | Mở file làm stdin của vòng lặp | Nếu dùng pipe, phạm vi biến và mã lỗi thay đổi |
| `printf '%s\n' "$line"` | Xuất một đối số dữ liệu theo format cố định | `echo $line` có thể biến đổi dữ liệu |

### 3.1. `IFS=` không có nghĩa xóa `IFS` của toàn script

`IFS= read -r line` đặt `IFS` trong **môi trường của lần gọi `read`**, để không tự tách trường theo whitespace. Nó không yêu cầu thay đổi dài hạn biến `IFS` toàn cục bằng `IFS=''`.

Nếu một đoạn script khác dùng `IFS` để tách dữ liệu theo một delimiter cụ thể, thay đổi global `IFS` không được kiểm soát có thể ảnh hưởng các câu lệnh sau. Vì vậy, giữ cấu hình đọc dòng **cục bộ** thường dễ kiểm tra hơn.

### 3.2. Tại sao luôn cần `-r` khi nội dung là dữ liệu?

Không có `-r`, dấu backslash trong văn bản có thể được `read` diễn giải để escape ký tự tiếp theo; backslash trước newline còn có thể tạo **line continuation**, khiến hai dòng vật lý bị ghép trong một lần đọc.

Ví dụ tên đường dẫn Windows:

```text
C:\data\reports\2026
```

Muốn giữ nguyên dấu gạch chéo ngược như dữ liệu, dùng:

```sh
IFS= read -r line
```

Khi bạn thực sự **muốn** `read` diễn giải backslash thành cú pháp, đó là một kiểu parser khác và phải được nêu rõ trong hợp đồng dữ liệu. Đừng để chế độ mặc định quyết định âm thầm.

## 4. Dùng `printf` thay `echo` để giữ nội dung làm dữ liệu

Đầu ra đáng dự đoán trong Bash và POSIX shell:

```sh
printf '%s\n' "$line"
```

Chuỗi format `'%s\n'` là hằng số, còn `"$line"` là dữ liệu. Nó không biến nội dung `$line` thành format của `printf`, kể cả khi dòng chứa `%s`, `\n` hoặc chuỗi bắt đầu bằng `-n`.

Không nên viết:

```sh
# CỐ TÌNH SAI: dữ liệu được dùng làm format.
printf "$line"
```

Nếu `line` chứa `%s` hoặc `\`, phần nội dung có thể được `printf` diễn giải theo format, làm thay đổi kết quả.

Một so sánh:

```bash
line='-n \t %s *.log'

# Dùng dữ liệu như đúng một đối số:
printf '%s\n' "$line"

# Không phù hợp để giữ nguyên dữ liệu:
# echo $line
# printf "$line"
```

### 4.1. Quote biến khi truyền sang chương trình khác

```bash
# Một đối số được giữ nguyên:
some_tool "$line"

# Không an toàn khi chuỗi tùy ý:
# some_tool $line
```

`some_tool` là tên minh họa. Trong Bash, `"$line"` ngăn word splitting và pathname expansion của giá trị. Nó **không tự làm dữ liệu vô hại với chương trình đích**: nếu chương trình tự coi đối số bắt đầu bằng dấu `-` là option, bạn còn phải theo giao diện của công cụ (ví dụ dùng `--` nếu công cụ hỗ trợ).

### 4.2. Không dùng `eval` với từng dòng dữ liệu

```bash
# CỐ TÌNH KHÔNG CHẠY:
# eval "$line"
```

`eval` diễn giải **nội dung dòng thành mã shell**, thay vì giữ nó là dữ liệu. Với tệp có thể bị chỉnh sửa bởi người khác, đây có thể là lỗ hổng command injection. Quoting đúng giúp bảo vệ ranh giới đối số, nhưng khi bạn chủ động gọi `eval`, bạn đã yêu cầu shell phân tích lại nội dung thành lệnh.

**Quy tắc:** Đọc một dòng **không có nghĩa** nên chạy dòng đó như một câu lệnh. Nếu file là cấu hình, dùng parser định dạng cấu hình; không `source`/`eval` nội dung chưa tin cậy.

## 5. Dòng cuối không có newline: `read` trả thất bại nhưng có thể đã đọc dữ liệu

Trong Bash và POSIX shell, `read` thông thường trả `0` khi đã đọc được một dòng có dấu phân cách newline, và **có thể trả khác `0` khi gặp EOF trước newline**. Tuy nhiên, biến đích có thể **vẫn chứa phần dữ liệu cuối cùng**.

Ví dụ tệp có đúng hai dòng văn bản, trong đó dòng thứ hai **không có ký tự LF ở cuối**:

```text
first\n
second
```

Vòng lặp đơn giản:

```sh
while IFS= read -r line; do
  printf '[%s]\n' "$line"
done < ./input.txt
```

có thể chỉ in `[first]` vì `read` ở lượt lấy `second` trả mã nonzero do không gặp LF, khiến thân vòng lặp không được chạy với giá trị đã đọc.

### 5.1. Cách phổ biến để không bỏ dòng cuối

```sh
while IFS= read -r line || [ -n "$line" ]; do
  printf '[%s]\n' "$line"
done < ./input.txt
```

Trong điều kiện:

1. Nếu `read` trả `0`, vế `[ -n "$line" ]` không cần đánh giá; dòng được xử lý.
2. Nếu `read` trả nonzero ở EOF, vế thứ hai kiểm tra **nội dung còn lại trong `line`**.
3. Nếu còn văn bản, thân vòng lặp chạy thêm một lần.
4. Nếu không còn văn bản, vòng lặp dừng.

Đây là mẫu dành cho **text line-based**. Nó không tự phân biệt mọi lỗi đọc I/O với EOF. Khi dữ liệu quan trọng yêu cầu phát hiện lỗi I/O chi tiết hoặc phân biệt thiếu newline với dữ liệu hỏng, dùng API có khả năng báo lỗi rõ, kết hợp xác minh trạng thái và tính toàn vẹn nguồn.

### 5.2. Dòng trống và file rỗng

Ví dụ các trường hợp:

| Nội dung byte của file | Số lần lặp của mẫu ở mục 5.1 | Ghi chú |
| --- | ---: | --- |
| File không có byte nào | 0 | EOF ngay từ đầu |
| `abc\n` | 1 | Có một dòng kết thúc bằng LF |
| `abc` | 1 | Dòng cuối thiếu LF vẫn xử lý |
| `\n` | 1 | Một dòng rỗng, `read` trả thành công |
| `abc\n\n` | 2 | Dòng thứ hai rỗng vẫn được xử lý |
| `abc\nxyz` | 2 | Dòng cuối thiếu LF vẫn được xử lý |

**Phân biệt dòng rỗng và không có dòng:** `[ -n "$line" ]` chỉ quyết định **lượt ở EOF không có newline**, không bỏ mọi dòng rỗng. Khi `read` đã đọc một newline, điều kiện đầu tiên thành công ngay cả khi `line` rỗng.

### 5.3. Không tự suy rằng vòng đọc nguyên gốc giữ lại dấu xuống dòng

Trong biến `line`, delimiter `\n` **đã bị tiêu thụ**. Nếu bạn viết:

```sh
printf '%s\n' "$line"
```

bạn đang tạo ra **một LF mới**. Với yêu cầu xử lý từng record văn bản, điều đó thường ổn. Nhưng nếu đầu vào có dòng cuối thiếu LF mà đầu ra bắt buộc giống byte-for-byte, kết quả đã khác.

## 6. Khi cần bảo toàn trạng thái có/không có LF ở cuối

Trong Bash, có thể phân biệt `read` thành công với trường hợp EOF còn văn bản và tái tạo cách kết thúc dòng khi ghi lại.

Ví dụ **cho tệp văn bản không chứa NUL**:

```bash
input_file='./input.txt'
output_file='./output.txt'

# File output sẽ được tạo mới hoặc ghi đè.
while :; do
  if IFS= read -r line; then
    # read thấy một dấu LF: ghi nội dung và LF.
    printf '%s\n' "$line"
  else
    # Không có LF trước EOF: phần dữ liệu còn lại (nếu có)
    # được ghi mà KHÔNG tự thêm LF.
    if [[ -n "$line" ]]; then
      printf '%s' "$line"
    fi
    break
  fi
done < "$input_file" > "$output_file"
```

Ví dụ giữ nguyên **việc dòng cuối có LF hay không**, khi:

- Đầu vào là văn bản line-based được Bash biểu diễn được.
- Các ký tự khác không bị biến đổi trong thân vòng lặp.
- Phép đọc diễn ra bình thường, không có lỗi I/O hoặc tệp bị thay đổi bất ngờ.
- Đầu ra được ghi vào file **khác** đầu vào.

**Không sử dụng cùng đường dẫn** cho cả `input_file` và `output_file`: `> "$output_file"` có thể truncate file **trước khi vòng đọc bắt đầu**, phá dữ liệu nguồn. Nếu mục tiêu là sao chép nguyên văn một tệp, công cụ sao chép byte như `cp` thường an toàn và đơn giản hơn vòng shell.

### 6.1. Giới hạn quan trọng: không phải một phép copy nhị phân

Mẫu trên không phải giải pháp copy mọi byte. Biến Bash **không lưu được byte NUL (`0x00`)** và các phiên bản Bash hiện đại có thể bỏ qua NUL khi đọc vào biến. Ngoài ra, vòng đọc shell không cung cấp cơ chế xác minh trạng thái I/O, metadata hay tính nhất quán của tệp giống một công cụ sao chép chuyên dụng.

Nếu yêu cầu là **file output giống byte-for-byte file input**, ưu tiên một công cụ sao chép byte đúng chuẩn hoặc API byte stream, và kiểm tra tính toàn vẹn theo yêu cầu. Chỉ dùng vòng dòng khi bạn **thực sự muốn xử lý từng dòng văn bản**.

## 7. CRLF, LF và ký tự carriage return

Trên Unix, `read` với delimiter newline thường cắt `\n` nhưng để lại byte `\r` ở cuối nội dung dòng nếu file có **CRLF**:

```text
Input bytes:  61 62 63 0d 0a
Text view:    a  b  c  \r \n
read result:  "abc\r"
```

Vì vậy, thao tác:

```bash
while IFS= read -r line || [[ -n "$line" ]]; do
  printf '<%s>\n' "$line"
done < ./windows.txt
```

có thể in một ký tự CR trước `>`, ảnh hưởng kiểm tra chuỗi và cách terminal hiển thị. **Đó chưa phải lỗi của `IFS= read -r`**: nó đang giữ CR như dữ liệu vì chỉ được yêu cầu cắt LF.

### 7.1. Chỉ bỏ CR khi yêu cầu là chuẩn hóa CRLF

Nếu hợp đồng đầu vào chắc chắn dùng CRLF và bạn muốn chuyển thành LF, có thể loại **một CR ở cuối** dòng bằng cú pháp Bash:

```bash
while IFS= read -r line || [[ -n "$line" ]]; do
  line=${line%$'\r'}
  printf '%s\n' "$line"
done < ./windows.txt
```

Cú pháp `$'\r'` và thao tác parameter expansion như trên cần shell hỗ trợ tương ứng; ví dụ cụ thể dành cho Bash. **Đây là một phép biến đổi có chủ đích**, không thuộc chế độ “giữ nguyên dữ liệu”. Nếu một record hợp lệ được phép kết thúc bằng CR không phải delimiter, việc cắt bừa có thể làm sai dữ liệu.

Trong POSIX `sh`, nếu thật sự cần chuyển đổi CRLF hàng loạt, dùng một công cụ chuyển đổi văn bản phù hợp và xác định encoding; đừng suy rằng mọi shell có cú pháp `$'\r'` như Bash.

### 7.2. UTF-8 BOM và encoding

Một số file văn bản có **UTF-8 BOM** ở đầu, tức chuỗi byte `EF BB BF`. Bash `read` không tự biết ý nghĩa BOM: các byte này có thể trở thành **một phần nội dung dòng đầu tiên**. Điều đó có thể khiến một phép so sánh `"HEADER"` với nội dung dòng đầu không khớp.

Không tự loại BOM nếu yêu cầu byte fidelity; nếu đầu vào được định nghĩa rõ là UTF-8 có BOM và mục tiêu là parse text, hãy xử lý BOM **một lần ở đầu file** theo parser/encoding được chọn.

**Quy tắc:** Đừng lẫn ba việc: đọc dòng, giải mã encoding và chuẩn hóa line ending. Chúng là các quyết định riêng và đều có thể làm dữ liệu thay đổi.

## 8. Khoảng trắng, tab và dòng có toàn whitespace

Xem hai dòng:

```text
␠␠key=value␠␠
\tkey=value\t
```

Ở đây `␠` biểu diễn **một dấu cách**, còn `\t` minh họa **một ký tự tab**. Trong file thực tế, chúng là whitespace, không phải các ký tự dùng để hiển thị trong ví dụ.

Nếu dữ liệu có ý nghĩa định dạng (indentation trong file cấu hình, whitespace trong log, file patch), bỏ whitespace có thể khiến bản ghi không còn đúng.

Mẫu an toàn để **xem** nội dung mà không tự tách bởi shell:

```sh
while IFS= read -r line || [ -n "$line" ]; do
  printf '<%s>\n' "$line"
done < ./input.txt
```

Nhưng ký tự tab **có thể bị terminal hiển thị thành nhiều cột**, khiến mắt thường khó kiểm tra. Dùng công cụ quan sát byte khi cần:

```bash
od -An -tx1 ./input.txt
```

Lệnh `od` ở đây chỉ đọc file và hiển thị hex; nó không sửa dữ liệu gốc. Nếu file có dữ liệu nhạy cảm, tránh in toàn bộ nội dung hoặc hex dump vào log công khai.

### 8.1. `read` vào nhiều biến là một kiểu parse, không phải bảo toàn nguyên dòng

```bash
# Phù hợp khi CHỦ ĐÍCH tách trường; không phù hợp để giữ nguyên dòng:
IFS=: read -r user shell home
```

Khi dùng nhiều biến, `read` áp dụng quy tắc tách trường theo `IFS` và phần còn lại theo cơ chế của shell. Nó **không** còn giữ nguyên một chuỗi dòng duy nhất. Nếu muốn parse cấu trúc cụ thể như CSV, JSON hoặc nội dung có escape, cần parser đúng định dạng thay vì chỉ trông chờ `IFS`.

### 8.2. Đừng dùng unquoted `$line` ở vị trí lệnh

```bash
line='*.txt two words'

printf '<%s>\n' "$line"  # Một đối số duy nhất.
# printf '<%s>\n' $line # Có thể tách thành nhiều đối số và mở rộng glob.
```

Nếu dòng bắt đầu bằng dấu `-`, ngay cả khi quote, một chương trình ngoài có thể giải nghĩa nó như option. Hãy chọn giao diện ứng dụng cho phép **dữ liệu literal**, dùng `--` khi thích hợp và tuyệt đối tránh xây dựng lệnh thực thi bằng cách nối chuỗi rồi `eval`.

## 9. Vòng lặp trong pipeline và biến mất sau khi đọc

Cú pháp sau nhìn giống đọc tuần tự:

```bash
count=0

cat ./input.txt | while IFS= read -r line; do
  ((count += 1))
done

printf 'Count outside loop: %d\n' "$count"
```

Trong Bash thông thường, các stage của pipeline chạy trong **môi trường thực thi riêng** (thường là subshell). Lệnh tăng `count` có thể xảy ra ở stage chứa vòng `while`, nhưng **biến ở shell bên ngoài không đổi**. Kết quả `count` ngoài vòng có thể là `0` dù đã đọc nhiều dòng.

Có một số ngoại lệ liên quan đến `lastpipe` và trạng thái job control của Bash, nhưng script cần ổn định **không nên dựa vào cấu hình phiên người dùng**.

### 9.1. Khi đầu vào là file, chuyển hướng trực tiếp vào cả vòng lặp

```bash
count=0

while IFS= read -r line || [[ -n "$line" ]]; do
  ((count += 1))
done < ./input.txt

printf 'Count outside loop: %d\n' "$count"
```

`done < ./input.txt` khiến vòng `while` sử dụng file làm stdin mà không phải stage bên phải của pipeline, nên biến `count` vẫn được cập nhật trong ngữ cảnh Bash đang thực thi script.

**Lưu ý:** Nếu có `set -e`, lệnh `((count++))` có thể trả trạng thái thất bại khi giá trị cũ bằng 0. Dùng `((count += 1))` với bộ đếm khởi tạo không âm hoặc phép gán `count=$((count + 1))` sẽ dễ dự đoán hơn.

### 9.2. Khi bắt buộc nhận dữ liệu từ chương trình khác

```bash
# Ví dụ phát dòng qua pipeline, không cần đọc count bên ngoài.
grep 'ERROR' ./input.txt |
while IFS= read -r line; do
  printf 'Matched: %s\n' "$line"
done
```

Cách trên vẫn có thể xử lý theo luồng. Nhưng nếu cần mã thoát của `grep`, nhớ rằng **mã của toàn pipeline mặc định thường là mã lệnh cuối**. Bash có `set -o pipefail` và mảng `PIPESTATUS` để xử lý khi stage upstream lỗi; cần thiết lập và đọc ở đúng thời điểm.

Bash còn có **process substitution**:

```bash
count=0

while IFS= read -r line || [[ -n "$line" ]]; do
  ((count += 1))
done < <(grep 'ERROR' ./input.txt)

printf 'Matched lines: %d\n' "$count"
```

Mẫu này giúp giữ `count` ở shell hiện tại, nhưng **mã lỗi của `grep` trong `<(...)` không tự trở thành mã lỗi của vòng `while`**. Vì vậy, nó không tự giải quyết bài toán phát hiện nguồn đọc thất bại. Nếu cần tính đúng đắn quan trọng, chọn cách gọi/thu trạng thái có thể kiểm chứng thay vì chỉ đọc số dòng.

## 10. Một lệnh bên trong vòng lặp có thể “ăn” mất stdin

Đây là lỗi ít được chú ý: vòng `while` đang đọc từ stdin, nhưng **một chương trình được gọi trong thân vòng** cũng có thể tự đọc stdin, khiến nó tiêu thụ dữ liệu vốn dành cho vòng lặp.

Ví dụ mô tả tình huống:

```bash
while IFS= read -r line || [[ -n "$line" ]]; do
  printf 'Current: %s\n' "$line"
  # Nếu helper đọc stdin, helper có thể lấy mất các dòng kế tiếp.
  # helper "$line"
done < ./input.txt
```

Một ứng dụng có quyền đọc stdin của chính nó, và mặc định có thể kế thừa descriptor 0 trỏ tới cùng file. Nếu helper đọc quá nhiều, lượt `read` tiếp theo sẽ không còn thấy đầy đủ input.

### 10.1. Chặn stdin của helper nếu helper không cần đầu vào

Trong Unix shell, có thể nối stdin của helper tới `/dev/null`:

```bash
while IFS= read -r line || [[ -n "$line" ]]; do
  printf 'Current: %s\n' "$line"

  # Chỉ minh họa với một helper thật KHÔNG cần đọc stdin:
  # helper "$line" < /dev/null
done < ./input.txt
```

**Đừng làm vậy nếu helper thực sự cần dữ liệu từ stdin.** Khi đó phải thiết kế giao diện đầu vào riêng hoặc dùng descriptor khác cho vòng đọc.

### 10.2. Bash: cấp file descriptor riêng cho vòng đọc

```bash
#!/usr/bin/env bash

input_file=${1:-./input.txt}

# Chỉ chạy trong môi trường Bash, yêu cầu file đọc được.
exec {read_fd}< "$input_file"

while IFS= read -r -u "$read_fd" line || [[ -n "$line" ]]; do
  printf 'Line: %s\n' "$line"

  # Các chương trình khác vẫn có stdin (fd 0) độc lập.
  # Chỉ gọi helper đáng tin cậy nếu nhiệm vụ yêu cầu.
done

exec {read_fd}<&-
```

`exec {read_fd}< "$input_file"` yêu cầu Bash cấp một descriptor còn trống và đặt số vào biến `read_fd`. `read -u "$read_fd"` lấy dòng từ descriptor đó; `exec {read_fd}<&-` đóng descriptor khi hoàn tất.

Đây là **tính năng Bash**, không được giả định hoạt động trong mọi POSIX `sh`. Nếu tác vụ chỉ đọc một file và không gọi helper đọc stdin, mẫu `done < "$input_file"` thường đơn giản, rõ ràng hơn.

### 10.3. Kiểm soát thời điểm đóng descriptor

Một file descriptor còn mở có thể giữ tài nguyên hệ thống hoặc ảnh hưởng hành vi khi file bị xóa/rotate. Với script dài, đóng descriptor sau khi dùng; với logic phức tạp có nhiều đường thoát, thiết kế cleanup phù hợp. Đừng để lỗi trong thân vòng làm bỏ qua mọi thao tác dọn dẹp quan trọng.

## 11. Điều kiện `if`, `break`, `continue` không được xóa nghĩa của dữ liệu

Trong vòng lặp, bạn có thể chọn **bỏ qua** hoặc **chuyển đổi** một record. Nhưng đó là quyết định nghiệp vụ, không nên xảy ra vì cú pháp vô tình.

Ví dụ **chỉ xử lý dòng không rỗng**:

```sh
while IFS= read -r line || [ -n "$line" ]; do
  [ -n "$line" ] || continue
  printf '%s\n' "$line"
done < ./input.txt
```

Điều này **cố ý loại dòng rỗng**. Không thể mô tả output là “giữ nguyên mọi dòng”.

Ví dụ **chỉ bỏ dòng comment bắt đầu ngay bằng dấu `#`**:

```sh
while IFS= read -r line || [ -n "$line" ]; do
  case "$line" in
    '#'*)
      continue
      ;;
  esac

  printf '%s\n' "$line"
done < ./config.txt
```

Nếu dòng chứa `"  # comment"`, nó **không** khớp mẫu `'#'*` vì có whitespace đầu. Đó có thể là đúng hoặc sai tùy định nghĩa comment. Hãy viết quy tắc parse một cách rõ ràng thay vì vô ý trim whitespace trước khi xét.

### 11.1. Đừng dùng `[ $line = something ]`

```bash
# Không nên, biến không được quote:
# if [ $line = yes ]; then ...; fi

# Với POSIX sh, quote cả hai toán hạng dữ liệu:
if [ "$line" = 'yes' ]; then
  printf 'yes record\n'
fi
```

Nếu `line` rỗng hoặc chứa dấu cách, biểu thức `[ $line = yes ]` không quote có thể biến thành số đối số sai; nếu chứa ký tự glob, shell còn có thể mở rộng tên tệp. Quoting đảm bảo phép kiểm tra so sánh **chuỗi dữ liệu ban đầu**.

### 11.2. Phân biệt số dòng và số record được chọn

Nếu bạn dùng `continue` để bỏ comment và dòng rỗng, bộ đếm `total` và `selected` cần được cập nhật có chủ đích:

```bash
total=0
selected=0

while IFS= read -r line || [[ -n "$line" ]]; do
  ((total += 1))

  case "$line" in
    ''|'#'*) continue ;;
  esac

  ((selected += 1))
  printf 'Record %d: %s\n' "$selected" "$line"
done < ./input.txt

printf 'Total=%d, Selected=%d\n' "$total" "$selected"
```

Đây là **lọc có chủ đích**, không phải sao chép nội dung nguyên vẹn. Ghi rõ quy tắc khi đặt tên biến và khi gửi output sang bước tiếp theo.

## 12. `set -e`, lỗi đọc và lỗi ghi: không để logic dừng lặng lẽ

Trong Bash, `set -e` (errexit) có ngoại lệ theo **ngữ cảnh**. Một lệnh trả nonzero không phải lúc nào cũng làm script kết thúc; và một lệnh số học trả nonzero không nhất thiết là lỗi hệ thống.

Mẫu:

```bash
while IFS= read -r line || [[ -n "$line" ]]; do
  printf '%s\n' "$line"
done < "$input_file"
```

đặt `read` trong **điều kiện vòng lặp**, nên mã nonzero ở EOF là bình thường. Không diễn giải `read` trả nonzero ở EOF như lệnh thất bại nghiêm trọng mà gọi `exit` ngay lập tức.

### 12.1. Khi output thất bại

Ví dụ đích output không ghi được, hoặc downstream đóng pipe sớm. `printf` có thể trả lỗi ghi. Nếu cần hệ thống **không âm thầm báo thành công**, bạn phải kiểm tra mã ghi và xử lý, đồng thời nhớ rằng việc ghi vào pipe có thể phát sinh SIGPIPE.

```bash
if printf '%s\n' "$line"; then
  :
else
  code=$?
  printf 'ERROR: cannot write output (status %d)\n' "$code" >&2
  exit "$code"
fi
```

Trong chương trình phức tạp hơn, lỗi close/flush và trạng thái của chương trình producer cũng có thể quan trọng. **Vòng lặp đọc cho tới EOF không tự chứng minh mọi byte đã được đọc và ghi đúng** nếu phát sinh lỗi thiết bị hoặc thay đổi nguồn trong khi xử lý.

### 12.2. Đừng mở output trùng file input

```bash
# CỐ TÌNH SAI: có thể xóa nội dung input trước khi đọc.
# while IFS= read -r line; do
#   printf '%s\n' "$line"
# done < "$file" > "$file"
```

Shell thiết lập redirection trước khi chạy thân vòng, và `> "$file"` có thể truncate file trước khi `read` lấy dòng đầu. Muốn biến đổi dữ liệu một cách an toàn, ghi vào **file tạm có tên riêng được tạo an toàn**, xác minh thành công rồi mới thay thế theo quy trình, không mở đồng thời cùng đường dẫn để đọc và truncate.

**Không nhầm “đọc không đổi dữ liệu trong biến” với “ghi không đổi file gốc”.** Hai vấn đề cần được kiểm soát riêng.

## 13. PowerShell: `Get-Content` đọc dòng thành chuỗi nhưng không giữ delimiter

Trong PowerShell, bạn có thể xử lý file văn bản bằng pipeline:

```powershell
Get-Content -LiteralPath '.\input.txt' -Encoding UTF8 |
    ForEach-Object {
        $line = $_
        Write-Output $line
    }
```

`Get-Content` thường phát từng dòng văn bản thành một đối tượng chuỗi; `ForEach-Object` nhận nội dung hiện tại qua `$_`. Nhưng **delimiter của dòng không còn nằm trong chuỗi được phát ra**. Nếu viết lại các chuỗi bằng công cụ mặc định, bạn có thể thay line ending, encoding hoặc ký tự kết thúc file.

Đừng giả định PowerShell có cú pháp `IFS= read -r` của Bash. Trong PowerShell, biến chuỗi và hệ thống pipeline đối tượng có quy tắc riêng; dùng cmdlet hoặc API .NET phù hợp với mức độ fidelity cần đạt.

### 13.1. `-Raw` giữ nội dung thành một chuỗi lớn, nhưng không phải byte-level copy

```powershell
# Một chuỗi lớn chứa văn bản đã giải mã:
$text = Get-Content -LiteralPath '.\input.txt' -Raw -Encoding UTF8
```

`-Raw` thường giữ các ký tự newline trong **chuỗi được giải mã**, nhưng **có thể tốn RAM tỷ lệ với toàn bộ tệp**. Việc giải mã và ghi chuỗi ra file theo encoding khác có thể thay byte gốc. Vì vậy, không xem `-Raw` là “cách bảo toàn byte” cho tệp bất kỳ.

### 13.2. Pipeline PowerShell có thể phát đối tượng rỗng

```powershell
Get-Content -LiteralPath '.\input.txt' |
    ForEach-Object {
        if ($_ -eq '') {
            Write-Output '[EMPTY LINE]'
        }
        else {
            Write-Output ('[{0}]' -f $_)
        }
    }
```

Bài tập này **chủ động thay đổi cách biểu diễn** để bạn nhìn thấy dòng trống. Nó không tạo bản copy nguyên vẹn. Với PowerShell, điều kiện `if ($line)` có thể coi chuỗi rỗng là false, dẫn đến bỏ qua dòng trống ngoài ý muốn. Nếu mục tiêu là không loại record, đừng dùng **truthiness** để quyết định dòng có tồn tại hay không; hãy phân biệt rõ giá trị `$null` với chuỗi `''`.

## 14. PowerShell/.NET `StreamReader.ReadLine()`

Khi cần kiểm soát vòng đọc bằng kiểu dữ liệu rõ hơn, PowerShell có thể dùng .NET:

```powershell
$path = '.\input.txt'

$reader = [System.IO.StreamReader]::new($path)

try {
    while ($null -ne ($line = $reader.ReadLine())) {
        # $line có thể là chuỗi rỗng: vẫn là một dòng hợp lệ.
        Write-Output ('Line=[{0}]' -f $line)
    }
}
finally {
    $reader.Dispose()
}
```

- `ReadLine()` trả một dòng **không kèm ký tự kết thúc**.
- `ReadLine()` trả `$null` khi EOF.
- Dòng trống trả chuỗi `''`, khác `$null`, vì vậy mẫu `$null -ne (...)` không vô tình bỏ các dòng rỗng.
- `finally` đảm bảo giải phóng resource sau khi hoàn tất hoặc phát sinh lỗi trong vòng.
- `StreamReader` giải mã byte theo encoding; khi có yêu cầu về encoding cụ thể, hãy chọn constructor phù hợp.

### 14.1. Không ghi bằng `WriteLine` nếu cần giữ nguyên newline gốc

```powershell
$writer = [System.IO.StreamWriter]::new('.\output.txt')

try {
    $writer.WriteLine('first')
    $writer.WriteLine('second')
}
finally {
    $writer.Dispose()
}
```

`WriteLine()` sử dụng cơ chế newline của writer/môi trường, có thể **không giống delimiter gốc của input**. Hơn nữa, ví dụ chỉ viết hai dòng minh họa. Nếu bạn đọc input bằng `ReadLine` rồi viết bằng `WriteLine`, thông tin việc từng dòng có kết thúc bởi `\r\n` hay `\n` và việc dòng cuối thiếu newline **đã mất ngay từ bước đọc**.

Nếu muốn giữ byte chính xác, hãy dùng **byte stream** thay vì hai API đọc và viết theo dòng. Đối với output là văn bản chuẩn hóa, hãy **nêu rõ** encoding và newline mong muốn; lúc đó biến đổi dữ liệu là một phần chủ động của bài toán.

### 14.2. PowerShell xử lý lỗi tệp

```powershell
try {
    Get-Content -LiteralPath '.\input.txt' -ErrorAction Stop |
        ForEach-Object {
            # Logic có thể đọc từng dòng ở đây.
            Write-Output $_
        }
}
catch {
    Write-Error ('Cannot read input: {0}' -f $_.Exception.Message)
    throw
}
```

`-ErrorAction Stop` yêu cầu lỗi không kết thúc của cmdlet phù hợp trở thành lỗi kết thúc để `catch` xử lý. Nó không tự biến **mọi lỗi của chương trình native** thành exception. Nếu dữ liệu quan trọng, kiểm tra trạng thái đọc, output và cấu trúc record, không chỉ thấy pipeline chạy qua.

## 15. Khi cần đọc byte: file văn bản và file nhị phân là hai nhiệm vụ

Không thể bảo đảm vòng đọc dòng trong Bash hoặc `StreamReader.ReadLine` giữ nguyên các byte sau:

- Byte NUL (`0x00`) trong tệp.
- Delimiter newline đã bị tiêu thụ.
- Những byte không hợp lệ đối với encoding đang dùng.
- Các chuỗi newline khác nhau giữa các dòng nếu parser đã chuẩn hóa chúng.

Với một file nhị phân, dùng API byte-level hoặc công cụ sao chép. Ví dụ chỉ đọc và đếm byte trong PowerShell/.NET:

```powershell
$stream = [System.IO.File]::OpenRead('.\input.bin')
[byte[]] $buffer = [byte[]]::new(65536)
[long] $total = 0

try {
    while (($readCount = $stream.Read($buffer, 0, $buffer.Length)) -gt 0) {
        $total += $readCount
        # Chỉ $readCount byte đầu là dữ liệu mới của lượt đọc.
    }
}
finally {
    $stream.Dispose()
}

Write-Output ('Bytes read: {0}' -f $total)
```

`buffer` giữ kích thước cố định; một lần `Read` có thể trả **ít hơn** kích thước buffer. Với dữ liệu nhiều phần, cần tiếp tục đọc đến khi API báo EOF, đồng thời xử lý record **vắt qua ranh giới hai khối** nếu định dạng yêu cầu.

Trong Bash, các biến shell **không biểu diễn được NUL như một phần của chuỗi**. Không dùng `$(cat file.bin)` để sao chép binary. Muốn copy byte, dùng công cụ sao chép byte phù hợp, ví dụ `cp -- input.bin output.bin` trên hệ có hỗ trợ option `--`.

## 16. CMD `for /f` không phải trình đọc dòng trung thực tuyệt đối

Trong Command Prompt trên Windows, một mẫu phổ biến:

```bat
@echo off
for /f "usebackq delims=" %%L in ("C:\Logs\input.txt") do (
    echo(%%L
)
```

`for /f` có thể duyệt những dòng văn bản của file, nhưng **không bảo toàn mọi dòng theo mặc định**:

- Nó thường **bỏ qua dòng trống**.
- Có quy tắc **bỏ dòng comment theo ký tự eol** (mặc định thường là `;`).
- Có giới hạn về độ dài dòng, encoding và cách mở rộng biến trong CMD.
- `echo` không phải API ghi byte nguyên vẹn.
- Ký tự `%`, `!`, `^`, dấu nháy và delayed expansion có thể ảnh hưởng ý nghĩa khi lồng script.

Nếu nội dung phải được giữ y nguyên, **đừng chọn `for /f` làm bộ parse trung thực với mọi tệp**. Trên Windows, PowerShell và .NET cho phép kiểm soát dòng/byte/encoding và lỗi tốt hơn cho các bài toán phức tạp.

### 16.1. `type` khác `for /f`

```bat
type "C:\Logs\input.txt"
```

`type` hiển thị nội dung file theo cơ chế CMD/console. Đây không phải vòng lặp cho phép xử lý từng record bằng biến. Chất lượng hiển thị và encoding của console cũng không chứng minh byte output hay dữ liệu record được bảo toàn y hệt.

## 17. Khi nào một dòng vật lý không phải một bản ghi dữ liệu?

Đọc từng dòng đúng về shell chưa đủ nếu **định dạng dữ liệu** có các quy tắc khác. Ví dụ:

| Loại dữ liệu | Có thể coi một LF là ranh giới record? | Phương pháp |
| --- | --- | --- |
| Log quy ước một sự kiện trên một dòng | Thường có | `IFS= read -r` hoặc công cụ line-oriented |
| JSON Lines (JSONL/NDJSON) | Có theo hợp đồng một JSON value trên mỗi dòng | Parser JSON cho từng dòng |
| CSV đúng chuẩn | **Không luôn** | CSV parser có hiểu quote và newline trong field |
| JSON array lớn | Không đơn giản | Parser JSON streaming |
| XML | Không | Parser XML có cấu trúc/event |
| Tên tệp Unix | Không an toàn khi dùng newline làm delimiter | Phân tách bằng NUL hoặc API danh sách pathname |
| File nhị phân | Không | Byte/chunk API |

### 17.1. CSV có record kéo dài nhiều dòng

```csv
id,comment
1,"first line
second line"
2,"single line"
```

Đây là **hai record dữ liệu** sau header theo quy tắc CSV, nhưng nhiều hơn hai dòng vật lý. Nếu dùng Bash `while read` để lấy “mỗi record CSV”, bạn sẽ phá cấu trúc record. Dùng một parser CSV hiểu dấu nháy kép, dấu phẩy và newline bên trong trường.

### 17.2. JSONL và JSON thông thường

JSONL thường định nghĩa **một JSON value hoàn chỉnh trên một dòng**. Khi hợp đồng file đúng như vậy, bạn có thể đọc từng dòng và **truyền vào parser JSON**, không tự tách theo dấu phẩy hoặc dấu ngoặc.

Một tài liệu JSON có một mảng dài nhiều dòng **không phải** JSONL chỉ vì có nhiều newline. Nếu cần xử lý một JSON rất lớn với giới hạn bộ nhớ, dùng parser tăng dần/streaming thích hợp.

### 17.3. Dòng log nhiều dòng

Một lỗi stack trace có thể trải trên nhiều dòng, dù các dòng được ghi liên tiếp. Nếu mục tiêu là xử lý “mỗi sự kiện log”, cần quy tắc nhận biết bắt đầu/kết thúc sự kiện, thay vì mặc định mỗi dòng là một event.

**Bài học:** vòng `read` có thể giữ nguyên nội dung từng dòng vật lý, nhưng không tự hiểu cấu trúc record nghiệp vụ.

## 18. Tên tệp có newline: đừng biến danh sách đường dẫn thành “dòng văn bản”

Trên Unix, một tên file có thể chứa khoảng trắng, tab và **newline**; nhưng không thể chứa byte NUL hoặc ký tự `/` trong một thành phần tên file. Do đó, cách:

```bash
# CỐ TÌNH KHÔNG NÊN DÙNG để parse tên file:
# ls ./archive | while IFS= read -r filename; do
#   some_tool "$filename"
# done
```

không an toàn nếu tên file chứa newline, nếu `ls` định dạng đầu ra cho terminal hoặc nếu filename gây mơ hồ khi hiển thị. Đó là vấn đề **protocol phân tách tên file**, không thể giải quyết chỉ bằng `IFS= read -r`.

### 18.1. Dùng NUL làm delimiter tên file trong Bash

Trên hệ có `find -print0` và Bash:

```bash
find ./archive -type f -print0 |
while IFS= read -r -d '' path; do
  printf 'Found: %q\n' "$path"
done
```

- `find -print0` viết mỗi pathname rồi đến byte NUL.
- Trong Bash, `read -d ''` đọc đến NUL; `-r` không diễn giải backslash.
- `"$path"` giữ mỗi pathname nguyên một đối số.
- `printf '%q\n'` là cơ chế **Bash-specific** để tạo dạng biểu diễn có escape cho người đọc, **không phải bản sao byte của pathname ban đầu**.
- Vòng `while` qua pipe có thể chạy trong subshell, nên đừng phụ thuộc bộ đếm thay đổi bên ngoài.

Nếu kết quả cần được truyền tiếp cho chương trình tự động, hãy giữ giao thức NUL thay vì đổi thành dòng có escape, trừ khi bên nhận đã thống nhất giải mã dạng biểu diễn ấy.

### 18.2. Đường dẫn chứa khoảng trắng không phải lý do dùng `eval`

```bash
file='./reports/monthly report [final].csv'

# Truyền literal tên tệp thành một đối số:
printf '%s\n' "$file"
```

Dấu cách và dấu ngoặc vuông được bảo vệ bằng **quy tắc quote đối số**, không cần sinh chuỗi lệnh rồi `eval`. Quoting rất quan trọng ở cả lúc nhận đường dẫn input và khi chuyển nó cho công cụ tiếp theo.

## 19. Tạo bộ thử nhỏ và quan sát byte thay vì đoán bằng mắt

Bộ thử nên bao gồm những trường hợp dễ lộ lỗi:

| ID | Nội dung | Điều cần giữ |
| --- | --- | --- |
| T1 | `"  alpha  \n"` | Hai dấu cách đầu/cuối |
| T2 | `"C:\temp\file.txt\n"` | Dấu backslash |
| T3 | `"*.csv\n"` | Ký tự glob phải ở dạng literal |
| T4 | `"-n hello\n"` | Không để `echo` hiểu như option |
| T5 | `"\n"` | Dòng trống |
| T6 | `"last-without-LF"` | Dòng cuối vẫn được xử lý |
| T7 | `"last-with-LF\n"` | Có LF cuối phải được phân biệt |
| T8 | `"abc\r\n"` | CRLF không bị tự chuyển thành LF |
| T9 | `"100% done\n"` | Dữ liệu chứa `%` không được dùng làm format |
| T10 | Chứa `0x00` | Phải dùng phương pháp byte, không phải biến Bash |

### 19.1. Tạo input demo (không sửa file hệ thống)

Ví dụ chỉ chạy trong Bash trên môi trường có `mktemp`, `printf` và `cmp`:

```bash
demo_dir=$(mktemp -d) || exit 2

# Ghi vào file MỚI trong thư mục demo.
printf '  alpha  \nC:\\temp\\file.txt\n*.csv\n-n hello\n\nlast-without-LF' \
  > "$demo_dir/input.txt"

printf 'Demo input: %s\n' "$demo_dir/input.txt"
```

Trong **chuỗi format** của `printf`:

- `\n` tạo LF để ngăn các dòng.
- `\\` tạo một dấu backslash literal trong đường dẫn minh họa.
- Dòng cuối không có `\n`, để thử trường hợp thiếu newline.
- File chỉ chứa văn bản không có NUL, phù hợp với thử nghiệm `read`/`printf`.

Thư mục demo chỉ được tạo khi người học **chủ động chạy** đoạn mã. Không đưa dữ liệu thật vào file demo có thể bị ghi đè hoặc gửi log demo chứa thông tin nhạy cảm.

### 19.2. So sánh vòng lặp thường và vòng lặp có chú ý LF cuối

Vòng thông thường, thích hợp để **xử lý dòng**, nhưng khi in lại nó thêm LF cho dòng cuối:

```bash
while IFS= read -r line || [[ -n "$line" ]]; do
  printf '%s\n' "$line"
done < "$demo_dir/input.txt" > "$demo_dir/normalized.txt"
```

Vòng giữ **tình trạng LF cuối** cho văn bản demo:

```bash
while :; do
  if IFS= read -r line; then
    printf '%s\n' "$line"
  else
    if [[ -n "$line" ]]; then
      printf '%s' "$line"
    fi
    break
  fi
done < "$demo_dir/input.txt" > "$demo_dir/reconstructed.txt"
```

Kiểm tra:

```bash
# GNU/BSD cmp thường hỗ trợ -s để so sánh im lặng.
if cmp -s "$demo_dir/input.txt" "$demo_dir/reconstructed.txt"; then
  printf 'Reconstructed text matches demo input bytes\n'
else
  printf 'Reconstruction differed\n' >&2
fi

if cmp -s "$demo_dir/input.txt" "$demo_dir/normalized.txt"; then
  printf 'Normalized output happened to match\n'
else
  printf 'Normalized output differs, as expected with missing final LF\n'
fi
```

Kết quả này **chỉ chứng minh với bộ dữ liệu demo cụ thể**, không biến vòng `read` thành một chương trình sao chép nhị phân tổng quát. Nếu thử trên tệp có NUL hoặc input bị thay đổi trong lúc đọc, điều kiện cần đánh giá lại.

### 19.3. Nhìn byte gốc và byte sau xử lý

```bash
od -An -tx1 "$demo_dir/input.txt"
od -An -tx1 "$demo_dir/normalized.txt"
```

Phần chênh lệch dự kiến nằm ở **byte LF cuối** của bản normalized. Dùng hex dump giúp phân biệt dấu cách, tab, CR và LF mà terminal văn bản khó hiển thị chính xác.

**Không dùng công cụ so sánh chỉ dựa vào số dòng được in** để kiểm tra byte fidelity. Một kết quả trông giống nhau trên terminal vẫn có thể có newline, encoding hoặc ký tự điều khiển khác.

## 20. Bài toán thực tế: xử lý từng record nhưng giữ nguyên nội dung được chọn

Giả sử bạn cần **lọc ra những dòng chứa chuỗi literal `" ERROR "`**, giữ mọi khoảng trắng và backslash của **những dòng được chọn**, rồi ghi vào file output mới. Đây là một phép **lọc có chủ đích**, không phải copy toàn bộ file.

Một mẫu Bash:

```bash
#!/usr/bin/env bash

input_file=${1:-./events.log}
output_file='./selected-errors.log'

if [[ ! -f "$input_file" || ! -r "$input_file" ]]; then
  printf 'ERROR: input unavailable: %s\n' "$input_file" >&2
  exit 2
fi

# Lưu ý: file output được tạo hoặc ghi đè.
# Đừng đặt output trùng input hoặc cùng một file qua symlink.
while IFS= read -r line || [[ -n "$line" ]]; do
  if [[ "$line" == *' ERROR '* ]]; then
    printf '%s\n' "$line"
  fi
done < "$input_file" > "$output_file"

printf 'Filtered output saved: %s\n' "$output_file"
```

Đặc điểm:

- Dùng `IFS= read -r` để giữ nội dung dòng trong biến, trừ delimiter LF bị tiêu thụ.
- Dùng `[[ "$line" == *' ERROR '* ]]` theo **pattern matching của Bash**: dấu `*` ở ngoài quote là wildcard của phép so khớp, còn `' ERROR '` là chuỗi literal phải có trong dòng.
- Dùng `printf '%s\n' "$line"` để giữ whitespace/backslash của bản ghi đã chọn khi in, nhưng **mỗi dòng output được thêm LF**, kể cả dòng cuối của input không có LF.
- Mã lọc **loại những dòng không khớp**, đây là biến đổi dữ liệu có chủ đích và cần được mô tả đúng.

### 20.1. Khi cần đúng byte của file gốc

Nếu yêu cầu là “chỉ sao chép file nguồn sang một file mới, **không sửa byte nào**”, cách rõ hơn:

```bash
# Chỉ chạy khi chủ động muốn tạo/ghi đè file đích.
cp -- ./input.txt ./output-copy.txt
```

`cp` là công cụ file-level, không chuyển qua biến Bash. Nếu file chứa secret hoặc metadata quan trọng, vẫn cần xem quyền file, chính sách overwrite và việc copy có đáp ứng yêu cầu metadata hay không; “byte nội dung giống nhau” **không tự bảo đảm** permission/timestamp/owner cũng giống.

**Tách yêu cầu:** “Lọc record rồi giữ literal phần nội dung được chọn” khác “tệp đầu ra giống mọi byte với tệp đầu vào”. Không nên dùng một vòng đọc dòng để hứa hẹn cả hai việc.

## 21. Bảng chẩn đoán: dữ liệu thay đổi ở bước nào?

Khi output không giống input, đừng lập tức đổ lỗi cho `read`. Hãy phân loại phép biến đổi:

| Hiện tượng | Khả năng gây ra | Cách xác minh/khắc phục |
| --- | --- | --- |
| Mất khoảng trắng đầu/cuối | Thiếu `IFS=`, tách trường khi `read` | Dùng `IFS= read -r` một biến |
| Dấu backslash biến mất | Thiếu `-r` | Dùng `read -r` |
| `*.txt` trở thành danh sách file | `$line` không quote | Dùng `"$line"` |
| Chuỗi `-n` không in như dữ liệu | `echo` hiểu option | Dùng `printf '%s\n' "$line"` |
| `%s` hoặc `\n` trong dữ liệu bị diễn giải | Dùng dữ liệu làm format của `printf` | Giữ format cố định, truyền dữ liệu làm đối số |
| Dòng cuối bị bỏ | `read` trả nonzero vì không có LF | `read ... \|\| [ -n "$line" ]` |
| Output thừa một LF cuối | `printf '%s\n'` ở dòng thiếu LF | Phân biệt trạng thái lần `read` cuối |
| CR còn ở cuối mỗi dòng | File CRLF, `read` chỉ cắt LF | Kiểm tra byte; chỉ bỏ CR khi có yêu cầu chuẩn hóa |
| Dòng đầu có ký tự lạ | UTF-8 BOM hoặc encoding khác | Kiểm tra byte đầu và encoding |
| Dòng trống mất | Điều kiện `[ -n "$line" ]` nằm trong body hoặc CMD `for /f` | Xác định quy tắc giữ/bỏ dòng rỗng |
| Biến đếm luôn bằng 0 sau loop | `while` chạy trong pipeline/subshell | Dùng redirection của loop hoặc thiết kế khác |
| Một số dòng bị nhảy qua | Helper trong loop đọc mất stdin | Dùng descriptor riêng/chặn stdin helper khi phù hợp |
| Thấy lỗi I/O nhưng kết quả vẫn được công bố | Chưa kiểm tra lệnh đọc/ghi hoặc mã pipeline | Kiểm tra exit status và không công bố file dở dang |
| Dòng CSV bị cắt sai | Field có newline/quote | Dùng CSV parser |
| Tên file chứa newline bị tách | Dùng newline làm delimiter pathname | Dùng NUL-separated protocol |
| File nhị phân mất byte NUL | Dùng biến Bash/line reader | Dùng byte API hoặc công cụ sao chép |
| File nguồn bị xóa nội dung | `> "$file"` trùng đường dẫn input | Dùng file output khác và quy trình cập nhật an toàn |

### 21.1. Thứ tự chẩn đoán

1. Quan sát **byte của input** tại một trường hợp nhỏ, không chỉ văn bản hiển thị.
2. Xác định shell thật sự thực thi, ví dụ Bash hay POSIX `sh`; tránh dùng cú pháp Bash-only trong `sh`.
3. Kiểm tra cú pháp đọc: `IFS=`, `-r`, tên biến và điều kiện EOF.
4. Kiểm tra cú pháp sử dụng biến: quote, format `printf`, parse regex/glob.
5. Kiểm tra các lệnh trong thân vòng có đang đọc stdin, thay file, đổi `IFS` hoặc thoát sớm không.
6. Kiểm tra đầu ra có bị **chuẩn hóa newline/encoding** hay không.
7. Xem stderr/mã thoát của thao tác đọc/ghi và các stage pipeline.
8. Với dữ liệu quan trọng, so sánh file test có byte dự kiến bằng `cmp` hoặc checksum đúng mục đích.

**Không dùng checksum như phép sửa dữ liệu:** checksum chỉ giúp phát hiện khác biệt khi có nguồn tham chiếu đáng tin; nó không xác định vì sao record bị sai hoặc biến đổi có được phép hay không.

## 22. Bài thực hành có đáp án

### Bài A — Vì sao mất dấu cách?

```bash
line='  alpha  '
printf '<%s>\n' $line
printf '<%s>\n' "$line"
```

**Đáp án:** dòng đầu không quote nên shell có thể thực hiện word splitting; dấu cách rìa bị mất. Dòng thứ hai giữ nguyên chuỗi làm một đối số. Đây là biến được gán trực tiếp, chưa xét tác động của `read`.

### Bài B — Vì sao thiếu `-r` là nguy hiểm?

Đầu vào có dòng:

```text
C:\temp\logs
```

So sánh `read line` với `IFS= read -r line`.

**Đáp án:** `read` mặc định có thể diễn giải backslash. `-r` yêu cầu giữ dấu backslash nguyên văn; `IFS=` tránh cắt whitespace rìa.

### Bài C — Dòng cuối không có LF

```sh
while IFS= read -r line || [ -n "$line" ]; do
  printf '[%s]\n' "$line"
done < ./input.txt
```

Giả sử `input.txt` chỉ chứa `last`, không có LF.

**Đáp án:** vòng lặp vẫn chạy một lần với `line=last`. Nếu bỏ vế `|| [ -n "$line" ]`, dòng có thể không được xử lý.

### Bài D — Một file chỉ có một LF

Nội dung byte `0a`.

**Đáp án:** mẫu ở bài C thực hiện một lượt với chuỗi rỗng. Nó **không** bỏ dòng rỗng, vì `read` đã gặp LF và trả thành công.

### Bài E — Vì sao `printf '%s\n' "$line"` không bảo toàn EOF?

File có `hello` mà không có LF cuối.

**Đáp án:** format cố định `%s\n` **chủ động thêm LF** sau nội dung. Nếu mục tiêu giữ nguyên LF cuối, phải nhớ lần `read` có gặp LF hay không, hoặc dùng byte-oriented copy khi không cần xử lý dòng.

### Bài F — Dòng `*.csv` có phải glob không?

```bash
line='*.csv'

printf '%s\n' "$line"
# Tránh dùng: printf '%s\n' $line
```

**Đáp án:** với `"$line"`, kết quả là chuỗi literal `*.csv`. Không quote có thể mở rộng thành danh sách file khớp trong thư mục hiện tại.

### Bài G — Format string do dữ liệu quyết định

```bash
line='%s %s'
printf '%s\n' "$line"
# Không nên: printf "$line"
```

**Đáp án:** dạng đầu an toàn vì `%s\n` là format cố định, còn `line` là dữ liệu. Dạng thứ hai coi chuỗi trong `line` như format, có thể cho kết quả ngoài ý định.

### Bài H — Vòng lặp mất biến đếm

```bash
count=0
cat ./input.txt | while IFS= read -r line; do
  ((count += 1))
done
printf '%s\n' "$count"
```

**Đáp án:** vòng `while` có thể chạy trong stage/subshell của pipeline, vì thế `count` ở shell cha vẫn bằng 0. Nếu đọc file trực tiếp, dùng `done < ./input.txt`.

### Bài I — Helper đọc mất phần còn lại

Một vòng `while` đọc stdin từ file, nhưng thân vòng gọi một chương trình tự đọc toàn bộ stdin.

**Đáp án:** helper có thể tiêu thụ các dòng kế tiếp của vòng đọc. Nếu helper không cần stdin, chuyển stdin của helper vào `/dev/null`; nếu cần stdin, thiết kế kênh riêng hoặc dùng Bash file descriptor riêng cho vòng `read`.

### Bài J — Dòng CRLF có bị thay đổi không?

Một dòng có byte `61 62 63 0d 0a`; đọc bằng `IFS= read -r line`.

**Đáp án:** delimiter LF thường bị tiêu thụ, còn CR ở cuối biến `line`. Đừng tự bỏ CR nếu phải giữ nội dung; chỉ chuẩn hóa khi hợp đồng dữ liệu yêu cầu.

### Bài K — PowerShell `ReadLine` khác với đọc byte

```powershell
$reader = [System.IO.StreamReader]::new('.\input.txt')
try {
    while ($null -ne ($line = $reader.ReadLine())) {
        Write-Output $line
    }
}
finally {
    $reader.Dispose()
}
```

**Đáp án:** `ReadLine` trả chuỗi không có dấu kết thúc dòng và trả `$null` ở EOF. Dòng rỗng khác `$null`. Khi viết lại qua `WriteLine`, newline có thể thay đổi; cần byte API nếu muốn bảo toàn byte.

### Bài L — CMD `for /f` giữ mọi dòng rỗng được không?

```bat
for /f "usebackq delims=" %%L in ("input.txt") do echo(%%L
```

**Đáp án:** Không. CMD `for /f` thông thường bỏ dòng rỗng và có quy tắc `eol`/encoding/giới hạn riêng. Không dùng làm bộ đọc văn bản không mất dữ liệu cho mọi tệp.

### Bài M — CSV có dấu newline trong field

```csv
id,message
1,"line one
line two"
```

**Đáp án:** đây là một record dữ liệu trải trên hai dòng vật lý. `read` đúng cú pháp vẫn **không parse được CSV**. Chọn CSV parser có hiểu quote/newline.

### Bài N — NUL-separated file names

```bash
find ./archive -type f -print0 |
while IFS= read -r -d '' path; do
  printf '%q\n' "$path"
done
```

**Đáp án:** NUL phân tách pathname mà không nhầm newline trong tên file. `printf '%q'` chỉ tạo biểu diễn có escape cho người đọc; nếu đầu ra cần truyền lại tự động, nên dùng giao thức NUL hoặc định dạng có cấu trúc đã thống nhất.

### Bài O — Input và output cùng đường dẫn

```bash
# Không chạy:
# while IFS= read -r line; do printf '%s\n' "$line"; done < file.txt > file.txt
```

**Đáp án:** `> file.txt` có thể truncate file trước khi vòng đọc dữ liệu. Cần đường dẫn output khác, file tạm an toàn và quy trình xác nhận trước khi thay thế file gốc.

### Bài P — Đầu ra đẹp nhưng byte đã khác

Hai file đều hiển thị `hello` trong terminal; file A kết thúc bằng LF, file B không có LF.

**Đáp án:** Giao diện terminal chưa đủ để chứng minh byte giống nhau. Dùng công cụ quan sát hex hoặc so sánh byte, và xác định liệu newline cuối có phải một phần của yêu cầu hay không.

## 23. Câu hỏi tự kiểm tra

1. **Vì sao `while read line` có thể thay đổi nội dung?** `read` có quy tắc `IFS` và backslash nếu không dùng thiết lập phù hợp.
2. **`IFS=` trước `read` giúp gì?** Ngăn `read` tự cắt/tách whitespace theo `IFS` khi đọc vào một biến.
3. **`-r` làm gì?** Không diễn giải dấu backslash như escape trong nội dung đang đọc.
4. **Vì sao phải quote `"$line"` lúc sử dụng?** Để giữ nguyên ranh giới một đối số, tránh word splitting và glob expansion.
5. **Vì sao nên dùng `printf '%s\n' "$line"` thay `echo $line`?** Format cố định và dữ liệu được quote dễ dự đoán hơn, kể cả `-n`, backslash và khoảng trắng.
6. **Có an toàn khi viết `printf "$line"` không?** Không; nội dung dữ liệu có thể được hiểu như format string.
7. **Một dòng cuối thiếu LF có thể bị mất thế nào?** `read` trả nonzero trước newline, khiến thân `while` không chạy ở lượt cuối.
8. **Tại sao thêm `|| [ -n "$line" ]`?** Để xử lý dữ liệu còn lại ở EOF dù không có LF.
9. **Một dòng rỗng kết thúc bằng LF có bị mẫu trên bỏ qua không?** Không; `read` thấy delimiter và trả thành công.
10. **`IFS= read -r` có giữ nguyên dấu LF trong biến không?** Không; delimiter LF bị tiêu thụ.
11. **Vì sao `printf '%s\n'` có thể làm thay đổi byte output?** Nó luôn thêm LF, kể cả cho dòng cuối ban đầu không có LF.
12. **Có thể dùng vòng `read` để copy binary byte-for-byte không?** Không bảo đảm; Bash không giữ được byte NUL trong biến và có giới hạn khác.
13. **File CRLF sẽ tạo giá trị `line` thế nào trong Bash?** Thường giữ CR cuối dòng và bỏ LF delimiter.
14. **Có nên tự động cắt mọi CR cuối dòng không?** Chỉ khi định dạng yêu cầu chuẩn hóa CRLF; nếu không có thể mất dữ liệu.
15. **UTF-8 BOM có thể ảnh hưởng gì?** Làm dòng đầu có thêm các byte/ký tự đầu vào so với chuỗi so sánh dự kiến.
16. **Vì sao `cat file | while ...` đôi khi khiến biến đếm mất?** Stage `while` chạy trong môi trường/subshell khác shell cha.
17. **Cách thông dụng để đọc file mà giữ biến trong Bash?** `while ...; do ...; done < "$file"`.
18. **Process substitution có tự cung cấp exit status của producer không?** Không; phải thiết kế kiểm soát lỗi nguồn riêng.
19. **Chương trình con trong vòng lặp có thể làm mất dòng không?** Có, nếu nó kế thừa và đọc cùng stdin.
20. **Một file descriptor riêng giúp gì?** Cho vòng `read` dùng nguồn riêng, không phụ thuộc stdin của helper.
21. **`if [ "$line" = 'yes' ]` có lý do gì để quote?** Giữ phép so sánh chuỗi đúng với cả dòng rỗng, dấu cách và ký tự glob.
22. **`continue` trong vòng lọc có “giữ nguyên dữ liệu” không?** Nó cố ý bỏ một số record; phải ghi rõ chính sách.
23. **`-ErrorAction Stop` trong PowerShell giải quyết điều gì?** Giúp lỗi cmdlet phù hợp thành lỗi kết thúc để xử lý bằng `catch`.
24. **`StreamReader.ReadLine()` trả gì tại EOF?** `$null`, khác chuỗi rỗng của dòng trống.
25. **`WriteLine()` có bảo toàn LF/CRLF của input không?** Không bảo đảm; writer tạo newline theo cơ chế của nó.
26. **Vì sao CMD `for /f` không là parser dòng nguyên vẹn?** Nó có quy tắc bỏ dòng rỗng, `eol`, giới hạn và encoding riêng.
27. **CSV có luôn một record trên một dòng vật lý không?** Không; quoted field có thể chứa newline.
28. **Vì sao tên file Unix không nên phân tách bằng newline?** Tên file có thể chứa newline; NUL là delimiter an toàn hơn khi công cụ hỗ trợ.
29. **Điều gì xảy ra nếu dùng cùng file cho `<` và `>`?** File có thể bị truncate trước khi đọc, làm mất dữ liệu.
30. **Khi nào nên dùng `cp` hoặc byte API thay `while read`?** Khi mục tiêu là bảo toàn mọi byte chứ không xử lý record văn bản.

## 24. Checklist trước khi dùng vòng đọc dòng trong tự động hóa

- [ ] Đã phân biệt yêu cầu **giữ nội dung dòng**, **giữ delimiter newline** và **giữ mọi byte**?
- [ ] Đã xác định định dạng: plain text line-based, CSV, JSONL, JSON array hay binary?
- [ ] Đã dùng `IFS= read -r` với đúng một biến khi muốn giữ whitespace/backslash?
- [ ] Đã xử lý dòng cuối thiếu LF, nếu định dạng cho phép?
- [ ] Đã quyết định có cần giữ **chính xác** LF cuối file khi ghi output?
- [ ] Đã giữ nguyên dòng trống nếu hợp đồng yêu cầu?
- [ ] Đã quote `"$line"` ở mọi vị trí cần giữ nguyên một đối số?
- [ ] Đã dùng format `printf` cố định thay vì để nội dung dòng làm format?
- [ ] Đã tránh `eval`, `source` và command substitution trên dữ liệu chưa tin cậy?
- [ ] Đã kiểm tra tên file hoặc giá trị dữ liệu bắt đầu bằng dấu `-` khi chuyển cho chương trình ngoài?
- [ ] Đã xác định rõ cách xử lý CRLF, BOM, encoding và những ký tự điều khiển?
- [ ] Đã tránh dùng biến shell cho tệp nhị phân hoặc dữ liệu có NUL?
- [ ] Đã xử lý ranh giới bản ghi CSV/JSON/log nhiều dòng bằng parser thích hợp?
- [ ] Đã tránh bẫy `cat file | while` nếu cần sử dụng biến ở ngoài vòng lặp?
- [ ] Đã kiểm tra helper trong thân vòng có thể đọc mất stdin hay không?
- [ ] Đã phân biệt lỗi `read` ở EOF với lỗi I/O/thiết bị mà yêu cầu nghiệp vụ cần phát hiện?
- [ ] Đã kiểm tra lỗi ghi stdout, stderr và mã pipeline thay vì chỉ thấy output?
- [ ] Nếu ghi file, đã bảo đảm output **không trùng** input, kể cả qua đường dẫn alias/symlink?
- [ ] Đã thử với dấu cách rìa, backslash, glob literal, dòng trống, CRLF và dòng cuối không LF?
- [ ] Khi cần fidelity, đã so sánh **byte thực tế** thay vì chỉ nhìn terminal hoặc số dòng?
- [ ] Đã thử trên shell/runtime đích (Bash, POSIX `sh`, PowerShell hoặc CMD) đúng phiên bản CI?
- [ ] Đã xem xét quyền đọc file, file bị thay đổi trong lúc đọc, bảo vệ dữ liệu nhạy cảm và tính nhất quán?

**Ghi nhớ:** `IFS= read -r` giải quyết hai nguyên nhân phổ biến làm dữ liệu đổi ngoài ý muốn trong shell: **whitespace bị tách/cắt** và **backslash bị diễn giải**. Kết hợp với `"$line"`, `printf '%s\n' "$line"` và xử lý EOF có dòng thiếu LF, bạn có một vòng lặp đọc văn bản đáng tin để lọc, đếm và phân tích dòng. Tuy nhiên, delimiter newline đã bị tiêu thụ, Bash không lưu được NUL và các định dạng như CSV có thể có bản ghi nhiều dòng. Vì thế, khi yêu cầu là **giữ mọi byte**, hãy dùng công cụ/API byte stream; khi yêu cầu là **xử lý bản ghi có cấu trúc**, hãy dùng parser đúng định dạng. Đó là cách tự động hóa vừa chính xác vừa dễ kiểm tra.
