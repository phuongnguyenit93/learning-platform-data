# Rủi ro phân tích nhiều lần khi lồng CMD với shell khác

> **Chương:** CMD và batch
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Một script PowerShell nhận đường dẫn do người dùng chọn rồi ghép thành `cmd.exe /c "some-tool ..."`; lệnh chạy tốt khi đường dẫn là `C:\Data\report.txt`, nhưng thất bại nếu có dấu cách, `%`, `!`, `&`, dấu nháy hoặc dấu ngoặc. Đôi lúc nó còn thực thi **thêm một lệnh** mà lập trình viên không định gọi. Một script Python có thể gặp sự cố tương tự nếu chuyển từ `subprocess.run([exe, arg], shell=False)` sang `shell=True` chỉ để “sửa lỗi tìm lệnh”.

Vấn đề nằm ở **nhiều tầng phân tích cú pháp** (*multiple parsing layers*). Một shell phân tích câu lệnh đầu tiên để tạo đối số. Nếu đối số ấy lại là **mã lệnh** dành cho `cmd.exe /c`, CMD sẽ phân tích lần nữa: nhận biết `&`, `|`, `>`, `<`, `&&`, `||`, dấu ngoặc, mở rộng `%VARIABLE%`, và có thể xử lý `!VARIABLE!` khi delayed expansion được bật. Batch có các ngữ cảnh phân tích thêm như `call` và `for /f`. Dấu nháy hoặc escape đúng ở **tầng ngoài** không tự bảo đảm dữ liệu vẫn an toàn tại **tầng trong**.

Bài học hướng dẫn cách xác định từng tầng, cách chứng minh phần nào là **code**, phần nào là **data**, vì sao không có “một công thức thêm quote” cho mọi kiểu lồng CMD với PowerShell/Bash/Python/Node.js/CI, và cách chuyển sang giao diện rõ ràng hơn: **gọi executable trực tiếp, truyền đối số có ranh giới, hoặc dùng API, file và `stdin` theo hợp đồng**.

Các ví dụ an toàn chỉ dùng `echo`, `ver`, môi trường tạm, file giả định và công cụ quan sát. Không cần xóa file, thay Registry, đổi quyền, tải script hay chạy mã không tin cậy để hiểu lỗi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích thế nào là **parse một lần** và **parse lại** khi một shell gọi shell khác.
2. Vẽ được đường đi từ PowerShell/Bash/Python đến `cmd.exe`, rồi đến `.bat`/`.cmd` hoặc `.exe`.
3. Phân biệt **chuỗi dữ liệu** với **chuỗi mã lệnh** ở mỗi tầng.
4. Nhận diện các ký tự có ý nghĩa ở CMD: `&`, `|`, `<`, `>`, `^`, `"`, `(`, `)`, `%` và `!` trong ngữ cảnh phù hợp.
5. Hiểu vì sao quote trong PowerShell không tự bảo vệ nội dung khi CMD tiếp tục parse.
6. Phân biệt **PowerShell argument passing** với **CMD command-text parsing**.
7. Nêu sự khác nhau giữa `cmd.exe /c`, `/k`, `/d`, `/s`, `/v:on`.
8. Hiểu percent expansion, delayed expansion và quy tắc khối `(...)` của batch.
9. Nhận biết vì sao `call` có thể làm phát sinh một lượt expansion bổ sung.
10. Hiểu rằng `for /f ... in ('command')` có thể chạy một command thông qua CMD khác.
11. Phân tích rủi ro khi truyền dữ liệu có `%NAME%`, `!NAME!`, dấu quote hoặc `&`.
12. Phân biệt chạy executable `.exe` trực tiếp với gọi wrapper `.cmd`/`.bat`.
13. Biết giới hạn của PowerShell `--%`, `Start-Process -ArgumentList` và cách escape thủ công.
14. Gọi chương trình native trực tiếp từ PowerShell bằng `& $exe @args` khi thích hợp.
15. Gọi executable bằng Python `subprocess.run([...], shell=False)` và Node.js `spawn(file,args)` khi không cần CMD.
16. Chọn API filesystem thay cho `cmd /c dir`, `copy`, `del` khi mục tiêu là xử lý dữ liệu.
17. Sử dụng file/stdin có hợp đồng thay vì chèn dữ liệu không tin cậy vào chuỗi command.
18. Thu đúng mã thoát qua `$LASTEXITCODE`, `ERRORLEVEL`, `returncode` hoặc process exit status.
19. Thiết kế lab quan sát parse nhiều tầng nhưng không gây tác dụng phụ.
20. Viết checklist chống command injection trong task automation Windows.

## 2. Khi nào xảy ra nhiều tầng phân tích?

Một ví dụ gọi trực tiếp native executable từ PowerShell:

```powershell
$exe = 'C:\TrustedTools\reader.exe'
$path = 'C:\Reports\annual report.csv'

& $exe '--input' $path
```

Ở đây PowerShell phân tích cú pháp của chính nó và chuyển các giá trị argument tới executable. Sau đó **ứng dụng đích** có thể diễn giải các options `--input` và đường dẫn. Không nhất thiết có một shell CMD ở giữa.

Một ví dụ khác:

```powershell
& $env:ComSpec '/d' '/c' 'echo Hello'
```

PowerShell tạo lời gọi tới **CMD executable**, và giá trị sau `/c` trở thành một **command text** mà CMD phải phân tích tiếp. Nếu phần text có dữ liệu động, dữ liệu ấy có nguy cơ biến thành **cú pháp lệnh của CMD**.

Khác biệt cốt lõi không phải “PowerShell hay CMD tốt hơn”, mà là **đối số có tiếp tục được coi là dữ liệu không**, hay đã trở thành chương trình nguồn để parser khác chạy tiếp.

## 3. Sơ đồ các tầng parse

```mermaid
flowchart TD
    U["Giá trị ban đầu\nđường dẫn / tên / input"] --> O["Shell hoặc ứng dụng ngoài\nPowerShell / Bash / Python / CI"]
    O --> D{"Cách gọi đích?"}
    D -->|"Executable trực tiếp + args"| EX["Native executable\nparser option riêng"]
    D -->|"Chuỗi command cho cmd /c"| CMD["CMD parse lần nữa\n%, !, ^, &, |, <, >, quotes"]
    CMD --> B{"Đích tiếp theo?"}
    B -->|".exe"| EX
    B -->|".bat / .cmd"| BAT["Batch parser\nkhối, for, call, expansion"]
    BAT --> EX
    EX --> R["Dữ liệu đã được hiểu\nvà mã thoát"]
```

Từ sơ đồ, ta thấy **cùng một biến `$inputPath` có thể đi qua những luật khác nhau** tùy cách ứng dụng khởi chạy process.

### Câu hỏi chẩn đoán quan trọng

Ở **mỗi mũi tên**, hãy hỏi: “Giá trị này vẫn là một phần tử argument, hay đã bị nhét vào **string chứa code** để một parser khác diễn giải?”

## 4. CMD parser có những ký tự đặc biệt nào?

Trong command text do CMD xử lý, các ký tự sau có thể có vai trò cú pháp:

| Ký tự/cấu trúc | Vai trò trong ngữ cảnh CMD |
| --- | --- |
| `&` | Ngăn cách các command. |
| `&&` | Chạy command sau nếu command trước thành công theo status. |
| `||` | Chạy command sau nếu command trước thất bại theo status. |
| `|` | Tạo pipeline giữa các command. |
| `>` và `>>` | Redirect stdout sang file, có thể ghi đè/nối thêm. |
| `<` | Redirect stdin từ file. |
| `2>&1` | Redirect stderr tới đích stdout theo thứ tự diễn giải. |
| `(` và `)` | Nhóm command, điều kiện và block. |
| `^` | Ký tự escape của CMD trong nhiều ngữ cảnh. |
| `"` | Tham gia xử lý chuỗi có dấu cách và cách CMD truyền phần command. |
| `%NAME%` | Mở rộng biến môi trường theo quy tắc percent expansion. |
| `!NAME!` | Mở rộng biến khi delayed expansion được bật. |
| `%%F` | Biến vòng lặp `for` trong file batch. |

**Chú ý:** Luật chính xác phụ thuộc việc token nằm trong **cặp quote**, khối ngoặc, file batch, command line tương tác, delayed expansion, tầng `call` và số lần parser chạy. Không có danh sách “escape mọi ký tự một lần là xong” áp dụng được cho tất cả.

## 5. Quan sát một dấu `&` bị CMD hiểu như cú pháp

Trong **CMD**:

```cmd
echo FIRST & echo SECOND
```

CMD nhận hai command nội bộ, nên thường in:

```text
FIRST
SECOND
```

Đây là ví dụ vô hại nhưng cho thấy rõ: ký tự `&` là **điều khiển**, không còn là ký tự dữ liệu.

Ngược lại, nếu một executable thật nhận chuỗi `FIRST & SECOND` qua một argument đã được truyền đúng, chính nó quyết định việc sử dụng chuỗi ấy. Một ứng dụng đọc text không bắt buộc diễn giải dấu `&` thành command.

### Bài học

Dữ liệu có dấu `&` không “độc hại” tự thân. **Đưa dữ liệu đó vào vị trí source code của CMD** mới tạo ra rủi ro.

## 6. Thử một lần gọi `cmd /c` từ PowerShell

Trong PowerShell trên Windows:

```powershell
& $env:ComSpec '/d' '/c' 'echo FIRST & echo SECOND'
$rc = $LASTEXITCODE
Write-Output "CMD exit: $rc"
```

Câu lệnh PowerShell có một string `'echo FIRST & echo SECOND'`; PowerShell không dùng dấu `&` **bên trong string literal ấy** làm toán tử gọi. Nhưng CMD nhận **nội dung string** và diễn giải dấu `&` như dấu phân cách command.

Đó chính là **phân tích nhiều lần**.

### Vì sao dấu nháy đơn không còn bảo vệ khi tới CMD?

Dấu nháy đơn là **cú pháp của PowerShell** nhằm tạo một string. Nó không được tự động chuyển thành một lớp bảo vệ nguyên vẹn cho CMD command text. Khi tới CMD, ứng dụng đích nhìn thấy **nội dung giá trị**, không phải lời hứa “giữ mọi ký tự literal” từ shell trước.

## 7. Dữ liệu và code phải có ranh giới rõ

Một API tốt có dạng:

```text
executable + ["--input", <path value>]
```

trong đó `<path value>` là **một argument**.

Một API dễ gặp rủi ro có dạng:

```text
cmd.exe /c + "program --input " + <path value>
```

