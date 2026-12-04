# Execution policy và giới hạn của nó trong mô hình bảo mật

Bạn tải một script `.ps1` để thực hiện công việc quản trị. Khi chạy, PowerShell báo rằng **script không được ký số hoặc bị chặn bởi execution policy**. Một người đề nghị đổi toàn máy sang `Unrestricted`, người khác đề nghị dùng `Bypass`. Cả hai lời khuyên đều bỏ qua câu hỏi quan trọng nhất: **Script đến từ đâu, có đáng tin không, cần chạy với quyền gì và chính sách nào đang được tổ chức áp dụng?**

**Execution policy** là cơ chế an toàn của PowerShell chủ yếu trên **Windows**, giúp kiểm soát các điều kiện để PowerShell tải file cấu hình, module và thực thi **script từ file**. Nó có thể yêu cầu chữ ký số hoặc cảnh báo về file có dấu nguồn gốc Internet. Nhưng nó **không phải sandbox, antivirus, hệ thống ủy quyền hay ranh giới bảo mật ngăn mọi code độc hại**.

Trong chương **PowerShell** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này giải thích chính sách thực thi, phạm vi và thứ tự ưu tiên, nguyên nhân script bị chặn, chữ ký Authenticode, dấu nguồn gốc file, giới hạn của cơ chế và cách chẩn đoán an toàn. Nội dung hỗ trợ mục tiêu làm chủ shell, đường dẫn, quoting, biến môi trường, pipeline, mã thoát, script và các khác biệt giữa Bash, PowerShell để tự động hóa công việc **an toàn, có thể kiểm tra**.

**Giới hạn thao tác của bài:** các ví dụ quan sát như `Get-ExecutionPolicy` được thiết kế để đọc thông tin. Các ví dụ `Set-ExecutionPolicy`, `Unblock-File` hay sửa Group Policy là **thao tác thay đổi bảo vệ hoặc metadata**, chỉ được trình bày để hiểu cách vận hành; không tự chạy trên máy làm việc, máy quản lý hoặc máy người khác nếu chưa được phép, chưa xác thực nguồn script và chưa có phương án hoàn nguyên.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **execution policy**, quyền hệ điều hành, chữ ký số, policy quản trị và các lớp bảo vệ khác.
- Giải thích `Restricted`, `AllSigned`, `RemoteSigned`, `Unrestricted`, `Bypass`, `Default` và `Undefined` mà không hiểu nhầm mức bảo đảm an toàn.
- Đọc **effective policy** và từng scope bằng `Get-ExecutionPolicy`, `Get-ExecutionPolicy -List`.
- Xác định thứ tự ưu tiên **MachinePolicy → UserPolicy → Process → CurrentUser → LocalMachine**; hiểu vì sao một thay đổi cấp thấp có thể không có hiệu lực.
- Phân biệt cách lưu/áp dụng policy giữa **Windows PowerShell 5.1** và **PowerShell 7+**, cũng như hành vi trên **Linux/macOS**.
- Hiểu **Mark of the Web (MOTW)**, `Zone.Identifier`, chữ ký Authenticode và publisher trust.
- Phân biệt **script do mình viết tại máy** với script tải từ Internet khi dùng `RemoteSigned`; nhận diện các trường hợp không có MOTW hoặc UNC path có cách phân loại khác.
- Biết cách đọc lỗi, kiểm tra nguồn file, xem chữ ký và báo cáo đúng người quản trị, **không mặc định nới policy để cho chạy**.
- Chọn những lớp bảo vệ bổ sung thích hợp như quyền hạn tối thiểu, kiểm soát ứng dụng, bảo vệ endpoint, logging, code review và quản lý secrets.
- Viết các script quản trị có hợp đồng lỗi/đầu ra rõ, không phụ thuộc vào việc một người dùng tự hạ policy.

## 2. Execution policy kiểm soát điều gì?

Một mô hình đơn giản trên Windows:

```text
  Người dùng / chương trình muốn chạy script từ file
                         |
                         v
       PowerShell xác định effective execution policy
                         |
                         v
      Kiểm tra loại file, dấu nguồn gốc, chữ ký khi cần
                         |
            +------------+-------------+
            |                          |
       Đáp ứng policy             Không đáp ứng
            |                          |
            v                          v
    Cho bước tải/chạy          Chặn hoặc cảnh báo
    script tiếp tục            theo quy tắc policy
            |
            v
      Code vẫn chịu ACL, token, quyền ứng dụng,
      kiểm soát endpoint và logic của chính script
```

**“Được phép chạy theo execution policy” không đồng nghĩa “script là vô hại”.** Một file ký số đúng quy tắc vẫn có thể chứa code nguy hiểm; một file không ký nhưng được tạo nội bộ có thể hợp lệ trong quy trình phát triển. Execution policy chỉ trả lời một phần câu hỏi *“PowerShell có nên tiếp tục tải script này theo quy tắc đang hiệu lực?”*.

### 2.1. Những file và hoạt động chịu ảnh hưởng

Trên Windows, policy có thể chi phối việc tải/chạy nhiều loại nội dung, ví dụ:

- Script PowerShell `.ps1`.
- Module script `.psm1` và các file liên quan như manifest `.psd1` trong những đường tải có áp dụng kiểm tra.
- PowerShell profile `.ps1` và file cấu hình định dạng/type như `.ps1xml`.
- Những nội dung PowerShell phải tải từ file mà cơ chế kiểm tra của policy quản lý.

Tác động cụ thể có thể thay đổi theo phiên bản và đường tải script/module. **Không suy rằng mọi đoạn code PowerShell đều bị chặn** chỉ vì chính sách cấm một `.ps1` được mở từ đĩa.

### 2.2. Ba điều execution policy không làm

1. **Không cấp quyền hệ điều hành.** Đổi policy không cho phép user tự ghi Registry được bảo vệ hoặc đọc dữ liệu mà ACL không cấp quyền.
2. **Không xác minh độ an toàn của logic.** Chữ ký xác nhận nguồn/độ toàn vẹn theo chuỗi tin cậy chữ ký, không chứng minh script đã được kiểm toán và không có backdoor.
3. **Không ngăn mọi phương thức chạy code.** PowerShell vẫn hỗ trợ những hoạt động được thực hiện tương tác hoặc bằng cơ chế khác; execution policy là lớp **defense in depth**, không phải security boundary.

Vì vậy, **không dùng execution policy làm biện pháp duy nhất** để bảo vệ máy, dữ liệu hay secrets khỏi người dùng/code không đáng tin.

## 3. Các giá trị execution policy

| Giá trị | Hành vi cốt lõi trên Windows | Giới hạn cần nhớ |
| --- | --- | --- |
| `Restricted` | Cho phép lệnh đơn ở giao diện, nhưng chặn chạy script file và nhiều file cấu hình/script module | Không cấm mọi thao tác tương tác có tác dụng phụ |
| `AllSigned` | Yêu cầu script và file cấu hình liên quan phải có chữ ký từ publisher được tin cậy, kể cả file tự viết | **Ký số không bảo đảm sạch mã độc**; còn rủi ro publisher/key bị xâm phạm |
| `RemoteSigned` | Cho script được tạo tại máy chạy không cần ký; yêu cầu chữ ký phù hợp cho script được đánh dấu tải từ Internet | Phụ thuộc thông tin vùng nguồn gốc; file Internet không luôn được đánh dấu |
| `Unrestricted` | Cho chạy script không ký; theo điều kiện Windows có cảnh báo đối với một số file có nguồn từ vùng không tin cậy | Không đồng nghĩa “đã qua kiểm tra bảo mật” |
| `Bypass` | Không chặn/không hiện cảnh báo theo execution policy | Không nên chọn chỉ để dập lỗi, và không tự vượt Group Policy/ACL |
| `Default` | Yêu cầu PowerShell chọn chính sách mặc định theo phiên bản/nền tảng | Giá trị mặc định có khác biệt trong tài liệu/phiên bản; xem policy thực tế |
| `Undefined` | **Scope này chưa cấu hình policy**; PowerShell tìm scope ưu tiên thấp hơn | Không có nghĩa effective policy là không hạn chế |

**Hai giá trị hay nhầm nhất:** `Default` là một giá trị yêu cầu áp dụng lựa chọn mặc định; `Undefined` nghĩa **scope đó không đặt quy tắc**, nên còn phải xét những scope khác và fallback của môi trường.

### 3.1. `Restricted` không cấm mọi lệnh PowerShell

Trong một phiên Windows áp dụng `Restricted`, các lệnh tương tác đơn lẻ vẫn có thể hoạt động:

```powershell
Get-Date
Get-Location
Get-ExecutionPolicy
```

Nhưng một `.ps1` hoặc PowerShell profile không đáp ứng chính sách có thể bị chặn. **Không kiểm thử bằng cách chạy script không đáng tin**; ví dụ trên chỉ đọc thông tin hiện tại.

### 3.2. `AllSigned` kiểm tra cả script nội bộ

Nếu một nhóm tự viết `Build-Report.ps1` tại máy, `AllSigned` có thể vẫn yêu cầu ký số và publisher tin cậy. Nó không mặc định bỏ qua yêu cầu chỉ vì file nằm trong thư mục của bạn.

Điều đó hỗ trợ quy trình phát hành script có xác thực nguồn, nhưng cũng đòi **quản lý private key, vòng đời certificate, kiểm soát reviewer và quy trình thu hồi**. Một chữ ký không biến code chưa được kiểm duyệt thành code an toàn.

### 3.3. `RemoteSigned` không đồng nghĩa “mọi script từ xa”

Tên chính sách dễ gây hiểu nhầm: điểm quan trọng là **cách PowerShell/Windows nhận diện nguồn file** (ví dụ dấu vùng Internet), không đơn thuần đường dẫn trông có chữ `https` hoặc file nằm trên ổ mạng.

