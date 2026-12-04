# Mở rộng dấu ngã và tham số

Trong Bash, một câu lệnh không nhất thiết được thực thi đúng theo từng ký tự bạn gõ. Trước khi chuyển đối số cho chương trình, shell thực hiện nhiều bước **mở rộng biểu thức (expansion)**. Hai cơ chế rất hay gặp là **mở rộng dấu ngã** (*tilde expansion*) và **mở rộng tham số** (*parameter expansion*).

Ví dụ:

~~~bash
printf '%s\n' ~/reports
printf '%s\n' "$HOME/reports"
~~~

Trong một phiên Bash thông thường, cả hai có thể cho cùng đường dẫn đến thư mục `reports` trong home của người dùng. Nhưng chúng **không phải hai cú pháp có thể thay thế trong mọi ngữ cảnh**: dấu `~` chỉ được mở rộng tại những vị trí và điều kiện nhất định; còn `$HOME` là tham chiếu tới biến và chịu quy tắc quoting, giá trị unset/rỗng và phân tách từ.

Bài học thuộc chương **Mở rộng biểu thức** trong module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Nắm vững hai loại mở rộng này giúp bạn quản lý đường dẫn, `PATH`, biến môi trường, đối số CLI và script Bash một cách an toàn, dễ dự đoán, đồng thời phân biệt với cách PowerShell xử lý đường dẫn và biến.

> **Phạm vi:** Các ví dụ mô tả hành vi của **Bash**. POSIX `sh`, Zsh và PowerShell có những quy tắc khác ở một số chi tiết. Đường dẫn trong ví dụ chỉ mang tính minh họa, không phải yêu cầu tạo thư mục thật.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **tilde expansion** (`~`, `~/...`, `~user`, `~+`, `~-`) và khi nào nó diễn ra.
- Phân biệt cách viết `~/dir`, `"~/dir"` và `"$HOME/dir"` khi gọi CLI hoặc gán biến.
- Hiểu cơ chế **parameter expansion** với `$name` và `${name}`, cũng như ranh giới tên biến.
- Dùng các toán tử giá trị mặc định, gán mặc định, báo lỗi và thay thế có điều kiện: `-`, `:-`, `=`, `:=`, `?`, `:?`, `+`, `:+`.
- Dùng phép đo độ dài, trích chuỗi, xóa tiền tố/hậu tố theo pattern và thay thế chuỗi khi thích hợp.
- Nhận biết tác động của quoting, `set -u`, word splitting và pathname expansion lên kết quả.
- Tránh các lỗi do gán PATH sai, bỏ dấu nháy, nhầm dữ liệu với mã shell hoặc áp dụng quy tắc Bash trực tiếp sang PowerShell.

## 2. Shell mở rộng ở bước nào?

Nhập:

~~~bash
grep -n -- "$pattern" ~/logs/app.log
~~~

Bash không chuyển nguyên văn `"$pattern"` hoặc `~/logs/app.log` cho `grep`. Nó phân tích câu lệnh, xử lý những phép mở rộng hợp lệ và chuẩn bị **danh sách đối số**.

Một trình tự tổng quát trong Bash cho các loại mở rộng liên quan:

1. **Brace expansion** trong những ngữ cảnh hỗ trợ, ví dụ `{a,b}`.
2. **Tilde expansion** ở những vị trí cú pháp hợp lệ.
3. **Parameter/variable expansion**, **arithmetic expansion** và **command substitution**; Bash có thêm process substitution khi được hỗ trợ.
4. **Word splitting** đối với những kết quả không được quote phù hợp.
5. **Pathname expansion (globbing)** đối với pattern không được quote.
6. **Quote removal**: bỏ những ký tự quote dùng làm cú pháp.

~~~mermaid
flowchart TD
    A["Dòng Bash người dùng nhập"] --> B["Phân tích cú pháp và brace expansion"]
    B --> C["Tilde expansion tại vị trí phù hợp"]
    C --> D["Parameter, arithmetic, command expansion"]
    D --> E["Word splitting và pathname expansion nếu áp dụng"]
    E --> F["Loại bỏ dấu nháy cú pháp"]
    F --> G["Chương trình nhận các đối số đã chuẩn bị"]
~~~

Sơ đồ là mô hình học tập, không thay thế các quy tắc chi tiết đối với assignment word, toán tử shell, command substitution hay ngữ cảnh quoting.

**Hệ quả quan trọng:** Bash **không mặc nhiên phân tích lại** giá trị của một biến thành một câu lệnh shell mới. Nếu `value='~'`, đọc `"$value"` không tạo thêm một vòng tilde expansion. Nếu biến chứa dấu `;` hoặc dấu nháy, chúng cũng không tự trở thành toán tử shell ở lần mở rộng thông thường.

## 3. Mở rộng dấu ngã (`~`) là gì?

Trong Bash, một từ bắt đầu bằng **dấu `~` không được quote** có thể được nhận diện là một **tilde-prefix**. Bash thay tiền tố phù hợp bằng đường dẫn thư mục tương ứng trước khi thực thi chương trình.

