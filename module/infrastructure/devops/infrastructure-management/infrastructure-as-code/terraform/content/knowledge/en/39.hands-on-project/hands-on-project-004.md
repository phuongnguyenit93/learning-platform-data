# Thiết lập backend từ xa, khóa state và làm việc bằng pull request

Một nhóm có thể cùng quản lý hạ tầng bằng Terraform khi mọi người sử dụng chung một nguồn state, có cơ chế khóa để tránh ghi đè đồng thời và review thay đổi trước khi apply. Nếu mỗi người giữ state cục bộ riêng, các bản state có thể lệch nhau, resource bị tạo trùng hoặc thay đổi của người này bị ghi đè bởi người khác.

Bài thực hành này xây dựng quy trình làm việc theo nhóm: chuẩn bị remote backend, bật versioning và mã hóa cho state, cấp quyền tối thiểu, bật state locking, tách state theo môi trường và dùng pull request (PR) để review Terraform plan trước khi triển khai. Ví dụ sử dụng S3 backend để minh họa; các nguyên tắc tương tự áp dụng cho những backend từ xa khác.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, bài học kết nối backend, state, locking, Git và CI/CD thành một quy trình có thể kiểm soát từ lúc tạo branch tới lúc apply và theo dõi sau triển khai.

## Mục tiêu

Sau bài học, người học có thể:

- Giải thích vì sao nhóm cần remote backend thay vì chia sẻ file state cục bộ.
- Thiết kế backend có versioning, encryption, access control và audit.
- Cấu hình S3 backend với state locking phù hợp phiên bản Terraform.
- Phân biệt quyền truy cập state, quyền gọi provider API và quyền CI.
- Tách state theo môi trường và hiểu giới hạn của Terraform workspaces.
- Khởi tạo hoặc migrate backend an toàn.
- Thiết kế PR workflow có format, validate, plan, review và apply sau merge.
- Bảo vệ plan artifact, state và credentials trong pipeline.
- Xử lý lock contention và nhận diện lock bị bỏ lại sau sự cố.
- Hoàn thành một bài lab end-to-end với checklist bàn giao.

## 1. Bài toán khi nhiều người cùng dùng local state

Mặc định, Terraform có thể lưu state trong file cục bộ terraform.tfstate. Cách này tiện cho thử nghiệm cá nhân, nhưng không phù hợp khi nhiều người hoặc CI cùng thay đổi một môi trường.

Ví dụ:

1. Kỹ sư A và kỹ sư B cùng checkout một repository.
2. Cả hai có bản state cục bộ riêng từ thời điểm ban đầu.
3. A apply thay đổi tạo một subnet mới và state cục bộ của A được cập nhật.
4. B apply từ state cũ, không biết subnet mới đã tồn tại.
5. B có thể tạo thay đổi trùng, gặp xung đột tên hoặc ghi nhận sai resource mapping.
6. Nếu một bản state cũ được commit hoặc chép đè lên bản mới, nhóm có thể mất metadata quản lý quan trọng.

Git không phải cơ chế state locking. Commit một file state không bảo đảm hai lần apply được tuần tự hóa, cũng không bảo vệ state khỏi việc ghi đồng thời.

Remote backend giải quyết việc lưu state ở một vị trí dùng chung. Backend hỗ trợ locking có thể giữ khóa trong khi Terraform thực hiện thao tác cần khóa, giúp các tiến trình khác không ghi cùng state đồng thời.

## 2. Kiến trúc làm việc tổng thể

Quy trình thực hành có các thành phần:

- Git repository lưu HCL, module, provider lock file và pipeline definition.
- Remote backend lưu state theo từng môi trường.
- Lock mechanism ngăn các thao tác ghi state xung đột.
- CI chạy kiểm tra và tạo plan cho PR.
- Người review xem plan, kiểm tra tác động và phê duyệt.
- Apply chỉ chạy từ nhánh được bảo vệ hoặc protected environment.
- Cloud provider nhận request từ identity của CI có quyền phù hợp.

