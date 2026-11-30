# Resource Group, tag và quy ước phân loại tài nguyên trên Alibaba Cloud

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Phân biệt **Resource Directory**, **Resource Group** và **tag** trong quản trị tài nguyên Alibaba Cloud.
2. Thiết kế nhóm tài nguyên, tên và bộ tag cho ứng dụng nhiều môi trường, có cả tài nguyên dùng chung.
3. Mô tả quy trình tạo nhóm, gắn tag, tra cứu, chuyển nhóm và kiểm tra quyền RAM.
4. Sử dụng phân loại tài nguyên để giám sát, phân bổ chi phí, kiểm tra tuân thủ và quản lý vòng đời.
5. Phát hiện và xử lý trường hợp thiếu tag, nhóm không phù hợp, owner không rõ hoặc dữ liệu chi phí không được phân bổ.

## 1. Vì sao cần quản trị và phân loại tài nguyên?

Một ứng dụng Alibaba Cloud có thể dùng VPC, ECS, OSS, ApsaraDB RDS, ACK, Function Compute và các dịch vụ giám sát. Khi hệ thống có nhiều dự án hoặc môi trường, danh sách tài nguyên nhanh chóng vượt khỏi khả năng theo dõi thủ công. Người vận hành phải trả lời:

- ECS này thuộc dự án nào, đang ở development hay production?
- Ai nhận cảnh báo và xử lý sự cố của bucket, database hoặc hàm?
- Đội phát triển có được phép sửa tài nguyên production không?
- Chi phí của ứng dụng shop, analytics và hạ tầng dùng chung được tính thế nào?
- Tài nguyên nào là thử nghiệm và cần được xem xét thu hồi?
- Khi phát hiện dữ liệu nhạy cảm, đội nào chịu trách nhiệm bảo vệ và khôi phục?

**Resource governance** là tập hợp cách tổ chức, phân quyền, ghi nhận chủ sở hữu và kiểm tra tài nguyên xuyên suốt vòng đời. Alibaba Cloud cung cấp các công cụ giúp biến yêu cầu này thành quy trình có thể vận hành, nhưng doanh nghiệp vẫn cần định nghĩa **quy ước phân loại** của riêng mình.

### 1.1. Ba cơ chế bổ sung cho nhau

| Cơ chế | Quản lý đối tượng nào? | Phạm vi và ý nghĩa | Trường hợp sử dụng |
| --- | --- | --- | --- |
| **Resource Directory** | Các tài khoản Alibaba Cloud | Tổ chức nhiều tài khoản theo cấu trúc doanh nghiệp | Tách tài khoản sản xuất, thử nghiệm hoặc đơn vị kinh doanh |
| **Resource Group** | Các tài nguyên trong **một tài khoản** | Mỗi tài nguyên **có hỗ trợ Resource Group** thuộc đúng **một nhóm** tại một thời điểm | Quản lý ownership, cấp quyền RAM theo nhóm, theo dõi chi phí theo nhóm |
| **Tag** | Metadata dạng **key:value** gắn trên tài nguyên | Một tài nguyên có thể có nhiều tag theo nhiều chiều | Lọc theo project, environment, owner, costcenter, thời hạn sử dụng |

Ví dụ: doanh nghiệp có tài khoản production và sandbox. Trong mỗi tài khoản tạo Resource Group cho dự án. Từng ECS, OSS bucket và RDS gắn tag về project, môi trường, đội vận hành, trung tâm chi phí.

~~~mermaid
flowchart TD
    RD["Resource Directory: tổ chức nhiều tài khoản"]
    RD --> A["Tài khoản production"]
    RD --> B["Tài khoản sandbox"]
    A --> G1["Resource Group: rg-shop-prod"]
    A --> G2["Resource Group: rg-platform-shared"]
    B --> G3["Resource Group: rg-shop-dev"]
    G1 --> ECS["ECS: ứng dụng API"]
    G1 --> RDS["RDS: đơn hàng"]
    G2 --> VPC["VPC: mạng dùng chung"]
    G3 --> TEST["ECS: môi trường thử nghiệm"]
    ECS -. "project=shop, environment=prod" .-> META["Tag metadata"]
    RDS -. "owner=team-commerce" .-> META
    VPC -. "owner=team-platform" .-> META
~~~

Đây là **sơ đồ phân loại**, không phải sơ đồ định tuyến mạng. Resource Group không tự thiết lập bảo mật VPC hoặc kết nối ECS với RDS; các lớp đó vẫn cần cấu hình tương ứng.

## 2. Resource Group: nhóm quản trị chính của tài nguyên

Resource Group tập hợp các loại tài nguyên được hỗ trợ trong cùng tài khoản, kể cả ở nhiều Region. Nhóm có thể giúp tìm tài nguyên, phân quyền RAM và phân tích chi phí. Theo tài liệu Alibaba Cloud, các tài nguyên hỗ trợ grouping có các tính chất cần lưu ý:

1. **Một tài nguyên thuộc một nhóm.** Không thể để cùng một ECS vừa thuộc nhóm shop vừa thuộc nhóm analytics. Các chiều phân loại bổ sung phải được biểu diễn bằng tag.
2. **Chỉ chứa tài nguyên trong một tài khoản.** Resource Group của tài khoản A không chứa tài nguyên của tài khoản B. Resource Directory hỗ trợ quản trị ở cấp nhiều tài khoản.
3. **Có default resource group.** Tài nguyên hỗ trợ nhóm nhưng không được chỉ định nhóm có thể rơi vào nhóm mặc định. Nhóm này không nên là nơi tồn đọng tài nguyên chưa được phân loại.
4. **Không phải mọi dịch vụ hoặc loại tài nguyên đều hỗ trợ giống nhau.** Cần kiểm tra danh mục sản phẩm hỗ trợ và khả năng tạo, chuyển hoặc tìm theo nhóm.
5. **Nhóm không tạo ranh giới mạng.** VPC, security group, OSS policy và cơ chế xác thực vẫn phải cấu hình riêng.

