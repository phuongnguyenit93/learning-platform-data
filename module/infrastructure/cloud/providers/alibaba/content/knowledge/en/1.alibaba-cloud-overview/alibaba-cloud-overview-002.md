# Nhóm dịch vụ và mô hình trách nhiệm chung trên Alibaba Cloud

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân loại các dịch vụ Alibaba Cloud theo nhu cầu tính toán, mạng, lưu trữ, dữ liệu, container/serverless, tích hợp sự kiện, bảo mật, vận hành và chi phí.
2. Giải thích sự khác nhau về mức độ tự quản trị giữa máy ảo, dịch vụ được quản lý và serverless.
3. Xác định trách nhiệm của Alibaba Cloud và trách nhiệm của khách hàng đối với từng lớp trong một kiến trúc ứng dụng.
4. Đề xuất biện pháp bảo vệ tài khoản, mạng, ứng dụng và dữ liệu, đồng thời xây dựng cách giám sát và kiểm soát chi phí.
5. Phân tích một tình huống cấu hình sai và chỉ ra bên nào cần xử lý, cách khắc phục và phương pháp kiểm chứng.

## 1. Từ nhu cầu ứng dụng đến nhóm dịch vụ đám mây

Alibaba Cloud cung cấp nhiều dịch vụ có thể kết hợp thành một hệ thống: máy chủ chạy mã ứng dụng, mạng riêng kết nối thành phần, bộ lưu trữ tệp, cơ sở dữ liệu, hệ thống xử lý sự kiện, công cụ giám sát và quản trị truy cập. Một hệ thống thực tế hiếm khi chỉ sử dụng một dịch vụ.

Ví dụ, một cửa hàng trực tuyến cần cung cấp API, lưu đơn hàng, chứa hình ảnh sản phẩm, xử lý tác vụ nền và phát hiện sự cố. Mỗi nhu cầu tương ứng với một nhóm dịch vụ khác nhau.

| Nhóm nhu cầu | Dịch vụ tiêu biểu của Alibaba Cloud | Vai trò chính | Câu hỏi khi lựa chọn |
| --- | --- | --- | --- |
| Danh tính và tổ chức tài nguyên | **Resource Access Management (RAM)**, Resource Groups | Quản lý người dùng, vai trò, chính sách truy cập và nhóm tài nguyên | Ai được phép tạo, sửa, xem và xóa tài nguyên? |
| Tính toán bằng máy ảo | **Elastic Compute Service (ECS)** | Cung cấp máy ảo với cấu hình CPU, bộ nhớ, hệ điều hành và đĩa | Có cần quyền kiểm soát hệ điều hành và môi trường chạy không? |
| Co giãn và phân phối tải | **Auto Scaling**, **Server Load Balancer** (ALB/NLB/CLB tùy trường hợp) | Phân phối lưu lượng và thay đổi năng lực xử lý theo tải | Hệ thống xử lý tăng tải hoặc lỗi một máy thế nào? |
| Mạng riêng và kết nối | **Virtual Private Cloud (VPC)**, vSwitch, security group, NAT Gateway, VPN Gateway | Phân đoạn mạng, định tuyến, kiểm soát kết nối ra/vào | Thành phần nào cần Internet, thành phần nào chỉ cần mạng riêng? |
| Lưu trữ đối tượng | **Object Storage Service (OSS)** | Lưu ảnh, tài liệu, bản sao lưu, đối tượng tĩnh | Có cần truy cập đối tượng qua API và chính sách bucket không? |
| Đĩa và hệ thống tệp | Elastic Block Storage (cloud disks), **Apsara File Storage NAS** | Lưu trữ dạng khối cho máy ảo hoặc thư mục dùng chung | Ứng dụng cần gắn đĩa hay chia sẻ hệ thống tệp? |
| Cơ sở dữ liệu quan hệ | **ApsaraDB RDS**, **PolarDB** | Cung cấp cơ sở dữ liệu được quản lý | Dữ liệu có quan hệ, giao dịch và yêu cầu sao lưu/khôi phục nào? |
| Bộ nhớ đệm và dữ liệu khác | **Tair (Redis-compatible)**, Tablestore | Caching, dữ liệu key-value và các mẫu truy cập chuyên biệt | Dữ liệu có cần độ trễ rất thấp hoặc mô hình NoSQL không? |
| Ứng dụng container | **Container Service for Kubernetes (ACK)** | Điều phối vòng đời các workload Kubernetes | Đội ngũ có cần Kubernetes và khả năng kiểm soát cụm không? |
| Triển khai ứng dụng được quản lý | **Serverless App Engine (SAE)** | Chạy ứng dụng mà giảm việc quản trị hạ tầng | Có muốn tập trung vào ứng dụng và vòng đời triển khai không? |
| Hàm theo sự kiện | **Function Compute (FC)** | Chạy mã theo yêu cầu hoặc theo trigger được cấu hình | Tác vụ có phù hợp với sự kiện, thời gian chạy và giới hạn của hàm không? |
| Tích hợp và nhắn tin | **EventBridge**, ApsaraMQ, Simple Message Queue | Kết nối các thành phần bằng sự kiện và thông điệp | Cần xử lý bất đồng bộ, hàng đợi hay phân phối sự kiện không? |
| Quan sát và kiểm toán | **CloudMonitor**, **Simple Log Service (SLS)**, **ActionTrail**, Cloud Config | Thu thập chỉ số, log, lịch sử thao tác và trạng thái cấu hình | Khi xảy ra sự cố có dữ liệu để phát hiện và truy vết không? |
| Bảo mật chuyên dụng | **Security Center**, **Key Management Service (KMS)**, Cloud Firewall, WAF | Phát hiện mối đe dọa, quản lý khóa, bảo vệ mạng và web | Cần lớp kiểm soát bổ sung nào theo mức độ rủi ro? |
| Quản lý chi phí | **Expenses and Costs**, Budget Management, cost allocation tags | Theo dõi chi tiêu, phân bổ chi phí và đặt cảnh báo | Ai chịu chi phí, ngân sách là bao nhiêu và cảnh báo xuất hiện khi nào? |

