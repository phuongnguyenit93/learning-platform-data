# Phân biệt thuộc tính bắt buộc, thuộc tính tùy chọn và giá trị mặc định

Khi viết cấu hình Terraform bằng HCL, có những giá trị người dùng phải cung cấp, có giá trị có thể bỏ qua và có giá trị chỉ xuất hiện sau khi provider đọc hoặc tạo tài nguyên. Hiểu đúng các trường hợp này giúp thiết kế module dễ sử dụng, tránh lỗi khi lập kế hoạch và dự đoán được Terraform sẽ gửi gì tới nền tảng đích.

Ba khái niệm thường gặp nằm ở các lớp khác nhau. Schema của resource hoặc data source do provider định nghĩa quy định một đối số là bắt buộc, tùy chọn hay được tính toán. Khai báo `variable` quy định người gọi module có phải truyền giá trị hay không và có giá trị mặc định nào được dùng. Kiểu `object` có thể đánh dấu từng thuộc tính là tùy chọn bằng hàm `optional()`. Các quy tắc này phối hợp với nhau nhưng không thay thế cho nhau.

## 1. Thuộc tính bắt buộc và tùy chọn trong schema của provider

HCL cho phép viết thuộc tính theo dạng `tên = biểu_thức`, nhưng việc thuộc tính nào được chấp nhận và có bắt buộc hay không do schema của resource hoặc data source quyết định. Schema này thuộc về provider. Terraform kiểm tra cấu hình theo schema khi khởi tạo, validate và lập plan.

Các provider thường mô tả thuộc tính theo những trạng thái sau:

| Trạng thái trong schema | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Required | Người cấu hình phải cung cấp giá trị | Bỏ qua thuộc tính sẽ gây lỗi cấu hình hoặc plan |
| Optional | Người cấu hình có thể cung cấp hoặc bỏ qua | Khi bỏ qua, provider xử lý theo schema và API của dịch vụ |
| Computed | Provider đọc hoặc tạo giá trị | Thường chỉ đọc; không thể gán giá trị trong cấu hình |
| Optional và Computed | Có thể cấu hình giá trị; nếu bỏ qua, provider có thể tự xác định | Phù hợp với thuộc tính vừa có thể ghi đè vừa có giá trị do nền tảng cung cấp |

`Required`, `Optional` và `Computed` là đặc tính schema của provider, không phải từ khóa HCL mà người dùng tự thêm vào từng resource. Vì vậy, cần tra tài liệu của đúng resource và phiên bản provider đang dùng để biết một đối số có bắt buộc hay không.

### Ví dụ với resource AWS

Trong resource `aws_instance`, các đối số như `ami` và `instance_type` cần được cấu hình để xác định máy ảo cần tạo. `tags` là đối số có thể bỏ qua. Một thuộc tính như `id` được provider cung cấp sau khi tài nguyên được tạo và là giá trị computed.

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = var.tags
}

output "instance_id" {
  description = "ID của EC2 instance được tạo"
  value       = aws_instance.web.id
}
```

Trong ví dụ, `ami` và `instance_type` được gán rõ ràng. `tags` có thể nhận map rỗng nếu không cần gắn thẻ. `aws_instance.web.id` không phải đầu vào cần người dùng đoán trước; provider trả về giá trị này khi có thông tin từ tài nguyên thực tế.

Một số resource còn có thuộc tính vừa optional vừa computed. Chẳng hạn, provider có thể cho phép người dùng chỉ định một giá trị, nhưng nếu không chỉ định thì đọc giá trị hiện có hoặc để dịch vụ tự chọn. Hành vi cụ thể phụ thuộc schema và cách triển khai của provider; không nên suy ra rằng mọi thuộc tính optional đều có giá trị mặc định giống nhau.

## 2. Đối số bắt buộc trong cấu hình resource

Đối số required phải được khai báo và có giá trị phù hợp với schema. Giá trị có thể là hằng số, biến đầu vào, local value hoặc biểu thức tham chiếu tới tài nguyên khác. Giá trị thực tế đôi khi chưa biết tại thời điểm plan, chẳng hạn khi tham chiếu ID của một resource sẽ được tạo; Terraform vẫn có thể lập kế hoạch và xác định giá trị đó trong quá trình apply.

Ví dụ, module tạo EC2 có thể khai báo biến AMI không có `default`:

```hcl
variable "ami_id" {
  type        = string
  description = "AMI ID dùng để tạo EC2 instance"
}

resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

Người gọi module phải cung cấp `ami_id`. Nếu không có giá trị qua file biến, tham số dòng lệnh, biến môi trường hoặc lời gọi module, Terraform báo thiếu giá trị cho biến đầu vào. Nếu resource không nhận được một đối số required hợp lệ, Terraform cũng không thể tạo plan đúng.

Không nên nhầm việc một biểu thức được viết trong resource với việc giá trị đã được người dùng cung cấp. Ví dụ `ami = var.ami_id` chỉ là tham chiếu; nếu biến `ami_id` chưa có giá trị, đối số required vẫn chưa được đáp ứng.

## 3. Đối số tùy chọn trong resource

Đối số optional có thể được bỏ qua. Khi đó provider có thể dùng giá trị mặc định do provider định nghĩa, để dịch vụ đích áp dụng hành vi mặc định, đọc giá trị hiện có hoặc không gửi thuộc tính đó trong yêu cầu API. Những hành vi này khác nhau giữa các provider và từng resource.

Ví dụ, `tags` trong resource `aws_instance` có thể được lược bỏ khi module không cần gắn thẻ:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

Việc bỏ qua `tags` không có nghĩa Terraform tự tạo một map chứa các thẻ cụ thể. Nó có nghĩa cấu hình không đặt đối số đó; provider xử lý theo schema và API tương ứng.

Nếu muốn hành vi có thể đọc và review rõ ràng, có thể khai báo giá trị tường minh:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"
  tags          = {}
}
```

Giá trị tường minh có thể giúp nhóm thể hiện ý định, nhưng cũng cần hiểu cách provider xử lý giá trị rỗng. Với các thuộc tính có ảnh hưởng đến bảo mật, mạng, mã hóa, sao lưu hoặc chi phí, nên kiểm tra tài liệu provider và plan thay vì dựa vào một mặc định chưa được xác minh.

## 4. Giá trị mặc định của biến đầu vào

Trong Terraform, `default` của một khai báo `variable` quyết định điều gì xảy ra khi người gọi không cung cấp biến đó. Nếu không khai báo `default`, biến là bắt buộc ở giao diện module. Nếu có `default`, người gọi có thể bỏ qua biến và Terraform dùng giá trị mặc định.

```hcl
variable "ami_id" {
  type        = string
  description = "AMI ID cần triển khai"
}

variable "instance_type" {
  type        = string
  description = "Loại EC2 instance"
  default     = "t3.micro"
}

variable "tags" {
  type        = map(string)
  description = "Các thẻ dùng chung cho tài nguyên"
  default     = {}
}
```

Ở đây, `ami_id` là đầu vào bắt buộc. `instance_type` và `tags` có giá trị mặc định nên người gọi không cần truyền. Có thể sử dụng các biến này trong resource:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
  tags          = var.tags
}
```

Lưu ý rằng `instance_type` trong schema resource vẫn là đối số cần cấu hình. Giá trị mặc định của biến giúp module tự cung cấp giá trị cho đối số đó. Đây là hai lớp khác nhau: biến có thể tùy chọn đối với người gọi module, trong khi đối số resource vẫn cần được gán.

Người gọi có thể ghi đè giá trị mặc định bằng cách cung cấp biến qua `terraform.tfvars`, file `*.auto.tfvars`, tham số `-var`, `-var-file`, biến môi trường `TF_VAR_name` hoặc lời gọi module. Cần chọn một cách cấp biến nhất quán cho từng môi trường và tránh để các nguồn giá trị xung đột khó truy vết.

Ví dụ file `terraform.tfvars`:

```hcl
ami_id        = "ami-0123456789abcdef0"
instance_type = "t3.small"

tags = {
  Environment = "development"
  ManagedBy   = "Terraform"
}
```

