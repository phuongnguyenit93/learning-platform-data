# Gắn vSwitch, Security Group và RAM role cho ECS trên Alibaba Cloud

## 1. Bối cảnh và mục tiêu

Một ứng dụng Spring Boot chạy trên **Elastic Compute Service (ECS)** cần ít nhất ba quyết định quan trọng: đặt máy ảo vào mạng nào, cho phép những kết nối nào và ứng dụng được gọi API Alibaba Cloud với quyền gì. Trên Alibaba Cloud, ba quyết định này thường gắn với:

- **vSwitch:** xác định subnet thuộc VPC và availability zone, nơi giao diện mạng của ECS nhận địa chỉ IP riêng.
- **Security Group:** kiểm soát lưu lượng vào/ra ECS hoặc elastic network interface (ENI) ở tầng mạng.
- **RAM role:** cho ứng dụng trên ECS nhận quyền Alibaba Cloud thông qua credentials tạm thời, tránh nhúng AccessKey dài hạn.

Trong chương **Máy chủ ảo ECS** của module **CLOUD_PROVIDERS_ALIBABA**, đây là kỹ năng nền tảng để đưa ứng dụng lên hạ tầng an toàn, dễ mở rộng, có thể giám sát và kiểm soát chi phí. Nó kết nối trực tiếp với VPC, OSS, cơ sở dữ liệu, container, serverless và các dịch vụ sự kiện.

Sau bài học, người học có thể xác định vSwitch phù hợp trước khi tạo ECS; thiết kế Security Group theo nguyên tắc quyền tối thiểu; tạo, gắn và kiểm chứng instance RAM role; phân biệt lỗi mạng với lỗi phân quyền API; đồng thời xử lý an toàn khi cần đổi các cấu hình của ECS đã chạy.

### 1.1. Ba câu hỏi độc lập

| Câu hỏi | Thành phần | Ví dụ |
| --- | --- | --- |
| ECS nằm ở subnet và zone nào, có IP riêng gì? | VPC + vSwitch + primary ENI | API chạy trong vSwitch ứng dụng, nhận IP 10.20.10.15 |
| Kết nối TCP/UDP đến/từ ECS có được phép? | Security Group, Network ACL và định tuyến | Chỉ cho ALB gọi TCP 8080 vào API |
| Ứng dụng có được phép đọc object từ OSS? | RAM role + permission policy + tài nguyên đích | Cho phép `oss:GetObject` trên một prefix |

**Không thể lấy thành phần này thay cho thành phần khác.** RAM role có quyền đọc OSS không tự tạo đường mạng tới OSS. Security Group cho phép TCP 443 không tự cấp quyền OSS. Đặt ECS vào một vSwitch riêng cũng không có nghĩa mọi lưu lượng trong đó đã được chặn.

## 2. Cách ba thành phần phối hợp trên ECS

~~~mermaid
flowchart LR
    USER["Người dùng HTTPS"] --> LB["Load Balancer"]
    subgraph VPC["Alibaba Cloud VPC - 10.20.0.0/16"]
      subgraph SUBNET["vSwitch ứng dụng - Zone A<br/>10.20.10.0/24"]
        ECS["ECS: Spring Boot<br/>Primary ENI / IP riêng"]
      end
      LB -->|"TCP 8080 được phép"| ECS
      SG["Security Group<br/>Ingress / Egress"] -. "Lọc lưu lượng ENI" .-> ECS
    end
    ECS -->|"Credentials tạm thời"| STS["Instance RAM role / IMDS / STS"]
    ECS -->|"HTTPS, quyền GetObject"| OSS["OSS bucket"]
    STS -. "IAM authorization" .-> OSS
    MON["CloudMonitor / ActionTrail / Logs"] -. "Quan sát" .-> ECS
~~~

*Sơ đồ là mô hình logic. Hướng truy cập mạng tới OSS, cách cân bằng tải và khả năng sử dụng endpoint riêng tùy region, cấu hình VPC và dịch vụ; các kết nối thực tế phải được kiểm thử.*

Hãy phân biệt hai con đường:

1. **Data plane:** request HTTPS đi từ người dùng đến load balancer, tiếp tục qua địa chỉ IP riêng của ECS. VPC, route table, security group và chính sách subnet quyết định khả năng kết nối.
2. **Control plane / cloud API:** ứng dụng cần gọi OSS hoặc API Alibaba Cloud khác. IAM/RAM kiểm tra principal, action và resource; nếu dùng instance RAM role, ứng dụng lấy credentials ngắn hạn qua cơ chế ECS cung cấp.

Chúng cùng cần thiết nhưng vận hành ở những tầng khác nhau.

## 3. Gắn vSwitch: đặt ECS vào đúng mạng và zone

### 3.1. VPC, vSwitch, zone và ENI

**VPC (Virtual Private Cloud)** là mạng ảo có không gian địa chỉ, định tuyến và các chính sách riêng. **vSwitch** là subnet thuộc một VPC và một availability zone. Khi tạo ECS loại VPC, người quản trị chọn region, zone (trực tiếp hoặc thông qua lựa chọn tạo máy) và vSwitch tương thích.

ECS có **primary ENI** gắn với mạng chính. ENI nhận địa chỉ IP riêng nằm trong CIDR của vSwitch, cùng các cấu hình mạng hỗ trợ. Địa chỉ IP riêng là cách các tài nguyên trong phạm vi có kết nối phù hợp liên lạc với ECS.

| Khái niệm | Phạm vi | Quyết định chính |
| --- | --- | --- |
| Region | Vùng địa lý | Vị trí tổng thể của ECS, giới hạn sản phẩm/giá và ràng buộc dữ liệu |
| Availability zone | Miền khả dụng trong region | Vị trí của instance; liên quan HA và vị trí vSwitch |
| VPC | Mạng ảo theo region | CIDR, route table, kết nối với mạng khác |
| vSwitch | Subnet trong một zone | Dải IP dành cho ENI của ECS |
| Primary ENI | Giao diện mạng chính của ECS | IP riêng, mạng và các Security Group gắn tương ứng |
| Secondary ENI (nếu hỗ trợ) | Giao diện mạng bổ sung | Tách luồng theo ứng dụng, vùng bảo mật, IP và Security Group |
| Security Group | Kiểm soát kết nối theo ENI/ECS | Lọc traffic vào/ra, không thay thế VPC/vSwitch |

Một **vSwitch không phải là một Security Group**: cùng một vSwitch có thể chứa nhiều ECS thuộc những Security Group khác nhau. Ngược lại, Security Group trong VPC có thể áp dụng cho nhiều ECS thuộc những vSwitch khác nhau của cùng VPC, khi cấu hình cho phép.

### 3.2. Quy hoạch CIDR và IP

Ví dụ mô hình hạ tầng học tập:

| Thành phần | CIDR minh họa | Vùng / mục đích |
| --- | --- | --- |
| VPC `vpc-learning-prod` | 10.20.0.0/16 | Mạng production |
| `vsw-app-a` | 10.20.10.0/24 | Zone A, ECS ứng dụng |
| `vsw-app-b` | 10.20.20.0/24 | Zone B, ECS ứng dụng |
| `vsw-data-a` | 10.20.30.0/24 | Zone A, hạ tầng dữ liệu hoặc kết nối tương ứng |
| `vsw-data-b` | 10.20.40.0/24 | Zone B, hạ tầng dữ liệu hoặc kết nối tương ứng |

