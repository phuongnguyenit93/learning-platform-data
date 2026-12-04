# Khối môi trường và cách tiến trình con nhận cấu hình

## 1. Vấn đề thực tế: vì sao đổi biến môi trường nhưng chương trình mới vẫn đọc giá trị cũ?

Giả sử bạn đang dùng Command Prompt (CMD) trên Windows:

```bat
set "LESSON_MODE=development"
cmd /d /c "set LESSON_MODE"
```

Trong ví dụ, CMD mới thường in `LESSON_MODE=development`, mặc dù bạn chưa hề ghi giá trị này vào Registry. Nhưng nếu đóng CMD hiện tại rồi mở cửa sổ khác, biến có thể không còn. Ngược lại, việc thay một biến ở cấu hình **User** hoặc **Machine** của Windows cũng **không bắt buộc** cửa sổ CMD/PowerShell đã mở nhận giá trị mới.

Điểm mấu chốt là: **mỗi tiến trình có một khối môi trường (environment block) của riêng nó**. Khi một tiến trình tạo tiến trình con, Windows thông thường cung cấp cho con **một bản chụp cấu hình môi trường tại lúc khởi chạy** — không phải một vùng bộ nhớ chia sẻ tự đồng bộ với cha, cũng không phải một lượt đọc Registry mới mỗi khi chương trình truy cập biến.

Bài thuộc chương **Môi trường Windows** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Chủ đề kết nối shell, quoting, đường dẫn, biến môi trường, PATH, pipeline, mã thoát và tự động hóa; trọng tâm là **cách tiến trình Windows thực sự nhận cấu hình** và cách kiểm soát quá trình truyền cấu hình giữa CMD, PowerShell và chương trình con.

**Mục tiêu học tập:**

1. Định nghĩa được **environment block** và phân biệt môi trường tiến trình với cấu hình User/Machine lưu bền vững.
2. Giải thích cơ chế `CreateProcess` với khối môi trường kế thừa hoặc một khối được cung cấp riêng.
3. Chứng minh rằng thay đổi biến của **cha**, **con**, **anh em** và **shell mới** không tự đồng bộ hai chiều.
4. Dùng đúng `set`, `setlocal`, `endlocal`, `setx`, `$env:` và các API .NET phù hợp.
5. Kiểm soát PATH, giải quyết khác biệt phiên bản PowerShell và tình huống shell gọi từ Explorer, Windows Terminal, task scheduler hoặc service.
6. Thử nghiệm và kiểm chứng phạm vi của biến mà không vô ý sửa cấu hình hệ thống hoặc làm lộ secret.

## 2. Mô hình cơ bản: tiến trình sở hữu khối môi trường

Trên Windows, environment của một tiến trình thường được truy cập dưới dạng **các cặp tên–giá trị**, chẳng hạn `USERNAME`, `TEMP`, `PATH`, `COMSPEC` và các biến do ứng dụng tự định nghĩa.

```text
LESSON_MODE=development
LESSON_REGION=ap-southeast
TEMP=C:\Users\Example\AppData\Local\Temp
COMSPEC=C:\Windows\System32\cmd.exe
PATH=C:\Windows\System32;C:\Windows;...
```

Các giá trị trên chỉ để minh họa; **không giả định** mọi máy Windows có cùng thư mục, user, PATH hoặc shell. Một biến có thể vắng, rỗng hoặc được chương trình tạo riêng; tên biến có thể xuất hiện với cách viết hoa/thường khác nhau.

Khối môi trường là một phần **trạng thái của tiến trình**. Chương trình có thể đọc hoặc cập nhật bản môi trường của mình thông qua API/Runtime, trong khi Windows vẫn quản lý các thông tin hệ thống khác như command line, current directory, token/quyền và handles — chúng không phải cùng một thứ.

```mermaid
flowchart TD
    C["Cấu hình User/Machine<br/>được lưu trong Registry"] -->|"Tổng hợp lúc tạo môi trường đăng nhập hoặc bởi chương trình"| L["Launcher: Explorer / CMD / PowerShell / service"]
    L -->|"CreateProcess: copy môi trường hoặc block riêng"| P["Child A<br/>Environment A"]
    L -->|"CreateProcess: copy môi trường hoặc block riêng"| Q["Child B<br/>Environment B"]
    P -->|"Thay đổi chỉ trong Child A"| P
    Q -->|"Không tự nhận thay đổi của A"| Q
    L -->|"Thay đổi sau khi A và B đã chạy"| L
```

Đọc sơ đồ theo **thời điểm**: launcher nhận một môi trường ban đầu theo cách nó được khởi tạo; khi launcher tạo child, các biến được truyền cho child theo lựa chọn tại lúc tạo; chỉnh sửa về sau ở launcher hoặc child **không làm môi trường tiến trình còn lại đổi theo**.

### 2.1. Environment khác command-line arguments, working directory và stdin

| Kênh cấu hình | Ví dụ | Đặc tính |
|---|---|---|
| Environment | `LESSON_MODE=development` | Tên–giá trị theo tiến trình, thường truyền cho child |
| Tham số CLI | `tool.exe --mode development` | Cấu hình theo từng lời gọi, parser của chương trình quyết định |
| Current directory | `C:\Work\Project` | Thư mục làm việc của tiến trình, ảnh hưởng đường dẫn tương đối |
| stdin | Dữ liệu từ pipe hoặc tệp | Luồng dữ liệu, không phải biến môi trường |
| Registry / file cấu hình | User PATH, `config.json` | Nguồn lưu bền vững, chỉ được chương trình đọc theo thời điểm/chính sách |
| Credentials/token | Access token của tiến trình | Cơ chế nhận dạng và quyền của OS, không phải environment string |

Windows có thể kế thừa **nhiều thuộc tính** khi tạo tiến trình, nhưng chúng là các cơ chế khác nhau. Chuyển biến `PATH` không làm current directory thay đổi; chuyển stdout vào tệp không làm biến `TEMP` thay đổi; có quyền Administrator cũng không đồng nghĩa PATH của tiến trình được cập nhật từ Registry.

## 3. Environment block ở mức Win32

API Windows biểu diễn khối môi trường Unicode của tiến trình bằng dãy chuỗi dạng `name=value`, mỗi chuỗi kết thúc bằng ký tự NUL, và **cuối toàn khối có thêm ký tự NUL**:

```text
LESSON_MODE=development\0
LESSON_REGION=ap-southeast\0
TEMP=C:\Example\Temp\0
\0
```

`\0` trong sơ đồ biểu thị **ký tự NUL**, không phải hai ký tự gạch chéo ngược và số không trong bộ nhớ. Khi truy cập qua Win32 Unicode API, các chuỗi dùng ký tự rộng UTF-16; một chương trình thường không cần tự phân tích khối thô, mà dùng API để đọc tên–giá trị.

Các điều cần biết:

- Tên biến môi trường Win32 **thông thường không phân biệt chữ hoa/thường**, vì vậy `Path`, `PATH` và `path` thường tham chiếu cùng một biến trong các API Windows. Đừng dựa vào việc tạo hai biến chỉ khác case để lưu dữ liệu khác nhau.
- Phần **giá trị** có thể chứa dấu `=`; khi phân tích dòng văn bản dạng `name=value`, ranh giới là dấu phân cách thích hợp chứ không phải tách ở mọi dấu bằng.
- Khối thô của Windows có thể chứa các mục đặc biệt bắt đầu bằng `=` như `=C:=C:\SomeDir`, gắn với xử lý thư mục hiện hành theo ổ đĩa truyền thống của CMD. **Không** coi chúng là biến cấu hình ứng dụng thông thường hay tự sửa/loại bỏ nếu không hiểu ảnh hưởng.
- Dấu chấm phẩy `;` là ký tự phân cách **của PATH** trên Windows trong nhiều trường hợp, **không phải** dấu tách giữa các cặp biến trong khối môi trường.
- Trong khối Unicode chuẩn, các mục phải được định dạng đúng và có kết thúc khối hợp lệ; khi tự tạo khối cho `CreateProcessW`, phải tuân theo quy định thứ tự/encoding của API. Không tùy tiện ghép các chuỗi byte theo cách của POSIX `environ`.

### 3.1. API và cách truy cập thông thường

| API/khái niệm | Mục đích |
|---|---|
| `GetEnvironmentVariableW` | Đọc một biến môi trường từ tiến trình hiện tại |
| `SetEnvironmentVariableW` | Tạo/sửa/xóa biến trong **tiến trình hiện tại** |
| `GetEnvironmentStringsW` | Lấy bản sao khối chuỗi môi trường hiện tại |
| `FreeEnvironmentStringsW` | Giải phóng vùng kết quả do API cấp phát |
| `CreateProcessW` | Tạo tiến trình mới; có tham số môi trường của con |
| `CreateEnvironmentBlock` (Userenv) | Tạo environment block cho ngữ cảnh user/token phù hợp |

Một chương trình .NET hoặc PowerShell thường sử dụng API cấp cao thay vì tự gọi Win32 P/Invoke. Tuy nhiên, khi chẩn đoán sự cố “biến không sang tiến trình con”, cần nắm được **nơi cấu hình được lấy và sao chép**.

### 3.2. Lỗi khi tự tạo khối môi trường

Khi dùng API native với một block riêng, lỗi có thể đến từ cú pháp tên/giá trị không hợp lệ, terminator thiếu, thiếu biến hệ thống cần thiết, encoding không đúng, hoặc không đặt flag Unicode phù hợp. `CREATE_UNICODE_ENVIRONMENT` được sử dụng khi truyền environment block Unicode cho `CreateProcess` theo hợp đồng API.

Trên Windows, việc thiếu một số biến như `SystemRoot` hoặc sửa PATH sai có thể khiến child không tìm thấy executable/DLL hay hoạt động khác kỳ vọng. Vì vậy, **nên bắt đầu từ một bản sao môi trường hiện tại**, rồi chỉnh **chỉ những khóa cần thiết** cho child, thay vì tự dựng khối chỉ có một biến mới.

