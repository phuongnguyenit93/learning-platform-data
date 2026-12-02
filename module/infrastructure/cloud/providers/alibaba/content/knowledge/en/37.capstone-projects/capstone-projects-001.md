# Dựng landing zone tối thiểu với tài khoản, RAM và ngân sách

## 1. Mục tiêu capstone và sản phẩm cần bàn giao

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học đã tiếp cận cách xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản, phân quyền, VPC, ECS, OSS, database cho đến container, serverless, tích hợp sự kiện, giám sát và tối ưu chi phí. **Landing zone** là nền tảng quản trị để những workload đó được triển khai có tổ chức: xác định **ai sở hữu tài nguyên, ai có quyền làm gì, tài nguyên nằm trong tài khoản nào, chi phí được tính cho ai và bằng chứng hoạt động được lưu ở đâu**.

Bài thuộc chương **Dự án thực hành tổng hợp**. Đề tài trực tiếp: **“Dựng landing zone tối thiểu với tài khoản, RAM và ngân sách”**. Người học đóng vai nhóm platform của một doanh nghiệp chuẩn bị đưa ứng dụng Spring Boot lên Alibaba Cloud. Trước khi tạo ECS, RDS, OSS hay ACK production, nhóm cần một cấu trúc tài khoản và quyền truy cập đủ an toàn để phát triển, thử nghiệm, giám sát và kiểm soát chi phí.

**Sản phẩm cuối cùng** không phải một tài khoản đã bấm nút “Create” xong, mà là bộ thiết kế và bằng chứng cho thấy:

- Tài khoản quản trị không được dùng làm tài khoản vận hành workload hằng ngày.
- Nhóm kỹ sư, auditor và người quản lý tài chính có quyền đúng nhiệm vụ, không được cấp administrator mặc định.
- Môi trường thử nghiệm có thể tạo **tài nguyên được phê duyệt** nhưng không tự chỉnh sửa quyền của cả tổ chức.
- Có **cost budget theo tháng**, người nhận cảnh báo, ngưỡng theo dõi và quy trình phản hồi khi dự báo vượt ngân sách.
- Resource tag, resource group và tài khoản giúp xác định chủ sở hữu chi phí.
- Thao tác quản trị quan trọng có đường kiểm toán bằng ActionTrail; có người chịu trách nhiệm xem log.
- Có kiểm tra **allow** và **deny**, hồ sơ phê duyệt, runbook khôi phục quyền và kế hoạch dọn resource.

Kết thúc bài, học viên phải trình bày được **sơ đồ tổ chức, bảng quyền, mẫu budget, biên bản kiểm tra, giới hạn còn tồn tại và quyết định mở rộng lên production**.

> **Ranh giới an toàn:** đây là capstone có khả năng tạo tài khoản, cấp quyền và phát sinh chi phí thật nếu thực hành trên Alibaba Cloud. Chỉ thực thi khi có tài khoản doanh nghiệp/lab được ủy quyền, hạn mức tiền đã được phê duyệt và quy trình hoàn nguyên. Các tên, ID và con số dưới đây là **ví dụ**, không phải lệnh triển khai lên một môi trường cụ thể.

## 2. Landing zone là gì, và “tối thiểu” nghĩa là gì?

### 2.1. Những thành phần nền tảng

Một landing zone đầy đủ có thể bao gồm account vending, mạng hub-and-spoke, VPC, DNS, KMS, guardrails, CloudSSO, Cloud Config, tập trung log, backup, IaC, FinOps và quy trình đáp ứng sự cố. Tuy nhiên, **landing zone tối thiểu** trong bài này ưu tiên **ba trụ cột bắt buộc**:

1. **Accounts / organization:** cô lập tài nguyên và trách nhiệm ở ranh giới Alibaba Cloud account; quản trị bằng Resource Directory nếu đủ điều kiện.
2. **Identity / authorization:** RAM user/role, MFA, trust policy, least privilege và, nếu dùng nhiều account, CloudSSO hoặc cơ chế assume-role phù hợp.
3. **Budget / financial governance:** ngân sách theo phạm vi, cảnh báo chi phí, tag phân bổ, owner và quy trình rà soát.

Các thành phần **audit, tagging, network baseline và runbook** là những kiểm soát tối thiểu cần gắn vào cả ba trụ cột: nếu không có chúng, không thể chứng minh hệ thống đã được quản trị.

### 2.2. Điều kiện hoàn thành và giới hạn

| Có trong phạm vi capstone | Ngoài phạm vi triển khai bắt buộc | Vì sao? |
| --- | --- | --- |
| Sơ đồ tài khoản / resource directory | Hạ tầng production đầy đủ | Tập trung vào governance trước workload |
| RAM role/user, permissions, MFA | Hệ IAM/IdP doanh nghiệp tùy biến đầy đủ | Có thể mở rộng sau khi baseline ổn định |
| Cost budget và người nhận cảnh báo | Financial settlement, thanh toán đa quốc gia phức tạp | Hệ quan hệ tài chính là quy trình riêng |
| Tag cost allocation, Resource Center | Chargeback tự động 100% mọi dịch vụ | Một số billing item không có tag |
| ActionTrail trail hoặc kế hoạch có bằng chứng | SIEM và SOC production đầy đủ | Giữ log trước, tích hợp nâng cao sau |
| VPC/SG “blueprint” nếu cần | NAT/EIP/ECS/RDS chạy 24/7 chỉ để demo | Tránh phát sinh chi phí không cần thiết |
| Kiểm thử allow/deny và review | Pentest production | Thực hành trong môi trường được phép |

Nếu tổ chức chưa có quyền tạo Resource Directory, học viên có thể làm bài **mô phỏng có kiểm chứng giới hạn** trong một account lab bằng RAM/resource groups/budget. Tuy nhiên, **resource groups không tạo ranh giới cô lập tương đương nhiều Alibaba Cloud accounts**, và kết quả phải được đánh dấu **“simulation / chưa đạt account isolation”**, không trình bày như landing zone nhiều account đã hoàn thành.

## 3. Kiến trúc tham chiếu: account và vai trò

### 3.1. Phương án tối thiểu khuyến nghị cho doanh nghiệp

~~~mermaid
flowchart TB
    ORG["Resource Directory<br/>Management Account<br/>không chạy business workload"]
    ROOT["Root folder"]
    PLATFORM["Folder: Platform / Governance"]
    APP["Folder: Workloads"]
    AUDIT["Member: audit-logs<br/>ActionTrail / log storage"]
    DEV["Member: sandbox-dev<br/>học tập + dev/test"]
    PROD["Member: prod<br/>mở rộng sau khi nghiệm thu"]
    SSO["CloudSSO / RAM federated roles<br/>truy cập ngắn hạn"]
    FIN["Expenses and Costs<br/>Budget + Tags + Cost Analysis"]
    TRAIL["Multi-account ActionTrail<br/>management events"]
    ORG --> ROOT
    ROOT --> PLATFORM
    ROOT --> APP
    PLATFORM --> AUDIT
    APP --> DEV
    APP -.->|"tùy chọn về sau"| PROD
    SSO -.-> DEV
    SSO -.-> AUDIT
    FIN -.->|"account/product budgets"| DEV
    FIN -.-> AUDIT
    TRAIL -.->|"delivery logs"| AUDIT
~~~

**Tối thiểu để bắt đầu** có thể là management account + một sandbox member. **Khuyến nghị trong capstone** có thêm một member chuyên audit/logging để tách đường truy cập và lifecycle log khỏi workload. **Prod member** là mục tiêu thiết kế tiếp theo, **không cần tạo production account trong bài thực hành** nếu doanh nghiệp chưa duyệt.

Trong thực tế, **Resource Directory** giúp quản lý account theo cây thư mục. **RAM** quyết định các quyền trong từng account. **CloudSSO** (nếu tổ chức bật và cấp quyền) cho phép gán access configuration cho user/group trên từng member. **Budget Management** là cơ chế theo dõi chi tiêu; nó không tự cấu hình tài nguyên, cũng không tự khóa mọi API khi vượt tiền.

### 3.2. Phân biệt bốn khái niệm dễ nhầm

