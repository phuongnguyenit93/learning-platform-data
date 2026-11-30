# Nhận diện dữ liệu nhạy cảm có thể được lưu trong state

## Mục tiêu

Terraform state là dữ liệu quan trọng để Terraform ánh xạ resource trong cấu hình với tài nguyên thật. State còn lưu nhiều thuộc tính mà provider đọc được hoặc trả về sau khi tạo và cập nhật tài nguyên. Một số thuộc tính có thể chứa mật khẩu, token, endpoint nội bộ, certificate, thông tin định danh hoặc dữ liệu vận hành mà không nên công khai. Vì vậy, người vận hành cần biết dữ liệu nào có thể đi vào state, nơi state được lưu và những đường nào có thể làm lộ nội dung đó.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong chương `Terraform State`, bài này tập trung nhận diện dữ liệu nhạy cảm có thể được lưu trong state và các bản sao liên quan, hiểu giới hạn của `sensitive`, rồi chọn biện pháp giảm lưu trữ và bảo vệ phù hợp.

Sau khi hoàn thành, bạn có thể:

- Giải thích vì sao Terraform state có thể chứa dữ liệu nhạy cảm.
- Nhận diện secret trong resource attributes, data source, output, plan và bản backup.
- Phân biệt việc che giá trị trên CLI bằng `sensitive` với việc ngăn lưu giá trị vào state.
- Nhận biết những lệnh và artifact có thể xuất dữ liệu nhạy cảm.
- Bảo vệ local state, remote backend, state versions và saved plan.
- Giảm lưu secret bằng ephemeral values và write-only arguments khi Terraform/provider hỗ trợ.
- Xử lý sự cố khi secret đã xuất hiện trong state, log hoặc repository.

## Terraform state lưu những gì?

Terraform state là bản ghi có cấu trúc về các đối tượng mà một cấu hình đang quản lý. State thường chứa:

- Địa chỉ resource và thông tin ánh xạ tới ID của tài nguyên thật.
- Các thuộc tính của resource mà provider lưu hoặc trả về, chẳng hạn tên, ID, cấu hình, endpoint và metadata.
- Giá trị của các output thuộc root module.
- Dữ liệu được đọc từ data source và lưu cùng trạng thái cần thiết cho lần chạy tiếp theo.
- Thông tin phụ trợ như phiên bản state, lineage và serial.

Provider có thể trả về nhiều thuộc tính hơn những gì người viết cấu hình trực tiếp. Một số thuộc tính được đánh dấu nhạy cảm trong schema của provider, nhưng vẫn cần được lưu để Terraform quản lý hoặc đọc lại tài nguyên. Do đó, state cần được xem như dữ liệu có thể chứa secret, kể cả khi file HCL không có mật khẩu viết trực tiếp.

Ví dụ, một resource database có thể nhận mật khẩu từ input variable. Provider cần giá trị này để tạo hoặc cập nhật database; tùy schema và hành vi provider, giá trị hoặc thông tin tương ứng có thể được lưu trong state. Một resource khác có thể trả về connection string hoặc bootstrap token sau khi tạo. Các giá trị này cũng cần được kiểm tra khi đánh giá nội dung state.

Không phải mọi input variable đều tự động được lưu thành một mục độc lập trong state. Rủi ro xuất hiện khi giá trị được dùng trong resource/data source/output hoặc được lưu trong saved plan và dữ liệu phụ trợ của Terraform. Hãy đánh giá đường đi của dữ liệu từ nguồn cấp đến các thành phần được lưu, thay vì chỉ tìm các biến có tên `password`.

## Những loại dữ liệu cần coi là nhạy cảm

Các nhóm dữ liệu thường gặp gồm:

