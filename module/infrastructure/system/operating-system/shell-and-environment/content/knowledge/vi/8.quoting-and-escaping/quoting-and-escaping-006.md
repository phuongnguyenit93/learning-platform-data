# Ký tự khoảng trắng, xuống dòng và ký tự điều khiển

## 1. Vì sao những ký tự “không nhìn thấy” lại quan trọng?

Một lỗi dòng lệnh có thể đến từ ký tự mà mắt thường không phân biệt được: dấu cách, tab, xuống dòng, ký tự carriage return hoặc mã điều khiển terminal. Hai đường dẫn trông giống nhau có thể chứa byte khác nhau; một biến tưởng chỉ có một dòng lại chứa ký tự xuống dòng; một bản ghi log trông vô hại có thể chứa chuỗi điều khiển làm đổi cách terminal hiển thị.

Ví dụ trong Bash:

```bash
filename='báo cáo cuối năm.txt'
printf '<%s>\n' "$filename"
```

Cặp dấu nháy kép quanh `"$filename"` giữ toàn bộ tên file làm **một đối số**. Không có dấu nháy, Bash có thể tách giá trị tại dấu cách, tab hoặc xuống dòng, và sau đó còn áp dụng mở rộng mẫu tên file.

Bài nằm trong chương **Trích dẫn và ký tự** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Trong quá trình làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát và tự động hóa Bash/PowerShell, bạn cần hiểu chính xác khi nào shell diễn giải ký tự, khi nào dữ liệu được giữ nguyên và khi nào một ứng dụng/terminal diễn giải dữ liệu ở tầng khác.

Sau bài này, bạn có thể:

- Phân biệt space, tab, LF, CR, CRLF, NUL và một số ký tự điều khiển terminal.
- Sử dụng quoting/escaping đúng ngữ cảnh trong Bash và PowerShell.
- Tạo và kiểm tra ký tự xuống dòng thật, tránh nhầm ký tự `\n` dạng văn bản với byte xuống dòng.
- Đọc từng dòng không làm mất backslash hoặc khoảng trắng không mong muốn.
- Xử lý tên file có dấu cách, tab hoặc xuống dòng bằng danh sách đường dẫn phân cách NUL khi phù hợp.
- Nhận diện vấn đề CRLF trong script và file dữ liệu, không chuyển đổi mù quáng làm mất dữ liệu.
- Phòng tránh việc nội dung chưa tin cậy điều khiển cách hiển thị terminal hoặc làm vỡ cấu trúc log.

## 2. Bảng ký tự cần nhận diện

| Ký tự | Ký hiệu thường dùng | Giá trị byte trong ASCII/UTF-8 | Vai trò |
|---|---|---|---|
| Dấu cách thông thường | SPACE | `0x20` | Phân tách từ trong nhiều cú pháp shell |
| Tab ngang | TAB, `\t` | `0x09` | Khoảng trắng, đôi khi phân tách cột |
| Xuống dòng | LF, `\n` | `0x0A` | Kết thúc dòng trên Unix; dùng trong nhiều giao thức |
| Trở về đầu dòng | CR, `\r` | `0x0D` | Về đầu dòng; kết hợp LF trong CRLF |
| Cặp kết thúc dòng | CRLF, `\r\n` | `0x0D 0x0A` | Thường gặp trong file văn bản Windows |
| Null byte | NUL, `\0` | `0x00` | Phân cách an toàn trong một số giao thức xử lý tên file |
| Escape | ESC, `\x1b` | `0x1B` | Mở đầu nhiều chuỗi điều khiển ANSI của terminal |
| Bell | BEL, `\a` | `0x07` | Tín hiệu âm/chuông lịch sử |
| Backspace | BS, `\b` | `0x08` | Điều khiển lùi vị trí con trỏ trong một số ngữ cảnh |

Các ký hiệu như `\n` hay `\t` **không tự động biến thành ký tự thật ở mọi ngôn ngữ**. Chúng là cách viết trong tài liệu và là cú pháp escape **chỉ khi bộ phân tích tương ứng hỗ trợ**. Ví dụ, trong Bash `'a\nb'` chứa ký tự `\` và `n` thông thường, còn `$'a\nb'` có một LF thật.

Ngoài ASCII còn có khoảng trắng Unicode như non-breaking space (NBSP, U+00A0), narrow no-break space, ideographic space và các ký tự định dạng không hiển thị. Chúng không nhất thiết được mọi shell, công cụ hoặc phép tách trường coi giống dấu cách ASCII. Không dựa vào vẻ ngoài trên màn hình để kết luận hai giá trị bằng nhau.

**Lưu ý về mã hóa:** bảng trên nói đến các ký tự ASCII trong văn bản UTF-8. Một ký tự tiếng Việt thường có nhiều byte UTF-8, nhưng không vì thế tự biến thành tab/LF hay ký tự điều khiển. Unicode code point, byte và ký tự hiển thị là những khái niệm khác nhau.

## 3. Bốn tầng có thể thay đổi ý nghĩa ký tự

| Tầng | Tình huống | Điều cần phân biệt |
|---|---|---|
| **Shell parser** | Bạn nhập lệnh, dấu nháy, dấu `;`, `|`, backslash | Quyết định cách chia từ, mở rộng biến và nhận diện toán tử |
| **Truyền đối số** | Shell hoặc API tạo tiến trình truyền các tham số | Đối số có thể chứa dấu cách/LF thật mà vẫn là một giá trị |
| **Ứng dụng xử lý dữ liệu** | `read`, `grep`, CSV/JSON parser, chương trình tự viết | Ứng dụng tự quyết định đâu là cột, dòng hoặc giá trị |
| **Thiết bị đầu ra/terminal** | In văn bản có CR, ESC, backspace | Terminal có thể di chuyển con trỏ, đổi màu hoặc thay nội dung hiển thị |

```mermaid
flowchart TD
    A["Dữ liệu nhập có ký tự đặc biệt"] --> B["Shell đọc cú pháp và quoting"]
    B --> C["Đối số / stdin truyền cho chương trình"]
    C --> D["Ứng dụng phân tích dữ liệu theo định dạng riêng"]
    D --> E["stdout / stderr"]
    E --> F["Terminal hoặc công cụ lưu log diễn giải kết quả"]
    B -. "quote bảo toàn ranh giới đối số" .-> C
    D -. "LF/CRLF tùy định dạng" .-> E
