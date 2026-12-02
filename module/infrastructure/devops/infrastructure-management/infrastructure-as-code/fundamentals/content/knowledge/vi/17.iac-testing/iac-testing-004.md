# Kiểm thử biểu thức, module và hợp đồng đầu vào hoặc đầu ra

Một module Infrastructure as Code (IaC) có thể tạo đúng tài nguyên trong một lần triển khai nhưng vẫn có lỗi ở cách tính toán tên, CIDR, số lượng bản sao hoặc cách nhận và xuất dữ liệu. Một biến đầu vào sai định dạng có thể khiến tài nguyên được tạo ở sai phạm vi; một output thay đổi cấu trúc có thể làm hỏng những module hoặc pipeline đang sử dụng nó.

Kiểm thử IaC cần xác minh nhiều lớp: biểu thức tính toán, điều kiện hợp lệ của đầu vào, hành vi của module và hợp đồng giữa module với bên gọi. Terraform cung cấp các cơ chế như type constraint, variable validation, precondition, postcondition và `terraform test`; chúng có thể kết hợp với kiểm tra tĩnh, provider giả lập và kiểm thử tích hợp trên môi trường thử nghiệm.

Bài học tập trung vào cách kiểm thử biểu thức, module và hợp đồng input/output để cấu hình có thể tái sử dụng, dễ thay đổi và giảm rủi ro trước khi triển khai hạ tầng thật.

## 1. Những gì cần được kiểm thử trong một module IaC

Một module có thể nhận biến, tính toán giá trị trung gian, tạo tài nguyên và xuất dữ liệu cho thành phần khác. Mỗi lớp cần được kiểm thử theo mục đích riêng.

| Lớp kiểm thử | Điều cần xác minh | Ví dụ |
|---|---|---|
| Biểu thức | Kết quả tính toán đúng với đầu vào | Chuẩn hóa tên, tính CIDR subnet, tạo map theo Availability Zone |
| Đầu vào | Giá trị có kiểu và miền hợp lệ | CIDR hợp lệ, số subnet khớp số AZ |
| Hành vi module | Tài nguyên và thuộc tính được khai báo đúng | Tạo private subnet, không bật public IP tự động |
| Hợp đồng output | Dữ liệu xuất có cấu trúc và ý nghĩa ổn định | Số subnet ID bằng số subnet yêu cầu |
| Tích hợp | Module hoạt động đúng với provider và module khác | Root module truyền VPC ID và subnet ID đúng |
| Chính sách | Cấu hình tuân thủ yêu cầu bảo mật | Không tạo storage công khai, bật mã hóa |

Không phải mọi kiểm tra đều cần tạo tài nguyên cloud. Nhiều lỗi có thể được phát hiện bằng kiểm tra cú pháp, biểu thức, validation và test plan với provider giả lập. Kiểm thử tích hợp trên cloud nên được giới hạn trong account hoặc project thử nghiệm có quyền và chi phí được kiểm soát.

## 2. Phân biệt kiểm tra tĩnh, kiểm thử biểu thức và kiểm thử module

Các lệnh kiểm tra tĩnh xác minh cấu hình có cấu trúc hợp lệ và có thể được Terraform phân tích:

```bash
terraform fmt -check
terraform init -backend=false
terraform validate
```

- `terraform fmt -check` kiểm tra định dạng HCL.
- `terraform init -backend=false` khởi tạo dependency mà không kết nối backend state thực.
- `terraform validate` kiểm tra cú pháp, tham chiếu và tính hợp lệ nội bộ của cấu hình.

Các lệnh này không chứng minh biểu thức tạo ra kết quả đúng với mọi đầu vào và cũng không xác nhận hành vi thực tế của provider. Vì vậy, cần bổ sung kiểm thử có dữ liệu đầu vào cụ thể.

Có thể dùng `terraform console` để khảo sát nhanh biểu thức:

```bash
terraform console
```

Ví dụ nhập biểu thức:

```hcl
lower(replace(trimspace("Orders Staging"), " ", "-"))
cidrsubnet("10.40.0.0/16", 8, 1)
```

Kết quả tương ứng là `orders-staging` và `10.40.1.0/24`. Console hữu ích khi khám phá biểu thức, nhưng thao tác thủ công không thay thế test tự động có thể chạy lại trong CI.

## 3. Kiểm thử biểu thức bằng cách tách logic thành locals và outputs

Biểu thức phức tạp nên được tách thành các giá trị trung gian có tên rõ ràng. Cách này giúp người đọc hiểu mục đích tính toán và giúp test kiểm tra kết quả một cách trực tiếp.

Ví dụ, module mạng nhận tên môi trường, CIDR và danh sách Availability Zone. Module chuẩn hóa tên, tạo map CIDR theo AZ và xác định số subnet cần tạo:

```hcl
variable "name" {
  type = string
}

variable "availability_zones" {
  type = list(string)
}

variable "private_subnet_cidrs" {
  type = list(string)
}

locals {
  normalized_name = lower(replace(trimspace(var.name), " ", "-"))

  subnet_cidr_by_az = {
    for index, az in var.availability_zones :
    az => var.private_subnet_cidrs[index]
  }

  subnet_count = length(local.subnet_cidr_by_az)
}

output "network_name" {
  value = local.normalized_name
}

output "subnet_count" {
  value = local.subnet_count
}

output "subnet_cidr_by_az" {
  value = local.subnet_cidr_by_az
}
```

Với đầu vào:

```hcl
name                 = "Orders Staging"
availability_zones   = ["ap-southeast-1a", "ap-southeast-1b"]
private_subnet_cidrs = ["10.40.1.0/24", "10.40.2.0/24"]
```

Các kết quả mong đợi:

| Biểu thức/output | Kết quả mong đợi |
|---|---|
| `local.normalized_name` | `orders-staging` |
| `local.subnet_count` | `2` |
| `local.subnet_cidr_by_az["ap-southeast-1a"]` | `10.40.1.0/24` |
| `local.subnet_cidr_by_az["ap-southeast-1b"]` | `10.40.2.0/24` |

Đây là ví dụ minh họa phần biểu thức và output. Trong module hoàn chỉnh, chỉ khai báo mỗi biến một lần; mục tiếp theo trình bày phần định nghĩa biến có validation đầy đủ. Cần bảo đảm hai danh sách có cùng số phần tử và AZ không bị trùng trước khi tạo map; nếu không, biểu thức có thể truy cập chỉ số ngoài phạm vi hoặc gặp khóa map trùng.

Khi kiểm thử biểu thức, nên bao gồm cả trường hợp bình thường và biên:

- Chuỗi có khoảng trắng đầu/cuối hoặc chữ hoa.
- Danh sách có một phần tử và nhiều phần tử.
- Danh sách rỗng nếu nghiệp vụ cho phép hoặc phải từ chối.
- CIDR ở các kích thước được hỗ trợ.
- Đầu vào trùng lặp hoặc không tương thích.
- Giá trị biên như số lượng tối thiểu và tối đa.

## 4. Xác định hợp đồng đầu vào bằng type constraint và validation

Đầu vào là hợp đồng giữa module và bên gọi. Một module tốt cần nêu rõ kiểu dữ liệu, giá trị mặc định, điều kiện hợp lệ và thông báo lỗi có ích.

Ví dụ:

```hcl
variable "vpc_cidr" {
  description = "CIDR của VPC"
  type        = string

  validation {
    condition     = can(cidrhost(var.vpc_cidr, 0))
    error_message = "vpc_cidr phải là một CIDR IPv4 hợp lệ."
  }
}

variable "availability_zones" {
  description = "Các Availability Zone được sử dụng"
  type        = list(string)

  validation {
    condition = (
      length(var.availability_zones) > 0 &&
      length(distinct(var.availability_zones)) == length(var.availability_zones)
    )
    error_message = "Cần ít nhất một Availability Zone và các giá trị phải duy nhất."
  }
}

variable "private_subnet_cidrs" {
  description = "CIDR của private subnet theo thứ tự Availability Zone"
  type        = list(string)

  validation {
    condition = (
      length(var.private_subnet_cidrs) == length(var.availability_zones) &&
      alltrue([
        for cidr in var.private_subnet_cidrs :
        can(cidrhost(cidr, 0))
      ])
    )
    error_message = "Mỗi Availability Zone cần một private subnet CIDR hợp lệ."
  }
}
```