```mermaid
flowchart TD
    A[Developer creates branch] --> B[Commit Terraform changes]
    B --> C[Open pull request]
    C --> D[CI: fmt, init, validate]
    D --> E[CI: plan against remote state]
    E --> F[Review plan and policy checks]
    F --> G{Approved and checks pass?}
    G -->|No| H[Revise or close PR]
    G -->|Yes| I[Merge to protected branch]
    I --> J[Protected apply job]
    J --> K[Acquire state lock]
    K --> L[Call provider APIs]
    L --> M[Write remote state]
    M --> N[Release lock and report result]
```

Remote backend và Git giải quyết hai loại dữ liệu khác nhau: Git lưu lịch sử thay đổi cấu hình; backend lưu trạng thái Terraform quan sát được của hạ tầng. PR review kết nối hai phần đó bằng plan.

## 3. Remote backend lưu những gì?

Backend lưu state để các lần chạy Terraform có thể tiếp tục quản lý cùng tập resource. Backend không lưu toàn bộ source code của dự án và không thay thế Git.

Một backend cần được đánh giá theo các tiêu chí:

| Tiêu chí | Câu hỏi cần trả lời |
| --- | --- |
| Durability | State có được lưu trong dịch vụ bền vững và có versioning không? |
| Locking | Backend có cơ chế khóa state được hỗ trợ không? |
| Encryption | Dữ liệu được mã hóa khi truyền và khi lưu như thế nào? |
| Access control | Ai được đọc, ghi, xóa state và lock? |
| Audit | Có thể truy vết ai truy cập hoặc thay đổi state không? |
| Recovery | Có thể khôi phục phiên bản state trước đó không? |
| Isolation | Có thể tách state giữa dev, staging và production không? |
| Availability | Runner có network path và quyền truy cập backend khi cần không? |

State có thể chứa giá trị nhạy cảm do provider ghi nhận. Hãy coi quyền đọc state gần tương đương quyền đọc dữ liệu cấu hình nhạy cảm của hạ tầng.

## 4. Chuẩn bị backend trước khi dùng

Backend phải tồn tại và có thể truy cập trước khi Terraform khởi tạo root module sử dụng backend đó. Ví dụ, S3 bucket lưu state phải được tạo trước lần terraform init của stack ứng dụng.

Một cách tổ chức là có một stack bootstrap nhỏ quản lý nền tảng state:

- S3 bucket riêng cho Terraform state.
- Versioning bật.
- Public access bị chặn.
- Server-side encryption được bật.
- Lifecycle và retention phù hợp.
- Bucket policy chỉ cho phép identity cần thiết.
- CloudTrail hoặc audit log theo dõi truy cập nếu kiến trúc yêu cầu.
- KMS key và key policy nếu dùng customer-managed key.

Stack bootstrap có thể dùng local state trong giai đoạn đầu hoặc một backend đã tồn tại độc lập. Không đặt bucket backend và stack đang cần bucket đó vào cùng một lần khởi tạo backend nếu điều này tạo vòng phụ thuộc.

Ví dụ HCL rút gọn cho bucket bootstrap:

```hcl
resource "aws_s3_bucket" "terraform_state" {
  bucket = var.state_bucket_name

  tags = {
    Purpose = "terraform-state"
    Managed = "terraform"
  }
}

resource "aws_s3_bucket_versioning" "terraform_state" {
  bucket = aws_s3_bucket.terraform_state.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "terraform_state" {
  bucket = aws_s3_bucket.terraform_state.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "terraform_state" {
  bucket                  = aws_s3_bucket.terraform_state.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
```

Đây là ví dụ minh họa cấu trúc. Môi trường production cần review thêm bucket policy, TLS-only access, logging, replication, KMS policy, lifecycle và quyền xóa phiên bản. Không coi việc bật versioning là đủ để chống mọi sự cố xóa hoặc compromise account.

## 5. Cấu hình S3 backend

Trong root module ứng dụng, khai báo backend type:

```hcl
terraform {
  required_version = ">= 1.10.0"

  backend "s3" {}

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

Thông tin backend được truyền riêng qua file cấu hình backend:

```hcl
bucket       = "company-terraform-state"
key          = "network/dev/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
```

Lưu file này, ví dụ backend/dev.hcl, trong repository nếu file chỉ chứa metadata không nhạy cảm và tổ chức cho phép. Không đặt access key, secret key hoặc session token trong backend config.

Khởi tạo:

```bash
terraform init -backend-config=backend/dev.hcl
```

Terraform backend config được xử lý trong giai đoạn init. Thay đổi backend hoặc backend key cần được review như thay đổi quan trọng vì có thể khiến CLI trỏ tới state khác.

## 6. State locking

State locking ngăn nhiều thao tác Terraform cùng ghi một state trong thời gian xung đột. Khi một lệnh lấy lock thành công, backend ghi nhận lock metadata để tiến trình khác biết state đang được sử dụng.

Với S3 backend, Terraform hỗ trợ lock file bằng tùy chọn use_lockfile = true. Cơ chế DynamoDB locking cũ vẫn có thể xuất hiện trong cấu hình hiện hữu để tương thích, nhưng đã được đánh dấu deprecated trong tài liệu Terraform hiện hành. Với dự án mới, hãy dùng lockfile nếu phiên bản Terraform và backend hỗ trợ; khi migrate hệ thống cũ, lập kế hoạch chuyển đổi và kiểm tra yêu cầu phiên bản trước.

Khi dùng S3 lockfile, identity cần quyền truy cập object state và object lock tương ứng. Thông thường:

- State object cần quyền đọc và ghi.
- Lock object cần quyền đọc, tạo và xóa để lấy/giải phóng khóa.
- Quyền xóa state object nên được giới hạn chặt hơn quyền cập nhật state.

Hãy kiểm tra IAM policy theo đúng bucket/key prefix thay vì cấp quyền toàn bucket hoặc toàn account.

## 7. Vì sao không tắt locking để xử lý nhanh?

Tùy chọn -lock=false bỏ qua cơ chế khóa. Nếu có một apply đang chạy, tiến trình khác có thể đọc hoặc ghi state trong thời điểm không an toàn. Hậu quả có thể là state không phản ánh đúng remote resources hoặc một lần apply bị xung đột.

Không dùng -lock=false như cách giải quyết lock contention thông thường. Khi không lấy được lock:

1. Đọc thông báo lock ID và thông tin owner.
2. Kiểm tra CI run hoặc process đang giữ lock.
3. Xác nhận run đó còn hoạt động hay đã kết thúc.
4. Chờ tiến trình hợp lệ hoàn tất hoặc yêu cầu owner xử lý.
5. Chỉ xem xét force-unlock khi đã xác nhận lock bị bỏ lại và process cũ không còn chạy.

Không xóa lock object trực tiếp bằng console/storage CLI để né quy trình. Nếu cần terraform force-unlock, xác minh workspace/backend/lock ID và ghi lại lý do trong incident/change record. Force-unlock khi một apply vẫn hoạt động có thể làm hỏng state.

## 8. Tách state theo môi trường

Một dự án có thể dùng các key khác nhau trong cùng bucket:

```text
network/
  dev/terraform.tfstate
  staging/terraform.tfstate
  prod/terraform.tfstate
application/
  dev/terraform.tfstate
  staging/terraform.tfstate
  prod/terraform.tfstate
