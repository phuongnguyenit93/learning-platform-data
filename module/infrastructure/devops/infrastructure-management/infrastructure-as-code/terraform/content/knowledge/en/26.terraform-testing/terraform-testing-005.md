# Kiểm thử đầu vào không hợp lệ và các trường hợp được kỳ vọng thất bại

Một bộ kiểm thử Terraform cần xác nhận cả trường hợp hợp lệ lẫn trường hợp phải bị từ chối. Ví dụ, cấu hình phải chặn môi trường không nằm trong danh sách cho phép, không tạo instance khi đầu vào vi phạm chính sách mạng và không tiếp tục khi kết quả provider không đạt một invariant bảo mật. Những trường hợp này là negative tests: kiểm thử rằng Terraform phát hiện đúng lỗi tại đúng điều kiện.

Terraform có framework kiểm thử tích hợp với file `.tftest.hcl`. Trong test, mỗi `run` block cung cấp biến đầu vào, chọn chạy `plan` hoặc `apply`, và có thể khai báo `expect_failures` để xác nhận một điều kiện cụ thể phải thất bại. Với module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, negative tests giúp chứng minh validation, precondition và postcondition bảo vệ được hạ tầng trước các đầu vào hoặc kết quả không được chấp nhận.

## Mục tiêu

Sau bài học, người học có thể:

- Phân biệt positive test và negative test trong Terraform.
- Tổ chức test file `.tftest.hcl` bằng `run` block.
- Truyền đầu vào thử nghiệm qua block `variables`.
- Dùng `expect_failures` để xác nhận validation hoặc condition phải thất bại.
- Kiểm thử variable validation, precondition và postcondition.
- Dùng mock provider để mô phỏng kết quả provider mà không tạo hạ tầng thật.
- Phân biệt lỗi được kỳ vọng với lỗi ngoài dự kiến của test harness/provider.
- Thiết kế test bao phủ cả trường hợp biên và trường hợp hợp lệ đối chứng.
- Tích hợp negative tests vào CI/CD và đọc kết quả kiểm thử chính xác.

## 1. Vì sao cần kiểm thử trường hợp thất bại?

Một cấu hình chỉ được kiểm tra bằng các đầu vào hợp lệ chưa chứng minh rằng nó từ chối đúng các trường hợp nguy hiểm. Ví dụ, một biến `environment` có thể được dùng để chọn account hoặc role triển khai. Nếu cấu hình chấp nhận nhầm `prodution` hoặc một tên tùy ý, pipeline có thể chọn sai giá trị mặc định hoặc bỏ qua một nhánh bảo vệ.

Negative test xác nhận hành vi từ chối là có chủ đích:

- Environment không hợp lệ phải bị variable validation chặn.
- CIDR hoặc kích thước resource ngoài chính sách phải bị từ chối.
- Precondition phải chặn thao tác khi giả định đầu vào không đúng.
- Postcondition phải báo lỗi nếu provider trả về kết quả không đạt yêu cầu.
- Test phải chỉ ra đúng điều kiện thất bại, thay vì chỉ báo rằng có một lỗi bất kỳ.

Một negative test tốt cần chứng minh hai điều: trường hợp không hợp lệ thực sự bị từ chối, và trường hợp hợp lệ gần kề vẫn được chấp nhận. Nếu chỉ kiểm tra trường hợp thất bại, một cấu hình luôn báo lỗi cũng có thể làm test pass nhưng không hữu dụng.

## 2. Positive test và negative test

| Loại kiểm thử | Đầu vào/tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Positive test | Environment là `development` | Plan chạy thành công. |
| Negative test | Environment là `prodution` | Variable validation thất bại. |
| Positive test | CIDR hợp lệ và không chồng lấn | Precondition đạt. |
| Negative test | CIDR nằm ngoài dải được phép | Precondition thất bại. |
| Positive test | Provider trả về instance ở private subnet | Postcondition đạt. |
| Negative test | Provider trả về instance ở public subnet | Postcondition thất bại. |

