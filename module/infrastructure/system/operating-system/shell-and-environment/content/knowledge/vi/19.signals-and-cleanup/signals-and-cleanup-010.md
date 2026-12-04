# Đối chiếu với cơ chế dừng tiến trình trên Windows

> **Chương:** Tín hiệu và dọn dẹp  
> **Phạm vi:** Hiểu cách yêu cầu tiến trình **dừng có kiểm soát** hoặc **bị kết thúc cưỡng bức** trên Unix/Linux và Windows. Phân biệt POSIX signals, console control events, thông điệp đóng cửa sổ, Windows Service Control Manager, PowerShell và `taskkill`; từ đó thiết kế thời gian chờ, dọn dẹp, báo mã lỗi và xử lý process tree một cách an toàn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao `SIGTERM`, `SIGINT` và `SIGKILL` trong Unix **không có ánh xạ một–một** với cách dừng tiến trình trên Windows.
2. Phân biệt ba kịch bản Windows: **console application**, **ứng dụng có cửa sổ GUI**, **Windows Service**.
3. Hiểu sự khác nhau giữa **yêu cầu dừng hợp tác** (*graceful/cooperative shutdown*) và **chấm dứt cưỡng bức** (*forced termination*).
4. Mô tả vai trò của `CTRL_C_EVENT`, `CTRL_BREAK_EVENT`, console process group và console control handler; biết giới hạn khi gửi các event này.
5. Hiểu `WM_CLOSE` / `CloseMainWindow()` là một lời yêu cầu đóng giao diện, không phải bảo đảm process đã thoát.
6. Phân biệt lệnh `Stop-Service` / `sc.exe stop` với `Stop-Process` / `taskkill`.
7. Dùng đúng `Get-Process`, `Stop-Process`, `Wait-Process`, `taskkill /PID`, `/T` và `/F`; nhận diện tác động rộng của việc chọn bằng tên.
8. Giải thích vì sao Windows `Stop-Process -Force` **không tương đương** gửi `SIGTERM` trong Unix và vì sao không thể mặc định chạy `finally` khi process bị terminate từ bên ngoài.
9. Thiết kế quy trình **đề nghị dừng → chờ timeout → xác minh → cưỡng bức nếu được phép → báo kết quả**, kể cả khi có child process.
10. Thực hành mô phỏng và một lab PowerShell dừng hợp tác trong workspace riêng, không tùy tiện chấm dứt process của người khác.

**Kiến thức đầu vào:** Biết PID, process, child/job, signal cơ bản, shell, mã thoát, `trap` và PowerShell cơ bản. Các thao tác dừng thật có thể làm mất dữ liệu chưa lưu; bài ưu tiên ví dụ an toàn, chỉ dùng process do bài lab sở hữu.

## 2. Một câu hỏi nghiệp vụ, nhiều cơ chế hệ điều hành

“Dừng ứng dụng” có thể có nhiều nghĩa:

- Yêu cầu ứng dụng **tự lưu dữ liệu rồi thoát**.
- Báo rằng người dùng bấm **Ctrl+C** trong terminal.
- Yêu cầu **cửa sổ GUI đóng lại**.
- Gửi lệnh **Stop** đến Windows Service để nó báo trạng thái dừng.
- Chấm dứt process ngay khi **không còn phản hồi**.
- Dừng **cả nhóm process** mà một tác vụ đã tạo.

Không cơ chế nào phù hợp cho tất cả trường hợp.

### 2.1. Sơ đồ lựa chọn

~~~text
                    Muốn dừng một tác vụ
                            |
                            v
                    Tác vụ thuộc loại nào?
                       /       |        \
                      /        |         \
            Console app       GUI       Service
                |              |           |
          Event/hợp đồng   WM_CLOSE/     SCM Stop
           ứng dụng         API app      request
                \              |          /
                 \             |         /
                  +------ Chờ có giới hạn ------+
                                  |
                            Đã thoát?
                          /          \
                        Có           Chưa
                        |             |
                 Kiểm tra status    Được phép
                 và hậu điều kiện   force stop?
                                      /  \
                                    Có   Không
                                    |      |
                              Cưỡng bức   Báo lỗi/
                              có ghi nhận  leo thang
~~~

Trên Unix/Linux, câu chuyện thường được giải thích bằng tín hiệu POSIX như `SIGTERM`; trên Windows, phải xác định giao diện điều khiển phù hợp của **chương trình đích**.

### 2.2. Bảng tổng quan

| Mục tiêu | Unix/Linux thường dùng | Windows thường dùng | Có bảo đảm cleanup? |
|---|---|---|---|
| Ngắt tác vụ console do người dùng thao tác | Ctrl+C tạo `SIGINT` cho foreground process group trong cấu hình terminal thông thường | Ctrl+C tạo console control event tới những process được console xử lý | **Không tuyệt đối**; phụ thuộc handler/app. |
| Yêu cầu process dừng có kiểm soát | `SIGTERM` hoặc API dừng riêng | Hợp đồng ứng dụng, console event, `WM_CLOSE`, service Stop | Chỉ khi ứng dụng hợp tác và hoàn tất. |
| Kết thúc cưỡng bức | `SIGKILL` | `TerminateProcess` hoặc công cụ dựa trên cơ chế tương ứng | **Không** chạy cleanup ở mức user-mode của process bị dừng. |
| Dừng Windows Service | Không có API SCM tương đương trực tiếp; dùng service manager như systemd | Service Control Manager (SCM), `Stop-Service`, `sc.exe stop` | Service có cơ hội xử lý stop nếu hỗ trợ. |
| Dừng cây/nhóm process | Process group, session, cgroup, service manager | Job Objects, supervisor, `taskkill /T` trong bối cảnh phù hợp | Cần thiết kế riêng; không suy từ một PID. |

**Cần phân biệt hai ngữ cảnh “job”:** Shell job trong Bash, background job trong PowerShell và **Windows Job Object** ở mức kernel là các cơ chế **khác nhau** dù cùng có chữ *job*.

## 3. Mốc đối chiếu: tín hiệu Unix/Linux hoạt động như thế nào?

### 3.1. Các signal thường gặp

| Signal Unix/Linux | Ý nghĩa thường gặp | Cách ứng dụng có thể phản ứng |
|---|---|---|
| `SIGINT` | Ngắt tương tác, thường do Ctrl+C từ terminal. | Handler hoặc hành động mặc định. |
| `SIGTERM` | Yêu cầu kết thúc có thể được bắt/xử lý. | Dọn dẹp rồi thoát, hoặc có thể bỏ qua. |
| `SIGHUP` | Hangup; một số ứng dụng quy ước dùng để reload config. | Tùy hợp đồng ứng dụng. |
| `SIGQUIT` | Thoát, thường có hành vi mặc định riêng và có thể tạo core dump. | Tùy hệ thống. |
| `SIGKILL` | Buộc kernel kết thúc process, không thể bắt/bỏ qua. | Không có handler user-mode. |
| `SIGSTOP` | Dừng tạm execution, không thể bắt/bỏ qua. | Không phải shutdown; process có thể tiếp tục khi được resume. |

Không có khái niệm “signal nào cũng nhẹ” hoặc “mọi SIGTERM đều dọn dẹp thành công”: ứng dụng có thể bắt, chặn, bỏ qua hoặc đang kẹt; timeout vẫn cần thiết.

### 3.2. Gửi tín hiệu bằng `kill` không đồng nghĩa cưỡng bức

~~~sh
# Chỉ là cú pháp tham khảo; không chạy trên PID thật nếu chưa xác minh.
# kill -TERM "$target_pid"
# kill -INT "$target_pid"
# kill -KILL "$target_pid"
~~~

`kill` là công cụ **gửi signal**; chỉ `SIGKILL` là loại kết thúc không thể bị bắt/bỏ qua ở user space. Tên `kill` không có nghĩa mọi lần gọi đều là force kill.

Trong shell POSIX, có thể dùng:

~~~sh
# Cú pháp khái niệm cho một process bạn sở hữu:
# kill -s TERM "$target_pid"
~~~

Khi tự động hóa, cần xác minh PID thuộc process đích, quyền gửi signal, và chờ process thật sự kết thúc. Thành công của thao tác **gửi signal** không đồng nghĩa ứng dụng đã hoàn tất cleanup.

### 3.3. Shell trap và giới hạn

~~~sh
#!/bin/sh
# Ví dụ cấu trúc: shell nhận TERM thì ghi log và thoát.

cleanup() {
    printf '%s\n' 'cleanup requested'
}

trap 'cleanup; exit 143' TERM
~~~

Nếu process shell **thực sự nhận được** signal và shell xử lý trap theo ngữ nghĩa của nó, handler có thể chạy. Mã `143` là quy ước thường gặp khi dùng `128 + 15` cho SIGTERM, **không phải bảng mã áp dụng phổ quát cho Windows**.

Không kỳ vọng trap chạy nếu process bị `SIGKILL`, machine mất điện, kernel crash hoặc một wrapper đã `exec` thành chương trình khác.

### 3.4. Process group quan trọng hơn một PID đơn

Trong terminal Unix có job control, Ctrl+C thường được terminal driver gửi tới **foreground process group**, có thể gồm nhiều process trong pipeline. Gửi `SIGTERM` tới một PID riêng thì không tự gửi tới toàn bộ child của nó. Việc gửi signal tới process group cần quyền và lựa chọn group chính xác, không lấy một PID bất kỳ rồi tự động “giết cả nhóm” trên máy người dùng.

## 4. Windows không có một bản sao đầy đủ của POSIX signals

Windows có nhiều primitive riêng: console control events, thông điệp cửa sổ, cơ chế Service Control Manager, API tạo/kết thúc process và Job Objects. Một số runtime/lớp tương thích (C runtime, MSYS2, Cygwin, WSL) hiển thị khái niệm signal, nhưng **không đồng nhất** với kernel signal Unix trên Windows native.

### 4.1. Ba tầng cần phân biệt

~~~text
             Người dùng / script / supervisor
                            |
                +-----------+-------------+
                |           |             |
            Console        Window        Service
            control        messages       control
             event           WM_CLOSE     SCM stop
                |           |             |
                +-----------+-------------+
                            |
                   Ứng dụng hợp tác?
                         /      \
                       Có       Không
                       |          |
                  Dọn dẹp,      Timeout / 
                  tự thoát      báo lỗi / force
                                      |
                                  TerminateProcess
~~~

