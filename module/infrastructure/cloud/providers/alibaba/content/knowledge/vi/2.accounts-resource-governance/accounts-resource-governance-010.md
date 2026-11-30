# Thiết kế landing zone và quy trình cấp tài nguyên trên Alibaba Cloud

## 1. Bối cảnh và mục tiêu

Khi mới dùng Alibaba Cloud, nhóm kỹ thuật có thể đăng nhập một tài khoản rồi tạo VPC, ECS, cơ sở dữ liệu và OSS để chạy ứng dụng. Khi số hệ thống tăng, cách làm này gây khó khăn: ai sở hữu tài nguyên, quyền nào có thể xóa dữ liệu production, ai kiểm soát Internet exposure, log được giữ ở đâu, tiền được tính cho phòng ban nào và tài nguyên thử nghiệm được thu hồi khi nào?

**Landing zone** là nền tảng quản trị và kỹ thuật được thiết kế trước khi triển khai hàng loạt workload. Nó kết hợp cấu trúc tài khoản, định danh và quyền, mạng, bảo mật dữ liệu, kiểm toán, giám sát, chi phí và tự động hóa cấp phát. Trên Alibaba Cloud, các thành phần liên quan gồm **Resource Directory, Resource Management, Resource Access Management (RAM), CloudSSO, Control Policy, Cloud Config, ActionTrail, CloudMonitor**, cùng blueprint và Account Factory của **Agentic Cloud Governance Center**.

Bài thuộc chương **Tài khoản và quản trị tài nguyên** của mô-đun **CLOUD_PROVIDERS_ALIBABA**. Đây là nền tảng để sau đó xây dựng và vận hành ứng dụng với VPC, ECS, OSS, RDS, container, serverless và dịch vụ sự kiện trên Alibaba Cloud một cách an toàn, có khả năng mở rộng, giám sát được và kiểm soát chi phí.

Kết thúc bài, người học có thể:

1. Giải thích landing zone và phân biệt nó với một VPC hoặc script tạo server.
2. Thiết kế hệ thống tài khoản production, nonproduction, bảo mật, logging và kết nối mạng dùng chung.
3. Phân biệt Resource Directory, folder, member account, Resource Group, tag, RAM, CloudSSO và Control Policy.
4. Xác định account baseline và guardrail cho tài khoản mới.
5. Thiết kế quy trình từ yêu cầu đến phê duyệt, IaC plan, cấp phát, xác minh, bàn giao và thu hồi.
6. Gắn trách nhiệm, chi phí, mức độ dữ liệu và thời hạn sử dụng vào từng yêu cầu.
7. Phát hiện, giải quyết thay đổi ngoài quy trình và lỗi cấp phát.

## 2. Kiến trúc tham chiếu của landing zone

Landing zone **không phải một tài nguyên độc lập**. Nó là tổ hợp quy định, cấu hình và quy trình có thể tái lập.

| Lớp | Câu hỏi thiết kế | Công cụ Alibaba Cloud |
|---|---|---|
| Tổ chức | Account nào thuộc nhóm nào, ai sở hữu? | Resource Directory, folder, member account, Resource Group |
| Danh tính | Ai được đăng nhập và thực hiện thao tác? | CloudSSO, RAM user/role, STS |
| Ranh giới quyền | Những thao tác nào bị chặn ở cấp tổ chức? | Control Policy, tag policy khi hỗ trợ |
| Mạng | VPC nào kết nối, CIDR và đường Internet ra sao? | VPC, vSwitch, Security Group, CEN, Transit Router, NAT Gateway |
| Bảo mật dữ liệu | Dữ liệu ở region nào, mã hóa và sao lưu thế nào? | KMS, OSS access control, backup, dịch vụ bảo mật phù hợp |
| Quan sát và kiểm toán | Ai thao tác, cấu hình có sai chuẩn không? | ActionTrail, Cloud Config, CloudMonitor, Simple Log Service (SLS) |
| Chi phí và cấp phát | Tài nguyên được duyệt, tạo và thu hồi ra sao? | Cost Analysis, budget, cost allocation tags, IaC, Account Factory |

~~~mermaid
flowchart TB
    GOV["Resource Directory và Control Policy"]
    IAM["CloudSSO, RAM và quyền truy cập"]
    LOG["ActionTrail, Cloud Config, SLS"]
    NET["Thiết kế mạng, kết nối dùng chung"]
    COST["Billing, budget, cost allocation"]
    FACTORY["Account Factory và pipeline IaC"]
    W["Workload accounts: prod, staging, dev"]
    RES["VPC, ECS, RDS, OSS, ACK, Function Compute"]

    GOV --> FACTORY
    IAM --> FACTORY
    NET --> W
    COST --> FACTORY
    LOG --> FACTORY
    FACTORY --> W
    W --> RES
    RES -. "sự kiện và cấu hình" .-> LOG
    RES -. "chi phí sử dụng" .-> COST
~~~

Mục đích của kiến trúc là cho phép nhóm ứng dụng **tự phục vụ trong phạm vi đã quản trị**: họ không phải tạo mọi thiết lập nền từ đầu, nhưng mọi tài nguyên vẫn có owner, giới hạn quyền, mạng, giám sát và dấu vết kiểm toán.

## 3. Thu thập yêu cầu đầu vào

Trước khi chọn số lượng account, phải làm rõ rủi ro và nhu cầu vận hành:

| Nhóm yêu cầu | Câu hỏi cần trả lời | Đầu ra |
|---|---|---|
| Nghiệp vụ | Bao nhiêu sản phẩm, nhóm, cost center? | Cấu trúc tổ chức và quy tắc owner |
| Môi trường | Production cần cô lập tới mức nào? | Quy tắc phân account prod/nonprod |
| Dữ liệu | Có dữ liệu cá nhân, nhạy cảm; phải lưu ở đâu? | Region, mã hóa, retention, backup |
| Tính sẵn sàng | RPO/RTO và downtime chấp nhận được? | Multi-zone, phương án DR |
| Mạng | Có kết nối on-premises, đối tác hoặc VPC khác? | CIDR, CEN/Transit Router, VPN/Express Connect |
| Định danh | Có IdP doanh nghiệp và yêu cầu MFA? | CloudSSO, RAM role, phân nhóm quyền |
| Chi phí | Ngân sách và cách phân bổ hóa đơn ra sao? | Tag, cost allocation, budget, cảnh báo |
| Tuân thủ | Có quy định audit, không mở public, bảo vệ khóa? | Control Policy, Cloud Config, baseline |
| Vận hành | Ai xử lý sự cố, thay đổi và đóng tài nguyên? | RACI, runbook, TTL, workflow |

