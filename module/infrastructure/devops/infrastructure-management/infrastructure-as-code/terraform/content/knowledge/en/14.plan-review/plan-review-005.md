# Kiểm tra thuộc tính nhạy cảm và dữ liệu có thể xuất hiện trong tệp plan

Terraform plan là một bản ghi chi tiết về thay đổi dự kiến của hạ tầng. Ngoài địa chỉ resource và các thao tác tạo, cập nhật, thay thế hoặc hủy, plan còn có thể chứa giá trị biến đầu vào, thuộc tính resource, kết quả data source và dữ liệu đã đọc từ state. Trong số đó có thể có mật khẩu, token, private key, connection string, thông tin định danh hoặc cấu hình nội bộ.

Đánh dấu dữ liệu bằng `sensitive = true` giúp Terraform hạn chế hiển thị giá trị trong một số đầu ra CLI, nhưng không tự mã hóa dữ liệu và không loại bỏ nó khỏi state hoặc saved plan. Người review cần hiểu nơi dữ liệu được lưu, cách giá trị được che trong giao diện, những lệnh có thể hiển thị lại dữ liệu và cách bảo vệ artifact trong CI/CD.

Trong module Terraform, provider, resource, backend và pipeline cùng tham gia vào vòng đời dữ liệu. Vì vậy, bảo vệ plan cần kết hợp phân loại dữ liệu, đánh dấu sensitive đúng chỗ, dùng ephemeral hoặc write-only khi phù hợp, giới hạn quyền đọc state/plan, bảo vệ log và kiểm soát thời gian lưu artifact.

Sau bài học này, người học có thể:

- Xác định các nguồn dữ liệu nhạy cảm có thể đi vào plan và state.
- Giải thích khác biệt giữa che hiển thị bằng `sensitive` và không lưu giá trị bằng `ephemeral` hoặc write-only arguments.
- Nhận biết rủi ro khi dùng `terraform show -json`, state commands và log CI/CD.
- Thiết kế biến và output nhạy cảm đúng cách.
- Bảo vệ saved plan, state, artifact, log và môi trường chạy Terraform.
- Thực hiện review plan theo checklist bảo mật trước khi apply.

## 1. Những dữ liệu nào có thể xuất hiện trong plan?

Plan có thể mang theo nhiều loại dữ liệu hơn phần diff mà người review nhìn thấy trên terminal. Các nguồn thường gặp gồm:

- Giá trị biến đầu vào được truyền qua `-var`, `-var-file`, biến môi trường hoặc nguồn khác.
- Thuộc tính resource được cấu hình, ví dụ mật khẩu database, token bootstrap hoặc connection string.
- Thuộc tính resource hiện có được đọc từ state để Terraform so sánh.
- Kết quả data source, kể cả dữ liệu lấy từ secret manager hoặc API bên ngoài.
- Giá trị local, output và biểu thức được tính từ các đầu vào khác.
- Cấu hình module, provider và thông tin liên quan đến tài nguyên mà Terraform quản lý.

Ví dụ, một cấu hình database có thể nhận mật khẩu từ biến:

```hcl
variable "database_password" {
  type      = string
  sensitive = true
}

resource "aws_db_instance" "application" {
  identifier        = "application-db"
  engine            = "postgres"
  instance_class    = "db.t3.small"
  allocated_storage = 20
  username          = "application"
  password          = var.database_password
}
```

Mật khẩu là dữ liệu cần bảo vệ. Terraform có thể cần giá trị đó để lập kế hoạch và gửi yêu cầu đến provider. Việc biến được đánh dấu sensitive giúp che giá trị trong đầu ra phù hợp, nhưng plan hoặc state vẫn có thể lưu giá trị để Terraform tiếp tục quản lý resource.

### Các loại dữ liệu cần phân loại