vì dữ liệu được ghép vào **mã lệnh hoàn chỉnh**.

### Nguyên tắc bảo vệ

- Không xây command text từ dữ liệu không tin cậy khi có API argv.
- Không dùng `Invoke-Expression` hoặc `shell=True` chỉ để giữ khoảng trắng.
- Không giả định quote/escape của shell ngoài còn hiệu lực sau khi shell trong parse lại.
- Nếu buộc phải dùng một shell, giới hạn command text là **hằng số do chương trình kiểm soát** và truyền input qua kênh dữ liệu tách biệt.
- Nếu công cụ chỉ hỗ trợ command text, phải xác định chính xác luật của **mọi tầng**, validate input theo contract và xem đó là trường hợp rủi ro cao.

## 8. PowerShell phân tích chuỗi trước, CMD phân tích nội dung sau

Ví dụ:

```powershell
$label = 'monthly report'
$commandText = "echo $label"

& $env:ComSpec '/d' '/c' $commandText
```

PowerShell:

1. Mở rộng `$label` trong chuỗi nháy kép.
2. Tạo string `echo monthly report`.
3. Gọi `cmd.exe` với `/d`, `/c` và command text.

CMD sau đó:

1. Nhận command text.
2. Diễn giải nó như một command của CMD.
3. Thực hiện built-in `echo`.

**Khi `$label` đến từ nguồn không tin cậy**, bước ghép string có thể biến text thành cú pháp CMD. Không cần chạy bất kỳ payload nguy hiểm nào để thấy rủi ro từ ví dụ `&` ở mục trước.

## 9. Quoting có tác dụng ở tầng nào?

So sánh ba kiểu:

```powershell
# A. Một string PowerShell, sau đó đưa cho CMD parse.
$line = 'echo A & echo B'
& $env:ComSpec '/d' '/c' $line
```

```powershell
# B. Hai argument của một native executable (nếu executable tồn tại).
& $exe '--name' 'A & B'
```

```powershell
# C. Một giá trị dữ liệu để dùng bằng PowerShell API.
$value = 'A & B'
Write-Output $value
```

Ở A, CMD coi `&` là cú pháp. Ở B, mục đích là truyền giá trị `A & B` cho executable trực tiếp; không có CMD ở giữa **nếu `$exe` thật sự là binary trực tiếp**. Ở C, chỉ xử lý PowerShell string.

**Không kết luận một chuỗi được quote là an toàn mà chưa kiểm tra parser kế tiếp.**

## 10. Các kiểu parse khác nhau ngay trong CMD

CMD không phải parser một lượt thuần túy. Cần phân biệt:

- Parse một **command line** đơn giản.
- Parse **compound command** trong `(...)`.
- Mở rộng **percent variable** `%NAME%`.
- Mở rộng **delayed variable** `!NAME!` khi được bật.
- Xử lý ký tự `^` ở các ngữ cảnh khác nhau.
- Dùng `call`, có thể kích hoạt expansion bổ sung.
- Đưa phần code qua `cmd /c` lồng nhiều tầng.
- Thực thi một nhánh pipeline trong CMD khác.
- Thực thi backquoted command của `for /f`.

Vì thế, ngay cả khi câu lệnh **không gọi PowerShell/Bash**, một file batch vẫn có thể gặp lỗi do **nhiều lượt diễn giải**.

## 11. `%VARIABLE%`: nguồn tạo thay đổi bất ngờ

Ví dụ CMD:

```cmd
echo %OS%
```

CMD mở rộng `%OS%` thành giá trị environment tương ứng nếu được đặt.

Trong PowerShell:

```powershell
& $env:ComSpec '/d' '/c' 'echo %OS%'
```

PowerShell giữ `%OS%` như text trong string nháy đơn; CMD **vẫn mở rộng nó** khi parse.

### Khi dữ liệu chứa dấu phần trăm

Nếu một tên hoặc path do người dùng cung cấp chứa chuỗi dạng `%NAME%`, CMD có thể hiểu nó như tham chiếu biến tại lượt parse thích hợp. Kết quả có thể:

- Mất một phần dữ liệu.
- Được thay bằng giá trị môi trường.
- Thay đổi ranh giới argument sau khi expansion.
- Trở nên khác nhau giữa laptop và CI vì environment không giống nhau.

Điều nguy hiểm là **giá trị đã được kiểm tra ở shell ngoài** không còn nguyên khi tới chương trình đích.

## 12. `%%` trong batch không phải escape chung cho mọi tầng

Trong file batch, `%%F` thường là cú pháp biến lặp của `for`:

```bat
@echo off
for %%F in (*.txt) do echo %%F
```

Trong CMD tương tác, thường dùng `%F`:

```cmd
for %F in (*.txt) do @echo %F
```

Còn `%NAME%` là environment-variable expansion. Đây là những **quy tắc theo ngữ cảnh**, không thể chỉ thay mọi `%` thành `%%` rồi mong an toàn khi command text đi qua PowerShell → CMD → batch → `call`.

### Hợp đồng đúng

Nếu ứng dụng cần chuyển một ký tự `%` literal cho executable, ưu tiên **không đi qua CMD parser**. Nếu buộc phải qua batch, cần mô tả rõ nó được cung cấp như đối số/biến/file nào và test ký tự `%` trên đường đi thực tế.

## 13. `!VARIABLE!`: delayed expansion

Trong batch, có thể bật:

```bat
@echo off
setlocal EnableDelayedExpansion
set "LAB_STATUS=before"

(
    set "LAB_STATUS=after"
    echo Delayed: !LAB_STATUS!
)

endlocal
```

Dấu `!` được sử dụng khi delayed expansion hoạt động.

### Rủi ro với dữ liệu thật

Một tên file có ký tự `!` hoặc một chuỗi dữ liệu dạng `!NAME!` có thể bị xử lý khác khi đi qua batch bật delayed expansion. Dữ liệu có thể **mất dấu chấm than hoặc bị thay** trong các ngữ cảnh CMD cụ thể.

Không nên bật `EnableDelayedExpansion` cho mọi dòng xử lý input tùy ý rồi tin rằng quote sẽ luôn giữ dữ liệu nguyên vẹn.

## 14. Percent expansion trong block ngoặc `(...)`

Một mẫu đáng thử:

```bat
@echo off
setlocal DisableDelayedExpansion
set "LAB_STATE=old"

(
    set "LAB_STATE=new"
    echo Percent inside block: %LAB_STATE%
)

echo Percent after block: %LAB_STATE%
endlocal
```

Khi CMD phân tích **cả block** trước khi chạy từng lệnh, `%LAB_STATE%` trong block có thể đã được thay bằng `old`, mặc dù dòng `set` trước câu `echo` vừa đổi giá trị.

**Không phải CMD bị chậm cập nhật biến**; đây là hệ quả của **thời điểm parsing/expansion**.

Với batch cần đọc state cập nhật trong block, có thể cân nhắc delayed expansion, nhưng phải xử lý dữ liệu chứa `!` theo hợp đồng.

## 15. `^`: ký tự escape bị tiêu thụ qua các tầng

Trong CMD, caret `^` thường dùng để escape ký tự có ý nghĩa cú pháp trong một số ngữ cảnh.

Ví dụ chạy **trực tiếp trong CMD**:

```cmd
echo A ^& B
```

trong điều kiện thông thường sẽ in một dòng có ký tự `&` literal, thay vì chạy thêm một command.

Nhưng nếu một command text lại được đưa cho **một CMD con** để parse lần nữa, số và vị trí caret cần thiết có thể đổi: **một tầng đã dùng caret để diễn giải**, tầng kế tiếp không còn thấy cùng cách biểu diễn.

### Không suy ra “double caret là đủ”

Người dùng đôi khi thử thêm `^^`, `^^^^` hoặc nhiều caret cho tới khi ví dụ nhỏ chạy được. Cách này rất khó bảo trì khi có thêm quote, block, pipeline, `call` hoặc dữ liệu động.

**Giải pháp ưu tiên:** Loại bỏ tầng CMD thừa, truyền dữ liệu tách biệt, hoặc dùng API/file/stdin. Chỉ viết escape nhiều tầng khi bắt buộc, phạm vi input bị giới hạn và có integration test theo đúng đường gọi.

## 16. Dấu nháy kép không giống dấu nháy đơn của PowerShell

Trong PowerShell:

```powershell
'hello world'
"hello world"
```

đều là cú pháp tạo chuỗi, nhưng chỉ double-quoted string thông thường mới nội suy biến.

Trong CMD, dấu nháy đơn **không** có ý nghĩa bao chuỗi giống PowerShell/Bash:

```cmd
echo 'hello world'
```

thường in cả dấu nháy đơn như ký tự dữ liệu.

### Hậu quả khi lồng shell

Nếu một wrapper PowerShell tạo chuỗi có dấu nháy đơn nhằm “quote cho CMD”, CMD không tự tôn trọng ranh giới đó theo cách PowerShell đã dùng.

**Đừng sao chép cú pháp quote từ shell này sang shell kia**. Tính đúng phải được đánh giá ở **shell thực sự parse đoạn text đó**.

## 17. `cmd.exe /c` và `/k`: command text chứ không phải argv an toàn

Trong CMD/PowerShell:

```powershell
& $env:ComSpec '/d' '/c' 'echo hello'
```

`/c` yêu cầu CMD **thực hiện command rồi kết thúc**.

```powershell
& $env:ComSpec '/d' '/k' 'echo hello'
```

`/k` yêu cầu CMD **giữ phiên sau command**, không thích hợp cho automation nếu job không có người dùng.

### Vì sao `/d` hữu ích?

`/d` vô hiệu việc chạy **AutoRun commands** của CMD trong những cơ chế startup tương ứng. Nó giúp giảm phụ thuộc vào cấu hình khởi động không mong muốn khi chạy công cụ từ CI, nhưng **không vô hiệu các bước CMD parsing** hoặc bảo vệ dữ liệu động khỏi injection.

## 18. `cmd /s /c`: quote handling còn có một chế độ khác

CMD còn có tùy chọn `/s` ảnh hưởng việc xử lý dấu quote khi dùng `/c` hoặc `/k`, theo các quy tắc được tài liệu `cmd` mô tả.

Ví dụ minh họa cấu trúc:

```text
cmd.exe /d /s /c <command-text>
```

### Những điều cần nhớ

