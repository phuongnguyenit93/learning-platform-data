# Truyền biến và viết assertion cho hành vi quan trọng của module

Một Terraform module có thể được gọi với nhiều bộ biến và được dùng ở nhiều môi trường. Cùng một module cần xử lý đúng cấu hình hợp lệ, từ chối input sai, giữ các output ổn định và tạo resource theo những giả định đã công bố. Chỉ chạy `terraform validate` không chứng minh được các hành vi đó: validate kiểm tra cấu trúc và kiểu cấu hình, còn hành vi cần được kiểm tra bằng những kịch bản có input và kết quả mong đợi.

Terraform Test cho phép viết test bằng file `.tftest.hcl`. Trong file test, `variables` truyền dữ liệu vào module, `run` mô tả một lần chạy với lệnh `plan` hoặc `apply`, và `assert` xác minh kết quả quan trọng. Có thể kiểm tra output, thuộc tính resource, data source hoặc kỳ vọng một điều kiện thất bại. Với mock provider và override, nhóm có thể kiểm tra logic module mà không cần tạo hạ tầng thật cho mỗi test.

Sau bài học này, người học có thể:

- Tổ chức file `.tftest.hcl` và hiểu phạm vi của từng test run.
- Truyền biến mặc định ở cấp file và ghi đè biến theo từng run.
- Viết assertion cho output, resource và dữ liệu quan trọng của module.
- Kiểm tra cả trường hợp hợp lệ lẫn trường hợp phải thất bại bằng `expect_failures`.
- Dùng mock provider, mock data và override để tạo dữ liệu test có tính xác định.
- Phân biệt kiểm thử logic bằng `plan` với kiểm thử apply/integration.
- Kiểm tra input contract, output contract và các giả định quan trọng của module.
- Đưa Terraform Test vào CI mà không vô tình triển khai lên môi trường thật.

## 1. Vì sao cần truyền biến và viết assertion?

Module Terraform thường nhận các input như environment, region, CIDR, instance type, subnet map hoặc feature flag. Những input này quyết định resource nào được tạo, giá trị nào được truyền cho provider và output nào được công bố.

Một module có thể vượt qua `terraform validate` nhưng vẫn có lỗi hành vi:

- `environment = "prod"` lại tạo tên resource theo quy ước `dev`.
- Production không bật encryption dù module yêu cầu.
- Danh sách subnet rỗng khiến module tạo cấu hình không đáp ứng yêu cầu.
- Output trả về sai endpoint hoặc thiếu một key bắt buộc.
- Một biến tùy chọn làm thay đổi số lượng resource ngoài dự kiến.
- Input không hợp lệ không bị từ chối tại module boundary.

Test cần mô tả input và kết quả mong đợi để những lỗi này được phát hiện trước khi module được phát hành hoặc áp dụng vào môi trường thật.

## 2. Terraform Test và file `.tftest.hcl`

Terraform Test được tích hợp trong Terraform CLI từ phiên bản 1.6. Test được mô tả trong file `.tftest.hcl` hoặc `.tftest.json`. Bài này tập trung vào HCL.

Terraform tìm các file test ở thư mục root module và thư mục `tests/` nếu có. Một cấu trúc phổ biến:

```text
modules/application/
├── main.tf
├── variables.tf
├── outputs.tf
├── versions.tf
└── tests/
    ├── valid-inputs.tftest.hcl
    ├── invalid-inputs.tftest.hcl
    └── outputs.tftest.hcl
```

Root module được kiểm thử là module trong working directory nơi chạy `terraform test`. Mỗi file test chứa một hoặc nhiều `run` block. Các run được thực hiện theo thứ tự khai báo trong file; mỗi run có tên để kết quả và lỗi có thể được truy vết rõ ràng.

Lệnh chạy test:

```bash
terraform init -backend=false
terraform validate
terraform test
```

`-backend=false` thường phù hợp với kiểm thử module độc lập không cần kết nối backend state production. Việc init vẫn cần tải provider và module theo cấu hình. Nếu test cần backend hoặc môi trường integration cụ thể, phải thiết kế profile test riêng và kiểm soát quyền truy cập.

