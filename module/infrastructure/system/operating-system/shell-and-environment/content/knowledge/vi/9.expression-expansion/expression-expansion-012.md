# Giới hạn tác dụng của nháy kép đối với từng loại mở rộng

## 1. Nháy kép bảo vệ điều gì và không bảo vệ điều gì?

Trong Bash, nháy kép (<code>"..."</code>, *double quotes*) giúp giữ phần lớn nội dung của một từ thành đối số có ranh giới rõ ràng. Nó đặc biệt hữu ích khi giá trị biến chứa khoảng trắng, ký tự đại diện như <code>*</code>, đường dẫn có dấu ngoặc hoặc chuỗi rỗng. Nhưng **nháy kép không vô hiệu hóa mọi phép mở rộng**: Bash vẫn mở rộng biến, thực hiện command substitution và tính arithmetic expansion bên trong nháy kép.

Hãy bắt đầu với ví dụ:

~~~bash
name='Lan Anh'
printf 'Khong nhay kep: <%s>\n' $name
printf 'Co nhay kep: <%s>\n' "$name"
printf 'Van mo rong bien: <%s>\n' "$HOME"
~~~

Ở dòng thứ nhất, Bash thường tách <code>Lan Anh</code> thành hai đối số; dòng thứ hai giữ nó thành **một đối số**. Dòng thứ ba chứng minh rằng <code>$HOME</code> vẫn được mở rộng thành giá trị dù nằm trong nháy kép.

Bài học thuộc chương **Mở rộng biểu thức** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Nắm giới hạn của nháy kép là điều cần thiết để viết script, xử lý đường dẫn, PATH, biến môi trường, pipeline, luồng dữ liệu và mã thoát theo cách an toàn, dễ kiểm tra. Khi gọi chương trình bên ngoài hoặc chuyển tham số giữa các shell, hiểu đúng thời điểm mở rộng còn giúp tránh lỗi mất đối số, chạy nhầm công cụ hay xử lý sai tên file.

Sau bài này, bạn có thể:

- Phân biệt các loại expansion **bị chặn** và **vẫn diễn ra** trong nháy kép Bash.
- Giải thích vì sao <code>"$var"</code> thường giữ một đối số nhưng <code>"$@"</code> có thể sinh nhiều đối số.
- Kiểm tra tác dụng của nháy kép đối với brace, tilde, parameter, command, arithmetic, process substitution, word splitting và pathname expansion.
- Xác định tác dụng riêng của escape bên trong nháy kép.
- Phân biệt quoting ở lớp shell với xử lý wildcard, regex và tùy chọn của chương trình đích.
- Áp dụng kiến thức vào script nhận đường dẫn, chuyển tiếp tham số và kiểm soát kết quả automation.

## 2. Nhìn tổng quát theo từng loại mở rộng

Đối với **từ lệnh Bash thông thường**, bảng sau mô tả tác dụng của nháy kép:

| Loại mở rộng | Khi không quote | Khi nằm hoàn toàn trong nháy kép |
| --- | --- | --- |
| **Brace expansion** <code>{a,b}</code> | Có thể tạo nhiều từ như <code>a</code>, <code>b</code> | Bị ngăn nếu cú pháp ngoặc nhọn nằm trong phần được quote |
| **Tilde expansion** <code>~</code> | Có thể chuyển thành thư mục HOME ở vị trí hợp lệ | Bị ngăn khi ký tự <code>~</code> được quote |
| **Parameter expansion** <code>$name</code>, <code>${name}</code> | Thay bằng giá trị; sau đó có thể bị tách/glob | **Vẫn diễn ra**; kết quả thường không bị tách/glob |
| **Command substitution** <code>$(command)</code> | Chạy lệnh, lấy stdout; kết quả có thể bị tách/glob | **Vẫn chạy**; kết quả được giữ trong từ được quote |
| **Arithmetic expansion** <code>$((expr))</code> | Tính biểu thức số nguyên | **Vẫn tính**; kết quả nằm trong từ được quote |
| **Process substitution** <code>&lt;(cmd)</code>, <code>&gt;(cmd)</code> | Có thể tạo đường dẫn luồng khi cú pháp không được quote và hệ thống hỗ trợ | Không được nhận diện là process substitution khi toàn bộ cú pháp được quote |
| **Word splitting** | Có thể tách kết quả expansion không quote theo IFS | Thông thường **bị ngăn** |
| **Pathname expansion** <code>*.log</code> | Có thể thành danh sách file khớp | **Bị ngăn** đối với phần được quote |
| **Quote removal** | Bỏ ký tự quote/escape mang nghĩa cú pháp | Vẫn bỏ dấu nháy cú pháp sau những bước xử lý thích hợp |

Có hai ngoại lệ quan trọng đối với ý tưởng “nháy kép tạo một đối số”: <code>"$@"</code> và <code>"${array[@]}"</code> vẫn có thể tạo **nhiều đối số**, mỗi đối số tương ứng với một tham số vị trí hoặc phần tử mảng. Đây là hành vi được thiết kế để giữ nguyên ranh giới các giá trị.

~~~mermaid
flowchart TD
    A["Bash phân tích từ và nhận dấu nháy kép"] --> B["Brace và tilde nằm trong quote bị chặn"]
    B --> C["Parameter / command / arithmetic expansion vẫn thực hiện"]
    C --> D["Không tách từ và glob kết quả đã được quote"]
    D --> E{"Có dùng $@ hoặc array[@]?"}
    E -->|Có| F["Giữ từng tham số / phần tử thành từ riêng"]
    E -->|Không| G["Thông thường giữ một từ"]
    F --> H["Quote removal và truyền argv"]
    G --> H
~~~

Đây là mô hình để dự đoán **đối số**. Một số vị trí như phép gán biến, điều kiện <code>[[ ... ]]</code>, redirection và mẫu của parameter expansion có quy tắc riêng; cần xét cả ngữ cảnh thay vì chỉ nhìn dấu nháy.

