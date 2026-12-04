# Lệnh đơn, nhóm lệnh và danh sách lệnh

## 1. Vì sao cách ghép lệnh ảnh hưởng trực tiếp đến kết quả?

Một câu lệnh trong shell có thể trông rất đơn giản như `pwd`, nhưng một tác vụ thực tế thường gồm nhiều thao tác: kiểm tra điều kiện, chọn thư mục, gọi chương trình, ghi kết quả và xử lý lỗi. Khi ghép chúng bằng `;`, `&&`, `||`, `|` hoặc dấu ngoặc, **shell quyết định thao tác nào chạy, chạy trong ngữ cảnh nào và trạng thái nào được dùng để tiếp tục**.

Xét ba ví dụ Bash:

```bash
false; printf 'Van chay\n'
false && printf 'Khong chay\n'
false || printf 'Chay khi that bai\n'
```

Chúng đều có lệnh `false` (lệnh trả mã thoát 1), nhưng khác hoàn toàn ở cách chọn lệnh tiếp theo. Đây là kiến thức cơ sở của chương **Thực thi lệnh** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, giúp xây dựng script Bash/PowerShell có luồng điều khiển dễ dự đoán, kiểm tra lỗi chính xác và tự động hóa an toàn.

Trong bài, cần phân biệt:

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Lệnh đơn (simple command)** | Một đơn vị lệnh với tên lệnh, đối số, phép gán và/hoặc chuyển hướng theo cú pháp shell. |
| **Danh sách lệnh (command list)** | Các lệnh hoặc pipeline được nối theo thứ tự, bằng dấu phân cách hay toán tử điều kiện. |
| **Nhóm lệnh (command group)** | Gom nhiều lệnh thành một đơn vị để điều khiển thứ tự, áp dụng chuyển hướng hoặc xác định phạm vi thực thi. |
| **Pipeline** | Nối đầu ra của một lệnh/nhóm với đầu vào của lệnh/nhóm khác; khác với chỉ thực thi liên tiếp. |

Các cơ chế này không hoàn toàn giống nhau giữa Bash và PowerShell. Luôn xác định **shell đích và phiên bản** trước khi sao chép cú pháp từ một môi trường sang môi trường khác.

## 2. Lệnh đơn: shell phân tích và thực thi một đơn vị lệnh

### 2.1. Cấu trúc của lệnh đơn trong Bash

Một lệnh đơn Bash thường gồm **tên lệnh**, **đối số** và có thể có **phép gán biến** hoặc **chuyển hướng luồng**:

```bash
printf 'Xin chao, %s\n' 'Lan'
APP_MODE=dev printenv APP_MODE
printf 'Noi dung\n' > output.txt
```

Trong ví dụ:

- `printf`, `printenv` là tên lệnh; các chuỗi phía sau là đối số. Cách quoting quyết định phần nào là **một đối số**, ngay cả khi bên trong có dấu cách.
- `APP_MODE=dev` đặt giá trị môi trường cho lần gọi `printenv` trong ví dụ; không tương đương với việc export biến vĩnh viễn trong phiên.
- `> output.txt` yêu cầu shell chuyển stdout sang tệp. Quyền ghi tệp và thư mục đích vẫn được hệ điều hành kiểm tra; khi chạy, lệnh có thể tạo hoặc ghi đè tệp.

Shell thực hiện các bước phân tích, mở rộng, chọn lệnh và thiết lập chuyển hướng theo quy tắc cụ thể. Ví dụ `"hello world"` là một đối số trong Bash, trong khi `hello world` là hai từ đối số. Quoting không đơn thuần mang tính trình bày; nó bảo vệ dữ liệu khỏi bị tách từ hoặc mở rộng ký tự không mong muốn.

Lệnh có thể là **builtin** (ví dụ `cd`, `printf`), hàm shell hoặc chương trình bên ngoài (ví dụ `git`, `find`). Một lệnh builtin thường thay đổi hoặc đọc trạng thái của shell hiện tại; chương trình bên ngoài thường được thực thi trong tiến trình mới với môi trường ban đầu được kế thừa.

```bash
type cd
type printf
command -v git
```

Một dòng cũng có thể chỉ chứa phép gán hoặc chuyển hướng theo cú pháp Bash; vì vậy không nên định nghĩa “lệnh đơn” cứng nhắc là luôn có đúng một tên chương trình. Một pipeline có thể gồm nhiều lệnh đơn, và một dòng văn bản có thể chứa nhiều đơn vị lệnh.

### 2.2. Trạng thái thực thi của lệnh

