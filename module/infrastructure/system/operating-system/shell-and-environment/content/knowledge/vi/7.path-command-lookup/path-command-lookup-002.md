# Thứ tự thư mục và cách chọn chương trình trùng tên

## 1. Tại sao PATH không chỉ là một danh sách đường dẫn?

Giả sử máy tính của bạn có hai chương trình cùng tên:

~~~text
/opt/app-v1/bin/report  → phiên bản 1
/opt/app-v2/bin/report  → phiên bản 2
~~~

Khi gõ <code>report</code>, shell phải quyết định **chương trình nào thực sự được thực thi**. Nếu cả hai thư mục đều nằm trong <code>PATH</code>, thứ tự tìm kiếm thường quyết định ứng viên được chọn. Tuy nhiên, shell còn có alias, hàm, lệnh tích hợp và những cơ chế tra cứu riêng; vì vậy không phải tên lệnh nào cũng được tìm bằng PATH.

Chương **PATH và tìm lệnh** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** giúp bạn làm chủ việc chọn chương trình trong Bash và PowerShell. Đây là nền tảng để xử lý lỗi “máy mình chạy được, CI không chạy”, cấu hình phiên bản công cụ, kiểm soát PATH, quoting, quyền thực thi và mã thoát trong các quy trình tự động hóa dễ kiểm tra.

Sau bài học, bạn có thể:

- Đọc PATH, giải thích thứ tự thư mục và dự đoán file ngoài được chọn khi trùng tên.
- Phân biệt PATH với cơ chế ưu tiên alias, function, builtin, cmdlet.
- Tìm ứng viên được shell nhận diện qua <code>type -a</code>, <code>command -v</code> và <code>Get-Command -All</code>.
- Xử lý đường dẫn trực tiếp, phần mở rộng, PATH trên Unix/Windows và PATHEXT trên Windows.
- Tạo hai chương trình cùng tên để kiểm chứng việc đảo thứ tự PATH.
- Nhận diện cache, môi trường khác nhau giữa terminal và CI, cùng rủi ro khi đặt thư mục không tin cậy lên đầu PATH.

## 2. PATH là gì và được duyệt theo thứ tự nào?

<code>PATH</code> là biến môi trường chứa **danh sách thư mục để tìm chương trình**. Khi một lệnh gọi tên chương trình ngoài mà không kèm đường dẫn, shell hoặc cơ chế gọi lệnh sẽ kiểm tra những thư mục phù hợp theo thứ tự được quy định.

Ví dụ trên Linux/macOS:

~~~text
PATH=/home/learner/bin:/usr/local/bin:/usr/bin:/bin
~~~

Thứ tự ưu tiên khi tìm một chương trình ngoài trong ví dụ này thường là:

1. <code>/home/learner/bin</code>
2. <code>/usr/local/bin</code>
3. <code>/usr/bin</code>
4. <code>/bin</code>

Nếu <code>report</code> là một file thực thi hợp lệ ở cả thư mục 1 và thư mục 3, ứng viên ở thư mục 1 thường được chọn. Việc tìm kiếm dừng tại ứng viên phù hợp đầu tiên theo quy tắc của shell. Một chương trình được chọn nhưng sau đó thất bại khi thực thi không nhất thiết khiến shell tự chạy phiên bản khác ở phía sau.

Trên Windows, PATH thường có dạng:

~~~text
PATH=C:\Tools\New;C:\Tools\Old;C:\Windows\System32
~~~

| Đặc điểm | Unix (Bash thông thường) | Windows (PowerShell) |
| --- | --- | --- |
| Tên biến | <code>PATH</code> | <code>PATH</code>, truy cập bằng <code>$env:PATH</code> |
| Dấu phân tách thư mục | Dấu hai chấm <code>:</code> | Dấu chấm phẩy <code>;</code> |
| Ví dụ thư mục | <code>/usr/local/bin</code> | <code>C:\Program Files\MyTool\bin</code> |
| Quy tắc so tên file phổ biến | Phân biệt hoa/thường | Thường không phân biệt hoa/thường trên hệ file Windows thông dụng |
| Chọn file ngoài | Theo quy tắc thực thi và PATH của Unix/Bash | Có thêm khác biệt về phần mở rộng và cơ chế Windows |
| Lệnh để xem mọi định nghĩa | <code>type -a ten_lenh</code> | <code>Get-Command ten_lenh -All</code> |