## 4. Cơ chế `CreateProcess`: kế thừa hoặc truyền block riêng

Khi gọi `CreateProcessW`, tham số `lpEnvironment` xác định môi trường ban đầu của child:

1. **`lpEnvironment = NULL`:** child nhận một bản môi trường dựa trên môi trường của tiến trình gọi lúc tạo child (hành vi kế thừa thông thường).
2. **`lpEnvironment` trỏ một block hợp lệ:** caller cung cấp môi trường riêng cho child; block này có thể chứa bản sao môi trường cha kèm sửa đổi hoặc một tập biến được xây dựng có chủ ý.

```mermaid
flowchart TD
    A["Parent process<br/>MODE=dev, REGION=vn"] --> B{"CreateProcessW<br/>lpEnvironment?"}
    B -->|"NULL: inherit"| C["Child 1<br/>MODE=dev, REGION=vn"]
    B -->|"Explicit block"| D["Child 2<br/>MODE=prod, REGION=sg"]
    A -->|"Sau đó MODE=test"| A
    C -->|"Vẫn MODE=dev"| C
    D -->|"Vẫn MODE=prod"| D
```

Về mặt tư duy, cả hai nhánh đều mang nghĩa **child có môi trường riêng lúc bắt đầu**. Đó không phải shared map được Windows liên tục đồng bộ khi parent sửa một biến.

### 4.1. Ai là “cha” cung cấp môi trường?

Trong thao tác thông thường, **tiến trình thực hiện việc khởi chạy** là nơi quyết định environment block. Nó có thể là CMD, PowerShell, Explorer, Windows Terminal, một IDE, Task Scheduler, service manager hoặc ứng dụng khác. Không phải lúc nào tiến trình mà bạn nhìn thấy trên cửa sổ cũng là nguồn môi trường cuối cùng.

Với các API chạy dưới user khác, launcher có thể tạo một block cho user/token đích qua Userenv thay vì lấy nguyên môi trường của chính nó. Vì vậy câu “mọi child luôn nhận toàn bộ biến của process cha” cần hiểu có điều kiện: **đó là hành vi mặc định thông dụng khi không có block riêng**, không phải điều kiện bất biến của mọi cơ chế khởi chạy.

### 4.2. Thứ tự thời gian và bản chụp

```text
T0: Parent MODE=A
T1: Parent tạo Child #1 -> Child #1 MODE=A
T2: Parent đổi MODE=B
T3: Parent tạo Child #2 -> Child #2 MODE=B
T4: Child #1 đổi MODE=C -> chỉ Child #1 nhận C
T5: Parent và Child #2 không tự nhận C
```

Chính vì thế cùng một lệnh chạy ở **hai cửa sổ PowerShell khác nhau** có thể thấy hai giá trị PATH hoặc một biến ứng dụng khác nhau, dù cả hai đang dùng chung một tài khoản Windows và cùng thời điểm.

## 5. Thay đổi trong parent, child và sibling không tự lan truyền

Giả sử một tiến trình tên Parent tạo hai child, A và B:

| Hành động | Parent | Child A | Child B |
|---|---|---|---|
| Parent đặt `MODE=dev` **trước** khi khởi chạy hai child theo chế độ kế thừa | dev | dev lúc tạo | dev lúc tạo |
| Parent đổi `MODE=prod` **sau** khi A và B chạy | prod | Vẫn dev | Vẫn dev |
| A đổi `MODE=test` | Vẫn prod | test | Vẫn dev |
| B tạo grandchild C bằng môi trường kế thừa | Vẫn prod | test | B chuyển dev cho C |

Điều này tương tự ý tưởng của môi trường POSIX: một process con được tạo với tập cấu hình ban đầu. Khác biệt là **các shell có cú pháp khác nhau**, còn Windows có Registry User/Machine và các API tạo process đặc thù.

### 5.1. Child không thể “export ngược” biến vào shell cha

Một chương trình con có thể in kết quả trên stdout, ghi tệp, gửi IPC hoặc trả exit code để **cha chủ động cập nhật** cấu hình. Nhưng nếu child đơn thuần gọi API thay biến môi trường, môi trường của shell cha không tự đổi.

Nếu một công cụ hướng dẫn chạy `mytool.exe activate` rồi hứa thay PATH của CMD cha **mà không dùng thêm cơ chế hợp tác**, đó là một dấu hiệu cần xem lại thiết kế. Công cụ thường phải cung cấp **script được shell cha chạy trong cùng process**, hoặc in các câu lệnh để shell cha chủ động thực thi khi người dùng tin cậy nguồn.

Không sử dụng `eval` hoặc thực thi chuỗi câu lệnh in ra từ chương trình **không tin cậy**, vì đó là nguy cơ command injection.

## 6. Ba phạm vi hay gặp: Process, User và Machine

Windows cho phép lưu một phần cấu hình môi trường **bền vững** ở các vị trí gắn với tài khoản người dùng hoặc toàn hệ thống. Nhưng biến **thực sự mà một chương trình đang đọc** thường là biến trong **môi trường riêng của process đó**.

| Phạm vi | Nơi tồn tại | Tác động trực tiếp |
|---|---|---|
| **Process** | Khối môi trường hiện tại trong tiến trình | Tiến trình đang chạy và những child được tạo về sau nếu kế thừa |
| **User** | Cấu hình môi trường của user (thường Registry dưới `HKCU\Environment`) | Nguồn để xây dựng môi trường của **những tiến trình được tạo theo cơ chế phù hợp về sau** |
| **Machine** | Cấu hình môi trường máy (thường `HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Environment`) | Nguồn cho môi trường cấp hệ thống và phiên đăng nhập/process mới theo cơ chế của Windows |

Một process không liên tục đọc hai khóa Registry ở mỗi lần tra biến. Khi phiên đăng nhập và launcher được tạo, Windows hoặc thành phần tạo môi trường có thể kết hợp User/Machine với những giá trị động và kế thừa khác; việc kết hợp không đơn giản là “luôn luôn User ghi đè Machine” đối với mọi biến. Đặc biệt, cấu hình `Path` có quy tắc ghép giá trị ở một số giai đoạn hình thành môi trường.

### 6.1. “Persistent” không đồng nghĩa “live”

Khi bạn chỉnh User PATH trong GUI **Environment Variables**:

1. Giá trị lưu bền vững có thể được cập nhật.
2. Windows có thể gửi thông điệp `WM_SETTINGCHANGE` với `lParam` mang chuỗi `Environment` để báo cấu hình môi trường đã đổi.
3. Một số chương trình có cửa sổ (ví dụ launcher nhận/thực hiện cập nhật) có thể tự tạo lại môi trường của chính chúng hoặc dùng cấu hình mới khi tạo process.
4. **Những cửa sổ CMD, PowerShell, IDE, service đã chạy không bắt buộc thay environment block hiện tại** chỉ vì nhận thông báo hoặc Registry đã đổi.

Vì vậy, sau khi cập nhật User/Machine PATH, cách khắc phục thực tế thường là **khởi động lại đúng ứng dụng đóng vai trò launcher**, hoặc đăng nhập lại nếu cần. Mở một tab mới **bên trong một Windows Terminal/IDE vẫn chạy từ trước** có thể tiếp tục dùng môi trường cũ tùy cách ứng dụng tạo shell.

### 6.2. Environment của tài khoản khác

Một service chạy bằng LocalSystem, NetworkService hoặc tài khoản dịch vụ không dùng nhất thiết cùng User variables với tài khoản đang mở desktop. Tương tự, Task Scheduler có thể chạy dưới token, session và cơ chế tạo environment khác.

Đừng dùng **giá trị PATH của phiên PowerShell cá nhân** làm bằng chứng rằng service cũng có PATH đó. Cần kiểm tra **môi trường thực tế bên trong tiến trình được chạy theo đúng identity và launcher**.

### 6.3. Cẩn thận khi kiểm tra Registry trực tiếp

Đọc giá trị dưới `HKCU\Environment` hoặc cấu hình GUI cho biết **nguồn lưu bền vững**, không chứng minh runtime environment của một process đang chạy có giá trị ấy.

Chỉnh trực tiếp Registry hoặc cấu hình Machine có thể yêu cầu quyền Administrator, ảnh hưởng chương trình khác, và cần thông báo/cơ chế đăng nhập lại. Các bài thực hành của bài này **chỉ thay environment của process hiện tại hoặc tạo process con demo**, không chỉnh Registry User/Machine.

## 7. CMD: `set` thay môi trường của chính `cmd.exe`

Trong Command Prompt:

```bat
set "LESSON_STAGE=parent"
set LESSON_STAGE
```

Lệnh `set "NAME=value"` đặt biến trong **process CMD hiện tại**. Dạng có dấu nháy bao quanh toàn phép gán giúp không vô tình thêm dấu cách cuối vào giá trị; chính hai dấu nháy không trở thành nội dung biến. Lệnh `set LESSON_STAGE` sẽ liệt kê các biến có tên bắt đầu bằng tiền tố `LESSON_STAGE`; bài thử dùng một tên ít có khả năng trùng để kết quả dễ hiểu.

### 7.1. Child kế thừa giá trị của CMD cha

Trong cửa sổ CMD dành cho thử nghiệm:

```bat
set "LESSON_STAGE=from-parent"
cmd /d /c "set LESSON_STAGE"
```

`cmd /c` tạo CMD con thực thi lệnh rồi thoát. Tùy chọn `/d` tắt AutoRun của CMD để giảm tác động bất ngờ từ cấu hình AutoRun. CMD con thông thường kế thừa `LESSON_STAGE=from-parent` từ CMD đang gọi.

