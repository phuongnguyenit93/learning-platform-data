# Quyền truy cập, chủ sở hữu và lỗi không đủ quyền

Hệ thống tệp không chỉ lưu nội dung file và directory. Nó còn quản lý **ai được phép đọc, ghi, thực thi, liệt kê hoặc thay đổi từng tài nguyên**. Khi chương trình mở một file hoặc tạo một thư mục, hệ điều hành thường kiểm tra danh tính và quyền của tiến trình gọi thao tác.

Ba khái niệm cần phân biệt:

- **Chủ sở hữu (owner):** user hoặc principal được gắn với tài nguyên theo metadata của hệ thống tệp.
- **Quyền truy cập (permissions):** tập thao tác được cho phép hoặc bị từ chối đối với một principal hoặc nhóm principal.
- **Danh tính hiệu lực (effective identity):** danh tính và tập quyền mà hệ điều hành dùng khi kiểm tra một thao tác cụ thể của tiến trình.

Một file có thể thuộc sở hữu của user A nhưng được group B đọc; một directory có thể cho phép tạo file mới dù người dùng không có quyền ghi vào một file con cụ thể; một process có thể có quyền đọc file nhưng không có quyền đi qua một directory trên đường dẫn. Vì vậy, lỗi permission cần được phân tích trên toàn bộ đường dẫn và ngữ cảnh thực thi.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Quyền hệ thống tệp được thực thi chủ yếu bởi hệ điều hành và filesystem; runtime, thư viện I/O và ứng dụng nhận kết quả, chuyển lỗi hoặc áp dụng thêm policy của riêng chúng.

## 1. Vì sao hệ thống tệp cần quyền truy cập?

Một hệ thống có nhiều user, process và dịch vụ cùng sử dụng tài nguyên. Nếu mọi process đều có thể đọc, ghi hoặc xóa mọi file, lỗi trong một chương trình có thể làm hỏng dữ liệu của chương trình khác, và dữ liệu riêng tư có thể bị lộ.

Quyền truy cập giúp:

- Giới hạn ai có thể đọc nội dung.
- Kiểm soát ai được thay đổi hoặc xóa file.
- Kiểm soát ai được tạo, đổi tên hoặc liệt kê mục trong directory.
- Hạn chế thực thi chương trình hoặc script.
- Chia sẻ dữ liệu có chủ đích giữa user, group hoặc service.
- Hỗ trợ phân vùng quyền giữa các thành phần của hệ thống.
- Giảm tác động khi một process bị lỗi hoặc bị xâm nhập.

Quyền là một phần của hợp đồng bảo mật giữa tiến trình, hệ điều hành và tài nguyên. Chương trình có thể yêu cầu thao tác, nhưng hệ điều hành quyết định có cho phép hay không dựa trên policy đang có hiệu lực.

## 2. Owner, group và những principal khác

Trên nhiều hệ thống tệp, một tài nguyên có thông tin về chủ sở hữu và nhóm sở hữu. Một số hệ thống còn hỗ trợ ACL (Access Control List) để gán quyền cho nhiều user hoặc group cụ thể.

Ở mức khái niệm:

- **Owner:** principal sở hữu tài nguyên.
- **Group:** nhóm được gắn với tài nguyên.
- **Other/everyone:** các principal còn lại theo cách phân loại của hệ thống.
- **ACL entry:** một mục quy định quyền cho user, group hoặc principal cụ thể.
- **Security token/credentials:** tập danh tính, group membership và đặc quyền của process/thread tại thời điểm kiểm tra.

~~~mermaid
flowchart TD
    P["Process yêu cầu I/O"]
    I["Danh tính và credentials hiệu lực"]
    R["Metadata và ACL của tài nguyên"]
    C["Access check"]
    A["Cho phép thao tác"]
    D["Từ chối thao tác"]
    P --> I
    I --> C
    R --> C
    C --> A
    C --> D
~~~

Owner không nhất thiết là người tạo file gần nhất, người đang mở file hoặc user đang chạy chương trình. Tài nguyên có thể được chuyển owner, tạo bởi service account, kế thừa từ directory hoặc được khôi phục từ backup.

## 3. Danh tính đăng nhập và danh tính hiệu lực

Một user đăng nhập có thể khởi chạy process, nhưng process không phải lúc nào cũng thực hiện thao tác bằng đúng một danh tính đơn giản. Hệ điều hành có thể dùng effective user ID, group ID, supplementary groups, access token, impersonation hoặc capability để quyết định quyền.

