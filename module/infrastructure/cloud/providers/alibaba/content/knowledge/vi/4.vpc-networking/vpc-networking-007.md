# NAT Gateway với SNAT và DNAT trên Alibaba Cloud

## 1. Bối cảnh và mục tiêu

Trong một ứng dụng chạy trên Alibaba Cloud, máy chủ **ECS** hoặc pod container ở mạng riêng thường cần tải package, gọi API thanh toán hay gửi dữ liệu tới dịch vụ bên ngoài. Ngược lại, một số dịch vụ nội bộ cần nhận yêu cầu từ Internet. Nếu gán địa chỉ public cho mọi máy, đội vận hành sẽ khó quản lý địa chỉ, luồng truy cập và chi phí.

**NAT Gateway** giải quyết bài toán này bằng cách dịch địa chỉ IP và, khi cần, cổng của gói tin. Với **Internet NAT Gateway**, nhiều tài nguyên private có thể chia sẻ một hoặc nhiều **Elastic IP Address (EIP)** để kết nối Internet. Với **VPC NAT Gateway**, địa chỉ được dịch thành **NAT IP riêng** để kết nối các mạng private, thường phục vụ hybrid cloud hoặc xử lý trùng CIDR. Đây là một phần của chương **Nền tảng mạng VPC** thuộc mô-đun **CLOUD_PROVIDERS_ALIBABA**, giúp người học triển khai ứng dụng trên ECS, OSS, RDS, container hoặc serverless có luồng mạng an toàn, khả năng quan sát và kiểm soát chi phí.

Sau bài học, người học có thể:

1. Phân biệt **SNAT** và **DNAT**, hướng khởi tạo kết nối và trường địa chỉ nào được dịch.
2. Thiết kế Internet NAT Gateway cho ECS private truy cập Internet và nhận kết nối đến một dịch vụ.
3. Cấu hình đúng các thành phần: VPC, vSwitch, route table, EIP, SNAT entry, DNAT entry và Security Group.
4. Giải thích cơ chế kết nối trả về, ưu tiên nguồn egress, phạm vi rule và các giới hạn cổng.
5. Phân biệt Internet NAT Gateway với VPC NAT Gateway và các sản phẩm như EIP gắn trực tiếp hay Load Balancer.
6. Chẩn đoán lỗi route, firewall, SNAT không khớp, DNAT sai cổng, thiếu dung lượng cổng và chi phí phát sinh.
7. Thực hiện một bài lab có quy trình tạo, xác minh, giám sát và thu hồi tài nguyên.

## 2. Các khái niệm nền tảng

| Khái niệm | Ý nghĩa thực tế |
|---|---|
| VPC | Mạng ảo riêng thuộc một region |
| vSwitch | Mạng con của VPC tại một zone |
| Private IP | Địa chỉ bên trong VPC; tự nó không thể được Internet định tuyến đến |
| EIP | Địa chỉ IPv4 public có thể liên kết với loại tài nguyên được hỗ trợ |
| Internet NAT Gateway | Gateway được quản lý, chuyển đổi private IPv4 và EIP cho lưu lượng Internet |
| VPC NAT Gateway | Gateway được quản lý, chuyển đổi private IPv4 và NAT IP để giao tiếp mạng private khác |
| SNAT | **Source Network Address Translation**: đổi địa chỉ nguồn của gói tin khi đi ra |
| DNAT | **Destination Network Address Translation**: đổi địa chỉ đích của gói tin khi đi vào |
| SNAT entry | Quy tắc xác định nguồn nào được dịch sang địa chỉ nào |
| DNAT entry | Quy tắc xác định địa chỉ/cổng đích bên ngoài được chuyển tới IP/cổng riêng nào |
| Route table | Bảng xác định next hop cho lưu lượng tới một dải đích |
| Security Group | Bộ quy tắc cho phép/từ chối lưu lượng của tài nguyên được gắn vào |

**NAT không phải firewall, VPN, proxy ứng dụng hay load balancer.** Nó chuyển đổi thông tin địa chỉ. Khả năng truy cập thực tế còn phụ thuộc route, Security Group, network ACL, chính sách ở máy chủ và dịch vụ đích. SNAT giúp giảm việc lộ trực tiếp private IP, nhưng không phải lý do để bỏ kiểm soát outbound.

### 2.1. Phân biệt hai loại NAT Gateway

| Tiêu chí | Internet NAT Gateway | VPC NAT Gateway |
|---|---|---|
| Đích sử dụng chính | Internet public | Mạng private khác, bao gồm on-premises/hybrid |
| Địa chỉ dịch sang | EIP public đã liên kết | NAT IP thuộc dải địa chỉ cấu hình |
| SNAT | Dùng EIP để xuất Internet | Dùng NAT IP để truy cập mạng private ngoài phạm vi nội bộ nguồn |
| DNAT | EIP:port chuyển tới private IP:port | NAT IP:port chuyển tới private IP:port |
| Thành phần kết nối | EIP, route tới Internet NAT Gateway | Route hai phía, CEN/VPN/Express Connect hoặc kết nối private khác khi cần |
| Tình huống | ECS private gọi API SaaS; công bố dịch vụ nội bộ | Kết nối datacenter cố định IP, xử lý CIDR trùng nhau |
| Lưu ý | EIP có phí riêng; cần kiểm soát Internet exposure | Không tự tạo kết nối private hoặc tự mở Internet |

Phần lớn các ví dụ tiếp theo sử dụng **Internet NAT Gateway**. Các nguyên lý đổi source/destination tương tự với VPC NAT Gateway, nhưng địa chỉ, tuyến và phạm vi truyền thông khác nhau.

## 3. SNAT: cho máy private chủ động truy cập Internet

Giả sử ECS tại địa chỉ private **10.20.1.10** muốn kết nối tới dịch vụ HTTPS có IP **198.51.100.25:443**. Internet NAT Gateway có EIP **203.0.113.10** và SNAT rule bao phủ ECS. Các địa chỉ public này thuộc các dải chỉ dùng làm ví dụ tài liệu, không phải địa chỉ có thể dùng thật.

~~~mermaid
flowchart LR
    ECS["ECS private\n10.20.1.10:52346"] -->|1. Gói đi\n10.20.1.10:52346| ROUTE["Route table\nNext hop: NAT Gateway"]
    ROUTE --> NAT["Internet NAT Gateway\nSNAT + session table"]
    NAT -->|2. Gói ra\n203.0.113.10:40001| API["Dịch vụ Internet\n198.51.100.25:443"]
    API -->|3. Phản hồi\nđến 203.0.113.10:40001| NAT
    NAT -->|4. Dịch ngược\nđến 10.20.1.10:52346| ECS
~~~

**Luồng xử lý**:

1. ECS tạo kết nối từ **10.20.1.10:52346** tới **198.51.100.25:443**.
2. Route table gắn với vSwitch của ECS chuyển lưu lượng ra Internet đến NAT Gateway.
3. SNAT entry phù hợp đổi IP nguồn thành EIP **203.0.113.10** và có thể đổi cổng nguồn thành **40001** để tránh trùng kết nối.
4. Gateway ghi ánh xạ phiên; dịch vụ bên ngoài nhìn thấy kết nối đến từ EIP.
5. Phản hồi gửi đến EIP:cổng đã dịch. Gateway tra session rồi khôi phục IP/cổng private và chuyển về ECS.

