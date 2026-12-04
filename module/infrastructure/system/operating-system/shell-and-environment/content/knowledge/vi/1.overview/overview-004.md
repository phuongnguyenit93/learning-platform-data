# Quan hệ giữa shell, tiến trình và môi trường thực thi

## 1. Vì sao cần hiểu mối quan hệ này?

Khi gõ `python app.py`, `git status` hay chạy một script trong terminal, chúng ta thường nói ngắn gọn là “shell chạy lệnh”. Trên thực tế có nhiều thành phần phối hợp: terminal nhận và hiển thị tương tác; shell phân tích lệnh; hệ điều hành quản lý tiến trình, bộ nhớ và quyền truy cập; còn chương trình được gọi chạy trong một **môi trường thực thi** cụ thể. Hiểu ranh giới giữa các thành phần giúp giải thích những tình huống rất thường gặp:

- Đã đặt biến trong một cửa sổ terminal nhưng chương trình chạy ở cửa sổ khác không nhìn thấy.
- Script `cd` sang thư mục mới nhưng sau khi kết thúc, shell ban đầu vẫn ở thư mục cũ.
- Chương trình con đọc được biến môi trường của cha, nhưng thay đổi trong chương trình con không “chảy ngược” về cha.
- Lệnh trong pipeline thất bại nhưng trạng thái cuối cùng vẫn có thể là thành công.
- Cùng một câu lệnh hoạt động trên Bash nhưng có hành vi khác trên PowerShell.

Đây là nền tảng của việc làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát, quản lý tiến trình và tự động hóa có thể kiểm tra.

## 2. Phân biệt terminal, shell, chương trình và tiến trình

**Terminal** là giao diện để nhập lệnh và xem kết quả (ví dụ Windows Terminal, một cửa sổ terminal trên Linux/macOS). **Shell** là chương trình đọc và diễn giải lệnh, chẳng hạn Bash hoặc PowerShell. **Chương trình** là mã có thể thực thi; **tiến trình (process)** là một phiên bản chương trình đang thực thi, có định danh và tài nguyên do hệ điều hành quản lý.

Một tiến trình thường có:

| Thành phần | Ý nghĩa thực tế |
| --- | --- |
| PID, PPID | Mã định danh tiến trình và mã tiến trình cha; hữu ích khi truy vết ai khởi chạy ai. |
| Môi trường (environment) | Tập biến `TÊN=giá_trị` mà chương trình có thể đọc, ví dụ `PATH`, `HOME`, `TEMP`. |
| Thư mục làm việc hiện tại | Mốc để diễn giải nhiều đường dẫn tương đối như `./logs/app.log`. |
| Luồng vào/ra | Đầu vào chuẩn (stdin), đầu ra chuẩn (stdout), đầu lỗi chuẩn (stderr). |
| Danh tính và quyền | Người dùng, nhóm, quyền truy cập tệp/tài nguyên; tiến trình con không tự có thêm quyền. |
| Trạng thái kết thúc | Mã thoát (exit code) và các thông tin kết thúc tiến trình. |

Sơ đồ dưới đây mô tả một lần nhập lệnh tương tác ở mức khái niệm:

```mermaid
flowchart TD
    A["Người dùng"] --> B["Terminal"]
    B --> C["Shell: Bash hoặc PowerShell"]
    C --> D{"Loại lệnh?"}
    D -->|Builtin, hàm, cmdlet| E["Thực hiện trong ngữ cảnh shell"]
    D -->|Chương trình bên ngoài| F["Khởi chạy tiến trình khác"]
    E --> G["Kết quả / trạng thái shell"]
    F --> H["Chương trình sử dụng môi trường được kế thừa"]
    H --> G
    G --> B
```

Hệ điều hành cung cấp cơ chế tạo, lập lịch, cấp tài nguyên và kết thúc tiến trình. Shell cũng là một tiến trình do hệ điều hành chạy; terminal chỉ là một cách tương tác với nó. Khi chạy shell trong CI, cron hoặc tác vụ tự động, có thể **không có terminal tương tác** nào.

> Phân biệt quan trọng: **một lệnh không nhất thiết tạo ra một tiến trình mới**. Chẳng hạn `cd` và `export` trong Bash là builtin, làm thay đổi trạng thái của shell hiện tại. Trong PowerShell, nhiều cmdlet chạy trong chính tiến trình PowerShell. Ngược lại, chương trình bên ngoài như `git` thường được khởi chạy thành tiến trình riêng.

