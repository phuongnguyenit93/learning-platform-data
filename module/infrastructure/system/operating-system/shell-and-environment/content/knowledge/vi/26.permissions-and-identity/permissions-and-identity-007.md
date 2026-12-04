# UAC và phiên chạy với quyền cao trên Windows

Một người dùng Windows thuộc nhóm **Administrators** mở Command Prompt rồi thử thao tác với một thiết lập cần quyền quản trị. Hệ thống báo **Access is denied**. Nhưng khi họ chọn **Run as administrator** và chấp thuận cửa sổ xác nhận, cùng thao tác có thể thành công. Điều này không có nghĩa tài khoản lúc đầu “không phải administrator”: **danh tính tài khoản**, **nhóm thành viên**, **access token của tiến trình** và **quyền truy cập tài nguyên** là những yếu tố khác nhau.

Trong chương **Quyền và danh tính** thuộc module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này giải thích **User Account Control (UAC)**, cách Windows tạo **phiên tiến trình có quyền cao (elevated process)**, và ảnh hưởng đến CMD, PowerShell, Windows Terminal, IDE, script tự động hóa, `PATH`, tiến trình con và mã thoát. Nội dung giúp người học phân biệt lỗi quyền truy cập với lỗi đường dẫn, quoting hoặc môi trường, đồng thời thực hiện thao tác quản trị có kiểm soát thay vì chạy mọi công việc với quyền cao.

**Mục tiêu sau bài học:**

- Phân biệt người dùng thuộc nhóm `Administrators` với **tiến trình đang chạy elevated**.
- Hiểu cơ chế **UAC**, **admin approval mode**, **filtered token**, **full/elevated token**, integrity level và những giới hạn của chúng.
- Biết cách kiểm tra **danh tính, nhóm, đặc quyền và trạng thái elevated** trong CMD/PowerShell bằng các công cụ chỉ đọc.
- Mở CMD, PowerShell hoặc Windows Terminal elevated bằng cơ chế **được Windows hỗ trợ**, hiểu consent/credential prompt.
- Phân biệt `Run as administrator`, `runas.exe`, `Start-Process -Verb RunAs`, Task Scheduler và service accounts.
- Dự đoán tác động đến CWD, `PATH`, profile, environment, biến trong shell cha và process con.
- Nhận diện `Access is denied`, lỗi UAC bị hủy, lỗi file/registry/network và lỗi tool không liên quan quyền.
- Thiết kế kịch bản triển khai **least privilege**, chỉ nâng quyền cho bước thật sự cần và không tìm cách vượt qua UAC.

## 1. “Administrator” có ít nhất ba nghĩa dễ nhầm

Khi ai đó nói “tôi đang là admin”, hãy hỏi chính xác:

| Khái niệm | Câu hỏi đúng | Ví dụ |
| --- | --- | --- |
| **Danh tính tài khoản** | Process đang chạy dưới tài khoản nào? | `DOMAIN\Alice`, `COMPUTER\Alice` |
| **Thành viên nhóm** | Tài khoản/token liên quan nhóm nào? | `BUILTIN\Administrators` |
| **Trạng thái và quyền của process** | Access token hiện tại có quyền/nhóm được bật và integrity level nào? | Medium hay High integrity; quyền truy cập thực tế |

Một tài khoản **là thành viên Administrators** có thể đăng nhập rồi khởi chạy ứng dụng thông thường với **token đã bị lọc**. Vì vậy ứng dụng đó vẫn không có nhiều quyền của elevated administrator.

Ngược lại, có những process không do người đang ngồi trước máy khởi chạy, ví dụ dịch vụ dưới danh tính `LocalSystem`. Chúng có mô hình quyền riêng và **không được đồng nhất** với việc người dùng mở PowerShell bằng `Run as administrator`.

**Danh tính không đồng nghĩa quyền đối với từng đối tượng.** ACL, ownership, policy, đặc quyền của token và trạng thái bảo vệ tài nguyên vẫn ảnh hưởng quyết định truy cập.

## 2. UAC là gì và mục đích của nó

**User Account Control (UAC)** là cơ chế của Windows nhằm giảm việc ứng dụng chạy thường xuyên với đặc quyền quản trị và thiết lập một **điểm phê duyệt** trước những thao tác yêu cầu elevation.

Trong cấu hình thông thường có UAC:

1. Người dùng đăng nhập và mở các chương trình thường ngày.
2. Chương trình thường chạy với quyền phù hợp cho tác vụ không cần quản trị.
3. Khi một tác vụ yêu cầu elevation, Windows có thể hiển thị **consent prompt** hoặc **credential prompt** theo loại tài khoản và chính sách.
4. Khi được phép, một **process elevated** được khởi chạy với access token phù hợp.

UAC **không phải** cơ chế sandbox bảo đảm một tiến trình an toàn, không phải trình antivirus và không thay ACL. Một chương trình chạy elevated **vẫn có thể lỗi hoặc độc hại** và gây hậu quả lớn hơn khi có nhiều quyền.

Đừng xem UAC là phiền toái cần tắt để script chạy được. Nếu ứng dụng yêu cầu elevated cho toàn bộ workflow chỉ để sửa một tệp thuộc thư mục cá nhân, có thể cần **chỉnh kiến trúc hoặc quyền truy cập hợp lệ**, không phải tăng quyền một cách mặc định.

## 3. Standard user và administrator trong cơ chế UAC

Với cấu hình phổ biến:

- **Standard user:** thao tác quản trị có thể yêu cầu nhập **thông tin xác thực của một tài khoản có quyền phù hợp** (*credential prompt*); người dùng không tự có full administrator token chỉ bằng cách bấm đồng ý.
- **Administrator ở Admin Approval Mode:** thường làm công việc hằng ngày dưới **filtered token** và nhận *consent prompt* để khởi chạy process có quyền cao.
- **Các tài khoản/quy tắc quản trị đặc biệt:** built-in Administrator, tài khoản domain, chính sách doanh nghiệp, cấu hình UAC và ứng dụng có manifest có thể thay đổi chi tiết. Không suy luận mọi máy đều hiển thị cùng một prompt.

Một lệnh chạy thành công khi elevated **không chứng minh** người dùng thường cũng có thể làm như vậy. Trong tài liệu vận hành hãy luôn ghi: **lệnh đòi quyền gì, tài khoản nào thực hiện, có UAC prompt không và cần rollback hay không**.

## 4. Access token là trung tâm của quyết định truy cập

Một process Windows có **access token** thể hiện ngữ cảnh bảo mật. Token thường mang thông tin như:

- **User SID**: định danh bảo mật của tài khoản.
- **Group SIDs**: các nhóm liên quan, có thể enabled hoặc disabled/deny-only tùy token.
- **Privileges**: những đặc quyền hệ thống được gán vào token; có thể ở trạng thái enabled/disabled.
- **Integrity level**: một mức nhãn bảo mật sử dụng bởi Mandatory Integrity Control.
- **Các thông tin khác**: logon session, token type, restrictions, elevation state… tùy loại token.

Khi Windows kiểm tra một thao tác, **token của process/thread liên quan** được đối chiếu với security descriptor/ACL của tài nguyên và các quy tắc bổ sung. Không có công thức “là admin = truy cập được mọi thứ”.

Ví dụ, một tệp có thể không cấp quyền ghi cho tài khoản hiện tại; một tiến trình High integrity vẫn có thể cần ACL phù hợp hoặc những đặc quyền cụ thể để thực hiện thao tác. **Elevation không tự sửa toàn bộ ACL** và không có nghĩa một tệp đang khóa sẽ hết bị khóa.

## 5. Filtered token và full token trong Admin Approval Mode

Với tài khoản thuộc Administrators khi **Admin Approval Mode** được áp dụng, Windows thường tạo môi trường dùng **token bị lọc** cho công việc thường ngày và có khả năng khởi chạy tiến trình với **full administrator token** sau thủ tục elevation phù hợp.

Khái niệm đơn giản:

```mermaid
flowchart TD
    A["Đăng nhập tài khoản thuộc Administrators"] --> B["Ứng dụng thường dùng filtered token"]
    B --> C["Terminal/CMD/PowerShell ở quyền thường"]
    B --> D{"Yêu cầu mở process elevated?"}
    D -->|Không| E["Tiếp tục với token hiện tại"]
    D -->|Có| F["UAC consent/credential theo policy"]
    F -->|Chấp thuận hợp lệ| G["Process mới với elevated/full token"]
    F -->|Từ chối hoặc hủy| H["Không tạo process elevated"]
```

Sơ đồ là **mô hình điển hình**, không khẳng định mỗi máy Windows luôn có hai token theo cùng cách. Chính sách doanh nghiệp, cấu hình UAC và các tài khoản đặc biệt có thể khác.

**Điểm quan trọng:** elevation thường tạo **một process khác**; không phải thay đổi token của chính terminal đang chạy từ Medium thành High bằng lệnh `set` hoặc một phép gán environment.

## 6. Integrity level: Medium, High và System không phải “cấp bậc tài khoản”

Windows áp dụng **Mandatory Integrity Control (MIC)** với các mức phổ biến:

| Integrity level | Ngữ cảnh điển hình | Cách hiểu đúng |
| --- | --- | --- |
| Low | Process bị giới hạn ở một số mô hình sandbox | Không chỉ vì tên user mà xác định |
| Medium | Nhiều ứng dụng desktop chạy thường | Không đồng nghĩa “không thuộc Administrators” |
| High | Process administrator elevated phổ biến | Có thêm quyền/token phù hợp, vẫn chịu ACL và policy |
| System | Một số process hệ thống | Không phải nút “admin mạnh hơn” dành cho người dùng |

MIC là **một lớp bổ sung** cho kiểm soát truy cập. Quy tắc điển hình như *no write up* hạn chế process có integrity thấp ghi vào đối tượng có integrity cao hơn.

Một thông báo `Access is denied` có thể xuất phát từ DACL, MIC, quyền đặc biệt, policy hoặc cơ chế bảo vệ khác. Không dùng integrity level như phép suy luận duy nhất cho mọi lỗi truy cập.

## 7. Kiểm tra danh tính tiến trình bằng `whoami` trong CMD

Các lệnh sau **chỉ đọc**, có thể chạy từ CMD hoặc PowerShell trên Windows:

```bat
whoami
whoami /user
whoami /groups
whoami /priv
```

Mục đích từng lệnh:

- `whoami`: cho biết tên tài khoản trong security context hiện tại.
- `whoami /user`: xem tên và **SID** của người dùng.
- `whoami /groups`: liệt kê những nhóm và thuộc tính nhóm trong token, gồm nhãn integrity khi được hiển thị.
- `whoami /priv`: liệt kê các privilege được gán vào token và trạng thái tương ứng.

Để xem thêm thông tin trong một lệnh, có `whoami /all`. Tuy nhiên output có thể chứa tên domain, SID và thông tin cấu hình nhạy cảm; **không dán toàn bộ lên log công khai**.

Điều cần so sánh là output từ **chính hai cửa sổ**: CMD thường và CMD elevated sau khi người dùng chấp thuận. Hai cửa sổ có thể hiển thị cùng tên tài khoản nhưng **thuộc tính nhóm và integrity khác nhau**.

## 8. Đọc kết quả `whoami /groups` mà không nhầm nhóm với quyền hiệu lực

Trong token của process đang chạy thông thường, tên nhóm `BUILTIN\Administrators` có thể vẫn xuất hiện nhưng đi kèm trạng thái như **Deny only** do UAC filtering. Điều đó khác với nhóm được **enabled** cho phép truy cập.

Một số integrity SID được dùng trên Windows:

| SID | Integrity level tương ứng |
| --- | --- |
| `S-1-16-4096` | Low |
| `S-1-16-8192` | Medium |
| `S-1-16-12288` | High |
| `S-1-16-16384` | System |

Các giá trị này giúp hiểu dòng `Mandatory Label` khi kiểm tra token. Đừng phụ thuộc chính xác vào **chuỗi mô tả đã dịch** trong `whoami` để làm bộ parser quyết định bảo mật. Output console có thể thay đổi theo phiên bản, locale và quyền hạn.

Một token có High integrity **không chứng minh** mọi tác vụ sẽ thành công: quyền truy cập còn phụ thuộc DACL, chính sách, privilege cụ thể và ứng dụng.

## 9. `whoami /priv` cho biết gì?

Output `whoami /priv` có thể liệt kê các đặc quyền như `SeChangeNotifyPrivilege`, `SeBackupPrivilege` hoặc `SeDebugPrivilege`, tùy token và policy.

Phân biệt:

1. **Absent:** token không có privilege ấy.
2. **Present but disabled:** privilege đã được gán nhưng chưa được bật để dùng cho thao tác liên quan.
3. **Enabled:** privilege đang được bật theo trạng thái token.

`Disabled` **không tự đồng nghĩa với việc không có privilege**, và `Enabled` **không cho phép bỏ qua mọi ACL khác**. Một ứng dụng có thể bật một số privilege được gán qua API thích hợp theo quy định hệ điều hành, nhưng không thể tự tạo ra một privilege chưa có trong token chỉ bằng `set`.

**Không tự cấp hoặc bật các privilege nhạy cảm** chỉ để làm ví dụ. Mục tiêu ở đây là đọc trạng thái và giải thích vì sao lệnh thất bại hoặc yêu cầu elevation.

## 10. PowerShell: kiểm tra group administrator có hiệu lực trong token

Trong PowerShell chạy trên **Windows**, bạn có thể kiểm tra token hiện tại:

```powershell
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)

[pscustomobject]@{
    Identity = $identity.Name
    AdminGroupEnabled = $principal.IsInRole(
        [Security.Principal.WindowsBuiltInRole]::Administrator
    )
}
```

Đây là **phép đọc**, không làm xuất hiện UAC prompt. Với thiết lập UAC thông thường, phiên PowerShell elevated của tài khoản administrator sẽ có `AdminGroupEnabled=True`, còn phiên chạy bằng filtered token có thể trả `False` dù tài khoản thuộc nhóm Administrators.

Giới hạn:

- `IsInRole(Administrator)` kiểm tra **vai trò Administrators hiệu lực trong token**, không chứng minh mọi truy cập file/service/registry sẽ được cho phép.
- Kiểu `WindowsIdentity` và `WindowsPrincipal` dành cho ngữ cảnh bảo mật Windows; **không áp nguyên** cho PowerShell 7 chạy trên Linux/macOS.
- Một process chạy bằng một token đặc biệt hoặc được tạo theo chính sách riêng có thể cần cách đánh giá quyền phù hợp với tác vụ thật, thay vì một Boolean duy nhất.

Không cố “đo quyền admin” bằng cách ghi thử vào `C:\Windows` hoặc `HKLM`: thao tác ấy có thể thay đổi hệ thống. Dùng API đọc token trước, rồi thực hiện kiểm tra quyền cụ thể cho tài nguyên khi thật sự cần.

## 11. Phân biệt nhóm Administrators với quyền quản trị cho tài nguyên

Để thao tác với một tệp, Windows xem **security descriptor** chứa DACL và các thông tin bảo vệ khác. Một token có nhóm Administrators hiệu lực có thể giúp vượt qua hạn chế trong nhiều ACL phổ biến, nhưng:

- Một DACL có thể không cấp quyền mong muốn cho nhóm ấy.
- Một quy tắc **deny** có thể hạn chế truy cập.
- Ownership và quyền thay đổi ACL là chuyện khác quyền ghi nội dung.
- Một chương trình có thể bị khóa bởi policy, Controlled Folder Access hoặc tính năng bảo vệ khác.
- Một thư mục chia sẻ qua mạng phải xét **share permissions** cùng **NTFS permissions** và ngữ cảnh xác thực remote.

Trong CMD, dùng lệnh **chỉ đọc** để xem DACL của một đường dẫn bạn được phép kiểm tra:

```bat
icacls "%USERPROFILE%\Documents"
```

Nếu thư mục Documents được chuyển vị trí hoặc chưa tồn tại, lệnh có thể báo lỗi. Không suy ra từ đó rằng UAC đang chặn; hãy xác minh đúng path với quoting và quyền đọc thực tế.

Lệnh `icacls` có các tùy chọn **chỉnh ACL** nhưng bài học này chỉ minh họa cách **đọc**. Không dùng `/grant` hay `/reset` trên thư mục hệ thống để “sửa” lỗi nếu chưa hiểu chính sách quyền.

## 12. UAC consent prompt, credential prompt và secure desktop

Khi người dùng yêu cầu elevation, Windows có thể hiển thị:

- **Consent prompt**: hỏi người dùng quản trị có đồng ý cho một chương trình được khởi chạy với quyền cao hay không.
- **Credential prompt**: yêu cầu thông tin xác thực của tài khoản có thẩm quyền, thường gặp với standard user.
- **Secure desktop**: trong nhiều cấu hình, prompt được hiển thị trên desktop an toàn nhằm giảm khả năng ứng dụng thường can thiệp vào UI xác nhận.

Giao diện và yêu cầu xác thực phụ thuộc **UAC policy**, account, loại chương trình và cấu hình của tổ chức. Đừng hứa prompt sẽ luôn có cùng văn bản, màu sắc hoặc vị trí.

Khi prompt xuất hiện, người dùng cần **xem tên ứng dụng, nguồn gốc, nhà phát hành và mục đích** trước khi phê duyệt. Không biến hướng dẫn triển khai thành “bấm Yes cho mọi prompt”.

Việc nhập credentials hoặc chấp thuận UAC phải được thực hiện **bởi người dùng/hệ thống được ủy quyền**, không xây script tìm cách loại bỏ bước xác nhận.

## 13. Elevation là yêu cầu tạo process, không phải thay biến môi trường

Trong CMD:

```bat
set "IS_ADMIN=true"
```

và trong PowerShell:

```powershell
$env:ELEVATED = '1'
```

chỉ **đặt các chuỗi trong environment**. Các giá trị ấy **không thay access token**, không nâng integrity level và không làm token có thêm nhóm/privilege. Một ứng dụng dùng biến `IS_ADMIN` để quyết định bỏ qua kiểm tra quyền là một thiết kế không an toàn.

Tương tự, chạy `chmod` trong WSL, sửa `PATH` hay đổi tên executable không phải cách làm Windows tự cấp full administrator token.

**Nguồn quyết định quyền là security context/token và access check của OS**, không phải tên cửa sổ, màu terminal hay một biến `ADMIN=YES`. Các chương trình chỉ nên dựa vào API kiểm tra quyền được OS hỗ trợ và vẫn xử lý lỗi truy cập thực tế.

