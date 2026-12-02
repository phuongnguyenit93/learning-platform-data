# Cách ly tiến trình, mức đặc quyền và kiểm tra quyền truy cập tài nguyên

Một hệ điều hành có thể chạy đồng thời nhiều chương trình, mỗi chương trình xử lý dữ liệu và sử dụng tài nguyên riêng. Nếu một tiến trình có thể tùy ý đọc bộ nhớ của tiến trình khác, ghi vào vùng nhớ kernel hoặc mở mọi tệp trên máy, một lỗi nhỏ trong ứng dụng có thể trở thành sự cố toàn hệ thống. Hệ điều hành vì vậy phải tạo **ranh giới cách ly**, giới hạn những thao tác mà mỗi tiến trình được phép thực hiện và kiểm tra quyền trước khi cho truy cập tài nguyên.

Ba cơ chế nền tảng phối hợp với nhau:

- **Cách ly tiến trình** tách không gian địa chỉ và trạng thái thực thi để các tiến trình không tùy ý tác động lẫn nhau.
- **Mức đặc quyền** phân biệt mã ứng dụng thông thường với mã có quyền điều khiển phần cứng và cấu trúc cốt lõi của hệ điều hành.
- **Kiểm tra quyền truy cập** xác định chủ thể nào được phép thực hiện hành động nào trên tài nguyên cụ thể.

Các cơ chế này không hoạt động độc lập. CPU cung cấp chế độ thực thi và cơ chế bảo vệ bộ nhớ; kernel quản lý danh tính, tài nguyên và quyết định truy cập; ứng dụng phải sử dụng đúng giao diện hệ điều hành và tuân thủ nguyên tắc đặc quyền tối thiểu.

## 1. Vì sao cần cách ly tiến trình?

Một tiến trình (*process*) là môi trường thực thi được hệ điều hành quản lý. Nó có trạng thái CPU, không gian địa chỉ và các tài nguyên như tệp đang mở, socket, vùng nhớ ánh xạ và thông tin bảo mật.

Nếu nhiều tiến trình cùng chạy, hệ điều hành cần ngăn các lỗi hoặc hành động của tiến trình này làm hỏng tiến trình khác. Ví dụ:

- Một ứng dụng xử lý ảnh ghi nhầm vào vùng nhớ của trình duyệt.
- Một chương trình bị khai thác cố đọc dữ liệu trong bộ nhớ của ứng dụng ngân hàng.
- Một tiến trình người dùng cố ghi vào bảng trang hoặc vùng nhớ kernel.
- Một dịch vụ bị xâm nhập cố mở tệp bí mật mà danh tính của nó không có quyền đọc.
- Một chương trình chiếm quá nhiều CPU hoặc bộ nhớ khiến các dịch vụ khác không còn tài nguyên.

Cách ly không chỉ bảo vệ tính bí mật. Nó còn bảo vệ tính toàn vẹn và tính sẵn sàng của hệ thống:

- **Confidentiality (bí mật):** ngăn chủ thể không được phép đọc dữ liệu.
- **Integrity (toàn vẹn):** ngăn chủ thể không được phép sửa đổi dữ liệu hoặc cấu hình.
- **Availability (sẵn sàng):** hạn chế một tiến trình chiếm dụng tài nguyên đến mức làm hệ thống hoặc dịch vụ khác không hoạt động.

Không có một cơ chế duy nhất giải quyết cả ba mục tiêu. Cách ly bộ nhớ, quyền tệp, giới hạn tài nguyên và kiểm soát đặc quyền bổ sung cho nhau.

## 2. Cách ly không gian địa chỉ

Mỗi tiến trình thông thường có **không gian địa chỉ ảo** (*virtual address space*) riêng. Khi tiến trình đọc hoặc ghi một địa chỉ ảo, MMU (Memory Management Unit) dùng bảng trang do kernel quản lý để dịch địa chỉ đó sang địa chỉ vật lý và kiểm tra quyền truy cập.

Hai tiến trình có thể cùng sử dụng một giá trị địa chỉ ảo, chẳng hạn 0x400000, nhưng giá trị này có thể ánh xạ đến hai trang RAM vật lý khác nhau. Vì vậy, con trỏ của tiến trình A không tự động cho phép A đọc vùng nhớ của tiến trình B.

    Tiến trình A                  Tiến trình B
    Virtual address space         Virtual address space
    0x400000                      0x400000
         |                             |
         v                             v
       MMU                           MMU
         |                             |
         v                             v
    Trang vật lý A                Trang vật lý B