~~~bash
printf '%s\n' ~
printf '%s\n' ~/Documents
~~~

Trên một máy có home là `/home/lan`, kết quả minh họa có thể là:

~~~text
/home/lan
/home/lan/Documents
~~~

Đây là **xử lý cú pháp của Bash**, không phải chức năng của `printf`. Chương trình được gọi không tự nhìn thấy dấu `~` trong các trường hợp đã được Bash mở rộng.

### Những dạng tilde thường gặp

| Cú pháp Bash | Ý nghĩa thông dụng |
| --- | --- |
| `~` | Home directory của người dùng hiện tại theo quy tắc Bash |
| `~/folder` | Thư mục `folder` bên trong home |
| `~user` | Home của tài khoản `user`, nếu Bash có thể tra cứu |
| `~+` | Giá trị thư mục làm việc hiện tại từ `PWD` theo quy tắc Bash |
| `~-` | Thư mục làm việc trước đó từ `OLDPWD`, nếu có |
| `~+/subdir` | Đường dẫn bên dưới vị trí `~+` |
| `~-/subdir` | Đường dẫn bên dưới vị trí `~-` |

`~+` và `~-` gắn với `PWD`/`OLDPWD`, vì thế chúng có thể thể hiện cách shell quản lý đường dẫn logic. Nếu `OLDPWD` chưa có, không giả định `~-` luôn cho một đường dẫn hợp lệ.

`~user` cần có thông tin tài khoản tương ứng để tra cứu. Nếu Bash không tìm được người dùng hoặc đích mở rộng phù hợp, kết quả có thể giữ nguyên chuỗi có `~`; **không tự giả định tên người dùng tùy ý luôn tồn tại**.

### `~` và `$HOME` thường giống nhưng không đồng nhất

Với `HOME` đã được thiết lập hợp lệ, `~` thông thường dùng giá trị home theo cơ chế của Bash. Nếu `HOME` không được đặt, Bash còn có thể sử dụng thông tin tài khoản hệ thống; hành vi cụ thể phụ thuộc môi trường.

~~~bash
printf 'tilde: <%s>\n' ~
printf 'HOME: <%s>\n' "${HOME-}"
~~~

Hai kết quả có thể giống nhau trong phiên bình thường, nhưng không nên dùng phép so sánh đó để kết luận rằng `~` là một tên biến Bash. **`~` là cú pháp mở rộng**, còn `HOME` là một biến môi trường/shell có thể được gán, export hoặc unset.

## 4. Khi nào dấu ngã không được mở rộng?

Tilde expansion **không diễn ra ở mọi vị trí có ký tự `~`**.

~~~bash
printf '<%s>\n' ~
printf '<%s>\n' "~"
printf '<%s>\n' '~'
printf '<%s>\n' \~
printf '<%s>\n' prefix~
~~~

Trong phiên Bash thông thường:

- `~` ở đầu từ và không được quote có thể được mở rộng thành home.
- `"~"` và `'~'` giữ nguyên dấu ngã, vì dấu `~` đã được quote.
- `\~` dùng backslash để bảo vệ dấu ngã, nên được truyền nguyên văn.
- `prefix~` giữ `~` ở giữa từ; nó **không phải tilde-prefix hợp lệ ở đầu từ**.

Khi cần ghi trực tiếp một đường dẫn có khoảng trắng trong phần sau dấu ngã, hãy quote riêng đoạn chứa khoảng trắng, không quote chính dấu ngã:

~~~bash
printf '%s\n' ~/"my reports"
~~~

Ở đây phần `~` vẫn đủ điều kiện được mở rộng, còn `"my reports"` được giữ là một thành phần đường dẫn có khoảng trắng. Ngược lại:

~~~bash
printf '%s\n' "~/my reports"
~~~

sẽ truyền **một chuỗi literal bắt đầu bằng `~`** trong Bash, không chuyển nó thành home.

**Quy tắc thực dụng:** khi giá trị đường dẫn được xây dựng bằng biến, hãy dùng `"$HOME/..."` hoặc một đường dẫn cơ sở đã xác định thay vì mong một dấu `~` được xử lý lần nữa sau khi biến được mở rộng.

## 5. Tilde expansion trong phép gán và `PATH`

Ngoài đầu một từ thông thường, Bash có xử lý tilde expansion trong **assignment word** ở các vị trí thích hợp, như ngay sau `=` hoặc sau dấu `:` trong giá trị được gán.

~~~bash
# Phần ~ đứng ngay sau dấu = trong assignment word.
project_dir=~/projects

# Dấu ~ cũng có thể được mở rộng trong phần tử PATH sau dấu :.
PATH=~/bin:~/.local/bin:$PATH
export PATH
~~~

Đây là hành vi **của Bash**; khi dùng shell khác, đặc biệt POSIX `sh`, cần kiểm tra khả năng tương thích.

So sánh:

~~~bash
first=~/projects
second="~/projects"
third="$HOME/projects"

