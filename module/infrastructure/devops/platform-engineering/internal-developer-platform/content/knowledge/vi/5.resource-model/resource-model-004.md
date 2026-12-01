# Tách ý định người dùng khỏi chi tiết triển khai của nhà cung cấp

Một lập trình viên muốn tạo API đặt chỗ thường chỉ cần nói: “Tạo dịch vụ HTTP từ template đã chuẩn hóa, cấp PostgreSQL cho staging, triển khai bản build mới và cho tôi biết khi nào có thể kiểm thử”. Trong khi đó, để hoàn thành yêu cầu, đội platform có thể phải lựa chọn cloud account, subnet, Kubernetes cluster, managed database, secret manager, quyền truy cập mạng, Terraform module, pipeline và quy tắc giám sát.

Nếu self-service API bắt người dùng điền toàn bộ các thông số hạ tầng ấy, nền tảng chỉ trở thành một giao diện khác của công cụ cloud. Giá trị cốt lõi của **Internal Developer Platform (IDP)** là để người dùng mô tả **điều họ muốn đạt được**; nền tảng quyết định và thực hiện **cách đáp ứng** trong những giới hạn đã được tổ chức chấp thuận.

Trong chương **Mô hình tài nguyên** thuộc module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, bài học này giải thích cách thiết kế ranh giới giữa **ý định (intent)**, **hợp đồng sản phẩm nền tảng (platform contract)** và **chi tiết triển khai của nhà cung cấp (provider implementation)**. Cách thiết kế đó là nền tảng để lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai theo golden path, trong khi service catalog, template, self-service API, chính sách bảo vệ và cơ chế vận hành có thể tiến hóa mà không buộc từng nhóm phát triển học lại toàn bộ hạ tầng.

> **Ý chính:** Ý định là yêu cầu về năng lực và kết quả có thể kiểm chứng. Chi tiết triển khai là những lựa chọn kỹ thuật để cung cấp năng lực đó. Một lớp trừu tượng tốt không che giấu các giới hạn quan trọng mà tạo ra **hợp đồng ổn định, minh bạch về khả năng và trạng thái**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **intent**, **policy**, **placement**, **implementation plan**, **provider configuration** và **observed state**.
2. Thiết kế một yêu cầu tự phục vụ mô tả nhu cầu về database, queue, runtime hoặc môi trường mà không phụ thuộc tên tài nguyên của nhà cung cấp.
3. Giải thích vai trò của product catalog, service class, capability, template, policy engine, planner, adapter và reconciler.
4. Chuyển ý định thành kế hoạch triển khai có kiểm tra quyền, hạn mức, đặc tính dữ liệu, năng lực provider và khả năng rollback.
5. Nhận diện các điểm **không tương đương** giữa nhà cung cấp; tránh hứa hẹn tính di động hoặc tính sẵn sàng không có thực.
6. Định nghĩa vòng đời bất đồng bộ, trạng thái mong muốn và trạng thái quan sát để developer hiểu yêu cầu đã được tiếp nhận hay tài nguyên đã sẵn sàng.
7. Thiết kế cơ chế nâng cao/ngoại lệ có kiểm soát thay vì đưa toàn bộ tham số cloud vào API chung.
8. Đánh giá thành công qua thời gian tự phục vụ, lỗi cấu hình, tỷ lệ sử dụng golden path và mức độ phụ thuộc của developer vào kiến thức hạ tầng.

## 2. Bắt đầu từ sự khác biệt giữa “muốn gì” và “làm bằng gì”

Giả sử nhóm xây dựng dịch vụ **booking** cần một cơ sở dữ liệu cho staging. Có hai cách viết yêu cầu.

**Cách 1 — khai báo chi tiết provider ngay trong biểu mẫu:**

~~~yaml
# Vi du minh hoa, khong phai cau hinh cloud that
provider: aws
service: rds
region: ap-southeast-1
subnetGroup: shared-private-subnets
securityGroupIds:
  - sg-example
instanceClass: db.example.medium
storageType: gp3
dbName: booking_staging
vpcId: vpc-example
backupRetentionDays: 7
~~~

Yêu cầu trên buộc developer hiểu mạng, tài nguyên cloud, quy ước vùng và SKU. Khi chuyển provider hoặc thay thiết kế mạng, những biểu mẫu và script sử dụng trực tiếp các trường này có thể phải thay đổi.

**Cách 2 — khai báo ý định từ góc nhìn người dùng nền tảng:**

~~~yaml
# Schema vi du cua mot IDP tu thiet ke, khong phai chuan chung
apiVersion: platform.example/v1
kind: DatabaseClaim
metadata:
  name: booking-data
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/staging
  engine:
    family: postgresql
    majorVersion: "16"
  class: standard
  storage:
    minimumGiB: 20
  data:
    classification: internal
  access:
    consumerRefs:
      - component:org-rental/booking-api
~~~

Ở cách thứ hai, developer chọn **năng lực** (PostgreSQL), **phạm vi sử dụng** (booking trên staging), **mức dịch vụ** (standard), **nhu cầu tối thiểu** và **đối tượng được phép dùng**. Nền tảng xác định cách đáp ứng bằng các chính sách và năng lực thực tế.

Trường <code>majorVersion: "16"</code> được giữ lại vì đây có thể là một **ràng buộc tương thích ứng dụng**, không đơn thuần là “chi tiết provider”. Ranh giới giữa intent và implementation không phải “xóa mọi thông số kỹ thuật”; nó là phân biệt **yêu cầu mà người dùng cần chịu trách nhiệm** với **quyết định mà nền tảng có thể thay mặt họ tối ưu**.

### 2.1. Bốn câu hỏi phân loại trường cấu hình

Khi cân nhắc một trường mới trong self-service API, hãy hỏi:

1. **Ai có hiểu biết tốt nhất để quyết định?** Developer biết phiên bản PostgreSQL hoặc cách dùng queue; platform biết subnet và IAM role được phép.
2. **Giá trị có thể thay mà vẫn giữ hợp đồng với ứng dụng không?** Đổi lớp lưu trữ bên dưới có thể không ảnh hưởng ứng dụng; đổi semantic của queue có thể làm thay đổi logic xử lý.
3. **Trường này mô tả kết quả, ràng buộc hay phương tiện?** “Dữ liệu phải ở vùng cho phép” là ràng buộc; “subnet-123” là phương tiện.
4. **Có thể xác nhận yêu cầu đã được đáp ứng không?** “Cần backup khôi phục tới khoảng thời gian mục tiêu” phải gắn với năng lực/điều kiện kiểm tra được; không chỉ là nhãn “reliable”.

Không nên dùng nhãn “trừu tượng” để bỏ qua những dữ kiện quan trọng của bài toán, nhất là tính nhất quán, độ trễ, khả năng khôi phục, vị trí dữ liệu và giới hạn an toàn.

## 3. Từ ngữ cốt lõi của mô hình