| Khái niệm | Đối tượng | Được dùng làm gì | Không thay thế |
| --- | --- | --- | --- |
| **Management account** | Account quản lý Resource Directory | Cơ cấu folder/member, trusted services và governance | Không nên chứa ứng dụng production hằng ngày |
| **Member account / Resource account** | Account cô lập workload hoặc chức năng | VPC/ECS/OSS, RAM role, audit, ngân sách theo phạm vi | Không phải RAM user |
| **Resource group** | Nhóm logic tài nguyên **trong một account** | Quản lý, scope RAM theo hỗ trợ, inventory | Không tạo account isolation |
| **RAM user / role** | Principal dùng để đăng nhập/gọi API | Authorization, session qua STS, audit actor | Không sở hữu resource như Alibaba Cloud account |

Tài liệu Alibaba Cloud phân biệt **resource account** được tạo trong Resource Directory với **cloud account** được mời gia nhập. Resource account do directory tạo có **root user login bị vô hiệu hóa**, giúp giảm rủi ro; cloud account hiện hữu có đặc tính và quy tắc sở hữu khác. Không tìm cách đăng nhập root của resource account như một tài khoản độc lập thông thường.

### 3.3. Chọn management account an toàn

Theo tài liệu Resource Directory được cập nhật năm 2026:

- Chỉ **Alibaba Cloud enterprise account** đáp ứng điều kiện mới bật được Resource Directory; personal account không hỗ trợ. Ngoài loại account còn cần security contact và trạng thái chưa là member của directory khác.
- Nếu account hiện có **đang chạy workload**, nên xem phương án **tạo management account riêng** theo quy trình chính thức, thay vì dùng trực tiếp account đang sản xuất để làm quản trị tổ chức.
- Chỉ có **một management account** cho mỗi Resource Directory. Nó có quyền quản lý cấp tổ chức nên cần MFA, chủ sở hữu rõ ràng và break-glass.
- **Không** tự vô hiệu hóa Resource Directory để “dọn lab”; đây là thao tác có hệ quả nghiêm trọng, có điều kiện ràng buộc và không dễ đảo ngược.

## 4. Thiết kế tổ chức và ranh giới quản trị

### 4.1. Quy ước account/folder

| Cấp | Tên ví dụ | Owner | Ràng buộc |
| --- | --- | --- | --- |
| Management | `org-management` | Cloud platform lead | Không chạy application workload |
| Folder | `platform-governance` | Platform + security | Chứa audit/log member |
| Member | `audit-logs` | Security / auditor | Quyền ghi log và quyền đọc log tách biệt |
| Folder | `workloads` | Platform | Chứa sandbox/dev và prod về sau |
| Member | `sandbox-dev` | Dev lead + FinOps | Quyền và budget phù hợp mục tiêu học |
| Member tùy chọn | `prod-commerce` | App owner | Chỉ tạo khi có kiểm soát production |

Tên account chỉ là nhãn quản trị, không phải định danh bảo mật. **Account ID** lấy từ API/console mới là định danh phải ghi trong ticket, permission và budget. Chỉ dùng ID giả trong tài liệu mẫu.

### 4.2. Cô lập theo account, không theo tag

Trong `sandbox-dev`, một kỹ sư được quyền tạo tài nguyên thử nghiệm theo scope. Tài khoản `audit-logs` không có lý do nhận quyền quản trị ECS của sandbox. Nếu Dev phải xem log, cấp role **read-only theo hệ thống kiểm toán hoặc Logstore được duyệt**, không cấp quyền có thể xóa audit log.

**Tag** là dữ liệu phân loại chi phí/quản trị. Nếu chỉ gắn `environment=prod` nhưng ECS vẫn nằm trong sandbox với RAM policy rộng, tag không tự tạo ranh giới bảo vệ cấp account. **Resource group** có thể giúp thu hẹp permission theo hỗ trợ của dịch vụ, nhưng cũng không biến một account thành nhiều account độc lập.

### 4.3. Phân tách nhiệm vụ vận hành

| Hoạt động | Người yêu cầu | Người phê duyệt | Người thực hiện |
| --- | --- | --- | --- |
| Tạo member account | Platform | Cloud governance/finance | Org administrator |
| Tạo role/policy đặc quyền | Team owner | Security/IAM owner | IAM administrator |
| Thay resource production | Dev / SRE | Change approver | Workload deploy role |
| Thay ngân sách/cảnh báo | Team + Finance | FinOps lead | Billing/Budget admin |
| Đọc log điều tra | Incident lead | Security theo phân loại dữ liệu | Auditor/read-only |
| Đổi retention/xóa log | Security/governance | Compliance + người có thẩm quyền | Operator riêng có audit |

Trong nhóm nhỏ, một người có thể kiêm nhiệm, nhưng ticket vẫn phải ghi **vai trò nào được sử dụng** và ai phê duyệt. Không nên sử dụng management account hoặc Alibaba Cloud account owner cho mọi công việc chỉ để “đơn giản”.

## 5. RAM: thiết kế quyền trước khi tạo danh tính

### 5.1. RAM user, RAM group, RAM role

**Resource Access Management (RAM)** quản lý danh tính và quyền trong Alibaba Cloud:

- **RAM user:** đại diện cho người hoặc use case cần danh tính dài hạn; không có quyền mặc định. Truy cập console cần MFA theo policy.
- **RAM group:** gom RAM users có cùng vai trò để quản lý quyền; không phải tài khoản cloud mới.
- **RAM role:** danh tính không có AccessKey/password dài hạn, được trusted principal assume để lấy **STS temporary credentials**. Có **trust policy** (ai được assume) và **permission policy** (sau khi assume được làm gì).
- **Service-linked role:** role do dịch vụ Alibaba Cloud dùng theo integration cụ thể; không nên nhầm với role tự xây để người dùng tự nâng quyền.

**Ưu tiên** CloudSSO/federation hoặc assume-role cho con người và workload, tránh gắn AccessKey dài hạn vào source code, CI logs, Git hoặc image. Với ECS nên dùng **instance RAM role**; với ACK xem RRSA/Workload Identity theo edition; đối với pipeline bên ngoài cloud cân nhắc STS/OIDC nếu hệ thống hỗ trợ. Không phát hành AccessKey chỉ để chạy một lệnh kiểm tra.

### 5.2. Ma trận truy cập tối thiểu

| Principal / nhóm | Management account | Audit account | Sandbox account | Đặc quyền |
| --- | --- | --- | --- | --- |
| `Org-Admin` | Quản trị tổ chức có MFA/approval | Không đọc plaintext log theo mặc định | Không vận hành app hàng ngày | Tạo member/folder, config trust |
| `IAM-Security` | Cấu hình baseline khi cần | Xem posture, policy và audit metadata | Review RAM/control policies | Không mặc định sửa tài nguyên kinh doanh |
| `Audit-Reader` | Xem audit được phép | Đọc trail/log theo scope | Không ghi/xóa | Read-only |
| `Sandbox-Developer` | **Denied** | **Denied** | Đọc + triển khai các tài nguyên lab được duyệt | Không đổi RAM/billing/organization |
| `Sandbox-ReadOnly` | **Denied** | **Denied** | Chỉ `Describe/List/Get` theo scope | Không tạo/sửa/xóa |
| `Budget-Owner` | Xem báo cáo liên quan | Xem phí audit được duyệt | Đặt/xem budget theo phân quyền | Không có quyền ECS/OSS chỉ vì sở hữu ngân sách |
| `Break-Glass` | Chỉ dùng trong sự cố | Quyền khẩn có hạn | Quyền phục hồi khẩn | MFA, time-box, audit, review |

**Điểm kiểm thử:** một principal Dev nhìn thấy resources trong sandbox không được suy ra rằng Dev được phép truy cập account quản trị hoặc đặt lại billing. Permission review cần thực hiện trên từng account và vùng.

### 5.3. Mẫu RAM custom policy chỉ đọc

Ví dụ JSON dưới đây cho phép **hai thao tác liệt kê**; không có quyền tạo ECS, đổi policy, xóa OSS hay chỉnh budget. Đây là **policy minh họa** cho sandbox, không phải bộ quyền read-only toàn bộ console:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "ecs:DescribeInstances",
        "vpc:DescribeVpcs"
      ],
      "Resource": "*"
    }
  ]
}
~~~

