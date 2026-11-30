# Security Group, network ACL và nguyên tắc phân đoạn mạng trên Alibaba Cloud

## 1. Mục tiêu và bối cảnh

Trong chương **Nền tảng mạng VPC** của module **CLOUD_PROVIDERS_ALIBABA**, người học thiết kế hạ tầng Alibaba Cloud cho ứng dụng sử dụng ECS, OSS, cơ sở dữ liệu, container, serverless và các dịch vụ sự kiện. Tạo được một **Virtual Private Cloud (VPC)** và các **vSwitch** mới chỉ giải quyết phần địa chỉ và kết nối. Để hạ tầng an toàn, cần chỉ rõ **đường lưu lượng nào được phép** đi từ thành phần này sang thành phần khác.

Bài học giải thích hai cơ chế lọc lưu lượng quan trọng:

- **Security Group (SG)**: kiểm soát lưu lượng đến và đi của các tài nguyên/điểm kết nối mạng có hỗ trợ Security Group, tiêu biểu là ECS và elastic network interface (ENI).
- **Network Access Control List (network ACL/NACL)**: tập quy tắc lọc lưu lượng tại phạm vi **vSwitch** được liên kết, tạo lớp kiểm soát bổ sung đối với các luồng nằm trong phạm vi hỗ trợ.

Sau khi học, bạn có thể:

1. Phân biệt phạm vi bảo vệ, trạng thái kết nối và cách xử lý lưu lượng trả lời của Security Group và network ACL.
2. Lập bảng luồng mạng (**flow matrix**) từ yêu cầu nghiệp vụ, thay vì mở cổng tùy tiện.
3. Thiết kế phân đoạn **edge / application / data / management** cho VPC và các vSwitch qua nhiều Availability Zone.
4. Viết bộ quy tắc inbound/outbound theo IP nguồn, IP đích, giao thức và cổng.
5. Giải thích vì sao một kết nối thất bại khi Security Group đã cho phép nhưng network ACL, route hoặc firewall khác vẫn chặn.
6. Kiểm tra cấu hình trên môi trường thử nghiệm, lưu bằng chứng và rà soát quyền mạng định kỳ.

Các ví dụ dùng dải IP dành cho tài liệu và hệ thống giả định; **không phải cấu hình áp dụng nguyên xi cho production**. Các màn hình Console, tính năng của từng loại SG, network ACL và danh mục tài nguyên được bảo vệ có thể thay đổi; khi triển khai phải đối chiếu tài liệu chính thức của Alibaba Cloud cho region và dịch vụ liên quan.

## 2. Nhìn tổng thể: VPC, vSwitch, route và bộ lọc

**VPC** tạo không gian mạng logic riêng trên Alibaba Cloud. **vSwitch** là mạng con của VPC, có dải CIDR riêng và gắn với một Availability Zone (AZ). Các tài nguyên đặt trong vSwitch sử dụng địa chỉ IP và kết nối phù hợp với kiến trúc VPC.

Tuy nhiên, **định tuyến (routing)** và **cho phép truy cập (authorization/filtering)** là hai việc khác nhau:

- **Route table** quyết định gói tin đi qua next hop hoặc đích nào theo tuyến có hiệu lực.
- **Security Group** kiểm soát lưu lượng tại cấp tài nguyên/ENI có áp dụng.
- **Network ACL** lọc lưu lượng tại cấp vSwitch theo các quy tắc được hỗ trợ.
- **Firewall của hệ điều hành**, cơ chế xác thực ứng dụng, allowlist database, chính sách load balancer hoặc các sản phẩm bảo mật khác có thể tiếp tục cho phép/từ chối.

Một kết nối chỉ thành công khi **có đường đi và mọi lớp kiểm soát bắt buộc đều cho phép**. Một Security Group mở cổng TCP/443 không tự tạo EIP, không thêm route Internet và không bảo đảm dịch vụ trong máy ảo đang lắng nghe cổng 443.

~~~mermaid
flowchart LR
    Client["Client / thành phần gọi"] --> Route["Đường đi qua VPC, route, gateway"]
    Route --> ACL["Network ACL nếu áp dụng tại vSwitch"]
    ACL --> SG["Security Group nếu áp dụng cho ENI/tài nguyên"]
    SG --> Host["Firewall OS và dịch vụ đang nghe cổng"]
    Host --> Result["Ứng dụng xử lý yêu cầu"]
~~~

*Sơ đồ biểu diễn các lớp kiểm tra về mặt logic; thứ tự xử lý và đường thực tế phụ thuộc hướng lưu lượng, loại dịch vụ, tài nguyên, thiết kế routing và điểm áp dụng policy.*

### 2.1. Các khái niệm cần phân biệt

| Khái niệm | Câu hỏi mà nó giải quyết | Ví dụ |
| --- | --- | --- |
| VPC CIDR | Toàn mạng có không gian địa chỉ nào? | **10.40.0.0/16** |
| vSwitch CIDR | Nhóm máy trong vùng/AZ có dải địa chỉ nào? | **10.40.20.0/24** |
| Route table | Đích được định tuyến qua đâu? | Tuyến đi tới mạng nội bộ qua gateway |
| Security Group | ENI/ECS được giao tiếp với nguồn/đích nào? | ECS ứng dụng nhận TCP/8080 từ tầng edge |
| Network ACL | vSwitch chấp nhận/loại bỏ luồng nào theo quy tắc? | Chặn kết nối trực tiếp từ edge đến data |
| EIP/NAT/load balancer | Lưu lượng ra/vào được chuyển tiếp, công bố hoặc phân phối ra sao? | ALB chuyển HTTPS đến backend |
| Firewall/allowlist dịch vụ | Dịch vụ bên trong có tiếp nhận yêu cầu không? | PostgreSQL chỉ nhận client được phép |

**Lưu ý:** Ranh giới VPC không đồng nghĩa mọi vSwitch bên trong bị cô lập lẫn nhau. Các subnet trong cùng một VPC thường có thể kết nối theo tuyến nội bộ nếu các lớp kiểm soát cho phép. Phân đoạn mạng cần được thể hiện bằng luật cụ thể.

## 3. Security Group: bộ lọc gần workload

### 3.1. Security Group bảo vệ đối tượng nào?

Trong Alibaba Cloud, Security Group là cơ chế quản lý lưu lượng **inbound** và **outbound** cho các tài nguyên có hỗ trợ, nổi bật là ECS và các elastic network interface. Một ECS/ENI có thể được liên kết với Security Group theo giới hạn của dịch vụ và loại SG. Các quy tắc có thể dùng dải CIDR hoặc tham chiếu Security Group khác khi tính năng, phạm vi tài khoản/VPC và cấu hình hỗ trợ.

