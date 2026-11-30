# Mạng riêng, whitelist và tài khoản truy cập cơ sở dữ liệu trên Alibaba Cloud

Một ứng dụng đặt hàng chạy trên ECS, ACK hoặc Function Compute cần truy vấn cơ sở dữ liệu, nhưng **không phải mọi máy tính trên Internet đều được phép kết nối**. Với **ApsaraDB RDS**, bảo mật đường truy cập gồm nhiều lớp: VPC và định tuyến riêng, **internal connection endpoint**, **IP address whitelist hoặc security-group authorization**, xác thực **database account**, quyền SQL, TLS và kiểm toán. Thiếu một lớp có thể gây lỗi kết nối; mở quá rộng một lớp có thể để lộ dữ liệu dù các lớp khác vẫn tồn tại.

Bài thuộc chương **Cơ sở dữ liệu quan hệ** trong mô-đun **CLOUD_PROVIDERS_ALIBABA**, tập trung vào thiết kế kết nối an toàn từ API Spring Boot trên ECS/ACK, Function Compute và công cụ quản trị tới **ApsaraDB RDS for MySQL/PostgreSQL**. Người học thực hành lựa chọn mạng riêng, gán whitelist đúng nguồn, tách quyền quản trị với tài khoản ứng dụng, kiểm tra SSL/TLS, chẩn đoán lỗi, giám sát và kiểm soát rủi ro vận hành.

> **Bối cảnh đến 11/2026:** ví dụ dùng RDS tại region Singapore với VPC riêng. Tên instance, VPC, CIDR, hostname, tài khoản, database và mật khẩu đều là **minh họa**, không phải giá trị được cấp thật. Các thao tác sửa whitelist, tài khoản hoặc SQL GRANT chỉ được thực hiện trên tài nguyên lab có quyền và đã xác nhận đường rollback. Cú pháp/khả năng của các tính năng phụ thuộc engine, edition, region và phiên bản.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả đường truy cập **ECS/ACK/FC → VPC → RDS internal endpoint → whitelist/security-group admission → DB authentication → SQL authorization**.
2. Phân biệt **RDS private/internal endpoint** với public endpoint; hiểu VPC isolation, routing, hostname và giới hạn cross-region/cross-VPC.
3. Xác định **địa chỉ IP nguồn thực** cần whitelist cho ECS, ACK với Flannel/Terway, FC qua VPC và client on-premises.
4. Giải thích default whitelist **127.0.0.1**, CIDR, propagation delay và vì sao **0.0.0.0/0** không phù hợp production.
5. Phân biệt **RDS security-group authorization** và **ECS security group outbound/inbound rules**, biết rằng RDS IP whitelist cùng security-group authorization có thể cộng quyền.
6. Phân biệt **RAM user/role quản trị cloud** với **database privileged/standard account** và **SQL GRANT/REVOKE** của MySQL/PostgreSQL.
7. Thiết kế **tài khoản riêng cho ứng dụng, báo cáo, migration**, cấp least privilege và cất credentials an toàn.
8. Thiết lập/kiểm tra TLS, đọc log lỗi và lập runbook quản lý whitelist, rotation, incident response, backup và chi phí.

## 2. Nguyên tắc: bốn câu hỏi riêng biệt

Khi API báo lỗi kết nối RDS, hãy phân biệt:

1. **Có đường mạng hay không?** VPC/region, endpoint, DNS, route, security group và port.
2. **Nguồn kết nối có nằm trong whitelist hoặc nhóm ECS được RDS cho phép không?** RDS có thể chặn client trước khi xác thực SQL.
3. **Tên người dùng và mật khẩu DB có đúng không?** Database server vẫn xác thực riêng, whitelist không tạo tài khoản.
4. **Tài khoản đó có quyền trên database/schema/table cần thao tác không?** Đăng nhập được chưa có nghĩa được SELECT, INSERT, CREATE TABLE hay DROP DATABASE.

~~~mermaid
flowchart LR
  USER["Ứng dụng orders-api"] --> EGRESS["ECS / ACK Pod / FC VPC"]
  EGRESS --> ROUTE["VPC route + DNS + Security Group"]
  ROUTE --> ENDPOINT["RDS internal hostname:3306/5432"]
  ENDPOINT --> WL{"Client source IP / SG được RDS cho phép?"}
  WL -->|Không| DROP["Kết nối bị chặn"]
  WL -->|Có| AUTH{"Database account xác thực thành công?"}
  AUTH -->|Không| DENY["Access denied / authentication failed"]
  AUTH -->|Có| PERM{"SQL GRANT đủ cho thao tác?"}
  PERM -->|Không| FORBIDDEN["Permission denied"]
  PERM -->|Có| OK["Thực thi SQL + trả kết quả"]
~~~

Sơ đồ thể hiện **tư duy kiểm tra**, không phải thứ tự packet processing chính xác của mọi edition RDS. Network/whitelist/SQL privilege là **ba nhóm kiểm soát khác nhau**; một nhóm Allow không tự bỏ qua ranh giới của nhóm còn lại.

### 2.1 Bốn lớp không thay thế nhau

| Lớp | Ví dụ | Bảo vệ cái gì? | Không bảo vệ cái gì? |
| --- | --- | --- | --- |
| **VPC/internal endpoint** | RDS và ECS cùng VPC | Ranh giới mạng riêng, tránh public path mặc định | Không xác thực user trong database |
| **RDS IP whitelist / SG authorization** | Cho phép 10.40.1.10/32 hoặc một ECS SG | Giới hạn nguồn có thể mở kết nối | Không quyết định user nào được DELETE |
| **Database credentials và SQL grants** | orders_app chỉ DML trên orders | Danh tính DB, quyền thao tác dữ liệu | Không chặn tấn công từ host đã bị chiếm quyền nếu credentials bị lộ |
| **TLS và audit** | VERIFY_IDENTITY, SQL Explorer/Audit | Bảo vệ truyền tải và truy vết | Không thay VPC và least privilege |

**Private network không đồng nghĩa tự an toàn.** Máy chủ trong VPC vẫn có thể bị xâm nhập; credential bị lộ có thể bị lạm dụng từ nguồn đã whitelist. Cần defense-in-depth và giám sát.

## 3. Thiết kế VPC và internal endpoint cho RDS

### 3.1 Kiến trúc tham chiếu cùng region/VPC

~~~mermaid
flowchart TB
  CLIENT["Web / Mobile"] --> ALB["Public ALB: HTTPS 443"]
  subgraph VPC["VPC ap-southeast-1: 10.40.0.0/16"]
    subgraph ZONEA["Zone A: vSwitch app-a"]
      ECS["ECS orders-api A: 10.40.1.10"]
      POD["ACK orders-api Pod / Node"]
    end
    subgraph ZONEB["Zone B: vSwitch app-b"]
      ECSB["ECS orders-api B: 10.40.2.10"]
    end
    subgraph DB["RDS MySQL/PostgreSQL"]
      DNS["Private RDS endpoint"]
      WL["Whitelist: exact app sources / limited CIDRs"]
      SQL["DB users: orders_app / reporting_ro / migrator"]
      DNS --> WL --> SQL
    end
  end
  ALB --> ECS
  ALB --> ECSB
  ECS --> DNS
  ECSB --> DNS
  POD --> DNS
  SQL --> DATA[("orders database")]
  OPS["Quản trị qua VPN/bastion/DMS có kiểm soát"] -. "Chỉ nguồn được phép" .-> DNS
~~~

Trong ví dụ, mạng ứng dụng riêng là **10.40.0.0/16**, còn ứng dụng hai zone có private IP khác nhau. RDS dùng **hostname do dịch vụ cấp**. Với MySQL, port thường là **3306**; PostgreSQL thường là **5432** nhưng phải lấy **port thực** trong console.

**Không kết nối bằng IP RDS hardcoded.** Primary/secondary failover hoặc thay đổi cấu hình có thể đổi địa chỉ IP phía sau hostname; sử dụng endpoint DNS và cấu hình reconnect trong connection pool.

### 3.2 Internal và public endpoint

| Tiêu chí | Internal connection endpoint | Public connection endpoint |
| --- | --- | --- |
| Được cung cấp như thế nào? | Được RDS cung cấp mặc định | Phải yêu cầu/cấp phát riêng nếu hỗ trợ |
| Đường truy cập | Private connectivity trong topology được hỗ trợ | Qua Internet |
| Trường hợp phù hợp | ECS/ACK/FC cùng VPC hoặc VPC đã kết nối đúng | Trường hợp ngoại lệ cần remote access sau review |
| Ưu tiên production | **Có** | Tránh nếu không có nhu cầu bắt buộc |
| Vẫn cần whitelist và account DB? | **Có** | **Có** |
| IP sau DNS có cố định không? | Không cam kết | Không cam kết; dùng hostname |

Tài liệu Alibaba Cloud 10/2026 cho biết **RDS không còn hỗ trợ tạo mới theo Classic Network**; các hướng dẫn nhắc Classic Network/ClassicLink chủ yếu phục vụ chuyển đổi hoặc xử lý hệ thống cũ. Dự án mới nên dùng **VPC**. Các tài liệu legacy có thể vẫn mô tả enhanced whitelist phân loại **VPC/Classic**, cần đánh giá đúng instance hiện hữu.

### 3.3 Same VPC, different VPC và cross-region

- **Cùng region, cùng VPC:** đường private endpoint thường là lựa chọn đơn giản và được hỗ trợ; vẫn phải có whitelist, port và account hợp lệ.
- **Cùng region, khác VPC:** các VPC logic tách biệt; chỉ có internal hostname **không** làm tự có route. Cần **VPC Peering/CEN** hoặc giải pháp kết nối được hỗ trợ, cùng routes/security/whitelist.
- **Khác region:** không có private routing trực tiếp theo mặc định. Cân nhắc **CEN, VPN Gateway, Express Connect** hoặc tái cấu trúc/migrate database tùy mục tiêu latency/RPO. Không coi private endpoint là public address có thể truy cập xuyên vùng.
- **On-premises:** qua VPN/Express Connect và route tới VPC, whitelist source private IP/CIDR được nhìn thấy ở RDS; nếu dùng Internet phải cấp public endpoint và chỉ whitelist **public egress IP cố định**.
- **Khác account:** cần thiết kế kết nối cross-account/VPC theo sản phẩm tương ứng và phân quyền riêng, không suy từ việc cùng tổ chức.