## 14. Mở CMD elevated bằng giao diện Windows

Với một máy Windows mà bạn được phép quản trị, quy trình tương tác thông dụng:

1. Mở **Start** hoặc công cụ tìm kiếm ứng dụng.
2. Tìm **Command Prompt**.
3. Chọn **Run as administrator**.
4. Xem kỹ UAC prompt và chỉ **xác nhận nếu đúng chương trình, đúng mục đích và bạn có quyền thực hiện**.
5. Trong cửa sổ mới, dùng `whoami /groups` và `whoami /priv` để so sánh với cửa sổ CMD thường.

Nếu chưa có nhu cầu quản trị thực sự, bạn **không cần** mở elevated để luyện các lệnh chỉ đọc. Việc minh họa thao tác mở elevated không cấp quyền cho bạn thay đổi máy của tổ chức khi chưa được cho phép.

Cửa sổ elevated và cửa sổ thường **cùng tồn tại**. Đóng cửa sổ elevated không tự xóa những thay đổi bền vững mà chương trình trong đó đã làm, và cửa sổ CMD thường không biến thành elevated chỉ vì bạn đã chấp thuận prompt ở cửa sổ mới.

## 15. Mở PowerShell elevated qua `Start-Process -Verb RunAs`

Trên **Windows**, PowerShell hỗ trợ yêu cầu Shell thực hiện động từ `runas`:

```powershell
# Chỉ thực hiện nếu bạn thật sự cần một phiên quản trị và được phép.
Start-Process -FilePath 'powershell.exe' -Verb RunAs -ArgumentList '-NoProfile'
```

Khi được phép và môi trường hỗ trợ, Windows khởi chạy **một tiến trình PowerShell khác** với luồng elevation thích hợp. UAC prompt có thể xuất hiện; người dùng có thể từ chối.

Lưu ý:

- `powershell.exe` thường là **Windows PowerShell 5.1**, không đồng nghĩa `pwsh.exe` của PowerShell 7+.
- `-NoProfile` chỉ bỏ qua việc nạp PowerShell profile trong phiên mới; **không tự cấp quyền**.
- `-Verb RunAs` yêu cầu cơ chế ShellExecute/Windows shell; **không phải cách dùng đa nền tảng cho Linux/macOS**.
- Không nên kết hợp tùy tiện `-Verb RunAs` với các tùy chọn đòi cách tạo process không qua shell như redirect standard streams trong cùng lời gọi.
- Code **không tự chạy ngầm** trong bài học; nếu thực thi, nó có thể mở cửa sổ mới và tạo UAC prompt cần người thật xem xét.

Nếu muốn dùng PowerShell 7+, kiểm tra `pwsh.exe` có được cài và truy ra từ đường dẫn đáng tin cậy, rồi chọn executable phù hợp. **Không giả định `PATH` của mọi máy đều có `pwsh`**.

## 16. Một ví dụ xem trước tác vụ không yêu cầu elevation

Trước khi mở quyền cao, ghi nhận environment và token từ phiên thường:

```powershell
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)

[pscustomobject]@{
    User          = $identity.Name
    HasAdminRole  = $principal.IsInRole(
        [Security.Principal.WindowsBuiltInRole]::Administrator
    )
    ShellVersion  = $PSVersionTable.PSVersion.ToString()
    ProcessId     = $PID
    CurrentFolder = (Get-Location).Path
}
```

Chạy lại **cùng đoạn chỉ đọc** trong phiên elevated (nếu bạn được phép mở). Đối chiếu:

- `User` có thể giống nhau với *consent prompt* của admin, nhưng **có thể khác** khi đăng nhập bằng credentials của tài khoản quản trị khác.
- `HasAdminRole` thường phản ánh token khác nhau giữa filtered và elevated process.
- `ProcessId` phải khác vì đây là **hai process**.
- `CurrentFolder` không được bảo đảm giống nhau.
- `ShellVersion` không tự đổi chỉ vì elevation, trừ khi bạn đã mở executable/version khác.

Đừng sử dụng `ProcessId`, tên tài khoản hoặc đường dẫn thư mục hiện tại **làm bằng chứng duy nhất** cho trạng thái elevated.

## 17. `Run as administrator` không giống `runas.exe /user`

Windows có tiện ích `runas.exe` phục vụ **chạy chương trình dưới danh tính khác** (với các điều kiện xác thực phù hợp).

Ví dụ cú pháp được nêu để **phân biệt**, không yêu cầu chạy:

```bat
rem Ví dụ minh họa, thay account phải được phép và xác minh:
rem runas /user:COMPUTER\Operator cmd.exe
```

Điểm khác:

| Cơ chế | Mục tiêu chính | Có tự bảo đảm process elevated? |
| --- | --- | --- |
| **Run as administrator** | Yêu cầu elevation qua cơ chế UAC/Windows Shell | Chỉ nếu yêu cầu được cho phép và thực thi thành công |
| `Start-Process -Verb RunAs` | Yêu cầu Windows Shell khởi chạy elevated | Không nếu bị hủy/không đủ thẩm quyền |
| `runas.exe /user:...` | Chạy bằng **tài khoản khác** | **Không**; khác identity chưa chắc elevated |
| `Start-Process -Credential` | Chạy dưới credentials khác khi nền tảng hỗ trợ | **Không tương đương** `-Verb RunAs` |

Đổi identity có thể kéo theo **profile, HKCU, ổ mạng, file permissions và environment khác**. Ngược lại, elevation với cùng tài khoản thường vẫn là identity đó, nhưng token và khả năng truy cập khác.

Không sử dụng `runas` hoặc `-Credential` như phương án “vượt UAC”. Với môi trường doanh nghiệp, phải tuân thủ chính sách phân quyền và quy trình cấp phép tương ứng.

## 18. `Start-Process -Verb RunAs` có thể bị hủy hoặc thất bại

Một người dùng có thể chọn **No/Cancel** ở UAC prompt; hệ thống cũng có thể chặn theo policy. Đừng lập trình tiếp như thể đã tạo process elevated.

Ví dụ xử lý lỗi khi yêu cầu khởi chạy ứng dụng đã biết:

```powershell
try {
    Start-Process -FilePath 'powershell.exe' -Verb RunAs -ArgumentList '-NoProfile' -ErrorAction Stop
    Write-Output 'Yêu cầu khởi chạy process đã được thực hiện.'
}
catch {
    Write-Warning ('Không thể mở process elevated: {0}' -f $_.Exception.Message)
}
```

Thông báo trên chỉ nói lời gọi `Start-Process` không báo lỗi ở bước tạo process; nó **không chứng nhận** một script quản trị bên trong đã hoàn tất. Nếu workflow cần kết quả, phải có cơ chế **đợi process, thu exit code hoặc trao đổi output có kiểm soát**.

Không dùng `catch` để tự động đổi sang phương án không được ủy quyền hoặc bỏ qua prompt. Khi bị từ chối, hãy báo lỗi rõ và dừng tác vụ đòi elevation.

## 19. Windows Terminal: phân biệt cửa sổ/tab và shell bên trong

**Windows Terminal** là ứng dụng giao diện có thể mở nhiều profile như CMD, Windows PowerShell, PowerShell 7+ hoặc WSL. Điều quan trọng để kiểm tra quyền là **security context của process thực hiện lệnh**.

Đừng dựa vào:

- Tên tab có chữ `Administrator` do người dùng tự đặt.
- Màu prompt hoặc icon terminal.
- Việc Windows Terminal đã từng mở một tab elevated trước đó.
- Một biến `ADMIN=1` trong shell.

Thay vào đó, trong **chính tab đang thực thi**, kiểm tra `whoami /groups` hoặc API `WindowsPrincipal` thích hợp.

Khi Windows Terminal được mở elevated qua cơ chế hợp lệ, những shell con tạo từ nó **có thể kế thừa token tương ứng**. Nhưng profile cấu hình, cách tạo tab/instance và chính sách có thể ảnh hưởng kết quả; hãy xác minh **từng phiên** thay vì mặc định mọi tab đều High integrity.

## 20. CMD và PowerShell elevated là các process khác với process gọi

Một process thường không thể **tự chỉnh access token của chính nó** thành full administrator token chỉ bằng cách chạy `setlocal`, `export` hay một lệnh gán biến.

Khi bạn khởi chạy một process elevated từ PowerShell thường:

```text
PowerShell thường (process A)
    token: filtered / medium (điển hình)
    PATH, CWD, biến local riêng
         |
         +-- yêu cầu Windows Shell / UAC
                    |
                    +-- PowerShell elevated (process B)
                        token: elevated / high (nếu được phép)
                        environment/CWD của B do launcher thiết lập
```

Process B không thể gửi ngược một thay đổi `$env:VAR = 'new'` để **tự sửa environment block của A**. Nếu muốn trả kết quả, dùng IPC, file output đã bảo vệ, stdout được thu theo phương thức hỗ trợ, hoặc hợp đồng process/job khác.

Giả định “A là parent của B nên B sửa được biến của A” là sai đối với mô hình environment process thông thường. **Elevation và truyền dữ liệu giữa process là hai bài toán riêng**.

## 21. `PATH` và profile có thể khác giữa phiên thường và elevated

Chạy `where.exe mytool` ở CMD thường hoặc `Get-Command mytool` ở PowerShell thường có thể tìm thấy executable; nhưng khi chạy elevated lại không tìm thấy. Điều này không nhất thiết là lỗi của UAC.