printf 'first:  <%s>\n' "$first"
printf 'second: <%s>\n' "$second"
printf 'third:  <%s>\n' "$third"
~~~

Trong trường hợp home là `/home/lan`:

~~~text
first:  </home/lan/projects>
second: <~/projects>
third:  </home/lan/projects>
~~~

Trong phép gán `second="~/projects"`, dấu ngã được quote nên không được tilde-expand. Nhưng trong `third="$HOME/projects"`, **parameter expansion vẫn hoạt động trong nháy kép**.

### Vì sao thường nên dùng `$HOME` khi xây PATH?

Mẫu dễ đọc:

~~~bash
export PATH="$HOME/.local/bin:$PATH"
~~~

Bên trong nháy kép, `$HOME` và `$PATH` vẫn mở rộng và giá trị được giữ trong **một assignment word**. Nếu bạn viết:

~~~bash
export PATH="~/.local/bin:$PATH"
~~~

thì `~` ở phần được quote **không trở thành home**. Thư mục có thể bị ghi nhận theo chuỗi literal bắt đầu bằng dấu ngã, khiến tìm lệnh thất bại hoặc tìm sai vị trí.

Không thử nghiệm thay đổi `PATH` trong phiên làm việc quan trọng khi chưa biết tác động. Dùng một subshell để kiểm tra:

~~~bash
(
  PATH="$HOME/.local/bin:$PATH"
  export PATH
  printf 'PATH thử nghiệm: %s\n' "$PATH"
)
~~~

Sau khi subshell kết thúc, `PATH` của shell bên ngoài không bị đổi.

## 6. Tilde expansion không chạy lại sau parameter expansion

Một lỗi thường gặp là lưu dấu `~` vào biến rồi kỳ vọng Bash tự biến nó thành home lúc dùng:

~~~bash
path='~/reports'

printf '<%s>\n' "$path"
~~~

Kết quả:

~~~text
<~/reports>
~~~

Lý do là tilde expansion diễn ra **trước** parameter expansion ở các vị trí Bash cho phép. Giá trị `~/reports` xuất hiện **do mở rộng biến** không được quét lại như một biểu thức tilde mới.

Cách thiết kế đúng:

~~~bash
path="$HOME/reports"
printf '<%s>\n' "$path"
~~~

Nếu đầu vào là một chuỗi do người dùng cung cấp có dấu `~`, việc “tự mở rộng” nó cần một **hợp đồng xử lý đường dẫn riêng**. Đừng dùng `eval` để biến dữ liệu thành cú pháp Bash: `eval` có thể thực thi câu lệnh không mong muốn.

### Cũng đừng tự nối đường dẫn bằng phép mở rộng không có quotes

~~~bash
folder='my reports'

# Nên dùng:
printf '<%s>\n' "$HOME/$folder"

# Dễ sai: mở rộng biến không quote có thể tạo nhiều đối số.
printf '<%s>\n' $HOME/$folder
~~~

`"$HOME/$folder"` giữ một đối số đường dẫn. Dấu `~` không giải quyết vấn đề word splitting của các biến được mở rộng thiếu dấu nháy.

## 7. Parameter expansion: `$name` và `${name}`

**Parameter expansion** là cơ chế dùng để lấy hoặc biến đổi giá trị của một parameter trong Bash: biến được đặt tên, tham số vị trí, tham số đặc biệt hoặc phần tử mảng trong các ngữ cảnh hỗ trợ.

~~~bash
name='Lan'

printf 'Xin chào %s\n' "$name"
printf 'Xin chào %s\n' "${name}"
~~~

Cả hai cùng đọc giá trị `name`.

### Dấu ngoặc nhọn xác định ranh giới tên

~~~bash
prefix='app'

printf '%s\n' "${prefix}_log"
printf '%s\n' "$prefix.log"
~~~

Hai chuỗi kết quả:

~~~text
app_log
app.log
~~~

Nếu viết `"$prefix_log"`, Bash tìm một biến khác tên `prefix_log`. Dùng `${prefix}` để xác định đúng tên biến khi ghép suffix hoặc prefix.

Quy tắc tên biến Bash thông dụng có dạng `[A-Za-z_][A-Za-z0-9_]*`, phân biệt chữ hoa/thường:

~~~bash
name=Lan
NAME=Minh

printf '%s | %s\n' "$name" "$NAME"
~~~

Kết quả `Lan | Minh`. Không tự đổi tên `PATH` thành `path` hay ngược lại.

### Tham số vị trí và tham số đặc biệt

| Biểu thức | Vai trò trong Bash |
| --- | --- |
| `$0` | Tên shell/script trong ngữ cảnh gọi |
| `$1`, `$2` | Tham số vị trí 1 và 2 |
| `${10}` | Tham số vị trí thứ 10 |
| `$#` | Số tham số vị trí |
| `"$@"` | Mỗi tham số vị trí giữ thành một đối số riêng |
| `"$*"` | Các tham số được ghép thành một chuỗi trong nháy kép |
| `$?` | Trạng thái thoát của pipeline/lệnh trước đó |
| `$$` | PID shell theo cách Bash định nghĩa |
| `$!` | PID của job nền gần nhất trong ngữ cảnh phù hợp |

