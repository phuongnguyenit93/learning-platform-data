# Rủi ro từ thư mục có thể bị ghi bởi người khác

## 1. Vấn đề cốt lõi: chương trình được tìm thấy có thực sự đáng tin?

Khi nhập `tool --version`, shell có thể tìm tệp chương trình trong các thư mục được liệt kê bởi `PATH`. Cơ chế này tiện lợi vì không cần ghi đường dẫn tuyệt đối, nhưng đồng thời tạo ra một **ranh giới tin cậy**: ai có thể đặt, đổi tên hoặc thay thế tệp trong những thư mục mà shell tìm kiếm?

Xét PATH giả định trên một máy Unix:

```text
/opt/shared-tools:/usr/local/bin:/usr/bin:/bin
```

Nếu `/opt/shared-tools` đứng đầu và người khác có thể ghi vào thư mục ấy, một tên lệnh ngắn có thể được phân giải đến chương trình không phải chương trình mà người vận hành dự định. Rủi ro không nằm ở cú pháp tên lệnh; nó đến từ **khả năng kiểm soát nội dung tại điểm tìm kiếm**.

Tình huống đặc biệt đáng lo khi script chạy với danh tính hoặc đặc quyền cao hơn người có quyền ghi thư mục: tác vụ tự động hóa có thể vô tình thực thi mã nằm ngoài phạm vi kiểm soát của người quản trị. Ngay cả khi không có nâng quyền, chạy nhầm chương trình vẫn có thể làm sai dữ liệu, làm lộ thông tin phiên làm việc hoặc phá vỡ kết quả triển khai.

Bài thuộc chương **PATH và tìm lệnh** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là sử dụng kiến thức shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, mã thoát và tiến trình để nhận diện nguy cơ, kiểm tra an toàn trên Bash/PowerShell và thiết kế script dễ kiểm chứng. Các bước rà soát ban đầu ưu tiên thao tác chỉ đọc; ví dụ chạy phiên bản chương trình chỉ dành cho tệp đã được xác minh. Bài không tạo chương trình giả mạo hay hướng dẫn thay thế tệp thực thi của người khác.

## 2. Mô hình đe dọa: ba điều kiện cần xem xét

Một rủi ro tìm nhầm chương trình qua PATH thường liên quan đồng thời đến ba yếu tố:

1. **Nguồn lệnh:** tác vụ gọi tên ngắn như `tool`, không chỉ định rõ một tệp thực thi đã được xác minh.
2. **Điểm tìm kiếm:** có thư mục trong đường tìm lệnh mà một chủ thể ngoài phạm vi tin cậy có thể tạo, xóa, đổi tên hoặc thay thế mục.
3. **Ngữ cảnh thực thi:** tiến trình gọi lệnh có quyền, dữ liệu hoặc tác động mà chủ thể kia không nên kiểm soát.

```mermaid
flowchart TD
    A["Script gọi tên ngắn: tool"] --> B["Shell hoặc cơ chế khởi chạy phân giải lệnh"]
    B --> C["Xét các thư mục/tầng tìm kiếm"]
    C --> D{"Có mục do bên không tin cậy kiểm soát?"}
    D -->|"Không"| E["Tiếp tục kiểm tra nguồn và tính toàn vẹn"]
    D -->|"Có"| F["Nguy cơ gọi sai chương trình"]
    F --> G{"Tiến trình có quyền hoặc dữ liệu nhạy cảm?"}
    G -->|"Có"| H["Mức độ ảnh hưởng có thể cao"]
    G -->|"Không"| I["Vẫn có nguy cơ sai kết quả và mất dữ liệu"]
```

Không phải mọi thư mục có quyền ghi đều độc hại. Ví dụ `$HOME/.local/bin` có thể do **chính người dùng đang chạy lệnh** sở hữu và chỉ người đó được ghi: điều này là bình thường đối với công cụ cá nhân. Câu hỏi quan trọng hơn là **ai khác** có thể sửa nội dung, và tài khoản thực thi có nên tin nhóm người đó không.

Một số dấu hiệu làm tăng mức độ rủi ro:

| Dấu hiệu | Điều cần xác minh |
| --- | --- |
| Thư mục có quyền ghi cho mọi người (*world-writable*) | Ai có thể tạo mục mới và liệu thư mục có nằm trong đường tìm lệnh hay không? |
| Thư mục ghi được bởi một nhóm | Có thành viên nhóm không được phép quyết định chương trình chạy trong tác vụ này không? |
| Thư mục mạng/chia sẻ | Quyền chia sẻ và quyền hệ thống tệp có cho chủ thể khác sửa tệp không? |
| Thư mục thuộc cây dự án/CI có nhiều người đóng góp | Tệp chương trình có được sinh hoặc thay bằng các job, nhánh và artifact chưa tin cậy không? |
| Thư mục trong PATH là symlink | Liên kết đang trỏ đến đâu và ai kiểm soát đích hoặc các thư mục cha? |
| Tác vụ chạy với quyền quản trị/dịch vụ | Người kiểm soát thư mục có mức tin cậy thấp hơn tài khoản thực thi không? |

## 3. Quyền ghi thư mục khác quyền ghi tệp

Trên Unix/Linux, quyền trên **thư mục** quyết định khả năng tra cứu, tạo, đổi tên và xóa mục bên trong theo các quy tắc của hệ thống tệp. Một người có quyền ghi và đi xuyên qua thư mục chứa có thể thay đổi tên mục ngay cả khi nội dung tệp hiện tại không thuộc sở hữu của họ, tùy các hạn chế bổ sung.

Ví dụ minh họa cho một thư mục:

```text
drwxrwxr-x  root developers  ... /opt/team-tools
```

Mode `775` thể hiện owner và group có quyền ghi thư mục; other không có quyền ghi theo mode bits. Nếu nhóm `developers` gồm người không được phép quyết định công cụ mà một service chạy, đặt thư mục này vào PATH của service có thể tạo xung đột về quyền kiểm soát.

So sánh:

| Thuộc tính | Tệp thường | Thư mục trên Unix |
| --- | --- | --- |
| `r` | Đọc nội dung | Liệt kê tên mục (kết hợp điều kiện phù hợp). |
| `w` | Sửa nội dung tệp | Tạo/xóa/đổi tên các mục bên trong khi có các quyền cần thiết. |
| `x` | Có thể thực thi theo cơ chế hệ thống | Đi xuyên qua thư mục, tra cứu mục theo tên. |

**Không chỉ kiểm tra quyền của chính tệp thực thi.** Việc bảo vệ một tệp thành chỉ đọc không bảo đảm tên đường dẫn ấy bất biến nếu một thư mục chứa nó cho phép chủ thể khác thay thế mục. Cũng cần kiểm tra quyền trên từng thư mục cha, liên kết tượng trưng và những chính sách khác.

### 3.1. Quyền hiệu lực không chỉ có owner/group/other

Mô hình mode bits là điểm khởi đầu, chưa phải đầy đủ. Trên Unix có thể còn POSIX ACL, ACL của nền tảng, sticky bit, filesystem flags, quyền ở mount, namespace/container và cơ chế bảo vệ bổ sung. Trên Windows, quyền NTFS và quyền chia sẻ mạng, membership của token, deny ACE và kế thừa ACL cũng ảnh hưởng khả năng ghi thực tế.

Khi rà soát, hãy phân biệt:

- **Chủ sở hữu:** người hoặc tài khoản được gán ownership.
- **Người có thể sửa:** tất cả tài khoản/nhóm thực sự có quyền tạo, đổi tên, xóa hoặc sửa nội dung liên quan.
- **Người thực thi:** tài khoản/token chạy lệnh và các tài nguyên mà tiến trình đó được phép truy cập.

Một thư mục do `root` sở hữu vẫn có thể ghi được bởi nhóm hoặc mọi người; ownership riêng lẻ không đủ để kết luận an toàn. Ngược lại, thư mục thuộc một người dùng không tự động là không an toàn nếu chỉ người đó có quyền ghi và tiến trình không sử dụng đặc quyền cao hơn.

### 3.2. Sticky bit không biến thư mục tạm thành PATH đáng tin

Các thư mục tạm kiểu Unix như `/tmp` thường có mode `1777`: nhiều người dùng có thể tạo mục, còn sticky bit hạn chế một số thao tác xóa hoặc đổi tên mục do người khác sở hữu. Tuy nhiên, **người khác vẫn có thể tạo tệp mới với một tên chưa được dùng**. Vì vậy sticky bit không loại bỏ rủi ro khi lấy thư mục tạm làm vị trí tìm chương trình.

Ví dụ PATH sau không nên dùng cho tác vụ quan trọng:

```text
/tmp:/usr/bin:/bin
```

Giải pháp không phải bỏ sticky bit, mà là **không tin thư mục cho nhiều người ghi như một nguồn chương trình** của tác vụ.

## 4. Những kiểu thư mục đặc biệt dễ bị bỏ sót

### 4.1. Thư mục hiện tại trong PATH