Trên hệ POSIX, cần phân biệt một số khái niệm:

- **Real user ID (RUID):** thường phản ánh user đã khởi chạy process.
- **Effective user ID (EUID):** danh tính thường được dùng trong nhiều access check.
- **Saved set-user-ID:** hỗ trợ một số chương trình chuyển đổi giữa danh tính hiệu lực và danh tính đã lưu.
- **Real/effective group ID:** các vai trò tương tự ở cấp group.
- **Supplementary groups:** những group bổ sung mà process là thành viên.

Trên Windows, access check thường dựa trên **access token** của thread hoặc process. Token có thể chứa user SID, group SID, privileges và các thuộc tính bảo mật khác. Thread có thể impersonate một identity khác trong một số tình huống, ví dụ service thay mặt client truy cập tài nguyên.

Do đó, câu hỏi đúng khi gặp lỗi không chỉ là “Tôi đăng nhập bằng user nào?” mà còn là “Thread/process đang dùng credentials nào khi gọi API này?”

## 4. Quyền kiểu POSIX: owner, group và other

Một mô hình phổ biến trên POSIX dùng ba lớp principal: owner, group và other. Mỗi lớp có thể có các quyền đọc (read), ghi (write) và thực thi/tìm kiếm (execute/search), thường được ký hiệu r, w và x.

Ví dụ một dòng quyền:

~~~text
-rw-r-----  1 alice  finance  2048  report.txt
~~~

Có thể đọc khái quát:

- Đây là file thông thường.
- Owner alice có quyền đọc và ghi.
- Group finance có quyền đọc.
- Other không có quyền đọc, ghi hoặc thực thi.
- Kích thước và timestamp là metadata khác, không phải permission.

Với directory, ý nghĩa của x khác với file thông thường: x thường cho phép search/traverse directory. Vì vậy, không thể đọc quyền directory giống hệt quyền file.

### 4.1. Cách biểu diễn số

Ba bit r, w, x có thể được biểu diễn bằng các giá trị 4, 2, 1. Cộng các giá trị tạo thành một chữ số octal cho mỗi lớp:

| Quyền | Giá trị |
| --- | ---: |
| read (r) | 4 |
| write (w) | 2 |
| execute/search (x) | 1 |
| Không có quyền | 0 |

Ví dụ:

- 7 = 4 + 2 + 1 = rwx.
- 6 = 4 + 2 = rw-.
- 5 = 4 + 1 = r-x.
- 4 = r--.

Mode 640 có nghĩa owner rw-, group r--, other --- đối với file thông thường. Đây là cách biểu diễn quyền mode; ACL bổ sung có thể làm kết quả access check phức tạp hơn.

## 5. Read, write và execute trên file

Với file thông thường, quyền cơ bản thường được hiểu như sau:

- **Read:** đọc nội dung file.
- **Write:** thay đổi nội dung hoặc truncate file theo API.
- **Execute:** yêu cầu hệ thống thực thi file như chương trình, nếu định dạng và policy cho phép.

Quyền execute không tự bảo đảm file chạy được. Nội dung phải có định dạng thực thi hợp lệ, interpreter phù hợp hoặc cơ chế loader hỗ trợ. Mount option, policy bảo mật, kiến trúc CPU và quyền của các dependency cũng có thể ảnh hưởng.

Ngược lại, một script có thể đọc được nhưng không có execute bit; một chương trình có execute bit nhưng người gọi không có quyền đọc theo một số cách thực thi hoặc filesystem policy. Cách kiểm tra thực tế phụ thuộc hệ điều hành và loại file.

## 6. Quyền trên directory có semantics riêng

Directory là cấu trúc ánh xạ tên thành entry. Quyền trên directory kiểm soát khả năng tra cứu và thay đổi các entry trong đó.

Trên POSIX, cách hiểu phổ biến:

- **Read (r):** liệt kê tên các entry trong directory.
- **Write (w):** thêm, xóa hoặc đổi tên entry, thường cần kết hợp với execute/search.
- **Execute (x):** search/traverse, tức có thể tra cứu entry theo tên hoặc đi qua directory trong đường dẫn.

Ví dụ, một user có thể biết chính xác tên file và có quyền đọc file, nhưng vẫn không mở được nếu thiếu search permission trên một directory cha.