Dạng `"$@"` rất quan trọng với wrapper vì giữ đúng số lượng đối số, kể cả phần tử rỗng.

## 8. Biến unset, biến rỗng và toán tử giá trị mặc định

Trong Bash, **chưa được gán (unset)** khác **đã gán nhưng rỗng (set-empty)**:

~~~bash
unset MODE
MODE=''
~~~

Bảng các toán tử parameter expansion thông dụng:

| Cú pháp Bash | Khi nào dùng giá trị thay thế? | Nếu unset | Nếu rỗng |
| --- | --- | --- | --- |
| `${x-default}` | Chỉ khi biến chưa được gán | `default` | Chuỗi rỗng |
| `${x:-default}` | Khi biến unset **hoặc** rỗng | `default` | `default` |
| `${x=default}` | Gán `default` nếu unset, rồi lấy giá trị | Gán mặc định | Giữ rỗng |
| `${x:=default}` | Gán mặc định nếu unset **hoặc** rỗng | Gán mặc định | Gán mặc định |
| `${x?message}` | Báo lỗi khi unset | Lỗi | Cho chuỗi rỗng |
| `${x:?message}` | Báo lỗi khi unset hoặc rỗng | Lỗi | Lỗi |
| `${x+yes}` | Dùng `yes` nếu biến đã được gán | Chuỗi rỗng | `yes` |
| `${x:+yes}` | Dùng `yes` nếu biến đã gán và không rỗng | Chuỗi rỗng | Chuỗi rỗng |

### Chọn đúng hợp đồng cấu hình

Nếu biến `LOG_TAG` chưa có thì dùng `app`, nhưng chuỗi rỗng có nghĩa **tắt thẻ log**:

~~~bash
log_tag="${LOG_TAG-app}"
~~~

**Không dùng** `${LOG_TAG:-app}` nếu cần phân biệt unset với empty; biểu thức đó sẽ thay cả chuỗi rỗng bằng `app`.

Nếu một biến cấu hình bắt buộc phải **khác rỗng**:

~~~bash
: "${PROJECT_ROOT:?PROJECT_ROOT phai duoc thiet lap va khac rong}"
~~~

`:` là builtin không làm gì; phép mở rộng `${...:?}` mới chịu trách nhiệm báo lỗi khi điều kiện không thỏa.

### `set -u` và kiểm tra tên biến

Khi bật `set -u`, mở rộng một biến unset theo cách thông thường có thể gây lỗi:

~~~bash
set -u
unset OPTIONAL

# Tránh đọc trực tiếp:
# printf '%s\n' "$OPTIONAL"

printf '<%s>\n' "${OPTIONAL-}"
printf 'Có gán? <%s>\n' "${OPTIONAL+x}"
~~~

`${OPTIONAL+x}` trả `x` nếu biến đã được gán, dù rỗng; trả chuỗi rỗng nếu unset. Bash phiên bản thông dụng còn hỗ trợ `[[ -v OPTIONAL ]]` để kiểm tra sự tồn tại, khác với `[[ -n ... ]]` dùng để kiểm tra giá trị **có nội dung**.

## 9. Độ dài, trích chuỗi và các phép đổi chữ

Parameter expansion của Bash có thể xử lý một số công việc chuỗi mà không cần chạy `sed`, `cut` hay chương trình ngoài.

### Độ dài

~~~bash
message='hello world'
printf '%s\n' "${#message}"
~~~

Kết quả là `11` trong ví dụ. Bash tính độ dài chuỗi theo ngữ cảnh ký tự/locale; đừng mặc định giá trị luôn chính là số byte UTF-8 của dữ liệu.

### Cắt chuỗi theo vị trí

~~~bash
code='abcdef'

printf '%s\n' "${code:0:3}"  # abc
printf '%s\n' "${code:2:2}"  # cd
printf '%s\n' "${code: -2}"  # ef
~~~

Cú pháp `${code:offset:length}` dùng vị trí bắt đầu từ 0. Với **offset âm**, dấu cách trước dấu `-` trong `${code: -2}` giúp phân biệt với toán tử mặc định `:-`.

Các quy tắc và ngoại lệ với tham số vị trí, mảng và offset/length âm có chi tiết riêng; nên thử trên chính phiên Bash nếu cần xử lý các trường hợp biên.

### Đổi chữ hoa/thường (Bash-specific)

~~~bash
label='ApiServer'

printf '%s\n' "${label,,}"  # apiserver
printf '%s\n' "${label^^}"  # APISERVER
~~~

`,,` chuyển chữ sang thường; `^^` chuyển sang hoa theo quy tắc của Bash và locale. Không áp dụng cú pháp này nguyên xi sang POSIX `sh` hoặc PowerShell.

## 10. Bỏ tiền tố và hậu tố bằng pattern

Bash hỗ trợ cắt phần đầu/cuối của **giá trị chuỗi** theo shell pattern.