**Lưu ý:** Đây là bản đồ định hướng, không phải danh mục toàn bộ sản phẩm. Khả năng cung cấp, tên phiên bản, giá, giới hạn và tính năng có thể khác nhau theo vùng (Region), phiên bản dịch vụ và thời điểm. Luôn kiểm tra thông tin của vùng dự kiến triển khai.

### 1.1. Các nhóm dịch vụ phối hợp ra sao?

Hình dung một yêu cầu mua hàng đi qua các bước:

1. Người dùng gọi API bằng HTTPS.
2. Bộ cân bằng tải đưa yêu cầu đến một hoặc nhiều phiên bản ứng dụng chạy trên ECS, ACK hoặc SAE.
3. Ứng dụng truy vấn ApsaraDB RDS để lưu đơn hàng và đọc thông tin sản phẩm.
4. Ảnh sản phẩm nằm trong OSS, được cấp quyền đọc theo nhu cầu.
5. Một sự kiện tạo đơn hàng có thể được gửi đến hệ thống thông điệp để xử lý email, báo cáo hoặc tác vụ nền bằng Function Compute.
6. CloudMonitor, SLS và ActionTrail giúp phát hiện lỗi, theo dõi hiệu năng và kiểm tra hoạt động quản trị.

Các bước trên thể hiện **dịch vụ ứng dụng** và **dịch vụ quản trị** cùng tồn tại. Hệ thống có khả năng chạy được vẫn có thể chưa được bảo vệ hoặc chưa thể vận hành an toàn.

### 1.2. Region, Availability Zone và kiến trúc sẵn sàng cao

- **Region** là khu vực địa lý triển khai tài nguyên. Việc chọn Region ảnh hưởng đến độ trễ, nơi lưu dữ liệu, loại dịch vụ khả dụng và chi phí.
- **Availability Zone (AZ)** là miền hạ tầng tương đối độc lập bên trong một Region. Phân bố workload trên nhiều AZ, khi dịch vụ hỗ trợ, giúp giảm phụ thuộc vào một AZ.
- Một dịch vụ có tính năng sao lưu, bản sao hoặc đa AZ **không đồng nghĩa** ứng dụng tự động có khả năng phục hồi. Cần thiết kế kết nối, chuyển đổi khi lỗi, phục hồi dữ liệu và thử nghiệm thực tế.

Khi chọn Region và AZ, hãy kiểm tra cả ba yếu tố: **yêu cầu của người dùng**, **khả năng cung cấp sản phẩm** và **mục tiêu khôi phục** của hệ thống.

## 2. Mô hình sử dụng dịch vụ quyết định phần việc vận hành

Cùng một bài toán chạy API có thể thực hiện trên ECS, ACK, SAE hoặc FC. Sự khác nhau quan trọng là phạm vi bạn phải tự cấu hình và bảo trì.

| Mô hình/đại diện | Nhà cung cấp quản lý chủ yếu | Người dùng vẫn quản lý | Phù hợp khi |
| --- | --- | --- | --- |
| **IaaS – ECS** | Trung tâm dữ liệu, máy chủ vật lý, lớp ảo hóa và dịch vụ hạ tầng | Hệ điều hành guest, cập nhật bảo mật, middleware, mã ứng dụng, phân quyền, dữ liệu, mạng được cấu hình | Cần quyền kiểm soát hệ điều hành hoặc cài đặt phần mềm riêng |
| **Cơ sở dữ liệu được quản lý – ApsaraDB RDS** | Nền tảng lưu trữ và vận hành cơ sở dữ liệu theo phạm vi sản phẩm/gói dịch vụ | Tài khoản DB, quyền, lược đồ, câu lệnh, cấu hình cho phép, chính sách dữ liệu và kiểm tra khôi phục | Muốn giảm công việc dựng và vận hành DB |
| **Container được quản lý – ACK** | Hạ tầng và control plane theo loại cụm | Container image, ứng dụng, quyền Kubernetes, mạng workload; việc cập nhật node phụ thuộc loại node pool/cụm | Cần khả năng điều phối Kubernetes |
| **Ứng dụng/hàm serverless – SAE/FC** | Nhiều phần hạ tầng và môi trường thực thi hơn | Mã, dependency, cấu hình, quyền truy cập, sự kiện kích hoạt, dữ liệu, bảo mật nghiệp vụ | Muốn giảm việc quản lý máy chủ, ưu tiên triển khai và co giãn |