~~~mermaid
flowchart TD
    A["/srv"]
    B["/srv/team"]
    C["/srv/team/report.txt"]
    A --> B
    B --> C
    U["Process cần mở report.txt"]
    U -->|"phải traverse/search"| A
    U -->|"phải traverse/search"| B
    U -->|"kiểm tra quyền file"| C
~~~

Để truy cập file qua một đường dẫn, hệ thống thường cần quyền search trên các directory thành phần và quyền phù hợp trên file đích. Một thư mục cha thiếu x có thể làm thao tác thất bại dù file cuối có mode cho phép đọc.

### 6.1. Xóa file cần quyền trên directory

Một nhầm lẫn phổ biến là cho rằng phải có write permission trên file mới xóa được file. Trên POSIX, xóa hoặc đổi tên một entry chủ yếu phụ thuộc quyền trên directory chứa entry đó, cùng các quy tắc bổ sung như sticky bit và policy filesystem.

Điều này có nghĩa user có thể không có quyền ghi nội dung file nhưng vẫn có thể xóa entry nếu directory cho phép và không có policy ngăn cản. Ngược lại, file có quyền ghi nhưng directory không cho phép thay đổi entry thì user vẫn không thể xóa hoặc đổi tên file.

## 7. Tạo file mới và umask

Khi tạo file hoặc directory, chương trình thường cung cấp mode mong muốn. **Umask** loại bỏ một số bit quyền khỏi mode được yêu cầu trước khi tài nguyên mới được tạo.

Ví dụ khái niệm trên POSIX:

~~~bash
umask 027
# Tạo file với mode yêu cầu 666:
# các bit bị umask loại bỏ, kết quả thông thường là 640.
# Tạo directory với mode yêu cầu 777:
# kết quả thông thường là 750.
~~~

Có thể hình dung:

~~~text
effective_mode = requested_mode AND NOT umask
~~~

Đây là mô hình bit cơ bản. ACL mặc định trên directory, filesystem và API tạo file có thể ảnh hưởng kết quả cuối cùng.

Umask không sửa quyền của file đã tồn tại. Nó tác động tới quyền ban đầu của tài nguyên mới được tạo trong process có umask tương ứng.

## 8. Set-group-ID và sticky bit trên directory

Ngoài ba nhóm rwx, mode POSIX có các bit đặc biệt.

- **setuid:** có semantics liên quan tới effective user identity khi thực thi file trên những hệ thống hỗ trợ; chi tiết phụ thuộc OS, filesystem và mount policy.
- **setgid:** trên directory, file mới có thể kế thừa group của directory thay vì group mặc định của process; directory con cũng có thể kế thừa bit theo quy tắc hệ thống.
- **sticky bit:** trên directory dùng chung, hạn chế ai có thể xóa hoặc đổi tên entry, thường cho phép owner của entry, owner của directory hoặc đặc quyền phù hợp thực hiện.

Ví dụ directory tạm dùng chung thường có mode dạng 1777: mọi user có thể tạo entry, nhưng sticky bit hạn chế việc xóa entry của người khác.

Không nên xem các bit đặc biệt là một cách cấp quyền tổng quát. Chúng thay đổi một số quy tắc cụ thể và cần được đánh giá cùng owner, group, ACL và policy hệ thống.

## 9. ACL: quyền chi tiết hơn mode bits

Mode bits chỉ có ba lớp owner/group/other. **Access Control List (ACL)** cho phép mô tả nhiều entry hơn, ví dụ cấp quyền đọc cho user A, quyền đọc/ghi cho group B và giới hạn một principal khác theo semantics của nền tảng.

Một ACL POSIX mở rộng có thể có các entry như:

~~~text
user::rw-
user:alice:r--
group::r--
group:finance:rw-
mask::rw-
other::---
~~~

Đây là ví dụ minh họa định dạng ACL; cách diễn giải effective permission phải xét cả ACL mask và các entry liên quan. ACL mask có thể giới hạn quyền hiệu lực của named user, named group và owning group entries.

ACL hữu ích khi cần chia sẻ file với nhiều nhóm hoặc user mà không muốn thay owner/group chính. Nhưng ACL cũng làm việc chẩn đoán phức tạp hơn vì mode bits nhìn thấy trong ls có thể phản ánh mask thay vì toàn bộ ý nghĩa của ACL.

## 10. Default ACL và quyền kế thừa

Một directory có thể có **default ACL** để quy định ACL ban đầu của entry mới được tạo bên trong. Điều này giúp các file mới tự động nhận quyền chia sẻ phù hợp với một nhóm dự án.

