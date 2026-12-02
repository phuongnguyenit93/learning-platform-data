# Resource Directory và tổ chức nhiều tài khoản trên Alibaba Cloud

## 1. Bối cảnh và mục tiêu

Khi một ứng dụng trên Alibaba Cloud phát triển từ môi trường thử nghiệm thành hệ thống có nhiều đội, nhiều môi trường và yêu cầu tuân thủ, việc đặt tất cả ECS, VPC, OSS, cơ sở dữ liệu, khóa truy cập và nhật ký trong **một tài khoản** làm tăng phạm vi ảnh hưởng của sự cố. Một lần cấp quyền quá rộng hoặc một thay đổi cấu hình sai có thể tác động đồng thời đến môi trường phát triển và sản xuất.

**Resource Directory** thuộc nhóm dịch vụ quản trị tài nguyên của Alibaba Cloud, cho phép tổ chức nhiều tài khoản Alibaba Cloud thành một cấu trúc quản trị chung. Mỗi tài khoản thành viên vẫn là một ranh giới quản lý tài nguyên và quyền truy cập; thư mục và chính sách ở cấp tổ chức giúp doanh nghiệp áp dụng quy tắc chung nhất quán.

Sau bài học, người học có thể:

- Phân biệt tài khoản quản lý, tài khoản thành viên, thư mục, Resource Directory, Resource Group và RAM.
- Thiết kế cấu trúc nhiều tài khoản theo môi trường, hệ thống và trách nhiệm vận hành.
- Hiểu cách kết hợp quyền truy cập RAM, CloudSSO và chính sách kiểm soát ở cấp tổ chức.
- Lập quy trình tạo hoặc mời tài khoản, áp dụng quản trị nền tảng, kiểm toán và phân bổ chi phí.
- Nhận diện rủi ro khi chuyển tài khoản giữa thư mục, mở rộng tổ chức hoặc đưa tài khoản ra khỏi tổ chức.

Trong phạm vi module **CLOUD_PROVIDERS_ALIBABA**, Resource Directory là lớp tổ chức cần thiết trước khi thiết kế hạ tầng an toàn và có khả năng mở rộng với VPC, ECS, OSS, database, container, serverless và hệ thống sự kiện. Resource Directory không trực tiếp thay thế các dịch vụ này; nó xác định **tài khoản nào sở hữu và vận hành** từng nhóm tài nguyên.

## 2. Vì sao dùng mô hình nhiều tài khoản?

Xét một công ty có ứng dụng đặt hàng, hệ thống phân tích và đội phát triển. Nếu mọi thứ nằm trong một tài khoản, quyền quản trị, hạn mức, hóa đơn và log của các hệ thống thường bị trộn lẫn. Tách tài khoản theo **ranh giới tin cậy và trách nhiệm** tạo ra các lợi ích sau:

| Nhu cầu | Cách nhiều tài khoản hỗ trợ | Điều vẫn phải cấu hình riêng |
| --- | --- | --- |
| Tách sản xuất và thử nghiệm | Production có tài khoản riêng, giảm nguy cơ thao tác nhầm từ Dev/Test | RAM, chính sách triển khai, bảo vệ dữ liệu và mạng |
| Phân quyền nhóm | Gán quyền theo tài khoản mà đội chịu trách nhiệm | CloudSSO/RAM và quy trình phê duyệt quyền |
| Kiểm soát rủi ro | Áp dụng chính sách tổ chức cho nhóm tài khoản | Cấu hình bảo mật từng dịch vụ, giám sát và phản ứng sự cố |
| Theo dõi chi phí | Chi phí có thể được phân tích theo tài khoản, môi trường hoặc hệ thống | Cấu hình thanh toán, ngân sách, nhãn và báo cáo |
| Tập trung kiểm toán | Có thể thu thập log và trạng thái cấu hình từ nhiều tài khoản | Thiết lập ActionTrail, Cloud Config, Log Service và quyền truy cập |
| Mở rộng đội/hệ thống | Tạo tài khoản mới theo cùng quy chuẩn | Tự động hóa khởi tạo và kiểm tra tuân thủ |

**Lưu ý:** Số lượng tài khoản không tự động tạo ra an toàn. Mỗi tài khoản mới cần có chủ sở hữu, chính sách truy cập, log, ngân sách và quy trình xử lý sự cố. Chỉ tách thêm tài khoản khi có lý do rõ ràng về môi trường, dữ liệu, quyền hạn, giới hạn tài nguyên hoặc trách nhiệm vận hành.