**Region càng xa, độ trễ mỗi round-trip SQL càng tăng.** Một API gọi 20 câu SQL tuần tự có thể chịu độ trễ rất lớn nếu RDS ở region khác; ưu tiên đặt compute và database gần nhau và batch queries.

## 4. IP whitelist: cửa vào mạng của RDS

**IP address whitelist** cho phép các IP/CIDR nguồn được RDS chấp nhận kết nối. Khi tạo RDS MySQL/PostgreSQL, whitelist **default** thường chỉ chứa **127.0.0.1**, tức **không cho phép truy cập từ ứng dụng bên ngoài** cho tới khi bạn thêm IP phù hợp.

### 4.1 CIDR và những ví dụ phải hiểu

| Giá trị | Phạm vi | Khuyến nghị |
| --- | --- | --- |
| **10.40.1.10** hoặc **10.40.1.10/32** | Một private IPv4 | Tốt nếu source IP ổn định |
| **10.40.1.0/24** | Một subnet 256 địa chỉ | Hợp lý khi Pods/instances thay IP trong subnet riêng đã cô lập |
| **10.40.0.0/16** | Toàn bộ VPC lớn | Quá rộng nếu trong VPC có workload không tin cậy |
| **203.0.113.10/32** | Một public IP ví dụ thuộc TEST-NET-3 | Chỉ minh họa trường hợp bastion/egress tĩnh |
| **127.0.0.1** | Loopback mặc định | Không cho app từ ECS kết nối từ xa |
| **0.0.0.0/0** | **Mọi IPv4** | **Không dùng production**, đặc biệt khi có public endpoint |
| **0.0.0.0** | Không phải cú pháp CIDR toàn Internet | Không nhầm với 0.0.0.0/0 |

Không đưa **IP public của ECS** vào whitelist nếu request thực sự đi **private endpoint** và RDS nhìn thấy **private IP**. Ngược lại, client đi qua public endpoint/NAT cần xét địa chỉ **egress được RDS nhìn thấy**, không lấy IP private của laptop.

**Whitelisting không phải SSL/TLS.** Một kết nối từ IP đúng nhưng không dùng mã hóa có thể không đạt yêu cầu bảo mật; phải cấu hình TLS riêng.

### 4.2 Whitelist groups và giới hạn

Theo tài liệu RDS MySQL/PostgreSQL công bố 2026:

- Default whitelist group có thể sửa entries nhưng **không xóa được chính group**.
- Một instance có thể có tối đa **50 whitelist groups** và **1.000 IP/CIDR entries** tùy engine/edition và cách áp templates.
- Quy tắc hợp nhất của các groups là cấp quyền nguồn được nêu trong bất kỳ nhóm cho phép thích hợp; **không phải danh sách Deny theo thứ tự firewall**.
- Thay đổi whitelist thường có **độ trễ lan truyền khoảng một phút**, không yêu cầu restart instance trong trường hợp thông thường.
- Các system groups như **dms, dts, hdm_security_ips** có thể do dịch vụ nội bộ thêm để phục vụ quản lý; không tùy tiện xóa/đổi khi chưa xác định chức năng.

Trên RDS MySQL legacy có **enhanced whitelist mode** chia nhóm theo VPC/Classic Network, nên client đi VPC phải được đưa vào đúng **VPC-type whitelist**. Không áp quy tắc cũ cho mọi MySQL 8.0/edition mới.

### 4.3 Whitelist template và blast radius

**Whitelist templates** cho phép áp một tập IP/CIDR lên nhiều RDS MySQL instances; phù hợp khi nhiều DB cùng được truy cập từ dải app cố định. Tuy nhiên:

- Khi sửa template, các instances liên kết có thể thay quyền **cùng lúc** sau thời gian propagation.
- Xóa template có thể làm mất quyền của nhiều ứng dụng đang dựa vào entry đó.
- Phải ghi rõ **owner, ứng dụng phụ thuộc, list instance IDs, phê duyệt change và rollback**.
- Tránh để cả development IP, production IP và đối tác không tin cậy trong một template.

Đây là công cụ giảm toil, **không phải permission boundary thay cho RAM/SQL**.

## 5. Nguồn IP nào cần đưa vào whitelist?

Điều quan trọng nhất không phải địa chỉ IP của RDS, mà là **source IP khi gói TCP đi tới RDS**.

| Nguồn workload | Kết nối qua đường nào? | Nên thêm nguồn nào vào RDS whitelist? |
| --- | --- | --- |
| ECS cùng VPC | Internal endpoint | **Private IP của ECS**, hoặc subnet chuyên dụng được xét duyệt |
| ECS nhiều instance thay thế thường xuyên | Internal endpoint | **ECS security-group authorization** nếu được hỗ trợ, hoặc private CIDR chuyên dùng |
| ACK dùng **Flannel** | Pod → node SNAT → internal endpoint theo CNI | **Private IP của ECS worker node** hoặc dải node phù hợp |
| ACK dùng **Terway** | Pod có VPC IP | **Pod private IP** hoặc Pod CIDR/vSwitch cấp riêng theo thiết kế |
| ACK virtual node/ECI | CNI/Pod được cấp theo mode | Kiểm tra **actual source IP/CIDR** của Pod trong mode đó; không lấy công thức Flannel cho mọi Pod |
| Function Compute gắn VPC | FC VPC/vSwitch → internal endpoint | **vSwitch CIDR** mà FC sử dụng theo tài liệu FC |
| Bastion hoặc ECS admin cùng VPC | Internal endpoint | Private IP của bastion, theo /32 khi ổn định |
| On-prem kết nối VPN/Express Connect | Private routing | CIDR/IP phía on-prem thực sự đến RDS sau mọi NAT |
| Laptop qua Internet (ngoại lệ) | Public endpoint | **Public egress IP cố định/32** của văn phòng/VPN, không phải IP private |

**Flannel vs Terway là điểm phỏng vấn quan trọng:** ACK Flannel thông thường để RDS thấy node IP, Terway thường để RDS thấy Pod IP. Nhưng nếu tổ chức thêm NAT/proxy hoặc một chế độ CNI đặc biệt, phải quan sát network path thực, không phỏng đoán từ tên plugin.

### 5.1 Tìm IP từ Console

- ECS: vào **ECS Console → Instances → chọn region**, xem private IP của instance.
- ACK: vào **ACK Console → Cluster → Workloads/Pods hoặc Nodes**, xem **Pod IP / Node IP** và CNI; so với route và vSwitch của RDS.
- FC: vào function **Network/VPC settings**, xem **vSwitch CIDR** dành cho FC; không whitelist một IP runtime tạm rồi giả định giữ nguyên mãi.
- On-prem: kiểm tra NAT/egress gateway của tổ chức; không lấy kết quả tra IP của một trình duyệt khác làm bằng chứng IP nguồn của server.

### 5.2 Vì sao whitelist dải quá rộng nguy hiểm?

Giả sử VPC là **10.40.0.0/16**, trong đó API có subnet **10.40.1.0/24**, còn môi trường thử nghiệm và các VM khác chia sẻ VPC. Thêm toàn **10.40.0.0/16** vào RDS whitelist đồng nghĩa những máy trong các subnet còn lại có thể tới tầng xác thực DB, nếu network route/SG cũng cho phép.

Ưu tiên **dedicated app subnets + whitelist đúng CIDR**, hoặc **security-group authorization** cho đúng ECS fleet khi khả dụng. Nếu IP Pod churn nhiều, dùng nguồn cấp IP theo Pod network và chính sách lifecycle rõ ràng; **đừng cộng thêm 0.0.0.0/0 để khỏi phải quản lý IP**.

## 6. RDS Security Group authorization khác ECS Security Group

RDS MySQL có tính năng liên kết **ECS security groups** vào danh sách nguồn được phép kết nối RDS, bên cạnh IP whitelist. Đây không phải việc đặt tất cả traffic vào một firewall rule của ECS.

| Cơ chế | Nằm ở đâu? | Chức năng | Giới hạn |
| --- | --- | --- | --- |
| **ECS SG outbound rule** | Security group của ECS | Kiểm soát lưu lượng rời ECS | Không tự cho phép RDS |
| **ECS SG inbound rule** | Security group của ECS | Kiểm soát lưu lượng đi vào ECS | Không thay thế RDS whitelist |
| **RDS IP whitelist** | RDS Console | Chỉ định nguồn IP/CIDR được chấp nhận | IP thay đổi cần cập nhật |
| **RDS security-group association** | RDS MySQL Whitelist and SecGroup | Cho các **ECS instances thuộc SG được liên kết** tới RDS | Tùy engine/edition/region, không phải mọi Pod/FC đều là ECS SG member |

**Quan trọng:** với RDS MySQL, IP whitelist và các ECS SG liên kết **cùng có hiệu lực, theo kiểu hợp quyền**. Nếu whitelist có 0.0.0.0/0 thì việc liên kết một SG riêng không làm RDS tự thu hẹp quyền; phải **xóa entry rộng**.

Tài liệu 07/2026 cho biết mỗi RDS MySQL instance hỗ trợ tối đa **10 security groups** nếu tính năng có ở region/edition; một số regions không hỗ trợ. SG phải có network type phù hợp. Khi chuyển network type, SG associations có thể **mất hiệu lực** và cần cấu hình lại.

### 6.1 Khi nào nên dùng SG association?

- Một API chạy trên **Auto Scaling ECS** thường xuyên thay private IP nhưng mọi instance trong fleet thuộc SG riêng.
- Muốn gắn access policy theo **nhóm máy ứng dụng**, không duy trì danh sách từng IP ECS.
- Đã bảo đảm SG **chỉ bao gồm những ECS cần truy cập database** và người quản trị SG không thể tự ý thêm host không được phê duyệt.

**Không giả định ACK Terway Pod hoặc Function Compute tự thừa hưởng mọi quyền từ ECS SG liên kết.** Với chúng, hãy xác định IP nguồn và mode network được RDS công nhận; tránh cấp rộng do nhầm danh tính.

## 7. Cấu hình IP whitelist trong RDS Console

### 7.1 Quy trình an toàn

