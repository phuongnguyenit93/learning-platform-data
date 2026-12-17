# Tìm nội dung bằng grep và biểu thức chính quy

Một quản trị viên Ubuntu thường cần tìm thông báo trong log, xem một khóa cấu hình nằm ở đâu hoặc lọc các dòng liên quan trước khi phân tích sâu. `grep` đọc văn bản và chọn dòng theo mẫu. Mẫu có thể là một chuỗi nguyên nghĩa hoặc một biểu thức chính quy mô tả nhiều chuỗi khác nhau; chọn đúng chế độ giúp tránh lấy quá nhiều kết quả hoặc bỏ sót điều cần tìm.

Bài thuộc chương Xử lý văn bản, dùng **Bash và GNU grep trên Ubuntu**. Người học sẽ tìm chuỗi, kiểm soát kết quả hiển thị, viết regex cơ bản theo chế độ BRE/ERE và diễn giải mã kết thúc. Dữ liệu thực hành được tạo trong thư mục tạm riêng; các truy vấn chỉ đọc, không sửa log hay cấu hình hệ thống.

## 1. Grep tìm nội dung, không tìm tên tệp

Dạng cơ bản:

```text
grep [TUY_CHON] MAU [TEP...]
```

Ví dụ:

```bash
grep 'ERROR' app.log
```

Nếu đọc được tệp, grep chọn các dòng có phần nội dung khớp `ERROR`. Theo mặc định, nó in **cả dòng** được chọn, không chỉ từ ERROR. Nó không yêu cầu tên tệp phải chứa ERROR.

Nếu không chỉ định tệp trong một lệnh không đệ quy, grep đọc stdin. Vì vậy:

```bash
printf '%s\n' 'INFO ready' 'ERROR timeout' | grep 'ERROR'
```

Kết quả là `ERROR timeout`. Với một lệnh grep thiếu đối số tệp, terminal có thể đang chờ dữ liệu từ bàn phím thay vì “bị treo”. Dùng Ctrl+D để kết thúc luồng nhập khi thích hợp, hoặc Ctrl+C để bỏ lần thử không cần tiếp tục.

Những câu hỏi khác nhau cần công cụ khác nhau:

| Câu hỏi | Hướng công cụ |
| --- | --- |
| Tệp tên `app.conf` nằm ở đâu? | `find` hoặc `locate` |
| Trong `app.conf` có khóa PORT nào? | `grep` đọc nội dung |
| Tệp nào trong một cây chứa một chuỗi? | `grep -r` kết hợp lựa chọn đầu ra tên tệp |
| Giá trị cấu hình đang có hiệu lực là gì? | Cần hiểu định dạng và cách ứng dụng đọc cấu hình |

Grep không tự biết dòng bị comment, khóa bị ghi đè ở tệp khác hoặc dữ liệu đang được ứng dụng sử dụng. Một dòng xuất hiện trong văn bản là bằng chứng về nội dung đã đọc, chưa phải kết luận về trạng thái vận hành.

## 2. Chuẩn bị dữ liệu có số dòng biết trước

Tạo thư mục riêng:

```bash
lab_grep_dir=$(mktemp -d) &&
  printf 'Thu muc lab: %s\n' "$lab_grep_dir"
```

Chỉ tiếp tục nếu tạo thành công. Các ví dụ dùng cùng biến `lab_grep_dir` trong một phiên Bash.

Tạo tệp tổng hợp để thử mẫu. Đây là dữ liệu học, cố ý đặt nhiều loại dòng cạnh nhau; không phải định dạng log hay cấu hình thực của một dịch vụ:

```bash
cat > "$lab_grep_dir/sample.txt" <<'LAB_TEXT'
# lab text fixture
INFO boot host=ubuntu-lab status=started
WARN disk percent=85 path=/var
ERROR network host=api.example.com code=timeout retry=1
INFO apt package=openssh-server status=checked
ERROR disk path=/data code=read-failed retry=2
error service name=demo code=not-ready retry=0

PORT=8080
# PORT=9090
PORT=80
NAME=ubuntu-lab
message=literal a.b [lab] $HOME
message=axb
status=ok status=ok
status=ok
CRITICAL backup code=missing
port=443
LAB_TEXT
```

Delimiter của here-document được quote để `$HOME` ở dòng mẫu giữ nguyên nghĩa, không được Bash thay bằng đường dẫn home. Tệp có **18 dòng**, gồm một dòng rỗng ở vị trí 8; mỗi dòng đều kết thúc bằng newline.

Xem cùng số dòng, bao gồm dòng rỗng:

```bash
nl -ba -- "$lab_grep_dir/sample.txt"
```

Những vị trí cần nhớ để đối chiếu:

| Dòng | Dữ kiện |
| ---: | --- |
| 3 | WARN ở đầu dòng |
| 4 và 6 | ERROR viết hoa ở đầu dòng |
| 7 | error viết thường ở đầu dòng |
| 8 | Dòng rỗng |
| 9 và 11 | PORT viết hoa, có giá trị 8080 và 80 |
| 10 | PORT nằm trong một dòng comment mẫu |
| 13 | Chuỗi literal `a.b [lab] $HOME` |
| 14 | Có chuỗi `axb` |
| 15 và 16 | Tổng cộng ba lần xuất hiện `status=ok` trên hai dòng |
| 17 | CRITICAL ở đầu dòng |
| 18 | port viết thường |

Không cần dùng dữ liệu đang thay đổi ở `/var/log` để kiểm tra một regex mới. Bộ mẫu nhỏ giúp ta biết trước cả các dòng phải khớp và các dòng không được khớp.

## 3. Bắt đầu bằng chuỗi nguyên nghĩa với -F

Khi cần tìm đúng một đoạn dữ liệu, `-F` thường diễn đạt ý định rõ nhất:

```bash
grep -nF -- 'a.b' "$lab_grep_dir/sample.txt"
```

Kết quả chọn dòng 13. Trong chế độ fixed strings, dấu chấm là dấu chấm, không phải toán tử regex.

So sánh:

```bash
grep -n -- 'a.b' "$lab_grep_dir/sample.txt"
```

Lần này grep dùng regex mặc định: dấu `.` khớp một ký tự. Cả `a.b` ở dòng 13 và `axb` ở dòng 14 đều khớp.

Tìm một chuỗi có các ký tự thường mang ý nghĩa đặc biệt:

```bash
grep -nF -- '[lab] $HOME' "$lab_grep_dir/sample.txt"
```

Kết quả là dòng 13. Có hai lớp cần hiểu:

1. Nháy đơn giữ `$HOME` và các ký tự mẫu nguyên vẹn khi Bash xử lý.
2. `-F` yêu cầu grep dùng chúng như chuỗi dữ liệu, không diễn giải regex.

Chỉ thêm quote không tự tắt regex. Ngược lại, chỉ dùng `-F` không ngăn Bash mở rộng `$HOME` nếu người viết dùng nháy kép cho một chuỗi muốn giữ literal.

Ví dụ tìm dữ liệu từ biến:

```bash
lab_needle='[lab] $HOME'
grep -nF -e "$lab_needle" -- "$lab_grep_dir/sample.txt"
```

Quote phép mở rộng giữ một đối số; `-F` giữ nghĩa dữ liệu của mẫu. Không cần dùng `eval` hay tạo thêm một lớp shell để đưa mẫu vào grep.

## 4. Kiểm soát dòng được chọn và dạng đầu ra

Các tùy chọn thường dùng:

| Tùy chọn | Tác dụng |
| --- | --- |
| `-n` | Thêm số dòng, bắt đầu từ 1 trong từng tệp |
| `-H` | Luôn thêm tên tệp vào đầu ra |
| `-i` | Bỏ phân biệt hoa/thường theo quy tắc được hỗ trợ |
| `-v` | Chọn các dòng không khớp |
| `-c` | Đếm dòng được chọn theo từng tệp |
| `-l` | Chỉ in tên tệp có dòng được chọn |
| `-L` | Chỉ in tên tệp không có dòng được chọn |
| `-o` | Chỉ in những phần khớp không rỗng |
| `-m N` | Giới hạn số dòng được chọn đọc từ mỗi tệp |
| `--color=auto` | Tô màu khi đầu ra phù hợp với terminal |