Positive test xác nhận cấu hình chấp nhận tình huống đúng. Negative test xác nhận cấu hình từ chối tình huống sai theo đúng quy tắc đã khai báo.

## 3. Terraform test framework và cấu trúc file

Terraform tích hợp framework kiểm thử từ phiên bản 1.6. Test file thường có phần mở rộng `.tftest.hcl` hoặc `.tftest.json`, thường được đặt trong thư mục `tests` của root module.

Ví dụ cấu trúc:

```text
terraform-project/
├── main.tf
├── variables.tf
├── outputs.tf
├── modules/
│   └── network/
└── tests/
    ├── inputs.tftest.hcl
    ├── preconditions.tftest.hcl
    └── postconditions.tftest.hcl
```

Terraform tìm test file trong root configuration directory và thư mục test (mặc định là `tests`). Các `run` block được thực thi tuần tự theo mặc định. Nếu không khai báo `command`, mỗi run mặc định dùng `apply`; vì vậy nên ghi rõ `command = plan` cho các test chỉ cần kiểm tra logic và không cần tạo hạ tầng.

Terraform chạy test trong ngữ cảnh test riêng với state và resource ngắn hạn. Tuy vậy, một run dùng provider thật cùng `command = apply` vẫn có thể tạo tài nguyên cloud thật và phát sinh chi phí; hãy dùng mock provider hoặc tài khoản lab cô lập khi cần.

Có thể chạy:

```bash
terraform test
```

Các thành phần quan trọng trong test file:

- `run`: định nghĩa một lần chạy test với input, command và kỳ vọng.
- `command`: chọn `plan` hoặc `apply` cho run block.
- `variables`: cung cấp giá trị biến riêng cho run đó.
- `assert`: kiểm tra điều kiện phải đúng trong một run thành công.
- `expect_failures`: khai báo các đối tượng mà test mong đợi sẽ phát sinh lỗi/điều kiện thất bại.
- `mock_provider`: mô phỏng provider và dữ liệu resource/data source trong các test cần kết quả giả lập (Terraform 1.7+).

Nên chỉ định `command` rõ ràng. Kiểm thử validation và precondition thường chỉ cần `plan`; kiểm thử postcondition phụ thuộc kết quả tạo resource có thể cần `apply`, tốt nhất kết hợp mock provider khi không cần xác minh API cloud thật.

## 4. Cách hoạt động của run block

Một run block có tên duy nhất trong test file. Nó có thể chọn command, truyền biến, khai báo assertion hoặc kỳ vọng thất bại.

Ví dụ:

```hcl
run "accept_development_environment" {
  command = plan

  variables {
    environment = "development"
  }

  assert {
    condition     = var.environment == "development"
    error_message = "Test phải sử dụng environment development."
  }
}
```

Run này chạy plan với biến `environment` là `development`, sau đó kiểm tra assertion. Trong test file HCL, `variables` là block và các giá trị được gán bên trong block đó.

Một test file có thể có nhiều run block để kiểm tra các tình huống khác nhau. Mỗi run nên có tên mô tả mục tiêu, ví dụ `reject_invalid_region` hoặc `reject_public_subnet`.

## 5. expect_failures có ý nghĩa gì?

`expect_failures` cho Terraform biết test đang chủ đích kiểm tra một hoặc nhiều đối tượng phải phát sinh failure. Thay vì coi failure đó là lỗi ngoài dự kiến, framework xem nó là kết quả mong đợi nếu đúng đối tượng được liệt kê thất bại.

Ví dụ:

```hcl
run "reject_unknown_environment" {
  command = plan

  variables {
    environment = "prodution"
  }

  expect_failures = [
    var.environment
  ]
}
```

Trong ví dụ, test mong đợi variable `environment` phát sinh lỗi validation. Nếu validation không chạy hoặc giá trị sai được chấp nhận, test sẽ thất bại vì Terraform không quan sát thấy expected failure.

