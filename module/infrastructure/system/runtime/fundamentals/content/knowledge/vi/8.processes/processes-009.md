# Định danh người dùng, quyền truy cập và ngữ cảnh bảo mật

## 1. Vì sao tiến trình cần một danh tính?

Trên một hệ thống có nhiều người dùng hoặc nhiều dịch vụ cùng hoạt động, không phải chương trình nào cũng được phép đọc mọi tệp, truy cập mọi thiết bị hay điều khiển mọi tiến trình. Hệ thống cần biết **ai hoặc thành phần nào đang yêu cầu một thao tác**, thao tác đó được phép làm gì và giới hạn nào đang áp dụng.

Khi một chương trình chạy dưới dạng tiến trình, hệ điều hành thường gắn với tiến trình một **danh tính bảo mật (security identity/principal)** cùng các thông tin quyền liên quan. Khi tiến trình truy cập tệp, mở kết nối, điều khiển thiết bị hoặc yêu cầu dịch vụ hệ thống, nền tảng có thể dùng ngữ cảnh này để quyết định cho phép hay từ chối.

Bài thuộc chương **Tiến trình** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là các cơ chế phục vụ chương trình và phần mềm nói chung khi thực thi, không gắn với một ngôn ngữ cụ thể. Danh tính và quyền truy cập được quản lý bởi hệ điều hành, runtime, ứng dụng hoặc nền tảng dịch vụ tùy loại tài nguyên và ranh giới bảo vệ.

Các câu hỏi chính:

- Tiến trình đang chạy dưới danh tính của ai hoặc thành phần nào?
- Danh tính đó có những quyền và giới hạn gì?
- Khi tạo tiến trình con, danh tính và quyền được kế thừa hay thay đổi ra sao?
- Danh tính của tiến trình có giống danh tính người dùng đăng nhập trong ứng dụng không?
- Container, dịch vụ nền và thiết bị nhúng thiết lập ngữ cảnh bảo mật như thế nào?

## 2. Những khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Danh tính (identity)** | Thông tin dùng để xác định một chủ thể. | Người dùng, tài khoản dịch vụ, thiết bị hoặc tiến trình. |
| **Principal** | Chủ thể được hệ thống bảo vệ nhận diện và áp dụng chính sách. | Một tài khoản, nhóm, service account hoặc danh tính thiết bị. |
| **Xác thực (authentication)** | Kiểm tra một chủ thể có chứng minh được danh tính đã khai báo hay không. | Đăng nhập bằng thông tin xác thực, chứng thư hoặc khóa thiết bị. |
| **Ủy quyền (authorization)** | Quyết định chủ thể được phép thực hiện thao tác nào trên tài nguyên nào. | Cho phép đọc tệp, gọi API hoặc quản trị dịch vụ. |
| **Credential/token** | Dữ liệu hoặc cấu trúc dùng để chứng minh/đại diện danh tính và quyền. | Thông tin đăng nhập, access token, chứng thư, OS access token. |
| **Quyền (permission)** | Tập thao tác được cho phép hoặc bị từ chối. | Read, write, execute, connect, administer. |
| **Ngữ cảnh bảo mật (security context)** | Tập thông tin được dùng để đánh giá yêu cầu truy cập. | Danh tính, nhóm, đặc quyền, nhãn, namespace, mức toàn vẹn và chính sách. |

**Xác thực và ủy quyền giải quyết hai vấn đề khác nhau.** Xác thực trả lời “chủ thể là ai?”; ủy quyền trả lời “chủ thể này được làm gì trong tình huống hiện tại?”. Một người dùng xác thực thành công vẫn có thể không được phép đọc một tệp cụ thể.

Tương tự, **tên tài khoản không phải toàn bộ ngữ cảnh bảo mật**. Hai tiến trình có thể cùng chạy dưới một tài khoản nhưng khác nhóm, đặc quyền, sandbox, namespace hoặc chính sách truy cập. Ngược lại, một ứng dụng có thể đại diện cho nhiều người dùng khác nhau khi gọi các dịch vụ bên ngoài.

## 3. Danh tính của người dùng và danh tính của tiến trình

Danh tính người dùng đang đăng nhập và danh tính mà hệ điều hành gắn với tiến trình thường có liên hệ, nhưng không nhất thiết giống nhau.