Trên Bash, trạng thái kết thúc được lấy bằng `$?` ngay sau lệnh vừa chạy:

```bash
false
result=$?
printf 'Ma thoat: %s\n' "$result"
# Ma thoat: 1
```

Theo quy ước phổ biến, mã `0` là thành công; mã khác `0` cần được hiểu theo tài liệu của lệnh. Quan trọng: **mỗi lệnh mới có thể làm thay đổi `$?`**. Nếu muốn ghi nhận lỗi, hãy lưu trạng thái ngay như ví dụ.

```bash
false
printf 'Lenh printf nay thanh cong\n'
printf 'Ma thoat hien tai: %s\n' "$?"
# Thong thuong la 0, vi lenh gan nhat la printf
```

Điểm này sẽ quyết định cách `&&` và `||` vận hành.

## 3. Danh sách lệnh: thực hiện lần lượt hay theo điều kiện

### 3.1. Dấu chấm phẩy và xuống dòng

Trong Bash, `;` phân tách các lệnh được thực thi tuần tự theo thứ tự đã viết. Dấu xuống dòng cũng thường kết thúc một lệnh trong những vị trí cú pháp thích hợp:

```bash
printf 'Buoc A\n'; printf 'Buoc B\n'

printf 'Buoc A\n'
printf 'Buoc B\n'
```

Hai cách trên cho cùng thứ tự in. Dấu `;` **không có cơ chế tự dừng khi lệnh trước thất bại**:

```bash
false; printf 'Buoc sau van thuc thi\n'
```

Trong danh sách `lệnh_1; lệnh_2`, trạng thái của **danh sách hoàn tất** thường là trạng thái của lệnh cuối được thực thi. Nếu trước đó có lỗi nhưng lệnh cuối thành công, việc chỉ nhìn trạng thái cuối có thể bỏ sót lỗi.

Không nên đọc `;` là “khi thành công mới làm tiếp”; nó chỉ là dấu tách các đơn vị thực thi.

### 3.2. `&&`: chỉ tiếp tục nếu phần trước thành công

Trong Bash, `lệnh_A && lệnh_B` chỉ chạy B khi A trả mã thoát `0`:

```bash
true && printf 'Duoc thuc thi\n'
false && printf 'Khong duoc thuc thi\n'
```

Ví dụ kiểm tra tệp:

```bash
test -f ./config.yml && printf 'Tim thay config.yml\n'
```

Nếu tệp không tồn tại, `test -f` trả mã khác 0 nên phần in thông báo bị bỏ qua. Trong Bash, `test`/`[ ... ]`/`[[ ... ]]` là cách thông dụng để biến một phép kiểm tra thành trạng thái thành công/thất bại.

**Giới hạn:** `&&` thể hiện điều kiện trên **mã thoát**, chứ không tự hiểu kết quả dạng văn bản hay một giá trị Boolean mà chương trình in ra.

### 3.3. `||`: chỉ tiếp tục nếu phần trước thất bại

Trong Bash, `lệnh_A || lệnh_B` chỉ chạy B khi A trả trạng thái khác `0`:

```bash
false || printf 'Thuc hien phuong an du phong\n'
true  || printf 'Khong thuc hien\n'
```

Cú pháp này thường dùng để báo lỗi hoặc xử lý tình huống thiếu điều kiện:

```bash
test -r ./config.yml || printf 'Khong doc duoc config.yml\n' >&2
```

Ở ví dụ này, nhánh sau `||` **chỉ in cảnh báo**. Vì `printf` có thể thành công, trạng thái cuối của danh sách có thể là `0` mặc dù kiểm tra tệp thất bại. Để script báo lỗi thực sự, cần thoát rõ ràng khi thích hợp:

```bash
test -r ./config.yml || {
    printf 'Khong doc duoc config.yml\n' >&2
    exit 1
}
```

Trong một script Bash độc lập, `exit 1` kết thúc phiên script với mã lỗi; nếu nhập trực tiếp khối này trong terminal tương tác, `exit` sẽ kết thúc shell đang dùng. Vì vậy, hãy thực hành mã có `exit` bên trong script hoặc một shell thử nghiệm riêng.

### 3.4. Kết hợp nhiều toán tử điều kiện

```bash
true  && printf 'A\n' && printf 'B\n'
false || printf 'Du phong 1\n' || printf 'Du phong 2\n'
```

Đối với Bash, `&&` và `||` có **cùng mức ưu tiên** và được kết hợp từ trái sang phải:

```bash
true || printf 'Bo qua\n' && printf 'Van chay\n'
```

Bash diễn giải gần với `(true || printf 'Bo qua\n') && printf 'Van chay\n'`. Vì vế `true || ...` thành công, lệnh cuối vẫn chạy. Người đọc quen tư duy “AND luôn ưu tiên hơn OR” trong ngôn ngữ lập trình khác có thể dự đoán sai.

Một bẫy quen thuộc:

```bash
test -f ./config.yml && grep 'enabled' ./config.yml || printf 'Khong dat\n'
```

Thông báo `Khong dat` xuất hiện nếu **không có tệp** hoặc `grep` không tìm thấy nội dung. Nếu hai trường hợp cần xử lý khác nhau, hãy dùng `if` tường minh:

```bash
if test -f ./config.yml; then
    if grep -q 'enabled' ./config.yml; then
        printf 'Co cau hinh enabled\n'
    else
        printf 'Khong tim thay enabled\n'
    fi
else
    printf 'Chua co config.yml\n'
fi
```

Lệnh `grep -q` chỉ kiểm tra có dòng phù hợp và không cần xuất nội dung khớp. Khi xử lý dữ liệu bất kỳ, trạng thái khác 0 có thể là “không khớp” hoặc lỗi khác; xem tài liệu mã thoát của chương trình nếu cần phân biệt.

## 4. Nhóm lệnh trong Bash: hai cú pháp rất khác nhau

Bash có hai cách nhóm lệnh phổ biến:

| Cú pháp | Cách chạy trong Bash | Tác động đến trạng thái shell gọi |
| --- | --- | --- |
| `( lệnh_1; lệnh_2 )` | Thực thi trong **môi trường subshell**. | Thay đổi biến, CWD, tùy chọn shell trong nhóm không quay về shell ngoài. |
| `{ lệnh_1; lệnh_2; }` | Thực thi như **brace group** trong ngữ cảnh shell hiện tại ở trường hợp thông thường. | Thay đổi có thể tồn tại sau khi nhóm kết thúc. |

Cả hai cấu trúc gom nhiều lệnh thành **một đơn vị cú pháp**, có thể đặt sau `&&`, `||` hoặc áp dụng chuyển hướng vào/ra lên cả nhóm. Tuy nhiên, phạm vi thực thi khác nhau là điểm quyết định.

### 4.1. Dấu ngoặc tròn `( ... )`: subshell

```bash
CURRENT_LABEL=before
(
    CURRENT_LABEL=inside
    cd /
    printf 'Trong subshell: %s, %s\n' "$CURRENT_LABEL" "$PWD"
)
printf 'Ngoai subshell: %s, %s\n' "$CURRENT_LABEL" "$PWD"
```

Bên trong nhóm, biến `CURRENT_LABEL` thành `inside` và CWD chuyển đến `/`. Bên ngoài, biến vẫn là `before` và CWD vẫn như ban đầu. Bash thực hiện khối trong môi trường subshell, nên đây là cách hữu ích để cô lập thay đổi thư mục hoặc tùy chọn mà không cần khôi phục từng giá trị thủ công.

```bash
( cd /tmp && pwd )
pwd
```

Ví dụ này giả định hệ Unix có `/tmp`. Dấu ngoặc tròn trong Bash không phải cú pháp gọi hàm mà ở đây biểu thị môi trường subshell cho danh sách lệnh.

### 4.2. Dấu ngoặc nhọn `{ ...; }`: brace group

```bash
CURRENT_LABEL=before
{
    CURRENT_LABEL=inside
    printf 'Trong nhom: %s\n' "$CURRENT_LABEL"
}
printf 'Sau nhom: %s\n' "$CURRENT_LABEL"
# Sau nhom: inside
```

Với `{ ...; }` trên cùng một dòng, cần **khoảng trắng** để Bash nhận diện dấu ngoặc nhọn như từ khóa, và cần dấu `;` hoặc xuống dòng trước `}`:

```bash
{ printf 'A\n'; printf 'B\n'; }
```

Cú pháp như `{printf 'A\n';}` không tương đương và có thể gây lỗi phân tích. Dấu `{ }` để nhóm lệnh cũng khác **brace expansion** như `file-{a,b}.txt`: hai cơ chế có mục đích riêng.

**Ngoại lệ quan trọng:** khi brace group được đặt trong pipeline, chạy nền hoặc ngữ cảnh vốn tạo subshell, thay đổi bên trong có thể không còn tác động tới shell ban đầu. Vì vậy “dấu nhọn luôn sửa biến của shell cha” là một khái quát sai; phải xét cả ngữ cảnh bên ngoài nhóm.

