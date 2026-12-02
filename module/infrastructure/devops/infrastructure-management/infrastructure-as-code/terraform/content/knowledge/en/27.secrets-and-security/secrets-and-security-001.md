# Nhận diện nơi bí mật có thể xuất hiện trong cấu hình, state, plan và log

## 1. Vì sao cần lập bản đồ nơi bí mật xuất hiện?

Terraform thường cần thông tin xác thực để gọi cloud API, mật khẩu để cấu hình dịch vụ, token để kết nối hệ thống bên ngoài hoặc khóa để mã hóa dữ liệu. Các giá trị này có thể đi qua nhiều thành phần trong vòng đời triển khai: HCL, biến đầu vào, provider, backend, state, plan, output, log và artifact CI/CD.

Một secret không còn an toàn chỉ vì nó được đặt trong biến có tên `password` hoặc được đánh dấu `sensitive`. Giá trị vẫn có thể được ghi vào state, saved plan, bản sao lưu hoặc log debug. Nếu artifact được chia sẻ rộng hơn quyền truy cập secret manager, người đọc artifact có thể lấy được bí mật.

Mục tiêu của bài học là nhận diện các điểm có nguy cơ lưu hoặc hiển thị secret, hiểu cơ chế che dữ liệu của Terraform và thiết kế quy trình đưa secret vào, lưu trữ, sử dụng, kiểm tra và thu hồi một cách có kiểm soát.

## 2. Bản đồ các vị trí có thể lộ secret

| Vị trí | Ví dụ dữ liệu | Vì sao có rủi ro |
| --- | --- | --- |
| HCL và file biến | Password, token, private key viết trực tiếp | Có thể bị commit vào Git hoặc xuất hiện trong diff/review |
| Input variables | `var.db_password`, `var.api_token` | Giá trị có thể được ghi vào plan/state tùy cách sử dụng |
| Provider configuration | Access key, client secret, token | Có thể nằm trong cấu hình, log hoặc dữ liệu debug |
| Backend configuration | Storage access key, backend token | Terraform có thể lưu cấu hình backend đã khởi tạo trong thư mục làm việc và plan |
| Resource/data source | Secret được truyền vào resource hoặc đọc từ secret store | Thuộc tính có thể được lưu trong state hoặc plan |
| State và backup | Giá trị resource, output, metadata | State có thể chứa giá trị nhạy cảm ở dạng đọc được |
| Saved plan | Binary plan và plan JSON | Có thể chứa input, planned values và dữ liệu nhạy cảm |
| Output | Password, connection string, private endpoint token | Có thể được hiển thị hoặc xuất ra JSON |
| Log | Debug log, provider diagnostics, shell trace | Giá trị có thể xuất hiện trong thông báo hoặc lệnh đã chạy |
| CI/CD artifact | Plan, state backup, log, file tfvars | Artifact có thể được tải xuống hoặc lưu lâu hơn dự kiến |
| Provisioner/user data | Script khởi tạo, cloud-init, command line | Dữ liệu có thể đi vào metadata, log hoặc lịch sử tiến trình |

Không phải mọi giá trị ở mọi vị trí đều chắc chắn chứa secret. Tuy nhiên, hãy phân loại state, plan, log debug và artifact như dữ liệu nhạy cảm cho đến khi đã xác minh nội dung và quyền truy cập.

## 3. Secret hardcode trong HCL và file biến

Ví dụ không an toàn:

```hcl
variable "db_password" {
  type    = string
  default = "Example-Password-123!"
}

resource "example_database" "main" {
  username = "app"
  password = var.db_password
}
```

Giá trị mặc định chứa mật khẩu được lưu ngay trong repository. Bất kỳ ai đọc source, lịch sử commit, pull request hoặc bản sao repository đều có thể lấy được giá trị đó. Thay password trong commit mới không xóa giá trị cũ khỏi Git history.

Một file `terraform.tfvars` hoặc `*.auto.tfvars` cũng có thể chứa secret. Nếu file được commit, gửi qua chat, đưa vào artifact hoặc lưu trên máy dùng chung, phạm vi lộ dữ liệu tăng lên.