| Nhóm dữ liệu | Ví dụ | Rủi ro khi lộ |
| --- | --- | --- |
| Bí mật xác thực | Password, API token, private key, client secret | Người khác có thể truy cập dịch vụ hoặc mạo danh workload. |
| Thông tin kết nối | Connection string, endpoint nội bộ, tên database, port | Có thể tiết lộ cấu trúc hệ thống và đường truy cập. |
| Dữ liệu định danh | Account ID, project ID, ARN, tên người dùng | Hỗ trợ lập bản đồ hạ tầng hoặc nhắm mục tiêu tấn công. |
| Cấu hình bảo mật | CIDR allowlist, policy, role mapping, security group rule | Có thể tiết lộ ranh giới mạng và quyền truy cập. |
| Dữ liệu ứng dụng | Tên tenant, metadata khách hàng, tham số vận hành | Có thể chứa dữ liệu nội bộ hoặc thông tin cá nhân. |

Không phải mọi giá trị trong bảng đều là bí mật theo cùng mức độ. Hãy phân loại theo chính sách dữ liệu của tổ chức và hậu quả thực tế nếu bị lộ. Một giá trị không phải password vẫn có thể cần hạn chế truy cập.

## 2. `sensitive = true` che hiển thị, không mã hóa dữ liệu

Trong Terraform, thuộc tính `sensitive` đánh dấu một giá trị là nhạy cảm. Terraform dùng dấu đánh dấu này để hạn chế hiển thị giá trị trong đầu ra CLI và một số giao diện. Giá trị có thể được truyền qua biểu thức và resource, nhưng nhãn sensitive thường được lan truyền theo các phép tính sử dụng giá trị đó.

Ví dụ:

```hcl
variable "database_password" {
  description = "Mật khẩu database do hệ thống bí mật cấp"
  type        = string
  sensitive   = true
}

output "database_password" {
  value     = var.database_password
  sensitive = true
}
```

Khi chạy plan hoặc xem output theo cách thông thường, Terraform có thể hiển thị giá trị đã được che thay vì in mật khẩu ra terminal.

Điều này không có nghĩa:

- Giá trị được mã hóa trong file plan.
- Giá trị không được lưu trong state.
- Giá trị bị loại khỏi saved plan.
- Người có quyền đọc state hoặc plan không thể khôi phục giá trị.
- Provider, API, shell, log hoặc công cụ CI không thể nhìn thấy giá trị.

`sensitive` là cơ chế kiểm soát hiển thị trong Terraform. Mã hóa khi lưu, phân quyền đọc, quản lý artifact và bảo vệ log vẫn phải được thực hiện ở các lớp tương ứng.

### Sensitive có thể lan truyền qua biểu thức

Nếu một biểu thức sử dụng giá trị sensitive, kết quả có thể cũng được đánh dấu sensitive. Ví dụ:

```hcl
locals {
  database_url = "postgres://${var.database_user}:${var.database_password}@${var.database_host}:5432/app"
}

output "database_url" {
  value     = local.database_url
  sensitive = true
}
```

Connection string chứa mật khẩu nên cần được xử lý như dữ liệu nhạy cảm. Tránh đưa nó vào output không sensitive, tag, tên resource, diagnostic hoặc thông báo CI.

Không nên gọi `nonsensitive()` chỉ để làm plan dễ đọc. Hàm này gỡ nhãn sensitive khỏi giá trị; nếu giá trị thật sự bí mật, thao tác đó có thể khiến Terraform hiển thị nó.

```hcl
# Không nên gỡ nhãn nếu giá trị vẫn là bí mật
output "password_for_debug" {
  value = nonsensitive(var.database_password)
}
```

Chỉ dùng `nonsensitive()` khi đã chứng minh giá trị được trích xuất không còn nhạy cảm, chẳng hạn một trạng thái boolean tổng hợp không tiết lộ bí mật gốc. Cần review ngữ cảnh và dữ liệu đầu ra, không dựa vào tên output.

## 3. Biến nhạy cảm và cách truyền giá trị

Khai báo `sensitive = true` cho input variable là cách thể hiện rõ ràng rằng giá trị đầu vào cần được che trong các đầu ra Terraform hỗ trợ.

```hcl
variable "api_token" {
  description = "Token do secret manager hoặc CI cấp"
  type        = string
  sensitive   = true
}
```