Trong Bash:

~~~bash
printf '%s\n' "$PATH"
printf '%s\n' "$PATH" | tr ':' '\n'
~~~

Lệnh thứ hai hiển thị từng thư mục trên một dòng; <code>tr</code> là tiện ích ngoài thường có trên Unix.

Trong PowerShell:

~~~powershell
$env:PATH
$env:PATH -split [IO.Path]::PathSeparator
~~~

Biểu thức <code>[IO.Path]::PathSeparator</code> giúp PowerShell chọn dấu phân tách phù hợp nền tảng đang chạy.

**Điểm cần nhớ:** PATH chứa *thư mục tìm chương trình*, không phải danh sách lệnh đã được cài. Có một thư mục trong PATH không đảm bảo file mong muốn tồn tại, có quyền chạy hoặc tương thích với hệ điều hành.

## 3. Cơ chế chọn chương trình trùng tên

Giả sử ba thư mục cùng chứa một file ngoài tên <code>backup</code>:

~~~text
/home/learner/tools/backup  → báo "CUSTOM"
/usr/local/bin/backup      → báo "LOCAL"
/usr/bin/backup            → báo "SYSTEM"
~~~

Nếu PATH là:

~~~text
/home/learner/tools:/usr/local/bin:/usr/bin
~~~

ứng viên được ưu tiên là <code>/home/learner/tools/backup</code>. Nếu đổi PATH thành:

~~~text
/usr/bin:/usr/local/bin:/home/learner/tools
~~~

ứng viên <code>/usr/bin/backup</code> được ưu tiên.

Nhưng kết luận này chỉ đúng **khi shell đang tìm một chương trình ngoài bằng tên trần**. Nếu <code>backup</code> đã là function, alias hoặc lệnh tích hợp được ưu tiên, thứ tự PATH chưa đủ để biết lệnh gì sẽ chạy.

~~~mermaid
flowchart TD
    A["Người dùng gọi backup"] --> B{"Đã ghi đường dẫn cụ thể?"}
    B -->|Có| C["Thực thi file theo đường dẫn đó"]
    B -->|Không| D{"Shell có alias/function/builtin/cmdlet ưu tiên?"}
    D -->|Có| E["Thực thi định nghĩa mà shell chọn"]
    D -->|Không| F["Tìm ứng viên ngoài theo PATH"]
    F --> G{"Có ứng viên phù hợp?"}
    G -->|Có| H["Chọn file và thử thực thi"]
    G -->|Không| I["Báo không tìm thấy lệnh"]
~~~

Sơ đồ mô tả quá trình ở mức khái niệm. Bash phân tích alias và từ khóa trong bước đọc cú pháp; PowerShell sử dụng thứ tự ưu tiên riêng; Windows còn có quy tắc về phần mở rộng.

## 4. Thứ tự ưu tiên trong Bash

Bash không luôn duyệt PATH ngay khi nhận tên lệnh. Những lớp ảnh hưởng đến lựa chọn gồm:

1. **Từ khóa và alias khi phân tích cú pháp.** Từ khóa như <code>if</code>, <code>for</code> là thành phần của ngôn ngữ. Alias được mở rộng trong các ngữ cảnh Bash cho phép.
2. **Shell function.** Một hàm được khai báo cùng tên thường có ưu tiên cao hơn builtin và file ngoài.
3. **Shell builtin.** Ví dụ <code>cd</code>, <code>printf</code>, <code>type</code>.
4. **Chương trình bên ngoài.** Bash dùng thông tin tra cứu đã ghi nhớ nếu phù hợp, hoặc duyệt PATH tìm file thực thi.

Đây là mô hình thực hành, không nên xem alias hoặc từ khóa như hai thư mục ảo trong PATH: chúng thuộc cơ chế phân tích câu lệnh.

### 4.1. Dùng type và command để biết Bash sẽ gọi gì

~~~bash
type printf
type -a printf
command -v printf
type -P printf
~~~

| Công cụ Bash | Ý nghĩa |
| --- | --- |
| <code>type ten_lenh</code> | Cho biết Bash nhận diện tên này là alias, function, builtin hay file |
| <code>type -a ten_lenh</code> | Hiển thị các định nghĩa hoặc đường dẫn được nhận diện cùng tên |
| <code>command -v ten_lenh</code> | Kiểm tra shell nhận diện lệnh nào theo ngữ nghĩa Bash |
| <code>type -P ten_lenh</code> | Tìm đường dẫn của chương trình ngoài theo PATH, thay vì trả về function/builtin |