| Nhóm | Ví dụ | Rủi ro nếu bị lộ |
|---|---|---|
| Mật khẩu và secret | Database password, bootstrap password, API token | Truy cập trái phép vào dịch vụ hoặc tài khoản |
| Credential cloud | Access key, client secret, service principal secret | Chiếm quyền thao tác tài nguyên cloud |
| Khóa và certificate | Private key, TLS private key, certificate bundle có khóa | Giả mạo dịch vụ, giải mã hoặc thiết lập kết nối trái phép |
| Connection information | Connection string có user/password, URL chứa token | Truy cập hệ thống nội bộ hoặc database |
| Token bootstrap và recovery | Join token, recovery code, initial admin token | Chiếm quyền quản trị hoặc tham gia cụm hệ thống |
| Dữ liệu nội bộ | Private IP, hostname nội bộ, cấu hình network, policy | Tiết lộ kiến trúc và bề mặt tấn công |
| Metadata vận hành | User name, account ID, tên bucket, tên cluster | Hỗ trợ trinh sát hoặc liên kết các hệ thống nội bộ |

Không phải mọi ID hoặc hostname đều là secret theo cùng mức độ. Tuy vậy, chúng có thể nhạy cảm theo chính sách tổ chức và khi kết hợp với các dữ liệu khác. Hãy phân loại theo tác động nếu người không có quyền truy cập được xem hoặc sử dụng dữ liệu đó.

## Dữ liệu nhạy cảm đi vào state qua những đường nào?

### Giá trị truyền vào resource

Một biến mật khẩu có thể được truyền trực tiếp vào thuộc tính resource:

```hcl
variable "database_password" {
  description = "Mật khẩu quản trị database."
  type        = string
  sensitive   = true
}

resource "aws_db_instance" "primary" {
  identifier        = "orders-primary"
  engine            = "postgres"
  instance_class    = "db.t3.micro"
  allocated_storage = 20
  username          = "dbadmin"
  password          = var.database_password
}
```

`sensitive = true` giúp Terraform che giá trị trong một số đầu ra CLI, nhưng không ngăn giá trị được gửi tới provider hoặc được lưu trong state nếu resource/provider cần lưu nó. Ví dụ resource trên chỉ minh họa đường truyền của mật khẩu; cấu hình database thực tế còn cần các thuộc tính mạng, mã hóa, backup và các thiết lập bảo mật phù hợp.

### Resource tạo secret

Một resource có thể tự tạo mật khẩu hoặc token. Ví dụ với provider Random:

```hcl
resource "random_password" "database" {
  length           = 24
  special          = true
  override_special = "!#$%&*()-_=+[]{}<>:?"
}

output "database_password" {
  value     = random_password.database.result
  sensitive = true
}
```

Output được đánh dấu sensitive để hạn chế hiển thị trong giao diện CLI thông thường. Tuy nhiên, resource `random_password` phải lưu kết quả để giữ mật khẩu ổn định giữa các lần plan/apply; vì thế giá trị vẫn nằm trong state. Nếu người có quyền đọc state lấy được nội dung, họ có thể lấy mật khẩu.

### Data source đọc secret hoặc cấu hình nhạy cảm

Data source có thể đọc secret từ hệ thống bên ngoài, ví dụ secret manager hoặc parameter store. Dù Terraform không tạo secret, dữ liệu đọc được có thể được lưu trong state nếu kết quả data source được ghi nhận. Chỉ đọc những trường cần thiết, giới hạn quyền đọc và cân nhắc cách dữ liệu được chuyển tiếp sang resource hoặc output.

### Output công bố giá trị

Output có thể lưu giá trị trong state để module cha hoặc người dùng root module truy cập. Đánh dấu `sensitive = true` giúp che giá trị trong một số lệnh CLI, nhưng output vẫn có thể được lưu trong state. Không tạo output cho secret chỉ để thuận tiện debug hoặc truyền dữ liệu nếu có cách khác ít rủi ro hơn.

### Saved plan và file phụ trợ

Saved plan lưu dữ liệu cần thiết để Terraform áp dụng đúng kế hoạch đã tạo. Plan có thể chứa giá trị đầu vào, thuộc tính nhạy cảm và dữ liệu cần cho thao tác apply. Các bản state backup, bản sao state do backend lưu phiên bản, log debug và artifact CI/CD cũng có thể chứa hoặc làm lộ dữ liệu tương tự.

