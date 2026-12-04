# Đọc lệnh, tách token và phân tích cú pháp

> **Chương:** Thực thi lệnh  
> **Phạm vi:** Cách shell nhận một dòng lệnh, nhận diện token và cấu trúc cú pháp, mở rộng các giá trị, rồi chuyển yêu cầu sang lệnh thực thi. Bài sử dụng Bash và PowerShell để chỉ rõ quy tắc chung, điểm khác nhau và cách đọc lệnh an toàn trước khi viết script.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **ký tự đầu vào**, **token**, **word**, **argument**, **operator**, **cấu trúc lệnh** và **mã thoát**.
2. Tách một dòng lệnh thành các thành phần mà không nhầm khoảng trắng bên trong dấu nháy với dấu phân tách đối số.
3. Giải thích thứ tự tổng quát: **đọc → phân tích từ vựng → phân tích cú pháp → mở rộng/đánh giá → thực thi**, và nhận ra các bước này khác nhau giữa Bash và PowerShell.
4. Đọc được lệnh đơn, lệnh ghép, pipeline, chuyển hướng và điều kiện thực thi cơ bản.
5. Chẩn đoán các lỗi do sai dấu nháy, escape, khoảng trắng, mở rộng biến, đường dẫn và khác biệt shell.
6. Viết lệnh rõ ràng, tránh đánh giá chuỗi đầu vào không đáng tin như mã nguồn, và kiểm tra kết quả bằng dữ liệu mẫu.

**Điều kiện đầu vào:** Biết mở terminal và nhận biết mình đang dùng Bash hay PowerShell. Không cần quyền quản trị; các bài thực hành chỉ tạo dữ liệu trong thư mục riêng.

## 2. Mô hình tư duy: một dòng nhập không đi thẳng đến chương trình

Khi gõ:

~~~bash
grep -n "ERROR CODE" "./log app.txt" > matches.txt
~~~

Bạn nhìn thấy một chuỗi ký tự. Shell không gửi nguyên chuỗi đó cho `grep`. Nó phải xác định đâu là tên lệnh, đâu là các word/đối số, đâu là toán tử thuộc shell; sau đó shell thực hiện các bước cần thiết để gọi chương trình.

~~~text
Văn bản người dùng nhập
  |
  v
Nhận diện ký tự đặc biệt, ranh giới word và operator
  |      ví dụ: > là toán tử; "ERROR CODE" là một word
  v
Phân tích cú pháp thành cấu trúc lệnh
  |      ví dụ: một lệnh đơn + chuyển hướng stdout
  v
Mở rộng giá trị / đánh giá biểu thức theo quy tắc shell
  |      ví dụ: biến, dấu nháy, glob, substitution (tùy shell)
  v
Phân giải tên lệnh và chuẩn bị đầu vào/đầu ra
  |      ví dụ: tìm grep, mở matches.txt làm đích stdout
  v
Thực thi lệnh, nhận dữ liệu và trạng thái kết thúc
~~~

Đây là **mô hình học tập**, không phải một danh sách giai đoạn giống hệt trong mọi shell. Bash có các quy tắc expansion và word splitting riêng; PowerShell có parser nhận diện expression mode, argument mode, command, pipeline và các đối tượng .NET. Shell còn có thể phân tích lại nội dung được tạo ra trong những trường hợp đặc biệt như lệnh lồng nhau hoặc đánh giá động.

### 2.1. Sáu thuật ngữ hay bị dùng lẫn

| Thuật ngữ | Nghĩa chính xác trong bài | Ví dụ |
|---|---|---|
| **Character / ký tự** | Đơn vị văn bản được gõ vào. | `g`, dấu cách, `|`, `"`. |
| **Token / đơn vị từ vựng** | Đơn vị được bộ đọc cú pháp nhận diện; thường là word hoặc operator. | `grep`, `"a b"`, `|`, `>`. |
| **Word / từ của shell** | Một thành phần cú pháp có thể trở thành tên lệnh, đối số, đích chuyển hướng hoặc gán biến. | `"ERROR CODE"` là **một** word. |
| **Operator / toán tử** | Ký hiệu được shell dùng để kết nối, tách hoặc điều khiển cấu trúc. | `|`, `>`, `&&` trong Bash. |
| **Argument / đối số** | Giá trị được giao cho lệnh sau các bước xử lý cần thiết; chương trình/cmdlet tự diễn giải ý nghĩa của giá trị đó. | `-n` là một đối số mà `grep` hiểu là tùy chọn. |
| **Parsing / phân tích cú pháp** | Xây dựng cấu trúc hợp lệ từ token dựa trên ngữ pháp của shell. | Xác định hai lệnh được nối bởi pipeline. |

**Phân biệt quan trọng:** `-n` thường được shell đọc như một word. Việc nó có nghĩa là “hiện số dòng” do **chương trình `grep`** quyết định. Tương tự, shell thường không biết `--output` có nghĩa gì với một chương trình ngoài; nó chỉ truyền đối số đã được xử lý.

## 3. Thực hành đọc một dòng Bash từ trái sang phải

Xét lệnh:

~~~bash
printf '[%s]\n' "xin chào" ban\ moi | sed -n '1,2p' > result.txt
~~~