~~~bash
file='/srv/app/logs/archive.tar.gz'

printf '%s\n' "${file##*/}"  # archive.tar.gz
printf '%s\n' "${file%.*}"   # /srv/app/logs/archive.tar
~~~

Các toán tử:

| Biểu thức | Ý nghĩa |
| --- | --- |
| `${x#pattern}` | Bỏ **đoạn khớp ngắn nhất** với pattern ở đầu chuỗi |
| `${x##pattern}` | Bỏ **đoạn khớp dài nhất** với pattern ở đầu chuỗi |
| `${x%pattern}` | Bỏ **đoạn khớp ngắn nhất** với pattern ở cuối chuỗi |
| `${x%%pattern}` | Bỏ **đoạn khớp dài nhất** với pattern ở cuối chuỗi |

Ví dụ với tên file:

~~~bash
name='archive.tar.gz'

printf 'Bo duoi cuoi: %s\n' "${name%.*}"   # archive.tar
printf 'Bo tu dau cham dau tien: %s\n' "${name%%.*}"  # archive
~~~

`*` trong pattern trên thuộc **cú pháp pattern của Bash**, **không phải regex**. Việc so khớp diễn ra trên **chuỗi giá trị**, không đòi hệ thống tệp phải tồn tại. Vì thế tên biến chứa `/` hoặc `.` chỉ là các ký tự trong chuỗi.

### Trường hợp cần thận trọng

Các biến thể cắt suffix như `${name%.*}` áp dụng được với những quy ước tên file đơn giản; chúng không tự hiểu mọi trường hợp tên file ẩn, dấu chấm, đường dẫn kết thúc bằng dấu `/` hoặc metadata filesystem. Với ứng dụng cần phân tích đường dẫn chính xác và đa nền tảng, cân nhắc API đường dẫn của ngôn ngữ xử lý.

## 11. Thay thế pattern trong giá trị biến

Bash còn hỗ trợ thay thế một phần nội dung của biến:

~~~bash
message='api-prod-prod'

printf '%s\n' "${message/prod/test}"
printf '%s\n' "${message//prod/test}"
~~~

Kết quả:

~~~text
api-test-prod
api-test-test
~~~

Phân biệt:

- `${x/pattern/replacement}`: thay thế **lần khớp đầu tiên**.
- `${x//pattern/replacement}`: thay thế **mọi lần khớp**.
- Pattern dùng quy tắc **shell pattern**, không phải biểu thức chính quy.

Nếu dữ liệu cần xử lý có quy tắc escape, định dạng hoặc nhiều ca Unicode/regex phức tạp, các công cụ hoặc thư viện chuyên dụng có thể phù hợp hơn. Không dùng parameter expansion như bộ parser JSON hay YAML tổng quát.

### Không phân tích lại dữ liệu thành lệnh

~~~bash
user_value='hello; whoami'

# In dữ liệu theo đúng một đối số:
printf '%s\n' "$user_value"

# Không làm với dữ liệu không tin cậy:
# eval "$user_value"
~~~

Bash không coi dấu chấm phẩy sinh ra từ một phép mở rộng biến như **toán tử shell mới** ở cùng lượt xử lý bình thường. `eval` thì yêu cầu **phân tích lại** chuỗi như mã Bash, có thể thực thi nội dung do người dùng đưa vào.

## 12. Mảng, tham số vị trí và ranh giới đối số

Một giá trị biến có khoảng trắng chỉ nên thành **một đối số** khi ứng dụng cần một giá trị. Vì vậy:

~~~bash
directory='/tmp/my reports'

printf '<%s>\n' "$directory"
printf '<%s>\n' $directory
~~~

Trường hợp đầu in một dòng `</tmp/my reports>`. Trường hợp sau có thể bị **word splitting** và tạo hai đối số, rồi còn có khả năng gặp globbing nếu giá trị chứa pattern.

Bash có mảng để giữ nhiều đối số rõ ràng:

~~~bash
args=(-C '/home/lan/my project' status --short)

git "${args[@]}"
~~~

`"${args[@]}"` bảo toàn mỗi phần tử thành một đối số. Với script wrapper:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

exec git "$@"
~~~

`"$@"` giữ nguyên ranh giới các tham số vị trí đã nhận, kể cả tham số rỗng. `"$*"` trong nháy kép thường ghép các tham số thành một chuỗi nên không phải lựa chọn thay thế khi muốn chuyển toàn bộ argv.

### Tham chiếu mảng

~~~bash
files=('one.txt' 'two words.txt')

printf 'Phần tử đầu: %s\n' "${files[0]}"
printf 'Số phần tử: %s\n' "${#files[@]}"

for file in "${files[@]}"; do
  printf 'File: <%s>\n' "$file"
done
~~~

Mảng Bash thuộc trạng thái của shell, không tự được truyền thành một kiểu mảng trong **biến môi trường**. Khi cần chuyển cấu trúc giữa tiến trình, nên chọn định dạng trao đổi rõ ràng như JSON hoặc sử dụng argv theo hợp đồng của chương trình.