- `/s` không phải “bật chế độ an toàn”.
- Nó không tự biến chuỗi command thành array argument.
- Tùy cách command string được quote, CMD có thể **loại bỏ hoặc giữ** một số dấu quote ở ranh giới theo quy tắc tương ứng.
- Khi path executable và đối số đều chứa dấu cách/quote, cần test chính xác trên Windows target.
- Không áp “thêm cặp quote ở ngoài là đủ” cho mọi trường hợp nested invocation.

Nếu không cần CMD grammar, tránh hẳn `/c`/`/s`; gọi executable trực tiếp sẽ đơn giản hơn.

## 19. `cmd /v:on`: thêm một cơ chế expansion

CMD có tùy chọn `/v:on` hoặc `/v:off` để điều khiển delayed expansion.

Ví dụ chỉ hiển thị:

```cmd
cmd.exe /d /v:on /c "echo Delayed expansion enabled"
```

Với input chứa dấu `!`, việc bật delayed expansion có thể thay đổi cách CMD xử lý dữ liệu. Vì thế, khi một shell ngoài gọi CMD với `/v:on`, bạn phải tính thêm **quy tắc của `!VARIABLE!`** bên cạnh `%VARIABLE%`.

### Tránh dùng tùy chọn như một “mẹo chống lỗi”

Tắt delayed expansion có thể giúp bảo toàn `!` trong một số bối cảnh, nhưng không xử lý `&`, `|`, `%` và quote. Bật delayed expansion giải quyết một số lỗi parse-time variable trong block nhưng lại tạo lớp rủi ro mới với dữ liệu.

**Chọn theo nội dung batch và thử dữ liệu đại diện**, không bật/tắt mù quáng.

## 20. `call`: có thể tạo thêm lượt expansion

Trong batch, `call` dùng để gọi batch khác hoặc subroutine rồi quay lại caller. Nhưng với một số cấu trúc, đặc biệt khi `call` đứng trước command text, CMD có thể tiến hành **một lượt expansion bổ sung**.

Ví dụ chỉ mang tính diễn giải:

```bat
@echo off
setlocal
set "LAB_WORD=hello"
call echo %%LAB_WORD%%
endlocal
```

Trong ngữ cảnh batch thông thường, kiểu viết này có thể tận dụng lần expansion bổ sung để lấy giá trị biến.

### Tại sao đáng lo khi dữ liệu động?

Nếu các phần string được tạo từ input chưa tin cậy, lần phân tích bổ sung có thể làm những ký tự vốn được giữ như dữ liệu ở lượt trước lại mang ý nghĩa cú pháp. Đây là một trong các lý do không xây **dynamic command text** rồi đưa qua `call`.

**Đừng dùng `call` như một hàm `eval` để “mở rộng biến thêm lần nữa”**. Dùng `call :subroutine` cho điều khiển luồng có chủ đích, và truyền dữ liệu theo hợp đồng không tự biến thành command.

## 21. `call :label` khác gọi `call` với một chuỗi lệnh động

Một subroutine batch đơn giản:

```bat
@echo off
setlocal DisableDelayedExpansion
call :ShowMessage
exit /b 0

:ShowMessage
echo Hello from batch subroutine.
exit /b 0
```

Ở đây `call :ShowMessage` chỉ định **nhãn tĩnh** do tác giả kiểm soát; không cần lấy text do người dùng nhập để tạo một command động.

### Chính sách thiết kế

- **Nhánh và tên subroutine** nên đến từ code đáng tin.
- Các **giá trị dữ liệu** được truyền qua tham số/biến theo contract rõ.
- Nếu dữ liệu chứa `%` hoặc `!`, phải test chính cách parameter expansion được sử dụng.
- Không đưa dữ liệu chưa validate vào tên label, lệnh `call` động hoặc câu lệnh sau `cmd /c`.

Lưu ý: Batch parameter handling vẫn có luật expansion riêng. Việc dùng subroutine tĩnh không tự làm mọi input an toàn nếu các giá trị được ghép lại thành command khác.

## 22. `for /f ... in ('command')`: command substitution kiểu CMD

Một cấu trúc batch thường gặp:

```bat
@echo off
for /f "delims=" %%L in ('ver') do echo %%L
```

Trong `for /f`, phần command nằm trong dấu quote đơn của cú pháp này có thể được chạy thông qua command processor, và output được đọc theo dòng. Lúc ấy có thêm một **đường thực thi command text**, khác với đọc một file literal.

### Rủi ro

- Nếu command bên trong được ghép từ input động, parser có thể hiểu ký tự meta.
- Output được tách theo dòng/token theo options của `for /f`, có thể làm mất thông tin nếu contract không phù hợp.
- Mã thoát của command tạo output không tự trở thành status đáng tin của toàn vòng lặp.
- Code page/encoding ảnh hưởng text.
- File name chứa khoảng trắng, dấu quote, `&`, `!` có thể gặp lỗi khi bị chèn lại thành command.

**Không dùng output của `for /f` như cách vận chuyển byte dữ liệu tùy ý qua nhiều shell**.

## 23. Pipeline cũng tạo ngữ cảnh thực thi riêng

Trong CMD:

```cmd
echo Hello | findstr.exe /C:"Hello"
```

CMD phân tích `|` thành pipeline, chuyển stdout của bên trái sang stdin bên phải. Một số vế của pipeline có thể được thực thi dưới **CMD con**, đặc biệt khi có built-in hoặc nhóm command.

Nếu vế trái làm:

```cmd
set "LAB_PIPE=changed" | findstr.exe /C:"changed"
```

thì không nên mong variable của CMD cha được thay đổi sau pipeline.

### Bài học về trạng thái

Pipeline truyền **dữ liệu qua stream**, không phải cập nhật environment/CWD của parent. Nếu cần truyền một kết quả về caller, cần API, stdout có contract hoặc file dữ liệu, không dựa vào side effect trong child shell.

## 24. Lồng quá nhiều `cmd /c` làm phức tạp quoting

Có thể thấy cấu trúc:

```text
PowerShell
  -> cmd.exe /c
     -> cmd.exe /c
        -> wrapper.cmd
           -> executable.exe
```

Ở mỗi lớp, các dấu quote/escape có thể được xử lý, command text có thể được ghép lại, `%VAR%` hoặc `!VAR!` có thể được mở rộng tại thời điểm khác, và mỗi process có environment/CWD riêng.

**Dấu hiệu cảnh báo:** Code đang có một chuỗi gồm hàng chục dấu quote/caret, chỉ sửa được bằng thử-sai, nhưng không có bài test với input rỗng, dấu cách, `%`, `!`, `&`, newline và mã thoát.

Ưu tiên **bỏ ít nhất một tầng shell**, thay wrapper batch bằng direct executable hoặc API, rồi đo đúng giá trị chương trình đích nhận.

## 25. PowerShell `&` và cách gọi executable trực tiếp

Nếu `$exe` là một native executable `.exe` đáng tin:

```powershell
$exe = 'C:\TrustedTools\reader.exe'
$argumentValues = @(
    '--input'
    'C:\Work Folder\data & notes.txt'
    '--format'
    'json'
)

& $exe @argumentValues
$rc = $LASTEXITCODE
```

Ý định là truyền **bốn argument**. Dấu `&` trong đường dẫn là **dữ liệu** ở một phần tử argument, không phải cú pháp CMD, vì không có `cmd /c` chen giữa.

### Giới hạn thực tế

- Executable ở đường dẫn ví dụ có thể không tồn tại.
- PowerShell 7.3+ có cơ chế native argument passing tốt hơn với empty string/embedded quotes; Windows PowerShell 5.1 có khác biệt lịch sử.
- Nếu `$exe` lại trỏ tới `.cmd`/`.bat`, ngữ nghĩa xử lý argument có thể trở về CMD và cần test lại.
- Ứng dụng đích vẫn có quyền diễn giải options của nó, kể cả chuỗi bắt đầu bằng dấu `-`.

Dù vậy, direct invocation **loại bỏ một parser CMD không cần thiết** và thường là điểm khởi đầu đúng.

## 26. Splatting mảng không phải ghép command string

Đúng hướng với executable trực tiếp:

```powershell
$argsForTool = @('--name', 'Mai Nguyen', '--mode', 'check')
& $exe @argsForTool
```

Không tương đương:

```powershell
$line = $argsForTool -join ' '
& $env:ComSpec '/d' '/c' "some-tool $line"
```

Bản thứ hai:

- Làm mất ranh giới các phần tử mảng.
- Cho CMD một command text để parse lại.
- Làm các giá trị có dấu cách, quote, `%`, `&` hoặc `!` khó kiểm soát.
- Thêm dependency vào PATH và parser của CMD.
- Tạo nguy cơ command injection nếu dữ liệu động không tin cậy.

**Đừng dùng `-join ' '` làm “serializer an toàn của argv”**. Một danh sách argument và một dòng lệnh shell là hai dạng dữ liệu khác nhau.

## 27. PowerShell 7.3+: chế độ truyền native argument

Từ PowerShell **7.3**, biến preference:

```powershell
$PSNativeCommandArgumentPassing
```

được dùng với ba mode:

| Mode | Ý nghĩa |
| --- | --- |
| `Legacy` | Hành vi lịch sử với hạn chế về empty args/embedded quotes. |
| `Standard` | Cơ chế mới bảo toàn ranh giới argument tốt hơn. |
| `Windows` | Cơ chế mới, nhưng fallback legacy cho một số executable và phần mở rộng như `.cmd`/`.bat`. |

Mặc định hiện đại thường là `Windows` trên Windows và `Standard` trên Linux/macOS. **Windows PowerShell 5.1** không có cùng cơ chế preference này.

### Vì sao quan trọng cho multi-parsing?

Ngay cả khi PowerShell truyền đúng argument tới `cmd.exe`, **CMD vẫn có parser riêng**. Việc đặt `Standard` không tự biến một command text trong `/c` thành dữ liệu literal hay giải quyết tất cả quy tắc `.cmd`.

Với script tương thích nhiều phiên bản, kiểm tra `$PSVersionTable.PSVersion`, loại executable thực và mode trước khi dựa vào behavior cụ thể.

## 28. PowerShell `--%`: dừng một số bước parse của PowerShell, không dừng CMD

Stop-parsing token:

```powershell
--%
```

được PowerShell hỗ trợ trong bối cảnh **native invocation trên Windows**. Nó có thể giúp truyền một số dấu ngoặc hoặc ký tự đặc biệt cho tiện ích Windows mà không bị PowerShell diễn giải như expression.

### Giới hạn then chốt