| Thành phần gói | Trước SNAT | Sau SNAT |
|---|---|---|
| Source IP | 10.20.1.10 | 203.0.113.10 |
| Source port | 52346 | 40001 (minh họa) |
| Destination IP | 198.51.100.25 | 198.51.100.25 |
| Destination port | 443 | 443 |
| Giao thức | TCP | TCP |

Một phiên thường được phân biệt bằng giao thức, IP/cổng nguồn và IP/cổng đích (**5-tuple**). Lưu lượng phản hồi của phiên đã tạo được chuyển ngược nhờ session table. **SNAT không tự biến ECS thành máy chủ public nhận các kết nối mới tùy ý từ Internet**; muốn công bố dịch vụ cần giải pháp inbound như DNAT hoặc load balancer.

### 3.1. Phạm vi SNAT entry

Internet NAT Gateway có thể tạo SNAT rule theo các phạm vi sau:

| Phạm vi | Đối tượng được bao phủ | Khi nào phù hợp? |
|---|---|---|
| VPC | Các nguồn trong VPC theo điều kiện rule | Môi trường nhỏ với chính sách egress chung |
| vSwitch | Các instance/ENI thuộc vSwitch được chọn | Chỉ cho subnet ứng dụng ra Internet |
| ECS instance/ENI | Một instance hoặc interface cụ thể | Egress kiểm soát theo workload |
| Custom CIDR | Dải nguồn được định nghĩa | Mạng hybrid, đa VPC hoặc nhiều dải tùy chỉnh |

Chọn phạm vi SNAT chỉ xác định **nguồn đủ điều kiện dịch**. Một máy chỉ thực sự truy cập Internet qua NAT khi **đường route của nó dẫn đến NAT Gateway** và các kiểm soát mạng/đích đều cho phép.

Nếu nhiều SNAT entry có dải nguồn chồng nhau, **longest prefix match** áp dụng: /32 cho một IP ECS cụ thể ưu tiên hơn /24 của vSwitch; /24 ưu tiên hơn /16 của VPC. Trong thiết kế nên tránh rule chồng chéo không cần thiết vì khó vận hành và đo chi phí.

### 3.2. Địa chỉ egress và ưu tiên

Một ECS có thể có nhiều cách ra Internet: public IP riêng, EIP gắn trực tiếp, địa chỉ từ DNAT IP mapping hoặc qua SNAT trên NAT Gateway. Trên Internet NAT Gateway, tài liệu hiện hành xác định thứ tự ưu tiên egress như sau:

1. Public IP tĩnh của ECS hoặc EIP gắn trực tiếp với ECS/ENI.
2. EIP của DNAT **IP mapping (Any Port)** nếu ECS đó dùng IP mapping.
3. EIP chọn trong **SNAT entry** phù hợp.

Vì vậy, nếu ECS có EIP riêng, việc thêm SNAT entry không có nghĩa lưu lượng Internet của ECS sẽ dùng EIP của NAT Gateway. Khi kiểm tra whitelist IP từ bên thứ ba, phải đo **public egress IP thực tế**, không suy đoán chỉ từ rule được tạo.

### 3.3. Cấu hình nhiều EIP

Một SNAT entry có thể sử dụng một hoặc nhiều EIP đã liên kết với gateway. Alibaba Cloud phân phối phiên qua các EIP bằng cơ chế phân tán kết nối; **không cam kết tất cả traffic được chia đều**.

Tùy chọn **EIP Affinity** giúp một private IP dùng ổn định một EIP cho cùng một destination IP trong điều kiện được hỗ trợ. Điều này hữu ích khi hệ thống đối tác yêu cầu IP egress nhất quán, nhưng có thể tăng nguy cơ thiếu cổng khi nhiều phiên cùng truy cập một đích. Cần theo dõi chỉ số **ErrorPortAllocationCount** và cân nhắc tăng số EIP hoặc tối ưu kết nối.

## 4. DNAT: công bố một dịch vụ private ra bên ngoài

DNAT dùng khi một client Internet phải chủ động kết nối đến dịch vụ bên trong VPC. Ví dụ, máy web có private IP **10.20.2.20** đang lắng nghe TCP/8443. Ta muốn client truy cập HTTPS qua EIP **203.0.113.10**, cổng public **443**.

~~~mermaid
flowchart LR
    CLIENT["Client Internet\n198.51.100.80"] -->|1. TCP tới\n203.0.113.10:443| NAT["Internet NAT Gateway\nDNAT"]
    NAT -->|2. Dịch đích tới\n10.20.2.20:8443| ECS["ECS private\n10.20.2.20:8443"]
    ECS -->|3. Phản hồi phiên| NAT
    NAT -->|4. Dịch ngược\nvề client| CLIENT
~~~

| Thành phần gói | Trước DNAT | Sau DNAT |
|---|---|---|
| Source IP | 198.51.100.80 | Giữ theo luồng chuyển tiếp; xác minh IP nguồn trong log thực tế |
| Destination IP | 203.0.113.10 | 10.20.2.20 |
| Destination port | 443 | 8443 |
| Protocol | TCP | TCP |

DNAT được xác định bởi **EIP + protocol + public port** ở phía nhận và **private IP + private port** ở phía backend. NAT Gateway duy trì ánh xạ để phản hồi của kết nối có đường trở lại đúng client.

### 4.1. Port mapping và IP mapping

| Hình thức | Cách hoạt động | Ví dụ |
|---|---|---|
| **Specific Port / Port Mapping** | Chuyển một cổng và giao thức bên ngoài tới cổng private xác định | EIP:443/TCP → 10.20.2.20:8443/TCP |
| **Any Port / IP Mapping** | Dịch toàn bộ lưu lượng gửi đến EIP cho một backend private | EIP → 10.20.2.20 cho tất cả cổng được hỗ trợ |

**Port mapping** phù hợp khi muốn công bố cổng xác định, có thể kết hợp nhiều dịch vụ theo cổng khác nhau trong giới hạn sản phẩm. **IP mapping** chiếm EIP cho một backend và **EIP đó không thể dùng cho SNAT entry hoặc DNAT entry khác**.

Trong **Internet NAT Gateway**, một EIP có thể dùng chung cho **SNAT và DNAT kiểu port mapping**; tuy nhiên phải tránh xung đột cổng và lưu ý quy tắc phân bổ cổng SNAT. Các cổng DNAT ngoài **lớn hơn 1024** khi dùng chung EIP với SNAT có thể cần cấu hình **port break / Remove Port Limits** theo tài liệu sản phẩm, việc thay đổi có thể gây gián đoạn kết nối SNAT hiện hữu. Cách học an toàn là dùng cổng public 443 và chỉ mở nguồn truy cập phù hợp; nếu cần nhiều dịch vụ, đánh giá EIP riêng hoặc giải pháp cân bằng tải.

### 4.2. DNAT có thể thay thế load balancer không?

DNAT chuyển tiếp gói theo IP/cổng. Nó **không cung cấp cơ chế chọn backend nhiều máy, health check ứng dụng hoặc điều phối lưu lượng HTTP** tương tự ALB. Nếu muốn một dịch vụ có nhiều ECS/pod, TLS termination, kiểm tra sức khỏe và điều hướng theo host/path, hãy cân nhắc **Application Load Balancer (ALB)** hoặc **Network Load Balancer (NLB)** theo kiến trúc.