| Khái niệm | Nội dung | Chủ thể chính | Ví dụ |
| --- | --- | --- | --- |
| **Intent** | Năng lực mong muốn và ràng buộc của người dùng | Developer hoặc service owner | “booking staging cần PostgreSQL 16” |
| **Platform product / class** | Gói năng lực có cam kết, mức chi phí và hành vi đã công bố | Platform product owner | Database <code>standard</code> |
| **Policy** | Quy tắc bắt buộc về quyền, vùng, bảo mật, quota và vòng đời | Security, platform, governance | “Không truy cập database production từ preview” |
| **Capability** | Năng lực có thật của provider/region/cluster | Platform inventory/adapter | “Hỗ trợ engine version và backup mode X” |
| **Placement** | Quyết định đặt workload/tài nguyên ở đâu | Scheduler/planner trong platform | Tài khoản, region, cluster, provider phù hợp |
| **Implementation plan** | Tập công việc cụ thể để đạt desired state | Planner/controller | Tạo database, quyền mạng, secret reference |
| **Provider configuration** | Tham số của API/IaC cụ thể | Adapter, IaC module | SKU, subnet, IAM, storage class |
| **Observed state** | Những gì thực sự đã cấp phát/chạy được | Provider/controller | Instance đang Ready, endpoint đã gán |
| **Binding** | Liên kết quyền sử dụng của workload với instance tài nguyên | Platform controller | booking-api staging dùng booking-db staging |

Các lớp này **có quan hệ nhưng không đồng nhất**. Ý định thành công về mặt validation chưa đồng nghĩa provider đã tạo tài nguyên. Kế hoạch có thể hợp lệ nhưng không đủ quota ở thời điểm triển khai. Tài nguyên được tạo nhưng chưa truy cập được thì chưa đáp ứng trọn vẹn intent.

### 3.1. Đối tượng logic và đối tượng thực tế

Mô hình nên giữ ổn định các thực thể như **System**, **Service**, **Component**, **Resource** và **Environment**. Bên cạnh đó có các đối tượng thể hiện như **Deployment**, **ResourceInstance** và **Binding**.

~~~mermaid
flowchart TD
    SYS["System: rental-core"] --> SVC["Service: booking"]
    SVC --> CMP["Component: booking-api"]
    SVC --> WANT["Resource logic: booking-data"]
    ENV["Environment: staging"] --> CLAIM["DatabaseClaim: booking-data@staging"]
    WANT --> CLAIM
    CLAIM --> PLAN["Placement + implementation plan"]
    PLAN --> ACTUAL["ResourceInstance: db-123"]
    CMP --> DEP["Deployment: booking-api@staging"]
    DEP --> ENV
    DEP --> BIND["Binding đã xác nhận"]
    BIND --> ACTUAL
~~~

Một **resource logic** có thể được đáp ứng bằng những instance khác nhau ở staging và production. Cùng một **Environment** logic có thể được ánh xạ sang hạ tầng khác khi đội platform đổi kiến trúc. Những thay đổi đó không nhất thiết làm thay đổi danh tính của service hoặc ý định ban đầu.

## 4. Kiến trúc tham chiếu: tách ba mặt phẳng

Một cách thiết kế IDP dễ phát triển là tách **developer-facing contract**, **control plane của nền tảng** và **provider execution**.

~~~mermaid
flowchart TB
    DEV["Developer / CI / Template"] --> PORTAL["Portal và Self-service API"]
    PORTAL --> CONTRACT["Intent Contract + Validation"]
    CONTRACT --> CAT["Catalog / Desired State"]
    CAT --> POLICY["Policy + Capability Discovery"]
    POLICY --> PLANNER["Planner / Placement"]
    PLANNER --> CTRL["Workflow / Reconciler"]
    CTRL --> AWS["Adapter: Cloud A"]
    CTRL --> GCP["Adapter: Cloud B"]
    CTRL --> ONPREM["Adapter: On-prem / Kubernetes"]
    AWS --> OBS["Inventory + Observed State"]
    GCP --> OBS
    ONPREM --> OBS
    OBS --> CAT
    CAT --> PORTAL
~~~

**Mặt phẳng dành cho developer** cung cấp lựa chọn có ý nghĩa: loại sản phẩm, service class, môi trường, dung lượng cần thiết, version tương thích, quyền sử dụng và trạng thái yêu cầu.

**Control plane** kiểm tra schema, nhận diện người gọi, bảo vệ policy, chọn nơi thực hiện, điều phối các bước và đối soát trạng thái thực. Nó là nơi chứa các quy tắc thay đổi khi hạ tầng và tổ chức tiến hóa.

**Execution layer** thực hiện API/IaC/provider-specific operations. Nó chuyển một implementation plan thành resource thực, cấu hình truy cập và quan sát kết quả.

Một thay đổi provider lý tưởng chỉ ảnh hưởng **adapter**, **capability map** và có thể cả policy/placement. Nếu năng lực mới không tương đương hợp đồng đã công bố, control plane phải từ chối hoặc yêu cầu người dùng chọn class khác; không được âm thầm đổi đặc tính.

## 5. Thiết kế hợp đồng ý định theo ngôn ngữ của người dùng

Một intent contract nên cung cấp những trường mà developer có thể hiểu và chịu trách nhiệm, thay vì phản ánh nguyên xi một cloud API.

### 5.1. Chia trường thành bốn nhóm

| Nhóm trường | Nên khai báo | Không nên bắt nhập trong luồng tiêu chuẩn |
| --- | --- | --- |
| **Năng lực** | <code>engine=postgresql</code>, <code>type=queue</code>, <code>runtime=http-service</code> | Tên sản phẩm managed service nếu người dùng không cần lựa chọn |
| **Ràng buộc tương thích** | Engine major version, protocol, ordering/delivery semantics, migration requirements | Phiên bản driver hoặc image nội bộ do platform quản lý |
| **Mức phục vụ và quy mô** | <code>class=standard</code>, minimum storage, nhu cầu tải, mục tiêu phục hồi nếu được hỗ trợ | Instance size/provider SKU cho mọi người dùng |
| **Phạm vi và quản trị** | Service owner, environment, data classification, consumers, TTL | VPC ID, subnet, security group, IAM role cụ thể |

Không phải trường nào cũng phải được làm trừu tượng. Nếu ứng dụng thật sự phụ thuộc một region để đáp ứng luật hoặc độ trễ, hãy biểu diễn yêu cầu đó là **ràng buộc placement có ngữ nghĩa** (ví dụ <code>dataResidency=approved-country</code> hoặc lựa chọn vùng từ danh sách đã duyệt). Không che một yêu cầu địa lý quan trọng dưới <code>class=standard</code>.

### 5.2. Chọn “service class” thay cho SKU

Service class là gói hành vi đã được product hóa. Một ví dụ cho database:

| Class | Mục đích | Khả năng/cam kết cần công bố |
| --- | --- | --- |
| **sandbox** | Thử nghiệm nhanh, có thể hủy | TTL ngắn, quota nhỏ, không dùng dữ liệu production |
| **standard** | Phát triển hoặc ứng dụng thông thường | Backup, hạn mức, quy trình hỗ trợ được mô tả |
| **business-critical** | Luồng cần mức bảo vệ cao | Chính sách HA, giám sát, phương án khôi phục, thay đổi được kiểm soát |

Đây là **tên class giả định**, không phải cam kết phổ quát. Class chỉ có giá trị nếu tài liệu nêu rõ **năng lực cung cấp**, **giới hạn**, **vùng có sẵn**, **chi phí hoặc cách tính chi phí**, **hỗ trợ** và **quy tắc thay đổi**.

Không nên mô tả <code>business-critical</code> chỉ bằng một dòng “production ready”; người dùng cần biết phiên bản hỗ trợ, giới hạn kết nối, cách backup/restore và mức khôi phục có thể kiểm chứng.

### 5.3. Thiết kế enum và trường mở rộng

Trường có danh sách hữu hạn, như <code>class</code>, <code>engine.family</code> hoặc <code>data.classification</code>, nên có từ vựng nhất quán và tài liệu mô tả. Khi thêm giá trị mới, phải xem xét client cũ và cách chuyển đổi.