Không nhất thiết ứng dụng nào cũng có đủ ba giao diện. Một service chạy nền có thể không có console/cửa sổ, còn một console CLI thường không xử lý `WM_CLOSE`.

### 4.2. So sánh khái niệm “ngắt” với “kết thúc”

- **Interrupt/event:** Thông báo cho ứng dụng biết một sự kiện điều khiển đã xảy ra; ứng dụng có thể xử lý hoặc hành động mặc định sẽ diễn ra.
- **Request to close/stop:** Ứng dụng nhận yêu cầu và **có cơ hội** quyết định khi nào hoàn tất.
- **Forced termination:** Hệ điều hành dừng execution của process; code cleanup bình thường của nó không được bảo đảm chạy.

Để thiết kế quy trình shutdown đáng tin, trước tiên tìm **giao diện dừng có hỗ trợ chính thức** của ứng dụng, không chỉ tìm một lệnh có tên gần giống `kill`.

## 5. Console control events trên Windows

Một console application trên Windows có thể nhận **control events** do console subsystem gửi. Đây là cơ chế gần với trải nghiệm người dùng bấm Ctrl+C hơn là một API “gửi SIGTERM cho PID”.

### 5.1. Các event điển hình

| Console event | Hoàn cảnh thường gặp | Lưu ý |
|---|---|---|
| `CTRL_C_EVENT` | Ctrl+C trong console. | Ứng dụng/runtime có thể xử lý sự kiện; không phải POSIX `SIGINT` native. |
| `CTRL_BREAK_EVENT` | Ctrl+Break hoặc API gửi event. | Có thể hướng tới console process group được tạo phù hợp. |
| `CTRL_CLOSE_EVENT` | Console được yêu cầu đóng. | Handler có thời hạn xử lý; không bảo đảm cleanup lâu. |
| `CTRL_LOGOFF_EVENT` | Phiên người dùng log off, tùy kiểu ứng dụng/host. | Có ràng buộc đặc biệt đối với ứng dụng console và tiến trình liên quan. |
| `CTRL_SHUTDOWN_EVENT` | Windows shutdown, tùy process và môi trường. | Hệ thống không chờ cleanup vô hạn. |

Không phải mọi sự kiện đều xuất hiện trong mọi shell, remote session, Windows Terminal/ConPTY hoặc môi trường chạy dịch vụ. Ví dụ: service dùng SCM là giao diện dừng chính, không nên chờ nó xử lý Ctrl+C của một console không tồn tại.

### 5.2. `SetConsoleCtrlHandler`: cơ chế ứng dụng đăng ký

Ở tầng Windows API, chương trình console có thể gọi `SetConsoleCtrlHandler` để đăng ký handler nhận các control events phù hợp. Tùy event, handler có thể:

1. Ghi nhận yêu cầu dừng.
2. Đánh dấu cancellation flag cho vòng công việc chính.
3. Cho thread chính kết thúc công việc đang làm ở trạng thái nhất quán.
4. Tự thoát bằng đường exit bình thường.

Đừng đưa các tác vụ quá dài hoặc chờ khóa khó đoán trực tiếp vào handler; một số event có deadline do Windows quản lý. Handler trả một Boolean theo hợp đồng API để báo đã xử lý event hay muốn handler tiếp theo/default xử lý, **không phải mã exit status của toàn process**.

### 5.3. Ctrl+C trong PowerShell và cmd

Trong console tương tác:

- Người dùng bấm **Ctrl+C** thường ngắt lệnh đang chạy hoặc báo cancel trong host.
- Shell như PowerShell có logic riêng để xử lý pipeline, background job và native child.
- Không thể kết luận **mọi** native child sẽ nhận đúng cùng một control event trong tất cả cấu hình host.
- Một tiến trình chạy trong nền, không gắn console, không nhận event giống lệnh foreground chỉ vì cùng tên executable.

Vì vậy không hướng dẫn người học “dùng Ctrl+C để thay SIGTERM Windows” trong automation. Đây chủ yếu là **hành vi tương tác**, không phải hợp đồng shutdown tổng quát theo PID.

### 5.4. `GenerateConsoleCtrlEvent` có giới hạn phạm vi

Windows có API `GenerateConsoleCtrlEvent` với event và process group ID, nhưng:

- Process cần nằm trong **console phù hợp**; không dùng API này để điều khiển mọi PID trên máy.
- Group cần được thiết lập đúng khi tạo process, thường liên quan `CREATE_NEW_PROCESS_GROUP`.
- Việc định tuyến `CTRL_C_EVENT` tới một nhóm cụ thể có các giới hạn/ngoại lệ khiến nó **không đáng tin như tín hiệu TERM theo PID**; `CTRL_BREAK_EVENT` thường là lựa chọn có thể nhắm group trong thiết kế tương ứng.
- Ứng dụng có thể ignore hoặc xử lý event riêng, nên phải **đợi và xác minh**.

**Không có dòng lệnh Windows phổ quát** tương đương hoàn toàn `kill -TERM <pid>` cho một console process bất kỳ. Nếu ứng dụng có CLI shutdown, named pipe, RPC, HTTP control endpoint hoặc cơ chế riêng, hãy ưu tiên hợp đồng đó.

### 5.5. Phân biệt “đã gửi event” và “đã dừng”

~~~text
Người dùng / controller
         |
         v
Gửi console control event
         |
         v
   Ứng dụng nhận?
      /       \
     Có       Không
     |          |
  Xử lý        Timeout/báo lỗi
  yêu cầu
     |
     v
  Đóng tài nguyên, exit
     |
     v
Controller đợi process handle và kiểm tra kết quả
~~~

Controller không nên đánh dấu thành công chỉ vì API gửi event trả về thành công. Một ứng dụng vẫn có thể bỏ qua, mất kết nối console hoặc đang chờ I/O không thoát.

## 6. Ứng dụng GUI Windows: `WM_CLOSE` là lời đề nghị

Ứng dụng có cửa sổ top-level có thể xử lý thông điệp Windows `WM_CLOSE`. Một app thường hiển thị hộp thoại lưu file, giải phóng tài nguyên rồi tự đóng. Điều này gần với **“nhờ ứng dụng đóng”** hơn là force kill.

### 6.1. Ví dụ hành vi ứng dụng

~~~text
Controller             GUI application
    |                          |
    +------- WM_CLOSE -------->|
    |                          |
    |                   hỏi lưu thay đổi?
    |                     /           \
    |                    Có          Hủy
    |                    |            |
    |                 đóng app      vẫn chạy
    |
    +-- WaitForExit(timeout) --> kiểm tra kết quả
~~~

Ngay cả khi gửi `WM_CLOSE` thành công, người dùng có thể hủy thao tác đóng. Một app không phản hồi message loop cũng có thể không thoát.

### 6.2. PowerShell: `CloseMainWindow()`

PowerShell có thể gọi phương thức .NET của đối tượng process:

~~~powershell
# Mẫu tham khảo. Không chạy với PID của ứng dụng người khác.
# $target = Get-Process -Id $targetPid -ErrorAction Stop
# $sent = $target.CloseMainWindow()
# if ($sent) {
#     if ($target.WaitForExit(5000)) {
#         Write-Output 'Application exited'
#     }
#     else {
#         Write-Warning 'Close request did not finish within the timeout'
#     }
# }
~~~

`CloseMainWindow()` yêu cầu đóng cửa sổ chính và trả kết quả cho việc **gửi yêu cầu**, không xác nhận process kết thúc. `WaitForExit(5000)` là một lần đợi có giới hạn **5.000 mili giây**. Đoạn mã có điều kiện vì app không phải lúc nào cũng có main window hoặc quyền gửi thông điệp.

### 6.3. Trường hợp không có main window

Các tiến trình nền, console app, GUI có nhiều cửa sổ hoặc ứng dụng chưa hoàn tất tạo cửa sổ có thể không có `MainWindowHandle` phù hợp. Khi đó `CloseMainWindow()` có thể trả `False` hoặc không thực hiện được lời đề nghị đóng theo kỳ vọng.

**Không** coi `False` là lý do để chuyển ngay sang force. Cần biết app có API shutdown được hỗ trợ hay không, và phải được phép dừng nó.

### 6.4. `WM_CLOSE` không phải `SIGTERM`

| Khía cạnh | Unix `SIGTERM` | Windows `WM_CLOSE` |
|---|---|---|
| Đối tượng nhận | Process hoặc nhóm theo cơ chế signal. | Cửa sổ/message queue của ứng dụng. |
| Có cần cửa sổ UI? | Không. | Có cửa sổ hợp lệ để gửi request. |
| Ứng dụng có thể từ chối? | Có thể chặn, bắt, bỏ qua theo quy tắc signal. | Có thể không đóng, hiện xác nhận hoặc xử lý tùy ý. |
| Kết quả API gửi thành công = process thoát? | Không. | Không. |
| Thường thích hợp | CLI/daemon Unix có handler. | GUI Windows có đường shutdown qua cửa sổ. |

## 7. Windows Service: Stop là hợp đồng với Service Control Manager

Windows Service có vòng đời được quản lý thông qua **Service Control Manager (SCM)**. Một service có thể nhận control code yêu cầu dừng khi nó hỗ trợ và báo cáo trạng thái dừng qua API dịch vụ.

### 7.1. Dòng trạng thái khái niệm

~~~text
SCM nhận yêu cầu STOP
         |
         v
Service hỗ trợ STOP?
      /        \
    Không       Có
     |           |
   Báo lỗi    STOP_PENDING
                 |
                 v
          Dừng listener, hoàn tất
          công việc, giải phóng tài nguyên
                 |
                 v
              STOPPED
~~~

Những trạng thái này là mô hình điển hình, không có nghĩa mọi service buộc đáp ứng trong cùng một khoảng thời gian. Service có thể từ chối stop, kẹt ở trạng thái pending hoặc chết bất thường.

### 7.2. PowerShell quản lý service

~~~powershell
# Chỉ để đọc cú pháp. Không dừng dịch vụ đang chạy khi chưa được phép.
# Get-Service -Name 'ExampleService'
# Stop-Service -Name 'ExampleService' -ErrorAction Stop
# Get-Service -Name 'ExampleService'
~~~

`Stop-Service` giao tiếp với hệ thống service để yêu cầu dừng theo interface của service. Nó **không phải** phép gọi `TerminateProcess` trực tiếp theo PID.

Chỉ sử dụng tên service đã được xác minh; hành động dừng có thể ảnh hưởng ứng dụng khác đang phụ thuộc vào service.

