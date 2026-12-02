# Phân biệt sensitive với mã hóa và bảo vệ dữ liệu thực tế

## Mục tiêu

Trong Terraform, đánh dấu một giá trị là `sensitive` giúp che giá trị đó khỏi phần lớn đầu ra hiển thị của CLI và plan. Tuy nhiên, nhãn này không tự mã hóa dữ liệu, không ngăn người có quyền đọc state lấy được secret và cũng không bảo vệ file plan, log hoặc bản sao lưu. Nếu nhầm redaction với encryption, nhóm có thể vô tình lưu mật khẩu, token hoặc private key ở nơi nhiều người có thể truy cập.

Bài học này phân biệt ba việc thường bị nhầm lẫn: che giá trị khi hiển thị, mã hóa dữ liệu khi lưu/truyền và kiểm soát ai được phép đọc hoặc sử dụng bí mật. Bạn sẽ học cách giảm dữ liệu nhạy cảm đi vào state/plan, bảo vệ backend và artifact, sử dụng secret manager cùng credential ngắn hạn, và xác định khi nào cần ephemeral values hoặc write-only arguments.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong chương `Bảo mật và bí mật`, trọng tâm là bảo vệ dữ liệu nhạy cảm trong toàn bộ vòng đời Terraform, từ input, provider, state và plan tới backend, CI/CD và vận hành.

Sau khi hoàn thành, bạn có thể:

- Giải thích `sensitive = true` làm gì và không làm gì.
- Phân biệt redaction, encryption, access control và giảm lưu trữ secret.
- Nhận diện những nơi Terraform có thể lưu hoặc làm lộ dữ liệu nhạy cảm.
- Bảo vệ state, saved plan, log, backup và backend bằng nhiều lớp kiểm soát.
- Truyền secret qua secret manager hoặc cơ chế cấp credential ngắn hạn.
- Hiểu giới hạn khi đọc secret bằng data source của provider.
- Nhận biết ephemeral values và write-only arguments theo khả năng của phiên bản Terraform/provider.
- Thiết kế quy trình CI/CD giảm nguy cơ secret xuất hiện trong source, log và artifact.
- Xử lý secret đã bị commit hoặc lộ mà không nhầm việc xóa file với thu hồi credential.

## Bốn khái niệm cần phân biệt

| Cơ chế | Mục đích | Ví dụ | Không giải quyết được |
|---|---|---|---|
| Redaction (`sensitive`) | Che giá trị trong đầu ra hiển thị của Terraform | CLI hiển thị `(sensitive value)` | Không mã hóa state hoặc plan; không chặn người có quyền đọc state |
| Encryption | Làm dữ liệu không thể đọc nếu không có khóa phù hợp | Mã hóa backend state bằng KMS; TLS khi truyền | Không ngăn người dùng được cấp quyền hợp lệ đọc secret sau giải mã |
| Access control | Giới hạn ai được đọc, ghi, giải mã hoặc dùng dữ liệu | IAM role, RBAC, bucket policy, secret policy | Không tự mã hóa bản sao đã bị tải xuống hoặc commit |
| Data minimization / ephemeral | Hạn chế secret tồn tại trong state/plan lâu dài | Credential ngắn hạn, ephemeral value, write-only argument | Không thay thế kiểm soát quyền và bảo vệ dữ liệu trong lúc sử dụng |

Các lớp này bổ sung cho nhau. Một secret nên được che khi hiển thị, mã hóa khi lưu/truyền, chỉ cấp cho identity cần thiết và tránh ghi vào state/plan nếu Terraform không cần lưu giá trị đó.

## `sensitive` thực sự làm gì?

Terraform cho phép đánh dấu input variable và output là nhạy cảm:

```hcl
variable "database_password" {
  description = "Mật khẩu khởi tạo database."
  type        = string
  sensitive   = true
}

output "database_password" {
  value     = var.database_password
  sensitive = true
}
```

Khi giá trị nhạy cảm được dùng trong resource hoặc biểu thức, Terraform theo dõi tính nhạy cảm và che giá trị trong các đầu ra CLI thông thường. Ví dụ plan có thể hiển thị:

```text
password = (sensitive value)
```

