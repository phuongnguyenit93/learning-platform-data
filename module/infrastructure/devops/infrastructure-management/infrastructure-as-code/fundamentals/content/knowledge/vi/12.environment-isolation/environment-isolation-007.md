# Tài nguyên dùng chung và trách nhiệm của từng môi trường

Một hệ thống IaC thường có nhiều môi trường như development, testing, staging và production. Các môi trường này cần một số nền tảng giống nhau, nhưng phải được kiểm soát độc lập để một thay đổi thử nghiệm không làm gián đoạn dịch vụ thật hoặc làm lộ dữ liệu production.

Bài toán không chỉ là tạo các thư mục riêng. Cần xác định tài nguyên nào thuộc riêng từng môi trường, tài nguyên nào được chia sẻ, ai chịu trách nhiệm quản lý chúng và cách các môi trường kết nối với nhau. Một ranh giới tốt giúp giới hạn phạm vi ảnh hưởng, phân quyền đúng và cho phép phát hành thay đổi có kiểm soát.

Bài viết sử dụng Terraform và các nền tảng cloud để minh họa. Các nguyên tắc về cô lập, quyền sở hữu và luồng promotion cũng áp dụng cho những công cụ IaC khác.

## 1. Cô lập môi trường có nghĩa là gì?

Cô lập môi trường (environment isolation) là thiết kế các ranh giới kỹ thuật và vận hành để hoạt động trong một môi trường không gây ảnh hưởng ngoài dự kiến đến môi trường khác.

Một môi trường thường có các thành phần:

- Tài khoản, subscription, project hoặc tenant cloud.
- Danh tính và quyền triển khai.
- Mạng, subnet, route, firewall và endpoint.
- Tài nguyên compute, storage, database và dịch vụ ứng dụng.
- State hoặc dữ liệu quản lý triển khai.
- Cấu hình, biến, bí mật và chứng thư.
- Log, metric, cảnh báo và dữ liệu kiểm toán.
- Pipeline, phê duyệt và quy trình phục hồi.

Cô lập không nhất thiết có nghĩa mọi thành phần phải được nhân bản hoàn toàn. Một số dịch vụ nền tảng có thể được chia sẻ nếu có ranh giới truy cập, trách nhiệm sở hữu và cơ chế sử dụng rõ ràng. Điều cần tránh là một môi trường có thể vô tình sửa, xóa hoặc đọc dữ liệu của môi trường khác.

Có thể hình dung các ranh giới chính như sau:

~~~mermaid
flowchart TB
    ORG["Tổ chức / Control Plane"]
    SHARED["Nền tảng dùng chung có kiểm soát"]
    ORG --> SHARED
    SHARED --> DEV["Development"]
    SHARED --> STG["Staging"]
    SHARED --> PROD["Production"]
    DEV --- DEVNET["Mạng, state, danh tính và dữ liệu riêng"]
    STG --- STGNET["Mạng, state, danh tính và dữ liệu riêng"]
    PROD --- PRODNET["Mạng, state, danh tính và dữ liệu riêng"]
~~~

Mỗi môi trường có ranh giới riêng cho những thành phần cần được bảo vệ. Các dịch vụ dùng chung cung cấp năng lực nền tảng qua giao diện được kiểm soát.

## 2. Vì sao cần cô lập các môi trường?

### Giới hạn phạm vi ảnh hưởng

Một lỗi trong file biến development, một plan sai hoặc một thao tác apply nhầm không nên có khả năng xóa database production. Tách tài khoản, state, danh tính và pipeline giúp giảm phạm vi ảnh hưởng khi có lỗi.

### Bảo vệ dữ liệu

Production có thể chứa dữ liệu cá nhân, dữ liệu giao dịch hoặc thông tin kinh doanh nhạy cảm. Development và testing thường cần dữ liệu mô phỏng hoặc đã được khử định danh. Tách môi trường giúp giới hạn người và workload có thể truy cập dữ liệu thật.

### Kiểm soát quyền

Nhóm phát triển có thể cần quyền triển khai vào development nhưng không cần quyền ghi production. Nhóm vận hành hoặc pipeline production có thể được cấp quyền riêng, chỉ dùng trong bước triển khai đã phê duyệt.

