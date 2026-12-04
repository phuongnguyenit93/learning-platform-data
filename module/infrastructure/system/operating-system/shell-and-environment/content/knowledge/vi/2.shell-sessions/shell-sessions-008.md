# Mở shell con và kết thúc phiên

## 1. Mục tiêu bài học

Khi đang làm việc trong Terminal, bạn có thể mở một Bash khác bằng lệnh <code>bash</code> hoặc mở thêm PowerShell bằng lệnh <code>pwsh</code>. Phiên mới có thể xuất hiện ngay trong cửa sổ cũ, nhưng nó là **một tiến trình shell khác**. Khi phiên mới kết thúc, bạn thường quay về shell đã gọi nó.

Kỹ năng mở và kết thúc shell con giúp bạn kiểm soát vòng đời tiến trình, thử nghiệm cấu hình tạm, chạy script độc lập và trả kết quả về chương trình gọi. Đây là một phần thiết yếu của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, nơi shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát và tiến trình cùng tạo nên quy trình tự động hóa an toàn, dễ kiểm tra.

Sau bài này, bạn sẽ:

- Hiểu quan hệ **shell cha – shell con** và cách quan sát PID, PPID.
- Mở shell con tương tác hoặc chạy shell con để thực hiện một lệnh/script.
- Phân biệt **tiến trình shell mới**, **subshell Bash** và **scope PowerShell**.
- Dự đoán tác động của <code>cd</code>, PATH và biến môi trường khi đi qua ranh giới tiến trình.
- Chọn đúng <code>exit</code>, <code>return</code> và <code>exec</code> theo mục đích.
- Nhận mã thoát, xử lý kết quả và tránh những lỗi thường gặp trong script tự động.

## 2. Shell cha và shell con

**Shell** là chương trình thông dịch và thực thi lệnh, chẳng hạn Bash hoặc PowerShell. **Shell con** (*child shell*) là tiến trình shell được một tiến trình khác khởi chạy. Shell trước đó được gọi là tiến trình cha (*parent process*).

Một số tình huống tạo tiến trình shell con:

- Người dùng gõ <code>bash</code> trong phiên Bash đang mở.
- Người dùng gõ <code>pwsh</code> trong một phiên PowerShell.
- Script Bash chạy <code>bash ./task.sh</code>.
- Pipeline CI chạy <code>pwsh -NoProfile -File ./task.ps1</code>.

~~~mermaid
flowchart TD
    A["Terminal / chương trình khởi chạy"] --> B["Shell cha (PID A)"]
    B -->|bash hoặc pwsh| C["Shell con (PID B)"]
    C --> D["Thực hiện lệnh hoặc script"]
    D -->|exit và mã thoát| B
    B --> E["Tiếp tục câu lệnh phía sau"]
~~~

Sơ đồ mô tả **lời gọi đồng bộ**: shell cha chờ shell con hoàn thành. Nếu lệnh được chạy nền, shell cha có thể tiếp tục ngay mà chưa chờ con kết thúc.

| Khái niệm | Nội dung | Ví dụ |
| --- | --- | --- |
| Terminal | Giao diện nhập/xuất, có thể chứa shell hoặc chương trình khác | Một tab Windows Terminal, GNOME Terminal |
| Shell | Chương trình giải thích câu lệnh | Bash, Zsh, PowerShell |
| PID | Định danh một tiến trình đang chạy | PID của lần chạy Bash hiện tại |
| PPID | Định danh tiến trình cha trên hệ Unix | PPID của Bash con |
| Shell con | Tiến trình shell được tiến trình khác khởi chạy | <code>bash -c 'echo hello'</code> |
| Subshell environment | Ngữ cảnh thực thi con của Bash, thường do <code>( ... )</code> tạo | <code>(cd /; pwd)</code> |
| Scope PowerShell | Phạm vi hiển thị biến/hàm, không nhất thiết là tiến trình mới | <code>& { $x = 1 }</code> |

Terminal và shell không đồng nghĩa: **một terminal có thể dùng nhiều shell nối tiếp nhau**. Tương tự, tạo một scope riêng trong PowerShell không nhất thiết tạo PID mới.