### 3.1. Xác định ranh giới token

| Vị trí | Token nhìn từ nguồn | Vai trò ban đầu |
|---|---|---|
| 1 | `printf` | Word ở vị trí tên lệnh thứ nhất. |
| 2 | `'[%s]\n'` | Word chứa định dạng in, dấu nháy đơn bảo vệ nội dung. |
| 3 | `"xin chào"` | Một word dù có dấu cách. |
| 4 | `ban\ moi` | Một word vì dấu `\` bảo vệ dấu cách. |
| 5 | `|` | Toán tử pipeline. |
| 6 | `sed` | Word ở vị trí tên lệnh thứ hai. |
| 7 | `-n` | Word mà `sed` diễn giải là tùy chọn. |
| 8 | `'1,2p'` | Word mà `sed` diễn giải là biểu thức xử lý. |
| 9 | `>` | Toán tử chuyển hướng stdout. |
| 10 | `result.txt` | Word dùng làm đường dẫn đích chuyển hướng. |

### 3.2. Lập cấu trúc cú pháp

~~~text
Pipeline
  |
  +-- Command 1: printf
  |     +-- argument: '[%s]\n'
  |     +-- argument: "xin chào"
  |     +-- argument: ban\ moi
  |
  +-- Operator: |
  |
  +-- Command 2: sed
        +-- argument: -n
        +-- argument: '1,2p'
        +-- redirect stdout: > result.txt
~~~

Sau khi shell xử lý quoting, `printf` nhận chuỗi định dạng và **hai** giá trị: `xin chào`, `ban moi`. Nó in hai dòng `[xin chào]` và `[ban moi]`. Dữ liệu đi vào `sed`, rồi stdout của `sed` được ghi vào `result.txt`.

Khi đọc pipeline, cần gắn **chuyển hướng vào đúng lệnh**. Ở đây `> result.txt` là chuyển hướng của lệnh thứ hai. Ngược lại, trong `cmd1 > file | cmd2`, stdout của `cmd1` bị chuyển vào file nên thông thường không còn dữ liệu trên đường pipe cho `cmd2`.

### 3.3. Token không nhất thiết tương đương một đối số sau mở rộng

Trong Bash:

~~~bash
name='Lan Nguyen'
printf '<%s>\n' "$name"
printf '<%s>\n' $name
~~~

Kết quả:

~~~text
<Lan Nguyen>
<Lan>
<Nguyen>
~~~

Ở lệnh thứ nhất, `"$name"` vẫn là **một** đối số. Ở lệnh thứ hai, `$name` không được quote: với thiết lập thông dụng, Bash thực hiện **word splitting** theo `IFS` và tạo thành **hai** đối số. Nếu kết quả không được quote có ký tự wildcard, nó còn có thể bị **pathname expansion**. Vì vậy cần phân biệt *word được viết trong mã nguồn* và *danh sách đối số sau expansion*.

## 4. Bash nhận diện cú pháp như thế nào?

### 4.1. Những thứ tạo ranh giới

Trong Bash, khoảng trắng và tab không được quote thường phân cách word; xuống dòng có thể kết thúc lệnh. Một số ký hiệu như `|`, `&`, `;`, `<`, `>`, `(`, `)` có vai trò cú pháp riêng khi đứng ngoài ngữ cảnh bảo vệ. Không phải ký hiệu nào cũng cần có dấu cách hai bên:

~~~bash
printf '%s\n' ready>output.txt
~~~

Bash vẫn đọc `>` là toán tử chuyển hướng, không phải một phần của từ `ready`. Thông thường có thể viết dấu cách hai bên toán tử để dễ kiểm tra.

So sánh:

~~~bash
printf '%s\n' "a|b"    # | nằm trong dấu nháy: dữ liệu
printf '%s\n' a\|b     # | được escape: dữ liệu
printf '%s\n' a | cat  # | không được bảo vệ: toán tử pipeline
~~~

Khi dạy hoặc review lệnh, hãy hỏi: **Ký hiệu đó đang nằm trong chuỗi được bảo vệ, hay được shell xử lý như toán tử?**

### 4.2. Quoting quyết định ranh giới và thời điểm expansion

| Cách viết Bash | Hiệu ứng chính | Minh họa |
|---|---|---|
| `'...'` | Giữ nội dung nguyên văn; không mở rộng biến bên trong. | `'$name'` cho chữ `$name`. |
| `"..."` | Giữ một word, vẫn cho phép mở rộng biến và một số expansion khác. | `"$name"` thường giữ cả khoảng trắng trong giá trị. |
| `\x` | Bảo vệ một ký tự theo quy tắc escape của Bash; trong dấu nháy kép có ngoại lệ. | `one\ two` là một word. |
| Ghép các mảnh sát nhau | Các mảnh đã quote và chưa quote có thể hợp thành một word. | `pre"$name"post` vẫn là một word. |

Ví dụ:

~~~bash
name='An'
printf '%s\n' 'Hello $name'    # Hello $name
printf '%s\n' "Hello $name"    # Hello An
printf '%s\n' pre"$name"post  # preAnpost
~~~

Khi mở rộng biến nằm sát tên ký tự khác, có thể dùng cú pháp ngoặc nhọn của Bash để làm rõ ranh giới tên biến, chẳng hạn viết giá trị của `name` rồi nối chữ `post`. Cú pháp mở rộng biến trong Bash cần được học theo Bash; không suy diễn từ cú pháp `$env:NAME` của PowerShell.

**Quoting không chỉ để xử lý tên file có khoảng trắng.** Nó còn ngăn các bước word splitting và pathname expansion ngoài ý muốn, giữ ranh giới dữ liệu người dùng, và tránh ký tự đặc biệt bị hiểu thành cú pháp shell.

### 4.3. Chú thích và xuống dòng

~~~bash
printf '%s\n' ready  # Chú thích sau lệnh
printf '%s\n' 'a#b'   # # trong chuỗi là dữ liệu
printf '%s\n' a#b     # # ở giữa word thường vẫn là dữ liệu
~~~

Trong chế độ Bash thông dụng, dấu `#` bắt đầu chú thích khi xuất hiện tại vị trí bắt đầu một word, ngoài dấu nháy và không bị escape; vì vậy `a#b` không giống `a # b`. Khi chuỗi lệnh chưa đóng dấu nháy, shell có thể hiển thị prompt phụ và chờ nhập tiếp, thay vì chạy ngay.