### Thử nghiệm thay đổi có kiểm soát

Staging có thể phản ánh kiến trúc production ở quy mô phù hợp để kiểm tra phiên bản ứng dụng, cấu hình và quy trình triển khai. Nhóm có thể phát hiện lỗi trước khi promotion sang production.

### Quản lý chi phí và vòng đời

Development có thể tự động tắt ngoài giờ, dùng tài nguyên nhỏ hoặc được tạo lại thường xuyên. Production thường cần tính sẵn sàng, backup, giám sát và quy trình thay đổi chặt hơn. Tách môi trường giúp áp dụng chính sách phù hợp với từng vòng đời.

## 3. Phân loại tài nguyên riêng và tài nguyên dùng chung

Không phải tài nguyên nào cũng nên được nhân bản, và cũng không nên chia sẻ mọi thứ chỉ để giảm chi phí.

**Tài nguyên riêng của môi trường** thường gồm:

- Database và dữ liệu ứng dụng.
- Compute phục vụ workload của môi trường.
- Network segment, security group hoặc firewall rule riêng.
- Secret, certificate và key phục vụ ứng dụng.
- State của root configuration quản lý môi trường.
- Log và alert có chứa dữ liệu hoặc quyền truy cập đặc thù.
- DNS record, queue, bucket hoặc storage chứa dữ liệu riêng.

**Tài nguyên có thể dùng chung** thường gồm:

- Hệ thống quản lý danh tính tổ chức hoặc dịch vụ SSO.
- Container registry hoặc kho artifact có phân quyền theo repository.
- Hệ thống quản lý bí mật tập trung với policy theo môi trường.
- Nền tảng CI runner hoặc hệ thống build.
- Dịch vụ log tập trung nhận dữ liệu từ nhiều môi trường.
- DNS zone cấp tổ chức, nếu quyền tạo và sửa record được phân tách.
- Dịch vụ kết nối mạng trung tâm hoặc hub network.
- Công cụ policy, inventory và giám sát tập trung.

Bảng sau giúp đặt câu hỏi trước khi quyết định chia sẻ:

| Loại tài nguyên | Thường nên tách | Có thể chia sẻ khi |
|---|---|---|
| Database và dữ liệu ứng dụng | Mỗi môi trường có database hoặc schema và dữ liệu riêng | Có dịch vụ dữ liệu đa tenant với cô lập và kiểm soát đã được thiết kế rõ |
| Compute workload | Tách theo môi trường | Nền tảng compute có namespace, quota và policy cô lập phù hợp |
| Network | Tách segment và rule theo môi trường | Có hub/spoke, route và firewall được kiểm soát |
| State IaC | Tách theo root configuration và môi trường | Không nên dùng chung một state cho các môi trường có vòng đời hoặc quyền khác nhau |
| Container registry | Có thể dùng chung registry | Phân quyền repository, tag/digest và promotion được kiểm soát |
| Secret manager | Có thể dùng chung dịch vụ | Secret path, key, role và policy được tách theo môi trường |
| Logging | Có thể dùng chung nền tảng thu thập | Tenant, index, quyền đọc và thời hạn lưu giữ được phân tách |
| CI/CD | Có thể dùng chung nền tảng | Credential, runner permission, approval và deployment target được cô lập |

Một tài nguyên dùng chung vẫn cần có chủ sở hữu và chính sách thay đổi. “Dùng chung” không có nghĩa mọi nhóm đều có quyền quản trị.

## 4. Chọn mức cô lập: tài khoản, project, network hay namespace?

Cô lập có nhiều mức. Mức phù hợp phụ thuộc độ nhạy dữ liệu, yêu cầu tuân thủ, blast radius và khả năng vận hành.

### Tách tài khoản hoặc subscription

Tách account, subscription hoặc project là một ranh giới mạnh cho nhiều tổ chức. Nó giúp phân tách:

- Quyền IAM và danh tính triển khai.
- Quota và billing.
- Network và tài nguyên.
- Policy tổ chức.
- Audit log và phạm vi quản trị.