### 4.3. Ghép nhóm với chuyển hướng và toán tử điều kiện

Chuyển hướng đặt **sau nhóm** áp dụng cho đầu ra của cả nhóm:

```bash
{
    printf 'Bat dau\n'
    printf 'Hoan thanh\n'
} > ./execution.log
```

Lệnh trên tạo hoặc ghi đè `execution.log` ở CWD. Muốn giữ riêng lỗi:

```bash
{
    printf 'Thong tin\n'
    printf 'Loi mo phong\n' >&2
} > ./stdout.log 2> ./stderr.log
```

Có thể nhóm nhiều bước dưới một điều kiện:

```bash
test -r ./config.yml && {
    printf 'Co the doc cau hinh\n'
    printf 'Tiep tuc buoc tiep theo\n'
}
```

Trạng thái của nhóm thường là trạng thái của **lệnh cuối thực sự chạy** bên trong nhóm. Nếu một lệnh giữa nhóm thất bại nhưng nhóm vẫn tiếp tục chạy một lệnh thành công, trạng thái nhóm có thể là thành công; không nên dùng nhóm như một cơ chế tự xử lý lỗi.

### 4.4. Khi nào chọn loại nhóm nào?

- Dùng `( ... )` khi muốn chạy chuỗi thao tác với CWD, biến hoặc tùy chọn tạm thời rồi tự trở về ngữ cảnh bên ngoài.
- Dùng `{ ...; }` khi muốn ghép nhiều lệnh thành một nhánh điều kiện, áp dụng chung redirection hoặc cố ý cập nhật trạng thái của shell hiện tại.
- Dùng `if ...; then ...; fi` hay hàm có tên khi logic có nhiều nhánh hoặc cần giải thích rõ lỗi. Những cú pháp này dễ đọc hơn các chuỗi `&&`/`||` quá dài.

## 5. Danh sách lệnh khác pipeline như thế nào?

Danh sách `A; B` chạy các lệnh theo thứ tự, còn pipeline `A | B` nối dòng dữ liệu giữa chúng:

```bash
printf 'z\na\n' | sort
```

`sort` nhận stdout của `printf` làm stdin, nên kết quả là thứ tự `a` rồi `z`. Đây là **pipeline**, không phải hai lệnh độc lập cùng in ra terminal. Một nhánh của pipeline có thể là nhóm lệnh:

```bash
{ printf 'bananas\n'; printf 'apples\n'; } | sort
```

Với Bash, trạng thái mặc định của pipeline là trạng thái của **lệnh cuối**; một lỗi ở bước trước có thể bị bỏ qua khi chỉ kiểm tra `$?`:

```bash
set +o pipefail
false | cat
printf 'Khong pipefail: %s\n' "$?"
# Thong thuong: 0

set -o pipefail
false | cat
printf 'Co pipefail: %s\n' "$?"
# 1
```

`pipefail` là tùy chọn Bash làm pipeline trả trạng thái khác 0 của lệnh thất bại ngoài cùng bên phải (nếu có). Có thể quan sát trạng thái từng nhánh bằng mảng `PIPESTATUS` ngay sau pipeline, trước khi chạy lệnh khác:

```bash
false | true
statuses=( "${PIPESTATUS[@]}" )
printf 'Ma thoat moi nhanh: %s\n' "${statuses[*]}"
```

Ở đây `statuses` lưu kết quả trước khi lệnh `printf` làm thay đổi trạng thái được lưu bởi shell. Trong các pipeline Bash, nhiều nhánh thường chạy trong môi trường riêng; không nên dựa vào phép gán ở vế trái `|` để cập nhật biến của shell ngoài.

Ngoài `;`, `&&`, `||` và `|`, Bash còn có `&` để chạy **danh sách bất đồng bộ/chạy nền**, ví dụ:

```bash
sleep 1 &
background_pid=$!
wait "$background_pid"
```

Dấu `&` ở đây là cách điều phối tiến trình, không phải toán tử rẽ nhánh thành công/thất bại. Một danh sách chạy nền có thể có vòng đời và luồng vào/ra riêng; dùng `wait` khi công việc phía sau phụ thuộc vào kết quả của nó.

## 6. PowerShell: danh sách lệnh và nhóm mã có quy tắc riêng