Ví dụ:

- Người dùng đăng nhập máy tính bằng tài khoản cá nhân rồi khởi chạy ứng dụng. Tiến trình thường bắt đầu với ngữ cảnh quyền được cấp cho người dùng đó.
- Một dịch vụ chạy nền có thể được khởi động bởi hệ thống dưới tài khoản dịch vụ riêng, dù không có người dùng tương tác trực tiếp.
- Một ứng dụng máy chủ có thể xác thực nhiều khách hàng. Tiến trình máy chủ vẫn chạy dưới một tài khoản OS, trong khi mỗi yêu cầu có danh tính ứng dụng riêng.
- Công cụ quản trị có thể được khởi chạy với quyền cao hơn sau một bước xác nhận hoặc thông qua một cơ chế nâng quyền.

Do đó, cần hỏi rõ **danh tính ở lớp nào**:

1. Người dùng đăng nhập vào thiết bị.
2. Tài khoản hoặc token mà OS dùng để kiểm soát tiến trình.
3. Người dùng/khách hàng đã xác thực với ứng dụng.
4. Danh tính dịch vụ hoặc thiết bị dùng khi gọi một hệ thống khác.

Một yêu cầu HTTP có thể mang token của khách hàng A, nhưng socket được mở bởi tiến trình máy chủ chạy dưới tài khoản dịch vụ B. Khi máy chủ truy cập tệp cục bộ, OS thường xét quyền của B; khi máy chủ gọi API khác, dịch vụ đích có thể xét token của A, credential của B hoặc danh tính dịch vụ được ủy quyền tùy thiết kế.

## 4. Ngữ cảnh bảo mật của một tiến trình gồm những gì?

Một ngữ cảnh bảo mật có thể chứa nhiều thành phần. Không phải nền tảng nào cũng có cùng cấu trúc hoặc tên gọi.

| Thành phần | Tác dụng |
| --- | --- |
| **User/account identity** | Xác định tài khoản hoặc principal đang thực hiện thao tác. |
| **Group membership** | Cho biết chủ thể thuộc những nhóm nào; có thể dùng để cấp quyền theo nhóm. |
| **Effective identity/credentials** | Danh tính hoặc credential mà OS dùng khi kiểm tra một thao tác cụ thể. |
| **Privileges/capabilities** | Các quyền đặc biệt hoặc quyền hạn hẹp được cấp cho chủ thể. |
| **Access token/credential** | Cấu trúc đại diện danh tính, nhóm, quyền hoặc thông tin xác thực. |
| **Security labels/integrity level** | Nhãn phân loại, mức toàn vẹn hoặc chính sách cách ly bổ sung. |
| **Namespace/container context** | Phạm vi mà trong đó danh tính và tài nguyên được nhìn thấy hoặc ánh xạ. |
| **Application identity** | Danh tính ứng dụng dùng khi truy cập dịch vụ, dữ liệu hoặc API bên ngoài. |

Có thể mô hình hóa quyết định truy cập như sau:

~~~text
Yêu cầu truy cập =
    chủ thể (principal)
  + tài nguyên (object)
  + thao tác (operation)
  + ngữ cảnh hiện tại

Quyết định =
    áp dụng chính sách
  -> cho phép / từ chối / yêu cầu xác thực bổ sung
~~~

Ví dụ, cùng một tiến trình muốn mở hai tệp:

- Tệp A cho phép tài khoản dịch vụ đọc: yêu cầu có thể được chấp nhận.
- Tệp B chỉ cho một nhóm quản trị đọc: yêu cầu có thể bị từ chối nếu tiến trình không thuộc nhóm đó.

Quyết định còn phụ thuộc quyền của thư mục cha, ACL, nhãn bảo mật, chế độ chỉ đọc, sandbox và các chính sách bổ sung.

## 5. Danh tính và nhóm trong các mô hình hệ điều hành

### 5.1. Mô hình user/group

Nhiều hệ điều hành có khái niệm người dùng và nhóm. Một tiến trình có thể mang thông tin tài khoản chính cùng các nhóm bổ sung. Khi truy cập một tệp, hệ thống đối chiếu danh tính/nhóm với quyền của tệp và thư mục.

Trong hệ thống kiểu Unix, những khái niệm thường gặp gồm:

- **UID:** định danh người dùng.
- **GID:** định danh nhóm.
- **Supplementary groups:** các nhóm bổ sung mà tiến trình có thể thuộc về.
- **Real UID/GID:** danh tính thực gắn với nguồn gốc/quyền của tiến trình theo quy tắc hệ thống.
- **Effective UID/GID:** danh tính hiệu lực thường được dùng trong nhiều phép kiểm tra quyền.
- **Saved IDs:** giá trị được giữ lại trong một số mô hình để hỗ trợ chuyển đổi quyền có kiểm soát.

Các trường này có quy tắc và giới hạn cụ thể theo OS. Không nên giả định mọi hệ điều hành đều có UID/GID hoặc mọi lời gọi truy cập đều chỉ xét một giá trị duy nhất.

### 5.2. Token và nhóm bảo mật

Một số hệ điều hành dùng **access token** hoặc cấu trúc tương đương để mô tả danh tính và quyền của tiến trình. Token có thể chứa SID/danh tính người dùng, nhóm, privilege, mức toàn vẹn và thông tin khác. Khi tạo tiến trình, hệ thống có thể gắn token được chỉ định hoặc kế thừa từ tiến trình tạo, tùy quyền và API.

Điểm chung của các mô hình là OS cần một ngữ cảnh đáng tin để kiểm tra quyền; khác biệt nằm ở cấu trúc credential, quy tắc kế thừa và cách biểu diễn quyền.

## 6. Quyền truy cập: từ chủ thể đến tài nguyên

Một tài nguyên (object) có thể là tệp, thư mục, thiết bị, tiến trình, vùng nhớ, socket, dịch vụ hệ thống hoặc đối tượng ứng dụng. Quyền truy cập xác định thao tác nào được phép trên tài nguyên ấy.

| Loại tài nguyên | Một số thao tác có thể được kiểm soát |
| --- | --- |
| **Tệp** | Đọc nội dung, ghi, thực thi, đổi quyền, xóa hoặc đổi tên. |
| **Thư mục** | Liệt kê, đi qua, tạo tệp con, xóa mục hoặc thay đổi quyền. |
| **Tiến trình** | Quan sát, gửi tín hiệu, đọc thông tin, gỡ lỗi hoặc kết thúc. |
| **Thiết bị** | Đọc dữ liệu cảm biến, ghi lệnh điều khiển, cấu hình hoặc reset. |
| **Socket/mạng** | Mở kết nối, bind cổng, gửi/nhận dữ liệu hoặc quản trị cấu hình. |
| **API/dịch vụ** | Gọi chức năng, đọc dữ liệu, thay đổi trạng thái hoặc quản trị. |

### 6.1. Quyền đơn giản và ACL

Một hệ thống có thể dùng quyền chủ sở hữu/nhóm/người khác với các bit đọc/ghi/thực thi. Hệ thống khác có thể dùng **Access Control List (ACL)** để chỉ định quyền chi tiết cho nhiều principal. Ngoài ra, có thể có chính sách dựa trên vai trò (RBAC), thuộc tính (ABAC), nhãn bảo mật hoặc capability.

Ví dụ, quyền theo nhóm có thể cho phép mọi thành viên nhóm vận hành đọc log; ACL có thể cấp thêm quyền đọc cho một tài khoản hỗ trợ cụ thể. Một API có thể dùng vai trò “viewer” để cho phép đọc báo cáo nhưng từ chối thao tác sửa.

### 6.2. Quyền của tệp không quyết định mọi quyền trong ứng dụng

Một tiến trình có thể đọc được tệp cấu hình ở cấp OS nhưng ứng dụng vẫn từ chối sử dụng cấu hình nếu chữ ký không hợp lệ. Ngược lại, người dùng có thể được ứng dụng cho phép xem một báo cáo nhưng tiến trình máy chủ cần quyền OS riêng để đọc dữ liệu lưu trữ bên dưới.

**Kiểm soát truy cập có thể tồn tại ở nhiều lớp:** hệ điều hành, runtime/sandbox, ứng dụng và dịch vụ đích. Được cho phép ở một lớp không đồng nghĩa được cho phép ở tất cả lớp.

## 7. Tiến trình nhận và thay đổi danh tính như thế nào?

### 7.1. Kế thừa khi tạo tiến trình