### 4.4. Từ cấu trúc đến mở rộng giá trị

Theo mô hình khái quát của Bash, sau khi đọc và phân tích cú pháp, shell xử lý những expansion áp dụng cho từng word: brace expansion, tilde expansion, parameter/variable expansion, command substitution, arithmetic expansion, process substitution (nếu được hỗ trợ), word splitting, pathname expansion và quote removal. Không phải word nào cũng trải qua mọi bước và một số ngữ cảnh như phép gán có quy tắc riêng.

~~~bash
folder='demo files'
printf '<%s>\n' "$folder"
printf '<%s>\n' $folder
printf '<%s>\n' *.txt
printf '<%s>\n' '*.txt'
~~~

- Dòng 1 in một giá trị `demo files`.
- Dòng 2 thường tách thành `demo` và `files` do mở rộng biến không được quote.
- Dòng 3 có thể nhận các tên file `.txt` trong thư mục hiện tại, tùy thiết lập glob và file hiện có.
- Dòng 4 in nguyên văn `*.txt`, vì dấu nháy ngăn pathname expansion.

Trong Bash, `$(command)` là **command substitution**: shell chạy lệnh con và đưa phần stdout phù hợp vào vị trí word (có một số xử lý dòng mới). Cú pháp này khác với cách PowerShell đánh giá biểu thức qua `$(...)`; không nên coi chúng là cơ chế hoàn toàn tương đương.

### 4.5. Gán biến có cú pháp riêng

~~~bash
project='my workspace'
export APP_MODE=development
printf '%s\n' "$project"
~~~

`project='my workspace'` là cú pháp gán biến Bash; khoảng trắng quanh dấu `=` sẽ đổi cách parser hiểu dòng. Cụ thể, `project = 'my workspace'` là một yêu cầu gọi lệnh tên `project` với các đối số, không phải phép gán. `export` đánh dấu biến môi trường để truyền cho tiến trình con khi khởi chạy.

## 5. PowerShell phân tích cú pháp khác Bash ở đâu?

### 5.1. Expression mode và argument mode

PowerShell có ngữ pháp đầy đủ cho biểu thức, câu lệnh và pipeline. Theo mô hình tổng quát, parser chuyển giữa **expression mode** (vị trí đánh giá biểu thức) và **argument mode** (sau một tên lệnh, nơi đối số lệnh được diễn giải theo quy tắc riêng).

~~~powershell
$total = 2 + 3
Write-Output $total
Write-Output (2 + 3)
~~~

Ở phép gán, `2 + 3` được đánh giá thành số `5`. Trong `Write-Output (2 + 3)`, dấu ngoặc yêu cầu đánh giá biểu thức trước khi truyền kết quả cho cmdlet. Không nên giả định mọi đoạn trông giống biểu thức số học sau một tên lệnh sẽ tự được tính giống hệt.

PowerShell hỗ trợ những phần tử cú pháp như biến `$name`, chuỗi, mảng `@(...)`, hashtable `@{...}`, script block `{ ... }` và truy cập thuộc tính `$object.Name`. Đây không phải các cấu trúc Bash.

### 5.2. Quoting và nội suy chuỗi

~~~powershell
$name = 'An'
Write-Output 'Hello $name'           # Hello $name
Write-Output "Hello $name"           # Hello An
Write-Output "Length=$($name.Length)" # Length=2
~~~

| Cú pháp PowerShell | Ý nghĩa |
|---|---|
| `'...'` | Chuỗi literal; biến bên trong không được nội suy. |
| `"..."` | Chuỗi có nội suy biến; dùng `$(...)` để nội suy biểu thức phức tạp. |
| Backtick | Ký tự escape đặc trưng của PowerShell trong các ngữ cảnh phù hợp. |
| `-LiteralPath` | Tham số nhiều cmdlet dùng để coi đường dẫn là literal, không giải thích wildcard. |