Nguyên tắc:

- Không đặt password, token, private key hoặc access key thật trong HCL.
- Không dùng secret thật làm `default` của variable.
- Không commit file tfvars chứa secret.
- Dùng file mẫu với giá trị placeholder, ví dụ `terraform.tfvars.example`.
- Thêm file chứa secret và file state/plan vào `.gitignore`, đồng thời dùng secret scanning để phát hiện trường hợp bị commit nhầm.
- Coi secret đã commit là đã lộ; xóa khỏi file hiện tại không thay thế việc rotate/revoke.

## 4. Input variable và giới hạn của sensitive

Terraform cho phép đánh dấu biến nhạy cảm:

```hcl
variable "db_password" {
  description = "Mật khẩu ứng dụng dùng để kết nối database"
  type        = string
  sensitive   = true
}
```

`sensitive = true` giúp Terraform che giá trị trong một số output hiển thị trên terminal, chẳng hạn plan text. Đây là cơ chế giảm hiển thị vô ý, không phải mã hóa hay xóa dữ liệu.

Giá trị sensitive vẫn có thể được lưu trong state và saved plan nếu được dùng bởi resource, data source hoặc output. Người có quyền đọc state hoặc plan có thể lấy được giá trị. Do đó, phải bảo vệ backend, plan artifact và backup theo cùng mức độ nhạy cảm với secret.

Đừng kết luận một giá trị an toàn chỉ vì terminal hiển thị `(sensitive value)`. Hãy xem `sensitive` là nhãn kiểm soát hiển thị, sau đó thiết kế quyền lưu trữ và truy cập riêng.

## 5. Các cách truyền biến và nguy cơ lộ qua command line

Terraform có thể nhận input qua `-var`, `-var-file`, biến môi trường `TF_VAR_name`, file tfvars tự động hoặc hệ thống điều phối. Mỗi cách có đặc điểm rủi ro khác nhau.

Không nên truyền secret trực tiếp trên command line:

```bash
# Tránh cách truyền này
terraform apply -var="db_password=Example-Password-123!"
```

Tùy hệ điều hành và runner, tham số dòng lệnh có thể xuất hiện trong shell history, process list, log của job hoặc công cụ giám sát tiến trình.

Có thể dùng biến môi trường được CI cấp từ secret store:

```bash
export TF_VAR_db_password="$DB_PASSWORD_FROM_SECRET_STORE"
terraform plan
```

Ví dụ trên minh họa cách ánh xạ biến môi trường; cần cấu hình secret injection an toàn trong CI và tránh in biến ra log. Biến môi trường cũng không tự động an toàn: process con có thể kế thừa môi trường, runner có thể ghi lại cấu hình hoặc job debug có thể dump toàn bộ environment.

Với secret quan trọng, ưu tiên cơ chế workload identity/short-lived credentials hoặc tích hợp secret manager phù hợp. Chỉ cấp secret cho job thực sự cần và thu hồi sau thời gian sử dụng.

## 6. Secret trong provider configuration

Provider cần xác thực để gọi API. Ví dụ cấu hình provider không nên chứa access key thật:

```hcl
provider "aws" {
  region = var.aws_region
}
```

AWS provider có thể lấy credential từ chuỗi xác thực tiêu chuẩn của AWS SDK, profile, environment hoặc workload identity được runner cấu hình. Với CI, nên dùng OIDC/assume role để nhận credential ngắn hạn thay vì lưu access key dài hạn trong repository.

Tránh cấu hình như sau:

```hcl
provider "aws" {
  region     = "ap-southeast-1"
  access_key = "AKIA_EXAMPLE_SECRET"
  secret_key = "example-secret-value"
}
```

Credential hardcode có thể bị lưu trong Git, plan, log hoặc bản sao cấu hình. Cũng không nên truyền credential qua biến không sensitive rồi tham chiếu vào provider.

Một số provider có thể lưu các thuộc tính cấu hình hoặc dữ liệu nhạy cảm trong state/plan tùy cách triển khai. Hãy đọc hướng dẫn bảo mật của provider và coi artifact Terraform là nhạy cảm kể cả khi provider sử dụng secret manager.

