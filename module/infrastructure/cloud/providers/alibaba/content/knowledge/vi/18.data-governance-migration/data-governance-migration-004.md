# Thiết kế quyền và kết nối mạng cho tác vụ DTS trên Alibaba Cloud

Khi một doanh nghiệp chuyển cơ sở dữ liệu MySQL từ máy chủ riêng sang **ApsaraDB RDS**, hoặc đồng bộ dữ liệu đơn hàng từ RDS sang hệ thống phân tích, **Data Transmission Service (DTS)** cần truy cập cả nguồn và đích. Một tác vụ có thể thất bại dù địa chỉ và mật khẩu đều đúng: DTS chưa có quyền RAM để xem instance, dải IP của DTS chưa được cho phép qua firewall, route VPC chưa thông, hoặc database account thiếu quyền đọc binlog/ghi bảng. Ngược lại, việc mở toàn bộ mạng và cấp tài khoản quản trị để “cho kết nối chạy được” tạo ra rủi ro lộ dữ liệu và thay đổi ngoài phạm vi.

Bài thuộc chương **Quản trị và di chuyển dữ liệu** của mô-đun **CLOUD_PROVIDERS_ALIBABA**. Bối cảnh là xây dựng, vận hành ứng dụng trên Alibaba Cloud bằng **VPC, ECS, RDS, OSS, RAM, VPN Gateway/CEN** và các dịch vụ phân tích. Trọng tâm không chỉ là tạo một tác vụ DTS, mà là **thiết kế hai đường kết nối nguồn–đích, phân tách ba lớp quyền, kiểm tra precheck và thu hồi bề mặt truy cập khi hoàn tất**.

> **Phạm vi:** các hướng dẫn được đối chiếu với tài liệu Alibaba Cloud cập nhật đến **tháng 11/2026**. Quyền cần thiết, kiểu mạng, đường truyền cross-region, loại tác vụ và cách cấp whitelist khác nhau theo **database engine, source/destination type, region, task type và DTS edition**. Tên IP, CIDR, ARN, account ID, password, instance và domain trong bài là **minh họa**, không phải tài nguyên thật. Thực hành chỉ trên account/DB lab được ủy quyền và đã có kế hoạch rollback.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt DTS **Data Migration, Data Synchronization, Change Tracking** và khi nào cần schema/full/incremental stages.
2. Vẽ đường **DTS worker → source database** và **DTS worker → destination database**, không nhầm với việc nguồn phải định tuyến trực tiếp tới đích.
3. Chọn **Alibaba Cloud Instance, Self-managed Database on ECS, Public IP Address, Express Connect/VPN/Smart Access Gateway, CEN** hoặc **VPC data channel** theo topology và loại tác vụ.
4. Xác định khi nào DTS **tự thêm CIDR/SG** và khi nào cần cập nhật **firewall, route, whitelist** bằng tay, không mở 0.0.0.0/0.
5. Phân biệt **RAM operator**, **AliyunDTSDefaultRole/service role**, **cross-account AssumeRole** và **database username/SQL grants**.
6. Cấp **quyền nguồn tối thiểu** cho schema/full/incremental migration và **quyền đích** đủ tạo/cập nhật dữ liệu, xét riêng MySQL/PostgreSQL.
7. Thiết kế **TLS, secret rotation, database log retention, data classification, masking** và audit access.
8. Thực hiện **connectivity test, DTS precheck, đo sync latency, đối soát dữ liệu**, rồi cutover/cleanup an toàn.
9. Chẩn đoán lỗi **DTS-002010, Abnormal.RamCheckUserRole, AccessDenied, binlog missing, replication lag** mà không mở quyền quá mức.

## 2. Ba lớp quyền cộng một lớp mạng

Mọi tác vụ DTS phải giải quyết **bốn câu hỏi tách biệt**:

1. **Control plane:** ai có quyền tạo/sửa/xóa tác vụ DTS, xem RDS/ECS metadata và cấp quyền dịch vụ?
2. **Service identity:** DTS có được phép truy cập mô tả/tài nguyên cloud qua **RAM service role** hoặc **cross-account RAM role** không?
3. **Network/data plane:** IP và port của **nguồn/đích** có thể được DTS worker tiếp cận qua route/firewall/SG/whitelist không?
4. **Database identity:** tài khoản DTS nhập vào có được phép **SELECT, đọc replication logs, CREATE/INSERT/UPDATE/DELETE hoặc DDL** theo giai đoạn và phạm vi không?

~~~mermaid
flowchart LR
  OP["Operator / CI"] --> RAM["RAM user / role"]
  RAM --> API["DTS Console / OpenAPI"]
  API --> SVC["AliyunDTSDefaultRole / cross-account role"]
  SVC -. "Cloud resource metadata" .-> META["RDS/ECS/Network APIs"]
  API --> WORK["DTS workers"]
  WORK --> NETS{"Network source"}
  NETS --> SRC["Source DB"]
  WORK --> NETD{"Network destination"}
  NETD --> DST["Destination DB"]
  US["Source DB account"] -. "SQL/replication grants" .-> SRC
  UD["Destination DB account"] -. "SQL write/DDL grants" .-> DST
  TLS["TLS per connection"] -. "Encryption" .-> NETS
  TLS -. "Encryption" .-> NETD
~~~

**Một quyền không thay quyền khác:** RAM role có thể đọc thông tin RDS nhưng không tự có quyền SELECT dữ liệu; DB password đúng nhưng **whitelist chặn** thì vẫn không kết nối; kết nối được TCP nhưng thiếu replication privilege thì incremental sync có thể fail sau khi full load thành công.

### 2.1 Bảng đối chiếu nhanh

| Lớp | Cấu hình ở đâu? | Ví dụ | Dấu hiệu thiếu |
| --- | --- | --- | --- |
| RAM người vận hành | RAM + DTS task access policy | Quyền tạo/xem task | Console API AccessDenied |
| RAM service identity | AliyunDTSDefaultRole + AliyunDTSRolePolicy | Xem RDS/ECS để cấu hình | Abnormal.RamCheckUserRole |
| Cross-account RAM | RAM role và trust policy của account sở hữu DB | AssumeRole để xem instance khác account | Không liệt kê/chọn được resource |
| Network/firewall | VPC, SG, database whitelist, IDC firewall | DTS CIDR → TCP 3306 | Timeout/connection refused/precheck fail |
| SQL authentication | DB user/password/TLS | dts_source, dts_target | Access denied, authentication failed |
| SQL authorization | GRANT/role theo source/destination/stage | SELECT/REPLICATION/INSERT/DDL | Permission denied/precheck grant fail |

## 3. DTS thực hiện công việc gì?

### 3.1 Ba nhóm tác vụ

| DTS capability | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Data Migration** | Chuyển schema/full/incremental theo quy trình có cutover | Self-managed MySQL → RDS MySQL |
| **Data Synchronization** | Đồng bộ liên tục từ nguồn tới đích theo cấu hình, có thể one-way/two-way ở các cặp được hỗ trợ | RDS → RDS/PolarDB/analytics |
| **Change Tracking / Data Subscription** | Nhận event thay đổi để consumer xử lý theo SDK/endpoint được hỗ trợ | Audit/CDC → downstream consumer |
| **Data Verification** | Đối chiếu full/incremental, hỗ trợ phát hiện dữ liệu khác nhau | Kiểm tra sau full sync |

**Không suy rằng mọi source–destination pair hỗ trợ đủ bốn chế độ**. Ví dụ, access method **Public IP Address** có thể hỗ trợ **migration** nhưng **không** hỗ trợ **data synchronization** cho MySQL trong các đường cấu hình nhất định. Kiểm tra ma trận hỗ trợ **database type × task type × engine version × region**.

### 3.2 Schema, full và incremental

~~~mermaid
flowchart LR
  A["Schema migration/sync"] --> B["Full data load"]
  B --> C["Incremental catch-up (CDC/binlog/WAL)"]
  C --> D["Data verification"]
  D --> E["Cutover / continue sync"]
  SOURCE["Source application writes"] --> LOG["MySQL binlog / PostgreSQL WAL"]
  LOG --> C
~~~

- **Schema:** tạo hoặc đồng bộ DDL/database objects được hỗ trợ, có thể cần CREATE/ALTER tại đích.
- **Full:** đọc dữ liệu hiện tại, tải sang đích; làm tăng **CPU, IOPS, mạng, read/write QPS**.
- **Incremental:** lấy thay đổi sau snapshot từ binlog/WAL và apply tiếp lên đích. Chỉ có khi nguồn/đích hỗ trợ và đã cấu hình log retention/privileges.
- **Verification:** so counts, hashes/samples hoặc công cụ DTS verification theo yêu cầu; một precheck PASS **không chứng minh dữ liệu giống nhau**.

**Không mặc định full-only = zero downtime.** Nếu ứng dụng vẫn ghi nguồn khi snapshot hoàn tất, dữ liệu mới sẽ thiếu tại đích trừ khi có incremental catch-up hoặc downtime rõ ràng. Trong migration one-way, tránh cho hai hệ thống cùng nhận production writes trước khi có kế hoạch chống xung đột.

### 3.3 Nguồn không cần kết nối thẳng với đích

DTS là **bộ trung chuyển có truy cập được tới cả hai database**. Thông thường không cần thiết lập route trực tiếp **source VPC ↔ destination VPC** chỉ để DTS đồng bộ. Nhưng mỗi nhánh **DTS → nguồn** và **DTS → đích** phải được thiết kế đúng theo access method, firewall, SG và chính sách region. Trong một số tác vụ cross-region migration, đường tới nguồn **có thể dùng public network** theo hướng dẫn từng task type, dù hai DB đều là dịch vụ Alibaba Cloud; không tự khẳng định mọi luồng DTS luôn private.

## 4. Topology mạng: chọn phương thức truy cập đúng

### 4.1 Ma trận Access Method

| Access Method | Nguồn hoặc đích điển hình | Cách mở network | Quyền/việc cần xác minh |
| --- | --- | --- | --- |
| **Alibaba Cloud Instance** | RDS, PolarDB, MongoDB managed | DTS dùng kết nối tích hợp, thường **tự thêm DTS CIDR vào whitelist** | Đúng instance ID, region, service role, ngoại lệ cross-region |
| **Self-managed Database on ECS** | MySQL/PostgreSQL trên ECS | DTS thường tự thêm rule vào **ECS SG** của instance được chọn | DB OS firewall vẫn phải cho phép, multi-node clusters có ngoại lệ |
| **Public IP Address** | Self-managed/on-premises/cloud khác có public endpoint | Public routing; mở **chính xác DTS public IP CIDRs** tại firewall | Chỉ khi **task/database type** hỗ trợ, TLS + exposure review |
| **Express Connect / VPN Gateway / SAG** | IDC kết nối private tới Alibaba VPC | Route private, ENI/VPC data channel nếu đủ điều kiện | vSwitch/zone, CIDR, on-prem firewall, SG |
| **CEN** | IDC/VPC networks kết nối qua Cloud Enterprise Network | Cloud-service CIDR/routes/attachments theo kiểu tích hợp | Route propagation, non-overlapping CIDRs, firewall |
| **Database Gateway** | Database chỉ truy cập qua gateway/agent | Gateway connectivity theo sản phẩm | Agent status, region, policy, latency |