Cần phân biệt:

- **Access ACL:** quyền đang áp dụng cho chính tài nguyên.
- **Default ACL:** mẫu ACL được dùng khi tạo tài nguyên con trong directory.
- **Inheritance trên Windows:** ACE có thể được đánh dấu để kế thừa xuống file hoặc subdirectory theo quy tắc của DACL.

Kế thừa không có nghĩa mọi quyền của directory cha luôn được sao chép nguyên vẹn. Mode yêu cầu, umask, default ACL, flags kế thừa và thao tác tạo file có thể cùng ảnh hưởng kết quả.

Khi một file có quyền bất ngờ, hãy kiểm tra cả quyền hiện tại lẫn cơ chế kế thừa tại thời điểm tạo.

## 11. Windows security descriptor, access token và DACL

Trên Windows, quyền truy cập thường được mô tả bằng **security descriptor** của object. Một thành phần quan trọng là **DACL (Discretionary Access Control List)**, chứa các ACE (Access Control Entry) cho phép hoặc từ chối những quyền cụ thể đối với SID của user/group.

Access check thường so sánh yêu cầu thao tác với access token của thread/process và DACL của object:

~~~mermaid
flowchart TD
    T["Thread / process access token"]
    S["User SID, group SID, privileges"]
    O["Object security descriptor"]
    D["DACL và ACE"]
    C["Windows access check"]
    A["Granted access mask"]
    X["Access denied"]
    T --> S --> C
    O --> D --> C
    C --> A
    C --> X
~~~

Một DACL có thể có allow ACE và deny ACE; thứ tự và cách hệ thống đánh giá ACE có ý nghĩa. Không nên tự suy luận rằng chỉ cần thấy một allow entry là thao tác chắc chắn được phép. Deny ACE, group membership, inherited ACE, requested access mask, privileges và các policy khác đều có thể ảnh hưởng.

Windows còn có owner của object, nhưng owner không đồng nghĩa có toàn quyền đọc/ghi nội dung. Owner thường có một số quyền quản lý security descriptor theo quy tắc hệ thống; quyền truy cập nội dung vẫn phải được đánh giá riêng.

## 12. Owner không đồng nghĩa toàn quyền

Chủ sở hữu thường có khả năng thay đổi một số metadata hoặc policy quyền, nhưng không nên giả định owner luôn có thể thực hiện mọi thao tác trên mọi hệ thống.

Ví dụ:

- Owner của file có thể đổi mode hoặc ACL nếu policy cho phép.
- Owner có thể không ghi được nội dung nếu mode/DACL không cấp quyền ghi.
- File có thể nằm trên filesystem chỉ đọc.
- Policy MAC có thể từ chối dù DAC permission cho phép.
- File có thể bị khóa theo cơ chế chia sẻ hoặc đang chịu policy khác.
- Một số thuộc tính có thể chỉ thay đổi bởi administrator hoặc capability phù hợp.

Quyền sở hữu là một phần của access control model, không phải lời bảo đảm rằng mọi thao tác đều thành công.

## 13. Quyền hiệu lực và nhiều lớp kiểm tra

Một thao tác I/O có thể phải vượt qua nhiều lớp kiểm tra:

1. Danh tính hiệu lực của process/thread.
2. Owner, group, mode bits hoặc ACL của tài nguyên.
3. Quyền search/traverse trên từng directory trong path.
4. Quyền của handle hoặc access mask được cấp khi mở.
5. Filesystem mount options và trạng thái read-only.
6. Mandatory access control hoặc policy bảo mật bổ sung.
7. Container namespace, sandbox hoặc policy của môi trường chạy.
8. Quy tắc riêng của network filesystem hoặc storage service.

~~~mermaid
flowchart TD
    R["Yêu cầu I/O"]
    I["Identity / token"]
    P["Path traversal"]
    A["DAC: mode / ACL / DACL"]
    M["MAC / sandbox / mount policy"]
    H["Handle access và trạng thái tài nguyên"]
    G["Cho phép hoặc trả lỗi"]
    R --> I --> P --> A --> M --> H --> G
~~~

Sơ đồ biểu diễn các lớp có thể liên quan, không khẳng định mọi OS thực hiện đúng thứ tự tuyến tính này. Một số kiểm tra được kết hợp hoặc thực hiện ở thời điểm khác nhau.

## 14. Mandatory access control và policy bổ sung

