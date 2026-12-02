# Phân bổ chi phí theo tài khoản, Resource Group và tag trên Alibaba Cloud

## 1. Mục tiêu và bối cảnh

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản, phân quyền, VPC, ECS, OSS, cơ sở dữ liệu tới container, serverless, tích hợp sự kiện, bảo mật, giám sát và kiểm soát chi phí. Bài thuộc chương **Quản lý chi phí**, trả lời câu hỏi: **khoản tiền cloud nào thuộc về nhóm, sản phẩm, dự án và môi trường nào?**

Kết thúc bài học, người học có thể:

1. Phân biệt ba chiều tổ chức cloud: **Alibaba Cloud account / Resource Directory**, **Resource Group** và **tag**.
2. Thiết kế phân loại cho ứng dụng Java/Spring Boot trên ECS, ACK, RDS, OSS, ALB và các dịch vụ chia sẻ.
3. Thiết lập tag keys dùng trong **Cost Allocation Tags**, kiểm tra trong **Expenses and Costs**, **Split Bills** và **Cost Analysis**.
4. Kết hợp dữ liệu tài nguyên với **Financial Units / Cost Centers** để lập báo cáo cho phòng ban, dự án và môi trường.
5. Phân bổ chi phí chia sẻ bằng tỷ lệ có căn cứ, giữ nguyên tổng tiền gốc và quản lý phần **Unallocated**.
6. Phân biệt bill, payable amount, amortized cost, subscription, resource plans và discount khi báo cáo.
7. Tổ chức budget, alert, policy gắn tag, đối soát và bài lab tính toán phân bổ hàng tháng.

### Tình huống thực tế

Một doanh nghiệp có hai ứng dụng Java: **Shop API** và **Learning Platform**. Shop chạy trên ECS với RDS MySQL; Learning chạy trên ACK, dùng RDS và OSS. Cả hai dùng chung NAT Gateway, một cụm giám sát SLS, WAF và hạ tầng mạng. Hóa đơn Alibaba Cloud có dòng phí ECS, RDS, OSS, NAT, SLS và các tài nguyên khác, nhưng không tự trả lời rõ nhóm Shop hoặc Learning phải chịu bao nhiêu.

Cần xác định:

- Resource nào thuộc team nào, có owner hay không?
- Các khoản phí account sản xuất và thử nghiệm cần xem riêng ra sao?
- Giá trị tag nào biểu thị dự án, môi trường và cost center kế toán?
- Chi phí cluster ACK dùng chung nhiều namespace chia thế nào?
- Một NAT Gateway hoặc SLS project dùng cho hai nhóm được phân bổ ra sao?
- Chi phí tháng đang xem đã chốt chưa, và số tiền đó có cùng cost basis không?

**Phân bổ chi phí (cost allocation)** tạo ra góc nhìn quản trị; nó **không tự làm thay đổi số tiền Alibaba Cloud thu** và không tự chuyển trách nhiệm thanh toán giữa các tài khoản.

### Showback và chargeback

| Cách làm | Ý nghĩa | Tình huống |
| --- | --- | --- |
| **Cost visibility** | Nhìn thấy chi phí theo người dùng, tài nguyên, product | Dashboard kỹ thuật |
| **Showback** | Công khai báo cáo nội bộ cho các nhóm, chưa hạch toán thu phí | Platform báo cho Shop và Learning |
| **Chargeback** | Phân bổ chi phí chính thức vào ngân sách hoặc cost center | Kế toán nội bộ ghi nhận cho CC100/CC200 |
| **Cost optimization** | Dùng dữ liệu phân bổ để tối ưu | Tìm ECS nhàn rỗi, phí egress và SLS tăng |

## 2. Account, Resource Group và tag khác nhau như thế nào?

### 2.1. Bảng so sánh

| Chiều | Ranh giới | Mục đích | Giới hạn |
| --- | --- | --- | --- |
| **Alibaba Cloud account** | Cấp tài khoản, dùng Resource Directory để tổ chức nhiều account | Cô lập môi trường/đơn vị, phân quyền, báo cáo theo account | Một account có thể chứa nhiều dự án; tổ chức account không đồng nghĩa tự hợp nhất tài chính |
| **Resource Group** | Tài nguyên bên trong **một account** | Nhóm resource để cấp quyền RAM và tổng hợp chi phí | Một resource thuộc một Resource Group tại một thời điểm; không tạo Resource Group xuyên account |
| **Tag** | Cặp `key=value` gắn lên resource được hỗ trợ | Nhiều chiều: project, environment, owner, cost-center | Phải kiểm tra hỗ trợ sản phẩm, bật Cost Allocation Tag key và độ hạt của bill |

Theo tài liệu Alibaba Cloud, **Resource Directory** phù hợp quản lý nhiều tài khoản, **Resource Group** và **tags** là công cụ tổ chức tài nguyên trong từng tài khoản. Không nên coi ba khái niệm này là lựa chọn thay thế nhau.

Ví dụ: một ECS của Shop có:

~~~text
Account:        shop-prod
Resource Group: rg-shop-compute
Tag project:    shop
Tag environment:prod
Tag owner:      team-shop-platform
Tag cost-center:CC100
Tag allocation: direct
~~~

Nhìn vào account thấy production của Shop; nhìn vào Resource Group thấy nhóm quản lý compute; nhìn tag thấy dự án, môi trường và cost center. Chi phí có thể được lọc ở tất cả các chiều khi loại phí và chức năng billing hỗ trợ.

### 2.2. Sơ đồ logic nhiều account

~~~mermaid
flowchart TB
    RD["Resource Directory<br/>Enterprise organization"] --> A["shop-prod account"]
    RD --> B["learning-prod account"]
    RD --> C["shared-services account"]
    RD --> D["sandbox-dev account"]
    A --> AR["Resource Group: rg-shop-compute / rg-shop-data"]
    B --> BR["Resource Group: rg-learning-app / rg-learning-data"]
    C --> CR["Resource Group: rg-network-shared / rg-observability"]
    AR --> AT["project=shop<br/>environment=prod<br/>cost-center=CC100"]
    BR --> BT["project=learning<br/>environment=prod<br/>cost-center=CC200"]
    CR --> CT["allocation=shared<br/>owner=platform"]
    AT --> BILL["Expenses and Costs<br/>Bills + Split Bills"]
    BT --> BILL
    CT --> BILL
    BILL --> FU["Financial Units<br/>Direct + Shared rules"]
    FU --> SB["Showback / Chargeback<br/>Budgets & review"]
~~~

**Chú ý:** Resource Group và các đối tượng tag gắn với tài nguyên trong từng account; một group tạo tại `shop-prod` không tự tồn tại ở `learning-prod`. Khi cần báo cáo nhiều account, phải có quyền tài chính hợp lệ ở phía management/billing account và member accounts.

## 3. Thiết kế cấu trúc tài khoản

### 3.1. Ba mô hình phổ biến

| Mô hình | Ví dụ | Khi thích hợp | Rủi ro |
| --- | --- | --- | --- |
| Một account dùng chung | `main` chứa dev, staging, prod | Lab hoặc tổ chức rất nhỏ | Cần kiểm soát RAM/RG/tag chặt; khó cô lập |
| Account theo môi trường | `dev`, `staging`, `prod` | Muốn tách rủi ro và ngân sách theo environment | Nhiều sản phẩm dùng chung account cần RG/tag |
| Account theo sản phẩm và môi trường | `shop-prod`, `learning-prod`, `shared-services` | Production nhiều owner và yêu cầu cô lập cao | Nhiều role, kết nối mạng, CI/CD và cấu hình billing |

