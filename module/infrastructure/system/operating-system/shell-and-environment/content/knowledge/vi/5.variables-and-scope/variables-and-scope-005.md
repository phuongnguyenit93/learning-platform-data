# Phạm vi trong phiên, hàm, script và shell con

> **Chương:** Biến và phạm vi  
> **Bối cảnh:** Khi làm việc với Bash hoặc PowerShell, một biến có thể được nhìn thấy trong phiên đang mở nhưng biến mất khi gọi chương trình khác; một hàm có thể đọc biến của nơi gọi nhưng không nên vô tình sửa nó; và một script có thể tác động đến biến của shell hiện tại hoặc chỉ thay đổi trạng thái của chính nó. Hiểu đúng **scope**, **lifetime** và **environment inheritance** là nền tảng để viết script, kiểm soát tiến trình và cấu hình môi trường đáng tin cậy.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **phạm vi nhìn thấy**, **thời gian tồn tại**, **khả năng sửa biến** và **cách kế thừa biến môi trường**.
2. Dự đoán ảnh hưởng của hàm, script chạy trực tiếp, script được nạp vào phiên và shell/tiến trình con trong **Bash**.
3. Dùng `local`, `export`, `source`, subshell và cú pháp gọi chương trình của Bash đúng mục đích.
4. Giải thích scope **Global**, **Script**, **Local** và **Private** trong **PowerShell**; phân biệt `$name`, `$script:name` và `$env:NAME`.
5. Phân biệt **call operator** `&` và **dot-sourcing** `.` của PowerShell, đồng thời hiểu vì sao biến môi trường có thể thay đổi dù biến thường của script không đi ra ngoài.
6. Viết và kiểm tra các đoạn code minh họa phạm vi, tránh làm bẩn trạng thái của terminal khi thử nghiệm và chẩn đoán lỗi “biến có ở đây nhưng mất ở chỗ khác”.

### 1.1. Kiến thức cần có

Bạn nên biết cách mở Bash/PowerShell, gán biến cơ bản, đọc đường dẫn hiện tại và chạy một lệnh. Các ví dụ dùng tên biến giả lập; không cần quyền quản trị hay giá trị bí mật.

## 2. Scope không đồng nghĩa với environment

Trong bài này, hãy luôn đặt bốn câu hỏi về một biến:

| Câu hỏi | Ý nghĩa | Ví dụ |
|---|---|---|
| **Ở đâu nhìn thấy?** | Scope: đoạn code nào có thể đọc tên biến? | Hàm có đọc được biến khai báo ở ngoài hàm? |
| **Ở đâu sửa được?** | Một phép gán tạo biến mới ở scope hiện tại hay cập nhật biến có sẵn? | Hàm sửa `$value` có làm caller đổi không? |
| **Tồn tại bao lâu?** | Lifetime: biến còn sau khi hàm, script hay phiên kết thúc không? | Đóng terminal rồi biến vẫn còn? |
| **Truyền qua tiến trình?** | Environment: chương trình con nhận giá trị nào lúc khởi tạo? | `bash -c` hoặc `pwsh -Command` đọc được biến không? |

**Biến shell/script** là trạng thái do ngôn ngữ shell quản lý. **Biến môi trường** là các cặp tên/giá trị có thể được đưa vào environment của một tiến trình, rồi được truyền cho tiến trình con khi tạo nó. Hai khái niệm có liên hệ nhưng không trùng nhau.

~~~text
Phiên terminal
   |
   v
Shell đang chạy (process A)
   |  Biến shell / PowerShell scope
   |  Environment của process A
   |
   +--> Hàm / script chạy trong cùng tiến trình
   |       Có thể có scope riêng, vẫn cùng process
   |       Cách đọc/sửa biến phụ thuộc ngôn ngữ
   |
   +--> Tiến trình con B (shell mới hoặc chương trình ngoài)
           Nhận environment ban đầu từ A (thường là bản sao)
           Có biến và CWD riêng
           Thay đổi của B không tự ghi ngược về A
~~~

**Điểm mấu chốt:** Scope là quy tắc của ngôn ngữ và phiên chạy; **ranh giới process** là quy tắc của hệ điều hành. Một hàm có scope mới nhưng vẫn nằm trong cùng process. Ngược lại, mở shell con tạo process mới, có thể kế thừa environment mà không kế thừa mọi biến thường của shell cha.

## 3. Trục thời gian: phiên, hàm, script và tiến trình

| Ngữ cảnh | Biến thường | Environment | Kết thúc thì sao? |
|---|---|---|---|
| **Phiên Bash tương tác** | Biến thuộc shell đang mở, mặc định không phải environment. | Chỉ những tên được xuất qua `export` hoặc có sẵn trong environment. | Biến của phiên thường mất khi shell kết thúc. |
| **Hàm Bash** | Đọc/sửa biến theo scope của Bash; `local` tạo biến cục bộ của lời gọi hàm. | Có thể dùng/cập nhật environment đã export của cùng shell. | Biến `local` hết hiệu lực khi hàm trở về. |
| **Script Bash chạy bằng `bash file.sh`** | Shell chạy script là tiến trình riêng. | Nhận environment được truyền từ caller. | Thay đổi không tự quay lại shell cha. |
| **File Bash được `source`** | Lệnh thực thi trong shell hiện tại, có thể sửa biến hiện tại. | Có thể export hoặc unset trong chính shell đó. | Thay đổi có thể còn sau khi source xong. |
| **Subshell Bash `(...)`** | Bắt đầu với trạng thái shell cha được sao sang ngữ cảnh subshell. | Có môi trường tương ứng tại thời điểm tạo. | Sửa đổi trong subshell không đi ngược về shell cha. |
| **Hàm/script PowerShell** | Thường có scope con; đọc được nhiều biến ở scope cha, phép gán thường tạo/sửa biến ở scope hiện tại. | `$env:NAME` thuộc environment của process đang chạy. | Biến thường ở scope con mất khi scope kết thúc; sửa environment có thể còn trong process. |
| **Tiến trình PowerShell mới** | Tạo phiên và scope riêng. | Thường kế thừa bản sao environment được truyền khi tạo. | Thay đổi của tiến trình con không sửa parent. |