**Discretionary access control (DAC)** thường cho phép owner hoặc principal có quyền quản lý thay đổi quyền truy cập. **Mandatory access control (MAC)** áp dụng policy do hệ thống hoặc administrator kiểm soát, có thể giới hạn truy cập ngay cả khi mode bits hoặc ACL thông thường cho phép.

Ví dụ:

- SELinux hoặc AppArmor trên một số hệ Linux.
- Windows integrity levels, restricted tokens hoặc policy bảo mật khác.
- Sandbox profile của ứng dụng.
- Policy của container runtime hoặc nền tảng triển khai.
- Policy của storage service hoặc network share.

Nếu chmod hoặc sửa ACL mà lỗi vẫn còn, hãy xem log và policy của lớp bảo mật bổ sung. Không nên vô hiệu hóa MAC hoặc sandbox chỉ để làm một thao tác chạy được; trước hết cần xác định policy nào đang từ chối và điều chỉnh quyền ở mức tối thiểu phù hợp.

## 15. Quyền của file và quyền của handle đã mở

Cần phân biệt quyền được kiểm tra khi mở tài nguyên với quyền của handle đã được cấp.

Trên nhiều hệ thống, thao tác open thực hiện access check và tạo descriptor/handle có quyền cụ thể. Những thao tác sau đó sử dụng handle này theo quyền và trạng thái được cấp, không nhất thiết kiểm tra lại toàn bộ mode bits hoặc DACL theo cách giống lúc open.

Điều này dẫn tới một số hệ quả:

- Đổi mode hoặc ACL sau khi file đã được mở không nhất thiết thu hồi ngay quyền của mọi handle đang tồn tại.
- Một handle mở chỉ đọc không tự trở thành handle ghi khi mode file được nới rộng.
- Đóng rồi mở lại có thể tạo kết quả access check khác.
- Hành vi cụ thể phụ thuộc OS, loại object, filesystem và API.

Vì vậy, thay đổi permission không phải lúc nào cũng là cách thu hồi tức thời mọi quyền truy cập đã cấp. Nếu cần revoke quyền đang sử dụng, phải hiểu semantics của handle, process và cơ chế quản lý session/connection tương ứng.

## 16. Quyền truy cập và lỗi không đủ quyền

Một thao tác có thể thất bại vì nhiều lý do. Các hệ điều hành và API có mã lỗi khác nhau, nhưng một số nhóm phổ biến là:

- **Permission denied / access denied:** danh tính hiện tại không có quyền cần thiết hoặc policy từ chối.
- **Read-only filesystem/device:** tài nguyên hoặc mount không cho ghi.
- **Not found:** tên hoặc một thành phần của path không tồn tại, hoặc hệ thống cố tình không tiết lộ sự tồn tại.
- **Not a directory:** một thành phần path cần là directory nhưng thực tế không phải.
- **Too many open files/handles:** process hoặc hệ thống chạm giới hạn tài nguyên.
- **Sharing violation / file in use:** xung đột chế độ chia sẻ hoặc khóa, không nhất thiết là permission.
- **Operation not permitted:** thao tác bị cấm bởi quyền/đặc quyền hoặc policy cụ thể; trên POSIX thường có thể khác với EACCES.

Không nên gộp tất cả thành “không đủ quyền”. Cần giữ nguyên mã lỗi và ngữ cảnh API để phân biệt permission, path, resource limit, lock và trạng thái thiết bị.

## 17. EACCES, EPERM và các lỗi thường gặp trên POSIX

Trên POSIX, một số lỗi phổ biến:

- **EACCES:** quyền truy cập bị từ chối, ví dụ thiếu quyền đọc file hoặc search directory.
- **EPERM:** thao tác không được phép theo đặc quyền hoặc quy tắc cụ thể, chẳng hạn thay đổi thuộc tính mà process không có quyền.
- **EROFS:** filesystem được mount read-only.
- **ENOENT:** không tìm thấy path hoặc một thành phần.
- **ENOTDIR:** thành phần path không phải directory như yêu cầu.
- **EMFILE:** process đã đạt giới hạn file descriptor.
- **ENFILE:** hệ thống đạt giới hạn file table.
- **EBUSY:** tài nguyên đang bận hoặc không thể thực hiện thao tác trong trạng thái hiện tại.

Mã lỗi và điều kiện phát sinh phụ thuộc syscall, filesystem và OS. Một số hệ thống có thể dùng lỗi khác hoặc cố tình trả cùng một lỗi để tránh tiết lộ thông tin về tài nguyên.

