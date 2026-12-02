# Bastionhost và kiểm soát phiên truy cập quản trị trên Alibaba Cloud

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của **Alibaba Cloud Bastionhost** trong bảo vệ hạ tầng và ứng dụng, phân biệt Bastionhost với máy chủ jump host tự vận hành.
2. Thiết kế đường truy cập quản trị tới Elastic Compute Service (ECS) qua một điểm kiểm soát tập trung; kết hợp VPC, security group, tài khoản định danh và xác thực đa yếu tố.
3. Cấu hình theo đúng trình tự: thêm tài sản và tài khoản tài sản, tạo hoặc nhập người dùng, cấp quyền trên tài sản/tài khoản, gắn chính sách kiểm soát, rồi kiểm tra phiên truy cập.
4. Vận dụng phê duyệt truy cập, giới hạn lệnh và giao thức, giám sát phiên theo thời gian thực, ngắt phiên bất thường và truy xuất bằng chứng kiểm toán.
5. Nhận biết giới hạn của kiểm toán phiên, các đường truy cập có thể bỏ qua Bastionhost và cách kiểm chứng hiệu lực của kiến trúc.

## 1. Vì sao cần Bastionhost?

Trong một hệ thống Alibaba Cloud, nhóm vận hành thường phải đăng nhập vào hàng chục hoặc hàng trăm ECS để cập nhật ứng dụng, điều tra lỗi, thay đổi cấu hình và xử lý sự cố. Cách làm đơn giản ban đầu là mở SSH (thường cổng 22) hoặc RDP (thường cổng 3389) cho địa chỉ IP của từng kỹ sư. Cách này tạo ra nhiều khó khăn:

- **Bề mặt tấn công lớn:** nhiều máy trực tiếp nhận kết nối quản trị; khi thông tin xác thực bị lộ, kẻ tấn công có thêm đường vào.
- **Quyền khó thu hồi:** mật khẩu hoặc SSH key dùng chung có thể vẫn tồn tại sau khi nhân sự chuyển vai trò.
- **Thiếu khả năng quy trách nhiệm:** nhật ký hệ điều hành ghi nhận tài khoản như root hoặc Administrator nhưng chưa chắc chỉ ra được kỹ sư nào thực hiện lệnh.
- **Thiếu kiểm soát theo phiên:** khó yêu cầu phê duyệt trước khi truy cập máy production, xem lại diễn biến thao tác, hoặc ngắt ngay một phiên nguy hiểm.
- **Kiểm toán phân tán:** log của từng máy phải thu thập, chuẩn hóa và bảo vệ riêng.

**Alibaba Cloud Bastionhost** là dịch vụ quản lý vận hành và kiểm toán bảo mật dạng SaaS được mua, kích hoạt và quản trị riêng. Dịch vụ tập trung việc định danh người vận hành, phân quyền trên tài sản, thực thi chính sách thao tác và lưu dấu vết phiên. Nó không tự động thay thế security group hay các cơ chế bảo vệ ở hệ điều hành.

Có thể hình dung ba câu hỏi mà Bastionhost giúp trả lời:

| Câu hỏi kiểm soát | Cơ chế tương ứng |
| --- | --- |
| Ai đang yêu cầu truy cập? | Người dùng Bastionhost, liên kết nguồn định danh, xác thực đa yếu tố |
| Người đó được truy cập đâu, bằng tài khoản nào và làm gì? | Phân quyền tài sản/tài khoản, chính sách theo người dùng và tài sản, phê duyệt |
| Người đó đã làm gì trong một phiên cụ thể? | Nhật ký truy cập, dữ liệu lệnh, ghi hình phiên theo giao thức được hỗ trợ, theo dõi thời gian thực |

> Bastionhost chỉ kiểm toán được hoạt động **đi qua** nó. Nếu kỹ sư vẫn kết nối SSH/RDP trực tiếp tới ECS qua đường mạng khác thì hoạt động đó nằm ngoài luồng kiểm soát của Bastionhost. Vì vậy, thiết kế mạng và quy trình truy cập là một phần không thể tách rời.

## 2. Mô hình kiến trúc và ranh giới tin cậy

~~~mermaid
flowchart LR
    U["Kỹ sư vận hành<br/>hoặc nhà thầu"] --> N["Mạng nguồn được phép<br/>VPN / mạng nội bộ / IP cố định"]
    N --> B["Alibaba Cloud Bastionhost<br/>Xác thực · Phân quyền · Chính sách<br/>Trung chuyển · Kiểm toán"]
    I["RAM / Local / AD-LDAP / IDaaS<br/>và MFA phù hợp"] -. "Xác minh danh tính" .-> B
    B -->|SSH / RDP / giao thức được hỗ trợ| E["ECS trong VPC<br/>Tài khoản hệ điều hành"]
    B -->|Nếu phiên bản hỗ trợ| D["Cơ sở dữ liệu / tài sản khác"]
    B --> A["Dữ liệu phiên và thao tác"]
    A --> L["Simple Log Service<br/>Lưu trữ/tra cứu theo cấu hình"]
    A --> O["OSS<br/>Xuất bản ghi phiên theo cấu hình"]
    C["ActionTrail"] -. "Nhật ký thao tác API/console<br/>trên tài nguyên Alibaba Cloud" .-> L
~~~

Các ranh giới quan trọng:

1. **Lớp mạng:** kỹ sư chỉ tới được địa chỉ vận hành Bastionhost bằng hình thức mạng đã cho phép. ECS chỉ nhận SSH/RDP từ nguồn Bastionhost được xác định trong chính sách mạng.
2. **Lớp danh tính:** một người đăng nhập Bastionhost bằng danh tính riêng. Người đó không nhất thiết phải biết mật khẩu hệ điều hành của ECS.
3. **Lớp cấp quyền:** Bastionhost đánh giá người dùng có quyền đối với *tài sản cụ thể* và *tài khoản truy cập cụ thể* hay không; chính sách bổ sung có thể yêu cầu phê duyệt hoặc giới hạn thao tác.
4. **Lớp phiên và kiểm toán:** kết nối đi qua Bastionhost để tạo bằng chứng truy cập, theo dõi và phản ứng.

**Không đồng nhất ba loại quyền:**

- **RAM (Resource Access Management):** quy định ai có thể thao tác với tài nguyên và API Alibaba Cloud, gồm quyền vào console quản lý Bastionhost.
- **Quyền vận hành trong Bastionhost:** quyết định một người được mở phiên tới ECS, database hoặc ứng dụng nào và dùng tài khoản tài sản nào.
- **Quyền bên trong tài sản:** quyền của Linux/Windows/database sau khi kết nối; chẳng hạn sudo trên Linux hay quyền DBA. Bastionhost không biến tài khoản hệ điều hành có quyền cao thành tài khoản quyền thấp.

Ví dụ, nhân viên có quyền RAM để xem thông tin Bastionhost vẫn không đương nhiên được SSH vào mọi ECS; một người được Bastionhost cấp quyền tới tài khoản linux-readonly cũng không tự nhiên có quyền sửa tệp hệ thống.

### Bastionhost khác jump host tự dựng như thế nào?

| Tiêu chí | Jump host trên ECS tự quản | Alibaba Cloud Bastionhost |
| --- | --- | --- |
| Vai trò ban đầu | Máy trung gian để SSH/RDP | Dịch vụ tập trung quản lý truy cập vận hành và kiểm toán |
| Vận hành nền tảng | Nhóm nội bộ tự vá lỗi, sao lưu, theo dõi máy jump | Nhà cung cấp quản lý nền tảng SaaS; tổ chức vẫn quản lý cấu hình, quyền và kết nối |
| Phân quyền theo người dùng/tài sản/tài khoản | Cần tự tích hợp IAM, SSH/PAM hoặc công cụ khác | Có mô hình quản lý người dùng, tài sản, tài khoản và chính sách |
| Ghi hình, theo dõi, phê duyệt | Cần triển khai thêm công cụ | Tùy khả năng giao thức và phiên bản Bastionhost |
| Rủi ro cần tự xử lý | Máy jump bị chiếm quyền, vận hành, log, sẵn sàng | Cấu hình sai quyền/chính sách/mạng, đường truy cập bỏ qua, lưu giữ audit, phụ thuộc dịch vụ |

Chọn Bastionhost theo nhu cầu thực tế về số lượng tài sản, phiên đồng thời, giao thức, khả năng lưu trữ, yêu cầu kiểm toán và phiên bản dịch vụ. Các chức năng như kết nối web, kiểm toán database hay quản lý môi trường hybrid cloud có thể khác nhau giữa **Basic**, **Enterprise Dual-Engine** và các phiên bản khác. Đối chiếu bảng tính năng của phiên bản tại thời điểm triển khai; không suy ra rằng mọi tính năng đều có ở mọi gói.

## 3. Thiết kế kiểm soát truy cập quản trị

### 3.1. Mạng: không để tồn tại đường vào vòng ngoài

Giả sử có hai ECS trong cùng VPC:

- **ecs-web-prod** chạy Linux, quản trị qua SSH.
- **ecs-admin-win** chạy Windows, quản trị qua RDP.

Nguyên tắc cấu hình mẫu:

| Thành phần | Kết nối được phép | Kết nối cần loại bỏ |
| --- | --- | --- |
| Máy của kỹ sư | Đến Bastionhost qua mạng riêng hoặc địa chỉ vận hành công khai được giới hạn IP | SSH/RDP trực tiếp đến IP công khai của ECS |
| Bastionhost | Đến địa chỉ nội bộ và cổng dịch vụ quản trị của ECS theo quy tắc cần thiết | Đến tài sản ngoài phạm vi cấp quyền |
| Security group của ecs-web-prod | TCP/22 từ địa chỉ nguồn Bastionhost được xác nhận | TCP/22 từ 0.0.0.0/0 hoặc toàn mạng văn phòng chỉ để tiện truy cập |
| Security group của ecs-admin-win | TCP/3389 từ địa chỉ nguồn Bastionhost được xác nhận | TCP/3389 từ Internet |
| Cổng truy cập Bastionhost | Chỉ các nguồn và giao thức vận hành đã được chấp thuận | Mở toàn Internet không kiểm soát |

Một số cổng **kết nối tới Bastionhost** có thể khác cổng của **dịch vụ ở ECS**. Chẳng hạn tài liệu Alibaba Cloud nêu cổng vận hành mặc định của Bastionhost cho SSH là 60022 và RDP là 63389 trong cấu hình liên quan. Không dùng các cổng này thay cho TCP/22 hay TCP/3389 khi viết quy tắc đích tới máy chủ. Hãy kiểm tra cổng hiện hành của instance, hình thức đăng nhập và IP nguồn ra (**egress IP**) thực tế trong console trước khi thay đổi security group.