```

Ví dụ backend config cho staging:

```hcl
bucket       = "company-terraform-state"
key          = "network/staging/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
```

Tách key giúp state độc lập và giảm nguy cơ một lần apply vô tình tác động tới môi trường khác. Với production quan trọng, cân nhắc bucket hoặc account riêng, IAM role riêng và approval environment riêng.

Không chọn key chỉ dựa trên tên branch. State identity phải ổn định và được ánh xạ rõ ràng tới workspace/environment.

## 9. Workspaces và giới hạn isolation

Terraform workspaces cho phép một cấu hình root module có nhiều state instance. Workspaces hữu ích khi cùng một cấu hình được lặp lại cho các môi trường tương tự.

Tuy nhiên, workspaces không phải ranh giới bảo mật. Các workspace thường chia sẻ cùng backend configuration và quyền truy cập backend. Nếu production cần quyền, approval, retention hoặc account boundary riêng, hãy dùng backend/key/account/role được phân tách rõ ràng.

Không dùng workspace để che giấu việc hai môi trường có topology hoặc lifecycle rất khác nhau. Khi môi trường cần cấu hình, quyền hoặc quy trình thay đổi riêng, tách root module hoặc state có thể dễ kiểm soát hơn.

## 10. Credentials cho backend và provider

Backend và provider có thể cần hai tập quyền khác nhau:

- Backend identity: đọc/ghi state và quản lý lock.
- Provider identity: đọc và thay đổi cloud resources.

Không nhất thiết dùng cùng một role với quyền quản trị rộng cho cả hai. Tách quyền giúp giới hạn blast radius và dễ audit.

Trong CI, ưu tiên workload identity/OIDC hoặc cơ chế credential ngắn hạn của nền tảng thay vì access key dài hạn. Trust policy nên giới hạn repository, branch, workflow và environment được phép nhận role.

Không commit credentials vào:

- HCL hoặc backend config.
- .tfvars trong Git.
- Pipeline YAML.
- Shell script hoặc command line.
- PR comment, build log hoặc artifact công khai.

Với local development, dùng profile/credential chain được tổ chức phê duyệt. Với CI, cấp quyền theo job và thu hồi tự động khi job kết thúc.

## 11. Quyền truy cập tối thiểu

Tách quyền theo vai trò:

| Identity | Backend | Provider API | Mục đích |
| --- | --- | --- | --- |
| Developer local | Có thể đọc state theo policy; thường không có quyền apply production | Read-only hoặc quyền dev | Phát triển và tạo plan phù hợp |
| PR plan job | Đọc state và lock theo nhu cầu plan | Read-only/data-source permissions | Tạo plan để review |
| Protected apply job | Đọc/ghi state và lock | Quyền thay đổi resource trong scope | Apply sau merge/approval |
| Recovery operator | Quyền restore state có kiểm soát | Quyền điều tra/khôi phục cần thiết | Xử lý sự cố |

Terraform plan đôi khi cần provider read permissions và backend lock. Không giả định plan hoàn toàn không có side effect ở mọi provider/data source; hãy review data sources, external calls và policy.

## 12. Khởi tạo backend lần đầu

Quy trình ban đầu:

1. Tạo và kiểm tra bucket/backend bằng stack bootstrap.
2. Xác minh versioning, encryption, public access block và audit.
3. Cấp quyền backend identity theo đúng prefix.
4. Tạo file backend config không chứa secret.
5. Thêm backend block vào root module.
6. Chạy terraform init -backend-config=backend/dev.hcl.
7. Xác nhận workspace và backend identity đúng.
8. Chạy terraform plan và review trước lần apply đầu tiên.

Nếu thư mục đang có local state, terraform init có thể hỏi có migrate state sang backend mới hay không. Đọc kỹ thông báo và chọn migration khi đó là mục tiêu dự kiến.

## 13. Migrate từ local state sang remote backend

Trước migration:

- Dừng mọi apply khác cho root module.
- Xác nhận local state là bản mới nhất.
- Sao lưu local state vào vùng bảo vệ.
- Xác nhận backend mới đúng bucket, key và region.
- Xác nhận quyền ghi state và tạo lock.
- Ghi lại workspace hiện tại.

Sau đó chạy:

```bash
terraform init -backend-config=backend/dev.hcl -migrate-state
```

Đọc kỹ câu hỏi xác nhận và thông báo migration. Sau khi hoàn tất:

1. Kiểm tra state trong backend.
2. Chạy terraform state list để xác nhận resource addresses.
3. Chạy plan để xem có thay đổi ngoài dự kiến không.
4. Kiểm tra lock có thể được tạo và giải phóng.
5. Chỉ dọn local state sau khi backup và migration được xác minh theo policy.

terraform init -reconfigure yêu cầu CLI cấu hình lại backend mà không tự động migrate state theo cách -migrate-state thực hiện. Không dùng hai tùy chọn thay thế cho nhau; chọn theo mục tiêu và đọc hướng dẫn CLI cho phiên bản đang dùng.

## 14. Tổ chức repository cho PR workflow

Một cấu trúc tham khảo:

```text
terraform-network/
  backend/
    dev.hcl
    staging.hcl
    prod.hcl
  environments/
    dev/
      terraform.tfvars
    staging/
      terraform.tfvars
    prod/
      terraform.tfvars
  modules/
    vpc/
    subnet/
  main.tf
  variables.tf
  outputs.tf
  versions.tf
  .terraform.lock.hcl
  .gitignore
  .github/
    workflows/
      terraform-pr.yml
      terraform-apply.yml