Trên nhiều shell Unix, đặt `.` vào PATH khiến shell tìm tên chương trình trong thư mục làm việc hiện tại (CWD):

```text
.:/usr/local/bin:/usr/bin:/bin
```

CWD có thể thay đổi theo `cd`, thư mục được giải nén, workspace của dự án, môi trường CI hoặc thư mục tải về. Nếu người dùng/tác vụ đi vào một vị trí không tin cậy, nội dung tại đó có thể tham gia quá trình chọn chương trình.

Tương tự, **thành phần rỗng** trong PATH Unix, ví dụ các chuỗi chứa `::`, bắt đầu hoặc kết thúc bằng `:`, có thể mang nghĩa tìm trong CWD theo quy tắc của shell. Không nên cố “tiện tay” thêm `:` ở cuối PATH:

```bash
# Ví dụ cần tránh — không thực thi:
# PATH=".:$PATH"
# PATH="$PATH:"
```

Để gọi một chương trình tại CWD có chủ đích, dùng đường dẫn như `./trusted-tool` sau khi xác minh nội dung và quyền của tệp, thay vì thêm CWD vào PATH của cả phiên.

### 4.2. Thư mục tương đối

PATH không nhất thiết chỉ chứa các mục tuyệt đối. Một thành phần như `tools/bin` có thể được hiểu tương đối so với thư mục làm việc; kết quả sẽ thay đổi khi tiến trình chuyển CWD.

```text
tools/bin:/usr/bin:/bin
```

Với công việc tự động hóa và nhất là tác vụ có đặc quyền, nên dùng thư mục **tuyệt đối, được kiểm soát và ổn định**. Không chỉ kiểm tra chuỗi đường dẫn; còn phải kiểm tra quyền đối với nơi nó trỏ tới.

### 4.3. Thư mục build, cache, artifact và phần mềm tải về

Một cây build hoặc cache thường được nhiều công đoạn ghi dữ liệu. Nếu nó nằm trong PATH, một artifact từ nguồn chưa kiểm chứng có thể được shell chọn như chương trình, đặc biệt khi script gọi tên ngắn và tái sử dụng workspace.

Những nơi cần rà soát gồm: thư mục build của dự án, thư mục tải artifact, ổ chia sẻ của nhóm, cache của pipeline CI và thư mục mà job khác có thể thay thế nội dung. Điều quan trọng là **quyền ghi và nguồn gốc dữ liệu**, không phải tên thư mục.

Trong CI, nên phân biệt thư mục chứa **mã nguồn đầu vào chưa tin cậy** với thư mục chứa **công cụ đã được phân phối, xác minh và kiểm soát**. Không đặt thư mục artifact có thể bị ghi bởi job mức tin cậy thấp lên đầu PATH cho bước chạy có token triển khai hoặc quyền phát hành.

## 5. Quy trình tìm chương trình không chỉ dựa vào PATH

### 5.1. Bash: alias, hàm, builtin và cache tra cứu

Với Bash, các tên lệnh như `cd`, `printf` có thể là builtin, còn một tên khác có thể trùng alias hoặc hàm. Vì vậy không phải mỗi lần gõ tên lệnh shell đều đi tìm file từ PATH.

```bash
type -a git
command -v git
type -a printf
```

`type -a` liệt kê các cách Bash nhận diện tên, còn `command -v` cho biết cách phân giải tương ứng. Nếu tên là alias hoặc function, chỉ kiểm tra đường dẫn tệp trong PATH sẽ chưa đủ để hiểu hành vi thực tế.

Bash cũng có cache đường dẫn đã tra cứu. Khi nghi một tệp thực thi đã bị di chuyển hoặc trạng thái tra cứu cũ không còn chính xác, có thể xem bằng `hash` và làm mới cache bằng `hash -r`. Tuy nhiên, **xóa cache không sửa được một PATH chứa thư mục không tin cậy**.

### 5.2. PowerShell và Windows có những quy tắc riêng

PowerShell có alias, function, cmdlet và external application. Dùng:

```powershell
Get-Command git -All
Get-Command Get-Location -All
```

để quan sát các mục phù hợp với tên lệnh. Trên Windows, `PATHEXT` có thể ảnh hưởng việc khớp phần mở rộng của chương trình; các cơ chế gọi chương trình ngoài khác nhau còn có thể có **thứ tự tìm kiếm ngoài PATH**, ví dụ thư mục ứng dụng hoặc CWD theo API được sử dụng.