Ví dụ, <code>printf</code> thường vừa có builtin Bash vừa có file như <code>/usr/bin/printf</code>. Gõ <code>printf</code> vẫn thường gọi builtin cho dù <code>/usr/bin</code> đứng đầu PATH.

Lệnh <code>command</code> trong Bash có thể bỏ qua shell function khi thực thi tên theo sau nó:

~~~bash
command printf '%s\n' 'Hello'
~~~

Nhưng <code>command</code> vẫn có thể dùng **builtin**; không suy ra rằng câu lệnh trên bắt buộc gọi một file ngoài. Nếu cần file cụ thể, hãy tìm và gọi bằng đường dẫn rõ ràng.

### 4.2. Kiểm tra function và alias

Ví dụ định nghĩa và xóa function thử nghiệm:

~~~bash
demo_name() {
  printf 'Toi la shell function\n'
}

demo_name
type demo_name
unset -f demo_name
~~~

Ví dụ alias trong Bash tương tác:

~~~bash
alias greet='printf "Hello from alias\n"'
type greet
greet
unalias greet
~~~

Alias thường hoạt động ở phiên tương tác. Bash không tương tác không mặc định mở rộng alias như phiên tương tác trừ khi cấu hình/ngữ cảnh cho phép. Vì thế, script tự động nên gọi lệnh thật hoặc hàm được khai báo trong chính script, tránh phụ thuộc alias cá nhân.

### 4.3. Chỉ rõ đường dẫn để bỏ bước tìm tên qua PATH

~~~bash
/usr/bin/env
./my-tool
../bin/my-tool
~~~

Một đường dẫn có dấu <code>/</code> chỉ định file trực tiếp và không yêu cầu Bash tra tên file đó trên PATH. Tuy nhiên file vẫn phải tồn tại và có quyền/cơ chế thực thi phù hợp.

Nếu chỉ gõ:

~~~bash
my-tool
~~~

Bash không mặc nhiên tìm file trong thư mục hiện tại trừ khi PATH chứa thư mục đó. Trên nhiều cấu hình Unix, thư mục hiện tại không được thêm vào PATH để giảm rủi ro chạy nhầm file.

## 5. Thực hành Bash: tạo hai chương trình trùng tên

Ví dụ này dành cho hệ Unix có Bash và các tiện ích <code>mktemp</code>, <code>mkdir</code>, <code>chmod</code>. Toàn bộ thí nghiệm chạy trong một subshell để PATH của phiên đang dùng không thay đổi.

~~~bash
(
  set -e
  demo_root=$(mktemp -d)
  trap 'rm -rf -- "$demo_root"' EXIT

  mkdir -p -- "$demo_root/first" "$demo_root/second"

  printf '#!/bin/sh\nprintf "FIRST\\n"\n' > "$demo_root/first/demo-lookup"
  printf '#!/bin/sh\nprintf "SECOND\\n"\n' > "$demo_root/second/demo-lookup"
  chmod +x -- "$demo_root/first/demo-lookup" "$demo_root/second/demo-lookup"

  PATH="$demo_root/first:$demo_root/second:$PATH"
  export PATH

  printf 'Thu tu first, second:\n'
  type -a demo-lookup
  demo-lookup

  PATH="$demo_root/second:$demo_root/first:$PATH"
  hash -r

  printf 'Thu tu second, first:\n'
  type -a demo-lookup
  demo-lookup
)
~~~

Kết quả chính cần quan sát:

~~~text
Thu tu first, second:
.../first/demo-lookup
.../second/demo-lookup
FIRST

Thu tu second, first:
.../second/demo-lookup
.../first/demo-lookup
SECOND
~~~

<code>type -a</code> có thể trình bày đường dẫn theo định dạng khác nhau, nhưng kết quả file được chọn phải phù hợp thứ tự PATH khi không có function/alias cùng tên.

Giải thích:

- Hai file cùng tên được tạo trong hai thư mục riêng và đặt quyền thực thi.
- Thư mục nằm trước trong PATH có ứng viên đầu tiên.
- Sau khi đổi PATH, <code>hash -r</code> yêu cầu Bash quên các đường dẫn đã ghi nhớ để tra cứu lại.
- Cặp ngoặc tròn tạo môi trường subshell: thay PATH bên trong không ảnh hưởng shell cha.
- <code>trap</code> dọn thư mục tạm do thí nghiệm tạo khi subshell thoát.

## 6. PowerShell: alias, function, cmdlet và chương trình ngoài

PowerShell áp dụng thứ tự ưu tiên tên lệnh riêng. Khi tên lệnh không chỉ rõ đường dẫn, thứ tự thực hành thường là:

1. **Alias**.
2. **Function**.
3. **Cmdlet**.
4. **Ứng dụng hoặc script bên ngoài** được PowerShell tìm thấy.

Ví dụ, <code>dir</code> trong PowerShell thường là alias của <code>Get-ChildItem</code>; không nên suy ra <code>dir</code> được tìm từ một file <code>dir.exe</code> trong PATH.

### 6.1. Xem ứng viên bằng Get-Command

~~~powershell
Get-Command Get-ChildItem -All
Get-Command dir -All
Get-Command git -All | Select-Object CommandType, Name, Source, Definition
~~~

Nếu Git chưa được cài, lệnh cuối có thể báo không tìm thấy; thay bằng tên ứng dụng đang có. <code>CommandType</code> giúp phân biệt <code>Alias</code>, <code>Function</code>, <code>Cmdlet</code>, <code>Application</code> và các loại lệnh khác.

Để chỉ tìm ứng dụng bên ngoài:

~~~powershell
Get-Command git -CommandType Application -All
~~~

Một alias hoặc cmdlet trùng tên có thể che một ứng dụng ngoài trong PATH. Lệnh <code>Get-Command -All</code> là bước đầu hữu ích để xem vì sao tên trần không gọi đúng file bạn mong đợi.

### 6.2. where và where.exe là hai thứ khác nhau

Trên Windows, thử:

~~~powershell
Get-Command where -All
where.exe git
~~~

Trong PowerShell, <code>where</code> thường là alias của <code>Where-Object</code>, còn <code>where.exe</code> là tiện ích Windows để tìm file. Tiện ích <code>where.exe</code> có cơ chế tìm kiếm riêng, có thể xét thư mục hiện tại và PATH; nó **không mô phỏng đầy đủ** thứ tự alias/function/cmdlet của PowerShell.

Tương tự, tiện ích ngoài <code>which</code> trên Unix không nhất thiết biết mọi shell function, alias và builtin; với Bash, nên ưu tiên <code>type -a</code> khi muốn biết shell hiểu một tên lệnh thế nào.

### 6.3. Phần mở rộng file trên Windows và PATHEXT

Windows có biến môi trường <code>PATHEXT</code>, thường chứa các phần mở rộng chương trình có thể được một số cơ chế gọi lệnh xem xét, ví dụ:

~~~text
.COM;.EXE;.BAT;.CMD
~~~

Kiểm tra:

~~~powershell
$env:PATHEXT
$env:PATHEXT -split ';'
~~~

Nếu trong cùng thư mục có <code>build.exe</code> và <code>build.cmd</code>, chỉ gọi tên trần <code>build</code> có thể chịu ảnh hưởng bởi quy tắc tra cứu của shell và phần mở rộng. Không áp dụng một quy tắc PATHEXT của CMD nguyên xi cho mọi phiên bản PowerShell hoặc PowerShell trên Unix.

Để tránh mơ hồ, chỉ rõ tên file:

~~~powershell
& 'C:\Tools\build.exe'
& 'C:\Tools\build.cmd'
~~~

Đường dẫn ở trên chỉ là ví dụ; các file phải tồn tại mới chạy được.

### 6.4. File trong thư mục hiện tại không tự được chọn từ tên trần

Trong PowerShell, nếu muốn chạy file nằm tại thư mục hiện hành, hãy ghi đường dẫn tương đối:

~~~powershell
& ./mytool.ps1
~~~

Trên Windows cũng có thể viết:

~~~powershell
& .\mytool.ps1
~~~

Không dựa vào việc chỉ gõ <code>mytool.ps1</code> rồi kỳ vọng PowerShell tự tìm trong thư mục hiện tại. Quy tắc tra cứu của CMD khác PowerShell; một câu lệnh hoạt động trong CMD không bảo đảm chọn đúng chương trình khi chạy trong PowerShell.