Với script được nhận diện là tải từ Internet, `RemoteSigned` thường yêu cầu chữ ký đáng tin. Script tự viết tại máy thường không bắt buộc ký. Nếu file đã mất metadata vùng, quá trình phân loại có thể khác; xem phần MOTW ở dưới.

### 3.4. `Unrestricted` khác `Bypass`

Trên Windows, `Unrestricted` có thể **cảnh báo** trước khi chạy một số nội dung đến từ vùng không tin cậy, còn `Bypass` tắt những kiểm tra/cảnh báo của **execution policy**. Không chọn cả hai như một “cách sửa lỗi mặc định” và không nhầm chúng với việc được nâng quyền Administrator.

### 3.5. `Default` và fallback cần xem theo runtime

Tài liệu và cách diễn đạt `Default` đã có khác biệt giữa phiên bản PowerShell/Help. Một quy tắc cần nhớ từ tài liệu `about_Execution_Policies` là: khi **tất cả scope đều `Undefined`**, effective policy trên **Windows client** thường là `Restricted`, còn trên **Windows Server** thường là `RemoteSigned`. Đừng áp một bảng giá trị mặc định cố định cho mọi bản PowerShell và loại Windows; dùng:

```powershell
Get-ExecutionPolicy
Get-ExecutionPolicy -List
```

để kiểm tra hiệu lực **ngay trong phiên thực tế**.

## 4. Scope và thứ tự ưu tiên

PowerShell hỗ trợ các scope sau khi chạy trên Windows:

| Ưu tiên | Scope | Ai thường kiểm soát? | Thời hạn / phạm vi |
| --- | --- | --- | --- |
| 1 — cao nhất | `MachinePolicy` | Chính sách máy do quản trị viên/Group Policy đặt | Các phiên thuộc phạm vi máy phù hợp |
| 2 | `UserPolicy` | Chính sách tài khoản từ Group Policy | User theo chính sách tổ chức |
| 3 | `Process` | Thiết lập cho tiến trình/phiên PowerShell | Trong vòng đời phiên; có thể truyền tới tiến trình con thích hợp |
| 4 | `CurrentUser` | Cấu hình policy của tài khoản | Tồn tại qua các phiên phù hợp |
| 5 — thấp nhất | `LocalMachine` | Cấu hình policy của máy | Nhiều user, thường cần quyền nâng để sửa |

Khi một scope có policy được đặt, PowerShell xác định **effective policy** theo ưu tiên từ cao xuống thấp. `Undefined` không khóa các scope còn lại.

```text
MachinePolicy có giá trị?
   ├─ Có  → policy do máy quản lý có ưu tiên
   └─ Không
        |
        v
UserPolicy có giá trị?
   ├─ Có  → policy do user policy quản lý có ưu tiên
   └─ Không
        |
        v
Process có giá trị?
   ├─ Có  → policy phiên có ưu tiên
   └─ Không
        |
        v
CurrentUser có giá trị?
   ├─ Có  → policy tài khoản có ưu tiên
   └─ Không
        |
        v
LocalMachine có giá trị?
   ├─ Có  → policy máy có hiệu lực
   └─ Không → fallback theo runtime/nền tảng
```

### 4.1. Scope ưu tiên cao thắng, không phải chính sách “nghiêm nhất”

Giả sử một phiên cho biết:

```text
Scope           ExecutionPolicy
-----           ---------------
MachinePolicy   Undefined
UserPolicy      Undefined
Process         Undefined
CurrentUser     RemoteSigned
LocalMachine    AllSigned
```

Effective policy thường là **`RemoteSigned`** vì `CurrentUser` có ưu tiên cao hơn `LocalMachine`, **dù `AllSigned` chặt hơn**. Ngược lại, nếu `MachinePolicy = AllSigned`, người dùng không thể làm effective policy thành `RemoteSigned` chỉ bằng cách đổi `CurrentUser` hoặc `Process`.

**Không dùng mô hình “chọn quy tắc nghiêm nhất”** để giải thích PowerShell execution policy; đây là mô hình ưu tiên scope. Tuy vậy, các hệ thống kiểm soát bảo mật **khác** (như AppLocker, WDAC, ACL) vẫn có thể đồng thời áp dụng và chặn thao tác.

### 4.2. Thứ tự ở hai scope do Group Policy

`MachinePolicy` ưu tiên hơn `UserPolicy`. Cả hai được cấu hình từ cơ chế quản lý chính sách phù hợp, **không phải** là hai scope mà `Set-ExecutionPolicy` tự ý ghi như các preference thông thường.

Nếu thiết bị do tổ chức quản lý, hãy **xem cả hai cột đầu** trước khi đề nghị đổi policy ở user/machine. Một lệnh `Set-ExecutionPolicy` ghi được một preference thấp hơn **không làm thay effective policy** khi đã có Group Policy cao hơn.

## 5. Quan sát policy mà không sửa máy

Hai cmdlet đọc quan trọng nhất trong PowerShell:

```powershell
# Effective policy của phiên đang chạy.
Get-ExecutionPolicy

# Danh sách các scope và giá trị, theo thứ tự ưu tiên.
Get-ExecutionPolicy -List
```

Đầu ra `-List` thường là bảng hai cột `Scope`, `ExecutionPolicy`. **Không có giá trị** ở một scope được thể hiện bằng `Undefined`, chứ không phải script báo lỗi. Nếu nhiều scope có giá trị, dùng **ưu tiên đã học**, không lấy hàng cuối hoặc chính sách có vẻ chặt nhất.

### 5.1. Đọc một scope cụ thể

```powershell
Get-ExecutionPolicy -Scope MachinePolicy
Get-ExecutionPolicy -Scope UserPolicy
Get-ExecutionPolicy -Scope Process
Get-ExecutionPolicy -Scope CurrentUser
Get-ExecutionPolicy -Scope LocalMachine
```

Các lệnh trên chỉ **quan sát**; chúng không cần sửa Group Policy hay Registry. Trong phiên PowerShell trên Linux/macOS, ngữ nghĩa kiểm soát khác Windows, nên không suy việc đọc một tên scope có nghĩa hệ điều hành đó có cơ chế thực thi Windows tương đương.

### 5.2. Lấy một bản tóm tắt có cấu trúc

```powershell
$rows = @(Get-ExecutionPolicy -List)

[pscustomobject]@{
    Effective = [string](Get-ExecutionPolicy)
    HasMachinePolicy = [string](
        ($rows | Where-Object Scope -EQ 'MachinePolicy').ExecutionPolicy
    ) -ne 'Undefined'
    HasUserPolicy = [string](
        ($rows | Where-Object Scope -EQ 'UserPolicy').ExecutionPolicy
    ) -ne 'Undefined'
    ScopeCount = $rows.Count
}
```

Đây là ví dụ **đọc thông tin** và tạo đối tượng kết quả; không gọi `Set-ExecutionPolicy`. Nếu một host hoặc phiên bản PowerShell có hành vi khác hoặc danh sách scope thiếu giá trị, kiểm tra đầu ra nguyên bản `Get-ExecutionPolicy -List` trước khi dựa vào summary.

### 5.3. Kiểm tra phiên bản và hệ điều hành

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$Host.Name
```

Trên Windows, có thể xác định `powershell.exe` (**Windows PowerShell 5.1**) hay `pwsh.exe` (**PowerShell 7+**) đang chạy từ thông tin phiên và đường khởi chạy. **Không suy runtime chỉ từ tên tab Windows Terminal**.

Việc mỗi runtime có đường cấu hình và phiên bản riêng là lý do hai terminal trên **cùng máy, cùng user** vẫn có thể hiển thị policy khác nhau.

### 5.4. Vì sao không chỉ hỏi “máy đang dùng policy nào”?

Vì effective policy phụ thuộc **phiên PowerShell**, user, runtime, cách launch và các scope. Một phiên có `Process` policy riêng có thể cho kết quả khác phiên bình thường. Khi báo lỗi, thông tin tối thiểu cần kèm:

- Loại Windows (client/server), tài khoản và runtime (`powershell.exe` hay `pwsh`).
- `Get-ExecutionPolicy` và `Get-ExecutionPolicy -List` trong **phiên bị lỗi**.
- Tên/path file, cách tải file và trạng thái chữ ký/metadata vùng nếu phù hợp.
- Thông báo lỗi đầy đủ, không chỉ trích một dòng “not digitally signed”.

Không gửi nguyên environment/đường dẫn/tên user nội bộ ra kênh công khai nếu có thông tin nhạy cảm.

## 6. Cài đặt policy: hiểu tác dụng trước khi thay đổi

`Set-ExecutionPolicy` thay đổi execution policy trong một scope được hỗ trợ trên Windows:

```powershell
# MẪU CÚ PHÁP - CÓ TÁC DỤNG THAY ĐỔI CẤU HÌNH:
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

Đây là ví dụ **để đọc hiểu**, **không phải bước bắt buộc** và không nên chạy chỉ vì thấy một script bị chặn. Trước khi thay policy, cần xác định **độ tin cậy của script, yêu cầu tổ chức, scope, quyền và mức tác động**.

### 6.1. `Process` chỉ dành cho vòng đời phiên

```powershell
# MẪU MINH HỌA - NẾU CHẠY SẼ ĐỔI POLICY CỦA PHIÊN:
Set-ExecutionPolicy -ExecutionPolicy AllSigned -Scope Process
```

Trong PowerShell trên Windows, scope `Process` không đặt một policy bền vững cho user/máy. Giá trị thường được quản lý thông qua `$env:PSExecutionPolicyPreference` cho phiên và có thể được kế thừa bởi tiến trình con phù hợp. Đó là **một preference của phiên**, không phải một khóa registry chính sách bảo mật tổ chức.

Không dùng cách **tự sửa `$env:PSExecutionPolicyPreference`** như API quản trị policy; dùng cmdlet hoặc launcher được hỗ trợ khi có nhiệm vụ được phép.

