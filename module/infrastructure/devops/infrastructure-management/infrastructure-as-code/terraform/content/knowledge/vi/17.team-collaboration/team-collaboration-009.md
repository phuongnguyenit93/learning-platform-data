# Tránh xung đột khi nhiều root module cùng tác động một tài nguyên

Trong một tổ chức, nhiều nhóm có thể dùng các root module Terraform riêng để triển khai mạng, nền tảng dùng chung, database và ứng dụng. Việc tách root module giúp phân chia trách nhiệm và chu kỳ phát hành, nhưng cũng tạo rủi ro nếu nhiều cấu hình cùng quản lý một tài nguyên thực tế hoặc cùng ghi vào một state. Khi điều đó xảy ra, các lần plan/apply có thể ghi đè thay đổi của nhau, tạo resource trùng lặp hoặc phá hủy tài nguyên mà nhóm khác đang sử dụng.

Nguyên tắc quan trọng là xác định rõ quyền sở hữu: mỗi tài nguyên thực tế chỉ nên có một địa chỉ quản lý chính thức trong một state tại một thời điểm. Các root module khác nên tiêu thụ thông tin qua output, data source hoặc một giao diện được công bố rõ ràng. State locking giúp ngăn ghi đồng thời vào cùng một state; nó không khóa một tài nguyên cloud trên toàn tổ chức khi tài nguyên đó bị quản lý từ nhiều state khác nhau.

## 1. Root module và phạm vi quản lý

Root module là cấu hình Terraform tại thư mục mà người vận hành chạy các lệnh như `terraform init`, `terraform plan` và `terraform apply`. Mỗi root module có thể có backend, workspace, provider configuration, biến đầu vào và state riêng.

Ví dụ một tổ chức có thể chia cấu hình thành:

```text
infrastructure/
├── network/
│   ├── main.tf
│   └── versions.tf
├── data-platform/
│   ├── main.tf
│   └── versions.tf
└── applications/
    ├── catalog-api/
    │   ├── main.tf
    │   └── versions.tf
    └── billing-worker/
        ├── main.tf
        └── versions.tf
```

Mỗi thư mục có thể là một root module độc lập và có state riêng. Việc tách như vậy tạo ranh giới phát hành, quyền truy cập và trách nhiệm. Tuy nhiên, ranh giới thư mục không tự xác định quyền sở hữu tài nguyên. Nhóm cần quy định root module nào tạo, cập nhật và xóa từng VPC, subnet, database, bucket, security group hoặc dịch vụ dùng chung.

## 2. Một tài nguyên bị nhiều state quản lý sẽ gây rủi ro gì?

Giả sử root module `network` khai báo một VPC và lưu địa chỉ đó trong state A. Root module `application` cũng khai báo cùng VPC hoặc import cùng VPC vào state B. Cả hai state đều có thể giữ ID của cùng một đối tượng AWS.

Khi đó:

- Root module A có thể thay đổi CIDR hoặc tags theo cấu hình của nhóm mạng.
- Root module B có thể áp dụng cấu hình khác và ghi đè một số thuộc tính trên cùng VPC.
- Plan của A không nhất thiết biết B vừa apply, vì state A không được cập nhật bởi state B.
- Plan của B cũng không biết state A vừa thay đổi.
- Một root module có thể đề xuất destroy hoặc replacement trong khi root module còn lại vẫn cần đối tượng.

Terraform không cung cấp một khóa toàn cục cho tài nguyên cloud dùng chung giữa các state. Provider có thể đọc trạng thái hiện tại, nhưng hai state vẫn có thể cùng tuyên bố sở hữu một đối tượng. Kết quả có thể là drift lặp lại, cấu hình giằng co, thao tác xóa ngoài dự kiến hoặc state không còn phản ánh nhất quán quyền sở hữu.

## 3. Phân biệt xung đột cùng state và xung đột khác state

Hai tình huống này có cơ chế và cách xử lý khác nhau:

| Tình huống | Điều xảy ra | Locking có giúp không? |
|---|---|---|
| Hai pipeline cùng dùng một backend key/workspace và cùng state | Cùng truy cập một state; một thao tác có thể phải chờ thao tác kia | Có, backend locking có thể tuần tự hóa các thao tác cần khóa |
| Hai root module dùng hai state khác nhau nhưng cùng quản lý một resource thực tế | Mỗi state có lock riêng và không biết quyền sở hữu của state kia | Không, khóa của state A không khóa state B hoặc resource cloud |
| Hai root module dùng cùng state nhưng có cấu hình khác nhau | Cùng state bị nhiều root configuration diễn giải; mỗi cấu hình có thể đề xuất xóa những địa chỉ không có trong cấu hình của nó | Lock chỉ ngăn ghi đồng thời; không sửa được thiết kế dùng chung state sai cách |
| Hai root module quản lý các resource riêng nhưng có tham chiếu phụ thuộc | Các state độc lập trao đổi dữ liệu qua giao diện | Cần điều phối thứ tự pipeline; state lock không tạo transaction liên root |

