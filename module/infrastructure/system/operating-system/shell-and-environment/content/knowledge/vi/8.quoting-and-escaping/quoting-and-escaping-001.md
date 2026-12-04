# Quoting và escaping giải quyết những vấn đề nào?

## 1. Khi dữ liệu bị shell hiểu thành cú pháp

Hãy xem hai cách gọi dưới đây trong Bash:

~~~bash
file='bao cao thang 12.txt'
printf '<%s>\n' $file
printf '<%s>\n' "$file"
~~~

Lệnh đầu có thể in thành bốn dòng: <code>&lt;bao&gt;</code>, <code>&lt;cao&gt;</code>, <code>&lt;thang&gt;</code> và <code>&lt;12.txt&gt;</code>. Lệnh thứ hai in **một** giá trị: <code>&lt;bao cao thang 12.txt&gt;</code>. Khi một đường dẫn bị tách thành nhiều đối số, chương trình có thể không tìm thấy file, ghi nhầm file hoặc xử lý sai dữ liệu.

**Quoting** (đặt trong dấu trích dẫn) và **escaping** (thoát ký tự) giải quyết vấn đề này: giúp phân biệt ký tự đang đóng vai trò **cú pháp shell** với ký tự phải được truyền đi như **dữ liệu**. Chúng cho phép bạn kiểm soát dấu cách, dấu nháy, dấu sao, dấu đô la, dấu chấm phẩy, dấu gạch chéo ngược và những ký tự đặc biệt khác.

Trong chương **Trích dẫn và ký tự** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, kỹ năng này kết nối trực tiếp với đường dẫn, biến môi trường, PATH, luồng vào/ra, pipeline, mã thoát và viết script Bash/PowerShell. Hiểu đúng quoting giúp tự động hóa công việc có đầu vào đáng tin cậy và dễ kiểm tra, nhất là khi tên file hoặc dữ liệu do người khác cung cấp.

Sau bài này, bạn có thể:

- Giải thích vì sao shell cần quoting/escaping và xác định những lỗi mà chúng ngăn ngừa.
- Phân biệt dấu nháy đơn, dấu nháy kép và escape trong **Bash** và **PowerShell**.
- Truyền đúng đối số có khoảng trắng, ký tự wildcard, giá trị rỗng và tên file bắt đầu bằng dấu <code>-</code>.
- Giải thích khi nào biến được nội suy, khi nào ký tự được giữ nguyên.
- Chọn cách xử lý file, chuỗi JSON, regex và tham số lệnh phù hợp với từng shell.
- Nhận diện rủi ro của <code>eval</code>, <code>Invoke-Expression</code> và việc tạo lệnh bằng cách ghép chuỗi.

## 2. Ba nhóm vấn đề chính

### 2.1. Giữ ranh giới giữa các đối số

Shell phải tạo các đối số để truyền cho chương trình. Một đường dẫn có khoảng trắng phải là một đối số, không phải nhiều đối số.

~~~bash
filename='data/bao cao.csv'
printf 'File: <%s>\n' "$filename"
~~~

Trong Bash, việc **không** quote một phép mở rộng biến có thể kích hoạt *word splitting* (tách từ) và *pathname expansion* (mở rộng tên file theo mẫu). Các ví dụ đơn giản như tên file có dấu cách cho thấy khác biệt rõ nhất.

### 2.2. Tránh ký tự dữ liệu bị hiểu là toán tử

Các ký tự sau có thể mang ý nghĩa riêng trong shell, tùy vị trí và cú pháp:

| Ký tự / mẫu | Có thể mang ý nghĩa trong Bash | Mong muốn khi là dữ liệu |
| --- | --- | --- |
| Dấu cách hoặc Tab | Phân tách từ/đối số | Nằm nguyên trong một đối số |
| <code>*</code>, <code>?</code>, <code>[...]</code> | Mẫu khớp tên file (*glob*) | Chuỗi ký tự cần tìm hoặc truyền nguyên |
| <code>$name</code> | Mở rộng biến | Chữ <code>$name</code> nguyên văn |
| <code>$(...)</code> | Thực thi command substitution khi xuất hiện như cú pháp shell | Nội dung văn bản để hiển thị/lưu |
| <code>;</code>, <code>&amp;</code>, <code>|</code> | Phân tách lệnh, chạy nền hoặc pipeline | Ký tự trong chuỗi dữ liệu |
| <code>&gt;</code>, <code>&lt;</code> | Chuyển hướng luồng | Ký tự trong văn bản |
| <code>\</code> | Thoát ký tự trong một số ngữ cảnh | Dấu gạch chéo ngược thực sự |

**Điểm quan trọng:** Các dấu này không hoạt động như toán tử ở mọi vị trí. Shell phân tích cú pháp theo những quy tắc cụ thể. Quoting chọn cách shell diễn giải ký tự **khi đọc lệnh**, còn đầu vào của chính chương trình nhận đối số vẫn có quy tắc riêng.

### 2.3. Bảo toàn ý nghĩa và an toàn của dữ liệu

Một chương trình có thể nhận sai một giá trị chứa dấu cách, dấu sao hoặc ký tự bắt đầu bằng dấu trừ. Ghép dữ liệu bên ngoài vào một chuỗi rồi đem chuỗi đó phân tích **lại thành lệnh** còn có thể gây *command injection*. Quoting đúng cách là một phần của phòng vệ; truyền tham số theo cấu trúc, kiểm tra đầu vào và tránh diễn giải lại chuỗi là các phần còn lại.

## 3. Quoting, escaping và expansion khác nhau thế nào?