Nguyên nhân có thể gồm:

1. Phiên elevated được mở bằng **tài khoản khác**, kéo theo User environment/profile khác.
2. Launcher dùng một **environment snapshot** khác hoặc được mở trước/sau khi `PATH` được cập nhật.
3. Startup/profile của shell thêm hoặc sửa `PATH` trong một phiên nhưng không ở phiên khác.
4. CWD khác; lệnh được gọi bằng đường dẫn tương đối.
5. Có nhiều phiên bản tool trùng tên; **thứ tự `PATH`** quyết định executable được tìm thấy.

Trong PowerShell, dùng câu lệnh **chỉ đọc**:

```powershell
[pscustomobject]@{
    User       = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    Executable = (Get-Process -Id $PID).Path
    Cwd        = (Get-Location).Path
}

Get-Command -Name 'mytool' -ErrorAction SilentlyContinue |
    Select-Object Name, Source, CommandType
```

`mytool` chỉ là tên ví dụ; nếu chương trình chưa có, kết quả rỗng là điều dự kiến. **Không dán cả `PATH` hoặc môi trường thật vào log công khai** khi có thông tin cấu hình nội bộ.

Nếu tool không được tìm thấy, hãy kiểm tra **đường dẫn tuyệt đối và executable đáng tin cậy**, không thêm mọi thư mục vào Machine Path một cách tùy tiện. **Elevation không sửa `PATH` tự động**.

## 22. Working directory và file tương đối sau khi elevation

Giả sử script đọc:

```powershell
Get-Content -LiteralPath '.\settings.json'
```

Ký hiệu `.\settings.json` được giải theo **current working directory của process thực thi**, không phải theo vị trí file script. Nếu ứng dụng elevated khởi chạy ở CWD khác, script có thể báo **file not found** dù quyền đọc đã đủ.

Trong PowerShell script, để truy cập tài nguyên cạnh chính file `.ps1`, thường dùng `$PSScriptRoot`:

```powershell
# Chỉ đọc, khi file settings.json thực sự tồn tại.
$configPath = Join-Path $PSScriptRoot 'settings.json'
if (-not (Test-Path -LiteralPath $configPath)) {
    throw "Không tìm thấy cấu hình: $configPath"
}
Get-Content -LiteralPath $configPath -ErrorAction Stop
```

`$PSScriptRoot` có ý nghĩa phù hợp khi code chạy trong ngữ cảnh script/module. Trong terminal tương tác, biến này có thể rỗng, nên cần xác minh ngữ cảnh trước khi sao chép.

Khi tạo process mới, có thể đặt `-WorkingDirectory` một cách **tường minh và đáng tin**, nhưng đừng cho rằng tham số đó đồng nghĩa với quyền truy cập thư mục.

## 23. Elevation không sửa Execution Policy hoặc lỗi parser PowerShell

Ba lỗi sau khác nhau:

| Lỗi | Ví dụ triệu chứng | Hướng chẩn đoán |
| --- | --- | --- |
| **UAC/quyền truy cập** | `Access is denied` khi thay đổi tài nguyên quản trị | Token, ACL, integrity, policy |
| **PowerShell Execution Policy** | Một `.ps1` bị chặn theo execution policy/signature | Policy đang hiệu lực, nguồn file, chữ ký và quy định tổ chức |
| **Lỗi cú pháp/quoting** | Parser báo thiếu dấu nháy hoặc tên lệnh không tồn tại | Cú pháp PowerShell, argv, đường dẫn, `PATH` |

Mở PowerShell bằng `Run as administrator` **không tự có nghĩa** một `.ps1` bị chặn sẽ hợp lệ để chạy. Execution Policy cũng không phải một ranh giới bảo mật tương đương ACL hoặc UAC; không dùng nó để thay thế kiểm soát quyền.

Để **đọc** chính sách thực tế:

```powershell
Get-ExecutionPolicy -List
```

Lệnh trên chỉ quan sát. Không khuyến nghị sửa policy toàn máy, bỏ kiểm tra chữ ký hoặc tắt UAC chỉ để chạy một file chưa xác thực. Khi policy đến từ Group Policy, hãy làm việc qua quy trình quản trị của tổ chức.

## 24. Manifest của ứng dụng có thể yêu cầu mức quyền khi khởi chạy

Ứng dụng Windows có thể mang **application manifest** chỉ định `requestedExecutionLevel`. Những lựa chọn quen thuộc:

| Mức trong manifest | Ý nghĩa tổng quan |
| --- | --- |
| `asInvoker` | Chạy với mức token phù hợp với tiến trình khởi chạy, không chủ động yêu cầu elevation bằng manifest |
| `highestAvailable` | Yêu cầu mức cao nhất có sẵn theo identity và policy; không phải standard user tự được full administrator |
| `requireAdministrator` | Yêu cầu elevated administrator token để khởi chạy; Windows có thể yêu cầu consent/credentials hoặc từ chối |

Một ứng dụng `requireAdministrator` có thể gặp UAC prompt ngay khi bạn mở từ Explorer. Đừng gỡ manifest hoặc sửa tùy chọn bằng cách không được ủy quyền để lách hạn chế.

Manifest và elevation cũng ảnh hưởng **khả năng tương thích** với một số cơ chế legacy như UAC file/registry virtualization, vốn có điều kiện rất cụ thể và không được thiết kế để thay thế lưu dữ liệu vào thư mục hợp lệ.

**Thiết kế ứng dụng tốt**: phần giao diện và công việc thường chạy least privilege; chỉ bước thực sự cần thay đổi hệ thống mới yêu cầu quyền cao, với ranh giới dữ liệu và xác nhận rõ.

## 25. UAC file/registry virtualization không phải cơ chế cấp quyền

Windows có những khả năng tương thích cho **một số ứng dụng legacy** chưa nhận thức UAC, nhất là ứng dụng 32-bit tương tác và đáp ứng điều kiện tương ứng, bằng cách chuyển hướng một số thao tác ghi vào khu vực riêng của người dùng.

Điều này có thể khiến một chương trình cũ dường như “ghi được” trong đường dẫn bảo vệ nhưng thực tế dữ liệu nằm tại vị trí được virtualize. **Không áp dụng nguyên suy đoán này** cho mọi ứng dụng 64-bit, executable có manifest, Windows Service, process elevated hoặc mọi nhánh registry.

Vì vậy, nếu file cấu hình “biến mất” giữa ứng dụng cũ và ứng dụng mới, hãy kiểm tra **đường dẫn lưu thực, identity và cơ chế compatibility** thay vì lập tức cấp quyền quản trị cho cả ứng dụng.

Virtualization không phải sandbox bảo vệ dữ liệu hoặc phương án thay thế thiết kế lưu file đúng chỗ. Ứng dụng mới nên lưu dữ liệu cá nhân tại vị trí User có quyền và chỉ lưu thay đổi hệ thống vào nơi dành cho quản trị.

## 26. Task Scheduler và tùy chọn **Run with highest privileges**

Windows Task Scheduler có thể chạy một tác vụ dưới **security context đã được cấu hình**. Tùy chọn **Run with highest privileges** yêu cầu task chạy với mức đặc quyền cao nhất phù hợp cho tài khoản/quyền và policy áp dụng.

**Đừng hiểu tùy chọn này là cấp quyền administrator cho bất kỳ standard user nào.** Nó không tự biến tài khoản không đủ thẩm quyền thành tài khoản quản trị, cũng không đảm bảo job thành công khi ACL hoặc policy ngăn cản.

Một task có thể khác phiên terminal ở:

- **User/account thực tế** được dùng khi đăng ký task.
- **Logon type** và khả năng truy cập tài nguyên mạng.
- **Working directory** (nhiều tác vụ lỗi vì dùng đường dẫn tương đối).
- **Environment, PATH, profile** và thời điểm khởi chạy.
- **Session tương tác**: task có thể chạy khi không có desktop để hiện UAC prompt.
- **Mức token** theo tùy chọn và quyền đã được ủy quyền của task.

Nếu tác vụ tự động thực sự cần quyền quản trị, nên **cấp quyền/configure task trước** bởi người quản trị có thẩm quyền, không tự động thử nhấn UAC prompt từ một job không tương tác.

## 27. Windows Service không phải CMD “Run as administrator”

Windows Service được Service Control Manager khởi chạy theo account cấu hình, ví dụ `LocalSystem`, `NetworkService`, `LocalService`, tài khoản người dùng hoặc tài khoản dịch vụ được quản lý.

Những danh tính này có **mô hình token, quyền hệ thống, tài nguyên mạng và profile riêng**. Một dịch vụ chạy dưới `LocalSystem` không nên được coi là “cửa sổ PowerShell elevated của người dùng đang đăng nhập”.

Các ràng buộc điển hình:

1. Service không có desktop tương tác thông thường để người dùng phê duyệt một UAC prompt.
2. Registry `HKEY_CURRENT_USER` trỏ vào **ngữ cảnh user của process**, không nhất thiết là người đang đăng nhập trước màn hình.
3. Ổ đĩa đã map (`Z:`…) trong phiên desktop thường **không đảm bảo hiện diện** trong phiên service.
4. CWD có thể khác thư mục cài executable.
5. Service có thể cần **ACL tối thiểu** trên log, config và data directory thay vì chạy với toàn quyền máy.