Các dải chỉ là ví dụ và phải được điều chỉnh theo VPC hiện có. Khi chọn CIDR cần:

- Bảo đảm subnet nằm trong không gian VPC và **không chồng lấn** với vSwitch khác.
- Dự trù đủ địa chỉ IP cho **ECS, secondary ENI, khả năng mở rộng và các IP dành riêng của nền tảng**; không giả định toàn bộ số IP của `/24` đều cấp được cho ECS.
- Chú ý mạng on-premises, VPC khác, CEN, VPN và địa chỉ mạng container để tránh xung đột khi mở rộng.
- Chọn zone có instance type, disk, load balancer và dịch vụ liên quan đáp ứng yêu cầu.
- Phân bố ứng dụng qua hai zone khi có mục tiêu chịu lỗi mức zone, đồng thời thiết kế load balancer/backend và cơ sở dữ liệu phù hợp.

**Không có khái niệm “vSwitch public” tuyệt đối chỉ nhờ tên gọi.** Một ECS trong vSwitch có thể có hoặc không có public IP/EIP và đường đi Internet tùy cấu hình network/route/NAT. Không nên suy luận chỉ từ tên `vsw-public` hay `vsw-private`.

### 3.3. Chọn vSwitch lúc tạo ECS

Trong ECS console, quy trình điển hình:

1. Chọn **region**, loại ECS, image và cấu hình disk.
2. Ở phần **Network and Security Group**, chọn VPC dự kiến.
3. Chọn **zone và vSwitch** tương thích, kiểm tra CIDR và IP còn đủ.
4. Chọn Security Group trong cùng VPC, hoặc tạo mới theo thiết kế.
5. Cân nhắc không cấp public IP trực tiếp cho ECS ứng dụng nội bộ; dùng load balancer, NAT, đường quản trị phù hợp khi cần.
6. Chọn **instance RAM role** theo nhu cầu ứng dụng ở phần Advanced Options / Instance Settings nếu tính năng hiển thị.
7. Hoàn tất cấu hình, tạo máy và kiểm tra lại IP riêng, vSwitch ID, SG và role trên trang chi tiết.

Đường dẫn console có thể thay đổi theo giao diện; tên các đối tượng, region/zone, tài khoản và quyền cần đối chiếu tại thời điểm thao tác. Không dùng tài khoản Alibaba Cloud chính để vận hành thường ngày.

### 3.4. Thay vSwitch của ECS đã tồn tại

Đây là thay đổi có rủi ro về mạng. Theo tài liệu Alibaba Cloud cập nhật năm 2026, có cơ chế **chuyển primary ENI sang vSwitch khác trong cùng VPC và cùng zone** khi các điều kiện instance được đáp ứng. Điều này **yêu cầu dừng ECS** và có thể đổi private IP.

Quy trình ở mức vận hành:

1. Ghi nhận instance ID, zone, VPC, vSwitch cũ, primary private IP, EIP/public IP, SG, route phụ thuộc và DNS.
2. Kiểm tra điều kiện hỗ trợ cho kiểu ECS/image/trạng thái hiện có; xác nhận vSwitch đích **cùng VPC, cùng zone** và còn IP.
3. Chuẩn bị phương án backup/snapshot, cửa sổ bảo trì, health check và rollback.
4. Dừng ứng dụng có kiểm soát, **stop ECS** theo yêu cầu công cụ.
5. Thực hiện **Change vSwitch** hoặc API tương ứng; chọn vSwitch đích và IP mới nếu cần.
6. Khởi động lại ECS; kiểm tra IP riêng, default gateway, route, SG, DNS, load balancer targets và đường kết nối tới database.
7. Cập nhật những hệ thống phụ thuộc IP cũ: allowlist, cấu hình ứng dụng, DNS nội bộ, giám sát, firewall và script.
8. Chạy kiểm thử end-to-end; chỉ hoàn thành khi đã xác nhận các dependency.

Nếu máy dùng **static IP cấu hình thủ công bên trong OS**, network settings có thể không còn đúng sau khi chuyển subnet. Không mặc định đổi vSwitch là thao tác trực tuyến không gián đoạn.

**Chuyển sang zone khác hoặc region khác** là bài toán di chuyển/khôi phục ECS và dữ liệu với điều kiện riêng; không thể coi là một thao tác đổi vSwitch đơn giản. Nếu phải đổi VPC, quy trình khác còn có nhiều giới hạn hơn và cũng yêu cầu dừng máy trong những trường hợp được hỗ trợ.

## 4. Gắn Security Group: kiểm soát traffic của ECS

### 4.1. Security Group hoạt động ra sao?

**Security Group** là tường lửa ảo kiểm soát các kết nối **inbound** và **outbound** của ECS/ENI, gồm lưu lượng nội bộ VPC và lưu lượng có đường đi công cộng. Một rule thường xác định:

- **Direction:** Inbound hoặc Outbound.
- **Protocol:** TCP, UDP, ICMP hoặc kiểu được dịch vụ hỗ trợ.
- **Port range:** ví dụ TCP 443 hoặc TCP 8080.
- **Source / Destination:** CIDR hoặc đối tượng được hỗ trợ.
- **Action:** Allow hoặc Deny.
- **Priority:** thứ tự ưu tiên khi đánh giá rule, tùy loại SG.

Security Group là cơ chế **stateful**: khi một flow được cho phép, lưu lượng phản hồi thuộc phiên đó thường được chấp nhận mà không phải tự viết rule ngược cho từng gói. Nó khác **Network ACL** ở cấp vSwitch, vốn là cơ chế **stateless** và cần xét chiều đi, chiều về độc lập.

| Đặc điểm | Security Group | Network ACL |
| --- | --- | --- |
| Điểm áp dụng | ECS/ENI | vSwitch được gắn NACL |
| Trạng thái kết nối | Stateful | Stateless |
| Mục đích | Quyền mạng theo vai trò workload | Bộ lọc subnet chung |
| Phản hồi trên phiên hợp lệ | Được xử lý theo trạng thái phiên | Cần rule phù hợp ở chiều phản hồi |
| Thay thế RAM policy? | Không | Không |

**Security Group không thay thế firewall trong OS, khả năng xác thực của ứng dụng, TLS hoặc policy quản lý dữ liệu.**

### 4.2. Basic và Enterprise Security Group

Alibaba Cloud có **Basic Security Group** và **Enterprise Security Group** với các quy tắc mặc định/khả năng khác nhau. Khi thiết kế phải xác nhận loại đang sử dụng:

- Basic SG có chính sách liên lạc nội bộ cùng group và một số rule mặc định thuận tiện; nếu để nguyên, quyền có thể rộng hơn mong đợi.
- Enterprise SG thiên về cô lập chặt hơn và có quy tắc mặc định khác; không giả định mọi kết nối outbound đều được phép.
- Khi gắn nhiều Security Group vào cùng resource/ENI, các group phải **tương thích về loại**; không thể trộn Basic và Enterprise tùy ý.
- Hành vi đánh giá nhiều rule và Deny/Allow phải theo ưu tiên chính thức; **đừng cộng các Allow bằng trực giác rồi bỏ qua Deny**.
- Số SG có thể gắn cho một ENI, số rule và các quota thay đổi theo giới hạn sản phẩm. Kiểm tra **Quota Center** trước khi thiết kế lớn.

