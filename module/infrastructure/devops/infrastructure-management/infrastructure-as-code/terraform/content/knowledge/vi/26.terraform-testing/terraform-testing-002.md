# Tổ chức tệp .tftest.hcl và chạy terraform test

Terraform có framework kiểm thử tích hợp để xác minh cấu hình module, giá trị đầu ra và hành vi của resource trước khi triển khai rộng. Test được viết bằng HCL trong các tệp `.tftest.hcl`, chia thành các lần chạy có tên, biến đầu vào và điều kiện assertion. Khi tổ chức test hợp lý, nhóm có thể kiểm tra cấu hình ở mức plan, chạy integration test với provider thật hoặc mô phỏng provider để kiểm tra logic mà không cần tạo hạ tầng cloud.

Lệnh `terraform test` có thể thực hiện cả plan và apply. Vì vậy, cần thiết kế rõ loại test, dữ liệu đầu vào, provider, quyền truy cập và phạm vi tài nguyên. Một test dùng `command = plan` thường phù hợp để xác minh cấu hình và giá trị đã biết; test dùng `command = apply` có thể tạo tài nguyên thật, phát sinh chi phí và cần quy trình cleanup.

## 1. Terraform test dùng để kiểm tra điều gì?

Kiểm thử Terraform giúp xác minh cấu hình có hành vi đúng theo yêu cầu. Có thể dùng test để:

- Kiểm tra biến đầu vào và điều kiện validation.
- Xác minh resource được cấu hình với đúng CIDR, tag, encryption hoặc thuộc tính bảo mật.
- Kiểm tra output của module.
- Phát hiện thay đổi ngoài ý muốn trong quá trình refactor.
- Kiểm tra precondition, postcondition và check block.
- Xác minh module tương thích với provider configuration dự kiến.
- Kiểm thử integration với API cloud trong môi trường thử nghiệm.
- Mô phỏng provider và data source để test logic mà không gọi hạ tầng thật.

Test không thay thế `terraform fmt`, `terraform validate` hoặc review plan. Các bước này giải quyết mục tiêu khác nhau:

| Công cụ | Mục tiêu chính |
|---|---|
| `terraform fmt` | Chuẩn hóa định dạng HCL |
| `terraform validate` | Kiểm tra cấu trúc và tính hợp lệ của cấu hình |
| `terraform plan` | Tính toán thay đổi dự kiến cho một state/environment |
| `terraform test` | Chạy các test case, assertion và run command được khai báo trong test file |
| Integration test | Xác minh hành vi khi tương tác với provider/API hoặc dịch vụ thật |

## 2. Phiên bản Terraform và vị trí của test file

Terraform test được giới thiệu trong Terraform 1.6.0. Dự án cần dùng Terraform CLI có hỗ trợ framework này và nên khai báo phiên bản tối thiểu trong block `terraform`:

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
}
~~~

Ví dụ cấu trúc thư mục:

~~~text
network-module/
├── main.tf
├── variables.tf
├── outputs.tf
├── versions.tf
└── tests/
    ├── network.tftest.hcl
    ├── invalid-input.tftest.hcl
    └── security.tftest.hcl
~~~

Theo mặc định, Terraform tìm các test file trong thư mục `tests` của cấu hình hiện tại. Có thể chỉ định thư mục khác bằng tùy chọn `-test-directory`. Tên file cần có hậu tố `.tftest.hcl` nếu viết test bằng HCL.

Nên nhóm test theo mục tiêu hoặc hành vi, ví dụ `network.tftest.hcl` cho cấu hình mạng, `security.tftest.hcl` cho rule bảo mật và `invalid-input.tftest.hcl` cho các trường hợp đầu vào không hợp lệ. Tên test file và tên run block nên mô tả rõ tình huống đang kiểm tra.

## 3. Cấu trúc cơ bản của một test file

Test file có thể chứa các block `variables`, `provider`, `mock_provider`, `override_resource`, `override_data` và một hoặc nhiều block `run`. Mỗi `run` đại diện cho một lần thực thi test có tên.