Các cơ chế trên có vai trò khác nhau:

- Type constraint kiểm soát kiểu dữ liệu như `string`, `number`, `bool`, `list(string)` hoặc object.
- Variable validation kiểm tra điều kiện nghiệp vụ của giá trị đầu vào.
- Giá trị mặc định xác định hành vi khi bên gọi không truyền biến, nếu biến được phép có default.
- `nullable = false` có thể được dùng khi biến không được phép nhận `null`.

Validation nên kiểm tra điều kiện mà module thực sự yêu cầu. Ví dụ, kiểm tra CIDR hợp lệ chưa đủ để chứng minh các subnet không chồng lấn hoặc nằm trong VPC. Nếu các điều kiện đó quan trọng, cần thêm logic kiểm tra hoặc policy phù hợp.

Trong ví dụ, validation của `private_subnet_cidrs` tham chiếu thêm `var.availability_zones`. Khả năng để input variable validation tham chiếu các đối tượng khác được hỗ trợ từ Terraform 1.9.0. Với CLI cũ hơn, hãy kiểm tra quan hệ giữa hai biến bằng precondition phù hợp hoặc bằng test, và giữ variable validation ở mức chỉ tham chiếu chính biến đang được xác thực.

Thông báo lỗi nên nói rõ đầu vào nào sai và cách sửa. Một thông báo như “Invalid value” ít hữu ích hơn “Số private subnet CIDR phải bằng số Availability Zone”.

## 5. Dùng precondition, postcondition và check đúng mục đích

Terraform có các cơ chế kiểm tra điều kiện ở những giai đoạn khác nhau:

| Cơ chế | Thời điểm và phạm vi | Khi điều kiện sai |
|---|---|---|
| Variable validation | Kiểm tra giá trị biến đầu vào | Terraform báo lỗi validation |
| `precondition` | Kiểm tra điều kiện tiên quyết của resource, data source hoặc output | Dừng thao tác liên quan khi điều kiện thất bại |
| `postcondition` | Kiểm tra thuộc tính sau khi đọc hoặc tạo đối tượng | Dừng quá trình khi điều kiện thất bại |
| `check` block | Kiểm tra assertion phục vụ giám sát | Báo warning; không phải cổng chặn triển khai |

Ví dụ dùng precondition để kiểm tra cổng ứng dụng:

```hcl
resource "aws_security_group" "app" {
  name   = var.service_name
  vpc_id = var.vpc_id

  ingress {
    from_port   = var.app_port
    to_port     = var.app_port
    protocol    = "tcp"
    cidr_blocks = var.allowed_cidr_blocks
  }

  lifecycle {
    precondition {
      condition = (
        var.app_port >= 1 &&
        var.app_port <= 65535
      )
      error_message = "app_port phải nằm trong khoảng 1 đến 65535."
    }
  }
}
```

Precondition phù hợp khi điều kiện phụ thuộc vào ngữ cảnh của resource hoặc quan hệ giữa nhiều giá trị. Với kiểm tra đơn giản của một biến, variable validation thường thể hiện hợp đồng rõ hơn.

Postcondition có thể xác minh một thuộc tính của tài nguyên sau khi provider trả kết quả. Ví dụ, nếu module yêu cầu một tài nguyên được tạo trong đúng VPC, có thể kiểm tra thuộc tính VPC ID sau khi tạo hoặc đọc tài nguyên. Cần chọn thuộc tính mà provider thực sự trả về và có thể xác minh ở thời điểm đó.

