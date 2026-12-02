# Sử dụng count để tạo nhiều instance của resource hoặc module

Terraform có thể tạo nhiều instance từ cùng một khai báo bằng meta-argument `count`. Thay vì viết lặp nhiều resource block hoặc module block, người dùng đặt số lượng cần tạo và dùng `count.index` để phân biệt từng instance. Cách này hữu ích khi một thành phần hạ tầng có nhiều máy chủ hoặc khi cần gọi cùng một module nhiều lần với tham số khác nhau.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, `count` hỗ trợ cấu hình động và giúp mã nguồn ngắn gọn hơn. Tuy nhiên, mỗi instance vẫn có địa chỉ riêng trong state. Hiểu cách đánh chỉ số, tham chiếu kết quả và tác động khi thay đổi số lượng là điều cần thiết để tránh thay thế hoặc xóa tài nguyên ngoài dự kiến.

## 1. count là gì?

`count` là meta-argument nhận một số nguyên không âm và yêu cầu Terraform tạo số instance tương ứng từ một resource block hoặc module block.

Ví dụ đơn giản:

```hcl
resource "aws_instance" "web" {
  count         = 3
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

Terraform tạo ba instance từ cùng một khai báo. Địa chỉ của chúng lần lượt là:

- `aws_instance.web[0]`
- `aws_instance.web[1]`
- `aws_instance.web[2]`

Chỉ số bắt đầu từ `0`. Vì vậy, khi `count = 3`, các chỉ số hợp lệ là `0`, `1` và `2`. `count` không tạo một tài nguyên duy nhất có số lượng bên trong; nó tạo nhiều instance được Terraform quản lý riêng biệt dưới cùng một địa chỉ cơ sở.

`count` thường được dùng cho hai trường hợp:

- Tạo một số lượng resource cùng loại, có cấu trúc gần giống nhau.
- Gọi cùng một module nhiều lần, mỗi lần truyền một giá trị khác nhau dựa trên chỉ số.

## 2. Dùng count.index để cấu hình từng instance

Trong block có khai báo `count`, Terraform cung cấp đối tượng `count` với thuộc tính `count.index`. Thuộc tính này là chỉ số của instance đang được đánh giá.

Ví dụ, tạo nhiều máy chủ và đặt tên theo danh sách đầu vào:

```hcl
variable "instance_names" {
  type        = list(string)
  description = "Names assigned to the application instances"
  default     = ["web-a", "web-b", "web-c"]
}

variable "ami_id" {
  type        = string
  description = "Approved AMI ID used by the instances"
}

variable "instance_type" {
  type        = string
  description = "EC2 instance type"
  default     = "t3.micro"
}

resource "aws_instance" "app" {
  count         = length(var.instance_names)
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name = var.instance_names[count.index]
  }
}
```

Trong ví dụ:

- `length(var.instance_names)` tính số phần tử của danh sách tên.
- `count` tạo một instance cho mỗi phần tử.
- `count.index` lần lượt nhận các giá trị từ `0` đến `length(var.instance_names) - 1`.
- `var.instance_names[count.index]` lấy tên tương ứng cho từng instance.

Khi danh sách có ba phần tử, Terraform tạo ba máy chủ với tên `web-a`, `web-b` và `web-c`. Nếu danh sách có năm phần tử, số instance được tạo sẽ là năm mà không cần thêm resource block.

`count.index` chỉ có ý nghĩa trong block có meta-argument `count`. Không thể dùng nó như một biến toàn cục ở một resource hoặc module block không khai báo `count`.

## 3. count phải xác định được trong giai đoạn plan

Terraform cần biết số instance cần quản lý khi xây dựng kế hoạch. Vì vậy, giá trị của `count` phải được xác định trước khi Terraform thực hiện các thao tác tạo hoặc thay đổi tài nguyên từ xa.

Các biểu thức dựa trên input variable, local value hoặc phép tính tĩnh thường phù hợp:

```hcl
variable "worker_count" {
  type        = number
  description = "Number of worker instances"
  default     = 2

  validation {
    condition     = var.worker_count >= 0 && floor(var.worker_count) == var.worker_count
    error_message = "worker_count must be a non-negative whole number."
  }
}