`expect_failures` phải chỉ rõ đối tượng có điều kiện được mong đợi thất bại. Không dùng nó như cách nói “bất kỳ lỗi nào cũng được”. Nếu provider không khởi tạo được, file HCL sai cú pháp hoặc test harness gặp lỗi, đó không phải bằng chứng rằng validation hoạt động đúng.

Các địa chỉ thường dùng phụ thuộc vào loại điều kiện:

- `var.name` cho variable validation.
- Resource hoặc data source address cho precondition/postcondition gắn với đối tượng đó.
- Output address khi kiểm thử precondition của output.
- Địa chỉ `check` block cho assertion trong check block khi test cần xác nhận cảnh báo tương ứng.

Hãy dùng đúng địa chỉ theo cấu hình đang kiểm thử. Với module lồng nhau hoặc resource có `count`/`for_each`, địa chỉ cần phản ánh đúng phạm vi và instance liên quan.

## 6. Kiểm thử variable validation với đầu vào không hợp lệ

Variable validation thích hợp để từ chối giá trị không thuộc miền hợp lệ trước khi Terraform lập kế hoạch triển khai.

Ví dụ `variables.tf`:

```hcl
variable "environment" {
  type = string

  validation {
    condition = contains(
      ["development", "staging", "production"],
      var.environment
    )
    error_message = "environment phải là development, staging hoặc production."
  }
}

variable "instance_type" {
  type = string

  validation {
    condition     = can(regex("^t3\\.(small|medium|large)$", var.instance_type))
    error_message = "instance_type phải thuộc nhóm t3.small, t3.medium hoặc t3.large."
  }
}
```

Test file `tests/inputs.tftest.hcl`:

```hcl
run "accept_supported_environment" {
  command = plan

  variables {
    environment  = "staging"
    instance_type = "t3.small"
  }
}

run "reject_unknown_environment" {
  command = plan

  variables {
    environment  = "prodution"
    instance_type = "t3.small"
  }

  expect_failures = [var.environment]
}

run "reject_unsupported_instance_type" {
  command = plan

  variables {
    environment  = "development"
    instance_type = "m7i.large"
  }

  expect_failures = [var.instance_type]
}
```

Run đầu tiên là positive test, xác nhận một environment hợp lệ được chấp nhận. Hai run còn lại là negative tests, xác nhận đúng biến bị từ chối.

Nếu test có nhiều biến bắt buộc khác, hãy cung cấp các giá trị hợp lệ cho chúng trong negative run. Như vậy, test sẽ tập trung vào biến đang được kiểm tra thay vì thất bại do thiếu input không liên quan.

## 7. Kiểm thử precondition

Precondition xác minh giả định trước khi Terraform thực hiện thao tác tương ứng. Có thể kiểm thử nó bằng cách truyền input không thỏa mãn điều kiện và mong đợi resource hoặc data source chứa precondition thất bại.

Ví dụ cấu hình:

```hcl
variable "allow_public_subnet" {
  type    = bool
  default = false
}

resource "terraform_data" "network_guard" {
  input = var.allow_public_subnet

  lifecycle {
    precondition {
      condition     = var.allow_public_subnet == false
      error_message = "Workload này không được triển khai vào public subnet."
    }
  }
}
```

Test file:

```hcl
run "reject_public_subnet" {
  command = plan

  variables {
    allow_public_subnet = true
  }

  expect_failures = [
    terraform_data.network_guard
  ]
}

run "accept_private_subnet" {
  command = plan

  variables {
    allow_public_subnet = false
  }
}
```

Negative test xác nhận precondition trên `terraform_data.network_guard` thất bại khi input bật public subnet. Positive test xác nhận input được phép không bị chặn.

Trong hệ thống thật, điều kiện có thể kiểm tra CIDR, region, account, encryption requirement hoặc một giả định từ dependency. Chọn resource address đúng với nơi precondition được khai báo.

## 8. Kiểm thử postcondition với mock provider