Có thể truyền giá trị qua `TF_VAR_api_token`, tệp biến được bảo vệ hoặc cơ chế tích hợp secret manager của pipeline. Tránh ghi bí mật trực tiếp vào file `.tf`, file `.tfvars` được commit, lệnh shell có thể lưu vào history hoặc comment trong pull request.

### Tệp tfvars có bí mật

Nếu quy trình buộc phải dùng tệp biến chứa secret, cần:

- Đặt tệp ngoài repository hoặc trong vùng lưu trữ có kiểm soát quyền.
- Thêm quy tắc ignore phù hợp nếu tệp có thể xuất hiện trong thư mục làm việc.
- Không đính kèm tệp vào ticket, chat, email hoặc artifact công khai.
- Cấp quyền đọc tối thiểu cho người và job cần chạy Terraform.
- Hạn chế thời gian tồn tại và xóa tệp theo chính sách bảo mật của môi trường.

Ví dụ một tệp biến chỉ nên chứa các giá trị không nhạy cảm có thể commit:

```hcl
environment = "production"
region      = "ap-southeast-1"
```

Secret nên được cấp từ nguồn quản lý bí mật khi chạy pipeline. Nếu pipeline ghi secret ra file tạm, file đó cần được bảo vệ như một credential và không được đưa vào artifact thông thường.

### Tránh để secret xuất hiện trong command line

Ví dụ sau có nguy cơ để lộ giá trị trong shell history hoặc process list:

```bash
terraform plan -var="api_token=very-secret-value"
```

Ưu tiên cơ chế cấp secret thông qua secret store, biến môi trường được bảo vệ hoặc tích hợp workload identity. Tuy nhiên, biến môi trường cũng có thể bị đọc bởi tiến trình hoặc người có quyền phù hợp trên runner; cần bảo vệ runner và không bật debug tracing tùy tiện.

## 4. Saved plan có thể chứa dữ liệu nhạy cảm ở dạng đọc được

Khi dùng `terraform plan -out=FILE`, Terraform lưu kế hoạch vào một file nhị phân. File này không phải một bản báo cáo đã được làm sạch. Nó có thể chứa cấu hình, giá trị biến, dữ liệu state và các giá trị nhạy cảm cần thiết để thực hiện kế hoạch.

Ví dụ:

```bash
terraform plan -var-file="production.tfvars" -out=production.tfplan
```

Lệnh trên tạo saved plan. Người có quyền đọc file có thể trích xuất thông tin từ đó bằng công cụ phù hợp, kể cả những giá trị terminal đã che trong lúc plan.

Không nên:

- Commit `production.tfplan` vào Git.
- Đính kèm file plan vào issue hoặc pull request công khai.
- Lưu plan vào thư mục artifact mà toàn bộ nhân viên hoặc project đều có thể đọc.
- Gửi plan qua kênh chat hoặc email không được phê duyệt.
- Giữ plan lâu hơn thời gian cần thiết cho quy trình review và apply.

Saved plan nên được coi là một artifact nhạy cảm tương đương state nếu nó có thể chứa cùng dữ liệu bí mật.

### `terraform show` và JSON plan

Có thể xem saved plan bằng:

```bash
terraform show production.tfplan
```

Đầu ra dạng người đọc có thể che các giá trị được đánh dấu sensitive. Tuy nhiên, không nên xem đó là bảo đảm rằng mọi đường hiển thị đều an toàn.

Đặc biệt, lệnh:

```bash
terraform show -json production.tfplan
```

trả về cấu trúc JSON phục vụ công cụ tự động. JSON có thể chứa giá trị thực của các thuộc tính sensitive cùng metadata đánh dấu độ nhạy. Nếu chuyển JSON vào file, log, hệ thống phân tích hoặc pull request, các giá trị có thể bị lộ.

Ví dụ pipeline không an toàn:

```bash
terraform show -json production.tfplan > plan.json
cat plan.json
```

Việc in toàn bộ JSON ra log có thể làm lộ dữ liệu. Nếu bắt buộc cần JSON cho policy engine, hãy chạy trong runner được bảo vệ, chỉ trích xuất trường đã được phê duyệt, không in payload thô và xóa artifact theo chính sách.

## 5. State cũng chứa dữ liệu nhạy cảm