## 3. Các thành phần chính của test file

Một test file thường có các thành phần:

| Thành phần | Vai trò |
| --- | --- |
| `variables` ở cấp file | Cung cấp input mặc định dùng chung cho các run trong file. |
| `run` | Khai báo một kịch bản kiểm thử và lệnh Terraform cần thực hiện. |
| `variables` bên trong `run` | Ghi đè hoặc bổ sung input riêng cho kịch bản đó. |
| `assert` | Kiểm tra điều kiện đúng và cung cấp thông điệp khi sai. |
| `expect_failures` | Khai báo đối tượng được kỳ vọng sẽ phát sinh diagnostic/failure. |
| `mock_provider` | Cung cấp provider giả lập cho test. |
| `mock_resource` / `mock_data` | Tùy chỉnh giá trị giả lập cho resource hoặc data source. |
| `override_resource` / `override_data` | Ghi đè một đối tượng cụ thể trong test. |

Ví dụ đơn giản:

```hcl
variables {
  environment   = "dev"
  instance_type = "t3.small"
}

run "valid_configuration" {
  command = plan

  assert {
    condition     = output.environment == "dev"
    error_message = "Module phải công bố đúng environment đã truyền vào."
  }
}
```

Test file truyền `environment` và `instance_type` vào module đang được kiểm thử. `run` yêu cầu Terraform lập plan, sau đó assertion kiểm tra output `environment`.

Các output trong test được tham chiếu bằng `output.<output_name>`. Resource và data source có thể được tham chiếu bằng resource address tương ứng trong cấu hình module.

## 4. Truyền biến ở cấp file và cấp run

`variables` ở cấp file giúp khai báo bộ input dùng chung. Điều này hữu ích khi nhiều test run cần cùng một môi trường cơ sở.

```hcl
variables {
  environment = "staging"
  aws_region  = "ap-southeast-1"
  vpc_cidr    = "10.20.0.0/16"
}

run "network_plan" {
  command = plan
}

run "application_plan" {
  command = plan
}
```

Hai run dùng cùng các biến ở cấp file. Nếu một run cần input khác, khai báo `variables` bên trong run:

```hcl
variables {
  environment = "staging"
  aws_region  = "ap-southeast-1"
  instance_type = "t3.small"
}

run "small_application" {
  command = plan
}

run "larger_application" {
  command = plan

  variables {
    instance_type = "t3.medium"
  }

  assert {
    condition     = output.instance_type == "t3.medium"
    error_message = "Run này phải dùng instance type đã ghi đè."
  }
}
```

Trong ví dụ, run `larger_application` ghi đè `instance_type` của cấp file. Những biến không được ghi đè tiếp tục dùng giá trị chung.

### Test variables không phải variable declarations

File `.tftest.hcl` chỉ truyền giá trị cho input variables mà module đã khai báo trong `variables.tf`. Nó không thay thế việc định nghĩa `type`, `description`, `default`, `validation` hoặc contract đầu vào của module.

Ví dụ module có:

```hcl
variable "environment" {
  type = string
}

variable "instance_type" {
  type = string
}
```

Test file truyền giá trị:

```hcl
variables {
  environment   = "dev"
  instance_type = "t3.small"
}
```

Nếu tên biến sai hoặc kiểu dữ liệu không tương thích, Terraform sẽ báo lỗi khi đánh giá test. Test nên truyền rõ các biến quan trọng để không vô tình phụ thuộc vào default mà consumer production không sử dụng.

## 5. Viết assertion cho output của module

Assertion nên kiểm tra hành vi có ý nghĩa đối với consumer, không chỉ xác nhận một output tồn tại. Ví dụ module application công bố tên service, environment và danh sách subnet:

```hcl
run "outputs_match_inputs" {
  command = plan

  variables {
    environment = "dev"
    project     = "orders"
    subnet_ids  = ["subnet-a", "subnet-b"]
  }

  assert {
    condition     = output.service_name == "orders-dev"
    error_message = "service_name phải ghép project và environment theo quy ước."
  }

  assert {
    condition     = output.environment == "dev"
    error_message = "Output environment phải giữ đúng giá trị đầu vào."
  }

  assert {
    condition     = length(output.subnet_ids) == 2
    error_message = "Module phải công bố đủ hai subnet được truyền vào."
  }
}
```