## 3. Nháy kép khác nháy đơn như thế nào?

Trong Bash, dấu nháy đơn (<code>'...'</code>) giữ nguyên các ký tự ở bên trong: <code>$</code>, <code>~</code>, <code>*</code> hay <code>$(...)</code> được xem như văn bản. Nháy kép (<code>"..."</code>) bảo vệ ranh giới từ nhưng **vẫn cho phép một số expansion**.

~~~bash
name='Mai'
printf '<%s>\n' '$name'
printf '<%s>\n' "$name"
printf '<%s>\n' '$(printf OK)'
printf '<%s>\n' "$(printf OK)"
~~~

Kết quả lần lượt là:

~~~text
<$name>
<Mai>
<$(printf OK)>
<OK>
~~~

Dấu nháy không phải là dữ liệu truyền cho <code>printf</code>: chúng được Bash xử lý như cú pháp rồi loại bỏ ở bước *quote removal*.

**Mẹo đọc lệnh:** Khi thấy một từ trong nháy kép, hãy hỏi **“Bash còn được phép mở rộng dạng nào ở bên trong?”**, rồi mới hỏi **“kết quả tạo mấy đối số?”**. Không nên hiểu double quote như một công tắc tắt toàn bộ việc mở rộng.

## 4. Brace expansion: nháy kép ngăn tạo các nhánh lựa chọn

**Brace expansion** của Bash xử lý cú pháp như <code>{red,blue}</code> hoặc <code>{1..3}</code> trước các mở rộng biến thông thường.

~~~bash
printf '<%s>\n' file{A,B}.txt
printf '<%s>\n' "file{A,B}.txt"
~~~

Dòng đầu tạo hai từ:

~~~text
<fileA.txt>
<fileB.txt>
~~~

Dòng thứ hai chỉ tạo một từ literal:

~~~text
<file{A,B}.txt>
~~~

**Giới hạn bảo vệ:** Bash có thể ghép những phần được quote và không quote trong cùng một từ. Nếu **chỉ phần tiền tố** được quote, còn cú pháp brace nằm ngoài quote, brace expansion vẫn xảy ra:

~~~bash
printf '<%s>\n' "file"{A,B}.txt
~~~

Kết quả vẫn gồm <code>fileA.txt</code> và <code>fileB.txt</code>.

Dấu ngoặc nhọn của **parameter expansion** khác brace expansion:

~~~bash
name='An'
printf '<%s>\n' "${name}"
~~~

Đoạn <code>${name}</code> bắt đầu bằng dấu đô la nên là **parameter expansion**, vẫn được thực hiện bên trong nháy kép. Đừng kết luận “có dấu ngoặc nhọn thì bị double quote chặn”: phải nhìn **cú pháp đầy đủ**.

## 5. Tilde expansion: dấu ~ được quote không tự thành HOME

Bash hỗ trợ dấu ngã <code>~</code> ở đầu từ (và trong một số ngữ cảnh phép gán) để biểu diễn thư mục HOME hay thư mục theo tên người dùng.

~~~bash
printf '<%s>\n' ~
printf '<%s>\n' ~/"my docs"
printf '<%s>\n' "~"
printf '<%s>\n' "~/my docs"
~~~

Trong hai dòng đầu, <code>~</code> không được quote ở vị trí hợp lệ nên thường mở rộng thành thư mục HOME. Hai dòng sau giữ dấu <code>~</code> nguyên văn vì nó nằm trong nháy kép.

Khi muốn đường dẫn HOME **vừa mở rộng vừa an toàn với khoảng trắng**, dùng biến HOME:

~~~bash
docs="$HOME/my docs"
printf 'Duong dan: <%s>\n' "$docs"
~~~

Trong ví dụ, double quote **không cản parameter expansion** của <code>$HOME</code>, nên vẫn tạo đường dẫn thật; đồng thời bảo vệ dấu cách trong <code>my docs</code> và giá trị HOME.

Một chi tiết thường bị bỏ qua:

~~~bash
path='~/project'
printf '<%s>\n' "$path"
~~~

Kết quả là <code>~/project</code> literal. Bash **không mở rộng lại dấu ngã** được tạo ra sau parameter expansion. Vì vậy, quote hoặc bỏ quote biến chứa <code>~</code> không phải cách chuyển chuỗi đó thành đường dẫn HOME; tốt hơn hãy tạo đường dẫn từ <code>$HOME</code> ngay từ đầu.

## 6. Parameter expansion: vẫn chạy trong double quote

Đây là loại mở rộng được sử dụng thường xuyên nhất. Dấu nháy kép không ngăn Bash lấy giá trị từ biến, tham số vị trí hoặc các toán tử parameter expansion.

### 6.1. Giá trị biến và ranh giới đối số

~~~bash
file='./du lieu/bao cao.txt'
printf 'Co nhay kep: <%s>\n' "$file"
printf 'Khong nhay kep: <%s>\n' $file
~~~

Câu lệnh được quote đưa đúng **một giá trị đường dẫn** cho chương trình. Lệnh không quote có thể tách đường dẫn thành hai từ; nếu một phần chứa ký tự wildcard, còn có thể xảy ra pathname expansion ở giai đoạn sau.

Trong Bash, parameter expansion vẫn diễn ra trong cả hai câu lệnh. Khác biệt nằm ở **cách xử lý kết quả expansion**, không phải việc có mở rộng biến hay không.

### 6.2. Dùng dấu ngoặc để phân định tên biến

~~~bash
name='Lan'
printf '<%s>\n' "${name}_report.csv"
~~~

Kết quả là <code>Lan_report.csv</code>. Dấu ngoặc của <code>${name}</code> chỉ rõ nơi tên biến kết thúc. Nếu viết <code>$name_report</code>, Bash sẽ cố đọc biến <code>name_report</code> theo quy tắc đặt tên.

### 6.3. Các toán tử có điều kiện vẫn hoạt động