**Inbound** là lưu lượng vào tài nguyên đang được bảo vệ, chẳng hạn máy ứng dụng nhận TCP/8080. **Outbound** là lưu lượng do tài nguyên gửi ra, chẳng hạn máy ứng dụng kết nối PostgreSQL/TCP 5432.

Security Group là lớp chính để giới hạn quyền giao tiếp của **workload**. Khi workload chuyển sang vSwitch khác hoặc được triển khai thêm bản sao, mô hình quyền theo nhóm công việc thường dễ quản lý hơn mô hình chỉ ghi từng IP host, với điều kiện SG và dịch vụ hỗ trợ.

Không nên suy luận rằng mọi dịch vụ quản lý của Alibaba Cloud đều trực tiếp chịu cùng một kiểu Security Group. Ví dụ với cơ sở dữ liệu managed, phải xem cả các cơ chế riêng như **IP whitelist**, chính sách kết nối, VPC và endpoint mà dịch vụ đó cung cấp.

### 3.2. Security Group có trạng thái (stateful)

Một đặc điểm quan trọng của Security Group là **stateful**: khi một kết nối được cho phép và được theo dõi trạng thái, lưu lượng **phản hồi của kết nối đó** được chấp nhận theo cơ chế theo dõi kết nối mà không cần tự viết một quy tắc đối ứng chỉ để nhận gói phản hồi.

Ví dụ ECS ứng dụng thực hiện kết nối:

~~~text
app-ecs       10.40.20.12:51824
        --TCP request--> db-ecs 10.40.30.15:5432
app-ecs       10.40.20.12:51824
        <--TCP reply---- db-ecs 10.40.30.15:5432
~~~

Ở cấp SG, điều cần kiểm tra gồm **outbound** của app đến TCP/5432 và **inbound** của db từ nguồn thích hợp. Khi kết nối đã được cho phép, luồng phản hồi được xử lý dựa trên trạng thái. Điều này **không** khiến Security Group trở thành cơ chế cho phép mọi kết nối mới đi theo hướng ngược lại.

Không nên dựa vào tính stateful để bỏ qua yêu cầu phân quyền outbound. Outbound rộng có thể cho phép workload bị xâm nhập gửi dữ liệu ra ngoài hoặc giao tiếp với các dịch vụ ngoài phạm vi cần thiết.

### 3.3. Thành phần của một quy tắc Security Group

Giao diện và trường cấu hình phụ thuộc loại SG, nhưng khi lập bảng thiết kế cần tối thiểu:

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Hướng | Inbound hoặc outbound | Inbound |
| Hành động | Allow hoặc Deny nếu loại quy tắc và dịch vụ hỗ trợ | Allow |
| Giao thức | TCP, UDP, ICMP hoặc nhóm giao thức được hỗ trợ | TCP |
| Cổng hoặc dải cổng | Cổng đích cần lọc | 8080 |
| Nguồn/đích | CIDR hoặc SG tham chiếu được hỗ trợ | 10.40.10.0/24 |
| Độ ưu tiên | Thứ tự xét khi có quy tắc trùng hoặc xung đột | Theo thứ tự hỗ trợ trên Console |
| Mục đích | Lý do nghiệp vụ và người chịu trách nhiệm | ALB/backend đến app |

Nếu luồng đi qua NAT, proxy hoặc load balancer, hãy xác định **địa chỉ IP mà đích thực sự nhìn thấy**. Không mặc định nó luôn là IP gốc của trình duyệt người dùng.

### 3.4. Mặc định không phải chính sách vận hành

Một Security Group mới có thể được tạo với quy tắc mặc định hoặc template khác nhau theo loại nhóm và cách tạo. Các loại nhóm có thể khác nhau về kết nối nội bộ, tham chiếu nhóm, số lượng và xử lý thứ tự quy tắc. Vì vậy trước khi dùng:

1. Xem **quy tắc inbound và outbound thực tế**.
2. Kiểm tra các quy tắc ngầm định hoặc mặc định và khả năng giao tiếp giữa các thành viên nhóm.
3. Xác định tất cả SG đang gắn với ENI/ECS và cách tổng hợp quy tắc trong trường hợp đó.
4. Ghi lại phiên bản cấu hình hoặc IaC để có thể kiểm tra và khôi phục.

Đừng cho rằng một nhóm có tên **sg-private** chắc chắn chỉ cho phép mạng nội bộ; tên chỉ phục vụ con người, **quy tắc hiệu lực** mới quyết định phạm vi truy cập.

## 4. Network ACL: hàng rào ở phạm vi vSwitch

### 4.1. Network ACL gắn vào vSwitch

**Network ACL** gồm các quy tắc inbound và outbound dùng để lọc lưu lượng cho các vSwitch được liên kết trong VPC. Đơn vị quản lý của ACL là **subnet/vSwitch**, nên nó thích hợp để thể hiện ranh giới rộng giữa các vùng như application và data.

Khác Security Group gắn gần workload, một network ACL ảnh hưởng các tài nguyên và luồng thuộc phạm vi áp dụng của vSwitch liên quan. Phải kiểm tra **dịch vụ, loại tài nguyên và đường đi được network ACL hỗ trợ**; không mặc định mọi endpoint managed, mọi dịch vụ hoặc mọi kiểu lưu lượng cùng vSwitch đều chịu bộ lọc giống nhau.

Nếu gắn một ACL chung cho nhiều vSwitch, sửa rule có thể ảnh hưởng nhiều ứng dụng. Việc dùng một ACL riêng cho từng ranh giới hoặc lớp mạng thường giúp thay đổi có phạm vi và trách nhiệm rõ hơn, nhưng phải cân đối số lượng rule và tính dễ vận hành.

### 4.2. Network ACL không giữ trạng thái (stateless)

Network ACL là **stateless**: khi một gói request được cho phép, gói phản hồi **không mặc nhiên được cho phép** chỉ vì nó thuộc cùng kết nối. Muốn kết nối hai chiều thành công, cần quy tắc phù hợp cho từng hướng qua các điểm áp dụng ACL.

Xét kết nối từ ứng dụng tới database:

~~~text
Ứng dụng: 10.40.20.12:51824
Database:  10.40.30.15:5432

Request:  10.40.20.12:51824  -> 10.40.30.15:5432
Response: 10.40.30.15:5432   -> 10.40.20.12:51824
~~~

Với ACL của vSwitch chứa database, ta cần suy luận về **inbound vào database TCP/5432** và **outbound trả về cổng 51824 của client**. Với ACL của vSwitch chứa ứng dụng, ta cần suy luận về **outbound đến TCP/5432** và **inbound nhận lại ở cổng 51824**. Những quy tắc liên quan có cần tạo hay không còn phụ thuộc phạm vi ACL thực sự áp dụng cho đường đi đó.