Assertion này bảo vệ public output contract. Nếu module đổi cách tạo resource bên trong nhưng output vẫn đáp ứng các điều kiện, consumer có thể tiếp tục sử dụng mà không cần biết implementation đã thay đổi.

### Kiểm tra output map theo key

Nếu output là map, kiểm tra key và giá trị theo ý nghĩa:

```hcl
run "subnet_map_has_required_keys" {
  command = plan

  variables {
    subnet_ids = {
      app_a = "subnet-aaa"
      app_b = "subnet-bbb"
    }
  }

  assert {
    condition     = contains(keys(output.private_subnet_ids), "app_a")
    error_message = "Output phải có key app_a."
  }

  assert {
    condition     = output.private_subnet_ids["app_b"] == "subnet-bbb"
    error_message = "Key app_b phải giữ đúng subnet ID được truyền vào."
  }
}
```

Với output collection, kiểm tra số lượng, tập key và giá trị quan trọng. Tránh kiểm tra thứ tự list nếu thứ tự không phải một phần của contract.

## 6. Assertion cho thuộc tính resource

Test có thể kiểm tra thuộc tính resource trong plan. Điều này giúp xác nhận input được truyền đúng tới resource block.

Ví dụ module khai báo:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = {
    Environment = var.environment
    Project     = var.project
  }
}
```

Test:

```hcl
run "instance_configuration_is_correct" {
  command = plan

  variables {
    ami_id        = "ami-0123456789abcdef0"
    instance_type = "t3.small"
    subnet_id     = "subnet-0123456789abcdef0"
    environment   = "dev"
    project       = "orders"
  }

  assert {
    condition     = aws_instance.application.instance_type == "t3.small"
    error_message = "Instance phải sử dụng instance_type được test truyền vào."
  }

  assert {
    condition     = aws_instance.application.tags["Environment"] == "dev"
    error_message = "Resource phải được gắn đúng environment tag."
  }
}
```

`command = plan` cho phép kiểm tra giá trị dự kiến mà không cần tạo instance thật. Nếu thuộc tính chỉ có sau apply hoặc do provider tính toán, giá trị có thể unknown; khi đó cần mock hoặc một test integration phù hợp.

### Kiểm tra số lượng resource

Với resource dùng `for_each`, có thể kiểm tra từng instance hoặc output tổng hợp. Nếu cần xác nhận số lượng, module nên công bố output có ý nghĩa hoặc kiểm tra collection theo address phù hợp. Hãy tránh phụ thuộc vào chi tiết nội bộ nếu mục tiêu là bảo vệ contract công khai.

## 7. Kiểm tra input hợp lệ

Module nên định nghĩa input contract rõ ràng bằng type constraint và validation. Test cần chứng minh các input hợp lệ được chấp nhận.

Ví dụ module:

```hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment phải là dev, staging hoặc production."
  }
}