Không cần dùng `setx` để truyền một biến **chỉ cho phiên hiện tại và child của phiên đó**.

### 7.2. Child đổi biến không ảnh hưởng cha

```bat
set "LESSON_STAGE=parent"
cmd /d /c "set LESSON_STAGE=child & set LESSON_STAGE"
set LESSON_STAGE
```

Kết quả điển hình:

```text
LESSON_STAGE=child
LESSON_STAGE=parent
```

Lệnh `set` ở CMD con chỉ đổi **bản môi trường của con**. Sau khi CMD con kết thúc, CMD cha vẫn có `LESSON_STAGE=parent`. Một child của CMD cha được tạo **sau đó** sẽ nhận `parent` (nếu không có override).

**Lưu ý về dấu `&`:** trong CMD, nó nối **hai lệnh tuần tự**. Trên POSIX sh, `&` lại dùng để chạy danh sách bất đồng bộ; trong PowerShell, `&` có những vai trò khác. Không sao chép ý nghĩa dấu này giữa shell.

### 7.3. Xóa một biến trong môi trường CMD hiện tại

```bat
set "LESSON_STAGE="
```

Dạng này thường **xóa biến** khỏi môi trường CMD hiện tại, thay vì tạo biến với một chuỗi rỗng phân biệt được như trên một số runtime khác. Muốn bảo toàn trạng thái ban đầu, nên sử dụng `setlocal` trong batch thử nghiệm thay vì xóa ngẫu nhiên một biến có thật của người dùng.

## 8. CMD `setlocal` / `endlocal`: phạm vi tạm trong cùng process

Trong batch, `setlocal` tạo vùng trạng thái cục bộ cho một phần cấu hình CMD, trong đó có environment variables. `endlocal` khôi phục trạng thái trước vùng đó.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "LESSON_STAGE=inside-batch"
echo Inside: %LESSON_STAGE%
cmd /d /c "set LESSON_STAGE"

endlocal
rem Khong gia dinh bien LESSON_STAGE co gia tri gi o caller.
```

Tại `cmd /d /c`, child nhận `inside-batch`. Khi `endlocal` được thực thi, CMD khôi phục môi trường tại thời điểm trước `setlocal` trong **cùng phiên CMD**, không sửa các child đã khởi chạy trong thời gian đó.

### 8.1. Phạm vi batch khác phạm vi process

**Đừng nhầm:** `setlocal` không phải API kernel tạo một process mới. Nó là cơ chế scope của CMD trong **process đang chạy batch**. Khi batch đổi biến rồi gọi `tool.exe`, tool được tạo thành child và nhận môi trường hiện tại của CMD tại thời điểm khởi chạy.

Hậu quả:

```text
CMD đang chạy batch:
  setlocal
  set MODE=A
  chạy child -> child nhận MODE=A
  endlocal -> CMD khôi phục MODE cũ

Child đã được tạo vẫn giữ snapshot MODE=A.
```

Không trông đợi `endlocal` “thu hồi” các biến của chương trình con **đã chạy**.

### 8.2. Cấp một biến riêng cho đúng một chương trình

Nếu muốn không thay môi trường của cửa sổ CMD đang dùng lâu dài, có thể tạo CMD con và đặt biến **bên trong con trước khi gọi lệnh đích**:

```bat
cmd /d /c "set LESSON_STAGE=only-child & set LESSON_STAGE"
```

Đây là cách demo nhỏ. Với giá trị do user nhập, **không ghép chuỗi lệnh vào `cmd /c` mà không escape/validate**: dấu `&`, `|`, `^`, dấu nháy, `%` và `!` có ý nghĩa với parser CMD, dễ tạo command injection.

Với ứng dụng production hoặc giá trị không tin cậy, dùng API khởi chạy có **environment dictionary** thay vì tạo chuỗi command shell.

## 9. CMD `setx`: ghi cấu hình tương lai, không sửa process hiện tại

Tiện ích Windows `setx` thường được dùng để **lưu biến môi trường bền vững** ở phạm vi User (hoặc Machine với option/quyền thích hợp).

```bat
rem CHI MINH HOA. LENH NAY GHI CAU HINH USER VA KHONG CAN CHAY TRONG BAI THU.
rem setx LESSON_STAGE production
```

Nếu chạy `setx LESSON_STAGE production`, giá trị User được ghi cho các lần tạo môi trường mới phù hợp, nhưng **không tự cập nhật `LESSON_STAGE` trong CMD đã thực hiện lệnh**. Tương tự, CMD/PowerShell đang chạy khác không tự đổi biến chỉ vì `setx` hoàn tất.

**Đừng dùng `setx` để thử “truyền biến cho con trong vài giây”**. Thao tác này có thể làm môi trường về sau khác môi trường hiện tại và gây khó chẩn đoán, đặc biệt với `PATH`.

### 9.1. Rủi ro khi lưu PATH bằng `setx`

Một cách làm dễ nguy hiểm là đọc PATH hiện tại (đã gồm nhiều thành phần) rồi dùng `setx PATH ...` để ghi lại toàn bộ. Hậu quả có thể là ghi đè cấu hình PATH User, tạo bản sao thành phần Machine ở User, làm mất khả năng mở rộng biến, gặp giới hạn độ dài ở tiện ích/phiên bản, hoặc tạo các mục trùng lặp.

**Không chạy các lệnh kiểu `setx PATH "%PATH%;C:\SomeTool"` để thực hành** trên máy làm việc thật. Nếu cần cấu hình PATH bền vững, dùng giao diện quản lý môi trường hoặc công cụ triển khai được kiểm soát, kiểm tra bản sao cấu hình trước và xác nhận ảnh hưởng tới các process được tạo mới.

### 9.2. Bảng quyết định nhanh trên CMD

| Nhu cầu | Cách phù hợp |
|---|---|
| Chỉ đổi biến cho CMD đang dùng | `set "KEY=value"` |
| Chỉ dùng biến tạm bên trong batch | `setlocal` + `set` + `endlocal` |
| Child mới cần biến từ CMD | Đặt biến trong CMD **trước khi khởi chạy child** |
| Child cần biến riêng, không ảnh hưởng parent | Tạo child với environment riêng/API phù hợp |
| Muốn lưu giá trị cho phiên tương lai | Quản lý User/Machine variables bằng cách được kiểm soát; `setx` có tác dụng bền vững |
| Muốn thay biến của child đang chạy | Không có cách đồng bộ tự động; cần IPC/API của chính ứng dụng |

## 10. Phép mở rộng biến CMD không giống việc lấy environment ở runtime

Trong CMD, `%NAME%` là **cú pháp mở rộng biến của shell**, thường xảy ra trong giai đoạn CMD phân tích một dòng hoặc **một khối lệnh trong dấu ngoặc**. Nó không có nghĩa chương trình con sẽ đọc trực tiếp environment của cha vào đúng lúc xử lý giá trị.

### 10.1. Bẫy mở rộng sớm trong khối ngoặc

```bat
@echo off
setlocal DisableDelayedExpansion
set "LESSON_COUNTER=before"

(
    set "LESSON_COUNTER=after"
    echo Expanded in parenthesized block: %LESSON_COUNTER%
)

echo After block: %LESSON_COUNTER%
endlocal
```

CMD thường phân tích **toàn bộ khối trong ngoặc** trước khi chạy từng lệnh. Vì vậy dòng echo **bên trong khối** có thể vẫn in `before`, dù biến đã được `set` thành `after` ở lệnh trước trong chính khối. Sau khối, nó in `after`.

**Đây là vấn đề thời điểm expansion của CMD**, không phải Windows từ chối cập nhật environment của process. Một chương trình con được tạo sau lệnh `set` có thể nhận giá trị mới, dù cú pháp `%NAME%` trong khối CMD đã bị mở rộng sớm.

### 10.2. Delayed expansion `!NAME!` và dữ liệu có dấu chấm than

CMD hỗ trợ delayed expansion theo cấu hình:

```bat
@echo off
setlocal EnableDelayedExpansion
set "LESSON_COUNTER=before"
(
    set "LESSON_COUNTER=after"
    echo Runtime expansion: !LESSON_COUNTER!
)
endlocal
```

Khi được bật, `!LESSON_COUNTER!` có thể mở rộng vào thời điểm thực thi, cho kết quả `after`. Nhưng delayed expansion có thể làm thay đổi dữ liệu có ký tự `!` (ví dụ tên file hoặc secret), nhất là khi xử lý `for` và input không tin cậy. **Không bật nó một cách máy móc trên tất cả batch**.

### 10.3. Mở rộng hai lần khi gọi shell con

Với `cmd /c`, có thể có **hai giai đoạn phân tích**: CMD cha dựng command line, rồi CMD con tiếp tục phân tích nội dung được truyền. Đây là lý do một chuỗi chứa `%VAR%`, `!VAR!`, quote hoặc metacharacter có thể cho kết quả bất ngờ.

Khi chỉ muốn **chứng minh child nhận environment**, dùng `cmd /d /c "set LESSON_STAGE"` như ở mục 7: CMD con trực tiếp đọc biến bằng builtin `set`, thay vì bắt CMD cha thay `%LESSON_STAGE%` thành một chuỗi trước khi gọi con.

Nếu cần cung cấp dữ liệu tùy ý, ưu tiên **tham số không đi qua shell phụ** hoặc process-launch API nhận environment dictionary, không tự viết quoting cho `cmd /c` trừ khi hiểu đầy đủ quy tắc của parser.

## 11. PowerShell: `$env:` là environment của chính process PowerShell

PowerShell có provider `Env:` để đọc và chỉnh biến môi trường trong **tiến trình PowerShell hiện tại**:

```powershell
$env:LESSON_STAGE = 'from-powershell'
$env:LESSON_STAGE
Get-Item Env:LESSON_STAGE
```

Ví dụ ghi vào **process environment**, không tự ghi vào Registry User/Machine. Nếu khởi chạy native child sau khi đặt biến, child thông thường sẽ kế thừa giá trị này.

```powershell
$env:LESSON_STAGE = 'from-parent'
& $env:ComSpec /d /c 'set LESSON_STAGE'
```

`&` ở đầu lời gọi là **PowerShell call operator**, dùng để gọi đường dẫn executable lưu trong `$env:ComSpec`. CMD con chạy lệnh `set LESSON_STAGE` và thường hiển thị `LESSON_STAGE=from-parent`. Đây là cơ chế kế thừa môi trường của process, không phải PowerShell gọi `setx`.

### 11.1. Thay biến trong native child không làm PowerShell cha đổi

```powershell
$env:LESSON_STAGE = 'parent'
& $env:ComSpec /d /c 'set LESSON_STAGE=child & set LESSON_STAGE'
"Parent after child: $env:LESSON_STAGE"