## 3. Mở một shell con trong Bash

### 3.1. Mở shell mới từ prompt

Trong Bash đang chạy tại Terminal:

~~~bash
printf 'Cha: BASHPID=%s, SHLVL=%s\n' "$BASHPID" "$SHLVL"
bash
~~~

Sau khi gõ <code>bash</code>, bạn đang ở một Bash mới. Hãy chạy:

~~~bash
printf 'Con: BASHPID=%s, PPID=%s, SHLVL=%s\n' "$BASHPID" "$PPID" "$SHLVL"
exit
~~~

Khi <code>exit</code> kết thúc Bash con, bạn trở lại shell cha. Kiểm tra:

~~~bash
printf 'Tro lai cha: BASHPID=%s, SHLVL=%s\n' "$BASHPID" "$SHLVL"
~~~

Trong Bash, <code>BASHPID</code> cho biết PID của Bash đang thực thi, còn <code>PPID</code> phản ánh PID của tiến trình cha. <code>SHLVL</code> thường tăng khi lồng shell, nhưng chỉ là một biến môi trường và có thể bị sửa, vì vậy không dùng nó làm bằng chứng duy nhất về cây tiến trình.

Khi chạy <code>bash</code> từ terminal có stdin phù hợp, Bash mới thường tương tác và có prompt riêng. Nếu gõ <code>exit</code> khi bạn đã ở shell cuối cùng của tab, Terminal có thể đóng tab theo cấu hình. Nên thử trên một shell con để quan sát cách quay về cha.

### 3.2. Chạy shell con không tương tác

Bạn không cần mở prompt mới để chạy một shell khác:

~~~bash
printf 'Shell cha: %s\n' "$BASHPID"
bash -c 'printf "Shell con: %s, PPID=%s\n" "$BASHPID" "$PPID"'
printf 'Da quay lai shell cha: %s\n' "$BASHPID"
~~~

<code>bash -c</code> tạo Bash mới, chạy chuỗi lệnh và kết thúc. Shell cha tiếp tục khi lệnh hoàn tất.

| Cách gọi Bash | Ý nghĩa |
| --- | --- |
| <code>bash</code> | Khởi động Bash mới; thường tương tác nếu mở từ terminal |
| <code>bash -i</code> | Yêu cầu Bash chạy ở chế độ tương tác |
| <code>bash -c 'lệnh'</code> | Chạy chuỗi lệnh bằng một Bash mới rồi kết thúc |
| <code>bash ./task.sh</code> | Chạy file script bằng tiến trình Bash mới |
| <code>./task.sh</code> | Chạy file như chương trình; trên Unix cần quyền thực thi và cách chọn trình thông dịch phù hợp |
| <code>sh ./task.sh</code> | Chạy file với chương trình <code>sh</code>, có thể không hỗ trợ cú pháp riêng của Bash |

Một script Bash thường có dòng đầu <code>#!/usr/bin/env bash</code>. Nếu gọi bằng <code>bash ./task.sh</code>, trình thông dịch đã được xác định trực tiếp và không cần đặt quyền thực thi cho chính file script.

### 3.3. Dùng shell con để thử biến môi trường

~~~bash
export DEMO_MODE=parent
printf 'Cha truoc: %s\n' "$DEMO_MODE"

bash -c '
  printf "Con ke thua: %s\n" "$DEMO_MODE"
  DEMO_MODE=child
  printf "Con sau khi doi: %s\n" "$DEMO_MODE"
'

printf 'Cha sau: %s\n' "$DEMO_MODE"
~~~

Thứ tự kết quả mong đợi là <code>parent</code>, <code>parent</code>, <code>child</code>, <code>parent</code>. Shell con kế thừa bản sao biến môi trường đã được export từ cha, nhưng thay đổi bên trong con không sửa lại giá trị trong cha.

Tương tự, thay đổi thư mục bằng <code>cd</code> ở shell con không chuyển thư mục của shell cha:

~~~bash
printf 'Cha truoc: %s\n' "$PWD"
bash -c 'cd /; printf "Trong con: %s\n" "$PWD"'
printf 'Cha sau: %s\n' "$PWD"
~~~