Các API `Describe/List` có thể chỉ hỗ trợ `Resource:"*"` hoặc yêu cầu chi tiết action/resource riêng; xác nhận trong **RAM authorization reference** trước khi mở rộng. Policy này **không** cho phép mặc nhiên truy cập thông tin của account khác, vì mỗi account có authorization và trust riêng.

Khi cần cho phép triển khai, **không** thay policy trên thành `"*": "*"` hoặc gắn `AdministratorAccess` không giới hạn. Hãy liệt kê workflow và API thật, resource ARN, điều kiện tag/resource group nếu sản phẩm hỗ trợ, quota, và đòi phê duyệt cho `ram:*`/`bss:*`/xóa resource. Dùng kiểm thử positive/negative trước khi giao quyền.

### 5.4. Deny-by-default và đường leo thang quyền

RAM áp dụng **deny-by-default** và **explicit Deny overrides Allow**. Với một role vừa có quyền mô tả ECS và không có bất kỳ Allow tạo ECS nào, yêu cầu `ecs:RunInstances` phải bị từ chối. Nếu role có quyền **AttachPolicy**, **CreateRole** hoặc assume role cao hơn qua trust policy quá rộng, nó vẫn có thể leo thang quyền: vì vậy phải review **đường tạo/chỉnh permission và trust**, không chỉ hành động trực tiếp lên ECS.

Role có hai lớp tách biệt:

1. **Trust policy** quyết định **ai được assume** (account/role/service/federation, có thể kèm conditions).
2. **Permission policy** quyết định **được gọi API nào sau assume**.

Không nên chỉ tạo permission policy “rất chặt” rồi để trust policy cho **bất kỳ principal** assume; và cũng không coi một trust policy tốt là thay thế permission policy.

## 6. CloudSSO và cơ chế truy cập nhiều account

### 6.1. Khi nào dùng CloudSSO?

Nếu đã bật **Resource Directory**, **CloudSSO** cho phép tập trung danh tính và gán **Access Configuration** tới từng member. Một access configuration định nghĩa **session duration, policies và quyền khi vào account**. Khi provision, CloudSSO tạo/cấu hình những IAM resources phù hợp trong member để user/group truy cập bằng role.

Luồng:

~~~mermaid
sequenceDiagram
    participant User as Người dùng
    participant SSO as CloudSSO
    participant RD as Resource Directory
    participant RAM as RAM role trong member
    participant ECS as ECS/VPC API
    User->>SSO: Đăng nhập + MFA/IdP theo cấu hình
    SSO->>RD: Kiểm tra account được cấp
    RD-->>SSO: sandbox-dev trong scope
    SSO->>RAM: Access assignment / role session
    RAM-->>User: Phiên và credential tạm thời
    User->>ECS: DescribeInstances theo role
    ECS-->>User: Kết quả hoặc AccessDenied
~~~

Sơ đồ là **mô hình logic**; chi tiết provisioning, giao thức và cấu hình identity source phụ thuộc bản CloudSSO. Không phải user nào trong directory cũng tự có quyền vào mọi account; phải có **access assignment** và permission được provision tương ứng.

### 6.2. Thực hành phân vai qua access assignment

1. Xác nhận org dùng CloudSSO hay IAM federation đã có; tránh tạo bộ danh tính trùng.
2. Tạo/sử dụng group `lab-developers` và `audit-reviewers` theo quy trình IdP.
3. Tạo access configuration `SandboxReadOnly` và `SandboxDeployer` với policy đúng phạm vi.
4. Gán `lab-developers → SandboxReadOnly/SandboxDeployer → sandbox-dev`.
5. Gán `audit-reviewers → AuditReader → audit-logs`, **không** cấp cho sandbox deployer.
6. Login bằng user portal, xem account và kiểm tra positive/negative.
7. Thu hồi một assignment và kiểm tra quyền mới không còn; review session còn hiệu lực theo timeout được cấu hình.

Trong môi trường chưa dùng CloudSSO, có thể dùng **RAM roles cross-account + STS** với trust chặt, MFA cho danh tính người dùng và quyền tương đương. Không coi việc có RAM user trong management account là tự truy cập được resource trong mọi member.

### 6.3. MFA và break-glass

- Bật/bảo vệ MFA cho management account và những RAM users có console access. Quy định và phương thức MFA có thể khác giữa root, RAM users và CloudSSO/IdP.
- Tài khoản **break-glass** phải có người sở hữu, cách truy cập khẩn, theo dõi sử dụng, mật khẩu/credential được quản lý an toàn và diễn tập phục hồi thiết bị MFA.
- Hạn chế quyền tạo AccessKey dài hạn, tách người phê duyệt với người dùng quyền khẩn; xem RAM Security Report để phát hiện AccessKey của account owner hoặc key không sử dụng.
- Không viết secret, recovery codes, STS token hoặc số tài khoản thật vào artifact để chia sẻ công khai.

## 7. Resource Directory Control Policy là guardrail, không phải quyền truy cập

### 7.1. Tác dụng của Control Policy

**Control Policy** đặt **giới hạn trên** đối với các API mà RAM principals của **member accounts** được phép thực hiện. Nó **không tự cấp quyền**. Sau khi yêu cầu vượt qua policy của Resource Directory, nó vẫn cần được RAM **Allow** và không bị explicit Deny.

Theo tài liệu Control Policy năm 2026:

- Khi bật tính năng, hệ thống tự gắn policy **`FullAliyunAccess`** ở folders và members; chính sách này **không tạo ra một deny guardrail bổ sung**.
- Custom policies áp dụng theo cây folder/member và kế thừa; phải thử trên một sandbox/member giới hạn trước khi mở rộng.
- Control Policy **không áp dụng cho owner của member account, principals của management account**, và có ngoại lệ cho service-linked roles. Vì vậy nó **không phải giải pháp duy nhất** để bảo vệ organization root.
- Một custom Deny sai scope có thể chặn dịch vụ đang chạy, agent hoặc automation cần thao tác quản trị. Cần policy test, exception process và kế hoạch rollback.

### 7.2. Chọn một guardrail có thể kiểm chứng

Ví dụ governance muốn **ngăn developer xóa audit trail trong sandbox**. Thay vì viết ngay policy rộng ở Root:

1. Xác định API ActionTrail cụ thể và đánh giá liệu tính năng Control Policy có hỗ trợ service đó.
2. Đọc tài liệu policy element/action/conditions; xác định mọi service role cần exemption.
3. Tạo candidate policy trong tài liệu review, không gắn lên production.
4. Gắn policy thử ở **sandbox** (nếu đã được phê duyệt), thử tài khoản có và không có RAM Allow liên quan.
5. Chứng minh thao tác được **từ chối** nhưng workflow thiết yếu vẫn hoạt động.
6. Ghi request ID, phiên bản policy, thời điểm và quyết định rollout hoặc rollback.

**Capstone không bắt buộc thực thi một Deny guardrail thật** nếu không có môi trường thử hoàn toàn tách biệt. Viết candidate policy, ma trận tác động và **kế hoạch kiểm thử** vẫn là sản phẩm hợp lệ khi chỉ có account lab.

## 8. Ngân sách: cảnh báo chủ động nhưng không phải công tắc tắt phí

### 8.1. Tách billing owner, budget scope và workload owner

**Expenses and Costs → Budget Management** cho phép tạo **Cost Budget** theo khoảng thời gian (tháng/quý/năm) và phạm vi như account, sản phẩm hay dimension hỗ trợ. Người có quyền billing/budget có thể khác người vận hành tài nguyên.

Trước khi tạo budget, phải làm rõ:

- Account nào thực sự **phát sinh chi phí** và ai là **đơn vị thanh toán**?
- Ai có quyền xem hóa đơn/chi phí của từng member và ai có quyền tạo budget? **Resource Directory membership không tự bảo đảm mọi account có chung payer/financial relationship**.
- Dự báo có tính ECS, disks/snapshots, OSS, băng thông, NAT/EIP, SLS, ActionTrail delivery, KMS và dữ liệu liên vùng không?
- Dùng **actual, amortized hay payable amount** khi so; bảng chi phí theo phạm vi có thể khác hóa đơn thanh toán.
- Ai nhận cảnh báo qua Message Center/email và ai có quyền hành động giảm chi phí?

