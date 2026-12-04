# Vai trò set, setx và API System.Environment

Bạn mở **Command Prompt**, gõ `set APP_MODE=dev` rồi chạy một công cụ: nó nhận được giá trị `dev`. Sau khi đóng cửa sổ, mở Command Prompt mới và thử lại, biến đó có thể không còn. Bạn chuyển sang `setx APP_MODE dev`, thấy thông báo lưu thành công, nhưng `echo %APP_MODE%` ngay tại cửa sổ cũ lại không hiển thị giá trị mới. Trong PowerShell, `$env:APP_MODE = 'dev'` hoạt động tức thì, còn `[System.Environment]::SetEnvironmentVariable(..., 'User')` ghi cấu hình bền vững nhưng không đồng thời cập nhật mọi tiến trình đang chạy.

Đây là những hành vi có chủ đích, không phải ba cách viết tương đương. Để cấu hình môi trường Windows đúng, phải phân biệt **môi trường của một process hiện tại** với **giá trị được lưu để tạo môi trường cho những process sau này**.

Trong chương **Môi trường Windows** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này tập trung vào `set` của `cmd.exe`, công cụ `setx` và API .NET `System.Environment`; đồng thời đối chiếu PowerShell, `PATH`, quá trình khởi động shell, quoting, đối số, CWD, luồng vào ra và mã thoát. Các ví dụ ưu tiên thao tác với biến có tên `LESSON_ENV_DEMO` để tránh thay đổi cấu hình thật ngoài ý muốn.

Sau bài học, bạn có thể:

- Giải thích **Process**, **User** và **Machine** là ba phạm vi khác nhau của cấu hình môi trường trên Windows.
- Dùng `set` trong CMD để đọc, đặt, xóa và giới hạn thời gian tồn tại của biến trong một phiên.
- Hiểu `setlocal`/`endlocal`, cách mở rộng `%VAR%` và `!VAR!` trong batch, tránh lỗi parse theo khối.
- Biết `setx` **ghi cấu hình cho process tương lai**, không thay đổi tức thì environment của terminal hiện tại.
- Sử dụng `[System.Environment]::GetEnvironmentVariable()` và `SetEnvironmentVariable()` với `EnvironmentVariableTarget` đúng phạm vi.
- Phân biệt PowerShell `$env:NAME` với biến PowerShell thông thường và alias `set`.
- Chỉnh cấu hình `PATH` theo cách có kiểm soát, tránh cắt mất chuỗi dài hoặc ghi đè nhầm nguồn User/Machine.
- Chẩn đoán sự khác biệt giữa terminal, IDE, CI, Windows Service và process được khởi chạy từ parent cũ.
- Tránh in secrets, sửa registry bừa bãi hoặc tự động hóa việc ghi môi trường bền vững khi không cần.

## 1. Ba lớp phải phân biệt: process, user và machine

Trong Windows, một process có một **environment block**: tập các tên và giá trị biến được cung cấp khi process được tạo. Process có thể đọc, thay đổi và truyền bản sao environment này cho process con. Nhưng còn có những giá trị được **lưu bền vững** ở phạm vi User và Machine, thường được Windows và launcher dùng làm nguồn khi xây dựng environment cho các process mới.

| Phạm vi | Ý nghĩa | Tính bền vững điển hình |
| --- | --- | --- |
| **Process** | Environment block của tiến trình hiện tại | Mất khi process kết thúc |
| **User** | Thiết lập môi trường bền vững cho tài khoản hiện hành | Lưu qua các phiên, tùy cách launcher áp dụng |
| **Machine** | Thiết lập môi trường dùng chung ở cấp máy | Lưu qua các phiên, thường cần quyền quản trị để thay đổi |

**Không nên hiểu User/Machine như ba “bản sao đang đồng bộ trực tiếp” với Process.** Một process đang mở có thể giữ giá trị cũ dù cấu hình User/Machine vừa được thay đổi; và một biến Process mới đặt không tự được lưu vào User hay Machine.

Ví dụ: một IDE khởi động từ trước có `PATH` cũ, sau đó người dùng cài tool và cập nhật User `PATH`. Terminal mới do chính IDE cũ tạo có thể vẫn kế thừa môi trường cũ của IDE.

## 2. Process nhận môi trường từ launcher, không đọc lại registry mỗi lần dùng biến

Một mô hình đơn giản:

```mermaid
flowchart TD
    A["Thiết lập User / Machine được lưu"] --> B["Đăng nhập / launcher tạo môi trường ban đầu"]
    B --> C["Explorer, terminal, IDE hoặc service manager"]
    C --> D["Process con nhận environment khi được tạo"]
    D --> E["CMD set / PowerShell Env: sửa process hiện tại"]
    A --> F["setx / System.Environment với User hoặc Machine"]
    F -.-> G["Có thể ảnh hưởng process được khởi tạo sau"]
    E --> H["Process con sau này có thể kế thừa giá trị mới"]
```

Sơ đồ cố ý dùng từ **“có thể”**: thời điểm launcher cập nhật environment, cơ chế thông báo thay đổi và cách khởi động process tiếp theo có ảnh hưởng đến giá trị thực tế. Không thể khẳng định chỉ cần gọi `setx` thì **mọi** chương trình đang chạy hoặc **mọi** tiến trình mới từ bất kỳ parent nào đều tự nhận giá trị đó.

Quy tắc thực hành: **đo trong đúng tiến trình sử dụng biến** và lưu ý parent nào đã khởi tạo nó.

## 3. `set` là lệnh nội bộ của CMD, không phải lệnh ghi registry

Trong **Command Prompt** (`cmd.exe`):

```bat
set "LESSON_ENV_DEMO=hello"
echo %LESSON_ENV_DEMO%
```

Kết quả:

```text
hello
```

`set` thay đổi environment của **CMD process hiện tại**. Những process con được tạo **sau đó**, nếu kế thừa environment theo cách thông thường, có thể nhận giá trị `hello`.

Đặc tính quan trọng:

- Không cần quyền quản trị để đặt biến riêng của CMD hiện tại.
- Không ghi User/Machine environment vào registry.
- Không tự sửa environment của process cha đã khởi chạy CMD.
- Không tự thay environment của cửa sổ CMD khác đã chạy.
- Phù hợp cho **thiết lập tạm trong một phiên, một script hoặc một lần thử**.

Khi cần đặt giá trị có dấu cách trong CMD, dùng cú pháp `set "NAME=value"` để hạn chế việc vô tình đưa dấu cách cuối dòng vào giá trị. Hai dấu nháy ngoài cùng là cách bao cú pháp cho builtin, **không nằm trong giá trị biến**.

## 4. Đọc và xóa biến bằng `set` đúng cách

Trong CMD:

```bat
set "LESSON_ENV_DEMO=temporary"
set LESSON_ENV_DEMO

set "LESSON_ENV_DEMO="
set LESSON_ENV_DEMO
```

Lời gọi `set LESSON_ENV_DEMO` không có dấu `=` sẽ liệt kê những biến bắt đầu bằng chuỗi đó (nếu có). Sau khi `set "LESSON_ENV_DEMO="`, biến bị **loại khỏi environment của CMD hiện tại**; lệnh liệt kê có thể báo không tìm thấy biến và trả trạng thái lỗi.

Phân biệt:

| Câu lệnh CMD | Tác dụng |
| --- | --- |
| `set` | Liệt kê các biến hiện có trong CMD hiện tại |
| `set NAME` | Liệt kê tên biến có tiền tố `NAME`, không bảo đảm là đúng một tên |
| `set "NAME=value"` | Đặt giá trị trong CMD hiện tại |
| `set "NAME="` | Xóa biến khỏi CMD hiện tại |
| `echo %NAME%` | Mở rộng biến theo cú pháp CMD rồi in |

**Tránh đưa kết quả `set` không đối số vào log CI hoặc ticket hỗ trợ**: environment có thể chứa token, khóa truy cập, cookie hoặc dữ liệu riêng tư. Khi cần kiểm tra, chỉ truy vấn tên biến cho phép và che giá trị nếu nhạy cảm.

## 5. `set` ảnh hưởng các child, không quay ngược về process cha

Trong cửa sổ CMD, thử:

```bat
set "LESSON_ENV_DEMO=parent-value"
cmd /c "echo Child sees: %LESSON_ENV_DEMO%"
```

Lệnh `cmd /c` tạo tiến trình CMD con, thường kế thừa environment mà parent đã đặt. Tuy nhiên, khi mở rộng `%LESSON_ENV_DEMO%` trong chuỗi lệnh, **CMD cha có thể thay thế biến trước khi process con nhận command line**. Vì vậy đoạn trên chủ yếu minh họa giá trị đang có, **không phải phép đo độc lập tốt nhất của environment trong child**.

Để thấy trực tiếp biến trong child, dùng một chương trình in environment trong chính process đó, hoặc tách thành một tệp batch thử nghiệm được child thực thi:

```bat
rem Trong child-check.cmd:
@echo off
echo Child sees: %LESSON_ENV_DEMO%
```

Sau đó trong CMD cha:

```bat
set "LESSON_ENV_DEMO=parent-value"
cmd /c child-check.cmd
```

Nếu trong `child-check.cmd` có `set "LESSON_ENV_DEMO=child-only"`, giá trị đó không tự quay về CMD cha sau khi child thoát.

## 6. `setlocal` và `endlocal` cô lập thay đổi trong batch

Batch script có thể dùng `setlocal` để giới hạn phạm vi những thay đổi môi trường:

```bat
@echo off
set "LESSON_ENV_DEMO=outer"

setlocal
set "LESSON_ENV_DEMO=inner"
echo Inside: %LESSON_ENV_DEMO%
endlocal

echo Outside: %LESSON_ENV_DEMO%
```

Kết quả mong đợi:

```text
Inside: inner
Outside: outer
```

`setlocal` bắt đầu một phạm vi environment cục bộ bên trong batch; `endlocal` khôi phục trạng thái trước đó. Có thể lồng nhiều mức `setlocal`, nhưng phải thiết kế thứ tự đóng phạm vi rõ ràng.

Nhiều batch dùng `setlocal EnableExtensions DisableDelayedExpansion` hoặc `EnableDelayedExpansion` để quản lý hành vi parse. Đây là **cơ chế của CMD batch**, không phải một cách lưu environment User/Machine.

## 7. `%NAME%` trong CMD có thể được mở rộng trước khi các lệnh trong khối chạy

CMD có quy tắc mở rộng biến **theo lúc parse**, gây kết quả khó hiểu trong các khối ngoặc:

```bat
@echo off
set "LESSON_ENV_DEMO=before"

(
    set "LESSON_ENV_DEMO=after"
    echo Percent expansion: %LESSON_ENV_DEMO%
)
```

Kết quả của `%LESSON_ENV_DEMO%` có thể vẫn là `before`, bởi CMD đã parse và mở rộng **toàn bộ khối lệnh** trước khi thực hiện `set` bên trong.

Để tham chiếu giá trị theo thời điểm thực thi trong batch, có **delayed expansion**:

```bat
@echo off
setlocal EnableDelayedExpansion
set "LESSON_ENV_DEMO=before"

(
    set "LESSON_ENV_DEMO=after"
    echo Delayed expansion: !LESSON_ENV_DEMO!
)
endlocal
```

Khi delayed expansion bật, `!LESSON_ENV_DEMO!` thường nhận `after`. Tuy nhiên dấu `!` có thể bị giải thích đặc biệt trong dữ liệu đầu vào và chuỗi có ký tự đặc biệt; **không bật delayed expansion bừa bãi với nội dung chưa được kiểm tra**, nhất là khi thao tác tên tệp.

## 8. `set /a` và `set /p` không phải công cụ lưu biến bền vững

CMD còn có những cách sử dụng `set` khác:

```bat
set /a COUNTER=3+4
echo %COUNTER%
```

`set /a` tính biểu thức **số học nguyên** theo quy tắc CMD. Kết quả là biến trong CMD hiện tại, không tự ghi vào cấu hình User/Machine.

```bat
set /p "ANSWER=Nhap ten: "
echo You entered: %ANSWER%
```

`set /p` nhận một dòng văn bản từ **stdin**, không tự phân biệt input đến từ terminal hay pipe. Đừng dùng nó để yêu cầu xác nhận hành động nguy hiểm trong một bước CI có stdin là dữ liệu. Khi input rỗng/EOF, hãy kiểm tra trạng thái và nội dung theo hợp đồng thay vì giả định đã có câu trả lời.

Hai tùy chọn này thay đổi **cách CMD tạo giá trị**, không thay đổi phạm vi lưu trữ. Chúng cũng không thay thế quoting, kiểm tra mã thoát và xử lý input an toàn.

## 9. `setx` giải quyết bài toán khác `set`

Windows cung cấp tiện ích `setx.exe` để lưu biến môi trường theo **phạm vi User** hoặc **Machine** cho các process sau.

Trong CMD:

```bat
setx LESSON_ENV_DEMO "persisted-value"
```

Lệnh này hướng tới việc **lưu** giá trị `LESSON_ENV_DEMO=persisted-value` trong cấu hình environment User, thay vì chỉ gán một biến trong CMD process hiện tại.

Điểm cần nhớ:

- `setx` là **tiện ích ngoài**, còn `set` là builtin của `cmd.exe`.
- `setx` mặc định tác động phạm vi **User**; `/M` dùng cho phạm vi **Machine**.
- `setx` **không sửa environment của cửa sổ CMD đang gọi**.
- Process đã chạy cũng **không được cập nhật tự động** chỉ vì registry đã đổi.
- Một terminal tương lai có thể nhận giá trị mới nếu launcher/session lấy environment đã cập nhật.

Ví dụ kiểm tra ngay sau `setx`:

```bat
set "LESSON_ENV_DEMO=temporary"
setx LESSON_ENV_DEMO "persisted-value"
echo %LESSON_ENV_DEMO%
```

Trong CMD hiện tại, `echo` vẫn in `temporary`. Đó là **kết quả đúng theo thiết kế**. Đừng lặp `setx` nhiều lần với hy vọng cửa sổ cũ sẽ cập nhật.

## 10. `setx` không phải cơ chế “đồng bộ mọi cửa sổ”

Sau khi lưu biến bằng `setx`:

1. **CMD hiện tại** vẫn giữ giá trị của nó.
2. **PowerShell hiện tại** không tự sửa `$env:...`.
3. **IDE đã chạy** có thể tiếp tục dùng bản sao environment cũ.
4. **Child mới của IDE cũ** có thể kế thừa environment cũ, dù có được tạo sau khi gọi `setx`.
5. **Một process mới từ launcher đã cập nhật environment** có thể nhận giá trị mới.

Vì vậy câu “đóng rồi mở lại terminal” là mẹo thường hữu ích, nhưng **chưa chắc đủ** nếu parent vẫn là ứng dụng lâu sống giữ environment cũ. Có thể cần khởi động lại chính IDE/launcher, đăng nhập lại hoặc dùng cơ chế cập nhật environment mà hệ thống triển khai hỗ trợ.

Không nên sửa environment bền vững như một bước phụ trong mỗi lần chạy script để “chắc chắn” process con nhận biến. Khi cần một biến cho **một lệnh**, hãy truyền trực tiếp cho process đó.

## 11. Phạm vi User của `setx`

Trong một tài khoản Windows:

```bat
setx LESSON_ENV_DEMO "user-setting"
```

thường lưu cấu hình cho **người dùng hiện tại**, không đòi quyền quản trị để sửa biến thuộc quyền tài khoản. Trên Windows, các giá trị User environment thường được lưu ở vị trí registry như:

```text
HKEY_CURRENT_USER\Environment
```

Đó là **mô tả vị trí lưu** để hiểu cơ chế, không phải lời khuyên sửa registry thủ công. Registry còn có quy tắc về kiểu giá trị, mở rộng biến, thông báo cập nhật và quyền truy cập; thao tác sai có thể làm môi trường đăng nhập bị hỏng.

Để kiểm tra **giá trị được lưu** mà không cần chờ CMD mới, PowerShell có thể sử dụng API `System.Environment` với target `User` (phần sau). Việc đọc giá trị User từ API là một phép kiểm tra **nguồn lưu**, không chứng minh mọi process đã nhận giá trị đó.

## 12. `setx /M` tác động phạm vi Machine

Ví dụ cú pháp:

```bat
rem CHỈ MINH HỌA; KHÔNG chạy trên máy chưa được phép quản trị:
setx LESSON_ENV_DEMO "machine-setting" /M
```

`/M` yêu cầu lưu biến môi trường **cấp máy**, thường đòi quyền phù hợp (ví dụ phiên CMD có đặc quyền quản trị). Trên Windows, các thiết lập môi trường Machine thường được lưu dưới vùng registry:

```text
HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\Session Manager\Environment
```

Không nên dùng `/M` để sửa lỗi cho **một script cá nhân**: nó tạo thay đổi bền vững có thể ảnh hưởng nhiều người dùng và ứng dụng.

Khi User và Machine cùng khai báo một tên, giá trị process được xây dựng còn phụ thuộc cách phiên/launcher tổng hợp environment. **`Path` là trường hợp đặc biệt** thường có quy tắc kết hợp các mục User/Machine; không dựa trên công thức “User luôn thay hoàn toàn Machine” cho mọi khóa và mọi cách khởi chạy.

## 13. `setx` thường xuyên bị dùng sai với `PATH`

Một lệnh dễ gặp nhưng nguy hiểm:

```bat
rem KHÔNG KHUYẾN KHÍCH:
rem setx PATH "%PATH%;C:\Tools"
```

Lý do:

1. `%PATH%` đang là **giá trị process hiệu lực**, có thể đã gộp các phần của User/Machine và cả thay đổi tạm.
2. Ghi lại toàn bộ chuỗi đó vào **User Path** có thể tạo các thư mục **bị lặp**, thứ tự tìm lệnh sai hoặc gây khó phân biệt nguồn thực.
3. `setx` có thể mở rộng những tham chiếu biến trong dữ liệu trước khi lưu, làm mất ý định giữ chuỗi như `%SystemRoot%`.
4. Công cụ `setx` có những giới hạn xử lý độ dài được tài liệu Windows ghi nhận; các phiên bản/tình huống có thể **cắt cụt** dữ liệu dài (một giới hạn thường được nêu là 1.024 ký tự).
5. Cửa sổ CMD hiện tại vẫn không tự có `PATH` mới, nên người dùng dễ lặp lệnh và gây hỏng cấu hình.

**Khi cần thêm thư mục vào User Path bền vững**, ưu tiên UI quản lý Environment Variables của Windows hoặc API có kiểm tra, đọc **đúng target User**, chuẩn hóa, loại trùng và bảo toàn dữ liệu gốc. Không lấy `PATH` hiệu lực rồi mặc định ghi toàn bộ sang một target khác.

Với nhu cầu chỉ trong một lần chạy:

```bat
set "PATH=C:\Tools;%PATH%"
tool.exe
```

thường phù hợp hơn thay đổi registry. Dù vậy, chính ví dụ này cũng cần xem `C:\Tools` có đáng tin cậy và có nên được ưu tiên trước các thư mục khác hay không.

## 14. Hạn chế của `setx` khi giá trị có ký tự đặc biệt

Trong CMD, ký tự như `&`, `|`, `<`, `>`, `^`, `%` và dấu nháy có thể có ý nghĩa trong quá trình **phân tích dòng lệnh**. Vì vậy:

```bat
setx LESSON_ENV_DEMO "D:\Team Reports"
```

có thể dùng cho một đường dẫn chứa khoảng trắng đơn giản, nhưng không phải bảo đảm mọi chuỗi đầu vào tùy ý đều giữ nguyên.

Đặc biệt, `%NAME%` có thể được CMD **mở rộng trước khi `setx.exe` nhận đối số**, và `setx` còn có hành vi riêng khi xử lý tham chiếu biến. Khi giá trị đến từ dữ liệu người dùng, **không xây chuỗi shell lệnh bằng nối text rồi gọi `cmd /c`**.

Trong PowerShell, cách dùng API .NET với giá trị là đối số phương thức thường giúp tránh một lớp parse bằng CMD:

```powershell
[Environment]::SetEnvironmentVariable(
    'LESSON_ENV_DEMO',
    'D:\Team Reports',
    [EnvironmentVariableTarget]::User
)
```

Lệnh trên **thực sự lưu User setting** nếu được chạy trên Windows và có quyền phù hợp. Chỉ thử với biến dành riêng cho bài học; không áp thẳng cho `Path`, secrets hoặc biến ứng dụng production.

## 15. Một lệnh cần biến ngay: ưu tiên process scope, không dùng `setx`

Nếu nhu cầu là “chỉ lần chạy này có `APP_MODE=debug`”, cách đúng là thiết lập cho **process hiện tại và child**:

CMD:

```bat
setlocal
set "APP_MODE=debug"
my-app.exe
endlocal
```

PowerShell:

```powershell
$env:APP_MODE = 'debug'
& '.\my-app.exe'
```

`my-app.exe` là tên minh họa cho executable do bạn có quyền chạy. Khi thực thi thật, cần kiểm tra đường dẫn, quoting và mã thoát; đừng mặc định phần mềm tồn tại.

**Vì sao không `setx APP_MODE debug`?** Vì nó ghi thiết lập bền vững của User, có phạm vi ảnh hưởng rộng hơn một lần chạy, đồng thời **không cập nhật process hiện tại**. Những tác vụ cần cấu hình riêng từng run càng nên tránh thao tác User/Machine.

## 16. `System.Environment` là API, không phải một lệnh shell khác

Trong .NET, lớp `System.Environment` cung cấp các phương thức để **đọc và đặt environment variables** của process hoặc phạm vi lưu bền vững được hệ điều hành hỗ trợ.

PowerShell có thể gọi trực tiếp:

```powershell
[System.Environment]::GetEnvironmentVariable('LESSON_ENV_DEMO')
```

Hình thức này không truyền `EnvironmentVariableTarget` nên đọc environment **Process** theo hợp đồng API.

Với target tường minh:

```powershell
[Environment]::GetEnvironmentVariable(
    'LESSON_ENV_DEMO',
    [EnvironmentVariableTarget]::Process
)
```

`[Environment]` là cách viết ngắn khi kiểu `System.Environment` được nhận diện; enum `EnvironmentVariableTarget` giúp chọn phạm vi chính xác. Các overload này **không phải API trả về một biến hợp nhất từ cả ba target khi bạn yêu cầu một target cụ thể**.

## 17. Các giá trị của `EnvironmentVariableTarget`

Trên Windows, enum .NET có những giá trị thường dùng:

| Target | Ý nghĩa đọc/ghi | Ví dụ |
| --- | --- | --- |
| `Process` | Environment của process hiện tại | `[EnvironmentVariableTarget]::Process` |
| `User` | Environment bền vững của user hiện tại | `[EnvironmentVariableTarget]::User` |
| `Machine` | Environment bền vững của máy | `[EnvironmentVariableTarget]::Machine` |

Ví dụ đọc riêng ba nguồn:

```powershell
$name = 'LESSON_ENV_DEMO'
foreach ($target in @('Process', 'User', 'Machine')) {
    $value = [Environment]::GetEnvironmentVariable($name, $target)
    Write-Output "$target : <$value>"
}
```

Ví dụ này dùng tên biến **không nhạy cảm**. Khi truy vấn biến có thể chứa token, đừng in giá trị thật vào terminal/log. Nếu giá trị ở User và Machine khác nhau, điều đó **không tự cho biết** mọi process sẽ chọn giá trị nào khi được khởi chạy.

Trên **Linux/macOS**, các overload `User`/`Machine` của .NET có hành vi/hỗ trợ khác Windows. Bài này hướng đến Windows; không sao chép kỳ vọng lưu registry sang PowerShell 7 chạy trên Unix.

## 18. Đọc khác ghi: `GetEnvironmentVariable` và `SetEnvironmentVariable`

Hai lời gọi đều có tên `System.Environment` nhưng ý nghĩa khác:

```powershell
$value = [Environment]::GetEnvironmentVariable(
    'LESSON_ENV_DEMO',
    'User'
)
```

Lệnh trên **chỉ đọc** giá trị User đã lưu.

```powershell
[Environment]::SetEnvironmentVariable(
    'LESSON_ENV_DEMO',
    'api-user-value',
    'User'
)
```

Lệnh này **ghi thay đổi bền vững** vào User environment trên Windows. Trước khi chạy để học, nên chọn tên biến thử riêng như `LESSON_ENV_DEMO` và hiểu rằng giá trị đó có thể ảnh hưởng các process tương lai; sau bài cần có kế hoạch dọn.

PowerShell sử dụng khả năng chuyển chuỗi `'User'`/`'Process'`/`'Machine'` sang enum trong lời gọi. Để dễ đọc trong code dài và hạn chế nhập nhầm, có thể dùng kiểu enum tường minh.

## 19. `SetEnvironmentVariable` không có target mặc định là User

Một lỗi thường gặp là viết:

```powershell
[Environment]::SetEnvironmentVariable('LESSON_ENV_DEMO', 'value')
```

rồi mong cấu hình tồn tại trong cửa sổ tương lai. **Overload hai tham số này đặt trong Process hiện tại**, không ghi User/Machine.

Tương đương về phạm vi:

```powershell
[Environment]::SetEnvironmentVariable(
    'LESSON_ENV_DEMO',
    'value',
    [EnvironmentVariableTarget]::Process
)
```

Tương tự, đọc `GetEnvironmentVariable('NAME')` lấy Process hiện tại, không tự đọc User/Machine nếu process chưa có biến ấy.

Muốn bền vững, phải **chỉ rõ target User hoặc Machine** và thực hiện trong runtime/nền tảng hỗ trợ.

## 20. Xóa biến theo target bằng `null` trong API

Trên Windows, để **xóa** một biến đã lưu trong phạm vi User, có thể dùng API và giá trị `$null`:

```powershell
[Environment]::SetEnvironmentVariable(
    'LESSON_ENV_DEMO',
    $null,
    [EnvironmentVariableTarget]::User
)
```

Đây là thao tác **ghi/xóa bền vững**; chỉ chạy với biến do bạn tạo để thử, không áp dụng tùy tiện cho `Path`, `TEMP`, `TMP` hoặc biến ứng dụng thật.

Để xóa biến **Process** hiện tại:

```powershell
[Environment]::SetEnvironmentVariable(
    'LESSON_ENV_DEMO',
    $null,
    [EnvironmentVariableTarget]::Process
)
```