### 6.2. `CurrentUser` tồn tại qua nhiều phiên của user

```powershell
# MẪU MINH HỌA - NẾU CHẠY SẼ GHI POLICY CURRENT USER:
Set-ExecutionPolicy -ExecutionPolicy AllSigned -Scope CurrentUser
```

Thông thường user được phép cấu hình một preference của **chính họ**, nếu Group Policy và quyền không chặn. Nhưng **ghi được preference này không khẳng định nó có hiệu lực**: `MachinePolicy`, `UserPolicy` và `Process` đều có thể ưu tiên cao hơn.

### 6.3. `LocalMachine` tác động nhiều người dùng

```powershell
# MẪU MINH HỌA - CẦN ỦY QUYỀN, THƯỜNG CẦN ELEVATION:
Set-ExecutionPolicy -ExecutionPolicy AllSigned -Scope LocalMachine
```

Đây là scope mặc định của `Set-ExecutionPolicy` khi **không chỉ rõ `-Scope`**. Nó thường yêu cầu **Run as administrator** hoặc quyền phù hợp trên Windows. Vì vậy, tránh ví dụ viết `Set-ExecutionPolicy RemoteSigned` không có scope trong tài liệu beginner: người học có thể vô tình yêu cầu **thay policy toàn máy**.

### 6.4. `Undefined` bỏ cấu hình của scope, không xóa chính sách tổ chức

```powershell
# MẪU ROLLBACK - CÓ TÁC DỤNG THAY ĐỔI CURRENT USER:
Set-ExecutionPolicy -ExecutionPolicy Undefined -Scope CurrentUser
```

Lệnh minh họa dùng để **bỏ preference của CurrentUser** theo cơ chế PowerShell, không đặt effective policy thành “không kiểm soát”. Nếu `LocalMachine` hoặc Group Policy có giá trị, kết quả vẫn có thể là policy của scope đó.

Đừng tự dùng `Undefined` để “xóa hết bảo vệ” hoặc override yêu cầu của công ty. Với change management, lưu policy ban đầu **theo từng scope** và khôi phục chính xác trạng thái cũ đã được phê duyệt.

### 6.5. `-WhatIf` để xem ý định mà không thực hiện

```powershell
# Kiểm tra ý định thay đổi; -WhatIf KHÔNG thực thi Set-ExecutionPolicy.
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned `
    -Scope CurrentUser -WhatIf
```

`-WhatIf` là common parameter được `Set-ExecutionPolicy` hỗ trợ; nó diễn đạt thao tác dự kiến mà không áp thay đổi. Nhưng **không coi output WhatIf là kiểm thử đầy đủ quyền, policy priority hay tác động business**. Xác minh effective policy và các scope bằng công cụ chỉ đọc.

### 6.6. `-Force` không phải quyền cao

`Set-ExecutionPolicy -Force` chủ yếu **bỏ qua yêu cầu xác nhận** của cmdlet khi phù hợp; nó không cấp quyền ghi HKLM, không vượt ACL hay làm `MachinePolicy` ngừng có hiệu lực. Tránh thêm `-Force` vào một lệnh cấu hình không hiểu rõ chỉ để dập prompt.

## 7. Chính sách quản trị: MachinePolicy và UserPolicy

Trong môi trường doanh nghiệp, execution policy có thể được triển khai qua **Group Policy**. Khi một policy ở cấp tổ chức đang có hiệu lực, một preference đặt bằng `Set-ExecutionPolicy` tại `LocalMachine`, `CurrentUser` hoặc `Process` **không có ưu tiên cao hơn**.

### 7.1. Đọc bảng và nhận ra ưu tiên

Ví dụ giả định:

```text
Scope           ExecutionPolicy
-----           ---------------
MachinePolicy   AllSigned
UserPolicy      Undefined
Process         RemoteSigned
CurrentUser     Unrestricted
LocalMachine    Restricted
```

Effective policy là **`AllSigned`**. Dù scope Process đặt `RemoteSigned`, nó **không ghi đè** MachinePolicy.

### 7.2. `MachinePolicy` không đồng nghĩa `LocalMachine`

| Scope | Cơ chế | Thay từ PowerShell thông thường? |
| --- | --- | --- |
| `MachinePolicy` | Quản lý chính sách cấp máy | Không đặt trực tiếp như một preference thông thường |
| `UserPolicy` | Quản lý chính sách cấp tài khoản | Không đặt trực tiếp như một preference thông thường |
| `LocalMachine` | Cấu hình policy cho máy | Qua `Set-ExecutionPolicy` với quyền thích hợp, nếu không bị policy khác override |

Một cảnh báo có thể nói rằng lệnh thay đổi `LocalMachine` thành công, nhưng **effective policy vẫn cũ** vì Group Policy. Đây không phải lỗi cú pháp và không nên sửa bằng cách liên tục đổi scope thấp hơn.

### 7.3. Không tự chỉnh Registry/Group Policy để tránh yêu cầu quản trị

Với máy do tổ chức quản lý:

- Xác định policy được phân phối từ nguồn nào và ai sở hữu.
- Xem quy định về ký script, publisher được phép và đường phân phối.
- Nếu script phục vụ công việc hợp lệ, yêu cầu người quản trị **đánh giá nguồn script** và cung cấp đường chạy được phê duyệt.
- Không tự thay giá trị Registry chính sách, tắt bảo vệ endpoint hoặc sửa Group Policy để “qua lỗi”.

Execution policy là một **lớp an toàn mềm**; việc tổ chức áp policy còn là **yêu cầu vận hành và kiểm soát**, không phải một lỗi mà người dùng nên tự xử lý bằng mẹo vô hiệu hóa.

## 8. Windows PowerShell 5.1, PowerShell 7+ và cách lưu preference

Hai runtime có cơ chế lưu cấu hình khác nhau:

| Đặc điểm | Windows PowerShell 5.1 | PowerShell 7+ trên Windows |
| --- | --- | --- |
| Executable | `powershell.exe` | `pwsh.exe` |
| Runtime | Windows PowerShell trên .NET Framework | PowerShell hiện đại đa nền tảng |
| Vị trí preference thường gặp | Registry theo cơ chế Windows PowerShell | Cấu hình PowerShell như `powershell.config.json` theo scope |
| Process scope | Preference của phiên, có thể dùng environment variable | Tương tự khái niệm Process scope |
| Group Policy | Có thể quản lý script execution | Có thể quản lý theo template/chính sách thích hợp cho PowerShell Core |
| Effective policy | Phụ thuộc scope và policy | Phụ thuộc scope, runtime và policy |

**Không coi hai runtime cùng một bảng cài đặt.** Bạn có thể thấy `powershell.exe` là `Restricted` trong khi `pwsh.exe` hiển thị `RemoteSigned` ở cùng máy. Mỗi phiên cần được quan sát trực tiếp bằng `Get-ExecutionPolicy -List`.

### 8.1. Đường lưu của PowerShell 7+

Trong nhiều cài đặt PowerShell 7+, scope `CurrentUser` và `LocalMachine` được lưu qua cấu hình thuộc runtime, thường liên quan tới `powershell.config.json`. Không tự đoán vị trí file rồi chỉnh JSON bằng tay để đổi policy, bởi cơ chế ưu tiên, quyền và cấu hình runtime cần đồng bộ.

Với Windows PowerShell 5.1, preference thường được lưu theo Registry. Những chi tiết lưu trữ này **không phải contract để người học ghi thẳng vào Registry**; API quản trị là `Get-ExecutionPolicy` và `Set-ExecutionPolicy` khi được phép.

### 8.2. Profile khác execution policy

PowerShell profile là script khởi động có thể chứa function/alias, nhưng **execution policy được quyết định trước khi profile được nạp**. Không đặt code đổi policy vào profile và mong nó sửa được tình trạng **profile bị chặn không được chạy**.

Nếu profile không tải, có thể do execution policy, thiếu file, lỗi syntax, permission, `-NoProfile`, module hoặc host. **Không mặc định mọi lỗi startup đều do policy**.

### 8.3. `-NoProfile` và execution policy giải quyết vấn đề khác nhau

`-NoProfile` yêu cầu phiên PowerShell **không tự nạp các profile** theo cách startup tương ứng. Nó không phải một lệnh đổi execution policy. Một script `.ps1` chạy trong phiên `-NoProfile` vẫn có thể bị kiểm tra bởi policy hiện hành.

Nếu phiên bình thường thất bại do profile, việc mở `pwsh -NoProfile` là cách chẩn đoán hợp lý. Nếu script file bị từ chối do policy, `-NoProfile` **không phải giải pháp bảo đảm**.

## 9. Linux và macOS: khác biệt căn bản

PowerShell 7+ có thể chạy trên Linux/macOS, nhưng execution policy theo kiểu Windows **không được thực thi với cùng cơ chế**. Trong tài liệu Microsoft:

- `Get-ExecutionPolicy` trên nền tảng không phải Windows thường trả về **`Unrestricted`**.
- Enforcement thực tế gần với **`Bypass`**, vì các nền tảng đó không có cơ chế Windows Security Zones để đánh dấu vùng nguồn file tương ứng.
- `Set-ExecutionPolicy` có thể vẫn tồn tại nhưng thông báo thay đổi policy **không được hỗ trợ** và không đem lại cùng tác dụng thực thi như trên Windows.

Đây **không phải lời khuyên** rằng script PowerShell trên Linux/macOS an toàn mặc định. Nó có nghĩa các biện pháp bảo vệ cần dựa vào **permissions, nguồn code, chữ ký/phân phối phù hợp, sandbox của OS, container/runtime, quyền thực thi và các công cụ bảo mật khác**.

### 9.1. Không coi tên `Unrestricted` là một bảo đảm chung

Một kết quả:

```powershell
Get-ExecutionPolicy
```

trả `Unrestricted` trên Linux **không chứng minh có cùng cơ chế prompt khi mở file Internet như Windows**. Trên Linux không nên trông cậy vào `RemoteSigned` như hàng rào bảo mật chỉ vì script `.ps1` được tải từ URL.

### 9.2. File permissions trên Unix là một lớp khác

Trên Unix, shell/process còn chịu:

- UID/GID và ACL của file/folder.
- Quyền truy cập secrets, socket, service và dữ liệu.
- SELinux/AppArmor hoặc sandbox/container nếu được cấu hình.
- Quyền được runtime/module và ứng dụng dùng theo thiết kế.

Khi gọi `pwsh -File script.ps1`, quyền đọc file và khả năng khởi chạy `pwsh` vẫn quan trọng. Nhưng **không suy từ quyền execute bit Unix** rằng Windows execution policy đã được kiểm soát hay chữ ký Authenticode đã được kiểm tra theo cùng quy tắc.

### 9.3. WSL và PowerShell Windows là hai thế giới

Cùng một máy Windows có thể có:

```text
Windows PowerShell 5.1      → policy của powershell.exe
PowerShell 7 trên Windows   → policy của pwsh.exe Windows
PowerShell 7 trong WSL      → ngữ nghĩa Linux
```

Một `Get-ExecutionPolicy` chạy trong WSL **không nói thay** effective policy của tiến trình PowerShell đang chạy trực tiếp trên Windows. Khi hỏi “máy có chặn script không?”, phải xác định **đúng executable và hệ điều hành của tiến trình đích**.

## 10. Mark of the Web (MOTW) và nguồn gốc file

Trên Windows, nhiều chương trình khi tải file từ Internet có thể gắn metadata về **Security Zone**. Với filesystem hỗ trợ alternate data streams (ví dụ NTFS), thông tin này thường được thể hiện qua một stream tên `Zone.Identifier`; người dùng thường gọi là **Mark of the Web**.

```text
File PowerShell trên Windows
    |
    +-- Content: Build-Report.ps1
    |
    +-- Metadata về nguồn file (khi có)
           Zone.Identifier → ví dụ vùng Internet
    |
    +-- RemoteSigned kiểm tra nguồn/chữ ký
        theo cách runtime có thể nhận diện
