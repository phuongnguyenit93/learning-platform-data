# Đánh dấu sensitive và hiểu giới hạn che giấu dữ liệu

**Chương: Biến đầu vào**

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Việc khai báo input variable có kiểu rõ ràng giúp tái sử dụng cấu hình giữa các môi trường; việc bảo vệ giá trị đầu vào giúp giảm nguy cơ lộ mật khẩu, token, khóa API và thông tin kết nối trong quá trình triển khai.

Terraform cung cấp thuộc tính **sensitive** để đánh dấu dữ liệu cần được che trong các đầu ra hiển thị của Terraform. Tuy nhiên, che giá trị trên màn hình không đồng nghĩa với mã hóa, xóa khỏi state hay bảo đảm bí mật ở mọi hệ thống bên ngoài. Người vận hành cần hiểu rõ dữ liệu được che ở đâu, vẫn được lưu ở đâu và ai có thể đọc nó.

## 1. sensitive có ý nghĩa gì?

Trong một khối **variable** hoặc **output**, thuộc tính **sensitive = true** đánh dấu giá trị là nhạy cảm. Terraform dùng thông tin này để che giá trị trong một số đầu ra CLI và giao diện, ví dụ khi hiển thị plan hoặc output thông thường.

Ví dụ khai báo mật khẩu cơ sở dữ liệu:

~~~hcl
variable "db_password" {
  description = "Password used by the database administrator"
  type        = string
  sensitive   = true
}
~~~

Khi cấu hình tham chiếu **var.db_password**, Terraform vẫn dùng giá trị thật để đánh giá cấu hình và gửi thuộc tính tương ứng tới provider. Trong đầu ra CLI, Terraform thường hiển thị dấu che hoặc thông báo rằng giá trị là sensitive thay vì in giá trị thật.

**sensitive** là metadata về cách xử lý và hiển thị giá trị. Nó không phải một kiểu dữ liệu mới, không tự mã hóa chuỗi, không thay thế phân quyền truy cập và không tự xóa bí mật khỏi các tệp Terraform tạo ra.

## 2. Đánh dấu input variable nhạy cảm

### 2.1. Khai báo biến và sử dụng trong resource

Một biến có thể chứa mật khẩu, token hoặc khóa truy cập. Hãy khai báo kiểu dữ liệu và đánh dấu sensitive ngay tại điểm nhận dữ liệu:

~~~hcl
variable "db_username" {
  description = "Database administrator name"
  type        = string
}

variable "db_password" {
  description = "Database administrator password"
  type        = string
  sensitive   = true
}

resource "aws_db_instance" "application" {
  identifier        = "application-db"
  engine            = "postgres"
  instance_class    = "db.t3.micro"
  allocated_storage = 20

  username = var.db_username
  password = var.db_password
}
~~~

Ví dụ tập trung vào cách truyền một biến sensitive tới thuộc tính của resource. Trước khi dùng trong môi trường thật, cần bổ sung các cấu hình mạng, mã hóa, backup, phiên bản engine, chính sách truy cập và kích thước phù hợp với dịch vụ. Cần kiểm tra tài liệu provider và plan vì thay đổi cấu hình database có thể gây gián đoạn hoặc thay thế tài nguyên.

### 2.2. Giá trị nhạy cảm được truyền qua biểu thức

Khi một giá trị sensitive được dùng trong biểu thức, Terraform theo dõi tính nhạy cảm của kết quả. Ví dụ:

~~~hcl
variable "service_token" {
  type      = string
  sensitive = true
}

locals {
  authorization_header = "Bearer ${var.service_token}"
}
~~~

**local.authorization_header** cũng được xem là nhạy cảm vì nó chứa giá trị bắt nguồn từ **var.service_token**. Nếu giá trị đó xuất hiện trong một đầu ra Terraform có hỗ trợ đánh dấu sensitive, Terraform có thể che nó khi hiển thị.

Tính nhạy cảm lan theo dữ liệu được dùng trong biểu thức. Việc đổi tên biến, gán sang local hoặc ghép với một chuỗi khác không làm bí mật trở thành dữ liệu công khai.

### 2.3. Đánh dấu output nhạy cảm