Hai điểm cần tránh nhầm:

- **Serverless không có nghĩa là không có máy chủ.** Nhà cung cấp quản lý thêm các lớp máy chủ; đội ứng dụng vẫn chịu trách nhiệm cho hành vi của mã và cấu hình.
- **Managed không có nghĩa là an toàn mặc định trong mọi tình huống.** Dịch vụ có thể được bảo vệ tốt ở lớp hạ tầng nhưng dữ liệu vẫn lộ nếu người dùng cấp quyền công khai sai.

Quyết định sử dụng mô hình nào là một sự đánh đổi giữa **quyền kiểm soát**, **khối lượng vận hành**, **khả năng mở rộng**, **độ phù hợp kỹ thuật** và **chi phí tổng thể**.

## 3. Mô hình trách nhiệm chung (Shared Responsibility Model)

Trên Alibaba Cloud, bảo mật được chia thành hai phạm vi:

- **Security of the cloud – bảo mật của đám mây:** Alibaba Cloud chịu trách nhiệm bảo vệ phần hạ tầng và hệ thống nền tảng mà họ vận hành, như cơ sở vật chất, phần cứng, lớp ảo hóa và các thành phần được quản lý của từng dịch vụ.
- **Security in the cloud – bảo mật trong đám mây:** Khách hàng chịu trách nhiệm sử dụng dịch vụ một cách an toàn, gồm cấu hình tài nguyên, quản lý quyền, bảo vệ mã nguồn, dữ liệu và quy trình vận hành của mình.

Ranh giới này **thay đổi theo dịch vụ và cách triển khai**. Tài liệu Well-Architected của Alibaba Cloud còn phân biệt:

1. **Inherited controls:** Khách hàng kế thừa kiểm soát do nhà cung cấp vận hành, ví dụ kiểm soát truy cập vật lý.
2. **Shared controls:** Cả hai cùng thực hiện kiểm soát ở các lớp mình sở hữu, ví dụ quản lý bản vá hoặc cấu hình.
3. **Customer-specific controls:** Khách hàng tự thiết kế và triển khai, ví dụ phân loại dữ liệu nghiệp vụ và phê duyệt quyền truy cập.

### 3.1. Ma trận trách nhiệm theo từng lớp

| Lớp / hoạt động | Alibaba Cloud | Khách hàng | Ví dụ kiểm tra |
| --- | --- | --- | --- |
| An ninh trung tâm dữ liệu, nguồn điện và phần cứng | Bảo vệ và vận hành | Lựa chọn Region phù hợp yêu cầu của tổ chức | Tài liệu phạm vi trách nhiệm và yêu cầu vị trí dữ liệu |
| Hạ tầng mạng và ảo hóa nền tảng | Vận hành lớp nền | Chọn sản phẩm và thiết kế topology mạng của workload | Sơ đồ VPC, vSwitch, kết nối và luồng dữ liệu |
| Tài nguyên mạng do người dùng cấu hình | Cung cấp VPC, security group và cơ chế thực thi | Đặt route, ACL/rule, giới hạn cổng, kết nối public/private | Rà soát rule và thử kết nối từ nơi được/không được phép |
| Hệ điều hành trên ECS | Bảo vệ lớp vật lý, ảo hóa | Cập nhật và gia cố guest OS, gói phần mềm, dịch vụ chạy trên máy | Báo cáo bản vá và lỗ hổng của instance |
| Hệ điều hành/nền tảng dịch vụ managed | Bảo trì phần được quản lý theo dịch vụ | Chọn cấu hình, phiên bản hoặc cửa sổ bảo trì khi có tùy chọn; theo dõi thông báo | Kiểm tra chính sách bảo trì cụ thể của sản phẩm |
| Danh tính, xác thực và phân quyền | Cung cấp RAM, cơ chế xác thực, các tính năng bảo vệ | Tạo user/role, bật MFA, chính sách quyền tối thiểu, quản lý vòng đời credential | Rà soát quyền và thử với tài khoản ít đặc quyền |
| Mã ứng dụng và chuỗi cung ứng | Cung cấp môi trường chạy phù hợp hợp đồng dịch vụ | Kiểm soát mã, dependency, image, secret, kiểm thử và phát hành | SAST/SCA, quét image, kiểm tra biến môi trường |
| Dữ liệu và mã hóa | Cung cấp khả năng lưu trữ, truyền tải và quản lý khóa của sản phẩm | Phân loại dữ liệu, bật/cấu hình mã hóa, chọn khóa và giới hạn quyền đọc/ghi | Đọc lại chính sách bucket/DB/key và kiểm thử truy cập |
| Sao lưu, khôi phục và liên tục kinh doanh | Cung cấp tính năng backup/replication/failover theo gói | Chọn lịch, thời gian giữ, RPO/RTO, xác minh khôi phục và thiết kế DR | Khôi phục thử vào môi trường riêng, đo thời gian và độ mất dữ liệu |
| Quan sát, kiểm toán và phản ứng sự cố | Cung cấp chỉ số, log và dịch vụ cảnh báo tương ứng | Bật và giữ log cần thiết, đặt cảnh báo, phân quyền log, xử lý sự cố | Diễn tập một sự kiện lỗi và kiểm tra khả năng truy vết |
| Chi phí sử dụng | Cung cấp cơ chế tính phí, hóa đơn và công cụ xem chi phí | Tạo tài nguyên phù hợp, gỡ tài nguyên thừa, đặt ngân sách/cảnh báo | Phân tích hóa đơn theo sản phẩm, Region, dự án và tag |