Dù hai shell đều có nháy đơn và nháy kép, **quy tắc escape không giống nhau**. Ví dụ, Bash thường dùng backslash để escape ký tự ngoài dấu nháy; PowerShell thường dùng backtick trong những ngữ cảnh cần escape ký tự cú pháp. Với tên file chứa khoảng trắng, đặt toàn bộ đường dẫn trong dấu nháy thường dễ đọc và ít lỗi hơn việc escape từng dấu cách.

### 5.3. Cùng một ký tự, ngữ nghĩa khác nhau

~~~bash
# Bash: & ở ngoài quote có thể đưa một công việc chạy nền.
sleep 1 &
~~~

~~~powershell
# PowerShell: & là call operator, gọi lệnh thông qua biểu thức.
$command = 'Get-Date'
& $command
~~~

Không chép cơ học toán tử từ Bash sang PowerShell. Ví dụ, `&&` và `||` dùng để nối lệnh có điều kiện trong Bash; PowerShell **7 trở lên** có các toán tử pipeline chain tương ứng, nhưng **Windows PowerShell 5.1 không hỗ trợ**. Kiểm tra phiên bản trước khi dùng:

~~~powershell
$PSVersionTable.PSVersion
~~~

### 5.4. Tham số cmdlet và đối số chương trình ngoài

~~~powershell
Get-ChildItem -Path '*.txt'
Get-ChildItem -LiteralPath './report[final].txt'
~~~

PowerShell phân tích lời gọi cmdlet rồi **bind tham số** như `-Path` và `-LiteralPath` theo định nghĩa cmdlet. `-Path` của nhiều cmdlet cho phép wildcard; `-LiteralPath` dùng chuỗi đường dẫn nguyên văn. Đây là xử lý của cmdlet/provider, không đơn thuần là Bash-style pathname expansion trước khi gọi chương trình.

Khi gọi **chương trình ngoài** từ PowerShell, cách chuyển token/giá trị thành tham số hệ điều hành còn phụ thuộc PowerShell, nền tảng và phiên bản. PowerShell 7.3+ có các cải tiến liên quan truyền đối số native; không nên suy rằng tất cả chương trình ngoài nhận đối số y hệt cmdlet hoặc y hệt Bash.

Để xem một tên lệnh đang trỏ đến đâu:

~~~powershell
Get-Command Get-ChildItem
Get-Command ls -All
~~~

Trong PowerShell, `ls` thường là alias của `Get-ChildItem`; các tùy chọn của chương trình `ls` trên Unix không tự trở thành tham số hợp lệ của cmdlet.

## 6. Đọc các cấu trúc cú pháp thường gặp

### 6.1. Một lệnh đơn và nhiều đối số

~~~bash
grep -F -n -- 'server ready' './app log.txt'
~~~

Đọc thành: gọi `grep`, dùng tùy chọn `-F` (so khớp chuỗi literal), `-n` (số dòng), `--` (ngừng đọc tùy chọn theo quy ước của chương trình), rồi truyền hai giá trị `server ready` và `./app log.txt`. Shell chỉ giữ ranh giới word; chính `grep` quyết định ý nghĩa các tùy chọn.

Trong PowerShell, tác vụ tìm chuỗi literal có thể diễn đạt rõ hơn:

~~~powershell
Select-String -LiteralPath './app log.txt' -SimpleMatch -Pattern 'server ready'
~~~

`-SimpleMatch` yêu cầu so khớp chuỗi đơn giản thay vì biểu thức chính quy, còn `-LiteralPath` xử lý đường dẫn nguyên văn.

### 6.2. Lệnh ghép theo thứ tự hoặc điều kiện

~~~bash
printf '%s\n' start; printf '%s\n' done
test -f './config.txt' && printf '%s\n' 'config exists'
test -f './config.txt' || printf '%s\n' 'config missing or check failed'
~~~

| Ký hiệu Bash | Cách đọc |
|---|---|
| `;` | Kết thúc lệnh trước, rồi chuyển sang lệnh sau; không đòi lệnh đầu thành công. |
| `&&` | Chỉ chạy phần tiếp theo khi phần trước trả về trạng thái thành công. |
| `||` | Chỉ chạy phần tiếp theo khi phần trước trả về trạng thái không thành công. |
| `|` | Tạo pipeline, nối stdout với stdin giữa các lệnh liên tiếp. |

**Không nhầm `||` với “else” hoàn chỉnh.** Trong ví dụ `test -f`, điều kiện “không có file” và lỗi kiểm tra khác đều có thể dẫn tới nhánh sau. Với luồng điều khiển phức tạp, hãy viết `if` rõ ràng.

### 6.3. Pipeline kết nối kết quả của nhiều bước

~~~bash
printf 'alpha\nbeta\n' | grep -F 'beta'
~~~

Bash thường kết nối **stdout (byte/text)** của lệnh đầu với **stdin** của lệnh sau. Pipeline là cấu trúc shell; `|` không phải một đối số truyền cho `printf`.

~~~powershell
Get-Process |
    Where-Object { $_.ProcessName -like 'p*' } |
    Select-Object -Property ProcessName, Id
~~~