Các tài liệu đầu ra nên được lưu phiên bản: sơ đồ account, ma trận quyền, quy hoạch mạng/region, danh sách baseline, guardrail, ngân sách và quy trình cấp phát. Khi yêu cầu thay đổi, cả thiết kế và mã cấu hình phải được cập nhật qua review.

## 4. Thiết kế tổ chức nhiều tài khoản

### 4.1. Resource Directory và các cấp quản trị

**Resource Directory (RD)** tổ chức nhiều Alibaba Cloud account theo cây. Một RD có một **management account**, các folder và member account. Management account dùng để quản trị tổ chức; nên hạn chế workload thường nhật trong tài khoản này.

**Folder** chỉ là cấu trúc quản trị để nhóm member và kế thừa chính sách, không phải VPC hoặc tài khoản tính phí. **Member account** là ranh giới cô lập tài nguyên và quyền giữa các workload.

Alibaba Cloud có hai kiểu member:

- **Resource account:** được tạo trong RD để chứa tài nguyên. Root user của loại account này bị vô hiệu hóa, phù hợp với cách cấp account tập trung.
- **Cloud account:** tài khoản Alibaba Cloud hiện có được mời tham gia RD; vẫn có root user. Việc nhận vào tổ chức cần đánh giá quyền, tài nguyên, cấu hình và lịch sử tồn tại.

**Resource Group** dùng quản lý và phân quyền các tài nguyên **bên trong một account**. **Tag** là nhãn key-value gắn trên loại tài nguyên hỗ trợ để phân loại, tìm kiếm và phân bổ chi phí. Hai công cụ này không thay thế được ranh giới cô lập cấp account.

| Đơn vị | Phạm vi | Ví dụ |
|---|---|---|
| Resource Directory | Toàn tổ chức nhiều account | Doanh nghiệp thương mại điện tử |
| Folder | Nhánh tổ chức, kế thừa Control Policy | Applications, Core, Sandbox |
| Member account | Cô lập tài nguyên ở cấp account | shop-prod, shop-nonprod |
| Resource Group | Nhóm resource trong account | rg-shop-api |
| Tag | Thuộc tính của resource được hỗ trợ | application=shop, owner=commerce |

### 4.2. Cấu trúc account đề xuất

Giả sử doanh nghiệp vận hành sản phẩm **shop** và **analytics**, có môi trường sản xuất, staging và sandbox.

~~~mermaid
flowchart TB
    M["Management Account"]
    RD["Resource Directory / Root"]
    CORE["Core"]
    APP["Applications"]
    SAN["Sandbox"]
    LOG["Log Archive account"]
    SEC["Security account"]
    NET["Network account"]
    FIN["Finance account"]
    PROD["shop-prod account"]
    NON["shop-nonprod account"]
    DATA["analytics-prod account"]
    LAB["training-sandbox account"]

    M --> RD
    RD --> CORE
    RD --> APP
    RD --> SAN
    CORE --> LOG
    CORE --> SEC
    CORE --> NET
    CORE --> FIN
    APP --> PROD
    APP --> NON
    APP --> DATA
    SAN --> LAB
~~~

Đây là **mẫu tham khảo**, không phải số account bắt buộc do Alibaba Cloud quy định. Nhóm nhỏ có thể bắt đầu với ít account hơn; doanh nghiệp nhiều hệ thống có thể cần folder theo đơn vị và account theo ứng dụng.

Các nguyên tắc:

1. **Management account** chuyên cho quản trị RD và các tích hợp cấp tổ chức; tài khoản này không nằm trong phạm vi Control Policy áp dụng cho member.
2. **Log archive account** giúp lưu lịch sử thao tác và log tập trung, giảm nguy cơ người vận hành workload sửa/xóa bằng chính quyền của mình.
3. **Security account** quản lý công cụ giám sát/bảo mật được ủy quyền, không tự động có quyền đọc mọi dữ liệu ứng dụng.
4. **Network account** quản lý kết nối và hạ tầng dùng chung khi có nhu cầu tập trung mạng; workload vẫn cần VPC riêng theo kiến trúc.
5. **Production** nên tách khỏi nonproduction khi quyền, dữ liệu và rủi ro gián đoạn khác nhau.
6. **Sandbox** có giới hạn chi phí, dữ liệu và thời gian sử dụng; không dùng làm nơi phát triển production lâu dài.

**Khi nào tách account?** Khi có chủ sở hữu/ngân sách độc lập, chính sách dữ liệu khác, yêu cầu cô lập production, nhu cầu hạn chế tác động lỗi, cấu hình mạng khác hoặc vòng đời thu hồi riêng. Tránh tạo account không kiểm soát vì account mới cũng cần danh tính, audit, baseline, kết nối và người chịu trách nhiệm.

## 5. Danh tính, phân quyền và giới hạn tổ chức

### 5.1. Ba thành phần có vai trò khác nhau

- **CloudSSO:** quản lý danh tính người dùng/nhóm và gán quyền truy cập nhiều account qua **access configuration**; có thể liên kết với hệ thống nhận dạng doanh nghiệp khi được hỗ trợ.
- **RAM:** định nghĩa quyền truy cập (permission policy), user/role và cơ chế ủy quyền trong tài khoản.
- **Control Policy của Resource Directory:** đặt ranh giới quyền ở cấp folder/member; **không tự cấp quyền** cho RAM user hoặc role.

~~~mermaid
flowchart TD
    USER["Người dùng / nhóm"] --> SSO["CloudSSO và IdP"]
    SSO --> ASSIGN["Access configuration được gán vào account"]
    ASSIGN --> RAM["RAM permission cho principal"]
    RAM --> POLICY["Kiểm tra Control Policy áp dụng"]
    POLICY --> DEC{"Được phép?"}
    DEC -->|Có| API["Thao tác với tài nguyên"]
    DEC -->|Không| DENY["Từ chối"]
~~~

Sơ đồ diễn tả các điều kiện cần của kiểm soát truy cập, không phải thứ tự đánh giá nội bộ của mọi API. Một request chỉ thực hiện được khi vừa có quyền thích hợp vừa không bị chặn bởi chính sách tổ chức và các cơ chế kiểm soát khác.

**Giới hạn phải biết:** Control Policy không áp dụng cho root user của member cloud account, các principal thuộc management account hoặc service-linked role trong phạm vi được tài liệu mô tả. Vì vậy cần bảo vệ danh tính đặc quyền, quản trị root riêng, kiểm toán và quy trình phê duyệt thay vì cho rằng một policy sẽ kiểm soát được mọi cách truy cập.