```

Quoting ngăn shell hiểu nhầm dữ liệu thành cú pháp của **shell**, nhưng không nhất thiết ngăn **ứng dụng đích** hiểu một chuỗi là tùy chọn, một dấu xuống dòng là ranh giới bản ghi, hoặc terminal hiểu chuỗi ESC là mã điều khiển.

## 4. Bash: không nháy, nháy đơn và nháy kép

So sánh ba cách truyền dữ liệu cho Bash:

```bash
name='tệp có dấu cách.txt'

printf '<%s>\n' $name       # thường thành nhiều đối số
printf '<%s>\n' "$name"     # một đối số
printf '<%s>\n' '$name'     # in nguyên văn $name
```

- **Không có nháy:** kết quả của nhiều phép mở rộng có thể bị *word splitting* và *pathname expansion* (globbing).
- **Nháy đơn `'...'`:** giữ nội dung nguyên văn; không mở rộng biến hay command substitution. Nháy đơn không thể xuất hiện trực tiếp bên trong một chuỗi nháy đơn Bash thông thường nếu không đóng/mở chuỗi phù hợp.
- **Nháy kép `"..."`:** cho phép mở rộng một số biểu thức như `$name`, nhưng giữ kết quả thành một trường theo những quy tắc của Bash; không tự tách chuỗi tại khoảng trắng của biến như khi mở rộng không nháy.

Một ví dụ khác:

```bash
value='alpha beta'
printf '[%s]\n' "$value"   # [alpha beta]
printf '[%s]\n' '$value'   # [$value]
```

Đặt dấu nháy kép quanh biến là thói quen quan trọng với đường dẫn và tham số script. Nhưng khi viết script xử lý mảng, cần hiểu `"$@"` có hành vi riêng: nó giữ **từng tham số vị trí là một đối số**, không gộp tất cả thành một chuỗi.

### Backslash ngoài dấu nháy trong Bash

Bash cho phép escape một ký tự đứng sau backslash trong nhiều ngữ cảnh:

```bash
printf '<%s>\n' file\ name.txt
```

Lệnh trên truyền một đối số `file name.txt`. Với dữ liệu đến từ biến, tránh “tự thêm backslash vào chuỗi” rồi hi vọng Bash phân tích lại như lúc gõ tay. Shell thường **không phân tích cú pháp toàn bộ một lần nữa** trên kết quả mở rộng biến. Dùng dấu nháy tại nơi mở rộng biến hoặc mảng đối số sẽ rõ ràng hơn.

## 5. Bash: ký tự `\n` dạng chữ và LF thật khác nhau

Đây là điểm dễ sai nhất khi xử lý chuỗi:

```bash
literal='a\nb'      # ký tự a, backslash, n, b
with_lf=$'a\nb'     # ký tự a, LF, b

printf '<%s>\n' "$literal"
printf '<%s>\n' "$with_lf"
```

Trong Bash, cú pháp `$'...'` được gọi là **ANSI-C quoting**, cho phép những escape như `\n`, `\r`, `\t`, `\\`, `\xHH` và một số dạng Unicode. Dấu nháy kép Bash thông thường **không** biến hai ký tự `\` và `n` thành LF.

Để sinh một dòng hoặc nhiều dòng, ưu tiên `printf` với **format cố định**:

```bash
printf 'dong mot\ndong hai\n'
name='Lan'
printf 'ten=<%s>\n' "$name"
```

Format của `printf` hiểu các escape như `\n`; còn giá trị truyền bằng `%s` được in như dữ liệu, không được dùng lại làm **chuỗi format**.

Tránh:

```bash
# Không an toàn nếu format do người khác kiểm soát:
# printf "$untrusted_value"
```

Nếu đầu vào chứa `%s`, `%b` hoặc các chuỗi định dạng khác, nó có thể làm thay đổi hành vi của `printf`. Mẫu an toàn để in một giá trị là `printf '%s\n' "$untrusted_value"`.

### Vì sao không nên dựa vào `echo -e`?

Tùy shell và hệ thống, `echo` có thể xử lý `-n`, `-e` và backslash theo quy tắc khác nhau. Trong script cần tính nhất quán, `printf` là lựa chọn dễ kiểm tra hơn. Ví dụ `printf '%s\n' "$value"` in đúng dữ liệu rồi thêm một LF, còn `printf '%b' "$value"` **cố ý diễn giải backslash escape trong đối số** và chỉ nên dùng khi đó là hành vi mong muốn với dữ liệu đã tin cậy.

## 6. Bash: tab, CR, LF và cách quan sát byte

Có thể dùng định dạng `%s` để in giá trị chứa ký tự điều khiển và công cụ kiểm tra byte như `od`:

```bash
text=$'A\tB\r\nC\n'
printf '%s' "$text" | od -An -tx1
```

Các byte mong đợi ở phần đầu là:

```text
41 09 42 0d 0a 43 0a
```

Trong ví dụ, `A` là `0x41`, tab là `0x09`, `B` là `0x42`, CRLF là `0x0D 0x0A` và LF cuối là `0x0A`. `od` hiển thị byte giúp xác minh khác biệt không nhìn thấy bằng mắt. Đầu ra có thể có khoảng trắng/định dạng cột khác tùy công cụ.

Dùng `LC_ALL=C` trong một số công cụ xử lý byte có thể giúp hành vi phân loại ký tự ổn định theo locale C, nhưng **không nên đổi locale toàn phiên** chỉ để xem byte và không nên cho rằng mọi thao tác ký tự Unicode hoạt động giống nhau khi đặt locale C.

### Tạo CRLF một cách chủ động

```bash
printf 'first\r\nsecond\r\n' > ./lesson-crlf.txt
```

File này có CRLF giữa và cuối các dòng. Trên Unix, nếu đọc bằng công cụ đơn giản chỉ tách theo LF, ký tự `\r` còn lại ở cuối mỗi dòng dữ liệu. Nếu file chỉ dành cho thực hành, hãy xóa có chủ đích sau khi kiểm tra; đừng dùng lệnh chuyển đổi hàng loạt trên dữ liệu thật chưa được sao lưu.

## 7. IFS và word splitting: tại sao khoảng trắng dễ làm vỡ dữ liệu?

Bash dùng biến `IFS` (*Internal Field Separator*) trong một số thao tác phân tách trường, nổi bật là xử lý kết quả mở rộng **không được quote** và builtin `read`.

Mặc định, `IFS` thường chứa dấu cách, tab và LF. Nhưng điều này **không có nghĩa** Bash tự tách mọi chuỗi ở mọi vị trí: việc tách phụ thuộc ngữ cảnh và cách quoting.

```bash
value=$'mot\thai\nba'