## 3. Các khái niệm cốt lõi

| Khái niệm | Vai trò và phạm vi |
| --- | --- |
| **Resource Directory** | Tổ chức tài khoản thành một cây thư mục để quản trị tập trung. |
| **Management Account** (tài khoản quản lý) | Tài khoản dùng để kích hoạt và quản lý Resource Directory, cấu trúc thư mục, tư cách thành viên và các năng lực quản trị được hỗ trợ. Nên hạn chế sử dụng cho workload thường ngày. |
| **Root Folder** (thư mục gốc) | Điểm gốc của cây thư mục trong Resource Directory. Đây là đối tượng tổ chức, không phải tài khoản root hoặc người dùng root. |
| **Folder** (thư mục) | Nhóm logic có thể chứa thư mục con và tài khoản thành viên; giúp phân cấp quản trị theo đơn vị, môi trường hoặc loại hệ thống. |
| **Member Account** (tài khoản thành viên) | Tài khoản tham gia Resource Directory và sở hữu tài nguyên cloud của riêng mình. |
| **Resource Account** | Loại tài khoản thành viên được tạo thông qua cơ chế Resource Directory; việc quản lý đăng nhập, danh tính, thanh toán phụ thuộc mô hình và cấu hình hỗ trợ của Alibaba Cloud. |
| **Invited Account** | Tài khoản Alibaba Cloud đã tồn tại, được mời và chấp nhận tham gia tổ chức. Cần rà soát quyền sở hữu, cấu hình và thanh toán trước khi đưa vào quản trị chung. |
| **Control Policy** (chính sách kiểm soát) | Giới hạn phạm vi hành động có thể được cấp cho tài khoản thành viên theo chính sách ở cấp tổ chức. **Không tự cấp quyền** cho người dùng. |
| **RAM** (Resource Access Management) | Quản lý danh tính, role, policy và quyền thao tác với tài nguyên trong ngữ cảnh tài khoản. |
| **CloudSSO** | Hỗ trợ quản trị truy cập nhiều tài khoản từ một điểm tập trung, có thể tích hợp hệ thống danh tính của doanh nghiệp. |
| **Resource Group** | Phân nhóm tài nguyên *bên trong một tài khoản* để tổ chức quyền và vận hành; không phải thư mục của Resource Directory. |
| **Tag** (nhãn) | Metadata gắn lên tài nguyên để phân loại, tìm kiếm, tự động hóa và phân tích chi phí. |

Ba cấp độ cần phân biệt:

1. **Resource Directory/Folder** trả lời: *Tài khoản này thuộc đơn vị quản trị nào?*
2. **Alibaba Cloud Account** trả lời: *Tài nguyên và ranh giới quyền thuộc tài khoản nào?*
3. **Resource Group/Tag** trả lời: *Các tài nguyên trong tài khoản được gom theo ứng dụng, đội hoặc trung tâm chi phí ra sao?*

Đặt một ECS vào Resource Group khác **không** làm ECS chuyển sang tài khoản khác. Tương tự, chuyển tài khoản giữa hai Folder trong Resource Directory **không** tự di chuyển ECS, OSS, RDS hay VPC của tài khoản đó.

## 4. Kiến trúc tham khảo cho doanh nghiệp

Giả sử doanh nghiệp vận hành ứng dụng đặt hàng, cần tách môi trường sản xuất, thử nghiệm và dịch vụ dùng chung:

```text
Management Account (quản trị Resource Directory)
    |
    +-- Resource Directory
          |
          +-- Root Folder
                |
                +-- Security
                |     +-- audit-logs-account
                |     +-- security-ops-account
                |
                +-- Shared-Services
                |     +-- shared-network-account
                |     +-- shared-tooling-account
                |
                +-- Production
                |     +-- prod-orders-account
                |     +-- prod-payments-account
                |
                +-- NonProduction
                |     +-- dev-test-account
                |
                +-- Sandbox
                      +-- lab-account
```

Đây là **sơ đồ logic**, không phải cây network hoặc sơ đồ định tuyến. Các tài khoản có thể chạy tài nguyên ở nhiều Region theo nhu cầu; việc đặt chung Folder không tạo kết nối mạng, không tạo quyền đọc tài nguyên lẫn nhau và cũng không tự hợp nhất hóa đơn.