Remove-Item Env:LESSON_STAGE -ErrorAction SilentlyContinue
```

CMD con in `LESSON_STAGE=child`, nhưng câu cuối ở PowerShell thường in `Parent after child: parent`. Nếu bạn nhập code trong một PowerShell đang có biến này từ trước, lệnh `Remove-Item` cuối sẽ xóa biến của **phiên hiện tại**; chỉ chạy ví dụ với tên biến demo và khi chấp nhận tác động trong phiên đó.

### 11.2. Hàm PowerShell không phải process con

Một nuance quan trọng:

```powershell
function Set-LessonStage {
    $env:LESSON_STAGE = 'changed-in-function'
}

Set-LessonStage
$env:LESSON_STAGE
```

Hàm PowerShell thường thực thi **trong cùng process**. Mặc dù biến PowerShell thông thường có quy tắc **scope** như local/script/global, `$env:LESSON_STAGE` được đặt trong hàm vẫn thay **environment của chính process PowerShell**, và lệnh sau có thể thấy giá trị mới.

Điều này cũng áp dụng về nguyên lý cho một script `.ps1` được thực thi trong **cùng tiến trình PowerShell**: chạy script trong script scope riêng không tự tạo process Windows con, nên `$env:...` mà script sửa có thể còn tác dụng trong process gọi. Ngược lại, `pwsh -File child.ps1` hoặc `powershell.exe -File child.ps1` là **process khác**, nên thay môi trường trong child không đi ngược về parent.

**Phân biệt:**

| Đối tượng | Có tạo process OS khác? | Tác động của `$env:KEY = value` |
|---|---|---|
| PowerShell function bình thường | Không | Thay environment chung của process PowerShell |
| Script `.ps1` chạy trong cùng PowerShell | Thường không | Có thể thay environment của process hiện tại |
| `& pwsh -File child.ps1` | Có | Chỉ thay môi trường của child PowerShell |
| `Start-Process` | Có | Process mới kế thừa/nhận environment theo tùy chọn |
| `Start-Job` mặc định | Thường dùng process PowerShell job riêng | Có môi trường của job, không tự viết ngược môi trường caller |
| Thread job / runspace trong cùng process | Không nhất thiết | Có thể chia sẻ **process-level environment**, cần tránh race giữa các công việc |

Hàng thread job không có nghĩa mọi runspace có cùng biến PowerShell thông thường; nó nhấn mạnh rằng **environment của OS là thuộc tính cấp process**, trong khi scopes của PowerShell là khái niệm ngôn ngữ.

### 11.3. Đọc trạng thái Process/User/Machine bằng .NET

```powershell
$name = 'LESSON_STAGE'

$processValue = [Environment]::GetEnvironmentVariable($name, 'Process')
$userValue    = [Environment]::GetEnvironmentVariable($name, 'User')
$machineValue = [Environment]::GetEnvironmentVariable($name, 'Machine')

"Process scope: $processValue"
"User scope:    $userValue"
"Machine scope: $machineValue"
```

Trên Windows, các giá trị này có thể khác nhau hoặc null. `Process` đọc môi trường runtime; `User` và `Machine` tra các nguồn lưu tương ứng. Nếu biến demo chưa từng được lưu bền vững, hai dòng cuối có thể không có giá trị.

Không đánh giá một process “sai môi trường” chỉ vì `$env:NAME` khác `GetEnvironmentVariable(NAME, 'User')`; chính sự **độc lập giữa các lớp** là hành vi cần hiểu.

### 11.4. Ghi vào User/Machine bằng .NET là tác động bền vững

Các lời gọi tương ứng:

```powershell
# CHỈ minh họa API: không thực thi khi không muốn sửa cấu hình bền vững.
# [Environment]::SetEnvironmentVariable('LESSON_STAGE', 'prod', 'User')
# [Environment]::SetEnvironmentVariable('LESSON_STAGE', 'prod', 'Machine')
```

khác hẳn `$env:LESSON_STAGE = 'prod'`. User/Machine ghi vào cấu hình môi trường bền vững của Windows theo quyền và runtime; cập nhật này **không tự sửa environment của process hiện tại** hoặc process đã chạy. Ghi Machine thường cần quyền thích hợp và có thể ảnh hưởng nhiều người dùng.

Đối với bài học, **không thực thi các dòng ghi User/Machine**. Chỉ thao tác với biến demo trong phạm vi Process để không làm thay đổi máy ngoài ý muốn.

## 12. Truyền cấu hình riêng cho một child bằng `ProcessStartInfo`

Một thiết kế vững hơn việc đặt biến tạm toàn cục rồi khởi chạy là: **chuẩn bị môi trường riêng của child**, để caller không cần thay đổi environment của chính mình.

Trong Windows PowerShell 5.1 và PowerShell 7 chạy trên Windows, có thể dùng `System.Diagnostics.ProcessStartInfo`. Ví dụ chỉ khởi chạy CMD con để in một biến demo:

```powershell
$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = $env:ComSpec
$psi.Arguments = '/d /c set LESSON_SCOPE'
$psi.UseShellExecute = $false
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true
$psi.CreateNoWindow = $true

# Bắt đầu từ môi trường mặc định của ProcessStartInfo rồi override riêng child.
$psi.EnvironmentVariables['LESSON_SCOPE'] = 'only-this-child'

$proc = [System.Diagnostics.Process]::Start($psi)
$stdout = $proc.StandardOutput.ReadToEnd()
$stderr = $proc.StandardError.ReadToEnd()
$proc.WaitForExit()

"Child output: $($stdout.Trim())"
"Child exit code: $($proc.ExitCode)"
if ($stderr) {
    Write-Warning "Child stderr: $stderr"
}
"Parent environment: $env:LESSON_SCOPE"
```

Đối tượng `ProcessStartInfo.EnvironmentVariables` chứa tập cấu hình được dùng khi tạo child với `UseShellExecute = false`. Việc ghi khóa `LESSON_SCOPE` tại đây **không đặt biến đó trong process PowerShell cha**.

Kết quả child thường là `LESSON_SCOPE=only-this-child`, dù `$env:LESSON_SCOPE` của caller không có biến hoặc mang giá trị khác. Exit code của `cmd /c set LESSON_SCOPE` thường là 0 khi biến tồn tại trong child.

### 12.1. Lưu ý với I/O được chuyển hướng

Ví dụ trên đọc stdout rồi stderr **tuần tự**, phù hợp vì CMD con chỉ in một dòng rất ngắn. Với child tạo nhiều dữ liệu trên **cả stdout và stderr**, đọc tuần tự theo cách blocking có thể gây deadlock khi buffer của một pipe đầy.

Với chương trình thực tế, cần **đọc hai stream bất đồng bộ/đồng thời**, giới hạn log, xử lý timeout và thu exit code đúng cách. Cũng không được dùng dữ liệu input không tin cậy để ghép trực tiếp vào `$psi.Arguments` chứa lệnh `cmd /c`, vì CMD vẫn phân tích metacharacter. Ví dụ dùng một biến demo cố định để tránh rủi ro đó.

### 12.2. Điều kiện `UseShellExecute = false`

Trong .NET, các khả năng redirect standard streams và thiết lập environment riêng qua `ProcessStartInfo` cần `UseShellExecute = false` theo API. Khi để shell của Windows xử lý việc mở tệp hoặc association khác, hành vi khởi chạy/môi trường có thể khác.

Chọn `FileName` là đường dẫn executable đáng tin cậy. Không phụ thuộc vào tên trùng trên PATH do process không tin cậy thêm vào, và đừng dùng `cmd /c` nếu có API gọi trực tiếp executable với danh sách đối số phù hợp.

## 13. `Start-Process`, phiên PowerShell và khác biệt phiên bản

Trong PowerShell trên Windows:

```powershell
$env:LESSON_STAGE = 'snapshot-value'

$proc = Start-Process -FilePath $env:ComSpec `
    -ArgumentList '/d', '/c', 'set LESSON_STAGE' `
    -Wait -PassThru -NoNewWindow

"Child exit code: $($proc.ExitCode)"
```

Child thông thường nhận `LESSON_STAGE=snapshot-value`. `-NoNewWindow` giúp child dùng cùng console khi host hỗ trợ; **không** thay đổi nguyên tắc kế thừa environment block.

### 13.1. Truyền biến riêng qua tùy chọn PowerShell phù hợp

Trong PowerShell 7.4+ có tham số `-Environment` của `Start-Process`, cho phép cấp các khóa environment của child mà không thay các biến của caller. Tham số này **không có trong Windows PowerShell 5.1**:

```powershell
# Ví dụ dành cho PowerShell 7.4+ có hỗ trợ -Environment.
Start-Process -FilePath $env:ComSpec `
    -ArgumentList '/d', '/c', 'set LESSON_STAGE' `
    -Environment @{ LESSON_STAGE = 'only-child' } `
    -Wait -NoNewWindow
```