Terraform state ghi nhận các thuộc tính resource và thông tin cần thiết để quản lý hạ tầng. Nếu provider trả về một secret hoặc cấu hình nhạy cảm và resource lưu nó trong state, giá trị có thể tồn tại ở đó dù biến hoặc output đã được đánh dấu sensitive.

Các lệnh sau có thể hiển thị dữ liệu state:

```bash
terraform state pull
terraform state show aws_db_instance.application
terraform show
terraform output -json
```

Đầu ra có thể khác nhau theo lệnh, resource schema và phiên bản Terraform. Hãy xem các lệnh truy xuất state hoặc output là thao tác cần quyền truy cập phù hợp, không chạy rồi gửi kết quả thô vào log hoặc ticket.

### Bảo vệ backend

Với remote backend, cần xác minh:

- Mã hóa dữ liệu khi lưu theo khả năng và cấu hình của backend.
- TLS khi truyền dữ liệu.
- Quyền đọc/ghi state theo nguyên tắc tối thiểu.
- Phân tách state theo môi trường hoặc phạm vi quản lý phù hợp.
- State locking để hạn chế thao tác đồng thời.
- Versioning, audit log và khả năng khôi phục theo chính sách vận hành.
- Quy trình thu hồi quyền khi nhân sự hoặc runner không còn cần truy cập.

Không nên giả định rằng dùng remote backend tự động bảo vệ state. Cần kiểm tra cấu hình mã hóa, IAM hoặc ACL, network boundary và chính sách retention thực tế của dịch vụ backend.

### Quyền đọc state cần được giới hạn

Người chỉ cần xem plan summary có thể không cần quyền đọc raw state. Tách vai trò đọc plan, phê duyệt và thực hiện apply nếu quy trình hỗ trợ. Đặc biệt hạn chế quyền tải state hoặc truy vấn output sensitive.

## 6. Ephemeral values: tránh lưu một số giá trị vào plan và state

Trong các phiên bản Terraform hỗ trợ ephemeral values (Terraform 1.10 trở lên), một số input variable, ephemeral resource và ngữ cảnh đặc biệt có thể mang dữ liệu tạm thời mà Terraform không ghi vào state hoặc saved plan. Đây là công cụ hữu ích cho credential ngắn hạn, token bootstrap hoặc dữ liệu chỉ cần trong lúc thực hiện một thao tác.

Ví dụ khai báo ephemeral input variable:

```hcl
variable "bootstrap_token" {
  description = "Token tạm thời dùng trong quá trình bootstrap"
  type        = string
  sensitive   = true
  ephemeral   = true
}
```

`sensitive` và `ephemeral` giải quyết hai vấn đề khác nhau:

- `sensitive = true` yêu cầu Terraform hạn chế hiển thị giá trị trong đầu ra hỗ trợ.
- `ephemeral = true` yêu cầu Terraform không lưu giá trị đó trong plan hoặc state.

Một ephemeral value chỉ được dùng trong các ngữ cảnh Terraform cho phép giá trị tạm thời, chẳng hạn một số provider configuration, provisioner connection hoặc write-only arguments được hỗ trợ. Không thể dùng ephemeral value tùy ý ở mọi thuộc tính resource, vì Terraform cần lưu một số giá trị để lập kế hoạch và quản lý vòng đời.

Ví dụ dưới đây chỉ minh họa cách truyền token vào một ngữ cảnh tạm thời được hỗ trợ; tên thuộc tính write-only phải được xác minh theo resource và provider cụ thể:

```hcl
resource "example_service" "application" {
  name = var.service_name

  # secret_token_wo là ví dụ về write-only argument;
  # chỉ dùng nếu resource/provider thực tế hỗ trợ thuộc tính này.
  secret_token_wo = var.bootstrap_token
}
```

Không được đổi tên thuộc tính trong ví dụ minh họa thành một thuộc tính thực tế nếu provider không cung cấp nó. Cần đọc schema và tài liệu provider của resource đang sử dụng.

### Ephemeral không loại bỏ mọi rủi ro lộ bí mật

Ephemeral chỉ giới hạn việc Terraform lưu giá trị trong plan/state. Giá trị vẫn phải đi qua tiến trình Terraform, provider hoặc API đích để hoàn thành thao tác. Nó vẫn có thể bị lộ nếu:

- Pipeline in biến môi trường hoặc command line.
- Debug log của Terraform/provider ghi payload.
- Provisioner hoặc script ghi token ra stdout/stderr.
- API đích lưu secret theo cách riêng.
- Runner bị xâm nhập hoặc có tiến trình khác đọc được bộ nhớ.

Vì vậy, hãy kết hợp ephemeral với credential ngắn hạn, quyền tối thiểu, runner bảo vệ tốt và kiểm soát log.

## 7. Write-only arguments trong provider

Một số resource/provider hỗ trợ thuộc tính write-only, thường có hậu tố như `_wo` theo thiết kế schema của provider. Terraform có thể gửi giá trị tới API mà không lưu lại giá trị đó trong state hoặc plan theo cơ chế write-only được hỗ trợ. Khả năng này phụ thuộc vào phiên bản Terraform và việc resource/provider có triển khai đúng thuộc tính write-only.

Terraform hỗ trợ write-only resource arguments từ phiên bản 1.11 trở lên. Provider cũng phải khai báo thuộc tính phù hợp; chỉ đổi tên thuộc tính thành `_wo` không làm cho một trường bình thường trở thành write-only.

Ví dụ minh họa tổng quát:

```hcl
resource "example_database" "application" {
  name     = var.database_name
  password_wo = var.database_password

  # Một số provider yêu cầu version hoặc revision counter
  # để biểu thị lúc giá trị write-only được cập nhật.
  password_wo_version = var.password_revision
}
```

Tên `password_wo` và `password_wo_version` trong ví dụ phụ thuộc vào schema của provider giả định. Khi triển khai thật, hãy kiểm tra tên thuộc tính, quy tắc cập nhật và giới hạn phiên bản trong tài liệu provider. Nếu resource không hỗ trợ write-only argument, Terraform có thể cần lưu giá trị bình thường vào state.

### So sánh ba cơ chế

| Cơ chế | Che trong đầu ra CLI? | Không lưu trong plan/state? | Điều kiện |
| --- | --- | --- | --- |
| `sensitive = true` | Có, trong các đầu ra Terraform hỗ trợ | Không | Đánh dấu biến/output/giá trị nhạy cảm. |
| `ephemeral = true` | Không thay thế vai trò của sensitive; nên kết hợp khi cần che | Có, với giá trị ephemeral được dùng đúng ngữ cảnh | Terraform 1.10+ và chỉ dùng trong ngữ cảnh cho phép. |
| Write-only argument | Giá trị không được lưu như thuộc tính thông thường; vẫn cần bảo vệ log và môi trường | Có, theo semantics của thuộc tính write-only được provider hỗ trợ | Terraform 1.11+ và provider/resource hỗ trợ argument. |

Nếu một giá trị cần được che và không được lưu, có thể cần cả `sensitive` lẫn `ephemeral` tùy trường hợp. Hãy kiểm tra giới hạn của provider và phiên bản Terraform trước khi thiết kế.

## 8. Output nhạy cảm và các lệnh truy xuất

Output có thể được đánh dấu sensitive:

```hcl
output "database_connection_string" {
  value     = local.database_url
  sensitive = true
}
```

Khi chạy `terraform output` theo cách thông thường, Terraform che giá trị sensitive. Nhưng người có quyền trên state vẫn có thể truy xuất dữ liệu qua các lệnh hoặc giao diện khác.

Ví dụ:

```bash
# Liệt kê output theo cách thông thường
terraform output

# JSON có thể bao gồm giá trị sensitive ở dạng rõ
terraform output -json

# Lấy giá trị raw của một output cụ thể
terraform output -raw database_connection_string
```

Các lệnh `-json` và `-raw` có thể hiển thị giá trị thật. Chỉ dùng khi người chạy có quyền cần thiết, terminal và log được bảo vệ, và kết quả không bị gửi vào kênh chia sẻ rộng.

Đừng tạo output sensitive chỉ để thuận tiện cho pipeline nếu pipeline không cần đọc bí mật. Khi có thể, hãy để ứng dụng lấy secret trực tiếp từ secret manager bằng workload identity thay vì chuyển secret qua Terraform output.