| Tài khoản | Người/nhóm chịu trách nhiệm | Mục đích | Kiểm soát trọng tâm |
| --- | --- | --- | --- |
| Management | Nhóm quản trị nền tảng | Quản lý cấu trúc tổ chức, thành viên, chính sách | MFA, quyền tối thiểu, rất ít tài khoản quản trị |
| Audit Logs | Nhóm kiểm toán/bảo mật | Lưu vết thao tác và log tập trung | Quyền ghi nhận log, giới hạn xóa và thời gian lưu giữ |
| Security Ops | Nhóm an ninh | Tổng hợp cảnh báo, kiểm tra cấu hình | Quyền đọc liên tài khoản có kiểm soát |
| Shared Network | Nhóm network/platform | Quản lý tài nguyên mạng hoặc kết nối chung khi cần | CIDR, route, chia sẻ mạng có chủ đích |
| Production | Đội vận hành ứng dụng | ECS, ACK, OSS, RDS và dịch vụ ứng dụng thật | Triển khai có kiểm soát, sao lưu, hạn chế đặc quyền |
| NonProduction | Đội phát triển/QA | Xây dựng và kiểm thử hệ thống | Ngân sách riêng, thời hạn tài nguyên, quyền phù hợp |
| Sandbox | Người học/đội thử nghiệm | Thử tính năng, làm lab | Hạn mức, ngân sách, vòng đời ngắn, không lưu dữ liệu thật |

Không có một cấu trúc thư mục đúng cho mọi doanh nghiệp. Một tổ chức lớn có thể ưu tiên chia theo đơn vị kinh doanh rồi mới chia theo môi trường; tổ chức nhỏ có thể chỉ cần `Security`, `Production` và `NonProduction`. Tiêu chí quan trọng là **ai sở hữu tài nguyên, yêu cầu bảo mật nào khác nhau và mức độ ảnh hưởng khi xảy ra lỗi**.

## 5. Thiết kế tài khoản và nguyên tắc quản trị

### 5.1. Chọn ranh giới tài khoản

Tách riêng tài khoản khi xuất hiện ít nhất một nhu cầu đáng kể: môi trường Production cần bảo vệ chặt hơn Dev; dữ liệu nhạy cảm có người quản lý riêng; hệ thống có đội trực vận hành độc lập; ngân sách và hóa đơn phải quy trách nhiệm rõ; workload có giới hạn hoặc rủi ro vận hành cần cô lập.

Một quy tắc thực dụng là: **tạo tài khoản theo ranh giới quản trị, dùng Resource Group và Tag để phân nhỏ bên trong**. Không cần tạo một tài khoản mới chỉ vì thêm một microservice nhỏ nếu tất cả dùng cùng đội, mức tin cậy, yêu cầu kiểm toán và vòng đời.

### 5.2. Quy ước tên và metadata

Tên tài khoản và Folder nên giúp người trực vận hành nhận ra trách nhiệm trong lúc xảy ra sự cố. Ví dụ:

```text
<environment>-<workload>-<purpose>
prod-orders-app
prod-payments-db
nonprod-orders-test
shared-network-hub
sec-audit-logs
```

Cần lưu ở hệ thống quản lý tài sản hoặc bảng đăng ký nội bộ các thuộc tính: mã/tên tài khoản, Folder, chủ sở hữu kỹ thuật, người chịu trách nhiệm chi phí, môi trường, mức độ nhạy cảm dữ liệu, vùng triển khai được phép, trạng thái log, trạng thái ngân sách và ngày rà soát gần nhất.

Với tài nguyên bên trong tài khoản, dùng nhãn nhất quán, chẳng hạn `Environment=Production`, `Application=Orders`, `Owner=Platform`, `CostCenter=CC100`. Khả năng hỗ trợ Tag tùy loại tài nguyên; báo cáo chi phí theo Tag phải được cấu hình và kiểm tra thực tế.

### 5.3. Phân công trách nhiệm

- **Platform team:** thiết kế cấu trúc Resource Directory, tạo tài khoản, cấu hình nền tảng và tự động hóa.
- **Security team:** quy định giới hạn truy cập, bảo vệ log, kiểm toán cấu hình và giám sát sự kiện bất thường.
- **Application team:** triển khai workload trong tài khoản được giao, quản lý tính sẵn sàng và chi phí.
- **Finance/FinOps:** quyết định mô hình thanh toán, theo dõi ngân sách, cảnh báo và phân bổ chi phí.

