# Kiểm soát truy cập state và các đầu ra giữa root module

Terraform state là dữ liệu vận hành có giá trị cao: nó liên kết resource address với tài nguyên thật và lưu nhiều thuộc tính mà provider đọc được. Một số thuộc tính có thể chứa thông tin nhạy cảm. Vì vậy, quyền đọc state cũng cần được xem là quyền truy cập dữ liệu nhạy cảm, còn quyền ghi state có thể ảnh hưởng trực tiếp đến cách Terraform quản lý hạ tầng.

Khi nhiều root module chia sẻ dữ liệu, `terraform_remote_state` là một cách thuận tiện để đọc root outputs từ state khác. Tuy nhiên, quyền backend cần thiết để đọc state có thể cho phép truy cập toàn bộ state snapshot, không chỉ các output mà consumer sử dụng. Thiết kế an toàn cần phân biệt state storage với public module contract, cấp quyền theo nguyên tắc tối thiểu và công bố các giá trị cần thiết qua một kênh có phạm vi truy cập phù hợp.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao Terraform state cần được bảo vệ như dữ liệu nhạy cảm.
- Phân biệt quyền đọc state, ghi state, locking và quyền thao tác cloud qua provider.
- Thiết kế backend access theo root module, môi trường và nhóm sở hữu.
- Hiểu giới hạn bảo mật của `sensitive` đối với state, outputs và plan files.
- Giải thích `terraform_remote_state` cung cấp root outputs nhưng backend access có thể đọc toàn bộ state snapshot.
- Thiết kế root outputs như contract nhỏ, ổn định và không chứa secret.
- Chọn giữa remote state, data source, Parameter Store, secret manager, DNS hoặc service registry.
- Tách quyền producer và consumer giữa các root module.
- Thiết kế CI identity, plan/apply roles và audit trail phù hợp.
- Quản lý thay đổi contract outputs mà không làm hỏng consumer.

## 2. Vì sao Terraform state cần được bảo vệ?

### 2.1. State không chỉ chứa resource IDs

State lưu binding giữa resource address và remote object, cùng các thuộc tính cần thiết để Terraform lập kế hoạch và quản lý tài nguyên. Tùy provider và resource, state có thể chứa:

- Resource IDs, ARNs, endpoints, IP addresses và metadata.
- Cấu hình network, IAM, database và storage.
- Các thuộc tính do API trả về, kể cả thuộc tính không hiển thị trong HCL.
- Giá trị từ input variables hoặc provider attributes có thể nhạy cảm.
- Root outputs đã được công bố từ module.

Không giả định state chỉ chứa các giá trị công khai. Một số resource có thể lưu password, token, connection string hoặc dữ liệu nhạy cảm khác trong state tùy schema provider và cách cấu hình.

### 2.2. State có thể chứa secret dù variable được đánh dấu sensitive

`sensitive = true` giúp Terraform che giá trị trong nhiều đầu ra CLI và UI. Nó không mã hóa, loại bỏ hoặc ngăn Terraform lưu giá trị vào state và plan file.

Ví dụ một database password được truyền qua sensitive variable vẫn có thể xuất hiện trong state của resource nếu provider lưu thuộc tính đó. Vì vậy, phải bảo vệ backend, backup, saved plan, log và các hệ thống có thể đọc state.

### 2.3. Đọc state cũng là một quyền nhạy cảm

Người có quyền đọc state có thể lấy được nhiều dữ liệu hơn những gì cần cho một thay đổi cụ thể. Nếu state chứa credentials, cấu hình nội bộ hoặc topology hạ tầng, quyền đọc có thể giúp người dùng thu thập thông tin để truy cập hệ thống.

Quyền đọc state cần được giới hạn theo owner, root module và môi trường, tương tự cách giới hạn quyền truy cập secret store.

### 2.4. Ghi state là quyền có tác động lớn

Người có quyền ghi state có thể thay đổi binding, metadata hoặc các giá trị Terraform dùng để đối chiếu hạ tầng. Một thao tác state sai có thể khiến Terraform đề xuất tạo mới, bỏ quản lý hoặc thay thế tài nguyên thật.

Quyền ghi backend nên chỉ cấp cho pipeline hoặc operator chịu trách nhiệm apply và state migration. Không cấp quyền ghi state rộng cho mọi contributor chỉ vì họ cần xem plan.