Ví dụ đơn giản:

~~~hcl
variables {
  environment = "test"
  vpc_cidr    = "10.20.0.0/16"
}

run "network_plan_has_expected_cidr" {
  command = plan

  assert {
    condition     = aws_vpc.main.cidr_block == "10.20.0.0/16"
    error_message = "VPC phải sử dụng CIDR được truyền vào."
  }
}
~~~

Trong ví dụ:

- `variables` ở cấp file cung cấp giá trị mặc định cho các run block trong file.
- `run` đặt tên cho một test case.
- `command = plan` yêu cầu Terraform tạo plan để đánh giá cấu hình.
- `assert` chứa điều kiện cần đúng.
- `error_message` giải thích nguyên nhân test thất bại.

Tên run block phải duy nhất trong cùng test file. Hãy đặt tên thể hiện hành vi như `creates_private_subnets`, `rejects_invalid_cidr` hoặc `keeps_encryption_enabled`.

## 4. Khai báo biến dùng chung và biến riêng cho từng run

Block `variables` ở cấp file giúp tránh lặp lại giá trị được nhiều test dùng chung:

~~~hcl
variables {
  region      = "ap-southeast-1"
  environment = "staging"
  vpc_cidr    = "10.50.0.0/16"
}
~~~

Một run block có thể ghi đè giá trị để kiểm tra trường hợp cụ thể:

~~~hcl
run "uses_production_cidr" {
  command = plan

  variables {
    environment = "production"
    vpc_cidr    = "10.60.0.0/16"
  }

  assert {
    condition     = aws_vpc.main.cidr_block == "10.60.0.0/16"
    error_message = "Production phải dùng dải CIDR đã quy định."
  }
}
~~~

Giá trị trong `variables` của run block có độ ưu tiên cao hơn giá trị cùng tên ở cấp file. Biến vẫn phải được khai báo trong cấu hình Terraform và tuân thủ type constraint, validation rule của biến đó.

Không đặt credential bí mật trực tiếp trong test file. Dùng environment variables, workload identity hoặc secret manager theo quy trình của tổ chức. Test artifact và log cũng có thể chứa giá trị nhạy cảm nên cần được bảo vệ.

## 5. Dùng run block với command = plan

Plan test phù hợp khi cần kiểm tra cấu hình và các giá trị Terraform có thể xác định trong giai đoạn lập kế hoạch:

~~~hcl
run "private_network_plan" {
  command = plan

  variables {
    vpc_cidr = "10.70.0.0/16"
  }

  assert {
    condition     = aws_vpc.main.cidr_block == var.vpc_cidr
    error_message = "CIDR của VPC phải khớp input variable."
  }

  assert {
    condition     = aws_vpc.main.enable_dns_support
    error_message = "DNS support phải được bật cho VPC."
  }
}
~~~

Plan test không apply resource lên cloud. Tuy vậy, provider vẫn có thể cần credential để đọc data source hoặc truy vấn API. Vì thế, `command = plan` không đồng nghĩa test hoàn toàn không cần quyền cloud.

Một số giá trị chỉ được provider xác định sau khi apply. Nếu assertion phụ thuộc vào giá trị chưa biết trong plan, hãy chuyển test sang apply trong môi trường thử nghiệm hoặc dùng mock provider để cung cấp giá trị xác định.

## 6. Dùng run block với command = apply

Apply test cho phép kiểm tra hành vi khi Terraform tạo hoặc cập nhật resource:

~~~hcl
run "creates_network" {
  command = apply

  variables {
    vpc_cidr = "10.80.0.0/16"
  }

  assert {
    condition     = aws_vpc.main.id != ""
    error_message = "VPC phải được tạo và có ID."
  }

  assert {
    condition     = aws_vpc.main.cidr_block == "10.80.0.0/16"
    error_message = "VPC phải được tạo với CIDR mong đợi."
  }
}
~~~