Điều này giảm khả năng người vô tình nhìn thấy secret trong terminal, pull request review hoặc log CI. Tuy nhiên, giá trị vẫn có thể được lưu trong Terraform state hoặc plan file nếu nó được dùng làm đối số cần lưu của resource/provider.

`sensitive` là nhãn kiểm soát hiển thị, không phải lệnh mã hóa. Nó không tự bật encryption cho local state, remote backend, saved plan, crash log hoặc bản backup.

### Những điều sensitive không bảo đảm

- Không ngăn người có quyền đọc state lấy giá trị gốc.
- Không tự mã hóa file `terraform.tfstate` hoặc file plan nhị phân.
- Không xóa secret khỏi lịch sử Git, shell history, log hay artifact đã tạo.
- Không ngăn provider gửi giá trị tới API của nền tảng đích.
- Không tự thu hồi hoặc xoay vòng credential khi có sự cố.
- Không biến một secret thành an toàn nếu nó được đưa vào tên resource, tag, URL hoặc thông báo lỗi.

Vì vậy, không dùng `sensitive = true` như bằng chứng duy nhất rằng dữ liệu đã được bảo vệ.

## Secret có thể xuất hiện ở đâu trong quy trình Terraform?

Một secret có thể đi qua nhiều thành phần:

```text
Secret manager / CI identity
          |
          v
Input variable / environment
          |
          v
Terraform expression and provider
          |
          +------> Provider API / target service
          |
          +------> Plan and state (nếu thuộc tính được lưu)
          |
          +------> CLI output, debug log, test artifact
          |
          +------> Backup, cache, CI artifact, local disk
```

Các điểm cần rà soát:

| Vị trí | Nguy cơ | Biện pháp |
|---|---|---|
| `.tf` source | Hard-code secret trong repository | Không đặt secret literal; dùng biến hoặc secret manager |
| `.tfvars` | File chứa password/token bị commit | Dùng file ngoài repository, quyền file hạn chế và ignore phù hợp |
| Environment variables | Secret bị lộ qua process inspection hoặc log script | Giới hạn runner, tránh echo, dùng identity ngắn hạn |
| CLI arguments | Secret có thể vào shell history hoặc process list | Tránh truyền secret trực tiếp qua command line |
| Provider configuration | Credential nằm trong cấu hình hoặc log | Dùng workload identity/credential chain và quyền tối thiểu |
| Terraform state | Giá trị thuộc tính resource/data source có thể được lưu nguyên văn | Mã hóa backend, giới hạn quyền đọc, versioning và audit |
| Saved plan | Có thể chứa input và dữ liệu nhạy cảm cần cho apply | Bảo vệ artifact, hạn chế tải xuống và đặt retention ngắn |
| Debug/crash log | Có thể chứa request, response hoặc giá trị nhạy cảm | Không bật debug rộng trong CI; bảo vệ log và xóa theo retention |
| Backup/cache | Bản sao có thể tồn tại lâu hơn state chính | Mã hóa, kiểm soát truy cập và chính sách xóa/retention |

State và plan là dữ liệu nhạy cảm ngay cả khi CLI đã che các giá trị. Hãy giả định người có quyền đọc raw state hoặc plan có thể lấy được các giá trị mà Terraform đã lưu trong đó.

## Ví dụ: sensitive value vẫn nằm trong state

Giả sử resource database nhận mật khẩu:

```hcl
variable "db_password" {
  type      = string
  sensitive = true
}

resource "example_database" "main" {
  name     = "orders"
  password = var.db_password
}
```

CLI có thể che giá trị password khi hiển thị plan. Nhưng nếu provider/resource schema lưu thuộc tính này trong state, Terraform vẫn phải giữ giá trị để quản lý resource ở các lần chạy sau. Người có quyền đọc state raw hoặc truy cập backend có thể lấy được password.

Không giả định rằng đánh dấu variable `sensitive` sẽ khiến provider bỏ qua việc lưu thuộc tính. Cần kiểm tra tài liệu resource/provider và schema của argument đó. Nếu provider hỗ trợ write-only argument hoặc Terraform hỗ trợ một ephemeral flow phù hợp, cân nhắc sử dụng để tránh lưu secret trong state/plan.

### Cẩn thận với output

Output có thể được đánh dấu sensitive để che giá trị trong CLI:

```hcl
output "service_token" {
  value     = var.service_token
  sensitive = true
}
```

Output nhạy cảm vẫn có thể nằm trong state. Các thao tác xuất output ở dạng raw/JSON hoặc đọc state trực tiếp có thể trả về giá trị thật. Không tạo output secret chỉ để tiện debug hoặc chia sẻ giữa module; chỉ công bố dữ liệu mà consumer thực sự cần.

## Encryption: bảo vệ dữ liệu khi lưu và truyền

Encryption at rest bảo vệ dữ liệu khi nằm trên storage. Encryption in transit bảo vệ dữ liệu trên đường truyền giữa Terraform, backend, provider và dịch vụ.

### Mã hóa khi truyền

- Dùng HTTPS/TLS cho kết nối tới remote backend, registry, secret manager và API provider.
- Xác minh chứng thư TLS; không tắt kiểm tra TLS để khắc phục lỗi kết nối.
- Tránh truyền secret qua URL hoặc query string vì URL có thể xuất hiện trong log/proxy.
- Dùng endpoint và network path được tổ chức phê duyệt.

### Mã hóa khi lưu

- Bật encryption cho remote backend và chọn customer-managed key khi yêu cầu tổ chức cần.
- Với S3 backend, cấu hình mã hóa phía server bằng SSE-S3 hoặc SSE-KMS theo chính sách; giới hạn quyền dùng KMS key.
- Với Azure Storage hoặc Google Cloud Storage, xác minh encryption at rest, key policy và phạm vi account/project.
- Mã hóa local disk, workspace, runner volume và nơi chứa backup.
- Bảo vệ plan file, log và artifact bằng cùng mức phân loại dữ liệu phù hợp.

Encryption at rest không thay thế access control. Nếu role có quyền đọc object và dùng khóa giải mã, role đó vẫn có thể lấy nội dung state. Tách quyền đọc object, quyền dùng KMS key và quyền apply để giảm phạm vi truy cập.

## Bảo vệ remote state backend

Remote backend thường là nơi tập trung state của nhiều môi trường. Cần cấu hình nhiều lớp:

1. **Encryption:** mã hóa dữ liệu ở storage và dùng TLS khi truyền.
2. **Identity:** sử dụng role/service identity riêng cho pipeline hoặc người vận hành.
3. **Least privilege:** chỉ cấp quyền tới bucket/key/container/workspace mà job cần.
4. **Locking:** bật cơ chế state locking để tránh các lần ghi đồng thời vào cùng state.
5. **Versioning/backup:** giữ phiên bản hoặc bản backup có thể phục hồi theo retention.
6. **Audit:** ghi nhận ai đọc, ghi, xóa state hoặc sử dụng khóa mã hóa.
7. **Network boundary:** giới hạn endpoint hoặc đường truy cập khi nền tảng hỗ trợ.

Ví dụ cấu hình S3 backend minh họa:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "orders/prod/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

`encrypt = true` yêu cầu mã hóa phía server cho object theo khả năng backend; hãy cấu hình bucket policy/default encryption và KMS key riêng nếu cần kiểm soát chi tiết. `use_lockfile = true` bật cơ chế native S3 lock file trong các phiên bản Terraform/backend hỗ trợ. Quyền truy cập state object và lock object cần được cấp phù hợp với tài liệu backend.

Backend encryption bảo vệ state object ở storage. Nó không tự bảo vệ local plan file đã tải xuống, log CI hoặc bản state đã export ra máy cá nhân.

## Access control và phân tách quyền

Không phải ai cần xem plan cũng cần đọc raw state; không phải ai có quyền đọc state cũng cần quyền apply. Tách vai trò theo nhiệm vụ:

| Vai trò | Quyền cần thiết |
|---|---|
| Pull request validation | Đọc source, tải provider/module; không cần quyền thay đổi hạ tầng |
| Plan job | Đọc state và đọc resource từ provider; quyền backend theo đúng state |
| Apply job | Quyền cập nhật resource và ghi state; chỉ chạy sau approval |
| State administrator | Quản lý backup, versioning, recovery và policy backend |
| Security/audit | Đọc audit log và metadata cần thiết; không mặc định cần raw secret trong state |