1. Xác minh **Account → Region → RDS Instance ID → Engine/version → VPC**; không sửa nhầm production.
2. Mở **RDS Console → Instances → Instance → Whitelist and SecGroup** (tên mục có thể thay theo edition).
3. Xem **Whitelist Settings**, xác nhận mode, group hiện tại và có template/system group nào đang áp dụng.
4. Chọn default hoặc tạo group tên có chủ đích như **orders-app-vpc**.
5. Thêm **đúng private IP/32** hoặc **CIDR nguồn nhỏ nhất hợp lý**, ví dụ 10.40.1.10/32 và 10.40.2.10/32.
6. Lưu, đợi khoảng **một phút** để propagate; test từ **đúng workload source** chứ không phải laptop bất kỳ.
7. Xác minh signed DB login, quyền SQL, TLS, application metrics và audit change.
8. Chỉ sau khi các nguồn mới chạy tốt, mới xóa entry cũ không còn dùng; ghi rollback.

**Không thêm 0.0.0.0/0 để khắc phục “không vào được database”.** Nó cho phép mọi IP nguồn ở tầng whitelist; nếu public endpoint đang bật, rủi ro brute-force và khai thác credential tăng mạnh.

### 7.2 Ví dụ trước/sau change

~~~text
RDS MySQL instance: orders-db-lab (minh họa)
Internal endpoint: <internal-rds-hostname>
Port: 3306

Whitelist BEFORE:
  default: 127.0.0.1

Whitelist AFTER:
  default: 127.0.0.1
  orders-app-vpc: 10.40.1.10/32,10.40.2.10/32

Expected:
  ECS orders-api A (10.40.1.10) → network admission OK
  ECS orders-api B (10.40.2.10) → network admission OK
  ECS unrelated (10.40.9.30)    → network admission DENY
  Internet anonymous client      → no public endpoint; không có route công cộng
~~~

Đây là **bản mô tả mong đợi**, không phải bằng chứng network hoặc account thực tế đã thành công. SQL account/credentials và quyền SELECT/INSERT vẫn phải kiểm tra riêng.

### 7.3 Đổi whitelist mà không làm gián đoạn ứng dụng

- **Add-first, verify, remove-old**: dùng khi chuyển ECS fleet/CIDR/Pod subnet.
- Thêm route/whitelist trước, đổi application endpoint/rollout sau, xóa public entry cũ cuối cùng.
- Với whitelist templates, rà soát **tất cả instances** bị ảnh hưởng.
- Ghi test cases trước và sau: **approved client succeeds**, **unapproved client fails**, **database role cannot execute forbidden SQL**.
- Nếu làm remote maintenance, có thể dùng **DMS** hoặc bastion kết nối private; không nhất thiết mở public DB endpoint.

## 8. Tài khoản RDS: RAM identity khác database identity

Khi tạo RDS instance, có hai lớp danh tính:

- **Alibaba Cloud RAM user/role:** dùng để gọi **RDS Console/OpenAPI**, ví dụ xem instance, quản lý whitelist, tạo/reset DB account, bật log hoặc quản lý network.
- **Database account:** tên user và password được database engine xác thực khi client kết nối **MySQL/PostgreSQL**; kèm quyền SQL ở cấp database/schema/table.

Một RAM role có quyền **rds:DescribeDBInstances** không tự có quyền **SELECT trên bảng orders**. Ngược lại, một DB account chỉ có quyền SELECT không tự mở được public endpoint hoặc đổi RDS whitelist qua Alibaba Cloud API.

### 8.1 Mô hình các danh tính

~~~mermaid
flowchart TB
  ADMIN["Platform admin / CI"] --> RAM["Alibaba Cloud RAM role"]
  RAM --> CONSOLE["RDS Console / OpenAPI"]
  CONSOLE --> CONFIG["Network, whitelist, accounts, backup, audit"]
  APP["Spring Boot orders-api"] --> CREDS["DB credential từ secret manager"]
  CREDS --> CONNECT["MySQL/PostgreSQL authentication"]
  CONNECT --> GRANTS["SQL GRANT/REVOKE"]
  GRANTS --> TABLES["orders schema and tables"]
  APP -. "VPC/Whitelist required" .-> CONNECT
~~~

**Nếu dùng RAM role cho ECS/ACK/FC để đọc secret trong KMS hoặc hệ thống secret**, đó là quyền **lấy credential**, không có nghĩa RDS tự xác thực IAM thay database username/password. Một số engine/kiểu dịch vụ có cơ chế authentication nâng cao riêng; chỉ dùng sau khi xác minh tính năng được hỗ trợ trên instance thực.

### 8.2 Privileged và standard accounts

| Đặc tính | RDS MySQL | RDS PostgreSQL |
| --- | --- | --- |
| **Privileged account** | Tối đa **một account** có quyền mở rộng và quản lý instance DB | Có thể tạo **nhiều privileged accounts** theo khả năng RDS PostgreSQL |
| Cách tạo privileged account | **Console hoặc API**, không phải SQL CREATE USER thông thường | **Console hoặc API** |
| **Standard account** | Có nhiều accounts; chỉ có login mặc định cho tới khi cấp quyền | Có nhiều accounts; quyền trên database/schema/object phải cấu hình phù hợp |
| Cách tạo standard | Console, API hoặc SQL | Console, API hoặc SQL |
| Quyền ứng dụng nên có | SELECT/INSERT/UPDATE/DELETE đúng database/table | CONNECT/USAGE và DML trên đúng schema/tables |
| Có nên dùng privileged account trong runtime? | **Không** | **Không** |
| Tài khoản có đổi loại sau khi tạo không? | Không chuyển trực tiếp type | Kiểm tra quy định engine/account type; không coi privilege do mình cấp là chuyển loại account RDS |

Để tránh nhầm: **RDS privileged account không phải root/superuser toàn quyền đối với OS hoặc mọi system table**. Alibaba Cloud vẫn giữ những giới hạn engine/managed service. PostgreSQL privileged account có quyền mở rộng nhưng cũng không mặc định là PostgreSQL superuser không bị giới hạn trong một máy tự quản.

### 8.3 Tách tài khoản theo workload

| Danh tính DB | Sử dụng | Quyền khuyến nghị |
| --- | --- | --- |
| **orders_app** | API đơn hàng 24/7 | SELECT, INSERT, UPDATE, DELETE trên bảng nghiệp vụ cần thiết |
| **orders_reporting_ro** | Tạo báo cáo dashboard | Chỉ SELECT bảng/view đã phê duyệt |
| **orders_migrator** | Flyway/Liquibase, schema migration theo release | CREATE/ALTER/DROP cần thiết trong schema quản lý, chỉ chạy CI/deploy |
| **orders_support_ro** | Đội vận hành điều tra lỗi | SELECT dữ liệu tối thiểu, có thể qua masked views |
| **rds_privileged_admin** | Quản trị tài khoản và cấu trúc theo change request | Không cấp cho application runtime; lưu trong vault an toàn |

**Một account cho mọi ứng dụng** làm mất khả năng phân quyền và truy vết: khi một API bị tấn công, attacker có thể đọc/sửa dữ liệu của API khác. Tách principal theo service/environment và đặt **owner, ngày rotation, phạm vi database**, không dùng chung một password cho production, staging và lab.

### 8.4 DB password và credential lifecycle

- Tạo password mạnh, duy nhất; lưu trong **KMS/Secrets Manager hoặc secret store được tổ chức phê duyệt**.
- Tránh đặt trong Git, Dockerfile, email, CI logs, lệnh shell có thể vào history hoặc file cấu hình không được mã hóa.
- Với ECS, dùng RAM instance role để truy cập secret store phù hợp; ACK dùng RRSA/workload identity nếu tích hợp; FC dùng function execution role theo phạm vi.
- Có kế hoạch **rotation có chuyển tiếp**, hạn chế downtime: cấp account mới, triển khai connection strings/secret mới, quan sát, thu hồi account cũ.
- Nếu đổi password của một account đang có pool sống, **connection hiện tại có thể vẫn sống một thời gian** nhưng kết nối mới sẽ thất bại nếu credential chưa đồng bộ; không quay password tùy tiện ở giờ cao điểm.
- Thu hồi ngay credential bị lộ, kiểm tra sessions, SQL audit và lịch sử truy cập.

## 9. MySQL: cấp quyền SQL cho account ứng dụng

Ví dụ một **RDS MySQL** có database **orders**, với accounts **orders_app** và **orders_reporting_ro** đã được tạo dưới dạng **standard accounts** qua Console/API. Sử dụng privileged account hoặc tài khoản có quyền GRANT phù hợp, ở **môi trường lab**.

### 9.1 Cấp đúng quyền cần

~~~sql
-- Minh họa MySQL cho tài khoản đã tồn tại.
-- Chạy bằng danh tính DB có quyền GRANT trên database orders.
-- Kiểm tra host-part của tài khoản thực tế trước khi áp dụng.

GRANT SELECT, INSERT, UPDATE, DELETE
ON orders.*
TO 'orders_app'@'%';

GRANT SELECT
ON orders.*
TO 'orders_reporting_ro'@'%';

-- Người quản trị kiểm tra quyền đã cấp:
SHOW GRANTS FOR 'orders_app'@'%';
SHOW GRANTS FOR 'orders_reporting_ro'@'%';
~~~

**Quan trọng với MySQL:** phần host của DB account, ví dụ **'orders_app'@'%'**, là ràng buộc **account matching của MySQL**, **không thay thế RDS IP whitelist/VPC network**. Host-part có thể được RDS tạo/quản lý theo công cụ, phải kiểm tra account thực; không chạy GRANT cho host sai rồi kết luận tài khoản chưa được cấp quyền.

Trong production, quyền **SELECT trên toàn database** có thể còn rộng: nếu chỉ có bảng orders và order_items, cân nhắc GRANT ở **table level**. Tách account migration khỏi account runtime để SQL injection vào API không thể thực hiện DDL.

### 9.2 Chỉ cấp quyền theo bảng

~~~sql
-- Ví dụ cụ thể nếu orders_app không cần quyền trên mọi bảng.
GRANT SELECT, INSERT, UPDATE
ON orders.purchase_orders
TO 'orders_app'@'%';

GRANT SELECT, INSERT
ON orders.order_items
TO 'orders_app'@'%';

-- Không cấp CREATE USER, DROP TABLE, SUPER hay quyền global cho runtime.
~~~

Chỉ dùng đoạn này **sau khi đã thiết kế baseline grants**; nếu đã cấp rộng **orders.*** ở mục 9.1, cấp thêm quyền hẹp **không thu hẹp** quyền cũ. Muốn least privilege thật sự cần **REVOKE grants rộng trước**, theo change plan.

### 9.3 REVOKE và kiểm thử quyền