Apply test có thể tạo hạ tầng thật bằng credential của provider. Cần dùng account/subscription/project thử nghiệm, giới hạn quyền và tài nguyên, đặt tên test rõ ràng, kiểm tra quota và dự trù chi phí. Terraform test cố gắng dọn tài nguyên được tạo trong quá trình test sau khi chạy; nếu apply hoặc cleanup thất bại, tài nguyên có thể còn sót lại và cần kiểm tra thủ công.

Hãy ghi rõ `command = plan` hoặc `command = apply` thay vì dựa vào mặc định của run block. Điều này giúp reviewer nhận biết test có khả năng tạo tài nguyên thật hay không.

## 7. Viết assertion dễ hiểu và có ích

Mỗi assertion nên kiểm tra một yêu cầu cụ thể. `condition` là biểu thức phải trả về true; `error_message` nên cho biết giá trị hoặc quy tắc nào không đạt.

Ví dụ:

~~~hcl
run "checks_network_outputs" {
  command = plan

  assert {
    condition     = length(output.private_subnet_ids) >= 2
    error_message = "Module phải công bố ít nhất hai private subnet."
  }

  assert {
    condition     = output.environment == "staging"
    error_message = "Output environment phải phản ánh môi trường staging."
  }
}
~~~

Có thể kiểm tra:

- Giá trị thuộc tính resource.
- Giá trị output.
- Số phần tử trong list/map.
- Điều kiện bảo mật hoặc network.
- Quan hệ giữa input và output.
- Các điều kiện không được phép như public access hoặc encryption bị tắt.

Tránh assertion quá chung như chỉ kiểm tra resource có tồn tại. Một test có giá trị nên kiểm tra thuộc tính quan trọng theo yêu cầu và đưa ra thông báo có thể hành động khi thất bại.

## 8. Tổ chức nhiều run block trong một file

Một test file có thể có nhiều run block để kiểm tra các tình huống khác nhau:

~~~hcl
variables {
  vpc_cidr = "10.90.0.0/16"
}

run "accepts_valid_network" {
  command = plan

  assert {
    condition     = aws_vpc.main.cidr_block == var.vpc_cidr
    error_message = "VPC phải dùng CIDR hợp lệ."
  }
}

run "keeps_dns_enabled" {
  command = plan

  assert {
    condition     = aws_vpc.main.enable_dns_support
    error_message = "DNS support phải luôn được bật."
  }
}
~~~

Terraform thực thi run block theo thứ tự khai báo trong test file. Hãy thiết kế mỗi run với input và mục tiêu rõ ràng. Nếu một test cần dựa vào tài nguyên được tạo bởi run khác, phải hiểu rõ cơ chế state và hành vi test runner của phiên bản Terraform đang dùng; không dựa vào giả định state được chia sẻ ngầm giữa các test file.

Khi nhiều run độc lập, có thể tách thành nhiều file để dễ lọc, review và chạy song song theo pipeline. Không chia file chỉ để tăng số lượng test; hãy giữ nhóm test gần với module hoặc hành vi mà chúng xác minh.

## 9. Kiểm tra validation của input variable

Giả sử module có biến CIDR:

~~~hcl
variable "vpc_cidr" {
  type        = string
  description = "CIDR của VPC"

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr phải là CIDR IPv4 hợp lệ."
  }
}
~~~

Test có thể kiểm tra đầu vào hợp lệ:

~~~hcl
run "accepts_valid_cidr" {
  command = plan

  variables {
    vpc_cidr = "10.100.0.0/16"
  }

  assert {
    condition     = aws_vpc.main.cidr_block == "10.100.0.0/16"
    error_message = "Module phải sử dụng CIDR hợp lệ đã truyền vào."
  }
}
~~~

Với trường hợp không hợp lệ, có thể dùng `expect_failures` để khai báo đối tượng được kỳ vọng phát sinh lỗi. Tính năng này được hỗ trợ từ Terraform 1.7.0:

~~~hcl
run "rejects_invalid_cidr" {
  command = plan

  variables {
    vpc_cidr = "not-a-cidr"
  }

  expect_failures = [
    var.vpc_cidr
  ]
}
~~~