**Bảng là hướng lựa chọn, không phải lời hứa mọi database hoặc edition đều hỗ trợ mọi access method.** Các nhãn/màn hình DTS console có thể khác ở giao diện mới và giao diện cổ điển. Xem [Whitelist DTS server IP addresses](https://www.alibabacloud.com/help/en/dts/user-guide/add-the-cidr-blocks-of-dts-servers-to-the-security-settings-of-on-premises-databases) (10/2026) và [DTS FAQ](https://www.alibabacloud.com/help/en/dts/faq).

### 4.2 Kịch bản A — RDS MySQL sang RDS MySQL, cùng region

~~~mermaid
flowchart LR
  subgraph A["VPC nguồn — ap-southeast-1"]
    S["RDS MySQL source private"]
  end
  D["DTS managed workers"] -->|Đường vào nguồn theo Alibaba Cloud Instance| S
  D -->|Đường vào đích theo Alibaba Cloud Instance| T
  subgraph B["VPC đích — ap-southeast-1"]
    T["RDS MySQL target private"]
  end
  META["RAM default role"] -. "Resource discovery" .-> D
~~~

Không cần mở RDS public endpoint cho kịch bản **cùng region** điển hình. DTS xử lý các CIDR tích hợp theo kiểu Alibaba Cloud Instance; vẫn phải kiểm tra whitelist thực tế, database credentials và **precheck**. Một số RDS whitelist entries do DTS tạo tồn tại sau khi task hoàn tất và cần được thu hồi khi không còn task phụ thuộc.

### 4.3 Kịch bản B — MySQL tự quản trên ECS

~~~text
DTS → ECS private/selected access → host firewall → mysqld:3306
                                    │
                         ECS SG rules DTS-managed
                                    │
                            MySQL user grants
~~~

Với **Self-managed Database on ECS**, DTS có thể tự tạo/thêm rules vào ECS security group, nhưng điều này **không thay host firewall, MySQL bind-address, SQL user@host hoặc các nút còn lại**. Với cluster Kafka/Redis/Doris nhiều ECS nodes, tài liệu cảnh báo DTS có thể chỉ cấu hình SG cho node đầu tiên; những nodes khác cần quy hoạch thủ công.

### 4.4 Kịch bản C — IDC hoặc cloud khác

~~~mermaid
flowchart LR
  DTS["DTS managed worker"] --> PRIVATE["VPN / Express Connect / CEN / VPC data channel"]
  DTS --> PUB["Public endpoint nếu loại task hỗ trợ"]
  PRIVATE --> FW["IDC firewall + routing"]
  PUB --> FW
  FW --> DB["Self-managed MySQL/PostgreSQL"]
  DB --> SQL["Database authentication/replication privilege"]
~~~

Với đường **public**, cần public endpoint được bảo vệ, TLS, static route và allowlist **DTS CIDRs đúng region/access method**. Với đường **private**, phải có các tuyến tới on-premises subnet và return route; nếu dùng VPC data channel sẽ xuất hiện ENI/vSwitch CIDR thay cho việc để một danh sách DTS IP rộng. Đừng chọn Public IP Address vì cấu hình VPN chưa hoàn thành mà chưa có phê duyệt bảo mật.

## 5. Whitelist DTS: tự động, thủ công và vòng đời quyền

### 5.1 RDS được DTS tự thêm IP khi nào?

Theo tài liệu **DTS whitelist** cập nhật **12/10/2026**:

- **Alibaba Cloud Instance:** với các database hỗ trợ như **RDS, PolarDB, MongoDB**, DTS thường **tự thêm dải CIDR của DTS servers vào database whitelist**.
- **Self-managed Database on ECS:** DTS thường tự cấu hình **ECS security group** liên quan; vẫn cần kiểm tra hệ điều hành, database firewall và cluster nodes.
- **Public IP Address, Express Connect/VPN/SAG, CEN:** thường phải **thêm thủ công CIDR của DTS** vào firewall/DB allowlist, hoặc cấu hình cách truy cập **VPC data channel** phù hợp.
- **Ngoại lệ:** MaxCompute, OceanBase, cross-border/cross-region migration, managed database theo kiểu kết nối đặc biệt hoặc product support khác có quy trình riêng. Không áp kết luận “tự động” từ task trong nước sang mọi đường cross-region.

**DTS được tự mở quyền không có nghĩa quyền được tự thu hồi đúng thời điểm.** Khi dừng/giải phóng task, phải xem lại whitelist groups chứa DTS và SG rules do DTS tạo. Xóa chúng khi không còn tác vụ phụ thuộc; giữ lại nếu một task khác vẫn sử dụng. Cấu hình tự động có thể gây drift so với IaC/network baseline nên phải ghi vào change register.

### 5.2 Tìm CIDR chính xác

Không chép một dải IP ngẫu nhiên từ blog hoặc log:

1. Mở tài liệu Alibaba Cloud [Whitelist DTS server IP addresses](https://www.alibabacloud.com/help/en/dts/user-guide/add-the-cidr-blocks-of-dts-servers-to-the-security-settings-of-on-premises-databases).
2. Chọn **DTS region mà task dùng**, không chỉ region của database nguồn.
3. Chọn đúng **access method** (public, Express Connect/VPN/SAG hoặc CEN). Mỗi phương thức có dải khác nhau.
4. Chép các **CIDR được công bố cho đúng tổ hợp**, ghi **ngày kiểm tra, phiên bản tài liệu và người phê duyệt**.
5. Chỉ mở **TCP database port** tương ứng, ví dụ **3306 MySQL** hoặc **5432 PostgreSQL**, cùng chiều kết nối cần thiết.
6. Chạy connectivity/precheck; không đóng whitelist cũ ngay nếu đang có task chạy.
7. Đặt lịch **rà soát CIDR**: dải DTS servers có thể thay đổi khi nhà cung cấp thêm nodes.

**Không đưa một danh sách CIDR cụ thể vào bài học như “đúng cho mọi ngày”.** Các dải DTS rất dài, khác region và được thay đổi; quản trị viên phải lấy danh sách hiện hành từ tài liệu và ghi vào phiếu thay đổi/automated validation.

### 5.3 Khác nhau giữa DTS CIDR và ứng dụng CIDR

| Loại client | Ai mở TCP tới DB? | IP cần cho phép |
| --- | --- | --- |
| Spring Boot ECS/ACK → RDS | **ECS/Pod app** | ECS private IP, ACK node/Pod source IP theo CNI |
| DTS → RDS | **DTS worker** | DTS CIDR (được tự/thủ công thêm tùy method) |
| Bastion/DMS → RDS | **Admin service/client** | Bastion private IP hoặc DMS group chính thức |
| DTS VPC data channel → IDC | **ENI trong vSwitch được chọn** | vSwitch CIDR của ENI theo docs |
| Public migration → self-managed DB | **DTS public egress** | Published public DTS CIDRs đúng region |

**Nếu app ECS vẫn vào RDS được nhưng DTS PreCheck thất bại**, đó không phải bằng chứng lỗi nằm ở password. Có thể RDS chỉ whitelist app ECS CIDR và thiếu **DTS CIDRs**. Ngược lại, khi DTS connect thành công, app ECS chưa chắc được phép kết nối.

### 5.4 Firewall rules tối thiểu

Ví dụ phiếu chính sách, **không phải lệnh firewall thật**:

~~~yaml
# Network access request — giả lập cho một database tại IDC.
change_id: CHG-DTS-2026-001
direction: ingress_to_database
source: "DTS_CIDR_SET_FROM_OFFICIAL_DOC_FOR_SELECTED_REGION_AND_METHOD"
destination: "10.52.8.15/32"
protocol: TCP
port: 3306
transport: "Private VPN with TLS"
valid_from: "2026-11-29"
valid_until: "2026-12-15"
owner: data-platform
approval: [network, security, dba]
rollback: "Remove approved DTS-specific entries only after validation"
~~~

Trong mạng có **stateful firewall**, return traffic thường được theo dõi tự động; nếu firewall/ACL stateless, cần cấu hình **ephemeral return ports** và route đúng. Một network ACL chặn trước SG vẫn có thể làm connect fail. Không tắt toàn bộ host firewall để vượt precheck.

### 5.5 Vì sao không dùng 0.0.0.0/0?

**0.0.0.0/0** trong DB whitelist hoặc Internet-facing SG cho phép nhiều nguồn không tin cậy tiếp cận database port, tăng rủi ro quét dịch vụ, brute-force và khai thác lỗ hổng. Nên dùng **DTS CIDR chính xác** và đóng lại sau migration. Một public endpoint dù cần mật khẩu/TLS vẫn là bề mặt truy cập bổ sung.

**Ngoại lệ kỹ thuật cần phân biệt:** tính năng **DTS VPC data channel** có **SG do dịch vụ tạo tên DTS_VPCNAT**, được tài liệu mô tả một inbound rule 0.0.0.0/0 phục vụ **liên lạc nội bộ của ENIs**. Không dùng SG này cho resources khác, **không sửa/xóa rule do DTS quản lý** vì có thể làm hỏng task. Đây **không phải lý do cho phép 0.0.0.0/0 ở database SG/whitelist**; hai vai trò hoàn toàn khác nhau.

## 6. VPC data channel: PrivateLink và ENI cho DTS

Từ tài liệu **VPC data channel** (09/07/2026), với các kịch bản **IDC qua Express Connect, VPN Gateway hoặc Smart Access Gateway** và database type/region nằm trong danh sách hỗ trợ, DTS tạo data channel dựa trên **PrivateLink**:

1. DTS kiểm tra/enable PrivateLink theo yêu cầu và quyền account.
2. Người vận hành chỉ định **hai vSwitch thuộc hai zones** (primary/secondary) trong VPC có đường đến IDC.
3. DTS tạo **hai Elastic Network Interfaces (ENIs)**, mỗi ENI có một private IP, gắn vào các vSwitch đó.
4. Không tự tạo vSwitch mới, không thay đổi route tables của người dùng; **routes tới IDC vẫn do mạng của doanh nghiệp cấu hình**.
5. DTS tạo SG quản lý **DTS_VPCNAT** để kết nối data channel; không dùng chung SG này cho ECS/ACK.
6. Database tại IDC chỉ cần cho phép **CIDR vSwitch của ENI** theo tài liệu, thay vì nhiều DTS CIDR rộng.

~~~mermaid
flowchart LR
  WORK["DTS workers"] --> LINK["PrivateLink / VPC data channel"]
  subgraph VPC["VPC được chọn"]
    LINK --> E1["ENI ở vSwitch Zone A"]
    LINK --> E2["ENI ở vSwitch Zone B"]
    E1 --> ROUTE["VPN / Express Connect routing"]
    E2 --> ROUTE
  end
  ROUTE --> FW["IDC firewall: allow vSwitch CIDR"]
  FW --> DB["On-prem DB private IP:3306"]
~~~

### 6.1 Vì sao chọn hai zones?

Hai ENIs giúp tạo network access points dự phòng và giảm phụ thuộc một AZ. Cần **vSwitch có IP còn trống ở hai zones**, route/firewall policy đến IDC cho cả hai nguồn, DNS/DB private endpoint và khả năng đường truyền. Một channel dùng **ít nhất hai địa chỉ IP**, có thể được tái sử dụng cho các task dùng cùng cặp vSwitch trong VPC. Theo tài liệu hiện hành, **VPC data channel feature không có phí riêng**, nhưng **VPN/Express Connect, egress và tài nguyên mạng khác vẫn có thể tính phí**.

### 6.2 VPC data channel không tự sửa định tuyến

Nếu kết nối thử thất bại, hãy phân biệt:

- DTS/PrivateLink/ENIs đã được tạo chưa?
- Các **vSwitch CIDRs** có route ra IDC qua VPN Gateway/Express Connect chưa?
- **Return route từ IDC về vSwitch CIDRs** đã có chưa?
- Firewall IDC có allow TCP 3306/5432 từ cả hai vSwitch không?
- On-prem DB **bind/listen** trên private IP/port đúng, không chỉ 127.0.0.1?
- Private IP CIDRs có **overlap** khiến route bị mơ hồ không?
- ACL/SG trong VPC hoặc IDC có chặn traffic/dynamic return ports không?

Tài liệu đề xuất khi debug có thể tạo **ECS kiểm thử trên cùng vSwitch của DTS ENI**, dùng database client kiểm tra kết nối. **IP của ECS thử không nhất thiết đúng IP của ENI**, nhưng giúp kiểm chứng route và firewall path tương tự; vẫn phải kiểm tra Whitelist cho **source ENI/vSwitch CIDR**.

### 6.3 Đừng áp VPC channel cho mọi task

VPC data channel có phạm vi **database type + region + Access Method** được công bố. Theo tài liệu, kịch bản Express Connect/VPN/SAG ở vùng được hỗ trợ cần hai vSwitch và có yêu cầu tạo channel; **CEN** có hướng cấu hình cloud-service CIDRs riêng, không nên tự giả định cùng quy trình. Với **Alibaba Cloud Instance**, DTS thường xử lý service integration và whitelist tự động, không cần dựng PrivateLink channel thủ công.

## 7. Cross-region và cross-account: hai vấn đề độc lập

**Cross-region** thay đổi route/đường truyền, độ trễ và yêu cầu data residency; **cross-account** chủ yếu thêm yêu cầu RAM authorization/trust và resource visibility. Một task có thể cùng region nhưng khác account hoặc cùng account nhưng khác region.

### 7.1 Các tình huống cần phân biệt

| Tình huống | Điều kiện bổ sung | Đừng giả định |
| --- | --- | --- |
| Cùng account, cùng region | Instance IDs, role, DB grants, DTS network access | App VPC CIDR đủ cho DTS worker |
| Cùng account, cross-region migration | Network path, public/private restrictions, DTS CIDRs, TLS, egress | Cross-region migration luôn chỉ đi private |
| Khác account, cùng region | Cross-account RAM role/trust + DB grants + network | Có role là tự có DB SELECT |
| Khác account, cross-region | Kết hợp cả hai nhóm, review data sovereignty | Hai RDS phải peering VPC trực tiếp trong mọi task |
| IDC → Alibaba RDS | IDC route/firewall + DTS method + DB privileges | Chỉ mở inbound on-prem là đủ nếu thiếu return route |

Theo DTS FAQ (2026), **migration cùng region** giữa ECS/RDS thường dùng đường nội bộ, còn **cross-region migration** có thể dùng **public network tới source**, và đường private tới destination RDS. **Synchronization** có thể dùng đường nội bộ; khả năng chính xác phụ thuộc loại instance/network và task. Vì vậy phải dựa vào **Access Method thực tế trong DTS Console**, không suy từ “same/different account”.

### 7.2 Cross-account không nhất thiết yêu cầu VPC peering

Trong nhiều tác vụ cross-account **Alibaba Cloud Instance**, DTS truy cập tài nguyên tài khoản khác qua **RAM role trust**, không yêu cầu nối thẳng hai VPC từ trước. Nhưng DB cần được DTS workers truy cập theo integration tương ứng. Đặc biệt khi chọn **Express Connect/VPN/SAG** trên một account khác, còn có trường nhập **Alibaba Cloud Account, RAM Role Name, internal IP và port**, cùng những bước mạng riêng.

### 7.3 Những yếu tố ngoài routing

- **Regulatory/data residency:** kiểm tra luật, hợp đồng khách hàng và quy định dữ liệu được phép chuyển cross-region hay cross-border.
- **Latency:** full load bị giới hạn bởi tốc độ nguồn/đích và network; incremental lag tăng khi write burst.
- **Costs:** cross-region/public transfer có thể phát sinh phí, ngay cả khi DTS compute không đổi.
- **Cutover:** lượng backlog cuối cùng phải về gần 0 và source writes phải được kiểm soát trước khi chuyển app.
- **DR:** một DTS task không tự thay kế hoạch RPO/RTO, backup/restore hay failover application.

## 8. RAM: operator, default service role và quyền quản trị

### 8.1 Vai trò RAM nào làm gì?

| Danh tính/policy | Mục đích | Cấp cho |
| --- | --- | --- |
| **AliyunDTSFullAccess** | Tạo/mua/sửa/quản trị DTS instances/tasks | Chỉ operator/CI có quyền triển khai cần thiết, theo nguyên tắc tối thiểu |
| **AliyunDTSReadOnlyAccess** | Xem thông tin DTS tasks | Auditor/SRE readonly |
| **AliyunDTSDefaultRole** | Service role để DTS truy cập cloud resources | DTS service, không phải application account |
| **AliyunDTSRolePolicy** | Policy hệ thống cho DTS default/cross-account role theo docs | **Chỉ service role được chỉ định**, không gắn vào app user tùy tiện |
| **AliyunServiceRoleForDTS** | Service-linked role của DTS nếu feature yêu cầu | DTS service quản lý; không tự chỉnh policy |
| **Database dts_src/dts_dst** | SQL login và permissions | DTS task connection fields |

**AliyunDTSFullAccess có phạm vi quản trị DTS rộng**; ưu tiên **custom RAM policies/resource-scope** khi supported và tổ chức có thể quản lý policy. Không tự nghĩ rằng ReadOnly có thể config/change task.

### 8.2 Thiết lập default service role

Tài liệu **Grant DTS permissions to access cloud resources** cập nhật **20/06/2026** hướng dẫn lần đầu dùng DTS phải có **AliyunDTSDefaultRole** và policy **AliyunDTSRolePolicy**, thường qua **RAM Quick Authorization** được phê duyệt. Để kiểm tra đúng:

1. Trong RAM → Roles, tìm **AliyunDTSDefaultRole**.
2. **Trust Policy** phải có service principal **dts.aliyuncs.com**.
3. **Permissions** phải có **AliyunDTSRolePolicy**.
4. Xác minh task operator có RAM permissions cần để liệt kê/chọn RDS/ECS resources trong DTS Console.
5. Nếu thấy **Abnormal.RamCheckUserRole**, kiểm tra trust/policy trước khi thử mở DB firewall.

~~~json
{
  "auditExample": "not-a-live-RAM-policy",
  "roleName": "AliyunDTSDefaultRole",
  "trustedService": "dts.aliyuncs.com",
  "expectedPolicy": "AliyunDTSRolePolicy",
  "validation": "Trust principal and attached policy verified"
}
~~~

Đây là **checklist JSON minh họa**, không phải RAM trust policy dùng để nạp nguyên xi. Tài liệu gốc có **policy JSON và quy trình chính xác**; không thay trust policy production bằng ví dụ rút gọn. Thao tác bootstrap service role cần administrator được ủy quyền, không dùng AccessKey root trong script.

### 8.3 Tách operator khỏi SQL privilege

Một RAM user với AliyunDTSFullAccess **không tự có mật khẩu MySQL/PostgreSQL**. DTS còn cần **DB username/password hoặc cơ chế authentication của engine** cho từng endpoint. Ngược lại một tài khoản DB có quyền SELECT/REPLICATION **không tự có quyền dừng một task DTS**. Cần đánh giá đồng thời khi audit.

## 9. Cross-account RAM AssumeRole: ai cấp quyền cho ai?

Một **cross-account DTS task** là tác vụ trong đó account quản lý DTS khác account sở hữu một hoặc cả hai database. **Account sở hữu resource** phải tạo **RAM role** được account tạo task tin cậy, cấp policy DTS yêu cầu, rồi cấu hình **Alibaba Cloud Account và RAM Role Name** ở endpoint cross-account.

### 9.1 Ba tình huống

| Task tạo ở | DB nguồn ở | DB đích ở | Account cần tạo cross-account role |
| --- | --- | --- | --- |
| Account B | Account A | Account B | **A**, cho task account B assume role |
| Account A | Account A | Account B | **B**, cho task account A assume role |
| Account C | Account A | Account B | **A và B**, cho task account C assume role |

Cùng account nhưng khác VPC **không tự cần cross-account RAM role**. Cùng VPC về mặt địa chỉ cũng không loại bỏ RAM authorization nếu DB thuộc account khác.

### 9.2 Quy trình được phê duyệt

1. Xác nhận account ID của **task creator, source owner, destination owner** cùng instance ID, region, task type và network method.
2. Mỗi account sở hữu DB cross-account tạo **RAM Role riêng dành cho DTS**, ví dụ tên ram-for-dts-orders.
3. Thiết lập **trusted principal** đúng account tạo task theo [hướng dẫn cross-account DTS](https://www.alibabacloud.com/help/en/dts/user-guide/configure-ram-authorization-for-cross-account-data-migration-and-synchronization).
4. Gắn **AliyunDTSRolePolicy** theo tài liệu hoặc custom precise policy nếu workflow hỗ trợ và đã được thử, **không cấp policy này cho app Pod/user không liên quan**.
5. Kiểm tra trust policy không mở tới wildcard account principal, role không dùng chung cho nhiều đối tác không tin cậy.
6. Trong DTS, chọn **Replicate Data Across Alibaba Cloud Accounts = Yes** cho đúng endpoint, nhập **Alibaba Cloud Account** và **RAM Role Name**.
7. Test resource discovery và PreCheck; giám sát ActionTrail/STS AssumeRole theo account/role.
8. Khi task kết thúc, rà soát task khác còn phụ thuộc rồi mới thu hồi trust/role.

**Một số bước bootstrap yêu cầu đăng nhập bằng tài khoản chủ sở hữu resource** theo tài liệu; tổ chức nên xử lý bằng administrator được ủy quyền và change approval, không lưu root AccessKey trong CI hoặc code. Cross-account role chỉ xử lý **cloud resource access**, chưa cấp quyền SQL.

### 9.3 Hai lỗi thiết kế phổ biến

- Chỉ cấu hình role trust mà **quên database user/password**: DTS liệt kê được RDS nhưng database vẫn từ chối SQL login.
- Chỉ thêm nguồn IP vào whitelist, không có cross-account RAM role: TCP path có thể đúng nhưng Console/DTS không được phép truy vấn resource metadata.

## 10. Quyền SQL nguồn và đích theo giai đoạn

**Tạo hai database principals riêng cho DTS source và destination**, không dùng tài khoản ứng dụng hoặc administrator thường trực cho mọi tác vụ. Source thiên về SELECT/CDC; destination cần DML và DDL đúng với các đối tượng được chuyển.

### 10.1 Ma trận cấp quyền cơ bản

| Engine/stage | Source DB principal | Destination DB principal |
| --- | --- | --- |
| **Self-managed MySQL schema/full** | SELECT trên objects; SHOW VIEW nếu có views | INSERT/UPDATE/DELETE và CREATE/ALTER/INDEX nếu migration schema |
| **Self-managed MySQL incremental** | SELECT + REPLICATION CLIENT + REPLICATION SLAVE/REPLICA + SHOW VIEW + heartbeat CREATE theo docs | DML; quyền apply DDL khi bật đồng bộ DDL |
| **RDS MySQL** | DTS managed integration thường dùng read trên objects, theo guide | Read/write, schema privileges tùy task |
| **RDS PostgreSQL full** | SELECT trên tables, USAGE/CONNECT theo schema | DML và quyền schema tương ứng |
| **RDS PostgreSQL incremental** | DTS có thể yêu cầu **privileged DB owner** | Privileges theo đích và loại DDL/DML |
| **Self-managed PostgreSQL incremental** | DTS docs có thể yêu cầu **superuser** của nguồn | Apply privileges theo task supported matrix |

Bảng này là **khung đánh giá, không phải bộ grants để copy vào mọi hệ thống**. Đọc bảng chi tiết riêng của [data migration](https://www.alibabacloud.com/help/en/dts/user-guide/prepare-the-database-accounts-for-data-migration) và [data synchronization](https://www.alibabacloud.com/help/en/dts/user-guide/prepare-the-database-accounts-for-data-synchronization). One-way/two-way, engine version và type của account làm thay đổi yêu cầu.

### 10.2 Những quyền tăng cao chỉ nên xuất hiện khi bắt buộc

- **MySQL incremental** cần đọc binlog và đôi khi **CREATE/heartbeat database** để theo dõi log position/latency. Docs có nhắc database **dts** hoặc **test** tùy task; không tùy tiện xóa heartbeat tables khi task đang chạy.
- **PostgreSQL incremental** có những ràng buộc đối với logical replication/WAL; RDS có thể đòi privileged owner, self-managed có thể đòi superuser. Nếu không có connector least-privilege thay thế, ghi rõ **exception được phê duyệt, thời hạn, audit và thu hồi**.
- **Two-way synchronization** có thể cần quyền ghi và chống vòng lặp **ở cả hai đầu**, cùng conflict strategy; không chuyển task one-way sang two-way bằng cách thêm quyền bừa bãi.
- Migrating accounts, system tables, stored functions/triggers hay DDL đặc biệt có yêu cầu thêm grants. Phải chọn **scope đối tượng chính xác**, không cấp global admin vĩnh viễn.

**Không coi GRANT ALL ON *.* là cách sửa lỗi precheck mặc định**, dù vài trang troubleshooting minh họa như vậy. Bắt đầu từ lỗi cụ thể và required privileges của tác vụ, tăng quyền hẹp nhất có thể; nếu sản phẩm thật sự cần quyền toàn cục thì quản lý như privileged exception.

### 10.3 MySQL source: full-only lab

Ví dụ ở **self-managed MySQL lab**, tài khoản source đã được tạo an toàn với host part đúng:

~~~sql
-- Chạy với DB admin được duyệt trên database lab.
GRANT SELECT
ON orders_demo.*
TO 'dts_source'@'%';

GRANT SHOW VIEW
ON orders_demo.*
TO 'dts_source'@'%';

SHOW GRANTS FOR 'dts_source'@'%';
~~~

**Host-part '%' không thay RDS/DTS CIDR whitelist**, chỉ là MySQL user-host matching. Trong production cần kiểm tra source IP thực DTS nhìn thấy, TLS, mật khẩu và tài khoản đã tồn tại, không mở public port chỉ để nhận một DB user có host wildcard.

### 10.4 MySQL incremental: replication privileges

~~~sql
-- Minh họa quyền replication dùng cho nhiều MySQL DTS connectors.
-- CHỈ chạy nếu DTS/engine version và DBA xác nhận cần thiết.
GRANT REPLICATION CLIENT, REPLICATION SLAVE
ON *.* TO 'dts_source'@'%';

SHOW GRANTS FOR 'dts_source'@'%';
~~~

**REPLICATION SLAVE** là tên quyền trong nhiều phiên bản MySQL; những phiên bản mới có thuật ngữ **REPLICATION REPLICA** tương ứng. DTS có thể cần **CREATE cho heartbeat tables**; không tự thêm CREATE ON *.* nếu chưa xác định database/scope đúng. Với **RDS MySQL**, yêu cầu quyền source có thể khác self-managed nhờ managed integration.

### 10.5 MySQL destination: tách DML và schema migration

~~~sql
-- Destination MySQL lab có database orders_demo_target sẵn.
-- Chỉ cần nếu DTS làm Full/Incremental DML vào tables đã tạo.
GRANT SELECT, INSERT, UPDATE, DELETE
ON orders_demo_target.*
TO 'dts_target'@'%';

-- Nếu có Schema Migration, bổ sung sau khi duyệt DDL:
GRANT CREATE, ALTER, INDEX
ON orders_demo_target.*
TO 'dts_target'@'%';

SHOW GRANTS FOR 'dts_target'@'%';
~~~

Một số schema migrations cần DROP, VIEW, TRIGGER, ROUTINE privileges ngoài danh sách trên. **Không cấp nếu task không cần**. Nếu database đích chưa tồn tại, phải tạo theo hướng dẫn trước precheck hoặc chọn option DTS được hỗ trợ; task không tự tạo mọi database trong mọi engine.

### 10.6 PostgreSQL full snapshot và quyền schema

~~~sql
-- Example only: chạy trên PostgreSQL LAB khi roles/schema tồn tại.
GRANT CONNECT ON DATABASE orders_demo TO dts_source_pg;
GRANT USAGE ON SCHEMA public TO dts_source_pg;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO dts_source_pg;

-- Chỉ cấu hình khi đúng owner tạo bảng mới:
ALTER DEFAULT PRIVILEGES FOR ROLE orders_owner
IN SCHEMA public GRANT SELECT ON TABLES TO dts_source_pg;
~~~

Các grants này **không đủ cho PostgreSQL incremental replication** nếu DTS yêu cầu privileged owner/superuser theo version/task. Quyền CREATE/DDL trên destination phải phân biệt với quyền SELECT source. Cần kiểm tra account type/ownership và SQL grants trên **đúng database và schema**.

### 10.7 Audit và thu hồi database accounts

- Dùng **dts_source** và **dts_target** khác mật khẩu, không dùng chung với orders_app.
- Ghi **owner, task ID, source/target engine, grants, deadline, rotation policy và revoke plan**.
- Mọi lần mở thêm replication/DDL grants phải có change approval.
- Khi task hết dùng và verification/failback window đóng, disable/revoke accounts; **không thu hồi khi incremental stream còn chạy**.

## 11. TLS, secrets và bảo vệ dữ liệu đang truyền

### 11.1 Private routing không tự bảo đảm mã hóa

DTS có tùy chọn **Encryption: Non-encrypted hoặc SSL-encrypted** cho nhiều kiểu database connection. Với **RDS for MySQL**, cần bật SSL trên RDS trước khi chọn **SSL-encrypted** trong DTS. Kiểm tra mã hóa **riêng cho source và destination**, không suy từ việc Console sử dụng HTTPS.

| Kiểm soát | Điều kiện thiết kế |
| --- | --- |
| Database TLS | DB lắng nghe và cho phép TLS; DTS task chọn SSL-encrypted nếu hỗ trợ |
| Certificate/CA | Sử dụng CA đúng và cơ chế xác minh hostname/certificate theo connector |
| Authentication | Source/target database users riêng và mật khẩu mạnh |
| Secrets | Không đưa vào Git, CLI history, CI logs, screenshots, tickets hoặc email |
| Credentials rotation | Có lịch cập nhật DTS task connection; kiểm tra task pause/restart |
| Encryption at rest | Bật KMS/at-rest encryption theo DB/OSS edition nếu cần |
| Data minimization | Chỉ chọn databases/tables/columns được phép chuyển |
| Retention | Binlog/WAL đủ dài; sao lưu cả source và target trước cutover |

Theo [Manage database connections in DTS](https://www.alibabacloud.com/help/en/dts/user-guide/database-connection-management) (2026), khi chọn **SSL-encrypted** cần cấu hình SSL trên DB trước. Không tắt certificate validation để qua được PreCheck; kiểm tra root CA, hostname và phiên bản connector, hoặc báo hạn chế kỹ thuật với DBA/Security.

### 11.2 Database password rotation khi task đang chạy

Tài liệu [DTS-related questions](https://www.alibabacloud.com/help/en/dts/support/dts-related-questions) cập nhật **09/2026** nêu việc thay mật khẩu nguồn/đích có thể khiến DTS **báo lỗi và dừng**. Quy trình đúng:

1. Lên lịch và xác nhận task IDs/owners đang dùng cùng DB account.
2. Tạo/change credential trong secret store theo chính sách.
3. Cập nhật **DTS connection credential** tại Basic Information/Change Password như tài liệu của task.
4. Kiểm tra **PreCheck/connection**, restart failed module nếu cần, theo dõi incremental lag.
5. Chỉ thu hồi password/account cũ sau khi toàn bộ task đang phụ thuộc đã chạy ổn định.

**Không reset DB password giữa giờ cao điểm mà không tính các DTS tasks đang chạy**; hệ quả không chỉ là một kết nối bị ngắt mà còn **CDC lag và rủi ro binlog retention**.

### 11.3 Quy tắc bảo mật và data governance

- Phân loại dữ liệu: transactional, PII, payment, health hoặc bí mật kinh doanh, xác định được chuyển ra account/region nào.
- Nếu cần **masking/tokenization/column filtering**, kiểm tra sự hỗ trợ của DTS ETL và toàn vẹn khóa/quan hệ trước khi bật.
- Không coi replication là backup: lỗi DELETE/UPDATE sai ở nguồn có thể được sao sang đích.
- Giữ **RDS backup/PITR**, binlog/WAL và kế hoạch rollback ứng dụng.
- Ghi ActionTrail cho RAM/resource changes và database audit cho DB user; DTS task logs không thay thế truy vết SQL đầy đủ.
- Với cross-border/cross-region, yêu cầu phê duyệt về **data residency**, network egress và mã hóa trước khi chạy.

## 12. Thiết kế trước PreCheck: Network Access Matrix

Trước khi tạo DTS task, lập bảng **cả hai nhánh**, không chỉ source.

| Thuộc tính | Source | Destination |
| --- | --- | --- |
| Owner account | Account A | Account B |
| Region | ap-southeast-1 | ap-southeast-1 |
| Engine/version | Self-managed MySQL 8.x | RDS MySQL 8.x |
| Access Method | Self-managed Database on ECS | Alibaba Cloud Instance |
| Host/Instance ID | ECS ID + DB private IP | RDS Instance ID |
| Port | TCP 3306 | TCP 3306 |
| Network | VPC A/SG/host firewall | VPC B/managed DTS whitelist |
| DTS source CIDR | ECS SG auto rule; verify manually | RDS whitelist auto rule; verify |
| RAM | DTS default role + ECS metadata | DTS default role + RDS metadata |
| DB account | dts_source, SELECT + replication | dts_target, DML/DDL theo task |
| TLS | DB SSL + DTS SSL-encrypted | RDS SSL + DTS SSL-encrypted |
| Log retention | Binlog > projected downtime + backlog | Backup/restore, target metrics |
| Owner | source DBA | destination DBA |

Đây là **ma trận minh họa**, phải cập nhật thực tế. Nếu nguồn là **on-prem** qua **VPN/Express Connect**, thay ECS SG bằng vSwitch ENI CIDR, IDC firewall, routes và địa chỉ DB trong IDC. Nếu khác region/account, cần thêm cross-account role, public/private path và kiểm soát transfer.

### 12.1 Preflight 10 câu hỏi

1. Cặp **engine/version → engine/version** có được DTS hỗ trợ cho task type mong muốn không?
2. Chọn đúng **source/destination Access Method** chưa, có yêu cầu Public IP Address nhưng task sync không hỗ trợ không?
3. **DTS service role** và cross-account roles/trust đã được cấu hình đúng chưa?
4. VPC/vSwitch/routes và database endpoint/port đã được xác nhận chưa?
5. ECS SG, host firewall, DB whitelist và source CIDR chính xác cho **từng nhánh** chưa?
6. DB lắng nghe đúng private/public interface và database account **user@host** tương thích chưa?
7. DB source có **binlog/WAL, retention, replication privileges** để chạy incremental không?
8. Target database/schema/table, grants, disk/quota và backup đã được chuẩn bị chưa?
9. TLS/certificates/secrets và data classification đã được Security phê duyệt chưa?
10. Có monitoring, cost budget, change window, failback plan và network cleanup owner chưa?

### 12.2 Lệnh kiểm tra chỉ đọc từ đúng mạng

~~~bash
# Chỉ chạy trên bastion/ECS lab được ủy quyền trong cùng topology.
# Endpoint/port là placeholder, không phải hostname thật.
nslookup <SOURCE_DB_HOST>
nslookup <TARGET_DB_HOST>
nc -vz <SOURCE_DB_HOST> 3306
nc -vz <TARGET_DB_HOST> 3306
~~~

**TCP test từ bastion chỉ chứng minh đường bastion → DB**, không chứng minh **DTS worker → DB**. VPC data channel cho phép dùng ECS trên cùng vSwitch để kiểm tra route, nhưng precheck DTS vẫn là bằng chứng chính cho network path của DTS. Không đưa DB password trực tiếp trên command line.

### 12.3 MySQL health và binlog prerequisites

~~~sql
-- MySQL source lab: các lệnh chỉ đọc metadata.
SHOW VARIABLES LIKE 'log_bin';
SHOW VARIABLES LIKE 'binlog_format';
SHOW VARIABLES LIKE 'binlog_row_image';
SHOW VARIABLES LIKE 'server_id';
SHOW VARIABLES LIKE 'binlog_expire_logs_seconds';
SHOW BINARY LOGS;

-- Kiểm tra quyền user đang kết nối:
SHOW GRANTS FOR CURRENT_USER();

-- Kiểm tra engine hiện tại để đối chiếu docs.
SELECT VERSION();
~~~

Với nhiều kịch bản MySQL DTS incremental, cần **binary logging enabled**, **ROW format** và row image/log retention đáp ứng yêu cầu connector. Không sửa binlog settings production theo ví dụ mà chưa xét replication, HA, backup và log volume. Dữ liệu tăng nhanh có thể khiến binlog bị xóa trước khi DTS xử lý xong nếu retention quá ngắn.

### 12.4 PostgreSQL: WAL/replication slots

Với PostgreSQL logical change tracking, cần kiểm tra **wal_level, replication slots, max_replication_slots, max_wal_senders**, role privileges, database owner và dung lượng lưu WAL theo DTS docs:

~~~sql
-- Chạy trên PostgreSQL lab bằng account có quyền quan sát metadata.
SHOW wal_level;
SHOW max_replication_slots;
SHOW max_wal_senders;
SELECT slot_name, slot_type, active, restart_lsn
FROM pg_replication_slots;
~~~

**Replication slot chậm** có thể giữ WAL lâu và lấp storage. Không xóa slots của task đang chạy; xác định task/owner, log position, recovery plan và cảnh báo disk trước khi thao tác.

## 13. DTS Console workflow: tạo và PreCheck một tác vụ

### 13.1 Data migration task

1. Vào **Data Transmission Service Console → Data Migration → Create Task**, chọn region/source/destination.
2. Chọn **Source Database Type, Access Method, Region, Instance ID/IP/port**; với cross-account, chọn Yes và nhập account/role đúng.
3. Nhập **dedicated source DB account/password** với privileges cho các stages đã chọn.
4. Tương tự chọn destination và nhập dedicated target DB account/password, chọn **SSL-encrypted** nếu hỗ trợ và đã bật TLS.
5. Chọn **Migration Types: Schema, Full, Incremental** theo mục tiêu downtime; không bật stages không cần.
6. Chọn **objects** (database/table/column) và object name mapping theo business contract; review loại DDL/DML được hỗ trợ.
7. Đặt **throttling** cho full load nếu sợ quá tải source/target; đặt monitoring/alert và instance specification/budget.
8. Chạy **Test Connection / PreCheck**; lưu report FAIL/WARN. **Không bỏ qua lỗi kết nối hoặc critical permission issues**.
9. Start task trong change window; kiểm tra full load, incremental catch-up và validation.
10. Cutover/stop/release chỉ sau khi có owner approval, verified data/lag và failback plan.

### 13.2 Data synchronization task

Luồng tương tự, nhưng **chế độ sync lâu dài** có lifecycle và permissions khác migration one-off. Không dừng sync ngay khi full data completed: cần incremental còn Running và **lag trong SLO**, có cảnh báo task status, source log retention và quyền DB không bị rotation làm gián đoạn. Với **two-way sync**, cần thiết kế conflict/loop semantics chuyên biệt, không coi hai DTS one-way tasks tự động giải quyết conflict.

### 13.3 PreCheck PASS là gì?

PreCheck đánh giá **connectivity, user privileges, environment, schema/DDL compatibility, logs và các prerequisites** theo cặp task được chọn. Tuy nhiên:

- **PASS** không bảo đảm dữ liệu nguồn/đích đã bằng nhau.
- **PASS** không bảo đảm target đủ throughput cho peak writes.
- **PASS** không bảo đảm TLS certificate lâu dài không hết hạn.
- **PASS** không bảo đảm log retention đủ khi một outage kéo dài nhiều giờ.
- **WARN** cần hiểu/ghi nhận risk trước khi được chấp thuận tiếp tục; không tự bỏ qua vì muốn tiết kiệm thời gian.

Với một số kiểu lỗi, DTS **Connectivity test trên màn cấu hình có thể PASS nhưng PreCheck vẫn FAIL**, nhất là khi thiếu whitelist/CDR hoặc quyền user. Cần đọc **PreCheck report** cho đúng phase/endpoint thay vì đánh đồng hai bước.

### 13.4 Nếu destination database chưa tồn tại

Theo [Database availability precheck](https://www.alibabacloud.com/help/en/dts/database-availability-check-failed), với nhiều cấu hình, **target database phải được tạo trước**; DTS không tự tạo mọi DB. Một số engine/version có ngoại lệ. Vì vậy khi PreCheck báo **database availability fail**, kiểm tra target schema/database tồn tại, target grants và object mapping; đừng sửa route hoặc mở public IP nếu lỗi không liên quan network.

## 14. Lab 1: RDS MySQL sang RDS MySQL cùng region

**Mục tiêu:** hiểu RDS managed connectivity, DTS role, database privileges, TLS và kiểm tra dữ liệu. Mọi resource là giả định trong **Singapore ap-southeast-1**; chỉ thao tác nếu đã có account/DB lab được phê duyệt.

| Thành phần | Giá trị giả định | Bảo vệ |
| --- | --- | --- |
| Source | RDS MySQL 8.x, source-rds-lab | Private endpoint, backup |
| Destination | RDS MySQL 8.x, dest-rds-lab | Private endpoint, database đã tạo |
| Migration objects | orders_demo → orders_demo_target | Dữ liệu giả, không có PII |
| Task | One-way Data Migration | Schema + Full + Incremental |
| Network | Alibaba Cloud Instance ở cả hai đầu | DTS-managed whitelist, verify |
| Cloud identity | AliyunDTSDefaultRole | dts.aliyuncs.com trust + policy |
| Database users | dts_source_rds, dts_target_rds | Dedicated, scoped grants |
| TLS | SSL-encrypted nếu DB và task hỗ trợ | Kiểm tra cả hai endpoint |
| Monitoring | DTS status/lag + RDS metrics | Alert task failures |

### 14.1 Chuẩn bị

1. Xác nhận account, region, engine versions, RDS IDs, DTS supported matrix và billing.
2. Kiểm tra backup/snapshot của cả nguồn lẫn đích và restore plan.
3. Chuẩn bị schema orders_demo với vài records giả, ghi **row count, PK list và business totals**.
4. Tạo destination database orders_demo_target nếu DTS connector đòi có trước.
5. Tạo **standard database accounts riêng**; cấp permissions theo **managed RDS MySQL** và task types trong tài liệu, không dùng account application.
6. Bật TLS nếu được phê duyệt, kiểm tra credential/CA, ghi vào secret store.
7. Xác nhận DTS service role, operator access, no unexpected public endpoints.

### 14.2 Cấu hình network, task và PreCheck

1. Chọn **Alibaba Cloud Instance** ở Source và Destination, chọn đúng instance ID/region.
2. Trong RDS Console, xác minh **DTS-related IP whitelist groups** được DTS thêm theo integration; không mở CIDR rộng thủ công.
3. Chọn Schema/Full/Incremental Migration; chỉ chọn những tables cần di chuyển.
4. Bật full-load throttling nếu RDS nhỏ, kiểm tra tác động tới API.
5. Chạy **Test Connection và PreCheck**; không bỏ qua connectivity, replication/permission hoặc SSL failures.
6. Khởi chạy task, theo dõi full data progress, incremental lag, source binlog retention, destination CPU/IOPS.
7. Khi lag về ngưỡng chấp nhận, dùng DTS Data Verification và truy vấn mẫu để đối soát.

### 14.3 Truy vấn đối soát trên DB lab

~~~sql
-- Chạy riêng ở source và destination theo các bảng đã mapping.
SELECT COUNT(*) AS row_count FROM purchase_orders;

SELECT COUNT(*) AS paid_orders,
       SUM(amount) AS total_paid
FROM purchase_orders
WHERE status = 'PAID';
~~~

**COUNT/SUM bằng nhau chưa chứng minh mọi row và column giống nhau.** Dùng key-based comparisons/verification với mode thích hợp. DTS Data Verification có điều kiện với PK/unique indexes, task statuses và các chế độ tính phí; xác minh trên [Configure data verification](https://www.alibabacloud.com/help/en/dts/user-guide/enable-data-verification).

### 14.4 Cleanup

1. Ghi task ID, source/destination IDs, grants, selected objects, start/end, precheck result, latency và validation evidence.
2. Khi đã đóng cutover/failback window, stop/terminate/release DTS task theo billing mode.
3. Rà soát và thu hồi **chỉ các DTS whitelist/SG entries không còn tác vụ nào cần**.
4. Disable/revoke dedicated DB accounts hoặc rotate credentials theo chính sách.
5. Kiểm tra billing DTS/RDS/SSL/logs và dọn tài nguyên lab theo phê duyệt.

**Không xóa database nguồn trong bài học.** DTS migration không tự xóa source data; decommission cần dự án và approval riêng.

## 15. Lab 2: IDC MySQL qua VPN và VPC data channel

**Bối cảnh:** MySQL tại IDC có private IP giả định **10.52.8.15:3306**; destination RDS Singapore. IDC ↔ VPC qua VPN Gateway đã có kết nối bảo mật.

~~~mermaid
flowchart LR
  DTS["DTS workers"] --> PLC["PrivateLink VPC data channel"]
  subgraph VPC["Alibaba VPC Singapore"]
    PLC --> A["ENI Zone A / vSwitch-A"]
    PLC --> B["ENI Zone B / vSwitch-B"]
    A --> VPN["VPN Gateway"]
    B --> VPN
    DST["RDS destination"]
  end
  VPN --> FW["IDC firewall / return routes"]
  FW --> DB["MySQL 10.52.8.15:3306"]
  DTS --> DST
~~~

### 15.1 Thiết lập network path

1. Kiểm tra tính năng **VPC data channel** hỗ trợ combination: engine, access method, region.
2. Chọn **Express Connect/VPN Gateway/SAG** theo môi trường thật và chọn **2 vSwitch khác AZ**, đủ private IPs.
3. Xác nhận DTS tạo ENIs, PrivateLink và service SG **DTS_VPCNAT**.
4. Network team cấu hình **routes VPC tới IDC và return routes** cho cả hai vSwitch CIDRs.
5. IDC firewall chỉ cho phép **vSwitch CIDRs** tới TCP 3306 trên host DB; không mở toàn Internet.
6. DB listen trên private IP/port, có TLS và dedicated source account.
7. Trong DTS, chạy connectivity test và PreCheck; nếu lỗi hãy kiểm tra ENI/vSwitch, routes, host firewall, SQL privileges theo từng tầng.

**Không tự chỉnh/xóa DTS_VPCNAT SG/ENIs theo cách thủ công.** Đây là thành phần dịch vụ quản lý; không gắn SG này cho ECS khác hoặc dùng rule nội bộ của SG làm tiền lệ mở database whitelist.

### 15.2 Bài kiểm thử âm/dương

| Test | Kỳ vọng | Điều tra nếu FAIL |
| --- | --- | --- |
| ECS test trên vSwitch có route đến IDC | TCP tới DB port được phép | VPN routes/firewall |
| DTS PreCheck source connection | PASS | ENI path, DTS CIDR/roles, DB auth |
| VSwitch B khi VSwitch A không khả dụng | Có failover path theo thiết kế | B CIDR/route/firewall chưa mở |
| SQL SELECT trên object đã chọn | PASS | DB source grants |
| SQL replication/CDC precheck | PASS khi bật incremental | Binlog/role/heartbeat |
| Sai DB password trong môi trường lab | AUTH FAIL | Không cố sửa bằng 0.0.0.0/0 |
| TLS certificate không hợp lệ | TLS FAIL | CA/hostname/DB SSL config |

Khi task hết sử dụng, đối soát các quyền do DTS tạo và quyền mạng của IDC; ghi rõ **owner, expiration date, rollback và task IDs khác còn phụ thuộc** trước khi thu hồi.

## 16. Giám sát DTS: trạng thái, lag, độ đúng và chi phí

### 16.1 Chỉ số cần có

| Metric | Nơi quan sát | Vì sao quan trọng |
| --- | --- | --- |
| Task status/Exception/Paused | DTS Console + CloudMonitor | Biết task ngừng chạy |
| Full stage progress/rate | DTS task details | Phát hiện full load không hoàn thành |
| Incremental migration/sync latency | DTS task metrics | Backlog và khả năng cutover |
| Verification inconsistency | DTS Data Verification | Phát hiện records/schema lệch |
| Source DB CPU/connections/IOPS/binlog | RDS/DB metrics | Không làm hỏng OLTP, tránh mất CDC window |
| Destination writes/locks/disk | RDS/DB metrics | Detect target apply bottleneck |
| VPN/CEN packet drops/routing | Network monitoring | Phát hiện network congestion/outage |
| RAM roles/DB account changes | ActionTrail/DB audit | Phát hiện quyền thay đổi bất thường |
| DTS/Internet traffic bill | Billing Center | Không để task nhàn rỗi vẫn tốn phí |

Tài liệu [Configure monitoring and alerting](https://www.alibabacloud.com/help/en/dts/user-guide/configure-monitoring-and-alerting-1) (07/2026) mô tả **Full Synchronization Timeout** có thể bật mặc định với ngưỡng 24 giờ, trong khi **Sync Latency/Status** có thể **chưa bật sẵn**. Phải chủ động kích hoạt alerts và **CloudMonitor subscriptions** cho người nhận thông báo.

### 16.2 Mẫu cảnh báo giả định

~~~yaml
# Chỉ là requirements YAML, không phải DTS API request.
task: orders-migration-lab
source_log_retention_hours: 72
alerts:
  sync_latency_warn_seconds: 30
  sync_latency_critical_seconds: 120
  task_status: [Exception, Paused]
  destination_disk_free_percent_min: 20
  source_replication_log_warning_hours: 12
owners: [dba, data-platform, sre]
~~~

Đây là SLO ví dụ, không phải default DTS. Chọn ngưỡng dựa trên source write rate, binlog/WAL retention, destination capacity và thời gian DBA/SRE phản ứng. **Lag gần 0 ở một điểm đo** không đủ kết luận an toàn cutover.

### 16.3 Giải thích incremental latency

Lag phản ánh mức chậm giữa source changes và destination apply theo phương pháp tính của DTS. Khi source gần như không có write, heartbeat/metric update có thể cần giải thích riêng. Theo [troubleshoot incremental latency](https://www.alibabacloud.com/help/en/dts/support/an-incremental-migration-or-synchronization-task-of-dts-is-delayed), lag tăng do DTS specification quá nhỏ, source large transactions, destination writes chậm hoặc cross-region/network bottleneck.

**Không khắc phục bằng tăng log retention vô hạn** khi storage gần đầy; phải xử lý nguyên nhân và lập kế hoạch capacity. DTS có throttling RPS/MB/s cho stages được hỗ trợ, nhưng thiết lập quá thấp cũng kéo dài backlog và window.

## 17. Runbook PreCheck và lỗi đang chạy

### 17.1 Ma trận triệu chứng – tầng lỗi – cách xử lý

| Triệu chứng | Tầng có thể sai | Hành động cần làm |
| --- | --- | --- |
| **Abnormal.RamCheckUserRole** | RAM service role | Xem AliyunDTSDefaultRole, trust **dts.aliyuncs.com**, AliyunDTSRolePolicy |
| Không chọn/đọc được RDS instance | RAM/operator/cross-account | Account/region, role trust, service permissions, instance ID |
| **DTS-002010** hoặc connectivity PreCheck fail | Credential/whitelist/network | Kiểm tra cả DB password và DTS worker IP CIDR/SG |
| Test Connection PASS nhưng PreCheck fail | Giai đoạn precheck khác connectivity check | Mở report lỗi đúng stage, engine và endpoint |
| MySQL Access denied user@host | DB auth/host mapping | User/password, MySQL grants, network source IP |
| TCP timeout | Route/firewall/SG/IP whitelist | DTS actual access method, CIDRs, private/public path |
| Connection refused | DB không listen/port sai | MySQL bind-address, port, host firewall |
| RDS source managed nhưng không có DTS whitelist | Managed integration/role/cross-region | Kiểm tra type Alibaba Cloud Instance và DTS-created entries |
| ECS self-managed cluster chỉ node đầu chạy | DTS SG chỉ auto add một node | Cập nhật rule/SG các nodes khác theo docs |
| VPN VPC data channel không tới IDC | Return route, vSwitch CIDRs, ENI path | Route VPC/IDC, firewall cả 2 zones |
| Cross-account role assume thất bại | Wrong principal/trust/role name | Trust Policy, task creator account ID, supported workflow |
| TLS handshake failed | Cert/SSL mismatch | Enable DB SSL, CA/hostname/connector support |
| Full load chạy nhưng incremental fail | MySQL binlog/Pg WAL hoặc privileges | Replication grants, log retention, source ownership |
| Target database unavailable | DB chưa được tạo hoặc user thiếu grants | DB exists, target schema, DML/DDL rights |
| Data import lỗi duplicate PK | Target dữ liệu cũ hoặc source/target conflict | Object mapping, cleanup plan, data verification |
| Target writes chậm, incremental lag tăng | RDS IOPS/CPU/locks hoặc DTS spec | Destination metrics, batch size, throttling/scale |
| Task lỗi sau password rotation | DTS vẫn dùng credential cũ | Update DTS connection, recover failed module |
| Job stopped nhưng vẫn có phí | Task instance/billing lifecycle chưa kết thúc | DTS instance status, mode, terminate/release theo docs |

### 17.2 Vì sao DTS-002010 không luôn là sai mật khẩu?

Theo [Source or destination database connection fails](https://www.alibabacloud.com/help/en/dts/support/what-can-i-do-if-the-dts-instance-cannot-connect-to-the-source-or-destination-database) (06/2026), mã **DTS-002010** có thể xuất hiện khi kết nối nguồn/đích không thành công; một nguyên nhân phổ biến là **source/destination whitelist không có đầy đủ DTS CIDRs**, nhất là cross-region/self-managed DB. Vì vậy phải kiểm tra **network path + SQL authentication**, không chỉ reset password liên tục.

### 17.3 Quy trình điều tra 8 bước

~~~text
1. Task ID / task type / source + destination engine / region / account
           ↓
2. Source và target Access Method có đúng? Public có được hỗ trợ?
           ↓
3. RAM operator, AliyunDTSDefaultRole, cross-account AssumeRole
           ↓
4. Endpoint/port/DNS/route/ENI/VPC/SG/firewall/whitelist DTS CIDRs
           ↓
5. Source DB auth + SELECT/replication, target DB auth + DML/DDL
           ↓
6. TLS/CA/hostname và credential rotation timing
           ↓
7. Binlog/WAL retention, source/dest capacity, DTS lag/status
           ↓
8. Data verification, remediation, approval/rollback/cleanup
~~~

Một thay đổi chỉ được coi là sửa đúng lỗi khi **PreCheck tương ứng PASS** và các thử nghiệm âm vẫn bảo vệ dữ liệu: nguồn IP không được cấp không thể truy cập, account đọc nguồn không thể DROP bảng, account target không ghi ra DB khác.

### 17.4 Khi nào escalate?

- Kết nối giữa DTS-managed workers và managed RDS vẫn lỗi sau khi IAM/whitelist/DB auth đã được xác minh.
- CIDR thay đổi hoặc regional DTS worker IP list không khớp documentation hiện hành.
- Cross-account role/PrivateLink ENIs không được tạo dù permissions đã đúng.
- Có sự cố CDC không khôi phục được binlog/WAL log position, hoặc data verification mismatch lan rộng.
- Cần chuyển kiểu access method giữa chừng nhưng task type không hỗ trợ edit in place.

Thu thập **task ID, request ID, region, timestamp, precheck report, Network Access Matrix, redacted logs, resource versions** cho Alibaba Cloud support; không gửi password/AccessKey/PII qua ticket.

## 18. Cutover, failback và thu hồi quyền sau migration

### 18.1 Cutover runbook một chiều

~~~mermaid
flowchart TD
  A["Backup source + target / confirm restore plan"] --> B["Full load completed"]
  B --> C["Incremental Running + low stable lag"]
  C --> D["Full/incremental data verification"]
  D -->|Mismatch| FIX["Investigate + repair + rerun checks"]
  FIX --> D
  D -->|PASS| E["Announce cutover + freeze writes to source"]
  E --> F["Wait final changes applied / validate counts"]
  F --> G["Switch app connection/config to target"]
  G --> H["Smoke tests: read/write + latency"]
  H -->|Failure| RB["Apply approved failback procedure"]
  H -->|PASS| I["Observation window + approval"]
  I --> J["Stop/release DTS + revoke temporary access"]
~~~

**Lưu ý:** sau khi application bắt đầu **ghi target**, failback không chỉ đổi URL ngược lại. Nếu source không nhận các ghi mới, quay về source có thể **mất giao dịch**. Phải có kế hoạch reverse replication, write freeze, idempotent replay hoặc business-approved loss window, cùng người ký phê duyệt.

### 18.2 Các điều kiện GO/NO-GO

| Điều kiện | GO | NO-GO |
| --- | --- | --- |
| DTS state | Incremental Running, không có critical errors | Exception/Paused, log position thất lạc |
| Replication lag | Dưới ngưỡng ổn định và đã xác minh | Lag cao/dao động lớn |
| Data verification | Đối soát phạm vi business critical PASS | Rows/schema/amount mismatch chưa xử lý |
| Target capacity | CPU, IOPS, storage, connections đủ peak | Target sắp full hoặc locks cao |
| Application | Connection string, TLS CA, credentials sẵn | App không kết nối/authorization fail |
| Security | Whitelists/roles có owner và cleanup plan | Public endpoint mở vượt phạm vi |
| Recovery | Backup restore, rollback/failback procedure tested | Không có owner xử lý data diverge |

### 18.3 Thứ tự thu hồi quyền an toàn

1. Xác nhận **task không còn được dùng** và observation/failback period đã kết thúc.
2. Xem **task dependencies**: một DTS CIDR hoặc role có thể phục vụ nhiều tasks; không thu hồi gây đứt task khác.
3. Stop/Terminate/Release theo loại task và billing; lưu IDs/status, export logs tối thiểu cần thiết.
4. Loại **DTS-specific DB whitelist groups**, **ECS SG rules** do DTS tạo nếu không còn dùng, và temporary IDC firewall entries.
5. Thu hồi **cross-account role trusts** chỉ sau khi xác nhận không còn DTS task, không xóa AliyunDTSDefaultRole nếu account vẫn đang dùng DTS.
6. Disable/revoke **dedicated source/target SQL users**, rotate secrets hoặc xóa credential mappings theo policy.
7. Nếu mở **public RDS/IDC endpoint** tạm thời, đóng endpoint và kiểm tra không còn route/SG allow rộng.
8. Lưu audit record: người duyệt, timestamp, trước/sau whitelist, source/target IDs, task ID, verification kết quả.

Theo [Release a DTS instance](https://www.alibabacloud.com/help/en/dts/user-guide/release-dts-instances) (09/2026), sau khi task hoàn tất hoặc instance được giải phóng, cần **thu hồi DTS IP CIDR blocks** không còn dùng. **Pay-as-you-go** có thể release theo quy trình; **subscription** có lifecycle riêng và có thể không cho manual release giống pay-as-you-go.

### 18.4 Data governance sau migration

- **Data lineage:** ai tạo source data, đã transform/filter/mapping gì, destination owner là ai.
- **Data quality:** rows, PK uniqueness, references, timestamps, timezone, decimal precision, charset/collation.
- **Retention:** source có bị giữ quá hạn không? DB target có backup/retention phù hợp không?
- **Access:** account cũ có quyền data không còn cần thiết? DTS role có cross-account trust dư thừa không?
- **Audit:** DTS configuration, precheck, verification và cutover changes có được lưu không?
- **Cost:** instance đang chạy nhàn rỗi, public egress, verification billing và logs đã được kiểm tra chưa?

## 19. Mô hình chi phí cho DTS và mạng

### 19.1 DTS không luôn tính phí theo GB

Theo [DTS billable items](https://www.alibabacloud.com/help/en/dts/product-overview/billable-items) (12/10/2026):

| Hạng mục | Đặc điểm tính phí cần xét |
| --- | --- |
| **Data Migration – Schema Migration** | Thường không tính phí dịch vụ DTS riêng |
| **Data Migration – Full Data Migration** | Thường không tính phí dịch vụ DTS riêng |
| **Data Migration – Incremental Migration** | Tính phí khi incremental stage Running, theo instance class/duration |
| **Data Synchronization** | Incremental sync task tính phí theo mode; có thể tính khi không có changes |
| **Change Tracking** | Instance/transfer usage theo tính năng |
| **DTS Serverless/dedicated clusters** | Theo cách phân bổ compute/cluster riêng |
| **Data Verification** | Có mode miễn phí theo row counts và mode tính phí theo volume/loại; incremental verification có chính sách riêng |
| **Public Internet transfer** | Có thể phát sinh phí network, tùy source/destination Access Method và task |
| **VPN/CEN/Express Connect** | Dịch vụ kết nối độc lập có phí riêng |
| **RDS/ECS/OSS/CloudMonitor/ActionTrail** | Tài nguyên phụ trợ vẫn có bill/usage/retention |

**Data Migration pay-as-you-go** có thể chỉ tính incremental khi Running. **Synchronization instance** có incremental component và có thể tiếp tục tính phí khi không có bản ghi mới, thậm chí các chính sách billing khi paused khác migration. Vì vậy không suy rằng “không thấy bytes truyền qua” nghĩa bill 0.

### 19.2 Tính ảnh hưởng của thời gian chạy

~~~text
Ví dụ giả định:
  DTS incremental migration chạy 24 giờ/ngày trong 14 ngày
  = 336 instance-hours theo giả định không gián đoạn.

  Nếu được cắt xuống 2 ngày:
  = 48 instance-hours.

  Phần chênh lệch = 288 instance-hours
  (chưa tính instance class, service pricing, billing granularity)

  Network/data:
  source read bytes + destination write bytes + network egress
  + verification + DB compute/IOPS + private connectivity + logs
~~~

Đây **không phải dự báo USD**. Cần lấy region, task type, specification/link count, billing mode, durations và public/private path từ **Alibaba Cloud Pricing Calculator**. Throttling quá mạnh có thể kéo dài incremental window và làm tổng phí tăng, nhưng không nên tăng thông lượng vượt khả năng source/target.

### 19.3 Các mục tiêu unit economics

- **Cost per successfully migrated TB**, tính dữ liệu thực đã verification PASS.
- **Cost per day of guaranteed incremental freshness**, với SLO lag và incident response.
- **Public network bytes per migration**, nếu cần EIP/egress.
- **DB impact cost**: RDS scaling/IOPS tạm thời để đạt lịch cutover.
- **Operational/security cost**: thời gian mở quyền rộng, ticket/approval, monitoring, rollback và audit.

**Không loại bỏ backup, TLS hay monitoring chỉ để giảm một phần DTS bill.** TCO phải bao gồm cả rủi ro migration sai dữ liệu và downtime ứng dụng.

## 20. Bài tập tình huống và lời giải định hướng

### Tình huống A — RDS cùng region, DTS không kết nối được

Một ứng dụng Spring Boot chạy trên ECS 10.40.1.10 có thể truy cập RDS MySQL qua private endpoint. Khi tạo DTS migration task cùng region, **Source Database Connectivity** vẫn FAIL. Người vận hành đề xuất thêm 0.0.0.0/0 vào RDS whitelist.

1. Vì sao ECS vào được không chứng minh DTS vào được?
2. Với **Alibaba Cloud Instance**, DTS thường thêm whitelist như thế nào?
3. Cần kiểm tra default service role và database user theo thứ tự ra sao?
4. Có thể kiểm tra điều gì ở RDS whitelist và DTS PreCheck?
5. Cách sửa nào tránh mở public endpoint?

**Gợi ý:** ECS IP và DTS worker IP khác nhau; kiểm tra **AliyunDTSDefaultRole**, type Alibaba Cloud Instance, DTS-created allowlist, DB credentials/privileges và report trước khi thay firewall.

### Tình huống B — IDC kết nối qua VPN nhưng PreCheck timeout

MySQL tại IDC 10.52.8.15:3306, DTS Singapore sử dụng **VPC data channel**, có hai ENIs thuộc vSwitch-A và vSwitch-B. Network team chỉ cho phép CIDR vSwitch-A, quên return route tới B.

1. Tại sao lỗi có thể xảy ra không liên tục?
2. Phải sửa inbound firewall và return route nào?
3. Vai trò của PrivateLink/ENIs khác SG database thế nào?
4. Vì sao không được xóa SG DTS_VPCNAT?
5. Test từ ECS đặt trên một vSwitch nói lên điều gì và chưa chứng minh điều gì?

**Gợi ý:** hai ENIs có thể là network access points theo zone; IDC phải cho phép **cả hai vSwitch CIDRs** và có routes hai chiều. ECS test kiểm chứng routing tương tự, còn **DTS PreCheck** xác nhận path thực tế của DTS.

### Tình huống C — Cross-account có quyền RAM nhưng SQL denied

DTS task được tạo trong **Account B**, RDS nguồn thuộc **Account A**. Account A tạo RAM role cho Account B assume, resource xuất hiện trong DTS Console nhưng migration vẫn lỗi **Access denied for user**.

1. Phân biệt RAM role với DB account.
2. Cần kiểm tra source account/DB user được nhập ở đâu?
3. Nếu nguồn dùng self-managed MySQL incremental, cần thêm nhóm privilege nào?
4. Làm sao tránh dùng một admin password chung cho cả nguồn/đích?
5. Sau migration, thu hồi thứ gì trước, thứ gì sau?

**Gợi ý:** cross-account RAM chỉ giải quyết **cloud resource discovery/control**, SQL login cần dedicated DB user và quyền SELECT/replication; rollback/failback đóng xong mới thu hồi.

### Tình huống D — Full migration thành công nhưng incremental bị dừng

Self-managed MySQL nguồn có log_bin=ON. Full load hoàn tất, sau đó incremental stage lỗi vì DTS không đọc binlog hoặc binlog cũ đã bị xóa.

1. Tại sao quyền SELECT có thể đủ full nhưng không đủ incremental?
2. Kiểm tra REPLICATION CLIENT, REPLICATION SLAVE/REPLICA, SHOW VIEW và heartbeat permissions ở đâu?
3. Những biến MySQL nào phản ánh binlog mode và retention?
4. Nếu mất log position, có thể chỉ restart task và mong data tự đúng không?
5. Biện pháp gì tránh mất log window trong lần chạy tiếp?

**Gợi ý:** incremental yêu cầu CDC/replication privileges và log retention; nếu log đã purge, cần đánh giá recovery/reinitialization/backfill, không coi dữ liệu đích tự cập nhật đúng.

### Tình huống E — Đổi password khiến task ngừng

DBA rotate password của dts_source khi DTS sync đang chạy, không cập nhật task. Sau đó **Sync Status=Exception** và lag tăng nhanh.

1. Root cause thuộc tầng mạng hay auth?
2. Update connection credential ở đâu?
3. Cần quan sát những metrics nào trước khi khôi phục?
4. Tại sao không nên disable binlog retention để giải phóng disk?
5. Đề xuất quy trình rotation ít gián đoạn hơn cho lần sau.

**Gợi ý:** đổi password phải phối hợp giữa DB secret store và DTS connection, restart module theo hướng dẫn; quan sát lag và log retention, cần alerts.

### Tình huống F — Cross-region migration bị mở public endpoint

Một dự án cần chuyển dữ liệu từ nguồn RDS region X sang destination region Y. Đội thấy DTS migration có đường public đến nguồn, muốn giữ public endpoint sau cutover để tiện debug.

1. Vì sao lựa chọn public có thể phụ thuộc **task type và region**, không phải cross-account?
2. Cần lấy whitelist CIDRs theo region/access method nào?
3. TLS, data residency và egress cost được xét như thế nào?
4. Sau migration, cần dọn network access theo thứ tự nào?
5. Có nên coi một việc mở public endpoint là tài nguyên permanent không?

**Gợi ý:** public endpoint nên được giới hạn bằng DTS CIDRs, TLS, TTL, approval; đóng sau cutover/failback, không giữ để tránh vận hành qua VPN/bastion.

### Tình huống G — Tính phí incremental vẫn tăng khi nguồn không ghi gì

Một task synchronization pay-as-you-go vẫn chạy 24/7 nhưng hầu như không có changes trong một tuần. Nhóm thấy DTS bill tăng và nghĩ cấu hình sai.

1. DTS billable item nào phụ thuộc **running time/specification** thay vì số bản ghi mới?
2. Schema/full trong data migration có cùng quy tắc tính phí incremental không?
3. Khi nào stop/release được một task migration one-off?
4. Vì sao không nên tắt synchronization nếu destination còn cần data freshness?
5. Nêu các khoản có thể phát sinh ngoài DTS instance fee.

**Gợi ý:** incremental synchronization vẫn dùng capacity và tính phí theo mode; so TCO với yêu cầu freshness, cân nhắc subscription/serverless theo supported edition, không dừng task tùy tiện.

### Tình huống H — PreCheck PASS nhưng dữ liệu đích khác nguồn

Sau migration 5 TB, DTS PreCheck và Full stage đều thành công, nhưng kiểm thử phát hiện 3.000 records thiếu do mapping/filter sai.

1. PreCheck kiểm tra điều gì, không kiểm tra điều gì?
2. Có những loại **Data Verification** nào? Khi nào chỉ COUNT không đủ?
3. Vì sao cần PK/unique indexes và định nghĩa dữ liệu hợp lệ?
4. Có nên cutover khi chỉ thấy latency gần 0?
5. Quy trình sửa mismatch, verify lại và rollback thế nào?

**Gợi ý:** PreCheck không chứng minh data equality; so schema, full/incremental results, row content, PKs, business totals; điều tra mapping/unsupported SQL/lag rồi mới GO.

## 21. Những ngộ nhận dễ dẫn tới sự cố

| Ngộ nhận | Điều chính xác hơn |
| --- | --- |
| “DTS là một TCP proxy từ source sang target.” | DTS là dịch vụ thực hiện kết nối/đọc/ghi tới hai endpoints theo task |
| “Hai DB phải VPC peering trực tiếp.” | Nhiều task DTS không cần route source ↔ destination; DTS phải tới được cả hai |
| “Cùng account là private, khác account là public.” | Network method phụ thuộc **task type, engine và region**, cross-account là vấn đề RAM |
| “RDS managed luôn phải tự whitelist DTS IP.” | Với Alibaba Cloud Instance, DTS thường tự thêm, vẫn có ngoại lệ |
| “DTS CIDR luôn là IP ECS ứng dụng.” | DTS worker/ENI có source IP riêng |
| “0.0.0.0/0 là cách tạm thời chấp nhận được để qua precheck.” | Tăng mạnh exposure; dùng CIDRs được công bố và đúng port |
| “DTS_VPCNAT SG do DTS tạo có thể dùng chung cho app ECS.” | Đây là SG dành riêng internal channel, không gắn vào resource khác |
| “VPC data channel sẽ tự thêm route tới IDC.” | Không; VPC/IDC route và firewall thuộc trách nhiệm đội mạng |
| “Có AliyunDTSFullAccess là SELECT được MySQL.” | RAM control plane khác SQL account/privileges |
| “Cross-account AssumeRole thay DB password.” | Role cho DTS truy cập metadata/resource, SQL login vẫn cần |
| “MySQL SELECT đủ cho incremental binlog CDC.” | Cần replication privileges và log prerequisites |
| “PostgreSQL source không bao giờ cần privileged role.” | DTS connector/engine có trường hợp bắt buộc privileged owner/superuser |
| “SSL trong Console nghĩa DB traffic được mã hóa.” | Phải bật TLS trên DB và DTS connection riêng |
| “Pass Test Connection thì tất cả PreCheck cũng pass.” | PreCheck có các bước khác như grants, binlog/schema |
| “PreCheck PASS nghĩa migration data đúng 100%.” | Cần Data Verification và business reconciliation |
| “Incremental Running nghĩa lag luôn 0.” | Lag có thể do capacity, large transactions, network và destination |
| “Stop DTS xong whitelist tự biến mất.” | Có thể phải thu hồi DTS-related entries thủ công |
| “Không có changes thì DTS incremental miễn phí.” | Instance tính phí theo running time/mode dù không có changes |
| “DTS đồng bộ là backup.” | Replication có thể sao chép các xóa/sửa sai; cần backup/PITR |
| “Sau khi app ghi target có thể rollback sang source chỉ bằng đổi JDBC URL.” | Cần failback plan cho các ghi mới, tránh mất dữ liệu |

## 22. Checklist trước production

- [ ] Đã xác định **Migration, Synchronization, Change Tracking** hay Data Verification, đúng source–destination supported matrix.
- [ ] Đã chọn Schema/Full/Incremental theo downtime/SLO và khả năng source logs.
- [ ] Đã lập **Network Access Matrix riêng cho source và destination**, gồm region, endpoint, port, CIDRs và owner.
- [ ] Đã xác minh DTS **Access Method** thực tế; không giả định task public hay private chỉ từ account/VPC.
- [ ] Với Alibaba Cloud Instance, đã kiểm tra DTS automatic whitelist và exceptions.
- [ ] Với Self-managed ECS, đã kiểm tra SG rule do DTS tạo, host firewall, bind address và các cluster nodes khác.
- [ ] Với public access, chỉ mở **published DTS public IP CIDRs** của đúng region/method, không dùng 0.0.0.0/0.
- [ ] Với VPN/Express Connect/SAG, đã kiểm tra **VPC data channel** support, 2 ENIs/vSwitches, routes 2 chiều, CIDRs và DTS_VPCNAT.
- [ ] Với CEN, đã đối chiếu cloud-service CIDR và route semantics riêng, không áp hướng VPN mặc định.
- [ ] Đã có RAM operator policy đúng scope, DTS default role/trust/policy hợp lệ.
- [ ] Cross-account tasks có role/trust đúng **account owner ↔ creator** và audit.
- [ ] Source DB user chỉ có những quyền đọc/replication/heartbeat bắt buộc cho task.
- [ ] Destination DB user chỉ có DML/DDL trên đúng schemas/objects theo mapping.
- [ ] Các privileged account exceptions (PostgreSQL hoặc two-way) có approval, expiration và revoke plan.
- [ ] Credentials được quản lý bằng secret store, rotation procedure rõ, không lộ AccessKey/password.
- [ ] TLS/SSL được bật và xác minh **cả source và destination** nếu yêu cầu.
- [ ] Source binlog/WAL settings và retention đủ cho full-load + outage/backlog worst case.
- [ ] Target database/schema đã tồn tại nếu DTS không tự tạo, quota/disk/connections đủ peak.
- [ ] PreCheck PASS; warnings đã được owner phân tích và ký duyệt.
- [ ] Đã bật status/latency alerts, CloudMonitor subscription và network/DB metrics.
- [ ] Có Data Verification và kiểm tra row counts, PK/schema, business totals, late updates.
- [ ] Cutover cần freeze writes/lag threshold, rollback/failback, business stakeholder approval.
- [ ] Có kế hoạch stop/release task và thu hồi **whitelist/SG/cross-account role/SQL users** khi kết thúc.
- [ ] Dự toán DTS running hours/specification, validation, egress/VPN/CEN, RDS/ECS/OSS/logging và ngân sách.
- [ ] Đã kiểm thử incident runbook, restore, log retention và post-cutover monitoring.

## 23. Tài liệu Alibaba Cloud chính thức

Các liên kết sau được đối chiếu với hướng dẫn Alibaba Cloud công bố đến **tháng 11/2026**; tính năng, tên trường và phí cần được kiểm tra lại theo account, region, database engine/version, task type và edition.

### Quyền RAM và cross-account

- [Grant DTS permissions to access cloud resources](https://www.alibabacloud.com/help/en/dts/user-guide/authorize-dts-to-access-alibaba-cloud-resources) — AliyunDTSDefaultRole, AliyunDTSRolePolicy, trust principal (06/2026).
- [DTS system policies](https://www.alibabacloud.com/help/en/dts/dts) — AliyunDTSFullAccess, ReadOnlyAccess, role policies.
- [Configure RAM authorization for cross-account tasks](https://www.alibabacloud.com/help/en/dts/user-guide/configure-ram-authorization-for-cross-account-data-migration-and-synchronization) — trust role + three account scenarios.
- [Configure a cross-account DTS task](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-or-migrate-data-across-alibaba-cloud-accounts) — source/destination account ownership.

### Network, CIDR và VPC data channel

- [Whitelist DTS server IP addresses](https://www.alibabacloud.com/help/en/dts/user-guide/add-the-cidr-blocks-of-dts-servers-to-the-security-settings-of-on-premises-databases) — automatic/manual CIDRs, special cases, per-region tables (10/2026).
- [What is a VPC data channel](https://www.alibabacloud.com/help/en/dts/user-guide/what-is-a-vpc-data-channel) — PrivateLink ENIs, VPC/switch zones, DTS_VPCNAT và scope (07/2026).
- [DTS FAQ](https://www.alibabacloud.com/help/en/dts/faq) — network/cross-region migration, synchronization differences và routing.
- [DTS-related questions](https://www.alibabacloud.com/help/en/dts/support/dts-related-questions) — password change, public Access Method restrictions.
- [Python SDK WhiteIpList example](https://www.alibabacloud.com/help/en/dts/developer-reference/example-for-using-openapi) — đọc DTS IP ranges qua OpenAPI khi có quyền.

### Database account permissions và PreCheck

- [Prepare database accounts for data migration](https://www.alibabacloud.com/help/en/dts/user-guide/prepare-the-database-accounts-for-data-migration) — required source/destination privileges theo engine và stage (06/2026).
- [Prepare database accounts for data synchronization](https://www.alibabacloud.com/help/en/dts/user-guide/prepare-the-database-accounts-for-data-synchronization) — privileges cho one-way và two-way tasks.
- [Troubleshoot source DB connectivity precheck](https://www.alibabacloud.com/help/en/dts/user-guide/source-database-connectivity-check) — auth/whitelist/route (08/2026).
- [Troubleshoot destination DB connectivity precheck](https://www.alibabacloud.com/help/en/dts/user-guide/target-database-connectivity-check) — target account/SG/firewall (08/2026).
- [Source/destination connection error DTS-002010](https://www.alibabacloud.com/help/en/dts/support/what-can-i-do-if-the-dts-instance-cannot-connect-to-the-source-or-destination-database) — nguyên nhân thiếu DTS whitelist.
- [Database availability check failed](https://www.alibabacloud.com/help/en/dts/database-availability-check-failed) — target DB chưa tạo.
- [Manage database connections in DTS](https://www.alibabacloud.com/help/en/dts/user-guide/database-connection-management) — SSL-encrypted/Non-encrypted.

### Monitoring, verification, lifecycle và billing

- [Configure data synchronization on new DTS Console](https://www.alibabacloud.com/help/en/dts/getting-started/configure-a-data-synchronization-task-using-the-new-dts-console) — source/destination/config/monitoring.
- [Configure DTS monitoring and alerting](https://www.alibabacloud.com/help/en/dts/user-guide/configure-monitoring-and-alerting-1) — status/latency/CloudMonitor (07/2026).
- [Troubleshoot incremental task latency](https://www.alibabacloud.com/help/en/dts/support/an-incremental-migration-or-synchronization-task-of-dts-is-delayed) — RPS/large transactions/target bottleneck.
- [Configure data verification](https://www.alibabacloud.com/help/en/dts/user-guide/enable-data-verification) — full/incremental verification, PK/unique indexes và pricing.
- [View data verification results](https://www.alibabacloud.com/help/en/dts/user-guide/view-data-verification-details) — inconsistencies và verification states.
- [DTS billable items](https://www.alibabacloud.com/help/en/dts/product-overview/billable-items) — migration/sync/change tracking, mode và network charges (10/2026).
- [DTS billing methods](https://www.alibabacloud.com/help/en/dts/product-overview/billing-methods) — pay-as-you-go, subscription, serverless.
- [Release a DTS instance](https://www.alibabacloud.com/help/en/dts/user-guide/release-dts-instances) — pay-as-you-go release và cleanup IP allowlists.
