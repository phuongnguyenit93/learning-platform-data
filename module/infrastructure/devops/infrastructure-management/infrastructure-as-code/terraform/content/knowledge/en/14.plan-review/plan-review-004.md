# Nhận diện thay đổi ngoài dự kiến do provider, giá trị mặc định hoặc biểu thức

Khi chạy `terraform plan`, đôi khi Terraform đề xuất thay đổi dù người viết chỉ sửa một dòng nhỏ, không sửa gì trong resource, hoặc nghĩ rằng cấu hình đang giữ nguyên. Những khác biệt này có thể đến từ phiên bản và schema của provider, giá trị mặc định được áp dụng khi bỏ trống input, biểu thức tính toán từ dữ liệu khác, hoặc trạng thái thực tế đã thay đổi bên ngoài Terraform.

Để duyệt plan an toàn, cần truy ngược mỗi thay đổi về nguồn tạo ra nó. Không nên vội apply, thêm `ignore_changes` hoặc ép replacement chỉ vì plan có diff. Bài học này trình bày các nguồn thay đổi thường gặp, cách phân biệt chúng và một quy trình điều tra để xác định hành động cần thiết.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao plan có thể thay đổi dù resource block gần như không đổi.
- Nhận diện ảnh hưởng của provider version, provider schema, provider defaults và API normalization.
- Phân biệt input variable default, optional object attribute default và giá trị mặc định của provider hoặc dịch vụ đích.
- Truy vết biểu thức qua input variables, locals, functions, data sources, `count` và `for_each`.
- Phân biệt thay đổi do cấu hình, thay đổi do provider và drift từ hạ tầng thực tế.
- Đọc các thuộc tính `known after apply`, `forces replacement` và hành động thay thế trong plan.
- Dùng Terraform CLI để kiểm tra biểu thức, provider và plan đã lưu.
- Đề xuất cách xử lý có kiểm soát trước khi chấp thuận thay đổi.

## 2. Plan đang so sánh những gì?

Terraform tạo plan bằng cách kết hợp nhiều nguồn thông tin:

1. **Cấu hình hiện tại:** các file `.tf`, module, input variables, locals và biểu thức.
2. **State hiện tại:** binding giữa resource address và đối tượng Terraform đang theo dõi.
3. **Trạng thái từ provider:** dữ liệu provider đọc từ API của nền tảng và schema mô tả resource.
4. **Giá trị input:** biến từ default, tfvars, biến môi trường và tham số dòng lệnh.
5. **Quy tắc tính toán:** biểu thức, giá trị mặc định, thuộc tính computed và dependency graph.

Plan là kết quả của việc đánh giá các nguồn này tại thời điểm chạy. Vì vậy, diff không nhất thiết có nghĩa ai đó vừa sửa resource block. Provider có thể đọc hoặc chuẩn hóa giá trị khác trước; một input có thể nhận default mới; một data source có thể trả kết quả khác; hoặc trạng thái thật có thể đã drift.

### 2.1. Đọc hành động và thuộc tính riêng biệt

Khi review, tách hai câu hỏi:

- Terraform định làm gì với resource: create, update in-place, replace hay destroy?
- Thuộc tính nào tạo ra hành động đó và giá trị mới đến từ đâu?

Ký hiệu thường gặp:

| Ký hiệu | Hành động | Điều cần điều tra |
|---|---|---|
| `+` | Tạo mới | Vì sao địa chỉ resource mới xuất hiện? |
| `~` | Cập nhật tại chỗ | Thuộc tính nào thay đổi và nguồn giá trị là gì? |
| `-/+` | Hủy rồi tạo lại | Thuộc tính nào buộc replacement? |
| `+/-` | Tạo mới rồi hủy bản cũ | Có thể chạy song song và chuyển traffic an toàn không? |
| `-` | Hủy | Resource không còn trong cấu hình hay bị thay đổi địa chỉ? |
| `<=` | Đọc data source | Dữ liệu truy vấn có thay đổi hoặc chưa biết không? |

Không kết luận chỉ từ số lượng `to add`, `to change`, `to destroy`. Hãy mở từng resource có diff và đọc thuộc tính cũ, mới, chú thích `forces replacement` cùng những giá trị `known after apply`.

## 3. Thay đổi ngoài dự kiến do provider

### 3.1. Nâng phiên bản provider

Provider là plugin diễn giải schema resource và gọi API của nền tảng. Khi nâng phiên bản provider, hành vi đọc, lập kế hoạch hoặc cập nhật resource có thể thay đổi dù file `.tf` không đổi.

Những thay đổi có thể xuất hiện sau khi nâng provider:

- Schema bổ sung, bỏ hoặc thay đổi thuộc tính.
- Một thuộc tính trước đây được xem là computed nay có giá trị mặc định hoặc quy tắc plan khác.
- Quy tắc so sánh giá trị thay đổi do provider sửa cách chuẩn hóa dữ liệu.
- Thuộc tính trước đây cập nhật tại chỗ có thể được đánh dấu cần replacement theo schema mới.
- Provider bắt đầu đọc một giá trị từ API mà phiên bản trước không đưa vào state.
- Bug trong provider được sửa, làm diff cũ biến mất hoặc diff mới xuất hiện.

Ví dụ, một phiên bản provider có thể thay đổi cách xử lý thuộc tính cấu hình của resource. Sau nâng cấp, plan có thể báo một trường cần replacement hoặc cập nhật giá trị mà trước đó không được quản lý.

Không nên giả định nâng provider chỉ là cập nhật bảo mật không ảnh hưởng hành vi. Hãy xem diff của `.terraform.lock.hcl`, changelog của provider và plan tạo ra sau nâng cấp.

### 3.2. Constraint và lock file

Khối `required_providers` xác định nguồn provider và phạm vi phiên bản được chấp nhận:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

Constraint `~> 5.0` cho phép Terraform chọn các phiên bản phù hợp trong nhánh tương ứng. `.terraform.lock.hcl` ghi lại phiên bản provider đã được chọn cùng checksum để những lần init sau dùng lại lựa chọn đó trong điều kiện phù hợp.

Khi chạy `terraform init -upgrade`, Terraform có thể chọn phiên bản provider mới nhất thỏa constraint và cập nhật lock file. Nếu không chủ định nâng provider, tránh chạy `-upgrade` tùy tiện trong pipeline hoặc trước khi review plan.

Quy trình nâng cấp có kiểm soát:

1. Xem constraint hiện tại trong `required_providers`.
2. Xác định phiên bản đang khóa trong `.terraform.lock.hcl`.
3. Đọc release notes và breaking changes của provider trong phạm vi phiên bản dự kiến nâng.
4. Chạy nâng cấp trong branch riêng và review thay đổi lock file.
5. Tạo plan với đúng cấu hình và môi trường thử nghiệm.
6. Giải thích từng diff mới trước khi merge hoặc apply.

### 3.3. Provider defaults và cấu hình cấp provider

Provider có thể áp dụng giá trị mặc định hoặc quy tắc chung cho nhiều resource. Ví dụ, provider có thể cấu hình region mặc định, tags chung, endpoint, retry hoặc hành vi xác thực. Thay đổi cấu hình provider có thể ảnh hưởng nhiều resource cùng lúc.

Ví dụ AWS provider hỗ trợ `default_tags` để thêm tags chung:

```hcl
provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      ManagedBy   = "Terraform"
      Environment = var.environment
    }
  }
}

resource "aws_s3_bucket" "artifacts" {
  bucket = var.artifacts_bucket_name

  tags = {
    Component = "build"
  }
}
```

Khi thay `var.environment` hoặc map `default_tags`, nhiều resource dùng provider này có thể nhận thay đổi tags. Đây là thay đổi bắt nguồn từ cấu hình provider, dù các block resource không thay đổi.

Provider alias cũng cần được kiểm tra. Nếu một module hoặc resource vô tình dùng alias trỏ sang account, project, subscription hoặc region khác, plan có thể đọc một tập tài nguyên khác hoặc đề xuất tạo mới thay vì cập nhật đối tượng dự kiến.

```hcl
provider "aws" {
  alias  = "shared"
  region = "ap-southeast-1"
}

module "network" {
  source = "./modules/network"

  providers = {
    aws = aws.shared
  }
}
```

Khi plan có thay đổi lớn bất ngờ, xác nhận provider configuration và alias thực tế của resource/module trước khi xem xét các thuộc tính riêng lẻ.

### 3.4. API normalization và giá trị do provider đọc lại

Nền tảng đích có thể chuẩn hóa dữ liệu sau khi nhận cấu hình. Ví dụ, API có thể:

- Trả tên hoặc đường dẫn ở dạng chuẩn hóa.
- Sắp xếp hoặc loại bỏ phần tử trùng trong collection.
- Bổ sung metadata hoặc giá trị computed.
- Chuyển giá trị rỗng thành giá trị mặc định.
- Biểu diễn cùng một cấu hình theo dạng khác với HCL đầu vào.

Provider thường cần xử lý các khác biệt này để tránh plan lặp vô hạn. Nếu cách so sánh của provider hoặc API thay đổi sau một lần nâng cấp, plan có thể hiển thị diff mà cấu hình không đổi.