DNAT thích hợp cho dịch vụ một máy, cổng riêng, thiết bị hoặc bài thực hành cần ánh xạ địa chỉ. Với production, việc công bố trực tiếp cổng quản trị như SSH/RDP ra Internet là rủi ro cao; nên dùng Workbench, VPN, bastion hoặc giải pháp truy cập nội bộ có xác thực phù hợp.

## 5. NAT Gateway hoạt động cùng route table như thế nào?

**Route quyết định đường gói tin đi; SNAT/DNAT quyết định cách sửa trường địa chỉ khi gói đã tới gateway.** Cấu hình một rule mà bỏ quên route là lỗi rất phổ biến.

### 5.1. Route cho Internet NAT Gateway

Giả sử:

- VPC: **10.20.0.0/16**.
- vSwitch ứng dụng: **10.20.1.0/24**.
- ECS nguồn: **10.20.1.10**.
- Internet NAT Gateway nằm trong cùng VPC và có EIP.
- Muốn ECS kết nối Internet qua SNAT.

Route table áp dụng cho vSwitch ECS phải có route đưa lưu lượng Internet đến Internet NAT Gateway. Phổ biến là:

| Destination CIDR | Next hop | Mục đích |
|---|---|---|
| 10.20.0.0/16 | Local/system route | Liên lạc nội bộ VPC |
| 0.0.0.0/0 | Internet NAT Gateway | Truy cập địa chỉ IPv4 ngoài các route cụ thể |

Alibaba Cloud có thể **tự thêm route 0.0.0.0/0 vào system route table** khi tạo Internet NAT Gateway đầu tiên trong VPC nếu chưa có default route. Nếu vSwitch dùng **custom route table**, hoặc system route table đã có default route, bạn phải kiểm tra và thêm/sửa đường đi theo chính sách phù hợp. Không giả định tạo gateway là mọi vSwitch tự động đi qua nó.

Khi có nhiều route khớp, **longest prefix match** lựa chọn destination cụ thể hơn. Ví dụ một đường **198.51.100.0/24** đến appliance khác có thể ưu tiên hơn default route **0.0.0.0/0**. Nếu không mong muốn điều này, phải sửa thiết kế route.

Có thể dùng destination CIDR cụ thể khi chỉ cần kết nối một dải public thay vì mở 0.0.0.0/0 cho toàn bộ vùng mạng. Điều này giảm phạm vi egress nhưng không thay thế Security Group, firewall hay phân quyền ứng dụng.

### 5.2. VPC NAT Gateway phải có route cả hai phía

Với kết nối private/hybrid, VPC NAT Gateway không tự tạo VPN, CEN hay leased line. Cần:

- Route từ ECS tới dải mạng peer có **next hop là VPC NAT Gateway** để thực hiện SNAT.
- Route trong mạng peer tới **NAT IP/CIDR** để các phản hồi và request DNAT có thể tìm đúng gateway.
- Kết nối thật giữa hai mạng bằng CEN, VPN Gateway, Express Connect hoặc cơ chế private được hỗ trợ.
- Cấu hình bảo mật, không trùng CIDR theo thiết kế và kiểm tra khả năng định tuyến hai chiều.

Nếu gói chỉ đi được chiều đi nhưng peer không có đường về NAT IP, kết nối vẫn thất bại. Đây là nguyên nhân của nhiều lỗi hybrid cloud mà việc chỉnh SNAT/DNAT rule không thể giải quyết.

## 6. Các điều kiện phải có trước khi cấu hình

| Điều kiện | Internet NAT Gateway và SNAT | Internet NAT Gateway và DNAT |
|---|---|---|
| VPC/vSwitch | Có VPC và vSwitch phù hợp cho gateway và nguồn | Có VPC và backend private reachable |
| NAT Gateway | Đã tạo, sẵn sàng | Đã tạo, sẵn sàng |
| EIP | Cùng region, liên kết với gateway, đủ bandwidth | Cùng region, liên kết với gateway |
| Route | Source vSwitch route tới gateway | Đường về và điều kiện network tương ứng được đáp ứng |
| Rule | SNAT entry bao phủ IP nguồn | DNAT entry đúng EIP/protocol/port/backend |
| Security Group | Cho phép egress và return traffic tương ứng | Cho phép ingress tới cổng backend từ nguồn mong muốn |
| Ứng dụng | Có DNS và dịch vụ đích reachable | Service lắng nghe trên IP/cổng private, host firewall phù hợp |
| Quan sát | Metric phiên/port, traffic, chi phí | Log backend, metric gateway và trace kết nối |

**NAT Gateway sử dụng vSwitch để cấp phát địa chỉ private cho chính gateway**. Khi liên kết EIP, gateway mới có thể tiêu thụ địa chỉ private trong vSwitch của gateway; vì vậy phải để đủ địa chỉ trống. Việc chọn vSwitch khi tạo NAT Gateway **không giới hạn phạm vi SNAT chỉ ở vSwitch đó**: phạm vi SNAT do SNAT entry quyết định, còn route của vSwitch nguồn quyết định việc gói có đến gateway hay không.
## 7. Cấu hình SNAT bằng Alibaba Cloud Console

Mục tiêu: hai ECS private trong cùng vSwitch truy cập Internet qua một EIP dùng chung. Quy trình minh họa theo giao diện Alibaba Cloud NAT Gateway; tên nút có thể đổi theo phiên bản Console và region.

**Dữ liệu mẫu:**

| Thành phần | Giá trị ví dụ |
|---|---|
| Region | Singapore (ap-southeast-1) |
| VPC | 10.20.0.0/16 |
| vSwitch ứng dụng | 10.20.1.0/24 |
| ECS-A | 10.20.1.10, không có EIP/public IP riêng |
| ECS-B | 10.20.1.11, không có EIP/public IP riêng |
| EIP NAT | 203.0.113.10 (địa chỉ minh họa, cần cấp EIP thật) |
| Phạm vi SNAT | vSwitch ứng dụng |
| Route egress | 0.0.0.0/0 → Internet NAT Gateway |

### Bước 1 — Kiểm tra mạng và tài khoản

1. Trong VPC Console, xác minh VPC/vSwitch và route table áp dụng cho vSwitch ứng dụng.
2. Xác nhận ECS không có public IP/EIP riêng nếu mục tiêu là dùng gateway làm egress IP duy nhất.
3. Kiểm tra Security Group cho phép outbound TCP 443/80 theo chính sách; DNS hoạt động.
4. Dự kiến chi phí NAT Gateway, EIP, traffic và xác nhận quota dịch vụ tại region.

### Bước 2 — Tạo Internet NAT Gateway

1. Mở **NAT Gateway → Internet NAT Gateway → Create Internet NAT Gateway**.
2. Chọn region, VPC, vSwitch cho NAT Gateway, hình thức thanh toán và phương án disaster recovery.
3. Với hệ thống nhiều zone, đánh giá chế độ cross-zone; không chọn single-zone chỉ vì phí thấp nếu yêu cầu sẵn sàng không cho phép.
4. Cấp mới hoặc chọn một **EIP cùng region** và liên kết với Internet NAT Gateway.
5. Kiểm tra gateway hoạt động và EIP có trạng thái gắn thành công.

Địa chỉ EIP gắn với NAT Gateway không được đồng thời gắn trực tiếp vào ECS khác.

### Bước 3 — Tạo SNAT entry

1. Trên trang gateway, chọn **Configure SNAT → Create SNAT Entry**.
2. Chọn phạm vi **Specify vSwitch**, chỉ định vSwitch **10.20.1.0/24**.
3. Chọn EIP đã gắn cho gateway, đặt tên rule dễ nhận diện.
4. Tạo rule, chờ trạng thái **Available** trước khi kiểm tra kết nối.

