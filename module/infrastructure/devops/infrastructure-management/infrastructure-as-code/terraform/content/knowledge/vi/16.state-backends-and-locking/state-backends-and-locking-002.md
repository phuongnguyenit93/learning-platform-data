# Lựa chọn backend theo khả năng lưu trữ, khóa và kiểm soát truy cập

**Chương: Backend và khóa state**

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Khi nhiều người hoặc pipeline cùng quản lý hạ tầng, nơi lưu Terraform state ảnh hưởng trực tiếp đến khả năng cộng tác, tính nhất quán, bảo mật và khôi phục sau sự cố. Backend xác định Terraform lưu state ở đâu và những cơ chế nào được dùng để phối hợp các lần thao tác.

Chọn backend cần đánh giá ít nhất ba nhóm năng lực: lưu trữ và phục hồi state, khóa state khi có thao tác đồng thời, và kiểm soát ai có thể đọc hoặc ghi dữ liệu. Một backend phù hợp giúp nhóm chia sẻ cùng một nguồn state, giảm xung đột và đáp ứng yêu cầu vận hành của từng môi trường.

## 1. Backend là gì?

Backend là thành phần Terraform dùng để lưu state và, tùy loại backend, thực hiện các chức năng vận hành liên quan như locking hoặc remote execution. Nếu không khai báo backend khác, Terraform sử dụng **local backend**, lưu state trên máy đang chạy Terraform.

Với remote backend, state được lưu ở một dịch vụ từ xa. Những người hoặc pipeline có quyền phù hợp có thể làm việc với cùng state mà không phải gửi file state thủ công qua Git, email hoặc kênh chia sẻ khác.

Backend thường được khai báo trong khối **terraform**:

~~~hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "network/production/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
~~~

Ví dụ này dùng Amazon S3 backend. State được lưu trong object có key được chỉ định; mã hóa lưu trữ được bật theo cấu hình backend và cơ chế khóa dùng lock file của S3 backend ở các phiên bản Terraform hỗ trợ tùy chọn này. Credential truy cập AWS nên được cấp qua IAM role, credential chain hoặc biến môi trường được bảo vệ, không ghi trực tiếp vào cấu hình.

## 2. Phân biệt backend, provider và state

Ba khái niệm này có liên quan nhưng đảm nhiệm vai trò khác nhau:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Provider | Giao tiếp với API để đọc, tạo, cập nhật và xóa tài nguyên | AWS, Azure, Google Cloud |
| State | Lưu binding giữa resource address và đối tượng thực tế, cùng thuộc tính cần quản lý | terraform.tfstate |
| Backend | Xác định nơi lưu state và các cơ chế quản lý state được backend hỗ trợ | local, S3, GCS, AzureRM, Consul, HCP Terraform |

Provider quản lý tài nguyên trên nền tảng đích. Backend quản lý nơi Terraform lưu dữ liệu state. Ví dụ, một cấu hình có thể dùng AWS provider để tạo VPC, nhưng lưu state trong S3 backend. S3 không thay thế AWS provider; nó là nơi Terraform lưu và khóa state.

Không nên chọn backend chỉ dựa trên cloud provider đang dùng. Một nhóm triển khai AWS vẫn có thể dùng HCP Terraform hoặc backend khác nếu đáp ứng yêu cầu tổ chức.

## 3. Các tiêu chí lựa chọn backend

Trước khi chọn backend, hãy xác định yêu cầu của nhóm và môi trường:

1. **Vị trí lưu trữ:** state cần nằm trong hệ thống nào, khu vực nào và tài khoản nào?
2. **Khả năng chia sẻ:** nhiều người và pipeline có cần dùng chung state không?
3. **State locking:** backend có hỗ trợ khóa khi thao tác đồng thời không?
4. **Kiểm soát truy cập:** có thể giới hạn quyền đọc, ghi, xóa và quản trị theo vai trò không?
5. **Mã hóa:** dữ liệu có được mã hóa khi truyền và khi lưu trữ không?
6. **Versioning và phục hồi:** có thể khôi phục state snapshot trước đó không?
7. **Audit:** có ghi nhận ai truy cập hoặc thay đổi state không?
8. **Khả năng vận hành:** nhóm có đủ năng lực quản lý dịch vụ, credential, backup và sự cố backend không?
9. **Tích hợp CI/CD:** pipeline có thể xác thực an toàn và dùng cùng backend một cách nhất quán không?
10. **Chi phí và độ sẵn sàng:** dịch vụ có đáp ứng yêu cầu chi phí, latency, vùng và SLA không?