### 2.1. Chọn tiêu chí nhóm

Khi lựa chọn chiều nhóm, hãy trả lời: **“Ai có trách nhiệm chính và ai cần được cấp quyền vận hành?”** Có thể nhóm theo dự án, môi trường, phòng ban hoặc đơn vị sở hữu; điều quan trọng là tránh các định nghĩa chồng lấn.

Ví dụ tổ chức có hai dự án shop và analytics:

| Resource Group | Phạm vi sở hữu | Người quản trị chính | Quy tắc |
| --- | --- | --- | --- |
| **rg-shop-dev** | Workload shop môi trường phát triển | team-commerce | Chỉ cấp quyền phát triển trong dev |
| **rg-shop-prod** | Workload shop production | team-commerce-ops | Quyền thay đổi production được kiểm soát |
| **rg-analytics-prod** | Workload phân tích production | team-data | Phân quyền độc lập với shop |
| **rg-platform-shared** | Mạng, giám sát, bảo mật hoặc thành phần dùng chung | team-platform | Không giao toàn quyền cho một đội ứng dụng |
| **rg-sandbox** | Tài nguyên thử nghiệm có thời hạn | team-platform hoặc đội lab | Phải có owner và ngày rà soát |

Không nên vừa tạo nhóm **rg-shop**, **rg-shop-prod** và **rg-prod** để phân loại cùng một tập tài nguyên theo các chiều cạnh tranh. Nên chọn một logic nhất quán, ví dụ **project + environment**, sau đó diễn đạt các chiều khác bằng tag.

### 2.2. Tài nguyên dùng chung

Một VPC, NAT Gateway hoặc hệ thống logging có thể phục vụ cả shop và analytics. Vì tài nguyên chỉ thuộc một Resource Group:

- Chọn nhóm shared với đội platform là chủ sở hữu vận hành.
- Dùng tag owner và costcenter để xác định đầu mối chịu trách nhiệm.
- Ghi lại các ứng dụng sử dụng tài nguyên trong bảng phụ thuộc hoặc hệ thống quản trị.
- Nếu cần chia chi phí, xây dựng quy tắc tài chính riêng; không gán tài nguyên vào nhóm của dự án có mức sử dụng cao nhất chỉ để đơn giản hóa báo cáo.

**Ownership về vận hành** và **đích phân bổ chi phí** có thể khác nhau. Một đội platform sở hữu hạ tầng mạng không có nghĩa mọi chi phí mạng đều phải hạch toán cho đội đó.

### 2.3. Tác động của việc chuyển nhóm

Alibaba Cloud hỗ trợ chuyển tài nguyên giữa các Resource Group trong cùng tài khoản đối với loại tài nguyên và Region phù hợp. Tài liệu chính thức nêu rằng chuyển nhóm không tự khởi động lại tài nguyên hoặc thay đổi cấu hình mạng, nhưng **quyền RAM được cấp theo Resource Group có thể thay đổi**.

Ví dụ:

1. RAM user của đội dev được cấp quyền vận hành ECS trong **rg-shop-dev**.
2. Người quản trị chuyển ECS sang **rg-shop-prod**.
3. Quyền theo nhóm dev có thể không còn áp dụng với ECS này; quyền theo nhóm prod có thể bắt đầu áp dụng.

Trước chuyển nhóm phải kiểm tra loại tài nguyên được hỗ trợ, tài nguyên liên quan (disk, network interface, IP, snapshot), chính sách RAM, vai trò tự động hóa và báo cáo chi phí. **Chuyển Resource Group không đồng nghĩa chuyển tài khoản, Region, VPC hoặc quyền sở hữu tài khoản.**

## 3. Tag: phân loại theo nhiều chiều

Tag là cặp **key:value** gắn trên một tài nguyên. Một ví dụ:

~~~text
project=shop
environment=prod
owner=team-commerce
costcenter=cc-042
service=checkout-api
managed-by=terraform
data-classification=confidential
~~~

- **project** là key, **shop** là value.
- Một tài nguyên có nhiều key, nhưng mỗi key nên có một ý nghĩa rõ ràng.
- Nên thống nhất chữ thường, cách viết và các giá trị hợp lệ, tránh vừa dùng **prod**, **Prod**, **production**.
- Tag giúp tìm kiếm, phân nhóm và là đầu vào cho một số chính sách/automation; **tag không tự chặn kết nối mạng hoặc tạo ranh giới bảo mật**.
- Không ghi token, AccessKey, mật khẩu, thông tin cá nhân hoặc bí mật nghiệp vụ vào tag.

Alibaba Cloud có **predefined tags** để giúp thống nhất từ điển giá trị. Việc định nghĩa trước không có nghĩa tag tự gắn vào mọi tài nguyên. Hỗ trợ gắn tag, số lượng tag và giới hạn key/value tùy loại sản phẩm; cần tham khảo danh sách dịch vụ hỗ trợ tag khi triển khai.

### 3.1. Bộ tag mẫu cho một tổ chức

Bảng dưới là **quy ước đề xuất**, không phải các key bắt buộc của Alibaba Cloud.