variable "replicas" {
  description = "Số instance ứng dụng"
  type        = number

  validation {
    condition     = var.replicas >= 1 && var.replicas <= 10
    error_message = "replicas phải nằm trong khoảng từ 1 đến 10."
  }
}
```

Test với input hợp lệ:

```hcl
run "accepts_valid_inputs" {
  command = plan

  variables {
    environment = "staging"
    replicas    = 3
  }

  assert {
    condition     = output.environment == "staging"
    error_message = "Module phải giữ environment staging."
  }

  assert {
    condition     = output.replica_count == 3
    error_message = "Module phải công bố đúng số replica."
  }
}
```

Test này xác nhận input hợp lệ đi qua module và tạo output đúng. Để kiểm tra module từ chối input sai, dùng `expect_failures`.

## 8. Kiểm tra input không hợp lệ bằng `expect_failures`

Một test âm cần chứng minh đúng validation hoặc condition được kỳ vọng đã thất bại. Nếu chỉ đặt input sai mà không khai báo `expect_failures`, Terraform Test xem lỗi là test thất bại ngoài dự kiến.

Ví dụ `environment` không được phép có giá trị `qa`:

```hcl
run "rejects_unknown_environment" {
  command = plan

  variables {
    environment = "qa"
    replicas    = 2
  }

  expect_failures = [
    var.environment,
  ]
}
```

`expect_failures` nêu đối tượng mà test mong đợi phát sinh failure. Với variable validation, tham chiếu đến biến bị vi phạm. Nếu validation không thất bại, hoặc một lỗi không mong muốn khác xảy ra trước đó, test không đạt như mong đợi.

### Kiểm tra precondition

Giả sử resource chỉ được tạo khi encryption bật trong production:

```hcl
resource "aws_db_instance" "application" {
  identifier        = var.identifier
  engine            = "postgres"
  instance_class    = var.instance_class
  allocated_storage = 20
  storage_encrypted = var.storage_encrypted

  lifecycle {
    precondition {
      condition     = var.environment != "production" || var.storage_encrypted
      error_message = "Production bắt buộc bật storage_encrypted."
    }
  }
}
```

Test mong đợi precondition thất bại:

```hcl
run "rejects_unencrypted_production_database" {
  command = plan

  variables {
    environment      = "production"
    storage_encrypted = false
    identifier       = "orders-prod"
    instance_class   = "db.t3.small"
  }

  expect_failures = [
    aws_db_instance.application,
  ]
}
```

Đối tượng được liệt kê phải tương ứng với điều kiện dự kiến thất bại. Khi viết test cho precondition, hãy xác nhận diagnostic được gắn với resource/data source đúng, không chỉ đơn giản mong đợi bất kỳ lỗi nào.

## 9. Tách test case theo hành vi

Không nên gom mọi assertion và mọi bộ biến vào một run quá lớn. Mỗi run nên có một mục tiêu dễ hiểu.

Ví dụ test file:

```hcl
run "development_defaults" {
  command = plan

  variables {
    environment = "dev"
    replicas    = 1
  }

  assert {
    condition     = output.replica_count == 1
    error_message = "Development mặc định cần một replica."
  }
}

run "production_requires_encryption" {
  command = plan

  variables {
    environment       = "production"
    replicas          = 3
    storage_encrypted = false
  }

  expect_failures = [
    aws_db_instance.application,
  ]
}

run "production_accepts_encryption" {
  command = plan

  variables {
    environment       = "production"
    replicas          = 3
    storage_encrypted = true
  }

  assert {
    condition     = output.storage_encrypted
    error_message = "Production phải công bố trạng thái encryption đã bật."
  }
}
```

Các run mô tả ba hành vi độc lập: default dev, từ chối production không mã hóa và chấp nhận production đã mã hóa. Cấu trúc này giúp báo cáo test chỉ ra kịch bản nào cần sửa.

## 10. Kiểm thử với mock provider

Terraform 1.7 trở lên hỗ trợ mock provider trong Terraform Test. Mock provider mô phỏng phản hồi provider để test không cần gọi cloud API hoặc tạo resource thật. Terraform tự tạo giá trị giả cho nhiều thuộc tính; có thể khai báo giá trị mặc định để test có kết quả xác định.

Ví dụ:

```hcl
mock_provider "aws" {
  mock_resource "aws_vpc" {
    defaults = {
      id = "vpc-test-123456"
    }
  }
}

run "creates_expected_network_configuration" {
  command = plan

  variables {
    vpc_cidr = "10.50.0.0/16"
  }

  assert {
    condition     = aws_vpc.main.cidr_block == "10.50.0.0/16"
    error_message = "VPC phải dùng CIDR được truyền vào."
  }

  assert {
    condition     = output.network_id == "vpc-test-123456"
    error_message = "Output network_id phải phản ánh ID từ mock provider."
  }
}
```

Mock provider thay thế provider thật trong test. `mock_resource` đặt giá trị mặc định cho thuộc tính resource để assertion không phụ thuộc vào giá trị ngẫu nhiên được sinh tự động.

### Mock data source

Data source cũng có thể được mô phỏng:

```hcl
mock_provider "aws" {
  mock_data "aws_ami" {
    defaults = {
      id           = "ami-test-123456"
      architecture = "x86_64"
    }
  }
}