Một **budget alert** chỉ gửi thông báo theo dữ liệu billing. Nó **không tự ngừng ECS/OSS** hay khóa thanh toán khi vượt ngưỡng. Không đặt tên ngưỡng 100% là “hard cap” nếu chưa có hệ điều phối được phê duyệt và guardrail kỹ thuật khác.

### 8.2. Thiết kế budget tối thiểu

| Trường | Giá trị ví dụ | Quy tắc |
| --- | --- | --- |
| Budget Name | `sandbox-monthly-cost` | Duy nhất, chỉ rõ account/env |
| Budget Type | **Cost Budget** | Không chọn Savings Plan coverage budget cho mục tiêu USD |
| Period | Monthly | Theo chu kỳ ngân sách được duyệt |
| Currency | Theo billing account | Kiểm tra đơn vị hiển thị |
| Scope | Account `sandbox-dev`, các sản phẩm thử nghiệm | Kiểm tra filters và quyền xem |
| Monthly Amount | **USD 60 (giả định)** | Bao gồm buffer, không phải báo giá |
| Alert 1 | 50% = USD 30 | Thông tin, chủ workload kiểm tra |
| Alert 2 | 80% = USD 48 | Cảnh báo, rà forecast và tài nguyên bất thường |
| Alert 3 | 100% = USD 60 | Escalate finance/platform, đóng việc không thiết yếu |
| Forecast Alert | Dự báo đạt 100% nếu có | Cảnh báo sớm, không coi dự báo là hóa đơn đã chốt |
| Recipients | Team owner + FinOps/on-call | Xác minh email, contact và phân công |

Các mức 50/80/100% chỉ là **giá trị minh họa**. Với sandbox rất nhỏ, số tiền tuyệt đối có thể quan trọng hơn tỷ lệ; với production, alert cần đủ sớm để owner còn thời gian hành động.

### 8.3. Độ trễ cảnh báo và dữ liệu tài chính

Theo tài liệu Budget Management cập nhật tháng 8/2026:

- Có thể cần **kích hoạt Budget Management** và đợi hệ thống có dữ liệu tiêu thụ trước khi sử dụng; báo cáo thực tế/dự báo có độ trễ.
- Chi phí thực/dự báo của Cost Budget có thể xuất hiện ở **T+2**.
- Cảnh báo dựa trên actual budget có thể được gửi **T+1 sau khi vượt ngưỡng**, và một ngưỡng được gửi theo quy tắc notification của sản phẩm; không phải hệ thống giám sát chi phí từng giây.
- Cấu hình alert mới có thời điểm hiệu lực theo múi giờ dịch vụ (ví dụ mốc UTC+8 trong tài liệu); cần kiểm tra ngày giờ khi lên lịch nghiệm thu.

**Hệ quả:** cần kết hợp Budget Management với **ECS quota/Auto Scaling limits, job TTL, resource cleanup và cảnh báo kỹ thuật**. Nếu developer tạo 100 ECS trong vài phút, đợi email budget **không** đủ để hạn chế thiệt hại tài chính. Đây là lý do triển khai least privilege và quy trình phê duyệt trước ngân sách.

### 8.4. Mẫu runbook khi vượt 80%

1. Xác minh alert là **actual, forecast hay cumulative**; ghi budget ID, account scope, period và thời điểm.
2. Mở **Cost Analysis/Bill Details**, phân tích theo account, service, region, tags và ngày phát sinh.
3. So với danh sách deployment/experiments đã duyệt; xem **ECS instance-hours, EIP, NAT, disk, snapshots, OSS, log ingestion**.
4. Trao đổi với owner để tắt/release **tài nguyên không thiết yếu** đúng quy trình; không xóa backup/audit và không ngừng production vì một dự báo chưa xác minh.
5. Nếu spend là hợp lệ, làm **budget exception/change request**, ghi số tiền dự báo và người phê duyệt.
6. Cập nhật forecast, owner, next check time và kết quả; không tăng budget âm thầm để làm biến mất cảnh báo.

## 9. Ví dụ ước tính ngân sách thực hành

### 9.1. Tách chi phí giả định theo billing item

Giả sử capstone chỉ dùng một ECS nhỏ theo giờ (không phải 24/7), một data disk nhỏ, OSS lưu artifact thử nghiệm và logging mức thấp. Bảng sau dùng **đơn giá tự đặt để minh họa phép tính, không phải giá Alibaba Cloud**.

| Thành phần | Lượng dùng/tháng giả định | Đơn giá giả định | Ước tính |
| --- | ---: | ---: | ---: |
| ECS compute Pay-as-you-go | 1 ECS × 8 giờ/ngày × 22 ngày = **176 instance-giờ** | USD 0,12/giờ | **USD 21,12** |
| Cloud disk | 40 GiB trong 1 tháng | USD 0,10/GiB-tháng | **USD 4,00** |
| OSS storage | 10 GiB trong 1 tháng | USD 0,025/GiB-tháng | **USD 0,25** |
| OSS requests và traffic thử nghiệm | Lượng nhỏ | Tổng ước tính | **USD 3,00** |
| SLS/ActionTrail delivery | Log volume nhỏ | Tổng ước tính | **USD 5,00** |
| Snapshot/chi phí không lường trước | Theo nhu cầu | Dự phòng | **USD 6,00** |
| **Tổng baseline** | | | **USD 39,37** |

Thêm **25% buffer** để đối phó usage khác dự kiến:

~~~text
Estimated monthly baseline = 21.12 + 4 + 0.25 + 3 + 5 + 6
                           = 39.37 USD
Buffer                     = 39.37 × 25% = 9.8425 USD
Estimated with buffer      = 49.2125 USD ≈ 49.21 USD
Proposed monthly budget    = 60 USD  (được Finance duyệt)
~~~

**Không nên coi USD 60 là số tiền chắc chắn được trả tối đa**; billing có thể tăng khi tạo tài nguyên khác, network egress, managed service, trial hết hạn hoặc hóa đơn có độ trễ. Bảng chỉ giúp người học lý giải **vì sao chọn budget và ngưỡng**, chứ không dùng để quyết định mua máy thật.

### 9.2. Hai kịch bản stress

| Tình huống | Ước tính tăng | Dấu hiệu / hành động |
| --- | --- | --- |
| Quên tắt ECS 24/7 trong 30 ngày | Từ 176 lên 720 giờ: thêm **544 × 0,12 = USD 65,28** | Kiểm tra lifetime/TTL, script tắt theo lịch có phê duyệt |
| Bật NAT/EIP và traffic hoặc SLS log tăng | Chi phí theo giờ và dung lượng chưa có trong baseline | Đọc estimate/cost report, chặn thay đổi ngoài scope |

Nếu ECS chạy cả tháng, riêng compute tăng từ USD 21,12 lên **USD 86,40**, đã vượt budget USD 60 trước khi cộng disk/log/traffic. **Budget không tự dừng ECS**; cần identity/quotas/automation và owner chịu trách nhiệm.

## 10. Tag, resource group và phân bổ chi phí

### 10.1. Bộ tag thống nhất

Đề xuất dùng các tag sau trên những dịch vụ có hỗ trợ:

| Key | Giá trị ví dụ | Mục đích |
| --- | --- | --- |
| `environment` | `sandbox` / `production` | Phân môi trường |
| `service` | `java-shop` | Quy chi phí theo ứng dụng |
| `owner` | `platform-training` | Xác định người cần liên lạc |
| `cost-center` | `engineering-learning` | Financial allocation |
| `managed-by` | `terraform` / `manual-approved` | Biết nguồn khai báo cấu hình |
| `expires-on` | `2026-12-15` | Nhắc dọn tài nguyên tạm |
| `data-class` | `test-synthetic` | Phân loại dữ liệu |

Không cho vào tag **password, email cá nhân nhạy cảm, token hoặc dữ liệu khách hàng**. Chỉ thêm tag `data-class` để phục vụ governance; bản thân tag **không tự mã hóa hay hạn chế truy cập**.