Chọn account theo rủi ro, ownership, yêu cầu kiểm soát và vận hành, **không tạo nhiều account chỉ để thay việc gắn tag**.

### 3.2. Resource Directory không đồng nghĩa hóa đơn tự hợp nhất

**Resource Directory** quản cấu trúc tổ chức account. Quyền xem hóa đơn đa tài khoản và mối quan hệ thanh toán chịu ảnh hưởng bởi **Expenses and Costs / Enterprise Financial Management hoặc Enterprise Account Center** và loại quan hệ thành viên thực tế.

Một bảng chi phí cần tách:

- **Resource owner account:** account sở hữu tài nguyên thực tế.
- **Billing/payment account:** tài khoản phát hành/thanh toán hóa đơn theo quan hệ tài chính.
- **Management account:** quản trị tổ chức hoặc quyền xem dữ liệu doanh nghiệp.
- **Cost owner:** đơn vị nội bộ nhận phân bổ, ví dụ CC100 Shop.

Khi thanh toán tập trung, ECS vẫn có thể thuộc `shop-prod` dù hóa đơn được nhóm tài chính của account quản lý chi trả. Hãy dùng **account identifier** trong bill làm khóa đối chiếu, không chỉ alias có thể thay đổi.

### 3.3. Quy ước inventory account

~~~text
Account alias: shop-prod
Environment: prod
Business unit: Retail
Cost center default: CC100
Technical owner: Team Shop Platform
Finance owner: Shop Finance
Default tag policy: mandatory on supported resources
Shared resource owner: Platform Shared (CC900)
~~~

Với tài nguyên sử dụng chung nhiều account, nên có account `shared-services` hoặc nhóm có owner rõ ràng, sau đó phân bổ chi phí theo usage hoặc tỷ lệ đã duyệt. Không giao chi phí chung ngẫu nhiên cho account được tạo sớm nhất.

## 4. Dùng Resource Group trong một account

### 4.1. Resource Group giúp gì?

Alibaba Cloud Resource Group hỗ trợ gom các tài nguyên có vòng đời hoặc owner giống nhau và có thể sử dụng để cấp quyền RAM theo nhóm, lọc inventory và xem dữ liệu chi phí. Mỗi resource thuộc **một** Resource Group tại một thời điểm; một số dịch vụ có giới hạn đối với phân nhóm hoặc việc chuyển nhóm.

Ví dụ account `shop-prod`:

| Resource Group | Owner | Tài nguyên mẫu | Giá trị |
| --- | --- | --- | --- |
| `rg-shop-compute` | Platform Shop | ECS hoặc tài nguyên compute hỗ trợ | Xem chi phí chạy ứng dụng |
| `rg-shop-data` | Data Team | RDS, OSS resources được hỗ trợ | Xem chi phí data/backup |
| `rg-shop-edge` | Network Team | ALB, EIP hoặc network resources hỗ trợ | Tách network và egress |
| `rg-shop-observability` | SRE | SLS project hoặc tài nguyên monitor hỗ trợ | Quản log retention và phí quan sát |

Một hệ thống nhỏ có thể chọn một group `rg-shop` thay vì quá nhiều group; điều quan trọng là **lý do phân nhóm và trách nhiệm rõ ràng**. Không giả định mọi loại phí trong hóa đơn đều có giá trị Resource Group ở cùng một mức chi tiết.

### 4.2. Quy trình thiết lập

1. Vào đúng account và mở **Resource Management → Resource Group**.
2. Tạo group theo chuẩn tên và owner đã công bố.
3. Gán resource được hỗ trợ vào group ngay khi provisioning hoặc chuyển tài nguyên cũ theo quy trình phê duyệt.
4. Cấp RAM policies theo phạm vi của group khi loại resource/action cho phép.
5. Kiểm tra inventory, **Resource Center** hoặc console sản phẩm xem các resource nằm đúng group.
6. Đối chiếu **Split Bills** hoặc **Cost Analysis** để thấy dữ liệu chi phí theo Resource Group.
7. Theo dõi resource còn trong default group hoặc chưa xác định owner.

**Giao diện billing mới:** tài liệu Alibaba Cloud năm 2026 cho biết cột Resource Group không còn nằm trong **Bill Details** ở một số phiên bản mới; nên xem hoặc lọc **Resource Group** trong **Cost Allocation → Split Bills**. Không suy từ việc thiếu cột rằng Resource Group không còn tồn tại.

### 4.3. Resource Group không thay cho tag

Một ECS trong `rg-shop-compute` vẫn có thể mang:

~~~text
project=shop
environment=prod
service=checkout-api
owner=team-shop
cost-center=CC100
allocation=direct
managed-by=terraform
~~~

Group phục vụ tổ chức và phân quyền; tags cho phép lọc nhiều chiều độc lập và có thể hỗ trợ phân tích chi phí chéo nhóm, như tổng chi phí production của mọi sản phẩm.

## 5. Thiết kế tag chuẩn hóa

### 5.1. Bộ tag quản trị đề xuất

| Tag key | Ví dụ value | Chức năng |
| --- | --- | --- |
| `project` | `shop`, `learning` | Chủ thể sử dụng tài nguyên |
| `environment` | `dev`, `staging`, `prod` | Phân loại vòng đời |
| `cost-center` | `CC100`, `CC200`, `CC900` | Nối về kế toán |
| `owner` | `team-shop` | Người chịu trách nhiệm |
| `service` | `checkout-api` | Chi phí microservice |
| `allocation` | `direct`, `shared`, `unallocated` | Loại phân bổ |
| `managed-by` | `terraform`, `ack`, `manual` | Truy nguồn triển khai |
| `lifecycle` | `persistent`, `ephemeral` | Hỗ trợ dọn tài nguyên |

Giá trị phải chuẩn hóa **chữ hoa/chữ thường, dấu phân tách và từ điển hợp lệ**; không dùng đồng thời `Shop`, `shop-api` và `shop` khi cả ba cùng chỉ một project. Tag key/values có thể xuất hiện trong inventory và báo cáo, vì vậy không ghi mật khẩu, token, thông tin khách hàng hoặc bí mật cá nhân.

### 5.2. Có tag chưa chắc có dữ liệu phân bổ

Không phải mọi loại resource và bill item đều hỗ trợ tag ở độ hạt cần thiết. Ví dụ:

- ECS/RDS thường có instance để nhận diện và tag tại mức phù hợp.
- OSS có thể phát sinh bill gốc theo region và được **Split Bills** phân rã về bucket.
- EIP, CDN, snapshot hoặc các khoản dữ liệu có thể có split item không trùng resource ID của product chính.
- Một ACK cluster dùng chung nhiều namespace có thể tiêu thụ node ECS, EBS/disks, ALB, traffic, log; tag trên cluster **không tự tạo cost per namespace**.
- Phí support, các khoản điều chỉnh và một số mô hình cam kết không luôn gắn trực tiếp tới một instance.