Các nhóm lựa chọn và định dạng đầu ra được mô tả trong [trang hướng dẫn GNU grep](https://www.man7.org/linux/man-pages/man1/grep.1.html). Chọn tùy chọn dựa trên thông tin cần trả lời, tránh ghép các chế độ đầu ra không cần thiết.

### Phân biệt hoa/thường

```bash
grep -nF -- 'ERROR' "$lab_grep_dir/sample.txt"
grep -niF -- 'ERROR' "$lab_grep_dir/sample.txt"
```

Lệnh đầu chọn dòng 4 và 6. Lệnh sau thêm dòng 7 có `error`. Không sửa tệp để chuẩn hóa chữ hoa chỉ nhằm quan sát khác biệt này.

### Đảo lựa chọn dòng

```bash
grep -nv -- '^#' "$lab_grep_dir/sample.txt"
```

Các dòng bắt đầu bằng `#` là 1 và 10 bị loại. Dòng rỗng 8 vẫn có thể được in vì nó không khớp mẫu comment.

`-v` đảo kết quả **cả mẫu**, không có nghĩa xóa riêng phần ký tự đã khớp ra khỏi mỗi dòng.

### Giới hạn kết quả

```bash
grep -nm 1 -- '^ERROR ' "$lab_grep_dir/sample.txt"
```

Chỉ dòng ERROR đầu tiên được chọn, tức dòng 4. Có `-m 1` không thể dùng kết quả này để kết luận tệp chỉ có một lỗi. Với nhiều tệp, giới hạn áp dụng theo từng tệp, không phải một hạn mức chung cho toàn truy vấn.

## 5. Đếm dòng khác đếm lần xuất hiện

```bash
grep -cF -- 'status=ok' "$lab_grep_dir/sample.txt"
```

Kết quả là **2**, vì hai dòng 15 và 16 có mẫu. Dòng 15 chứa hai lần nhưng vẫn là một dòng được chọn.

Xem riêng từng phần khớp:

```bash
grep -oF -- 'status=ok' "$lab_grep_dir/sample.txt"
```

Đầu ra có ba dòng `status=ok`, vì ba lần khớp không rỗng được in riêng. Với mẫu cụ thể không có newline này, có thể đếm:

```bash
grep -oF -- 'status=ok' "$lab_grep_dir/sample.txt" | wc -l
```

Kết quả là **3**. Không biến cách đếm này thành một quy tắc cho mọi biểu thức: regex có thể cho khớp rỗng, phần khớp của grep không chồng lấn theo cách một người có thể tự đếm, và nhiều bản ghi thực có định dạng khác.

`grep -c` với nhiều tệp thường trả một số cho từng tệp, không tự cộng thành tổng toàn cây. Mục đích của các tùy chọn là khác nhau; hãy xác định đang cần số dòng, số phần khớp hay số tệp có kết quả.

Các pipeline đếm còn cần xem trạng thái nguồn nếu độ đầy đủ quan trọng. `wc` có thể đếm 0 dòng thành công dù grep trước nó gặp lỗi đọc; chỉ nhìn số in ra là chưa đủ.

## 6. Regex là mẫu chuỗi, không phải wildcard tên tệp

Biểu thức chính quy kết hợp những phần nhỏ để mô tả các chuỗi có thể khớp. Grep thường chọn một dòng khi **bất kỳ phần nào** của dòng khớp, trừ khi yêu cầu khớp cả dòng.

Một khác biệt quan trọng:

| Ký hiệu | Trong glob của shell | Trong regex đang học |
| --- | --- | --- |
| `*` | Nhiều ký tự tùy ý trong tên | Lặp phần tử đứng trước từ 0 lần trở lên |
| `.` | Thường là dấu chấm dữ liệu | Một ký tự bất kỳ trong dòng |
| `?` | Một ký tự tùy ý trong tên | Trong ERE, phần tử trước có thể xuất hiện 0 hoặc 1 lần |
| `.*` | Không có cùng ý nghĩa regex | Dấu chấm được lặp 0 hoặc nhiều lần |

Muốn regex tìm mọi dòng có đuôi `.conf`, ý định có thể được biểu diễn bằng `\.conf$`, không phải `*.conf`. Muốn tìm tên tệp bằng glob, dùng công cụ/chế độ nhận glob theo đúng chức năng.

Ví dụ tách biệt hai lớp:

```bash
grep -nE -- '^PORT=[0-9]+$' "$lab_grep_dir/sample.txt"
```

Bash giữ mẫu trong nháy đơn; grep nhận mẫu ERE rồi chọn dòng theo cấu trúc. Chuỗi này không phải lệnh shell được chạy cho từng dòng.

Tài liệu [regex(7)](https://www.man7.org/linux/man-pages/man7/regex.7.html) mô tả nền tảng regex POSIX. Trong bài, các ví dụ nhóm, OR và dấu `+` sẽ ghi rõ `grep -E` để cách đọc nhất quán.

## 7. Các phần tử regex cốt lõi

Bảng dưới dùng cú pháp **ERE với `grep -E`**, trừ các ví dụ chỉ cần phần chung:

| Thành phần | Ý nghĩa |
| --- | --- |
| `abc` | Chuỗi abc theo thứ tự |
| `.` | Một ký tự trong dòng |
| `^` | Neo đầu dòng ở vị trí cú pháp thích hợp |
| `$` | Neo cuối dòng ở vị trí cú pháp thích hợp |
| `[abc]` | Một ký tự trong nhóm a, b, c |
| `[^abc]` | Một ký tự không thuộc nhóm |
| `[0-9]` | Khoảng chữ số theo quy tắc locale; dùng C khi cần quy tắc ASCII rõ |
| `[[:digit:]]` | Lớp ký tự chữ số |
| `[[:space:]]` | Lớp ký tự khoảng trắng |
| `x*` | x xuất hiện 0 hoặc nhiều lần |
| `x+` | x xuất hiện 1 hoặc nhiều lần |
| `x?` | x xuất hiện 0 hoặc 1 lần |
| `x{2,4}` | x xuất hiện từ 2 đến 4 lần |
| `(ab)` | Nhóm các phần tử |
| `a|b` | Lựa chọn a hoặc b |

### Neo đầu dòng

```bash
grep -n -- '^ERROR ' "$lab_grep_dir/sample.txt"
```

Chọn dòng 4 và 6. Dấu cách sau ERROR là một phần mẫu, giúp tránh lấy một tiền tố dài hơn như ERROR_COUNT nếu có trong dữ liệu khác.

### Neo cả hai đầu

```bash
grep -nE -- '^PORT=[0-9]+$' "$lab_grep_dir/sample.txt"
```

Chọn dòng 9 và 11: `PORT=8080`, `PORT=80`. Dòng comment 10 không bắt đầu bằng PORT; dòng 18 khác chữ hoa/thường. Nếu có khoảng trắng cuối dòng thì mẫu này sẽ không khớp vì đã yêu cầu số ngay trước cuối dòng.

### Dấu chấm dữ liệu

Để tìm literal bằng regex, có thể escape dấu chấm:

```bash
grep -n -- 'a\.b' "$lab_grep_dir/sample.txt"
```

Chỉ dòng 13 khớp. Với bài toán hoàn toàn là chuỗi dữ liệu, `grep -F 'a.b'` vẫn dễ đọc hơn việc tự escape mọi toán tử regex.

### Nhóm ký tự không phải một chuỗi lựa chọn dài

`[ERROR]` nghĩa là một ký tự trong các chữ E, R, O; nó không có nghĩa chuỗi ERROR. Muốn ERROR hoặc WARN theo ERE, dùng `(ERROR|WARN)`.

Trong bracket expression, `^` đầu nhóm có nghĩa phủ định, khác neo `^` đầu dòng. Cùng ký tự có nghĩa khác nhau theo vị trí; đọc cả cấu trúc thay vì học thuộc từng dấu rời.

## 8. Khoảng trắng và số lượng lặp

Tìm các khóa PORT có số ở cuối:

```bash
grep -nE -- '^PORT=[[:digit:]]+$' "$lab_grep_dir/sample.txt"
```

Hai cặp ngoặc vuông trong `[[:digit:]]` là cú pháp lớp ký tự nằm trong bracket expression. Viết `[:digit:]` thiếu lớp ngoặc ngoài không mang cùng ý nghĩa.

Nếu ý định là cho phép khoảng trắng quanh dấu `=`:

```bash
grep -nE -- '^PORT[[:space:]]*=[[:space:]]*[0-9]+[[:space:]]*$' \
  "$lab_grep_dir/sample.txt"
```

Mẫu linh hoạt hơn nhưng không tự hiểu dấu quote, escape hay quy tắc cấu hình của mọi ứng dụng. Nó vẫn chỉ là một tiêu chí văn bản.

Giới hạn số lượng chữ số:

```bash
grep -nE -- '^PORT=[0-9]{2}$' "$lab_grep_dir/sample.txt"
grep -nE -- '^PORT=[0-9]{4}$' "$lab_grep_dir/sample.txt"
```

Lần lượt chọn dòng 11 và dòng 9. Một giá trị có 2 hoặc 4 chữ số chưa chắc là port hợp lệ theo ứng dụng; regex này chỉ kiểm tra hình thức và số lượng chữ số, không kiểm tra miền giá trị của cổng mạng.

Cẩn thận với mẫu `x*`: nó khớp được chuỗi rỗng vì x có thể xuất hiện 0 lần. Một mẫu như `ERROR*` không có nghĩa “ERROR rồi phần đuôi bất kỳ”: nó là `ERRO` rồi chữ R lặp. Khi chỉ muốn có ERROR ở đâu đó, mẫu `ERROR` đã đủ; không cần thêm `.*` hai đầu.

## 9. BRE và ERE: chọn chế độ rồi mới đọc dấu escape

Grep mặc định dùng **BRE**; `grep -E` dùng **ERE**. Trong GNU grep, nhiều khả năng được biểu đạt bằng các cách viết khác nhau. Các toán tử như nhóm, lựa chọn, `+`, `?` và khoảng lặp cần được đọc theo đúng chế độ.

Ví dụ nhóm lựa chọn theo ERE:

```bash
grep -nE -- '^(ERROR|WARN) ' "$lab_grep_dir/sample.txt"
```

Dạng tương ứng theo BRE của GNU grep có nhiều backslash hơn:

```bash
grep -n -- '^\(ERROR\|WARN\) ' "$lab_grep_dir/sample.txt"
```

Cả hai chọn dòng 3, 4 và 6 trong dữ liệu mẫu. Tuy nhiên, một số phần mở rộng của GNU BRE không phải cú pháp BRE khả chuyển tới mọi implementation. Khi chủ đích là nhóm/lựa chọn, ERE thường dễ trình bày và đọc hơn.

Đừng viết `grep 'ERROR|WARN'` rồi giả định dấu `|` có chức năng OR theo chế độ mặc định. Cũng đừng thêm backslash vào mọi dấu đặc biệt của ERE theo thói quen: escape có thể làm nó trở thành ký tự dữ liệu hoặc thay ý nghĩa.

Một số môi trường có các tên cũ `egrep` và `fgrep`; bài dùng trực tiếp `grep -E` và `grep -F` để thể hiện chế độ ngay trong lệnh. `grep -P` chọn một họ cú pháp khác với hỗ trợ tùy bản cài; bài cơ bản không cần PCRE, lookaround hay backreference để hoàn thành các yêu cầu đã đặt.

Không lấy một regex thử ở trình kiểm tra trực tuyến rồi mặc định chạy nguyên vẹn trong grep. Hãy đối chiếu họ cú pháp, flags, locale và dữ liệu theo dòng.

## 10. OR, AND và vị trí của nhóm

### Nhiều mẫu bằng -e có nghĩa OR

```bash
grep -n -e '^ERROR ' -e '^WARN ' -- "$lab_grep_dir/sample.txt"
```

Một dòng chỉ cần khớp một trong các mẫu. Kết quả là dòng 3, 4 và 6, không yêu cầu mỗi dòng chứa cả ERROR lẫn WARN.

Dạng ERE dễ đọc tương ứng:

```bash
grep -nE -- '^(ERROR|WARN) ' "$lab_grep_dir/sample.txt"
```

Ngoặc cho cả hai lựa chọn cùng chịu neo đầu dòng và dấu cách theo sau. Viết `^ERROR|WARN` lại có nghĩa nhánh ERROR cần ở đầu dòng, còn nhánh WARN có thể nằm ở vị trí khác.

### Hai điều kiện trên cùng dòng

Muốn dòng ERROR đồng thời chứa `network`, có thể lọc hai bước:

```bash
grep -- '^ERROR ' "$lab_grep_dir/sample.txt" |
  grep -F -- 'network'
```

Dòng 4 được chọn. Không thêm số dòng hay màu ở bước đầu nếu bước sau cần đọc cấu trúc nguyên gốc của dòng. Ví dụ bước đầu có `-n` sẽ tạo tiền tố số, ảnh hưởng một regex `^ERROR` ở bước sau.

Một mẫu đơn phù hợp với **thứ tự và định dạng của bộ mẫu**:

```bash
grep -nE -- '^ERROR network ' "$lab_grep_dir/sample.txt"
```

Không dùng `ERROR.*network` làm cách biểu đạt AND không phụ thuộc thứ tự: nó yêu cầu ERROR xuất hiện trước network. Khi định dạng đã có trường rõ, lọc đúng ranh giới trường giúp tránh lấy từ xuất hiện trong thông điệp tự do.

### Đọc mẫu từ tệp

```bash
printf '%s\n' '^ERROR ' '^WARN ' > "$lab_grep_dir/patterns.regex"
grep -n -f "$lab_grep_dir/patterns.regex" -- "$lab_grep_dir/sample.txt"
```

Mỗi dòng tệp mẫu là một mẫu tìm, được kết hợp theo OR. `-f` là **tệp chứa mẫu**, khác các tệp dữ liệu cần đọc.

Nếu danh sách là các chuỗi literal, dùng `-F -f`. Một dòng rỗng trong danh sách mẫu có thể khớp mọi dòng; một tệp không có mẫu nào lại khớp không dòng nào. Kiểm tra nội dung danh sách khi một truy vấn bỗng chọn toàn bộ dữ liệu.

## 11. Khớp cả dòng, khớp từ và giới hạn của ranh giới

### Khớp cả dòng bằng -x

```bash
grep -nFx -- 'PORT=80' "$lab_grep_dir/sample.txt"
```

Chỉ dòng 11 khớp. Nếu bỏ `-x`:

```bash
grep -nF -- 'PORT=80' "$lab_grep_dir/sample.txt"
```

Dòng 9 `PORT=8080` cũng được chọn vì chứa đoạn `PORT=80` ở đầu. `-x` rất hữu ích khi yêu cầu đúng cả một dòng literal, không cần tự chuyển mẫu sang regex có neo.

### Khớp từ bằng -w

Quan sát với dữ liệu ngắn:

```bash
printf '%s\n' 'apt' 'apt-get' 'apt_cache' 'myapt' |
  grep -wF -- 'apt'
```

Kết quả là `apt` và `apt-get`. Dấu `-` tạo ranh giới phù hợp, còn underscore trong `apt_cache` thuộc nhóm ký tự từ theo quy tắc của grep.

“Từ” ở đây là khái niệm kỹ thuật dựa trên chữ, số và underscore; nó không tự tương đương một trường cấu hình, một tên gói đầy đủ hay cách tách từ tiếng Việt. Nếu cần đúng cả tên gói `apt`, chọn định dạng đầu vào và điều kiện khớp tương ứng thay vì coi `-w` là bộ phân tích gói.

Tương tự, khớp một địa chỉ IP bằng mẫu chữ số có dấu chấm chưa chứng minh địa chỉ có giá trị hợp lệ. Regex hữu ích để chọn ứng viên, còn kiểm tra ngữ nghĩa có thể cần công cụ hiểu miền dữ liệu.

## 12. Xem ngữ cảnh quanh kết quả

Khi điều tra lỗi, dòng trước/sau có thể giải thích nguyên nhân:

```bash
grep -n -B 1 -A 1 -- '^ERROR ' "$lab_grep_dir/sample.txt"
```

`-B 1` lấy một dòng trước, `-A 1` lấy một dòng sau. Có thể dùng `-C 1` để lấy một dòng ở cả hai phía.

Trong bộ mẫu, các vùng quanh dòng 4 và 6 có phần tiếp giáp/chồng nhau; grep có thể gộp vùng để không lặp lại cùng dòng ngữ cảnh. Đừng đếm toàn bộ dòng đầu ra này như số lỗi.

GNU grep thường dùng dấu phân cách khác cho dòng khớp và dòng ngữ cảnh, có thể thêm dòng `--` giữa các nhóm tách biệt. Đây là dữ liệu trình bày cho người đọc, không phải bản sao thuần của tệp đầu vào.

Dùng màu cho terminal:

```bash
grep --color=auto -n -- '^ERROR ' "$lab_grep_dir/sample.txt"
```

Khi muốn lưu kết quả để công cụ khác đọc, đặt rõ `--color=never` để không chèn mã điều khiển màu vào dữ liệu. Không dùng `--color=always` rồi giả định các ký tự escape không ảnh hưởng bộ phân tích tiếp theo.

Ngữ cảnh lấy theo dòng văn bản, không tự gom đúng một giao dịch, một sự kiện nhiều dòng hoặc toàn bộ stack trace. Phải biết định dạng log để chọn phạm vi đủ cho câu hỏi đang điều tra.

## 13. Tìm trong nhiều tệp và cây thư mục

Tạo một cây nhỏ riêng:

```bash
mkdir -p -- "$lab_grep_dir/tree/conf" \
  "$lab_grep_dir/tree/logs" \
  "$lab_grep_dir/tree/docs" \
  "$lab_grep_dir/tree/cache"

printf '%s\n' '# sample config' 'PORT=8080' 'MODE=lab' \
  > "$lab_grep_dir/tree/conf/app.conf"

printf '%s\n' 'INFO service ready' 'ERROR service code=timeout' \
  > "$lab_grep_dir/tree/logs/app.log"

printf '%s\n' 'Documentation mentions ERROR without an event.' \
  > "$lab_grep_dir/tree/docs/ghi chu.txt"

printf '%s\n' 'ERROR cache only' \
  > "$lab_grep_dir/tree/cache/cache.log"
```

Tìm đệ quy, giữ tên tệp và số dòng:

```bash
grep -rHn -- '^ERROR ' "$lab_grep_dir/tree"
```

Chọn `logs/app.log` dòng 2 và `cache/cache.log` dòng 1. Tệp tài liệu có chữ ERROR nhưng không ở đầu dòng nên không khớp mẫu này.

Chỉ tìm trong cấu hình `.conf`:

```bash
grep -rHn --include='*.conf' -F -e 'PORT=' -- "$lab_grep_dir/tree"
```

Kết quả là dòng PORT trong `conf/app.conf`. `--include` dùng mẫu **tên tệp**, trong khi `-e 'PORT='` tìm **nội dung**. Dấu quote ở `*.conf` giữ glob để grep xử lý theo quy tắc của tùy chọn, không để Bash mở rộng trước.

Loại cây cache:

```bash
grep -rHn --exclude-dir='cache' -e '^ERROR ' -- "$lab_grep_dir/tree"
```

Lúc này còn kết quả trong `logs/app.log`. Tùy chọn thư mục được hiểu theo quy tắc khớp tên của grep; không mặc định mọi chuỗi giống đường dẫn là bộ lọc tổng quát cho bất kỳ cấp nào.

### -r khác -R

GNU `-r` đi đệ quy nhưng bỏ các symlink gặp trong quá trình đi qua cây, trong khi vẫn có hành vi đi theo liên kết được nêu trực tiếp ở dòng lệnh. `-R` đi theo toàn bộ symlink trong quá trình tìm. Dùng `-R` có thể mở rộng phạm vi ra ngoài cây người viết đang hình dung.

Đọc [GNU grep: File and Directory Selection](https://www.gnu.org/software/grep/manual/html_node/File-and-Directory-Selection.html) khi lựa chọn đệ quy, include và exclude. Trong bài, cây lab không có symlink nên kết quả không phụ thuộc trường hợp đó.

Không cần quét `/` với `sudo` để tìm một khóa trong ứng dụng đã biết thư mục. Giới hạn cây giúp giảm nhiễu, tránh dữ liệu không liên quan và hiểu rõ ý nghĩa của kết quả rỗng.

## 14. Chỉ cần tên tệp thì dùng -l

```bash
grep -rlF -- 'ERROR' "$lab_grep_dir/tree"
```

Grep in các tên tệp có dòng được chọn, không in toàn dòng. Với dữ liệu cây mẫu, nó chọn cả log ứng dụng, log cache và tài liệu có chữ ERROR.

Đừng dùng `grep ... | cut -d ':' -f 1` để lấy tên từ đầu ra thông thường rồi coi đó là cách xử lý mọi tên tệp. Tên có thể chứa dấu hai chấm hoặc newline; các tiền tố trình bày không phải một giao thức tên tệp đầy đủ.

Nếu chuyển danh sách cho công cụ khác, GNU grep có `-Z`:

```bash
grep -rlZF -- 'ERROR' "$lab_grep_dir/tree" |
  xargs -0 -r stat --format='%s byte %n' --
```

`-lZ` kết thúc từng tên bằng NUL; GNU `xargs -0` đọc ranh giới đó, `-r` không gọi lệnh khi không có tên. Lệnh `stat` chỉ đọc thuộc tính để minh họa việc truyền tên đúng, không sửa/xóa tệp.

`-Z` không giống `-z`: `-Z` điều khiển dấu phân cách sau tên tệp; `-z` thay ranh giới bản ghi dữ liệu bằng NUL và thay mô hình xử lý đầu vào. Không đổi qua lại chỉ vì cả hai đều nhắc NUL.

Một đường dẫn được truyền đúng vẫn có thể không còn tồn tại khi lệnh sau chạy, hoặc nội dung đã thay đổi. Giữ ranh giới tên giải quyết lỗi phân tách, không khóa filesystem trong suốt pipeline.

## 15. Mã kết thúc: tìm thấy, không tìm thấy và lỗi

Đối với GNU grep thông thường:

| Mã | Ý nghĩa cơ bản |
| ---: | --- |
| 0 | Có ít nhất một dòng được chọn |
| 1 | Không có dòng được chọn |
| 2 | Có lỗi theo quy tắc của GNU grep |

Các implementation khác có thể dùng mã lớn hơn 2 cho lỗi; khi cần khả chuyển, coi nhóm lớn hơn 1 là lỗi thay vì chỉ kiểm tra đúng 2. Ngoại lệ liên quan `-q` được mô tả trong [GNU grep: Exit Status](https://www.gnu.org/software/grep/manual/html_node/Exit-Status.html).

Thử một trường hợp không có kết quả:

```bash
grep -F -- 'KHONG_CO_CHUOI_NAY' "$lab_grep_dir/sample.txt"
lab_grep_rc=$?
printf 'status=%s\n' "$lab_grep_rc"
```

Kết quả là mã 1, không phải lỗi mở tệp. Phải lưu `$?` ngay sau lệnh; một lệnh in hoặc gán khác xen giữa có thể thay mã mà ta định đọc.

Phân loại tường minh:

```bash
if grep -F -- 'CRITICAL' "$lab_grep_dir/sample.txt" > /dev/null; then
    printf '%s\n' 'Co dong duoc chon'
else
    lab_grep_rc=$?
    case "$lab_grep_rc" in
        1) printf '%s\n' 'Khong co dong duoc chon' ;;
        *) printf 'Khong tim kiem duoc day du, status=%s\n' \
             "$lab_grep_rc" >&2 ;;
    esac
fi
```

Với mẫu hiện tại, có CRITICAL ở dòng 17 nên nhánh đầu chạy. Thay mẫu bằng chuỗi không có để quan sát nhánh mã 1.

### -q trả lời điều kiện tồn tại, có thể dừng sớm

```bash
if grep -qF -- 'CRITICAL' "$lab_grep_dir/sample.txt"; then
    printf '%s\n' 'Tim thay CRITICAL'
fi
```

`-q` không in stdout và có thể kết thúc ngay khi có kết quả. Nó tiện cho câu hỏi có/không nhưng không dùng để chứng minh toàn bộ nhiều tệp đã được đọc không lỗi: khi có dòng khớp, GNU grep có thể trả 0 dù một lỗi đã được phát hiện.

`-s` là tùy chọn khác, dùng để ẩn một số thông báo lỗi về tệp. Ẩn thông báo không sửa quyền hay tạo tệp bị thiếu. Không ghép `-qs` vào mọi truy vấn chỉ để đầu ra sạch rồi mất khả năng phân biệt nguyên nhân.

Với `-v`, trạng thái dựa trên việc có **dòng sau đảo lựa chọn**, không phải việc mẫu gốc xuất hiện hay không. Luôn diễn giải “dòng được chọn” theo chính các tùy chọn đang dùng.

## 16. Những yếu tố dữ liệu làm kết quả khác dự đoán

### Mẫu bắt đầu bằng dấu gạch đầu

Quote không tự ngăn chương trình coi một đối số bắt đầu `-` là tùy chọn. Dùng `-e` để chỉ định mẫu:

```bash
printf '%s\n' '--dry-run' 'normal' |
  grep -F -e '--dry-run'
```

Nếu có tệp dữ liệu theo sau, đặt `--` trước danh sách đường dẫn. Trong các ví dụ bài, đường dẫn tuyệt đối của lab đã giúp tránh nhiều trường hợp mơ hồ, nhưng vẫn cần hiểu vai trò của từng lớp cú pháp.

### Mẫu rỗng

Chuỗi tìm rỗng có thể chọn mọi dòng, kể cả khi dùng `-F`. Nếu mẫu lấy từ dữ liệu người dùng hoặc biến, xác minh biến rỗng có phải ý định hợp lệ trước khi chạy một truy vấn diện rộng.

Một tệp mẫu hoàn toàn rỗng không giống một tệp chứa một dòng rỗng. Trường hợp đầu có 0 mẫu; trường hợp sau có mẫu chuỗi rỗng. Đây là nguyên nhân thực tế của những phép lọc chọn bất ngờ toàn bộ dữ liệu.

### CRLF và khoảng trắng cuối

Một tệp từ môi trường khác có thể dùng CRLF. Trên Linux, ký tự CR có thể còn nằm trước newline khi grep đọc. Khi đó một mẫu neo cuối như `^PORT=80$` có thể không khớp với dòng trông trên màn hình như PORT=80.

Dùng công cụ quan sát byte khi cần:

```bash
od -An -tx1 "$lab_grep_dir/sample.txt"
```

Không nới lỏng regex ngẫu nhiên để che một vấn đề encoding hoặc newline chưa hiểu. Giữ tệp nguồn và chuyển đổi sang bản mới khi có lý do cần chuẩn hóa.

### UTF-8, locale và tiếng Việt

Các lớp ký tự, khoảng `[a-z]`, chữ hoa/thường và khái niệm ký tự có thể chịu ảnh hưởng locale. Kiểm tra:

```bash
locale
locale charmap
```

Khi xử lý giao thức ASCII và cần quy tắc byte ổn định, có thể giới hạn một lệnh bằng `LC_ALL=C`. Khi xử lý tiếng Việt, chọn locale UTF-8 phù hợp và đừng coi `-i` là phép tìm không dấu. Hai chuỗi nhìn giống nhau nhưng có Unicode dựng sẵn/kết hợp khác nhau cũng không tự được chuẩn hóa bởi grep.

Các ví dụ ASCII của bài không yêu cầu đặt locale toàn máy. Không export `LC_ALL=C` vĩnh viễn chỉ để sửa một lần tìm mà chưa hiểu ảnh hưởng tới các tác vụ khác.

### Dữ liệu nhị phân và dữ liệu có cấu trúc

Grep có cách xử lý riêng khi nhận dữ liệu bị coi là nhị phân. `-I` có thể bỏ những tệp đó trong một truy vấn văn bản có chủ đích; nó không bảo đảm đã tìm mọi byte. `-a` ép coi đầu vào như text có thể đẩy byte không phù hợp ra terminal, nên không thêm như cách chữa mọi thông báo binary.

Grep thông thường làm việc theo dòng, không tự đọc JSON, CSV có quote nhiều dòng hoặc cấu hình phức tạp như một parser. Khi câu hỏi dựa trên cấu trúc dữ liệu, dùng công cụ hiểu định dạng hoặc API phù hợp. Regex tốt không thay thế tri thức về dữ liệu đầu vào.

## 17. Kết hợp grep với pipeline và lưu kết quả

Mẫu vô hại:

```bash
printf '%s\n' 'INFO ready' 'ERROR timeout' 'WARN retry' |
  grep -E -- '^(ERROR|WARN) '
```

Grep chỉ đọc stdin từ stdout của lệnh trước. Stderr của lệnh trước không tự đi vào pipe, nên không coi đây là cách bắt mọi thông báo hệ thống.

Lưu dòng ERROR từ tệp lab vào một đường dẫn khác:

```bash
grep --color=never -n -- '^ERROR ' "$lab_grep_dir/sample.txt" \
  > "$lab_grep_dir/error-report.txt"
```

`sample.txt` giữ nguyên, còn báo cáo chứa số dòng và văn bản được chọn. Tên đích khác nguồn là điều kiện quan trọng. **Không ghi `grep ... input > input`**, vì shell có thể cắt rỗng tệp trước khi grep đọc dữ liệu.

Báo cáo có số dòng không còn là tập dòng nguyên gốc để áp một regex neo đầu theo cùng cách. Nếu cần đầu vào thuần cho bước sau, bỏ `-n`, `-H`, màu và ngữ cảnh theo yêu cầu thay vì phân tích lại phần trình bày.

Khi cần thấy và lưu cùng lúc:

```bash
(
    set -o pipefail
    grep --color=never -- '^ERROR ' "$lab_grep_dir/sample.txt" |
      tee "$lab_grep_dir/errors-plain.txt"
)
```

`pipefail` giúp trạng thái khác 0 của grep không bị trạng thái thành công của tee che đi. Tuy nhiên, mã 1 do không có dòng khớp vẫn cần được diễn giải theo yêu cầu, không tự gọi mọi kết quả khác 0 là lỗi hệ thống. Pipeline cũng không bảo đảm rollback các tệp đã ghi một phần khi có lỗi.

Đừng chạy một chuỗi tạo báo cáo rồi luôn in “OK” bằng dấu `;`. Điều kiện thành công phải gắn với việc đọc dữ liệu, tiêu chí có/không khớp và ghi đầu ra đúng phạm vi.

## 18. Quy trình viết một mẫu có thể kiểm chứng

Một cách làm hiệu quả là diễn đạt câu hỏi trước khi thêm ký hiệu regex:

1. Xác định tệp hoặc cây cần đọc và định dạng của nó.
2. Chọn literal `-F` nếu chỉ cần một chuỗi dữ liệu.
3. Nếu cần cấu trúc, chọn `-E` và viết mẫu tối thiểu thể hiện yêu cầu.
4. Chuẩn bị ví dụ phải khớp và ví dụ gần giống nhưng không được khớp.
5. Thử trên dữ liệu nhỏ với `-n`; kiểm tra cả các dòng bị bỏ qua khi cần.
6. Mở rộng phạm vi, giữ chẩn đoán và diễn giải mã kết thúc.

Ví dụ yêu cầu “khóa PORT đang hoạt động, tên viết hoa, số thập phân, cho phép khoảng trắng” cần làm rõ trước:

- Dòng comment có bắt đầu bằng `#` sau khoảng trắng không?
- Có phần comment cuối dòng không?
- Có quote quanh giá trị không?
- Có nhiều lần đặt khóa hoặc include tệp khác không?

Một regex có thể chọn các dòng ứng viên theo quy tắc đã biết. Muốn biết cấu hình hiệu lực cần hiểu ứng dụng, không chỉ tăng độ dài regex cho tới khi một ví dụ chạy được.

Tránh các lượng lặp rất lớn hoặc biểu thức phức tạp không cần thiết trên dữ liệu không kiểm soát. Khi mẫu trở nên khó giải thích, tách bước lọc hoặc chọn công cụ phân tích phù hợp sẽ giúp kết quả dễ kiểm chứng hơn.

## 19. Bài thực hành và hướng đối chiếu

### Đề bài

Dùng `sample.txt` ban đầu; không sửa nội dung để làm đáp án đúng.

1. Tìm literal `a.b`, rồi so với regex `a.b`. Dòng nào được chọn ở mỗi chế độ?
2. Tìm những dòng bắt đầu bằng ERROR hoặc WARN, chỉ chữ hoa. Viết một cách bằng `-E` và một cách bằng nhiều `-e`.
3. Chỉ chọn dòng đúng `PORT=80`, sau đó chọn mọi dòng PORT viết hoa có giá trị gồm đúng bốn chữ số.
4. Đếm số dòng có `status=ok` và số lần khớp không rỗng của chuỗi đó.
5. Loại các dòng comment bắt đầu `#` và các dòng rỗng/chỉ gồm khoảng trắng.
6. Tìm mọi tệp `.conf` trong cây `tree` có chuỗi `PORT=`, chỉ in tên tệp.
7. Truy vấn một chuỗi không tồn tại rồi lưu exit status ngay sau grep. Giải thích mã đó.
8. Một người dùng lệnh `grep -F "$lab_needle" ...`, nhưng `lab_needle` rỗng và mọi dòng đều được chọn. Giải thích vì sao `-F` không ngăn điều đó.

### Hướng đối chiếu

**Câu 1:** `grep -nF 'a.b'` chọn dòng 13; regex không escape dấu chấm chọn dòng 13 và 14. Muốn literal bằng regex có thể dùng `a\.b`, nhưng `-F` thể hiện ý định trực tiếp hơn.

**Câu 2:**

```bash
grep -nE -- '^(ERROR|WARN) ' "$lab_grep_dir/sample.txt"
grep -n -e '^ERROR ' -e '^WARN ' -- "$lab_grep_dir/sample.txt"
```

Cả hai chọn dòng 3, 4 và 6. Dòng error viết thường ở 7 không khớp khi chưa có `-i`.

**Câu 3:**

```bash
grep -nFx -- 'PORT=80' "$lab_grep_dir/sample.txt"
grep -nE -- '^PORT=[0-9]{4}$' "$lab_grep_dir/sample.txt"
```

Lần lượt chọn dòng 11 và 9. Đây là kiểm tra cấu trúc chuỗi, không phải xác nhận mọi giá trị PORT đều hợp lệ cho một ứng dụng.

**Câu 4:** `grep -cF` cho 2 dòng; `grep -oF ... | wc -l` cho 3 phần khớp trong dữ liệu cụ thể này. Không đếm cả dòng ngữ cảnh hoặc tiêu đề vào số lỗi.

**Câu 5:**

```bash
grep -nEv -- '^[[:space:]]*(#|$)' "$lab_grep_dir/sample.txt"
```

Loại dòng 1, 8 và 10 trong mẫu. Mẫu cũng chấp nhận khoảng trắng trước `#`, nhưng không tự hiểu một dấu `#` nằm trong chuỗi quote của định dạng cấu hình khác.

**Câu 6:**

```bash
grep -rlF --include='*.conf' -e 'PORT=' -- "$lab_grep_dir/tree"
```

Tên được chọn là `tree/conf/app.conf`. `--include` xét tên, mẫu PORT xét nội dung.

**Câu 7:** Khi đọc tệp bình thường nhưng không có dòng được chọn, GNU grep trả 1. Lỗi đọc hoặc mẫu không hợp lệ thuộc nhóm khác; không xóa stderr rồi suy rằng mọi mã khác 0 đều là không tìm thấy.

**Câu 8:** Chuỗi rỗng có thể khớp ở mỗi dòng; fixed strings không có nghĩa mẫu phải khác rỗng. Kiểm tra đầu vào và quyết định rõ quy tắc cho trường hợp đó trước khi chạy.

### Tiêu chí hoàn thành

Người học giải thích được chế độ mẫu, điều kiện chọn dòng, cách hiển thị đầu ra và trạng thái kết thúc. Một truy vấn đúng cần cả ví dụ khớp lẫn ví dụ không khớp, phạm vi dữ liệu rõ và nhận biết những gì grep chưa chứng minh về hệ thống.

Khi áp dụng vào chẩn đoán Ubuntu, bắt đầu từ câu hỏi cụ thể và dữ liệu liên quan. Tìm được một dòng là bước thu thập bằng chứng; kết luận về dịch vụ, mạng hay cấu hình cần gắn dòng đó với ngữ cảnh và cách hệ thống thực sự vận hành.