## 13. Quoting quyết định kết quả sau khi mở rộng

Quy tắc dễ nhớ:

- **Nháy đơn** `'...'` giữ literal: không parameter expansion, không tilde expansion.
- **Nháy kép** `"..."` cho phép parameter expansion nhưng thường giữ kết quả làm **một đối số**, không phát sinh word splitting và pathname expansion thông thường.
- **Không quote**: ở ngữ cảnh lệnh, kết quả parameter expansion có thể bị word splitting và pathname expansion.
- **Tilde expansion** đòi vị trí dấu `~` hợp lệ và **chính dấu ngã không được quote**.
- **Backslash** có thể bảo vệ dấu ngã/ký tự đặc biệt, thay đổi khả năng được mở rộng.

~~~bash
path='my reports'

printf '<%s>\n' "$HOME/$path"
printf '<%s>\n' '$HOME/$path'
printf '<%s>\n' ~/my\ reports
~~~

Dòng 1 mở rộng `HOME` và `path` thành một đường dẫn; dòng 2 in literal; dòng 3 dùng tilde và backslash bảo vệ dấu cách literal để giữ một đối số.

Bảng tóm tắt:

| Biểu thức Bash | Có tilde expansion? | Có parameter expansion? | Ghi chú |
| --- | --- | --- | --- |
| `~/work` | Có | Không có biến | `~` ở đầu từ, không quote |
| `"~/work"` | Không | Không | Chuỗi literal `~/work` |
| `'~/work'` | Không | Không | Chuỗi literal |
| `"$HOME/work"` | Không liên quan `~` | Có | Thường là một đối số an toàn |
| `'$HOME/work'` | Không | Không | Giữ nguyên ký tự `$` |
| `~/"my work"` | Có | Không có biến | Dấu `~` ở ngoài quotes; phần sau được quote |
| `path='~/work'` | Không | Không | Gán chuỗi literal |
| `path=~/work` | Có | Không có biến | Tilde expansion trong assignment |

### Vì sao không dùng `eval` để “sửa” quoting?

Một chuỗi trong biến không phải câu lệnh đã được shell phân tích. Đưa nó qua `eval` để khiến `~`, dấu nháy hoặc ký tự `;` “có tác dụng lần nữa” sẽ thay đổi **dữ liệu thành mã** và tạo rủi ro command injection. Hãy biểu diễn đường dẫn, tên chương trình và các đối số ở dạng có cấu trúc ngay từ đầu.

## 14. Ví dụ thực tế: cấu hình đường dẫn cho script

Giả sử một Bash script cần thư mục dự án, thư mục log và tên báo cáo. Hợp đồng:

- `PROJECT_ROOT` unset hoặc rỗng: mặc định ở `$HOME/projects/demo`.
- `LOG_DIR` unset hoặc rỗng: mặc định vào thư mục `logs` dưới project.
- Tên báo cáo là tham số thứ nhất nếu có; nếu không dùng `summary.txt`.
- Đường dẫn có thể chứa khoảng trắng và phải được chuyển thành **một đối số**.

Script minh họa:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

default_root="$HOME/projects/demo"
project_root="${PROJECT_ROOT:-$default_root}"
log_dir="${LOG_DIR:-$project_root/logs}"
report_name="${1:-summary.txt}"

printf 'Project: <%s>\n' "$project_root"
printf 'Log dir: <%s>\n' "$log_dir"
printf 'Report:  <%s>\n' "$report_name"

if [[ ! -d "$project_root" ]]; then
  printf 'Không tìm thấy thư mục dự án: %s\n' "$project_root" >&2
  exit 2
fi

report_path="$log_dir/$report_name"
printf 'Đường dẫn báo cáo: <%s>\n' "$report_path"
~~~

Điểm đáng chú ý:

1. Sử dụng `"$HOME/projects/demo"` để có đường dẫn rõ ràng ngay cả trong nháy kép.
2. `${PROJECT_ROOT:-$default_root}` cho fallback khi cấu hình unset/rỗng.
3. `${1:-summary.txt}` cho mặc định khi tham số đầu tiên vắng mặt hoặc rỗng.
4. Các biến luôn được **quote khi đưa vào đối số** và khi in.
5. Script chỉ kiểm tra thư mục rồi in đường dẫn; nó không tự tạo file báo cáo.

Nếu hợp đồng yêu cầu **rỗng là một lựa chọn riêng**, thay `:-` bằng `-` tại chỗ phù hợp. Ví dụ một cấu hình `REPORT_PREFIX=''` có thể cố ý mang nghĩa “không thêm tiền tố”.

### Ví dụ với `PATH`

~~~bash
# Đưa thư mục bin của người dùng lên đầu PATH, không xóa giá trị cũ.
export PATH="$HOME/.local/bin:$PATH"

# Kiểm tra lệnh bằng cơ chế Bash:
command -v mytool || printf 'Chưa tìm thấy mytool\n' >&2
~~~