Ví dụ, AWS Organizations có thể tổ chức account riêng cho development, staging, production và shared services. Azure có thể dùng subscription riêng; Google Cloud có thể dùng project riêng trong cùng organization hoặc folder.

Cách này tăng mức cô lập nhưng cũng cần quản lý nhiều account, quota, network connection, policy và quy trình vận hành hơn. Nhóm nên chuẩn hóa cách cấp account và role bằng IaC hoặc nền tảng quản trị tập trung.

### Tách network

Nếu các môi trường cùng nằm trong một account hoặc project, có thể tách VPC/VNet, subnet, route table, firewall rule và security group. Cần kiểm tra cả đường đi vào lẫn đường đi ra, bao gồm peering, transit gateway, VPN, private endpoint và DNS.

Chỉ tạo subnet riêng chưa đủ nếu route vẫn cho phép môi trường development truy cập database production. Network isolation cần được xác minh bằng rule và kiểm thử kết nối thực tế.

### Tách cluster hoặc namespace

Trong Kubernetes, namespace giúp phân chia workload và tên tài nguyên trong cùng cluster. Có thể bổ sung RBAC, NetworkPolicy, ResourceQuota, LimitRange, admission policy và secret management theo namespace.

Namespace không tương đương ranh giới bảo mật của một cluster độc lập. Nếu workload có mức tin cậy khác nhau hoặc yêu cầu cô lập mạnh, cần cân nhắc cluster riêng hoặc các biện pháp cách ly bổ sung.

### Chọn mức theo rủi ro

| Mức cô lập | Phạm vi tách | Phù hợp khi |
|---|---|---|
| Tách cấu hình | File biến, module và pipeline | Môi trường thử nghiệm ít rủi ro, cùng quyền quản trị |
| Tách state | Backend key hoặc state riêng | Cần tránh thao tác state chéo và tách vòng đời |
| Tách network | VPC/VNet, subnet, firewall | Cần kiểm soát luồng kết nối giữa workload |
| Tách account/project | IAM, quota, billing và resource scope | Cần ranh giới quyền và blast radius mạnh |
| Tách cluster hoặc nền tảng | Control plane và workload | Yêu cầu bảo mật, tuân thủ hoặc độ tin cậy cao |

Các mức này có thể kết hợp. Ví dụ production có account và network riêng, state riêng, role riêng và cluster riêng; development và testing có thể dùng một account phi production nhưng vẫn tách state, namespace và dữ liệu.

## 5. Tổ chức tài nguyên dùng chung và quyền sở hữu

Một mô hình phổ biến là có phạm vi shared services riêng. Nhóm nền tảng sở hữu các dịch vụ dùng chung; từng môi trường tiêu thụ các dịch vụ đó qua giao diện được công bố.

Ví dụ:

~~~mermaid
flowchart TB
    SHARED["Shared Services Account"]
    ID["Identity / SSO"]
    REG["Artifact Registry"]
    LOG["Central Logging"]
    HUB["Network Hub"]
    SHARED --> ID
    SHARED --> REG
    SHARED --> LOG
    SHARED --> HUB
    HUB --> DEV["Dev VPC"]
    HUB --> STG["Staging VPC"]
    HUB --> PROD["Prod VPC"]
    REG --> DEV
    REG --> STG
    REG --> PROD
    DEV --> LOG
    STG --> LOG
    PROD --> LOG
~~~

Các dịch vụ như identity, registry và logging có thể được chia sẻ, nhưng quyền truy cập phải phân tách theo môi trường. Network hub cần route và firewall policy rõ để không tạo đường truy cập không mong muốn giữa các spoke.

Có thể lập ma trận trách nhiệm:

| Tài nguyên | Chủ sở hữu | Người tiêu thụ | Quyền thay đổi |
|---|---|---|---|
| Identity/SSO cấp tổ chức | Nhóm IAM | Các môi trường | Nhóm IAM quản lý cấu hình gốc; môi trường dùng role được cấp |
| Artifact registry | Nhóm nền tảng/build | Pipeline từng môi trường | Nhóm build quản lý repository; pipeline chỉ pull hoặc push theo quyền |
| Network hub | Nhóm network/platform | Các VPC/VNet môi trường | Nhóm network quản lý route và kết nối |
| Log platform | Nhóm observability | Workload và đội vận hành | Workload gửi log; quyền đọc theo team và môi trường |
| Database production | Nhóm sở hữu dịch vụ production | Ứng dụng production được cấp quyền | Quyền thay đổi giới hạn theo nhóm và quy trình production |
| State của dev | Nhóm phát triển tương ứng | Pipeline dev | Chỉ danh tính dev được ghi state đó |