Hai thao tác khác nhau. Xóa User không buộc process đang chạy phải xóa bản sao; xóa Process không xóa giá trị được lưu ở User/Machine.

**Đừng xem `setx NAME ""` là API xóa biến đáng tin cậy cho mọi phiên bản.** Với nhu cầu xóa đúng một scope, dùng UI quản lý hoặc API với target và thao tác delete tường minh.

## 21. Xem cả ba target mà không vô tình ghi môi trường

Một script PowerShell kiểm tra **chỉ đọc**:

```powershell
$variableName = 'LESSON_ENV_DEMO'

$targets = @(
    [EnvironmentVariableTarget]::Process
    [EnvironmentVariableTarget]::User
    [EnvironmentVariableTarget]::Machine
)

foreach ($target in $targets) {
    $value = [Environment]::GetEnvironmentVariable(
        $variableName, $target
    )

    if ($null -eq $value) {
        Write-Output "$target -> <not set>"
    }
    else {
        Write-Output "$target -> <$value>"
    }
}
```

Đoạn này cho bạn thấy vì sao process hiện tại có thể đọc `temporary` trong khi User target lưu `persisted`, hoặc Machine đã có một giá trị khác.

**Không dùng báo cáo in giá trị đầy đủ với tên biến nhạy cảm**. Nếu chỉ cần so sánh sự hiện diện, thay phần in `$value` bằng dấu `present`/`missing`; hash/độ dài giá trị cũng có thể tiết lộ thông tin trong một số ngữ cảnh.

## 22. API có thể cho biết giá trị đã lưu, nhưng không thể sửa mọi process

Giả sử PowerShell đang chạy có:

```powershell
$env:LESSON_ENV_DEMO = 'process-old'
[Environment]::SetEnvironmentVariable(
    'LESSON_ENV_DEMO',
    'user-new',
    'User'
)
```

Ngay trong cùng phiên, kết quả của:

```powershell
$env:LESSON_ENV_DEMO
[Environment]::GetEnvironmentVariable('LESSON_ENV_DEMO', 'User')
```

có thể lần lượt là `process-old` và `user-new`. Không mâu thuẫn: một lời gọi xem **Process**, lời gọi kia xem **User store**.

Muốn công việc tiếp theo trong **chính phiên này** dùng giá trị mới, cần đặt Process một cách rõ ràng:

```powershell
$env:LESSON_ENV_DEMO = 'user-new'
```

Nhưng thay đổi Process này vẫn không tự “phát sóng” cho mọi process khác. Nếu mục tiêu là sửa User setting, hãy tách bước lưu bền vững khỏi bước đặt cho process hiện tại.

## 23. PowerShell `Env:` là môi trường process, không phải biến PowerShell thường

PowerShell có **Environment provider**:

```powershell
$env:LESSON_ENV_DEMO = 'process-only'
Get-Item Env:LESSON_ENV_DEMO
```

Hoặc:

```powershell
[Environment]::GetEnvironmentVariable(
    'LESSON_ENV_DEMO',
    [EnvironmentVariableTarget]::Process
)
```

Cả hai hướng đến environment của **process PowerShell hiện tại**.

Ngược lại:

```powershell
$LessonEnvDemo = 'ordinary-powershell-variable'
Get-Variable LessonEnvDemo
```

định nghĩa một **biến PowerShell bình thường**, không phải biến environment được truyền cho các chương trình native con.

Do đó nếu một ứng dụng ngoài đọc `LESSON_ENV_DEMO` từ environment, `$LessonEnvDemo` không thay thế cho `$env:LESSON_ENV_DEMO`.

## 24. `set` trong PowerShell thường là alias, không phải builtin CMD

Trong PowerShell, thử:

```powershell
Get-Alias set
```

Trong cấu hình mặc định thông dụng, `set` là alias cho **`Set-Variable`**, không phải lệnh `set` của `cmd.exe`.

Vì vậy:

```powershell
set LESSON_ENV_DEMO 'ordinary-variable'
```

thường đặt **biến PowerShell**, không phải biến environment hay registry như người dùng CMD có thể tưởng.

Để đặt environment trong PowerShell:

```powershell
$env:LESSON_ENV_DEMO = 'process-value'
```

Để gọi lệnh `set` của CMD một cách thực sự, phải khởi chạy `cmd.exe`; nhưng lệnh `set` thực hiện trong **CMD con** không tự sửa environment của **PowerShell cha**:

```powershell
cmd /c 'set "LESSON_ENV_DEMO=child-only"'
```

Lời gọi này kết thúc thì child CMD cũng kết thúc. Khi cần thay đổi PowerShell process, hãy dùng `Env:` hoặc `System.Environment` với target Process.

## 25. Khác biệt chuỗi rỗng và biến không tồn tại trong PowerShell

Với cấu hình đầu vào, phải phân biệt:

- **Unset:** biến không có trong environment.
- **Empty:** biến có giá trị chuỗi rỗng, nếu runtime hỗ trợ lưu trạng thái đó.
- **Value:** biến có giá trị không rỗng, kể cả `'0'` hoặc `'false'`.

Các phiên bản PowerShell không hoàn toàn giống nhau về cách gán giá trị `''` hoặc `$null` cho `Env:`. Ví dụ, PowerShell 7.5 có khả năng giữ **environment variable với giá trị chuỗi rỗng**, trong khi Windows PowerShell 5.1 có thể xử lý thao tác ấy như xóa biến. Vì vậy không nên xây một bộ công cụ đa phiên bản phụ thuộc mặc định vào sự phân biệt “empty/unset” mà chưa thử runtime đích.

Ví dụ kiểm tra bằng Process API:

```powershell
$name = 'LESSON_ENV_DEMO'
$value = [Environment]::GetEnvironmentVariable($name, 'Process')

if ($null -eq $value) {
    Write-Output 'Unset'
}
elseif ($value -eq '') {
    Write-Output 'Empty'
}
else {
    Write-Output 'Has value'
}
```

Nếu ứng dụng cần chuỗi rỗng để **xóa một cấu hình ưu tiên thấp hơn**, nên thiết kế hợp đồng rõ ràng: hỗ trợ một cờ riêng `--clear`, một trường cấu hình có kiểu dữ liệu, hoặc parser có trạng thái “đã truyền” thay vì dựa vào mọi shell xử lý chuỗi rỗng như nhau.

## 26. So sánh CMD, PowerShell và API trong một bảng

| Tác vụ | CMD | PowerShell | API .NET |
| --- | --- | --- | --- |
| Đọc Process value | `echo %NAME%` hoặc `set NAME` | `$env:NAME` | `GetEnvironmentVariable('NAME')` |
| Đặt Process value | `set "NAME=value"` | `$env:NAME = 'value'` | `SetEnvironmentVariable('NAME','value','Process')` |
| Xóa Process value | `set "NAME="` | Cách xóa tùy phiên bản; API rõ nhất | `SetEnvironmentVariable('NAME',$null,'Process')` |
| Lưu User value | `setx NAME value` | Gọi API với `User` | `SetEnvironmentVariable('NAME','value','User')` |
| Lưu Machine value | `setx NAME value /M` | Gọi API với `Machine` | `SetEnvironmentVariable('NAME','value','Machine')` |
| Đọc riêng User/Machine | Công cụ registry/API hoặc PowerShell | Gọi API có target | `GetEnvironmentVariable('NAME','User'/'Machine')` |
| Giới hạn phạm vi batch | `setlocal`/`endlocal` | Tự quản lý Process value, không đồng nghĩa scope lệnh | Không tự cung cấp rollback |

Ba điểm mấu chốt:

1. `set` của CMD **khác `set` alias trong PowerShell**.
2. `setx` **không thay Process hiện tại**.
3. `System.Environment` có thể dùng **đúng scope**, nhưng ghi User/Machine là tác động bền vững, không phải phép gán cục bộ.

## 27. Tên biến trên Windows thường không phân biệt hoa/thường

Trên Windows, việc tra cứu tên environment variables nhìn chung **không phân biệt chữ hoa/chữ thường**. Ví dụ các cách viết:

```text
Path
PATH
path
```

thường nói đến cùng một tên biến trong bối cảnh Windows process environment.

Ngược lại, trên nhiều hệ Unix, `PATH` và `Path` có thể là **hai biến khác nhau**.

Điều này quan trọng khi:

- Script PowerShell chạy được trên Windows nhưng được chuyển sang Linux/macOS.
- Bạn thiết lập biến khác chữ hoa/thường trong JSON, file cấu hình hoặc pipeline.
- Bộ công cụ ghép những tên biến từ nhiều nguồn và vô tình tạo các tên trùng nhau trên Windows.

**Không khuyến khích tạo hai biến chỉ khác chữ hoa/thường** trong ứng dụng đa nền tảng. Hãy chọn một tên chuẩn, ghi tài liệu và xác thực cấu hình theo quy tắc rõ ràng.