Với hệ thống nhiều VPC, khác tài khoản hoặc có tài sản on-premises, cần kiểm tra tuyến kết nối, định tuyến, ACL, giải pháp kết nối mạng và tính năng của phiên bản đang dùng. Đặt Bastionhost ở cùng region với ECS là lựa chọn thông thường để thuận tiện truy cập nội bộ, nhưng không bảo đảm tự có kết nối tới mọi VPC/tài khoản.

**Lưu ý triển khai:** sau khi khởi tạo instance, quyền vào cổng vận hành (O&M portal) qua Internet hay mạng riêng có thể đang tắt; phải bật đường truy cập phù hợp và cấu hình danh sách IP được phép. Cho phép nguồn tại hai đầu đường kết nối: người vận hành tới Bastionhost và Bastionhost tới ECS. Chỉ khóa đường truy cập trực tiếp sau khi đã thử thành công đường Bastionhost và có phương án xử lý khẩn cấp được phê duyệt.

### 3.2. Danh tính: mỗi người một tài khoản có thể truy vết

Alibaba Cloud Bastionhost hỗ trợ quản lý người dùng cục bộ hoặc kết nối các nguồn định danh phù hợp như RAM, AD/LDAP hay IDaaS, tùy môi trường và phiên bản.

- Tạo hoặc nhập danh tính **theo cá nhân**, tránh dùng chung tài khoản người vận hành.
- Áp dụng **MFA/2FA**: người dùng RAM cấu hình MFA ở RAM; người dùng cục bộ và AD/LDAP dùng phương thức hai yếu tố mà Bastionhost hỗ trợ như OTP, email, tin nhắn hoặc tích hợp xác thực phù hợp.
- Tách vai trò **quản trị cấu hình**, **người vận hành** và **kiểm toán viên**. Kiểm toán viên cần đọc bằng chứng, theo dõi và có thể ngắt phiên theo quyền được cấp, nhưng không nhất thiết được sửa toàn bộ phân quyền.
- Thiết lập quy trình rút quyền khi đổi nhóm hoặc nghỉ việc: thu hồi quyền tại Bastionhost, vô hiệu danh tính ở nguồn và luân chuyển thông tin xác thực tài sản khi cần.

MFA bảo vệ đăng nhập vào cổng quản trị; nó không thay thế yêu cầu hạn chế tài khoản quyền cao và đường mạng trực tiếp.

### 3.3. Tài sản và tài khoản tài sản là hai đối tượng

**Tài sản (asset)** là host, database hoặc ứng dụng được đưa vào Bastionhost. **Tài khoản tài sản (asset account)** là thông tin dùng để đăng nhập vào tài sản ấy: tài khoản Linux, Windows hay database. Đây là hai thứ cần cấp quyền phối hợp.

Ví dụ:

| Tài sản | Tài khoản tài sản | Ai được sử dụng | Mục đích |
| --- | --- | --- | --- |
| ecs-web-prod | deploy | Nhóm release | Triển khai bản build có kiểm soát |
| ecs-web-prod | ops-readonly | Nhóm trực ca | Kiểm tra log và tình trạng máy |
| ecs-web-prod | root / tài khoản sudo đặc quyền | Nhóm quản trị cấp cao với phê duyệt | Xử lý sự cố đặc biệt |
| ecs-admin-win | win-support | Nhóm hỗ trợ Windows | RDP xử lý vận hành |

Có thể nhóm tài sản và nhóm người dùng để quản lý quy mô lớn, nhưng nguyên tắc vẫn là **quyền tối thiểu theo nhiệm vụ**. Xem xét tính năng quản lý mật khẩu/khóa và xoay vòng theo phiên bản; không mặc định rằng mọi tài khoản hoặc mọi hệ điều hành đều được xoay mật khẩu tự động.

### 3.4. Ma trận quyền và thời điểm cấp quyền

Một ma trận quyền ban đầu:

| Vai trò | Tài sản | Tài khoản | Giao thức | Điều kiện |
| --- | --- | --- | --- | --- |
| On-call | ecs-web-prod | ops-readonly | SSH | MFA; truy cập nguồn đã cho phép |
| Release engineer | ecs-web-prod | deploy | SSH/SFTP khi cần | Giới hạn thời gian triển khai và chuyển tệp |
| Windows support | ecs-admin-win | win-support | RDP | Có quyền trên asset và account |
| Incident commander | ecs-web-prod | tài khoản đặc quyền | SSH | Yêu cầu phê duyệt, ghi nhận lý do và phiên |
| Auditor | Không có quyền mở phiên sửa chữa | — | — | Chỉ xem báo cáo, log, giám sát theo phân quyền |

Ma trận là thiết kế mục tiêu; cần chuyển từng dòng thành **quyền truy cập trên asset/account** và **chính sách kiểm soát** trong console. Nếu hết ca trực hoặc hết hợp đồng, thu hồi quyền thay vì chỉ thay đổi quy trình trên giấy.

## 4. Quy trình triển khai một Bastionhost trên Alibaba Cloud

Quy trình dưới đây dùng ví dụ ECS Linux/Windows trong VPC. Tên nhãn điều hướng có thể thay đổi theo phiên bản giao diện.

### Bước 1: Lập phạm vi và chọn cấu hình instance

Xác định region, VPC, vSwitch, số tài sản, số phiên truy cập đồng thời, loại giao thức, người vận hành và thời gian phải lưu bằng chứng. Kiểm tra bảng tính năng để chọn Basic hay phiên bản cao hơn nếu cần khả năng như database O&M hoặc web O&M. Dự trù phí instance, lưu trữ bản ghi, băng thông và các dịch vụ lưu trữ log liên quan.