### 7.3. `sc.exe` là executable, không nhầm với alias PowerShell

~~~powershell
# Ví dụ tên dịch vụ giả:
# sc.exe query ExampleService
# sc.exe stop ExampleService
# sc.exe query ExampleService
~~~

Trong PowerShell, viết rõ `sc.exe` vì `sc` có thể được phân giải theo alias hoặc command khác tùy phiên bản/môi trường. `sc.exe stop` gửi yêu cầu tới SCM; **không suy rằng lệnh trả về ngay nghĩa service đã STOPPED**. Cần kiểm tra trạng thái sau đó hoặc đợi với timeout.

### 7.4. `Stop-Service -Force` không đồng nghĩa force-kill

Tham số `-Force` của `Stop-Service` có thể cho phép dừng service **kèm các service phụ thuộc** theo quy tắc PowerShell/SCM. Nó **không** có nghĩa bắt buộc gọi `TerminateProcess` để giết PID của dịch vụ.

Điều này khác hoàn toàn `taskkill /F`. Một script có cùng chữ *Force* ở hai cmdlet có thể gây tác động rất khác nhau; phải đọc tên lệnh và hợp đồng của chính API.

### 7.5. Chờ trạng thái kết thúc

Với dịch vụ thử nghiệm do bạn sở hữu và được phép quản lý, người vận hành có thể chờ service đạt `Stopped` thông qua API `ServiceController.WaitForStatus` và một timeout hợp lý. Nếu hết thời gian, cần ghi nhận trạng thái thật và báo lỗi/leo thang theo runbook, không báo `STOPPED` giả.

Đừng tùy ý dùng `Stop-Process` để thay cho `Stop-Service`: cách đó có thể bỏ qua logic lưu trạng thái, release lock, cập nhật SCM, và tác động đến nhiều service dùng chung host process.

## 8. Kết thúc process cưỡng bức trên Windows

### 8.1. `TerminateProcess` là gì?

Windows API `TerminateProcess` yêu cầu hệ điều hành chấm dứt **một process**. Đây là biện pháp mạnh: các thread đang chạy của process sẽ bị dừng, nhưng application không được cho một cơ hội thông thường để tự gọi shutdown handler, đóng transaction, flush dữ liệu hoặc chạy `finally`.

Hệ điều hành vẫn thực hiện dọn dẹp các tài nguyên kernel theo quy tắc của nó; điều này **không đồng nghĩa** mọi dữ liệu user-mode được lưu thành công hay mọi lock/distributed transaction đã được hoàn nguyên.

### 8.2. Vì sao force kill cần là bước cuối?

Một ứng dụng có thể đang:

- Ghi file hoặc transaction, khiến output dang dở.
- Cập nhật chỉ mục/cơ sở dữ liệu.
- Giữ một lease/khóa ở hệ thống bên ngoài.
- Thực hiện giao dịch qua mạng, chưa rõ bên nhận đã xử lý đến đâu.
- Chạy child process mà không tự động kết thúc theo parent.

Sau khi force kill, cần kiểm tra **hậu điều kiện** và trạng thái phục hồi thực tế; đừng tự tin rằng chỉ vì PID không còn thì dữ liệu hoàn toàn nhất quán.

### 8.3. So sánh Unix `SIGKILL` và Windows `TerminateProcess`

| Điểm so sánh | Unix `SIGKILL` | Windows `TerminateProcess` |
|---|---|---|
| Có thể được handler của app bắt? | Không. | Không phải lời mời chạy handler shutdown bình thường. |
| Cleanup user-mode có được bảo đảm? | Không. | Không. |
| Đối tượng tác động | Process hoặc tập theo quy tắc gửi signal. | Process được chỉ định qua handle. |
| Mã kết thúc quan sát | Thường được shell biểu diễn theo signal, ví dụ `128 + signal number`; phụ thuộc shell. | API cung cấp exit code cho termination; không tự tạo một quy ước `137`/`143` tương đương Unix. |
| Child process tự bị dừng hết? | Không mặc định khi gửi signal tới một PID. | Không mặc định khi terminate một PID. |

**Không gọi `TerminateProcess` là “SIGKILL trên Windows” theo nghĩa kỹ thuật.** Chúng tương đồng về tính cưỡng bức nhưng khác API, định danh, exit status và cơ chế hệ điều hành.

### 8.4. `ExitProcess` khác `TerminateProcess`

Windows API `ExitProcess` được **process hiện tại** gọi để kết thúc chính nó; runtime/app thường thực hiện các bước cleanup có chủ đích **trước khi** đến đây. `TerminateProcess` cho phép process bên ngoài yêu cầu dừng target mà không đi qua đường shutdown tự nguyện của target.

Tuy nhiên, chỉ gọi `ExitProcess` cũng không bảo đảm mọi destructor, finalizer, transaction hoặc tài nguyên ứng dụng được xử lý như mong muốn. **Thiết kế ứng dụng** phải quyết định và thực hiện cleanup hợp lệ.

### 8.5. Kết quả “đã gửi yêu cầu terminate” chưa phải “đã hoàn tất”

Theo API Windows, termination có thể cần thời điểm để process thực sự chuyển sang trạng thái kết thúc. Controller giữ process handle có thể dùng wait API để đợi process signaled, đọc exit code và đóng handle. Đừng dùng việc không còn hiện một dòng trong danh sách process tại một thời điểm làm bằng chứng duy nhất cho toàn bộ trạng thái dữ liệu.

## 9. PowerShell `Stop-Process`: mạnh hơn vẻ ngoài của tên lệnh

### 9.1. Kiểm tra process trước khi thao tác

~~~powershell
# Đọc danh sách; không làm thay đổi process.
Get-Process |
    Select-Object -First 5 -Property Id, ProcessName
~~~

Kết quả phụ thuộc máy, không có danh sách PID/tên cố định. Khi tìm một tiến trình đã biết, có thể kiểm tra:

~~~powershell
# Chỉ đọc thông tin của PID do người vận hành đã xác minh:
# $targetPid = 12345
# Get-Process -Id $targetPid -ErrorAction Stop |
#     Select-Object Id, ProcessName, StartTime
~~~

`StartTime` có thể không đọc được đối với một số process do quyền truy cập hoặc process đã biến mất. PID là số có thể được **tái sử dụng** sau khi process cũ kết thúc; không tự động giết process chỉ vì có số giống log cũ.

### 9.2. `Stop-Process` không phải “SIGTERM mặc định”

Trên Windows, `Stop-Process` yêu cầu chấm dứt process được chỉ định theo cơ chế Windows, **không gửi một signal SIGTERM kiểu POSIX để application tự cleanup**.

~~~powershell
# Chỉ là cú pháp tham khảo, không chạy với PID thật khi chưa được phép:
# Stop-Process -Id $targetPid -ErrorAction Stop
~~~

Đây là thao tác có thể **chấm dứt ngay**. Nếu muốn ứng dụng GUI tự lưu rồi đóng, hãy dùng interface hợp tác như `CloseMainWindow()` trước; nếu muốn dừng service, dùng giao diện SCM.

### 9.3. `-Force` có ý nghĩa theo cmdlet

~~~powershell
# Chỉ là cú pháp tham khảo:
# Stop-Process -Id $targetPid -Force -ErrorAction Stop
~~~

Trên Windows, `-Force` của `Stop-Process` chủ yếu liên quan việc **không hỏi xác nhận** trong những hoàn cảnh cmdlet thường hỏi; nó **không** có nghĩa lệnh **không có `-Force`** là graceful stop.

Đừng suy rằng `Stop-Process` không `-Force` sẽ đi qua `WM_CLOSE` hoặc dọn dẹp bình thường. Đây là sai lầm dễ gây mất dữ liệu.

### 9.4. Chọn bằng tên có thể tác động nhiều process

~~~powershell
# Nguy hiểm nếu chạy với tên nhiều process:
# Stop-Process -Name 'SomeApp'
~~~

`-Name` có thể khớp **nhiều process** cùng tên. Nếu mục tiêu là một instance cụ thể, dùng PID/handle đã xác minh, đường dẫn executable và thời điểm khởi tạo khi phù hợp. Cũng cần để ý quyền user và session.

### 9.5. `-WhatIf` là bước xem trước, không phải giấy phép dừng

~~~powershell
# Xem tác vụ dự kiến, không thực hiện:
# Stop-Process -Id $targetPid -WhatIf
~~~

`-WhatIf` của cmdlet hỗ trợ `ShouldProcess` giúp hiển thị hành động dự kiến. Nó không xác nhận PID được chọn đúng application, không tự phân tích process tree và không chứng minh thao tác dừng sẽ thành công.

### 9.6. `Wait-Process` dùng để đợi, không để yêu cầu dừng

~~~powershell
# Ví dụ tham khảo cho process bạn sở hữu:
# Wait-Process -Id $targetPid -Timeout 10 -ErrorAction Stop
~~~

`Wait-Process` đợi process kết thúc; nó không tự gửi một shutdown request. Khi timeout xảy ra cần kiểm tra error/exception và tình trạng thực tế, không coi timeout bằng “đã dừng”. Cú pháp/tham số có thể khác giữa các phiên bản và môi trường PowerShell.

## 10. `taskkill.exe`: chọn process, cây process và cờ cưỡng bức

`taskkill.exe` là tiện ích Windows dùng để kết thúc một hoặc nhiều process.

### 10.1. Những tùy chọn chính

| Tùy chọn | Tác dụng | Rủi ro |
|---|---|---|
| `/PID 12345` | Chọn process theo PID. | PID có thể tái sử dụng; cần xác minh. |
| `/IM app.exe` | Chọn theo image name. | Nhiều instance có thể bị chọn. |
| `/T` | Yêu cầu kết thúc process được chọn và child process của nó theo cách công cụ xác định. | Có thể tác động rộng hơn PID đích. |
| `/F` | Yêu cầu kết thúc cưỡng bức. | Không bảo đảm cleanup ứng dụng. |
| `/FI ...` | Lọc đối tượng theo điều kiện mà công cụ hỗ trợ. | Lọc sai vẫn có thể chọn nhầm. |

### 10.2. Chỉ xem cú pháp, không thực thi trên process thật

~~~powershell
# Không chạy các dòng này khi chưa xác nhận đúng PID và được phép:
# taskkill.exe /PID 12345
# taskkill.exe /PID 12345 /F
# taskkill.exe /PID 12345 /T /F
# taskkill.exe /IM ExampleApp.exe /F
~~~