Đây là ví dụ trên hệ đường dẫn kiểu Unix. Nguyên lý cô lập thư mục làm việc giữa tiến trình cha và con vẫn áp dụng ở PowerShell.

## 4. Mở shell con trong PowerShell

### 4.1. Mở phiên PowerShell khác

Tại prompt PowerShell có chương trình <code>pwsh</code>:

~~~powershell
Write-Output "Cha: PID=$PID"
pwsh
~~~

Ở prompt PowerShell mới:

~~~powershell
Write-Output "Con: PID=$PID"
exit
~~~

Khi trở lại phiên ban đầu:

~~~powershell
Write-Output "Tro lai cha: PID=$PID"
~~~

<code>$PID</code> là biến tự động chứa PID của PowerShell hiện tại. Hai tiến trình <code>pwsh</code> lồng nhau có PID riêng. <code>pwsh</code> là trình chạy PowerShell hiện đại trên nhiều hệ điều hành; Windows PowerShell 5.1 dùng <code>powershell.exe</code>.

### 4.2. Chạy lệnh và file qua một tiến trình mới

~~~powershell
Write-Output "PID cha: $PID"
pwsh -NoProfile -NonInteractive -Command 'Write-Output "PID con: $PID"'
Write-Output "Da quay lai cha: $PID"
~~~

Để chạy một file script qua PowerShell con:

~~~powershell
pwsh -NoProfile -NonInteractive -File ./task.ps1
~~~

<code>-NoProfile</code> bỏ qua profile khi khởi tạo PowerShell. <code>-NonInteractive</code> chỉ định phiên không dành cho thao tác hỏi đáp trực tiếp; chương trình con vẫn phải được cấu hình để không đòi người dùng nhập tay.

### 4.3. Kiểm tra môi trường của PowerShell con

~~~powershell
$env:DEMO_MODE = 'parent'
Write-Output "Cha truoc: $env:DEMO_MODE"

pwsh -NoProfile -NonInteractive -Command '$env:DEMO_MODE = "child"; Write-Output "Trong con: $env:DEMO_MODE"'

Write-Output "Cha sau: $env:DEMO_MODE"
~~~

Kết quả mong đợi: <code>parent</code>, <code>child</code>, <code>parent</code>. Thay đổi biến môi trường ở tiến trình con không cập nhật ngược về tiến trình cha.

Đường dẫn hiện hành cũng vậy:

~~~powershell
Write-Output "Cha truoc: $((Get-Location).Path)"
pwsh -NoProfile -NonInteractive -Command 'Set-Location $HOME; Write-Output "Trong con: $((Get-Location).Path)"'
Write-Output "Cha sau: $((Get-Location).Path)"
~~~

Nếu cha đã ở thư mục HOME thì kết quả có thể trùng nhau, nhưng lệnh <code>Set-Location</code> vẫn chỉ sửa vị trí làm việc của PowerShell con.

## 5. Phân biệt tiến trình shell, subshell và scope

### 5.1. Bash: hai cách nhóm lệnh khác nhau

Trong Bash, dấu ngoặc tròn tạo **subshell environment** còn dấu ngoặc nhọn nhóm lệnh trong shell hiện tại ở ngữ cảnh thông thường:

~~~bash
color=blue
( color=red; printf 'Trong subshell: %s\n' "$color" )
printf 'Sau subshell: %s\n' "$color"

{ color=green; printf 'Trong group: %s\n' "$color"; }
printf 'Sau group: %s\n' "$color"
~~~

Kết quả là <code>red</code>, <code>blue</code>, <code>green</code>, <code>green</code>. Sau dấu mở <code>{</code> cần khoảng trắng và trước dấu đóng <code>}</code> cần có dấu chấm phẩy hoặc xuống dòng.

| Cách thực hiện Bash | Nơi chạy | Thay đổi biến và <code>cd</code> tồn tại trong caller? |
| --- | --- | --- |
| <code>bash ./task.sh</code> | Tiến trình Bash mới | Không |
| <code>bash -c '...'</code> | Tiến trình Bash mới | Không |
| <code>( ... )</code> | Subshell environment, thường có tiến trình con | Không |
| <code>{ ...; }</code> | Shell hiện tại, nếu không bị đặt trong ngữ cảnh tạo subshell | Có |
| <code>source ./task.sh</code> | Shell hiện tại | Có |
| <code>. ./task.sh</code> | Cách viết tương đương <code>source</code> trong Bash | Có |