Thư mục `$HOME/.local/bin` phải tồn tại và chứa công cụ phù hợp nếu bạn mong tìm được `mytool`; đoạn kiểm tra không mặc định công cụ có sẵn.

## 15. Phân biệt với PowerShell và các ngôn ngữ khác

Trong PowerShell, dấu ngã cũng có thể là cách viết tắt cho home trong **ngữ cảnh đường dẫn/provider**, nhưng PowerShell **không áp dụng toàn bộ quy tắc Bash tilde-prefix, assignment word và parameter expansion**.

Ví dụ PowerShell:

~~~powershell
# Tên biến PowerShell:
$projectRoot = Join-Path -Path $HOME -ChildPath 'projects/demo'

# Biến môi trường là namespace riêng:
$env:PATH

# Giá trị mặc định có thể dùng điều kiện rõ ràng:
if ([string]::IsNullOrEmpty($env:PROJECT_ROOT)) {
    $projectRoot = Join-Path $HOME 'projects/demo'
} else {
    $projectRoot = $env:PROJECT_ROOT
}

Write-Output $projectRoot
~~~

Một số điểm đối chiếu:

| Nhu cầu | Bash | PowerShell |
| --- | --- | --- |
| Đọc thư mục home | `"$HOME"` hoặc unquoted `~` trong vị trí phù hợp | `$HOME` |
| Đọc `PATH` môi trường | `"$PATH"` | `$env:PATH` |
| Ghép thư mục home và phần con | `"$HOME/projects"` | `Join-Path $HOME 'projects'` |
| Ghép suffix vào tên biến | `"${name}_suffix"` | `"${name}_suffix"` (cách hiểu là cú pháp tên biến, không phải Bash operators) |
| Giá trị mặc định nếu unset/rỗng | `${x:-default}` | Viết logic điều kiện/`IsNullOrEmpty` theo yêu cầu |
| Cắt phần đuôi tên file | `${name%.*}` theo glob pattern | Phương thức chuỗi hoặc API đường dẫn phù hợp |
| Xóa một biến môi trường | `unset NAME` | `Remove-Item Env:NAME` hoặc `$env:NAME = $null` |

Đừng hiểu dấu ngoặc nhọn của PowerShell `${name}` là bộ toán tử `${name:-default}` của Bash. Chúng là **cú pháp riêng của từng ngôn ngữ**. Windows cũng có hệ thống đường dẫn ổ đĩa và dấu phân tách PATH khác Unix; khi viết script đa nền tảng, hãy dùng API đường dẫn/môi trường thích hợp.

## 16. Lỗi thường gặp và quy trình chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách sửa/kiểm tra |
| --- | --- | --- |
| `"~/reports"` in dấu `~` thay vì home | Dấu ngã được quote nên không tilde-expand | Dùng `~/reports` ở vị trí hợp lệ hoặc `"$HOME/reports"` |
| Biến `path='~/reports'` vẫn chứa `~` | Đã gán chuỗi literal; expansion không chạy lại | Gán `path="$HOME/reports"` |
| `PATH` chứa literal `~` | Đặt dấu ngã trong chuỗi quote khi gán | Dùng `export PATH="$HOME/bin:$PATH"` |
| Tên biến bị đọc nhầm khi ghép suffix | Viết `$name_suffix` thay vì `${name}_suffix` | Dùng dấu ngoặc nhọn đúng chỗ |
| Cấu hình rỗng bị thay bằng default | Dùng `:-` dù empty có ý nghĩa riêng | Dùng `-` nếu chỉ muốn fallback khi unset |
| Biến unset gây lỗi với `set -u` | Mở rộng trực tiếp `$name` trước khi kiểm tra | Dùng `${name-}`, `${name+x}` hoặc `${name:?}` phù hợp |
| Đường dẫn có khoảng trắng thành hai tham số | Dùng `$path` không quote | Dùng `"$path"` |
| Mẫu glob bị mở rộng thành tên file | Parameter expansion không quote, sau đó pathname expansion | Quote giá trị; chỉ dùng glob khi có chủ đích |
| Bỏ hậu tố sai | Nhầm `%` với `%%` hoặc tưởng pattern là regex | Kiểm tra trường hợp ngắn nhất/dài nhất và shell glob |
| PowerShell không hiểu `${x:-default}` | Áp dụng cú pháp Bash sang PowerShell | Dùng kiểm tra `$null`/rỗng trong PowerShell |

### Quy trình kiểm tra nhanh

1. **Xác định shell đang chạy:** Bash hay PowerShell? Kiểm tra cú pháp ngay từ đầu.
2. **Xác định vị trí của `~`:** đầu từ không quote, trong assignment hay nằm trong dữ liệu biến?
3. **Xác định biến đã được gán chưa:** phân biệt unset và empty theo hợp đồng.
4. **Kiểm tra quoting:** giá trị cần thành một đối số hay nhiều đối số?
5. **Kiểm tra kết quả an toàn bằng `printf`:** xem đúng giá trị mà không thực thi dữ liệu.
6. **Chỉ sau đó** gọi chương trình ngoài và kiểm tra mã thoát ngay sau lệnh.