### 5.2. Ma trận vai trò tham khảo

| Vai trò | Phạm vi hợp lý | Tránh cấp mặc định |
|---|---|---|
| Landing zone admin | Quản trị RD, baseline, policy tổ chức | Chạy workload hằng ngày bằng quyền cao |
| Security auditor | Đọc audit, compliance, báo cáo | Xóa log hoặc sửa dữ liệu ứng dụng |
| Network operator | VPC, route, CEN theo phạm vi giao | Quản trị database ứng dụng |
| Platform engineer | IaC và resource được phân account | Quản trị mọi account không liên quan |
| Application deployer | Triển khai ứng dụng tại account dự án | Sửa policy cấp tổ chức |
| Billing viewer | Xem chi phí, phân bổ, budget | Đọc dữ liệu kinh doanh |
| Emergency operator | Quyền đặc biệt theo sự cố | Sử dụng thường nhật không có audit |

Con người nên truy cập qua SSO với chính sách xác thực phù hợp, ưu tiên phiên làm việc có thời hạn. Workload có thể dùng RAM role và thông tin xác thực tạm thời qua STS khi dịch vụ hỗ trợ; không đưa AccessKey dài hạn vào repository, image, log hoặc ticket.

### 5.3. Guardrail phòng ngừa, phát hiện và xử lý

| Lớp kiểm soát | Ví dụ | Kết quả mong muốn |
|---|---|---|
| Preventive | RAM least privilege, Control Policy, tag policy có chặn, policy-as-code trong CI | Ngăn thao tác sai trước khi triển khai |
| Detective | ActionTrail, Cloud Config, CloudMonitor, SLS, cost anomaly | Phát hiện thay đổi và vi phạm |
| Corrective | Ticket, chỉnh IaC, rollback, thu hồi quyền theo runbook | Khôi phục baseline có ghi nhận |

Ví dụ minh họa một **Control Policy chặn thao tác xóa ECS**:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Deny",
      "Action": ["ecs:DeleteInstance"],
      "Resource": "*"
    }
  ]
}
~~~

Policy này không phân biệt ECS quan trọng hay không và có thể cản trở thu hồi tài nguyên. Chỉ thử ở member/folder có kiểm soát và chuẩn bị cơ chế ngoại lệ/rollback. Trước khi áp dụng thực tế, phải rà soát action, phạm vi tài nguyên, quyền quản trị và ảnh hưởng đến dịch vụ tự động. Một thay đổi Control Policy gắn ở folder sẽ ảnh hưởng cả các member nằm trong nhánh đó.

## 6. Quy hoạch mạng trong landing zone

Một landing zone cần quy hoạch mạng cùng lúc với account: mỗi workload sẽ sử dụng VPC nào, CIDR ra sao, kết nối Internet và on-premises ở đâu, các dịch vụ dùng chung được truy cập theo đường nào?

**Nguyên tắc triển khai:**

1. Lập bản đồ CIDR theo account, VPC và region; tránh chồng lấn nếu cần kết nối qua Cloud Enterprise Network (CEN), Transit Router hoặc datacenter.
2. VPC thuộc phạm vi region; vSwitch thuộc zone. Chọn zone mà loại ECS, RDS, cân bằng tải và dịch vụ cần thiết thực sự hỗ trợ.
3. Phân chia vùng public ingress, private application và private data theo yêu cầu. ECS không có public IP vẫn có thể có đường Internet egress thông qua NAT/route.
4. Kiểm soát luồng mạng qua route, Security Group, ACL/firewall và chính sách kết nối dùng chung; cấp ít cổng/nguồn truy cập cần thiết nhất.
5. Có owner rõ ràng cho hạ tầng CEN, DNS, NAT, kết nối on-premises và phí liên vùng.
6. Dùng template IaC và danh mục CIDR được cấp để tránh tạo VPC thủ công tùy tiện.

Ví dụ quy hoạch mạng tham khảo:

| Account | Region | VPC CIDR | Chức năng |
|---|---|---|---|
| network-shared | Singapore | 10.40.0.0/16 | Kết nối và dịch vụ mạng dùng chung |
| shop-prod | Singapore | 10.41.0.0/16 | Ứng dụng sản xuất |
| shop-nonprod | Singapore | 10.42.0.0/16 | Dev/staging |
| analytics-prod | Singapore | 10.43.0.0/16 | Phân tích sản xuất |

Các CIDR trên chỉ minh họa. Trước khi sử dụng thật phải đối chiếu toàn bộ dải mạng đã dùng trong doanh nghiệp, đối tác, datacenter và chiến lược kết nối đa region.
## 7. Account baseline: điều kiện để workload được triển khai

**Account baseline** là tập cấu hình và bằng chứng tối thiểu bắt buộc trước khi account mới được phép chạy ứng dụng. Alibaba Cloud cung cấp **Account Factory** của Agentic Cloud Governance Center để định nghĩa baseline và dùng chúng khi tạo resource account. Có thể áp dụng baseline thích hợp cho account hiện có tùy tính năng được hỗ trợ.

| Nhóm | Baseline tối thiểu đề xuất | Bằng chứng cần có |
|---|---|---|
| Tổ chức | Account vào đúng folder, có owner, mục đích, environment | Member ID, RDPath, hồ sơ owner |
| Định danh | CloudSSO assignment, RAM role đúng vai trò, MFA theo chính sách | Danh sách quyền, kiểm tra truy cập thực tế |
| Kiểm toán | ActionTrail và Cloud Config được cấu hình/phân phối log phù hợp | Có bản ghi từ chính account đó ở nơi lưu đích |
| Quan sát | Metric/log/cảnh báo, người nhận cảnh báo | Test cảnh báo và truy vấn log |
| Mạng | VPC, vSwitch, route và Security Group đúng template khi workload cần | Sơ đồ, cấu hình, thử đường kết nối |
| Dữ liệu | Mã hóa, quyền OSS/RDS, backup, thời gian giữ và secret | Kết quả kiểm tra backup/permission |
| Guardrail | Control Policy của folder/member; tag policy/compliance nếu dùng | Policy attachment, kết quả kiểm tra |
| Chi phí | Billing owner, cost center, budget, tag phân bổ | Budget, tag, chi phí có thể tra cứu |
| Vận hành | Đội hỗ trợ, runbook, địa chỉ cảnh báo, quy trình thu hồi | Hồ sơ account và đầu mối chịu trách nhiệm |

Khi một account vừa tạo xong, nó **chưa tự động đạt Ready for Workload**. Ví dụ: đã có OSS bucket chứa log không chứng minh ActionTrail từ account mới đang chuyển log vào đúng bucket; một policy đã gắn không chứng minh phiên truy cập CloudSSO thực sự đủ và đúng quyền.