PowerShell hỗ trợ viết nhiều câu lệnh trong một tệp `.ps1` hoặc tại prompt, nhưng khác Bash về **pipeline đối tượng**, **phạm vi biến** và cách diễn giải dấu ngoặc. Ngoài ra, cú pháp của **Windows PowerShell 5.1** và **PowerShell 7+** không hoàn toàn giống nhau.

### 6.1. Dấu chấm phẩy và xuống dòng trong PowerShell

Trong cả Windows PowerShell 5.1 lẫn PowerShell 7+, `;` hoặc xuống dòng có thể phân tách nhiều câu lệnh:

```powershell
Write-Output 'Buoc A'; Write-Output 'Buoc B'

Write-Output 'Buoc A'
Write-Output 'Buoc B'
```

Lệnh sau vẫn được thực thi khi lệnh trước có **lỗi không kết thúc** (*non-terminating error*) trong các điều kiện thông thường. Muốn thao tác phải dừng hoặc bắt lỗi, cần đặt quy tắc lỗi rõ ràng, ví dụ `-ErrorAction Stop` và `try/catch`.

### 6.2. `&&` và `||` chỉ có trong PowerShell 7 trở lên

**Pipeline chain operators** `&&` và `||` được giới thiệu từ PowerShell 7. Windows PowerShell 5.1 không hỗ trợ cú pháp này.

```powershell
# PowerShell 7+
Get-Item -LiteralPath './config.json' && 'Doc buoc tiep theo'
Get-Item -LiteralPath './config.json' || 'Lenh truoc khong thanh cong'
```

Chúng xét **trạng thái thành công của pipeline trước đó**, có liên quan đến `$?`. Với lệnh native, `$LASTEXITCODE` ghi mã thoát số của chương trình native gần nhất; `$?` là Boolean thể hiện lệnh/pipeline vừa thực thi có thành công hay không. Với cmdlet, cần xem xét cơ chế lỗi của PowerShell và bản chất *non-terminating error*.

Một khác biệt rất dễ nhầm với Bash:

```powershell
# PowerShell 7+
Test-Path -LiteralPath './missing-file.txt' && 'Lenh Test-Path chay thanh cong'
```

`Test-Path` có thể **trả về dữ liệu Boolean `$false`** để báo rằng tệp không tồn tại, nhưng **cmdlet vẫn chạy thành công** nên nhánh `&&` vẫn có thể chạy. Nếu muốn rẽ nhánh theo giá trị Boolean, dùng `if`:

```powershell
if (Test-Path -LiteralPath './config.json') {
    'Tim thay config.json'
} else {
    'Chua co config.json'
}
```

Điều này đối lập với `test -f ./config.json` trong Bash, nơi điều kiện được biểu diễn bằng **mã thoát** chứ không phải đối tượng Boolean được in ra.

### 6.3. Script block `{ ... }`, toán tử gọi `&` và dot-sourcing

Trong PowerShell, `{ ... }` tạo một **script block**; nó có thể được gán vào biến, truyền cho lệnh khác hoặc gọi bằng toán tử `&`:

```powershell
$steps = {
    Write-Output 'Buoc 1'
    Write-Output 'Buoc 2'
}
& $steps
```

Script block **chưa chạy** khi chỉ được khai báo. `& $steps` mới gọi khối mã. Khi gọi bằng toán tử `&`, script block thực thi trong **scope con** của cùng tiến trình PowerShell trong trường hợp thông thường:

```powershell
$mode = 'before'
& {
    $mode = 'inside'
    Write-Output "Trong khoi: $mode"
}
Write-Output "Sau khoi: $mode"
# Sau khoi: before
```

Nếu cần thực thi script block trong **scope gọi**, PowerShell hỗ trợ dot-sourcing:

```powershell
$mode = 'before'
. {
    $mode = 'inside'
}
Write-Output "Sau dot-sourcing: $mode"
# Sau dot-sourcing: inside
```

**Phạm vi biến PowerShell khác ranh giới tiến trình.** Một script block gọi bằng `&` có thể sửa biến môi trường `$env:NAME` của tiến trình PowerShell hiện tại, dù biến PowerShell thông thường được tạo trong scope con không tự xuất hiện ở scope cha:

```powershell
& { $env:LESSON_MODE = 'demo' }
Write-Output $env:LESSON_MODE
Remove-Item Env:LESSON_MODE
```

Đây là khác biệt quan trọng so với subshell `( ... )` của Bash. Để tạo **tiến trình PowerShell riêng**, có thể gọi `pwsh -File ./script.ps1` trên máy có PowerShell 7 hoặc `powershell.exe -File .\script.ps1` trên Windows PowerShell.