Biến `$env:LESSON_STAGE` của parent không cần đổi thành `only-child`. Cần đọc tài liệu đúng phiên bản, đặc biệt cách tham số này xử lý **PATH**, không coi nó là phép thay thế thô không đổi ngữ nghĩa trong mọi hoàn cảnh.

Nếu ứng dụng cần hỗ trợ cả Windows PowerShell 5.1, `ProcessStartInfo` với `UseShellExecute=false` (mục 12) là lựa chọn có thể cấp environment riêng cho child.

### 13.2. `-UseNewEnvironment` khác kế thừa môi trường cha

Trên Windows, `Start-Process -UseNewEnvironment` trong các phiên bản hỗ trợ chủ động thay cách xây dựng môi trường; nó có thể bắt đầu từ những giá trị Machine mặc định, không giữ toàn bộ User environment của caller.

**Không bật `-UseNewEnvironment` chỉ để “sửa PATH” khi chưa biết vì sao child không tìm thấy lệnh.** Cần so sánh môi trường thực tế của child, launcher và các tham số cụ thể trước.

### 13.3. Tránh race khi nhiều child chạy song song

```powershell
# Mô tả anti-pattern: cùng process liên tục sửa biến toàn cục.
$env:LESSON_REGION = 'A'
# Launch child A ...
$env:LESSON_REGION = 'B'
# Launch child B ...
```

Nếu nhiều thread/runspace hoặc callback trong **cùng process** thay biến môi trường đồng thời, không nên dựa vào thứ tự ngầm định để biết child nào chụp giá trị nào. Thay vì coi environment của parent là một bảng biến tạm chia sẻ, hãy tạo **environment riêng cho từng child** qua API khởi chạy.

## 14. PATH, PATHEXT và việc tìm executable

Trên Windows, PATH thường là danh sách thư mục được nối bằng dấu chấm phẩy `;`. CMD còn sử dụng `PATHEXT` để giải quyết phần mở rộng của tên lệnh trong trường hợp phù hợp (ví dụ `.EXE`, `.CMD`, `.BAT`).

```bat
echo %PATH%
echo %PATHEXT%
where cmd.exe
```

Các lệnh này xem môi trường hiện tại; không nên tự đăng toàn bộ PATH/env lên log công khai nếu chứa thư mục hay giá trị nhạy cảm. Công cụ `where` có hành vi tra cứu riêng; đừng mặc định nó giống chính xác mọi API Win32 hoặc quy tắc của PowerShell.

### 14.1. PATH của child là bản chụp

Trong batch thử nghiệm:

```bat
@echo off
setlocal
set "LESSON_PATH=C:\DemoTools"
set "PATH=%LESSON_PATH%;%PATH%"
cmd /d /c "set PATH"
endlocal
```

CMD con nhận PATH đã thay **trong vùng setlocal**. Đường dẫn `C:\DemoTools` chỉ là minh họa, không phải thư mục thật bắt buộc tồn tại. Sau `endlocal`, PATH của CMD chạy batch được khôi phục. Một child **đã tạo trước đó** vẫn có môi trường riêng, không bị cập nhật lại.

### 14.2. PATH không phải cơ chế duy nhất chọn chương trình

Một tên như `python` hay `git` có thể được phân giải dựa trên:

- Đường dẫn tuyệt đối hay tên lệnh tương đối.
- Shell gọi: CMD, PowerShell hoặc ứng dụng dùng `CreateProcess`.
- Current directory, đuôi tệp, `PATHEXT`, alias/function/cmdlet PowerShell và chính sách ưu tiên của môi trường.
- Windows App Execution Alias hoặc cơ chế launcher khác khi được cấu hình.
- Quyền truy cập tệp, kiến trúc process và các dependency cần thiết.

Vì vậy, cùng một tên lệnh có thể chạy bản executable khác nhau khi gọi từ CMD, PowerShell, IDE, CI runner hay service. Khi cần ổn định, xác định **đường dẫn executable và phiên bản** thực sự dùng, đừng chỉ in PATH rồi kết luận.

### 14.3. PATH là bề mặt bảo mật

Nếu đặt thư mục do người khác có quyền ghi lên **đầu PATH**, một executable giả mạo có thể được chọn trước ứng dụng bạn định gọi. Nguy cơ nặng hơn khi task chạy với quyền Administrator hoặc service.

Quy tắc vận hành:

1. Tránh đưa thư mục tải xuống hoặc thư mục dùng chung không tin cậy lên đầu PATH của process quyền cao.
2. Không sửa PATH Machine để thử một bài học.
3. Ưu tiên đường dẫn executable tuyệt đối đã kiểm tra nếu hành động nhạy cảm.
4. Không dùng PATH do process không tin cậy cung cấp mà không xác minh.
5. Khi cung cấp environment tối thiểu cho child, cân nhắc những biến/thư mục hệ thống thiết yếu mà child cần.

### 14.4. Chẩn đoán một lỗi tìm công cụ

| Triệu chứng | Giả thuyết | Bước kiểm chứng |
|---|---|---|
| Tab PowerShell cũ không tìm thấy tool mới | Tab/launcher vẫn giữ PATH cũ | So sánh với phiên khởi động từ launcher đã restart |
| CMD chạy được nhưng service không chạy | Khác user, token, environment block hoặc working directory | Kiểm tra config/process thực dưới identity của service |
| Child thấy PATH đúng nhưng grandchild không thấy | Child chủ động cấp môi trường riêng hoặc tự sửa PATH | Kiểm tra môi trường từng tầng |
| `where tool` và `Get-Command tool` khác | Shell có alias/function và quy tắc lookup riêng | Dùng `Get-Command -All`, kiểm tra đường dẫn native |
| PATH có thư mục đúng mà lệnh vẫn thất bại | Sai tên/đuôi, quyền, dependency hoặc binary architecture | Kiểm tra executable, exit code, stderr |

## 15. Giá trị môi trường là chuỗi, không phải biểu thức shell tự được tính lại

Environment block lưu **chuỗi giá trị**. Ví dụ một biến có giá trị chứa chữ `%TEMP%\demo` thì bản thân việc lưu giá trị không buộc Windows thay phần `%TEMP%` bằng đường dẫn thực vào mọi thời điểm.

Hãy tách ba loại expansion:

1. **Cấu hình User/Machine:** một số Registry values có kiểu `REG_EXPAND_SZ` và được thành phần tạo môi trường mở rộng theo quy tắc của nó.
2. **CMD:** parser của CMD mở rộng cú pháp `%VAR%` trong command line trước khi chạy chương trình.
3. **Ứng dụng:** có thể chủ động gọi `ExpandEnvironmentStringsW` hoặc API tương đương để mở rộng tham chiếu trong chuỗi.

`CreateProcessW` không có nghĩa “đọc mọi biến rồi chạy lại parser CMD cho từng giá trị”. Khi cần expansion, hãy xác định **ai làm và làm lúc nào**.

### 15.1. Quoting đường dẫn có khoảng trắng

```bat
set "LESSON_HOME=C:\Work Files\Demo"
echo %LESSON_HOME%
if exist "%LESSON_HOME%" echo Demo directory exists
```

Biến chứa đường dẫn có khoảng trắng; quote nên áp dụng **ở chỗ sử dụng làm đối số**. Trong PowerShell:

```powershell
$env:LESSON_HOME = 'C:\Work Files\Demo'
Test-Path -LiteralPath $env:LESSON_HOME
```

`-LiteralPath` giúp tránh wildcard interpretation trong cmdlet hỗ trợ. Cách truyền đối số cho native executable vẫn phải tuân theo quy tắc của PowerShell và Windows, không dùng nguyên escape của Bash.

### 15.2. Unicode, code page và giới hạn độ dài

Native environment Unicode của Win32 có thể lưu tiếng Việt và các chuỗi UTF-16 phù hợp. Nhưng `cmd.exe`, chương trình native cũ, console code page hoặc cách chuyển chuỗi sang byte có thể sử dụng **encoding khác nhau**. Nếu chữ tiếng Việt in qua CMD bị sai, chưa chắc environment block mất chữ: cũng có thể là lỗi **hiển thị/giải mã**.

Environment block, một giá trị biến và command line còn có các giới hạn chiều dài/định dạng riêng theo API và runtime. Không lưu một tập dữ liệu hoặc JSON rất lớn vào env rồi cho rằng mọi launcher đều nhận được. Với cấu hình dài, ưu tiên **tệp cấu hình có quyền bảo vệ phù hợp** và chỉ truyền đường dẫn hoặc khóa nhận diện qua environment.

## 16. Environment không phải kho bí mật hoặc cơ chế bảo mật

Environment variables là cách truyền **cấu hình**, không phải một vùng chứa được mã hóa và phân quyền độc lập. Khi được cấp cho một child, các giá trị có thể bị đọc bởi child và các thư viện/chương trình con mà child khởi chạy.

### 16.1. Nguy cơ khi đưa secret vào environment

Một số nguy cơ:

- Chương trình con/đối tượng gọi có quyền phù hợp có thể đọc biến bằng API, và một số công cụ gỡ lỗi/crash dump/log có thể thu dữ liệu đó.
- Khi process tạo **grandchild**, secret có thể tiếp tục được kế thừa ngoài dự định nếu không giới hạn môi trường truyền đi.
- Lệnh `set`, `Get-ChildItem Env:` hoặc dump environment vào log có thể tiết lộ token cho người xem log.
- Task chạy dưới tài khoản khác không nhất thiết có cùng kho secrets hoặc quyền giải mã, nhưng việc đặt secret vào environment của task vẫn không biến nó thành cơ chế bảo vệ của hệ điều hành.
- Việc xóa biến sau khi dùng không bảo đảm các bản sao chuỗi secret đã biến mất khỏi bộ nhớ/dump.