run "uses_approved_ami_lookup" {
  command = plan

  variables {
    ami_owner_id     = "111122223333"
    ami_name_pattern = "approved-app-*"
  }

  assert {
    condition     = data.aws_ami.application.id == "ami-test-123456"
    error_message = "Module phải sử dụng AMI được data source trả về."
  }
}
```

Mock data source giúp kiểm tra cách module tiêu thụ dữ liệu. Nó không chứng minh truy vấn thực tế của provider trả về đúng AMI hoặc cloud account có quyền đọc AMI.

### Khi nào cần giá trị mock xác định?

Nên định nghĩa `defaults` khi assertion phụ thuộc vào:

- ID hoặc ARN được provider tạo.
- Endpoint hoặc DNS name.
- Thuộc tính computed dùng làm input cho resource khác.
- Giá trị data source cần có để kiểm tra output.
- Thuộc tính có thể được mock ngẫu nhiên và làm test thiếu ổn định.

Chỉ mock các thuộc tính cần thiết. Nếu mock quá nhiều dữ liệu, test có thể vô tình kiểm tra fixture thay vì hành vi module.

## 11. Dùng `override_resource` và `override_data`

Khi cần thay đổi phản hồi của một đối tượng cụ thể trong một test, có thể dùng override block.

Ví dụ override data source:

```hcl
override_data {
  target = data.aws_ami.application

  values = {
    id           = "ami-approved-123"
    architecture = "x86_64"
  }
}

run "uses_selected_ami" {
  command = plan

  assert {
    condition     = aws_instance.application.ami == "ami-approved-123"
    error_message = "Instance phải dùng AMI được test override."
  }
}
```

Override giúp kiểm tra module với một phản hồi có kiểm soát. Nó không thay đổi cấu hình production và chỉ có hiệu lực trong test run phù hợp.

### Override resource

```hcl
override_resource {
  target = aws_vpc.main

  values = {
    id = "vpc-override-123"
  }
}