PowerShell đưa **đối tượng** qua pipeline giữa cmdlet; `Where-Object` chạy script block để xét từng đối tượng. Một đối tượng không tự biến thành text chỉ vì console hiển thị nó dưới dạng bảng. Khi PowerShell phối hợp với lệnh native, dữ liệu qua ranh giới giữa hai thế giới có thể cần chuyển đổi.

### 6.4. Chuyển hướng đầu vào và đầu ra

~~~bash
grep -F 'ERROR' './app log.txt' > './matches.txt'
grep -F 'ERROR' './app log.txt' 2> './errors.txt'
grep -F 'ERROR' './app log.txt' >> './matches.txt'
~~~

Trong Bash, `>` thường ghi stdout vào file và **ghi đè** nếu file tồn tại; `>>` nối thêm; `2>` chuyển stderr vào file riêng. Các số luồng phổ biến là `0` = stdin, `1` = stdout, `2` = stderr. Có thể viết `command < input.txt` khi lệnh đọc stdin.

PowerShell cũng hỗ trợ các toán tử chuyển hướng, gồm `>` và `2>`, nhưng chúng làm việc trong **mô hình luồng của PowerShell**, có thêm các luồng như Warning, Verbose, Debug. Cách ghi file/mã hóa và việc kết nối với chương trình native có thể khác Bash và khác giữa các phiên bản PowerShell.

### 6.5. Phân nhóm điều khiển

~~~bash
( cd './demo' && printf '%s\n' "$PWD" )
printf '%s\n' "$PWD"
~~~

Trong Bash, dấu ngoặc tròn dùng để tạo nhóm lệnh chạy trong **subshell**; thay đổi CWD ở nhóm này không thay đổi CWD của shell cha. Dấu ngoặc trong PowerShell có thể biểu diễn **biểu thức**, với quy tắc thực thi khác. Các ký hiệu nhìn giống nhau không đủ để kết luận hai shell tạo cùng cấu trúc.

## 7. Bẫy phổ biến khi đọc và viết lệnh

### Bẫy 1: Tưởng cứ có khoảng trắng là sinh đối số mới

~~~bash
printf '[%s]\n' 'one two'
printf '[%s]\n' one\ two
~~~

Cả hai lệnh trên đều gửi **một** giá trị `one two` cho `printf`. Dấu cách được quote/escape không trở thành ranh giới word.

### Bẫy 2: Tưởng hai đoạn quote sát nhau là hai đối số

~~~bash
printf '[%s]\n' 'hello'"world"
~~~

Bash ghép các đoạn liên tiếp thành **một** word `helloworld`. Muốn hai đối số, phải có ranh giới phân cách thực sự:

~~~bash
printf '[%s]\n' 'hello' 'world'
~~~

### Bẫy 3: Tin rằng shell sẽ tự nhận đường dẫn có khoảng trắng

~~~bash
# Dễ bị tách thành hai word:
cat ./my notes.txt

# Đúng khi tên file thực sự là "my notes.txt":
cat './my notes.txt'
~~~

Trong PowerShell, ưu tiên cmdlet có `-LiteralPath`:

~~~powershell
Get-Content -LiteralPath './my notes.txt'
~~~

### Bẫy 4: Nhầm chuỗi với câu lệnh có thể thực thi

~~~powershell
$tool = 'Get-Date'
$tool       # Hiển thị chuỗi Get-Date.
& $tool     # Call operator thực thi lệnh có tên trong biến.
~~~

Ở Bash, một biến chứa tên lệnh có thể tham gia word expansion nhưng dùng chuỗi lệnh tùy ý rồi đánh giá lại bằng `eval` là một vấn đề khác, có rủi ro. Tốt hơn hãy biểu diễn lệnh và các đối số tách biệt.

### Bẫy 5: Nhầm thông báo lỗi cú pháp với lỗi của chương trình

Lỗi **parse** xảy ra khi shell chưa xây dựng được cấu trúc lệnh hợp lệ (ví dụ dấu nháy chưa đóng). Lỗi **command not found** xảy ra sau khi shell đã hiểu cấu trúc nhưng không phân giải được tên lệnh. Lỗi **file not found** có thể xảy ra lúc shell chuẩn bị redirection hoặc lúc chương trình tự mở file. Phải xác định lỗi thuộc tầng nào mới sửa đúng chỗ.

### Bẫy 6: Quên shell và chương trình có hai bộ quy tắc

~~~bash
grep -n -- 'ready' './status.txt'
~~~

Bash tạo và truyền đối số; `grep` quyết định `-n`, `--` và ý nghĩa `ready`. Tài liệu của shell giải thích cách tạo đối số; tài liệu của chương trình giải thích cách dùng các đối số ấy.

### Bẫy 7: Dùng input như một đoạn code shell

Nếu biến `userText` là dữ liệu không đáng tin, không nối nó thành chuỗi lệnh để gọi `eval` (Bash) hay `Invoke-Expression` (PowerShell). Những hàm này khiến nội dung trở thành **cú pháp có thể được thực thi**; quoting hoặc kiểm tra ngẫu nhiên không thay thế được việc truyền dữ liệu qua đối số và tham số.

## 8. Đọc lỗi cú pháp theo tầng