Vì vậy cần kiểm tra **Supported cloud services**, độ hạt billing và liệu từng dòng có split item/instance/tag hay không trước khi hứa hẹn "100% chi phí theo tag".

### 5.3. Cost Allocation Tags phải được bật

Trong **Expenses and Costs**, cơ chế **Cost Allocation Tags** cho phép chỉ định những tag keys nào được ghi/hiển thị cho các báo cáo chi phí.

Quy trình:

1. Gắn tag vào tài nguyên trong console dịch vụ, Tag console hoặc tự động bằng IaC/API.
2. Mở **Expenses and Costs → Cost Allocation → Cost Allocation Tags** hoặc đường dẫn tương đương tùy phiên bản console.
3. Kích hoạt chức năng nếu tài khoản chưa dùng.
4. Chọn và **Enable** các key như `project`, `environment`, `cost-center`.
5. Kiểm tra sau khoảng thời gian đồng bộ; tags mới có thể cần thời gian xuất hiện trong danh sách.
6. Xem các dữ liệu phát sinh sau thời điểm enable tại Cost Analysis và Split Bills.

**Giới hạn về lịch sử và thời gian:**

- Một key đã gắn lên resource nhưng **chưa được enable** không mặc nhiên hiển thị trong các báo cáo cost allocation.
- Khi enable từ hôm nay, các hóa đơn **đã phát hành trước ngày enable không tự được gán lại** dựa vào tag đó. Việc gắn tag sau thời điểm tiêu thụ cũng không làm thay đổi các bill lịch sử.
- Theo tài liệu Alibaba Cloud, một số giá trị có thể hiển thị từ **T+1**, dữ liệu liên quan split-type products có thể trễ lâu hơn.
- Khi báo cáo của nhóm tài chính cần điều chỉnh lịch sử, phải lưu bảng allocation điều chỉnh riêng có người phê duyệt; không sửa báo cáo gốc để tạo ấn tượng dữ liệu đã tồn tại.