Sơ đồ là mô hình khái niệm. Trên thực tế, MMU sử dụng trạng thái bảng trang tương ứng với tiến trình hoặc không gian địa chỉ hiện tại; kernel điều khiển việc chuyển đổi khi lập lịch tiến trình.

### 2.1. Bảng trang và quyền trang

Mỗi mục bảng trang (*page table entry – PTE*) có thể chứa thông tin như:

- Trang ảo ánh xạ đến khung trang vật lý nào.
- Trang có hiện diện trong RAM hay không.
- Trang có được đọc, ghi hoặc thực thi hay không.
- Trang thuộc quyền truy cập user hay chỉ supervisor/kernel.
- Các thuộc tính cache hoặc trạng thái quản lý khác.

Khi CPU thực hiện truy cập, MMU kiểm tra quyền trước khi cho phép thao tác. Nếu tiến trình người dùng cố ghi vào trang chỉ đọc hoặc truy cập trang chỉ dành cho kernel, phần cứng phát sinh exception/fault để kernel xử lý.

Một số hệ điều hành dùng các thuộc tính như NX/XD (No-eXecute) để ngăn thực thi mã từ những trang dữ liệu. Kết hợp quyền đọc/ghi/thực thi giúp giảm nguy cơ dữ liệu bị biến thành mã thực thi hoặc mã bị ghi đè trái phép.

### 2.2. Page fault không phải lúc nào cũng là lỗi bảo mật

Page fault xảy ra khi truy cập không thể được hoàn tất trực tiếp bằng ánh xạ hiện tại. Có nhiều nguyên nhân:

- Trang hợp lệ chưa được nạp vào RAM và cần được đưa từ bộ nhớ lưu trữ vào.
- Trang thuộc cơ chế copy-on-write và cần tạo bản sao trước khi ghi.
- Trang chưa được ánh xạ hoặc quyền truy cập không hợp lệ.
- Tiến trình truy cập địa chỉ không hợp lệ.

Kernel phân loại fault. Nếu có thể xử lý hợp lệ, chẳng hạn nạp trang hoặc tạo bản sao copy-on-write, lệnh có thể được tiếp tục. Nếu truy cập vi phạm quyền hoặc địa chỉ không hợp lệ, hệ điều hành có thể gửi tín hiệu hoặc kết thúc tiến trình theo chính sách.

### 2.3. Chia sẻ bộ nhớ có kiểm soát

Cách ly không có nghĩa các tiến trình tuyệt đối không thể chia sẻ dữ liệu. Kernel có thể ánh xạ cùng một vùng nhớ vào nhiều không gian địa chỉ khi chương trình yêu cầu shared memory hoặc memory-mapped file.

Ví dụ, hai tiến trình có thể cùng ánh xạ một vùng nhớ dùng chung để trao đổi dữ liệu. Quyền truy cập và vòng đời vùng nhớ do hệ điều hành quản lý; ứng dụng vẫn cần mutex, semaphore, atomic operation hoặc giao thức đồng bộ để tránh race condition.

Shared memory là một ngoại lệ được cấp phép có chủ đích. Nó không đồng nghĩa tiến trình được phép đọc mọi vùng nhớ của tiến trình khác.

## 3. Mức đặc quyền của CPU

CPU có các chế độ thực thi với quyền khác nhau. Mã chạy ở mức đặc quyền cao có thể thực hiện những thao tác mà mã thông thường không được phép, chẳng hạn thay đổi cấu hình bộ nhớ, điều khiển thiết bị hoặc xử lý ngắt.

Khái niệm tổng quát:

- **User mode:** chế độ dành cho ứng dụng thông thường, bị giới hạn quyền truy cập phần cứng và vùng nhớ kernel.
- **Kernel/supervisor mode:** chế độ dành cho kernel và một số thành phần hệ thống được tin cậy, có quyền thực hiện thao tác quản lý hệ thống.

Khi ứng dụng cần dịch vụ đặc quyền, nó yêu cầu kernel thông qua system call. CPU chuyển sang chế độ phù hợp, kernel xác thực tham số và quyền, thực hiện thao tác rồi trả kết quả về user mode.

### 3.1. Ring trên x86

Kiến trúc x86 định nghĩa các mức đặc quyền gọi là **protection rings**, thường được đánh số từ ring 0 đến ring 3:

| Ring | Mức quyền khái quát | Cách dùng phổ biến |
|---:|---|---|
| 0 | Đặc quyền cao nhất | Kernel |
| 1 và 2 | Mức trung gian | Ít được hệ điều hành phổ thông hiện đại dùng cho kernel subsystem |
| 3 | Đặc quyền thấp nhất | Ứng dụng người dùng |