~~~bash
value='a b'
printf 'Một đối số: <%s>\n' "$value"
printf 'Có thể thành nhiều đối số: <%s>\n' $value
~~~

Đầu ra mong đợi:

~~~text
Một đối số: <a b>
Có thể thành nhiều đối số: <a>
Có thể thành nhiều đối số: <b>
~~~

## 17. Bài tập thực hành có đáp án

### Bài A — Dấu ngã và quotes

Giả sử `HOME=/home/lan`. Dự đoán các giá trị:

~~~bash
printf '<%s>\n' ~/work
printf '<%s>\n' "~/work"
printf '<%s>\n' "$HOME/work"
~~~

**Đáp án:**

~~~text
</home/lan/work>
<~/work>
</home/lan/work>
~~~

Ở dòng thứ hai, dấu ngã nằm trong nháy kép nên không được tilde-expand.

### Bài B — Dấu ngã nằm trong biến

~~~bash
dir='~/tmp'
printf '<%s>\n' "$dir"
~~~

**Đáp án:** `<~/tmp>`. Tilde expansion không tự chạy lại trên chuỗi sinh ra từ parameter expansion. Nếu mục tiêu là home, hãy lưu `dir="$HOME/tmp"` ngay từ đầu.

### Bài C — Chọn phép mở rộng mặc định đúng

Ứng dụng quy định `LABEL` unset thì mặc định `default`, nhưng `LABEL=''` có nghĩa “không gắn nhãn”. Chọn:

~~~bash
label="${LABEL-default}"
~~~

**Giải thích:** Không dùng `${LABEL:-default}` vì biến set-empty sẽ bị thay bằng `default`.

### Bài D — Độ dài và trích chuỗi

Cho:

~~~bash
item='abcdef'
~~~

Dự đoán:

~~~bash
printf '%s\n' "${#item}"
printf '%s\n' "${item:1:3}"
printf '%s\n' "${item: -2}"
~~~

**Đáp án:** `6`, `bcd` và `ef`.

### Bài E — Cắt tên file bằng pattern

Cho:

~~~bash
name='/opt/data/archive.tar.gz'
~~~

Dự đoán:

~~~bash
printf '%s\n' "${name##*/}"
printf '%s\n' "${name%.*}"
~~~

**Đáp án:** `archive.tar.gz` và `/opt/data/archive.tar`. Pattern là quy tắc glob của Bash, không phải regex.

### Bài F — Thay thế toàn bộ

Cho:

~~~bash
text='dev-dev-prod'
~~~

Hãy đổi mọi lần `dev` thành `test`:

~~~bash
printf '%s\n' "${text//dev/test}"
~~~

**Đáp án:** `test-test-prod`.

### Bài G — Truyền đối số chứa dấu cách

Cho:

~~~bash
repo='/home/lan/my project'
~~~

Lệnh nào truyền đúng repo làm một đối số cho Git?

~~~bash
git -C "$repo" status --short
~~~

**Giải thích:** `"$repo"` bảo toàn khoảng trắng. Không dùng `git -C $repo ...` nếu chưa có lý do cụ thể để word splitting.

### Bài H — Mảng và tham số của script

Giả sử script nhận ba tham số: `one`, `two words`, và chuỗi rỗng. Khi gọi chương trình khác cần bảo toàn đúng cả ba, chọn `"$@"` hay `"$*"`?

**Đáp án:** Chọn `"$@"`. Nó chuyển từng tham số thành một đối số riêng, kể cả đối số rỗng; `"$*"` gộp thành một chuỗi theo quy tắc của Bash.

## 18. Ghi nhớ

**Tilde expansion** thay một tilde-prefix **không được quote và ở vị trí hợp lệ** bằng đường dẫn tương ứng, ví dụ `~/reports`, `~+` hoặc `~-`. Nó không tự chạy lại khi `~` xuất hiện từ nội dung một biến, và `"~/reports"` không mở rộng dấu ngã. Khi xây đường dẫn từ biến, `"$HOME/..."` thường rõ ràng, đặc biệt trong script cần quoting.

**Parameter expansion** dùng `$name` hoặc `${name}` để đọc/biến đổi giá trị, với các toán tử xử lý unset/rỗng, chuỗi, pattern và mảng. Dấu `:` trong `:-`, `:=` và `:?` thay đổi điều kiện xử lý **giá trị rỗng**. Khi đưa kết quả sang CLI, hãy **quote biến** hoặc dùng mảng `"${args[@]}"`/`"$@"` để giữ ranh giới đối số.

Hai cơ chế này giải quyết những việc khác nhau và diễn ra ở những thời điểm khác nhau trong quá trình Bash chuẩn bị câu lệnh. Hiểu đúng thứ tự mở rộng giúp bạn cấu hình PATH, xử lý đường dẫn và viết script Bash/PowerShell dễ kiểm tra mà không cần phân tích lại dữ liệu bằng `eval`.