Dùng identity riêng cho từng môi trường hoặc state khi cần cách ly. Ví dụ job development không nên có quyền đọc state production chỉ vì cả hai state nằm trong cùng bucket.

Với KMS, tách quyền truy cập object khỏi quyền giải mã khi có thể. Với secret manager, cấp quyền đọc đúng secret/path cần dùng thay vì quyền đọc toàn bộ vault/project.

## Quản lý secret bằng secret manager

Không lưu password, API token hoặc private key lâu dài trong HCL. Dùng secret manager như AWS Secrets Manager, Azure Key Vault, Google Secret Manager hoặc nền tảng nội bộ để cấp dữ liệu khi cần.

Có hai cách tiếp cận phổ biến:

- Terraform chỉ cấu hình tham chiếu hoặc policy để workload đọc secret lúc runtime. Đây thường là cách giảm việc secret đi qua Terraform state.
- Terraform cần secret trong lúc provision, ví dụ đặt password khởi tạo database. Khi đó cần hiểu giá trị có đi vào plan/state không, chọn ephemeral/write-only nếu hỗ trợ, và bảo vệ state nếu không thể tránh lưu.

Ví dụ ưu tiên workload đọc secret lúc runtime:

```hcl
resource "aws_iam_role_policy" "app_read_secret" {
  role = aws_iam_role.app.name

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["secretsmanager:GetSecretValue"]
      Resource = var.database_secret_arn
    }]
  })
}
```

Terraform quản lý quyền truy cập và ARN của secret; ứng dụng lấy giá trị secret khi chạy bằng workload identity. Cách này giúp Terraform không cần đọc nội dung secret để tạo resource ứng dụng.

Nếu dùng data source để đọc secret vào Terraform, giá trị có thể được ghi vào state. Ví dụ đọc `secret_string` rồi truyền vào resource có thể làm secret xuất hiện trong state và plan, dù biến hoặc output đã được đánh dấu sensitive. Hãy kiểm tra provider documentation và state behavior trước khi chọn cách này.

## Credential ngắn hạn và workload identity

Ưu tiên credential có thời hạn ngắn thay cho access key dài hạn:

- CI/CD dùng OIDC federation để assume cloud role.
- Workload trên cloud dùng instance profile, managed identity hoặc service account.
- Developer dùng SSO/profile được tổ chức quản lý.
- Secret manager cấp token tạm thời hoặc dynamic database credential.

Credential ngắn hạn giảm thời gian sử dụng được nếu bị lộ và tránh phải lưu key lâu dài trong repository. Tuy nhiên, token tạm thời vẫn có thể bị lộ trong process, log hoặc plan trong thời gian hiệu lực; vẫn cần bảo vệ runner và giới hạn quyền.

Không nhúng access key vào provider block:

```hcl
# Không nên hard-code credential trong cấu hình.
provider "aws" {
  region     = "ap-southeast-1"
  access_key = "EXAMPLE_ACCESS_KEY"
  secret_key = "EXAMPLE_SECRET_KEY"
}
```

Thay vào đó, để AWS provider sử dụng credential chain của môi trường hoặc role được assume theo cấu hình an toàn. Không ghi secret vào `terraform.tfvars`, command line hoặc file mẫu được commit.

## Ephemeral values: tránh ghi dữ liệu tạm vào state/plan

Terraform hỗ trợ ephemeral values từ phiên bản 1.10.0. Ephemeral value chỉ tồn tại trong thời gian Terraform thực hiện operation và được thiết kế để không ghi vào state hoặc plan file. Có thể đánh dấu input variable là `ephemeral = true`:

```hcl
variable "bootstrap_token" {
  description = "Token tạm dùng trong bước bootstrap."
  type        = string
  sensitive   = true
  ephemeral   = true
}
```

`sensitive` và `ephemeral` giải quyết hai vấn đề khác nhau:

- `sensitive = true`: che giá trị khi Terraform hiển thị.
- `ephemeral = true`: loại giá trị khỏi state và plan persistence theo các quy tắc ephemeral.

Ephemeral value chỉ được dùng trong những ngữ cảnh cho phép giá trị tạm thời, chẳng hạn provider configuration, provisioner connection, ephemeral resource hoặc write-only argument được hỗ trợ. Không thể đưa một ephemeral value vào thuộc tính resource bình thường rồi kỳ vọng Terraform lưu lại mà không có giá trị trong state.