Nhiều hệ điều hành phổ biến chỉ dùng ring 0 và ring 3 trong mô hình thực thi thông thường. Không nên suy ra rằng mọi hệ điều hành phải sử dụng đủ cả bốn ring.

### 3.2. Exception level trên ARM

Kiến trúc ARM A-profile dùng các **Exception Levels (EL)**:

- EL0: ứng dụng người dùng.
- EL1: hệ điều hành/kernel thông thường.
- EL2: hypervisor, nếu nền tảng sử dụng ảo hóa ở mức này.
- EL3: phần mềm monitor bảo mật hoặc firmware quản lý chuyển đổi giữa các thế giới bảo mật trên hệ thống có TrustZone.

EL2 và EL3 không phải lúc nào cũng được dùng trong mọi thiết bị. Số lượng và vai trò exception level phụ thuộc profile ARM, cấu hình phần cứng và thiết kế hệ thống.

### 3.3. Vì sao ứng dụng không chạy ở kernel mode?

Nếu mọi ứng dụng đều chạy với quyền kernel, một lỗi con trỏ hoặc lỗi ghi bộ nhớ có thể làm hỏng cấu trúc quản lý bộ nhớ, lịch CPU hoặc driver thiết bị. Chạy ứng dụng ở user mode giới hạn phạm vi ảnh hưởng của nhiều lỗi.

Mức đặc quyền là một lớp bảo vệ phần cứng. Kernel vẫn phải kiểm tra quyền ở mức phần mềm, vì CPU không tự biết người dùng nào được đọc tệp nào hoặc tiến trình nào được mở socket quản trị.

## 4. System call: đi qua ranh giới user-kernel

Ứng dụng không trực tiếp thực hiện mọi thao tác hệ thống. Nó gọi **system call** để yêu cầu kernel thực hiện các dịch vụ như:

- Mở, đọc, ghi và đóng tệp.
- Tạo tiến trình hoặc luồng.
- Cấp phát và ánh xạ bộ nhớ.
- Tạo socket và gửi/nhận dữ liệu.
- Thiết lập quyền, danh tính hoặc cấu hình tài nguyên theo quyền được cấp.

Luồng xử lý khái quát:

1. Ứng dụng chuẩn bị mã system call và các tham số.
2. Lệnh chuyển đặc quyền (hoặc cơ chế trap tương ứng) chuyển CPU từ user mode sang kernel mode.
3. Kernel xác định system call được yêu cầu và kiểm tra tham số.
4. Kernel kiểm tra danh tính, quyền và trạng thái tài nguyên.
5. Kernel thực hiện thao tác hoặc trả lỗi.
6. CPU trở về user mode và ứng dụng nhận kết quả.

    Ứng dụng (user mode)
          |
          | system call
          v
    Ranh giới đặc quyền
          |
          v
    Kernel kiểm tra và thực hiện
          |
          | kết quả / lỗi
          v
    Ứng dụng (user mode)

System call không phải một lời gọi hàm thông thường. Nó tạo chuyển đổi có kiểm soát sang kernel. API thư viện như open hoặc read có thể thực hiện thêm công việc ở user space trước khi gọi system call thực tế.

### 4.1. Vì sao kernel phải kiểm tra tham số?

Ứng dụng không đáng tin cậy có thể truyền con trỏ sai, độ dài quá lớn, file descriptor không hợp lệ hoặc tham số được thiết kế để vượt giới hạn. Kernel phải kiểm tra và sao chép dữ liệu từ user space theo quy tắc an toàn, tránh tin tưởng trực tiếp vào dữ liệu mà ứng dụng cung cấp.

Ví dụ, một system call ghi dữ liệu cần xác minh file descriptor có hợp lệ và tiến trình có quyền ghi hay không. Kernel cũng cần xử lý trường hợp vùng nhớ người dùng không thể đọc được hoặc bị thay đổi trong quá trình thao tác.

## 5. Danh tính tiến trình và người dùng

Kernel cần biết tiến trình đang hành động với danh tính nào để quyết định quyền truy cập. Trên hệ Unix-like, mỗi tiến trình thường có:

- **UID (User ID):** định danh người dùng thực hoặc hiệu lực tùy trường hợp.
- **GID (Group ID):** định danh nhóm chính.
- **Supplementary groups:** các nhóm bổ sung mà tiến trình là thành viên.
- **Capabilities:** các quyền đặc biệt được tách nhỏ khỏi quyền root truyền thống trên Linux.
- **Credentials:** tập thông tin bảo mật kernel dùng khi kiểm tra quyền.