~~~sql
-- Chỉ áp dụng khi có change approval và xác nhận account scope.
-- Ví dụ: bỏ quyền DML của tài khoản báo cáo nếu đã cấp nhầm.
REVOKE INSERT, UPDATE, DELETE
ON orders.*
FROM 'orders_reporting_ro'@'%';

-- Đăng nhập với chính account và xem grant hữu hiệu:
SHOW GRANTS FOR CURRENT_USER();

-- Kiểm tra danh tính thực sự đang được server xác thực:
SELECT USER(), CURRENT_USER(), DATABASE();
~~~

**Lưu ý:** REVOKE có thể lỗi nếu privilege chưa từng được cấp ở cùng scope, hoặc quyền vẫn tới từ một grant khác. Đánh giá tổng thể grants theo engine, không nghĩ rằng một REVOKE đảm bảo hết quyền khi còn global grants hoặc database-level grants rộng.

### 9.4 Các lỗi MySQL thường thấy

| Lỗi | Ý nghĩa thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| **ERROR 1045 (28000) Access denied** | Sai password/account host, thiếu auth tương thích | Username, password, user@host, plugin/SSL |
| **ERROR 1044 (42000) Access denied to database** | Account không đủ quyền database | SHOW GRANTS; dùng standard account đúng scope |
| **ERROR 1142 command denied** | Không có quyền thao tác bảng | GRANT SELECT/DML theo table |
| **ERROR 1040 Too many connections** | Pool/concurrency vượt giới hạn engine | Metrics RDS, Hikari maxPoolSize, app replicas |
| **ERROR 2003 Can't connect to server** | TCP/network/whitelist/endpoint sai | DNS, port, VPC, SG, whitelist |

Một account **standard chỉ có login mặc định** không đủ để tạo database hoặc sửa schema. Không giải quyết bằng cách chạy app dưới privileged account; hãy cấp quyền đúng hoặc dùng migration role riêng.

## 10. PostgreSQL: quyền theo database, schema và object

PostgreSQL có mô hình **role**, **database**, **schema**, **tables**, **sequences**. Một người dùng đăng nhập được database nhưng vẫn gặp **permission denied for schema app** nếu thiếu USAGE/CREATE phù hợp.

### 10.1 Tách quyền ứng dụng và migration

Giả sử RDS PostgreSQL có database **orders**, schema **app** và ba DB roles đã được tạo an toàn:

- **orders_app:** chỉ thực hiện DML.
- **orders_report_ro:** chỉ đọc các bảng cần thiết.
- **orders_migrator:** chủ sở hữu hoặc role thực thi migrations, có quyền DDL trên schema app.

~~~sql
-- Kết nối bằng role có quyền quản lý grants, trong môi trường lab.
-- Database orders và schema app phải tồn tại.

GRANT CONNECT ON DATABASE orders
TO orders_app, orders_report_ro, orders_migrator;

GRANT USAGE ON SCHEMA app
TO orders_app, orders_report_ro;

GRANT USAGE, CREATE ON SCHEMA app
TO orders_migrator;

GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA app
TO orders_app;

GRANT SELECT
ON ALL TABLES IN SCHEMA app
TO orders_report_ro;

-- Cho những ứng dụng dùng sequences để tạo khóa:
GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA app
TO orders_app;
~~~

Các quyền **ON ALL TABLES** áp dụng cho **những bảng hiện tại** trong schema, không tự cấp quyền cho bảng mới do migration tạo sau này. Dùng **ALTER DEFAULT PRIVILEGES** với đúng **owner/role sẽ CREATE object**:

~~~sql
-- Chỉ có hiệu lực cho các bảng tương lai được tạo bởi orders_migrator
-- trong schema app (hoặc role được quy định), không cho mọi owner.
ALTER DEFAULT PRIVILEGES
FOR ROLE orders_migrator
IN SCHEMA app
GRANT SELECT, INSERT, UPDATE, DELETE
ON TABLES TO orders_app;

ALTER DEFAULT PRIVILEGES
FOR ROLE orders_migrator
IN SCHEMA app
GRANT SELECT ON TABLES TO orders_report_ro;

ALTER DEFAULT PRIVILEGES
FOR ROLE orders_migrator
IN SCHEMA app
GRANT USAGE, SELECT ON SEQUENCES TO orders_app;
~~~

**Không copy nguyên SQL khi schema app chưa tồn tại hoặc roles không đúng owner.** Mô hình ownership của PostgreSQL ảnh hưởng ALTER/DROP; quyền DML của app không có nghĩa app được thay schema. Nếu tổ chức dùng default schema **public**, cần kiểm tra public schema privileges và policies phiên bản engine, tránh giả định PUBLIC có quyền CREATE theo mọi PostgreSQL version.

### 10.2 Kiểm tra PostgreSQL quyền thực tế

~~~sql
-- Chạy trên kết nối hiện tại; chủ yếu là truy vấn đọc.
SELECT current_user, current_database(), inet_client_addr(), inet_server_addr();

-- Kiểm tra quyền của chính caller trên schema/table thực tế:
SELECT has_schema_privilege(current_user, 'app', 'USAGE') AS can_use_app_schema;

-- Table giả định app.purchase_orders:
SELECT has_table_privilege(current_user, 'app.purchase_orders', 'SELECT') AS can_read_orders;

-- Dùng psql để kiểm tra role/schema grants ở lab:
-- \du
-- \dn+
-- \dp app.*
~~~

**inet_client_addr()** là IP mà PostgreSQL server nhìn thấy cho session hiện tại, giúp kiểm chứng source IP; có thể trả NULL cho kết nối local/đặc thù, và proxy sẽ làm đổi nguồn nhìn thấy. Không dùng một IP trong log để suy luôn đường mạng của mọi Pod/client.

### 10.3 Khác biệt về privileged account

RDS PostgreSQL có thể tạo **nhiều privileged accounts** thông qua Console/API, còn RDS MySQL chỉ có một privileged account trong mô hình chuẩn. Tuy vậy privileged PostgreSQL **không giống superuser của self-managed PostgreSQL**: các system operations/bảng hệ thống được Alibaba Cloud bảo vệ và có những giới hạn riêng.

Với app, không bao giờ cần privileged chỉ để SELECT/INSERT. Nếu migration cần ALTER TABLE, hãy thiết kế owner/migrator đúng. Tránh lạm dụng **GRANT ALL PRIVILEGES ON DATABASE** vì nó không tự giải quyết schema/table grants theo cách người mới thường nghĩ.

## 11. TLS/SSL: bảo vệ thông tin khi truyền qua mạng

**Đường VPC riêng không tự mã hóa SQL traffic.** Với dữ liệu tài chính/khách hàng hoặc yêu cầu tuân thủ, hãy dùng **TLS**, xác minh chứng thư máy chủ và đặt quy trình rotation.

### 11.1 Các chế độ xác minh

| Chế độ | Mô tả | Mức bảo vệ |
| --- | --- | --- |
| **DISABLED/disable** | Không mã hóa | Không phù hợp với dữ liệu nhạy cảm |
| **PREFERRED/prefer** | Có thể fallback sang không mã hóa tùy client/server | Không cam kết TLS |
| **REQUIRED/require** | Bắt buộc TLS nhưng không chắc xác minh server certificate | Tốt hơn plaintext nhưng cần bổ sung server identity validation |
| **VERIFY_CA/verify-ca** | TLS + xác minh CA | Bảo vệ tốt hơn trước giả mạo server |
| **VERIFY_IDENTITY/verify-full** | TLS + CA + hostname identity | Ưu tiên khi chứng thư và endpoint tương thích |

### 11.2 Bật TLS trên RDS MySQL

Theo tài liệu RDS MySQL cập nhật **13/10/2026**, **SSL encryption mặc định tắt** trên những instance thuộc phạm vi tài liệu. Bật tại:

1. **RDS Console → Instance → Data Security → SSL**.
2. Kiểm tra MySQL version, minor engine version, edition và **endpoint được TLS bảo vệ**.
3. Bật SSL, có thể chọn **Forceful Encryption** nếu version hỗ trợ và đã kiểm thử client.
4. Tải **CA certificate chain** và cấu hình client xác minh.
5. Kiểm thử kết nối TLS trong lab trước khi bật bắt buộc trên production; lên lịch maintenance nếu thao tác gây restart/switchover.

**Thận trọng:** bật/tắt SSL trên các engine/edition có thể gây **restart hoặc primary/secondary switchover**; cập nhật chứng thư ở các MySQL version cũng có thể gây restart. Chứng thư có hạn sử dụng, cần chủ động renewal và kiểm tra app tự reconnect. Nếu instance có read-only replicas, việc bật SSL cho primary không nhất thiết tự bật trên từng replica.

### 11.3 MySQL CLI: kết nối kiểm tra TLS

~~~bash
# Thực hiện trên ECS/bastion được cho phép, không ghi mật khẩu vào dòng lệnh.
# Thay hostname/path bằng giá trị thật sau khi tải CA từ RDS Console.
mysql \
  --host=<RDS_INTERNAL_HOST> \
  --port=3306 \
  --user=orders_app \
  --password \
  --ssl-mode=VERIFY_IDENTITY \
  --ssl-ca=/etc/rds-certs/ApsaraDB-CA-Chain.pem \
  orders
~~~

Đây là ví dụ sử dụng MySQL CLI hỗ trợ **--ssl-mode**. Chế độ VERIFY_IDENTITY thất bại nếu hostname trong certificate không khớp; **đừng “sửa” bằng cách bỏ xác minh**, hãy dùng đúng endpoint/chứng thư và cấu hình CA. Trong session, kiểm tra:

~~~sql
SHOW STATUS LIKE 'Ssl_cipher';
SHOW STATUS LIKE 'Ssl_version';
~~~

**Ssl_cipher không rỗng** là dấu hiệu kết nối đang mã hóa. Nếu triển khai Java/Spring Boot, cần dùng JDBC driver hỗ trợ **sslMode=VERIFY_IDENTITY** và truststore/CA tương ứng.

### 11.4 PostgreSQL SSL và client verification

Với RDS PostgreSQL, cấu hình SSL tại trang **Data Security/SSL** theo edition/engine; tải CA chain và sử dụng client **sslmode=verify-full** khi hostname match.

~~~bash
# Đọc ở terminal dành cho quản trị đã cấp quyền.
# psql sẽ yêu cầu nhập mật khẩu khi cần theo cơ chế auth.
psql "host=<RDS_INTERNAL_HOST> \
port=5432 \
dbname=orders \
user=orders_app \
sslmode=verify-full \
sslrootcert=/etc/rds-certs/ApsaraDB-CA-Chain.pem"
~~~