`/F` là dấu hiệu kết thúc cưỡng bức; `/T` có thể ảnh hưởng **cả descendant**. Không dùng `/IM` theo tên chung trong máy nhiều người dùng hay môi trường sản xuất.

### 10.3. Không có `/F` cũng không đồng nghĩa SIGTERM

`taskkill` không cung cấp một lời hứa phổ quát rằng thiếu `/F` thì mọi console process sẽ nhận một yêu cầu shutdown sạch kiểu `SIGTERM`. Cách ứng dụng phản ứng phụ thuộc loại process và cơ chế công cụ/nền tảng. Với ứng dụng quan trọng, dùng giao diện shutdown được tài liệu hóa trước khi cân nhắc taskkill.

### 10.4. Mã thoát của taskkill

Một lệnh `taskkill.exe` có thể thất bại vì PID không tồn tại, thiếu quyền, process đã thoát hoặc target được bảo vệ. Trong PowerShell, đọc `$LASTEXITCODE` **ngay sau lệnh native** để biết tiện ích có báo thành công:

~~~powershell
# Pseudocode, chỉ dùng với PID đã xác minh:
# & taskkill.exe /PID $targetPid /F
# $toolCode = $LASTEXITCODE
# if ($toolCode -ne 0) {
#     throw "taskkill failed with code $toolCode"
# }
~~~

Status của tiện ích không thay thế bước xác nhận process đã thoát và hậu quả với các child/đầu ra. Không dùng mã `0` của taskkill để tuyên bố transaction nghiệp vụ an toàn.

## 11. Cây process và Windows Job Objects

### 11.1. Dừng parent không mặc định dừng mọi child

Trên cả Unix và Windows, process cha có thể tạo child. Khi chỉ kết thúc **parent PID**, child không nhất thiết tự biến mất:

~~~text
Supervisor
    |
    +-- Parent PID 500
            |
            +-- Worker PID 501
            +-- Helper PID 502

Force-stop PID 500
        |
        +-- PID 500 kết thúc
        +-- PID 501/502 có thể vẫn đang chạy
~~~

Trên Windows, một child có thể có vòng đời độc lập, được tạo với lựa chọn riêng hoặc rời khỏi cơ chế nhóm do supervisor tạo. Đừng tự suy “đã giết parent” tức “cả tác vụ đã dừng”.

### 11.2. `taskkill /T` và giới hạn của cây quan hệ

`taskkill /T` giúp yêu cầu kết thúc process đích cùng các child mà tiện ích xác định. Nó hữu ích cho một số tác vụ, nhưng **không phải** cơ chế kiểm soát vòng đời độc lập, nguyên tử và không sai lệch dưới mọi race:

- Child có thể sinh thêm process trong khi công cụ đang xác định cây.
- Một process có thể thoát hoặc PID được tái sử dụng trong khoảng quan sát.
- Một worker có thể được khởi chạy qua service khác hoặc không còn nằm trong quan hệ cây mong đợi.
- Việc chấm dứt nhiều process có thể làm nhiều tài nguyên cùng bị gián đoạn.

Nếu cần quản lý tập process có bảo đảm, thiết kế **ngay khi khởi chạy** với primitive nhóm phù hợp.

### 11.3. Windows Job Object là gì?

**Job Object** trong Windows kernel cho phép supervisor quản lý một tập process và áp dụng một số chính sách tài nguyên/vòng đời. Process có thể được gán vào job khi khởi chạy/điều phối, tùy quyền và ràng buộc hệ điều hành.

Ví dụ các khả năng:

- Theo dõi process thuộc nhóm.
- Giới hạn một số loại tài nguyên.
- Thiết lập hành vi kết thúc khi **handle cuối cùng của job được đóng**, chẳng hạn cờ `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`.
- Yêu cầu kết thúc các process thuộc job qua `TerminateJobObject` khi phù hợp.

**Không nhầm:** Cờ kill-on-job-close là **chính sách cưỡng bức**, không chạy đường shutdown hợp tác của ứng dụng. Một job object không tự cung cấp logic lưu file, transaction rollback hoặc xử lý signal.

### 11.4. Khác PowerShell Job và Unix process group

| Khái niệm | Lớp quản lý | Điểm cần nhớ |
|---|---|---|
| Unix process group | Kernel Unix/POSIX | Nhóm process dùng cho job control và phân phối signal. |
| Windows Job Object | Kernel Windows | Quản lý tập process, resource và một số chính sách kết thúc. |
| PowerShell background job (`Start-Job`) | PowerShell runtime/host | Quản lý công việc PowerShell; không mặc định là job object kernel với mọi bảo đảm. |
| Windows Service | SCM và service application | Hợp đồng start/stop/status của một dịch vụ, có thể chạy trong process dùng chung. |
| Container task/process | Runtime/container supervisor | Có thể dùng nhiều primitive OS; phải xem nền tảng và cấu hình. |

Trong automation thực tế, các lớp này có thể chồng nhau. Cần biết **tầng nào sở hữu lifecycle** và nơi gửi lời yêu cầu dừng.

## 12. Dọn dẹp trong ứng dụng: chỉ đáng tin khi có đường thoát hợp tác

### 12.1. Những việc cần cleanup

Một ứng dụng có thể phải:

1. Ngừng nhận việc mới và báo trạng thái shutting down.
2. Hủy hoặc cho hoàn tất các công việc đang chạy.
3. Flush log/buffer và lưu dữ liệu chưa ghi.
4. Commit hoặc rollback transaction hợp lệ.
5. Giải phóng file/lock/connection.
6. Chờ child process kết thúc.
7. Báo exit code phản ánh kết quả cuối.

Thứ tự quan trọng: nếu ngừng mọi thứ đột ngột trước khi commit thì dữ liệu có thể dở dang. Nếu chờ vô hạn một child không phản hồi, shutdown có thể treo mãi. Cần **deadline**, cấp độ ưu tiên và chiến lược rollback/compensation.

### 12.2. `try/finally` của PowerShell trong kết thúc bình thường

~~~powershell
& {
    $resourceOpen = $false

    try {
        $resourceOpen = $true
        Write-Output 'work started'
        Write-Output 'cooperative stop requested'
    }
    finally {
        if ($resourceOpen) {
            Write-Output 'cleanup completed'
        }
    }
}
~~~

Kết quả:

~~~text
work started
cooperative stop requested
cleanup completed
~~~

Đây là **đường đi bình thường** bên trong cùng process PowerShell, vì vậy `finally` chạy. Nếu process PowerShell bị `TerminateProcess` từ bên ngoài, runtime thường **không thể chạy đoạn `finally`** theo cách bình thường.

### 12.3. Tại sao không dựa vào Ctrl+C để luôn chạy `finally`?

Khi người dùng ngắt script trong PowerShell, mức độ runtime cho phép unwind stack và chạy `finally` phụ thuộc tình huống: pipeline, native child, host, đóng console hoặc forced kill. Ngay cả khi một thử nghiệm Ctrl+C thấy cleanup chạy, đó **không** phải bảo đảm cho mọi trường hợp.

Kết hợp nhiều lớp:

- Cleanup hợp tác trong `finally` hoặc handler của ứng dụng.
- Giới hạn thời gian và cơ chế cancel.
- Dữ liệu trung gian có thể phát hiện/khôi phục sau crash.
- Supervisor kiểm tra kết quả cuối và ghi nhận khi phải force kill.

### 12.4. Unix `trap` cũng có giới hạn tương tự

`trap` trong shell Unix có thể chạy với signal bắt được/exit đúng ngữ cảnh, nhưng không chạy khi process bị SIGKILL. Windows có console control handlers, nhưng chúng cũng không giúp khi process bị force terminate không đi qua handler.

**Nguyên tắc chung:** “Có handler” không tương đương “không thể mất dữ liệu”. Hãy thiết kế chống gián đoạn và khôi phục sau crash khi yêu cầu độ tin cậy cao.

### 12.5. Cleanup từ controller khác cleanup trong target

Controller có thể dọn file tạm của chính nó hoặc đóng handle đang sở hữu. Nhưng nó **không thể chắc chắn hoàn tác** mọi tác dụng phụ mà target đã gây ra trước khi bị kết thúc. Ví dụ một request đã được server bên ngoài xử lý có thể vẫn thành công dù client bị force kill ngay sau khi gửi.

Nếu cần khôi phục chính xác, dùng idempotency key, transaction, checkpoint hoặc cơ chế bù trừ do hệ thống đích hỗ trợ.

## 13. Chính sách dừng có kiểm soát: đề nghị, chờ, xác minh, leo thang

### 13.1. Một workflow đề xuất

~~~text
Định danh process/service/app được phép quản lý
                     |
                     v
Kiểm tra chủ sở hữu, loại ứng dụng và trạng thái hiện tại
                     |
                     v
Gửi yêu cầu dừng theo hợp đồng của đích
  console event / WM_CLOSE / SCM Stop / app API
                     |
                     v
Chờ thời gian tối đa đã định
        /                      \
   Đã thoát                 Chưa thoát
       |                        |
       v                        v
Đọc exit/status,           Có chính sách
kiểm tra hậu điều kiện     cho force?
                             /      \
                           Có       Không
                            |          |
                            v          v
                       Ghi nhận      Báo timeout,
                       rủi ro force  can thiệp tay
                            |
                            v
                     Terminate đúng
                     process/job đích
                            |
                            v
                     Chờ và kiểm tra
                     hậu điều kiện
~~~

Mục tiêu của controller là **báo trạng thái trung thực**, không chỉ cố đạt “process biến mất” bằng mọi giá.

### 13.2. Cần thời gian chờ thực tế

Timeout nên được xác định theo công việc và SLA, không chọn bừa một con số:

- CLI ngắn có thể cần rất ít thời gian.
- Service có database/queue có thể cần thời gian flush/drain.
- GUI có hộp thoại xác nhận có thể không thể tự động đóng trong timeout.
- Tiến trình đang xử lý dữ liệu lớn cần checkpoint hoặc chính sách hủy có kiểm soát.

Chờ vô hạn có thể làm job CI treo; force quá sớm có thể làm mất dữ liệu. Cần lựa chọn cân bằng và ghi rõ trong runbook.

### 13.3. “Không thấy process” chưa đủ

Sau khi đợi, có thể cần xác nhận:

- Process handle đã ở trạng thái signaled/đã thoát.
- Mã thoát hoặc trạng thái dịch vụ thực tế.
- Child/background workers đã dừng hoặc được chuyển giao.
- File/transaction/queue/port đã về trạng thái mong muốn.
- Lệnh restart sau đó không tạo tài nguyên trùng lặp.