printf '<%s>\n' $value      # các trường có thể bị tách ra
printf '<%s>\n' "$value"    # đúng một đối số có tab và LF thật
```

Hai cách dùng có ý nghĩa khác nhau: cách thứ nhất để kết quả mở rộng tham gia word splitting, cách thứ hai giữ nguyên dữ liệu một cách rõ ràng.

**Cẩn trọng với thay đổi IFS toàn phiên:** nhiều vòng lặp và phép đọc dữ liệu có thể bị ảnh hưởng. Khi cần điều chỉnh cho một lần đọc, thường nên gán `IFS=` ngay tại lệnh `read` thay vì sửa biến toàn cục.

### Không dùng tách khoảng trắng để xử lý danh sách đường dẫn

Với tên file `báo cáo năm 2026.txt`, vòng lặp kiểu sau dễ sai:

```bash
# Không dùng để xử lý tên file bất kỳ:
# for f in $(ls); do ...; done
```

Command substitution có thể khiến kết quả bị tách theo IFS và mở rộng glob. Tên file có dấu cách, tab hoặc xuống dòng sẽ không được giữ nguyên. Cách đáng tin cậy hơn là glob đường dẫn đúng cách hoặc danh sách phân cách NUL.

## 8. Bash: đọc từng dòng và giữ nguyên khoảng trắng, backslash

Builtin `read` thường được dùng để lấy một dòng từ stdin. Để giữ nguyên khoảng trắng đầu/cuối và không diễn giải backslash, dùng:

```bash
while IFS= read -r line || [[ -n $line ]]; do
  printf 'Dòng: <%s>\n' "$line"
done < ./input.txt
```

Giải thích từng phần:

- `IFS=`: không loại bỏ khoảng trắng đầu/cuối bằng quy tắc IFS trong lần đọc.
- `read -r`: không biến backslash thành escape của `read`.
- `line`: lưu nội dung dòng **không chứa ký tự LF phân cách**.
- `|| [[ -n $line ]]`: xử lý dòng cuối không có LF kết thúc nhưng vẫn có nội dung.
- `< ./input.txt`: chuyển file vào stdin của vòng lặp, không cần đọc output của `cat` rồi tách lại.

Mẫu này phù hợp với file văn bản dòng thông thường, không phải cách giữ nguyên **mọi byte**. Đặc biệt, các dòng có CRLF sẽ giữ lại `\r` trước LF trong giá trị `line` khi dùng Bash trên Unix; tên biến có thể chứa ký tự điều khiển khác nhưng Bash không thể chứa NUL.

### Khi nào nên bỏ CR ở cuối dòng?

Nếu định dạng đầu vào **được xác định** dùng CRLF và cần lấy nội dung từng dòng không có CR, có thể xử lý CR cuối dòng:

```bash
while IFS= read -r line || [[ -n $line ]]; do
  line=${line%$'\r'}
  printf 'Nội dung: <%s>\n' "$line"