Những trường không chắc đáp ứng được mọi provider nên có:

- **Capability discovery** để API/portal hiển thị lựa chọn có thể dùng theo environment.
- **Validation** trả lỗi khi yêu cầu không tương thích thay vì silently fallback.
- **Phiên bản schema** để thay đổi có kiểm soát.
- **Extension/escape hatch** dành cho trường hợp đặc biệt, có quyền và rủi ro được quản lý.

## 6. Ví dụ: cùng một ý định, nhiều cách triển khai

Giả sử tổ chức có hai môi trường độc lập:

- **staging** dùng một provider A và hạ tầng chia sẻ.
- **production** dùng provider B hoặc tài khoản hạ tầng riêng theo chính sách.

Developer chỉ gửi ý định logic cho <code>booking-data</code> với environment cần thiết. Platform chọn nơi triển khai phù hợp.

### 6.1. Intent tương đối ổn định

~~~yaml
# Hợp đồng giả định platform.example/v1
apiVersion: platform.example/v1
kind: DatabaseClaim
metadata:
  name: booking-data
  tenant: org-rental
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/production
  engine:
    family: postgresql
    majorVersion: "16"
  class: business-critical
  capacity:
    minStorageGiB: 100
  data:
    classification: confidential
    residency: approved-region-group
  access:
    consumerRefs:
      - component:org-rental/booking-api
  deletionPolicy: retain-until-approved
~~~

Developer không gửi <code>VPC</code>, <code>subnet</code>, provider account hoặc backup job ID. Những thứ này là **lựa chọn thực hiện** của nền tảng. Đồng thời, các yêu cầu tương thích, phân loại dữ liệu và chính sách xóa vẫn hiện rõ để platform kiểm chứng.

### 6.2. Bảng chuyển đổi ở lớp triển khai

| Ý định | Cách thực hiện ở provider A (ví dụ) | Cách thực hiện ở provider B (ví dụ) | Kiểm tra tính tương đương |
| --- | --- | --- | --- |
| PostgreSQL major version 16 | Chọn dịch vụ PostgreSQL managed có version được hỗ trợ | Chọn dịch vụ PostgreSQL managed tương ứng | Engine/version thực tế, extension và giới hạn |
| Class <code>business-critical</code> | Cấu hình HA/backup/monitoring theo gói nền tảng | Cấu hình HA/backup/monitoring tương ứng | Recovery test, khả năng failover, SLO và support |
| 100 GiB tối thiểu | Chọn mức storage có thể cấp và tăng theo policy | Chọn cấu hình có mức storage đáp ứng | Dung lượng quan sát, quota, chi phí |
| <code>confidential</code> | Cấu hình encryption, network, access policy | Cấu hình kiểm soát tương đương | Phân quyền và điều kiện tuân thủ |
| <code>approved-region-group</code> | Chọn region được tổ chức cho phép | Chọn location phù hợp | Vị trí thực tế và data residency |
| Chỉ booking-api được sử dụng | Tạo identity/secret ref và network rule | Tạo identity/secret ref và rule tương ứng | Kiểm tra binding thực và quyền tối thiểu |

Bảng **không khẳng định** các dịch vụ của hai cloud hoàn toàn tương đương. Có thể khác ở extension PostgreSQL, replication, giới hạn connection, failover, API, loại backup, chi phí, độ trễ và behavior khi bảo trì. Mỗi class cần xác định **hợp đồng thấp nhất có thể bảo đảm**, hoặc chia class khi không đạt cùng semantics.

### 6.3. Khi nào provider không đáp ứng được intent?

Ví dụ một provider không cung cấp PostgreSQL major version được yêu cầu trong region hợp lệ. Platform có ba lựa chọn có thể biện minh:

1. **Từ chối có giải thích:** “production tại vùng được phép chưa hỗ trợ PostgreSQL 16; hãy chọn phiên bản được hỗ trợ hoặc yêu cầu ngoại lệ”.
2. **Đề xuất class/placement hợp lệ khác:** chỉ áp dụng nếu developer có quyền chọn và đã được giải thích tác động.
3. **Yêu cầu phê duyệt ngoại lệ:** khi thực sự cần thay ranh giới, phiên bản hoặc nhà cung cấp, có lý do và người chịu trách nhiệm.

Platform **không được âm thầm đổi version** hoặc chuyển dữ liệu sang region ngoài ràng buộc. Tương tự, nếu class yêu cầu khả năng khôi phục mà provider không chứng minh được, workflow phải báo **unsatisfiable intent**.

## 7. Năng lực provider: lập bảng khả năng trước khi lập kế hoạch

Một lỗi phổ biến là ghi logic “mỗi database = một dịch vụ managed database bất kỳ” rồi bắt đầu provision. Cách này bỏ qua sự khác nhau về tính năng, quota và hạn chế theo vùng.

Platform nên quản lý **capability catalog** cho từng backend và môi trường:

~~~yaml
# Bản ghi khả năng giả định; không phải schema của cloud provider
apiVersion: platform.example/v1
kind: ProviderCapability
metadata:
  name: database-backend-a
spec:
  workloadType: relational-database
  engines:
    postgresql:
      majorVersions: ["15", "16"]
  serviceClasses:
    - standard
    - business-critical
  allowedEnvironmentClasses:
    - non-production
    - production
  supportFlags:
    automatedBackup: true
    highAvailability: true
    privateNetworking: true
  regions:
    - region-approved-a
  status:
    observedAt: "2026-11-20T00:00:00Z"
~~~

Trong thực tế, capability có thể thay đổi theo provider account, region, API version, quota hoặc giai đoạn rollout. Một **capability flag** là thông tin đầu vào của planner, chưa đủ làm bằng chứng hoàn thành cam kết. Ví dụ <code>automatedBackup: true</code> phải được kiểm chứng bằng cấu hình thực tế và thử nghiệm phục hồi thích hợp.

### 7.1. Phân loại mức độ hỗ trợ

- **Supported:** nền tảng đã kiểm thử và chấp nhận vận hành theo class công bố.
- **Preview/limited:** có giới hạn, chỉ được dùng trong phạm vi cụ thể.
- **Unsupported:** có thể provider có tính năng nhưng IDP chưa có khả năng cung cấp hoặc bảo vệ.
- **Unavailable now:** bình thường được hỗ trợ nhưng hiện thiếu quota, region bị hạn chế hoặc provider đang gặp sự cố.

Nhờ tách **khả năng đã được chứng nhận** khỏi **tình trạng cấp phát tức thời**, portal có thể hiển thị lựa chọn chính xác thay vì đưa developer vào một workflow chắc chắn thất bại.

### 7.2. Placement là một quyết định có ràng buộc

Planner chọn vị trí thực hiện từ:

- Environment và tenant của yêu cầu.
- Phân loại dữ liệu, yêu cầu cư trú dữ liệu, chính sách mạng và IAM.
- Version/semantics tương thích.
- Capability và quota hiện có.
- Đặc tính vận hành: latency, sẵn sàng, khả năng phục hồi, khả năng theo dõi.
- Ngân sách, cost center và giới hạn sử dụng.
- Sở thích ưu tiên nếu được phép, cùng lý do ra quyết định.

Nếu có nhiều phương án hợp lệ, planner có thể dùng tiêu chí tối ưu hóa như chi phí hoặc độ trễ. Nhưng **không được tối ưu hóa bằng cách bỏ qua constraint bắt buộc**. Mỗi quyết định placement nên có reason code và đủ metadata để giải thích hoặc audit.