Không dùng chung backend key chỉ để “chia sẻ” state giữa các root module. Một state nên thuộc về một root configuration có trách nhiệm rõ ràng. Nếu hai root module cần phối hợp, hãy truyền dữ liệu cần thiết qua output hoặc giao diện dữ liệu, thay vì để cả hai cùng quản lý cùng đối tượng.

## 4. State locking chỉ có phạm vi của một state

Khi backend hỗ trợ locking, Terraform lấy khóa trước các thao tác cần bảo vệ trên state. Ví dụ, hai pipeline cùng chạy apply trên một workspace/state thường được backend tuần tự hóa.

Nhưng nếu `network` dùng state key `network/production.tfstate` còn `catalog-api` dùng `apps/catalog/production.tfstate`, hai state có hai lock độc lập. Nếu cả hai cùng khai báo một VPC, khóa của network không ngăn pipeline ứng dụng thay đổi VPC đó.

Vì vậy, cần phân biệt:

- **State lock:** bảo vệ thao tác đồng thời trên một state.
- **Resource ownership:** quy định root module nào là nguồn cấu hình có thẩm quyền cho một tài nguyên thực tế.
- **Pipeline coordination:** sắp xếp thứ tự và điều kiện chạy giữa các root module độc lập.
- **Cloud API controls:** IAM, policy và quyền trên nền tảng giới hạn ai có thể thay đổi tài nguyên.

Muốn ngăn xung đột giữa các state, phải giải quyết bằng kiến trúc ownership, quyền truy cập và điều phối triển khai. Chỉ tăng `-lock-timeout` hoặc bật locking không giải quyết được việc nhiều state cùng quản lý một đối tượng.

## 5. Thiết lập ranh giới ownership theo lớp hạ tầng

Một cách phổ biến là giao quyền sở hữu theo domain hoặc lớp hạ tầng:

| Root module | Tài nguyên sở hữu | Dữ liệu công bố cho nhóm khác |
|---|---|---|
| `network` | VPC, subnet, route table, NAT gateway, shared security group | VPC ID, subnet IDs, route/domain metadata |
| `identity` | IAM role, policy dùng chung, workload identity | Role ARN, policy identifiers, trust contract |
| `data-platform` | Database, cache, storage dùng chung | Endpoint, port, database name, connection metadata không bí mật |
| `catalog-api` | Compute, service resources và cấu hình riêng của ứng dụng | Application endpoint hoặc service metadata nếu cần |

Nhóm sở hữu chịu trách nhiệm thay đổi resource, xử lý drift, backup và vòng đời. Nhóm tiêu thụ chỉ nhận các giá trị cần dùng, không khai báo lại resource dùng chung trong state của mình.

Ranh giới cần đủ nhỏ để nhóm có thể phát hành độc lập, nhưng không nên chia một resource duy nhất thành nhiều chủ sở hữu. Nếu một resource có nhiều thuộc tính do các nhóm khác nhau quản lý, hãy cân nhắc đưa resource về một root module sở hữu duy nhất và cung cấp giao diện để các nhóm đề xuất thay đổi. Một số provider có resource con chuyên biệt cho phép tách ownership theo phần cấu hình, nhưng chỉ dùng khi tài liệu provider xác nhận mô hình đó không gây tranh chấp.

## 6. Chia sẻ thông tin qua output và `terraform_remote_state`

Root module sở hữu hạ tầng có thể công bố output để root module khác tiêu thụ. Ví dụ root module `network`:

```hcl
output "vpc_id" {
  description = "VPC ID dùng chung cho các ứng dụng"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "Các subnet riêng dành cho workload"
  value       = [for subnet in aws_subnet.private : subnet.id]
}
```