Một ECS phải có **ít nhất một Security Group**; không thể tạo một ECS hoàn toàn không thuộc SG để “thử cho nhanh”.

### 4.3. Thiết kế nhóm cho hệ thống học tập

Giả sử một dịch vụ Java/Spring Boot sử dụng HTTP nội bộ **8080** sau một load balancer, database là RDS và tài liệu đặt ở OSS.

| SG / thành phần | Inbound cần thiết | Outbound cần thiết | Ý nghĩa |
| --- | --- | --- | --- |
| SG cho ALB/LB nếu mô hình hỗ trợ liên kết SG | HTTPS 443 từ client được phép | Gọi backend TCP 8080 | Điểm vào ứng dụng |
| `sg-learning-app` của ECS | TCP 8080 từ nguồn LB được xác định | HTTPS 443 tới endpoint OSS/API, TCP DB tới RDS nếu cần | Không mở trực tiếp 8080 cho Internet |
| SG quản trị/bastion nếu có | SSH 22 chỉ từ nguồn quản trị phù hợp | SSH tới ECS trong phạm vi được cho phép | Tách đường quản trị |
| RDS | Áp dụng **IP whitelist/kiểm soát truy cập RDS** phù hợp | Theo sản phẩm | RDS không nhất thiết được quản lý như ECS SG |

**Điểm kỹ thuật:** cách xác định “nguồn LB” phụ thuộc sản phẩm load balancer, mode và thiết kế network. Với Basic SG, có thể sử dụng rule tham chiếu SG nếu trường hợp được hỗ trợ; một số loại Enterprise SG không hỗ trợ SG làm authorization object. Khi dùng CIDR, phải xác định **đúng địa chỉ nguồn thực sự** của traffic tới ECS, không mặc định luôn là IP người dùng cuối hay của load balancer.

### 4.4. Ví dụ rule network tối thiểu

Giả sử application node phải nhận TCP 8080 chỉ từ subnet chứa các địa chỉ nguồn LB phù hợp, có CIDR **10.20.1.0/24** (minh họa). Quy tắc logic:

~~~text
SG sg-learning-app
  INBOUND:
    ALLOW TCP 8080 from 10.20.1.0/24    # Chỉ khi đây là CIDR nguồn LB thực tế
    ALLOW TCP 22   from 10.20.99.10/32  # Chỉ khi quản trị SSH thực sự cần
  OUTBOUND:
    ALLOW TCP 443  to OSS/service endpoint cần thiết
    ALLOW TCP 3306 to RDS private address (nếu ứng dụng dùng MySQL)
  DEFAULT / OTHER:
    Deny or baseline as configured by SG type; verify explicitly
~~~

Đây là **bảng ý định chính sách**, không phải cú pháp CLI hay JSON rule có thể gửi thẳng lên Alibaba Cloud. Port 3306 chỉ là ví dụ MySQL; giao thức database thực tế có thể khác.

Cẩn trọng với inbound `0.0.0.0/0` cho SSH 22, RDP 3389, Redis 6379 hoặc database. Nếu web API phải public, thường đặt ALB hoặc điểm vào phù hợp ở phía trước; cân nhắc TLS, WAF và rate limit theo mức rủi ro.

### 4.5. Gắn Security Group trong console

**Lúc tạo ECS:** chọn SG có sẵn cùng VPC hoặc tạo mới ở mục **Network and Security Group**. Đánh giá các rule được console đề xuất trước khi xác nhận; các “quick enable ports” có thể rộng hơn nhu cầu.

**Với ECS đã tạo:**

1. Mở **ECS → Instances**, chọn đúng region/resource group và instance.
2. Xem phần Security Groups/Networking của instance hoặc trang quản trị SG.
3. Chọn thêm SG hoặc thay đổi danh sách SG phù hợp với VPC và giới hạn.
4. Xác nhận **đường quản trị** vẫn hoạt động trước khi bỏ SG cũ.
5. Thử request hợp lệ và request không được phép; kiểm tra log/network reachability.
6. Ghi lại thay đổi để có thể audit và rollback.

Khi thay SG trên instance đang phục vụ, thứ tự an toàn thường là **thêm group mới, kiểm thử, sau đó gỡ group cũ**, nếu điều kiện cho phép. Thay SG/rule có thể làm gián đoạn phiên và đường quản trị; cần đánh giá trước.

### 4.6. Đường đi của lưu lượng phải được thiết kế ngoài SG

Giả sử ECS được phép outbound TCP 443 tới OSS nhưng không có endpoint riêng, NAT/EIP hoặc đường mạng phù hợp. Kết nối vẫn thất bại. Để truy cập dịch vụ cần đồng thời:

- **Route** đến đích (trong VPC, qua NAT, private endpoint hoặc cơ chế mạng được hỗ trợ).
- **Security Group/NACL** không chặn flow.
- **DNS** phân giải endpoint thành địa chỉ đúng với đường mạng.
- **TLS** và protocol tương thích.
- **RAM policy** và policy tài nguyên cấp quyền với API OSS.

Ngược lại, instance có EIP không có nghĩa mọi port public đều mở; security group và firewall trong OS vẫn quyết định kết nối.

## 5. Gắn RAM role: cấp quyền cho ứng dụng ECS

### 5.1. RAM role không phải Security Group

**Resource Access Management (RAM)** quản lý danh tính và quyền của các lời gọi Alibaba Cloud API. Với ECS, **instance RAM role** giúp chương trình chạy bên trong máy lấy **Security Token Service (STS) credentials tạm thời** qua **Instance Metadata Service (IMDS)**.

Thay vì lưu AccessKey ID/Secret dài hạn trong `application.yml`, file môi trường hoặc Git, ứng dụng dùng credential provider của Alibaba Cloud SDK để lấy credentials từ role đã gắn. Credentials được làm mới theo thời hạn bởi provider phù hợp.

| Khái niệm | Vai trò |
| --- | --- |
| **Trust policy** của role | Quy định principal dịch vụ nào được phép assume role; với instance RAM role dành cho ECS là dịch vụ ECS được tin cậy |
| **Permission policy** của role | Cho phép/không cho phép hành động đối với tài nguyên Alibaba Cloud, chẳng hạn OSS GetObject |
| **Attach role to ECS** | Liên kết role với instance để workload trên ECS có thể sử dụng credentials |
| **IMDS** | Cấp dữ liệu metadata/credentials của instance theo cơ chế bảo vệ được hỗ trợ |
| **STS credentials** | AccessKey ID/Secret tạm thời và Security Token có thời hạn |
| **SDK credential provider** | Tự yêu cầu/làm mới credentials, tránh hard-code khóa vào mã |

Một ECS chỉ có thể gắn **một instance RAM role** tại một thời điểm theo tài liệu hiện hành. Nếu có nhiều nhu cầu API, thiết kế permission policy phù hợp trên role đó; nếu nhiều workload cần mức quyền rất khác nhau, nên cân nhắc tách instance hoặc dùng cơ chế định danh workload chuyên biệt phù hợp với nền tảng.