Vì vậy, bảo vệ state mà bỏ quên plan file, log hoặc backup vẫn để lại đường rò rỉ.

## `sensitive` che hiển thị, không ngăn lưu trữ

Khai báo một variable là sensitive:

```hcl
variable "api_token" {
  description = "Token dùng để cấu hình tích hợp API."
  type        = string
  sensitive   = true
}
```

Hoặc đánh dấu output:

```hcl
output "service_token" {
  value       = some_resource.service.token
  description = "Token của dịch vụ."
  sensitive   = true
}
```

Terraform sử dụng metadata sensitive để hạn chế hiển thị giá trị trong output CLI và các thông báo plan/apply thông thường. Tính nhạy cảm cũng được lan truyền qua nhiều biểu thức khi giá trị nhạy cảm tham gia phép tính.

Tuy nhiên, cần nhớ:

- `sensitive = true` không mã hóa giá trị trong state.
- Nó không ngăn provider nhận giá trị để thực hiện API call.
- Nó không bảo đảm giá trị biến mất khỏi saved plan.
- Nó không thay thế quyền truy cập backend, mã hóa lưu trữ hoặc kiểm soát artifact.
- Người có quyền đọc state hoặc dữ liệu máy đọc có thể lấy được giá trị nhạy cảm.

Không dùng `nonsensitive()` chỉ để làm output dễ xem hoặc để vượt qua cảnh báo. Hàm này chủ động gỡ nhãn nhạy cảm khỏi giá trị; nếu dùng sai, secret có thể xuất hiện trong log, plan hoặc giao diện hiển thị. Chỉ declassify khi đã xác định giá trị không còn nhạy cảm và có lý do rõ ràng.

## Các lệnh có thể làm lộ giá trị

Một số lệnh được thiết kế để xuất state hoặc output dưới dạng máy đọc. Chúng hữu ích cho vận hành nhưng có thể hiển thị secret ở dạng rõ:

| Lệnh | Dữ liệu có thể xuất | Cách sử dụng an toàn |
|---|---|---|
| `terraform state pull` | Toàn bộ state hiện tại dưới dạng JSON | Chỉ chạy khi thật sự cần; không pipe ra log hoặc thư mục chia sẻ |
| `terraform show -json` | State hoặc plan dưới dạng JSON, gồm giá trị nhạy cảm | Xử lý như dữ liệu secret; giới hạn quyền và thời hạn lưu |
| `terraform output -json` | Output của root module ở dạng JSON; giá trị sensitive có thể được hiển thị | Chỉ dùng trong job được kiểm soát và không in toàn bộ kết quả |
| `terraform output -raw <name>` | Giá trị của một output, kể cả output sensitive khi được yêu cầu theo cách này | Không dùng để debug trên terminal/log công khai |
| `terraform plan -out=<file>` | Saved plan có thể chứa dữ liệu nhạy cảm | Bảo vệ file như state và xóa theo retention policy |

Ví dụ lệnh sau tạo bản state JSON có thể chứa secret:

```shell
terraform state pull > state-backup.json
```

Không chạy lệnh này trong pipeline thông thường chỉ để kiểm tra nhanh. Nếu cần sao lưu hoặc chẩn đoán state, dùng quy trình backup được phê duyệt, lưu trong nơi mã hóa và giới hạn quyền truy cập. Không đính kèm file JSON state vào issue, chat, pull request hoặc artifact công khai.

`terraform state list` chỉ liệt kê địa chỉ resource, không xuất toàn bộ thuộc tính như `state pull`, nhưng tên resource, tên môi trường và địa chỉ vẫn có thể là metadata nhạy cảm theo chính sách nội bộ. Hãy cân nhắc nội dung log kể cả với các lệnh tưởng như chỉ hiển thị thông tin tổng quan.

## Bảo vệ local state và remote backend

### Local state

Nếu dùng local backend, state thường nằm trong file `terraform.tfstate` tại working directory. Terraform cũng có thể tạo bản backup khi cập nhật state. Các file này thường là JSON văn bản và không nên được coi là an toàn chỉ vì chúng nằm trên máy phát triển.