Postcondition xác minh kết quả sau khi provider đọc hoặc tạo đối tượng. Để kiểm thử kết quả không đạt yêu cầu mà không tạo resource cloud thật, có thể dùng mock provider của Terraform test framework (Terraform 1.7+).

Ví dụ root configuration `main.tf`:

```hcl
terraform {
  required_version = ">= 1.7.0"

  required_providers {
    aws = {
      source = "hashicorp/aws"
    }
  }
}

variable "ami_id" {
  type = string
}

variable "private_subnet_id" {
  type = string
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
  subnet_id     = var.private_subnet_id

  lifecycle {
    postcondition {
      condition     = self.private_ip != ""
      error_message = "Instance phải có private IP sau khi tạo."
    }
  }
}
```

Test file:

```hcl
mock_provider "aws" {
  # Giá trị computed được cung cấp trong apply để postcondition
  # chỉ được đánh giá sau khi mock resource trả kết quả.
  override_during = apply

  mock_resource "aws_instance" {
    defaults = {
      private_ip = ""
    }
  }
}

run "reject_instance_without_private_ip" {
  command = apply

  variables {
    ami_id           = "ami-test"
    private_subnet_id = "subnet-test"
  }

  expect_failures = [
    aws_instance.application
  ]
}
```

Mock provider trả về `private_ip` rỗng. Postcondition của resource không đạt và test mong đợi resource address `aws_instance.application` phát sinh failure.

Mock provider giúp kiểm thử logic của cấu hình mà không cần gọi API tạo EC2 thật. Nó không chứng minh provider thật sẽ trả đúng dữ liệu, IAM có quyền phù hợp hoặc dịch vụ cloud hoạt động như kỳ vọng. Những điều đó cần integration test riêng trong môi trường được kiểm soát.

## 9. Kiểm thử nhiều điều kiện thất bại

Không nên liệt kê nhiều variable/resource/data source trong `expect_failures` của cùng một run khi kiểm thử validation, precondition hoặc postcondition. Các điều kiện này thường dừng quá trình thực thi ngay khi một điều kiện thất bại, nên Terraform có thể không đánh giá các đối tượng còn lại. Với các loại điều kiện chặn này, hãy kiểm tra một checkable object trong mỗi run.

`check` block là ngoại lệ: assertion của nó phát warning và không dừng toàn bộ workflow, vì vậy một run có thể mong đợi nhiều check block cùng thất bại.

```hcl
run "reject_unknown_environment" {
  command = plan

  variables {
    environment = "unknown"
    region      = "ap-southeast-1"
    instance_type = "t3.small"
  }

  expect_failures = [var.environment]
}
```

Nếu cần kiểm tra region, tạo một run riêng:

Giả sử root configuration có biến `region` với custom validation cho danh sách region được phép và các biến bắt buộc khác đã có giá trị hợp lệ.

```hcl
run "reject_unsupported_region" {
  command = plan

  variables {
    environment = "development"
    region      = "moon-1"
    instance_type = "t3.small"
  }

  expect_failures = [var.region]
}
```

Thực hành này giúp mỗi negative test có một nguyên nhân chính và một địa chỉ failure rõ ràng:

- `reject_unknown_environment`.
- `reject_unsupported_region`.
- `reject_public_subnet`.
- `reject_unencrypted_database`.

Giả sử cấu hình khai báo hai check block có tên `deployment_region` và `ami_policy`. Với `check` block, có thể liệt kê nhiều check address:

```hcl
run "report_multiple_advisory_checks" {
  command = plan

  variables {
    region = "moon-1"
  }

  expect_failures = [
    check.deployment_region,
    check.ami_policy
  ]
}
```

Chỉ dùng nhiều địa chỉ khi chúng thực sự là `check` blocks có thể được đánh giá trong cùng run. Với variable validation, precondition và postcondition, tách run theo từng checkable object.

## 10. Kiểm thử check block và phân biệt warning với error

`check` block thường phát warning khi assertion không đạt, trong khi variable validation, precondition và postcondition có thể tạo lỗi chặn workflow. Đây là khác biệt quan trọng khi viết negative test.