**Không thêm ví dụ có secret thật.** Khi cần thông tin xác thực, ưu tiên cơ chế quản lý bí mật/credential phù hợp nền tảng, cấp quyền tối thiểu, hạn chế process nào nhận giá trị, tránh log và bảo vệ thời gian tồn tại của dữ liệu.

### 16.2. Đầu vào không tin cậy và biến điều khiển runtime

Một child kế thừa environment có thể bị ảnh hưởng bởi các biến do caller đặt, ví dụ PATH, HOME/TEMP, cấu hình proxy, biến của runtime hoặc ứng dụng. Một số biến được thư viện/ứng dụng dùng để nạp plugin, chỉ đường dẫn hoặc chọn chế độ chẩn đoán.

Đối với process quyền cao, không kế thừa một tập biến từ nguồn **không tin cậy** nếu các biến đó có thể làm thay đổi hành vi thực thi. Xây môi trường child theo danh sách được phép, xác định đường dẫn binary, và hiểu những biến hệ thống bắt buộc để process hoạt động.

### 16.3. Không ghi toàn bộ environment vào ticket hỗ trợ

Thay vì chạy:

```powershell
# Không khuyến nghị để gửi lên ticket nếu máy có dữ liệu bí mật:
# Get-ChildItem Env: | Out-String
```

hãy kiểm tra **một tập khóa không nhạy cảm có chủ đích**:

```powershell
$keys = 'LESSON_STAGE', 'ComSpec'
foreach ($key in $keys) {
    $value = [Environment]::GetEnvironmentVariable($key, 'Process')
    if ($null -eq $value) {
        "$key is missing"
    } else {
        "$key is present"
    }
}
```

Ví dụ chỉ ghi trạng thái **có/không**. Nếu hỗ trợ kỹ thuật cần giá trị để chẩn đoán, kiểm tra trước việc giá trị có thể chứa dữ liệu nhạy cảm hay không, và dùng kênh bảo mật phù hợp.

## 17. Các launcher thường gặp và những sai khác khó nhận ra

Environment của process mới đến từ **cơ chế khởi chạy thực tế**, không trực tiếp từ “cửa sổ đang nhìn thấy”. Các tình huống:

| Launcher/Ngữ cảnh | Điều có thể khác | Cách kiểm tra |
|---|---|---|
| **Explorer** mở CMD/PowerShell | Explorer có môi trường riêng được khởi tạo từ phiên đăng nhập, có thể cập nhật một số giá trị khi nhận thông báo | Mở lại launcher nếu cần; đọc environment process mới |
| **Windows Terminal** mở tab mới | Terminal host có thể đã tồn tại trước lúc User PATH đổi | Thử mở một Windows Terminal instance mới từ launcher đã cập nhật |
| **IDE/editor** chạy terminal tích hợp | IDE có môi trường riêng và có thể thêm nhiều biến build/toolchain | Restart IDE, so sánh đúng process con |
| **Task Scheduler** | Task chạy bằng account/token/session khác; working directory có thể không như shell | Chỉ ghi log khóa có chọn lọc trong **task thực tế** |
| **Windows service** | Service account và môi trường từ service manager, không phải desktop của người đang đăng nhập | Xem cấu hình service và environment process dưới identity tương ứng |
| **CI agent** | Runner đã chạy trước thay đổi PATH, có thêm env theo job | Restart runner khi policy cho phép; kiểm tra giá trị từ chính job |
| **PowerShell Start-Job** | Job có host/process riêng, nhận môi trường theo cơ chế job | Dùng script block in một biến demo, nhận bằng `Receive-Job` |
| **WSL** | Linux process có môi trường POSIX riêng; đường dẫn và PATH separator khác | Không áp máy móc CMD `%VAR%` sang Bash trong WSL |

### 17.1. Thay đổi Registry không phải thông điệp đẩy trực tiếp vào mọi process

Một chương trình có thể phản hồi thông điệp thay đổi môi trường bằng cách tự cập nhật các giá trị mà nó dùng cho **lần khởi chạy child tiếp theo**. Nhưng một process khác có thể bỏ qua hoặc không có window để nhận thông điệp, khiến nó giữ giá trị cũ.

Vì vậy, hai cửa sổ thuộc cùng một user nhưng được mở trước/sau khi thay PATH **không bắt buộc có cùng environment**. Khi chẩn đoán, ưu tiên:

1. Xác định process thật đang chạy ứng dụng.
2. Xác định process **đã tạo** nó và thời điểm tạo.
3. Xác định có truyền block riêng hoặc sửa environment trong launcher không.
4. So sánh process environment đang chạy với giá trị User/Machine lưu bền vững.
5. Chỉ restart **đúng launcher/service/runner** có liên quan khi được phép; không tự restart toàn bộ máy như phản xạ đầu tiên.

### 17.2. Child khởi chạy qua tài khoản khác

Một công cụ chạy bằng một identity khác có thể sử dụng API xây environment cho user đích, không nhất thiết kế thừa nguyên biến User của process gọi. Đây là trường hợp đặc biệt quan trọng với **service account**, task scheduled, UAC/elevation và công cụ `runas`.

**Không đoán** rằng “mở PowerShell bằng Run as administrator” sẽ lấy PATH giống phiên thường hoặc tự đọc lại tất cả User variables. Kiểm tra môi trường runtime thực sự và quyền của process đích.

### 17.3. WSL và hệ Unix trong cùng máy Windows

WSL chạy các chương trình Linux sử dụng biến môi trường theo quy ước POSIX. Các tập biến có thể được khởi tạo/ánh xạ giữa Windows và Linux qua cơ chế WSL, nhưng:

- Linux thường phân biệt chữ hoa/thường trong tên biến.
- PATH của Linux dùng dấu hai chấm `:` làm phân cách, còn Windows thường dùng `;`.
- `export FOO=value` thuộc shell Unix, không phải CMD `set`.
- Chuyển PATH, đường dẫn hoặc các ký tự quote giữa hai phía cần có cơ chế chuyển đổi rõ ràng.

Không coi biến mà `cmd.exe` thấy và biến mà `bash` trong WSL thấy là **cùng một khối môi trường sống**. Dùng hợp đồng truyền cấu hình rõ cho từng biên hệ thống.

## 18. Thực hành quan sát environment của tiến trình con mà không sửa Registry

### 18.1. Bài thử CMD: child nhận bản sao rồi đổi riêng

Tạo một tệp `env-demo.cmd` trong thư mục demo với nội dung:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "LESSON_SCOPE=from-parent"
echo [Parent before child]
set LESSON_SCOPE

echo [Child sets its own value]
cmd /d /c "set LESSON_SCOPE=from-child & set LESSON_SCOPE"

echo [Parent after child]
set LESSON_SCOPE

endlocal
exit /b 0
```

Kỳ vọng (bỏ các nhãn in ra):

```text
LESSON_SCOPE=from-parent
LESSON_SCOPE=from-child
LESSON_SCOPE=from-parent
```

`setlocal` bảo đảm việc thử nghiệm không để lại biến `LESSON_SCOPE` trong CMD gọi batch sau `endlocal`. Không có thay đổi User/Machine và không cần quyền Administrator.

### 18.2. Bài thử PowerShell: khôi phục biến của process

Mẫu này **chỉ chỉnh environment của chính phiên PowerShell đang dùng**, rồi khôi phục giá trị cũ:

```powershell
$key = 'LESSON_SCOPE'
$before = [Environment]::GetEnvironmentVariable($key, 'Process')