- **Quoting:** dùng dấu nháy để bảo vệ một đoạn văn bản theo quy tắc của shell.
- **Escaping:** dùng một ký tự thoát để thay đổi cách hiểu của một hoặc một số ký tự tiếp theo.
- **Expansion:** shell thay cú pháp đặc biệt bằng giá trị, như giá trị biến, kết quả lệnh, mẫu tên file hoặc phép tính.
- **Quote removal:** sau các bước phân tích/mở rộng thích hợp, shell bỏ dấu nháy đóng vai trò cú pháp; chương trình thường nhận dữ liệu bên trong, **không nhận** chính dấu nháy cú pháp đó.

Ví dụ Bash:

~~~bash
name='An'
printf '<%s>\n' 'Xin chao $name'
printf '<%s>\n' "Xin chao $name"
~~~

Kết quả:

~~~text
<Xin chao $name>
<Xin chao An>
~~~

Dấu nháy đơn giữ nguyên <code>$name</code>; dấu nháy kép vẫn cho phép mở rộng biến, đồng thời giữ toàn bộ kết quả thành một đối số.

**Không nên đánh đồng quote với việc “đóng băng” tất cả xử lý.** Trong Bash, dấu nháy kép vẫn cho phép các kiểu expansion như <code>$name</code> và <code>$(command)</code>; trong PowerShell, dấu nháy kép cũng nội suy biến và biểu thức con.

## 4. Ba công cụ quoting chính trong Bash

### 4.1. Không quote: shell còn có thể tách từ và glob

~~~bash
value='mot hai'
printf '[%s]\n' $value
~~~

Kết quả:

~~~text
[mot]
[hai]
~~~

Trong ví dụ này, Bash tách kết quả mở rộng biến vì có dấu cách. Nếu giá trị còn chứa ký tự như <code>*</code>, những từ thu được có thể bị mở rộng thành tên các file phù hợp trong thư mục hiện tại.

Quy tắc thực hành: khi truyền **giá trị dữ liệu** chứa trong biến thành đối số lệnh Bash, thường nên viết <code>"$value"</code>. Những trường hợp cố ý tách từ hoặc glob nên được biểu diễn bằng mảng, vòng lặp hay cú pháp mẫu rõ ràng.

### 4.2. Dấu nháy đơn: giữ gần như toàn bộ ký tự nguyên văn

~~~bash
printf '%s\n' '$HOME'
printf '%s\n' 'mot hai * ? ; | >'
printf '%s\n' '$(printf hello)'
~~~

Kết quả là các chuỗi ký tự đúng như được viết giữa dấu nháy đơn. Trong Bash, **không thể đặt trực tiếp một dấu nháy đơn bên trong đoạn đang được nháy đơn** bằng cách thêm <code>\</code> mà không đóng đoạn quote.

Có thể ghép các đoạn liền nhau:

~~~bash
printf '%s\n' 'It'\''s working'
printf '%s\n' "It's working"
~~~

Cả hai đều in <code>It's working</code>. Ở cách đầu, chuỗi gồm đoạn nháy đơn <code>'It'</code>, dấu nháy đơn được escape ở ngoài quote và đoạn nháy đơn <code>'s working'</code>.

### 4.3. Dấu nháy kép: giữ đối số nhưng vẫn mở rộng biến/lệnh

~~~bash
person='Lan Anh'
printf '<%s>\n' "Xin chao $person"
printf '<%s>\n' "Thu muc: $HOME"
printf '<%s>\n' "Ket qua: $(printf done)"
~~~

Trong Bash, bên trong dấu nháy kép vẫn có thể diễn ra:

- Mở rộng biến: <code>$person</code>.
- Command substitution: <code>$(printf done)</code>.
- Arithmetic expansion, ví dụ <code>$((2 + 3))</code>.

Nhưng word splitting và glob **không áp dụng theo cách thông thường lên kết quả các expansion được quote**. Vì vậy <code>"$person"</code> vẫn là một đối số dù tên gồm hai từ.

Dấu gạch chéo ngược trong Bash double quote chỉ có tác dụng thoát một số ký tự đặc biệt như <code>$</code>, dấu nháy kép, dấu gạch chéo ngược và dấu backtick (cùng trường hợp xuống dòng). Nó không phải ký tự thoát tổng quát cho mọi chữ cái.

~~~bash
price='$12'
printf '%s\n' "$price"
printf '%s\n' "\$HOME"
printf '%s\n' "She said: \"Hello\""
~~~

Dòng thứ hai in chữ <code>$HOME</code> thay vì giá trị biến HOME vì dấu đô la đã được escape.

### 4.4. Escape bằng dấu gạch chéo ngược ở ngoài quote

~~~bash
printf '<%s>\n' hello\ world
printf '<%s>\n' file\*.txt
printf '<%s>\n' \$HOME
~~~

Kết quả:

~~~text
<hello world>
<file*.txt>
<$HOME>
~~~

Dấu <code>\</code> ở ngoài quote giúp một ký tự giữ vai trò dữ liệu; nó **không** phải cách thuận tiện nhất để bảo vệ cả một đường dẫn dài. Với tên file nhận từ biến hoặc người dùng, hãy dùng double quote đúng chỗ.

Trong Bash, dấu <code>\</code> ở cuối một dòng lệnh, đứng ngay trước newline, thường nối dòng cú pháp:

~~~bash
printf '%s %s\n' \
  'mot' \
  'hai'
~~~

Kết quả in <code>mot hai</code>. Đây là cách xuống dòng lệnh, khác với dấu <code>\</code> như một ký tự trong đường dẫn Windows.

## 5. Vấn đề thứ nhất: đường dẫn và dữ liệu có khoảng trắng

Đây là lỗi phổ biến khi mới sử dụng shell. Hãy giả sử có file <code>bao cao cuoi nam.txt</code>:

~~~bash
file='./bao cao cuoi nam.txt'
wc -l "$file"
~~~

Ở đây <code>"$file"</code> truyền đúng một đường dẫn. Nếu viết <code>wc -l $file</code>, Bash có thể chuyển thành nhiều đối số như <code>./bao</code>, <code>cao</code>, <code>cuoi</code>, <code>nam.txt</code> rồi báo lỗi hoặc xử lý nhầm.