## 7. Thực hành PowerShell trên Windows: hai file .cmd trùng tên

Thí nghiệm sau dành cho **PowerShell trên Windows** và yêu cầu có <code>pwsh</code>. Tạo hai file <code>demo-lookup.cmd</code>, sau đó chạy trong hai tiến trình PowerShell con để thấy ảnh hưởng của thứ tự PATH.

~~~powershell
$demoRoot = Join-Path ([IO.Path]::GetTempPath()) ('path-demo-' + [guid]::NewGuid().ToString('N'))
$first = Join-Path $demoRoot 'first'
$second = Join-Path $demoRoot 'second'
$oldPath = $env:PATH

try {
    New-Item -ItemType Directory -Path $first, $second -Force | Out-Null
    Set-Content -LiteralPath (Join-Path $first 'demo-lookup.cmd') -Value '@echo FIRST' -Encoding Ascii
    Set-Content -LiteralPath (Join-Path $second 'demo-lookup.cmd') -Value '@echo SECOND' -Encoding Ascii

    $env:PATH = "$first;$second;$oldPath"
    Write-Output 'PATH uu tien first:'
    pwsh -NoProfile -NonInteractive -Command 'Get-Command demo-lookup.cmd -All | Select-Object Name, Source; & demo-lookup.cmd'

    $env:PATH = "$second;$first;$oldPath"
    Write-Output 'PATH uu tien second:'
    pwsh -NoProfile -NonInteractive -Command 'Get-Command demo-lookup.cmd -All | Select-Object Name, Source; & demo-lookup.cmd'
}
finally {
    $env:PATH = $oldPath
    if (Test-Path -LiteralPath $demoRoot) {
        Remove-Item -LiteralPath $demoRoot -Recurse -Force
    }
}
~~~

Trong cấu hình Windows/PowerShell thông thường, lần gọi đầu chọn file in <code>FIRST</code>, lần sau chọn file in <code>SECOND</code>. Hai file có cùng phần mở rộng để thí nghiệm tập trung vào thứ tự thư mục, không lẫn với ưu tiên đuôi file.

Điểm cần kiểm tra:

- Mỗi lần gọi <code>pwsh</code> tạo tiến trình con nhận PATH hiện tại của cha.
- Thay <code>$env:PATH</code> chỉ tác động tiến trình đang chạy và các tiến trình con kế thừa môi trường đó.
- <code>try/finally</code> khôi phục PATH cũ và xóa đúng thư mục tạm do thí nghiệm tạo.
- Tác vụ có thể bị chính sách môi trường chặn thực thi file <code>.cmd</code>; khi đó cần điều chỉnh trong máy thử nghiệm cho phép, không tự thay chính sách bảo mật toàn hệ thống.

## 8. Vì sao đã đổi PATH nhưng lệnh vẫn chạy bản cũ?

### 8.1. Lệnh không thực sự được tra theo PATH

Nếu <code>report</code> là function, alias hoặc builtin được ưu tiên, thay PATH không làm định nghĩa đó biến mất.

Bash:

~~~bash
type -a printf
type -P printf
~~~

PowerShell:

~~~powershell
Get-Command dir -All
~~~

Những lệnh trên giúp bạn phân biệt **tên lệnh mà shell nhận diện** với **file có tên giống nhau trên đĩa**.

### 8.2. Bash có thể ghi nhớ đường dẫn thực thi

Bash có hash table ghi nhớ đường dẫn của các lệnh ngoài đã được tìm. Có thể xem và xóa cache:

~~~bash
hash
hash -t git
hash -r
~~~

<code>hash -t git</code> chỉ thành công nếu Bash đã ghi nhớ đường dẫn ứng với tên đó. <code>hash -r</code> xóa bảng để Bash tra cứu lại.

Tuy nhiên, Bash thường tự làm mới bảng hash khi biến PATH được gán lại. Vì vậy không kết luận mọi trường hợp chạy bản cũ là do hash. Trước tiên hãy kiểm tra alias/function, PATH thực tế, đường dẫn trong script và phiên shell đang dùng.

### 8.3. Terminal và CI không có cùng môi trường

Một terminal có thể nạp profile cá nhân hoặc được công cụ quản lý phiên bản bổ sung PATH. Một job CI, scheduler hay dịch vụ hệ thống có thể khởi chạy trong môi trường khác.