```

**Không phải mọi file tải từ Internet đều được gắn MOTW.** Trình duyệt, công cụ tải, trình giải nén, filesystem, bản sao qua mạng hoặc phương thức chuyển file có thể bảo toàn, bỏ hoặc không tạo metadata này.

### 10.1. Chẩn đoán file cụ thể, không suy từ tên file

Để xem file script có tồn tại:

```powershell
$path = 'C:\Example\Build-Report.ps1'  # Chỉ là placeholder.

Test-Path -LiteralPath $path -PathType Leaf
```

Để **quan sát** stream khi file thật sự tồn tại và provider/filesystem hỗ trợ:

```powershell
$path = 'C:\Example\Build-Report.ps1'

if (Test-Path -LiteralPath $path -PathType Leaf) {
    Get-Item -LiteralPath $path -Stream Zone.Identifier `
        -ErrorAction SilentlyContinue
}
```

Lệnh `Get-Item -Stream` liên quan provider/filesystem Windows hỗ trợ stream. Nếu không có kết quả, **không thể kết luận script đã an toàn**: file có thể không có metadata, bị chuyển qua filesystem không hỗ trợ, hoặc provider/phiên bản có hành vi khác.

### 10.2. Đọc nội dung stream khi được phép

Một thao tác chỉ đọc trong PowerShell trên Windows với file đáng tin đã xác minh:

```powershell
$path = 'C:\Example\Build-Report.ps1'

if (Test-Path -LiteralPath $path -PathType Leaf) {
    Get-Content -LiteralPath $path -Stream Zone.Identifier `
        -ErrorAction SilentlyContinue
}
```

Nội dung có thể có định danh vùng như `ZoneId=3`, thường liên quan Internet Zone, nhưng chi tiết còn tùy nguồn và công cụ. **Không dùng một số ZoneId như điểm số an toàn** của script: vùng nguồn phản ánh đường đến file theo metadata, không thay thế code review.

### 10.3. Những tình huống không có MOTW

Metadata có thể không còn hoặc không được thêm khi:

- File được tạo cục bộ trong editor.
- Công cụ tải/giải nén không gắn hoặc không bảo toàn dấu nguồn.
- File được copy qua hệ thống không lưu được alternate data streams.
- File được sinh ra từ script khác hoặc pipeline xử lý dữ liệu.

Vì vậy, `RemoteSigned` **không phải chính sách kiểm chứng tất cả script từng xuất hiện trên Internet**. Một script không có MOTW vẫn có thể đến từ nguồn nguy hiểm.

### 10.4. UNC path có thể bị phân loại đặc biệt

Một số cấu hình Windows không phân biệt đường UNC (ví dụ `\\server\share\script.ps1`) với vùng Internet như bạn kỳ vọng. Khi đó `RemoteSigned` có thể chặn một script nằm trên share dù người dùng nghĩ nó “nội bộ”.

Đừng khắc phục bằng cách thay toàn máy sang `Bypass`. Hãy xác minh **đường nguồn, zone classification, quyền share, Publisher và chính sách tổ chức**. Đường dẫn trông “nội bộ” không chứng minh nội dung đã được phê duyệt.

### 10.5. `Unblock-File` là thay đổi metadata, không phải kiểm chứng an toàn

Trên Windows, cmdlet `Unblock-File` có thể xóa dấu chặn liên quan MOTW cho một file:

```powershell
# MẪU CÚ PHÁP - CÓ TÁC DỤNG THAY ĐỔI METADATA FILE:
Unblock-File -LiteralPath 'C:\Example\Build-Report.ps1'
```

**Không chạy** với file mới tải/chưa được kiểm tra. `Unblock-File` không xác minh code sạch mã độc, không ký script, không nâng quyền và không thay đổi execution policy. Nó chỉ thay đổi dữ kiện file mà cơ chế policy có thể dựa vào.

Nếu script là thành phần công việc hợp lệ, chọn một trong những đường **được tổ chức cho phép**: lấy artifact có chữ ký đáng tin từ nguồn chính thức, yêu cầu publisher ký lại, xác minh nội dung/file hash theo quy trình hoặc nhờ người quản trị xử lý. Không dùng `Unblock-File` như thao tác mặc định sau mọi lần tải code.

## 11. Chữ ký Authenticode: tin cậy nguồn và tính toàn vẹn

`AllSigned` và `RemoteSigned` thường liên quan **digital signature** của script/file được policy kiểm tra. Trên Windows, PowerShell có thể kiểm tra chữ ký Authenticode, certificate, trạng thái tin cậy của publisher và những điều kiện của hệ điều hành.

Một chữ ký phù hợp giúp trả lời các câu hỏi:

- Nội dung hiện tại có còn khớp với nội dung đã được ký không?
- Chữ ký có được gắn với certificate/publisher mà hệ thống tin cậy theo chính sách không?
- Trạng thái chữ ký có hợp lệ theo các quy tắc hệ thống đang áp dụng không?

Nhưng chữ ký **không trả lời**:

- Có ai review từng dòng script không?
- Script có làm đúng mục tiêu kinh doanh không?
- Script có chứa tác dụng phụ vượt quyền hoặc truy cập dữ liệu nhạy cảm không?
- Tài khoản ký script có bị xâm phạm không?

### 11.1. Đọc trạng thái chữ ký của một file đã xác minh

```powershell
$path = 'C:\Example\Build-Report.ps1'

if (Test-Path -LiteralPath $path -PathType Leaf) {
    Get-AuthenticodeSignature -LiteralPath $path |
        Select-Object Path, Status, StatusMessage, SignerCertificate
}
```

Đây là thao tác **đọc**, không tự thực thi script. Nếu script không tồn tại hoặc provider không hỗ trợ, kiểm tra lỗi trả về thay vì coi kết quả rỗng là trạng thái `NotSigned`.

Một số trạng thái có thể gặp: `Valid`, `NotSigned`, `HashMismatch`, `NotTrusted`, `UnknownError`... Trạng thái phải được diễn giải trong bối cảnh trust store, chain validation và phiên bản API.

### 11.2. `Valid` không đồng nghĩa được phê duyệt cho công việc

Một chữ ký được kiểm tra là hợp lệ về mặt mật mã/tin cậy theo runtime **không tự cấp quyền nghiệp vụ** cho script. Một script ký bởi một publisher có quyền được tin ở máy này vẫn có thể thực hiện điều bạn không muốn. Cần cả:

- Xác minh **nguồn tải và mục đích**.
- Review nội dung và dependency.
- Kiểm soát người sở hữu khóa/certificate ký.
- Áp quyền tối thiểu và yêu cầu xác nhận khi có side effects.

### 11.3. Thay đổi nội dung sau khi ký

Chữ ký thông thường gắn với nội dung file đã ký. Nếu file bị sửa sau khi ký, kiểm tra có thể không còn hợp lệ. Điều này hữu ích cho **toàn vẹn artifact**, nhưng không loại nguy cơ **script độc hại đã được ký** ngay từ đầu.

Quy trình phân phối nên gắn chữ ký với việc build/review/release và có cơ chế thu hồi publisher/certificate khi cần.

### 11.4. Phân biệt script signing với TLS và hash

| Cơ chế | Giúp trả lời câu hỏi gì? | Không thay thế cho |
| --- | --- | --- |
| HTTPS/TLS khi tải | Đường truyền đến endpoint được kiểm chứng theo kết nối | Review nội dung script |
| Hash của artifact từ nguồn đáng tin | File nhận được có khớp hash tham chiếu không? | Danh tính/trust publisher nếu hash không được bảo vệ |
| Authenticode signing | Nội dung và publisher theo chain/certificate/trust | Phân tích hành vi mã và quyền chạy |
| Execution policy | File đáp ứng quy tắc nạp/chạy ở phiên này không? | Firewall, sandbox, application control, audit |
| Code review/test | Script có thực hiện logic mong muốn trong ca kiểm thử không? | Bảo mật endpoint và quản lý vận hành toàn diện |

Các lớp này **bổ trợ nhau**, không có một lớp đơn lẻ bảo đảm toàn hệ thống an toàn.

## 12. Vì sao execution policy không phải ranh giới bảo mật?

Theo mô hình của PowerShell, execution policy giúp giảm lỗi **vô tình chạy file script không phù hợp**, không được thiết kế để ngăn người có ý định chạy code trong mọi hoàn cảnh.

### 12.1. Chính sách file không kiểm soát mọi loại code

Ví dụ PowerShell cho phép chạy cmdlet trong một phiên tương tác khi người dùng có quyền phù hợp:

```powershell
# Chỉ đọc, không gọi script file:
Get-Date
Get-Location
Get-Process | Select-Object -First 3 Name, Id
```

Những lệnh tương tác này **không biến thành an toàn chỉ vì không được lưu trong `.ps1`**. Một lệnh tương tác khác có thể thay đổi dữ liệu nếu người gọi có quyền và cung cấp tham số gây side effect.

Một người hoặc chương trình có quyền thực thi code bằng cơ chế khác có thể thực hiện công việc không đi qua cùng **kiểm tra mở file `.ps1`**. Vì vậy execution policy không phải cơ chế cô lập tiến trình khỏi tài nguyên nhạy cảm.

### 12.2. Policy không hạn chế quyền sau khi script được cho chạy

```text
          Chữ ký hợp lệ / publisher được chấp nhận
                           |
                           v
               Execution policy cho phép tải
                           |
                           v
              Script thực thi với security token
                  của phiên / ứng dụng hiện tại