## 28. `Path` không chỉ là một chuỗi: có User Path và Machine Path

Windows thường kết hợp thông tin từ nhiều nguồn để tạo biến `Path` hiệu lực của process. Vị trí tìm executable thực tế còn phụ thuộc shell, ứng dụng gọi, thứ tự thư mục và một số cơ chế tìm lệnh riêng của Windows.

Trong PowerShell, **đọc riêng từng nguồn trước khi sửa**:

```powershell
$userPath = [Environment]::GetEnvironmentVariable(
    'Path', [EnvironmentVariableTarget]::User
)
$machinePath = [Environment]::GetEnvironmentVariable(
    'Path', [EnvironmentVariableTarget]::Machine
)
$processPath = [Environment]::GetEnvironmentVariable(
    'Path', [EnvironmentVariableTarget]::Process
)

Write-Output ('User chars: {0}' -f $userPath.Length)
Write-Output ('Machine chars: {0}' -f $machinePath.Length)
Write-Output ('Process chars: {0}' -f $processPath.Length)
```

Đoạn trên tính **độ dài** chứ không in toàn bộ danh sách đường dẫn; với giá trị `$null`, PowerShell thường cho `Length` bằng 0 khi truy cập property theo cách thông dụng, nhưng ứng dụng thật nên kiểm tra `$null` rõ ràng.

**Không suy ra Process Path luôn đúng bằng chuỗi nối thẳng User Path + Machine Path.** Windows, session manager, launcher, process cha, ứng dụng hoặc công cụ kích hoạt môi trường (chẳng hạn virtual environment) có thể bổ sung hoặc thay đổi nó.

## 29. Cách cập nhật User Path có kiểm tra bằng `System.Environment`

Khi **thật sự muốn thay đổi bền vững** một thư mục trong User Path, hãy đọc **User target**, không lấy `$env:Path` hiệu lực rồi ghi ngược về User.

Ví dụ PowerShell cho **người học kiểm tra và phê duyệt trước khi chạy**:

```powershell
# Bản mô phỏng: không ghi registry.
$candidate = 'C:\Tools\Demo'
$userPath = [Environment]::GetEnvironmentVariable(
    'Path', [EnvironmentVariableTarget]::User
)

$parts = @($userPath -split ';' | Where-Object { $_ -ne '' })
$alreadyPresent = $parts |
    Where-Object { $_.TrimEnd('\') -ieq $candidate.TrimEnd('\') }

if ($alreadyPresent) {
    Write-Output 'Thư mục đã có trong User Path'
}
else {
    $newParts = @($parts) + @($candidate)
    $newPath = $newParts -join ';'
    Write-Output ("Dự kiến thêm: {0}" -f $candidate)
    Write-Output ("Số mục sau khi thêm: {0}" -f $newParts.Count)

    # Chỉ khi đã xác minh đường dẫn, backup và quyền sửa:
    # [Environment]::SetEnvironmentVariable('Path', $newPath, 'User')
}
```

**Giới hạn cố ý của mẫu:**

- Chỉ là **mô phỏng**, dòng ghi bị comment; không tự sửa máy.
- Kiểm tra trùng chỉ theo một cách so sánh đơn giản, không giải quyết đầy đủ biến dạng `%SystemRoot%`, dấu `/`/`\`, symbolic links, junctions và canonicalization.
- Phải kiểm tra `$candidate` có đúng thư mục, an toàn và đáng đưa lên `Path` hay không.
- Nếu User Path dùng tham chiếu biến hoặc định dạng registry đặc biệt, thao tác bằng API có thể làm thay đổi cách dữ liệu được biểu diễn. Hãy lưu bản sao cấu hình trước và thử trên môi trường đích.
- Khi nhiều chương trình sửa `Path` cùng lúc, thao tác “đọc rồi ghi” có thể ghi đè thay đổi của bên khác; UI/cơ chế quản lý cấu hình có giao dịch/quy trình triển khai phù hợp sẽ an toàn hơn.

## 30. `setx` và API không phải nơi lưu bí mật an toàn

Biến environment được thiết kế để **truyền cấu hình vào process**, không phải kho bí mật có bảo đảm cách ly tuyệt đối.

Rủi ro thường gặp:

- Đối số `setx API_TOKEN value` có thể xuất hiện trong lịch sử shell, log hoặc công cụ xem command line tùy nền tảng/cấu hình.
- User/Machine environment có thể được những process đủ quyền truy cập theo cơ chế hệ điều hành đọc hoặc kế thừa.
- Dump environment trong log CI làm lộ token.
- Process con vô tình nhận quá nhiều biến vì kế thừa môi trường cha.
- Mã lỗi hoặc lệnh `echo`/`Write-Output` in nội dung nhạy cảm.

Vì vậy **không khuyến khích lưu mật khẩu, token dài hạn hay private key bằng `setx`**. Dùng secret manager, Windows Credential Manager, cơ chế credentials của service/scheduler hoặc vault được tổ chức hỗ trợ; hạn chế quyền và thời gian tồn tại của secret.

Ngay cả khi chỉ đặt secret ở Process scope, nó vẫn có thể bị lộ qua debug/tracing, dump bộ nhớ hoặc những process con nhận environment. Cần xem đó là **một kênh phân phối cần kiểm soát**, không phải mã hóa dữ liệu.

## 31. User/Machine có thể được lưu đúng nhưng ứng dụng vẫn không thấy

Giả sử API trả:

```powershell
[Environment]::GetEnvironmentVariable('LESSON_ENV_DEMO', 'User')
```

là `persisted-value`, nhưng process của ứng dụng vẫn thấy `$null` hoặc giá trị cũ. Các nguyên nhân thường gặp:

1. Ứng dụng **đã chạy trước khi cập nhật**.
2. Ứng dụng được tạo bởi **launcher/IDE/service manager** vẫn giữ environment cũ.
3. Process chạy bằng **tài khoản khác**, nên User target được đọc thuộc một user khác.
4. Biến Process đã được launcher/ứng dụng **ghi đè**.
5. Windows Service hoặc scheduled task khởi chạy bằng cơ chế riêng.
6. Process là **PowerShell 7 trên WSL/Linux**, không dùng cùng Windows User/Machine store.
7. Tên biến hoặc cách gõ sai, hay script đọc nhầm một biến PowerShell thông thường.

**Không sửa lặp lại User/Machine store trước khi tìm parent process và runtime thực.** Phép thử có giá trị nhất là đọc **Process target ngay trong ứng dụng gặp lỗi**, rồi truy ngược nguồn tạo môi trường.

## 32. Thông báo cập nhật môi trường và `WM_SETTINGCHANGE`

Trên Windows, việc cập nhật các biến môi trường bền vững có thể đi kèm cơ chế thông báo hệ thống như `WM_SETTINGCHANGE` để một số thành phần/launcher biết thiết lập đã đổi.

Điều này **không đồng nghĩa Windows sửa trực tiếp mọi environment block** đang tồn tại. Ứng dụng phải có logic xử lý sự kiện, khởi tạo process mới từ nguồn đã cập nhật hoặc dùng cơ chế riêng để đọc lại cấu hình.

Không tự gửi thông báo hệ thống liên tục như một cách “buộc mọi app đổi `PATH`”. Nếu có một phần mềm doanh nghiệp quản lý môi trường hoặc một launcher đọc registry theo quy tắc riêng, cần dùng API quản lý cấu hình của chính hệ thống ấy.

Khi kiểm chứng một thay đổi của `setx`, phân biệt ba câu hỏi:

- **Đã lưu chưa?** Đọc `User`/`Machine` bằng API.
- **Process hiện tại đang có gì?** Đọc `Process` trong process ấy.
- **Launcher tạo child mới thế nào?** Kiểm tra environment tại child mới và đường khởi chạy.

## 33. Sửa môi trường trong một process PowerShell theo cách có khôi phục

Một kịch bản chạy thử chỉ cần biến `LESSON_ENV_DEMO` trong **một khối lệnh**. Tránh để script thay environment của PowerShell session gọi khi chạy xong:

```powershell
$name = 'LESSON_ENV_DEMO'
$original = [Environment]::GetEnvironmentVariable($name, 'Process')