Root module ứng dụng có thể đọc output từ remote state:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-terraform-state"
    key    = "network/production.tfstate"
    region = "ap-southeast-1"
  }
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = data.terraform_remote_state.network.outputs.private_subnet_ids[0]
}
```

Root module ứng dụng sử dụng subnet ID đã được network root module tạo. Nó không khai báo lại VPC hoặc subnet và do đó không trở thành chủ sở hữu thứ hai của những resource đó.

`terraform_remote_state` chỉ cung cấp dữ liệu output từ state khác; nó không cho phép root module tiêu thụ sửa resource thuộc state kia. Tuy nhiên, người đọc remote state thường cần quyền truy cập state object, không chỉ riêng output đã công bố. Vì state có thể chứa secret và thuộc tính nhạy cảm, hãy bảo vệ quyền truy cập và chỉ công bố những dữ liệu cần thiết. Với thông tin nhạy cảm hoặc giao diện cần phân quyền hẹp hơn, cân nhắc Parameter Store, secret manager, service discovery hoặc một API cấu hình chuyên dụng.

## 7. Remote state không tự tạo thứ tự triển khai giữa hai root module

Tham chiếu `terraform_remote_state` tạo quan hệ dữ liệu trong cấu hình consumer, nhưng không tạo một transaction hoặc dependency graph chung giữa hai lần apply độc lập.

Ví dụ, `catalog-api` đọc `private_subnet_ids` từ state network. Terraform có thể đọc output hiện có, nhưng không tự khởi chạy pipeline network hoặc đợi network root module hoàn tất một thay đổi mới. Nếu network đang thay subnet, nhóm phải điều phối thứ tự release và đảm bảo consumer dùng output phù hợp.

Một quy trình pipeline có thể là:

1. Plan và apply root module network khi có thay đổi nền tảng.
2. Xác minh output và health của hạ tầng mạng.
3. Chạy plan root module ứng dụng để đọc giá trị đã công bố.
4. Review và apply ứng dụng khi các dependency đã sẵn sàng.

Nếu hai root module thay đổi độc lập và không có phụ thuộc dữ liệu hoặc vận hành, pipeline có thể chạy song song. Nếu có quan hệ phụ thuộc, hãy biểu diễn bằng stage, artifact, approval hoặc orchestration trong CI/CD. Không giả định state lock sẽ điều phối nhiều state thành một thứ tự triển khai.

## 8. Dùng data source khi cần tra cứu tài nguyên hiện hữu

Trong một số trường hợp, root module consumer có thể tra cứu tài nguyên dùng chung bằng data source thay vì đọc remote state. Ví dụ, ứng dụng tìm VPC theo ID hoặc tag:

```hcl
data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