Trong trường hợp này, `instance_type` dùng `t3.small` thay cho mặc định `t3.micro`; `ami_id` được cung cấp vì biến này không có mặc định.

## 5. Giá trị mặc định của thuộc tính object

Một biến có thể là object gồm nhiều thuộc tính. Từ Terraform 1.3, kiểu object hỗ trợ `optional()` để cho phép người gọi bỏ qua từng thuộc tính riêng lẻ. Có thể cung cấp giá trị mặc định thứ hai cho `optional()`.

```hcl
variable "instance_config" {
  description = "Cấu hình EC2 instance"

  type = object({
    ami_id        = string
    instance_type = optional(string, "t3.micro")
    monitoring    = optional(bool, false)
    tags          = optional(map(string), {})
  })
}
```

Trong object trên, `ami_id` là thuộc tính bắt buộc vì không dùng `optional()`. Ba thuộc tính còn lại có thể được bỏ qua; Terraform điền giá trị mặc định đã khai báo khi chuyển đổi đầu vào sang kiểu object.

Người gọi module có thể truyền:

```hcl
instance_config = {
  ami_id = "ami-0123456789abcdef0"
}
```

Giá trị sau khi được chuẩn hóa theo kiểu object sẽ có `instance_type = "t3.micro"`, `monitoring = false` và `tags = {}`. Resource có thể dùng trực tiếp các thuộc tính đó:

```hcl
resource "aws_instance" "web" {
  ami           = var.instance_config.ami_id
  instance_type = var.instance_config.instance_type
  monitoring    = var.instance_config.monitoring
  tags          = var.instance_config.tags
}
```

Nếu dùng `optional(string)` mà không truyền đối số mặc định thứ hai, thuộc tính tùy chọn nhận giá trị `null` khi bị bỏ qua. Nếu dùng `optional(string, "t3.micro")`, Terraform thay giá trị bị thiếu hoặc `null` bằng mặc định không-null đã khai báo. Cách này hữu ích khi thiết kế object có nhiều thuộc tính nhưng muốn người gọi chỉ phải khai báo các giá trị thực sự cần thiết.

Không nên đánh dấu tất cả thuộc tính là optional. Những thông tin cốt lõi như định danh tài nguyên, vùng triển khai hoặc cấu hình bảo mật cần thiết nên tiếp tục là bắt buộc nếu module không thể hoạt động an toàn khi thiếu chúng.

## 6. Phân biệt default của biến và default của provider

Hai loại mặc định thường bị nhầm lẫn:

| Nơi khai báo | Phạm vi tác động | Ai quyết định giá trị |
|---|---|---|
| `default` trong `variable` | Giá trị đầu vào của module | Người viết module |
| Đối số thứ hai của `optional()` | Thuộc tính bị thiếu hoặc null trong object type | Người viết kiểu dữ liệu của module |
| Mặc định trong schema provider | Đối số resource hoặc data source bị bỏ qua | Nhà phát triển provider |
| Mặc định của dịch vụ đích | Hành vi API khi provider không gửi giá trị | Nền tảng đích |

Terraform không có cú pháp `default` chung để đặt một giá trị mặc định cho mọi đối số resource. Một block resource chỉ chấp nhận những đối số có trong schema provider. Nếu viết `default = "..."` bên trong resource mà schema không định nghĩa đối số tên `default`, Terraform báo `Unsupported argument`.

Ví dụ hợp lệ là khai báo mặc định ở biến rồi gán biến vào resource:

```hcl
variable "instance_type" {
  type    = string
  default = "t3.micro"
}

resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

Nếu provider tài liệu hóa một mặc định cho đối số optional, có thể bỏ qua đối số đó để provider áp dụng quy tắc của nó. Tuy nhiên, giá trị mặc định có thể thay đổi theo phiên bản provider hoặc dịch vụ. Với cấu hình cần tính lặp lại giữa môi trường, hãy cân nhắc đặt giá trị tường minh trong module khi điều đó phù hợp với mục tiêu thiết kế.

## 7. Giá trị null, giá trị bị thiếu và giá trị chưa biết

`null` trong Terraform biểu thị việc không có giá trị cho một đối số hoặc thuộc tính. Khi dùng trong đối số resource, `null` thường có tác dụng tương đương bỏ qua đối số. Nếu đối số đó là required, kết quả có thể là lỗi vì Terraform không có giá trị bắt buộc để gửi cho provider.

Ví dụ:

```hcl
variable "description" {
  type    = string
  default = null
}