Cổng **51824** là ví dụ về *ephemeral port* (cổng tạm phía client). Dải ephemeral port thực tế do hệ điều hành/cấu hình mạng quyết định; không mặc định mọi hệ điều hành chỉ dùng một dải cố định. Nếu phải cấp một dải cổng phản hồi, dùng **dải được kiểm chứng** cho các client liên quan và xét ảnh hưởng của NAT, proxy và giao thức.

### 4.3. Cấu trúc rule và độ ưu tiên

Mỗi rule ACL thường cần xác định:

- **Direction:** inbound hay outbound tại vSwitch.
- **Action:** cho phép hoặc từ chối lưu lượng khớp quy tắc.
- **Protocol** và **destination port/range:** ví dụ TCP/5432.
- **CIDR nguồn hoặc đích:** phụ thuộc chiều của rule.
- **Priority/order:** quy tắc phù hợp được đánh giá theo thứ tự do sản phẩm định nghĩa.

Các chi tiết như **số ưu tiên nhỏ hay lớn được xét trước**, phạm vi giá trị được hỗ trợ, quy tắc mặc định và hành động khi không có rule khớp cần được kiểm tra trên Console và tài liệu Alibaba Cloud hiện hành. Khi đưa ACL vào vận hành, nên đặt các rule hẹp và có chủ đích, rà soát xung đột và kiểm tra kết quả thật.

Không nên viết một ACL với giả định giống Security Group: thiếu quy tắc phản hồi ở ACL có thể khiến TCP bị timeout dù ở hai đầu kết nối Security Group đều đã cho phép.

## 5. So sánh Security Group và network ACL

| Góc nhìn | Security Group | Network ACL |
| --- | --- | --- |
| Điểm áp dụng chính | Tài nguyên/ENI có hỗ trợ, tiêu biểu ECS | vSwitch được liên kết và lưu lượng thuộc phạm vi hỗ trợ |
| Phạm vi thiết kế | Quyền giao tiếp của workload hoặc nhóm workload | Phân đoạn theo subnet/ranh giới mạng |
| Hướng rule | Inbound và outbound | Inbound và outbound |
| Trạng thái kết nối | **Stateful** | **Stateless** |
| Lưu lượng phản hồi | Có theo dõi trạng thái; không luôn cần rule đối ứng chỉ để nhận phản hồi | Cần được cho phép theo quy tắc từng hướng |
| Cách xác định nguồn/đích | CIDR, tham chiếu SG khi được hỗ trợ | Thường theo địa chỉ/mạng và cổng được hỗ trợ |
| Rủi ro cấu hình | Cấp quyền rộng, mở dịch vụ trực tiếp, quy tắc có hiệu lực khác tưởng tượng | Quên ephemeral port, sai thứ tự rule, ảnh hưởng diện rộng khi gắn nhiều vSwitch |
| Vai trò thích hợp | Tuyến kiểm soát chính gần workload | Lớp bảo vệ bổ sung và giới hạn ranh giới vSwitch |

**Mô hình bảo vệ nhiều lớp:** SG hẹp theo từng vai trò ứng dụng và ACL thể hiện ranh giới rộng theo vSwitch là một tổ hợp hữu ích. Nhưng việc thêm ACL không tự tạo an toàn nếu rule quá rộng, sai chiều, hoặc bỏ sót những luồng không đi qua điểm áp dụng ACL.

## 6. Nguyên tắc phân đoạn mạng

**Network segmentation** chia hệ thống thành các khu vực có mức độ tin cậy và nhiệm vụ khác nhau. Mục tiêu là giảm phạm vi ảnh hưởng nếu một thành phần bị xâm nhập và buộc lưu lượng giữa các khu vực đi theo **đường kết nối được cho phép rõ ràng**.

Bốn nguyên tắc:

1. **Tách theo chức năng và rủi ro:** edge, application, data, management; tách môi trường dev/staging/production khi phù hợp.
2. **Chỉ mở luồng đã chứng minh được nhu cầu:** xác định cặp nguồn–đích, chiều kết nối, giao thức và cổng; mỗi rule có người chịu trách nhiệm.
3. **Không tin cậy chỉ vì cùng VPC:** một ECS trong VPC vẫn là nguồn có thể bị xâm nhập; cần lọc kết nối ngang (*east-west traffic*).
4. **Có khả năng kiểm toán và thay đổi an toàn:** quản lý quy tắc bằng IaC khi phù hợp, ghi nhận ngoại lệ, kiểm thử trước/sau thay đổi và định kỳ thu hồi các quyền không dùng.

Một ranh giới mạng chỉ có giá trị nếu dịch vụ thật sự đi qua đó. Nếu hai workload ở cùng vSwitch và chỉ trông chờ ACL của vSwitch để chặn kết nối ngang, phải kiểm tra phạm vi lọc thực tế; **Security Group và firewall ở workload** vẫn cần được áp dụng.

### 6.1. Các kiểu lưu lượng cần mô hình hóa

| Loại lưu lượng | Ví dụ | Kiểm soát chính |
| --- | --- | --- |
| **North–south** (vào/ra môi trường) | Internet vào ALB; ECS đi tới API ngoài qua NAT | Ingress/egress, EIP/NAT, SG, ACL, WAF/load balancer khi phù hợp |
| **East–west** (giữa thành phần nội bộ) | App gọi database; service A gọi service B | SG theo workload, ACL theo vSwitch nếu được áp dụng |
| **Management** | Quản trị viên truy cập máy qua đường quản trị được phê duyệt | VPN/bastion/cơ chế truy cập an toàn, SG và xác thực mạnh |
| **Platform dependencies** | DNS, NTP, registry, endpoint dịch vụ, monitoring | Lập danh sách phụ thuộc và cho phép đúng cổng/địa chỉ |
| **Data/backup flows** | Ứng dụng gửi bản sao lưu hoặc log | Quyền mạng cộng với IAM/RAM, mã hóa và chính sách dịch vụ |

Phân đoạn mạng **không thay thế** xác thực ứng dụng hoặc phân quyền RAM. Cho phép kết nối TCP tới OSS/RDS không đồng nghĩa có quyền đọc object hay dữ liệu; RAM policy và quyền database vẫn được kiểm tra riêng.

## 7. Ví dụ kiến trúc ba tầng trên Alibaba Cloud

Giả sử cần triển khai dịch vụ API và PostgreSQL chạy trên ECS trong một VPC. Chọn **VPC 10.40.0.0/16**. Mỗi AZ có một bộ vSwitch để mở rộng và tăng tính sẵn sàng.