**Nguyên tắc quan trọng:** Công cụ sẵn có khác với công cụ đã được cấu hình đúng. Ví dụ, CloudMonitor có thể cung cấp metric nhưng cảnh báo có thể cần được tạo; OSS có tính năng Block Public Access nhưng vẫn cần kiểm tra thiết lập và chính sách; RDS hỗ trợ backup nhưng người dùng phải biết liệu bản sao lưu đáp ứng RPO/RTO hay chưa.

## 4. Phân định trách nhiệm trên các dịch vụ tiêu biểu

### 4.1. ECS – mức kiểm soát cao đi kèm nhiều trách nhiệm

Alibaba Cloud bảo vệ máy chủ vật lý, cơ sở hạ tầng ảo hóa, mạng nền tảng và dịch vụ điều khiển ECS. Khi tạo instance ECS, khách hàng sở hữu các quyết định trong hệ điều hành guest và ứng dụng:

- Cài và cập nhật hệ điều hành, thư viện, runtime, web server.
- Thiết kế security group theo nguồn, đích, cổng và nguyên tắc quyền tối thiểu.
- Bảo vệ SSH/RDP, không đưa cổng quản trị ra Internet nếu không có yêu cầu được kiểm soát.
- Quản lý role, credential, khóa SSH, secret và quyền truy cập dữ liệu.
- Thiết kế snapshot/backup, giám sát CPU, bộ nhớ, lỗi đĩa và log ứng dụng.

**Tình huống:** API bị khai thác qua phiên bản framework lỗi thời trên ECS. Nhà cung cấp đã bảo vệ lớp hạ tầng, nhưng cập nhật dependency và sửa lỗi API thuộc đội ứng dụng. Nếu cùng lúc security group mở cổng quản trị cho mọi IP, việc thu hẹp rule cũng thuộc trách nhiệm người quản trị tài nguyên.

### 4.2. OSS – độ bền hạ tầng không thay thế chính sách truy cập

OSS cung cấp nền tảng lưu trữ đối tượng; khách hàng vẫn quyết định:

- Bucket nào chứa dữ liệu riêng tư, bucket nào chứa nội dung công khai.
- Quyền qua RAM policy, bucket policy, ACL và **Block Public Access**.
- Cách cấp quyền tải xuống, mã hóa dữ liệu, lưu phiên bản, chính sách vòng đời và phục hồi.
- Cách theo dõi lượng lưu trữ, request, lưu lượng truyền và chi phí.

**Tình huống:** Một bucket ảnh giấy tờ khách hàng được cấu hình công khai. Đây là lỗi **security in the cloud** do chính sách truy cập của khách hàng. Hướng xử lý là ngừng truy cập công khai, rà soát ACL/policy, kiểm tra người đã truy cập và thực hiện quy trình ứng phó sự cố.

Đối với dữ liệu nhạy cảm không cần truy cập ẩn danh, nên giữ Block Public Access, bucket ở chế độ private, dùng RAM role và quyền được giới hạn cho ứng dụng cần truy cập. Không coi CORS là biện pháp thay thế cho xác thực và phân quyền.

### 4.3. ApsaraDB RDS – được quản lý nhưng vẫn có quyết định nghiệp vụ

Dịch vụ RDS đảm nhiệm nhiều công việc của nền tảng database theo phạm vi sản phẩm và cấu hình đã chọn. Khách hàng vẫn phải:

- Kiểm soát tài khoản DB và quyền của từng ứng dụng, không sử dụng quyền quản trị cho tác vụ thông thường.
- Thiết kế schema, index, query, giao dịch và quản lý migration.
- Cấu hình mạng cho DB, giới hạn nguồn kết nối và bảo vệ thông tin xác thực.
- Chọn và kiểm tra tính năng sao lưu, thời gian lưu giữ, phục hồi, giám sát dung lượng và hiệu năng.
- Theo dõi yêu cầu nâng phiên bản hoặc thay đổi cấu hình mà gói dịch vụ không tự xử lý.

**Tình huống:** Ứng dụng xóa nhầm bảng dữ liệu. Dù dịch vụ cơ sở dữ liệu đang hoạt động bình thường, nhóm triển khai cần biết có thể phục hồi đến thời điểm nào và có quy trình khôi phục đã được kiểm tra hay chưa.

### 4.4. ACK – quản lý Kubernetes không đồng nghĩa quản lý mọi workload

Với ACK managed clusters, Alibaba Cloud quản lý và bảo vệ control plane và hạ tầng tương ứng. Khách hàng chịu trách nhiệm:

- Image container, dependency và quyền của tiến trình trong container.
- Kubernetes RBAC, ServiceAccount, secret, network policy và mức phơi lộ dịch vụ.
- Cấu hình, cập nhật và vá lỗi của node hoặc node pool theo loại cụm và chế độ quản lý đã chọn.
- Tài nguyên workload, khả năng mở rộng, backup của ứng dụng và quan sát lỗi.