Tài khoản quản lý nên được sử dụng cho hoạt động quản trị tổ chức. Việc chạy workload ứng dụng thường ngày tại đây có thể làm tăng rủi ro cho chức năng quản trị tập trung.

## 6. Quyền truy cập và chính sách kiểm soát

### 6.1. RAM, CloudSSO và Control Policy có nhiệm vụ khác nhau

**RAM** cấp quyền cho người dùng, role hoặc quy trình trong phạm vi được định nghĩa. **CloudSSO** hỗ trợ cấp và thu hồi quyền vào nhiều tài khoản thông qua quản trị danh tính tập trung. **Control Policy** thiết lập giới hạn ở cấp tổ chức để tài khoản thành viên không thể vượt khỏi các nguyên tắc được áp dụng.

Có thể hình dung quyền thực tế qua mô hình sau:

```text
Định danh đã được xác thực
          |
          v
RAM / vai trò được gán: có quyền thực hiện hành động?
          |
          v
Control Policy áp dụng cho tài khoản: hành động có bị chặn?
          |
          v
Các điều kiện và cơ chế kiểm soát khác của dịch vụ: có thỏa?
          |
          v
Alibaba Cloud cho phép hoặc từ chối yêu cầu
```

Đây là **mô hình tư duy**, không phải mô tả đầy đủ bộ máy đánh giá policy. Một quyền `Allow` từ RAM không thể vượt qua giới hạn `Deny` có hiệu lực ở cấp tổ chức. Ngược lại, nới Control Policy không tự biến người dùng thành quản trị viên; họ vẫn cần quyền hợp lệ từ RAM hoặc cơ chế phân quyền tương ứng.

**Ví dụ:** Lập trình viên có quyền tạo và cập nhật ECS trong tài khoản Dev, nhưng không có quyền thao tác Production. Người vận hành Production có role triển khai riêng và phải sử dụng danh tính được xác thực mạnh. Chính sách tổ chức hạn chế các hành động quản trị nguy hiểm đối với nhóm tài khoản Production. Đội bảo mật có quyền đọc trạng thái và log theo đúng phạm vi kiểm toán, không mặc định có quyền thay đổi workload.

### 6.2. Kế hoạch guardrail theo mức rủi ro

| Mục tiêu | Công cụ chính | Cần kiểm chứng |
| --- | --- | --- |
Không dùng AccessKey dài hạn cho automation khi có lựa chọn tạm thời | RAM Role, STS, CloudSSO và quản lý bí mật | Pipeline nhận quyền đúng thời điểm, quyền hết hạn phù hợp |
Hạn chế thao tác phá hủy trong Production | RAM và Control Policy theo tính năng được hỗ trợ | Người không được phép không thể xóa/chỉnh sửa tài nguyên trọng yếu |
Bảo vệ nhật ký kiểm toán | Quyền ghi/đọc/xóa, thiết lập lưu trữ, kiểm soát tổ chức phù hợp | Log từ tài khoản mục tiêu được ghi nhận, không bị sửa/xóa trái phép |
Phát hiện cấu hình OSS, VPC, ECS không đạt chuẩn | Cloud Config, quy tắc kiểm tra và cảnh báo | Quy tắc thực sự đánh giá tài nguyên ở các tài khoản yêu cầu |
Kiểm soát người được dùng môi trường Production | CloudSSO/RAM, MFA, phê duyệt truy cập | Quyền được cấp và thu hồi khi nhân sự/nhóm thay đổi |
Giảm rủi ro chi phí bất thường | Ngân sách, cảnh báo và kiểm tra mức sử dụng | Cảnh báo tới đúng chủ sở hữu trước khi vượt ngưỡng |

Khi thiết kế Control Policy, trước hết cần kiểm tra **các hành động, điều kiện, đối tượng và cấp gắn policy thực sự được dịch vụ hỗ trợ** tại thời điểm triển khai. Không nên tự giả định rằng mọi yêu cầu vận hành (như giới hạn Region, bảo vệ một bucket hoặc ép bật log) đều có thể thực hiện chỉ bằng một Control Policy.

Một bản mô tả quy tắc trước khi chuyển thành policy thật có thể viết như sau:

```yaml
# Ví dụ tài liệu thiết kế - KHÔNG phải cú pháp Control Policy có thể triển khai
scope: Production
rules:
  - objective: Chi role triển khai được phep thay doi workload
    enforcement: RAM roles + central access management
  - objective: Chan hanh dong huy hoai duoc quy dinh
    enforcement: Supported Control Policy + RAM permissions
  - objective: Phat hien tat hoac thay doi ghi log
    enforcement: ActionTrail + monitoring alerts + access controls
validation:
  - allowed_operation_succeeds
  - forbidden_operation_is_denied
  - security_event_is_recorded
```