### 7.1. Blueprint và Account Factory

Luồng thiết lập tham khảo:

~~~mermaid
flowchart TD
    A["Kiểm tra điều kiện management account"] --> B["Chọn blueprint landing zone"]
    B --> C["Cấu hình RD, CloudSSO, log, policy"]
    C --> D["Triển khai landing zone"]
    D --> E["Định nghĩa account baseline"]
    E --> F["Tạo account qua Account Factory"]
    F --> G["Xác minh identity, audit, network, billing"]
    G --> H["Ready for Workload"]
~~~

Alibaba Cloud có các blueprint gợi ý như **Standard Blueprint** và biến thể tích hợp kết nối mạng/cloud-native. Blueprint là điểm khởi đầu, không thay thế việc hiểu hệ thống tạo ra những gì, quyền tích hợp được cấp, chi phí liên quan và phương án rollback. Quy tắc riêng của doanh nghiệp phải được bổ sung vào baseline và xác minh sau triển khai.

## 8. Phân biệt cấp tài khoản và cấp tài nguyên

**Cấp account** là tạo hoặc tiếp nhận một member account, đặt vào folder, gắn quyền, baseline, log và cấu hình tài chính.

**Cấp resource** là tạo ECS, RDS, OSS bucket, VPC, ACK cluster, Function Compute hoặc nguồn sự kiện trong account đã phù hợp.

Có hai luồng phổ biến:

- **Nhánh A — Cần account mới:** xét lý do cô lập → duyệt owner/budget → dùng Account Factory hoặc IaC quản trị → áp dụng baseline → kiểm tra Ready for Workload → cấp resource.
- **Nhánh B — Dùng account hiện có:** kiểm tra account đúng môi trường, còn owner và baseline đang hiệu lực → cấp resource theo template.

Không tạo account mới cho từng ECS nếu cô lập không đem lại giá trị, nhưng cũng không cấp workload production nhạy cảm vào tài khoản sandbox chỉ vì đã có sẵn mạng và máy chủ.

## 9. Quy trình cấp tài nguyên từ yêu cầu tới bàn giao

~~~mermaid
flowchart TD
    REQ["1. Tạo yêu cầu có mã ticket"] --> VAL["2. Kiểm tra owner, account, chính sách"]
    VAL --> ENOUGH{"Thông tin hợp lệ?"}
    ENOUGH -->|Không| FIX["Yêu cầu bổ sung hoặc sửa"]
    FIX --> REQ
    ENOUGH -->|Có| RISK["3. Đánh giá rủi ro, dữ liệu, chi phí"]
    RISK --> APPROVE{"4. Đủ phê duyệt?"}
    APPROVE -->|Không| REJECT["Chuyển phê duyệt hoặc từ chối"]
    APPROVE -->|Có| PLAN["5. IaC plan và policy check"]
    PLAN --> CHECK{"Plan đạt?"}
    CHECK -->|Không| REWORK["Sửa cấu hình, tạo plan mới"]
    REWORK --> PLAN
    CHECK -->|Có| APPLY["6. Triển khai qua pipeline"]
    APPLY --> VERIFY["7. Readback, health, tag, log, security"]
    VERIFY --> READY{"Kiểm thử đạt?"}
    READY -->|Không| REMEDY["Khắc phục hoặc rollback"]
    REMEDY --> VERIFY
    READY -->|Có| HANDOFF["8. Bàn giao resource ID, cảnh báo, runbook"]
    HANDOFF --> LIFECYCLE["9. Vận hành, thay đổi, thu hồi"]
~~~

### 9.1. Tiếp nhận yêu cầu

Mỗi request cần có: mã ticket, tên ứng dụng, account, môi trường, dịch vụ/tài nguyên, vùng triển khai, mục đích và tải dự kiến, owner, dữ liệu và phân loại bảo mật, luồng mạng, thời hạn sử dụng, ngân sách và người phê duyệt. Nếu đề nghị account mới, bổ sung lý do tách tài khoản và folder dự kiến.

Yêu cầu kiểu “cấp máy mạnh” hoặc “cho full admin để tiện làm” phải được chuyển thành tiêu chí kiểm chứng được: CPU/RAM/dung lượng, tải dự kiến, cổng/nguồn truy cập, quyền thao tác và thời gian tồn tại. Secret không được dán trực tiếp vào ticket.

### 9.2. Kiểm tra điều kiện tự động

Các kiểm tra hữu ích:

1. Account thuộc tổ chức, đúng folder/environment và đạt baseline.
2. Bắt buộc có owner, cost center, application, data classification và TTL khi phù hợp.
3. Region và zone được phép với dữ liệu, loại dịch vụ và chiến lược DR.
4. CIDR không trùng; có quota; SKU đang hỗ trợ và đáp ứng nhu cầu.
5. Không mở public endpoint hoặc quyền wildcard trái chính sách.
6. RDS/OSS có cấu hình backup, mã hóa, quyền và lưu log thích hợp.
7. Dự toán không vượt hạn mức hoặc có phê duyệt bổ sung.
8. Thông tin xác thực được quản lý bằng role, STS hoặc secret manager thích hợp.
9. Template IaC và module được duyệt, không dùng phiên bản tự phát trong production.

### 9.3. Đánh giá và phê duyệt theo rủi ro

Có thể **duyệt tự động** các request tiêu chuẩn, ít rủi ro và không vượt ngân sách. Những yêu cầu có thay đổi mạng dùng chung, mở public endpoint, truy cập dữ liệu nhạy cảm, thay đổi role quan trọng, tạo mới production database hoặc nâng quota lớn cần sự tham gia của owner, security, finance và platform theo chính sách tổ chức.

| Loại request | Ví dụ | Cơ chế tham khảo |
|---|---|---|
| Tiêu chuẩn, phạm vi thấp | ECS sandbox theo catalog, TTL 7 ngày | Auto-approve nếu mọi policy đạt |
| Thay đổi thông thường | Mở rộng staging, bucket private | App owner/platform reviewer |
| Rủi ro cao | RDS production, public ALB, kết nối đối tác | App owner + security/operations |
| Cấp tổ chức | Account mới, thay Control Policy, mạng liên account | Landing zone owner và bên chịu tác động |

Đây là mẫu workflow nội bộ; không phải bốn loại phê duyệt được Alibaba Cloud tự động đặt sẵn. Phải xác định rõ người phê duyệt **trước** khi ghi nhận yêu cầu là Approved.