try {
    [Environment]::SetEnvironmentVariable(
        $name,
        'temporary-debug',
        [EnvironmentVariableTarget]::Process
    )
    Write-Output "Process scope now: $env:LESSON_ENV_DEMO"

    # Đặt lệnh thử chỉ phụ thuộc môi trường trong phạm vi này.
}
finally {
    [Environment]::SetEnvironmentVariable(
        $name,
        $original,
        [EnvironmentVariableTarget]::Process
    )
}
```

Lệnh `finally` chạy khi chương trình kết thúc khối theo những cách bình thường/exception thích hợp, khôi phục giá trị Process trước đó (hoặc unset khi giá trị gốc là `$null`).

**Giới hạn:** đây là thay đổi **process-wide**, không phải biến chỉ thuộc một thread hoặc function. Nếu các tác vụ song song trong cùng process cùng đọc/sửa biến đó, chúng có thể gây race condition. Một lần process bị cưỡng bức kết thúc không nhất thiết thực thi `finally`, nhưng biến Process của process đã kết thúc cũng không tự trở thành thiết lập bền vững.

## 34. Truyền environment trực tiếp khi khởi chạy một child bằng .NET

Thay vì sửa User/Machine cho một lần chạy, trên Windows và PowerShell có thể thiết lập môi trường riêng cho **tiến trình con** bằng API process creation.

Ví dụ PowerShell dùng `System.Diagnostics.ProcessStartInfo`, chỉ tạo child CMD để in một biến thử:

```powershell
$startInfo = [System.Diagnostics.ProcessStartInfo]::new()
$startInfo.FileName = 'cmd.exe'
$startInfo.Arguments = '/d /c echo %LESSON_ENV_DEMO%'
$startInfo.UseShellExecute = $false
$startInfo.RedirectStandardOutput = $true
$startInfo.Environment['LESSON_ENV_DEMO'] = 'child-specific'