Những bước xác minh phụ thuộc đặc tính ứng dụng; không thể thay bằng một lệnh PowerShell duy nhất cho mọi dịch vụ.

### 13.4. Trạng thái nên báo lên caller/CI

Nên phân biệt:

| Kết quả | Ý nghĩa |
|---|---|
| `GRACEFUL_STOPPED` | Target tự hoàn tất shutdown trong timeout và hậu điều kiện đạt. |
| `ALREADY_STOPPED` | Target đã dừng trước khi yêu cầu; chỉ thành công nếu nghiệp vụ cho phép trạng thái này. |
| `TIMEOUT` | Hết thời gian chờ nhưng chưa xác minh target dừng. |
| `FORCED_STOPPED` | Đã cưỡng bức dừng, cần lưu cảnh báo/rủi ro dữ liệu. |
| `ACCESS_DENIED` | Controller không đủ quyền thực hiện thao tác. |
| `WRONG_TARGET` | Thông tin process/service không khớp định danh cần quản lý. |
| `UNKNOWN` | Không thể xác nhận trạng thái cuối; không nên báo thành công giả. |

Tên status trên là **mẫu thiết kế báo cáo**, không phải Windows error codes có sẵn.

### 13.5. Tránh “retry kill” liên tục không giới hạn

Nếu lần stop request đầu không hiệu quả, không liên tục gửi lệnh cưỡng bức ở vòng lặp vô hạn. Điều này có thể:

1. Chọn nhầm PID được tái sử dụng sau khi process cũ kết thúc.
2. Làm mất cơ hội ứng dụng hoàn thành shutdown.
3. Can thiệp vào dịch vụ khác khởi động lại cùng PID/tên.
4. Che giấu lỗi quyền hoặc lỗi cấu hình ở supervisor.

Chốt số lượt/timeout, giữ process handle khi có thể, và nâng mức can thiệp theo chính sách được duyệt.

### 13.6. Đặt định danh đúng ngay lúc tạo process

Một process do chính controller tạo nên được giữ **đối tượng/handle process** để theo dõi thay vì chỉ tra lại bằng tên sau một khoảng thời gian. Windows `Start-Process -PassThru` có thể trả đối tượng `System.Diagnostics.Process` phù hợp để controller đợi và quan sát. Dù vậy, ứng dụng vẫn có thể sinh child riêng, nên cần mô hình quản lý nhóm nếu muốn kiểm soát cả tác vụ.

## 14. Bảng đối chiếu tác vụ Unix/Linux và Windows

| Bạn muốn làm gì? | Unix/Linux | Windows | Không nên nhầm |
|---|---|---|---|
| Ngắt lệnh foreground bằng bàn phím | Ctrl+C thường tạo `SIGINT` cho foreground process group. | Ctrl+C qua console/host control, có thể bị runtime xử lý. | Không phải API dừng PID bất kỳ. |
| Yêu cầu CLI dừng hợp tác | `kill -TERM pid` nếu app có handler/hợp đồng TERM. | App shutdown API, console event trong group thích hợp. | Windows native không có SIGTERM tổng quát. |
| Đề nghị app GUI đóng | Giao thức desktop/app API phù hợp. | `WM_CLOSE`, `CloseMainWindow()`. | WM_CLOSE không bảo đảm app thoát. |
| Dừng service | `systemctl stop` hoặc service manager tương ứng. | `Stop-Service`, `sc.exe stop`. | Không thay SCM bằng Stop-Process tùy tiện. |
| Ép process kết thúc | `SIGKILL`. | `TerminateProcess`, `Stop-Process` hoặc `taskkill /F`. | Không trông đợi app cleanup. |
| Dừng nhóm process | Process group/session, cgroup/service manager. | Windows Job Objects, supervisor, `taskkill /T`. | Dừng parent không mặc định dừng mọi child. |
| Đợi process kết thúc | `wait` cho child/job hoặc OS API. | `Wait-Process`, `Process.WaitForExit()`. | Đợi không phải yêu cầu dừng. |
| Cleanup trong shell | `trap`, lối thoát kiểm soát. | `try/finally`, handler và service shutdown. | Không tin cậy sau force kill. |
| Biết trạng thái thật | Exit status và hậu điều kiện. | Process exit code, service status và hậu điều kiện. | Không tự ánh xạ mã Unix sang Windows. |

### 14.1. Trường hợp WSL/Git Bash/Cygwin

Không nên trộn lẫn các môi trường:

- **WSL Linux process** chạy theo cơ chế Linux trong WSL; dùng signal POSIX cho process Linux. Executable Windows gọi từ WSL vẫn là Windows process và có hành vi riêng.
- **Git Bash/MSYS2** giả lập một số trải nghiệm Unix, nhưng Windows native process có thể xử lý tín hiệu/console khác nhau.
- **Cygwin** cung cấp lớp tương thích POSIX rộng hơn, nhưng không có nghĩa mọi Windows executable hiểu SIGTERM chuẩn Unix.
- **PowerShell 7 trên Linux** hoạt động trên nền tảng Unix; không suy trực tiếp từ `Stop-Process` trên Windows.

Đầu tiên ghi rõ **đích là Linux process hay Windows native process**, rồi chọn cơ chế quản lý phù hợp.

### 14.2. “Dừng process” khác “dừng ứng dụng”

Ứng dụng có thể gồm service host, process helper, child worker hoặc nhiều executable cùng tên. Dừng đúng một process chỉ giải quyết **một đơn vị execution**; ứng dụng có thể tiếp tục ở process khác hoặc được supervisor tự restart.

Trong production, ưu tiên interface quản lý cấp ứng dụng/service/container, không tự tạo script dựa trên tìm chuỗi tên rồi kill hàng loạt.

## 15. Ngữ nghĩa của exit code sau khi dừng

### 15.1. Không suy mã Windows từ công thức signal của Unix

Trong Unix shell, một process chết vì signal thường được hiển thị dưới dạng status liên quan tới số signal, nhiều shell chọn quy ước `128 + signal number`. Ví dụ `143` thường gắn với SIGTERM và `137` với SIGKILL trên Linux shell.

Trên Windows:

- Process có **exit code** do ứng dụng, runtime hoặc cơ chế terminate chỉ định.
- Console event không tự quy định rằng exit code phải là `130` hoặc `143`.
- `TerminateProcess` nhận một exit code do caller cung cấp; giá trị quan sát không tự nói chắc “Windows đã gửi SIGKILL”.
- Ứng dụng có thể trả `0` sau shutdown hợp tác, hoặc nonzero nếu công việc chưa hoàn tất.

**Không thể chẩn đoán nguyên nhân chỉ từ một con số** nếu chưa biết hợp đồng chương trình và đường dừng đã đi qua.

### 15.2. Mã thoát không phản ánh toàn bộ tình trạng tài nguyên

Process đã thoát với mã `0` không bảo đảm:

- Không còn worker con.
- Các transaction bên ngoài đã commit như kỳ vọng.
- File output đã flush và có schema đúng.
- Service manager đã cập nhật trạng thái cuối.
- Cơ chế restart tự động không đang tạo instance mới.

Hãy đặt **postcondition** để xác nhận đúng yêu cầu nghiệp vụ. Exit code là tín hiệu quan trọng nhưng không phải toàn bộ bằng chứng.

### 15.3. Lỗi của controller khác lỗi của target

Controller có thể thất bại khi gửi Stop vì thiếu quyền, trong khi target vẫn chạy. Ngược lại, controller gửi request thành công nhưng target tự trả lỗi khi shutdown.

Nên ghi ít nhất:

1. **Request result:** Lời yêu cầu có được gửi/chấp nhận không?
2. **Observed target state:** Target đã dừng, vẫn chạy hay không xác định?
3. **Target exit code/service status:** Dữ liệu cuối có gì?
4. **Cleanup/postcondition:** Hậu quả tài nguyên đã được kiểm tra chưa?

Không gộp cả bốn thành thông điệp “Stop thành công” nếu mới hoàn thành bước đầu tiên.

## 16. Quyền, bảo mật và định danh trước thao tác dừng

### 16.1. Quyền terminate không phải quyền có thể tùy tiện dùng

Windows kiểm tra access rights với process handle; một số process được bảo vệ hoặc thuộc tài khoản khác có hạn chế đặc biệt. Chạy PowerShell với quyền quản trị không tự biến hành động dừng thành **đúng đối tượng** hay **an toàn với dữ liệu**.

Không thử nâng quyền hoặc tắt cơ chế bảo vệ chỉ để ép một process đang phục vụ hệ thống phải dừng.

### 16.2. Quy tắc “chỉ dừng process mình sở hữu”

Trong bài học/lab:

- Chỉ tạo, quan sát và kết thúc **process tự tạo**.
- Giữ Process object/handle nhận từ thao tác khởi chạy.
- Tránh `Stop-Process -Name powershell`, `taskkill /IM cmd.exe /F` hoặc mẫu tương tự vì dễ ảnh hưởng phiên khác.
- Không dừng service thật, browser, terminal, database, antivirus hoặc agent trong workspace chung.

Với vận hành production, phải có **runbook, quyền được cấp và cách xác nhận đích**.

### 16.3. PID tái sử dụng và race

Một PID có thể trở thành process khác sau khi process cũ thoát. Kịch bản rủi ro:

~~~text
12:00:00  log lưu PID 3000 của worker A
12:00:05  A thoát
12:02:00  Windows tái sử dụng PID 3000 cho chương trình B
12:03:00  script đọc log cũ và cố dừng PID 3000
~~~

PID từ log không đủ để xác nhận identity; dùng handle còn hợp lệ, timestamp, đường dẫn và thông tin session/owner theo chính sách. Cũng không nên mở handle rồi quên đóng mãi, vì controller cần quản lý vòng đời handle riêng.

### 16.4. Log không làm lộ dữ liệu nhạy cảm

Thông tin về process có thể chứa đường dẫn người dùng, arguments, biến môi trường, token hoặc tên tài liệu. Khi ghi log thao tác dừng:

- Ghi id tác vụ, thời điểm, loại request, timeout, kết quả và mã lỗi.
- Không dump đầy đủ command line/environment nếu không có chính sách cho phép.
- Dùng dữ liệu giả trong lab và tránh ghi tên process của người khác vào báo cáo công khai.

### 16.5. Một ứng dụng có thể tự khởi động lại