Mua và kích hoạt Bastionhost, hoàn thành khởi tạo theo hướng dẫn. Khi được yêu cầu, cấp quyền dịch vụ cần thiết qua service-linked role theo nguyên tắc tối thiểu. Đảm bảo người quản trị có quyền phù hợp trong RAM để quản lý Bastionhost.

### Bước 2: Mở đường truy cập hợp lệ tới O&M portal

Trong cấu hình mạng của instance:

1. Chọn truy cập vận hành qua mạng riêng khi máy kỹ sư có tuyến mạng riêng phù hợp; nếu dùng Internet, giới hạn danh sách IPv4 nguồn công khai cố định.
2. Bật phương thức truy cập O&M cần thiết và cấu hình whitelist. Xác nhận địa chỉ O&M từ giao diện **Overview/Instance Information** thay vì đoán tên miền hoặc IP.
3. Xác định IP nguồn ra của Bastionhost tới ECS và cấu hình security group/VPC ACL liên quan để cho phép kết nối quản trị.
4. Kiểm tra từ máy kỹ sư rằng truy cập O&M portal hoạt động, nhưng truy cập từ nguồn nằm ngoài whitelist thất bại.

**Kiểm tra quan trọng:** Bastionhost có một giao diện quản lý dịch vụ và một đường truy cập vận hành tài sản. Không nhầm quyền đăng nhập Alibaba Cloud console với quyền thực hiện phiên O&M.

### Bước 3: Thêm tài sản và tài khoản kết nối

Trong phần quản lý tài sản:

1. Đồng bộ hoặc nhập ECS cần quản lý; đối với tài sản khác, dùng cơ chế nhập tương ứng được phiên bản hỗ trợ.
2. Khai báo tài khoản dùng để SSH/RDP tới từng ECS, lựa chọn kiểu thông tin xác thực được hỗ trợ.
3. Xác minh Bastionhost có thể kết nối tới IP riêng/cổng của ECS; nếu không, kiểm tra VPC, route, IP, security group, dịch vụ sshd/RDP và thông tin tài khoản.
4. Đặt nhóm tài sản theo môi trường **dev / staging / prod** hoặc theo ứng dụng để dễ gán quyền và rà soát.

Không đưa thông tin xác thực thật vào ví dụ bài học, file script hoặc ticket.

### Bước 4: Nhập người dùng và cấu hình xác thực

Tạo người dùng Bastionhost hoặc nhập từ RAM/nguồn danh tính được hỗ trợ. Bật MFA ở nơi phù hợp với từng loại danh tính; kiểm tra ít nhất một lần đăng nhập bằng tài khoản thử nghiệm, bao gồm trường hợp nhập sai mã hoặc thiếu yếu tố thứ hai.

Lưu ý: tài liệu Alibaba Cloud chỉ rõ MFA của **RAM user** được cấu hình từ phía RAM, còn cấu hình xác thực hai yếu tố toàn cục trong Bastionhost áp dụng cho các nhóm người dùng khác theo cơ chế tương ứng.

### Bước 5: Cấp quyền chính xác trên asset và account

Vào khu vực phân quyền và gán người dùng/nhóm với từng tài sản cùng tài khoản tài sản được phép. Ví dụ gán on-call chỉ với tài khoản ops-readonly trên ecs-web-prod.

Thử hai tình huống:

- Người dùng on-call mở phiên tới tài sản/tài khoản đã được cấp quyền: kết nối thành công khi các điều kiện mạng và MFA đều thỏa.
- Người dùng on-call cố vào tài khoản đặc quyền chưa cấp quyền: không thấy tùy chọn hoặc bị từ chối theo giao diện/luồng truy cập cụ thể.

Tránh gán quyền rộng trên toàn bộ tài sản nếu yêu cầu công việc chỉ ở một nhóm máy.

### Bước 6: Tạo và **gắn** chính sách kiểm soát

Vào **Control Policies**, tạo chính sách đáp ứng nhu cầu:

- Hạn chế địa chỉ IP nguồn có thể thực hiện thao tác.
- Giới hạn giao thức, upload/download, clipboard hoặc ánh xạ ổ đĩa tùy giao thức và khả năng của phiên bản.
- Với Linux SSH, dùng danh sách lệnh cho phép/từ chối hoặc yêu cầu phê duyệt đối với lệnh nhạy cảm.
- Bật phê duyệt trước khi đăng nhập (O&M approval) và yêu cầu ghi lý do nếu quy trình vận hành cần.
- Cấu hình giới hạn thời lượng phiên/token khi phù hợp.

**Tạo chính sách chưa có nghĩa là chính sách đã hoạt động.** Cần gắn với cả đối tượng **người dùng** và **tài sản/tài khoản** trong phạm vi áp dụng. Sau khi sửa chính sách, người vận hành có thể cần đăng nhập lại phiên tới tài sản để nhận hiệu lực cập nhật. Kiểm tra thứ tự ưu tiên nếu có nhiều chính sách trùng phạm vi; không tùy tiện giả định nhiều chính sách sẽ được cộng dồn.

### Bước 7: Thực hiện phiên vận hành và quan sát audit

Người vận hành vào O&M portal, client hoặc giao diện kết nối được phiên bản hỗ trợ, chọn asset đã được cấp quyền và mở phiên.