`expect_failures` giúp phân biệt test cố ý tạo lỗi với một test thất bại ngoài dự kiến. Hãy chỉ định đúng đối tượng dự kiến thất bại và kiểm tra message khi cần. Không dùng nó để che các lỗi provider, backend hoặc dependency không liên quan.

## 10. Kiểm tra precondition, postcondition và check block

Test có thể xác minh các điều kiện bảo vệ cấu hình. Ví dụ, resource có precondition yêu cầu số subnet tối thiểu:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  lifecycle {
    precondition {
      condition     = length(var.private_subnet_cidrs) >= 2
      error_message = "Phải khai báo ít nhất hai private subnet."
    }
  }
}
~~~

Test hợp lệ có thể kiểm tra cấu hình:

~~~hcl
run "requires_two_private_subnets" {
  command = plan

  variables {
    private_subnet_cidrs = [
      "10.110.1.0/24",
      "10.110.2.0/24"
    ]
  }

  assert {
    condition     = length(var.private_subnet_cidrs) >= 2
    error_message = "Test fixture phải cung cấp ít nhất hai subnet."
  }
}
~~~

Để kiểm tra trường hợp precondition thất bại, dùng `expect_failures` và chỉ định resource hoặc đối tượng tương ứng theo cấu trúc Terraform hỗ trợ. Với check block, nhớ rằng check thường phát cảnh báo thay vì chặn plan/apply; không nên kỳ vọng check failure luôn làm test dừng như variable validation hoặc precondition.

## 11. Cấu hình provider trong test file

Test file có thể khai báo provider configuration phục vụ test:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"
}

variables {
  vpc_cidr = "10.120.0.0/16"
}

run "network_uses_expected_region" {
  command = plan

  assert {
    condition     = aws_vpc.main.cidr_block == var.vpc_cidr
    error_message = "VPC phải sử dụng CIDR trong test input."
  }
}
~~~

Provider configuration cần phù hợp với provider source và alias mà module yêu cầu. Nếu root module sử dụng provider alias, hãy bảo đảm mapping trong module call và test setup đúng. Không đặt access key hoặc secret key trực tiếp trong file `.tftest.hcl`.

Với integration test, danh tính provider cần quyền tối thiểu để thực hiện các thao tác được kiểm tra. Với plan test chỉ đọc, quyền API vẫn phải đủ cho các data source và refresh resource mà Terraform cần đọc.

## 12. Dùng mock_provider để test mà không tạo hạ tầng thật

Terraform 1.7.0 giới thiệu mock provider để mô phỏng phản hồi của provider. Cách này phù hợp khi cần kiểm tra logic HCL mà không gọi API cloud thật:

~~~hcl
mock_provider "aws" {
  mock_resource "aws_vpc" {
    defaults = {
      id         = "vpc-mock-123"
      arn        = "arn:aws:ec2:ap-southeast-1:111122223333:vpc/vpc-mock-123"
      cidr_block = "10.130.0.0/16"
    }
  }
}

run "uses_mock_provider" {
  command = plan

  variables {
    vpc_cidr = "10.130.0.0/16"
  }

  assert {
    condition     = aws_vpc.main.cidr_block == "10.130.0.0/16"
    error_message = "VPC phải nhận đúng CIDR."
  }
}
~~~

`mock_provider` cung cấp phản hồi mô phỏng; `mock_resource` có thể đặt giá trị mặc định cho resource tương ứng. Có thể dùng `mock_data` để cung cấp giá trị mô phỏng cho data source. Kiểm tra cú pháp và các thuộc tính có thể override theo phiên bản Terraform đang dùng.

Mock test nhanh và ít phụ thuộc môi trường hơn, nhưng không chứng minh API cloud thật chấp nhận cấu hình hoặc provider hoạt động đúng với credential thực tế. Cần kết hợp mock test với một số integration test có phạm vi giới hạn.

## 13. Dùng override_resource và override_data