Service recovery policy, scheduled task, supervisor hoặc orchestrator có thể khởi động lại target ngay sau khi nó thoát. Vì vậy việc “không thấy PID cũ” không nhất thiết là dừng được **toàn bộ dịch vụ**. Phải kiểm tra trạng thái ở **lớp quản lý ứng dụng** phù hợp.

## 17. Lab mô phỏng PowerShell: chọn nhánh graceful, timeout và force

**Mục tiêu:** Thực hành **quyết định** dừng theo chính sách mà không đụng tới process thật. Lab này không dùng `Stop-Process`, không gọi `taskkill` và không cần quyền administrator.

### 17.1. Chạy script block

~~~powershell
& {
    function Invoke-SimulatedStop {
        param(
            [ValidateSet('graceful', 'timeout')]
            [string]$Scenario,
            [bool]$ForceAllowed = $false
        )

        Write-Output ('scenario={0}' -f $Scenario)
        Write-Output 'request=accepted'

        $stopped = ($Scenario -eq 'graceful')

        if ($stopped) {
            Write-Output 'result=GRACEFUL_STOPPED'
            return
        }

        Write-Output 'wait=timed-out'

        if (-not $ForceAllowed) {
            Write-Output 'result=TIMEOUT'
            return
        }

        # Không kill process thật; chỉ mô phỏng quyết định được phép.
        Write-Output 'escalation=would-force-owned-target'
        Write-Output 'result=FORCED_STOPPED_SIMULATED'
    }

    Invoke-SimulatedStop -Scenario graceful
    Invoke-SimulatedStop -Scenario timeout -ForceAllowed:$false
    Invoke-SimulatedStop -Scenario timeout -ForceAllowed:$true
}
~~~

### 17.2. Kết quả dự kiến

~~~text
scenario=graceful
request=accepted
result=GRACEFUL_STOPPED
scenario=timeout
request=accepted
wait=timed-out
result=TIMEOUT
scenario=timeout
request=accepted
wait=timed-out
escalation=would-force-owned-target
result=FORCED_STOPPED_SIMULATED
~~~

### 17.3. Học được gì từ lab?

1. **Request accepted** chưa phải **target stopped**.
2. Hết timeout không được tự đổi kết quả thành thành công.
3. Nhánh force phải được cấp phép rõ, không mặc định xảy ra.
4. Dòng `FORCED_STOPPED_SIMULATED` chỉ là một nhãn **mô phỏng**; trong mã thật phải terminate, đợi và xác minh thì mới được báo `FORCED_STOPPED`.
5. Việc đánh dấu trạng thái rõ ràng giúp báo cáo CI/runbook dễ kiểm toán hơn dòng log chung chung “done”.

### 17.4. Bài tập nhỏ

Đổi `$ForceAllowed` thành `$false` cho mọi tình huống. Có trường hợp nào được báo là forced không? **Không**. Thử thêm tình huống `request-rejected` trong function: đúng hơn là trả mã `ACCESS_DENIED` hoặc `REQUEST_REJECTED` theo hợp đồng mô phỏng, chứ không đi thẳng sang đợi.

## 18. Lab Windows PowerShell: cho process tự dừng và chạy cleanup

**Mục tiêu:** Tạo **một process PowerShell con do chính lab sở hữu**, gửi yêu cầu dừng hợp tác qua **một file cờ giả**, đợi child tự thoát rồi kiểm tra bằng chứng `finally` chạy. Đây không phải demo `CTRL_C_EVENT`; nó minh họa **hợp đồng shutdown của ứng dụng** có thể đáng tin cậy trên Windows.

**Điều kiện:** Windows PowerShell 5.1 hoặc PowerShell 7 trên Windows, có quyền tạo một thư mục lab trong workspace hiện tại. Lab **không dùng Stop-Process hay taskkill**.

### 18.1. Chuẩn bị và thực hiện trong thư mục riêng

Chọn một thư mục làm việc được phép ghi và chắc chắn chưa có `windows-cooperative-stop-lab`. Đoạn sau không xóa/thay thế file có sẵn.

~~~powershell
& {
    $lab = Join-Path -Path (Get-Location).Path -ChildPath 'windows-cooperative-stop-lab'
    if (Test-Path -LiteralPath $lab) {
        throw 'Lab directory already exists; choose a different workspace'
    }

    New-Item -ItemType Directory -Path $lab -ErrorAction Stop | Out-Null

    $workerScript = Join-Path -Path $lab -ChildPath 'worker.ps1'
    $stopFlag = Join-Path -Path $lab -ChildPath 'stop.flag'
    $receipt = Join-Path -Path $lab -ChildPath 'cleanup.txt'

    @'
param(
    [Parameter(Mandatory = $true)][string]$StopFile,
    [Parameter(Mandatory = $true)][string]$ReceiptFile
)

$ErrorActionPreference = 'Stop'

try {
    $deadline = [DateTime]::UtcNow.AddSeconds(15)

    while ([DateTime]::UtcNow -lt $deadline) {
        if (Test-Path -LiteralPath $StopFile) {
            break
        }

        Start-Sleep -Milliseconds 100
    }
}
finally {
    Set-Content -LiteralPath $ReceiptFile -Value 'cleanup-completed' -ErrorAction Stop
}
'@ | Set-Content -LiteralPath $workerScript -Encoding UTF8 -ErrorAction Stop
}
~~~

Phần này tạo script con, nhưng **chưa** khởi chạy nó. Script con chỉ theo dõi file cờ và có thời hạn 15 giây trước khi tự kết thúc vòng, không thể chạy vô hạn.

### 18.2. Khởi chạy process con và gửi yêu cầu dừng

Chạy sau khi đã hoàn tất khối 18.1, trong cùng working directory:

~~~powershell
& {
    $lab = Join-Path -Path (Get-Location).Path -ChildPath 'windows-cooperative-stop-lab'
    $workerScript = Join-Path -Path $lab -ChildPath 'worker.ps1'
    $stopFlag = Join-Path -Path $lab -ChildPath 'stop.flag'
    $receipt = Join-Path -Path $lab -ChildPath 'cleanup.txt'

    if (-not (Test-Path -LiteralPath $workerScript -PathType Leaf)) {
        throw 'Run step 18.1 first'
    }
    if ((Test-Path -LiteralPath $stopFlag) -or (Test-Path -LiteralPath $receipt)) {
        throw 'Lab already ran; choose a fresh workspace'
    }

    $exe = Join-Path -Path $PSHOME -ChildPath 'pwsh.exe'
    if (-not (Test-Path -LiteralPath $exe)) {
        $exe = Join-Path -Path $PSHOME -ChildPath 'powershell.exe'
    }
    if (-not (Test-Path -LiteralPath $exe)) {
        throw 'PowerShell executable not found in PSHOME'
    }

    $arguments = @(
        '-NoProfile',
        '-NonInteractive',
        '-File',
        ('"' + $workerScript + '"'),
        ('"' + $stopFlag + '"'),
        ('"' + $receipt + '"')
    )

    $child = Start-Process -FilePath $exe -ArgumentList $arguments -PassThru -WindowStyle Hidden -ErrorAction Stop
    Write-Output 'controller: child created'

    New-Item -ItemType File -Path $stopFlag -ErrorAction Stop | Out-Null
    Write-Output 'controller: cooperative stop requested'

    $completed = $child.WaitForExit(10000)

    if ($completed) {
        Write-Output ('controller: exit-code={0}' -f $child.ExitCode)
    }
    else {
        Write-Warning 'Child has not exited within the wait timeout'
    }

    Write-Output ('controller: cleanup-marker={0}' -f
        (Test-Path -LiteralPath $receipt))
}
~~~

### 18.3. Kết quả dự kiến trong điều kiện bình thường

~~~text
controller: child created
controller: cooperative stop requested
controller: exit-code=0
controller: cleanup-marker=True
~~~

Vì hai process chạy đồng thời, thời điểm child bắt đầu và đọc được file cờ phụ thuộc scheduling. Child tự giới hạn **15 giây**, controller đợi **10 giây**; nếu máy chậm, controller có thể báo timeout rồi child mới tự thoát. Trường hợp đó không đồng nghĩa cleanup thất bại; cần kiểm tra lại marker theo trạng thái thực tế trước khi kết luận.

### 18.4. Đọc logic theo từng bước

1. Controller tạo thư mục riêng và script con chỉ sử dụng dữ liệu giả.
2. `Start-Process -PassThru` tạo process mới và trả Process object để đợi; không dùng `Stop-Process`.
3. Controller tạo `stop.flag` làm **yêu cầu dừng hợp tác** do chính bài lab định nghĩa.
4. Worker phát hiện cờ, thoát vòng `while`, đi qua `finally` và tạo `cleanup.txt`.
5. Controller đợi child và kiểm tra file marker. Marker chỉ chứng minh đoạn minh họa đã chạy đến `finally`, không chứng minh mọi ứng dụng thật đã flush dữ liệu.

### 18.5. Giới hạn và lưu ý an toàn

- Chỉ dừng **child do chính lab tạo**; không đưa PID từ Task Manager/production vào ví dụ.
- File cờ là **protocol hợp tác giả lập**, không phải console control event. Điều này là cố ý để lab có thể thực hành an toàn.
- Nếu child chưa hoàn tất trong thời gian chờ, lab **chỉ cảnh báo**, không tự động force kill.
- Khi cần chạy lại, chọn workspace mới; không ghi đè/xóa file cũ mà chưa kiểm tra.
- `-WindowStyle Hidden` áp dụng cho Windows để tránh mở thêm cửa sổ console.

## 19. Lab POSIX sh: đối chiếu signal có thể bắt với cưỡng bức

**Mục tiêu:** Quan sát một shell con Unix nhận `SIGTERM`, thực hiện `trap` rồi tự thoát. Lab **không** gửi signal tới PID của ứng dụng bất kỳ.

### 19.1. Thử trong shell con

~~~sh
sh -c '
    trap "printf \"%s\n\" \"TERM handler ran\"; exit 0" TERM
    printf "%s\n" "child ready"
    kill -s TERM "$$"
    printf "%s\n" "not reached"
'
printf '%s\n' 'parent shell continues'
~~~

Kết quả kỳ vọng trong shell POSIX hỗ trợ đầy đủ các lệnh trên:

~~~text
child ready
TERM handler ran
parent shell continues
~~~

### 19.2. Tại sao an toàn hơn kill theo PID bất kỳ?