Không tùy tiện <code>source</code> script không đáng tin cậy, vì nội dung của nó được thực thi trực tiếp trong shell hiện tại và có thể thay đổi biến, hàm, thư mục làm việc hoặc kết thúc shell qua <code>exit</code>.

### 5.2. Bash: vì sao <code>$$</code> có thể gây hiểu nhầm?

Trong Bash, biến <code>$$</code> có thể giữ giá trị PID của shell gốc ngay cả trong subshell dạng <code>( ... )</code>. Biến <code>BASHPID</code> phản ánh PID của Bash đang thực thi:

~~~bash
printf 'Ngoai: $$=%s, BASHPID=%s\n' "$$" "$BASHPID"
(
  printf 'Trong: $$=%s, BASHPID=%s\n' "$$" "$BASHPID"
)
~~~

Quan sát thường thấy: <code>$$</code> giống nhau nhưng <code>BASHPID</code> khác nhau. Không mang quy tắc riêng của Bash này áp dụng cho mọi shell.

Command substitution như <code>result=$(lệnh)</code> cũng thường tạo subshell environment. Vì vậy, thay đổi biến hoặc thư mục làm việc bên trong command substitution không tự lan ra nơi gọi.

### 5.3. PowerShell: scope con không có nghĩa là PID mới

Trong PowerShell, <code>&</code> có thể thực thi script block trong **scope con** của cùng tiến trình, còn dot-source <code>.</code> thực thi trong scope hiện tại:

~~~powershell
$color = 'blue'
& { $color = 'red'; Write-Output "Trong child scope: $color; PID=$PID" }
Write-Output "Sau child scope: $color; PID=$PID"

. { $color = 'green'; Write-Output "Trong current scope: $color; PID=$PID" }
Write-Output "Sau current scope: $color; PID=$PID"
~~~

Kết quả lần lượt là <code>red</code>, <code>blue</code>, <code>green</code>, <code>green</code>. PID không thay đổi trong hai script block; chỉ có cách các scope sử dụng và cập nhật biến là khác nhau.

Với file script PowerShell:

~~~powershell
& ./task.ps1
. ./task.ps1
pwsh -NoProfile -File ./task.ps1
~~~

- <code>& ./task.ps1</code> chạy script với script scope trong phiên PowerShell hiện tại.
- <code>. ./task.ps1</code> dot-source script vào scope hiện tại.
- <code>pwsh -File ./task.ps1</code> khởi động **tiến trình PowerShell riêng**.

Dấu <code>&</code> trong PowerShell là toán tử gọi, không tương đương dấu <code>&</code> chạy nền của Bash.

## 6. Kết thúc shell: exit, return và exec

### 6.1. Dùng <code>exit</code> và mã thoát

Để thử kết thúc **shell con** mà không làm mất shell đang dùng, hãy chạy một lệnh tạo tiến trình mới:

~~~bash
bash -c 'printf "Con dang chay\n"; exit 7'
code=$?
printf 'Cha nhan ma thoat: %s\n' "$code"
~~~

Trong PowerShell:

~~~powershell
pwsh -NoProfile -NonInteractive -Command 'Write-Output "Con dang chay"; exit 7'
$code = $LASTEXITCODE
Write-Output "Cha nhan ma thoat: $code"
~~~

Ở hai ví dụ, lệnh bên trong tiến trình con kết thúc với mã 7, còn shell cha vẫn có thể tiếp tục. Theo quy ước phổ biến, **0** biểu thị thành công; **khác 0** biểu thị thất bại hoặc một trạng thái đặc biệt do tác giả chương trình quy định.

Trong Bash, <code>exit</code> không kèm tham số thường trả trạng thái của lệnh vừa chạy. Điều này dễ tạo lỗi:

~~~bash
bash -c 'false; exit'
printf 'Sau false: %s\n' "$?"