| Khu vực | vSwitch tại AZ-A | vSwitch tại AZ-B | Thành phần giả định |
| --- | --- | --- | --- |
| Edge | 10.40.10.0/24 | 10.40.11.0/24 | Load balancer/đầu vào được phê duyệt |
| Application | 10.40.20.0/24 | 10.40.21.0/24 | ECS chạy API |
| Data | 10.40.30.0/24 | 10.40.31.0/24 | ECS chạy PostgreSQL |
| Management | 10.40.40.0/24 | 10.40.41.0/24 | Hệ thống quản trị theo chính sách |

Dải mạng và AZ trên đây chỉ để minh họa. vSwitch thực tế phải dùng CIDR không chồng lấp, đủ địa chỉ cho mở rộng và phù hợp khả năng hỗ trợ AZ/region của dịch vụ. Khi kết nối on-premises/VPN/CEN, phải xem xét cả việc trùng CIDR với các mạng ngoài VPC.

~~~mermaid
flowchart TD
    Internet["Client Internet"] --> LB["Lớp edge: HTTPS 443 / load balancer"]
    LB --> APPA["Application AZ-A: TCP 8080"]
    LB --> APPB["Application AZ-B: TCP 8080"]
    APPA --> DBA["Data AZ-A: PostgreSQL 5432"]
    APPB --> DBB["Data AZ-B: PostgreSQL 5432"]
    APPA -. "Chuyển vùng theo thiết kế HA" .-> DBB
    APPB -. "Chuyển vùng theo thiết kế HA" .-> DBA
    Admin["Quản trị viên qua đường truy cập an toàn"] --> Mgmt["Management"]
    Mgmt --> APPA
    Mgmt --> APPB
    Mgmt --> DBA
    Mgmt --> DBB
~~~

*Sơ đồ mô tả quyền kết nối có thể cần cho kiến trúc HA, không khẳng định database có tính năng đồng bộ/failover tự động. Đối với managed RDS, phải áp dụng cơ chế truy cập riêng của RDS thay cho giả định máy database ECS.*

### 7.1. Xác định flow matrix trước khi tạo rule

| ID | Nguồn | Đích | Giao thức/cổng đích | Mục đích | Quyết định |
| --- | --- | --- | --- | --- | --- |
| F01 | Client được phục vụ | Edge/load balancer | TCP/443 | HTTPS | Cho phép tại điểm tiếp nhận phù hợp |
| F02 | Edge/backend LB | App ECS | TCP/8080 | Gọi API backend | Cho phép đúng nguồn LB |
| F03 | App ECS | DB ECS | TCP/5432 | Truy vấn dữ liệu | Cho phép chỉ từ nhóm app |
| F04 | Đường quản trị tin cậy | ECS qua bastion/VPN/agent | SSH/22 hoặc cơ chế được duyệt | Quản trị | Giới hạn riêng, ưu tiên tránh SSH public |
| F05 | App ECS | Endpoint dịch vụ cần dùng | TCP/443 và cổng thực tế | OSS, telemetry hoặc API | Cho phép theo nhu cầu, qua tuyến thích hợp |
| F06 | Edge | DB ECS | TCP/5432 | Không có nhu cầu | Từ chối |
| F07 | Internet | DB ECS | TCP/5432 | Không có nhu cầu | Từ chối |
| F08 | App ECS | Mạng nội bộ bất kỳ | Mọi cổng | Không có nhu cầu | Không cấp mặc định |

Bảng trên là **thiết kế lưu lượng chủ động**. Một phiên TCP được cho phép còn cần luồng phản hồi hợp lệ, đặc biệt ở những điểm có network ACL stateless. Ngoài ra, tải ứng dụng qua load balancer có thể cần các luồng **health check** riêng; phải xác minh địa chỉ nguồn thực tế và yêu cầu của loại load balancer.

### 7.2. Security Group theo vai trò

Tạo các nhóm logic, tùy khả năng hỗ trợ và phương thức quản lý, ví dụ **sg-edge**, **sg-app**, **sg-db**, **sg-admin**. Thực tế tài nguyên LB managed có thể có cơ chế kiểm soát riêng; tên **sg-edge** trong mô hình là một ký hiệu phạm vi phân quyền, **không** khẳng định mọi loại LB gắn SG giống ECS.

Một bộ rule mẫu ở cấp workload ECS:

| SG bảo vệ | Hướng | Cho phép kết nối mới | Nguồn/đích dự kiến |
| --- | --- | --- | --- |
| sg-app | Inbound | TCP/8080 | Địa chỉ backend LB đã xác minh, hoặc SG nguồn nếu tính năng hỗ trợ |
| sg-app | Outbound | TCP/5432 | Nhóm database hoặc CIDR data cần thiết |
| sg-app | Outbound | TCP/443 | Endpoint dịch vụ thực sự cần; egress qua tuyến hợp lệ |
| sg-db | Inbound | TCP/5432 | App ECS/SG app được hỗ trợ |
| sg-admin | Inbound | Cổng quản trị được phê duyệt | Chỉ VPN/bastion/đầu mối quản trị tin cậy |

Đối với **sg-db**, không mở TCP/5432 từ **0.0.0.0/0**. Không cấp TCP/22 từ Internet cho mọi ECS theo mặc định. Khi tổ chức sử dụng cơ chế quản trị không yêu cầu SSH trực tiếp, có thể không cần mở cổng SSH trên mạng ứng dụng.

Phải kiểm tra **outbound mặc định** trên nhóm thực tế: nếu outbound mặc định rộng, bảng “cần cho phép” chưa phải bằng chứng rằng tất cả kết nối không mong muốn đã bị chặn. Các SG gắn đồng thời vào một ECS/ENI có thể ảnh hưởng kết quả; hãy kiểm tra tổng hợp quyền theo quy tắc sản phẩm.

### 7.3. Network ACL theo ranh giới vSwitch

Ở cấp vSwitch, một network ACL có thể giúp biểu đạt các quy tắc biên:

- **Edge vSwitch:** cho phép luồng cần cho entry point và kết nối tới application; hạn chế kết nối trực tiếp vào dải data.
- **Application vSwitch:** cho phép lưu lượng từ edge theo cổng ứng dụng và ra data theo cổng database, cùng các phụ thuộc vận hành hợp lệ.
- **Data vSwitch:** chỉ nhận kết nối database từ nguồn app được phê duyệt; cho phép chiều phản hồi tương ứng và luồng sao lưu/quản trị đã xét.
- **Management vSwitch:** giới hạn nguồn quản trị và các đích quản trị, tránh trở thành cầu nối rộng vào toàn bộ VPC.