Một tài nguyên cần có một nguồn quản lý vòng đời chính. Các nhóm khác có thể đọc output hoặc gọi API, nhưng không nên cùng khai báo và quản lý cùng một tài nguyên trong nhiều state.

## 6. Cô lập state và backend theo môi trường

State của IaC là dữ liệu vận hành quan trọng. Nếu dev và prod dùng chung một state, một lần apply từ root configuration hoặc danh tính sai có thể ảnh hưởng đến tài nguyên ngoài dự kiến.

Với Terraform, nên tách root configuration hoặc state theo môi trường có vòng đời và quyền khác nhau. Ví dụ:

~~~text
environments/
├── dev/
│   ├── main.tf
│   └── backend.hcl.example
├── staging/
│   ├── main.tf
│   └── backend.hcl.example
└── prod/
    ├── main.tf
    └── backend.hcl.example
~~~

Mỗi môi trường có backend configuration riêng. Ví dụ file backend cấu hình key khác nhau trong cùng một backend bucket:

~~~hcl
bucket       = "org-iac-state"
key          = "dev/application/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
~~~

Cấu hình staging và production dùng key riêng, hoặc có thể dùng bucket/account/backend riêng theo yêu cầu phân quyền và phục hồi. File backend mẫu không chứa access key hoặc secret; xác thực nên dùng role hoặc workload identity.

Khởi tạo root configuration với backend tương ứng:

~~~bash
terraform init -backend-config="backend.hcl"
terraform plan -var-file="dev.tfvars"
~~~

Pipeline production cần dùng backend production, danh tính production và biến production. Không nên dựa vào việc người vận hành nhớ đổi workspace hoặc sửa một biến bằng tay trước khi apply.

### Vì sao workspace không đủ cho mọi trường hợp?

Terraform workspace tạo nhiều state instance từ cùng một cấu hình. Đây là cơ chế hữu ích khi các instance có cùng quyền, cùng backend và cùng mô hình vận hành. Tuy nhiên, workspace không tự tách tài khoản cloud, role, quyền backend, mạng hoặc quy trình phê duyệt.

Nếu production cần quyền đọc/ghi riêng và quy trình kiểm soát riêng, hãy thiết kế backend và danh tính tương ứng. Không dùng tên workspace làm biện pháp bảo mật duy nhất.

### Bảo vệ và phục hồi state

- Bật mã hóa khi lưu và khi truyền.
- Hạn chế quyền đọc state vì state có thể chứa dữ liệu nhạy cảm.
- Dùng locking hoặc cơ chế ngăn ghi đồng thời.
- Bật versioning và sao lưu theo chính sách.
- Kiểm thử quy trình khôi phục.
- Không commit state hoặc file plan nhạy cảm vào Git.
- Ghi nhận ai và pipeline nào đã đọc hoặc thay đổi state.

## 7. Cô lập tài khoản và danh tính triển khai

Tài khoản cloud riêng sẽ không tạo ra cô lập thực sự nếu mọi pipeline vẫn dùng cùng một access key quản trị. Danh tính thực thi phải được giới hạn theo môi trường.

Một cách thiết kế:

- Role development chỉ được triển khai vào account hoặc project development.
- Role staging chỉ được triển khai vào staging.
- Role production chỉ được dùng bởi pipeline production sau khi có phê duyệt.
- Role đọc dữ liệu hoặc artifact có quyền hẹp, không có quyền ghi tài nguyên.
- Quyền quản trị shared services thuộc nhóm nền tảng.

CI/CD nên dùng OIDC hoặc workload identity để nhận credential ngắn hạn nếu nền tảng hỗ trợ. Tránh lưu access key dài hạn trong repository hoặc biến pipeline không được bảo vệ.

Ví dụ Terraform nhận role ARN từ cấu hình môi trường:

~~~hcl
variable "deployment_role_arn" {
  description = "Role được phép triển khai vào môi trường này"
  type        = string
}

variable "aws_region" {
  description = "Region triển khai"
  type        = string
}

provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn = var.deployment_role_arn
  }
}
~~~

Role ARN không phải bí mật, nhưng quyền mà role cấp cần được kiểm soát. Credential thực tế nên được cấp bởi cơ chế xác thực của pipeline, không nhúng vào cấu hình provider.

Trước khi apply, pipeline có thể xác minh account ID, subscription hoặc project ID hiện tại so với giá trị mong đợi. Kiểm tra này giúp phát hiện trường hợp biến môi trường đúng nhưng danh tính xác thực đang trỏ đến account khác.

## 8. Cô lập mạng và các kết nối có chủ đích

Mạng thường là ranh giới quan trọng giữa môi trường. Một thiết kế đơn giản có thể dùng VPC/VNet riêng cho dev, staging và prod. Nếu cần kết nối đến shared services, kết nối đó phải được cho phép theo hướng và cổng cụ thể.

Ví dụ topology hub-and-spoke:

~~~mermaid
flowchart LR
    HUB["Network Hub"]
    DEV["Development VPC"]
    STG["Staging VPC"]
    PROD["Production VPC"]
    REG["Shared Registry"]
    DEV --> HUB
    STG --> HUB
    PROD --> HUB
    HUB --> REG
    DEV -. "Không có route trực tiếp" .- PROD
~~~

Các kiểm soát nên xem xét:

- Route table chỉ công bố các mạng cần thiết.
- Security group và firewall rule theo nguyên tắc quyền tối thiểu.
- Private endpoint cho dịch vụ nền tảng khi phù hợp.
- DNS resolver và zone association được quản lý rõ.
- Egress được giới hạn để workload không tự do kết nối đến mọi mạng.
- Network policy trong Kubernetes giới hạn lưu lượng giữa namespace.
- Kết nối từ shared services đến production được kiểm tra và ghi log.

Không nên cho phép dev truy cập trực tiếp database production chỉ để tiện kiểm thử. Nếu cần dữ liệu mẫu, hãy tạo bộ dữ liệu synthetic hoặc bản sao đã khử định danh. Nếu có nhu cầu hỗ trợ production, dùng quy trình truy cập tạm thời, được phê duyệt và có audit.

## 9. Dữ liệu, bí mật và cấu hình riêng cho môi trường

Mỗi môi trường cần có dữ liệu và bí mật phù hợp với mức tin cậy của nó.

### Dữ liệu

- Production dùng dữ liệu thật theo chính sách bảo vệ dữ liệu.
- Development và testing ưu tiên dữ liệu synthetic hoặc dữ liệu đã khử định danh.
- Staging chỉ nhận bản dữ liệu được phê duyệt nếu cần kiểm thử tương đồng.
- Backup production cần quyền truy cập và chính sách lưu giữ riêng.
- Không tự động sao chép dữ liệu production sang môi trường ít tin cậy hơn.

Nếu cần refresh dữ liệu staging, pipeline nên dùng quy trình export, masking, kiểm tra và import có kiểm soát. Cần xác minh dữ liệu sau khử định danh không còn thông tin có thể nhận diện cá nhân hoặc bí mật nghiệp vụ theo yêu cầu của tổ chức.

### Bí mật

Secret nên được lưu trong secret manager và phân tách theo đường dẫn, namespace, project hoặc policy môi trường. Không dùng chung một mật khẩu database giữa dev và prod.

Các nguyên tắc:

- Mỗi môi trường có secret và key riêng khi vòng đời hoặc quyền truy cập khác nhau.
- Pipeline chỉ đọc secret cần cho job hiện tại.
- Ưu tiên credential ngắn hạn và workload identity.
- Không đưa secret vào Git, log, plan hoặc output không cần thiết.
- Có quy trình rotation và thu hồi.
- Audit việc đọc và thay đổi secret.
- Không dùng secret production trong development.

### Cấu hình