## 3. Phân biệt các lớp quyền

Terraform thường tương tác với backend và provider qua hai luồng xác thực độc lập. Ngoài ra còn có quyền ở CI và quyền đọc artifact.

| Lớp quyền | Cho phép | Cần kiểm soát |
|---|---|---|
| Backend read | Đọc state và metadata theo backend | Nội dung state có thể chứa dữ liệu nhạy cảm |
| Backend write | Ghi state snapshot và metadata | Có thể thay đổi binding Terraform quản lý |
| Backend lock | Tạo, kiểm tra và giải phóng lock nếu backend hỗ trợ | Tránh thao tác ghi đồng thời |
| Provider read | Đọc resource và data source từ cloud API | Có thể tiết lộ topology và metadata |
| Provider write | Tạo, cập nhật hoặc xóa tài nguyên | Có tác động trực tiếp đến hạ tầng |
| CI artifact access | Tải plan, logs hoặc test outputs | Artifact có thể chứa secret hoặc state data |

### 3.1. Backend credentials khác provider credentials

Backend credentials cho phép Terraform truy cập nơi lưu state. Provider credentials cho phép Terraform gọi API của nền tảng để quản lý resource.

Ví dụ, S3 backend có thể dùng một identity để đọc/ghi object state, trong khi AWS provider dùng một role khác để tạo EC2 hoặc VPC. Cùng một tiến trình Terraform có thể cần cả hai loại quyền; chúng không tự động giống nhau.

Không đưa access key, secret key, token hoặc password trực tiếp vào backend block hay provider block được commit. Dùng workload identity, role assumption, environment được bảo vệ hoặc cơ chế xác thực ngắn hạn của nền tảng.

### 3.2. Plan role và apply role

Job chỉ tạo plan thường cần đọc state, truy vấn provider và có thể cần quyền thao tác backend lock. Nó không nhất thiết cần quyền tạo hoặc xóa cloud resource.

Job apply cần quyền backend để đọc/ghi state và quyền provider để thực hiện các hành động trong plan. Cấp các quyền này cho protected deployment environment hoặc identity riêng.

Chi tiết permission phụ thuộc backend. Ví dụ backend có thể cần quyền ghi object lock metadata dù job không ghi state snapshot. Đọc tài liệu backend để cấp đúng quyền, không suy luận chỉ từ tên lệnh.

### 3.3. Workspace không tự tạo security boundary

Terraform CLI workspace tách state instance trong cùng root module, nhưng các workspace dùng chung cấu hình HCL và provider configuration. Chọn workspace `prod` không tự cấp identity production, cũng không giới hạn quyền đọc state ở workspace đó.

Nếu cần cách ly quyền truy cập mạnh, tách backend key/storage boundary, root module hoặc workspace quản trị có RBAC của dịch vụ từ xa. Sau đó áp dụng IAM/backend policy để thực thi ranh giới.

## 4. Bảo vệ backend state

### 4.1. Dùng remote backend được quản trị

Với nhóm làm việc, dùng backend remote có cơ chế xác thực, locking và backup/versioning phù hợp thay vì chia sẻ local `terraform.tfstate` qua Git hoặc chat.

Backend remote giúp tập trung quyền truy cập và lịch sử state. Tuy nhiên, chỉ chuyển state lên remote không tự làm nó an toàn; cần cấu hình encryption, IAM, locking, logging và recovery.

### 4.2. Mã hóa khi lưu và khi truyền

Backend nên mã hóa state khi lưu trữ và sử dụng kết nối TLS khi truyền. Với object storage, cấu hình encryption at rest và policy yêu cầu HTTPS/TLS theo khả năng dịch vụ.

Nếu dùng customer-managed encryption key, giới hạn quyền sử dụng key cho identity thực sự cần đọc/ghi state. Quyền đọc object và quyền giải mã có thể là hai lớp policy riêng.

### 4.3. Giới hạn quyền theo state key

Nếu backend lưu nhiều root module trong cùng bucket/container, đặt key prefix hoặc storage boundary theo domain và môi trường:

```text
terraform-state/
  platform/network/terraform.tfstate
  platform/identity/terraform.tfstate
  applications/orders/dev/terraform.tfstate
  applications/orders/prod/terraform.tfstate
```