Không có một backend tối ưu cho mọi tổ chức. Với bài lab cá nhân, local backend có thể đủ dùng. Với nhóm triển khai production, remote backend có locking, quyền truy cập tập trung, versioning và audit thường phù hợp hơn.

## 4. Local backend

Local backend lưu state trên máy chạy Terraform. Đây là lựa chọn mặc định khi không khai báo backend khác.

Ví dụ:

~~~hcl
terraform {
  backend "local" {
    path = "terraform.tfstate"
  }
}
~~~

Nếu không khai báo khối backend, Terraform vẫn dùng local backend với vị trí mặc định trong thư mục làm việc.

**Ưu điểm:**

- Dễ bắt đầu, không cần tạo dịch vụ lưu trữ từ xa.
- Phù hợp học tập, thử nghiệm và cấu hình nhỏ do một người quản lý.
- Không cần cấu hình quyền truy cập cho một hệ thống backend riêng.

**Hạn chế:**

- State nằm trên máy cục bộ, có nguy cơ mất khi thiết bị hỏng hoặc thư mục bị xóa.
- Chia sẻ state giữa nhiều người khó khăn nếu phải sao chép file.
- Không cung cấp cơ chế locking tập trung cho nhóm cộng tác.
- Backup, versioning, phân quyền và audit phụ thuộc vào hệ thống file và quy trình bên ngoài.

Không nên dùng Git như cơ chế đồng bộ state. Commit state vào repository có thể làm lộ dữ liệu nhạy cảm và tạo nhiều bản state cạnh tranh nhau. Với nhóm làm việc, hãy dùng remote backend phù hợp thay vì truyền file state qua lại.

## 5. Remote backend và lợi ích cộng tác

Remote backend lưu state trong dịch vụ từ xa, cho phép các lần chạy Terraform truy cập cùng nguồn dữ liệu theo quyền được cấp.

Các lợi ích thường gặp:

- State được lưu tập trung thay vì nằm trên máy cá nhân.
- Nhiều người và pipeline dùng chung một state có kiểm soát.
- Backend có thể hỗ trợ locking để tránh nhiều lần ghi đồng thời.
- Dịch vụ lưu trữ có thể cung cấp mã hóa, versioning, audit và chính sách truy cập.
- Quy trình CI/CD có thể chạy từ runner mà không cần chuyển state thủ công.

Remote backend không tự động bảo đảm an toàn. Người quản trị vẫn cần cấu hình quyền tối thiểu, mã hóa, versioning, audit và credential. Nếu quyền đọc state quá rộng, dữ liệu nhạy cảm trong state vẫn có thể bị truy cập.

## 6. So sánh một số backend phổ biến

Các backend sau minh họa những lựa chọn thường gặp. Khả năng cụ thể phụ thuộc phiên bản Terraform, cấu hình backend và dịch vụ lưu trữ.

| Backend | Nơi lưu state | Cơ chế locking | Điểm cần đánh giá |
|---|---|---|---|
| Local | File trên máy chạy Terraform | Không có khóa từ xa cho nhóm | Backup và quyền file do người vận hành quản lý |
| S3 | Object trong Amazon S3 | Lock file S3 ở phiên bản hỗ trợ; cấu hình cũ có thể dùng DynamoDB locking | IAM, bucket policy, encryption, versioning, audit |
| GCS | Object trong Google Cloud Storage | Cơ chế generation/precondition của backend | IAM, bucket versioning, retention và audit |
| AzureRM | Blob trong Azure Storage | Blob lease | RBAC, storage encryption, network access và soft delete/versioning theo dịch vụ |
| Consul | Key/value store của Consul | Cơ chế khóa của Consul | ACL, availability của cluster và vận hành Consul |
| HCP Terraform / Terraform Enterprise | Dịch vụ quản lý state của HashiCorp | Dịch vụ quản lý run/state có cơ chế locking | Workspace, team permissions, policy, audit và mô hình thực thi |