done < ./input-crlf.txt
```

Phép `${line%$'\r'}` chỉ bỏ một CR **ở cuối giá trị**, nếu có; khác với xóa mọi CR trong file. Tuy nhiên, nếu CR ở cuối thực sự là dữ liệu có ý nghĩa của giao thức, thao tác này cũng làm mất dữ liệu. Chỉ chuẩn hóa sau khi biết rõ định dạng file.

## 9. Command substitution và sự biến mất của LF cuối

Trong Bash, `$(...)` lấy stdout của một lệnh làm giá trị. Nhưng **command substitution loại bỏ các LF liên tiếp ở cuối kết quả**. Đây là một quy tắc của shell, không phải lỗi của `printf`:

```bash
captured="$(printf 'first\n\n')"
printf '%s' "$captured" | od -An -tx1
```

`captured` chỉ còn `first`; hai LF cuối đã bị loại khi command substitution hoàn tất. LF bên trong chuỗi vẫn có thể được giữ.

Nếu một chương trình phải truyền dữ liệu **nguyên byte**, không nên lưu kết quả tùy ý bằng command substitution rồi hy vọng khôi phục được mọi LF hoặc NUL. Thay vào đó, hãy dùng file, pipe hoặc API xử lý luồng/byte phù hợp.

Khi mục tiêu chỉ là lấy một giá trị dạng một dòng, việc Bash bỏ LF cuối có thể thuận tiện. Nhưng cần phân biệt **lấy giá trị văn bản** với **sao chép dữ liệu nguyên dạng**.

## 10. NUL không phải LF: ranh giới đặc biệt của tên file Unix

Trên các hệ file kiểu POSIX, tên của một thành phần đường dẫn có thể chứa dấu cách, tab và cả LF; hai byte **không thể có trong một tên thành phần** là NUL (`0x00`) và dấu `/` (`0x2F`). Vì vậy, một danh sách file phân tách **chỉ bằng LF** là không an toàn cho mọi tên file hợp lệ.

NUL thường được chọn làm ký tự phân cách các đường dẫn, bởi một tên file không thể chứa NUL. Điều này khác với một file văn bản có các dòng được ngăn bằng LF.

| Cách truyền danh sách file | Có giữ được tên có LF? | Nhận xét |
|---|---|---|
| `ls` rồi tách theo dòng | Không đáng tin cậy | Output dành cho người đọc, còn tùy định dạng |
| `find ... -print` rồi `read` theo dòng | Không | LF trong tên bị hiểu là kết thúc bản ghi |
| `find ... -print0` rồi đọc phân cách NUL | Có, khi hai công cụ hỗ trợ | Phù hợp với đường dẫn POSIX tùy ý |
| Globbing trong Bash rồi xử lý từng phần tử có nháy | Có | Dùng khi không cần duyệt đệ quy |
| Mảng argv của một API tạo tiến trình | Có, trừ NUL bị cấm trong đối số | Không chuyển danh sách thành chuỗi rồi phân tách lại |

### Ví dụ Bash xử lý đường dẫn phân cách NUL

```bash
find . -type f -print0 |
while IFS= read -r -d '' path; do
  printf 'File: <%q>\n' "$path"
done
```

Trong Bash, `read -d ''` dùng NUL làm delimiter. `printf '%q'` tạo biểu diễn escape phù hợp với Bash cho mục đích quan sát, thay vì in trực tiếp LF hoặc ký tự điều khiển của tên file xuống terminal. Kết quả vẫn là **biểu diễn dành cho debug**, không nên tự động phân tích lại bằng `eval`.

Vì vòng lặp trên nhận dữ liệu qua pipeline, nó có thể chạy trong subshell tùy chế độ Bash; việc tăng biến đếm ở bên trong không nhất thiết thay đổi biến ở shell cha. Nếu cần giữ trạng thái vòng lặp ở shell hiện tại, trên Bash có thể dùng process substitution:

```bash
count=0
while IFS= read -r -d '' path; do
  ((count+=1))
done < <(find . -type f -print0)
printf 'Đếm được %s file\n' "$count"
```

Process substitution `< <(...)` là cú pháp Bash, không phải cú pháp POSIX `sh` chung. `find -print0` được nhiều bản triển khai hỗ trợ nhưng nên kiểm tra trên nền tảng mục tiêu. Không dùng kết quả đếm này làm căn cứ xóa file nếu chưa xác định đúng phạm vi duyệt.

## 11. NUL và giới hạn của biến, đối số và môi trường

Bash variables **không thể lưu byte NUL** làm một phần giá trị. Tương tự, trong mô hình chuỗi đối số/env thường gặp của tiến trình, NUL được dành làm ký tự kết thúc chuỗi. Bạn không thể dùng biến môi trường để truyền một buffer nhị phân tùy ý chứa NUL rồi giả định dữ liệu nguyên vẹn.

Ví dụ:

```bash
# Đoạn sau chỉ minh họa việc NUL không phù hợp làm dữ liệu biến:
# binary="$(printf 'A\0B')"
```

Với dữ liệu nhị phân, hãy truyền qua pipe, file descriptor, file hoặc API nhận byte array phù hợp. Đừng đổi NUL thành dòng mới để lưu tên file Unix: LF có thể là một phần hợp lệ của tên file, khiến danh sách mơ hồ.

PowerShell có chuỗi .NET và có thể biểu diễn ký tự null trong một số ngữ cảnh, nhưng điều đó **không có nghĩa** mọi API truyền đối số native hoặc môi trường tiến trình chấp nhận chuỗi chứa NUL. Khi cần truyền bytes, dùng stream/byte array thay vì dựa vào chuỗi command line.

## 12. PowerShell: nháy đơn, nháy kép và backtick escape

PowerShell không dùng cú pháp ANSI-C quoting `$'...'` của Bash. Quy tắc cơ bản:

- Nháy đơn `'...'` tạo **chuỗi literal**: không nội suy biến; để đưa dấu nháy đơn vào bên trong, lặp đôi `''`.
- Nháy kép `"..."` cho phép nội suy biến và các chuỗi escape dạng **backtick**, chẳng hạn backtick + `n`, `r` hoặc `t`.
- Backtick trong PowerShell là ký tự escape ở một số ngữ cảnh; nó **không** đồng nhất với backslash trong Bash và rất dễ bị che khuất khi đứng cuối dòng.

```powershell
$name = 'Lan'
Write-Output 'Xin chào $name'  # nguyên văn $name
Write-Output "Xin chào $name"  # nội suy thành Lan