Trong nhiều hệ điều hành, tiến trình con ban đầu kế thừa một phần hoặc toàn bộ ngữ cảnh bảo mật của tiến trình cha. Mục đích là giữ quyền cần thiết cho công việc tiếp nối, nhưng chính sách có thể cho phép tiến trình cha chỉ định danh tính khác hoặc yêu cầu một bước xác thực/nâng quyền.

~~~mermaid
flowchart TD
    P["Tiến trình cha<br/>Identity A + quyền hiện tại"]
    Q{"Cơ chế tạo tiến trình"}
    C1["Tiến trình con<br/>Kế thừa ngữ cảnh theo chính sách"]
    C2["Tiến trình con<br/>Chạy dưới danh tính được chỉ định"]
    C3["Từ chối tạo<br/>Thiếu quyền hoặc credential"]
    P --> Q
    Q -->|"Kế thừa"| C1
    Q -->|"Tạo với identity khác"| C2
    Q -->|"Không hợp lệ"| C3
~~~

Kế thừa không nhất thiết có nghĩa mọi credential, handle và quyền đều giống hệt. Một số tài nguyên có thể không kế thừa, bị đóng khi tạo tiến trình mới hoặc được tạo lại theo chính sách. Hệ điều hành kiểm tra quyền của tiến trình yêu cầu tạo và quy tắc cấp danh tính mới.

### 7.2. Chạy dịch vụ bằng tài khoản riêng

Một dịch vụ nền thường nên chạy bằng tài khoản chuyên biệt, chỉ có quyền truy cập những thư mục, cổng mạng, thiết bị và API cần cho nhiệm vụ. Nếu dịch vụ bị khai thác, phạm vi thiệt hại có thể bị giới hạn bởi quyền của tài khoản ấy.

Tài khoản dịch vụ cần có vòng đời và quản trị credential riêng: ai được cấp, credential lưu ở đâu, khi nào xoay vòng, cách thu hồi và cách giám sát. Không nên dùng tài khoản quản trị toàn quyền cho mọi dịch vụ chỉ vì tiện triển khai.

### 7.3. Nâng quyền và hạ quyền

Một số nền tảng cho phép tiến trình chuyển sang ngữ cảnh quyền cao hơn sau khi đáp ứng điều kiện, chẳng hạn người dùng xác nhận hoặc một dịch vụ đặc quyền thực hiện thao tác thay mặt. Việc nâng quyền cần được kiểm soát chặt chẽ vì mã chạy trong ngữ cảnh ấy có thể tác động tới nhiều tài nguyên hơn.

Ngược lại, tiến trình có thể **hạ quyền (drop privileges)** sau khi hoàn thành bước khởi tạo cần đặc quyền. Ví dụ, một dịch vụ có thể mở tài nguyên hệ thống bằng quyền được cấp, rồi chuyển sang danh tính hạn chế để xử lý yêu cầu thông thường. Cách làm và mức đảm bảo tùy OS; cần bảo đảm không còn đường quay lại quyền cao ngoài ý muốn.

## 8. Danh tính ứng dụng, người dùng cuối và dịch vụ bên ngoài

Trong phần mềm nhiều tầng, danh tính của tiến trình và danh tính của người dùng cuối thường khác nhau:

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Ứng dụng client
    participant S as Dịch vụ máy chủ
    participant D as Dịch vụ dữ liệu
    U->>A: Đăng nhập
    A->>S: Gửi yêu cầu kèm token người dùng
    S->>S: Xác thực và ủy quyền ở lớp ứng dụng
    S->>D: Gọi dịch vụ bằng credential/danh tính được cấp
    D-->>S: Trả dữ liệu theo chính sách
    S-->>A: Kết quả đã được kiểm soát
    A-->>U: Hiển thị kết quả
~~~

Trong sơ đồ:

- Client có thể chạy dưới tài khoản OS của người dùng trên máy cá nhân.
- Dịch vụ máy chủ có thể chạy dưới một tài khoản dịch vụ riêng.
- Token người dùng đại diện cho người dùng ở lớp ứng dụng.
- Dịch vụ dữ liệu có thể kiểm tra credential của dịch vụ máy chủ, token người dùng được chuyển tiếp, hoặc cả hai theo thiết kế.