Đây là **ý định kiểm soát** chứ chưa phải bộ rule hoàn chỉnh để nhập Console. Khi dịch sang ACL, phải ghi **từng hướng**, **cổng phản hồi**, các luồng health check/giám sát và xem các rule mặc định/các dịch vụ chịu tác động.

## 8. Ví dụ chi tiết: packet đi qua SG và ACL như thế nào?

Chọn một kết nối thử từ **app-ecs 10.40.20.12:51824** tới **db-ecs 10.40.30.15:5432**.

### 8.1. Chiều request

~~~text
10.40.20.12:51824  -- TCP SYN -->  10.40.30.15:5432
~~~

Kiểm tra lần lượt:

1. **App OS:** tiến trình thực sự mở kết nối và firewall của máy cho phép ra ngoài.
2. **SG app (outbound):** cho phép kết nối tới **10.40.30.15:5432** hoặc phạm vi tương ứng.
3. **ACL tại vSwitch app (outbound, nếu áp dụng):** cho phép gói đến đích database TCP/5432.
4. **Route/VPC:** có đường đi hợp lệ tới 10.40.30.15.
5. **ACL tại vSwitch db (inbound, nếu áp dụng):** cho phép gói từ IP nguồn app đến TCP/5432.
6. **SG db (inbound):** cho phép nguồn app hoặc nhóm SG app dùng TCP/5432.
7. **DB host:** firewall và tiến trình PostgreSQL lắng nghe cổng, cấu hình xác thực DB chấp nhận yêu cầu hợp lệ.

Đường đi vật lý của các bộ lọc do hạ tầng quyết định; danh sách trên là cách **kiểm tra logic** toàn bộ chốt kiểm soát.

### 8.2. Chiều response

~~~text
10.40.30.15:5432  -- TCP SYN/ACK -->  10.40.20.12:51824
~~~

Vì SG là stateful, phản hồi thuộc kết nối được theo dõi không đòi hỏi mở một quy tắc “kết nối mới” ngược chiều trên SG chỉ để nhận lại. Nhưng ACL là stateless, vì vậy:

- **ACL tại vSwitch db (outbound, nếu áp dụng):** phải cho phép gói từ db tới cổng tạm của client.
- **ACL tại vSwitch app (inbound, nếu áp dụng):** phải cho phép gói phản hồi tới cổng tạm của app.
- **Route chiều ngược, OS firewall và đường mạng** vẫn phải thông.

Đây là lỗi phổ biến: app có thể gửi SYN nhưng không nhận SYN/ACK, dẫn đến timeout. Không nên kết luận là database hỏng nếu chưa kiểm tra chiều trả lời.

### 8.3. Bảng suy luận cho ACL hai chiều

| Điểm xét | Hướng | Nguồn | Đích | Cổng đích của gói |
| --- | --- | --- | --- | --- |
| App vSwitch | Outbound | 10.40.20.12 | 10.40.30.15 | TCP/5432 |
| DB vSwitch | Inbound | 10.40.20.12 | 10.40.30.15 | TCP/5432 |
| DB vSwitch | Outbound | 10.40.30.15 | 10.40.20.12 | TCP/51824 |
| App vSwitch | Inbound | 10.40.30.15 | 10.40.20.12 | TCP/51824 |

**Quan trọng:** Đây là *mô hình lưu lượng cho một phiên cụ thể*, không phải khuyến nghị hard-code TCP/51824. Trong vận hành, client có thể chọn nhiều ephemeral port, kết nối có thể đi qua NAT, hoặc chính sách nền tảng cho phép biểu diễn dải khác. Hãy dựa trên lưu lượng thực tế và tài liệu của network ACL.

### 8.4. Kết nối ngang, cùng vSwitch và nhiều SG

Nếu hai ECS ở cùng vSwitch, đừng cho rằng luôn có thể dùng ACL để phân biệt từng máy. Hãy kiểm tra rõ đường nào ACL lọc được và áp dụng SG theo ENI/workload cho kết nối ngang. Nếu hai ECS có nhiều SG hoặc dùng nhiều ENI, cần đối chiếu từng giao diện và các quy tắc hiệu lực.

Một subnet **private** vẫn có thể chứa máy ứng dụng cần gọi API bên ngoài qua NAT hoặc PrivateLink/endpoint được hỗ trợ. Tên **private** biểu thị cách thiết kế đường kết nối; không đồng nghĩa mặc định mọi lưu lượng outbound đều bị từ chối.

## 9. Những yếu tố thường bị quên khi phân đoạn mạng

### 9.1. Health check của load balancer

Nếu load balancer kiểm tra backend qua TCP/8080 hoặc một endpoint health check khác, backend phải nhận được lưu lượng từ **nguồn health check** mà loại load balancer thực sự sử dụng. Nguồn gói có thể khác IP client gốc. Nếu SG/ACL chặn health check, backend có thể bị đánh dấu unhealthy dù trình duyệt vẫn kết nối được tới cổng public.

Cần đọc cấu hình listener, backend server group, health check protocol/port, subnet và dải nguồn mà sản phẩm dùng. Không mở 0.0.0.0/0 vào backend chỉ để làm health check “xanh”.

### 9.2. DNS, NTP, agent và giám sát

Workload có thể cần DNS, đồng bộ thời gian, truy cập registry, metadata theo cơ chế được hỗ trợ, endpoint logging/monitoring hoặc dịch vụ quản lý khóa. Những luồng này có thể đi qua địa chỉ nội bộ của hạ tầng hoặc endpoint đặc biệt, không luôn đi qua cổng Internet thông thường.

Khi siết chặt SG/ACL, cần lập danh mục dịch vụ phụ thuộc và đường kết nối thực tế. Một quy tắc outbound “chỉ cho database” có thể khiến ứng dụng không giải được DNS hoặc không truy cập được kho image, dù kết nối DB vẫn hoạt động.

### 9.3. IPv6 và CIDR ngoài VPC

Nếu bật IPv6, phải phân tích cả địa chỉ và luật IPv6; **0.0.0.0/0** chỉ biểu thị IPv4, còn **::/0** biểu thị mọi địa chỉ IPv6. Không cho rằng khóa IPv4 là đã chặn truy cập qua IPv6.

Khi kết nối nhiều VPC hoặc on-premises bằng VPN/Express Connect/CEN, phải tránh trùng CIDR, quản lý route phù hợp và đánh giá cả lưu lượng từ các mạng “nội bộ nhưng khác mức tin cậy”. Không tự động cấp quyền toàn dải **10.0.0.0/8** chỉ vì đó là IP private.

### 9.4. Managed services và container

Managed database có thể sử dụng **IP whitelist**, VPC endpoint, chính sách dịch vụ và xác thực riêng. OSS là dịch vụ object storage API, nên phân quyền chủ yếu còn liên quan RAM, bucket policy và kết nối endpoint; không nên mô hình hóa OSS như một ECS trong vSwitch data.