## 3. Shell khởi chạy chương trình như thế nào?

Xét lệnh Bash:

```bash
git status
```

Luồng xử lý về mặt ý tưởng:

1. Shell đọc lệnh, phân tích cú pháp, thực hiện các phép mở rộng phù hợp và xác định `git` là lệnh nào.
2. Nếu đó là chương trình bên ngoài, shell yêu cầu hệ điều hành thực thi chương trình. Trên Unix, việc này thường liên quan đến các cơ chế `fork`/`exec`; trên Windows có cơ chế tạo tiến trình như `CreateProcess`. Chi tiết tối ưu có thể khác theo shell.
3. Tiến trình mới nhận ngữ cảnh khởi tạo: đối số lệnh, môi trường, thư mục làm việc, các luồng vào/ra và quyền thích hợp.
4. Chương trình thực thi rồi kết thúc hoặc tiếp tục chạy; shell có thể đợi, hoặc để công việc chạy nền tùy cách gọi.
5. Shell nhận thông tin hoàn tất, cập nhật trạng thái lệnh và tiếp tục nhận lệnh khác.

Không nên đồng nhất **lệnh**, **script**, **shell** và **tiến trình**. Một script Bash được chạy bằng `bash script.sh` thường được thực thi bởi một tiến trình Bash khác. Nhưng các dòng được `source script.sh` sẽ chạy trong ngữ cảnh shell gọi nó. Vì vậy, tác động đến biến và thư mục có thể rất khác nhau.

### Tiến trình cha và con

Khi một tiến trình khởi tạo tiến trình khác, ta thường gọi chúng là **cha** và **con**. Quan hệ đó hữu ích cho việc theo dõi cây tiến trình, nhưng không hàm ý rằng hai tiến trình chia sẻ một vùng biến có thể chỉnh sửa hai chiều.

Ví dụ trên Bash (Linux/macOS):

```bash
printf 'PID shell = %s, PPID = %s\n' "$$" "$PPID"
ps -o pid,ppid,comm -p "$$"

sleep 2 &
child_pid=$!
printf 'PID lệnh chạy nền = %s\n' "$child_pid"
wait "$child_pid"
```

- `$$` thường biểu thị PID của shell đang sử dụng; `$PPID` là PID cha của shell đó.
- `&` đặt công việc vào nền trong Bash; `$!` lấy PID công việc chạy nền gần nhất theo ngữ cảnh shell.
- `wait` đợi công việc hoàn tất. Đây là cơ chế điều phối của shell, không phải thuộc tính của ký tự `&` trong mọi ngôn ngữ shell.

Trên PowerShell chạy trong Windows:

```powershell
$PID
Get-Process -Id $PID
Get-CimInstance Win32_Process -Filter "ProcessId = $PID" |
    Select-Object ProcessId, ParentProcessId, Name
```

`$PID` là PID của tiến trình PowerShell; truy vấn CIM ở ví dụ trên lấy thêm PID cha. Trong PowerShell, ký tự `&` là **toán tử gọi lệnh**, không tương đương với cú pháp chạy nền `&` của Bash. Có thể dùng `Start-Process` để khởi chạy một tiến trình hoặc `Start-Job` để tạo công việc nền tùy mục đích.

## 4. Môi trường thực thi: những gì một tiến trình “mang theo”

Môi trường thực thi không chỉ là tên shell. Với cùng một chương trình, kết quả có thể khác do **biến môi trường**, **thư mục hiện tại**, **đối số**, **quyền truy cập**, **luồng vào/ra** hoặc **phiên bản công cụ**. Hai lệnh `python app.py` gõ ở hai nơi có thể chọn hai trình thông dịch khác nhau hoặc đọc hai tệp cấu hình khác nhau.

### 4.1. Biến shell khác biến môi trường

Trong Bash, một biến shell chưa `export` chỉ thuộc ngữ cảnh shell; chương trình được khởi chạy sau đó không tự động nhận biến này qua môi trường. `export` đánh dấu biến để được đưa vào môi trường của các chương trình con.

```bash
unset LESSON_STAGE
LESSON_STAGE=demo

bash -c 'printf "Truoc export: %s\n" "${LESSON_STAGE:-khong_co}"'
# Trước export: khong_co

export LESSON_STAGE
bash -c 'printf "Sau export: %s\n" "$LESSON_STAGE"'
# Sau export: demo

unset LESSON_STAGE
```