## 7. Secret trong backend configuration

Backend là nơi lưu state và có thể yêu cầu credential riêng. Không đặt access key, password hoặc token trực tiếp trong block backend:

```hcl
# Tránh hardcode credential trong backend config
terraform {
  backend "s3" {
    bucket     = "org-terraform-state"
    key        = "prod/network.tfstate"
    region     = "ap-southeast-1"
    access_key = "AKIA_EXAMPLE_SECRET"
    secret_key = "example-secret-value"
  }
}
```

Thông tin cấu hình backend đã khởi tạo có thể được lưu trong thư mục `.terraform` của root module và được đưa vào saved plan. Vì vậy, credential truyền qua backend arguments hoặc file cấu hình backend cũng có nguy cơ nằm trong artifact cục bộ.

Ưu tiên để backend lấy credential từ environment, profile, workload identity hoặc cơ chế xác thực tiêu chuẩn của nền tảng. Không đưa secret vào `-backend-config` trên command line hoặc file backend config được commit. Nếu bắt buộc truyền giá trị nhạy cảm qua backend config, cần hiểu nơi Terraform lưu cấu hình và giới hạn quyền với thư mục `.terraform` cùng plan artifact.

Backend credential và provider credential là hai danh tính khác nhau. Một job có thể cần quyền đọc/ghi state nhưng chỉ cần quyền đọc tài nguyên cloud; cấp riêng từng quyền theo nhiệm vụ.

## 8. State có thể chứa secret ở đâu?

Terraform state lưu dữ liệu cần thiết để ánh xạ resource address với đối tượng thực tế. Tùy resource/provider, state có thể chứa:

- Input hoặc thuộc tính resource có chứa password/token.
- Dữ liệu trả về từ data source đọc secret hoặc thông tin kết nối.
- Output nhạy cảm.
- Connection string, endpoint, username hoặc metadata nội bộ.
- Giá trị được đánh dấu `sensitive` trong cấu hình.

Ví dụ một output nhạy cảm:

```hcl
output "database_password" {
  description = "Mật khẩu database được tạo bởi module"
  value       = example_database.main.password
  sensitive   = true
}
```

Terraform che giá trị trong một số giao diện CLI, nhưng output vẫn được lưu trong state để phục vụ các lần chạy sau. Người có quyền tải state hoặc đọc backend có thể truy cập dữ liệu.

Lệnh `terraform state pull` xuất state ra stdout. Nếu chuyển kết quả vào file, file đó là bản sao nhạy cảm và cần được mã hóa, giới hạn quyền truy cập, đặt thời hạn lưu và xóa theo chính sách.

## 9. Bảo vệ state và bản sao lưu

State phải được bảo vệ như một kho dữ liệu nhạy cảm:

- Dùng remote backend có encryption at rest và TLS khi truyền.
- Giới hạn quyền đọc, ghi, liệt kê và xóa theo role cần thiết.
- Tách state theo môi trường và phạm vi trách nhiệm phù hợp.
- Bật state locking để tránh các thao tác ghi đồng thời.
- Dùng versioning/backup có kiểm soát để phục hồi sau sự cố.
- Giới hạn quyền tải backup và lưu bản sao cục bộ.
- Không commit `terraform.tfstate`, `terraform.tfstate.backup` hoặc file state pull.

State locking bảo vệ tính nhất quán khi nhiều tiến trình ghi; nó không mã hóa state và không giới hạn ai được đọc. Encryption bảo vệ dữ liệu lưu trữ; nó không thay thế IAM/RBAC. Cần kết hợp các lớp kiểm soát.

Workspace CLI không phải ranh giới bảo mật. Nếu nhiều workspace dùng cùng backend và quyền backend, người có quyền truy cập backend có thể có phạm vi đọc rộng hơn một workspace. Môi trường nhạy cảm nên có backend/key và role riêng khi cần.

## 10. Secret trong saved plan và plan JSON

Plan được tạo bằng `-out` để apply sau:

```bash
terraform plan -out=tfplan
```