Không chọn phạm vi VPC nếu chỉ một vSwitch được phép ra Internet; rule quá rộng có thể bao phủ thêm máy ở vùng dữ liệu hoặc vùng quản trị.

### Bước 4 — Kiểm tra route table

Mở route table đang liên kết với vSwitch của ECS:

- Nếu đã có default route tới NAT Gateway đúng ID, giữ nguyên.
- Nếu vSwitch dùng custom route table và không có route phù hợp, tạo route với destination **0.0.0.0/0**, next hop **NAT Gateway** và chọn đúng gateway.
- Nếu default route trỏ đến một next hop khác, không tạo thêm route trùng mà cần sửa thiết kế có kiểm soát.
- Kiểm tra không có route prefix dài hơn vô tình chuyển lưu lượng thử nghiệm sang nơi khác.

### Bước 5 — Kiểm tra từ ECS private

Thực thi trong terminal ECS (qua Workbench hoặc đường quản trị đã được cấp phép):

~~~bash
# Kiểm tra DNS và HTTPS ra Internet.
curl -I --connect-timeout 5 --max-time 15 https://www.alibabacloud.com

# Kiểm tra public IPv4 mà website bên ngoài nhìn thấy.
curl -4 --connect-timeout 5 --max-time 15 https://api.ipify.org
~~~

Kết quả câu lệnh thứ hai nên là **EIP thật của NAT Gateway** nếu ECS đi qua SNAT và không có đường egress ưu tiên khác. Nếu không truy cập được dịch vụ trả IP, có thể đối chiếu với một endpoint kiểm tra egress do doanh nghiệp kiểm soát. Không coi một lệnh ping thất bại là bằng chứng SNAT không hoạt động: có nhiều mạng chặn ICMP dù HTTPS vẫn chạy.

Đọc CloudMonitor của NAT Gateway, kiểm tra traffic mới và session. Kiểm tra thêm từ ECS-B để chứng minh cả hai nguồn dùng chung egress.

## 8. Cấu hình DNAT để nhận lưu lượng vào một dịch vụ

Mục tiêu: client Internet truy cập **HTTPS qua EIP:443**, gateway chuyển tiếp đến ứng dụng ECS **10.20.2.20:8443** trong mạng private. Trong production, khuyến khích dùng ALB/NLB nếu cần cân bằng tải, certificate handling hoặc health check nhiều backend.

### Bước 1 — Chuẩn bị backend

1. ECS 10.20.2.20 chạy ứng dụng đang lắng nghe TCP **8443** và thực hiện TLS theo thiết kế.
2. Kiểm tra nội bộ qua đường mạng hợp lệ để xác nhận dịch vụ hoạt động trước khi công bố.
3. Security Group và host firewall chỉ cho phép cổng backend theo phạm vi nguồn mong muốn. Để hạn chế truy cập, chính sách ingress phải xét địa chỉ nguồn thực tế được chuyển tiếp và khả năng xử lý của ứng dụng; không mở toàn Internet theo thói quen.
4. Phân biệt IP private của instance với public EIP được gắn cho NAT Gateway.

### Bước 2 — Tạo DNAT entry

1. Trong **Internet NAT Gateway → Configure DNAT → Create DNAT Entry**, chọn EIP của gateway.
2. Chọn **Specific Port**.
3. Đặt **Public Port / Frontend Port = 443**, **Private Port / Backend Port = 8443**, **Protocol = TCP**.
4. Chọn ECS/ENI hoặc nhập private IP **10.20.2.20** của backend.
5. Đặt tên và tạo rule; đợi trạng thái **Available**.

Một DNAT entry được phân biệt bằng **EIP + public port + protocol**. Không thể khai báo cùng bộ ba đó cho hai backend trong cùng gateway để tự chia tải. Nếu muốn nhiều backend, dùng load balancer.

### Bước 3 — Kiểm tra từ mạng bên ngoài

Dùng một máy thử **ngoài VPC**, ví dụ máy thử có Internet và được phép truy cập dịch vụ. Với địa chỉ EIP thực và cấu hình TLS hợp lệ:

~~~bash
# Đổi <EIP_THAT> thành EIP được cấp cho gateway.
curl -v --connect-timeout 5 --max-time 15 https://<EIP_THAT>/
~~~

Nếu chứng chỉ TLS được cấp cho domain, dùng domain trỏ tới EIP và kiểm tra tên miền/certificate thay vì cho rằng truy cập trực tiếp IP sẽ luôn hợp lệ. Đối với endpoint ở cổng khác, chỉ định cổng trong URL.

**Đọc log backend** để xác nhận request đã thực sự tới ECS: NAT Gateway báo cấu hình Available chưa chứng minh ứng dụng healthy. Test phải kiểm tra cả phản hồi và độ an toàn của kết nối.

### Bước 4 — Xác minh chiều trả về

Nếu yêu cầu đến backend nhưng response không tới client:

- Kiểm tra trạng thái phiên và route/bảo mật.
- Kiểm tra backend không cố định outbound bất thường hoặc sử dụng nhiều interface làm đường trả về không đối xứng.
- Xem log ứng dụng, host firewall và metric NAT.
- Không tự ý tạo thêm một SNAT rule trùng hoặc thay đổi toàn bộ default route khi chưa xác định nguyên nhân.

DNAT là cơ chế NAT theo phiên; việc cấu hình kết nối khứ hồi đúng quan trọng hơn việc chỉ nhìn thấy SYN đến cổng ứng dụng.

## 9. Ví dụ Infrastructure as Code cho Internet NAT Gateway

IaC giúp review thay đổi, tái tạo cấu hình và hạn chế thao tác tay. Đoạn Terraform sau minh họa chuỗi **VPC → vSwitch → Internet NAT Gateway → EIP association → SNAT**, dùng cấu trúc resource của Alibaba Cloud Terraform provider. Đây là một ví dụ học tập cần được thử trong tài khoản sandbox có quyền và quota; chưa gồm ECS, Security Group, custom route table, kiểm soát ngân sách hoặc chính sách tổ chức.

~~~hcl
terraform {
  required_providers {
    alicloud = {
      source = "aliyun/alicloud"
    }
  }
}

variable "region" {
  type = string
}

variable "zone_id" {
  type = string
}

provider "alicloud" {
  region = var.region
}

resource "alicloud_vpc" "lab" {
  vpc_name   = "nat-lab-vpc"
  cidr_block = "10.20.0.0/16"
}

resource "alicloud_vswitch" "lab" {
  vswitch_name = "nat-lab-vswitch"
  vpc_id       = alicloud_vpc.lab.id
  zone_id      = var.zone_id
  cidr_block   = "10.20.1.0/24"
}

resource "alicloud_nat_gateway" "internet" {
  nat_gateway_name = "nat-lab-internet"
  vpc_id           = alicloud_vpc.lab.id
  vswitch_id       = alicloud_vswitch.lab.id
  payment_type     = "PayAsYouGo"
  network_type     = "internet"
  nat_type         = "Enhanced"
}

resource "alicloud_eip_address" "egress" {
  address_name = "nat-lab-egress"
}

resource "alicloud_eip_association" "egress" {
  allocation_id  = alicloud_eip_address.egress.id
  instance_id    = alicloud_nat_gateway.internet.id
  instance_type  = "Nat"
}