Những quy tắc trên là mặc định thông dụng. Một số cú pháp đặc biệt như dot-sourcing, scope qualifier, module, runspace, pipeline, subshell hoặc gọi lệnh bên ngoài sẽ thay đổi điểm quan sát; các mục sau giải thích từng trường hợp.

## 4. Bash: biến shell và biến môi trường

### 4.1. Gán không đồng nghĩa với export

~~~bash
project_name='demo'
export APP_MODE='development'

printf 'project=%s\n' "$project_name"
printf 'mode=%s\n' "$APP_MODE"
~~~

Cả hai biến đều đọc được trong Bash hiện tại. Nhưng `project_name` chỉ là biến shell (nếu trước đó chưa được export); `APP_MODE` được đánh dấu để truyền vào environment của tiến trình con.

Quan sát bằng cách khởi chạy Bash con:

~~~bash
project_name='demo'
export APP_MODE='development'

bash -c 'printf "child project=<%s> mode=<%s>\n" "$project_name" "$APP_MODE"'
~~~

Trong môi trường mới sạch cho hai tên trên, kết quả dự kiến:

~~~text
child project=<> mode=<development>
~~~

`bash -c` tạo một Bash con. `project_name` không được export nên không tự được truyền qua ranh giới process; `APP_MODE` được truyền vì đã export. Trong ví dụ này, dấu nháy đơn bao đoạn lệnh con làm **shell cha** không mở rộng `$project_name` và `$APP_MODE` trước khi gọi.

### 4.2. Export, unset và gán tạm thời cho một lệnh

~~~bash
color='blue'
export color                # Đánh dấu biến hiện có là exported.
unset color                 # Xóa biến/thuộc tính gắn với tên đó trong shell hiện tại.

APP_MODE=test bash -c 'printf "mode=%s\n" "$APP_MODE"'
~~~

Ở dòng cuối, `APP_MODE=test` được đặt trước **một lệnh**, nên giá trị đó được truyền vào môi trường của lệnh được chạy. Kiểu gán tạm cho lệnh thông thường không phải cách cập nhật cấu hình bền vững của máy.

Những câu lệnh sau có ý nghĩa khác nhau:

~~~bash
NAME=value            # Tạo/sửa biến shell NAME.
export NAME=value     # Gán và đánh dấu export.
unset NAME            # Xóa biến NAME trong shell đang chạy.
~~~

Không có dấu `$` ở **vế trái** phép gán Bash thông thường. Không viết khoảng trắng quanh `=`. Khi đọc lại biến, dùng `"$NAME"` để giữ nguyên khoảng trắng và tránh glob ngoài ý muốn.

### 4.3. Environment truyền xuống, không đồng bộ ngược lên

~~~bash
export LESSON_STATE='parent'
bash -c 'LESSON_STATE="child"; printf "in child: %s\n" "$LESSON_STATE"'
printf 'in parent: %s\n' "$LESSON_STATE"
~~~

Kết quả:

~~~text
in child: child
in parent: parent
~~~

Environment của tiến trình con thường được tạo từ environment của cha **tại thời điểm khởi chạy**. Con có thể sửa bản của chính nó, nhưng không tự sửa environment của cha. Một tiến trình cha cũng không thể mặc định cập nhật environment của tiến trình con **đã chạy từ trước** bằng cách thay biến sau này.

> Việc export một biến chỉ nói về khả năng truyền giá trị cho process con. Nó không phải cơ chế chia sẻ trạng thái hai chiều, không tự tạo file cấu hình và không bảo đảm biến sẽ xuất hiện trong một terminal mới mở sau này.

## 5. Bash: phạm vi trong hàm

### 5.1. Hàm có thể sửa biến ở bên ngoài

~~~bash
status='before'

change_status() {
    status='after'
}

change_status
printf 'status=%s\n' "$status"
~~~

Kết quả:

~~~text
status=after
~~~

Bash không tự tạo bản sao riêng cho **mọi** biến khi vào function. Nếu phép gán nhắm đến một biến đã tồn tại và không bị che bởi `local`, hàm có thể thay đổi giá trị mà caller thấy. Đây là lý do function Bash nên hạn chế sửa trạng thái chung ngoài ý định.

### 5.2. Dùng `local` để giữ biến trong lời gọi hàm

~~~bash
status='before'

inspect_status() {
    local status='inside'
    printf 'function: %s\n' "$status"
}

inspect_status
printf 'caller: %s\n' "$status"
~~~

Kết quả:

~~~text
function: inside
caller: before
~~~

`local` là **builtin của Bash** có thể dùng bên trong function để tạo biến cục bộ cho lần gọi đó. Không dùng `local` như câu lệnh gán thông thường ở mức top-level. Khi function kết thúc, giá trị trước đó của tên bị che khuất trở lại khả dụng.