Saved plan là file nhị phân chứa thông tin cần thiết để Terraform thực hiện kế hoạch đã tính toán. Nó có thể chứa giá trị input, planned values và dữ liệu nhạy cảm. Không xem `tfplan` là một artifact vô hại chỉ vì nội dung không đọc được bằng text editor.

Khi chuyển plan sang JSON:

```bash
terraform show -json tfplan > tfplan.json
```

JSON giúp policy engine và công cụ review phân tích plan, nhưng cũng có thể làm dữ liệu nhạy cảm dễ tìm kiếm và trích xuất hơn. Không đính kèm plan JSON vào ticket công khai hoặc lưu trong artifact store có quyền truy cập rộng.

Nếu cần reviewer xem plan, dùng artifact store có kiểm soát quyền, thời hạn retention ngắn phù hợp và audit download. Chỉ chia sẻ với người có nhiệm vụ review/approve. Sau khi hoàn tất retention, xóa artifact và bản sao không còn cần thiết theo chính sách.

## 11. Sensitive output và các lệnh hiển thị

Output có thể được đánh dấu `sensitive = true` để che giá trị trong output hiển thị thông thường. Tuy nhiên, người vận hành cần thận trọng với các lệnh xuất dữ liệu có cấu trúc.

Ví dụ:

```bash
terraform output
```

Lệnh thông thường che các output sensitive. Nhưng các chế độ xuất như `terraform output -json` hoặc `terraform output -raw` có thể hiển thị giá trị thật. Không redirect kết quả vào log, artifact hoặc file chia sẻ rộng nếu chưa cần thiết và chưa có kiểm soát truy cập.

Tương tự, `terraform show -json` có thể chứa giá trị sensitive của plan/state. Công cụ downstream cần xử lý JSON theo cùng tiêu chuẩn bảo mật như state.

Đừng tạo output secret chỉ để tiện debug. Nếu một module cần trả thông tin kết nối nhạy cảm, đánh dấu sensitive, hạn chế consumer và cân nhắc để ứng dụng lấy secret trực tiếp từ secret manager thay vì truyền qua output Terraform.

## 12. Secret trong log Terraform và provider

Log có thể ghi lại dữ liệu từ Terraform CLI, provider, provisioner, external data source hoặc script do pipeline chạy. Rủi ro tăng khi bật debug:

```bash
TF_LOG=TRACE terraform plan
```

`TF_LOG` ở mức chi tiết có thể tạo log rất lớn và có khả năng chứa request/response, thuộc tính resource hoặc dữ liệu nhạy cảm tùy provider. Không bật TRACE trong production thường xuyên. Chỉ bật khi điều tra có kiểm soát, giới hạn người xem, đặt retention ngắn và kiểm tra log trước khi chia sẻ.

Các nguồn rò rỉ log khác:

- Shell tracing như `set -x` hiển thị command và biến được mở rộng.
- Script dùng `echo` hoặc `Write-Host` để in secret.
- Provider diagnostic hoặc HTTP request/response.
- Provisioner `local-exec`/`remote-exec` in command và output.
- CI runner ghi lại environment hoặc command line.
- Crash log và log khi provider gặp lỗi.

Không giả định Terraform sẽ tự động che mọi secret trong log. Cơ chế sensitive không thể bảo đảm provider hoặc script bên ngoài không in giá trị. Hãy tránh đưa secret vào command/output và dùng bộ lọc log như lớp giảm thiểu bổ sung, không phải biện pháp chính.

## 13. Secret trong provisioner, user data và metadata

Một anti-pattern phổ biến là truyền password trực tiếp vào `user_data` hoặc command khởi tạo máy chủ:

```hcl
resource "example_instance" "app" {
  user_data = <<-EOT
    #!/bin/sh
    export DB_PASSWORD="${var.db_password}"
    /opt/app/configure
  EOT
}
```

Đoạn script có thể được lưu trong state, plan, metadata của instance hoặc cloud-init log tùy provider/nền tảng. Người có quyền đọc metadata, state hoặc log khởi tạo có thể lấy được password.