- Nó tác động **parser PowerShell**, không thay luật CMD phía sau.
- Cơ chế `%ENVVAR%` có ngoại lệ mở rộng environment trong vùng stop-parsing.
- Không dùng `$PowerShellVariable` sau `--%` theo cách nội suy thông thường.
- Không biến dữ liệu chưa tin cậy thành dữ liệu an toàn với CMD `/c`.
- Không phải giải pháp dùng được giống nhau cho mọi phiên PowerShell/OS.

**Không lấy `--%` làm công tắc “tắt injection”**. Khi CMD thực sự nhận một string lệnh, CMD vẫn tiếp tục parse.

## 29. `Start-Process` không tự bảo toàn mọi argument boundary

Một số script chuyển từ:

```powershell
& $exe @argsForTool
```

sang:

```powershell
Start-Process -FilePath $exe -ArgumentList $argsForTool -Wait
```

vì nghĩ rằng `ArgumentList` luôn là **mảng argv** nguyên vẹn.

Trong PowerShell, tài liệu `Start-Process -ArgumentList` lưu ý rằng nhiều phần tử trong string array có thể được **nối thành một string**, phân cách bằng dấu cách, để truyền cho process startup. Do đó, path có dấu cách, argument rỗng hoặc embedded quote vẫn cần kiểm soát.

### Hướng xử lý

- Khi chỉ cần chạy executable đồng bộ, ưu tiên `& $exe @args` nếu phù hợp.
- Khi cần `Start-Process`, đọc hợp đồng quoting của cmdlet và ứng dụng, thử argument thực nhận.
- Nếu dùng .NET hiện đại, `ProcessStartInfo.ArgumentList` có semantics riêng; **không nhầm** với PowerShell cmdlet `-ArgumentList`.
- Nếu đích là `.cmd`, mọi vấn đề CMD grammar vẫn tồn tại.

## 30. Gọi `.cmd`/`.bat` từ PowerShell không giống `.exe`

Một script có thể gọi:

```powershell
& 'C:\Tools\build.cmd' 'C:\Work Folder'
```

PowerShell nhận ra đích là batch/command script và cơ chế Windows/CMD tham gia thực thi. Đây không còn là cùng đường đi với một binary `.exe` nhận các argument theo runtime C/Win32.

Một đường dẫn có dấu `&`, `%`, `!`, dấu quote hoặc các giá trị có khoảng trắng phải được **test trên đúng batch**. Không lấy kết quả test của:

```powershell
& 'C:\Tools\build.exe' @argsForTool
```

để kết luận:

```powershell
& 'C:\Tools\build.cmd' @argsForTool
```

nhận cùng dữ liệu trong mọi phiên bản/mode.

### Nếu có thể, chọn executable trực tiếp

Nhiều công cụ cung cấp cả wrapper `.cmd` và binary `.exe`. Nếu hợp đồng cho phép gọi binary trực tiếp, điều đó có thể **loại bỏ tầng CMD**. Nhưng cần kiểm tra wrapper có thiết lập environment/working directory quan trọng hay không; đừng bỏ wrapper mà vô tình bỏ luôn điều kiện khởi động bắt buộc.

## 31. Python `subprocess`: mảng đối số và `shell=False`

Nếu Python muốn gọi một native `.exe` trực tiếp:

```python
import subprocess

exe = r"C:\TrustedTools\reader.exe"
path = r"C:\Work Folder\data & notes.txt"

completed = subprocess.run(
    [exe, "--input", path],
    shell=False,
    check=False,
    capture_output=True,
    text=True,
)

print("exit_code:", completed.returncode)
```

Ví dụ không thể chạy nếu file `reader.exe` không tồn tại; mục đích là minh họa API.

### Vì sao cách này thường tốt hơn command string?

- Python nhận một **danh sách argument** riêng rẽ.
- Không yêu cầu CMD parse một command string động khi đích thực sự là executable trực tiếp.
- Dữ liệu chứa `&` không trở thành dấu tách command ở CMD.
- Mã thoát truy cập qua `returncode`.
- Có thể đặt `timeout=` để giới hạn thời gian chờ theo contract của `subprocess.run`.

### Lưu ý quan trọng trên Windows

Tài liệu Python cảnh báo rằng file batch `.bat`/`.cmd` có thể được OS xử lý qua system shell **kể cả khi `shell=False`** trong một số tình huống. Do đó, **không dùng `shell=False` như bảo đảm tuyệt đối với batch**. Muốn loại parser CMD, hãy gọi **native executable thật** hoặc API thay thế.

## 32. Vì sao `shell=True` trong Python là một thay đổi lớn?

Một kiểu code dễ gặp:

```python
# KHÔNG dùng với chuỗi động không tin cậy.
command = "some-tool --input " + user_path
# subprocess.run(command, shell=True)
```

Khi `shell=True`, chuỗi được giao cho **shell** để parse theo hệ điều hành. Trên Windows thường là CMD, không giống shell của Bash/Linux.

Điều đó thay đổi nghĩa của các ký tự đặc biệt và tạo thêm rủi ro:

- Command injection nếu dữ liệu biến thành syntax.
- Quote/escape phải phù hợp với shell mới.
- Exit status có thể phản ánh shell wrapper.
- Environment và working directory có thêm tầng kế thừa.
- Không dễ tái hiện giữa Windows và Unix-like.

**Không thêm `shell=True` chỉ để sửa lỗi “file not found” hoặc path có dấu cách.** Sửa executable path, cách truyền argument và PATH/PATHEXT trước.

## 33. Python: dùng API filesystem thay `cmd /c dir`

Nếu mục tiêu của ứng dụng Python là liệt kê file:

```python
from pathlib import Path

root = Path(r"C:\Work Folder")

if not root.is_dir():
    raise RuntimeError("Directory does not exist")

for entry in root.iterdir():
    print(entry.name)
```

Không cần chạy:

```text
cmd.exe /c dir <user-selected-directory>
```

Ưu điểm:

- Không phụ thuộc output `dir` theo ngôn ngữ/locale.
- Không cần ghép command text.
- Không tạo CMD process.
- Đường dẫn là **dữ liệu filesystem**, không phải source code của shell.
- Có thể kiểm tra rõ quyền, encoding, symlink và exception.

Đây là nguyên tắc áp dụng rộng: **khi có API cho tác vụ, ưu tiên API thay vì lồng shell**.

## 34. Node.js `spawn` và `exec` có mục tiêu khác nhau

Trong Node.js:

```javascript
const { spawn } = require("node:child_process");

const child = spawn(
  "C:\\TrustedTools\\reader.exe",
  ["--input", "C:\\Work Folder\\data & notes.txt"],
  { shell: false }
);

child.on("error", (error) => {
  console.error("Failed to start:", error.message);
});

child.on("close", (code) => {
  console.log("Exit code:", code);
});
```

Đây là **mẫu minh họa** với executable giả định.

Khi `spawn(file,args,{shell:false})` chạy một **executable thật**, mỗi phần tử trong `args` được chuyển qua cơ chế process creation mà không cần một chuỗi CMD `/c` do lập trình viên ghép.

### Ngược lại, `exec(command)`

Node.js `exec()` nhận **command string** và mặc định chạy qua shell theo cơ chế của nó. Nếu command string được ghép từ dữ liệu người dùng, rủi ro CMD parsing có thể xuất hiện trên Windows.

**Với `.bat`/`.cmd` trên Windows**, cần xử lý riêng theo khả năng của Node/runtime; không suy mọi file batch đều chạy được như `.exe` với `shell:false`.

## 35. Bash, Git Bash và WSL: cùng dữ liệu nhưng parser khác

Một lời gọi trong Bash:

```bash
printf '%s\n' 'A & B'
```

là cú pháp Bash: dấu nháy đơn bảo vệ ký tự `&` khỏi Bash parser.

Nhưng nếu Bash tạo command text để gửi cho CMD:

```text
Bash
  -> cmd.exe /c <dynamic command string>
```

thì CMD vẫn có thể hiểu `%VAR%`, `&`, `^`, `!` và quote theo quy tắc CMD.

### Vấn đề đường dẫn

- Bash dùng dấu `/` và quy tắc escape khác CMD.
- Đường dẫn Windows có dấu `\`, dấu cách, dấu `:` của ổ đĩa.
- Git Bash/MSYS2 có thể **chuyển đổi path/argument** trong một số trường hợp khi gọi chương trình Windows.
- WSL có cơ chế interoperability và chuyển đổi path riêng.
- Một string hợp lệ trong Bash **không chắc** là đường dẫn Windows hợp lệ cho CMD.

Đừng sửa bằng cách thay `\` thành `/` một cách mù quáng. Chọn rõ OS/target và để công cụ chuyển đường dẫn có contract đảm nhiệm.

## 36. Bash `-c` và PowerShell `-Command` cũng là parse lại

Rủi ro không chỉ thuộc CMD.

Ví dụ dạng tổng quát:

```text
application -> bash -c "<command text>"
application -> pwsh -Command "<PowerShell code>"
application -> cmd.exe /c "<CMD code>"
```

Ở cả ba, ứng dụng ngoài biến **một chuỗi thành mã lệnh** cho parser khác. Nhưng ký tự đặc biệt, quoting và expansion **khác nhau**:

| Shell nhận code | Một số cú pháp đặc trưng |
| --- | --- |
| Bash `-c` | `$VAR`, `$(...)`, `;`, `&`, `|`, quotes, globbing. |
| PowerShell `-Command` | `$variable`, `$(...)`, `;`, `&`, `|`, scriptblock, quotes. |
| CMD `/c` | `%VAR%`, `!VAR!`, `^`, `&`, `|`, `>`, quotes, `(...)`. |

**Chọn đúng shell và tránh command text động.** Không lấy escape rule của Bash để bảo vệ một string sẽ chạy bởi CMD.

## 37. PowerShell `-File` khác `-Command`

Khi một scheduler hoặc ứng dụng muốn chạy **PowerShell script đã được kiểm soát**, mô hình:

```text
pwsh.exe -NoProfile -NonInteractive -File C:\Jobs\Report.ps1 -InputPath ...
```

thường phù hợp hơn so với ghép:

```text
pwsh.exe -Command "<mã PowerShell động gồm input>"
```

- `-File` chỉ định một script file đã biết và có thể truyền parameters theo hợp đồng.
- `-Command` nhận **code** để PowerShell phân tích.
- Cả hai vẫn cần quote đúng ở **shell ngoài** và xác thực đường dẫn/script.
- Nếu `-File` được truyền bằng cách ghép thành **một chuỗi CMD `/c`**, rủi ro nhiều tầng vẫn quay lại.

Đừng dùng `-EncodedCommand` như “bảo vệ khỏi injection”: đó vẫn là **mã PowerShell được giải mã và chạy**, không phải data-only transport.

## 38. Vì sao base64/escaping không tự biến code thành data?

Có trường hợp một hệ thống truyền command text đã encode để tránh lỗi quote trên đường vận chuyển. Sau khi decode, parser bên trong vẫn nhận một **chuỗi mã lệnh**.

Ví dụ khái niệm:

```text
user input
   -> ghép vào command
   -> encode
   -> chuyển tới shell
   -> decode
   -> parse và chạy code