~~~bash
(
  unset region
  printf 'Unset: <%s>\n' "${region:-default}"
  region=''
  printf 'Empty: <%s>\n' "${region:-default}"
  region='north zone'
  printf 'Set: <%s>\n' "${region:-default}"
)
~~~

Kết quả: <code>default</code>, <code>default</code> và <code>north zone</code>. Toán tử <code>:-</code> dùng giá trị dự phòng khi biến unset **hoặc** rỗng; double quote bao quanh expansion không thay đổi điều kiện đó.

Các dạng khác:

| Biểu thức trong double quote | Ý nghĩa |
| --- | --- |
| <code>"${v-default}"</code> | Dự phòng khi biến unset; chuỗi rỗng vẫn là giá trị hợp lệ |
| <code>"${v:-default}"</code> | Dự phòng khi biến unset hoặc rỗng |
| <code>"${v:=default}"</code> | Gán giá trị dự phòng khi unset hoặc rỗng |
| <code>"${v:?message}"</code> | Báo lỗi khi biến unset hoặc rỗng |
| <code>"${#v}"</code> | Lấy độ dài giá trị theo quy tắc Bash |
| <code>"${v%.*}"</code> | Loại hậu tố ngắn nhất khớp mẫu <code>.*</code> |

**Giới hạn quan trọng:** nháy kép quanh toàn bộ <code>${v%.*}</code> giúp bảo vệ **kết quả** khỏi word splitting và globbing, nhưng không biến cú pháp <code>%.*</code> bên trong parameter expansion thành dữ liệu thường. Các toán tử pattern của parameter expansion vẫn có quy tắc riêng.

### 6.4. Chuỗi rỗng và biến chưa khai báo

~~~bash
(
  empty=''
  set -- "$empty"
  printf 'Co quote: argc=%s\n' "$#"

  set -- $empty
  printf 'Bo quote: argc=%s\n' "$#"
)
~~~

Trong ngữ cảnh này, <code>"$empty"</code> tạo **một đối số rỗng**, còn <code>$empty</code> không quote tạo **không đối số**. Điều đó có thể thay đổi hoàn toàn ý nghĩa lệnh hoặc số lượng tham số script nhận được.

Nháy kép không tự ngăn lỗi <code>nounset</code> khi bật <code>set -u</code>:

~~~bash
(
  set -u
  printf 'Gia tri co du phong: <%s>\n' "${optional-}"
)
~~~

Dạng <code>${optional-}</code> xử lý biến có thể chưa khai báo. Viết <code>"$optional"</code> khi biến unset vẫn có thể phát sinh lỗi dưới <code>set -u</code>, dù có nháy kép.

## 7. Command substitution: vẫn thực thi bên trong nháy kép

**Command substitution** <code>$( ... )</code> chạy lệnh rồi sử dụng stdout của lệnh đó để tạo giá trị. Double quote ở ngoài **không ngăn lệnh bên trong chạy**.

~~~bash
printf '<%s>\n' "$(printf 'hello world')"
printf '<%s>\n' '$(printf hello world)'
~~~

Dòng thứ nhất in <code>hello world</code>; dòng thứ hai in chuỗi ký tự <code>$(printf hello world)</code> nguyên văn.

### 7.1. Double quote giữ kết quả thành một đối số

~~~bash
value=$(printf 'one two')
printf 'Khong quote: <%s>\n' $value
printf 'Co quote: <%s>\n' "$value"
printf 'Quote ngay substitution: <%s>\n' "$(printf 'one two')"
~~~

Lần đầu có thể tạo hai đối số <code>one</code> và <code>two</code>; hai lần sau giữ <code>one two</code> thành một đối số.

**Đặt nháy kép quanh substitution** không làm thay đổi nội dung lệnh, mà thay đổi cách Bash sử dụng dữ liệu stdout sau khi substitution hoàn thành.

### 7.2. Newline ở cuối stdout vẫn bị cắt

~~~bash
result="$(printf 'alpha\nbeta\n\n')"
printf 'Ket qua nam trong 1 doi so: <%s>\n' "$result"
~~~

Bash loại bỏ **mọi newline cuối stdout** của command substitution, dù substitution nằm trong double quote. Newline ở giữa nội dung vẫn còn; trong ví dụ này, giá trị gồm <code>alpha</code>, newline, rồi <code>beta</code>.

Nếu cần giữ chính xác mọi byte của dữ liệu đầu ra, command substitution không phải lựa chọn trực tiếp vì nó loại bỏ trailing newline. Hãy dùng file, pipe hoặc cách đọc dữ liệu thích hợp cho yêu cầu thực tế.

### 7.3. Nháy kép bên ngoài không tự bảo vệ phần lệnh bên trong

~~~bash
value='one two'
result="$(printf '<%s>\n' $value)"
printf '%s\n' "$result"
~~~

Trong lệnh <code>printf</code> **bên trong** substitution, <code>$value</code> không được quote, nên có thể bị tách thành hai đối số. Double quote bao quanh **toàn bộ** <code>$( ... )</code> chỉ bảo vệ **kết quả đưa ra shell ngoài**. Nó không sửa các lỗi quoting nằm trong cú pháp lệnh con.

Cách viết chủ động giữ dữ liệu thành một đối số:

~~~bash
value='one two'
result="$(printf '<%s>\n' "$value")"
printf '%s\n' "$result"
~~~

Lúc này cả lớp bên trong và lớp bên ngoài đều có ranh giới đối số rõ ràng.

### 7.4. Nháy kép không biến thất bại thành thành công

~~~bash
if result="$(false)"; then
  printf 'Thanh cong: %s\n' "$result"
else
  status=$?
  printf 'Substitution that bai: %s\n' "$status" >&2
fi
~~~

Lệnh <code>false</code> thất bại; với phép gán đơn chứa command substitution như trên, trạng thái có thể được kiểm tra ở cấp phép gán. Nếu bọc substitution trong một lệnh khác như <code>printf '%s\n' "$(false)"</code>, trạng thái cuối có thể là **trạng thái của printf**, che lỗi bên trong.