Một mẫu hữu ích khi xử lý đường dẫn:

~~~bash
read_workspace() {
    local workspace=$1
    local input_file

    input_file="$workspace/config/app.yml"
    printf 'Will read: %s\n' "$input_file"
}
~~~

Ở đây `workspace` và `input_file` được giữ trong function, giảm rủi ro làm thay đổi biến của phần script khác. Khi truyền đối số chứa khoảng trắng, caller nên quote: `read_workspace "./my project"`.

### 5.3. Bash có phạm vi động (dynamic scoping) đối với local

Một biến `local` trong function đang gọi có thể được function được gọi từ nó nhìn thấy, khi không bị che bởi một khai báo local mới:

~~~bash
show_theme() {
    printf 'theme=%s\n' "$theme"
}

outer() {
    local theme='dark'
    show_theme
}

theme='light'
outer
printf 'after=%s\n' "$theme"
~~~

Kết quả:

~~~text
theme=dark
after=light
~~~

Điều này khác với cách giải thích đơn giản “biến local chỉ nhìn thấy trong đúng thân function”. Bash tìm biến trong chuỗi lời gọi function đang hoạt động. Cơ chế này hữu ích trong một số script nhưng có thể khiến function phụ thuộc vào biến do caller bí mật cung cấp. Để dễ kiểm tra, **ưu tiên truyền tham số tường minh** khi thiết kế function dùng lại.

### 5.4. Khối điều kiện và vòng lặp không tự tạo scope riêng

~~~bash
answer='initial'
if true; then
    answer='from if'
fi

for item in one two; do
    last_item=$item
done

printf '%s / %s\n' "$answer" "$last_item"
~~~

Kết quả thông dụng:

~~~text
from if / two
~~~

`if`, `for` và cặp ngoặc nhọn `{ ...; }` **không tự tạo một phạm vi biến độc lập** trong Bash. Ranh giới scope cần xem theo function, `local`, subshell hoặc quá trình chạy lệnh cụ thể.

## 6. Bash: script được chạy khác script được source

Giả sử file `set-values.sh` có nội dung:

~~~bash
# set-values.sh
lesson_value='from-file'
export LESSON_ENV='from-file'
~~~

Và Bash tương tác đang có:

~~~bash
lesson_value='caller'
export LESSON_ENV='caller'
~~~

### 6.1. Chạy script trong Bash con

~~~bash
bash ./set-values.sh
printf 'value=%s, env=%s\n' "$lesson_value" "$LESSON_ENV"
~~~

Kết quả tại **shell cha** vẫn là:

~~~text
value=caller, env=caller
~~~

Lệnh `bash ./set-values.sh` tạo Bash process khác. Biến trong script thay đổi shell con; kể cả khi script export biến thì cập nhật đó cũng không tự đi ngược về cha.

Chạy file trực tiếp qua `./set-values.sh` cũng thường tạo tiến trình riêng nếu script có shebang hợp lệ và quyền thực thi trên hệ thống phù hợp. Tên tệp không quyết định scope; **cơ chế gọi** quyết định nơi mã chạy.

### 6.2. Source file trong shell đang mở

~~~bash
. ./set-values.sh
# Tương đương cú pháp Bash: source ./set-values.sh
printf 'value=%s, env=%s\n' "$lesson_value" "$LESSON_ENV"
~~~

Kết quả:

~~~text
value=from-file, env=from-file
~~~

`.` hoặc `source` là Bash builtin dùng để chạy nội dung file **trong shell hiện tại**. Những thay đổi như gán biến, export, function, alias hoặc `cd` có thể tồn tại sau khi file kết thúc. Vì thế chỉ source file có nguồn gốc đáng tin và mục đích rõ ràng.

| Cách chạy file trong Bash | Nơi thực thi | Có thể thay đổi biến của shell cha? |
|---|---|---|
| `bash ./file.sh` | Tiến trình Bash mới. | Không, thông qua phép gán biến thông thường. |
| `./file.sh` | Tiến trình thực thi script, theo interpreter/shebang và quyền. | Không, thông qua phép gán biến thông thường. |
| `. ./file.sh` | Shell hiện tại. | Có. |
| `source ./file.sh` | Shell hiện tại. | Có. |
| `( . ./file.sh )` | Subshell. | Không ảnh hưởng biến shell cha. |

## 7. Bash: subshell, command substitution và pipeline

### 7.1. Ngoặc tròn tạo subshell

~~~bash
mode='parent'

(
    mode='subshell'
    printf 'inside=%s\n' "$mode"
)

printf 'outside=%s\n' "$mode"
~~~

Kết quả:

~~~text
inside=subshell
outside=parent
~~~

Nhóm `(...)` được thực thi trong môi trường subshell. Nó nhìn thấy bản trạng thái ban đầu phù hợp từ cha nhưng thay đổi bên trong không tồn tại khi quay về cha. Đừng nhầm với `{ ...; }`: nhóm bằng ngoặc nhọn trong Bash thường chạy trong **shell hiện tại**.

### 7.2. Command substitution cũng tạo ranh giới

~~~bash
count='outer'

result=$(
    count='inner'
    printf '%s' "$count"
)

printf 'result=%s; count=%s\n' "$result" "$count"
~~~

Kết quả:

~~~text
result=inner; count=outer
~~~