```

Nếu tiến trình có quyền xóa file, đọc secrets hoặc thay cấu hình, script được cho chạy có thể gọi API tương ứng. **`AllSigned` không ép script thành read-only**, không tự xóa quyền Administrator và không đưa script vào sandbox.

### 12.3. Khả năng kỹ thuật khác quyền được phép thực hiện

Nếu một người có quyền gọi chương trình khác hoặc sửa cấu hình, execution policy đơn lẻ không ngăn mọi đường chạy code. Nhưng điều đó **không đồng nghĩa người dùng được phép vô hiệu hóa chính sách tổ chức**. Phân biệt:

- **Khả năng kỹ thuật:** có thể thực thi hoặc đổi một preference theo cơ chế nào đó.
- **Ủy quyền/quản trị:** có được phép làm vậy trong hệ thống tổ chức không.
- **Bảo vệ dữ liệu:** ngay cả khi policy đang bật, vẫn cần ACL, least privilege, application control và giám sát.

Không phát hành hướng dẫn vận hành chỉ với lời khuyên “nếu lỗi execution policy thì dùng Bypass”.

## 13. Mô hình nhiều lớp: execution policy đứng ở đâu?

```text
                 Người dùng / tài khoản dịch vụ
                              |
                 Xác thực + phân quyền
                     ACL / RBAC / JEA
                              |
                Giới hạn code được chạy
               WDAC/AppLocker/app control
                              |
                 PowerShell execution policy
                  (quy tắc tải script file)
                              |
                Quét và giám sát hành vi
               AV/EDR/AMSI/logging theo policy
                              |
                Kiểm tra thay đổi và phục hồi
              code review, backup, audit, CI
```

Sơ đồ biểu diễn **các lớp bổ sung**, không phải chuỗi bắt buộc trong kernel hoặc cam kết mọi tổ chức đều triển khai đủ.

### 13.1. ACL và quyền truy cập thực tế

| Tình huống | Execution policy | ACL/quyền hệ điều hành |
| --- | --- | --- |
| Script ký đúng nhưng muốn sửa file chỉ Admin được ghi | Có thể cho phép **tải script** | Có thể **từ chối thao tác ghi** |
| Script unsigned có MOTW và RemoteSigned | Có thể chặn **tải file** | Không cần chờ thao tác ghi để chặn |
| Người dùng nhập lệnh tương tác đọc file không có quyền | Không nhất thiết chặn ở bước nhập | Quyền đọc file có thể chặn |
| App khác chạy binary ngoài PowerShell | Không phải cơ chế kiểm soát chung cho app đó | OS/app control và quyền vẫn áp dụng |

**Không khuyên nâng quyền Administrator để sửa lỗi policy** nếu chưa biết thao tác cần quyền gì. `Run as administrator` không tự biến một script không đáng tin thành đáng tin.

### 13.2. AppLocker và Windows Defender Application Control (WDAC)

Các cơ chế **application control** có thể đặt chính sách đối với ứng dụng/script được phép chạy theo chữ ký, đường dẫn hoặc quy tắc được quản trị. Trong cấu hình thích hợp, chúng có thể tương tác với cách PowerShell áp dụng **language mode** hoặc trust.

Chi tiết enforcement của AppLocker, WDAC, phiên bản Windows và cấu hình doanh nghiệp khác nhau. Không tuyên bố cứ bật `AllSigned` là có WDAC, hoặc cứ thấy `ConstrainedLanguage` là toàn bộ máy đã được bảo vệ đúng.

### 13.3. Constrained Language Mode (CLM) không phải execution policy

PowerShell có **language modes** như `FullLanguage`, `ConstrainedLanguage`. Chúng ảnh hưởng **khả năng sử dụng ngôn ngữ/API** khi code thực thi, khác với yêu cầu script file có chữ ký.

Đọc mode trong phiên:

```powershell
$ExecutionContext.SessionState.LanguageMode
```

Không tự đổi hay cố gắng vô hiệu hóa CLM trên hệ thống được quản lý; cần đánh giá chính sách application control và cách host tạo session.

### 13.4. AMSI, endpoint protection, logging và audit

- **AMSI** hỗ trợ tích hợp các cơ chế kiểm tra nội dung PowerShell trong những trường hợp phù hợp; không phải công cụ thay policy.
- **Antivirus/EDR** có thể quét, cảnh báo hoặc chặn hoạt động theo cấu hình.
- **PowerShell logging** có các cơ chế ghi nhận (module/script-block/transcription logging tùy policy), nhưng phải kiểm chứng khả năng bao phủ thực tế.
- **SIEM/audit** tập hợp sự kiện phục vụ điều tra, không làm một lệnh nguy hiểm trở nên vô hại.

Không giả định các lớp này luôn được bật chỉ vì `Get-ExecutionPolicy` trả `AllSigned`.

### 13.5. JEA và quyền tối thiểu

**Just Enough Administration (JEA)** có thể giới hạn bộ lệnh và quyền trong một số kịch bản quản trị PowerShell. Nếu mục tiêu là cho nhân viên **chỉ được thực hiện một số thao tác**, execution policy không đủ; cần authorization như JEA, RBAC, endpoint permissions hoặc automation service được quản lý.

## 14. Thực tế CI, service, remoting và IDE

Execution policy gắn với **runtime/phiên**; cách khởi chạy quyết định scope và cơ chế áp dụng phù hợp. Script chạy thành công ở laptop chưa chắc chạy đúng ở CI, VM, Windows service hay remote session.

### 14.1. Script build không nên phụ thuộc vào profile cá nhân

Một script trong pipeline nên có **hợp đồng input/dependency** rõ:

```powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$InputPath
)

if (-not (Test-Path -LiteralPath $InputPath -PathType Leaf)) {
    throw "Không tìm thấy tệp đầu vào: $InputPath"
}

# Công việc thật chỉ bắt đầu sau bước validate.
```

Đây là ví dụ hợp đồng input, không yêu cầu chạy. Profile cá nhân, policy của laptop và environment User có thể khác runner. CI cần có **cách phân phối script và policy được tổ chức phê duyệt**, không tự hạ policy vĩnh viễn ở runner để tránh lỗi.

### 14.2. Remoting có session và policy riêng

Remote session có security context, cấu hình endpoint và lifecycle riêng. `Get-ExecutionPolicy` ở máy local **không phải bằng chứng** về mọi kiểm tra áp dụng cho phiên remote.

Khi chẩn đoán script từ xa, xác định:

- Code chạy tại **client** hay **server**?
- File `.ps1` được đọc trên máy nào?
- Endpoint/session configuration và quyền của tài khoản nào đang áp dụng?
- Group Policy và application control của máy đó ra sao?

Không tự giả định một Process policy ở terminal local sẽ ghi đè chính sách tổ chức trên server.

### 14.3. Windows service và scheduled task

Những workload này có thể chạy bằng **service account** hoặc tài khoản khác user mở terminal, với environment, scope `CurrentUser`, quyền file và policy riêng.

Đừng giải quyết vấn đề service bằng cách thay `CurrentUser` policy của developer rồi mong service dùng cùng preference. Hãy chẩn đoán **đúng identity/host/launcher** và cách triển khai quản trị được hỗ trợ.

### 14.4. VS Code và terminal có thể chạy runtime khác nhau

PowerShell extension, integrated terminal và Windows Terminal có thể khởi chạy `powershell.exe` hoặc `pwsh.exe` với startup parameters khác nhau. Khi script bị chặn chỉ trong một nơi, so sánh:

```powershell
$PSVersionTable.PSVersion
$Host.Name
Get-ExecutionPolicy -List
```

Chạy **trong chính phiên có vấn đề**, không suy từ giao diện tab hay từ một PowerShell khác.

### 14.5. `-NoProfile` không biến startup thành sandbox

Không nạp profile giúp giảm phụ thuộc vào cấu hình startup không mong muốn, nhưng script vẫn chạy bằng quyền của phiên. `-NoProfile` không cấp least privilege, không kiểm tra secrets và không thay Group Policy.

## 15. Lỗi và thông báo: đọc đúng trước khi sửa policy

Khi một script `.ps1` bị chặn, các thông báo có thể tương tự:

```text
... cannot be loaded because running scripts is disabled ...