### 6.4. Dấu ngoặc tròn `( ... )` không phải subshell trong PowerShell

Dấu `( ... )` trong PowerShell dùng để **nhóm biểu thức hoặc lệnh khi đánh giá giá trị**; không tự tạo môi trường subshell giống Bash:

```powershell
$value = (2 + 3) * 4
Write-Output $value
# 20

$mode = 'before'
($mode = 'inside') | Out-Null
Write-Output $mode
# inside
```

PowerShell còn có cú pháp `$( ... )` để **đánh giá biểu thức con** khi cần chèn kết quả vào chuỗi hoặc biểu thức lớn:

```powershell
$today = Get-Date
Write-Output "Ngay: $($today.ToString('yyyy-MM-dd'))"
```

Không được dịch trực tiếp các dấu `( )`, `{ }` giữa Bash và PowerShell chỉ vì hình thức tương tự. Chúng có mô hình thực thi và quy tắc scope khác nhau.

### 6.5. Gom đầu ra và xử lý lỗi trong PowerShell

PowerShell có các luồng riêng như Success, Error, Warning, Verbose và Debug. Có thể áp dụng chuyển hướng lên **toàn bộ script block được gọi**, ví dụ:

```powershell
& {
    Write-Output 'Bat dau'
    Write-Warning 'Can kiem tra'
} *> ./execution.log
```

Toán tử `*>` chuyển các luồng có thể chuyển hướng vào tệp. Khác Bash, pipeline giữa nhiều cmdlet PowerShell thường mang **đối tượng .NET** thay vì chỉ truyền văn bản:

```powershell
Get-Process | Where-Object { $_.CPU -gt 10 } |
    Select-Object ProcessName, CPU
```

Khi muốn xử lý lỗi chắc chắn trong Windows PowerShell 5.1 lẫn PowerShell 7+, dùng `try/catch` với `-ErrorAction Stop` nếu cmdlet có thể phát ra lỗi không kết thúc:

```powershell
try {
    $content = Get-Content -LiteralPath './config.json' -ErrorAction Stop
    Write-Output "Doc duoc $($content.Count) dong"
} catch {
    Write-Error "Khong doc duoc config.json: $($_.Exception.Message)"
}
```

Ví dụ này cần tệp `config.json` tại CWD. `catch` chỉ bắt được lỗi kết thúc; `-ErrorAction Stop` chuyển các lỗi hỗ trợ tham số này sang loại có thể bắt. Khi script cần báo lỗi cho hệ thống gọi, hãy chọn mã thoát hoặc cơ chế báo thất bại phù hợp, thay vì chỉ in một thông báo lỗi.

## 7. Bảng đối chiếu các cấu trúc hay gặp

| Mục đích | Bash | PowerShell |
| --- | --- | --- |
| Chạy các lệnh lần lượt | `A; B` hoặc xuống dòng | `A; B` hoặc xuống dòng |
| Chạy B khi A thành công | `A && B` | `A && B` từ PowerShell 7; bản 5.1 dùng `if` hoặc xử lý lỗi |
| Chạy B khi A thất bại | `A \|\| B` | `A \|\| B` từ PowerShell 7; bản 5.1 dùng `if`/`try-catch` |
| Nhóm và cô lập thay đổi biến/CWD | `( A; B )`: subshell | Không có phép tương đương trực tiếp từ `( )`; tạo scope/tiến trình phù hợp nhu cầu |
| Nhóm trong cùng shell/phạm vi gọi | `{ A; B; }` | Dot-source script block `. { A; B }` khi cần scope gọi |
| Gọi một nhóm chứa nhiều câu lệnh | `{ A; B; }` | `& { A; B }` (scope con) |
| Chuyển stdout cho một nhóm | `{ A; B; } > file` | `& { A; B } > file` |
| Nối dữ liệu qua pipeline | `A \| B`: thường là dòng byte/văn bản | `A \| B`: thường là đối tượng giữa cmdlet |
| Lấy trạng thái ngay sau lệnh | `$?` (mã thoát) | `$?` (Boolean); `$LASTEXITCODE` cho native |

Trong bảng, `A` và `B` là ký hiệu đại diện cho lệnh hợp lệ. Dấu `|` và `||` đều có ý nghĩa riêng; đừng nhầm **truyền dữ liệu** với **rẽ nhánh theo trạng thái**.

## 8. Ví dụ tích hợp: ghép lệnh để xử lý một tệp có kiểm soát

Yêu cầu: nếu tệp đầu vào đọc được, đếm số dòng và ghi kết quả vào `count.txt`; nếu thất bại, báo lỗi và kết thúc script với mã khác 0.