### 9.4. Tạo kế hoạch thay đổi

IaC plan phải cho thấy tài nguyên nào được tạo, sửa, thay thế hoặc hủy. Đặc biệt, thay đổi cấu hình trông nhỏ có thể đòi hỏi tạo lại một resource đang chứa dữ liệu.

Lưu **commit, phiên bản module/provider, plan, ticket ID, kết quả kiểm tra chính sách**. Với production, phê duyệt nên gắn với **bản plan cụ thể**, vì sau khi sửa code, plan mới có thể mang tác động khác plan được duyệt.

### 9.5. Triển khai, xác minh và bàn giao

Pipeline dùng quyền tối thiểu và credential có thời hạn khi hỗ trợ. API trả kết quả tạo chưa đủ để đánh dấu thành công; phải đọc lại ID, account/region, trạng thái cuối, tag, quyền, kết nối, log, backup, cảnh báo và health ở tầng ứng dụng.

Nếu apply gián đoạn, xác minh resource đã được cấp trước khi retry để tránh trùng lặp. Nếu tài nguyên tạo xong nhưng sai baseline, mở luồng khắc phục/rollback và bảo toàn dữ liệu theo mức độ quan trọng.

Bàn giao có **resource ID**, owner, account/region, dashboard, cảnh báo, dự toán, chính sách backup/retention, đường dẫn IaC, runbook, người hỗ trợ và ngày rà soát/thu hồi. Đóng ticket sau khi đã có bằng chứng kiểm tra.

## 10. Mẫu yêu cầu cấp tài nguyên dùng cho cổng self-service

Đây là **schema minh họa cho hệ thống nội bộ**, không phải một request API chính thức của Alibaba Cloud:

~~~yaml
apiVersion: platform.example/v1
kind: ResourceRequest
metadata:
  requestId: REQ-2026-042
  requestedBy: engineering-shop
  application: shop-api
  owner: team-commerce
spec:
  target:
    accountAlias: shop-nonprod
    environment: staging
    region: ap-southeast-1
    zone: validate-with-catalog
    resourceGroup: rg-shop
  resource:
    type: ecs
    instanceFamily: approved-general-purpose
    vcpu: 2
    memoryGiB: 4
    osImage: approved-hardened-image
    networkProfile: private-app
    publicIp: false
    diskGiB: 50
  data:
    classification: internal
    backupRequired: true
    retentionDays: 7
  governance:
    costCenter: CC-COMMERCE
    monthlyBudgetUsd: 90
    expiresAt: "2026-12-31"
    changeTicket: CHG-2026-042
  approval:
    applicationOwner: approved
    securityReview: policy-based
    financeReview: pending-budget-check
~~~

Các giá trị như zone, instanceFamily, giá và quota phải được kiểm tra với catalog thực tế của region. Trường **monthlyBudgetUsd** là ngưỡng quản trị theo yêu cầu, **không phải hard cap** khiến Alibaba Cloud tự dừng mọi dịch vụ. Trường **expiresAt** phải được quy trình theo dõi và thu hồi diễn giải; chỉ gắn tag ngày hết hạn không khiến tài nguyên tự biến mất.

Giả mã một tập validation:

~~~text
if account not in approved_accounts:
    reject("Account chưa được quản trị")

if owner_missing or cost_center_missing:
    reject("Thiếu chủ sở hữu hoặc thông tin chi phí")

if region not in allowed_regions_for_data:
    reject("Region không phù hợp chính sách dữ liệu")

if environment == "prod" and approval_not_recorded:
    require_approval("Production cần chủ ứng dụng duyệt")

if public_access_requested and data_classification == "restricted":
    escalate_to_security_review()

if estimated_monthly_cost > approved_budget:
    require_finance_approval()

verify_quota_and_network()
create_infrastructure_plan()
verify_plan_and_policy()
deploy_with_scoped_role()
readback_and_register_resources()
~~~

Trong thực tế, phải phân loại rủi ro tổng thể chứ không dựa riêng vào một trường publicIp hoặc một con số ngân sách.

## 11. Ví dụ Terraform: cấp mạng theo mẫu đã duyệt

Một pipeline được ủy quyền có thể cấp một VPC và vSwitch theo region/zone, CIDR và tag đã thống nhất:

~~~hcl
terraform {
  required_providers {
    alicloud = {
      source = "aliyun/alicloud"
    }
  }
}

variable "region" { type = string }
variable "zone" { type = string }
variable "vpc_cidr" { type = string }
variable "vswitch_cidr" { type = string }

provider "alicloud" {
  region = var.region
}

resource "alicloud_vpc" "app" {
  vpc_name   = "shop-staging-vpc"
  cidr_block = var.vpc_cidr

  tags = {
    application = "shop-api"
    environment = "staging"
    owner       = "team-commerce"
    cost-center = "CC-COMMERCE"
  }
}

resource "alicloud_vswitch" "app" {
  vswitch_name = "shop-staging-vsw"
  vpc_id       = alicloud_vpc.app.id
  zone_id      = var.zone
  cidr_block   = var.vswitch_cidr
}
~~~

Tham chiếu **alicloud_vpc.app.id** hình thành quan hệ VPC trước vSwitch. Đây là ví dụ phụ thuộc và metadata, **chưa** thiết lập firewall, route, backup, monitoring, account baseline hoặc tính phí. Hệ thống thực tế cần tham số hóa tên, tag và các lựa chọn theo policy của tổ chức; kiểm tra khả năng gắn tag của từng loại resource.

Quy trình triển khai:

~~~text
Nhận ResourceRequest
    → kiểm tra account baseline, quota, network, cost
    → chọn module IaC có phiên bản
    → kiểm tra mã/policy, tạo plan
    → phê duyệt plan đúng phạm vi
    → apply bằng role được ủy quyền
    → truy vấn trạng thái, quyền, tag và health
    → đăng ký resource ID + owner + TTL + cost center
~~~

Bảo vệ Terraform state, khóa phiên bản provider đã kiểm thử, phân quyền pipeline, kiểm soát chạy đồng thời và không lưu secret dạng plaintext trong mã/state không được bảo vệ. Đối với dịch vụ như ACK, RDS hoặc Function Compute, module provisioning phải bổ sung các điều kiện riêng về mạng, bảo mật và vận hành.
## 12. Kiểm soát chi phí và trách nhiệm tài nguyên

Mỗi tài nguyên mới phải trả lời: **ai trả tiền, người nào chịu trách nhiệm vận hành, có thể tồn tại đến khi nào, ai nhận cảnh báo và ai xác minh đã thu hồi?**

Một quy ước tag tham khảo:

| Tag | Ví dụ | Mục đích |
|---|---|---|
| application | shop-api | Liên kết resource với ứng dụng |
| environment | prod | Xác định mức độ bảo vệ |
| owner | team-commerce | Gắn trách nhiệm vận hành |
| cost-center | CC-COMMERCE | Phân bổ chi phí |
| managed-by | terraform | Chỉ ra phương thức quản lý |
| expires-at | 2026-12-31 | Hỗ trợ theo dõi hạn dùng |
| data-class | internal | Kích hoạt kiểm tra dữ liệu |

Tag hỗ trợ tìm kiếm/kiểm kê; không phải mọi loại resource đều hỗ trợ cùng tập tính năng tag. Để **phân bổ hóa đơn theo tag**, phải xác nhận dịch vụ hỗ trợ và **bật tag làm cost allocation tag** trong tính năng chi phí của Alibaba Cloud. Tag được thêm hoặc bật sau đó không tự động phân bổ lại mọi hóa đơn đã phát hành trước ngày bật.

Đặt budget và cảnh báo cho account, project hoặc cost center theo khả năng dịch vụ. Cảnh báo giúp phát hiện vượt ngưỡng nhưng **không bảo đảm dừng việc tính phí**. Cần theo dõi cả chi phí gián tiếp:

- ECS, disk và snapshot có thể tiếp tục phát sinh phí trong một số trạng thái stop/release hoặc khi còn tài nguyên độc lập.
- EIP, NAT Gateway, load balancer và lưu lượng mạng có thể tính phí riêng.
- OSS object, phiên bản object, log, backup và lưu trữ lâu dài cần tính vào ngân sách.
- Dữ liệu trao đổi liên region/Internet, cơ sở dữ liệu quản lý và hoạt động serverless có mô hình định giá khác ECS.
- Savings Plan, subscription và các lựa chọn cam kết sử dụng phải được tính theo nhu cầu thực tế, chính sách hủy/gia hạn và thời gian cam kết.

**Kiểm soát liên tục:** mỗi kỳ rà soát tài nguyên thiếu owner, thiếu cost center, dư công suất, môi trường quá TTL, thay đổi vượt budget và tài nguyên còn phí sau khi hoàn tất dự án. Cảnh báo phải dẫn tới người xử lý và hành động cụ thể.

## 13. Audit, compliance và phát hiện drift

Một landing zone có thể xây dựng đúng ban đầu nhưng nhanh chóng lệch chuẩn nếu người vận hành thay đổi Console hoặc automation trực tiếp ngoài quy trình.

- **ActionTrail** hỗ trợ truy vết thao tác quản lý và hành vi qua API/Console. Với lưu trữ tập trung dài hạn và loại sự kiện cần thiết, phải cấu hình trail và nơi nhận phù hợp.
- **Cloud Config** cung cấp thông tin cấu hình, quan hệ, lịch sử và kiểm tra tuân thủ trên **những loại tài nguyên được hỗ trợ**. Không giả định mọi thuộc tính và mọi dịch vụ đều được quan sát.
- **CloudMonitor** dùng theo dõi chỉ số, sự kiện và cảnh báo; **SLS** có thể lưu, truy vấn và phân tích log sau khi cấu hình nguồn ghi.
- **IaC state/plan** giúp đối chiếu cấu hình khai báo với thực tế; khi xảy ra configuration drift, phải điều tra trước khi khôi phục lại trạng thái mong muốn.

**Tình huống:** kỹ sư mở tạm cổng SSH trên Security Group để sửa sự cố. Nếu làm trực tiếp trên Console, nhóm cần ticket ngoại lệ với lý do/thời hạn, sự kiện audit, đánh giá tác động, cập nhật hoặc khôi phục IaC và bằng chứng đã đóng quyền. Một lần Cloud Config báo compliant không bảo đảm tuyệt đối rằng chưa từng có thời gian ngắn cấu hình vi phạm.

Phân loại tín hiệu giám sát thành:

| Tín hiệu | Điều cần phát hiện | Cách xử lý |
|---|---|---|
| Identity | Đăng nhập nhạy cảm, quyền mới quá rộng | Rà soát role, session và sự kiện liên quan |
| Network | Cổng public ngoài thiết kế, route bất thường | Kiểm tra owner/ticket, giới hạn lưu lượng |
| Data | Bucket/DB bị mở quyền hoặc thiếu backup | Khôi phục quyền, backup và kiểm tra dữ liệu |
| IaC | Resource có cấu hình khác source | Điều tra drift, chỉnh qua pipeline |
| Cost | Chi phí tăng bất thường, thiếu owner/TTL | Gán trách nhiệm, giảm hoặc thu hồi |
| Logging | Account không phát log theo baseline | Chặn đưa workload mới vào account đến khi sửa |

## 14. Ngoại lệ, quyền khẩn cấp và phương án phục hồi

Một tổ chức cần hỗ trợ các trường hợp có lý do chính đáng: mở endpoint tạm để hỗ trợ khách hàng, tăng quota trong đợt cao điểm hoặc dùng dịch vụ chưa có template. Ngoại lệ phải được quản lý chặt:

1. Ghi ticket ID, account/resource cụ thể, phạm vi quyền/chính sách được nới.
2. Nêu lý do, dữ liệu chịu tác động, người duyệt và thời hạn.
3. Chỉ triển khai ngoại lệ cho đúng tài nguyên, theo dõi log và metric.
4. Khi hết hạn, tự nhắc hoặc kích hoạt quy trình gỡ ngoại lệ.
5. Kiểm tra rằng baseline được khôi phục, lưu bằng chứng và đóng ticket.

Với quyền quản trị khẩn cấp (**break-glass**), cần danh tính và quy trình riêng, xác thực mạnh nếu áp dụng được, kiểm soát việc truy cập, giám sát việc sử dụng và hậu kiểm sự cố. Không phân phối mật khẩu root hay AccessKey trong chat, tài liệu công khai hoặc repository.

**Khả năng khôi phục landing zone** cũng phải được thiết kế: cấu hình IaC phiên bản hóa, quyền quản trị thay thế có kiểm soát, bản sao log không phụ thuộc workload account, backup dữ liệu và tài liệu khôi phục identity/network. Guardrail có thể làm lỗi quá trình phục hồi nếu chính sách mới ngăn cả các automation và role cứu hộ; luôn thử chính sách trên phạm vi nhỏ và có đường rollback.

## 15. Quy trình thay đổi, gia hạn và thu hồi