locals {
  desired_worker_count = var.worker_count
}

resource "aws_instance" "worker" {
  count         = local.desired_worker_count
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

Terraform biết số worker từ input variable trước khi thực hiện thao tác trên AWS. Validation yêu cầu số lượng là số nguyên và không âm; dự án có thể bổ sung giới hạn trên để kiểm soát chi phí hoặc hạn mức tài nguyên.

Các biến `ami_id` và `instance_type` được dùng trong resource bên dưới; có thể khai báo chúng như sau:

```hcl
variable "ami_id" {
  type        = string
  description = "Approved AMI ID"
}

variable "instance_type" {
  type        = string
  description = "EC2 instance type"
  default     = "t3.micro"
}
```

Ngược lại, một biểu thức count phụ thuộc vào giá trị chỉ được provider trả về sau khi tạo tài nguyên có thể chưa xác định được trong plan:

```hcl
# Ví dụ không phù hợp nếu số subnet chỉ biết sau khi apply
resource "aws_instance" "app" {
  count = length(aws_subnet.generated[*].id)

  # ...
}
```

Nếu Terraform chưa biết số phần tử của biểu thức trong lúc lập kế hoạch, nó có thể báo lỗi rằng giá trị `count` phụ thuộc vào các thuộc tính chưa biết. Hãy xác định số lượng bằng input variable hoặc dữ liệu đã có thể tính toán trong plan.

`count` phải là số nguyên không âm. Giá trị âm hoặc giá trị không thể chuyển thành số nguyên hợp lệ sẽ khiến cấu hình không hợp lệ. Nếu số lượng đến từ người dùng, nên đặt validation để giới hạn miền giá trị.

## 4. Dùng count để bật hoặc tắt một resource

Một mẫu phổ biến là dùng biểu thức điều kiện để tạo một hoặc không tạo instance:

```hcl
variable "ami_id" {
  type        = string
  description = "Approved AMI ID"
}

variable "enable_monitoring" {
  type        = bool
  description = "Whether the monitoring instance should exist"
  default     = false
}

resource "aws_instance" "monitoring" {
  count         = var.enable_monitoring ? 1 : 0
  ami           = var.ami_id
  instance_type = "t3.micro"

  tags = {
    Name = "monitoring"
  }
}
```

Biểu thức điều kiện `var.enable_monitoring ? 1 : 0` có nghĩa:

- Nếu `enable_monitoring` là `true`, Terraform quản lý một instance tại `aws_instance.monitoring[0]`.
- Nếu `enable_monitoring` là `false`, Terraform quản lý không có instance nào tại địa chỉ đó.

Khi một resource đã tồn tại trong state và cấu hình đổi từ `count = 1` sang `count = 0`, plan sẽ đề xuất xóa instance do cấu hình không còn yêu cầu nó. Vì vậy, bật/tắt bằng count là một thay đổi vòng đời thật sự, không đơn thuần ẩn resource khỏi giao diện.

Nếu cần lấy public IP của resource tùy chọn, có thể trả về danh sách rỗng hoặc một phần tử:

```hcl
output "monitoring_public_ips" {
  description = "Public IP addresses of monitoring instances"
  value       = aws_instance.monitoring[*].public_ip
}
```

Khi `count = 0`, output trên là danh sách rỗng. Khi `count = 1`, danh sách có một phần tử. Dùng splat expression như `resource_type.name[*].attribute` giúp tham chiếu tất cả instance mà không truy cập một chỉ số có thể không tồn tại.

## 5. Địa chỉ resource có count và cách tham chiếu kết quả

Khi resource có `count`, địa chỉ của nó là một tập hợp các instance được đánh chỉ số. Vì vậy, cách tham chiếu khác với resource chỉ có một instance.

| Nhu cầu | Cú pháp | Ý nghĩa |
|---|---|---|
| Lấy instance đầu tiên | `aws_instance.app[0]` | Truy cập instance có chỉ số 0 |
| Lấy ID của instance thứ hai | `aws_instance.app[1].id` | Truy cập thuộc tính ID của instance thứ hai |
| Lấy ID của tất cả instance | `aws_instance.app[*].id` | Trả về danh sách ID |
| Lấy public IP của tất cả instance | `aws_instance.app[*].public_ip` | Trả về danh sách địa chỉ IP |

Ví dụ output danh sách ID:

```hcl
output "application_instance_ids" {
  description = "IDs of all application instances"
  value       = aws_instance.app[*].id
}
```

Có thể dùng kết quả này để truyền sang một resource hoặc module khác cần danh sách ID. Khi dùng chỉ số cụ thể như `aws_instance.app[0]`, hãy bảo đảm count luôn lớn hơn 0 ở mọi tình huống có thể đánh giá biểu thức đó.

Không nên giả định resource có count là một object đơn. Khi có nhiều instance, Terraform xử lý nó như một tập hợp có thể được truy cập bằng chỉ số hoặc splat expression.

## 6. Dùng count để gọi nhiều instance của một module

`count` cũng áp dụng được cho module block. Điều này cho phép gọi cùng một module nhiều lần với đầu vào khác nhau. Cách này phù hợp khi nhiều thành phần được xây dựng theo cùng một cấu trúc và chỉ khác một vài tham số.

Ví dụ, root module gọi module con `worker` nhiều lần:

```hcl
variable "worker_count" {
  type        = number
  description = "Number of worker modules to create"
  default     = 2
}

variable "project_name" {
  type        = string
  description = "Project identifier"
}

variable "instance_type" {
  type        = string
  description = "EC2 instance type for workers"
  default     = "t3.micro"
}

variable "ami_id" {
  type        = string
  description = "Approved AMI ID"
}

module "worker" {
  source = "./modules/worker"
  count  = var.worker_count

  name          = format("%s-worker-%02d", var.project_name, count.index + 1)
  instance_type = var.instance_type
  ami_id        = var.ami_id
}
```

Trong block module:

- `source` chỉ tới module con được gọi.
- `count` xác định số lần gọi module.
- `count.index` tạo tên khác nhau cho từng lần gọi.
- Các đối số còn lại được truyền vào input variable của module con.

Bên trong thư mục `modules/worker`, module con có thể khai báo input và resource như sau:

```hcl
variable "name" {
  type        = string
  description = "Name assigned to this worker"
}

variable "instance_type" {
  type        = string
  description = "EC2 instance type"
}

variable "ami_id" {
  type        = string
  description = "Approved AMI ID"
}

resource "aws_instance" "this" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name = var.name
  }
}

output "instance_id" {
  description = "ID of the worker instance"
  value       = aws_instance.this.id
}
```

Root module có thể lấy output của tất cả module instance bằng splat expression:

```hcl
output "worker_instance_ids" {
  description = "Instance IDs returned by all worker modules"
  value       = module.worker[*].instance_id
}
```

Nếu cần truy cập riêng module instance đầu tiên, dùng `module.worker[0].instance_id`. Nếu `worker_count` bằng 0, danh sách output là rỗng và không có phần tử chỉ số 0.

`count` trên module block được hỗ trợ trong các phiên bản Terraform hiện đại (từ Terraform 0.13). Khi làm việc với dự án cũ, cần kiểm tra phiên bản Terraform được khai báo trong `required_version`.

## 7. Điều gì xảy ra khi thay đổi count?

Thay đổi count làm thay đổi tập địa chỉ instance trong state. Terraform so sánh cấu hình mới với state hiện tại để xác định instance nào được giữ, thêm hoặc loại bỏ.

Giả sử cấu hình ban đầu có:

```hcl
resource "aws_instance" "app" {
  count = 3
  # ...
}
```

Terraform quản lý các địa chỉ:

```text
aws_instance.app[0]
aws_instance.app[1]
aws_instance.app[2]
```

Nếu đổi `count` từ 3 xuống 2, Terraform thường giữ lại hai instance có chỉ số 0 và 1, đồng thời đề xuất xóa instance có chỉ số 2.

Nếu đổi từ 3 lên 4, Terraform giữ ba instance hiện có và tạo thêm instance có chỉ số 3.

Điểm cần chú ý là chỉ số đại diện cho vị trí, không phải định danh nghiệp vụ bền vững. Nếu danh sách đầu vào thay đổi thứ tự hoặc xóa một phần tử ở giữa, một instance có thể nhận giá trị của phần tử khác tại cùng chỉ số.

Ví dụ danh sách ban đầu:

```hcl
instance_names = ["web-a", "web-b", "web-c"]
```

Sau đó xóa phần tử ở giữa:

```hcl
instance_names = ["web-a", "web-c"]
```

Với cấu hình `count = length(var.instance_names)`, chỉ số 0 vẫn tương ứng `web-a`, nhưng chỉ số 1 giờ tương ứng `web-c`. Terraform có thể cập nhật hoặc thay thế instance ở chỉ số 1 tùy thuộc thuộc tính và quy tắc của provider; instance ở chỉ số 2 bị loại khỏi cấu hình và sẽ được đề xuất xóa.

Điều này có thể gây thay đổi ngoài dự kiến nếu mỗi phần tử đại diện cho một máy chủ có danh tính riêng. Vì vậy, `count` phù hợp nhất khi các instance gần như đồng nhất hoặc khi thứ tự danh sách ổn định và có ý nghĩa.

## 8. Khi nào nên dùng count và khi nào nên dùng for_each?

`count` và `for_each` đều giúp tạo nhiều instance từ một block. Điểm khác biệt quan trọng là cách Terraform nhận diện từng instance.

| Tiêu chí | count | for_each |
|---|---|---|
| Định danh instance | Chỉ số nguyên từ 0 | Khóa map hoặc giá trị set |
| Truy cập bên trong block | `count.index` | `each.key` và `each.value` |
| Phù hợp | Các instance gần giống nhau, vị trí ổn định | Các đối tượng có tên hoặc khóa riêng |
| Khi xóa phần tử giữa | Có thể làm các instance sau đổi ý nghĩa theo chỉ số | Các khóa còn lại giữ nguyên địa chỉ |
| Địa chỉ ví dụ | `aws_instance.app[0]` | `aws_instance.app["web-a"]` |

Dùng `count` khi:

- Cần tạo một số lượng instance tương tự nhau.
- Chỉ cần bật/tắt một resource hoặc module bằng 0 và 1.
- Số lượng được xác định từ một danh sách có thứ tự ổn định.
- Chỉ số có thể đại diện tự nhiên cho từng instance.

Dùng `for_each` khi:

- Mỗi tài nguyên có tên hoặc định danh ổn định.
- Cần thêm hoặc xóa một phần tử mà không làm đổi địa chỉ các phần tử còn lại.
- Các instance có cấu hình khác nhau theo từng khóa.
- Danh sách có thể thay đổi thứ tự thường xuyên.

Ví dụ dùng `for_each` cho các máy chủ có tên ổn định:

```hcl
variable "instances" {
  type = map(object({
    instance_type = string
    ami_id        = string
  }))

  description = "Instances keyed by stable logical names"
}

resource "aws_instance" "app" {
  for_each = var.instances

  ami           = each.value.ami_id
  instance_type = each.value.instance_type

  tags = {
    Name = each.key
  }
}
```

Trong trường hợp này, địa chỉ resource có dạng `aws_instance.app["web-a"]`. Việc xóa khóa `web-b` không làm thay đổi địa chỉ của `web-a` hoặc `web-c`.

Không thể khai báo đồng thời `count` và `for_each` trên cùng một resource hoặc module block. Hãy chọn một cơ chế phù hợp với cách định danh và vòng đời của các instance.

## 9. Lỗi thường gặp khi dùng count

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Terraform báo count chưa xác định | Biểu thức count phụ thuộc dữ liệu chỉ có sau apply | Dùng input variable hoặc biểu thức đã biết trong plan |
| Lỗi chỉ số ngoài phạm vi | Tham chiếu [0] khi count bằng 0 hoặc chỉ số lớn hơn số phần tử | Dùng điều kiện phù hợp hoặc splat expression |
| Sai tên hoặc cấu hình sau khi xóa phần tử giữa | Danh sách đầu vào thay đổi thứ tự nhưng count dùng chỉ số làm định danh | Dùng for_each với khóa ổn định |
| Terraform đề xuất xóa nhiều instance | Giảm count hoặc thay đổi danh sách làm một số chỉ số không còn tồn tại | Review địa chỉ và hành động destroy trong plan |
| count nhận số âm hoặc số thập phân | Giá trị đầu vào không phải số nguyên không âm | Thêm validation cho input variable |
| Module không nhận đúng số instance | Thiếu count trên module block hoặc truyền sai biến | Kiểm tra module block và input variable |
| Tham chiếu output module bị lỗi | Dùng module có count như một object đơn | Dùng chỉ số hoặc splat expression của module |

Khi gặp lỗi, kiểm tra biểu thức count, số phần tử đầu vào và địa chỉ instance trong plan. Không áp dụng thay đổi nếu chưa hiểu rõ instance nào sẽ được tạo, cập nhật, thay thế hoặc xóa.

## 10. Quy trình kiểm tra trước khi áp dụng

Một quy trình cơ bản khi làm việc với count:

```shell
terraform fmt -recursive
terraform init
terraform validate
terraform plan
```

Sau đó kiểm tra:

1. Số lượng instance dự kiến có đúng với input variable không.
2. Mỗi instance có đúng giá trị theo `count.index` không.
3. Địa chỉ instance có ổn định khi danh sách thay đổi không.
4. Có instance nào bị thay thế hoặc xóa do thay đổi count không.
5. Output có xử lý được trường hợp danh sách rỗng không.
6. Với module có count, các input và output có được truyền, tham chiếu đúng không.

Có thể dùng lệnh sau để xem các địa chỉ resource hiện được quản lý trong state:

```shell
terraform state list
```

Lệnh này giúp đối chiếu các địa chỉ có chỉ số, ví dụ `aws_instance.app[0]`, với kế hoạch mới. Không chỉnh sửa state thủ công chỉ để làm cho plan trông đúng; nếu cần thay đổi địa chỉ quản lý, hãy dùng quy trình refactor hoặc state migration phù hợp.

Chỉ chạy `terraform apply` sau khi plan đã được review và xác nhận đúng với ý định triển khai. Trong môi trường CI/CD, nên truyền số lượng bằng biến được kiểm soát, lưu lại plan và áp dụng đúng kế hoạch đã được phê duyệt.

## Checklist

- [ ] `count` nhận một số nguyên không âm và xác định được trong giai đoạn plan.
- [ ] `count.index` được dùng đúng trong block có khai báo count.
- [ ] Số lượng instance phù hợp với input variable hoặc điều kiện mong muốn.
- [ ] Các danh sách truy cập bằng `count.index` có đủ phần tử tương ứng.
- [ ] Resource có count được tham chiếu bằng chỉ số hoặc splat expression.
- [ ] Module có count được tham chiếu bằng chỉ số hoặc splat expression của module.
- [ ] Trường hợp `count = 0` được xử lý mà không truy cập phần tử không tồn tại.
- [ ] Đã đánh giá tác động khi tăng, giảm hoặc thay đổi thứ tự danh sách.
- [ ] Đã cân nhắc for_each nếu mỗi đối tượng có định danh riêng ổn định.
- [ ] Không khai báo đồng thời count và for_each trên cùng block.
- [ ] Đã review plan và các thao tác tạo, thay thế, xóa trước khi apply.

## Tài liệu tham khảo

- [Terraform Language: count Meta-Argument](https://developer.hashicorp.com/terraform/language/meta-arguments/count)
- [Terraform Language: for_each Meta-Argument](https://developer.hashicorp.com/terraform/language/meta-arguments/for_each)
- [Terraform Language: References to Values](https://developer.hashicorp.com/terraform/language/expressions/references)
- [Terraform CLI: state list](https://developer.hashicorp.com/terraform/cli/commands/state/list)