Các giá trị như endpoint, kích thước tài nguyên, CIDR, replica count và retention có thể khác nhau theo môi trường. Nên truyền qua file biến hoặc hệ thống cấu hình được quản lý, đồng thời ghi nhận phiên bản cấu hình đã dùng cho lần triển khai.

## 10. Promotion từ development đến production

Cô lập môi trường không có nghĩa build một artifact khác nhau cho từng môi trường. Một quy trình promotion đáng tin cậy thường build artifact một lần, kiểm thử rồi đưa cùng artifact đã xác định qua các môi trường.

~~~mermaid
flowchart LR
    SRC["Commit mã nguồn"] --> BUILD["Build artifact"]
    BUILD --> DIGEST["Gắn version và digest"]
    DIGEST --> DEV["Triển khai dev"]
    DEV --> TEST["Kiểm thử"]
    TEST --> STG["Promotion staging"]
    STG --> ACCEPT["Kiểm thử và phê duyệt"]
    ACCEPT --> PROD["Promotion production"]
    PROD --> VERIFY["Xác minh và giám sát"]
~~~

Ví dụ với container image, pipeline nên tham chiếu digest bất biến thay vì dùng một tag có thể bị ghi đè. Development, staging và production triển khai cùng digest, còn các tham số môi trường như endpoint, secret, replica và quota được cấp riêng.

Quy trình promotion có thể gồm:

1. Commit được review và merge.
2. Pipeline build artifact và tạo digest.
3. Artifact được quét bảo mật và kiểm thử.
4. Triển khai vào development.
5. Kiểm thử chức năng và tích hợp.
6. Promotion cùng artifact sang staging.
7. Kiểm thử chấp nhận, hiệu năng hoặc migration.
8. Phê duyệt production.
9. Triển khai cùng artifact vào production.
10. Theo dõi health, log và metrics sau triển khai.

Không nên rebuild ứng dụng độc lập ở mỗi môi trường nếu mục tiêu là xác minh cùng một artifact. Việc build lại có thể tạo nội dung khác dù mã nguồn giống nhau do dependency, timestamp hoặc môi trường build thay đổi.

## 11. Cấu hình IaC theo môi trường mà vẫn dùng lại module

Một cách tổ chức là có root configuration riêng cho từng môi trường và module dùng chung ở thư mục riêng:

~~~text
infrastructure/
├── modules/
│   ├── network-spoke/
│   └── application/
└── environments/
    ├── dev/
    │   ├── main.tf
    │   ├── providers.tf
    │   ├── variables.tf
    │   └── backend.hcl.example
    ├── staging/
    │   ├── main.tf
    │   ├── providers.tf
    │   ├── variables.tf
    │   └── backend.hcl.example
    └── prod/
        ├── main.tf
        ├── providers.tf
        ├── variables.tf
        └── backend.hcl.example
~~~

Mỗi root configuration gọi cùng module nhưng truyền giá trị phù hợp. Ví dụ:

~~~hcl
module "application" {
  source = "../../modules/application"

  environment   = var.environment
  subnet_ids    = var.application_subnet_ids
  instance_type = var.instance_type
  min_size      = var.min_size
  max_size      = var.max_size
}
~~~

Module không tự chọn account hoặc backend dựa trên tên môi trường. Root configuration và pipeline cung cấp provider, backend, biến và danh tính đúng phạm vi.

Một biến environment có thể giúp đặt tag và chọn cấu hình, nhưng không nên là cơ chế duy nhất để cô lập production. Ranh giới account, role, network và state cần được thiết kế độc lập.

## 12. Tài nguyên dùng chung cần hợp đồng sử dụng

Khi một môi trường cần dùng tài nguyên do nhóm khác quản lý, hãy xác định cách tiêu thụ rõ ràng.

Một hợp đồng sử dụng nên nêu:

- Tài nguyên hoặc dịch vụ nào được cung cấp.
- ID, endpoint hoặc tên định danh được công bố ở đâu.
- Môi trường nào được phép sử dụng.
- Quyền đọc, ghi hoặc kết nối được cấp.
- Giới hạn tải, quota hoặc chi phí.
- SLA hoặc mức hỗ trợ nếu có.
- Ai chịu trách nhiệm khi dịch vụ dùng chung gặp sự cố.
- Quy trình thay đổi giao diện hoặc thu hồi quyền.