**Quan trọng:** bật SSL trên RDS PostgreSQL **chưa chắc tự buộc mọi client dùng TLS**; để chặn non-TLS còn cần chính sách bắt buộc SSL/ACL phù hợp. Tài liệu 10/2026 hướng dẫn các lựa chọn **client certificate ACL** hoặc cấu hình managed **pg_hba.conf** theo tính năng được hỗ trợ, có thể ảnh hưởng sẵn sàng tạm thời. Không tự chỉnh pg_hba.conf trên host managed như server tự dựng; dùng đúng giao diện/chu trình dịch vụ cung cấp.

## 12. Ứng dụng Spring Boot: kết nối RDS mà không lộ credentials

Ứng dụng **orders-api** nên nhận configuration từ secret store/CI runtime, không từ Git:

~~~yaml
# application.yml minh họa. Chỉ chứa URL/username dạng biến môi trường.
# Chưa có secret thực tế ở đây.
spring:
  datasource:
    url: jdbc:mysql://<RDS_INTERNAL_HOST>:3306/orders?sslMode=VERIFY_IDENTITY
    username: placeholder-orders-app
    password: placeholder-replace-through-secret-injection
    hikari:
      maximum-pool-size: 10
      minimum-idle: 2
      connection-timeout: 30000
      validation-timeout: 5000

management:
  endpoint:
    health:
      probes:
        enabled: true
~~~

**Đây là mẫu cấu trúc, không phải application.yml dùng nguyên xi**. Trong production, các giá trị datasource **được inject bằng environment variables hoặc secret manager**; không commit literal password vào YAML. JDBC **VERIFY_IDENTITY** cần **trusted CA certificate/Java truststore** tương thích; chỉ thêm query parameter không đủ nếu JVM chưa tin chứng thư RDS. Với PostgreSQL, JDBC URL khác và dùng sslmode=verify-full cùng cấu hình CA tương ứng.

### 12.1 Bài toán pool connections khi scale

Giả sử orders-api có **20 Pods** trên ACK, mỗi Pod có **Hikari maximumPoolSize=10**:

~~~text
20 Pods × 10 connections/Pod = tối đa khoảng 200 DB connections

Nếu HPA tăng lên 60 Pods:
60 × 10 = tối đa khoảng 600 DB connections
~~~

Đó chưa kể admin sessions, batch workers, replication/system connections và connection leaks. RDS instance có **max_connections giới hạn theo engine/instance class**. Khi Pod autoscale, phải lập budget tổng connections và có thể cân nhắc database proxy hoặc pool chính sách phù hợp.

**Readiness và liveness:** API có thể cần readiness phụ thuộc RDS nếu không phục vụ được request khi DB outage. Nhưng không nên để liveness probe phụ thuộc DB theo cách khiến **toàn bộ Pods bị restart** trong lúc RDS failover, tạo thác kết nối mới. Tối ưu timeout/retry/circuit breaker theo SLO.

### 12.2 Java/Spring Boot security checklist

- Cấu hình **JDBC URL dùng internal RDS hostname**, không dùng public hostname hoặc IP cố định nếu không cần.
- Inject password thông qua cơ chế được phê duyệt; hạn chế quyền xem env/log/secret trên container.
- Dùng database account **orders_app** và migration account riêng.
- Cấu hình TLS verify server identity và kiểm tra CA rotation.
- Thiết lập query timeout, statement timeout, pool size, retry policy và transaction isolation phù hợp.
- **PreparedStatement/ORM parameter binding** chống SQL injection, không nối chuỗi SQL từ input.
- Quan sát latency DB, slow queries, connection pool active/idle/waiting, 5xx và CPU RDS.

## 13. Kết nối từ ECS, ACK, Function Compute và môi trường quản trị

### 13.1 ECS cùng VPC

**Bài toán:** Spring Boot trên ECS 10.40.1.10 cần kết nối RDS MySQL.

1. Xác định region và VPC của ECS/RDS là cùng phạm vi; lấy RDS internal hostname/port trong Console.
2. Xác minh ECS **security group outbound** cho TCP 3306 và đường route/DNS.
3. Thêm **10.40.1.10/32** vào RDS whitelist, hoặc cân nhắc **RDS SG association** cho ECS fleet nếu hỗ trợ.
4. Cấp database account standard **orders_app** với DML đúng database/schema.
5. Bật TLS và kiểm tra chứng thư trên client.
6. Kết nối từ chính ECS; xem app readiness, DB latency, logs và error codes.

**Không cần** cấp public IP cho RDS hoặc ECS chỉ để hai instance cùng VPC nói chuyện. Nếu ECS có EIP để phục vụ Internet, kết nối tới RDS internal endpoint vẫn đi theo mạng nội bộ nếu DNS/route đúng.

### 13.2 ACK: khác biệt Flannel, Terway và Pod churn

~~~mermaid
flowchart TB
  subgraph ACK["ACK Managed cluster trong VPC"]
    PF["Flannel Pod 172.XX.YY.ZZ"] --> NF["ECS worker private IP (SNAT)"]
    PT["Terway Pod 10.40.5.50"] --> NT["VPC Pod IP"]
  end
  NF --> RDS["RDS internal endpoint + whitelist"]
  NT --> RDS
~~~

| CNI | RDS thường nhìn thấy | Whitelist nên thiết kế |
| --- | --- | --- |
| **Flannel** | ECS worker private IP | Node pool private CIDR hoặc ECS group phù hợp |
| **Terway** | Pod private/VPC IP | Pod vSwitch/CIDR chuyên dụng hoặc IP Pod đã xác minh |
| **Terway kết hợp cấu hình đặc biệt** | Phụ thuộc SNAT/NAT/sidecar/proxy | **Đo actual source IP** trước, không suy đoán |

Khi node pool auto scale, những **worker ECS private IP mới** có thể không nằm trong whitelist/SG cũ. Khi Terway Pod reschedule sang vSwitch khác, source IP có thể đổi. Với production:

- Dùng **dedicated node/pod subnets** để CIDR đủ hẹp và ổn định.
- Bảo đảm đã whitelist tất cả vSwitch thực sự có thể schedule workload, không mở toàn VPC không cần thiết.
- Tách namespace/service accounts và DB roles theo service; network permission không thay auth.
- Nếu dùng ECI/ACS serverless Pods, kiểm tra mode và source network thực tế theo tài liệu trước khi chọn whitelist.

### 13.3 Function Compute trong VPC

Theo tài liệu FC cập nhật **09/2026**, để Function Compute gọi **RDS internal endpoint**, phải:

1. Chọn **cùng region**, gắn function vào **VPC và vSwitch** có đường tới RDS.
2. Cho network/security group tương ứng truy cập database port.
3. Đưa **CIDR của vSwitch được cấu hình cho function** vào RDS IP whitelist theo hướng dẫn FC; không whitelist một IP instance tạm rồi coi bất biến.
4. Cấu hình **RDS internal hostname**, port, DB username, secret/password và TLS.
5. Đặt **concurrency limit** và database connection strategy để ngăn connection storm khi function scale.

Nếu FC cố tình gọi RDS public endpoint, tài liệu đề nghị dùng **static public egress IP** rồi whitelist IP đó. Đây là trường hợp ngoại lệ; khi có thể, nên dùng VPC private connection để giảm bề mặt công khai.

### 13.4 DMS, bastion và VPN cho quản trị

**Data Management (DMS)** là công cụ thao tác DB qua quản trị có kiểm soát, phù hợp review SQL, approval và auditing. Nếu dùng DMS/DTS/DAS, RDS có thể có system whitelist groups phục vụ dịch vụ; kiểm tra owner/trách nhiệm trước khi xóa.

Nếu dùng **bastion ECS** trong cùng VPC:

- Giới hạn quyền truy cập bastion qua VPN và xác thực quản trị.
- Chỉ whitelist **private IP của bastion** ở RDS, không mở toàn văn phòng nếu không cần.
- Chạy DB client từ bastion bằng standard/read-only account khi chỉ tra cứu.
- Ghi audit và giới hạn thời gian truy cập đặc quyền.

Nếu DBA cần làm việc từ văn phòng qua Internet, ưu tiên **VPN/Express Connect hoặc DMS** trước khi yêu cầu RDS public endpoint. Nếu public endpoint là bắt buộc, dùng public egress IP tĩnh/32, TLS verify, quyền DB riêng, change window, thu hồi public endpoint sau khi kết thúc.

## 14. Chẩn đoán lỗi kết nối theo từng tầng

Khi ứng dụng nói **“không kết nối được database”**, đừng đổi whitelist trước khi biết lỗi nằm ở đâu.

### 14.1 Quy trình chẩn đoán an toàn

~~~mermaid
flowchart TD
  START["Ứng dụng kết nối RDS thất bại"] --> DNS{"Resolve internal hostname?"}
  DNS -->|Không| FIXDNS["Kiểm tra DNS / VPC / private endpoint"]
  DNS -->|Có| TCP{"TCP port mở được?"}
  TCP -->|Không| FIXTCP["Route, SG, whitelist, port, RDS trạng thái"]
  TCP -->|Có| TLS{"TLS handshake và verify certificate OK?"}
  TLS -->|Không| FIXTLS["RDS SSL, CA, hostname, client mode"]
  TLS -->|Có| AUTH{"DB authentication thành công?"}
  AUTH -->|Không| FIXAUTH["User/password, host mapping, rotation, DB role"]
  AUTH -->|Có| PRIV{"SQL query có quyền?"}
  PRIV -->|Không| FIXPRIV["SHOW GRANTS / PostgreSQL schema privileges"]
  PRIV -->|Có| APP["Kiểm tra SQL, pool, latency và app logic"]
~~~

Lưu ý: một số lỗi **whitelist** có thể xuất hiện như timeout, connection reset hoặc lỗi driver khác nhau tùy engine/proxy/route. Sơ đồ chỉ là hướng ưu tiên kiểm tra, không phải quy định mã lỗi duy nhất cho mỗi tầng.

### 14.2 Công cụ chỉ đọc để kiểm tra endpoint và port

~~~bash
# Chạy trên đúng máy/Pod hoặc bastion có quyền, KHÔNG nhầm máy local.
# Thay endpoint bằng hostname nội bộ thật của RDS.

nslookup <RDS_INTERNAL_HOST>

# Linux khi có netcat:
nc -vz <RDS_INTERNAL_HOST> 3306