### 8.1. Script Bash

Lưu đoạn sau thành `count-lines.sh` và chạy `bash count-lines.sh` từ thư mục chứa tệp `input.txt`:

```bash
#!/usr/bin/env bash

input_file='./input.txt'
output_file='./count.txt'

if ! test -r "$input_file"; then
    printf 'Khong the doc: %s\n' "$input_file" >&2
    exit 2
fi

if {
    wc -l < "$input_file"
} > "$output_file"; then
    printf 'Da ghi ket qua vao: %s\n' "$output_file"
else
    printf 'Khong ghi duoc: %s\n' "$output_file" >&2
    exit 1
fi
```

Ở đây:

1. `test -r` kiểm tra trước xem tài nguyên có thể đọc; không thay thế việc xử lý lỗi đọc thực tế.
2. `!` đảo trạng thái kiểm tra trong điều kiện `if`.
3. Brace group gom thao tác đếm thành một đơn vị và chuyển stdout đến `count.txt`.
4. `if ...; then ...; else ...; fi` sử dụng trạng thái thực thi của nhóm để chọn nhánh; các lần `exit` diễn ra bên trong **script**.
5. Đường dẫn đầu vào/đầu ra được tính theo **thư mục làm việc hiện tại**, không tự theo thư mục chứa script.

Trong shell script, các thao tác với tệp có thể lỗi do quyền, tệp bị xóa giữa hai bước, thiết bị đầy hoặc nhiều nguyên nhân khác. Phép kiểm tra `-r` chỉ giúp thông báo sớm; nhánh lỗi sau thao tác ghi mới giúp phản ánh việc thực thi thực tế. Ngoài ra, `wc -l` đếm **ký tự xuống dòng**: nếu dòng cuối không có ký tự kết thúc dòng, kết quả có thể ít hơn số dòng văn bản mà người đọc đếm. Với yêu cầu đếm dòng chặt chẽ, cần xác định rõ cách xử lý dòng cuối và chọn công cụ phù hợp.

### 8.2. Script PowerShell tương đương

Lưu đoạn sau thành `count-lines.ps1`, chạy bằng PowerShell trong thư mục chứa `input.txt`:

```powershell
$inputFile = './input.txt'
$outputFile = './count.txt'

if (-not (Test-Path -LiteralPath $inputFile -PathType Leaf)) {
    Write-Error "Khong tim thay tep: $inputFile"
    exit 2
}

try {
    $lineCount = @(Get-Content -LiteralPath $inputFile -ErrorAction Stop).Count
    Set-Content -LiteralPath $outputFile -Value $lineCount -ErrorAction Stop
    Write-Output "Da ghi ket qua vao: $outputFile"
} catch {
    Write-Error "Khong xu ly duoc tep: $($_.Exception.Message)"
    exit 1
}
```

Ví dụ này dùng `if` và `try/catch` nên thích hợp cho cả Windows PowerShell 5.1 lẫn PowerShell 7+. Trong PowerShell, `Test-Path` trả Boolean, còn `Get-Content` và `Set-Content` có thể phát lỗi được xử lý bằng `-ErrorAction Stop`. Mục tiêu bài là minh họa cách ghép lệnh và kiểm soát lỗi; với tệp rất lớn hoặc định dạng đặc biệt, nên chọn công cụ đếm dòng phù hợp để tránh nạp toàn bộ nội dung vào bộ nhớ.

## 9. Lỗi thường gặp và cách tự kiểm tra

| Hiện tượng | Nguyên nhân phổ biến | Cách xử lý |
| --- | --- | --- |
| Lệnh sau `;` vẫn chạy dù bước trước lỗi | `;` chỉ phân tách lệnh | Dùng `&&`, `if` hoặc xử lý lỗi tường minh. |
| Nhánh `||` chạy ngoài dự kiến | Lệnh trước trả mã khác 0; hoặc `&&`/`||` được kết hợp trái sang phải | Kiểm tra trạng thái từng lệnh, nhóm rõ cú pháp hoặc chuyển sang `if`. |
| Thay đổi biến/CWD trong `( ... )` không còn sau nhóm | Bash thực thi nhóm trong môi trường subshell | Dùng brace group nếu muốn thay đổi phiên Bash hiện tại. |
| `{ ... }` báo lỗi cú pháp trên Bash | Thiếu khoảng trắng hoặc dấu `;`/xuống dòng trước `}` | Viết chuẩn `{ A; B; }`. |
| PowerShell 5.1 không nhận `&&`/`||` | Toán tử chain chỉ có từ PowerShell 7 | Dùng `if` hoặc `try/catch` trên 5.1. |
| `Test-Path ... && ...` vẫn chạy dù tệp không tồn tại | Cmdlet thành công khi trả dữ liệu `False` | Dùng `if (Test-Path ...)`. |
| `( ... )` trong PowerShell vẫn sửa biến bên ngoài | Ngoặc tròn PowerShell không tạo subshell | Dùng scope script block hoặc khởi chạy tiến trình riêng khi cần cô lập. |
| Pipeline báo thành công dù lệnh đầu lỗi | Bash mặc định lấy trạng thái lệnh cuối | Dùng `pipefail` hoặc kiểm tra trạng thái từng nhánh. |
| Script ghi sai tệp | Đường dẫn tương đối phụ thuộc CWD | In và xác nhận CWD, dùng đường dẫn được cấu hình rõ ràng. |