PowerShell thường yêu cầu ghi `.\tool.exe` để chủ động chạy một chương trình nằm trong CWD thay vì tự coi CWD là thư mục tìm chương trình khi nhập tên ngắn. Dù vậy, **đừng suy ra mọi lời gọi Win32 native đều có cùng quy tắc PowerShell**. Một ứng dụng có thể tự khởi chạy tiến trình khác bằng API Windows với quy tắc tìm kiếm riêng.

Trên Windows còn có rủi ro tìm và nạp thư viện (DLL) từ vị trí không tin cậy. Đó là **cơ chế riêng** so với việc shell phân giải tên lệnh qua PATH; không nên coi kiểm tra PATH là đã rà soát đầy đủ vấn đề DLL.

### 5.3. Tác vụ có đặc quyền cần cách nhìn khác

Một terminal cá nhân chạy dưới tài khoản người dùng và một tác vụ triển khai chạy dưới tài khoản dịch vụ có thể cùng gọi `tool` nhưng ảnh hưởng hoàn toàn khác nhau. Việc sử dụng `sudo`, service manager, scheduled task hoặc CI runner có thể thay đổi PATH và danh tính tiến trình theo chính sách riêng.

Một số cấu hình `sudo` có tùy chọn PATH được quản lý như `secure_path`; không thể mặc định rằng `sudo` luôn giữ nguyên PATH của người dùng hoặc luôn loại hết rủi ro. Cần kiểm tra chính sách vận hành thực tế.

Đặc biệt, không đưa thư mục do tài khoản quyền thấp kiểm soát vào PATH của tiến trình quyền cao. Khi chạy với quyền cao, ngay cả một tệp do chính tài khoản người dùng đặt vào cũng không nên mặc nhiên trở thành chương trình được tin cậy.

## 6. Kiểm tra phòng vệ trong Bash: quan sát, không thực thi tệp lạ

### 6.1. Kiểm tra cách phân giải tên chương trình

Giả sử ứng dụng dự kiến dùng `git`:

```bash
type -a git
command -v git
```

Hãy so sánh kết quả với **đường dẫn cài đặt đã được tổ chức phê duyệt**. Nếu lệnh được tìm thấy ở nơi không mong đợi, chưa vội chạy phiên bản ấy để “kiểm tra thử” khi chưa biết nguồn gốc.

Trong một ngữ cảnh PATH bị nghi xâm phạm, ngay cả việc gọi `ls`, `stat` hoặc `git --version` bằng **tên ngắn** cũng có thể tìm đến tệp không mong muốn. Vì vậy giai đoạn đầu nên sử dụng shell builtin để kiểm tra, hoặc chương trình ở đường dẫn tuyệt đối đã xác minh độc lập.

### 6.2. Rà soát từng thành phần PATH bằng Bash builtin

Ví dụ sau **không gọi chương trình ngoài**, chỉ tách PATH theo dấu `:` và kiểm tra sơ bộ bằng cú pháp Bash. Nó không sửa PATH, không chạy bất kỳ mục nào tìm thấy và không tạo tệp:

```bash
rest=$PATH
while :; do
    if [[ $rest == *:* ]]; then
        dir=${rest%%:*}
        rest=${rest#*:}
        is_last=0
    else
        dir=$rest
        is_last=1
    fi

    if [[ -z $dir ]]; then
        printf 'CANH BAO: thanh phan PATH rong (co the la CWD)\n'
    elif [[ $dir != /* ]]; then
        printf 'CANH BAO: thanh phan PATH tuong doi: %s\n' "$dir"
    elif [[ ! -d $dir ]]; then
        printf 'KHONG TIM THAY THU MUC: %s\n' "$dir"
    elif [[ -w $dir ]]; then
        printf 'CAN RA SOAT: tai khoan hien tai co the ghi: %s\n' "$dir"
    else
        printf 'Chua thay quyen ghi cua tai khoan hien tai: %s\n' "$dir"
    fi

    if (( is_last == 1 )); then
        break
    fi
done
```

**Giới hạn của phép kiểm tra `-w`:** nó chỉ kiểm tra khả năng ghi của danh tính hiện tại trong ngữ cảnh chạy đoạn mã; không trả lời “người dùng khác có thể ghi không?”. Một thư mục không ghi được bởi **bạn** vẫn có thể được ghi bởi **nhóm khác hoặc một tài khoản dịch vụ khác**. Ngoài ra, symbolic link, ACL, mount, các thư mục cha và cơ chế bảo mật bổ sung cần được kiểm tra riêng.