Bash:

~~~bash
printf 'Parent PATH=%s\n' "$PATH"
bash -c 'printf "Child PATH=%s\n" "$PATH"'
~~~

PowerShell:

~~~powershell
Write-Output "Parent PATH=$env:PATH"
pwsh -NoProfile -NonInteractive -Command 'Write-Output "Child PATH=$env:PATH"'
~~~

Trong các ví dụ này, tiến trình con thường kế thừa PATH từ cha. Nhưng job được khởi chạy trực tiếp bởi một runner khác sẽ nhận môi trường của runner, không tự kế thừa PATH từ terminal cá nhân của bạn.

Trên Windows, thay đổi PATH qua giao diện cấu hình thường không cập nhật biến môi trường của mọi **tiến trình đã mở**. Hãy kiểm tra PATH ngay trong tiến trình gặp lỗi và khởi động lại terminal/ứng dụng khi cần nhận môi trường mới.

### 8.4. Script gọi chương trình bằng đường dẫn cố định

~~~bash
/opt/app-v1/bin/report
~~~

Hoặc:

~~~powershell
& 'C:\Tools\Old\report.exe'
~~~

Những lệnh này chỉ định file cụ thể; thay PATH không chuyển chúng sang phiên bản khác.

### 8.5. Tên, phần mở rộng hoặc quyền không phù hợp

Trên Unix, <code>Tool</code> thường không phải <code>tool</code>. File phải có quyền hoặc cơ chế thực thi phù hợp. Trên Windows, <code>tool.exe</code>, <code>tool.cmd</code> và <code>tool.ps1</code> là những loại file khác nhau và không thể suy luận cách chọn chỉ từ tên gốc.

## 9. Chọn chương trình có thể kiểm chứng trong script

### 9.1. Kiểm tra sự tồn tại và đường dẫn thực

Trong Bash, kiểm tra tên lệnh:

~~~bash
if ! command -v git >/dev/null 2>&1; then
  printf 'Khong tim thay git\n' >&2
  exit 127
fi

type -a git
git --version
~~~

<code>command -v</code> có thể nhận diện shell function hoặc builtin; nếu cần **chương trình bên ngoài**, hãy tìm bằng <code>type -P</code>:

~~~bash
if git_exe=$(type -P git); then
  printf 'Git executable: %s\n' "$git_exe"
  "$git_exe" --version
else
  printf 'Khong tim thay file Git trong PATH\n' >&2
  exit 127
fi
~~~

Dấu ngoặc kép quanh <code>"$git_exe"</code> là cần thiết nếu đường dẫn có khoảng trắng. Lệnh gọi qua đường dẫn đã lưu không phải thực hiện lại bước tra cứu tên trần.

Trong PowerShell:

~~~powershell
$gitCommand = Get-Command git -CommandType Application -ErrorAction SilentlyContinue |
    Select-Object -First 1

if ($null -eq $gitCommand) {
    throw 'Khong tim thay ung dung Git tren PATH'
}

Write-Output "Git path: $($gitCommand.Source)"
& $gitCommand.Source --version
~~~

Các ví dụ giả định máy có Git; với dự án khác, thay bằng tên công cụ phù hợp. Nếu phiên bản công cụ là yếu tố quan trọng, hãy kiểm tra kết quả <code>--version</code> theo tiêu chí của dự án.

### 9.2. Chỉ thay PATH trong phạm vi công việc

Bash:

~~~bash
PATH="/opt/my-tools/bin:$PATH" bash ./build.sh
~~~

PATH được chỉnh cho lời gọi đó và tiến trình con mà nó tạo. Tránh cập nhật PATH toàn hệ thống chỉ để thử một công cụ.

PowerShell trên Windows:

~~~powershell
$oldPath = $env:PATH
try {
    $env:PATH = "C:\MyTools\bin;$oldPath"
    & ./build.ps1
}
finally {
    $env:PATH = $oldPath
}
~~~

Với PowerShell trên Unix, dùng dấu phân tách thích hợp của hệ điều hành thay vì cố định <code>;</code>.

### 9.3. Khi nào nên dùng đường dẫn tuyệt đối?

Cân nhắc khi máy có nhiều SDK, nhiều phiên bản Python/Java/Git, khi CI cần môi trường cố định hoặc khi lệnh đang bị function/alias che khuất.