## 18. Access denied trên Windows không nhất thiết là DACL

Windows có nhiều mã lỗi liên quan tới truy cập. Access denied có thể xuất phát từ DACL, access token, privilege, integrity level, sharing mode, policy bảo mật hoặc trạng thái tài nguyên.

Cần phân biệt:

- Quyền đọc/ghi được yêu cầu khi mở handle.
- Share mode quyết định những kiểu truy cập đồng thời khác có được phép hay không.
- File đang bị process khác mở với chế độ chia sẻ không tương thích có thể gây sharing violation.
- UAC/elevation ảnh hưởng token và quyền hiệu lực.
- ACL kế thừa hoặc deny ACE có thể làm kết quả khác dự kiến.
- Antivirus, endpoint protection hoặc policy hệ thống có thể chặn thao tác.

Một file đang được mở độc quyền có thể gây lỗi sharing violation dù ACL cho phép user đọc/ghi. Thay đổi ACL không nhất thiết giải quyết được xung đột share mode.

## 19. TOCTOU: quyền có thể thay đổi giữa kiểm tra và sử dụng

**Time-of-check to time-of-use (TOCTOU)** là lỗi xảy ra khi chương trình kiểm tra một điều kiện, rồi sử dụng tài nguyên sau đó, nhưng trạng thái tài nguyên hoặc đường dẫn đã thay đổi giữa hai thời điểm.

Ví dụ:

1. Chương trình kiểm tra path có trỏ tới file được phép.
2. Một process khác thay symlink hoặc thay entry trong directory.
3. Chương trình mở path sau đó.
4. Tài nguyên được mở có thể khác tài nguyên đã kiểm tra.

~~~mermaid
sequenceDiagram
    participant A as Process A
    participant F as Filesystem namespace
    participant B as Process B
    A->>F: Kiểm tra path và permission
    F-->>A: File X hợp lệ
    B->>F: Thay entry hoặc symlink
    A->>F: Open path
    F-->>A: Có thể mở file Y
    Note over A,B: Check và use không còn áp dụng cho cùng object
~~~

Cách giảm rủi ro:

- Dùng API mở tài nguyên rồi kiểm tra trên handle đã mở khi có thể.
- Dùng thao tác tương đối với directory handle để giới hạn path traversal.
- Tránh kiểm tra path rồi mở path bằng hai bước tách rời trong thư mục có thể bị user không tin cậy sửa.
- Dùng exclusive create hoặc flags chống theo symlink khi phù hợp và được hỗ trợ.
- Giữ quyền ghi vào directory nhạy cảm ở mức tối thiểu.
- Không tin path đã được chuẩn hóa nếu namespace có thể thay đổi.

## 20. Quyền trên network filesystem và storage service

Khi file nằm trên NFS, SMB hoặc storage service, access check có thể liên quan tới cả client và server.

Một số yếu tố:

- User/group ID mapping giữa client và server.
- Credential hoặc ticket được gửi tới server.
- ACL của server và quyền share.
- Mount option và cache metadata/quyền.
- Identity mapping trong domain hoặc directory service.
- Quyền của service account đang chạy ứng dụng.
- Policy bucket/object hoặc access policy của storage API.

Một file có thể đọc được trên máy này nhưng bị từ chối trên máy khác do ID mapping hoặc credential khác. Quyền hiển thị ở client không nhất thiết phản ánh toàn bộ policy cuối cùng ở server.

Khi điều tra, hãy kiểm tra identity ở cả client lẫn server, mount/share permission, ACL thực tế và log phía storage.

## 21. Quyền trong container và namespace

Container thường dùng kernel của host nhưng có thể có user namespace, mount namespace, capability set và filesystem mapping riêng. UID/GID nhìn thấy trong container có thể được ánh xạ sang ID khác ở host.

Do đó:

- User có UID 1000 trong container không nhất thiết là UID 1000 trên host.
- Bind mount giữ permission và ownership của filesystem nguồn theo mapping và policy liên quan.
- Root trong container không mặc nhiên có mọi quyền trên host.
- Capability bị loại bỏ có thể khiến thao tác quản trị thất bại.
- Read-only mount có thể chặn ghi dù file mode cho phép.
- Security profile của container có thể từ chối syscall hoặc truy cập tài nguyên.

Nếu process trong container gặp EACCES, hãy kiểm tra UID/GID hiệu lực, supplementary groups, mapping namespace, ownership trên host, mount flags và security profile. Chỉ đổi chmod rộng trên host có thể tạo rủi ro mà không giải quyết đúng nguyên nhân.