| Key | Giá trị mẫu | Mục đích | Khi nào bắt buộc? |
| --- | --- | --- | --- |
| **project** | shop, analytics, platform | Dự án hay hệ thống nhận lợi ích | Tất cả tài nguyên hỗ trợ |
| **environment** | dev, stg, prod, sandbox, shared | Phân biệt môi trường | Tất cả tài nguyên hỗ trợ |
| **owner** | team-commerce, team-data, team-platform | Đội nhận cảnh báo và chịu trách nhiệm | Tất cả tài nguyên hỗ trợ |
| **costcenter** | cc-010, cc-042, cc-099 | Phân bổ ngân sách | Tài nguyên cần theo dõi chi phí |
| **service** | checkout-api, catalog, event-processor | Phân loại thành phần ứng dụng | Workload của ứng dụng |
| **managed-by** | terraform, ros, console | Phương thức quản lý cấu hình | Khuyến nghị |
| **data-classification** | public, internal, confidential | Mức phân loại dữ liệu | Tài nguyên chứa dữ liệu nghiệp vụ |
| **criticality** | tier1, tier2, tier3 | Mức độ quan trọng để ưu tiên phục hồi | Production |
| **lifecycle** | permanent, temporary | Tài nguyên dài hạn hay thử nghiệm | Khuyến nghị |
| **expires-on** | 2026-12-15 | Ngày phải rà soát/thu hồi | Khi lifecycle=temporary |

Đây là bộ tag vừa đủ để trả lời “của ai, làm gì, ở môi trường nào, tính cho ngân sách nào, giữ đến khi nào”. Không nên đưa mọi thuộc tính dịch vụ thành tag. **Region ID**, **resource ID** và **resource type** đã có trong metadata của nền tảng; chỉ lặp lại nếu công cụ quản trị cần.

Để tránh tag nhanh lỗi thời, dùng **mã đội ổn định** làm owner thay vì họ tên hoặc email cá nhân. Định nghĩa cách bàn giao owner khi tổ chức thay đổi.

### 3.2. Quy ước key và value

| Trường hợp | Không nhất quán | Quy ước chuẩn được chọn |
| --- | --- | --- |
| Môi trường | PROD, production, Live | **environment=prod** |
| Dự án | Eshop, ShopApp, online-shop | **project=shop** |
| Đội vận hành | DevTeam, A-Team, tên cá nhân | **owner=team-commerce** |
| Mã chi phí | Finance, HCM-marketing, CC42 | **costcenter=cc-042** |
| Thời hạn lab | Mô tả tự do trong tên instance | **lifecycle=temporary**, **expires-on=YYYY-MM-DD** |
| Dữ liệu nhạy cảm | Có nơi ghi private, nơi ghi secret | Dùng danh mục chuẩn như **data-classification=confidential** |

Nên chọn key chữ thường, dấu gạch nối (kebab-case), value dạng slug ngắn và danh mục cho phép. Đây là **quy ước nội bộ**, phải kiểm tra các hạn chế ký tự, từ khóa dành riêng và giới hạn theo từng dịch vụ Alibaba Cloud trước khi áp dụng.

### 3.3. Tag tài chính khác tag thông thường

**Cost allocation tag** là key được enable để sử dụng trong các màn hình và dữ liệu phân bổ chi phí của **Expenses and Costs**. Một tag gắn vào ECS có thể giúp tìm ECS ngay nhưng chưa được dùng để chia hóa đơn nếu key đó chưa được bật cho mục đích tài chính.

Cần phân biệt:

1. **Tag đã gắn vào tài nguyên:** metadata phục vụ tìm kiếm/quản trị.
2. **Cost allocation tag đã enable:** key được ghi nhận để lọc/phân bổ chi phí trên báo cáo có hỗ trợ.
3. **Thời điểm dữ liệu tài chính xuất hiện:** tag và dữ liệu hóa đơn có thể cần thời gian đồng bộ; áp dụng cho hóa đơn tạo **sau khi enable**, không phân bổ hồi tố hóa đơn đã phát hành.

Nếu đội tài chính cần báo cáo theo project và costcenter, hãy thống nhất và enable hai key đó **trước** kỳ báo cáo mong muốn.

## 4. Đặt tên Resource Group và tài nguyên

Tag giúp truy vấn có cấu trúc; tên hiển thị giúp con người nhận biết tài nguyên khi đọc console, log và ticket. Không nên dựa vào tên để định danh tuyệt đối vì một số dịch vụ cho phép trùng tên; khi tự động hóa hãy dùng **resource ID**.

### 4.1. Quy ước đặt tên nhóm

Một mẫu dễ áp dụng:

~~~text
rg-{project}-{environment}

Ví dụ:
rg-shop-prod
rg-shop-dev
rg-analytics-prod
rg-platform-shared
rg-sandbox
~~~

Nếu một account có nhiều ứng dụng và cần phân quyền theo cả project lẫn environment, đây là một lựa chọn hợp lý. Nếu doanh nghiệp phân quyền chủ yếu theo đơn vị kinh doanh, có thể chọn chiều khác; phải giữ một nguyên tắc thống nhất và có người phê duyệt thay đổi.

### 4.2. Quy ước tên tài nguyên hiển thị

Mẫu tham khảo:

~~~text
{app}-{env}-{role}-{region-short}-{ordinal}

shop-prod-api-sg-01
shop-prod-worker-sg-02
shop-dev-db-sg-01
platform-prod-logs-sg-01
~~~

Trong đó **sg** là mã ngắn do tổ chức tự quy định, không thay cho Region ID chính thức khi gọi API Alibaba Cloud. Các loại dịch vụ có **quy tắc đặt tên khác nhau**; chẳng hạn tên OSS bucket không thể luôn dùng cùng bộ ký tự/độ dài với tên ECS hoặc tên Resource Group.

Một quy ước tốt cần tên dễ hiểu, từ điển viết tắt, giới hạn ký tự tương thích sản phẩm, không chứa dữ liệu nhạy cảm, và tránh đổi tên liên tục khi đội ngũ thay đổi. Tên chỉ là công cụ hỗ trợ nhận diện; quyền kiểm soát vẫn do RAM và cấu hình dịch vụ quyết định.

### 4.3. Từ điển tag có thể dùng làm hợp đồng triển khai

Ví dụ YAML sau là **đặc tả quy ước nội bộ**, không phải cú pháp mà Alibaba Cloud Resource Management tự động thực thi:

~~~yaml
resource-governance:
  resource-group-pattern: "rg-{project}-{environment}"
  required-tags:
    project: ["shop", "analytics", "platform"]
    environment: ["dev", "stg", "prod", "sandbox", "shared"]
    owner: ["team-commerce", "team-data", "team-platform"]
    costcenter: ["cc-010", "cc-042", "cc-099"]
  conditional-rules:
    - when: "lifecycle=temporary"
      require: "expires-on"
    - when: "stores-business-data"
      require: "data-classification"
  shared-resources:
    group: "rg-platform-shared"
    owner: "team-platform"
~~~

Người quản trị có thể dùng danh mục này khi review tài nguyên hoặc đưa vào hệ thống kiểm tra nội bộ. Phải cập nhật danh sách project, owner và costcenter theo quy trình của tổ chức.

## 5. Ví dụ phân loại kiến trúc ứng dụng bán hàng

Giả sử dự án **shop** có API, RDS lưu đơn hàng, OSS lưu ảnh, Function Compute xử lý sự kiện, cùng một mạng VPC và nền tảng logging dùng chung với dự án analytics.

| Tài nguyên | Resource Group đề xuất | Tag chính | Giải thích |
| --- | --- | --- | --- |
| ECS chạy API shop | **rg-shop-prod** | project=shop, environment=prod, owner=team-commerce | Dịch vụ thuộc shop |
| ApsaraDB RDS shop | **rg-shop-prod** | project=shop, data-classification=confidential | Dữ liệu đơn hàng cần phân loại |
| OSS bucket ảnh shop | **rg-shop-prod** | project=shop, service=product-catalog | Chi phí lưu ảnh gắn dự án |
| Workload ACK shop | **rg-shop-prod**, tùy loại tài nguyên hỗ trợ | project=shop, owner=team-commerce | Kiểm tra phạm vi hỗ trợ Resource Group/tag của từng loại ACK resource |
| Function Compute xử lý ảnh | **rg-shop-prod** nếu loại tài nguyên hỗ trợ | project=shop, service=image-resizer | Hàm phục vụ trực tiếp shop |
| VPC/NAT Gateway dùng chung | **rg-platform-shared** nếu được hỗ trợ | project=platform, environment=shared, owner=team-platform | Phân quyền và trách nhiệm thuộc platform |
| Hệ thống log dùng chung | **rg-platform-shared** nếu được hỗ trợ | project=platform, costcenter=cc-010 | Theo dõi chi phí nền tảng |
| ECS chạy load test | **rg-sandbox** | project=shop, lifecycle=temporary, expires-on=2026-12-15 | Có thời hạn xem xét thu hồi |

**Quan trọng:** Bảng thể hiện quyết định quản trị dự kiến. Không giả định mọi tài nguyên trong ECS/OSS/ACK/Function Compute đều hỗ trợ cùng loại thao tác nhóm và tag. Kiểm tra tài liệu **Services that work with Resource Group** và **Cloud services that support tags** cho sản phẩm/Region trước khi áp dụng.

### 5.1. Quy tắc cho shared resources

Với VPC hoặc hệ thống log dùng chung, phân quyền sửa/xóa cho đội platform; các dự án tiêu thụ chỉ nhận quyền thật sự cần thiết. Chi phí shared có thể:

- Giao cho costcenter của platform nếu được tài chính chấp thuận.
- Phân bổ theo quy tắc cố định, lưu lượng sử dụng hoặc một tiêu chí khác.
- Được tổng hợp bằng **Financial Units/Cost Centers** và rule phù hợp với khả năng nền tảng.

Không cố đặt resource vào hai Resource Group; cũng không gắn một giá trị project không đúng để làm “đẹp” báo cáo. Nếu thông tin người dùng của tài nguyên đa chiều, nên duy trì bản đồ phụ thuộc hoặc dữ liệu phân bổ ở lớp tài chính.

## 6. Quy trình triển khai và vận hành

### Bước 1 – Lập danh mục tài nguyên

Tạo inventory gồm: account, Region, product, resource ID, tên hiển thị, Resource Group, project, environment, owner, costcenter và trạng thái vòng đời. Lọc tài nguyên còn ở default Resource Group hoặc thiếu owner. Xác định các loại tài nguyên không hỗ trợ grouping/tagging để có phương án bổ sung metadata thay thế.

### Bước 2 – Tạo Resource Group

Trong **Resource Management console**, mở chức năng Resource Group, tạo các nhóm theo quy ước và ghi rõ mục đích. Khi tạo mới ECS hoặc tài nguyên khác, chọn Resource Group trong biểu mẫu nếu dịch vụ hỗ trợ; trong API hoặc Infrastructure as Code, dùng tham số resource group tương ứng của sản phẩm (chẳng hạn **ResourceGroupId** khi API hỗ trợ).

### Bước 3 – Tạo và gắn tag

1. Xác nhận key, danh mục giá trị hợp lệ và owner cho từng project.
2. Tạo predefined tags nếu cần danh sách lựa chọn nhất quán.
3. Gắn tag qua console sản phẩm, Tag console, API hoặc công cụ triển khai đối với loại tài nguyên hỗ trợ.
4. Đọc lại tag để kiểm tra đúng key, value và chính tả.
5. Đưa tagging vào template triển khai để tài nguyên mới có đủ metadata từ đầu.

Đừng gán owner hàng loạt khi chưa xác minh chủ sở hữu thật; tag sai có thể làm cảnh báo hoặc chi phí đến nhầm đội.

### Bước 4 – Xử lý tài nguyên hiện có

Đối với tài nguyên chưa phân loại:

1. Xác nhận resource ID, account, owner và các phụ thuộc.
2. Lập đề xuất Resource Group và tag mới.
3. Kiểm tra RAM policy, đặc biệt quyền cấp theo nhóm nguồn/đích.
4. Chuyển nhóm theo đợt nhỏ bằng Resource Group/Resource Search hoặc API phù hợp.
5. Đọc lại trạng thái nhóm, tag, quyền truy cập, tài nguyên liên quan và số liệu chi phí.