Nếu máy chủ chỉ kiểm tra token ở lúc đăng nhập rồi bỏ qua kiểm tra quyền trên từng tài nguyên, người dùng có thể truy cập dữ liệu ngoài phạm vi được phép. Vì vậy, **xác thực một lần không thay thế việc ủy quyền cho từng thao tác nhạy cảm**.

### 8.1. Impersonation và delegation

Một số hệ thống cho phép tiến trình **impersonate** (tạm thời đại diện cho một người dùng) khi truy cập tài nguyên, hoặc **delegate** credential để gọi tiếp một dịch vụ khác. Hai cơ chế này cần được thiết kế rõ:

- Danh tính nào được sử dụng cho thao tác hiện tại?
- Phạm vi đại diện kéo dài bao lâu?
- Có được chuyển credential sang dịch vụ tiếp theo không?
- Dịch vụ đích xác minh người dùng, dịch vụ trung gian hay cả hai?
- Khi kết thúc thao tác, ngữ cảnh ban đầu có được khôi phục chắc chắn không?

Nếu đại diện người dùng không được giới hạn đúng, dịch vụ trung gian có thể vô tình sử dụng quyền của người dùng cho thao tác không mong muốn.

## 9. Nguyên tắc đặc quyền tối thiểu

**Least privilege** là nguyên tắc chỉ cấp cho một tiến trình hoặc principal những quyền tối thiểu cần thiết để hoàn thành nhiệm vụ, trong phạm vi và thời gian cần thiết.

Ví dụ:

- Dịch vụ đọc log chỉ cần quyền đọc thư mục log và ghi vào vùng log riêng, không cần quyền quản trị toàn máy.
- Tiến trình xử lý ảnh chỉ cần đọc tệp đầu vào và ghi vào thư mục kết quả, không cần truy cập thông tin xác thực hệ thống.
- Worker gửi email chỉ cần credential gửi thư và dữ liệu cần thiết, không cần quyền sửa cơ sở dữ liệu người dùng.
- Một thiết bị cảm biến chỉ cần đọc cảm biến và gửi bản ghi đến endpoint được cấu hình, không cần quyền thay đổi firmware.

Nguyên tắc này áp dụng cả **quyền OS** lẫn **quyền ứng dụng**. Một tiến trình chạy bằng tài khoản hạn chế vẫn có thể sở hữu token API quá rộng; ngược lại, token ứng dụng giới hạn không giúp ích nếu tiến trình có quyền quản trị hệ điều hành và bị khai thác.

### 9.1. Capability và quyền theo phạm vi

Thay vì cấp một danh tính với nhiều quyền rộng, một hệ thống có thể cấp **capability** hoặc handle chỉ cho phép một số thao tác trên một tài nguyên cụ thể. Ví dụ, một worker nhận handle đọc duy nhất cho một tệp; nó không cần quyền duyệt toàn bộ hệ thống tệp.

Capability nhấn mạnh quyền gắn với khả năng truy cập một đối tượng cụ thể. Các hệ điều hành và runtime triển khai khái niệm này khác nhau; không phải mọi API có tên “capability” đều mang cùng mô hình bảo vệ.

### 9.2. Giới hạn quyền theo thời gian và môi trường

Quyền nên được giới hạn cả về thời gian, tài nguyên và bối cảnh:

- Credential có thời hạn và có thể thu hồi.
- Token chỉ có scope cần thiết.
- Tiến trình chỉ được truy cập thư mục làm việc hoặc thiết bị được chỉ định.
- Sandbox chặn những API hoặc đường dẫn không cần thiết.
- Worker chỉ nhận dữ liệu của tác vụ hiện tại thay vì toàn bộ kho dữ liệu.

## 10. Sandbox, container và các lớp cô lập

**Sandbox** giới hạn những gì một chương trình có thể quan sát hoặc thao tác, kể cả khi danh tính cơ bản của nó có quyền rộng hơn ở môi trường ngoài. Sandbox có thể hạn chế hệ thống tệp, mạng, thiết bị, API, bộ nhớ hoặc tương tác với tiến trình khác.

**Container** thường kết hợp nhiều cơ chế của kernel và nền tảng để cô lập tiến trình, giới hạn tài nguyên và thay đổi góc nhìn về hệ thống. Một container có thể có user namespace để ánh xạ UID/GID bên trong sang giá trị khác trên host. Vì vậy, người dùng có UID 0 bên trong container không nhất thiết có quyền root tương đương trên host.