Nháy kép giải quyết ranh giới dữ liệu; nó không tự kiểm tra mã thoát, stderr hoặc tính đúng đắn của chương trình.

## 8. Arithmetic expansion: vẫn tính biểu thức

Cú pháp Bash <code>$(( ... ))</code> thực hiện **arithmetic expansion**. Double quote không ngăn phép tính:

~~~bash
count=7
printf '<%s>\n' "$((count + 3))"
printf '<%s>\n' '$((count + 3))'
~~~

Dòng đầu in <code>10</code>, dòng sau in chuỗi <code>$((count + 3))</code> literal.

Một ví dụ dùng trong automation:

~~~bash
total=23
batch_size=5
batches="$(( (total + batch_size - 1) / batch_size ))"
printf 'So batch: %s\n' "$batches"
~~~

Phép tính cho kết quả 5 khi <code>total</code> và <code>batch_size</code> là số nguyên dương, <code>batch_size</code> khác 0.

Cần phân biệt hai câu hỏi:

- **Bash có thực hiện arithmetic expansion không?** Có, dù nằm trong double quote.
- **Kết quả có bị word splitting/pathname expansion sau đó không?** Double quote bảo vệ kết quả theo quy tắc của từ được quote.

Nháy kép cũng không tự biến biểu thức bất hợp lệ thành hợp lệ. Bash arithmetic chủ yếu xử lý số nguyên, có thể báo lỗi ở những biểu thức không hợp lệ hoặc chia cho 0. Đầu vào chưa kiểm tra không nên được coi là mã số học an toàn chỉ vì có quote xung quanh.

## 9. Process substitution: cần cú pháp không được quote

Trên nền tảng Bash hỗ trợ FIFO hoặc <code>/dev/fd</code>, process substitution có dạng <code>&lt;(list)</code> hoặc <code>&gt;(list)</code>. Nó thường tạo một tên đường dẫn đặc biệt để chương trình khác đọc hoặc ghi dữ liệu.

Ví dụ so sánh hai luồng mà không tạo file dữ liệu tạm bằng tay:

~~~bash
diff <(printf 'alpha\n') <(printf 'beta\n')
~~~

Lệnh <code>diff</code> nhận hai đường dẫn luồng tương ứng. Đây là cơ chế khác command substitution: <code>$(...)</code> thay bằng nội dung stdout, còn <code>&lt;(...)</code> cung cấp đường dẫn đại diện cho luồng.

Đối chiếu:

~~~bash
printf '<%s>\n' "<(printf alpha)"
printf '<%s>\n' '>(cat)'
~~~