# PostgreSQL:
nc -vz <RDS_INTERNAL_HOST> 5432
~~~

Trên Windows PowerShell:

~~~powershell
# Chỉ kiểm tra TCP reachability; không xác thực DB.
Resolve-DnsName <RDS_INTERNAL_HOST>
Test-NetConnection -ComputerName <RDS_INTERNAL_HOST> -Port 3306
~~~

**Có TCP connect không chứng minh SQL login được hoặc quyền đủ**. Không dựa vào ICMP ping vì nhiều managed endpoints/firewalls chặn ICMP trong khi TCP service vẫn hoạt động. Một lệnh chạy trên laptop qua VPN có thể có **source IP khác** lệnh chạy trên Pod.

### 14.3 Lệnh DB tự kiểm tra

Với MySQL, khi đã xác thực:

~~~sql
SELECT USER(), CURRENT_USER(), DATABASE();
SHOW GRANTS FOR CURRENT_USER();
SHOW STATUS LIKE 'Ssl_cipher';
SHOW STATUS LIKE 'Ssl_version';
SELECT 1;
~~~

Với PostgreSQL:

~~~sql
SELECT current_user, current_database(), inet_client_addr(), inet_server_addr();
SELECT current_setting('ssl') AS server_ssl_setting;
SELECT 1;
~~~

**server_ssl_setting = on** chỉ nói server hỗ trợ SSL, **không chứng minh session hiện tại đang được mã hóa**. Với PostgreSQL, kiểm tra trạng thái mã hóa qua **pg_stat_ssl** theo quyền hiện có:

~~~sql
SELECT pid, ssl, version, cipher
FROM pg_stat_ssl
WHERE pid = pg_backend_pid();
~~~

### 14.4 Các tình huống lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra ưu tiên |
| --- | --- | --- |
| DNS không resolve RDS internal hostname | DNS/VPC config, nhập sai hostname | RDS Console, VPC DNS, runtime resolver |
| TCP timeout tới 3306/5432 | Khác VPC/region, route, SG, whitelist | Network topology, client source IP và target port |
| Vừa thêm whitelist vẫn lỗi | Propagation delay hoặc thêm sai source IP | Đợi khoảng 1 phút, đối chiếu IP thực |
| ECS public IP đã whitelist nhưng vẫn bị chặn | Client dùng RDS internal endpoint, source là **private ECS IP** | Đổi sang private IP source phù hợp |
| ACK Flannel Pod không vào được RDS | Đã whitelist **Pod IP** thay vì **node IP** | Xác minh CNI, node SNAT, client source |
| ACK Terway sau reschedule thì lỗi | Pod đổi private IP/vSwitch | Kiểm tra Pod CIDR và vSwitch mới |
| FC sau scale bị connection timeout | VPC/vSwitch whitelist thiếu hoặc RDS max_connections | FC network, CIDR, concurrency, RDS metrics |
| MySQL ERROR 1045 | Sai DB username/password/host-part | Account, secret, password rotation |
| MySQL ERROR 1044/1142 | Có login nhưng thiếu CREATE/SELECT/DML | SHOW GRANTS đúng account |
| PostgreSQL permission denied for schema | Thiếu USAGE schema | Schema grants và default privileges |
| PostgreSQL permission denied for relation | Thiếu SELECT/INSERT trên table | Table owner, grants và search_path |
| SSL handshake error | CA sai, hostname mismatch, TLS version | Certificate chain, endpoint, driver |
| TLS required nhưng client cấu hình prefer | Client fallback hoặc bị server từ chối | Chuyển VERIFY_IDENTITY/verify-full, cấu hình trust |
| Chỉ production bị lỗi khi deploy nhiều Pod | Pool tổng vượt max_connections | Hikari pool × replicas, active sessions |
| Kết nối gián đoạn sau RDS failover | Driver/connection pool giữ DNS/IP cũ, TCP reset | DNS TTL, reconnect policy, RDS event history |
| Chỉ DMS hoặc DTS lỗi sau sửa whitelist | Xóa system group phục vụ dịch vụ | Kiểm tra group dms/dts/hdm_security_ips |

**Không khắc phục bằng cách thêm 0.0.0.0/0, tạo admin DB user cho API hoặc tắt TLS verification**. Mỗi workaround đó có thể biến lỗi availability thành sự cố bảo mật lớn hơn.

## 15. Monitoring, audit và quyền quản trị

### 15.1 Những telemetry nên theo dõi

| Lớp | Nguồn/metric | Tác dụng |
| --- | --- | --- |
| Cloud management | ActionTrail, RDS Event History | Ai sửa whitelist, endpoint, DB account và SSL settings |
| SQL audit | DAS SQL Explorer and Audit nếu edition/region hỗ trợ | Truy vết user, source IP, SQL bất thường |
| Engine logs | Error logs, slow query logs, connection errors | Password fail, slow SQL, lock contention |
| RDS metrics | CPU, memory, connections, IOPS, network, storage | Capacity và hiệu năng |
| ECS/ACK/FC | App log, connection pool, error rates, latency | Nhận biết lỗi do client hoặc autoscaling |
| Security | RAM permissions review, credential rotation dates | Ngăn quyền quá rộng và credential lâu hạn |
| Cost | RDS instance/storage/backup, NAT/VPN, audit retention | Phát hiện chi phí tăng hoặc resource dư thừa |

Theo tài liệu RDS MySQL 2026, **SQL Explorer and Audit** có thể ghi thông tin SQL, account và source IP, nhưng cần **DAS Enterprise Edition** và region hỗ trợ. Không tự khẳng định log audit miễn phí hoặc có sẵn ở mọi RDS edition; kiểm tra pricing và retention.

### 15.2 Mẫu change request cho whitelist

~~~yaml
# Chỉ là phiếu thay đổi minh họa, KHÔNG phải cấu hình API thật.
request_id: CHG-2026-1130-001
environment: production
rds_instance: "<RDS_INSTANCE_ID>"
owner: team-orders
purpose: "Thêm vSwitch mới của orders-api"
source_ip_or_cidr:
  - "10.40.3.0/24"
connection: "internal"
db_account: "orders_app"
approval:
  - platform
  - security
verification:
  approved_client: "TCP + TLS + SELECT 1 thành công"
  denied_client: "Nguồn không được duyệt vẫn thất bại"
rollback: "Xóa CIDR mới sau khi khôi phục route/old node pool"
expires_review_date: "2027-02-01"
~~~

Áp một mẫu tương tự cho **database accounts**: ai tạo, quyền SQL, lý do, hạn dùng, rotation owner, tài khoản service phụ thuộc và test REVOKE/rollback. Với shared whitelist template, ghi thêm toàn bộ instances chịu ảnh hưởng.

### 15.3 Nguyên tắc phân quyền quản trị

- **Platform/SRE:** chỉ sửa RDS network/whitelist và instance operations theo tài nguyên được quản trị.
- **DBA:** quản lý privileged account, databases, migration grants, backup/restore theo quy trình.
- **Developer:** quyền đọc trạng thái instance cần thiết, kiểm thử SQL bằng standard account trong phạm vi dữ liệu.
- **Security/Auditor:** xem cấu hình, logs, account grants; giới hạn quyền đọc dữ liệu nhạy cảm.
- **CI/CD:** quyền migration hoặc lấy secrets trong change window được duyệt; không dùng một account admin toàn thời gian.

Nếu dùng RAM policy để cấp quyền RDS OpenAPI, chỉ cho API actions/resource cần thiết, không cấp toàn bộ RDS FullAccess hoặc AdministratorAccess cho pipeline ứng dụng chỉ cần deploy.

## 16. Sự cố bảo mật và khả năng khôi phục

### 16.1 Khi phát hiện whitelist quá rộng hoặc DB credential bị lộ

Giả sử RDS MySQL có public endpoint và IP whitelist vừa bị đổi thành 0.0.0.0/0.

**Pha 1 — Khoanh vùng:**

1. Xác nhận instance ID, region, public endpoint, whitelist groups/template và thời gian thay đổi.
2. Ghi evidence có giới hạn từ **ActionTrail/Event History/SQL audit** theo quy trình, tránh đưa password/PII vào chat.
3. Xem nguồn thay đổi (RAM role, CI, thao tác Console), đánh giá có credential/account nào bị lộ.

**Pha 2 — Chặn rủi ro:**

1. **Thay whitelist 0.0.0.0/0 bằng CIDR/IP được phê duyệt**; chuẩn bị đường quản trị hợp lệ để tránh tự khóa khỏi DB.
2. Nếu không cần Internet, **thu hồi public endpoint** theo quy trình của RDS/edition, có lưu ý SSL configuration và tác động restart.
3. Nếu nghi credential lộ, **rotate/reset DB account password**, thu hồi secret/STS liên quan và phân phối bí mật mới an toàn.
4. Nếu một account có DDL hoặc database-level quyền quá rộng, dùng **REVOKE** theo kế hoạch và kiểm tra ứng dụng không bị gián đoạn.

**Pha 3 — Phân tích và khôi phục:**

- Kiểm tra source IP SQL, user, statements đáng ngờ, bất thường dữ liệu hoặc xóa records.
- Đối chiếu backup/binlog/PITR của RDS theo edition để chọn recovery point nếu dữ liệu bị sai lệch.
- Đánh giá nghĩa vụ thông báo sự cố theo tổ chức/pháp luật áp dụng.
- Sửa IaC/pipeline/RAM permissions hoặc template nguồn để whitelist không bị mở lại.
- Thêm cảnh báo tự động khi tạo public endpoint, thêm 0.0.0.0/0, cấp privileged DB account hoặc tắt TLS.

**Thay password không phục hồi dữ liệu đã bị xóa.** Cần backup, binlog/PITR, kiểm thử restore và RPO/RTO phù hợp. Đối với hành động xóa public endpoint, một số thiết lập SSL trên public endpoint có thể cần tắt trước và gây restart; không thao tác vội trên production chưa có change window.

### 16.2 HA/failover không bảo đảm kết nối luôn sống

RDS HA có thể tự động chuyển primary/secondary khi lỗi, nhưng:

- TCP connections cũ có thể bị ngắt, ứng dụng cần reconnect.
- IP backend sau DNS endpoint có thể thay; **không hardcode IP**.
- Connection pool phải tự xử lý stale connections và backoff.
- TLS certificate/endpoint hostname verification phải tiếp tục đúng sau failover.
- SQL transaction đang dang dở cần kiểm tra kết quả trước khi retry để tránh **ghi trùng**.
- Trước khi đổi whitelist/VPC/network, cần xác định cả **read-only instances**, database proxy và endpoint phụ thuộc nếu đang dùng.