Ở các lựa chọn serverless hoặc managed node pool, phạm vi bảo trì node có thể chuyển thêm sang phía nhà cung cấp. **Không áp dụng cùng một ma trận trách nhiệm cho mọi loại cụm ACK**; cần đọc đúng tài liệu cho cluster và node pool đang dùng.

### 4.5. Function Compute – mã và sự kiện vẫn do người dùng kiểm soát

Function Compute cung cấp môi trường thực thi co giãn theo yêu cầu mà không phải tự vận hành máy chủ chạy hàm. Khách hàng vẫn cần:

- Kiểm tra logic và thư viện của hàm, đặc biệt dữ liệu đầu vào nhận từ sự kiện.
- Dùng RAM role với quyền tối thiểu để hàm gọi OSS, RDS hoặc dịch vụ khác; tránh nhúng AccessKey cố định vào mã.
- Cấu hình trigger, timeout, concurrency, mạng, retry và giới hạn phù hợp nghiệp vụ.
- Giám sát lỗi, số lần gọi, thời lượng thực thi và chi phí.

**Tình huống:** Hàm tạo thumbnail truy cập được mọi bucket trong tài khoản do role quá rộng. Phạm vi quyền do khách hàng cấp gây ra rủi ro, dù môi trường chạy hàm được nhà cung cấp vận hành.

### 4.6. So sánh nhanh cùng một loại trách nhiệm

| Hoạt động | ECS | RDS | ACK managed | Function Compute |
| --- | --- | --- | --- | --- |
| Bảo vệ hạ tầng vật lý | Alibaba Cloud | Alibaba Cloud | Alibaba Cloud | Alibaba Cloud |
| Vá guest OS / nền tảng được quản lý | Khách hàng vá guest OS | Alibaba Cloud vận hành phần được quản lý; khách hàng theo dõi cấu hình/phiên bản | Phụ thuộc control plane, node pool và loại cụm | Alibaba Cloud vận hành hạ tầng và runtime theo phạm vi dịch vụ |
| Sửa lỗi mã, dependency ứng dụng | Khách hàng | Khách hàng đối với ứng dụng sử dụng DB | Khách hàng đối với container/image | Khách hàng đối với hàm |
| Cấu hình quyền và dữ liệu nghiệp vụ | Khách hàng | Khách hàng | Khách hàng | Khách hàng |
| Tạo cảnh báo và quy trình ứng phó | Khách hàng | Khách hàng | Khách hàng | Khách hàng |

## 5. Ví dụ kiến trúc: ứng dụng bán hàng có xử lý sự kiện

Giả sử một đội xây dựng trang bán hàng, có API đặt hàng và tính năng xử lý ảnh sản phẩm. Một phương án kiến trúc tham khảo:

~~~mermaid
flowchart LR
    U["Người dùng"] --> W["WAF (tùy chọn)"]
    W --> ALB["ALB: HTTPS"]
    subgraph VPC["VPC trong Region đã chọn"]
        ALB --> APP["Ứng dụng: ECS / ACK / SAE"]
        APP --> DB["ApsaraDB RDS: dữ liệu đơn hàng"]
    end
    APP --> OSS["OSS private: ảnh và tài liệu"]
    OSS -. "Sự kiện nếu được hỗ trợ và cấu hình" .-> EB["EventBridge"]
    EB --> FC["Function Compute: xử lý ảnh"]
    APP -. "Log ứng dụng" .-> SLS["Simple Log Service"]
    APP -. "Metric" .-> MON["CloudMonitor"]
    RAM["RAM / KMS / ActionTrail"] -. "Danh tính, khóa, kiểm toán" .-> APP
~~~

Đây là **sơ đồ khái niệm**, không phải một sơ đồ bảo đảm tất cả kết nối và trigger tự động hoạt động. Khi triển khai cần xác nhận khả năng tích hợp trong Region, cấu hình endpoint, quyền, routing, TLS và bảo vệ dữ liệu cho từng liên kết. WAF có thể là lớp bổ sung khi hệ thống cần bảo vệ ứng dụng web.

### 5.1. Quyết định kiến trúc và người chịu trách nhiệm

| Quyết định | Dịch vụ liên quan | Ai chịu trách nhiệm chính và cần kiểm tra gì? |
| --- | --- | --- |
| Chọn Region và bố trí nhiều AZ | ECS/ACK, RDS, VPC, ALB | Khách hàng chọn theo độ trễ, pháp lý, khả năng sản phẩm và mục tiêu chịu lỗi; đối chiếu cấu hình đa AZ thực tế |
| Cho phép Internet gọi API | ALB, WAF, security group | Khách hàng chỉ mở cổng cần thiết, cấu hình HTTPS và lọc truy cập |
| Đặt DB trong mạng riêng | VPC, RDS | Khách hàng giới hạn nguồn kết nối chỉ từ ứng dụng phù hợp, không mở công khai tùy tiện |
| Lưu ảnh và tài liệu nhạy cảm | OSS, RAM, KMS | Khách hàng phân loại dữ liệu, chọn private/public, giới hạn quyền và mã hóa |
| Xử lý tác vụ bất đồng bộ | EventBridge, FC | Khách hàng xác định trigger, idempotency, xử lý lỗi, retry và quyền của hàm |
| Khôi phục khi lỗi | RDS backup, OSS versioning/backup, ECS snapshot | Khách hàng đặt RPO/RTO, diễn tập và ghi nhận kết quả; tính năng khả dụng tùy dịch vụ/gói |
| Phát hiện sự cố | CloudMonitor, SLS, ActionTrail | Khách hàng cấu hình ngưỡng, nơi giữ log, người nhận cảnh báo và quy trình xử lý |
| Kiểm soát ngân sách | Expenses and Costs, tag | Khách hàng gắn nhãn theo dự án, đặt budget và xem chênh lệch chi tiêu |