Nếu module cần trả về một giá trị có chứa bí mật, output tương ứng cũng phải được đánh dấu:

~~~hcl
output "service_credential" {
  description = "Sensitive credential passed through this module"
  value       = var.service_token
  sensitive   = true
}
~~~

Ví dụ trên minh họa cơ chế đánh dấu output. Trong thiết kế thực tế, nên hạn chế trả credential ra output; hãy để ứng dụng lấy bí mật trực tiếp từ secret manager khi có thể. Output sensitive vẫn được ghi trong state và có thể được đọc bởi người hoặc quy trình có quyền truy cập state.

Nếu một module con xuất ra output sensitive và root module muốn truyền tiếp giá trị đó, output ở root module cũng phải được khai báo phù hợp:

Giả sử module con đã khai báo output có tên service_credential và đánh dấu output đó là sensitive. Root module có thể truyền tiếp giá trị như sau:

~~~hcl
module "application" {
  source = "./modules/application"
}

output "application_credential" {
  value     = module.application.service_credential
  sensitive = true
}
~~~

Việc đánh dấu ở từng ranh giới module giúp Terraform biết giá trị nào cần che khi hiển thị. Nó không tạo một ranh giới bảo mật mới giữa module con và root module.

## 3. Terraform che dữ liệu ở đâu?

Khi giá trị được đánh dấu sensitive, Terraform che giá trị trong nhiều đầu ra hiển thị do Terraform kiểm soát, chẳng hạn:

- Giá trị của biến sensitive khi hiển thị trong plan.
- Thuộc tính resource được tạo từ giá trị sensitive.
- Output được khai báo sensitive trong đầu ra thông thường.
- Giá trị sensitive được truyền qua biểu thức và tiếp tục được đánh dấu trong các ngữ cảnh Terraform hỗ trợ.

Ví dụ, khi plan thay đổi resource sử dụng **var.db_password**, đầu ra có thể cho thấy thuộc tính password đã thay đổi nhưng che nội dung cụ thể. Người review vẫn cần xem các thay đổi khác, chẳng hạn resource nào bị thay thế, quyền nào được mở rộng hoặc database nào có thể bị xóa.

Việc che phụ thuộc vào metadata sensitive mà Terraform và provider biết được. Một provider có thể đánh dấu thuộc tính riêng của nó là sensitive; đồng thời, người viết cấu hình có thể đánh dấu biến hoặc output của mình. Không nên giả định mọi chuỗi có tên password, token hoặc secret đều tự động được che nếu chưa được đánh dấu hoặc provider chưa mô tả thuộc tính đó là nhạy cảm.

## 4. Những nơi dữ liệu vẫn có thể tồn tại

### 4.1. State vẫn có thể chứa giá trị thật

Đây là giới hạn quan trọng nhất: **sensitive = true** không loại giá trị khỏi Terraform state. Terraform vẫn có thể cần lưu giá trị để theo dõi trạng thái và lập kế hoạch cho các lần chạy tiếp theo.

Vì vậy, state phải được xem như dữ liệu nhạy cảm nếu cấu hình có sử dụng bí mật. Khi dùng remote backend, hãy áp dụng các biện pháp phù hợp:

- Bật mã hóa khi lưu trữ và khi truyền dữ liệu theo khả năng của backend.
- Giới hạn quyền đọc và ghi state theo nguyên tắc quyền tối thiểu.
- Bật state locking để tránh các lần ghi state đồng thời khi backend hỗ trợ.
- Bật versioning hoặc cơ chế khôi phục phù hợp, đồng thời kiểm soát quyền đọc các phiên bản cũ.
- Theo dõi quyền truy cập, audit log và chính sách lưu giữ của backend.

State locking giúp phối hợp thao tác ghi state. Nó không mã hóa state, không che bí mật và không thay thế kiểm soát quyền truy cập.

### 4.2. Saved plan có thể chứa dữ liệu nhạy cảm

Khi chạy **terraform plan -out=...**, Terraform tạo một file kế hoạch đã lưu để có thể review và dùng trong bước apply. File này có thể chứa các giá trị nhạy cảm cần thiết cho kế hoạch, dù đầu ra CLI đã che chúng.