### 10.2. Bật cost allocation tags

Gắn tag lên ECS không đồng nghĩa nó tự xuất hiện trong Cost Analysis. Theo tài liệu Alibaba Cloud:

1. Tạo/gắn tag ở dịch vụ và resource phù hợp.
2. **Enable Cost Allocation Tags** trong Expenses and Costs theo account/billing quyền.
3. Đợi dữ liệu cập nhật và xác minh tag hiển thị trong Cost Analysis/Bill Details.
4. Đối chiếu **untagged spend** và phí dùng chung, thiết kế rule phân bổ nếu không có tag tại nguồn.

Dữ liệu tag/chi phí có thể **trễ tới khoảng 24 giờ** theo hướng dẫn; tag không hỗ trợ cho mọi loại resource/billing item. Trong capstone, học viên phải nêu tỷ lệ coverage và danh sách ngoại lệ thay vì viết “mọi chi phí đều được gắn tag” mà không kiểm chứng.

### 10.3. Resource group và owner

Trong account `sandbox-dev`, tạo resource group như `rg-java-shop-lab` để quản lý tài nguyên thử nghiệm và làm scope authorization **nếu API hỗ trợ**. Ghi **resource group ID** vào inventory. Một số resource (hoặc dịch vụ) không hỗ trợ resource group hay không cho scope mọi API theo group; vì vậy yêu cầu **“chỉ được thao tác trên group này”** phải được kiểm tra bằng RAM policy và thử negative.

## 11. Audit và quan sát tối thiểu

### 11.1. ActionTrail

**ActionTrail** ghi các API management events được hỗ trợ qua console/SDK/OpenAPI. Theo tài liệu 2026, mặc định có thể tra cứu management events trong **90 ngày**; muốn giữ lâu hơn cần tạo **trail** đẩy về **OSS hoặc SLS** theo chế độ phù hợp.

Khi dùng Resource Directory, có thể tạo **multi-account trail** ở management account hoặc delegated administrator được cấp quyền để giao **management events của members** về nơi lưu tập trung. Nếu không đủ điều kiện multi-account, mỗi account cần một **single-account trail** hoặc phương án audit tương ứng. **Data events** (ví dụ những thao tác trên object cụ thể) **không mặc định được thu thập đầy đủ**; phải bật/cấu hình theo dịch vụ và yêu cầu, cân nhắc chi phí log lớn.

| Sự kiện cần kiểm toán | Chứng cứ mong đợi |
| --- | --- |
| Tạo/sửa RAM policy/role | Actor/ARN, request ID, thời gian, action, đối tượng |
| Tạo ECS hoặc chỉnh Security Group | API event + resource ID, change ticket |
| Thay budget/billing settings | History/notification theo tính năng hỗ trợ và phê duyệt |
| Tạo/di chuyển member trong Resource Directory | Organization history/Audit event hỗ trợ |
| Truy cập dữ liệu nhạy cảm | Object/data logs nếu đã bật và phù hợp; không tự có từ management trail |
| Thay hoặc dừng trail | Event/sự kiện cảnh báo và quyền của auditor |

**Phân tách quyền:** operator có thể tạo ECS không nên có khả năng xóa nơi lưu audit log. Đặt retention, access policy, KMS và cost alert phù hợp; đừng bật log dữ liệu chi tiết vô hạn chỉ vì “càng nhiều log càng tốt”.

### 11.2. Những kiểm soát nhỏ nhưng quan trọng

- **CloudMonitor:** cảnh báo CPU/ECS và tài nguyên nếu thực sự triển khai workload.
- **Security Center/Cloud Config (tùy gói):** kiểm tra posture/vi phạm cấu hình, theo region và hỗ trợ.
- **MFA + IAM review:** kiểm tra principal mới, role trust và AccessKey lâu không dùng.
- **Contact/on-call:** email nhận cảnh báo ngân sách và security phải được xác minh, có người trực theo lịch.
- **Cost/permission snapshot:** lưu decision record, policy version, budget ID và kết quả kiểm thử trong kho được bảo vệ.

Đối với capstone chỉ cấu hình governance mà **không chạy ECS**, có thể kiểm thử audit bằng một thao tác đọc/quản trị ít tác động được cho phép, không cần cố tạo outage hay phát sinh chi phí lớn.

## 12. Network baseline tối thiểu: chỉ dựng phần thật sự cần

Landing zone với accounts, RAM và budget **không bắt buộc phải chạy máy ảo hoặc NAT Gateway**. Nếu giảng viên yêu cầu một workload nhỏ để chứng minh permission:

1. Chọn **một region** được phê duyệt; ghi lý do về vị trí dữ liệu, chi phí và hạn mức.
2. Tạo một **VPC và vSwitch** trong `sandbox-dev` theo IP plan không xung đột; không xây network hub-and-spoke trong bài cơ bản.
3. Tạo Security Group mẫu với inbound **deny-by-default**, chỉ mở cổng cần thiết tới **đúng CIDR nguồn**; không mở SSH/RDP `0.0.0.0/0` như cấu hình bình thường.
4. Không tạo EIP, NAT Gateway, ALB, RDS hoặc ECS nếu chưa có ngân sách/thời gian dọn. Những sản phẩm này có thể tính phí **ngay cả khi không có traffic** tùy billing item.
5. Dùng instance role khi chạy SDK thay vì gắn AccessKey vào máy; giữ log và tag như baseline.
6. Cần triển khai resource thật thì có **TTL, owner, runbook release, snapshot/retention** và giám sát chi phí.

Một thiết kế VPC đẹp không bù đắp được quyền `AdministratorAccess` hoặc budget alert gửi sai email. Ngược lại, IAM đúng nhưng Security Group mở rộng vẫn gây rủi ro. Capstone chỉ yêu cầu **minimum acceptable controls**, không đòi xây cả production network.

## 13. Runbook triển khai capstone theo từng cổng kiểm soát

### Gate 0 — Phê duyệt và kiểm tra điều kiện

Trước khi thay đổi cloud:

- [ ] Có account/organization được phép dùng cho lab và người phê duyệt.
- [ ] Xác định có đủ điều kiện Resource Directory (enterprise account, contact, không thuộc directory khác) không.
- [ ] Có billing/finance owner và ngân sách tối đa **theo quy trình**, không nhầm budget alert với hard cap.
- [ ] Liệt kê account, region, resource IDs và những tài nguyên có sẵn **không được đụng tới**.
- [ ] Chọn kịch bản **multi-account** hoặc **single-account simulation**, ghi giới hạn nếu là simulation.
- [ ] Có rollback, nguồn lực on-call và ngày kết thúc lab.

Nếu thiếu authorization tạo member hoặc quyền billing, **dừng phần thao tác thật** và hoàn thành bằng thiết kế, policy candidate, test plan. Không mượn root credential hoặc tự tạo account thanh toán mới để vượt giới hạn.

### Gate 1 — Cấu trúc account và Resource Directory

Với enterprise đã phê duyệt:

1. Kiểm tra account management hiện hữu có workload hay không; dùng phương án tạo management account riêng khi phù hợp.
2. Bật/sử dụng Resource Directory theo hướng dẫn chính thức, không bật lại một directory khác.
3. Tạo folders `platform-governance` và `workloads` khi cần.
4. Tạo member `sandbox-dev`, và member `audit-logs` nếu scope được duyệt.
5. Ghi AccountId, tên account, folder, owner, contact và mục đích vào inventory.
6. Xác minh role/platform admin cần thiết được tạo theo cơ chế đúng; không truy cập bằng root của resource account.

**Evidence:** sơ đồ cây, danh sách AccountIds được che bớt thông tin khi chia sẻ, ảnh/trích dẫn cấu hình folder và bảng owner.

### Gate 2 — Baseline danh tính và RAM

1. Bảo vệ management account: MFA, owner, recovery/break-glass, không tạo root AccessKey.
2. Thiết kế nhóm `PlatformAdmin`, `SandboxDeveloper`, `SandboxReadOnly`, `AuditReader` và `BudgetOwner`.
3. Với CloudSSO, tạo/access config và gán group vào **đúng member**; nếu không có SSO, tạo RAM role/trust giới hạn và dùng STS.
4. Áp policy tối thiểu; không gắn `AdministratorAccess` rộng cho developers.
5. Chạy positive test (list ECS/VPC trong sandbox) và negative test (không thể tạo resource nếu read-only; không vào management/audit).
6. Lưu JSON policy, ID role, session duration, permission review và request IDs; không lưu token.