`check` block phù hợp với các kiểm tra quan sát như endpoint có phản hồi hay một điều kiện vận hành đang đạt hay không. Vì check failure tạo cảnh báo thay vì chặn apply, không dùng check block để thay thế validation hoặc precondition cho điều kiện bắt buộc.

## 6. Kiểm thử module với terraform test

Terraform có framework kiểm thử tích hợp qua lệnh `terraform test`. Framework này đọc các tệp test có đuôi `.tftest.hcl` hoặc `.tftest.json`, thực hiện các run và đánh giá assertion.

Framework `terraform test` có từ Terraform 1.6.0. Mock provider được bổ sung từ Terraform 1.7.0. Cần kiểm tra phiên bản CLI mà dự án khóa trong môi trường phát triển và CI trước khi dùng các tính năng tương ứng.

Một run có thể thực hiện `plan` để kiểm tra cấu hình mà không cần tạo tài nguyên thật, hoặc `apply` để kiểm tra hành vi trên môi trường thử nghiệm. Với test dùng provider thật, cần account/project thử nghiệm, quyền tối thiểu, dữ liệu riêng và kế hoạch dọn dẹp tài nguyên.

### 6.1. Ví dụ module mạng

Giả sử module có resource subnet dùng `for_each` theo Availability Zone:

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  tags = {
    Name = var.name
  }
}

resource "aws_subnet" "private" {
  for_each = local.subnet_cidr_by_az

  vpc_id                  = aws_vpc.main.id
  availability_zone       = each.key
  cidr_block              = each.value
  map_public_ip_on_launch = false
}

output "vpc_id" {
  value = aws_vpc.main.id
}

output "private_subnet_ids" {
  value = [
    for az in var.availability_zones :
    aws_subnet.private[az].id
  ]
}
```

Đoạn cấu hình dùng output VPC ID để tạo subnet, do đó Terraform tự suy ra phụ thuộc ngầm. Output subnet ID giữ thứ tự theo danh sách Availability Zone đầu vào để bên gọi có thể dự đoán cấu trúc kết quả.

### 6.2. Viết test với mock provider

Tạo tệp `tests/network.tftest.hcl`:

```hcl
mock_provider "aws" {
  mock_resource "aws_vpc" {
    defaults = {
      id = "vpc-test"
    }
  }

  mock_resource "aws_subnet" {
    defaults = {
      id = "subnet-test"
    }
  }
}

run "creates_one_private_subnet_per_az" {
  command = plan

  variables {
    name                 = "Orders Staging"
    vpc_cidr             = "10.40.0.0/16"
    availability_zones   = ["ap-southeast-1a", "ap-southeast-1b"]
    private_subnet_cidrs = ["10.40.1.0/24", "10.40.2.0/24"]
  }

  assert {
    condition     = output.network_name == "orders-staging"
    error_message = "Tên mạng phải được chuẩn hóa thành orders-staging."
  }

  assert {
    condition     = output.subnet_count == 2
    error_message = "Module phải tạo đúng một subnet cho mỗi AZ."
  }

  assert {
    condition     = length(output.private_subnet_ids) == 2
    error_message = "Output phải chứa hai subnet ID."
  }
}