Hãy bảo vệ file plan tương tự state:

- Không commit file plan vào repository.
- Không đính kèm plan vào nơi chia sẻ công khai.
- Giới hạn người và job CI/CD có thể tải hoặc đọc artifact.
- Thiết lập thời hạn lưu và xóa artifact theo chính sách.
- Không đưa nội dung plan hoặc bản JSON của plan vào log công khai.

Khi cần kiểm tra plan bằng công cụ tự động, phải hiểu định dạng đầu ra và cách nó biểu diễn các giá trị sensitive. Đừng giả định việc chuyển plan sang JSON sẽ tự động loại bỏ dữ liệu bí mật.

### 4.3. Các lệnh output có thể hiển thị giá trị thật

Lệnh **terraform output** thông thường che output được đánh dấu sensitive. Tuy nhiên, các tùy chọn máy đọc như **-json** hoặc **-raw** có thể xuất giá trị thật để phục vụ tích hợp. Vì vậy, không gửi kết quả của các lệnh này vào log pipeline hoặc hệ thống có quyền truy cập rộng.

Ví dụ:

~~~bash
terraform output
terraform output -json
terraform output -raw service_credential
~~~

Hai lệnh sau có thể làm lộ giá trị nhạy cảm nếu output được đánh dấu sensitive. Chỉ chạy trong ngữ cảnh được kiểm soát, với người dùng có quyền phù hợp và đầu ra được xử lý an toàn. Nếu một pipeline cần giá trị bí mật để tiếp tục, hãy truyền trực tiếp qua cơ chế secret được bảo vệ thay vì in ra log.

### 4.4. Log, script và hệ thống bên ngoài

Terraform chỉ có thể kiểm soát cách nó xử lý và hiển thị dữ liệu trong những ngữ cảnh mà Terraform biết. Giá trị vẫn có thể bị lộ nếu được truyền sang:

- Log debug hoặc log của provider.
- Script **local-exec**, **remote-exec**, shell history hoặc command line.
- Công cụ CI/CD ghi lại biến môi trường hoặc lệnh đã chạy.
- Hệ thống giám sát, tracing, ticket, chat hoặc artifact được tích hợp.
- Ứng dụng hoặc dịch vụ đích ghi request, header hay cấu hình ra log.

Không bật log chi tiết ở môi trường có bí mật nếu chưa đánh giá nội dung log và quyền truy cập. Không đưa secret trực tiếp vào câu lệnh, URL, thông báo lỗi hoặc output chỉ để tiện debug. Hãy xử lý lỗi mà không in giá trị đầu vào.

## 5. sensitive không phải mã hóa hay kiểm soát truy cập

Các cơ chế sau giải quyết những vấn đề khác nhau:

| Cơ chế | Tác dụng | Không bảo đảm |
|---|---|---|
| **sensitive = true** | Che giá trị trong các đầu ra Terraform được hỗ trợ | Không loại giá trị khỏi state hoặc plan |
| Mã hóa backend | Bảo vệ dữ liệu lưu trữ và/hoặc truyền tải theo cấu hình backend | Không ngăn người có quyền đọc hợp lệ lấy dữ liệu |
| IAM/RBAC và quyền repository | Giới hạn ai có thể truy cập state, plan, pipeline và secret | Không tự che dữ liệu trong log mà người có quyền xem |
| Secret manager | Lưu trữ, phân phối, luân chuyển và kiểm soát quyền truy cập bí mật | Không tự ngăn ứng dụng hoặc pipeline ghi secret ra log |
| Ephemeral values | Giúp tránh lưu một số giá trị vào state và plan trong các ngữ cảnh được phép | Không làm mọi đầu vào Terraform trở thành ephemeral |

Một giá trị được che trên màn hình vẫn có thể đọc được bởi người có quyền truy cập state hoặc plan. Một state được mã hóa vẫn có thể bị lộ nếu credential truy cập backend bị đánh cắp. Bảo mật cần kết hợp phân quyền, mã hóa, quản lý secret, quy trình CI/CD và giám sát.

## 6. Chủ động bỏ đánh dấu bằng nonsensitive()