### 16.3 Chi phí và hiệu năng

Whitelists và DB accounts chủ yếu là **cơ chế kiểm soát**, không phải nơi tối ưu hóa tiền thuê RDS trực tiếp. Tuy nhiên quyết định mạng và vận hành có thể tác động:

| Quyết định | Tác động |
| --- | --- |
| Dùng private endpoint cùng region | Thường tốt hơn về latency và giới hạn bề mặt công khai |
| Kết nối cross-region qua CEN/VPN/Express Connect | Có phí mạng/dịch vụ và độ trễ thêm; đo trước |
| Mở public endpoint | Tăng diện tấn công; phí network phụ trợ tùy dịch vụ/đường truyền |
| Bật SQL Explorer/Audit | Có thể phát sinh phí DAS Enterprise/log retention |
| Bật TLS | Có overhead CPU/latency tùy workload; ưu tiên bảo vệ dữ liệu theo chính sách |
| Hikari pool quá lớn | Tăng sessions, memory DB, rủi ro Too many connections |
| Tách read-only/reporting workload | Có thể cải thiện isolation nhưng read replicas/proxy tính phí riêng |
| Duy trì bastion/VPN | Có thêm chi phí, đổi lại là kiểm soát remote access tốt hơn |

**Không lấy việc “public traffic của RDS không có một dòng billing riêng” làm lý do mở public endpoint.** Kiểm tra chi phí thực theo region, edition, network topology và các dịch vụ trung gian. Bảo mật và tuân thủ là ràng buộc nền tảng, không phải tùy chọn chỉ khi rẻ.

## 17. Bài thực hành: orders-api kết nối RDS qua mạng riêng

**Mục tiêu:** triển khai một ứng dụng thử trên ECS hoặc ACK trong Singapore, kết nối RDS MySQL bằng **internal endpoint**, chỉ cho phép những nguồn đã chỉ định, dùng **standard account** với quyền DML và chứng minh một client nằm ngoài whitelist bị từ chối.

### 17.1 Sơ đồ và cấu hình giả định

| Resource | Giá trị minh họa | Vai trò |
| --- | --- | --- |
| Region | ap-southeast-1 | Tất cả resource lab cùng region |
| VPC | vpc-orders-lab, 10.40.0.0/16 | Network isolation |
| vSwitch A | 10.40.1.0/24 | ECS orders-api A, private IP 10.40.1.10 |
| vSwitch B | 10.40.2.0/24 | ECS orders-api B, private IP 10.40.2.10 |
| RDS | rds-orders-lab | MySQL 8.x, HA nếu lab budget cho phép |
| RDS endpoint | private hostname do Console cấp | Không tự đặt IP RDS cố định |
| RDS port | 3306 | Kiểm tra thông số thực |
| DB | orders | Cơ sở dữ liệu demo |
| Accounts | orders_app, orders_reporting_ro | Tách ghi và đọc |
| Whitelist group | orders-app-vpc | Chứa private ECS IPs đã duyệt |
| Không được phép | ECS khác VPC hoặc ECS 10.40.9.30 | Test negative trong lab |
| Kết nối TLS | VERIFY_IDENTITY | Sử dụng CA chain đã tải |

**Chi phí:** nếu tạo ECS/RDS/VPN/ALB/CloudMonitor resource thực, có thể phát sinh phí dù không có request. Kiểm tra pricing, limit thời gian lab và cleanup procedure. Không dùng dữ liệu đơn hàng thật.

### 17.2 Phần A — Preflight mạng

1. Xem **VPC ID, region, vSwitch** của ECS và RDS; xác nhận hai resource cùng network được hỗ trợ.
2. Xem RDS **internal hostname và port** tại **Database Connection**.
3. Kiểm tra ECS security group có outbound TCP 3306; không mở inbound TCP 3306 trên ECS một cách vô nghĩa.
4. Ghi lại whitelist ban đầu **127.0.0.1**, kiểm tra public endpoint **chưa được cấp**.
5. Chạy **nslookup RDS hostname** từ ECS và so sánh với máy local để thấy sự khác biệt network context.
6. Chạy **nc -vz RDS_INTERNAL_HOST 3306** từ ECS trước khi đổi whitelist; ghi lại kết quả/lỗi theo thực tế.

**Lưu ý:** nếu RDS whitelist mặc định từ chối, kết quả TCP test có thể khác theo cách mạng trả lỗi. Không dùng ping như bằng chứng duy nhất.

### 17.3 Phần B — Cấu hình whitelist hẹp

1. Vào **Whitelist and SecGroup**, xác nhận đúng RDS instance ID và whitelist mode.
2. Tạo group **orders-app-vpc**, thêm **10.40.1.10/32** và **10.40.2.10/32**.
3. Không nhập **0.0.0.0/0**; đợi khoảng một phút để thay đổi lan truyền.
4. Từ ECS orders-api A, kiểm tra DNS + TCP và DB login sau khi tạo account.
5. Từ một ECS lab **không thuộc dải cho phép** và không thuộc RDS-authorized SG, thử cùng đường kết nối, xác nhận network admission bị từ chối.
6. Nếu dùng RDS SG association, kiểm tra **cả whitelist lẫn danh sách SG** — không được còn entry rộng.

### 17.4 Phần C — Tạo standard DB accounts

1. Dùng privileged DB account ở RDS Console để tạo **orders_app** và **orders_reporting_ro** dạng standard.
2. Tạo DB **orders** trong lab; chuẩn bị bảng purchase_orders với dữ liệu giả.
3. Cấp orders_app **SELECT, INSERT, UPDATE, DELETE** ở các bảng cần thiết.
4. Cấp orders_reporting_ro **SELECT** và không cấp INSERT/UPDATE/DELETE.
5. Truy vấn **SHOW GRANTS** để ghi nhận quyền. Tài khoản privileged chỉ dùng cho bước quản trị, không nhúng vào API.
6. Đặt mật khẩu vào secret store được duyệt; tuyệt đối không chèn password thật trong file bài tập hay CI logs.

Ví dụ bảng để kiểm thử:

~~~sql
-- Chỉ dành cho database orders trong lab,
-- chạy bằng migration role hoặc admin được cấp quyền DDL.
CREATE TABLE purchase_orders (
  id BIGINT PRIMARY KEY,
  customer_ref VARCHAR(50) NOT NULL,
  status VARCHAR(20) NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO purchase_orders (id, customer_ref, status)
VALUES (1001, 'demo-user-01', 'NEW');
~~~

**Không tạo database/table này trong production**; câu lệnh CREATE/INSERT cần role có quyền thích hợp. Với hệ thống thật, schema migrations phải versioned, rollback-ready và có backup.

### 17.5 Phần D — Kiểm thử ba lớp bảo vệ

| Test | Người gọi | Hành động | Kỳ vọng |
| --- | --- | --- | --- |
| N1 | ECS A được whitelist | TCP tới internal hostname | Đường mạng được chấp nhận |
| N2 | ECS không whitelist | TCP tới internal hostname | Bị chặn theo network policy |
| N3 | ECS A | MySQL login sai password | Authentication denied |
| P1 | ECS A với orders_app | SELECT purchase_orders | Thành công |
| P2 | ECS A với orders_app | INSERT purchase_orders | Thành công |
| P3 | ECS A với orders_app | DROP TABLE purchase_orders | Bị từ chối |
| P4 | ECS A với reporting_ro | SELECT purchase_orders | Thành công |
| P5 | ECS A với reporting_ro | UPDATE purchase_orders | Bị từ chối |
| T1 | ECS A với orders_app | Kết nối TLS VERIFY_IDENTITY | Handshake + certificate OK |
| T2 | ECS A với CA/hostname sai | Kết nối TLS VERIFY_IDENTITY | Thất bại, không fallback plaintext |
| O1 | Cloud admin đã được cấp quyền | Xem whitelist change history | Thấy thay đổi trong audit phù hợp |

Trong các test UPDATE/DROP để xác minh bị từ chối, hãy dùng **DB lab không chứa dữ liệu thật**. Không phát thử một câu lệnh hủy dữ liệu production rồi dựa vào hy vọng permission sẽ chặn.

### 17.6 Phần E — Test đường ACK và FC

**ACK Flannel:** với một Pod thử cùng VPC, ghi lại Node IP và Pod IP, so sánh source IP được PostgreSQL/MySQL logs quan sát khi có quyền. Thiết kế whitelist dựa trên **node IP** nếu Flannel SNAT theo mode thông thường.

**ACK Terway:** dùng Pod IP hoặc dải vSwitch Pod phù hợp, kiểm tra sau khi Pod reschedule; không whitelist Node IP theo thói quen khi server thực tế thấy Pod IP.

**FC VPC:** gắn function vào đúng VPC/vSwitch, whitelist vSwitch CIDR theo tài liệu FC, gọi một truy vấn SELECT 1 với credentials ngắn hạn, ghi nhận concurrency/pool connections. Không tạo hàng trăm invocations test cùng lúc trên RDS nhỏ.

### 17.7 Phần F — Dọn dẹp và bằng chứng bàn giao

- Lưu **sơ đồ VPC**, endpoint type, whitelist source IPs, owner của group, DB account/grant matrix.
- Chụp trạng thái **PASS/FAIL** của network/TLS/auth/SQL tests mà không lưu password.
- Ghi request ID, change ID, thời điểm và RDS event history/audit nếu có.
- Xóa/thu hồi các resource và credentials lab không dùng theo phê duyệt; giữ backup nếu cần phục hồi.
- Kiểm tra **RDS/ECS/storage/DAS/VPN/logging bill** còn phát sinh sau khi dừng bài.

## 18. Bài tập tình huống và đáp án gợi ý

### A. ECS chạy được, ACK bị timeout

RDS MySQL trong VPC orders chỉ whitelist **10.40.1.10/32** của ECS app. Đội chuyển API sang ACK với **Terway Pod** nhận IP **10.40.5.23**. Pod resolve RDS internal DNS được nhưng kết nối TCP tới port 3306 thất bại.

1. Tại sao ECS app kết nối được mà Pod không?
2. Thêm IP nào, hay CIDR nào, để Pod mới vẫn có thể scale/reschedule?
3. Vì sao không chỉ thêm private IP của ECS worker node?
4. Cần kiểm tra thêm thành phần nào ngoài whitelist?

**Gợi ý:** Terway thường dùng **Pod private IP**, nên nguồn 10.40.5.23 không thuộc whitelist ECS 10.40.1.10. Dùng Pod CIDR/vSwitch chuyên dụng nhỏ nhất phù hợp, kiểm tra CNI, route, SG, RBAC/secret, TLS và quyền SQL.

### B. Function Compute nhận 1040 Too many connections

Một FC worker xử lý sự kiện OSS, có **peak 150 concurrent function instances**. Mỗi instance tạo **connection pool tối đa 8**. RDS nhỏ có giới hạn connections và còn phục vụ API 24/7.

1. Tính cận trên số kết nối có thể sinh từ FC.
2. Vì sao mở whitelist rộng hơn không sửa được lỗi?
3. Đề xuất concurrency limit, connection reuse/pooling/proxy, queue và metrics.
4. Nêu phương án bảo vệ dữ liệu khi sự kiện được xử lý lại.

**Gợi ý:** 150 × 8 = **1.200 connections tiềm năng** chưa kể API và admin. Cần sizing RDS/pool, throttle và idempotency; whitelist chỉ kiểm soát nguồn.

### C. Tài khoản báo cáo xóa nhầm dữ liệu

Ban đầu đội dùng một **privileged MySQL account** cho cả API, báo cáo và database migration. Một truy vấn báo cáo bị SQL injection và thực thi DELETE lên orders.

1. Nguyên nhân gốc ở những lớp nào?
2. Thiết kế ba DB accounts thay thế và grant matrix.
3. Có nên cấp chỉ SELECT cho báo cáo ở database level hay table-level?
4. RAM role của ECS có tự giới hạn SQL DELETE của DB privileged account không?
5. Kế hoạch kiểm toán, khôi phục và rotation thế nào?

**Gợi ý:** tách **orders_reporting_ro**, **orders_app**, **orders_migrator**, dùng prepared statements, RBAC/secret store và backup/PITR. RAM quyền quản lý instance khác SQL GRANT.

### D. PostgreSQL đăng nhập được nhưng không đọc bảng

Account **orders_report_ro** đăng nhập database orders, nhưng truy vấn **SELECT * FROM app.purchase_orders** trả **permission denied for schema app**.

1. Cấp quyền gì lên database, schema và table?
2. Tại sao GRANT CONNECT chưa đủ?
3. Nếu Flyway tạo bảng mới sau đó, tại sao báo cáo vẫn có thể không đọc được?
4. ALTER DEFAULT PRIVILEGES phải tham chiếu role nào?

**Gợi ý:** CONNECT trên database, USAGE trên schema, SELECT trên table; default privileges phải cấu hình cho **owner/migrator thực tạo bảng mới**.

### E. Public endpoint và thay đổi whitelist

Một RDS MySQL instance có public endpoint do nhóm DBA mở cho một lần bảo trì; whitelist vô tình chứa **0.0.0.0/0**. Sau bảo trì người vận hành chỉ đổi mật khẩu DBA nhưng không thu hồi endpoint.

1. Dữ liệu có tự động bị lộ chỉ vì whitelist mở không? Rủi ro tăng ở những bước nào?
2. Vì sao đổi password không thay được nhu cầu thu hẹp mạng?
3. Nêu kế hoạch containment có rollback và kiểm tra audit.
4. Nếu tắt SSL trên public endpoint có thể gây restart, cần tổ chức change thế nào?

**Gợi ý:** whitelist mở không bỏ được SQL auth nhưng tăng bề mặt tấn công, credential stuffing và lỗi cấu hình khác; thu hẹp whitelist, bỏ public endpoint khi không cần, kiểm tra TLS và audit.

### F. Failover đổi backend IP

Một ứng dụng kết nối RDS bằng IP số thay vì endpoint DNS. Sau khi RDS HA switchover, mọi phiên DB mới đều lỗi.

1. Vì sao dùng internal DNS endpoint tốt hơn IP?
2. Những yếu tố nào của connection pool/retry/DNS TTL cần kiểm tra?
3. Retry một transaction đặt hàng có thể tạo ra side effect lặp không?
4. Có cần mở lại whitelist toàn Internet khi xảy ra failover?

**Gợi ý:** không mở whitelist. Dùng đúng RDS hostname, kiểm soát reconnect/backoff và idempotency key cho giao dịch.

## 19. Checklist production

- [ ] RDS sử dụng **VPC**, có **internal endpoint**; public endpoint tắt nếu không có yêu cầu được phê duyệt.
- [ ] Đã xác minh **region/VPC/vSwitch/routes/DNS** của ECS/ACK/FC và RDS.
- [ ] Whitelist chỉ có **IP/CIDR nguồn thật** được duyệt; không có **0.0.0.0/0**.
- [ ] Đã xác định đúng **ECS private IP**, **ACK Flannel node IP**, **ACK Terway Pod IP**, **FC vSwitch CIDR** theo mode thực tế.
- [ ] Nếu RDS SG association được dùng, kiểm tra toàn bộ ECS members và **cả IP whitelist song song**.
- [ ] Có quy trình add-first/verify/remove-old khi chuyển vSwitch, node pools, VNets/VPCs.
- [ ] Default/system whitelist groups được ghi nhận; không xóa dms/dts/hdm_security_ips tùy tiện.
- [ ] Database privileged account chỉ dùng admin; ứng dụng dùng **standard accounts riêng**.
- [ ] App có đúng SQL grants; báo cáo read-only; schema migrations dùng account riêng.
- [ ] Trên PostgreSQL đã xét **CONNECT + SCHEMA USAGE + TABLE/SEQUENCE grants + DEFAULT PRIVILEGES**.
- [ ] Password/secret không xuất hiện trong Git, Docker image, CI logs hoặc command history.
- [ ] Có **credential rotation/offboarding** và cơ chế restart/reload pool an toàn.
- [ ] TLS đã bật và client xác minh **CA/hostname**, không dựa vào prefer nếu yêu cầu mã hóa bắt buộc.
- [ ] Có kế hoạch certificate renewal và change window với thao tác SSL gây restart/switchover.
- [ ] App dùng internal DNS hostname, hỗ trợ reconnect/failover và idempotent retries.
- [ ] Đã tính **tổng DB connections = số replicas × maxPoolSize** cộng client khác.
- [ ] Có RDS event history, CloudMonitor và SQL audit theo edition/region khi cần.
- [ ] Có incident runbook cho **whitelist 0.0.0.0/0, public endpoint, credential leak, SQL misuse**.
- [ ] Backup/PITR và restore đã được kiểm tra theo **RPO/RTO**, không coi HA là backup.
- [ ] Chi phí RDS, read replicas/proxy, network phụ trợ, DAS auditing, SLS và bastion/VPN đã vào budget.

## 20. Tài liệu chính thức

Các liên kết sau là nguồn tra cứu Alibaba Cloud với thông tin được đối chiếu đến **11/2026**. Khi sử dụng thật, kiểm tra lại **engine, instance class, edition, region, API version và giới hạn**:

- [ApsaraDB RDS for MySQL — Configure IP address whitelist](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-an-ip-address-whitelist-for-an-apsaradb-rds-for-mysql-instance) — default whitelist, nguồn IP ECS/ACK, nhóm và cấu hình.
- [RDS MySQL — Common whitelist issues](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/whitelist-common-cases-and-issues) — 127.0.0.1, 0.0.0.0/0, propagation delay và enhanced mode.
- [RDS PostgreSQL — Configure IP address whitelist](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/configure-an-ip-address-whitelist-for-an-apsaradb-rds-for-postgresql-instance-1) — default whitelist, giới hạn và nguồn IP.
- [RDS MySQL — Configure ECS Security Groups](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/set-security-group) — security-group authorization và quan hệ với whitelist.
- [RDS MySQL — Whitelist templates](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/whitelist-template) — templates, propagation và blast radius.
- [RDS MySQL — Request or release a public endpoint](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/apply-for-or-release-a-public-endpoint-for-an-apsaradb-rds-for-mysql-instance) — internal vs public, hostname và TLS caveats.
- [RDS MySQL — Connect to an RDS instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/how-do-i-connect-to-an-apsaradb-rds-instance) — network type và private/public access.
- [ECS — Connect over internal network](https://www.alibabacloud.com/help/en/ecs/user-guide/internal-network) — kết nối ECS/RDS nội vùng và VPC.
- [Function Compute — Access RDS via VPC](https://www.alibabacloud.com/help/en/functioncompute/how-does-function-compute-access-rds-1) — FC VPC connection và DB accounts.
- [Function Compute — Add database whitelist for FC](https://www.alibabacloud.com/help/en/functioncompute/how-to-configure-an-ip-address-whitelist-when-i-access-a-database) — vSwitch CIDR và static public egress IP.
- [RDS MySQL — Create database accounts](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/create-an-account-on-an-apsaradb-rds-for-mysql-instance) — privileged/standard accounts.
- [RDS MySQL — Account permissions](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/account-permissions) — grants theo account type.
- [RDS PostgreSQL — Create accounts and databases](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/create-a-database-and-an-account-on-an-apsaradb-rds-for-postgresql-instance) — privileged/standard accounts.
- [RDS PostgreSQL — Account permissions](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/account-permissions-1) — scope quyền và giới hạn của managed role.
- [RDS MySQL — Enable SSL encryption](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-a-cloud-certificate-to-enable-ssl-encryption) — certificates, force SSL, engine requirements và restart.
- [RDS PostgreSQL — Enable SSL encryption](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/configure-ssl-encryption-for-an-apsaradb-rds-for-postgresql-instance) — TLS và xác minh CA.
- [RDS PostgreSQL — Enforce client SSL](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/forcefully-enable-ssl-connections-on-the-client) — ACL/pg_hba configuration theo tính năng.
- [RDS MySQL — Best practices for data security](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/best-practices-for-data-security) — auditing, network isolation, encryption và backup.
- [RDS MySQL — SQL Explorer and Audit](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-sql-explorer-and-audit-feature-on-an-apsaradb-rds-for-mysql-instance) — DAS Enterprise audit theo edition/region.
- [PostgreSQL — GRANT](https://www.postgresql.org/docs/current/sql-grant.html) và [ALTER DEFAULT PRIVILEGES](https://www.postgresql.org/docs/current/sql-alterdefaultprivileges.html) — ngữ nghĩa SQL của schema/table và quyền cho object tạo mới.