### 5.2. Trust policy cho ECS

Role tin cậy Alibaba Cloud service **ECS** có thể dùng trust policy kiểu sau:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": ["ecs.aliyuncs.com"]
      },
      "Action": ["sts:AssumeRole"]
    }
  ]
}
~~~

Đây là **chính sách tin cậy**. Nó trả lời **ai được assume role**, chứ không cấp quyền đọc OSS. Để service thực hiện hành động trên OSS, phải gắn permission policy riêng cho role.

### 5.3. Permission policy: chỉ đọc một prefix OSS

Ví dụ bucket OSS riêng tư `learning-files-prod` chứa bài giảng công khai cho backend trong prefix `lessons/`. Role của ứng dụng chỉ cần lấy object:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:GetObject"],
      "Resource": [
        "acs:oss:*:*:learning-files-prod/lessons/*"
      ]
    }
  ]
}
~~~

Với policy này, role **không tự có** quyền xóa object, ghi object hoặc quản lý bucket. Nếu ứng dụng cần `ListObjects` hoặc hành động khác, phải xác định API cụ thể và mở thêm đúng quyền/tài nguyên. Khi triển khai thật, cần đối chiếu ARN bucket/prefix, bucket policy, mã hóa KMS và các điều kiện liên quan.

**Ví dụ này không cấp quyền truy cập vào URL cho người học ở tầng nghiệp vụ.** Spring Boot vẫn phải kiểm tra học viên có quyền đối với tài liệu trước khi trả file hoặc cấp link được bảo vệ.

### 5.4. Quy trình tạo và gắn instance RAM role

**Bước 1 — Tạo role.** Vào **RAM console → Identities → Roles → Create Role**. Chọn trusted principal là **Alibaba Cloud Service**, chọn **ECS** và đặt tên dễ nhận diện, ví dụ `LearningApiEcsRole`.

**Bước 2 — Gắn policy.** Tạo custom policy đọc OSS theo prefix, gắn vào role. Tránh dùng policy `AdministratorAccess` hoặc `AliyunOSSFullAccess` khi chỉ cần `GetObject`.

**Bước 3 — Phân quyền người thao tác.** Quản trị viên gắn role vào ECS cần có quyền ECS phù hợp (chẳng hạn `ecs:AttachInstanceRamRole`) và quyền **`ram:PassRole`** khi áp dụng. Quyền tạo/sửa role/policy cũng phải được kiểm soát riêng; không cấp wildcard nếu không có nhu cầu.

**Bước 4 — Gắn role vào ECS.** Trong ECS console, chọn instance → **Instance Settings → Attach/Detach RAM Role**, chọn role và xác nhận. Nếu tạo ECS mới, có thể chọn instance RAM role ở phần cấu hình nâng cao.

**Bước 5 — Xác minh.** Kiểm tra ECS details hiển thị role đúng. Trong ECS, dùng SDK/CLI phù hợp để xác minh chương trình nhận credentials tạm thời và gọi được `oss:GetObject` với object đã được cấp quyền.

**Bước 6 — Thử từ chối.** Dùng API đọc object ngoài prefix hoặc thử một thao tác không được cấp quyền trong môi trường test. Kết quả mong đợi là AccessDenied. Không sử dụng tài nguyên thật của học viên để thử xóa object.

**Bước 7 — Theo dõi và rà soát.** Kiểm tra ActionTrail/API audit, ứng dụng log mã lỗi/request ID, metadata access và quyền role định kỳ.

### 5.5. Security hardening mode của instance metadata

Mặc dù IMDS cung cấp temporary credentials, **SSRF** hoặc lỗi ứng dụng có thể khiến attacker truy cập metadata từ môi trường ECS. Alibaba Cloud hỗ trợ **Security Hardening Mode** cho IMDS, yêu cầu metadata token trước khi đọc thông tin nhạy cảm.

Với ECS mới, chọn **Metadata Access Mode → Security Hardening Mode** khi image và runtime hỗ trợ. Với ECS đang chạy, cần xác nhận SDK/agent/cloud-init tương thích trước khi thay đổi mode; một số script cũ dùng metadata không token có thể bị lỗi sau khi chuyển.

Khi gọi API, ưu tiên **credential provider hỗ trợ chế độ metadata tăng cường**. Không tự động dump response metadata ra stdout hoặc log. STS credentials vẫn chứa bí mật có khả năng sử dụng cho đến khi hết hạn; cần bảo vệ, không đưa lên dashboard hay ticket.

### 5.6. Java/Spring Boot dùng credentials của ECS role

Trong tài liệu Alibaba Cloud SDK Java, **Credentials library** có kiểu `ecs_ram_role` để nhận credentials từ IMDS. Ví dụ rút gọn phần cấu hình provider:

~~~java
import com.aliyun.credentials.Client;
import com.aliyun.credentials.models.Config;

// Minh họa cấu hình credentials; yêu cầu phiên bản thư viện có hỗ trợ
// chế độ metadata được chọn và API SDK đích phải nhận provider phù hợp.
Config credentialsConfig = new Config();
credentialsConfig.setType("ecs_ram_role");
credentialsConfig.setRoleName("LearningApiEcsRole");
credentialsConfig.setDisableIMDSv1(true);

Client credentialsClient = new Client(credentialsConfig);

// Truyền provider/credentialsClient qua adapter được SDK OSS/OpenAPI
// đang dùng hỗ trợ. Không gọi getAccessKeySecret() để ghi ra log.
~~~

Đây là đoạn **minh họa cách tạo credentials client**, chưa phải chương trình tải OSS có thể biên dịch/triển khai độc lập. Dependency, version và cách kết nối credentials provider với OSS SDK có thể khác giữa thế hệ SDK. Tham khảo tài liệu chính thức và tích hợp provider phù hợp phiên bản thực tế.

Với **Alibaba Cloud CLI** chạy trên ECS, một cách cấu hình role thay AccessKey dài hạn (theo phiên bản CLI hỗ trợ) là:

~~~bash
# Thực hiện bên trong ECS đã gắn RAM role và đã cài CLI phù hợp.
aliyun configure --profile learning-ecs-role --mode EcsRamRole

# Chọn profile khi sử dụng API đọc được cấp quyền.
# Không đưa AccessKey hoặc STS token vào dòng lệnh hay nhật ký.
~~~

Không chạy cơ chế `EcsRamRole` trên laptop không có metadata ECS rồi kết luận role lỗi. Máy cục bộ cần một cơ chế đăng nhập phát triển phù hợp, ví dụ SSO/STS theo chính sách tổ chức.

### 5.7. Không nhầm role cho workload với role cho người quản trị

Role gắn ECS được dùng cho **ứng dụng chạy trong ECS gọi Alibaba Cloud API**. Việc một kỹ sư được phép truy cập console, tạo ECS, sửa SG hoặc SSH vào máy là **một cơ chế danh tính/quyền riêng**. Cấp role cho ECS không tự cấp quyền console cho kỹ sư, cũng không tự mở SSH vào máy.