$literal = 'A`tB'
$tabbed = "A`tB"
$withLf = "Dòng 1`nDòng 2"
$withCrLf = "Dòng 1`r`nDòng 2"
```

Sau khi PowerShell phân tích, `$literal` có ký tự backtick và `t`, còn `$tabbed` có tab thật. `$withLf` có LF thật và `$withCrLf` có CRLF. Trong ngữ cảnh trích dẫn Markdown, backtick là ký tự của cú pháp PowerShell escape trong chuỗi **nháy kép**, khác hẳn dấu nháy đơn literal.

### Nội suy biểu thức trong PowerShell

Khi cần truy cập thuộc tính hoặc biểu thức phức tạp bên trong một chuỗi nháy kép, dùng `$(...)`:

```powershell
$person = [pscustomobject]@{ Name = 'Lan' }
Write-Output "Tên: $($person.Name)"
```

Đây là cú pháp **PowerShell**, không giống command substitution `$(...)` của Bash. Cố gắng chép nguyên cách quoting của Bash sang PowerShell dễ tạo ra giá trị chứa escape không mong muốn.

### Tránh backtick cuối dòng nếu có lựa chọn rõ hơn

PowerShell cho phép backtick tiếp tục dòng trong một số trường hợp, nhưng một dấu cách sau backtick cuối dòng có thể làm mất tác dụng. Trong script có pipeline, dấu phẩy, dấu ngoặc hoặc toán tử thích hợp, thường có thể xuống dòng tự nhiên mà không cần backtick nối dòng. Ưu tiên biểu thức dễ đọc và kiểm tra.

## 13. PowerShell: ký tự điều khiển trong chuỗi và cách quan sát byte

Để quan sát byte UTF-8, sử dụng thư viện .NET:

```powershell
$text = "A`tB`r`nC`n"
$bytes = [System.Text.Encoding]::UTF8.GetBytes($text)
$hex = ($bytes | ForEach-Object { $_.ToString('X2') }) -join ' '
Write-Output $hex
```

Kết quả mong đợi:

```text
41 09 42 0D 0A 43 0A
```

Chuyển đổi thành byte là cách xác nhận dữ liệu thực thay vì suy luận theo cách terminal render. Đầu vào Unicode không thuộc ASCII sẽ tạo chuỗi byte UTF-8 dài hơn một byte; không nhầm số byte với độ dài theo ký tự hoặc số lượng ký tự hiển thị.

Để tạo dấu nháy kép literal trong chuỗi expandable, có thể escape bằng backtick hoặc dùng nháy đơn bên ngoài:

```powershell
Write-Output "Người dùng nói: `"Xin chào`""
Write-Output 'Người dùng nói: "Xin chào"'
Write-Output 'That''s correct'
```

Không chạy chuỗi người dùng chưa tin cậy qua `Invoke-Expression` chỉ để “giải mã escape”. Nếu đầu vào là chuỗi dữ liệu, cứ truyền chuỗi đó như một tham số hoặc dùng API phù hợp.

## 14. PowerShell: đọc file dòng với Get-Content và giữ nguyên nội dung

PowerShell có các cách đọc file với mức độ giữ nguyên dòng khác nhau.

```powershell
# File giả định có sẵn: ./example.txt
$lines = Get-Content -LiteralPath './example.txt'
$text = Get-Content -LiteralPath './example.txt' -Raw
```

- `Get-Content` mặc định thường xuất **từng dòng** và loại ký tự kết thúc dòng trong đối tượng chuỗi kết quả.
- `Get-Content -Raw` đọc nội dung thành **một chuỗi** (theo encoding được giải mã), thường giữ các ký tự kết thúc dòng đang có trong file.
- Cả hai đều là cách đọc **văn bản**, không phải cơ chế giữ nguyên mọi byte, nhất là khi file có encoding khác nhau hoặc dữ liệu nhị phân.
- Khi cần byte chính xác, có thể dùng `[System.IO.File]::ReadAllBytes(path)`.

Nếu dữ liệu có thể chứa LF hoặc CRLF khác nhau, cần phân biệt cách đếm dòng với cách đếm byte. Dùng `-Raw` khi bạn cần xác minh format dòng trước khi thay đổi dữ liệu.

Một file CRLF đọc bằng `-Raw` có thể được kiểm tra:

```powershell
$content = Get-Content -LiteralPath './example.txt' -Raw
$hasCrLf = $content.Contains("`r`n")
Write-Output "Có CRLF: $hasCrLf"
```

Nếu muốn chia văn bản thành các dòng một cách có chủ đích, phải xác định rõ chính sách đối với LF, CRLF và CR riêng lẻ. Dùng regex `-split '\r?\n'` có thể xử lý LF và CRLF, nhưng không tự hiểu mọi dạng kết thúc dòng, và có thể tạo phần tử rỗng khi văn bản kết thúc bằng LF.

## 15. LF, CRLF và lỗi script “đúng chữ nhưng không chạy”

Trên Unix, script có CRLF có thể gặp lỗi khó hiểu:

```text
/usr/bin/env: 'bash\r': No such file or directory
```

Đây là ví dụ thông báo khi phần shebang hoặc đường dẫn interpreter bị ảnh hưởng bởi ký tự CR từ dòng CRLF. Nếu file thật bắt đầu bằng `#!/usr/bin/env bash` rồi kết thúc bằng CRLF, một số cách thực thi có thể truyền tên interpreter có CR vào `env` và báo không tìm thấy. Thông báo chính xác phụ thuộc môi trường.

Trong Bash, một biến đọc từ file CRLF có thể chứa CR ở cuối:

```bash
IFS= read -r value < ./value-crlf.txt
printf '%s' "$value" | od -An -tx1
```

Nếu file chứa dòng `hello` với CRLF, byte cuối của `value` có thể là `0d`. Chuỗi `hello\r` không bằng `hello`, dù terminal có thể hiển thị khó phân biệt.

### Không chuyển CRLF sang LF một cách mù quáng