Cấp phát là đầu vòng đời. Workload có thể được nâng cấp, thay máy, thay region, mở rộng mạng hoặc kết thúc. Các thay đổi này cần áp dụng lại nguyên tắc owner, review, plan, kiểm tra sau apply và dữ liệu cần bảo vệ.

Một mô hình trạng thái quản trị nội bộ:

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| Requested | Có request với mã định danh | Đủ thông tin owner và mục đích |
| Validated | Đạt các kiểm tra kỹ thuật/chính sách | Không còn lỗi account, data, quota |
| Approved | Được duyệt đúng cấp | Lưu danh tính/mã duyệt |
| Planned | Có IaC plan cụ thể | Plan được kiểm tra và chấp nhận |
| Provisioning | Pipeline cấp phát đang chạy | Log và resource ID được ghi nhận |
| Ready | Tài nguyên hoạt động và đạt baseline | Health, tag, quyền, audit pass |
| In Use | Workload đang vận hành | Có owner, monitoring và kỳ rà soát |
| Retiring | Ngừng sử dụng, chuẩn bị tháo liên kết | Xác nhận phụ thuộc và retention |
| Released | Đã thu hồi theo thiết kế | Kiểm kê và đối soát chi phí |

Khi thu hồi một ứng dụng:

1. Xác nhận người chịu trách nhiệm cho phép thu hồi; xem dữ liệu phải giữ, retention và khả năng khôi phục.
2. Ngừng traffic mới, dừng job/trigger còn ghi dữ liệu; di chuyển người dùng nếu có.
3. Sao lưu RDS, export dữ liệu hoặc snapshot ECS/đĩa cần thiết; kiểm tra bản backup có thể dùng.
4. Gỡ backend khỏi load balancer và các liên kết tới VPC, EIP, network interface hay nguồn sự kiện.
5. Hủy bằng IaC theo phụ thuộc thực tế; kiểm tra các dịch vụ dùng chung trước khi xóa.
6. Kiểm kê EIP, disk, snapshot, OSS object/version, backup, log và hóa đơn còn lại.
7. Cập nhật tài nguyên trong registry thành Released nhưng giữ audit theo chính sách.

Khi **đóng một member account**, cần thêm quy trình riêng về resource, billing, tài khoản/quyền, dữ liệu, liên kết RD và điều kiện của từng loại member. Việc đổi folder hoặc gỡ một account khỏi Resource Directory không đồng nghĩa toàn bộ resource và nghĩa vụ thanh toán bên trong đã tự động biến mất.

## 16. Ma trận trách nhiệm của các nhóm

Dùng khái niệm RACI: **R** là nhóm trực tiếp làm, **A** là nhóm chịu trách nhiệm cuối cùng, **C** là nhóm được tham vấn, **I** là nhóm được thông báo.

| Hoạt động | Platform | Security | App owner | Finance |
|---|---|---|---|---|
| Thiết kế cấu trúc account/network | A/R | C | C | I |
| Định nghĩa baseline quyền và guardrail | R | A | C | I |
| Duyệt yêu cầu workload | C | C nếu rủi ro | A/R | C nếu vượt budget |
| Áp dụng IaC và bàn giao resource | A/R | C | C | I |
| Rà soát audit/compliance | R | A | C | I |
| Giám sát chi phí ứng dụng | R | I | A | C |
| Gia hạn hoặc đề xuất thu hồi | R | C | A | C |
| Xử lý sự cố bảo mật liên account | R | A | C | I |

Đây là ma trận tham khảo; cần sửa theo tổ chức. Việc thay Control Policy ở folder production, ngắt log audit hay xóa account phải có quy trình thay đổi riêng với những bên chịu tác động.

## 17. Bài thực hành: cấp môi trường staging cho shop-api

**Bối cảnh:** doanh nghiệp có Resource Directory và folder Applications, account **shop-nonprod**. Nhóm cần một ECS chạy API, kết nối RDS staging và đọc dữ liệu OSS private, với ngân sách mục tiêu **90 USD/tháng**. ECS không được nhận public IP.

### Phần A — Kiểm tra account đã sẵn sàng

Cho danh sách tài nguyên và baseline giả lập, xác định:

- Account có owner, folder, đăng nhập CloudSSO và role deploy chưa?
- Audit từ account có được chuyển về nơi lưu log tập trung chưa?
- VPC/vSwitch, chính sách Security Group và dải CIDR đã được duyệt chưa?
- Chi phí, retention và người nhận cảnh báo đã định nghĩa chưa?

Nếu thiếu audit hoặc quyền đúng, ghi **Blocked: Baseline Missing**. Không đi thẳng sang tạo ECS.

### Phần B — Chuẩn hóa request

Soạn một phiếu tương tự YAML ở mục 10. Ghi rõ service, cấu hình tải, region/zone, luồng đến RDS/OSS, backup, owner, dữ liệu, ngân sách và TTL. Phân biệt quyền của **người deploy** với quyền **runtime application**. Runtime chỉ nên được truy cập những tài nguyên và thao tác OSS/DB cần cho nghiệp vụ.

### Phần C — Xây dựng kế hoạch cấp phát

1. Liệt kê chi phí dự kiến gồm ECS, đĩa, RDS, OSS, backup, log và mạng. Nếu vượt 90 USD, đề xuất giảm tài nguyên hoặc yêu cầu phê duyệt bổ sung.
2. Lập sơ đồ phụ thuộc từ account/network tới ECS, RDS và OSS.
3. Viết tiêu chí Security Group: chỉ chấp nhận lưu lượng từ thành phần ứng dụng được phép, đúng cổng, với đường tới RDS phù hợp; ECS không có public IP.
4. Tạo danh sách resource ID dự kiến sau plan và các bước xác minh trạng thái.
5. Liệt kê kiểm thử sau apply: ứng dụng healthy, đúng quyền, tag đầy đủ, ActionTrail/Cloud Config nhận dữ liệu khi hỗ trợ, backup và cảnh báo hoạt động.
6. Nêu phương án sửa hoặc rollback khi health check thất bại mà vẫn giữ dữ liệu cần thiết.

### Phần D — Thu hồi

Giả định môi trường hết hạn trong 30 ngày. Mô tả cách xác nhận owner, dừng luồng ghi, sao lưu, gỡ tài nguyên phụ thuộc, release, đối soát phí và giữ audit. Phải đánh giá liệu RDS hoặc OSS bucket có đang được workload khác dùng chung trước khi hủy.

**Tiêu chí hoàn thành:** có request hợp lệ; xác định được vì sao không triển khai vào management account; phân biệt RAM/Control Policy; trình bày được ít nhất ba guardrail; lập được thứ tự cấp phát/thu hồi, kiểm tra audit và chi phí.