Tiến trình con thường kế thừa một phần credentials và tài nguyên từ tiến trình cha, trừ khi chương trình hoặc kernel thay đổi chúng. Vì vậy, một tiến trình được khởi chạy từ shell có thể kế thừa UID/GID, nhóm bổ sung, môi trường và các file descriptor đang mở của shell.

### Real ID và effective ID

Trên hệ Unix, cần phân biệt:

- **Real UID/GID:** thường thể hiện người dùng/nhóm khởi tạo tiến trình.
- **Effective UID/GID:** danh tính hiệu lực thường được dùng trong nhiều phép kiểm tra quyền.
- **Saved set-user-ID/set-group-ID:** có thể lưu danh tính đặc quyền để chương trình chuyển đổi qua lại trong một số trường hợp.

Chi tiết thay đổi danh tính phụ thuộc system call và nền tảng. Chương trình có quyền cao phải quản lý việc hạ quyền và khôi phục quyền cẩn thận.

## 6. Kiểm tra quyền truy cập tài nguyên

Một phép kiểm tra quyền thường có thể mô hình hóa bằng ba thành phần:

- **Subject (chủ thể):** tiến trình hoặc người dùng yêu cầu thao tác.
- **Object (đối tượng):** tài nguyên được truy cập, chẳng hạn tệp, thư mục, socket, thiết bị hoặc vùng nhớ.
- **Operation (hành động):** đọc, ghi, thực thi, xóa, đổi quyền, kết nối hoặc quản trị.

Kernel hoặc thành phần bảo mật xác định chủ thể có được phép thực hiện hành động trên đối tượng trong ngữ cảnh hiện tại hay không.

Ví dụ:

| Chủ thể | Đối tượng | Hành động | Kết quả có thể có |
|---|---|---|---|
| Người dùng alice | Tệp riêng của alice | Đọc | Cho phép nếu quyền phù hợp |
| Người dùng bob | Tệp chỉ alice được đọc | Đọc | Từ chối |
| Tiến trình web | Tệp cấu hình bí mật | Đọc | Từ chối nếu không được cấp quyền |
| Tiến trình quản trị | Tệp hệ thống | Ghi | Cho phép nếu credentials và chính sách cho phép |

Không phải mọi phép kiểm tra đều chỉ dựa trên UID. Kernel có thể xét quyền đối tượng, nhóm, ACL, capability, namespace, trạng thái mount, chính sách mandatory access control và các điều kiện khác.

## 7. Quyền tệp Unix: owner, group và others

Hệ thống tệp Unix-like thường lưu owner, group và các bit quyền cho từng tệp/thư mục.

Ba nhóm quyền cơ bản:

- **r (read):** đọc nội dung tệp; với thư mục, cho phép liệt kê tên mục trong thư mục khi kết hợp với quyền cần thiết khác.
- **w (write):** sửa nội dung tệp; với thư mục, cho phép tạo, xóa hoặc đổi tên mục nếu các điều kiện khác cho phép.
- **x (execute/search):** thực thi tệp chương trình; với thư mục, cho phép đi qua/tìm kiếm tên trong thư mục.

Ba lớp chủ thể:

- **Owner:** người dùng sở hữu tệp.
- **Group:** nhóm sở hữu tệp.
- **Others:** các chủ thể còn lại.

Ví dụ quyền:

    -rwxr-x---

Diễn giải:

| Lớp | Quyền | Giá trị số |
|---|---|---:|
| Owner | rwx | 7 |
| Group | r-x | 5 |
| Others | --- | 0 |

Có thể biểu diễn bằng dạng số 750. Owner có thể đọc, ghi và thực thi; thành viên group có thể đọc và thực thi; others không có quyền.

Một số lệnh thường gặp:

    ls -l report.txt
    chmod 640 report.txt
    chown alice:engineering report.txt

Lệnh chmod 640 đặt quyền owner là rw-, group là r-- và others là ---. Lệnh chown thay đổi chủ sở hữu và nhóm nếu người gọi có đủ quyền.

### Quyền thư mục khác quyền tệp

Quyền trên thư mục thường gây nhầm lẫn:

- Có quyền r trên thư mục cho phép đọc danh sách tên mục, nhưng chưa chắc truy cập được nội dung từng mục.
- Có quyền x trên thư mục cho phép tìm kiếm/đi qua tên mục nếu biết tên.
- Có quyền w và x thường cần thiết để tạo, xóa hoặc đổi tên mục trong thư mục.