Hãy xác minh tính năng theo tài liệu backend và phiên bản Terraform đang sử dụng. Không suy ra backend có locking chỉ vì dịch vụ lưu trữ hỗ trợ nhiều client cùng truy cập object.

## 7. S3 backend: lưu trữ, mã hóa và khóa

S3 backend lưu state trong một object thuộc bucket đã chọn. Một cấu hình minh họa:

~~~hcl
terraform {
  required_version = ">= 1.10.0"

  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/production/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
~~~

Trong ví dụ, use_lockfile = true dùng cơ chế lock file được S3 backend hỗ trợ ở Terraform 1.10 trở lên. Nếu dùng phiên bản khác hoặc cấu hình legacy, hãy đối chiếu tài liệu backend tương ứng và chọn một cơ chế locking được hỗ trợ.

Các kiểm soát nên xem xét:

- Bật mã hóa phía server cho object state; cân nhắc khóa KMS do tổ chức quản lý nếu yêu cầu chính sách cần.
- Bật versioning để có thể khôi phục snapshot trước đó.
- Dùng bucket policy và IAM policy giới hạn quyền đọc/ghi đúng bucket và prefix.
- Giới hạn quyền xóa object và xóa version.
- Bật audit truy cập phù hợp với yêu cầu tổ chức.
- Dùng TLS khi truy cập S3 và bảo vệ credential của runner.
- Tách key/prefix theo module, môi trường hoặc phạm vi state để giảm nhầm lẫn.

Ví dụ này không chứa access key hoặc secret key. S3 backend nên nhận credential qua AWS credential chain, IAM role hoặc cơ chế xác thực được tổ chức quản lý.

## 8. GCS và AzureRM backend

### 8.1. Google Cloud Storage

GCS backend lưu state trong object của bucket. Ví dụ:

~~~hcl
terraform {
  backend "gcs" {
    bucket = "company-terraform-state"
    prefix = "network/production"
  }
}
~~~

Các yếu tố cần xem xét:

- IAM role chỉ cấp quyền cần thiết cho service account hoặc workload identity.
- Bật object versioning nếu cần khôi phục phiên bản state cũ.
- Cấu hình retention và bảo vệ bucket khỏi xóa ngoài ý muốn.
- Theo dõi audit log và giới hạn quyền quản trị bucket.
- Xác minh cấu hình mã hóa và yêu cầu vùng lưu trữ của tổ chức.

GCS backend sử dụng cơ chế đồng bộ dựa trên generation/precondition để hỗ trợ khóa và tránh ghi đè đồng thời. Hãy kiểm tra tài liệu backend cho phiên bản Terraform đang chạy.

### 8.2. AzureRM

AzureRM backend lưu state trong blob của Azure Storage:

~~~hcl
terraform {
  backend "azurerm" {
    resource_group_name  = "rg-terraform-state"
    storage_account_name = "companytfstate"
    container_name       = "tfstate"
    key                  = "network/production.tfstate"
  }
}
~~~

Azure Blob Storage cung cấp cơ chế lease để hỗ trợ khóa state. Quyền truy cập có thể được quản lý qua Azure RBAC và các cơ chế xác thực được Azure hỗ trợ.

Các yếu tố cần xem xét:

- Phân quyền đúng storage account, container và blob.
- Ưu tiên workload identity hoặc cơ chế xác thực không lưu secret dài hạn.
- Kiểm tra network restriction, private endpoint và chính sách truy cập.
- Bật các tính năng versioning/soft delete phù hợp với dịch vụ và yêu cầu khôi phục.
- Theo dõi audit log và bảo vệ quyền quản trị storage account.

## 9. HCP Terraform và Terraform Enterprise

HCP Terraform và Terraform Enterprise cung cấp mô hình quản lý workspace và state tập trung, cùng các tính năng vận hành tùy gói và cấu hình triển khai. Tùy mô hình, chúng có thể điều phối remote run, lưu execution history, quản lý quyền nhóm, policy và cơ chế phê duyệt.

Một cấu hình cloud integration có thể có dạng:

~~~hcl
terraform {
  cloud {
    organization = "example-platform"

    workspaces {
      name = "network-production"
    }
  }
}
~~~

Đây là cấu hình cloud integration dành cho HCP Terraform/Terraform Enterprise. Nó khác với backend object storage như S3 hoặc GCS: nền tảng có thể quản lý cả workspace và quy trình thực thi.

Khi lựa chọn, cần đánh giá:

- Workspace mapping và cách chia môi trường.
- Quyền của team, user và service account.
- Remote execution hay local execution.
- Policy check, approval, variable set và secret handling.
- Audit history, state version và khả năng khôi phục.
- Kết nối mạng từ remote runner tới các API nội bộ.

Không đặt token HCP Terraform trực tiếp trong file cấu hình hoặc repository. Dùng biến môi trường hoặc cơ chế xác thực được nền tảng hỗ trợ.

## 10. State locking giải quyết vấn đề gì?

State locking là cơ chế khóa state trong thời gian một thao tác cần ghi đang diễn ra, nếu backend hỗ trợ. Mục tiêu là ngăn hai tiến trình Terraform đồng thời cập nhật cùng một state và làm mất hoặc ghi đè thay đổi của nhau.

Một tình huống không có locking:

1. Pipeline A và pipeline B cùng đọc state snapshot S0.
2. A tạo tài nguyên X và ghi snapshot S1.
3. B dựa trên S0, tạo tài nguyên Y và ghi snapshot S2.
4. Nếu B ghi đè state mà không phát hiện thay đổi, binding của X có thể bị mất khỏi state mới.

Với locking, chỉ một tiến trình được giữ khóa tại một thời điểm cho state đó. Tiến trình còn lại phải chờ hoặc nhận thông báo state đang bị khóa.

State locking bảo vệ state, không khóa toàn bộ tài nguyên cloud. Người dùng vẫn có thể thay đổi tài nguyên qua console hoặc API nếu quyền cho phép; đó là nguồn tạo drift mà locking không ngăn được.

## 11. Lock timeout và xử lý state lock

Terraform có tùy chọn **-lock-timeout** để chờ lấy khóa trong một khoảng thời gian:

~~~bash
terraform plan -lock-timeout=5m
terraform apply -lock-timeout=5m
~~~

Nếu state đang bị một tiến trình khác khóa, Terraform có thể chờ đến khi khóa được giải phóng. Nếu hết thời gian, thao tác dừng và báo lỗi lock.

Không nên dùng **-lock=false** trong quy trình làm việc thông thường. Tắt locking có thể cho phép nhiều tiến trình cùng ghi state và gây mất tính nhất quán.

Khi gặp lock còn sót lại:

1. Xác định tiến trình hoặc pipeline nào đang giữ lock.
2. Kiểm tra job có còn chạy, đang chờ API hay bị treo.
3. Chỉ xử lý tiến trình sau khi hiểu trạng thái thao tác và state.
4. Chỉ dùng **terraform force-unlock LOCK_ID** khi xác nhận khóa bị bỏ lại và không còn tiến trình hợp lệ đang sử dụng state.
5. Sau khi giải phóng khóa, chạy plan để xác minh state và tài nguyên.

Force-unlock chỉ giải phóng lock metadata; nó không khôi phục state và không hủy thao tác cloud đang chạy. Dùng sai có thể cho phép hai tiến trình cùng ghi state.

## 12. Backend locking không thay thế các lớp bảo vệ khác

Các cơ chế sau giải quyết những vấn đề khác nhau:

| Cơ chế | Bảo vệ điều gì? | Không thay thế |
|---|---|---|
| State locking | Tránh ghi state đồng thời | IAM, backup, API rate limit |
| Mã hóa backend | Bảo vệ dữ liệu khi lưu/truyền theo cấu hình | Quyền truy cập và audit |
| IAM/RBAC | Giới hạn ai có thể đọc/ghi/xóa state | Mã hóa và phục hồi |
| Versioning/backup | Khôi phục snapshot trước đó | Locking và kiểm soát quyền |
| Audit log | Theo dõi truy cập và thay đổi | Ngăn chặn mọi truy cập trái phép |
| CI/CD approval | Kiểm soát ai được phép triển khai | Tính nhất quán của state nếu thiếu locking |

Một backend có locking nhưng cấp quyền đọc state cho quá nhiều người vẫn có nguy cơ lộ dữ liệu. Một bucket có versioning nhưng không có locking vẫn có thể bị ghi đồng thời. Cần kết hợp các lớp kiểm soát phù hợp.

## 13. Cấu hình backend và giới hạn của backend block

Backend block có một số giới hạn quan trọng:

- Backend phải được xác định trước khi Terraform khởi tạo state; không thể dùng biến input, locals hoặc data source để tính động cấu hình backend.
- Backend configuration không thể tham chiếu resource hoặc output trong cùng cấu hình.
- Mỗi root module chỉ cấu hình một backend tại một thời điểm.
- Thay đổi backend configuration thường yêu cầu chạy lại **terraform init**.
- Không nên đưa credential nhạy cảm trực tiếp vào backend block.

Ví dụ dùng partial configuration:

~~~hcl
terraform {
  backend "s3" {}
}
~~~

Thông tin không nhạy cảm có thể được cung cấp khi khởi tạo:

~~~bash
terraform init -backend-config="bucket=company-terraform-state" -backend-config="key=network/production.tfstate" -backend-config="region=ap-southeast-1"
~~~

Có thể dùng file cấu hình backend riêng để quản lý các tham số không nhạy cảm. Tuy nhiên, cần kiểm soát file đó trong repository và không ghi credential vào file.

Terraform lưu metadata backend đã khởi tạo trong thư mục làm việc **.terraform**. Vì vậy, không nên coi .terraform là dữ liệu có thể chia sẻ tùy tiện; nó có thể chứa cấu hình backend đã được hợp nhất. Bảo vệ thư mục này và không commit vào repository.

## 14. Cung cấp credential cho backend

Backend cần xác thực với hệ thống lưu state. Cách cấp credential phụ thuộc backend và nền tảng:

- AWS: IAM role, instance profile, web identity, credential chain hoặc biến môi trường được bảo vệ.
- Google Cloud: workload identity, service account impersonation hoặc cơ chế xác thực tương ứng.
- Azure: managed identity, workload identity hoặc service principal theo chính sách.
- HCP Terraform: token được cấp qua biến môi trường hoặc credential store.
- Consul: token/ACL theo cơ chế xác thực của Consul.

Nguyên tắc chung:

1. Không hard-code access key, secret key, password hoặc token trong HCL.
2. Không commit file backend chứa credential.
3. Cấp quyền tối thiểu cho bucket, container, object key hoặc workspace cần dùng.
4. Ưu tiên danh tính workload và credential ngắn hạn.
5. Luân chuyển và thu hồi credential theo chính sách.
6. Tránh in biến môi trường hoặc cấu hình backend vào log.

Quyền truy cập state cần được tách khỏi quyền quản lý tài nguyên cloud khi có thể. Một pipeline có thể cần quyền ghi state nhưng chỉ cần quyền cloud tương ứng với các resource mà pipeline quản lý.

## 15. Di chuyển từ local backend sang remote backend

Khi nhóm bắt đầu cộng tác hoặc cần lưu state tập trung, có thể chuyển state từ local backend sang remote backend. Việc di chuyển phải được thực hiện có kiểm soát để tránh tạo ra hai state độc lập cùng quản lý một tập tài nguyên.

Quy trình khái quát:

1. Tạo bucket, container hoặc workspace đích.
2. Cấu hình encryption, versioning, locking, IAM/RBAC và audit.
3. Cập nhật backend block trong root module.
4. Dừng các pipeline và thao tác Terraform khác đang dùng state cũ.
5. Sao lưu state hiện tại và xác nhận đúng workspace.
6. Chạy **terraform init -migrate-state** để yêu cầu Terraform di chuyển state sang backend mới.
7. Xác nhận state đã được chuyển và backend mới đọc được state.
8. Chạy plan để xác minh không có thay đổi ngoài dự kiến.
9. Cập nhật CI/CD và quyền truy cập để mọi lần chạy dùng backend mới.

Ví dụ:

~~~bash
terraform init -migrate-state
terraform workspace show
terraform state list
terraform plan
~~~

Tùy chọn **-migrate-state** yêu cầu Terraform di chuyển state hiện tại khi backend configuration thay đổi. Hãy đọc kỹ các xác nhận và thông báo trong quá trình init; không bỏ qua cảnh báo hoặc tiếp tục nếu không chắc state nào đang được di chuyển.

## 16. Phân biệt -migrate-state và -reconfigure

Hai tùy chọn này giải quyết hai mục đích khác nhau:

| Tùy chọn | Mục đích | Khi sử dụng |
|---|---|---|
| **-migrate-state** | Di chuyển state hiện tại sang backend mới hoặc cấu hình backend mới | Khi muốn giữ và chuyển state đang quản lý |
| **-reconfigure** | Bỏ thông tin backend đã khởi tạo trước đó và khởi tạo lại theo cấu hình hiện tại mà không tự di chuyển state | Khi muốn cấu hình lại backend và đã có kế hoạch rõ ràng cho state |

Không dùng **-reconfigure** với giả định rằng state sẽ tự động được chuyển. Nếu mục tiêu là migrate state, dùng quy trình **-migrate-state** và xác minh kết quả.

## 17. Backend, workspace và key/prefix

Một backend có thể lưu nhiều state. Cách phân tách phụ thuộc backend:

- S3 thường dùng bucket và key; workspace có thể tạo đường dẫn state riêng theo quy tắc backend.
- GCS dùng bucket và prefix.
- AzureRM dùng storage account, container và key.
- HCP Terraform dùng workspace làm đơn vị quản lý state.
- Consul dùng path/key được cấu hình.

Ví dụ cách tổ chức key/prefix:

~~~text
terraform-state/
├── network/
│   ├── development.tfstate
│   └── production.tfstate
├── application/
│   ├── development.tfstate
│   └── production.tfstate
└── data/
    ├── staging.tfstate
    └── production.tfstate
~~~

Tên key/prefix nên thể hiện rõ module, môi trường và phạm vi ownership. Tránh dùng key chung cho nhiều root module độc lập. Cần xác minh quy tắc workspace của backend để tránh hai workspace hoặc hai cấu hình cùng ghi vào một state object.

Workspace giúp phân tách state nhưng không tự tạo ranh giới bảo mật. Nếu production cần quyền, credential, vòng đời và quy trình triển khai độc lập, nên cân nhắc backend hoặc tài khoản riêng.

## 18. Bảo vệ state và khả năng khôi phục

State có thể chứa thuộc tính sensitive, vì vậy backend cần được bảo vệ như một kho dữ liệu quan trọng.

Checklist bảo vệ:

- Mã hóa dữ liệu khi truyền và lưu trữ.
- Bật versioning hoặc snapshot retention theo yêu cầu.
- Giới hạn quyền đọc, ghi, xóa object và xóa phiên bản.
- Bật state locking nếu backend hỗ trợ.
- Bật audit log và theo dõi các thao tác quản trị.
- Tách quyền quản trị backend khỏi quyền apply hạ tầng khi phù hợp.
- Bảo vệ credential và ưu tiên danh tính workload.
- Có quy trình phục hồi state đã được thử nghiệm.
- Không lưu state hoặc backup state trong repository công khai.

Khi cần khôi phục:

1. Dừng các lần apply đang hoạt động với state đó.
2. Xác định workspace, backend key và snapshot cần khôi phục.
3. Kiểm tra serial, thời điểm và nguồn gốc snapshot.
4. Tạo bản sao state hiện tại trước khi phục hồi.
5. Khôi phục snapshot bằng cơ chế versioning/backup của backend.
6. Chạy plan để đối chiếu với hạ tầng thực tế.
7. Chỉ tiếp tục apply khi binding và tác động đã được xác nhận.

Không khôi phục một snapshot cũ khi chưa đánh giá những thay đổi hạ tầng đã xảy ra sau thời điểm snapshot được tạo. Việc quay lại state cũ không tự động quay ngược tài nguyên cloud.

## 19. Những lỗi thường gặp khi chọn và vận hành backend

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng local backend cho nhóm nhiều người | State khó chia sẻ và dễ tạo bản sao xung đột | Chuyển sang remote backend phù hợp |
| Hai root module dùng cùng một state key | Các stack ghi đè hoặc quản lý lẫn nhau | Thiết kế key/prefix riêng theo ownership |
| Cho rằng remote backend luôn có locking | Có thể chạy đồng thời và ghi đè state | Xác minh locking được hỗ trợ và cấu hình đúng |
| Dùng **-lock=false** để vượt lỗi lock | Nguy cơ nhiều tiến trình ghi cùng state | Xác minh tiến trình giữ lock và dùng lock timeout |
| Force-unlock khi tiến trình còn chạy | Hai lần apply có thể cùng ghi state | Chỉ force-unlock khi xác nhận lock stale |
| Đưa credential vào backend block | Lộ secret trong repository hoặc metadata local | Dùng credential chain và secret store |
| Không bật versioning/backup | Khó khôi phục state khi ghi sai hoặc xóa nhầm | Bật versioning và thử nghiệm restore |
| Dùng **-reconfigure** để mong migrate | Backend mới có thể không có state cũ | Dùng **-migrate-state** khi cần chuyển state |
| Không kiểm tra workspace/key | Có thể tác động nhầm môi trường | Xác nhận workspace và backend trước plan/apply |
| Nghĩ locking ngăn thay đổi qua console | Drift vẫn có thể xảy ra | Dùng IAM/RBAC, audit và quy trình change management |

## 20. Quy trình kiểm tra backend trước khi triển khai

Trước khi chạy plan/apply trong một môi trường:

1. Xác nhận root module và backend block đang dùng.
2. Kiểm tra backend đã được khởi tạo bằng **terraform init**.
3. Xác nhận workspace và state key/prefix.
4. Kiểm tra quyền đọc/ghi state của danh tính đang chạy.
5. Xác minh locking được hỗ trợ và không có tiến trình khác đang giữ lock.
6. Kiểm tra mã hóa, versioning và audit theo chính sách.
7. Xác nhận credential được cấp từ nguồn an toàn, không nằm trong HCL.
8. Chạy plan và review trước khi apply.
9. Sau apply, xác nhận state được cập nhật và lock được giải phóng.

Các lệnh kiểm tra cơ bản:

~~~bash
terraform init
terraform workspace show
terraform state list
terraform plan -lock-timeout=5m
~~~

Các lệnh trên minh họa quy trình kiểm tra. Trong production, cần có quy trình phê duyệt, saved plan, chính sách truy cập và kiểm tra sau triển khai theo yêu cầu tổ chức.

## 21. Kết luận

Backend quyết định nơi Terraform lưu state và những khả năng vận hành mà nhóm có thể sử dụng. Local backend phù hợp cho học tập hoặc công việc cá nhân; remote backend thường phù hợp hơn cho nhóm và môi trường production khi cần chia sẻ state, locking, mã hóa, versioning, quyền truy cập tập trung và audit.

Hãy chọn backend dựa trên yêu cầu lưu trữ, locking, access control, khôi phục, CI/CD và năng lực vận hành. Cấu hình credential an toàn, tách state key theo ownership, hiểu rõ khác biệt giữa **-migrate-state** và **-reconfigure**, đồng thời xác minh workspace trước mỗi lần chạy. Những kiểm soát này giúp state luôn có nguồn lưu trữ đáng tin cậy và giảm nguy cơ xung đột khi nhiều người cùng quản lý hạ tầng.