## 9. Bảo vệ log, debug và artifact CI/CD

CI/CD thường là nơi plan, JSON, state và log được tạo rồi lưu dưới dạng artifact. Quyền truy cập pipeline có thể rộng hơn quyền truy cập backend, vì vậy cần thiết kế riêng cho từng loại dữ liệu.

### Rủi ro trong log

Các nguồn có thể làm lộ secret:

- In biến môi trường hoặc toàn bộ tệp `.tfvars`.
- Dùng `set -x` trong shell khiến lệnh có tham số bí mật được in ra.
- In `terraform show -json` hoặc `terraform output -json` ra log.
- Bật `TF_LOG=TRACE` hoặc debug provider trong job production mà không kiểm soát nội dung.
- Script tự tạo thông báo lỗi có chứa request body hoặc giá trị biến.
- Upload thư mục làm việc chứa plan, state local, file secret hoặc crash log.

Không bật debug logging rộng trong pipeline production trừ khi có quy trình điều tra được kiểm soát. Nếu buộc phải bật, giới hạn người đọc, thời gian lưu, phạm vi log và xóa dữ liệu theo quy trình bảo mật.

### Rủi ro trong artifact

Artifact cần được phân loại theo nội dung. Saved plan, JSON plan, state backup, file biến bí mật và log debug nên được coi là dữ liệu nhạy cảm. Artifact chỉ chứa summary đã được làm sạch có thể có mức truy cập rộng hơn nếu chính sách tổ chức cho phép.

Một số nguyên tắc:

- Chỉ upload artifact mà bước tiếp theo thực sự cần.
- Dùng artifact store riêng, mã hóa khi lưu và truyền.
- Giới hạn quyền tải và quyền chia sẻ.
- Đặt thời hạn lưu ngắn nhất phù hợp với quy trình phê duyệt.
- Không đưa artifact Terraform vào cache công khai.
- Dùng runner tạm thời hoặc dọn workspace sau job.
- Không đưa state hoặc plan vào container image hay build output dùng chung.
- Theo dõi quyền truy cập và sự kiện tải artifact.

### Ví dụ `.gitignore`

```gitignore
# Terraform working directory
.terraform/

# Local state and backups
*.tfstate
*.tfstate.*

# Saved plan files
*.tfplan
*.plan

# Crash logs
crash.log
crash.*.log

# Variable files that may contain secrets
*.secret.tfvars
*.private.tfvars
```

Đây là ví dụ khởi đầu, cần điều chỉnh theo quy ước repository. Không nên ignore toàn bộ `*.tfvars` nếu dự án cần commit các file biến không nhạy cảm được review. `.terraform.lock.hcl` thường cần được commit để khóa phiên bản provider và checksum; file này không phải nơi lưu secret thông thường.

## 10. Bảo vệ plan khi dùng policy engine hoặc JSON

Một số pipeline phân tích plan JSON để kiểm tra policy, ví dụ chặn việc mở cổng quản trị công khai hoặc yêu cầu tag. Cách làm này hữu ích nhưng plan JSON có thể chứa dữ liệu nhạy cảm.

Quy trình nên:

1. Tạo saved plan trong runner có quyền phù hợp.
2. Chuyển đổi sang JSON trong vùng làm việc bảo vệ.
3. Đưa JSON vào policy engine nội bộ với quyền truy cập hạn chế.
4. Chỉ xuất kết quả policy và các trường cần thiết đã được làm sạch.
5. Không in toàn bộ JSON vào log.
6. Xóa file JSON và plan theo retention của pipeline sau khi bước cần dùng hoàn tất.

Nếu policy chỉ cần biết resource nào thay đổi, không nên xuất toàn bộ giá trị thuộc tính. Hãy trích xuất địa chỉ, action và metadata tối thiểu. Tuy nhiên, ngay cả địa chỉ resource hoặc tên nội bộ cũng có thể nhạy cảm trong một số tổ chức; cần áp dụng phân loại dữ liệu trước khi chia sẻ.