Viết mục tiêu và cách kiểm chứng trước giúp tránh nhầm giữa chính sách **ngăn chặn** và quy tắc **phát hiện**. Hãy thử chính sách trên tài khoản kiểm thử trước khi mở rộng phạm vi; thay đổi chính sách ở Folder cha có thể ảnh hưởng các tài khoản bên dưới theo cơ chế áp dụng của dịch vụ.

### 6.3. Truy cập xuyên tài khoản

Folder chung không tạo quyền xuyên tài khoản. Nếu pipeline ở tài khoản Tooling cần triển khai vào tài khoản Production, hãy dùng một **RAM Role trong tài khoản đích** với trust policy phù hợp, gán đúng quyền triển khai và sử dụng cơ chế lấy thông tin xác thực tạm thời qua **STS AssumeRole** khi được phép.

Luồng ý tưởng:

```text
CI/CD trong shared-tooling-account
        |
        | xác thực danh tính và được phép đảm nhận role
        v
STS / RAM Role ở prod-orders-account
        |
        | quyền tạm thời, phạm vi giới hạn
        v
Triển khai ứng dụng vào ECS / ACK / OSS theo quyền được cấp
```

Thiết kế này cần cả **quyền cho phép ở phía gọi**, **quan hệ tin cậy ở role đích**, **quyền thao tác của role** và giới hạn tổ chức có hiệu lực. Không truyền AccessKey của quản trị viên Production vào pipeline chỉ để triển khai thuận tiện.

## 7. Quy trình triển khai Resource Directory

### Bước 1: Chuẩn bị trước khi kích hoạt

Xác định tài khoản sẽ làm Management Account, người quản trị dự phòng, danh sách tài khoản hiện tại, người sở hữu, yêu cầu tuân thủ và mô hình thanh toán. Thiết lập bảo vệ đăng nhập mạnh, hạn chế tài khoản quản trị và bảo đảm có phương án khôi phục quyền truy cập khi cần.

Thống nhất sơ đồ Folder, cách đặt tên, nguyên tắc tạo tài khoản mới và mức tối thiểu về log, quyền, ngân sách. Tính năng và điều kiện kích hoạt Resource Directory có thể phụ thuộc trạng thái xác minh tài khoản hoặc yêu cầu dịch vụ, cần kiểm tra trực tiếp trong console và tài liệu Alibaba Cloud của phiên bản đang dùng.

### Bước 2: Kích hoạt Resource Directory và tạo thư mục

Từ tài khoản quản lý, mở Resource Management/Resource Directory, hoàn thành điều kiện kích hoạt và xác nhận cấu trúc Root. Tạo các Folder phù hợp, ví dụ `Security`, `Shared-Services`, `Production`, `NonProduction` và `Sandbox`.

**Điểm kiểm tra:** người quản trị nhìn thấy cây thư mục, biết tài khoản nào là Management Account, ai có quyền thay đổi cấu trúc và quy trình phê duyệt thay đổi Folder.

### Bước 3: Tạo hoặc mời tài khoản thành viên

- **Tạo Resource Account mới:** phù hợp với workload mới do tổ chức chủ động quản lý. Xác minh thông tin tài khoản, cơ chế quản trị ban đầu và trách nhiệm thanh toán.
- **Mời tài khoản có sẵn:** phù hợp với hệ thống đang chạy. Chủ tài khoản cần chấp nhận lời mời; trước đó rà soát quyền admin, dữ liệu hiện có, hợp đồng/billing, log và các cấu hình có thể chịu tác động khi gia nhập tổ chức.

Đưa tài khoản vào đúng Folder và cập nhật bảng đăng ký. Việc thêm thành viên không tự di chuyển hoặc tái cấu hình toàn bộ tài nguyên đang có trong tài khoản đó.

**Điểm kiểm tra:** tài khoản xuất hiện đúng vị trí trong cây tổ chức, trạng thái tham gia hợp lệ, chủ sở hữu nội bộ và mục đích sử dụng rõ ràng.

### Bước 4: Thiết lập ranh giới quyền và policy