Alibaba Cloud có tính năng **Automatic Resource Transfer** theo điều kiện và cơ chế xử lý một số tài nguyên liên quan. Cần kiểm tra phạm vi loại tài nguyên hỗ trợ, điều kiện rule, tác động RAM trước khi bật automation; không giả định mọi disk, network interface, IP hoặc snapshot tự đi cùng ECS.

### Bước 5 – Tra cứu bằng Resource Center

**Resource Center** cung cấp cái nhìn hợp nhất để tìm tài nguyên theo account, Region, sản phẩm, loại tài nguyên, ID, tên hoặc tag tùy phạm vi quyền. Một số bài kiểm tra hữu ích:

- Tìm mọi tài nguyên **project=shop** và so sánh với danh sách mong đợi.
- Tìm nhóm **rg-shop-prod** và đối chiếu các tài nguyên thành viên.
- Lọc **environment=prod** để kiểm tra ownership và dữ liệu nhạy cảm.
- Xác định tài nguyên thiếu tag chuẩn bằng công cụ inventory, detection hoặc bằng đối chiếu bảng xuất ra.
- Kiểm tra từng console sản phẩm nếu tài nguyên không hỗ trợ đầy đủ việc tra cứu ở Resource Center.

Resource Center giúp **tìm và điều hướng** đến tài nguyên; việc xóa hoặc release tài nguyên tính phí thường phải thực hiện ở console/API của dịch vụ tương ứng.

## 7. Resource Group, tag và phân quyền RAM

RAM cho phép cấp quyền ở phạm vi account hoặc Resource Group trong những tình huống được hỗ trợ. Một thiết kế có thể:

| Danh tính/đội | Phạm vi quyền | Nhu cầu |
| --- | --- | --- |
| Developer shop | **rg-shop-dev** | Thay đổi tài nguyên phát triển |
| Đội vận hành shop | **rg-shop-prod** | Vận hành production theo quy trình |
| Team platform | **rg-platform-shared** | Quản trị mạng và hạ tầng chung |
| Đội tài chính | Quyền xem báo cáo chi phí phù hợp | Phân tích theo Resource Group và cost allocation tag |
| CI/CD pipeline | Role/phạm vi được thiết kế riêng | Triển khai ứng dụng mà không cần toàn quyền account |

Các lưu ý khi gắn mô hình phân loại với quyền:

1. **Không phải mọi API/loại tài nguyên hỗ trợ cùng phạm vi group-level.** Cần xác định hành động RAM cụ thể theo dịch vụ.
2. **Service role có hạn chế riêng.** Theo tài liệu Alibaba Cloud, RAM role với trusted entity là một dịch vụ Alibaba Cloud không được cấp quyền bằng cách group-level giống các RAM identity thông thường; cần thiết kế chính sách/condition tương ứng.
3. **Chuyển Resource Group có thể làm đổi quyền.** Kiểm tra cả người bị mất quyền và người có thêm quyền sau chuyển.
4. **Quyền sửa tag cũng nhạy cảm.** Nếu dùng tag-based authorization, một người có khả năng thay tag ngoài kiểm soát có thể tác động đến điều kiện xác thực. Cần giới hạn hành động sửa tag, theo dõi log và policy.
5. **Tag và nhóm không thay thế bảo vệ mạng/dữ liệu.** ECS, VPC, RDS và OSS vẫn cần security group, mạng riêng, bucket/RAM policy, mã hóa và kiểm toán.

**Tình huống:** Người dùng RAM có quyền trên rg-shop-dev đột nhiên không sửa được ECS. Hãy xem ECS vừa bị chuyển sang nhóm khác không, policy có scope gì và pipeline có dùng service role đặc biệt không; không mở quyền account-wide chỉ để xử lý nhanh.

## 8. Phân bổ và kiểm soát chi phí

### 8.1. Báo cáo theo nhóm và theo tag

Resource Group thường phù hợp khi một nhóm có chủ sở hữu và trách nhiệm tài chính rõ ràng. Tag giúp phân tích theo nhiều chiều, chẳng hạn cùng lúc **project** và **costcenter**.

Quy trình quản trị chi phí:

1. Gắn đầy đủ tag **project**, **costcenter** và **owner** cho tài nguyên hỗ trợ.
2. Trong **Expenses and Costs → Cost Allocation → Cost Allocation Tags**, enable các tag key cần dùng; đường dẫn menu có thể khác theo phiên bản console.
3. Chờ dữ liệu đồng bộ và kiểm tra trên Bill details, Split bill details hoặc Cost Analysis phù hợp.
4. Xử lý phần không có tag, không nhận diện được owner hoặc chi phí shared.
5. Đặt budget/cảnh báo theo dự án hoặc financial unit; kiểm tra định kỳ tài nguyên không còn cần thiết.

Theo Alibaba Cloud, tag key chưa enable **không được dùng để phân bổ trong những báo cáo chi phí tương ứng**. Tag vừa enable **không làm các hóa đơn cũ được chia lại**; báo cáo cũng có độ trễ. Điều này phải được phản ánh trong kế hoạch chốt báo cáo tài chính.

### 8.2. Ví dụ phân bổ chi phí shared

Giả sử báo cáo một tháng có các khoản sau (số USD **giả định**, chỉ để thực hành):

| Khoản mục | Chi phí | Phân loại ban đầu |
| --- | ---: | --- |
| Shop production | 460 USD | shop |
| Analytics production | 300 USD | analytics |
| Network/logging dùng chung | 240 USD | platform-shared |
| **Tổng** | **1.000 USD** | Cần phân bổ đủ, không đếm trùng |

Nếu quy tắc tài chính phân bổ chi phí dùng chung cho shop **60%** và analytics **40%** thì:

- Shop nhận thêm **144 USD**, tổng là **604 USD**.
- Analytics nhận thêm **96 USD**, tổng là **396 USD**.
- Tổng vẫn bằng **1.000 USD**.