## 6. Thực hành tổng hợp: triển khai API Spring Boot có OSS

### 6.1. Đề bài

Nhóm xây dựng API phục vụ nội dung học tập:

- Application chạy trên hai ECS ở **Zone A** và **Zone B** của cùng region.
- Người dùng truy cập HTTPS qua load balancer; backend dùng TCP 8080.
- API cần đọc các file trong **OSS prefix `lessons/`** và kết nối cơ sở dữ liệu quản lý ở địa chỉ riêng.
- ECS không được mở SSH, RDP hoặc cổng Spring Boot trực tiếp cho toàn Internet.
- Ứng dụng dùng **RAM role** thay AccessKey lưu trong file.
- Có giám sát kết nối, quyền và tài nguyên để kiểm soát chi phí khi mở rộng.

### 6.2. Sơ đồ mục tiêu

~~~mermaid
flowchart TB
    USER["Học viên"] -->|"HTTPS 443"| ALB["ALB / Entry HTTPS"]
    subgraph VPC["VPC 10.20.0.0/16"]
      subgraph A["Zone A / vsw-app-a 10.20.10.0/24"]
        ECS1["ECS app-a<br/>SG sg-learning-app"]
      end
      subgraph B["Zone B / vsw-app-b 10.20.20.0/24"]
        ECS2["ECS app-b<br/>SG sg-learning-app"]
      end
      ALB -->|"HTTP 8080, nguồn được phép"| ECS1
      ALB -->|"HTTP 8080, nguồn được phép"| ECS2
      ECS1 -->|"Private DB traffic"| DB[("RDS private address")]
      ECS2 -->|"Private DB traffic"| DB
    end
    ECS1 -->|"HTTPS / SDK"| OSS[("OSS lessons/*")]
    ECS2 -->|"HTTPS / SDK"| OSS
    ROLE["RAM role: LearningApiEcsRole<br/>oss:GetObject lessons/*"] -. "Gắn vào từng ECS" .-> ECS1
    ROLE -. "Gắn vào từng ECS" .-> ECS2
    AUDIT["Monitoring / audit"] -.-> ECS1
    AUDIT -.-> ECS2
~~~

**Hai ECS dùng cùng role** chỉ hợp lý khi chúng thực hiện cùng loại công việc và cần cùng tập quyền. Nếu một ECS chỉ phục vụ web còn ECS khác xử lý dữ liệu nhạy cảm, cân nhắc dùng role riêng và tách workload/instance theo ranh giới bảo mật.

### 6.3. Bảng cấu hình mẫu

| Thuộc tính | Giá trị ví dụ | Kiểm tra |
| --- | --- | --- |
| Region | Một region phù hợp người dùng và dịch vụ | ECS/OSS/RDS hỗ trợ đúng region |
| VPC | `10.20.0.0/16` | Không xung đột với mạng kết nối khác |
| ECS A | Zone A, `vsw-app-a` | Nhận IP `10.20.10.x` |
| ECS B | Zone B, `vsw-app-b` | Nhận IP `10.20.20.x` |
| ECS SG | `sg-learning-app` | Cùng VPC, rule không phơi cổng quản trị |
| Inbound API | TCP 8080 từ nguồn LB phù hợp | Không mở 0.0.0.0/0 |
| Outbound OSS | TCP 443 tới endpoint hợp lệ | Có đường mạng, DNS và quyền RAM |
| Outbound DB | Port DB chỉ tới private endpoint | RDS whitelist và TLS khi cần |
| RAM role | `LearningApiEcsRole` | Trust ECS và policy GetObject |
| Metadata mode | Security Hardening Mode khi tương thích | SDK nhận token/credentials |
| Observability | CloudMonitor, application logs, ActionTrail | Theo dõi latency, lỗi và thay đổi policy |

Tất cả tên tài nguyên, địa chỉ và mục tiêu chỉ là **dữ liệu thực hành**, không phải tài nguyên hiện có.

### 6.4. Thực hiện từng bước

**Bước 1 — Tạo hoặc chọn VPC/vSwitch.** Tạo VPC theo CIDR dự kiến nếu chưa có. Tạo `vsw-app-a`, `vsw-app-b` ở hai zone có đủ IP và dịch vụ liên quan.

**Bước 2 — Tạo Security Group.** Tạo SG cùng VPC, gắn nhãn owner/environment. Thêm inbound TCP 8080 từ địa chỉ nguồn LB thực tế và outbound cần thiết. Nếu phải có SSH, cho từ Bastion/VPN/Workbench theo mô hình được cấp phép, không từ toàn Internet.

**Bước 3 — Tạo RAM role.** RAM console tạo role tin cậy ECS; gắn custom policy chỉ cho phép đọc prefix OSS cần thiết. Người triển khai có quyền `ram:PassRole` tương ứng.

**Bước 4 — Tạo hai ECS.** Chọn vSwitch đúng zone, Security Group đúng VPC và gắn role. Bật chế độ bảo vệ metadata khi tương thích. Chọn image, CPU/RAM và disk theo tải; không cần EIP nếu máy chỉ phục vụ traffic qua đường nội bộ và có đường cần thiết cho update/OSS.

**Bước 5 — Triển khai Spring Boot.** Chạy service trên `0.0.0.0:8080` hoặc interface phù hợp, nhưng chỉ sau SG/OS firewall và đường LB được thiết kế. Cấu hình readiness/health endpoint chỉ cho các nguồn kiểm tra đã cấp quyền. Không nhúng Alibaba Cloud AccessKey vào `application.yml`.

**Bước 6 — Kết nối database/OSS.** Dùng private endpoint RDS và whitelist tương ứng; với OSS dùng SDK và credential provider của RAM role. Nếu không có EIP, bảo đảm đường mạng tới các endpoint cần dùng (ví dụ network route, NAT hoặc endpoint riêng phù hợp).

**Bước 7 — Đăng ký ECS vào load balancer.** Chọn server group, backend port và health check. Đo đường request qua LB ở cả hai zone, bật HTTPS ở điểm kết thúc TLS thích hợp.

**Bước 8 — Xác minh được phép/bị từ chối.** Kiểm tra request hợp lệ tới ECS từ LB, thử truy cập backend từ nguồn không có quyền, thử OSS GetObject đúng prefix và một hành động OSS ngoài phạm vi.

**Bước 9 — Quan sát và kiểm soát chi phí.** Thu chỉ số ECS CPU/memory/disk/network, log Spring Boot, LB 4xx/5xx/health, audit thay SG/role, đồng thời rà soát hóa đơn ECS/disk/EIP/NAT/data transfer/monitoring.

### 6.5. Ví dụ kiểm tra từ một ECS kiểm thử

Khi có một **máy kiểm thử được cấp quyền trong VPC** và service đã chạy:

~~~bash
# Dùng IP riêng của ECS backend đúng với môi trường bài thực hành.
# Test này chỉ thích hợp từ nguồn đã được SG cho phép.
curl --fail --silent --show-error --connect-timeout 3 --max-time 10 \
  http://10.20.10.15:8080/actuator/health/readiness

# Kiểm tra phân giải DNS của endpoint cần truy cập.
# Tên sau là ví dụ; thay bằng endpoint thật được cấp.
nslookup oss-endpoint.example.com
~~~