Trong Terraform 1.7.0 trở lên, test file có thể dùng override block để thay thế phản hồi của một resource hoặc data source cụ thể trong quá trình test:

~~~hcl
override_data {
  target = data.aws_availability_zones.available

  values = {
    names = [
      "ap-southeast-1a",
      "ap-southeast-1b"
    ]
  }
}

run "selects_two_zones" {
  command = plan

  assert {
    condition     = length(data.aws_availability_zones.available.names) == 2
    error_message = "Test phải sử dụng hai availability zone mô phỏng."
  }
}
~~~

Override hữu ích khi cần cố định dữ liệu đầu vào từ data source hoặc mô phỏng một resource dependency. Hãy giới hạn override vào test file và nêu rõ dữ liệu nào đang được giả lập. Không để test dựa vào một giá trị mock nhưng tưởng rằng đó là kết quả từ cloud thật.

## 14. Phân chia unit-style test, plan test và integration test

Một bộ test tốt có nhiều tầng:

| Tầng kiểm thử | Cách thực hiện | Chi phí/tác động | Mục tiêu |
|---|---|---|---|
| Static validation | fmt, validate | Thấp | Kiểm tra cấu trúc và cú pháp |
| Mock test | mock_provider, override | Thấp | Kiểm tra logic module và input/output |
| Plan test | run với `command = plan` | Thường thấp hơn apply; có thể gọi API đọc | Kiểm tra kế hoạch và assertion |
| Integration test | run với `command = apply` | Có thể tạo tài nguyên thật và phát sinh chi phí | Xác minh provider/API và hành vi thực tế |
| Post-deploy verification | Kiểm tra dịch vụ sau pipeline triển khai | Phụ thuộc môi trường | Xác minh hệ thống hoạt động sau thay đổi |

Không cần mọi test đều dùng apply. Hãy dùng mock hoặc plan test cho các điều kiện có thể kiểm tra mà không tạo hạ tầng; chỉ dùng apply khi cần xác minh hành vi thật mà các tầng thấp hơn không thể chứng minh.

## 15. Tổ chức test theo module và hành vi

Với module lớn, nên phân chia test file theo trách nhiệm:

~~~text
terraform/
├── main.tf
├── variables.tf
├── outputs.tf
├── modules/
│   ├── network/
│   │   ├── main.tf
│   │   └── tests/
│   │       ├── cidr.tftest.hcl
│   │       └── subnet-layout.tftest.hcl
│   └── storage/
│       ├── main.tf
│       └── tests/
│           ├── encryption.tftest.hcl
│           └── lifecycle.tftest.hcl
└── tests/
    ├── root-composition.tftest.hcl
    └── integration.tftest.hcl
~~~

Đây là cách tổ chức minh họa; mỗi lần chạy `terraform test` cần trỏ tới đúng configuration directory và test directory tương ứng. Test của child module nên xác minh contract của module đó; test ở root module nên xác minh cách các module được kết hợp và truyền dữ liệu.

Không nhân bản toàn bộ test của child module ở root module. Root module chỉ cần kiểm tra các hành vi tích hợp và các giả định quan trọng giữa các module.

## 16. Chạy terraform test

Sau khi cấu hình và test file sẵn sàng, khởi tạo provider dependency rồi chạy:

~~~bash
terraform init
terraform test
~~~

Nếu test nằm ở thư mục riêng:

~~~bash
terraform test -test-directory=tests
~~~

Chỉ chạy một test file cụ thể:

~~~bash
terraform test -filter=tests/network.tftest.hcl
~~~

Hiển thị thêm chi tiết quá trình thực thi:

~~~bash
terraform test -verbose
~~~

Đầu ra cho biết test file, run block, assertion thành công/thất bại và lỗi từ Terraform/provider. Khi test thất bại, đọc cả error message trong assertion và thông báo provider; đừng chỉ sửa expected value để làm test xanh nếu chưa hiểu nguyên nhân.

## 17. Các tùy chọn hữu ích của terraform test