resource "aws_security_group" "app" {
  name   = "catalog-api"
  vpc_id = data.aws_vpc.shared.id
}
```

Data source đọc thông tin resource nhưng không sở hữu vòng đời resource đó. Đây là cách phù hợp khi có một định danh ổn định hoặc cơ chế tra cứu rõ ràng. Tuy nhiên, cần tránh truy vấn mơ hồ theo tag nếu nhiều tài nguyên có thể khớp hoặc tag không được kiểm soát.

Remote state output phù hợp khi consumer cần các output do root module owner công bố; data source phù hợp khi provider có API tra cứu tài nguyên theo ID hoặc tiêu chí. Cả hai cách đều chỉ đọc dữ liệu và không thay thế quy trình ownership.

## 9. Không khai báo lại resource dùng chung trong root module consumer

Một lỗi thường gặp là sao chép resource block của network vào root module ứng dụng vì ứng dụng cần dùng VPC ID. Điều này tạo hai địa chỉ Terraform ở hai state nhưng cùng trỏ tới một VPC nếu đối tượng được import hoặc cấu hình trùng ID.

Ví dụ không nên làm:

```hcl
# Root module network
resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"
}
```

```hcl
# Root module application - không khai báo lại VPC đã thuộc network state
resource "aws_vpc" "shared" {
  cidr_block = "10.40.0.0/16"
}
```

Hai block trên khi được apply độc lập có thể tạo hai VPC khác nhau, dù cấu hình trông giống nhau. Nếu resource ở root module ứng dụng được import để trỏ tới cùng VPC, hai state sẽ cùng tuyên bố sở hữu một đối tượng. Cả hai trường hợp đều cần được tránh: tạo trùng hạ tầng hoặc chia sẻ quyền sở hữu không an toàn.

Thay vào đó, root module ứng dụng nhận `vpc_id` qua biến hoặc data source, rồi chỉ quản lý resource thuộc ứng dụng như security group riêng, instance, target group hoặc service.

## 10. Dùng chung một module source không có nghĩa là dùng chung ownership

Hai root module có thể gọi cùng một child module source nhưng mỗi lời gọi tạo các resource instance riêng trong state của root module đó. Nếu cả hai root module truyền cùng định danh và cùng trỏ tới một đối tượng thực tế, việc dùng chung module source không ngăn xung đột.

Ví dụ, hai root module đều gọi `./modules/shared-database` với cùng identifier. Mỗi state có thể tạo địa chỉ riêng như `module.database.aws_db_instance.primary`, nhưng các địa chỉ đó không tự đồng nhất với nhau. Cần chọn một root module duy nhất làm owner của database; root module còn lại đọc endpoint hoặc metadata được công bố.

Child module là cách tái sử dụng cấu hình, không phải cơ chế khóa quyền sở hữu toàn cục. Ownership vẫn được xác định bởi state và quy ước vận hành của nhóm.

## 11. Phân tách backend key, workspace và quyền truy cập

Mỗi root module/môi trường cần có định danh state rõ ràng. Với S3 backend, ví dụ:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "network/production.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

Root module ứng dụng nên dùng key riêng, chẳng hạn `applications/catalog-api/production.tfstate`. Không dùng chung một key cho hai root module độc lập. Nếu dùng workspace, hãy xác minh cách backend tạo key cho từng workspace và cách quyền IAM giới hạn quyền đọc/ghi.

Quyền backend có thể củng cố ownership:

- Nhóm network có quyền apply state network.
- Nhóm ứng dụng có quyền apply state ứng dụng.
- Consumer chỉ được cấp quyền đọc output cần thiết nếu cơ chế chia sẻ cho phép.
- Pipeline production dùng workload identity hoặc role riêng, có audit.

Lưu ý, `terraform_remote_state` thường cần quyền đọc object state hoàn chỉnh. Nếu chính sách yêu cầu consumer chỉ được đọc một vài giá trị, nên xuất dữ liệu sang hệ thống có quyền truy cập hẹp hơn thay vì cấp quyền đọc toàn bộ state.

## 12. Điều phối CI/CD và ngăn apply đồng thời

Trong CI/CD, nên có concurrency control theo state key/workspace để tránh hai pipeline cùng apply vào một state. Backend locking là lớp bảo vệ bổ sung; pipeline có thể giảm hàng đợi và thông báo rõ người đang giữ state.

Đối với nhiều root module có quan hệ phụ thuộc, pipeline nên:

1. Xác định dependency giữa các root module.
2. Chạy producer trước khi consumer cần output mới.
3. Lưu plan artifact gắn với commit, workspace và state tương ứng.
4. Yêu cầu review cho thay đổi có ảnh hưởng tới root module dùng chung.
5. Chạy apply với danh tính và quyền đúng phạm vi state.
6. Kiểm tra output sau apply trước khi mở stage consumer.

Không nên dùng một global mutex duy nhất cho mọi root module nếu chúng quản lý tài nguyên độc lập; điều đó làm giảm khả năng triển khai song song. Hãy khóa theo state khi cần tuần tự hóa state và điều phối theo dependency khi có quan hệ giữa các root module.

## 13. Quy trình chuyển giao ownership giữa các root module

Đôi khi tổ chức cần chuyển một resource từ root module này sang root module khác. Đây là thao tác nhạy cảm vì hai state có thể tạm thời cùng quản lý hoặc không state nào quản lý đối tượng trong một khoảng thời gian.

Quy trình cần được lập kế hoạch và review:

1. Xác định resource address hiện tại, ID thực tế, backend và workspace nguồn.
2. Chọn root module đích, provider configuration và resource address mới.
3. Tạm dừng pipeline apply của cả nguồn và đích trong thời gian chuyển giao.
4. Tạo backup state nguồn và xác minh khả năng khôi phục; kiểm tra state đích trước khi nhập.
5. Dùng quy trình chuyển state được hỗ trợ cho backend/version đang dùng, hoặc gỡ mapping khỏi state nguồn rồi import vào state đích theo kế hoạch có kiểm soát.
6. Xác minh chỉ state đích còn quản lý resource và state nguồn không còn địa chỉ đó.
7. Chạy plan ở cả hai root module; bảo đảm nguồn không đề xuất tạo/xóa lại resource và đích không đề xuất replacement ngoài ý muốn.
8. Mở lại pipeline sau khi ownership mới được xác nhận.

Không apply root module nguồn sau khi resource đã được chuyển khỏi state của nó nếu HCL nguồn vẫn khai báo resource; Terraform có thể đề xuất tạo lại. Không apply root module đích trước khi resource được nhập và HCL đã mô tả đúng trạng thái thực tế. Với thay đổi địa chỉ trong cùng một state, có thể dùng `moved` block; `moved` không thay thế quy trình chuyển quyền sở hữu giữa hai state độc lập.

## 14. Phát hiện và xử lý dấu hiệu xung đột

Một số dấu hiệu cho thấy nhiều root module có thể cùng tác động một resource:

| Dấu hiệu | Cách điều tra |
|---|---|
| Hai state có cùng resource ID | Kiểm tra `terraform state list` và `terraform state show` ở từng root module/workspace |
| Plan của một root module liên tục hoàn tác thay đổi do nhóm khác thực hiện | Xác định HCL nào là nguồn mong muốn và ai sở hữu resource |
| Một resource bị tạo trùng ở nhiều môi trường ngoài dự kiến | Kiểm tra backend key, workspace và cấu hình `for_each`/module |
| Pipeline độc lập thay đổi cùng endpoint hoặc security rule | Xem dependency, IAM policy và ranh giới resource ownership |
| State lock không ngăn được thay đổi cạnh tranh | Xác định các pipeline có đang dùng state khác nhau hay không |
| Apply một root module đề xuất destroy tài nguyên dùng chung | Kiểm tra resource address bị bỏ khỏi cấu hình, state và consumer phụ thuộc |

Các lệnh đọc state hữu ích:

```bash
terraform state list
terraform state show 'aws_vpc.main'
terraform workspace show
```

Nếu cần so sánh hạ tầng thực tế với cấu hình, tạo plan trong từng root module và đúng workspace. Không dùng `state rm`, import hoặc force-unlock như cách thử nghiệm để xử lý xung đột; trước tiên cần xác định owner và có kế hoạch state operation rõ ràng.

## 15. Ví dụ tổng hợp: network owner và application consumer

Root module `network` sở hữu VPC và subnet:

```hcl
variable "vpc_cidr" {
  type        = string
  description = "CIDR của VPC dùng chung"
}