... is not digitally signed ...

... UnauthorizedAccess / PSSecurityException ...
```

Đây là **mẫu thông điệp** chứ không phải kết quả của một lệnh đã chạy trong bài. Thông báo đầy đủ và kiểu exception phụ thuộc phiên bản, path, source metadata và host.

### 15.1. Đừng nhầm hai lỗi có chữ “Access denied”

| Ngữ cảnh | Nguyên nhân có thể | Cần kiểm tra |
| --- | --- | --- |
| PowerShell không tải `.ps1` | Execution policy, MOTW, chữ ký, trust | `Get-ExecutionPolicy -List`, signature, source |
| Script đã chạy nhưng không ghi được file | ACL, token, quyền thư mục | Identity/ACL và path thật |
| Script gọi module lỗi | Module thiếu, path, version, profile, signature | Module/path/host/runtime và log |
| Script bị app control chặn | WDAC/AppLocker hoặc policy endpoint | Log và cấu hình application control |
| Tệp trên share bị chặn | Share ACL, nguồn vùng, UNC handling hoặc policy | Xác minh từng lớp |
| Script đã tải nhưng lỗi syntax | Parser, PowerShell version, encoding | Parser check, runtime/version |

**Không đổi toàn máy sang `Unrestricted` khi mới thấy một chữ “UnauthorizedAccess”**. Nó có thể không giải quyết lỗi và lại làm giảm một lớp bảo vệ.

### 15.2. Kiểm tra cú pháp không đồng nghĩa được phép chạy

PowerShell parser có thể kiểm tra code **mà không thực thi**:

```powershell
$source = 'function Get-DemoValue { "ok" }'
$tokens = $null
$errors = $null

$null = [System.Management.Automation.Language.Parser]::ParseInput(
    $source, [ref]$tokens, [ref]$errors
)

if ($errors.Count -eq 0) {
    'Cú pháp hợp lệ'
}
```

Nó chỉ chứng minh parser đọc được **chuỗi mẫu trong memory**, không chứng minh file `.ps1` sẽ qua execution policy, certificate trust hoặc có đủ quyền.

### 15.3. Mã thoát của automation không nói hết nguyên nhân

Nếu host PowerShell chạy file script bị lỗi khi nạp, caller có thể thấy **mã thoát khác không**. Nhưng `$LASTEXITCODE`, `$?`, exception và mã process phụ thuộc cách gọi.

Trong PowerShell, `$?` là Boolean báo thành công của lệnh/pipeline gần nhất; `$LASTEXITCODE` liên quan mã trả về của **native executable** hoặc một số cách gọi PowerShell/script. Không dùng chúng làm bằng chứng duy nhất cho “execution policy chặn”: cần kết hợp **thông báo lỗi, đường file và scope**.

### 15.4. Kiểm tra path, file và chữ ký theo thứ tự

Một tiến trình chẩn đoán chỉ đọc:

```powershell
$path = 'C:\Example\Build-Report.ps1'

if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
    'File chưa tồn tại tại đường dẫn cần kiểm tra'
}
else {
    Get-Item -LiteralPath $path |
        Select-Object FullName, Length, LastWriteTime

    Get-AuthenticodeSignature -LiteralPath $path |
        Select-Object Status, StatusMessage
}
```

Ví dụ không chạy script và không thay metadata. `LastWriteTime`/signature **không đủ** để xác nhận mọi dependency hoặc nguồn file được tin cậy; đọc code và provenance theo quy trình nếu cần.

## 16. Mô phỏng thứ tự ưu tiên mà không đổi policy thật

Để hiểu scope precedence, có thể viết một **function thuần** nhận dữ liệu giả, không gọi `Set-ExecutionPolicy` và không đọc/ghi cấu hình máy.

### 16.1. Function phân tích bảng scope giả định

```powershell
function Resolve-DemoExecutionPolicy {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [object[]]$ScopeRows,

        [string]$Fallback = 'Restricted'
    )

    $priority = @(
        'MachinePolicy'
        'UserPolicy'
        'Process'
        'CurrentUser'
        'LocalMachine'
    )

    foreach ($scope in $priority) {
        $row = $ScopeRows |
            Where-Object { [string]$_.Scope -eq $scope } |
            Select-Object -First 1

        if (($null -ne $row) -and
            ([string]$row.ExecutionPolicy -ne 'Undefined')) {
            return [pscustomobject]@{
                Source = $scope
                Policy = [string]$row.ExecutionPolicy
            }
        }
    }

    return [pscustomobject]@{
        Source = 'Fallback'
        Policy = $Fallback
    }
}
```

**Đây là mô phỏng một quy tắc quan trọng, không phải implementation thay thế PowerShell runtime.** Nó giả định dữ liệu đầu vào hợp lệ, mỗi scope có tối đa một hàng và caller chọn giá trị fallback phù hợp môi trường. Nó không đọc cấu hình PowerShell thật, không xét enforcement khác, không kiểm tra phiên bản và không phê duyệt chạy script.

### 16.2. Ca thử dữ liệu giả

Sau khi định nghĩa function ở trên trong **một phiên thử**:

```powershell
$fakeRows = @(
    [pscustomobject]@{ Scope = 'MachinePolicy'; ExecutionPolicy = 'Undefined' }
    [pscustomobject]@{ Scope = 'UserPolicy'; ExecutionPolicy = 'Undefined' }
    [pscustomobject]@{ Scope = 'Process'; ExecutionPolicy = 'Undefined' }
    [pscustomobject]@{ Scope = 'CurrentUser'; ExecutionPolicy = 'RemoteSigned' }
    [pscustomobject]@{ Scope = 'LocalMachine'; ExecutionPolicy = 'AllSigned' }
)

Resolve-DemoExecutionPolicy -ScopeRows $fakeRows
```

Kết quả mong đợi:

```text
Source      Policy
------      ------
CurrentUser RemoteSigned
```

Nếu bạn thay **chỉ giá trị giả** của `MachinePolicy` thành `AllSigned`, mô phỏng sẽ chọn `MachinePolicy`, không phải `Process` hoặc `CurrentUser`. Đó là cách học ưu tiên mà **không sửa Registry, Group Policy hay policy của phiên**.

### 16.3. Tự kiểm tra kết quả với cấu hình thật, chỉ đọc

Khi đã hiểu mô hình, có thể quan sát:

```powershell
$scopes = @(Get-ExecutionPolicy -List)

$effective = Get-ExecutionPolicy
$demo = Resolve-DemoExecutionPolicy -ScopeRows $scopes `
    -Fallback ([string]$effective)

[pscustomobject]@{
    EffectiveFromPowerShell = [string]$effective
    DemoSource              = $demo.Source
    DemoPolicy              = $demo.Policy
}
```

Đoạn này **không thay policy**. Tuy nhiên, giá trị fallback trong mẫu dùng chính `Get-ExecutionPolicy`, nên không thể dùng nó như phép kiểm tra độc lập về chính sách mặc định của nền tảng. Nếu kết quả khác dự kiến, ưu tiên thông tin/runtime PowerShell thật và tài liệu phiên bản, không tự coi hàm mô phỏng là thẩm quyền cao nhất.

### 16.4. Kiểm thử logic quan trọng, không tạo file

```powershell
$caseA = @(
    [pscustomobject]@{ Scope = 'MachinePolicy'; ExecutionPolicy = 'AllSigned' }
    [pscustomobject]@{ Scope = 'Process'; ExecutionPolicy = 'Unrestricted' }
)

$caseB = @(
    [pscustomobject]@{ Scope = 'MachinePolicy'; ExecutionPolicy = 'Undefined' }
    [pscustomobject]@{ Scope = 'Process'; ExecutionPolicy = 'RemoteSigned' }
    [pscustomobject]@{ Scope = 'LocalMachine'; ExecutionPolicy = 'AllSigned' }
)

$a = Resolve-DemoExecutionPolicy -ScopeRows $caseA
$b = Resolve-DemoExecutionPolicy -ScopeRows $caseB

if ($a.Source -ne 'MachinePolicy' -or $a.Policy -ne 'AllSigned') {
    throw 'Ca A chọn sai policy'
}
if ($b.Source -ne 'Process' -or $b.Policy -ne 'RemoteSigned') {
    throw 'Ca B chọn sai policy'
}

'Hai ca mô phỏng đều đạt'
```

Khi chạy những đoạn **function/dữ liệu giả** này trong một phiên riêng, chúng không tạo `.ps1`, không chỉnh execution policy và không thực thi nội dung tệp tải từ Internet.

## 17. Quy trình chẩn đoán và xử lý một script bị chặn

### 17.1. Luồng quyết định khuyến nghị

```text
Script bị lỗi khi chạy?
        |
        v
Đọc thông báo và xác định lỗi là execution policy?
        |
    +---+-------------------------+
    |                             |
   Không                         Có
    |                             |
    v                             v
Kiểm tra ACL, runtime,       Get-ExecutionPolicy -List
module, syntax, path               |
                                  v
                      Có MachinePolicy/UserPolicy?
                                  |
                                  v
                       Xác định chính sách áp dụng
                                  |
                                  v
                          Xác minh nguồn file
                      MOTW, publisher, signature
                                  |
                                  v
                       Review code và dependency
                                  |
                                  v
                       Chọn đường triển khai được
                        tổ chức phê duyệt, test
```

Một lỗi “script file không được ký” **không tự tạo quyền cho người dùng đổi policy**. Hãy xác minh nguồn, hỏi người quản trị khi cần và chọn đường triển khai an toàn.

### 17.2. Bước 1 — Thu thập bằng chứng không ghi