| Tùy chọn | Mục đích |
|---|---|
| `-test-directory=PATH` | Chọn thư mục chứa test file |
| `-filter=PATH` | Chỉ chạy test file được chọn |
| `-verbose` | Hiển thị chi tiết hơn về hoạt động của test |
| `-json` | Xuất sự kiện theo định dạng JSON để tích hợp công cụ |
| `-no-color` | Tắt màu trong output, phù hợp log CI |
| `-parallelism=n` | Giới hạn số operation đồng thời khi Terraform thực hiện các bước cần thiết |

Kiểm tra `terraform test -help` với phiên bản CLI cụ thể để xác nhận tùy chọn hỗ trợ. JSON output có thể chứa thông tin về resource, biến hoặc lỗi nhạy cảm; bảo vệ log và artifact giống như plan/state.

## 18. Thiết kế test cho môi trường cloud thật

Khi cần integration test bằng provider thật, hãy chuẩn bị môi trường riêng:

- Dùng account/subscription/project thử nghiệm.
- Giới hạn IAM role theo resource và hành động cần kiểm tra.
- Đặt tên resource có prefix nhận diện test và tránh trùng toàn cục.
- Chọn region và quota phù hợp.
- Dùng dữ liệu không nhạy cảm và không kết nối production.
- Xác định thời hạn sống của tài nguyên và cách cleanup.
- Kiểm tra trạng thái sau test để phát hiện resource còn sót.

Apply test có thể tạo resource thật và phát sinh phí. Terraform test thực hiện cleanup cho các tài nguyên do test tạo, nhưng lỗi apply, provider hoặc destroy có thể khiến cleanup không hoàn tất. Hãy có cơ chế inventory/tag để nhận diện và xử lý tài nguyên test còn lại.

Không dùng state production hoặc backend production làm nơi thử nghiệm. Test nên chạy trong state và quyền được thiết kế riêng cho mục tiêu kiểm thử.

## 19. Tích hợp terraform test vào CI/CD

Một pipeline có thể tách kiểm tra nhanh và integration test:

~~~bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
terraform test -test-directory=tests
~~~

Đây là ví dụ cho job kiểm tra cấu hình và test không cần backend production. Nếu test cần backend, provider credentials hoặc apply thật, hãy dùng job riêng với cấu hình backend, identity và quyền được kiểm soát.

Luồng CI/CD gợi ý:

1. Checkout đúng commit và chọn Terraform CLI version đã khóa.
2. Chạy fmt và validate.
3. Chạy mock/plan tests không cần hạ tầng thật.
4. Chạy integration tests trong môi trường thử nghiệm nếu thay đổi cần xác minh API.
5. Lưu kết quả test và log theo commit.
6. Chặn merge hoặc deploy khi test bắt buộc thất bại.
7. Chạy plan production và review theo quy trình triển khai riêng.

Không tự động cấp quyền production cho test runner. Job test chỉ cần quyền tối thiểu cho tầng kiểm thử; integration test nên dùng role riêng và giới hạn resource. Nếu test apply thất bại, pipeline cần ghi nhận lỗi cleanup để người vận hành có thể xử lý.

## 20. Kiểm tra kết quả test và xử lý thất bại

Khi một run block thất bại, hãy phân loại:

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Assertion condition false | Cấu hình không đáp ứng yêu cầu hoặc expected value sai | Đối chiếu yêu cầu và giá trị thực tế |
| Variable validation failed | Input test không hợp lệ | Kiểm tra biến và validation rule |
| Provider authentication error | Runner thiếu credential hoặc role | Kiểm tra identity và quyền tối thiểu |
| Data source lookup failed | API không truy cập được hoặc dữ liệu không tồn tại | Xác minh endpoint, region và fixture/mock |
| Plan có unknown value | Giá trị chỉ có sau apply hoặc dependency chưa biết | Chuyển sang apply test hoặc dùng mock |
| Apply failed | Provider/API/quota hoặc cấu hình resource lỗi | Đọc lỗi gốc và kiểm tra resource đã tạo một phần |
| Destroy/cleanup failed | Quyền xóa thiếu hoặc dependency còn tồn tại | Kiểm tra tài nguyên test còn sót và xử lý theo quy trình |
| Test không được tìm thấy | Sai thư mục hoặc tên file không đúng hậu tố | Kiểm tra `-test-directory` và `.tftest.hcl` |