## 8. Thực thi từ intent đến resource instance

Một workflow cấp phát database thường có nhiều bước bất đồng bộ:

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as Self-service API
    participant Catalog as Catalog
    participant Policy as Policy Engine
    participant Planner as Planner
    participant Control as Reconciler
    participant Provider as Provider Adapter
    Dev->>API: Gửi DatabaseClaim + Idempotency-Key
    API->>Policy: Kiểm tra quyền, dữ liệu, quota, môi trường
    Policy-->>API: Allowed
    API->>Catalog: Lưu desired state và operationId
    API-->>Dev: 202 Accepted + operationId
    Catalog->>Planner: Yêu cầu phương án hợp lệ
    Planner->>Provider: Kiểm tra capability/quota
    Provider-->>Planner: Các phương án đáp ứng
    Planner-->>Control: Implementation plan
    Control->>Provider: Provision resource + IAM/network
    Provider-->>Control: External ID và tiến độ
    Control->>Catalog: Lưu instance ID, observed status
    Control->>Provider: Kiểm tra readiness và binding
    Provider-->>Control: Kết quả
    Control->>Catalog: Ready hoặc Failed + reason
    Dev->>API: Tra cứu operationId
    API-->>Dev: Trạng thái, kết quả, endpoint/ref
~~~

Luồng trên minh họa một kiến trúc; hệ thống thực tế có thể gộp bước hoặc dùng event bus, GitOps, Kubernetes controller, Terraform hoặc workflow engine. Điều cốt lõi là **phân biệt lúc API chấp nhận intent và lúc backend đáp ứng xong**.

### 8.1. Tổ chức trạng thái nhất quán

Một mô hình trạng thái đơn giản cho operation:

| Phase | Ý nghĩa | Điều developer cần thấy |
| --- | --- | --- |
| <code>Accepted</code> | Yêu cầu hợp lệ và đã ghi nhận | ID yêu cầu, cách theo dõi |
| <code>Planning</code> | Đang chọn phương án đáp ứng | Constraints được xét, lý do chờ |
| <code>Provisioning</code> | Provider đang cấp phát | Tiến độ và thời gian cập nhật |
| <code>Configuring</code> | Đang áp dụng quyền, network, binding, kiểm tra | Chưa dùng được cho workload |
| <code>Ready</code> | Đã xác nhận điều kiện sử dụng | Instance ID, binding, thông tin kết nối được phép |
| <code>Failed</code> | Không đáp ứng được, có lỗi cụ thể | Reason code, bước sửa/retry |
| <code>Deleting</code> | Đang thu hồi theo policy | Tác động và trạng thái giữ dữ liệu |
| <code>Deleted</code> | Hoàn tất thu hồi hoặc đánh dấu theo retention | Bằng chứng, audit/tombstone |

Không coi tất cả bước thất bại đều có thể rollback hoàn toàn. Ví dụ provider có thể tạo database thành công nhưng thất bại khi cấu hình quyền truy cập; tài nguyên tồn tại nhưng intent **chưa Ready**. Controller cần bù trừ, tiếp tục đối soát hoặc báo yêu cầu can thiệp theo chính sách; không tạo thêm instance vô hạn mỗi lần retry.

### 8.2. Desired, planned, observed

Một mẫu phản hồi trạng thái có thể là:

~~~yaml
apiVersion: platform.example/v1
kind: DatabaseClaim
metadata:
  id: claim-7f2a
  name: booking-data
  generation: 3
spec:
  environmentRef: environment:org-rental/staging
  engine:
    family: postgresql
    majorVersion: "16"
  class: standard
status:
  observedGeneration: 3
  phase: Ready
  resourceInstanceRef: resource-instance:org-rental/ri-a125
  placement:
    backendRef: provider-backend:db-a
    region: region-approved-a
  conditions:
    - type: Provisioned
      status: "True"
      reason: ProviderConfirmed
    - type: Bound
      status: "True"
      reason: ConsumerAccessVerified
~~~

Đây là **ảnh chụp minh họa** sau khi bộ điều khiển đã hoàn thành. Phần <code>status</code> không phải nội dung người dùng được phép tùy ý gửi để tuyên bố hệ thống đã Ready; nguồn dữ liệu thực tế phải đến từ controller/provider có thẩm quyền. Nếu các kiểm tra không đồng bộ, cần ghi thời điểm và nguồn quan sát để phát hiện stale status.

## 9. Adapter: nơi chi tiết nhà cung cấp được phép xuất hiện

**Provider adapter** dịch implementation plan thành lệnh cụ thể: gọi API cloud, áp dụng IaC module, sử dụng Kubernetes operator hay cấu hình managed service.

Một giao diện adapter có thể được hiểu ở mức khái niệm:

~~~typescript
// Pseudocode minh hoa contract cua adapter, khong phai SDK co san
type Plan = {
  claimId: string;
  backendId: string;
  engine: "postgresql";
  class: "standard" | "business-critical";
  requiredVersion: string;
  placement: { region: string; networkProfile: string };
};

type ProvisionResult = {
  externalResourceId: string;
  phase: "Provisioning" | "Ready" | "Failed";
  reasonCode?: string;
};

interface DatabaseAdapter {
  checkCapabilities(plan: Plan): Promise<{ supported: boolean; reasons: string[] }>;
  provision(plan: Plan, operationId: string): Promise<ProvisionResult>;
  observe(externalResourceId: string): Promise<ProvisionResult>;
  reconcile(plan: Plan, externalResourceId: string): Promise<ProvisionResult>;
  deprovision(externalResourceId: string, policy: string): Promise<ProvisionResult>;
}
~~~

Hợp đồng này cố tình **không giả định mọi provider hỗ trợ hành vi giống nhau**. Cần chuẩn hóa reason code và lifecycle ở lớp platform, trong khi adapter lưu các chi tiết riêng.

### 9.1. Trách nhiệm của adapter

1. Ánh xạ thông số kế hoạch sang API/provider schema.
2. Xác thực capability và version trên backend được chọn.
3. Gắn tag/label để truy vết <code>claimId</code>, service, environment, owner và cost center.
4. Tạo hoặc cập nhật theo hướng idempotent, tránh resource trùng khi retry.
5. Quan sát trạng thái và trả lỗi có phân loại.
6. Bảo vệ credentials qua identity/secret management phù hợp, không nhét chúng vào catalog.
7. Hỗ trợ deprovision theo retention policy và các ràng buộc thực tế.

### 9.2. Không rò rỉ chi tiết triển khai lên API cấp cao

Nếu portal hiển thị cho mọi developer 30 trường như <code>subnetGroup</code>, <code>instanceClass</code>, <code>iamPolicyArn</code>, <code>machineType</code>, <code>clusterContext</code>, lớp trừu tượng đã mất tác dụng.

Nhưng **không có nghĩa che mọi thông tin**: developer và operator vẫn cần xem **placement đã chọn**, chi phí ước tính nếu có nguồn tin, trạng thái thực, tài liệu provider-specific khi điều tra sự cố và các giới hạn class. Những chi tiết đó thuộc **observability/advanced view** hoặc trang quản trị; chúng không phải là trường bắt buộc trong intent tiêu chuẩn.

## 10. Policy và guardrail: tự phục vụ trong ranh giới cho phép

Tách intent khỏi provider configuration chỉ hiệu quả khi có **chính sách được thực thi trước và trong lúc cấp phát**.