Ví dụ, shared artifact registry có thể cho phép pipeline dev và staging pull image, nhưng chỉ pipeline build được push. Production có thể chỉ pull digest đã được phê duyệt. Quyền ghi registry không cần được cấp cho mọi môi trường.

Với shared logging, workload chỉ cần quyền gửi log vào đúng tenant hoặc stream. Quyền truy vấn log production cần được cấp riêng theo nhóm vận hành và yêu cầu kiểm toán.

## 13. Kiểm soát CI/CD để tránh triển khai nhầm môi trường

Pipeline là nơi kết nối mã, biến, state, danh tính và hành động apply. Một pipeline dùng chung có thể phục vụ nhiều môi trường, nhưng mỗi job cần xác định đích triển khai rõ ràng.

Các kiểm soát nên có:

**Đích triển khai tường minh.** Job nhận environment từ cấu hình được bảo vệ hoặc tham số được kiểm tra, không suy ra tùy tiện từ tên branch.

**Credential riêng.** Mỗi môi trường dùng role hoặc workload identity riêng. Job dev không thể lấy credential production.

**Backend riêng.** Job chọn đúng backend và key state trước khi plan. Pipeline có thể xác minh account/project và state key trước khi apply.

**Approval theo rủi ro.** Development có thể triển khai tự động; production cần review và phê duyệt phù hợp với chính sách thay đổi.

**Plan và apply cùng đầu vào.** Apply đúng plan đã được phê duyệt, cùng commit và bộ biến. Nếu đầu vào hoặc state thay đổi, tạo plan mới.

**Artifact promotion.** Triển khai cùng artifact digest qua các môi trường. Không cho phép production tự lấy tag thay đổi mà không có bước phê duyệt.

**Audit.** Lưu commit, người phê duyệt, danh tính chạy, môi trường, plan và kết quả xác minh.

Một bước xác nhận trước apply có thể kiểm tra:

- Tên môi trường mong muốn.
- Account, subscription hoặc project ID.
- Region và provider alias.
- Backend và state key.
- Role hoặc service identity.
- Commit và artifact digest.

Nếu bất kỳ giá trị nào không khớp, pipeline nên dừng trước khi thay đổi hạ tầng.

## 14. Kiểm thử mức độ cô lập

Không nên chỉ dựa vào cấu trúc thư mục hoặc tên account để kết luận môi trường đã được cô lập. Cần kiểm tra quyền và luồng kết nối thực tế.

Các phép kiểm tra có thể gồm:

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Job development thử ghi tài nguyên production | Bị từ chối bởi IAM hoặc policy |
| Job production dùng backend development | Bị phát hiện và dừng trước apply |
| Workload dev kết nối database prod | Bị network policy hoặc firewall từ chối |
| Người dùng dev đọc secret production | Không có quyền |
| Pipeline production pull artifact | Chỉ pull artifact đã được phê duyệt |
| Thay đổi module shared services | Có review và kiểm tra các consumer |
| Khôi phục state môi trường | Chỉ khôi phục state của đúng môi trường |
| Gửi log từ workload | Vào đúng tenant/stream và áp dụng quyền đọc tương ứng |

Có thể kiểm tra tự động các điều kiện account ID, backend key, provider alias và biến environment trong pipeline. Những kiểm tra network và quyền truy cập cần được xác minh bằng thử nghiệm kết nối hoặc policy test phù hợp.

## 15. Xử lý tài nguyên dùng chung và thay đổi có ảnh hưởng rộng

Tài nguyên dùng chung có thể trở thành điểm ảnh hưởng lớn. Ví dụ, thay đổi network hub, identity provider, registry hoặc central logging có thể tác động đến nhiều môi trường.

Trước khi thay đổi một shared service, cần:

1. Xác định các môi trường và workload đang tiêu thụ.
2. Xem xét tương thích ngược của giao diện.
3. Kiểm tra quota, tải và giới hạn dịch vụ.
4. Tạo plan và đánh giá tác động.
5. Thử thay đổi trong phạm vi thử nghiệm hoặc consumer đại diện.
6. Thông báo và phối hợp lịch triển khai với các nhóm liên quan.
7. Có phương án rollback hoặc chuyển tiếp.
8. Xác minh từng consumer sau thay đổi.