Biện pháp cơ bản:

- Thêm `*.tfstate`, `*.tfstate.*` và file plan vào `.gitignore`.
- Giới hạn quyền đọc thư mục dự án và ổ đĩa lưu state.
- Không đồng bộ state vào thư mục cloud cá nhân hoặc nơi chia sẻ không kiểm soát.
- Không gửi file state qua email, chat hoặc ticket không có kiểm soát truy cập.
- Xóa bản sao tạm theo chính sách retention sau khi hoàn tất công việc.

`.gitignore` chỉ ngăn Git thêm file chưa được theo dõi; nó không gỡ file đã commit khỏi lịch sử repository. Nếu state đã từng được commit, phải xử lý như một sự cố dữ liệu nhạy cảm.

### Remote backend

Remote backend tập trung state và thường cung cấp quyền truy cập, mã hóa, audit và locking tùy nền tảng. Ví dụ S3 backend:

```hcl
terraform {
  required_version = ">= 1.10.0"

  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "application/prod/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

Ví dụ dùng native S3 state locking của Terraform 1.10 trở lên. Bucket, IAM policy, mã hóa và quyền thao tác lock file phải được cấu hình theo yêu cầu backend và phiên bản Terraform đang dùng. Không đưa access key hoặc secret vào backend block.

Với remote backend, cần:

- Bật mã hóa khi lưu trữ và dùng TLS khi truyền dữ liệu.
- Giới hạn IAM hoặc quyền tương đương tới đúng bucket, key, workspace và thao tác cần thiết.
- Dùng KMS hoặc cơ chế quản lý khóa phù hợp nếu tổ chức yêu cầu kiểm soát khóa mã hóa.
- Bật audit log và theo dõi truy cập state.
- Dùng state locking để tránh các thao tác đồng thời trên cùng state khi backend hỗ trợ.
- Bảo vệ version history, backup và bản sao phục hồi với quyền tương đương state hiện tại.
- Phân tách state theo môi trường và phạm vi ownership để giảm số người cần quyền đọc.

Mã hóa at-rest không thay thế access control. Người hoặc role có quyền giải mã và đọc object state vẫn có thể lấy secret. State locking bảo vệ tính nhất quán khi ghi, không che nội dung state và không thay thế phân quyền.

## Rủi ro khi chia sẻ remote state

`terraform_remote_state` cho phép một cấu hình đọc output từ state của root module khác. Tuy nhiên, quyền truy cập backend cần thiết để đọc remote state có thể cho phép đọc toàn bộ state object, không chỉ các output mà cấu hình tiêu thụ tham chiếu.

Ví dụ:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"
  config = {
    bucket = "company-terraform-state"
    key    = "network/prod/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

locals {
  vpc_id = data.terraform_remote_state.network.outputs.vpc_id
}
```

Consumer chỉ cần `vpc_id`, nhưng credential truy cập state có thể đọc object state chứa thêm nhiều thuộc tính. Nếu cần chia sẻ một vài giá trị không bí mật, cân nhắc công bố chúng qua Parameter Store, service catalog hoặc registry có quyền truy cập hẹp hơn. Không đưa password, token hoặc private key vào output chỉ để module khác lấy được.

## Giảm dữ liệu được lưu bằng ephemeral values

Từ Terraform 1.10, có thể khai báo một số input variable là ephemeral để giá trị không được ghi vào plan file hoặc state. Cách này phù hợp với dữ liệu chỉ cần trong thời gian thực thi, nhưng Terraform giới hạn nơi ephemeral value được sử dụng.

Ví dụ:

```hcl
variable "bootstrap_token" {
  description = "Token tạm thời dùng trong quá trình bootstrap."
  type        = string
  sensitive   = true
  ephemeral   = true
}
```

Giá trị ephemeral có thể được dùng trong các ngữ cảnh cho phép, chẳng hạn provider configuration hoặc đối số write-only phù hợp. Không thể dùng nó tùy tiện ở thuộc tính resource thông thường nếu giá trị đó phải được lưu để Terraform theo dõi trạng thái. Hãy kiểm tra ràng buộc của phiên bản Terraform và ngữ cảnh sử dụng.