Với nhiều tham số:

~~~bash
source_file='./du lieu/dau vao.csv'
target_file='./ket qua/ban sao.csv'
cp -- "$source_file" "$target_file"
~~~

Ví dụ dùng <code>cp</code> của hệ Unix có hỗ trợ <code>--</code>; <code>--</code> đánh dấu kết thúc các tùy chọn, còn double quote giữ mỗi đường dẫn là một đối số. Hai cơ chế này giải quyết **hai vấn đề khác nhau**.

Quoting không tự biến đường dẫn tương đối thành tuyệt đối. <code>"./ket qua/ban sao.csv"</code> vẫn được giải quyết từ **thư mục làm việc hiện tại**. Script cần quy định đường dẫn và thư mục làm việc như các phần của môi trường thực thi.

### 5.1. Dữ liệu rỗng vẫn phải là một đối số khi cần thiết

~~~bash
value=''
set -- "$value"
printf 'So doi so khi da quote: %s\n' "$#"

set -- $value
printf 'So doi so khi bo quote: %s\n' "$#"
~~~

Đầu tiên <code>"$value"</code> tạo **một đối số rỗng**; sau đó <code>$value</code> không quote có thể tạo **không đối số**. Đây là khác biệt rất quan trọng khi script dùng tham số tùy chọn hoặc giá trị rỗng có ý nghĩa.

Bash có thể thay đổi <code>$1</code>, <code>$2</code>... trong shell hiện tại khi gọi <code>set --</code>. Hãy dùng ví dụ trong một phiên thử nghiệm hoặc subshell nếu cần giữ nguyên positional parameters của script đang phát triển.

## 6. Vấn đề thứ hai: glob và ký tự đại diện

Bash có thể mở rộng những mẫu như <code>*.log</code> thành danh sách tên file phù hợp.

~~~bash
printf '%s\n' *.log
printf '%s\n' '*.log'
~~~

- Lệnh thứ nhất có thể in tên các file <code>.log</code> trong thư mục hiện tại.
- Lệnh thứ hai luôn truyền một chuỗi <code>*.log</code> nguyên văn.

Lưu ý: nếu không có file nào phù hợp, Bash mặc định thường giữ nguyên mẫu chưa khớp; các tùy chọn shell như <code>nullglob</code> hoặc <code>failglob</code> có thể thay đổi kết quả. Không dựa vào hành vi mặc định đó để kiểm tra có file hay không.

**Khi nào cố ý không quote glob?**