run "consumer_receives_vpc_id" {
  command = plan

  assert {
    condition     = output.network_id == "vpc-override-123"
    error_message = "Consumer output phải nhận đúng VPC ID được override."
  }
}
```

Override resource hữu ích khi kiểm tra cách module truyền thuộc tính đã có hoặc kết quả của dependency. Hãy nhớ test này không xác nhận resource thật có thể được tạo với ID đó.

## 12. Mock provider không thay thế integration test

Mock test tập trung vào logic module: biến được truyền đúng, resource arguments đúng, output đúng và điều kiện được đánh giá đúng. Nó không xác nhận mọi hành vi bên ngoài của provider.

Mock không chứng minh:

- Cloud API chấp nhận request.
- Credential có quyền thực tế.
- Quota và service limits đủ.
- Resource có thể được tạo trong region/account mục tiêu.
- Network connectivity hoặc DNS hoạt động thật.
- Provider đọc đúng remote object và xử lý eventual consistency.

Vì vậy, module quan trọng thường có nhiều lớp test:

| Lớp | Mục tiêu | Môi trường |
| --- | --- | --- |
| Static checks | Format, syntax, type và cấu hình hợp lệ. | Local/CI, không cần cloud. |
| Mock-based Terraform Test | Input/output contract và logic plan. | Mock provider, không tạo cloud resource. |
| Integration test | Kiểm tra provider/API và tương tác giữa resource. | Account/project test cô lập. |
| Acceptance/operational test | Kiểm tra hành vi dịch vụ sau triển khai. | Môi trường integration hoặc staging. |

Không nên dùng một test apply vào production để thay thế các lớp kiểm thử rẻ và an toàn hơn.

## 13. Phân biệt `command = plan` và `command = apply`

Trong run block, `command` xác định Terraform thực hiện plan hay apply.

```hcl
run "plan_only" {
  command = plan
}
```

`plan` thường phù hợp cho unit/contract test vì kiểm tra được các giá trị dự kiến mà không tạo hoặc cập nhật resource thật. Tuy nhiên, plan có thể gọi data source và provider thật nếu không dùng mock.

```hcl
run "apply_in_test_environment" {
  command = apply
}
```

`apply` thực hiện thao tác provider. Nếu dùng provider thật, test có thể tạo, cập nhật hoặc xóa hạ tầng. Chỉ dùng trong account/project test cô lập, có quota, quyền và cleanup rõ ràng. Không chạy test apply với credential production chỉ để kiểm tra output đơn giản.

### Chọn lệnh theo mục tiêu

- Kiểm tra input/output và resource arguments: ưu tiên `plan` với mock provider.
- Kiểm tra validation/precondition thất bại: thường dùng `plan` và `expect_failures`.
- Kiểm tra behavior cần giá trị sau apply: cân nhắc mock apply hoặc integration apply trong môi trường cô lập.
- Kiểm tra dịch vụ thật: dùng integration/acceptance test ngoài phạm vi mock.

## 14. Kiểm tra nhiều kịch bản với run blocks

Một module nên có test case đại diện cho các nhóm input và hành vi quan trọng. Không cần liệt kê mọi tổ hợp có thể có; hãy chọn các biên và tình huống rủi ro cao.

Ví dụ ma trận:

| Kịch bản | Input chính | Kết quả mong đợi |
| --- | --- | --- |
| Dev nhỏ | `environment=dev`, `replicas=1` | Plan hợp lệ, output giữ đúng input. |
| Staging HA | `environment=staging`, `replicas=2` | Có đủ subnet và replica. |
| Production an toàn | `environment=production`, `encryption=true` | Plan hợp lệ và encryption bật. |
| Production không mã hóa | `environment=production`, `encryption=false` | Precondition thất bại. |
| Environment không hợp lệ | `environment=qa` | Variable validation thất bại. |
| Replicas vượt giới hạn | `replicas=20` | Variable validation thất bại. |
| Thiếu subnet | `subnet_ids=[]` | Input contract hoặc precondition ở đúng tầng thất bại. |

### Kiểm tra biên

Với `replicas` từ 1 đến 10, nên test các giá trị 1, 10 và một giá trị ngoài miền như 0 hoặc 11. Với list subnet cần ít nhất hai phần tử, test 1 phần tử và 2 phần tử. Boundary tests thường phát hiện lỗi điều kiện `>=`/`>` hoặc `<=`/`<`.

## 15. Sử dụng kết quả của run trước

Trong một test file, các run block được thực hiện theo thứ tự khai báo. Một run sau có thể tham chiếu output từ run trước bằng `run.<run_name>.<output_name>` khi cần dùng kết quả của một setup run.

Ví dụ minh họa:

```hcl
run "create_test_network" {
  command = apply

  variables {
    environment = "test"
    vpc_cidr    = "10.70.0.0/16"
  }
}