## 11. Quy trình review thuộc tính nhạy cảm trong plan

Khi nhận một plan để review, không chỉ kiểm tra resource action. Hãy tìm các trường có thể chứa secret hoặc dữ liệu nội bộ.

### Bước 1: Lập danh mục đầu vào nhạy cảm

Đối chiếu input variables, provider configuration, data source và resource arguments. Tìm các giá trị như password, token, secret, private key, certificate, connection string, client secret và các trường tùy chỉnh theo ứng dụng.

### Bước 2: Kiểm tra đánh dấu sensitive

Xác nhận biến và output chứa bí mật được đánh dấu `sensitive = true`. Kiểm tra giá trị tổng hợp qua local hoặc module output có tiếp tục được đánh dấu không. Nếu thấy `nonsensitive()`, yêu cầu lý do rõ ràng và xác minh kết quả không còn bí mật.

### Bước 3: Kiểm tra nơi lưu

Xác định dữ liệu có được ghi vào state hoặc saved plan không. Nếu giá trị không cần lưu, đánh giá khả năng dùng ephemeral input/resource hoặc write-only argument được provider hỗ trợ.

### Bước 4: Kiểm tra các lệnh và giao diện xuất dữ liệu

Rà soát `terraform show -json`, `terraform output -json`, `terraform output -raw`, `terraform state pull`, `terraform state show` và các bước script có thể in dữ liệu ra log.

### Bước 5: Kiểm tra nơi lưu artifact

Xác nhận backend state, artifact store, log retention, quyền tải file, mã hóa và quy trình xóa. Không để plan hoặc state ở nơi công khai hay cache dùng chung.

### Bước 6: Kiểm tra runner và credential

Đảm bảo runner có quyền tối thiểu, không dùng debug tracing không cần thiết, secret không xuất hiện trong command line, workspace được dọn dẹp và credential có vòng đời phù hợp.

## 12. Ví dụ thực hành: cấp secret và review plan an toàn

Giả sử một module cần tạo database. Mật khẩu được cấp từ hệ thống bí mật của pipeline thông qua biến môi trường. Biến và output đều được đánh dấu sensitive.

**variables.tf**

```hcl
variable "database_name" {
  type = string
}

variable "database_password" {
  type      = string
  sensitive = true
}
```

**main.tf**

```hcl
resource "aws_db_instance" "application" {
  identifier        = var.database_name
  engine            = "postgres"
  instance_class    = "db.t3.small"
  allocated_storage = 20
  username          = "application"
  password          = var.database_password
}

output "database_endpoint" {
  value = aws_db_instance.application.endpoint
}
```

Pipeline lấy secret từ secret manager rồi cấp cho Terraform qua môi trường chạy đã được bảo vệ. Ví dụ lệnh plan không đưa giá trị secret vào tham số command line:

```bash
terraform plan -input=false -out=production.tfplan
```

Trong môi trường chạy, `TF_VAR_database_password` được thiết lập từ secret store. Không in biến đó ra log. Sau khi plan, pipeline lưu `production.tfplan` trong artifact store có quyền hạn chế và thời gian lưu phù hợp. Người review xem summary đã được làm sạch hoặc dùng giao diện được bảo vệ.

Nếu resource/provider hỗ trợ write-only password argument và phiên bản Terraform tương thích, hãy đánh giá dùng thuộc tính đó để tránh lưu password vào state/plan. Nếu không hỗ trợ, cần chấp nhận rằng giá trị có thể được lưu trong state/plan và bảo vệ hai loại artifact này như secret.

Ví dụ trên không chứng minh password sẽ không xuất hiện trong state. `sensitive = true` chỉ che hiển thị. Hãy kiểm tra schema provider, state thực tế trong môi trường thử nghiệm và chính sách backend trước khi quyết định cách triển khai production.