`$(...)` đưa **stdout** của lệnh bên trong vào giá trị của phép gán bên ngoài. Phép gán `count='inner'` bên trong không ghi ngược ra scope cha. Khi dùng command substitution trong script thực tế, cần nhớ Bash xử lý trailing newline trong output và quoting ở vị trí nhận kết quả.

### 7.3. Pipeline có thể tạo subshell ngoài dự kiến

~~~bash
value='start'
printf '%s\n' changed | while IFS= read -r item; do
    value=$item
done

printf '%s\n' "$value"
~~~

Trong Bash thông dụng, vòng `while` nằm trong một thành phần pipeline thường chạy ở subshell nên giá trị ngoài vòng vẫn là `start`. Tuy nhiên Bash có tùy chọn `lastpipe` và các điều kiện job control có thể khiến **phần tử cuối** chạy trong shell hiện tại. Vì vậy kết quả phụ thuộc cấu hình.

Nếu mục tiêu là cập nhật biến trong shell hiện tại, có thể dùng **input redirection** hoặc **process substitution** khi môi trường hỗ trợ:

~~~bash
value='start'

while IFS= read -r item; do
    value=$item
done < <(printf '%s\n' changed)

printf '%s\n' "$value"
~~~

Kết quả Bash thường là `changed` vì thân vòng `while` không phải phần tử của pipeline. `<(...)` là cú pháp process substitution của Bash và có giới hạn theo môi trường; không phải cú pháp PowerShell.

## 8. PowerShell: scope của biến thường

PowerShell có hệ thống scope tường minh và quy tắc tra cứu từ scope hiện tại lên các scope cha. Những scope thường gặp:

| Scope PowerShell | Ý nghĩa | Cú pháp minh họa |
|---|---|---|
| **Global** | Scope cấp cao của phiên PowerShell hiện tại. | `$global:lessonValue` |
| **Script** | Scope cấp script hiện tại; có ý nghĩa khi code chạy trong file `.ps1`. | `$script:lessonValue` |
| **Local** | Scope hiện tại, chẳng hạn scope của function. | `$local:lessonValue` |
| **Private** | Biến được đánh dấu để các scope con không tự truy cập qua phép tra cứu thông thường. | `$private:lessonValue` |

Một biến không có qualifier như `$lessonValue` được PowerShell tìm theo quy tắc scope. Khi **đọc**, lệnh có thể nhận giá trị từ scope cha. Khi **gán**, lệnh trong scope con thường tạo hoặc cập nhật tên ở **scope hiện tại**; việc đọc thấy biến cha không có nghĩa phép gán trần sẽ sửa biến cha.

### 8.1. Hàm đọc biến cha nhưng gán trong scope con

~~~powershell
$lessonValue = 'outer'

function Test-LocalScope {
    Write-Output "before=$lessonValue"
    $lessonValue = 'inner'
    Write-Output "inside=$lessonValue"
}

Test-LocalScope
Write-Output "after=$lessonValue"
~~~

Kết quả:

~~~text
before=outer
inside=inner
after=outer
~~~

Khi vào function, PowerShell tạo child scope. Dòng đọc đầu tìm được `$lessonValue` trong scope cha. Phép gán tạo/sửa tên ở scope của function, nên giá trị outer vẫn giữ nguyên sau khi function trở về.

### 8.2. Chỉ định scope để sửa biến chủ động

Trong một script `.ps1`, bạn có thể dùng `$script:...` để các function cùng script truy cập trạng thái chung:

~~~powershell
# Ví dụ nằm trong cùng một file .ps1
$script:attempts = 0

function Register-Attempt {
    $script:attempts += 1
}

Register-Attempt
Register-Attempt
Write-Output "attempts=$script:attempts"
~~~

Kết quả là `attempts=2`. Nếu chạy đoạn này ở prompt tương tác, scope script có thể tương ứng với scope global của phiên; trong module hoặc file .ps1, phạm vi có đặc điểm riêng. Hãy hiểu qualifier trong **ngữ cảnh thực thi** chứ không suy từ tên biến.

`$global:...` cho phép tác động đến scope global của phiên, nhưng nên hạn chế vì có thể tạo phụ thuộc khó kiểm tra hoặc làm ảnh hưởng các lệnh khác. Với function dùng lại được, ưu tiên tham số đầu vào và giá trị trả về.

### 8.3. Private không phải kho bí mật

~~~powershell
function Test-Private {
    $private:internalNote = 'demo'
    Write-Output $internalNote
}

Test-Private
~~~

`$private:...` giúp giới hạn tra cứu từ child scope theo ngữ nghĩa PowerShell; **không** mã hóa hay bảo vệ giá trị khỏi tiến trình đang chạy hoặc người có quyền kiểm soát phiên. Không dựa vào Private, local scope hoặc environment variable để lưu mật khẩu lâu dài.

### 8.4. Xem biến theo scope

~~~powershell
Get-Variable -Name lessonValue -ErrorAction SilentlyContinue
Get-Variable -Scope Local -ErrorAction SilentlyContinue |
    Select-Object -First 5 -Property Name, Value
~~~

`Get-Variable` dành cho biến PowerShell; biến môi trường được truy cập theo provider `Env:` / cú pháp `$env:...`. Chúng không phải cùng một bảng biến.

## 9. PowerShell: script, call operator và dot-sourcing

Giả sử file `set-values.ps1` có nội dung:

~~~powershell
# set-values.ps1
$lessonValue = 'from-script'
~~~

Tại phiên PowerShell hiện tại:

~~~powershell
$lessonValue = 'caller'