Terraform có hàm **nonsensitive(value)** để loại bỏ đánh dấu sensitive khỏi một giá trị. Sau khi gọi hàm, Terraform xem kết quả là không nhạy cảm và có thể hiển thị nó trong đầu ra.

Ví dụ:

~~~hcl
variable "service_token" {
  type      = string
  sensitive = true
}

locals {
  token_length = length(var.service_token)
}

output "token_length" {
  value = nonsensitive(local.token_length)
}
~~~

Ví dụ chỉ công bố độ dài token, không công bố token. Dù vậy, ngay cả thông tin suy ra từ bí mật cũng cần được đánh giá trước khi bỏ đánh dấu. Không gọi **nonsensitive()** trên toàn bộ mật khẩu hoặc token chỉ để làm plan dễ đọc hơn.

**nonsensitive()** không xóa dữ liệu khỏi state và không làm thay đổi giá trị gốc. Nó chỉ gỡ nhãn nhạy cảm trên giá trị trả về. Nếu dùng sai, bí mật có thể xuất hiện trong plan, output, log hoặc giao diện review.

Có thể dùng **issensitive(value)** trong biểu thức hoặc **terraform console** để kiểm tra một giá trị có đang mang nhãn sensitive hay không:

~~~hcl
issensitive(var.service_token)
issensitive(local.token_length)
~~~

Hãy dùng việc kiểm tra này để hiểu luồng lan truyền nhạy cảm. Không in giá trị gốc ra console chỉ để xác minh nhãn.

## 7. Ephemeral values: giảm dữ liệu được lưu trong state và plan

### 7.1. Khác biệt giữa sensitive và ephemeral

Từ Terraform 1.10, input variable có thể được khai báo **ephemeral = true**. Ephemeral value được dùng trong quá trình plan/apply nhưng bị loại khỏi state và saved plan trong các ngữ cảnh Terraform cho phép.

Hai thuộc tính có mục đích khác nhau:

| Thuộc tính | Mục đích |
|---|---|
| **sensitive = true** | Che giá trị trong đầu ra hiển thị được hỗ trợ |
| **ephemeral = true** | Không lưu giá trị vào state và saved plan; giới hạn nơi có thể sử dụng |

Với token hoặc credential ngắn hạn, có thể cần cả hai thuộc tính:

~~~hcl
terraform {
  required_version = ">= 1.10.0"
}

variable "vault_address" {
  description = "Vault server address"
  type        = string
}

variable "vault_token" {
  description = "Short-lived token used by the Vault provider"
  type        = string
  sensitive   = true
  ephemeral   = true
}

provider "vault" {
  address = var.vault_address
  token   = var.vault_token
}
~~~

Ví dụ này minh họa việc truyền ephemeral variable vào provider configuration, một ngữ cảnh được Terraform hỗ trợ. Cấu hình còn cần khai báo biến **vault_address** và provider phù hợp với môi trường sử dụng.

### 7.2. Ephemeral có giới hạn sử dụng

Ephemeral value không phải giá trị thay thế trực tiếp cho mọi input variable. Terraform chỉ cho phép sử dụng chúng trong các ngữ cảnh ephemeral phù hợp, chẳng hạn provider configuration, ephemeral resource, provisioner/connection block và các write-only argument được hỗ trợ.

Không thể tùy ý đưa ephemeral value vào một thuộc tính resource thông thường nếu ngữ cảnh đó yêu cầu Terraform lưu giá trị vào state. Một số provider/resource có thể cung cấp write-only argument để nhận bí mật mà không lưu giá trị vào state; khả năng này phụ thuộc phiên bản Terraform và schema của provider/resource cụ thể.

Trước khi dùng, hãy xác nhận:

- Phiên bản Terraform hỗ trợ ephemeral variable.
- Provider configuration hoặc resource argument là ngữ cảnh ephemeral được phép.
- Provider và resource có hỗ trợ write-only argument nếu cần truyền giá trị vào resource.
- Không xuất giá trị đó qua output thông thường hoặc truyền vào input hay thuộc tính không hỗ trợ ephemeral.
- Pipeline có cấp và thu hồi credential ngắn hạn theo đúng vòng đời.