Thiết kế nhóm quyền theo trách nhiệm: quản trị tổ chức, kiểm toán, vận hành Production, triển khai ứng dụng, Developer, Finance. Cấu hình danh tính tập trung qua CloudSSO khi phù hợp; sử dụng RAM Role, RAM Policy và quyền tạm thời cho hoạt động liên tài khoản.

Nếu sử dụng Control Policy, xác định chính xác phạm vi áp dụng (Root, Folder hoặc thành viên theo khả năng dịch vụ), kiểm tra hiệu lực kế thừa và thử trên phạm vi hẹp. Một thay đổi ở cấp cao có thể chặn cả thao tác vận hành hợp lệ.

**Điểm kiểm tra:** người dùng Dev truy cập đúng Dev; role Production thực hiện đúng hành động được phép; yêu cầu trái quyền bị từ chối; quyền quản trị khẩn cấp được kiểm soát và ghi log.

### Bước 5: Chuẩn hóa bảo mật và kiểm toán

Thiết lập ghi nhận sự kiện với ActionTrail, thu thập log phù hợp qua Log Service (SLS), giám sát với CloudMonitor và đánh giá cấu hình qua Cloud Config. Khi tập trung dữ liệu từ nhiều tài khoản, kiểm tra tính năng tổ chức/liên tài khoản mà từng dịch vụ hỗ trợ, quyền ghi vào nơi lưu trữ đích, thời gian giữ log và quyền truy vấn.

Kiểm tra các cấu hình bảo mật trên tài khoản thành viên, như RAM, quyền public của OSS, security group của ECS, mã hóa dữ liệu và sao lưu RDS. Tách account **không tự bật** các biện pháp bảo vệ đó.

**Điểm kiểm tra:** tạo một sự kiện thử nghiệm có kiểm soát trong tài khoản thành viên và xác nhận log/sự kiện được ghi nhận và người kiểm toán được phép xem.

### Bước 6: Thiết kế kết nối và triển khai hạ tầng

Các VPC khác tài khoản không tự liên thông nhờ Resource Directory. Khi cần liên lạc, thiết kế giải pháp được Alibaba Cloud hỗ trợ như Cloud Enterprise Network (CEN) hoặc cơ chế kết nối VPC phù hợp; kiểm tra CIDR, route, security group, DNS và quyền chia sẻ tài nguyên.

Với ECS, ACK, OSS, RDS hoặc hệ thống sự kiện, triển khai workload trong tài khoản đích bằng IaC/pipeline có quyền tạm thời. Quản lý tham số và secret riêng theo môi trường để Dev không vô tình sử dụng dữ liệu Production.

**Điểm kiểm tra:** chỉ các luồng kết nối được thiết kế mới hoạt động; mọi hành động triển khai gắn với danh tính, tài khoản và log kiểm toán phù hợp.

### Bước 7: Thiết lập ngân sách và quản lý vòng đời

Xác định mối quan hệ thanh toán giữa các tài khoản theo khả năng hỗ trợ và hợp đồng đang dùng. Cấu hình ngân sách/cảnh báo theo tài khoản hoặc chiều phân tích chi phí khả dụng, gắn Tag cho tài nguyên, định kỳ rà soát tài nguyên nhàn rỗi.

Không mặc định rằng tham gia cùng Resource Directory thì chi phí tự động được thanh toán chung, có cùng chủ hóa đơn hoặc có thể phân bổ chính xác theo Tag. Các phần đó phải được cấu hình và đối soát riêng với công cụ Billing/FinOps.

**Điểm kiểm tra:** báo cáo cho thấy khoản chi của từng ứng dụng/môi trường, cảnh báo đến đúng người, tài khoản Sandbox có chủ sở hữu và lịch rà soát/xóa tài nguyên thử nghiệm.

## 8. Tình huống thực tế: đưa ứng dụng đặt hàng lên nhiều tài khoản

Giả sử đội sản phẩm cần một hệ thống đặt hàng hoạt động liên tục, có Dev/Test và Production. Một thiết kế ban đầu hợp lý:

| Thành phần | Tài khoản đặt | Vì sao |
| --- | --- | --- |
Môi trường phát triển và kiểm thử | `dev-test-account` | Dev có thể thử tính năng mà không ảnh hưởng Production |
API đặt hàng trên ECS/ACK | `prod-orders-account` | Chủ sở hữu, quyền triển khai và ngân sách Production rõ ràng |
RDS/OSS chứa dữ liệu khách hàng | Tài khoản Production tương ứng theo thiết kế dữ liệu | Áp dụng bảo vệ dữ liệu, backup và quyền truy cập riêng |
Pipeline build và công cụ chung | `shared-tooling-account` | Dùng role tạm thời để triển khai vào tài khoản đích |
Log và kiểm toán tập trung | `audit-logs-account` | Thu thập và bảo vệ nhật ký theo phạm vi dịch vụ hỗ trợ |
Phân tích rủi ro và kiểm tra cấu hình | `security-ops-account` | Tách nhiệm vụ quan sát an ninh với người vận hành ứng dụng |

Khi lập trình viên đẩy mã, pipeline chạy thử trong Dev; với bản phát hành đã được duyệt, pipeline sử dụng role triển khai của Production và chỉ được phép cập nhật các thành phần đã quy định. ActionTrail ghi nhận các sự kiện quản trị theo cấu hình; hệ thống giám sát gửi cảnh báo khi có thay đổi bất thường hoặc chi phí vượt ngưỡng.

Nếu một người dùng Dev bị lộ thông tin xác thực, phạm vi thiệt hại có thể được thu hẹp nhờ tài khoản và quyền truy cập tách biệt, với điều kiện các role liên tài khoản, policy và secret đã được cấu hình đúng. **Đặt khác Folder nhưng tái sử dụng AccessKey quản trị chung** sẽ làm mất phần lớn lợi ích phân tách.

## 9. Thay đổi cấu trúc và vòng đời tài khoản

Khi tổ chức lớn lên, doanh nghiệp có thể thêm Folder, tạo thành viên, điều chỉnh trách nhiệm hoặc chuyển tài khoản thành viên sang Folder khác. Mọi thay đổi cấu trúc nên có quy trình:

1. Xác định **tài khoản chịu tác động**, người chịu trách nhiệm và thời điểm triển khai.
2. Kiểm tra chính sách được áp dụng tại Folder cũ và Folder mới, đặc biệt chính sách kế thừa và quyền triển khai.
3. Kiểm tra tác động tới SSO/RAM, truy cập tự động hóa, hoạt động audit và cảnh báo.
4. Thực hiện thay đổi qua tài khoản/role có thẩm quyền.
5. Kiểm chứng thao tác hợp lệ và thao tác phải bị chặn; xác nhận log, chi phí và metadata vẫn theo dõi được.

Ví dụ, chuyển `dev-test-account` sang Folder `Production` có thể làm tài khoản chịu các ràng buộc Production và khiến pipeline Dev thất bại. Đây là tác động quản trị có thể dự đoán, dù không có ECS hoặc RDS nào được di chuyển.

Khi ngừng sử dụng tài khoản, cần phân biệt **loại khỏi Resource Directory**, **chuyển quyền sở hữu**, **dừng workload** và **đóng tài khoản**. Đây là các hành động khác nhau, có điều kiện, dữ liệu và hệ quả thanh toán khác nhau. Luôn kiểm tra sao lưu, tài nguyên còn chạy, log lưu giữ, dependency xuyên tài khoản, hóa đơn tồn đọng và chính sách giữ dữ liệu trước khi thực hiện.

## 10. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
Tài khoản không xuất hiện trong Folder dự kiến | Lời mời chưa được chấp nhận, thao tác tạo thành viên chưa hoàn tất hoặc tài khoản được đặt sai Folder | Kiểm tra trạng thái thành viên và quyền của người quản trị Resource Directory |
Người dùng có RAM Allow nhưng API vẫn bị từ chối | Control Policy có hiệu lực, điều kiện RAM, resource policy, trust role hoặc ràng buộc dịch vụ | Đối chiếu hành động cụ thể, policy ở cấp tài khoản và các cấp cha, log yêu cầu bị từ chối |
Pipeline chạy ở Dev nhưng thất bại ở Production | Chưa cấu hình AssumeRole/trust hoặc role đích thiếu quyền; Production có giới hạn riêng | Kiểm tra danh tính nguồn, trust policy, quyền role và chính sách tổ chức |
VPC ở hai tài khoản không kết nối | Resource Directory không tự tạo kết nối mạng | Xem lại thiết kế CEN/VPC, CIDR, route, DNS, security group và cấu hình liên tài khoản |
Không thấy log từ một tài khoản thành viên | Chưa bật nguồn log, cấu hình phạm vi Region/tài khoản thiếu hoặc quyền chuyển log sai | Tạo sự kiện thử có kiểm soát và lần theo luồng thu thập đến nơi lưu |
Báo cáo chi phí thiếu khoản chi hoặc không đúng đội | Thiếu thiết lập billing, Tag không đồng nhất, phạm vi báo cáo hoặc độ trễ dữ liệu | Đối soát số liệu cấp tài khoản, ngân sách và quy tắc phân bổ |
Sau khi chuyển Folder, quản trị viên không thể thực hiện thao tác | Chính sách kiểm soát mới có hiệu lực | Rà soát policy được kế thừa, khôi phục quyền theo quy trình quản trị được phê duyệt |