& './set-values.ps1'
Write-Output "after call: $lessonValue"

. './set-values.ps1'
Write-Output "after dot-source: $lessonValue"
~~~

Kết quả dự kiến:

~~~text
after call: caller
after dot-source: from-script
~~~

- `&` là **call operator**. Với script, PowerShell thực thi trong child scope theo hành vi mặc định; phép gán biến thường của script không tự ghi ngược về scope caller.
- `.` là **dot-sourcing operator**. Nó thực thi nội dung script trong scope hiện tại nên các biến/function được tạo hoặc thay đổi có thể vẫn tồn tại ở caller.
- Dấu cách sau dấu chấm trong `. './set-values.ps1'` là cần thiết để phân biệt cách gọi dot-sourcing với tên đường dẫn.

Không đồng nhất việc thực thi file `.ps1` bằng `&` với việc khởi chạy **một process PowerShell mới**. Trong cách gọi bằng `&` từ cùng phiên, script thường chạy trong **cùng PowerShell process**, chỉ khác scope biến thường.

### 9.1. Script và function: biến đầu vào thay vì biến global

~~~powershell
function Get-DisplayName {
    param([string]$UserName)

    $result = "User: $UserName"
    return $result
}

$label = Get-DisplayName -UserName 'Lan Nguyen'
Write-Output $label
~~~

`$result` thuộc scope function và được trả thành **output**. Caller không cần đọc `$result` ở ngoài. Cách này giúp function có hợp đồng dữ liệu rõ ràng và ít phụ thuộc trạng thái ẩn.

Trong Bash, ý tưởng tương tự là nhận tham số vị trí và đưa dữ liệu qua stdout:

~~~bash
display_name() {
    local user_name=$1
    printf 'User: %s\n' "$user_name"
}

label=$(display_name 'Lan Nguyen')
printf '%s\n' "$label"
~~~

Lưu ý: stdout của Bash là luồng văn bản, còn PowerShell truyền **đối tượng** qua pipeline; cách xử lý output và thông báo lỗi cần theo hệ sinh thái shell tương ứng.

## 10. PowerShell: scope thông thường khác `$env:`

Đây là khác biệt dễ khiến người đã quen với Bash dự đoán sai:

~~~powershell
$lessonValue = 'parent'
$env:LESSON_MODE = 'parent-env'

& {
    $lessonValue = 'inside-block'
    $env:LESSON_MODE = 'inside-block-env'
    Write-Output "inside var=$lessonValue; env=$env:LESSON_MODE"
}

Write-Output "outside var=$lessonValue; env=$env:LESSON_MODE"
~~~

Kết quả thông dụng trong một phiên PowerShell:

~~~text
inside var=inside-block; env=inside-block-env
outside var=parent; env=inside-block-env
~~~

**Giải thích:** call operator trên script block ở ví dụ này chạy trong child scope, vì thế phép gán `$lessonValue` không sửa giá trị cha. Nhưng `$env:LESSON_MODE` là environment variable **cấp process**; cả hai scope cùng ở một process nên lệnh cập nhật environment có hiệu lực với những lệnh sau trong process ấy.

Điều này cũng đúng về nguyên tắc khi file `.ps1` chạy trong child scope của **cùng** PowerShell process: một phép gán `$env:LESSON_MODE` có thể vẫn thấy ở phiên gọi sau khi script kết thúc. Không suy ra từ phạm vi của `$lessonValue`.

### 10.1. PowerShell tạo process mới thì khác

Nếu khởi chạy `pwsh -NoProfile -Command ...` (PowerShell 7+) hoặc `powershell.exe -NoProfile -Command ...` (Windows PowerShell khi có sẵn), đó là **process mới**.

~~~powershell
# Ví dụ minh họa; chọn executable PowerShell có thật trên máy.
$env:LESSON_MODE = 'parent'
pwsh -NoProfile -Command '$env:LESSON_MODE = "child"; Write-Output "child=$env:LESSON_MODE"'
Write-Output "parent=$env:LESSON_MODE"
~~~

Kết quả khi máy có `pwsh`:

~~~text
child=child
parent=parent
~~~

Process con khởi đầu với environment được truyền từ parent, nhưng thay đổi của con không ghi ngược vào parent. Khi dùng Windows PowerShell 5.1 mà không có `pwsh`, thay tên executable phù hợp thay vì dán lệnh trên máy không có nó.

### 10.2. Các scope khác và môi trường

PowerShell còn có module scope, runspace, session từ xa và job. Không thể suy rằng một biến thường ở phiên A tự thấy được trong job hoặc phiên B. Dữ liệu cần truyền cho tác vụ riêng phải có cơ chế tường minh: tham số, environment ban đầu, file, pipeline, kênh giao tiếp hoặc serialization phù hợp.

## 11. Bảng đối chiếu hành vi Bash và PowerShell