Trước khi sửa line ending, cần biết file là **script**, **file cấu hình văn bản**, **CSV**, **giao thức mạng** hay **dữ liệu nhị phân**. HTTP, một số định dạng file và nhiều giao thức quy định rõ CRLF; việc thay mọi `\r\n` bằng `\n` có thể vi phạm định dạng.

Khi chuyển đổi văn bản đã xác định rõ encoding và quy tắc xuống dòng, hãy kiểm tra diff và dữ liệu đầu ra. Tránh dùng lệnh xóa toàn bộ CR trong mọi file, vì CR đơn lẻ có thể là dữ liệu hợp lệ hoặc một phần định dạng cần giữ.

Với PowerShell, một số cmdlet ghi file khác nhau về encoding và cách kết thúc dòng giữa Windows PowerShell 5.1 và PowerShell 7+. `Set-Content`/`Out-File` có thể thêm newline theo hành vi mặc định; dùng `-NoNewline` khi cần và cmdlet hỗ trợ, đồng thời chỉ rõ encoding để giảm khác biệt nền tảng.

## 16. Ký tự điều khiển terminal: dữ liệu có thể ảnh hưởng cách hiển thị

Các ký tự điều khiển không chỉ có trong file. Một chuỗi hiển thị lên terminal có thể chứa:

- `CR`: quay con trỏ về đầu dòng; hữu ích cho tiến trình báo tiến độ nhưng có thể làm dòng nhìn khác với byte gốc.
- `BS`: lùi vị trí con trỏ trong một số terminal; có thể che khuất/ghi đè phần đã hiển thị.
- `ESC`: bắt đầu nhiều chuỗi điều khiển ANSI như đổi màu, di chuyển con trỏ hoặc các điều khiển khác phụ thuộc terminal.
- `BEL`: yêu cầu tín hiệu chuông trong một số terminal.
- `NUL`: thường không tạo ký tự hiển thị nhưng không có nghĩa bị loại khỏi mọi file hoặc luồng dữ liệu.

Ví dụ chuỗi ANSI đổi màu, chỉ dùng với terminal phù hợp:

```bash
# Có thể đổi màu chữ tạm thời trong terminal hỗ trợ ANSI.
printf '\033[31mChu mau do\033[0m\n'
```

Trong ví dụ, `\033` là cách ghi octal của ESC trong format của `printf`. Chuỗi `[31m` yêu cầu đổi màu chữ và `[0m` đặt lại định dạng. Dù hiển thị trông chỉ có chữ, luồng stdout vẫn có thêm các byte điều khiển.

### Rủi ro terminal injection qua log

Nếu in trực tiếp dữ liệu không tin cậy, ví dụ tên file tải từ internet hoặc thông điệp lỗi từ nguồn ngoài, dữ liệu có thể chứa chuỗi điều khiển khiến terminal:

- Di chuyển vị trí hiển thị, làm kết quả lệnh trông khác với nội dung thực.
- Che khuất hoặc làm rối log đang đọc.
- Tạo hyperlink/định dạng hoặc hành vi terminal khác tùy trình giả lập terminal.

Đây là **rủi ro ở tầng hiển thị**, khác với shell injection (khi dữ liệu bị phân tích thành cú pháp shell). Nên giữ dữ liệu dạng dữ liệu; khi cần log, hiển thị dưới dạng escaped hoặc loại/biến đổi có kiểm soát các ký tự điều khiển theo nhu cầu.

Trong Bash, có thể kiểm tra một giá trị bằng biểu diễn escape:

```bash
value=$'A\tB\nC'
printf 'Giá trị đã escape: %q\n' "$value"
```

`%q` tạo một cách biểu diễn phù hợp với Bash, giúp nhận diện tab/LF mà không in trực tiếp chúng. Không dùng `eval` để thực thi lại chuỗi escape từ nguồn không tin cậy.

## 17. Ký tự trong tên file: khác nhau giữa Unix và Windows

Trên hệ kiểu Unix, **tên file có thể chứa LF, tab, CR và nhiều ký tự điều khiển**, miễn không chứa NUL hoặc `/` trong một thành phần tên. Những tên này không thường gặp trong thực tế nhưng có thể xuất hiện do dữ liệu được tạo tự động hoặc từ nguồn bên ngoài.

Trên Windows, API đặt tên file thông thường có nhiều hạn chế hơn, gồm các ký tự bị cấm như `<`, `>`, `:`, `"`, `/`, `\`, `|`, `?`, `*` và các ký tự điều khiển từ U+0001 đến U+001F theo quy tắc Win32 thông dụng. Vì thế không thể áp trực tiếp ví dụ tạo tên file chứa LF trên POSIX sang Windows như một trường hợp chung.

| Trường hợp | Bash/POSIX | PowerShell/Windows |
|---|---|---|
| Tên có dấu cách | Hợp lệ, cần quote khi truyền cho shell | Hợp lệ, dùng path thành một giá trị |
| Tên có tab hoặc LF thật | Thường hợp lệ ở mức tên file POSIX | Bị hạn chế/cấm theo quy tắc tên file Windows thông dụng |
| Tên bắt đầu bằng `-` | Hợp lệ; chương trình có thể hiểu nhầm option | Có thể hợp lệ; tùy cmdlet/chương trình |
| Ký tự `/` trong một thành phần tên | Không hợp lệ, là dấu phân cách đường dẫn | Cũng dùng làm separator trong nhiều API |
| NUL | Không hợp lệ trong tên file | Không dùng làm ký tự tên file hợp lệ |
| Cách đọc chính xác tên đặc biệt | Quote, mảng đối số, delimiter NUL | `-LiteralPath` nếu cmdlet hỗ trợ; API file với đường dẫn rõ ràng |

Nếu script cần hỗ trợ đa nền tảng, hãy thiết kế tên file và quy tắc mã hóa phù hợp ngay từ đầu, không chỉ tìm cách escape một chuỗi để “chạy được” trên từng máy.

## 18. Thực hành Bash: tạo dữ liệu an toàn trong thư mục tạm

Bài thực hành chạy trên hệ có Bash, `mktemp` và `find` hỗ trợ `-print0`. Không cần sửa profile hoặc file bên ngoài thư mục tạm mới tạo.

```bash
practice_dir="$(mktemp -d)" || exit 1
printf 'Thư mục thực hành: %s\n' "$practice_dir"