run "rejects_duplicate_availability_zones" {
  command = plan

  variables {
    name                 = "Orders Staging"
    vpc_cidr             = "10.40.0.0/16"
    availability_zones   = ["ap-southeast-1a", "ap-southeast-1a"]
    private_subnet_cidrs = ["10.40.1.0/24", "10.40.2.0/24"]
  }

  expect_failures = [
    var.availability_zones
  ]
}
```

Mock provider mô phỏng phản hồi provider để test có thể lập kế hoạch mà không tạo VPC hoặc subnet trên AWS. Giá trị mặc định được gán cho các thuộc tính resource trong mock giúp kiểm tra output theo dữ liệu kiểm thử.

Test đầu tiên xác minh tên đã chuẩn hóa, số subnet và số phần tử trong output. Test thứ hai xác minh validation từ chối danh sách AZ trùng nhau. `expect_failures` nêu rõ điều kiện nào được kỳ vọng thất bại; nếu run thất bại vì một lỗi không mong đợi khác, test vẫn phải báo lỗi.

Chạy test:

```bash
terraform init -backend=false
terraform test
```

Cú pháp cụ thể của test và mock cần tương thích với phiên bản Terraform đã chọn. Với Terraform cũ hơn phiên bản hỗ trợ mock provider, có thể dùng provider thật trong account thử nghiệm hoặc thiết kế test chỉ kiểm tra phần logic không cần gọi API.

## 7. Kiểm thử hợp đồng đầu vào và đầu ra

Hợp đồng module mô tả những gì bên gọi phải cung cấp và những gì module cam kết trả về. Khi hợp đồng thay đổi, các root module, module consumer và pipeline đang sử dụng có thể bị ảnh hưởng.

### 7.1. Hợp đồng đầu vào

Một hợp đồng đầu vào rõ ràng nên mô tả:

- Tên biến và ý nghĩa.
- Kiểu dữ liệu.
- Biến bắt buộc hay có giá trị mặc định.
- Miền giá trị hoặc điều kiện validation.
- Đơn vị đo và định dạng.
- Quan hệ giữa các biến.
- Giá trị nào nhạy cảm và cách truyền an toàn.

Ví dụ, module mạng yêu cầu số subnet CIDR bằng số AZ. Điều kiện này là một phần hợp đồng, không chỉ là chi tiết triển khai nội bộ. Nếu module đổi từ danh sách sang map, cần cập nhật tài liệu, test và các consumer.

### 7.2. Hợp đồng đầu ra

Output là interface để root module hoặc module khác sử dụng. Nên giữ tên và ý nghĩa output ổn định, mô tả rõ thứ tự phần tử và điều kiện giá trị có thể chưa biết trước plan.

Ví dụ:

```hcl
output "vpc_id" {
  description = "ID của VPC được module tạo"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "Subnet ID theo thứ tự availability_zones đầu vào"
  value = [
    for az in var.availability_zones :
    aws_subnet.private[az].id
  ]
}
```

Terraform output không khai báo type constraint giống variable. Vì vậy, test cần kiểm tra hình dạng, số lượng và ý nghĩa của giá trị output. Trong ví dụ, hợp đồng cam kết `private_subnet_ids` là danh sách có số phần tử bằng số AZ và giữ thứ tự tương ứng với danh sách AZ đầu vào.

Có thể kiểm tra output bằng assertion trong `terraform test`:

```hcl
assert {
  condition = (
    length(output.private_subnet_ids) ==
    output.subnet_count
  )
  error_message = "Số subnet ID phải khớp số Availability Zone."
}
```

Nếu output chứa dữ liệu nhạy cảm, cần đánh dấu `sensitive = true` và tránh in giá trị đó vào log hoặc test report. Không đưa bí mật vào assertion message hoặc fixture.

## 8. Kiểm thử tương thích khi module được tái sử dụng

Module dùng chung có thể được nhiều root module gọi. Một thay đổi tưởng như nhỏ trong input hoặc output có thể làm consumer khác không còn tương thích.

Ví dụ, module trước đây nhận:

```hcl
private_subnet_ids = ["subnet-a", "subnet-b"]
```

Sau đó nhóm đổi interface thành:

```hcl
private_subnets = {
  az_a = "subnet-a"
  az_b = "subnet-b"
}
```

Đây là thay đổi cấu trúc input. Mọi consumer đang truyền `private_subnet_ids` sẽ cần được cập nhật. Trước khi phát hành phiên bản mới, nhóm nên:

1. Xác định các root module và dịch vụ đang sử dụng module.
2. Viết test cho interface mới và các hành vi quan trọng.
3. Cân nhắc duy trì input cũ trong giai đoạn chuyển tiếp nếu cần tương thích ngược.
4. Cập nhật consumer theo từng nhóm và kiểm thử integration.
5. Chỉ loại bỏ input/output cũ trong một phiên bản có thay đổi tương thích được công bố.
6. Ghi rõ phiên bản module và hướng dẫn nâng cấp.

Test của module cần kiểm tra cả kết quả mong đợi và trường hợp đầu vào không hợp lệ. Một test chỉ xác nhận “plan thành công” có thể bỏ sót lỗi logic hoặc thay đổi interface.

## 9. Kiểm thử tích hợp với provider thật

Mock provider hữu ích cho kiểm thử nhanh, nhưng không mô phỏng đầy đủ mọi hành vi của cloud API. Những phần cần xác minh với provider thật có thể gồm:

- API chấp nhận thuộc tính và quan hệ tài nguyên.
- Quyền IAM hoặc service identity có đủ cho thao tác dự kiến.
- Tài nguyên được tạo trong đúng account, region và network.
- Output thực tế có đúng định dạng và liên kết với tài nguyên.
- Hành vi xóa, thay thế và cập nhật đáp ứng yêu cầu.
- Policy bảo mật được áp dụng như mong muốn.

Kiểm thử tích hợp nên dùng account/project riêng, dữ liệu không nhạy cảm, tài nguyên có tag nhận diện và quyền tối thiểu. Cần có kế hoạch dọn dẹp sau test và giới hạn chi phí. Không chạy test apply trên production chỉ để xác nhận module.

Một pipeline tham khảo:

```mermaid
flowchart TD
    A["Pull request"] --> B["fmt và validate"]
    B --> C["Kiểm tra policy và secret"]
    C --> D["Unit test biểu thức và validation"]
    D --> E["Module test với mock provider"]
    E --> F["Integration test trong account thử nghiệm"]
    F --> G["Plan môi trường đích"]
    G --> H["Review và approval"]
    H --> I["Apply qua pipeline"]