Quản trị viên hoặc kiểm toán viên có thể dùng khu vực **O&M Audit** để:

- Xem phiên đã kết thúc: người dùng, tài sản, thời điểm bắt đầu/kết thúc, giao thức và bằng chứng hỗ trợ.
- Theo dõi phiên đang diễn ra; khả năng giám sát trực tiếp và ngắt phiên thay đổi theo giao thức.
- Xem log thao tác hoặc lệnh được thu thập, các phê duyệt và báo cáo vận hành.
- Xuất hoặc lưu trữ bằng chứng theo chính sách giữ dữ liệu của tổ chức.

### Bước 8: Chặn đường vòng và nghiệm thu

Khi đã thử thành công luồng Bastionhost, cập nhật security group để chỉ còn nguồn Bastionhost được quyền vào cổng quản trị ECS. Kiểm tra lại từ máy kỹ sư: **đi qua Bastionhost thành công; SSH/RDP trực tiếp không thành công**.

Đây là tiêu chí nghiệm thu rất quan trọng. Nếu người vận hành có thể truy cập thẳng đến ECS, thiết kế chưa bảo đảm rằng toàn bộ phiên đều được audit bởi Bastionhost.

## 5. Kiểm soát phiên theo thời gian thực

Một phiên vận hành có vòng đời cơ bản như sau:

~~~mermaid
sequenceDiagram
    actor U as Người vận hành
    participant B as Bastionhost
    participant A as Cơ chế phê duyệt
    participant E as ECS đích
    participant L as Hệ thống audit
    U->>B: Đăng nhập + xác thực bổ sung
    B->>B: Kiểm tra quyền asset/account và control policy
    alt Cần phê duyệt
        B->>A: Gửi yêu cầu có lý do
        A-->>B: Chấp nhận hoặc từ chối
    end
    alt Được phép
        B->>E: Thiết lập phiên quản trị qua giao thức cho phép
        U->>B: Thao tác trong phiên
        B->>B: Kiểm tra chính sách lệnh/kênh tương ứng
        B->>L: Ghi dữ liệu giám sát/audit được hỗ trợ
        opt Phát hiện hành vi nguy hiểm
            A->>B: Yêu cầu ngắt phiên
            B-->>E: Ngắt phiên được hỗ trợ
        end
        B-->>L: Hoàn thiện bản ghi khi phiên kết thúc
    else Bị từ chối
        B-->>U: Không cho mở phiên
    end
~~~

### 5.1. Kiểm soát trước khi kết nối

Phê duyệt truy cập vận hành cho phép kiểm tra người yêu cầu, tài sản, lý do và tính cần thiết. Khi có tính năng tương ứng, tổ chức có thể kết hợp giới hạn thời gian hiệu lực của O&M token hoặc phiên với quy trình cấp quyền theo ca trực.

Một ticket phê duyệt hợp lý nên ghi: ai yêu cầu, tài sản nào, tài khoản gì, mục đích, khoảng thời gian dự kiến và người chịu trách nhiệm phê duyệt. Không phê duyệt theo thói quen cho mọi yêu cầu vào production.

### 5.2. Kiểm soát lệnh trong phiên SSH

Các chính sách lệnh đối với host Linux có thể gồm:

| Phương án | Khi sử dụng | Rủi ro cần kiểm tra |
| --- | --- | --- |
| Danh sách từ chối (blacklist) | Nhiều lệnh hợp lệ, cần chặn một số lệnh nguy cơ cao | Cú pháp tương đương, script hoặc kênh khác có thể cần quy tắc bổ sung |
| Danh sách cho phép (whitelist) | Tài khoản chỉ được thực hiện nhóm tác vụ hẹp | Dễ gây gián đoạn thao tác hợp lệ nếu định nghĩa chưa đủ |
| Phê duyệt lệnh | Các lệnh nhạy cảm cần đánh giá theo ngữ cảnh | Đòi hỏi người duyệt trực và quy trình khẩn cấp |

Ví dụ về chính sách cho nhóm trực ca: cho phép các thao tác quan sát có kiểm soát; yêu cầu phê duyệt với lệnh khởi động lại hoặc thay đổi dịch vụ; giới hạn shell có quyền cao ở cấp hệ điều hành.

**Ranh giới bảo mật:** bộ lọc lệnh không thể thay thế phân quyền Unix/Windows. Người dùng có sudo không giới hạn, chạy script, trình biên dịch hoặc kênh thực thi khác có thể tạo các đường thao tác khó biểu diễn bằng mẫu lệnh. Thiết kế phải kết hợp quyền hệ điều hành, phân tách tài khoản, chính sách phiên, giám sát và kiểm tra trong thực tế.

### 5.3. Kiểm soát giao thức và chuyển tệp

Đối với SSH/SFTP/RDP, tổ chức có thể cần giới hạn việc tải lên/tải xuống, clipboard hoặc chuyển ổ đĩa. Các khả năng này phụ thuộc giao thức và edition. Không suy ra rằng chỉ bật ghi hình phiên là đã ghi lại chính xác **nội dung** mọi tệp được chuyển.

Riêng database O&M, cần kiểm tra phiên bản và cơ chế audit SQL được hỗ trợ. Không giả định các phiên database đều có video như SSH/RDP.

### 5.4. Ngắt phiên

Khi người kiểm toán phát hiện thao tác đáng ngờ, khả năng **Real-Time Monitoring** cho phép quan sát một số phiên và chặn/ngắt phiên đối với giao thức được hỗ trợ. Tài liệu Bastionhost nêu giám sát trực tiếp SSH/RDP và chặn phiên đối với SSH/RDP/SFTP trong phạm vi chức năng tương ứng.