Tác vụ có thể chạy từ CMD elevated nhưng thất bại trong service vì **khác account, logon/session, environment hoặc ACL**. Đừng kết luận service “thiếu UAC” chỉ bằng sự khác nhau đó.

## 28. Runner CI hoặc build agent chạy dưới token của nó

Một agent CI trên Windows có thể hoạt động như **Windows Service**, scheduled task hoặc process tương tác. Vì vậy workflow cần ghi rõ:

```text
agent identity
token / nhóm / integrity phù hợp
working directory
process environment
tool executable và version
filesystem/network access
exit status contract
```

Nếu một job build chỉ cần ghi vào workspace, cấu hình **ACL workspace** và credentials của agent sao cho đúng quyền thường là lựa chọn tốt hơn chạy **toàn bộ agent elevated**.

Nếu bước cài driver/service cần administrator, hãy đặt vào **giai đoạn triển khai đã được ủy quyền** hoặc runner quản trị riêng, phân tách khỏi bước xử lý mã nguồn không tin cậy.

**Không chờ UAC prompt trong CI không có người tương tác.** Một cửa sổ bật lên không thể được xác nhận đúng cách có thể khiến job treo; script phải fail rõ ràng hoặc được chạy từ security context đã chuẩn bị hợp pháp.

## 29. UAC và quản trị máy Windows từ xa

Khi dùng SSH, PowerShell Remoting/WinRM hoặc công cụ quản trị từ xa, bạn **không nên sao chép nguyên giả định của terminal tương tác**:

- Có thể không có UAC prompt hiện lên ở máy/desktop của người dùng.
- Token được cấp theo **kiểu đăng nhập từ xa**, credentials và policy.
- Các tài khoản local administrator có thể chịu **remote UAC token filtering/restrictions** trong một số kịch bản quản trị từ xa.
- Domain account, group policy, quyền truy cập endpoint và cấu hình remoting có thể khác.
- Khả năng truy cập tiếp một tài nguyên mạng thứ ba có thể bị hạn chế bởi **delegation/second-hop**; đây không tự đồng nghĩa “chưa elevated”.

Do đó, lệnh chạy được khi bạn ngồi tại máy và chọn **Run as administrator** chưa chắc chạy được nguyên xi qua remoting.

**Không sửa cơ chế remote token filtering hay chính sách UAC chỉ để loại bỏ một triệu chứng** khi chưa có đánh giá bảo mật. Hãy kiểm tra quyền endpoint, nhóm được ủy quyền và cơ chế remote management được tổ chức phê duyệt.

## 30. Ổ mạng được map và UNC path khi elevated

Ví dụ một user nhìn thấy ổ `Z:` trong Explorer, nhưng PowerShell elevated hoặc scheduled task lại báo không tồn tại:

```powershell
# Chỉ đọc; ổ Z: có thể không tồn tại trên máy học.
Get-PSDrive -Name Z -ErrorAction SilentlyContinue
```

Ổ mạng map có thể gắn với **logon/session/security context** cụ thể. Những process chạy ở context khác **không luôn có cùng drive mappings**, kể cả khi account nhìn trên màn hình giống nhau.

Với tài nguyên SMB, khi được phép truy cập, đường dẫn UNC `\\server\share\folder` thường diễn đạt rõ tài nguyên mạng hơn chữ cái drive được gán riêng cho mỗi session. Tuy nhiên UNC **không tự cấp quyền mạng**: vẫn cần credentials, share ACL, filesystem ACL và network connectivity.

Không nên sửa registry để ép mọi elevated process nhìn thấy mappings chỉ vì một script khó dùng đường dẫn. Hãy thiết kế job sử dụng **đường dẫn và credentials phù hợp với context thực tế**, đồng thời không ghi password vào command line hay file batch.

## 31. Administrator trên máy A không đồng nghĩa administrator trên máy B

UAC/elevation xảy ra trong **ngữ cảnh của một máy và một token cụ thể**. Một process có quyền administrator cục bộ trên laptop của bạn **không tự nhận** quyền quản trị trên server hoặc database.

Khi truy cập SMB hoặc API từ xa, server kiểm tra danh tính/chứng thực được cung cấp và ACL/policy của **server**, không chấp nhận vô điều kiện vì client đang High integrity.

Một lỗi `Access is denied` khi ghi vào share có thể liên quan:

- Share permissions.
- NTFS DACL trên server.
- Credentials/token dùng qua mạng.
- Chính sách endpoint, group membership hoặc network logon restrictions.
- Thư mục/file bị khóa hay lỗi path/network khác.

**Đừng trộn “elevation local” với “authorization remote”.** Trong phần chẩn đoán, ghi rõ **máy nào ra quyết định**, account nào được xác thực và thao tác nào bị từ chối.

## 32. WSL `sudo` là quyền Linux, không phải Windows UAC elevation

Trong Windows Subsystem for Linux (WSL), shell Linux có người dùng, UID/GID và cơ chế `sudo` riêng:

```bash
# Chỉ đọc thông tin người dùng Linux trong WSL.
id
id -u
```

`sudo` (khi được cấu hình và ủy quyền) thường yêu cầu tăng quyền **trong môi trường Linux**. Nó **không phải** lệnh tương đương `Run as administrator` để chuyển access token Windows sang elevated.

Tương tự, việc mở Windows Terminal elevated không nên khiến bạn suy ra mọi process bên trong WSL đều chạy với UID 0. Có ranh giới giữa filesystem Linux, đường dẫn mounted Windows, danh tính Windows và permission checks của hai hệ thống.

Khi gọi một executable Windows từ WSL, cần xác định **process và security context Windows thực** của executable ấy. Đừng dùng `sudo` hay `chmod` như cách sửa một lỗi ACL Windows chưa được phân tích.

## 33. “Access is denied” không tự có nghĩa “cần chạy administrator”

Một lỗi truy cập có thể là kết quả của:

| Nhóm nguyên nhân | Ví dụ | Kiểm tra phù hợp |
| --- | --- | --- |
| **DACL/ACL** | User không có quyền ghi thư mục | `icacls` chỉ đọc, kiểm account |
| **UAC filtered token** | Thao tác quản trị hợp lệ cần full token | Kiểm token và policy, xin elevation đúng quy trình |
| **MIC/integrity** | Process thấp integrity muốn ghi vào đối tượng cao hơn | Xem integrity labels/token |
| **Sharing/lock** | Tệp đang mở theo chế độ từ chối chia sẻ | Kiểm process giữ file, không mặc định tăng quyền |
| **Policy và bảo vệ hệ thống** | Thư mục bị cơ chế bảo vệ chuyên biệt chặn | Đọc policy/log sự kiện phù hợp |
| **Identity sai** | Task chạy account khác | Đo `whoami` trong đúng process |
| **Network authorization** | Share cho phép đọc nhưng cấm ghi | Share ACL, NTFS ACL, remote credentials |
| **Đường dẫn hoặc định dạng** | Path tương đối, dấu nháy thiếu | In path đã tính **không nhạy cảm**, kiểm CWD |

Khi sửa lỗi, bắt đầu từ **đúng thao tác và tài nguyên bị từ chối**. Không chạy nguyên một pipeline với quyền quản trị chỉ để tránh phân tích đường dẫn sai.

## 34. Per-user installation giúp tránh yêu cầu UAC không cần thiết

Một số công cụ hỗ trợ cài đặt **chỉ trong phạm vi user**, ví dụ thư mục nằm dưới profile người dùng, thay vì thay đổi `Program Files` hoặc HKLM.

Mô hình lựa chọn:

- **Dùng cho một tài khoản:** cài vào nơi user được phép, cập nhật **User Path** nếu cần và được cho phép.
- **Dùng cho toàn máy:** cài thông qua trình cài đặt đã tin cậy, thao tác quản trị được ủy quyền và có khả năng rollback.
- **Dùng trong CI:** chuẩn bị sẵn toolchain trên runner, package cache hoặc môi trường/container được quản lý, không tự ý nâng quyền giữa job.

**Không tự đổi ACL của `C:\Program Files` hoặc `C:\Windows` cho Everyone** để người dùng thường ghi được. Giảm bảo vệ thư mục hệ thống có thể tạo nguy cơ thay executable dùng bởi các process quyền cao.

Ngược lại, khi cài per-user, cần kiểm soát `PATH` và nguồn binary: một process elevated được khởi chạy theo cấu hình không rõ ràng có thể vô tình ưu tiên executable từ thư mục writable bởi user thường.

## 35. `PATH` và thư mục writable có nguy cơ trong phiên elevated

Khi process có quyền cao tìm chương trình theo **tên trần**, ví dụ:

```powershell
# Chỉ minh họa cú pháp gọi; KHÔNG chạy khi chưa biết executable.
# & 'my-helper.exe'
```

thứ tự tìm lệnh có thể dẫn tới một binary ở vị trí ngoài ý định. Nếu thư mục ưu tiên là nơi tài khoản ít quyền có thể ghi file, rủi ro tăng lên đáng kể khi process elevated thực thi mã từ đó.

Thực hành an toàn:

1. Dùng **đường dẫn tuyệt đối** tới executable đã xác minh khi làm thao tác quản trị.
2. Kiểm chữ ký/nguồn cung cấp, version và hash theo quy trình doanh nghiệp khi cần.
3. Không lấy `PATH` hoặc working directory từ đầu vào không tin cậy rồi dùng để gọi công cụ elevated.
4. Không tự động tin một alias/function/script chỉ vì `Get-Command` tìm được tên quen thuộc.
5. Chỉ cho phép những thư mục cần thiết có mặt trong environment của process quản trị.