run "application_uses_test_network" {
  command = plan

  variables {
    network_id = run.create_test_network.network_id
  }

  assert {
    condition     = output.network_id == run.create_test_network.network_id
    error_message = "Application phải sử dụng network ID do setup run công bố."
  }
}
```

Đây là mẫu cho test có quan hệ giữa các run. Run setup dùng `apply` có thể tạo tài nguyên thật nếu không sử dụng mock provider hoặc môi trường giả lập phù hợp. Chỉ dùng pattern này khi vòng đời test, state và cleanup đã được thiết kế rõ. Với kiểm thử đơn giản, truyền giá trị cố định hoặc dùng mock thường dễ hiểu và ít rủi ro hơn.

## 16. Assertion nên kiểm tra hành vi, không kiểm tra implementation tùy tiện

Một assertion tốt gắn với cam kết mà module công bố cho consumer. Ví dụ:

- Output `network_id` phải là ID mạng được sử dụng.
- Production phải bật encryption.
- Map subnet phải có các key logic đã công bố.
- Tên service phải tuân theo naming contract.
- Input sai phải bị từ chối bằng validation hoặc precondition tương ứng.

Tránh assertion quá chặt vào chi tiết dễ thay đổi nếu đó không phải contract:

- Tên local variable nội bộ.
- Số lượng resource phụ trợ không có ý nghĩa với consumer.
- Thứ tự collection không được cam kết.
- Giá trị computed ngẫu nhiên từ mock provider.
- Cấu trúc module con chỉ là implementation detail.

Nếu module cam kết một số thuộc tính resource vì đây là hành vi vận hành quan trọng, test trực tiếp các thuộc tính đó. Nhưng với public module, ưu tiên kiểm tra output và input contract trước.

## 17. Test output nhạy cảm và thông tin bí mật

Terraform Test có thể hiển thị diagnostic và kết quả trong terminal/CI log. Không truyền secret production vào test file hoặc ghi secret trực tiếp vào assertion message.

Ví dụ kiểm tra metadata của secret:

```hcl
run "publishes_secret_reference" {
  command = plan

  assert {
    condition     = can(regex("^arn:aws:secretsmanager:", output.database_secret_arn))
    error_message = "Module phải công bố ARN của secret, không công bố secret value."
  }
}
```

Assertion này kiểm tra module công bố reference có định dạng mong đợi. Nó không đọc hoặc xác minh secret value. Ưu tiên mock/reference giả cho test; nếu integration test cần credential, cấp qua secret manager hoặc workload identity và bảo vệ log/artifact.

`sensitive = true` che giá trị trong một số đầu ra Terraform nhưng không loại bỏ nó khỏi state hoặc plan. Test không nên làm lộ giá trị nhạy cảm chỉ để chứng minh một output tồn tại.

## 18. Đưa Terraform Test vào CI

CI nên chạy các kiểm tra nhanh trước, sau đó chạy Terraform Test với provider mock nếu phù hợp. Một pipeline đơn giản:

```yaml
name: Terraform module tests

on:
  pull_request:

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Setup Terraform
        uses: hashicorp/setup-terraform@v3

      - name: Terraform init
        run: terraform init -backend=false -lockfile=readonly

      - name: Format check
        run: terraform fmt -check -recursive

      - name: Validate
        run: terraform validate

      - name: Terraform tests
        run: terraform test