resource "alicloud_snat_entry" "lab" {
  snat_table_id     = alicloud_nat_gateway.internet.snat_table_ids
  source_vswitch_id = alicloud_vswitch.lab.id
  snat_ip           = alicloud_eip_address.egress.ip_address

  # Entry chỉ được tạo sau khi EIP đã gắn với gateway.
  depends_on = [alicloud_eip_association.egress]
}
~~~

**Các điểm cần chú ý:**

- Thuộc tính **network_type = internet** phân biệt loại gateway trong provider được minh họa. Những phiên bản provider khác có thể thay đổi tham số.
- **source_vswitch_id** hạn chế SNAT cho nguồn thuộc vSwitch lab; không nhất thiết bao gồm nguồn từ vSwitch khác trong VPC.
- **depends_on** đảm bảo EIP được liên kết trước khi tạo SNAT entry. Chỉ tham chiếu IP của EIP chưa tạo ra quan hệ bảo đảm EIP đã gắn với NAT Gateway.
- Chưa có custom route entry và chưa có ECS để kiểm tra. Cần xác nhận route table đúng như mục 5 trước khi kết luận ứng dụng có Internet.
- Khi bổ sung DNAT, dùng **alicloud_forward_entry** với forward_table_id, external_ip, external_port, ip_protocol, internal_ip và internal_port; chỉ tạo khi IP backend đã hợp lệ, EIP được liên kết và điều kiện mở cổng được phê duyệt.

Ví dụ khung DNAT bổ sung, **chỉ mang tính minh họa** khi đã có ECS thực sự tại địa chỉ được chọn:

~~~hcl
resource "alicloud_forward_entry" "web" {
  forward_table_id   = alicloud_nat_gateway.internet.forward_table_ids
  external_ip        = alicloud_eip_address.egress.ip_address
  external_port      = "443"
  ip_protocol        = "tcp"
  internal_ip        = "10.20.2.20"
  internal_port      = "8443"
  forward_entry_name = "web-https"

  depends_on = [alicloud_eip_association.egress]
}
~~~

**Quan trọng:** ECS ở 10.20.2.20 thuộc vSwitch khác với vSwitch lab trong ví dụ. Nếu chưa cấp backend này, mẫu sẽ không hoàn thiện hệ thống hoạt động. Khi chạy thực, hãy tạo vSwitch/backend tương ứng, đảm bảo route/security và gắn code với phiên bản provider được khóa, duyệt plan và dự toán.

~~~bash
terraform init
terraform fmt -check
terraform validate

# Chọn region và zone được hỗ trợ thật; xem kỹ thay đổi có phí.
terraform plan -var="region=ap-southeast-1" -var="zone_id=<ZONE_ID>"
~~~

Không thực hiện apply khi chưa biết EIP, NAT Gateway và các thành phần dự kiến sẽ tính phí ra sao. Quản lý thông tin xác thực qua role/credential ngắn hạn và bảo vệ Terraform state.

## 10. VPC NAT Gateway trong kết nối hybrid/private

VPC NAT Gateway có cùng nguyên tắc SNAT/DNAT nhưng **không dùng EIP public** làm địa chỉ dịch. Nó sử dụng **NAT IP** thuộc CIDR đã cấu hình để kết nối sang mạng private khác.

**Tình huống:** ECS ở 10.20.1.10 trong VPC-A muốn kết nối máy chủ datacenter 172.16.10.25. Datacenter chỉ cho phép các IP thuộc 10.99.0.0/24. VPC NAT Gateway có NAT IP 10.99.0.10; giả định dải này đã được quy hoạch, hỗ trợ và có route liên mạng đúng.

~~~mermaid
flowchart LR
    ECS["ECS 10.20.1.10"] --> ROUTE["Route tới VPC NAT Gateway"]
    ROUTE --> NAT["VPC NAT Gateway\nSNAT thành 10.99.0.10"]
    NAT --> CONN["CEN / VPN / Express Connect"]
    CONN --> IDC["Datacenter\n172.16.10.25"]
    IDC -->|phản hồi về NAT IP| CONN
    CONN --> NAT
    NAT --> ECS
~~~

Datacenter nhìn thấy kết nối có source IP **10.99.0.10**, không phải 10.20.1.10. Với DNAT, datacenter có thể truy cập NAT IP:cổng được ánh xạ đến IP/cổng ECS. Điều kiện để thành công là có **kết nối private**, route tới datacenter từ VPC nguồn và route quay về NAT IP ở phía datacenter.

Trong tình huống hai VPC trùng CIDR, NAT có thể giúp biểu diễn các nguồn/đích bằng dải không xung đột, nhưng cần thiết kế toàn bộ mapping, định tuyến hai chiều, DNS và kế hoạch IP để tránh vòng lặp, nhầm nguồn hoặc mất khả năng truy vết. NAT không thể tự làm cho hai mạng trùng CIDR kết nối trong mọi trường hợp.

Khi nào dùng:

- Chuyển đổi nguồn sang **private IP cố định** để đối tác/datacenter whitelist.
- Dịch địa chỉ trong môi trường hybrid khi không thể thay toàn bộ CIDR cũ.
- Công bố một dịch vụ private bằng **DNAT trên NAT IP** thay vì public EIP.

Không dùng VPC NAT Gateway như cách mặc định để ECS truy cập Internet public; trường hợp đó phù hợp với **Internet NAT Gateway**.
## 11. Hiệu năng, giới hạn phiên và thiết kế sẵn sàng cao

### 11.1. Vì sao có thể hết cổng SNAT?

Khi nhiều ECS chia sẻ một EIP, gateway phải phân biệt các kết nối. Một EIP có số cổng nguồn hữu hạn; số phiên đồng thời, đặc biệt nhiều kết nối đến **cùng IP đích và cổng đích**, có thể khiến việc cấp phát cổng thất bại. Thêm băng thông không đồng nghĩa có thêm cổng NAT.

Ví dụ: 100 ECS cùng mở rất nhiều kết nối HTTP tới một đối tác có một địa chỉ IP. Khi vượt khả năng cấp phát cổng, những kết nối mới có thể lỗi dù CPU của ECS thấp và đường truyền chưa đầy.

Biện pháp:

1. **Theo dõi port allocation failures**, số kết nối đồng thời và tốc độ tạo phiên mới.
2. Hạn chế tạo kết nối ngắn không cần thiết; dùng HTTP connection pooling/keep-alive khi ứng dụng và đối tác hỗ trợ.
3. Tăng số EIP tham gia SNAT entry hoặc phân tách workload phù hợp, kiểm tra hạn mức NAT Gateway và bandwidth.
4. Nếu bật EIP affinity, đánh giá lại mức phân bổ phiên đến cùng destination và sự ổn định IP được đối tác whitelist.
5. Giới hạn retry không kiểm soát, vì retry dồn dập có thể khiến lỗi cổng nặng hơn.
6. Khi dùng nhiều IP egress, thông báo đầy đủ danh sách cho hệ thống nhận dùng whitelist.

**Giới hạn phiên, quota và timeout** có thể thay đổi theo phiên bản gateway, region và tài liệu hiện hành. Không thiết kế production dựa trên một con số cứng chưa xác minh. Khi điều tra kết nối lâu không hoạt động, xem cả thời gian idle timeout của giao thức, client và application.

### 11.2. Chiến lược sẵn sàng cao