**Evidence:** bảng cho phép/từ chối theo principal và account, kết quả STS identity, policy JSON đã review.

### Gate 3 — Guardrails và tagging

1. Tạo bộ tag chuẩn `environment/service/owner/cost-center/expires-on`.
2. Tạo resource group lab và tag tài nguyên đã được phê duyệt.
3. Nếu Resource Directory có Control Policy, review baseline và policy inheritance; không gắn Deny toàn tổ chức khi chưa thử.
4. Cấu hình kiểm tra untagged resources, quyền tạo resource ngoài region/phạm vi theo khả năng thực tế.
5. Ghi những kiểm soát **chưa thể tự động cưỡng chế** trong risk register.

**Evidence:** policy candidate/test, resource inventory/tags, danh sách ngoại lệ.

### Gate 4 — Budget và cảnh báo

1. Mở Expenses and Costs bằng principal có **quyền hợp lệ**.
2. Kích hoạt Budget Management nếu chưa dùng; kiểm tra tài khoản đã có dữ liệu và scope hỗ trợ.
3. Chọn **Cost Budget, Monthly**, scope `sandbox-dev` đúng account và products.
4. Nhập số tiền đã duyệt; đặt alert 50%/80%/100% hoặc theo cost forecast phù hợp.
5. Xác minh Message Center/email của owner và finance, effective time của alert.
6. Ghi budget ID, currency, time period, dimension và hành động cho từng ngưỡng.
7. Cài bổ sung giới hạn kỹ thuật/operational như quota, TTL, Auto Scaling max size khi thật sự chạy workload.

**Evidence:** cấu hình budget và notification đã lưu, owner/recipient, báo cáo cost hoặc trạng thái chờ dữ liệu T+1/T+2 được ghi rõ.

### Gate 5 — Audit và nghiệm thu

1. Bật/cấu hình ActionTrail theo scope; nếu multi-account trail thì audit member và nơi lưu log được duyệt.
2. Xác minh management event mới có thể được tìm thấy trong thời hạn ingestion.
3. Kiểm tra auditor **đọc được** log nhưng sandbox developer **không xóa được** log.
4. Thu thập kết quả positive/negative permissions và budget alert settings.
5. Chạy một bài kiểm thử chi phí/permission **không phát sinh chi tiêu cố ý**; không “tiêu thử 80% budget” để xem có email không.
6. Tổng hợp known gaps, chi phí, yêu cầu mở rộng, người ký nghiệm thu.

**Evidence:** event ID/actor/resource/action/timestamp, checklist kiểm thử, budget ID và decision record.

## 14. CLI và policy mẫu để xác minh, không phải script provisioning

### 14.1. Xác định đúng principal qua STS

Trên môi trường CLI v3 và credential profile do tổ chức quản lý:

~~~bash
# Chỉ đọc: kiểm tra phiên bản và credential profile có hiệu lực.
aliyun version
aliyun sts get-caller-identity --profile sandbox-readonly

# Một thao tác liệt kê tài nguyên, nếu RAM policy cho phép.
# Xác nhận cú pháp plugin/endpoint bằng --help nếu CLI có thay đổi.
aliyun ecs DescribeInstances --RegionId ap-southeast-1 \
  --profile sandbox-readonly
~~~

**Không nhập AccessKey ở câu lệnh hoặc xuất `aliyun configure` có secret vào bài nộp**. Nếu org dùng CloudSSO, theo tài liệu CLI 2026 có credential type CloudSSO phù hợp; nếu dùng RAM role, sử dụng credential type **RamRoleArn/EcsRamRole** để lấy và tự làm mới STS khi cần. Lệnh `sts get-caller-identity` giúp kiểm tra `AccountId`, `Arn`, `IdentityType` của phiên hiện tại, **không chứng minh** mọi API khác đều được phép.

### 14.2. Kết quả kiểm tra dự kiến

~~~json
{
  "profile": "sandbox-readonly",
  "expectedAccount": "SANDBOX_ACCOUNT_ID",
  "expectedIdentityType": "AssumedRoleUser",
  "tests": [
    {
      "operation": "ecs:DescribeInstances",
      "expected": "ALLOW",
      "actual": "TO_VERIFY"
    },
    {
      "operation": "ecs:RunInstances",
      "expected": "DENY",
      "actual": "TO_VERIFY"
    },
    {
      "operation": "ram:AttachPolicy",
      "expected": "DENY",
      "actual": "TO_VERIFY"
    },
    {
      "operation": "audit:DeleteTrailOrLog",
      "expected": "DENY",
      "actual": "TO_VERIFY"
    }
  ]
}
~~~

Đây là **schema ghi test kết quả do đội học tập tự đặt**, không phải output của Alibaba Cloud CLI. `audit:DeleteTrailOrLog` chỉ là nhãn kịch bản để kiểm tra policy, **không phải tên một API action thật**. Với **negative test**, ưu tiên **RAM permission policy analyzer/authorization check, API DryRun nếu thực sự có hỗ trợ** hoặc tài khoản sandbox không chứa dữ liệu quan trọng. **Không gọi API xóa log, xóa account hoặc tạo tài nguyên tốn tiền chỉ để chứng minh bị từ chối.**

### 14.3. Budget configuration record

~~~yaml
# MẪU QUẢN TRỊ. Đây không phải YAML của API CreateBudget.
landingZone: java-shop-lab
environment: sandbox
accountScope:
  management: MANAGEMENT_ACCOUNT_ID
  workload: SANDBOX_ACCOUNT_ID
  audit: AUDIT_ACCOUNT_ID_OPTIONAL
region: ap-southeast-1
cost:
  budgetId: BUDGET_ID_FROM_CONSOLE
  budgetType: COST
  period: MONTHLY
  currency: USD
  amount: 60
  isHardCap: false
  thresholds:
    - percent: 50
      owner: sandbox-service-owner
      action: review-usage
    - percent: 80
      owner: platform-and-finops
      action: investigate-anomaly-and-unapproved-resources
    - percent: 100
      owner: finance-approver
      action: approve-exception-or-stop-noncritical-workloads
  notificationRecipientsVerified: false
  billingLatencyReviewed: false
governance:
  requiredTags: [environment, service, owner, cost-center, expires-on]
  owner: team-platform
  reviewCadence: weekly-during-lab
audit:
  managementEventsCollected: false
  retentionReviewed: false
evidence:
  positiveAccessTest: NOT_RUN
  negativeAccessTest: NOT_RUN
~~~

Các giá trị `false` và `NOT_RUN` **chưa đạt nghiệm thu**, không được đổi thành true chỉ vì đã tạo bản mẫu. Trong báo cáo thực tế, mọi giá trị cần có evidence link, timestamp và người chịu trách nhiệm.

## 15. Kiểm thử nghiệm thu theo ngưỡng rõ ràng

### 15.1. Bộ test bắt buộc

| ID | Hạng mục | Cách kiểm tra an toàn | Tiêu chí PASS |
| --- | --- | --- | --- |
| T01 | Account boundary | Xem Resource Directory tree, account IDs và owners | Management + sandbox member đúng; audit tùy scope |
| T02 | Identity MFA | Review IAM/SSO policy và evidence đăng nhập | Admin và human privileged identities có MFA theo thiết kế |
| T03 | Read-only allow | Assume sandbox-readonly, gọi `DescribeInstances` | Đúng sandbox, đọc được metadata được cho phép |
| T04 | Read-only deny | Policy evaluation hoặc dry-run phù hợp cho create | Không thể tạo ECS hoặc sửa RAM/billing |
| T05 | Cross-account deny | Kiểm tra CloudSSO assignment và trust permissions | Developer không vào management/audit |
| T06 | Short-lived credentials | Kiểm tra assumed-role identity, session expiry | Không có long-lived AK cho workload lab |
| T07 | Tags/resource group | Liệt kê nguồn resource và required tags | 100% **tài nguyên lab có hỗ trợ tag** được gắn đúng |
| T08 | Cost budget | Review scope/amount/period/recipients | USD 60/tháng ví dụ, ngưỡng 50/80/100, đúng contact |
| T09 | Budget behavior | Dựa trên tài liệu/actual alert history, **không tiêu thử** | Owner biết alert có độ trễ và không phải hard cap |
| T10 | Audit trail | Tìm event quản trị hợp lệ có timestamp | Actor/action/resource/request ID xuất hiện đúng scope |
| T11 | Guardrail | Review policy inheritance và candidate/approved test | Không có Deny ngoài dự kiến, không cấp quyền rộng |
| T12 | Cleanup | Inventory và runbook teardown đã duyệt | Mọi tài nguyên có owner, expiry và cách release |