`bash -c` chạy một phiên Bash khác với lệnh truyền vào. Có thể đặt biến cho **một** lần gọi mà không thay đổi biến của shell cha:

```bash
APP_MODE=staging bash -c 'printf "APP_MODE=%s\n" "$APP_MODE"'
printf 'APP_MODE o shell cha: %s\n' "${APP_MODE:-chua_dat}"
```

Trong PowerShell, biến thông thường như `$stage` và biến môi trường như `$env:LESSON_STAGE` là hai loại khác nhau:

```powershell
$stage = 'demo'                 # Biến PowerShell thông thường
$env:LESSON_STAGE = 'demo'      # Biến môi trường của tiến trình PowerShell
cmd.exe /c 'echo %LESSON_STAGE%'  # Chương trình con trên Windows thấy "demo"
Remove-Item Env:LESSON_STAGE
```

Lưu ý: truy cập biến môi trường trên Windows thường không phân biệt chữ hoa/chữ thường, còn trên Unix thì có phân biệt. Cách lưu biến vào thiết lập người dùng hoặc hệ thống là một thao tác khác với việc đặt biến cho **phiên shell hiện tại**.

### 4.2. Kế thừa đi xuống, không tự đồng bộ ngược lên

Tại thời điểm khởi chạy, tiến trình con thường nhận **bản sao giá trị môi trường** của tiến trình cha (có thể có các biến được sửa đổi riêng cho lần khởi chạy). Sau đó hai tiến trình quản lý môi trường riêng. Việc con đổi một biến không làm môi trường của cha tự thay đổi.

```bash
export APP_MODE=staging
bash -c 'export APP_MODE=production; printf "Con: %s\n" "$APP_MODE"'
printf 'Cha: %s\n' "$APP_MODE"
# Con: production
# Cha: staging
unset APP_MODE
```

Tương tự, nếu đặt biến môi trường trong cửa sổ terminal A, cửa sổ terminal B **đã chạy từ trước** sẽ không tự nhận cập nhật. Một cửa sổ mới có nhận giá trị hay không phụ thuộc vào tiến trình nào khởi chạy nó và cách môi trường được cấu hình.

Biến môi trường thường được dùng cho cấu hình tiến trình như `PATH`, `LANG`, `HTTP_PROXY`, `CI` hoặc `APP_MODE`. Chúng **không phải kho bí mật an toàn**: một số công cụ chẩn đoán, log hoặc tiến trình con có thể quan sát giá trị được truyền. Tránh in token/mật khẩu ra terminal và tránh vô tình truyền chúng cho chương trình không cần dùng.

### 4.3. Thư mục làm việc hiện tại cũng thuộc ngữ cảnh tiến trình

Đường dẫn `./config.yml` thường được hiểu theo thư mục làm việc hiện tại của tiến trình, chứ không nhất thiết theo vị trí file script.

Ví dụ Bash trên hệ Unix:

```bash
pwd
( cd /tmp && pwd )      # Thay đổi thư mục trong subshell
pwd                    # Shell bên ngoài vẫn ở vị trí ban đầu
```

Cặp ngoặc tròn `( ... )` tạo ngữ cảnh subshell trong Bash. Thao tác `cd` ở đó không thay đổi thư mục làm việc của shell bên ngoài. Ngược lại, `cd /tmp` gõ trực tiếp trong shell sẽ thay đổi vị trí của chính shell đó.

Trong PowerShell:

```powershell
Get-Location
Push-Location $env:TEMP  # Ví dụ trên Windows
Get-Location
Pop-Location            # Quay về vị trí trước đó
```

PowerShell còn có các *provider* (ví dụ `Env:`), nên `Get-Location` có thể hiển thị vị trí trong một provider thay vì thư mục hệ thống tệp. Khi gọi chương trình bên ngoài, cần chú ý đường dẫn tệp thực sự mà tiến trình đó nhận.

### 4.4. `PATH` quyết định tìm chương trình ở đâu

Khi gọi `git` không kèm đường dẫn tuyệt đối, shell sẽ xác định lệnh theo thứ tự ưu tiên riêng (alias/hàm/builtin/chương trình...) và tìm tệp thực thi trong các thư mục thích hợp, thường dựa vào `PATH`.

```bash
command -v git
type cd
printf '%s\n' "$PATH"
```