Internet NAT Gateway hiện hỗ trợ lựa chọn **cross-zone disaster recovery** và **single-zone disaster recovery** theo phạm vi region/tính năng. Cross-zone thường là thiết kế mặc định phù hợp workload trải nhiều zone; single-zone có thể rẻ hơn nhưng phạm vi dự phòng hẹp hơn và có giới hạn khả dụng.

Khi thiết kế:

- Chọn chế độ gateway theo mục tiêu RTO/RPO và độ sẵn sàng, không chỉ theo phí.
- Kiểm tra route của các vSwitch ở từng zone; một vSwitch có custom route sai có thể mất egress dù NAT Gateway khỏe.
- Nếu dùng nhiều Internet NAT Gateway với các vSwitch khác nhau, dùng **custom route table** để điều khiển gateway đích và có quy trình failover rõ ràng.
- Giám sát cảnh báo cổng, băng thông, kết nối mới và lỗi kết nối; kiểm tra định kỳ đường egress từ từng zone.
- Có kế hoạch thay EIP/gateway vì hệ thống bên ngoài có thể whitelist IP cụ thể; việc đổi egress IP có thể gây gián đoạn ngay cả khi route đã hoạt động.

Không nên suy luận rằng một Internet NAT Gateway duy nhất luôn đáp ứng mọi mục tiêu phục hồi liên region; khả năng chuyển vùng và định tuyến cần được thiết kế riêng nếu ứng dụng yêu cầu.

## 12. Bảo mật SNAT/DNAT và quản trị quyền

### 12.1. SNAT giảm bề mặt public nhưng không chặn mọi nguy cơ

SNAT che địa chỉ nguồn private của ECS khi đi Internet. Tuy nhiên:

- ECS vẫn có thể kết nối tới địa chỉ độc hại nếu egress policy cho phép.
- Mọi ECS trong phạm vi SNAT rule có thể dùng chung EIP; khó truy nguồn nếu không thu thập log/metric ở mức nguồn.
- Nếu một ECS bị xâm nhập, SNAT không ngăn nó gửi dữ liệu ra ngoài.
- EIP dùng chung có thể bị đưa vào danh sách chặn bởi một dịch vụ bên ngoài khi một workload phát sinh hành vi bất thường.

Nên kết hợp **Security Group egress**, DNS/domain policy nếu có, network firewall/proxy thích hợp, RAM role giới hạn và log ứng dụng. NAT Gateway không có khả năng phân tích toàn bộ nội dung HTTPS của ứng dụng như một proxy.

### 12.2. DNAT mở đường inbound có chủ đích

Mỗi DNAT rule là một đường vào dịch vụ private. Trước khi bật phải kiểm tra:

1. Có yêu cầu nghiệp vụ rõ và chủ sở hữu endpoint.
2. Chỉ mở protocol/cổng cần thiết, ưu tiên HTTPS có chứng chỉ hợp lệ.
3. Security Group, host firewall và network ACL có chính sách phù hợp nguồn và cổng thực.
4. Dịch vụ đã có xác thực, cập nhật bản vá, log và rate limit phù hợp.
5. Không vô tình công bố RDS, SSH, Redis, admin console hoặc API debug ra Internet.
6. Có phương án thu hồi rule nhanh khi phát hiện tấn công.
7. Sử dụng ALB/NLB hoặc WAF khi cần bảo vệ lớp ứng dụng, cân bằng tải và TLS ở một tầng riêng.

Không nhầm NAT Gateway với WAF. Khi lập quy tắc allowlist tại backend, xác minh hành vi IP nguồn trong log thực tế, tránh khẳng định một mô hình chuyển tiếp phù hợp cho mọi topology.

### 12.3. Quyền vận hành

Phân công tối thiểu:

| Vai trò | Quyền liên quan |
|---|---|
| Network platform | Tạo/sửa gateway, route, SNAT/DNAT có review |
| Application owner | Đề nghị endpoint, chỉ định backend và cổng, xác nhận health |
| Security | Review public exposure, rule ngoại lệ và log |
| FinOps | Xem phí gateway, EIP, băng thông; cảnh báo vượt ngưỡng |
| Auditor | Xem cấu hình và lịch sử thay đổi qua công cụ kiểm toán |

Giới hạn RAM policy cho thao tác NAT và VPC theo phạm vi khả dụng của API. Thay đổi route 0.0.0.0/0 hoặc DNAT production nên có ticket và cơ chế kiểm tra/rollback; không dùng AccessKey quản trị dài hạn trong Terraform source.

## 13. Giám sát và phân tích sự cố

Các tín hiệu hữu ích trên **CloudMonitor**, NAT Gateway Console và hệ thống log:

| Chỉ số | Cách diễn giải |
|---|---|
| Traffic inbound/outbound | Biết chiều và mức sử dụng lưu lượng |
| Concurrent connections | Phát hiện nhiều phiên hoạt động cùng lúc |
| New connections per second | Phát hiện tăng đột biến kết nối mới |
| Port allocation failures | Nghi thiếu cổng SNAT/EIP cho đích |
| Dropped new connections | Nghi vượt giới hạn tạo kết nối hoặc cấu hình bất thường |
| Dropped concurrent connections | Nghi giới hạn phiên đồng thời |
| EIP bandwidth | Kiểm tra nghẽn do EIP/bandwidth plan |
| Chi phí NAT CU và EIP | Phát hiện tăng lưu lượng hoặc tài nguyên bị bỏ quên |

Có thể dùng **NAT Gateway traffic logs** tích hợp với **Simple Log Service** khi được hỗ trợ và được cấu hình để truy vết nguồn traffic. **Network Intelligence Service (NIS)** có khả năng chẩn đoán một số vấn đề cấu hình, kết nối và hiệu năng. **ActionTrail** hữu ích khi cần biết ai thay đổi rule hoặc route; **Cloud Config** hữu ích để kiểm tra cấu hình được hỗ trợ. Phạm vi metric/log phụ thuộc loại gateway và chức năng đã bật.

### 13.1. Bảng xử lý sự cố SNAT

| Triệu chứng | Cần kiểm tra trước | Cách xác minh/sửa |
|---|---|---|
| ECS private không có Internet | Route table của vSwitch; NAT Gateway có EIP? | Kiểm tra default/specific route đến đúng NAT Gateway |
| Chỉ ECS ở vSwitch mới bị lỗi | SNAT entry chưa bao phủ CIDR mới, custom route thiếu | Tạo/điều chỉnh SNAT rule và route tương ứng |
| Một ECS có Internet nhưng public IP khác EIP NAT | ECS có public IP/EIP riêng hoặc DNAT IP mapping | Kiểm tra ưu tiên egress, địa chỉ gắn trên ECS/ENI |
| DNS thất bại nhưng kết nối IP vẫn chạy | DNS resolver và Security Group/route tới DNS | Kiểm tra tên miền và cổng DNS cần thiết |
| HTTPS timeout nhưng DNS đúng | SG egress, route, proxy, đích/whitelist, port | Thử endpoint khác và xem log/metric |
| Thường xuyên lỗi ở mức tải cao | Thiếu cổng SNAT, EIP bandwidth hoặc connection limit | Xem ErrorPortAllocationCount, số phiên, thêm EIP/tối ưu pooling |
| EIP cho SNAT entry không chọn được | EIP khác region, chưa gắn hoặc đã gắn nơi khác | Chọn EIP cùng region, associate đúng NAT Gateway |