Khi cả cú pháp process substitution nằm trong dấu quote như trên, Bash giữ văn bản literal; nó **không tạo process substitution**. Ở ví dụ không quote, Bash phải nhận đúng chuỗi <code>&lt;(</code> hoặc <code>&gt;(</code> trong ngữ cảnh có thể parse thành process substitution.

Lưu ý: process substitution không được hỗ trợ ở mọi hệ điều hành hoặc mọi chương trình <code>sh</code>. Nó cũng có thể tạo công việc chạy đồng thời; mã thoát của lệnh chính không mặc nhiên chứng minh tiến trình bên trong process substitution thành công. Double quote không giải quyết những vấn đề này.

## 10. Word splitting: double quote thường ngăn việc tách từ

Trong Bash, kết quả **parameter expansion**, **command substitution** và **arithmetic expansion** không quote có thể được tách thành từ theo <code>IFS</code> (*Internal Field Separator*). Double quote thông thường ngăn giai đoạn này.

~~~bash
(
  text='alpha beta'
  printf 'Khong quote: <%s>\n' $text
  printf 'Co quote: <%s>\n' "$text"
)
~~~

Nếu IFS mặc định, lệnh đầu in hai giá trị; lệnh thứ hai in một giá trị.

### 10.1. Thay IFS không làm mất tác dụng của double quote

~~~bash
(
  IFS=:
  text='red:green:blue'
  printf 'Unquoted: <%s>\n' $text
  printf 'Quoted: <%s>\n' "$text"
)
~~~

Trong subshell trên, phần không quote được tách theo dấu <code>:</code>, còn phần được quote vẫn là một đối số <code>red:green:blue</code>.

IFS không phải parser CSV hoặc JSON; hai định dạng đó có quy tắc quote, escape và trường rỗng riêng. Nếu cần xử lý dữ liệu có cấu trúc, hãy dùng parser tương ứng.

### 10.2. Vì sao nói “thường ngăn” thay vì “luôn tạo một từ”?

Vì <code>"$@"</code> và <code>"${array[@]}"</code> là các trường hợp đặc biệt: trong double quote, chúng vẫn có thể tạo **nhiều từ**, nhưng mỗi từ tương ứng với một giá trị đã có, **không phải vì word splitting theo IFS**.

Sự khác biệt này rất quan trọng khi viết wrapper script, truyền đường dẫn hoặc tham số rỗng sang chương trình khác.

## 11. Pathname expansion: double quote ngăn globbing trên phần được quote

Mẫu như <code>*.log</code>, <code>?</code> và <code>[ab]</code> thường có thể được Bash mở rộng thành tên file tương ứng. Nếu những ký tự đó nằm trong nháy kép, chúng được giữ literal:

~~~bash
printf 'Khong quote: <%s>\n' *.log
printf 'Co quote: <%s>\n' "*.log"
~~~

Dòng đầu có thể liệt kê tên các file <code>.log</code> ở thư mục hiện tại; dòng hai luôn truyền một đối số literal <code>*.log</code>.

Tương tự, nếu biến chứa wildcard:

~~~bash
pattern='*.log'
printf 'Mo rong pattern: <%s>\n' $pattern
printf 'Giu literal pattern: <%s>\n' "$pattern"
~~~

Với dạng không quote, kết quả của parameter expansion có thể trải qua word splitting rồi pathname expansion. Với <code>"$pattern"</code>, Bash giữ nguyên chuỗi <code>*.log</code>.

### 11.1. Nháy kép bảo vệ từng phần, không phải toàn bộ từ nếu còn ký tự ngoài quote

~~~bash
prefix='report'
printf '<%s>\n' "$prefix"*.log
printf '<%s>\n' "$prefix*.log"
~~~

Ở dòng đầu, **dấu sao nằm ngoài quote** nên Bash vẫn có thể glob các tên file bắt đầu bằng <code>report</code> và kết thúc bằng <code>.log</code>. Dòng hai đặt dấu sao trong quote, vì vậy nó được giữ là ký tự literal.

Dòng đầu có thể không khớp file nào; theo thiết lập Bash mặc định, mẫu không khớp thường được giữ nguyên. Các tùy chọn <code>nullglob</code> và <code>failglob</code> có thể làm hành vi khác đi.

### 11.2. Khi nào cần cố ý giữ một mẫu?

Khi một chương trình **tự xử lý wildcard hoặc pattern**, hãy truyền mẫu literal thay vì để Bash mở rộng:

~~~bash
find . -type f -name '*.log'
~~~

Ở đây, chương trình <code>find</code> cần nhận mẫu <code>*.log</code> để tự kiểm tra các file được duyệt. Quote giúp tránh Bash mở rộng mẫu ở thư mục làm việc trước khi <code>find</code> được chạy.

Khi chủ ý để **Bash** chọn các file hiện tại, có thể viết:

~~~bash
for file in ./*.log; do
  [[ -e "$file" ]] || continue
  printf 'File: %s\n' "$file"
done
~~~

Mẫu <code>./*.log</code> để không quote để glob, còn biến <code>"$file"</code> được quote khi truyền từng tên file cho <code>printf</code>. Đây là hai mục đích khác nhau trong cùng một script.

## 12. Ngoại lệ lớn nhất: "$@" và mảng Bash

### 12.1. "$@" giữ từng tham số vị trí

Hãy gọi một Bash con với ba đối số, trong đó có một chuỗi rỗng:

~~~bash
bash -c '
  printf "argc=%s\n" "$#"
  printf "arg=<%s>\n" "$@"
' _ 'Lan Anh' '' 'file*.txt'
~~~

Kết quả:

~~~text
argc=3
arg=<Lan Anh>
arg=<>
arg=<file*.txt>
~~~

Dù <code>"$@"</code> nằm trong nháy kép, nó tạo **ba đối số**, vì Bash bảo toàn từng tham số vị trí. Những giá trị đó không bị tách theo khoảng trắng hoặc glob thành tên file.

Đây là hành vi cần thiết cho script chuyển tiếp tham số:

~~~bash
#!/usr/bin/env bash
bash ./worker.sh "$@"
~~~

Nếu bỏ quote quanh <code>$@</code>, các tham số có khoảng trắng hoặc ký tự wildcard có thể bị biến dạng. Nếu gọi <code>"$@"</code> khi không có tham số nào, nó tạo **không từ nào**, phù hợp với một danh sách đối số rỗng.

### 12.2. "$*" lại ghép thành một từ

Trong Bash, <code>"$*"</code> nối các tham số thành **một từ**, dùng ký tự đầu tiên của <code>IFS</code> làm dấu nối theo quy tắc của Bash.

~~~bash
bash -c '
  printf "argc=%s\n" "$#"
  printf "Gia tri ghep: <%s>\n" "$*"
' _ 'Lan Anh' 'Bao cao'
~~~

Với IFS mặc định, chuỗi ghép thường là <code>Lan Anh Bao cao</code>. Từ đó **không thể khôi phục chắc chắn** ranh giới ban đầu giữa hai tham số nếu chỉ nhìn dữ liệu được ghép.

| Viết trong Bash | Ý nghĩa thường gặp |
| --- | --- |
| <code>"$@"</code> | Mỗi tham số vị trí thành một từ riêng |
| <code>"$*"</code> | Tất cả tham số được nối thành một từ |
| <code>$@</code> không quote | Có thể bị tách từ và glob |
| <code>"${array[@]}"</code> | Mỗi phần tử mảng thành một từ riêng |
| <code>"${array[*]}"</code> | Ghép các phần tử mảng thành một từ theo IFS |

### 12.3. Mảng Bash có phần tử rỗng và dấu sao

~~~bash
args=('mot hai' '' 'ba*bon')
printf 'So phan tu: %s\n' "${#args[@]}"
printf 'Phan tu: <%s>\n' "${args[@]}"
~~~

Mảng có ba phần tử. Dạng được quote <code>"${args[@]}"</code> giữ từng phần tử, gồm chuỗi rỗng và dấu sao literal.

Nếu viết:

~~~bash
printf 'Mo rong khong quote: <%s>\n' ${args[@]}
~~~

Bash có thể thực hiện word splitting và pathname expansion trên các giá trị không quote; có nguy cơ mất phần tử rỗng hoặc thay đổi số lượng từ. Với argv của chương trình ngoài, hãy chọn dạng quote khi cần bảo toàn mảng.

### 12.4. Ghép thêm tiền tố/hậu tố vào "$@"

Một tình huống nâng cao là đặt văn bản trước hoặc sau phép mở rộng:

~~~bash
set -- 'a b' 'c d'
printf '<%s>\n' "prefix$@suffix"
~~~

Trong Bash, với nhiều tham số vị trí, phần tiền tố thường được ghép với từ đầu, phần hậu tố ghép với từ cuối; các tham số còn lại giữ ranh giới riêng. Vì cơ chế này dễ bị hiểu nhầm, khi cần thêm tiền tố/hậu tố **cho từng phần tử**, hãy viết vòng lặp rõ ràng:

~~~bash
for item in "$@"; do
  printf '<%s>\n' "prefix${item}suffix"
done
~~~

Không dùng <code>"$@"</code> như một chuỗi duy nhất để ghép tùy ý nếu hợp đồng của lệnh yêu cầu giữ cấu trúc argv.

## 13. Dấu gạch chéo ngược trong double quote có tác dụng giới hạn

Ngoài việc cho phép một số expansion, Bash còn có quy tắc **escape đặc biệt** trong nháy kép. Dấu gạch chéo ngược <code>\</code> có thể bảo vệ các ký tự như:

- Dấu đô la <code>$</code>.
- Dấu nháy kép <code>"</code>.
- Dấu gạch chéo ngược <code>\</code>.
- Dấu backtick.
- Ký tự xuống dòng thực sự đứng ngay sau dấu gạch chéo ngược (line continuation).

Ví dụ:

~~~bash
printf '<%s>\n' "\$HOME"
printf '<%s>\n' "She said: \"Hello\""
printf '<%s>\n' "\\"
~~~

Kết quả lần lượt là chữ <code>$HOME</code> literal, chuỗi <code>She said: "Hello"</code> và một dấu gạch chéo ngược.

**Giới hạn cần nhớ:** <code>\</code> trong double quote của Bash **không phải ký tự escape tổng quát**. Chẳng hạn:

~~~bash
printf '<%s>\n' "\n"
~~~

Lệnh này chuyển chuỗi hai ký tự *backslash* và <code>n</code> cho định dạng <code>%s</code>; không tự biến thành newline. Nếu muốn Bash tạo newline trong chuỗi, có thể dùng cú pháp ANSI-C quoting <code>$'\n'</code> ở vị trí phù hợp, hoặc dùng escape trong **format string của printf** khi cần.

### 13.1. Không nhầm escape cú pháp với escaping dữ liệu trong định dạng khác

Ví dụ JSON cần quy tắc escape của JSON, regex cần quy tắc regex, còn đường dẫn Windows thường chứa dấu <code>\</code> như dữ liệu. Việc đặt một chuỗi trong nháy kép Bash chỉ giúp shell xử lý đúng argv; nó không tự tạo JSON hợp lệ hoặc regex đúng.

Ví dụ, nếu cần tạo JSON chứa giá trị người dùng, hãy dùng serializer JSON thích hợp thay vì nối thủ công các dấu nháy:

~~~bash
name='Lan "QA"'
jq -n --arg name "$name" '{name: $name}'
~~~

Ở đây, <code>"$name"</code> bảo toàn một đối số cho <code>jq</code>; chính <code>jq</code> chịu trách nhiệm escape dữ liệu theo chuẩn JSON. Ví dụ chỉ chạy khi máy có <code>jq</code>.

### 13.2. Dấu chấm than trong Bash tương tác

Nếu lịch sử lệnh (*history expansion*) đang bật ở một Bash tương tác, dấu <code>!</code> có thể có ý nghĩa đặc biệt **ngay trong double quote**. Trong Bash không tương tác, history expansion thường không bật theo mặc định; chế độ POSIX cũng có quy tắc riêng với dấu này.

Khi cần văn bản chứa <code>!</code> nguyên vẹn trong phiên tương tác, single quote là lựa chọn rõ ràng:

~~~bash
printf '%s\n' 'Hello!'
~~~

Không dựa vào việc double quote luôn bảo vệ dấu chấm than trên mọi cấu hình Bash tương tác.

## 14. Nháy kép ảnh hưởng đến ký tự quote do expansion tạo ra như thế nào?

Quote removal chỉ loại bỏ **dấu quote đã đóng vai trò cú pháp trong đầu vào**. Nếu biến chứa chính dấu nháy, những ký tự đó là **dữ liệu**, không tự được xử lý như cặp quote bảo vệ:

~~~bash
value='"Lan Anh"'
printf 'Du lieu: <%s>\n' "$value"
~~~

Kết quả:

~~~text
Du lieu: <"Lan Anh">
~~~

Dấu nháy kép ở đầu và cuối **giá trị** vẫn xuất hiện trong đầu ra. Việc lấy dấu nháy từ biến không khiến Bash quay lại giai đoạn parsing để xử lý chúng thành cú pháp quote.

Điều này cũng đúng với ký tự có dạng toán tử:

~~~bash
input='abc; $(printf NOT_RUN)'
printf '<%s>\n' "$input"
~~~

Kết quả chỉ là dữ liệu literal; phần <code>$(printf NOT_RUN)</code> bên trong giá trị biến **không chạy**.

Rủi ro xuất hiện nếu chủ động gọi <code>eval</code>, tạo code string rồi chạy bằng <code>bash -c</code>, hoặc chuyển dữ liệu sang một chương trình diễn giải khác mà không truyền qua giao diện tham số phù hợp. Cách an toàn và dễ kiểm tra nhất là truyền giá trị dữ liệu thành argv hoặc stdin có cấu trúc.

## 15. Ngữ cảnh đặc biệt: không thể áp quy tắc máy móc

### 15.1. Phép gán biến không thực hiện word splitting/globbing thông thường

~~~bash
source_name='Lan Anh'
copy=$source_name
printf '<%s>\n' "$copy"
~~~

Trong phép gán biến đơn giản <code>copy=$source_name</code>, Bash có quy tắc riêng, không thực hiện word splitting và filename expansion như trong đối số thông thường. Vì thế giá trị vẫn là <code>Lan Anh</code>, dù không viết <code>copy="$source_name"</code>.

Tuy vậy, viết <code>copy="$source_name"</code> vẫn rõ ràng về ý định và giúp tránh nhầm khi chuyển đoạn văn bản sang ngữ cảnh lệnh khác. Không nên suy ra rằng mọi từ chứa dấu <code>=</code> đều được xử lý như phép gán biến Bash.

### 15.2. Điều kiện [[ ... ]] và pattern ở vế phải

Trong <code>[[ ... ]]</code>, Bash không thực hiện word splitting/pathname expansion thông thường trên toán hạng, nên biến ở vế trái thường không cần quote chỉ để tránh tách từ:

~~~bash
file='report 2026.log'
if [[ $file == *.log ]]; then
  printf 'Co duoi .log\n'
fi
~~~

Nhưng dấu quote **có thể thay đổi ý nghĩa của pattern** ở vế phải:

~~~bash
file='report.log'
pattern='*.log'

[[ $file == $pattern ]] && printf 'Match theo pattern\n'
[[ $file == "$pattern" ]] && printf 'Match chuoi literal\n'
~~~

Ở phép so sánh đầu, vế phải dùng như glob pattern; ở phép so sánh sau, phần được quote được hiểu literal. Hai biểu thức có thể có kết quả khác nhau.

Tương tự, toán tử regex <code>=~</code> có quy tắc riêng: quote một phần pattern có thể khiến phần đó được khớp literal thay vì áp dụng ý nghĩa regex. Đừng đặt double quote máy móc lên pattern khi mục tiêu là **chủ động dùng pattern**.

### 15.3. Redirection và tên file

~~~bash
output='./ket qua/bao cao.txt'
printf 'Done\n' > "$output"
~~~

Dấu <code>></code> nằm ngoài nháy vì nó là toán tử chuyển hướng; <code>"$output"</code> là giá trị đường dẫn. Double quote giúp tránh mơ hồ khi đường dẫn chứa khoảng trắng hoặc ký tự glob; nó không tạo thư mục còn thiếu và không cấp quyền ghi.

Bash redirection có quy tắc mở rộng riêng cho từ đứng sau toán tử; trong một số tình huống, nếu kết quả không xác định được một tên file phù hợp, Bash báo lỗi *ambiguous redirect*. Quote đường dẫn từ biến là cách rõ ràng để tránh nhiều lỗi không cần thiết.

### 15.4. Tên file bắt đầu bằng dấu trừ vẫn cần xử lý riêng

~~~bash
file='-report.txt'
cat -- "$file"
~~~

Nháy kép giữ <code>-report.txt</code> thành một đối số nhưng **không ngăn** chương trình <code>cat</code> tự hiểu chuỗi bắt đầu bằng <code>-</code> như tùy chọn. Dấu <code>--</code> (nếu tiện ích hỗ trợ) đánh dấu kết thúc các tùy chọn; đây là cơ chế của **chương trình đích**, không phải tác dụng của double quote.

## 16. So sánh ngắn với PowerShell

Trong PowerShell, nháy kép cũng có thể nội suy biến và biểu thức con, còn nháy đơn thường giữ chuỗi literal. Tuy nhiên, PowerShell dùng quy tắc mở rộng và truyền đối số **khác Bash**; không áp bảng giai đoạn Bash cho PowerShell.

~~~powershell
$name = 'Lan Anh'
Write-Output 'Xin chao $name'
Write-Output "Xin chao $name"
Write-Output "Hom nay: $(Get-Date -Format yyyy-MM-dd)"
~~~

- Single quote giữ nguyên chữ <code>$name</code>.
- Double quote thay <code>$name</code> bằng giá trị.
- <code>$(...)</code> bên trong expandable string của PowerShell đánh giá biểu thức/command theo quy tắc PowerShell.

Khác biệt chính:

| Vấn đề | Bash | PowerShell |
| --- | --- | --- |
| Double quote có mở rộng biến? | Có | Có |
| Biến có khoảng trắng nhưng bỏ quote | Có thể word splitting theo IFS | Không tự tách chuỗi theo cơ chế Bash |
| Ký tự escape chính trong double quote | Dấu <code>\</code> cho những ký tự đặc biệt nhất định | Dấu backtick |
| Mảng và argv | <code>"$@"</code>, <code>"${array[@]}"</code> | Mảng đối số và cơ chế splatting |
| Wildcard đường dẫn | Bash glob có thể xảy ra trước khi gọi lệnh | Cmdlet có thể xử lý wildcard qua <code>-Path</code>; có <code>-LiteralPath</code> khi hỗ trợ |
| Brace expansion <code>{a,b}</code> | Có trong Bash khi không quote | Không có cùng cú pháp/mô hình |

Ví dụ PowerShell về đường dẫn literal:

~~~powershell
$file = './data[backup].txt'
Get-Content -LiteralPath $file
~~~

Ở đây <code>-LiteralPath</code> quan trọng vì cmdlet có thể xử lý wildcard theo ngữ nghĩa <code>-Path</code>. Việc chuỗi được đặt trong single/double quote **không tự quyết định** cách cmdlet nhận và diễn giải pattern.

## 17. Thực hành theo từng loại mở rộng

### Bài 1. Kiểm tra brace và tilde

Trong Bash, dự đoán và chạy:

~~~bash
printf '<%s>\n' {A,B}
printf '<%s>\n' "{A,B}"
printf '<%s>\n' ~
printf '<%s>\n' "~"
~~~

**Kỳ vọng:** cặp đầu tạo hai chuỗi <code>A</code>/<code>B</code> rồi một chuỗi <code>{A,B}</code>; cặp sau in HOME của người dùng rồi dấu <code>~</code> literal.

### Bài 2. Kiểm tra parameter và chuỗi rỗng

~~~bash
(
  value='a b'
  printf 'Khong quote: <%s>\n' $value
  printf 'Co quote: <%s>\n' "$value"

  value=''
  set -- "$value"
  printf 'Co quote va empty: argc=%s\n' "$#"
  set -- $value
  printf 'Khong quote va empty: argc=%s\n' "$#"
)
~~~

**Kỳ vọng:** giá trị có dấu cách tạo hai từ khi không quote, một từ khi quote; chuỗi rỗng có quote tạo một đối số, không quote có thể tạo 0 đối số.

### Bài 3. Kiểm tra command substitution vẫn chạy

~~~bash
printf '<%s>\n' "$(printf 'one two')"
printf '<%s>\n' '$(printf one two)'
~~~

**Kỳ vọng:** dòng đầu là <code>one two</code>; dòng sau là văn bản <code>$(printf one two)</code>. Giải thích vì sao bên trong substitution vẫn thực thi dù phần kết quả được quote.

### Bài 4. Kiểm tra arithmetic và process substitution

~~~bash
printf '<%s>\n' "$((2 + 3))"
printf '<%s>\n' '$((2 + 3))'
printf '<%s>\n' "<(printf A)"
~~~

**Kỳ vọng:** lần lượt là <code>5</code>, chuỗi <code>$((2 + 3))</code> và chuỗi <code>&lt;(printf A)</code> literal. Nếu hệ thống hỗ trợ, thử lệnh <code>cat &lt;(printf A)</code> ở dạng cú pháp Bash thực tế trong terminal và so sánh với ví dụ quote.

### Bài 5. Kiểm tra glob một phần

Tạo hai file trong **thư mục thực hành riêng**:

~~~bash
touch report-a.log report-b.log
prefix='report'
printf 'Glob: <%s>\n' "$prefix"*.log
printf 'Literal: <%s>\n' "$prefix*.log"
~~~

**Kỳ vọng:** mẫu có dấu sao ngoài quote khớp những file vừa tạo; dấu sao bên trong quote là ký tự literal. Dọn các file thực hành khi hoàn tất.

### Bài 6. Kiểm tra "$@" với chuỗi rỗng

~~~bash
bash -c '
  printf "argc=%s\n" "$#"
  printf "arg=<%s>\n" "$@"
' _ 'a b' '' 'c*d'
~~~

**Kỳ vọng:** ba đối số, giá trị rỗng vẫn tồn tại, dấu sao được giữ literal. Thử so sánh với <code>"$*"</code> để quan sát sự khác biệt giữa **giữ mảng đối số** và **nối thành một chuỗi**.

### Bài 7. Phân biệt mẫu trong [[ ... ]]

~~~bash
name='report.log'
pattern='*.log'

if [[ $name == $pattern ]]; then
  printf 'Pattern match\n'
fi

if [[ $name == "$pattern" ]]; then
  printf 'Literal match\n'
else
  printf 'Khong giong chuoi literal\n'
fi
~~~

**Kỳ vọng:** phép so pattern đúng, phép so literal sai. Đây là ví dụ cho thấy quote có thể **đổi ý nghĩa cú pháp pattern**, chứ không chỉ bảo vệ dấu cách.

### Bài 8. Viết wrapper script an toàn với đối số

Tạo một script Bash nhận danh sách tham số rồi chuyển tiếp nguyên vẹn tới script con:

~~~bash
#!/usr/bin/env bash
set -u

if bash ./worker.sh "$@"; then
  printf 'Worker thanh cong\n'
else
  status=$?
  printf 'Worker that bai: exit=%s\n' "$status" >&2
  exit "$status"
fi
~~~

**Yêu cầu kiểm tra:** truyền tên file có khoảng trắng, dấu sao literal và đối số rỗng. Bên trong <code>worker.sh</code>, in <code>"$#"</code> và từng phần tử <code>"$@"</code> để kiểm tra ranh giới argv. Kiểm tra mã thoát của caller khi worker thành công hoặc thất bại.

## 18. Checklist khi dùng double quote trong Bash

1. **Đang truyền dữ liệu hay cố ý viết mẫu?** Với dữ liệu, quote giá trị; với mẫu cần Bash/glob xử lý, để phần pattern đúng vị trí không quote.
2. **Expansion đang dùng là loại nào?** Brace và tilde được quote thường bị chặn, còn parameter/command/arithmetic vẫn chạy.
3. **Có lệnh con bên trong <code>$(...)</code> không?** Kiểm tra quoting **bên trong** lệnh con, ngoài quote ở lớp gọi.
4. **Có cần giữ newline cuối stdout không?** Command substitution luôn cắt trailing newline, kể cả có double quote.
5. **Có biến rỗng hoặc không tồn tại?** Dùng <code>"${name-}"</code> hay phép kiểm tra thích hợp khi bật <code>set -u</code>.
6. **Đang truyền danh sách hay một chuỗi?** Dùng <code>"$@"</code> và <code>"${array[@]}"</code> cho nhiều đối số, <code>"$*"</code> khi thực sự muốn nối thành một từ.
7. **Dấu sao ở trong hay ngoài quote?** Chỉ phần không được bảo vệ mới có thể tham gia pathname expansion.
8. **Đang so pattern trong <code>[[ ... ]]</code> không?** Quote vế phải có thể biến pattern thành literal.
9. **Đường dẫn có ký tự đặc biệt hoặc bắt đầu bằng dấu trừ?** Quote giá trị và dùng <code>--</code> khi chương trình hỗ trợ.
10. **Có đang ghép chuỗi rồi diễn giải lại thành shell code?** Tránh <code>eval</code> và các lớp parse lại không cần thiết; chuyển argv hoặc stdin rõ ràng.
11. **Đã kiểm tra môi trường thực thi?** Bash tương tác, script, CI và PowerShell có cú pháp/môi trường khác nhau.
12. **Đã kiểm tra mã thoát, stderr và kết quả?** Quoting đúng không bảo đảm chương trình thực thi thành công.

---

**Ghi nhớ:** Double quote trong Bash **không có nghĩa là “không mở rộng”**. Nó chủ yếu bảo vệ ranh giới từ bằng cách ngăn word splitting và pathname expansion trên phần được quote, đồng thời chặn brace và tilde expansion tại những ký tự được quote. Parameter, command và arithmetic expansion vẫn hoạt động; <code>"$@"</code> và <code>"${array[@]}"</code> vẫn giữ từng giá trị thành đối số riêng. Muốn viết automation đáng tin cậy, hãy biết mình đang cần **giá trị literal**, **giá trị được mở rộng** hay **mẫu được giải thích như cú pháp**, rồi chọn quoting theo từng ngữ cảnh.