Ephemeral giảm nơi Terraform lưu giá trị, nhưng không ngăn provider, ứng dụng hoặc script bên ngoài ghi nó vào log hay hệ thống khác. Vẫn cần phân quyền và kiểm soát luồng dữ liệu.

## 8. Cung cấp secret an toàn cho Terraform

### 8.1. Dùng biến môi trường trong pipeline

Một cách phổ biến để truyền giá trị cho input variable là biến môi trường theo mẫu **TF_VAR_<tên_biến>**. Ví dụ, với biến **db_password**, pipeline có thể cấp **TF_VAR_db_password** từ kho secret được bảo vệ:

~~~powershell
$env:TF_VAR_db_password = "<injected-by-ci-secret-store>"
terraform plan -input=false
~~~

Placeholder trong ví dụ không phải mật khẩu thật. Hệ thống CI/CD cần lấy giá trị từ secret store và cấp vào tiến trình theo cơ chế bảo mật của nền tảng. Không ghi giá trị vào script đã commit, file .tfvars công khai hoặc tham số command line.

Biến môi trường tránh việc đặt secret trực tiếp trong câu lệnh, nhưng vẫn cần được bảo vệ. Job, process con, bước debug hoặc script có quyền đọc environment có thể truy cập giá trị. Hãy giới hạn người có quyền sửa pipeline, đọc cấu hình job và truy cập runner.

### 8.2. Dùng secret manager

Secret manager có thể lưu và phân phối credential theo quyền, thời hạn và chính sách luân chuyển. Terraform có thể tạo secret store, policy và danh tính workload; pipeline hoặc ứng dụng có thể lấy bí mật theo danh tính được cấp.

Nếu Terraform đọc secret từ một data source thông thường, cần kiểm tra provider có đưa giá trị vào state hay không. Việc data source che giá trị trong CLI không có nghĩa giá trị được loại khỏi state. Khi yêu cầu không lưu bí mật vào state, hãy xem xét ephemeral resource hoặc cơ chế cấp secret bên ngoài Terraform nếu provider và phiên bản hỗ trợ.

### 8.3. Không lưu bí mật trong repository

Các tệp .tfvars có thể chứa giá trị nhạy cảm. Không commit credential thật vào repository, kể cả trong nhánh riêng hoặc file ví dụ. Có thể cung cấp file mẫu với giá trị giả:

~~~hcl
db_username = "example_admin"
db_password = "replace-through-secure-input"
~~~

File mẫu giúp người dùng hiểu tên và kiểu biến cần cung cấp. Tệp biến thực tế cần được cấp ngoài repository, với quyền truy cập và thời hạn lưu phù hợp. Thêm tên tệp vào .gitignore chỉ ngăn Git theo dõi trong các trường hợp thông thường; nó không xóa một bí mật đã được commit trước đó khỏi lịch sử repository.

## 9. Quy trình làm việc an toàn trong CI/CD

Một pipeline triển khai có thể áp dụng các bước sau:

1. **Cấp credential:** lấy secret từ kho được bảo vệ, ưu tiên token ngắn hạn hoặc danh tính workload.
2. **Khởi tạo Terraform:** chạy **terraform init** trong thư mục root module, sử dụng backend và quyền truy cập đã được cấu hình.
3. **Kiểm tra cấu hình:** chạy **terraform fmt -check** và **terraform validate**.
4. **Tạo plan:** truyền input variable theo cơ chế đã chọn, dùng **-input=false** và lưu plan trong artifact riêng tư nếu cần review.
5. **Review:** kiểm tra tài nguyên được tạo, cập nhật, thay thế hoặc xóa; không yêu cầu người review mở bí mật để xác nhận thay đổi.
6. **Apply:** chỉ dùng plan đã được review và bảo vệ; giới hạn quyền thực hiện apply.
7. **Thu hồi và dọn dẹp:** kết thúc vòng đời credential, xóa artifact theo chính sách và kiểm tra log có vô tình chứa secret không.

Ví dụ lệnh kiểm tra và tạo plan:

~~~bash
terraform init
terraform fmt -check
terraform validate
terraform plan -input=false -out="deployment.tfplan"
~~~