space_file="$practice_dir/report 2026.txt"
newline_file="$practice_dir/"$'file\nxuong-dong.txt'

printf 'mot\thai\r\nhai\tba\n' > "$space_file"
printf 'file ten co LF\n' > "$newline_file"

printf '%s\n' '--- Byte của file nội dung ---'
od -An -tx1 "$space_file"

printf '%s\n' '--- Danh sách file được escape ---'
find "$practice_dir" -maxdepth 1 -type f -print0 |
while IFS= read -r -d '' path; do
  printf 'Path: %q\n' "$path"
done

# Kiểm tra kỹ hai đường dẫn cụ thể trước khi dọn:
# rm -- "$space_file" "$newline_file"
# rmdir -- "$practice_dir"
```

Phần tạo `newline_file` nối đường dẫn thư mục với một **tên file chứa LF thật**. Khi liệt kê, chương trình in biểu diễn escaped thay vì đưa tên trực tiếp thành nhiều dòng. Các lệnh dọn được để ở dạng chú thích, để người học kiểm tra thư mục và tên file trước khi xóa.

**Không chạy vòng `for file in $(ls)`** đối với bộ dữ liệu này: LF trong tên file sẽ làm kết quả tách thành các phần không thuộc cùng một đường dẫn.

## 19. Thực hành PowerShell: đọc CRLF và kiểm tra byte không sửa dữ liệu gốc

Bài thực hành dùng thư mục tạm mới có tên ngẫu nhiên, không cần thay đổi biến môi trường lâu dài.

```powershell
$dir = Join-Path ([IO.Path]::GetTempPath()) (
    'control-chars-' + [guid]::NewGuid().ToString('N')
)
$file = Join-Path $dir 'report 2026.txt'