Đoạn mã cũng chỉ coi đường dẫn bắt đầu bằng `/` là tuyệt đối theo cú pháp Unix; không dùng để phân tích PATH trên Windows. Việc một mục được đánh dấu “chưa thấy quyền ghi” **không phải chứng nhận an toàn**.

### 6.3. Xác minh quyền và thư mục cha

Sau khi xác định các thư mục cần rà soát, sử dụng công cụ hệ thống **đáng tin và có sẵn trên máy** để quan sát quyền, chẳng hạn:

```bash
# Chỉ minh họa; xác minh công cụ ls/namei trước khi dùng:
ls -ld -- /opt/team-tools
namei -l -- /opt/team-tools/tool
```

Lệnh `ls -ld` cho biết owner, group và mode bits của thư mục. `namei -l` trên nhiều hệ Linux hiển thị các thành phần đường dẫn và quyền, hữu ích để phát hiện một thư mục cha có thể bị sửa. Trên macOS hoặc bản Unix khác, `namei` có thể không được cài; dùng công cụ tương ứng.

Nếu hệ thống có ACL, có thể cần `getfacl` hoặc công cụ ACL của nền tảng. Một tệp nằm sau symlink cần được xét **đích thật**, không chỉ đường dẫn mang tên thân thiện. Không dùng kết quả của một câu lệnh riêng lẻ để kết luận quyền hiệu lực của mọi tài khoản.

## 7. Kiểm tra phòng vệ trong PowerShell và Windows

### 7.1. Quan sát lệnh nào được chọn

```powershell
Get-Command git -All |
    Select-Object CommandType, Name, Source, Definition
```

Trên Windows có thể tham khảo thêm:

```powershell
where.exe git
```

`where.exe` giúp tìm các tệp khớp theo cơ chế của tiện ích Windows; nó không liệt kê đầy đủ alias, function và cmdlet mà PowerShell có thể ưu tiên. Không kết luận rằng một kết quả `where.exe` là toàn bộ cách mà PowerShell phân giải lệnh.

### 7.2. Liệt kê các thư mục PATH và xem quyền truy cập

Đoạn mã sau đọc danh sách PATH rồi kiểm tra sự tồn tại và ACL của từng thư mục; không ghi hoặc khởi chạy tệp từ các thư mục ấy:

```powershell
$pathSeparator = [string][IO.Path]::PathSeparator
$directories = $env:PATH -split [regex]::Escape($pathSeparator)

foreach ($directory in $directories) {
    if ([string]::IsNullOrWhiteSpace($directory)) {
        Write-Warning 'Phat hien thanh phan PATH rong: can kiem tra'
        continue
    }

    if (-not (Test-Path -LiteralPath $directory -PathType Container)) {
        Write-Warning "Khong tim thay thu muc: $directory"
        continue
    }

    Write-Output "Thu muc: $directory"
    Get-Acl -LiteralPath $directory |
        Select-Object Owner, Access
}
```

Trên Windows, `Get-Acl` cho biết owner và các mục cấp/từ chối quyền của đối tượng (thường gồm mục kế thừa). Một mục `Allow` cho nhóm rộng như `Users` hoặc `Everyone` với quyền sửa/tạo mục cần được phân tích trong bối cảnh token và cơ chế kế thừa. `Get-Acl` **không tự tính đầy đủ quyền hiệu lực của mọi tài khoản**; còn phải xem thành viên nhóm, deny ACE, quyền chia sẻ mạng, quyền trên thư mục cha và chính sách hệ thống.

Đối với một thư mục trên Windows, công cụ hệ thống `icacls` cũng có thể hiển thị ACL:

```powershell
# Thay duong dan bang thu muc co that, da duoc xac minh:
# icacls 'C:\Tools\bin'
```

Không sửa ACL theo phỏng đoán, đặc biệt không mở `Full Control` cho nhóm rộng chỉ để “giải quyết nhanh” lỗi chạy lệnh.

### 7.3. Khác biệt giữa Windows và Unix

| Điểm cần xem | Bash trên Unix/Linux | PowerShell trên Windows |
| --- | --- | --- |
| Dấu phân cách PATH thường gặp | `:` | `;` |
| Thành phần rỗng/CWD | Có thể được diễn giải là CWD; tránh dựa vào hành vi này. | Quy tắc phụ thuộc cơ chế tìm kiếm cụ thể; vẫn nên loại mục rỗng và tránh đường dẫn không rõ. |
| Quyền thư mục | Mode bits, nhóm, ACL và chính sách hệ thống | NTFS ACL, token, quyền chia sẻ và chính sách khác |
| Chẩn đoán tên lệnh | `type -a`, `command -v` | `Get-Command -All`, có thể thêm `where.exe` |
| Phân biệt chữ hoa/thường | Tên đường dẫn thường phân biệt chữ hoa/thường | Thường không phân biệt trên các hệ thống tệp Windows phổ biến, nhưng có ngoại lệ cấu hình |