Backend policy nên giới hạn identity của team orders chỉ đọc/ghi state mà team đó sở hữu. Network team có thể công bố một số output cho consumer mà không cấp quyền ghi state network.

### 4.4. Bật versioning và backup

Backend nên có lịch sử phiên bản hoặc cơ chế backup state được kiểm soát. Backup giúp khôi phục sau thao tác state sai, nhưng bản backup cũng chứa dữ liệu nhạy cảm và cần quyền truy cập, encryption, retention tương ứng.

Không lưu state backup trong repository, thư mục chia sẻ công khai hoặc artifact không giới hạn người tải. Ghi rõ ai được phép restore và quy trình xác minh backend/workspace trước khi phục hồi.

### 4.5. Dùng state locking

Locking giúp ngăn nhiều tiến trình cùng ghi một state khi backend hỗ trợ. Giữ locking mặc định trong plan/apply và state operations.

Không tắt lock để xử lý nhanh một lỗi lock. Xác định tiến trình đang giữ lock, kiểm tra session còn hoạt động hay không và chỉ force-unlock theo quy trình khi chắc chắn lock bị bỏ lại.

Lock chỉ bảo vệ state tương ứng; nó không khóa các state khác hoặc các thao tác cloud thực hiện ngoài Terraform.

### 4.6. Audit access

Bật audit log hoặc access log phù hợp để truy vết:

- Identity nào đọc hoặc ghi state.
- Thời điểm truy cập và backend key được truy cập.
- Thao tác lock/unlock hoặc state migration.
- Ai tải plan artifact hoặc backup nếu hệ thống hỗ trợ theo dõi.
- Thay đổi IAM/backend policy liên quan.

Log cần tránh ghi secret hoặc toàn bộ nội dung state. Lưu audit evidence theo retention và quyền truy cập của tổ chức.

## 5. Ví dụ backend có cấu hình bảo vệ

Ví dụ S3 backend minh họa bucket, key, region, encryption và locking:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/network/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

Ví dụ yêu cầu phiên bản Terraform và backend hỗ trợ `use_lockfile` phù hợp. Xác nhận phiên bản CLI được pin và cấu hình bucket versioning, encryption key, public access block, TLS policy và IAM riêng trong nền tảng.

Không thêm access key hoặc secret vào backend block. Cơ chế xác thực cần được cung cấp từ environment/role hoặc phương thức được backend hỗ trợ.

## 6. Root outputs là contract công khai giữa các root module

### 6.1. Output ở module con và root module

Output của child module chỉ có thể được dùng trực tiếp bởi module gọi nó thông qua biểu thức `module.<name>.<output>`. Muốn công bố giá trị ra khỏi root module qua state, root module phải khai báo output riêng.

```hcl
module "network" {
  source = "./modules/network"
}

output "vpc_id" {
  description = "ID VPC dùng chung cho các ứng dụng"
  value       = module.network.vpc_id
}
```

Root output trở thành một phần state snapshot và có thể được đọc bởi consumer qua remote state hoặc một cơ chế công bố khác.

### 6.2. Chỉ công bố giá trị consumer cần

Output contract nên nhỏ, có tên rõ ràng và ổn định. Ví dụ:

- VPC ID hoặc subnet IDs.
- Internal DNS name hoặc service endpoint.
- ARN/ID của role mà consumer được phép assume.
- ID hoặc path của secret trong secret manager.
- Kết quả cấu hình không nhạy cảm mà consumer cần để kết nối.

Tránh output toàn bộ resource object hoặc toàn bộ cấu hình provider. Consumer chỉ nên nhận các thuộc tính cần thiết để tích hợp.

### 6.3. Không công bố secret value

Không đưa password, private key, API token, database connection secret hoặc credential vào root output để consumer lấy qua remote state.

Nếu consumer cần secret, công bố secret reference như ARN, resource ID hoặc path. Consumer dùng identity riêng để đọc secret value từ secret manager theo quyền tối thiểu.

### 6.4. Output sensitive không làm state an toàn hơn

```hcl
output "database_password" {
  value     = var.database_password
  sensitive = true
}
```

`sensitive = true` giúp che giá trị trong một số CLI/UI output. Giá trị vẫn được lưu trong state snapshot và có thể được đọc bởi principal có quyền truy cập state. Không dùng sensitive output làm kênh chia sẻ secret giữa root module.

### 6.5. Thiết kế output có schema và version