```

Đây là mẫu minh họa; workflow thực tế cần ghim phiên bản action theo chính sách repository, cấu hình Terraform version và khởi tạo provider/module phù hợp. Không cấp production credential cho job unit test dùng mock provider.

### Tách unit test và integration test

Unit test có thể chạy trên mọi pull request với mock provider và không cần quyền cloud. Integration test nên chạy ở account/project riêng, có approval hoặc trigger phù hợp và cleanup. Không để test chạy song song trên cùng state hoặc cùng resource name nếu chúng có thể xung đột.

### Đọc kết quả test

Khi một assertion thất bại, xác định:

1. Run nào thất bại?
2. Input nào được truyền vào run đó?
3. Assertion nào không đạt?
4. Giá trị thực tế khác mong đợi ở đâu?
5. Đây là lỗi module, lỗi fixture/mock hay lỗi provider/API?
6. Có test nào khác phụ thuộc vào giả định bị thay đổi không?

Không sửa assertion để làm test xanh nếu hành vi module chưa đáp ứng contract. Nếu contract thay đổi có chủ đích, cập nhật tài liệu và test cùng lúc.

## 19. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Test báo thiếu input variable | Test không truyền biến bắt buộc và module không có default. | Thêm biến ở cấp file hoặc run tương ứng. |
| Run dùng sai giá trị | Nhầm phạm vi biến chung và biến ghi đè. | Kiểm tra `variables` cấp file và trong run; chỉ override giá trị cần khác. |
| Assertion không tìm thấy output | Output name sai hoặc module chưa công bố output. | Đối chiếu output contract trong module. |
| Assertion luôn unknown | Thuộc tính chỉ biết sau apply hoặc mock chưa đặt giá trị. | Dùng mock defaults, thay assertion hoặc integration test phù hợp. |
| Negative test thất bại ngoài dự kiến | Không khai báo `expect_failures` đúng đối tượng hoặc lỗi phát sinh ở chỗ khác. | Xác định diagnostic và tham chiếu chính xác variable/resource cần fail. |
| Mock test không ổn định | Assertion phụ thuộc computed value được mock ngẫu nhiên. | Khai báo `mock_resource`/`mock_data` defaults. |
| Test tạo tài nguyên cloud ngoài ý muốn | Run dùng `command = apply` với provider thật. | Chuyển sang `plan`/mock hoặc dùng account test cô lập. |
| Test dùng nhầm credential production | CI job kế thừa credential rộng từ runner. | Tách job mock khỏi job integration và không cấp production identity. |
| Test quá phụ thuộc implementation | Assertion kiểm tra tên local hoặc cấu trúc nội bộ. | Kiểm tra public output và hành vi consumer cần. |
| Terraform Test không nhận file | File sai extension hoặc không nằm ở root/tests. | Dùng `.tftest.hcl` và đặt đúng vị trí được Terraform tìm kiếm. |
| Plan test vẫn gọi API | Không dùng mock provider hoặc data source thật được cấu hình. | Dùng mock/override hoặc môi trường test có quyền giới hạn. |

## 20. Quy trình thiết kế test cho một module

1. **Xác định contract:** input nào bắt buộc, output nào quan trọng và điều kiện nào phải đúng?
2. **Chọn kịch bản:** input hợp lệ, input biên, input sai và môi trường đặc biệt.
3. **Tạo test file:** đặt `.tftest.hcl` trong root hoặc thư mục `tests/`.
4. **Truyền biến chung:** dùng `variables` cấp file cho cấu hình cơ sở.
5. **Ghi đè theo run:** dùng `variables` bên trong run cho từng kịch bản.
6. **Chọn command:** ưu tiên `plan` cho logic và contract; dùng `apply` chỉ khi cần và có môi trường an toàn.
7. **Viết assertion:** kiểm tra output, resource argument và điều kiện quan trọng.
8. **Viết negative test:** dùng `expect_failures` cho validation/precondition cần thất bại.
9. **Cấu hình mock:** đặt giá trị xác định cho thuộc tính computed/data source cần kiểm tra.
10. **Kiểm tra ranh giới:** test giá trị nhỏ nhất, lớn nhất, rỗng và không hợp lệ.
11. **Chạy static checks:** fmt, validate và terraform test trong CI.
12. **Bổ sung integration:** chỉ cho hành vi cần provider/API thật và dùng account test riêng.
13. **Review test:** xác nhận assertion phản ánh contract thay vì chi tiết implementation không ổn định.

## 21. Checklist review assertion

**Input**

- Test truyền đủ biến bắt buộc chưa?
- Kiểu dữ liệu và giá trị biên đã được kiểm tra chưa?
- Có run riêng cho input hợp lệ và không hợp lệ không?
- Override theo run có chủ đích và dễ hiểu không?

**Assertion**

- Assertion có kiểm tra hành vi quan trọng của module không?
- Có kiểm tra output mà consumer thực sự sử dụng không?
- Có xác nhận resource argument quan trọng được truyền đúng không?
- Error message có nói rõ điều kiện mong đợi không?
- Có tránh phụ thuộc vào thứ tự collection hoặc giá trị mock ngẫu nhiên không?

**Failure cases**

- `expect_failures` có tham chiếu đúng đối tượng dự kiến thất bại không?
- Test có thất bại nếu điều kiện đáng lẽ sai lại được chấp nhận không?
- Có phân biệt validation, precondition và lỗi provider không?

**Provider và môi trường**

- Unit test có dùng mock provider khi phù hợp không?
- Test apply có thể tạo resource thật không?
- Integration test có account riêng, quyền giới hạn và cleanup không?
- CI job có tránh production credential không?

## Kết luận

Terraform Test giúp biến input và hành vi quan trọng của module thành các kịch bản có thể lặp lại. Dùng `variables` cấp file cho bộ dữ liệu chung, `variables` trong run để ghi đè theo tình huống, `assert` để kiểm tra output/resource và `expect_failures` để xác nhận module từ chối điều kiện sai. Mock provider và override tạo phản hồi xác định để test logic mà không gọi cloud API. Hãy ưu tiên `plan` cho kiểm tra contract, chỉ dùng `apply` trong môi trường được cô lập, và bổ sung integration test khi cần xác nhận hành vi provider thật. Assertion nên bảo vệ điều module cam kết với consumer, giúp refactor và nâng cấp mà vẫn giữ hành vi quan trọng ổn định.