Tính tương thích đa nền tảng yêu cầu kiểm tra môi trường thực tế. Không sao chép nguyên cú pháp PATH hoặc lệnh phân giải từ Bash sang PowerShell hay ngược lại.

## 8. Biện pháp giảm rủi ro khi viết script

### 8.1. Dùng đường dẫn chương trình được xác định rõ

Khi nhiệm vụ phải dùng một chương trình cụ thể, hãy cấu hình **đường dẫn tuyệt đối** tới bản cài đã được tổ chức kiểm soát:

```bash
#!/usr/bin/env bash
git_exe='/usr/bin/git'   # Vi du cho mot may Linux cu the

if [[ ! -f $git_exe || ! -x $git_exe ]]; then
    printf 'Khong co chuong trinh git du kien\n' >&2
    exit 1
fi

"$git_exe" --version
```

Ví dụ này giả định đường dẫn tồn tại và được kiểm soát trên hệ thống đích; nó không phù hợp nguyên xi với mọi hệ Linux/macOS. **Kiểm tra `-x` chỉ xác nhận một điều kiện thực thi, không chứng minh chương trình đáng tin**. Cần thêm chính sách quản lý cài đặt, ownership, quyền thư mục cha, tính toàn vẹn gói phát hành và các kiểm soát hệ thống.

Trong PowerShell:

```powershell
$GitExecutable = 'C:\Program Files\Git\cmd\git.exe'  # Vi du

if (-not (Test-Path -LiteralPath $GitExecutable -PathType Leaf)) {
    throw "Khong tim thay chuong trinh du kien: $GitExecutable"
}

& $GitExecutable --version
```

Toán tử gọi `&` xử lý đường dẫn có khoảng trắng; cần xác minh vị trí và nguồn chương trình trước khi thực thi. Đường dẫn này cũng chỉ là minh họa cho một bố cục cài đặt, không phải chuẩn bắt buộc của mọi máy Windows.

### 8.2. Dùng PATH tối thiểu trong tiến trình có yêu cầu cao

Khi phần mềm cần gọi chương trình bằng tên, có thể cấu hình PATH chỉ bao gồm **những thư mục đã kiểm soát**. Ví dụ minh họa trong Bash:

```bash
(
    # Chi dung neu /usr/bin va /bin da duoc xac minh tren may dich
    PATH='/usr/bin:/bin'
    export PATH
    command -v git || printf 'git khong nam trong PATH du kien\n' >&2
)
```

Nhóm `( ... )` tạo môi trường subshell để không sửa PATH của phiên cha. Danh sách phù hợp tùy hệ điều hành và cấu hình hệ thống; không có một PATH “an toàn mặc định” dùng được ở mọi máy. Đối với job CI hoặc service, cấu hình PATH nên nằm trong định nghĩa triển khai do người có thẩm quyền quản lý.

**Lưu ý:** PATH an toàn hơn không thay thế việc xác minh mã, signature/hash, quyền ghi, symlink hoặc cách chương trình đó gọi tiếp các công cụ khác.

### 8.3. Tách quyền xây dựng và quyền thực thi

Không để một job hoặc tài khoản ít tin cậy sửa thư mục công cụ mà bước triển khai đặc quyền sẽ sử dụng. Khi cần dùng sản phẩm build:

1. Sinh artifact trong workspace phù hợp với mức tin cậy của nguồn.
2. Kiểm tra nguồn gốc và tính toàn vẹn theo chính sách của tổ chức.
3. Phát hành vào vị trí mà chỉ chủ thể được ủy quyền mới có quyền sửa.
4. Gọi bằng đường dẫn đã được xác định hoặc từ PATH được kiểm soát.

Đây là nguyên tắc **phân tách người tạo dữ liệu và người có quyền quyết định mã được chạy**. Quy trình phát hành có thể có bước ký, hash, kiểm thử và phê duyệt, nhưng không nên chỉ dựa vào việc tên thư mục “trông có vẻ chuẩn”.

### 8.4. Tránh giải pháp mở quyền toàn bộ

Các biện pháp như `chmod -R 777` hoặc cấp `Everyone: Full Control` lên thư mục chứa công cụ thường làm vấn đề tệ hơn. Một thư mục trong PATH cần chính sách **ai được đọc, ai được thực thi và quan trọng nhất ai được thay thế chương trình**, chứ không phải cứ “mọi người đều có quyền” là tiện lợi.