Khi nghi ngờ normalization, so sánh giá trị trong plan với thuộc tính mà provider đọc từ API, kiểm tra tài liệu resource và changelog. Không tự sửa cấu hình để bắt chước một chuỗi được API trả về nếu đó chỉ là cách biểu diễn chuẩn hóa.

### 3.5. Thuộc tính computed và `known after apply`

Một số thuộc tính do provider hoặc nền tảng tạo ra, người dùng không thể biết trước khi resource được tạo hoặc cập nhật. Plan có thể hiển thị:

```text
~ resource "example_service" "api" {
      name       = "orders-api"
    ~ endpoint   = "https://old.example.net" -> (known after apply)
      id         = "service-123"
  }
```

`known after apply` không tự nó chứng minh có lỗi. Nó cho biết Terraform chưa thể xác định giá trị cuối cùng ở giai đoạn plan. Tuy nhiên, cần xem tại sao thuộc tính trở thành unknown: resource bị replacement, đầu vào phụ thuộc resource khác, data source bị trì hoãn, hay provider thay đổi cách tính giá trị.

Nếu thuộc tính computed được dùng làm đầu vào cho resource khác, các resource phụ thuộc cũng có thể xuất hiện giá trị chưa biết hoặc diff dây chuyền. Hãy truy ngược dependency graph để tìm thay đổi gốc.

## 4. Thay đổi do giá trị mặc định

### 4.1. Default của input variable

Input variable có thể có `default`. Khi người gọi không cung cấp giá trị, Terraform sử dụng default được khai báo:

```hcl
variable "instance_type" {
  type        = string
  description = "Loại máy ảo ứng dụng"
  default     = "t3.small"
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

Nếu trước đây biến được cung cấp từ `terraform.tfvars` nhưng file đó bị đổi tên, bị bỏ khỏi pipeline hoặc không còn được truyền bằng `-var-file`, Terraform có thể dùng default. Plan khi đó cho thấy instance type đổi dù resource block không thay đổi.

Khi giá trị input khác dự kiến, kiểm tra toàn bộ nguồn cấp biến: default, `TF_VAR_`, `terraform.tfvars`, `*.auto.tfvars`, `-var-file` và `-var`. Nguồn có độ ưu tiên cao hơn có thể ghi đè giá trị ở nguồn trước.

### 4.2. Default của thuộc tính object tùy chọn

Terraform hỗ trợ thuộc tính object tùy chọn trong type constraint. Có thể khai báo giá trị mặc định ngay tại thuộc tính `optional` để đảm bảo object có hình dạng nhất quán khi người dùng bỏ qua trường đó:

```hcl
variable "application" {
  type = object({
    name          = string
    instance_type = optional(string, "t3.small")
    monitoring    = optional(bool, true)
  })
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.application.instance_type
}
```

Khi người gọi không truyền `instance_type`, Terraform áp dụng giá trị mặc định trong khai báo kiểu. Nếu nhóm thay default từ `t3.small` sang `t3.medium`, mọi cấu hình không override thuộc tính đó có thể tạo diff.

Các default của thuộc tính object tùy chọn được hỗ trợ trong các phiên bản Terraform hiện đại; cần đảm bảo `required_version` của module phù hợp với cú pháp đang dùng.

### 4.3. Default của provider hoặc dịch vụ đích

Có những thuộc tính resource không được khai báo trong HCL vì provider hoặc API cung cấp mặc định. Giá trị cuối cùng có thể phụ thuộc phiên bản provider, cấu hình provider hoặc mặc định của dịch vụ.

Ví dụ tổng quát:

```hcl
resource "example_database" "main" {
  name = "orders"
  # retention_days không được khai báo
}
```

Nếu provider trước đây để API tự chọn `retention_days`, nhưng phiên bản mới bắt đầu đặt một giá trị cụ thể hoặc đọc lại giá trị khác, plan có thể thay đổi. Với thuộc tính quan trọng về bảo mật, chi phí hoặc lưu trữ, nên cân nhắc khai báo giá trị tường minh thay vì phụ thuộc vào default ngầm.

### 4.4. Phân biệt bỏ trống, `null` và giá trị cụ thể

Trong Terraform, `null` biểu thị không có giá trị cho một argument hoặc thuộc tính tùy chọn; trong nhiều trường hợp Terraform xem nó như việc bỏ qua argument để provider hoặc API áp dụng default. Nhưng hành vi cụ thể còn phụ thuộc schema của provider và quy tắc của resource.

```hcl
variable "retention_days" {
  type     = number
  default  = null
  nullable = true
}