Với container/Kubernetes, lưu lượng cần kiểm soát có thể ở nhiều lớp: node/ENI/SG, network policy trong cluster khi được hỗ trợ, ingress controller và service mesh. Security Group tại node không nhất thiết phân biệt được mọi cặp pod tùy cấu hình mạng; cần thiết kế thêm kiểm soát ở cấp workload/container.

### 9.5. Quản trị và đường ứng cứu

Không nên biến management subnet thành nguồn tin cậy tuyệt đối. Đường quản trị cần MFA, phân quyền RAM/OS, audit, giới hạn người truy cập và kế hoạch **break-glass** theo chính sách tổ chức. Nếu khóa nhầm SG hoặc ACL, người vận hành phải biết kênh quản lý phù hợp để khôi phục mà không mở toàn bộ mạng trong thời gian dài.

## 10. Quy trình cấu hình và thay đổi an toàn

Quy trình dưới đây có thể thực hiện trên Console, IaC hoặc API được hỗ trợ. Vì tên trang và API có thể thay đổi, nội dung tập trung vào đầu ra phải có và kiểm tra thực tế.

### Bước 1 — Kiểm kê phạm vi

Ghi lại VPC, CIDR, vSwitch, AZ, route table, ECS/ENI, load balancer, NAT/EIP, kết nối on-premises, dịch vụ managed, SG hiện có, network ACL hiện có. Kiểm tra những rule mặc định, association và route đang được áp dụng.

### Bước 2 — Vẽ sơ đồ luồng và xác định owner

Từ yêu cầu nghiệp vụ, lập **flow matrix**: nguồn, đích, protocol, port, hướng khởi tạo, môi trường, lý do, thời hạn nếu tạm thời và người phê duyệt. Mỗi cổng mở phải trả lời được “ai cần và để làm gì?”.

### Bước 3 — Thiết kế Security Group theo vai trò

Nhóm ECS/ENI theo chức năng: app, db, bastion, worker. Ưu tiên rule hẹp theo nguồn/đích thực sự cần; dùng tham chiếu SG nếu phù hợp với khả năng sản phẩm và yêu cầu. Rà soát cả inbound lẫn outbound và các SG đang đồng thời gắn với tài nguyên.

### Bước 4 — Thiết kế network ACL theo ranh giới

Với mỗi vSwitch cần bảo vệ, xác định ACL liên kết và các luồng phải đi qua. Mô hình hóa **request và response**, nhất là ephemeral port, DNS và health checks. Hiểu thứ tự rule, quy tắc mặc định, hành vi unmatched và điều kiện dịch vụ trước khi áp dụng.

### Bước 5 — Thay đổi từng phạm vi nhỏ

Thực hiện trước trên sandbox hoặc môi trường không ảnh hưởng sản xuất. Lưu phiên bản cấu hình IaC hoặc bản ghi thay đổi, có kế hoạch rollback đã được kiểm tra về khả năng thực hiện. Tránh cập nhật đồng thời nhiều ACL diện rộng và nhiều SG nếu khiến mất khả năng xác định nguyên nhân khi lỗi xảy ra.

### Bước 6 — Kiểm thử hai chiều

Kiểm tra kết nối được phép và kết nối bị cấm, bao gồm chiều phản hồi. Với dịch vụ có trạng thái, thử một **kết nối mới** sau thay đổi vì phiên đã thiết lập có thể cho kết quả khác trong thời gian theo dõi kết nối.

### Bước 7 — Quan sát và rà soát

Dùng nhật ký thay đổi cấu hình, flow logs nếu được cung cấp/cấu hình cho loại tài nguyên, trạng thái health check, metric và log ứng dụng để chẩn đoán. Alibaba Cloud có các dịch vụ quan sát và audit như CloudMonitor, ActionTrail và các khả năng flow logging tùy sản phẩm; mỗi nguồn ghi nhận **loại sự kiện khác nhau**, cần xác định phạm vi, lưu trữ và chi phí trước khi dựa vào chúng.

### Bước 8 — Chốt tài liệu và kiểm tra định kỳ

Cập nhật sơ đồ, flow matrix, rule owner và ngày rà soát. Khi ứng dụng bị loại bỏ, chuyển mạng, đổi port hoặc thay nhà cung cấp kết nối, phải thu hồi/cập nhật các rule không còn cần. Kết hợp quản lý quy tắc mạng với RAM và quy trình đánh giá thay đổi để hạn chế drift.

## 11. Ví dụ mô tả quy tắc dạng khai báo

Mẫu sau chỉ minh họa **dữ liệu thiết kế**, không phải JSON/YAML mà Alibaba Cloud Console hoặc một phiên bản Terraform cụ thể có thể nhập trực tiếp:

~~~yaml
vpc: training-vpc
cidr: 10.40.0.0/16

segments:
  application:
    cidr: 10.40.20.0/24
    purpose: ECS API
    security_group: sg-app
  data:
    cidr: 10.40.30.0/24
    purpose: PostgreSQL on ECS
    security_group: sg-db

allowed_new_connections:
  - id: app-to-db
    initiator: application
    target: data
    protocol: tcp
    destination_port: 5432
    reason: application database queries
    owner: platform-team

deny_by_design:
  - id: internet-to-db
    initiator: internet
    target: data
    protocol: tcp
    destination_port: 5432

verification:
  positive: app-to-db-connect
  negative: internet-to-db-connect
  acl_response_paths_checked: true
~~~

Từ mẫu trên, kỹ sư có thể chuyển thành rule SG, ACL, firewall host và các cấu hình route/endpoint phù hợp. **Deny-by-design** nghĩa là luồng phải bị chặn bằng cơ chế hiệu lực; không khẳng định mọi SG hay ACL đều có cú pháp trực tiếp tên như trên.

### 11.1. Ví dụ lệnh kiểm tra kết nối

Trên Linux ECS được phép truy cập hệ thống kiểm thử:

~~~bash
# Kiểm tra ứng dụng có đang lắng nghe TCP/8080 không
ss -lnt

# Kiểm tra DNS theo địa chỉ/tên phù hợp môi trường
getent hosts db.internal.example

# Thử mở TCP tới database trong môi trường kiểm thử
nc -vz -w 3 10.40.30.15 5432

# Nếu có HTTPS endpoint kiểm thử, xác định phản hồi ứng dụng
curl --connect-timeout 3 -I https://service.example.invalid
~~~