Nguồn chính thức: [Cost allocation tags](https://www.alibabacloud.com/help/en/user-center/cost-label).

### 5.4. Gắn tag trong IaC và pipeline

Một module Terraform có thể chuẩn hóa dữ liệu tag, sau đó truyền vào trường `tags` của từng loại resource **có hỗ trợ**:

~~~hcl
locals {
  cost_tags = {
    project     = "shop"
    environment = "prod"
    cost-center = "CC100"
    owner       = "team-shop"
    allocation  = "direct"
    managed-by  = "terraform"
  }
}

# Pseudocode: gán local.cost_tags vào tags của resource hỗ trợ.
# Nếu resource hỗ trợ resource_group_id, gán đúng nhóm từ input.
# Phải xem schema của aliyun/alicloud provider và loại resource đang dùng.
~~~

Một gate trong CI/CD:

~~~text
IF resource hỗ trợ tag AND thiếu project/owner/environment:
    BLOCK provisioning hoặc tạo ngoại lệ có thời hạn
IF environment=prod AND cost-center không hợp lệ:
    REQUIRE finance approval
IF allocation=shared:
    REQUIRE shared-cost owner và quy tắc phân bổ
AFTER deployment:
    VERIFY account, Resource Group, tag và resource ID thực
~~~

Không chặn toàn bộ pipeline nếu một sản phẩm **không hỗ trợ tag**; thay bằng phương pháp allocation khác và ghi nhận ngoại lệ trong inventory.

## 6. Nguồn dữ liệu: Bills, Split Bills và Cost Analysis

### 6.1. Đừng nhầm các loại báo cáo

| Báo cáo/công cụ | Chức năng | Điều cần nhớ |
| --- | --- | --- |
| **Bill Details** | Dòng phí theo billing cycle, account, product, item | Độ hạt khác nhau giữa các sản phẩm |
| **Split Bill Details** | Phân rã về bucket, EIP, domain, snapshot, Resource Group hoặc split item hỗ trợ | Phục vụ phân bổ nội bộ; không thay chứng từ thanh toán |
| **Cost Analysis** | Phân tích xu hướng theo account, product, Resource Group, tag, financial unit, region... | Chọn đúng cùng cost type và thời kỳ |
| **Cost Details / Amortized Cost** | Phân bổ phí subscription, plans, savings về thời kỳ hoặc resource | Phụ thuộc phiên bản billing và mức hỗ trợ |
| **Financial Units / Cost Center** | Nhóm chi phí theo đơn vị nội bộ với rules và shared allocation | Cần xem thứ tự ưu tiên và độ trễ |
| **Budget Management** | Ngân sách và cảnh báo actual/forecast | Cảnh báo không phải hard spending cap |

Theo tài liệu Alibaba Cloud, **Split Bills** có thể tách OSS theo bucket, CDN theo domain, snapshot theo ECS instance hoặc các split item khác khi sản phẩm hỗ trợ. Ví dụ một dòng phí OSS ở Bill Details có thể tính theo region, nhưng dòng Split Bills chứa bucket/split item. Cần lấy đúng dữ liệu nguồn cho bài toán.

### 6.2. Pipeline dữ liệu chi phí

~~~mermaid
flowchart LR
    I["Resource inventory<br/>account / group / tag"] --> B["Bill Details<br/>nguồn chi phí"]
    B --> S["Split Bills<br/>chia tới item hỗ trợ"]
    I --> S
    S --> M["Mapping owner/project/cost-center"]
    M --> F["Financial Units<br/>direct/shared rules"]
    F --> O["Showback/Chargeback"]
    O --> Q["Budget + cost review"]
    B --> R["Finance reconciliation"]
    F -. "Kiểm tra tổng tiền" .-> R
~~~

### 6.3. Khóa dữ liệu để đối soát

Một bản ghi chi phí nên giữ:

~~~text
billing_period / usage_start / usage_end
resource_owner_account_id
billing_account_id
product / billing_item
region / zone
instance_id / split_item_id
resource_group_id
resource_tag_snapshot
pricing_model
cost_type
amount / discount / payable_amount
currency
source_bill_line_id
allocation_rule_version
allocation_method
~~~

Đây là schema quản trị minh họa, **không phải danh sách field nguyên văn** của API Alibaba Cloud. Nên dùng khóa gồm account ID, bill line, product, period và instance/split item ID để tránh trùng khi hợp nhất đa tài khoản. Tên ECS hoặc bucket có thể bị đổi; tên hiển thị không đủ làm khóa duy nhất.

### 6.4. Độ trễ và kỳ chốt

- Dữ liệu cost allocation tags/bill có thể cần một ngày hoặc hơn để đồng bộ.
- Khi chỉnh **Financial Unit rules** hoặc chuyển resource, cost view có thể trễ khoảng **48 giờ**; split-type products như OSS và snapshot có thể trễ **72 giờ**.
- **Split Bills** và chi tiết bill tháng có lịch chốt riêng; dữ liệu trong tháng là tạm tính.
- Một số tính năng **Cost Details (New)** được triển khai theo giai đoạn và không nhất thiết có đủ lịch sử trước khi nâng phiên bản.

Không dùng số hôm nay để kết luận tài nguyên không có chi phí, hoặc dùng bản tạm tính làm chứng từ chốt sổ. Đối chiếu mốc thời gian trong tài liệu đang áp dụng và múi giờ của bill.

## 7. Financial Units / Cost Center

### 7.1. Biến metadata kỹ thuật thành cơ cấu tài chính

~~~text
Company
├── Retail
│   └── CC100 Shop
│       ├── Production
│       └── Development
├── Education
│   └── CC200 Learning
│       ├── Production
│       └── Development
└── Platform
    ├── Shared Networking
    ├── Shared Observability
    └── Unallocated
~~~

**Financial Units** trong Expenses and Costs tập hợp chi phí bằng các rule theo account, product, resource instance, Resource Group, tag và region, giúp mapping sang cost center. Một financial unit **không** làm thay đổi Resource Group, RAM policy, VPC hoặc nơi đặt ECS.

### 7.2. Rule và mức ưu tiên

| Trường hợp | Phương án |
| --- | --- |
| Resource đã được gán thủ công theo quyết định phê duyệt | Dùng **manual assignment** có chủ sở hữu |
| Resource con có quan hệ follow-allocation được hệ thống hỗ trợ | Theo unit của đối tượng nguồn |
| Resource gắn `cost-center=CC100` | Ánh xạ vào CC100 Shop |
| Resource gắn `cost-center=CC200` | Ánh xạ vào CC200 Learning |
| Resource gắn `allocation=shared` | Vào Shared Pool rồi áp shared-cost rules |
| Resource không có metadata/không khớp | Vào Unallocated để xử lý |

Trong tài liệu Alibaba Cloud, precedence tổng quát: **manual assignment > follow-allocation > automatic allocation**. Nếu có nhiều automatic rules cùng khớp, thứ tự financial units trong cây ảnh hưởng kết quả; khi một rule đã áp dụng, các rule tiếp theo có thể không chạy.

**Quan trọng:** khi cùng một rule có điều kiện Resource Group và Tag, hành vi kết hợp có thể là **OR**, không phải AND như nhiều người tưởng. Phải kiểm tra rule logic/preview trên console thay vì suy đoán. Xem [Financial units](https://www.alibabacloud.com/help/en/user-center/cost-center-1).

### 7.3. Thiết lập ở console

1. Mở **Expenses and Costs → Cost → Cost Allocation → Cost Center**.
2. Tạo financial unit theo dự án/đơn vị và nhánh môi trường nếu cần.
3. Tạo rule từ account, Resource Group, tags hoặc product có dữ liệu trong bill.
4. Dùng **Preview** nếu version console hỗ trợ; kiểm tra resource khớp nhiều rule.
5. Duyệt **manual assignment**, follow-allocation, automatic priority.
6. Tạo shared cost pool và tỷ lệ phân bổ đã được owner/Finance duyệt.
7. Kiểm tra bảng **All Resources / Unallocated**.
8. Chờ cập nhật dữ liệu, đối chiếu lại Split Bills và nguồn bill gốc.
9. Lưu policy version, ngày hiệu lực và người phê duyệt vào hồ sơ.

### 7.4. Không thay rule âm thầm giữa kỳ

Ví dụ Shop tách thành hai business units từ tháng 12. Nếu sửa tag hoặc cost-center mapping vào giữa kỳ, chi phí trước/sau đổi owner. Cần quyết định **effective billing period**, lưu phiên bản rules và ghi rõ liệu báo cáo nội bộ có điều chỉnh lại quá khứ hay không. Không trộn quy tắc của hai kỳ rồi khẳng định tăng/giảm chi phí do usage.

## 8. Phân loại direct, shared và unallocated costs

| Nhóm | Ví dụ | Quy tắc |
| --- | --- | --- |
| **Direct** | ECS dành riêng cho Shop, RDS dành riêng Learning | Gán 100% cho đúng owner/account/group/tag |
| **Shared Infrastructure** | NAT Gateway, WAF, Bastionhost, SLS platform | Phân bổ theo metric, capacity hoặc tỷ lệ nội bộ |
| **Shared compute** | ACK cluster chung nhiều namespace | CPU/memory usage hoặc request/allocatable theo policy |
| **Commitment/Discount** | Subscription, savings plan, resource plan | Chọn cost basis và chủ thể nhận lợi ích |
| **Unallocated** | Resource chưa tag, bill thiếu split hoặc phí chưa rõ | Giữ ở Unallocated, tìm owner, không tự phân |
| **Corporate charge** | Các khoản support/điều chỉnh không gắn product owner | Chính sách riêng có phê duyệt |

### 8.1. Drivers phân bổ chi phí chia sẻ

| Sản phẩm | Driver có thể dùng | Cảnh báo |
| --- | --- | --- |
| ECS dùng chung | CPU/memory hoặc tỷ lệ tài nguyên dành cho ứng dụng | Không chia chỉ theo số process |
| ACK cluster | CPU/memory requests/usage, node cost, overhead | Một pod nhỏ không ngang một pod lớn |
| OSS dùng chung | GB-month, API requests, data transfer theo bucket/prefix | Split bill có thể ở cấp bucket, không phải từng prefix |
| NAT/egress | Traffic bytes theo ứng dụng hoặc bảng tỷ lệ được duyệt | Không chia đều nếu usage lệch quá lớn |
| ALB/WAF | Requests, traffic, domain hoặc usage unit hỗ trợ | Có phí cố định và overhead |
| SLS | Ingestion GB, retention/GB-day, queries theo project/logstore | Không lấy số server thay ingestion thực |
| Bastionhost | Số asset/đội sử dụng hoặc giữ ở Platform | Không giao hết cho nhóm tạo instance |
| RDS dùng chung | Database/tenant usage hoặc tỷ lệ theo chính sách | Tag trên schema không tự tạo bill RDS theo schema |

Cơ chế nào được chọn phụ thuộc độ tin cậy của metric và chi phí thu thập. Nếu không có usage, có thể chọn **equal split** hoặc fixed share theo quyết định Finance, nhưng phải ghi rõ là phân bổ theo chính sách, không phải đo tiêu thụ thực.

### 8.2. Tránh tính trùng chi phí

Một khoản shared 100 USD được phân bổ 60 USD vào Shop và 40 USD vào Learning **không được còn cộng thêm 100 USD vào Platform** trong tổng cuối cùng. Cần phân biệt:

- Shared Pool **trước phân bổ**: nơi tập hợp khoản phí gốc.
- Allocated Shared Cost **sau phân bổ**: các dòng con theo owner.
- Shared residual: phần chưa phân bổ, chỉ khi không đủ dữ liệu hoặc chính sách giữ lại.

Các dòng phân bổ nên có `source_bill_line_id` và tỷ lệ để kiểm tra tổng các dòng con **bằng** dòng gốc.

## 9. Bài toán tính toán mẫu

Giả sử các khoản tiền USD cùng kỳ, cùng cost basis và hoàn toàn là số **minh họa**, không phải giá thị trường Alibaba Cloud.

| Dòng | Account | Resource Group | project | Product | Cost USD | Loại |
| --- | --- | --- | --- | --- | ---: | --- |
| 1 | shop-prod | rg-shop-compute | shop | ECS | 120 | Direct Shop |
| 2 | shop-prod | rg-shop-data | shop | RDS | 60 | Direct Shop |
| 3 | learning-prod | rg-learning-app | learning | ECS/compute | 90 | Direct Learning |
| 4 | learning-prod | rg-learning-data | learning | OSS | 30 | Direct Learning |
| 5 | shared-services | rg-network-shared | shared | NAT/egress | 50 | Shared |
| 6 | shared-services | rg-observability | shared | SLS | 30 | Shared |
| **Tổng** | | | | | **380** | |

Chi phí trực tiếp: Shop **180 USD**, Learning **120 USD**. Shared Pool: **80 USD**.

Giả sử usage metrics quy ra tỷ lệ Shop 60%, Learning 40%. Công thức:

~~~text
AllocatedShared(team) = SharedPool × Weight(team) / Sum(allWeights)

Shop shared     = 80 × 0.60 = 48 USD
Learning shared = 80 × 0.40 = 32 USD
~~~

Kết quả:

| Financial unit | Direct | Allocated shared | Total |
| --- | ---: | ---: | ---: |
| CC100 Shop | 180 | 48 | **228** |
| CC200 Learning | 120 | 32 | **152** |
| Platform Shared residual | 0 | 0 | **0** |
| **Tổng sau phân bổ** | **300** | **80** | **380** |

**Bất biến quan trọng:** tổng phân bổ **380 USD** bằng tổng chi phí nguồn **380 USD**. Nếu vẫn giữ 80 USD ở Platform rồi cộng thêm vào hai cost centers, báo cáo bị tính trùng.

Nếu có thêm một khoản phí **20 USD** chưa rõ owner, tổng gốc mới là **400 USD**. Khi đó:

~~~text
Shop           = 228
Learning       = 152
Unallocated    = 20
Total          = 400 USD
Unallocated %  = 20/400 = 5%
~~~

Đừng tự phân bổ 20 USD theo 60/40 nếu chưa xác định đó thực sự là shared cost. Đây là khoản cần điều tra, với owner xử lý và thời hạn rõ ràng.
## 10. Cost basis: không trộn các cách tính tiền

### 10.1. Pay-as-you-go, subscription và amortized cost

Khi xuất báo cáo, phải ghi rõ cơ sở chi phí (*cost basis*) thay vì cộng các con số có nhãn giống nhau nhưng định nghĩa khác nhau.

| Loại | Bản chất | Điểm cần chú ý khi phân bổ |
| --- | --- | --- |
| **Pay-as-you-go** | Phí theo lượng sử dụng và billing cycle của sản phẩm | Usage được ghi nhận theo giờ/ngày/tháng tùy dịch vụ; dữ liệu có thể xuất hiện trễ |
| **Subscription** | Trả trước cho thời hạn sử dụng | Tiền trả lúc đặt mua khác chi phí của mỗi tháng sử dụng |
| **Savings plan / resource plan** | Cam kết hoặc gói khấu trừ phí tiêu thụ | Phân bổ phần sử dụng, phần chưa dùng và lợi ích discount theo chính sách |
| **Discount / coupon** | Làm thay đổi số tiền thực phải trả | Không cộng list price và net cost vào cùng tổng |
| **Refund / adjustment** | Khoản điều chỉnh có thể âm hoặc xuất hiện khác kỳ | Giữ dấu và xác minh hóa đơn gốc |
| **Tax và FX** | Thuế và chuyển đổi tiền tệ | Không cộng hai đồng tiền nếu chưa xác định tỷ giá và định nghĩa số liệu |

Ví dụ subscription 1.200 USD trong 12 tháng, nếu tổ chức chọn dàn đều tiền theo tháng thì chi phí tháng tương ứng là **100 USD** trước các điều chỉnh. Không nên báo tháng mua là 1.200 USD rồi so với 100 USD của tháng sau và kết luận tài nguyên đã tối ưu 91,7% nếu đang muốn đo *amortized cost*.

**Cost Details** và **Amortized Cost** hỗ trợ các góc nhìn phân bổ phí theo thời gian hoặc resource đối với loại phí và phiên bản billing được hỗ trợ. Không mặc định mọi resource plans, savings plans và sản phẩm đều được hệ thống phân bổ giống nhau.

### 10.2. Nguyên tắc xử lý commitment và discount

Một resource plan do Platform mua nhưng Shop và Learning cùng sử dụng có thể áp dụng một trong ba phương pháp:

1. **Payer attribution:** phí plan nằm ở đơn vị mua; báo cáo usage riêng cho nhóm tiêu thụ.
2. **Consumer attribution:** phần đã sử dụng phân về đội hưởng lợi; phần chưa sử dụng nằm ở owner commitment.
3. **Amortized allocation:** dàn trải phí cam kết theo thời gian, rồi phân bổ vào usage hoặc capacity theo quy tắc.

Đội Finance phải chọn một cách nhất quán. Nếu gộp **toàn bộ phí mua plan** với **toàn bộ phí on-demand trước khi khấu trừ plan**, có nguy cơ ghi nhận trùng chi phí.

### 10.3. Chốt currency, kỳ và dữ liệu

Một báo cáo nên đi kèm metadata:

~~~text
Billing month: 2026-11 (ví dụ)
Currency: USD
Cost basis: net payable / amortized (chọn một)
Accounts: danh sách account ID được phê duyệt
Source: bill + split bill
Allocation policy: COST-ALLOC-v1
Data snapshot: ngày/giờ xuất sau kỳ chốt
Report owner: FinOps / Finance
~~~

Theo tài liệu Alibaba Cloud, các mốc thời gian billing có thể hiển thị theo **UTC+8**. Nếu hệ thống theo dõi log/application cost dùng timezone khác, cần chuẩn hóa cách định nghĩa billing month trước khi ghép dữ liệu.

## 11. Đối soát hóa đơn và không tính trùng

### 11.1. Ba lớp dữ liệu

1. **Raw bill:** tổng chi phí gốc từ Alibaba Cloud theo account, product, billing period.
2. **Split bill:** phân rã về instance, bucket, domain, split item hoặc Resource Group theo khả năng của từng sản phẩm.
3. **Internal allocation:** quy chi phí trực tiếp cho một owner hoặc chia một dòng phí nguồn thành các dòng con theo nhiều owner.

Mỗi lớp có thể có số dòng khác nhau. Tuy vậy, trong cùng phạm vi, tiền tệ và cost basis, báo cáo phải có phép đối soát hợp lệ.

~~~text
RawBillTotal
    = DirectCost + SharedPool + Unallocated + CorporateCost

AfterAllocationTotal
    = Sum(FinancialUnitCost)
    + RemainingUnallocated
    + RemainingCentralCost

ASSERT AfterAllocationTotal ` RawBillTotal
~~~

Với dòng chi phí shared, cần lưu `source_bill_line_id`. Tổng các dòng con phải bằng **số tiền** của dòng nguồn. Nếu join với bảng tags có nhiều dòng per resource, không được để một bill line nhân bản rồi bị tính hai lần.

### 11.2. SQL giả lập trên bảng quản trị nội bộ

~~~sql
-- Bảng giả lập; không phải SQL chạy trực tiếp trên console Alibaba Cloud.
SELECT
    billing_month,
    financial_unit,
    currency,
    SUM(allocated_amount) AS total_cost
FROM allocated_bill_lines
GROUP BY billing_month, financial_unit, currency
ORDER BY billing_month, financial_unit;
~~~

Kiểm tra từ từng `source_bill_line_id`:

~~~text
SUM(child.allocated_amount) ` source.amount

Nếu source chưa rõ owner:
  giữ source trong Unallocated
  không xóa dòng khỏi tổng chi phí
~~~

Nếu có refund/adjustment âm, cần giữ đúng dấu. Không tự dùng trị tuyệt đối chỉ để kết quả cộng trừ trông đơn giản hơn.

### 11.3. Nguyên nhân thường gặp khi tổng lệch

| Nguyên nhân | Kiểm tra |
| --- | --- |
| Khác billing month và thời điểm chốt | So kỳ và timestamp của dữ liệu |
| Khác cost basis | So payable, list price, amortized, discount, tax |
| Thiếu member account | So nguồn bill và quyền/quan hệ tài chính |
| Split Bills chưa cập nhật | Kiểm tra status, product granularity, delay |
| Shared allocation trùng | Đối soát theo source bill line ID |
| Resource thiếu owner | Kiểm tra Unallocated thay vì lọc bỏ |
| Cùng resource khớp nhiều rules | Kiểm tra Financial Unit priority và preview |
| Khác currency | Quy đổi theo tỷ giá/đơn vị đã công bố |
| Thay tag/group giữa kỳ | Dùng tag snapshot và allocation rule version |

Đừng dùng dữ liệu Split Bills tạm tính thay cho chứng từ kế toán đã chốt. **Split Bills phục vụ phân bổ nội bộ**; việc thanh toán/đối soát tài chính phải căn cứ loại báo cáo được Alibaba Cloud chỉ định cho mục đích đó.

## 12. Budget, cảnh báo và FinOps

### 12.1. Budget alert không phải hard cap

**Expenses and Costs → Budget Management** giúp tạo ngân sách, theo dõi actual/forecast và gửi cảnh báo. Cảnh báo khi vượt 100% ngân sách **không tự ngừng ECS, RDS hay network usage**. Không thiết kế hành động "vượt budget thì xóa production database" vì có thể gây gián đoạn hoặc mất dữ liệu.

Ví dụ ngân sách Shop **1.000 USD/tháng**:

| Ngưỡng | Hành động |
| --- | --- |
| 50% | Thông báo owner xem xu hướng |
| 80% | Kiểm tra scale, egress, SLS retention, RDS |
| Forecast vượt 100% | Review tối ưu và xin quyết định sớm |
| Actual đạt 100% | Tạo cost incident, tìm nguyên nhân, ưu tiên giải pháp không gián đoạn |

Budget forecast và alert có độ trễ; cần kiểm tra chính sách gửi thông báo và người nhận. Không coi đây là cảnh báo thời gian thực cho mọi giao dịch billing.

### 12.2. Các chỉ số quản trị

- **Tag coverage theo resource:** tỷ lệ tài nguyên đủ tag bắt buộc.
- **Tag coverage theo cost:** tỷ lệ số tiền đến từ resource có metadata hợp lệ. Chỉ số này rất hữu ích nếu vài resource đắt tiền chưa có owner.
- **Allocated coverage:** tỷ lệ tiền được phân về cost center có owner.
- **Unallocated ratio:** phí chưa có owner chia tổng.
- **Shared cost ratio:** tỷ lệ hạ tầng dùng chung trước phân bổ.
- **Budget variance:** actual/forecast so với hạn mức.
- **Unit cost:** chi phí trên mỗi đơn hàng, request, học viên hoạt động hoặc một đơn vị workload.

Ví dụ chỉ số nội bộ của ứng dụng Java Shop:

~~~text
cost_per_1000_orders =
    allocated_shop_cost_usd / successful_orders * 1000
~~~

Nếu Shop tăng 20% tổng chi phí nhưng phục vụ tăng 50% đơn hàng thành công, chi phí mỗi đơn hàng có thể giảm. Vì vậy tối ưu nên xem hiệu quả cùng với độ tin cậy và trải nghiệm khách hàng, không chỉ giảm hóa đơn tuyệt đối.

### 12.3. Chu kỳ quản trị

- **Hằng ngày/tuần:** xem anomaly alerts, phí egress bất thường, resource không có owner, service có tag sai.
- **Hằng tháng:** chốt cost basis, chia shared cost, đối soát tài chính, gửi showback và giải trình chênh lệch ngân sách.
- **Hằng quý:** cập nhật cấu trúc account/Resource Group/tag, đánh giá commitment, kiểm toán quyền xem bill và hiệu quả các chính sách.

## 13. Quyền và thay đổi dữ liệu tài chính

| Chủ thể | Quyền phù hợp |
| --- | --- |
| FinOps/Finance | Xem báo cáo billing được phép, quản financial units và rule, phê duyệt chính sách |
| Platform team | Quản Resource Group, tag governance, thu thập inventory, xem technical cost |
| Product owner | Xem phân bổ của dự án và budget; không nhất thiết xem tất cả account |
| IaC/CI/CD role | Gắn tags/Resource Group khi provisioning trong phạm vi giới hạn |
| Security/Audit | Xem dấu vết thay đổi tag/rule/account và quyền truy cập |
| Analyst | Đọc báo cáo hoặc export đã kiểm soát, không cần quyền sửa resource |

**RAM policy theo Resource Group của ECS không đồng nghĩa có quyền xem billing nhiều account.** Dữ liệu hóa đơn và tài khoản thành viên chịu cơ chế cấp quyền riêng của Expenses and Costs/enterprise finance. Kiểm tra thực tế role của người xem.

Các tag `owner`, `project`, `cost-center` không chỉ là nhãn kỹ thuật: sửa chúng có thể chuyển trách nhiệm chargeback. Hãy lưu change ID, người duyệt, ngày hiệu lực, giá trị trước/sau và lý do. Không cho mọi developer tùy tiện sửa cost-center của production resource.

Ví dụ quy tắc quản trị:

~~~text
Policy: COST-ALLOC-v1
Allowed project: shop, learning, platform, sandbox
Allowed environment: dev, staging, prod
Allowed cost-center: CC100, CC200, CC900
Default shared center: CC900
Unallocated bucket: CC000 (theo dõi, không phải owner thật)
Owner: FinOps
Effective date: 2026-12-01 (minh họa)
Exceptions: cần ticket, owner và thời hạn xử lý
~~~

Cần xác minh khả năng tag-based authorization của **từng** Alibaba Cloud service/action. Tag không thay thế nguyên tắc quyền tối thiểu và không phải tất cả API đều hỗ trợ điều kiện tag.
## 14. Chẩn đoán lỗi phân bổ chi phí

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Resource có tag nhưng Cost Analysis không hiện tag | Chưa bật Cost Allocation Tag key, chưa đồng bộ hoặc sản phẩm không hỗ trợ | Kiểm tra key enabled, ngày gắn tag và loại bill |
| Hóa đơn tháng trước thiếu tag vừa được bật | Enable Cost Allocation Tags không hồi tố cho bill đã phát hành | Lập adjustment nội bộ có bằng chứng, không tự sửa bill gốc |
| Resource Group không xuất hiện trong Bill Details mới | Trường này được chuyển cách trình bày trong phiên bản billing mới | Tra **Split Bills** và bộ lọc Resource Group |
| OSS bucket chưa có phí riêng | Bill gốc có thể theo region; split-type dữ liệu hiển thị trễ | Kiểm tra Split Item ID, báo cáo Split Bills và thời điểm cập nhật |
| Financial unit không nhận resource | Sai tag, priority/rule, account chưa có bill hoặc dữ liệu chưa làm mới | Preview, Resource List, Unallocated, thời gian cập nhật 48–72 giờ |
| Một resource khớp hai rules nhưng vào một center | Mức ưu tiên hoặc điều kiện rule khác suy đoán | Xem manual/follow/automatic và thứ tự financial units |
| Cost Analysis thấp hơn tổng bill | Bỏ shared/Unallocated, member account hoặc khác cost type | So scope, account IDs, source bill lines và cost basis |
| Tổng showback cao hơn bill | Nhân đôi dòng khi join tags hoặc phân bổ shared nhưng vẫn cộng gốc | Đối soát theo source_bill_line_id |
| Chi phí ACK theo project không khớp chi phí ECS worker | Cloud billing theo node/resource; Kubernetes metrics theo pod/namespace | Dùng rule chia cluster cost và kiểm tra overhead |
| Chi phí prod biến mất khi đổi alias account | Báo cáo dùng alias thay ID ổn định | Dùng account ID, product, instance/split item IDs |
| Resource nhóm đã chuyển nhưng bill cũ giữ owner trước | Dữ liệu lịch sử phản ánh thời điểm tính phí | Dùng ngày hiệu lực/tag snapshot, không giả định sửa quá khứ |
| Subscription gây đỉnh chi phí dù usage ổn định | Báo theo tiền mua thay vì amortized | Thống nhất cost basis và cách trình bày |
| Phí không có owner vẫn phát sinh | Tài nguyên cũ, tạo tay hoặc dòng không hỗ trợ tag | Đưa vào Unallocated, gắn owner/tạo quy tắc có phê duyệt |
| Budget cảnh báo muộn | Thời gian ghi bill và lịch cập nhật alert | Dùng thêm usage/resource metrics cho cảnh báo vận hành |

### 14.1. Trình tự điều tra một khoản phí bất thường

1. Xác định **billing month, account, product, currency và cost type** chính xác.
2. So Bill Details của các kỳ hoặc các ngày tương đương; xem thay đổi đến từ **usage, giá, discount, order hay adjustment**.
3. Nếu phí có instance/split item, tìm tài nguyên thực và xem Resource Group/tag/owner.
4. Kiểm tra deployment, scale, data retention, backup, mạng và log tương ứng.
5. Nếu phí là shared, xem rule phân bổ đã thay đổi hay usage driver thực sự tăng.
6. Kiểm tra các account thành viên có bị thiếu trong scope không.
7. Lập cost incident với người chịu trách nhiệm, tác động, biện pháp giảm chi phí và bằng chứng số liệu.

Không tự xóa production resource để "sửa hóa đơn" khi chưa xác định tác động nghiệp vụ, dữ liệu và phương án phục hồi.

## 15. Bài thực hành: phân bổ Shop, Learning và Shared Pool

### 15.1. Mục tiêu

Bài lab có thể thực hiện **chỉ với dữ liệu giả định**, không cần tạo ECS/RDS có tính phí thật. Nếu có sandbox Alibaba Cloud, chỉ thao tác trong account và phạm vi đã được cấp quyền, dọn tài nguyên sau lab.

Đầu vào: sáu dòng bill ở mục 9, tổng 380 USD; direct cost Shop 180 USD, Learning 120 USD, shared cost 80 USD.

Yêu cầu:

- Vẽ cấu trúc account → Resource Group → tags.
- Đề xuất taxonomy dùng cho cả Shop và Learning.
- Thử các bước xem/bật Cost Allocation Tags.
- Thiết kế hai Financial Units và một Shared Pool.
- Dùng tỷ lệ chia 60/40 cho 80 USD shared.
- Đối soát tổng không thay đổi.
- Thử thêm một khoản 20 USD chưa rõ owner và tính unallocated ratio.

### 15.2. Từng bước

1. **Lập bản đồ tài khoản:** ghi `shop-prod`, `learning-prod` và `shared-services`. Nếu chỉ có một account, tạo sơ đồ một account với ba Resource Groups mà không giả vờ có ba account thật.
2. **Lập bảng tag:** các keys `project`, `environment`, `cost-center`, `owner`, `allocation`; giá trị được phép và owner quản lý.
3. **Gán resource:** nếu dùng console, tạo Resource Groups/test resources được hỗ trợ, gắn tags và xác minh inventory.
4. **Enable Cost Allocation Tags:** chọn các keys cần dùng trong Expenses and Costs; ghi ngày enable và nhắc lại rằng bill quá khứ không đổi.
5. **Xem bill:** tại Cost Analysis/Split Bills, chọn kỳ, account scope, cost type và currency; chú ý sự khác nhau giữa instance và split item.
6. **Tạo financial units:** CC100 Shop, CC200 Learning, Platform Shared; tạo rules dựa account, Resource Group, tags và kiểm tra preview/precedence.
7. **Tính toán trực tiếp:** Shop 120 + 60 = 180; Learning 90 + 30 = 120; Shared 50 + 30 = 80.
8. **Phân bổ Shared:** Shop 80 × 0,60 = 48; Learning 80 × 0,40 = 32.
9. **Đối soát:** Shop 228 + Learning 152 = 380, bằng tổng bill nguồn.
10. **Kiểm tra ngoại lệ:** thêm 20 USD Unallocated, tổng thành 400 USD; tỷ lệ chưa phân bổ 5%.
11. **Budget/alert:** lập ngưỡng cảnh báo thử nghiệm theo Financial Unit, ghi rõ alert không tự giới hạn phí.
12. **Báo cáo:** lưu bản dữ liệu đầu vào, version rule, bảng sau phân bổ, công thức và người phê duyệt.

### 15.3. Thử tình huống lỗi an toàn

Đổi tag `project=shop` thành `project=Shop` trên một resource sandbox. Sau đó chạy lại preview để quan sát khác biệt do chữ hoa/chữ thường hoặc rule định nghĩa chặt. Phục hồi giá trị chuẩn và bổ sung guardrail.

Thử gán một resource có cả tag `cost-center=CC100` và Resource Group của một project khác; kiểm tra xem Financial Unit rule dùng **OR** hay logic ưu tiên nào, thay vì suy đoán. Không thực hiện với tài nguyên production có nghĩa vụ chargeback.

Cuối cùng, cố tình cộng thêm 80 USD Shared Pool gốc vào hai nhóm đã phân bổ. Khi tổng thành 460 USD thay vì 380 USD, xác nhận đây là **double counting**, sau đó sửa bằng cách chỉ giữ số dư Shared Pool chưa phân bổ.

### 15.4. Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng |
| --- | --- |
| Phạm vi tài khoản rõ | Account mapping và owner |
| Resource Group đúng | Inventory resource theo group |
| Tag taxonomy thống nhất | Keys/values được duyệt |
| Key cho cost allocation enabled | Trạng thái enable và ngày hiệu lực |
| Financial unit rule có giải thích | Preview, ưu tiên manual/follow/auto, rule version |
| Shared cost có căn cứ | Weight 60/40 và phép tính 48/32 |
| Đối soát tổng PASS | 228 + 152 = 380 USD |
| Có Unallocated riêng | 20/400 = 5% khi thêm dữ liệu thử |
| Đồng nhất báo cáo | Billing month/currency/cost type/owner |
| Không tác động production | Không đổi bill hoặc tài nguyên thật trái quyền |

## 16. Checklist triển khai trong doanh nghiệp

- [ ] Đã chọn **showback** hay **chargeback** và người ký duyệt.
- [ ] Có inventory account, owner và quan hệ Resource Directory / financial management.
- [ ] Các Resource Groups được tổ chức theo trách nhiệm và lifecycle.
- [ ] Tags sử dụng keys/values đã chuẩn hóa, có bộ từ điển, ngày hiệu lực.
- [ ] Những tag dùng để phân bổ đã **Enable** trong Expenses and Costs.
- [ ] Không coi việc bật tags là có thể sửa bill lịch sử.
- [ ] Đã kiểm tra khả năng tagging/split theo từng sản phẩm và billing granularity.
- [ ] Có danh sách rõ direct/shared/unallocated/corporate costs.
- [ ] Financial Units có precedence, preview, rule version và owner.
- [ ] Shared cost được phân bổ theo metric/capacity hoặc tỷ lệ đã phê duyệt.
- [ ] Không double-count shared cost, discount, resource plan hoặc refund.
- [ ] Cost basis, kỳ, currency và dữ liệu đã chốt được ghi rõ.
- [ ] Tổng sau phân bổ khớp nguồn, dòng chưa có owner không bị xóa.
- [ ] Budget/anomaly alerts có người nhận và runbook, không được coi là hard cap.
- [ ] Quyền đọc bill và sửa tag/cost-center được giới hạn đúng vai trò.
- [ ] Báo cáo tháng có timestamp, rule version và dấu vết audit.
- [ ] Có quy trình xử lý tài nguyên thiếu tag, không có owner hoặc chi phí bất thường.

## 17. Câu hỏi tự kiểm tra

1. Account, Resource Group và tag khác nhau ở cấp quản trị và mục đích nào?
2. Một Resource Group tạo trong `shop-prod` có tự dùng được trong `learning-prod` không? Vì sao?
3. Một ECS có thể đồng thời có tags `project=shop`, `environment=prod` và `cost-center=CC100` không?
4. Vì sao tài nguyên đã gắn tag nhưng Cost Analysis có thể chưa xuất hiện tag?
5. Nếu hôm nay mới enable Cost Allocation Tag, bill tháng trước có được tự gán nhãn lại không?
6. Vì sao dữ liệu Resource Group có thể xem ở Split Bills thay vì Bill Details mới?
7. Khi chi phí ACK cluster dùng chung nhiều namespace, vì sao cần usage driver thay vì dựa vào một tag cluster?
8. Shared cost 80 USD với tỷ lệ Shop 60%, Learning 40% phân bổ được bao nhiêu?
9. Vì sao không được cộng Shared Pool gốc vào tổng sau khi đã phân hết 80 USD?
10. Manual assignment, follow-allocation và automatic rule có ưu tiên như thế nào?
11. Lấy tên ECS làm khóa chính cho bill line có rủi ro gì?
12. Tại sao payable amount và amortized cost không nên gộp mà thiếu giải thích?
13. Thêm 20 USD chưa có owner làm tổng thành 400 USD: unallocated ratio là bao nhiêu?
14. Budget alert đạt 100% có tự động ngắt chi phí phát sinh hay không?
15. Khi Financial Unit rule đổi giữa tháng, tại sao phải giữ ngày hiệu lực và rule version?
16. Chi phí Shop tăng 20% nhưng số đơn hàng thành công tăng 50% có chắc là hiệu quả tệ hơn không?

**Gợi ý:** (1) Account tách trách nhiệm cấp tài khoản; group phân nhóm resource bên trong account; tag hỗ trợ nhiều chiều. (2) Không, group thuộc một account. (3) Có. (4) Tag key chưa được enable, đồng bộ trễ hoặc loại bill chưa hỗ trợ. (5) Không. (6) Khác biệt new/legacy billing console. (7) Bill theo tài nguyên cloud, namespace theo Kubernetes; cần đo CPU/memory/traffic hoặc fixed rule. (8) 48 và 32 USD. (9) Sẽ tính trùng. (10) Manual thường ưu tiên hơn follow rồi automatic theo tài liệu. (11) Tên có thể đổi/trùng. (12) Cost basis khác nhau. (13) 5%. (14) Không. (15) Để tái lập và kiểm toán chargeback. (16) Không; cần xem unit cost.

## 18. Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để kiểm chứng khả năng và thuật ngữ Alibaba Cloud. **Expenses and Costs** đang tồn tại các giao diện **new/legacy** và được nâng cấp theo giai đoạn trong năm 2026; kiểm tra console/edition thực tế trước khi áp dụng cho kỳ tài chính.

1. [Resource Management — Comparing Resource Directory, Resource Group, and tags](https://www.alibabacloud.com/help/en/resource-management/product-overview/differences-and-relationships-among-the-resource-directory-resource-group-and-tag-services) — ranh giới quản trị.
2. [Resource Management — Best practices for designing resource groups](https://www.alibabacloud.com/help/en/resource-management/resource-group/use-cases/best-practices-for-designing-resource-groups) — ownership và nhóm tài nguyên.
3. [Resource Management — Use tags to manage cost allocation](https://www.alibabacloud.com/help/en/resource-management/tag/use-cases/use-tags-to-allocate-costs) — tagging và Cost Analysis.
4. [Expenses and Costs — Cost allocation tags](https://www.alibabacloud.com/help/en/user-center/cost-label) — enable và thời gian hiệu lực.
5. [Expenses and Costs — Financial units](https://www.alibabacloud.com/help/en/user-center/cost-center-1) — Cost Center, rule priority, shared allocation.
6. [Expenses and Costs — Split bill details](https://www.alibabacloud.com/help/en/user-center/splitting-bill) — bucket, domain, snapshots và split item.
7. [Expenses and Costs — Cost Analysis](https://www.alibabacloud.com/help/en/user-center/cost-analysis/) — lọc theo account, group, tag.
8. [Expenses and Costs — View and analyze bills](https://www.alibabacloud.com/help/en/user-center/bill-view) — billing period, bill types và cột Resource Group.
9. [Expenses and Costs — Cost Details](https://www.alibabacloud.com/help/en/user-center/cost-breakdown) — các loại chi phí và amortization.
10. [Expenses and Costs — Amortized cost](https://www.alibabacloud.com/help/en/user-center/amortized-cost) — chi phí theo thời gian.
11. [Expenses and Costs — Budget management](https://www.alibabacloud.com/help/en/user-center/how-to-manage-a-budget) — budget và cảnh báo actual/forecast.
12. [Expenses and Costs — Cost alerts](https://www.alibabacloud.com/help/en/user-center/cost-alert) — high spending, anomaly và các cảnh báo.
13. [Expenses and Costs — Cost allocation use cases](https://www.alibabacloud.com/help/en/user-center/revenue-management/) — chi phí chung và plans.
14. [Expenses and Costs — Console upgrade](https://www.alibabacloud.com/help/en/user-center/product-overview/announcement-cost-and-cost-new-version-of-console-grayscale-upgrade) — sự khác biệt giữa new/legacy console.