Ví dụ, người dùng có thể biết tên một tệp nhưng không có quyền x trên thư mục cha nên không thể truy cập tệp bằng đường dẫn đó.

## 8. ACL: quyền chi tiết hơn owner/group/others

**Access Control List (ACL)** mở rộng mô hình quyền truyền thống bằng cách cho phép gán quyền riêng cho người dùng hoặc nhóm cụ thể.

Ví dụ, tệp có owner alice và group engineering nhưng cần cho bob quyền đọc mà không cấp quyền đọc cho toàn bộ others. ACL có thể biểu diễn:

    user::rw-
    user:bob:r--
    group::---
    mask::r--
    other::---

ACL cho phép chính sách chi tiết hơn, nhưng cần hiểu **ACL mask** trên hệ POSIX ACL vì mask giới hạn quyền hiệu lực của các mục user/group được đặt tên và group class. Một mục ACL hiển thị r-- có thể không có quyền hiệu lực nếu mask không cho phép đọc.

Trên Linux, có thể dùng getfacl để xem ACL và setfacl để cấu hình. Không phải mọi hệ thống tệp hoặc nền tảng đều hỗ trợ cùng một mô hình ACL.

## 9. Capability và nguyên tắc đặc quyền tối thiểu

Quyền root truyền thống trên Unix rất rộng. Linux chia một số quyền quản trị thành các **capabilities** độc lập để chương trình có thể nhận đúng quyền cần thiết thay vì toàn bộ quyền quản trị.

Một số ví dụ:

- CAP_NET_BIND_SERVICE: cho phép bind vào cổng mạng đặc quyền theo quy tắc Linux.
- CAP_NET_ADMIN: cho phép một số thao tác quản trị mạng.
- CAP_SYS_ADMIN: tập quyền rất rộng liên quan đến nhiều thao tác quản trị hệ thống; không nên cấp chỉ vì tiện.
- CAP_CHOWN: cho phép thay đổi owner/group của tệp theo phạm vi quyền của capability.

Capability được chia thành các tập như permitted, effective, inheritable, bounding và ambient trong mô hình Linux. Cách một chương trình nhận, giữ hoặc mất capability phụ thuộc vào exec, credentials và cấu hình tiến trình.

### Least privilege

**Nguyên tắc đặc quyền tối thiểu** (*principle of least privilege*) yêu cầu mỗi tiến trình chỉ có quyền cần thiết để hoàn thành nhiệm vụ.

Ví dụ, một dịch vụ chỉ cần đọc tệp cấu hình và lắng nghe trên cổng không đặc quyền thì không nên chạy toàn bộ tiến trình với UID 0. Có thể:

- Chạy dưới tài khoản dịch vụ riêng.
- Chỉ cấp quyền đọc vào thư mục cấu hình cần thiết.
- Dùng capability cụ thể nếu thật sự cần thao tác đặc quyền.
- Bỏ capability không sử dụng.
- Giới hạn tài nguyên và hệ thống call có thể dùng.
- Tách tiến trình đặc quyền nhỏ khỏi worker xử lý dữ liệu không tin cậy.

Giảm quyền giúp giới hạn thiệt hại khi ứng dụng có lỗi hoặc bị khai thác.

## 10. DAC, MAC và chính sách kiểm soát truy cập

Hai cách tiếp cận phổ biến:

- **Discretionary Access Control (DAC):** chủ sở hữu tài nguyên hoặc người có quyền phù hợp quyết định ai được truy cập. Quyền owner/group/others và POSIX ACL thường thuộc nhóm này.
- **Mandatory Access Control (MAC):** chính sách tập trung hoặc nhãn bảo mật quyết định quyền truy cập; chủ sở hữu tệp không thể tùy ý nới lỏng chính sách bắt buộc.

Trên Linux, SELinux và AppArmor là các hệ thống kiểm soát truy cập bắt buộc được tích hợp qua Linux Security Modules (LSM):

- SELinux thường dùng nhãn và chính sách để quyết định tương tác giữa domain của tiến trình với type của đối tượng.
- AppArmor thường áp dụng profile gắn với chương trình, mô tả những đường dẫn và hành động được phép.

Một thao tác có thể được DAC cho phép nhưng bị MAC từ chối. Vì vậy, khi chẩn đoán lỗi permission denied, cần xem cả quyền Unix, ACL và chính sách LSM.

Windows dùng mô hình bảo mật khác, trong đó access token của tiến trình chứa SID và các thông tin nhóm/đặc quyền; security descriptor của đối tượng chứa DACL/SACL. Kernel so sánh token với ACL để quyết định truy cập. Không nên ánh xạ trực tiếp từng khái niệm POSIX sang Windows vì ngữ nghĩa và thứ tự kiểm tra khác nhau.