Ephemeral và sensitive giải quyết hai mục tiêu khác nhau:

| Cơ chế | Mục tiêu | Có ngăn lưu giá trị không? |
|---|---|---|
| `sensitive = true` | Che giá trị trong một số đầu ra CLI | Không, nếu giá trị được dùng trong dữ liệu state/plan cần lưu |
| `ephemeral = true` | Giữ giá trị trong phạm vi thực thi được phép mà không lưu vào state/plan | Có, trong các ngữ cảnh ephemeral được hỗ trợ |

## Write-only arguments của resource

Từ Terraform 1.11, Terraform hỗ trợ write-only arguments cho resource khi provider khai báo schema tương ứng. Thuộc tính write-only nhận giá trị để gửi tới API nhưng không yêu cầu provider trả lại hoặc lưu giá trị đó trong state theo cách của thuộc tính thông thường.

Ví dụ khái niệm:

```hcl
resource "example_service" "app" {
  name          = "orders-api"
  bootstrap_key = var.bootstrap_key
}
```

Trong ví dụ này, `bootstrap_key` chỉ là tên minh họa cho một write-only argument. Không phải mọi resource/provider đều hỗ trợ thuộc tính write-only; hãy kiểm tra tài liệu provider và phiên bản đã khóa trước khi sử dụng. Khi provider hỗ trợ, kết hợp write-only argument với ephemeral input variable để giảm khả năng secret đi vào state và plan.

Write-only không có nghĩa secret không còn rủi ro. Giá trị vẫn đi qua tiến trình Terraform, provider và API đích; có thể xuất hiện trong biến môi trường, log debug, hệ thống secret store hoặc dịch vụ nhận. Vẫn cần bảo vệ các thành phần đó.

## Quy trình xử lý khi phát hiện secret trong state

Nếu phát hiện password, token hoặc private key đã được lưu trong state, hãy coi đây là dữ liệu đã có khả năng bị truy cập bởi mọi principal có quyền đọc state hoặc bản sao của nó.

Quy trình xử lý:

1. **Giới hạn truy cập:** Xác định backend, object, workspace, state versions, backup và các role có quyền đọc. Tạm thời thu hẹp quyền nếu cần.
2. **Đánh giá phạm vi:** Xác định loại secret, resource liên quan, thời gian tồn tại và các nơi state/plan/log có thể đã được sao chép.
3. **Xoay vòng hoặc thu hồi:** Đổi password, revoke token, thay private key/certificate hoặc thu hồi credential bị lộ. Không chỉ xóa chuỗi khỏi file rồi coi sự cố đã kết thúc.
4. **Sửa đường dữ liệu:** Cập nhật cấu hình để giảm việc lưu secret; cân nhắc ephemeral values và write-only arguments nếu được hỗ trợ.
5. **Xử lý bản sao:** Theo retention policy, xử lý state versions, backup, saved plan, artifact và log. Bản sao cũ có thể vẫn chứa giá trị cũ.
6. **Xác minh:** Tạo plan mới, kiểm tra không còn sử dụng credential cũ và ghi nhận quyền truy cập đã được cập nhật.
7. **Ghi lại sự cố:** Lưu thông tin cần thiết cho audit mà không sao chép secret vào ticket hoặc báo cáo.

Không sửa trực tiếp JSON state bằng trình soạn thảo để xóa một trường nhạy cảm. State có cấu trúc và metadata riêng; chỉnh sửa thủ công có thể làm hỏng ánh xạ hoặc khiến Terraform hiểu sai tài nguyên. Dùng quy trình state operation được hỗ trợ và phối hợp với owner của backend.

Nếu secret đã commit vào Git, thêm `.gitignore` không xóa nội dung khỏi commit history hoặc clone của người khác. Ưu tiên revoke/rotate secret ngay, sau đó xử lý repository history và các bản sao theo quy trình bảo mật.

## Checklist bảo vệ dữ liệu nhạy cảm