bash -c 'false; printf "Ghi log xong\n"; exit'
printf 'Sau ghi log: %s\n' "$?"
~~~

Ở trường hợp thứ hai, <code>printf</code> thành công có thể che mất lỗi của <code>false</code>. Khi cần trả lỗi, hãy lưu mã trước khi chạy lệnh khác:

~~~bash
bash -c 'false; code=$?; printf "Phat hien ma loi %s\n" "$code" >&2; exit "$code"'
printf 'Ma thoat cuoi: %s\n' "$?"
~~~

### 6.2. <code>return</code> khác <code>exit</code>

Trong Bash, <code>return</code> kết thúc một **hàm** hoặc file đang được nạp bằng <code>source</code>, rồi quay lại caller:

~~~bash
check_argument() {
  if [[ $# -eq 0 ]]; then
    printf 'Thieu tham so\n' >&2
    return 2
  fi
  return 0
}

if check_argument; then
  printf 'Hop le\n'
else
  printf 'Ham tra loi, shell van tiep tuc\n'
fi
~~~

Không dùng <code>return</code> ở cấp cao nhất của file Bash được chạy như chương trình độc lập rồi mong đợi nó thay <code>exit</code>.

Trong PowerShell, <code>return</code> dùng để trở về nơi gọi hàm hoặc script, còn <code>exit</code> dừng script/phiên theo ngữ cảnh. Với script được chạy bằng một tiến trình <code>pwsh -File</code> để phục vụ automation, nên dùng <code>exit</code> với mã tường minh khi muốn chương trình gọi nhận mã trạng thái xác định.

### 6.3. <code>exec</code> thay thế tiến trình Bash hiện tại

<code>exec</code> với một chương trình sẽ **thay thế** tiến trình shell đang chạy bằng chương trình đó; nếu thay thế thành công, shell không quay lại chạy các lệnh phía sau:

~~~bash
bash -c 'printf "Truoc exec\n"; exec bash -c "printf \"Trong shell thay the\n\""; printf "Khong duoc chay\n"'
~~~

Chúng ta bọc ví dụ trong <code>bash -c</code> để chỉ thay thế **shell thử nghiệm**, bảo toàn Terminal đang dùng. <code>exec</code> hữu ích khi muốn một tiến trình trình bao chuyển quyền thực thi cho chương trình chính, ví dụ trong script khởi chạy ứng dụng.

| Ý định | Bash | PowerShell |
| --- | --- | --- |
| Mở shell mới rồi quay lại | <code>bash</code>, sau đó <code>exit</code> | <code>pwsh</code>, sau đó <code>exit</code> |
| Chạy một lệnh trong shell mới | <code>bash -c '...'</code> | <code>pwsh -Command '...'</code> |
| Kết thúc với mã trạng thái | <code>exit N</code> | <code>exit N</code> trong ngữ cảnh script/tiến trình |
| Trở về từ hàm | <code>return N</code> | <code>return</code> |
| Thay thế tiến trình shell hiện tại | <code>exec chương_trình</code> | Không có toán tử PowerShell trực tiếp tương đương ngữ nghĩa thay thế tiến trình kiểu Unix |

## 7. Các phím điều khiển và vòng đời Terminal

Trong Bash tương tác ở terminal kiểu Unix:

- **Ctrl+D** tại dòng nhập trống thường phát EOF, khiến shell có thể hiểu là yêu cầu kết thúc phiên. Tùy chọn như <code>ignoreeof</code> có thể thay đổi hành vi.
- **Ctrl+C** thường gửi tín hiệu ngắt <code>SIGINT</code> tới foreground process group, giúp ngắt lệnh đang chạy. Nó **không đồng nghĩa** với việc thoát shell tương tác.
- **Ctrl+Z** thường gửi <code>SIGTSTP</code> tới tiến trình foreground, đưa công việc về trạng thái tạm dừng nếu hỗ trợ job control. Đây **không phải** thao tác kết thúc.
- <code>exit</code> là cách rõ ràng để yêu cầu shell hiện tại kết thúc.

Phím tắt trong PowerShell có thể khác tùy hệ điều hành, host và cấu hình dòng lệnh. Không tự giả định Ctrl+D hoặc Ctrl+Z có cùng hành vi trên mọi môi trường Windows.

Đóng tab Terminal cũng không hoàn toàn tương đương với <code>exit</code>. Terminal hoặc hệ điều hành có thể gửi <code>SIGHUP</code> hay tín hiệu khác đến tiến trình liên quan; cách xử lý tùy môi trường, ứng dụng và cơ chế quản lý phiên. Đối với tác vụ dài hạn, nên sử dụng công cụ quản lý job, timeout và log phù hợp.

## 8. Lấy mã thoát để điều khiển automation

### 8.1. Bash: phải đọc <code>$?</code> đúng thời điểm

~~~bash
bash -c 'exit 3'
child_status=$?

if (( child_status == 0 )); then
  printf 'Thanh cong\n'
else
  printf 'That bai: exit=%s\n' "$child_status" >&2
fi
~~~

<code>$?</code> chứa trạng thái của lệnh hoặc pipeline vừa kết thúc. Lệnh khác chạy sau đó có thể ghi đè trạng thái, vì vậy cần lưu ngay.

Nếu script có <code>set -e</code>, một lệnh thất bại có thể làm script dừng trước khi lưu <code>$?</code>. Dùng ngữ cảnh điều kiện khi muốn chủ động xử lý:

~~~bash
if bash -c 'exit 3'; then
  printf 'Thanh cong\n'
else
  child_status=$?
  printf 'That bai: %s\n' "$child_status" >&2
fi
~~~

### 8.2. PowerShell: đọc <code>$LASTEXITCODE</code>

~~~powershell
pwsh -NoProfile -NonInteractive -Command 'exit 3'
$childStatus = $LASTEXITCODE

if ($childStatus -eq 0) {
    Write-Output 'Thanh cong'
} else {
    [Console]::Error.WriteLine("That bai: exit=$childStatus")
}
~~~

<code>$LASTEXITCODE</code> dùng để lấy trạng thái tiến trình ngoài/native vừa gọi, trong đó có <code>pwsh</code> được gọi từ PowerShell. Đây không phải cơ chế báo lỗi chung cho mọi cmdlet: PowerShell còn có error record, exception, <code>-ErrorAction</code> và <code>$?</code>.

### 8.3. Chạy shell con nền trong Bash

Toán tử <code>&</code> trong Bash bắt đầu một công việc bất đồng bộ:

~~~bash
bash -c 'sleep 1; exit 4' &
child_pid=$!

printf 'Da tao child PID=%s\n' "$child_pid"
wait "$child_pid"
child_status=$?
printf 'Child ket thuc: exit=%s\n' "$child_status"
~~~

<code>$!</code> là PID của công việc bất đồng bộ vừa khởi chạy; <code>wait</code> chờ công việc đó và cung cấp trạng thái để kiểm tra. Ví dụ giả định môi trường có chương trình <code>sleep</code>.

Trong PowerShell, dấu <code>&</code> là toán tử gọi lệnh, không phải toán tử chạy nền như Bash. Có thể chọn cơ chế job hoặc tiến trình riêng, chẳng hạn <code>Start-Process</code>, rồi quy định rõ cách chờ và thu mã thoát.

## 9. Các tình huống dễ mắc lỗi

### 9.1. Chạy <code>cd</code> trong script nhưng Terminal vẫn ở thư mục cũ

~~~bash
bash -c 'cd /; pwd'
pwd
~~~

Script sửa trạng thái **của shell con**, không thay đổi thư mục làm việc của cha. Nếu thực sự muốn thay đổi vị trí trong shell đang thao tác, hãy gọi <code>cd</code> tại chính phiên đó hoặc source một script được thiết kế và kiểm tra kỹ để sửa môi trường caller.

### 9.2. Export biến trong shell con nhưng shell cha không thấy

~~~bash
bash -c 'export DEMO_FLAG=enabled'
printf 'Gia tri DEMO_FLAG trong cha: %s\n' "$DEMO_FLAG"
~~~

<code>export</code> chỉ giúp biến được truyền tới **tiến trình con của shell đã export**. Nó không tạo kênh cập nhật ngược lên cha. Với PowerShell, <code>$env:DEMO_FLAG</code> trong một tiến trình <code>pwsh</code> con cũng có giới hạn tương tự.

### 9.3. Shell con thiếu lệnh quen thuộc

Shell cha có thể nạp alias hoặc hàm từ profile, còn Bash không tương tác hay <code>pwsh -NoProfile</code> có thể không nạp chúng. Ngoài ra, PATH, quyền, thư mục làm việc và phiên bản công cụ có thể khác môi trường Terminal.

Kiểm tra từ đúng ngữ cảnh con:

~~~bash
bash -c 'printf "PATH=%s\n" "$PATH"; command -v git || printf "Chua tim thay git\n"'
~~~

~~~powershell
pwsh -NoProfile -NonInteractive -Command '$env:PATH; Get-Command git -ErrorAction SilentlyContinue'
~~~

Git chỉ là ví dụ; nếu máy không cài Git, kết quả không tìm thấy là bình thường.

### 9.4. Lệnh cuối thành công làm mất lỗi trước đó

~~~bash
bash -c 'false; printf "Da ghi log\n"'
printf 'Ma thoat: %s\n' "$?"
~~~

Lệnh <code>printf</code> chạy thành công khiến shell con thường kết thúc với mã 0, dù <code>false</code> đã thất bại trước đó. Khi thiết kế automation, hãy trả mã tường minh, kiểm tra các lỗi quan trọng và quyết định có dùng <code>set -e</code>, <code>pipefail</code> hay xử lý điều kiện chi tiết.

Trong PowerShell, lỗi cmdlet có thể không kết thúc script ngay. Khi cần lỗi được bắt bằng exception, có thể dùng <code>-ErrorAction Stop</code> hoặc <code>$ErrorActionPreference</code> phù hợp, sau đó kết thúc tiến trình job với mã thể hiện kết quả.

### 9.5. Gõ <code>exit</code> và đóng mất Terminal

Nếu shell hiện tại là shell cuối cùng do tab Terminal khởi chạy, không còn shell cha đợi phía dưới. Khi muốn thử mã thoát, hãy tạo shell con ngắn hạn bằng <code>bash -c</code> hoặc <code>pwsh -Command</code> để tránh làm mất phiên đang làm việc.

## 10. Thực hành có thể tự kiểm tra

### Bài 1. Quan sát cây shell Bash

~~~bash
printf 'Cha PID=%s, SHLVL=%s\n' "$BASHPID" "$SHLVL"
bash
~~~

Trong shell mới:

~~~bash
printf 'Con PID=%s, PPID=%s, SHLVL=%s\n' "$BASHPID" "$PPID" "$SHLVL"
exit
~~~

Sau khi quay về:

~~~bash
printf 'Da quay lai PID=%s\n' "$BASHPID"
~~~

**Cần nhận xét:** PID con khác PID cha; khi con kết thúc, cha tiếp tục hoạt động.

### Bài 2. Thử khác biệt scope trong Bash

~~~bash
favorite=tea
( favorite=coffee; printf 'Subshell: %s\n' "$favorite" )
printf 'Sau subshell: %s\n' "$favorite"
{ favorite=water; }
printf 'Sau group: %s\n' "$favorite"
~~~

**Kỳ vọng:** <code>coffee</code>, <code>tea</code>, <code>water</code>. Giải thích vì sao chỉ nhóm ngoặc nhọn thay đổi biến của shell hiện tại.

### Bài 3. Quan sát PowerShell scope và PID

~~~powershell
$message = 'parent'
Write-Output "PID=$PID, message=$message"
& { $message = 'child-scope'; Write-Output "PID=$PID, message=$message" }
Write-Output "PID=$PID, message=$message"
pwsh -NoProfile -NonInteractive -Command 'Write-Output "PID con=$PID"'
~~~

**Kỳ vọng:** script block sau <code>&</code> vẫn có PID như shell cha nhưng không giữ thay đổi <code>child-scope</code> sau khi trở lại; tiến trình gọi bằng <code>pwsh</code> có PID riêng.

### Bài 4. Trả mã thất bại qua Bash con

Tạo file <code>check-child.sh</code>:

~~~bash
#!/usr/bin/env bash
set -u

printf 'PID cua script: %s\n' "$BASHPID"

if bash -c 'printf "Child dang chay\n"; exit 5'; then
  printf 'Child thanh cong\n'
else
  status=$?
  printf 'Child that bai: exit=%s\n' "$status" >&2
  exit "$status"
fi
~~~

Chạy:

~~~bash
bash ./check-child.sh
status=$?
printf 'Caller nhan exit=%s\n' "$status"
~~~

**Kỳ vọng:** caller nhận mã 5. Đổi <code>exit 5</code> thành <code>exit 0</code>, chạy lại và so sánh nhánh <code>if</code> được thực hiện.

### Bài 5. Trả mã thoát qua PowerShell con

~~~powershell
pwsh -NoProfile -NonInteractive -Command 'exit 5'
$status = $LASTEXITCODE
Write-Output "Ma thoat cua PowerShell con: $status"
~~~

**Kỳ vọng:** hiển thị 5 và PowerShell cha vẫn tiếp tục. Đổi mã thành 0 và dùng <code>if</code> để in trạng thái thành công hoặc thất bại.

## 11. Checklist khi chạy shell con trong thực tế

| Câu hỏi cần trả lời | Quyết định thực thi |
| --- | --- |
| Cần tiến trình mới hay chỉ scope mới? | <code>bash</code>, Bash subshell, <code>pwsh</code> hay PowerShell script block |
| Thay đổi biến/<code>cd</code> cần tồn tại trong caller? | Nếu có, phải thực hiện ở caller hoặc chọn cơ chế nạp vào scope hiện tại phù hợp |
| Dùng shell nào? | Chọn Bash, <code>sh</code> hoặc PowerShell và cú pháp đúng |
| Các công cụ và PATH đến từ đâu? | Khai báo/kiểm tra trong môi trường được khởi chạy |
| Cha phải chờ con? | Đồng bộ, <code>wait</code> hoặc công cụ job tương ứng |
| Thành công được xác định thế nào? | Kết quả đầu ra, stderr và mã thoát rõ ràng |
| Ai quản lý dừng và dọn dẹp? | <code>exit</code>, timeout, hủy và cơ chế cleanup phù hợp |

## 12. Tự kiểm tra kiến thức

1. **Gõ <code>bash</code> trong Bash có tạo tab Terminal mới không?** Không. Thường nó tạo shell con trong cùng terminal.
2. **Vì sao <code>cd</code> trong <code>bash ./task.sh</code> không làm đổi thư mục của caller?** Vì lệnh chạy trong tiến trình có trạng thái thư mục riêng.
3. **<code>( ... )</code> và <code>{ ...; }</code> trong Bash khác nhau thế nào?** Nhóm đầu tạo subshell environment; nhóm sau chạy trong shell hiện tại ở ngữ cảnh thông thường.
4. **Toán tử <code>&</code> trong PowerShell có tự tạo tiến trình mới không?** Không. Nó có thể gọi script block trong scope con của cùng tiến trình.
5. **Tại sao cần lưu <code>$?</code> hoặc <code>$LASTEXITCODE</code> ngay sau lời gọi?** Vì các lệnh tiếp theo có thể cập nhật trạng thái quan sát được.
6. **Ctrl+C có tương đương <code>exit</code> không?** Không. Ctrl+C thường ngắt foreground process group trong terminal kiểu Unix; <code>exit</code> yêu cầu kết thúc shell hiện tại.
7. **Khi nào dùng <code>exec</code>?** Khi cần thay thế tiến trình shell hiện tại bằng chương trình mới thay vì quay lại thực thi phần lệnh sau.

---

**Ghi nhớ:** Mở shell con tạo một ngữ cảnh thực thi riêng về tiến trình, thường kế thừa môi trường ban đầu nhưng không truyền ngược thay đổi biến và thư mục. Khi kết thúc phiên, cần biết mình đang ở shell cha, shell con hay chỉ một scope/subshell; chọn <code>exit</code>, <code>return</code>, <code>exec</code> theo mục đích và kiểm tra mã thoát của tiến trình được gọi trong automation.