```powershell
[pscustomobject]@{
    PowerShellVersion = $PSVersionTable.PSVersion.ToString()
    Edition           = $PSVersionTable.PSEdition
    Host              = $Host.Name
    EffectivePolicy   = [string](Get-ExecutionPolicy)
}

Get-ExecutionPolicy -List
```

Không chụp toàn bộ environment hoặc export registry không cần thiết. Nếu đang xử lý ticket, chỉ ghi thông tin hỗ trợ chẩn đoán phù hợp với chính sách bảo mật của tổ chức.

### 17.3. Bước 2 — Xác minh file cần chạy

Xác định:

1. Đường file **thực**, không suy từ đường đang đứng (`Get-Location`) nếu người dùng đưa path tương đối.
2. File có tồn tại và người dùng có quyền đọc không?
3. File đến từ repository/artifact/release đáng tin nào?
4. Có metadata vùng Internet hoặc chữ ký Authenticode không?
5. Có dependency tải từ nơi khác hoặc thực thi native executable không?

Chỉ khi có thông tin này mới xác định được hướng xử lý hợp lệ.

### 17.4. Bước 3 — Chọn thay đổi có phạm vi nhỏ nhất

Các phương án **cần xét theo chính sách** có thể gồm:

- Sử dụng script được publisher ký đáng tin từ nguồn phát hành chính thức.
- Cho nhóm phát triển ký build artifact bằng cơ chế code-signing được quản lý.
- Chạy tác vụ bằng automation service/runbook đã được phê duyệt, không đòi hạ policy cá nhân.
- Với file đã review và cơ chế của tổ chức cho phép, xử lý metadata nguồn một cách riêng lẻ thay vì đổi policy toàn máy.
- Nếu thực sự cần đổi execution policy, chọn **scope nhỏ nhất đáp ứng yêu cầu**, được chủ sở hữu policy đồng ý và có rollback chính xác.

**Không dùng thay đổi LocalMachine/Group Policy như phản xạ đầu tiên.** Việc một script mới chạy sau khi nới policy chỉ chứng minh policy là một điều kiện trong đường thực thi, không chứng minh code đáng tin hay hoàn tất phân tích rủi ro.

### 17.5. Bước 4 — Xác minh và theo dõi sau xử lý

Sau một thay đổi hợp lệ:

- Kiểm tra **effective policy** trong phiên/launcher thực tế.
- Kiểm tra script đúng phiên bản và nguồn đã review, không phải tên trùng ở `PATH`.
- Kiểm tra stdout/stderr, mã lỗi và side effects của script ở môi trường thử.
- Xác nhận không làm thay chính sách của user/máy ngoài phạm vi đã phê duyệt.
- Ghi lại cấu hình ban đầu và cách hoàn nguyên nếu đã thay preference.

Sự thành công của `Set-ExecutionPolicy` trong một scope thấp hơn **không bảo đảm** effective policy thực sự đổi, đặc biệt dưới Group Policy.

## 18. Bảng chẩn đoán các tình huống thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra phù hợp |
| --- | --- | --- |
| `.ps1` bị chặn với “running scripts is disabled” | `Restricted`, Group Policy hoặc cách host áp policy | `Get-ExecutionPolicy -List`, phiên thực |
| File tải từ web báo “not digitally signed” | `RemoteSigned` + MOTW + không có chữ ký phù hợp | Nguồn file, `Zone.Identifier`, `Get-AuthenticodeSignature` |
| Script tự tạo chạy được, script tải không chạy | Phân biệt file local và Internet theo `RemoteSigned` | Đối chiếu nguồn và metadata, không suy từ tên |
| Đổi `CurrentUser` xong effective vẫn `AllSigned` | `MachinePolicy`, `UserPolicy` hoặc `Process` ưu tiên cao hơn | Đọc tất cả scope |
| `Set-ExecutionPolicy` không tác động trên Linux | Enforcement execution policy Windows không hỗ trợ ở Linux/macOS | Xác nhận OS/runtime; dùng bảo vệ khác |
| `powershell.exe` chạy khác `pwsh.exe` | Windows PowerShell 5.1 và PowerShell 7+ lưu preference riêng | Đọc policy ở từng executable |
| `-NoProfile` bỏ lỗi startup nhưng `.ps1` vẫn bị chặn | Profile và execution policy là hai cơ chế khác nhau | Kiểm tra scope, file signature, lỗi gốc |
| File trên UNC share bị chặn khác bản local | Zone classification hoặc share/NTFS ACL khác | Nguồn/share/zone/trust, không tự nới policy |
| `Get-AuthenticodeSignature` trả `NotSigned` | File không có chữ ký được kiểm tra | Review code và phương án phát hành |
| Chữ ký trả `HashMismatch` | Nội dung thay đổi so với chữ ký | Xác minh lại artifact, không tự chấp nhận |
| Script đã ký nhưng vẫn gây tác động nguy hiểm | Signing không phải kiểm duyệt mã | Kiểm soát quyền, review, app control |
| User chạy lệnh tương tác dù policy Restricted | Policy không phải ranh giới cấm mọi code | Đánh giá threat model và các lớp bảo vệ |
| Lệnh thay policy báo đã ghi preference nhưng không có hiệu lực | Scope cao hơn ghi đè | `Get-ExecutionPolicy -List` và owner chính sách |
| `-Force` không sửa được lỗi Access denied | `-Force` không cấp elevation/ACL | Kiểm tra scope, quyền và policy |
| Script chạy ở developer laptop nhưng lỗi trong CI | Account/runtime/policy/profile khác | Xem runner/launcher và dependency |
| `Get-Item -Stream` không trả kết quả | Không có MOTW hoặc provider/filesystem không hỗ trợ | Không coi thiếu metadata là trust |
| Đổi `CurrentUser` mà dịch vụ vẫn lỗi | Service account/session không dùng same user preference | Kiểm tra identity và host của service |
| Trông thấy `ConstrainedLanguage` nhưng tưởng do Restricted | Language mode khác execution policy | `$ExecutionContext.SessionState.LanguageMode` |
| Lệnh `Get-ExecutionPolicy` trả Unrestricted trên WSL | Enforcement non-Windows khác Windows | Kiểm tra runtime và OS |
| Script được `Unblock-File` rồi vẫn lỗi | Có thể còn signature, ACL, app control hoặc lỗi code | Chẩn đoán từng lớp, không đoán |

### 18.1. Năm sai lầm cần tránh

1. **“RemoteSigned nghĩa là script an toàn.”** Sai: nó đặt điều kiện theo nguồn/chữ ký, không kiểm tra logic.
2. **“Bật AllSigned thì không thể chạy script độc hại.”** Sai: code độc hại vẫn có thể được ký hoặc nguồn ký bị xâm phạm.
3. **“LocalMachine nghiêm hơn CurrentUser nên luôn thắng.”** Sai: thứ tự ưu tiên scope không chọn mức “nghiêm nhất”.
4. **“Execution policy là quyền Administrator.”** Sai: một cơ chế cho phép tải script khác token và ACL.
5. **“Lỗi script do policy thì chỉ cần đổi Bypass.”** Sai: đó là cách bỏ lớp kiểm soát mà chưa giải quyết nguồn gốc, quyền, code và chính sách vận hành.

### 18.2. Checklist chẩn đoán nhanh

- [ ] Tôi đã xác nhận PowerShell runtime và OS đang chạy script.
- [ ] Tôi đã đọc effective policy và đủ năm scope trong **phiên bị lỗi**.
- [ ] Tôi biết file từ nguồn nào và file có thể chứa dependency nào.
- [ ] Tôi đã xem trạng thái chữ ký và metadata vùng Internet khi phù hợp.
- [ ] Tôi đã phân biệt execution policy với ACL, app control và syntax error.
- [ ] Tôi đã xác định tài khoản/host/launcher của workload, kể cả CI/remote/service.
- [ ] Tôi không sửa LocalMachine/Group Policy nếu chưa được ủy quyền.
- [ ] Nếu thay đổi hợp lệ, tôi có snapshot, phạm vi tối thiểu và cách rollback.

## 19. Bài tập thực hành có lời giải

### Bài 1 — Execution policy bảo vệ điều gì?

**Câu hỏi:** Nó có thể bảo đảm mọi lệnh PowerShell chỉ đọc dữ liệu không?

**Đáp án:** Không. Execution policy chủ yếu kiểm soát điều kiện **tải/chạy script và file cấu hình** theo quy tắc Windows. Nó không hạn chế mọi lệnh tương tác và không biến script thành read-only. Quyền truy cập dữ liệu còn do ACL/token và bảo vệ ứng dụng quyết định.

### Bài 2 — Script local và script tải Internet

**Câu hỏi:** Với `RemoteSigned`, một script tự viết tại máy và một script không ký được đánh dấu từ Internet có cùng yêu cầu không?

**Đáp án:** Không. Script local không bị yêu cầu ký chỉ vì dùng `RemoteSigned`; file được nhận diện tải từ Internet thường cần chữ ký từ publisher đáng tin. Nhưng cả hai vẫn cần review và quyền tối thiểu.

### Bài 3 — `AllSigned` có chặn script độc hại đã ký?

**Đáp án:** Không bảo đảm. Nó yêu cầu chữ ký/trust tương ứng, không phân tích hành vi. Script do một publisher có chứng thư tin cậy ký vẫn có thể chứa lệnh sai mục đích hoặc độc hại.

### Bài 4 — Phân biệt `Unrestricted` và `Bypass`

**Đáp án:** `Unrestricted` trên Windows có thể cảnh báo với một số script có nguồn Internet; `Bypass` loại bỏ cảnh báo/chặn của **execution policy**. Cả hai không tự vượt ACL, authorization hoặc Group Policy có ưu tiên cao hơn.

### Bài 5 — Đọc effective policy, không thay cấu hình

**Đáp án:**

```powershell
Get-ExecutionPolicy
```