Nếu cần thay đổi không tương thích, có thể triển khai giao diện mới song song, chuyển consumer từng bước rồi mới loại bỏ giao diện cũ. Cách này giảm nguy cơ tất cả môi trường bị ảnh hưởng cùng lúc.

Không nên để nhóm ứng dụng tự sửa trực tiếp shared resource chỉ vì họ có quyền kỹ thuật. Thay đổi phải đi qua chủ sở hữu và quy trình của tài nguyên đó.

## 16. Các lỗi thường gặp khi tách biệt môi trường

| Lỗi | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chỉ tách thư mục nhưng dùng chung credential quản trị | Pipeline của môi trường này vẫn có thể sửa môi trường khác | Role riêng và quyền tối thiểu |
| Dùng chung state cho dev và prod | Plan/apply có thể tác động sai phạm vi | Backend và state riêng theo môi trường |
| Dùng workspace như ranh giới bảo mật duy nhất | Không tách account, role và quyền backend | Tách danh tính, backend và account/project |
| Cho phép mạng dev truy cập database prod | Tăng nguy cơ rò rỉ hoặc thay đổi dữ liệu | Network segmentation và policy kết nối |
| Dùng chung secret giữa các môi trường | Lộ secret ở môi trường ít tin cậy có thể ảnh hưởng production | Secret riêng, rotation và policy theo môi trường |
| Sao chép dữ liệu production sang dev | Lộ dữ liệu nhạy cảm | Dùng dữ liệu synthetic hoặc khử định danh |
| Mỗi môi trường build một artifact khác | Khó chứng minh cùng phiên bản đã được kiểm thử | Build một lần và promotion bằng digest |
| Shared service không có chủ sở hữu | Thay đổi không được phối hợp, khó xử lý sự cố | Xác định owner và hợp đồng sử dụng |
| Pipeline tự đoán môi trường | Có thể triển khai nhầm đích | Chọn môi trường tường minh và xác minh account/backend |
| Thay đổi shared resource không kiểm tra consumer | Nhiều môi trường có thể lỗi cùng lúc | Kiểm thử tương thích và rollout theo giai đoạn |

## Danh sách kiểm tra cho thiết kế cô lập môi trường

- [ ] Mỗi môi trường có mục đích, chủ sở hữu và phạm vi tài nguyên rõ ràng.
- [ ] Tài nguyên riêng và tài nguyên dùng chung đã được phân loại.
- [ ] Mỗi tài nguyên có một nguồn quản lý vòng đời chính.
- [ ] Account, subscription hoặc project được tách theo mức rủi ro phù hợp.
- [ ] Network, route, firewall và DNS chỉ cho phép kết nối cần thiết.
- [ ] State/backend được tách theo môi trường và có locking, backup, quyền truy cập.
- [ ] Danh tính triển khai và credential được tách; ưu tiên credential ngắn hạn.
- [ ] Secret, key, certificate và dữ liệu được phân tách theo môi trường.
- [ ] Dữ liệu production không được sao chép sang môi trường ít tin cậy nếu chưa qua kiểm soát.
- [ ] Artifact được build, định danh bằng version/digest và promotion có kiểm soát.
- [ ] Tài nguyên dùng chung có owner, hợp đồng sử dụng và quy trình thay đổi.
- [ ] Pipeline xác minh environment, account, region, role và backend trước apply.
- [ ] Production có bước review/approval theo chính sách.
- [ ] Có kiểm thử quyền truy cập và kết nối chéo giữa các môi trường.
- [ ] Có kế hoạch phục hồi và kiểm tra sau khi thay đổi shared services.

Cô lập môi trường hiệu quả bắt đầu từ việc xác định ai sở hữu tài nguyên, môi trường nào được phép sử dụng và những ranh giới nào phải được kiểm tra. Khi state, danh tính, mạng, dữ liệu và pipeline được phân tách phù hợp, các môi trường có thể dùng chung năng lực nền tảng mà vẫn giới hạn được phạm vi ảnh hưởng và duy trì quy trình triển khai an toàn.