```

Encoding chỉ thay đổi **cách biểu diễn byte/text**, không tự thay đổi quyền diễn giải thành code.

Nếu giá trị ban đầu không tin cậy và được ghép vào source code trước khi encode, vấn đề vẫn còn khi code được decode.

**Không nhầm encoding với validation, quoting hoặc sandboxing.**

## 39. File `.bat` và `.cmd`: truyền `%1`, `%*` cần xem bối cảnh

Một batch nhận parameters có thể dùng:

```bat
@echo off
echo First argument: %1
echo All arguments: %*
```

Nhưng `%1` có thể bao gồm ký tự quote được caller truyền, `%~1` là một cách xử lý/removal của surrounding quote theo cú pháp batch. `%*` thể hiện danh sách argument text theo cách của CMD; nó **không phải một object array** bảo toàn mọi ranh giới giống API.

### Các tình huống cần test

- Một path có dấu cách.
- Empty argument.
- Value chứa dấu `"`.
- Value chứa `%` và `!`.
- Value có `&`, `|`, `(`, `)`.
- Đích `.cmd` gọi tiếp một `.exe`.
- Batch dùng `call` và delayed expansion.

Không có công thức “đặt thêm `%~1` ở mọi nơi” bảo đảm giá trị tùy ý được chuyển nguyên qua mọi tầng.

## 40. `set "NAME=value"`: quote quanh phép gán không phải quoting vạn năng

Trong batch, mẫu:

```bat
set "LAB_MODE=demo"
```

giúp tránh vô tình thêm khoảng trắng cuối giá trị và làm rõ phép gán.

Nhưng:

```bat
set "LAB_MODE=%SOME_INPUT%"
```

vẫn có **percent expansion**, và giá trị thay thế có thể chứa ký tự/chuỗi khiến các ngữ cảnh parse tiếp theo gặp vấn đề, đặc biệt nếu có `call`, delayed expansion, dynamic command hoặc block.

### Đừng nhầm chức năng

- `set "NAME=value"` giúp **gán biến CMD** đúng cú pháp trong những điều kiện phù hợp.
- Nó **không mã hóa dữ liệu** theo một định dạng an toàn.
- Nó không tạo kênh truyền argument binary tùy ý.
- Nó không tự loại rủi ro khi sau đó dùng `cmd /c "some-command %NAME%"`.

Đừng xem một phép gán an toàn ở **bước hiện tại** là bằng chứng mọi cách **sử dụng về sau** cũng an toàn.

## 41. `PATH`, `PATHEXT` và tên executable tạo thêm rủi ro

Khi một script lồng CMD, có thể nó chỉ dùng tên ngắn:

```cmd
some-tool.exe
```

CMD cần tìm executable dựa trên môi trường và quy tắc lookup, bao gồm `PATH`, `PATHEXT` và vị trí hiện hành theo ngữ cảnh.

Một shell ngoài có thể đã chỉnh PATH. CMD con kế thừa environment, vì vậy nó có thể chọn **một file khác** so với việc bạn chạy thủ công trong terminal.

### Kiểm soát

- Dùng **đường dẫn executable tuyệt đối đáng tin** khi công việc quan trọng.
- Xác định người có quyền ghi trong directory chứa executable.
- Không cho dữ liệu người dùng quyết định toàn bộ tên command/path một cách tùy ý.
- Kiểm tra phiên bản/chữ ký/hash theo chính sách.
- Nếu thật sự dùng CMD, cân nhắc `/d` để giảm startup AutoRun không mong muốn.
- Không dựa vào `where.exe` để xác nhận command built-in.

**Multiple parsing và command resolution** là hai lớp rủi ro có thể đồng thời xảy ra.

## 42. `ComSpec` không phải nguồn tin cậy tuyệt đối

Trong PowerShell trên Windows thường có:

```powershell
$env:ComSpec
```

giá trị trỏ tới Windows command interpreter, ví dụ `C:\Windows\System32\cmd.exe`.

Nhưng đó vẫn là **một environment variable** có thể bị đặt lại trong một số môi trường. Nếu script chạy với quyền quan trọng và cần chắc chắn executable nào được dùng, hãy dùng cơ chế chọn path từ OS được tin cậy và xác minh đích, không lấy mọi biến environment từ nguồn không tin cậy làm quyền quyết định.

Ví dụ quan sát:

```powershell
Write-Output $env:ComSpec
Get-Command -All cmd.exe
```

Chỉ đọc. Kết quả không tự chứng minh file đích chưa bị thay đổi hay hệ thống an toàn.

## 43. Shell ngoài và shell trong có thể khác CWD

Một job chạy:

```text
PowerShell process at C:\Jobs
    -> cmd.exe /c ...
        -> wrapper.cmd
            -> tool.exe
```

Mỗi process có working directory ban đầu do caller và runtime thiết lập. Một lệnh `cd` trong CMD con **không đổi CWD của PowerShell cha**.

Rủi ro:

- Relative path được tính dựa trên directory khác dự kiến.
- `cmd /c` resolve một file trong current directory không tin cậy.
- Batch dùng `%CD%` nhưng caller nghĩ nó trỏ tới script directory.
- Chạy được ở terminal, lỗi ở Task Scheduler/CI có CWD khác.
- File data/path chứa dấu cách bị ghép sai qua các tầng.

**Giải pháp:** Truyền đường dẫn tuyệt đối của executable/input và cấu hình working directory có chủ đích. Trong batch, `%~dp0` giúp lấy directory của batch file theo ngữ cảnh, nhưng không nên tự mặc định mọi input đều ở đó.

## 44. Không dùng shell lồng để trả environment về process cha

Ví dụ:

```powershell
& $env:ComSpec '/d' '/c' 'set LAB_VALUE=inside'
Write-Output $env:LAB_VALUE
```

Câu `set` chạy trong CMD con, nên không thể sửa trực tiếp environment của **PowerShell cha**.

Tương tự:

```text
Python parent
  -> subprocess cmd /c "cd ... & set X=1"
```

không làm `os.environ` hoặc CWD của Python cha tự đổi.

### Làm thế nào nếu ứng dụng cha cần giá trị?

- Đưa kết quả qua stdout theo định dạng có hợp đồng.
- Dùng file cấu hình/data được quản lý an toàn.
- Trả status và metadata qua API hoặc IPC.
- Nếu chỉ cần child thấy biến, **đặt environment cho process con khi spawn**.
- Nếu chỉ cần child chạy trong directory cụ thể, dùng tham số **cwd/WorkingDirectory** của process API.

Không dùng `cmd /c` như một API “cài đặt environment ngược về parent”.

## 45. `ERRORLEVEL` thuộc command nào?

Khi CMD chạy:

```cmd
cmd.exe /d /c "exit /b 7"
echo Status=%ERRORLEVEL%
```

nếu không có command khác chen giữa, CMD cha có thể quan sát status `7` của CMD con.

Khi PowerShell chạy:

```powershell
& $env:ComSpec '/d' '/c' 'exit /b 7'
$rc = $LASTEXITCODE
Write-Output "CMD exit code: $rc"
```

`$LASTEXITCODE` là numeric code của **process CMD vừa kết thúc**.

### Tầng lỗi bị che

Nếu CMD chạy một chuỗi:

```cmd
some-tool.exe & echo Done
```

status cuối có thể phản ánh một command **khác** với `some-tool.exe`, tùy lệnh và cách thiết lập ERRORLEVEL. Nếu tool đầu thất bại mà wrapper in “Done” rồi trả `0`, CI có thể báo pass sai.

**Khi lồng shell, phải quyết định rõ mã lỗi nào được chuyển qua ranh giới process.**

## 46. `&&`, `||` không thay thế việc thu status của mọi lệnh

Ví dụ:

```cmd
where.exe cmd.exe >nul 2>nul && echo Found
```

CMD chỉ chạy `echo Found` khi `where.exe` báo thành công theo status.

Nhưng một chuỗi có nhiều lệnh và `&` không bảo đảm bạn tự nhận được **tất cả các exit codes**. Cùng lúc, external executable có thể dùng các mã khác `0` cho trạng thái đặc biệt theo contract riêng.

### Thiết kế đáng tin

- Với **một** native executable quan trọng, gọi trực tiếp rồi lấy mã thoát.
- Nếu buộc phải qua batch, lưu `%ERRORLEVEL%` ngay sau command cần đo.
- Trả status với `exit /b N` trong batch, hoặc `exit N` từ process CLI phù hợp.
- Không cho lệnh in log, dọn tài nguyên hay command phụ che lỗi.
- Với retry, phân loại lỗi tạm thời và lỗi vĩnh viễn, không lặp vô hạn.

## 47. PowerShell `$LASTEXITCODE` và `$?`

Khi gọi một native executable trực tiếp:

```powershell
& $exe '--check'
$rc = $LASTEXITCODE
```

`$LASTEXITCODE` là status số của native command theo quy tắc PowerShell. `$?` là trạng thái Boolean thành công của **lệnh gần nhất** theo ngữ nghĩa PowerShell.

Khi gọi qua CMD:

```powershell
& $env:ComSpec '/d' '/c' 'ver'
$rc = $LASTEXITCODE
```

PowerShell nhìn thấy status của **CMD process**, không tự biết mọi command trong command text đã thành công.

**Mã lỗi ở lớp trong phải được chuyển chủ động qua lớp ngoài**. Không chỉ dựa vào việc output hiển thị một dòng “success”.

## 48. `Start-Process -Wait -PassThru`: lấy exit code từ process object

Khi cần quản lý lifecycle:

```powershell
$proc = Start-Process `
    -FilePath $exe `
    -ArgumentList '--version' `
    -Wait `
    -PassThru

$rc = $proc.ExitCode
Write-Output "Process exit code: $rc"
```

Ở đây `$exe` là executable giả định, không tự chạy nếu file không tồn tại.

Không dựa vào `$LASTEXITCODE` để lấy status của process do `Start-Process` tạo như khi gọi trực tiếp bằng `&`.