**Lưu ý:** Endpoint `/actuator/health/readiness` cần được bật và giới hạn quyền truy cập trong Spring Boot. Một kết quả 200 chứng minh ứng dụng có phản hồi từ đường kiểm thử, không chứng minh mọi lớp bảo mật đã đúng.

Từ một ECS **không được SG cho phép**, kiểm tra cùng cổng trong môi trường thử nghiệm. Không dùng lỗi timeout riêng lẻ để kết luận SG là nguyên nhân, vì route, NACL, OS firewall hoặc service chưa chạy có thể tạo triệu chứng tương tự.

## 7. Kiểm thử quyền và kết nối có hệ thống

### 7.1. Ma trận kiểm thử

| Tình huống | Điều kiện | Kết quả kỳ vọng | Lớp xác minh |
| --- | --- | --- | --- |
| Client gọi API qua LB | HTTPS 443, token hợp lệ | Thành công | TLS, LB, app |
| LB gọi ECS app-a/app-b | Port 8080 từ nguồn LB đúng | Backend healthy | SG, OS, app |
| Máy lạ gọi trực tiếp backend | Nguồn ngoài phạm vi SG | Bị chặn | SG/NACL/OS |
| ECS đọc OSS `lessons/chapter-01.pdf` | Role và policy đúng | Thành công | Network + RAM + OSS |
| ECS đọc OSS ngoài prefix | Role chỉ có policy ví dụ | AccessDenied | RAM/resource policy |
| ECS thử xóa object | Role không có DeleteObject | AccessDenied | RAM |
| ECS kết nối RDS private | Route, SG egress, RDS whitelist đúng | Thành công | Network + DB |
| ECS không có route tới OSS | Role vẫn có GetObject | Network timeout/unreachable | Network |
| Role không gắn hoặc provider không nhận token | Đường mạng vẫn bình thường | Lỗi credentials/authentication | IMDS/STS |
| Thay vSwitch khi stopped | IP riêng có thể thay đổi | Sau khởi động kiểm tra lại kết nối | Network/config |
| Gỡ SG cũ nhưng không giữ đường quản trị | SSH/health có thể mất | Phải có rollback/recovery | Vận hành |

Mỗi bài kiểm thử cần ghi **nguồn, đích, port, protocol, thời điểm, tài nguyên, action và kết quả**. Với phép thử API, không ghi token hoặc AccessKey Secret vào log.

### 7.2. Tách lỗi theo tầng

**Triệu chứng: HTTP request đến Spring Boot timeout.**

Kiểm tra theo thứ tự: instance Running, địa chỉ private IP đúng, ứng dụng đang listen port 8080, health check, route, security group ingress/egress, NACL và firewall trong hệ điều hành, cuối cùng load balancer target health.

**Triệu chứng: Spring Boot gọi OSS trả `AccessDenied`.**

Đường mạng có thể thông. Kiểm tra role được gắn chưa, SDK đang dùng principal nào, policy `oss:GetObject` có đúng resource, bucket policy và điều kiện khác không. Đừng cấp quyền admin chỉ để thử sửa lỗi.

**Triệu chứng: SDK báo thiếu credentials.**

Kiểm tra instance role, metadata access mode, Credentials library/SDK tương thích IMDS hardening, biến môi trường hoặc cấu hình khác có đang ưu tiên AccessKey cũ không. Không in STS token trong log để “debug”.

**Triệu chứng: RDS kết nối không được.**

Kiểm tra private endpoint, port, DNS, SG outbound, NACL, RDS whitelist và tình trạng DB. **RAM role cho OSS không mở cổng DB.**

### 7.3. Dùng công cụ kiểm tra đường mạng

Nếu Alibaba Cloud **Network Intelligence Service (NIS) Reachability Analyzer** được hỗ trợ trong cấu hình, có thể phân tích route, SG và NACL để tìm thành phần chặn. Đây là công cụ phân tích cấu hình, **không phải phép đo data plane**. Vẫn cần gửi request TCP/HTTPS thực tế và xem service logs.

Với CloudMonitor, ứng dụng Java có thể ghi p95/p99 HTTP latency, error rate, CPU, disk, network throughput và số lần truy cập OSS thất bại. Dùng ActionTrail để theo dõi các thay đổi quyền SG, role và những thao tác quản trị được hỗ trợ.

## 8. Thay đổi cấu hình trên ECS đã chạy và rollback

### 8.1. Bảng mức độ thay đổi

| Thao tác | Thay đổi gì? | Mức ảnh hưởng cần dự tính |
| --- | --- | --- |
| Thêm/sửa rule Security Group | Quyền traffic vào/ra | Có hiệu lực trên đường mạng; có thể làm mất kết nối nếu sai |
| Gắn thêm/bỏ Security Group | Tập rule áp dụng cho ECS/ENI | Có nguy cơ chặn luồng đang dùng, đặc biệt SSH và health |
| Gắn/thay instance RAM role | Danh tính cloud API của workload | Credential provider và các phiên token có thể chịu ảnh hưởng |
| Sửa permission policy của role | Quyền thực hiện API | API có thể bị từ chối; kiểm tra propagation, credential/phiên |
| Thay vSwitch cùng VPC/zone | Primary ENI và private IP | Yêu cầu stop, có gián đoạn và thay đổi phụ thuộc IP |
| Thay VPC | Ranh giới mạng của ECS | Yêu cầu stop và điều kiện giới hạn riêng; phải lập kế hoạch di chuyển |
| Thay Security Hardening Mode | Cách truy cập IMDS | SDK/script cũ có thể lỗi metadata nếu chưa tương thích |

### 8.2. Ví dụ quy trình thay Security Group an toàn

Một instance đang ở `sg-old` và cần sang `sg-learning-app`:

1. Kiểm kê toàn bộ lưu lượng đang được cho phép, gồm SSH/Workbench/VPN, LB health check, RDS, OSS và các agent giám sát.
2. Tạo rule của SG mới, kiểm tra type, VPC, priority, Deny và baseline defaults.
3. **Thêm SG mới trước**, nếu số lượng group và loại phù hợp; quan sát các kết nối cần thiết.
4. Thực hiện phép thử từ nguồn được phép và bị chặn; bảo đảm không có quyền public ngoài dự kiến.
5. Gỡ SG cũ sau khi xác nhận luồng chính và đường quản trị được bảo toàn.
6. Theo dõi lỗi mới, ghi audit và rollback bằng cách gắn lại SG trước nếu có thể.

Lưu ý trạng thái phiên đang mở có thể tồn tại một thời gian; muốn chứng minh rule mới hiệu lực cần thử **kết nối mới**, không chỉ dùng lại một TCP session cũ.

### 8.3. Ví dụ thu hồi quyền RAM role

Nếu ứng dụng không cần đọc OSS nữa, hãy gỡ hoặc thu hẹp `oss:GetObject` trên role sau khi xác định consumer và kiểm thử. Nếu chuyển sang role khác, gỡ/đổi role theo quy trình ECS, cập nhật/refresh credential provider và giám sát lỗi.

**Không mặc định** thay trust policy hoặc detach role sẽ lập tức làm vô hiệu mọi temporary credential đã cấp. Hãy tính tới thời hạn phiên, quyền còn hiệu lực và các biện pháp giới hạn khác theo cơ chế dịch vụ.