- `sh -c` khởi tạo **một shell con** chỉ để thực hành.
- `$$` trong script con xác định PID của **chính shell đang chạy ví dụ**.
- `kill -s TERM "$$"` gửi signal cho chính shell con, không nhắm tới process hệ thống khác.
- `trap` xử lý signal bắt được, rồi gọi `exit 0`; dòng `not reached` không được thực hiện.
- Shell cha in `parent shell continues` sau khi con kết thúc.

### 19.3. Đối chiếu nhanh với Windows

| Lab Unix | Lab Windows |
|---|---|
| Gửi `SIGTERM` tới **chính shell con**. | Tạo file cờ yêu cầu **chính child của lab** tự dừng. |
| Shell có thể `trap` tín hiệu bắt được. | Worker PowerShell kiểm tra cờ và chạy `finally` theo đường hợp tác. |
| Caller đợi con kết thúc. | Controller giữ Process object và dùng `WaitForExit`. |
| Không sử dụng `SIGKILL`. | Không sử dụng `TerminateProcess` hay `Stop-Process`. |
| Cleanup có thể chạy khi TERM được xử lý. | Cleanup có thể chạy khi ứng dụng tự đi qua `finally`. |

**Không làm thử cùng ý tưởng bằng SIGKILL hoặc taskkill /F** để “xem finally/trap có chạy không”; kết quả về mặt lý thuyết đã rõ và nguy cơ làm mất dữ liệu không đáng để thử trên process thật.

## 20. Bài thực hành chỉ đọc trên Windows

Các lệnh dưới đây giúp người học khảo sát công cụ **mà không dừng process/service**:

~~~powershell
# Xem process PowerShell hiện tại:
Get-Process -Id $PID | Select-Object Id, ProcessName

# Xem cú pháp, không thực thi thao tác dừng:
Get-Command Stop-Process -Syntax
Get-Command Stop-Service -Syntax

# Xem một số service, không thay đổi trạng thái:
Get-Service | Select-Object -First 5 -Property Name, Status
~~~

Đầu ra thay đổi tùy máy, phiên bản PowerShell và quyền hiện tại. Khi đọc:

1. Phân biệt parameter `-Id` và `-Name` của `Stop-Process`.
2. Nhận ra `Stop-Service` nhận **service name**, không phải process PID.
3. Xác nhận `$PID` là process ID của shell PowerShell hiện tại; **không thử `Stop-Process -Id $PID`** trong terminal đang làm việc.
4. Không nhầm thuộc tính `Status` của service với trạng thái của một process lấy từ `Get-Process`.

Nếu môi trường đang là PowerShell trên Linux/macOS, bỏ bài thực hành Windows Service và quay về phần đối chiếu Unix.

## 21. Lỗi thường gặp và cách chẩn đoán

### 21.1. “Tôi dùng Stop-Process không có -Force, vậy ứng dụng sẽ tự cleanup”

**Sai trên Windows.** `Stop-Process` có thể terminate process mà không gửi yêu cầu graceful phù hợp. `-Force` của cmdlet không phải công tắc chuyển giữa SIGTERM và SIGKILL như một số người tưởng. Hãy dùng shutdown API/`WM_CLOSE`/SCM tương ứng trước.

### 21.2. “Ctrl+C trên Windows tương đương kill -TERM PID”

**Sai.** Ctrl+C trong console có cơ chế console control event, phạm vi phụ thuộc console/process group/host. Nó không phải một API gửi TERM đến mọi PID trên máy.

### 21.3. “Tôi gửi WM_CLOSE rồi thấy API trả True nên process đã dừng”

**Sai.** Gửi được yêu cầu không chứng minh ứng dụng đã đóng; có thể đang hiện hộp thoại xác nhận hoặc kẹt ở message loop. Phải đợi và kiểm tra.

### 21.4. “Stop-Service trả về nên service chắc chắn Stopped”

**Không nhất thiết.** Service có thể đang `StopPending`, không hỗ trợ Stop hoặc xử lý lỗi. Đọc trạng thái SCM/đợi có timeout, kiểm tra hậu điều kiện.

### 21.5. “Stop-Service -Force và taskkill /F giống nhau”

**Không.** `Stop-Service -Force` liên quan cơ chế dừng service và dependent services; `taskkill /F` là yêu cầu chấm dứt process cưỡng bức.

### 21.6. “Tôi dừng parent rồi, mọi child chắc đã biến mất”

**Không có bảo đảm.** Windows process child có thể vẫn chạy. Dùng Job Objects/supervisor phù hợp hoặc xác minh từng tài nguyên nếu cần quản lý cả nhóm.

### 21.7. “taskkill /T bảo đảm mọi tiến trình liên quan đều dừng nguyên tử”

**Không.** Tree discovery và process creation có race; child có thể nằm ngoài cây mong đợi. Xác định mô hình nhóm từ lúc khởi chạy nếu yêu cầu cao.

### 21.8. “PID từ log cũ chắc vẫn là ứng dụng đó”

**Nguy hiểm.** PID có thể tái sử dụng. Dùng handle còn hiệu lực và thông tin identity/owner/start time khi phù hợp; không kill dựa vào con số cũ.

### 21.9. “PowerShell báo lỗi đỏ nhưng Stop-Process vẫn chạy”

Có thể một cmdlet phát non-terminating error trong khi script tiếp tục. Khi thao tác bắt buộc phải thành công, dùng `-ErrorAction Stop` nơi được hỗ trợ và `try/catch` để báo lỗi thật; đừng nuốt lỗi bằng `SilentlyContinue`.

### 21.10. “Tôi không được phép dừng process, nên chạy PowerShell as Administrator”

Quyền quản trị không thay thế **ủy quyền và xác nhận đích**. Không tự nâng quyền hoặc dừng process được bảo vệ để vượt rào cản. Cần quyền vận hành đúng và mục tiêu được phê duyệt.

### 21.11. “Tôi không thấy process trong Task Manager nên dữ liệu an toàn”

Process kết thúc không bảo đảm transaction, file, queue hoặc child đã hoàn tất. Đọc exit status, log an toàn và hậu điều kiện nghiệp vụ.

### 21.12. “Chỉ cần đặt finally là cleanup sẽ luôn chạy”

`finally` chạy theo đường unwind bình thường/có kiểm soát của runtime; forced termination, crash và mất điện không bảo đảm chạy cleanup.

### 21.13. “Ctrl+C đã tắt tác vụ, tôi có thể khởi động lại ngay”

Chưa chắc background job/child đã dừng hoặc tài nguyên đã được giải phóng. Xác minh trạng thái và logic idempotent trước restart.

### 21.14. “Exit code 143 trên Windows chắc là SIGTERM”

Không có quy tắc chung như vậy cho native Windows process. Xem ứng dụng/runtime/caller đã đặt exit code gì và tại sao.

### 21.15. “Service của tôi khởi động lại ngay sau khi stop”

Có thể SCM recovery policy, scheduler hoặc orchestrator tự restart. Dừng process đơn lẻ không giải quyết được yêu cầu quản lý lifecycle.

### 21.16. “Lệnh taskkill /IM đã dừng nhầm các phiên khác”

`/IM` chọn theo image name và có thể khớp nhiều instance. Xác nhận PID/process handle, user/session và quyền trước hành động; hạn chế chọn theo tên chung.

### 21.17. “CloseMainWindow trả False, vậy cứ force kill ngay”

`False` có thể vì process không có main window hoặc hiện chưa hỗ trợ yêu cầu đóng. Hãy tìm shutdown interface khác; chỉ force khi chính sách và dữ liệu cho phép.

### 21.18. “App console native không nhận SIGTERM từ PowerShell Windows”

Windows native console app không nhận POSIX signal theo API kernel Unix. Dùng hợp đồng app, console control event phù hợp hoặc cơ chế quản lý process đã định, không tự coi PowerShell là Bash.

### 21.19. “Gửi control event tới PID tùy ý mà không thành công”

`GenerateConsoleCtrlEvent` có giới hạn console/process group và loại event, không phải phương tiện dừng PID phổ quát. Nếu cần stop theo API, ưu tiên giao thức được app hỗ trợ hoặc job/service manager.

### 21.20. “Lab Windows không ra cleanup-marker=True”

Kiểm tra có đang chạy trên Windows không; đường dẫn lab có được tạo không, Windows PowerShell/pwsh executable có tồn tại không, child có đủ thời gian startup không, script con có lỗi parse/permission không. Lab chỉ cảnh báo sau timeout, không force kill; có thể đọc lại marker sau khi child tự kết thúc trong giới hạn 15 giây. Đừng dùng `taskkill /F` để “sửa” bài lab.

## 22. Câu hỏi tự kiểm tra

1. Vì sao `SIGTERM` của Unix không có một đối tác Windows native hoàn toàn tương đương?
2. Khi Unix terminal gửi Ctrl+C tới foreground job, thường liên quan signal nào?
3. `SIGKILL` khác `SIGTERM` ở khả năng chạy handler như thế nào?
4. Có thể coi `CTRL_C_EVENT` là một message gửi tới một PID Windows bất kỳ không?
5. `CTRL_BREAK_EVENT` dùng trong ngữ cảnh nào và bị giới hạn bởi điều gì?
6. Vì sao `GenerateConsoleCtrlEvent` không thay được API shutdown riêng của ứng dụng?
7. `SetConsoleCtrlHandler` dùng để làm gì?
8. Có thể chờ vô hạn trong console control handler để flush mọi dữ liệu không?
9. `WM_CLOSE` khác `TerminateProcess` thế nào?
10. `CloseMainWindow()` trả `True` có đủ chứng minh app đã thoát không?
11. Nếu GUI app không có main window, nên xử lý thế nào thay vì force ngay?
12. SCM là gì, và tại sao Windows Service cần cơ chế Stop riêng?
13. `Stop-Service -Force` và `taskkill /F` khác nhau ra sao?
14. Vì sao `sc.exe stop` trả về không đồng nghĩa service đã `Stopped`?
15. `Stop-Process` trên Windows không có `-Force` có bảo đảm graceful shutdown không?
16. `-Force` của `Stop-Process` thường thay đổi điều gì?
17. Vì sao chọn process bằng `-Name` hoặc `/IM` có thể nguy hiểm?
18. `taskkill /T` giúp làm gì và giới hạn chính là gì?
19. Windows Job Object khác PowerShell background job như thế nào?
20. `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` có bảo đảm chạy `finally` của target không?
21. Tại sao terminate parent không mặc định terminate child?
22. `TerminateProcess` có đi qua đường shutdown hợp tác của app không?
23. `ExitProcess` được gọi bởi ai và khác TerminateProcess ở mức ý định như thế nào?
24. Tại sao Windows exit code `143` không đủ để kết luận process nhận SIGTERM?
25. Vì sao `try/finally` của PowerShell không bảo đảm cleanup sau force kill?
26. Những bước chính của một controller dừng hợp tác có timeout là gì?
27. “Request sent” khác “Target stopped” như thế nào?
28. PID reuse có thể khiến một script dừng nhầm process như thế nào?
29. Vì sao cần xác minh postcondition ngoài việc process đã thoát?
30. Vì sao Windows Service có thể restart ngay sau khi process cũ biến mất?
31. Trên WSL, một Linux process và một Windows executable native có nhất thiết cùng xử lý Ctrl+C/TERM không?
32. Vì sao PowerShell `Stop-Job` không mặc nhiên tương đương `TerminateJobObject`?
33. Hai lab dùng cách nào để tránh ảnh hưởng process của người khác?
34. Trong lab Windows, file `stop.flag` đại diện cho cơ chế gì?
35. Nếu child Windows chưa thoát trong 10 giây, lab có tự cưỡng bức dừng không, và vì sao?