Khi lệnh không chạy đúng, hãy kiểm tra theo thứ tự:

| Câu hỏi | Biểu hiện | Cách xác minh |
|---|---|---|
| Đang ở đúng shell chưa? | Lệnh Bash dán vào PowerShell báo lỗi toán tử; hoặc ngược lại. | Kiểm tra phiên bản và tên shell đang mở. |
| Có quote hoặc ngoặc chưa đóng? | Shell chờ nhập tiếp; thông báo thiếu dấu kết thúc, ParserError. | Kiểm từng cặp `'`, `"`, `(`, `)`, `{`, `}`. |
| Operator có đang nằm ngoài quote? | Pipeline không xuất hiện hoặc bị chia sai. | Đánh dấu mọi `|`, `>`, `&&` ngoài chuỗi. |
| Một đường dẫn bị tách thành nhiều word? | Báo không tìm thấy file hoặc tham số thừa. | Quote toàn bộ đường dẫn; ở PowerShell ưu tiên `-LiteralPath`. |
| Biến mở rộng ra giá trị gì? | Số lượng đối số thay đổi; glob mở rộng ngoài dự kiến. | In giá trị bằng định dạng có dấu phân cách trước khi gọi lệnh. |
| Tên lệnh được phân giải thế nào? | “command not found”, alias gọi sai công cụ. | Bash: `command -v` / `type`; PowerShell: `Get-Command`. |
| Chương trình hiểu tham số chưa? | “unknown option”, “missing argument”. | Đọc trợ giúp của **chương trình/cmdlet** thực tế được gọi. |
| Có lỗi ở I/O hoặc bước sau không? | File đích rỗng, stderr có thông báo, status khác kỳ vọng. | Kiểm tra chuyển hướng, pipeline và mã thoát. |

Đối chiếu tín hiệu trạng thái:

~~~bash
# Bash: chụp mã thoát ngay sau chương trình cần kiểm tra.
grep -Fq 'ready' './status.txt'
code=$?
printf 'exit code: %s\n' "$code"
~~~

~~~powershell
# PowerShell: $? là trạng thái Boolean của thao tác cuối.
Get-Item -LiteralPath './status.txt' -ErrorAction Stop
$?

# Khi gọi chương trình native, $LASTEXITCODE lưu mã thoát gần nhất
# từ chương trình native, không phải mã của mọi cmdlet.
~~~

Đừng nhầm `$?` của Bash (số nguyên trạng thái lệnh gần nhất) với `$?` của PowerShell (Boolean về trạng thái thao tác cuối). Đối với pipeline Bash, trạng thái mặc định thường lấy từ lệnh cuối; có thể bật `pipefail` khi cần phát hiện lỗi trong các bước trước. Cách xử lý lỗi của PowerShell còn phụ thuộc lỗi kết thúc hay không kết thúc và `-ErrorAction`.

## 9. Bài lab: tách word, dự đoán kết quả rồi xác minh

**Chuẩn bị:** chọn một thư mục làm việc mà bạn có quyền ghi. Đảm bảo chưa có thư mục con `parse-lab` ở đó. Thực hiện **một** nhánh tương ứng với shell thực tế. Các lệnh dưới đây chỉ tạo dữ liệu mẫu mới trong thư mục lab.

### 9.1. Nhánh Bash

~~~bash
mkdir parse-lab
cd parse-lab

# Tạo file có khoảng trắng trong tên.
printf 'alpha beta\ngamma\n' > 'two words.txt'

# Dự đoán xem mỗi lệnh in mấy dòng.
printf '[%s]\n' 'red blue'
printf '[%s]\n' red\ blue
printf '[%s]\n' 'red' 'blue'
printf '[%s]\n' 'red'"blue"

# Dự đoán tên file có bị tách thành hai argument không.
grep -F 'alpha beta' './two words.txt'

# Phân tích cấu trúc: một pipeline, hai lệnh, một redirection.
cat './two words.txt' | grep -F 'alpha' > selected.txt
cat selected.txt

# Tách biệt cú pháp shell với việc chương trình kiểm tra điều kiện.
grep -Fq 'gamma' './two words.txt'
result=$?
printf 'match status: %s\n' "$result"

# Quan sát cách shell phân giải tên một lệnh.
type printf
command -v grep

# Quay về vị trí cha sau bài lab.
cd ..
~~~

Kết quả dự kiến cho bốn lệnh `printf`:

~~~text
[red blue]
[red blue]
[red]
[blue]
[redblue]
~~~

Trong ví dụ này, `'red'"blue"` là một word, còn `'red' 'blue'` có hai word. File `selected.txt` chứa dòng `alpha beta`. `grep -Fq` tìm thấy `gamma` nên trạng thái là `0`. Kết quả `type printf` có thể cho biết `printf` là built-in; `command -v grep` tùy hệ thống có thể trả về đường dẫn chương trình hoặc cách phân giải khác.

### 9.2. Nhánh PowerShell

~~~powershell
New-Item -ItemType Directory -Path './parse-lab' -ErrorAction Stop | Out-Null
Set-Location -LiteralPath './parse-lab'

# Tạo file có khoảng trắng trong tên.
Set-Content -LiteralPath './two words.txt' -Value @('alpha beta', 'gamma')