try {
    New-Item -ItemType Directory -Path $dir -ErrorAction Stop | Out-Null

    $content = "mot`thai`r`nhai`tba`n"
    [IO.File]::WriteAllText(
        $file,
        $content,
        [Text.UTF8Encoding]::new($false)
    )

    $raw = Get-Content -LiteralPath $file -Raw -ErrorAction Stop
    Write-Output "Có CRLF: $($raw.Contains("`r`n"))"

    $bytes = [IO.File]::ReadAllBytes($file)
    $hex = ($bytes | ForEach-Object { $_.ToString('X2') }) -join ' '
    Write-Output "Bytes: $hex"
}
finally {
    if (Test-Path -LiteralPath $file) {
        Remove-Item -LiteralPath $file
    }
    if (Test-Path -LiteralPath $dir -PathType Container) {
        Remove-Item -LiteralPath $dir
    }
}
```

Đầu ra byte thường bắt đầu bằng `6D 6F 74 09 68 61 69 0D 0A` tương ứng `mot` + tab + `hai` + CRLF. `UTF8Encoding($false)` tạo UTF-8 không BOM trong ví dụ. Với Windows PowerShell 5.1 và PowerShell 7+, dùng API .NET giúp kiểm soát chính xác bytes ghi ra hơn là dựa vào một encoding mặc định của cmdlet.

Đoạn dọn file chỉ xóa đúng file/tên thư mục được tạo, không xóa đệ quy một thư mục bất kỳ. Trong tác vụ thực tế, cần bổ sung xử lý lỗi nếu file hoặc thư mục đang bị tiến trình khác sử dụng.

## 20. Bảng chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| Đường dẫn có dấu cách bị chia thành nhiều tham số | Bash mở rộng biến không có nháy | Dùng `"$path"` hoặc mảng đối số |
| In ra ký tự `\n` thay vì xuống dòng | Chuỗi literal không được parser đó giải mã escape | Bash `$'...'` hoặc format `printf`; PowerShell chuỗi nháy kép với backtick |
| File có chữ `^M` hoặc so sánh chuỗi thất bại | CR còn sót từ CRLF | Kiểm tra byte trước; chỉ loại CR cuối dòng khi định dạng cho phép |
| Script Unix báo interpreter có `\r` | CRLF trong shebang/script | Xác minh encoding/line ending rồi chuyển đúng định dạng |
| File có tên chứa LF bị xử lý thành hai file | Dùng danh sách phân tách theo dòng | Globbing có nháy hoặc `find -print0` + đọc NUL |
| Kết quả command substitution mất dòng trống cuối | Bash loại LF liên tiếp ở cuối `$(...)` | Dùng pipe/file để giữ bytes nếu cần |
| Log xuất hiện màu, nhảy con trỏ hoặc nội dung bị che | Dữ liệu chứa ESC/CR/BS hoặc ANSI sequence | Escape/kiểm soát dữ liệu khi hiển thị |
| PowerShell `Get-Content` cho số dòng khác số byte | Đang đọc và tách văn bản, không phải byte stream | Dùng `-Raw` hoặc `ReadAllBytes` theo mục tiêu |
| Một lệnh in thêm newline ngoài ý muốn | Dùng `echo`/`Write-Output` khi cần bytes chính xác | Dùng API byte/file hoặc `printf '%s'` phù hợp |
| Tên file hoạt động trên Unix nhưng không tạo được trên Windows | Quy tắc tên file và ký tự điều khiển khác nhau | Chọn tên file portable hoặc định dạng lưu thông tin thay thế |

Khi chưa biết lỗi xảy ra ở đâu, hãy kiểm tra theo thứ tự: **giá trị có ký tự gì → shell chia thành bao nhiêu đối số → ứng dụng nhận định dạng nào → bytes được ghi ra là gì → terminal hiển thị chúng ra sao**. Đừng chuyển đổi mọi dấu xuống dòng hoặc xóa ký tự điều khiển khi chưa biết dữ liệu nào cần giữ nguyên.

## 21. Quy tắc thực hành an toàn

1. **Giữ dữ liệu ở dạng dữ liệu.** Truyền đường dẫn và tham số thành từng đối số, không ghép chuỗi người dùng thành đoạn lệnh rồi gọi `eval` hoặc `Invoke-Expression`.
2. **Quote đúng lớp.** Bash dùng nháy đơn/kép và ANSI-C quoting; PowerShell có backtick escape trong chuỗi expandable. Không dùng một kiểu escape chung cho cả hai.
3. **Dùng format cố định khi in.** Trong Bash, ưu tiên `printf '%s\n' "$value"`; tránh cho dữ liệu chưa tin cậy làm format `printf`.
4. **Xử lý đường dẫn tùy ý bằng cơ chế phù hợp.** Trên POSIX, tên file có thể chứa LF; `-print0` và NUL-delimited input ngăn lỗi phân tách.
5. **Đừng dùng biến shell làm vùng nhớ nhị phân.** Nếu phải giữ NUL hoặc bytes nguyên dạng, sử dụng file/pipe/stream.
6. **Đừng mặc định line ending là LF hoặc CRLF.** Xem bytes và chuẩn định dạng trước khi chuyển.
7. **Tránh log ký tự điều khiển chưa xử lý.** Dữ liệu người dùng có thể làm terminal hiển thị sai, dù không có shell injection.
8. **Kiểm thử các ranh giới khó:** chuỗi rỗng, tên có dấu cách/tab, dòng cuối không LF, CRLF, Unicode và tên bắt đầu bằng dấu `-`.
9. **Không thay đổi tài nguyên thật khi học.** Thực hành trong thư mục tạm, kiểm tra tên/bytes trước khi xóa.
10. **Phân biệt văn bản và bytes trong API.** UTF-8, newline, BOM và cách giải mã có thể thay đổi quan sát; công cụ đọc text không phải trình sao chép nhị phân.

## 22. Câu hỏi tự kiểm tra

1. Vì sao `file name.txt` thường cần quoting khi truyền qua Bash, và có thể truyền nguyên một đối số dù chứa dấu cách không?
2. Trong Bash, sự khác nhau giữa `'a\nb'`, `"a\nb"` và `$'a\nb'` là gì?
3. Vì sao `printf '%s\n' "$value"` an toàn hơn việc dùng chính `$value` làm format string?
4. `IFS` ảnh hưởng mọi chuỗi trong Bash hay chỉ những ngữ cảnh phân tách cụ thể?
5. Vì sao nên dùng `IFS= read -r line` khi cần giữ backslash và khoảng trắng của dòng?
6. Tại sao command substitution `$(...)` không phù hợp để giữ nguyên mọi LF cuối của output?
7. Trên Unix, tên file có thể chứa LF không? Tại sao NUL lại được chọn để phân cách danh sách tên file?
8. Tại sao `find ... -print` rồi tách theo LF có thể sai? Bash cần dùng cách đọc nào với `-print0`?
9. Biến Bash và biến môi trường có lưu được NUL như một byte dữ liệu không?
10. Trong PowerShell, `'A`nB'` khác gì `"A`nB"`?
11. PowerShell `Get-Content -Raw` và `Get-Content` mặc định khác nhau ở chỗ nào?
12. Vì sao CRLF có thể gây lỗi “interpreter có `\r`” trong script Unix?
13. Mã ESC trong stdout có phải là shell injection không? Nó có thể gây tác dụng gì ở terminal?
14. Tại sao lệnh xử lý dòng cuối không có LF cần xét thêm điều kiện sau `read`?
15. Khi phải chuyển line ending, vì sao cần xác định định dạng và encoding trước?

**Gợi ý trả lời:** (1) quote để giữ một đối số; (2) hai trường hợp đầu chứa backslash và n dạng chữ, dạng `$'...'` tạo LF; (3) tránh dữ liệu bị diễn giải thành format; (4) tùy ngữ cảnh; (5) tránh cắt khoảng trắng và xử lý backslash; (6) Bash loại các LF liên tiếp cuối kết quả; (7) có, NUL không hợp lệ trong tên file POSIX; (8) LF có thể thuộc tên file, dùng `read -r -d ''`; (9) không, biến/đối số môi trường kiểu chuỗi không mang NUL nguyên dạng; (10) nháy đơn giữ literal, nháy kép diễn giải backtick+n; (11) `-Raw` trả văn bản như một chuỗi, giữ line endings; (12) CR ảnh hưởng shebang hoặc token interpreter; (13) không phải trực tiếp, nhưng có thể đổi giao diện hoặc log; (14) để không mất nội dung dòng cuối; (15) tránh làm hỏng dữ liệu/giao thức.

**Ghi nhớ:** dấu cách, tab, LF, CRLF, NUL và các ký tự điều khiển không chỉ là vấn đề trình bày. Chúng quyết định **ranh giới đối số, bản ghi, bytes và hành vi terminal**. Khi phân biệt đúng parser của Bash, PowerShell, chương trình và terminal, bạn có thể viết script xử lý dữ liệu nguyên vẹn, debug chính xác và tự động hóa an toàn.