Khi nhiều consumer phụ thuộc output, có thể nhóm các giá trị liên quan thành một object có schema rõ ràng:

```hcl
output "network_contract" {
  description = "Các định danh mạng được công bố cho consumer"
  value = {
    schema_version     = 1
    vpc_id             = module.network.vpc_id
    private_subnet_ids = module.network.private_subnet_ids
  }
}
```

`schema_version` là quy ước của contract do nhóm thiết kế. Khi đổi tên key hoặc semantics, cần thông báo và có migration path cho consumer.

Không đưa secret value vào object này. Nếu một trường không cần cho mọi consumer, cân nhắc output riêng hoặc một kênh publication khác.

## 7. Dùng terraform_remote_state và hiểu rủi ro

### 7.1. Cách remote_state hoạt động

`terraform_remote_state` là data source cho phép một root module đọc root outputs từ state của root module khác.

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"
  config = {
    bucket = "company-terraform-state"
    key    = "platform/network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

resource "aws_security_group" "application" {
  name        = "orders-application"
  description = "Security group for orders service"
  vpc_id      = data.terraform_remote_state.network.outputs.network_contract.vpc_id
}
```

Consumer chỉ tham chiếu root output `network_contract.vpc_id`. Backend được data source cấu hình để đọc state của producer.

### 7.2. Output interface hẹp không đồng nghĩa backend permission hẹp

Data source cung cấp root outputs cho biểu thức Terraform, nhưng để lấy các output đó, consumer cần truy cập state snapshot ở backend. Quyền đọc object state có thể cho phép đọc toàn bộ nội dung state, bao gồm thuộc tính không được công bố trong outputs.

Do đó, không cấp quyền đọc state chỉ vì consumer cần một VPC ID nếu state đó còn chứa nhiều dữ liệu nhạy cảm không liên quan.

### 7.3. Consumer state có thể lưu giá trị đã đọc

Giá trị data source được dùng trong cấu hình consumer có thể được ghi vào state của consumer theo cách Terraform quản lý data source. Vì vậy, output được đọc từ producer có thể tiếp tục xuất hiện trong state consumer.

Không truyền secret qua remote state với giả định nó chỉ tồn tại trong một lần đọc. Bảo vệ cả producer state, consumer state và các plan/artifact liên quan.

### 7.4. Remote state không tạo dependency deployment tự động

Terraform không tạo một transaction hay dependency graph xuyên hai root module độc lập. Consumer đọc output hiện có; nó không tự apply producer trước khi chạy.

Pipeline cần xác định thứ tự triển khai và cách xử lý khi contract thay đổi. State lock ở producer không khóa state consumer.

### 7.5. Khi nào remote_state phù hợp?

Có thể phù hợp khi:

- Consumer cần một số output không nhạy cảm.
- Producer state được bảo vệ và consumer được phép đọc state snapshot.
- Số lượng consumer nhỏ hoặc quyền truy cập đã được quản lý rõ.
- Contract output ổn định và có quy trình versioning.

Nếu consumer chỉ cần một vài giá trị và không nên có quyền đọc toàn state, dùng kênh publication có phạm vi quyền hẹp hơn.

## 8. Các cách công bố dữ liệu thay cho remote_state

### 8.1. Parameter Store hoặc configuration registry

Producer có thể công bố metadata không nhạy cảm như VPC ID, subnet IDs hoặc endpoint nội bộ vào Parameter Store/configuration registry. Consumer chỉ cần quyền đọc đúng path.

Ví dụ AWS SSM Parameter Store:

```hcl
resource "aws_ssm_parameter" "network_contract_vpc_id" {
  name  = "/platform/network/v1/vpc-id"
  type  = "String"
  value = module.network.vpc_id
}
```

Consumer đọc giá trị:

```hcl
data "aws_ssm_parameter" "network_vpc_id" {
  name = "/platform/network/v1/vpc-id"
}

resource "aws_security_group" "application" {
  name   = "orders-application"
  vpc_id = data.aws_ssm_parameter.network_vpc_id.value
}
```

Consumer có thể được cấp quyền đọc đúng parameter path mà không cần quyền đọc producer state. Giá trị công bố cần có owner, naming convention và quy trình cập nhật.

### 8.2. Secret Manager hoặc Vault cho secret

Secret value nên nằm trong secret manager hoặc hệ thống quản lý secret chuyên dụng. Producer có thể công bố secret ARN, name hoặc path; consumer lấy giá trị bằng identity được cấp quyền.

Không xuất secret value qua Terraform root outputs, remote state, tfvars đã commit hoặc plan artifact. Secret manager vẫn cần policy, rotation, audit và quyền tối thiểu.

### 8.3. DNS và service discovery

Với endpoint dịch vụ, DNS hoặc service registry có thể phù hợp hơn remote state. Consumer tra cứu tên dịch vụ ổn định thay vì đọc state của producer.

Ví dụ, ứng dụng dùng `orders.internal.example` thay vì lấy IP instance hoặc load balancer từ state. Điều này giảm coupling với resource address và cho phép producer thay hạ tầng phía sau mà không đổi contract consumer.

### 8.4. Pipeline variables hoặc artifact contract

CI có thể lấy output đã được kiểm duyệt từ producer rồi truyền các giá trị không nhạy cảm cho consumer dưới dạng pipeline variables hoặc artifact có kiểm soát.

Artifact phải có provenance, commit/version, quyền truy cập và thời hạn lưu. Không đưa state JSON hoặc secret value vào artifact chỉ để chia sẻ một ID.

### 8.5. Chọn kênh theo loại dữ liệu

| Dữ liệu | Kênh thường phù hợp |
|---|---|
| VPC ID, subnet IDs, account metadata | Parameter Store/config registry hoặc remote_state khi quyền phù hợp |
| Service endpoint | DNS/service discovery hoặc registry |
| Secret value | Secret Manager/Vault và identity runtime |
| Secret reference | Output/registry có kiểm soát quyền |
| Contract phức tạp, version hóa | API/config registry hoặc artifact contract có version |

## 9. Phân quyền producer và consumer

### 9.1. Producer sở hữu state

Producer root module là chủ sở hữu các resource và state tương ứng. Nhóm producer chịu trách nhiệm:

- Cấp quyền backend read/write cho operator/pipeline của mình.
- Review và apply thay đổi state.
- Công bố outputs hoặc metadata được phép chia sẻ.
- Duy trì contract version và thông báo breaking changes.
- Quản lý backup, locking và khôi phục.

Consumer không nên có quyền ghi producer state hoặc thay đổi resource mà producer sở hữu.

### 9.2. Consumer chỉ nhận thông tin cần thiết

Consumer cần các giá trị cụ thể để cấu hình resource của mình. Ưu tiên truyền qua input variables từ pipeline hoặc đọc từ publication channel.

Nếu dùng remote_state, cấp read access có chủ đích và hiểu rằng quyền đó có thể tiết lộ toàn bộ state snapshot. Không cấp write access producer state cho consumer.

### 9.3. Quyền đọc và ghi khác nhau

Ví dụ ma trận quyền:

| Identity | Producer state | Consumer state | Cloud producer resources | Cloud consumer resources |
|---|---|---|---|---|
| Network plan job | Read + lock permissions | Không cần | Read-only nếu cần refresh | Không cần |
| Network apply job | Read/write + lock | Không cần | Quyền thay đổi network | Không cần |
| Application plan job dùng Parameter Store | Không cần | Read + lock permissions | Read metadata path cần thiết | Read-only nếu cần refresh |
| Application apply job | Không cần | Read/write + lock | Read metadata path cần thiết | Quyền thay đổi application |
| Security auditor | Read-only có phê duyệt hoặc audit API | Read-only theo scope | Read-only theo nhiệm vụ | Read-only theo nhiệm vụ |

Ma trận thực tế phải theo backend, cloud IAM và workflow. Một job plan có thể cần quyền ghi lock metadata dù không được phép ghi resource hoặc state snapshot.

### 9.4. Tách quyền theo môi trường

Production nên có backend path, identity và approval khác biệt với dev khi yêu cầu bảo mật/lifecycle khác nhau. Không dùng một credential toàn quyền cho mọi môi trường.

CLI workspace chỉ tách state; backend policy hoặc dịch vụ remote phải thực thi quyền truy cập. Với yêu cầu cách ly mạnh, dùng root module/backend boundary riêng.

## 10. CI/CD an toàn cho state và outputs

### 10.1. Pull request plan

Plan job nên:

1. Dùng identity ngắn hạn hoặc workload identity.
2. Có quyền đọc đúng state và quyền lock cần thiết.
3. Có provider read permissions cần cho refresh/plan.
4. Không có quyền cloud write nếu job chỉ lập kế hoạch.
5. Lưu plan artifact trong kho giới hạn quyền tải.
6. Hiển thị summary đã lọc, không in secret hoặc state.

### 10.2. Protected apply

Apply job nên:

- Chạy từ commit đã review.
- Dùng protected environment và approval theo rủi ro.
- Dùng identity riêng với quyền backend/provider cần thiết.
- Áp dụng plan artifact đúng commit nếu quy trình sử dụng saved plan.
- Ghi audit trail người phê duyệt, identity, backend/workspace và kết quả.
- Hạn chế quyền ghi state cho pipeline chịu trách nhiệm.

### 10.3. Bảo vệ plan files

Saved plan có thể chứa giá trị nhạy cảm, kể cả khi CLI che một số output. Plan JSON có thể hiển thị nhiều dữ liệu hơn dạng text.

Không commit `.tfplan`, plan JSON hoặc state file vào Git. Hạn chế artifact download, mã hóa nơi lưu, đặt retention ngắn và xóa artifact theo policy.

### 10.4. Không dùng output để truyền secret qua job

Không chạy `terraform output -json` rồi chuyển toàn bộ output vào log hoặc artifact công khai. Output JSON có thể bao gồm giá trị sensitive ở dạng rõ cho tiến trình có quyền truy cập.

Nếu job cần secret, lấy secret trực tiếp từ secret manager bằng identity của job. Truyền secret qua secure environment/secret channel, không qua Terraform outputs.

### 10.5. Audit cross-root dependency

Khi consumer phụ thuộc producer, CI nên ghi nhận:

- Producer root module và contract version/commit.
- Output hoặc parameter path được tiêu thụ.
- Consumer root module và commit.
- Identity đã đọc contract.
- Thứ tự triển khai và trạng thái approval.

Điều này giúp truy vết khi producer thay đổi subnet, endpoint hoặc role và consumer bị ảnh hưởng.

## 11. Version hóa outputs giữa root module

### 11.1. Output là public interface

Khi một root module công bố output cho nhiều consumer, output name, type và semantics trở thành contract. Đổi tên key, đổi map sang list hoặc thay ý nghĩa giá trị có thể phá vỡ consumer.

### 11.2. Thêm output theo hướng tương thích

Thêm output mới thường ít phá vỡ hơn xóa/đổi output hiện có. Tuy nhiên, cần review xem output có làm lộ dữ liệu nhạy cảm hoặc mở rộng quyền truy cập không.

### 11.3. Deprecate trước khi xóa

Khi muốn loại bỏ output cũ:

1. Xác định tất cả consumer đang dùng output.
2. Công bố output mới và giữ output cũ trong giai đoạn chuyển tiếp.
3. Cập nhật consumer theo thứ tự triển khai.
4. Xác nhận không còn consumer phụ thuộc output cũ.
5. Xóa output cũ trong thay đổi được review và thông báo.

### 11.4. Version hóa contract rõ ràng

Với contract phức tạp, có thể dùng schema version hoặc path version như `/platform/network/v1/...`. Không thay semantics trong cùng version mà không thông báo.

Versioning không thay thế access control. Một parameter path `v1` vẫn cần IAM policy và audit.

## 12. Quy trình thiết kế cross-root data sharing

1. Xác định producer và resource owner của dữ liệu.
2. Liệt kê chính xác giá trị consumer cần, không lấy toàn bộ resource object.
3. Phân loại từng giá trị là public metadata, sensitive metadata hay secret.
4. Chọn publication channel: remote_state, Parameter Store, secret manager, DNS, service registry hoặc pipeline contract.
5. Nếu dùng remote_state, đánh giá quyền đọc toàn state và nội dung nhạy cảm trong state.
6. Thiết kế root outputs nhỏ, ổn định và có description.
7. Cấp producer read/write và consumer read theo nguyên tắc tối thiểu.
8. Tách backend/provider identities và plan/apply roles.
9. Định nghĩa contract version, owner và migration path.
10. Thiết lập CI identity, approval, artifact protection và audit.
11. Kiểm thử consumer với dữ liệu contract đã công bố.
12. Theo dõi access logs và rà soát quyền định kỳ.

## 13. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Nghĩ state chỉ chứa IDs | Bỏ qua khả năng state lưu secret/metadata nhạy cảm | Bảo vệ state như dữ liệu nhạy cảm |
| Dùng sensitive như mã hóa | Secret vẫn nằm trong state/plan | Mã hóa backend và giới hạn quyền truy cập |
| Cấp consumer quyền đọc state chỉ để lấy một ID | Consumer có thể đọc toàn bộ state snapshot | Dùng parameter/config registry hoặc kênh hẹp hơn |
| Đưa password vào root output | Secret lan sang state và consumer | Chỉ công bố secret reference |
| Dùng remote_state như secret manager | Tăng phạm vi người có thể đọc secret | Dùng secret manager với identity riêng |
| Cấp consumer quyền ghi producer state | Có thể thay đổi binding producer | Chỉ cấp quyền đọc dữ liệu công bố |
| Dùng chung credential dev/prod | Một identity có thể tác động nhiều môi trường | Tách identity, backend policy và approval |
| Commit plan/state/backup | Lộ thông tin và mở rộng quyền truy cập | Lưu artifact trong kho bảo vệ, retention giới hạn |
| In output JSON vào log | Sensitive output có thể lộ giá trị rõ | Không dump toàn bộ outputs; lọc trường công khai |
| Không version hóa output contract | Thay đổi producer làm consumer hỏng | Thêm output mới, deprecate và migration có kế hoạch |
| Nhầm state lock là quyền truy cập | Lock không giới hạn ai đọc state | Dùng IAM/backend RBAC riêng |

## 14. Checklist bảo mật state và outputs

- [ ] State được lưu trong backend remote được quản trị.
- [ ] Backend encryption at rest và TLS in transit được bật theo yêu cầu.
- [ ] IAM giới hạn quyền theo root module, môi trường và owner.
- [ ] Quyền đọc state được xem là quyền truy cập dữ liệu nhạy cảm.
- [ ] Quyền ghi state chỉ cấp cho operator/pipeline có trách nhiệm.
- [ ] Backend locking được bật và không bị tắt trong vận hành thường lệ.
- [ ] Versioning/backup có retention và quyền restore rõ ràng.
- [ ] Audit log ghi nhận truy cập state và thay đổi policy.
- [ ] Backend credentials và provider credentials được quản lý riêng.
- [ ] Plan role không có quyền cloud write nếu không cần.
- [ ] Apply role dùng protected environment và approval phù hợp.
- [ ] Root outputs chỉ công bố dữ liệu consumer cần.
- [ ] Không có secret value trong root outputs hoặc remote_state contract.
- [ ] Sensitive không bị hiểu nhầm là mã hóa hoặc không lưu state.
- [ ] `terraform_remote_state` được đánh giá theo quyền đọc toàn state.
- [ ] Consumer chỉ có quyền đọc publication path cần thiết.
- [ ] Secret value được lấy từ secret manager bằng identity riêng.
- [ ] Contract output có owner, schema/version và migration path.
- [ ] Plan/state/JSON/log artifacts được bảo vệ và có retention.
- [ ] Không commit state, backup hoặc saved plan vào Git.

## 15. Câu hỏi tự đánh giá

1. Vì sao state cần được bảo vệ như dữ liệu nhạy cảm?
2. `sensitive = true` che giá trị ở đâu và không bảo vệ điều gì?
3. Backend credentials khác provider credentials như thế nào?
4. Vì sao quyền đọc state cũng có rủi ro bảo mật cao?
5. Plan job và apply job cần các quyền khác nhau ra sao?
6. `terraform_remote_state` cung cấp dữ liệu nào cho consumer?
7. Vì sao quyền đọc remote state có thể rộng hơn root outputs mà consumer sử dụng?
8. Tại sao không nên truyền secret value qua root outputs?
9. Khi nào Parameter Store hoặc service registry phù hợp hơn remote_state?
10. Secret reference khác secret value ở điểm nào?
11. Vì sao workspace không tự tạo backend RBAC?
12. Làm thế nào version hóa output contract để không phá consumer?

Người học sẵn sàng thiết kế chia sẻ dữ liệu giữa root module khi có thể giới hạn quyền backend theo owner, bảo vệ state và plan như dữ liệu nhạy cảm, công bố outputs tối thiểu và chọn kênh chia sẻ phù hợp với độ nhạy của từng giá trị.