Ví dụ dùng token tạm trong provider configuration:

```hcl
provider "example" {
  token = var.bootstrap_token
}
```

Khả năng sử dụng cụ thể phụ thuộc provider và ngữ cảnh. Hãy xác minh schema/argument có chấp nhận ephemeral value; nếu Terraform báo ephemeral value không được dùng tại vị trí đó, không loại bỏ `ephemeral` chỉ để làm cấu hình chạy được mà chưa đánh giá việc secret sẽ đi vào state.

## Write-only arguments: gửi secret mà không lưu lại giá trị

Một số provider/resource hỗ trợ write-only argument. Terraform gửi giá trị tới API trong thao tác cần thiết nhưng không lưu giá trị đó vào state hoặc plan như một thuộc tính có thể đọc lại. Đây là cơ chế phù hợp cho các trường password/token nếu resource schema có hỗ trợ.

Terraform hỗ trợ write-only managed resource arguments từ phiên bản 1.11.0; việc dùng được hay không còn phụ thuộc provider và resource cụ thể. Một số resource dùng cặp thuộc tính như `password_wo` và `password_wo_version`: một trường nhận secret để ghi, trường version giúp Terraform biết khi nào cần gửi lại giá trị mới mà không cần lưu chính password.

Ví dụ khái niệm:

```hcl
variable "db_password" {
  type        = string
  sensitive   = true
  ephemeral   = true
  description = "Mật khẩu mới cấp cho database."
}

variable "db_password_version" {
  type        = string
  description = "Phiên bản secret để kích hoạt lần ghi password mới."
}

# Tên argument minh họa; phải dùng đúng tên write-only
# được provider resource thực tế hỗ trợ.
resource "example_database" "main" {
  name                 = "orders"
  password_wo          = var.db_password
  password_wo_version  = var.db_password_version
}
```

Ví dụ write-only argument yêu cầu Terraform 1.11.0 trở lên. Không sao chép tên argument minh họa vào resource thật nếu provider không định nghĩa chúng. Kiểm tra tài liệu provider version đang khóa để biết resource nào có write-only argument, kiểu dữ liệu, giới hạn và cơ chế trigger cập nhật.

Nếu provider không hỗ trợ write-only argument, cần đánh giá các phương án: để workload tự lấy secret khi runtime, dùng ephemeral resource/flow nếu phù hợp, hoặc chấp nhận secret được lưu trong state nhưng tăng cường mã hóa, access control, retention và rotation.

## `nonsensitive` và nguy cơ bỏ nhãn bảo vệ

Terraform cung cấp hàm `nonsensitive` để loại bỏ nhãn sensitive khỏi một giá trị khi người viết cấu hình xác nhận phần dữ liệu đó không còn nhạy cảm:

```hcl
locals {
  masked_identifier = nonsensitive(var.service_identifier)
}
```

Chỉ dùng khi giá trị thực sự không bí mật. Không áp dụng `nonsensitive` lên password, token hoặc object chứa secret chỉ để Terraform in giá trị ra plan. Việc bỏ nhãn có thể làm lộ dữ liệu trong CLI, log, policy output và review.

Hàm `issensitive` có thể kiểm tra một giá trị có đang mang nhãn sensitive hay không, hữu ích khi viết biểu thức hoặc module cần xác minh luồng dữ liệu. Nhưng kiểm tra nhãn không thay thế việc xác minh dữ liệu có thực sự là secret và có được lưu an toàn hay không.

## Bảo vệ file plan, log và artifact

Saved plan là artifact cần bảo vệ. Nó có thể chứa giá trị đầu vào, dữ liệu state và thông tin provider đã thu thập. Dù output terminal redacted, không nên coi file plan là dữ liệu công khai.

Quy tắc vận hành:

- Không commit `*.tfstate`, `*.tfstate.*`, saved plan, `.tfplan` hoặc file `.tfvars` chứa secret.
- Đưa các file này vào `.gitignore`, nhưng nhớ `.gitignore` không xóa file đã được Git tracking.
- Giới hạn quyền đọc artifact của pipeline và đặt retention ngắn.
- Không upload plan/state vào issue, chat công khai hoặc log không được phân loại.
- Không bật `TF_LOG=TRACE` trong pipeline thông thường; debug log có thể chứa request/response nhạy cảm.
- Khi cần debug, dùng môi trường cô lập, giới hạn thời gian và quyền đọc log; xóa artifact theo chính sách sau khi xử lý.
- Bảo vệ crash log, cache và backup như state nếu chúng có thể chứa cùng dữ liệu.