~~~bash
for file in ./*.log; do
  printf 'Ung vien: %s\n' "$file"
done
~~~

Đây là trường hợp cố ý để shell mở rộng <code>./*.log</code>. Nếu muốn vòng lặp bỏ qua khi không có file phù hợp, cần xử lý trường hợp đó; riêng việc không quote không đảm bảo vòng lặp chỉ chạy khi có file.

**Khi nào phải quote wildcard?**

~~~bash
find . -type f -name '*.log'
~~~

Trong ví dụ này, chương trình <code>find</code> cần nhận **mẫu chuỗi** <code>*.log</code> để tự so khớp tên file. Quote giữ shell khỏi mở rộng mẫu trước khi <code>find</code> nhận nó.

Trong Bash, mẫu ở vế phải của điều kiện <code>[[ ... == pattern ]]</code> cũng có ý nghĩa riêng:

~~~bash
filename='report.log'
if [[ $filename == *.log ]]; then
  printf 'La file log\n'
fi
~~~

Đừng tự động quote mọi ký tự trong **cú pháp mẫu mà bạn đang cố ý sử dụng**. Quy tắc “quote biến Bash” vẫn hữu ích, nhưng phải hiểu vị trí dùng biến và toán tử cụ thể.

## 7. Vấn đề thứ ba: giữ nguyên ký tự điều khiển shell

Các ký tự như <code>;</code>, <code>|</code>, <code>&gt;</code> và <code>&amp;</code> có ý nghĩa cú pháp trong Bash nếu viết trực tiếp ở vị trí toán tử.

~~~bash
printf '%s\n' 'a;b|c>d& e'
printf '%s\n' "text with | and >"
~~~

Khi được quote, chúng được truyền như văn bản. So sánh:

~~~bash
printf '%s\n' first; printf '%s\n' second
~~~

Ở dòng trên, dấu <code>;</code> **thực sự ngăn cách hai lệnh**. Còn trong ví dụ sau, nó là một phần dữ liệu:

~~~bash
printf '%s\n' 'first; second'
~~~

**Một điểm an toàn quan trọng:** nếu biến đã chứa văn bản <code>;</code> hoặc <code>$(...) </code>, Bash **không tự phân tích lại** kết quả mở rộng biến như cú pháp lệnh mới trong trường hợp thông thường. Chẳng hạn:

~~~bash
text='$(printf NOT_EXECUTED)'
printf '%s\n' "$text"
~~~

Lệnh này chỉ in chuỗi ký tự. Nguy cơ thực thi xuất hiện khi một chương trình **cố tình phân tích dữ liệu lại thành mã**, chẳng hạn dùng <code>eval</code> hoặc dựng một chuỗi lệnh rồi chuyển cho <code>bash -c</code>. Đồng thời, bỏ quote vẫn có thể khiến dữ liệu bị tách từ hoặc trở thành đối số/tùy chọn ngoài ý muốn.

## 8. Vấn đề thứ tư: truyền biến, mảng và nhiều đối số

### 8.1. Đặt biến trong double quote là mặc định hữu ích cho Bash

~~~bash
query='bao cao 2026'
printf '<%s>\n' "$query"
~~~

Để kiểm tra chắc chắn số lượng đối số một chương trình nhận, ta có thể dùng một script con:

~~~bash
value='hai tu'
bash -c 'printf "So doi so: %s\n" "$#"; printf "<%s>\n" "$@"' _ "$value"
~~~

Trong Bash, đối số đầu tiên sau chuỗi của <code>-c</code> trở thành <code>$0</code> của shell con; ở đây dùng <code>_</code> làm tên hiển thị. Giá trị <code>"$value"</code> trở thành đúng **một** đối số trong <code>$1</code> của shell con. Vì vậy số đối số in ra là 1.

Việc bọc lệnh trong single quote tại vị trí <code>-c</code> giúp <code>$#</code> và <code>$@</code> được mở rộng **bên trong shell con**, không phải ở shell cha.

### 8.2. Dùng mảng thay vì chuỗi ghép lệnh

Một lỗi thiết kế phổ biến là tạo chuỗi chứa cả chương trình và tham số:

~~~bash
args='--name Lan Anh'
# Khong nen dua $args vao mot lenh roi ky vong no tu giu dung ranh gioi doi so.
~~~

Khi cần nhiều đối số, mảng Bash là lựa chọn rõ ràng:

~~~bash
args=(--name 'Lan Anh' --mode test)
printf 'Doi so: <%s>\n' "${args[@]}"
~~~

Mỗi phần tử mảng vẫn là một đối số. Khi gọi chương trình:

~~~bash
args=(--name 'Lan Anh' --mode test)
./my-program "${args[@]}"
~~~

Lệnh <code>./my-program</code> chỉ là ví dụ giả định chương trình đã tồn tại. Với <code>"${args[@]}"</code>, Bash mở rộng **mỗi phần tử mảng thành một đối số riêng**, kể cả phần tử chứa khoảng trắng.

So sánh positional parameters:

| Bash | Khi đặt trong double quote |
| --- | --- |
| <code>"$@"</code> | Giữ từng tham số vị trí thành đối số riêng |
| <code>"$*"</code> | Ghép tất cả tham số thành **một** chuỗi, dùng ký tự đầu của IFS làm dấu nối |
| <code>$@</code> không quote | Có thể bị tách từ và glob; không bảo toàn ranh giới |
| <code>"${args[@]}"</code> | Giữ từng phần tử của mảng Bash |

Khi muốn chuyển tiếp nguyên vẹn tham số nhận từ caller, thường dùng:

~~~bash
run_next() {
  bash ./next-task.sh "$@"
}
~~~

Bash giữ được số lượng, thứ tự, dấu cách và các đối số rỗng. Đây là nguyên tắc quan trọng khi viết wrapper script và pipeline CI.

### 8.3. Lưu đường dẫn công cụ và gọi theo argv

Nếu một script cần gọi công cụ ở đường dẫn chứa khoảng trắng:

~~~bash
tool='/opt/my tools/bin/report'
"$tool" --format csv --output './out/bao cao.csv'
~~~

Dấu quote bảo đảm <code>"$tool"</code> là **tên một chương trình**, còn mỗi tham số bên dưới có ranh giới riêng. Ví dụ chỉ chạy được nếu công cụ thật sự tồn tại.

Không cần và không nên xây dựng một “dòng lệnh hoàn chỉnh” trong biến rồi đưa nó qua <code>eval</code> chỉ để xử lý dấu cách.

## 9. Vấn đề thứ năm: regex, JSON và chuỗi có nhiều ký tự đặc biệt

### 9.1. Regex chứa dấu sao, ngoặc và dấu đô la

Một biểu thức chính quy thường chứa ký tự mà shell cũng hiểu đặc biệt. Ví dụ tìm các dòng bắt đầu bằng <code>ERROR</code>:

~~~bash
grep -E '^ERROR[[:space:]]+[0-9]+$' ./app.log
~~~

Single quote giữ regex nguyên vẹn để **grep** diễn giải theo ngữ pháp regex. Nếu không quote, một số ký tự có thể bị shell coi là cú pháp, glob hoặc phân tách đối số.

Nhưng quoting của shell chỉ bảo vệ dữ liệu **trước khi grep nhận nó**. Nó không làm thay đổi quy tắc regex của grep; muốn khớp một dấu chấm literal trong regex vẫn phải escape theo ngữ pháp regex, ví dụ <code>\.</code>.

### 9.2. JSON: nên ưu tiên công cụ tạo JSON

JSON chứa dấu nháy kép, dấu gạch chéo ngược và ký tự có quy tắc escape **riêng của JSON**. Nếu chỉ cần truyền chuỗi JSON cố định trong Bash:

~~~bash
json='{"user":"Lan Anh","enabled":true}'
printf '%s\n' "$json"
~~~

Nhưng nếu giá trị JSON đến từ biến, không nên ghép chuỗi thủ công mà không escape theo đúng JSON:

~~~bash
name='Lan "QA"'
# Chuoi ghep thu cong de sai khi name chua dau nhay hoac ky tu dieu khien.
~~~

Hãy dùng bộ tạo/serializer JSON thích hợp (ví dụ <code>jq</code> khi có sẵn) để đảm bảo escape đúng chuẩn:

~~~bash
name='Lan "QA"'
jq -n --arg name "$name" '{user: $name, enabled: true}'
~~~

Trong ví dụ này, Bash quote để bảo toàn đối số <code>"$name"</code>; còn **jq** chịu trách nhiệm escape cho JSON. Hai lớp xử lý khác nhau.

### 9.3. Here-document khi có nhiều dòng

Bash có *here-document* để đưa nhiều dòng văn bản vào stdin của lệnh. Nếu muốn nội dung **không mở rộng biến hoặc command substitution**, quote dấu phân cách:

~~~bash
cat <<'END_TEXT'
Gia tri literal: $HOME
Chuoi literal: $(printf hello)
Ky tu * va ? giu nguyen
END_TEXT
~~~

Ngược lại, nếu dấu phân cách không quote, nội dung here-document có thể được Bash mở rộng theo quy tắc của nó:

~~~bash
name='Lan'
cat <<END_TEXT
Xin chao $name
END_TEXT
~~~

Here-document thích hợp với mẫu nhiều dòng. Đừng nhầm nó với cách quote một tham số thông thường: here-document **cung cấp stdin**, còn <code>"$value"</code> **cung cấp một đối số**.

## 10. PowerShell: cùng mục tiêu, cú pháp khác Bash

PowerShell cũng phân biệt cú pháp với dữ liệu, nhưng **không dùng hoàn toàn quy tắc Bash**. Đặc biệt, PowerShell thường không thực hiện việc tách chuỗi giá trị biến thành nhiều đối số chỉ vì giá trị có dấu cách, như cách mở rộng biến không quote trong Bash. PowerShell cũng dùng ký tự escape khác.

### 10.1. Single quote giữ chuỗi nguyên văn

~~~powershell
$name = 'Lan Anh'
Write-Output 'Xin chao $name'
Write-Output 'C:\Program Files\Example'
~~~

Dòng đầu giữ nguyên chữ <code>$name</code>, còn dấu gạch chéo ngược của đường dẫn Windows được giữ nguyên. Để đặt một dấu nháy đơn bên trong chuỗi single quote, **lặp đôi dấu nháy đơn**:

~~~powershell
Write-Output 'It''s working'
~~~

Kết quả là <code>It's working</code>.

### 10.2. Double quote nội suy biến và biểu thức

~~~powershell
$name = 'Lan Anh'
Write-Output "Xin chao $name"
Write-Output "Hom nay: $(Get-Date -Format yyyy-MM-dd)"
~~~

Trong double quote của PowerShell, <code>$name</code> được thay bằng giá trị biến; <code>$(...) </code> cho phép đánh giá biểu thức hoặc gọi lệnh rồi nhúng kết quả vào chuỗi. Dấu nháy kép giữ phần văn bản thành một giá trị chuỗi, nhưng **không có nghĩa là mọi phép nội suy bị tắt**.

Nếu cần làm rõ ranh giới tên biến với phần chữ liền sau, có thể dùng cú pháp <code>${name}</code>:

~~~powershell
$name = 'Lan'
Write-Output "${name}_report.csv"
~~~

Cú pháp đặt tên biến trong dấu ngoặc nhọn giúp tránh PowerShell hiểu sai khi ngay sau tên biến là ký tự có thể thuộc tên biến hoặc cú pháp đặc biệt.

### 10.3. Escaping của PowerShell dùng dấu backtick

PowerShell sử dụng dấu **backtick** làm ký tự escape trong những ngữ cảnh cần thiết, chẳng hạn bên trong chuỗi double quote:

~~~powershell
Write-Output "She said: `"Hello`""
Write-Output "Literal dollar: `$HOME"
Write-Output "Dong 1`nDong 2"
~~~

Trong đoạn mã sau khi hiển thị, ký tự đứng trước dấu nháy kép, dấu đô la và chữ <code>n</code> là backtick PowerShell; nó khác dấu <code>\</code> của Bash. Cặp **backtick + n** biểu thị xuống dòng theo ngữ nghĩa escape của PowerShell.

Trong PowerShell, dấu <code>\</code> thông thường **không phải** ký tự escape của shell cho dấu nháy kép:

~~~powershell
$path = 'C:\Data Files\input.txt'
Write-Output $path
~~~

Bạn có thể truyền đường dẫn có khoảng trắng qua một biến chuỗi như trên. Đừng sao chép quy tắc <code>\"</code> của Bash rồi kỳ vọng PowerShell xử lý giống hệt.

### 10.4. Here-string trong PowerShell

Với văn bản nhiều dòng, PowerShell cung cấp *here-string*. Dạng single-quoted giữ nội dung literal:

~~~powershell
$json = @'
{"user":"Lan Anh","pattern":"$HOME"}
'@

Write-Output $json
~~~

Dạng double-quoted cho phép nội suy biến và biểu thức:

~~~powershell
$name = 'Lan Anh'
$message = @"
Xin chao $name
Day la dong thu hai.
"@

Write-Output $message
~~~

Dấu bắt đầu here-string phải theo cú pháp PowerShell trên một dòng riêng trước nội dung, và dấu kết thúc cần đặt đúng vị trí theo quy tắc của phiên bản PowerShell. Những here-string này phù hợp để viết mẫu dài, nhưng khi tạo JSON có giá trị động, nên dùng **serializer JSON**:

~~~powershell
$name = 'Lan "QA"'
@{ user = $name; enabled = $true } | ConvertTo-Json -Compress
~~~

Lần này PowerShell tự escape đúng theo JSON, không phụ thuộc vào việc bạn ghép thủ công các dấu nháy.

### 10.5. Quoting chuỗi chưa đảm bảo cmdlet không hiểu wildcard

Trong PowerShell, nhiều cmdlet có tham số <code>-Path</code> cho phép ký tự đại diện. Ví dụ:

~~~powershell
Get-ChildItem -Path '*.log'
~~~

Dù <code>'*.log'</code> được đặt trong single quote, **Get-ChildItem** vẫn có thể diễn giải chuỗi đó như wildcard vì ngữ nghĩa của tham số <code>-Path</code>.

Nếu bạn thực sự muốn nhắm tới một đường dẫn có dấu <code>*</code>, <code>?</code> hoặc ngoặc vuông như các **ký tự tên file**, hãy dùng tham số <code>-LiteralPath</code> khi cmdlet hỗ trợ:

~~~powershell
Get-Content -LiteralPath './data[backup].txt'
~~~

Điều này đặc biệt hữu ích với dấu <code>[...]</code> trong tên file: PowerShell không cần suy luận chúng là mẫu wildcard nếu bạn chọn tham số literal.

## 11. Bash và PowerShell: so sánh những khác biệt thường gặp

| Nhu cầu | Bash | PowerShell |
| --- | --- | --- |
| Giữ chuỗi literal | <code>'$HOME *.txt'</code> | <code>'$HOME *.txt'</code> |
| Nội suy biến trong chuỗi | <code>"$HOME"</code> | <code>"$HOME"</code> với biến PowerShell; biến môi trường là <code>"$env:HOME"</code> |
| Escape dấu đô la trong double quote | <code>"\$HOME"</code> | Dấu backtick trước <code>$</code> trong chuỗi double quote |
| Escape dấu nháy kép trong double quote | <code>"\""</code> | Dấu backtick trước dấu nháy kép |
| Dấu nháy đơn trong single quote | Đóng quote, escape dấu nháy, mở quote lại | Lặp đôi <code>''</code> |
| Đường dẫn chứa khoảng trắng từ biến | <code>"$path"</code> | <code>$path</code> là một giá trị chuỗi; dùng <code>&amp; $exe</code> nếu đó là đường dẫn chương trình |
| Giá trị biến chứa glob | Mở rộng không quote có thể bị pathname expansion | Chuỗi biến không tự tách/glob kiểu Bash; cmdlet có thể diễn giải wildcard qua <code>-Path</code> |
| Nhiều đối số | Mảng và <code>"$@"</code>, <code>"${args[@]}"</code> | Mảng và *array splatting* <code>@args</code> |
| Mẫu tìm file literal | Quote mẫu khi truyền cho lệnh như <code>find</code> | Sử dụng <code>-LiteralPath</code> nếu cmdlet hỗ trợ |

Ở bảng này, <code>$HOME</code> trong Bash là biến môi trường hoặc biến shell thường gặp; trong PowerShell, <code>$HOME</code> là biến tự động về thư mục HOME, còn biến môi trường truy cập qua <code>$env:HOME</code>. Không đồng nhất hai hình thức quản lý biến dù kết quả hiển thị có thể giống nhau.

### 11.1. Gọi chương trình bằng đường dẫn trong PowerShell

Trong PowerShell, có thể dùng **call operator** <code>&amp;</code> để gọi một file thực thi có đường dẫn trong biến:

~~~powershell
$exe = 'C:\Program Files\Example\tool.exe'
& $exe --version
~~~

Nếu muốn truyền các đối số dưới dạng mảng:

~~~powershell
$exe = 'C:\Program Files\Example\tool.exe'
$toolArgs = @('--input', 'C:\Data Files\input.csv', '--mode', 'test')
& $exe @toolArgs
~~~

Các đường dẫn trên là ví dụ, chỉ chạy được nếu file thực sự tồn tại. Dấu <code>&amp;</code> ở PowerShell là toán tử gọi lệnh, **không phải** toán tử chạy nền như trong Bash.

Không ghép tên chương trình và tất cả tham số vào một biến rồi gọi <code>&amp; $fullCommand</code>. Call operator nhận đường dẫn/tên chương trình, không tự phân tích một chuỗi tùy ý thành lệnh cộng nhiều đối số.

### 11.2. Một số công cụ native trên Windows có quy tắc riêng

Khi PowerShell gọi chương trình bên ngoài, các đối số phải đi qua ranh giới tới **native process**. Phiên bản PowerShell, nền tảng và cách chương trình đích xử lý command line có thể tạo ra khác biệt, nhất là với dấu nháy lồng nhau hoặc tham số rỗng.

PowerShell hiện đại có cơ chế truyền tham số cho native commands đã được cải tiến so với Windows PowerShell 5.1. Với CLI quan trọng, hãy kiểm tra bằng chương trình đích thực tế thay vì mặc định rằng quy tắc Bash và PowerShell giống nhau. Tránh giải quyết bằng cách thêm dấu escape theo thử–sai mà không biết lớp nào đang phân tích chuỗi.

## 12. Quoting giải quyết việc gì trong pipeline và script?

### 12.1. Đừng làm mất ranh giới tham số trong wrapper Bash

Một wrapper nhận tham số của người dùng nên chuyển tiếp nguyên vẹn:

~~~bash
#!/usr/bin/env bash

printf 'Wrapper nhan %s doi so\n' "$#"
bash ./worker.sh "$@"
status=$?
exit "$status"
~~~

Khi <code>"$@"</code> được dùng đúng, tên file có khoảng trắng và tham số rỗng không bị thay đổi số lượng. Wrapper cũng trả mã thoát của chương trình con để caller hoặc CI kiểm tra.

Đừng viết <code>bash ./worker.sh $*</code> khi bạn muốn giữ nguyên ranh giới argv của caller.

### 12.2. Redirection và pipeline là cú pháp, đường dẫn là dữ liệu

~~~bash
input='./du lieu/input.txt'
output='./ket qua/output.txt'
grep -F 'ERROR' "$input" > "$output"
~~~

- Dấu <code>&gt;</code> được **cố ý để ngoài quote** để shell thực hiện chuyển hướng.
- <code>"$input"</code> và <code>"$output"</code> được quote vì chúng là tên file.
- <code>'ERROR'</code> là chuỗi cần chương trình grep tìm.
- Dấu quote **không thay thế** kiểm tra lỗi, quyền đọc/ghi, PATH của công cụ, hoặc mã thoát lệnh.

Tương tự, nếu bạn quote chữ <code>'|'</code>, nó là một đối số văn bản, không còn là toán tử tạo pipeline.

### 12.3. Tham số bắt đầu bằng dấu trừ

Giả sử một file có tên <code>-report.txt</code>. Dù bạn quote nó, chương trình vẫn có thể hiểu giá trị bắt đầu bằng <code>-</code> là tùy chọn:

~~~bash
filename='-report.txt'
cat -- "$filename"
~~~

Với các chương trình có hỗ trợ <code>--</code>, dấu này kết thúc danh sách tùy chọn để đối số tiếp theo được xem như dữ liệu. Một cách khác là dùng đường dẫn có tiền tố <code>./</code> khi thích hợp.

**Quoting giải quyết việc tách đối số; <code>--</code> giải quyết việc chương trình phân tích đối số thành tùy chọn.** Đây là hai lớp cần kiểm tra riêng. Không phải mọi công cụ đều hỗ trợ <code>--</code> theo cùng cách.

## 13. Quoting và an toàn khi nhận dữ liệu bên ngoài

### 13.1. Tránh đưa dữ liệu vào eval và Invoke-Expression

Không nên tạo mã lệnh từ giá trị đầu vào rồi yêu cầu shell diễn giải lại:

~~~bash
# Khong nen:
user_input='...'
# eval "some_tool $user_input"
~~~

~~~powershell
# Khong nen:
$userInput = '...'
# Invoke-Expression "some_tool $userInput"
~~~

Những cơ chế này làm dữ liệu có thể được đọc lại như cú pháp lệnh, mở đường cho command injection nếu đầu vào không được kiểm soát chặt. Việc cố gắng thêm dấu quote vào các chỗ ngẫu nhiên thường không đủ để bảo vệ khi tồn tại nhiều tầng phân tích chuỗi.

Cách tiếp cận phù hợp là truyền tham số dưới dạng **giá trị**, không biên soạn mã nguồn shell từ các chuỗi không tin cậy:

~~~bash
pattern='some text'
grep -F -- "$pattern" ./input.txt
~~~

~~~powershell
$pattern = 'some text'
Select-String -LiteralPath './input.txt' -SimpleMatch -Pattern $pattern
~~~

Bash quote để giữ một tham số; <code>grep -F</code> yêu cầu tìm chuỗi cố định thay vì regex; <code>--</code> chấm dứt phần tùy chọn với phiên bản grep hỗ trợ. PowerShell dùng <code>-SimpleMatch</code> và <code>-LiteralPath</code> để nói rõ ý định. Các ví dụ giả định file đầu vào có tồn tại.

### 13.2. Quoting không tự kiểm tra quyền hay dữ liệu hợp lệ

Cho dù truyền đường dẫn đúng, chương trình vẫn có thể ghi nhầm vị trí nếu caller được phép chọn đường dẫn không phù hợp. Tùy mục đích, hãy xác minh thư mục được phép, dạng dữ liệu, phiên bản công cụ và quyền truy cập.

Nếu ứng dụng cần tạo SQL, JSON, regex, HTML hoặc URL, hãy sử dụng API hoặc hàm escape **của đúng định dạng đích**. Quoting ở lớp shell không thay thế prepared statements, JSON serialization hay HTML encoding.

### 13.3. Không có một chuỗi escape dùng được cho mọi lớp

Ví dụ công việc thực tế có thể đi qua các lớp:

~~~text
Nguoi dung
  → Shell cha
  → Shell con: bash -c / pwsh -Command
  → Chuong trinh CLI
  → JSON / regex / SQL / duong dan
~~~

Mỗi lớp có quy tắc cú pháp và escape riêng. Càng ghép nhiều lớp thành một chuỗi lệnh, càng dễ xuất hiện lỗi. Hãy giảm số lần phân tích lại bằng cách:

1. Truyền argv có ranh giới rõ ràng.
2. Chỉ đưa script qua <code>-c</code>/<code>-Command</code> khi có lý do chính đáng.
3. Giữ dữ liệu bên ngoài trong tham số hoặc stdin/file, không nhúng vào mã lệnh.
4. Dùng parser/serializer của định dạng đích.

Ví dụ Bash truyền dữ liệu sang Bash con đúng cách:

~~~bash
value='Lan Anh; $(printf text)'
bash -c 'printf "Nhan duoc: <%s>\n" "$1"' _ "$value"
~~~

Shell cha chỉ truyền <code>"$value"</code> thành đối số; shell con đọc qua <code>"$1"</code>. Các ký tự <code>;</code> và <code>$(...)</code> nằm **trong giá trị dữ liệu**, không được phân tích thành lệnh mới.

## 14. Những lỗi dễ gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Cách sửa |
| --- | --- | --- |
| File có dấu cách bị hiểu thành nhiều file | Bash mở rộng biến không quote | Dùng <code>"$file"</code> |
| Dấu <code>*</code> biến thành danh sách file | Globbing diễn ra trước khi chương trình nhận tham số | Quote mẫu khi muốn chương trình đích tự xử lý |
| Chuỗi <code>$HOME</code> bị thay bằng đường dẫn | Dùng double quote khi muốn literal | Dùng single quote hoặc escape ký tự đô la |
| Biến trong chuỗi không được thay | Dùng single quote khi muốn nội suy | Dùng double quote đúng ngữ cảnh |
| Script mất đối số rỗng | Chuyển tiếp <code>$@</code> không quote | Dùng <code>"$@"</code> |
| Lệnh PowerShell đọc tên file có ngoặc vuông thành mẫu | Cmdlet nhận <code>-Path</code> hỗ trợ wildcard | Chọn <code>-LiteralPath</code> |
| Chương trình hiểu tên file là tùy chọn | Tên bắt đầu bằng <code>-</code> | Dùng <code>--</code> nếu công cụ hỗ trợ hoặc đường dẫn <code>./...</code> |
| Dấu nháy lồng nhau hoạt động khác giữa shell | Quy tắc escape Bash và PowerShell khác nhau | Kiểm tra shell thực thi, truyền argv có cấu trúc |
| Lỗi hoặc hành vi lạ khi ghép input thành lệnh | Dữ liệu bị phân tích lại bằng <code>eval</code>/<code>Invoke-Expression</code> | Gọi trực tiếp chương trình và truyền tham số |

Để chẩn đoán Bash, <code>printf '<%s>\n' "$@"</code> trong script giúp nhìn từng đối số được nhận. Để chẩn đoán PowerShell, có thể in giá trị và kiểu dữ liệu của tham số, kiểm tra số phần tử mảng, hoặc thử với một chương trình test argv trước khi gọi công cụ thật.

## 15. Thực hành có thể tự kiểm tra

### Bài 1. Dự đoán số đối số trong Bash

~~~bash
value='a b'
set -- $value
printf 'Khong quote: %s\n' "$#"

set -- "$value"
printf 'Co quote: %s\n' "$#"
~~~

**Kết quả mong đợi:** 2 rồi 1. Giải thích bằng *word splitting*.

### Bài 2. Giữ nguyên ký tự đặc biệt

Hãy dự đoán kết quả:

~~~bash
printf '<%s>\n' '*'
printf '<%s>\n' "$HOME"
printf '<%s>\n' '$HOME'
printf '<%s>\n' hello\ world
~~~

**Gợi ý:** dòng đầu truyền dấu sao literal; dòng thứ hai mở rộng HOME; dòng thứ ba giữ chữ <code>$HOME</code>; dòng cuối giữ một chuỗi có dấu cách.

### Bài 3. Kiểm tra glob và mẫu dành cho chương trình đích

Trong thư mục thử nghiệm, tạo hai file:

~~~bash
touch a.log b.log
printf 'Shell mo rong: <%s>\n' ./*.log
printf 'Mau literal: <%s>\n' './*.log'
~~~

**Câu hỏi:** tại sao dòng đầu có thể in hai tên file còn dòng sau in đúng một mẫu? Nếu cần tìm file trong các thư mục con bằng <code>find</code>, nên quote <code>'*.log'</code> không?

**Đáp án định hướng:** có. <code>find</code> cần nhận mẫu để tự áp dụng trong quá trình duyệt thư mục.

### Bài 4. Chuyển tiếp nhiều đối số đúng cách

~~~bash
bash -c 'printf "argc=%s\n" "$#"; printf "<%s>\n" "$@"' _ \
  'mot hai' '' 'ba*bon'
~~~

**Kỳ vọng:** số đối số là 3; phần tử thứ hai là chuỗi rỗng; dấu sao trong phần tử thứ ba được giữ nguyên. Thử tự bỏ double quote quanh <code>$@</code> **bên trong** chuỗi lệnh con để quan sát điều gì thay đổi.

### Bài 5. So sánh PowerShell literal và nội suy

~~~powershell
$name = 'Lan Anh'
Write-Output 'Hello $name'
Write-Output "Hello $name"
Write-Output 'It''s working'
Write-Output "Duong dan: C:\Data Files\input.txt"
~~~

**Kỳ vọng:** chuỗi single quote giữ <code>$name</code>; chuỗi double quote in giá trị <code>Lan Anh</code>; lặp hai dấu nháy đơn tạo ra một dấu nháy đơn; gạch chéo ngược trong đường dẫn được giữ.

### Bài 6. Lựa chọn truyền đối số thay vì ghép lệnh

Giả sử đầu vào là:

~~~text
Lan Anh; $(printf hello)
~~~

Viết một lệnh Bash truyền toàn bộ nội dung đó thành **một** đối số cho <code>bash -c</code> mà không dùng <code>eval</code>. Sau đó giải thích vì sao cách truyền qua <code>"$1"</code> trong shell con không chạy chuỗi <code>$(printf hello)</code> như mã lệnh.

**Gợi ý:** tham khảo ví dụ truyền argv ở mục 13.3. Hãy so sánh đầu ra và mã thoát với một chuỗi đơn giản không có ký tự đặc biệt.

## 16. Checklist khi viết lệnh và script

1. **Đang dùng shell nào?** Bash, PowerShell và CMD có quy tắc quote/escape khác nhau.
2. **Đây là dữ liệu hay cú pháp?** Dữ liệu thường phải truyền dưới dạng giá trị/argv; toán tử shell như pipeline hoặc redirect để ngoài quote khi thật sự muốn dùng.
3. **Biến chứa gì?** Khoảng trắng, ký tự glob, giá trị rỗng, dấu nháy hoặc dấu gạch chéo ngược?
4. **Bash có cần giữ ranh giới tham số?** Dùng <code>"$var"</code>, <code>"$@"</code> và <code>"${array[@]}"</code> khi phù hợp.
5. **PowerShell có tham số -Path hay -LiteralPath?** Chọn literal khi dữ liệu là tên file có ký tự wildcard.
6. **Tên file có thể bắt đầu bằng dấu trừ?** Dùng <code>--</code> khi chương trình hỗ trợ, hoặc biểu diễn đường dẫn phù hợp.
7. **Có đang ghép dữ liệu thành mã lệnh?** Tránh <code>eval</code>, <code>Invoke-Expression</code> và các lớp phân tích lại không cần thiết.
8. **Định dạng đích là gì?** JSON/regex/SQL cần bộ xử lý escape riêng, ngoài lớp quoting shell.
9. **Đã thử trường hợp khó chưa?** Tên file có khoảng trắng, dấu nháy, dấu sao, đối số rỗng và đường dẫn tương đối.
10. **Đã kiểm tra đầu ra và mã thoát chưa?** Dù quoting đúng, lệnh vẫn có thể thất bại do file, quyền, PATH hoặc chương trình đích.

---

**Ghi nhớ:** Quoting và escaping giúp shell phân biệt **dữ liệu cần giữ nguyên** với **cú pháp cần diễn giải**. Trong Bash, hãy chú ý word splitting, pathname expansion và cách double quote bảo toàn ranh giới đối số; trong PowerShell, hãy phân biệt single/double quote, ký tự escape backtick và các tham số như <code>-LiteralPath</code>. Với automation, truyền argv rõ ràng và tránh phân tích lại dữ liệu thành lệnh sẽ giúp kết quả chính xác, an toàn và dễ kiểm tra hơn.