**Quy trình chẩn đoán:** xác định nguồn ECS/vSwitch và đích → xác nhận route table thực sự áp dụng → xem SNAT entry và EIP → kiểm tra Security Group/host firewall/DNS → kiểm tra log/metric → sửa đúng lớp lỗi → kiểm thử lại. Tránh đổi nhiều cấu hình một lúc vì không xác định được nguyên nhân.

### 13.2. Bảng xử lý sự cố DNAT

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Client không kết nối EIP:port | DNAT rule thiếu/sai, gateway/EIP chưa hoạt động | Kiểm tra EIP, protocol, frontend port và trạng thái Available |
| DNAT hoạt động nhưng backend không trả lời | Service không listen, SG/ACL, OS firewall | Thử kết nối private đến đúng backend port, đọc server log |
| Cấu hình rule bị từ chối | Trùng EIP+public port+protocol hoặc dùng EIP Any Port | Xác minh mapping/giới hạn; chọn rule khác |
| Chỉ một số cổng lỗi khi chia sẻ EIP SNAT | Cổng DNAT xung đột vùng SNAT được phân bổ | Xem port break, cân nhắc EIP riêng và thay đổi có kiểm soát |
| Kết nối có chiều đi nhưng không có phản hồi | Route bất đối xứng, host firewall, lỗi ứng dụng | Theo dõi luồng và phiên hai chiều |
| HTTPS báo lỗi certificate | Truy cập IP nhưng chứng chỉ cấp cho domain; TLS sai | Kiểm tra hostname, SNI, certificate của ứng dụng |
| Dịch vụ bị tấn công sau khi mở rule | Public exposure không được bảo vệ | Giới hạn ingress, xác thực, rate limit, WAF/LB khi phù hợp |

Tách lỗi **network path**, **dịch địa chỉ**, **transport** và **application** giúp tìm nguyên nhân nhanh hơn. Ví dụ “curl HTTPS lỗi certificate” thường cho thấy TCP đã kết nối được; không nên kết luận NAT không chuyển gói.

## 14. Chi phí và vòng đời của NAT Gateway

Alibaba Cloud tính phí NAT Gateway và EIP theo các thành phần khác nhau. Với chính sách hiện hành (đối chiếu tài liệu **NAT Gateway billing**, cập nhật tháng 10/2026):

- **Instance fee của NAT Gateway**: phát sinh trong thời gian gateway tồn tại, theo chu kỳ tính phí.
- **Capacity Unit (CU) fee**: từ ngày 26/09/2025 tính theo lưu lượng được NAT Gateway xử lý trong giờ, bao gồm các chiều theo quy tắc đo của sản phẩm; khác với cách tính cũ dựa trên cực đại giữa các chỉ số traffic/kết nối.
- **EIP**: tính phí theo cấu hình địa chỉ, băng thông hoặc lưu lượng Internet tùy phương thức EIP; phí EIP tách khỏi phí NAT Gateway.
- **Lưu trữ log, truyền dữ liệu và dịch vụ phụ trợ**: có thể có phí riêng khi bật hoặc sử dụng.

Công thức khái quát trong một khoảng thời gian:

\[
C_{\text{total}} \approx C_{\text{NAT instance}} + C_{\text{NAT CU}} + C_{\text{EIP}} + C_{\text{logging/related}}
\]

Đừng cộng trùng các hạng mục đã được tính trong mô hình giá của EIP hoặc dịch vụ khác. Để dự toán thực tế phải lấy **region, chế độ dự phòng, số EIP, phương pháp thanh toán, bandwidth, traffic hai chiều và các khoản phí phát sinh** trên trang giá hiện hành. Giá ví dụ trên mạng có thể không còn đúng khi triển khai.

**Sai lầm thường gặp:** đã dừng ECS nên cho rằng phí NAT Gateway bằng 0. Trên thực tế **instance fee** NAT Gateway còn cho đến khi gateway được release. Unbind EIP chưa chắc dừng phí giữ EIP; cần quyết định release EIP khi không còn được dùng.

### 14.1. Quy trình thu hồi lab

1. Kiểm tra còn ECS, ACK pod, service hoặc ứng dụng nào sử dụng SNAT/DNAT không.
2. Ghi lại cấu hình và kết quả thử nghiệm; đóng traffic mới và thông báo người dùng nếu đây không còn là sandbox.
3. Xóa **SNAT entry** và **DNAT entry** liên quan sau khi bảo đảm không còn workload cần chúng.
4. Gỡ các custom route trỏ tới NAT Gateway đã định thu hồi nếu chúng không còn cần thiết.
5. Disassociate EIP khỏi NAT Gateway; nếu không cần dùng tiếp, **release EIP** ở dịch vụ EIP.
6. Xóa NAT Gateway, xác nhận hoàn tất và kiểm tra phí trong Billing/Cost Analysis theo thời kỳ sử dụng.
7. Thu hồi ECS, vSwitch và VPC thuộc lab **theo quan hệ phụ thuộc**, chỉ khi chắc chắn không còn tài nguyên hoặc dữ liệu dùng chung.

Một số thao tác force delete có thể xóa cả rule liên quan; chỉ dùng sau khi đánh giá tác động tới các phiên đang hoạt động và workload phụ thuộc. Không thu hồi EIP dùng chung để kiểm soát egress của một ứng dụng production khác.

## 15. Tình huống thực tế: ứng dụng thương mại điện tử

Một đội vận hành ứng dụng **shop-api** với hai ECS private trong vSwitch app, một RDS private, OSS để lưu hình ảnh và dịch vụ thanh toán bên ngoài. Yêu cầu là mọi ECS dùng **một hoặc nhiều EIP egress quản lý tập trung** để đối tác thanh toán whitelist; khách hàng truy cập ứng dụng qua HTTPS công khai.

Thiết kế được khuyến nghị:

~~~mermaid
flowchart TD
    U["Khách hàng Internet"] --> ALB["ALB / HTTPS công khai"]
    ALB --> APP["Hai ECS private / shop-api"]
    APP --> DB["RDS private"]
    APP --> OSS["OSS theo quyền ứng dụng"]
    APP --> NAT["Internet NAT Gateway / SNAT"]
    NAT --> EXT["API thanh toán Internet"]
    APP -. "logs/metrics" .-> MON["CloudMonitor, SLS"]
    NAT -. "traffic/cost" .-> MON
~~~

Trong sơ đồ này, **ALB** đáp ứng inbound HTTPS nhiều backend, còn **NAT Gateway SNAT** phục vụ các cuộc gọi outbound từ ECS. Không cần dùng DNAT để công bố cả hai ECS trực tiếp. Nếu có một công cụ chẩn đoán riêng chạy trên một máy, chỉ cân nhắc DNAT sau khi phân tích bảo mật; có thể thay bằng truy cập qua Workbench/VPN.

Khi thêm vSwitch mới để mở rộng sang zone thứ hai, phải **kiểm tra lại route table và phạm vi SNAT entry**. Gateway không nhất thiết tự bao phủ vSwitch mới. Nếu đối tác whitelist một EIP và SNAT entry chuyển thành nhiều EIP, phải cập nhật whitelist cùng kế hoạch chuyển đổi; không coi việc scale EIP là trong suốt với đối tác.

## 16. Bài thực hành có kiểm soát

**Mục tiêu:** chứng minh ECS private có Internet nhờ SNAT và dịch vụ private có thể được truy cập qua một DNAT port mapping. Dùng sandbox được phê duyệt, kiểm tra quota và ngân sách trước khi tạo. Nếu không có tài khoản thử nghiệm, thực hiện trên giấy hoặc với sơ đồ mô phỏng gói tin.