| Tình huống | Bash | PowerShell |
|---|---|---|
| Gán biến trong phiên | `x=one`. | `$x = 'one'`. |
| Truyền giá trị cho chương trình con | `export X=one`. | `$env:X = 'one'`. |
| Đọc biến môi trường | `"$X"` khi đã đưa vào environment. | `$env:X` (khác với `$X`). |
| Hàm chỉ đọc biến cha | Thấy theo cách phân giải tên của Bash; local có dynamic scoping. | Thường tìm từ scope hiện tại lên scope cha. |
| Hàm gán tên biến đã có bên ngoài | Có thể sửa biến ngoài nếu không khai báo `local`. | Thường gán trong scope hàm, không sửa biến cha. |
| Giữ biến chỉ trong hàm | `local x=one`. | Mặc định gán `$x = 'one'` ở scope hàm; có `$local:x`. |
| Script chạy bằng process mới | `bash file.sh`. | `pwsh -File file.ps1` hoặc executable tương ứng. |
| Script trong cùng process nhưng scope riêng | Không giống cách gọi script thông thường của Bash; function là ngữ cảnh hữu ích để so sánh. | `& './file.ps1'`. |
| Nạp file vào scope hiện tại | `source file.sh` hoặc `. file.sh`. | `. './file.ps1'`. |
| Subshell/nhóm cách ly biến | `( commands )`. | Child scope của function/script block; **không** tự cách ly `$env:` trong cùng process. |
| Con sửa biến của cha | Không tự động. | Không nếu là **process khác**; scope con cùng process vẫn có thể ảnh hưởng `$env:`. |
| Thời gian tồn tại sau đóng terminal | Thay đổi trong phiên không tự ghi bền. | Thay đổi process environment không tự ghi bền. |

## 12. Bài thực hành Bash: tự dự đoán scope

**Chuẩn bị:** dùng Bash, chọn thư mục làm việc mà bạn có quyền ghi và chưa có thư mục tên `scope-lab`. Toàn bộ bài lab chạy trong subshell bao ngoài để không sửa biến hay CWD của terminal đang mở; bài tạo đúng một thư mục và một file script minh họa. Nếu một bước lỗi, kiểm tra vị trí trước khi làm tiếp.

~~~bash
(
    mkdir -- scope-lab || exit 1
    cd -- scope-lab || exit 1

    lesson_value='parent'
    export LESSON_ENV='parent-env'

    show_local() {
        local lesson_value='function-local'
        printf 'function=%s\n' "$lesson_value"
    }

    show_local
    printf 'after function=%s\n' "$lesson_value"

    (
        lesson_value='in-subshell'
        LESSON_ENV='subshell-env'
        printf 'subshell value=%s env=%s\n' "$lesson_value" "$LESSON_ENV"
    )
    printf 'after subshell value=%s env=%s\n' "$lesson_value" "$LESSON_ENV"

    cat > './helper.sh' <<'SH'
lesson_value='from-script'
export LESSON_ENV='script-env'
printf 'helper value=%s env=%s\n' "$lesson_value" "$LESSON_ENV"
SH

    bash ./helper.sh
    printf 'after bash value=%s env=%s\n' "$lesson_value" "$LESSON_ENV"

    . ./helper.sh
    printf 'after source value=%s env=%s\n' "$lesson_value" "$LESSON_ENV"
)
~~~

**Đáp án kỳ vọng:**

~~~text
function=function-local
after function=parent
subshell value=in-subshell env=subshell-env
after subshell value=parent env=parent-env
helper value=from-script env=script-env
after bash value=parent env=parent-env
helper value=from-script env=script-env
after source value=from-script env=script-env
~~~

Giải thích: `local` làm biến trong hàm không ghi đè biến ngoài; subshell thay đổi bản riêng; `bash ./helper.sh` tạo process khác; `. ./helper.sh` chạy trong shell hiện tại của lab. Lớp subshell ngoài cùng bảo vệ shell tương tác khỏi thay đổi từ bài thực hành.

### 12.1. Thử mở rộng: environment có thực sự được truyền?

Chạy trong một Bash mới hoặc subshell:

~~~bash
(
    lesson_private='only-here'
    export LESSON_PUBLIC='visible-to-child'
    bash -c 'printf "private=<%s> public=<%s>\n" "$lesson_private" "$LESSON_PUBLIC"'
)
~~~

Kết quả kỳ vọng:

~~~text
private=<> public=<visible-to-child>
~~~

Hãy tự giải thích vì sao shell con biết `LESSON_PUBLIC` nhưng không tự biết `lesson_private`.

## 13. Bài thực hành PowerShell: biến thường và environment

**Chuẩn bị:** mở PowerShell tại thư mục có quyền tạo file và chưa có thư mục `scope-lab`. Chạy bài này độc lập với lab Bash. Script `.ps1` yêu cầu môi trường cho phép thực thi script theo chính sách hiện có; nếu môi trường hạn chế, đọc code và dự đoán kết quả mà không tự ý thay đổi policy. Cặp `& { ... }` bên ngoài tạo scope thử nghiệm để biến thường của lab không thay đổi caller.

~~~powershell
& {
$previous = Get-Location
$hadEnvironmentValue = Test-Path -LiteralPath 'Env:LESSON_ENV'
$oldEnvironmentValue = $env:LESSON_ENV

try {
    New-Item -ItemType Directory -Path './scope-lab' -ErrorAction Stop | Out-Null
    Set-Location -LiteralPath './scope-lab' -ErrorAction Stop

    $lessonValue = 'parent'
    $env:LESSON_ENV = 'parent-env'

    function Test-FunctionScope {
        $lessonValue = 'function-local'
        Write-Output "function=$lessonValue"
    }

    Test-FunctionScope
    Write-Output "after function=$lessonValue"

    & {
        $lessonValue = 'script-block-local'
        $env:LESSON_ENV = 'block-env'
        Write-Output "block value=$lessonValue env=$env:LESSON_ENV"
    }
    Write-Output "after block value=$lessonValue env=$env:LESSON_ENV"

    $scriptBody = @'
$lessonValue = 'from-script'
$env:LESSON_ENV = 'script-env'
Write-Output "helper value=$lessonValue env=$env:LESSON_ENV"
'@
    Set-Content -LiteralPath './helper.ps1' -Value $scriptBody

    & './helper.ps1'
    Write-Output "after call value=$lessonValue env=$env:LESSON_ENV"

    . './helper.ps1'
    Write-Output "after dot-source value=$lessonValue env=$env:LESSON_ENV"
}
finally {
    Set-Location -LiteralPath $previous.Path
    if ($hadEnvironmentValue) {
        $env:LESSON_ENV = $oldEnvironmentValue
    }
    else {
        Remove-Item -LiteralPath 'Env:LESSON_ENV' -ErrorAction SilentlyContinue
    }
    Remove-Item Function:Test-FunctionScope -ErrorAction SilentlyContinue
}
}
~~~