### 8.4. Ví dụ migration vSwitch và danh mục phụ thuộc

Trước một lần đổi vSwitch của ECS đã chạy, lưu checklist:

~~~yaml
migrationPlan:
  instance: "ecs-learning-app-a"
  oldVpc: "vpc-learning-prod"
  oldVSwitch: "vsw-app-a"
  newVSwitch: "vsw-app-a2"
  sameZone: true
  plannedDowntime: "approved-maintenance-window"
  privateIpMayChange: true
  dependencies:
    - "load-balancer backend registration / health check"
    - "DNS records and service discovery"
    - "RDS whitelist and firewall rules"
    - "application static IP configuration"
    - "monitoring alerts and runbooks"
    - "backup/snapshot and rollback path"
  checks:
    - "ECS running after change"
    - "new private IP confirmed"
    - "LB health check healthy"
    - "RDS and OSS access successful"
    - "API SLO within target"
~~~

Đây là mẫu **kế hoạch kiểm soát thay đổi**, không phải đầu vào API ECS có thể chạy trực tiếp. Khi di chuyển cần đối chiếu các điều kiện sản phẩm về primary ENI, public IP và ràng buộc với load balancer/dịch vụ khác.

## 9. Mở rộng, bảo mật và vận hành lâu dài

### 9.1. Hai zone chỉ hiệu quả khi đầy đủ các lớp

Hai ECS ở hai vSwitch thuộc hai zone giúp giảm phụ thuộc vào một zone, nhưng hệ thống vẫn có thể ngừng nếu:

- Load balancer chỉ chuyển traffic tới một backend.
- Database phụ thuộc một instance/zone không có HA phù hợp.
- Cả hai ECS đều dùng một cấu hình sai, image lỗi hoặc RAM role thiếu quyền.
- DNS, chứng chỉ hoặc đường tới OSS bị hỏng.
- Auto Scaling không có đủ IP vSwitch hoặc quota ECS cho peak traffic.

Cần thiết kế **Auto Scaling group** hoặc quy trình mở rộng với đúng danh sách vSwitch, Security Group và instance RAM role trong launch template/cấu hình tạo instance. Kiểm tra quota IP, instance family, disk và năng lực theo zone trước khi dựa vào scale-out.

### 9.2. Quyền tối thiểu cho từng tầng

- **ECS operator:** chỉ được xem/sửa những instance, vSwitch, SG hoặc role trong phạm vi công việc. Quyền gắn role cần được kiểm soát vì có thể trở thành đường leo thang quyền.
- **ECS workload:** role chỉ có API permissions cần thiết, ví dụ đọc một prefix OSS; dùng STS credentials.
- **Network security:** SG/NACL và đường LB cho đúng service, không mở SSH hoặc API backend công khai không cần thiết.
- **Application security:** TLS và xác thực/ủy quyền nghiệp vụ; một máy ở cùng VPC chưa đủ để được xem dữ liệu học viên.
- **Data security:** RDS private access, whitelist, mã hóa dữ liệu, backup/restore và chính sách phân quyền DB.
- **Audit:** kiểm tra sự kiện thay đổi network/role, đăng nhập quản trị và lưu trữ log theo quyền.

### 9.3. Giám sát và chi phí

| Thành phần | Metric / chi phí liên quan | Mục tiêu |
| --- | --- | --- |
| ECS | CPU, RAM, disk IOPS, network, instance hours | Tránh chọn instance quá lớn hoặc thiếu năng lực |
| vSwitch | IP còn lại, zone availability | Tránh mở rộng thất bại vì hết IP |
| Security Group | Rule change audit, kết nối bị chặn, lỗi health | Phát hiện sai cấu hình và thay đổi không dự kiến |
| RAM role | STS credential errors, AccessDenied, thao tác policy | Phát hiện quyền quá rộng hoặc thiếu quyền |
| OSS | API request, storage, transfer, error rate | Theo dõi nhu cầu đọc tài liệu |
| RDS | Connections, latency, CPU, data transfer | Đảm bảo tính ổn định của tầng dữ liệu |
| EIP/NAT/LB | Băng thông, lưu lượng, giờ hoạt động | Kiểm soát phí mạng và khả năng chịu tải |
| Logs/metrics | Dung lượng lưu trữ, retention, query | Cân bằng giám sát với chi phí |

**Security Group và RAM role không phải hai “máy chủ bảo mật” cần cấp CPU riêng**, nhưng thay đổi cấu hình có thể ảnh hưởng mạnh đến truy cập, vận hành và rủi ro. Tổng chi phí của một thiết kế nhiều zone phải cộng chi phí ECS, disk, load balancer, database, lưu lượng liên zone/Internet theo chính sách phí và telemetry.

## 10. Những nhầm lẫn thường gặp

**“VPC và vSwitch là một.”** VPC là mạng ảo theo region, vSwitch là subnet trong một zone của VPC.

**“vSwitch ở đâu thì Security Group chỉ có hiệu lực ở đó.”** Security Group gắn vào ECS/ENI và là tài nguyên theo VPC/region, không phải ACL dành riêng cho một vSwitch.

**“Gắn RAM role thì ECS tự vào được OSS.”** Chưa đủ: cần đường mạng, DNS, TLS và chính sách OSS/RAM cho phép.

**“Mở outbound 443 trên SG thì mọi endpoint đều kết nối được.”** Route, NAT/endpoint, NACL, OS firewall và chính sách dịch vụ vẫn có thể ngăn.

**“Security Group là stateless.”** SG là stateful; NACL vSwitch mới là stateless.

**“Role giúp người quản trị đăng nhập SSH.”** Role gắn ECS cấp danh tính cloud API cho workload, không thay thế SSH key, Workbench, OS user hoặc quyền console.

**“Vào cùng Basic SG là luôn cô lập.”** Basic SG có quy tắc giao tiếp nội bộ/baseline riêng; cần kiểm tra chính sách nội bộ và khả năng cho phép giữa các instance trong nhóm.

**“Có hai Security Group thì mọi Allow được cộng tự do.”** Hệ thống đánh giá rule theo ưu tiên, loại SG, Deny và default rules; kết luận phải dựa trên policy hiệu lực.

**“Đổi vSwitch ECS bất kỳ lúc nào không ảnh hưởng IP.”** Đổi primary vSwitch có thể yêu cầu stop và đổi private IP, gây downtime, cần cập nhật phụ thuộc.

**“STS token là thông tin không bí mật vì nó sẽ hết hạn.”** STS credentials vẫn có thể được lạm dụng trong thời hạn hiệu lực, phải bảo vệ và tránh lộ qua IMDS/SSRF.

**“Dùng một role Admin cho tất cả ECS để khỏi bị AccessDenied.”** Cấp quyền rộng làm tăng bán kính ảnh hưởng khi ứng dụng bị khai thác; cần tách workload hoặc giảm quyền.

## 11. Checklist triển khai và bài tập

### 11.1. Checklist trước khi đưa ECS vào production