Đồng thời, `-Wait` **không tự đặt deadline**, và `-ArgumentList` có semantics nối string như đã phân tích. Khi đích lại là `cmd.exe /c`, parser CMD vẫn có thêm một lượt diễn giải.

## 49. `stdin` có thể thay chuỗi đối số dài hoặc nguy hiểm

Nếu ứng dụng đích hỗ trợ nhận dữ liệu qua `stdin` với một giao thức xác định, đây thường là lựa chọn tốt hơn nhét nội dung tùy ý vào command line.

Ví dụ PowerShell với một native tool giả định:

```powershell
$data = 'Report: A & B'
$data | & $exe '--read-stdin'
```

**Chỉ phù hợp nếu executable thật hỗ trợ option đó**; không phải mọi tool tự đọc stdin.

### Cần chú ý encoding

- PowerShell chuyển text sang bytes khi pipe vào native stdin theo quy tắc runtime và `$OutputEncoding`.
- CMD/Windows code page có thể khác UTF-8.
- Dữ liệu binary không nên đi qua pipeline text theo cách làm mất byte.
- Không đưa secret vào output/log.
- Nếu chương trình tiếp tục mở `/dev/tty` hay console để hỏi, việc cấp stdin không tự làm nó headless.

Dù vậy, luồng dữ liệu **không còn bị CMD diễn giải như command text** nếu bạn gọi executable trực tiếp bằng một API đúng hợp đồng.

## 50. File dữ liệu là cách giữ ranh giới rõ

Với input có nhiều dòng hoặc ký tự đặc biệt:

1. Dùng API tạo file trong **thư mục đã được cấp quyền**.
2. Chọn encoding rõ ràng.
3. Ghi dữ liệu dưới dạng **dữ liệu**, không phải source command.
4. Gọi executable trực tiếp với option `--input-file` **nếu công cụ hỗ trợ**.
5. Xác minh lỗi đọc/parse dữ liệu bằng exit code.
6. Dọn file theo chính sách, không xóa đường dẫn có nguồn không tin cậy.

Ví dụ ý tưởng:

```powershell
$inputFile = 'C:\JobData\request.json'
& $exe '--input-file' $inputFile
```

Trong đó `$exe` là executable đáng tin và `request.json` được tạo bởi quy trình kiểm soát. Ví dụ này **không tạo file** và không tự xác minh đường dẫn tồn tại.

### Không tự đổi một file input thành batch file

Nếu bạn ghi dữ liệu vào `.cmd` rồi gọi `cmd.exe /c`, bạn lại biến dữ liệu thành **code**. Đừng coi “đã chuyển sang file” là đủ khi parser tiếp theo vẫn chạy file đó như một chương trình.

## 51. Khi bắt buộc phải dùng `cmd /c`: giảm rủi ro theo tầng

Có trường hợp bắt buộc dùng CMD: cần lệnh nội bộ `dir`/`set`, cần chạy batch legacy hoặc tool chỉ hỗ trợ CMD syntax.

Quy trình giảm rủi ro:

1. **Chốt shell đích:** chính xác `cmd.exe` đã được chọn tin cậy.
2. **Giữ command text càng tĩnh càng tốt:** không chèn dữ liệu chưa tin cậy vào vị trí cú pháp.
3. **Giới hạn kiểu input:** enum/ID/giá trị định dạng xác định, không cho input quyết định arbitrary command.
4. **Chuyển dữ liệu ra ngoài command text** khi khả thi: file/stdin/environment process được thiết lập bởi caller và được sử dụng theo contract.
5. **Giảm số lớp parser:** đừng thêm `cmd /c` thứ hai chỉ vì quote khó.
6. **Kiểm tra các tùy chọn CMD** đang bật: `/d`, `/s`, `/v`, command extensions.
7. **Chốt working directory và PATH:** không vô tình chạy file cùng tên ở nơi không đáng tin.
8. **Kiểm tra status và timeout:** không chờ vô hạn hoặc che lỗi.
9. **Test input biên** bằng dữ liệu vô hại, không dùng payload phá hệ thống.
10. **Review trước deploy:** đặc biệt nếu job chạy với quyền cao hoặc thao tác destructive.

Nếu không thể bảo toàn ranh giới code/data, **từ chối input không hợp lệ hoặc thay đổi kiến trúc**, không “cứ thêm quote đến khi chạy”.

## 52. Lab 1 — Nhận diện tầng CMD parse lại

**Môi trường:** PowerShell trên Windows, có `cmd.exe` tin cậy. Chỉ in text.

```powershell
$commandText = 'echo ALPHA & echo BETA'
Write-Output "PowerShell string: $commandText"

& $env:ComSpec '/d' '/c' $commandText
$rc = $LASTEXITCODE

Write-Output "CMD exit: $rc"
```

### Quan sát

- PowerShell xem `&` bên trong `$commandText` là một ký tự string.
- CMD nhận string và thực thi **hai** built-ins `echo`.
- Lời gọi tạo child CMD, không thay environment/CWD của PowerShell.
- `$LASTEXITCODE` thuộc process CMD.

**Kết luận:** Quote của PowerShell đã hoàn thành nhiệm vụ của nó; vấn đề không phải PowerShell “quên quote”, mà là **bạn đã chủ động yêu cầu CMD parse nội dung lần nữa**.

## 53. Lab 2 — Phân biệt direct API với command text

Trong PowerShell, dùng API xử lý text:

```powershell
$value = 'ALPHA & BETA'
Write-Output $value
```

Kỳ vọng in một dòng dữ liệu:

```text
ALPHA & BETA
```

So với:

```powershell
& $env:ComSpec '/d' '/c' 'echo ALPHA & echo BETA'
```

thường in hai dòng.

### Điều rút ra

- Text không có vấn đề khi chỉ là **dữ liệu**.
- Thêm tầng CMD command parser làm thay đổi ý nghĩa `&`.
- Một executable direct với argv nhận dữ liệu cũng không tự cần CMD parse.
- Khi muốn in string, PowerShell `Write-Output` hoặc API log là lựa chọn rõ hơn `cmd /c echo`.

## 54. Lab 3 — `%VAR%` được mở rộng ở shell nào?

Trong PowerShell:

```powershell
Write-Output '%OS%'
& $env:ComSpec '/d' '/c' 'echo %OS%'
```

Ở dòng đầu, `%OS%` chỉ là PowerShell string literal. Ở dòng thứ hai, CMD xử lý `%OS%` theo environment của nó.

### Phân tích

Nếu biến `OS` tồn tại trong environment Windows, kết quả có thể là một chuỗi như `Windows_NT`; nếu không tồn tại, hành vi khác. Không cần tự đặt biến hệ thống để làm lab.

**Không lấy một ví dụ với `%OS%` làm bằng chứng mọi giá trị `%...%` đều vô hại**: những biến khác có thể chứa dữ liệu nhạy cảm hoặc ranh giới cú pháp khác. Lab dùng biến hệ thống quen thuộc để minh họa cơ chế.

## 55. Lab 4 — Tách status CMD với status của một lệnh PowerShell

Trong PowerShell:

```powershell
& $env:ComSpec '/d' '/c' 'exit /b 7'
$rc = $LASTEXITCODE

Write-Output "Observed CMD exit code: $rc"
```

Kỳ vọng `$rc` là `7`.

### Vì sao lab này an toàn?

`exit /b 7` chỉ làm CMD **con** kết thúc với status 7. Nó không yêu cầu xóa file hoặc đóng phiên PowerShell đang chạy.

Nếu bạn dùng `exit 7` **trực tiếp** trong PowerShell hiện tại, bạn có thể kết thúc chính session/script đó; vì vậy, không thay ví dụ bằng một lệnh exit ở shell cha.

## 56. Lab 5 — Cô lập environment trong child CMD

Trong PowerShell:

```powershell
$before = $env:LAB_NESTED_SCOPE

& $env:ComSpec '/d' '/c' 'set LAB_NESTED_SCOPE=child'

$after = $env:LAB_NESTED_SCOPE

[pscustomobject]@{
    Before = $before
    After  = $after
    Equal  = $before -ceq $after
}
```

Thông thường `Before` và `After` bằng nhau, vì việc set biến chỉ xảy ra **bên trong child CMD**.

**Đây không phải ví dụ viết persistent environment**: không gọi `setx`, không thay User/Machine Registry. Nếu code trong CMD con có side effect ngoài process thì vẫn cần kiểm soát riêng; ở lab này nó chỉ chỉnh biến process.

## 57. Lab 6 — So sánh `Get-ChildItem` với CMD `dir`

Trong PowerShell:

```powershell
$root = (Get-Location).Path

Get-ChildItem -LiteralPath $root |
    Select-Object -First 5 -ExpandProperty Name
```

So với:

```powershell
& $env:ComSpec '/d' '/c' 'dir /b'
```

Cả hai chủ yếu quan sát file trong các điều kiện bình thường, nhưng:

- `Get-ChildItem` thuộc PowerShell và trả object.
- `dir /b` thuộc CMD và trả text.
- Cách format, locale, filtering và lỗi khác nhau.
- Nếu CMD con được chạy với CWD khác, danh sách sẽ khác.
- Không có lý do phải ghép `$root` vào một `cmd /c "dir ..."` chỉ để xử lý file.

**Khi cần dữ liệu cấu trúc**, ưu tiên PowerShell/.NET API.

## 58. Lab 7 — Bảng thử ký tự đặc biệt không phá dữ liệu

Để chuẩn bị integration test, dùng **giá trị mẫu** sau, không thực thi như command:

| Giá trị mẫu | Điều cần xác minh |
| --- | --- |
| `hello world` | Giữ là một argument khi chứa khoảng trắng. |
| `A&B` | `&` vẫn là dữ liệu, không tách hai command. |
| `A|B` | Không bị biến thành pipeline. |
| `x>y` | Không thành redirection ghi file. |
| `%LAB_NAME%` | Không bị mở rộng ngoài ý muốn nếu cần literal. |
| `!LAB_NAME!` | Không bị delayed expansion làm thay đổi nếu cần literal. |
| `C:\Work Folder\` | Đường dẫn có dấu cách/backslash cuối được giữ nguyên. |
| `quote"inside` | Embedded quote không bị mất/thêm. |
| `(draft)` | Dấu ngoặc không thay cấu trúc block. |
| Chuỗi rỗng `''` | Đối số rỗng khác với không có argument. |
| `Tệp tiếng Việt` | Unicode/encoding của target đúng. |
| `-name` | App parser không nhầm dữ liệu với option. |