## 22. Chẩn đoán lỗi permission theo từng bước

Khi một thao tác I/O trả access denied, hãy thu thập dữ liệu trước khi thay quyền.

1. **Xác định thao tác thất bại:** open, read, write, create, rename, delete, execute hay metadata update.
2. **Giữ nguyên mã lỗi:** EACCES, EPERM, EROFS, sharing violation hoặc mã tương đương.
3. **Xác định identity hiệu lực:** UID/GID/groups hoặc access token của thread/process.
4. **Kiểm tra toàn bộ path:** quyền search/traverse của từng directory cha và quyền trên object đích.
5. **Kiểm tra owner/group/mode:** xác định class quyền áp dụng cho caller.
6. **Kiểm tra ACL:** named entries, mask, inherited entries hoặc deny ACE.
7. **Kiểm tra handle:** quyền đã yêu cầu lúc open, trạng thái đóng và share mode.
8. **Kiểm tra policy khác:** read-only mount, MAC, sandbox, container và network share.
9. **Kiểm tra race:** path có bị thay đổi giữa check và use không?
10. **Thử lại bằng quyền tối thiểu đã xác định:** không cấp quyền rộng chỉ để che lỗi.

### 22.1. Công cụ quan sát trên Linux/POSIX

~~~bash
# Danh tính và group của process hiện tại
id

# Quyền và owner của file
ls -l /srv/team/report.txt

# Kiểm tra từng thành phần của path (nếu công cụ có)
namei -l /srv/team/report.txt

# ACL của tài nguyên
getfacl /srv/team/report.txt

# Metadata cơ bản
stat /srv/team/report.txt
~~~

Các công cụ có thể không được cài đặt hoặc không có cùng options trên mọi hệ POSIX. Đối với process khác, cần kiểm tra credentials của chính process đó thay vì chỉ chạy id trong shell hiện tại.

### 22.2. Công cụ quan sát trên Windows

~~~text
whoami /all
icacls C:\data\report.txt
~~~

Có thể dùng công cụ quản trị hoặc Process Explorer để xem token, handle và trạng thái truy cập khi cần. Cần phân biệt quyền NTFS với quyền share SMB; truy cập qua network share có thể chịu cả hai lớp.

## 23. Sửa quyền theo nguyên tắc least privilege

Khi đã xác định nguyên nhân, chỉ thay đổi đúng quyền cần thiết.

Ví dụ trên POSIX:

~~~bash
# Chỉ owner đọc/ghi, group chỉ đọc, other không có quyền
chmod 640 report.txt

# Đổi owner và group khi có quyền quản trị phù hợp
chown alice:finance report.txt

# Cấp quyền đọc cho một user cụ thể qua ACL
setfacl -m u:bob:r-- report.txt
~~~

Ví dụ trên Windows:

~~~text
icacls C:\data\report.txt /grant DOMAIN\User:(R)
~~~

Đây là ví dụ minh họa; cú pháp, quyền cần có và semantics phụ thuộc OS, shell, filesystem và policy. Trước khi thay đổi hàng loạt, hãy kiểm tra phạm vi path, quyền kế thừa và tác động lên file con.

Tránh các cách sửa quá rộng như cấp quyền ghi cho everyone hoặc thay toàn bộ cây thư mục thành quyền mở. Điều đó có thể làm lộ dữ liệu hoặc cho phép sửa/xóa tài nguyên ngoài mục tiêu.

## 24. Vì sao chmod hoặc chạy bằng administrator không phải lúc nào cũng giải quyết được?

Nếu chmod đã cấp quyền mà thao tác vẫn thất bại, có thể nguyên nhân nằm ở:

- Directory cha thiếu search permission.
- ACL mask giới hạn quyền hiệu lực.
- ACL có deny hoặc inherited entry.
- Filesystem được mount read-only.
- MAC policy hoặc sandbox từ chối.
- Container UID/GID mapping không khớp.
- Network share hoặc server policy từ chối.
- File đang bị giữ theo share mode/lock.
- Handle đã mở trước đó với access mask khác.
- Đường dẫn bị thay đổi do TOCTOU.
- Thao tác cần capability/privilege khác với quyền đọc/ghi thông thường.

Chạy bằng administrator/root có thể thay đổi access check nhưng không phải giải pháp thiết kế. Quyền cao làm tăng phạm vi tác động của lỗi và có thể che khuất identity hoặc policy thực tế của service.