```powershell
Get-Command git
Get-Command Set-Location
$env:PATH -split [System.IO.Path]::PathSeparator
```

Trên Unix, các phần tử `PATH` thường phân tách bởi `:`; trên Windows là `;`. Đổi `PATH` ở một shell thường ảnh hưởng tới việc dò lệnh trong shell đó và các tiến trình khởi chạy về sau, không đổi các tiến trình đã hoạt động. Việc đưa thư mục không đáng tin lên đầu `PATH` có thể khiến gọi nhầm chương trình.

## 5. Ba luồng chuẩn kết nối shell với tiến trình

Phần lớn chương trình dòng lệnh sử dụng ba luồng chuẩn:

| Luồng | Số mô tả trong Bash/Unix | Công dụng |
| --- | --- | --- |
| stdin | `0` | Đọc dữ liệu đầu vào. |
| stdout | `1` | In kết quả thông thường. |
| stderr | `2` | In lỗi, cảnh báo hoặc thông báo chẩn đoán. |

Shell có thể nối luồng này với terminal, tệp hoặc chương trình khác. Ví dụ Bash:

```bash
grep 'ERROR' app.log > errors.txt 2> grep-diagnostics.txt
cat errors.txt | sort | uniq
```

Lệnh đầu đọc `app.log`, ghi kết quả khớp vào `errors.txt` và chuyển stderr vào `grep-diagnostics.txt`. Lệnh thứ hai tạo một pipeline: stdout của mỗi lệnh trở thành stdin của lệnh kế tiếp. Dữ liệu di chuyển qua đường ống, chứ biến hoặc thư mục của các tiến trình không tự nhập làm một.

Trong Bash, các phần của pipeline thường chạy trong tiến trình/ngữ cảnh riêng; một số chế độ và tối ưu hóa của Bash có ngoại lệ. Vì vậy, không dựa vào việc một phép gán trong nhánh pipeline sẽ sửa được biến ở shell gọi. Nếu cần cập nhật biến, hãy dùng cấu trúc rõ ràng trong shell hiện tại.

PowerShell cũng có toán tử `|`, nhưng các **cmdlet PowerShell** truyền đối tượng trong pipeline, thay vì chỉ truyền dòng văn bản như nhiều công cụ Unix. Ví dụ:

```powershell
Get-Process | Where-Object { $_.CPU -gt 10 } |
    Select-Object ProcessName, CPU
```

Khi PowerShell gọi chương trình bên ngoài, dữ liệu stdin/stdout của chương trình vẫn tuân theo giao tiếp dòng lệnh của chương trình đó. Do đó cần phân biệt pipeline đối tượng PowerShell với pipeline văn bản của tiện ích native.

## 6. Mã thoát: shell biết công việc thành công bằng cách nào?

Một tiến trình dòng lệnh có thể trả **exit code** khi kết thúc. Theo quy ước phổ biến trên Unix, `0` nghĩa là thành công và giá trị khác `0` biểu thị một trạng thái không thành công hoặc kết quả đặc biệt do chương trình định nghĩa. Không nên suy đoán ý nghĩa từng mã mà không xem tài liệu chương trình (ví dụ `grep` có thể trả `1` vì không tìm thấy dòng khớp).

```bash
bash -c 'exit 7'
printf 'Ma thoat = %s\n' "$?"
# Ma thoat = 7
```

Trong Bash, `$?` chứa trạng thái lệnh/pipeline vừa chạy: phải lấy ngay trước khi một lệnh khác làm thay đổi nó. Theo mặc định, trạng thái của pipeline là trạng thái của **lệnh cuối**; muốn pipeline báo lỗi khi một thành phần trả mã khác `0`, Bash hỗ trợ:

```bash
set -o pipefail
false | cat
printf 'Trang thai pipeline = %s\n' "$?"
# Trang thai pipeline = 1
```

`pipefail` trả trạng thái khác `0` của lệnh ngoài cùng bên phải bị lỗi (nếu có). Nó hữu ích khi chạy script tự động, nhưng vẫn cần hiểu mã đặc biệt của từng lệnh.

Trong PowerShell trên Windows, có thể đọc mã thoát gần nhất của **chương trình native** bằng `$LASTEXITCODE`:

```powershell
cmd.exe /c 'exit /b 7'
$LASTEXITCODE  # 7
```