## 13. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Plan hiển thị `sensitive value` nhưng file plan vẫn cần bảo vệ | Sensitive chỉ che hiển thị, saved plan có thể giữ giá trị thật. | Bảo vệ file plan như secret, giới hạn quyền đọc và thời gian lưu. |
| `terraform show -json` làm lộ password | JSON phục vụ tự động hóa có thể chứa giá trị sensitive ở dạng rõ. | Không in JSON thô; xử lý trong vùng bảo vệ và chỉ xuất trường đã làm sạch. |
| Output sensitive bị lộ trong pipeline | Dùng `terraform output -raw` hoặc `-json` và ghi kết quả vào log. | Giới hạn lệnh truy xuất, bảo vệ log và không đọc output nếu không cần. |
| Secret xuất hiện trong Git | File `.tfvars`, plan hoặc state local bị commit. | Thu hồi/rotate secret, xóa artifact khỏi lịch sử theo quy trình, bổ sung ignore và secret scanning. |
| State có password dù biến đã sensitive | Resource/provider lưu thuộc tính vào state; sensitive không loại bỏ persistence. | Bảo vệ backend; cân nhắc ephemeral/write-only nếu được hỗ trợ. |
| Ephemeral value báo lỗi vị trí sử dụng | Giá trị được tham chiếu ngoài ngữ cảnh ephemeral được phép. | Chuyển giá trị sang provider config, provisioner connection hoặc write-only argument phù hợp; kiểm tra phiên bản. |
| Provider không nhận thuộc tính `_wo` | Resource/provider hiện tại không hỗ trợ write-only argument hoặc tên trường sai. | Kiểm tra schema và tài liệu provider; không tự đặt tên thuộc tính. |
| Debug log chứa token | `TF_LOG`, shell tracing hoặc provider logging in payload. | Tắt debug sau điều tra, giới hạn log, rotate secret nếu đã lộ và bảo vệ runner. |
| Artifact plan được chia sẻ quá rộng | Artifact store dùng quyền mặc định cho toàn project hoặc repository. | Tách vùng lưu, giới hạn reader và áp dụng retention ngắn. |

## 14. Checklist bảo vệ plan và state

Trước khi tạo plan:

- Đã xác định các input, data source và resource argument có thể chứa bí mật chưa?
- Biến và output nhạy cảm đã được đánh dấu `sensitive` chưa?
- Có giá trị nào được gỡ nhãn bằng `nonsensitive()` không? Nếu có, lý do đã được xác minh chưa?
- Có thể dùng ephemeral hoặc write-only argument để tránh lưu dữ liệu không cần thiết không?
- Secret được cấp từ nguồn bảo mật thay vì hard-code hoặc ghi trên command line chưa?
- Runner có quyền tối thiểu và không bật debug tracing không cần thiết không?

Khi review plan:

- Người review có đang xem đúng môi trường và đúng artifact không?
- Có `terraform show -json` hoặc lệnh output nào ghi dữ liệu rõ ra log không?
- Các trường sensitive có được che trong giao diện review không?
- Plan có được coi là dữ liệu nhạy cảm dù terminal hiển thị dấu che không?
- State và plan được lưu trong nơi có mã hóa, quyền truy cập và audit phù hợp không?
- Policy engine chỉ nhận trường cần thiết và không lưu JSON thô lâu hơn cần thiết không?

Sau khi review/apply:

- Artifact plan và file tạm có được lưu đúng retention hoặc xóa khỏi workspace không?
- Log không chứa token, password hoặc payload bí mật không?
- Credential ngắn hạn đã hết hạn hoặc được thu hồi theo quy trình chưa?
- Nếu secret bị lộ, đã có quy trình rotate/revoke và điều tra chưa?
- Quyền truy cập state/artifact có được thu hẹp sau khi hoàn thành triển khai không?

## Kết luận

Plan và state có thể chứa dữ liệu nhạy cảm ngay cả khi Terraform đã che giá trị trên terminal. `sensitive` kiểm soát hiển thị; nó không mã hóa hoặc ngăn lưu dữ liệu. Ephemeral values và write-only arguments có thể giảm dữ liệu được ghi vào plan/state khi phiên bản Terraform và provider hỗ trợ, nhưng vẫn cần bảo vệ tiến trình, API, runner và log. Hãy xem saved plan, JSON plan, state và artifact CI/CD là dữ liệu cần kiểm soát truy cập, mã hóa, audit và giới hạn thời gian lưu trước khi đưa thay đổi hạ tầng vào production.