| Cơ chế | Điều được giới hạn hoặc thay đổi |
| --- | --- |
| **User namespace / identity mapping** | Cách định danh người dùng và nhóm được ánh xạ giữa các phạm vi. |
| **PID namespace** | Các tiến trình và PID mà container nhìn thấy. |
| **Mount/filesystem isolation** | Hệ thống tệp và điểm mount mà tiến trình có thể truy cập. |
| **Network namespace** | Giao diện, địa chỉ và phạm vi mạng nhìn thấy. |
| **Capabilities/privileges** | Tập quyền đặc biệt mà tiến trình được phép sử dụng. |
| **Seccomp hoặc bộ lọc system call** | Các lời gọi hệ thống mà tiến trình được phép thực hiện. |
| **Security labels/policy** | Chính sách bổ sung dựa trên nhãn và miền bảo vệ. |

Container không tự động bảo đảm an toàn. Cấu hình mount, quyền người dùng, capability, socket quản trị, credential và kernel host đều ảnh hưởng tới ranh giới cô lập. Một tiến trình chạy trong container với quyền quá rộng vẫn có thể gây rủi ro cho dữ liệu hoặc hệ thống bên ngoài phạm vi dự kiến.

## 11. Ngữ cảnh bảo mật trong môi trường nhúng

Thiết bị nhúng có thể không có tài khoản người dùng và tiến trình như máy chủ, nhưng vẫn cần xác định **ai hoặc thành phần nào được phép điều khiển thiết bị**.

Danh tính trong hệ nhúng có thể là:

- Danh tính thiết bị được cấp trong quá trình sản xuất hoặc đăng ký.
- Danh tính firmware/bootloader được xác minh bằng chữ ký.
- Danh tính người vận hành hoặc bộ điều khiển từ xa.
- Danh tính task hoặc miền đặc quyền trong RTOS có hỗ trợ bảo vệ.
- Danh tính của dịch vụ/thiết bị ngang hàng khi trao đổi dữ liệu.

Một vi điều khiển không có MMU vẫn có thể kiểm tra credential ở lớp giao thức, xác minh chữ ký firmware, giới hạn lệnh điều khiển hoặc dùng MPU nếu phần cứng hỗ trợ. Tuy nhiên, mức cô lập bộ nhớ giữa các phần mềm có thể hạn chế hơn hệ điều hành đa tiến trình.

Ví dụ, cảm biến nhiệt độ gửi dữ liệu lên máy chủ bằng chứng thư riêng của thiết bị. Máy chủ xác thực thiết bị trước khi nhận bản ghi. Một lệnh cập nhật firmware cần chữ ký hợp lệ và có thể yêu cầu quyền quản trị riêng. Danh tính thiết bị dùng để kết nối không đồng nghĩa người kỹ thuật viên đã được phép thay đổi cấu hình.

## 12. Rủi ro khi quản lý danh tính và quyền không đúng

| Lỗi thiết kế/cấu hình | Hậu quả có thể xảy ra |
| --- | --- |
| Dùng tài khoản quản trị cho mọi dịch vụ | Một lỗi trong một dịch vụ có thể ảnh hưởng toàn hệ thống. |
| Chia sẻ credential giữa nhiều tiến trình | Khó xác định nguồn thao tác, khó thu hồi riêng và dễ mở rộng phạm vi ảnh hưởng. |
| Lưu token hoặc mật khẩu trong log/cấu hình không bảo vệ | Credential có thể bị lộ cho người hoặc tiến trình không được phép. |
| Không kiểm tra quyền trên từng tài nguyên | Người dùng đã đăng nhập có thể truy cập dữ liệu ngoài phạm vi. |
| Kế thừa quyền rộng ngoài ý muốn | Tiến trình con có thể có quyền vượt nhu cầu công việc. |
| Nhầm UID trong container với UID trên host | Cấp quyền sai hoặc đánh giá sai ranh giới bảo vệ. |
| Không thu hồi credential cũ | Dịch vụ hoặc thiết bị đã ngừng sử dụng vẫn có thể truy cập hệ thống. |
| Chỉ kiểm soát ở ứng dụng, bỏ qua quyền OS | Lỗi ứng dụng có thể mở rộng thành truy cập hệ thống tệp hoặc thiết bị ngoài ý muốn. |