`$?` của PowerShell biểu thị trạng thái thành công/thất bại của thao tác vừa thực hiện dưới dạng Boolean; không đồng nghĩa với mã số trong `$LASTEXITCODE`. Các cmdlet có cơ chế lỗi riêng và có thể phát sinh lỗi không kết thúc hoặc lỗi kết thúc; khi tự động hóa cần quyết định rõ loại lỗi nào phải dừng script.

## 7. Shell cha, shell con và phạm vi thực thi script

Câu hỏi then chốt khi script thay đổi biến, alias hoặc thư mục là: **nó chạy trong shell hiện tại, trong phạm vi script, hay trong một tiến trình mới?**

| Tình huống | Bash | PowerShell |
| --- | --- | --- |
| Thay đổi thư mục của shell đang thao tác | `cd /duong-dan` | `Set-Location C:\\thu-muc` |
| Chạy script trong một tiến trình shell mới | `bash script.sh` | Có thể khởi chạy `pwsh -File .\\script.ps1` (PowerShell 7) hoặc `powershell.exe -File ...` (Windows PowerShell) |
| Nạp script trong ngữ cảnh gọi | `source script.sh` hoặc `. script.sh` | `. .\\script.ps1` (dot-sourcing) |
| Gọi chương trình ngoài | `git status` | `git status` hoặc `& git status` |

Với Bash, `bash script.sh` tạo tiến trình shell riêng nên `cd`, biến chưa/đã export và trạng thái shell của tiến trình đó không quay ngược về shell cha. Ngược lại, `source` thực thi nội dung script **ngay trong shell hiện tại**, vì vậy có thể cố ý cập nhật môi trường làm việc của shell đang dùng.

Với PowerShell cần phân biệt **scope** và **process**:

- `& .\\script.ps1` chạy script trong phạm vi script của cùng tiến trình PowerShell, nên biến PowerShell thông thường trong script thường không xuất hiện ở phạm vi gọi.
- `. .\\script.ps1` (có dấu chấm, khoảng trắng, rồi đường dẫn) nạp vào scope gọi, thường dùng khi cần khai báo hàm/biến cho phiên làm việc.
- Biến `$env:NAME` thuộc môi trường của **tiến trình**. Vì vậy, một script được gọi bằng `& .\\script.ps1` vẫn có thể thay đổi `$env:NAME` của phiên PowerShell hiện tại; chỉ việc khởi chạy PowerShell thành **tiến trình mới** mới tạo ranh giới kế thừa môi trường tương tự Bash con.

Điểm khác này giải thích vì sao suy luận “script có scope riêng nên mọi thay đổi môi trường đều mất” là không đúng với PowerShell.

## 8. Vòng đời và điều phối tiến trình

Shell thường làm việc với một lệnh foreground tại một thời điểm: đợi nó hoàn tất rồi trả lại prompt. Một số shell hỗ trợ job control để chuyển lệnh ra nền và đợi hoặc gửi tín hiệu đến tiến trình. Trên Unix, `Ctrl+C` tại terminal thường khiến hệ thống gửi `SIGINT` tới nhóm tiến trình foreground; chương trình có thể xử lý tín hiệu này. Việc đóng terminal và xử lý tiến trình nền phụ thuộc shell, hệ điều hành và cách tách phiên.

Ví dụ Bash:

```bash
sleep 3 &
job_pid=$!
jobs -l
wait "$job_pid"
```

Ví dụ PowerShell trên Windows:

```powershell
$p = Start-Process -FilePath 'cmd.exe' -ArgumentList '/c', 'exit /b 0' -PassThru -Wait
$p.ExitCode
```

Đừng nhầm “lệnh chạy nền” với “lệnh không còn phụ thuộc phiên shell”. Một tiến trình nền có thể vẫn liên quan tới terminal, luồng I/O hoặc vòng đời tiến trình cha; khi chạy dịch vụ dài hạn cần dùng cơ chế quản lý dịch vụ hoặc job của môi trường triển khai.

## 9. Các tình huống chẩn đoán thường gặp