$process = [System.Diagnostics.Process]::Start($startInfo)
try {
    $output = $process.StandardOutput.ReadToEnd()
    $process.WaitForExit()
    Write-Output $output.TrimEnd()
    if ($process.ExitCode -ne 0) {
        throw "Child thất bại: $($process.ExitCode)"
    }
}
finally {
    $process.Dispose()
}
```

Trong child CMD, ký hiệu `%LESSON_ENV_DEMO%` được mở rộng **tại chính child**, và nó nhận giá trị `child-specific` từ `ProcessStartInfo.Environment`. Điều này không yêu cầu `setx`, không thay đổi registry và không sửa environment Process của PowerShell cha.

Chú ý:

- Mẫu dùng thuộc tính `Environment` theo API .NET hiện đại. Trên **Windows PowerShell 5.1/.NET Framework**, có thể cần sử dụng `EnvironmentVariables` của `ProcessStartInfo` thay cho thuộc tính hiện đại; kiểm tra runtime thực tế.
- Lệnh `cmd.exe` là minh họa Windows; không chạy nguyên xi trên Linux/macOS.
- Khi cần truyền **dữ liệu tùy ý** vào command line, không nối chuỗi vào `cmd /c` hoặc `Arguments` thiếu quoting. Ưu tiên danh sách đối số của API runtime phù hợp hoặc một executable nhận argv rõ ràng.
- Nếu child có thể ghi output rất lớn vào cả stdout và stderr, phải thiết kế việc đọc hai stream để tránh deadlock; mẫu đơn giản chỉ redirect stdout ngắn.

## 35. CMD `setx` và PowerShell khác nhau khi xử lý quoting/escape

Xem hai cách gán một đường dẫn có khoảng trắng:

CMD:

```bat
set "LESSON_ENV_DEMO=C:\Team Reports"
```

PowerShell:

```powershell
$env:LESSON_ENV_DEMO = 'C:\Team Reports'
```

Trong CMD, `set "..."` là một cú pháp của builtin; trong PowerShell, dấu nháy tạo **chuỗi giá trị**. Khi gọi `setx.exe` từ PowerShell, bạn đang truyền **đối số native executable**, và quy tắc mã hóa đối số có thể khác giữa Windows PowerShell 5.1, PowerShell 7+ và ứng dụng đích.

Vì vậy các câu:

```text
set NAME=value
setx NAME value
$env:NAME = 'value'
[Environment]::SetEnvironmentVariable('NAME','value','User')
```

không thể hoán đổi tùy ý như những cách viết của cùng một ngôn ngữ. Mỗi cách thuộc một parser và một scope khác nhau. Không đưa lệnh dành cho CMD vào script PowerShell mà không xác định rõ executable/cú pháp gọi.

## 36. Tác vụ định kỳ và Windows Service nhận environment từ launcher riêng

Một scheduled task có thể chạy dưới đúng **tài khoản Windows** mà bạn đang dùng, nhưng tiến trình đó được khởi tạo theo task scheduler, có thể với working directory, access token, profile load, quyền và environment khác terminal.

Tương tự, một Windows Service được **Service Control Manager** khởi chạy với tài khoản và cấu hình service cụ thể. Nó không tự tải PowerShell profile của terminal người dùng, cũng không tự đọc lại User/Machine environment sau mỗi lời gọi API của ứng dụng.

Các câu hỏi chẩn đoán quan trọng:

1. Task/service chạy với **account và quyền thực tế** nào?
2. Executable được khai báo bằng **đường dẫn tuyệt đối** hay cần `PATH`?
3. Working directory là gì? Tên tệp tương đối được giải từ đâu?
4. Process được tạo **trước hay sau** khi thay đổi User/Machine?
5. Launcher có áp chính sách environment riêng hoặc cache environment không?
6. Ứng dụng có sửa Process value của chính nó sau khi được tạo không?

Đối với một job cần `APP_MODE=prod`, tốt hơn là **cấu hình trực tiếp job/service** hoặc để ứng dụng đọc file config/secret store rõ ràng, thay vì yêu cầu administrator chạy `setx /M` để sửa biến trên toàn máy.

## 37. CI/CD và công cụ build: mỗi step có thể có process mới

Trong CI, một step có thể thực thi:

```powershell
$env:BUILD_MODE = 'test'
Write-Output "BuildMode: $env:BUILD_MODE"
```

Step khác có thể chạy ở **PowerShell process khác** hoặc máy/container khác. Nó không nhất thiết kế thừa `BUILD_MODE` của step trước.

Không sửa môi trường User/Machine trong runner chỉ để truyền biến giữa hai steps:

- Có thể gây ảnh hưởng đến job khác dùng chung runner.
- Có thể giữ trạng thái cũ sau khi job hoàn tất.
- Không đảm bảo step tiếp theo nhận environment đã sửa.
- Nếu runner dùng container hoặc agent mới, registry User/Machine thay đổi ở máy trước có thể không tồn tại.

Hãy dùng **cơ chế variables/outputs chính thức của CI provider**, hoặc truyền giá trị qua artifact/config có kiểm soát. Nếu tool chỉ chạy một lần, dùng Process environment cho đúng process đang gọi.

## 38. Case study: `setx` báo thành công nhưng `echo` vẫn rỗng

**Tình huống:** một người mở CMD và chạy:

```bat
set "LESSON_ENV_DEMO="
setx LESSON_ENV_DEMO "hello"
echo %LESSON_ENV_DEMO%
```

Lệnh `setx` có thể đã lưu thành công ở User, nhưng `echo` vẫn nhìn thấy **Process scope** đang không có `LESSON_ENV_DEMO`. Vì mở rộng biến rỗng trong CMD, câu lệnh `echo` còn có thể biểu hiện theo quy tắc builtin `echo`, không nhất thiết in ra một dấu rỗng như mong muốn.

**Chẩn đoán đúng:**

```powershell
[Environment]::GetEnvironmentVariable('LESSON_ENV_DEMO', 'User')
[Environment]::GetEnvironmentVariable('LESSON_ENV_DEMO', 'Process')
```

Nếu User là `hello` nhưng Process là `$null`, mọi thứ nhất quán. Để dùng ngay trong CMD hiện tại:

```bat
set "LESSON_ENV_DEMO=hello"
```

Không gọi `setx` lặp lại, không sửa Machine scope chỉ vì Process chưa cập nhật. Với các phiên mới, xác minh parent launcher thay vì mặc định đăng nhập lại luôn là cần thiết.

## 39. Case study: cài CLI rồi sửa User Path nhưng IDE vẫn không tìm thấy lệnh

**Bối cảnh:** một tool được cài vào `C:\Users\Alice\Tools`. Người dùng bổ sung thư mục vào User `Path`, mở tab terminal mới **trong IDE đang mở từ trước**, nhưng lệnh vẫn báo “not recognized”.

Một chuỗi kiểm tra hợp lý:

1. Xác nhận executable thật có tồn tại ở thư mục dự kiến và không phải file giả mạo.
2. Trong terminal IDE, đo **Process Path** thật bằng `$env:Path` hoặc CMD `set Path`, không dựa vào cửa sổ Windows Settings.
3. Đọc riêng User Path bằng API để xác nhận cấu hình đã lưu.
4. Kiểm tra IDE đã khởi chạy **trước** thay đổi hay chưa.
5. Nếu chính sách cho phép, khởi động lại **IDE/launcher**, rồi mở terminal mới để kiểm tra.
6. Với build chạy qua nút Run, xác minh **Run/Debug configuration** có kế thừa đúng process environment không.
7. Nếu executable vẫn không được nhận, kiểm tra shell command resolution và thứ tự `Path`, không tự thêm cùng thư mục nhiều lần.

Tạm thời thử **đường dẫn tuyệt đối**:

```powershell
& 'C:\Users\Alice\Tools\mytool.exe' --version
```

`mytool.exe` và đường dẫn là ví dụ; chỉ chạy executable đã xác minh. Nếu đường dẫn tuyệt đối hoạt động mà tên trần không hoạt động, vấn đề có thể nằm ở **command lookup/Path**, chưa chắc là quyền hoặc cách cài đặt package.

## 40. Case study: CMD và PowerShell hiển thị giá trị khác

Trong CMD A:

```bat
set "LESSON_ENV_DEMO=from-cmd-A"
```

Trong PowerShell B đã mở **độc lập**:

```powershell
$env:LESSON_ENV_DEMO
```

PowerShell B có thể không thấy `from-cmd-A`. CMD A chỉ thay đổi environment process của chính nó; PowerShell B không phải child được tạo sau từ CMD A.

Nhưng nếu CMD A gọi PowerShell con:

```bat
powershell.exe -NoProfile -Command "Write-Output $env:LESSON_ENV_DEMO"
```

**Cảnh báo về ví dụ:** trong CMD, dấu `$` không mở rộng biến theo cú pháp CMD; PowerShell con xử lý `$env:...`. Với Windows PowerShell 5.1 được cài, câu lệnh này thường in `from-cmd-A`. Nếu dùng `pwsh.exe`, hãy xác định executable phiên bản 7+ và cú pháp tương ứng.

Điểm chính: **quan hệ parent → child** quyết định environment được kế thừa. Hai cửa sổ mở độc lập không có nghĩa chúng đồng bộ biến Process.

## 41. Một quy trình an toàn khi sửa User/Machine environment

Với thay đổi **bền vững**, nên thực hiện theo trình tự:

1. **Xác định nhu cầu thật:** biến chỉ cần cho một lần chạy hay cho nhiều process tương lai?
2. **Chọn scope tối thiểu:** Process trước, User khi cần cá nhân, Machine chỉ khi được phép thay đổi cấp máy.
3. **Đọc trạng thái trước thay đổi:** riêng đúng target; lưu bản sao/backup qua cách được tổ chức chấp nhận.
4. **Xác minh tên biến, kiểu dữ liệu và giá trị:** không sửa các biến nhạy cảm/cốt lõi từ đầu vào không tin cậy.
5. **Áp dụng đúng API:** `set` hoặc `$env:` cho Process; `setx`/`System.Environment` có target cho User/Machine.
6. **Kiểm tra mã lỗi của thao tác ghi:** không suy ra thành công chỉ vì command không in cảnh báo.
7. **Đọc lại đúng target đã thay:** xác minh giá trị được lưu.
8. **Kiểm tra một process mới có nguồn khởi chạy xác định:** tránh giả định parent cũ tự nhận cấu hình mới.
9. **Ghi lại cách rollback**: chỉ xóa biến mà mình tạo, không xóa `Path`/`TEMP` của hệ thống.
10. **Giám sát ảnh hưởng:** kiểm tra các tool thật sự cần biến mới, không chỉ kiểm tra nội dung chuỗi.

Một thay đổi cấp Machine có thể ảnh hưởng dịch vụ, đăng nhập mới và ứng dụng của nhiều tài khoản; phải đi qua quy trình quản trị phù hợp. Đối với script dùng trong CI, tránh hành vi “tự cấu hình cả máy” nếu không có yêu cầu rõ ràng.

## 42. Ma trận kiểm thử cho bài học

| Kịch bản | Process hiện tại | User/Machine store | Điều cần chứng minh |
| --- | --- | --- | --- |
| CMD `set "X=one"` | Có `one` | Không bị sửa | Chỉ ảnh hưởng process/child |
| CMD `setlocal` + thay `X` | Biến đổi trong phạm vi | Không bị sửa | `endlocal` khôi phục |
| CMD `setx X two` | Có thể vẫn là giá trị cũ | User có `two` | Không đồng bộ tức thì |
| CMD `setx X two /M` | Có thể vẫn là giá trị cũ | Machine có `two` nếu được phép | Scope Machine và quyền |
| PS `$env:X='three'` | Có `three` | Không bị sửa | PowerShell Env: là Process |
| API đặt `Process` | Có giá trị API vừa đặt | Không bị sửa | Overload hai tham số cũng là Process |
| API đặt `User` | Có thể giữ cũ | User cập nhật | Phân biệt target rõ |
| API xóa `User` | Process chưa chắc thay đổi | User bị xóa | Rollback đúng scope |
| Child của parent cũ | Có thể thấy environment cũ | Không liên quan trực tiếp | Snapshot từ launcher |
| Child được tạo bằng `ProcessStartInfo.Environment` | Nhận giá trị chỉ định riêng | Không bị sửa | Cấu hình per-child |
| Script CI ở step sau | Có thể khác step trước | Không cần sửa bền vững | Cơ chế truyền outputs chính thức |
| User `Path` dài | Có thể khác User store | Có nguy cơ ghi hỏng nếu dùng `setx` sai | Không cắt/trộn nguồn |

**Không thử `/M` hoặc sửa `Path` thật trên máy dùng chung để hoàn thành bài.** Dùng biến thử `LESSON_ENV_DEMO` và tập trung vào thao tác chỉ đọc, Process scope hoặc môi trường cách ly.

## 43. Checklist chẩn đoán khi “đặt biến rồi mà ứng dụng không thấy”

Hãy trả lời lần lượt:

1. Lệnh vừa dùng là `set`, `setx`, `$env:...` hay `System.Environment`? Đã dùng **đúng shell** chưa?
2. Đã đặt vào **Process**, **User** hay **Machine**? Có chỉ định target một cách tường minh?
3. Đang kiểm tra trong **process nào**? Nó có phải chính process đã đặt biến?
4. Parent launcher của process lỗi có chạy **trước khi sửa User/Machine** không?
5. Ứng dụng có tự đổi hoặc xóa biến sau khởi động không?
6. User context có đúng không? Có chạy theo service account, scheduled task hoặc tài khoản khác?
7. Biến có giá trị `0`, `false`, chuỗi rỗng hay chưa tồn tại? Script xử lý các trạng thái đó thế nào?
8. Với `Path`, có đang đọc nhầm **User Path** với **Process Path đã tổng hợp** không?
9. Lệnh cần tìm là executable thật, alias, PowerShell function hay script? `Get-Command`/`where.exe` cho thấy gì?
10. PowerShell có dùng đúng version 5.1 hay 7+ không? Runtime .NET có hỗ trợ overload/property đang gọi không?
11. Lỗi là **không tìm thấy lệnh**, **quyền bị từ chối**, **sai CWD**, hay **mã thoát khác 0**? Có vô tình gộp các loại lỗi?
12. Có nguồn cấu hình nào ghi đè (IDE launch config, activation script, CI variables, service manager) không?
13. Các giá trị nhạy cảm đã được che khi thu log và chẩn đoán chưa?

Khi cần so sánh, dùng **một tên biến thử đã biết, không chứa bí mật**, đọc Process/User/Machine riêng và ghi rõ bối cảnh. Tránh gửi toàn bộ `set`, `env:` hoặc registry dump lên hệ thống công khai.

## 44. Bài tập thực hành

**Bài 1 — Process và User khác nhau.** Giải thích vì sao `set "LESSON_ENV_DEMO=alpha"` trong CMD có thể hoạt động ngay nhưng biến mất ở cửa sổ mới. Lệnh đó đã sửa registry chưa?

**Bài 2 — Cú pháp `set`.** Trong CMD thử `set "LESSON_ENV_DEMO=hello world"` rồi `set LESSON_ENV_DEMO`. Sau đó xóa bằng `set "LESSON_ENV_DEMO="`. Vì sao nên đặt dấu nháy bao toàn bộ `NAME=value`?

**Bài 3 — Kế thừa giữa parent và child.** Đặt một biến trong CMD cha rồi chạy tệp `child-check.cmd` để in biến đó. Sửa biến trong child, đóng child rồi đọc lại ở cha. Điều gì đã xảy ra?

**Bài 4 — `setlocal`/`endlocal`.** Viết batch đặt `LESSON_ENV_DEMO=outer`, đổi thành `inner` trong `setlocal` rồi dùng `endlocal` để khôi phục. Đảm bảo không thay đổi User/Machine environment.

**Bài 5 — Parse theo khối.** Vì sao `echo %LESSON_ENV_DEMO%` trong khối `(...)` có thể in giá trị trước khi `set` bên trong chạy? So sánh với `!LESSON_ENV_DEMO!` dưới `EnableDelayedExpansion`.

**Bài 6 — Dấu `!` trong dữ liệu.** Tại sao delayed expansion có thể làm thay đổi cách xử lý một chuỗi chứa dấu `!`? Thiết kế trường hợp thử nghiệm chỉ với dữ liệu giả và nêu lúc nào nên tắt tính năng này.

**Bài 7 — `set /p`.** Viết một câu hỏi dòng đơn giản, sau đó phân tích hành vi khi stdin được nối vào file hoặc pipe. Vì sao không thể dùng câu hỏi ấy làm cơ chế phê duyệt an toàn trong CI?

**Bài 8 — `setx`.** Trên môi trường Windows thử nghiệm do bạn quản lý, mô tả kết quả dự kiến của `setx LESSON_ENV_DEMO "persisted"` so với `echo %LESSON_ENV_DEMO%` ngay trong CMD cũ. Không cần thực thi lệnh ghi nếu không được phép sửa User environment.

**Bài 9 — User và Machine.** Lựa chọn `setx NAME value` và `setx NAME value /M` khác nhau ở phạm vi nào? Vì sao tác vụ `/M` thường cần quyền quản trị?

**Bài 10 — Xác minh trạng thái lưu.** Viết biểu thức PowerShell dùng `GetEnvironmentVariable('LESSON_ENV_DEMO','User')` để đọc cấu hình User, rồi so sánh với `GetEnvironmentVariable(...,'Process')`.

**Bài 11 — API mặc định.** Trong .NET, `SetEnvironmentVariable('LESSON_ENV_DEMO','x')` đặt scope nào? Muốn ghi User thì cần thay đổi gì?

**Bài 12 — Xóa đúng target.** Phân biệt `set "LESSON_ENV_DEMO="` trong CMD với `[Environment]::SetEnvironmentVariable('LESSON_ENV_DEMO',$null,'User')`. Vì sao không nên dùng thao tác User để xóa một biến hệ thống thật?

**Bài 13 — PowerShell Env:.** Đặt `$env:LESSON_ENV_DEMO = 'temporary'` rồi dùng `Get-Item Env:LESSON_ENV_DEMO` và `GetEnvironmentVariable(...,'Process')` để xác minh cùng phạm vi.

**Bài 14 — Alias `set`.** Chạy `Get-Alias set` trong PowerShell và giải thích vì sao `set LESSON_ENV_DEMO 'value'` không tương đương với lệnh CMD `set "LESSON_ENV_DEMO=value"`.

**Bài 15 — Chuỗi rỗng.** Thử nghiệm có kiểm soát trên Windows PowerShell 5.1 và PowerShell 7.5 (nếu có) để quan sát cách gán `''` cho environment. Nếu kết quả khác nhau, đề xuất hợp đồng cấu hình độc lập phiên bản.

**Bài 16 — Chữ hoa/chữ thường.** Giải thích cách lookup `Path` và `PATH` trên Windows so với Unix. Khi viết ứng dụng đa nền tảng, có nên tạo hai khóa khác nhau chỉ bởi hoa/thường?

**Bài 17 — Cạm bẫy `setx PATH`.** Nêu ít nhất bốn rủi ro của câu lệnh `setx PATH "%PATH%;C:\Tools"`. Vì sao `%PATH%` không phải nguồn phù hợp để ghi nguyên vào User Path?

**Bài 18 — Mô phỏng User Path.** Dùng đoạn PowerShell mục 29 với `$candidate` là một thư mục giả định. Kiểm tra mục đã tồn tại chưa nhưng **không bỏ comment lệnh ghi registry**.

**Bài 19 — Path hiệu lực.** Dùng API để so sánh User Path, Machine Path và Process Path trên máy thử nghiệm. Vì sao không thể tự giả định Process Path đúng bằng một phép nối chuỗi cố định?

**Bài 20 — Parent IDE cũ.** Người dùng đã thêm User Path nhưng terminal mới trong IDE vẫn thấy giá trị cũ. Đề xuất một chuỗi chẩn đoán không cần sửa lại registry.

**Bài 21 — User khác.** Một scheduled task chạy dưới service account. Vì sao User environment của tài khoản cá nhân chưa chắc được task đó nhìn thấy?

**Bài 22 — ProcessStartInfo.** Mô tả cách dùng `ProcessStartInfo.Environment` để đưa một biến chỉ vào **child**. Nó có sửa PowerShell cha, User/Machine store hay không?

**Bài 23 — Phiên bản .NET.** Đối chiếu `ProcessStartInfo.Environment` và `EnvironmentVariables` giữa các runtime .NET phù hợp. Vì sao cần kiểm tra nền tảng thực tế của Windows PowerShell 5.1 và PowerShell 7+?

**Bài 24 — CI/CD.** Một step PowerShell đặt `$env:BUILD_MODE = 'test'`, step sau không thấy. Hãy giải thích process isolation và đề xuất cơ chế output/variable chính thức của CI runner thay vì `setx /M`.

**Bài 25 — Bảo mật.** Liệt kê những con đường biến environment có thể bị lộ: log `set`, command-line arguments, process dump, child inheritance và persisted registry. Đề xuất cách phân phối token an toàn hơn.

**Bài 26 — Case study tổng hợp.** Thiết kế quy trình cấu hình một công cụ cho ba trường hợp: chạy thử tạm ở CMD, cấu hình User dùng nhiều phiên, và chạy job trong CI. Với mỗi trường hợp, chọn `set`, `setx`, `System.Environment` hoặc API tạo process phù hợp; nêu lý do và phạm vi tác động.

**Bài 27 — Rollback.** Với biến thử `LESSON_ENV_DEMO` do bạn tạo trong một phiên Windows cách ly, lập kế hoạch lưu giá trị ban đầu của từng scope, đặt giá trị thử, đọc lại, sau đó khôi phục/xóa **đúng scope**. Không xóa `Path` hay bất kỳ biến production.

**Bài 28 — Phân tích lỗi.** Một script CMD gọi `setx LESSON_ENV_DEMO value` và ngay sau đó chạy executable yêu cầu biến ấy, nhưng executable thấy giá trị cũ. Viết hai cách sửa: truyền Process value trong CMD hoặc cấu hình environment riêng khi khởi chạy child.

**Bài 29 — Mã thoát và xác thực.** Viết một script báo lỗi khi User store không có biến bắt buộc, nhưng không in giá trị thật ra log. Phân biệt trường hợp đọc target thất bại với trường hợp biến chưa đặt.

**Bài 30 — So sánh ba nguồn.** Tạo một bảng ba cột Process/User/Machine, chọn một biến **không nhạy cảm**, đọc từng target và giải thích kết quả kể cả khi cả ba đều rỗng hoặc không có giá trị. Nêu lý do không được suy diễn trạng thái các process khác chỉ từ bảng đó.

## 45. Ghi nhớ

- **`set` là builtin của CMD:** thay đổi biến trong **process hiện tại** và có thể ảnh hưởng các process con được tạo sau; không lưu User/Machine.
- **`setlocal`/`endlocal` cô lập thay đổi của batch**, còn `%NAME%` và delayed expansion `!NAME!` có thời điểm mở rộng khác nhau.
- **`setx` lưu cấu hình User/Machine cho tương lai**; mặc định là User, `/M` là Machine; nó **không cập nhật CMD/PowerShell đang mở**.
- **`setx PATH "%PATH%;..."` là mẫu nguy hiểm** vì có thể ghi nhầm giá trị đã tổng hợp, mất tham chiếu biến, lặp mục hoặc cắt cụt dữ liệu.
- **`System.Environment.GetEnvironmentVariable` đọc đúng target**; `SetEnvironmentVariable` hai tham số là Process, còn ba tham số với target `User`/`Machine` có tác động bền vững trên Windows.
- **Ghi User/Machine không sửa trực tiếp mọi Process environment**. Phải xét launcher, thời điểm khởi động và nguồn biến được kế thừa.
- **`$env:NAME` của PowerShell là Process environment**, khác biến PowerShell `$NAME`; `set` trong PowerShell thường là alias `Set-Variable`, không phải lệnh CMD.
- **Không giả định empty và unset được xử lý giống nhau** trên mọi phiên bản PowerShell; xác thực kiểu/trạng thái theo hợp đồng.
- **`Path` cần được quản lý theo đúng phạm vi User/Machine/Process**. Đừng ghi lại Process Path hiệu lực vào User/Machine mà không kiểm tra nguồn và bảo toàn giá trị.
- **Ưu tiên Process hoặc per-child environment cho một lần chạy**; dùng User cho cấu hình cá nhân bền vững, Machine khi có yêu cầu quản trị rõ.
- **Không coi environment variables là kho bí mật**. Không dump toàn bộ môi trường ra log, không truyền secrets qua `setx` nếu có secret manager an toàn hơn.
- **Chẩn đoán trong chính tiến trình gặp lỗi:** xem shell, scope, parent launcher, `PATH`, CWD, quyền và mã thoát trước khi sửa registry.

Hiểu đúng **vai trò của `set`, `setx` và API `System.Environment`** giúp bạn kiểm soát phạm vi tác động của cấu hình Windows, giải thích vì sao cùng tài khoản nhưng hai cửa sổ nhận biến khác nhau và thiết kế script CMD–PowerShell dễ tái hiện, không làm hỏng `PATH` hoặc môi trường lâu dài của người dùng.