**Bài test đúng:** Gọi một **argv observer** là executable trực tiếp và in lại mảng arguments đã nhận. Không thử tạo command text từ những mẫu trên rồi chạy trên hệ thống sản xuất.

## 59. Lab 8 — Quan sát argv bằng Python nếu đã cài

Trong PowerShell, nếu Python executable được cài hợp lệ:

```powershell
$python = (Get-Command python -CommandType Application -ErrorAction Stop).Source

$values = @(
    'two words'
    ''
    'A&B'
    '%LAB_NAME%'
    'quote"inside'
)

& $python '-c' 'import sys; print(repr(sys.argv[1:]))' @values
$rc = $LASTEXITCODE

Write-Output "Observer exit code: $rc"
```

### Những gì cần kiểm tra

- `sys.argv[1:]` có **đủ năm phần tử** theo phiên bản/đường truyền dự kiến.
- Chuỗi rỗng không bị biến mất khi mode hỗ trợ.
- `A&B` là **một giá trị**, không kích hoạt thêm command CMD.
- `%LAB_NAME%` vẫn literal khi bạn gọi Python executable trực tiếp mà không qua CMD.
- Embedded quote còn nguyên theo hợp đồng.
- Nếu phiên bản PowerShell cũ có hành vi khác, ghi nhận riêng; không đổi lại argument data để “chữa” mọi target.

**Không nhầm với trường hợp Python được resolve thành launcher batch hoặc wrapper khác.** Kiểm tra command type/source và không cài Python chỉ để chạy lab.

## 60. Lab 9 — CMD `call` và percent expansion chỉ trong batch thử nghiệm

Nếu muốn nghiên cứu thêm, tạo một file batch **trong thư mục lab bạn sở hữu** với nội dung:

```bat
@echo off
setlocal DisableDelayedExpansion
set "LAB_WORD=hello"
echo Once: %LAB_WORD%
call echo %%LAB_WORD%%
endlocal
```

Chạy file đó **trực tiếp bằng CMD** trong môi trường được kiểm soát, rồi so kết quả. Không ghép input do người dùng cung cấp vào dòng `call`.

### Vì sao không đưa payload phức tạp vào lab?

Mục đích là quan sát **một lượt expansion bổ sung**, không chứng minh có thể chạy một lệnh nguy hiểm. Bản chất rủi ro đã rõ: dữ liệu qua parser thêm lần nữa có thể đổi nghĩa. Thí nghiệm với hằng số benign đủ cho học tập.

## 61. Ma trận lựa chọn cách gọi

| Nhu cầu | Cách ưu tiên | Khi nào còn cần CMD? |
| --- | --- | --- |
| Liệt kê file từ PowerShell | `Get-ChildItem -LiteralPath`. | Nếu thật sự cần format/semantics của `dir` CMD. |
| Liệt kê file từ Python | `pathlib`/`os.scandir`. | Hiếm khi cần. |
| Chạy native `.exe` từ PowerShell | `& $exe @args`. | Không cần CMD nếu executable direct. |
| Chạy native `.exe` từ Python | `subprocess.run([exe,...], shell=False)`. | Không cần nếu executable thật; batch khác. |
| Chạy native `.exe` từ Node.js | `spawn(file,args,{shell:false})`. | Không cần nếu executable thật. |
| Thực thi built-in `dir`/`set` từ chương trình khác | API tương đương nếu có. | `cmd.exe /d /c` khi contract yêu cầu CMD. |
| Gọi `.cmd`/`.bat` legacy | Tìm API/executable đích sau wrapper. | Nếu cần logic batch, phải chấp nhận và test CMD parser. |
| Truyền JSON lớn hoặc input bất kỳ | File/stdin có protocol. | Không cần ghép command text. |
| Cấp environment cho child | `env`/`Environment` của API spawn. | Không cần `cmd /c set ...` nếu caller hỗ trợ. |
| Thay CWD của child | `cwd`/`WorkingDirectory`. | Không cần `cmd /c cd ...` nếu caller hỗ trợ. |

Chọn một cách rõ ràng và **không chuyển qua một phương pháp dùng shell string** chỉ vì gặp lỗi khoảng trắng.

## 62. Tình huống thực tế: task chạy được ở terminal, lỗi trong CI

Một batch được gọi gián tiếp từ pipeline:

```text
CI runner
  -> PowerShell
     -> cmd.exe /c
        -> build.cmd
           -> tool.exe
```

Ở terminal người phát triển, script có thể thành công. Trong CI:

- PowerShell version khác → native argument passing khác.
- CMD AutoRun hoặc delayed expansion settings khác.
- Environment `%VAR%`, `!VAR!` khác.
- PATH/PATHEXT và current directory khác.
- Tên file chứa dấu cách/Unicode khác.
- Build wrapper dùng `call` hoặc `for /f` làm tăng tầng parse.
- Runner capture stdout/stderr và exit status theo quy tắc khác.

### Cách điều tra có hệ thống

1. Ghi **shell thực sự chạy** từng bước.
2. Ghi phiên bản PowerShell và `cmd.exe` theo chính sách log.
3. Xác định đường dẫn/loại executable cuối.
4. Đếm các tầng `-Command`, `/c`, batch, `call`, `for /f`.
5. Dùng **giá trị giả không nhạy cảm** để test quote/percent/exclamation.
6. Đo argv ở executable đích nếu có thể.
7. Kiểm tra `ERRORLEVEL`/`$LASTEXITCODE` được chuyển qua từng wrapper.
8. Chuyển sang direct invocation/API nếu không cần CMD.
9. Không in token/secret ra log để debug.

## 63. Các sai lầm thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| PowerShell string chứa `&` làm CMD chạy hai lệnh. | Dữ liệu trở thành command text `/c`. | Tránh CMD; gọi executable trực tiếp hoặc API. |
| Dùng dấu nháy đơn quanh text mà CMD không giữ. | Single quotes chỉ có semantics của PowerShell/Bash. | Kiểm tra parser CMD; tách data khỏi code. |
| `%NAME%` bị thay bất ngờ. | CMD percent expansion ở lượt sau. | Không chuyển literal qua CMD, hoặc dùng protocol dữ liệu riêng. |
| `!` biến mất trong batch. | Delayed expansion. | Kiểm soát `/v`/`setlocal`, test input và thiết kế vận chuyển dữ liệu. |
| Càng thêm `^` càng khó hiểu. | Caret bị tiêu thụ qua nhiều lượt parse. | Bỏ tầng shell thừa, không dựa vào escape thử-sai. |
| `call` làm giá trị khác trước. | Có lượt expansion bổ sung. | Không dùng `call` cho dynamic command text. |
| `for /f` làm mất khoảng trắng/dòng rỗng. | Tokenization/line parsing của `for /f`. | Đọc file/stream bằng API thích hợp. |
| Gọi `cmd /s /c` không sửa được quote. | `/s` có quy tắc quote riêng, không phải chế độ safe argv. | Dùng executable/direct API và test. |
| `.exe` chạy đúng, `.cmd` sai. | CMD parser của wrapper batch. | Chọn target phù hợp và test riêng. |
| `shell=False` với `.bat` vẫn gặp parser. | Windows/Python có trường hợp batch qua shell. | Chọn executable thật hoặc API thay thế. |
| `shell=True` chỉ “để đường dẫn có dấu cách”. | Vô tình thêm shell parse. | Truyền list arguments với `shell=False` cho `.exe`. |
| PowerShell `Start-Process -ArgumentList` tách path. | Các phần tử có thể bị nối string. | Dùng direct invocation hoặc quoting chính xác của API. |
| PowerShell `--%` không bảo vệ CMD. | Stop parser ở PowerShell, không ở CMD. | Không dùng nó như biện pháp chống injection chung. |
| Wrapper báo pass khi tool lỗi. | Status bị che bởi lệnh cuối. | Truyền status qua từng layer. |
| `cmd /c set X=1` không đổi PowerShell cha. | Child environment không sửa parent. | Thiết lập environment ở caller/spawn. |
| Chạy sai executable. | PATH/current directory/PATHEXT, wrapper khác. | Dùng path đáng tin, kiểm tra source/version. |
| Câu lệnh dài lỗi ở Windows. | Giới hạn command line và quoting. | Chuyển dữ liệu lớn qua file/stdin. |
| Lỗi chỉ khi input có Unicode. | Encoding/Code page hoặc runtime đích. | Phân biệt argv và stdin/out encoding. |
| Quá nhiều dấu quote trong command string. | Nhiều tầng parse không được kiểm soát. | Thiết kế lại boundary, test bằng argv observer. |
| Debug bằng cách in toàn bộ command có secret. | Lộ credentials trong log/process listing. | Log metadata/redaction; dùng secret store. |

## 64. Bài tập tự kiểm tra

### Bài 1 — Định nghĩa nhiều tầng parse

**Hỏi:** Vì sao một string PowerShell gửi tới `cmd.exe /c` có thể đổi nghĩa?

**Đáp án:** PowerShell tạo string, sau đó CMD **phân tích nội dung string như command text**, áp dụng luật của CMD cho metacharacters, expansion và quote.

### Bài 2 — Ký tự `&`

**Hỏi:** `&` trong dữ liệu luôn là command injection?

**Đáp án:** Không. Nó là dữ liệu bình thường nếu được truyền qua API/argument đúng; nó nguy hiểm khi được đưa vào ngữ cảnh **CMD command syntax**.

### Bài 3 — PowerShell quote

**Hỏi:** Có thể dùng `'...'` trong PowerShell để bảo đảm CMD cũng bảo vệ mọi ký tự bên trong không?

**Đáp án:** Không. Single quotes thuộc parser PowerShell; CMD nhận **giá trị string** rồi áp luật riêng.

### Bài 4 — `cmd /d`

**Hỏi:** `/d` có vô hiệu `&`, `%VAR%` hoặc `!VAR!` không?

**Đáp án:** Không. Nó chủ yếu vô hiệu AutoRun của CMD, không tắt CMD parsing.

### Bài 5 — `cmd /s`

**Hỏi:** `/s` có phải chế độ truyền argv an toàn không?

**Đáp án:** Không. Nó thay đổi xử lý quote trong `/c`/`/k` theo luật CMD, không xóa tầng command parsing.

### Bài 6 — Percent variable

**Hỏi:** Tại sao `'echo %OS%'` trong PowerShell có thể in giá trị OS khi gửi tới CMD?

**Đáp án:** PowerShell giữ literal, nhưng **CMD con mở rộng `%OS%`**.

### Bài 7 — Delayed expansion

**Hỏi:** Dấu `!NAME!` liên quan tùy chọn nào?