| Hiện tượng | Nguyên nhân nên kiểm tra | Cách tiếp cận |
| --- | --- | --- |
| `command not found` / `not recognized` | Chương trình chưa cài, `PATH` không chứa thư mục cần thiết, tên/đường dẫn sai. | Kiểm tra `command -v` hoặc `Get-Command`; xác nhận đường dẫn thực thi. |
| Script chạy đúng khi gọi tay, sai trong CI | Khác shell, `PATH`, biến môi trường, thư mục làm việc, quyền hoặc phiên bản công cụ. | In các giá trị **không nhạy cảm** cần thiết và ghi rõ shell/phiên bản. |
| Export biến rồi một terminal cũ không thấy | Các tiến trình có môi trường riêng; terminal cũ không được đồng bộ. | Cấu hình đúng nơi khởi tạo tiến trình và mở phiên mới nếu cần. |
| `cd` trong script không tác động terminal gọi | Script chạy ở tiến trình shell con. | Dùng `source` trong Bash nếu chủ đích là thay đổi shell hiện tại. |
| Pipeline tạo kết quả nhưng bỏ sót lỗi ở bước giữa | Mã thoát chỉ phản ánh lệnh cuối trong cấu hình mặc định của Bash. | Dùng `pipefail` khi phù hợp, kiểm tra mã thoát các bước. |
| PowerShell không nhận `&` như Bash chạy nền | Cú pháp `&` của PowerShell là toán tử gọi. | Xác định rõ shell; dùng `Start-Process`/`Start-Job` khi cần. |

Khi điều tra, hãy ghi lại **lệnh thực tế**, shell và phiên bản, thư mục làm việc, đường dẫn chương trình, trạng thái thoát cùng các biến môi trường liên quan (ẩn giá trị nhạy cảm). Những dữ kiện này giúp tái hiện lỗi có hệ thống hơn việc chỉ đọc thông báo từ terminal.

## 10. Thực hành nhỏ: dự đoán trước khi chạy

### Bài tập A — Môi trường không truyền ngược

Chạy trong Bash:

```bash
export LAB_COLOR=blue
bash -c 'export LAB_COLOR=red; printf "child=%s\n" "$LAB_COLOR"'
printf 'parent=%s\n' "$LAB_COLOR"
unset LAB_COLOR
```

**Dự đoán:** chương trình con in `child=red`, shell cha in `parent=blue`. Lý do: con nhận giá trị ban đầu, sau đó sửa bản môi trường của riêng mình.

### Bài tập B — Vị trí hiện tại thuộc tiến trình nào?

Trong Bash trên Unix:

```bash
start_dir=$PWD
( cd /tmp && printf 'subshell=%s\n' "$PWD" )
printf 'parent=%s\n' "$PWD"
```

**Dự đoán:** dòng `subshell` là `/tmp`; dòng `parent` vẫn là thư mục đã lưu ở `start_dir`. Nếu cần một script đổi thư mục của phiên Bash đang mở, phải chạy nội dung trong ngữ cảnh phiên đó.

### Bài tập C — Kiểm tra mã thoát của pipeline

Trong Bash:

```bash
set +o pipefail
false | cat
printf 'mac dinh=%s\n' "$?"

set -o pipefail
false | cat
printf 'co pipefail=%s\n' "$?"
```

**Dự đoán:** trường hợp mặc định thường in `0` vì `cat` hoàn tất thành công; với `pipefail` in `1` do `false` trả mã `1`. Thao tác này sửa tùy chọn của **shell hiện tại**; khi thực hành trong phiên riêng có thể dùng `set +o pipefail` để khôi phục hành vi mặc định.

## 11. Ghi nhớ mô hình khi tự động hóa

Một phép kiểm tra nhanh trước khi viết script là xác định **ai phân tích lệnh**, **ai thực sự chạy lệnh**, **môi trường lấy từ đâu**, **đường dẫn tương đối bắt đầu ở đâu**, **stdout/stderr đi về đâu** và **lỗi được báo qua cơ chế nào**. Chỉ cần làm rõ sáu điểm này đã có thể tránh phần lớn lỗi do nhầm ranh giới giữa shell và tiến trình.

Shell là công cụ điều phối: nó phân tích cú pháp, quản lý trạng thái phiên, khởi chạy chương trình và kết nối các luồng. Tiến trình là đơn vị thực thi do hệ điều hành quản lý; mỗi tiến trình có môi trường và thư mục làm việc riêng. Môi trường thường được truyền từ cha sang con lúc khởi tạo, trong khi thay đổi ở con không tự cập nhật cha. Bash và PowerShell đều tuân theo các nguyên lý này nhưng khác về scope, builtins/cmdlets, pipeline và cú pháp; vì vậy một script an toàn phải nêu rõ shell đích và kiểm tra trạng thái thực thi đúng cách.