resource "example_database" "main" {
  name           = "orders"
  retention_days = var.retention_days
}
```

Không đồng nhất `null`, chuỗi rỗng `""`, số `0` và giá trị không được cung cấp. Chúng có thể mang ý nghĩa khác nhau trong biểu thức và schema provider. Khi default không như dự kiến, kiểm tra cả nguồn input lẫn cách `null` được truyền qua module.

### 4.5. Thay đổi default có thể ảnh hưởng nhiều môi trường

Một default thay đổi có thể tác động đến tất cả root module không truyền giá trị override. Trước khi sửa default của module dùng chung, tìm các nơi gọi module và xác định môi trường nào đang dựa vào giá trị đó.

Với các tham số quan trọng, có thể yêu cầu caller cung cấp tường minh bằng cách bỏ default, hoặc dùng validation để giới hạn giá trị được chấp nhận. Cách này giúp hành vi môi trường rõ ràng hơn và tránh một thay đổi default âm thầm làm thay đổi nhiều stack.

## 5. Thay đổi do biểu thức và dữ liệu đầu vào

### 5.1. Local values và biểu thức dẫn xuất

Resource có thể nhận giá trị thông qua local thay vì viết trực tiếp input variable. Khi input hoặc công thức thay đổi, nhiều resource sử dụng local đó có thể cùng thay đổi:

```hcl
variable "project" {
  type = string
}

variable "environment" {
  type = string
}

locals {
  normalized_project = lower(replace(trimspace(var.project), " ", "-"))
  name_prefix        = "${local.normalized_project}-${var.environment}"
}

resource "example_service" "api" {
  name = "${local.name_prefix}-api"
}
```

Nếu `project` hoặc `environment` thay đổi, tên resource có thể thay đổi. Nếu tên là thuộc tính buộc replacement hoặc phải duy nhất, plan có thể đề xuất tạo lại resource.

Khi thấy diff ở nhiều resource, tìm local hoặc biểu thức chung được các resource tham chiếu. Một thay đổi ở một input có thể lan truyền qua nhiều tầng local và module.

### 5.2. Hàm kết hợp map và thứ tự ưu tiên

Các hàm như `merge`, `coalesce`, `lookup` hoặc conditional expression có thể chọn giá trị khác khi input thay đổi. Với `merge`, map xuất hiện sau ghi đè key trùng ở map trước:

```hcl
locals {
  base_tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
  }

  resource_tags = merge(
    local.base_tags,
    var.team_tags,
    { Component = "api" }
  )
}
```

Nếu `var.team_tags` có key `Environment`, nó có thể ghi đè giá trị trong `base_tags`. Khi một key đổi nguồn, plan có thể cho thấy tags thay đổi trên nhiều resource.

Khi điều tra, đọc biểu thức theo đúng thứ tự đối số và xác định input nào cung cấp giá trị cuối cùng. Không chỉ nhìn local cuối cùng mà bỏ qua map hoặc biến đầu vào phía trước.

### 5.3. Conditional, `coalesce` và `null`

Biểu thức điều kiện có thể chọn một nhánh khác khi boolean thay đổi. `coalesce` chọn giá trị đầu tiên không phải null hoặc chuỗi rỗng theo quy tắc của hàm. Một thay đổi nhỏ trong input có thể làm nhiều thuộc tính chuyển sang giá trị thay thế:

```hcl
locals {
  selected_instance_type = coalesce(
    var.instance_type_override,
    var.environment == "prod" ? "t3.large" : "t3.small"
  )
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = local.selected_instance_type
}
```

Khi output của biểu thức thay đổi, kiểm tra giá trị của từng input và nhánh điều kiện được chọn. `terraform console` hữu ích để tính thử biểu thức với ngữ cảnh cấu hình hiện tại.

### 5.4. `count` và `for_each`

Biểu thức cung cấp `count` hoặc `for_each` có thể làm xuất hiện hoặc biến mất instance resource. Ví dụ:

```hcl
variable "enable_monitoring" {
  type    = bool
  default = false
}

resource "example_monitoring" "app" {
  count = var.enable_monitoring ? 1 : 0

  name = "application-monitoring"
}
```

Khi biến đổi từ `false` sang `true`, Terraform tạo instance; khi đổi ngược lại, Terraform đề xuất hủy instance. Tương tự, thay đổi key của map dùng cho `for_each` có thể làm resource address thay đổi.

Ưu tiên key ổn định, có ý nghĩa và được kiểm soát từ input. Không tạo key dựa trên giá trị computed chỉ biết sau apply nếu Terraform cần xác định instance ngay ở giai đoạn plan.

### 5.5. Data source và dữ liệu thay đổi theo thời gian

Data source truy vấn dữ liệu từ provider. Kết quả có thể đổi khi nền tảng thay đổi, khi bộ lọc trả đối tượng khác hoặc khi provider đọc một giá trị mới.

```hcl
data "aws_ami" "base" {
  most_recent = true

  owners = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-*-x86_64"]
  }
}