| Quy tắc | Vị trí hợp lý | Ví dụ |
| --- | --- | --- |
| Ai có quyền yêu cầu | API/authz | Developer chỉ tạo resource trong service được phân quyền |
| Tài nguyên nào được phép | Catalog + policy | Production chỉ dùng các class đạt chuẩn |
| Dữ liệu được đặt ở đâu | Policy + planner | Dữ liệu confidential chỉ ở region group được duyệt |
| Quota và ngân sách | Policy + inventory | Giới hạn tổng storage hoặc số instance theo team |
| Consumer được kết nối | Binding policy | Workload staging không dùng nhầm database production |
| Bí mật và mã hóa | Adapter + security controls | Sử dụng secret manager và profile encryption |
| Thu hồi tài nguyên | Lifecycle policy | Database production cần retention và phê duyệt khi xóa |

Các guardrail nên là **điều kiện có thể kiểm chứng**, không chỉ là hướng dẫn trong wiki. Self-service API cần trả **lý do bị chặn và đường sửa** để developer có thể tự hoàn thiện yêu cầu.

### 10.1. Ví dụ policy có ngữ nghĩa

~~~text
CHO PHÉP tạo DatabaseClaim khi:
  - người yêu cầu được phép thao tác trên serviceRef và environmentRef;
  - lifecycle của service cho phép tạo tài nguyên;
  - class nằm trong tập class được hỗ trợ của environment;
  - engine/version có provider đáp ứng tại placement hợp lệ;
  - data classification và data residency được tôn trọng;
  - quota và ngân sách cho phép;
  - consumerRefs hợp lệ và không vi phạm ranh giới môi trường.

Nếu thất bại:
  - không tạo tài nguyên;
  - trả code cụ thể, trường lỗi và phương án được phép;
  - lưu audit phù hợp mà không lộ thông tin của tenant khác.
~~~

Đặc biệt, một **ID tài nguyên hợp lệ không tự mang quyền truy cập**. Platform phải kiểm tra quyền khi tạo claim, truy vấn trạng thái, tạo binding, đổi class và xóa.

### 10.2. Chặn sớm và kiểm tra lại khi thực thi

Kiểm tra một lần ở portal là chưa đủ. Giữa thời điểm planning và execution, quota, policy, giá cả, capability hoặc quyền caller có thể thay đổi. Những bước nguy hiểm cần kiểm tra lại theo quy tắc phù hợp.

Ví dụ:

- Planner thấy provider hỗ trợ version 16 nhưng khi thực thi region không còn quota.
- Người dùng được phép tạo staging lúc gửi yêu cầu, nhưng sau đó service bị retired trước khi provisioning hoàn tất.
- Data classification được nâng mức bảo vệ, làm placement cũ không còn hợp lệ.

Controller cần có cách **ngừng, lập lại kế hoạch, bù trừ hoặc yêu cầu can thiệp**. Không được coi một quyết định planning cũ là giấy phép vĩnh viễn.

## 11. Tạo service và triển khai cũng là bài toán intent

Khái niệm tách ý định không chỉ áp dụng cho database. Với runtime, developer có thể muốn “một HTTP service nhận lưu lượng từ gateway và chạy trên staging”.

~~~yaml
# Vi du service deployment intent
apiVersion: platform.example/v1
kind: ApplicationDeployment
metadata:
  name: booking-api-staging
spec:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/staging
  artifact:
    imageDigest: sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  workloadClass: standard-http
  replicas:
    minimum: 2
  exposure:
    visibility: internal
    protocol: https
  resources:
    databaseClaimRef: claim:booking-data
~~~

Developer không cần gửi chart Helm, namespace, ingress controller, pod security profile hoặc cloud load balancer SKU. Golden path và control plane xử lý phần triển khai.

Tuy vậy, **định nghĩa HTTP service** phải nói rõ phạm vi bảo đảm: health check, graceful shutdown, readiness, rollback, TLS, version rollout và cách xử lý traffic. Nếu workload cần GPU, low-latency networking hoặc topology riêng, có thể cần **workload class** khác hoặc tính năng nâng cao đã được công bố.

### 11.1. Tách template khỏi runtime contract

**Template** giúp tạo scaffold ban đầu: mã nguồn, test, CI config, manifest và tài liệu. **Runtime contract** là hợp đồng lâu dài của môi trường triển khai. Một service có thể được tạo từ template hôm nay nhưng tiếp tục chạy nhiều năm khi hạ tầng phía dưới thay đổi.

Đừng để tên template hoặc cấu trúc repository trở thành ID của runtime. Cũng không nên buộc mọi thay đổi backend phải phát lại template và sửa thủ công hàng trăm repository; control plane nên chịu trách nhiệm xử lý phần có thể chuẩn hóa mà vẫn giữ tương thích.

## 12. Những điểm không nên trừu tượng hóa quá mức

Một abstraction có giá trị khi giảm gánh nặng nhận thức nhưng vẫn cho phép người dùng hiểu đúng hệ quả. Các khác biệt sau có thể làm thay đổi logic ứng dụng:

| Khác biệt | Vì sao quan trọng | Cách biểu diễn |
| --- | --- | --- |
| Queue delivery semantics | At-least-once có thể dẫn đến xử lý trùng, yêu cầu idempotency | Capability/contract rõ về delivery |
| Message ordering | Một số nghiệp vụ cần thứ tự theo key; các provider khác nhau | Thuộc tính bắt buộc hoặc class chuyên biệt |
| Transaction/isolation | Ảnh hưởng tính đúng đắn dữ liệu | Engine/version/capability công bố |
| Engine extension | Migration có thể không chạy nếu thiếu extension | Compatibility constraint và validation |
| Network latency/location | Ảnh hưởng trải nghiệm, deadline, residency | Placement constraint rõ ràng |
| Backup/restore semantics | “Có backup” không đồng nghĩa RPO/RTO nào cũng được bảo đảm | Recovery class và kiểm thử |
| Storage consistency | Ảnh hưởng cách đọc/ghi, tính nhất quán | Contract theo loại workload |
| Limits và throttling | Ứng dụng có thể gặp lỗi khi vượt ngưỡng | Quota/limit hiển thị |
| Cost model | Cùng class có thể có chi phí khác theo region/provider | Ước tính có nguồn và ngày cập nhật |

Không có một lớp trừu tượng database phổ quát nào làm biến mất mọi khác biệt. Mục tiêu thực tế là **chuẩn hóa những nhu cầu thường gặp**, **công bố những giới hạn có ảnh hưởng**, và **hướng các trường hợp đặc biệt sang đường xử lý được kiểm soát**.

### 12.1. Portability có ba mức

Cần phân biệt:

1. **Portable intent:** cùng một yêu cầu có thể được phân tích và đánh giá bởi nhiều backend.
2. **Portable deployment workflow:** các backend đều có thể đáp ứng qua cùng API và quan sát tiến độ nhất quán.
3. **Portable data/application:** dữ liệu, behavior, extension, topology và downtime khi chuyển provider đáp ứng yêu cầu thực tế.

Đạt mức 1 **không chứng minh** mức 3. Ví dụ, cùng một claim PostgreSQL trên hai cloud không bảo đảm mọi extension và chiến lược backup hoàn toàn tương thích. Nếu portability là mục tiêu sản phẩm, cần có **bài kiểm thử hợp đồng**, quy trình migration và tài liệu về các khả năng còn thiếu.

### 12.2. Khi nào nên cho người dùng chọn provider?

Một số trường hợp có lý do nghiệp vụ hoặc kỹ thuật rõ:

- Hợp đồng khách hàng yêu cầu hạ tầng hoặc region cụ thể.
- Dịch vụ phụ thuộc khả năng đặc thù của provider.
- Chi phí hoặc độ trễ khác biệt đáng kể và người dùng được phép quyết định.
- Cần thí nghiệm tính năng mới của một backend chưa thuộc golden path chính.

Khi đó có thể dùng **placement preference** hoặc **advanced class** trong một danh sách được chính sách cho phép. Chọn provider không có nghĩa cho phép gửi trực tiếp mọi tham số provider hoặc bỏ qua bảo vệ.

## 13. Cơ chế escape hatch và ngoại lệ có thời hạn

Nếu mọi yêu cầu đặc biệt đều bị cấm, developer có xu hướng tự tạo hạ tầng ngoài IDP. Nếu mọi yêu cầu đều có thể truyền raw Terraform/cloud parameters, mô hình tài nguyên mất tính nhất quán. Cần một **escape hatch có quản trị**.

Ví dụ:

~~~yaml
# Minh hoa yeu cau ngoai le
apiVersion: platform.example/v1
kind: PlatformExceptionRequest
metadata:
  name: booking-db-extension
spec:
  claimRef: claim:org-rental/booking-data
  reason: "Can extension duoc business-critical class chua ho tro"
  requestedCapability: postgresql-extension-x
  requestedEnvironmentRef: environment:org-rental/production
  ownerTeamRef: team:org-rental/team-rentals
  expiresAt: "2027-03-31T00:00:00Z"
  fallbackPlanRef: docs:booking-db-extension-migration
~~~

Workflow nên:

1. Thu thập nhu cầu và lý do rõ ràng.
2. Kiểm tra security, dữ liệu, chi phí, vận hành và compatibility.
3. Xác định người phê duyệt có thẩm quyền.
4. Hạn chế phạm vi theo service/environment/capability và thời hạn nếu phù hợp.
5. Gắn ngoại lệ với resource instance, audit và kế hoạch loại bỏ hoặc chuẩn hóa.
6. Theo dõi mức sử dụng ngoại lệ để quyết định có nên nâng cấp sản phẩm nền tảng.

Một trường hợp ngoại lệ xuất hiện ở nhiều team có thể là **tín hiệu thiếu năng lực sản phẩm**, không chỉ là “developer đi sai golden path”. Platform team nên tổng hợp các yêu cầu này để ưu tiên roadmap.

## 14. Thiết kế API: phản hồi rõ ràng khi không thể đáp ứng

Khi yêu cầu không khả thi, developer cần biết **bị chặn ở đâu** và **điều gì có thể thay đổi**. Ví dụ:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json

{
  "code": "CAPABILITY_UNAVAILABLE",
  "message": "Không có backend đã được phê duyệt đáp ứng PostgreSQL 16 ở vùng dữ liệu được yêu cầu.",
  "field": "spec.engine.majorVersion",
  "requestId": "req-7f2a",
  "details": {
    "environment": "production",
    "requiredCapability": "postgresql-16",
    "constraint": "approved-region-group"
  },
  "nextActions": [
    "Xem các phiên bản hỗ trợ của production",
    "Yêu cầu đánh giá ngoại lệ nếu không thể thay đổi ứng dụng"
  ]
}
~~~

Đây là **hợp đồng minh họa**, không phải mẫu lỗi của một sản phẩm cụ thể. Trước khi trả chi tiết về hạ tầng cần kiểm tra caller có quyền xem hay không. Mã lỗi máy đọc được giúp portal cung cấp gợi ý, còn thông điệp ngôn ngữ tự nhiên giúp developer tự xử lý.

### 14.1. Idempotency và ngăn cấp trùng

Khi developer gửi lại yêu cầu sau timeout, platform không được tạo database thứ hai chỉ vì HTTP request thứ nhất không có phản hồi. API có thể nhận <code>Idempotency-Key</code> gắn với caller, payload và một phạm vi/thời hạn được công bố. Cùng key và cùng payload trả lại cùng operation hoặc kết quả logic; cùng key với payload khác phải báo xung đột.

Ở phía adapter, operation ID/correlation ID nên giúp tìm tài nguyên đã tạo, tránh retry “blindly” khi provider có thể đã hoàn thành thao tác dù API mất kết nối.

### 14.2. Thay đổi intent và tác động đến resource đang có

Một số thay đổi có thể được áp dụng tại chỗ (tăng dung lượng trong giới hạn, thay tham số được phép); một số cần migration hoặc cấp mới (đổi engine family, region cư trú dữ liệu hoặc class không tương thích).

Trước khi áp dụng, control plane nên cho biết:

- **Phạm vi thay đổi:** cấu hình, restart, rollout, replacement, data migration.
- **Tác động dự kiến:** downtime, thời gian, chi phí, thay đổi quyền truy cập.
- **Điều kiện bắt buộc:** backup, approval, change window, chạy kiểm thử.
- **Rollback/compensation:** làm gì nếu một bước thành công còn bước sau thất bại.

Không nên coi mọi thao tác <code>PATCH spec</code> là một cập nhật nhỏ không tác động dữ liệu.

## 15. Drift, vòng đời và tránh “lệch” giữa mong muốn và thực tế

Một resource có thể bị sửa trực tiếp trong cloud console sau khi IDP tạo. Đó là **drift** giữa desired state và observed state.

Ví dụ developer yêu cầu class <code>standard</code> theo policy, nhưng operator tạm thời tắt backup ngoài hệ thống để xử lý sự cố. Nếu không có đối soát, catalog vẫn hiển thị <code>Ready</code> dù yêu cầu backup không được đáp ứng.

### 15.1. Bộ điều khiển cần làm gì?

- Đọc desired state có version/generation.
- Quan sát cấu hình thực tế của provider và ghi timestamp/source.
- So sánh những thuộc tính có thể kiểm chứng trong hợp đồng.
- Nếu lệch, quyết định **tự sửa**, **cảnh báo**, **chặn thay đổi mới** hoặc **yêu cầu operator** theo mức rủi ro.
- Ghi condition và reason code, tránh hiển thị Ready nếu hợp đồng sử dụng chưa được đáp ứng.
- Dùng reconciliation loop có giới hạn retry và backoff, tránh tạo thay đổi liên tục khi provider không sẵn sàng.

**Không tự động “sửa drift” bất chấp mọi trường hợp.** Thao tác sửa lại một cấu hình đang được dùng để ứng cứu sự cố có thể nguy hiểm. Những thay đổi đụng tới dữ liệu, mạng hoặc phục hồi cần policy về phê duyệt và thời điểm áp dụng.

### 15.2. Deprovision cũng là intent

Người dùng có thể yêu cầu “không còn cần database staging”. Platform không nên diễn giải thành “DELETE ngay instance provider” nếu có binding hoạt động, retention hoặc tài nguyên được chia sẻ.

~~~mermaid
flowchart TD
    REQ["Yêu cầu hủy DatabaseClaim"] --> OWN["Xác thực quyền và environment"]
    OWN --> DEPS["Kiểm tra binding/consumer"]
    DEPS --> ACTIVE{"Còn consumer hoạt động?"}
    ACTIVE -->|"Có"| BLOCK["Chặn và đề xuất tháo binding/migration"]
    ACTIVE -->|"Không"| KEEP["Kiểm tra backup, retention, policy"]
    KEEP --> APPROVE{"Đủ điều kiện xóa?"}
    APPROVE -->|"Không"| HOLD["Chờ phê duyệt hoặc thời hạn giữ dữ liệu"]
    APPROVE -->|"Có"| EXEC["Adapter deprovision theo operationId"]
    EXEC --> VERIFY["Quan sát provider và lưu audit/tombstone"]