try {
    [Environment]::SetEnvironmentVariable($key, 'parent', 'Process')

    'From PowerShell parent:'
    [Environment]::GetEnvironmentVariable($key, 'Process')

    'From child CMD (inherited):'
    & $env:ComSpec /d /c 'set LESSON_SCOPE'

    'From child CMD (changed only inside child):'
    & $env:ComSpec /d /c 'set LESSON_SCOPE=child & set LESSON_SCOPE'

    'From PowerShell parent again:'
    [Environment]::GetEnvironmentVariable($key, 'Process')
}
finally {
    [Environment]::SetEnvironmentVariable($key, $before, 'Process')
}
```

Chạy trong PowerShell trên Windows có `ComSpec` hợp lệ. Parent thường in `parent`, child kế thừa `parent`, child tự thay thành `child`, parent vẫn `parent`. `finally` khôi phục giá trị ban đầu, kể cả ban đầu biến không tồn tại (khi giá trị `null` được truyền theo API để xóa).

Khi test trên PowerShell host khác Windows, `$env:ComSpec` có thể không tồn tại; đó là lý do ví dụ được giới hạn rõ **Windows**.

### 18.3. Bài thử environment riêng bằng .NET

Dùng đoạn `ProcessStartInfo` ở mục 12; đặt `$psi.EnvironmentVariables['LESSON_SCOPE'] = 'only-this-child'` và so sánh output với `[Environment]::GetEnvironmentVariable('LESSON_SCOPE','Process')`.

**Yêu cầu kiểm thử:**

1. Child đọc đúng giá trị trong block riêng.
2. Parent vẫn giữ giá trị gốc.
3. Hai child với hai block riêng có thể nhận hai giá trị khác nhau.
4. Không cần viết Registry hay dùng `setx`.
5. Kiểm tra exit code và stderr của child, không chỉ tin nội dung stdout.

Với chương trình thật, thử thêm giá trị chứa **khoảng trắng, dấu bằng, Unicode** và tên khóa có chữ hoa/thường khác nhau, đồng thời kiểm chứng quoting khi đi qua CMD/PowerShell.

## 19. Khung chẩn đoán: biến mất, biến cũ và hành vi không nhất quán

Trước khi đổi Registry hay khởi động lại máy, cần trả lời rõ **đang nhìn ở tầng nào**. Một quy trình chẩn đoán thực tế:

### Bước 1 — Xác định tên biến và môi trường được quan sát

Trên PowerShell, đọc **khóa cụ thể** trong process:

```powershell
[Environment]::GetEnvironmentVariable('LESSON_SCOPE', 'Process')
```

Trên CMD:

```bat
set LESSON_SCOPE
```

Không mặc định rằng tên biến phải in với cùng kiểu hoa/thường để là cùng một khóa trên Windows. Nhưng cũng cần phân biệt biến **không tồn tại** với giá trị rỗng khi điều đó quan trọng; hành vi câu lệnh shell và API đối với chuỗi rỗng có thể khác theo phiên bản.

### Bước 2 — Kiểm tra process thực và launcher

Hỏi: lệnh được chạy từ CMD đang mở, PowerShell script, Windows Terminal tab, Explorer, IDE, Task Scheduler, service hay chương trình tạo process riêng?

Nếu launcher chạy từ **trước lúc giá trị User/Machine đổi**, child có thể nhận môi trường cũ. Nếu launcher cấp một block riêng, child có thể **cố ý** khác môi trường của launcher. Nếu user/token khác, các User variables ban đầu cũng có thể khác.

### Bước 3 — So sánh ba phạm vi mà không thay chúng

```powershell
foreach ($scope in 'Process', 'User', 'Machine') {
    $value = [Environment]::GetEnvironmentVariable('LESSON_SCOPE', $scope)
    if ($null -eq $value) {
        "$scope : (missing)"
    } else {
        "$scope : (present, length=$($value.Length))"
    }
}
```

Đoạn này chỉ kiểm tra có/không và độ dài của một **biến demo không chứa secret**. Đối với biến nhạy cảm, ngay cả việc ghi metadata cũng cần cân nhắc chính sách log. Nếu User/Machine đã đổi mà Process chưa, đó thường là biểu hiện đúng của **môi trường không tự đồng bộ**.

### Bước 4 — Chứng minh child nhận gì bằng phép thử độc lập

```powershell
$env:LESSON_SCOPE = 'snapshot-test'
& $env:ComSpec /d /c 'set LESSON_SCOPE'
```

Chỉ dùng một biến demo ít nguy cơ trùng. Nếu child in `snapshot-test`, đường truyền Process → child mặc định hoạt động. Nếu ứng dụng thực tế vẫn không thấy, khả năng ứng dụng/launcher của nó **đã thay hoặc loại environment** khi tạo process, hoặc chương trình tự đọc cấu hình từ kênh khác.

### Bước 5 — Kiểm tra cách ứng dụng đọc và làm mới cấu hình

Một chương trình có thể:

- Chỉ đọc biến môi trường **một lần khi khởi động** và cache trong bộ nhớ.
- Đọc lại environment của **chính process** khi xử lý yêu cầu mới.
- Dùng thêm tham số CLI/file/Registry có ưu tiên khác environment.
- Khởi chạy subprocess với tập biến **đã lọc** hoặc được viết lại.
- Tạo một launcher trung gian và chỉ truyền một số khóa được cho phép.

Thay environment của process đang chạy bằng API của chính chương trình (nếu hỗ trợ) và thay **tệp cấu hình** không phải một thao tác giống nhau. Muốn reload ứng dụng, dùng cơ chế reload/documentation của ứng dụng đó, không đoán rằng ghi Registry là đủ.

### 19.1. Bảng lỗi thường gặp

| Triệu chứng | Nhầm lẫn gốc | Hướng xử lý |
|---|---|---|
| CMD con thấy biến nhưng cửa sổ CMD mới không thấy | `set` chỉ ảnh hưởng process hiện tại và child | Muốn lưu tương lai phải dùng User/Machine config, rồi khởi tạo launcher phù hợp |
| `setx` thành công mà CMD hiện tại vẫn thấy giá trị cũ | `setx` lưu bền vững, không thay block của CMD đang chạy | Đọc runtime riêng; mở phiên mới từ launcher đã cập nhật |
| User PATH vừa đổi nhưng IDE terminal vẫn cũ | IDE giữ môi trường đã nhận khi khởi động | Restart IDE/launcher khi có quyền; kiểm tra lại |
| Script PowerShell gọi function rồi `$env:KEY` thay đổi | Function cùng process, không phải child OS | Khôi phục biến bằng `try/finally` hoặc tránh sửa process env |
| Child PowerShell đặt `$env:KEY` nhưng parent không đổi | Child có environment độc lập | Dùng stdout/file/IPC để parent chủ động đọc kết quả |
| `Start-Job` trả giá trị biến khác kỳ vọng | Job có môi trường/host riêng hoặc truyền giá trị khác | Truyền tham số/job config rõ và đọc trong job |
| Trong batch `echo %KEY%` vẫn thấy giá trị cũ | CMD mở rộng sớm trong block | Hiểu parser, cân nhắc delayed expansion có kiểm soát |
| Tool không tìm thấy lệnh dù PATH có tên thư mục | Lookup/quoting/quyền hoặc file thực không phù hợp | Xem đường dẫn executable, stderr và phiên bản |
| Process dịch vụ không thấy biến User của người vận hành | Service dùng identity/launcher khác | Cấu hình đúng tài khoản dịch vụ và khối môi trường của nó |
| Sửa environment không khiến daemon reload | Ứng dụng đã cache cấu hình | Dùng API reload/restart được hỗ trợ |
| Hai tên `Path` và `PATH` xuất hiện trong bản dump tùy công cụ | Lỗi/đặc thù hiển thị hoặc block tự dựng không chuẩn | Dựa vào API Windows case-insensitive, tránh tạo key chỉ khác case |
| Task không truy cập được `%USERPROFILE%` đúng kỳ vọng | Khác tài khoản, profile chưa load hoặc môi trường chưa được tạo như desktop | Dùng đường dẫn được cấu hình tường minh và kiểm tra identity |

### 19.2. Checklist trước khi phát hành script tạo child

1. Có xác định **ai là launcher** và chạy dưới identity/token nào không?
2. Biến có thuộc Process, User hay Machine, và cập nhật ở lớp nào?
3. Child được tạo **trước hay sau** khi parent đổi environment?
4. Có sử dụng `CreateProcess` với block riêng, `ProcessStartInfo`, `Start-Process -Environment` hoặc `-UseNewEnvironment` không?
5. Những biến PATH, SystemRoot, TEMP, COMSPEC cần thiết có tồn tại trong child không?
6. Có lỡ in toàn bộ environment ra log hoặc cho grandchild kế thừa secret không?
7. Có rủi ro command injection do truyền giá trị qua `cmd /c` không?
8. Đã kiểm tra giá trị có khoảng trắng/Unicode và trường hợp biến vắng chưa?
9. Đã thu exit code, stdout và stderr của child, thay vì chỉ nhìn nó có được khởi chạy không?
10. Có kế hoạch khôi phục môi trường của parent sau bài thử hoặc cấu hình tạm không?

## 20. Bài tập thực hành có đáp án

### Bài A — Cấu hình tồn tại trong bao lâu?

Trong CMD:

```bat
set "LESSON_FLAG=enabled"
cmd /d /c "set LESSON_FLAG"
```

**Câu hỏi:** CMD con có nhận biến không? Đóng CMD cha rồi mở một CMD độc lập khác có chắc còn biến không?

**Đáp án:** CMD con thường nhận `LESSON_FLAG=enabled` vì môi trường được kế thừa lúc tạo. CMD mới độc lập **không chắc** có biến, vì `set` chỉ sửa process CMD ban đầu chứ không ghi User/Machine config.

### Bài B — Child có thể sửa biến ở parent?

```bat
set "LESSON_FLAG=parent"
cmd /d /c "set LESSON_FLAG=child & set LESSON_FLAG"
set LESSON_FLAG
```

**Đáp án:** Lệnh trong child in `child`, lệnh tại parent in `parent`. Child nhận một environment riêng, không có cách tự động sửa ngược environment của parent chỉ bằng `set`.

### Bài C — Phân biệt Environment Block và Registry

Một người chỉnh biến User `LESSON_MODE` trong Windows Environment Variables GUI, nhưng PowerShell đã mở vẫn in giá trị cũ.

**Đáp án:** Không nhất thiết là lỗi. GUI cập nhật nguồn cấu hình bền vững; PowerShell đã chạy giữ khối môi trường của **process hiện tại**. Launcher nào được restart và thông báo thay đổi môi trường được xử lý ra sao quyết định phiên được tạo về sau.

### Bài D — Tại sao `setx` không giải quyết truyền biến tức thì?

**Câu hỏi:** Có nên chạy `setx LESSON_FLAG yes` rồi kỳ vọng ngay trong CMD đang mở `echo %LESSON_FLAG%` trả `yes`?

**Đáp án:** Không. `setx` cập nhật cấu hình bền vững chứ không thay ngay environment block của CMD đang gọi. Muốn dùng trong CMD đang chạy, dùng `set "LESSON_FLAG=yes"` (hoặc một scoped environment riêng cho child); không dùng `setx` trong bài thử này.

### Bài E — Dấu chấm phẩy trong block dùng để làm gì?

**Câu hỏi:** PATH dùng `;` ngăn các thư mục, vậy khối môi trường Windows có tách cặp biến bằng dấu chấm phẩy không?

**Đáp án:** Không. Mỗi chuỗi trong block biểu diễn một cặp tên–giá trị `name=value`, kết thúc bằng NUL; toàn block kết thúc đúng quy tắc NUL. Dấu chấm phẩy là **quy ước nội dung giá trị PATH** trên Windows, không phân cách các biến.

### Bài F — Hai lần tạo child nhận hai bản chụp

**Tình huống:** Parent có `MODE=A`, tạo Child 1; sau đó đổi `MODE=B`, tạo Child 2. Cả hai child dùng chế độ kế thừa mặc định.

**Đáp án:** Child 1 nhận `A`, Child 2 nhận `B`. Đổi `MODE` ở parent **sau khi Child 1 chạy** không tự làm Child 1 nhận `B`.

### Bài G — Lỗi mở rộng sớm của CMD

```bat
@echo off
setlocal DisableDelayedExpansion
set "LESSON_VALUE=old"
(
    set "LESSON_VALUE=new"
    echo %LESSON_VALUE%
)
endlocal
```

**Đáp án:** Dòng echo trong block thường in `old` do CMD mở rộng `%LESSON_VALUE%` trước khi chạy các lệnh trong khối. Đây là **parser expansion**, không phải việc `set` không cập nhật environment. Bật delayed expansion có thể giúp đọc tại thời điểm chạy nhưng phải chú ý dữ liệu chứa `!`.

### Bài H — `setlocal` có xóa environment của child đã chạy?

**Đáp án:** Không. `endlocal` chỉ khôi phục environment/scope của CMD đang chạy batch. Một child được tạo **trước đó** đã có môi trường riêng. Nó không tự đổi về giá trị mới của parent khi parent gọi `endlocal`.

### Bài I — Hàm PowerShell có tạo child process không?

```powershell
function Set-EnvDemo {
    $env:LESSON_MODE = 'from-function'
}