Không truyền secret dài hạn qua user data, tag, tên resource, output hoặc command line. Thay vào đó, cấp workload identity cho máy/ứng dụng để lấy secret từ secret manager khi chạy. Nếu nền tảng hỗ trợ secret injection an toàn hoặc write-only argument, hãy kiểm tra rõ hành vi lưu trữ và giới hạn phiên bản provider/Terraform trước khi sử dụng.

Provisioner nên là lựa chọn cuối cùng cho cấu hình máy chủ. Nếu cần dùng, không đưa secret vào command string hoặc log; ưu tiên công cụ cấu hình chuyên dụng và danh tính workload.

## 14. Tránh rò rỉ trong CI/CD và artifact

CI/CD tập trung nhiều loại dữ liệu nhạy cảm trong cùng một lần chạy: token checkout, cloud credential, backend access, biến Terraform, plan và log. Nếu quyền artifact quá rộng, người không được phép có thể tải plan/state dù không có quyền cloud.

Biện pháp cần áp dụng:

- Cấp secret chỉ cho job cần, không cho mọi bước trong pipeline.
- Ưu tiên OIDC/workload identity và credential ngắn hạn.
- Không cấp secret cho pull request từ fork hoặc nguồn chưa tin cậy.
- Tách job plan/read-only và apply/write khi phù hợp.
- Tắt shell tracing ở bước xử lý secret.
- Không echo environment hoặc command chứa secret.
- Lưu plan/state/log trong artifact store có RBAC và audit.
- Đặt retention và tự động xóa artifact hết hạn.
- Kiểm soát quyền download, không chỉ quyền upload.
- Mask secret trong log, nhưng không dựa hoàn toàn vào tính năng masking.

Masking thường dựa trên việc tìm chuỗi đã đăng ký; biến đổi, encode hoặc chia nhỏ secret có thể vượt qua bộ lọc. Cách tốt nhất là không in secret và giảm số tiến trình có thể đọc nó.

## 15. Secret manager và credential ngắn hạn

Một secret manager tập trung cho phép lưu, phân quyền, audit và rotate secret. Terraform có thể tương tác với secret manager qua provider/data source, nhưng cần hiểu dữ liệu trả về có thể đi vào state hoặc plan.

Ví dụ đọc một secret từ dịch vụ quản lý bí mật:

```hcl
data "aws_secretsmanager_secret_version" "database" {
  secret_id = var.database_secret_arn
}
```

Nếu tham chiếu `secret_string` của data source vào resource hoặc output, giá trị có thể được ghi vào state/plan. Việc secret được lấy từ secret manager không tự động có nghĩa Terraform không lưu nó.

Với ứng dụng chạy lâu dài, thường an toàn hơn nếu workload identity cho phép ứng dụng tự lấy secret lúc runtime. Terraform chỉ tạo policy/role và cấu hình tham chiếu, không cần đọc giá trị bí mật.

Với thao tác Terraform cần credential, ưu tiên credential ngắn hạn được cấp cho pipeline qua OIDC/assume role. Credential có thời hạn giúp giảm tác động nếu log hoặc runner bị lộ, nhưng vẫn cần bảo vệ token trong suốt thời gian còn hiệu lực.

## 16. Ephemeral values và write-only arguments

Một số phiên bản Terraform và provider hỗ trợ cơ chế ephemeral value hoặc write-only argument để hạn chế việc lưu dữ liệu nhạy cảm vào state/plan. Đây là công cụ hữu ích nhưng không áp dụng tự động cho mọi resource hoặc mọi provider.

Trước khi dùng, xác minh:

- Phiên bản Terraform tối thiểu hỗ trợ tính năng cần thiết.
- Provider/resource có hỗ trợ ephemeral hoặc write-only argument tương ứng không.
- Giá trị có thể được dùng ở đúng ngữ cảnh hay không.
- API cloud có lưu lại secret ở metadata, user data hoặc log riêng không.
- Test và plan có thực sự không lưu giá trị theo yêu cầu hay không.