Khi điều tra, hãy xác nhận **shell và phiên bản**, chép lại **toàn bộ biểu thức ghép lệnh**, quan sát **stdout/stderr**, kiểm tra **mã thoát/trạng thái** và xác định **phạm vi mà biến hoặc CWD được sửa**. Chỉ nhìn dòng lệnh gây lỗi mà bỏ qua toán tử nối trước/sau có thể dẫn đến kết luận sai.

## 10. Bài tập tự kiểm tra

### Bài tập A: Lệnh nào thực sự chạy?

Dự đoán dòng được in khi chạy Bash:

```bash
false && printf 'A\n' || printf 'B\n'
true  || printf 'C\n' && printf 'D\n'
```

**Đáp án:** dòng `B` và `D`. Biểu thức đầu chạy nhánh dự phòng sau `||`. Biểu thức thứ hai xử lý từ trái sang phải: `true || printf C` trả trạng thái thành công, nên phần `&& printf D` chạy.

### Bài tập B: Thay đổi biến có tồn tại sau nhóm không?

```bash
answer=0
( answer=1 )
{ answer=2; }
printf '%s\n' "$answer"
```

**Đáp án:** `2`. Phép gán trong subshell không đổi `answer` của shell ngoài; brace group tiếp theo sửa biến trong shell hiện tại.

### Bài tập C: Hai câu lệnh PowerShell khác nhau ở đâu?

```powershell
$value = 0
& { $value = 1 }
Write-Output $value
. { $value = 2 }
Write-Output $value
```

**Đáp án:** `0` rồi `2`. Toán tử `&` gọi script block với scope con; dot-sourcing chạy trong scope gọi. Đây là mô hình **scope**, không đồng nghĩa tạo một tiến trình mới như Bash subshell.

### Bài tập D: Phát hiện sai lầm trong câu điều kiện

Một người viết PowerShell 7:

```powershell
Test-Path -LiteralPath './result.txt' && Write-Output 'Tep ton tai'
```

**Câu hỏi:** Có chắc thông báo chỉ xuất hiện khi tệp thực sự tồn tại không?

**Đáp án:** Không. `Test-Path` có thể chạy thành công và trả dữ liệu `$false`; chain operator xét trạng thái thực thi, không xét Boolean được trả về. Sửa bằng:

```powershell
if (Test-Path -LiteralPath './result.txt') {
    Write-Output 'Tep ton tai'
}
```

## 11. Nguyên tắc kết nối ba mức thực thi

Khi đọc một script, nên phân tích từ **trong ra ngoài**: lệnh đơn đang gọi chương trình nào và trả trạng thái gì; nhóm lệnh làm thay đổi phạm vi hoặc áp dụng chuyển hướng ra sao; danh sách lệnh quyết định có gọi tiếp bước sau hay không. Sau đó mới xem pipeline kết nối dữ liệu và cơ chế shell xử lý lỗi.

Với Bash, hãy nhớ `;` là chạy tiếp, `&&` là tiếp tục khi thành công, `||` là nhánh khi thất bại, `( ... )` là môi trường subshell, còn `{ ...; }` là nhóm lệnh trong ngữ cảnh hiện tại ở trường hợp thông thường. Với PowerShell, cần tách **giá trị Boolean của lệnh** khỏi **trạng thái thành công của pipeline**, phân biệt ngoặc tròn với script block, và kiểm tra phiên bản trước khi dùng `&&`/`||`. Làm rõ các ranh giới này giúp việc thực thi lệnh, xử lý luồng, kiểm tra mã thoát và viết script trở nên dự đoán được.