## 25. Ghi log và quan sát permission failure

Log hữu ích cần ghi đủ ngữ cảnh để điều tra nhưng tránh tiết lộ dữ liệu nhạy cảm.

Nên ghi:

- Operation: open/read/write/rename/delete/execute.
- Resource path hoặc resource ID đã được lọc theo policy.
- Process/service identity và user context phù hợp.
- Error code gốc và API trả lỗi.
- Thời điểm, request ID và correlation ID.
- Mount, share hoặc container context nếu liên quan.
- Resource handle state hoặc operation stage nếu có.
- Policy decision/log từ MAC hoặc storage server khi được phép.

Không nên chỉ ghi “permission denied” rồi bỏ mã lỗi, path hoặc operation. Cũng không nên log access token, credential, secret hoặc nội dung file.

## 26. Những nhầm lẫn cần tránh

**“Owner luôn có toàn quyền.”** Không. Owner có thể quản lý một số metadata nhưng quyền đọc/ghi nội dung vẫn phụ thuộc mode, ACL và policy khác.

**“Có quyền đọc file là mở được file.”** Không. Còn cần search/traverse trên các directory trong đường dẫn và có thể chịu thêm policy khác.

**“Muốn xóa file phải có write permission trên file.”** Không nhất thiết. Trên POSIX, quyền thay đổi entry thường nằm ở directory chứa file, cùng sticky bit và policy bổ sung.

**“chmod là đủ để sửa mọi lỗi access denied.”** Không. ACL, MAC, mount, container, share mode và identity hiệu lực cũng có thể từ chối.

**“Root hoặc administrator luôn bỏ qua mọi policy.”** Không. Capability, MAC, protected resource, remote server và policy riêng vẫn có thể giới hạn thao tác.

**“Quyền trên file được kiểm tra lại giống nhau ở mọi lần read/write.”** Không. Access check khi open và quyền của handle đang tồn tại có semantics riêng; thay đổi ACL không nhất thiết thu hồi mọi handle đã cấp.

**“Access denied nghĩa là file không tồn tại.”** Không. Đây là các nhóm lỗi khác nhau, dù một số hệ thống có thể che giấu sự tồn tại bằng cách trả lỗi chung.

**“Read-only và permission denied là một.”** Không. Filesystem hoặc mount có thể chỉ đọc dù mode bits cho phép ghi.

**“Sharing violation là lỗi ACL.”** Không nhất thiết. Nó có thể do chế độ chia sẻ hoặc lock không tương thích.

**“Chạy chương trình bằng quyền cao là cách sửa đúng.”** Không. Cần xác định principal và quyền tối thiểu mà thao tác cần.

## 27. Ghi nhớ

**Owner** xác định principal sở hữu tài nguyên. **Permissions** mô tả những thao tác được phép. **Effective identity** là danh tính và credentials mà hệ điều hành dùng khi kiểm tra truy cập.

Khi xử lý quyền hệ thống tệp, hãy nhớ:

1. **Xác định đúng principal:** user đăng nhập, effective UID/GID, supplementary groups hoặc Windows access token có thể khác nhau.
2. **Đọc đúng mô hình quyền:** POSIX mode bits/ACL và Windows DACL/ACE có semantics riêng.
3. **Kiểm tra toàn bộ path:** directory search/traverse cũng quan trọng như quyền trên file đích.
4. **Hiểu ownership và handle:** owner không mặc nhiên toàn quyền; handle đã mở có access rights và lifetime riêng.
5. **Phân biệt lỗi:** permission denied, operation not permitted, read-only filesystem, not found và sharing violation không đồng nghĩa.
6. **Xem policy bổ sung:** MAC, sandbox, container, network share và mount options có thể tác động.
7. **Sửa theo least privilege:** chỉ cấp quyền cần thiết, đúng principal và đúng phạm vi.
8. **Tránh TOCTOU:** ưu tiên thao tác trên handle đã mở và protocol phù hợp khi path có thể bị thay đổi.

Quyền truy cập và ownership là một phần của cơ chế bảo vệ tài nguyên mà hệ điều hành cung cấp cho chương trình. Hiểu đúng chúng giúp runtime và ứng dụng phân biệt lỗi I/O, tránh cấp quyền quá rộng và quản lý file/directory an toàn trong phần mềm nói chung, không phụ thuộc ngôn ngữ lập trình.
