# Các giai đoạn mở rộng trong Bash

## 1. Vì sao một dòng lệnh có thể tạo ra nhiều kết quả khác nhau?

Trong Bash, những ký tự bạn gõ **chưa chắc là những đối số chương trình nhận được**. Shell đọc và phân tích dòng lệnh, thực hiện các phép **mở rộng** (*expansion*), rồi mới gọi lệnh với những đối số đã được tạo ra.

Thử ví dụ sau trong Bash:

~~~bash
name='Lan Anh'
printf 'Doi so: <%s>\n' $name
printf 'Doi so: <%s>\n' "$name"
~~~

Lần đầu Bash thường tạo **hai đối số**: <code>Lan</code> và <code>Anh</code>. Lần sau Bash giữ **một đối số** là <code>Lan Anh</code>. Sự khác biệt xuất hiện vì *word splitting* có thể diễn ra trên kết quả mở rộng biến không được quote.

Chương **Mở rộng biểu thức** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** tập trung vào cơ chế này. Nắm được thứ tự mở rộng giúp bạn dự đoán chính xác cách Bash xử lý biến môi trường, đường dẫn, quoting, wildcard, tham số script, pipeline và mã thoát; từ đó viết lệnh và script tự động hóa an toàn, dễ kiểm tra.

Sau bài học, bạn có thể:

- Kể đúng các giai đoạn mở rộng chính của Bash và giải thích thứ tự thực hiện.
- Phân biệt **phân tích cú pháp lệnh** với **mở rộng giá trị**.
- Hiểu brace, tilde, parameter, command, arithmetic và process substitution.
- Giải thích khi nào Bash thực hiện **word splitting**, **filename expansion** và **quote removal**.
- Dự đoán số lượng, nội dung đối số sau khi mở rộng biến có dấu cách, mẫu file và mảng.
- Phân tích các ngữ cảnh đặc biệt: assignment, <code>[[ ... ]]</code>, redirection và script nhận tham số.
- Tránh lỗi truyền đường dẫn, lỗi phụ thuộc shell và việc phân tích lại dữ liệu thành mã lệnh.

## 2. Trước khi mở rộng: Bash đọc và phân tích cú pháp

Bash không đơn giản thay thế văn bản từ trái sang phải rồi thực thi toàn bộ kết quả. Ở mức khái quát, nó:

1. Đọc đầu vào từ terminal, file script hoặc tham số <code>-c</code>.
2. Nhận diện **từ**, **toán tử**, dấu quote, phép gán, redirection và cấu trúc cú pháp như pipeline hoặc <code>if</code>.
3. Thực hiện những phép mở rộng được phép trong từng vị trí cú pháp.
4. Xử lý chuyển hướng luồng và thực thi lệnh, hàm hoặc builtin phù hợp.
5. Thu nhận trạng thái hoàn thành và cập nhật những giá trị như <code>$?</code>.

Ví dụ:

~~~bash
printf '%s\n' first; printf '%s\n' second
~~~

Bash nhận dấu <code>;</code> là **toán tử phân cách lệnh** ngay trong giai đoạn phân tích. Ngược lại:

~~~bash
text='first; second'
printf '%s\n' "$text"
~~~

Dấu <code>;</code> là ký tự dữ liệu nằm trong giá trị biến. Khi giá trị biến được mở rộng, Bash **không tự phân tích lại** nội dung đó thành toán tử mới.

**Phân biệt quan trọng:** các giai đoạn mở rộng diễn ra trên những từ mà shell đã xác định trong ngữ cảnh cú pháp. Không thể hiểu đúng thứ tự mở rộng nếu bỏ qua quoting hoặc vị trí của một từ trong lệnh.

## 3. Sơ đồ thứ tự mở rộng tổng quát

Đối với các **từ lệnh thông thường** trong Bash, thứ tự chủ yếu là:

| Giai đoạn | Loại mở rộng/xử lý | Ví dụ minh họa |
| --- | --- | --- |
| 1 | **Brace expansion** (*mở rộng ngoặc nhọn*) | <code>file{A,B}</code> tạo hai từ; khác <code>${name}</code> là parameter expansion |
| 2 | **Tilde expansion** | <code>~/logs</code> |
| 2 (cùng nhóm) | **Parameter/variable expansion** | <code>$HOME</code>, <code>${name:-guest}</code> |
| 2 (cùng nhóm) | **Arithmetic expansion** | <code>$((2 + 3))</code> |
| 2 (cùng nhóm) | **Command substitution** | <code>$(printf 'ok')</code> |
| 2 (cùng nhóm) | **Process substitution** khi được hệ thống hỗ trợ | <code>&lt;(printf 'ok')</code> |
| 3 | **Word splitting** | Kết quả biến không quote chứa dấu cách bị tách |
| 4 | **Filename/pathname expansion** | <code>*.log</code> thành các tên file khớp |
| 5 | **Quote removal** | Bỏ các dấu nháy chỉ dùng để điều khiển cách shell đọc từ |

Nhóm **tilde, parameter, arithmetic, command và process substitution** được Bash tiến hành từ trái sang phải theo những vị trí phù hợp trong từ. Không nên diễn giải mỗi hàng của nhóm 2 như một lượt quét toàn bộ chuỗi theo thứ tự tuyệt đối riêng biệt.

~~~mermaid
flowchart TD
    A["Đọc lệnh và phân tích cú pháp"] --> B["Brace expansion"]
    B --> C["Tilde / parameter / arithmetic / command / process substitution"]
    C --> D["Word splitting nếu ngữ cảnh cho phép"]
    D --> E["Filename expansion nếu ngữ cảnh cho phép"]
    E --> F["Quote removal"]
    F --> G["Redirection và thực thi lệnh"]
~~~

Đây là **mô hình học tập**: một số bước có thể không xảy ra, và những vị trí như phép gán biến, toán hạng của <code>[[ ... ]]</code> hay redirection có quy tắc khác từ lệnh thông thường. Không phải mọi phép mở rộng đều tạo thêm đối số.