### 22.1. Đáp án gợi ý

1. Windows native có nhiều cơ chế theo loại ứng dụng (console, GUI, service, API process), không phải kernel signal POSIX chung.
2. Thường là `SIGINT` gửi tới foreground process group theo điều khiển terminal Unix.
3. SIGTERM có thể được bắt/xử lý hoặc bỏ qua; SIGKILL không thể bắt/bỏ qua trong user mode.
4. Không. Event gắn với console/console group và các điều kiện truyền của Windows.
5. Có thể dùng với console process group phù hợp; giới hạn bởi console, group, handler và quyền/ngữ cảnh gọi.
6. App có thể không gắn console hoặc không hỗ trợ cách này; API dừng riêng mới định nghĩa shutdown đúng.
7. Đăng ký handler nhận console control events theo API Windows.
8. Không nên; Windows có giới hạn/thời hạn xử lý và app có thể không hoàn tất.
9. WM_CLOSE đề nghị cửa sổ/app tự đóng; TerminateProcess buộc process kết thúc mà không có shutdown user-mode bình thường.
10. Không. Phải đợi và xác minh process thực sự thoát.
11. Tìm API shutdown, service interface hoặc hợp đồng ứng dụng thích hợp, rồi chọn timeout/escalation.
12. Service Control Manager; điều phối start/stop/status của Windows Services theo hợp đồng service.
13. Stop-Service -Force có thể tác động đến dependent services theo SCM; taskkill /F yêu cầu terminate process cưỡng bức.
14. Stop có thể đang pending, fail hoặc chưa hoàn tất; phải kiểm tra status thực tế.
15. Không. Stop-Process trên Windows không mặc định là cơ chế graceful theo app.
16. Chủ yếu việc không hỏi xác nhận trong tình huống cmdlet có thể hỏi; không biến một phương thức graceful thành force.
17. Có thể chọn nhiều process cùng tên, kể cả process không thuộc công việc bạn muốn dừng.
18. Yêu cầu kết thúc target cùng child; không bảo đảm quản lý tree nguyên tử khi có race/process ngoài cây.
19. Job Object là primitive kernel Windows; PowerShell job là abstraction của runtime PowerShell.
20. Không. Kill-on-job-close là chính sách terminate, không chạy cleanup application bình thường.
21. Child có process riêng và vòng đời có thể độc lập; terminate một PID không tự truy vết mọi descendant.
22. Không; đây là cơ chế cưỡng bức.
23. ExitProcess do process hiện tại gọi để tự thoát; TerminateProcess có thể do controller ngoài yêu cầu kết thúc target.
24. Vì Windows native không có quy ước shell POSIX bắt buộc cho mã này; mã phụ thuộc application/runtime/controller.
25. Forced termination không cho runtime cơ hội unwind stack bình thường; phải thiết kế crash recovery.
26. Xác minh target → gửi yêu cầu hợp tác → đợi có giới hạn → kiểm tra status/hậu điều kiện → chỉ force theo chính sách → xác minh lại.
27. API có thể chấp nhận yêu cầu nhưng process vẫn đang chạy, chưa lưu xong hoặc không xử lý được.
28. PID cũ có thể được tái sử dụng cho ứng dụng mới; kill theo PID từ log cũ có thể nhầm đối tượng.
29. Vì worker con, file, queue, transaction, service manager và restart policy có thể chưa ở trạng thái mong muốn.
30. Do service recovery policy, scheduler hoặc supervisor/orchestrator có thể khởi tạo instance mới.
31. Không; WSL Linux và Windows native process có cơ chế signal/console khác nhau.
32. PowerShell job không mặc nhiên là Windows Job Object kernel với toàn bộ quy tắc chấm dứt của nó.
33. Lab mô phỏng không kill; lab Windows chỉ tạo child của mình; lab Unix chỉ gửi TERM tới chính shell con.
34. Protocol dừng hợp tác tự thiết kế của ví dụ, không phải `CTRL_C_EVENT`.
35. Không. Lab chỉ cảnh báo; force kill gây rủi ro cleanup và vượt mục tiêu thực hành an toàn.

## 23. Checklist vận hành: trước khi dừng một process trên Windows

| Câu hỏi cần trả lời | Hành động nên làm |
|---|---|
| **Tôi được phép dừng ứng dụng này chưa?** | Xác nhận quyền và runbook; không nhắm process của người khác hoặc hệ thống. |
| **Đích là console, GUI hay service?** | Chọn control event/app API, WM_CLOSE hoặc SCM tương ứng. |
| **Đang dùng Windows native, WSL hay môi trường tương thích?** | Xác định mô hình signal thật của process đích. |
| **Có shutdown API chính thức không?** | Ưu tiên API/hợp đồng ứng dụng thay vì dùng lệnh kill ngay. |
| **PID có được xác minh đúng không?** | Không dùng PID từ log cũ một cách mù quáng; ưu tiên process handle được giữ từ lúc khởi chạy. |
| **Có nhiều instance cùng tên không?** | Tránh lựa chọn chỉ bằng `-Name` hoặc `/IM`. |
| **Lệnh thuộc service hay process?** | `Stop-Service` và `Stop-Process` có hợp đồng khác nhau. |
| **Đã kiểm tra dependent services?** | Đặc biệt thận trọng với `Stop-Service -Force`. |
| **Controller có hỗ trợ graceful request không?** | Với GUI dùng WM_CLOSE; console dùng event/app API phù hợp, service dùng SCM. |
| **Đã định nghĩa thời gian chờ?** | Không chờ vô hạn; chọn timeout theo SLA và loại công việc. |
| **Gửi request có đồng nghĩa dừng xong không?** | Không. Phải đợi và xác minh trạng thái thực tế. |
| **Có child process hoặc worker nền?** | Xác định cây/Job Object/supervisor; không suy dừng parent là đủ. |
| **Force có được phê duyệt không?** | Chỉ chuyển sang termination cưỡng bức khi policy và rủi ro dữ liệu cho phép. |
| **Tôi hiểu cờ Force đang dùng chứ?** | `Stop-Service -Force`, `Stop-Process -Force` và `taskkill /F` khác nhau. |
| **Cleanup có thể thất bại không?** | Thiết kế idempotent, checkpoint, transaction, compensation; không kỳ vọng finally/trap sau force. |
| **Mã thoát có được diễn giải đúng nền tảng?** | Không tự áp mã Unix `137/143` cho Windows process. |
| **Có file/output dang dở?** | Kiểm tra schema, flush, rollback hoặc đánh dấu incomplete. |
| **Service sẽ tự restart không?** | Kiểm tra SCM recovery policy và supervisor/orchestrator. |
| **Có log thông tin nhạy cảm không?** | Tránh dump command line, environment hoặc arguments chứa secret. |
| **Có thể khôi phục sau crash/force không?** | Đặt postconditions, cơ chế retry an toàn và kế hoạch can thiệp tay. |
| **Báo cáo cuối có trung thực không?** | Tách request result, target state, exit status và postconditions. |

### 23.1. Cây quyết định ngắn

~~~text
Định danh target được phép quản lý
          |
          v
Có interface dừng hợp tác?
       /        \
     Có         Không
     |            |
Yêu cầu Stop    Đánh giá:
theo contract   có được phép force?
     |            |
     v            +-- Không --> báo BLOCKED/ESCALATE
Chờ timeout      |
     |            +-- Có --> force đúng target, chờ và ghi nhận
     v
Target đã thoát?
   /       \
 Có        Không
  |          |
  v          v
Kiểm tra    TIMEOUT --> policy escalation
hậu điều kiện
~~~

### 23.2. Điều không nên làm

Không biến một runbook dừng service thành “kill tất cả tiến trình có tên giống nhau”, không dùng lệnh force trong script được chạy tự động chỉ vì nó ngắn, và không báo `SUCCESS` khi mới gửi request mà chưa kiểm tra trạng thái.

## 24. Tổng kết

**Unix/Linux** có mô hình signal POSIX: `SIGINT`, `SIGTERM`, `SIGKILL`, `trap`, process group và `wait`. **Windows native** sử dụng những cơ chế khác nhau cho từng loại ứng dụng: console control events, `WM_CLOSE`, Service Control Manager, Process/Job Object API, PowerShell `Stop-Process` và `taskkill`. Các cơ chế có thể gần nhau về **mục tiêu vận hành** nhưng không phải những lệnh có thể thay thế một–một.

Một quy trình dừng đáng tin phải **biết rõ process/service nào được quản lý**, ưu tiên **shutdown hợp tác**, **đợi có timeout**, **xác minh kết quả**, rồi mới dùng **cưỡng bức với sự cho phép rõ ràng**. `finally` và `trap` hữu ích khi code được thực thi theo đường kiểm soát, nhưng không thể bảo đảm chạy sau `SIGKILL`, `TerminateProcess`, crash hoặc mất điện.

**Ghi nhớ cuối bài:** Dừng một PID chỉ là một thao tác kỹ thuật; **dừng một ứng dụng an toàn** là một quy trình gồm hợp đồng shutdown, quyền thao tác, quản lý child, cleanup, kiểm tra hậu điều kiện và báo lỗi trung thực. Khi phân biệt được hai mức này, bạn sẽ biết chọn đúng công cụ trên cả Bash/Unix lẫn PowerShell/Windows.