### Phần A — Thiết kế

1. Vẽ VPC 10.20.0.0/16, vSwitch-app 10.20.1.0/24, ECS-A 10.20.1.10, NAT Gateway và EIP được cấp.
2. Ghi rõ route 0.0.0.0/0 tới NAT Gateway và phạm vi SNAT của vSwitch-app.
3. Dùng bảng để mô tả source/destination IP và port trước/sau SNAT cho yêu cầu TCP/HTTPS.
4. Bổ sung ECS-B 10.20.2.20, service TCP/8443 và DNAT EIP:443 → ECS-B:8443.
5. Nêu các Security Group rule và ranh giới nguồn được phép.

### Phần B — Thực hiện SNAT

1. Tạo Internet NAT Gateway, gắn EIP, tạo SNAT entry cho vSwitch-app.
2. Kiểm tra route table của vSwitch-app; bổ sung route nếu cần.
3. Từ ECS-A không có public IP, chạy curl HTTPS và lệnh xác định egress IP.
4. Lưu log kết quả, ID gateway/EIP/route/SNAT entry và metric lưu lượng.
5. Thử giả lập thiếu SNAT entry hoặc sai route **trong sandbox được phép** rồi phục hồi và mô tả triệu chứng khác nhau.

### Phần C — Thực hiện DNAT

1. Cấu hình service thử nghiệm trên ECS-B ở cổng 8443 với ứng dụng/chứng chỉ phù hợp.
2. Kiểm thử truy cập private trước.
3. Tạo DNAT public TCP/443 tới private TCP/8443.
4. Từ client bên ngoài, thử kết nối, đọc log backend và so sánh packet mapping.
5. Tạm vô hiệu hóa kết nối inbound theo quy trình thử nghiệm và xác minh service private vẫn hoạt động nội bộ.

### Phần D — Theo dõi và thu hồi

1. Ghi lượng traffic, số phiên, EIP bandwidth, port allocation failures và dự toán chi phí.
2. Giải thích vì sao traffic không ra Internet nếu có SNAT rule nhưng route sai.
3. Mô tả cách tránh xung đột khi dùng chung EIP cho SNAT và DNAT.
4. Dọn DNAT/SNAT, route liên quan, EIP, NAT Gateway và tài nguyên lab theo thứ tự; kiểm tra còn phí nào không.

**Tiêu chí đạt:** giải thích được cả hai luồng gói tin, nêu đúng điều kiện route/rule/EIP/SG, chứng minh egress IP, phân biệt NAT và load balancer, ghi lại cách kiểm tra lỗi và xác nhận thu hồi.

## 17. Câu hỏi tự đánh giá

1. SNAT thay đổi trường nào của gói tin? DNAT thay đổi trường nào?
2. Vì sao tạo một SNAT entry không đủ nếu route table của ECS không đưa gói tới gateway?
3. Một ECS đã có EIP riêng sẽ ra Internet qua NAT Gateway nếu đồng thời có SNAT entry không?
4. Tại sao NAT Gateway cần session table khi trả lời một kết nối outbound?
5. SNAT rule /32 và /24 chồng nhau thì entry nào được xét trước?
6. Khác biệt giữa DNAT port mapping và IP mapping là gì?
7. Một EIP dùng cho DNAT Any Port có thể dùng tiếp cho SNAT không?
8. Vì sao không thể dùng hai DNAT entry cùng EIP, cùng public port, cùng protocol để chia tải cho hai ECS?
9. Khi ECS ở vSwitch mới không có Internet, nên kiểm tra hai cấu hình nào trước?
10. VPC NAT Gateway dịch sang EIP public hay NAT IP private? Có cần kết nối mạng riêng độc lập không?
11. Lỗi cấp phát cổng SNAT tăng cao thường liên quan điều gì? Tăng EIP bandwidth có luôn xử lý được không?
12. Vì sao dừng ECS không chắc dừng phí NAT Gateway và EIP?

**Gợi ý đáp án:** (1) source IP/port và destination IP/port; (2) rule không thay thế định tuyến; (3) public IP/EIP của ECS được ưu tiên; (4) tra ánh xạ phiên để dịch ngược; (5) /32 do longest prefix; (6) một giao thức/cổng so với ánh xạ toàn bộ IP; (7) không; (8) NAT không cân bằng tải theo backend; (9) SNAT source scope và custom route; (10) NAT IP private, vẫn phải có CEN/VPN/Express Connect hoặc kết nối private tương đương; (11) số phiên/cổng tới cùng đích, cần tối ưu kết nối hoặc thêm EIP; (12) các tài nguyên có mô hình tính phí và vòng đời riêng.

## 18. Tài liệu chính thức và hướng đọc tiếp

Tài liệu Alibaba Cloud có thể cập nhật tính năng, quota, phí, cách đặt tên API và tùy chọn theo region. Trước khi triển khai thật, đối chiếu tài liệu của sản phẩm và phiên bản Terraform provider đang dùng.

- [What is NAT Gateway?](https://www.alibabacloud.com/help/en/nat-gateway/product-overview/what-is-nat-gateway) — phân biệt Internet NAT Gateway và VPC NAT Gateway.
- [Access the Internet using an Internet NAT Gateway](https://www.alibabacloud.com/help/en/nat-gateway/user-guide/use-internet-nat-gateway-for-public-network-access) — tạo gateway, EIP, SNAT, DNAT, route và kiểm tra.
- [VPC NAT Gateway](https://www.alibabacloud.com/help/en/nat-gateway/user-guide/what-is-a-vpc-nat-gateway) — NAT IP, SNAT/DNAT private và yêu cầu định tuyến hybrid.
- [NAT Gateway FAQ](https://www.alibabacloud.com/help/en/nat-gateway/support/nat-gateway-faq) — ưu tiên SNAT, lỗi egress, quy tắc EIP, port và kết nối.
- [CreateSnatEntry API](https://www.alibabacloud.com/help/en/nat-gateway/developer-reference/api-vpc-2016-04-28-createsnatentry-natgws) — thuộc tính và trạng thái bất đồng bộ của SNAT entry.
- [CreateForwardEntry API](https://www.alibabacloud.com/help/en/nat-gateway/developer-reference/api-vpc-2016-04-28-createforwardentry-natgws) — thuộc tính DNAT, tính duy nhất và trạng thái entry.
- [Monitor and maintain Internet NAT gateways](https://www.alibabacloud.com/help/en/nat-gateway/user-guide/view-monitoring-data) — metric traffic, session và lỗi cổng.
- [NAT Gateway billing](https://www.alibabacloud.com/help/en/nat-gateway/nat-gateway-billing) — instance fee, CU fee và EIP.
- [Terraform alicloud_nat_gateway](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/nat_gateway) — tham số tạo Internet/VPC NAT.
- [Terraform alicloud_snat_entry](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/snat_entry), [alicloud_forward_entry](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/forward_entry) và [alicloud_eip_association](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/eip_association) — khai báo rule và liên kết EIP bằng IaC.

NAT Gateway là một thành phần quan trọng của thiết kế VPC: **SNAT** chuẩn hóa luồng đi và địa chỉ egress, **DNAT** chuyển tiếp kết nối đến dịch vụ private theo quy tắc cụ thể. Hệ thống vận hành tốt khi kết hợp đúng NAT rule, route table, Security Group, kiểm tra ứng dụng, giám sát phiên và kiểm soát chi phí.