~~~bash
"/opt/app-v2/bin/report" --version
~~~

~~~powershell
& 'C:\Tools\V2\report.exe' --version
~~~

Đường dẫn tuyệt đối làm rõ file được chạy, nhưng có thể khiến script khó di chuyển sang máy khác. Với dự án đa môi trường, hãy truyền đường dẫn công cụ qua cấu hình hoặc biến môi trường, rồi xác minh file và phiên bản trước khi sử dụng.

## 10. Rủi ro bảo mật do thứ tự PATH

Giả sử PATH chứa:

~~~text
/shared/writable:/usr/bin:/bin
~~~

Nếu <code>/shared/writable</code> cho phép người không đáng tin cậy tạo file, một file cùng tên công cụ hệ thống có thể bị chọn trước bản chính thức. Rủi ro tăng khi script chạy với quyền cao hơn người có thể ghi vào thư mục đó.

Thực hành an toàn:

- Chỉ đưa thư mục được quản lý và tin cậy vào PATH.
- Không đặt thư mục tải về, thư mục tạm hoặc thư mục chia sẻ có quyền ghi rộng lên đầu PATH trong các job quan trọng.
- Tránh thêm dấu <code>.</code> vào PATH chỉ để chạy file hiện hành; viết <code>./tool</code> khi có chủ đích.
- Trên Unix, phần tử PATH rỗng (chẳng hạn dấu <code>:</code> thừa ở đầu/giữa/cuối) có thể được hiểu là thư mục hiện tại; cần kiểm tra và loại bỏ nếu không có chủ đích.
- Với lệnh quan trọng, sử dụng đường dẫn thực thi đã xác minh và ghi nhận phiên bản chương trình được dùng.

Một môi trường ảo hoặc công cụ quản lý phiên bản có thể **chủ động** đưa thư mục của nó lên đầu PATH. Đó là thiết kế hợp lệ khi được cấu hình rõ ràng, nhưng bạn vẫn cần xác định lệnh được chọn tại thời điểm thực thi.

## 11. Quy trình chẩn đoán khi lệnh chạy sai phiên bản

1. **Xác định shell thật sự sử dụng:** Bash, PowerShell hay CMD? Job chạy từ terminal, script hay CI?
2. **Kiểm tra cú pháp gọi:** tên trần, tên có phần mở rộng hay đường dẫn đã chỉ rõ?
3. **In PATH ngay tại nơi gặp lỗi:** đừng chỉ dựa vào PATH của terminal cá nhân.
4. **Liệt kê ứng viên:** Bash dùng <code>type -a ten_lenh</code>; PowerShell dùng <code>Get-Command ten_lenh -All</code>.
5. **Đọc loại lệnh được chọn:** alias/function/builtin/cmdlet hay ứng dụng ngoài.
6. **Kiểm tra cache, phần mở rộng và quyền:** Bash hash, Windows PATHEXT, quyền chạy Unix.
7. **Thử gọi đúng file bằng đường dẫn rõ ràng:** kiểm tra kết quả, phiên bản, stderr và mã thoát.
8. **Sửa đúng phạm vi:** môi trường job, PATH của tiến trình, profile hoặc tham số cấu hình; thử lại trong điều kiện thực tế.

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Cùng tên lệnh nhưng chạy phiên bản khác | Thư mục PATH được sắp xếp khác | Xem PATH, <code>type -a</code> hoặc <code>Get-Command -All</code> |
| Đổi PATH nhưng Bash vẫn gọi builtin | Builtin/function/alias ưu tiên | <code>type ten_lenh</code> |
| Terminal chạy đúng, CI chạy sai | Runner có PATH khác | In PATH và phiên bản trong CI |
| Bash dùng đường dẫn cũ | Bảng hash hoặc cấu hình cũ | <code>hash</code>, <code>hash -r</code> và kiểm tra PATH |
| Windows chọn phần mở rộng khác | Cơ chế tra cứu và PATHEXT | <code>Get-Command -All</code>, <code>$env:PATHEXT</code> |
| File hiện hành không chạy bằng tên trần | Thư mục hiện hành không được tìm | Gọi <code>./file</code> hoặc <code>.\file.exe</code> |

## 12. Thực hành và tự kiểm tra