Để thực hiện ngoài thực tế, có thể dùng **Financial Units/Cost Centers** và rule theo account, nhóm, tag hoặc loại sản phẩm trong phạm vi công cụ hỗ trợ. Phải đối chiếu tài nguyên shared, thời gian ghi nhận và khoản phí sản phẩm không gán tag trực tiếp được.

### 8.3. Tài nguyên tạm và ngăn lãng phí

Gắn **lifecycle=temporary** và **expires-on=YYYY-MM-DD** cho tài nguyên lab. Khi đến hạn, người phụ trách cần:

- Xác nhận có cần gia hạn không và ai chấp thuận.
- Kiểm tra dữ liệu, bản sao lưu, tài nguyên phụ thuộc.
- Thu hồi theo console/API của dịch vụ nếu đã hết nhu cầu.
- Xác minh disk, snapshot, IP, lưu lượng, log retention và các khoản phí liên quan không tiếp tục phát sinh ngoài dự kiến.

Tag có thể giúp tìm tài nguyên hết hạn; **tag không tự động xóa hoặc dừng tài nguyên** nếu không có automation được triển khai rõ ràng.

## 9. Tag Policy, Cloud Config và kiểm tra sai lệch

Một danh mục tag chỉ có giá trị khi được áp dụng ổn định. Alibaba Cloud hỗ trợ **Tag Policy** để chuẩn hóa tag và, trên phạm vi sản phẩm được hỗ trợ, có thể phát hiện vi phạm, tự khắc phục hoặc chặn một số thao tác không hợp lệ trước khi hoàn tất. **Cloud Config** có thể giúp kiểm tra cấu hình và tuân thủ tài nguyên.

### 9.1. Bốn mức quản trị

| Mức | Cách thực hiện | Cần chú ý |
| --- | --- | --- |
| **Hướng dẫn** | Quy chuẩn tên/tag, mẫu IaC, checklist review | Dễ triển khai, vẫn có thể quên tag |
| **Phát hiện** | Resource Center/inventory, Tag Policy hoặc Cloud Config | Kiểm tra đúng loại tài nguyên hỗ trợ và phạm vi |
| **Khắc phục** | Sửa theo ticket hoặc automatic remediation được hỗ trợ | Tránh sửa sai owner và làm thay đổi quyền |
| **Chặn trước** | Pre-event interception của Tag Policy ở nơi hỗ trợ | Cần test pipeline trước vì lệnh tạo tài nguyên có thể bị từ chối |

**Tag inheritance:** Alibaba Cloud hỗ trợ một số tình huống cho tài nguyên **kế thừa tag của Resource Group thông qua Tag Policy**. Không nên coi tag trên nhóm **tự truyền mặc định** sang tất cả tài nguyên. Cần cấu hình policy, scope, key và xác minh kết quả theo loại tài nguyên.

### 9.2. Luật kiểm tra gợi ý

Đoạn sau là **giả mã mô tả quy tắc nội bộ**, không phải câu lệnh CLI/API của Alibaba Cloud:

~~~text
For each resource in supported tagging scope:
    Require project, environment, owner, costcenter.
    Allow environment only in dev, stg, prod, sandbox, shared.
    Require expires-on if lifecycle = temporary.
    Require data-classification if resource stores business data.
    Warn if group = rg-shop-prod and environment != prod.
    Warn if owner is not in current team registry.
    Export violations with resource ID, account, region, owner.
~~~

### 9.3. Chỉ số theo dõi

| Chỉ số | Công thức / cách quan sát | Ý nghĩa |
| --- | --- | --- |
| **Tag coverage** | Tài nguyên có đủ tag / tài nguyên thuộc phạm vi bắt buộc và hỗ trợ tag | Độ bao phủ taxonomy |
| **Default group backlog** | Tài nguyên hỗ trợ grouping đang ở default group | Quy trình tạo tài nguyên bỏ qua phân loại |
| **Valid owner** | Tài nguyên có owner trong danh mục đội đang hoạt động | Chất lượng thông tin trách nhiệm |
| **Group-tag consistency** | Tài nguyên có project/environment phù hợp quy ước nhóm | Phát hiện phân loại mâu thuẫn |
| **Unattributed cost** | Chi phí chưa gán được costcenter / tổng chi phí trong phạm vi | Vấn đề quản trị tài chính |
| **Expired sandbox resources** | Tài nguyên tạm có ngày hết hạn quá khứ nhưng chưa rà soát | Rủi ro tài nguyên bỏ quên |

Không tính tài nguyên **không hỗ trợ tagging** vào mẫu số bắt buộc của tag coverage nếu quy tắc không có khả năng áp dụng; nên ghi ngoại lệ và theo dõi bằng inventory riêng.

## 10. Quản trị tài nguyên theo vòng đời

~~~mermaid
flowchart LR
    A["Yêu cầu tài nguyên"] --> B["Chọn owner, project, costcenter"]
    B --> C["Chọn Resource Group và tag"]
    C --> D["Tạo tài nguyên / IaC"]
    D --> E["Kiểm tra RAM, inventory, chi phí"]
    E --> F{"Còn cần tài nguyên?"}
    F -- "Có" --> G["Rà soát owner, tag và hạn dùng"]
    G --> E
    F -- "Không" --> H["Bàn giao / backup / thu hồi"]
    H --> I["Kiểm tra tài nguyên phụ và hóa đơn"]
~~~

Vòng đời áp dụng cho ECS, OSS, RDS, container và tài nguyên serverless, nhưng cách thu hồi khác nhau:

- **Khởi tạo:** Người yêu cầu cung cấp project, environment, owner, costcenter, mục đích và thời hạn.
- **Triển khai:** Chọn nhóm/tag khi tạo tài nguyên, cấp quyền tối thiểu, xác nhận cấu hình bảo mật và giám sát.
- **Vận hành:** Owner xử lý cảnh báo, sao lưu, chi phí, thay đổi quyền và kiểm tra tính tuân thủ.
- **Thay đổi:** Khi chuyển dự án hoặc owner, cập nhật tag, Resource Group nếu cần, RAM và quy tắc phân bổ.
- **Kết thúc:** Kiểm tra dữ liệu và phụ thuộc trước thu hồi; đối chiếu chi phí phát sinh sau thao tác.

## 11. Bài thực hành: chuẩn hóa tài nguyên cho hai dự án

**Bối cảnh:** Trong một tài khoản thử nghiệm có ECS API shop, RDS thử nghiệm, OSS bucket chứa ảnh, một VPC dùng chung và một ECS load test đã dùng hơn một tháng. Hiện tại RDS ở default resource group, một số resource thiếu owner và tag môi trường được viết lẫn **Prod** với **prod**.

### Phần A – Thiết kế quy ước

Thiết kế:

1. Danh sách Resource Group cho **shop-dev**, **shop-prod**, **analytics-prod** và **shared**.
2. Bảng tag chuẩn có project, environment, owner, costcenter, lifecycle và expires-on.
3. Quy tắc xử lý tài nguyên shared, tài nguyên chứa dữ liệu nhạy cảm và resource không hỗ trợ grouping/tagging.
4. Ma trận quyền RAM: developer được thao tác dev, đội production được quyền riêng, platform vận hành mạng chung.

**Kết quả mong đợi:** Sơ đồ nhóm, danh mục key:value, người chịu trách nhiệm, hai luật kiểm tra sai lệch và một quy tắc phân bổ chi phí dùng chung.

### Phần B – Thao tác trong môi trường lab được phép

1. Tạo Resource Group **rg-shop-dev** và **rg-sandbox**, ghi mô tả.
2. Chọn một ECS thử nghiệm do mình quản lý; kiểm tra chức năng grouping của sản phẩm/Region.
3. Gắn ECS vào nhóm **rg-shop-dev** cùng tag **project=shop**, **environment=dev**, **owner=team-commerce**, **costcenter=cc-042**.
4. Tìm lại ECS bằng Resource Center theo resource ID, Resource Group và tag; ghi kết quả.
5. Đánh giá quyền RAM trước khi thử chuyển ECS sang **rg-sandbox**. Chỉ chuyển khi quyền và tài nguyên lab cho phép; kiểm tra sau chuyển.
6. Mở **Cost Allocation Tags**, xác định các bước enable **project** và **costcenter**. Không cần phát sinh chi phí thực để hoàn thành phần mô tả.
7. Thu hồi đúng những tài nguyên lab được tạo cho bài tập; rà soát tài nguyên liên quan có thể phát sinh phí.

### Phần C – Xử lý sự cố quản trị

| Tình huống | Điều cần điều tra | Kết quả mong đợi |
| --- | --- | --- |
| Group là rg-shop-prod nhưng tag environment=dev | Group hay tag sai? Ai có quyền sửa? | Xác minh owner, nguồn cấu hình và thay đổi được phê duyệt |
| Developer không thao tác được ECS sau chuyển nhóm | Quyền group-level có thay đổi? | Kiểm tra policy, scope và role, không mở quyền account-wide tùy tiện |
| Có tag costcenter nhưng không thấy trong báo cáo | Cost allocation tag đã được enable chưa? | Kiểm tra ngày hiệu lực, độ trễ dữ liệu và loại hóa đơn |
| VPC dùng chung gắn project=shop | Ai thực sự quản trị, chi phí nên chia cho ai? | Đưa về ownership của platform, ghi quy tắc phân bổ |
| Pipeline tạo ECS bị từ chối khi bật Tag Policy | Thiếu key hoặc value nào? | Cập nhật template theo taxonomy, thử lại trên phạm vi được hỗ trợ |

### Tiêu chí đạt

Một bài thực hành đạt yêu cầu nếu có tài liệu phân loại, xác minh được Resource Group/tag trên tài nguyên hỗ trợ, giải thích tác động RAM, biết cách enable cost allocation tag và có quy trình xử lý tài nguyên shared/temporary.

## 12. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Coi Resource Group như tập chứa nhiều nhãn tùy ý | Không thể đặt một tài nguyên vào nhiều nhóm | Chọn một chiều ownership chính và dùng tag bổ sung |
| Dồn production vào default resource group | Thiếu phân chia quyền và owner rõ ràng | Tạo nhóm theo quy ước, kiểm tra và chuyển có kiểm soát |
| Dùng nhiều tên cho cùng một môi trường | Lọc/báo cáo thiếu tài nguyên | Chuẩn hóa value, tạo policy/checklist |
| Cho rằng tag tạo bảo vệ mạng | Lộ quyền hoặc kết nối ngoài mong muốn | Dùng RAM, security group, VPC, policy và mã hóa phù hợp |
| Chuyển nhóm mà không rà soát RAM | Mất quyền hợp lệ hoặc phát sinh quyền ngoài ý muốn | Review quyền trước/sau khi chuyển |
| Nghĩ tag nhóm tự kế thừa vào mọi thành viên | Tài nguyên mới vẫn thiếu tag | Thiết lập Tag Policy hỗ trợ và kiểm chứng |
| Cho rằng gắn tag sẽ chia lại hóa đơn cũ | Báo cáo tài chính thiếu hoặc sai kỳ | Enable cost allocation tag sớm và ghi nhận thời điểm hiệu lực |
| Không quản lý tài nguyên dùng chung | Owner không rõ, chi phí bị gán nhầm | Có group shared và quy tắc phân bổ tài chính |
| Dùng tên thay resource ID trong automation | Có thể thao tác nhầm khi trùng/đổi tên | Dùng ID làm khóa tham chiếu |
| Ghi secret vào tag | Metadata bị lộ ở công cụ vận hành/báo cáo | Dùng cơ chế quản lý secret riêng |
| KPI coverage tính cả sản phẩm không hỗ trợ tag | Kết luận sai về tuân thủ | Phân phạm vi theo loại sản phẩm được hỗ trợ |