Các địa chỉ/tên miền trong ví dụ là giả định. **Kết nối TCP được mở thành công** chỉ xác nhận đường TCP và service listener ở mức đó; không chứng minh quyền đăng nhập database, quyền truy cập dữ liệu hoặc toàn bộ API đúng. Lệnh **nc** có thể không được cài sẵn; dùng công cụ phù hợp hệ điều hành và quyền truy cập.

Trong thực hành mạng nội bộ, nên thử một ca cho phép và một ca từ chối từ **hai nguồn thử nghiệm khác nhau**; luôn ghi lại thời điểm, địa chỉ nguồn/đích và cổng đã kiểm tra.

## 12. Troubleshooting: kết nối bị timeout, bị từ chối hay chạy sai phạm vi?

Khi một kết nối thất bại, bắt đầu bằng **dữ liệu cụ thể** thay vì mở thêm cổng. Ghi: principal/host phát sinh kết nối, source IP/source port, destination IP/destination port, protocol, thời gian, route và thông báo lỗi.

### 12.1. Các triệu chứng phổ biến

| Triệu chứng | Giả thuyết cần kiểm tra | Bước xác minh |
| --- | --- | --- |
| **Connection timed out** | SG/ACL/route/firewall chặn hoặc response bị chặn | Kiểm tra luồng request **và** response, ACL stateless, route, kiểm tra gói/log nếu có |
| **Connection refused** | Đích có thể trả lời nhưng không có listener phù hợp hoặc firewall chủ động từ chối | Kiểm tra tiến trình, cổng đang nghe, binding IP và firewall host |
| **DNS resolution failed** | Tên không được phân giải hoặc không đến được DNS | Kiểm tra DNS resolver, network path và cấu hình tên |
| **Backend unhealthy** | Health check khác với request người dùng | Kiểm tra nguồn/cổng health check và quyền nhận ở backend |
| **Chỉ một AZ lỗi** | ACL/SG/route/vSwitch khác nhau giữa các AZ | So sánh association, CIDR, rule và đường đi theo AZ |
| **App truy cập DB được nhưng Internet cũng truy cập được DB** | EIP, SG, ACL hoặc exposure quá rộng | Kiểm tra public endpoint, SG inbound và quyền tại database |
| **Kết nối cũ vẫn chạy, kết nối mới lỗi** | State tracking/cấu hình đã đổi | Thử kết nối mới có kiểm soát và đối chiếu thời điểm thay rule |
| **Sau khi siết outbound ứng dụng hỏng ngẫu nhiên** | DNS, NTP, registry, telemetry hoặc API ngoài bị thiếu | Truy vết dependency và thêm đúng luồng cần thiết |

### 12.2. Quy trình khoanh vùng

~~~mermaid
flowchart TD
    Start["Kết nối không đạt kỳ vọng"] --> Listener{"Đích đang nghe đúng IP/cổng?"}
    Listener -->|Không| FixSvc["Kiểm tra app và firewall host"]
    Listener -->|Có| Route{"Có đường đi/route hợp lệ cả hai chiều?"}
    Route -->|Không| FixRoute["Kiểm tra CIDR, next hop, NAT, gateway"]
    Route -->|Có| SG{"SG nguồn và đích cho phép kết nối mới?"}
    SG -->|Không| FixSG["Kiểm tra rule hiệu lực, ENI, SG gắn kèm"]
    SG -->|Có| ACL{"ACL vSwitch cho request và response?"}
    ACL -->|Không| FixACL["Kiểm tra inbound/outbound, ephemeral port, priority"]
    ACL -->|Có| App["Kiểm tra policy dịch vụ, auth, TLS và log"]
~~~

*Sơ đồ là danh sách kiểm tra, không phải thứ tự vật lý của các bộ lọc. Một mạng có thể có nhiều điểm lỗi cùng lúc.*

Nên đối chiếu cặp địa chỉ và cổng thật thay vì chỉ xem ảnh chụp giao diện rule. Ví dụ nếu một backend nhận gói từ IP load balancer, rule chỉ cho phép CIDR của người dùng Internet sẽ không khớp theo giả định ban đầu.

### 12.3. Tại sao thử ping không đủ?

**Ping** dùng ICMP, còn ứng dụng thường dùng TCP hoặc UDP. Một hệ thống có thể từ chối ICMP theo chính sách nhưng vẫn cho phép TCP/443; hoặc ping thành công nhưng dịch vụ TCP/5432 bị chặn. Luôn kiểm thử **đúng protocol/port và chiều kết nối** của nghiệp vụ.

## 13. Những lỗi thiết kế đáng tránh

### 13.1. Mở inbound rộng để “chữa cháy”

Ví dụ cho mọi ECS mở inbound **0.0.0.0/0:22**, **0.0.0.0/0:3389**, **0.0.0.0/0:3306** hoặc **0.0.0.0/0:5432**. Cách này mở vùng tấn công rất lớn, đặc biệt nếu máy có EIP hay public exposure tương ứng. Hãy tìm nguồn thực tế cần kết nối và giới hạn đúng CIDR/SG, kết hợp cơ chế quản trị an toàn.

### 13.2. Dùng một SG cho mọi tầng

Một SG chung cho edge, app và db khiến quyền truy cập khó phân biệt. Ngay cả khi ứng dụng hiện nhỏ, một máy bị xâm nhập có thể kết nối ngang sang hệ thống không liên quan. Tách nhóm theo vai trò; kiểm tra các quy tắc giao tiếp cùng SG và giữa SG.

### 13.3. Cấp quyền với CIDR quá rộng

Cho toàn VPC **10.40.0.0/16** kết nối vào database khi chỉ một vSwitch app cần TCP/5432 làm tăng rủi ro. CIDR trong VPC **không** biểu thị mức độ tin cậy như nhau. Hãy chọn nhóm workload cụ thể hoặc CIDR nguồn hẹp được xác minh.

### 13.4. Quên chiều trả lời của network ACL

Cho inbound DB TCP/5432 nhưng không cho outbound trả về ephemeral port khiến kết nối timeout. Stateful của SG không “lan sang” ACL; mỗi cơ chế có cách đánh giá riêng.

### 13.5. Tin rằng đặt tên subnet là “private” đã đủ

vSwitch tên **private-db** không tự chặn mọi truy cập. Route, endpoint public/EIP, SG, ACL và dịch vụ phải cùng thể hiện mục đích thiết kế.

### 13.6. Bỏ qua vòng đời và kiểm soát thay đổi

Rule mở tạm để debug rồi không đóng, chuyển ứng dụng sang port mới nhưng giữ rule cũ, hoặc copy cấu hình từ staging sang production khiến quyền ngày càng rộng. Quản lý rule như mã nguồn khi thích hợp, gắn owner và thời gian rà soát.

### 13.7. Chỉ kiểm tra kết nối cho phép