### Bài tập 1: Phân loại một tên lệnh trong Bash

~~~bash
type -a printf
type -P printf
type -a cd
command -v cd
~~~

**Câu hỏi:** tại sao <code>cd</code> thường hoạt động mà không cần file thực thi trong <code>/usr/bin</code>? Tại sao <code>printf</code> có thể tồn tại trên đĩa mà Bash vẫn không chọn file ngoài?

**Gợi ý:** cả hai đều có bản builtin. Lệnh <code>cd</code> cần thay đổi thư mục làm việc của chính shell đang chạy.

### Bài tập 2: Đảo thứ tự PATH

Chạy thí nghiệm ở mục 5, sau đó tự tạo thêm thư mục thứ ba <code>third</code> có một file <code>demo-lookup</code> in ra <code>THIRD</code>. Thử hai thứ tự:

~~~text
third:first:second
second:third:first
~~~

**Yêu cầu:** ghi lại kết quả <code>type -a demo-lookup</code> và kết quả chạy <code>demo-lookup</code>. Đối chiếu file đầu tiên được liệt kê với chương trình thực tế.

### Bài tập 3: Quan sát PowerShell

~~~powershell
Get-Command dir -All
Get-Command where -All
Get-Command pwsh -All
~~~

**Câu hỏi:** đâu là alias, cmdlet, application? Khi <code>pwsh</code> không có trong PATH, bạn nhận được gì?

### Bài tập 4: Viết script kiểm tra chương trình

Viết script nhận tên công cụ qua tham số, in đường dẫn chương trình ngoài thực tế và phiên bản, trả mã khác 0 nếu thiếu công cụ.

**Tiêu chí:** tham số có quoting đúng; không dựa vào alias cá nhân; thông báo lỗi được gửi đến stderr; có thể kiểm tra mã thoát trong Bash hoặc PowerShell.

### Bài tập 5: Phân tích tình huống

Máy có hai file:

~~~text
/opt/python-old/bin/python
/opt/python-new/bin/python
~~~

Job đặt PATH:

~~~text
/opt/python-old/bin:/opt/python-new/bin:/usr/bin
~~~

**Câu hỏi:** job chọn phiên bản nào nếu không có alias/function/builtin che tên và cả hai file chạy được? Hãy đề xuất hai cách sửa mà không phải đổi PATH toàn máy.

**Gợi ý:** thư mục <code>python-old</code> đứng trước. Bạn có thể đổi thứ tự PATH của riêng job hoặc gọi interpreter bằng đường dẫn đã xác minh.

### Câu hỏi tự kiểm tra nhanh

1. **PATH quyết định tất cả các trường hợp gọi lệnh?** Không, shell còn có alias, function, builtin, cmdlet và đường dẫn đã chỉ rõ.
2. **Dấu phân tách PATH thông thường trên Unix và Windows?** Unix dùng <code>:</code>, Windows dùng <code>;</code>.
3. **Lệnh xem mọi ứng viên trong Bash?** <code>type -a ten_lenh</code>.
4. **Lệnh xem mọi định nghĩa trong PowerShell?** <code>Get-Command ten_lenh -All</code>.
5. **Vì sao <code>where.exe</code> không thay thế hoàn toàn <code>Get-Command</code>?** Vì nó tìm file theo cơ chế Windows, không phản ánh đầy đủ alias/function/cmdlet.
6. **<code>hash -r</code> trong Bash dùng làm gì?** Xóa các đường dẫn lệnh đã ghi nhớ để buộc tra cứu lại khi cần.
7. **File nào được chọn nếu hai thư mục có chương trình ngoài trùng tên?** Ứng viên hợp lệ trong thư mục được tìm thấy trước theo cơ chế tra cứu của shell.
8. **Thay PATH của tiến trình con có sửa PATH của cha không?** Không, mỗi tiến trình có môi trường riêng.

---

**Ghi nhớ:** PATH là danh sách thư mục được tìm theo thứ tự, nhưng để biết **chính xác lệnh nào được chạy**, bạn phải xét cả ưu tiên của shell, đường dẫn đã chỉ rõ, phần mở rộng, quyền thực thi và môi trường khởi chạy. Trong script và CI, hãy xác minh chương trình thực tế, phiên bản và mã thoát, rồi cấu hình PATH hoặc đường dẫn chương trình trong phạm vi có thể kiểm soát.