Ví dụ:

```hcl
check "deployment_region" {
  assert {
    condition     = var.region == "ap-southeast-1"
    error_message = "Region không nằm trong vùng triển khai được khuyến nghị."
  }
}
```

Nếu mục tiêu là kiểm tra cảnh báo, test cần xác nhận đúng `check` object được kỳ vọng thất bại theo khả năng của phiên bản Terraform đang dùng. Không coi warning từ `check` block tương đương với lỗi validation hoặc postcondition. Nếu yêu cầu là phải chặn triển khai, dùng cơ chế tạo lỗi phù hợp như variable validation, precondition hoặc postcondition.

Khi viết test, ghi rõ mức enforcement cần đạt:

- **Advisory:** cảnh báo để người vận hành xem xét.
- **Blocking:** không cho phép run tiếp tục khi invariant không đạt.

Không chuyển một chính sách bắt buộc thành check warning rồi xem test thành công là đủ.

## 11. expect_failures không thay thế assert

`expect_failures` xác nhận một đối tượng phải phát sinh failure. `assert` xác nhận một biểu thức phải đúng trong một run không thất bại.

Ví dụ positive assertion:

```hcl
run "accept_private_network" {
  command = plan

  variables {
    environment = "development"
  }

  assert {
    condition     = var.environment == "development"
    error_message = "Environment của test phải là development."
  }
}
```

Ví dụ negative expectation:

```hcl
run "reject_invalid_network" {
  command = plan

  variables {
    cidr_block = "not-a-cidr"
  }

  expect_failures = [var.cidr_block]
}
```

Không dùng `assert` để mong Terraform thất bại ở một validation đã chặn plan: khi run dừng trước assertion, test không đạt mục tiêu kiểm tra. Ngược lại, không dùng `expect_failures` cho một kết quả thành công mà chỉ cần so sánh output.

## 12. Phân biệt expected failure với lỗi ngoài dự kiến

Một negative test chỉ có giá trị nếu failure đến từ đúng điều kiện được kiểm tra. Các lỗi sau không được nhầm với expected failure:

- File HCL hoặc test file sai cú pháp.
- Provider plugin không cài được hoặc version constraint không hợp lệ.
- Thiếu credentials hoặc credentials hết hạn.
- Backend không truy cập được hoặc state lock bị giữ.
- Data source không đọc được do mạng/API/permission.
- Test dùng sai resource address trong `expect_failures`.
- Một biến bắt buộc khác bị thiếu và làm run thất bại trước điều kiện mục tiêu.

Nếu test mong đợi `var.environment` thất bại nhưng run thực tế dừng vì không khởi tạo được provider, test phải được xem là failed. Không nới `expect_failures` thành một danh sách rộng để che giấu lỗi môi trường.

`expect_failures` chỉ áp dụng cho custom conditions của đối tượng được chỉ định. Nó không biến lỗi cú pháp, lỗi cài provider, lỗi backend hoặc lỗi chuyển đổi kiểu dữ liệu thành kết quả được chấp nhận. Ví dụ, nếu biến yêu cầu `bool` nhưng test truyền chuỗi, Terraform báo lỗi type constraint; đó không phải custom validation failure mà `expect_failures` có thể xác nhận.

Kỳ vọng thất bại cũng chỉ áp dụng cho operation được chọn trong `command`:

- Nếu `command = plan`, Terraform chỉ kỳ vọng custom condition thất bại trong plan.
- Nếu `command = apply` nhưng condition đã thất bại ngay ở plan, run không thể tiếp tục tới apply và test sẽ thất bại tổng thể dù địa chỉ có trong `expect_failures`.
- Chỉ dùng `command = apply` khi điều kiện cần kiểm tra phụ thuộc vào computed attribute mà Terraform chỉ biết sau khi provider tạo resource.