**Đáp án kỳ vọng khi chạy trong một phiên PowerShell và file script được phép chạy:**

~~~text
function=function-local
after function=parent
block value=script-block-local env=block-env
after block value=parent env=block-env
helper value=from-script env=script-env
after call value=parent env=script-env
helper value=from-script env=script-env
after dot-source value=from-script env=script-env
~~~

**Đọc kết quả theo ranh giới:**

- Hàm và script block gọi bằng `&` có child scope; phép gán `$lessonValue` không ghi đè giá trị outer.
- Phép gán `$env:LESSON_ENV` trong script block và file `.ps1` sửa environment của **cùng process** nên vẫn thấy khi code trở về caller.
- `& './helper.ps1'` chạy script theo child scope; `. './helper.ps1'` chạy trong scope hiện tại nên có thể sửa `$lessonValue`.
- Khối `finally` khôi phục CWD và giá trị environment ban đầu, đồng thời bỏ function lab; scope `& { ... }` bên ngoài bảo vệ biến thường của caller. File ví dụ vẫn nằm trong thư mục lab để bạn có thể kiểm tra; nếu không cần, hãy xác nhận tên/đường dẫn trước khi dọn dẹp.

**Giới hạn của lab:** dot-sourcing trong thử nghiệm làm thay đổi `$lessonValue` của **scope lab**, minh họa tác động mà không đổi tên đó ở scope caller. Environment của process vẫn được dùng chung khi lab chạy và được khôi phục trong `finally`. Nếu cần cách ly hoàn toàn khỏi các thay đổi process hoặc chạy mã không tin cậy, hãy sử dụng **một tiến trình PowerShell riêng** và chỉ chạy mã bạn đã xem xét.

## 14. Lỗi thường gặp khi thiết kế hoặc gỡ lỗi

### 14.1. “Đã gán biến rồi mà `bash -c` không thấy”

Kiểm tra biến có được export chưa. `name=value` trong Bash chỉ tạo biến shell; `export name` hoặc `export name=value` mới đánh dấu cho environment của lệnh con. Cũng cần kiểm tra quoting để tránh mở rộng biến ở shell cha thay vì shell con.

### 14.2. “Hàm Bash làm đổi dữ liệu của caller”

Xem function có quên khai báo `local` cho biến tạm không. Tránh các tên chung như `result`, `status` hoặc `path` ở phạm vi toàn cục nếu function được dùng ở nhiều nơi. Với biến cần chia sẻ, hãy xác định rõ chủ sở hữu và hợp đồng sửa đổi.

### 14.3. “Function PowerShell gán biến nhưng caller vẫn thấy giá trị cũ”

Theo quy tắc scope thông thường, gán `$value` trong function sửa biến local của function. Nếu thực sự muốn chia sẻ kết quả, **trả giá trị** hoặc dùng đối tượng kết quả. Chỉ dùng `$script:...` hoặc `$global:...` khi đó là lựa chọn thiết kế có chủ đích.

### 14.4. “Chạy file cấu hình không có tác dụng”

Trong Bash, `bash config.sh` chạy trong process khác; muốn thay đổi phiên hiện tại cần `source config.sh`. Trong PowerShell, `& './config.ps1'` dùng child scope cho biến thường; muốn file cập nhật scope caller dùng `. './config.ps1'`. Chỉ nạp file tin cậy vì mã có thể thay đổi nhiều trạng thái của phiên.

### 14.5. “Script PowerShell gọi bằng `&` vẫn đổi biến môi trường”

Điều này có thể xảy ra vì `& './script.ps1'` tạo **scope con trong cùng process**. `$env:NAME` thuộc environment của process, không bị cô lập bởi child scope. Nếu cần cô lập cả environment, chạy một process PowerShell khác hoặc lưu/khôi phục giá trị quanh đoạn code.

### 14.6. “Truyền biến cho tác vụ nền hoặc CI không giống terminal”

Process mới, job, container, CI runner hoặc phiên remote có thể có environment được cấu hình riêng. Biến đặt trong terminal cá nhân không tự xuất hiện ở mọi môi trường khác. Định nghĩa input qua tham số, biến môi trường do hệ thống chạy cung cấp, file cấu hình hoặc secret manager phù hợp.

### 14.7. “Biến local/private đồng nghĩa với an toàn để chứa mật khẩu”

Không. Scope và lifetime chỉ kiểm soát cách truy cập tên trong chương trình; chúng không bảo đảm bí mật khỏi log, process inspection, crash dump hoặc quyền truy cập hệ thống. Tránh in toàn bộ environment hoặc ghi giá trị nhạy cảm vào log. Dùng cơ chế quản lý bí mật theo môi trường triển khai.