Không chỉnh assertion để bỏ qua lỗi môi trường. Nếu lỗi do credential, quota hoặc API, khắc phục fixture/runner rồi chạy lại. Nếu lỗi phản ánh cấu hình sai, sửa HCL và giữ test để ngăn lỗi quay lại.

## 21. Thực hành tốt khi tổ chức test

Đặt test gần module mà nó xác minh, dùng tên file và run block có ý nghĩa, ưu tiên test nhỏ với assertion cụ thể. Dùng biến chung cho dữ liệu lặp lại và biến riêng cho tình huống đặc biệt. Tách mock/plan test khỏi integration test để pipeline có thể chạy phần nhanh thường xuyên và phần có chi phí theo lịch hoặc khi cần.

Với test dùng apply, xác định rõ account, quyền, quota, naming và cleanup. Không giả định test luôn dọn sạch được tài nguyên nếu provider hoặc API gặp lỗi. Bảo vệ JSON output, plan và log; không đưa credential hoặc state nhạy cảm vào test fixture.

Giữ `.terraform.lock.hcl` trong version control để các runner dùng cùng provider version. Đồng bộ Terraform CLI giữa local và CI, đồng thời kiểm tra các tính năng test theo phiên bản: framework cơ bản từ 1.6.0, mock provider và `expect_failures` từ 1.7.0.

## 22. Quy trình triển khai bộ test từ đầu

Một quy trình thực tế:

1. Xác định contract của module: input, output, resource và các điều kiện cần bảo vệ.
2. Chọn phiên bản Terraform hỗ trợ `terraform test`.
3. Tạo thư mục `tests` và đặt các file `.tftest.hcl` theo nhóm hành vi.
4. Viết test plan cho giá trị đầu vào, thuộc tính resource và output có thể xác định.
5. Viết test cho trường hợp input không hợp lệ bằng validation và `expect_failures` nếu phiên bản hỗ trợ.
6. Dùng mock provider/override cho dependency cần giả lập.
7. Chỉ bổ sung apply/integration test khi cần xác minh provider/API thật.
8. Chạy `terraform test` và đọc kết quả từng run block.
9. Kiểm tra cleanup, credential, backend và log.
10. Đưa test vào CI/CD, lưu kết quả theo commit và quy định điều kiện chặn merge/deploy.
11. Khi module thay đổi interface hoặc provider version, cập nhật test tương ứng và review lại toàn bộ hành vi quan trọng.

## 23. Checklist review test file

Trước khi merge test:

- [ ] File có hậu tố `.tftest.hcl` và nằm trong test directory được cấu hình.
- [ ] Tên run block mô tả rõ tình huống.
- [ ] `command = plan` hoặc `command = apply` được khai báo rõ.
- [ ] Biến đầu vào phù hợp với validation và môi trường test.
- [ ] Mỗi assertion kiểm tra một yêu cầu có ý nghĩa.
- [ ] `error_message` giúp xác định điều kiện thất bại.
- [ ] Test mock được nhận diện rõ, không bị hiểu nhầm là integration test.
- [ ] Test apply dùng account thử nghiệm và có cách kiểm tra cleanup.
- [ ] Không có credential hoặc secret trong HCL.
- [ ] Provider version và Terraform CLI phù hợp.
- [ ] CI lưu kết quả an toàn và không tự apply production.

Tổ chức `.tftest.hcl` theo module và hành vi giúp nhóm kiểm tra cấu hình Terraform lặp lại được. Kết hợp plan test, mock provider và integration test có phạm vi giới hạn sẽ phát hiện lỗi sớm, kiểm soát chi phí và tăng độ tin cậy của thay đổi trước khi đưa hạ tầng vào vận hành.