Với PowerShell, `Get-Command -All <tên>` có thể giúp quan sát những kết quả trùng tên; không coi output là chứng nhận tính an toàn.

## 36. Credential, secret và password không phải dữ liệu để nhúng vào batch

Không đặt credentials quản trị cố định trong:

```bat
rem KHÔNG dùng:
rem set "ADMIN_PASSWORD=plain-text-secret"
rem some-tool.exe --password plain-text-secret
```

Environment variables, command line và log **không phải kho bí mật được bảo đảm an toàn**. Chúng có thể bị process con kế thừa, được ghi trong trace, bị lộ qua logs hoặc bị truy cập bởi chủ thể có quyền thích hợp.

Nếu cần thao tác dưới identity quản trị khác, hãy dùng **Windows credential prompt, cơ chế identity/service account được quản trị hoặc secret manager** theo chính sách. Không ép người dùng gửi mật khẩu qua chat hoặc nhập vào script không rõ nguồn.

**UAC prompt không phải API truyền password cho automation.** Task không tương tác phải được chuẩn bị trước với identity/quyền được ủy quyền, thay vì cố đọc/phản hồi UI prompt.

## 37. Thực thi script quyền cao cần kiểm soát nguồn mã và input

Trước khi chạy một `.cmd`, `.ps1` hoặc executable elevated:

- Xác minh **nguồn, chữ ký/hash hoặc quy trình kiểm duyệt** phù hợp.
- Đọc **những thao tác ghi/xóa/registry/service/network** mà code sẽ thực hiện.
- Kiểm file cấu hình, plugin và module import có được lấy từ **thư mục user-writable** không.
- Không dùng `Invoke-Expression` để chạy chuỗi từ input, log hoặc file chưa tin cậy.
- Với CMD, tránh ghép dữ liệu vào chuỗi `cmd /c` chứa `&`, `|`, `>`, `<`, `%` hoặc dấu nháy.
- Tách dữ liệu và code; dùng tham số typed, argument vector hoặc file config có schema khi công cụ hỗ trợ.

**Elevation làm tăng hậu quả của lỗi injection**. Những cách nối chuỗi lệnh vốn đã nguy hiểm trong process thường có thể phá hỏng cấu hình máy nếu được chạy elevated.

Nhiều công cụ có `-WhatIf` hoặc `--dry-run`; chỉ sử dụng sau khi **xác minh chúng thật sự chặn side effects** của code/công cụ cụ thể. Không giả định một biến `DRY_RUN=1` tự bảo vệ mọi lệnh.

## 38. Mô hình least privilege cho công việc tự động hóa

Một workflow có thể chia thành ba giai đoạn:

```mermaid
flowchart LR
    A["Không elevated: đọc input, parse, validate"] --> B["Xem trước kế hoạch thao tác"]
    B --> C{"Có bước thật sự cần quyền quản trị?"}
    C -->|Không| D["Thực hiện bằng quyền thường"]
    C -->|Có| E["Người có thẩm quyền phê duyệt / job đã được ủy quyền"]
    E --> F["Thực hiện bước tối thiểu với token phù hợp"]
    F --> G["Ghi kết quả và exit code, không lộ secrets"]
```

Ví dụ: một ứng dụng cần cập nhật một service. Phần đọc config, xác thực JSON và tính toán kế hoạch **không nhất thiết cần elevated**. Chỉ bước tương tác với Service Control Manager để thay đổi service theo chính sách mới có thể cần quyền quản trị.

Giới hạn **bề mặt mã chạy elevated** giúp giảm rủi ro từ dữ liệu người dùng, plugin tùy ý, dependency chưa kiểm tra và lỗi shell quoting.

**Least privilege không có nghĩa cố ép quyền ở mọi trường hợp.** Nếu task thật sự cần administrator, phải yêu cầu **đúng quyền, đúng thời điểm, đúng người phê duyệt**; không che giấu yêu cầu hoặc âm thầm mở rộng ACL.

## 39. Exit status và log khi người dùng từ chối elevation

Một script quản trị có thể thất bại vì:

1. Không yêu cầu elevation được do executable/OS không hỗ trợ.
2. Người dùng từ chối UAC prompt.
3. Policy chặn hoặc credentials không hợp lệ.
4. Process elevated mở được nhưng **tác vụ bên trong** thất bại.
5. Process hoàn tất, nhưng caller **không thu lại mã thoát**.

Trong CLI/CI, hãy phân biệt ít nhất:

```text
REQUEST_DENIED: không thể mở process elevated
STARTED: process mới được tạo
TASK_FAILED: process chạy nhưng thao tác thất bại, mã cụ thể
TASK_OK: thao tác hoàn tất theo hợp đồng, mã thành công
```

Đây là **nhãn trạng thái ứng dụng minh họa**, không phải bộ Windows exit codes tiêu chuẩn. Nếu bắt exception từ `Start-Process` hoặc gọi một executable có `ExitCode`, hãy xuất **mã lỗi và thông báo chẩn đoán riêng** theo contract của ứng dụng.

Không viết `echo Success` ngay sau khi mở cửa sổ elevated rồi coi đó là bằng chứng service đã được cấu hình. Cũng không log mật khẩu, token, toàn bộ environment hoặc nội dung file cấu hình nhạy cảm để “chứng minh” nguyên nhân lỗi.

## 40. Case study: tài khoản thuộc Administrators nhưng `Access is denied`

**Bối cảnh:** một kỹ thuật viên dùng tài khoản đã được bổ sung vào `Administrators`. Họ chạy tool quản trị từ CMD thường và nhận lỗi từ chối.

Quy trình chẩn đoán:

1. Trong **chính CMD lỗi**, chạy `whoami /user`, `whoami /groups`, `whoami /priv`.
2. Xác định token có thể bị UAC filter và integrity level hiện hành.
3. Kiểm tài nguyên/tool có **thực sự yêu cầu elevated** hay chỉ đòi ACL khác.
4. Nếu công việc thuộc thẩm quyền, yêu cầu mở process elevated qua giao diện Windows, xem UAC prompt và xác nhận có chủ đích.
5. So sánh token ở hai process, không dùng tên account làm kết luận.
6. Chạy thao tác thật **chỉ khi đã xác minh phạm vi thay đổi**.

**Giải thích:** thành viên Administrators không đồng nghĩa mọi process đều dùng full token. Nhưng nếu sau elevation tool vẫn báo lỗi, **đừng kết luận “cần thêm quyền admin” lần nữa**; có thể lỗi là DACL, path, policy hoặc khả năng truy cập service.

## 41. Case study: PowerShell elevated vẫn không ghi được lên SMB share

**Bối cảnh:** PowerShell elevated trên máy A không ghi được vào `\\fileserver\team\reports`. Người dùng cho rằng “admin trên A phải ghi được mọi nơi”.

Thực tế, máy chủ `fileserver` kiểm soát authorization theo **security context đăng nhập qua mạng**, share permissions, NTFS permissions và policy riêng.

Thứ tự kiểm tra:

1. Xác định tài khoản dùng để truy cập share, không chỉ account của shell trên máy A.
2. Kiểm kết nối, DNS, đường dẫn UNC và quyền chia sẻ bằng công cụ được phê duyệt.
3. Kiểm share ACL và NTFS ACL ở phía server thông qua người có thẩm quyền.
4. Phân biệt lỗi network, file lock, file path và access denied.
5. Tránh tự cấp quyền rộng cho `Everyone` hoặc tắt remote restrictions.

**Kết luận:** elevated local process không biến một account thành administrator của server từ xa; quyền phải được cấp tại nơi tài nguyên được bảo vệ.

## 42. Case study: sau khi mở PowerShell elevated, CLI biến mất khỏi `PATH`

**Bối cảnh:** trong PowerShell thường, `Get-Command tool` trả đường dẫn. Trong PowerShell elevated, lệnh không được tìm thấy.

Đường chẩn đoán:

```powershell
# Chỉ đọc; 'tool' là tên minh họa.
Get-Command -Name tool -All -ErrorAction SilentlyContinue |
    Select-Object Name, Source, CommandType

[Security.Principal.WindowsIdentity]::GetCurrent().Name
(Get-Location).Path
```

Xác định process elevated có dùng **tài khoản khác, phiên bản shell khác, profile khác, PATH snapshot khác** hoặc CWD khác không. Sau đó tìm đúng executable bằng **đường dẫn tuyệt đối đã xác minh**, thay vì lập tức sửa `PATH` hệ thống.

Đặc biệt, không tự chép `PATH` từ phiên thường sang elevated rồi thực thi mọi tên tool: PATH thường có thể chứa thư mục writable bởi user không có quyền quản trị, làm tăng rủi ro chọn nhầm executable.

## 43. Case study: CI thất bại ở bước cài tool nhưng chạy tay thì được

**Bối cảnh:** một installer chạy được khi kỹ thuật viên chọn Run as administrator, nhưng thất bại trong Windows CI runner không tương tác.

Nguyên nhân khả dĩ:

- Agent đang chạy dưới standard/service account, không có token đủ quyền.
- Runner không có desktop tương tác để xác nhận UAC prompt.
- Installer yêu cầu thay HKLM, Program Files hoặc service.
- Môi trường, PATH, CWD hoặc permission của runner khác terminal kỹ thuật viên.

**Thiết kế phù hợp:** chuẩn bị runner image/VM theo quy trình có quản trị, tách giai đoạn cài đặt có quyền cao khỏi build thường; hoặc dùng per-user toolchain nếu chức năng cho phép.

Không tự động gửi tổ hợp phím để chấp thuận UAC, không lưu admin password trong CI script và không thay UAC policy toàn máy chỉ để job pass. CI nên báo **thiếu quyền/không đủ cấu hình** với exit code rõ nếu runner chưa được chuẩn bị đúng.

## 44. Case study: Task Scheduler “Run with highest privileges” nhưng file config không thấy

**Bối cảnh:** tác vụ đã được cấu hình với tùy chọn highest privileges, nhưng một script đọc `.\config.json` báo thiếu file.

Tùy chọn highest privileges không đồng nghĩa CWD đúng thư mục script. Cần kiểm:

1. **Account** task đang chạy và quyền đọc file.
2. **Start in / Working directory** của task; file tương đối đang được giải từ đâu.
3. **Đường dẫn tuyệt đối** tới script/config.
4. `$PSScriptRoot` trong `.ps1` hoặc `%~dp0` trong `.cmd` để lấy thư mục script (đúng ngữ cảnh).
5. Environment, drive mapping và logon session của task.

Đừng dùng việc task chạy elevated để che lỗi “không tìm thấy config”. Cần phân biệt **path resolution** với **file authorization**.

## 45. Case study: `runas.exe` đổi danh tính nhưng không có UAC elevation mong muốn

**Bối cảnh:** người dùng cố gọi `runas /user:...` để mở CMD bằng tài khoản quản trị khác, rồi thấy một thao tác vẫn không có quyền như kỳ vọng.

`runas.exe` xử lý **đăng nhập/chạy dưới danh tính khác**; kết quả elevation **không được bảo đảm chỉ bởi việc đổi tài khoản**. Cần kiểm token của chính process mới và chính sách UAC/loại logon được dùng.

Đồng thời, account mới có thể có:

- `USERPROFILE` và `HKEY_CURRENT_USER` khác.
- Network credentials và drive mappings khác.
- `PATH` User khác, file cấu hình hoặc PowerShell profile khác.
- ACL truy cập tài nguyên khác.

Nếu nhu cầu là nâng quyền **cùng account**, dùng cơ chế elevation được Windows hỗ trợ với người có thẩm quyền. Nếu nhu cầu là **account khác**, hãy coi đó là thay đổi identity cần xác thực và kiểm quyền riêng, không phải cách tắt UAC.

## 46. Case study: yêu cầu administrator chỉ để ghi log vào Program Files

**Bối cảnh:** một ứng dụng đặt log cạnh executable trong `C:\Program Files\Vendor\App`, nên mọi lần chạy đều đòi elevation.

Giải pháp kiến trúc thường tốt hơn:

1. Phân biệt executable/config cài toàn máy với **dữ liệu thay đổi trong runtime**.
2. Dữ liệu chỉ phục vụ user: chọn thư mục user được phép, chẳng hạn vị trí ứng dụng dưới `%LOCALAPPDATA%` khi phù hợp.
3. Dữ liệu dùng chung: chọn khu vực dữ liệu dùng chung được quản trị như `ProgramData`, cấp **ACL đúng nhóm và thao tác cần thiết** theo chính sách, không mở toàn thư mục hệ thống cho mọi người.
4. Chỉ trình cài đặt/cập nhật thành phần dùng chung mới yêu cầu administrator khi cần.
5. Kiểm migration và rollback; không để executable quyền cao đọc plugin từ thư mục writable bởi untrusted user.

Ví dụ này cho thấy **đúng chỗ lưu dữ liệu và đúng ACL** thường giải quyết vấn đề tốt hơn ép mọi process làm việc thường ngày chạy elevated.

## 47. Checklist chẩn đoán “cần quyền administrator” một cách an toàn

Khi một script hoặc command báo cần quyền cao, đi theo thứ tự:

1. **Mô tả thao tác:** chương trình cần **đọc hay ghi**, đối tượng nào (file, registry, service, network share)?
2. **Xác định interpreter:** CMD, Windows PowerShell 5.1, PowerShell 7+, Windows Terminal profile hay WSL?
3. **Xác định đúng process đang lỗi:** không lấy kết quả `whoami` trong tab khác làm đại diện.
4. **Đọc identity:** `whoami /user` hoặc WindowsIdentity trong chính process.
5. **Đọc token:** `whoami /groups`, `whoami /priv`; phân biệt nhóm enabled/deny-only, integrity và privileges.
6. **Xác định account:** standard user hay administrator ở Admin Approval Mode, account local/domain hay service account?
7. **Kiểm path/quoting:** đường dẫn tuyệt đối, CWD, `$PSScriptRoot` hoặc `%~dp0`, ký tự đặc biệt và file thực sự có tồn tại không?
8. **Kiểm ACL tài nguyên:** DACL, share permissions, integrity/policy, file lock; không xem High integrity là lời giải chung.
9. **Kiểm command lookup:** `PATH`, executable trùng tên, module/profile và thư mục writable có nguy cơ không?
10. **Xác định hành động cần nâng quyền:** có thể chuyển sang thư mục user hoặc thay ACL tối thiểu được ủy quyền không?
11. **Nếu thật sự cần elevation:** xác minh executable, mục đích, quyền cho phép và yêu cầu đúng cơ chế UAC.
12. **Không tự bypass:** khi prompt bị hủy, policy chặn hoặc account không đủ quyền, báo lý do và dừng.
13. **Kiểm process sau khi mở:** đọc token mới; không giả định status dựa vào title của cửa sổ.
14. **Kiểm môi trường sau elevation:** identity, CWD, User Path, tool version, network credentials và drive mappings.
15. **Kiểm side effects và exit code:** phân biệt process khởi chạy thành công với công việc hoàn tất.
16. **Giữ log tối thiểu:** không in credentials, secrets, toàn bộ environment, token dumps hoặc thông tin domain ra nơi công khai.
17. **Chốt rollback:** nếu đã thay đổi hệ thống, phải có kế hoạch khôi phục cụ thể trước lúc thao tác.

Trong hầu hết bài thực hành, chỉ cần **quan sát token và phân tích tình huống**; không cần thực hiện thao tác ghi vào HKLM, cài service, đổi ACL hệ thống hay tự kích hoạt quyền cao.

## 48. Bài tập thực hành

Các bài dưới đây dùng ví dụ **chỉ đọc hoặc lý thuyết**. Chỉ thử mở process elevated nếu bạn **sở hữu máy thử nghiệm hoặc có quyền quản trị được ủy quyền**, và luôn đọc UAC prompt trước khi chấp thuận.

**Bài 1 — Ba khái niệm.** Phân biệt identity, membership trong `Administrators` và token của tiến trình. Vì sao một tài khoản thuộc Administrators vẫn có thể chạy một CMD không elevated?

**Bài 2 — UAC.** Mô tả mục tiêu của User Account Control. UAC có phải antivirus, sandbox hoặc cơ chế thay thế ACL không?

**Bài 3 — Consent/credential.** Giải thích sự khác nhau giữa consent prompt của một admin trong Admin Approval Mode và credential prompt đối với standard user. Những chính sách nào có thể khiến giao diện thực tế khác ví dụ?

**Bài 4 — Token.** Nêu vai trò của user SID, group SID, privileges và integrity level. Điều nào trực tiếp thay thế được việc kiểm DACL?

**Bài 5 — `whoami`.** Chạy `whoami`, `whoami /user` và `whoami /groups` ở một CMD **quyền thường**. Ghi lại ý nghĩa các trường cần thiết nhưng không đưa thông tin domain/SID thật lên hệ thống công khai.

**Bài 6 — Privileges.** Quan sát `whoami /priv` và phân biệt privilege **không có**, **có nhưng disabled**, và **enabled**. Vì sao disabled không có nghĩa privilege không được gán?

**Bài 7 — Integrity.** Giải thích Medium, High và System integrity. Vì sao High integrity không bảo đảm một ứng dụng sẽ sửa được mọi tệp?

**Bài 8 — PowerShell check.** Viết đoạn chỉ đọc dùng `WindowsIdentity.GetCurrent()` và `WindowsPrincipal.IsInRole(Administrator)`. Boolean ấy **có thể** cho biết điều gì và không thể bảo đảm điều gì?

**Bài 9 — Tài khoản và process.** Nếu phiên thường/elevated hiển thị cùng tên account nhưng khác group attributes, hãy giải thích bằng mô hình filtered/full token.

**Bài 10 — Mở CMD elevated.** Mô tả thao tác **Run as administrator** bằng giao diện Windows. Vì sao phải đọc prompt và không chấp thuận mọi yêu cầu mặc định?

**Bài 11 — PowerShell elevation.** Giải thích `Start-Process -FilePath 'powershell.exe' -Verb RunAs -ArgumentList '-NoProfile'`. Lệnh ấy có sửa token của PowerShell đang gọi không?

**Bài 12 — Bị hủy UAC.** Viết pseudocode cho bước yêu cầu elevation: nếu người dùng bấm Cancel thì workflow phải trả kết quả gì? Có được tuyên bố tác vụ quản trị đã hoàn tất không?