Lệnh trên giả định các biến bắt buộc đã được cấp bằng nguồn đầu vào được bảo vệ. File deployment.tfplan cần được xử lý như dữ liệu nhạy cảm nếu cấu hình có secret.

## 10. Những lỗi thường gặp

| Lỗi | Vì sao nguy hiểm | Cách khắc phục |
|---|---|---|
| Cho rằng **sensitive = true** mã hóa state | State vẫn có thể chứa giá trị thật | Bảo vệ backend bằng mã hóa, quyền tối thiểu, locking và audit |
| Đánh dấu biến nhưng quên output | Giá trị có thể bị lộ ở ranh giới output | Đánh dấu output sensitive khi thật sự cần trả giá trị nhạy cảm |
| In **terraform output -json** vào log | Đầu ra JSON có thể chứa giá trị sensitive thật | Không ghi output bí mật vào log; giới hạn quyền và xử lý trực tiếp |
| Commit tệp .tfvars có mật khẩu | Bí mật đi vào lịch sử repository và bản sao | Dùng secret store hoặc cơ chế cấp biến được bảo vệ |
| Đưa token vào **local-exec** hoặc command line | Shell, process list và log có thể lưu giá trị | Tránh truyền secret qua lệnh; dùng provider hoặc cơ chế secret chuyên dụng |
| Dùng **nonsensitive()** để bỏ cảnh báo | Có thể làm lộ bí mật trong đầu ra | Chỉ gỡ nhãn khi giá trị đã được chứng minh là an toàn để công khai |
| Dùng data source secret rồi cho rằng state không chứa dữ liệu | Provider có thể lưu giá trị đọc được vào state | Kiểm tra schema/provider và dùng ephemeral hoặc cơ chế ngoài Terraform khi phù hợp |
| Dùng ephemeral value trong resource argument thông thường | Ngữ cảnh có thể không được Terraform cho phép | Dùng đúng ephemeral context hoặc write-only argument được hỗ trợ |
| Bật debug log khi xử lý secret | Log có thể chứa request hoặc giá trị nhạy cảm | Giới hạn thời gian, quyền truy cập và kiểm tra log trước khi chia sẻ |

## 11. Checklist trước khi đưa cấu hình sensitive vào production

- Biến chứa mật khẩu, token hoặc khóa truy cập đã được khai báo **sensitive = true** chưa?
- Output nào có thể chứa bí mật đã được đánh dấu và có thật sự cần tồn tại không?
- Backend state đã được mã hóa, phân quyền tối thiểu, bật locking và audit phù hợp chưa?
- Saved plan và artifact pipeline có được bảo vệ như state không?
- Secret có xuất hiện trong command line, shell history, log, ticket hoặc repository không?
- CI/CD có lấy bí mật từ kho được bảo vệ và giới hạn người có quyền đọc không?
- Có thể dùng credential ngắn hạn, workload identity hoặc ephemeral value thay cho secret dài hạn không?
- Nếu dùng **nonsensitive()**, giá trị sau khi bỏ nhãn có thực sự an toàn để hiển thị không?
- Provider và resource có hỗ trợ write-only hoặc ephemeral context cần thiết không?
- Có quy trình luân chuyển, thu hồi và xử lý sự cố khi bí mật bị lộ không?

## 12. Kết luận

**sensitive = true** giúp Terraform che giá trị nhạy cảm trong các đầu ra hiển thị được hỗ trợ, nhưng không mã hóa và không loại giá trị khỏi state hoặc saved plan. Các lệnh output dạng máy đọc, log, script, provider và hệ thống CI/CD cũng có thể làm lộ dữ liệu nếu không được kiểm soát.

Hãy đánh dấu sensitive tại input variable và output cần thiết, bảo vệ state và plan, cấp bí mật qua secret manager hoặc biến môi trường được kiểm soát, đồng thời hạn chế việc đưa secret vào log và repository. Với Terraform 1.10 trở lên, ephemeral values có thể giảm dữ liệu nhạy cảm được lưu trong state và plan ở những ngữ cảnh được hỗ trợ. Kết hợp đúng các cơ chế này giúp quy trình plan/apply dễ review mà vẫn bảo vệ credential trong suốt vòng đời triển khai.