## 6. Các kiểm soát tối thiểu cho một môi trường mới

Áp dụng theo thứ tự từ tài khoản đến vận hành để tránh phải sửa lớn khi hệ thống đã có dữ liệu thật.

### Bước 1 – Bảo vệ tài khoản và tổ chức quyền

- Bật MFA cho tài khoản quản trị và người dùng RAM phù hợp; không chia sẻ thông tin đăng nhập của tài khoản chính.
- Dùng RAM user/role cho nhiệm vụ riêng; đối với ứng dụng, ưu tiên role và credential tạm thời thay vì lưu AccessKey dài hạn trong mã.
- Tách quyền đọc, triển khai và quản trị; áp dụng nguyên tắc **least privilege**.
- Dùng Resource Groups/tag để nhóm tài nguyên theo ứng dụng và môi trường.

Ví dụ một RAM policy minh họa quyền **chỉ đọc object trong một prefix OSS**:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:GetObject"],
      "Resource": ["acs:oss:*:*:learning-private-assets/reports/*"]
    }
  ]
}
~~~

Thay tên bucket và prefix theo tài nguyên thật, gán policy cho đúng RAM role/user và kiểm tra bằng danh tính đó. Policy này chỉ cho phép thao tác GetObject ở phạm vi được khai báo; nó **không** tự cấp quyền liệt kê bucket, không làm bucket công khai và không thay thế các chính sách hạn chế áp dụng khác.

### Bước 2 – Thiết kế mạng theo chiều lưu lượng

- Tạo VPC và vSwitch theo phạm vi Region/AZ phù hợp.
- Chỉ công bố endpoint cần thiết qua lớp cân bằng tải/điểm vào được bảo vệ.
- Giữ DB, node quản trị và dịch vụ nội bộ ở phạm vi truy cập riêng khi có thể.
- Thiết lập security group/ACL/routing theo ma trận nguồn → đích → giao thức/cổng.
- Thử từ bên ngoài: request hợp lệ phải tới API; truy cập trực tiếp DB và cổng quản trị phải bị chặn.

### Bước 3 – Chọn nền tảng tính toán hợp lý

- Dùng ECS nếu cần kiểm soát OS; chuẩn bị patching, image chuẩn, backup và quản lý tiến trình.
- Dùng ACK khi có nhu cầu Kubernetes thực sự; phân định ownership của control plane và node pool.
- Dùng SAE/FC khi phù hợp đặc điểm triển khai và tải; kiểm tra thời gian chạy, concurrency, trigger, kết nối mạng và quota.
- Đo hiệu năng và chi phí thay vì chọn một công nghệ chỉ theo mức độ phổ biến.

### Bước 4 – Bảo vệ dữ liệu

- OSS: private by default, kiểm tra Block Public Access, RAM/bucket policy, mã hóa và lifecycle.
- RDS: giới hạn mạng, tài khoản DB chuyên biệt, backup phù hợp và thử khôi phục.
- Mã hóa khi truyền (ví dụ TLS) và khi lưu; quản lý khóa, quyền sử dụng khóa và vòng đời secret.
- Đặt chính sách phân loại, lưu giữ và xóa dữ liệu theo nghiệp vụ.

### Bước 5 – Xây dựng khả năng quan sát và kiểm toán

- CloudMonitor: theo dõi metric quan trọng và thiết lập cảnh báo có người nhận.
- SLS: tập trung log ứng dụng và hạ tầng cần thiết, đặt thời hạn lưu và bảo vệ log nhạy cảm.
- ActionTrail: truy vết hoạt động quản trị qua console/API; nếu cần lưu dài hạn, cấu hình trail đến nơi lưu phù hợp.
- Cloud Config: rà soát cấu hình tài nguyên và phát hiện thay đổi không phù hợp với yêu cầu.

Phân biệt **metric** (giá trị đo theo thời gian), **log** (chi tiết hoạt động) và **audit event** (ai thực hiện thao tác quản trị gì). Chúng bổ sung cho nhau.

### Bước 6 – Đặt ngân sách và đo chi phí thật

- Gắn tag chẳng hạn **project=store**, **env=dev** hoặc **owner=team-a** để phân bổ chi phí.
- Bật cost allocation tags khi cần phân tích chi phí theo tag.
- Tạo ngân sách theo tháng/quý và ngưỡng cảnh báo, rà soát ECS nhàn rỗi, disk/snapshot, dung lượng OSS, lưu lượng Internet, request và log.
- Nhớ rằng **cảnh báo ngân sách không tự ngắt tài nguyên hoặc bảo đảm không vượt ngân sách**; cần hành động vận hành sau cảnh báo.