**Không chấm PASS** cho một test nếu chỉ có ảnh màn hình nút Create mà không có kết quả kiểm tra trạng thái và quyền. Nếu hệ thống billing chưa có data, ghi **PENDING: DATA_LATENCY** kèm mốc kiểm tra dự kiến, không thay bằng “0 USD nên budget đã hoạt động”.

### 15.2. Đánh giá rủi ro còn lại

| Rủi ro | Mức ưu tiên | Biện pháp / bằng chứng |
| --- | --- | --- |
| Root/management account có quyền tuyệt đối | Rất cao | MFA, credential custody, break-glass, no root AccessKey |
| Developer tự cấp quyền cho mình | Rất cao | Hạn chế `ram:*`, trust policy, review paths to privilege escalation |
| Budget alert đến chậm | Cao | Quota, TTL, max instances, cost review, owner trực |
| Cross-account access sai trust | Cao | STS CallerIdentity, CloudSSO assignment tests |
| Audit log bị xóa hoặc không được giao | Cao | Trail delivery, retention, access separation và kiểm tra event |
| Resource tags thiếu | Trung bình | Tag policy/Cloud Config theo hỗ trợ, inventory diff |
| Workload dùng dữ liệu cá nhân trong lab | Cao | Test data tổng hợp, phân loại và quyền tối thiểu |
| Dọn lab ảnh hưởng shared resource | Cao | Scope bằng AccountId/resource IDs, không xóa RD hoặc log |

## 16. Phương án rollback và dọn lab an toàn

### 16.1. Rollback ở đây là gì?

Không phải mọi thao tác organization đều có thể “undo” đơn giản. Đặc biệt, **xóa resource accounts hoặc vô hiệu hóa Resource Directory** có điều kiện và tác động rộng, không được dùng như bước teardown mặc định. Trong capstone, rollback nên có phạm vi **cấu hình và resource lab**:

- Thu hồi assignment/role được tạo riêng cho lab sau khi nghiệm thu, bảo đảm không cắt đường truy cập của admin.
- Gỡ/bảo lưu candidate Control Policy chỉ sau khi review tác động, không thay đổi Root folder bừa.
- Dừng/release ECS, EIP hoặc NAT được tạo **riêng cho lab**, sau khi xác minh owner, backup, snapshot và phí.
- Giữ lại audit logs, budget decision records và evidence theo retention được duyệt; không xóa bằng chứng học tập/kiểm toán vì muốn đưa hóa đơn về 0.
- Budget và resource groups có thể giữ lại làm baseline cho bài sau nếu được phê duyệt; tránh thao tác phá hủy mà không cần thiết.

### 16.2. Checklist teardown

~~~text
1. Xuất inventory tài nguyên do bài lab tạo (AccountId, RegionId, ResourceId).
2. Kiểm tra có production/shared resource trong scope không -> nếu có, dừng.
3. Xác minh snapshot/backup/retention và dữ liệu còn cần sử dụng.
4. Phê duyệt danh sách tài nguyên được release, người thực hiện và giờ.
5. Release theo đúng dependency, không xóa audit/log/role shared.
6. Kiểm tra tài nguyên còn billable: ECS disk, snapshot, EIP, NAT, logstore.
7. Đọc Cost Analysis/Bill Details theo độ trễ dữ liệu để xác nhận.
8. Thu hồi quyền lab không còn dùng, giữ break-glass và access admin hợp lệ.
9. Lưu kết quả, trạng thái ngân sách và người ký nghiệm thu.
~~~

**Không tự động xóa member account** trong runbook này. Nếu doanh nghiệp có chính sách xóa member, đó là một thay đổi quản trị riêng cần phê duyệt và kiểm tra sự tồn tại của mọi resource, billing obligations, backup và downstream services.

## 17. Kịch bản nhóm: từ thiết kế đến nghiệm thu

### 17.1. Bối cảnh giả định

Doanh nghiệp **My Shop Learning** có một nhóm 4 người muốn đưa ứng dụng Spring Boot “Java Shop” lên Alibaba Cloud. Ban đầu chưa có cấu trúc account rõ ràng, một người dùng chung tài khoản chủ, developer có quyền quá rộng, các ECS thử nghiệm thường bị quên tắt.

**Yêu cầu quản trị:**

- Có một account quản trị tổ chức được bảo vệ, sandbox cho dev và audit member nếu được cấp quyền tạo.
- Developer không được tự sửa RAM, Control Policy, tài chính và audit trail.
- Có budget **USD 60/tháng** cho sandbox, owner và ngưỡng cảnh báo.
- Có bộ tag để biết ECS/OSS do team nào tạo, khi nào hết hạn.
- Có bằng chứng audit ít nhất một thao tác hợp lệ.
- Không triển khai production RDS/ACK trong capstone, nhằm giới hạn tiền và blast radius.

### 17.2. Chia nhiệm vụ theo vai trò

| Người/nhóm | Phụ trách | Phải bàn giao |
| --- | --- | --- |
| Platform Lead | Account hierarchy và runbook | Sơ đồ, AccountId, owner, kế hoạch cô lập |
| IAM/Security | RAM roles/CloudSSO, MFA, guardrail candidate | Policy JSON, ma trận allow/deny, trust review |
| FinOps | Cost estimate và Budget Management | Budget config, threshold recipients, cost assumptions |
| SRE/Auditor | ActionTrail, test, evidence và cleanup | Event ID, test results, teardown checklist |

Khi một người phải kiêm nhiệm, lập **vai trò/phiên sử dụng** và người kiểm duyệt độc lập cho các hành động nhạy cảm.

### 17.3. Timeline mẫu

| Giai đoạn | Công việc | Điều kiện chuyển giai đoạn |
| --- | --- | --- |
| Buổi 1 | Xác minh điều kiện, thiết kế architecture, budget baseline | Owner và finance duyệt phạm vi |
| Buổi 2 | Organization + IAM/CloudSSO | T01–T06 hoàn tất hoặc documented gaps |
| Buổi 3 | Tags/budget/audit | T07–T11 có evidence; status billing latency nếu chưa có data |
| Buổi 4 | Review kịch bản lỗi, cleanup, trình bày | T12 và acceptance report được ký |

Nếu chỉ có single-account simulation, bản trình bày phải **nêu rõ không đạt T01 nhiều account**; có thể hoàn thành các phần RAM/budget/tag/audit trong account lab và trình bày quy trình nâng cấp khi đủ điều kiện doanh nghiệp.

## 18. Rubric chấm điểm và đầu ra cuối

### 18.1. Các artifact cần nộp

| Artifact minh họa | Nội dung tối thiểu |
| --- | --- |
| `landing-zone-architecture.md` | Sơ đồ management/member folders, boundaries, region và owner |
| `account-inventory.yml` | AccountId giả/đã che, loại account, scope, owner, chi phí |
| `iam-rbac-matrix.md` | Principal/group/role, trust/permission, allow/deny tests |
| `ram-readonly-policy.json` | Custom policy có version và lý do chọn actions |
| `budget-plan.yml` | Amount, period, scope, thresholds, recipients, data latency |
| `tagging-and-cost-report.md` | Bộ tag, untagged exceptions, allocation |
| `audit-evidence.md` | ActionTrail events và cách truy xuất, retention, owner |
| `landing-zone-test-results.md` | T01–T12 với PASS/FAIL/PENDING và timestamp |
| `cleanup-runbook.md` | Resource list, dependencies, approval và evidence sau teardown |
| `risk-register.md` | Gaps, mức ảnh hưởng, owner và milestone sửa |