Khi phải thay đổi quyền, nên xác định owner, nhóm có trách nhiệm quản lý và mức quyền tối thiểu. Việc sửa quyền trên tài nguyên thật phải được thực hiện bởi người có thẩm quyền theo chính sách hệ thống.

## 9. Quy trình xử lý khi phát hiện PATH không đáng tin

Giả sử phát hiện đường tìm kiếm của một tác vụ tự động có thư mục do nhóm bên ngoài quản lý. Không cần lập tức xóa dữ liệu hoặc chạy thử các tệp trong đó. Quy trình phòng vệ:

1. **Ghi lại ngữ cảnh tối thiểu:** shell/phiên bản, tài khoản/token, PATH của chính tiến trình bị ảnh hưởng và tên các lệnh cần dùng. Tránh ghi token, mật khẩu hoặc toàn bộ môi trường vào log.
2. **Xác định đường dẫn thực thi thực tế:** dùng công cụ phân giải lệnh của shell, lưu ý alias, function, cache, PATHEXT và cơ chế gọi lệnh native.
3. **Rà soát quyền ghi:** kiểm tra thư mục PATH, các thư mục cha, symlink/đích, ACL, nhóm người dùng và quyền chia sẻ mạng nếu có.
4. **Đánh giá ranh giới tin cậy:** chủ thể có thể sửa thư mục có được phép quyết định mã chạy dưới tài khoản đích không? Tác vụ có truy cập secret hoặc khả năng triển khai không?
5. **Hạn chế rủi ro:** tạm loại mục không được kiểm soát khỏi PATH của job, dùng chương trình ở đường dẫn được xác minh và kiểm tra tính toàn vẹn khi cần.
6. **Sửa tại nguồn cấu hình:** cập nhật môi trường CI/service, gói cài đặt hoặc chính sách phân quyền theo quy trình của tổ chức. Đánh giá lại sau sửa.

Nếu có dấu hiệu một chương trình **đã bị thay thế**, cần phối hợp quy trình ứng phó sự cố thay vì xóa dấu vết hoặc tự chạy chương trình nghi vấn. PATH chỉ giúp phát hiện một lớp nguy cơ; những cơ chế nạp thư viện, plugin hoặc script khác cũng cần được đánh giá theo phạm vi sự cố.

## 10. Phân biệt mức độ rủi ro qua tình huống

| Tình huống | Nhận định ban đầu |
| --- | --- |
| Người dùng cá nhân chạy công cụ do mình cài trong thư mục chỉ mình ghi được | Thường phù hợp với việc sử dụng cá nhân; vẫn cần tin nguồn công cụ. |
| Script quản trị gọi tên ngắn từ thư mục mọi người có thể ghi | Rủi ro cao; quyền thực thi và quyền kiểm soát thư mục không tương xứng. |
| CI phát hành dùng thư mục artifact từ job nhận mã chưa được xét duyệt | Cần tách mức tin cậy và kiểm soát artifact trước khi dùng làm chương trình. |
| Thư mục PATH do nhóm quản trị tin cậy cùng duy trì | Có thể chấp nhận theo mô hình vận hành, sau khi xác minh thành viên và quy trình sửa đổi. |
| PATH trỏ tới symlink có đích ghi được bởi người ngoài | Cần đánh giá đích và các thư mục cha; tên liên kết không tự tạo tin cậy. |
| Công cụ cài đúng trong thư mục an toàn nhưng process tự nạp DLL/plugin ở vị trí khác | Vẫn có rủi ro khác ngoài việc phân giải tên chương trình qua PATH. |

Đánh giá rủi ro luôn phụ thuộc **ai ghi được, ai chạy, chạy cái gì và được làm gì**. Không dùng một ngưỡng mode bits hoặc một tên thư mục đơn lẻ để kết luận tuyệt đối.

## 11. Bài tập tự kiểm tra

### Bài tập A — Nhận diện dấu hiệu nguy hiểm

Một hệ Unix có PATH:

```text
/home/shared/bin:/usr/bin:/bin
```

Thư mục `/home/shared/bin` cho phép nhiều tài khoản không thuộc đội vận hành tạo và xóa tệp. Một job triển khai đặc quyền gọi `report-tool` theo tên ngắn.

**Câu hỏi:** đâu là hai yếu tố nguy cơ chính? **Đáp án:** thư mục không tin cậy đứng trước trong PATH và job có đặc quyền cao hơn nhóm người có thể sửa nó. Cần xác định chương trình thực tế và chuyển job sang nguồn công cụ đã kiểm soát.