```

Đây chỉ là một cách tổ chức. Với module có nhiều lifecycle hoặc quyền khác nhau, có thể tách thành nhiều root module/repository. Điều quan trọng là xác định rõ working directory, backend key, variable set và owner của từng state.

Ví dụ .gitignore:

```gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
crash.log
override.tf
override.tf.json
*_override.tf
*_override.tf.json
```

Giữ .terraform.lock.hcl trong Git để pin provider selections. Không commit .terraform/, state file hoặc saved plan.

## 15. Pull request workflow

Một PR nên đi qua các bước:

1. Developer tạo branch từ nhánh được bảo vệ.
2. Thay đổi HCL, variables, module hoặc backend config.
3. Chạy format và validate ở local.
4. Tạo PR với mục đích, phạm vi và rủi ro.
5. CI chạy init, validate, policy check và plan.
6. CI đưa plan summary an toàn vào PR.
7. Reviewer kiểm tra create/update/replace/destroy, IAM, network, data loss và state impact.
8. Reviewer phê duyệt và branch protection cho phép merge.
9. Protected apply job chạy từ commit đã merge.
10. Job báo kết quả, state và deployment evidence.

PR là nơi review thay đổi mong muốn trước khi thay đổi hạ tầng. Không chạy apply production tự động từ mọi branch hoặc từ mã chưa được review.

## 16. Kiểm tra local trước khi mở PR

Các lệnh thường dùng:

```bash
terraform fmt -check -recursive
terraform init -backend-config=backend/dev.hcl
terraform validate
terraform plan -var-file=environments/dev/terraform.tfvars
```

Terraform validate kiểm tra tính hợp lệ của cấu hình trong context đã khởi tạo provider/module. Nó không chứng minh quyền cloud, network connectivity hoặc kết quả apply.

Plan cần đúng backend key và biến môi trường. Trước khi review, xác nhận CLI đang ở đúng root module, workspace và account/project.

## 17. CI cho pull request

PR validation thường gồm:

- Checkout đúng commit.
- Cài Terraform version đã pin.
- Thiết lập provider credentials theo OIDC/short-lived identity.
- Khởi tạo đúng backend và workspace.
- Chạy terraform fmt -check.
- Chạy terraform validate.
- Chạy policy/security checks.
- Chạy terraform plan -out=...
- Tạo summary dễ review, không công khai dữ liệu nhạy cảm.

Plan job cần có quyền đọc state và provider API tối thiểu. Với PR từ fork hoặc nguồn không tin cậy, không cấp secret hoặc production credentials. Có thể chỉ chạy static checks cho fork, sau đó tạo plan bằng một workflow đáng tin cậy sau khi kiểm tra source và approval.

## 18. Saved plan và bảo vệ artifact

Saved plan giúp apply đúng kế hoạch đã được tạo, nhưng file plan có thể chứa thông tin nhạy cảm và phải được bảo vệ như state.

Nếu pipeline lưu plan artifact:

- Hạn chế người và workflow có quyền tải artifact.
- Dùng retention ngắn theo nhu cầu.
- Không đính kèm file plan vào PR công khai.
- Ràng buộc artifact với commit SHA, backend key, workspace và Terraform version.
- Không apply plan cũ sau khi cấu hình hoặc state đã thay đổi.
- Tạo plan mới khi artifact hết hạn hoặc không còn khớp commit.

Một số nhóm chọn chạy lại plan trong protected apply job sau merge để bảo đảm plan phản ánh commit đã merge và state hiện tại. Nhóm khác dùng saved plan đã được phê duyệt với quy trình bảo vệ artifact nghiêm ngặt. Dù chọn cách nào, phải xác định rõ reviewer đã phê duyệt plan nào và apply job sử dụng đúng plan đó.

Không chỉ dựa vào việc terraform show đánh dấu một thuộc tính là sensitive để coi file plan an toàn chia sẻ. Giới hạn truy cập file plan gốc và output đã render.

## 19. Apply sau merge

Apply job chỉ chạy từ branch hoặc commit đã được bảo vệ. Trước apply, kiểm tra:

- Commit SHA là commit đã merge và đã review.
- Backend key/workspace đúng.
- Terraform version và provider lock file đúng.
- Credentials đến từ trusted OIDC/environment.
- Không có run khác đang thay đổi cùng state.
- Required approval đã được đáp ứng.

Có thể apply trực tiếp từ cấu hình sau khi tạo plan mới:

```bash
terraform plan -out=tfplan
terraform apply tfplan
```

Nếu dùng saved plan được tạo trong PR, xác minh commit và state chưa thay đổi theo cách làm plan stale. Không dùng -auto-approve như cách bỏ qua branch protection hoặc approval; nếu CI dùng auto approval ở bước CLI, approval phải được thực thi ở protected environment trước đó.

## 20. Điều phối nhiều pipeline và state

Locking bảo vệ các thao tác cạnh tranh trên cùng state, nhưng không thay thế CI concurrency control.

Pipeline nên:

- Chỉ cho phép một apply job đồng thời trên cùng state key.
- Dùng concurrency group gắn với backend/workspace identity.
- Không hủy apply job đang thực hiện một cách tùy tiện.
- Chờ job trước hoàn tất trước khi bắt đầu apply tiếp theo.
- Giữ các state độc lập có thể chạy song song nếu dependency cho phép.

Nếu hai root module dùng hai state khác nhau nhưng cùng thay đổi một shared resource, state lock không ngăn xung đột giữa chúng. Thiết kế ownership sao cho mỗi remote resource có một state owner rõ ràng.

## 21. Branch protection và approval

Nhánh triển khai chính nên yêu cầu:

- Pull request thay vì push trực tiếp.
- Một hoặc nhiều reviewer theo mức rủi ro.
- CI required checks pass.
- CODEOWNERS review cho backend, IAM, network hoặc production.
- Không cho phép force push hoặc xóa nhánh bảo vệ tùy tiện.
- Protected environment approval trước production apply.

Các thay đổi backend, state key, IAM và encryption policy có thể ảnh hưởng mọi lần triển khai. Hãy yêu cầu reviewer có trách nhiệm với platform/security cho những file này.

## 22. Drift detection trong quy trình PR

Drift xảy ra khi remote infrastructure khác cấu hình/state mong muốn do thay đổi ngoài Terraform hoặc do hệ thống khác quản lý.

Một scheduled plan có thể phát hiện drift:

```bash
terraform plan -detailed-exitcode
```

Exit code thường phân biệt:

- 0: không có thay đổi được đề xuất.
- 1: lỗi.
- 2: có thay đổi được đề xuất.

Pipeline drift nên báo cáo và mở quy trình review; không tự động apply mọi khác biệt. Một số thay đổi ngoài Terraform có thể là emergency fix hoặc thay đổi được chủ động chấp nhận. Cần xác định owner và quyết định import, update code hay revert remote change.

## 23. Xử lý lock contention

Nếu PR plan hoặc apply không lấy được lock:

1. Ghi lại lock ID, workspace và backend key.
2. Kiểm tra run đang giữ lock trong CI/HCP Terraform hoặc process local.
3. Xác định đó là plan/apply hợp lệ đang chạy hay process đã chết.
4. Nếu job còn chạy, chờ hoàn tất.
5. Nếu job bị treo, owner xử lý theo runbook và xác minh không còn process gọi provider.
6. Chỉ force-unlock khi đã xác nhận lock orphaned.
7. Chạy plan mới để đánh giá state và remote resources.

Không xóa lock file bằng thao tác storage trực tiếp để giải quyết nhanh. Việc này bỏ qua metadata và quy trình bảo vệ mà Terraform backend sử dụng.

## 24. Phục hồi khi CI bị ngắt giữa apply

Nếu runner mất kết nối hoặc bị hủy trong lúc apply:

- Không lập tức khởi chạy apply thứ hai.
- Xác định run cũ đã kết thúc hay còn process.
- Kiểm tra lock status và backend access.
- Xem log provider và cloud audit event.
- Kiểm tra remote resources thực tế.
- Xác nhận state đã được ghi tới phiên bản nào.
- Tạo plan mới sau khi hệ thống ổn định.

Một provider request có thể đã thành công dù runner không nhận được response. Terraform không bảo đảm rollback mọi thay đổi đã xảy ra trước lỗi. Không force-unlock khi apply cũ vẫn có thể tiếp tục.

## 25. Backend migration và thay đổi key

Đổi backend hoặc state key là một thay đổi có tác động lớn. Có thể khiến Terraform nhìn thấy một state trống hoặc một state khác.

Trước migration:

- Lưu bản sao state hiện tại.
- Dừng pipeline ghi state.
- Ghi nhận workspace, backend và key cũ.
- Chuẩn bị backend/key mới và quyền IAM.
- Chọn migration hoặc reconfigure đúng mục tiêu.
- Kiểm tra resource mapping sau migration.
- Chạy plan và review trước apply.

Nếu đổi state key để tách environment, không copy state vào hai key rồi để cả hai tiếp tục quản lý cùng remote resources. Mỗi resource cần một owner state duy nhất.

## 26. Những anti-pattern cần tránh

| Anti-pattern | Rủi ro | Cách làm phù hợp |
| --- | --- | --- |
| Commit terraform.tfstate | Lộ dữ liệu và xung đột state | Remote backend có access control |
| Chia sẻ state qua chat/file share | Không có lock và audit đầy đủ | Backend dùng chung |
| Tắt lock để pipeline chạy song song | Ghi state cạnh tranh | Concurrency control theo state |
| Cấp admin cloud cho mọi PR | PR không tin cậy có thể thay đổi production | OIDC và quyền tối thiểu theo job |
| Apply từ feature branch | Chưa qua review | Apply từ protected branch |
| Đưa plan artifact công khai | Có thể lộ dữ liệu nhạy cảm | Artifact private, retention ngắn |
| Dùng một state cho mọi môi trường | Blast radius lớn | State/key/account tách biệt |
| Dùng workspace làm security boundary | Các workspace vẫn chia sẻ quyền backend | Tách identity/backend/account |
| Xóa lock object thủ công | Có thể gây ghi state đồng thời | Xác minh owner và force-unlock có kiểm soát |
| Tạo state mới rồi apply khi resource cũ còn | Duplicate hoặc replace ngoài ý muốn | Restore state hoặc import resource |

## 27. Bài thực hành end-to-end

### Bối cảnh

Nhóm Platform quản lý một VPC cho môi trường dev và production. Mã Terraform nằm trong Git repository. Nhóm muốn chuyển state từ local sang S3 remote backend, bật locking và yêu cầu mọi thay đổi đi qua PR.

### Phần A — Bootstrap backend

1. Chọn tên bucket duy nhất và region lưu state.
2. Dùng stack bootstrap tạo bucket.
3. Bật versioning, encryption và public access block.
4. Thiết lập bucket policy và IAM role cho backend access.
5. Tạo audit logging theo policy.
6. Xác minh lockfile permissions.

### Phần B — Chuyển root module sang remote state

Thêm backend block:

```hcl
terraform {
  backend "s3" {}
}
```

Tạo backend/dev.hcl:

```hcl
bucket       = "company-terraform-state"
key          = "network/dev/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
```

Thực hiện:

1. Sao lưu local state.
2. Dừng apply khác.
3. Chạy terraform init -backend-config=backend/dev.hcl -migrate-state.
4. Xác minh state đã xuất hiện ở remote backend.
5. Chạy terraform state list.
6. Chạy plan và xác nhận không có thay đổi bất ngờ.

### Phần C — Kiểm thử locking

1. Mở một terminal và chạy thao tác Terraform có thời gian đủ để giữ lock, trong môi trường lab an toàn.
2. Trong terminal thứ hai, thử chạy một thao tác cần cùng state.
3. Quan sát thông báo lock contention.
4. Chờ tiến trình đầu tiên hoàn tất.
5. Xác minh lock được giải phóng.
6. Ghi lại hành vi và không xóa lock thủ công.

Không cố tình làm hỏng state hoặc force-unlock trong bài lab thông thường.

### Phần D — Thiết lập PR workflow

1. Tạo branch feature/add-private-subnet.
2. Thay đổi HCL để thêm subnet và route cần thiết.
3. Chạy terraform fmt -check, init, validate và plan.
4. Mở PR kèm mục đích, sơ đồ tác động và plan summary.
5. CI chạy lại các kiểm tra trên đúng commit.
6. Reviewer xác minh CIDR, route, security group, environment và destroy/replace actions.
7. Merge sau khi required checks và approval pass.
8. Protected apply job chạy từ commit đã merge.
9. Xác minh state mới, resource trên cloud và pipeline result.

### Phần E — Thử nghiệm tình huống lỗi

Trả lời và mô tả quy trình cho các tình huống:

- Hai PR cùng thay đổi một state.
- Một apply job bị timeout nhưng provider có thể đã tạo resource.
- Backend lock object không thể xóa do thiếu IAM permission.
- Developer đổi nhầm backend key.
- Một plan artifact được tạo từ commit cũ.
- PR đến từ fork không đáng tin cậy.
- State hiện tại bị ghi sai nhưng remote resources vẫn còn.

Với mỗi tình huống, ghi rõ người chịu trách nhiệm, bằng chứng cần thu thập và điều kiện được phép chạy plan/apply tiếp.

## 28. Checklist review pull request

Reviewer có thể dùng checklist:

- PR giải thích mục đích và phạm vi thay đổi.
- Working directory, backend key và environment đúng.
- Provider version và .terraform.lock.hcl được kiểm soát.
- terraform fmt và terraform validate pass.
- Plan được tạo từ commit đang review.
- Các action create/update/replace/destroy đã được giải thích.
- Không có resource quan trọng bị thay thế ngoài ý muốn.
- CIDR, routing, IAM và firewall được review.
- State/backend/lock configuration không bị đổi ngoài kế hoạch.
- Không có secret trong source, tfvars, plan output hoặc PR comment.
- Policy/security checks pass.
- Required reviewer và CODEOWNERS đã phê duyệt.
- Apply job chỉ chạy từ protected branch/environment.
- Có rollback/recovery plan cho thay đổi rủi ro cao.

## 29. Bằng chứng cần lưu sau triển khai

Sau mỗi lần apply, pipeline nên lưu metadata phục vụ audit:

- Repository và commit SHA.
- PR number và reviewer approvals.
- Terraform version.
- Provider lock file digest.
- Workspace/backend key.
- CI run ID và thời điểm apply.
- Plan/apply result và resource summary.
- Approval record của protected environment.
- Links tới logs và monitoring evidence.

Không lưu raw state, credentials hoặc saved plan vào nơi người không có quyền có thể tải xuống. Nếu cần giữ plan để audit, áp dụng access control, encryption và retention tương ứng.

## 30. Tự kiểm tra

- Vì sao Git không thể thay thế remote backend và state locking?
- Remote backend cần những thuộc tính bảo vệ nào?
- S3 backend lockfile cần quyền truy cập gì?
- Vì sao backend bucket phải tồn tại trước khi terraform init?
- Khi nào dùng terraform init -migrate-state?
- Workspaces có phải ranh giới bảo mật không?
- Vì sao backend identity và provider identity nên được phân biệt?
- PR plan cần quyền gì và apply job cần quyền gì?
- Vì sao không cấp production credential cho PR từ fork?
- Saved plan có thể chứa thông tin nhạy cảm nào?
- Làm thế nào xử lý lock contention an toàn?
- Vì sao state lock không thay thế CI concurrency control?
- Cần kiểm tra gì khi CI bị ngắt giữa apply?
- Những bằng chứng nào cần lưu sau khi merge và apply?

## Tài liệu tham khảo

- Terraform backends: https://developer.hashicorp.com/terraform/language/backend
- S3 backend: https://developer.hashicorp.com/terraform/language/backend/s3
- Terraform state locking: https://developer.hashicorp.com/terraform/language/state/locking
- Terraform init: https://developer.hashicorp.com/terraform/cli/commands/init
- Terraform plan: https://developer.hashicorp.com/terraform/cli/commands/plan
- Terraform apply: https://developer.hashicorp.com/terraform/cli/commands/apply
- GitHub Actions OIDC: https://docs.github.com/actions/security-for-github-actions/security-hardening-your-deployments/about-security-hardening-with-openid-connect