## 11. File descriptor và quyền trên tài nguyên đang mở

Sau khi tiến trình mở thành công một tệp hoặc socket, kernel trả về một **file descriptor (FD)** trên Unix-like OS. FD là số nguyên tham chiếu đến một đối tượng kernel đang mở.

Việc mở tài nguyên thường là lúc kernel kiểm tra quyền theo danh tính và chính sách hiện tại. Sau khi mở, các thao tác read/write tiếp theo sử dụng FD và trạng thái quyền của đối tượng mở; không nhất thiết thực hiện lại toàn bộ phép kiểm tra pathname như lúc open.

Điều này tạo ra một số hệ quả:

- Xóa hoặc đổi tên pathname không nhất thiết đóng đối tượng đang được FD tham chiếu.
- Tiến trình con có thể kế thừa FD khi fork; FD cũng có thể được truyền qua Unix domain socket trên nền tảng hỗ trợ.
- Một FD có thể được chia sẻ giữa nhiều luồng hoặc tiến trình, nên cần phối hợp truy cập.
- Cờ close-on-exec giúp tránh vô tình để FD lọt sang chương trình mới sau exec.

FD không phải bằng chứng rằng tiến trình được phép làm mọi thứ với tài nguyên. Loại FD, chế độ mở, trạng thái đối tượng và các kiểm tra bổ sung của system call vẫn giới hạn thao tác.

## 12. Cách ly ở các lớp cao hơn: namespace, cgroup và sandbox

Cách ly tiến trình cơ bản tách không gian địa chỉ, nhưng nhiều tiến trình vẫn chia sẻ kernel và một số tài nguyên hệ thống. Hệ điều hành có thể cung cấp thêm lớp cô lập:

### Namespaces

Trên Linux, **namespaces** tạo các góc nhìn riêng về một số tài nguyên hệ thống:

- PID namespace: không gian định danh tiến trình riêng.
- Mount namespace: tập điểm mount riêng.
- Network namespace: giao diện, route và ngăn xếp mạng riêng.
- UTS namespace: hostname và domain name riêng.
- IPC namespace: một số tài nguyên IPC riêng.
- User namespace: ánh xạ UID/GID và capability trong phạm vi namespace.

Namespaces thay đổi những gì tiến trình nhìn thấy. Chúng không tự giới hạn mức tiêu thụ CPU hoặc RAM.

### Cgroups

**Control groups (cgroups)** giới hạn, phân loại và thống kê mức sử dụng tài nguyên của nhóm tiến trình, chẳng hạn CPU, bộ nhớ và I/O. Cgroups giúp quản lý tài nguyên và giảm nguy cơ một nhóm tiến trình chiếm hết tài nguyên.

Cgroups không thay thế kiểm soát quyền truy cập. Một nhóm tiến trình bị giới hạn CPU vẫn có thể truy cập tệp nếu quyền DAC/MAC cho phép.

### Seccomp

Seccomp trên Linux có thể giới hạn tập system call mà tiến trình được phép thực hiện. Bộ lọc có thể cho phép, từ chối hoặc xử lý đặc biệt một số system call dựa trên số hiệu và tham số được hỗ trợ.

Seccomp làm giảm bề mặt tấn công của kernel, nhưng không thay thế xác thực người dùng, quyền tệp hoặc kiểm soát truy cập mạng.

### Sandbox và máy ảo

Sandbox kết hợp nhiều cơ chế để giới hạn hành động của ứng dụng. Một máy ảo có hypervisor cung cấp ranh giới ảo hóa phần cứng và kernel khách riêng; container thường chia sẻ kernel host nhưng dùng namespaces, cgroups, capabilities, seccomp và LSM để tạo môi trường cách ly.

Không nên xem một tính năng riêng lẻ như namespace hoặc cgroup là ranh giới bảo mật hoàn chỉnh. Mức cách ly phụ thuộc cấu hình tổng thể, quyền được cấp, bề mặt kernel và cách quản lý tài nguyên.

## 13. Quy trình kiểm tra quyền truy cập

Khi tiến trình yêu cầu truy cập một tài nguyên, hệ điều hành có thể thực hiện các bước khái quát:

1. Xác định system call và đối tượng được yêu cầu.
2. Xác định credentials của tiến trình: UID, GID, nhóm bổ sung và capabilities.
3. Kiểm tra quyền sở hữu, mode bits và ACL của đối tượng.
4. Áp dụng chính sách MAC/LSM hoặc chính sách bảo mật bổ sung.
5. Kiểm tra các điều kiện khác như trạng thái mount, namespace, cờ mở, loại FD và trạng thái đối tượng.
6. Cho phép thao tác hoặc trả lỗi, thường là EACCES hoặc EPERM trên Unix-like systems.

Đây là mô hình khái quát. Thứ tự và tập kiểm tra cụ thể phụ thuộc system call, hệ điều hành, loại tài nguyên và module bảo mật.

### Phân biệt EACCES và EPERM

- **EACCES (Permission denied):** thao tác bị từ chối do quyền truy cập không đáp ứng, chẳng hạn không có quyền đọc tệp hoặc đi qua thư mục.
- **EPERM (Operation not permitted):** thao tác bị từ chối do thiếu quyền đặc biệt hoặc chính sách không cho phép, chẳng hạn cố thực hiện một hành động quản trị mà tiến trình không có capability phù hợp.

Thông điệp lỗi không phải lúc nào cũng chỉ ra chính xác lớp chính sách nào đã từ chối. Cần kiểm tra log kernel, audit log và cấu hình bảo mật nếu quyền Unix thông thường có vẻ đúng.

## 14. Những lỗi thiết kế bảo mật thường gặp

### 14.1. Chạy mọi dịch vụ với quyền quản trị

Nếu một dịch vụ bị khai thác khi chạy với quyền root hoặc quyền quản trị cao, kẻ tấn công có thể kiểm soát phạm vi lớn hơn nhiều. Nên dùng tài khoản dịch vụ riêng và chỉ cấp quyền cần thiết.

### 14.2. Kiểm tra quyền rồi mới mở tài nguyên (TOCTOU)

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi chương trình kiểm tra một đối tượng, nhưng đối tượng thay đổi trước lúc chương trình sử dụng nó.

Ví dụ, chương trình kiểm tra pathname có quyền an toàn rồi mới mở. Trong khoảng giữa hai thao tác, người dùng khác có thể thay thế pathname bằng symbolic link trỏ đến tệp khác. Nếu chương trình có đặc quyền, lỗi này có thể dẫn đến truy cập nhầm tài nguyên.

Giải pháp phụ thuộc nền tảng: dùng API mở an toàn, kiểm tra đối tượng qua file descriptor, giới hạn thư mục gốc bằng cơ chế như openat/openat2 khi phù hợp, tránh theo symbolic link không mong muốn và giảm đặc quyền trong toàn bộ thao tác.

### 14.3. Confused deputy

**Confused deputy** xảy ra khi một chương trình có quyền cao sử dụng quyền của chính nó để thực hiện yêu cầu của một bên không đủ quyền. Nếu chương trình không phân biệt rõ ai yêu cầu và tài nguyên nào được phép sử dụng, nó có thể vô tình trở thành công cụ vượt quyền.

Ví dụ, một daemon có quyền ghi vào thư mục hệ thống nhận yêu cầu từ client. Nếu daemon cho client chỉ định tùy ý đường dẫn đích mà không kiểm tra, client có thể khiến daemon ghi đè tệp nhạy cảm.

Biện pháp giảm rủi ro:

- Xác thực danh tính client.
- Kiểm tra quyền nghiệp vụ theo từng yêu cầu.
- Giới hạn đường dẫn và đối tượng mà daemon được phép thao tác.
- Tách phần đặc quyền thành thành phần nhỏ có giao diện hẹp.
- Ghi log các hành động nhạy cảm.

### 14.4. Thừa kế tài nguyên không cần thiết

Tiến trình con có thể kế thừa file descriptor hoặc credentials từ tiến trình cha. Nếu FD nhạy cảm không được đóng hoặc đặt close-on-exec, chương trình con có thể giữ quyền truy cập ngoài dự kiến.

Nên đóng FD không cần thiết, dùng close-on-exec và kiểm tra credentials sau khi tạo tiến trình hoặc thay đổi danh tính.

### 14.5. Nhầm lẫn giữa cách ly và giới hạn tài nguyên

Namespace có thể làm tiến trình nhìn thấy PID hoặc mạng riêng, nhưng không tự ngăn tiến trình tiêu thụ hết CPU. Cgroups có thể giới hạn CPU và RAM, nhưng không tự bảo vệ tệp bí mật. Thiết kế an toàn cần phối hợp các lớp phù hợp với mối đe dọa.

## 15. Ví dụ: một dịch vụ chỉ cần đọc cấu hình

Giả sử một dịch vụ web chỉ cần đọc tệp cấu hình tại /etc/example/service.conf và lắng nghe trên cổng 8080.