**Bài 13 — `runas`.** So sánh `runas.exe /user` với `Start-Process -Verb RunAs`. Vì sao đổi identity không tự chứng nhận elevation?

**Bài 14 — Biến giả.** Tại sao `set "IS_ADMIN=true"` trong CMD hoặc `$env:ELEVATED='1'` trong PowerShell không thay được access token?

**Bài 15 — Shell khác nhau.** Giải thích vì sao `sudo` trong WSL không phải thao tác tương đương elevation của Windows process. Dùng `id -u` để quan sát danh tính Linux khi phù hợp.

**Bài 16 — Environment.** Mở hai phiên shell độc lập (không cần elevated) rồi thay một biến environment trong phiên A. Vì sao phiên B không tự đồng bộ? Liên hệ với process elevated được tạo mới.

**Bài 17 — `PATH`.** Một tool xuất hiện trong `Get-Command` của shell thường nhưng không có ở phiên elevated. Hãy liệt kê bốn nguyên nhân hợp lý trước khi sửa User/Machine Path.

**Bài 18 — Đường dẫn tương đối.** Script elevated báo không tìm thấy `.\settings.json`. Viết phiên bản sử dụng `$PSScriptRoot` trong ngữ cảnh file `.ps1` và giải thích khi nào biến đó không dùng được.

**Bài 19 — Execution Policy.** Vì sao lỗi “script execution is disabled” không tự đồng nghĩa UAC? Dùng `Get-ExecutionPolicy -List` để quan sát mà không thay đổi policy.

**Bài 20 — Manifest.** So sánh `asInvoker`, `highestAvailable` và `requireAdministrator`. Một tài khoản standard user có thể tự được full admin chỉ nhờ `highestAvailable` không?

**Bài 21 — Legacy virtualization.** Nêu một tình huống ứng dụng cũ ghi file vào vị trí được virtualize. Vì sao dữ liệu nhìn khác nhau giữa ứng dụng legacy và ứng dụng hiện đại không phải bằng chứng UAC đã cấp quyền ghi thật?

**Bài 22 — Task Scheduler.** Một task đánh dấu **Run with highest privileges** vẫn không đọc được file theo path tương đối. Xác định account, CWD, profile, môi trường và ACL cần kiểm.

**Bài 23 — CI không tương tác.** Một Windows runner muốn cài service nhưng cần UAC consent. Hãy thiết kế hướng xử lý dựa trên pre-provisioning/authorization, **không tự thao tác prompt**.

**Bài 24 — Service account.** Tại sao Windows Service chạy dưới `LocalSystem` khác PowerShell elevated của người dùng? So sánh HKCU, profile, network credentials, CWD và mức tương tác.

**Bài 25 — Mạng.** Một administrator local không ghi được lên `\\server\share`. Phân biệt share permission, NTFS ACL, credentials, remote access và lỗi network.

**Bài 26 — Drive mapping.** Một user thấy ổ `Z:` trong Explorer nhưng scheduled task không thấy. Vì sao UNC path có thể diễn đạt tài nguyên rõ hơn, nhưng không tự cấp quyền?

**Bài 27 — UAC remote.** Giải thích vì sao remote administration có thể nhận token khác interactive local login và tại sao không nên tắt remote token filtering để sửa lỗi.

**Bài 28 — Xác định nguyên nhân lỗi.** Phân loại các tình huống sau thành lỗi quyền, lỗi path hay lỗi runtime: thiếu dấu nháy của CWD, `Access is denied` trên thư mục có DACL hạn chế, module PowerShell không được cài, file bị khóa, `PATH` trỏ sai version executable.

**Bài 29 — Thư mục cài tool.** So sánh công cụ per-user với trình cài toàn máy. Vì sao không nên thêm quyền ghi cho `Everyone` lên Program Files chỉ để tránh UAC prompt?

**Bài 30 — Tấn công qua `PATH`.** Một process elevated dùng tên executable trần trong khi thư mục user-writable nằm đầu `PATH`. Hãy giải thích rủi ro và thiết kế phương án gọi bằng path đáng tin cậy.

**Bài 31 — Secrets.** Giải thích vì sao đặt `ADMIN_PASSWORD` trong biến môi trường hoặc argv không phải cách lưu bí mật an toàn. Đề xuất cơ chế credentials/secret manager phù hợp.

**Bài 32 — Pipeline quyền tối thiểu.** Phân tách một job cập nhật service thành ba bước: đọc/validate config, xem trước thay đổi và thực hiện bước quản trị đã được phê duyệt. Bước nào có thể chạy bằng quyền thường?

**Bài 33 — Trạng thái tác vụ.** Phân biệt process elevated **được tạo**, tác vụ bên trong **thành công**, UAC **bị hủy** và thao tác bị **Access denied** sau khi process đã chạy. Thiết kế status/exit code không nhập nhằng.

**Bài 34 — Case study.** Một ứng dụng đòi quyền cao chỉ để ghi log cạnh executable trong Program Files. Đề xuất chỗ lưu phù hợp với dữ liệu user hoặc dùng chung và ACL tối thiểu.

**Bài 35 — Bảng kiểm tổng hợp.** Xây checklist trước khi chạy script quyền cao trên máy thử: identity/token, nguồn executable, các file/config đầu vào, PATH, CWD, network access, phạm vi sửa, ghi log, lỗi, rollback và người phê duyệt. Chỉ mô tả hoặc mô phỏng; **không cần thay đổi hệ thống thật**.

## 49. Ghi nhớ

- **UAC** giúp giảm các công việc thường ngày chạy với quyền quản trị và đặt quy trình phê duyệt khi elevation cần thiết. **UAC không thay thế ACL, antivirus hoặc việc xác minh mã nguồn.**
- **Account thuộc Administrators không đồng nghĩa mọi process đều elevated.** Trong Admin Approval Mode, process thường có thể dùng filtered token, còn process elevated dùng token phù hợp sau quy trình cho phép.
- **Identity, group membership, enabled group/privileges và integrity level là những khái niệm khác nhau.** Một kiểm tra `IsInRole(Administrator)` không chứng minh mọi thao tác trên máy đều sẽ thành công.
- **`whoami /user`, `/groups` và `/priv` là công cụ quan sát token**, không dùng kết quả của một cửa sổ làm đại diện cho tất cả cửa sổ và task khác.
- **Medium, High và System integrity không phải tên tài khoản**. Access check còn dựa vào DACL, policy, quyền/privilege và cơ chế bảo vệ tài nguyên.
- **Run as administrator và `Start-Process -Verb RunAs` yêu cầu tạo process elevated**, không sửa token của process caller hiện tại; một UAC prompt bị hủy là một kết quả cần xử lý rõ.
- **`runas.exe /user` và `Start-Process -Credential` chủ yếu thay identity**, không tự đồng nghĩa chạy elevated. Đổi identity có thể đổi HKCU, `USERPROFILE`, `PATH` và network credentials.
- **Mở Windows Terminal elevated không chứng nhận mọi tab hoặc executable luôn elevated.** Phải kiểm tra security context ngay trong process đang thực hiện công việc.
- **Thay environment variable không tạo quyền quản trị.** `set "IS_ADMIN=true"`, `$env:ELEVATED='1'`, sửa `PATH` hay dùng `sudo` trong WSL không thể thay Windows administrator token.
- **`PATH`, CWD và profile có thể khác giữa phiên thường và elevated**. Một lỗi “không tìm thấy tool/file” thường cần kiểm command lookup và đường dẫn trước khi kiểm quyền.
- **Execution Policy, UAC, ACL và application manifest là những cơ chế khác nhau**. Elevation không tự khắc phục script syntax, missing dependency hoặc policy block.
- **Task Scheduler, Windows Service và CI runner có identity/token riêng**. Không thiết kế automation không tương tác phụ thuộc vào việc người dùng bấm UAC prompt.
- **Remote permission là chuyện của máy chủ đích**. Administrator trên máy A không mặc nhiên có quyền ghi trên share hoặc quản trị máy B; ổ đĩa mapped cũng có phạm vi logon/session.
- **Ít quyền nhất (least privilege) là nguyên tắc mặc định:** parse input, kiểm schema và lập kế hoạch bằng quyền thường; chỉ bước được ủy quyền cần quản trị mới chạy elevated.
- **Không sửa UAC policy, nới ACL hệ thống hay nhúng admin password vào script** để né lỗi. Ưu tiên đúng account, đúng quyền, executable đáng tin, đường dẫn rõ ràng và cơ chế credentials an toàn.
- **Tách kết quả “mở process” với “tác vụ hoàn tất”**; ghi mã lỗi, chẩn đoán và rollback theo hợp đồng, không công bố thành công chỉ vì không còn UAC prompt.

Nắm vững **UAC và phiên chạy với quyền cao trên Windows** giúp bạn trả lời chính xác bốn câu hỏi trước mỗi lệnh quản trị: **ai đang chạy**, **token hiện tại cho phép điều gì**, **tài nguyên nào đang kiểm tra quyền** và **tác vụ nào thực sự cần elevation**. Khi kết hợp với kiến thức shell, `PATH`, CWD, quoting, environment, stdout/stderr và mã thoát, bạn có thể tạo những script Windows an toàn, dễ kiểm tra, không yêu cầu quyền cao nhiều hơn mức cần thiết.