Tên file ở đây là **đầu ra bài thực hành của người học**, không phải lệnh tạo tệp mới khi biên soạn nội dung này.

### 18.2. Thang điểm 100

| Hạng mục | Trọng số | Tiêu chí |
| --- | ---: | --- |
| Thiết kế account/isolation | **20** | Account boundary đúng, eligibility rõ, không dùng root hằng ngày |
| RAM/CloudSSO/least privilege | **25** | Trust + permission rõ, MFA, positive/negative test |
| Budget & FinOps | **20** | Phép tính, scope, ngưỡng/recipients, nhận thức độ trễ |
| Audit và tagging | **15** | Trace event, log retention, cost allocation coverage |
| Runbook và an toàn thay đổi | **10** | Go/no-go, dữ liệu, rollback, cleanup đúng phạm vi |
| Báo cáo, bằng chứng và trình bày | **10** | Tài liệu tự chứa, ID/timestamp, gaps và quyết định |
| **Tổng** | **100** | |

**Điều kiện bắt buộc không phụ thuộc điểm số:** không để lộ credential thật, không triển khai không được phê duyệt, không thử xóa production/shared resources, không tuyên bố budget là hard cap và không che giấu việc mô phỏng thay vì tạo account thật. Nếu vi phạm các yêu cầu này, phải đánh giá lại mức độ an toàn trước khi nghiệm thu.

## 19. Câu hỏi tự kiểm tra và các lỗi phổ biến

### 19.1. Câu hỏi

1. Vì sao một landing zone tối thiểu vẫn cần tách management account và workload account?
2. Resource group có thay thế member account trong Resource Directory được không?
3. Khác nhau giữa RAM user, RAM group, RAM role và CloudSSO access configuration là gì?
4. Vì sao role có permission policy đúng nhưng trust policy quá rộng vẫn nguy hiểm?
5. Control Policy có trực tiếp cấp quyền `ecs:RunInstances` cho RAM user không? Khi nào explicit deny chặn được?
6. Vì sao `FullAliyunAccess` mặc định sau khi bật Control Policy chưa phải guardrail?
7. Tại sao budget USD 60 với alert 100% **không** bảo đảm hóa đơn cuối tháng không vượt USD 60?
8. Một resource đã có tag `cost-center`; tại sao bill vẫn có thể không hiển thị tag ngay?
9. Audit trail mặc định lưu được bao lâu, và trường hợp nào cần multi-account trail?
10. Tại sao không nên tạo ECS production với root credential để thử chính sách?
11. Nếu chỉ có personal account, cần ghi trạng thái capstone thế nào để không gây hiểu nhầm?
12. Khi muốn rollback một sandbox đã tạo tài nguyên thật, vì sao **không nên xóa Resource Directory**?

### 19.2. Lỗi thường gặp

| Lỗi | Hệ quả | Khắc phục |
| --- | --- | --- |
| Dùng management account chạy mọi ECS/RDS | Tăng blast radius và khó phân quyền | Member workload riêng |
| Chia sẻ root AccessKey cho nhóm | Lộ quyền cao nhất, khó audit actor | Root protected + RAM/STS |
| Gán `AdministratorAccess` cho tất cả Dev | Có thể tạo/xóa tài nguyên, leo quyền | Custom least privilege, role/time-bound |
| Tạo role nhưng không review trust policy | Principal không mong muốn assume role | Kiểm tra cả trust và attached policies |
| Gắn Deny Control Policy ở Root ngay | Có thể chặn nhiều thành viên/dịch vụ | Test ở sandbox, đánh giá inheritance |
| Tưởng Control Policy là quyền Allow | Resource vẫn AccessDenied | RAM Allow riêng + boundary check |
| Bật budget nhưng không xác minh người nhận | Cảnh báo không được xử lý | Recipients, escalation, test config |
| Tin budget alert là hard stop | Chi tiêu phát sinh trước khi nhận email | Quota/TTL/operational runbook |
| Không bật cost allocation tags | Không quy chi phí cho team | Enable, kiểm tra dữ liệu sau khi cập nhật |
| Chỉ xem ActionTrail mặc định 90 ngày | Mất lịch sử dài hạn | Trail đến OSS/SLS, retention đúng |
| Ghi PASS trước khi dữ liệu billing có mặt | Nghiệm thu thiếu bằng chứng | PENDING + mốc kiểm tra T+1/T+2 |
| Dọn lab bằng cách xóa log/member | Mất chứng cứ, rủi ro compliance | Cleanup theo resource ID và phê duyệt |

## 20. Tài liệu Alibaba Cloud chính thức

Trước khi triển khai ngoài môi trường học tập, kiểm tra **điều kiện account, region, edition, UI, API và billing rule** tại thời điểm thực thi:

1. [Resource Directory — Enable a resource directory](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/enable-a-resource-directory) — enterprise eligibility, chọn management account.
2. [Resource Directory — Create a member](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/create-a-member) — resource account và quota.
3. [Resource Directory — Account and user types](https://www.alibabacloud.com/help/en/resource-management/resource-directory/support/what-are-the-differences-between-a-management-account-a-member-a-resource-account-an-alibaba-cloud-account-a-root-user-and-a-ram-user) — management/member/RAM.
4. [Resource Directory — Overview of Control Policy](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/control-policy-overview) — boundary, inheritance, exceptions.
5. [Resource Directory — Enable Control Policy](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/enable-the-control-policy-feature) — `FullAliyunAccess` mặc định.
6. [RAM — What is RAM?](https://www.alibabacloud.com/help/en/ram/product-overview/what-is-ram) — user, group, role, authorization.
7. [RAM — Best practices for identity and access management](https://www.alibabacloud.com/help/en/ram/product-overview/best-practices-for-identity-and-access-control) — MFA, least privilege, credentials.
8. [RAM — RAM role overview](https://www.alibabacloud.com/help/en/ram/user-guide/ram-role-overview) — STS, trust policy và permission.
9. [RAM — Policy overview](https://www.alibabacloud.com/help/en/ram/policy-overview) — deny by default, explicit Deny.
10. [RAM — MFA methods and recommendations](https://www.alibabacloud.com/help/en/ram/user-guide/what-is-multi-factor-authentication).
11. [CloudSSO — Multi-account access assignments](https://www.alibabacloud.com/help/en/cloudsso/user-guide/overview-2).
12. [CloudSSO — Assign access to member account](https://www.alibabacloud.com/help/en/cloudsso/user-guide/assign-access-permissions-on-the-accounts-in-a-resource-directory).
13. [Expenses and Costs — Budget Management](https://www.alibabacloud.com/help/en/user-center/how-to-manage-a-budget) — cost budget, alert và data latency.
14. [Expenses and Costs — Cost allocation tags](https://www.alibabacloud.com/help/en/user-center/cost-label).
15. [Resource Management — Allocate costs with tags](https://www.alibabacloud.com/help/en/resource-management/tag/use-cases/use-tags-to-allocate-costs).
16. [ActionTrail — Overview](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail) — events, trail, 90 ngày và data events.
17. [ActionTrail — Multi-account trails](https://www.alibabacloud.com/help/en/actiontrail/user-guide/overview-2).
18. [Alibaba Cloud CLI — Configure identity credentials](https://www.alibabacloud.com/help/en/cli/configure-credentials/) — CallerIdentity và temporary credentials.
19. [Alibaba Cloud CLI — CloudSSO login](https://www.alibabacloud.com/help/en/cloudsso/user-guide/use-alibaba-cloud-cli-to-access-cloudsso-and-alibaba-cloud-resources).

**Kết quả mong đợi:** học viên phải chứng minh được một landing zone có ranh giới rõ: **organization/account ownership → RAM/CloudSSO authorization → least-privilege positive/negative test → cost budget và người nhận alert → resource tagging/audit → runbook, cleanup và owner**. Dự án thành công khi có **bằng chứng kỹ thuật và quyền vận hành được kiểm chứng**, không phải vì đã tạo đủ tài khoản hoặc chụp đủ ảnh màn hình.