Không được suy luận rằng một variable có `sensitive = true` là ephemeral. `sensitive` điều khiển hiển thị; ephemeral/write-only có semantics riêng về việc không lưu một số giá trị trong state/plan. Hãy đọc tài liệu đúng phiên bản Terraform/provider trước khi thiết kế.

Ngay cả khi Terraform không lưu giá trị trong state, secret vẫn có thể xuất hiện ở CI environment, process memory, provider request, API audit log hoặc ứng dụng đích. Cần bảo vệ toàn bộ đường đi.

## 17. Quản lý file và thư mục nhạy cảm

Các file thường không nên commit vào repository:

```gitignore
# Terraform working directory and state
.terraform/
*.tfstate
*.tfstate.*

# Variable files that may contain secrets
*.tfvars
*.tfvars.json

# Saved plans and generated plan JSON
*.tfplan
tfplan
tfplan.json

# Crash and local debug output
crash.log
crash.*.log
terraform.log
```

Đây là ví dụ cơ bản; dự án có thể cần quy tắc cụ thể hơn. Nếu muốn commit file tfvars không chứa secret, dùng tên mẫu rõ ràng như `example.tfvars.example` và review nội dung trước khi thêm.

`.gitignore` chỉ ngăn một số file chưa được theo dõi tự động được thêm vào Git. Nó không xóa file đã commit, không chặn upload artifact và không bảo vệ file trên máy runner. Cần kết hợp secret scanning, quyền repository, artifact policy và quy trình xử lý khi phát hiện lộ secret.

## 18. Secret scanning và kiểm soát pull request

Secret scanning nên chạy trên diff của pull request và, nếu có thể, cả lịch sử repository. Các mẫu cần phát hiện gồm:

- Cloud access key và secret key.
- API token, personal access token và webhook token.
- Private key, certificate private material và kubeconfig credential.
- Database password và connection string có password.
- Secret được đưa vào `.tf`, `.tfvars`, YAML, JSON hoặc script.
- Giá trị nhạy cảm xuất hiện trong output, plan text hoặc log mẫu.

Khi scanner phát hiện secret, không chỉ xóa dòng đó rồi merge. Cần xác định secret đã được commit, đẩy lên remote hoặc đưa vào artifact chưa; sau đó rotate/revoke và kiểm tra log truy cập.

Với pull request không đáng tin cậy, chạy static validation và mock test mà không cấp secret. Chỉ job được bảo vệ mới nhận credential để chạy integration test hoặc apply. Branch protection và required reviewer cần được áp dụng cho thay đổi workflow có khả năng đọc secret.

## 19. Quy trình xử lý khi phát hiện secret bị lộ

Nếu secret xuất hiện trong Git, state, plan, log hoặc artifact, hãy xử lý như một sự cố bảo mật:

1. Xác định loại secret, hệ thống đích, quyền và thời hạn còn hiệu lực.
2. Thu hồi hoặc rotate secret; ưu tiên vô hiệu hóa credential bị lộ càng sớm càng tốt.
3. Kiểm tra audit log để tìm truy cập hoặc sử dụng bất thường.
4. Xác định mọi bản sao: Git history, fork, clone, CI log, artifact, cache, state version, backup và máy runner.
5. Hạn chế quyền truy cập và xóa/expire bản sao theo chính sách retention, sau khi bảo toàn bằng chứng cần thiết.
6. Cập nhật nguồn cấp secret để dùng giá trị mới hoặc credential ngắn hạn.
7. Kiểm tra Terraform state/plan có còn chứa giá trị cũ không và xử lý theo quy trình được hỗ trợ.
8. Chạy lại secret scanning và xác nhận không còn đường dẫn sử dụng secret cũ.
9. Ghi nhận nguyên nhân gốc, phạm vi ảnh hưởng và biện pháp ngăn tái diễn.

Xóa secret khỏi commit mới không làm secret cũ mất hiệu lực. Xóa file khỏi Git history cũng không thu hồi credential đã bị sao chép. Rotate/revoke là bước ưu tiên; việc làm sạch history, artifact và backup là bước xử lý dữ liệu tồn lưu.

## 20. Những hiểu nhầm thường gặp