Khi điều tra lỗi phân quyền, tránh xử lý bằng cách cấp quyền quản trị toàn bộ tài khoản. Hãy xác định **danh tính nào**, **tài khoản nào**, **API nào**, **tài nguyên nào** và **policy nào** quyết định kết quả.

## 11. Bài thực hành gợi ý

**Bài toán:** thiết kế tổ chức Alibaba Cloud cho đội có một ứng dụng giao dịch, một môi trường Dev/Test, một nhóm Security và một nhóm vận hành dùng chung.

**Điều kiện:** dùng tài khoản lab hoặc môi trường được phép thay đổi cấu trúc. Nếu chưa có quyền tạo Resource Directory thật, có thể hoàn thành bài thiết kế trên giấy/IaC mô phỏng và trình bày các bước sẽ kiểm chứng. Không thử policy giới hạn rộng trên tài khoản Production đang phục vụ khách hàng.

**Các việc cần thực hiện:**

1. Vẽ cây thư mục `Security`, `Shared-Services`, `Production`, `NonProduction`; liệt kê ít nhất bốn tài khoản thành viên và người sở hữu.
2. Lập ma trận ba vai trò: Developer, Production Operator, Security Auditor. Xác định ai được đọc, triển khai hoặc thay đổi cấu hình ở từng tài khoản.
3. Đề xuất hai biện pháp ngăn chặn bằng IAM/chính sách tổ chức và hai biện pháp phát hiện bằng log/giám sát; chỉ rõ công cụ dự kiến và điều kiện cần xác minh.
4. Mô tả cách pipeline ở Shared Services đảm nhận RAM Role tại Production bằng thông tin xác thực tạm thời.
5. Thiết kế nhãn `Environment`, `Application`, `CostCenter`, ngân sách Dev và Production, chủ sở hữu cảnh báo.
6. Lập checklist khi chuyển một tài khoản từ NonProduction sang Production.

**Đầu ra mong đợi:** một sơ đồ tổ chức, bảng tài khoản/chủ sở hữu, ma trận quyền, phương án log và chi phí, cùng các bước kiểm chứng có tiêu chí đạt/trượt. Ví dụ tiêu chí: Developer triển khai được vào Dev nhưng bị từ chối ở Production; Auditor đọc được log đã chỉ định nhưng không sửa workload; phí sử dụng được đối soát theo tài khoản; thay đổi Folder không làm mất log hay phá vỡ pipeline hợp lệ.

## 12. Ghi nhớ khi thiết kế hệ thống thật

- **Resource Directory quản lý cấu trúc tài khoản**; tài nguyên và mạng vẫn nằm trong từng tài khoản, từng Region và các dịch vụ riêng.
- **Folder là đơn vị phân cấp chính sách và tổ chức**, không phải cơ chế tự động chuyển tài nguyên hoặc cấp quyền liên tài khoản.
- **RAM/CloudSSO quản lý ai có quyền làm gì**; Control Policy có thể giới hạn phạm vi quyền được phép nhưng không cấp quyền thay RAM.
- **Phân tách tài khoản phải đi cùng nền tảng vận hành**: bảo vệ danh tính, logging, cấu hình bảo mật, backup, ngân sách và quy trình thay đổi.
- **Mỗi thay đổi ở cấp tổ chức có thể ảnh hưởng nhiều workload**; cần kiểm chứng ở phạm vi hẹp, theo dõi kết quả và có kế hoạch khôi phục phù hợp.

Các tên màn hình, giới hạn tính năng, loại policy và yêu cầu tài khoản có thể thay đổi theo phiên bản dịch vụ Alibaba Cloud. Khi triển khai thực tế, đối chiếu với tài liệu chính thức của **Resource Management / Resource Directory**, **Resource Access Management (RAM)**, **CloudSSO**, **ActionTrail**, **Cloud Config** và **Billing Management** cho khu vực và loại tài khoản đang sử dụng.