## 7. Thực hành thiết kế và rà soát trách nhiệm

**Bài toán:** Một nhóm ba người phát triển dịch vụ tải ảnh sản phẩm. Yêu cầu: API chỉ mở qua HTTPS, ảnh gốc lưu riêng tư, xử lý tạo ảnh nhỏ khi có ảnh mới, lưu metadata trong database, có thể khôi phục dữ liệu khi thao tác nhầm và có cảnh báo chi phí.

### Nhiệm vụ A – Đề xuất kiến trúc

Tạo sơ đồ hoặc bảng ánh xạ cho ít nhất sáu thành phần:

1. RAM/role cho người triển khai và ứng dụng.
2. VPC/vSwitch và điểm vào HTTPS.
3. Dịch vụ chạy API: ECS, ACK hoặc SAE; giải thích lựa chọn.
4. OSS private cho ảnh gốc, phân quyền đọc/ghi theo ứng dụng.
5. RDS để lưu metadata và chính sách backup/khôi phục.
6. EventBridge/FC cho xử lý sự kiện, SLS/CloudMonitor/ActionTrail và công cụ xem chi phí.

Nếu lựa chọn dịch vụ không có ở Region đang dùng, đề xuất phương án thay thế và giải thích giới hạn của phương án đó.

### Nhiệm vụ B – Lập bảng trách nhiệm

Điền mỗi dòng dưới đây bằng **Alibaba Cloud**, **khách hàng** hoặc **cả hai theo từng lớp**, kèm hành động kiểm chứng:

| Sự việc cần kiểm soát | Chủ thể chính | Kiểm chứng kỳ vọng |
| --- | --- | --- |
| Bảo vệ máy chủ vật lý chạy ECS | Alibaba Cloud | Đối chiếu mô hình trách nhiệm và tài liệu phạm vi sản phẩm |
| Vá hệ điều hành guest ECS | Khách hàng | Bản vá được áp dụng, có bằng chứng cấu hình/kiểm tra lỗ hổng |
| Ngăn bucket OSS chứa ảnh gốc bị truy cập ẩn danh | Khách hàng | Block Public Access/policy đúng; thử GET ẩn danh bị từ chối |
| Bảo vệ control plane của ACK managed | Alibaba Cloud | Xác định đúng loại cụm và ranh giới trong tài liệu ACK |
| Kiểm tra container image và Kubernetes RBAC | Khách hàng | Quét image, rà soát quyền service account và network policy |
| Quản lý nền tảng thực thi FC và mã xử lý ảnh | Cả hai theo từng lớp | Dịch vụ vận hành môi trường; khách hàng kiểm tra code, role, trigger |
| Đặt thời gian giữ backup và thử khôi phục RDS | Khách hàng | Có kết quả restore, đo RPO/RTO |
| Tạo cảnh báo khi API lỗi hoặc chi phí tăng đột biến | Khách hàng | Gây lỗi thử hoặc dùng ngưỡng test, xác nhận người nhận thấy cảnh báo |

### Nhiệm vụ C – Phân tích hai sự cố

**Sự cố 1:** Tệp ảnh cá nhân trong OSS đọc được không cần đăng nhập. Hãy lần theo ACL, bucket policy, Block Public Access, role và log truy cập. Đề xuất cách khóa truy cập, đánh giá phạm vi ảnh hưởng và kiểm chứng rằng truy cập ẩn danh đã bị chặn.

**Sự cố 2:** Hệ thống vẫn chạy nhưng cuối tháng chi phí tăng vì các ECS test không được tắt và log lưu quá lâu. Hãy xác định tài nguyên phát sinh chi phí, gắn owner/tag, đặt budget và quy trình dọn tài nguyên môi trường thử nghiệm.

### Tiêu chí đạt

- Dịch vụ được chọn giải quyết đúng nhu cầu; mỗi quyết định có lý do.
- Bảng trách nhiệm chỉ rõ **lớp nào** được nhà cung cấp quản lý và **lớp nào** do khách hàng quản lý.
- Có kiểm tra thực tế cho network access, quyền OSS, restore và cảnh báo.
- Có mô tả RPO/RTO, Region/AZ, dự toán chi phí và phương án ứng phó khi sai cấu hình.

## 8. Sai lầm thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Đưa lên cloud là nhà cung cấp bảo mật toàn bộ.” | Alibaba Cloud bảo vệ hạ tầng và phần được quản lý; khách hàng vẫn quản lý danh tính, cấu hình, dữ liệu và ứng dụng. |
| “Dùng RDS rồi thì không cần nghĩ đến backup.” | Phải xác định mục tiêu khôi phục, chính sách giữ bản sao, giới hạn dịch vụ và diễn tập restore. |
| “OSS lưu bền nên dữ liệu không thể mất.” | Lưu trữ bền không loại bỏ nguy cơ xóa nhầm, ghi đè, lộ quyền hoặc lỗi logic; kiểm soát versioning/backup và quyền phù hợp. |
| “ACK managed tự vá toàn bộ container và node.” | Phải phân biệt control plane, loại node pool và container image; khách hàng vẫn quản trị workload. |
| “Function Compute không cần phân quyền.” | Hàm phải có role với quyền tối thiểu cho từng dịch vụ được gọi. |
| “Có CloudMonitor là chắc chắn nhận cảnh báo.” | Cần cấu hình rule, kênh thông báo và xác minh alert hoạt động. |
| “Đặt budget là hệ thống sẽ tự dừng khi đạt ngưỡng.” | Budget chủ yếu theo dõi và cảnh báo; cần quy trình xử lý chi phí và chính sách vận hành. |
| “CORS đã giới hạn truy cập OSS.” | CORS chỉ điều khiển truy cập khác origin của trình duyệt, không thay thế xác thực hoặc bucket/RAM policy. |