| Hiểu nhầm | Thực tế | Cách xử lý |
| --- | --- | --- |
| `sensitive = true` mã hóa giá trị | Nó chủ yếu che hiển thị; state/plan vẫn có thể lưu giá trị | Bảo vệ state, plan và backup bằng encryption/RBAC |
| Secret lấy từ secret manager không nằm trong state | Data source/resource có thể ghi giá trị đã đọc vào state/plan | Để workload lấy secret runtime nếu có thể; kiểm tra semantics provider |
| Saved plan là file nhị phân nên an toàn | Binary plan có thể chứa dữ liệu nhạy cảm | Hạn chế download và retention như state |
| Plan text không hiển thị secret nghĩa là plan file không có secret | Redaction trong terminal không xóa giá trị khỏi artifact | Bảo vệ binary plan và JSON plan |
| Backend credential chỉ tồn tại trong shell | Backend config đã khởi tạo có thể được lưu trong `.terraform` và plan | Dùng environment/workload identity, bảo vệ thư mục và artifact |
| CI masking ngăn mọi trường hợp lộ | Masking có thể thất bại với biến đổi hoặc chuỗi không đăng ký | Không in secret, giới hạn quyền và giảm phạm vi job |
| `.gitignore` xóa file nhạy cảm khỏi Git | Nó không gỡ file đã tracked hoặc artifact đã upload | Dùng secret scanning, rotate và xử lý lịch sử/bản sao |
| State locking bảo vệ bí mật | Locking ngăn ghi đồng thời, không mã hóa hoặc giới hạn đọc | Kết hợp encryption và access control |
| Chỉ cần xóa secret khỏi HCL | Secret có thể còn trong state, plan, log, cache và history | Rotate/revoke rồi kiểm tra mọi bản sao |

## 21. Checklist rà soát nơi bí mật có thể xuất hiện

- [ ] Không hardcode secret trong HCL, provider hoặc backend block.
- [ ] Không đặt secret làm default hoặc commit trong tfvars.
- [ ] Input/output nhạy cảm được đánh dấu `sensitive` khi phù hợp.
- [ ] Đã hiểu `sensitive` không loại giá trị khỏi state/plan.
- [ ] Provider dùng workload identity hoặc credential ngắn hạn khi có thể.
- [ ] Backend credential không bị lưu trong file cấu hình hoặc artifact không được bảo vệ.
- [ ] State, backup và state pull được mã hóa và giới hạn quyền.
- [ ] Saved plan và plan JSON được bảo vệ như state.
- [ ] Output JSON/raw không bị ghi vào log công khai.
- [ ] Không bật TRACE hoặc shell tracing ngoài quy trình điều tra có kiểm soát.
- [ ] Provisioner/user data không chứa secret dài hạn.
- [ ] CI chỉ cấp secret cho job cần và không cấp cho PR không tin cậy.
- [ ] Artifact có RBAC, audit và retention phù hợp.
- [ ] Secret scanning chạy trên pull request và repository.
- [ ] Có quy trình rotate/revoke và xử lý các bản sao khi secret bị lộ.

## 22. Kết luận

Secret có thể xuất hiện ở nhiều lớp của một quy trình Terraform: HCL, biến đầu vào, provider, backend, resource, data source, state, backup, saved plan, plan JSON, output, log và artifact CI/CD. Việc đánh dấu `sensitive` giúp giảm hiển thị vô ý nhưng không mã hóa hoặc loại giá trị khỏi state và plan. Tương tự, lấy secret từ secret manager không bảo đảm Terraform không lưu giá trị nếu data source hoặc resource đưa nó vào state.

Hãy tránh hardcode và truyền secret trên command line; ưu tiên workload identity, credential ngắn hạn và secret manager; bảo vệ backend/state/plan/log bằng encryption, quyền tối thiểu, audit và retention. Khi phát hiện secret bị lộ, rotate/revoke trước rồi truy tìm các bản sao trong Git, state, plan, log, cache và artifact. Lập bản đồ đầy đủ các điểm xuất hiện giúp nhóm kiểm soát secret xuyên suốt vòng đời Terraform và giảm nguy cơ lộ thông tin xác thực.