resource "example_service" "app" {
  name        = "application"
  description = var.description
}
```

Đoạn resource trên chỉ hợp lệ nếu schema của `example_service` cho phép bỏ qua `description` hoặc nhận `null`. Nếu `description` là required, cần cung cấp giá trị không-null. `example_service` ở đây là tên minh họa; hãy thay bằng resource thực tế của provider đang dùng.

Đối với biến đầu vào, thuộc tính `nullable` kiểm soát việc có chấp nhận giá trị `null` hay không. Mặc định `nullable` là `true`. Đặt `nullable = false` khi module yêu cầu người gọi cung cấp giá trị không-null:

```hcl
variable "environment" {
  type        = string
  description = "Tên môi trường triển khai"
  nullable    = false
}
```

Giá trị bị thiếu và giá trị `null` không hoàn toàn giống nhau. Nếu biến có `default`, việc không cung cấp biến sẽ khiến Terraform dùng mặc định. Nếu biến được cung cấp rõ ràng là `null` và cho phép null, giá trị null được giữ lại ở biến thông thường; với object attribute dùng `optional(type, default_non_null)`, giá trị null được thay bằng mặc định của thuộc tính đó.

Một trạng thái khác là giá trị chưa biết tại thời điểm plan, thường được hiển thị là `(known after apply)`. Ví dụ, ID của một resource mới chỉ có sau khi provider tạo tài nguyên. Giá trị chưa biết không phải `null` và cũng không có nghĩa là người dùng bỏ qua thuộc tính; Terraform sẽ xác định nó trong quá trình apply hoặc refresh.

## 8. Thuộc tính computed và output

Computed là giá trị provider trả về từ API hoặc xác định trong quá trình đọc, tạo hay cập nhật tài nguyên. Người cấu hình thường không gán trực tiếp computed attribute. Thay vào đó, có thể tham chiếu nó trong output hoặc trong resource khác.

Ví dụ:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
}

output "instance_id" {
  description = "Định danh instance do AWS trả về"
  value       = aws_instance.web.id
}
```

Trước khi tạo tài nguyên, giá trị `aws_instance.web.id` có thể chưa biết. Terraform vẫn có thể lập kế hoạch vì biết biểu thức sẽ lấy giá trị từ resource sau khi apply. Sau khi provider tạo tài nguyên và trả kết quả, output có thể được đọc bằng `terraform output instance_id`.

Đừng gán một giá trị tùy ý vào thuộc tính computed chỉ vì nó xuất hiện trong kết quả `terraform show`. Cần kiểm tra tài liệu provider để phân biệt đối số cấu hình với thuộc tính chỉ đọc. Nếu cố gán thuộc tính chỉ đọc, Terraform thường báo lỗi đối số không được hỗ trợ hoặc cấu hình không hợp lệ.

## 9. Cách Terraform xử lý các trường hợp trong plan

Plan giúp xác minh cách giá trị đầu vào và schema phối hợp trước khi thay đổi hạ tầng. Khi đọc plan, chú ý:

- Đối số required đã có giá trị chưa; giá trị có phải là null hoặc chưa biết hay không.
- Đối số optional bị bỏ qua hay được đặt rõ ràng; provider sẽ áp dụng hành vi nào.
- Giá trị default đến từ biến, object type, provider hay dịch vụ đích.
- Thuộc tính computed nào chỉ biết sau apply.
- Thay đổi default có làm nhiều resource thay đổi hoặc bị thay thế không.

Một thay đổi mặc định trong module có thể tác động tới tất cả người gọi đang bỏ qua biến đó. Ví dụ, đổi `instance_type` mặc định từ `t3.micro` sang `t3.small` có thể làm nhiều môi trường thay đổi cấu hình máy ảo dù file gọi module không đổi. Vì vậy, thay đổi default cần được review như thay đổi hành vi của giao diện module.