### 14.8. “Đổi tên biến môi trường trong terminal là thay cấu hình PATH vĩnh viễn”

Trong Bash, `export PATH=...` thay đổi PATH của shell và process con phù hợp. Trong PowerShell, `$env:PATH = ...` thay đổi environment của PowerShell process. Các thao tác này thường **không tự lưu bền cho mọi terminal hoặc hệ thống**. Nếu cần cấu hình dài hạn, phải xét startup/profile, shell, hệ điều hành và quyền, và không tự ý đưa thư mục không đáng tin vào đầu PATH.

## 15. Checklist chọn phạm vi trước khi viết script

| Khi cần… | Cách thiết kế dễ kiểm tra |
|---|---|
| Biến tạm trong function Bash | Dùng `local`, đặt tên rõ và truyền tham số. |
| Kết quả từ function Bash | In dữ liệu ra stdout nếu phù hợp, hoặc trả trạng thái qua exit code; tránh sửa biến global ẩn. |
| Kết quả từ function PowerShell | Trả object/value qua output, nhận input qua tham số. |
| Chia sẻ trạng thái giữa các function cùng script PowerShell | Dùng `$script:...` có chủ đích và mô tả nơi thay đổi. |
| Cung cấp cấu hình cho process con | Bash: `export`; PowerShell: `$env:...` hoặc tham số tiến trình. |
| Chạy script không ảnh hưởng biến caller | Bash: chạy trong process riêng; PowerShell: xem rõ ranh giới child scope và environment. |
| Nạp cấu hình vào chính phiên hiện tại | Bash: `source`; PowerShell: dot-sourcing, chỉ từ file đáng tin. |
| Cô lập hoàn toàn thay đổi environment | Dùng process riêng và cơ chế truyền input rõ ràng. |
| Chạy script trong nhiều môi trường | Khai báo tham số cần thiết, kiểm tra sự hiện diện của env/command/PATH, xử lý thiếu cấu hình rõ ràng. |
| Kiểm soát lỗi tự động hóa | Kiểm tra trạng thái/ngoại lệ ở nơi chúng phát sinh; không dùng biến scope toàn cục làm kênh báo lỗi duy nhất. |

### 15.1. Câu hỏi tự kiểm tra

1. Trong Bash, `x=1` và `export x=1` khác nhau thế nào khi gọi `bash -c`?
2. Vì sao function Bash thay đổi một biến global nếu không khai báo `local`?
3. `local` của Bash có thể được function lồng trong chuỗi gọi đọc thấy không?
4. Kết quả của `x=outer; ( x=inner ); printf '%s\n' "$x"` trong Bash là gì?
5. Vì sao phép gán trong `$(...)` thường không làm đổi biến của shell cha?
6. Khi nào Bash `while` trong pipeline có thể khiến biến thay đổi bên trong không còn ở caller?
7. `bash setup.sh` và `source setup.sh` khác nhau thế nào?
8. Trong PowerShell, function đọc được biến ở scope cha; khi gán tên không có qualifier, nó thường sửa scope nào?
9. `$script:count` giải quyết nhu cầu gì trong một file PowerShell script?
10. PowerShell `& './setup.ps1'` có luôn tạo process mới không?
11. Vì sao `$env:MODE` có thể vẫn thay đổi sau khi script PowerShell chạy bằng `&`?
12. Nếu process con đổi `$env:MODE`, process cha có tự nhận thay đổi không?
13. Muốn function chia sẻ kết quả với caller mà không sửa global, bạn ưu tiên cách nào trong mỗi shell?
14. Vì sao scope local/private không thay thế được việc quản lý secret?

### 15.2. Đáp án ngắn

1. `export` đưa biến vào environment truyền cho process con; phép gán thường không tự làm vậy.
2. Vì function Bash mặc định có thể tham chiếu và gán vào biến đang thấy ở scope ngoài.
3. Có, Bash có dynamic scoping cho local theo chuỗi lời gọi đang hoạt động.
4. `outer`; thay đổi trong subshell không quay lại shell cha.
5. Command substitution thường chạy trong môi trường subshell, đưa stdout ra ngoài chứ không trả phép gán.
6. Nhiều cấu hình Bash chạy thành phần pipeline trong subshell; có ngoại lệ như `lastpipe`.
7. Chạy process riêng so với thực thi trong shell hiện tại.
8. Thường là scope function đang chạy.
9. Chia sẻ/cập nhật trạng thái thuộc scope script giữa những function có liên quan.
10. Không; script gọi bằng `&` thường chạy trong child scope của cùng process PowerShell.
11. Vì `$env:` sửa environment thuộc process mà hai scope đang dùng chung.
12. Không tự động; environment của process con và cha không đồng bộ ngược.
13. Bash: tham số + stdout/exit status; PowerShell: tham số + output object/value.
14. Vì scope không mã hóa, che giấu an toàn hoặc quản lý vòng đời bí mật trong hệ thống.

**Tiêu chí đạt:** tự dự đoán và giải thích đúng các thay đổi trước/sau function, script chạy trực tiếp, source/dot-source và process con; phân biệt được biến thường với environment; chạy được lab trên dữ liệu mẫu; xác định biến nào thuộc caller, scope con hoặc process con. Khi làm chủ những ranh giới này, bạn có thể học tiếp về PATH, profile, script tự động, job và tiến trình mà không nhầm lẫn biến mất, biến bị ghi đè hay cấu hình không được kế thừa.