## 18. Lỗi thiết kế thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Dùng một account cho quản trị, prod và thử nghiệm | Quyền lẫn lộn, lỗi lan rộng | Thiết kế cô lập theo rủi ro và environment |
| Coi Resource Group như một account độc lập | Hiểu sai ranh giới tài nguyên | Phân biệt RD, folder, member và RG |
| Coi Control Policy là policy cấp quyền | Thiếu quyền RAM hoặc đánh giá sai bảo vệ | Phân tích cả RAM và guardrail |
| Cho rằng Control Policy ngăn mọi root/service-linked role | Để sót quyền đặc biệt | Quản trị root, bảo vệ role, audit |
| Tạo account xong lập tức cho chạy production | Thiếu logging, backup, danh tính | Kiểm tra Ready for Workload |
| Gắn tag nhưng không bật cost allocation | Không phân bổ được hóa đơn như mong muốn | Bật và xác minh tag phân bổ chi phí |
| Xem budget là giới hạn phí cứng | Chi phí có thể tiếp tục tăng | Cảnh báo, dự toán, hành động xử lý |
| Gắn quyền admin toàn tổ chức cho pipeline | Sai cấu hình có thể tác động nhiều account | Role giới hạn, review plan |
| Chỉnh Console ngoài IaC không có ticket | Drift, không thể tái lập trạng thái | ActionTrail, Cloud Config, kiểm soát ngoại lệ |
| Thu hồi workload mà không kiểm tra dữ liệu/phụ thuộc | Mất dữ liệu hoặc còn tài nguyên tính phí | Runbook thu hồi và đối soát sau xóa |

## 19. Câu hỏi tự kiểm tra

1. Landing zone giải quyết những vấn đề gì ngoài việc tạo VPC và ECS?
2. Khác biệt giữa Resource Directory, folder, member account, Resource Group và tag là gì?
3. Vì sao resource account phù hợp với quy trình account factory tập trung?
4. Vai trò của CloudSSO, RAM và Control Policy khác nhau thế nào? Những danh tính nào nằm ngoài Control Policy?
5. Tiêu chí nào khiến một nhóm phải yêu cầu account mới thay vì thêm resource vào account hiện có?
6. Vì sao account tạo thành công chưa chắc đã sẵn sàng nhận workload?
7. Request cấp resource tối thiểu cần thông tin nào về chủ sở hữu, dữ liệu và chi phí?
8. Vì sao budget 90 USD trong request không ngăn hóa đơn tự động vượt 90 USD?
9. Yêu cầu nào có thể auto-approve, yêu cầu nào cần security review?
10. Nếu kỹ sư mở cổng trực tiếp trên Console, cần tìm sự kiện ở đâu và xử lý drift thế nào?
11. Thu hồi một ECS khác gì so với đóng cả member account?
12. Nêu ba chỉ số đo hiệu quả quy trình cấp phát.

**Gợi ý:** (1) tổ chức, danh tính, bảo mật, mạng, audit, chi phí và vận hành; (2) tổ chức nhiều account, nhánh quản trị, ranh giới account, nhóm nội account, nhãn resource; (3) root vô hiệu hóa và baseline quản trị tập trung; (4) danh tính/gán quyền/ranh giới quyền, chú ý root và service-linked role; (5) mức cô lập, owner, dữ liệu, môi trường; (6) thiếu bằng chứng baseline; (7) account, region, owner, loại dữ liệu, TTL, ngân sách, approval; (8) budget/alert không phải hard cap; (9) tùy template và tác động; (10) ActionTrail, Cloud Config, IaC plan và ticket; (11) resource, dữ liệu, chi phí và tư cách member có quy trình riêng; (12) thời gian cấp phát, tỷ lệ request đạt baseline, tỷ lệ tag/chi phí đúng owner, tỷ lệ drift.

## 20. Nguồn tham khảo chính thức

Các tên dịch vụ, API, giá, quota, blueprint và điều kiện sử dụng có thể thay đổi theo region và phiên bản; đối chiếu tài liệu Alibaba Cloud trước khi áp dụng vào production.

- [Agentic Cloud Governance Center — Landing zone setup](https://www.alibabacloud.com/help/en/cgc/user-guide/build-a-landing-zone-1): khái niệm landing zone, blueprint và quy trình triển khai.
- [Configure account baseline](https://www.alibabacloud.com/help/en/cgc/user-guide/configure-the-account-baseline): baseline của Account Factory.
- [Create an account from the baseline](https://www.alibabacloud.com/help/en/cgc/user-guide/create-an-account): cấp member account theo baseline.
- [What is Resource Directory?](https://www.alibabacloud.com/help/en/resource-management/resource-directory/product-overview/resource-directory-overview): quản trị tài khoản cấp tổ chức.
- [Account and user types in Resource Directory](https://www.alibabacloud.com/help/en/resource-management/resource-directory/support/what-are-the-differences-between-a-management-account-a-member-a-resource-account-an-alibaba-cloud-account-a-root-user-and-a-ram-user): resource account, cloud account, management account và root user.
- [Control Policy overview](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/control-policy-overview): phạm vi, đánh giá quyền và giới hạn guardrail.
- [Get started with CloudSSO](https://www.alibabacloud.com/help/en/cloudsso/getting-started/getting-started-with-cloudsso) và [Access configuration overview](https://www.alibabacloud.com/help/en/cloudsso/user-guide/overview-1): cấp danh tính/quyền trên nhiều account.
- [Comparing Resource Directory, Resource Group and tags](https://www.alibabacloud.com/help/en/resource-management/product-overview/differences-and-relationships-among-the-resource-directory-resource-group-and-tag-services): khác biệt về phạm vi quản lý.
- [Tag policies](https://www.alibabacloud.com/help/en/resource-management/tag/user-guide/overview): chuẩn hóa tag và tính năng ngăn vi phạm khi hỗ trợ.
- [Cost allocation tags](https://www.alibabacloud.com/help/en/user-center/cost-label): bật tag phân bổ và các giới hạn dữ liệu hóa đơn.
- [Alibaba Cloud Terraform provider](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs): định nghĩa tài nguyên IaC.
- [ActionTrail](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail) và [Cloud Config](https://www.alibabacloud.com/help/en/cloud-config/): truy vết hành động, cấu hình và tuân thủ.

Landing zone là một nền tảng **vận hành liên tục**. Khi ứng dụng mới ra đời hoặc chiến lược dữ liệu thay đổi, đội platform phải cập nhật baseline, quyền, network, kiểm toán, cost và luồng cấp phát để mọi workload vẫn triển khai và thu hồi được theo cách nhất quán.