Một thiết kế theo nguyên tắc đặc quyền tối thiểu có thể:

1. Tạo tài khoản hệ thống riêng cho dịch vụ, ví dụ example-svc.
2. Đặt owner/group và quyền tệp để tài khoản đó chỉ đọc được cấu hình cần thiết.
3. Chạy tiến trình dưới UID/GID của tài khoản dịch vụ.
4. Chỉ cấp capability nếu có yêu cầu đặc biệt đã được xác định; với cổng 8080 thông thường không cần capability bind cổng đặc quyền.
5. Dùng thư mục ghi riêng cho dữ liệu runtime, không cấp quyền ghi vào toàn bộ /etc.
6. Giới hạn system call, filesystem view và tài nguyên theo nhu cầu triển khai.
7. Ghi log lỗi truy cập và rà soát quyền định kỳ.

Ví dụ quyền tệp có thể là:

    chown root:example-svc /etc/example/service.conf
    chmod 640 /etc/example/service.conf

Với cấu hình này, root có quyền đọc/ghi; group example-svc có quyền đọc; others không có quyền. Tài khoản dịch vụ không thể sửa cấu hình nếu chỉ thuộc group này. Cần bảo đảm thư mục cha cho phép tiến trình đi qua đường dẫn và các chính sách ACL/LSM không từ chối thao tác.

## 16. Những nhầm lẫn thường gặp

- **Không gian địa chỉ riêng không có nghĩa dữ liệu không thể chia sẻ.** Kernel có thể ánh xạ shared memory có kiểm soát vào nhiều tiến trình.
- **User mode không phải chế độ không có quyền gì.** Ứng dụng vẫn có thể dùng các tài nguyên được cấp quyền thông qua system call.
- **Kernel mode không đồng nghĩa mọi thao tác đều hợp lệ.** Kernel vẫn phải kiểm tra tham số, trạng thái và quyền để tránh lỗi hoặc truy cập trái phép.
- **UID 0 và capabilities không hoàn toàn giống nhau.** Linux có thể chia nhỏ quyền quản trị thành capabilities, nhưng một số capability vẫn rất rộng.
- **DAC cho phép chủ sở hữu quyết định trong phạm vi nhất định; MAC có thể từ chối dù DAC cho phép.**
- **Cgroups chủ yếu quản lý tài nguyên, không thay thế kiểm soát quyền truy cập.**
- **Namespaces tạo góc nhìn tài nguyên riêng, nhưng container vẫn chia sẻ kernel host.**
- **Một pathname đã được kiểm tra không bảo đảm nó vẫn trỏ đến cùng đối tượng khi sử dụng.** Đây là rủi ro TOCTOU.
- **Chạy với quyền cao để tránh lỗi permission là thiết kế nguy hiểm.** Cần tìm đúng quyền tối thiểu cho thao tác.

## 17. Tự kiểm tra

1. Vì sao hai tiến trình có thể dùng cùng một địa chỉ ảo nhưng truy cập hai trang vật lý khác nhau?
2. MMU và bảng trang hỗ trợ cách ly bộ nhớ như thế nào?
3. Page fault có phải lúc nào cũng là lỗi truy cập trái phép không? Hãy nêu hai trường hợp hợp lệ.
4. User mode và kernel mode khác nhau ở quyền thực hiện thao tác nào?
5. System call tạo ranh giới user-kernel và kiểm tra quyền ra sao?
6. UID, GID, supplementary groups và capabilities tham gia kiểm tra quyền như thế nào?
7. Quyền x trên thư mục khác quyền x trên tệp thực thi ra sao?
8. ACL bổ sung khả năng gì so với owner/group/others, và ACL mask có vai trò gì?
9. DAC và MAC khác nhau ở quyền quyết định chính sách như thế nào?
10. Vì sao file descriptor có thể tiếp tục tham chiếu tài nguyên sau khi pathname bị xóa?
11. Namespaces, cgroups và seccomp giải quyết những phần nào của bài toán cách ly?
12. TOCTOU và confused deputy có thể dẫn đến vượt quyền theo cách nào?

Khi trả lời được các câu hỏi này, người học có thể giải thích cách hệ điều hành cô lập không gian địa chỉ, phân biệt các mức đặc quyền, mô tả đường đi của system call và phân tích cách kernel kiểm tra quyền đối với tệp, tiến trình và tài nguyên hệ thống. Người học cũng có thể nhận diện các lỗi cấp quyền quá rộng và lựa chọn cơ chế cách ly phù hợp với mục tiêu bảo mật.