~~~

Service catalog cần biết liên kết giữa **Resource logic → Claim → ResourceInstance → Binding → Deployment** để tính đúng tác động. Đây là một lợi ích quan trọng của việc tách ý định khỏi thể hiện: người dùng hủy **nhu cầu sử dụng**, còn platform kiểm soát **việc thu hồi có an toàn hay không**.

## 16. Vận hành sản phẩm nền tảng và quản lý phiên bản

Một contract trừu tượng trở thành **sản phẩm nội bộ** khi có đội ngũ chịu trách nhiệm, SLA hỗ trợ, tài liệu và chính sách nâng cấp.

### 16.1. Phân công trách nhiệm

| Chủ thể | Trách nhiệm |
| --- | --- |
| **Developer/service owner** | Khai báo đúng nhu cầu ứng dụng, dữ liệu và consumer |
| **Platform product owner** | Định nghĩa class, giới hạn, tài liệu, phiên bản hợp đồng và trải nghiệm tự phục vụ |
| **Policy/security owner** | Định nghĩa ranh giới quyền, residency, bảo mật và ngoại lệ |
| **Platform operator** | Vận hành backend/adapter, capacity, backup, quan sát và xử lý sự cố hạ tầng |
| **Provider/vendor** | Cung cấp dịch vụ/API theo phạm vi hợp đồng hoặc trách nhiệm đã thống nhất |

Nếu provider gây lỗi, developer cần tìm được **support route của platform product**, còn platform chịu trách nhiệm điều phối với nhà cung cấp khi thích hợp. Không chuyển mọi developer thành người phải trực tiếp hiểu hoặc xử lý ticket provider.

### 16.2. Phiên bản hóa hợp đồng

API có thể chuyển từ <code>platform.example/v1</code> sang <code>v2</code> khi đổi ý nghĩa trường hoặc loại bỏ class cũ. Cần:

1. Công bố cấu trúc và semantics của từng version.
2. Xác định thay đổi tương thích và thay đổi phá vỡ hợp đồng.
3. Cung cấp conversion/migration hoặc thời gian hỗ trợ đồng thời.
4. Phân biệt nâng cấp **adapter nội bộ** với thay đổi **developer-facing contract**.
5. Cho phép manifest và template cũ chạy trong khoảng hỗ trợ đã công bố.
6. Quan sát những service còn dùng contract/class cũ trước khi ngừng hỗ trợ.

Không nên tự động coi việc đổi provider làm lý do tăng major version của API. Nếu hành vi contract không đổi, đây thường là công việc nội bộ. Ngược lại, đổi semantics của queue hoặc class làm ảnh hưởng ứng dụng phải được thể hiện như thay đổi hợp đồng ngay cả khi vẫn dùng cùng provider.

### 16.3. Giới hạn năng lực được công bố

Một product database nên nói rõ:

- Các engine/version có sẵn và nơi có thể sử dụng.
- Mức tài nguyên và quy tắc mở rộng.
- Các cơ chế backup/restore và giới hạn được kiểm chứng.
- Cách tạo binding, danh tính workload và quản lý secret.
- Chi phí hoặc phương pháp ước lượng có thể xem.
- Điều kiện xóa, retention, chuyển owner và chuyển môi trường.
- Support route, runbook và cách báo lỗi khi self-service thất bại.

Tài liệu phải được cập nhật khi adapter và provider thay đổi. Developer có thể quan sát **cam kết của platform**, không cần học toàn bộ nguyên lý provider để dùng chức năng thông thường.

## 17. Đo hiệu quả của việc tách intent khỏi provider

Một abstraction thành công phải giảm thời gian và rủi ro thực tế, không chỉ giảm số trường trong form.

| Chỉ số | Gợi ý đo lường | Điều phản ánh |
| --- | --- | --- |
| **Time to usable resource** | Từ request được tiếp nhận đến khi resource có thể sử dụng | Tốc độ self-service |
| **First-time success rate** | % yêu cầu hợp lệ hoàn thành mà không cần can thiệp thủ công | Độ tin cậy của workflow |
| **Provider-specific exposure** | Số trường/khái niệm provider bắt buộc developer biết | Mức gánh nặng nhận thức |
| **Policy rejection clarity** | % lỗi có reason code và đường khắc phục khả dụng | Khả năng tự sửa |
| **Escape hatch rate** | % yêu cầu dùng ngoại lệ, phân theo nguyên nhân | Thiếu hụt trong platform product |
| **Backend migration effort** | Khối lượng thay đổi vào service/repository khi thay backend | Độ ổn định của contract |
| **Resource drift rate** | % instance lệch điều kiện hợp đồng đang có | Chất lượng đối soát |
| **Orphan resource rate** | % resource không truy ra claim, owner hoặc consumer | Khả năng quản trị và chi phí |
| **Developer satisfaction** | Phản hồi sau hành trình tạo/cấp/triển khai | Trải nghiệm người dùng thực |
| **Time to diagnose failure** | Thời gian từ thất bại đến xác định được nguyên nhân | Chất lượng status/observability |

Không nên xem **số lượng request tạo tài nguyên** là thước đo duy nhất. Có thể hệ thống tạo nhiều tài nguyên nhưng khiến developer mất hàng giờ đi tìm subnet, role hoặc fix lỗi không rõ ràng. Kết hợp metrics với quan sát quy trình và phỏng vấn để cải thiện golden path.

## 18. Sai lầm thường gặp và cách khắc phục

| Sai lầm | Hệ quả | Hướng sửa |
| --- | --- | --- |
| Đổi tên biểu mẫu cloud thành “self-service” | Developer vẫn phải hiểu provider internals | Thiết kế intent theo năng lực và môi trường |
| Ẩn mọi khác biệt provider | Lỗi ngữ nghĩa, hứa cam kết không đáp ứng | Công bố capability, giới hạn và kiểm thử hợp đồng |
| Nhét tất cả lựa chọn vào một class <code>standard</code> | Class quá mơ hồ, behavior không ổn định | Productize các class theo nhu cầu thực |
| Platform tự chọn region bỏ qua residency | Vi phạm chính sách dữ liệu | Placement constraint bắt buộc, kiểm tra thực tế |
| Coi API 202 là tài nguyên Ready | Pipeline/developer sử dụng resource chưa sẵn sàng | Operation ID, desired/observed, conditions |
| Retry yêu cầu tạo mà không có idempotency | Nhiều database trùng và phát sinh chi phí | Request key, operation ID, kiểm tra external ID |
| Cho status chỉnh tay qua manifest | Catalog không còn phản ánh provider | Controller sở hữu observed state |
| Binding chỉ dựa vào string endpoint | Khó kiểm soát quyền và vòng đời | Binding tới resource instance ID theo policy |
| Mọi ngoại lệ đều phải qua ticket vô thời hạn | Developer dựng shadow infrastructure | Escape hatch có phê duyệt, phạm vi và thời hạn |
| Tự động sửa mọi drift ngay lập tức | Có thể phá vỡ xử lý sự cố hoặc migration | Phân loại rủi ro, hỗ trợ maintenance/approval |
| Không có đường xóa hoặc retention | Tài nguyên mồ côi, chi phí tăng | Deprovision workflow và kiểm tra reverse dependency |
| Đổi backend nhưng không kiểm tra tương thích | Ứng dụng hỏng sau “thay đổi trong suốt” | Conformance tests và kế hoạch di chuyển |