### Bài tập B — Sticky bit có đủ không?

Một người đề xuất thêm `/tmp` (mode `1777`) vào PATH của script quản trị vì thư mục này có sticky bit.

**Đáp án:** không nên. Sticky bit hạn chế một số thao tác xóa/đổi tên, nhưng không ngăn người khác tạo mục mới với tên chưa tồn tại. Thư mục tạm chia sẻ không trở thành kho chương trình đáng tin chỉ vì có sticky bit.

### Bài tập C — Chọn cách quan sát trên hai shell

Bạn cần biết lệnh `git` đang được phân giải thế nào.

```bash
type -a git
command -v git
```

```powershell
Get-Command git -All
```

**Câu hỏi:** các lệnh này chứng minh tệp được tìm thấy an toàn chưa? **Đáp án:** chưa. Chúng giúp xem cách phân giải; cần xác minh đường dẫn, quyền ghi, nguồn cài đặt và tính toàn vẹn theo mức độ rủi ro.

### Bài tập D — Quyền của thư mục hay quyền của tệp?

Một tệp thực thi được đặt chỉ đọc đối với người dùng khác, nhưng thư mục cha có quyền cho nhóm ngoài đổi tên hoặc xóa mục.

**Đáp án:** quyền chỉ đọc trên tệp chưa đủ. Khả năng thay đổi mục trong thư mục cha có thể cho phép thay thế đường dẫn mà shell sẽ tìm. Cần bảo vệ thư mục chứa và các điểm có thể điều hướng hoặc thay đổi trong chuỗi đường dẫn.

### Bài tập E — Có nên chỉnh PATH của cả máy?

Một script chỉ chạy một công cụ đã xác minh tại một vị trí cụ thể, nhưng người viết định thêm thư mục ấy vào PATH của toàn hệ thống.

**Đáp án:** chưa cần. Có thể gọi bằng đường dẫn tuyệt đối, hoặc cấu hình PATH ở phạm vi job/tiến trình nếu phải gọi theo tên. Thay đổi toàn hệ thống làm tăng phạm vi ảnh hưởng và cần quản trị, kiểm tra rõ ràng.

### Bài tập F — Đánh giá hai kiểu kiểm tra

Trong Bash, `[[ -w /opt/tools ]]` trả false. Có thể kết luận `/opt/tools` không ai khác ghi được?

**Đáp án:** không. Kiểm tra `-w` chỉ nói về khả năng ghi trong ngữ cảnh danh tính đang chạy; người dùng hoặc nhóm khác có thể có quyền mà bạn không có. Cần kiểm tra owner, nhóm, ACL, thư mục cha và chính sách hệ thống.

## 12. Checklist thiết kế an toàn

- **Nguồn thực thi:** lệnh có được gọi từ đường dẫn đã xác minh hay tên ngắn có thể bị che khuất? Có alias/function/shim nào tham gia không?
- **Thư mục tìm kiếm:** PATH có thành phần tương đối, thành phần rỗng, `.`, thư mục tạm, cache hoặc chia sẻ mà người ngoài ghi được không?
- **Quyền kiểm soát:** ai có thể tạo, đổi tên, thay thế tệp tại từng điểm tìm kiếm? Có symlink hoặc thư mục cha yếu hơn không?
- **Ranh giới đặc quyền:** người kiểm soát đường dẫn có thấp quyền hơn tiến trình gọi lệnh không? Script có secret, quyền phát hành hoặc khả năng sửa hệ thống không?
- **Phạm vi cấu hình:** có thể dùng đường dẫn tuyệt đối hoặc PATH của riêng job thay vì sửa PATH của mọi người không?
- **Bằng chứng kiểm tra:** đã quan sát cách phân giải lệnh ở đúng Bash/PowerShell, đúng người dùng và môi trường CI/service thực tế chưa?

**Kết luận:** một thư mục trong PATH không chỉ là một nơi đặt tệp; nó còn là một điểm mà shell có thể lựa chọn **mã sẽ được thực thi**. Bảo vệ đường tìm lệnh nghĩa là kiểm soát quyền ghi vào thư mục, các thành phần đường dẫn và chuỗi cung ứng công cụ; đồng thời giới hạn đặc quyền và kiểm tra chính xác chương trình được chọn. Làm được điều đó sẽ giảm rủi ro chạy nhầm lệnh và giúp việc tự động hóa Bash/PowerShell an toàn, dễ kiểm tra hơn.