resource "aws_instance" "app" {
  ami           = data.aws_ami.base.id
  instance_type = var.instance_type
}
```

Vì truy vấn chọn AMI mới nhất, kết quả có thể đổi khi có image mới phù hợp bộ lọc. Nếu AMI ID buộc replacement, một plan mới có thể đề xuất tạo lại instance dù file resource không đổi.

Để giảm thay đổi ngoài dự kiến, cân nhắc ghim AMI ID hoặc dùng tiêu chí lọc có kiểm soát và một quy trình cập nhật image riêng. Chỉ chọn `most_recent` khi nhóm chủ động muốn tự động nhận image mới.

### 5.6. Biểu thức phụ thuộc thời gian hoặc dữ liệu ngoài

Các hàm tạo giá trị theo thời điểm như `timestamp()` hoặc `uuid()` có thể tạo giá trị khác giữa các lần đánh giá. Nếu đưa trực tiếp kết quả vào thuộc tính cần ổn định của resource, plan có thể liên tục báo thay đổi.

```hcl
# Không nên dùng timestamp trực tiếp làm tên ổn định
resource "example_object" "report" {
  name = "report-${timestamp()}"
}
```

Với giá trị cần lưu ổn định, hãy xác định rõ sự kiện nào được phép làm nó thay đổi và lưu giá trị đó theo một cơ chế có chủ đích. Không dùng hàm thời gian hoặc UUID chỉ để tạo khác biệt ở mỗi lần plan.

Các hàm đọc file hoặc tập tin như `file`, `fileset` cũng có thể tạo kết quả khác khi nội dung hoặc danh sách file trong repository thay đổi. Khi plan thay đổi, kiểm tra cả dữ liệu nguồn bên ngoài biểu thức.

## 6. Phân biệt thay đổi cấu hình với drift

Drift là khác biệt giữa trạng thái hạ tầng thực tế và trạng thái Terraform mong muốn hoặc đang ghi nhận. Drift có thể do người vận hành thay đổi trực tiếp trên cloud console, một hệ thống tự động khác cập nhật resource, hoặc một quy trình ngoài Terraform tác động lên đối tượng.

Các dấu hiệu thường gặp:

- Resource trong plan thay đổi dù cấu hình và input không đổi.
- Provider đọc giá trị thực tế khác state.
- Một tag, policy, kích thước hoặc thuộc tính đã bị sửa ngoài Terraform.
- Data source trả giá trị mới do tài nguyên dùng chung thay đổi.

Phân biệt ba nguồn bằng cách so sánh:

| Nguồn thay đổi | Dấu hiệu | Cách kiểm tra |
|---|---|---|
| Cấu hình/input | Giá trị mới truy ngược được về `.tf`, tfvars, biến môi trường hoặc CLI | So sánh diff code và nguồn cấp biến |
| Provider/schema/default | Diff xuất hiện sau đổi provider hoặc cấu hình provider | Kiểm tra lock file, provider config và release notes |
| Drift/API | Cấu hình không đổi nhưng giá trị provider đọc từ xa khác state | Xem refresh-only plan và kiểm tra nền tảng |
| Data source | Giá trị được truy vấn thay đổi | Kiểm tra filter, ID, thứ tự và dữ liệu nguồn |

### 6.1. Dùng refresh-only để quan sát drift

`terraform plan -refresh-only` tạo kế hoạch cập nhật state theo trạng thái thực tế mà không đề xuất sửa hạ tầng để khớp cấu hình:

```bash
terraform plan -refresh-only
```

Chế độ này giúp quan sát những khác biệt provider phát hiện khi đọc API. Nếu cần ghi nhận trạng thái mới vào state, review kỹ rồi mới chạy `terraform apply -refresh-only`.

Refresh-only không phải cách tự sửa drift. Sau khi ghi nhận trạng thái thực tế, plan thông thường có thể tiếp tục đề xuất đưa resource về cấu hình, tùy thuộc chính sách mong muốn.

### 6.2. Không che drift bằng `ignore_changes` vội vàng

`ignore_changes` có thể hữu ích khi một hệ thống khác được giao quản lý một số thuộc tính. Nhưng dùng nó chỉ để làm plan hết diff có thể che giấu drift thật hoặc làm mất kiểm soát cấu hình.

Trước khi ignore một thuộc tính, xác định:

- Hệ thống hoặc nhóm nào đang sở hữu thuộc tính đó?
- Thay đổi ngoài Terraform có phải hành vi được chấp nhận không?
- Thuộc tính có ảnh hưởng bảo mật, chi phí hoặc độ tin cậy không?
- Có cách đồng bộ ownership hoặc sửa cấu hình nguồn tốt hơn không?

Chỉ ignore thuộc tính có chủ sở hữu rõ ràng và được ghi nhận trong tài liệu module.

## 7. Quy trình truy vết một thay đổi ngoài dự kiến

### Bước 1: Xác nhận đúng môi trường

Kiểm tra thư mục root module, workspace, backend, tài khoản, subscription/project, region và provider alias. Một plan chạy nhầm môi trường có thể hiển thị rất nhiều resource mới hoặc bị thay đổi.

### Bước 2: Xác định resource và hành động

Đọc địa chỉ resource, hành động dự kiến, thuộc tính thay đổi và chú thích `forces replacement`. Ghi lại giá trị cũ, giá trị mới và các giá trị `known after apply` liên quan.

### Bước 3: Truy ngược giá trị mới

Với thuộc tính thay đổi, lần theo chuỗi:

`resource argument → local/module input → variable hoặc data source → tfvars/environment/CLI/provider`

Xác định biểu thức hoặc nguồn dữ liệu cuối cùng tạo ra giá trị mới. Nếu thuộc tính dùng default, xác định default nằm ở variable, optional object attribute, provider hay dịch vụ đích.

### Bước 4: Kiểm tra provider và lock file

So sánh phiên bản provider hiện tại với phiên bản trước đó, kiểm tra thay đổi trong `.terraform.lock.hcl`, constraint và provider configuration. Nếu thay đổi bắt đầu sau nâng cấp, đọc release notes và kiểm tra schema resource liên quan.

### Bước 5: Phân biệt drift và dữ liệu truy vấn

Nếu code và input không đổi, xem xét refresh-only plan hoặc kiểm tra data source. Xác định API trả giá trị mới do thay đổi ngoài Terraform, do provider normalization hay do bộ lọc truy vấn chọn đối tượng khác.

### Bước 6: Đánh giá tác động

Kiểm tra replacement, downtime, dữ liệu, quota, địa chỉ IP/DNS, tags, policy, quyền truy cập và các resource phụ thuộc. Nếu chưa giải thích được diff, chưa nên chấp thuận apply.

### Bước 7: Chọn cách xử lý có chủ đích

Có thể cần khai báo giá trị tường minh, sửa input, ổn định biểu thức, ghim provider, cập nhật data source filter, chấp nhận drift, chuyển ownership hoặc xử lý bug provider. Chọn phương án dựa trên nguồn gốc thực tế của diff.

## 8. Công cụ hỗ trợ điều tra

### 8.1. Xem biểu thức bằng `terraform console`

`terraform console` cho phép đánh giá biểu thức trong ngữ cảnh cấu hình đã khởi tạo:

```bash
terraform console
```

Có thể thử các biểu thức như:

```hcl
local.name_prefix
merge(local.base_tags, var.extra_tags)
var.environment == "prod" ? "large" : "small"
data.aws_ami.base.id
```

Console hữu ích để xác nhận giá trị local, conditional, merge hoặc data source mà cấu hình hiện tại đang sử dụng. Không in giá trị nhạy cảm ra terminal hoặc log dùng chung.

### 8.2. Xem provider được yêu cầu

```bash
terraform providers
```

Lệnh này hiển thị provider được yêu cầu bởi cấu hình và module. Dùng nó để kiểm tra module nào đưa provider vào dependency graph khi cấu hình phức tạp.

Có thể xem schema provider đã cài đặt dưới dạng JSON:

```bash
terraform providers schema -json
```

Schema JSON giúp tra cứu thuộc tính, kiểu dữ liệu và metadata mà provider công bố. Kết quả có thể rất lớn; lọc theo provider và resource type cần điều tra. Schema không thay thế release notes và không tự giải thích mọi hành vi lập kế hoạch của provider.

### 8.3. Lưu plan và xem chi tiết

Tạo plan có lưu:

```bash
terraform plan -out=review.tfplan
terraform show review.tfplan
```

Có thể xuất dạng JSON để công cụ khác phân tích:

```bash
terraform show -json review.tfplan
```

Plan file và JSON có thể chứa giá trị nhạy cảm, kể cả khi CLI thường che chúng. Bảo vệ file, giới hạn quyền truy cập và không đưa dữ liệu này vào log công khai hoặc repository.

### 8.4. Dùng `-target` và `-refresh=false` rất thận trọng

`-target` chỉ lập kế hoạch cho một phần đồ thị phụ thuộc và các dependency liên quan. Nó không phải cách chuẩn để làm biến mất diff khó hiểu; plan có target có thể bỏ sót thay đổi ở phần còn lại của cấu hình.

`-refresh=false` bỏ qua bước refresh state từ provider. Tùy chọn này có thể hữu ích trong một số tình huống đặc biệt, nhưng làm giảm thông tin về trạng thái thực tế và không phù hợp để điều tra drift.

Chỉ dùng các tùy chọn này khi có lý do kỹ thuật rõ ràng, hiểu giới hạn và sau đó tạo một plan đầy đủ trước khi apply.

## 9. Ví dụ tổng hợp

### 9.1. Provider default làm thay đổi nhiều resource

Giả sử nhiều resource dùng cùng AWS provider có `default_tags`. Khi nhóm đổi tag `Environment` từ `staging` sang `production`, plan có thể hiển thị tags thay đổi trên hàng loạt resource.

Điều tra:

1. Xác nhận các resource đều dùng cùng provider alias.
2. Kiểm tra block `default_tags` và giá trị `var.environment`.
3. Xác định có resource nào override tag cùng key không.
4. Xác nhận việc đổi tag là chủ đích và đúng môi trường.
5. Review ảnh hưởng đến policy, billing và hệ thống inventory sử dụng tags.

Không cần sửa từng resource nếu nguồn thay đổi là provider default và thay đổi chung đó đã được phê duyệt.

### 9.2. Biến không còn được truyền nên default được dùng

Giả sử biến `instance_type` trước đây được cấp bằng `staging.tfvars`, nhưng pipeline đổi tên file thành `stage.tfvars` mà lệnh vẫn truyền tên cũ hoặc bỏ hẳn `-var-file`. Terraform có thể dùng default trong `variables.tf`.

Điều tra:

1. Kiểm tra lệnh plan và `-var-file` thực tế.
2. Kiểm tra các file tự động nạp trong root module.
3. Kiểm tra `TF_VAR_instance_type` và các tham số `-var`.
4. Đối chiếu giá trị cuối với default trong variable declaration.
5. Sửa pipeline hoặc file input rồi tạo plan mới.

Đừng thay đổi resource argument để bù cho một file biến bị bỏ sót; hãy sửa đúng nguồn input.

### 9.3. Data source chọn AMI mới

Một data source tìm AMI mới nhất có thể trả ID khác sau khi image mới được phát hành. Resource instance dùng ID đó có thể bị replacement.

Điều tra:

1. Xem data source filter và điều kiện `most_recent`.
2. So sánh AMI ID cũ và mới cùng metadata của image.
3. Xác nhận image mới tương thích với ứng dụng.
4. Kiểm tra thuộc tính AMI có buộc replacement không.
5. Quyết định ghim ID hoặc chấp nhận cập nhật image theo quy trình release.

Đây là thay đổi từ dữ liệu được truy vấn, không nhất thiết là drift của instance hiện tại.

### 9.4. Biểu thức `for_each` đổi key

Giả sử map đầu vào đổi key từ `api` sang `backend`. Terraform nhìn thấy địa chỉ instance thay đổi từ `example_service.app["api"]` sang `example_service.app["backend"]`. Plan có thể đề xuất hủy địa chỉ cũ và tạo địa chỉ mới dù các thuộc tính cấu hình khác giống nhau.

Điều tra xem đây là đổi định danh thực sự hay chỉ là refactor key. Nếu cùng một đối tượng cần giữ nguyên, cân nhắc `moved` block hoặc thao tác di chuyển state phù hợp. Nếu key mới đại diện một đối tượng mới, review create/destroy như thay đổi lifecycle thật.

## 10. Cách giảm thay đổi ngoài dự kiến

- Ghim và review phiên bản provider; chỉ nâng cấp trong thay đổi riêng có plan được kiểm tra.
- Quản lý `.terraform.lock.hcl` trong repository theo chính sách dự án.
- Khai báo tường minh các giá trị quan trọng về bảo mật, chi phí, retention và khả năng tương thích.
- Dùng validation cho input variables để giới hạn giá trị được chấp nhận.
- Tài liệu hóa default của module và ảnh hưởng khi thay đổi default.
- Duy trì key ổn định cho `for_each` và tránh dùng giá trị biến động cho thuộc tính định danh.
- Kiểm soát bộ lọc data source và ghim định danh khi cần kết quả ổn định.
- Kiểm tra provider alias, account, project, subscription và region.
- Chỉ dùng `ignore_changes` khi có chủ sở hữu bên ngoài được xác định.
- Tạo plan mới sau khi thay đổi cấu hình, input, provider hoặc state.

## 11. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Cho rằng resource block không đổi thì plan phải rỗng | Bỏ qua provider, state, defaults và data sources | Truy vết toàn bộ nguồn tạo giá trị |
| Chạy `init -upgrade` ngoài kế hoạch | Provider version hoặc schema thay đổi hàng loạt | Nâng provider có chủ đích và review lock file |
| Không kiểm tra provider alias | Plan có thể nhắm sai account hoặc region | Xác nhận provider mapping của resource và module |
| Dựa vào default cho thuộc tính quan trọng | Thay đổi default có thể tác động nhiều môi trường | Truyền giá trị tường minh và quản lý default có phiên bản |
| Nhầm `null` với chuỗi rỗng hoặc số 0 | Biểu thức và provider xử lý khác nhau | Xác định rõ semantics của từng input |
| Dùng data source chọn đối tượng mới nhất mà không review | Kết quả truy vấn có thể đổi và gây replacement | Ghim ID hoặc kiểm soát filter và lịch cập nhật |
| Dùng `timestamp()` trong thuộc tính ổn định | Plan có thể tạo diff lặp lại | Dùng giá trị ổn định hoặc cơ chế trigger có chủ đích |
| Dùng `ignore_changes` để làm plan sạch | Che drift và lỗi cấu hình | Xác định ownership rồi mới ignore thuộc tính cụ thể |
| Dùng `-target` để bỏ qua diff | Có thể bỏ sót thay đổi cần thiết | Điều tra nguyên nhân và review plan đầy đủ |
| Apply khi chưa hiểu `known after apply` | Giá trị cuối có thể khác dự kiến | Truy vết dependency và đánh giá tác động trước apply |

## 12. Quy trình review trước khi chấp thuận

1. Xác nhận đúng root module, backend, workspace, tài khoản và region.
2. Kiểm tra provider version, provider alias và lock file.
3. Xem tổng số hành động và xác định mọi resource có diff.
4. Đọc thuộc tính thay đổi, giá trị cũ/mới và dấu `forces replacement`.
5. Truy ngược giá trị mới về input, default, local, function, data source hoặc provider.
6. Kiểm tra drift bằng refresh-only khi cấu hình không giải thích được diff.
7. Đánh giá tác động đến dữ liệu, bảo mật, chi phí, downtime và dependency.
8. Chọn cách sửa ở đúng nguồn tạo thay đổi.
9. Tạo plan mới, lưu artifact và review lại toàn bộ thay đổi.
10. Chỉ apply plan đã được chấp thuận và còn hợp lệ.

## 13. Checklist nhận diện thay đổi ngoài dự kiến

- [ ] Đã xác nhận đúng backend, workspace, account/project và region.
- [ ] Đã kiểm tra provider version và `.terraform.lock.hcl`.
- [ ] Đã kiểm tra provider alias và cấu hình mặc định cấp provider.
- [ ] Đã truy vết giá trị input qua default, tfvars, `TF_VAR_`, `-var-file` và `-var`.
- [ ] Đã phân biệt giá trị bị bỏ trống, `null`, chuỗi rỗng và giá trị cụ thể.
- [ ] Đã kiểm tra local values, conditional, `merge`, `coalesce` và biểu thức dẫn xuất.
- [ ] Đã kiểm tra `count`, `for_each` và key của resource address.
- [ ] Đã kiểm tra filter và kết quả data source.
- [ ] Đã phân biệt diff do cấu hình, provider, default, data source và drift.
- [ ] Đã đọc `known after apply` và `forces replacement` trong plan.
- [ ] Đã đánh giá tác động của replacement, downtime và dữ liệu.
- [ ] Không dùng `ignore_changes`, `-target` hoặc `-refresh=false` chỉ để che diff.
- [ ] Đã tạo lại và review plan sau khi sửa nguồn gốc thay đổi.

## 14. Câu hỏi tự đánh giá

1. Vì sao plan có thể thay đổi dù resource block không được sửa?
2. Provider version và `.terraform.lock.hcl` ảnh hưởng plan như thế nào?
3. `default_tags` hoặc provider alias có thể tạo thay đổi trên nhiều resource ra sao?
4. Điều gì xảy ra nếu một file tfvars không còn được truyền và variable default được sử dụng?
5. `null`, chuỗi rỗng và giá trị không được cung cấp có luôn tương đương không?
6. Vì sao một data source tìm AMI mới nhất có thể làm instance bị replacement?
7. Làm thế nào để phân biệt thay đổi do cấu hình với drift?
8. `known after apply` cho biết điều gì và cần điều tra những nguyên nhân nào?
9. Vì sao `ignore_changes` không phải giải pháp mặc định cho diff ngoài dự kiến?
10. Những bước nào cần hoàn tất trước khi chấp thuận plan có replacement?

Người học sẵn sàng review plan khi có thể xác định nguồn gốc của một diff, giải thích tác động của provider, default và biểu thức, phân biệt chúng với drift, và chọn cách xử lý tại đúng nguồn tạo thay đổi.