Đây là lệnh chỉ đọc, áp dụng cho phiên PowerShell đang chạy.

### Bài 6 — Liệt kê tất cả scope theo ưu tiên

**Đáp án:**

```powershell
Get-ExecutionPolicy -List
```

Hãy đọc năm scope theo thứ tự hiển thị. Không dùng `Set-ExecutionPolicy` khi mục đích chỉ là quan sát.

### Bài 7 — `CurrentUser` có ưu tiên hơn `LocalMachine`?

Giả sử:

```text
MachinePolicy = Undefined
UserPolicy    = Undefined
Process       = Undefined
CurrentUser   = RemoteSigned
LocalMachine  = AllSigned
```

**Đáp án:** Effective policy là **`RemoteSigned`**, vì CurrentUser ưu tiên hơn LocalMachine. PowerShell không chọn policy “nghiêm hơn”.

### Bài 8 — Group Policy có thể ưu tiên hơn `Process`?

Giả sử:

```text
MachinePolicy = AllSigned
UserPolicy    = Undefined
Process       = Unrestricted
```

**Đáp án:** Có. Effective policy là **`AllSigned`**, vì MachinePolicy cao hơn Process. Không cố đổi scope thấp hơn để vượt policy tổ chức.

### Bài 9 — `Undefined` có nghĩa cho chạy mọi script?

**Đáp án:** Không. `Undefined` chỉ nghĩa scope đó không đặt preference. PowerShell tiếp tục tìm scope thấp hơn hoặc dùng fallback khi tất cả đều Undefined. Trên Windows client, fallback theo tài liệu `about_Execution_Policies` thường là Restricted.

### Bài 10 — `Set-ExecutionPolicy` không ghi rõ scope tác động tới đâu?

**Đáp án:** Mặc định là **`LocalMachine`** trên Windows, phạm vi nhiều user và thường cần quyền nâng. Vì vậy tài liệu cho người mới nên ghi `-Scope` tường minh, không khuyến nghị đổi policy máy chỉ để chạy một script.

### Bài 11 — `-Force` có vượt quyền Administrator không?

**Đáp án:** Không. `-Force` của `Set-ExecutionPolicy` chủ yếu bỏ bước xác nhận; nó không tạo elevated token, không vượt ACL, không thay Group Policy có ưu tiên cao hơn và không làm code được ký tự động an toàn.

### Bài 12 — `Unblock-File` có xác thực một script mới tải không?

**Đáp án:** Không. Nó là thao tác thay metadata trạng thái chặn của file khi được hỗ trợ. Nó không kiểm tra code độc hại, không tự ký script, không đổi execution policy và không có nghĩa publisher đã được phê duyệt. **Không dùng nó trước khi kiểm tra nguồn/code và chính sách**.

### Bài 13 — Tại sao một file trên ổ đĩa không có MOTW?

**Đáp án:** Có thể file được tạo tại máy, được chuyển qua filesystem không hỗ trợ alternate data streams, công cụ tải không gắn metadata, hoặc quá trình copy/giải nén đã không bảo toàn thông tin nguồn. **Thiếu MOTW không chứng minh file đáng tin**.

### Bài 14 — Xem chữ ký mà không chạy script

**Yêu cầu:** Có file `C:\Example\Build-Report.ps1` đã được xác minh tồn tại; xem trạng thái chữ ký mà không chạy code file.

**Đáp án:**

```powershell
$path = 'C:\Example\Build-Report.ps1'

if (Test-Path -LiteralPath $path -PathType Leaf) {
    Get-AuthenticodeSignature -LiteralPath $path |
        Select-Object Status, StatusMessage
}
```

`Get-AuthenticodeSignature` chỉ đọc thông tin chữ ký; trạng thái hợp lệ vẫn không thay thế code review.

### Bài 15 — Windows và Linux dùng execution policy giống nhau?

**Đáp án:** Không. Trên Linux/macOS, PowerShell 7+ thường báo `Unrestricted`, nhưng **enforcement theo kiểu Windows không hoạt động tương đương**, vì thiếu mô hình Windows Security Zones. Cần dựa vào OS permissions, app control/sandbox và nguồn code phù hợp.

### Bài 16 — `-NoProfile` và execution policy có cùng mục đích?

**Đáp án:** Không. `-NoProfile` bỏ việc tải profile khởi động trong phiên được gọi; execution policy quyết định điều kiện để tải/chạy file script tương ứng. Một phiên không nạp profile vẫn có thể từ chối một `.ps1` vì policy.

### Bài 17 — ParseInput kiểm tra được điều gì?

```powershell
$tokens = $null
$errors = $null

$null = [System.Management.Automation.Language.Parser]::ParseInput(
    'Get-Date', [ref]$tokens, [ref]$errors
)
```

**Đáp án:** Nó kiểm tra khả năng **phân tích cú pháp** của chuỗi; không chạy `Get-Date`, không đọc MOTW và không chứng minh code file được policy cho phép hoặc có quyền đối với mọi tài nguyên.

### Bài 18 — Script chạy ở laptop nhưng bị chặn trong CI

**Đáp án:** Runner có thể chạy user/service account khác, dùng `pwsh` thay `powershell.exe`, có Group Policy riêng hoặc không có artifact ký đúng. Kiểm tra policy và runtime **tại runner**, xem nguồn script và pipeline phát hành; không tự nới policy toàn máy ở runner.

### Bài 19 — `ConstrainedLanguage` có nghĩa `Restricted`?

**Đáp án:** Không. Constrained Language Mode ảnh hưởng **khả năng dùng các phần của ngôn ngữ PowerShell** trong những điều kiện thích hợp; Restricted là **execution policy** liên quan chạy script. Có thể quan sát:

```powershell
$ExecutionContext.SessionState.LanguageMode
Get-ExecutionPolicy
```

Hai giá trị diễn tả **hai cơ chế khác nhau**.

### Bài 20 — Thiết kế quy trình xử lý một script bị chặn

**Yêu cầu:** Nêu quy trình mà không mặc định đặt `Bypass` hoặc `Unrestricted`.

**Đáp án:** Xác định script/path và runtime/host; đọc lỗi đầy đủ; dùng `Get-ExecutionPolicy -List` và xác định scope có ưu tiên; xác minh file, MOTW và chữ ký; review nguồn/logic/dependency; hỏi chủ sở hữu policy về đường phân phối/phê duyệt; kiểm thử trong môi trường ít quyền; chỉ thay policy đúng scope khi được phép và có snapshot/rollback; sau đó xác minh script thực sự chạy đúng và không gây side effects ngoài dự kiến.

## 20. Ghi nhớ

- **Execution policy là lớp an toàn bổ sung, không phải security boundary.** Nó kiểm soát một phần quá trình nạp/chạy script trên Windows; không sandbox và không cấp quyền hay phân tích toàn bộ code độc hại.
- **Các policy có mục đích khác nhau:** Restricted chặn script file, AllSigned yêu cầu chữ ký, RemoteSigned phân biệt file được nhận diện tải từ Internet, Unrestricted có thể cảnh báo, Bypass không cảnh báo/chặn theo policy, Default/Undefined cần xét runtime và scope.
- **Thứ tự ưu tiên là `MachinePolicy → UserPolicy → Process → CurrentUser → LocalMachine`.** Policy có ưu tiên cao thắng, không phải policy có vẻ nghiêm nhất. Group Policy có thể làm preference được ghi thành công nhưng không có hiệu lực.
- **Quan sát trước khi thay đổi:** `Get-ExecutionPolicy`, `Get-ExecutionPolicy -List`, `$PSVersionTable`, `$Host.Name`, chữ ký và metadata file. Đừng chọn `LocalMachine` hoặc `-Force` chỉ để dập lỗi.
- **MOTW và chữ ký chỉ giải quyết một phần câu chuyện.** Thiếu MOTW không chứng minh file an toàn; chữ ký hợp lệ không chứng minh code không độc hại; `Unblock-File` không phải thao tác kiểm định.
- **Windows PowerShell 5.1 và PowerShell 7+ có thể có preference khác nhau.** PowerShell trên Linux/macOS báo `Unrestricted` nhưng không thực thi chính sách theo mô hình Windows.
- **Phân biệt execution policy với các lớp bảo vệ khác:** ACL/token, UAC, WDAC/AppLocker, CLM, JEA, EDR/AMSI, logging và review/authorization. Không dùng execution policy làm chính sách phân quyền duy nhất.
- **CI, service và remoting có runtime, tài khoản và policy riêng.** Script nên công bố dependency, đầu vào/đầu ra và cách triển khai chính thức, không phụ thuộc profile cá nhân hay mẹo hạ policy.
- **Khi script bị chặn, kiểm tra nguồn và policy trước.** Mọi thay đổi bảo vệ phải có phạm vi nhỏ nhất được phép, kiểm chứng bằng phiên thực và chuẩn bị rollback.

## Tài liệu tham khảo chính thức

Các tài liệu sau của Microsoft Learn là nguồn tham chiếu để kiểm tra chi tiết trên **phiên bản PowerShell thực tế** trước khi thay đổi môi trường:

- [about_Execution_Policies — cơ chế, các giá trị, scope và giới hạn bảo mật](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies)
- [Get-ExecutionPolicy — cách xem effective policy và từng scope](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.security/get-executionpolicy)
- [Set-ExecutionPolicy — thay đổi có kiểm soát, phạm vi và tùy chọn `-WhatIf`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.security/set-executionpolicy)
- [about_Signing — chữ ký script và điều kiện tin cậy](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_signing)

**Lưu ý:** các phiên bản và nhánh tài liệu có thể mô tả khác nhau về policy `Default` hoặc hành vi chi tiết của runtime. Khi có khác biệt, ưu tiên **tài liệu đúng phiên bản, lệnh kiểm tra chỉ đọc trên máy đích và chính sách tổ chức**; không suy từ một ví dụ trên hệ khác.