Một nguyên tắc thực tế là **xác minh danh tính, cấp quyền tối thiểu, giới hạn phạm vi và ghi lại thao tác nhạy cảm**. Credential cần được bảo vệ khi lưu trữ và truyền tải; khi nghi ngờ bị lộ, phải có cơ chế thu hồi hoặc xoay vòng.

## 13. Ví dụ xuyên suốt: dịch vụ xử lý tài liệu

Giả sử một dịch vụ nhận tài liệu từ nhiều khách hàng, lưu tệp tạm, chuyển đổi định dạng và ghi kết quả:

1. **Tiến trình dịch vụ** chạy dưới một tài khoản OS riêng. Tài khoản này chỉ được đọc cấu hình cần thiết, ghi thư mục tạm và truy cập endpoint lưu trữ.
2. **Người dùng cuối** đăng nhập ứng dụng và nhận token thể hiện danh tính cùng phạm vi truy cập của họ.
3. Khi yêu cầu đến, dịch vụ xác thực token và kiểm tra người dùng có quyền xử lý tài liệu tương ứng không.
4. Dịch vụ tạo **worker** với quyền phù hợp. Worker có thể kế thừa ngữ cảnh OS hạn chế hoặc được chạy trong sandbox riêng.
5. Worker đọc tệp đầu vào từ vùng được cấp quyền, thực hiện chuyển đổi và ghi kết quả vào vùng đầu ra được phép.
6. Khi lưu kết quả từ xa, dịch vụ dùng credential dịch vụ hoặc cơ chế ủy quyền người dùng theo thiết kế.
7. Log ghi lại mã yêu cầu, danh tính liên quan và kết quả, nhưng không ghi nội dung credential bí mật.

Nếu worker bị khai thác, quyền hạn chế và sandbox có thể giảm phạm vi truy cập. Nếu token người dùng bị thu hồi, yêu cầu tiếp theo phải bị từ chối theo chính sách ứng dụng. Nếu tài khoản OS dịch vụ bị lộ, phạm vi ảnh hưởng phụ thuộc quyền mà tài khoản được cấp trên host.

Ví dụ cho thấy một thao tác có thể đi qua nhiều lớp danh tính: **người dùng → ứng dụng → tiến trình dịch vụ → worker → dịch vụ lưu trữ**. Mỗi lớp cần biết danh tính nào đang được dùng và quyền nào đang được kiểm tra.

## 14. Chẩn đoán lỗi truy cập

Khi một tiến trình nhận lỗi “access denied”, không nên chỉ kiểm tra tên tài khoản. Hãy xác định chính xác:

| Câu hỏi | Vì sao cần biết? |
| --- | --- |
| Tiến trình nào thực hiện thao tác? | Tên chương trình có thể có nhiều PID hoặc worker khác nhau. |
| PID thuộc namespace nào? | Cùng một tiến trình có thể có PID khác nhau trong container và host. |
| Danh tính hiệu lực là gì? | Có thể khác tài khoản người dùng đang đăng nhập hoặc danh tính ứng dụng. |
| Nhóm/privilege/capability nào đang có? | Quyền có thể đến từ nhóm hoặc quyền đặc biệt, không chỉ từ tài khoản chính. |
| Tài nguyên và thao tác cụ thể là gì? | Đọc, ghi, thực thi, mở kết nối hay quản trị có chính sách khác nhau. |
| ACL/nhãn/sandbox nào đang áp dụng? | Quyền ở một lớp có thể bị giới hạn bởi lớp khác. |
| Credential ứng dụng có hợp lệ và đúng scope không? | OS cho phép mở socket không đồng nghĩa API đích chấp nhận token. |
| Quyền có thay đổi sau khi tiến trình khởi chạy không? | Tiến trình có thể hạ quyền, nâng quyền hoặc chuyển sang ngữ cảnh đại diện khác. |

### Quy trình kiểm tra