Vì vậy, ưu tiên `command = plan` cho phần lớn negative tests. Với postcondition chỉ đánh giá được sau create, dùng mock provider và `command = apply`, đồng thời bảo đảm mock trả computed value ở apply.

## 13. Dùng mock provider đúng mục đích

Mock provider hữu ích khi cần kiểm soát giá trị provider trả về, đặc biệt với computed attributes chỉ xuất hiện sau apply.

Có thể dùng mock để:

- Mô phỏng thuộc tính resource đạt hoặc không đạt postcondition.
- Trả về data source values có chủ đích để kiểm tra nhánh logic.
- Kiểm thử cấu hình mà không tạo tài nguyên cloud.
- Làm test lặp lại được mà không phụ thuộc API hoặc tài khoản thật.

Giới hạn:

- Mock không kiểm tra IAM, quota, network hoặc API thật.
- Mock có thể không phản ánh đầy đủ hành vi provider thực.
- Giá trị mặc định giả lập cần phù hợp schema và loại thuộc tính.
- Test có mock không thay thế integration test với provider thật.

Mock provider và `mock_resource`/`mock_data` được hỗ trợ trong Terraform 1.7 trở lên. Nếu dự án dùng phiên bản thấp hơn, cần chọn phương án test phù hợp hoặc nâng phiên bản theo quy trình quản lý runtime.

## 14. Kiểm thử các giá trị biên

Không chỉ kiểm thử một giá trị sai tùy ý. Hãy chọn giá trị biên gần với miền hợp lệ vì chúng dễ bộc lộ lỗi logic.

Ví dụ với biến số lượng instance:

| Trường hợp | Giá trị | Kết quả mong đợi |
| --- | --- | --- |
| Giá trị nhỏ nhất hợp lệ | `1` | Chấp nhận |
| Giá trị lớn nhất hợp lệ | `10` | Chấp nhận |
| Thấp hơn miền | `0` | Từ chối |
| Cao hơn miền | `11` | Từ chối |
| Giá trị âm | `-1` | Từ chối |

Ví dụ variable validation:

```hcl
variable "instance_count" {
  type = number

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 10
    error_message = "instance_count phải nằm trong khoảng từ 1 đến 10."
  }
}
```

Test nên có run riêng cho `0`, `11` và `-1`, cùng positive runs cho `1` và `10`. Cách này xác nhận cả hai biên và các giá trị ngay bên ngoài miền cho phép.

## 15. Kiểm thử input có kiểu dữ liệu và nullability

Terraform kiểm tra type constraint trước khi nhiều điều kiện validation có thể chạy. Vì vậy, cần phân biệt:

- Giá trị đúng kiểu nhưng vi phạm validation.
- Giá trị sai kiểu hoặc không thể chuyển đổi.
- Giá trị `null` khi biến cho phép hoặc không cho phép null.
- Collection rỗng hoặc object thiếu thuộc tính bắt buộc.

Ví dụ:

```hcl
variable "subnets" {
  type = list(string)

  validation {
    condition     = length(var.subnets) > 0
    error_message = "Phải cung cấp ít nhất một subnet ID."
  }
}
```

Negative test có thể dùng list rỗng để xác nhận validation:

```hcl
run "reject_empty_subnet_list" {
  command = plan

  variables {
    subnets = []
  }

  expect_failures = [var.subnets]
}
```

Nếu cung cấp một giá trị sai kiểu, Terraform có thể báo lỗi type conversion trước khi validation được đánh giá. Test cho trường hợp đó cần mô tả rõ đang kiểm tra type constraint hay custom validation; không kỳ vọng `var.subnets` custom validation thất bại nếu Terraform chưa tới bước đó.

## 16. Tổ chức test suite theo quy tắc

Với module lớn, nên nhóm test theo loại điều kiện và invariant:

```text
tests/
├── valid-inputs.tftest.hcl
├── invalid-inputs.tftest.hcl
├── preconditions.tftest.hcl
├── postconditions.tftest.hcl
└── module-contracts.tftest.hcl
```

Một quy ước tốt:

- Tên test nêu rõ hành vi mong đợi, ví dụ `reject_unknown_environment`.
- Mỗi run kiểm tra một mục tiêu chính.
- Cung cấp giá trị hợp lệ cho tất cả input không liên quan.
- Dùng `command = plan` khi không cần thực hiện thao tác apply.
- Dùng mock cho computed result và postcondition cần kiểm soát.
- Có positive test đối chứng cho từng negative rule quan trọng.
- Đặt `error_message` đủ rõ để người đọc hiểu chính sách.
- Không phụ thuộc vào thứ tự ngẫu nhiên hoặc tài nguyên cloud dùng chung.

## 17. Chạy Terraform tests trong CI/CD

CI nên chạy test suite trước bước tạo plan triển khai môi trường thật.

Một pipeline đơn giản:

```mermaid
flowchart TD
    A[Pull request] --> B[terraform fmt -check]
    B --> C[terraform init]
    C --> D[terraform validate]
    D --> E[terraform test]
    E --> F{Tests pass?}
    F -->|No| G[Fail CI and report test]
    F -->|Yes| H[Create deployment plan]
    H --> I[Review and approval]
    I --> J[Apply approved plan]
```

Các lưu ý:

- Chạy test với đúng Terraform version mà dự án hỗ trợ.
- Dùng provider mocks cho logic cần kiểm tra mà không cần cloud credentials.
- Nếu test cần provider thật, dùng tài khoản lab riêng và quyền tối thiểu.
- Không để negative tests có thể xóa hoặc thay đổi tài nguyên dùng chung.
- Lưu test output và tên run thất bại làm artifact của pull request.
- Phân biệt test assertion failure với lỗi provider, backend hoặc runner.
- Không apply production chỉ vì `terraform test` pass; vẫn cần plan review và approval.

## 18. Những lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Test thất bại dù validation đúng | `expect_failures` trỏ sai địa chỉ | Dùng đúng variable/resource address phát sinh failure. |
| Test pass khi input sai nhưng không đúng lý do | Expected failure list quá rộng hoặc kiểm tra sai đối tượng | Chỉ định đối tượng cụ thể và tách run theo mục tiêu. |
| Run dừng trước validation | Provider init, data source hoặc input khác lỗi trước | Cung cấp input hợp lệ cho phần không liên quan và xử lý lỗi setup. |
| Postcondition test không tạo failure | Mock không trả về giá trị như dự kiến hoặc dùng `command = plan` trong khi thuộc tính chỉ biết sau apply | Cấu hình mock defaults và dùng apply test phù hợp. |
| Test tạo hạ tầng thật ngoài dự kiến | Dùng `command = apply` với provider thật | Dùng mock hoặc tài khoản lab cô lập; review cleanup và chi phí. |
| Assertion không được đánh giá | Run đã dừng do expected error hoặc dependency chưa có giá trị | Tách negative test khỏi positive assertion. |
| Test chỉ kiểm tra giá trị sai xa miền hợp lệ | Thiếu kiểm thử boundary | Thêm giá trị ngay dưới/trên biên hợp lệ. |
| Check warning bị hiểu là error | Nhầm semantics của `check` block | Xác định rõ advisory hay blocking và dùng condition phù hợp. |
| Test khác nhau giữa local và CI | Terraform/provider version hoặc input môi trường khác | Pin version, khai báo test inputs rõ và kiểm soát môi trường chạy. |

## 19. Quy trình thiết kế negative test

Khi thêm một quy tắc mới, thực hiện:

1. Xác định invariant cần bảo vệ và nơi phù hợp để khai báo: variable validation, precondition, postcondition hay check.
2. Chọn một input hoặc kết quả cụ thể khiến invariant không đạt.
3. Xác định đúng object address mà Terraform sẽ báo failure.
4. Viết negative run với `expect_failures` trỏ đúng object.
5. Viết positive run đối chứng với input/kết quả hợp lệ.
6. Bổ sung các giá trị biên và trường hợp null/empty nếu liên quan.
7. Dùng mock provider nếu cần kiểm soát kết quả computed hoặc tránh cloud API.
8. Chạy `terraform test` và xác minh test pass vì đúng expected failure.
9. Kiểm tra test không phụ thuộc vào lỗi setup hoặc credentials ngoài mục tiêu.
10. Đưa test vào CI và lưu kết quả để reviewer kiểm tra.