Ví dụ `.gitignore` tối thiểu:

```gitignore
*.tfstate
*.tfstate.*
*.tfplan
*.plan
*.tfvars
*.tfvars.json
.terraform/
crash.log
crash.*.log
```

Đây là biện pháp giảm nguy cơ commit nhầm, không phải cơ chế mã hóa hoặc phân quyền. Nếu file đã được tracking, cần xử lý lịch sử Git và thu hồi secret theo quy trình incident.

## State backup, versioning và rotation

State có thể chứa secret trong nhiều năm nếu không có chính sách retention. Khi bảo vệ backend:

1. Bật versioning hoặc cơ chế backup có thể phục hồi.
2. Mã hóa cả bản chính và bản backup.
3. Giới hạn người có quyền đọc/restore state.
4. Ghi audit cho thao tác đọc, ghi, xóa và khôi phục.
5. Kiểm tra thời hạn lưu trữ và quy định xóa dữ liệu.
6. Diễn tập restore để xác nhận backup dùng được.
7. Khi secret bị lộ, rotate credential ở hệ thống đích; sau đó cập nhật Terraform/secret manager và đánh giá các bản state/plan cũ.

Xóa một giá trị khỏi HCL không đồng nghĩa secret đã biến mất khỏi state history, object version, backup hoặc plan artifact cũ. Rotation là thao tác thay credential ở hệ thống thực; xóa file chỉ là một phần của việc xử lý dấu vết.

## Xử lý khi secret đã bị lộ

Nếu secret bị commit, xuất hiện trong log hoặc bị tải xuống ngoài phạm vi:

1. Xác định loại credential, resource/service và phạm vi quyền của nó.
2. Thu hồi hoặc rotate credential ở hệ thống đích càng sớm càng tốt; không chỉ xóa dòng khỏi HCL.
3. Kiểm tra audit log để xác định có sử dụng trái phép hay không.
4. Cấp credential mới qua secret manager hoặc workload identity.
5. Cập nhật Terraform và pipeline; tạo plan mới để xác minh.
6. Hạn chế quyền truy cập state, plan, log, artifact và bản backup có chứa secret cũ.
7. Xử lý lịch sử Git và artifact theo quy trình tổ chức; giả định bản sao cũ có thể vẫn tồn tại.
8. Ghi incident, owner, thời điểm rotate và biện pháp ngăn tái diễn.

Không chia sẻ lại secret bị lộ trong ticket hoặc báo cáo. Chỉ ghi định danh secret, nơi xuất hiện và trạng thái rotation; dùng kênh bảo mật để trao đổi thông tin cần thiết.

## Thiết kế quy trình CI/CD an toàn

Một pipeline Terraform nên tách job kiểm tra, plan và apply, đồng thời dùng identity riêng:

```text
Pull request
    |
    v
Static validation (không cần secret production)
    |
    v
Plan job (read state + read cloud, identity giới hạn)
    |
    v
Policy / review / approval
    |
    v
Apply job (write resource + state, credential ngắn hạn)
    |
    v
Post-deploy verification
```

Các nguyên tắc quan trọng:

- Dùng OIDC/workload identity để cấp credential ngắn hạn cho runner.
- Không đưa secret vào source, command line hoặc output của pipeline.
- Dùng secret manager khi job thật sự cần giá trị bí mật.
- Dùng `sensitive` để giảm hiển thị; dùng ephemeral/write-only khi phù hợp để giảm persistence.
- Bảo vệ saved plan bằng quyền artifact và retention; chỉ apply plan đã được review.
- Tách plan role và apply role khi kiến trúc cho phép.
- Giới hạn state access theo backend key/workspace và môi trường.
- Không dùng chung production credential với test/mock job.
- Masking log của CI là lớp bổ sung; không thay thế việc ngăn secret đi vào log.
- Ghi audit cho ai tạo plan, ai phê duyệt và identity nào thực hiện apply.

## Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
|---|---|
| `sensitive = true` mã hóa password | Nó chủ yếu che giá trị trong đầu ra hiển thị; state/plan có thể vẫn lưu giá trị |
| Remote backend tự động an toàn | Cần encryption, IAM, locking, versioning, audit và network control |
| Secret manager nghĩa là Terraform không lưu secret | Nếu Terraform đọc secret vào data source và dùng trong resource argument thông thường, state có thể chứa giá trị |
| `.gitignore` bảo vệ state | Nó chỉ ngăn một số file mới bị thêm nhầm; không mã hóa và không gỡ file đã tracking |
| Xóa secret khỏi Git là đủ | Credential cần được rotate; bản sao cũ có thể còn trong history, cache, artifact và backup |
| Mask log của CI ngăn mọi rò rỉ | Secret có thể bị biến đổi, encode, ghi qua tool khác hoặc xuất hiện trong artifact |
| Ephemeral value dùng được ở mọi thuộc tính | Chỉ được dùng trong các ngữ cảnh ephemeral được Terraform cho phép |
| Mọi provider resource đều có write-only argument | Cần provider/resource cụ thể hỗ trợ và tài liệu hóa argument đó |

## Checklist bảo vệ dữ liệu thực tế

- [ ] Không hard-code password, token, private key hoặc access key trong HCL.
- [ ] Input/output nhạy cảm được đánh dấu `sensitive` để hạn chế hiển thị.
- [ ] Đã kiểm tra liệu resource/provider có lưu secret trong state hay plan không.
- [ ] Ưu tiên workload identity và credential ngắn hạn.
- [ ] Dùng secret manager với quyền đọc đúng secret/path cần thiết.
- [ ] Xem xét ephemeral values hoặc write-only arguments khi Terraform/provider hỗ trợ.
- [ ] Backend state được mã hóa khi lưu và truyền.
- [ ] State, plan, backup, log và artifact có access control và retention phù hợp.
- [ ] State locking, versioning và audit được bật theo yêu cầu backend.
- [ ] Plan/apply identity được phân tách và giới hạn quyền.
- [ ] Không commit state, plan hoặc tfvars có secret; `.gitignore` đã được cấu hình.
- [ ] Có quy trình rotate credential và xử lý incident khi secret bị lộ.
- [ ] Đã diễn tập restore state và kiểm tra chính sách retention.

## Bài tự kiểm tra

1. `sensitive = true` khác encryption at rest ở điểm nào?
2. Vì sao một password đã được redacted trong plan output vẫn có thể nằm trong state?
3. Ai có thể đọc secret từ raw state và cần kiểm soát quyền đó như thế nào?
4. Vì sao đọc secret qua data source của provider không mặc định loại secret khỏi state?
5. Ephemeral values khác sensitive values như thế nào?
6. Write-only argument giúp giảm dữ liệu lưu trong state/plan ra sao?
7. Vì sao backend encryption không thay thế IAM và KMS key policy?
8. Khi secret bị commit vào Git, vì sao cần rotate credential thay vì chỉ xóa file?

Bạn hoàn thành bài khi có thể giải thích chính xác `sensitive` bảo vệ phần hiển thị nào, xác định nơi secret thực sự được lưu, thiết kế encryption và access control cho state/plan, và chọn cơ chế ephemeral/write-only hoặc runtime secret retrieval để giảm dữ liệu bí mật tồn tại lâu dài.

Trong module Terraform, hãy coi `sensitive` là lớp che hiển thị, không phải biện pháp bảo mật dữ liệu toàn diện. Bảo vệ state, plan, log và backup bằng encryption cùng access control; ưu tiên credential ngắn hạn và secret manager; giảm việc lưu secret bằng runtime retrieval, ephemeral values hoặc write-only arguments khi được hỗ trợ. Khi có rò rỉ, rotate credential và xử lý mọi bản sao có thể còn tồn tại.

## Tài liệu tham khảo

- [Terraform: Sensitive data](https://developer.hashicorp.com/terraform/language/manage-sensitive-data)
- [Terraform: Ephemeral values](https://developer.hashicorp.com/terraform/language/manage-sensitive-data/ephemeral)
- [Terraform S3 backend](https://developer.hashicorp.com/terraform/language/backend/s3)