```

Không phải mọi pull request đều cần tạo tài nguyên thật. Có thể chạy test mock thường xuyên và chạy integration test theo lịch hoặc với các thay đổi có ảnh hưởng đến provider, resource lifecycle hay interface.

## 10. Kiểm thử điều kiện lỗi và trường hợp biên

Một module có thể hoạt động với bộ đầu vào mẫu nhưng thất bại khi nhận giá trị biên. Vì vậy, test nên bao gồm:

| Trường hợp | Kết quả mong đợi |
|---|---|
| CIDR hợp lệ | Validation chấp nhận |
| CIDR sai định dạng | Validation từ chối với thông báo rõ |
| Danh sách AZ rỗng | Từ chối nếu module yêu cầu ít nhất một AZ |
| AZ bị trùng | Từ chối để tránh khóa map trùng |
| Số subnet CIDR không khớp số AZ | Từ chối |
| Tên có khoảng trắng hoặc chữ hoa | Chuẩn hóa đúng theo hợp đồng |
| Output có số phần tử không đúng | Test assertion thất bại |
| Consumer dùng output cũ | Kiểm tra tương thích hoặc yêu cầu nâng cấp |

Nên kiểm tra lỗi ở đúng lớp. Đầu vào sai cần bị chặn bởi validation; điều kiện tiên quyết của resource nên được thể hiện bằng precondition; hành vi của module và output cần được xác minh bằng test. Việc để một lỗi chỉ xuất hiện khi provider gọi API sẽ khiến phản hồi chậm và khó chẩn đoán hơn.

## 11. Đưa kiểm thử vào CI/CD

CI nên chạy cùng một tập kiểm tra cho mọi pull request để kết quả có thể so sánh và tái lập.

Một cấu hình kiểm tra tối thiểu có thể chạy:

```bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
terraform test
```

Trong repository có nhiều root module, pipeline cần chạy lệnh trong đúng thư mục của từng root module. Không chạy `terraform init` với backend production chỉ để thực hiện kiểm tra cú pháp.

Pipeline nên lưu kết quả test, phiên bản Terraform, lock file và commit SHA. Nếu test thất bại, pull request không nên được coi là đạt kiểm tra. Với integration test, cần tách credentials và backend thử nghiệm khỏi môi trường thật.

Các test cần ổn định:

- Không phụ thuộc vào tài nguyên production.
- Không yêu cầu secret thật khi test mock.
- Dùng fixture có thể tái tạo và dữ liệu không nhạy cảm.
- Không dựa vào thứ tự chạy giữa các test nếu không khai báo rõ.
- Dọn tài nguyên thử nghiệm và xử lý trường hợp cleanup thất bại.
- Giữ assertion tập trung vào hành vi hợp đồng thay vì chi tiết nội bộ dễ thay đổi.

## 12. Những lỗi thường gặp khi kiểm thử module IaC

- **Chỉ chạy `terraform validate`:** cấu hình hợp lệ không chứng minh logic hoặc output đúng.
- **Chỉ kiểm tra một bộ đầu vào:** không phát hiện lỗi biên, dữ liệu trùng hoặc thiếu.
- **Không kiểm tra output:** consumer có thể nhận danh sách rỗng hoặc sai thứ tự.
- **Nhầm check block với cổng chặn:** check failure là warning; điều kiện bắt buộc cần validation hoặc pre/postcondition phù hợp.
- **Mock quá nhiều chi tiết:** test có thể xác nhận dữ liệu giả nhưng không phản ánh API thật.
- **Dùng provider thật cho mọi test:** test chậm, tốn chi phí và dễ phụ thuộc môi trường.
- **Bỏ qua compatibility:** thay đổi interface làm hỏng root module đang dùng phiên bản cũ.
- **Để test tạo tài nguyên ở account thật:** có thể phát sinh chi phí hoặc tác động ngoài dự kiến.
- **In giá trị nhạy cảm trong log:** test report có thể trở thành nơi rò rỉ bí mật.
- **Assertion chỉ kiểm tra run thành công:** test cần kiểm tra kết quả cụ thể và các điều kiện quan trọng.

## 13. Checklist review test cho một module

Trước khi phát hành module hoặc thay đổi interface, người review có thể xác nhận:

- [ ] Kiểu dữ liệu và mô tả của mọi input đã rõ.
- [ ] Validation bao phủ giá trị không hợp lệ và quan hệ giữa các biến.
- [ ] Biểu thức quan trọng có test cho trường hợp thường và biên.
- [ ] Resource có precondition/postcondition khi cần điều kiện bắt buộc.
- [ ] Check block chỉ dùng cho cảnh báo/giám sát, không thay validation.
- [ ] Output có mô tả, cấu trúc và thứ tự ổn định.
- [ ] Test xác minh số lượng, giá trị và ý nghĩa của output.
- [ ] Module test chạy bằng mock provider khi phù hợp.
- [ ] Integration test dùng account/project thử nghiệm và có cleanup.
- [ ] Test không in secret hoặc phụ thuộc dữ liệu production.
- [ ] Thay đổi interface đã được đánh giá với các consumer.
- [ ] CI chạy test trên đúng phiên bản Terraform và dependency đã khóa.

## Kết luận

Kiểm thử biểu thức, module và hợp đồng input/output giúp phát hiện lỗi trước khi cấu hình tác động đến hạ tầng thật. Type constraint và variable validation bảo vệ đầu vào; precondition và postcondition kiểm tra điều kiện ở resource; `terraform test` xác minh biểu thức, hành vi module và output bằng assertion, có thể kết hợp mock provider để tránh gọi cloud API. Kiểm thử tích hợp vẫn cần thiết cho những hành vi phụ thuộc provider thật, nhưng nên chạy trong môi trường thử nghiệm được kiểm soát. Khi test bao phủ trường hợp thường, biên, lỗi và tính tương thích của interface, module IaC sẽ dễ tái sử dụng và an toàn hơn khi thay đổi.