# Nhận diện chuỗi literal, chuỗi nội suy và biểu thức.
$word = 'blue'
Write-Output 'red $word'
Write-Output "red $word"
Write-Output (2 + 3)

# Phân biệt wildcard với đường dẫn literal.
Get-Content -LiteralPath './two words.txt'
Select-String -LiteralPath './two words.txt' -SimpleMatch -Pattern 'alpha beta'

# Pipeline truyền chuỗi/đối tượng giữa cmdlet.
Get-Content -LiteralPath './two words.txt' |
    Where-Object { $_ -like 'alpha*' } |
    Set-Content -LiteralPath './selected.txt'
Get-Content -LiteralPath './selected.txt'

# Quan sát lệnh thực chất được phân giải như thế nào.
Get-Command Get-Content
Get-Command ls -All

Set-Location ..
~~~

Kết quả dự kiến của ba lệnh `Write-Output`: `red $word`, `red blue` và `5`. File `selected.txt` chứa `alpha beta`. `Get-Command` cho biết kiểu lệnh (cmdlet, alias, function hoặc executable), tùy tên lệnh.

**Ghi chú lab:** trong PowerShell, `-like` dùng wildcard theo quy tắc so khớp của PowerShell; trong Bash, `grep -F` so khớp chuỗi literal. Hai ví dụ cùng tìm dữ liệu mẫu nhưng dùng cơ chế lọc khác nhau.

### 9.3. Thực hành “đọc bằng mắt” trước khi chạy

Với mỗi dòng dưới đây, hãy tự ghi: có bao nhiêu lệnh, những operator nào, bao nhiêu đối số giá trị, có redirection không, và shell nào có thể hiểu cú pháp đó.

~~~bash
printf '<%s>\n' "a b" c\ d > out.txt
test -f './ready.txt' && printf '%s\n' 'found'
grep -F 'WARN' './app.log' | sed -n '1,3p'
~~~

~~~powershell
Get-ChildItem -LiteralPath './my folder'
Get-Process | Select-Object -First 3 -Property ProcessName, Id
& 'Get-Date'
~~~

Không cần có đủ những file mẫu trong các dòng đọc bằng mắt. Mục tiêu là phân tích chính xác trước khi quyết định có nên thực thi. Các toán tử `>` có thể ghi đè dữ liệu thật nếu chạy trong thư mục khác.

## 10. Đáp án phân tích mẫu

**Dòng Bash 1:**

~~~bash
printf '<%s>\n' "a b" c\ d > out.txt
~~~

Một lệnh `printf`, ba đối số truyền vào lệnh (format và hai giá trị), một toán tử `>` và một đích file `out.txt`. Kết quả gửi tới file gồm `<a b>` và `<c d>`; hai dấu cách trong dữ liệu đã được bảo vệ nên không tạo thêm đối số.

**Dòng Bash 2:** hai lệnh ngăn bởi `&&`. `printf` chỉ chạy khi `test -f './ready.txt'` thành công.

**Dòng Bash 3:** một pipeline gồm `grep` và `sed`. `'WARN'` và `'1,3p'` là dữ liệu/biểu thức cho hai chương trình; toán tử `|` thuộc shell.

**Dòng PowerShell 1:** một lời gọi cmdlet `Get-ChildItem` với tham số có tên `-LiteralPath` và giá trị đường dẫn. Dấu cách trong chuỗi không chia đường dẫn.

**Dòng PowerShell 2:** pipeline gồm `Get-Process` và `Select-Object`. Công cụ thứ hai chọn ba đối tượng đầu và các thuộc tính của chúng; pipeline truyền đối tượng.

**Dòng PowerShell 3:** `&` là call operator trong PowerShell, gọi lệnh `Get-Date` từ chuỗi tên lệnh. Nếu dán vào Bash, ký hiệu `&` ở đầu dòng không có cách hiểu tương đương.

## 11. Từ đọc lệnh sang viết script an toàn

Trước khi đưa lệnh vào script, làm rõ **dữ liệu** và **cấu trúc thực thi**. Dữ liệu không đáng tin cần được truyền thành đối số/tham số, không được diễn giải như lệnh mới.

Ví dụ Bash tìm chuỗi literal do người dùng truyền vào:

~~~bash
#!/usr/bin/env bash
# Chạy: bash search-literal.sh PATTERN FILE

if [ "$#" -ne 2 ]; then
    printf 'Usage: %s PATTERN FILE\n' "$0" >&2
    exit 2
fi

pattern=$1
file=$2

# -- ngăn pattern mở đầu bằng dấu - bị đọc như tùy chọn của grep.
grep -F -- "$pattern" "$file"
status=$?

if [ "$status" -eq 0 ]; then
    exit 0    # Có kết quả khớp.
elif [ "$status" -eq 1 ]; then
    exit 1    # Không có kết quả khớp.
else
    exit 2    # Lỗi đọc file hoặc lỗi thực thi khác.
fi
~~~

Ví dụ PowerShell tương ứng về mục tiêu:

~~~powershell
# Chạy: ./search-literal.ps1 -Pattern 'alpha beta' -FilePath './two words.txt'
param(
    [Parameter(Mandatory = $true)]
    [string]$Pattern,

    [Parameter(Mandatory = $true)]
    [string]$FilePath
)

try {
    if (-not (Test-Path -LiteralPath $FilePath -PathType Leaf)) {
        [Console]::Error.WriteLine("File not found: $FilePath")
        exit 2
    }

    $foundLines = Select-String -LiteralPath $FilePath -SimpleMatch -Pattern $Pattern -ErrorAction Stop

    if ($foundLines) {
        $foundLines | ForEach-Object { $_.Line }
        exit 0
    }

    exit 1
}
catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 2
}
~~~

**Ý đồ thiết kế:** trong hai script, `pattern`/`Pattern` là dữ liệu tìm kiếm và `file`/`FilePath` là đường dẫn. Quoting trong Bash, `-LiteralPath` và `-SimpleMatch` trong PowerShell giúp dữ liệu giữ đúng ý nghĩa của nó. Hai script dùng hợp đồng trạng thái riêng (0 = tìm thấy, 1 = không tìm thấy, 2 = lỗi/cách gọi không hợp lệ) để chương trình gọi phía trên xử lý được. Với ứng dụng thực tế, cần xác định thêm các trường hợp file không thể đọc, dữ liệu nhị phân, mã hóa và tính tương thích của phiên bản.

Ở Bash, không xây dựng lệnh bằng cách nối một chuỗi rồi gọi `eval`. Nếu cần tập hợp đối số biến động, dùng mảng Bash và truyền từng phần tử với ` "$@" ` hoặc cách mở rộng mảng được quote phù hợp. Với PowerShell, dùng tham số có tên hoặc **splatting** để truyền dữ liệu có cấu trúc, tránh `Invoke-Expression`.

## 12. Câu hỏi tự kiểm tra

1. Trong `printf '%s\n' "a b"`, phần `a b` là mấy đối số? Vì sao?
2. Với Bash, `'hello'"world"` là một word hay hai word?
3. `>` trong `tool > out.txt` được shell hiểu là đối số của `tool` hay toán tử cú pháp?
4. Vì sao `grep -n` và `Select-String -Pattern` đều có dấu gạch nối nhưng cơ chế giải nghĩa khác nhau?
5. Nêu một trường hợp một word trong mã nguồn Bash có thể trở thành hai đối số sau expansion.
6. Khác biệt cơ bản giữa pipeline Bash và pipeline PowerShell là gì?
7. Trong Bash, chuỗi `a|b` được đặt trong dấu nháy sẽ được hiểu thế nào?
8. `&` có cùng ý nghĩa trong Bash và PowerShell không?
9. Lỗi thiếu dấu nháy thuộc bước parse hay bước chương trình xử lý file?
10. Dấu cách trong đường dẫn `two words.txt` cần được xử lý như thế nào trong từng shell?
11. Khi một biến do người dùng cung cấp chứa dữ liệu đặc biệt, vì sao truyền qua đối số an toàn hơn gọi `eval` / `Invoke-Expression`?
12. Trong ví dụ Bash `cmd1 | cmd2 > out.txt`, file `out.txt` nhận stdout của lệnh nào?

**Tiêu chí đạt:** tự đánh dấu đúng word/operator cho ít nhất ba dòng lệnh; giải thích được vì sao kết quả expansion làm thay đổi số đối số ở Bash; dự đoán đúng vai trò của quoting, redirection, pipeline; và tự sửa một ví dụ có đường dẫn chứa dấu cách. Khi nắm chắc những điều này, bạn có thể chuyển sang các bài chuyên sâu về quoting, biến môi trường, luồng I/O, pipeline, mã thoát và script.

## 13. Tóm tắt để áp dụng ngay

| Khi đọc một lệnh, hỏi… | Việc cần làm |
|---|---|
| “Đây là Bash hay PowerShell?” | Xác định shell và phiên bản trước khi dự đoán ngữ nghĩa. |
| “Có bao nhiêu lệnh?” | Tìm ranh giới lệnh, pipeline, điều kiện và phân nhóm. |
| “Dấu nào là cú pháp?” | Xác định operator ngoài quote, rồi gắn redirection đúng lệnh. |
| “Có bao nhiêu word và đối số?” | Đánh dấu quote/escape; xét expansion và binding tham số theo shell. |
| “Ai hiểu `-n` / `-Path`?” | Phân biệt cú pháp của shell với quy tắc tùy chọn của chương trình/cmdlet. |
| “Dữ liệu có thể trở thành code không?” | Truyền dữ liệu qua đối số; tránh eval/đánh giá động chuỗi. |
| “Kết quả có tin cậy không?” | Kiểm tra stdout, stderr, mã thoát và file đích trên dữ liệu mẫu. |

**Ghi nhớ cốt lõi:** trước khi shell thực thi một tác vụ, nó đã quyết định đâu là cú pháp và đâu là dữ liệu. Quoting, escaping, expansion và các toán tử làm thay đổi quyết định đó. Đọc đúng cấu trúc lệnh là điều kiện để viết script có thể kiểm tra, xử lý lỗi và chạy an toàn trên môi trường Bash hoặc PowerShell.