Trong quy trình CI/CD, nên lưu lại plan đã review và đảm bảo apply sử dụng đúng plan đó. Nếu cấu hình, biến, state hoặc provider thay đổi sau khi plan được tạo, hãy tạo plan mới và review lại. Không suy luận tác động chỉ từ diff HCL; plan cho thấy cách Terraform kết hợp cấu hình với state và schema provider.

## 10. Lỗi thường gặp và cách xử lý

| Lỗi hoặc tình huống | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Thiếu required argument | Bỏ qua đối số mà schema resource yêu cầu | Bổ sung giá trị hoặc tham chiếu biến đã được cấp |
| No value for required variable | Biến không có `default` nhưng người gọi không truyền | Cấp biến qua tfvars, CLI, môi trường hoặc module call |
| Unsupported argument | Đặt tên thuộc tính không có trong schema hoặc dùng nhầm `default` trong resource | Kiểm tra đúng loại resource, tên đối số và phiên bản provider |
| Incorrect attribute value type | Giá trị không tương thích với kiểu đã khai báo | Chỉnh kiểu, cấu trúc object hoặc chuyển đổi có chủ đích |
| Giá trị null không hợp lệ | Đối số required nhận null hoặc biến đặt `nullable = false` | Cung cấp giá trị không-null và xác định nguồn cấp giá trị |
| Kết quả hiện `(known after apply)` | Provider chỉ có thể xác định giá trị sau khi tạo hoặc đọc tài nguyên | Đây là trạng thái bình thường; kiểm tra lại output sau apply |
| Thay đổi mặc định làm plan thay đổi nhiều resource | Nhiều nơi đang dựa vào cùng một default | Đánh giá phạm vi ảnh hưởng, truyền giá trị tường minh nếu cần và review plan |

Khi thiết kế module, hãy để các đầu vào cốt lõi là required, cung cấp default cho những lựa chọn có giá trị chuẩn ổn định, và dùng `optional()` cho các trường trong object mà người gọi có thể bỏ qua. Mô tả rõ ý nghĩa, đơn vị và giới hạn của từng biến; dùng `validation` để kiểm tra điều kiện đầu vào; không đặt bí mật làm giá trị mặc định hoặc ghi bí mật trong file biến được commit.

## 11. Quy trình kiểm tra một thuộc tính

Khi gặp một thuộc tính chưa rõ là bắt buộc hay tùy chọn, có thể kiểm tra theo trình tự:

1. Xác định thuộc tính thuộc biến đầu vào, object type, resource hay data source.
2. Nếu thuộc resource hoặc data source, đọc schema trong tài liệu của đúng provider và phiên bản đang khóa.
3. Nếu thuộc biến, kiểm tra có `default` hay không; nếu thuộc object, kiểm tra thuộc tính có dùng `optional()` hay không.
4. Xác định ý nghĩa của `null`, giá trị rỗng và giá trị chưa biết trong ngữ cảnh đó.
5. Chạy `terraform fmt -check`, `terraform validate` và `terraform plan` để kiểm tra cấu hình cùng tác động dự kiến.
6. Review plan, đặc biệt khi thay đổi default hoặc bỏ một thuộc tính trước đây được đặt tường minh.

Ví dụ, khi muốn cho phép module tạo EC2 mà không bắt người gọi chọn loại instance mỗi lần, có thể đặt default ở biến `instance_type`. Nếu muốn một object cấu hình có nhiều thuộc tính tùy chọn, có thể dùng `optional()` với giá trị mặc định rõ ràng. Nếu muốn provider tự xác định một thuộc tính, hãy xác minh schema có đánh dấu optional/computed và hiểu hành vi khi bỏ qua. Mỗi lựa chọn nên thể hiện đúng trách nhiệm của lớp cấu hình đang thiết kế.

Phân biệt đúng required, optional, computed và default giúp module Terraform có giao diện dễ hiểu, plan dễ dự đoán và thay đổi ít bất ngờ hơn. Người viết cấu hình cần biết giá trị nào phải cung cấp, giá trị nào có thể lược bỏ, ai chịu trách nhiệm tạo giá trị mặc định và thời điểm nào provider mới trả về kết quả.