## 9. Câu hỏi tự kiểm tra

**1. API chạy trên ECS bị khai thác qua thư viện cũ; ai cập nhật thư viện?** Đội ứng dụng/khách hàng vì đây là dependency của mã và môi trường do họ triển khai.

**2. Vì sao RDS hoặc FC giảm gánh nặng quản trị nhưng không loại bỏ trách nhiệm của khách hàng?** Vì dữ liệu, logic nghiệp vụ, quyền truy cập và cấu hình sử dụng dịch vụ vẫn thuộc khách hàng.

**3. Muốn cho FC chỉ đọc ảnh trong một thư mục OSS, cần quan tâm những gì?** Gán RAM role cho hàm, chỉ cấp hành động cần thiết trên đúng bucket/prefix, kiểm tra bucket policy/Block Public Access và thử cả truy cập được phép lẫn bị từ chối.

**4. Cần loại dữ liệu nào để xác định ai đã thay đổi security group?** Audit event từ ActionTrail; bổ sung log và lịch sử cấu hình phù hợp để điều tra.

**5. Tại sao hệ thống chạy nhiều AZ vẫn phải kiểm tra khôi phục dữ liệu?** Vì phân bố hạ tầng và phục hồi dữ liệu là các mục tiêu khác nhau; lỗi thao tác, lỗi ứng dụng hoặc mất dữ liệu logic vẫn có thể xảy ra.

## 10. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **IaaS** | Dịch vụ hạ tầng, người dùng quản trị nhiều lớp phần mềm hơn |
| **Managed service** | Dịch vụ mà nhà cung cấp vận hành thêm các thành phần nền tảng theo phạm vi công bố |
| **Serverless / FaaS** | Mô hình chạy ứng dụng/hàm với nhiều phần hạ tầng do nhà cung cấp quản lý |
| **RAM** | Resource Access Management: quản lý danh tính và quyền truy cập tài nguyên |
| **VPC / vSwitch** | Mạng riêng ảo và phân đoạn mạng trong VPC |
| **ACL / policy / security group** | Cơ chế hạn chế truy cập ở các lớp khác nhau, cần hiểu phạm vi từng cơ chế |
| **RPO** | Mức độ mất dữ liệu tối đa có thể chấp nhận khi phục hồi |
| **RTO** | Thời gian tối đa chấp nhận để khôi phục dịch vụ |
| **Least privilege** | Chỉ cấp quyền cần thiết trong phạm vi và thời gian cần thiết |
| **Shared responsibility** | Phân định công việc bảo mật/vận hành giữa nhà cung cấp và khách hàng theo từng lớp |

## Tài liệu tham khảo chính thức

Các liên kết dưới đây dùng để xác minh trách nhiệm theo từng dịch vụ và cập nhật khi sản phẩm thay đổi:

1. [Alibaba Cloud Well-Architected Framework – Shared Responsibility Model](https://www.alibabacloud.com/help/en/well-architected/overview-3).
2. [ECS – Shared security responsibility model](https://www.alibabacloud.com/help/en/ecs/user-guide/ecs-shared-responsibility-model).
3. [ACK – Shared responsibility model](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/shared-responsibility-model).
4. [OSS – Block Public Access](https://www.alibabacloud.com/help/en/oss/user-guide/block-public-access) và [Tổng quan quyền truy cập OSS](https://www.alibabacloud.com/help/en/oss/user-guide/permissions-and-access-control-overview).
5. [Function Compute – What is Function Compute](https://www.alibabacloud.com/help/en/functioncompute/what-is-function-compute) và [Sử dụng function role để truy cập dịch vụ khác](https://www.alibabacloud.com/help/en/functioncompute/grant-function-compute-permissions-to-access-other-alibaba-cloud-services).
6. [RAM – Manage RAM user permissions](https://www.alibabacloud.com/help/en/ram/user-guide/grant-permissions-to-the-ram-user).
7. [ECS – Monitoring and logging](https://www.alibabacloud.com/help/en/ecs/user-guide/monitoring-and-logging).
8. [Expenses and Costs – Budget management](https://www.alibabacloud.com/help/en/user-center/how-to-manage-a-budget).

**Ghi nhớ:** Khi thiết kế trên Alibaba Cloud, hãy hỏi đồng thời ba câu: **“Dịch vụ nào giải quyết nhu cầu?”**, **“Ai chịu trách nhiệm cấu hình và bảo vệ từng lớp?”** và **“Làm sao kiểm chứng hệ thống hoạt động an toàn, phục hồi được và có chi phí kiểm soát được?”**