## 19. Thực hành: thiết kế self-service Database Product

**Bối cảnh:** nhóm <code>team-rentals</code> quản lý service <code>booking</code> gồm <code>booking-api</code> và <code>booking-worker</code>. Nhóm muốn tự tạo PostgreSQL cho staging và production. Đội platform có hai backend: một managed database trên cloud và một dịch vụ PostgreSQL được vận hành nội bộ. Production có giới hạn cư trú dữ liệu; staging ưu tiên chi phí thấp. Nền tảng cần hỗ trợ service catalog, template, API tự phục vụ và triển khai an toàn.

### 19.1. Yêu cầu

1. Xác định **các trường intent** mà developer được chọn và **các trường provider** mà platform tự quyết định.
2. Định nghĩa ít nhất hai **database class** với hành vi, giới hạn và tài liệu cần công bố.
3. Đề xuất **capability matrix** cho hai backend: engine/version, HA, backup, network, region, quotas.
4. Viết manifest <code>DatabaseClaim</code> cho booking staging, có serviceRef, environmentRef, class, storage và consumer.
5. Giải thích cách planner chọn backend khi staging ưu tiên chi phí và production bắt buộc data residency.
6. Vẽ hoặc mô tả workflow từ <code>Accepted</code> đến <code>Ready</code>, gồm validation, provisioning, binding và observed state.
7. Thiết kế phản hồi khi provider cloud không hỗ trợ version mà ứng dụng yêu cầu tại region hợp lệ.
8. Nêu các kiểm tra trước khi xóa database production hoặc chuyển dữ liệu sang backend khác.
9. Chọn ba chỉ số để theo dõi chất lượng sản phẩm nền tảng và ma sát developer.

### 19.2. Một phương án tham khảo

**Ranh giới intent:** developer chọn engine/version tương thích, environment, service class, storage tối thiểu, phân loại dữ liệu, consumer và chính sách xóa. Platform chọn backend, cluster/region trong danh sách được phép, network profile, identity, backup implementation, IaC module và resource SKU.

**Class:** <code>sandbox</code> cho dữ liệu thử nghiệm có TTL và quota nhỏ; <code>business-critical</code> cho ứng dụng quan trọng có các yêu cầu HA, giám sát, backup/restore và support được công bố. Không tự gán SLO/RTO/RPO bằng nhãn; cần điều kiện định lượng được tổ chức phê duyệt và kiểm chứng.

**Capability matrix:** mỗi backend công bố PostgreSQL versions, class đã chứng nhận, HA/backup, networking và region/cluster được phép. Planner loại backend không đáp ứng constraint trước, sau đó tối ưu các phương án còn lại.

**Staging claim:**

~~~yaml
apiVersion: platform.example/v1
kind: DatabaseClaim
metadata:
  name: booking-data
  tenant: org-rental
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/staging
  engine:
    family: postgresql
    majorVersion: "16"
  class: sandbox
  capacity:
    minStorageGiB: 20
  data:
    classification: synthetic
  access:
    consumerRefs:
      - component:org-rental/booking-api
~~~

**Thực thi:** API kiểm tra quyền/policy và cấp operation ID; planner chọn backend hợp lệ; adapter tạo resource; controller quan sát instance, thiết lập quyền truy cập và xác nhận binding; catalog hiển thị observed state. Nếu provider không đáp ứng version/residency, trả reason code rõ và gợi ý phương án hợp lệ.

**Xóa và di chuyển:** truy vấn binding còn sử dụng, owner, retention, snapshot/backup, khả năng restore, thời gian gián đoạn và ảnh hưởng dữ liệu. Cấp instance mới với ID mới khi cần; không mặc định di chuyển database “trong suốt” chỉ vì hai backend cùng hỗ trợ PostgreSQL.

**Đo hiệu quả:** time to usable resource, first-time success rate và escape hatch rate là một bộ chỉ số khởi đầu. Có thể bổ sung developer satisfaction để hiểu các lỗi mà số liệu hệ thống không cho thấy.

### 19.3. Câu hỏi tự kiểm tra

**Câu 1.** Developer yêu cầu PostgreSQL 16. Đây có phải chi tiết provider nên bị ẩn?  
**Gợi ý:** Không nhất thiết. Version có thể là ràng buộc tương thích ứng dụng; platform phải xác minh khả năng đáp ứng.

**Câu 2.** Provider A và B đều có chức năng “automated backup”. Có thể kết luận cùng một RPO không?  
**Gợi ý:** Không. Cần kiểm tra semantics, chính sách backup, khả năng restore và bằng chứng thử nghiệm.

**Câu 3.** API trả 202 Accepted sau khi nhận claim. Database đã dùng được chưa?  
**Gợi ý:** Chưa chắc. Chỉ khi provisioning, configuration và binding được xác nhận theo readiness contract.

**Câu 4.** Đổi cloud provider có bắt buộc đổi service ID và resource logic ID không?  
**Gợi ý:** Không nếu nhu cầu logic giữ nguyên. Resource instance mới cần ID riêng; dữ liệu và binding có quy trình di chuyển.

**Câu 5.** Nếu staging deployment muốn dùng resource instance production, hệ thống phải làm gì?  
**Gợi ý:** Kiểm tra policy, môi trường và phân loại dữ liệu, thường phải từ chối nếu không có ngoại lệ được cho phép.

**Câu 6.** Vì sao một bộ trường raw provider override cho mọi user không phải giải pháp lý tưởng?  
**Gợi ý:** Nó buộc người dùng hiểu hạ tầng, làm khó validation, tăng chi phí vận hành và phá vỡ tính nhất quán của golden path.

**Câu 7.** Khi provider thiếu quota sau khi kế hoạch đã chọn xong, có nên âm thầm chuyển sang region bất kỳ?  
**Gợi ý:** Không. Chỉ lập kế hoạch lại trong phạm vi ràng buộc được phép, hoặc trả trạng thái/lý do cần xử lý.

**Câu 8.** Cơ chế nào giúp tránh tạo database trùng khi người dùng retry do mất mạng?  
**Gợi ý:** Idempotency key, operation ID và reconciliation có khả năng đối chiếu external resource ID.

## 20. Ghi nhớ

Tách **ý định người dùng** khỏi **chi tiết triển khai nhà cung cấp** không có nghĩa biến hạ tầng thành hộp đen. Nó tạo một **hợp đồng sản phẩm ổn định**, nơi developer khai báo năng lực, khả năng tương thích, mức phục vụ và ràng buộc có ý nghĩa; platform chịu trách nhiệm giải quyết lựa chọn provider, thực thi an toàn và công bố trạng thái có thể kiểm chứng.

Mô hình này thành công khi gắn với **ID và quan hệ tài nguyên**, **capability catalog**, **policy engine**, **planner**, **adapter**, **desired/observed state**, **binding có kiểm soát** và **quy trình vòng đời rõ ràng**. Nhờ đó, service catalog phản ánh đúng dịch vụ và tài nguyên, template sinh ra yêu cầu chuẩn, self-service API có thể tự động cấp phát và triển khai, còn các golden path giảm tải kiến thức hạ tầng cần có ở mỗi developer. Đội platform đồng thời có dữ liệu để vận hành, kiểm soát chi phí và đo lường xem trải nghiệm nhà phát triển đang thực sự được cải thiện hay chưa.