**Đáp án:** Delayed expansion, có thể được bật qua `/v:on` hoặc `setlocal EnableDelayedExpansion` trong batch.

### Bài 8 — Khối ngoặc

**Hỏi:** Vì sao `%X%` trong `(...)` có thể là giá trị cũ sau `set X=new`?

**Đáp án:** Percent expansion có thể xảy ra khi CMD parse **cả block** trước khi thực hiện từng command.

### Bài 9 — Caret

**Hỏi:** Tại sao thêm một `^` có thể chưa đủ khi lồng thêm `cmd /c`?

**Đáp án:** Vì tầng trước có thể tiêu thụ/diễn giải escape, và tầng sau parse tiếp. Số caret không có công thức chung cho mọi ngữ cảnh.

### Bài 10 — `call`

**Hỏi:** Tại sao tránh `call` với dynamic command text?

**Đáp án:** `call` có thể thêm lượt expansion, khiến dữ liệu được diễn giải lại như syntax.

### Bài 11 — `for /f`

**Hỏi:** Cấu trúc `for /f ... in ('command')` có thể thêm ranh giới nào?

**Đáp án:** Một command text được chạy và output text được parser `for /f` phân tích theo dòng/token; không phải data transport không mất mát.

### Bài 12 — `.exe` so với `.cmd`

**Hỏi:** Có nên áp kết quả kiểm thử argv của `tool.exe` cho `tool.cmd` cùng tên không?

**Đáp án:** Không. Batch đi qua CMD parser, có luật riêng và đường fallback tương thích theo phiên bản PowerShell.

### Bài 13 — PowerShell mode

**Hỏi:** Từ phiên bản PowerShell nào có mode `Legacy`, `Standard`, `Windows` cho native argument passing?

**Đáp án:** PowerShell **7.3**.

### Bài 14 — Stop-parsing

**Hỏi:** `--%` có ngăn CMD `/c` mở rộng biến `%NAME%` và parse `&` không?

**Đáp án:** Không. Nó tác động parser PowerShell theo luật riêng; CMD phía sau vẫn có thể parse command text.

### Bài 15 — Python

**Hỏi:** Vì sao ưu tiên `subprocess.run([exe, arg], shell=False)` khi `exe` là native executable thật?

**Đáp án:** Nó giữ ranh giới argument ở API và tránh một chuỗi command để CMD parse lại. Với `.bat`/`.cmd` trên Windows vẫn cần xem ngoại lệ.

### Bài 16 — `shell=True`

**Hỏi:** Dùng `shell=True` để sửa lỗi path có dấu cách có hợp lý không?

**Đáp án:** Không. Nó bổ sung shell parser và rủi ro injection; nên sửa đường dẫn và truyền mảng arguments.

### Bài 17 — Node.js

**Hỏi:** `spawn(file,args,{shell:false})` khác `exec(command)` ở đâu?

**Đáp án:** `spawn` với executable direct tách file/args và không cần shell; `exec` dùng **command string** qua shell theo contract, có thêm parse.

### Bài 18 — CWD

**Hỏi:** `cd` trong CMD con có đổi CWD của PowerShell cha không?

**Đáp án:** Không. Child process không tự sửa working directory của parent.

### Bài 19 — Status

**Hỏi:** `$LASTEXITCODE` sau `cmd /c` cho biết gì?

**Đáp án:** Mã thoát của **CMD process**. Nó không tự chứng minh từng command bên trong đã thành công nếu wrapper không truyền status đúng.

### Bài 20 — Dữ liệu dài

**Hỏi:** Với JSON nhiều dòng chứa `%`, `!`, `&`, nên truyền qua kênh nào khi tool hỗ trợ?

**Đáp án:** **File dữ liệu hoặc stdin có protocol rõ** tới executable trực tiếp, thay vì ghép JSON vào CMD command text.

### Bài 21 — Mã hóa

**Hỏi:** Encode command text thành Base64 có tự chống injection không?

**Đáp án:** Không. Sau decode, shell vẫn parse và chạy **code**; encoding không làm dữ liệu trở thành an toàn.

### Bài 22 — API thay shell

**Hỏi:** Ứng dụng Python chỉ cần liệt kê file trong directory. Cần `cmd /c dir` không?

**Đáp án:** Thường không. Dùng `pathlib` hoặc API filesystem giúp tránh parser/locale của CMD.

### Bài 23 — Secret

**Hỏi:** Có nên log toàn bộ `cmd /c` command text để debug nếu chứa token?

**Đáp án:** Không. Log có thể làm lộ secret; ưu tiên metadata, exit code và test bằng dữ liệu giả đã được làm sạch.

### Bài 24 — Checklist phân tầng

**Hỏi:** Trước khi sửa một chuỗi quote dài, nên ghi ra ba thông tin gì?

**Đáp án:** **Shell/parser nào nhận từng đoạn**, **đoạn nào là code và đoạn nào là data**, và **executable cuối nhận argv gì**. Sau đó mới chọn cách loại bỏ tầng parse hoặc test escaping theo hợp đồng.

## 65. Checklist chống lỗi khi lồng CMD

- [ ] Đã biết shell ngoài và shell trong là gì?
- [ ] Đã xác định executable cuối là `.exe` hay `.cmd`/`.bat`?
- [ ] Đã đếm các tầng `/c`, `-Command`, `bash -c`, `call`, `for /f`?
- [ ] Đã phân biệt **command text** với **argument array**?
- [ ] Dữ liệu chưa tin cậy không bị nối trực tiếp vào command text?
- [ ] Đã ưu tiên direct invocation hoặc API thay vì CMD khi có thể?
- [ ] Nếu cần CMD built-in, có thể dùng API tương đương thay thế không?
- [ ] Đã kiểm tra `&`, `|`, `<`, `>`, `&&`, `||` có bị parse thành cấu trúc lệnh không?
- [ ] Đã kiểm tra `%NAME%` expansion trong CMD?
- [ ] Đã xác định delayed expansion đang bật hay tắt?
- [ ] Đã kiểm tra dữ liệu có dấu `!` trong batch?
- [ ] Không dùng caret/quote thử-sai mà không có integration test?
- [ ] Không dùng `call` như cách eval dynamic command?
- [ ] Không dùng `for /f` để truyền byte dữ liệu tùy ý?
- [ ] Không dùng `cmd /s` hoặc `/d` như “công tắc chống injection”?
- [ ] Không coi PowerShell `--%` là biện pháp vô hiệu CMD parsing?
- [ ] Nếu dùng Python, đã phân biệt executable với batch exception của `shell=False`?
- [ ] Nếu dùng Node.js, đã xét `exec` nhận command string qua shell?
- [ ] Nếu dùng `Start-Process`, đã hiểu `-ArgumentList` có thể nối argument string?
- [ ] Đã chốt đường dẫn executable, PATH/PATHEXT và working directory?
- [ ] Đã kiểm tra input có dấu cách, empty argument, quote, Unicode?
- [ ] Đã có phương án file/stdin khi input dài hoặc có cấu trúc?
- [ ] Đã tách secret khỏi log/command text nếu có thể?
- [ ] Đã kiểm tra timeout, cancellation và mã thoát của process?
- [ ] `ERRORLEVEL`/`$LASTEXITCODE`/`returncode` có được lưu ngay?
- [ ] Không có lệnh log phụ che status thực?
- [ ] Đã dùng argv observer để test executable cuối thay vì suy đoán?
- [ ] Đã test môi trường headless/CI với cùng shell version và configuration?
- [ ] Không thử payload phá hoại trong bài lab hoặc máy production?

## 66. Tài liệu tham khảo

- [Microsoft Learn — `cmd`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd): `/c`, `/k`, `/d`, `/s`, `/v`, các ký tự đặc biệt.
- [Microsoft Learn — `call`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/call): gọi batch và subroutine.
- [Microsoft Learn — `for /f`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/for): parsing command output/token.
- [Microsoft Learn — `setlocal`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setlocal): command extensions và delayed expansion.
- [Microsoft Learn — PowerShell `about_Parsing`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing): parser, native argument passing và stop-parsing token.
- [Microsoft Learn — PowerShell `Start-Process`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process): `ArgumentList`, `-Wait`, `-PassThru`.
- [Python documentation — `subprocess`](https://docs.python.org/3/library/subprocess.html): `shell`, list of arguments, Windows batch caveats.
- [Node.js documentation — `child_process`](https://nodejs.org/api/child_process.html): `spawn`/`exec` và xử lý batch files trên Windows.

Tài liệu này mô tả **cơ chế tổng quát**; chi tiết quote, batch invocation và native argv có thể thay đổi theo Windows, PowerShell và runtime. Với hệ thống thực tế, cần kiểm chứng bằng **đúng phiên bản và executable đích**, đặc biệt khi dữ liệu chứa ký tự đặc biệt.

## 67. Tổng kết

**Rủi ro lớn nhất khi lồng CMD với shell khác là biến dữ liệu thành mã lệnh để parser tiếp theo diễn giải.** Dấu nháy của PowerShell, Bash hoặc chuỗi Python có thể hoàn thành nhiệm vụ ở tầng ngoài, nhưng khi bạn đưa giá trị vào `cmd.exe /c`, CMD sẽ áp luật riêng với `&`, `|`, redirection, `%NAME%`, `!NAME!`, `^`, block và quote. Batch có thể phát sinh thêm lượt phân tích qua `call`, `for /f` hoặc wrapper khác.

Do đó, đừng chữa lỗi bằng cách **ghép chuỗi lệnh dài hơn rồi thêm quote/caret theo thử-sai**. Khi chạy native executable, hãy giữ tên file thực thi tách khỏi **mảng đối số**: `& $exe @args` trong PowerShell, `subprocess.run([exe,...], shell=False)` cho executable trực tiếp trong Python hoặc `spawn(file,args,{shell:false})` trong Node.js. Nếu chỉ cần xử lý file, dùng API filesystem. Với dữ liệu dài hoặc có cấu trúc, dùng **file hoặc stdin có hợp đồng rõ**.

Khi thật sự cần CMD vì built-in hoặc batch legacy, hãy **ghi rõ mọi tầng parse, chế độ CMD, loại đích, nguồn input, status và phương pháp test**. Kiểm tra các trường hợp dấu cách, `%`, `!`, `&`, quote, Unicode và input rỗng bằng ví dụ vô hại, thu status đúng qua các process, và không log secret. Ranh giới code/data rõ ràng là cơ sở để tự động hóa an toàn, dễ tái hiện và dễ bảo trì.