Theo quy tắc phổ biến của Bash, ba giai đoạn có thể làm tăng số từ được tạo ra là **brace expansion**, **word splitting** và **filename expansion**. Khi nằm trong double quote, <code>"$@"</code> và <code>"${array[@]}"</code> là các ngoại lệ quan trọng: chúng có thể tạo **nhiều đối số riêng biệt** mà vẫn giữ ranh giới từng phần tử.

## 4. Giai đoạn 1: Brace expansion

**Brace expansion** tạo nhiều chuỗi từ những lựa chọn hoặc một dãy được viết trực tiếp trong cú pháp Bash. Đây là mở rộng **văn bản**, xảy ra trước những mở rộng còn lại.

~~~bash
printf '<%s>\n' src/{main,test}/config.yml
printf '<%s>\n' file{A,B,C}.txt
printf '<%s>\n' {1..4}
printf '<%s>\n' {a..e..2}
~~~

Những kết quả chính:

~~~text
<src/main/config.yml>
<src/test/config.yml>
<fileA.txt>
<fileB.txt>
<fileC.txt>
<1>
<2>
<3>
<4>
<a>
<c>
<e>
~~~

Đặc điểm cần nhớ:

- Các lựa chọn phân tách bằng dấu phẩy như <code>{dev,prod}</code>, hoặc một dãy như <code>{1..5}</code>.
- Dấu ngoặc nhọn phải xuất hiện như **cú pháp không được quote** và theo dạng Bash nhận diện.
- Phần trước/sau ngoặc được ghép vào từng kết quả.
- Không thể dùng một biến chứa văn bản <code>{a,b}</code> rồi mong Bash tự chạy brace expansion lại trên nội dung biến.
- Brace expansion của Bash **khác** parameter expansion có dấu đô la: <code>${var}</code> là mở rộng biến, không tạo lựa chọn.

Thử:

~~~bash
choices='{one,two}'
printf '<%s>\n' "$choices"
printf '<%s>\n' {one,two}
~~~

Kết quả lần lượt là **một** chuỗi <code>{one,two}</code>, rồi **hai** chuỗi <code>one</code> và <code>two</code>.

Vì brace expansion xảy ra sớm, tên biến chưa được mở rộng ở bước này:

~~~bash
suffix='.txt'
printf '<%s>\n' data{A,B}"$suffix"
~~~

Bash tạo hai nhánh <code>dataA...</code> và <code>dataB...</code>, sau đó mới thay <code>$suffix</code> bằng <code>.txt</code>. Dấu double quote quanh biến bảo vệ giá trị được nối thêm khỏi word splitting/globbing.

> **Lưu ý về dung lượng:** Dãy brace lớn có thể sinh ra rất nhiều từ trước khi lệnh thực thi. Đừng tạo các dãy khổng lồ khi chưa biết tác động lên số đối số và giới hạn hệ điều hành.

## 5. Giai đoạn 2: Tilde expansion

Bash mở rộng dấu <code>~</code> không quote ở những vị trí phù hợp, thường là **đầu một từ**, thành thư mục HOME hoặc thư mục được chỉ định theo quy tắc của Bash.

~~~bash
printf '<%s>\n' ~
printf '<%s>\n' ~/projects
printf '<%s>\n' "~"
~~~

Hai dòng đầu thường chứa đường dẫn HOME của người dùng hiện tại. Dòng cuối in **dấu ngã literal**, vì dấu <code>~</code> được quote.

Nếu giá trị được đọc từ một biến:

~~~bash
path='~/projects'
printf '%s\n' "$path"
~~~

Kết quả vẫn là <code>~/projects</code>. Bash không tự thực hiện lại tilde expansion trên nội dung biến sau parameter expansion.

Trong phép gán biến của Bash, dấu <code>~</code> tại vị trí thích hợp còn có thể được mở rộng:

~~~bash
HOME_COPY=~
printf '%s\n' "$HOME_COPY"
~~~

Để tạo đường dẫn từ biến HOME một cách rõ ràng và dễ kiểm tra:

~~~bash
data_dir="$HOME/data"
printf '%s\n' "$data_dir"
~~~

Không đồng nhất <code>~</code> với <code>$HOME</code> trong mọi tình huống: một bên là cú pháp tilde expansion, bên kia là parameter expansion; vị trí và quoting có thể làm chúng khác nhau.

## 6. Giai đoạn 2: Parameter và variable expansion

Bash thay cú pháp biến/tham số bằng giá trị hiện có, hoặc áp dụng một phép xử lý trên giá trị. Đó là **parameter expansion**, bao gồm biến thông thường, tham số vị trí và tham số đặc biệt.

### 6.1. Dạng cơ bản: $name và ${name}

~~~bash
user='Minh'
printf 'Xin chao %s\n' "$user"
printf 'Tep: %s\n' "${user}_report.txt"
~~~

Dấu ngoặc trong <code>${user}</code> phân định ranh giới tên biến. Nếu viết <code>$user_report</code>, Bash sẽ tìm biến có tên <code>user_report</code>, không mặc nhiên hiểu đó là <code>$user</code> cộng hậu tố <code>_report</code>.

Double quote bảo vệ kết quả mở rộng khỏi word splitting và filename expansion không mong muốn:

~~~bash
file='./du lieu/nhat ky.log'
printf '<%s>\n' "$file"
~~~

### 6.2. Giá trị mặc định và phân biệt unset với chuỗi rỗng

Bash có các toán tử thường dùng:

| Cú pháp | Ý nghĩa |
| --- | --- |
| <code>${name:-guest}</code> | Dùng <code>guest</code> khi biến **unset hoặc rỗng** |
| <code>${name-guest}</code> | Chỉ dùng <code>guest</code> khi biến **unset** |
| <code>${name:=guest}</code> | Gán <code>guest</code> vào biến khi unset hoặc rỗng, rồi dùng giá trị |
| <code>${name:?message}</code> | Báo lỗi khi unset hoặc rỗng, với thông báo chỉ định |
| <code>${name:+present}</code> | Trả <code>present</code> khi biến đã được đặt và khác rỗng |
| <code>${#name}</code> | Lấy độ dài giá trị theo ngữ nghĩa Bash |

Thử trong một subshell để tránh sửa biến phiên chính:

~~~bash
(
  unset region
  printf 'Unset, co dau hai cham: <%s>\n' "${region:-default}"
  printf 'Unset, khong dau hai cham: <%s>\n' "${region-default}"

  region=''
  printf 'Empty, co dau hai cham: <%s>\n' "${region:-default}"
  printf 'Empty, khong dau hai cham: <%s>\n' "${region-default}"
)
~~~

Kết quả lần lượt là <code>default</code>, <code>default</code>, <code>default</code> và **chuỗi rỗng**. Dấu hai chấm thay đổi điều kiện nhận biết giá trị rỗng.

Với <code>set -u</code> (*nounset*), đọc một biến chưa khai báo thường gây lỗi. Khi cần giá trị dự phòng, dùng parameter expansion như <code>"${name:-}"</code> hoặc <code>"${name-default}"</code> theo đúng ngữ nghĩa mong muốn.

### 6.3. Cắt tiền tố, hậu tố và thay thế theo mẫu

Bash còn hỗ trợ xử lý chuỗi bằng parameter expansion:

~~~bash
path='reports/2026/result.csv'
printf 'Bo tien to ngan nhat: %s\n' "${path#*/}"
printf 'Bo tien to dai nhat: %s\n' "${path##*/}"
printf 'Bo hau to ngan nhat: %s\n' "${path%.*}"
printf 'Thay the: %s\n' "${path//result/output}"
~~~

Các kết quả được kỳ vọng:

~~~text
Bo tien to ngan nhat: 2026/result.csv
Bo tien to dai nhat: result.csv
Bo hau to ngan nhat: reports/2026/result
Thay the: reports/2026/output.csv
~~~

Các toán tử <code>#</code>, <code>##</code>, <code>%</code>, <code>%%</code> dùng **mẫu kiểu shell**, không phải biểu thức chính quy. Việc dùng dấu quote bên trong mẫu ở các toán tử này có quy tắc riêng; đừng giả định mọi mẫu đều là một chuỗi literal.

### 6.4. Tham số vị trí và tham số đặc biệt

Khi chạy một script như:

~~~bash
bash ./build.sh src/main.txt out/result.txt
~~~

script nhận <code>$1</code>, <code>$2</code> là hai tham số đầu, <code>$#</code> là số tham số và <code>"$@"</code> là cách thường dùng để giữ nguyên từng đối số khi chuyển tiếp.

~~~bash
printf 'So doi so: %s\n' "$#"
printf 'Doi so: <%s>\n' "$@"
~~~

<code>$?</code> chứa trạng thái của lệnh hoặc pipeline vừa kết thúc. Hãy lưu ngay nếu cần:

~~~bash
grep -q 'ERROR' ./app.log
status=$?
printf 'Trang thai grep: %s\n' "$status"
~~~

Ví dụ giả định file <code>app.log</code> tồn tại. <code>grep</code> thường trả 0 khi tìm thấy, 1 khi không thấy, và lớn hơn 1 khi có lỗi; script cần quyết định cách xử lý từng giá trị.

## 7. Giai đoạn 2: Command substitution

**Command substitution** thực thi một lệnh hoặc nhóm lệnh và thay cú pháp bằng **stdout** của nó:

~~~bash
today=$(date +%Y-%m-%d)
printf 'Ngay: %s\n' "$today"
~~~

Ví dụ giả định môi trường có tiện ích <code>date</code>. Trong Bash, cú pháp khuyến nghị là <code>$( ... )</code>. Dạng backtick cũ cũng tồn tại, nhưng khó đọc và khó lồng khi có nhiều lớp quoting.

### 7.1. Command substitution bỏ newline ở cuối stdout

~~~bash
result=$(printf 'one\ntwo\n\n')
printf '<%s>\n' "$result"
~~~

Bash loại bỏ **các ký tự newline ở cuối** kết quả command substitution. Newline ở **giữa** nội dung vẫn được giữ. Vì vậy kết quả ở đây tương ứng với hai dòng <code>one</code> và <code>two</code>, không giữ các newline cuối cùng.

Nếu **không quote** kết quả command substitution, Bash có thể tiếp tục word splitting và filename expansion:

~~~bash
result=$(printf 'one two\n')
printf '<%s>\n' $result
printf '<%s>\n' "$result"
~~~

Dòng không quote thường in hai đối số; dòng có quote in một đối số <code>one two</code>.

### 7.2. Stdout, stderr và mã thoát là ba vấn đề khác nhau

~~~bash
result=$(printf 'DATA\n')
status=$?
printf 'Data=<%s>, exit=%s\n' "$result" "$status"
~~~

Chỉ **stdout** được dùng làm kết quả thay thế mặc định. Stderr không đi vào biến trừ khi bạn chủ động chuyển hướng luồng. Cần kiểm tra mã thoát nếu câu lệnh bên trong có thể thất bại.

Một điểm dễ bỏ qua:

~~~bash
result=$(false)
status=$?
printf 'Assignment status=%s\n' "$status"

printf '%s\n' "$(false)"
status=$?
printf 'Printf status=%s\n' "$status"
~~~

Khi phép gán chỉ chứa command substitution, trạng thái có thể là trạng thái của substitution đó. Nhưng ở lệnh <code>printf '%s\n' "$(false)"</code>, trạng thái của toàn bộ lệnh thường là trạng thái **printf**, nên vẫn có thể là 0 dù substitution thất bại.

Để automation không bỏ sót lỗi, hãy kiểm tra trạng thái ở đúng cấp độ:

~~~bash
if result=$(some_command); then
  printf 'Nhan duoc: %s\n' "$result"
else
  status=$?
  printf 'some_command that bai: %s\n' "$status" >&2
fi
~~~

<code>some_command</code> trong ví dụ là tên tượng trưng, chỉ chạy khi thay bằng công cụ thực tế.

### 7.3. Kết quả dữ liệu không được phân tích lại thành lệnh

~~~bash
value=$(printf '%s\n' 'hello; $(printf danger)')
printf '<%s>\n' "$value"
~~~

Sau command substitution, phần <code>;</code> và <code>$(printf danger)</code> trong **giá trị được in ra** chỉ là dữ liệu. Chúng không tự trở thành toán tử hoặc command substitution mới.

Nguy cơ xuất hiện khi chủ động dùng <code>eval</code>, tạo một đoạn script từ dữ liệu rồi gọi <code>bash -c</code>, hoặc đưa dữ liệu vào chương trình khác có cú pháp riêng mà không kiểm soát. Truyền argv có ranh giới rõ là lựa chọn dễ kiểm tra hơn.

## 8. Giai đoạn 2: Arithmetic expansion

Bash dùng <code>$(( ... ))</code> để tính biểu thức số học:

~~~bash
count=7
printf 'Ket qua: %s\n' "$((count + 5))"
printf 'Luy thua: %s\n' "$((2 ** 3))"
~~~

Kết quả là <code>12</code> và <code>8</code>. Đây là **arithmetic expansion**, không phải phép gọi một chương trình ngoài như <code>expr</code>.

Lưu ý:

- Bash arithmetic chủ yếu xử lý **số nguyên** theo giới hạn của kiểu số nguyên trên nền tảng, không hỗ trợ số thực như Python.
- Các biểu thức có thể dùng biến, toán tử số học và một số toán tử gán/tăng giảm; vì vậy cần tránh đưa biểu thức số học tùy ý từ nguồn không tin cậy.
- Lỗi cú pháp hoặc phép tính không hợp lệ (ví dụ chia cho 0) có thể gây thông báo lỗi và ảnh hưởng luồng chạy của script.
- Khi truyền kết quả làm dữ liệu, quoting vẫn giúp bạn giữ chủ đích một đối số.

Ví dụ thực tế:

~~~bash
total=17
batch_size=5
batches=$(( (total + batch_size - 1) / batch_size ))
printf 'So batch can chay: %s\n' "$batches"
~~~

Đây là phép làm tròn lên đối với các giá trị nguyên dương khi <code>batch_size</code> khác 0.

**Phân biệt:** <code>$(( ... ))</code> là arithmetic expansion trả về giá trị, còn <code>(( ... ))</code> là một cấu trúc đánh giá số học của Bash với quy tắc trạng thái trả về riêng; dùng chúng đúng mục đích.

## 9. Giai đoạn 2: Process substitution

Khi nền tảng hỗ trợ FIFO hoặc đường dẫn kiểu <code>/dev/fd</code>, Bash có **process substitution**:

~~~bash
diff <(printf 'alpha\nbeta\n') <(printf 'alpha\ngamma\n')
~~~

Ở đây:

- <code>&lt;( ... )</code> cung cấp một tên đường dẫn đặc biệt đại diện cho **dữ liệu đầu ra** của một tiến trình.
- Lệnh <code>diff</code> nhận những đường dẫn đó như tham số đầu vào.
- Bash không cần tạo hai file dữ liệu tạm bằng tay.

Với <code>&gt;( ... )</code>, Bash có thể cung cấp một đích để chương trình khác **ghi dữ liệu vào stdin** của tiến trình được chỉ định. Loại substitution này hữu ích cho việc nối luồng dữ liệu với những công cụ cần tham số là đường dẫn.

Cần lưu ý:

- Process substitution là tính năng Bash có điều kiện hỗ trợ của hệ thống, không phải tính năng có ở mọi shell <code>sh</code>.
- Nó không giống command substitution: <code>$(...)</code> đưa nội dung stdout vào **giá trị từ** (và cắt newline cuối); <code>&lt;(...)</code> thường cung cấp **đường dẫn luồng**.
- Tiến trình của process substitution có thể chạy đồng thời; thất bại của nó không mặc nhiên trở thành mã thoát của lệnh chính. Thiết kế automation cần cơ chế kiểm tra lỗi thích hợp.

## 10. Giai đoạn 3: Word splitting

Sau những mở rộng thích hợp, Bash có thể thực hiện **word splitting** nếu kết quả không được bảo vệ bằng double quote. Bash dùng giá trị của biến <code>IFS</code> (*Internal Field Separator*) để quyết định cách tách.

~~~bash
value='alpha beta'
printf '<%s>\n' $value
printf '<%s>\n' "$value"
~~~

Mặc định, IFS thường chứa dấu cách, Tab và newline. Kết quả không quote được tách thành hai từ, còn phiên bản quote giữ nguyên <code>alpha beta</code>.

### 10.1. IFS là quy tắc tách, không phải parser CSV

~~~bash
(
  IFS=:
  value='red:green:blue'
  printf '<%s>\n' $value
)
~~~

Trong subshell trên, IFS được đổi tạm thành dấu hai chấm. Kết quả có thể được tách theo dấu <code>:</code>. Cần hiểu rằng cách tách với **IFS whitespace** và **IFS non-whitespace** có những quy tắc khác nhau, kể cả trường hợp trường rỗng.

Không dùng word splitting như một parser CSV/JSON đáng tin cậy. Các định dạng này có quy tắc quote, escape và trường rỗng riêng; hãy dùng công cụ parser tương ứng.

### 10.2. Giá trị rỗng và số lượng đối số

~~~bash
(
  empty=''
  set -- "$empty"
  printf 'Quoted: argc=%s\n' "$#"

  set -- $empty
  printf 'Unquoted: argc=%s\n' "$#"
)
~~~

Kết quả thường là:

~~~text
Quoted: argc=1
Unquoted: argc=0
~~~

<code>"$empty"</code> giữ lại **một đối số rỗng**, còn mở rộng không quote có thể loại bỏ đối số đó. Đây là nguyên nhân của nhiều lỗi khi script nhận tham số tùy chọn hoặc đường dẫn có thể rỗng.

### 10.3. Mảng Bash: giữ đúng ranh giới đối số

~~~bash
args=('one two' '' 'three*four')
printf 'So phan tu: %s\n' "${#args[@]}"
printf '<%s>\n' "${args[@]}"
~~~

Mảng có **ba phần tử**. Với <code>"${args[@]}"</code>, mỗi phần tử được đưa thành một đối số riêng, kể cả chuỗi rỗng và dấu sao literal.

Trong wrapper script:

~~~bash
#!/usr/bin/env bash
printf 'Caller truyen %s doi so\n' "$#"
bash ./next-script.sh "$@"
~~~

<code>"$@"</code> giữ nguyên ranh giới của các positional parameters. Đừng dùng <code>$*</code> hoặc <code>$@</code> không quote khi mục đích là chuyển tiếp chính xác các đối số nhận được.

## 11. Giai đoạn 4: Filename/pathname expansion

**Filename expansion** (còn gọi là *globbing*) thay thế những mẫu ký tự như <code>*</code>, <code>?</code>, <code>[...]</code> bằng tên file phù hợp.

~~~bash
printf '<%s>\n' *.log
printf '<%s>\n' '*.log'
~~~

- Trong dòng đầu, Bash tìm các file có tên phù hợp mẫu <code>*.log</code> trong thư mục hiện tại.
- Trong dòng hai, dấu quote bảo vệ mẫu để nó trở thành **một đối số literal**.

Nếu không có file khớp, Bash thường giữ nguyên mẫu chưa khớp theo mặc định. Những tùy chọn như <code>nullglob</code> và <code>failglob</code> thay đổi hành vi đó.

### 11.1. Word splitting có thể xảy ra trước globbing

~~~bash
(
  pattern='*.log'
  printf '<%s>\n' $pattern
  printf '<%s>\n' "$pattern"
)
~~~

Biến <code>pattern</code> được mở rộng trước. Nếu kết quả không quote chứa ký tự glob, Bash có thể thực hiện filename expansion ở bước sau. Bởi vậy câu lệnh đầu có thể in nhiều tên file; câu lệnh hai in đúng <code>*.log</code>.

**Đừng cho rằng biến chứa dấu sao tự động là mẫu khi đã quote.** Điều này là một đặc điểm hữu ích: dữ liệu có ký tự đặc biệt có thể được giữ nguyên bằng quoting.

### 11.2. Tùy chọn glob trong Bash

~~~bash
(
  shopt -s nullglob
  matches=(./*.log)
  printf 'Tim thay %s tep .log\n' "${#matches[@]}"
)
~~~

Nếu không có file khớp, <code>nullglob</code> làm mẫu không được mở rộng biến mất, khiến mảng không có phần tử. Toàn bộ thay đổi <code>shopt</code> được giới hạn trong subshell.

Một số tùy chọn liên quan:

| Tùy chọn | Ảnh hưởng thường gặp |
| --- | --- |
| <code>nullglob</code> | Mẫu không khớp tạo 0 từ |
| <code>failglob</code> | Mẫu không khớp gây lỗi mở rộng |
| <code>dotglob</code> | Cho phép mẫu xét cả tên bắt đầu bằng dấu chấm, theo quy tắc glob |
| <code>nocaseglob</code> | Bỏ qua phân biệt hoa/thường khi glob, nếu được bật |
| <code>set -f</code> | Tắt pathname expansion (*noglob*) cho các lệnh thích hợp |

Một số quy tắc khác của Bash, như xử lý <code>.</code>, <code>..</code> hoặc file ẩn, còn phụ thuộc tùy chọn và phiên bản. Cần kiểm tra trong môi trường đang dùng khi hành vi glob là một phần kết quả nghiệp vụ.

### 11.3. Khi nào quote mẫu, khi nào không?

Khi **Bash** phải mở rộng danh sách file, để mẫu không quote ở vị trí phù hợp:

~~~bash
for file in ./*.log; do
  [[ -e "$file" ]] || continue
  printf 'Xu ly: %s\n' "$file"
done
~~~

Điều kiện <code>[[ -e "$file" ]]</code> giúp bỏ qua mẫu literal khi không có file khớp trong chế độ mặc định. Với yêu cầu xử lý cả symbolic link hỏng, cần điều chỉnh điều kiện tùy nhu cầu.

Khi **chương trình đích** cần nhận mẫu để tự so khớp, quote mẫu:

~~~bash
find . -type f -name '*.log'
~~~

Trong ví dụ này, Bash nên chuyển đúng chuỗi <code>*.log</code> cho <code>find</code>. Nếu bỏ quote, Bash có thể mở rộng mẫu ngay trong thư mục hiện tại và làm thay đổi số đối số hoặc ý nghĩa lệnh.

## 12. Giai đoạn 5: Quote removal

Sau các bước mở rộng thích hợp, Bash loại bỏ **những dấu quote đã được dùng để điều khiển cách phân tích đầu vào**.

~~~bash
printf '<%s>\n' "hello world"
printf '<%s>\n' 'hello world'
printf '<%s>\n' hello\ world
~~~

Cả ba lệnh đều truyền **một đối số** chứa <code>hello world</code> cho <code>printf</code>. Dấu nháy và dấu escape phục vụ shell nên không xuất hiện trong dữ liệu cuối cùng.

Nhưng dấu quote là **dữ liệu** vẫn có thể được giữ:

~~~bash
printf '<%s>\n' '"hello world"'
~~~

Dấu nháy kép trong ví dụ nằm **bên trong single quote**, nên là ký tự literal được truyền cho <code>printf</code>.

Quote removal là giai đoạn cuối của chuỗi mở rộng từ thông thường; nó không mở một vòng phân tích cú pháp mới. Bash không tự lấy chuỗi đã mở rộng rồi phân tích lại như một chương trình shell hoàn chỉnh.

## 13. Theo dấu từ đầu đến cuối: ba ví dụ kết hợp

### 13.1. Brace trước, parameter sau

~~~bash
suffix='.txt'
printf '<%s>\n' report{A,B}"$suffix"
~~~

| Bước | Dạng trung gian |
| --- | --- |
| Parse | Nhận từ <code>report{A,B}"$suffix"</code> |
| Brace expansion | Hai nhánh chứa <code>reportA</code> và <code>reportB</code>, còn phần <code>$suffix</code> cần mở rộng |
| Parameter expansion | Thêm <code>.txt</code> vào cả hai nhánh |
| Word splitting/glob | Không làm tách hậu tố vì <code>"$suffix"</code> được quote |
| Quote removal | Chương trình nhận <code>reportA.txt</code> và <code>reportB.txt</code> |

Kết quả:

~~~text
<reportA.txt>
<reportB.txt>
~~~

### 13.2. Parameter → word splitting → filename expansion

Giả sử thư mục hiện tại có hai file <code>a.log</code> và <code>b.log</code>:

~~~bash
pattern='*.log'
printf '<%s>\n' $pattern
printf '<%s>\n' "$pattern"
~~~

Lần đầu: parameter expansion tạo <code>*.log</code>; sau đó pathname expansion có thể biến nó thành hai tên file. Lần sau: double quote giữ nguyên một đối số literal <code>*.log</code>. Số lượng file trên máy quyết định số đối số ở lần đầu.

### 13.3. Command substitution rồi tách từ

~~~bash
value=$(printf 'hello world\n')
printf '<%s>\n' $value
printf '<%s>\n' "$value"
~~~

Command substitution tạo chuỗi <code>hello world</code>, bỏ newline cuối. Khi không quote, word splitting tách thành <code>hello</code> và <code>world</code>. Khi quote, chương trình nhận một đối số <code>hello world</code>.

**Cách tự quan sát:** dùng định dạng <code>printf '<%s>\n'</code> để thấy mỗi đối số trên một dòng, thay vì dùng <code>echo</code> rồi đoán ranh giới giữa các đối số.

## 14. Những ngữ cảnh có quy tắc riêng

Bảng giai đoạn tổng quát là điểm xuất phát, nhưng **Bash không áp dụng y hệt mọi bước cho mọi vị trí cú pháp**.

### 14.1. Phép gán biến đơn giản

~~~bash
value='one two'
copy=$value
printf '<%s>\n' "$copy"
~~~

Ở phép gán <code>copy=$value</code>, Bash không thực hiện word splitting và filename expansion thông thường lên giá trị như một từ đối số lệnh. Vì vậy <code>copy</code> giữ nguyên <code>one two</code> mà không cần viết <code>copy="$value"</code> để ngăn tách từ trong riêng ngữ cảnh phép gán đơn giản này.

Dù vậy, viết <code>copy="$value"</code> vẫn rõ ý định và ít nhầm khi đem đoạn văn bản sang ngữ cảnh khác. Các lệnh như <code>export</code>, <code>local</code> hoặc một chương trình ngoài có ngữ cảnh cú pháp riêng; không suy diễn máy móc từ mọi chữ có dấu <code>=</code> rằng Bash sẽ xử lý như assignment word.

### 14.2. Điều kiện [[ ... ]]

Bên trong cấu trúc <code>[[ ... ]]</code>, Bash có quy tắc mở rộng riêng, không thực hiện word splitting và pathname expansion như đối số lệnh thông thường:

~~~bash
file='report final.log'
if [[ $file == *.log ]]; then
  printf 'La tep log\n'
fi
~~~

Ở đây, vế phải không quote của <code>==</code> được xử lý như **pattern**. Nếu bạn muốn so sánh literal với chuỗi chứa ký tự <code>*</code>, cần quote phần đó:

~~~bash
actual='report.log'
expected='*.log'

[[ $actual == $expected ]] && printf 'Match pattern\n'
[[ $actual == "$expected" ]] && printf 'Match literal\n'
~~~

Dòng đầu có thể khớp pattern; dòng hai chỉ đúng nếu <code>actual</code> chứa đúng các ký tự <code>*.log</code>. Đây là lý do không có quy tắc “mọi thứ đều quote” áp dụng máy móc cho mọi toán hạng pattern.

### 14.3. Redirection cần một tên file xác định

~~~bash
output='./ket qua/bao cao.txt'
printf 'Done\n' > "$output"
~~~

Đường dẫn trong redirection cũng được mở rộng theo quy tắc riêng và phải xác định một đích thích hợp. Quote tên file giúp biểu thị rõ đường dẫn có khoảng trắng, wildcard hoặc ký tự đặc biệt; nó không tạo thư mục còn thiếu hoặc bảo đảm có quyền ghi.

Không nhầm lẫn ký hiệu <code>></code> là **toán tử redirection** với ký tự <code>></code> xuất hiện bên trong giá trị dữ liệu.

### 14.4. Quote và escaping ảnh hưởng ngay từ đầu

~~~bash
name='A B'
printf '<%s>\n' "$name"
printf '<%s>\n' '$name'
printf '<%s>\n' \$name
~~~

- Double quote cho phép parameter expansion nhưng ngăn tách đối số.
- Single quote giữ <code>$name</code> là chuỗi literal.
- Escape dấu <code>$</code> cũng giữ ký tự đô la literal.

**Quoting được Bash ghi nhận khi đọc câu lệnh**, rồi quote removal mới loại bỏ dấu quote cú pháp sau các bước phù hợp. Vì vậy ảnh hưởng của quoting tồn tại xuyên suốt các giai đoạn; không thể “đợi đến bước cuối mới quyết định quote”.

## 15. Liên hệ với PATH, script và Bash khác PowerShell

### 15.1. PATH không tự bị tách thành các chương trình

~~~bash
printf 'PATH=%s\n' "$PATH"
command -v bash
~~~

PATH là biến môi trường chứa danh sách **thư mục tìm lệnh**, thường phân cách bằng dấu hai chấm trên Unix. Cách Bash tìm file thực thi theo PATH là cơ chế **command lookup**; nó khác word splitting theo IFS và filename expansion theo mẫu glob.

Nếu một script ghép đường dẫn công cụ từ biến:

~~~bash
tool_dir='/opt/my tools/bin'
tool="$tool_dir/report"
"$tool" --version
~~~

Dấu quote giúp đường dẫn chương trình được truyền như một từ. Ví dụ chỉ chạy khi file thực sự tồn tại và có quyền thực thi. Tránh ghép một chuỗi lệnh gồm nhiều phần rồi dùng <code>eval</code> để gọi nó.

### 15.2. Lệnh ghép chuỗi không đồng nghĩa với thực thi mã

~~~bash
input='one; $(printf SHOULD_NOT_RUN)'
printf 'Value: %s\n' "$input"
~~~

Dấu <code>;</code> và chuỗi <code>$(...)</code> trong **giá trị của biến** là dữ liệu; Bash không tự phân tích lại chúng thành lệnh. Nguy cơ tăng khi bạn chủ động biên soạn một dòng lệnh từ dữ liệu rồi dùng <code>eval</code> hoặc <code>bash -c</code> để phân tích lại.

Đối với script có tham số, ưu tiên mảng Bash và <code>"$@"</code> khi truyền đến chương trình tiếp theo. Kết hợp với kiểm tra exit code, stderr và môi trường làm việc để automation có hành vi ổn định.

### 15.3. Không áp dụng máy móc giai đoạn Bash cho PowerShell

PowerShell cũng có biến, biểu thức, ký tự wildcard và cú pháp thay thế, nhưng quá trình xử lý khác Bash:

| Vấn đề | Bash | PowerShell |
| --- | --- | --- |
| Mở rộng biến | <code>$name</code>, <code>${name}</code> | <code>$name</code>, <code>$env:NAME</code> cho biến môi trường |
| Tính biểu thức số học trong chuỗi lệnh | <code>$((2 + 3))</code> | <code>(2 + 3)</code> hoặc <code>$(2 + 3)</code> trong expandable string/ngữ cảnh phù hợp |
| Brace expansion kiểu <code>{a,b}</code> | Có | Không tương đương trực tiếp |
| Word splitting từ biến có dấu cách | Có thể xảy ra nếu mở rộng không quote | Không áp dụng cùng cơ chế Bash cho một biến chuỗi |
| Glob trên đối số lệnh | Shell có thể mở rộng <code>*.log</code> thành tên file | Nhiều cmdlet nhận pattern qua <code>-Path</code>; có thể dùng <code>-LiteralPath</code> để giữ literal |
| Pipeline | Thường truyền luồng byte/văn bản giữa tiến trình | Chủ yếu truyền đối tượng giữa cmdlet |

Một script PowerShell nên được viết theo ngữ nghĩa PowerShell, không sao chép trực tiếp thứ tự mở rộng Bash vào lời gọi cmdlet hoặc ứng dụng ngoài. Khi chạy nhiều nền tảng, hãy kiểm tra ranh giới argv và cách chương trình nhận tham số thực tế.

## 16. Những hiểu nhầm phổ biến

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| Bash mở rộng biến rồi đọc lại chuỗi thành cú pháp lệnh mới | Kết quả expansion thông thường không tự bị parse lại như một script |
| Brace expansion và ${var} là một cơ chế | Brace expansion là mẫu cú pháp như <code>{a,b}</code>; <code>${var}</code> là parameter expansion |
| Dấu <code>~</code> luôn mở rộng thành HOME | Nó phụ thuộc vị trí và quoting; <code>"~"</code> là literal |
| <code>$(command)</code> luôn giữ nguyên mọi newline | Bash loại bỏ các newline cuối stdout |
| Kết quả command substitution thất bại luôn làm toàn bộ lệnh lỗi | Mã thoát của lệnh bao ngoài có thể che lỗi substitution |
| <code>"$@"</code> là một chuỗi | Nó giữ từng tham số thành đối số riêng trong ngữ cảnh Bash phù hợp |
| Mẫu <code>*.log</code> lúc nào cũng khớp file | Tùy có file khớp, quoting và tùy chọn glob |
| Quote removal sẽ làm lệnh bị phân tích lại | Nó chỉ bỏ các ký tự quote cú pháp sau các bước mở rộng |
| Phép gán <code>x=$value</code> luôn bị tách từ giống <code>cmd $value</code> | Assignment word trong ngữ cảnh đơn giản có quy tắc riêng |
| Shell Bash và PowerShell mở rộng biểu thức như nhau | Hai shell có cú pháp, quy tắc và mô hình dữ liệu khác nhau |

## 17. Thực hành từng bước

### Bài 1. Dự đoán thứ tự brace và parameter expansion

~~~bash
suffix='_done'
printf '<%s>\n' task{1,2}"$suffix"
~~~

**Câu hỏi:** chương trình <code>printf</code> nhận bao nhiêu đối số dữ liệu? Chuỗi nào xuất hiện?

**Đáp án:** hai chuỗi <code>task1_done</code> và <code>task2_done</code>. Brace tạo hai nhánh trước, rồi parameter expansion thay giá trị hậu tố trong từng nhánh.

### Bài 2. So sánh tilde literal và tilde expansion

~~~bash
path='~/work'
printf '<%s>\n' ~
printf '<%s>\n' "$path"
printf '<%s>\n' "~"
~~~

**Câu hỏi:** dòng nào dùng tilde expansion, dòng nào giữ nguyên dấu <code>~</code>?

**Đáp án:** dòng đầu chứa <code>~</code> không quote ở vị trí thích hợp nên thường thành HOME; hai dòng sau giữ dấu <code>~</code> literal.

### Bài 3. Quan sát các giai đoạn trên dữ liệu có khoảng trắng

~~~bash
text='alpha beta'
printf '<%s>\n' $text
printf '<%s>\n' "$text"
~~~

**Câu hỏi:** dòng nào truyền hai đối số? Giải thích bằng thứ tự parameter expansion rồi word splitting.

**Đáp án:** dòng không quote thường có hai đối số; dòng có quote vẫn là một chuỗi.

### Bài 4. Command substitution và newline

~~~bash
value=$(printf 'a\nb\n\n')
printf '<%s>\n' "$value"
~~~

**Câu hỏi:** vì sao không còn các newline cuối? Nếu bỏ double quote ở <code>$value</code>, số đối số có thể thay đổi như thế nào?

**Đáp án:** command substitution cắt newline cuối trước khi word splitting; nếu bỏ quote, newline ở giữa có thể đóng vai trò phân tách theo IFS mặc định.

### Bài 5. So sánh hai kiểu mở rộng mảng

~~~bash
args=('one two' '' 'three')
printf 'Mang duoc quote:\n'
printf '<%s>\n' "${args[@]}"

printf 'Mang khong quote:\n'
printf '<%s>\n' ${args[@]}
~~~

**Câu hỏi:** ranh giới phần tử nào bị thay đổi hoặc mất trong trường hợp không quote? Vì sao dùng <code>"${args[@]}"</code> trong wrapper script?

**Đáp án:** dạng quote bảo toàn từng phần tử và chuỗi rỗng; dạng không quote có thể trải qua word splitting và loại bỏ các giá trị rỗng.

### Bài 6. Quan sát tùy chọn filename expansion

Trong một thư mục thử nghiệm, tạo file rồi chạy:

~~~bash
touch first.log second.log
printf 'Mo rong: <%s>\n' ./*.log
printf 'Literal: <%s>\n' './*.log'

(
  shopt -s nullglob
  files=(./*.missing-extension)
  printf 'So ket qua khong khop: %s\n' "${#files[@]}"
)
~~~

**Kỳ vọng:** lệnh đầu liệt kê hai file <code>.log</code>; lệnh hai in một mẫu literal; mảng <code>files</code> có 0 phần tử nếu không có file khớp với mẫu thử. Các file <code>first.log</code> và <code>second.log</code> được tạo trong thư mục thử nghiệm, hãy dọn thủ công khi hoàn tất.

### Bài 7. Viết wrapper truyền argv và trả mã thoát

Một wrapper Bash nhận tham số rồi gọi script khác cần bảo toàn đối số có dấu cách, ký tự wildcard và chuỗi rỗng:

~~~bash
#!/usr/bin/env bash

if bash ./worker.sh "$@"; then
  printf 'Worker thanh cong\n'
else
  status=$?
  printf 'Worker that bai: exit=%s\n' "$status" >&2
  exit "$status"
fi
~~~

**Câu hỏi:** vì sao phải dùng <code>"$@"</code> và đặt lời gọi trong điều kiện <code>if</code>? Nếu dùng <code>set -e</code>, cách xử lý lỗi có thể thay đổi như thế nào?

**Đáp án:** <code>"$@"</code> bảo toàn ranh giới argv; <code>if</code> cho phép xử lý cả trạng thái thành công và thất bại mà không phụ thuộc việc shell có thể thoát sớm do <code>set -e</code> trong các ngữ cảnh khác.

## 18. Checklist khi phân tích một lệnh Bash khó

1. **Bash đã hiểu cú pháp ban đầu thế nào?** Có <code>;</code>, pipe, redirect, quote hay phép gán không?
2. **Có brace expansion không?** Tìm các mẫu <code>{a,b}</code> hoặc dãy được viết trực tiếp.
3. **Có tilde không quote ở vị trí hợp lệ không?** Phân biệt với chuỗi <code>"~"</code> hoặc giá trị biến chứa <code>~</code>.
4. **Biến, command, arithmetic hoặc process substitution cho ra gì?** Ghi rõ giá trị và lỗi có thể phát sinh.
5. **Giá trị nào không được double quote?** Xem word splitting có thể tạo thêm bao nhiêu đối số.
6. **Có ký tự glob không được quote không?** Kiểm tra tên file thực tế và tùy chọn shell như <code>nullglob</code>.
7. **Sau quote removal, chương trình nhận những đối số nào?** Có đối số rỗng hoặc tên file bắt đầu bằng dấu <code>-</code> không?
8. **Có ngữ cảnh đặc biệt không?** Phép gán, <code>[[ ... ]]</code>, redirection hoặc mảng có quy tắc riêng.
9. **Mã thoát đến từ đâu?** Kiểm tra lệnh bao ngoài, command substitution và kết quả pipeline theo từng cấp.
10. **Lệnh đang chạy trong Bash hay shell khác?** Cấu hình PATH, profile và phiên bản shell có thể khác nhau trong CI/scheduler.

---

**Ghi nhớ:** Đối với từ lệnh Bash thông thường, hãy suy nghĩ theo trình tự **brace → tilde/parameter/arithmetic/command/process substitution → word splitting → filename expansion → quote removal**. Việc quote được quyết định khi shell đọc cú pháp và ảnh hưởng đến những giai đoạn tiếp theo. Để tự động hóa an toàn, hãy giữ ranh giới đối số bằng <code>"$var"</code>, <code>"$@"</code> hoặc <code>"${array[@]}"</code> khi cần, kiểm tra mã thoát và không phân tích lại dữ liệu đầu vào thành lệnh shell.