variable "private_subnets" {
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))
}

resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  tags = {
    Name = "shared-production"
  }
}

resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.main.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone
}

output "vpc_id" {
  value = aws_vpc.main.id
}

output "private_subnet_ids" {
  value = [for subnet in aws_subnet.private : subnet.id]
}
```

Root module `catalog-api` tiêu thụ subnet ID đã công bố:

```hcl
variable "ami_id" {
  type        = string
  description = "AMI ID của ứng dụng"
}

variable "instance_type" {
  type        = string
  description = "Loại EC2 instance"
  default     = "t3.micro"
}

data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-terraform-state"
    key    = "network/production.tfstate"
    region = "ap-southeast-1"
  }
}

resource "aws_security_group" "catalog" {
  name   = "catalog-api"
  vpc_id = data.terraform_remote_state.network.outputs.vpc_id
}

resource "aws_instance" "catalog" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = data.terraform_remote_state.network.outputs.private_subnet_ids[0]
  vpc_security_group_ids = [aws_security_group.catalog.id]
}
```

Trong thiết kế này, network root module là owner của VPC/subnet; catalog root module là owner của security group và EC2 instance riêng. Catalog đọc output nhưng không khai báo lại VPC/subnet. Pipeline triển khai network trước khi catalog cần subnet mới. Nếu thay đổi network làm subnet ID đổi, plan catalog sẽ phản ánh giá trị mới và nhóm ứng dụng review tác động trước khi apply.

## 16. Thực hành tốt khi cộng tác nhiều nhóm

Để tránh nhiều root module cùng tác động một tài nguyên, hãy thống nhất một owner cho mỗi resource và ghi rõ backend key/workspace tương ứng. Tách state theo ranh giới trách nhiệm; không dùng chung state giữa các root configuration độc lập. Công bố output có hợp đồng rõ ràng, chỉ truyền dữ liệu consumer cần và bảo vệ quyền đọc state.

State locking bảo vệ một state, không phải một tài nguyên trên toàn tổ chức. Dùng CI/CD để tuần tự hóa thao tác trên cùng state và điều phối producer/consumer giữa các state. Khi chuyển ownership, dừng pipeline, backup, chuyển mapping có kiểm soát, xác minh state nguồn/đích và chỉ mở lại apply sau khi plan của cả hai phía đều đúng.

Mô hình cộng tác tốt giúp mỗi nhóm triển khai độc lập trong ranh giới được xác định, đồng thời chia sẻ thông tin hạ tầng qua giao diện rõ ràng. Khi quyền sở hữu, state, backend và thứ tự pipeline được quản lý nhất quán, nhóm giảm được xung đột, tránh ghi đè ngoài ý muốn và giữ dependency giữa các phần hạ tầng dễ hiểu.