- [ ] Đã chọn region/zone theo latency, nhu cầu HA, instance family và sản phẩm hỗ trợ.
- [ ] VPC và vSwitch CIDR không chồng lấn, còn đủ IP cho scale-out.
- [ ] Primary ENI/IP riêng đúng như thiết kế; DNS/service discovery không hard-code IP khi có thể.
- [ ] ECS ứng dụng không có public IP/EIP nếu không có nhu cầu hợp lệ.
- [ ] Security Group đúng VPC, đúng loại, quyền inbound/outbound tối thiểu.
- [ ] Cổng quản trị SSH/RDP không mở `0.0.0.0/0`; có đường quản trị được phép.
- [ ] Đã rà soát Basic/Enterprise SG defaults, intra-group traffic và rule priorities.
- [ ] Đã kiểm tra NACL, route table và firewall OS bên cạnh SG.
- [ ] Có RAM role dành riêng cho workload, trust policy ECS và permission policy đúng Action/Resource.
- [ ] Role được gắn vào đúng ECS; SDK dùng credentials tạm thời thay AccessKey dài hạn.
- [ ] IMDS Security Hardening Mode được cấu hình khi tương thích và đã kiểm chứng SDK/agent.
- [ ] Đã thử một thao tác OSS được cấp quyền và một thao tác phải bị từ chối.
- [ ] Đã kiểm tra đường LB → ECS → RDS/OSS và đường phản hồi.
- [ ] Có health check, logs, CloudMonitor, ActionTrail và người chịu trách nhiệm cảnh báo.
- [ ] Thiết kế hai zone có dự phòng backend/database, không chỉ có hai vSwitch.
- [ ] Có kế hoạch backup, rollback và bảo trì khi cần đổi vSwitch hoặc network.
- [ ] Đã tính tổng chi phí ECS, disks, NAT/EIP, LB, OSS, database và quan sát.

### 11.2. Bài tập lựa chọn cấu hình

Bạn có ba yêu cầu:

**A.** Spring Boot backend chỉ được LB gọi TCP 8080, không public SSH; đọc PDF từ OSS prefix `lessons/`.

**B.** Một job xử lý thanh toán có quyền ghi dữ liệu vào OSS prefix `reports/`, nhưng không được đọc tài liệu bài giảng.

**C.** Kỹ sư quản trị cần thay Security Group của ECS sản xuất trong cửa sổ bảo trì và kiểm tra kết quả.

Hãy trả lời:

1. A và B có nên dùng chung instance RAM role không? Vì sao?
2. Security Group của A cần những inbound rule nào? Cần xem những network controls nào khác?
3. Nếu ECS A không có EIP, có chắc không gọi được OSS không? Cần kiểm tra gì?
4. C muốn gắn role vào ECS, tại sao quyền `ram:PassRole` phải được xét riêng?
5. Nếu C chuyển ECS A sang vSwitch khác cùng VPC nhưng khác zone, có thể dùng thao tác “Change vSwitch” thông thường không?
6. Khi API Spring Boot trên ECS timeout, vì sao không nên kết luận ngay RAM role sai?
7. Khi OSS trả AccessDenied, vì sao không nên kết luận ngay Security Group sai?
8. Kiểm thử nào chứng minh được một nguồn lạ không được gọi API backend?
9. Nếu ECS B được thêm vào cùng Security Group với A, có mặc nhiên được phép kết nối tới tất cả port của A không?
10. Khi scale-out thêm ECS ở zone B, phải sao chép những thuộc tính nào để node mới có cùng chức năng và ranh giới an toàn?

**Gợi ý:** (1) Nên tách role và/hoặc instance khi nhu cầu quyền khác hẳn nhau. (2) Chỉ TCP 8080 từ nguồn LB thực tế; xét outbound, NACL, OS firewall, route. (3) Không; có thể dùng endpoint riêng hoặc NAT/đường phù hợp, phải kiểm tra DNS và IAM. (4) Gắn role đặc quyền có thể làm workload sở hữu quyền rộng hơn, cần quản trị riêng. (5) Không; thay vSwitch thông thường yêu cầu cùng zone theo điều kiện sản phẩm. (6) Timeout thường là network, OS, LB hoặc ứng dụng; IAM chỉ là một khả năng đối với API cloud. (7) AccessDenied thường là authorization, bucket policy/role; network có thể vẫn thông. (8) Kết nối mới từ nguồn test không có quyền, ghi nhận route/policy và response. (9) Phụ thuộc loại SG, intra-group policy và rule hiện hành. (10) vSwitch/zone phù hợp, SG, RAM role, image, user data, bootstrap, disk, health check, monitoring, autoscaling và policy cần thiết.

## 12. Tài liệu chính thức để đối chiếu khi triển khai

Các thao tác, giới hạn sản phẩm và giao diện console có thể thay đổi theo thời gian. Nên kiểm tra tài liệu tại đúng region và loại ECS:

- [ECS: Create an instance by using the wizard](https://www.alibabacloud.com/help/en/ecs/user-guide/create-an-instance-by-using-the-wizard) — chọn VPC, vSwitch, Security Group và Advanced Options.
- [ECS: Change the vSwitch of an ECS instance](https://www.alibabacloud.com/help/en/ecs/user-guide/replace-the-switch-of-an-ecs-instance) — điều kiện cùng VPC/zone, dừng máy và nguy cơ đổi private IP.
- [ECS: Change the VPC for an ECS instance](https://www.alibabacloud.com/help/en/ecs/user-guide/change-the-vpc-of-an-ecs-instance) — giới hạn và ảnh hưởng của việc di chuyển mạng.
- [ECS: Security Group overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-44) — nguyên tắc lọc traffic, Basic/Enterprise SG.
- [ECS: Security Group rules](https://www.alibabacloud.com/help/en/ecs/user-guide/security-group-rules) — stateful, priority, baseline và thứ tự đổi group.
- [VPC: Access control](https://www.alibabacloud.com/help/en/vpc/access-control) — so sánh Security Group với Network ACL.
- [ECS: Attach an instance RAM role](https://www.alibabacloud.com/help/en/ecs/user-guide/attach-an-instance-ram-role-to-an-ecs-instance) — trust/permission policy, gắn role và credentials tạm thời.
- [ECS: Enforce security hardening mode for metadata](https://www.alibabacloud.com/help/en/ecs/user-guide/access-instance-metadata-using-hardened-only-mode) — bảo vệ IMDS bằng metadata token.
- [ECS: Limits and quotas](https://www.alibabacloud.com/help/en/ecs/user-guide/limitations) — kiểm tra hạn mức SG, ENI, instance type và zone.
- [Alibaba Cloud CLI: ECS RAM role credentials](https://www.alibabacloud.com/help/en/cli/ecs-ram-role) — cấu hình CLI sử dụng role trên instance.

**Gắn đúng vSwitch, Security Group và RAM role** giúp ECS có địa chỉ và đường kết nối phù hợp, đồng thời ứng dụng chỉ nhận những quyền Alibaba Cloud thật sự cần. Khi kết hợp thiết kế đa zone, giám sát, kiểm thử quyền và kế hoạch thay đổi mạng, nhóm có thể triển khai Spring Boot và dịch vụ dữ liệu trên Alibaba Cloud một cách an toàn, có khả năng mở rộng và kiểm soát được chi phí.