- [ ] Xác định resource, data source và output nào có thể chứa secret.
- [ ] Kiểm tra provider schema để biết thuộc tính nào được đánh dấu sensitive hoặc write-only.
- [ ] Đánh dấu input/output sensitive để giảm hiển thị vô tình.
- [ ] Không tạo output secret nếu không có nhu cầu rõ ràng.
- [ ] Ưu tiên secret manager/workload identity thay cho secret hard-code.
- [ ] Dùng ephemeral variable và write-only argument khi phiên bản/provider hỗ trợ và ngữ cảnh phù hợp.
- [ ] Bảo vệ local state, remote state, state backup và state versions.
- [ ] Bật mã hóa, access control, audit và locking phù hợp cho backend.
- [ ] Hạn chế quyền đọc backend; remote state consumer chỉ nên có quyền cần thiết.
- [ ] Không để state, plan hoặc JSON output trong Git, log hoặc artifact công khai.
- [ ] Giới hạn quyền và thời hạn lưu của saved plan cùng CI artifacts.
- [ ] Có quy trình rotate/revoke credential khi phát hiện secret bị lộ.

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Secret bị lộ dù variable có `sensitive = true` | Sensitive chỉ che hiển thị; giá trị vẫn được lưu khi resource/provider cần | Bảo vệ state/plan và xem xét ephemeral hoặc write-only nếu hỗ trợ |
| `terraform output` hiển thị dấu che nhưng JSON có giá trị rõ | JSON output phục vụ máy đọc và có thể chứa sensitive value | Không ghi JSON output vào log; giới hạn quyền và xử lý như secret |
| Remote state consumer đọc được nhiều dữ liệu hơn dự kiến | Backend permission cho phép đọc toàn bộ state object | Dùng kênh chia sẻ giá trị hẹp hơn hoặc tách state và quyền truy cập |
| Secret vẫn còn sau khi đổi password | State version, backup, plan artifact hoặc log cũ còn giữ giá trị | Xử lý tất cả bản sao theo retention và access policy; xác minh rotate/revoke |
| `.gitignore` đã có nhưng state vẫn nằm trong Git | File đã được tracking hoặc commit trước đó | Gỡ khỏi tracking/history theo quy trình và rotate secret đã lộ |
| Không thể dùng ephemeral variable ở resource attribute | Ngữ cảnh đó yêu cầu giá trị được lưu trong state | Dùng write-only argument nếu provider hỗ trợ hoặc thiết kế lại luồng secret |
| State locking được bật nhưng người không liên quan vẫn đọc state | Locking kiểm soát ghi đồng thời, không phải quyền đọc | Sửa IAM/backend access policy và audit quyền truy cập |

## Bài tự kiểm tra

1. Vì sao Terraform state có thể chứa mật khẩu dù mật khẩu không được viết trực tiếp trong file `.tf`?
2. `sensitive = true` khác gì với `ephemeral = true`?
3. Vì sao saved plan và state backup cũng phải được bảo vệ như state chính?
4. Những lệnh nào có thể xuất sensitive value ở dạng JSON hoặc raw text?
5. Vì sao `terraform_remote_state` có thể mở rộng quyền đọc vượt quá các output mà consumer sử dụng?
6. Khi secret đã xuất hiện trong state hoặc Git history, vì sao rotate/revoke quan trọng hơn chỉ xóa file?
7. Write-only argument cần điều kiện gì từ Terraform và provider để giảm lưu secret?

Bạn hoàn thành bài khi có thể lần theo đường đi của một secret từ input hoặc provider tới resource, output, plan và state; giải thích đúng giới hạn của sensitive; và đề xuất cách bảo vệ backend cùng bản sao liên quan.

Trong module Terraform, state là dữ liệu vận hành có thể chứa thông tin xác thực và cấu hình nội bộ. Hãy mặc định state, backup và saved plan cần được bảo vệ; giảm dữ liệu nhạy cảm được lưu khi có cơ chế phù hợp; đồng thời duy trì quy trình rotate/revoke để xử lý secret đã bị lộ.