Ngắt phiên giúp phản ứng nhanh, nhưng vẫn phải xử lý sự cố sau đó: điều tra log, thu hồi quyền hoặc thông tin xác thực, rà soát thay đổi trên máy và tìm hoạt động qua đường truy cập khác.

## 6. Kiểm toán, lưu trữ và truy vết

Một thiết kế audit hiệu quả trả lời được: **ai** kết nối, **đến đâu**, **khi nào**, **qua giao thức nào**, **đã thực hiện thao tác gì** và **bằng chứng nằm ở đâu**.

| Nguồn bằng chứng | Dùng để trả lời | Giới hạn / lưu ý |
| --- | --- | --- |
| Bastionhost session audit | Phiên vận hành trên tài sản: người, đích, thời gian, dữ liệu phiên | Chỉ phiên đi qua Bastionhost và trong phạm vi giao thức được hỗ trợ |
| Lệnh/nhật ký vận hành Bastionhost | Những thao tác mà Bastionhost thu thập được | Phụ thuộc shell, giao thức, cấu hình và cơ chế ghi nhận |
| Bastionhost real-time monitoring | Ai đang thao tác, có cần ngắt phiên? | Khả năng theo dõi/ngắt phụ thuộc giao thức |
| ActionTrail | Tác động qua console/API/SDK lên tài nguyên Alibaba Cloud | Không thay thế bản ghi lệnh bên trong phiên SSH |
| ECS/Linux/Windows log | Đăng nhập hệ điều hành, thay đổi dịch vụ, hoạt động trên host | Cần bảo vệ, đồng bộ thời gian và thu thập riêng |
| Simple Log Service (SLS) / OSS | Tra cứu, lưu trữ hoặc xuất một số log/bản ghi theo cấu hình | Cần chính sách lưu giữ, quyền truy cập, chi phí và bảo vệ dữ liệu |

Theo tài liệu Alibaba Cloud cập nhật giữa năm 2026:

- **Nhật ký lệnh dạng văn bản** và một số **operation logs** có thời gian lưu mặc định **180 ngày**.
- **Video phiên SSH/RDP** phụ thuộc quy tắc lưu trữ của Bastionhost và có thể xuất sang OSS theo khả năng sản phẩm.
- Có thể cấu hình lưu trữ một số loại audit log sang **Simple Log Service** để phục vụ truy vấn và phân tích dài hạn.
- Session audit có phạm vi giao thức nhất định; **không mặc định có video cho mọi phiên**, nhất là truy cập database.

Các mốc trên là thông tin về cơ chế cụ thể trong tài liệu, không phải cam kết rằng tất cả bản ghi luôn tồn tại 180 ngày. Cần kiểm tra edition, dung lượng còn lại, chính sách lưu trữ, quyền xuất và yêu cầu pháp lý nội bộ tại thời điểm triển khai.

Để tăng giá trị bằng chứng:

1. Đồng bộ thời gian trên máy chủ, Bastionhost và hệ thống phân tích log theo cơ chế được hỗ trợ.
2. Giới hạn người có quyền xóa hoặc xuất audit và ghi nhận hoạt động quản trị log.
3. Cấu hình thời gian lưu theo phân loại dữ liệu; cân nhắc SLS/OSS cùng quyền đọc, mã hóa, vòng đời và chống xóa theo yêu cầu tổ chức.
4. Có quy trình truy vết chung giữa ID người dùng Bastionhost, ID phiên, địa chỉ tài sản, ticket thay đổi và sự kiện ActionTrail.
5. Diễn tập truy xuất một phiên mẫu từ lúc được phê duyệt tới khi đóng phiên để bảo đảm có đủ bằng chứng.

## 7. Bài thực hành: giới hạn SSH tới một ECS production giả lập

**Môi trường:** một VPC lab, một ECS Linux thử nghiệm, một Bastionhost hỗ trợ SSH O&M, hai người dùng riêng biệt là **operator-lab** và **auditor-lab**. Mọi địa chỉ, tên tài khoản và IP dưới đây mang tính minh họa; thao tác ở môi trường được phép.

### Yêu cầu nghiệp vụ

- operator-lab được truy cập ECS bằng một tài khoản có quyền hạn chế.
- operator-lab phải xác thực bằng cơ chế MFA thích hợp.
- operator-lab không được truy cập qua SSH trực tiếp từ máy cá nhân.
- auditor-lab xem được dữ liệu kiểm toán nhưng không có quyền SSH sửa máy.
- Một lệnh vô hại dùng để thử chính sách từ chối phải bị chặn, và người vận hành có thể thấy kết quả.

### Các bước thực hiện

1. Kích hoạt Bastionhost trong region/VPC phù hợp với lab; xác nhận đường O&M portal và whitelist hoạt động.
2. Thêm ECS lab vào danh sách tài sản; thêm tài khoản host có quyền tối thiểu; kiểm tra kết nối từ Bastionhost tới ECS.
3. Tạo hai người dùng, phân vai vận hành và kiểm toán; cấu hình yếu tố xác thực thứ hai.
4. Cấp quyền cho operator-lab tới đúng ECS và tài khoản host. Không gán quyền mở phiên tài sản cho auditor-lab.
5. Tạo một control policy dành riêng cho lab: hạn chế IP nguồn, giới hạn giao thức SSH, đưa lệnh **uname -a** vào danh sách từ chối để kiểm chứng. Gắn chính sách cho **đúng người dùng và tài sản**.
6. Đăng nhập bằng operator-lab, mở phiên SSH qua Bastionhost và chạy các lệnh chỉ đọc:

~~~bash
whoami
hostname
date -Is
id
~~~

7. Thử lệnh bị chặn và ghi nhận kết quả kiểm soát:

~~~bash
uname -a
~~~

8. Đăng nhập bằng auditor-lab để kiểm tra log phiên và (nếu được hỗ trợ) dữ liệu lệnh. Kết thúc phiên và kiểm tra bản ghi sau khi hệ thống hoàn thiện.
9. Cập nhật security group để loại đường SSH trực tiếp từ địa chỉ máy kiểm thử; xác nhận kết nối qua Bastionhost vẫn thành công.
10. Gỡ chính sách thử nghiệm, người dùng và tài sản lab hoặc khôi phục cấu hình được cho phép; kiểm tra không còn quyền thử nghiệm tồn tại.

**Kết quả mong đợi:** operator-lab chỉ vào được ECS đã cấp quyền qua Bastionhost; các lệnh chỉ đọc chạy thành công, lệnh thử nghiệm bị từ chối, auditor-lab tra được bằng chứng phiên, và kết nối SSH trực tiếp bị security group chặn.

**Cách chẩn đoán nếu kết quả khác dự kiến:** kiểm tra thứ tự ưu tiên chính sách, chính sách đã được gắn cho cả user và asset chưa, phiên có cần mở mới để nhận chính sách không, shell của host có tương thích audit không, sau đó kiểm tra các lớp mạng và tài khoản.

## 8. Mẫu tình huống vận hành thực tế

### Tình huống A: nhà thầu cần sửa một lỗi production

Nhà thầu chỉ cần SSH tới một ECS trong hai giờ. Người quản trị tạo danh tính riêng, giới hạn IP và MFA, cấp quyền tới đúng tài sản/tài khoản, yêu cầu phê duyệt trước khi mở phiên, ghi ticket xử lý và giữ bằng chứng phiên. Khi kết thúc, thu hồi quyền, vô hiệu danh tính nếu hết hợp đồng và kiểm tra không còn SSH key hay tài khoản thay thế ngoài Bastionhost.

### Tình huống B: tài khoản có dấu hiệu thực hiện lệnh rủi ro

Một operator đang thao tác trên Linux production qua Bastionhost; lệnh có thể gây gián đoạn nằm trong nhóm yêu cầu phê duyệt. Người duyệt từ chối nếu yêu cầu không gắn change ticket hợp lệ. Nếu phiên tiếp tục có dấu hiệu bất thường, kiểm toán viên kiểm tra thời gian thực và ngắt phiên bằng chức năng được hỗ trợ; sau đó lưu bằng chứng, thu hồi quyền tạm thời và điều tra trên ECS/SLS/ActionTrail.

### Tình huống C: cần khôi phục khẩn khi Bastionhost gặp sự cố

Doanh nghiệp nên có quy trình **break-glass** được phê duyệt trước, nêu rõ người có thẩm quyền, thời điểm áp dụng, cơ chế mở đường truy cập khẩn có kiểm soát, log độc lập ở máy chủ/đường mạng và thời điểm đóng lại. Quy trình này phải được diễn tập. Không để một ngoại lệ mở rộng vĩnh viễn trở thành đường bỏ qua Bastionhost thường trực.

## 9. Sự cố thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có khả năng | Hướng kiểm tra |
| --- | --- | --- |
| Không mở được O&M portal | Chưa bật phương thức truy cập; IP ngoài whitelist; thiếu tuyến mạng | Phương thức public/private, danh sách nguồn, địa chỉ portal thực tế và đường mạng |
| Đăng nhập Bastionhost được nhưng không thấy ECS | Chưa nhập asset hoặc thiếu quyền trên asset/account | Asset, nhóm, liên kết quyền người dùng và tài khoản tài sản |
| Thấy ECS nhưng kết nối SSH/RDP thất bại | Security group, route, dịch vụ đích hoặc tài khoản host | Egress IP Bastionhost, cổng 22/3389 đích, VPC, sshd/RDP, thông tin xác thực |
| Bật chính sách nhưng lệnh vẫn chạy | Chưa gắn policy đủ hai phía, ưu tiên policy, phiên cũ, cách khớp lệnh | Gắn user/asset, mức ưu tiên, đăng nhập lại, kiểm tra quy tắc thực thi |
| Không thấy video hoặc dữ liệu lệnh như dự kiến | Giao thức/edition không hỗ trợ; retention; shell không tương thích | Loại phiên, storage rule, khả năng ghi hình SSH/RDP, shell bash/zsh/ksh/dash và dữ liệu log |
| Không thấy hành vi SSH trực tiếp trong audit | Người dùng đi qua đường khác | Rà security group, IP công khai, VPN, NAT, đường mạng ngang, tài khoản hệ điều hành và log host |
| Rủi ro bị khóa truy cập khi siết policy | Chặn hết kênh SSH/SFTP hoặc sửa đường mạng trước khi thử | Kiểm thử với nhóm lab, triển khai theo đợt, bảo đảm đường khôi phục được phê duyệt |