## 13. Tự kiểm tra kiến thức

**1. Một ECS của shop vừa ở production vừa thuộc nhóm vận hành team-commerce. Có cần ba Resource Group không?**

Không. Resource Group là nhóm ownership chính; dùng tag để biểu diễn project, môi trường và owner. Một ECS thuộc đúng một Resource Group tại một thời điểm.

**2. Resource Directory giải quyết vấn đề gì mà Resource Group không giải quyết?**

Tổ chức và quản trị **nhiều tài khoản**; Resource Group chỉ chứa tài nguyên trong **một tài khoản**.

**3. Vì sao đổi Resource Group có thể khiến CI/CD hoặc developer không được phép sửa ECS?**

Quyền RAM có thể gắn với phạm vi nhóm. Khi ECS chuyển nhóm, phạm vi quyền nguồn không còn áp dụng như cũ; cần đánh giá service role và chính sách cụ thể.

**4. Vì sao tag costcenter xuất hiện trên ECS nhưng chưa thấy trong Cost Analysis?**

Cần kiểm tra key đã được enable làm cost allocation tag, thời điểm phát hành hóa đơn, độ trễ dữ liệu và phạm vi loại chi phí.

**5. Hai dự án dùng chung NAT Gateway thì phân loại ra sao?**

Tài nguyên thuộc nhóm do platform quản trị nếu được hỗ trợ, gắn owner rõ ràng; dùng quy tắc phân bổ chi phí cho các dự án hưởng lợi.

**6. Có nên đưa mật khẩu hoặc token vào tag để dễ quản trị?**

Không. Tag chỉ lưu metadata quản trị không nhạy cảm; secret cần được quản lý bằng cơ chế bảo mật phù hợp.

**7. Tại sao không thể yêu cầu KPI tag coverage 100% trên toàn bộ tài nguyên mà không lọc loại sản phẩm?**

Vì một số loại tài nguyên không hỗ trợ tagging; cần đo trên phạm vi hỗ trợ và ghi nhận ngoại lệ.

## 14. Thuật ngữ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Resource Directory** | Tổ chức nhiều tài khoản Alibaba Cloud thành cấu trúc doanh nghiệp |
| **Resource Group** | Nhóm logic gom tài nguyên trong một tài khoản để quản trị |
| **Tag** | Cặp key:value giúp phân loại tài nguyên theo nhiều chiều |
| **Predefined tag** | Định nghĩa tag có sẵn để dùng thống nhất |
| **Tag Policy** | Cơ chế áp dụng quy chuẩn, kiểm tra và một số cách thực thi tag theo phạm vi hỗ trợ |
| **Resource Center** | Công cụ xem/tìm kiếm tài nguyên theo account, Region, sản phẩm, ID, tên và tag |
| **RAM** | Resource Access Management, quản lý danh tính và quyền |
| **Cost allocation tag** | Key được bật để sử dụng trong phân bổ chi phí |
| **Financial Unit / Cost Center** | Nhóm hoặc quy tắc gắn chi phí theo nhu cầu tài chính |
| **Taxonomy** | Quy tắc thống nhất về chiều phân loại, tên, key và value |
| **Drift** | Sai lệch giữa cấu hình thực tế và quy ước đã phê duyệt |
| **Least privilege** | Chỉ cấp quyền tối thiểu cần thiết |

## Tài liệu tham khảo chính thức

Các liên kết sau giúp đối chiếu khả năng hỗ trợ, giới hạn và các bước thực hiện khi dịch vụ thay đổi:

1. [What is Resource Group? – Alibaba Cloud](https://www.alibabacloud.com/help/en/resource-management/resource-group/product-overview/resource-group-overview).
2. [Best practices for designing resource groups](https://www.alibabacloud.com/help/en/resource-management/resource-group/use-cases/best-practices-for-designing-resource-groups).
3. [Resource grouping best practices](https://www.alibabacloud.com/help/en/resource-management/resource-group/use-cases/resource-grouping-best-practices).
4. [Comparing Resource Directory, Resource Group, and tags](https://www.alibabacloud.com/help/en/resource-management/product-overview/differences-and-relationships-among-the-resource-directory-resource-group-and-tag-services).
5. [Manually transfer resources between resource groups](https://www.alibabacloud.com/help/en/resource-management/resource-group/user-guide/resource-manual-transfer-group).
6. [Grant resource group-level permissions to a RAM identity](https://www.alibabacloud.com/help/en/resource-management/resource-group/user-guide/add-ram-authorization).
7. [Best practices for tag design](https://www.alibabacloud.com/help/en/resource-management/tag/use-cases/best-practices-for-tag-design).
8. [Categorize resources with tags](https://www.alibabacloud.com/help/en/resource-management/tag/getting-started/bind-custom-tags-to-resources).
9. [Overview of tag policies](https://www.alibabacloud.com/help/en/resource-management/tag/user-guide/overview).
10. [Resource Center overview](https://www.alibabacloud.com/help/en/resource-management/resource-center/product-overview/resource-center-overview).
11. [Cost allocation tags – Expenses and Costs](https://www.alibabacloud.com/help/en/user-center/cost-label).
12. [Cost allocation management – Expenses and Costs](https://www.alibabacloud.com/help/en/user-center/revenue-management/).

**Ghi nhớ:** Resource Group trả lời **“tài nguyên thuộc trách nhiệm quản trị của nhóm nào?”**, tag mô tả **“tài nguyên có những thuộc tính phân loại nào?”**; chỉ khi kết hợp RAM, inventory, kiểm tra tuân thủ và báo cáo chi phí, việc phân loại mới trở thành quy trình quản trị có thể kiểm chứng.