Một cấu hình có thể cho app truy cập db thành công **và** vô tình cho edge truy cập db. Cần cả **positive test** và **negative test** để phát hiện quyền thừa.

## 14. Bài thực hành có hướng dẫn

**Bối cảnh:** Nhóm triển khai ứng dụng đặt ở **app ECS 10.40.20.12**, dịch vụ dữ liệu đặt ở **db ECS 10.40.30.15**. Người dùng truy cập API qua lớp edge. Mục tiêu là chỉ cho app kết nối PostgreSQL/TCP 5432; edge hoặc Internet không được kết nối trực tiếp đến db.

**Điều kiện:** Có tài khoản thử nghiệm được phê duyệt, VPC/vSwitch/ECS hoặc môi trường mô phỏng luồng mạng. Không thử mở/đóng truy cập quản trị trên production khi chưa có phương án khôi phục. Nếu chưa có tài nguyên thực, hoàn thành bằng sơ đồ, bảng rule và đánh giá giả định.

### 14.1. Phần A — Vẽ hệ thống

1. Vẽ VPC **10.40.0.0/16**, các vSwitch edge/app/data và route cần thiết.
2. Ghi IP nguồn/đích, protocol/port cho **edge → app TCP/8080** và **app → db TCP/5432**.
3. Xác định các kết nối bị cấm: **Internet → db**, **edge → db**, **app → mọi máy/port không cần thiết**.
4. Chỉ rõ lớp nào kiểm soát tại workload và lớp nào kiểm soát tại vSwitch.

### 14.2. Phần B — Thiết kế Security Group

Ghi bảng rule dự kiến:

| Nhóm | Rule bắt buộc theo nhu cầu | Rule không nên cấp mặc định |
| --- | --- | --- |
| sg-app | Inbound TCP/8080 từ nguồn edge đã xác minh; outbound TCP/5432 tới db | Inbound từ Internet tới mọi port |
| sg-db | Inbound TCP/5432 từ app đã được phép | Inbound TCP/5432 từ 0.0.0.0/0 |
| sg-admin nếu có | Chỉ quản trị từ nguồn tin cậy | SSH/RDP công khai, truy cập không có owner |

Giải thích bằng lời vì sao không cần mở một rule cho **kết nối mới từ db tới app** chỉ để trả lời phiên TCP do app khởi tạo, khi SG đang theo dõi trạng thái.

### 14.3. Phần C — Thiết kế network ACL

Hoàn thành bảng bốn điểm kiểm tra cho **request và response** như mục 8.3. Giả sử app chọn cổng nguồn **51824**. Giải thích:

- Vì sao ACL app cần xét outbound TCP/5432 và inbound TCP/51824?
- Vì sao ACL db cần xét inbound TCP/5432 và outbound TCP/51824?
- Nếu cổng nguồn là **52780**, rule chỉ mở **51824** sẽ dẫn tới điều gì?
- Nếu app cần gọi DNS hoặc health check, flow matrix phải bổ sung thông tin nào?

**Yêu cầu thiết kế:** Giả sử các luồng liên quan thuộc phạm vi network ACL. Khi triển khai, xác minh thực tế về association, hỗ trợ tài nguyên, rule priority và default action trước khi cấu hình.

### 14.4. Phần D — Kiểm thử

| Kịch bản | Kết quả kỳ vọng |
| --- | --- |
| App ECS mở TCP đến DB ECS:5432 | Kết nối thành công nếu route, SG, ACL và DB listener đều hợp lệ |
| Edge ECS mở TCP đến DB ECS:5432 | Bị từ chối hoặc không thiết lập được kết nối theo policy |
| Nguồn ngoài mở TCP trực tiếp đến DB | Không thể truy cập theo thiết kế, không tồn tại đường public không mong muốn |
| App ECS nhận response từ DB | Luồng phản hồi hợp lệ qua ACL |
| Đổi rule ACL để chặn response trong sandbox | Kết nối mới có thể timeout, giúp nhận diện lỗi stateless |
| App ECS gọi dịch vụ DNS/HTTPS cần thiết | Thành công nếu flow matrix đã mô tả đúng dependency |

Dùng dữ liệu thử nghiệm, ghi lại nguồn/đích/port, thời điểm, trạng thái health check và log sẵn có. Sau bài thực hành, khôi phục cấu hình sandbox theo thiết kế được phê duyệt.

### 14.5. Tiêu chí hoàn thành

- Có sơ đồ phân đoạn VPC/vSwitch và sơ đồ luồng.
- Có bảng kết nối được phép và bị cấm theo nhu cầu nghiệp vụ.
- Phân biệt đúng **SG stateful** và **ACL stateless**.
- Có giải thích cho cả chiều request và response, bao gồm cổng tạm phía client.
- Xác định được điểm áp dụng và giới hạn của SG/ACL với ECS, managed services và các đường kết nối phụ thuộc.
- Có kết quả kiểm thử dương tính và âm tính hoặc bảng suy luận đầy đủ khi chỉ thực hành trên giấy.

## 15. Liên hệ với vận hành, mở rộng và chi phí

Cách phân đoạn mạng quyết định khả năng phát triển của ứng dụng trên Alibaba Cloud. Khi scale từ một ECS sang nhiều ECS hoặc nhiều AZ, quy tắc chỉ dựa vào IP từng máy dễ trở nên khó bảo trì; thiết kế nhóm theo chức năng và chính sách theo luồng giúp kiểm soát mở rộng. Khi chuyển một phần workload sang container/serverless hoặc dùng managed RDS, cần kiểm tra lại vị trí gắn SG, hỗ trợ ACL và cơ chế truy cập tương ứng.

Thiết kế an toàn không đồng nghĩa tạo ra nhiều lớp mạng phức tạp nhất có thể. Một số NAT gateway, VPN, load balancer, endpoint hoặc dịch vụ ghi log có chi phí riêng; một rule sai có thể gây timeout, làm health check thất bại hoặc tạo lưu lượng đi đường không mong muốn. Vì vậy, trước mỗi thay đổi, kết hợp **tính đúng của luồng**, **mức độ cô lập**, **khả năng quan sát**, **sẵn sàng ứng cứu**, **mở rộng đa AZ** và **kiểm soát chi phí**.

Khi xem xét một kết nối bất kỳ, hãy lần lượt hỏi: **nguồn và đích là ai, đi qua route nào, Security Group nào áp dụng, network ACL nào áp dụng, chiều phản hồi có hợp lệ, dịch vụ ở đích có sẵn sàng và được phép truy cập hay không?** Trả lời được các câu hỏi đó là nền tảng để thiết kế và vận hành phân đoạn mạng VPC an toàn trên Alibaba Cloud.