Một hạn chế kỹ thuật cần nhớ: tài liệu Bastionhost mô tả hỗ trợ audit phiên SSH trên các shell như bash, zsh, ksh và dash; các shell khác có thể không tương thích đầy đủ. Ngoài ra, việc theo dõi lệnh không đồng nghĩa nội dung chạy trong mọi chương trình con, script hoặc kênh mã hóa đều được giải nghĩa hoàn toàn.

## 10. Tiêu chí nghiệm thu và vận hành bền vững

Đối với nhóm ECS quan trọng, có thể dùng checklist sau trong đợt rà soát định kỳ:

- [ ] Có danh mục tài sản quản trị, người sở hữu, giao thức và tài khoản đích.
- [ ] Mỗi kỹ sư/nhà thầu sử dụng danh tính riêng; MFA được cấu hình đúng theo nguồn định danh.
- [ ] Quyền tài sản và tài khoản phù hợp vai trò, có quy trình phê duyệt và thu hồi.
- [ ] Chính sách kiểm soát đã gắn với cả người dùng và tài sản, đã được thử bằng tình huống cho phép và từ chối.
- [ ] Security group và mạng chặn SSH/RDP trực tiếp ngoài đường được phê duyệt.
- [ ] Có thể tra cứu phiên, người thực hiện, tài sản, thời gian và bằng chứng tương ứng.
- [ ] Đã thử tính năng giám sát/ngắt phiên theo giao thức đang sử dụng và xác định ai được quyền thực hiện.
- [ ] Đã cấu hình lưu trữ, sao lưu/xuất audit phù hợp thời gian cần giữ và kiểm thử khôi phục bằng chứng.
- [ ] Có hướng xử lý Bastionhost gián đoạn, nhưng ngoại lệ truy cập khẩn được kiểm soát, ghi log và thu hồi.
- [ ] Định kỳ đối chiếu người dùng/tài sản/phiên với ticket, IAM/RAM và log hệ điều hành để phát hiện đường vòng.

### Câu hỏi tự kiểm tra

1. Vì sao nhập một ECS vào Bastionhost chưa đủ để bảo đảm mọi phiên SSH của ECS đó được kiểm toán?
2. Một kỹ sư đã đăng nhập O&M portal thành công nhưng không thấy máy production. Cần kiểm tra những lớp quyền nào?
3. Điểm khác nhau giữa quyền RAM quản lý tài nguyên Alibaba Cloud và quyền Bastionhost mở phiên tới tài khoản Linux là gì?
4. Vì sao không được mặc định tất cả phiên database đều có video hoặc mọi lệnh Linux đều được audit hoàn chỉnh?
5. Nếu đã tạo control policy nhưng lệnh thử nghiệm vẫn chạy, phải kiểm tra những điều kiện nào trước khi kết luận tính năng không hoạt động?

**Gợi ý trả lời:** (1) Phải buộc đường mạng đi qua Bastionhost và thu hẹp đường truy cập trực tiếp. (2) Asset đã nhập, account đã khai báo, quyền user trên asset/account, chính sách kiểm soát và mạng. (3) RAM quản lý quyền tài nguyên/API; Bastionhost cấp quyền vận hành trên tài sản/tài khoản; host còn có quyền hệ điều hành. (4) Khả năng audit phụ thuộc giao thức, edition, shell và loại dữ liệu. (5) Kiểm tra gắn policy ở cả hai phía, độ ưu tiên, quy tắc khớp và mở phiên mới.

## Tài liệu tham khảo

Các tài liệu dưới đây thuộc **Alibaba Cloud Documentation Center** và được dùng để đối chiếu hành vi sản phẩm. Giao diện, edition, tính năng và hạn mức có thể thay đổi; luôn xác nhận tài liệu áp dụng cho instance đang triển khai.

1. [What is Bastionhost?](https://www.alibabacloud.com/help/en/bh/bastionhost/product-overview/product-introduction) — khái niệm và mục tiêu.
2. [Administrator Quick Start](https://www.alibabacloud.com/help/en/bh/bastionhost/getting-started/administrator-quick-start) — nhập tài sản, người dùng, phân quyền, truy cập O&M portal và audit.
3. [O&M overview](https://www.alibabacloud.com/help/en/bh/bastionhost/user-guide/o-and-m-overview) — các phương thức truy cập và hỗ trợ giao thức.
4. [Feature comparison by edition](https://www.alibabacloud.com/help/en/bh/bastionhost/product-overview/functions-and-features) — khác biệt tính năng giữa các phiên bản.
5. [Bastionhost network configuration](https://www.alibabacloud.com/help/en/bh/bastionhost/user-guide/configure-a-bastion-host) — whitelist, security group, cổng, egress IP.
6. [Enable two-factor authentication](https://www.alibabacloud.com/help/en/bh/bastionhost/user-guide/enable-two-factor-authentication) — xác thực đa yếu tố và phân biệt RAM.
7. [Configure a control policy](https://www.alibabacloud.com/help/en/bh/bastionhost/user-guide/create-a-control-policy) — quy tắc lệnh, giao thức, nguồn truy cập và phê duyệt.
8. [O&M auditing](https://www.alibabacloud.com/help/en/bh/bastionhost/user-guide/o-and-m-auditing/) — audit, giám sát phiên và thời gian lưu.
9. [Limits](https://www.alibabacloud.com/help/en/bh/bastionhost/product-overview/before-you-begin) — giới hạn và cảnh báo khả năng kiểm toán.
10. [Services that work with Bastionhost](https://www.alibabacloud.com/help/en/bh/bastionhost/product-overview/services-that-work-with-bastionhost) — kết nối SLS, ActionTrail, RAM.