## 20. Bài thực hành

Tạo một root module nhỏ có biến môi trường, số lượng instance và điều kiện cấm triển khai vào public subnet.

Trong `variables.tf`:

```hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["development", "staging", "production"], var.environment)
    error_message = "environment phải là development, staging hoặc production."
  }
}

variable "instance_count" {
  type = number

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 5
    error_message = "instance_count phải nằm trong khoảng từ 1 đến 5."
  }
}

variable "allow_public_subnet" {
  type    = bool
  default = false
}
```

Trong `main.tf`:

```hcl
resource "terraform_data" "deployment_guard" {
  input = {
    environment  = var.environment
    instance_count = var.instance_count
  }

  lifecycle {
    precondition {
      condition     = var.allow_public_subnet == false
      error_message = "Không được triển khai workload này vào public subnet."
    }
  }
}
```

Trong `tests/negative-inputs.tftest.hcl`:

```hcl
run "accept_development" {
  command = plan

  variables {
    environment         = "development"
    instance_count      = 1
    allow_public_subnet = false
  }
}

run "reject_unknown_environment" {
  command = plan

  variables {
    environment         = "prodution"
    instance_count      = 1
    allow_public_subnet = false
  }

  expect_failures = [var.environment]
}

run "reject_instance_count_above_limit" {
  command = plan

  variables {
    environment         = "development"
    instance_count      = 6
    allow_public_subnet = false
  }

  expect_failures = [var.instance_count]
}

run "reject_public_subnet" {
  command = plan

  variables {
    environment         = "development"
    instance_count      = 1
    allow_public_subnet = true
  }

  expect_failures = [terraform_data.deployment_guard]
}
```

Thực hiện:

1. Chạy `terraform init` trong thư mục lab.
2. Chạy `terraform validate` để kiểm tra cấu trúc cấu hình.
3. Chạy `terraform test` để thực thi positive và negative runs.
4. Đọc output để xác nhận từng run pass vì đúng validation/precondition được kỳ vọng.
5. Thêm test cho `instance_count = 0` và `instance_count = 5` để kiểm tra hai biên.
6. Thử thay `expect_failures` thành một địa chỉ sai và quan sát test thất bại.
7. Thêm một postcondition và mock provider để mô phỏng kết quả không đạt yêu cầu.
8. Ghi lại run nào dùng plan, run nào cần apply và vì sao.

Lab chỉ dùng `terraform_data`, không cần tạo tài nguyên cloud. Khi chuyển sang provider thật, hãy tách tài khoản lab và quyền triển khai khỏi production.

## Tự kiểm tra

- Vì sao cần cả positive test và negative test?
- `run` block và `expect_failures` có vai trò gì?
- Làm sao xác nhận variable validation thất bại vì đúng biến được kiểm tra?
- Khi nào nên dùng `command = plan` và khi nào cần `command = apply`?
- Precondition và postcondition được kiểm thử bằng địa chỉ nào?
- Mock provider giúp gì và không chứng minh được điều gì?
- Vì sao một lỗi provider hoặc backend không phải expected failure của validation?
- Tại sao cần kiểm thử giá trị ngay dưới và ngay trên biên hợp lệ?
- Check block warning khác blocking error như thế nào?
- CI nên chạy những bước nào trước khi tạo plan triển khai thật?

## Tài liệu tham khảo

- Terraform Tests: https://developer.hashicorp.com/terraform/language/tests
- Terraform Provider Mocking: https://developer.hashicorp.com/terraform/language/tests/mocking
- Terraform `check` block: https://developer.hashicorp.com/terraform/language/block/check