1. Xác định tiến trình và thời điểm thực hiện thao tác.
2. Đọc ngữ cảnh bảo mật thực tế của tiến trình/luồng theo công cụ nền tảng.
3. Xác định tài nguyên, đường dẫn hoặc endpoint và loại thao tác bị từ chối.
4. Kiểm tra quyền sở hữu, nhóm, ACL, capability, nhãn và chính sách sandbox.
5. Nếu là API/dịch vụ, kiểm tra token, audience/scope, thời hạn và danh tính mà dịch vụ đích nhìn thấy.
6. Kiểm tra việc kế thừa, impersonation, delegation hoặc nâng/hạ quyền trong đường đi.
7. Thay đổi quyền tối thiểu cần thiết và xác minh lại bằng đúng tiến trình thực tế.

Không nên khắc phục lỗi bằng cách cấp quyền quản trị toàn phần trước khi biết chính xác lớp nào từ chối thao tác. Làm vậy có thể che khuất lỗi cấu hình và mở rộng rủi ro.

## 15. Tình huống tự kiểm tra

**Tình huống A — Người dùng đăng nhập nhưng tiến trình chạy bằng tài khoản dịch vụ.** Khi dịch vụ mở tệp cục bộ, OS thường kiểm tra danh tính nào? **Danh tính OS của tiến trình dịch vụ**, trừ khi ứng dụng dùng cơ chế đại diện người dùng hoặc một ngữ cảnh khác được nền tảng hỗ trợ.

**Tình huống B — API từ chối người dùng.** Tiến trình máy chủ có quyền đọc cơ sở dữ liệu, nhưng token của khách hàng không có quyền xem bản ghi. Có nên cấp thêm quyền OS cho tiến trình? **Không giải quyết đúng vấn đề.** Đây là quyết định ủy quyền ở lớp ứng dụng/dịch vụ; cần kiểm tra principal và policy của bản ghi.

**Tình huống C — Tiến trình con có quyền quá rộng.** Một worker chỉ cần đọc một tệp nhưng kế thừa toàn bộ quyền của tiến trình quản trị. Rủi ro là gì? **Worker có thể truy cập nhiều tài nguyên hơn nhiệm vụ cần**, làm tăng phạm vi ảnh hưởng nếu bị lỗi hoặc khai thác.

**Tình huống D — Root bên trong container.** Một tiến trình thấy UID 0 trong container. Có thể kết luận nó có toàn quyền root trên host? **Không.** User namespace, capability, mount và chính sách host có thể giới hạn quyền thực tế.

**Tình huống E — Hai tiến trình cùng UID.** Chúng có chắc chắn cùng mức quyền? **Không.** Nhóm, capability, token, sandbox, namespace và chính sách khác có thể làm ngữ cảnh bảo mật khác nhau.

**Tình huống F — Thiết bị gửi dữ liệu.** Máy chủ chấp nhận chứng thư thiết bị hợp lệ. Có nghĩa người vận hành thiết bị được phép cập nhật firmware? **Không.** Danh tính thiết bị và quyền của người vận hành là hai principal/chính sách khác nhau.

**Tình huống G — Dịch vụ cần đọc một tệp.** Quyền tệp cho phép nhưng sandbox chặn truy cập thư mục. Vì sao vẫn thất bại? **Quyền được kiểm tra ở nhiều lớp.** Được cho phép theo quyền tệp không loại bỏ giới hạn của sandbox hoặc chính sách bảo vệ bổ sung.

## 16. Ghi nhớ

**Danh tính** cho biết chủ thể là ai; **xác thực** kiểm tra bằng chứng danh tính; **ủy quyền** quyết định chủ thể được phép làm gì; **ngữ cảnh bảo mật** tập hợp các thông tin và chính sách được dùng để đưa ra quyết định. Tiến trình thường chạy dưới một danh tính OS, nhưng danh tính đó có thể khác người dùng cuối hoặc credential mà ứng dụng dùng khi gọi dịch vụ.

Khi phân tích một thao tác, hãy xác định **đúng tiến trình, danh tính hiệu lực, nhóm và quyền đặc biệt, tài nguyên, hành động và các lớp chính sách đang áp dụng**. Kiểm soát kế thừa, nâng/hạ quyền, sandbox và credential giúp giới hạn phạm vi ảnh hưởng. Nguyên tắc đặc quyền tối thiểu áp dụng xuyên suốt máy cục bộ, máy chủ, container và thiết bị nhúng, độc lập với ngôn ngữ lập trình.