Set-EnvDemo
$env:LESSON_MODE
```

**Đáp án:** Hàm PowerShell thông thường chạy trong **cùng tiến trình**. Nó làm thay đổi environment của process PowerShell nên lệnh sau thấy `from-function`. Đây khác việc gọi `pwsh -File child.ps1` để tạo child OS. Hãy xóa/khôi phục biến demo khi xong.

### Bài J — Dùng `ProcessStartInfo` cấp biến riêng

**Yêu cầu:** Một PowerShell cha có `LESSON_SCOPE=parent`, nhưng chỉ một CMD con cần `LESSON_SCOPE=child` mà không được sửa cha. Cơ chế nào phù hợp?

**Đáp án:** Tạo `System.Diagnostics.ProcessStartInfo`, đặt `UseShellExecute=false`, thêm/sửa `EnvironmentVariables['LESSON_SCOPE'] = 'child'` rồi khởi chạy CMD con; có thể dùng `Start-Process -Environment` ở phiên PowerShell hỗ trợ. Lúc child bắt đầu, nó nhận giá trị riêng; parent vẫn `parent`. Không cần `setx`.

### Bài K — PowerShell `GetEnvironmentVariable` có ba scope

```powershell
[Environment]::GetEnvironmentVariable('LESSON_MODE','Process')
[Environment]::GetEnvironmentVariable('LESSON_MODE','User')
[Environment]::GetEnvironmentVariable('LESSON_MODE','Machine')
```

**Đáp án:** Ba lời gọi truy cập ba nguồn/phạm vi khác nhau. Process cho giá trị môi trường **đang chạy**, User/Machine cho cấu hình bền vững tương ứng theo API/runtime. Chúng có thể khác nhau hoặc thiếu; việc một scope có giá trị không chứng minh process đang dùng giá trị đó.

### Bài L — Có nên dùng `setx PATH` trong môi trường production?

**Câu hỏi:** Một công cụ muốn thêm `C:\Tools` vào PATH. Có nên ghi cả `%PATH%` hiện tại qua `setx PATH ...` để “cập nhật nhanh” không?

**Đáp án:** Không nên làm máy móc. PATH hiện tại đã có thể chứa phần ghép Machine/User và thay đổi tạm của process; ghi ngược nó vào cấu hình User có thể tạo thành phần trùng, thay thứ tự, mất biểu thức mở rộng hoặc gặp giới hạn của công cụ. Dùng cơ chế quản lý PATH có kiểm soát và thử trên môi trường staging.

### Bài M — Windows Terminal tab mới chưa thấy PATH vừa đổi

**Câu hỏi:** User đã cập nhật PATH qua giao diện Windows, mở tab mới trong Windows Terminal vẫn chạy và không tìm được tool. Có phải Registry không lưu thành công?

**Đáp án:** Chưa thể kết luận. Windows Terminal host có thể đang giữ một environment được tạo trước lúc chỉnh PATH; tab mới có thể nhận cấu hình từ host đó. Kiểm tra User/Machine source, restart đúng launcher theo quyền cho phép, mở phiên mới rồi đo process PATH thực tế.

### Bài N — Chạy task bằng tài khoản khác

Một script chạy từ PowerShell cá nhân thấy `USERPROFILE`, nhưng cùng script trong Task Scheduler lại nhận đường dẫn khác.

**Đáp án:** Task có thể chạy bằng user/token và môi trường đăng nhập khác, nên User profile, User variables, PATH và working directory có thể khác. Không dùng những giá trị của PowerShell cá nhân như cấu hình chắc chắn của task. Truyền đường dẫn tường minh, kiểm tra identity và log chọn lọc trong task.

### Bài O — Unicode trong environment

**Câu hỏi:** Một giá trị chứa tên tiếng Việt hiện đúng qua PowerShell nhưng sai khi `echo %NAME%` trong CMD. Có thể kết luận môi trường Windows bị lỗi không?

**Đáp án:** Không. Win32 Unicode environment và code page/encoding/console output của CMD là **các lớp khác nhau**. Cần kiểm tra giá trị qua Unicode API và cách hiển thị/giải mã trước khi xác định dữ liệu mất ở tầng nào.

### Bài P — Biến môi trường có phải nơi lưu secret an toàn?

**Câu hỏi:** Nếu child được cấp `API_TOKEN` bằng environment thì chỉ process đó có thể biết giá trị chứ?

**Đáp án:** Không. Child có thể truyền tiếp biến sang grandchild, log/crash dump có thể chứa giá trị, và process hoặc công cụ có quyền phù hợp có thể quan sát môi trường. Environment là kênh **cấp cấu hình**, không phải hệ thống mã hóa/secret store. Chỉ cấp secret cần thiết, giảm phạm vi kế thừa, tránh log và dùng cơ chế lưu/cấp secret được quản lý.

## 21. Tổng kết: suy nghĩ theo vòng đời của environment

Để nhớ đúng cơ chế của Windows, hãy bám năm câu hỏi:

1. **Nguồn cấu hình là gì?** Một giá trị được lưu ở User/Machine, một lệnh `set`, `$env:` hay một khối riêng do launcher tạo?
2. **Ai tạo process?** CMD, PowerShell, Explorer, IDE, service, task scheduler hay API trực tiếp?
3. **Khi nào child được tạo?** Child thường nhận snapshot environment **tại thời điểm khởi chạy**, không tự theo thay đổi của cha về sau.
4. **Child nhận block nào?** Bản kế thừa mặc định hay block được cung cấp riêng qua `CreateProcess`/`ProcessStartInfo`/API launcher?
5. **Ứng dụng có đọc lại cấu hình không?** Việc Registry thay đổi hoặc một process khác sửa biến không làm ứng dụng đang chạy tự cập nhật, trừ khi nó có cơ chế chủ động riêng.

### 21.1. Quy tắc thao tác theo từng shell

- **CMD:** `set "KEY=value"` sửa môi trường hiện tại; `setlocal` giới hạn phạm vi trong batch; `setx` liên quan cấu hình bền vững cho tương lai và cần thận trọng.
- **PowerShell:** `$env:KEY` và `Env:` sửa môi trường process; `[Environment]::GetEnvironmentVariable` cho phép phân biệt Process/User/Machine; `Start-Process` và `ProcessStartInfo` kiểm soát child theo khả năng phiên bản.
- **Win32:** `CreateProcessW` nhận môi trường mặc định từ parent khi `lpEnvironment=NULL`, hoặc nhận một block được cung cấp riêng.
- **Khi nhiều process cùng chạy:** environment không phải cấu trúc dữ liệu phân tán được đồng bộ; muốn cấu hình thay đổi động, ứng dụng cần API/IPC/reload có hợp đồng.
- **Bảo mật:** kiểm soát PATH, tránh command injection qua CMD và không xem environment là kho bí mật.

Khi nắm mô hình này, các sự cố “đã set mà child không thấy”, “đã chỉnh PATH nhưng terminal không cập nhật” và “child thay biến mà parent vẫn cũ” trở thành những trường hợp có thể **giải thích và kiểm chứng theo process, launcher, thời điểm và scope**, thay vì thử thay đổi Registry hoặc reboot tùy tiện.

### Tài liệu tham khảo kỹ thuật

- [Microsoft Learn — Environment Variables (Windows)](https://learn.microsoft.com/en-us/windows/win32/procthread/environment-variables).
- [Microsoft Learn — CreateProcessW](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw).
- [Microsoft Learn — GetEnvironmentStringsW](https://learn.microsoft.com/en-us/windows/win32/api/processenv/nf-processenv-getenvironmentstringsw).
- [Microsoft Learn — SetEnvironmentVariableW](https://learn.microsoft.com/en-us/windows/win32/api/processenv/nf-processenv-setenvironmentvariablew).
- [Microsoft Learn — CreateEnvironmentBlock](https://learn.microsoft.com/en-us/windows/win32/api/userenv/nf-userenv-createenvironmentblock).
- [Microsoft Learn — WM_SETTINGCHANGE](https://learn.microsoft.com/en-us/windows/win32/winmsg/wm-settingchange).
- [Microsoft Learn — set (Windows command)](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/set_1).
- [Microsoft Learn — setlocal](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setlocal).
- [Microsoft Learn — setx](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setx).
- [Microsoft Learn — about_Environment_Variables (PowerShell)](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_environment_variables).
- [Microsoft Learn — Start-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process).
- [Microsoft Learn — ProcessStartInfo.EnvironmentVariables](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo.environmentvariables).
- [Microsoft Learn — Environment.GetEnvironmentVariable](https://learn.microsoft.com/en-us/dotnet/api/system.environment.getenvironmentvariable).
- [Microsoft Learn — Environment.SetEnvironmentVariable](https://learn.microsoft.com/en-us/dotnet/api/system.environment.setenvironmentvariable).
